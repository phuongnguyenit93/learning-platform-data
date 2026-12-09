# Biến môi trường, tệp cấu hình và tham số khởi động

Một chương trình thường cần nhận những giá trị thay đổi theo môi trường hoặc theo lần chạy: cổng mạng, địa chỉ dịch vụ phụ thuộc, mức ghi log, đường dẫn lưu dữ liệu, giới hạn kết nối hay chế độ hoạt động. Nếu viết cứng các giá trị này vào mã nguồn, mỗi môi trường có thể cần một bản build riêng và việc thay đổi vận hành trở nên khó kiểm soát.

Ba cách truyền cấu hình phổ biến là **biến môi trường**, **tệp cấu hình** và **tham số khởi động**. Chúng đều cung cấp đầu vào cho chương trình, nhưng phù hợp với những loại dữ liệu và vòng đời khác nhau. Thiết kế tốt cần quy định nguồn nào có thẩm quyền, cách kết hợp giá trị, cách xác thực, cách bảo vệ bí mật và khi nào thay đổi có hiệu lực.

Trong lập trình khai báo, cấu hình là một phần của mô tả hành vi mong muốn: người vận hành chọn các thuộc tính như cổng, số kết nối hoặc chế độ chạy; chương trình đọc chúng và thực hiện theo hợp đồng đã định nghĩa. Tuy nhiên, một file cấu hình ứng dụng không tự động trở thành hệ thống desired-state có controller. Nó chỉ là đầu vào cho chương trình trừ khi có thành phần khác liên tục đối chiếu và điều chỉnh trạng thái.

## 1. Vì sao cần tách cấu hình khỏi mã nguồn?

Giả sử một dịch vụ Java cần kết nối cơ sở dữ liệu. Khi chạy trên máy phát triển, nó dùng database cục bộ; khi chạy ở môi trường kiểm thử, nó dùng database kiểm thử; khi triển khai thật, nó dùng endpoint và credential riêng.

Nếu viết cứng:

~~~java
String jdbcUrl = "jdbc:postgresql://localhost:5432/app";
String username = "app_user";
String password = "dev-password";
~~~

thì mã nguồn gắn chặt với một môi trường. Khi triển khai nơi khác, người phát triển phải sửa mã hoặc tạo nhánh build riêng. Cách này dễ làm lộ bí mật và gây khác biệt giữa các bản build.

Thay vào đó, chương trình có thể nhận cấu hình bên ngoài:

~~~java
String jdbcUrl = System.getenv("APP_DB_URL");
String username = System.getenv("APP_DB_USERNAME");
String password = System.getenv("APP_DB_PASSWORD");
~~~

Mã nguồn vẫn giữ cùng một logic, còn giá trị được cung cấp lúc chạy. Cùng một artifact có thể được triển khai ở nhiều môi trường với cấu hình phù hợp.

Tách cấu hình giúp:

- Dùng cùng một bản build cho nhiều môi trường.
- Thay đổi cổng, endpoint và giới hạn mà không biên dịch lại ứng dụng.
- Quản lý cấu hình bằng quy trình review và version control.
- Tách quyền phát triển mã khỏi quyền quản lý thông tin triển khai.
- Kiểm thử các tổ hợp cấu hình khác nhau.
- Tránh đưa mật khẩu hoặc token vào repository.

Không phải mọi thứ đều là cấu hình. Logic nghiệp vụ, thuật toán và quy tắc xử lý cốt lõi nên thuộc về mã nguồn; giá trị phụ thuộc môi trường hoặc vận hành thường thuộc về cấu hình.

## 2. Ba kênh cấu hình phổ biến

| Kênh | Cách truyền | Phù hợp với | Điểm cần chú ý |
|---|---|---|---|
| Biến môi trường | Tên và giá trị trong môi trường của tiến trình | Endpoint, chế độ chạy, cờ triển khai, tham chiếu secret | Thường là chuỗi; tiến trình nhận giá trị tại thời điểm khởi chạy |
| Tệp cấu hình | JSON, YAML, TOML, properties hoặc định dạng riêng | Nhóm thiết lập có cấu trúc, danh sách, nhiều cấp | Cần quản lý đường dẫn, quyền đọc, schema và reload |
| Tham số khởi động | Đối số dòng lệnh hoặc system property | Ghi đè cho một lần chạy, chế độ chẩn đoán, cờ vận hành | Có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình |

Ba kênh không loại trừ nhau. Một ứng dụng có thể đọc giá trị mặc định từ file, nhận endpoint từ biến môi trường và cho phép tham số dòng lệnh ghi đè một giá trị trong lần chạy đặc biệt.

Điều quan trọng là ứng dụng phải có quy tắc rõ ràng khi cùng một thuộc tính xuất hiện ở nhiều nơi.

## 3. Biến môi trường

