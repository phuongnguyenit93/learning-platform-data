# Phân biệt biến môi trường và thuộc tính hệ thống của runtime

> **Chương:** Môi trường công cụ  
> **Phạm vi:** Cách cấu hình truyền từ shell vào tiến trình, cách Java/JVM và các runtime khác tiếp nhận hoặc tự quản lý thuộc tính, lý do hai lớp này không đồng nhất, và phương pháp kiểm tra một công cụ thực sự đã nhận cấu hình nào. Bài thuộc mô-đun môi trường shell, đường dẫn, quoting, PATH, process, tự động hóa và đối chiếu Bash/PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **environment variable** của process khác gì với **system property** do runtime như Java quản lý.
2. Phân biệt **shell variable**, **exported environment variable**, **CLI argument**, **runtime property**, **application setting** và **giá trị mặc định**.
3. Mô tả lúc nào một child process thừa hưởng environment, và vì sao một runtime property không tự động thành environment variable.
4. Dùng `System.getenv()` và `System.getProperty()` trong Java mà không nhầm hai namespace.
5. Hiểu `-Dkey=value` của Java launcher, `System.setProperty()` và giới hạn “thiết lập sau khi JVM đã khởi động”.
6. Phân biệt `PATH`, `JAVA_HOME`, `CLASSPATH`, tùy chọn `-cp` và property `java.class.path`.
7. Hiểu vì sao `user.dir` không thay thế `cd`, và vì sao sửa `java.class.path` khi đang chạy không tự tải lại classpath.
8. Đối chiếu mô hình Java với `os.environ`/`sys.path` của Python, `process.env` và `NODE_OPTIONS` của Node.js, `AppContext`/.NET và preference variables của PowerShell.
9. Xây dựng quy tắc precedence rõ ràng giữa CLI, environment, config file, runtime property và default **theo từng ứng dụng**.
10. Thử nghiệm bằng cấu hình giả, không ghi đè PATH, profile, Registry hay biến chứa secret.

**Điều kiện tiên quyết:** Biết cách chạy command trong shell, hiểu tham số và quoting, biến environment, `PATH`, process cha/con, stdout/stderr và mã thoát. Những ví dụ có nhãn `bash` dùng POSIX shell/Bash theo ghi chú; ví dụ `powershell` chạy trong Windows PowerShell 5.1 hoặc PowerShell 7 khi không nêu yêu cầu khác.

## 2. Định nghĩa: hai lớp cấu hình mang hai chủ sở hữu

### 2.1. Biến môi trường thuộc về process

**Environment variable** là mục tên–giá trị trong tập environment gắn với một tiến trình. Ví dụ:

~~~text
APP_STAGE=staging
JAVA_HOME=/opt/jdk-21
PATH=/usr/local/bin:/usr/bin
~~~

Shell có thể chuẩn bị các biến này trước khi gọi chương trình; OS/API truyền environment cho child process lúc tạo. Trong ứng dụng, nhiều ngôn ngữ có API để đọc và đôi khi sửa environment **của chính process**.

Ở Unix, biến shell **chưa export** không nhất thiết xuất hiện trong environment của child. Trên Windows, `cmd.exe set` hay PowerShell `$env:NAME` thường làm việc với environment của process shell, nhưng việc sửa **User/Machine persistent variables** là một thao tác khác.

### 2.2. Thuộc tính hệ thống của runtime là namespace do runtime quản lý

Ví dụ nổi bật là **Java system properties**: tập cặp khóa–giá trị string do JVM quản lý. Những property như:

~~~text
java.version
java.home
user.dir
file.separator
java.class.path
lesson.mode
~~~

có thể được truy cập bằng `System.getProperty("key")`. Một property tùy chỉnh có thể được thiết lập khi khởi động JVM qua `java -Dlesson.mode=test ...` hoặc trong code qua `System.setProperty()`.

Chúng **không phải** các mục mà shell tự export vào environment. OS không có một namespace chung tên “Java system properties” để tự truyền cho mọi process.

### 2.3. Ví dụ minh họa hai namespace

~~~text
Parent shell:
    environment: LESSON_MODE=from-env
          |
          | launch java -Dlesson.mode=from-property Example
          v
Child JVM process:
    OS environment:
        LESSON_MODE -> "from-env"

    JVM system properties:
        lesson.mode -> "from-property"
        java.version -> runtime version
        user.dir     -> runtime's startup working-directory setting
~~~

Đây là **hai tên khác nhau**, cố ý có giá trị khác nhau. Nếu một ứng dụng tự mapping `LESSON_MODE` sang property `lesson.mode` thì đó là **logic ứng dụng hoặc launcher**, không phải quy tắc tự động của shell/JVM.

### 2.4. Bảng so sánh nền tảng

| Tiêu chí | Environment variable | Java system property |
|---|---|---|
| Chủ quản lý chính | OS/process và runtime API tương ứng. | JVM trong process Java. |
| Ai cấp lúc khởi chạy? | Parent/launcher hoặc environment block đã chuẩn bị. | JVM defaults, `-D` và cơ chế cấu hình JVM. |
| Cách đọc điển hình | Java `System.getenv("NAME")`. | Java `System.getProperty("key")`. |
| Cách sửa thông dụng | Shell export/`set`@ hoặc API process environment. | `System.setProperty("key", "value")`. |
| Child process tự nhận? | Thường nhận bản sao theo launcher. | **Không tự động** nhận property tùy chỉnh. |
| Có tồn tại trước khi JVM chạy? | Có thể, do shell/parent chuẩn bị. | Namespace JVM chỉ có sau khi JVM khởi tạo. |
| Cú pháp đặt tên | Phụ thuộc OS/shell, thường dùng uppercase và underscore. | Java dùng string keys, thường lowercase có dấu chấm. |
| Thời gian hiệu lực | Process hiện tại và child được tạo sau. | Trong JVM; một số property chỉ được đọc khi init. |
| Giá trị thường gặp | String; OS có cách biểu diễn riêng. | Java `String` key và `String` value. |

**Điểm mấu chốt:** Cùng giá trị string không làm hai cơ chế tương đương. Phải biết **ai sở hữu**, **ai đọc**, **đọc lúc nào**, và **chỗ nào có tác dụng**.

## 3. Bốn đường truyền cấu hình thường bị gọi chung là “biến”

~~~text
1. Shell / OS environment
        APP_MODE=qa
               |
               v
2. Launcher / argv / command-line flags
        java -Dlesson.mode=ci -cp app.jar Main
               |
               v
3. Runtime property table (JVM)
        System.getProperty("lesson.mode")
               |
               v
4. Application config / fallback logic
        cliFlag ?? property ?? getenv ?? configFile ?? default
~~~

| Lớp | Ví dụ | Ai diễn giải? |
|---|---|---|
| Biến local của shell | `x=123` (Bash, chưa `export`). | Shell hiện tại. |
| Environment variable | `export APP_MODE=qa`. | Process nhận environment. |
| Command-line option | `--mode prod`. | CLI parser của chương trình. |
| Java launcher option | `-Dlesson.mode=qa`. | Java launcher/JVM. |
| Runtime property | `System.getProperty("lesson.mode")`. | JVM và code Java. |
| Config file | `application.properties` hoặc JSON. | Framework/ứng dụng đọc file. |
| Runtime default | `java.version`, `file.separator`. | JVM khởi tạo theo runtime/hệ thống. |
| App default | Không khai báo thì dùng `dev`. | Logic app do nhóm phát triển quy định. |

**Không có precedence toàn cục** nói rằng mọi ứng dụng đều chọn CLI trước property, property trước environment. Ví dụ trên chỉ là **một chính sách minh họa**; ứng dụng thực tế có thể dùng thứ tự khác hoặc không hỗ trợ một số nguồn.

### 3.1. Environment và CLI có thể cùng tham gia một tùy chọn

Một CLI có thể đọc `APP_MODE` từ environment nếu không có `--mode`; framework khác có thể ưu tiên config file hoặc remote config. Cần đọc **tài liệu ứng dụng** và kiểm thử chính sách ưu tiên thay vì đoán theo cách viết tên biến.

### 3.2. Đầu vào giống nhau nhưng điểm đọc khác nhau

`JAVA_HOME` thường được script launcher hoặc build tool đọc **trước khi JVM được chạy** để quyết định executable. Ngược lại `System.getProperty("java.home")` được đọc **từ trong JVM đã chạy** và phản ánh runtime được khởi động. Chúng có thể khác nhau, hoặc một trong hai không tồn tại theo toolchain.

### 3.3. Phạm vi không giống tính bền vững

Không nên đồng nhất “runtime property” với “cấu hình tạm thời” và “environment variable” với “cấu hình hệ thống lâu dài”. Cả hai thường chỉ có hiệu lực trong một process:

- `export APP_MODE=qa` thay environment của shell và các child tương lai; không ghi User/Machine Registry hay sửa profile.
- `System.setProperty` thay JVM properties của **process Java đang chạy**; không tự tạo file config.
- Biến environment **persistent** là cấu hình được launcher/OS quản lý để tạo environment cho các phiên tương lai, không phải mọi biến environment đều persistent.

## 4. Trong POSIX shell và Bash: local variable khác exported environment

### 4.1. Một biến shell không mặc định được truyền cho child

~~~sh
(
    LP_TOOL_LOCAL_DEMO_2026='only-this-shell'
    printf 'parent shell: %s\n' "$LP_TOOL_LOCAL_DEMO_2026"
    sh -c 'printf "child shell: <%s>\n" "${LP_TOOL_LOCAL_DEMO_2026-unset}"'
)
~~~

Trong môi trường thử nghiệm bình thường và với tên demo chưa tồn tại trong environment của parent, kết quả:

~~~text
parent shell: only-this-shell
child shell: <unset>
~~~

Biến được tạo trong subshell `(...)` để không còn trong shell cha sau lab. Child `sh` nhận environment chứ không tự nhìn thấy mọi shell variable của parent.

### 4.2. export biến để truyền cho process con

~~~sh
(
    LP_TOOL_STAGE_DEMO_2026='from-shell'
    export LP_TOOL_STAGE_DEMO_2026
    sh -c 'printf "child env: <%s>\n" "${LP_TOOL_STAGE_DEMO_2026-unset}"'
)
~~~

Kết quả điển hình:

~~~text
child env: <from-shell>
~~~

`export` đánh dấu tên biến để đưa vào environment của những process được tạo sau đó. Nó **không** tạo Java system property `lesson.stage` chỉ vì biến có nội dung “from-shell”.

### 4.3. Truyền một biến chỉ cho một command

~~~sh
LP_TOOL_STAGE_DEMO_2026='one-command-only' \
    sh -c 'printf "received=%s\n" "$LP_TOOL_STAGE_DEMO_2026"'
~~~

Đây là mẫu environment assignment gắn với command (POSIX shell), thích hợp cho CI và lab khi chỉ một child cần cấu hình. Nếu command chạy thông qua một wrapper phức tạp, cần biết wrapper có tự ghi đè biến hay không.

**Đừng dùng:** `export PATH=...` để thử bài, vì sửa PATH có thể khiến chính shell không tìm được công cụ tiếp theo. Tương tự, đừng `printenv` toàn bộ trong log chia sẻ nếu environment có token.

### 4.4. Process con không cập nhật environment của process cha

