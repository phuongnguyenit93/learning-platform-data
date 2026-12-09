# Thiết kế chính sách phiên bản, kiểm chứng và phục hồi

Một hệ thống lưu dữ liệu bằng tệp cần trả lời ba câu hỏi trước khi dữ liệu được tin dùng: **đây là phiên bản nào, dữ liệu có còn nguyên vẹn không, và phải làm gì nếu lần ghi trước bị gián đoạn?** Nếu ứng dụng chỉ ghi đè trực tiếp lên một tệp đang dùng, sự cố giữa chừng có thể để lại nội dung chỉ được ghi một phần. Nếu không có thông tin phiên bản và cách kiểm chứng, chương trình cũng khó phân biệt dữ liệu cũ, dữ liệu mới và dữ liệu đã hỏng.

Chính sách phiên bản, kiểm chứng và phục hồi biến các thao tác tệp riêng lẻ thành một quy trình lưu trữ có thể kiểm soát. Trong Java, quy trình này kết hợp `Path`, `Files`, `FileChannel`, định dạng bản ghi, checksum, thao tác di chuyển nguyên tử, khóa liên tiến trình và backup.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`. Các ví dụ dùng API có trong Java 11 trở lên. Đoạn mã minh họa phần thân phương thức; hãy khai báo các ngoại lệ đã nêu hoặc xử lý chúng theo chính sách của ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt phiên bản định dạng, phiên bản dữ liệu và phiên bản backup.
- Thiết kế tên generation, manifest và quy tắc giữ lại các bản dữ liệu cũ.
- Kiểm tra kích thước, checksum, cấu trúc và các bất biến nghiệp vụ trước khi chấp nhận dữ liệu.
- Tổ chức ghi dữ liệu theo generation mới và công bố phiên bản hiện hành bằng thao tác có kiểm soát.
- Xây dựng quy trình khởi động để phát hiện bản ghi dở dang, chọn bản hợp lệ và phục hồi.
- Thiết kế backup, retention và kiểm thử khôi phục phù hợp với mức độ quan trọng của dữ liệu.

## 1. Ba loại phiên bản cần phân biệt

Từ “phiên bản” thường được dùng cho nhiều ý nghĩa. Nếu gộp chúng thành một số duy nhất, chương trình sẽ khó nâng cấp định dạng mà vẫn giữ được lịch sử dữ liệu.

| Loại phiên bản | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Phiên bản định dạng (format/schema version) | Byte trong tệp được mã hóa theo cấu trúc nào? | `formatVersion: 2` thêm trường `currency` vào bản ghi. |
| Phiên bản dữ liệu (generation/revision) | Đây là trạng thái dữ liệu thứ mấy của ứng dụng? | `generation: 42` là snapshot dữ liệu thứ 42 đã công bố. |
| Phiên bản backup | Bản sao này được tạo theo lần backup hoặc chính sách lưu giữ nào? | `backupId: backup-2026-12-09T010000Z`. |

Phiên bản định dạng thay đổi khi cấu trúc byte hoặc quy tắc diễn giải thay đổi. Generation tăng khi trạng thái nghiệp vụ được cập nhật, kể cả khi định dạng không đổi. Backup có lịch tạo và thời hạn giữ riêng; một backup có thể chứa generation cũ nhưng vẫn là bản khôi phục có giá trị.

Ví dụ, ứng dụng có thể đọc `formatVersion: 1`, chuyển dữ liệu sang schema version 2, rồi ghi thành generation 43. Generation 42 vẫn là dữ liệu cũ có thể dùng để rollback nếu quá trình chuyển đổi hoặc kiểm tra generation mới thất bại.

## 2. Chọn chính sách lưu phiên bản

Chính sách phiên bản xác định cách ứng dụng tạo, công bố, giữ lại và loại bỏ các trạng thái dữ liệu.

### Ghi đè tại chỗ

Ứng dụng mở một tệp hiện hành và sửa trực tiếp nội dung. Cách này đơn giản, ít tốn dung lượng, nhưng có rủi ro cao nếu tiến trình dừng giữa lúc ghi: phần đầu có thể đã là dữ liệu mới trong khi phần sau vẫn là dữ liệu cũ hoặc chưa được ghi. Nếu không có journal, backup hoặc bản sao phục hồi, trạng thái trước đó có thể mất.

Chỉ nên dùng cách ghi tại chỗ khi định dạng có cơ chế phục hồi riêng, dữ liệu có thể tái tạo, hoặc mức độ rủi ro được chấp nhận rõ ràng. Với dữ liệu quan trọng, nên tạo một generation mới rồi công bố nó sau khi kiểm chứng.

### Snapshot bất biến theo generation

Mỗi lần cập nhật tạo một bộ dữ liệu mới có tên riêng, chẳng hạn:

```text
data/
  generations/
    generation-000041/
      records.dat
      manifest.json
    generation-000042/
      records.dat
      manifest.json
  CURRENT