Biến môi trường (environment variable) là cặp tên/giá trị được tiến trình nhận từ môi trường mà nó được khởi chạy. Hệ điều hành và shell cung cấp cơ chế để tiến trình đọc các giá trị này.

Trên Linux hoặc macOS:

~~~bash
export APP_ENV=staging
export APP_HTTP_PORT=8080
export APP_LOG_LEVEL=INFO
java -jar app.jar
~~~

Trên PowerShell:

~~~powershell
$env:APP_ENV = "staging"
$env:APP_HTTP_PORT = "8080"
$env:APP_LOG_LEVEL = "INFO"
java -jar app.jar
~~~

Ứng dụng Java có thể đọc:

~~~java
String environment = System.getenv("APP_ENV");
String portText = System.getenv("APP_HTTP_PORT");
String logLevel = System.getenv("APP_LOG_LEVEL");
~~~

### 3.1. Đặc điểm của biến môi trường

- Tên biến thường viết hoa và dùng dấu gạch dưới để phân tách từ.
- Giá trị được truyền dưới dạng chuỗi; ứng dụng phải chuyển sang kiểu cần thiết.
- Tiến trình con thường kế thừa môi trường từ tiến trình cha khi được tạo, trừ khi môi trường bị thay đổi hoặc lọc.
- Thay đổi biến trong shell sau khi ứng dụng đã chạy không tự cập nhật môi trường của tiến trình đang chạy.
- Phạm vi và cách cấu hình biến phụ thuộc hệ điều hành, shell, container runtime hoặc nền tảng triển khai.

Ví dụ, nếu ứng dụng đã khởi chạy với APP_HTTP_PORT=8080, việc gõ lệnh export APP_HTTP_PORT=9090 trong một terminal khác không thay đổi giá trị mà tiến trình đang chạy đã nhận. Muốn tiến trình nhận giá trị mới, thường phải khởi động lại hoặc dùng một cơ chế reload riêng do ứng dụng hỗ trợ.

### 3.2. Quy ước đặt tên

Nên dùng prefix riêng để tránh xung đột:

~~~text
APP_HTTP_PORT
APP_DB_URL
APP_DB_POOL_SIZE
APP_FEATURE_NEW_CHECKOUT
~~~

Tên nên phản ánh ý nghĩa và có quy ước nhất quán. Tránh những tên quá chung như PORT, DEBUG hoặc URL nếu tiến trình chạy trong môi trường có nhiều ứng dụng.

### 3.3. Giá trị rỗng, không tồn tại và giá trị mặc định

Ba trạng thái sau có thể mang ý nghĩa khác nhau:

1. Biến không tồn tại.
2. Biến tồn tại nhưng có chuỗi rỗng.
3. Biến tồn tại với giá trị cụ thể.

Ví dụ:

~~~java
String raw = System.getenv("APP_LOG_LEVEL");

if (raw == null) {
    // Không được cung cấp.
} else if (raw.isBlank()) {
    // Có cung cấp nhưng rỗng.
} else {
    // Có giá trị cần phân tích.
}
~~~

Không nên tự động coi chuỗi rỗng là giá trị mặc định nếu điều đó có thể che giấu lỗi cấu hình. Hãy quy định rõ trường nào được phép rỗng và trường nào bắt buộc có giá trị.

Phương thức String.isBlank() có từ Java 11. Với dự án Java 8, có thể dùng raw.trim().isEmpty() nếu quy tắc khoảng trắng cần kiểm tra phù hợp với trim(); nếu cần xử lý đầy đủ khoảng trắng Unicode, hãy dùng một hàm chuẩn hóa được định nghĩa riêng.

## 4. Tệp cấu hình

Tệp cấu hình gom các giá trị liên quan vào một tài liệu có cấu trúc. Nó phù hợp khi ứng dụng có nhiều nhóm thiết lập, cấu hình lồng nhau, danh sách hoặc nhiều profile.

Ví dụ YAML:

~~~yaml
application:
  name: order-service
  environment: staging

http:
  host: 0.0.0.0
  port: 8080
  request-timeout-ms: 3000

database:
  url: jdbc:postgresql://db.internal:5432/orders
  pool:
    minimum-size: 2
    maximum-size: 12

logging:
  level: INFO
~~~

Ví dụ JSON cho một phần cấu trúc trên:

~~~json
{
  "application": {
    "name": "order-service",
    "environment": "staging"
  },
  "http": {
    "host": "0.0.0.0",
    "port": 8080
  },
  "logging": {
    "level": "INFO"
  }
}
~~~

Các định dạng phổ biến:

| Định dạng | Đặc điểm | Thường phù hợp với |
|---|---|---|
| Properties | Phẳng, đơn giản, quen thuộc trong Java | Thiết lập ít cấp hoặc ứng dụng Java truyền thống |
| YAML | Dễ đọc, hỗ trợ cấu trúc lồng nhau và danh sách | Cấu hình dịch vụ, manifest, profile |
| JSON | Cấu trúc rõ, hệ sinh thái parser rộng | API, cấu hình trao đổi giữa công cụ |
| TOML | Có section và kiểu dữ liệu tương đối rõ | Cấu hình ứng dụng và công cụ |

Không có định dạng nào tự làm cấu hình an toàn hoặc đúng. Tính an toàn phụ thuộc parser, schema, quyền truy cập, cách xử lý giá trị và quy trình triển khai.

### 4.1. Đường dẫn tệp cấu hình

Ứng dụng cần xác định rõ cách tìm file:

- Đường dẫn tuyệt đối do môi trường triển khai cung cấp.
- Đường dẫn tương đối theo working directory.
- Đường dẫn mặc định nằm trong thư mục cấu hình chuẩn.
- File được mount từ secret/config store hoặc volume.

Đường dẫn tương đối có thể gây lỗi khi ứng dụng được chạy từ một working directory khác. Nếu đường dẫn quan trọng, nên truyền nó rõ ràng hoặc chuẩn hóa dựa trên một thư mục gốc đã biết.

Không nên giả định file cấu hình luôn nằm cạnh file JAR. Khi đóng gói vào container, vị trí file có thể là một mount path độc lập.

### 4.2. Một file hay nhiều file?

Có thể chia file theo trách nhiệm:

~~~text
config/
  application.yaml
  logging.yaml
  features.yaml
~~~

Chia file giúp phân quyền và review theo nhóm, nhưng làm tăng số nguồn cần đọc và quy tắc kết hợp. Nếu một thuộc tính có thể xuất hiện trong nhiều file, cần quy định thứ tự nạp và cách xử lý khóa trùng.

## 5. Tham số khởi động

Tham số khởi động (startup parameter hoặc command-line argument) được truyền khi tạo tiến trình. Chúng hữu ích cho việc ghi đè cấu hình trong một lần chạy hoặc bật chế độ đặc biệt.

Ví dụ:

~~~bash
java -jar app.jar --http.port=9090 --logging.level=DEBUG
~~~

Một chương trình Java thuần nhận đối số qua tham số args của main:

~~~java
public final class Main {
    public static void main(String[] args) {
        for (String arg : args) {
            System.out.println(arg);
        }
    }
}
~~~

Ứng dụng cần một parser đối số để chuyển chuỗi như --http.port=9090 thành tên và giá trị. Cú pháp --key=value, --key value, cờ Boolean và cách xử lý đối số lặp lại là quy ước của ứng dụng hoặc framework, không phải một chuẩn bắt buộc của Java.

### 5.1. Phân biệt tham số JVM và tham số ứng dụng

Khi chạy Java, có thể truyền đối số cho chính JVM và cho ứng dụng:

~~~bash
java -Xms256m -Xmx1g -Dapp.mode=staging -jar app.jar --http.port=9090
~~~

- -Xms256m và -Xmx1g là tùy chọn JVM, đặt kích thước heap ban đầu và tối đa.
- -Dapp.mode=staging tạo system property của JVM.
- --http.port=9090 là đối số ứng dụng sau tên JAR; main(String[] args) nhận nó.

Vị trí -D quan trọng: nó phải nằm trong phần tùy chọn JVM trước -jar hoặc tên lớp chính. Chuỗi sau -jar app.jar được chuyển cho ứng dụng.

Java đọc hai nguồn này bằng API khác nhau:

~~~java
String mode = System.getProperty("app.mode");
String port = System.getenv("APP_HTTP_PORT");
~~~

Đối số ứng dụng thì có trong args hoặc được framework phân tích. Không nên nhầm system property với biến môi trường: chúng có cách đặt, phạm vi và cơ chế kế thừa khác nhau.

### 5.2. Khi nào dùng tham số dòng lệnh?

Phù hợp khi:

- Cần chạy một tác vụ một lần với một đầu vào khác mặc định.
- Muốn ghi đè cổng hoặc profile khi khởi động.
- Cần bật chế độ kiểm tra, migration hoặc xuất báo cáo.
- Công cụ được gọi từ shell hoặc pipeline và cần giao diện rõ ràng.

Không nên đưa một lượng lớn cấu hình lồng nhau hoặc bí mật dài vào dòng lệnh. Dòng lệnh có thể được lưu trong shell history, log của pipeline hoặc hiển thị trong danh sách tiến trình tùy hệ điều hành và quyền truy cập.

## 6. Thứ tự ưu tiên khi nhiều nguồn cùng cung cấp giá trị

Một thuộc tính có thể xuất hiện trong file mặc định, file theo môi trường, biến môi trường và tham số dòng lệnh. Nếu không có quy tắc precedence (thứ tự ưu tiên), kết quả có thể khó dự đoán.

