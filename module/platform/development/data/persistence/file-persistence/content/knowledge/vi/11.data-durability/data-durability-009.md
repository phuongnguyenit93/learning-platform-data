# Phân biệt lỗi tiến trình, lỗi hệ điều hành và mất nguồn

Một ứng dụng Java ghi dữ liệu vào tệp có thể gặp nhiều kiểu sự cố. Tiến trình JVM có thể bị dừng trong khi hệ điều hành vẫn hoạt động; kernel có thể crash hoặc khởi động lại; toàn bộ máy có thể mất nguồn khi dữ liệu còn nằm trong cache của thiết bị. Những sự cố này có phạm vi ảnh hưởng khác nhau, vì vậy không thể dùng một bài kiểm thử hoặc một cơ chế ghi duy nhất để chứng minh ứng dụng chịu được tất cả.

Khi chỉ tiến trình gặp lỗi, dữ liệu đã được chuyển khỏi bộ đệm Java vào page cache của hệ điều hành thường vẫn còn và kernel có thể tiếp tục ghi nó xuống thiết bị. Khi hệ điều hành crash, page cache trong RAM mất cùng kernel; dữ liệu chưa được đồng bộ có thể biến mất. Khi mất nguồn, ngoài page cache, dữ liệu còn có thể mất trong cache volatile của controller hoặc ổ đĩa. Nếu thiết bị không thực hiện đúng lệnh flush hoặc không có bảo vệ mất điện, ngay cả một lần đồng bộ đã trả về cũng cần được đánh giá theo giới hạn phần cứng.

Thiết kế lưu trữ bền vững cần xác định rõ failure model: hệ thống phải sống sót qua loại sự cố nào, dữ liệu nào được phép mất, dữ liệu nào phải phục hồi và khi nào ứng dụng được phép báo ghi thành công. Trong Java, `flush()`, `FileChannel.force()`, `FileDescriptor.sync()`, ghi tệp tạm, atomic move, journal và backup giải quyết các phần khác nhau của vấn đề. Bài học này đặt chúng vào đúng mô hình sự cố để thiết kế và kiểm thử có căn cứ.

## 1. Failure model là gì?

Failure model là mô tả những thành phần có thể hỏng, phạm vi hỏng và những trạng thái còn tồn tại sau sự cố. Với lưu trữ tệp, ba mức thường cần phân biệt là:

1. **Lỗi tiến trình (*process failure*):** JVM hoặc tiến trình ứng dụng dừng, nhưng hệ điều hành và thiết bị vẫn hoạt động.
2. **Lỗi hệ điều hành (*OS failure*):** kernel crash, panic, treo nghiêm trọng hoặc máy khởi động lại khiến bộ nhớ của kernel mất.
3. **Mất nguồn (*power loss*):** nguồn điện bị ngắt; CPU, RAM, controller và thiết bị có thể dừng đột ngột, kể cả khi hệ điều hành không kịp hoàn tất shutdown.

Ba mức này không nhất thiết là một chuỗi bắt buộc. Tiến trình có thể lỗi độc lập; OS crash thường khiến tiến trình dừng; mất nguồn có thể làm cả máy tắt. Điều quan trọng là vùng dữ liệu còn sống sau mỗi sự cố khác nhau.

| Failure model | Thành phần thường còn hoạt động | Dữ liệu có nguy cơ mất |
|---|---|---|
| Process failure | Kernel, page cache, driver, thiết bị | Buffer riêng của tiến trình; dữ liệu chưa chuyển khỏi JVM |
| OS failure | Thiết bị có thể vẫn có nguồn và giữ dữ liệu đã ghi bền | RAM của kernel, page cache, metadata chưa được ghi, thao tác filesystem dở |
| Power loss | Chỉ dữ liệu đã nằm trong môi trường lưu trữ không mất điện hoặc được bảo vệ | RAM ứng dụng/kernel, cache volatile của controller/drive, metadata và ghi dở |

Đây là mô hình khái quát. Máy ảo, container, hệ thống tệp mạng, RAID controller và thiết bị có pin dự phòng có thể làm ranh giới lỗi khác đi. Hãy ghi rõ môi trường triển khai khi xác định mức bảo đảm.

## 2. Các tầng lưu dữ liệu trong đường ghi

