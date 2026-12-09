# Phân biệt dữ liệu trong bộ nhớ và dữ liệu đã lưu bền vững

Một ứng dụng Java thường giữ dữ liệu trong các đối tượng đang chạy, đồng thời ghi một phần dữ liệu ra tệp để có thể sử dụng lại ở lần chạy sau. Hai nơi lưu trữ này phục vụ những mục đích khác nhau. Nếu xem một biến trong JVM như dữ liệu đã được lưu an toàn, ứng dụng có thể mất trạng thái khi tiến trình kết thúc. Ngược lại, nếu đọc tệp và coi mọi lần ghi thành công là đã an toàn trước cả sự cố mất điện, ứng dụng có thể đánh giá quá cao mức độ bảo vệ mà hệ thống tệp cung cấp.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, ta xây dựng cơ chế lưu trữ bền vững bằng tệp trong Java thông qua `Path`, `Files`, định dạng bản ghi và cách tổ chức thư mục. Để hiểu các kỹ thuật như ghi nguyên tử, `fsync`, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, sao lưu và kiểm thử, trước hết cần phân biệt rõ dữ liệu đang tồn tại trong bộ nhớ với dữ liệu đã được ghi ra nơi lưu trữ bền vững.

## 1. Dữ liệu trong bộ nhớ là gì?

Dữ liệu trong bộ nhớ là trạng thái mà chương trình đang giữ trong RAM khi tiến trình hoạt động. Trong Java, ví dụ quen thuộc là biến cục bộ, trường của đối tượng, `List`, `Map`, bộ đệm hoặc các đối tượng được tạo trên heap.

```java
Map<String, Integer> pageViews = new HashMap<>();
pageViews.put("home", 12);
pageViews.put("products", 7);

int homeViews = pageViews.get("home");
System.out.println(homeViews); // 12
```

Các giá trị trên có thể được truy cập và cập nhật trực tiếp trong lúc chương trình chạy. Tuy nhiên, `pageViews` chỉ là một đối tượng trong không gian bộ nhớ của tiến trình. Khi tiến trình kết thúc, JVM bị dừng hoặc máy tính mất nguồn, trạng thái này không tự động được giữ lại để lần chạy sau khôi phục.

Một số đặc điểm chính của dữ liệu trong bộ nhớ:

- **Vòng đời gắn với tiến trình:** dữ liệu thường mất khi tiến trình kết thúc. Một ứng dụng có thể chủ động sao chép dữ liệu ra nơi khác trước khi thoát, nhưng bản thân đối tượng Java không tự tồn tại qua lần chạy tiếp theo.
- **Truy cập nhanh:** đọc và cập nhật đối tượng trong RAM thường nhanh hơn thao tác lưu trữ, nên bộ nhớ phù hợp cho tính toán, trạng thái tạm thời và bộ đệm.
- **Dễ biểu diễn bằng cấu trúc chương trình:** dữ liệu có thể là đối tượng, đồ thị đối tượng, collection hoặc kiểu dữ liệu phức hợp mà không cần chuyển thành định dạng tệp ngay lập tức.
- **Phạm vi chia sẻ có giới hạn:** các đối tượng trong heap thuộc một tiến trình JVM. Một tiến trình khác không thể tự truy cập cùng đối tượng đó như thể hai tiến trình đang dùng chung một `Map`.
- **Không phải bản ghi khôi phục:** sau khi khởi động lại, ứng dụng không thể dựa vào đối tượng cũ để biết trạng thái trước đó.

Vì vậy, bộ nhớ thường thích hợp cho trạng thái làm việc hiện tại. Nếu dữ liệu cần được giữ qua lần chạy, ứng dụng phải chuyển nó sang một dạng lưu trữ khác.

## 2. Dữ liệu đã lưu bền vững là gì?