~~~sh
(
    LP_TOOL_STAGE_DEMO_2026='before'
    export LP_TOOL_STAGE_DEMO_2026
    sh -c 'LP_TOOL_STAGE_DEMO_2026=inside-child; export LP_TOOL_STAGE_DEMO_2026'
    printf 'parent-after=%s\n' "$LP_TOOL_STAGE_DEMO_2026"
)
~~~

Kết quả:

~~~text
parent-after=before
~~~

Mỗi process có environment riêng. Sau khi `sh -c` kết thúc, shell ngoài không tự nhận giá trị `inside-child`. Muốn truyền dữ liệu về parent, cần một kênh giao tiếp có chủ đích như stdout, pipe hoặc file, không thể trông chờ `export` của child.

## 5. Trên Windows và PowerShell: environment của phiên khác cấu hình persistent

### 5.1. Cách đặt và đọc environment variable

Trong PowerShell:

~~~powershell
$env:LP_TOOL_STAGE_DEMO_2026 = 'from-powershell'
Write-Output $env:LP_TOOL_STAGE_DEMO_2026
~~~

Đây là thay đổi environment **của process PowerShell hiện tại**, không phải Java property hay biến persistent User/Machine. Process con tạo sau đó thường được thừa hưởng giá trị này.

### 5.2. Lưu ý quan trọng về scope PowerShell

Khác với biến PowerShell thông thường, thay đổi `$env:NAME` trong một script block `& { ... }` vẫn thay **environment của process**, không được khôi phục tự động chỉ vì khối code kết thúc. Ví dụ này cần **khôi phục thủ công** nếu được chạy trong terminal thật:

~~~powershell
& {
    $name = 'LP_TOOL_STAGE_DEMO_2026'
    $path = 'Env:\LP_TOOL_STAGE_DEMO_2026'
    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip this exercise'
    }

    try {
        $env:LP_TOOL_STAGE_DEMO_2026 = 'from-powershell'
        Write-Output ('env={0}' -f $env:LP_TOOL_STAGE_DEMO_2026)
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path
        }
    }
}
~~~

Ở đây việc **kiểm tra va chạm** và `finally` giúp không làm thay đổi một biến có sẵn của người dùng.

### 5.3. CMD set và setx khác phạm vi

| Cú pháp CMD | Tác động thường gặp |
|---|---|
| `set "LP_TOOL_STAGE_DEMO_2026=qa"` | Environment của process CMD hiện tại. |
| `set "LP_TOOL_STAGE_DEMO_2026="` | Xóa biến khỏi environment CMD. |
| `setlocal` / `endlocal` trong batch | Khoanh vùng rồi khôi phục các thay đổi environment. |
| `setx NAME value` | Lưu cấu hình persistent cho các process tương lai, không cập nhật CMD đang chạy. |

`setx` **không phải lệnh thông dụng để xóa** một biến persistent, và không nên dùng để sửa PATH bừa bãi. Lab của bài này không thao tác User/Machine Registry.

### 5.4. User/Machine persistent vẫn không phải Java property

Trên Windows có những vị trí cấu hình biến môi trường thuộc User/Machine. Launcher có thể xây environment cho process mới dựa vào chúng. Dù vậy, JVM chỉ nhìn thấy **environment mà process Java thực nhận**, và không tự lấy một giá trị tên `lesson.mode` trong Registry để tạo thành `System.getProperty("lesson.mode")`.

### 5.5. Hỏi đúng process và scope

Khi một IDE mở từ Start Menu, một CMD mới mở từ Explorer và một shell chạy trong CI cho ba kết quả khác nhau, có thể chúng đã được khởi chạy từ **các environment khác nhau**. Đừng dùng `echo %JAVA_HOME%` trong một CMD để kết luận `JAVA_HOME` của daemon/IDE/Java process đang chạy chắc chắn giống hệt.

## 6. Java system properties: đọc và thiết lập bằng đúng API

### 6.1. Ba phương thức quan trọng

~~~java
String envValue = System.getenv("LP_TOOL_STAGE_DEMO_2026");
String propertyValue = System.getProperty("lesson.stage");

System.setProperty("lesson.stage", "changed-at-runtime");
~~~

| API | Đọc / ghi | Nguồn dữ liệu |
|---|---|---|
| `System.getenv("NAME")` | Đọc environment được cung cấp cho JVM process. | OS/process environment. |
| `System.getenv()` | Đọc map environment. | OS/process environment; map trả về không được sửa tùy ý. |
| `System.getProperty("key")` | Đọc một Java system property, `null` nếu không tồn tại. | Namespace properties của JVM. |
| `System.getProperties()` | Truy cập bảng Java properties. | Có thể chứa cấu hình/đường dẫn nhạy cảm. |
| `System.setProperty("key", "value")` | Đặt property trong JVM đang chạy. | Chỉ namespace JVM hiện tại. |
| `System.clearProperty("key")` | Xóa property trong JVM đang chạy. | Không xóa environment variable. |

`System.getenv()` trả về map chỉ đọc; nếu cần thay đổi environment của **child process** chuẩn bị khởi chạy từ Java, hãy dùng `ProcessBuilder.environment()`, không cố sửa map của `System.getenv()`.

### 6.2. -Dkey=value là tùy chọn JVM, không phải biến environment

~~~text
java -Dlesson.stage=from-property Main
     ^^^^^^^^^^^^^^^^^^^^^^^^^^^
      launcher/JVM option
~~~

Đặt `-D` **trước tên main class hoặc `-jar`** để Java launcher diễn giải nó là VM option. Ví dụ:

~~~sh
java -Dlesson.stage=dev -cp classes ExampleMain
~~~

Ngược lại:

~~~sh
java -cp classes ExampleMain -Dlesson.stage=dev
~~~

Ở dòng thứ hai, `-Dlesson.stage=dev` thường là **application argument** được truyền cho `main(String[] args)`; nó không còn là tùy chọn JVM. Một application framework có thể tự parse nó, nhưng đó là **hành vi riêng của app**, không phải quy tắc Java launcher.

### 6.3. Property tùy chỉnh không cần được runtime biết trước

Các key như `lesson.stage`, `example.feature` có thể do chính ứng dụng định nghĩa. JVM không tự biết chúng mang nghĩa gì; chỉ đoạn code/framework chủ động gọi `System.getProperty(...)` mới sử dụng chúng.

### 6.4. Missing khác empty string

~~~java
String a = System.getProperty("lesson.absent"); // thường null
String b = System.getProperty("lesson.empty");  // "" nếu -Dlesson.empty=
~~~

`null` nghĩa là **không có property**; `""` nghĩa là property tồn tại với giá trị độ dài 0. Với environment variables, cách tạo biến rỗng trên Windows còn phụ thuộc công cụ/API và phiên bản, nên không suy từ một phép in giá trị rỗng rằng khóa chắc chắn hiện diện.

### 6.5. Không dump toàn bộ properties/environment vào log

`System.getProperties()` có thể chứa đường dẫn nội bộ, user name, proxy settings hoặc thông tin do ứng dụng đưa vào; `System.getenv()` có thể chứa secret. Khi debug, chỉ đọc **những key đã biết và không nhạy cảm**, hoặc ghi nhãn `present/missing` và nguồn config thay vì in nguyên giá trị.

## 7. Ví dụ Java có thể chạy: cùng một process, hai nguồn cấu hình

### 7.1. Chương trình kiểm tra environment và property

Trong **thư mục lab mới do bạn sở hữu**, tạo file `LessonConfigDemo.java` (không ghi đè file cùng tên đã tồn tại):

~~~java
public class LessonConfigDemo {
    private static String display(String value) {
        return value == null ? "(missing)" : "[" + value + "]";
    }

    public static void main(String[] args) {
        String envBefore = System.getenv("LP_TOOL_STAGE_DEMO_2026");
        String propBefore = System.getProperty("lesson.stage");

        System.out.println("env=" + display(envBefore));
        System.out.println("property=" + display(propBefore));

        System.setProperty("lesson.stage", "modified-in-jvm");

        System.out.println("property-after=" +
                display(System.getProperty("lesson.stage")));
        System.out.println("env-after=" +
                display(System.getenv("LP_TOOL_STAGE_DEMO_2026")));
    }
}
~~~

Đoạn code chỉ in giá trị **giả** của một key đã biết, không ghi file, không sửa system property chuẩn của JVM. Dòng `System.setProperty` không tự tạo environment variable.

### 7.2. Chạy với Java 11+ trong POSIX shell

Java 11+ hỗ trợ **source-file launch mode**:

~~~sh
LP_TOOL_STAGE_DEMO_2026='from-env' \
    java -Dlesson.stage=from-property LessonConfigDemo.java
~~~

Kết quả dự kiến:

~~~text
env=[from-env]
property=[from-property]
property-after=[modified-in-jvm]
env-after=[from-env]
~~~

Ở đây `LP_TOOL_STAGE_DEMO_2026=...` do shell cấp cho **process Java**, còn `-Dlesson.stage=...` được JVM xử lý thành **system property**. Sau khi thay property trong JVM, environment không đổi.

### 7.3. Chạy bằng PowerShell

Để không làm mất cấu hình sẵn có trong terminal, ví dụ chỉ chạy khi biến thử nghiệm chưa tồn tại:

~~~powershell
& {
    $path = 'Env:\LP_TOOL_STAGE_DEMO_2026'
    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip'
    }

    try {
        $env:LP_TOOL_STAGE_DEMO_2026 = 'from-env'
        & java -Dlesson.stage=from-property .\LessonConfigDemo.java
        if ($LASTEXITCODE -ne 0) {
            throw ('Java exited with code {0}' -f $LASTEXITCODE)
        }
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path
        }
    }
}
~~~

Cần có executable `java` từ JDK 11+ trong PATH; nếu không có, kiểm tra toolchain trước, không đổi PATH toàn máy chỉ để chạy lab.

### 7.4. Chạy khi chỉ có Java 8 hoặc môi trường không hỗ trợ source-file mode

Trong một thư mục lab, nếu có JDK với `javac`:

~~~sh
javac LessonConfigDemo.java
LP_TOOL_STAGE_DEMO_2026='from-env' \
    java -Dlesson.stage=from-property LessonConfigDemo
~~~

`javac` sẽ tạo `LessonConfigDemo.class` **trong thư mục thực hành**. Không chạy `javac` trong thư mục dự án thật chưa được phép, và không dùng `rm -rf` để dọn bừa bãi. Khi hoàn tất, chỉ xóa những file lab bạn đã tạo, sau khi kiểm tra đường dẫn chính xác.

### 7.5. Kết quả nào chứng minh hai namespace độc lập?

- `env` và `property` lần đầu đến từ **hai đầu vào khác nhau**, dù cùng process Java.
- `property-after` thay đổi sau `System.setProperty`.
- `env-after` không đổi vì ta **không sửa environment**.
- Khi process Java kết thúc, property đã set không tự xuất hiện trong shell đang gọi hoặc một JVM mới.

## 8. System.setProperty thay đổi bảng property, không phải mọi hành vi runtime

### 8.1. Property có thể được thay đổi lúc chạy, nhưng ai đang đọc nó?

~~~java
String initial = System.getProperty("lesson.stage");
System.setProperty("lesson.stage", "new");
String current = System.getProperty("lesson.stage");
~~~

Biến `current` nhận giá trị mới. Tuy nhiên một thư viện có thể **đã đọc và cache** property lúc khởi tạo, nên hành vi thư viện vẫn dùng giá trị cũ. Bởi vậy, cần phân biệt:

