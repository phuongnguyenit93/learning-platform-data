# Thiết kế bản ghi xóa và vòng đời dữ liệu

Trong một kho dữ liệu lưu bằng tệp, xóa một bản ghi không đơn giản là gọi `Files.delete()` lên tệp chứa bản ghi đó. Khi ứng dụng xóa một đối tượng, nhiều thành phần có thể vẫn giữ bản sao: snapshot, nhật ký, chỉ mục, cache trong bộ nhớ, bản backup hoặc bản sao được xuất ra nơi khác. Nếu chỉ xóa tệp hiện tại, một lần khôi phục snapshot cũ có thể đưa dữ liệu trở lại. Nếu xóa dấu vết quá sớm, hệ thống cũng mất khả năng phân biệt một bản ghi chưa từng tồn tại với một bản ghi đã bị xóa.

Một cách giải quyết là ghi **tombstone** (bản ghi đánh dấu xóa). Tombstone biểu thị rằng một định danh đã bị xóa tại một phiên bản hoặc vị trí thứ tự xác định. Ứng dụng dùng dấu này để ẩn bản ghi khỏi truy vấn thông thường, ngăn dữ liệu cũ được phát lại và quyết định khi nào có thể xóa vật lý. Tombstone là một phần của mô hình lưu trữ, vì vậy cần thiết kế cùng định dạng bản ghi, nhật ký, snapshot, backup và quy tắc phục hồi.

Trong Java, `Path` và `Files` giúp tổ chức các tệp dữ liệu; `FileChannel` hỗ trợ ghi, khóa và yêu cầu đồng bộ; các quy tắc phiên bản, số thứ tự và kiểm tra toàn vẹn giúp xác định trạng thái nào còn hợp lệ sau sự cố. Bài học này tập trung vào cách quản lý vòng đời từ khi bản ghi còn hoạt động đến khi được đánh dấu xóa, hết thời hạn lưu giữ và được xóa vật lý.

## 1. Xóa logic và xóa vật lý

Hai thao tác thường được gọi chung là “xóa” nhưng có mục tiêu khác nhau:

- **Xóa logic (*logical delete*):** ghi nhận rằng bản ghi không còn được xem là hoạt động. Dữ liệu có thể vẫn còn trên đĩa để hỗ trợ phục hồi, kiểm toán, đồng bộ hoặc tuân thủ thời hạn lưu giữ.
- **Xóa vật lý (*physical purge*):** loại dữ liệu khỏi các vị trí lưu trữ thuộc phạm vi quản lý, theo chính sách đã xác định. Tùy thiết bị và hệ thống tệp, việc xóa tên tệp không đồng nghĩa mọi bit cũ lập tức bị ghi đè.

Ví dụ, một bản ghi khách hàng có thể chuyển từ trạng thái hoạt động sang đã xóa. Truy vấn thông thường không trả về bản ghi đó, nhưng nhật ký vẫn có một sự kiện xóa để khi phục hồi snapshot cũ, hệ thống biết phải giữ bản ghi ở trạng thái đã xóa. Sau thời hạn khôi phục, dữ liệu có thể được đưa vào quy trình purge. Tombstone có thể tiếp tục được giữ ở dạng rút gọn cho đến khi mọi bản sao cũ có khả năng làm sống lại dữ liệu đã hết hạn.

| Khía cạnh | Xóa logic | Xóa vật lý |
|---|---|---|
| Mục đích | Thay đổi trạng thái nghiệp vụ và ngăn truy cập thông thường | Loại bỏ dữ liệu khỏi các vùng lưu trữ được xác định |
| Dữ liệu chính | Có thể vẫn còn để phục hồi hoặc đối chiếu | Nội dung thuộc phạm vi purge được loại bỏ theo chính sách |
| Khả năng hoàn tác | Có thể cho phép khôi phục trong thời hạn nhất định | Thường không thể hoàn tác nếu không còn bản sao |
| Tác động đến backup | Tombstone cần được áp dụng khi khôi phục backup cũ | Backup chứa dữ liệu có thể cần hết hạn, được cập nhật hoặc xử lý riêng |
| Bằng chứng hoàn tất | Tombstone đã được ghi và xác nhận theo giao thức | Các bước purge và kiểm tra kết quả đã hoàn tất |

