# jlink và tạo runtime image từ các module cần thiết

## 1. jlink giải quyết vấn đề gì?

Một bản JDK đầy đủ cung cấp nhiều module và công cụ, trong khi một ứng dụng production thường chỉ cần một phần của chúng để chạy. Nếu phân phối toàn bộ JDK cho mọi service, container image có thể chứa module, header, man page và công cụ phát triển mà process không sử dụng.

**jlink** là công cụ của JDK dùng để liên kết các module thành một runtime image tùy biến. Người vận hành chọn các module gốc cần thiết; jlink giải quyết quan hệ phụ thuộc module và tạo một runtime image có thể chạy ứng dụng Java mà không cần cài một JDK đầy đủ trên máy đích.

Runtime image được tạo có thể:

- Giảm dung lượng runtime được phân phối.
- Giảm kích thước một số container image.
- Giảm thời gian truyền và lưu trữ image khi runtime chiếm phần đáng kể.
- Giới hạn tập module có sẵn trong môi trường chạy.
- Chuẩn hóa runtime đi cùng ứng dụng, tránh phụ thuộc JDK cài trên host.

jlink không biên dịch ứng dụng thành native executable. Runtime image vẫn chứa Java runtime và chạy bytecode trên JVM. Nó cũng không tự loại bỏ dependency bên ngoài JDK, không làm heap nhỏ theo tỷ lệ dung lượng image và không bảo đảm startup nhanh hơn nếu bottleneck nằm ở application initialization hoặc I/O.

## 2. JDK module và runtime image

Từ Java Platform Module System (JPMS), nền tảng Java được chia thành các module có tên và quan hệ phụ thuộc. Một module có thể cung cấp package, yêu cầu module khác hoặc khai báo service mà nó sử dụng/cung cấp.

Ví dụ một số module:

| Module | Chức năng tiêu biểu |
|---|---|
| java.base | Các API nền tảng như java.lang, java.util, java.io và java.net |
| java.logging | Java Logging API |
| java.sql | JDBC API |
| java.naming | JNDI |
| java.management | JMX và Management API |
| java.instrument | Instrumentation API cho agent |
| jdk.crypto.ec | Provider mật mã elliptic-curve trong JDK |
| jdk.jfr | Java Flight Recorder API và thành phần runtime liên quan |
| jdk.jcmd | Công cụ chẩn đoán jcmd trong JDK image phù hợp |

Ứng dụng modular có thể khai báo dependency trong module-info.java. Ứng dụng classpath thường không có module descriptor riêng, nhưng các thư viện và JDK API mà nó sử dụng vẫn được ánh xạ tới module nền tảng.

### 2.1. Module gốc và dependency closure

Khi gọi jlink với tùy chọn add-modules, danh sách truyền vào là các module gốc. jlink phân tích requires và thêm các module phụ thuộc cần thiết để tạo runtime image hợp lệ.

Ví dụ, nếu chọn java.sql, các module mà java.sql yêu cầu cũng được đưa vào theo quy tắc module resolution. Không cần liệt kê thủ công mọi dependency bắc cầu.

Tuy nhiên, dependency được gọi qua reflection, tên class lấy từ cấu hình, ServiceLoader hoặc native integration có thể không xuất hiện trong static dependency graph. Người xây dựng runtime vẫn phải xác minh các tính năng thực tế.

### 2.2. Runtime image không chứa ứng dụng theo mặc định

jlink tạo runtime image từ module của JDK. Nó không tự đóng gói application JAR, cấu hình, thư viện bên thứ ba hoặc native library riêng của ứng dụng.

Thông thường, build pipeline tạo runtime image trước, sau đó đóng gói runtime image cùng application artifact vào container hoặc thư mục phân phối.

## 3. Kiểm tra module có trong JDK

Trước khi tạo image, xác định JDK dùng làm nguồn:

~~~bash
java -version
jlink --version
java --list-modules
~~~

