# Đánh giá bảo đảm trên hệ thống tệp và thiết bị thực tế

Một chương trình Java có thể gọi `FileChannel.force(true)`, mở tệp với `StandardOpenOption.SYNC` hoặc `DSYNC`, rồi nhận kết quả thành công. Tuy nhiên, mức độ dữ liệu thực sự sống sót sau mất điện còn phụ thuộc toàn bộ đường đi từ Java qua filesystem, hệ điều hành, driver, bộ điều khiển và thiết bị lưu trữ. Tên API cho biết yêu cầu mà ứng dụng gửi xuống; nó không thay thế việc xác minh môi trường triển khai có thực hiện yêu cầu đó đúng như hợp đồng hay không.

Đánh giá durability vì vậy phải trả lời hai câu hỏi riêng: **ứng dụng đã yêu cầu điều gì** và **nền tảng lưu trữ thực tế bảo đảm điều gì khi xảy ra từng loại sự cố**. Một lần `kill` tiến trình chỉ kiểm tra được một lớp lỗi. Nó không tương đương kernel crash, reset máy, mất điện hoặc lỗi thiết bị.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi, ghi nguyên tử, đồng bộ dữ liệu, khóa liên tiến trình, kiểm soát toàn vẹn, backup và phục hồi. Các ví dụ dùng Java 11 trở lên. Các kết luận về filesystem và thiết bị phải được xác minh trên đúng hệ điều hành, filesystem, loại volume và cấu hình phần cứng mà ứng dụng sẽ chạy.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt atomicity, visibility, consistency và durability.
- Mô tả đường đi của một lần ghi qua JVM, kernel, filesystem, driver và thiết bị.
- Phân biệt process crash, kernel crash, reset, mất điện và lỗi thiết bị.
- Đánh giá vai trò cũng như giới hạn của `force`, `SYNC`, `DSYNC`, atomic move và filesystem journaling.
- Xác định ảnh hưởng của ổ cục bộ, ổ mạng, container volume, máy ảo và cloud storage.
- Thiết kế thử nghiệm crash/fault injection an toàn, có thể lặp lại và có tiêu chí chấp nhận.
- Thu thập bằng chứng về nền tảng lưu trữ và xây dựng durability contract cho ứng dụng.

## 1. Durability là thuộc tính của cả hệ thống

Một lần ghi dữ liệu không đi thẳng từ lệnh Java xuống chip nhớ. Đường đi thường có nhiều lớp:

```text
Ứng dụng Java
    |
    v
ByteBuffer / BufferedStream / FileChannel
    |
    v
Java NIO provider
    |
    v
System call và kernel
    |
    v
Filesystem / page cache / writeback
    |
    v
Block layer / driver / controller
    |
    v
Cache của thiết bị
    |
    v
SSD / HDD / persistent storage
```

Mỗi lớp có thể đệm, sắp xếp lại hoặc trì hoãn thao tác. Một API ghi thông thường có thể trả về khi dữ liệu mới được chấp nhận ở một lớp phía trên thiết bị. `force` và chế độ ghi đồng bộ yêu cầu các lớp thấp hơn hoàn tất đồng bộ theo hợp đồng của Java/provider. Để dữ liệu sống sót sau mất điện, driver, controller và thiết bị cũng phải thực hiện đúng lệnh flush/barrier và không báo hoàn tất trước khi dữ liệu thực sự an toàn.

Do đó, không thể suy ra durability chỉ từ tên filesystem, loại SSD hoặc việc một test đọc lại dữ liệu thành công. Cần xác định đúng stack và kiểm thử với loại sự cố mà sản phẩm cam kết chịu được.

## 2. Phân biệt các thuộc tính thường bị nhầm lẫn

