# Khởi chạy JVM với dd-java-agent.jar

Để quan sát một ứng dụng Spring Boot bằng Datadog APM theo cách gắn agent thủ công, cần nạp `dd-java-agent.jar` vào JVM ngay khi tiến trình khởi động. Việc tải file JAR về máy hoặc thêm một biến vào `application.yml` chưa làm JVM tự instrument ứng dụng.

Bài học này hướng dẫn chuẩn bị artifact, đặt đúng JVM arguments, cấu hình danh tính service và kiểm tra dữ liệu đi từ ứng dụng đến Datadog. Các ví dụ dùng ứng dụng `orders-api`, môi trường `dev` và phiên bản ứng dụng `1.4.0`. Đường dẫn, endpoint và tên image là ví dụ cần điều chỉnh theo nơi triển khai.

## 1. Phân biệt Java agent với Datadog Agent

Hai thành phần có tên gần nhau nhưng chạy ở hai vị trí khác nhau:

| Thành phần | Chạy ở đâu | Vai trò trong mô hình thông thường |
| --- | --- | --- |
| `dd-java-agent.jar` | Bên trong JVM của ứng dụng | Instrument thư viện được hỗ trợ, tạo span và gửi dữ liệu APM |
| Datadog Agent | Tiến trình riêng trên host hoặc trong môi trường container | Nhận dữ liệu từ tracer và chuyển tới Datadog theo cấu hình Agent |
| Ứng dụng Spring Boot | Cùng JVM có Java agent | Thực hiện logic nghiệp vụ và phát sinh hoạt động cần quan sát |

Luồng tối thiểu:

```text
HTTP request
    ↓
Spring Boot + dd-java-agent.jar trong JVM
    ↓ kết nối tới trace receiver
Datadog Agent
    ↓ kết nối tới site Datadog đã cấu hình
Datadog APM
```

Nếu JVM nạp Java agent thành công nhưng không kết nối được Datadog Agent, ứng dụng vẫn có thể phục vụ request trong khi trace không xuất hiện. Nếu Datadog Agent hoạt động nhưng JVM chưa nạp Java agent, việc nhìn thấy host hoặc container trong Datadog cũng chưa chứng minh ứng dụng đã có APM tracing.

Trong mô hình gửi trace qua Agent này, API key và cấu hình site được quản lý ở Datadog Agent. Không cần đưa API key vào lệnh khởi chạy Java chỉ để gửi APM tới Agent. Một mô hình agentless của sản phẩm khác có thể có yêu cầu riêng; không áp dụng lẫn với luồng trong bài.

## 2. Java agent được nạp vào thời điểm nào?

Cú pháp JVM là:

```text
-javaagent:<đường-dẫn-đến-agent.jar>
```

JVM nạp agent trong quá trình khởi động để agent có thể tham gia instrumentation trước khi các lớp ứng dụng cần quan sát được sử dụng. Đây là JVM option, nên phải đi vào lệnh chạy JVM thật sự. [Tài liệu lệnh java của Oracle](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).

Với executable JAR của Spring Boot, dạng lệnh là:

```bash
java -javaagent:/opt/datadog/dd-java-agent.jar -jar /opt/orders/orders-api.jar
```

Điểm phân tách cần nhớ:

```text
java [JVM options] -jar application.jar [application arguments]
```

Do đó, đây là một lệnh đặt sai vị trí:

```bash
java -jar /opt/orders/orders-api.jar -javaagent:/opt/datadog/dd-java-agent.jar
```

