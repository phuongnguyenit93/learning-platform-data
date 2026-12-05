# Đọc và điều chỉnh môi trường tiến trình con

## 1. Môi trường tiến trình là gì?

Mỗi tiến trình thường nhận một tập biến môi trường khi được khởi chạy. Các biến này là những cặp tên và giá trị dạng chuỗi, dùng để truyền cấu hình từ tiến trình cha sang tiến trình con mà không phải đưa mọi thông tin vào command line.

Ví dụ thường gặp:

- `PATH`: các thư mục hệ điều hành tìm executable.
- `HOME` hoặc `USERPROFILE`: thư mục người dùng.
- `LANG` và các biến locale: ngôn ngữ, quy tắc định dạng.
- `TEMP` hoặc `TMP`: thư mục tạm.
- `APP_MODE`: chế độ chạy do ứng dụng tự định nghĩa.
- `DATABASE_URL`: địa chỉ dịch vụ mà tiến trình con cần kết nối.

`ProcessBuilder` cho phép đọc và thay đổi môi trường sẽ được truyền cho tiến trình con. API `environment()` trả về một `Map<String, String>` có thể sửa đổi. Các thay đổi trên map này áp dụng cho những tiến trình được khởi chạy bằng builder đó.

Bài học tập trung vào cách đọc môi trường hiện tại, thêm/ghi đè/xóa biến, kiểm soát việc kế thừa, kiểm tra khác biệt giữa môi trường cha và con, và tránh lỗi phụ thuộc hệ điều hành. `ProcessBuilder` và API môi trường của nó có từ Java 5 và vẫn được dùng trong Java hiện đại.

Sau bài học, bạn có thể:

- Phân biệt `System.getenv()` và `ProcessBuilder.environment()`.
- Đọc, thêm, ghi đè và xóa biến môi trường của tiến trình con.
- Hiểu thời điểm cấu hình được áp dụng.
- Kiểm soát môi trường kế thừa hoặc xây dựng allowlist.
- Nhận biết khác biệt tên biến và đường dẫn giữa hệ điều hành.
- Phân biệt environment variable với system property.
- Tránh lỗi nội suy command và rò rỉ secret.
- Quản lý output, lỗi khởi chạy và vòng đời tiến trình.
- Viết ví dụ tương thích cú pháp Java 5.

## 2. Phân biệt System.getenv() và ProcessBuilder.environment()

Hai API có mục đích khác nhau:

| API | Phạm vi | Có sửa được không? |
| --- | --- | --- |
| `System.getenv()` | Môi trường của tiến trình Java hiện tại | Không; map chỉ đọc |
| `System.getenv(name)` | Đọc một biến môi trường của tiến trình hiện tại | Không có API setter tương ứng |
| `ProcessBuilder.environment()` | Môi trường sẽ được truyền cho tiến trình do builder khởi chạy | Có; map được phép sửa |

`System.getenv()` không phải nơi để thay đổi môi trường cha. Java không cung cấp API chuẩn để sửa môi trường của tiến trình hiện tại sau khi JVM đã chạy.

Mỗi `ProcessBuilder` được tạo với một bản sao môi trường hiện tại. Khi sửa map trả về bởi `environment()`, chương trình chỉ điều chỉnh cấu hình khởi chạy của builder đó. Nó không thay đổi `System.getenv()` và không cập nhật môi trường của shell hoặc ứng dụng đã khởi chạy JVM.

~~~java
import java.util.Map;

Map<String, String> current = System.getenv();
String path = System.getenv("PATH");

ProcessBuilder builder =
        new ProcessBuilder("some-tool", "--version");

Map<String, String> childEnvironment = builder.environment();
childEnvironment.put("APP_MODE", "test");

System.out.println(System.getenv("APP_MODE")); // không bị builder thay đổi
System.out.println(childEnvironment.get("APP_MODE")); // test
~~~

Tên biến `PATH` trong ví dụ minh họa cách đọc trên một số hệ điều hành. Trên hệ thống có quy tắc tên biến khác nhau, cần chú ý cách viết hoa/thường và tên biến thực tế.

## 3. Môi trường ban đầu được kế thừa từ đâu?

