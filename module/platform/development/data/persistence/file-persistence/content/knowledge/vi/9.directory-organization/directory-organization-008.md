# Giữ cấu trúc thư mục ổn định khi số lượng đối tượng tăng

## Mục tiêu của bài học

Khi ứng dụng lưu mỗi đối tượng vào một tệp riêng, số lượng tệp có thể tăng từ vài chục lên hàng nghìn, hàng triệu hoặc nhiều hơn. Nếu tất cả tệp được đặt trong một thư mục duy nhất, thao tác liệt kê, backup, dọn dẹp và vận hành có thể trở nên khó kiểm soát. Ngược lại, chia thư mục quá sâu hoặc thay đổi quy tắc phân vùng liên tục cũng làm đường dẫn phức tạp và khiến ứng dụng khó tìm lại dữ liệu cũ.

Tổ chức thư mục (directory organization) là cách thiết kế cây thư mục để dữ liệu có vị trí ổn định theo thời gian. Một cấu trúc tốt giúp ứng dụng tìm đúng tệp, giới hạn phạm vi thao tác, mở rộng số lượng đối tượng và phục hồi sau sự cố.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, cấu trúc thư mục cần phối hợp với Path, Files, định danh đối tượng, ghi nguyên tử, khóa liên tiến trình, kiểm soát toàn vẹn, backup và vòng đời dữ liệu. Không có một giới hạn số tệp trong thư mục phù hợp cho mọi hệ thống tệp; cần thiết kế theo workload và đo trên môi trường triển khai.

Bài học này trình bày:

- Vì sao cấu trúc thư mục cần được thiết kế trước khi dữ liệu tăng lớn.
- Cách tách vùng dữ liệu chính, tệp tạm, chỉ mục, khóa và vùng cách ly.
- Cách phân vùng theo ID, hash, tenant, thời gian hoặc kích thước.
- Cách giữ quy tắc ánh xạ đường dẫn ổn định.
- Cách tạo thư mục và ghi tệp an toàn bằng Java.
- Cách liệt kê, backup, dọn dẹp và khôi phục theo từng vùng.
- Cách di trú khi cần thay đổi chiến lược phân vùng.
- Cách kiểm thử cấu trúc thư mục với số lượng đối tượng lớn.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao một thư mục duy nhất trở thành vấn đề?

Giả sử mỗi người dùng được lưu thành một tệp JSON:

~~~text
data/
  users/
    user-000001.json
    user-000002.json
    user-000003.json
    ...
~~~

Khi số lượng còn nhỏ, cấu trúc này dễ hiểu và dễ triển khai. Khi số lượng tăng, một số thao tác có thể tốn kém hơn:

- Liệt kê toàn bộ thư mục để tìm một nhóm đối tượng.
- Backup hoặc restore một tập dữ liệu lớn trong một lần.
- Dọn tệp hết hạn mà không ảnh hưởng dữ liệu đang hoạt động.
- Chia công việc cho nhiều tiến trình hoặc nhiều worker.
- Chẩn đoán lỗi trong một vùng dữ liệu cụ thể.
- Di chuyển một phần dữ liệu sang thiết bị hoặc vùng lưu trữ khác.

Hệ điều hành và hệ thống tệp hiện đại có thể quản lý thư mục rất lớn, nhưng chi phí metadata, thời gian liệt kê, cache và hành vi của công cụ backup vẫn phụ thuộc nền tảng. Không nên kết luận rằng một thư mục sẽ thất bại ở một con số cố định như 10.000 hoặc 100.000 tệp.

Cần đo các thao tác thực tế với số lượng và kích thước tệp dự kiến. Thiết kế phân vùng nhằm giới hạn phạm vi thao tác và tạo đường mở rộng rõ ràng, không phải để chạy theo một ngưỡng tệp phổ quát.

## 2. Xác định các vùng trong cây thư mục

Trước khi chọn cách chia shard, hãy xác định những loại dữ liệu và vòng đời cần được quản lý riêng.

Một cấu trúc tham khảo:

~~~text
app-data/
  objects/
    v1/
      00/
      01/
      ...
  indexes/
  manifests/
  staging/
  quarantine/
  archive/
  locks/
~~~

Ý nghĩa từng vùng:

| Thư mục | Nội dung | Vòng đời |
|---|---|---|
| objects | Bản ghi chính của đối tượng | Theo vòng đời nghiệp vụ |
| indexes | Chỉ mục dẫn xuất để tra cứu nhanh | Có thể tái tạo từ dữ liệu chính |
| manifests | Metadata về generation, snapshot hoặc tập dữ liệu | Cập nhật theo phiên bản |
| staging | Tệp đang được tạo hoặc chuẩn bị công bố | Dọn sau recovery khi xác định an toàn |
| quarantine | Tệp lỗi hoặc chưa xác định được trạng thái | Giữ để điều tra hoặc phục hồi |
| archive | Dữ liệu đã hết hoạt động nhưng cần lưu giữ | Theo chính sách retention |
| locks | Tệp dùng trong giao thức khóa liên tiến trình | Không xóa khi có thể còn tiến trình giữ khóa |