Dữ liệu đã lưu bền vững là dữ liệu được ghi ra một phương tiện lưu trữ có thể được đọc lại sau khi tiến trình hiện tại kết thúc, chẳng hạn tệp trên SSD hoặc ổ đĩa. Trong phạm vi module này, tệp là nơi ứng dụng ghi các bản ghi có cấu trúc và nạp chúng lại khi cần.

Ví dụ, thay vì chỉ giữ cấu hình trong một đối tượng:

```java
record UserSettings(String theme, int pageSize) {}

UserSettings settings = new UserSettings("dark", 30);
```

ứng dụng có thể chuyển các trường của đối tượng thành dữ liệu văn bản và ghi vào tệp `settings.properties`:

```properties
theme=dark
pageSize=30
```

Khi chương trình chạy lần sau, ứng dụng đọc tệp, phân tích các trường rồi tạo một đối tượng `UserSettings` mới. Đối tượng được tạo lại không phải đối tượng cũ được giữ nguyên trong RAM; nó là trạng thái được khôi phục từ bản ghi đã lưu.

Một dữ liệu chỉ thực sự có ích cho lần chạy sau khi ứng dụng có thể xác định được:

1. **Vị trí lưu:** tệp nào, trong thư mục nào, thuộc môi trường dữ liệu nào.
2. **Định dạng:** các trường được biểu diễn ra sao, cách phân tách bản ghi, mã hóa ký tự và cách xử lý phiên bản định dạng.
3. **Quy tắc đọc:** ứng dụng kiểm tra dữ liệu, phân tích dữ liệu và xử lý trường hợp thiếu hoặc không hợp lệ như thế nào.
4. **Quy tắc ghi:** ứng dụng ghi đè, bổ sung hay thay thế bản ghi; cách xử lý khi ghi thất bại.

Một đối tượng Java không tự trở thành dữ liệu bền vững chỉ vì nó có thể được chuyển thành chuỗi. Ứng dụng cần một định dạng lưu trữ có quy tắc rõ ràng và có thể đọc lại một cách nhất quán.

## 3. So sánh hai loại trạng thái

| Khía cạnh | Dữ liệu trong bộ nhớ | Dữ liệu đã lưu trong tệp |
|---|---|---|
| Nơi tồn tại | RAM của tiến trình, thường là các đối tượng trong JVM | Hệ thống tệp trên thiết bị lưu trữ |
| Vòng đời | Thường kết thúc cùng tiến trình | Có thể được đọc lại sau khi tiến trình kết thúc hoặc khởi động lại |
| Cách truy cập | Truy cập trường, biến và collection | Xác định `Path`, mở tệp, đọc và phân tích nội dung |
| Tốc độ | Thường nhanh cho thao tác nhỏ và lặp lại | Thường chậm hơn; có chi phí I/O và xử lý định dạng |
| Hình dạng dữ liệu | Đối tượng và cấu trúc dữ liệu của chương trình | Byte hoặc ký tự theo định dạng đã chọn |
| Chia sẻ giữa tiến trình | Không tự chia sẻ heap với JVM khác | Nhiều tiến trình có thể cùng truy cập một tệp, cần quy tắc phối hợp |
| Rủi ro chính | Mất trạng thái khi tiến trình dừng | Ghi dở, hỏng định dạng, xung đột ghi, lỗi thiết bị hoặc lỗi hệ thống tệp |
| Cách khôi phục | Khởi tạo lại hoặc nạp từ nguồn khác | Đọc bản ghi, xác minh và phục hồi theo quy tắc của ứng dụng |

Hai loại dữ liệu không loại trừ nhau. Một ứng dụng thường đọc dữ liệu từ tệp khi khởi động, giữ bản sao trong bộ nhớ để xử lý nhanh, rồi ghi những thay đổi cần lưu trở lại tệp.