Một quy ước thường dùng là:

\[
\text{CLI} > \text{Environment} > \text{External file} > \text{Packaged defaults}
\]

Nghĩa là tham số dòng lệnh ghi đè biến môi trường; biến môi trường ghi đè file bên ngoài; file bên ngoài ghi đè giá trị mặc định được đóng gói trong ứng dụng.

Đây chỉ là một chính sách ví dụ, không phải quy tắc chung của mọi framework. Có hệ thống đọc file profile sau file chính, có hệ thống ưu tiên system properties cao hơn biến môi trường, và có hệ thống cho phép import file theo thứ tự. Phải đọc tài liệu framework hoặc tự định nghĩa hợp đồng rõ ràng.

### 6.1. Ví dụ cùng một khóa ở nhiều nguồn

Giả sử thuộc tính http.port có các giá trị:

| Nguồn | Giá trị |
|---|---:|
| Giá trị mặc định trong ứng dụng | 8080 |
| File application-staging.yaml | 8081 |
| Biến APP_HTTP_PORT | 8082 |
| Tham số --http.port=9090 | 9090 |

Với chính sách CLI > Environment > File > Default, kết quả cuối cùng là 9090. Nếu không có tham số CLI, kết quả là 8082; nếu không có biến môi trường, kết quả là 8081.

### 6.2. Phân biệt không có giá trị với ghi đè bằng rỗng

Giả sử file có:

~~~yaml
database:
  schema: orders
~~~

Nếu biến môi trường APP_DATABASE_SCHEMA không tồn tại, ứng dụng có thể dùng orders. Nếu biến tồn tại nhưng rỗng, có thể đó là cấu hình sai hoặc một yêu cầu có chủ đích để xóa giá trị. Không nên để hành vi này phụ thuộc vào phép kiểm tra truthy mơ hồ.

Với mỗi khóa, cần xác định:

- Không có khóa thì dùng default nào?
- Giá trị null có được phép không?
- Chuỗi rỗng có khác với không tồn tại không?
- Có thể ghi đè danh sách hoặc map một phần không?
- Giá trị không hợp lệ thì báo lỗi hay bỏ qua?

### 6.3. Hợp nhất cấu trúc lồng nhau

Khi hai file cùng định nghĩa một đối tượng lồng nhau, có thể hợp nhất theo khóa hoặc thay thế toàn bộ đối tượng. Hai chính sách cho kết quả khác nhau.

Ví dụ file mặc định:

~~~yaml
database:
  pool:
    minimum-size: 2
    maximum-size: 12
~~~

File theo môi trường:

~~~yaml
database:
  pool:
    maximum-size: 20
~~~

Nếu merge sâu, kết quả là minimum-size = 2 và maximum-size = 20. Nếu thay thế cả đối tượng pool, minimum-size có thể biến mất hoặc trở về default của parser. Cần biết chính sách merge của công cụ đang dùng và kiểm thử nó.

## 7. Cấu hình trong Java

Java cung cấp API nền tảng để đọc biến môi trường, system property và đối số ứng dụng:

~~~java
public final class AppConfig {
    private final int httpPort;
    private final String environment;

    public AppConfig(int httpPort, String environment) {
        this.httpPort = httpPort;
        this.environment = environment;
    }

    public int httpPort() {
        return httpPort;
    }

    public String environment() {
        return environment;
    }

    public static AppConfig load() {
        String portText = System.getenv("APP_HTTP_PORT");
        if (portText == null) {
            portText = System.getProperty("app.http.port", "8080");
        }

        int port = Integer.parseInt(portText);
        String environment =
            System.getenv().getOrDefault("APP_ENV", "local");

        return new AppConfig(port, environment);
    }
}
~~~

Ví dụ này minh họa đọc biến môi trường và system property. Nó chưa đọc file cấu hình hoặc đối số CLI; ứng dụng thực tế cần một parser đối số hoặc framework để xử lý các nguồn đó và áp dụng precedence đã công bố.

Một parser CLI đơn giản cho cú pháp --key=value có thể làm như sau:

~~~java
static String findOption(String[] args, String name) {
    String prefix = "--" + name + "=";
    for (String arg : args) {
        if (arg.startsWith(prefix)) {
            return arg.substring(prefix.length());
        }
    }
    return null;
}
~~~

Khi kết hợp:

~~~java
static String resolveHttpPort(String[] args) {
    String cli = findOption(args, "http.port");
    if (cli != null) {
        return cli;
    }

    String env = System.getenv("APP_HTTP_PORT");
    if (env != null) {
        return env;
    }

    return System.getProperty("app.http.port", "8080");
}
~~~

