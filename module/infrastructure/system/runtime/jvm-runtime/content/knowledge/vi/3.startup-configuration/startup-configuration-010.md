# Lưu cấu hình khởi động có thể tái lập giữa các môi trường

Một ứng dụng Java thường chạy ở máy lập trình, môi trường kiểm thử, staging và production. Nếu mỗi môi trường khởi động bằng một tập lệnh hoặc một bộ tùy chọn khác nhau, cùng một bản build có thể chạy với heap, garbage collector, múi giờ, profile hoặc đường dẫn cấu hình khác nhau. Khi có sự cố, nhóm vận hành khó xác định khác biệt nào đã tạo ra hành vi quan sát được.

Lưu cấu hình khởi động có thể tái lập nghĩa là xác định rõ những đầu vào làm nên một lần chạy, quản lý chúng theo phiên bản, quy định nguồn nào được phép ghi đè nguồn nào và có thể kiểm tra cấu hình thực tế của tiến trình. Mục tiêu là để cùng một bản phát hành khởi động theo một quy trình đã biết ở mọi môi trường, đồng thời cho phép những giá trị riêng của từng môi trường được cung cấp một cách có kiểm soát.

Trong phạm vi runtime JVM, cần quản lý riêng tùy chọn JVM, system property, tham số ứng dụng, biến môi trường, file cấu hình và phiên bản JDK. JVM không tự đặt ra thứ tự ưu tiên chung cho các nguồn cấu hình nghiệp vụ; ứng dụng và quy trình triển khai phải định nghĩa điều đó.

## 1. Cấu hình khởi động gồm những gì?

Một lần khởi chạy Java phụ thuộc vào nhiều nhóm đầu vào:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Phiên bản runtime | JDK 21, nhà cung cấp và bản phân phối cụ thể | Quyết định hành vi, tùy chọn và thư viện runtime |
| Tùy chọn JVM | `-Xms`, `-Xmx`, `-Xss`, `-XX:+UseG1GC` | Điều khiển heap, stack, GC và hành vi VM |
| System property | `-Duser.timezone=UTC`, `-Dapp.profile=prod` | Cung cấp các giá trị khóa–giá trị cho mã Java và thư viện |
| Tham số ứng dụng | `--port 8080`, `--config /etc/app/app.properties` | Điều khiển cách ứng dụng khởi chạy |
| Biến môi trường | `APP_PROFILE=prod` | Cung cấp cấu hình từ shell, container hoặc nền tảng triển khai |
| File cấu hình | `application-prod.properties` | Lưu các giá trị ứng dụng theo môi trường |
| Tài nguyên triển khai | giới hạn CPU/RAM, thư mục làm việc, volume | Ảnh hưởng đến tài nguyên và cách tiến trình nhìn thấy file |

Ví dụ, cùng một JAR có thể được khởi động bằng lệnh:

~~~shell
java -Xms512m -Xmx2g -XX:+UseG1GC -Duser.timezone=UTC -Dapp.profile=production -jar service.jar --config /etc/service/application.properties
~~~

Lệnh này cố định một số lựa chọn JVM và cung cấp thông tin cấu hình cho ứng dụng. Để tái lập được lần chạy, cần lưu lại cách tạo ra lệnh đó, phiên bản Java, nội dung file cấu hình liên quan và những giá trị do môi trường triển khai cung cấp.

Có thể xem cấu hình khởi động là một chuỗi đầu vào:

~~~mermaid
flowchart TD
    A["Mã nguồn và bản build"] --> E["Tiến trình Java"]
    B["Phiên bản JDK / JVM"] --> E
    C["Tùy chọn JVM và system properties"] --> E
    D["File cấu hình, biến môi trường, tham số ứng dụng"] --> E
    F["CPU, RAM, filesystem, working directory"] --> E
    E --> G["Hành vi runtime có thể quan sát"]
~~~

Một tập lệnh giống nhau chưa đủ bảo đảm hai lần chạy giống nhau nếu JDK, biến môi trường, giới hạn container hoặc file cấu hình khác nhau. Vì vậy, phải xác định và kiểm soát các đầu vào có ảnh hưởng.

## 2. Tách cấu hình dùng chung và cấu hình theo môi trường

Không nên duy trì nhiều bản sao gần giống nhau của toàn bộ lệnh khởi động. Hãy chia cấu hình thành hai phần:

- **Phần dùng chung:** các lựa chọn được áp dụng cho mọi môi trường, ví dụ cách nạp ứng dụng, cờ JVM đã được kiểm chứng, timezone hoặc chính sách logging.
- **Phần theo môi trường:** các giá trị thay đổi theo nơi chạy, ví dụ profile, endpoint dịch vụ phụ thuộc, cổng, đường dẫn file và giới hạn tài nguyên.

Ví dụ cấu trúc thư mục:

~~~text
service/
├── bin/
│   └── start.sh
├── config/
│   ├── jvm.options
│   ├── application.properties
│   ├── application-dev.properties
│   ├── application-staging.properties
│   └── application-prod.properties
├── lib/
└── service.jar
~~~

File `config/jvm.options` có thể lưu các tùy chọn JVM dùng chung:

~~~text
-Xms512m
-Xmx2g
-XX:+UseG1GC
-Duser.timezone=UTC
~~~

File `config/application-prod.properties` có thể chứa cấu hình ứng dụng không bí mật:

~~~properties
app.profile=production
app.http.port=8080
app.request-timeout=5s
app.logging.level=INFO
app.payment.endpoint=https://payments.example.internal
~~~

Các giá trị như endpoint, cổng hoặc timeout phải phản ánh hạ tầng thực tế của tổ chức; tên miền trong ví dụ chỉ có tính minh họa. Thông tin xác thực nên được lấy từ secret manager hoặc file secret được mount vào tiến trình, không ghi trực tiếp vào file cấu hình được commit.

Cách chia này giúp nhóm phát triển xem được cấu hình cơ sở, còn nhóm vận hành cung cấp các giá trị riêng của môi trường mà không phải sao chép và sửa toàn bộ lệnh khởi động.

## 3. Định nghĩa một quy trình khởi động duy nhất

Một wrapper script giúp chuẩn hóa thư mục làm việc, đường dẫn file, tùy chọn JVM và điểm vào ứng dụng. Ví dụ shell script:

~~~sh
#!/usr/bin/env sh
set -eu

APP_HOME="/opt/service"
JVM_OPTIONS="$APP_HOME/config/jvm.options"
APP_CONFIG="$APP_HOME/config/application-prod.properties"
APP_JAR="$APP_HOME/service.jar"

exec java @"$JVM_OPTIONS" \
  -Dapp.profile=production \
  -jar "$APP_JAR" \
  --config "$APP_CONFIG"
~~~

Trong ví dụ:

- `APP_HOME` xác định vị trí cài đặt ứng dụng, không phụ thuộc thư mục mà người vận hành đang đứng.
- `@config/jvm.options` dùng argument file của Java launcher để nạp nhiều tùy chọn từ một file.
- `-Dapp.profile=production` thiết lập system property lúc khởi động.
- `--config` là tham số do ứng dụng định nghĩa.
- `exec` thay tiến trình shell bằng tiến trình Java, giúp tín hiệu dừng từ hệ điều hành hoặc container được chuyển đến tiến trình ứng dụng theo cách trực tiếp hơn.

Java launcher hỗ trợ argument file với cú pháp `@tên-file`. File này có thể chứa các tùy chọn launcher/JVM, giúp lệnh khởi động ngắn hơn và dễ review. Cú pháp quoting trong argument file có quy tắc riêng của Java launcher; hãy kiểm tra tài liệu đúng JDK nếu đường dẫn hoặc giá trị chứa khoảng trắng, dấu nháy hay ký tự đặc biệt.

Không nên giả định mọi môi trường đều dùng shell POSIX. Trên Windows, có thể cung cấp wrapper PowerShell hoặc batch tương ứng, nhưng các wrapper cần truyền cùng tập tùy chọn và tham số. Hãy kiểm thử lệnh thực tế trên từng nền tảng triển khai.

### 3.1. Phân biệt file tùy chọn với biến `JAVA_OPTS`

Một biến như `JAVA_OPTS` thường là quy ước do script triển khai tự định nghĩa. Lệnh `java` không tự động đọc biến này.

Ví dụ script có thể mở rộng biến đó:

~~~sh
JAVA_OPTS="-Xms512m -Xmx2g"
exec java $JAVA_OPTS -jar "$APP_JAR"
~~~