```mermaid
flowchart TD
    A[Ứng dụng khởi động] --> B[Đọc tệp dữ liệu]
    B --> C[Phân tích và kiểm tra bản ghi]
    C --> D[Tạo trạng thái trong bộ nhớ]
    D --> E[Ứng dụng xử lý và cập nhật trạng thái]
    E --> F[Chuyển trạng thái cần lưu thành bản ghi]
    F --> G[Ghi bản ghi ra tệp]
    G --> H[Ứng dụng kết thúc hoặc tiếp tục chạy]
    H -->|Lần chạy tiếp theo| A
```

Sơ đồ thể hiện một chu kỳ phổ biến. Ở mỗi bước, ứng dụng cần biết bản nào là nguồn dữ liệu đáng tin cậy và phải làm gì nếu việc đọc hoặc ghi gặp lỗi.

## 4. Ghi tệp bằng `Path` và `Files` trong Java

`Path` biểu diễn đường dẫn đến một vị trí trong hệ thống tệp. `Files` cung cấp các thao tác đọc, ghi, tạo thư mục, kiểm tra và di chuyển tệp. Đây là API nền tảng để làm việc với tệp trong Java hiện đại.

Ví dụ sau lưu cấu hình bằng `Properties`. Định dạng này phù hợp với các cặp khóa và giá trị đơn giản; với dữ liệu phức tạp hơn, ứng dụng có thể chọn JSON, CSV hoặc một định dạng bản ghi riêng có quy tắc rõ ràng.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Properties;

record UserSettings(String theme, int pageSize) {}

final class SettingsStore {
    private final Path file;

    SettingsStore(Path file) {
        this.file = file;
    }

    void save(UserSettings settings) throws IOException {
        Path parent = file.toAbsolutePath().getParent();
        Files.createDirectories(parent);

        Properties properties = new Properties();
        properties.setProperty("theme", settings.theme());
        properties.setProperty("pageSize", Integer.toString(settings.pageSize()));

        try (OutputStream output = Files.newOutputStream(
                file,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE)) {
            properties.store(output, "User settings");
        }
    }

    UserSettings load() throws IOException {
        if (Files.notExists(file)) {
            return new UserSettings("light", 20);
        }

        Properties properties = new Properties();
        try (InputStream input = Files.newInputStream(file)) {
            properties.load(input);
        }

        String theme = properties.getProperty("theme", "light");
        int pageSize = Integer.parseInt(properties.getProperty("pageSize", "20"));
        return new UserSettings(theme, pageSize);
    }
}
```

Khi gọi `save`, ứng dụng chuyển các trường trong đối tượng thành các thuộc tính rồi ghi chúng vào tệp. Khi gọi `load`, ứng dụng đọc thuộc tính và tạo một đối tượng mới. Nếu tệp chưa tồn tại, ví dụ trả về cấu hình mặc định. Trong ứng dụng thực tế, cần phân biệt rõ trường hợp tệp chưa từng được tạo với trường hợp tệp tồn tại nhưng bị hỏng hoặc có giá trị sai; không nên âm thầm thay dữ liệu hỏng bằng mặc định nếu điều đó có thể làm mất dữ liệu của người dùng.

`try-with-resources` bảo đảm luồng được đóng khi khối lệnh kết thúc, kể cả khi có ngoại lệ. Việc đóng luồng hoàn tất vòng đời của tài nguyên Java và chuyển dữ liệu qua các lớp I/O của hệ điều hành. Tuy nhiên, đóng luồng thành công **không tự nó chứng minh** dữ liệu đã được đẩy an toàn xuống thiết bị lưu trữ trước mọi tình huống mất điện.

## 5. Phân biệt ghi thành công với độ bền sau sự cố

Khi ứng dụng gọi API ghi tệp, dữ liệu có thể đi qua nhiều lớp:

1. Đối tượng Java được chuyển thành byte hoặc ký tự theo định dạng đã chọn.
2. Luồng hoặc kênh ghi chuyển dữ liệu cho hệ điều hành.
3. Hệ điều hành có thể giữ dữ liệu trong bộ đệm hoặc page cache trước khi ghi xuống thiết bị.
4. Thiết bị lưu trữ và bộ điều khiển của nó thực hiện việc ghi theo cơ chế riêng.

Điều này tạo ra một khác biệt quan trọng:

- **Ghi thành công ở mức API:** thao tác ghi đã hoàn tất theo hợp đồng của API; ứng dụng không nhận được lỗi ghi tại thời điểm đó.
- **Độ bền trước khi tiến trình dừng:** dữ liệu đã được chuyển ra khỏi trạng thái chỉ nằm trong bộ nhớ của tiến trình, nên một lần khởi động JVM mới có thể đọc lại tệp.
- **Độ bền trước sự cố hệ thống hoặc mất điện:** dữ liệu và các thay đổi cần thiết của hệ thống tệp đã được yêu cầu đồng bộ xuống thiết bị theo mức bảo đảm mà nền tảng lưu trữ cung cấp.

Các mức này không tương đương. Một lần đọc lại tệp ngay trong cùng tiến trình chỉ xác nhận rằng nội dung có thể được nhìn thấy qua hệ thống tệp tại thời điểm đọc. Nó không mô phỏng việc JVM bị dừng, hệ điều hành khởi động lại hoặc nguồn điện bị ngắt.

Java cung cấp `FileChannel.force(...)` để yêu cầu hệ điều hành ghi các cập nhật của tệp xuống thiết bị lưu trữ. Ví dụ:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void requestFileSync(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(file, StandardOpenOption.WRITE)) {
        channel.force(true);
    }
}
```