1. Bảng property hiện tại cho biết gì?
2. Một thành phần có **đọc lại property** mỗi lần gọi không?
3. Một thành phần chỉ đọc property trong **static initializer/constructor/startup**?
4. Property đó có được Java runtime ghi nhận như **tùy chọn khởi động** không?

### 8.2. Không thay working directory bằng cách sửa user.dir

`System.getProperty("user.dir")` thường phản ánh working directory liên quan thời điểm khởi động JVM. Thử:

~~~java
System.setProperty("user.dir", "/another/directory");
~~~

**Không tương đương** với `cd /another/directory` hoặc gọi API hệ điều hành đổi current directory. Một số thư viện/đường xử lý tương đối có thể tham khảo property này, thành phần khác lại dùng working directory thực hoặc cache path; kết quả có thể không nhất quán.

Nếu cần khởi động một JVM ở thư mục khác, cấu hình **working directory của process trước khi khởi chạy** (shell `cd` trong subshell hoặc `ProcessBuilder.directory()`), thay vì sửa `user.dir` giữa chừng.

### 8.3. Không thay JVM classpath bằng cách sửa java.class.path

~~~java
System.setProperty("java.class.path", "/another/classes");
~~~

Giá trị property được nhìn thấy trong bảng có thể đổi, nhưng **không tự cập nhật class loaders hoặc classpath mà launcher đã dùng**. Nếu cần classpath mới:

- Thiết lập `-cp`/`--class-path` khi launch.
- Dùng class loader/module loading được thiết kế cho trường hợp dynamic loading.
- Khởi chạy một process Java mới với cấu hình đúng.

### 8.4. file.encoding là ví dụ property dễ bị hiểu sai

Property `file.encoding` có liên hệ tới default charset ở những JDK nhưng không phải “công tắc” bảo đảm đổi toàn bộ encoder/decoder trong JVM đang chạy:

- Nhiều API đã đọc/cache default charset hoặc có encoding riêng.
- Từ **Java 18**, JEP 400 đặt UTF-8 làm default charset chuẩn cho phần lớn môi trường JDK hiện đại, với cơ chế tương thích có điều kiện.
- Dữ liệu byte-exact nên dùng encoding **rõ ràng** tại biên I/O.

Không dùng `System.setProperty("file.encoding", "...")` như giải pháp sửa mojibake runtime. Hãy nêu UTF-8 rõ tại `InputStreamReader`/`OutputStreamWriter` hoặc API tương đương.

### 8.5. Không coi mọi property là public API có thể override

Một số property chuẩn phản ánh nội bộ runtime và được tài liệu quy định chỉ đọc/khởi tạo ở startup; những key khác là cấu hình ứng dụng. **Có thể gọi `System.setProperty()` không có nghĩa thay đổi có hiệu quả hoặc được runtime hỗ trợ**.

### 8.6. Thay property đồng thời trong nhiều thread

Bảng system properties là **trạng thái chung trong một JVM**, không phải biến local của thread. Một thread/test đổi `lesson.stage` có thể ảnh hưởng thread/test khác đọc cùng key. Không dùng `System.setProperty` để lưu một request ID hay trạng thái riêng từng người dùng của server nhiều luồng.

Đối với unit test thật sự cần sửa một property, nên lưu **presence và giá trị cũ**, thay trong `try` và khôi phục trong `finally`, đồng thời bảo đảm không chạy song song những test phụ thuộc cùng property.

## 9. PATH, JAVA_HOME, CLASSPATH và java.class.path là bốn thứ khác

### 9.1. PATH: shell/OS tìm executable

`PATH` chứa những thư mục mà shell/process launcher tìm chương trình. Khi gõ `java` hoặc `javac` không kèm path tuyệt đối, `PATH` thường tham gia vào việc tìm executable.

Trên Unix:

~~~sh
command -v java
command -v javac
~~~

Trên Windows CMD:

~~~bat
where.exe java
where.exe javac
~~~

Trong PowerShell:

~~~powershell
Get-Command java -All
Get-Command javac -All
~~~

Các lệnh này **tra command lookup**; chúng chưa chứng minh Java runtime thực tế có những system properties nào.

### 9.2. JAVA_HOME: convention của toolchain

`JAVA_HOME` thường được các build tool, IDE launcher hoặc script sử dụng để tìm JDK. Java launcher **không cần** `JAVA_HOME` để tự khởi chạy khi executable đã được chỉ định trực tiếp.

Không mặc định `JAVA_HOME` luôn bằng property `java.home` bên trong JVM: chúng thuộc **hai nguồn khác nhau** và có thể chỉ tới JDK/runtime image khác nhau.

### 9.3. CLASSPATH: environment convention được Java launcher hỗ trợ

`CLASSPATH` là environment variable có thể được Java launcher sử dụng làm classpath mặc định khi không được override bằng tùy chọn classpath. Nó **không phải** environment dùng để tìm executable `java`.

### 9.4. -cp / --class-path: tùy chọn launcher

~~~sh
java -cp './classes:./lib/*' com.example.Main
~~~

Trên Unix, đường phân cách các phần tử classpath thường là `:`; trên Windows thường là `;`. Dấu `*` trong classpath có hành vi **wildcard của Java launcher** ở các ngữ cảnh được hỗ trợ; việc shell mở rộng wildcard và quoting cũng cần được kiểm soát.

Ví dụ Windows:

~~~powershell
java -cp '.\classes;.\lib\*' com.example.Main
~~~

`-cp`/`--class-path` của Java launcher thường **override CLASSPATH environment** cho invocation đó. Property `java.class.path` phản ánh classpath được JVM khởi tạo, nhưng tự gán lại property sau startup không đổi class loader đang hoạt động.

### 9.5. java.home khác JAVA_HOME, java.class.path khác CLASSPATH

| Tên | Lớp | Cách đọc | Ý nghĩa |
|---|---|---|---|
| `PATH` | Environment | Shell / `System.getenv("PATH")` | Tìm executable. |
| `JAVA_HOME` | Environment | `System.getenv("JAVA_HOME")` | Convention JDK/toolchain. |
| `CLASSPATH` | Environment | `System.getenv("CLASSPATH")` | Default classpath của Java launcher trong điều kiện phù hợp. |
| `-cp` | CLI option | Java launcher | Chọn classpath khi JVM được khởi chạy. |
| `java.home` | JVM property | `System.getProperty("java.home")` | Java runtime home do JVM báo. |
| `java.class.path` | JVM property | `System.getProperty("java.class.path")` | Giá trị classpath property của JVM. |
| `user.dir` | JVM property | `System.getProperty("user.dir")` | Thuộc tính working-directory lúc khởi tạo theo runtime. |

**Mô hình đúng:** `PATH` giúp tìm **java executable** → Java launcher xử lý `-cp`/`CLASSPATH` → JVM khởi tạo **class loading state** và system properties → application code mới chạy.

## 10. Biến môi trường của Java launcher và build tools không đồng nghĩa -D

### 10.1. Những tên thường gây nhầm

| Tên | Loại | Ai xử lý và khi nào? |
|---|---|---|
| `JAVA_TOOL_OPTIONS` | Environment variable | Cơ chế JVM/JNI invocation có thể đọc để bổ sung VM options khi JVM được tạo. |
| `JDK_JAVA_OPTIONS` | Environment variable | Java launcher của các JDK hỗ trợ (từ JDK 9) đọc để bổ sung những tùy chọn hợp lệ. |
| `_JAVA_OPTIONS` | Environment variable không phải API portable chung | Một số JVM/VM implementation hỗ trợ; không dựa vào trên mọi vendor. |
| `JAVA_OPTS` | Convention của wrapper/script | **Không** phải tùy chọn môi trường mà mọi `java` executable tự đọc. |
| `MAVEN_OPTS` | Convention của Maven launcher/script | Thường cấu hình JVM chạy Maven, không nhất thiết JVM chạy chính ứng dụng. |
| `GRADLE_OPTS` | Convention của Gradle launcher | Cần phân biệt client VM, daemon VM, task VM theo Gradle version/config. |
| `NODE_OPTIONS` | Environment variable của Node.js | Node runtime dùng để cấu hình một số startup options. |

**Điểm bẫy:** Một **environment variable chứa văn bản trông như JVM flags** không tự biến thành system property. Phải có **launcher, JVM hoặc wrapper** thực sự đọc và chuyển các flags ấy vào JVM khi khởi tạo.

### 10.2. JAVA_TOOL_OPTIONS ví dụ

~~~sh
JAVA_TOOL_OPTIONS='-Dlesson.source=tool-env' \
    java -version
~~~

Với JVM hỗ trợ, VM có thể nhận property `lesson.source` dù command line không trực tiếp ghi `-Dlesson.source=...`. Thông báo như “Picked up JAVA_TOOL_OPTIONS” có thể được in ra **stderr**; việc dùng environment này có thể ảnh hưởng những JVM khác được khởi chạy từ cùng parent.

**Không làm thí nghiệm với secret**: argument values có thể xuất hiện trong diagnostic output, crash report hay process inspection.

### 10.3. JDK_JAVA_OPTIONS và hạn chế launcher

`JDK_JAVA_OPTIONS` được Java launcher hỗ trợ ở các JDK hiện đại; nó không được dùng tùy ý để đặt mọi kiểu command line, đặc biệt những lựa chọn chỉ main class, nguồn thực thi hoặc kết thúc option processing có thể bị launcher từ chối.

Ví dụ:

~~~sh
JDK_JAVA_OPTIONS='-Dlesson.source=jdk-launcher' \
    java -version
~~~

Không suy từ ví dụ này rằng nó hoạt động như `-jar` hoặc cho phép thay classpath/main class tùy ý; tham khảo tài liệu Java launcher **đúng phiên bản**.

### 10.4. Không có precedence chung cho mọi tổ hợp launcher flags

Khi đồng thời có:

~~~text
JAVA_TOOL_OPTIONS = -Dlesson.mode=from-tool
JDK_JAVA_OPTIONS  = -Dlesson.mode=from-jdk
command line     = -Dlesson.mode=from-cli
application      = System.setProperty("lesson.mode", "from-code")
~~~

giá trị cuối tùy **thứ tự xử lý options của launcher/JVM**, vendor, và việc application có sửa property khi chạy hay không. Không đoán rằng thứ tự trong bảng trên luôn áp dụng cho mọi JDK.

Để debug, giảm bài toán thành **một nguồn mỗi lần**, ghi nhận câu lệnh, Java version và JVM đang chạy; sau đó mới kiểm thử tổ hợp có xung đột.

### 10.5. Build tool có thể tạo nhiều JVM riêng

Một invocation Maven/Gradle có thể tạo client VM, daemon VM, test worker VM và JVM của ứng dụng. Property đặt ở **process build tool** chưa chắc tự xuất hiện trong **test/application JVM**.

Ví dụ:

~~~text
shell env
    |
    +-- build-tool JVM
             |
             +-- test worker JVM
             |
             +-- application JVM
~~~

Nếu cần cấu hình `-Dlesson.mode` cho test JVM, phải dùng API/config của build tool để chuyển **system property của test process** tương ứng. Không suy rằng `mvn -D...` hoặc `gradle -D...` luôn đặt đúng property trong mọi JVM con.

## 11. Child process: environment thường được truyền, property thì không tự đi theo

### 11.1. Java ProcessBuilder có environment riêng cho child

~~~java
import java.util.Map;

