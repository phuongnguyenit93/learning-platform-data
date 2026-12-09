# Phân biệt thao tác tệp, tuần tự hóa và cơ chế lưu trữ dữ liệu

Khi một ứng dụng Java cần giữ lại dữ liệu sau khi tiến trình kết thúc, ta thường nghĩ ngay đến việc ghi dữ liệu vào tệp. Tuy nhiên, lời gọi ghi tệp chỉ là một phần của bài toán. Ứng dụng còn phải quyết định biểu diễn đối tượng trong bộ nhớ thành dữ liệu có thể lưu, tổ chức dữ liệu trên đĩa, xử lý cập nhật bị gián đoạn và bảo vệ dữ liệu khi nhiều tiến trình cùng truy cập.

Ba khái niệm cần phân biệt là **thao tác tệp**, **tuần tự hóa** và **cơ chế lưu trữ**. Chúng giải quyết ba câu hỏi khác nhau và phối hợp với nhau trong một hệ thống lưu trữ bền vững.

## 1. Bức tranh tổng thể

Giả sử ứng dụng quản lý thiết lập của người dùng. Trong bộ nhớ, thiết lập có thể được biểu diễn bằng một đối tượng Java:

```java
record UserSettings(String theme, int pageSize) {}

UserSettings settings = new UserSettings("dark", 25);
```

Đối tượng `settings` tồn tại trong bộ nhớ của tiến trình. Khi ứng dụng đóng, vùng nhớ của tiến trình được giải phóng. Muốn sử dụng lại thiết lập ở lần chạy sau, ứng dụng cần thực hiện một chuỗi công việc:

1. **Chọn cách biểu diễn dữ liệu:** chuyển đối tượng thành JSON, CSV, văn bản có cấu trúc hoặc một định dạng nhị phân.
2. **Chọn nơi lưu:** xác định thư mục, tên tệp và cách tổ chức các bản ghi.
3. **Ghi dữ liệu:** dùng API của hệ thống tệp để tạo, mở và ghi tệp.
4. **Bảo vệ quá trình cập nhật:** kiểm soát trường hợp ghi lỗi, ứng dụng dừng đột ngột hoặc có tiến trình khác cùng cập nhật.
5. **Đọc và kiểm tra:** lấy byte từ tệp, giải mã theo đúng định dạng, kiểm tra dữ liệu rồi mới đưa trở lại ứng dụng.

Luồng dữ liệu có thể hình dung như sau:

```mermaid
flowchart LR
    A[Đối tượng Java trong bộ nhớ] --> B[Tuần tự hóa]
    B --> C[Chuỗi byte theo định dạng]
    C --> D[Chính sách lưu trữ]
    D --> E[Path và Files / FileChannel]
    E --> F[Tệp trên hệ thống tệp]
    F --> G[Đọc byte]
    G --> H[Giải tuần tự hóa và kiểm tra]
    H --> I[Đối tượng Java]
```

Sơ đồ cho thấy tuần tự hóa nằm giữa mô hình dữ liệu của ứng dụng và các thao tác I/O. Cơ chế lưu trữ bao quanh quá trình đó bằng các quy tắc về vị trí, cập nhật, tính toàn vẹn, đồng thời và khôi phục.

## 2. Thao tác tệp: làm việc với đường dẫn và byte

**Thao tác tệp** là các hành động trên tài nguyên do hệ thống tệp quản lý: tạo thư mục, tạo hoặc mở tệp, đọc, ghi, đổi tên, di chuyển, kiểm tra thuộc tính và xóa tệp. Trong Java, hai API thường gặp là `Path` và `Files` thuộc `java.nio.file`.

- `Path` mô tả một đường dẫn. Nó giúp ghép, tách, chuẩn hóa và phân giải các thành phần đường dẫn.
- `Files` cung cấp các phương thức thao tác trên đường dẫn, chẳng hạn `createDirectories`, `readAllBytes`, `write`, `copy`, `move`, `deleteIfExists` và `size`.
- `FileChannel` cung cấp cách đọc, ghi theo kênh và yêu cầu đẩy nội dung đã ghi xuống thiết bị lưu trữ thông qua `force`.