Một lệnh `write` không nhất thiết ghi trực tiếp vào môi trường lưu trữ không mất điện. Đường đi thường có các tầng:

```text
Ứng dụng Java
  |  byte[], BufferedOutputStream, BufferedWriter, ByteBuffer
  v
System call / FileChannel / file descriptor
  v
Kernel page cache (dirty pages)
  v
Filesystem và block layer
  v
Controller / RAID cache / device cache
  v
Môi trường lưu trữ không mất điện
```

Mỗi tầng có thể xác nhận một thao tác trước khi tầng kế tiếp đã ghi dữ liệu bền vững. `BufferedOutputStream.write()` có thể chỉ sao chép byte vào buffer Java. `flush()` đẩy byte khỏi buffer đó xuống stream bên dưới. System call ghi thường có thể hoàn tất khi kernel đã nhận dữ liệu vào page cache. Kernel writeback có thể xảy ra sau. Thiết bị cũng có thể cache lệnh ghi trước khi hoàn tất ghi vào media.

Vì vậy, cần phân biệt các mốc:

- **Đã tạo dữ liệu:** đối tượng hoặc byte tồn tại trong bộ nhớ ứng dụng.
- **Đã flush buffer ứng dụng:** byte đã được chuyển xuống lớp I/O bên dưới.
- **Đã được kernel nhận:** dữ liệu có thể đang nằm trong page cache và chưa được ghi ra thiết bị.
- **Đã yêu cầu đồng bộ:** ứng dụng gọi `force` hoặc `sync` và lời gọi trả về thành công theo hợp đồng API.
- **Đã được bảo vệ qua mất nguồn:** thiết bị và toàn bộ đường lưu trữ thực hiện đúng cam kết về cache flush hoặc power-loss protection.

Ứng dụng Java kiểm soát tốt các mốc đầu và có thể yêu cầu mốc đồng bộ. Mốc cuối phụ thuộc hệ điều hành, filesystem, driver, controller và thiết bị.

## 3. Lỗi tiến trình: JVM dừng nhưng kernel vẫn chạy

Lỗi tiến trình chỉ làm mất trạng thái thuộc tiến trình đó. Ví dụ:

- JVM bị kill bởi quản trị viên hoặc hệ thống điều phối.
- Container bị dừng trong khi host OS vẫn hoạt động.
- Tiến trình gọi `Runtime.getRuntime().halt(...)` trong tình huống kiểm thử.
- JVM crash do lỗi native hoặc runtime.
- Tiến trình bị OOM killer kết thúc.
- Ứng dụng bị lỗi logic rồi thoát đột ngột.

Khi tiến trình dừng, các buffer Java trong heap hoặc native memory của tiến trình mất. Các stream và channel có thể không được đóng; `finally`, shutdown hook và try-with-resources không được bảo đảm chạy trong mọi kiểu dừng đột ngột.

Tuy nhiên, dữ liệu đã được chuyển thành công cho kernel thường vẫn nằm trong page cache của hệ điều hành. Kernel có thể tiếp tục writeback sau khi tiến trình biến mất. Vì thế, nếu một lần `write` đã trả về, tiến trình chết ngay sau đó không nhất thiết làm mất dữ liệu vừa ghi. Điều này khác với việc dữ liệu đã bền vững qua OS crash hoặc mất nguồn.

### Ví dụ buffer còn nằm trong JVM

```java
try (BufferedOutputStream out = new BufferedOutputStream(
        Files.newOutputStream(path))) {
    out.write(payload);
    // Nếu tiến trình bị kill tại đây, byte có thể vẫn ở buffer Java.
}
```

Nếu tiến trình bị kết thúc trước `flush()` hoặc `close()`, dữ liệu còn trong `BufferedOutputStream` có thể mất vì buffer thuộc tiến trình. Khi thêm `flush()`, byte được chuyển xuống stream bên dưới; điều đó giảm nguy cơ mất do process failure, nhưng chưa chứng minh độ bền trước OS failure hoặc power loss.

### Điều gì sống sót sau process failure?

