# Phân biệt tùy chọn JVM, system property và tham số ứng dụng

Khi khởi chạy một chương trình Java, một dòng lệnh có thể đồng thời chứa cấu hình bộ nhớ, lựa chọn garbage collector, thuộc tính hệ thống và tham số nghiệp vụ. Chúng trông giống nhau vì đều xuất hiện sau lệnh `java`, nhưng được xử lý ở những lớp khác nhau và được đọc bằng những API khác nhau.

Phân biệt đúng ba nhóm giúp bạn cấu hình runtime có chủ đích, tránh truyền nhầm tham số cho chương trình, đồng thời giải thích được vì sao một giá trị xuất hiện trong log hoặc trong tiến trình đang chạy.

- **Tùy chọn JVM (JVM options)** điều khiển máy ảo, chẳng hạn heap, stack, garbage collector, JIT hoặc agent.
- **System property** là một cặp khóa–giá trị dạng chuỗi trong môi trường Java, thường được thiết lập từ đầu bằng tùy chọn `-D`.
- **Tham số ứng dụng (application arguments)** là dữ liệu được truyền cho phương thức `main(String[] args)` để chính ứng dụng xử lý.

## 1. Một lệnh khởi chạy gồm những phần nào?

Java launcher phân tích dòng lệnh trước khi gọi phương thức `main`. Với cách chạy class thông thường, cấu trúc khái quát là:

~~~text
java [tùy chọn JVM và launcher] <tên-lớp-chính> [tham-số-ứng-dụng...]
~~~

Ví dụ:

~~~shell
java -Xms512m -Xmx2g -XX:+UseG1GC -Dapp.profile=prod -Duser.timezone=UTC -cp build/app.jar com.example.Main --port 8080 --config conf/prod.yml
~~~

Trong ví dụ này:

| Thành phần | Ví dụ | Ai xử lý? | Mục đích |
|---|---|---|---|
| Tùy chọn JVM | `-Xms512m`, `-Xmx2g`, `-XX:+UseG1GC` | JVM | Cấu hình heap và garbage collector |
| System property option | `-Dapp.profile=prod` | Java launcher/JVM | Tạo system property có tên `app.profile` |
| Launcher option | `-cp build/app.jar` | Java launcher | Xác định nơi tìm class |
| Main class | `com.example.Main` | Java launcher | Xác định class chứa điểm vào chương trình |
| Tham số ứng dụng | `--port 8080`, `--config conf/prod.yml` | Ứng dụng | Cấu hình chức năng của ứng dụng |

Các mục trong bảng có thể cùng nằm trên một dòng lệnh, nhưng không có cùng ý nghĩa. Đặc biệt, `-D` là tùy chọn khởi chạy dùng để thiết lập system property; bản thân system property là giá trị mà mã Java đọc được sau khi JVM khởi động.

Có thể hình dung quá trình phân chia như sau:

~~~mermaid
flowchart TD
    A["Lệnh java ..."] --> B["Java launcher phân tích lệnh"]
    B --> C["Tùy chọn JVM<br/>-Xms, -Xmx, -XX"]
    B --> D["System property option<br/>-Dkey=value"]
    B --> E["Launcher option<br/>-cp, -jar, -m"]
    B --> F["Main class / JAR / module"]
    F --> G["main(String[] args)"]
    C --> H["JVM chạy ứng dụng"]
    D --> H
    E --> H
    G --> H
~~~

Thứ tự chính xác và cú pháp phụ thuộc chế độ chạy class, JAR hoặc module. Điểm mốc quan trọng là tên main class, tên JAR hoặc lựa chọn module: các đối số đứng sau điểm mốc đó được chuyển cho ứng dụng.

## 2. Tùy chọn JVM: cấu hình cách máy ảo hoạt động

Tùy chọn JVM được truyền khi khởi động để điều khiển tài nguyên và hành vi của máy ảo. Một số nhóm thường gặp:

| Nhóm | Ví dụ | Ý nghĩa |
|---|---|---|
| Heap | `-Xms512m`, `-Xmx2g` | Heap ban đầu và giới hạn heap tối đa |
| Thread stack | `-Xss1m` | Kích thước stack cho mỗi platform thread |
| Garbage collector | `-XX:+UseG1GC` | Chọn G1 GC trên HotSpot |
| Tỷ lệ bộ nhớ | `-XX:MaxRAMPercentage=75` | Chọn tỷ lệ tối đa của heap trên bộ nhớ JVM xem xét |
| Assertion | `-ea` | Bật kiểm tra assertion trong Java |
| Agent | `-agentlib:jdwp=...` | Nạp agent, ví dụ phục vụ debug |
| Ghi log GC | `-Xlog:gc*` | Bật logging GC trên JDK 9 trở lên |