| Thuộc tính | Câu hỏi | Cơ chế thường liên quan |
|---|---|---|
| Atomicity | Một thao tác thay thế có bị nhìn thấy ở trạng thái nửa chừng không? | Atomic rename/move trong phạm vi provider hỗ trợ; giao thức commit cho bản ghi. |
| Visibility | Khi nào reader mới nhìn thấy phiên bản mới theo tên? | Publication point, mở lại đường dẫn, quy tắc cache và handle. |
| Consistency | Dữ liệu sau thao tác có thỏa cấu trúc và bất biến nghiệp vụ không? | Record framing, checksum, schema validation, transaction/recovery protocol. |
| Durability | Sau khi báo commit, dữ liệu có còn sau sự cố đã định nghĩa không? | `force`, `SYNC`/`DSYNC`, filesystem, driver, thiết bị, backup. |

Atomic move có thể giúp reader thấy tên đích trỏ đến phiên bản cũ hoặc mới, nhưng không tự đảm bảo byte của phiên bản mới đã bền vững sau mất điện. Ngược lại, `force(true)` có thể đồng bộ nội dung và metadata tệp, nhưng không tự công bố tên mới và không tạo giao dịch nguyên tử cho nhiều tệp.

Một record có checksum hợp lệ vẫn có thể bị mất nếu nó chưa được đồng bộ. Một record đã được đồng bộ vẫn có thể sai nghiệp vụ nếu ứng dụng ghi sai giá trị. Cần phối hợp các thuộc tính thay vì dùng một API như lời giải cho mọi loại lỗi.

## 3. Xác định loại sự cố cần chịu được

Từ “crash” thường được dùng chung cho nhiều tình huống có mức ảnh hưởng khác nhau:

| Loại sự cố | Điều gì dừng hoặc mất? | Điều gì có thể tiếp tục hoạt động? | Câu hỏi cần kiểm tra |
|---|---|---|---|
| Exception trong ứng dụng | Một thao tác hoặc request thất bại | JVM, kernel và thiết bị vẫn hoạt động | Cleanup có giữ lỗi chính không? Tệp tạm có được dọn không? |
| Process crash/kill -9 | Tiến trình Java dừng đột ngột | Kernel và page cache vẫn có thể tiếp tục ghi | Dữ liệu chưa force có được kernel ghi tiếp không? Recovery nhận diện record dở dang ra sao? |
| JVM crash | JVM dừng do lỗi runtime hoặc native code | Kernel thường vẫn hoạt động | File descriptor đóng thế nào? Phần dữ liệu nào đã được ghi? |
| Kernel panic/OS crash | Kernel ngừng xử lý bình thường | Thiết bị có thể vẫn giữ dữ liệu đã ghi ổn định | Filesystem journal replay có đưa volume về trạng thái mount được không? |
| Reset cứng | Máy bị reset mà không shutdown sạch | Cache volatile của controller/thiết bị có thể mất | Các lệnh flush đã hoàn tất có được thiết bị tôn trọng không? |
| Mất điện | Nguồn điện biến mất | Chỉ dữ liệu trong vùng lưu trữ không bay hơi còn lại | SSD/HDD có power-loss protection? Cache nào là volatile? |
| Lỗi thiết bị | Sector, controller, cable hoặc volume hỏng | Có thể không còn truy cập được một phần hoặc toàn bộ dữ liệu | Có checksum, replica, backup và quy trình restore không? |
| Mất kết nối storage mạng | Client không liên lạc được server hoặc mất phản hồi | Server có thể vẫn đang xử lý ghi | Kết quả commit có mơ hồ không? Retry có gây ghi trùng không? |

Một test giết tiến trình Java chỉ mô phỏng process crash. Nó không xóa page cache của kernel và không làm mất nguồn điện của thiết bị. Không được dùng kết quả đó để tuyên bố dữ liệu đã chịu được mất điện.

## 4. `FileChannel.force` bảo đảm điều gì?

