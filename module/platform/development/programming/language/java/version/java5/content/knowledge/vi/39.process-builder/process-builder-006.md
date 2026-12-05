# System.getenv và môi trường của tiến trình hiện tại

## 1. Vai trò của biến môi trường trong ứng dụng Java

Biến môi trường (*environment variable*) là một cặp tên và giá trị dạng chuỗi được hệ điều hành cung cấp cho tiến trình. Chúng thường dùng để truyền cấu hình lúc khởi chạy như cổng lắng nghe, chế độ chạy, đường dẫn, endpoint dịch vụ và thông tin kết nối.

Java cung cấp hai cách đọc môi trường của tiến trình hiện tại qua lớp `java.lang.System`:

- `System.getenv(String name)` đọc giá trị của một biến theo tên.
- `System.getenv()` trả về map chứa các biến môi trường mà tiến trình Java đang nhìn thấy.

Các API này thuộc nền tảng Java từ Java 5 và vẫn được sử dụng trong các JDK hiện đại. Bài học tập trung vào cách đọc, kiểm tra và đưa cấu hình môi trường vào ứng dụng một cách có kiểm soát.

Trong module `JAVA_VERSION_JAVA5`, nội dung này kết nối kiến thức Java 5 với thực hành vận hành ứng dụng hiện nay. Ta cần phân biệt rõ môi trường của JVM đang chạy với môi trường được cấu hình riêng cho một tiến trình con.

Sau bài học, bạn có thể:

1. Đọc một biến môi trường bằng `System.getenv(name)`.
2. Duyệt map môi trường bằng `System.getenv()`.
3. Phân biệt biến không tồn tại với biến có giá trị rỗng.
4. Hiểu map môi trường là chỉ đọc và không thể dùng để sửa môi trường của JVM.
5. Phân biệt environment variable với Java system property.
6. Parse, validate và tổ chức cấu hình theo kiểu dữ liệu nghiệp vụ.
7. Bảo vệ thông tin nhạy cảm và viết test không phụ thuộc môi trường máy phát triển.
8. Dùng `ProcessBuilder.environment()` khi cần cấu hình môi trường của tiến trình con.

## 2. Đọc một biến bằng System.getenv(String)

Cách dùng đơn giản nhất là truyền tên biến cần đọc:

```java
public class EnvironmentDemo {
    public static void main(String[] args) {
        String path = System.getenv("PATH");

        if (path == null) {
            System.out.println("PATH is not defined");
        } else {
            System.out.println("PATH is available");
        }
    }
}
```

`System.getenv("PATH")` trả về giá trị dạng `String` nếu biến tồn tại. Nếu không có biến với tên đó trong môi trường tiến trình, phương thức trả về `null`.

Không nên in toàn bộ giá trị `PATH` chỉ để xác nhận biến tồn tại. Đường dẫn có thể tiết lộ cấu trúc máy hoặc thông tin triển khai. Trong ví dụ thực tế, chỉ đọc đúng biến mà chức năng cần.

Một số biến thường gặp:

| Tên biến | Mục đích thường thấy |
| --- | --- |
| `PATH` | Danh sách thư mục hệ điều hành tìm executable |
| `HOME` | Thư mục home trên nhiều hệ Unix-like |
| `USER` | Tên tài khoản trên nhiều hệ Unix-like |
| `TEMP` / `TMP` | Thư mục tạm trên một số hệ điều hành |
| `JAVA_HOME` | Đường dẫn cài đặt JDK/JRE theo quy ước triển khai |
| `APP_PORT` | Ví dụ biến cấu hình do ứng dụng tự quy định |
| `APP_DATABASE_URL` | Ví dụ endpoint kết nối database do ứng dụng tự quy định |

Không phải mọi hệ điều hành đều cung cấp cùng một tập biến. Ứng dụng nên định nghĩa tên biến cấu hình riêng và tài liệu hóa chúng thay vì giả định mọi máy đều có một biến cụ thể.

## 3. Phân biệt biến không tồn tại và giá trị rỗng

Hai tình huống sau khác nhau:

- Biến không tồn tại: `System.getenv(name)` trả về `null`.
- Biến tồn tại nhưng có giá trị chuỗi rỗng: phương thức trả về `""`.

Ví dụ:

```java
String mode = System.getenv("APP_MODE");

if (mode == null) {
    System.out.println("APP_MODE is missing");
} else if (mode.length() == 0) {
    System.out.println("APP_MODE is present but empty");
} else {
    System.out.println("APP_MODE is configured");
}
```