Khi tạo `ProcessBuilder`, môi trường của nó ban đầu được khởi tạo từ môi trường hiện tại của tiến trình Java. Điều này giúp tiến trình con thường nhận được các biến cần thiết như PATH, thư mục người dùng, locale và cấu hình runtime.

~~~java
ProcessBuilder builder =
        new ProcessBuilder("some-tool", "--version");

Map<String, String> environment = builder.environment();

String inheritedPath = environment.get("PATH");
String inheritedHome = environment.get("HOME");
~~~

Không nên giả định mọi hệ điều hành đều có cùng tên biến. Windows thường dùng `USERPROFILE` thay cho `HOME` trong một số cấu hình; các biến môi trường cũng có thể khác theo shell, tài khoản và cách dịch vụ được khởi chạy.

Môi trường được kế thừa là điểm bắt đầu thuận tiện, không phải hợp đồng rằng mọi biến sẽ luôn tồn tại. Luôn xử lý trường hợp `get(name)` trả về `null`.

## 4. Đọc một biến trong môi trường sẽ truyền cho tiến trình con

Dùng `get()` trên map môi trường để kiểm tra cấu hình trước khi gọi `start()`:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

Map<String, String> environment = builder.environment();
String mode = environment.get("APP_MODE");

if (mode == null || mode.length() == 0) {
    environment.put("APP_MODE", "default");
}
~~~

`get()` trả về `null` khi biến không có trong map. Chuỗi rỗng là một giá trị khác với biến không tồn tại. Nếu nghiệp vụ coi cả hai trường hợp là chưa cấu hình, hãy kiểm tra riêng như ví dụ.

Không dùng `System.getProperty("APP_MODE")` để đọc biến môi trường. System property và environment variable là hai cơ chế riêng:

- System property được đọc qua `System.getProperty()`, thường được truyền bằng tùy chọn JVM hoặc đặt trong tiến trình.
- Environment variable được đọc qua `System.getenv()` và được kế thừa từ môi trường hệ điều hành.

## 5. Thêm hoặc ghi đè biến bằng put()

Dùng `put(name, value)` để thêm biến mới hoặc thay giá trị đã có:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("report-tool", "--generate");

Map<String, String> environment = builder.environment();

environment.put("APP_MODE", "production");
environment.put("REPORT_FORMAT", "json");
environment.put("REPORT_TIMEOUT", "30");
~~~

Nếu tên biến đã tồn tại, giá trị cũ trong môi trường của builder được thay bằng giá trị mới. Việc ghi đè chỉ có hiệu lực với tiến trình được khởi chạy qua builder; nó không sửa môi trường của tiến trình Java cha.

Biến môi trường luôn được biểu diễn dưới dạng chuỗi. Nếu cấu hình là số, boolean hoặc enum, hãy chuyển sang chuỗi có quy ước rõ ràng và parse lại trong tiến trình con.

~~~java
int timeoutSeconds = 30;
boolean traceEnabled = false;

Map<String, String> environment = builder.environment();
environment.put("APP_TIMEOUT_SECONDS",
        String.valueOf(timeoutSeconds));
environment.put("APP_TRACE",
        String.valueOf(traceEnabled));
~~~

Không truyền object tùy ý rồi dựa vào `toString()` mặc định của nó. Hãy định nghĩa định dạng cấu hình ổn định, dễ kiểm tra và tương thích giữa các phiên bản chương trình.

## 6. Xóa biến bằng remove()

Dùng `remove(name)` khi tiến trình con không nên nhận một biến được kế thừa:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("build-tool", "package");

Map<String, String> environment = builder.environment();
environment.remove("UNWANTED_OPTION");
environment.remove("APP_DEBUG");
~~~

Nếu biến không tồn tại, `remove()` không gây lỗi và không làm thay đổi các biến khác.

Xóa một biến khỏi môi trường con có thể quan trọng khi biến đó làm thay đổi hành vi của chương trình, ví dụ biến bật chế độ debug, chỉ định cấu hình proxy hoặc chọn profile không mong muốn. Trước khi xóa, cần biết tiến trình con và các executable trung gian có phụ thuộc biến đó hay không.

Không xóa `PATH`, `SystemRoot`, thư mục tạm hoặc các biến runtime thiết yếu một cách tùy tiện. Tác động cụ thể phụ thuộc hệ điều hành và chương trình được chạy.