Việc tách chuỗi thành các đối số phụ thuộc shell và cách quoting. Khi giá trị có khoảng trắng hoặc ký tự đặc biệt, cách mở rộng không cẩn thận có thể làm sai ranh giới đối số. Argument file thường dễ quản lý hơn đối với một tập tùy chọn tĩnh.

Ngoài ra, một số môi trường có các biến được JDK/JVM nhận diện:

| Biến | Vai trò | Lưu ý |
|---|---|---|
| `JDK_JAVA_OPTIONS` | JDK 9+ launcher thêm nội dung biến vào đầu dòng lệnh launcher | Dùng cho tùy chọn launcher/JVM được hỗ trợ; launcher có thể cảnh báo khi biến được đặt |
| `JAVA_TOOL_OPTIONS` | JVM đọc khi tạo VM, hữu ích cả với một số tiến trình khởi tạo JVM qua API | Không phải nơi thay thế cho mọi launcher option |
| `_JAVA_OPTIONS` | Biến được một số triển khai HotSpot nhận diện | Không phải giao diện chuẩn đa JVM; tránh phụ thuộc nếu cần tính di động |
| `JAVA_OPTS` | Quy ước thường được wrapper script hoặc công cụ triển khai sử dụng | Không có hiệu lực nếu script không đọc biến này |

Nếu một máy có cả argument file, script và biến môi trường JVM, tùy chọn có thể đến từ nhiều nơi. Khi debug, cần kiểm tra toàn bộ nguồn chứ không chỉ file `jvm.options`.

## 4. Định nghĩa rõ thứ tự ưu tiên cấu hình ứng dụng

Một giá trị như cổng HTTP có thể xuất hiện trong file mặc định, file theo profile, biến môi trường, system property và tham số command line. Java không áp đặt thứ tự ưu tiên cho những nguồn nghiệp vụ này. Ứng dụng phải định nghĩa thứ tự và thực thi nhất quán.

Một quy ước có thể dùng:

~~~text
Giá trị mặc định trong ứng dụng
        ↓
File cấu hình chung
        ↓
File cấu hình theo profile
        ↓
Biến môi trường
        ↓
System property
        ↓
Tham số command line
        ↓
Giá trị đã xác thực
~~~

Quy tắc này chỉ là một lựa chọn thiết kế. Framework có thể có quy tắc khác, vì vậy hãy ghi lại chính sách thực tế của ứng dụng. Nếu dùng framework có sẵn, cần dựa vào thứ tự property source mà framework công bố.

Ví dụ ứng dụng có thể đọc các nguồn một cách tường minh:

~~~java
public final class StartupConfig {
    private StartupConfig() {}

    public static String resolveProfile(String[] args) {
        String fromArgs = findOption(args, "--profile");
        if (fromArgs != null) {
            return fromArgs;
        }

        String fromProperty = System.getProperty("app.profile");
        if (fromProperty != null && !fromProperty.isBlank()) {
            return fromProperty;
        }

        String fromEnvironment = System.getenv("APP_PROFILE");
        if (fromEnvironment != null && !fromEnvironment.isBlank()) {
            return fromEnvironment;
        }

        return "local";
    }

    private static String findOption(String[] args, String option) {
        for (int i = 0; i < args.length; i++) {
            if (option.equals(args[i]) && i + 1 < args.length) {
                return args[i + 1];
            }
        }
        return null;
    }
}
~~~

Đoạn mã minh họa một thứ tự ưu tiên đơn giản: tham số command line, system property, biến môi trường rồi mặc định. Một ứng dụng thực tế còn phải kiểm tra đối số lặp, thiếu giá trị, giá trị không hợp lệ và các tùy chọn không được nhận diện.

Không nên để cùng một cấu hình có nhiều cách ghi mà không có quy tắc phân giải. Ví dụ, nếu `APP_PROFILE=staging` nhưng `-Dapp.profile=production`, startup log nên cho biết profile cuối cùng là gì và nguồn nào đã cung cấp giá trị đó.

## 5. Quản lý profile và file cấu hình theo môi trường

Profile giúp chọn một tập cấu hình ứng dụng. Tên profile là quy ước của ứng dụng hoặc framework, không phải một tùy chọn JVM đặc biệt.

Ví dụ:

~~~shell
java -Dapp.profile=staging -jar service.jar --config config/application.properties
~~~

Ứng dụng có thể nạp file chung trước rồi nạp file riêng theo profile:

~~~text
config/
├── application.properties
├── application-dev.properties
├── application-staging.properties
└── application-prod.properties
~~~

File chung chứa các giá trị an toàn có thể chia sẻ. File theo profile ghi đè các giá trị được phép thay đổi. Cần tránh nhân bản toàn bộ file chung sang từng profile, vì các bản sao dễ lệch nhau theo thời gian.

Một quy trình triển khai tốt cần xác định:

1. Profile mặc định khi không truyền giá trị.
2. Tên profile hợp lệ và hành vi khi tên không hợp lệ.
3. File nào được nạp cho mỗi profile.
4. Thứ tự file chung và file theo môi trường.
5. Giá trị nào được phép ghi đè từ environment, system property hoặc command line.
6. Cách kiểm tra cấu hình bắt buộc trước khi mở cổng hoặc nhận traffic.

Nếu thiếu endpoint hoặc cổng không hợp lệ, ứng dụng nên dừng với thông báo rõ ràng ngay lúc khởi động. Một tiến trình khởi động thành công nhưng dùng cấu hình sai thường khó phát hiện hơn một tiến trình báo lỗi sớm.

## 6. Chuẩn hóa những yếu tố ảnh hưởng đến tính nhất quán

Một số khác biệt môi trường có thể làm thay đổi hành vi Java ngay cả khi file tùy chọn giống nhau.

### 6.1. Phiên bản và nhà cung cấp JDK

Cùng một cờ `-XX` có thể có giá trị mặc định khác nhau, bị loại bỏ hoặc không được hỗ trợ ở runtime khác. Hãy ghi rõ:

- Phiên bản JDK cần dùng, ví dụ major version và mức cập nhật đã kiểm thử.
- Nhà cung cấp và bản phân phối JVM.
- Kiến trúc CPU và hệ điều hành nếu chúng ảnh hưởng đến artifact hoặc native library.
- Cách cài đặt runtime hoặc image container đã được xác định.

Trong CI và production, dùng cùng một dòng runtime đã được kiểm thử. Với container, nên cố định tag phiên bản cụ thể; nếu quy trình yêu cầu khả năng tái lập nghiêm ngặt, có thể cố định cả image digest. Tag chung như `latest` khiến nội dung image thay đổi theo thời gian.

### 6.2. Heap và giới hạn container

Có hai cách cấu hình bộ nhớ thường gặp:

~~~shell
# Dung lượng heap cố định
-Xms512m
-Xmx2g
~~~

~~~shell
# Chọn heap theo tỷ lệ bộ nhớ JVM nhận diện
-XX:MaxRAMPercentage=70
~~~

Đây là hai chiến lược cần lựa chọn có chủ đích. Khi đặt `-Xmx`, giới hạn heap tối đa được chỉ định trực tiếp; `MaxRAMPercentage` thường hữu ích khi muốn heap phụ thuộc giới hạn bộ nhớ khả dụng mà JVM nhận diện, chẳng hạn trong container. Không nên giả định tỷ lệ này tính trên toàn bộ RAM vật lý của máy.

Heap không phải toàn bộ memory footprint của tiến trình. Metaspace, code cache, thread stack, direct buffer, thư viện native và bộ nhớ khác cũng tiêu thụ RAM. Vì vậy, đặt `-Xmx` bằng toàn bộ memory limit của container có thể khiến tiến trình bị hệ điều hành kết thúc do vượt giới hạn.

Cần thống nhất giới hạn CPU/RAM của môi trường triển khai và kiểm tra JVM có nhận diện container resource limits hay không. Với mỗi môi trường, lưu lại cả memory limit của container và cấu hình heap để có thể giải thích khác biệt.

### 6.3. Locale, timezone và encoding

Các giá trị môi trường có thể làm thay đổi định dạng ngày giờ, số, văn bản và cách ứng dụng xử lý dữ liệu.

Có thể thiết lập timezone tường minh:

~~~shell
-Duser.timezone=UTC
~~~

Nếu ứng dụng cần locale cố định, có thể quy định các property liên quan như `user.language` và `user.country`, đồng thời kiểm thử trên JDK mục tiêu. Đối với encoding, hành vi mặc định thay đổi theo phiên bản JDK và môi trường; JDK 18 trở lên mặc định UTF-8 theo JEP 400. Nếu cần đặt `file.encoding` rõ ràng, hãy xác nhận runtime mục tiêu hỗ trợ hành vi đó và kiểm tra các API, thư viện thực tế đang dùng.

