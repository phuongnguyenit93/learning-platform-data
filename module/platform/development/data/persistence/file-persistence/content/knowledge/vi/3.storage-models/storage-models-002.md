# Lựa chọn một tệp cho toàn bộ dữ liệu hoặc một tệp cho mỗi đối tượng

## Mục tiêu của bài học

Khi lưu dữ liệu bằng hệ thống tệp, một quyết định kiến trúc quan trọng là chọn ranh giới của mỗi tệp. Ứng dụng có thể gom toàn bộ tập dữ liệu vào một tệp, hoặc chia dữ liệu thành nhiều tệp, mỗi tệp đại diện cho một đối tượng. Quyết định này ảnh hưởng đến chi phí đọc và ghi, khả năng cập nhật đồng thời, cách khôi phục khi có lỗi, quy trình backup và độ phức tạp khi vận hành.

Bài học này so sánh hai mô hình trong Java:

- **Một tệp cho toàn bộ dữ liệu (single-file model):** một tệp chứa nhiều đối tượng, chẳng hạn một JSON document chứa danh sách hoặc map người dùng.
- **Một tệp cho mỗi đối tượng (file-per-object model):** mỗi đối tượng có một tệp riêng, chẳng hạn "users/42.json" lưu người dùng có ID 42.

Không có mô hình nào luôn tốt hơn. Hãy chọn dựa trên cách ứng dụng đọc, cập nhật và bảo vệ dữ liệu, quy mô dự kiến, cùng các bảo đảm nhất quán mà nghiệp vụ yêu cầu.

## 1. Xác định ranh giới lưu trữ

Giả sử ứng dụng quản lý hồ sơ người dùng. Mỗi hồ sơ có ID, tên hiển thị và trạng thái. Dữ liệu có thể được tổ chức theo hai cách.

### Một tệp chứa toàn bộ dữ liệu

~~~text
data/
  users.json
~~~

Nội dung tệp có thể là một JSON object chứa nhiều hồ sơ:

~~~json
{
  "formatVersion": 1,
  "users": [
    { "id": "u-001", "displayName": "An", "active": true },
    { "id": "u-002", "displayName": "Bình", "active": false }
  ]
}
~~~

Tệp là đơn vị lưu trữ và thường cũng là đơn vị đọc, xác thực, cập nhật hoặc thay thế. Muốn sửa một hồ sơ, ứng dụng thường đọc tập dữ liệu, sửa đối tượng trong bộ nhớ, tuần tự hóa lại toàn bộ nội dung rồi công bố tệp mới.

### Mỗi đối tượng có một tệp

~~~text
data/
  users/
    u-001.json
    u-002.json
~~~

Mỗi tệp chứa một hồ sơ:

~~~json
{
  "formatVersion": 1,
  "id": "u-001",
  "displayName": "An",
  "active": true
}
~~~

Ứng dụng có thể đọc hoặc cập nhật một người dùng mà không cần đọc lại toàn bộ những người dùng còn lại. Muốn liệt kê tất cả, ứng dụng cần duyệt thư mục hoặc sử dụng thêm một chỉ mục.

### Ranh giới tệp cũng là ranh giới thao tác

Trước khi chọn mô hình, hãy trả lời ba câu hỏi:

1. Người dùng thường yêu cầu một đối tượng hay cả tập dữ liệu?
2. Một thao tác cập nhật thường thay đổi một đối tượng hay nhiều đối tượng cùng lúc?
3. Khi cập nhật thất bại, phạm vi dữ liệu nào cần được giữ nguyên?

Nếu phần lớn thao tác đọc và ghi xoay quanh một đối tượng độc lập, tách tệp có thể giảm lượng dữ liệu phải xử lý. Nếu ứng dụng thường tải và thay thế toàn bộ tập dữ liệu như một đơn vị, một tệp chung có thể đơn giản hơn.

## 2. So sánh hai mô hình

| Tiêu chí | Một tệp cho toàn bộ dữ liệu | Một tệp cho mỗi đối tượng |
|---|---|---|
| Đọc một đối tượng | Thường phải đọc và phân tích cả tệp | Đọc trực tiếp tệp của đối tượng |
| Ghi một đối tượng | Thường phải ghi lại toàn bộ tệp | Thường chỉ ghi lại một tệp |
| Đọc toàn bộ dữ liệu | Đọc một tệp, dễ tạo snapshot trong bộ nhớ | Duyệt nhiều tệp hoặc đọc chỉ mục |
| Cập nhật đồng thời | Dễ xung đột; thường cần khóa toàn bộ tệp | Có thể cập nhật các ID khác nhau độc lập nếu giao thức khóa phù hợp |
| Tính nguyên tử | Có thể thay thế một tệp như một đơn vị | Có thể thay thế từng tệp; không có giao dịch tự động trên nhiều tệp |
| Khôi phục lỗi | Một lỗi cấu trúc có thể ảnh hưởng toàn bộ tập dữ liệu | Lỗi thường giới hạn ở một số đối tượng, nhưng cần phát hiện tệp thiếu |
| Backup | Dễ sao chép một tệp, nhưng có thể phải sao chép lượng dữ liệu lớn | Có thể sao chép theo đối tượng; snapshot nhất quán toàn thư mục phức tạp hơn |
| Số lượng mục trong thư mục | Ít tệp, dễ quản lý | Có thể rất nhiều tệp, cần phân vùng thư mục |
| Thay đổi schema | Thường di trú toàn bộ tài liệu | Có thể di trú từng đối tượng hoặc hỗ trợ nhiều phiên bản cùng lúc |
| Độ phức tạp ban đầu | Thường thấp khi dữ liệu nhỏ | Cần quy ước tên tệp, liệt kê, xóa và xử lý tệp thiếu |
| Phù hợp | Dữ liệu nhỏ, thường được đọc/ghi theo lô | Dữ liệu độc lập, thường được truy cập theo ID |