## 7. Kiểm tra môi trường trước khi khởi chạy

Có thể kiểm tra các biến bắt buộc và dừng sớm nếu cấu hình thiếu:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("deploy-tool", "--apply");

Map<String, String> environment = builder.environment();

String target = environment.get("DEPLOY_TARGET");
String token = environment.get("DEPLOY_TOKEN");

if (target == null || target.length() == 0) {
    throw new IllegalStateException(
            "Missing DEPLOY_TARGET environment variable");
}

if (token == null || token.length() == 0) {
    throw new IllegalStateException(
            "Missing DEPLOY_TOKEN environment variable");
}
~~~

Kiểm tra trước giúp lỗi cấu hình xuất hiện tại tiến trình cha với thông báo dễ hiểu, thay vì để tiến trình con thất bại sau khi khởi chạy.

Ví dụ chỉ minh họa cách kiểm tra sự hiện diện. Với secret như token, không ghi giá trị vào log, exception message, command line hoặc báo cáo chẩn đoán. Nếu cần kiểm tra, chỉ ghi trạng thái có/không hoặc mã định danh an toàn.

## 8. Thay đổi môi trường trước hay sau start?

Các thay đổi trên map cần được thực hiện trước khi gọi `start()` để ảnh hưởng đến tiến trình con đó.

~~~java
ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

builder.environment().put("APP_MODE", "batch");

Process first = builder.start();

// Thay đổi này chỉ ảnh hưởng các lần start tiếp theo từ builder.
builder.environment().put("APP_MODE", "interactive");

Process second = builder.start();
~~~

`first` đã được khởi chạy với cấu hình tại thời điểm gọi `start()`. Thay đổi map sau đó không sửa môi trường của tiến trình đang chạy. Lần `start()` tiếp theo dùng cấu hình mới của builder.

Một `ProcessBuilder` có thể được dùng để khởi chạy nhiều tiến trình với cùng cấu hình hoặc cấu hình được điều chỉnh giữa các lần gọi. Tuy nhiên, builder không được thiết kế để nhiều thread cùng sửa và khởi chạy mà không đồng bộ hóa. Nếu có nhiều luồng điều phối, hãy tạo builder riêng cho mỗi công việc hoặc bảo vệ toàn bộ thao tác cấu hình và start.

## 9. Ví dụ đầy đủ: cấu hình biến môi trường cho tiến trình con

Giả sử tiến trình cha cần khởi chạy một công cụ xử lý dữ liệu và truyền chế độ chạy, thư mục đầu vào cùng cờ bật log:

~~~java
import java.io.File;
import java.io.IOException;
import java.util.Map;

public class StartWorker {
    public static void main(String[] args) throws IOException {
        ProcessBuilder builder =
                new ProcessBuilder("worker-tool", "--process");

        Map<String, String> environment = builder.environment();
        environment.put("APP_MODE", "batch");
        environment.put("APP_INPUT_DIR", "data/incoming");
        environment.put("APP_TRACE", "false");

        builder.directory(new File("C:/jobs/current"));

        Process process = builder.start();
    }
}
~~~

Tên executable và đường dẫn trong ví dụ là minh họa. Khi triển khai, dùng executable có sẵn trên máy đích và đường dẫn hợp lệ cho hệ điều hành đó.

`directory()` thiết lập working directory của tiến trình con. Working directory không phải environment variable, nhưng thường được cấu hình cùng lúc vì chương trình con có thể đọc file tương đối từ thư mục làm việc.

Không nối một command string lớn rồi mong `ProcessBuilder` tự phân tích thành executable và đối số. Hãy truyền executable và từng đối số riêng biệt qua constructor hoặc `command(List<String>)`.

## 10. Tiến trình con đọc biến qua System.getenv()

Ở phía tiến trình con, đọc biến bằng `System.getenv(name)` như đọc môi trường của bất kỳ JVM nào:

~~~java
public class WorkerMain {
    public static void main(String[] args) {
        String mode = System.getenv("APP_MODE");
        String inputDir = System.getenv("APP_INPUT_DIR");
        String trace = System.getenv("APP_TRACE");

        if (mode == null) {
            mode = "default";
        }

        System.out.println("mode=" + mode);
        System.out.println("inputDir=" + inputDir);
        System.out.println("trace=" + trace);
    }
}
~~~