Không nên coi `Files.delete(path)` là toàn bộ quy trình xóa dữ liệu. Phương thức này xóa mục tệp theo ngữ nghĩa của hệ thống tệp; nó không tự cập nhật nhật ký, snapshot, backup, chỉ mục hay bản sao bên ngoài.

## 2. Tombstone biểu diễn điều gì?

Tombstone là một sự kiện hoặc bản ghi trạng thái có ý nghĩa: **định danh này đã bị xóa ở phiên bản này**. Nó cần đủ thông tin để hệ thống xác định đối tượng bị xóa, thứ tự của thao tác xóa và phiên bản dữ liệu mà thao tác đó áp dụng.

Một cấu trúc tham khảo:

```json
{
  "recordType": "TOMBSTONE",
  "formatVersion": 1,
  "key": "customer:42",
  "generation": 3,
  "targetRevision": 12,
  "sequence": 781,
  "deletedAt": "2026-12-09T02:30:00Z",
  "requestId": "delete-req-9f21"
}
```

Ý nghĩa của các trường:

- `recordType` phân biệt sự kiện xóa với bản ghi dữ liệu thông thường.
- `formatVersion` xác định cách giải mã tombstone.
- `key` là định danh ổn định của đối tượng bị xóa.
- `generation` phân biệt các vòng đời khác nhau nếu một khóa có thể được tạo lại.
- `targetRevision` cho biết phiên bản dữ liệu mà thao tác xóa nhắm tới.
- `sequence` là thứ tự tăng dần trong nhật ký hoặc kho dữ liệu.
- `deletedAt` phục vụ kiểm toán và tính thời hạn lưu giữ; nó không nên là nguồn duy nhất để xác định thứ tự cập nhật.
- `requestId` giúp nhận diện yêu cầu lặp khi bên gọi thử lại sau timeout.

Không phải hệ thống nào cũng cần tất cả trường trên. Hãy chọn trường tối thiểu đủ để phục hồi và thực thi chính sách. Ví dụ, kho đơn tiến trình có thể chỉ cần khóa, generation và sequence. Nếu có nhiều nguồn ghi hoặc nhiều bản sao, thông tin nguồn, phiên bản hoặc transaction ID có thể cần thiết.

Không dùng riêng timestamp để quyết định bản ghi nào mới hơn. Đồng hồ giữa các máy có thể lệch, thời gian có thể bị chỉnh lại và hai sự kiện có thể có cùng độ phân giải thời gian. Số thứ tự do kho dữ liệu cấp, revision tăng dần hoặc một quy tắc so sánh phiên bản rõ ràng đáng tin cậy hơn cho thứ tự áp dụng.

`deletedAt` cũng không nên mặc nhiên là thời điểm purge. Thời điểm xóa logic, thời điểm hết thời hạn khôi phục và thời điểm xóa vật lý là ba mốc khác nhau. Nếu chính sách lưu giữ cần một mốc bắt đầu riêng, hãy biểu diễn rõ ràng, chẳng hạn `purgeEligibleAt`, và tính nó theo chính sách đã công bố.

## 3. Vòng đời bản ghi

Một vòng đời phổ biến có thể mô tả bằng các trạng thái sau:

```text
             tạo / ghi
   [ABSENT] -----------> [ACTIVE]
                            |
                            | ghi tombstone và xác nhận
                            v
                       [TOMBSTONED]
                            |
                            | hết retention, không có hold,
                            | mọi bản sao cũ đã được xử lý
                            v
                     [PURGE_ELIGIBLE]
                            |
                            | purge dữ liệu và xác minh
                            v
                        [PURGED]
```

Các trạng thái có ý nghĩa vận hành:

| Trạng thái | Ý nghĩa | Quy tắc đọc và ghi |
|---|---|---|
| `ABSENT` | Chưa có bản ghi hoặc chưa có bằng chứng tồn tại | Có thể tạo mới nếu định danh chưa bị giữ bởi tombstone còn hiệu lực |
| `ACTIVE` | Bản ghi đang hoạt động | Được truy vấn và cập nhật theo revision |
| `TOMBSTONED` | Đã xóa logic | Bị ẩn khỏi truy vấn thông thường; cập nhật cũ không được tự làm sống lại |
| `PURGE_ELIGIBLE` | Đủ điều kiện bắt đầu purge | Phải kiểm tra retention, legal hold và các bản sao liên quan trước khi xóa |
| `PURGED` | Nội dung thuộc phạm vi purge đã được xử lý | Giữ lại bằng chứng hoặc marker tối thiểu nếu cần ngăn phục hồi dữ liệu cũ |