### 2.1. Nhóm tùy chọn phổ biến

- Tùy chọn chuẩn hoặc launcher như `-cp`, `--class-path`, `-jar`, `-m`, `-D`, `-ea`.
- Tùy chọn mở rộng bắt đầu bằng `-X`, ví dụ `-Xms`, `-Xmx`, `-Xss`.
- Tùy chọn nâng cao của HotSpot thường bắt đầu bằng `-XX:`, ví dụ `-XX:+UseG1GC` hoặc `-XX:MaxRAMPercentage=75`.

Cách gọi thông thường gom các nhóm này vào phần tùy chọn trước main class. Tuy nhiên, không phải mọi tùy chọn đều là cờ nội bộ của JVM: `-cp` là tùy chọn của Java launcher để thiết lập class path, còn `-Xmx` điều khiển heap của VM. Khi đọc tài liệu, hãy xác định đúng thành phần nhận và xử lý tùy chọn.

### 2.2. Tùy chọn có giá trị và tùy chọn bật/tắt

Một số tùy chọn nhận giá trị:

~~~shell
-Xms512m
-Xmx2g
-Xss1m
-XX:MaxRAMPercentage=75
~~~

Một số tùy chọn HotSpot bật hoặc tắt cờ:

~~~shell
-XX:+UseG1GC
-XX:-UseG1GC
~~~

Dấu `+` thường bật cờ và dấu `-` thường tắt cờ. Tên cờ và giá trị mặc định có thể thay đổi giữa các phiên bản JDK hoặc các bản phân phối JVM. Không nên sao chép một tập cờ cũ sang runtime mới mà không kiểm tra hỗ trợ.

### 2.3. Tùy chọn JVM phải được đặt trước điểm vào ứng dụng

Đúng:

~~~shell
java -Xmx2g -Dapp.profile=prod com.example.Main --port 8080
~~~

Sai với mục tiêu cấu hình JVM:

~~~shell
java com.example.Main -Xmx2g -Dapp.profile=prod
~~~

Trong lệnh thứ hai, `-Xmx2g` và `-Dapp.profile=prod` nằm sau main class nên được truyền vào `args` của ứng dụng. Chúng không còn được Java launcher diễn giải thành tùy chọn khởi động JVM.

## 3. System property: dữ liệu cấu hình ở cấp runtime Java

System property là một mục trong tập thuộc tính hệ thống của tiến trình Java. Mỗi thuộc tính có tên và giá trị dạng `String`. Java cung cấp các API chính:

~~~java
String value = System.getProperty("app.profile");
String valueOrDefault = System.getProperty("app.profile", "dev");

System.setProperty("app.profile", "test");
System.clearProperty("app.profile");
~~~

### 3.1. Thiết lập property bằng `-D`

Cú pháp:

~~~text
-D<tên-thuộc-tính>=<giá-trị>
~~~

Ví dụ:

~~~shell
java -Dapp.profile=prod -Duser.timezone=UTC com.example.Main
~~~

Trong mã Java:

~~~java
public class Main {
    public static void main(String[] args) {
        String profile = System.getProperty("app.profile", "dev");
        String timezone = System.getProperty("user.timezone", "not-set");

        System.out.println("profile = " + profile);
        System.out.println("timezone = " + timezone);
    }
}
~~~

Nếu không có property `app.profile`, overload hai tham số của `System.getProperty` trả về giá trị mặc định `dev`. Nếu property đã được truyền bằng `-D`, mã đọc được giá trị tương ứng, trừ khi một phần khác của chương trình thay đổi nó.

### 3.2. Đọc, thay đổi và liệt kê system property

Các API thường dùng:

| API | Công dụng |
|---|---|
| `System.getProperty(key)` | Đọc một property |
| `System.getProperty(key, defaultValue)` | Đọc và cung cấp giá trị mặc định |
| `System.setProperty(key, value)` | Thiết lập hoặc thay đổi property trong tiến trình hiện tại |
| `System.clearProperty(key)` | Xóa property |
| `System.getProperties()` | Lấy tập properties hiện tại |

Ví dụ liệt kê một số property:

~~~java
System.getProperties().forEach((key, value) -> {
    System.out.println(key + "=" + value);
});
~~~

Một số property phổ biến do JDK cung cấp gồm:

| Property | Ví dụ ý nghĩa |
|---|---|
| `java.version` | Phiên bản Java runtime |
| `java.vendor` | Nhà cung cấp runtime |
| `java.home` | Thư mục cài đặt runtime |
| `user.dir` | Thư mục làm việc hiện tại |
| `user.home` | Thư mục home của người dùng |
| `user.timezone` | Múi giờ mặc định được cấu hình cho runtime |
| `file.encoding` | Charset mặc định được runtime sử dụng theo quy tắc của phiên bản JDK |

Không nên giả định mọi property đều có thể thay đổi hành vi runtime sau khi ứng dụng đã chạy. Một thư viện có thể đọc property một lần lúc khởi động rồi lưu kết quả vào biến nội bộ. Thay đổi property sau đó không tự cập nhật biến đã lưu.

### 3.3. `System.setProperty` không thay thế tùy chọn JVM

Ví dụ:

~~~java
System.setProperty("app.profile", "prod");
~~~

Dòng này thay đổi property trong tiến trình hiện tại. Nó không thể thay đổi heap tối đa đã thiết lập bằng `-Xmx`, đổi garbage collector đang chạy hoặc biến một tùy chọn JVM thành có hiệu lực hồi tố.

Phân biệt:

- `-Xmx2g`: cấu hình giới hạn heap lúc khởi động JVM.
- `-Dapp.profile=prod`: khởi tạo property tên `app.profile` với giá trị `prod`.
- `System.setProperty("app.profile", "prod")`: thay đổi property trong chương trình sau khi JVM đã khởi động.

## 4. Tham số ứng dụng: dữ liệu truyền cho `main`

Tham số ứng dụng là các đối số xuất hiện sau main class, tên JAR hoặc điểm vào module. Với ứng dụng Java truyền thống, chúng được nhận trong mảng `String[] args`:

~~~java
public class Main {
    public static void main(String[] args) {
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d] = %s%n", i, args[i]);
        }
    }
}
~~~

Chạy:

~~~shell
java com.example.Main --port 8080 --profile prod
~~~

Ứng dụng nhận:

~~~text
args[0] = --port
args[1] = 8080
args[2] = --profile
args[3] = prod
~~~

Java không tự động hiểu `--port` hay `--profile`. Ứng dụng hoặc thư viện phân tích command line phải diễn giải chúng. Nếu muốn dùng cú pháp `--port=8080`, chương trình cần có logic phân tích cú pháp tương ứng.

Ví dụ xử lý đơn giản:

~~~java
public class Main {
    public static void main(String[] args) {
        int port = 8080;

        for (int i = 0; i < args.length; i++) {
            if ("--port".equals(args[i]) && i + 1 < args.length) {
                port = Integer.parseInt(args[++i]);
            }
        }

        System.out.println("Listening port: " + port);
    }
}
~~~

Chương trình thực tế thường dùng thư viện phân tích command line để hỗ trợ giá trị mặc định, kiểm tra kiểu, thông báo lỗi và trợ giúp.

### 4.1. Chạy ứng dụng từ JAR

Với chế độ `-jar`:

~~~shell
java -Xmx2g -Dapp.profile=prod -jar app.jar --port 8080 --verbose
~~~

- `-Xmx2g` cấu hình JVM.
- `-Dapp.profile=prod` tạo system property.
- `app.jar` là JAR được launcher chạy.
- `--port 8080 --verbose` được truyền cho điểm vào ứng dụng trong JAR.

Nếu viết:

~~~shell
java -jar app.jar -Xmx2g -Dapp.profile=prod
~~~

thì hai chuỗi sau tên JAR là tham số ứng dụng. JVM không áp dụng chúng làm tùy chọn heap hoặc system property.

### 4.2. Chạy ứng dụng theo module

Với ứng dụng module:

~~~shell
java --module-path mods -Dapp.profile=prod -m com.example.app/com.example.Main --port 8080
~~~

Launcher chọn module và class chính bằng `-m`. Các đối số sau điểm vào được chuyển cho ứng dụng.

## 5. Phân biệt system property với biến môi trường

System property và environment variable đều thường được dùng để cấu hình ứng dụng, nhưng chúng thuộc hai cơ chế khác nhau.

| Tiêu chí | System property | Biến môi trường |
|---|---|---|
| Nguồn thiết lập phổ biến | `-Dkey=value`, `System.setProperty` | Shell, hệ điều hành, container hoặc nền tảng triển khai |
| API đọc | `System.getProperty("key")` | `System.getenv("KEY")` |
| Kiểu giá trị | Chuỗi | Chuỗi |
| Phạm vi | Tiến trình Java hiện tại | Môi trường được tiến trình kế thừa |
| Thay đổi trong Java | Có thể dùng `System.setProperty` | Java không cung cấp API chuẩn để sửa môi trường tiến trình hiện tại |