Nếu biến không được truyền hoặc bị xóa khỏi môi trường builder, `System.getenv(name)` ở tiến trình con có thể trả `null`.

Tiến trình con chỉ nhìn thấy môi trường mà hệ điều hành cung cấp lúc khởi chạy. Nó không thể đọc các thay đổi chưa được truyền từ builder, và cũng không thể thay đổi ngược môi trường của tiến trình cha.

## 11. Ví dụ Java-to-Java để kiểm tra môi trường

Có thể khởi chạy một lớp Java con bằng chính JVM đang dùng. Cách này tạo ví dụ độc lập với lệnh `env` trên Unix hoặc `set` trên Windows.

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.Map;

public class ParentProcess {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        String javaHome = System.getProperty("java.home");
        String executable = javaHome + File.separator
                + "bin" + File.separator + "java";

        String osName = System.getProperty("os.name");
        if (osName.toLowerCase().indexOf("windows") >= 0) {
            executable = executable + ".exe";
        }

        String classPath = System.getProperty("java.class.path");

        ProcessBuilder builder = new ProcessBuilder(
                executable,
                "-cp",
                classPath,
                "ChildProcess");

        Map<String, String> environment = builder.environment();
        environment.put("APP_MODE", "integration-test");
        environment.put("APP_REGION", "ap-southeast");

        builder.redirectErrorStream(true);

        Process process = builder.start();
        BufferedReader reader = new BufferedReader(
                new InputStreamReader(process.getInputStream()));

        try {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        } finally {
            reader.close();
        }

        int exitCode = process.waitFor();
        System.out.println("exitCode=" + exitCode);
    }
}
~~~

Lớp con:

~~~java
public class ChildProcess {
    public static void main(String[] args) {
        System.out.println("APP_MODE="
                + System.getenv("APP_MODE"));
        System.out.println("APP_REGION="
                + System.getenv("APP_REGION"));
    }
}
~~~

Biên dịch hai lớp vào cùng classpath rồi chạy `ParentProcess`. Tiến trình cha truyền hai biến; tiến trình con đọc chúng bằng `System.getenv()`.

Ví dụ dùng `redirectErrorStream(true)` để gộp stderr vào stdout, giúp chỉ cần đọc một stream. Trong ứng dụng thật, phải tiêu thụ output của tiến trình con đủ sớm. Nếu để stdout hoặc stderr đầy bộ đệm trong khi cha đang chờ `waitFor()`, tiến trình con có thể bị chặn khi ghi và tạo deadlock.

## 12. Kế thừa toàn bộ hay xây dựng môi trường tối thiểu?

Mặc định, ProcessBuilder bắt đầu từ bản sao môi trường của tiến trình cha. Đây thường là lựa chọn phù hợp vì tiến trình con cần PATH, locale, thư mục tạm hoặc cấu hình runtime.

Map môi trường cũng cho phép `clear()` để loại bỏ toàn bộ biến rồi thêm lại danh sách cho phép:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("controlled-worker", "--run");

Map<String, String> environment = builder.environment();
environment.clear();

environment.put("APP_MODE", "isolated");
environment.put("APP_INPUT", "input.dat");
~~~

Đây là ví dụ minh họa kỹ thuật, không phải cấu hình an toàn có thể áp dụng cho mọi chương trình. Nhiều executable cần các biến hệ thống để được khởi chạy hoặc hoạt động đúng. Trên Windows, chẳng hạn, môi trường có thể cần biến hệ thống như `SystemRoot`; các chương trình khác có thể cần PATH, HOME, TEMP, locale hoặc biến runtime.

Nếu cần môi trường tối thiểu, lập danh sách allowlist dựa trên tài liệu của executable, hệ điều hành và môi trường triển khai. Kiểm thử trên đúng hệ điều hành đích. Đừng xóa toàn bộ biến chỉ để "làm sạch" mà không xác minh phụ thuộc.

## 13. Tên biến và khác biệt giữa các hệ điều hành

Tên biến môi trường không có cùng quy tắc ở mọi hệ điều hành:

- Một số hệ thống phân biệt chữ hoa và chữ thường.
- Windows thường xử lý tên biến không phân biệt hoa/thường.
- Tên biến chuẩn và biến riêng của ứng dụng có thể khác nhau giữa môi trường triển khai.
- Giá trị thường là chuỗi, nhưng quy ước đường dẫn và dấu phân cách phụ thuộc hệ điều hành.

Không tạo hai biến chỉ khác nhau ở cách viết hoa, ví dụ `PATH` và `Path`, rồi kỳ vọng chúng tồn tại độc lập trên mọi nền tảng.

Với biến do ứng dụng định nghĩa, chọn một cách viết nhất quán, thường dùng chữ hoa và dấu gạch dưới như `APP_MODE` hoặc `SERVICE_ENDPOINT`. Đọc cùng một tên ở cả tiến trình cha và con.

Đường dẫn trong giá trị cũng cần theo hệ điều hành. Dùng `File.separator` để tạo đường dẫn cục bộ trong Java; không ghép đường dẫn Windows rồi truyền sang môi trường Unix hoặc ngược lại.

## 14. Quy tắc giá trị và lỗi khi sửa map môi trường

Map do `environment()` trả về có thể sửa đổi, nhưng hệ điều hành có giới hạn riêng đối với tên và giá trị biến môi trường.

Cần lưu ý:

- Không truyền tên hoặc giá trị `null`.
- Không giả định mọi chuỗi Java đều được hệ điều hành chấp nhận làm tên/giá trị môi trường.
- Một số tên hoặc giá trị không hợp lệ có thể khiến thao tác map hoặc `start()` ném `IllegalArgumentException`.
- Nền tảng không hỗ trợ thao tác môi trường có thể ném `UnsupportedOperationException`.
- Giá trị môi trường thường có giới hạn kích thước tổng; giới hạn phụ thuộc hệ điều hành.

~~~java
ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

Map<String, String> environment = builder.environment();

String value = "batch";
if (value != null) {
    environment.put("APP_MODE", value);
}

environment.remove("APP_OLD_MODE");
~~~

Không bắt mọi `RuntimeException` rồi bỏ qua. Hãy xử lý lỗi cấu hình tại nơi biết rõ biến nào đang được đặt và báo tên biến, không ghi giá trị nhạy cảm.

## 15. Environment variable không phải System property

Hai cơ chế thường bị dùng nhầm:

~~~java
System.setProperty("app.mode", "test");
String property = System.getProperty("app.mode");

ProcessBuilder builder =
        new ProcessBuilder("worker-tool", "--run");

builder.environment().put("APP_MODE", "test");
String variable = builder.environment().get("APP_MODE");
~~~

`System.setProperty()` thay đổi system properties trong JVM hiện tại. `ProcessBuilder.environment().put()` thay đổi môi trường được truyền cho tiến trình con.

System property không tự động trở thành environment variable. Environment variable cũng không tự động trở thành system property. Nếu chương trình con cần một giá trị, phải truyền nó theo đúng kênh mà chương trình con đọc.

Với tiến trình con cũng là Java, có thể truyền cấu hình qua `-Dname=value` trên command line để tạo system property cho JVM con; hoặc truyền qua environment rồi đọc bằng `System.getenv()`. Chọn một giao ước rõ ràng, tránh truyền trùng lặp mà không có quy tắc ưu tiên.

## 16. Environment variable không tự được nội suy trong command

`ProcessBuilder` nhận danh sách executable và đối số. Nó không tự mở rộng placeholder như `$HOME` hoặc `%APP_MODE%`.

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "some-tool",
        "--output",
        "$APP_OUTPUT");

builder.environment().put("APP_OUTPUT", "result.txt");
~~~

Trong ví dụ, đối số cuối vẫn là chuỗi `$APP_OUTPUT`. Chỉ shell mới có cú pháp nội suy riêng, và cú pháp khác nhau giữa shell Unix và Windows.

Nếu thật sự cần shell, phải gọi shell như một executable riêng và truyền script/đối số theo quy tắc quoting của shell đó. Tuy nhiên, việc ghép dữ liệu không tin cậy vào script shell có thể tạo command injection. Với lệnh thông thường, truyền executable và từng argument riêng, còn cấu hình thì truyền qua environment map hoặc file cấu hình.

## 17. PATH và executable cần được xử lý cẩn thận