### 6.4. Thư mục làm việc và đường dẫn

Đường dẫn tương đối phụ thuộc working directory của tiến trình. Lệnh chạy từ thư mục dự án có thể thành công, nhưng service manager hoặc container lại chạy từ thư mục khác.

Ưu tiên đường dẫn tuyệt đối cho file cấu hình quan trọng, hoặc xác định working directory rõ ràng trong wrapper/deployment manifest. Log giá trị `user.dir` khi điều tra sự cố. Kiểm tra quyền đọc file, quyền ghi thư mục log và cách mount volume ở từng môi trường.

## 7. Quản lý bí mật và dữ liệu nhạy cảm

Tính tái lập không có nghĩa là đưa mọi giá trị vào một file được version control. Mật khẩu, token, private key và thông tin xác thực phải được cấp qua cơ chế quản lý bí mật phù hợp với nền tảng.

Không nên đặt secret trực tiếp trong:

- `-Dpassword=...` hoặc `-Dtoken=...`.
- Tham số command line như `--password ...`.
- File `.env` hoặc file cấu hình được commit vào repository.
- Startup log, output `jcmd VM.system_properties` hoặc báo cáo chẩn đoán công khai.

Dòng lệnh và system properties có thể được quan sát bởi người có quyền truy cập tiến trình hoặc được thu thập trong log. Biến môi trường cũng có thể bị lộ qua công cụ quản trị và cấu hình triển khai. Nên dùng secret manager, cơ chế cấp credential của nền tảng hoặc file secret được mount với quyền truy cập giới hạn.

Repository có thể lưu file mẫu:

~~~text
APP_PROFILE=staging
APP_HTTP_PORT=8080
APP_CREDENTIAL_FILE=/run/secrets/service-credential
~~~

File mẫu chỉ ghi tên biến và ví dụ không nhạy cảm. Giá trị bí mật thực tế được cung cấp ngoài repository. Ứng dụng cần xác thực file secret tồn tại, có quyền đọc phù hợp và không in nội dung secret ra log.

## 8. Ghi nhận cấu hình thực tế khi khởi động

Để tái lập sự cố, cần biết tiến trình thực sự chạy với cấu hình nào. Có thể ghi một startup summary an toàn gồm:

- Phiên bản Java và nhà cung cấp runtime.
- Tên ứng dụng, phiên bản build hoặc commit.
- Profile đã chọn và nguồn cung cấp profile.
- Đường dẫn file cấu hình đã nạp, tốt nhất kèm checksum hoặc phiên bản artifact.
- Các giá trị không nhạy cảm như cổng, timezone, giới hạn timeout.
- Heap tối đa, collector và một số cờ runtime quan trọng.
- Giới hạn CPU/RAM của môi trường triển khai.

Ví dụ đọc thông tin runtime trong Java:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

public final class StartupReport {
    public static void print() {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.home=" + System.getProperty("java.home"));
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println("app.profile=" + System.getProperty("app.profile"));
        System.out.println("jvm.input.arguments=" + runtime.getInputArguments());
    }
}
~~~

Đây là ví dụ đơn giản. Trong production, không nên in toàn bộ system properties hoặc toàn bộ đối số JVM nếu chúng có thể chứa secret. Hãy lọc danh sách cho phép (allowlist) các giá trị được phép ghi. Nguồn cấu hình và phiên bản file có thể hữu ích hơn việc in toàn bộ nội dung.

## 9. Đối chiếu cấu hình thực tế bằng công cụ JDK

Khi tiến trình chạy khác với cấu hình trong repository, hãy kiểm tra tiến trình đang hoạt động.

~~~shell
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

- `VM.command_line` cho biết dòng lệnh VM được báo cáo.
- `VM.flags` cho biết các cờ VM hiện tại mà HotSpot báo cáo.
- `VM.system_properties` liệt kê system properties hiện tại.

Trong ứng dụng, `RuntimeMXBean.getInputArguments()` cho biết các đối số truyền cho VM. `System.getenv("APP_PROFILE")` đọc giá trị môi trường mà tiến trình kế thừa. Mảng `args` trong `main` cho biết tham số ứng dụng. Ba nguồn này cần được kiểm tra riêng.

Để đối chiếu hai môi trường, có thể lập bảng:

| Hạng mục | Development | Production | Cần xác nhận |
|---|---|---|---|
| JDK vendor/version | Giá trị thực tế | Giá trị thực tế | Có cùng runtime đã kiểm thử? |
| JVM options | Giá trị thực tế | Giá trị thực tế | Khác biệt nào có chủ đích? |
| System properties | Giá trị đã lọc | Giá trị đã lọc | Property nào ảnh hưởng hành vi? |
| Application args | Danh sách đã lọc | Danh sách đã lọc | Có cùng cú pháp và parser? |
| Profile/config file | Tên và checksum | Tên và checksum | Đúng file theo môi trường? |
| CPU/RAM limit | Giới hạn thực tế | Giới hạn thực tế | Có ảnh hưởng đến heap và thread? |
| Working directory | Đường dẫn | Đường dẫn | Đường dẫn tương đối có ổn định? |

Không cần ép mọi giá trị phải giống nhau. Điều quan trọng là phân biệt được khác biệt có chủ đích (ví dụ endpoint hoặc giới hạn production) với khác biệt vô tình (ví dụ JDK khác phiên bản hoặc thiếu một cờ bắt buộc).

## 10. Quy trình tạo một lần khởi động có thể tái lập

Có thể áp dụng quy trình sau cho một dịch vụ Java:

1. **Chốt runtime:** ghi rõ JDK vendor, phiên bản, kiến trúc và cách phân phối runtime.
2. **Liệt kê đầu vào:** xác định JVM options, system properties, application arguments, environment variables, file cấu hình và tài nguyên container.
3. **Tách phần dùng chung và phần theo môi trường:** chỉ đưa khác biệt có lý do vào profile hoặc manifest riêng.
4. **Định nghĩa precedence:** ghi rõ nguồn nào thắng khi cùng một khóa xuất hiện ở nhiều nơi.
5. **Tạo wrapper hoặc manifest chuẩn:** tập trung cách gọi Java, đường dẫn và điểm vào ứng dụng.
6. **Xác thực sớm:** kiểm tra profile, file, giá trị bắt buộc, quyền truy cập và giới hạn tài nguyên trước khi nhận traffic.
7. **Ghi startup summary an toàn:** lưu runtime, build, profile, file cấu hình và các thông số không nhạy cảm.
8. **Đối chiếu giữa môi trường:** dùng công cụ JDK và manifest triển khai để xác nhận tiến trình thực sự nhận đúng cấu hình.

Một thay đổi cấu hình cần được review như thay đổi mã nguồn: có người chịu trách nhiệm, có lý do, có kiểm thử ở môi trường phù hợp và có khả năng quay lại phiên bản trước. Khi sự cố xảy ra, hãy giữ lại manifest và startup summary của lần chạy lỗi để so sánh với lần chạy tốt.

## 11. Ghi nhớ

- Một lần chạy Java phụ thuộc vào JDK, tùy chọn JVM, system properties, tham số ứng dụng, biến môi trường, file cấu hình và tài nguyên triển khai.
- Lưu cấu hình dùng chung trong repository hoặc argument file; cấp giá trị riêng của môi trường bằng profile và cơ chế triển khai có kiểm soát.
- `JAVA_OPTS` thường là quy ước của script; Java launcher không tự động đọc biến này. `JDK_JAVA_OPTIONS` và `JAVA_TOOL_OPTIONS` có cơ chế riêng, cần kiểm tra nguồn tùy chọn thực tế.
- Ứng dụng phải định nghĩa thứ tự ưu tiên cấu hình. JVM không áp đặt precedence chung giữa file, environment, system property và command line.
- Cố định JDK, image và giới hạn tài nguyên cần thiết để giảm khác biệt giữa các lần chạy.
- Không commit secret hoặc đưa secret vào dòng lệnh, system properties hay startup log.
- Dùng startup summary, `RuntimeMXBean` và `jcmd` để xác nhận cấu hình thực tế của tiến trình.

Khi một dịch vụ chạy khác nhau giữa development, staging và production, hãy so sánh các đầu vào khởi động có thể quan sát được trước: runtime, JVM flags, system properties, application arguments, environment, file cấu hình và giới hạn tài nguyên. Khi các đầu vào này được lưu và kiểm tra có hệ thống, nhóm có thể tái tạo lần chạy và giải thích khác biệt runtime bằng bằng chứng cụ thể.