Ví dụ:

~~~shell
java -Dapp.profile=staging com.example.Main
~~~

~~~java
String profileProperty = System.getProperty("app.profile");
String profileEnvironment = System.getenv("APP_PROFILE");
~~~

Hai dòng đọc trên lấy dữ liệu từ hai nguồn khác nhau. JVM không tự động ánh xạ `APP_PROFILE` thành `app.profile`. Framework hoặc ứng dụng có thể tự xây dựng quy tắc ánh xạ và thứ tự ưu tiên.

## 6. Ví dụ tổng hợp: cấu hình một dịch vụ Java

Giả sử dịch vụ cần giới hạn heap, bật GC phù hợp, chọn môi trường triển khai và nhận cổng lắng nghe từ command line.

Lệnh chạy:

~~~shell
java -Xms512m -Xmx2g -XX:+UseG1GC -Dapp.profile=production -Duser.timezone=UTC -jar service.jar --port 8080 --config /etc/service/app.yml
~~~

Ứng dụng đọc từng nguồn:

~~~java
public class ServiceMain {
    public static void main(String[] args) {
        String profile = System.getProperty("app.profile", "local");
        String timezone = System.getProperty("user.timezone", "default");

        int port = 8080;
        String configPath = "application.yml";

        for (int i = 0; i < args.length; i++) {
            if ("--port".equals(args[i]) && i + 1 < args.length) {
                port = Integer.parseInt(args[++i]);
            } else if ("--config".equals(args[i]) && i + 1 < args.length) {
                configPath = args[++i];
            } else {
                throw new IllegalArgumentException("Unknown or incomplete argument: " + args[i]);
            }
        }

        System.out.println("profile = " + profile);
        System.out.println("timezone = " + timezone);
        System.out.println("port = " + port);
        System.out.println("config = " + configPath);
    }
}
~~~

Cấu hình được phân công rõ ràng:

- JVM nhận heap và garbage collector trước khi ứng dụng bắt đầu chạy.
- Java runtime giữ `app.profile` và `user.timezone` trong system properties.
- Ứng dụng phân tích `--port` và `--config` để thiết lập hành vi dịch vụ.

Ví dụ này minh họa cách phân chia trách nhiệm. Trong một framework thực tế, parser có thể hỗ trợ thêm cú pháp `--port=8080`, file cấu hình, biến môi trường và quy tắc ưu tiên riêng.

## 7. Thứ tự ưu tiên cấu hình do ứng dụng quyết định

Một dịch vụ thường nhận cùng một giá trị từ nhiều nguồn: mặc định trong code, file cấu hình, biến môi trường, system property và tham số command line. JVM không quy định một thứ tự ưu tiên chung cho toàn bộ các nguồn cấu hình ứng dụng.

Một ứng dụng có thể chọn thứ tự như sau:

~~~text
Giá trị mặc định
    ↓
File cấu hình
    ↓
Biến môi trường
    ↓
System property
    ↓
Tham số command line
    ↓
Giá trị cuối cùng
~~~

Đây chỉ là một quy ước thiết kế thường gặp; framework có thể chọn thứ tự khác. Khi vận hành một dịch vụ, hãy kiểm tra tài liệu của framework hoặc mã cấu hình để biết nguồn nào thắng khi có xung đột.

Nên ghi rõ nguồn của cấu hình trong log khởi động khi điều đó hữu ích, nhưng cần tránh ghi giá trị nhạy cảm. Cách này giúp phân tích vì sao dịch vụ chạy với profile, cổng hoặc giới hạn kết nối khác với dự kiến.

## 8. Kiểm tra cấu hình của một tiến trình đang chạy

Khi một dịch vụ Java chạy với heap hoặc property không như mong đợi, hãy kiểm tra trực tiếp tiến trình thay vì chỉ nhìn lại lệnh triển khai.

### 8.1. Quan sát từ bên trong ứng dụng

Có thể đọc các tham số JVM đã nhận:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

public class RuntimeDiagnostics {
    public static void printRuntimeConfiguration() {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

        System.out.println("JVM input arguments:");
        runtime.getInputArguments().forEach(System.out::println);

        System.out.println("app.profile = " + System.getProperty("app.profile"));
        System.out.println("java.version = " + System.getProperty("java.version"));
    }
}
~~~