`FileChannel.force(boolean metaData)` yêu cầu ghi các cập nhật đã thực hiện trên channel xuống thiết bị lưu trữ. Với `force(false)`, ứng dụng yêu cầu đồng bộ nội dung tệp; với `force(true)`, yêu cầu đồng bộ cả nội dung và metadata của tệp.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeDurableFile(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(true);
    }
}
```

Ví dụ yêu cầu force nội dung và metadata của tệp trước khi đóng channel. Nó ghi trực tiếp vào đường dẫn đích và dùng `TRUNCATE_EXISTING`, vì vậy không phù hợp để thay thế dữ liệu quan trọng nếu cần giữ phiên bản cũ khi ghi thất bại. Trong thực tế, nên ghi tệp tạm, force, kiểm tra rồi công bố bằng atomic move theo quy trình safe replace.

### Giới hạn theo tài liệu Java

Hợp đồng của `FileChannel.force` nêu rõ bảo đảm mạnh nhất áp dụng cho tệp nằm trên thiết bị lưu trữ cục bộ. Với tệp không nằm trên thiết bị cục bộ, Java không đưa ra cùng bảo đảm. Hệ thống tệp mạng hoặc provider tùy biến có thể có ngữ nghĩa khác.

Ngay cả trên thiết bị cục bộ, Java chỉ có thể yêu cầu các lớp bên dưới thực hiện đồng bộ theo hợp đồng. Nếu firmware hoặc controller báo flush hoàn tất sai, hoặc có cache volatile không được bảo vệ, ứng dụng không thể sửa lỗi đó chỉ bằng cách gọi `force(true)`.

`force(true)` cũng không đồng bộ mọi thứ trong thư mục cha. Nội dung tệp, metadata tệp và directory entry là các đối tượng liên quan nhưng khác nhau. Java NIO.2 không cung cấp API di động phổ quát để force thư mục sau create/rename.

## 5. `SYNC` và `DSYNC` trong môi trường thật

`StandardOpenOption.SYNC` yêu cầu cập nhật nội dung và metadata tệp được ghi đồng bộ. `StandardOpenOption.DSYNC` yêu cầu đồng bộ nội dung tệp, trong khi metadata khác có thể không cần đồng bộ với cùng mức nghiêm ngặt.

| Cơ chế | Thời điểm yêu cầu đồng bộ | Phạm vi |
|---|---|---|
| Ghi thông thường | Không yêu cầu đồng bộ ở mỗi lần ghi | Provider/kernel có thể trì hoãn ghi. |
| `DSYNC` | Mỗi lần cập nhật qua channel | Nội dung tệp. |
| `SYNC` | Mỗi lần cập nhật qua channel | Nội dung và metadata tệp. |
| `force(false)` | Khi ứng dụng gọi | Nội dung tệp đã thay đổi. |
| `force(true)` | Khi ứng dụng gọi | Nội dung và metadata tệp đã thay đổi. |

Chế độ đồng bộ không làm một chuỗi nhiều lần `write()` trở thành giao dịch nguyên tử. Nếu record bị chia thành nhiều lần ghi và tiến trình dừng giữa chừng, tệp vẫn có thể kết thúc bằng một record không hoàn chỉnh. Cần length prefix, sequence number, checksum hoặc commit marker để recovery phân biệt record hợp lệ.

### Khi nào dùng force theo batch?

Nếu ứng dụng có thể chấp nhận một cửa sổ mất dữ liệu nhỏ, có thể ghi nhiều record bằng channel thường rồi gọi `force(false)` hoặc `force(true)` theo batch. Cách này có thể tăng throughput so với force sau từng record. Nhưng chỉ những record thuộc batch đã được force mới được coi là committed theo hợp đồng của ứng dụng.

Nếu yêu cầu mỗi record được xác nhận bền vững trước khi trả thành công, `DSYNC` hoặc force cho từng commit có thể phù hợp hơn. Hãy định nghĩa rõ điểm commit và RPO trước khi tối ưu.

## 6. Filesystem journaling không phải transaction của ứng dụng

Nhiều filesystem có journal hoặc cơ chế copy-on-write để giữ cấu trúc filesystem nhất quán sau crash. Cơ chế này có thể giúp phục hồi metadata filesystem, chẳng hạn cây thư mục, allocation bitmap hoặc inode, nhưng không tự hiểu cấu trúc nghiệp vụ trong tệp của ứng dụng.

Ví dụ, filesystem có thể phục hồi thành công một tệp `journal.bin` sau crash nhưng nội dung của nó vẫn kết thúc giữa một record. Filesystem không biết `length`, `sequenceNumber` hay checksum của ứng dụng có hợp lệ không.

Một số khái niệm cần phân biệt:

- **Metadata journaling**: journal các thay đổi metadata filesystem; mức bảo vệ dữ liệu file phụ thuộc chế độ và implementation.
- **Ordered mode**: có thể sắp xếp việc ghi dữ liệu trước khi commit metadata liên quan, nhưng không phải transaction nghiệp vụ.
- **Data journaling**: có thể journal cả dữ liệu và metadata theo cấu hình filesystem, thường có chi phí I/O cao hơn.
- **Copy-on-write filesystem**: tạo phiên bản block/metadata mới rồi cập nhật tham chiếu; snapshot/transaction filesystem vẫn không tự thay thế checksum, record commit và backup của ứng dụng.

Tên chế độ và hành vi cụ thể khác nhau giữa filesystem và phiên bản kernel. Không suy luận chỉ từ việc filesystem “có journal” rằng mọi lần ghi đã được force hoặc mọi record sẽ nguyên tử.

## 7. Cache và bảo vệ mất điện của thiết bị

Một SSD hoặc HDD có thể có cache ghi bên trong. Cache giúp tăng hiệu năng nhưng nếu là bộ nhớ volatile, dữ liệu trong đó có thể mất khi nguồn điện bị cắt. Một thiết bị có power-loss protection (PLP) được thiết kế để giữ hoặc hoàn tất dữ liệu đang chờ trong một số tình huống mất nguồn; mức bảo vệ tùy thiết bị và cấu hình.

Các yếu tố cần xác minh:

- Thiết bị có volatile write cache hay không.
- Lệnh flush/FUA được driver và firmware hỗ trợ và thực thi như thế nào.
- Có PLP hay không, và PLP bảo vệ cache nào.
- Firmware có báo hoàn tất lệnh ghi/flush trước khi dữ liệu an toàn không.
- RAID/controller có cache riêng hay không; cache đó có pin hoặc nguồn dự phòng không.
- Hypervisor hoặc storage controller có xác nhận flush cho guest trước khi dữ liệu xuống storage thật không.

Không thể kết luận những thuộc tính này chỉ bằng cách gọi Java API. Cần tài liệu phần cứng, cấu hình controller/hypervisor và bằng chứng kiểm thử phù hợp. Với thiết bị production, không tự ý thay đổi cache mode hoặc rút nguồn để thử nếu chưa có môi trường thử nghiệm được phê duyệt.

## 8. Đánh giá theo loại môi trường lưu trữ

| Môi trường | Điểm cần quan tâm | Cách xác minh |
|---|---|---|
| SSD/HDD cục bộ | Cache thiết bị, flush command, PLP, firmware và filesystem | Tài liệu thiết bị/controller, cấu hình OS, thử nghiệm crash có kiểm soát. |
| RAID controller | Cache write-back, battery/flash backup, chính sách flush | Cấu hình controller, trạng thái pin/cache, tài liệu nhà sản xuất. |
| Máy ảo | Guest flush có được hypervisor chuyển tiếp đúng không? | Cấu hình virtual disk, cache mode, hypervisor và storage backend. |
| Container volume | Volume thực sự nằm trên filesystem nào và có lớp overlay không? | Mount info trên host, loại volume, storage driver và cấu hình orchestrator. |
| NFS/SMB | Server xác nhận stable write hay chỉ cache? Semantics của client/server? | Phiên bản protocol, mount/share options, server implementation và test failover. |
| Cloud block storage | Semantics của flush, durability domain, replication và snapshot | Tài liệu dịch vụ, loại volume, policy và thử nghiệm khôi phục. |
| Cloud/object storage mount | Lệnh file API có được ánh xạ thành request object không? | Tài liệu adapter/provider; không mặc định `force` tương đương commit object. |

### Filesystem mạng

Với NFS, SMB hoặc filesystem mạng khác, `force()` có thể chỉ yêu cầu provider gửi dữ liệu đến server. Mức độ bền vững còn phụ thuộc server trả lời khi dữ liệu đã ở đâu, cách server cache và cách storage backend bảo vệ dữ liệu. Một response thành công từ client không tự chứng minh bản sao đã nằm trên phương tiện không bay hơi.

Mạng còn tạo ra kết quả mơ hồ: client có thể mất kết nối sau khi server đã commit nhưng trước khi client nhận phản hồi. Retry một thao tác append có thể tạo record trùng. Dùng operation ID, sequence number hoặc idempotency key để recovery nhận diện lần ghi đã được thực hiện.

### Máy ảo và container

Ứng dụng có thể thấy một đường dẫn như `/data/app` nhưng không biết nó nằm trên disk cục bộ, virtual disk, network filesystem hay volume plugin. Hãy kiểm tra từ cả góc nhìn container và host. Cấu hình cache của hypervisor hoặc storage driver có thể thay đổi ngữ nghĩa của flush.

Không xem `FileStore.name()` hoặc `FileStore.type()` là bằng chứng đầy đủ về thiết bị vật lý. Chúng hữu ích để ghi nhận thông tin provider, nhưng cần kết hợp mount table, cấu hình hạ tầng và tài liệu nền tảng.

## 9. Atomic rename và durability của tên tệp

Atomic rename/move giúp thay đổi namespace mà reader mới không quan sát một tệp đích đang được copy từng phần, khi provider hỗ trợ và thao tác nằm trong cùng filesystem. Tuy nhiên, atomicity của rename và durability của directory entry là hai vấn đề khác nhau.

Quy trình safe replace thường là:

1. Tạo tệp tạm cùng filesystem với đích.
2. Ghi đủ byte và xử lý partial write.
3. Gọi `force(true)` hoặc dùng chế độ đồng bộ phù hợp.
4. Đóng channel và xác minh payload.
5. Move tệp tạm sang tên đích với `ATOMIC_MOVE` nếu được hỗ trợ.
6. Giữ generation/backup trước đó theo retention.

Sau bước 3, nội dung tệp tạm đã được yêu cầu đồng bộ. Sau bước 5, tên đích đã được công bố theo namespace. Nhưng nếu mất điện ngay sau rename, sự tồn tại bền vững của directory entry vẫn phụ thuộc filesystem và cơ chế đồng bộ thư mục của nền tảng. Java NIO.2 không cung cấp một cách portable để force thư mục cha.

Với yêu cầu rất nghiêm ngặt, cần chọn nền tảng có hợp đồng durability được tài liệu hóa, dùng API native nếu kiến trúc cho phép và có kiểm thử power-loss phù hợp. Luôn giữ backup độc lập; atomic rename không bảo vệ khỏi lỗi thiết bị hoặc thao tác xóa nhầm sau đó.

## 10. Thiết kế thử nghiệm durability có thể lặp lại

Thử nghiệm phải có dữ liệu nhận diện được, điểm commit rõ ràng và cách phát hiện mất/hỏng record. Một test chỉ ghi vài byte rồi đọc lại ngay không đủ.

### Chuẩn bị workload thử nghiệm

Mỗi record nên có tối thiểu:

- `sequenceNumber` tăng đơn điệu.
- `operationId` duy nhất để nhận diện retry.
- `payloadLength` hoặc ranh giới record xác định.
- Payload có nội dung kiểm tra được.
- Checksum để phát hiện byte thay đổi.
- Một marker/định nghĩa commit mà ứng dụng chỉ công bố sau khi yêu cầu đồng bộ thành công.

Ví dụ cấu trúc logic:

```text
magic | version | sequence | operationId | length | payload | checksum
```

Reader recovery quét tuần tự, xác minh length trước khi cấp phát, kiểm tra checksum và sequence. Chỉ chấp nhận record hoàn chỉnh theo protocol. Record cuối bị cắt có thể được bỏ qua/cắt bỏ nếu chính sách cho phép; lỗi ở giữa file thường cần cách ly hoặc phục hồi từ snapshot/backup.

### Các cấp độ thử nghiệm

| Cấp | Cách gây lỗi | Điều kiểm tra được | Điều chưa chứng minh |
|---|---|---|---|
| Unit/fault injection | Làm writer, flush, force hoặc close ném lỗi | Xử lý ngoại lệ, cleanup, suppressed exceptions | Hành vi kernel và thiết bị thật. |
| Process crash | Dừng JVM đột ngột tại điểm ghi | Recovery sau khi tiến trình không chạy cleanup | Mất page cache hoặc mất điện. |
| OS crash/reset | Môi trường thử nghiệm reboot cưỡng bức | Filesystem recovery và dữ liệu sau kernel restart | Mọi kiểu mất nguồn và mọi lỗi thiết bị. |
| Power-loss test | Ngắt nguồn thiết bị/máy theo quy trình an toàn | Khả năng sống sót của dữ liệu qua mất nguồn | Tính đúng trên phần cứng/firmware khác. |
| Storage fault test | Ngắt kết nối, lỗi volume, failover hoặc lỗi server | Xử lý lỗi và kết quả commit mơ hồ | Mọi lỗi vật lý không được mô phỏng. |

Chỉ thực hiện reset cứng hoặc power-loss test trên thiết bị thử nghiệm, có bản sao dữ liệu và quy trình an toàn. Không thực hiện trên máy đang chạy dữ liệu thật hoặc thiết bị mà người khác đang sử dụng.

## 11. Xác định điểm chèn lỗi

Để tìm lỗi ở từng giai đoạn, thêm fault-injection hook vào writer thử nghiệm. Ví dụ, writer có thể dừng sau các bước:

1. Sau khi tạo tệp tạm.
2. Sau khi ghi header.
3. Sau một phần payload.
4. Sau khi ghi đủ payload nhưng trước force.
5. Sau force nhưng trước close.
6. Sau close và validation.
7. Sau atomic move.
8. Sau khi cập nhật manifest/pointer.

Với mỗi điểm, khởi động lại và chạy recovery. Ghi lại tệp nào còn tồn tại, checksum nào hợp lệ, generation nào được chọn và ứng dụng có báo commit đúng không.

Process crash ở các điểm này hữu ích để kiểm tra state machine. Để kiểm tra mất điện, cần test ở tầng máy/thiết bị vì kill process không xóa cache của kernel hoặc cache của storage controller.

## 12. Ví dụ ghi journal có sequence và checksum

Đoạn mã sau minh họa một record đơn giản được ghi bằng `FileChannel` rồi force. Định dạng thực tế cần bổ sung parser recovery và giới hạn dữ liệu chặt chẽ.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

void appendCommittedRecord(Path journal, long sequence, byte[] payload)
        throws IOException, NoSuchAlgorithmException {
    byte[] checksum = MessageDigest.getInstance("SHA-256").digest(payload);

    ByteBuffer record = ByteBuffer.allocate(
            Long.BYTES + Integer.BYTES + payload.length + checksum.length)
            .order(ByteOrder.BIG_ENDIAN);
    record.putLong(sequence);
    record.putInt(payload.length);
    record.put(payload);
    record.put(checksum);
    record.flip();

    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND,
            StandardOpenOption.DSYNC)) {
        while (record.hasRemaining()) {
            int written = channel.write(record);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

Ví dụ yêu cầu đồng bộ nội dung qua `DSYNC`. Nó chưa xử lý khóa nhiều writer, sequence cấp phát đồng thời, operation ID, magic/version, length limit khi đọc hoặc trường hợp record bị cắt. SHA-256 ở đây chỉ kiểm tra lỗi byte ngẫu nhiên nếu checksum được bảo vệ cùng record; nó không xác thực nguồn gốc khi kẻ tấn công có thể sửa cả payload lẫn checksum.

Nếu `write` thất bại hoặc channel đóng lỗi, caller không được đánh dấu operation là committed. Nếu kết quả ghi trên filesystem mạng không rõ ràng do mất kết nối, caller cần dùng `operationId` và recovery để xác định record đã tồn tại hay chưa trước khi retry.

## 13. Xác minh nền tảng trước khi đưa vào production

Tạo một hồ sơ môi trường lưu trữ cho mỗi deployment. Không chỉ ghi “Linux + SSD”; hãy thu thập thông tin đủ để tái hiện:

| Nhóm | Thông tin cần ghi nhận |
|---|---|
| Java | Vendor, version, build, JVM flags và filesystem provider. |
| OS/kernel | Hệ điều hành, phiên bản kernel/build, driver liên quan. |
| Filesystem | Loại filesystem, phiên bản, mount options, quota và encryption nếu có. |
| Mount/volume | Local disk, virtual disk, container volume, NFS/SMB hoặc cloud volume; đường dẫn mount. |
| Thiết bị | Model, firmware, controller, cache mode và PLP nếu có. |
| Hypervisor/storage | Cache policy, flush passthrough, replication và snapshot policy. |
| Ứng dụng | Open options, `force` policy, record protocol, lock và recovery version. |
| Backup | Tần suất, vị trí độc lập, retention và kết quả restore gần nhất. |

Trong Java, `FileStore` có thể cung cấp tên, loại và dung lượng sử dụng được:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

void printStoreInfo(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);
    System.out.println("Store name: " + store.name());
    System.out.println("Store type: " + store.type());
    System.out.println("Read-only: " + store.isReadOnly());
    System.out.println("Usable bytes: " + store.getUsableSpace());
    System.out.println("Total bytes: " + store.getTotalSpace());
}
```

