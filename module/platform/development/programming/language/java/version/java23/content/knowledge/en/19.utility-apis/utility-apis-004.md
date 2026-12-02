# Xử lý trường hợp không có console và bảo vệ dữ liệu nhập nhạy cảm

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao `System.console()` có thể trả về `null` trong IDE, service, container hoặc môi trường redirect input/output.
- Xử lý rõ ràng trường hợp không có console và trường hợp người dùng kết thúc input.
- Dùng `Console.readPassword()` để nhập mật khẩu mà không hiển thị ký tự trên terminal.
- Xử lý kết quả `char[]`, xóa nội dung sau khi dùng và giảm việc tạo bản sao `String` không thể xóa.
- Thiết kế fallback phù hợp cho ứng dụng tương tác, service và tác vụ tự động.
- Tránh ghi secret vào log, command line, exception, system property hoặc thông tin chẩn đoán.

## `System.console()` không phải lúc nào cũng có

`java.io.Console` cung cấp API đọc và ghi với thiết bị console gắn với JVM. Lấy đối tượng này bằng:

```java
Console console = System.console();
```

`System.console()` trả về đối tượng `Console` nếu JVM có console; nếu không, phương thức trả về `null`. Đây là hành vi được thiết kế có chủ đích, không phải lỗi khởi tạo JVM.

Theo Javadoc Java SE 27, console thường tồn tại khi chương trình được khởi chạy từ command line tương tác và cả standard input lẫn standard output không bị redirect. Console có thể không tồn tại khi:

- JVM được chạy từ IDE mà IDE cấp stdin/stdout qua pipe hoặc stream riêng.
- Ứng dụng chạy như service hoặc background job.
- Chạy trong container, CI runner hoặc scheduler mà không có terminal tương tác.
- Standard input hoặc standard output được redirect tới file hoặc pipe.
- Trên Windows, chương trình được khởi chạy bằng `javaw`, vốn không gắn cửa sổ console.

Không thể suy ra console có tồn tại chỉ từ việc `System.in` và `System.out` không phải `null`. Hai stream chuẩn vẫn có thể được nối với pipe hoặc file trong khi `System.console()` trả về `null`.

```mermaid
flowchart TD
    A[Ứng dụng cần nhập dữ liệu] --> B[System.console()]
    B --> C{Console có tồn tại?}
    C -->|Có| D[Console.readLine / readPassword]
    C -->|Không| E{Dữ liệu có nhạy cảm?}
    E -->|Không| F[Input stream hoặc nguồn input được cấu hình]
    E -->|Có| G[SecretProvider được cấu hình]
    G --> H{Có provider?}
    H -->|Có| I[Đọc secret từ nguồn tin cậy]
    H -->|Không| J[Fail closed với thông báo rõ ràng]
```

## Xử lý `null` trước khi gọi Console

Không gọi `readLine()` hoặc `readPassword()` trực tiếp trên kết quả `System.console()` mà chưa kiểm tra `null`.

```java
import java.io.Console;

static String readUserName() {
    Console console = System.console();
    if (console == null) {
        throw new IllegalStateException(
            "Không có console; hãy cung cấp user name qua input đã cấu hình"
        );
    }

    String userName = console.readLine("User name: ");
    if (userName == null) {
        throw new IllegalStateException("Input đã kết thúc trước khi nhận user name");
    }
    return userName;
}
```

`readLine()` trả về `String` khi đọc được một dòng và trả `null` khi gặp end-of-stream (EOF). EOF có thể xảy ra khi người dùng nhấn Ctrl+D trên Unix hoặc Ctrl+Z trên Windows. Vì vậy, cần phân biệt ba trường hợp:

| Trường hợp | Ý nghĩa | Cách xử lý |
|---|---|---|
| `System.console() == null` | JVM không có console gắn với nó. | Chọn nguồn input khác đã được cấu hình hoặc báo lỗi. |
| `readLine()` trả `null` | Console input đã kết thúc. | Dừng thao tác hoặc xử lý EOF theo hợp đồng ứng dụng. |
| `readLine()` trả chuỗi rỗng | Người dùng gửi một dòng rỗng. | Kiểm tra theo quy tắc nghiệp vụ; không coi là EOF. |

Trong JDK 27, `Console.isTerminal()` trả về `true` khi một đối tượng `Console` tồn tại, vì `System.console()` chỉ cung cấp Console khi stdin và stdout không bị redirect. Kiểm tra `console != null` là bước cần thiết; không gọi `isTerminal()` để thay thế việc kiểm tra null.

Các thao tác đọc/ghi của `Console` được đồng bộ hóa. Trong ứng dụng đa luồng, lời gọi `readLine()`, `readPassword()`, `printf()` hoặc thao tác qua reader/writer có thể block các thao tác Console khác. Nên gom prompt tương tác tại một luồng điều phối thay vì để nhiều request đồng thời cùng hỏi dữ liệu.