```

Sau khi công bố, nội dung của một generation được xem là bất biến. Muốn cập nhật, ứng dụng tạo generation tiếp theo. Tệp `CURRENT` chứa mã generation đang được sử dụng. Reader đọc `CURRENT` một lần, sau đó đọc các tệp trong generation đó; nhờ vậy nó tránh việc đọc một nửa từ generation cũ và nửa còn lại từ generation mới.

Snapshot bất biến thuận tiện cho kiểm chứng và rollback, nhưng cần dung lượng cho nhiều bản. Cần có retention policy để xác định giữ bao nhiêu generation, giữ theo thời gian bao lâu và khi nào có thể xóa generation cũ.

### Journal hoặc log thay đổi

Thay vì tạo toàn bộ snapshot sau mỗi cập nhật, ứng dụng có thể ghi các sự kiện hoặc bản ghi thay đổi nối tiếp vào journal. Khi khởi động, chương trình đọc snapshot gần nhất rồi phát lại các sự kiện tiếp theo. Cách này giảm chi phí ghi toàn bộ dữ liệu, nhưng cần sequence number, quy tắc chống phát lại trùng, checkpoint và xử lý bản ghi cuối bị cắt do sự cố.

Journal phù hợp khi số lượng thay đổi lớn và việc tạo snapshot toàn bộ quá tốn kém. Định dạng journal phải xác định ranh giới bản ghi và cách nhận diện bản ghi đã commit; chỉ thấy một dòng hoặc một nhóm byte đã tồn tại chưa đủ để kết luận bản ghi hoàn chỉnh.

### Chọn chính sách theo yêu cầu

| Đặc điểm dữ liệu | Chính sách thường phù hợp |
|---|---|
| Dữ liệu nhỏ, dễ tái tạo | Ghi tệp tạm rồi thay thế tệp hiện hành. |
| Dữ liệu quan trọng, kích thước vừa phải | Snapshot bất biến theo generation, manifest và backup. |
| Dữ liệu thay đổi liên tục, lịch sử dài | Journal có sequence number kết hợp snapshot định kỳ. |
| Dữ liệu cần rollback hoặc audit | Giữ nhiều generation bất biến và metadata về thời điểm, nguồn cập nhật. |

Không có một con số retention phù hợp cho mọi hệ thống. Hãy cân nhắc dung lượng, tần suất cập nhật, thời gian cần khôi phục, yêu cầu audit và mức độ mất dữ liệu tối đa có thể chấp nhận.

## 3. Manifest mô tả một generation

Manifest là metadata do ứng dụng quản lý, mô tả nội dung của một generation. Nó có thể chứa các trường sau:

```json
{
  "formatVersion": 2,
  "generation": 42,
  "payload": "records.dat",
  "byteLength": 18432,
  "sha256": "base64-encoded-digest",
  "createdAt": "2026-12-09T01:00:00Z"
}
```

Ý nghĩa của các trường:

- `formatVersion`: phiên bản cấu trúc nội dung cần dùng để giải mã.
- `generation`: số thứ tự trạng thái dữ liệu đã được tạo.
- `payload`: tên tệp dữ liệu thuộc generation này.
- `byteLength`: kích thước byte dự kiến để phát hiện tệp bị cắt hoặc sai tệp.
- `sha256`: digest SHA-256 của toàn bộ payload.
- `createdAt`: thời điểm tạo snapshot, hữu ích cho vận hành và audit.

Manifest cần được kiểm tra như dữ liệu đầu vào. Không ghép trực tiếp một đường dẫn tùy ý lấy từ manifest rồi đọc tệp ngoài thư mục generation. Hãy giới hạn tên payload theo quy tắc đã định, từ chối đường dẫn tuyệt đối, thành phần `..` và symbolic link nếu chính sách lưu trữ không cho phép.

Nếu manifest nằm riêng với payload, hai tệp phải được công bố theo một giao thức nhất quán. Một manifest mới tham chiếu đến payload chưa ghi xong có thể làm ứng dụng khởi động thất bại. Thiết kế generation bất biến giúp giải quyết vấn đề này: hoàn tất payload và manifest trước, rồi mới chuyển `CURRENT` sang generation mới.

## 4. Kiểm chứng tính toàn vẹn

Kiểm chứng nên có nhiều lớp, vì mỗi phép kiểm tra phát hiện một nhóm lỗi khác nhau.

| Lớp kiểm tra | Phát hiện được | Không chứng minh được |
|---|---|---|
| Kích thước byte | Tệp bị cắt, sai kích thước dự kiến | Byte bên trong đúng nội dung. |
| Checksum/hash | Byte thay đổi so với digest tham chiếu | Ai tạo dữ liệu hoặc digest có đáng tin không. |
| Kiểm tra định dạng | Header, phiên bản, trường hoặc ranh giới bản ghi sai | Dữ liệu nghiệp vụ có hợp lý không. |
| Kiểm tra bất biến nghiệp vụ | Trạng thái không thỏa quy tắc ứng dụng | Nguồn gốc dữ liệu là đáng tin. |
| MAC/chữ ký số | Phát hiện thay đổi nếu khóa/chứng thư được bảo vệ đúng | Tính đúng nghiệp vụ của dữ liệu đã ký. |

### Tính SHA-256 trên byte thực tế

Java cung cấp `MessageDigest` để tính hash. Đọc theo luồng giúp giới hạn bộ nhớ khi payload lớn:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

String sha256Base64(Path path)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return Base64.getEncoder().encodeToString(digest.digest());
}
```