Thông tin này hữu ích để ghi log chẩn đoán, nhưng không xác định đầy đủ thiết bị vật lý, mount options hoặc cache policy. Cần kết hợp công cụ quản trị của OS, hypervisor, storage platform và tài liệu nhà cung cấp.

## 14. Xây dựng durability contract

Trước khi chọn `SYNC`, `DSYNC` hoặc `force`, hãy viết hợp đồng rõ ràng cho dữ liệu:

- Khi nào API nghiệp vụ được phép trả về thành công?
- Những record nào phải sống sót sau process crash, OS crash và power loss?
- Có thể mất tối đa bao nhiêu thời gian dữ liệu (RPO)?
- Thời gian phục hồi mục tiêu là bao lâu (RTO)?
- Một thao tác retry có thể tạo record trùng không?
- Nếu write/force trả lỗi, trạng thái commit là thất bại chắc chắn hay có thể chưa xác định?
- Cần backup/replica ở failure domain nào?
- Ai xác minh restore và tần suất diễn tập là bao lâu?

Ví dụ hợp đồng cho journal giao dịch:

| Sự kiện | Cam kết mẫu |
|---|---|
| `write()` trả về nhưng chưa force | Chưa được báo giao dịch committed. |
| `force`/DSYNC hoàn tất và record checksum hợp lệ | Có thể báo committed trong failure model đã được kiểm thử. |
| Process crash sau commit | Record đã commit phải được recovery tìm thấy. |
| OS crash hoặc power loss | Chỉ cam kết nếu filesystem, driver và thiết bị đã được xác minh cho mức sự cố đó. |
| Thiết bị hỏng hoàn toàn | Cần replica/backup độc lập; force không thay thế backup. |

