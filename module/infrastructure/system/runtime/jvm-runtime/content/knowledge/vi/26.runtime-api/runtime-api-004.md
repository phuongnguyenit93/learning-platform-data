# System property, biến môi trường và sự khác biệt phạm vi cấu hình

Ứng dụng Java thường nhận cấu hình từ nhiều nơi: giá trị mặc định trong code, tham số JVM, system property, biến môi trường, tham số dòng lệnh và file cấu hình. Những nguồn này có cú pháp gần giống nhau nhưng phạm vi và vòng đời khác nhau. Nhầm lẫn giữa chúng có thể khiến một cấu hình chỉ có hiệu lực trong JVM hiện tại, không truyền sang process con, hoặc bị đọc quá sớm trước khi ứng dụng thay đổi giá trị.

**System property** là cặp khóa-giá trị dạng chuỗi thuộc Java runtime của một process. Ứng dụng đọc và có thể cập nhật chúng bằng `System.getProperty()` và `System.setProperty()`. **Environment variable** là biến môi trường mà hệ điều hành cung cấp cho process khi khởi chạy; Java đọc chúng qua `System.getenv()`. Java API chuẩn không cung cấp cách thay đổi environment của process hiện tại.

Hai loại cấu hình có thể cùng chứa thông tin như tên profile hoặc endpoint, nhưng không tự động chuyển đổi cho nhau:

- `-Dapp.mode=prod` tạo system property cho JVM được khởi chạy.
- `APP_MODE=prod` đặt environment variable cho process theo cú pháp của shell/OS.
- `System.setProperty("app.mode", "prod")` thay đổi system property trong JVM hiện tại.
- `ProcessBuilder.environment().put("APP_MODE", "prod")` đặt environment cho process con được tạo bởi ProcessBuilder.

Bài học này giải thích phạm vi của từng nguồn, cách truyền cấu hình lúc khởi chạy và lúc runtime, cách process con kế thừa environment, quy tắc ưu tiên cấu hình và những lỗi thường gặp khi triển khai Java service.

## 1. Phân biệt các nguồn cấu hình

| Nguồn | Cách cung cấp | Phạm vi chính | Có thể đổi trong lúc chạy? |
|---|---|---|---|
| System property | `-Dname=value`, `System.setProperty` | Java runtime của process hiện tại | Có, qua API trong JVM hiện tại |
| Environment variable | Shell, OS, container runtime, orchestrator | Environment của process và process con kế thừa | Java API chuẩn không sửa environment hiện tại |
| JVM option | `-X...`, `-XX:...` | Cấu hình JVM lúc khởi động hoặc runtime tùy option | Phần lớn phải đặt lúc startup |
| Application argument | `java App arg1`, `java -jar app.jar arg1` | Ứng dụng nhận qua `main(String[] args)` | Ứng dụng tự diễn giải |
| File/config service | File, mounted secret/config, remote config | Phạm vi do ứng dụng định nghĩa | Có thể reload nếu ứng dụng hỗ trợ |
| Java runtime API | `Runtime`, `System`, management APIs | Process/JVM hoặc đối tượng cụ thể | Tùy API |

Tên gọi “configuration” không quyết định phạm vi. Điều quan trọng là ai tạo giá trị, process nào nhận giá trị và API nào đọc giá trị.

## 2. System property là gì?

System property là một cặp tên và giá trị dạng `String`, được lưu trong tập thuộc tính của Java runtime. JVM và các thư viện chuẩn dùng một số property để cung cấp thông tin runtime, locale, encoding, đường dẫn, user directory và các cấu hình khác.

~~~java
String mode = System.getProperty("app.mode");
String userHome = System.getProperty("user.home");
String javaVersion = System.getProperty("java.version");
~~~

Đọc với giá trị mặc định:

~~~java
String mode = System.getProperty("app.mode", "dev");
~~~

Nếu key không tồn tại, overload có default value trả về giá trị mặc định. Overload một tham số trả về `null` khi key không tồn tại.

### 2.1. Đặt property bằng -D

Launcher Java cho phép đặt system property bằng tùy chọn `-D`:

~~~bash
java -Dapp.mode=prod -Dapp.port=8080 -jar service.jar
~~~

Khi JVM khởi động, các property này được đưa vào system properties. Code có thể đọc:

~~~java
String mode = System.getProperty("app.mode");
int port = Integer.parseInt(System.getProperty("app.port", "8080"));
~~~

Vị trí tham số rất quan trọng. JVM options phải nằm trước tên main class hoặc `-jar`:

~~~bash
# Đúng: app.mode là system property
java -Dapp.mode=prod -jar service.jar

# Sai với mục đích đặt JVM property:
java -jar service.jar -Dapp.mode=prod
~~~

Trong lệnh thứ hai, chuỗi `-Dapp.mode=prod` được truyền cho ứng dụng như một application argument; JVM launcher đã hoàn tất phần nhận JVM options trước `-jar`.

### 2.2. Đặt property trong code

~~~java
System.setProperty("app.mode", "test");
String mode = System.getProperty("app.mode");
~~~

`System.setProperty()` cập nhật system property trong JVM hiện tại. Các thành phần khác trong cùng JVM có thể đọc giá trị mới nếu chúng truy vấn property sau đó.

Xóa property:

~~~java
System.clearProperty("app.mode");
~~~

Sau khi xóa, `System.getProperty("app.mode")` trả về `null` nếu không có giá trị mặc định được cung cấp ở cách đọc.

Không nên dùng system properties như một kho cấu hình mutable cho mọi request. Chúng là trạng thái toàn cục của JVM; thay đổi property có thể ảnh hưởng các thư viện khác và tạo hành vi khó kiểm soát nếu nhiều thread cùng đọc/ghi.

## 3. Đọc và cập nhật tập System Properties

`System.getProperties()` trả về đối tượng `Properties` chứa tập system properties:

~~~java
Properties properties = System.getProperties();
properties.list(System.out);
~~~

Các API chính:

| API | Công dụng |
|---|---|
| `System.getProperty(key)` | Đọc một property |
| `System.getProperty(key, defaultValue)` | Đọc với default |
| `System.setProperty(key, value)` | Đặt hoặc thay đổi property |
| `System.clearProperty(key)` | Xóa property |
| `System.getProperties()` | Lấy tập system properties |
| `System.setProperties(properties)` | Thay tập system properties của runtime |

`System.setProperties()` có phạm vi ảnh hưởng rộng. Thay toàn bộ tập property có thể làm mất các property mà JVM hoặc thư viện đang dựa vào. Trong ứng dụng thông thường, ưu tiên cập nhật một key cụ thể bằng `setProperty` hoặc dùng cấu hình riêng của ứng dụng thay vì thay thế cả tập.

### 3.1. System properties là chuỗi

Giá trị trả về là `String`; ứng dụng phải parse và validate:

~~~java
int poolSize = Integer.parseInt(
    System.getProperty("app.pool.size", "16")
);
~~~

Nếu giá trị không hợp lệ, `Integer.parseInt` ném `NumberFormatException`. Với cấu hình production, nên kiểm tra range và thông báo rõ key gây lỗi:

~~~java
static int readPositiveInt(String key, int defaultValue) {
    String raw = System.getProperty(key);
    if (raw == null) {
        return defaultValue;
    }

    final int value;
    try {
        value = Integer.parseInt(raw);
    } catch (NumberFormatException e) {
        throw new IllegalArgumentException(
            "System property " + key + " must be an integer", e
        );
    }

    if (value <= 0) {
        throw new IllegalArgumentException(
            "System property " + key + " must be positive"
        );
    }
    return value;
}
~~~

Không nên âm thầm thay mọi giá trị sai bằng default trong production nếu điều đó khiến service chạy với cấu hình khác dự kiến.

### 3.2. Boolean property

~~~java
boolean enabled = Boolean.parseBoolean(
    System.getProperty("app.feature.enabled", "false")
);
~~~

`Boolean.parseBoolean` trả về true nếu chuỗi bằng `"true"` không phân biệt hoa thường; các giá trị khác, kể cả chuỗi sai chính tả, trở thành false. Nếu cần phát hiện cấu hình không hợp lệ, hãy tự validate thay vì dùng parser này một cách mù quáng.

Java cũng có `Boolean.getBoolean(name)`, phương thức này đọc system property có tên được truyền vào rồi parse giá trị. Nó không parse trực tiếp chuỗi `name` thành boolean.

## 4. Environment variable là gì?