class ChildSetupExample {
    void prepare() {
        ProcessBuilder pb = new ProcessBuilder(
            "java",
            "-Dlesson.mode=from-child-argv",
            "-version"
        );

        Map<String, String> env = pb.environment();
        env.put("LP_TOOL_STAGE_DEMO_2026", "from-child-env");
        env.remove("LP_TOOL_UNUSED_DEMO_2026");

        // Không gọi pb.start() trong ví dụ lý thuyết này.
        // Các thay đổi chỉ chuẩn bị environment cho child.
    }
}
~~~

`pb.environment()` trả môi trường sẽ được cấp cho **child được tạo bởi ProcessBuilder này**. Gọi `put` và `remove` không tự sửa map `System.getenv()` của JVM cha hoặc environment shell đã khởi chạy JVM.

`ProcessBuilder.command(...)` nhận **từng argv element riêng**, không phải một shell command string tự mở rộng `$VAR`, pipes, wildcard hoặc quoting. Điều này giúp giảm lỗi shell injection nếu sử dụng đúng API.

### 11.2. System.setProperty không tạo environment cho child

~~~java
System.setProperty("lesson.mode", "parent-value");

ProcessBuilder pb = new ProcessBuilder("java", "-version");
// JVM con không tự có property lesson.mode=parent-value.
~~~

Muốn JVM con nhận property đó, parent cần truyền một kênh **có chủ đích** như `-Dlesson.mode=parent-value` trên argv, environment được launcher child hiểu, hoặc config file phù hợp.

### 11.3. Điều kiện ngoại lệ: environment có launcher options

Nếu JVM cha thừa hưởng `JAVA_TOOL_OPTIONS` và tạo JVM con với environment vẫn chứa nó, JVM con **có thể** đọc environment này và khởi tạo properties tương ứng. Đó là kết quả của **cơ chế JVM launcher đọc environment**, không phải do `System.setProperty` tự được serialize sang child.

### 11.4. Đổi property hoặc environment khi child đã chạy không cập nhật child

~~~text
JVM A:
  env: APP_MODE=blue
  property: lesson.mode=blue
  |
  +--> start JVM B
             env copy: APP_MODE=blue
             property: configured by B's launcher/defaults

Sau khi B đã chạy:
  A đổi property sang red --> B không tự nhận.
  A đổi env sang red      --> B không tự nhận.
~~~

Nếu cần thay đổi cấu hình của **process đang chạy**, dùng cơ chế dynamic config mà ứng dụng đó chủ động cung cấp (API, IPC, reload, signal), không trông chờ việc sửa environment/property ở parent.

### 11.5. Lệnh shell đã chạy không thể bị “tác động ngược”

Chạy một Java program thay đổi `System.setProperty` rồi thoát không làm shell ngoài có biến mới. Java có thể in một đề xuất config lên stdout; shell phải **chủ động** parse và áp dụng nếu đó là workflow đã thiết kế, nhưng tuyệt đối không thực thi text không tin cậy từ stdout thành shell code.

## 12. Precedence và thời điểm đọc: chính sách do ứng dụng quyết định

### 12.1. Một chính sách mẫu, không phải tiêu chuẩn chung

Giả sử ứng dụng nội bộ có bốn nguồn theo thứ tự ưu tiên đã công bố:

~~~text
1. --mode=<value>           (CLI argument)
2. -Dlesson.mode=<value>    (JVM property)
3. LP_TOOL_STAGE_DEMO_2026  (environment variable)
4. "dev"                    (default)
~~~

Trong Java, mô hình lựa chọn có thể viết:

~~~java
static String chooseMode(String cliMode) {
    if (cliMode != null) {
        return cliMode;
    }
    String prop = System.getProperty("lesson.mode");
    if (prop != null) {
        return prop;
    }
    String env = System.getenv("LP_TOOL_STAGE_DEMO_2026");
    if (env != null) {
        return env;
    }
    return "dev";
}
~~~

Giá trị `""` **khác `null`**: ví dụ trên cố ý không bỏ qua chuỗi rỗng. Ứng dụng nên validate giá trị sau khi chọn nguồn, ví dụ chỉ cho phép `dev`, `test`, `prod`. Nếu muốn coi empty là missing, phải ghi quy tắc đó **tường minh**.

### 12.2. “Nguồn nào thắng?” chỉ trả lời được sau khi xác định hợp đồng

| Tình huống | Kết quả theo *chính sách mẫu* |
|---|---|
| Không có CLI, property, env | `dev`. |
| Chỉ env = `test` | `test`. |
| Env = `test`, property = `prod` | `prod`. |
| Env = `test`, property = `prod`, CLI = `dev` | `dev`. |
| Env = `test`, property = `""` | Chọn empty rồi bị validation từ chối. |

Thứ tự này **không áp dụng mặc định** cho Spring Boot, Gradle, Maven, .NET Configuration, Node frameworks hoặc các CLI khác. Mỗi công cụ có tài liệu property sources và precedence riêng.

### 12.3. Cần báo cả nguồn và giá trị sau chuẩn hóa

Đối với debug:

~~~text
effective mode: prod
source: CLI
validation: PASS
~~~

Khi cấu hình liên quan secret, chỉ ghi **source**, trạng thái `present/missing` và validation status — không log token thực. Lưu ý các nguồn có thể bị ghi đè sau lúc startup nếu ứng dụng hỗ trợ reload.

### 12.4. Đọc một lần hay đọc mỗi lần gọi?

Một `ConfigService` có thể cache effective mode ở startup; sau đó thay `System.setProperty` không ảnh hưởng cho đến khi app reload. Ngược lại, code gọi `System.getProperty` mỗi request có thể thấy giá trị mới — nhưng đồng bộ thread và tính nhất quán cần được quản lý.

Chọn thiết kế **immutable startup config** hay **dynamic config** rõ ràng, đừng để mỗi lớp tự lấy nguồn vào thời điểm khác nhau dẫn tới cấu hình mâu thuẫn.

## 13. Python: os.environ khác sys.path và interpreter options

### 13.1. Python không có bảng system properties giống Java

Python có nhiều cơ chế: environment qua `os.environ`, cấu hình lúc khởi động thông dịch viên, đường dẫn tìm module `sys.path` và các module/đối tượng cấu hình riêng. **Không có một API chung tương đương trực tiếp với bảng Java `System.getProperties()`**.

~~~python
import os
import sys

print("env:", os.environ.get("LP_TOOL_STAGE_DEMO_2026"))
print("python-version:", sys.version_info[:3])
print("module-search-entries:", len(sys.path))
~~~

Nếu env demo không có, `os.environ.get()` trả `None`. `sys.version_info` là thông tin runtime, còn `sys.path` là cấu hình tìm module **đang được interpreter sử dụng**; cả hai không phải environment variable.

### 13.2. PYTHONPATH là input, sys.path là trạng thái runtime

~~~text
Parent shell:
    PYTHONPATH=/some/modules
           |
           v
Python interpreter startup:
    xây dựng sys.path từ nhiều nguồn:
    script directory, environment/input, stdlib, site-packages, ...
           |
           v
import foo   --> tra cứu module theo sys.path và import machinery
~~~

Đặt `PYTHONPATH` trước khi chạy Python có thể ảnh hưởng `sys.path` khi interpreter khởi động. Nhưng trong một process Python đã khởi chạy, chỉ viết:

~~~python
os.environ["PYTHONPATH"] = "/another/modules"
~~~

**không có nghĩa** interpreter sẽ tự xây lại toàn bộ `sys.path` tức thì. Nếu cần sửa module lookup lúc chạy, dùng API cấu hình import path với ý thức về rủi ro module shadowing; cách tốt hơn với ứng dụng production là packaging/virtual environment đúng chuẩn.

### 13.3. Environment khởi động và runtime flags

Một số biến như `PYTHONUTF8`, `PYTHONIOENCODING` ảnh hưởng cấu hình của Python khi interpreter **khởi động**. Cờ `-X utf8` (trên những Python phiên bản hỗ trợ) có thể cấu hình chế độ UTF-8:

~~~sh
PYTHONUTF8=1 python3 -c 'import sys; print(sys.flags.utf8_mode)'
~~~

Không đổi `PYTHONUTF8` trong `os.environ` rồi mặc định mọi encoding/IO object đã tạo sẽ tự cập nhật. Kiểm tra behavior theo **Python version**, vì startup flags và default encoding đã có thay đổi giữa các thế hệ Python.

### 13.4. os.environ có thể sửa environment của chính process

~~~python
import os

os.environ["LP_TOOL_STAGE_DEMO_2026"] = "from-python"
print(os.getenv("LP_TOOL_STAGE_DEMO_2026"))
~~~

Giá trị sẽ được thấy qua mapping environment của process Python và thường được child tạo **sau đó** kế thừa. Nó không sửa environment của shell cha. Nếu chỉ cần cấp env cho child, truyền một dictionary `env=...` vào `subprocess.run` thay vì đổi global process state.

### 13.5. sys.path khác PATH

`PATH` (OS environment) giúp tìm executable `python`; `sys.path` (Python runtime) dùng để tìm module khi `import`. Hai chữ “path” chỉ **hai bài toán khác nhau**. `PYTHONPATH` là environment input ảnh hưởng cơ chế import, không thay thế `PATH` tìm executable.

## 14. Node.js: process.env khác startup flags và thông tin runtime

### 14.1. process.env là environment của Node process

~~~javascript
console.log(process.env.LP_TOOL_STAGE_DEMO_2026 ?? "(missing)");
console.log(process.version);
console.log(process.cwd());
~~~

- `process.env` cung cấp các environment variables mà Node process nhìn thấy.
- `process.version` là phiên bản Node runtime.
- `process.cwd()` trả current working directory thực tế của process, không phải một Java property.

Node không có một bảng system properties chuẩn tương đương Java `System.getProperty`. Các flag/setting được biểu diễn qua launcher arguments, `process.execArgv`, môi trường và API riêng.

### 14.2. NODE_OPTIONS là environment được Node đọc ở startup

Ví dụ một invocation đơn giản:

~~~sh
NODE_OPTIONS='--max-old-space-size=512' node -e 'console.log(process.version)'
~~~

`NODE_OPTIONS` không phải một string property mà code Node tự tạo sau khi chạy. Node launcher/runtime phân tích những **options được cho phép** khi khởi động. Một số cờ bị hạn chế, và thứ tự ưu tiên khi trùng với cờ trực tiếp tùy quy tắc Node cụ thể.

Nếu trong Node code đang chạy viết:

~~~javascript
process.env.NODE_OPTIONS = "--max-old-space-size=512";
~~~

thì **không tự đặt lại heap limit của runtime hiện tại**. Nhưng một Node child được khởi chạy sau đó với environment kế thừa có thể đọc giá trị startup đó nếu nó phù hợp.

### 14.3. Thay process.env có phạm vi process

~~~javascript
const oldValue = process.env.LP_TOOL_STAGE_DEMO_2026;
const existed = Object.prototype.hasOwnProperty.call(
  process.env, "LP_TOOL_STAGE_DEMO_2026"
);

try {
  process.env.LP_TOOL_STAGE_DEMO_2026 = "from-node";
  console.log(process.env.LP_TOOL_STAGE_DEMO_2026);
} finally {
  if (existed) {
    process.env.LP_TOOL_STAGE_DEMO_2026 = oldValue;
  } else {
    delete process.env.LP_TOOL_STAGE_DEMO_2026;
  }
}
~~~

Đây là demo có khôi phục. Environment values là text; khi ứng dụng cần typed config (Boolean, integer, durations), phải parse/validate chứ không coi string `"false"` là Boolean false trong mọi ngữ cảnh.