Đây vẫn là ví dụ rút gọn. Ứng dụng thực tế nên xử lý tham số lặp, giá trị rỗng, cú pháp sai và thông báo lỗi có ngữ cảnh. Nếu dùng file cấu hình, hãy thêm file vào đúng vị trí trong thứ tự ưu tiên đã định nghĩa.

## 8. Chuyển kiểu và xác thực cấu hình

Biến môi trường và tham số dòng lệnh thường đến dưới dạng chuỗi. Chương trình cần chuyển sang kiểu phù hợp:

| Kiểu mong muốn | Ví dụ đầu vào | Kiểm tra cần có |
|---|---|---|
| Integer | 8080 | Phân tích số và kiểm tra giới hạn |
| Boolean | true | Chấp nhận tập giá trị đã quy định |
| Duration | 3000ms, 3s | Đơn vị, dấu và giới hạn |
| Enum | INFO | Giá trị phải thuộc danh sách cho phép |
| URL | https://api.example.test | Scheme, host và cú pháp |
| Danh sách | a,b,c | Quy tắc phân tách và xử lý phần tử rỗng |

Không nên dùng Boolean.parseBoolean nếu muốn từ chối mọi giá trị ngoài true và false, vì phương thức này trả về false cho cả chuỗi không phải true. Với cấu hình quan trọng, nên phân tích nghiêm ngặt:

~~~java
static boolean parseStrictBoolean(String value) {
    if ("true".equalsIgnoreCase(value)) {
        return true;
    }
    if ("false".equalsIgnoreCase(value)) {
        return false;
    }
    throw new IllegalArgumentException(
        "Giá trị Boolean phải là true hoặc false"
    );
}
~~~

### 8.1. Fail fast khi cấu hình sai

Giả sử cổng HTTP phải nằm trong khoảng từ 1 đến 65535:

~~~java
static int parsePort(String value) {
    final int port;
    try {
        port = Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "APP_HTTP_PORT phải là số nguyên", ex
        );
    }

    if (port < 1 || port > 65535) {
        throw new IllegalArgumentException(
            "APP_HTTP_PORT phải nằm trong khoảng 1..65535"
        );
    }
    return port;
}
~~~

Fail fast nghĩa là phát hiện và báo cấu hình sai sớm, thường ngay khi ứng dụng khởi động. Điều này tốt hơn việc để ứng dụng chạy một thời gian rồi lỗi khi người dùng gửi request đầu tiên.

### 8.2. Kiểm tra quan hệ giữa nhiều khóa

Không phải mọi quy tắc đều là kiểm tra một giá trị riêng lẻ. Ví dụ:

- minimum-pool-size không lớn hơn maximum-pool-size.
- Timeout kết nối không âm và không vượt timeout tổng.
- Nếu bật TLS thì phải có certificate và private key phù hợp.
- Nếu bật tính năng mới thì phải có endpoint phụ thuộc.

Có thể kiểm tra sau khi đã đọc tất cả giá trị:

~~~java
if (minPoolSize < 0 || maxPoolSize < 1
        || minPoolSize > maxPoolSize) {
    throw new IllegalArgumentException(
        "Giới hạn connection pool không hợp lệ"
    );
}
~~~

Việc xác thực cấu hình là một phần của hợp đồng ứng dụng, không nên giao hoàn toàn cho người vận hành tự suy luận.

## 9. Giá trị mặc định và profile môi trường

Giá trị mặc định giúp ứng dụng chạy trong trường hợp người triển khai không cung cấp mọi khóa. Tuy nhiên, default chỉ nên dùng cho giá trị có ý nghĩa an toàn và ổn định.

Ví dụ:

- Log level có thể mặc định là INFO.
- Cổng HTTP có thể có default phù hợp với nền tảng.
- Database password không nên có default dùng chung trong production.
- TLS không nên âm thầm tắt khi certificate bị thiếu nếu chính sách yêu cầu kết nối bảo mật.

Profile môi trường thường gom các giá trị phù hợp với local, test, staging hoặc production:

~~~text
application.yaml
application-local.yaml
application-test.yaml
application-staging.yaml
application-prod.yaml
~~~

File chung chứa default; profile chứa phần khác biệt. Nhưng profile không nên trở thành nơi chứa bí mật lâu dài trong repository.

Tên môi trường là dữ liệu cấu hình. Không nên dựa vào việc mã nguồn biết trước một số tên môi trường để thay đổi logic nghiệp vụ theo cách khó kiểm soát. Tốt hơn là truyền trực tiếp các thuộc tính cần thiết như endpoint, timeout và feature flag.

## 10. Cấu hình và bí mật

Không phải mọi giá trị cấu hình đều có mức độ nhạy cảm như nhau.

**Cấu hình thông thường** có thể gồm cổng, mức log, tên môi trường, giới hạn request và feature flag.

**Bí mật (secret)** có thể gồm mật khẩu, API token, private key, certificate key hoặc credential truy cập database.