Không nhất thiết ứng dụng nào cũng cần tất cả các vùng trên. Chỉ tạo vùng khi có quy trình cụ thể sử dụng nó.

### Không trộn tệp tạm với dữ liệu đã commit

Một tệp tạm có thể chưa ghi đủ, chưa có checksum hoặc chưa được công bố. Nếu đặt cùng tên và cùng phần mở rộng với dữ liệu chính, công cụ liệt kê có thể nhầm nó là một bản ghi hợp lệ.

Dùng tiền tố hoặc hậu tố riêng, chẳng hạn .pending-...tmp, và quy định rõ cách recovery nhận diện tệp tạm. Tệp tạm cần nằm trên cùng hệ thống tệp với tệp đích nếu muốn dùng atomic move để công bố.

### Tách backup khỏi vùng dữ liệu chính

Backup cần có chính sách lưu giữ, quyền truy cập và kiểm tra restore riêng. Nếu backup nằm cùng một thiết bị hoặc cùng một vùng lỗi với dữ liệu chính, một sự cố thiết bị có thể làm mất cả hai. Có thể dùng thư mục backup riêng trong ví dụ phát triển, nhưng môi trường thật nên đánh giá một thiết bị hoặc vị trí lưu trữ độc lập.

## 3. Chọn khóa ổn định cho đường dẫn

Đường dẫn nên được tạo từ định danh ổn định, chẳng hạn UUID hoặc ID nội bộ do ứng dụng quản lý. Tránh dùng trực tiếp tên hiển thị, email hoặc chuỗi do request tùy ý cung cấp.

Ví dụ:

~~~text
objects/
  4f/
    4f9c2d7a-3f9a-4d6d-a3a7-2c6a1b4e8c21.json
~~~

Nếu tên người dùng thay đổi, đường dẫn theo UUID vẫn giữ nguyên. Nếu đường dẫn phụ thuộc tên hiển thị, đổi tên có thể buộc ứng dụng di chuyển tệp và cập nhật mọi chỉ mục tham chiếu.

Một quy tắc ánh xạ cần có các thuộc tính:

- Ổn định qua các lần chạy và giữa các máy.
- Chỉ tạo thành phần đường dẫn do ứng dụng kiểm soát.
- Không cho dữ liệu đầu vào chèn dấu phân cách hoặc thành phần điều hướng.
- Có cách xác minh ID bên trong bản ghi.
- Có version nếu thuật toán phân vùng có thể thay đổi.

Cấu trúc thư mục là một phần của định dạng lưu trữ. Đổi thuật toán tạo đường dẫn mà không có kế hoạch di trú có thể làm ứng dụng không tìm thấy dữ liệu cũ.

## 4. Phân vùng theo tiền tố của ID

Một cách đơn giản là lấy một phần đầu của ID làm tên thư mục. Với UUID, có thể dùng một hoặc hai byte đầu ở dạng hex.

Ví dụ dùng hai ký tự hex đầu:

~~~text
objects/
  00/
    00a1...json
  01/
    01b2...json
  02/
    02c3...json
  ...
  ff/
    ff91...json
~~~

Hai ký tự hex tạo tối đa 256 bucket. Nếu ID phân bố đều, số đối tượng trung bình trong mỗi bucket xấp xỉ tổng số đối tượng chia cho 256.

Với UUID ngẫu nhiên phiên bản 4, các bit đầu phù hợp để chia bucket. Nếu dùng UUID theo thời gian hoặc ID tự tăng, hãy đo phân bố tiền tố trước; có thể dùng hash ổn định thay cho tiền tố gốc.

Ví dụ:

| Tổng số đối tượng | Số bucket | Trung bình mỗi bucket |
|---:|---:|---:|
| 25.600 | 256 | 100 |
| 256.000 | 256 | 1.000 |
| 2.560.000 | 256 | 10.000 |
| 25.600.000 | 256 | 100.000 |

Đây chỉ là phép tính trung bình. Phân bố thực tế có thể lệch nếu ID không ngẫu nhiên hoặc tiền tố không phân bố đều. Hãy đo phân bố bucket thay vì giả định.

### Ví dụ tạo bucket từ UUID

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path objectPath(Path root, UUID objectId) {
    String id = objectId.toString();
    String bucket = id.substring(0, 2);

    return root
        .resolve("objects")
        .resolve("v1")
        .resolve(bucket)
        .resolve(id + ".json");
}
~~~

UUID có định dạng chuẩn với ký tự hex và dấu gạch ngang. Ví dụ này dùng UUID làm ID nội bộ; nếu ID đến từ nguồn khác, cần xác thực hoặc mã hóa nó trước khi tạo đường dẫn.

### Khi nào cần thêm tầng thư mục?

Nếu một bucket vẫn có quá nhiều tệp theo workload đo được, có thể dùng thêm một phần tiền tố:

~~~text
objects/
  4f/
    9c/
      4f9c2d7a-3f9a-4d6d-a3a7-2c6a1b4e8c21.json
~~~