Các lệnh trên giúp xác nhận phiên bản runtime và danh sách module có sẵn. jlink thường lấy module từ thư mục jmods của JDK tương ứng. Vì vậy, hãy dùng jlink cùng JDK build mà bạn muốn chuẩn hóa làm runtime.

Không nên lấy jlink từ một JDK khác phiên bản hoặc vendor rồi liên kết module tùy tiện. Runtime image cần nhất quán với JDK module set và nền tảng mục tiêu.

## 4. Xác định module ứng dụng cần

Có ba nguồn thông tin thường được kết hợp:

1. Module descriptor của ứng dụng và thư viện modular.
2. Phân tích static dependency bằng jdeps.
3. Kiểm thử các tính năng động trong môi trường gần production.

### 4.1. Dùng jdeps làm điểm khởi đầu

Với một JAR classpath, có thể chạy:

~~~bash
jdeps --print-module-deps --ignore-missing-deps app.jar
~~~

Hoặc xem dependency module ở mức chi tiết hơn:

~~~bash
jdeps --list-deps app.jar
~~~

jdeps phân tích bytecode và các tham chiếu có thể nhận diện để suy ra module JDK cần thiết. Với ứng dụng modular, nó cũng có thể phân tích module descriptor và module path.

Không coi kết quả jdeps là danh sách đầy đủ tuyệt đối. Phân tích static có thể bỏ sót:

- Class được nạp qua Class.forName với tên lấy từ file cấu hình.
- Service provider được phát hiện khi chạy.
- JDBC driver được đăng ký qua service descriptor.
- Security provider hoặc plugin được nạp theo cấu hình.
- Reflection và dynamic proxy.
- JNI/FFM và native library.
- Code path chỉ được gọi trong production.

Nếu dùng tùy chọn ignore-missing-deps, hãy xem cảnh báo và xử lý các dependency bị bỏ qua. Tùy chọn này không làm dependency biến mất; nó chỉ cho phép phân tích tiếp tục khi có tham chiếu chưa giải quyết.

### 4.2. Module descriptor

Với ứng dụng modular, module-info.java mô tả dependency tĩnh:

~~~java
module com.example.orders {
    requires java.logging;
    requires java.sql;

    exports com.example.orders.api;
}
~~~

Khai báo requires thể hiện dependency module ở cấp module system. Tuy nhiên, code vẫn có thể sử dụng reflection hoặc service loading; hãy kiểm tra thêm các đường nạp động.

### 4.3. Kiểm tra theo tính năng

Lập danh sách tính năng mà ứng dụng sử dụng và xác minh runtime image có module tương ứng:

| Tính năng | Module có thể cần xem xét |
|---|---|
| JDBC | java.sql và module/driver bên thứ ba |
| JNDI | java.naming |
| JMX | java.management; có thể cần jdk.management |
| Java agent | java.instrument |
| JFR | jdk.jfr |
| TLS dùng EC cipher/key | jdk.crypto.ec |
| XML API và parser | Module JDK tương ứng và provider thực tế |
| AWT/Swing hoặc font | java.desktop và tài nguyên hệ thống cần thiết |
| Locale mở rộng | jdk.localedata |

Đây là gợi ý kiểm tra, không phải mapping bắt buộc cho mọi ứng dụng. Provider và thư viện có thể thay đổi module thực tế cần thiết.

## 5. Tạo runtime image tối thiểu

Ví dụ một ứng dụng dùng logging và JDBC:

~~~bash
jlink \
  --add-modules java.base,java.logging,java.sql \
  --output runtime-image
~~~

jlink giải quyết dependency module và tạo thư mục runtime-image. Có thể chạy Java từ image vừa tạo:

~~~bash
./runtime-image/bin/java -version
./runtime-image/bin/java --list-modules
~~~

Trên Windows, executable nằm trong thư mục bin với tên java.exe. Đường dẫn và cú pháp shell thay đổi theo hệ điều hành.

### 5.1. Chọn root module

Nên bắt đầu với danh sách module được suy ra từ jdeps, module descriptor và yêu cầu tính năng. Sau đó bổ sung module động đã được xác minh.