Hợp đồng cần nói rõ failure model. Tránh câu chung chung như “không mất dữ liệu” nếu chưa định nghĩa mất dữ liệu trong điều kiện nào.

## 15. Backup và replica không thay thế force

`force` giúp yêu cầu đồng bộ các cập nhật của một tệp trên storage path hiện tại. Backup và replica bảo vệ trước những failure domain khác, ví dụ thiết bị hỏng, xóa nhầm, lỗi phần mềm làm hỏng dữ liệu hoặc mất cả volume.

- Backup cần nằm ở failure domain đủ độc lập với dữ liệu gốc.
- Snapshot phải nhất quán với payload, index và manifest.
- Replica đồng bộ có thể chia sẻ cùng lỗi logic hoặc cùng sự cố vùng; cần hiểu failure domain.
- Backup phải được restore thử, kiểm tra checksum và bất biến nghiệp vụ.
- Mã hóa backup cần quản lý khóa độc lập để không mất khả năng giải mã.

Không xem snapshot của cùng một volume là bản backup duy nhất. Nếu volume hoặc tài khoản quản trị bị xóa/hỏng, snapshot cùng miền có thể mất theo.

## 16. Những sai lầm thường gặp

### Dùng kill process để chứng minh chống mất điện

Kernel vẫn có thể flush dữ liệu sau khi process chết. Cần tách process crash khỏi OS crash và power-loss test.