`PURGE_ELIGIBLE` là trạng thái đủ điều kiện, không phải bằng chứng purge đã xong. Nếu tiến trình dừng giữa lúc xóa tệp, lần chạy tiếp theo phải có thể tiếp tục hoặc xác minh trạng thái mà không đánh dấu nhầm là hoàn tất.

Một số hệ thống cần trạng thái bổ sung như `LEGAL_HOLD`, `PURGING` hoặc `RESTORE_PENDING`. Có thể mô hình hóa hold thành thuộc tính độc lập thay vì trạng thái loại trừ; điều quan trọng là mọi đường chuyển sang purge đều kiểm tra hold. Nếu đối tượng đang được giữ theo yêu cầu pháp lý hoặc nghiệp vụ, bộ lập lịch không được xóa nó dù thời hạn thông thường đã hết.

## 4. Ghi tombstone bền vững trước khi xác nhận xóa

Nếu ứng dụng xóa tệp dữ liệu trước rồi mới ghi tombstone, một sự cố ở giữa có thể khiến hệ thống không còn dữ liệu và cũng không có dấu hiệu cho biết bản ghi đã bị xóa. Ngược lại, nếu tombstone đã được ghi và xác nhận trước khi dọn dữ liệu, lần phục hồi có thể biết phải tiếp tục coi bản ghi là đã xóa.

Một trình tự an toàn thường là:

1. Lấy khóa hoặc cơ chế điều phối để tuần tự hóa thay đổi đối với định danh đó.
2. Đọc trạng thái và revision hiện tại; kiểm tra yêu cầu xóa có còn hợp lệ không.
3. Tạo tombstone chứa khóa, generation, revision đích và sequence mới.
4. Ghi đầy đủ tombstone vào nhật ký hoặc tệp trạng thái.
5. Yêu cầu đồng bộ dữ liệu theo cam kết độ bền của kho, ví dụ `FileChannel.force(true)`.
6. Chỉ sau khi thao tác ghi và đồng bộ thành công mới xác nhận yêu cầu xóa đã được chấp nhận.
7. Dọn dữ liệu hoạt động hoặc đưa dữ liệu vào vùng chờ purge theo chính sách.

Nếu bước đồng bộ thất bại, ứng dụng không được trả về trạng thái “đã xóa bền vững”. Có thể trả lỗi để bên gọi thử lại. Vì phản hồi có thể bị mất sau khi ghi thành công, thao tác xóa cần idempotent: cùng một `requestId` hoặc cùng mục tiêu xóa khi thử lại không tạo ra nhiều hiệu ứng nghiệp vụ khác nhau.

Ghi tombstone là một giao dịch dữ liệu. Nếu xóa một đối tượng liên quan đến nhiều tệp hoặc nhiều chỉ mục, cần xác định ranh giới giao dịch. Có thể ghi một sự kiện xóa chính chứa transaction ID rồi tái tạo các chỉ mục từ nhật ký; hoặc dùng bản ghi prepare/commit để phục hồi biết giao dịch đã hoàn tất hay chưa. Không nên giả định nhiều lần gọi `Files.delete()` trên nhiều tệp là một giao dịch nguyên tử.

## 5. Định dạng nhật ký và kiểm tra bản ghi xóa

Tombstone thường được ghi nối tiếp trong nhật ký để giữ lịch sử thay đổi. Một bản ghi có thể có khung nhị phân gồm độ dài, payload và checksum:

```text
+----------+----------------------+------------+
| length   | tombstone payload    | checksum   |
+----------+----------------------+------------+
```

Trường `length` cho biết số byte payload; checksum giúp phát hiện payload bị thay đổi hoặc ghi thiếu. Payload có thể là JSON UTF-8 hoặc định dạng nhị phân có phiên bản. Khi đọc, ứng dụng cần:

- Kiểm tra độ dài nằm trong giới hạn cho phép trước khi cấp phát bộ nhớ.
- Xác minh đủ số byte payload và checksum.
- Kiểm tra `formatVersion`, kiểu sự kiện và trường bắt buộc.
- Xác minh key, generation, revision và sequence hợp lệ.
- Phát hiện sequence trùng, lùi hoặc nhảy theo quy tắc của kho.
- Không áp dụng bản ghi chưa hoàn chỉnh như một sự kiện xóa đã commit.