Không nên thêm toàn bộ module chỉ để làm lỗi biến mất nếu mục tiêu là runtime tối giản. Nhưng cũng không nên bỏ module chỉ vì một lần smoke test đơn giản chưa chạm tới tính năng đó.

### 5.2. Dùng module aggregate

Một số module aggregate như java.se gom nhiều module Java SE. Chọn aggregate module có thể đơn giản hóa cấu hình nhưng runtime image sẽ lớn hơn so với danh sách module cụ thể.

Đây là lựa chọn hợp lý khi tính tương thích quan trọng hơn kích thước hoặc khi chưa thể xác định chính xác module set. Sau khi có dữ liệu vận hành, có thể thu hẹp dần và kiểm thử lại.

## 6. Các tùy chọn giảm kích thước runtime image

jlink có các tùy chọn để loại bỏ tài liệu hoặc thông tin không cần cho runtime thông thường.

| Tùy chọn | Tác dụng | Lưu ý |
|---|---|---|
| --strip-debug | Loại bỏ thông tin debug khỏi các thành phần được hỗ trợ | Có thể ảnh hưởng khả năng debug sâu |
| --no-man-pages | Không đóng gói man pages | Không ảnh hưởng thực thi Java thông thường |
| --no-header-files | Không đóng gói C header files | Phù hợp runtime không dùng để phát triển JNI |
| --compress=2 | Nén tài nguyên runtime theo mức hỗ trợ | Có thể đổi CPU/space trade-off lúc truy cập |
| --strip-native-commands | Loại bỏ một số native command không cần | Kiểm tra công cụ vận hành trước khi bỏ |
| --include-locales | Chỉ giữ locale được chỉ định trong cấu hình hỗ trợ | Cần jdk.localedata và locale list phù hợp |

Ví dụ:

~~~bash
jlink \
  --add-modules java.base,java.logging,java.sql \
  --strip-debug \
  --no-man-pages \
  --no-header-files \
  --compress=2 \
  --output runtime-image
~~~

Các tùy chọn có thể khác giữa JDK version/vendor. Kiểm tra jlink --help trên chính JDK dùng để build.

### 6.1. Nén và startup

Nén runtime image có thể giảm dung lượng lưu trữ/truyền tải nhưng có thể tăng công việc giải nén hoặc truy cập resource tùy cách triển khai. Đừng suy ra image nhỏ hơn luôn làm startup process nhanh hơn.

Đo image size, pull time, startup và CPU riêng. Trong môi trường image đã được cache trên node, lợi ích pull có thể nhỏ hơn môi trường scale-out sang node mới.

### 6.2. Locale data

Một số ứng dụng cần locale data mở rộng để format ngày tháng, số, tiền tệ hoặc collation. Nếu tạo runtime image quá nhỏ và thiếu jdk.localedata hoặc locale cần thiết, behavior có thể khác giữa development và production.

Nếu dùng include-locales, xác minh các locale được hỗ trợ thực tế. Không loại bỏ locale chỉ dựa trên ngôn ngữ mặc định của container.

## 7. Service binding và ServiceLoader

Java service provider mechanism cho phép module khai báo service và provider. Ứng dụng có thể tìm provider lúc chạy thông qua ServiceLoader.

Tùy chọn bind-services của jlink yêu cầu tool liên kết các provider cần thiết theo service binding khi tạo runtime image. Điều này có thể thêm module provider vào image.

Ví dụ:

~~~bash
jlink \
  --add-modules java.base,java.sql \
  --bind-services \
  --output runtime-with-services
~~~

Không bật bind-services một cách máy móc. Nó có thể kéo thêm module và làm image lớn hơn. Hãy kiểm tra provider nào được phát hiện, provider nào ứng dụng thực sự cần và các service descriptor của dependency.

ServiceLoader cũng có thể tìm provider từ thư viện bên thứ ba nằm trên classpath. jlink không tự đóng gói toàn bộ JAR dependency đó.