Hai tầng hai ký tự hex tạo tối đa 65.536 thư mục lá. Số thư mục thực tế chỉ tăng khi có bucket được sử dụng. Cách này giảm số tệp trung bình trong mỗi thư mục nhưng tăng số thư mục và thao tác metadata.

Không nên thêm tầng chỉ vì dự đoán. Hãy dùng số lượng đối tượng, phân bố ID, thời gian liệt kê, chi phí backup và giới hạn đường dẫn để quyết định.

## 5. Phân vùng theo hash của định danh

Nếu ID không có phân bố tốt hoặc có tiền tố tập trung, có thể tính hash ổn định rồi dùng một phần digest để chọn bucket.

Luồng ánh xạ:

~~~text
Stable object ID
       |
       v
UTF-8 bytes
       |
       v
SHA-256
       |
       v
Hex prefix
       |
       v
Directory bucket
       |
       v
Object file
~~~

Ví dụ Java:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

static String firstByteHex(byte value) {
    char[] digits = "0123456789abcdef".toCharArray();
    int unsigned = value & 0xff;
    return new String(new char[] {
        digits[unsigned >>> 4],
        digits[unsigned & 0x0f]
    });
}

static String bucketFor(UUID objectId)
        throws NoSuchAlgorithmException {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(objectId.toString().getBytes(StandardCharsets.UTF_8));

    return firstByteHex(digest[0]);
}
~~~

Hàm firstByteHex chuyển byte đầu thành hai chữ số hex chữ thường, nên ví dụ tương thích Java 11.

Hash ở đây chỉ dùng để phân bố thư mục. Nó không phải bằng chứng xác thực và không cần được xem như cơ chế bảo mật. Tên tệp vẫn nên chứa ID nội bộ hoặc có metadata để xác minh đối tượng.

### Dùng bao nhiêu bit cho bucket?

Mỗi chữ số hex biểu diễn 4 bit:

| Tiền tố | Số bit | Số bucket tối đa |
|---|---:|---:|
| 1 ký tự hex | 4 | 16 |
| 2 ký tự hex | 8 | 256 |
| 3 ký tự hex | 12 | 4.096 |
| 4 ký tự hex | 16 | 65.536 |

Nhiều bucket làm giảm số tệp trung bình mỗi thư mục nhưng tăng số thư mục. Hãy cân bằng chi phí liệt kê, metadata và số lượng đối tượng dự kiến. Không cần tạo trước tất cả bucket; chỉ tạo thư mục khi có đối tượng cần lưu.

## 6. Phân vùng theo tenant hoặc namespace

Nếu ứng dụng phục vụ nhiều tenant, có thể đặt tenant thành tầng thư mục đầu tiên:

~~~text
objects/
  tenant-a/
    00/
    01/
  tenant-b/
    00/
    01/
~~~

Cách này có lợi khi:

- Backup hoặc archive theo tenant.
- Có chính sách retention khác nhau.
- Cần giới hạn quyền truy cập theo tenant.
- Cần di chuyển một tenant sang vùng lưu trữ khác.
- Các thao tác nghiệp vụ thường giới hạn trong một tenant.

Tenant ID phải được ánh xạ an toàn như object ID. Không dùng trực tiếp tên tenant do người dùng nhập làm thư mục. Nếu tenant có thể đổi tên, nên dùng tenant ID bất biến và giữ tên hiển thị trong metadata.

Nếu tenant có rất nhiều đối tượng, có thể kết hợp tenant partition với hash bucket. Nhưng cần tránh tạo quá nhiều tầng, đặc biệt khi số tenant lớn và mỗi tenant chỉ có vài bản ghi.

### Kiểm tra quyền truy cập

Việc đặt tenant thành thư mục không tự tạo ra ranh giới bảo mật. Ứng dụng vẫn phải kiểm tra quyền trước khi đọc hoặc ghi. Quyền hệ thống tệp có thể hỗ trợ cô lập, nhưng không thay thế kiểm tra tenant ở tầng nghiệp vụ.

## 7. Phân vùng theo thời gian và vòng đời

Dữ liệu nhật ký, sự kiện hoặc snapshot thường có quy luật truy cập theo thời gian. Có thể tổ chức theo ngày hoặc tháng:

~~~text
events/
  2026/
    12/
      09/
        shard-00.log
        shard-01.log
~~~

Ưu điểm:

- Dọn dữ liệu cũ theo khoảng thời gian.
- Backup hoặc archive theo tháng.
- Đọc dữ liệu của một khoảng thời gian mà không quét toàn bộ kho.
- Tách dữ liệu nóng và dữ liệu ít truy cập.

Cần quy định múi giờ, thường dùng UTC cho tên partition. Nếu dùng giờ địa phương, thay đổi múi giờ hoặc daylight saving có thể khiến cùng một thời điểm rơi vào partition khác nhau giữa các máy.

Không nên tạo thư mục theo ngày cho mọi loại dữ liệu. Nếu mỗi ngày chỉ có vài đối tượng và không có nhu cầu truy vấn theo thời gian, cây thư mục có thể trở nên thưa và khó quản lý. Chỉ dùng thời gian làm partition key khi nó phản ánh workload hoặc vòng đời thực tế.