Environment variable là cặp tên-giá trị do môi trường process cung cấp. Shell, service manager, container runtime hoặc orchestrator có thể đặt chúng trước khi khởi chạy Java.

Ví dụ trong POSIX shell:

~~~bash
APP_MODE=prod APP_PORT=8080 java -jar service.jar
~~~

Hoặc:

~~~bash
export APP_MODE=prod
export APP_PORT=8080
java -jar service.jar
~~~

Trong PowerShell:

~~~powershell
$env:APP_MODE = "prod"
$env:APP_PORT = "8080"
java -jar service.jar
~~~

Java đọc environment:

~~~java
String mode = System.getenv("APP_MODE");
String portText = System.getenv("APP_PORT");
~~~

Đọc với default:

~~~java
String mode = System.getenv().getOrDefault("APP_MODE", "dev");
~~~

`System.getenv()` không trả về system properties. Nó trả về environment map của process.

## 5. Phạm vi và khả năng thay đổi khác nhau

System property và environment variable có vòng đời khác nhau:

| Câu hỏi | System property | Environment variable |
|---|---|---|
| Được tạo từ đâu? | JVM launcher, JVM hoặc ứng dụng Java | OS/process launcher/container runtime |
| Đọc bằng API nào? | `System.getProperty` | `System.getenv` |
| Java API chuẩn có setter không? | Có, `System.setProperty` | Không có setter chuẩn cho environment của process hiện tại |
| Có thay đổi được trong JVM đang chạy? | Có, nhưng chỉ ảnh hưởng JVM hiện tại và code đọc lại giá trị | Không qua API Java chuẩn |
| Process con nhận giá trị? | Không tự động | Thường kế thừa environment tại thời điểm tạo process |
| Process khác có thấy thay đổi property? | Không | Không tự động thấy thay đổi của process cha sau khi đã khởi chạy |
| Dữ liệu | String/String | String/String |

### 5.1. System property không phải cấu hình của toàn máy

Giả sử có hai Java process:

~~~text
Process A: java -Dapp.mode=prod -jar service-a.jar
Process B: java -Dapp.mode=test -jar service-b.jar
~~~

Hai JVM có tập system properties riêng. Thay đổi `app.mode` trong Process A không cập nhật Process B. Nếu hai ứng dụng chạy trong cùng một container hoặc cùng một host, system property vẫn thuộc từng process/JVM.

### 5.2. Environment được kế thừa khi tạo process

Khi một process được tạo, nó nhận environment từ parent process theo quy tắc của OS/process launcher. Thay đổi environment của shell sau khi một process đã chạy không cập nhật environment snapshot của process đang chạy.

~~~text
Shell đặt APP_MODE=prod
   |
   +--> Java process A nhận APP_MODE=prod
   |
   +--> Java process B nhận APP_MODE=prod
~~~

Nếu shell thay APP_MODE thành test sau khi Process A đã chạy, Process A vẫn thấy environment đã nhận lúc khởi chạy. Process B khởi chạy sau đó có thể nhận giá trị mới.

### 5.3. Java không có System.setenv()

Java SE không cung cấp API chuẩn để sửa environment của process hiện tại. Không nên dùng reflection hoặc truy cập internal JDK classes để sửa environment map; cách đó phụ thuộc implementation, có thể bị module encapsulation chặn và không phải hợp đồng API.

Nếu ứng dụng cần thay đổi cấu hình khi đang chạy, hãy dùng cấu hình ứng dụng, file reload, config service hoặc system properties với quy tắc đồng bộ rõ ràng.

## 6. ProcessBuilder và environment của process con

Java có thể đặt environment cho **process con** qua `ProcessBuilder.environment()`.

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java", "-jar", "worker.jar"
);

Map<String, String> childEnv = builder.environment();
childEnv.put("APP_MODE", "batch");
childEnv.put("APP_REGION", "ap-southeast-1");

Process child = builder.start();
~~~

Các thay đổi trong map này áp dụng cho environment của process con được tạo bởi builder. Chúng không sửa environment của JVM cha.

Có thể đặt system property cho child JVM bằng cách truyền `-D` trong command:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-Dapp.mode=batch",
    "-Dapp.region=ap-southeast-1",
    "-jar",
    "worker.jar"
);
Process child = builder.start();
~~~

Ở đây:

- `-Dapp.mode=batch` là JVM option của process con.
- `APP_MODE` trong `builder.environment()` là environment variable của process con.
- Không giá trị nào tự động thay đổi system property hoặc environment của JVM cha.

### 6.1. Kế thừa và loại bỏ environment

Mặc định, ProcessBuilder environment được khởi tạo từ environment hiện tại của process cha. Có thể thay đổi, thêm hoặc xóa key trước khi gọi `start()`:

~~~java
Map<String, String> env = builder.environment();
env.put("APP_MODE", "worker");
env.remove("UNNEEDED_VARIABLE");
~~~

Không nên xóa toàn bộ environment một cách tùy tiện. Process con có thể cần `PATH`, `SystemRoot`, biến chứng thực hoặc các biến runtime do OS yêu cầu. Hãy chỉ thay đổi key thuộc hợp đồng ứng dụng và kiểm tra môi trường trên OS mục tiêu.

### 6.2. Quản lý output và exit code

Quản lý process không chỉ là đặt environment. Cần tiêu thụ stdout/stderr, chờ process và xử lý exit code để tránh deadlock do pipe đầy:

~~~java
ProcessBuilder builder = new ProcessBuilder("java", "-jar", "worker.jar");
builder.redirectErrorStream(true);

Process process = builder.start();
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream()))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}

int exitCode = process.waitFor();
if (exitCode != 0) {
    throw new IllegalStateException("Worker exited with " + exitCode);
}
~~~

Code thực tế cần timeout, cancellation, encoding rõ ràng và xử lý interruption.

## 7. JVM options khác system properties

Không phải mọi tham số bắt đầu bằng dấu gạch ngang đều là system property.

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| System property | `-Dapp.mode=prod` | Đưa key/value vào system properties |
| Standard launcher option | `-cp app.jar`, `-jar app.jar` | Điều khiển launcher/class loading |
| JVM option | `-Xmx2g` | Cấu hình heap maximum |
| HotSpot option | `-XX:+UseG1GC` | Cấu hình collector trên HotSpot |
| Application argument | `--port=8080` sau tên app | Ứng dụng tự parse |

~~~bash
java -Xms1g -Xmx2g -XX:+UseG1GC -Dapp.mode=prod -jar service.jar --port=8080
~~~

Trong lệnh này:

- `-Xms1g`, `-Xmx2g`, `-XX:+UseG1GC` là JVM/HotSpot options.
- `-Dapp.mode=prod` là system property.
- `--port=8080` nằm sau `-jar service.jar`, là application argument.

Đừng đọc `System.getProperty("Xmx")` để mong lấy heap size. JVM option `-Xmx` không tự tạo system property có key `Xmx`. Dùng `Runtime.maxMemory()` hoặc management API để quan sát heap limit.

## 8. Các system properties chuẩn thường gặp

| Property | Thông tin |
|---|---|
| `java.version` | Phiên bản Java runtime |
| `java.vendor` | Vendor của runtime |
| `java.home` | Thư mục cài đặt runtime |
| `java.vm.name` | Tên VM |
| `java.vm.version` | Phiên bản VM |
| `os.name` | Tên hệ điều hành |
| `os.arch` | Kiến trúc hệ thống |
| `os.version` | Phiên bản hệ điều hành |
| `file.separator` | Ký tự phân tách đường dẫn file theo platform |
| `path.separator` | Ký tự phân tách phần tử path |
| `line.separator` | Chuỗi xuống dòng của platform |
| `user.name` | Tên user được runtime báo cáo |
| `user.home` | Home directory |
| `user.dir` | Working directory của process |
| `file.encoding` | Charset mặc định liên quan đến file/text APIs theo JDK |

Danh sách và ý nghĩa một số property có thể phụ thuộc JDK. Không nên ghi đè property chuẩn như `java.home`, `os.name` hoặc `file.separator` để giả lập platform.

### 8.1. Encoding mặc định và khác biệt phiên bản

Từ JDK 18, UTF-8 là default charset theo JEP 400 trong các môi trường thông thường. Một số cấu hình/implementation vẫn có thể cho phép tùy chỉnh theo quy tắc của JDK. Không nên giả định mọi JDK cũ đều dùng UTF-8 hoặc dùng `file.encoding` như một cách portable để đổi encoding cho từng file.

Khi đọc/ghi file hoặc network payload, tốt nhất chỉ rõ charset:

~~~java
Files.readString(path, StandardCharsets.UTF_8);
~~~

Điều này làm hợp đồng encoding rõ ràng, không phụ thuộc default charset của process.

## 9. Environment variable naming và portability

Environment variable thường được đặt tên bằng chữ hoa và dấu gạch dưới:

~~~text
APP_MODE
APP_HTTP_PORT
DATABASE_URL
JAVA_TOOL_OPTIONS
~~~

System properties thường dùng namespace dạng dấu chấm:

~~~text
app.mode
app.http.port
database.url
~~~

Đây là quy ước, không phải quy tắc bắt buộc. Ứng dụng nên định nghĩa rõ tên biến và property, tránh hai tên gần giống nhưng không thống nhất.

### 9.1. Case sensitivity phụ thuộc OS

Trên hệ thống POSIX, environment variable thường phân biệt chữ hoa/chữ thường:

~~~text
APP_MODE khác app_mode
~~~

Trên Windows, tên environment variable thường được xử lý không phân biệt hoa thường theo môi trường process/OS. Để portable, luôn dùng một cách viết thống nhất và không tạo hai key chỉ khác chữ hoa/chữ thường.

### 9.2. Giá trị environment luôn là chuỗi

~~~text
APP_PORT=8080
APP_ENABLED=true
APP_TIMEOUT=2s
~~~

Java đọc tất cả dưới dạng String. Ứng dụng cần parse theo schema và quy định đơn vị. `2s` không thể parse bằng `Integer.parseInt` nếu không có logic chuyển duration.

## 10. Quy tắc ưu tiên giữa các nguồn cấu hình

Java không tự định nghĩa một thứ tự ưu tiên chung giữa application defaults, environment variables, system properties và command-line arguments. Đây là quyết định của framework hoặc ứng dụng.

Một thứ tự thường gặp:

~~~text
Default trong ứng dụng
    < File cấu hình
    < Environment variable
    < System property
    < Application command-line argument
~~~

Thứ tự này chỉ là một convention ví dụ. Một số framework dùng thứ tự khác; cần đọc hợp đồng cấu hình của framework đang dùng.

Ví dụ resolve cấu hình:

~~~java
static String configValue(
        String propertyName,
        String environmentName,
        String defaultValue) {
    String property = System.getProperty(propertyName);
    if (property != null) {
        return property;
    }
    String environment = System.getenv(environmentName);
    if (environment != null && !environment.isBlank()) {
        return environment;
    }
    return defaultValue;
}
~~~

Trong ví dụ, system property ưu tiên hơn environment variable. Nếu property tồn tại nhưng rỗng, nó vẫn được ưu tiên; nếu muốn coi chuỗi rỗng là không cấu hình, cần kiểm tra `isBlank()` rõ ràng.

### 10.1. Đừng để precedence ngầm

Một ứng dụng có thể nhận cùng một key từ nhiều nguồn:

~~~text
APP_PORT=9000
-Dapp.port=8080
--port=7000
~~~

Nếu không định nghĩa precedence, người vận hành khó biết service thực sự lắng nghe ở port nào. Hãy ghi thứ tự ưu tiên, log giá trị hiệu lực ở mức an toàn, validate sau khi resolve và tránh log secret.

### 10.2. Resolve một lần hay đọc mỗi lần?

Có hai cách:

- **Startup snapshot:** đọc cấu hình lúc startup, parse thành object immutable và dùng trong suốt vòng đời service.
- **Dynamic lookup:** đọc property hoặc config service mỗi lần dùng để hỗ trợ thay đổi runtime.

Startup snapshot dễ reasoning và tránh global mutable state. Dynamic lookup chỉ nên dùng khi ứng dụng có hợp đồng reload rõ ràng, synchronization và validation khi cập nhật.

Nhiều thư viện đọc system property một lần trong static initializer hoặc khi tạo singleton. Gọi `System.setProperty()` sau thời điểm đó không tự cấu hình lại thư viện.

## 11. Biến môi trường dành cho JVM launcher

Một số environment variables được launcher hoặc JVM sử dụng để nhận tùy chọn khởi động. Chúng khác với application variables như `APP_MODE`.

### 11.1. JAVA_TOOL_OPTIONS

`JAVA_TOOL_OPTIONS` cho phép đưa một số JVM options vào khi VM được khởi tạo, hữu ích trong môi trường khó sửa command line trực tiếp:

~~~bash
export JAVA_TOOL_OPTIONS="-Dapp.mode=prod -Xms512m -Xmx2g"
java -jar service.jar
~~~

Nội dung được JVM/launcher xử lý theo quy tắc implementation. Nó có thể ảnh hưởng nhiều Java process được khởi chạy từ environment đó; cần cẩn thận với công cụ, agent và process con.

### 11.2. JDK_JAVA_OPTIONS

Từ JDK 9, launcher hỗ trợ `JDK_JAVA_OPTIONS` để prepend options vào command line của Java launcher. Launcher có thể in thông báo rằng biến này đang được sử dụng.

~~~bash
export JDK_JAVA_OPTIONS="-Dapp.mode=prod"
java -jar service.jar
~~~

Đây là biến dành cho Java launcher, không phải một application system property có tên `JDK_JAVA_OPTIONS`.

### 11.3. _JAVA_OPTIONS

`_JAVA_OPTIONS` được một số HotSpot distribution hỗ trợ như cơ chế truyền options, nhưng không phải giao diện portable của Java SE. Không nên dựa vào nó nếu triển khai trên nhiều vendor/JVM mà không xác minh hỗ trợ.

### 11.4. Ưu tiên kiểm soát cấu hình startup

Các biến launcher có thể làm JVM nhận thêm options ngoài command line mà operator nhìn thấy. Khi debug cấu hình:

- Kiểm tra command line thực tế của process.
- Kiểm tra environment mà service manager/container cung cấp.
- Xem startup output để nhận biết options được inject.
- Dùng `jcmd <pid> VM.flags` và API runtime để xác minh cấu hình hiệu lực.

Không ghi secret vào biến launcher nếu giá trị có thể bị lộ qua process environment, diagnostic output hoặc log.

## 12. Runtime API để quan sát process và JVM

System properties và environment variables cung cấp cấu hình. Các API khác cho phép quan sát runtime:

~~~java
Runtime runtime = Runtime.getRuntime();

long maxHeap = runtime.maxMemory();
long totalHeap = runtime.totalMemory();
long freeHeap = runtime.freeMemory();

int processors = runtime.availableProcessors();
~~~

Các giá trị này có ý nghĩa:

- `maxMemory()`: giới hạn heap tối đa mà JVM có thể sử dụng theo cấu hình hiện tại.
- `totalMemory()`: dung lượng heap hiện được JVM giữ/commit theo API.
- `freeMemory()`: phần còn trống trong heap hiện được cấp cho JVM, không phải tổng bộ nhớ process còn trống.
- `availableProcessors()`: số processor mà JVM nhận biết có thể dùng; trong container-aware JDK, giá trị có thể phản ánh CPU limit.

Không nhầm các API này với system properties. `-Xmx` là JVM option; `Runtime.maxMemory()` là cách quan sát heap limit hiệu lực.

## 13. Security và dữ liệu nhạy cảm

System properties và environment variables đều có thể chứa dữ liệu nhạy cảm. Cả hai có thể bị lộ qua log startup, process inspection với quyền phù hợp, crash report, support bundle, child process environment hoặc monitoring agent.

Không log toàn bộ `System.getProperties()` hoặc `System.getenv()` trong production. Chỉ log key an toàn và giá trị đã được lọc.

### 13.1. Tránh secret trong command line

Trên một số OS, command line process có thể được xem bởi user hoặc công cụ có quyền phù hợp. Truyền password bằng `-Ddb.password=...` có thể làm secret xuất hiện trong process command line hoặc diagnostic output.

Ưu tiên secret manager, file secret có quyền truy cập phù hợp hoặc cơ chế credential của platform. Environment variable cũng không tự động an toàn; cần hiểu cách runtime/container lưu và hiển thị chúng.

### 13.2. SecurityManager và kiểm tra quyền

Các JDK cũ có thể áp dụng SecurityManager checks cho việc đọc system properties hoặc environment. SecurityManager đã bị deprecated for removal từ JDK 17 và bị loại bỏ khả năng bật như cơ chế bảo vệ từ JDK 24. Với ứng dụng hiện đại, không nên thiết kế sandbox mới dựa trên SecurityManager; hãy dùng OS/container isolation và cơ chế bảo mật được hỗ trợ.