Ví dụ, đoạn mã sau tạo thư mục cha rồi ghi một mảng byte vào tệp:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "settings.bin");
Path parent = file.toAbsolutePath().getParent();
Files.createDirectories(parent);

byte[] bytes = { 1, 2, 3, 4 };
Files.write(
    file,
    bytes,
    StandardOpenOption.CREATE,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
```

Đoạn mã trên chỉ yêu cầu hệ thống tệp ghi bốn byte. `Files.write` không biết bốn byte đó đại diện cho một thiết lập người dùng, một ảnh hay một bản ghi giao dịch. Nó cũng không tự tạo ra quy tắc khôi phục nếu tiến trình bị dừng trong lúc cập nhật.

Một số điểm cần hiểu khi làm việc với đường dẫn:

- Đường dẫn tương đối được phân giải dựa trên thư mục làm việc hiện tại của tiến trình. Không nên giả định thư mục đó luôn là thư mục chứa mã nguồn hoặc tệp JAR.
- `Path` là đối tượng mô tả vị trí, không chứng minh rằng tệp đã tồn tại. Muốn kiểm tra, có thể dùng `Files.exists`, `Files.isRegularFile` hoặc `Files.isDirectory`, đồng thời vẫn phải xử lý lỗi khi thao tác thực tế.
- `Files.createDirectories` tạo cả các thư mục cha còn thiếu và không báo lỗi chỉ vì thư mục đích đã tồn tại.
- Các thao tác I/O có thể thất bại do đường dẫn sai, quyền truy cập, tệp bị khóa theo chính sách của hệ điều hành, thiết bị đầy hoặc lỗi phần cứng. Vì vậy cần xử lý `IOException` và các ngoại lệ cụ thể phù hợp với nghiệp vụ.

Thao tác tệp trả lời câu hỏi **đọc hoặc ghi ở đâu và bằng cách nào**. Nó không tự định nghĩa cấu trúc dữ liệu bên trong tệp.

## 3. Tuần tự hóa: chuyển đổi giữa đối tượng và định dạng dữ liệu

**Tuần tự hóa (serialization)** là quá trình chuyển dữ liệu trong bộ nhớ thành một biểu diễn có thể truyền hoặc lưu, thường là chuỗi byte. Quá trình ngược lại là **giải tuần tự hóa (deserialization)**: đọc biểu diễn đã lưu và dựng lại dữ liệu trong bộ nhớ.

Ứng dụng phải thống nhất định dạng để lần ghi và lần đọc hiểu cùng một cấu trúc. Một số lựa chọn phổ biến:

| Định dạng | Đặc điểm | Trường hợp thường gặp |
|---|---|---|
| Văn bản thuần | Dễ đọc bằng mắt, nhưng ứng dụng phải tự quy định cấu trúc và cách phân tách | Tệp cấu hình đơn giản, dữ liệu nhỏ |
| CSV | Phù hợp dữ liệu dạng bảng; cần quy định dấu phân tách, dấu ngoặc kép, xuống dòng và mã hóa | Xuất, nhập bảng dữ liệu |
| JSON | Có cấu trúc đối tượng và mảng, dễ tích hợp với nhiều ngôn ngữ | Cấu hình, trao đổi dữ liệu, bản ghi có cấu trúc |
| XML | Có cấu trúc phân cấp và hệ sinh thái schema | Hệ thống tích hợp hoặc định dạng cần schema XML |
| Nhị phân tự định nghĩa | Gọn và kiểm soát chính xác byte, nhưng khó đọc trực tiếp và phải quản lý phiên bản | Giao thức hoặc định dạng lưu trữ chuyên biệt |
| Java Object Serialization | Ghi đồ thị đối tượng Java theo cơ chế riêng của nền tảng | Một số ứng dụng Java có phạm vi tương thích được kiểm soát |

Không có định dạng phù hợp cho mọi tình huống. Khi chọn định dạng, hãy xem xét khả năng đọc bằng công cụ khác, tương thích giữa các phiên bản ứng dụng, kích thước dữ liệu, hiệu năng, khả năng kiểm tra và mức độ an toàn khi giải mã dữ liệu không đáng tin cậy.

### Ví dụ tuần tự hóa nhị phân tường minh

Để thấy rõ vai trò của tuần tự hóa, ta có thể tự định nghĩa một bản ghi nhị phân nhỏ bằng các lớp I/O chuẩn của Java. Ví dụ dưới đây ghi số phiên bản trước các trường dữ liệu:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;

record UserSettings(String theme, int pageSize) {}

static byte[] encode(UserSettings value) throws IOException {
    var buffer = new ByteArrayOutputStream();
    try (var out = new DataOutputStream(buffer)) {
        out.writeInt(1);                 // phiên bản định dạng
        out.writeUTF(value.theme());
        out.writeInt(value.pageSize());
    }
    return buffer.toByteArray();
}

static UserSettings decode(byte[] bytes) throws IOException {
    try (var in = new DataInputStream(new ByteArrayInputStream(bytes))) {
        int version = in.readInt();
        if (version != 1) {
            throw new IOException("Unsupported settings version: " + version);
        }

        String theme = in.readUTF();
        int pageSize = in.readInt();
        if (pageSize < 1 || pageSize > 200) {
            throw new IOException("Invalid page size: " + pageSize);
        }
        if (in.available() != 0) {
            throw new IOException("Unexpected trailing data");
        }

        return new UserSettings(theme, pageSize);
    }
}
```

`encode` chỉ chuyển đối tượng thành byte; nó không tạo tệp. `decode` chỉ diễn giải byte theo định dạng đã quy định; nó không biết byte đến từ tệp nào. Hai hàm có thể được kiểm thử độc lập mà không cần truy cập đĩa.

Ví dụ dùng `DataOutputStream.writeUTF` để minh họa. Phương thức này dùng cách mã hóa UTF đặc thù của Java và có giới hạn độ dài cho một chuỗi được ghi. Với dữ liệu văn bản dài hoặc cần tương thích rộng, hãy chọn định dạng và thư viện có quy tắc mã hóa rõ ràng, chẳng hạn JSON với UTF-8.

Một định dạng lưu trữ cần mô tả đủ thông tin để lần đọc diễn giải chính xác: phiên bản, thứ tự trường, kiểu dữ liệu, cách mã hóa chuỗi, quy tắc giá trị thiếu và cách xử lý trường mới. Nếu định dạng thay đổi mà mã đọc không biết phiên bản, ứng dụng có thể đọc sai dữ liệu hoặc từ chối tệp. Số phiên bản giúp chương trình chọn bộ giải mã hoặc quy trình nâng cấp phù hợp.

Không nên mặc định Java Object Serialization là lựa chọn tốt nhất cho mọi tệp. Định dạng này gắn dữ liệu với hệ sinh thái lớp Java và có các rủi ro khi giải tuần tự hóa dữ liệu không đáng tin cậy. Với dữ liệu cần tồn tại lâu, được trao đổi giữa nhiều phiên bản hoặc nhiều ngôn ngữ, định dạng có schema rõ ràng thường dễ quản lý hơn.

## 4. Cơ chế lưu trữ: quy tắc để dữ liệu tồn tại và có thể khôi phục

**Cơ chế lưu trữ** là cách ứng dụng tổ chức dữ liệu và điều phối việc đọc, ghi trong suốt vòng đời của dữ liệu. Nó bao gồm định dạng, cấu trúc thư mục, quy tắc đặt tên, cách cập nhật, kiểm soát truy cập đồng thời, phát hiện hỏng dữ liệu, khôi phục và sao lưu.

Ví dụ, một ứng dụng có thể chọn lưu mỗi hồ sơ thành một tệp riêng:

```text
data/
  users/
    user-1001.bin
    user-1002.bin
  index/
    users.idx
  backup/
    snapshot-2026-12-01/
```

Đây là một quyết định về tổ chức lưu trữ. Ứng dụng còn phải quy định:

- Tệp nào là dữ liệu chính, tệp nào là chỉ mục hoặc bản sao lưu.
- Khi cập nhật một hồ sơ, ứng dụng ghi đè tệp hiện tại hay tạo bản mới rồi thay thế.
- Làm thế nào để hai tiến trình không ghi đè dữ liệu của nhau.
- Làm thế nào nhận biết một bản ghi bị thiếu, bị cắt cụt hoặc sai định dạng.
- Nếu ứng dụng dừng giữa lúc cập nhật, lần khởi động sau sẽ chọn bản hợp lệ nào.
- Sao lưu vào thời điểm nào, giữ bao nhiêu phiên bản và kiểm tra khả năng khôi phục ra sao.

### Vì sao ghi byte thành công chưa đủ?

Một lời gọi ghi có thể hoàn tất ở mức API nhưng vẫn chưa đáp ứng mọi yêu cầu về độ bền mà ứng dụng mong muốn. Dữ liệu có thể đi qua bộ đệm của thư viện, hệ điều hành và thiết bị lưu trữ. Khi thiết kế hệ thống, cần phân biệt:

- **Tính toàn vẹn (integrity):** dữ liệu đọc lại có đúng cấu trúc và nội dung mong đợi không? Có thể dùng kiểm tra định dạng, độ dài, checksum hoặc chữ ký tùy nhu cầu.
- **Tính nguyên tử (atomicity):** người đọc nhìn thấy phiên bản cũ hay phiên bản mới hoàn chỉnh, tránh nhìn thấy tệp đang được ghi dở. Một cách thường dùng là ghi vào tệp tạm cùng thư mục, hoàn tất nội dung rồi đổi tên hoặc di chuyển tệp.
- **Độ bền (durability):** sau khi ứng dụng xác nhận cập nhật, dữ liệu có còn sau sự cố tiến trình hoặc mất điện hay không? `FileChannel.force(true)` yêu cầu hệ điều hành đẩy cập nhật của tệp xuống thiết bị lưu trữ, nhưng mức bảo đảm cuối cùng còn phụ thuộc hệ điều hành, hệ thống tệp và phần cứng.
- **Đồng thời (concurrency):** nhiều luồng hoặc tiến trình có thể cùng đọc và cập nhật mà không làm mất thay đổi không? Có thể cần khóa, quy tắc một bên ghi, hoặc giao thức phối hợp liên tiến trình.
- **Khả năng khôi phục (recoverability):** sau sự cố, ứng dụng có thể xác định trạng thái hợp lệ gần nhất và tiếp tục hoạt động không? Tệp tạm, nhật ký, phiên bản dữ liệu và bản sao lưu có thể tham gia vào quy trình này.

Ghi vào tệp tạm rồi di chuyển bằng `Files.move` với `StandardCopyOption.ATOMIC_MOVE` có thể giúp người đọc không quan sát trạng thái ghi dở nếu hệ thống tệp hỗ trợ thao tác nguyên tử. Hỗ trợ này không được bảo đảm trên mọi hệ thống tệp; ứng dụng phải xử lý `AtomicMoveNotSupportedException` và định nghĩa rõ hành vi dự phòng. Khi đích đã tồn tại, hành vi thay thế trong trường hợp `ATOMIC_MOVE` cũng có thể phụ thuộc nhà cung cấp hệ thống tệp. Vì vậy, cần kiểm thử trên môi trường triển khai thực tế.

Tương tự, `force(true)` không thay thế khóa và không tự tạo giao dịch cho nhiều tệp. Nếu một cập nhật cần sửa cả tệp dữ liệu lẫn chỉ mục, ứng dụng phải có giao thức để phát hiện và khôi phục trạng thái cập nhật dở. Việc đồng bộ nội dung tệp và việc làm bền vững thay đổi tên tệp trong thư mục cũng là các vấn đề riêng; khả năng đồng bộ thư mục phụ thuộc nền tảng và API được sử dụng.

## 5. Ba lớp phối hợp như thế nào trong Java?

Với ví dụ `UserSettings`, trách nhiệm có thể chia như sau:

| Lớp | Trách nhiệm | Thành phần hoặc ví dụ Java |
|---|---|---|
| Mô hình dữ liệu | Mô tả dữ liệu ứng dụng cần giữ | `UserSettings` |
| Tuần tự hóa | Chuyển đối tượng thành byte và dựng lại đối tượng | `encode`, `decode`, JSON mapper, `DataOutputStream` |
| Thao tác tệp | Xác định đường dẫn, tạo thư mục, đọc hoặc ghi byte | `Path`, `Files`, `FileChannel` |
| Cơ chế lưu trữ | Quy định cách cập nhật an toàn, kiểm tra, phối hợp và khôi phục | Tệp tạm, di chuyển nguyên tử, khóa, checksum, nhật ký, backup |

Ví dụ đơn giản dưới đây ghép hai lớp tuần tự hóa và thao tác tệp:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveDirect(Path file, UserSettings settings) throws IOException {
    Files.createDirectories(file.toAbsolutePath().getParent());
    byte[] bytes = encode(settings); // tuần tự hóa
    Files.write(                       // thao tác tệp
        file,
        bytes,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
}

static UserSettings loadDirect(Path file) throws IOException {
    byte[] bytes = Files.readAllBytes(file); // thao tác tệp
    return decode(bytes);                    // giải tuần tự hóa
}
```

Đây là ví dụ tối giản để minh họa ranh giới trách nhiệm. `saveDirect` ghi đè tệp đích. Nếu tiến trình dừng trong lúc ghi, tệp có thể chỉ chứa một phần dữ liệu mới. Vì thế, không nên dùng cách ghi trực tiếp này cho dữ liệu quan trọng nếu yêu cầu hệ thống đòi hỏi khả năng khôi phục sau sự cố.

Một quy trình lưu trữ bền vững thường mở rộng thao tác lưu theo các bước sau:

1. Tuần tự hóa đối tượng và kiểm tra dữ liệu đầu vào.
2. Tạo tệp tạm trong cùng hệ thống tệp với tệp đích để tăng khả năng di chuyển nguyên tử.
3. Ghi đầy đủ byte vào tệp tạm; dùng vòng lặp khi ghi qua `FileChannel` vì một lần gọi `write` không nhất thiết ghi hết bộ đệm.
4. Gọi `FileChannel.force(true)` khi yêu cầu độ bền cần đồng bộ nội dung và metadata của tệp.
5. Thay thế hoặc chuyển tệp tạm sang vị trí đích bằng thao tác nguyên tử nếu nền tảng hỗ trợ; xử lý rõ trường hợp không hỗ trợ.
6. Áp dụng khóa hoặc giao thức phối hợp nếu có nhiều bên cùng cập nhật.
7. Khi đọc, kiểm tra phiên bản, cấu trúc, độ dài và checksum nếu định dạng có sử dụng checksum.
8. Dọn dẹp tệp tạm không còn cần thiết và duy trì quy trình sao lưu, phục hồi đã được kiểm thử.

Các bước này là một giao thức lưu trữ ở cấp ứng dụng. Không có một phương thức `Files` đơn lẻ nào tự động cung cấp toàn bộ giao thức đó.

## 6. Chọn giải pháp lưu trữ theo nhu cầu

Lưu dữ liệu trong tệp phù hợp khi dữ liệu có phạm vi và cách truy cập tương đối đơn giản, chẳng hạn cấu hình, tệp xuất, bản snapshot, cache hoặc dữ liệu cục bộ của một ứng dụng. Khi yêu cầu tăng lên, cần đánh giá liệu cơ chế tệp tự xây dựng còn phù hợp hay không.

| Nhu cầu | Cách tiếp cận có thể phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Một tệp cấu hình nhỏ | JSON hoặc định dạng văn bản có schema | Mã hóa ký tự, giá trị mặc định, phiên bản cấu hình |
| Nhiều bản ghi độc lập, ít cập nhật đồng thời | Mỗi bản ghi một tệp hoặc một tệp dữ liệu có cấu trúc | Quy tắc đặt tên, chỉ mục và dọn dữ liệu cũ |
| Ghi nối tiếp các sự kiện | Tệp nhật ký hoặc log có bản ghi được phân định rõ | Phát hiện bản ghi cuối bị ghi dở, xoay vòng và dung lượng |
| Nhiều tiến trình cùng cập nhật | Giao thức khóa và cập nhật được thiết kế rõ ràng, hoặc dùng cơ sở dữ liệu | Khóa liên tiến trình, xung đột và phục hồi |
| Truy vấn phức tạp, ràng buộc và giao dịch nhiều bản ghi | Cơ sở dữ liệu | Giao dịch, chỉ mục, truy vấn, sao lưu và vận hành |

Không nên chọn lưu trữ tệp chỉ vì API `Files` dễ sử dụng. Nếu ứng dụng cần truy vấn linh hoạt, cập nhật đồng thời thường xuyên, ràng buộc dữ liệu hoặc giao dịch nhiều bản ghi, một hệ quản trị cơ sở dữ liệu thường cung cấp các cơ chế đã được xây dựng và kiểm chứng cho những yêu cầu đó.

## 7. Các nhầm lẫn thường gặp

**“Gọi `Files.write` là đã tuần tự hóa đối tượng.”** Không đúng. `Files.write` nhận byte hoặc văn bản. Ứng dụng phải chuyển đối tượng thành biểu diễn phù hợp trước khi ghi.

**“Đã tuần tự hóa thì dữ liệu chắc chắn bền vững.”** Không đúng. Tuần tự hóa chỉ tạo biểu diễn dữ liệu. Nó không đảm bảo thao tác ghi hoàn tất, cập nhật nguyên tử, chống ghi đè đồng thời hoặc khôi phục sau sự cố.

**“Tệp tồn tại nghĩa là nội dung hợp lệ.”** Không đúng. Tệp có thể rỗng, bị cắt cụt, sai phiên bản hoặc bị thay đổi ngoài dự kiến. Cần xác thực nội dung khi đọc.

**“Đổi tên tệp luôn nguyên tử trên mọi thiết bị.”** Không đúng. Khả năng này phụ thuộc hệ thống tệp và nhà cung cấp. Hãy yêu cầu `ATOMIC_MOVE`, xử lý trường hợp không hỗ trợ và kiểm thử trên môi trường đích.

**“Sao chép tệp là đã có backup đáng tin cậy.”** Chưa đủ. Bản sao lưu cần có quy tắc nhất quán, lưu giữ, tách biệt với dữ liệu chính và quy trình khôi phục được kiểm thử. Một bản sao chép từ dữ liệu đang thay đổi có thể không đại diện cho một trạng thái nhất quán.

## 8. Cách kiểm tra một thiết kế lưu trữ

Khi xem xét một tính năng lưu dữ liệu bằng tệp, hãy trả lời lần lượt các câu hỏi:

1. **Dữ liệu là gì?** Xác định mô hình, trường bắt buộc, miền giá trị và các bất biến.
2. **Biểu diễn ra sao?** Chọn định dạng, mã hóa, phiên bản và quy tắc tương thích.
3. **Nằm ở đâu?** Quy định thư mục, tên tệp, quyền truy cập và cách xử lý đường dẫn.
4. **Cập nhật thế nào?** Xác định ghi trực tiếp hay qua tệp tạm, điều kiện di chuyển nguyên tử và cách xử lý lỗi.
5. **Ai có thể cập nhật?** Làm rõ phạm vi khóa, thời gian giữ khóa và cách xử lý xung đột giữa tiến trình.
6. **Làm sao phát hiện hỏng?** Kiểm tra định dạng, độ dài, phiên bản và checksum khi cần.
7. **Khôi phục thế nào?** Xác định cách xử lý tệp tạm, bản ghi dở, bản sao lưu và dữ liệu không hợp lệ.
8. **Đã kiểm thử tình huống lỗi chưa?** Thử dữ liệu sai định dạng, thiếu quyền, hết dung lượng, lỗi giữa chừng, cập nhật đồng thời và khôi phục từ backup.

Các kiểm thử quan trọng không chỉ xác nhận rằng một lần ghi rồi đọc lại cho cùng kết quả. Chúng còn phải kiểm tra hành vi khi quá trình lưu bị ngắt ở từng giai đoạn, khi dữ liệu cũ được mở bằng phiên bản ứng dụng mới và khi nhiều bên cùng truy cập. Đây là cách xác nhận cơ chế lưu trữ đáp ứng yêu cầu thực tế.

## Kết luận

Thao tác tệp quản lý việc truy cập đường dẫn và byte; tuần tự hóa định nghĩa cách biểu diễn dữ liệu trong byte; cơ chế lưu trữ quy định cách tổ chức và bảo vệ dữ liệu trong suốt quá trình cập nhật, đọc, khôi phục và sao lưu. Phân tách rõ ba trách nhiệm giúp mã Java dễ kiểm thử, dễ thay đổi định dạng và có cơ sở để bổ sung các bảo đảm về tính nguyên tử, độ bền, toàn vẹn và đồng thời khi ứng dụng cần lưu dữ liệu quan trọng.