Biến PATH thường được hệ điều hành dùng để tìm executable khi command chỉ là tên ngắn. Có thể điều chỉnh PATH trong môi trường con, nhưng cách tìm executable và thời điểm hệ điều hành tra cứu có thể khác theo nền tảng.

Đối với executable quan trọng, nên xác định đường dẫn đầy đủ đã được cấu hình hoặc kiểm tra trong deployment. Đừng phụ thuộc vào PATH do người dùng không tin cậy cung cấp.

Nếu cần thêm thư mục vào PATH, phải giữ nguyên phần giá trị hiện tại và dùng dấu phân cách theo hệ điều hành. Không hardcode dấu `:` của Unix hoặc `;` của Windows mà không kiểm tra platform.

~~~java
String separator = File.pathSeparator;
Map<String, String> environment = builder.environment();

String oldPath = environment.get("PATH");
String extraDirectory = "tools/bin";

if (oldPath == null || oldPath.length() == 0) {
    environment.put("PATH", extraDirectory);
} else {
    environment.put("PATH",
            extraDirectory + separator + oldPath);
}
~~~

Đây là mẫu minh họa. Trên Windows, tên biến có thể được hiển thị dưới dạng `Path` thay vì `PATH`; cần kiểm tra map và quy tắc nền tảng trước khi thay đổi để tránh tạo tên trùng hoặc ghi đè ngoài ý muốn.

## 18. Không đưa secret vào log hoặc command line

Environment variable thuận tiện để truyền cấu hình, nhưng không phải kho bí mật. Giá trị có thể xuất hiện trong công cụ chẩn đoán tiến trình, dump môi trường, log debug, script wrapper hoặc được tiến trình con kế thừa tiếp.

Khi truyền token, password hoặc credential:

- Không in toàn bộ map `environment()` ra log.
- Không nối secret vào command string hoặc exception message.
- Hạn chế quyền truy cập tài khoản chạy tiến trình và máy chủ.
- Chỉ truyền biến cần thiết cho đúng tiến trình con.
- Xóa biến khỏi builder sau khi không cần cho các lần khởi chạy tiếp theo, nếu builder còn được tái sử dụng.
- Ưu tiên cơ chế secret chuyên dụng hoặc file/pipe có quyền truy cập phù hợp khi yêu cầu bảo mật cao.

Xóa biến khỏi builder không thu hồi giá trị mà tiến trình con đã nhận, không xóa bản sao mà tiến trình con đã đọc và không bảo đảm xóa khỏi bộ nhớ. Vì vậy, không coi `remove()` là thao tác thu hồi secret.

## 19. Không chia sẻ ProcessBuilder mutable giữa các thread

`ProcessBuilder` và map môi trường của nó không được đồng bộ hóa tự động. Nếu hai thread cùng sửa biến hoặc gọi `start()` trên một builder, cấu hình có thể bị xen kẽ ngoài dự kiến.

Mẫu dễ kiểm soát là tạo builder riêng cho mỗi lần chạy:

~~~java
public Process startWorker(String mode)
        throws IOException {

    ProcessBuilder builder =
            new ProcessBuilder("worker-tool", "--run");

    builder.environment().put("APP_MODE", mode);

    return builder.start();
}
~~~

Mỗi lời gọi tạo một builder độc lập. Nếu cần tái sử dụng một builder chung, phải đồng bộ hóa toàn bộ đoạn cấu hình và `start()`, không chỉ riêng lời gọi `put()`.

Không nhầm việc map cho phép sửa đổi với việc map an toàn cho truy cập đồng thời.

## 20. Xử lý lỗi và vòng đời tiến trình

`start()` có thể thất bại nếu executable không tồn tại, không thể thực thi, working directory không hợp lệ hoặc cấu hình môi trường bị hệ điều hành từ chối. Phương thức này ném `IOException` cho lỗi khởi chạy và có thể phát sinh lỗi runtime với cấu hình không hợp lệ.

Sau khi start thành công, tiến trình có vòng đời riêng:

- Đọc stdout/stderr nếu cần kết quả hoặc chẩn đoán.
- Đóng stream sau khi đọc xong.
- Gọi `waitFor()` khi cần chờ tiến trình kết thúc.
- Kiểm tra exit code để xác định thành công theo hợp đồng của executable.
- Nếu công việc bị hủy, dùng cơ chế kết thúc tiến trình phù hợp và giải phóng tài nguyên.