`RuntimeMXBean.getInputArguments()` trả về các đối số đầu vào được truyền cho JVM, không phải mảng tham số của phương thức `main`. Để kiểm tra tham số ứng dụng, cần ghi nhận hoặc phân tích `args` riêng.

### 8.2. Dùng `jcmd` từ JDK

Trên máy có JDK và quyền truy cập tiến trình phù hợp, tìm PID của ứng dụng rồi chạy:

~~~shell
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

Các lệnh giúp kiểm tra:

- `VM.command_line`: dòng lệnh và tùy chọn dùng để khởi chạy VM.
- `VM.flags`: các cờ VM hiện tại mà HotSpot báo cáo.
- `VM.system_properties`: tập system properties của tiến trình.

Các lệnh chẩn đoán có thể hiển thị thông tin môi trường hoặc cấu hình nhạy cảm. Hãy xử lý output theo chính sách truy cập và lưu trữ log của hệ thống.

### 8.3. Kiểm tra tùy chọn được hỗ trợ

Các cờ JVM, đặc biệt cờ `-XX`, có thể khác theo nhà cung cấp và phiên bản JDK. Có thể xem trợ giúp của runtime đang sử dụng:

~~~shell
java -version
java -help
java -X
~~~

Trên HotSpot, lệnh sau có thể in danh sách cờ cùng giá trị hiện tại:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Không coi một cờ là hợp lệ chỉ vì nó từng hoạt động trên một máy khác. Hãy xác nhận phiên bản runtime, nhà cung cấp và kết quả khởi chạy thực tế.

## 9. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Heap không thay đổi dù đã ghi `-Xmx` | Tùy chọn đặt sau main class hoặc sau tên JAR | Xem lệnh thực tế và `jcmd <pid> VM.flags` |
| `System.getProperty("app.profile")` trả về null | Chưa truyền `-D`, sai tên property hoặc cấu hình đến từ nguồn khác | Kiểm tra `VM.system_properties` và code đọc cấu hình |
| `args` chứa chuỗi `-Dapp.profile=prod` | `-D` đặt sau main class/JAR | Chuyển `-D` về trước điểm vào ứng dụng |
| Ứng dụng không nhận `--port` | Chưa có parser hoặc cú pháp không khớp | Kiểm tra parser và log các đối số nhận được |
| Thay đổi property nhưng hành vi không đổi | Thư viện đã đọc và cache giá trị lúc khởi động | Kiểm tra thời điểm đọc property và nơi lưu cấu hình |
| JVM từ chối một cờ `-XX` | Cờ không được hỗ trợ hoặc cú pháp khác ở phiên bản hiện tại | Kiểm tra trợ giúp và tài liệu đúng phiên bản JDK |

Một lỗi khác là nhầm biến môi trường với system property. Nếu triển khai đặt `APP_PROFILE=prod`, nhưng code chỉ gọi `System.getProperty("app.profile")`, giá trị có thể không được tìm thấy. Cần xác định rõ ứng dụng đang đọc nguồn nào.

Không nên đưa mật khẩu, token hoặc khóa bí mật vào tham số ứng dụng hay system property nếu có lựa chọn quản lý bí mật an toàn hơn. Dòng lệnh và dữ liệu chẩn đoán có thể bị ghi vào log hoặc hiển thị cho người có quyền quan sát tiến trình.

## 10. Ghi nhớ

- Tùy chọn JVM điều khiển runtime, ví dụ heap, stack, GC, agent và các cờ VM.
- System property là dữ liệu dạng khóa–giá trị trong tiến trình Java; `-Dkey=value` là cách phổ biến để thiết lập nó lúc khởi động.
- Application arguments được truyền cho `main(String[] args)`; ứng dụng tự phân tích và quyết định ý nghĩa.
- Launcher options như `-cp`, `-jar`, `-m` chọn cách launcher tìm và chạy chương trình.
- Các tùy chọn khởi động phải nằm trước điểm vào ứng dụng; các chuỗi sau điểm vào được chuyển thành tham số ứng dụng.
- Biến môi trường và system property là hai nguồn riêng biệt; JVM không tự động ánh xạ chúng.
- Không có thứ tự ưu tiên cấu hình chung cho mọi ứng dụng; cần kiểm tra quy tắc của ứng dụng hoặc framework.

Khi đọc một lệnh `java`, hãy tìm điểm vào ứng dụng trước, rồi phân loại từng thành phần theo nơi tiếp nhận: launcher, JVM, system properties hay mã ứng dụng. Cách đọc này giúp xác định nhanh một cấu hình đang tác động đến runtime hay chỉ được chuyển vào chương trình như dữ liệu đầu vào.