`force(true)` yêu cầu đồng bộ nội dung tệp cùng metadata của tệp. `force(false)` yêu cầu đồng bộ nội dung nhưng không nhất thiết đồng bộ metadata. Mức bảo đảm thực tế còn phụ thuộc hệ điều hành, hệ thống tệp, loại thiết bị và việc thiết bị có thực hiện đúng yêu cầu flush hay không. Vì thế, `force` là một phần của thiết kế độ bền, không phải lời hứa tuyệt đối rằng mọi phần cứng đều không thể mất dữ liệu.

Một quy trình cập nhật tệp quan trọng thường cần quan tâm cả nội dung lẫn tên tệp trong thư mục. Việc ghi vào tệp tạm, đồng bộ tệp đó, rồi đổi tên bằng thao tác di chuyển nguyên tử có thể giúp người đọc thấy phiên bản cũ hoặc phiên bản mới thay vì một tệp đích bị ghi dở. Tệp tạm thường được tạo trong cùng thư mục với tệp đích để tránh di chuyển qua hai hệ thống tệp khác nhau. Sau khi đổi tên, một số hệ điều hành và hệ thống tệp còn yêu cầu đồng bộ metadata của thư mục để tăng độ bền của thay đổi tên. Java không cung cấp cách đồng bộ thư mục có tính khả chuyển trên mọi nền tảng, nên phần này cần được thiết kế và kiểm thử theo môi trường triển khai.

Do đó, khi thiết kế lưu trữ tệp, hãy xác định rõ yêu cầu: chỉ cần giữ dữ liệu qua lần khởi động lại bình thường, hay phải bảo vệ cả trước sự cố tiến trình, hệ điều hành và mất điện. Mức yêu cầu càng cao thì quy trình ghi, đồng bộ, thay thế tệp và kiểm thử càng cần chặt chẽ.

## 6. Khi bộ nhớ và tệp không còn đồng nhất

Một lỗi thiết kế phổ biến xuất hiện khi ứng dụng cập nhật trạng thái trong RAM nhưng việc ghi tệp thất bại.

Giả sử ứng dụng tăng số lượt truy cập trong `Map`, sau đó ghi số mới vào tệp:

```java
pageViews.merge("home", 1, Integer::sum);
Files.writeString(counterFile, Integer.toString(pageViews.get("home")));
```