### 14.4. Node process.cwd() có thể đổi bằng API riêng

`process.chdir(path)` là API đổi **current working directory của process** (nếu được hỗ trợ và thao tác thành công). Nó không tương đương với việc sửa một key string bất kỳ trong `process.env`. Đây là đối chiếu hữu ích với Java `System.setProperty("user.dir", ...)`.

## 15. .NET và PowerShell: runtime settings không phải environment variables

### 15.1. .NET có nhiều cơ chế cấu hình riêng

Không có Java `-Dkey=value` áp dụng nguyên xi cho mọi ứng dụng .NET. Những nguồn cấu hình phổ biến bao gồm:

| Nguồn | Ví dụ | Vai trò |
|---|---|---|
| Process environment | `[Environment]::GetEnvironmentVariable("NAME")` | Đọc biến môi trường. |
| `AppContext` data/switch | `AppContext.GetData(...)`, `AppContext.TryGetSwitch(...)` | Runtime/library settings trong một số trường hợp. |
| Runtime config file | `.runtimeconfig.json` | Cấu hình .NET host/runtime khi khởi chạy. |
| DOTNET_ / COMPlus_ environment | `DOTNET_...` theo key được hỗ trợ | Một số runtime/host settings được đọc từ environment. |
| CLI arguments | `--mode test` | Ứng dụng hoặc host parser xử lý. |
| Framework configuration | JSON, environment provider, command-line provider, secrets | Ví dụ các nguồn của ứng dụng dùng .NET Configuration. |

**Không** suy rằng mọi biến bắt đầu `DOTNET_` đều hợp lệ; chỉ những key được runtime/host tài liệu hóa mới có ý nghĩa. Tương tự, `AppContext` không có cùng contract với bảng system properties Java.

### 15.2. Ví dụ C#: environment khác AppContext switch

~~~csharp
using System;

string? stage = Environment.GetEnvironmentVariable("LP_TOOL_STAGE_DEMO_2026");

AppContext.SetSwitch("Lesson.DemoSwitch", true);
bool found = AppContext.TryGetSwitch("Lesson.DemoSwitch", out bool enabled);

Console.WriteLine(stage is null ? "env=missing" : "env=present");
Console.WriteLine($"switch-present={found}; enabled={enabled}");
~~~

Đây là mã C# khái niệm dành cho .NET phiên bản hỗ trợ nullable reference types. `AppContext.SetSwitch` **không tạo biến môi trường** `Lesson.DemoSwitch`. Các runtime switches được framework tiêu thụ có thể chỉ đọc một lần lúc khởi tạo, nên đặt sau thời điểm ấy không bảo đảm đổi behavior đang chạy.

### 15.3. .NET Process/User/Machine là ba scope khác nhau

Trên Windows, API Environment có overload dành cho `Process`, `User` và `Machine`; hai scope cuối thường liên quan cấu hình persistent trên hệ thống. Đặt User/Machine không cập nhật environment mọi process đang chạy. Trong bài này, **không chỉnh Registry**.

### 15.4. PowerShell Env: khác automatic/preference variables

| PowerShell | Là gì? |
|---|---|
| `$env:LP_TOOL_STAGE_DEMO_2026` | Environment variable trong process shell. |
| `$PSVersionTable.PSVersion` | Thông tin version của PowerShell runtime. |
| `$ErrorActionPreference` | Preference variable của engine PowerShell. |
| `$PROFILE` | Thông tin đường dẫn profile scripts tương ứng host/ngữ cảnh. |
| `$PWD` | Current location của PowerShell provider; có thể khác OS process CWD trong vài tình huống. |

Đặt `$env:ErrorActionPreference` không giống đặt `$ErrorActionPreference`. Tên gần giống không biến một **environment variable** thành **preference variable** mà PowerShell engine đọc.

### 15.5. Không áp dụng lệnh Java -D cho mọi runtime

`python -Dname=value`, `node -Dname=value` hay `dotnet -Dname=value` không phải một quy tắc runtime universal. Mỗi launcher có flag grammar riêng, và có thể từ chối option. Dùng tài liệu chính thức của **đúng executable và phiên bản**, không tìm cách thay mọi cấu hình bằng một cú pháp duy nhất.

## 16. IDE, CI, container và service: ai thực sự cấp cấu hình?

### 16.1. Vì sao terminal đúng mà IDE chạy sai?

Ví dụ:

~~~text
Terminal A:
    JAVA_HOME=/opt/jdk-21
    PATH=.../jdk-21/bin:...
    java -> JDK 21

IDE launched earlier:
    environment snapshot cũ
    project SDK -> JDK 17
    Run configuration -> -Dlesson.mode=ide
~~~

IDE có thể chọn JDK bằng cấu hình nội bộ, không chỉ qua `JAVA_HOME` hoặc `PATH` của terminal. Vì vậy hãy kiểm tra **Run Configuration**, executable JDK, VM options, program arguments và working directory của **process Java đích**.

### 16.2. CI cần tách cấu hình cho tool và app

Một pipeline có thể gồm:

~~~text
CI job shell environment
  |
  +--> Build tool JVM (JAVA_HOME + build VM flags)
  |
  +--> Test JVM (test JVM args/properties/env)
  |
  +--> Application JVM (app args/properties/env)
~~~

Nếu pipeline set `JAVA_TOOL_OPTIONS`, có thể nhiều JVM đều nhận nó. Nếu pipeline chỉ truyền `-Dlesson.mode=ci` cho Maven/Gradle client, không có quy tắc chung rằng test/app JVM sẽ nhận cùng property.

### 16.3. Container ENV không tự đổi Java property

Trong Dockerfile:

~~~dockerfile
# Ví dụ khái niệm, không build một image thật ở bài này.
ENV LP_TOOL_STAGE_DEMO_2026=container
CMD ["java", "-Dlesson.stage=explicit", "-jar", "/app/app.jar"]
~~~

`ENV` tạo biến môi trường cho process container ở thời điểm chạy, còn `-D` là JVM option trong argv. Hai giá trị tồn tại độc lập trừ khi ứng dụng chủ động hợp nhất chúng.

Không ghi secret vào `ENV` trong Dockerfile build, vì có thể lưu trong image/layers/metadata. Dùng cơ chế secret của orchestrator/runtime phù hợp, không log giá trị nhạy cảm.

### 16.4. Service manager và scheduler

`systemd`, cron, Windows Task Scheduler và service wrappers không nhất thiết đọc profile interactive shell hoặc có `PATH` giống terminal phát triển. Cần khai báo:

- Executable path hoặc JDK version rõ ràng.
- Working directory đúng.
- Environment do service manager/runner cấp.
- Runtime options và application arguments.
- Cách xử lý secret và quyền truy cập.

Không dùng kết quả `java -version` trong terminal cá nhân làm bằng chứng duy nhất cho phiên bản JVM mà service thực đang chạy.

### 16.5. PATH trong CI có thể đổi sau khi process đã tạo

Sửa `PATH` trong shell của một CI step không mặc định sửa environment của **CI agent process đang chạy**, hoặc một step khác nếu runner tạo process riêng. Cần biết runner persist environment qua steps như thế nào. Tương tự, đổi property của test JVM không tự thay service JVM trong stage sau.

## 17. An toàn, secret và tránh cấu hình toàn cục ngoài ý muốn

### 17.1. Environment variable không phải kho bí mật tuyệt đối

Environment có thể được:

- Thừa hưởng bởi các child process không cần biết secret.
- Hiển thị qua log, diagnostic dump, container metadata hoặc công cụ quản lý process tùy OS/quyền.
- Bị framework/chương trình in ra khi debug.
- Lưu trong cấu hình persistent của người dùng, runner hoặc orchestrator nếu thiết lập không phù hợp.

Vì vậy **không in toàn bộ environment** vào CI logs. Đặt token bằng environment đôi khi là một cơ chế tích hợp cần thiết, nhưng phải kết hợp secret store, quyền tối thiểu, phạm vi child, thời gian tồn tại và chính sách rotation.

### 17.2. System properties không tự bảo vệ secret

Giá trị trong `-Dkey=value` có thể lộ trên command-line inspection, JVM diagnostic utilities, thread/process dumps hoặc logs. Giá trị trong `System.getProperties()` cũng có thể được các công cụ debug đọc.

Không nên:

~~~sh
# KHÔNG chạy với dữ liệu thật:
# java -Dapi.token=SUPER_SECRET -jar app.jar
~~~

Ví dụ chỉ nhằm chỉ ra rủi ro. Không kết luận rằng **environment an toàn hơn system property trong mọi OS**, hay ngược lại. Cả hai đều có bề mặt lộ thông tin.

### 17.3. Global JVM property là shared mutable state

`System.setProperty` thay bảng chung cho JVM. Nếu một web request thay `lesson.tenant` và request khác đọc ngay, có thể phát sinh **cross-request contamination** hoặc race condition.

Thay vì global mutable property, truyền config đã validate vào constructor, dependency injection, request context hoặc thread-safe state do ứng dụng quản lý. Chỉ dùng system property cho cấu hình phù hợp phạm vi toàn JVM.

### 17.4. Không tin môi trường nhận từ nguồn không đáng tin

Một program chạy bằng `sudo`, service manager, shell wrapper hoặc trong container có thể có environment khác dự kiến hoặc bị một upstream process thay đổi.

- Không dùng `PATH` chứa thư mục không đáng tin ở đầu danh sách để chạy tool quan trọng.
- Không tin `JAVA_TOOL_OPTIONS` hoặc `NODE_OPTIONS` từ nguồn không được kiểm soát.
- Kiểm tra cấu hình application mode có thuộc tập giá trị cho phép.
- Không coi property có tên `app.admin=true` là bằng chứng người dùng được phép admin; authorization phải đến từ cơ chế bảo mật.
- Không dùng `eval` hoặc `Invoke-Expression` để “áp dụng” giá trị environment/CLI của nguồn không tin cậy.

### 17.5. Đặt quy tắc báo log

Một log chẩn đoán hữu ích nhưng ít lộ thông tin:

~~~text
tool: java
runtime-major: 21
configuration-key: lesson.mode
source: command-line property
present: true
validation: PASS
~~~

Không cần in toàn bộ raw command line, toàn bộ environment hoặc danh sách mọi Java system properties. Nếu cấu hình có đường dẫn nội bộ, hãy cân nhắc ẩn bớt thông tin theo chính sách.

### 17.6. Khôi phục sau lab và unit test

Nếu sửa một property trong test:

~~~java
String key = "lesson.unitTest";
String before = System.getProperty(key);

try {
    System.setProperty(key, "temporary");
    // Chỉ dùng trong test đơn luồng có kiểm soát.
} finally {
    if (before == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, before);
    }
}
~~~

Đây là **khôi phục trạng thái property của JVM hiện tại**. Nó không hoàn tác side effects đã xảy ra khi thư viện đọc property trong thời gian test, và không giải quyết race với test chạy song song.

### 17.7. Vì sao không dùng tên property của runtime để làm bài lab?

Ví dụ sửa `java.home`, `user.dir`, `java.class.path` hay `file.encoding` có thể dẫn tới kết quả khó đoán hoặc ảnh hưởng thư viện. Chỉ dùng namespace thử nghiệm `lesson.*` và environment prefix `LP_TOOL_*_DEMO_2026`.

## 18. Những nhầm lẫn thường gặp và cách chẩn đoán