Ví dụ này giả định payload không bị thay đổi trong lúc hash. Có thể bảo đảm điều đó bằng cách chỉ hash generation bất biến, hoặc dùng khóa/giao thức để ngăn writer khác sửa tệp trong quá trình kiểm chứng.

### Kiểm tra kích thước và digest

Khi đọc manifest, kiểm tra kích thước trước, sau đó tính digest và so sánh với giá trị kỳ vọng:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

void verifyPayload(Path payload, long expectedLength, String expectedDigest)
        throws IOException, NoSuchAlgorithmException {
    long actualLength = Files.size(payload);
    if (actualLength != expectedLength) {
        throw new IOException("Payload length mismatch");
    }

    byte[] expected = Base64.getDecoder().decode(expectedDigest);
    byte[] actual = Base64.getDecoder().decode(sha256Base64(payload));
    if (!MessageDigest.isEqual(expected, actual)) {
        throw new IOException("Payload checksum mismatch");
    }
}
```

`sha256Base64` là phương thức ở ví dụ trước. Trong mã sản phẩm, cần xử lý chuỗi Base64 sai định dạng, kiểm tra độ dài digest mong đợi và ghi nhận generation bị lỗi. `MessageDigest.isEqual` phù hợp để so sánh byte digest và tránh tự viết vòng lặp so sánh thiếu cẩn trọng.

Hash chỉ đáng tin khi digest tham chiếu được bảo vệ. Nếu người có thể sửa payload cũng có thể sửa manifest, họ có thể thay cả hai để tạo một cặp khớp nhau. Với dữ liệu cần chống sửa đổi có chủ đích, dùng HMAC với khóa bí mật hoặc chữ ký số, đồng thời bảo vệ và luân chuyển khóa đúng cách.

### Kiểm tra cấu trúc và nghiệp vụ

Sau khi kích thước và checksum hợp lệ, chương trình vẫn cần phân tích payload. Ví dụ:

- Header có magic number và format version được hỗ trợ.
- Độ dài trường không âm và nằm trong giới hạn tài nguyên.
- Bản ghi không bị cắt ở giữa; số lượng bản ghi khớp header nếu định dạng có khai báo.
- Mã định danh không bị trùng nếu nghiệp vụ yêu cầu duy nhất.
- Các tham chiếu đến bản ghi khác đều tồn tại.
- Giá trị trạng thái, ngày tháng và số tiền thỏa quy tắc miền dữ liệu.

Không chấp nhận một tệp chỉ vì checksum khớp. Checksum xác nhận byte giống giá trị tham chiếu, còn parser và validator xác nhận dữ liệu có thể được ứng dụng hiểu và sử dụng.

## 5. Ghi generation mới và công bố phiên bản hiện hành

Một quy trình an toàn thường tách hai việc: **tạo dữ liệu mới** và **công bố dữ liệu mới**. Reader chỉ sử dụng generation được chỉ ra bởi `CURRENT`; writer không sửa generation đang được reader dùng.

Một trình tự tham khảo:

1. Lấy khóa writer liên tiến trình để chỉ có một writer công bố generation tại một thời điểm.
2. Chọn số generation tiếp theo và tạo thư mục staging duy nhất trong cùng filesystem với thư mục generation.
3. Ghi payload vào staging; hoàn tất toàn bộ byte và gọi `FileChannel.force(true)` khi yêu cầu durability cần đồng bộ nội dung cùng metadata của tệp.
4. Tính kích thước và SHA-256 từ payload đã ghi; tạo manifest chứa format version, generation, tên payload và digest.
5. Ghi manifest, force dữ liệu của manifest, rồi kiểm tra lại payload và manifest.
6. Đưa staging thành generation hoàn chỉnh bằng thao tác di chuyển phù hợp với provider. Không công bố staging dở dang cho reader.
7. Ghi mã generation mới vào tệp `CURRENT` tạm, force tệp đó, rồi thay thế `CURRENT` bằng thao tác atomic move nếu filesystem hỗ trợ.
8. Chỉ sau khi công bố thành công mới báo cập nhật hoàn tất và áp dụng retention cho các generation cũ.

`FileChannel.force(true)` yêu cầu cập nhật nội dung và metadata của tệp xuống thiết bị lưu trữ theo hợp đồng của Java/provider. Điều này tăng độ bền vững, nhưng không đồng nghĩa mọi filesystem, bộ điều khiển đĩa hoặc thiết bị đều có cùng bảo đảm sau mất điện. Đồng bộ entry thư mục sau khi tạo/đổi tên cũng không có API di động hoàn chỉnh trong Java NIO.2. Nếu yêu cầu durability nghiêm ngặt, phải xác định nền tảng triển khai và kiểm thử sự cố thực tế.

### Ghi đầy đủ byte qua FileChannel

`FileChannel.write` có thể ghi ít byte hơn số byte còn trong buffer. Vì vậy, phải lặp đến khi buffer được tiêu thụ hết:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeAndForce(Path path, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }
}
```