### Cho rằng force bảo vệ khỏi lỗi thiết bị

Force không sửa được SSD hỏng, controller lỗi, firmware báo sai hoặc volume bị xóa. Cần backup/replica và kiểm thử restore.

### Cho rằng filesystem journaling bảo vệ transaction nghiệp vụ

Journal filesystem giữ cấu trúc filesystem nhất quán theo chế độ của nó. Ứng dụng vẫn cần record boundary, checksum, sequence và recovery.

### Cho rằng atomic rename đồng nghĩa tên mới bền vững sau mất điện

Atomicity của namespace không tự đảm bảo directory entry đã được đồng bộ bền vững. Cần hiểu giới hạn nền tảng và có recovery.

### Chỉ kiểm thử trên máy phát triển

Production có thể dùng volume mạng, virtual disk hoặc cache policy khác. Test trên đúng stack triển khai.

### Bỏ qua kết quả commit mơ hồ trên mạng

Client có thể mất kết nối sau khi server commit. Dùng operation ID/idempotency và recovery trước khi retry.

### Benchmark chỉ đo throughput

Ghi nhanh nhưng không đáp ứng RPO là sai lựa chọn. Đo cả latency, tỷ lệ lỗi, thời gian phục hồi và khả năng restore.

## 17. Quy trình đánh giá trước production