Không nên:

- Commit secret vào Git cùng file YAML hoặc properties.
- Đưa secret vào tham số dòng lệnh nếu có thể xuất hiện trong shell history hoặc process list.
- Ghi secret vào log khi in toàn bộ cấu hình lúc khởi động.
- Đưa secret vào Docker image hoặc artifact build.
- Cấp quyền đọc file secret cho mọi người dùng trên máy.

Các cách quản lý phù hợp hơn:

- Secret manager của nền tảng hoặc tổ chức.
- Secret được mount thành file với quyền truy cập hạn chế.
- Cơ chế workload identity hoặc short-lived credential nếu nền tảng hỗ trợ.
- Biến môi trường được inject từ secret store khi phù hợp, kèm kiểm soát quyền và cách quan sát.

Biến môi trường không tự động là nơi lưu bí mật an toàn. Mức độ lộ phụ thuộc hệ điều hành, container runtime, công cụ chẩn đoán, quyền người dùng và cách ứng dụng ghi log. Hãy chọn cơ chế theo mô hình đe dọa và chính sách triển khai.

### 10.1. Không in toàn bộ cấu hình ra log

Khi khởi động, ứng dụng thường muốn ghi lại cấu hình để hỗ trợ chẩn đoán. Nên phân loại trường:

~~~text
Có thể log:
  http.port
  logging.level
  application.environment

Phải che hoặc bỏ qua:
  database.password
  api.token
  tls.private-key
~~~

Một cách làm là đánh dấu trường nhạy cảm trong schema cấu hình và dùng logger đã biết cách che giá trị. Không dựa vào tên khóa đơn giản nếu secret có thể được lồng trong object hoặc danh sách.

## 11. Cấu hình trong container và nền tảng điều phối

Container giúp tách artifact khỏi cấu hình triển khai. Cùng một image có thể chạy ở nhiều môi trường với biến môi trường, file mount hoặc tham số khác nhau.

Ví dụ Docker:

~~~bash
docker run --rm \
  -e APP_ENV=staging \
  -e APP_HTTP_PORT=8080 \
  --mount type=bind,src="$PWD/config",dst=/app/config,readonly \
  my-service:2.4
~~~

Trong ví dụ, image giữ chương trình; biến môi trường và thư mục cấu hình được truyền lúc chạy. Mount ở chế độ readonly giúp container không sửa file cấu hình trên host.

Trong Kubernetes, ConfigMap thường dùng cho cấu hình không bí mật; Secret dành cho dữ liệu nhạy cảm nhưng vẫn cần RBAC, mã hóa at rest và quản lý quyền truy cập phù hợp với cụm. Giá trị trong Secret được mã hóa dạng Base64 để biểu diễn trong manifest; Base64 không phải mã hóa bảo mật. Muốn bảo vệ dữ liệu khi lưu trong etcd, cụm cần cấu hình encryption at rest và giới hạn quyền đọc Secret.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-config
data:
  APP_ENV: "staging"
  APP_HTTP_PORT: "8080"
~~~

Pod có thể tham chiếu các khóa này qua envFrom hoặc env. Khi đưa cấu hình thành biến môi trường, container nhận giá trị khi khởi chạy; cập nhật ConfigMap không tự thay đổi biến môi trường trong tiến trình đang chạy. Thông thường cần tạo Pod mới hoặc có cơ chế reload riêng.

Với volume mount, file có thể được cập nhật theo cơ chế của nền tảng, nhưng ứng dụng vẫn phải đọc lại file và xử lý thay đổi. Một file được cập nhật trên filesystem không có nghĩa cấu hình trong bộ nhớ đã tự đổi.

## 12. Thay đổi cấu hình khi ứng dụng đang chạy

Có hai nhóm cấu hình theo vòng đời:

- **Startup-only:** chỉ được đọc khi khởi động, ví dụ port lắng nghe, cấu hình thread pool hoặc provider kết nối.
- **Reloadable:** có thể được nạp lại khi file thay đổi hoặc khi nhận tín hiệu/API reload, ví dụ log level hoặc một số feature flag.

Không nên mặc định mọi khóa đều có thể reload. Thay đổi port có thể đòi hỏi đóng và mở socket; thay đổi database URL có thể cần tạo connection pool mới; thay đổi certificate có thể cần thay TLS context.

Một quy trình reload an toàn có thể gồm:

1. Đọc phiên bản cấu hình mới.
2. Parse và xác thực toàn bộ cấu hình.
3. Tạo các thành phần mới cần thiết mà chưa thay thế thành phần đang chạy.
4. Nếu mọi bước thành công, chuyển sang cấu hình mới một cách nhất quán.
5. Đóng tài nguyên cũ sau khi không còn request sử dụng.
6. Nếu xác thực hoặc khởi tạo thất bại, giữ cấu hình cũ và báo lỗi.