## 8. Launcher cho ứng dụng

Runtime image có thể chứa launcher script riêng để gọi Java với classpath, module path và main class thích hợp.

Ví dụ script trên Linux:

~~~bash
#!/bin/sh
APP_HOME="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
exec "$APP_HOME/runtime/bin/java" \
  -cp "$APP_HOME/app/app.jar:$APP_HOME/app/lib/*" \
  com.example.Main "$@"
~~~

Script cần điều chỉnh separator theo OS. Windows dùng dấu chấm phẩy trong classpath; Linux/macOS thường dùng dấu hai chấm.

Với ứng dụng modular, có thể dùng module path và main module:

~~~bash
runtime-image/bin/java \
  --module-path app-modules \
  --module com.example.orders/com.example.orders.Main
~~~

jlink cũng hỗ trợ tùy chọn launcher cho module trong các cấu hình phù hợp. Cần dùng đúng cú pháp module/main class và kiểm tra lệnh được tạo.

### 8.1. Truyền JVM options

Launcher nên cho phép cấu hình heap, GC, logging, JFR và system properties theo môi trường. Tránh hard-code các giá trị production vào runtime image nếu chúng cần thay đổi theo container limit hoặc workload.

Ví dụ:

~~~bash
exec "$JAVA_HOME/bin/java" \
  -XX:MaxRAMPercentage=65 \
  -Xlog:gc*:file=/var/log/app/gc.log:time,uptime,level,tags \
  -jar "$APP_HOME/app.jar"
~~~

Giá trị heap percentage chỉ là ví dụ. Hãy dành headroom cho Metaspace, thread stacks, direct buffers, code cache và native memory.

## 9. Native library và tính tương thích nền tảng

jlink tạo runtime image cho nền tảng mà JDK nguồn hỗ trợ. Runtime image có chứa native library của JVM và các module JDK tương ứng.

Nếu ứng dụng dùng JNI/FFM hoặc thư viện native bên thứ ba, cần đưa đúng binary vào final image và bảo đảm tương thích:

- OS và ABI.
- CPU architecture.
- libc hoặc runtime library cần thiết.
- Shared library dependencies.
- Quyền đọc/thực thi và đường dẫn loader.

Một runtime image được tạo trên Linux không thể mặc định dùng trên Windows. Image cho x86-64 cũng không thể mặc định dùng trên ARM64.

### 9.1. Kiểm tra thư viện động

Trên Linux, công cụ như ldd có thể giúp xem shared library dependency của native executable/library. Không chạy ldd trên binary không tin cậy; với artifact không tin cậy, dùng công cụ phân tích ELF an toàn hơn theo chính sách bảo mật.

Trong container tối giản, thiếu libc compatibility, CA certificates hoặc thư viện native có thể làm JVM hoặc application library không khởi động dù module Java đã đủ.

### 9.2. TLS và security provider

Ứng dụng HTTPS có thể cần security provider và thuật toán tương ứng. Ví dụ, một số TLS key exchange hoặc certificate sử dụng elliptic curve cần provider trong jdk.crypto.ec.

Nếu thiếu provider, một số endpoint TLS có thể thất bại dù endpoint khác vẫn hoạt động. Kiểm thử TLS với certificate, cipher và protocol thực tế của production.

Không tự ý bỏ security provider hoặc thay đổi java.security chỉ để giảm vài MB runtime image.

## 10. Diagnostics trong runtime image tối giản

Runtime image chỉ chứa các module được liên kết. Các công cụ chẩn đoán như jcmd, jstack, jmap hoặc jfr có thể không có nếu module tương ứng không được đưa vào hoặc tool không được cung cấp trong image.

Trước khi bỏ JDK tool, xác định quy trình production cần:

- Thread dump khi có deadlock hoặc starvation.
- Heap dump khi gặp OutOfMemoryError.
- JFR recording để phân tích CPU, allocation và thread.
- GC log để phân tích pause và memory pressure.
- Attach diagnostics bằng jcmd.