Phần sau tên application JAR được truyền cho ứng dụng, không còn là nơi khai báo `-javaagent` cho JVM. `-Ddd.service=...` và các system property cấu hình tracer cũng phải đặt ở phần JVM options. [Hướng dẫn khởi chạy Java tracer của Datadog](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Bài học sử dụng cách nạp lúc startup. Nó không hướng dẫn attach vào JVM đang chạy và không coi sửa file cấu hình sau startup là đã áp dụng Java agent cho tiến trình hiện tại.

## 3. Kiểm tra điều kiện trước khi thay lệnh chạy

Trước khi sửa cấu hình triển khai, xác nhận:

| Điều cần biết | Lý do |
| --- | --- |
| JDK/JRE thực sự chạy ứng dụng | Runtime của terminal có thể khác runtime của service hoặc container |
| Phiên bản Spring Boot và thư viện quan trọng | Phạm vi auto instrumentation phụ thuộc compatibility |
| Phiên bản tracer được chọn | Tránh thay đổi ngầm giữa các lần triển khai |
| Cách khởi chạy hiện tại | IDE, service wrapper, container và script có nơi truyền JVM options khác nhau |
| User chạy tiến trình | User đó phải đọc được agent JAR và đi qua được các thư mục cha |
| Địa chỉ trace receiver | Phải truy cập được từ môi trường mạng của JVM |
| Cơ chế instrumentation đã có | Tránh nạp lại agent khi nền tảng đã tự inject |

Kiểm tra phiên bản Java bằng lệnh phù hợp trong chính môi trường chạy:

```bash
java -version
```

Không suy compatibility chỉ từ việc ứng dụng dùng Spring Boot. Cần đối chiếu runtime, framework và phiên bản tracer; nếu có HTTP client, JDBC, messaging hoặc reactive stack thì kiểm tra cả các thư viện đó. [Bảng Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

Với native executable được biên dịch từ GraalVM hoặc một quy trình AOT đặc thù, không sao chép nguyên lệnh `java -javaagent ... -jar ...` của bài. Đó là đường chạy cần hướng dẫn tương thích riêng. Một executable JAR vẫn chạy trên JVM là trường hợp khác với native binary.

## 4. Chuẩn bị dd-java-agent.jar như một artifact triển khai

Đặt file agent ở đường dẫn ổn định, tách với application JAR, ví dụ:

```text
/opt/datadog/dd-java-agent.jar
/opt/orders/orders-api.jar
```

Trên Windows có thể là:

```text
C:\Observability\dd-java-agent.jar
C:\Apps\orders-api\orders-api.jar
```

Trong môi trường học tập, sau khi chuẩn bị thư mục đích và quyền ghi phù hợp, có thể tải tracer qua đường dẫn được Datadog công bố:

```bash
curl --fail --location \
  --output /opt/datadog/dd-java-agent.jar \
  https://dtdg.co/latest-java-tracer
```

PowerShell tương đương:

```powershell
Invoke-WebRequest `
  -Uri 'https://dtdg.co/latest-java-tracer' `
  -OutFile 'C:\Observability\dd-java-agent.jar'
```

Endpoint trên chọn bản latest tại thời điểm tải. Trong một quy trình triển khai cần tái lập, chọn phiên bản tracer cụ thể từ kênh phân phối chính thức, kiểm thử rồi đưa artifact đã chốt vào kho nội bộ hoặc build image. Datadog cũng dẫn tới Maven repository để lấy phiên bản cụ thể. [Hướng dẫn tải Java tracer](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Ghi phiên bản, nguồn artifact và giá trị kiểm tra toàn vẹn theo quy trình của nhóm. Có thể tính SHA-256 cục bộ:

```bash
sha256sum /opt/datadog/dd-java-agent.jar
```

Hoặc:

```powershell
Get-FileHash -LiteralPath 'C:\Observability\dd-java-agent.jar' -Algorithm SHA256
```

Một hash tự tính chỉ cho biết định danh bytes đang có. Muốn xác minh nguồn hoặc đối chiếu bản đã duyệt, cần so với giá trị lấy từ nguồn tin cậy trong quy trình phát hành; không tự tạo ra một hash kỳ vọng rồi xem đó là xác minh nhà cung cấp.

Không tải lại artifact mỗi lần JVM khởi động. Việc gắn tải mạng vào startup làm thời gian khởi động và khả năng khởi chạy phụ thuộc thêm vào mạng cùng nội dung artifact có thể đổi.

## 5. Cấu hình nhận diện service trước khi chạy

Ba giá trị cần thống nhất là:

| Biến môi trường | System property tương ứng | Ví dụ |
| --- | --- | --- |
| `DD_SERVICE` | `dd.service` | `orders-api` |
| `DD_ENV` | `dd.env` | `dev` |
| `DD_VERSION` | `dd.version` | `1.4.0` |

Đây là nền tảng của Unified Service Tagging, giúp lọc và nối telemetry theo service, môi trường và phiên bản ứng dụng. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Chọn `service` theo danh tính logic của ứng dụng. Không gắn pod ID hoặc timestamp vào tên service mỗi lần khởi động. `version` là phiên bản ứng dụng, không phải phiên bản `dd-java-agent.jar`. Ghi riêng tracer version trong thông tin triển khai để có thể kiểm tra thay đổi instrumentation.

Cấu hình ví dụ:

```text
Ứng dụng: orders-api
Môi trường: dev
Application version: 1.4.0
Tracer version: phiên bản đã được nhóm chọn và kiểm thử
Trace receiver: http://127.0.0.1:8126 trong ví dụ chạy cùng host
```

Đặt các giá trị trong môi trường của đúng tiến trình. Một máy chạy nhiều ứng dụng có thể cần nhiều `DD_SERVICE` khác nhau; biến toàn máy dùng chung dễ làm các JVM bị nhận diện nhầm.

## 6. Chạy trực tiếp trên Linux bằng system properties

Giả sử Agent APM đang nhận TCP trên loopback của cùng host, ứng dụng có thể chạy bằng:

```bash
java \
  -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.service=orders-api \
  -Ddd.env=dev \
  -Ddd.version=1.4.0 \
  -Ddd.trace.agent.url=http://127.0.0.1:8126 \
  -jar /opt/orders/orders-api.jar \
  --server.port=8080
```

Trong lệnh:

- `-javaagent` yêu cầu JVM nạp artifact agent.
- Các `-Ddd.*` là cấu hình tracer nhận từ JVM system properties.
- `-jar` chọn executable JAR của ứng dụng.
- `--server.port=8080` là argument của Spring Boot, nên nằm sau application JAR.

Nếu đường dẫn có dấu cách, quote toàn bộ argument để shell truyền nó thành một phần tử:

```bash
java \
  '-javaagent:/opt/observability tools/dd-java-agent.jar' \
  -Ddd.service=orders-api \
  -Ddd.env=dev \
  -jar '/opt/business apps/orders-api.jar'
```

Không quote cả chuỗi gồm nhiều JVM options thành một argument duy nhất. Mỗi option phải được launcher nhận riêng, trừ khi đang đi qua một cơ chế cấu hình có quy tắc tách chuỗi được xác định rõ.

## 7. Chạy trực tiếp bằng PowerShell

Giả sử cùng mô hình Agent trên host Windows:

```powershell
& java `
  '-javaagent:C:\Observability\dd-java-agent.jar' `
  '-Ddd.service=orders-api' `
  '-Ddd.env=dev' `
  '-Ddd.version=1.4.0' `
  '-Ddd.trace.agent.url=http://127.0.0.1:8126' `
  -jar 'C:\Apps\orders-api\orders-api.jar' `
  '--server.port=8080'
```

Dấu backtick nối dòng của PowerShell phải là ký tự cuối cùng trên dòng. Nếu việc sao chép gây khó kiểm soát khoảng trắng, dùng một dòng lệnh hoặc mảng arguments:

```powershell
$jvmArguments = @(
  '-javaagent:C:\Observability\dd-java-agent.jar'
  '-Ddd.service=orders-api'
  '-Ddd.env=dev'
  '-Ddd.version=1.4.0'
  '-Ddd.trace.agent.url=http://127.0.0.1:8126'
  '-jar'
  'C:\Apps\orders-api\orders-api.jar'
  '--server.port=8080'
)

& java @jvmArguments
```

Mảng giúp nhìn rõ ranh giới từng argument, nhất là khi application JAR nằm trong thư mục có dấu cách. Nếu service dùng đường dẫn Java tuyệt đối khác terminal, thay `java` bằng đúng executable đó để lần thử phản ánh runtime thật.

## 8. Dùng biến môi trường mà vẫn truyền -javaagent đúng cách

Có thể chuyển danh tính và endpoint sang biến môi trường để lệnh JVM gọn hơn. Ví dụ Bash, chỉ áp dụng các biến này cho tiến trình được chạy:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

Trong PowerShell:

```powershell
$env:DD_SERVICE = 'orders-api'
$env:DD_ENV = 'dev'
$env:DD_VERSION = '1.4.0'
$env:DD_TRACE_AGENT_URL = 'http://127.0.0.1:8126'

& java '-javaagent:C:\Observability\dd-java-agent.jar' `
  -jar 'C:\Apps\orders-api\orders-api.jar'
```

Các gán `$env:` ở ví dụ PowerShell áp dụng cho session hiện tại và tiến trình con được mở sau đó. Khi thử nhiều ứng dụng trong cùng terminal, quản lý lại các giá trị để không mang danh tính của ứng dụng trước sang ứng dụng sau. Đối với service, khai báo chúng trong cấu hình riêng của service thay vì dựa vào terminal tương tác.

Nếu cùng một key được đặt bằng system property và biến môi trường, Java tracer ưu tiên system property. `DD_TRACE_AGENT_URL` cũng ghi đè cách chỉ định host/port riêng tương ứng. Khi giá trị thực tế không như mong muốn, kiểm tra mọi nguồn cấu hình đang có. [Tài liệu Configuring the Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Chọn một cách cấu hình chính cho cùng key giúp giảm mâu thuẫn. Ví dụ, không giữ `-Ddd.env=prod` trong script rồi kỳ vọng chỉ cần đổi `DD_ENV=dev` từ bên ngoài là đủ.

## 9. JAVA_TOOL_OPTIONS, JAVA_OPTS và IDE

### JAVA_TOOL_OPTIONS

`JAVA_TOOL_OPTIONS` là cơ chế JVM có thể đọc để bổ sung một số options khởi tạo, bao gồm `-javaagent`. Nó hữu ích khi không tiện sửa trực tiếp lệnh `java`. [Tài liệu công cụ chẩn đoán Java của Oracle](https://docs.oracle.com/en/java/javase/13/troubleshoot/diagnostic-tools.html).

Ví dụ cho một lần chạy Bash:

```bash
JAVA_TOOL_OPTIONS='-javaagent:/opt/datadog/dd-java-agent.jar' \
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -jar /opt/orders/orders-api.jar
```

Chỉ chọn một nơi nạp Java agent. Nếu đã dùng `JAVA_TOOL_OPTIONS` cho mục đích này, không đồng thời thêm cùng `-javaagent` vào lệnh trực tiếp. Kiểm tra biến có sẵn trước khi sửa để không ghi đè options mà nền tảng đang quản lý.

Biến này có thể ảnh hưởng các JVM con cùng nhận môi trường. Nếu đặt ở phạm vi quá rộng, cả công cụ build hoặc ứng dụng Java khác cũng có thể nạp agent ngoài ý định. Phạm vi process hoặc service thường dễ kiểm soát hơn biến dùng chung toàn máy.

### JAVA_OPTS

`JAVA_OPTS` thường là quy ước của script hoặc framework launcher. Chỉ đặt biến này không bảo đảm lệnh `java -jar` thuần sẽ sử dụng nó. Phải xem launcher có đọc và chuyển nó vào JVM options hay không.

Vì vậy, “đã thấy `JAVA_OPTS` trong môi trường” chưa đủ chứng minh agent được nạp. Bằng chứng là options của JVM ứng dụng và log khởi tạo tracer thực tế.

### IDE và công cụ build

Trong IDE, đặt `-javaagent` vào mục VM options của cấu hình chạy ứng dụng. Các biến `DD_SERVICE`, `DD_ENV`, `DD_VERSION` và endpoint đặt vào môi trường của cùng cấu hình. Không đặt `-javaagent` vào Program arguments.

Nếu chạy qua Maven hoặc Gradle, xác định JVM nào chạy ứng dụng. Truyền option cho JVM của công cụ build không tự chứng minh một JVM ứng dụng được fork đã nhận option. Dùng cơ chế truyền JVM arguments được plugin và phiên bản đang dùng hỗ trợ, rồi kiểm tra process ứng dụng. Bài học không yêu cầu instrument tiến trình build để có APM của service.

## 10. Đóng gói trong container

Trong container, file agent phải tồn tại ở đường dẫn bên trong filesystem của container ứng dụng. File chỉ có trên host hoặc trong container Datadog Agent không tự trở thành file mà JVM đọc được.

Một Dockerfile minh họa, với base image Java được nhóm duyệt và truyền qua build argument:

```dockerfile
ARG JAVA_RUNTIME_IMAGE
FROM ${JAVA_RUNTIME_IMAGE}

WORKDIR /app
COPY target/orders-api.jar /app/orders-api.jar
COPY observability/dd-java-agent.jar /opt/datadog/dd-java-agent.jar

ENTRYPOINT ["java", "-javaagent:/opt/datadog/dd-java-agent.jar", "-jar", "/app/orders-api.jar"]
```

Artifact tracer trong build context phải là bản đã chọn; không coi tên `dd-java-agent.jar` là bằng chứng phiên bản. Cấu hình build, user và quyền đọc cần phù hợp với runtime image thực tế. Truyền `DD_SERVICE`, `DD_ENV`, `DD_VERSION` và endpoint khi triển khai để cùng image có thể dùng ở các môi trường phù hợp.

Với exec-form `ENTRYPOINT`, chuỗi trong mảng không được shell tự nội suy như script. Cách trên dùng đường dẫn cố định và để tracer đọc các biến `DD_*` từ môi trường, tránh kỳ vọng `$JAVA_OPTS` tự mở rộng trong một phần tử JSON.

Không đưa agent JAR vào application classpath hoặc nhét nó vào `BOOT-INF/lib` như một dependency runtime thông thường để thay cho `-javaagent`. Cơ chế launcher cần đọc artifact agent tại vị trí đã khai báo.

## 11. Chọn endpoint từ góc nhìn của JVM

`127.0.0.1` luôn chỉ loopback trong môi trường mạng của tiến trình đang chạy. Nó không mặc định trỏ tới host hoặc container khác.

| Nơi JVM chạy | Nơi Agent nhận trace | Hướng cấu hình cần kiểm tra |
| --- | --- | --- |
| Cùng host, cùng network namespace phù hợp | Agent trên host | Loopback có thể phù hợp nếu receiver lắng nghe ở đó |
| Container ứng dụng riêng | Container Agent cùng mạng riêng | Dùng tên DNS/service có thể resolve từ container ứng dụng |
| Container ứng dụng | Agent trên host | Dùng cơ chế kết nối host được nền tảng triển khai hỗ trợ |
| Pod ứng dụng | Agent theo cấu trúc Kubernetes | Dùng endpoint hoặc socket do cấu hình APM của cụm cung cấp |

Ví dụ trong mạng container mà tên `datadog-agent` đã được cấu hình và có thể truy cập:

```text
DD_TRACE_AGENT_URL=http://datadog-agent:8126
```

Nếu Agent phải nhận từ container khác, cấu hình receiver của Agent cũng phải cho phép kết nối phù hợp. Với Docker Agent, Datadog cung cấp `DD_APM_NON_LOCAL_TRAFFIC` cho trường hợp này. Giữ receiver trong mạng triển khai được kiểm soát; không cần publish cổng APM ra Internet để ứng dụng gửi trace. [Tài liệu Tracing Docker Applications](https://docs.datadoghq.com/containers/docker/apm/).

Mở kết nối TCP thành công chỉ xác nhận được một phần đường đi. Tiếp tục kiểm tra log tracer, trạng thái nhận trace của Agent và dữ liệu trên Datadog; không dùng phép thử TCP thay cho kiểm chứng end to end.

## 12. Xác minh sau khởi chạy theo bốn tầng

### Tầng 1: JVM nạp được file agent

Kiểm tra tiến trình khởi động không báo lỗi đọc agent JAR và có thông tin khởi tạo tracer phù hợp. Ghi phiên bản tracer thực tế, service, môi trường và endpoint nhận trace được báo cáo, nếu phiên bản tracer có các thông tin đó.

Nếu lỗi xảy ra trước khi Spring Boot startup, ưu tiên kiểm tra file JAR, quyền đọc, đường dẫn, JVM option và runtime compatibility. Sửa `application.yml` của Spring thường không giải quyết được lỗi JVM không mở nổi agent JAR.

### Tầng 2: Ứng dụng vẫn hoạt động

Chờ ứng dụng sẵn sàng rồi gọi một endpoint nghiệp vụ thử đã có. Giả sử ứng dụng có endpoint đọc dữ liệu demo không gây thay đổi trạng thái:

```bash
curl --fail http://127.0.0.1:8080/api/catalog/demo
```

Đây là endpoint minh họa; thay bằng route thật trong môi trường học tập. Không dùng một URL chưa tồn tại rồi chỉ quan sát 404 để kết luận instrumentation của luồng nghiệp vụ đã hoạt động.

### Tầng 3: Tracer gửi được tới Agent

Quan sát log cảnh báo kết nối, thông tin endpoint và trạng thái APM receiver của Agent. Với lỗi kết nối, kiểm tra từ chính host/container của JVM. Một lệnh chạy trên laptop có thể truy cập được Agent trong khi container ứng dụng không có cùng đường mạng.

Datadog có hướng dẫn riêng để kiểm tra lỗi tracer kết nối Agent. [Tài liệu APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/).

### Tầng 4: Tìm được request trong Datadog APM

Chọn đúng site, khoảng thời gian gần lúc thử, môi trường và service. Query minh họa:

```text
service:orders-api env:dev
```

Mở một request vừa tạo và đối chiếu endpoint, phiên bản ứng dụng, span con dự kiến và lỗi nếu có ca lỗi thử. Nếu request không xuất hiện, xem ingestion và retention cùng chế độ tìm kiếm trước khi kết luận JVM không nạp agent.

Một ca thành công cần đủ chuỗi bằng chứng: agent được nạp, endpoint hoạt động, tracer gửi được và request được nhận diện đúng trong APM.

## 13. Không nhầm khởi động tracing với mọi tín hiệu observability

Nạp Java agent là nền tảng để có instrumentation tự động cho các thư viện được hỗ trợ. Nó không có nghĩa mọi phương thức nghiệp vụ sẽ tự có một span riêng hoặc mọi tác vụ bất đồng bộ đều đã nối context đúng trong mọi thư viện.

Sau lần khởi chạy đầu, kiểm tra từng nhu cầu:

| Nhu cầu | Bước tiếp theo cần xác nhận |
| --- | --- |
| Tracing HTTP và dependency | Integration tương thích và span thực tế |
| Custom span nghiệp vụ | Instrumentation bổ sung có phạm vi rõ |
| Liên kết logs và traces | Logging integration, cấu hình trường correlation và pipeline thu log |
| Metrics JVM | Đường thu runtime/JMX metrics phù hợp |
| Profiling | Compatibility, cấu hình và mức sử dụng sản phẩm tương ứng |
| Điều tra trace lịch sử | Ingestion, retention và khả năng tìm span cần thiết |

Không bật thêm mọi tính năng trong lần thử đầu chỉ để “chắc chắn có dữ liệu”. Bắt đầu từ một request có thể giải thích, sau đó mở rộng từng tín hiệu theo câu hỏi vận hành. Cách này giúp xác định nguồn volume, chi phí và vấn đề khi có thay đổi.

## 14. Các lỗi khởi chạy thường gặp

| Dấu hiệu | Nguyên nhân nên kiểm tra | Cách xử lý |
| --- | --- | --- |
| JVM báo không mở được JAR hoặc lỗi khởi tạo agent | Sai đường dẫn, thiếu quyền, file không nguyên vẹn | Kiểm tra artifact từ góc nhìn user chạy JVM |
| Spring Boot chạy nhưng không có dấu hiệu nạp tracer | `-javaagent` nằm sau `-jar` hoặc không tới JVM ứng dụng | Xem lệnh/VM options thực tế |
| Đã đặt `JAVA_OPTS` nhưng tracer không chạy | Launcher không sử dụng biến này | Dùng cơ chế launcher hỗ trợ hoặc truyền trực tiếp |
| Agent nạp nhưng báo lỗi kết nối | Sai endpoint, DNS, receiver hoặc chính sách mạng | Kiểm tra từ môi trường của JVM |
| Container trỏ `localhost:8126` nhưng Agent ở container khác | Sai giả định network namespace | Dùng endpoint có thể truy cập trong topology thực tế |
| Service xuất hiện sai môi trường | System property cũ ghi đè env hoặc session giữ giá trị cũ | Đối chiếu tất cả nguồn cấu hình |
| Có hai bộ instrumentation chồng nhau | Agent tự inject cùng agent thủ công hoặc nhiều tracer | Xác định một cơ chế sở hữu startup và bỏ phần trùng |
| Chỉ thấy trace ở một số instance | Cấu hình/phiên bản/endpoint không đồng nhất | Kiểm tra từng nhóm instance và thời điểm rollout |
| Tracer nạp nhưng một thư viện không có span mong đợi | Integration/version hoặc đường chạy chưa được hỗ trợ | Đối chiếu compatibility và dữ liệu request mẫu |
| Chạy trong IDE được, chạy service không được | Khác Java executable, user, working directory hoặc env | So sánh môi trường chạy thực tế |

Có thể bật debug tracer có giới hạn khi cần chẩn đoán bằng tùy chọn được phiên bản Java tracer hỗ trợ, chẳng hạn `DD_TRACE_DEBUG=true`. Thu thập đúng cửa sổ lỗi rồi trả về mức log bình thường. Không bật debug dài hạn trên mọi instance chỉ để bù cho việc chưa xác định giả thuyết.

## 15. Quản lý nâng cấp và khôi phục

Agent JAR là một thành phần runtime cần được quản lý phiên bản cùng quy trình triển khai. Một bản ứng dụng có thể giữ nguyên mã nguồn nhưng thay tracer, và instrumentation hoặc mức sử dụng vẫn có thể thay đổi.

Khi nâng cấp:

1. Ghi runtime, framework, tracer và Agent đang dùng.
2. Chọn một nhóm instance thử có traffic đại diện.
3. So sánh startup time, lỗi khởi động, CPU, bộ nhớ và độ trễ ứng dụng sau giai đoạn warmup phù hợp.
4. Kiểm tra các luồng HTTP, dependency, lỗi và bất đồng bộ quan trọng.
5. Xác nhận service/env/version và lượng ingest không tăng ngoài dự kiến.
6. Giữ artifact và cấu hình trước để có thể khôi phục.

Nếu agent làm JVM không khởi động được, phương án khôi phục có thể là trả lại tracer đã biết hoạt động hoặc bỏ option gắn agent theo quy trình vận hành rồi khởi động lại. Việc chỉ thay file agent khi JVM vẫn đang chạy không tương đương nạp lại instrumentation.

Không kết luận hiệu năng chỉ từ vài request ngay sau startup. JIT, cache và khởi tạo thư viện đều có thể làm kết quả đầu tiên khác với trạng thái ổn định.

## 16. Bài thực hành

Chuẩn bị một Spring Boot executable JAR đã chạy được, một Datadog Agent nhận APM và một bản `dd-java-agent.jar` đã chọn. Dùng môi trường thử nghiệm không chứa dữ liệu nhạy cảm.

Thực hiện:

1. Ghi Java runtime, phiên bản ứng dụng và phiên bản tracer.
2. Đặt agent JAR ở đường dẫn ổn định mà user ứng dụng đọc được.
3. Chọn một cách truyền options: trực tiếp, cấu hình IDE/service hoặc `JAVA_TOOL_OPTIONS` có phạm vi rõ.
4. Khởi chạy với `service`, `env`, `version` và endpoint Agent đã xác định.
5. Kiểm tra thông tin khởi tạo tracer và trạng thái ứng dụng.
6. Gọi endpoint nghiệp vụ thử, tìm request trong APM và mở trace.
7. Chạy một ca lỗi thử được ứng dụng hỗ trợ, rồi đối chiếu trạng thái và span nguyên nhân.
8. Giải thích cách endpoint Agent thay đổi khi đưa ứng dụng vào container riêng.
9. Ghi cách loại bỏ cơ chế gắn trùng và cách khôi phục khi lần nâng cấp tracer gặp lỗi.

Hoàn thành bài khi có thể chỉ ra được JVM nào nạp agent, artifact nào đã được nạp, cấu hình service đến từ đâu và request thử đã đi qua đường nào để tới Datadog APM.