Không gọi `waitFor()` trước khi xử lý output nếu tiến trình con có thể ghi nhiều dữ liệu vào pipe. Bộ đệm pipe có giới hạn; nếu đầy, tiến trình con bị chặn khi ghi và tiến trình cha lại đang chờ nó kết thúc.

Ví dụ Java-to-Java ở phần trên gộp stderr vào stdout rồi đọc đến EOF trước khi gọi waitFor. Với ứng dụng có output lớn hoặc cần giữ riêng hai stream, cần tiêu thụ đồng thời cả stdout và stderr bằng các luồng đọc riêng.

## 21. Kiểm thử môi trường tiến trình con

Một bài kiểm thử nên xác minh kết quả quan sát từ tiến trình con, không chỉ kiểm tra map trong builder.

Các trường hợp cần có:

1. Biến mới được thêm xuất hiện trong `System.getenv()` của tiến trình con.
2. Biến đã có được ghi đè đúng giá trị.
3. Biến bị remove không còn trong môi trường con, nếu không có nguồn khác thêm lại.
4. Biến không tồn tại được xử lý như `null`.
5. Giá trị rỗng được phân biệt với biến không tồn tại.
6. Môi trường mặc định vẫn giữ các biến hệ thống cần thiết.
7. Tên biến hoạt động đúng trên Windows và Unix-like.
8. Đường dẫn và PATH dùng đúng dấu phân cách nền tảng.
9. Tiến trình con nhận giá trị đúng ngay cả khi builder được tái sử dụng.
10. Lỗi executable hoặc working directory được báo rõ.
11. Output lớn không làm tiến trình cha/con deadlock.
12. Secret không xuất hiện trong log kiểm thử hoặc báo cáo lỗi.

Test tích hợp nên chạy trên các hệ điều hành mà sản phẩm hỗ trợ. Môi trường của CI runner, service account và shell tương tác có thể khác nhau; không giả định máy local đại diện cho production.

## 22. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách làm phù hợp |
| --- | --- | --- |
| Dùng `System.getenv()` để thay đổi môi trường cha | Map không sửa được | Sửa `ProcessBuilder.environment()` trước start |
| Nhầm environment variable với system property | Tiến trình con không đọc được cấu hình mong đợi | Thống nhất kênh truyền và API đọc |
| Sửa map sau `start()` rồi mong child đang chạy đổi giá trị | Tiến trình hiện tại không nhận cập nhật | Cấu hình trước mỗi lần start |
| Nghĩ ProcessBuilder tự nội suy `$VAR` hoặc `%VAR%` | Đối số giữ nguyên placeholder | Dùng API đọc biến trong child hoặc shell có chủ đích |
| Xóa toàn bộ environment mà không kiểm tra | Executable hoặc runtime có thể không chạy | Dùng allowlist và giữ biến hệ thống cần thiết |
| Ghi đè PATH bằng một thư mục | Không tìm thấy executable/phụ thuộc | Giữ giá trị cũ và dùng separator theo platform |
| Giả định tên biến phân biệt hoa/thường giống nhau | Cấu hình khác giữa hệ điều hành | Chuẩn hóa tên và kiểm tra nền tảng |
| In toàn bộ environment ra log | Lộ token hoặc thông tin nhạy cảm | Chỉ log tên biến/trạng thái |
| Truyền secret rồi nghĩ remove thu hồi nó | Child đã nhận hoặc sao chép secret | Hạn chế phạm vi và dùng cơ chế secret phù hợp |
| Chia sẻ builder giữa nhiều thread | Cấu hình bị xen kẽ | Builder riêng hoặc đồng bộ hóa |
| Chờ waitFor trước khi đọc pipe | Deadlock khi buffer đầy | Tiêu thụ stdout/stderr trước hoặc đồng thời |
| Chỉ kiểm tra map của cha | Không phát hiện lỗi truyền sang child | Kiểm thử tích hợp bằng cách đọc System.getenv trong child |

## 23. Bài tập thực hành