Bảng trên mô tả xu hướng phổ biến. Hiệu năng thực tế phụ thuộc kích thước bản ghi, số lượng đối tượng, hệ thống tệp, thiết bị lưu trữ, cách tuần tự hóa và kiểu tải. Nên đo bằng workload đại diện trước khi quyết định dựa trên giả định về tốc độ.

## 3. Mô hình một tệp cho toàn bộ dữ liệu

### Cách hoạt động

Một luồng xử lý điển hình:

1. Mở tệp dữ liệu.
2. Đọc toàn bộ byte và giải mã thành cấu trúc dữ liệu.
3. Tìm đối tượng cần sửa và áp dụng thay đổi.
4. Xác thực toàn bộ trạng thái mới.
5. Tuần tự hóa toàn bộ tập dữ liệu.
6. Ghi vào tệp tạm, đồng bộ theo yêu cầu rồi thay thế tệp chính.

Ví dụ, một ứng dụng quản lý danh sách cấu hình có vài chục mục và luôn tải toàn bộ cấu hình khi khởi động. Đọc một tài liệu duy nhất giúp việc kiểm tra cấu trúc và phiên bản trở nên trực tiếp.

### Ưu điểm

- **Dễ đọc toàn bộ:** một lần mở tệp có thể lấy toàn bộ dữ liệu cần cho ứng dụng.
- **Cấu trúc đơn giản:** chỉ cần quản lý một đường dẫn dữ liệu chính và một quy trình cập nhật.
- **Dễ tạo bản chụp logic:** sau khi đọc và xác thực thành công, ứng dụng có một trạng thái đầy đủ trong bộ nhớ.
- **Dễ áp dụng ràng buộc giữa các đối tượng:** có thể kiểm tra ID trùng, tham chiếu và quy tắc tổng thể trên toàn bộ tập dữ liệu trước khi công bố.
- **Số lượng tệp thấp:** giảm công việc liệt kê và quản lý nhiều entry trong thư mục.

### Hạn chế

- **Đọc một đối tượng vẫn tốn chi phí của cả tập dữ liệu:** ứng dụng phải đọc và phân tích tài liệu lớn, trừ khi định dạng được thiết kế để truy cập ngẫu nhiên.
- **Cập nhật nhỏ có thể gây ghi lớn:** sửa một trường vẫn có thể yêu cầu tuần tự hóa và ghi lại toàn bộ tài liệu.
- **Cạnh tranh ghi:** hai tiến trình cùng đọc một phiên bản rồi ghi hai thay đổi khác nhau có thể khiến lần ghi sau làm mất thay đổi trước.
- **Phạm vi lỗi rộng:** nếu tài liệu bị cắt cụt hoặc không thể phân tích, toàn bộ tập dữ liệu có thể không sử dụng được.
- **Bộ nhớ tăng theo kích thước:** đọc toàn bộ tệp vào bộ nhớ có thể gây áp lực heap và thời gian khởi động.

### Ví dụ đọc và ghi cơ bản bằng Java

Ví dụ dưới đây tập trung vào byte của tệp; phần chuyển đổi JSON thành đối tượng được giao cho serializer mà ứng dụng lựa chọn. Method nằm bên trong một lớp Java:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readWholeDataset(Path datasetFile) throws IOException {
    if (Files.notExists(datasetFile)) {
        return new byte[0];
    }
    return Files.readAllBytes(datasetFile);
}