Không nên cập nhật từng trường rời rạc khi các trường có quan hệ phụ thuộc. Nếu chỉ đổi database URL mà chưa đổi credential tương ứng, ứng dụng có thể rơi vào trạng thái nửa cũ nửa mới.

## 13. Cấu hình bất biến và khả năng tái lập

Một nguyên tắc hữu ích là xem cấu hình của một lần triển khai như một phiên bản có thể truy vết:

- Mã nguồn và artifact có phiên bản.
- File cấu hình không bí mật được review và version control.
- Secret được tham chiếu theo định danh hoặc version.
- Tham số khởi động được ghi trong manifest hoặc pipeline.
- Thông tin cấu hình hiệu lực được lưu ở dạng đã che secret.

Nhờ vậy, khi một lần triển khai gặp lỗi, đội vận hành có thể xác định artifact nào chạy với cấu hình nào.

Không nên ghi cấu hình hiệu lực đầy đủ kèm secret vào log. Có thể ghi hash, version ID hoặc các trường không nhạy cảm để hỗ trợ tái lập.

## 14. Cấu hình và feature flag

Feature flag là một dạng cấu hình điều khiển việc bật hoặc tắt hành vi:

~~~yaml
features:
  new-checkout: false
  recommendation-v2: true
~~~

Feature flag hữu ích cho rollout từng phần, thử nghiệm hoặc tắt nhanh một tính năng khi có sự cố. Tuy nhiên, cần quản lý vòng đời:

- Ai có quyền thay đổi flag?
- Flag có thể thay đổi khi chạy hay chỉ khi khởi động?
- Có cần audit lịch sử thay đổi không?
- Khi nào xóa flag đã hết mục đích?
- Giá trị mặc định khi dịch vụ flag không truy cập được là gì?

Nếu mỗi nhánh mã đều có nhiều cờ cũ, cấu hình sẽ tạo ra nhiều tổ hợp trạng thái khó kiểm thử. Flag nên có chủ sở hữu, thời hạn hoặc tiêu chí loại bỏ.

## 15. Schema và phiên bản cấu hình

Khi ứng dụng phát triển, cấu hình cũng thay đổi. Một phiên bản mới có thể:

- Thêm khóa.
- Đổi tên khóa.
- Đổi kiểu dữ liệu.
- Thay đổi default.
- Bỏ một khóa cũ.
- Thay đổi cách diễn giải giá trị.

Có thể khai báo phiên bản schema:

~~~yaml
config-version: 2
http:
  port: 8080
~~~

Ứng dụng kiểm tra version và thực hiện migration cấu hình hoặc báo lỗi nếu không hỗ trợ. Không nên âm thầm diễn giải một cấu hình cũ theo nghĩa mới khi có nguy cơ thay đổi hành vi.

Một schema tốt quy định:

- Tên khóa và kiểu dữ liệu.
- Trường bắt buộc và tùy chọn.
- Giá trị mặc định.
- Miền giá trị và quy tắc liên trường.
- Trường nhạy cảm.
- Chính sách với khóa không nhận diện.
- Phiên bản và khả năng tương thích.

Với môi trường production, từ chối khóa quan trọng bị gõ sai thường an toàn hơn bỏ qua im lặng. Ví dụ http.potr có thể khiến ứng dụng dùng port mặc định trong khi người vận hành tưởng đã đổi sang port khác.

## 16. Kiểm thử cấu hình

Cấu hình cần được kiểm thử như một phần của chương trình.

### 16.1. Kiểm thử default

Khởi động ứng dụng khi không có biến môi trường, file ngoài hoặc tham số ghi đè. Xác minh default có giá trị đúng và không chứa credential dùng chung.

### 16.2. Kiểm thử precedence

Đặt cùng một khóa ở nhiều nguồn với giá trị khác nhau. Xác minh nguồn có độ ưu tiên cao hơn được chọn theo hợp đồng.

### 16.3. Kiểm thử giá trị sai

Thử:

- Cổng là chuỗi không phải số.
- Boolean có giá trị yes nếu chỉ cho phép true/false.
- URL thiếu scheme.
- Pool minimum lớn hơn maximum.
- File thiếu khóa bắt buộc.
- Khóa không được nhận diện.

Xác minh ứng dụng báo lỗi rõ và không khởi động trong trạng thái nguy hiểm.

### 16.4. Kiểm thử secret

Đảm bảo log, exception, endpoint chẩn đoán và thông báo lỗi không để lộ mật khẩu hoặc token. Kiểm tra quyền file và quyền đọc state/config store.

### 16.5. Kiểm thử reload

Thay đổi một khóa reloadable và một khóa startup-only. Xác minh khóa reloadable được áp dụng đúng quy trình, còn khóa startup-only được yêu cầu khởi động lại hoặc bị từ chối thay đổi nóng.