Ứng dụng cần quyết định chính sách cho giá trị rỗng. Với biến tùy chọn, có thể xem chuỗi rỗng như chưa cấu hình; với biến bắt buộc, nên báo lỗi cấu hình. Đừng vô tình biến một giá trị rỗng thành một giá trị hợp lệ nếu domain không cho phép.

Nếu cần phân biệt chính xác hai trạng thái, dùng phép so sánh với `null` trước khi gọi `trim()` hoặc các method khác trên chuỗi.

## 4. Đọc toàn bộ môi trường bằng System.getenv()

`System.getenv()` trả về `Map<String, String>` gồm tên và giá trị các biến môi trường mà tiến trình hiện tại nhìn thấy:

```java
import java.util.Map;

public class EnvironmentMapDemo {
    public static void main(String[] args) {
        Map<String, String> environment = System.getenv();

        String appMode = environment.get("APP_MODE");
        boolean configured = environment.containsKey("APP_MODE");

        System.out.println("APP_MODE configured: " + configured);
        System.out.println("APP_MODE available: " + (appMode != null));
    }
}
```

Map này hữu ích khi cần kiểm tra một số khóa hoặc truyền dữ liệu môi trường vào thành phần đọc cấu hình. Tuy nhiên, ứng dụng thông thường nên đọc các biến cần thiết theo tên thay vì phụ thuộc vào toàn bộ môi trường.

### 4.1. Map môi trường là không thể sửa đổi

Map do `System.getenv()` trả về là map chỉ đọc (*unmodifiable map*). Các thao tác như `put()`, `remove()` hoặc `clear()` không thể dùng để thay đổi môi trường của tiến trình hiện tại và sẽ bị từ chối bằng `UnsupportedOperationException`.

Ví dụ sau không hợp lệ:

```java
Map<String, String> environment = System.getenv();

// Không được phép thay đổi map môi trường của JVM.
environment.put("APP_MODE", "production");
```

Nếu cần một map tạm để tính toán hoặc kiểm thử, tạo bản sao:

```java
Map<String, String> copy =
        new java.util.HashMap<String, String>(System.getenv());

copy.put("APP_MODE", "test");
```

Thay đổi `copy` chỉ tác động đến map độc lập trong bộ nhớ Java. Nó không sửa biến môi trường của tiến trình hiện tại và cũng không tự cập nhật môi trường hệ điều hành.

## 5. Môi trường được tiến trình kế thừa khi khởi chạy

Thông thường, khi shell, service manager, container runtime hoặc một tiến trình cha tạo tiến trình Java, nó cung cấp tập biến môi trường cho tiến trình mới. JVM đọc môi trường của chính tiến trình đó qua `System.getenv()`.

Ví dụ trong shell:

```bash
APP_MODE=production APP_PORT=8080 java -jar application.jar
```

Ứng dụng Java có thể đọc:

```java
String mode = System.getenv("APP_MODE");
String port = System.getenv("APP_PORT");
```

Trên Windows PowerShell, có thể cấu hình môi trường cho tiến trình được khởi chạy từ phiên shell:

```powershell
$env:APP_MODE = "production"
$env:APP_PORT = "8080"
java -jar application.jar
```

Cú pháp cấu hình phụ thuộc shell và hệ điều hành. Khi tiến trình Java đã chạy, thay đổi biến trong một cửa sổ shell khác không phải cơ chế cập nhật cấu hình đáng tin cậy cho JVM hiện tại. Hãy coi biến môi trường là cấu hình đầu vào tại thời điểm khởi chạy, trừ khi ứng dụng có một cơ chế reload riêng.

### 5.1. Mỗi tiến trình có môi trường riêng

Một tiến trình con có thể nhận bản môi trường được kế thừa hoặc một môi trường được caller cấu hình riêng. Hai tiến trình cùng chạy trên một máy có thể nhìn thấy các giá trị khác nhau cho cùng tên biến.

Do đó:

- Không giả định mọi instance của ứng dụng có cấu hình giống nhau.
- Không giả định môi trường của tiến trình cha tự thay đổi khi tiến trình con sửa môi trường riêng.
- Không dùng biến môi trường như một kho dữ liệu chia sẻ có cơ chế đồng bộ.
- Nếu cấu hình cần thay đổi khi ứng dụng đang chạy, thiết kế một cơ chế reload hoặc configuration service phù hợp.