### Dữ liệu bất biến và dữ liệu cập nhật liên tục

Log hoặc event bất biến phù hợp với partition theo thời gian vì dữ liệu cũ ít thay đổi. Hồ sơ người dùng thường được cập nhật theo ID; partition theo ID hoặc hash thường phù hợp hơn.

Hãy chọn partition key theo cách truy cập và cập nhật, không chỉ theo trường dữ liệu có sẵn.

## 8. Phân vùng theo kích thước hoặc segment

Một số ứng dụng nối nhiều record vào các tệp segment có kích thước mục tiêu. Ví dụ:

~~~text
journal/
  segment-000001.log
  segment-000002.log
  segment-000003.log
~~~

Khi segment hiện tại đạt ngưỡng kích thước, writer tạo segment mới. Cách này giúp:

- Giới hạn kích thước từng tệp.
- Backup hoặc archive theo segment.
- Phục hồi log theo đơn vị nhỏ hơn.
- Tránh phải di chuyển hoặc viết lại một tệp tăng mãi.

Kích thước segment cần dựa trên thời gian phục hồi, dung lượng bộ nhớ, tốc độ ghi và chi phí mở tệp. Một segment lớn giảm số lượng file nhưng tăng lượng dữ liệu phải quét khi recovery. Segment nhỏ làm tăng số file và metadata.

Tên segment cần có thứ tự ổn định, chẳng hạn sequence tăng dần. Không dựa riêng vào thời gian sửa đổi của hệ thống tệp để xác định thứ tự commit.

## 9. Thiết kế một cấu trúc kết hợp

Một ứng dụng có thể kết hợp tenant, hash bucket và vòng đời:

~~~text
app-data/
  objects/
    v1/
      tenant-a/
        00/
          0001...json
        01/
          0102...json
      tenant-b/
        00/
          00ab...json
  indexes/
    v1/
  manifests/
  staging/
  quarantine/
  archive/
  locks/
~~~

Cấu trúc này hỗ trợ truy cập theo tenant và phân bố các đối tượng trong từng tenant. Tuy nhiên, cần cân nhắc số tenant, số bucket và số lượng đối tượng thực tế. Nếu mỗi tenant chỉ có rất ít đối tượng, một tầng bucket riêng cho từng tenant có thể không cần thiết.

### Nguyên tắc giữ cây thư mục ổn định

- Các tầng biểu diễn khái niệm ổn định như loại dữ liệu, tenant ID, version hoặc partition.
- Tên thư mục không phụ thuộc tên hiển thị có thể thay đổi.
- Quy tắc bucket được định nghĩa trong một nơi duy nhất.
- Không thay số bucket hoặc cách hash âm thầm.
- Có metadata version để biết cách tìm dữ liệu cũ.
- Có công cụ liệt kê và kiểm tra tệp mồ côi.
- Có kế hoạch di trú khi cần đổi layout.

## 10. Tạo thư mục an toàn bằng Files.createDirectories

Java NIO cung cấp Files.createDirectories để tạo thư mục cha còn thiếu.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

static Path prepareObjectDirectory(Path dataRoot, UUID objectId)
        throws IOException {
    String id = objectId.toString();
    String bucket = id.substring(0, 2);

    Path directory = dataRoot
        .toAbsolutePath()
        .normalize()
        .resolve("objects")
        .resolve("v1")
        .resolve(bucket);

    Files.createDirectories(directory);
    return directory;
}
~~~

createDirectories có thể được gọi khi thư mục đã tồn tại. Điều này thuận tiện khi nhiều request cùng cần chuẩn bị một bucket. Tuy nhiên, quyền truy cập, symbolic link hoặc việc thư mục bị thay đổi đồng thời vẫn có thể gây lỗi; ứng dụng cần kiểm soát quyền ghi vào root dữ liệu.

Không cần tạo sẵn mọi bucket lúc khởi động. Tạo theo nhu cầu giúp tránh một lượng lớn thư mục rỗng và giảm thời gian triển khai.

### Kiểm tra root dữ liệu

Root dữ liệu nên đến từ cấu hình tin cậy của ứng dụng. Không nhận root từ request của người dùng.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path initializeDataRoot(Path configuredRoot)
        throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();
    Files.createDirectories(root);

    if (!Files.isDirectory(root)) {
        throw new IOException("Data root không phải thư mục");
    }

    return root.toRealPath();
}
~~~

Nếu mô hình đe dọa yêu cầu chống symbolic link, cần kiểm tra các thành phần đường dẫn thực và quyền sở hữu thư mục. Kiểm tra normalize chỉ xử lý đường dẫn về mặt từ vựng; nó không tự ngăn một thư mục con trỏ ra ngoài root bằng symbolic link hoặc junction.

## 11. Ghi tệp nguyên tử trong bucket