`CREATE_NEW` giúp tránh vô tình ghi đè một staging file đã tồn tại. Tên staging nên duy nhất cho mỗi lần thử. Nếu quá trình thất bại, ghi nhận trạng thái và dọn staging sau khi xác định chắc chắn không có writer khác đang dùng nó.

### Công bố CURRENT bằng atomic move

Sau khi generation đã hoàn chỉnh và kiểm chứng, ứng dụng có thể ghi pointer tạm rồi đổi tên:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publishCurrent(Path root, String generationName) throws IOException {
    Path current = root.resolve("CURRENT");
    Path temporary = Files.createTempFile(root, "CURRENT-", ".tmp");

    try {
        byte[] bytes = (generationName + "\n")
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temporary, current,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException e) {
        // Nếu atomic publish là yêu cầu bắt buộc, báo lỗi để phục hồi.
        // Không tự động fallback sang move thường trong ví dụ này.
        throw e;
    } finally {
        Files.deleteIfExists(temporary);
    }
}
```

Đây là ví dụ rút gọn: trong triển khai cần kiểm tra `generationName` chỉ là tên generation hợp lệ, kiểm tra generation đã tồn tại và đã qua validation. Tệp pointer tạm được force trước khi move; việc đồng bộ entry của thư mục sau move vẫn phụ thuộc nền tảng. Với `ATOMIC_MOVE`, hành vi khi đích đã tồn tại phụ thuộc implementation; `REPLACE_EXISTING` không tạo bảo đảm thay thế giống nhau trên mọi provider. Cần thử nghiệm trên filesystem mục tiêu và xác định cách xử lý nếu atomic move không được hỗ trợ.

Không đặt staging và đích trên hai filesystem khác nhau nếu cần atomic move. Di chuyển giữa hai filesystem có thể thất bại hoặc phải chuyển thành sao chép rồi xóa, không còn cùng tính chất nguyên tử.

## 6. Phục hồi sau sự cố

Phục hồi là quy trình đọc trạng thái đã lưu, xác định generation hợp lệ và đưa ứng dụng về trạng thái nhất quán. Nó cần được thiết kế trước, không chỉ thêm một khối `catch` khi có lỗi.

### Trình tự phục hồi khi khởi động

Một quy trình khởi động có thể thực hiện:

1. Lấy khóa phục hồi hoặc writer lock để tránh hai tiến trình cùng sửa trạng thái trong lúc khởi động.
2. Đọc `CURRENT`; xác thực cú pháp tên generation và từ chối đường dẫn không hợp lệ.
3. Đọc manifest của generation được chỉ định; kiểm tra generation ID, format version, tên payload và kích thước.
4. Tính lại digest, phân tích cấu trúc payload và kiểm tra bất biến nghiệp vụ.
5. Nếu tất cả bước hợp lệ, dùng generation này làm trạng thái hiện hành.
6. Nếu generation hiện hành lỗi hoặc thiếu, thử các generation hoàn chỉnh trước đó theo thứ tự giảm dần và áp dụng cùng bộ kiểm tra.
7. Nếu tìm được bản hợp lệ, công bố lại pointer theo quy trình an toàn và ghi log sự kiện phục hồi.
8. Nếu không có bản hợp lệ, chuyển ứng dụng sang trạng thái lỗi có kiểm soát; phục hồi từ backup hoặc yêu cầu tái tạo dữ liệu theo chính sách.

Chỉ quét và chọn generation có manifest hoàn chỉnh, đúng tên và đã được công bố/đánh dấu hoàn tất theo quy ước. Không chọn thư mục staging chỉ vì tên của nó chứa số generation lớn nhất. Một generation mới có thể đã ghi payload nhưng chưa từng được commit.

### Trạng thái có thể gặp sau crash

| Thời điểm tiến trình dừng | Trạng thái có thể còn lại | Hành động phục hồi |
|---|---|---|
| Trước khi tạo staging | Chỉ còn generation hiện hành | Tiếp tục dùng generation hiện hành. |
| Trong lúc ghi payload | Staging thiếu byte hoặc chưa có manifest | Bỏ qua staging; dọn sau khi xác nhận không có writer. |
| Sau khi ghi payload, trước khi ghi manifest | Payload mồ côi trong staging | Không công bố; dọn hoặc cách ly để chẩn đoán. |
| Sau khi hoàn tất generation, trước khi cập nhật CURRENT | Generation mới hoàn chỉnh nhưng chưa được chọn | Tiếp tục dùng CURRENT cũ; có thể giữ generation mới để retry hoặc dọn theo chính sách. |
| Trong lúc cập nhật CURRENT | CURRENT có thể cũ hoặc mới tùy filesystem và mức durability | Đọc pointer, kiểm chứng generation được tham chiếu, fallback nếu không hợp lệ. |
| Sau khi CURRENT trỏ đến generation mới | Generation mới đã được công bố theo quy trình | Kiểm chứng và dùng generation mới; giữ bản trước để rollback. |

Bảng trên mô tả logic ứng dụng. Khả năng trạng thái thực tế sau mất điện còn phụ thuộc việc force tệp, đồng bộ thư mục, cache thiết bị và filesystem. Atomic rename giúp tránh quan sát một pointer bị ghi dở trong điều kiện provider hỗ trợ, nhưng không tự đảm bảo mọi metadata thư mục đã bền vững sau mất điện.

### Journal cần ranh giới commit

Nếu dùng journal, mỗi bản ghi nên có sequence number và cách xác định ranh giới hoàn chỉnh. Một định dạng có thể gồm:

```text
recordLength | sequenceNumber | payload | checksum
recordLength | sequenceNumber | payload | checksum
...
```

Khi khởi động, đọc tuần tự, xác minh độ dài, checksum và sequence number. Nếu phần cuối tệp bị cắt giữa bản ghi, dừng tại bản ghi hoàn chỉnh cuối cùng và xử lý phần đuôi theo chính sách: cắt bỏ, cách ly hoặc yêu cầu phục hồi. Không bỏ qua lỗi ở giữa journal vì có thể làm mất thay đổi mà các bản ghi phía sau phụ thuộc.

Checkpoint định kỳ ghi một snapshot tại sequence number N. Khi phục hồi, nạp snapshot rồi chỉ phát lại journal có sequence number lớn hơn N. Snapshot và checkpoint phải được công bố nhất quán; nếu checkpoint trỏ đến journal đã bị xóa hoặc journal không còn chứa đoạn cần phát lại, trạng thái phục hồi sẽ thiếu dữ liệu.

## 7. Rollback và nâng cấp định dạng

Rollback là chuyển trạng thái hiện hành về một generation trước đã được kiểm chứng. Nó hữu ích khi generation mới gây lỗi nghiệp vụ hoặc ứng dụng mới phát hiện cách diễn giải dữ liệu chưa đúng.

Một quy trình rollback an toàn:

1. Dừng hoặc khóa writer để tránh cập nhật đồng thời.
2. Chọn generation cũ đã qua kiểm chứng đầy đủ.
3. Xác nhận phiên bản ứng dụng hiện tại có thể đọc format version của generation đó.
4. Công bố lại `CURRENT` trỏ đến generation cũ theo quy trình atomic publish.
5. Ghi audit log gồm generation trước, generation sau, lý do và thời điểm rollback.
6. Chỉ tiếp tục ghi khi đã xác định generation tiếp theo sẽ được đánh số ra sao.

Không xóa generation lỗi ngay lập tức nếu nó cần cho điều tra. Có thể cách ly nó và ghi lại checksum, manifest cùng thông tin lỗi để phục vụ phân tích.

### Nâng cấp schema theo kiểu tạo generation mới

Khi thay đổi cấu trúc dữ liệu, đọc generation cũ bằng reader tương thích, chuyển đổi từng bản ghi và ghi sang generation mới. Sau khi kiểm tra số lượng bản ghi, khóa định danh, checksum và các bất biến, mới công bố generation mới. Giữ generation cũ trong thời gian rollback đã định.

Trước khi nâng cấp, xác định ma trận tương thích:

| Reader | Format cũ | Format mới |
|---|---|---|
| Ứng dụng cũ | Có thể đọc | Có thể không đọc được |
| Ứng dụng mới | Nên hỗ trợ trong thời gian chuyển đổi nếu cần rollback | Đọc/ghi theo schema mới |

Nếu ứng dụng mới không đọc được định dạng cũ, rollback có thể cần chạy phiên bản ứng dụng cũ cùng dữ liệu cũ. Không xóa dữ liệu cũ ngay sau khi migrate chỉ vì chương trình mới đã khởi động thành công.

## 8. Backup và chính sách giữ lại

Generation và backup giải quyết các vấn đề khác nhau. Generation hỗ trợ thay đổi và rollback trong kho dữ liệu đang hoạt động. Backup bảo vệ trước mất thiết bị, lỗi filesystem, xóa nhầm, lỗi phần mềm lan rộng hoặc sự cố ảnh hưởng toàn bộ thư mục dữ liệu.

Một chính sách backup nên xác định:

- **Phạm vi**: payload, manifest, pointer, journal, cấu hình cần để giải mã và khóa/chứng thư theo quy trình bảo vệ riêng.
- **Tần suất**: theo thời gian, theo số lượng generation hoặc theo ngưỡng thay đổi.
- **Retention**: số bản backup ngắn hạn, bản theo ngày/tuần/tháng và thời gian lưu bắt buộc.
- **Vị trí**: có bản sao ngoài filesystem hoặc thiết bị đang lưu dữ liệu gốc để giảm rủi ro lỗi cùng miền.
- **Mã hóa và quyền truy cập**: bảo vệ dữ liệu nhạy cảm, khóa mã hóa và quyền đọc/ghi backup.
- **Kiểm chứng**: xác minh checksum sau sao chép và kiểm tra khả năng giải mã/đọc lại.
- **Khôi phục**: hướng dẫn thứ tự phục hồi, thời gian mục tiêu và người chịu trách nhiệm.

Không coi việc tạo file backup là hoàn tất. Backup cần được kiểm tra định kỳ bằng cách phục hồi vào một thư mục thử nghiệm độc lập, xác minh manifest, checksum, số bản ghi và các bất biến nghiệp vụ. Một backup chưa từng được restore thử có thể chứa thiếu file, sai quyền, thiếu khóa hoặc dữ liệu không thể giải mã.

### Retention không được xóa generation đang được sử dụng

Trước khi xóa generation cũ, kiểm tra nó không còn được `CURRENT` tham chiếu và không có reader nào đang sử dụng. Với reader chạy lâu, có thể dùng lock, lease, reference count hoặc giữ một khoảng retention đủ dài. Nếu xóa ngay sau khi pointer đổi, reader đã đọc `CURRENT` cũ nhưng chưa mở payload có thể gặp lỗi file không tồn tại.

Tệp backup nên có vòng đời và quyền xóa riêng. Không để tiến trình retention xóa bản backup cuối cùng còn hợp lệ chỉ vì generation hoạt động đã có phiên bản mới.

## 9. Phối hợp nhiều tiến trình

Hai writer cùng chọn generation tiếp theo hoặc cùng thay `CURRENT` có thể tạo ra generation trùng, pointer bị ghi đè hoặc mất cập nhật. Cần khóa liên tiến trình quanh việc cấp số generation và công bố trạng thái.

Một quy tắc đơn giản là mọi writer phải:

1. Lấy lock file ổn định trong thư mục dữ liệu.
2. Đọc lại `CURRENT` sau khi lấy khóa, không dùng giá trị đọc từ trước khi khóa.
3. Chọn generation tiếp theo từ trạng thái mới nhất.
4. Ghi và kiểm chứng generation mới.
5. Công bố `CURRENT`.
6. Nhả khóa sau khi hoàn tất.

`FileLock` trong Java có thể hỗ trợ giao thức này, nhưng mức độ hỗ trợ khóa và hành vi trên filesystem mạng cần được kiểm tra. Tất cả tiến trình phải tuân theo cùng quy ước. Không xóa rồi tạo lại lock file trong lúc đang có tiến trình giữ khóa; một tên có thể trỏ đến đối tượng tệp khác sau khi bị xóa và tạo lại.

Reader có thể không cần giữ writer lock nếu generation là bất biến. Reader đọc pointer một lần và giữ tên generation đó trong suốt phiên đọc. Nếu retention có thể xóa generation trong lúc reader đang dùng, cần cơ chế reader lease/lock hoặc chính sách giữ lại đủ lâu.

## 10. Ghi log, giám sát và vận hành phục hồi

Khi phát hiện dữ liệu lỗi, log cần đủ thông tin để người vận hành biết ứng dụng đã chọn hành động nào. Nên ghi:

- Generation được yêu cầu và generation thực tế được nạp.
- Format version và đường dẫn tương đối của payload.
- Kích thước dự kiến/thực tế và kết quả checksum.
- Lớp validation thất bại: header, parse, sequence, checksum hay bất biến nghiệp vụ.
- Hành động: bỏ qua staging, fallback generation cũ, restore backup, cách ly dữ liệu hay dừng khởi động.
- Thời điểm, phiên bản ứng dụng và mã sự cố để đối chiếu.

Không ghi nội dung nhạy cảm hoặc khóa bí mật vào log. Nếu checksum hoặc manifest không hợp lệ, giữ lại bằng chứng cần thiết theo chính sách bảo mật và quyền riêng tư của hệ thống.

Các chỉ số vận hành hữu ích gồm thời gian phục hồi, số generation bị bỏ qua, số lần fallback, tuổi backup gần nhất, kết quả restore thử và dung lượng bị chiếm bởi generation/backup. Cảnh báo khi backup quá hạn hoặc không còn generation dự phòng hợp lệ.

## 11. Những lỗi thiết kế thường gặp

### Chỉ lưu một bản duy nhất

Ghi đè bản duy nhất khiến lỗi logic hoặc crash có thể phá hủy trạng thái cuối cùng. Giữ ít nhất một generation đã kiểm chứng trước đó nếu dữ liệu không thể dễ dàng tái tạo.

### Chỉ kiểm tra checksum

Checksum khớp không đảm bảo schema được hỗ trợ hoặc nghiệp vụ hợp lệ. Kết hợp kiểm tra định dạng, giới hạn tài nguyên và bất biến dữ liệu.

### Chọn generation lớn nhất trong thư mục

Generation có số lớn nhất có thể là staging hoặc bản ghi chưa được commit. Dùng `CURRENT` làm điểm công bố và chỉ fallback sang generation được xác nhận hoàn chỉnh.

### Công bố pointer trước khi dữ liệu hoàn tất

Nếu `CURRENT` trỏ đến payload đang ghi, reader có thể thấy dữ liệu dở dang. Hoàn tất, force và kiểm chứng generation trước khi công bố.

### Xóa bản cũ ngay khi có bản mới

Điều này làm mất cơ hội rollback và có thể làm reader đang hoạt động lỗi. Retention phải xét reader, backup và thời gian khôi phục.

### Cho rằng atomic move đồng nghĩa với durability

Atomic move nói về tính nguyên tử của thay đổi tên theo hỗ trợ của provider. Nó không thay thế `force`, đồng bộ metadata thư mục, backup hay kiểm thử sau mất điện.

### Backup chưa từng được phục hồi thử

Một bản sao có thể thiếu manifest, sai quyền, thiếu khóa hoặc chứa byte hỏng. Định kỳ restore thử và xác minh nội dung bằng cùng quy trình validation như dữ liệu hoạt động.

## 12. Quy trình kiểm thử chính sách phiên bản và phục hồi

Hãy xây dựng một bộ kiểm thử có thể lặp lại, sử dụng thư mục tạm và dữ liệu mẫu có checksum biết trước.

1. Tạo generation đầu tiên, ghi manifest, tính digest và công bố `CURRENT`.
2. Đọc lại generation, xác minh kích thước, digest, format version và số lượng bản ghi.
3. Tạo generation mới nhưng cố ý dừng trước khi công bố pointer; xác nhận reader vẫn dùng generation cũ.
4. Tạo payload bị cắt, sửa một byte hoặc sửa manifest; xác nhận validator phát hiện lỗi.
5. Công bố pointer trỏ đến generation thiếu payload; xác nhận startup fallback theo chính sách.
6. Tạo journal có bản ghi cuối bị cắt; xác nhận chỉ phát lại đến bản ghi hoàn chỉnh cuối cùng.
7. Mô phỏng hai writer cùng cập nhật; xác nhận lock ngăn cấp generation trùng và mất cập nhật.
8. Xóa generation cũ theo retention trong khi reader đang dùng; xác nhận reader không bị mất dữ liệu.
9. Tạo backup, restore vào thư mục khác và so sánh checksum, số bản ghi cùng các bất biến.
10. Mô phỏng nâng cấp schema, lỗi giữa chừng và rollback về generation trước.

Để kiểm thử crash thực tế, có thể thêm các điểm dừng có chủ đích sau mỗi bước ghi, force, move và publish. Khởi động lại ứng dụng từ từng trạng thái để xác minh quy trình phục hồi. Chỉ kiểm thử ngoại lệ trong cùng tiến trình chưa đủ mô phỏng mất điện hoặc kernel crash; cần phân biệt các mức sự cố mà sản phẩm cam kết xử lý.

## 13. Nguyên tắc thiết kế cần ghi nhớ

- Tách `formatVersion`, `generation` và phiên bản backup vì chúng có vòng đời khác nhau.
- Ưu tiên generation bất biến cho dữ liệu quan trọng; chỉ công bố sau khi payload và manifest đã hoàn tất và được kiểm chứng.
- Kết hợp kích thước, checksum, kiểm tra cấu trúc và bất biến nghiệp vụ.
- Dùng digest để phát hiện sai khác; dùng HMAC/chữ ký nếu cần xác thực nguồn gốc và chống sửa đổi có chủ đích.
- Ghi đầy đủ byte, force theo yêu cầu durability và hiểu giới hạn của atomic move trên provider thực tế.
- Khi phục hồi, chỉ chọn generation hoàn chỉnh đã qua validation; không tự động chọn thư mục có số lớn nhất.
- Giữ generation và backup theo retention rõ ràng; không xóa bản cuối cùng còn khôi phục được.
- Kiểm thử crash, rollback, nâng cấp schema, cạnh tranh writer và restore backup như một phần của chất lượng lưu trữ.

## Bài tập thực hành

Thiết kế thư mục `generations/` có ít nhất ba snapshot. Mỗi snapshot gồm `records.dat` và `manifest.json`; manifest lưu format version, generation, kích thước byte, SHA-256 và thời điểm tạo. Viết chương trình Java tạo generation mới, force payload, ghi manifest, xác minh rồi cập nhật `CURRENT`.

Tiếp theo, viết startup recovery: đọc `CURRENT`, xác minh payload và fallback sang generation hợp lệ trước đó nếu cần. Tạo các tình huống lỗi bằng cách cắt payload, sửa byte, sửa checksum và để lại staging dở dang. Ghi lại generation được chọn cùng lý do phục hồi.

Cuối cùng, tạo một backup ngoài thư mục dữ liệu đang hoạt động, restore vào một thư mục mới và chạy cùng bộ kiểm chứng. Thử nâng cấp format version bằng cách tạo generation mới, sau đó rollback về generation cũ và xác minh ứng dụng vẫn đọc được dữ liệu theo đúng chính sách tương thích.