## 6. Tên biến và khác biệt giữa hệ điều hành

Quy tắc so khớp tên biến phụ thuộc hệ điều hành:

- Trên nhiều hệ Unix-like, tên biến phân biệt chữ hoa và chữ thường. `APP_MODE` và `app_mode` có thể là hai tên khác nhau.
- Trên Windows, tên biến môi trường thường được xử lý không phân biệt chữ hoa/chữ thường.
- Tập biến có sẵn và cách đặt tên cũng khác giữa các môi trường triển khai.

Để giảm lỗi khi chuyển nền tảng, hãy:

1. Chọn một quy ước tên nhất quán, thường dùng chữ hoa và dấu gạch dưới như `APP_MODE`.
2. Dùng đúng một cách viết trong code, tài liệu triển khai và pipeline.
3. Tránh khai báo đồng thời hai biến chỉ khác chữ hoa/chữ thường.
4. Không giả định biến riêng của Linux có mặt trên Windows hoặc ngược lại.
5. Kiểm tra cấu hình trong môi trường triển khai thật.

Không viết logic tự chuyển chữ hoa/chữ thường cho mọi tên biến một cách tùy tiện. Việc chuẩn hóa phải là một phần của contract cấu hình và cần phù hợp với quy tắc hệ điều hành.

## 7. Environment variable khác Java system property

Environment variable và Java system property là hai nguồn cấu hình khác nhau:

| Tiêu chí | Environment variable | Java system property |
| --- | --- | --- |
| API đọc | `System.getenv(name)` | `System.getProperty(name)` |
| Nguồn thường gặp | Hệ điều hành, shell, container, service manager | JVM argument `-Dname=value` hoặc code Java |
| Tên thường dùng | `APP_PORT` | `app.port` |
| Thay đổi từ Java | Map hiện tại chỉ đọc; không có API chuẩn sửa env của JVM | Có thể dùng `System.setProperty()` trong JVM |
| Phạm vi | Tiến trình và các tiến trình con được truyền môi trường | JVM hiện tại, trừ khi ứng dụng tự truyền tiếp |

Ví dụ:

```bash
APP_MODE=production java -Dapp.trace=false -jar application.jar
```

Đọc hai giá trị trong Java:

```java
String mode = System.getenv("APP_MODE");
String trace = System.getProperty("app.trace");
```

Không dùng `System.getenv("app.trace")` để đọc property được truyền bằng `-Dapp.trace`. Tương tự, `System.getProperty("APP_MODE")` không tự đọc biến môi trường cùng tên.

Hãy chọn một nguồn theo contract cấu hình của ứng dụng và mô tả rõ cách triển khai cung cấp giá trị.

## 8. Không có API chuẩn để sửa môi trường của JVM đang chạy

`System.getenv()` chỉ cung cấp map không thể sửa đổi; `System.getenv(name)` chỉ đọc giá trị. Java SE không cung cấp API chuẩn để đặt, xóa hoặc thay đổi environment variable của tiến trình JVM hiện tại sau khi nó đã được khởi chạy.

Đây là khác biệt quan trọng giữa môi trường tiến trình và system property:

- `System.setProperty()` sửa system property trong JVM.
- Ghi vào bản sao `new HashMap<String, String>(System.getenv())` chỉ sửa bản sao.
- Sửa map trả về từ `System.getenv()` bị từ chối.
- `ProcessBuilder.environment()` cấu hình môi trường cho tiến trình con được tạo bằng builder đó.

Không dựa vào reflection, sửa field nội bộ của JDK hoặc thủ thuật phụ thuộc implementation để thay đổi môi trường tiến trình hiện tại. Những cách này không phải contract Java SE ổn định và dễ hỏng khi đổi JDK hoặc hệ điều hành.

Nếu ứng dụng cần cập nhật cấu hình lúc runtime, hãy dùng đối tượng cấu hình có thể thay thế, file cấu hình có cơ chế reload, API quản trị được bảo vệ hoặc một configuration service.

## 9. Parse và validate giá trị môi trường

Tất cả giá trị môi trường đều là chuỗi. Ứng dụng phải chuyển đổi sang kiểu dữ liệu phù hợp và kiểm tra miền giá trị trước khi sử dụng.

Ví dụ đọc cổng:

```java
public static int readPort() {
    String raw = System.getenv("APP_PORT");

    if (raw == null) {
        return 8080; // Giá trị mặc định khi biến không tồn tại.
    }

    final int port;
    try {
        port = Integer.parseInt(raw.trim());
    } catch (NumberFormatException ex) {
        throw new IllegalStateException(
                "APP_PORT must be an integer", ex);
    }

    if (port < 1 || port > 65535) {
        throw new IllegalStateException(
                "APP_PORT must be between 1 and 65535");
    }

    return port;
}
```

Ví dụ này chọn chính sách: biến không tồn tại dùng cổng mặc định; biến tồn tại nhưng rỗng hoặc không phải số là lỗi cấu hình. Cách xử lý đó tránh âm thầm bỏ qua một giá trị đã được triển khai cung cấp nhưng sai.

### 9.1. Validate boolean một cách tường minh

`Boolean.parseBoolean(value)` trả về `true` nếu chuỗi bằng `true` theo cách không phân biệt chữ hoa/chữ thường; các giá trị khác, kể cả chuỗi sai chính tả, đều cho `false`. Điều đó có thể che giấu lỗi cấu hình.

Nếu chỉ chấp nhận hai giá trị, validate rõ:

```java
public static boolean parseBooleanSetting(String value) {
    if ("true".equalsIgnoreCase(value)) {
        return true;
    }
    if ("false".equalsIgnoreCase(value)) {
        return false;
    }

    throw new IllegalArgumentException(
            "Expected true or false");
}
```

Nếu biến có thể không tồn tại, xử lý trường hợp `null` trước khi gọi hàm parse. Chọn default có chủ ý và ghi rõ trong tài liệu cấu hình.

## 10. Tổ chức cấu hình tại điểm khởi động

Không nên gọi `System.getenv()` rải rác ở nhiều lớp nghiệp vụ. Nên đọc cấu hình tại composition root hoặc giai đoạn khởi động, parse thành kiểu dữ liệu rõ ràng rồi truyền dependency cần thiết cho các thành phần.

Ví dụ:

```java
import java.util.Map;

public final class AppConfig {
    private final int port;
    private final String databaseUrl;

    private AppConfig(int port, String databaseUrl) {
        this.port = port;
        this.databaseUrl = databaseUrl;
    }

    public static AppConfig fromEnvironment(
            Map<String, String> environment) {
        String rawPort = environment.get("APP_PORT");
        int port = 8080;

        if (rawPort != null) {
            try {
                port = Integer.parseInt(rawPort.trim());
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(
                        "APP_PORT must be an integer", ex);
            }
        }

        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "APP_PORT is outside the valid range");
        }

        String databaseUrl = environment.get("APP_DATABASE_URL");
        if (databaseUrl == null || databaseUrl.trim().length() == 0) {
            throw new IllegalArgumentException(
                    "APP_DATABASE_URL is required");
        }

        return new AppConfig(port, databaseUrl);
    }

    public int getPort() {
        return port;
    }

    public String getDatabaseUrl() {
        return databaseUrl;
    }
}
```

Tại điểm khởi động:

```java
AppConfig config = AppConfig.fromEnvironment(System.getenv());

Application application = new Application(config);
application.start();
```

Cách tổ chức này có các lợi ích:

- Việc đọc môi trường tập trung ở một nơi.
- Giá trị chuỗi được parse và validate trước khi server bắt đầu phục vụ.
- Lớp nghiệp vụ nhận cấu hình có kiểu dữ liệu rõ ràng.
- Test có thể cung cấp map giả lập.
- Có thể kiểm soát default, giá trị bắt buộc và thông báo lỗi nhất quán.

Nếu ứng dụng dùng framework cấu hình, hãy tận dụng cơ chế binding và validation của framework thay vì tự tạo thêm một lớp đọc môi trường cạnh tranh với nó.

## 11. Thứ tự ưu tiên giữa các nguồn cấu hình

Ứng dụng có thể nhận cấu hình từ tham số dòng lệnh, biến môi trường, file cấu hình, system property hoặc giá trị mặc định. Java không quy định một thứ tự ưu tiên chung cho các nguồn này; ứng dụng phải tự xác định contract.

Một chính sách ví dụ:

| Thứ tự | Nguồn | Vai trò |
| ---: | --- | --- |
| 1 | Tham số dòng lệnh | Override rõ ràng cho một lần chạy |
| 2 | Environment variable | Cấu hình do môi trường triển khai cung cấp |
| 3 | File cấu hình | Giá trị theo deployment hoặc ứng dụng |
| 4 | Default trong code | Giá trị dự phòng an toàn |

Đây chỉ là một lựa chọn thiết kế, không phải quy tắc của JVM. Một ứng dụng có thể chọn thứ tự khác, miễn là nhất quán, có tài liệu và có test.

Không để hai nguồn cùng ghi một thuộc tính mà không xác định nguồn nào thắng. Khi debug, có thể ghi tên nguồn cấu hình và trạng thái đã cấu hình; tránh ghi giá trị bí mật.

## 12. Bảo vệ dữ liệu nhạy cảm trong môi trường

Biến môi trường thường được dùng để truyền thông tin xác thực, token hoặc chuỗi kết nối. Chúng thuận tiện cho triển khai, nhưng không phải kho bí mật có bảo đảm tuyệt đối.

Một số rủi ro:

- Tiến trình con có thể kế thừa các biến môi trường mà nó không cần.
- Giá trị có thể xuất hiện trong diagnostic dump, crash report, log debug hoặc công cụ kiểm tra tiến trình tùy nền tảng.
- Người có quyền kiểm tra tiến trình hoặc quyền quản trị máy có thể đọc một phần môi trường.
- In toàn bộ `System.getenv()` có thể làm lộ token và mật khẩu.
- Giá trị có thể bị lưu trong script, pipeline log hoặc cấu hình triển khai.

Thực hành tốt:

1. Chỉ đọc các biến ứng dụng thực sự cần.
2. Không log toàn bộ map môi trường.
3. Không đưa secret vào exception message hoặc log startup.
4. Hạn chế quyền đọc và thời gian tồn tại của secret theo nền tảng triển khai.
5. Ưu tiên secret manager hoặc cơ chế cấp credential chuyên dụng khi yêu cầu bảo mật cao.
6. Không truyền secret cho tiến trình con nếu tiến trình đó không cần.
7. Có quy trình rotation, thu hồi và xử lý khi secret bị lộ.

Nếu cần báo lỗi, chỉ nêu tên biến hoặc quy tắc bị vi phạm; không in giá trị đầu vào nhạy cảm.

## 13. Cấu hình môi trường cho tiến trình con bằng ProcessBuilder

`System.getenv()` đọc môi trường của tiến trình Java hiện tại. Khi cần khởi chạy một tiến trình khác với các biến riêng, dùng `ProcessBuilder.environment()`.

Ví dụ:

```java
import java.io.IOException;
import java.util.Map;

public class ChildProcessDemo {
    public static void main(String[] args) throws IOException {
        ProcessBuilder builder =
                new ProcessBuilder("tool", "--version");

        Map<String, String> childEnvironment =
                builder.environment();

        childEnvironment.put("APP_MODE", "batch");
        childEnvironment.remove("APP_DEBUG");

        Process child = builder.start();
    }
}
```

Mỗi `ProcessBuilder` có map môi trường dùng để cấu hình tiến trình sẽ được tạo. Map này ban đầu được khởi tạo từ môi trường hiện tại; thay đổi nó ảnh hưởng đến tiến trình con được start từ builder đó.

Phân biệt:

| Thao tác | Phạm vi ảnh hưởng |
| --- | --- |
| `System.getenv("APP_MODE")` | Đọc biến của JVM hiện tại |
| `System.getenv()` | Đọc map môi trường của JVM hiện tại |
| `builder.environment().put(...)` | Đặt biến cho tiến trình con |
| `builder.environment().remove(...)` | Bỏ biến khỏi môi trường tiến trình con |
| `System.setProperty(...)` | Sửa Java system property trong JVM |

### 13.1. Không xóa toàn bộ môi trường của tiến trình con một cách tùy tiện

Có thể gọi `builder.environment().clear()` để bắt đầu từ môi trường rỗng rồi thêm các biến cần thiết, nhưng một số chương trình hoặc hệ điều hành cần các biến nền tảng như đường dẫn tìm executable hoặc thông tin hệ thống.

Chỉ dùng môi trường allowlist khi đã xác định đầy đủ các biến tối thiểu mà tiến trình con cần. Nếu chỉ cần thay một vài biến, giữ môi trường kế thừa và dùng `put()` hoặc `remove()` cho các khóa cụ thể.