| Trạng thái tại thời điểm tiến trình chết | Kết quả thường gặp |
|---|---|
| Byte chỉ ở object hoặc buffer Java | Mất cùng tiến trình |
| Byte đã flush xuống file descriptor và system call ghi thành công | Kernel thường tiếp tục giữ và writeback dữ liệu |
| `force`/`sync` đã trả về thành công | Dữ liệu đã được yêu cầu đồng bộ theo hợp đồng nền tảng; vẫn cần xét thiết bị và loại storage |
| Tệp tạm đã ghi nhưng chưa được move | Tệp tạm có thể còn; tên đích vẫn trỏ bản cũ |
| Move đã hoàn tất | Tên đích thường trỏ bản mới; durability của thay đổi thư mục là vấn đề riêng |

## 4. Lỗi hệ điều hành: kernel và page cache bị mất

OS failure có thể là kernel panic, bugcheck, watchdog reset, hard reset hoặc crash nghiêm trọng khiến hệ điều hành không thể tiếp tục. Khi kernel dừng, RAM chứa page cache, dirty pages và một phần metadata chưa ghi ra thiết bị sẽ mất.

Một lần `write()` thành công có thể chỉ có nghĩa kernel đã nhận dữ liệu. Nếu chưa gọi cơ chế đồng bộ và OS crash trước khi writeback hoàn tất, dữ liệu đó có thể mất sau khi khởi động lại. Filesystem có thể cần replay journal hoặc thực hiện recovery để đưa cấu trúc filesystem về trạng thái nhất quán.

Filesystem journaling chủ yếu bảo vệ cấu trúc metadata của filesystem theo chế độ journaling cụ thể. Nó không tự bảo đảm một giao dịch nghiệp vụ gồm nhiều tệp được ghi nguyên tử. Ví dụ, filesystem có thể phục hồi thư mục và inode hợp lệ nhưng snapshot JSON của ứng dụng vẫn chỉ chứa một nửa nội dung.

### Vai trò của `force` và `sync`

Khi `FileChannel.force(true)` hoặc `FileDescriptor.sync()` trả về thành công trên tệp cục bộ, ứng dụng đã yêu cầu hệ thống đồng bộ các thay đổi thuộc phạm vi API. Điều này làm giảm nguy cơ mất dữ liệu do OS crash sau thời điểm đồng bộ, với giả định filesystem và thiết bị tuân thủ hợp đồng.

Nếu ứng dụng chỉ gọi `flush()`, dữ liệu có thể đã rời JVM nhưng vẫn nằm trong page cache. OS crash có thể làm mất các thay đổi chưa được ghi bền vững. Do đó, `flush()` và `force()` giải quyết hai tầng khác nhau.

## 5. Mất nguồn: phạm vi rộng hơn OS failure

Mất nguồn có thể xảy ra trong khi CPU đang xử lý, kernel đang ghi page cache, filesystem đang cập nhật metadata hoặc thiết bị đang ghi cache của nó. RAM volatile mất nội dung ngay khi nguồn điện bị ngắt. Cache volatile trong controller hoặc ổ đĩa cũng có thể mất dữ liệu chưa được bảo vệ.

Các rủi ro thường gặp:

- Dirty pages trong page cache chưa được writeback.
- Metadata filesystem chưa hoàn tất journal hoặc checkpoint.
- Một block hoặc sector mới chỉ được ghi một phần (*torn write*) theo giới hạn của thiết bị và filesystem.
- Cache ghi của controller/drive mất nội dung khi nguồn điện tắt.
- Dữ liệu và metadata được ghi theo thứ tự không như ứng dụng mong đợi.
- Tệp đã được ghi nhưng tên tệp hoặc mục thư mục chưa được lưu bền vững.

Một thiết bị có power-loss protection (PLP) có thể dùng tụ điện hoặc nguồn dự phòng để hoàn tất các ghi đang chờ. Tuy nhiên, cần xác minh PLP bao phủ những thành phần nào: NAND, DRAM cache, controller, RAID cache hay toàn bộ đường lưu trữ. Không nên suy ra thiết bị có PLP chỉ từ nhãn sản phẩm hoặc loại SSD.

### `force` không phải phép màu

`force` và `sync` yêu cầu hệ thống đồng bộ. Chúng không thể bảo vệ dữ liệu trước firmware báo hoàn tất sai, thiết bị hỏng, controller lỗi hoặc nguồn điện bị cắt trong khi thiết bị không thực hiện đúng lệnh flush. Mức bảo đảm cuối cùng là tổng hợp của API, hệ điều hành, filesystem, driver, controller và thiết bị.