## Dùng `readPassword()` để không echo mật khẩu

Không dùng `readLine()` để hỏi mật khẩu. `readLine()` trả về `String` và ký tự nhập có thể được hiển thị trên terminal. API dành cho mật khẩu là `Console.readPassword()`:

```java
char[] password = console.readPassword("Password: ");
```

Phương thức này đọc mật khẩu hoặc passphrase với echo bị tắt. Kết quả là `char[]`, không phải `String`, để ứng dụng có thể ghi đè nội dung mảng sau khi sử dụng. Các overload có format cho phép hiển thị prompt; JDK 23 bổ sung overload nhận `Locale`.

`readPassword()` có thể trả `null` khi gặp EOF. Nếu người dùng nhấn Enter mà không nhập ký tự, kết quả là mảng rỗng; đây không phải EOF. Ứng dụng phải kiểm tra riêng hai trường hợp và áp dụng quy tắc mật khẩu rỗng nếu nghiệp vụ không cho phép.

### Ví dụ nhập và xóa mật khẩu

```java
import java.io.Console;
import java.util.Arrays;

static void authenticateInteractively() {
    Console console = System.console();
    if (console == null) {
        throw new IllegalStateException(
            "Không có console; không thể nhập mật khẩu tương tác an toàn"
        );
    }

    char[] password = console.readPassword("Password: ");
    if (password == null) {
        throw new IllegalStateException("Input đã kết thúc trước khi nhận mật khẩu");
    }

    try {
        if (password.length == 0) {
            throw new IllegalArgumentException("Mật khẩu không được để trống");
        }

        authenticate(password);
    } finally {
        Arrays.fill(password, '\0');
    }
}

static void authenticate(char[] password) {
    // Chuyển trực tiếp tới API xác thực có hỗ trợ char[].
    // Không lưu lại hoặc tạo bản sao String của password.
}
```

Khối `finally` bảo đảm mảng được ghi đè ngay cả khi xác thực ném exception. Hàm `authenticate` trong ví dụ phải xử lý đồng bộ và không giữ lại tham chiếu đến mảng sau khi trả về.

Xóa mảng không bảo đảm mọi bản sao bí mật đã biến mất khỏi bộ nhớ JVM. JVM, thư viện hoặc API native có thể đã tạo bản sao nội bộ; GC cũng không cung cấp cam kết xóa an toàn mật mã. Tuy nhiên, ghi đè mảng mà ứng dụng sở hữu giúp rút ngắn thời gian secret còn nằm trong vùng nhớ có thể kiểm soát.

## Vì sao nên giữ `char[]` thay vì chuyển sang `String`?

`String` là immutable. Sau khi tạo `String` chứa mật khẩu, ứng dụng không thể ghi đè trực tiếp vùng ký tự của đối tượng đó. Đối tượng chỉ được thu hồi khi GC thấy không còn tham chiếu; thời điểm thu hồi không xác định.

Không nên viết:

```java
char[] password = console.readPassword("Password: ");
String secret = new String(password); // Tạo bản sao String không thể xóa trực tiếp.
```

Ưu tiên API nhận `char[]`, `char[]` slice hoặc credential provider có vòng đời rõ ràng. Nếu một thư viện chỉ nhận `String`, việc chuyển đổi sẽ tạo thêm một bản sao khó xóa. Khi không thể thay API đó, hãy giới hạn phạm vi của String, không lưu vào field/cache, không log và tránh giữ tham chiếu lâu hơn thao tác cần thiết. Việc xóa mảng nguồn vẫn hữu ích nhưng không xóa được String đã tạo.

## Không có console: thiết kế fallback theo loại ứng dụng

Không có một fallback duy nhất phù hợp cho mọi môi trường. Hãy xác định ứng dụng cần dữ liệu không nhạy cảm hay secret, và liệu nó có được thiết kế để tương tác hay chạy tự động.

| Môi trường | Dữ liệu không nhạy cảm | Mật khẩu/token/secret |
|---|---|---|
| CLI tương tác | Dùng `Console.readLine()`. Nếu không có Console, thông báo cách chạy trong terminal hoặc dùng input pipe được tài liệu hóa. | Dùng `Console.readPassword()`. Nếu không có Console, yêu cầu nguồn secret đã cấu hình hoặc dừng với lỗi rõ ràng. |
| IDE | Dùng input console của IDE nếu runtime thực sự cung cấp Console; nếu không, dùng tham số cấu hình không nhạy cảm hoặc UI của IDE. | Dùng secret store/dev credential provider; không giả định cửa sổ Run hỗ trợ nhập password ẩn. |
| Service/server | Đọc cấu hình đã được xác thực hoặc nhận dữ liệu qua giao thức ứng dụng. Không prompt trong request thread. | Dùng secret manager, workload identity, credential provider hoặc secret mount có quyền truy cập hạn chế. |
| Container/CI/scheduler | Dùng input đã định nghĩa trong pipeline, file cấu hình hoặc giao thức stdin có kiểm soát. | Dùng tích hợp secret của nền tảng hoặc secret provider; không ghi secret vào image hay log build. |