1. Xác định failure model: process crash, OS crash, power loss, thiết bị hỏng và storage network outage.
2. Viết durability contract gồm điểm commit, RPO, RTO và hành vi retry.
3. Ghi hồ sơ Java, OS, filesystem, mount, volume, controller và thiết bị.
4. Chọn cơ chế ghi: write thường + force theo batch, DSYNC hoặc SYNC.
5. Thiết kế record framing, checksum, sequence, operation ID và recovery.
6. Tách content durability khỏi publication/rename durability.
7. Chạy unit fault injection và process-crash tests tại từng điểm ghi.
8. Chạy OS reset/power-loss/storage-fault tests trong môi trường an toàn khi yêu cầu cần mức đó.
9. Restore backup và xác minh dữ liệu bằng validator của ứng dụng.
10. Lưu kết quả, cấu hình, phiên bản và giới hạn đã biết làm bằng chứng cho release.

## Bài tập thực hành

Thiết kế một journal append-only có `sequenceNumber`, `operationId`, `length`, `payload` và checksum. Viết hai chế độ writer: channel thường kết hợp `force(false)` theo batch và channel mở với `DSYNC`. Reader recovery phải phát hiện record cuối bị cắt, checksum sai, sequence trùng và operation đã được ghi nhưng client chưa nhận phản hồi.

Tiếp theo, chạy thử trên ít nhất hai môi trường nếu có: filesystem cục bộ và volume ảo/mạng. Thu thập `FileStore`, Java runtime, OS, filesystem type, mount options và thông tin storage backend. So sánh throughput, p95/p99 latency, số record phục hồi được sau process crash và kết quả restore.

Cuối cùng, viết durability contract cho ứng dụng: nêu rõ dữ liệu nào được coi là committed, failure model nào đã kiểm thử, RPO/RTO, backup location và giới hạn chưa được xác minh. Nếu chưa thực hiện power-loss test hoặc chưa có bằng chứng về cache/flush của thiết bị, ghi rõ điều đó thay vì tuyên bố bảo đảm vượt quá bằng chứng.