## 17. Quan sát cấu hình hiệu lực

Khi một ứng dụng chạy sai, cần biết nó đang dùng giá trị nào. Tuy nhiên, việc quan sát không được làm lộ bí mật.

Có thể cung cấp một endpoint nội bộ hoặc lệnh chẩn đoán chỉ trả về:

- Tên môi trường.
- Phiên bản schema cấu hình.
- Nguồn đã cung cấp mỗi khóa (default, file, environment, CLI).
- Giá trị không nhạy cảm.
- Trạng thái xác thực.
- Thời điểm cấu hình được nạp gần nhất.

Ví dụ:

~~~text
http.port             = 8080  (source: environment)
logging.level         = INFO  (source: file)
database.pool.max     = 12    (source: default)
database.password     = ****  (source: secret store)
~~~

Biết nguồn của từng giá trị giúp điều tra precedence. Nếu ứng dụng chỉ log giá trị cuối cùng, người vận hành có thể khó biết tại sao file cấu hình bị ghi đè.

Endpoint chẩn đoán cần giới hạn quyền truy cập và không được trả về giá trị secret, token hoặc đường dẫn nội bộ nhạy cảm nếu không cần thiết.

## 18. Những lỗi thiết kế cấu hình thường gặp

**Đặt giá trị theo môi trường vào mã nguồn.** Mỗi môi trường phải build riêng và dễ phát sinh khác biệt ngoài ý muốn.

**Không định nghĩa precedence.** Cùng một khóa xuất hiện ở nhiều nguồn nhưng kết quả phụ thuộc thứ tự nạp khó đoán.

**Nhầm biến môi trường với system property.** System.getenv và System.getProperty đọc hai nguồn khác nhau; cách truyền giá trị cũng khác nhau.

**Đưa bí mật vào CLI hoặc log.** Shell history, process list, pipeline log hoặc hệ thống chẩn đoán có thể làm lộ dữ liệu.

**Coi mọi giá trị đều là chuỗi hợp lệ.** Cần parse kiểu, giới hạn và quy tắc liên trường.

**Bỏ qua khóa không nhận diện.** Lỗi đánh máy có thể khiến ứng dụng chạy với default ngoài dự kiến.

**Giả định file thay đổi sẽ tự reload.** Ứng dụng phải có cơ chế đọc lại và thay thế cấu hình an toàn.

**Dùng default nguy hiểm.** Ví dụ thiếu secret nhưng tự chuyển sang credential yếu hoặc tắt TLS.

**Cho nhiều hệ thống cùng sở hữu một thuộc tính.** Pipeline, script, controller và người vận hành có thể ghi đè lẫn nhau.

**Không lưu dấu vết cấu hình hiệu lực.** Khi sự cố xảy ra, khó xác định nguồn nào đã cung cấp giá trị.

## 19. Quy trình thiết kế cấu hình cho một dịch vụ

Có thể dùng quy trình sau:

1. Liệt kê các thuộc tính có thể thay đổi theo môi trường hoặc vận hành.
2. Phân loại thuộc tính thành thường, nhạy cảm, startup-only và reloadable.
3. Chọn kênh phù hợp: file, environment, CLI hoặc secret manager.
4. Đặt tên khóa nhất quán và định nghĩa schema.
5. Quy định default, giá trị bắt buộc và precedence.
6. Parse và xác thực kiểu, miền giá trị và quan hệ giữa các khóa.
7. Xác định hành vi khi thiếu file, thiếu secret hoặc gặp khóa lạ.
8. Thiết kế reload hoặc yêu cầu restart theo vòng đời từng khóa.
9. Ghi nhận nguồn và version cấu hình hiệu lực mà không lộ secret.
10. Kiểm thử default, precedence, giá trị sai, secret và thay đổi khi chạy.

## 20. Kết luận

Biến môi trường, tệp cấu hình và tham số khởi động là ba kênh phổ biến để cung cấp dữ liệu vận hành cho chương trình. Biến môi trường thuận tiện cho giá trị gắn với tiến trình và môi trường triển khai; file phù hợp với cấu trúc nhiều khóa; tham số dòng lệnh thích hợp để ghi đè có chủ đích trong một lần chạy. Với Java, cần phân biệt biến môi trường, JVM system properties và đối số của ứng dụng.

Một thiết kế cấu hình đáng tin cậy phải định nghĩa thứ tự ưu tiên, default, kiểu dữ liệu, validation, cách bảo vệ secret và vòng đời reload. Khi cấu hình được xem như hợp đồng đầu vào có schema, version và nguồn rõ ràng, cùng một artifact có thể hoạt động nhất quán ở nhiều môi trường, dễ kiểm thử và dễ điều tra khi xảy ra lỗi.