### 18.1. “Tôi export APP_MODE nhưng System.getProperty trả null”

**Nguyên nhân:** Export tạo environment, không tạo Java property. **Sửa:** Dùng `System.getenv("APP_MODE")` hoặc truyền `-Dapp.mode=...` và đọc `System.getProperty("app.mode")` khi chính sách ứng dụng yêu cầu.

### 18.2. “Đã truyền -Dfoo=bar nhưng System.getenv(foo) vẫn null”

**Nguyên nhân:** `-D` tạo Java property, không thêm environment variable. **Sửa:** Gọi `System.getProperty("foo")`.

### 18.3. “-D đặt sau tên Main không có tác dụng”

**Nguyên nhân:** Nó trở thành application argument thay vì JVM option. **Sửa:** Đặt `-D` trước main class / `-jar` trong command.

### 18.4. “System.setProperty không thay environment của shell cha”

**Nguyên nhân:** Property thuộc JVM process, không có cơ chế tự truyền ngược. **Sửa:** Dùng stdout/IPC/file đã được thiết kế, không kỳ vọng thay đổi environment của parent.

### 18.5. “Process con không nhận Java system property của process cha”

**Nguyên nhân:** JVM properties không được OS tự copy. **Sửa:** Dùng `-D` hoặc một nguồn config có chủ đích cho JVM con.

### 18.6. “Sửa java.class.path nhưng lớp vẫn không được tải”

**Nguyên nhân:** Class loaders/classpath đã khởi tạo, property text không tự đổi cơ chế tìm class. **Sửa:** Đặt `-cp` khi launch hoặc dùng class loading API có hợp đồng phù hợp.

### 18.7. “Sửa user.dir nhưng process vẫn ở thư mục cũ”

**Nguyên nhân:** System property khác working directory thật của OS. **Sửa:** Đặt working directory trước khi launch hoặc dùng API đổi CWD theo runtime hỗ trợ.

### 18.8. “Sửa file.encoding mà output vẫn bị mojibake”

**Nguyên nhân:** Charset có thể được cache hoặc các stream đã được tạo; property không phải công tắc đổi encoding tức thì. **Sửa:** Chọn encoding rõ trên mỗi luồng đọc/ghi, xác minh raw bytes.

### 18.9. “JAVA_HOME khác java.home”

**Nguyên nhân:** `JAVA_HOME` do launcher/toolchain đặt, `java.home` do JVM báo. **Sửa:** Kiểm tra executable đã chạy và system property của **chính JVM đó**.

### 18.10. “JAVA_HOME đúng nhưng gõ java chạy bản khác”

**Nguyên nhân:** `PATH`, alias, wrapper hoặc launch configuration chọn executable khác. **Sửa:** Kiểm tra `command -v java`/`Get-Command java -All` và Java version.

### 18.11. “PATH có JDK nhưng import class thất bại”

**Nguyên nhân:** PATH dùng để tìm executable, không phải Java classpath. **Sửa:** Kiểm tra `-cp`, module path, dependencies và class loading config.

### 18.12. “CLASSPATH có giá trị nhưng -cp vẫn chọn thư mục khác”

**Nguyên nhân:** Tùy chọn `-cp` thường override môi trường CLASSPATH. **Sửa:** Xem launcher argv thực và kiểm tra `java.class.path` khi phù hợp.

### 18.13. “JAVA_OPTS không có tác dụng khi gọi java trực tiếp”

**Nguyên nhân:** `JAVA_OPTS` là convention của script/wrapper, không phải Java launcher universally recognized variable. **Sửa:** Truyền JVM options rõ bằng argv hoặc dùng wrapper được tài liệu hóa.

### 18.14. “MAVEN_OPTS đặt property nhưng test JVM không thấy”

**Nguyên nhân:** Tool/client VM và test worker VM là process riêng. **Sửa:** Cấu hình system properties cho đúng JVM target thông qua build tool.

### 18.15. “JAVA_TOOL_OPTIONS làm Java in dòng chữ lạ ra stderr”

**Nguyên nhân:** JVM có thể thông báo đã nhận options từ environment. **Sửa:** Kiểm tra biến trong environment của Java process; không coi mọi dòng stderr là lỗi nếu exit code và hợp đồng công cụ cho thấy thành công.

### 18.16. “JDK_JAVA_OPTIONS chứa -jar làm launcher báo lỗi”

**Nguyên nhân:** Java launcher hạn chế những loại tùy chọn có thể đặt trong biến này. **Sửa:** Dùng `JDK_JAVA_OPTIONS` chỉ với options được tài liệu hỗ trợ; đặt selection của main/jar trong command chính.

### 18.17. “Cùng một -D có ba nguồn và giá trị cuối khó đoán”

**Nguyên nhân:** CLI, environment options và wrapper có thể thêm/sắp xếp VM options riêng. **Sửa:** Tách từng nguồn, đo property effective trong JVM đích rồi xác minh precedence theo launcher/version.

### 18.18. “Đặt biến environment sau khi chương trình chạy mà app không đổi”

**Nguyên nhân:** Environment được cấp khi process tạo; app có thể cache config khi startup. **Sửa:** Khởi động lại đúng process hoặc dùng dynamic config API chính thức.

### 18.19. “Cố sửa System.getenv() rồi UnsupportedOperationException”

**Nguyên nhân:** Map environment do Java API trả về không dành để sửa trực tiếp. **Sửa:** Đặt env ở launcher hoặc dùng `ProcessBuilder.environment()` cho child.

### 18.20. “Một property bị thiếu nhưng code lại nhận chuỗi rỗng”

**Nguyên nhân:** Lẫn `null` (missing) với `""` (empty), hoặc launcher tự tạo empty value. **Sửa:** Kiểm tra presence riêng, validation đúng hợp đồng.

### 18.21. “LESSON_STAGE và lesson_stage có kết quả khác nhau”

**Nguyên nhân:** Tên environment trên Unix phân biệt hoa/thường; Windows có quy tắc khác. **Sửa:** Dùng key nhất quán theo OS đích. Java property keys về cơ bản phân biệt hoa/thường như strings.

### 18.22. “Đổi NODE_OPTIONS trong Node code nhưng heap limit không đổi”

**Nguyên nhân:** Startup options đã được đọc khi Node khởi chạy. **Sửa:** Đặt env trước khi launch process mới.

### 18.23. “Đổi PYTHONPATH trong Python nhưng import vẫn không tìm module”

**Nguyên nhân:** `sys.path` được khởi tạo theo cơ chế import/path config; đổi environment lúc runtime không tự xây lại nó. **Sửa:** Chọn Python interpreter/venv/package đúng hoặc cấu hình import path có chủ đích.

### 18.24. “Đặt AppContext switch nhưng System.getenv không có key”

**Nguyên nhân:** `AppContext` là namespace runtime/library của .NET, không phải environment. **Sửa:** Đọc đúng API theo yêu cầu.

### 18.25. “Đặt $env:ErrorActionPreference mà cmdlet không đổi policy lỗi”

**Nguyên nhân:** Đây là environment variable, khác `$ErrorActionPreference` của PowerShell engine. **Sửa:** Dùng biến preference hoặc `-ErrorAction` theo đúng ngữ cảnh.

### 18.26. “Unit test đổi system property rồi test khác thất bại”

**Nguyên nhân:** Property table là global JVM state, không thread-local. **Sửa:** Khôi phục cẩn thận và không chạy song song những test phụ thuộc cùng key.

### 18.27. “Terminal chạy JDK mới, IDE vẫn báo JDK cũ”

**Nguyên nhân:** IDE dùng project SDK/run configuration hoặc môi trường được tạo từ trước. **Sửa:** Xác minh executable, VM options và actual runtime tại process đích.

### 18.28. “Sửa biến User/Machine nhưng service không thấy”

**Nguyên nhân:** Service process đang chạy có environment cũ; launcher/session có quy tắc riêng. **Sửa:** Kiểm tra trong process mới đúng context và dùng quy trình restart phù hợp.

### 18.29. “Log cấu hình làm rò password”

**Nguyên nhân:** In `System.getenv()`, `System.getProperties()` hoặc raw argv. **Sửa:** Chỉ log tên key, nguồn, tình trạng validation; dùng redaction cho dữ liệu nhạy cảm.

### 18.30. “Chương trình báo success dù config bị bỏ qua”

**Nguyên nhân:** Runtime chưa đọc property/env đó hoặc framework fallback im lặng. **Sửa:** Kiểm tra **effective value**, source, validation và exit status; không chỉ dựa vào việc câu lệnh shell chạy xong.

## 19. Lab 1: chứng minh Java environment và system property độc lập

**Mục tiêu:** Tái hiện hai namespace bằng một chương trình Java tối giản, có thể quan sát được; không sửa profile, Registry, PATH hay property chuẩn của runtime.

### 19.1. Chuẩn bị thư mục lab riêng

Chọn **một thư mục mới, chưa có file trùng tên** do bạn sở hữu. Tạo `LessonConfigDemo.java` theo đầy đủ đoạn code ở **mục 7.1**. Không làm trong thư mục có code dự án thật, và không ghi đè source file khác.

Kiểm tra phiên bản:

~~~sh
java -version
~~~

Nếu dùng Java 11+, source-file mode cho phép chạy trực tiếp file `.java`. Với JDK 8, dùng `javac` trước như mục 7.4.

### 19.2. Thực hiện trong POSIX shell

~~~sh
LP_TOOL_STAGE_DEMO_2026='from-env' \
    java -Dlesson.stage=from-property LessonConfigDemo.java
~~~

Kết quả dự kiến:

~~~text
env=[from-env]
property=[from-property]
property-after=[modified-in-jvm]
env-after=[from-env]
~~~

Nếu `java` không có trên PATH, không tự chọn executable không rõ nguồn; xác minh toolchain. Nếu JVM chạy bằng JDK trước 11, phải dùng phương pháp compile/run có kiểm soát.

### 19.3. Thử thay đổi từng nguồn

| Lần chạy | Env `LP_TOOL_STAGE_DEMO_2026` | JVM option | Quan sát |
|---|---|---|---|
| A | `from-env` | `-Dlesson.stage=from-property` | Hai giá trị độc lập. |
| B | `second-env` | `-Dlesson.stage=from-property` | Chỉ `env` ban đầu thay đổi. |
| C | `from-env` | `-Dlesson.stage=second-property` | Chỉ `property` ban đầu thay đổi. |
| D | Không cấp env và không `-D` | Không | Cả hai thường missing nếu chưa có nguồn khác. |

Với lần D, nếu environment hoặc launcher options được inject sẵn ở máy, kết quả có thể khác. Hãy kiểm tra environment thực thay vì sửa bừa các biến global.

### 19.4. Bài tập có đáp án

1. **Vì sao `property-after` thay nhưng `env-after` giữ nguyên?** Vì `System.setProperty` chỉ sửa JVM property table.
2. **Sau khi chương trình thoát, chạy lại không `-D` thì property có giữ giá trị `modified-in-jvm` không?** Không, trừ khi có nguồn startup khác chủ động đặt lại.
3. **Đặt `-Dlesson.stage` sau tên file source có tương đương VM option không?** Không nên coi vậy; nó thường trở thành argument của application.
4. **Nếu env và property có cùng value, chúng có thành một namespace không?** Không.

**Tiêu chí đạt:** Giải thích được hai nguồn, quá trình sửa property trong JVM và sự độc lập với environment.

## 20. Lab 2: shell variable, exported environment và scope trong PowerShell