Tệp tạm nên được tạo trong cùng thư mục với tệp đích để thao tác di chuyển có cơ hội nằm trên cùng hệ thống tệp. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void saveObject(Path directory, UUID objectId, byte[] bytes)
        throws IOException {
    Files.createDirectories(directory);

    Path target = directory.resolve(objectId + ".json");
    Path temporary = Files.createTempFile(directory, ".pending-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            java.nio.ByteBuffer buffer = java.nio.ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Ghi tệp tạm không tiến triển");
                }
            }

            channel.force(true);
        }

        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Hệ thống tệp không hỗ trợ atomic move cho bucket này", e
        );
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Ví dụ này giả định directory đã được xác định từ root đáng tin cậy và objectId là UUID. Trong ứng dụng thực tế, cần xác định rõ chính sách khi atomic move không được hỗ trợ. Không âm thầm coi thao tác move thông thường là tương đương nguyên tử.

force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng của provider và hệ thống. Nó không tự bảo đảm metadata của thư mục chứa entry mới đã bền vững trên mọi nền tảng. Yêu cầu durability sau mất điện cần được đánh giá theo hệ điều hành, hệ thống tệp và quy trình triển khai.

Khi dùng ATOMIC_MOVE, hành vi nếu tệp đích đã tồn tại có thể phụ thuộc implementation; các tùy chọn khác có thể không được áp dụng như khi move thông thường. Nếu cần thay thế tệp đã tồn tại, hãy kiểm thử hành vi trên provider mục tiêu hoặc dùng generation mới cùng manifest/pointer để công bố phiên bản.

## 12. Tách dữ liệu chính, chỉ mục và manifest

Khi số lượng tệp tăng, ứng dụng thường cần chỉ mục để tìm đối tượng theo một thuộc tính nghiệp vụ. Ví dụ, đường dẫn được tạo từ UUID nhưng request tìm theo email.

Một chỉ mục có thể ánh xạ:

~~~text
email -> objectId
objectId -> bucket path
~~~

Cần xác định nguồn dữ liệu chính:

- Nếu tệp đối tượng là dữ liệu chính, chỉ mục có thể được tái tạo bằng cách quét và đọc các tệp.
- Nếu manifest là nguồn chính, manifest phải được cập nhật và phục hồi theo một giao thức commit rõ ràng.
- Nếu chỉ mục không thể tái tạo, nó phải được bảo vệ và backup như dữ liệu chính.

Không cập nhật tệp đối tượng và chỉ mục bằng hai thao tác độc lập rồi giả định cả hai luôn cùng thành công. Tiến trình có thể dừng giữa hai thao tác.

Một số cách xử lý:

- Ghi journal cho thao tác thay đổi và replay khi khởi động.
- Dùng generation bất biến rồi công bố một manifest mới.
- Đưa chỉ mục thành dữ liệu dẫn xuất và tái tạo khi phát hiện không nhất quán.
- Ghi trạng thái chuyển tiếp để recovery biết thao tác đã đi đến bước nào.

Manifest nên có version, generation ID, số lượng đối tượng và checksum/digest nếu cần xác minh. Không nên dùng riêng timestamp để quyết định generation nào đã commit.

## 13. Liệt kê thư mục lớn mà không tải mọi đường dẫn vào bộ nhớ

Files.list trả về Stream<Path> và cần được đóng. Dùng try-with-resources:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static void visitBucket(Path bucket) throws IOException {
    try (Stream<Path> entries = Files.list(bucket)) {
        entries
            .filter(path -> Files.isRegularFile(
                path, java.nio.file.LinkOption.NOFOLLOW_LINKS))
            .filter(path -> path.getFileName().toString().endsWith(".json"))
            .forEach(path -> processObjectFile(path));
    }
}
~~~

processObjectFile là hàm xử lý bản ghi do ứng dụng cung cấp. Kiểm tra NOFOLLOW_LINKS giúp bộ lọc không coi symbolic link tới tệp ngoài cây dữ liệu là một tệp đối tượng thông thường.

Không gọi toList() hoặc collect toàn bộ đường dẫn nếu bucket có thể rất lớn và ứng dụng không cần giữ tất cả trong bộ nhớ.