### Fallback cho input không nhạy cảm

Nếu ứng dụng CLI được thiết kế để đọc input từ pipe hoặc file, có thể đọc `System.in` bằng `BufferedReader` hoặc `Scanner`. Đây là input stream, không phải Console; nó có thể không có prompt tương tác và có thể đã được redirect.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;

static String readBatchName() throws IOException {
    Charset charset = Charset.forName(System.getProperty("stdin.encoding"));
    BufferedReader reader = new BufferedReader(
        new InputStreamReader(System.in, charset)
    );

    String value = reader.readLine();
    if (value == null) {
        throw new IOException("Không có dữ liệu batch trong standard input");
    }
    return value;
}
```

Ví dụ này chỉ dành cho dữ liệu không nhạy cảm và giả định ứng dụng sở hữu việc đọc `System.in`. Không tạo nhiều reader hoặc scanner độc lập cùng đọc một `System.in`, vì chúng có thể tiêu thụ dữ liệu của nhau. Nếu định dạng input của ứng dụng được cố định là UTF-8, có thể chỉ định `StandardCharsets.UTF_8`; nếu phụ thuộc môi trường, JDK 27 cung cấp `stdin.encoding` để xác định encoding của standard input.

### Fallback cho secret: dùng `SecretProvider`

Với ứng dụng không có console, nên tách việc lấy secret khỏi logic xác thực. Một interface nhỏ cho phép triển khai bằng secret manager, credential store của hệ điều hành, workload identity hoặc secret mount được nền tảng cấp quyền hạn chế.

```java
@FunctionalInterface
interface SecretProvider {
    // Trả về mảng char[] thuộc quyền sở hữu của caller.
    char[] load(String secretId) throws Exception;
}

static char[] obtainPassword(SecretProvider provider) throws Exception {
    Console console = System.console();

    if (console != null) {
        char[] password = console.readPassword("Password: ");
        if (password == null) {
            throw new IllegalStateException("Input đã kết thúc trước khi nhận mật khẩu");
        }
        return password;
    }

    if (provider == null) {
        throw new IllegalStateException(
            "Không có console và chưa cấu hình SecretProvider"
        );
    }

    char[] password = provider.load("application-login");
    if (password == null) {
        throw new IllegalStateException("SecretProvider không trả về secret");
    }
    return password;
}