Không dùng `put(name, null)` để xóa biến; dùng `remove(name)`.

### 13.2. Thay đổi môi trường child không thay đổi System.getenv()

Sau khi sửa `builder.environment()`, lời gọi `System.getenv("APP_MODE")` trong JVM hiện tại vẫn trả về giá trị môi trường của JVM. Giá trị mới chỉ được đưa vào môi trường của tiến trình con khi builder khởi chạy tiến trình đó.

`ProcessBuilder` cũng truyền danh sách command argument theo từng phần tử; nó không tự mở shell để mở rộng cú pháp biến như `$HOME` hoặc `%USERPROFILE%`. Nếu cần shell expansion, phải gọi shell một cách tường minh và xử lý đầu vào cẩn thận để tránh command injection.

## 14. Kiểm thử cấu hình môi trường

Không nên viết test phụ thuộc vào biến môi trường thật của máy developer hoặc CI. Java SE không có API chuẩn để thay đổi môi trường của JVM hiện tại, và việc dùng reflection để sửa map nội bộ không phải cách kiểm thử ổn định.

Thiết kế hàm parse nhận `Map<String, String>` như ví dụ `AppConfig.fromEnvironment` ở trên. Trong production truyền `System.getenv()`; trong test truyền map do test tạo.

Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;

public class AppConfigTestExample {
    public static void main(String[] args) {
        Map<String, String> environment =
                new HashMap<String, String>();

        environment.put("APP_PORT", "9090");
        environment.put(
                "APP_DATABASE_URL",
                "jdbc:example://localhost/app");

        AppConfig config =
                AppConfig.fromEnvironment(environment);

        if (config.getPort() != 9090) {
            throw new AssertionError("Unexpected port");
        }
    }
}
```

Test nên bao phủ:

- Biến bắt buộc bị thiếu.
- Biến tùy chọn bị thiếu và default được áp dụng.
- Giá trị rỗng hoặc chỉ chứa khoảng trắng.
- Số không hợp lệ, số âm hoặc vượt miền hợp lệ.
- Boolean có giá trị ngoài `true`/`false`.
- Tên biến đúng và sai casing theo contract ứng dụng.
- Secret không xuất hiện trong log hoặc thông báo lỗi.
- Cấu hình tiến trình con được kiểm tra qua map của `ProcessBuilder` khi cần.

Nếu muốn kiểm tra tích hợp việc cung cấp env trước khi JVM khởi động, cấu hình môi trường ở process runner hoặc CI job rồi chạy test trong tiến trình mới. Đừng sửa môi trường toàn cục của máy để phục vụ một unit test.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Giả định biến luôn tồn tại | NullPointerException hoặc cấu hình thiếu | Kiểm tra `null` và xác định default/bắt buộc |
| Coi chuỗi rỗng giống biến không tồn tại | Bỏ qua cấu hình sai | Xử lý riêng missing và empty |
| Dùng `System.getenv()` rồi gọi `put()` | UnsupportedOperationException | Tạo bản sao nếu chỉ cần map cục bộ |
| Nghĩ bản sao map sẽ đổi môi trường JVM | Tiến trình vẫn nhận giá trị cũ | Dùng cấu hình ứng dụng hoặc ProcessBuilder cho child |
| Nhầm environment variable với system property | Đọc sai nguồn cấu hình | Dùng đúng API và tài liệu hóa nguồn |
| Giả định tên biến luôn phân biệt casing giống nhau | Lỗi khi chạy đa nền tảng | Quy ước tên nhất quán và kiểm thử trên OS mục tiêu |
| Dùng Boolean.parseBoolean để validate nghiêm ngặt | Giá trị sai bị hiểu thành false | Chấp nhận rõ true/false và từ chối giá trị khác |
| Đọc env ở khắp nơi trong code | Khó test và khó kiểm soát cấu hình | Parse một lần rồi inject config |
| In toàn bộ environment map | Rò rỉ secret | Chỉ log tên khóa hoặc trạng thái |
| Cho child process kế thừa mọi secret | Mở rộng phạm vi lộ dữ liệu | Giới hạn biến truyền cho child |
| Dùng reflection để sửa env map | Phụ thuộc implementation/JDK | Inject map vào parser hoặc cấu hình trước khi start |
| Xem env như cơ chế reload runtime | Cấu hình không đổi như mong đợi | Dùng cơ chế reload/config service riêng |
| Gọi shell với dữ liệu không tin cậy | Nguy cơ command injection | Dùng command và argument tách biệt, tránh shell nếu không cần |

## 16. Bài tập tự đánh giá

### Bài 1. Đọc biến

Phương thức nào đọc giá trị của biến môi trường `APP_MODE`?

**Đáp án:** `System.getenv("APP_MODE")`.

### Bài 2. Giá trị trả về

Nếu biến không tồn tại, `System.getenv(name)` trả về gì?

**Đáp án:** Trả về `null`. Nếu biến tồn tại với giá trị rỗng, kết quả là chuỗi rỗng.

### Bài 3. Map chỉ đọc

Vì sao `System.getenv().put("APP_MODE", "test")` không hợp lệ?

**Đáp án:** Map do API trả về là unmodifiable; nó chỉ cho phép đọc môi trường hiện tại, không cho sửa môi trường tiến trình.

### Bài 4. System property

Một ứng dụng được khởi chạy với `-Dapp.port=8080`. Nên dùng API nào để đọc?

**Đáp án:** `System.getProperty("app.port")`. Đây là Java system property, không phải environment variable.

### Bài 5. Sửa env hiện tại

Có thể dùng Java SE để đặt `APP_MODE` cho chính JVM sau khi JVM đã chạy không?

**Đáp án:** Không có API chuẩn để sửa environment variable của tiến trình hiện tại. Có thể sửa system property hoặc dùng cơ chế cấu hình runtime riêng.

### Bài 6. Child process

Muốn tiến trình con nhận `APP_MODE=batch`, dùng API nào?

**Đáp án:** Tạo `ProcessBuilder`, lấy `builder.environment()` và gọi `put("APP_MODE", "batch")` trước `start()`.

### Bài 7. Kiểm thử

Làm sao test parser cấu hình mà không phụ thuộc env thật của máy?

**Đáp án:** Cho parser nhận `Map<String, String>`; production truyền `System.getenv()`, test truyền `HashMap` giả lập.

### Bài 8. Bảo mật

Vì sao không nên log toàn bộ kết quả `System.getenv()`?

**Đáp án:** Map có thể chứa token, mật khẩu, endpoint nội bộ hoặc dữ liệu triển khai nhạy cảm. Chỉ log trạng thái cấu hình hoặc tên biến cần thiết.

## 17. Checklist triển khai

1. Tên biến có được tài liệu hóa và dùng nhất quán không?
2. Đã phân biệt biến thiếu với giá trị rỗng chưa?
3. Giá trị có được parse và validate trước khi ứng dụng phục vụ chưa?
4. Default có được chọn rõ ràng và phù hợp nghiệp vụ không?
5. Có phân biệt environment variable với Java system property không?
6. Có đọc cấu hình tại điểm khởi động và inject vào thành phần sử dụng không?
7. Có tránh phụ thuộc vào biến riêng của một hệ điều hành không?
8. Có tránh in toàn bộ environment map hoặc secret không?
9. Có giới hạn biến môi trường truyền cho tiến trình con không?
10. Có dùng `ProcessBuilder.environment()` đúng mục đích không?
11. Có tránh reflection để sửa env của JVM hiện tại không?
12. Unit test có dùng map giả lập và kiểm tra các trường hợp biên không?
13. Contract cấu hình có định nghĩa precedence giữa CLI, env, file và default không?
14. Có cơ chế riêng nếu cần reload cấu hình khi ứng dụng đang chạy không?

## 18. Tài liệu tham khảo

- [Java SE 26 API — System.getenv()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#getenv()): API đọc map môi trường của tiến trình hiện tại và hợp đồng map không thể sửa đổi.
- [Java SE 26 API — System.getenv(String)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#getenv(java.lang.String)): API đọc một biến theo tên.
- [Java SE 26 API — System Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#getProperty(java.lang.String)): API đọc Java system property, nguồn cấu hình khác với environment variable.
- [Java SE 26 API — ProcessBuilder.environment()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html#environment()): map môi trường được cấu hình cho tiến trình con.

**Ghi nhớ:** `System.getenv(name)` đọc một biến; `System.getenv()` trả về map môi trường chỉ đọc của JVM hiện tại. Giá trị môi trường là chuỗi, cần parse và validate; không dùng nó như Java system property hoặc kho bí mật tuyệt đối. Khi khởi chạy tiến trình con, cấu hình riêng qua `ProcessBuilder.environment()`.
