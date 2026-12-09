# Các yêu cầu về tính nguyên tử, nhất quán, cô lập và độ bền

## Vì sao lưu dữ liệu vào tệp cần các bảo đảm này?

Một chương trình Java có thể dùng `Path` và `Files` để lưu cấu hình, trạng thái công việc, dữ liệu người dùng hoặc một bản chụp (snapshot) của ứng dụng. Các API này giúp thao tác với hệ thống tệp thuận tiện, nhưng bản thân việc gọi `Files.write(...)` không tự tạo ra một giao dịch an toàn. Nếu tiến trình dừng giữa lúc ghi, máy mất điện, hai tiến trình cùng cập nhật một tệp hoặc ổ đĩa báo lỗi, dữ liệu có thể bị cắt cụt, ghi đè lẫn nhau hoặc không còn đọc được.

Để thiết kế lưu trữ bền vững, cần xác định rõ bốn yêu cầu thường được gọi theo mô hình ACID:

| Yêu cầu | Ý nghĩa trong lưu trữ tệp | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Atomicity – Tính nguyên tử** | Một lần cập nhật được công bố trọn vẹn; người đọc không thấy trạng thái ghi dở. | Sau khi lỗi xảy ra, người đọc thấy bản cũ hay bản mới? |
| **Consistency – Tính nhất quán** | Mọi trạng thái được chấp nhận đều thỏa mãn quy tắc và bất biến của dữ liệu. | Tệp có đúng cấu trúc, phiên bản và quan hệ dữ liệu không? |
| **Isolation – Tính cô lập** | Các lần cập nhật đồng thời không làm mất hoặc trộn thay đổi của nhau. | Hai tiến trình cùng sửa dữ liệu có thể ghi đè lẫn nhau không? |
| **Durability – Độ bền** | Sau khi hệ thống xác nhận cập nhật thành công, dữ liệu có thể tồn tại qua sự cố trong phạm vi bảo đảm của hệ điều hành và thiết bị. | Dữ liệu đã được đẩy xuống thiết bị lưu trữ chưa? |

Đây là các mục tiêu thiết kế. Hệ thống tệp không tự cung cấp đầy đủ một giao dịch ACID như cơ sở dữ liệu. Ứng dụng phải phối hợp ghi tệp, đổi tên, khóa, kiểm tra toàn vẹn, đồng bộ dữ liệu và phục hồi để đạt mức bảo đảm phù hợp.

## 1. Tính nguyên tử: công bố một phiên bản hoàn chỉnh

### Vấn đề khi ghi trực tiếp

Giả sử `settings.json` đang chứa cấu hình hợp lệ. Ứng dụng mở tệp với chế độ ghi đè rồi ghi nội dung mới. Nếu tiến trình bị dừng sau khi ghi được một nửa, tệp cũ đã bị cắt và tệp mới chưa hoàn chỉnh. Lần khởi động sau, ứng dụng có thể không phân tích được JSON và cũng không còn bản cũ để quay lại.

```java
// Cách làm có rủi ro: tệp đích bị thay đổi ngay trong lúc ghi.
Files.writeString(settingsPath, json, StandardCharsets.UTF_8);
```

Vấn đề không nằm ở cú pháp `Files.writeString`; vấn đề là người đọc có thể gặp nội dung dở dang nếu quá trình cập nhật thất bại. Ghi trực tiếp chỉ phù hợp khi dữ liệu có thể tái tạo, không quan trọng, hoặc khi ứng dụng chấp nhận rõ ràng rủi ro đó.

### Ghi tệp tạm rồi thay thế

Với một snapshot nằm trong một tệp, mẫu phổ biến là:

1. Tạo tệp tạm trong cùng thư mục với tệp đích.
2. Ghi toàn bộ nội dung mới vào tệp tạm.
3. Gọi `FileChannel.force(true)` để yêu cầu hệ điều hành đẩy nội dung và metadata của tệp xuống thiết bị lưu trữ.
4. Đổi tên tệp tạm thành tệp đích bằng `Files.move(..., ATOMIC_MOVE, ...)`.
5. Dọn tệp tạm nếu bước công bố thất bại.