Nếu phải duy trì ứng dụng chạy trên JDK cũ, đọc tài liệu đúng phiên bản vì một số API có thể ném `SecurityException` khi quyền truy cập bị hạn chế.

## 14. Ví dụ: resolve cấu hình service

Một ứng dụng có thể dùng environment cho deployment và system property để override trong một lần chạy:

~~~java
public record ServiceConfig(String mode, int port, Duration timeout) {
    static ServiceConfig load() {
        String mode = value("app.mode", "APP_MODE", "dev");
        int port = positiveInt(
            value("app.port", "APP_PORT", "8080"), "app.port"
        );
        Duration timeout = Duration.parse(
            value("app.timeout", "APP_TIMEOUT", "PT5S")
        );
        return new ServiceConfig(mode, port, timeout);
    }

    private static String value(
            String property,
            String environment,
            String defaultValue) {
        String fromProperty = System.getProperty(property);
        if (fromProperty != null) {
            return fromProperty;
        }
        String fromEnvironment = System.getenv(environment);
        if (fromEnvironment != null && !fromEnvironment.isBlank()) {
            return fromEnvironment;
        }
        return defaultValue;
    }

    private static int positiveInt(String raw, String key) {
        try {
            int value = Integer.parseInt(raw);
            if (value > 0) {
                return value;
            }
        } catch (NumberFormatException ignored) {
            // Báo lỗi thống nhất bên dưới.
        }
        throw new IllegalArgumentException(
            key + " must be a positive integer"
        );
    }
}
~~~

Khởi chạy:

~~~bash
APP_MODE=prod APP_PORT=9000 java -Dapp.port=8080 -jar service.jar
~~~

Với precedence trong ví dụ, kết quả là:

- `mode = prod` từ environment.
- `port = 8080` từ system property vì property ưu tiên.
- `timeout = PT5S` từ default.

Config được tạo thành record immutable ở startup. Nếu cần reload, hãy tạo config snapshot mới rồi publish theo cơ chế thread-safe thay vì thay từng property toàn cục trong lúc request đang chạy.

## 15. Ví dụ: truyền cấu hình cho process con

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java", "-Dworker.mode=scheduled", "-jar", "worker.jar"
);

builder.environment().put("WORKER_QUEUE", "reports");
builder.environment().put("WORKER_BATCH_SIZE", "200");

Process worker = builder.start();
~~~

Worker đọc:

~~~java
String mode = System.getProperty("worker.mode");
String queue = System.getenv("WORKER_QUEUE");
int batchSize = Integer.parseInt(
    System.getenv().getOrDefault("WORKER_BATCH_SIZE", "50")
);
~~~

Process cha không nhận lại các property hoặc environment changes của worker. Process con là một process độc lập, có runtime state và environment riêng.

## 16. Kiểm tra cấu hình thực tế khi service chạy

Khi ứng dụng nhận sai cấu hình, cần kiểm tra cả nguồn đầu vào và giá trị hiệu lực:

1. Kiểm tra lệnh khởi chạy, vị trí của `-D` và application arguments.
2. Kiểm tra environment từ shell, service manager hoặc container spec.
3. Kiểm tra các biến launcher như `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS`.
4. Kiểm tra code/framework có đọc property lúc startup hay mỗi lần dùng.
5. Xem giá trị sau precedence resolution.
6. Kiểm tra process con có nhận environment/arguments đúng không.

Một số lệnh hữu ích:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

Các lệnh và output phụ thuộc JDK. `VM.system_properties` có thể in giá trị nhạy cảm nếu ứng dụng lưu secret trong property; xử lý output cẩn thận.

Trong Java code, có thể log có chọn lọc:

~~~java
logger.info("Runtime mode: {}", config.mode());
logger.info("HTTP port: {}", config.port());
~~~

Không log password, token, private key hoặc toàn bộ environment.