Với dữ liệu quan trọng, cần xác định thiết bị có bảo vệ mất nguồn hay không, cache ghi được cấu hình thế nào và hệ thống RAID có battery-backed/write-through cache hay không. Nếu storage là mạng, cần hiểu server xác nhận một lần sync ở thời điểm nào.

## 6. Bảng so sánh ba failure model

| Khía cạnh | Process failure | OS failure | Power loss |
|---|---|---|---|
| JVM heap và buffer Java | Mất | Mất | Mất |
| Kernel page cache | Thường còn | Mất | Mất |
| Dirty pages chưa writeback | Kernel có thể ghi tiếp | Mất | Mất |
| Cache volatile của thiết bị | Thiết bị vẫn có nguồn, thường tiếp tục xử lý | Thường vẫn có nguồn nhưng phụ thuộc crash/reset | Có thể mất |
| `finally`/shutdown hook | Không được bảo đảm nếu bị kill đột ngột | Không chạy khi kernel crash | Không chạy |
| Filesystem recovery | Thường không cần do kernel vẫn chạy | Có thể cần journal replay/check | Có thể cần journal replay/check |
| `force`/`sync` đã thành công | Dữ liệu được yêu cầu đồng bộ | Bảo vệ theo hợp đồng local storage | Vẫn phụ thuộc thiết bị thực hiện flush và PLP |
| Kiểu kiểm thử phù hợp | Kill tiến trình hoặc crash child JVM | VM reset/kernel crash test | Power-cut test trong môi trường kiểm soát |

Bảng này mô tả xu hướng chung, không phải bảo đảm cho mọi filesystem hoặc thiết bị. Khi viết yêu cầu sản phẩm, hãy nêu giả định cụ thể thay vì chỉ nói “chịu crash”.

## 7. Crash consistency khác với application consistency

**Crash consistency** nói về trạng thái dữ liệu sau khi một thao tác bị ngắt ở bất kỳ thời điểm nào. Sau phục hồi, cấu trúc tệp và journal phải ở trạng thái mà chương trình có thể đọc hoặc phát hiện lỗi.

**Application consistency** nói về tính đúng đắn nghiệp vụ: các thay đổi liên quan phải cùng được áp dụng hoặc cùng bị loại bỏ theo ranh giới giao dịch. Một filesystem có thể crash-consistent nhưng dữ liệu nghiệp vụ vẫn không nhất quán.

Ví dụ, ứng dụng cập nhật hai tệp:

1. Ghi số dư tài khoản A.
2. Ghi số dư tài khoản B.
3. Ghi lịch sử chuyển tiền.

Nếu máy crash sau bước 1, từng tệp có thể vẫn là tệp hợp lệ nhưng giao dịch chuyển tiền chỉ được áp dụng một nửa. `force(true)` sau mỗi tệp không tạo ra transaction nguyên tử giữa ba tệp. Cần journal, transaction marker, copy-on-write snapshot hoặc một giao thức phục hồi ở tầng ứng dụng.

## 8. Atomicity, durability và ordering

Ba thuộc tính thường bị nhầm lẫn:

- **Atomicity:** người đọc không quan sát trạng thái trung gian của một thao tác công bố; thay đổi có vẻ xảy ra trọn vẹn hoặc không xảy ra theo hợp đồng của thao tác.
- **Durability:** sau khi hệ thống xác nhận commit, dữ liệu vẫn còn qua failure model đã cam kết.
- **Ordering:** các ghi phụ thuộc được đưa ra lưu trữ theo thứ tự cần thiết để phục hồi.

Ví dụ, atomic rename giúp thay tên tệp từ bản cũ sang bản mới trong một thao tác nguyên tử theo provider. Nhưng nếu nội dung tệp tạm chưa được force trước rename, có thể tên đích đã trỏ đến nội dung chưa bền vững. Ngược lại, force tệp tạm trước khi move làm dữ liệu tệp được đồng bộ, nhưng chưa chắc mục thư mục mới đã bền vững sau power loss.

Một quy trình thay snapshot thường cần thứ tự:

1. Tạo tệp tạm trong cùng thư mục với đích.
2. Ghi hết dữ liệu và flush mọi buffer ứng dụng.
3. Gọi `force(true)` trên tệp tạm.
4. Kiểm tra schema, version và checksum.
5. Công bố bằng `ATOMIC_MOVE` nếu provider hỗ trợ.
6. Đồng bộ metadata thư mục theo cơ chế nền tảng nếu yêu cầu durability bao gồm rename.

Java NIO không cung cấp một cách `fsync` thư mục di động trên mọi hệ điều hành. Hãy ghi rõ giới hạn này trong thiết kế và kiểm thử trên nền tảng đích.

## 9. Mức bảo đảm của các API Java

| API | Bảo vệ chính | Không tự bảo đảm |
|---|---|---|
| `BufferedOutputStream.flush()` | Byte rời buffer của ứng dụng | Dữ liệu đã bền vững trên thiết bị |
| `FileOutputStream.close()` | Hoàn tất/giải phóng stream | Commit nghiệp vụ hoặc power-loss durability tuyệt đối |
| `FileDescriptor.sync()` | Yêu cầu đồng bộ dữ liệu và thuộc tính gắn với descriptor | Transaction nhiều tệp, directory fsync portable, thiết bị hỏng |
| `FileChannel.force(false)` | Yêu cầu đồng bộ nội dung tệp | Metadata không cần cho đọc lại, thư mục cha, transaction |
| `FileChannel.force(true)` | Yêu cầu đồng bộ nội dung và metadata của tệp | Metadata thư mục, nhiều tệp nguyên tử, firmware lỗi |
| `Files.move(..., ATOMIC_MOVE)` | Yêu cầu thao tác move nguyên tử theo provider | Durability của dữ liệu chưa force hoặc directory entry |
| Backup | Bản sao để phục hồi khi nguồn hỏng/mất | Tính nhất quán nếu backup được tạo khi dữ liệu đang thay đổi không có snapshot protocol |

API phải được dùng theo đúng thứ tự. Nếu có buffer, flush trước force/sync. Nếu cần atomic replace, force bản tạm trước khi move. Nếu cần phục hồi giao dịch nhiều record, cần commit marker và replay protocol.

## 10. Ví dụ: ghi một snapshot có thể phục hồi