Ví dụ sau minh họa cách ghi một mảng byte đã được tuần tự hóa. Tệp tạm được tạo ngay trong thư mục đích để thao tác đổi tên không phải di chuyển qua một hệ thống tệp khác.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceSnapshot(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path directory = absoluteTarget.getParent();
    if (directory == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }

    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(
            directory, "." + absoluteTarget.getFileName() + ".", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Hệ thống tệp không hỗ trợ đổi tên nguyên tử", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

`FileChannel.write` có thể chỉ ghi một phần `ByteBuffer`, vì vậy vòng lặp `while (buffer.hasRemaining())` là cần thiết. `ATOMIC_MOVE` yêu cầu thao tác di chuyển được thực hiện nguyên tử theo khả năng của nhà cung cấp hệ thống tệp. Nếu nhà cung cấp không hỗ trợ, Java ném `AtomicMoveNotSupportedException`; khi tính nguyên tử là yêu cầu bắt buộc, ứng dụng nên báo lỗi thay vì âm thầm chuyển sang cách đổi tên không nguyên tử.

Có một chi tiết cần kiểm tra trên môi trường triển khai: khi dùng `ATOMIC_MOVE`, Java quy định các tùy chọn di chuyển khác có thể bị bỏ qua và hành vi khi tệp đích đã tồn tại phụ thuộc vào nhà cung cấp. Vì vậy, khả năng thay thế nguyên tử một tệp đã tồn tại cần được kiểm thử trên hệ điều hành, hệ thống tệp và nhà cung cấp `FileSystem` thực tế. Không nên suy ra rằng mọi tổ hợp `ATOMIC_MOVE` và `REPLACE_EXISTING` đều có cùng hành vi trên mọi nền tảng.

Nếu tệp tạm và tệp đích ở hai hệ thống tệp khác nhau, thao tác có thể không nguyên tử hoặc không được hỗ trợ. Tạo tệp tạm trong chính thư mục đích giúp tránh trường hợp này.

### Người đọc quan sát điều gì?

Khi thao tác thay thế thực sự nguyên tử, một lần mở tệp mới qua đường dẫn đích sẽ quan sát bản cũ hoặc bản mới, thay vì một nửa nội dung. Một luồng đã mở tệp cũ trước khi thay thế có thể tiếp tục đọc nội dung của tệp cũ tùy hệ điều hành; điều đó không đồng nghĩa lần cập nhật bị ghi dở.

Tính nguyên tử của thao tác đổi tên chỉ áp dụng cho một mục trong thư mục. Nó không tự biến một nhóm tệp thành một giao dịch. Nếu một cập nhật phải thay đổi đồng thời `users.json`, `index.json` và `metadata.json`, tiến trình có thể dừng sau khi thay thế tệp thứ nhất. Với dữ liệu nhiều tệp, hãy cân nhắc gom trạng thái vào một snapshot, dùng nhật ký giao dịch (journal), hoặc ghi một thế hệ dữ liệu mới rồi công bố một manifest/con trỏ phiên bản sau cùng.

## 2. Tính nhất quán: chỉ chấp nhận trạng thái hợp lệ

Tính nguyên tử giúp tránh công bố một phần nội dung, nhưng một tệp được ghi trọn vẹn vẫn có thể chứa dữ liệu sai. Ví dụ, JSON có thể hợp lệ về cú pháp nhưng trường `balance` âm ngoài quy tắc nghiệp vụ; một bản ghi có thể trỏ đến mã người dùng không tồn tại; hoặc ứng dụng mới có thể đọc nhầm định dạng của phiên bản cũ.

Ứng dụng cần xác định các bất biến (invariants) mà mọi trạng thái hợp lệ phải tuân thủ. Một quy trình cập nhật an toàn thường gồm:

- Đọc và phân tích bản hiện tại; từ chối dữ liệu không đọc được hoặc không đúng phiên bản.
- Áp dụng thay đổi trong bộ nhớ, chưa sửa tệp đang được công bố.
- Kiểm tra kiểu dữ liệu, trường bắt buộc, giới hạn giá trị, khóa duy nhất và quan hệ tham chiếu.
- Tuần tự hóa trạng thái mới theo một định dạng có phiên bản.
- Tính checksum cho nội dung cần bảo vệ, rồi ghi và công bố snapshot mới.

Ví dụ, một tệp snapshot có thể mang cấu trúc logic như sau:

```json
{
  "formatVersion": 2,
  "generation": 42,
  "payload": {
    "nextId": 108,
    "records": []
  },
  "checksum": "<checksum-cua-phan-noi-dung-duoc-quy-dinh>"
}
```

`formatVersion` cho biết quy tắc giải mã; `generation` giúp nhận biết thứ tự các snapshot; `payload` chứa dữ liệu; `checksum` giúp phát hiện nội dung bị thay đổi hoặc hỏng ngoài dự kiến. Quy tắc tính checksum phải được định nghĩa ổn định, chẳng hạn xác định chính xác byte nào được đưa vào phép tính và cách mã hóa chuỗi. Không nên tính checksum trên một biểu diễn JSON mà thứ tự trường hoặc khoảng trắng có thể thay đổi nếu quy tắc chuẩn hóa chưa rõ.

Checksum như CRC32C hoặc SHA-256 có thể phát hiện lỗi ngẫu nhiên với các đặc tính khác nhau. Checksum không chứng minh dữ liệu đến từ một nguồn đáng tin cậy và không chống được người cố ý sửa cả dữ liệu lẫn checksum. Nếu cần xác thực trước hành vi giả mạo, phải dùng cơ chế có khóa như HMAC hoặc chữ ký số và quản lý khóa phù hợp.

### Phục hồi khi phát hiện dữ liệu hỏng

Khi khởi động, ứng dụng nên kiểm tra cấu trúc, phiên bản và checksum trước khi dùng snapshot. Nếu snapshot hiện tại không hợp lệ, quy trình phục hồi có thể thử bản backup gần nhất đã được xác minh hoặc dựng lại trạng thái bằng cách phát lại journal hợp lệ.

Với nhật ký nối tiếp (append-only log), mỗi bản ghi nên có ranh giới nhận diện được, ví dụ độ dài, số thứ tự và checksum. Khi đọc lại, ứng dụng có thể dừng tại bản ghi cuối cùng bị cắt cụt hoặc sai checksum, giữ lại tiền tố hợp lệ và xử lý phần đuôi hỏng theo chính sách đã định. Không được giả định một lần `write` hay một lần append luôn ghi trọn một bản ghi khi tiến trình hoặc máy có thể gặp sự cố giữa chừng.

Tính nhất quán cũng liên quan đến việc nâng cấp định dạng. Khi thay đổi schema, hãy có phiên bản định dạng, quy tắc chuyển đổi và cách xử lý phiên bản chưa được hỗ trợ. Không nên âm thầm đọc một phiên bản không hiểu rồi ghi lại theo mặc định, vì thao tác đó có thể làm mất trường dữ liệu mà chương trình cũ đã lưu.

## 3. Tính cô lập: phối hợp các tiến trình cập nhật đồng thời

### Lỗi mất cập nhật

Giả sử hai tiến trình cùng đọc số dư là `100`. Tiến trình A cộng `10` và ghi `110`; gần như đồng thời, tiến trình B trừ `5` và ghi `95`. Kết quả cuối cùng có thể là `110` hoặc `95`, trong khi kết quả đúng phải là `105`. Mỗi lần ghi riêng lẻ có thể nguyên tử, nhưng toàn bộ chu trình đọc – sửa – ghi chưa được cô lập.

Với cập nhật kiểu read-modify-write, khóa phải bao trùm cả chu trình:

1. Lấy khóa độc quyền.
2. Đọc phiên bản mới nhất và kiểm tra tính hợp lệ.
3. Tính trạng thái mới và kiểm tra bất biến.
4. Ghi snapshot tạm, đồng bộ và công bố.
5. Nhả khóa.

Java cung cấp khóa tệp qua `FileChannel.lock()`:

```java
Path lockPath = dataDirectory.resolve("records.lock");

try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     var fileLock = lockChannel.lock()) {

    // Đọc phiên bản mới nhất, kiểm tra, cập nhật và công bố snapshot.
    // Khóa được giữ trong toàn bộ chu trình read-modify-write.
}
```

Nên dùng một tệp khóa ổn định, riêng biệt với tệp dữ liệu đang được thay thế. Nếu khóa chính tệp dữ liệu rồi thay thế tệp đó bằng thao tác đổi tên nguyên tử, một tiến trình khác có thể mở mục tệp mới trong khi tiến trình thứ nhất vẫn giữ khóa gắn với tệp cũ. Tệp khóa riêng tránh việc danh tính của đối tượng bị khóa thay đổi theo lần thay thế snapshot.

Không xóa rồi tạo lại tệp khóa sau mỗi giao dịch. Nếu một tiến trình vẫn đang khóa đối tượng tệp cũ, tiến trình khác có thể tạo một tệp mới cùng tên và khóa một đối tượng khác; khi đó hai tiến trình tưởng rằng mình đã khóa độc quyền nhưng thực tế không phối hợp với nhau.

### Phạm vi và giới hạn của khóa tệp

Khóa tệp chỉ phối hợp được các tiến trình cùng tuân thủ giao thức khóa. Mức độ cưỡng chế và hành vi của khóa còn phụ thuộc hệ điều hành, hệ thống tệp và môi trường chia sẻ mạng. Vì thế, mọi thành phần có quyền ghi dữ liệu phải dùng chung một quy ước khóa; không thể dựa vào khóa để ngăn một chương trình khác cố tình ghi trực tiếp.

Khóa của `FileChannel` được quản lý ở cấp JVM và không phải công cụ thay thế khóa luồng trong cùng tiến trình. Với nhiều luồng trong một JVM, hãy dùng thêm cơ chế đồng bộ trong bộ nhớ như `ReentrantLock` hoặc một bộ điều phối giao dịch. Một yêu cầu khóa chồng lấn trong cùng JVM có thể dẫn đến `OverlappingFileLockException`; `tryLock()` cũng có thể trả về `null` khi khóa không lấy được.

Nếu hệ thống có nhiều máy cùng truy cập một thư mục mạng, cần kiểm chứng rõ ngữ nghĩa khóa và đổi tên của hệ thống tệp mạng đó. Khi yêu cầu đồng thời cao, nhiều nút hoặc giao dịch phức tạp, cơ sở dữ liệu thường là lựa chọn phù hợp hơn việc tự xây dựng giao thức khóa tệp.

## 4. Độ bền: bảo đảm dữ liệu sau khi xác nhận thành công

Độ bền trả lời câu hỏi liệu dữ liệu còn tồn tại sau khi tiến trình kết thúc bất thường, hệ điều hành khởi động lại hoặc máy mất điện. Đóng `OutputStream`, đóng `FileChannel` hay hoàn tất `Files.write(...)` không nhất thiết đồng nghĩa mọi byte đã được ghi bền vững xuống thiết bị. Dữ liệu có thể vẫn nằm trong cache của hệ điều hành hoặc thiết bị.

Với `FileChannel`, `force(true)` yêu cầu đồng bộ nội dung và metadata của tệp xuống thiết bị lưu trữ. `force(false)` tập trung vào nội dung, không yêu cầu đồng bộ mọi metadata. Mức bảo đảm cuối cùng còn phụ thuộc hệ điều hành, hệ thống tệp, thiết bị và bộ điều khiển lưu trữ; đặc biệt, thiết bị hoặc hệ thống tệp từ xa có thể cung cấp bảo đảm khác với đĩa cục bộ.

Một quy trình thay thế snapshot hướng tới độ bền thường cần hai loại đồng bộ:

- **Đồng bộ tệp tạm:** gọi `force(true)` sau khi ghi hết nội dung và trước khi đổi tên để nội dung snapshot mới được đẩy xuống thiết bị theo bảo đảm của nền tảng.
- **Đồng bộ thư mục cha:** sau khi đổi tên, đồng bộ metadata thư mục để tăng khả năng mục tên mới được lưu bền qua sự cố nguồn điện.

Java SE không cung cấp một cách di động, thống nhất để mở và `fsync` thư mục trên mọi hệ điều hành. Phần đồng bộ thư mục có thể cần API đặc thù nền tảng hoặc thư viện native. Nếu ứng dụng không thực hiện được bước này, tài liệu vận hành phải nêu rõ mức bảo đảm thực tế và cần kiểm thử trên hệ thống đích. Không nên tuyên bố rằng `force(true)` trên tệp tạm một mình bảo đảm tên tệp mới chắc chắn tồn tại sau mọi kiểu mất điện.

### Phân biệt tính nguyên tử và độ bền

Hai khái niệm này thường bị nhầm lẫn:

- **Nguyên tử** nói về những gì tiến trình khác quan sát trong lúc cập nhật: bản cũ hoặc bản mới, không phải nội dung ghi dở.
- **Độ bền** nói về những gì còn lại sau sự cố: bản cập nhật đã được xác nhận có thực sự tồn tại sau khi khởi động lại hay không.

Một thao tác đổi tên có thể nguyên tử đối với các tiến trình đang chạy nhưng metadata của thư mục chưa được đồng bộ xuống thiết bị. Ngược lại, dữ liệu có thể đã được ghi xuống thiết bị nhưng ứng dụng vẫn công bố nó theo nhiều bước khiến người đọc quan sát trạng thái trung gian. Muốn có cả hai bảo đảm, cần thiết kế cả thứ tự ghi/công bố lẫn các điểm đồng bộ.

### Thứ tự thao tác và trạng thái sau lỗi

Với giao thức snapshot một tệp, có thể hình dung các điểm lỗi như sau:

| Thời điểm gặp lỗi | Trạng thái có thể quan sát/phục hồi |
| --- | --- |
| Trước khi ghi xong tệp tạm | Tệp đích cũ vẫn được giữ; có thể còn tệp tạm dở dang. |
| Sau `force(true)`, trước khi đổi tên | Tệp đích cũ vẫn được công bố; tệp tạm mới có thể được dùng để chẩn đoán hoặc dọn dẹp sau khi xác minh. |
| Sau đổi tên, trước khi đồng bộ thư mục | Tiến trình đang chạy có thể thấy bản mới; kết quả sau mất điện phụ thuộc hệ thống tệp và nền tảng. |
| Sau khi đồng bộ cả dữ liệu và metadata thư mục theo hỗ trợ của nền tảng | Bản mới có mức bảo đảm bền cao hơn, trong giới hạn của thiết bị và hệ thống lưu trữ. |

Trình tự cụ thể phải phù hợp với giao thức phục hồi. Khi khởi động, không nên chọn tệp tạm chỉ vì nó có thời gian sửa đổi mới nhất; cần kiểm tra định dạng, checksum, generation và quy tắc commit. Tệp tạm còn sót lại có thể là dữ liệu chưa từng được công bố.

## 5. Backup và phục hồi là một phần của thiết kế

Snapshot nguyên tử và checksum không thay thế backup. Chúng giúp phát hiện hoặc tránh một số dạng ghi dở và hỏng dữ liệu, nhưng không bảo vệ trước xóa nhầm, lỗi nghiệp vụ, mã độc, hỏng thiết bị hoặc thao tác ghi sai nhưng vẫn hợp lệ về cấu trúc.

Một chính sách backup hữu ích cần quy định:

- Tần suất và số thế hệ backup được giữ.
- Cách tạo bản backup nhất quán, ví dụ giữ khóa trong lúc tạo bản sao hoặc sao chép một snapshot bất biến đã được công bố.
- Cách xác minh checksum và khả năng đọc của từng bản backup.
- Thứ tự chọn bản phục hồi và cách tránh ghi đè bản tốt bằng bản hỏng.
- Thời gian lưu giữ, vị trí bản sao và cách bảo vệ quyền truy cập.
- Quy trình diễn tập khôi phục định kỳ.

Nếu dữ liệu gồm nhiều tệp, có thể ghi một thư mục thế hệ mới hoàn chỉnh, xác minh tất cả tệp, rồi cập nhật manifest trỏ đến thế hệ đó. Manifest cần được công bố nguyên tử và bền vững theo cùng nguyên tắc. Các thế hệ cũ chỉ nên được dọn sau khi thế hệ mới đã được xác minh và chính sách backup cho phép.

## 6. Kiểm thử các bảo đảm bằng tình huống lỗi

Một bài kiểm thử chỉ gọi hàm ghi rồi đọc lại thường chưa đủ. Cần kiểm thử những điểm mà hệ thống có thể thất bại:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Dừng tiến trình khi đang ghi tệp tạm | Tệp đích cũ vẫn đọc được; tệp tạm dở dang không bị nhận nhầm là bản đã commit. |
| `ATOMIC_MOVE` không được hỗ trợ | Ứng dụng báo lỗi đúng cách nếu tính nguyên tử là bắt buộc. |
| Hai tiến trình cập nhật cùng lúc | Không mất cập nhật; giao thức khóa bao trùm toàn bộ read-modify-write. |
| Tệp bị cắt cụt hoặc checksum sai | Ứng dụng phát hiện dữ liệu hỏng và đi theo chính sách phục hồi. |
| Đĩa đầy hoặc thiếu quyền ghi | Lỗi được báo rõ; bản hiện tại không bị thay thế bằng nội dung chưa hoàn chỉnh. |
| Khởi động lại sau các điểm commit | Ứng dụng chọn đúng snapshot đã commit theo quy tắc generation và checksum. |
| Khôi phục từ backup | Bản khôi phục đọc được, thỏa mãn bất biến và không thiếu dữ liệu ngoài dự kiến. |

Nên kiểm thử trên hệ điều hành và loại hệ thống tệp thực tế, kể cả thư mục mạng nếu có. Mô phỏng exception trong unit test hữu ích để kiểm tra luồng xử lý, nhưng không mô phỏng đầy đủ cache thiết bị, mất điện hoặc ngữ nghĩa đổi tên của từng hệ thống tệp. Các bài kiểm thử phục hồi cần ghi nhận rõ điều kiện, điểm lỗi và kết quả mong đợi.

## 7. Quy trình cập nhật snapshot đề xuất

Với một ứng dụng nhỏ lưu trạng thái trong một tệp, có thể tổ chức một giao dịch cập nhật theo thứ tự sau:

1. Lấy khóa JVM và khóa tệp ổn định.
2. Đọc snapshot hiện tại; kiểm tra phiên bản, checksum và bất biến.
3. Áp dụng thay đổi trong bộ nhớ; kiểm tra lại các bất biến nghiệp vụ.
4. Tuần tự hóa snapshot mới, tăng `generation` và tính checksum.
5. Ghi toàn bộ byte vào tệp tạm cùng thư mục; gọi `force(true)`.
6. Thay thế tệp đích bằng thao tác đổi tên nguyên tử đã được xác minh trên nền tảng triển khai.
7. Đồng bộ thư mục cha bằng cơ chế phù hợp nền tảng nếu yêu cầu độ bền qua mất điện.
8. Chỉ trả kết quả thành công sau khi hoàn tất các bước mà hợp đồng lưu trữ cam kết.
9. Nhả khóa; dọn tệp tạm mồ côi và quản lý backup theo quy trình riêng.

Nếu ứng dụng trả lỗi sau khi bước công bố đã xảy ra nhưng trước khi người gọi nhận được phản hồi, người gọi có thể thử lại cùng một thao tác. Với thao tác không idempotent như “cộng thêm 10”, thử lại có thể áp dụng thay đổi hai lần. Có thể dùng mã giao dịch/idempotency key được lưu cùng snapshot hoặc journal để nhận diện yêu cầu đã xử lý.

## Khi nào nên chuyển sang cơ sở dữ liệu?

Lưu trữ tệp phù hợp với cấu hình, snapshot, cache có thể tái tạo, nhật ký đơn giản hoặc dữ liệu nhỏ có quy tắc cập nhật rõ ràng. Khi cần giao dịch nhiều bản ghi hoặc nhiều tệp, truy vấn phức tạp, nhiều người ghi đồng thời, phục hồi theo thời điểm, hoặc cam kết ACID mạnh trên nhiều máy, tự xây dựng giao thức tệp sẽ làm tăng đáng kể độ phức tạp và rủi ro. Khi đó nên cân nhắc cơ sở dữ liệu đã cung cấp sẵn cơ chế giao dịch, khóa, nhật ký và phục hồi.

Điểm cốt lõi là phải viết rõ hợp đồng lưu trữ: cập nhật nào được coi là đã commit, người đọc có thể quan sát trạng thái nào, dữ liệu được xác minh ra sao, tiến trình phối hợp khóa thế nào và hệ thống phục hồi sau từng loại sự cố bằng cách nào. Chỉ khi các câu trả lời này được triển khai và kiểm thử, việc dùng `Path` và `Files` mới trở thành một cơ chế lưu trữ đáng tin cậy.