## 17. Những lỗi cấu hình thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| `System.getProperty("APP_MODE")` trả null | Giá trị được đặt là environment variable | Dùng `System.getenv("APP_MODE")` |
| `System.getenv("app.mode")` trả null | Đặt system property bằng `-Dapp.mode` | Dùng `System.getProperty("app.mode")` |
| `-D...` không có hiệu lực | Đặt sau `-jar` hoặc tên main class | Đưa JVM option lên trước entry point |
| Thay property không làm thư viện đổi cấu hình | Thư viện đã đọc/cached property lúc startup | Dùng API reload chính thức hoặc khởi động lại |
| Thay environment của shell không ảnh hưởng process đang chạy | Process nhận environment khi được tạo | Restart process hoặc dùng config reload |
| Process con không nhận property của cha | System properties không tự kế thừa | Truyền `-D` trong ProcessBuilder command |
| Process con nhận biến không mong muốn | Environment được kế thừa mặc định | Kiểm soát `ProcessBuilder.environment()` |
| JVM option không xuất hiện trong properties | `-X`/`-XX` không phải system property | Dùng `jcmd`, Runtime hoặc management API |
| Giá trị boolean sai thành false | `Boolean.parseBoolean` coi mọi chuỗi khác true là false | Validate input rõ ràng |
| Cấu hình khác giữa Windows và Linux | Case sensitivity và shell syntax khác nhau | Chuẩn hóa tên và cách đặt biến |
| Secret xuất hiện trong log | Dump toàn bộ properties/environment | Allowlist key và redact dữ liệu nhạy cảm |

## 18. Checklist thiết kế cấu hình

- [ ] Định nghĩa tên key cho system property và environment variable.
- [ ] Ghi rõ nguồn nào có precedence cao hơn.
- [ ] Phân biệt JVM options với application arguments.
- [ ] Đặt `-D` trước `-jar` hoặc tên main class.
- [ ] Parse và validate kiểu, range, đơn vị của mọi giá trị.
- [ ] Quyết định cấu hình được đọc một lần lúc startup hay hỗ trợ reload.
- [ ] Nếu reload, publish một snapshot nhất quán và đồng bộ thread-safe.
- [ ] Không giả định process con tự nhận system properties của process cha.
- [ ] Kiểm soát environment mà ProcessBuilder truyền cho child.
- [ ] Không log toàn bộ properties/environment hoặc secret.
- [ ] Kiểm tra launcher-injected options trong production.
- [ ] Xác minh hành vi trên đúng JDK, OS và container runtime.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| System property và environment variable là một | Hai nguồn khác nhau, đọc bằng hai API khác nhau |
| `-Dapp.mode=prod` tạo environment variable | Nó tạo system property trong JVM được khởi chạy |
| `APP_MODE=prod` tự tạo system property | Java chỉ đọc nó qua `System.getenv`, trừ khi ứng dụng/framework tự map |
| `System.setProperty` sửa environment của OS | Nó chỉ thay đổi system properties trong JVM hiện tại |
| Java có `System.setenv` portable | Java SE không có API chuẩn để sửa environment process hiện tại |
| System property tự truyền sang process con | Cần truyền `-D` trong command của child |
| Environment variable thay đổi trong shell cập nhật process đang chạy | Process nhận environment tại thời điểm khởi chạy |
| `-Xmx` là system property | Đây là JVM option; dùng Runtime/management API để quan sát heap |
| Mọi property đều được thư viện đọc động | Nhiều thư viện cache giá trị ở startup hoặc class initialization |
| Thứ tự ưu tiên cấu hình do Java định nghĩa | Ứng dụng/framework phải định nghĩa precedence |
| Environment variable luôn phân biệt hoa thường | Hành vi phụ thuộc OS; thiết kế tên thống nhất để portable |

## Ghi nhớ

System property là cấu hình dạng chuỗi thuộc Java runtime của process hiện tại, đọc bằng `System.getProperty()` và có thể thay đổi bằng `System.setProperty()`. Environment variable đến từ môi trường OS/process, đọc bằng `System.getenv()`; Java SE không cung cấp setter portable cho environment của process hiện tại. Process con thường kế thừa environment khi được tạo, còn system properties của JVM cha không tự truyền sang child; hãy đặt `-D` trong command của process con nếu cần.

Phân biệt system properties với JVM options như `-Xmx`/`-XX` và application arguments sau `-jar`. Định nghĩa precedence rõ ràng giữa defaults, file, environment, system properties và command-line arguments; parse/validate giá trị và quyết định cấu hình startup hay reload. Kiểm tra launcher options và process environment khi debug. Không dump toàn bộ cấu hình hoặc để secret xuất hiện trong command line/log. Phạm vi cấu hình đúng giúp ứng dụng hoạt động nhất quán giữa local, service manager và container.