Có thể thêm module công cụ phù hợp vào runtime image hoặc cung cấp diagnostics container/image tương thích với process. Quy trình attach còn phụ thuộc quyền, namespace, filesystem và JDK build.

Không nên giả định cài một jcmd bất kỳ từ JDK khác là có thể attach an toàn vào mọi JVM. Công cụ và target runtime nên tương thích.

## 11. Kiểm tra runtime image sau khi tạo

Một runtime image thành công về mặt build chưa chứng minh ứng dụng production chạy được. Cần kiểm tra theo nhiều lớp.

### 11.1. Kiểm tra module set

~~~bash
runtime-image/bin/java --list-modules
~~~

Đối chiếu danh sách với module yêu cầu. Nếu ứng dụng cần công cụ runtime bổ sung, kiểm tra module tương ứng.

### 11.2. Chạy smoke test

~~~bash
runtime-image/bin/java \
  -cp "app.jar:lib/*" \
  com.example.Main
~~~

Smoke test phải đi qua các tính năng quan trọng: cấu hình, logging, TLS, database, serialization, service provider, reflection và native library nếu ứng dụng sử dụng.

### 11.3. Chạy integration test

Kiểm tra:

- Startup và readiness.
- API hoặc job chính.
- JDBC driver và kết nối database.
- TLS trust store và provider.
- Locale/date/number formatting.
- JMX/metrics/APM agent nếu dùng.
- JFR/GC logging/thread dump theo quy trình vận hành.
- Shutdown signal và cleanup.

Kiểm thử trên runtime image cuối cùng, không chỉ trên JDK build stage.

### 11.4. Dùng log khi thiếu module

Khi một class hoặc provider không tìm thấy, lỗi có thể xuất hiện dưới dạng ClassNotFoundException, NoClassDefFoundError, ServiceConfigurationError hoặc lỗi provider cụ thể.

Đọc stack trace và class loading log để xác định class/module thiếu. Không thêm mọi module theo phỏng đoán; xác định dependency và tái tạo image.

## 12. jlink trong multi-stage container build

Một cách triển khai phổ biến là dùng JDK đầy đủ ở build stage và runtime image tùy biến ở final stage.

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./mvnw -q package
RUN jdeps --print-module-deps --ignore-missing-deps target/app.jar > modules.txt
RUN jlink --add-modules "$(cat modules.txt),jdk.crypto.ec" \
    --strip-debug --no-man-pages --no-header-files \
    --output /opt/runtime

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /opt/runtime /opt/java
COPY --from=build /src/target/app.jar /app/app.jar
ENTRYPOINT ["/opt/java/bin/java", "-jar", "/app/app.jar"]
~~~

Đây là ví dụ cấu trúc, không phải Dockerfile dùng nguyên trạng. Module list từ jdeps phải được review; ví dụ bổ sung jdk.crypto.ec chỉ đúng khi ứng dụng cần provider đó. Phải thêm JAR dependency, native library, CA certificates và resource cần thiết vào final stage.

### 12.1. Giữ build và runtime nhất quán

Dùng cùng JDK vendor/version/build cho jdeps và jlink. Final image nên dùng base OS tương thích với runtime image và native library.

Nếu build trên một OS nhưng chạy trên OS khác, cần kiểm tra ABI và native dependencies. Với multi-architecture image, tạo runtime image riêng cho từng architecture.

### 12.2. Tận dụng cache nhưng không tái sử dụng module list lỗi thời

Có thể tách dependency resolution và application compile thành các layer để tận dụng cache. Nhưng khi dependency hoặc JDK thay đổi, module analysis và jlink output phải được tạo lại.

Lưu module list cùng build metadata để reviewer biết runtime image được tạo từ dependency nào.

## 13. Đo lợi ích của jlink

Đừng chỉ so sánh dung lượng thư mục runtime. Đo cả quá trình phân phối và vận hành:

| Chỉ số | Ý nghĩa |
|---|---|
| Runtime image size | Dung lượng runtime tùy biến |
| Container image size | Tổng image gồm OS, runtime, ứng dụng và dependency |
| Compressed transfer size | Dung lượng thực tế truyền qua registry/network |
| Image pull duration | Thời gian tải image lên node |
| Process-to-ready | Thời gian từ tạo process đến readiness |
| First-request latency | Phát hiện lazy initialization hoặc cold path |
| RSS/PSS | Bộ nhớ process và phần shared |
| Heap/native memory | Mức sử dụng memory trong JVM và thư viện native |
| Build duration | Chi phí tạo runtime image |

Nếu runtime image giảm 100 MB nhưng container image chỉ giảm 5 MB vì application dependency chiếm phần lớn, lợi ích phân phối có thể nhỏ hơn dự kiến.

### 13.1. So sánh trong điều kiện tương đương

1. Dùng cùng application artifact và dependency.
2. Dùng cùng JDK vendor/build và container limits.
3. Giữ nguyên JVM flags và startup configuration.
4. So sánh image size và compressed transfer size.
5. Đo cold pull và warm cache riêng.
6. Đo readiness và first request nhiều lần.
7. Đo throughput/latency sau warm-up.
8. Kiểm tra diagnostics và security behavior.

jlink chủ yếu thay đổi tập module được phân phối. Nếu runtime module set không ảnh hưởng code path nóng, steady-state performance có thể gần như không đổi.

## 14. Lỗi thường gặp khi dùng jlink

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Runtime image không tạo được | Module không tồn tại hoặc dependency không resolve | Kiểm tra JDK module list và jlink error |
| Ứng dụng báo thiếu class | Thiếu module hoặc JAR dependency | Stack trace, jdeps, class loading |
| ServiceLoader không tìm thấy provider | Provider module không được liên kết hoặc JAR/provider thiếu | Service descriptor, bind-services, runtime classpath |
| HTTPS/TLS lỗi với một số thuật toán | Thiếu security provider hoặc CA certificates | Provider list, jdk.crypto.ec, trust store |
| Locale format sai | Thiếu locale data | jdk.localedata và locale configuration |
| Native library load thất bại | Thiếu binary hoặc sai ABI/dependency | OS loader, ldd, architecture |
| Không lấy được thread/heap dump | Runtime image thiếu tool hoặc attach bị chặn | jdk.jcmd, quyền và namespace |
| Image nhỏ nhưng startup không đổi | Bottleneck ở app initialization hoặc remote I/O | Startup markers, JFR, readiness timing |
| Image chạy local nhưng fail trong container | Thiếu OS library, CA, permission hoặc filesystem | Final image integration test |

## 15. Bảo mật và vận hành runtime image

Runtime image tối giản có thể giảm số module và package được phân phối, nhưng không tự động làm ứng dụng an toàn. Cần:

- Cập nhật JDK security fixes và tạo lại runtime image.
- Chọn module tối thiểu dựa trên tính năng thực tế, không bỏ security provider tùy tiện.
- Kiểm tra CA certificates và trust store.
- Chạy process bằng user không đặc quyền nếu phù hợp.
- Bảo đảm thư mục log, temp và dump có quyền đúng.
- Không đưa compiler, source, secret hoặc build credential vào final image.
- Quét cả OS base image, native library, JAR và runtime.
- Giữ SBOM hoặc manifest module/dependency để truy vết.

Khi nâng JDK, hãy tái tạo runtime image từ JDK mới, chạy smoke/integration test và benchmark lại.

## 16. Quy trình tạo runtime image có thể lặp lại

1. Khóa JDK vendor/version/build và target OS/architecture.
2. Build application artifact và dependency.
3. Đọc module descriptor và chạy jdeps.
4. Bổ sung dependency động đã được xác minh.
5. Quyết định có dùng bind-services, locale data và diagnostics modules không.
6. Tạo runtime image bằng jlink.
7. Đóng gói runtime, application JAR, dependency và native library.
8. Chạy smoke/integration test trong final image.
9. Xác minh TLS, locale, service provider, native calls và diagnostics.
10. Đo image size, pull time, readiness, memory và steady-state.
11. Lưu module list, JDK build, command line và image digest.
12. Tái tạo image khi JDK, dependency hoặc target platform thay đổi.