static void authenticate(SecretProvider provider) throws Exception {
    char[] password = obtainPassword(provider);
    try {
        verifyCredentials(password);
    } finally {
        java.util.Arrays.fill(password, '\0');
    }
}
```

Hợp đồng của `SecretProvider` cần nêu rõ caller sở hữu mảng trả về và sẽ xóa nó. Provider phải tự dọn các buffer nội bộ hoặc bản sao do chính nó tạo ra. Nếu provider đọc từ secret manager, nên dùng danh tính workload và quyền tối thiểu thay vì lưu một mật khẩu dài hạn trong cấu hình ứng dụng.

Không tự động chuyển sang `Scanner(System.in)` để đọc password khi `System.console()` trả `null`. Scanner không tắt echo của terminal; nó cũng trả dữ liệu dạng `String` trong các API đọc chuỗi. Fallback đó có thể làm lộ mật khẩu trên màn hình và tạo thêm bản sao khó xóa.

## Tránh rò rỉ secret qua log và cấu hình

Không ghi mật khẩu, token, API key, private key hoặc nội dung credential vào:

- Log ứng dụng, access log, audit log hoặc thông báo exception.
- Command-line arguments, vì command line có thể xuất hiện trong process listing hoặc công cụ chẩn đoán.
- System properties, vì chúng có thể bị in trong diagnostic dump hoặc log cấu hình.
- Nội dung `toString()` của object cấu hình, record hoặc request.
- Thông báo lỗi gửi tới người dùng, telemetry, tracing span hoặc crash report.

Environment variable đôi khi được nền tảng triển khai dùng để inject secret, nhưng giá trị của nó vẫn là `String` khi đọc qua `System.getenv()`, có thể được kế thừa bởi process con và có thể xuất hiện trong công cụ chẩn đoán tùy hệ điều hành. Không coi environment variable là secret store an toàn tuyệt đối; chỉ dùng khi nền tảng có cơ chế bảo vệ phù hợp và không có lựa chọn tích hợp secret tốt hơn.

Log thông tin đủ để chẩn đoán mà không chứa secret, ví dụ:

```java
logger.warn("Authentication failed for accountId={}", accountId);
```

Không viết:

```java
logger.warn("Authentication failed with password={}", password);
logger.debug("Request payload: {}", request); // Nếu request chứa credential.
```

Nếu cần correlation, log request ID hoặc account ID đã được phép ghi nhận. Không log giá trị credential, kể cả khi xác thực thất bại hoặc đang bật debug.

## Quy tắc an toàn khi xử lý secret

1. **Chọn đúng API nhập:** dùng `readPassword()` cho mật khẩu tương tác; `readLine()` chỉ dành cho dữ liệu không nhạy cảm.
2. **Kiểm tra null:** xử lý riêng `System.console() == null` và `readPassword() == null` do EOF.
3. **Giữ dạng `char[]`:** tránh tạo `String` hoặc bản sao không cần thiết.
4. **Giới hạn phạm vi:** chỉ giữ secret trong thời gian xác thực hoặc thao tác cần thiết.
5. **Xóa trong `finally`:** dùng `Arrays.fill(secret, '\0')` khi đã hoàn tất, kể cả khi có exception.
6. **Không giữ tham chiếu:** API nhận secret không được giữ mảng sau khi trả về, trừ khi hợp đồng ownership nói rõ và có cơ chế dọn dẹp riêng.
7. **Fail closed:** nếu không có Console và không có provider đáng tin cậy, dừng với thông báo không chứa secret; không tự chuyển sang input không an toàn.
8. **Giới hạn quyền truy cập:** secret provider chỉ cấp secret cần thiết cho đúng service hoặc workload.
9. **Không log dữ liệu nhạy cảm:** lọc secret khỏi log, tracing, metrics label, exception và diagnostic output.
10. **Kiểm thử cả môi trường không tương tác:** chạy thử trong IDE, container, CI và service launcher để xác nhận nhánh fallback hoạt động như dự kiến.

## Lỗi thường gặp

- **Giả định `System.console()` luôn khác null:** môi trường khởi chạy quyết định Console có tồn tại hay không.
- **Dùng `readLine()` để nhập password:** ký tự có thể bị echo và kết quả là `String` không thể xóa trực tiếp.
- **Không kiểm tra EOF:** `readLine()` và `readPassword()` đều có thể trả `null` khi input kết thúc.
- **Quên xóa `char[]`:** luôn đặt việc xóa trong `finally` sau khi hoàn tất xử lý.
- **Chuyển password sang String rồi xóa mảng:** String vẫn tồn tại độc lập; xóa mảng nguồn không xóa String.
- **Dùng Scanner làm fallback password:** Scanner không cung cấp cơ chế nhập password ẩn như `Console.readPassword()`.
- **Prompt trong service hoặc request handler:** service không có người dùng tương tác để trả lời; hãy inject secret provider lúc khởi tạo hoặc qua cấu hình bảo mật.
- **Đưa secret vào command line hoặc system property:** các giá trị này có thể bị lộ qua process inspection và diagnostic tooling.
- **Log toàn bộ request/configuration:** object có thể chứa credential trong field hoặc `toString()`.
- **Cho rằng xóa mảng là xóa sạch mọi bản sao trong JVM:** thao tác chỉ ghi đè mảng đang sở hữu; không bảo đảm xóa các bản sao nội bộ hoặc vùng nhớ do thư viện quản lý.

## Kết luận

`System.console()` có thể trả `null` khi JVM chạy trong IDE, service, container, scheduler hoặc khi stdin/stdout bị redirect. Luôn kiểm tra null trước khi đọc. Với mật khẩu tương tác, dùng `Console.readPassword()` vì API tắt echo và trả về `char[]`; kiểm tra EOF và xóa mảng trong `finally` sau khi xác thực. Nếu không có console, hãy dùng secret provider hoặc cơ chế credential của nền tảng đã được cấu hình; nếu không có nguồn đáng tin cậy thì fail closed. Không chuyển secret thành `String` nếu có thể tránh, không đưa secret vào command line/system property và không ghi credential vào log. Đây là cách thiết kế phù hợp cho CLI, IDE, service và container trên JDK 27.

## Tài liệu tham khảo

- [Java SE 27 API — `Console`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Console.html) — điều kiện tồn tại của Console, `readLine`, `readPassword`, EOF, echo disabled, `char[]` và yêu cầu xóa mảng nhạy cảm.
- [Java SE 27 API — `System.console()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#console()) — trả về Console hiện tại hoặc `null` nếu JVM không có console.
- [Java SE 27 API — `System.in`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#in) — standard input và cách đọc dữ liệu theo encoding của môi trường.
- [Java SE 27 API — `System.getenv()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#getenv()) — truy cập environment variables và kiểu dữ liệu String.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — khác biệt giữa `java` và `javaw`, cách launcher kết nối với console.