**Mục tiêu:** Chỉ ra điều kiện để child process nhận environment và vì sao scope của biến PowerShell khác scope `Env:`. Không thay PATH, User/Machine registry, profile hoặc dữ liệu bên ngoài.

### 20.1. POSIX sh: local → export → child

~~~sh
(
    if [ "${LP_TOOL_ISOLATION_DEMO_2026+x}" = x ]; then
        printf '%s\n' 'demo name already exists; skip'
    else
        LP_TOOL_ISOLATION_DEMO_2026=local-only
        sh -c 'printf "before-export=<%s>\n" "${LP_TOOL_ISOLATION_DEMO_2026-unset}"'

        export LP_TOOL_ISOLATION_DEMO_2026
        sh -c 'printf "after-export=<%s>\n" "${LP_TOOL_ISOLATION_DEMO_2026-unset}"'
    fi
)
~~~

Output dự kiến nếu tên biến thử nghiệm chưa tồn tại:

~~~text
before-export=<unset>
after-export=<local-only>
~~~

`(...)` tạo subshell nên thay đổi không được áp ngược vào shell cha. `sh -c` tạo một process mới, thấy **chỉ biến đã export**. Kết thúc subshell xong, bạn không cần sửa profile/biến persistent nào.

### 20.2. PowerShell: thay Env: rồi khôi phục bằng finally

~~~powershell
& {
    $path = 'Env:\LP_TOOL_ISOLATION_DEMO_2026'
    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip'
    }

    try {
        $env:LP_TOOL_ISOLATION_DEMO_2026 = 'from-powershell'
        Write-Output ('process-env={0}' -f $env:LP_TOOL_ISOLATION_DEMO_2026)

        $plainVariable = 'inside-scope'
        Write-Output ('plain-variable={0}' -f $plainVariable)
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path
        }
    }
}
~~~

Output:

~~~text
process-env=from-powershell
plain-variable=inside-scope
~~~

Vì `$env:` thay environment của **PowerShell process**, cuối lab dùng `finally` khôi phục chủ động. Không suy từ việc thoát script block rằng environment được reset giống một biến PowerShell thường.

### 20.3. Câu hỏi thực hành

1. Nếu bỏ `export` ở đoạn POSIX, `sh -c` thứ hai nhận gì? **Vẫn là unset**, trừ khi biến vốn đã có export attribute do nguồn khác (lab đã kiểm tra tránh va chạm).
2. Tại sao command `sh -c` không đổi `LP_TOOL_ISOLATION_DEMO_2026` của parent? **Child có process environment riêng**.
3. Nếu xóa `finally` trong lab PowerShell, có nguy cơ gì? **Biến môi trường có thể tồn tại trong phiên PowerShell sau khi script block kết thúc**.
4. Nếu gán `$plainVariable` bên trong script block, có nhất thiết biến đó thành environment variable không? **Không**.

**Tiêu chí đạt:** Phân biệt đúng shell-local, exported environment, environment process của PowerShell và chiến lược cleanup.

## 21. Lab 3: Java ProcessBuilder chuẩn bị environment và property cho child

**Mục tiêu:** Chứng minh process JVM con có environment được parent chuẩn bị, nhưng không tự thừa hưởng property được `System.setProperty` ở JVM cha. Chạy trên JDK 11+ với source-file mode.

### 21.1. Tạo file ở thư mục lab riêng

Trong thư mục thực hành mới, tạo file `ChildLaunchLab.java`:

~~~java
import java.nio.file.Path;

public class ChildLaunchLab {
    private static String show(String value) {
        return value == null ? "(missing)" : "[" + value + "]";
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 0 && "child".equals(args[0])) {
            System.out.println("child.env=" +
                show(System.getenv("LP_TOOL_CHILD_DEMO_2026")));
            System.out.println("child.prop=" +
                show(System.getProperty("lesson.child.demo.2026")));
            System.out.println("child.parent-prop=" +
                show(System.getProperty("lesson.parent.demo.2026")));
            return;
        }

        System.setProperty("lesson.parent.demo.2026", "parent-only");

        String javaName = System.getProperty("os.name").startsWith("Windows")
            ? "java.exe" : "java";
        String javaExe = Path.of(
            System.getProperty("java.home"), "bin", javaName
        ).toString();

        ProcessBuilder pb = new ProcessBuilder(
            javaExe,
            "-Dlesson.child.demo.2026=child-argv",
            "ChildLaunchLab.java",
            "child"
        );
        pb.environment().put("LP_TOOL_CHILD_DEMO_2026", "child-env");
        pb.inheritIO();

        int exitCode = pb.start().waitFor();
        System.out.println("child.exit=" + exitCode);
        if (exitCode != 0) {
            throw new IllegalStateException("Child failed");
        }
    }
}
~~~

Chạy từ **thư mục chứa file**:

~~~sh
java ChildLaunchLab.java
~~~

### 21.2. Kết quả dự kiến trên JDK hỗ trợ source-file mode

~~~text
child.env=[child-env]
child.prop=[child-argv]
child.parent-prop=(missing)
child.exit=0
~~~

Output `child.env` đến từ `pb.environment().put`; `child.prop` do `-D` trên argv của **child JVM**; còn `System.setProperty("lesson.parent.demo.2026",...)` của parent **không tự chuyển sang child**.

**Ngoại lệ cần lưu ý:** Nếu launcher/JVM đã được upstream inject cùng key qua environment options, output có thể khác. Trước khi kết luận lỗi, kiểm tra input thật của child và launcher flags. Lab cũng giả định file source được truy cập bằng relative path từ working directory của process.

### 21.3. Tại sao không dùng java trong PATH cho child?

Ví dụ tạo `javaExe` từ `java.home` nhằm lựa chọn executable gắn với **JVM cha** trong những cài đặt JDK thông dụng, thay vì vô tình chọn một `java` khác từ PATH. Đây vẫn là **lựa chọn launcher cụ thể**; chương trình production cần xử lý OS/runtime layout có thể khác.

### 21.4. Vì sao ProcessBuilder không cần quoting kiểu shell?

Mỗi phần tử `ProcessBuilder(javaExe, "-D...", "ChildLaunchLab.java", "child")` là một **argument riêng**. Không cần bao toàn bộ command thành một chuỗi shell rồi parse lại; việc này cũng giảm lỗi khi đường dẫn có khoảng trắng.

### 21.5. Bài tập có đáp án

1. Bỏ `pb.environment().put`. `child.env` nhất thiết là missing không? **Không tuyệt đối**: có thể inherited từ environment của JVM cha; kiểm tra nguồn.
2. Bỏ `-Dlesson.child.demo.2026=child-argv`. `child.prop` thường là gì? **Missing**, nếu không có nguồn khác.
3. Vì sao `child.parent-prop` thường missing? **System properties của JVM cha không tự truyền sang JVM con**.
4. Sửa `pb.environment()` có làm thay `System.getenv()` của JVM cha không? **Không**.
5. Điều gì xảy ra nếu child không có file source trong working directory? **Launcher thất bại và exit code khác 0; kiểm tra path/source mode**.

**Tiêu chí đạt:** Nêu đúng một nguồn environment, một nguồn property và giới hạn kế thừa của child.

## 22. Checklist trước khi cấu hình shell, runtime, build tool hay service

| Câu hỏi | Cách kiểm tra/hành động |
|---|---|
| **Tôi đang muốn đặt dữ liệu cho ai?** | Shell, process child, JVM runtime hay application framework? |
| **Đây là environment hay property?** | Tách `System.getenv` khỏi `System.getProperty`. |
| **Biến shell đã export chưa?** | POSIX dùng `export` để child nhận. |
| **Trong PowerShell tôi vừa thay $env: ở scope nào?** | Nhớ Env: thuộc process, không tự rollback khi script block kết thúc. |
| **Có cần sửa User/Machine persistent không?** | Nếu chỉ cho một job, **không**; cấp env khi khởi chạy child. |
| **Tùy chọn Java -D đang đặt ở đâu?** | Trước main class, source file hoặc `-jar`. |
| **Property key có đúng chữ hoa/thường không?** | Java property string keys phân biệt case. |
| **Missing khác empty không?** | Kiểm tra `null` và chuỗi `""` riêng. |
| **Ứng dụng có tự mapping env sang property không?** | Đọc tài liệu/code, không giả định có. |
| **App đọc config một lần hay mỗi request?** | Xác định startup-only/cached/dynamic. |
| **Có đang sửa property chuẩn của JVM?** | Tránh; chọn namespace `lesson.*` cho lab. |
| **JAVA_HOME có khớp Java executable không?** | Kiểm tra launcher thực và Java version. |
| **PATH dùng để tìm gì?** | Executable; không phải Python import path hay Java classpath. |
| **CLASSPATH có bị -cp override?** | Kiểm tra argv và class loading config. |
| **Có JAVA_TOOL_OPTIONS/JDK_JAVA_OPTIONS không?** | Đọc nguồn, JVM vendor/version, không in secret. |
| **JAVA_OPTS có launcher nào xử lý?** | Kiểm tra wrapper/build tool, không xem là chuẩn JVM phổ quát. |
| **Có nhiều JVM trong build/test?** | Cấu hình đúng client, daemon, test worker hoặc app JVM. |
| **Có tạo child bằng ProcessBuilder?** | Set `pb.environment()` và argv riêng cho child. |
| **Có dùng Python PYTHONPATH?** | Hiểu startup input khác `sys.path` hiện tại. |
| **Có dùng Node NODE_OPTIONS?** | Đặt trước startup, chỉ cờ được Node hỗ trợ. |
| **Có dùng .NET AppContext?** | Không nhầm với `Environment.GetEnvironmentVariable`. |
| **Đang đọc PowerShell preference?** | `$ErrorActionPreference` khác `$env:ErrorActionPreference`. |
| **Có secret trong -D/env/argv?** | Không dump logs; dùng secret management và quyền tối thiểu. |
| **CI/IDE/container khác terminal?** | Kiểm tra cấu hình của process đích, không chỉ môi trường dev. |
| **Ứng dụng đã nhận effective value chưa?** | Kiểm chứng giá trị/nguồn sau precedence và validation. |
| **Lệnh báo thành công nhưng app không đổi?** | Kiểm tra startup cache, scope, thời điểm và status. |
| **Có đang thử trên PATH/JAVA_HOME thật?** | Không; chỉ dùng biến demo, property demo và lab cô lập. |

### 22.1. Cây quyết định nhanh

~~~text
             Muốn cấp cấu hình cho một ứng dụng?
                            |
                            v
                  Ai là người đọc giá trị?
                    /          |         \
                Shell/OS     Runtime     Framework/app
                    |          |              |
             environment   Startup/prop?   App-specific sources
                    |       /        \          |
                    v    JVM -D     API khác     v
              Process child  |          |    Kiểm tra precedence
                    |        v          v         |
                    +----> Đọc effective config <--+
                                  |
                                  v
                        Validate / xử lý missing
                                  |
                                  v
                        Log nguồn, không lộ secret
~~~

### 22.2. Bảy quy tắc ngắn

1. **Environment thuộc process; Java system property thuộc JVM.**
2. **Tồn tại tên giống nhau không có nghĩa tự đồng bộ.**
3. **Thay đổi ở parent sau khi child start không tự đi tới child.**
4. **Property đặt lại không có nghĩa runtime đã đọc lại hoặc reinitialize.**
5. **PATH, classpath và module search path phục vụ những mục đích khác nhau.**
6. **Mỗi framework/launcher có precedence riêng; phải xác minh trên process thực.**
7. **Đừng dùng cấu hình global hoặc secret thật làm dữ liệu thử nghiệm.**