Với xử lý có giới hạn tài nguyên, DirectoryStream cho phép duyệt từng entry:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void visitBucketInSequence(Path bucket) throws IOException {
    try (DirectoryStream<Path> entries = Files.newDirectoryStream(bucket, "*.json")) {
        for (Path entry : entries) {
            if (Files.isRegularFile(
                    entry, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
                processObjectFile(entry);
            }
        }
    }
}
~~~

Thứ tự duyệt không được bảo đảm là thứ tự nghiệp vụ. Nếu cần thứ tự theo ID hoặc thời gian, hãy sắp xếp trong từng batch hoặc dùng chỉ mục. Tránh sort toàn bộ hàng triệu đường dẫn trong bộ nhớ.

### Duyệt cây thư mục

Files.walk hoặc Files.walkFileTree có thể hữu ích cho kiểm kê toàn kho. Việc duyệt cây có thể tốn I/O đáng kể; nên chạy theo batch, giới hạn đồng thời và tránh thực hiện trong request latency-sensitive.

Không bật FOLLOW_LINKS trừ khi đã có chính sách rõ ràng. Mặc định Files.walkFileTree không theo symbolic link; điều này giúp tránh vô tình đi ra ngoài cây dữ liệu khi quét.

## 14. Phân trang và xử lý theo batch

Một công cụ kiểm kê hoặc backup không nên cố mở tất cả tệp cùng lúc. Có thể xử lý theo bucket:

1. Liệt kê danh sách bucket đang tồn tại.
2. Mở một bucket.
3. Xử lý tối đa một số đối tượng trong batch.
4. Ghi checkpoint hoặc cursor nếu tác vụ có thể tiếp tục.
5. Đóng stream và giải phóng tài nguyên.
6. Chuyển sang bucket tiếp theo.

Nếu thứ tự DirectoryStream không ổn định, checkpoint theo vị trí thứ tự duyệt không đáng tin cậy. Có thể checkpoint theo ID đã xử lý, theo manifest hoặc dùng một danh sách công việc được tạo ổn định.

Khi cần resume sau crash, tác vụ nên idempotent: chạy lại một batch không tạo bản sao hoặc làm hỏng dữ liệu đã xử lý. Ghi trạng thái tiến độ bằng file tạm và công bố an toàn.

## 15. Dọn tệp tạm, tệp mồ côi và dữ liệu hết hạn

Cấu trúc thư mục rõ ràng giúp việc dọn dẹp có phạm vi. Tuy nhiên, không được xóa chỉ dựa trên tên hoặc tuổi tệp mà không hiểu trạng thái.

Các nhóm cần phân biệt:

- Tệp tạm chưa được công bố.
- Tệp chính không còn được chỉ mục tham chiếu.
- Tệp được đánh dấu archive.
- Tệp trong quarantine chờ điều tra.
- Tệp lock có thể đang được tiến trình khác sử dụng.
- Tệp backup thuộc generation đã hết hạn.

### Quy tắc dọn staging

Một tiến trình cleanup có thể quét staging và tìm tệp tạm cũ hơn ngưỡng. Trước khi xóa, cần xác nhận không có writer đang sử dụng tệp đó. Có thể dùng lock, lease hoặc một giao thức trạng thái riêng.

Không xóa tệp lock chỉ vì nó cũ. Trên một số hệ thống, xóa rồi tạo lại lock file trong khi tiến trình khác đang giữ khóa có thể tạo hai inode hoặc hai đối tượng file khác nhau và phá vỡ phối hợp.

### Tệp mồ côi

Một tệp không được chỉ mục tham chiếu chưa chắc đã là rác. Nó có thể là bản ghi vừa được tạo nhưng chỉ mục chưa commit, hoặc một đối tượng cần phục hồi. Hãy dùng journal/manifest hoặc trạng thái generation để phân loại.

### Xóa theo vòng đời

Nếu dữ liệu có retention theo thời gian, nên dùng partition thời gian hoặc archive generation để xóa theo nhóm. Xóa một thư mục partition cần xác minh tất cả đối tượng trong đó đã hết hạn và không còn tham chiếu.

## 16. Backup và snapshot nhất quán theo thư mục

Sao chép cây thư mục trong khi writer vẫn cập nhật có thể tạo backup gồm dữ liệu từ nhiều thời điểm. Ví dụ, object A đã ở generation mới nhưng object B vẫn ở generation cũ.

Nếu các đối tượng độc lập, chính sách có thể cho phép snapshot không đồng thời tuyệt đối. Nếu nghiệp vụ cần một snapshot nhất quán, phải xác định điểm snapshot.

Các lựa chọn thường gặp:

- Tạm dừng writer trong thời gian tạo snapshot.
- Dùng khóa toàn kho trong khi chụp.
- Ghi generation bất biến rồi công bố manifest trỏ tới generation đã hoàn tất.
- Dùng snapshot ở cấp volume hoặc hệ thống lưu trữ nếu nền tảng hỗ trợ.

Một cách tổ chức generation:

~~~text
objects/
  generations/
    gen-000041/
    gen-000042/
  CURRENT
~~~

Writer tạo generation mới, xác thực toàn bộ dữ liệu và sau đó công bố CURRENT theo một thao tác ghi an toàn. Backup có thể sao chép generation đã hoàn tất mà không phải đoán từng tệp đang được cập nhật.

Manifest/CURRENT phải có version và checksum nếu cần. Cần có quy trình dọn generation cũ sau khi chắc chắn không còn reader hoặc backup đang tham chiếu.

## 17. Khóa theo đối tượng, bucket hoặc kho

Phạm vi khóa cần tương ứng với vùng dữ liệu có thể xung đột.

| Phạm vi khóa | Ưu điểm | Hạn chế |
|---|---|---|
| Toàn kho | Dễ hiểu, bảo vệ thao tác nhiều bucket | Giảm khả năng song song |
| Theo bucket | Giảm tranh chấp giữa các bucket | Các đối tượng cùng bucket phải phối hợp |
| Theo đối tượng | Nhiều đối tượng độc lập có thể cập nhật đồng thời | Cần quản lý nhiều lock và thứ tự khóa |
| Theo record/region | Chính xác với định dạng positional | Giao thức phức tạp, dễ deadlock nếu không chuẩn hóa |

Với file-per-object, lock theo object ID thường hợp lý nếu nghiệp vụ không cập nhật nhiều đối tượng cùng lúc. Nếu thao tác liên quan nhiều object, cần khóa theo thứ tự ổn định để tránh deadlock.

Không tạo lock file từ chuỗi tùy ý của request. Dùng cùng ID an toàn hoặc một ánh xạ ổn định. Không xóa lock file trong khi có thể còn process giữ khóa.

FileLock là khóa advisory trên nhiều nền tảng. Mọi writer cần tuân thủ cùng giao thức. Trong cùng JVM, có thể cần thêm lock ở cấp thread vì FileLock không thay thế cơ chế đồng bộ nội bộ.

## 18. Thay đổi chiến lược phân vùng và di trú

Có thể đến lúc một bucket quá lớn hoặc cần thêm tầng thư mục. Không nên chỉ sửa hàm tạo path rồi triển khai; ứng dụng sẽ không tìm thấy dữ liệu đã lưu theo layout cũ.

### Version hóa layout

Ví dụ:

~~~text
objects/
  v1/
    00/
      object-a.json
  v2/
    00/
      0f/
        object-a.json
~~~

Metadata kho ghi layout version hiện tại và quy tắc ánh xạ. Reader có thể hỗ trợ cả v1 và v2 trong thời gian di trú.

### Di trú an toàn

1. Xác định số lượng, phân bố và trạng thái dữ liệu cũ.
2. Chọn quy tắc partition mới và ghi version.
3. Tạo reader đọc được layout cũ.
4. Ghi bản sao sang layout mới theo batch.
5. Xác minh ID, số lượng, checksum và chỉ mục.
6. Công bố manifest hoặc pointer tới layout mới.
7. Giữ layout cũ trong thời gian rollback.
8. Chỉ xóa layout cũ sau khi backup và restore đã được thử nghiệm.

Nếu có writer đang hoạt động trong lúc di trú, cần khóa, dual-write hoặc journal để bảo đảm các cập nhật mới không bị bỏ sót. Một cách đơn giản hơn là dừng writer trong thời gian chuyển đổi nếu yêu cầu vận hành cho phép.

### Không đổi số bucket tùy tiện

Nếu bucket được tính bằng hash modulo N, đổi N có thể làm phần lớn đối tượng chuyển bucket. Dùng prefix cố định của hash thường dễ mở rộng bằng cách thêm tầng hoặc tạo layout version mới hơn, nhưng việc thay đổi vẫn cần migration plan.

## 19. Quan sát và đo lường cấu trúc thư mục

Một cấu trúc thư mục cần được giám sát sau khi triển khai. Các chỉ số hữu ích:

- Tổng số đối tượng và tệp.
- Số tệp theo bucket.
- Số bucket đang được sử dụng.
- Số thư mục rỗng.
- Kích thước trung bình và phân vị kích thước tệp.
- Thời gian liệt kê bucket.
- Thời gian mở, đọc và ghi đối tượng.
- Số tệp tạm còn sót.
- Số tệp mồ côi hoặc lỗi checksum.
- Thời gian backup và restore.

Theo dõi độ lệch bucket. Nếu một vài bucket có số tệp cao bất thường, có thể ID không phân bố đều hoặc logic partition có lỗi.

Không chỉ đo trên máy phát triển với vài trăm tệp. Hãy tạo dữ liệu gần với quy mô dự kiến và chạy trên hệ điều hành, hệ thống tệp, ổ đĩa và cấu hình quyền giống môi trường triển khai.

## 20. Bảo mật đường dẫn và phân vùng

Cây thư mục là một phần của bề mặt bảo mật. Các nguyên tắc:

- Root dữ liệu lấy từ cấu hình tin cậy.
- Tenant ID và object ID được xác thực hoặc ánh xạ sang dạng an toàn.
- Không nối chuỗi request trực tiếp vào Path.
- Dùng Path.resolve cho từng thành phần.
- Kiểm tra containment theo thành phần đường dẫn khi cần.
- Giới hạn quyền đọc/ghi của root và các thư mục con.
- Có chính sách symbolic link/junction rõ ràng.
- Không cho người dùng tự chọn bucket hoặc version path tùy ý.
- Không đưa dữ liệu nhạy cảm vào tên thư mục hoặc log đường dẫn nếu không cần.

Path.normalize chỉ xử lý thành phần đường dẫn về mặt từ vựng. Nó không ngăn một thư mục con trỏ ra ngoài root bằng symbolic link. Nếu tác nhân không tin cậy có thể thay đổi thư mục đồng thời, còn có rủi ro TOCTOU giữa lúc kiểm tra và lúc mở tệp.

## 21. Kiểm thử cấu trúc thư mục với dữ liệu lớn

Nên kiểm thử cả logic ánh xạ lẫn hành vi vận hành.

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Khởi tạo | Root và bucket chưa tồn tại | Tạo đúng cây thư mục |
| Idempotency | Gọi createDirectories nhiều lần | Không làm hỏng thư mục đã có |
| Phân bố | Tạo nhiều ID ngẫu nhiên | Bucket phân bố trong giới hạn dự kiến |
| ID bất thường | Chuỗi chứa slash, backslash hoặc traversal | Bị từ chối hoặc ánh xạ an toàn |
| Quy tắc ổn định | Cùng ID qua nhiều lần chạy | Luôn tạo cùng path |
| Tăng quy mô | Tạo số lượng tệp lớn | Liệt kê, đọc và ghi nằm trong ngân sách đo |
| Bucket nóng | Một bucket có phân bố lệch | Phát hiện qua metric và xử lý theo kế hoạch |
| Atomic write | Dừng trong lúc ghi tệp tạm | Tệp chính cũ vẫn hợp lệ theo giao thức |
| Orphan | Tệp không có index hoặc index không có file | Công cụ kiểm kê phát hiện đúng |
| Cleanup | Tệp tạm đang được writer sử dụng | Không xóa nhầm dữ liệu đang hoạt động |
| Lock | Hai process cập nhật cùng object | Tuân thủ giao thức khóa |
| Backup | Chụp khi có writer | Snapshot đáp ứng chính sách nhất quán |
| Restore | Khôi phục generation | ID, số lượng và checksum hợp lệ |
| Migration | Chuyển v1 sang v2 | Không mất hoặc nhân đôi đối tượng |
| Symbolic link | Thư mục con trỏ ra ngoài root | Bị phát hiện hoặc từ chối theo chính sách |

Dùng thư mục tạm trong test. Với bài test quy mô lớn, chia batch và dọn dữ liệu sau khi hoàn tất. Không chạy benchmark bằng cách tạo hàng triệu tệp trên thư mục dữ liệu thật.

## 22. Quy trình thiết kế cấu trúc thư mục

Có thể đi theo trình tự:

1. Xác định loại đối tượng và vòng đời dữ liệu.
2. Xác định truy vấn phổ biến: theo ID, tenant, thời gian hay batch.
3. Chọn định danh ổn định và quy tắc ánh xạ path.
4. Ước lượng số lượng đối tượng và kích thước tăng trưởng.
5. Chọn một tầng hoặc nhiều tầng partition dựa trên phân bố dự kiến.
6. Tách dữ liệu chính, index, staging, quarantine, archive và lock khi cần.
7. Viết một Path resolver duy nhất để tạo đường dẫn.
8. Dùng createDirectories và atomic write theo giao thức đã định.
9. Xây công cụ liệt kê, kiểm kê, backup, cleanup và recovery.
10. Version hóa layout và chuẩn bị kế hoạch migration.
11. Đo trên môi trường mục tiêu và điều chỉnh dựa trên số liệu.

## Checklist thiết kế

Trước khi đưa cấu trúc thư mục vào vận hành, hãy xác nhận:

- Đường dẫn được tạo từ ID ổn định hay từ dữ liệu hiển thị có thể đổi?
- Root dữ liệu có đến từ cấu hình tin cậy không?
- Số lượng đối tượng dự kiến và tốc độ tăng trưởng đã được ước lượng chưa?
- Partition key phản ánh cách truy cập hoặc vòng đời dữ liệu không?
- Số bucket và số tầng được chọn dựa trên số liệu nào?
- Có đo phân bố bucket và phát hiện bucket nóng không?
- Tệp tạm có tách khỏi dữ liệu đã commit không?
- Chỉ mục có thể tái tạo hay cần được commit cùng dữ liệu chính?
- Có công cụ liệt kê theo batch mà không tải toàn bộ path vào bộ nhớ không?
- Cleanup có phân biệt tệp tạm, mồ côi, archive và lock không?
- Backup có snapshot nhất quán theo yêu cầu không?
- Lock có cùng giao thức giữa các process và thread không?
- Layout có version và kế hoạch di trú không?
- Có kiểm thử quy mô lớn, restore và symbolic link không?

## Kết luận

Cấu trúc thư mục cần phản ánh cách ứng dụng truy cập, cập nhật, backup và dọn dữ liệu. Một thư mục duy nhất có thể phù hợp khi quy mô nhỏ, nhưng khi số lượng đối tượng tăng, phân vùng theo ID, hash, tenant, thời gian hoặc segment giúp giới hạn phạm vi thao tác và quản lý vòng đời rõ hơn.

Hãy dùng định danh ổn định, quy tắc ánh xạ có version, tạo thư mục theo nhu cầu và tách dữ liệu đã commit khỏi tệp tạm. Kết hợp Path resolver tập trung, liệt kê theo batch, chỉ mục có thể phục hồi, khóa, snapshot và công cụ kiểm kê để giữ cây thư mục dễ vận hành khi dữ liệu tăng.

Không có một con số bucket hoặc giới hạn tệp phù hợp cho mọi hệ thống. Hãy đo trên workload và hệ thống tệp mục tiêu, sau đó chỉ thay đổi layout bằng một quy trình di trú có xác minh và rollback.