~~~mermaid
flowchart TD
    A[Chot JDK va target platform] --> B[Build app va dependency]
    B --> C[jdeps va module descriptor]
    C --> D[Review dependency dong]
    D --> E[jlink tao runtime image]
    E --> F[Dong goi final image]
    F --> G[Smoke va integration tests]
    G --> H{Day du tinh nang?}
    H -->|Khong| I[Bo sung module hoac native dependency]
    I --> E
    H -->|Co| J[Do size, startup, memory va steady-state]
    J --> K[Version artifact va deploy]
~~~

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| jlink biên dịch Java thành native executable | jlink tạo runtime image chứa JVM và các module được chọn |
| jlink tự đóng gói application JAR | Ứng dụng và dependency cần được đóng gói riêng |
| jdeps luôn tìm ra mọi module cần thiết | Reflection, ServiceLoader và dynamic loading có thể bị bỏ sót |
| Chỉ cần thêm java.base là mọi ứng dụng chạy được | Ứng dụng có thể cần nhiều module và provider khác |
| bind-services luôn làm image tốt hơn | Nó có thể thêm provider module không cần thiết |
| Image nhỏ hơn đồng nghĩa RSS giảm cùng tỷ lệ | Runtime distribution size khác process memory footprint |
| Runtime image Linux dùng được trên Windows/ARM | Image phụ thuộc OS, architecture và native ABI |
| Bỏ công cụ JDK không ảnh hưởng production | Có thể mất khả năng jcmd/JFR/diagnostics tại chỗ |
| Thiếu module có thể sửa bằng cách thêm tất cả module | Nên xác định dependency cụ thể và tái tạo image có kiểm soát |
| Runtime image build thành công nghĩa ứng dụng đã tương thích | Cần kiểm thử tính năng động, TLS, locale, native library và diagnostics |

## 18. Tự kiểm tra kiến thức

1. jlink tạo ra artifact gì và khác Native Image như thế nào?
2. Module gốc và dependency closure là gì?
3. jdeps phân tích được gì và có thể bỏ sót dependency nào?
4. Vì sao reflection và ServiceLoader cần kiểm thử riêng?
5. Khi nào nên dùng aggregate module như java.se?
6. Các tùy chọn strip-debug, no-man-pages, no-header-files và compress ảnh hưởng điều gì?
7. bind-services có tác dụng gì và vì sao có thể làm runtime image lớn hơn?
8. Vì sao TLS, locale và native library cần kiểm tra trên final image?
9. Khi nào cần đưa jdk.jfr hoặc jdk.jcmd vào runtime image?
10. Thiết kế multi-stage build để tạo runtime image có thể tái lập như thế nào?
11. Những chỉ số nào chứng minh jlink có lợi cho distribution và startup?
12. Xây dựng quy trình xử lý khi ứng dụng chạy trên JDK đầy đủ nhưng fail trên runtime image tối giản.

## 19. Ghi nhớ

jlink liên kết các module JDK thành runtime image tùy biến; nó vẫn chạy bytecode trên JVM và không tự đóng gói application dependency. Hãy xác định module bằng module descriptor, jdeps và kiểm thử tính năng động; đặc biệt chú ý reflection, ServiceLoader, TLS provider, locale, JNI/FFM và diagnostics. Các tùy chọn nén/loại tài liệu giúp giảm distribution nhưng không bảo đảm RSS hoặc steady-state cải thiện. Runtime image phụ thuộc JDK build, OS, architecture và native ABI. Tạo image trong pipeline có thể lặp lại, kiểm thử trên final container image, lưu module manifest và đo image size, pull time, readiness, first request, memory cùng steady-state trước khi triển khai.