Ví dụ sau minh họa việc đóng khung và nối một tombstone đã được tuần tự hóa vào nhật ký. Mã giả định ứng dụng đã giữ khóa trong JVM cho kho tương ứng; tệp khóa liên tiến trình có tên ổn định và mọi tiến trình ghi đều tuân theo cùng giao thức.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32C;

static byte[] frame(byte[] payload) {
    CRC32C crc = new CRC32C();
    crc.update(payload, 0, payload.length);

    ByteBuffer frame = ByteBuffer.allocate(
            Integer.BYTES + payload.length + Integer.BYTES);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.putInt((int) crc.getValue());
    return frame.array();
}

static void appendTombstone(
        Path journal, Path lockPath, byte[] encodedTombstone)
        throws IOException {
    byte[] bytes = frame(encodedTombstone);

    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock();
         FileChannel log = FileChannel.open(
                journal,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.APPEND)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            log.write(buffer);
        }
        log.force(true);
    }
}
```

Hàm nhận `encodedTombstone` đã được tuần tự hóa và kiểm tra ở lớp gọi. `frame` thêm độ dài và CRC32C. `appendTombstone` khóa một tệp riêng ổn định, ghi hết khung rồi yêu cầu đồng bộ nhật ký trước khi trả về. Trong triển khai thực tế, cần thêm khóa trong JVM vì các vùng khóa tệp chồng lấn trong cùng tiến trình có thể gây `OverlappingFileLockException`; cần tạo thư mục cha, giới hạn kích thước payload và xử lý trường hợp không hỗ trợ khóa trên hệ thống tệp mục tiêu.

`CRC32C` có sẵn từ Java 9. Nếu ứng dụng phải chạy trên Java 8, có thể dùng `CRC32` hoặc một thư viện checksum tương thích, nhưng cần cố định thuật toán trong đặc tả định dạng để mọi phiên bản chương trình tính và kiểm tra cùng một cách.

Khi phục hồi, nếu phần cuối nhật ký bị cắt cụt, có thể dừng tại ranh giới bản ghi hợp lệ cuối cùng và xử lý phần đuôi theo chính sách. Nếu checksum sai ở giữa nhật ký, không được bỏ qua tùy tiện rồi áp dụng các sự kiện phía sau vì chúng có thể phụ thuộc vào trạng thái đã mất. Hãy giữ tệp lỗi để điều tra và phục hồi từ snapshot hoặc backup đã xác minh.

## 6. Đọc dữ liệu khi có tombstone

Khi dựng trạng thái hiện hành từ snapshot và nhật ký, ứng dụng phải hợp nhất các sự kiện theo thứ tự xác định. Với cùng một key và generation, bản ghi có sequence hoặc revision mới hơn sẽ quyết định trạng thái hiện tại theo quy tắc xung đột đã chọn.

Ví dụ:

| Sequence | Sự kiện | Revision | Kết quả sau khi áp dụng |
|---:|---|---:|---|
| 100 | `PUT customer:42` | 10 | Bản ghi hoạt động |
| 108 | `UPDATE customer:42` | 11 | Bản ghi hoạt động ở revision 11 |
| 115 | `DELETE customer:42` | 12 | Tombstone có hiệu lực; bản ghi bị ẩn |
| 117 | `UPDATE customer:42` | 11 | Bị từ chối vì là cập nhật cũ |

Truy vấn thông thường nên loại bản ghi đã bị tombstone. Các thao tác quản trị hoặc phục hồi có thể đọc tombstone để kiểm toán, xử lý retention hoặc kiểm tra trạng thái. Không nên trả dữ liệu đã xóa cho luồng đọc thông thường chỉ vì tệp payload cũ vẫn còn trên đĩa.

Nếu snapshot chứa bản ghi `ACTIVE` nhưng nhật ký mới hơn có tombstone tương ứng, trạng thái cuối phải là `TOMBSTONED`. Nếu snapshot đã chứa tombstone đến sequence 115, chỉ cần phát lại các sự kiện sau 115. Đây là lý do sequence của snapshot và nhật ký phải được quản lý nhất quán.

## 7. Tránh làm sống lại dữ liệu cũ

Một lỗi phổ biến là tombstone bị loại bỏ trước khi mọi bản sao cũ không còn khả năng được phát lại. Khi đó, snapshot hoặc backup cũ có thể chứa bản ghi hoạt động mà hệ thống không còn dấu xóa để phủ định nó. Bản ghi bị xóa xuất hiện trở lại dù người dùng không tạo mới.

Để tránh tình huống này:

1. Gắn tombstone với key và generation cụ thể.
2. Dùng sequence hoặc revision để phân biệt thao tác mới và thao tác cũ.
3. Khi phục hồi backup, phát lại các tombstone có thứ tự sau snapshot trước khi mở truy vấn và ghi.
4. Giữ tombstone cho đến khi mọi snapshot, segment, replica hoặc backup có thể được dùng để phục hồi đều đã chứa trạng thái xóa hoặc đã hết hạn theo chính sách.
5. Nếu cần loại tombstone khỏi nhật ký chi tiết, giữ watermark hoặc marker rút gọn đủ để ngăn dữ liệu cũ được nhập trở lại.

### Tái tạo cùng một định danh

Một số nghiệp vụ cho phép tạo lại đối tượng với cùng key sau khi xóa. Khi đó, tombstone cũ không được che khuất bản ghi mới hợp lệ, nhưng bản ghi mới cũng không được dùng để hợp thức hóa một cập nhật cũ.

Có thể dùng `generation` tăng dần mỗi khi một vòng đời mới bắt đầu. Ví dụ, `customer:42` ở generation 3 đã bị xóa; nếu nghiệp vụ cho phép tạo lại, bản ghi mới dùng generation 4. Tombstone của generation 3 chỉ áp dụng cho generation 3. Một sự kiện update cũ của generation 3 không thể ghi đè generation 4.

Nếu không cho phép tái sử dụng key, hãy giữ định danh đã xóa như một key bị chiếm dụng hoặc marker đã purge theo chính sách. Quy tắc phải rõ ràng để tránh hai tiến trình cùng tạo lại một định danh sau khi tombstone bị dọn.

### Xóa và cập nhật đồng thời

Giả sử một tiến trình đọc revision 11 để cập nhật, trong khi tiến trình khác xóa bản ghi ở revision 12. Nếu cập nhật ghi sau mà không kiểm tra revision, nó có thể làm bản ghi sống lại. Dùng khóa hoặc compare-and-set theo revision: thao tác cập nhật chỉ thành công nếu revision hiện tại vẫn bằng revision mà nó đã đọc và trạng thái chưa bị tombstone. Thao tác xóa cũng phải xác nhận revision mục tiêu và tăng sequence theo cùng giao thức.

Không dùng riêng thời gian sửa đổi của tệp để phân xử cạnh tranh. Timestamp có thể trùng hoặc lệch; quy tắc dựa trên sequence, revision, generation và khóa có thể kiểm tra được hơn.

## 8. Tổ chức tệp theo vòng đời

Với một kho dữ liệu tệp, có thể tổ chức các vùng lưu trữ theo vai trò:

```text
store/
├── active/
│   └── customer-42.json
├── journal/
│   └── segment-000781.log
├── snapshots/
│   └── snapshot-000750.json
├── tombstones/
│   └── delete-index.jsonl
├── pending-purge/
├── backups/
└── locks/
    └── store.lock