Một ứng dụng Java cần khởi chạy tiến trình con để tạo báo cáo. Tiến trình con yêu cầu ba biến `APP_MODE`, `APP_OUTPUT_DIR` và `APP_TRACE`. Nó cũng kế thừa một biến `APP_DEBUG` từ môi trường cha nhưng không được phép bật debug khi chạy production.

**Câu hỏi:**

1. Dùng API nào để lấy map môi trường của ProcessBuilder?
2. Làm thế nào thêm `APP_MODE=production`?
3. Làm thế nào thêm thư mục output và cờ trace?
4. Làm thế nào xóa `APP_DEBUG` khỏi môi trường con?
5. Vì sao `System.getenv()` trong tiến trình cha không thay đổi sau các thao tác trên?
6. Tiến trình con đọc `APP_MODE` bằng API nào?
7. Nếu gọi `start()` rồi mới thay đổi `APP_MODE`, tiến trình đã chạy có nhận giá trị mới không?
8. Vì sao không nên gọi `environment().clear()` mà không giữ lại biến hệ thống?
9. Làm thế nào nối thêm thư mục vào PATH theo nền tảng?
10. Vì sao không nên ghi toàn bộ environment map vào log?
11. `ProcessBuilder` có tự thay `$APP_OUTPUT_DIR` trong command argument không?
12. Vì sao cần đọc output trước hoặc đồng thời với việc chờ tiến trình kết thúc?

### Đáp án định hướng

1. `builder.environment()`.
2. `builder.environment().put("APP_MODE", "production")`.
3. Dùng `put()` với giá trị chuỗi đã được quy ước.
4. Gọi `builder.environment().remove("APP_DEBUG")`.
5. Map của builder là cấu hình riêng cho tiến trình con; Java không sửa environment của tiến trình cha.
6. `System.getenv("APP_MODE")`.
7. Không. Thay đổi chỉ áp dụng cho lần start tiếp theo.
8. Tiến trình con có thể cần PATH, SystemRoot, HOME, TEMP hoặc biến runtime.
9. Dùng `File.pathSeparator`, giữ giá trị PATH cũ và kiểm tra cách viết tên biến trên OS.
10. Map có thể chứa token, password hoặc thông tin nhạy cảm.
11. Không. ProcessBuilder truyền nguyên argument; shell mới có cơ chế nội suy riêng.
12. Pipe có buffer giới hạn; child có thể bị chặn khi ghi nếu parent chờ mà không đọc.

## 24. Checklist trước khi khởi chạy tiến trình con

Trước khi gọi `start()`, kiểm tra:

1. **Command:** executable và từng argument đã tách riêng chưa?
2. **Environment source:** builder có kế thừa môi trường đúng từ tiến trình cha không?
3. **Required variables:** biến bắt buộc đã có và không rỗng chưa?
4. **Overrides:** các biến cần ghi đè đã được đặt trước start chưa?
5. **Removal:** biến không mong muốn đã được xóa đúng tên chưa?
6. **Parent isolation:** có hiểu thay đổi chỉ tác động môi trường child không?
7. **Platform:** tên biến, PATH separator và đường dẫn có phù hợp OS không?
8. **Minimum environment:** nếu clear map, đã giữ các biến hệ thống cần thiết chưa?
9. **Secrets:** có tránh log và truyền thừa secret không?
10. **Shell:** có tránh nội suy hoặc ghép lệnh từ dữ liệu không tin cậy không?
11. **Concurrency:** builder có bị chia sẻ mutable giữa các thread không?
12. **Output:** stdout/stderr có được tiêu thụ để tránh deadlock không?
13. **Failure:** IOException, cấu hình sai và exit code có được xử lý không?
14. **Tests:** đã xác minh biến thực sự xuất hiện trong tiến trình con trên OS mục tiêu chưa?

`ProcessBuilder.environment()` cung cấp map có thể sửa để cấu hình môi trường cho tiến trình con. Hãy đọc và đặt biến trước `start()`, phân biệt môi trường con với `System.getenv()` của tiến trình cha, và kiểm thử khác biệt tên biến/đường dẫn theo hệ điều hành. Môi trường là kênh cấu hình hữu ích nhưng không phải kho bí mật; cần giới hạn biến được truyền, tránh ghi secret vào log và quản lý vòng đời tiến trình cùng các stream cẩn thận. Đây là cách dùng vẫn thiết thực trong Java hiện đại.