static void writeWholeDataset(Path datasetFile, byte[] encodedDataset)
        throws IOException {
    Path target = datasetFile.toAbsolutePath().normalize();
    Path parent = target.getParent();

    Files.createDirectories(parent);
    Files.write(
        target,
        encodedDataset,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
}
~~~

Đây là ví dụ đọc/ghi cơ bản. TRUNCATE_EXISTING có thể làm mất bản cũ nếu tiến trình dừng giữa lúc ghi. Với dữ liệu cần bảo vệ, nên ghi nội dung mới vào tệp tạm cùng hệ thống tệp rồi công bố bằng thao tác di chuyển nguyên tử sau khi đã ghi đầy đủ. Cần xử lý trường hợp nền tảng không hỗ trợ ATOMIC_MOVE theo chính sách đã định nghĩa.

### Cập nhật một phần tử trong tập dữ liệu

Giả sử ứng dụng dùng một Map trong bộ nhớ. Quy trình khái quát:

~~~java
byte[] currentBytes = readWholeDataset(datasetPath);
Dataset current = codec.decode(currentBytes);

current.replaceUser(updatedUser);
current.validate();

byte[] nextBytes = codec.encode(current);
writeAtomically(datasetPath, nextBytes);
~~~

codec đại diện cho thành phần tuần tự hóa do ứng dụng cung cấp; writeAtomically là quy trình ghi tệp tạm và công bố an toàn đã được xây dựng riêng. Ví dụ nhấn mạnh rằng việc sửa một phần tử trong cấu trúc bộ nhớ vẫn có thể dẫn đến ghi lại toàn bộ tệp.

Không nên chia sẻ cùng một đối tượng Dataset mutable cho nhiều luồng rồi để mỗi luồng tự ghi. Cần kiểm soát đồng bộ trong JVM và phối hợp với các tiến trình khác bằng giao thức khóa nếu có truy cập liên tiến trình.

## 4. Mô hình một tệp cho mỗi đối tượng

### Cách hoạt động

Với mô hình này, ID của đối tượng được ánh xạ sang một đường dẫn ổn định. Ví dụ:

~~~text
data/
  users/
    u-001.json
    u-002.json
    u-003.json
~~~

Luồng cập nhật một đối tượng:

1. Xác thực ID và tạo đường dẫn tương ứng.
2. Đọc tệp của đối tượng nếu cần cập nhật dựa trên trạng thái cũ.
3. Kiểm tra phiên bản và quy tắc nghiệp vụ của đối tượng.
4. Tuần tự hóa nội dung mới.
5. Ghi tệp tạm trong thư mục phù hợp.
6. Công bố tệp mới bằng thao tác di chuyển nguyên tử nếu được hỗ trợ.

### Ưu điểm

- **Truy cập theo ID trực tiếp:** ứng dụng có thể đọc một đối tượng mà không phân tích các đối tượng khác.
- **Ghi nhỏ:** cập nhật một đối tượng thường chỉ ghi một tệp.
- **Cô lập lỗi tốt hơn:** tệp hỏng thường ảnh hưởng đến đối tượng tương ứng; các tệp khác vẫn có thể đọc được.
- **Dễ phân công xử lý:** các tác vụ trên ID khác nhau có thể tiến hành độc lập khi không có ràng buộc chung.
- **Di trú từng phần:** ứng dụng có thể đọc nhiều phiên bản bản ghi và nâng cấp đối tượng khi nó được truy cập.
- **Dễ áp dụng chính sách theo đối tượng:** quyền truy cập, thời hạn lưu hoặc backup có thể được quản lý theo nhóm đối tượng.

### Hạn chế

- **Liệt kê tốn công:** đọc toàn bộ dữ liệu có thể phải mở hàng nghìn hoặc hàng triệu tệp.
- **Nhiều thao tác hệ thống tệp:** mỗi lần mở, tạo, đổi tên hoặc xóa đều liên quan đến metadata của hệ thống tệp.
- **Cần quy tắc tên tệp:** ID phải được ánh xạ an toàn, ổn định và tránh xung đột.
- **Giao dịch nhiều đối tượng phức tạp:** thay đổi nhiều tệp không tự động trở thành một giao dịch nguyên tử.
- **Backup toàn bộ kho khó hơn:** sao chép thư mục trong khi ứng dụng đang cập nhật có thể tạo snapshot gồm nhiều thời điểm khác nhau.
- **Quản lý thư mục:** thư mục có quá nhiều entry có thể gây khó khăn cho thao tác liệt kê và vận hành trên một số hệ thống.

### Tổ chức đường dẫn theo ID

Không dùng trực tiếp chuỗi tùy ý từ request làm tên tệp. Dữ liệu đầu vào có thể chứa dấu phân cách đường dẫn, ký tự đặc biệt hoặc chuỗi điều hướng thư mục. Tốt hơn là dùng ID do ứng dụng kiểm soát, chẳng hạn UUID, hoặc ánh xạ ID sang một dạng tên tệp an toàn.

Ví dụ với UUID:

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path userFile(Path root, UUID userId) {
    Path base = root.toAbsolutePath().normalize();
    return base.resolve("users").resolve(userId + ".json");
}
~~~

UUID có định dạng giới hạn nên không cho phép người gọi chèn thành phần đường dẫn tùy ý. Nếu ID nghiệp vụ là chuỗi tự do, hãy xác thực định dạng trước khi dùng hoặc mã hóa nó thành tên tệp an toàn. Không nên chỉ dựa vào việc gọi normalize rồi cho rằng đã chống được mọi trường hợp symbolic link hoặc thay đổi thư mục đồng thời.

### Ví dụ ghi một đối tượng

Method sau minh họa việc ghi nội dung một đối tượng qua tệp tạm. Đoạn mã giả định userId là UUID hợp lệ và nằm trong một lớp Java:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void saveUser(Path root, UUID userId, byte[] encodedUser)
        throws IOException {
    Path target = root.toAbsolutePath()
        .normalize()
        .resolve("users")
        .resolve(userId + ".json");

    Path parent = target.getParent();
    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(parent, "user-", ".tmp");
    boolean published = false;

    try {
        Files.write(
            temporary,
            encodedUser,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING
        );

        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Không hỗ trợ di chuyển nguyên tử", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Đoạn mã cho thấy phạm vi cập nhật chỉ là một đối tượng. Trong ứng dụng thực tế, cần cân nhắc đồng bộ dữ liệu bằng FileChannel.force(true) trước khi công bố nếu yêu cầu durability đòi hỏi. Cũng cần kiểm tra hành vi thay thế tệp đích với ATOMIC_MOVE trên hệ điều hành và hệ thống tệp mục tiêu; khi tùy chọn này được dùng, hành vi đối với đích đã tồn tại có thể phụ thuộc implementation.

### Liệt kê đối tượng

Để đọc toàn bộ người dùng, ứng dụng có thể duyệt thư mục:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void visitUserFiles(Path usersDirectory) throws IOException {
    if (Files.notExists(usersDirectory)) {
        return;
    }

    try (DirectoryStream<Path> stream =
             Files.newDirectoryStream(usersDirectory, "*.json")) {
        for (Path file : stream) {
            // Đọc, phân tích và xác thực từng hồ sơ.
        }
    }
}
~~~

Không nên giả định thứ tự duyệt thư mục là thứ tự nghiệp vụ. Nếu cần sắp xếp, lọc hoặc phân trang hiệu quả, ứng dụng có thể cần chỉ mục riêng. Chỉ mục phải có quy trình cập nhật và phục hồi vì nó có thể lệch khỏi các tệp đối tượng nếu tiến trình dừng giữa các thao tác.

## 5. Tác động đến hiệu năng và tài nguyên

### Đọc một đối tượng

Với một tệp chung, chi phí đọc thường tăng theo kích thước toàn bộ tập dữ liệu. Với một tệp mỗi đối tượng, chi phí đọc gần với kích thước của đối tượng cần truy cập, cộng chi phí mở tệp và tra cứu đường dẫn.

Nếu ứng dụng thường xuyên tải toàn bộ dữ liệu, lợi thế đọc theo ID của file-per-object có thể không bù được chi phí mở rất nhiều tệp.

### Cập nhật một đối tượng

Giả sử có N đối tượng và mỗi đối tượng có kích thước trung bình S byte.

- Với một tệp chung được tuần tự hóa lại toàn bộ, một lần cập nhật có thể đọc và ghi lượng dữ liệu tỷ lệ với N × S.
- Với file-per-object, cập nhật một đối tượng thường ghi lượng dữ liệu tỷ lệ với S, nhưng vẫn phải trả chi phí thao tác metadata của tệp.

Đây là mô hình ước lượng để suy nghĩ về chi phí, không phải công thức dự đoán thời gian chạy. Bộ đệm, cache hệ điều hành, kích thước tệp, số lượng file, thiết bị lưu trữ và cách serializer hoạt động đều ảnh hưởng kết quả.

### Đọc toàn bộ tập dữ liệu

Một tệp chung thuận tiện cho thao tác đọc toàn bộ nếu kích thước vừa với bộ nhớ. File-per-object cần duyệt thư mục, mở từng tệp và xử lý từng bản ghi. Có thể giảm chi phí bằng cách:

- Dùng chỉ mục chứa ID và thông tin cần tìm.
- Đọc theo lô thay vì mở tất cả tệp cùng lúc.
- Phân trang kết quả.
- Giới hạn số tác vụ I/O đồng thời.
- Cache những đối tượng thường được truy cập.

Chỉ mục hoặc cache là dữ liệu dẫn xuất. Phải có cách tái tạo chúng từ dữ liệu chính sau sự cố hoặc khi phát hiện không nhất quán.

### Số lượng tệp và phân vùng thư mục

Nếu lưu một tệp cho mỗi đối tượng, không nên mặc định đặt tất cả tệp trong cùng một thư mục khi số lượng có thể tăng rất lớn. Có thể phân vùng theo tiền tố ID hoặc hash:

~~~text
data/
  users/
    0a/
      0a71...json
    0b/
      0b52...json
    0c/
      0c93...json
~~~

Phân vùng giúp giới hạn số entry trong một thư mục và làm rõ cách phân bố dữ liệu. Quy tắc phân vùng phải ổn định: nếu đổi thuật toán ánh xạ, ứng dụng cần biết cách tìm những tệp được tạo theo quy tắc cũ hoặc có kế hoạch di trú.

Đừng chọn số tầng thư mục hoặc số bucket chỉ dựa trên phỏng đoán. Đo số lượng đối tượng dự kiến, khả năng liệt kê, thời gian backup và hành vi trên hệ thống tệp triển khai.

## 6. Cập nhật đồng thời và tính nhất quán

Ranh giới tệp ảnh hưởng trực tiếp đến phạm vi khóa và phạm vi nguyên tử.

### Với một tệp chung

Hai tiến trình có thể cùng đọc phiên bản A. Tiến trình thứ nhất thay đổi người dùng 1 rồi ghi phiên bản B. Tiến trình thứ hai thay đổi người dùng 2 dựa trên phiên bản A rồi ghi phiên bản C. Nếu không phối hợp, phiên bản C có thể không chứa thay đổi của tiến trình thứ nhất.

Để tránh lost update, khóa phải bao phủ toàn bộ chu trình đọc, sửa và công bố. Khóa chỉ bao quanh thao tác ghi cuối cùng là chưa đủ vì dữ liệu được sửa có thể đã dựa trên snapshot cũ.

Có thể dùng một tệp khóa ổn định riêng cho kho dữ liệu, cùng FileChannel.lock() để phối hợp giữa các tiến trình. Trong cùng JVM, cần thêm cơ chế đồng bộ luồng nếu nhiều thread cùng thao tác.

### Với một tệp mỗi đối tượng

Các tiến trình cập nhật hai ID khác nhau có thể hoạt động độc lập nếu không có ràng buộc nghiệp vụ chung. Nhưng hai tiến trình cùng sửa một ID vẫn có nguy cơ lost update.

Một phương án là dùng một tệp khóa cho từng ID. Tên khóa phải được tạo từ ID đã xác thực và vòng đời của tệp khóa phải ổn định. Không xóa rồi tạo lại tệp khóa khi còn tiến trình có thể đang khóa nó.

Nếu cập nhật hai đối tượng có quan hệ, chẳng hạn chuyển tiền giữa hai tài khoản, việc ghi nguyên tử riêng từng tệp không bảo đảm cả hai cùng thành công hoặc cùng thất bại. Cần một giao thức giao dịch ở cấp ứng dụng, ví dụ journal có trạng thái commit/recovery, hoặc chọn hệ quản trị dữ liệu có giao dịch phù hợp.

### Bảng phạm vi bảo đảm

| Thao tác | Một tệp chung | Một tệp mỗi đối tượng |
|---|---|---|
| Thay một tệp bằng rename nguyên tử | Có thể công bố toàn bộ snapshot trong một thao tác trên hệ thống hỗ trợ | Có thể công bố một đối tượng trong một thao tác |
| Cập nhật hai đối tượng | Có thể nằm trong cùng snapshot tệp | Cần phối hợp nhiều tệp và xử lý trạng thái dở |
| Hai người ghi cùng lúc | Thường cần khóa ở cấp kho | Cần khóa theo đối tượng hoặc phạm vi giao nhau |
| Đọc trong lúc công bố | Người đọc có thể thấy tệp cũ hoặc mới theo bảo đảm của hệ thống | Người đọc một đối tượng có thể thấy bản cũ hoặc mới của tệp đó |
| Nhất quán nhiều đối tượng | Có thể xác thực và công bố toàn bộ trạng thái như một đơn vị | Phải tự thiết kế cơ chế nhất quán nhiều tệp |

Tính nguyên tử của một thao tác đổi tên không thay thế cho transaction. Khi một nghiệp vụ đòi hỏi nhiều thay đổi cùng thành công, phải thiết kế điểm commit và quy trình phục hồi cho toàn bộ nhóm thay đổi.

## 7. Khôi phục và xử lý dữ liệu hỏng

### Một tệp chung

Nếu tài liệu JSON bị cắt cụt, parser có thể không đọc được bất kỳ đối tượng nào. Nên giữ bản trước hoặc dùng thế hệ tệp, checksum và quy trình xác thực trước khi công bố.

Một thiết kế có thể giữ:

~~~text
data/
  users.current
  users.previous
  users.tmp
~~~

Tên tệp chỉ là minh họa; ứng dụng cần quy định rõ cách xác định bản đã commit. Không nên chọn tệp chỉ dựa vào thời gian sửa đổi. Hãy kiểm tra định dạng, version, checksum và quy tắc nghiệp vụ trước khi khôi phục.

### Một tệp mỗi đối tượng

Nếu "u-002.json" hỏng, ứng dụng có thể đánh dấu riêng đối tượng đó là lỗi trong khi tiếp tục đọc những hồ sơ hợp lệ khác. Điều này giảm phạm vi ảnh hưởng nhưng làm tăng số trường hợp cần xử lý:

- Tệp không tồn tại dù chỉ mục có ID.
- Tệp tồn tại nhưng ID bên trong không khớp tên tệp.
- Tệp có phiên bản cũ hoặc checksum sai.
- Tệp tạm còn sót sau khi tiến trình dừng.
- Có tệp mồ côi không còn được tham chiếu.
- Một số tệp đã được cập nhật, một số chưa, trong một nghiệp vụ nhiều đối tượng.

Ứng dụng nên có quy tắc phân biệt đối tượng không tồn tại, đối tượng bị lỗi và lỗi I/O tạm thời. Không được tự động ghi đè tệp hỏng bằng đối tượng rỗng nếu chưa có chính sách phục hồi rõ ràng.

## 8. Backup và snapshot nhất quán

### Backup một tệp chung

Một tệp chung thuận tiện để sao chép vì toàn bộ tập dữ liệu nằm trong một đối tượng hệ thống tệp. Tuy nhiên, sao chép trong khi ứng dụng đang ghi có thể tạo bản sao không nhất quán. Có thể phối hợp khóa, tạo snapshot qua tệp generation bất biến hoặc tạm dừng cập nhật trong thời gian chụp.

### Backup nhiều tệp đối tượng

Sao chép cả thư mục trong lúc ứng dụng vẫn cập nhật từng đối tượng có thể tạo ra tập hợp gồm một số bản cũ và một số bản mới. Nếu các đối tượng độc lập, điều này có thể chấp nhận được theo chính sách. Nếu chúng phải nhất quán với nhau, cần một snapshot có định nghĩa rõ.

Một cách tiếp cận là tạo generation bất biến: ghi các tệp vào một thư mục generation mới, xác thực chúng, rồi công bố manifest hoặc con trỏ chỉ đến generation đã hoàn tất. Việc cập nhật manifest cũng cần cơ chế ghi an toàn. Backup có thể lấy một generation đã hoàn tất mà không phải đoán trạng thái của từng tệp đang thay đổi.

Trong cả hai mô hình, cần kiểm tra bản sao bằng checksum hoặc đọc thử và thực hiện diễn tập restore. Một bản backup chưa từng được phục hồi thử chưa chứng minh được rằng ứng dụng có thể sử dụng nó.

## 9. Di trú schema và thay đổi cấu trúc

### Một tệp chung

Nếu tất cả đối tượng nằm trong một tài liệu có cùng schema, một lần di trú có thể đọc toàn bộ, chuyển đổi và ghi lại tài liệu mới. Quy trình này dễ kiểm soát theo một phiên bản nhưng có thể tốn bộ nhớ và thời gian khi dữ liệu lớn.

Nên ghi phiên bản định dạng ở cấp tài liệu. Trước khi công bố, cần xác thực số lượng bản ghi, ID duy nhất và các ràng buộc quan trọng. Giữ bản trước để có thể quay lại nếu xác thực thất bại.

### Một tệp mỗi đối tượng

Mỗi tệp có thể mang phiên bản schema riêng. Ứng dụng có thể hỗ trợ đọc nhiều phiên bản và di trú từng đối tượng khi được truy cập hoặc chạy một tác vụ nền theo lô.

Cách này tránh phải di trú toàn bộ trong một lần, nhưng có thể khiến nhiều phiên bản cùng tồn tại trong thời gian dài. Cần đặt giới hạn cho thời gian hỗ trợ định dạng cũ và có báo cáo tiến độ để biết còn bao nhiêu đối tượng chưa được nâng cấp.

### Quy tắc tương thích

Dù chọn mô hình nào, hãy xác định:

- Trường mới có giá trị mặc định nào khi đọc dữ liệu cũ?
- Trường bị loại bỏ có được bỏ qua hay cần chuyển đổi?
- Kiểu dữ liệu thay đổi được chuyển đổi theo quy tắc nào?
- Phiên bản không được hỗ trợ sẽ bị từ chối hay đưa vào vùng cách ly?
- Có thể rollback sau khi di trú một phần không?

Không nên thay đổi schema và ghi đè dữ liệu cũ trước khi xác thực kết quả chuyển đổi.

## 10. Khi nào nên chọn từng mô hình?

### Chọn một tệp cho toàn bộ dữ liệu khi

- Tập dữ liệu nhỏ hoặc có giới hạn rõ ràng.
- Ứng dụng thường tải toàn bộ dữ liệu khi khởi động.
- Các thay đổi thường được xử lý theo lô.
- Cần kiểm tra ràng buộc giữa các đối tượng trước khi công bố một snapshot.
- Tần suất ghi thấp và có thể tuần tự hóa cập nhật bằng một khóa.
- Việc thay thế toàn bộ tệp vẫn nằm trong ngân sách thời gian và bộ nhớ.

Ví dụ: tệp cấu hình ứng dụng, danh sách quy tắc nhỏ, metadata của một công cụ cục bộ hoặc catalog ít thay đổi.

### Chọn một tệp cho mỗi đối tượng khi

- Số lượng đối tượng lớn hoặc tăng theo thời gian.
- Các thao tác thường nhắm đến một ID cụ thể.
- Đối tượng tương đối độc lập và ít cần giao dịch nhiều bản ghi.
- Một cập nhật nhỏ không nên buộc ghi lại toàn bộ tập dữ liệu.
- Có nhu cầu cách ly lỗi, di trú hoặc backup theo nhóm đối tượng.
- Có thể xây dựng quy tắc đặt tên, phân vùng thư mục, liệt kê và khóa theo ID.

Ví dụ: hồ sơ người dùng độc lập, trạng thái từng job, tài liệu cục bộ theo ID hoặc cache bền vững của từng thực thể.

### Khi nào nên cân nhắc mô hình khác?

Nếu ứng dụng cần truy vấn theo nhiều thuộc tính, lọc và sắp xếp phức tạp, giao dịch nhiều đối tượng, cập nhật đồng thời cao hoặc truy cập từ nhiều máy, việc tự xây các chỉ mục, khóa và transaction trên tệp có thể trở nên quá phức tạp. Khi đó nên đánh giá database nhúng hoặc hệ quản trị cơ sở dữ liệu phù hợp với yêu cầu.

## 11. Mô hình kết hợp: chia shard hoặc bucket

Hai lựa chọn trên không phải hai cực duy nhất. Một ứng dụng có thể chia dữ liệu thành nhiều nhóm, mỗi nhóm nằm trong một tệp:

~~~text
data/
  users/
    shard-00.json
    shard-01.json
    shard-02.json
    shard-03.json
~~~

ID được ánh xạ vào một shard bằng hàm hash ổn định. Mỗi shard chứa nhiều đối tượng, nhờ đó số tệp thấp hơn file-per-object và cập nhật không phải ghi lại toàn bộ tập dữ liệu.

Mô hình shard có các đánh đổi riêng:

- Đọc một đối tượng vẫn phải đọc hoặc tìm trong shard tương ứng.
- Cập nhật một đối tượng thường ghi lại shard, nên các đối tượng trong cùng shard có thể tranh chấp.
- Đổi số shard có thể làm thay đổi vị trí của nhiều đối tượng và cần di trú.
- Backup và khôi phục có thể thực hiện theo shard, nhưng giao dịch giữa các shard vẫn cần giao thức riêng.

Mô hình này hữu ích khi một tệp chung đã quá lớn nhưng một tệp cho mỗi đối tượng tạo ra quá nhiều tệp. Tuy vậy, chỉ nên thêm shard khi số liệu đo được cho thấy cần thiết.

## 12. Quy trình ra quyết định

Có thể đi theo trình tự sau để chọn mô hình:

1. **Đo kích thước dữ liệu:** số lượng đối tượng, kích thước trung bình và tốc độ tăng.
2. **Đo mẫu truy cập:** tỷ lệ đọc một đối tượng so với đọc toàn bộ; số lần cập nhật mỗi giây; số đối tượng thay đổi trong một nghiệp vụ.
3. **Xác định tính nhất quán:** một đối tượng có độc lập không, hay nhiều đối tượng phải cùng commit?
4. **Xác định cách khôi phục:** lỗi ở một bản ghi có được phép làm dừng toàn bộ kho không?
5. **Xác định cách backup:** cần snapshot toàn bộ tại một thời điểm hay backup theo đối tượng?
6. **Thử nghiệm trên nền tảng mục tiêu:** đo thời gian đọc, ghi, liệt kê, backup và restore.
7. **Đánh giá độ phức tạp:** tính cả khóa, chỉ mục, di trú schema, dọn tệp mồ côi và phục hồi.

Không chỉ đo thao tác ghi thành công. Hãy đo cả trường hợp khởi động lạnh, đọc toàn bộ, cập nhật đồng thời, thư mục lớn, backup và phục hồi sau lỗi mô phỏng.

## 13. Ma trận kiểm thử theo mô hình

| Nhóm kiểm thử | Một tệp chung | Một tệp mỗi đối tượng |
|---|---|---|
| Khởi tạo | Tệp chưa tồn tại, tệp rỗng, tài liệu sai định dạng | Thư mục chưa tồn tại, chưa có đối tượng, tên tệp sai |
| Đọc | Tập dữ liệu lớn, ID không tồn tại | Đọc ID có/không có tệp, ID không khớp nội dung |
| Ghi | Lỗi giữa lúc ghi tệp tạm, lỗi khi công bố | Lỗi khi ghi một đối tượng, lỗi khi thay thế tệp đích |
| Đồng thời | Hai tiến trình sửa hai đối tượng khác nhau trong cùng tài liệu | Hai tiến trình sửa cùng ID và hai ID khác nhau |
| Nhất quán | Kiểm tra ràng buộc trên toàn bộ snapshot | Kiểm tra nghiệp vụ cập nhật nhiều tệp bị dừng giữa chừng |
| Toàn vẹn | Cắt cụt tài liệu, checksum sai, phiên bản lạ | Một tệp hỏng, tệp mồ côi, thiếu tệp được tham chiếu |
| Backup | Chụp tệp trong khi có cập nhật | Chụp thư mục trong khi nhiều đối tượng đang cập nhật |
| Di trú | Di trú toàn bộ tài liệu và rollback | Di trú một phần, nhiều phiên bản cùng tồn tại |
| Khôi phục | Phục hồi bản trước và xác thực toàn bộ dữ liệu | Phục hồi đối tượng riêng và tái tạo chỉ mục |

Mỗi bài kiểm thử nên xác định trạng thái trước thao tác, điểm gây lỗi, trạng thái kỳ vọng sau lỗi và cách xác minh. Dùng thư mục tạm để tránh ảnh hưởng dữ liệu đang sử dụng.

## 14. Ví dụ lựa chọn theo tình huống

### Tình huống A: tệp cấu hình nhỏ

Ứng dụng có một tài liệu cấu hình vài chục KB. Mỗi lần khởi động, ứng dụng đọc toàn bộ cấu hình; người quản trị hiếm khi thay đổi một vài giá trị.

Một tệp chung là lựa chọn hợp lý vì cách đọc và ghi phù hợp với cách sử dụng. Quy trình ghi tạm rồi thay thế giúp tránh để lại tài liệu bị ghi dở. Nếu nhiều tiến trình có thể cập nhật, vẫn cần khóa và xác thực phiên bản.

### Tình huống B: hồ sơ của nhiều người dùng

Ứng dụng có hàng trăm nghìn hồ sơ, phần lớn request đọc hoặc cập nhật một người dùng theo ID. Đọc và ghi lại toàn bộ danh sách cho mỗi request sẽ xử lý nhiều dữ liệu không liên quan.

Một tệp mỗi đối tượng có thể phù hợp hơn. Cần có cách phân vùng thư mục, khóa theo ID, xác thực tệp và công cụ liệt kê hoặc chỉ mục khi cần tìm kiếm. Nếu nghiệp vụ yêu cầu thay đổi nhiều người dùng trong một giao dịch, phải bổ sung giao thức commit và recovery hoặc chuyển sang database.

### Tình huống C: trạng thái của các job độc lập

Mỗi job có ID, trạng thái, thời gian bắt đầu và kết quả. Job thường được cập nhật độc lập; khi khởi động, ứng dụng cần tìm các job chưa hoàn tất.

Một tệp mỗi job giúp cập nhật trạng thái riêng. Một chỉ mục có thể ghi ID và trạng thái để tăng tốc việc tìm job cần chạy lại. Chỉ mục phải có thể tái tạo từ các tệp chính nếu bị mất hoặc lỗi.

### Tình huống D: dữ liệu vừa phải nhưng cập nhật theo nhóm

Ứng dụng có vài nghìn đối tượng, thường cập nhật theo nhóm vài chục đối tượng. Một tệp chung có thể phải ghi lại nhiều dữ liệu khi một nhóm nhỏ thay đổi; file-per-object lại tạo ra nhiều thao tác ghi và khó commit đồng thời.

Có thể cân nhắc shard theo nhóm hoặc generation snapshot. Cần thử nghiệm số lượng shard, phạm vi khóa và cách khôi phục trước khi chốt kiến trúc.

## 15. Checklist thiết kế

Trước khi triển khai, hãy ghi lại câu trả lời cho các câu hỏi sau:

- Đơn vị thường được đọc là một đối tượng, một nhóm hay toàn bộ tập dữ liệu?
- Đơn vị thường được cập nhật là gì?
- Số lượng đối tượng và kích thước dữ liệu dự kiến trong vòng đời hệ thống?
- Một thao tác nghiệp vụ có cập nhật nhiều đối tượng không?
- Nếu ghi thất bại giữa chừng, dữ liệu cũ phải còn nguyên ở phạm vi nào?
- Phạm vi khóa là toàn bộ kho, từng đối tượng hay nhóm đối tượng?
- Cần tìm kiếm theo ID hay theo nhiều thuộc tính?
- Làm sao liệt kê dữ liệu và phát hiện tệp mồ côi hoặc chỉ mục sai?
- Backup cần nhất quán ở cấp nào và đã thử restore chưa?
- Schema được di trú đồng loạt hay theo từng đối tượng?
- Hệ thống tệp triển khai có giới hạn hoặc hành vi nào cần đo?
- Khi quy mô tăng, có thể chuyển sang shard hoặc database bằng lộ trình nào?

## Kết luận

Một tệp chung làm đơn giản việc đọc và công bố toàn bộ trạng thái, nhưng khiến thao tác nhỏ có thể phải xử lý lượng dữ liệu lớn và làm tăng phạm vi tranh chấp khi ghi. Một tệp cho mỗi đối tượng giúp truy cập theo ID và cô lập cập nhật, nhưng làm tăng số lượng entry, chi phí liệt kê và độ phức tạp của giao dịch nhiều đối tượng.

Hãy chọn ranh giới tệp theo đơn vị truy cập, đơn vị cập nhật và phạm vi nhất quán của nghiệp vụ. Sau đó xác minh quyết định bằng đo đạc, kiểm thử lỗi, backup và restore trên môi trường triển khai thực tế.