Ví dụ sau ghi byte đã được serialize vào tệp tạm, đồng bộ nội dung và metadata tệp, sau đó yêu cầu atomic move. Nó minh họa trình tự; hành vi thay thế tệp đích đã tồn tại và độ bền của directory entry vẫn phải được xác minh trên provider triển khai.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishSnapshot(Path target, byte[] encoded)
        throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, ".snapshot-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        validateSnapshot(temp);
        Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE);
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
```

`validateSnapshot` đại diện cho việc đọc lại và kiểm tra định dạng. Mã mẫu không thêm `REPLACE_EXISTING`; khi dùng `ATOMIC_MOVE`, cách xử lý đích đã tồn tại phụ thuộc provider. Nếu cần thay thế tên đích hiện hữu, phải xác minh hành vi cụ thể và không âm thầm chuyển sang copy/delete khi yêu cầu atomicity là bắt buộc. Trong production, cleanup trong `finally` cần bảo đảm lỗi xóa tệp tạm không che lỗi chính; đồng thời phải có quy trình dọn tệp mồ côi vì `finally` không chạy khi OS crash hoặc power loss.

Quy trình này giảm nguy cơ công bố một snapshot đang ghi dở. Để chống mất nguồn ở mức cao hơn, còn cần đánh giá việc đồng bộ directory entry sau move và khả năng thiết bị thực hiện lệnh flush.

## 11. Journal và commit marker

Với dữ liệu cập nhật liên tục, journal append-only có thể giúp phục hồi sau khi snapshot cũ được tạo. Một bản ghi journal thường gồm:

```text
+----------+----------+----------+----------------+----------+
| length   | sequence | type     | payload        | checksum |
+----------+----------+----------+----------------+----------+
```

Một giao dịch có thể gồm nhiều record và một commit marker. Khi ghi:

1. Ghi các record dữ liệu của giao dịch.
2. Ghi commit marker liên kết với transaction ID hoặc sequence cuối.
3. Gọi `force`/`sync` theo chính sách durability.
4. Chỉ xác nhận giao dịch sau khi đồng bộ thành công.

Khi phục hồi, chỉ áp dụng giao dịch có đủ record, checksum đúng và commit marker hợp lệ. Phần cuối journal bị cắt có thể được bỏ qua hoặc truncate về ranh giới hợp lệ theo chính sách. Lỗi checksum ở giữa journal cần được xử lý nghiêm túc; bỏ qua rồi áp dụng các record sau có thể tạo trạng thái sai.

Nếu `force` báo lỗi, trạng thái commit có thể chưa rõ: một phần hoặc toàn bộ byte có thể đã đến thiết bị nhưng caller không nhận xác nhận. Dùng transaction ID và thao tác idempotent để lần khởi động sau có thể kiểm tra và quyết định có áp dụng lại hay không.

## 12. Tính nhất quán của nhiều tệp

Một thao tác cập nhật nhiều tệp không trở thành transaction chỉ vì từng tệp đều được force. Ví dụ, dữ liệu chính được cập nhật nhưng index chưa cập nhật; hoặc manifest đã trỏ đến generation mới nhưng snapshot mới chưa được force.

Các cách thiết kế thường dùng:

- **Write-ahead log:** ghi ý định/thay đổi vào journal bền vững trước khi cập nhật cấu trúc chính.
- **Copy-on-write:** tạo phiên bản dữ liệu mới, xác minh rồi đổi một con trỏ/manifest để công bố.
- **Manifest có generation:** ghi snapshot bất biến theo generation rồi cập nhật manifest hiện hành.
- **Index có thể tái tạo:** coi journal là nguồn chuẩn, index chỉ là dữ liệu dẫn xuất và có thể dựng lại.

Mỗi thiết kế cần chỉ rõ thứ tự force và điểm commit. Không nên giả định thứ tự lời gọi Java tự động tương đương thứ tự bền vững trên thiết bị nếu không có cơ chế đồng bộ phù hợp.

## 13. Backup và failure domain

Backup giải quyết các sự cố rộng hơn crash consistency của một lần ghi: hỏng thiết bị, xóa nhầm, ransomware, lỗi phần mềm kéo dài hoặc mất toàn bộ máy. Tuy nhiên, backup cũng cần được tạo nhất quán.

Một bản sao được tạo khi writer đang thay đổi nhiều tệp có thể chứa các phiên bản không khớp nhau. Dùng snapshot của filesystem, khóa writer, manifest generation hoặc quy trình dừng ghi ngắn hạn để xác định một điểm nhất quán. Backup nên có checksum, metadata về sequence/version và kiểm thử restore định kỳ.

Hãy tách failure domain:

- Bản sao khác thư mục nhưng cùng ổ đĩa không bảo vệ khi ổ đĩa hỏng.
- Bản sao khác phân vùng nhưng cùng thiết bị vẫn có thể mất cùng lúc.
- Bản sao trên máy khác nhưng cùng nguồn điện hoặc cùng storage backend vẫn có failure domain chung.
- Bản sao offline hoặc immutable giúp giảm nguy cơ bị sửa/xóa cùng dữ liệu chính.

Backup chưa được restore thử không phải bằng chứng đầy đủ rằng hệ thống có thể phục hồi. Cần đo cả RPO và RTO thực tế.

## 14. Kiểm thử process failure

Process failure có thể kiểm thử mà không cần làm sập hệ điều hành. Tạo một thư mục tạm và một tiến trình con chuyên ghi dữ liệu; dừng tiến trình con tại các điểm xác định:

- Sau khi ghi vào buffer Java nhưng trước flush.
- Sau flush nhưng trước force/sync.
- Sau force/sync nhưng trước khi trả kết quả cho caller.
- Sau khi ghi tệp tạm nhưng trước move.
- Sau move nhưng trước khi cập nhật trạng thái ở tầng gọi.

Sau khi tiến trình con dừng, tiến trình kiểm thử khác mở lại tệp và xác minh trạng thái. Có thể dùng `Process.destroyForcibly()` để dừng child process trên các nền tảng được hỗ trợ; không dựa vào shutdown hook để cleanup trong bài kiểm thử này.

Mục tiêu là xác minh dữ liệu còn trong buffer Java bị mất nếu tiến trình chết trước flush, còn dữ liệu đã được kernel nhận thường vẫn có thể được writeback. Nếu cần kiểm tra hành vi sau force, hãy xác minh nội dung và giao thức khởi động lại, nhưng không coi kết quả process kill là kiểm thử OS crash.

## 15. Kiểm thử OS failure

OS failure cần làm mất trạng thái kernel, vì vậy chỉ kill tiến trình không đủ. Có thể dùng máy ảo thử nghiệm hoặc môi trường chuyên biệt để mô phỏng kernel crash/reset sau từng điểm:

- Sau write nhưng trước force.
- Sau force nhưng trước commit marker hoặc move.
- Sau commit marker và force.
- Sau atomic move nhưng trước bước đồng bộ directory metadata nếu nền tảng có bước đó.

Sau khi máy ảo khởi động lại, kiểm tra filesystem recovery, snapshot, journal và index. Kết quả cần phù hợp với failure model: dữ liệu chưa force có thể mất; dữ liệu đã force trên local storage được kỳ vọng sống sót theo hợp đồng nền tảng; giao dịch chưa commit không được áp dụng một phần.

Không dùng một lần reboot sạch như kiểm thử OS crash. Shutdown bình thường cho hệ điều hành thời gian flush cache và hoàn tất metadata, nên không đại diện cho kernel panic hoặc hard reset.

## 16. Kiểm thử mất nguồn

Power-loss testing có rủi ro làm hỏng thiết bị hoặc môi trường thử nghiệm. Chỉ thực hiện trong hệ thống cô lập, có dữ liệu giả và phương án khôi phục. Các phương pháp có thể gồm:

- Thiết bị thử nghiệm có bộ điều khiển cắt nguồn được thiết kế cho power-fail testing.
- Máy thử nghiệm có nguồn điện được kiểm soát và quy trình lặp lại chính xác.
- Kiểm thử theo tài liệu và công cụ của nhà cung cấp filesystem/storage.
- Fault-injection ở tầng block device hoặc virtual storage, nếu môi trường hỗ trợ và mô hình mô phỏng được hiểu rõ.

Kiểm thử cần cắt nguồn ở nhiều thời điểm trong chuỗi ghi, sau đó khởi động lại và xác minh filesystem, dữ liệu, checksum, sequence và transaction marker. Một lần mất nguồn ngẫu nhiên không đủ; cần nhiều lần lặp vì thời điểm ghi và trạng thái cache có thể khác nhau.

Đừng gọi `Process.destroyForcibly()`, `Runtime.halt()` hoặc dừng container là power-loss test. Các thao tác đó chỉ dừng tiến trình hoặc workload trong khi host kernel và thiết bị vẫn có nguồn.

## 17. Ma trận kiểm thử và tiêu chí chấp nhận

| Kiểm thử | Cách tạo sự cố | Tiêu chí chấp nhận |
|---|---|---|
| Process kill trước flush | Dừng child JVM sau `write` vào buffer | Không báo commit; bản cũ hoặc trạng thái phục hồi hợp lệ vẫn còn |
| Process kill sau flush | Dừng child JVM sau flush, trước force | Không giả định đã bền qua OS crash; process restart trên cùng OS có thể thấy byte kernel đã nhận |
| Process kill sau force | Dừng child JVM ngay sau force thành công | Nội dung được đọc lại đúng trong cùng hệ điều hành và storage cục bộ theo hợp đồng |
| OS crash trước force | Reset VM/kernel khi dirty data chưa force | Chấp nhận mất phần chưa commit; phục hồi không áp dụng dữ liệu dở |
| OS crash sau force | Reset VM/kernel sau force thành công | Dữ liệu đã commit còn theo giả định local filesystem/provider |
| Power loss sau force | Cắt nguồn thiết bị thử nghiệm sau force | Đánh giá thiết bị có thực hiện đúng flush/PLP; dữ liệu commit phải đạt cam kết đã công bố |
| Crash giữa hai tệp | Dừng sau khi force tệp đầu, trước tệp thứ hai | Recovery áp dụng hoặc loại toàn bộ giao dịch theo protocol |
| Backup restore | Khôi phục backup vào môi trường riêng | Snapshot, journal, index và sequence nhất quán; dịch vụ đọc được |

Tiêu chí phải được xác định trước khi chạy. Ví dụ, nếu sản phẩm cho phép mất tối đa một giây dữ liệu, kiểm thử phải đo khoảng dữ liệu thực sự mất và so sánh với RPO; không chỉ đánh dấu pass khi ứng dụng khởi động lại được.

## 18. Ghi nhận trạng thái và báo thành công

Một API repository không nên trả về thành công ngay sau khi `write()` nếu cam kết của nó là dữ liệu đã bền vững. Hãy xác định hợp đồng:

- `written`: byte đã được chuyển xuống lớp I/O bên dưới.
- `flushed`: buffer ứng dụng đã được đẩy.
- `durable`: thao tác đồng bộ đã trả về thành công theo failure model được công bố.
- `committed`: toàn bộ giao dịch đã đạt ranh giới commit và có thể được phục hồi theo protocol.

Các trạng thái này không nhất thiết cần xuất hiện thành enum trong API công khai, nhưng phải rõ trong thiết kế. Nếu `force` ném lỗi, trạng thái giao dịch có thể là *uncertain*: dữ liệu có thể đã được ghi một phần hoặc toàn bộ nhưng caller chưa nhận được xác nhận. Khi đó, dùng transaction ID để truy vấn trạng thái sau phục hồi thay vì retry mù một thao tác không idempotent.

Log vận hành nên ghi transaction ID, sequence, thời điểm force, kết quả move và lỗi I/O. Tránh ghi payload nhạy cảm. Những thông tin này giúp xác định sự cố xảy ra trước hay sau ranh giới commit.

## 19. Các giả định cần ghi trong thiết kế

Một tài liệu thiết kế lưu trữ nên nêu rõ:

- Hệ thống phải chịu process failure, OS failure hay cả power loss.
- Loại storage: local disk, SSD/NVMe, RAID, VM disk hay network filesystem.
- API đồng bộ được dùng và thời điểm gọi.
- Thiết bị có volatile write cache hay PLP; cấu hình cache được quản lý bởi ai.
- Mức atomicity của rename/move trên provider mục tiêu.
- Cách đồng bộ directory metadata nếu yêu cầu.
- RPO/RTO và lượng dữ liệu tối đa được phép mất.
- Quy trình replay journal, phục hồi snapshot và restore backup.
- Cách kiểm thử crash ở từng failure domain.

Nếu không thể bảo đảm power-loss durability trên storage hiện tại, hãy nói rõ hệ thống chỉ cam kết mức thấp hơn. Một cam kết chính xác và có thể kiểm thử hữu ích hơn một tuyên bố “không mất dữ liệu” không có giả định kỹ thuật.

## 20. Checklist cuối cùng

Trước khi phát hành một cơ chế lưu trữ, hãy kiểm tra:

- Đã phân biệt process failure, OS failure và power loss trong yêu cầu chưa?
- Đã biết dữ liệu đang ở buffer Java, page cache hay thiết bị tại từng bước chưa?
- Buffer ứng dụng được flush trước `force`/`sync` chưa?
- Chỉ xác nhận commit sau khi đồng bộ và commit protocol hoàn tất chưa?
- Snapshot được ghi tạm và công bố theo atomicity mà provider thực sự hỗ trợ chưa?
- Metadata thư mục và giới hạn `fsync` đa nền tảng đã được đánh giá chưa?
- Journal có sequence, framing, checksum và commit marker chưa?
- Giao dịch nhiều tệp có thể phục hồi toàn bộ hoặc loại bỏ toàn bộ không?
- Thiết bị và network filesystem có đáp ứng failure model đã cam kết không?
- Process kill, OS crash và power-loss được kiểm thử riêng chưa?
- Backup đã được restore thử và đo RPO/RTO chưa?
- Lỗi đồng bộ và trạng thái commit chưa rõ có được xử lý an toàn không?

Lỗi tiến trình làm mất bộ nhớ của tiến trình nhưng thường để kernel tiếp tục xử lý dữ liệu đã nhận. Lỗi hệ điều hành làm mất page cache và các trạng thái kernel chưa được đồng bộ. Mất nguồn còn có thể làm mất cache volatile trong controller hoặc thiết bị. Khi phân biệt đúng ba failure model, ứng dụng Java có thể chọn mức flush, `force`/`sync`, journal, atomic replacement, backup và kiểm thử tương ứng; từ đó đưa ra cam kết độ bền dữ liệu cụ thể, có giới hạn và có thể xác minh.