## 23. Câu hỏi tự kiểm tra

1. Environment variable được OS/runtime gắn với đối tượng gì?
2. Java system property thuộc namespace do ai quản lý?
3. Biến shell chưa export có tự xuất hiện ở child process không?
4. `export` của POSIX shell làm việc gì?
5. Sửa environment trong process con có cập nhật biến của shell cha không?
6. Sửa `$env:NAME` bên trong PowerShell script block có tự rollback khi rời block không?
7. `set` và `setx` trên Windows CMD khác nhau về phạm vi ra sao?
8. Java API nào đọc environment variable?
9. Java API nào đọc một system property?
10. `System.setProperty` có tạo environment variable tương ứng không?
11. `System.clearProperty` có xóa biến environment không?
12. Java `-Dlesson.mode=dev` cần đặt ở đâu so với main class?
13. Nếu đặt `-Dfoo=bar` sau main class, nó thường được hiểu là gì?
14. `System.getProperty` trả gì khi property không tồn tại?
15. `-Dlesson.mode=` khác property missing ở điểm nào?
16. Java property có tự nhận environment variable trùng tên không?
17. `System.getenv()` trả về map có được sửa trực tiếp để cập nhật environment không?
18. Tại sao `System.setProperty("user.dir", ...)` không thay thế `cd`?
19. Thay `java.class.path` khi chạy có tự cập nhật các class loader đã tạo không?
20. Vì sao đổi `file.encoding` lúc runtime không phải cách sửa mọi lỗi encoding?
21. Một Java property có thể bị cache trong thư viện khi nào?
22. Thay property trong JVM đa luồng có ảnh hưởng mọi thread không?
23. `PATH` chủ yếu dùng để tìm gì?
24. `JAVA_HOME` có bắt buộc bằng `java.home` không?
25. `CLASSPATH` khác `PATH` thế nào?
26. `-cp` tác động thế nào tới `CLASSPATH` ở Java launcher?
27. `JAVA_TOOL_OPTIONS` thuộc environment hay Java system properties?
28. `JDK_JAVA_OPTIONS` có cho phép mọi loại Java launcher option không?
29. `JAVA_OPTS` có phải biến mọi Java executable đều tự hiểu không?
30. Vì sao `MAVEN_OPTS` có thể không đến JVM chạy ứng dụng hoặc test?
31. Java ProcessBuilder cho phép cấp environment riêng cho child bằng API nào?
32. `System.setProperty` trong JVM cha có tự truyền sang JVM con không?
33. Nếu child kế thừa `JAVA_TOOL_OPTIONS`, property ở child có thể xuất hiện từ nguồn nào?
34. Precedence giữa CLI, environment và config file có cố định giữa mọi framework không?
35. Có nên coi chuỗi rỗng và missing là cùng một trạng thái không?
36. Trong Python, `PYTHONPATH` khác `sys.path` thế nào?
37. Sửa `process.env.NODE_OPTIONS` trong Node process đang chạy có lập tức đổi heap limit không?
38. .NET `AppContext.SetSwitch` có tương đương tạo một environment variable không?
39. Trong PowerShell, `$env:ErrorActionPreference` có giống `$ErrorActionPreference` không?
40. Khi cấu hình có secret, có nên log toàn bộ `System.getenv()`, `System.getProperties()` hoặc raw argv không?

## 24. Đáp án gợi ý

1. Gắn với **process environment**; child thường nhận một bản được parent/launcher cung cấp khi khởi chạy.
2. Do **JVM** trong process Java quản lý.
3. Không; phải `export` hoặc được cấp qua cơ chế launch khác, trừ khi biến đã mang thuộc tính export.
4. Đánh dấu biến để đưa vào environment của các child process.
5. Không tự động.
6. Không; Env: gắn với process PowerShell, cần khôi phục thủ công nếu muốn.
7. `set` sửa environment CMD hiện tại; `setx` cấu hình persistent cho tương lai, không cập nhật ngay process hiện tại.
8. `System.getenv("NAME")`.
9. `System.getProperty("key")`.
10. Không; nó chỉ thay property table trong JVM.
11. Không; nó xóa **property**, không đụng môi trường OS.
12. Trước main class, source file hoặc `-jar`, đúng vị trí JVM launcher options.
13. Là **application argument**, trừ khi app tự có parser riêng.
14. `null` cho key chưa tồn tại.
15. Chuỗi rỗng là giá trị **có property**, không phải missing.
16. Không mặc định; phải có launcher/framework/app chủ động mapping.
17. Không; map từ `System.getenv()` không được sửa theo cách đó.
18. Vì property là text trong JVM, không nhất thiết làm đổi OS working directory.
19. Không; property string không tự tái cấu hình class loaders.
20. Vì encoder/decoder và default charset có thể được chọn/cache ở startup; phải chọn encoding rõ ở I/O boundary.
21. Khi một thành phần đọc property lúc init/constructor/static initializer rồi giữ lại giá trị.
22. Có thể; bảng properties thuộc toàn JVM, là shared state, không thread-local.
23. Tìm executable cho shell/process launcher.
24. Không; `JAVA_HOME` là env convention, `java.home` do JVM báo.
25. PATH tìm executable; CLASSPATH giúp Java launcher tìm classes/dependencies trong điều kiện phù hợp.
26. `-cp` thường override CLASSPATH environment cho invocation đó.
27. Là **environment variable**; JVM/launcher có thể đọc và chuyển nội dung thành VM options.
28. Không; có các hạn chế tùy chọn mà Java launcher cho phép.
29. Không; đó là convention của wrapper/script, không phải chuẩn JVM áp dụng cho mọi lệnh `java`.
30. Build tool, test JVM và application JVM có thể là các process khác nhau; config có thể chỉ đến client VM.
31. `ProcessBuilder.environment()` với `put` hoặc `remove`.
32. Không; phải truyền `-D` hay một nguồn config khác có chủ đích.
33. Từ cơ chế JVM/launcher đọc biến environment mà child kế thừa, không phải parent `System.setProperty` tự truyền.
34. Không; đó là policy của từng launcher/framework/application.
35. Không mặc định; cần biết app contract, vì empty có thể là một giá trị được khai báo rõ.
36. `PYTHONPATH` là environment input; `sys.path` là module lookup state của interpreter đã khởi tạo.
37. Không; `NODE_OPTIONS` thường được Node launcher/runtime đọc khi khởi động.
38. Không; đây là API runtime config/switch riêng của .NET.
39. Không; biến đầu thuộc Env: process, biến sau là preference variable của PowerShell engine.
40. Không; các nguồn ấy có thể chứa token, đường dẫn hoặc thông tin nội bộ. Log source/presence và trạng thái validation đã lọc.

## 25. Tài liệu tham khảo

Các tài liệu chính thức sau giúp kiểm tra hành vi theo **đúng runtime, launcher và phiên bản**:

- [Java SE — System API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html): `System.getenv()`, `getProperty()`, `setProperty()` và `clearProperty()`.
- [Java SE — ProcessBuilder API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): environment và working directory của child process.
- [Java launcher — java command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-D`, `-cp`, `JDK_JAVA_OPTIONS` và JVM startup options.
- [OpenJDK JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330): source-file execution từ Java 11.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): thay đổi default charset từ JDK 18 và giới hạn tương thích.
- [Python — os.environ](https://docs.python.org/3/library/os.html#os.environ): môi trường của Python process.
- [Python — The initialization of the sys.path module search path](https://docs.python.org/3/library/sys_path_init.html): quy tắc xây dựng đường tìm module.
- [Node.js — process.env](https://nodejs.org/api/process.html#processenv): environment trong Node process.
- [Node.js — Command-line API](https://nodejs.org/api/cli.html): `NODE_OPTIONS` và startup options.
- [Microsoft Learn — Environment.GetEnvironmentVariable](https://learn.microsoft.com/en-us/dotnet/api/system.environment.getenvironmentvariable): .NET process environment và các overload.
- [Microsoft Learn — AppContext](https://learn.microsoft.com/en-us/dotnet/api/system.appcontext): runtime data và switches.
- [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): `Env:` provider, process/User/Machine scope.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): môi trường, JVM properties, daemon và tool configuration.
- [Maven — Configuring Maven](https://maven.apache.org/configure.html): environment/config của launcher và JVM Maven.
- [Dockerfile reference — ENV](https://docs.docker.com/reference/dockerfile/#env): biến environment trong image/container.

**Quan trọng:** Tài liệu của từng framework (Spring Boot, Gradle Test, Maven Surefire, .NET Configuration, Node framework) có **property sources, precedence và process boundaries riêng**. Không lấy một ví dụ Java thuần để kết luận mọi công cụ có cùng quy tắc ưu tiên.

## 26. Tổng kết

Hãy nhớ sơ đồ ngắn:

~~~text
SHELL / LAUNCHER
    |
    +-- Environment variable    -> child process nhận environment
    |                                  |
    |                                  +-- Java System.getenv()
    |                                  +-- Python os.environ
    |                                  +-- Node process.env
    |                                  +-- .NET Environment API
    |
    +-- CLI flags / JVM options -> runtime khởi tạo state riêng
                                      |
                                      +-- Java -D -> System.getProperty()
                                      +-- Python startup flags -> sys.flags/config
                                      +-- Node startup flags -> Node runtime behavior
                                      +-- .NET runtime config/AppContext
~~~

| Khi muốn... | Hãy dùng... |
|---|---|
| Truyền config cho child process độc lập với runtime | Environment được cấp lúc launch. |
| Đặt một Java property tùy chỉnh | `-Dkey=value` trước main class hoặc `System.setProperty` trong JVM, khi app hỗ trợ. |
| Đọc biến environment trong Java | `System.getenv("NAME")`. |
| Đọc property của JVM | `System.getProperty("key")`. |
| Cho Java tìm executable | `PATH`/đường dẫn tuyệt đối tới `java`. |
| Chọn JDK cho toolchain | Cấu hình tool/IDE và convention `JAVA_HOME` nếu tool hỗ trợ. |
| Cho Java tìm classes | `-cp`, module path hoặc cơ chế class loading thích hợp. |
| Cho Python tìm modules | Packaging/venv và cấu hình `sys.path`/`PYTHONPATH` đúng thời điểm. |
| Cho Node dùng một startup flag | `NODE_OPTIONS` hoặc CLI flag hợp lệ **trước khi start**. |
| Đọc effective config đáng tin cậy | Quy tắc precedence được tài liệu hóa, validate và xác minh tại process đích. |

**Kết luận:** **Biến môi trường** là cơ chế cấp dữ liệu cho **process**, còn **thuộc tính hệ thống của runtime** là cơ chế cấu hình do **runtime cụ thể** sở hữu. Chúng có thể tương tác thông qua một launcher hoặc framework nhưng **không tự đồng bộ**, không tự có cùng precedence và không có cùng hiệu lực khi bị thay đổi lúc chạy.

Trong script/CI/IDE/container, hãy xác định **executable nào đang chạy, process nào đang đọc, giá trị được đặt trước hay sau startup, nguồn nào được ưu tiên và liệu cấu hình đã được áp dụng thực sự chưa**. Đó là cách phân biệt một lỗi shell environment với một lỗi runtime property mà không sửa bừa PATH, profile hoặc các cài đặt toàn máy.