Nếu `Files.writeString` ném `IOException`, giá trị trong `pageViews` đã tăng nhưng tệp có thể vẫn giữ giá trị cũ. Lúc này hai bản trạng thái không còn đồng nhất. Nếu ứng dụng tiếp tục chạy mà không ghi nhận tình trạng này, người dùng có thể nhìn thấy giá trị mới trong phiên hiện tại nhưng mất thay đổi sau khi khởi động lại.

Ứng dụng cần một chính sách nhất quán, chẳng hạn:

- Đánh dấu dữ liệu trong bộ nhớ là **chưa lưu** và thử ghi lại sau.
- Chỉ công bố thay đổi sau khi thao tác lưu đạt mức hoàn tất mà ứng dụng yêu cầu.
- Giữ bản cũ để có thể khôi phục nếu ghi phiên bản mới thất bại.
- Trả lỗi rõ ràng cho tầng gọi để tầng đó quyết định có tiếp tục thao tác hay không.

Không có một chính sách phù hợp cho mọi ứng dụng. Điều quan trọng là xác định bản nào là nguồn sự thật, khi nào một thay đổi được xem là đã lưu, và ứng dụng phản ứng ra sao khi hai bản khác nhau.

Một cách mô hình hóa hữu ích là phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Đã nạp | Dữ liệu trong bộ nhớ được đọc từ bản ghi trên đĩa |
| Đã thay đổi | Dữ liệu trong bộ nhớ đã khác bản ghi gần nhất |
| Đã lưu | Bản ghi đã được cập nhật thành công theo tiêu chí lưu của ứng dụng |

Nếu ứng dụng có nhiều thay đổi liên tiếp, có thể gộp chúng thành một lần ghi để giảm I/O. Đổi lại, khoảng thời gian từ lúc thay đổi trong RAM đến lúc ghi xong là khoảng thời gian dữ liệu có nguy cơ mất nếu tiến trình gặp sự cố. Đây là một quyết định về hiệu năng và độ bền, cần được thể hiện rõ trong yêu cầu sản phẩm.

## 7. Nhiều tiến trình cùng truy cập một tệp

Một đối tượng `synchronized` hoặc `ReentrantLock` trong Java chỉ điều phối các luồng trong phạm vi JVM tương ứng. Nếu hai tiến trình Java độc lập cùng mở một tệp, khóa trong heap của tiến trình thứ nhất không tự ngăn tiến trình thứ hai ghi vào tệp.

Ví dụ, hai tiến trình cùng đọc bộ đếm có giá trị `10`, mỗi tiến trình tăng lên `11` rồi ghi lại. Kết quả cuối cùng có thể là `11`, dù tổng số thao tác tăng là hai. Đây là lỗi mất cập nhật do hai tiến trình thực hiện chu kỳ đọc-sửa-ghi mà không phối hợp.

Với dữ liệu dùng chung giữa các tiến trình, ứng dụng cần một cơ chế khóa ở cấp tệp, ví dụ `FileLock` qua `FileChannel`, cùng một quy ước mà mọi tiến trình tham gia đều tuân theo. Khóa tệp có đặc tính phụ thuộc nền tảng và thường mang tính tư vấn; nó không tự biến nhiều thao tác đọc-sửa-ghi thành một giao dịch cơ sở dữ liệu. Thiết kế vẫn phải xác định phạm vi khóa, thời gian giữ khóa, cách xử lý tiến trình chết và cách tránh ghi đè dữ liệu mới hơn.

## 8. Định dạng bản ghi quyết định khả năng khôi phục

RAM lưu các đối tượng theo cách thuận tiện cho chương trình. Tệp cần một biểu diễn ổn định hơn để ứng dụng có thể đọc lại trong tương lai. Khi thiết kế định dạng bản ghi, hãy cân nhắc:

- **Ranh giới bản ghi:** làm sao biết một bản ghi kết thúc ở đâu; không nên dựa vào cách tách chuỗi mơ hồ.
- **Mã hóa:** quy định rõ UTF-8 hoặc một mã hóa cụ thể khác để tránh khác biệt giữa môi trường.
- **Kiểu và phạm vi giá trị:** kiểm tra số nguyên, ngày giờ, trường bắt buộc và giá trị cho phép trước khi sử dụng.
- **Phiên bản:** lưu số phiên bản định dạng để ứng dụng nhận biết tệp được tạo bởi phiên bản chương trình nào.
- **Tính toàn vẹn:** có thể thêm độ dài bản ghi, checksum hoặc chữ ký phù hợp để phát hiện dữ liệu bị cắt cụt hay thay đổi ngoài dự kiến.
- **Khả năng tương thích:** quy định cách xử lý trường mới, trường cũ và dữ liệu không nhận diện được khi chương trình được nâng cấp.

Ví dụ, một bản ghi JSON có thể chứa `version`, `id`, `updatedAt` và dữ liệu nghiệp vụ. Một tệp dạng dòng có thể lưu một bản ghi trên mỗi dòng, nhưng cần quy tắc escape nếu nội dung trường có thể chứa ký tự xuống dòng. CSV phù hợp với dữ liệu dạng bảng đơn giản, nhưng không phải lúc nào cũng phù hợp cho cấu trúc lồng nhau. Lựa chọn định dạng phải xuất phát từ cấu trúc dữ liệu và yêu cầu tiến hóa của ứng dụng.

Không nên coi việc tuần tự hóa trực tiếp một đồ thị đối tượng Java là hợp đồng lưu trữ lâu dài nếu ứng dụng chưa xác định rõ yêu cầu tương thích, bảo mật và nâng cấp. Một định dạng bản ghi tường minh giúp chương trình kiểm soát dữ liệu đã lưu tốt hơn.

## 9. Tổ chức thư mục và trách nhiệm của dữ liệu

Một tệp chỉ có ý nghĩa khi ứng dụng biết nó thuộc về dữ liệu nào và phải được quản lý ra sao. Nên xác định một thư mục dữ liệu rõ ràng, tách dữ liệu runtime khỏi mã nguồn và tài nguyên đóng gói của ứng dụng. Trong Java, hãy truyền `Path` vào thành phần chịu trách nhiệm lưu trữ thay vì rải các đường dẫn tương đối cố định khắp mã nguồn.

Ví dụ cấu trúc đơn giản:

```text
application-data/
  settings/
    user.properties
  records/
    records.log
  backups/
    records-2026-12-01.log
  temporary/
```

Tên thư mục và cách chia tệp cần phản ánh cách ứng dụng đọc, ghi, sao lưu và khôi phục dữ liệu. Tệp tạm nên được quản lý để có thể nhận diện và dọn dẹp sau sự cố. Tệp sao lưu cần có chính sách thời hạn và kiểm tra khả năng khôi phục; chỉ tạo bản sao mà chưa từng thử đọc lại chưa chứng minh rằng bản sao có thể sử dụng.

## 10. Kiểm tra ứng dụng có thật sự lưu bền vững hay không

Một kiểm thử chỉ ghi tệp rồi đọc lại ngay trong cùng một phương thức thường mới xác nhận được đường đi cơ bản của API. Để kiểm tra hành vi lưu bền vững, cần kiểm tra qua ranh giới tiến trình và mô phỏng các tình huống lỗi phù hợp với yêu cầu.

Các tình huống nên có trong chiến lược kiểm thử:

1. **Khởi động lại tiến trình:** tiến trình A ghi dữ liệu rồi kết thúc; tiến trình B đọc lại và xác nhận giá trị.
2. **Tệp chưa tồn tại:** xác minh quy tắc khởi tạo dữ liệu ban đầu.
3. **Tệp rỗng, bị cắt cụt hoặc sai định dạng:** xác minh ứng dụng phát hiện lỗi và xử lý theo chính sách khôi phục.
4. **Lỗi quyền hoặc hết dung lượng:** xác minh lỗi ghi được truyền lên và trạng thái trong bộ nhớ không bị hiểu nhầm là đã lưu.
5. **Ghi đồng thời:** chạy nhiều luồng hoặc nhiều tiến trình cùng cập nhật để phát hiện mất cập nhật và hỏng bản ghi.
6. **Gián đoạn giữa các bước ghi:** kiểm tra tệp đích sau khi ứng dụng dừng ở các giai đoạn như đang ghi tệp tạm hoặc vừa thay thế tệp.
7. **Khôi phục từ bản sao lưu:** xác minh bản sao thực sự có thể được nạp và kiểm tra.

Kiểm thử bằng cách dừng tiến trình có thể kiểm tra một số lỗi ở cấp ứng dụng. Nó không thay thế thử nghiệm mất điện hoặc kiểm tra bảo đảm của phần cứng và hệ thống tệp. Mức kiểm thử cần tương ứng với mức độ rủi ro dữ liệu mà sản phẩm chấp nhận.

## 11. Cách chọn nơi giữ dữ liệu

| Nhu cầu | Cách lưu phù hợp |
|---|---|
| Giá trị tạm trong một lần xử lý | Biến hoặc đối tượng trong bộ nhớ |
| Bộ đệm để giảm số lần đọc tệp | Giữ bản sao trong bộ nhớ và xác định quy tắc làm mới |
| Cấu hình cần giữ sau khi ứng dụng đóng | Ghi cấu hình vào tệp có định dạng rõ ràng |
| Nhật ký hoặc bản ghi cần đọc lại | Tệp bản ghi với quy tắc phân tách và kiểm tra dữ liệu |
| Dữ liệu cần chịu được ghi dở hoặc sự cố | Quy trình ghi nguyên tử, đồng bộ phù hợp, kiểm tra toàn vẹn và khôi phục |
| Dữ liệu được nhiều tiến trình cập nhật | Cơ chế khóa liên tiến trình và quy tắc phối hợp ghi |

Khi quyết định, hãy trả lời ba câu hỏi: dữ liệu có cần tồn tại sau khi tiến trình kết thúc không; mức sự cố nào phải được bảo vệ; và ai có thể đọc hoặc ghi cùng dữ liệu đó? Câu trả lời xác định liệu chỉ cần giữ dữ liệu trong RAM, cần thêm bản ghi tệp, hay cần một quy trình lưu trữ có kiểm soát chặt chẽ hơn.

## 12. Tự kiểm tra

1. Vì sao một giá trị vẫn đọc được ngay sau `Files.writeString(...)` chưa đủ để kết luận nó đã an toàn trước mất điện?
2. Khi một ứng dụng nạp cấu hình từ tệp vào `Map`, đối tượng `Map` đó có phải chính dữ liệu bền vững không? Vì sao?
3. Nếu cập nhật trong bộ nhớ thành công nhưng ghi tệp thất bại, ứng dụng cần biểu diễn trạng thái đó như thế nào?
4. Vì sao khóa `synchronized` trong một JVM không đủ để điều phối hai tiến trình Java cùng ghi một tệp?
5. Một bài kiểm thử ghi rồi đọc tệp trong cùng tiến trình chưa kiểm tra được những rủi ro nào?

Một thiết kế lưu trữ tệp đáng tin cậy bắt đầu từ việc phân biệt trạng thái làm việc với bản ghi có thể khôi phục. Bộ nhớ giúp chương trình xử lý dữ liệu thuận tiện và nhanh chóng; tệp cung cấp một biểu diễn có thể nạp lại qua các lần chạy. Các kỹ thuật ghi nguyên tử, đồng bộ dữ liệu, khóa liên tiến trình, kiểm tra toàn vẹn, sao lưu và khôi phục sẽ quyết định bản ghi đó chịu được những loại sự cố nào.