```

Đây là một bố cục tham khảo. Tombstone có thể nằm trong nhật ký chung thay vì một thư mục riêng; snapshot cũng có thể lưu trạng thái xóa cùng trạng thái hoạt động. Chọn một nguồn sự thật duy nhất hoặc quy định rõ cách tái tạo các chỉ mục dẫn xuất. Nếu vừa ghi tombstone vào nhật ký vừa cập nhật tệp `tombstones/` riêng, cần xác định tệp nào là nguồn chuẩn và cách sửa lệch nếu tiến trình dừng giữa hai thao tác.

Một cách đơn giản là xem nhật ký sự kiện là nguồn chuẩn, còn `active/`, chỉ mục và danh sách tombstone là dữ liệu có thể dựng lại. Khi đó, sự kiện xóa được ghi một lần vào nhật ký; các cấu trúc còn lại được cập nhật theo sequence đã áp dụng. Nếu tiến trình dừng giữa chừng, lần khởi động sau có thể phát lại nhật ký để tái tạo các cấu trúc dẫn xuất.

Tên tệp nên dựa trên key đã chuẩn hóa hoặc ID nội bộ, không dùng trực tiếp chuỗi do người dùng nhập. Khi ánh xạ key thành đường dẫn, phải ngăn path traversal và bảo đảm đường dẫn chuẩn hóa vẫn nằm trong thư mục gốc của kho. Không để một key chứa `../` hoặc dấu phân cách đường dẫn có thể ghi/xóa tệp bên ngoài vùng lưu trữ.

## 9. Retention, thời hạn khôi phục và legal hold

Sau khi tombstone được ghi, dữ liệu có thể tiếp tục tồn tại trong một khoảng thời gian để hỗ trợ khôi phục nhầm, kiểm toán hoặc yêu cầu lưu giữ. Kho cần có chính sách rõ ràng về:

- Thời hạn cho phép hoàn tác xóa.
- Thời hạn lưu nhật ký và snapshot.
- Thời hạn lưu backup và cách xử lý bản backup chứa dữ liệu đã xóa.
- Điều kiện legal hold hoặc yêu cầu điều tra khiến purge bị tạm dừng.
- Thành phần dữ liệu liên quan cần được xóa cùng đối tượng chính, như chỉ mục, tệp đính kèm, cache và bản xuất.
- Ai hoặc tiến trình nào được phép phê duyệt và thực hiện purge.

Không nên mã hóa thời hạn lưu giữ thành một hằng số rải rác trong mã nguồn. Đặt chính sách ở một nơi có phiên bản, ghi lại thời điểm áp dụng và làm rõ cách xử lý khi chính sách thay đổi. Nếu thay đổi retention, cần xác định chính sách mới áp dụng cho bản ghi đã xóa trước đó hay chỉ các lần xóa mới.

`deletedAt` là mốc ghi nhận sự kiện xóa. `purgeEligibleAt` có thể được tính từ `deletedAt` cộng thời hạn khôi phục, nhưng tiến trình purge vẫn phải kiểm tra hold và các điều kiện phụ thuộc khác. Một thời điểm đã đến không có nghĩa mọi điều kiện purge đều đã thỏa mãn.

## 10. Purge và thu gom tombstone an toàn

Purge có thể gồm nhiều bước: loại dữ liệu khỏi vùng active, dọn chỉ mục, xóa tệp phụ, hết hạn bản sao lưu, cập nhật snapshot và cuối cùng rút gọn hoặc loại tombstone chi tiết. Các bước có thể không nguyên tử trên toàn bộ kho. Vì vậy, quy trình cần có trạng thái tiến độ và có thể chạy lại an toàn.

Một quy trình tham khảo:

1. Chọn tombstone đã đến hạn và không có legal hold.
2. Kiểm tra không có transaction hoặc tác vụ đang sử dụng đối tượng.
3. Xác minh mọi replica hoặc nguồn nhập dữ liệu cũ đã nhận trạng thái xóa, nếu có.
4. Xác định các bản backup còn chứa payload và cách xử lý chúng theo retention.
5. Đưa đối tượng vào `pending-purge` hoặc ghi sự kiện bắt đầu purge để có thể tiếp tục sau sự cố.
6. Xóa payload và các tệp dẫn xuất thuộc phạm vi; kiểm tra kết quả và ghi nhận lỗi từng thành phần.
7. Ghi sự kiện hoàn tất purge hoặc trạng thái tương ứng sau khi các bước bắt buộc đã được xác minh.
8. Chỉ thu gom tombstone chi tiết khi mọi nguồn dữ liệu cũ có thể làm sống lại bản ghi đã được xử lý; giữ watermark nếu cần.

Nếu tiến trình dừng giữa bước 6, lần chạy sau phải kiểm tra từng thành phần: tệp đã không còn thì xem là hoàn tất, tệp vẫn còn thì thử lại theo chính sách, lỗi quyền hoặc I/O thì giữ trạng thái chưa hoàn tất để xử lý. `Files.deleteIfExists()` có thể hữu ích cho thao tác lặp, nhưng không thay thế việc ghi nhận lỗi và xác minh toàn bộ phạm vi purge.

### Khi nào có thể bỏ tombstone?

Không nên xóa tombstone chỉ vì nó đã cũ hoặc đã được snapshot hiện tại ghi nhận. Hãy xác định một **điểm an toàn thu gom** (*garbage-collection watermark*): mọi snapshot và nhật ký được phép dùng để phục hồi đều đã bao gồm sự kiện xóa hoặc nằm trước một ranh giới mà quy trình phục hồi bắt buộc áp dụng lại tombstone.

Nếu backup ngoại tuyến có thể được phục hồi sau nhiều tháng, tombstone cần được giữ hoặc có một deletion ledger độc lập trong thời gian đó. Một lựa chọn là khi khôi phục backup, luôn phát lại deletion ledger mới nhất trước khi dịch vụ mở cho truy vấn. Khi đó, có thể quản lý tombstone chi tiết và watermark riêng, miễn là ledger không bị mất cùng backup cũ.

## 11. Backup và khôi phục sau xóa

Backup có thể chứa payload của bản ghi đã bị xóa vì bản sao được tạo trước thời điểm xóa. Do đó, quy trình restore phải có chính sách áp dụng deletion state. Một quy trình tham khảo:

1. Khôi phục snapshot vào vùng staging, chưa cho ứng dụng phục vụ truy vấn.
2. Xác minh checksum, phiên bản định dạng và tính nhất quán của snapshot.
3. Đọc nhật ký hoặc deletion ledger có sequence mới hơn snapshot.
4. Áp dụng tombstone theo key, generation và revision.
5. Kiểm tra lại chỉ mục và dữ liệu dẫn xuất để chúng không tham chiếu bản ghi đã xóa.
6. Chỉ công bố kho phục hồi sau khi đạt watermark cần thiết và kiểm tra thành công.

Nếu backup được khôi phục mà không phát lại tombstone, dữ liệu đã xóa có thể xuất hiện lại. Vì vậy, cần ghi rõ backup nào đi cùng nhật ký nào, sequence cao nhất của snapshot và vị trí lưu deletion ledger. Đừng xóa ledger trước khi backup cũ hết hạn hoặc đã được xử lý theo một quy trình restore có kiểm soát.

Nếu chính sách yêu cầu xóa dữ liệu khỏi cả backup, cần xác định cách thực hiện trên từng loại backup. Với backup dạng bất biến, có thể phải chờ hết thời hạn lưu giữ hoặc tạo lại bản backup đã loại dữ liệu; không nên tuyên bố purge hoàn tất nếu các bản sao nằm ngoài phạm vi kiểm soát vẫn chứa payload mà chính sách yêu cầu xóa.

## 12. Xóa tệp không đồng nghĩa ghi đè an toàn

`Files.delete(path)` loại bỏ mục tệp theo ngữ nghĩa hệ thống tệp. Không thể giả định nội dung cũ đã bị ghi đè ngay lập tức. Trên SSD có wear leveling, remapping và garbage collection; ghi đè cùng một đường dẫn không đảm bảo ghi vào đúng ô nhớ vật lý cũ. Snapshot của hệ thống tệp, bản sao lưu, journal hoặc storage controller cũng có thể giữ dữ liệu.

Nếu yêu cầu là làm dữ liệu không thể khôi phục, cần phân biệt:

- **Xóa khỏi ứng dụng:** dữ liệu không còn xuất hiện trong truy vấn hoặc API.
- **Purge khỏi kho quản lý:** các tệp và bản sao trong phạm vi quản lý được xử lý theo chính sách.
- **Xóa an toàn trên thiết bị:** yêu cầu kỹ thuật cao hơn, phụ thuộc thiết bị, hệ thống tệp và cơ chế mã hóa.

Với dữ liệu được mã hóa từ đầu, hủy khóa mã hóa riêng của đối tượng hoặc vùng dữ liệu (*crypto-erasure*) có thể là một phương án khi kiến trúc khóa hỗ trợ điều đó. Cách này đòi hỏi khóa thực sự không còn bản sao có thể khôi phục và dữ liệu được mã hóa bằng khóa phù hợp ngay từ đầu. Xóa một khóa dùng chung cho nhiều đối tượng có thể làm mất khả năng đọc dữ liệu không liên quan; vì vậy, phạm vi khóa phải được thiết kế cẩn thận.

Không đưa dữ liệu nhạy cảm không cần thiết vào tombstone. Tombstone có thể tồn tại lâu hơn payload để ngăn tái xuất hiện, vì vậy chỉ nên giữ định danh nội bộ, phiên bản, sequence và thông tin tối thiểu cần cho chính sách. Nếu key cũng là dữ liệu nhạy cảm, cân nhắc dùng mã định danh thay thế hoặc giá trị băm có quản lý khóa thay vì lưu trực tiếp thông tin cá nhân.

## 13. Kiểm thử vòng đời và các điểm sự cố

Kiểm thử phải bao phủ cả trạng thái nghiệp vụ và trạng thái tệp sau từng bước. Có thể dùng thư mục tạm riêng cho mỗi bài kiểm thử để không tác động dữ liệu thật.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Xóa một bản ghi đang hoạt động | Tombstone được ghi, xác nhận và truy vấn thường không còn trả bản ghi |
| Gửi lại cùng yêu cầu xóa | Kết quả idempotent, không tạo tác dụng phụ trùng lặp |
| Dừng trước khi tombstone được đồng bộ | Ứng dụng không báo xóa bền vững; phục hồi xử lý bản ghi dở theo quy tắc |
| Dừng sau khi tombstone được đồng bộ nhưng trước khi xóa payload | Bản ghi vẫn bị ẩn; tác vụ dọn dữ liệu có thể tiếp tục |
| Nhật ký có phần đuôi bị cắt | Chỉ áp dụng các bản ghi hợp lệ và xử lý phần đuôi có kiểm soát |
| Cập nhật cũ đến sau tombstone | Cập nhật bị từ chối theo revision/generation |
| Tạo lại key được phép | Generation mới hoạt động mà tombstone generation cũ không che khuất |
| Purge bị dừng giữa chừng | Lần chạy sau tiếp tục được và không đánh dấu hoàn tất quá sớm |
| Legal hold đang bật | Không chuyển sang purge |
| Khôi phục backup cũ | Tombstone mới hơn được áp dụng trước khi mở dịch vụ |
| Thu gom tombstone | Không có snapshot, replica hoặc backup được phép nào có thể làm sống lại dữ liệu |
| Xóa tệp thất bại do quyền hoặc I/O | Ghi nhận trạng thái chưa hoàn tất và có thể thử lại |

Nên kiểm tra thêm tính nhất quán giữa nhật ký, snapshot, chỉ mục và thư mục dữ liệu. Một tombstone đúng trong nhật ký nhưng chỉ mục vẫn trả về bản ghi đã xóa là lỗi vòng đời. Tương tự, xóa payload thành công nhưng không có dấu vết để restore ngăn dữ liệu cũ sống lại cũng là lỗi thiết kế.

## 14. Checklist thiết kế

Trước khi triển khai tombstone và purge, hãy trả lời các câu hỏi sau:

- Định danh nào được đánh dấu xóa: key, generation hay một phiên bản cụ thể?
- Tombstone nằm ở nguồn dữ liệu chuẩn nào và có phiên bản định dạng ra sao?
- Sequence hoặc revision nào xác định thứ tự sự kiện?
- Khi nào ứng dụng được phép xác nhận yêu cầu xóa thành công?
- Cập nhật đến muộn hoặc yêu cầu xóa lặp được xử lý thế nào?
- Thời hạn khôi phục, retention và legal hold được kiểm tra ở đâu?
- Snapshot, nhật ký, replica, chỉ mục và backup được đồng bộ trạng thái xóa ra sao?
- Điều kiện nào xác định tombstone đủ an toàn để thu gom?
- Purge bao gồm những tệp và bản sao nào, và làm sao xác minh hoàn tất?
- Quy trình restore có áp dụng deletion ledger trước khi mở truy vấn không?

Một kho tệp nhỏ có thể bắt đầu bằng nhật ký append-only chứa sự kiện `PUT` và `DELETE`, snapshot định kỳ và một quy trình restore phát lại sự kiện theo sequence. Khi hết thời hạn retention, tác vụ purge có thể xóa payload và thu gọn nhật ký sau khi snapshot cùng backup đã được xử lý. Kho lớn hơn có thể cần generation, watermark, nhiều segment, legal hold và ledger xóa độc lập.

Tombstone giúp hệ thống ghi nhớ một sự kiện xóa sau khi dữ liệu gốc không còn được sử dụng. Vòng đời dữ liệu xác định khi nào sự kiện đó có hiệu lực, khi nào payload có thể được purge và khi nào dấu xóa có thể được thu gom. Khi các mốc này được quản lý bằng revision, sequence, retention và quy trình phục hồi rõ ràng, kho lưu trữ có thể xử lý xóa lặp, sự cố giữa chừng và khôi phục backup mà không vô tình làm sống lại dữ liệu đã xóa.
