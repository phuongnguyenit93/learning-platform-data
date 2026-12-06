# Bật hoặc tắt từng nhóm instrumentation

OpenTelemetry Java Agent tự động quan sát nhiều thư viện và framework trong một ứng dụng Java/Spring Boot. Agent có thể tạo span cho HTTP server, HTTP client, JDBC, messaging và các thành phần khác mà không yêu cầu sửa code nghiệp vụ. Trong một ứng dụng thực tế, không phải lúc nào cũng cần bật mọi nhóm instrumentation: một số nhóm không được sử dụng, một số tạo dữ liệu quá nhiều, hoặc một số lớp đã được instrument bởi thư viện khác.

Java Agent cho phép bật hoặc tắt instrumentation theo từng nhóm. Cấu hình đúng giúp giữ lại các tín hiệu cần thiết, giảm overhead, kiểm soát cardinality và tránh các span trùng ý nghĩa. Bài học này giải thích cơ chế bật/tắt, cách cấu hình qua system property, environment variable và file properties, cùng quy trình kiểm chứng trên ứng dụng Spring Boot.

## 1. Nhóm instrumentation là gì?

Instrumentation là phần tích hợp của Java Agent với một thư viện hoặc framework. Khi agent phát hiện thư viện được hỗ trợ, instrumentation có thể can thiệp vào bytecode hoặc hook phù hợp để thu thập telemetry.

Ví dụ một ứng dụng Spring Boot có thể sử dụng các nhóm:

| Nhóm | Hoạt động thường được quan sát |
|---|---|
| Servlet hoặc Tomcat | HTTP server request |
| Spring Web MVC | Luồng xử lý request trong Spring MVC |
| Spring WebFlux | Luồng xử lý reactive |
| JDBC | Lời gọi JDBC và truy vấn database |
| HTTP client | Lời gọi HTTP outbound |
| Kafka | Gửi và nhận message |
| gRPC | RPC client/server |
| Logging framework | Tích hợp log correlation hoặc xuất log, tùy instrumentation |

Tên nhóm cấu hình được xác định theo instrumentation name mà Java Agent cung cấp. Tên này có thể khác tên dependency Maven/Gradle hoặc tên class trong ứng dụng. Cần dùng đúng identifier được tài liệu của phiên bản agent đang triển khai công bố.

### 1.1. Instrumentation hoạt động độc lập với code nghiệp vụ

Khi agent bật một nhóm, nó tự động quan sát các lời gọi thư viện tương ứng. Ví dụ, JDBC instrumentation có thể tạo client span khi ứng dụng gọi database. Code nghiệp vụ không cần tự tạo span cho mọi câu lệnh JDBC.

Nếu tắt JDBC instrumentation, các span JDBC tự động sẽ không được tạo. Tuy nhiên, các span thủ công do ứng dụng tạo bằng OpenTelemetry API vẫn hoạt động, và instrumentation của nhóm khác vẫn có thể chạy.

Tắt một nhóm không đồng nghĩa tắt toàn bộ OpenTelemetry SDK, exporter hoặc các tín hiệu khác. Phạm vi ảnh hưởng phụ thuộc nhóm instrumentation được tắt.

### 1.2. Quy ước tên cấu hình

Java Agent dùng quy ước property:

~~~properties
otel.instrumentation.<instrumentation-name>.enabled=true
~~~

Ví dụ:

~~~properties
otel.instrumentation.jdbc.enabled=false
otel.instrumentation.tomcat.enabled=true
~~~

Trong đó, jdbc và tomcat là identifier của instrumentation. Property enabled điều khiển việc nhóm tương ứng có được kích hoạt hay không.

Không suy ra tên property từ tên package Java một cách tùy ý. Nếu identifier sai, agent có thể không áp dụng cấu hình như mong đợi. Hãy đối chiếu danh sách instrumentation và cấu hình của đúng phiên bản Java Agent đang chạy.

## 2. Bật hoặc tắt một nhóm cụ thể

Mặc định, phần lớn instrumentation được hỗ trợ được bật. Có thể ghi đè mặc định cho một nhóm bằng property otel.instrumentation.<name>.enabled.

### 2.1. Tắt JDBC instrumentation

Nếu ứng dụng không cần span JDBC tự động hoặc đã có lớp quan sát database riêng, có thể tắt nhóm JDBC:

~~~properties
otel.instrumentation.jdbc.enabled=false
~~~

Tác động thường thấy là các span do JDBC instrumentation tạo ra không còn xuất hiện. Những span HTTP server, HTTP client hoặc span nghiệp vụ không thuộc nhóm JDBC vẫn có thể hoạt động.

Trước khi tắt, hãy kiểm tra liệu ứng dụng có đang dựa vào JDBC spans để chẩn đoán truy vấn chậm hay không. Nếu database là dependency quan trọng, việc tắt nhóm này có thể làm mất một phần lớn thông tin về latency và lỗi truy vấn.

### 2.2. Bật lại một nhóm đã bị tắt

Một nhóm có thể được bật tường minh:

~~~properties
otel.instrumentation.jdbc.enabled=true
~~~

Cấu hình tường minh hữu ích khi môi trường dùng chính sách tắt mặc định, sau đó chỉ bật những nhóm cần thiết. Hãy tránh khai báo cùng một property với các giá trị khác nhau ở nhiều nguồn cấu hình vì khó xác định cấu hình thực tế đang có hiệu lực.

### 2.3. Chọn nhóm phù hợp với ứng dụng

Không nên bật/tắt theo cảm tính. Hãy lập bản đồ các thành phần thực sự có trong ứng dụng:

| Thành phần ứng dụng | Câu hỏi cần trả lời |
|---|---|
| Spring MVC hoặc WebFlux | Ứng dụng đang dùng stack HTTP nào? |
| Tomcat hoặc servlet container khác | Nhóm server instrumentation nào tạo span đầu vào? |
| JDBC hoặc R2DBC | Ứng dụng truy cập database bằng API nào? |
| HTTP client | Dùng RestClient, RestTemplate, WebClient hay client khác? |
| Kafka hoặc RabbitMQ | Có cần trace qua message producer/consumer không? |
| Logback hoặc Log4j2 | Cần MDC correlation hay log appender instrumentation? |

Chọn instrumentation phù hợp với stack thực tế và yêu cầu chẩn đoán. Nếu không dùng một thư viện, việc tắt nhóm tương ứng có thể giảm số thành phần phải kiểm tra khi nâng cấp agent.

## 3. Tắt mặc định tất cả rồi bật theo danh sách cho phép

Khi cần kiểm soát chặt chẽ, có thể tắt instrumentation mặc định trên toàn agent bằng:

~~~properties
otel.instrumentation.common.default-enabled=false
~~~

Sau đó bật từng nhóm cần thiết:

~~~properties
otel.instrumentation.common.default-enabled=false

otel.instrumentation.tomcat.enabled=true
otel.instrumentation.spring-webmvc.enabled=true
otel.instrumentation.jdbc.enabled=true
otel.instrumentation.kafka.enabled=true
~~~

Cách cấu hình này thường được gọi là allowlist: chỉ những nhóm được bật tường minh mới hoạt động theo chính sách đã chọn.

### 3.1. Khi nào dùng default-enabled=false?

Cách tiếp cận này phù hợp khi:

- Ứng dụng chỉ muốn thu thập một tập tín hiệu nhỏ đã được phê duyệt.
- Nhiều instrumentation không liên quan đến workload thực tế.
- Muốn kiểm soát chặt overhead hoặc số lượng span.
- Cần triển khai cấu hình nhất quán giữa các môi trường.
- Muốn kiểm tra từng nhóm trước khi mở rộng phạm vi quan sát.

Tuy nhiên, tắt mặc định có thể làm mất instrumentation mà ứng dụng phụ thuộc gián tiếp, ví dụ thư viện HTTP client được một SDK khác sử dụng. Hãy kiểm tra cả dependency trực tiếp và dependency bắc cầu trước khi đưa allowlist vào production.

### 3.2. Thứ tự lựa chọn chính sách

Quy trình thiết kế allowlist:

1. Liệt kê framework và thư viện thực sự chạy trong JVM.
2. Xác định những span hoặc metric cần cho vận hành.
3. Bật nhóm đầu vào HTTP phù hợp để nhận diện request.
4. Bật nhóm outbound cần theo dõi như HTTP client, database hoặc messaging.
5. Kiểm tra propagation giữa các nhóm và các dịch vụ.
6. Tắt nhóm không cần thiết sau khi xác nhận không làm mất tín hiệu quan trọng.
7. Kiểm thử lại trên môi trường gần production.

Một allowlist tốt cần được kiểm tra bằng trace thực tế. Chỉ nhìn file properties chưa đủ để biết agent có instrument đúng lớp thư viện đang chạy hay không.

## 4. Cấu hình bằng System Properties

Java Agent đọc system properties khi JVM khởi động. Có thể truyền property bằng tham số -D trên dòng lệnh Java.

Ví dụ tắt JDBC và giữ Tomcat:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.instrumentation.jdbc.enabled=false \
  -Dotel.instrumentation.tomcat.enabled=true \
  -jar app.jar
~~~

Vị trí -javaagent và các tham số -D nằm trước -jar. JVM cần đọc các tham số này trong giai đoạn khởi động để agent áp dụng instrumentation tương ứng.

### 4.1. Dùng common default và override riêng

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.instrumentation.common.default-enabled=false \
  -Dotel.instrumentation.tomcat.enabled=true \
  -Dotel.instrumentation.jdbc.enabled=true \
  -jar app.jar
~~~

Ví dụ trên tắt mặc định và bật lại hai nhóm được chọn. Có thể bổ sung các property khác như endpoint OTLP, Resource hoặc sampler trong cùng cấu hình khởi động, nhưng nên quản lý chúng theo một nguồn cấu hình nhất quán.

### 4.2. Lưu ý với JAVA_TOOL_OPTIONS

Trong container hoặc môi trường không dễ sửa lệnh khởi chạy, có thể dùng JAVA_TOOL_OPTIONS để truyền tham số JVM:

~~~bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.instrumentation.jdbc.enabled=false"
java -jar app.jar
~~~

JVM tự đọc biến này khi khởi động. Nếu nền tảng triển khai đã thêm Java Agent qua JAVA_TOOL_OPTIONS, không thêm -javaagent lần thứ hai trong lệnh chạy ứng dụng. Hai lần attach có thể khiến JVM khởi động lỗi hoặc tạo pipeline telemetry trùng lặp.

## 5. Cấu hình bằng Environment Variables

OpenTelemetry Java Agent hỗ trợ chuyển property thành environment variable theo quy ước:

- Chuyển tên thành chữ hoa.
- Thay dấu chấm bằng dấu gạch dưới.
- Giữ các phần tên property và phân tách bằng dấu gạch dưới.

Ví dụ:

| System property | Environment variable |
|---|---|
| otel.instrumentation.common.default-enabled | OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED |
| otel.instrumentation.jdbc.enabled | OTEL_INSTRUMENTATION_JDBC_ENABLED |
| otel.instrumentation.tomcat.enabled | OTEL_INSTRUMENTATION_TOMCAT_ENABLED |
| otel.instrumentation.kafka.enabled | OTEL_INSTRUMENTATION_KAFKA_ENABLED |

### 5.1. Ví dụ cho Linux hoặc container

~~~bash
export OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED=false
export OTEL_INSTRUMENTATION_TOMCAT_ENABLED=true
export OTEL_INSTRUMENTATION_JDBC_ENABLED=true

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Các environment variables phải có mặt trong môi trường của process JVM trước khi ứng dụng khởi động. Thay đổi biến trong terminal hiện tại không tự cập nhật môi trường của một process đã chạy.

### 5.2. Ví dụ trong Kubernetes Deployment

Có thể khai báo các biến môi trường trong container:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-service
spec:
  template:
    spec:
      containers:
        - name: application
          image: example/checkout:1.4.0
          env:
            - name: OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED
              value: "false"
            - name: OTEL_INSTRUMENTATION_TOMCAT_ENABLED
              value: "true"
            - name: OTEL_INSTRUMENTATION_JDBC_ENABLED
              value: "true"
          envFrom: []
~~~

Ví dụ chỉ minh họa phần cấu hình môi trường cho container. Cách gắn Java Agent vào JVM vẫn cần được thiết lập trong command, image hoặc JAVA_TOOL_OPTIONS. Sau khi cập nhật Deployment, các pod cần được tạo lại để JVM khởi động với cấu hình mới.

## 6. Dùng file properties để quản lý nhiều nhóm

Khi có nhiều instrumentation cần cấu hình, file properties giúp gom các lựa chọn vào một nơi và dễ review hơn.

Ví dụ file /etc/otel/javaagent.properties:

~~~properties
otel.instrumentation.common.default-enabled=false

# HTTP server
otel.instrumentation.tomcat.enabled=true
otel.instrumentation.spring-webmvc.enabled=true

# Database
otel.instrumentation.jdbc.enabled=true

# Messaging
otel.instrumentation.kafka.enabled=false

# HTTP client
otel.instrumentation.apache-httpclient.enabled=true
~~~

Trỏ Java Agent đến file bằng property:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.configuration-file=/etc/otel/javaagent.properties \
  -jar app.jar
~~~

Hoặc truyền biến môi trường tương ứng:

~~~bash
OTEL_JAVAAGENT_CONFIGURATION_FILE=/etc/otel/javaagent.properties
~~~

File cấu hình Java Agent là file properties dạng key-value. Không giả định agent sẽ đọc YAML chỉ vì ứng dụng Spring Boot đang dùng application.yml. Hai hệ thống cấu hình có mục đích và cơ chế nạp riêng.

### 6.1. Tổ chức file theo môi trường

Có thể duy trì file cấu hình riêng cho local, staging và production:

| Môi trường | Cách lựa chọn |
|---|---|
| Local | Bật các nhóm cần debug và thử nghiệm |
| Staging | Gần production, có thể bật thêm nhóm để xác minh |
| Production | Chỉ giữ nhóm đã được kiểm chứng và cần cho vận hành |

Giữ cùng một cấu trúc property giữa các môi trường giúp so sánh dễ hơn. Những khác biệt nên có lý do rõ ràng, chẳng hạn staging bật thêm một instrumentation để kiểm thử tích hợp.

Không lưu secret trong file properties này. Endpoint, credential hoặc token cần được quản lý qua cơ chế secret phù hợp của nền tảng.

## 7. Chọn instrumentation cho Spring Boot

Một ứng dụng Spring Boot có thể chạy trên servlet stack hoặc reactive stack. Chọn nhóm instrumentation dựa trên stack thực tế, không bật tất cả chỉ vì tên framework xuất hiện trong dependency tree.

### 7.1. Spring MVC và servlet container

Với Spring MVC chạy trên Tomcat, các instrumentation ở tầng servlet/container và Spring MVC có thể quan sát những phần khác nhau của request lifecycle. Chúng có thể tạo các span lồng nhau hoặc bổ sung attributes tùy phiên bản và cấu hình agent.

Khi bật/tắt một nhóm, hãy gửi request thử và kiểm tra trace:

- Có server span cho request đến hay không?
- Span có method, route và status phù hợp không?
- Trace context có được giữ khi gọi service downstream không?
- Có span lặp cùng tên và cùng ranh giới công việc không?

Không tắt instrumentation server chỉ vì đã bật instrumentation Spring MVC mà chưa xác nhận chức năng nào sẽ mất. Hãy dựa trên trace thực tế và tài liệu instrumentation của agent.

### 7.2. Spring WebFlux

WebFlux sử dụng reactive execution và có thể chuyển qua nhiều scheduler. Instrumentation cần tương thích với phiên bản Reactor/WebFlux và cơ chế Context propagation tương ứng.

Khi thay đổi nhóm WebFlux hoặc Reactor, hãy kiểm tra cả server span, client span và Context trong callback. Một cấu hình có thể giữ được span đầu vào nhưng làm mất một số span downstream nếu nhóm client tương ứng bị tắt.

### 7.3. JDBC và R2DBC

JDBC instrumentation quan sát API JDBC. Nó không tự động bao phủ mọi loại truy cập dữ liệu. Nếu ứng dụng dùng R2DBC hoặc một database client khác, cần xác định instrumentation tương ứng của agent và phiên bản hỗ trợ.

Tắt JDBC có thể làm mất span truy vấn SQL nhưng không nhất thiết ảnh hưởng đến span nghiệp vụ hoặc HTTP. Nếu cần theo dõi database, kiểm tra metric/span được tạo từ đúng client mà ứng dụng thực sự sử dụng.

## 8. Tắt instrumentation khi có dữ liệu trùng hoặc không cần thiết

Có thể cân nhắc tắt một nhóm khi:

- Ứng dụng không dùng thư viện tương ứng.
- Một thư viện được instrument ở hai lớp và trace đang có span lặp không hữu ích.
- Một nhóm tạo quá nhiều attributes hoặc span so với giá trị chẩn đoán.
- Một nhóm gây overhead không phù hợp với workload đã đo.
- Ứng dụng đã có instrumentation tùy chỉnh cho cùng thao tác và muốn tránh ghi nhận trùng.

Trước khi tắt, cần xác định span nào do instrumentation nào tạo. Span lồng nhau không tự động là span trùng: server span, controller span và database client span có thể mô tả các tầng công việc khác nhau.

### 8.1. Phân biệt span lồng nhau với span trùng

| Quan sát | Diễn giải |
|---|---|
| Span cha bao quanh span con có thời lượng ngắn hơn | Có thể là quan hệ công việc bình thường |
| Hai span cùng tên, cùng thời lượng và cùng thao tác | Có thể có instrumentation chồng lấn |
| Tắt một nhóm làm mất cả propagation hoặc attributes cần thiết | Cần đánh giá lại phạm vi nhóm |
| Một span nghiệp vụ thủ công nằm cạnh span thư viện | Có thể là hai góc nhìn bổ sung, không nhất thiết trùng |

Không nên tắt nhóm chỉ để giảm số lượng span mà chưa hiểu quan hệ cha-con. Một trace ít span hơn nhưng mất thông tin dependency có thể làm việc điều tra khó hơn.

### 8.2. Ưu tiên loại bỏ dữ liệu không cần thiết

Nếu mục tiêu là giảm lượng telemetry, có thể xem xét nhiều lớp chính sách:

1. Tắt nhóm instrumentation không sử dụng.
2. Tắt các nhóm tạo tín hiệu không cần thiết sau khi đo tác động.
3. Dùng sampling để kiểm soát số trace được ghi/export.
4. Dùng Collector processors để lọc hoặc biến đổi dữ liệu theo chính sách.
5. Điều chỉnh attributes và cardinality theo khả năng instrumentation hỗ trợ.

Sampling và tắt instrumentation giải quyết hai vấn đề khác nhau. Sampling chọn trace/span được ghi nhận theo chính sách; tắt instrumentation ngăn một nhóm tích hợp tự động tạo tín hiệu tương ứng.

## 9. Bật/tắt instrumentation có ảnh hưởng gì?

| Thay đổi | Ảnh hưởng có thể có | Cần kiểm tra |
|---|---|---|
| Tắt JDBC | Mất span database tự động | Truy vấn chậm, lỗi SQL và dependency map |
| Tắt HTTP client | Mất span outbound của client tương ứng | Trace xuyên dịch vụ và propagation |
| Tắt Kafka | Mất span producer/consumer tự động | Trace qua message và queue processing |
| Tắt server instrumentation | Mất span đầu vào HTTP của server tương ứng | Root span và trace context từ request |
| Tắt logging instrumentation | Mất một số khả năng log correlation hoặc log bridge do nhóm đó cung cấp | MDC, LogRecord và log pipeline |
| Tắt mặc định tất cả | Chỉ các nhóm bật lại mới tự động instrument | Toàn bộ luồng request và dependency |

Một số instrumentation có thể cung cấp nhiều loại telemetry hoặc nhiều tính năng phụ. Đọc mô tả của nhóm tương ứng trước khi tắt để hiểu đầy đủ tín hiệu bị ảnh hưởng.

## 10. Kiểm chứng cấu hình sau khi khởi động

Cấu hình instrumentation được đọc khi Java Agent khởi tạo. Thay đổi property thường cần restart JVM để có hiệu lực. Không giả định có thể bật/tắt instrumentation đang chạy bằng cách đổi environment variable của container.

Một quy trình kiểm chứng thực tế:

1. Khởi động ứng dụng với cấu hình agent mới.
2. Gửi một request HTTP đại diện.
3. Kích hoạt một thao tác database hoặc message nếu nhóm đó được bật.
4. Mở trace trong backend hoặc dùng exporter kiểm thử.
5. Xác nhận các span mong đợi xuất hiện.
6. Xác nhận nhóm đã tắt không còn tạo span tự động.
7. Kiểm tra trace context và propagation vẫn đúng.
8. Kiểm tra metrics/logs có bị ảnh hưởng ngoài dự kiến không.
9. So sánh lượng span và overhead trước/sau thay đổi.

### 10.1. Kiểm tra cấu hình có hiệu lực

Không chỉ dựa vào file properties hoặc environment variables. Hãy kiểm tra log khởi động của Java Agent và telemetry thực tế. Nếu cấu hình không có tác dụng, xác minh:

- Agent JAR có thực sự được nạp bằng -javaagent không?
- Property có đúng chính tả và identifier không?
- Biến môi trường có được truyền vào đúng container/process không?
- File properties có tồn tại và process có quyền đọc không?
- Có nguồn cấu hình khác ghi đè property không?
- Instrumentation có hỗ trợ framework và phiên bản thư viện đang chạy không?

Có thể bật chế độ debug của agent trong môi trường kiểm thử khi cần chẩn đoán cấu hình. Không nên giữ log debug quá chi tiết trong production nếu nó tạo lượng log lớn hoặc lộ thông tin không cần thiết.

### 10.2. Kiểm thử cả đường thành công và lỗi

Một instrumentation có thể tạo span đúng cho request thành công nhưng thiếu attributes hoặc status khi request lỗi. Sau khi bật/tắt nhóm, hãy kiểm thử:

- HTTP response 2xx.
- HTTP response 4xx/5xx.
- Database query thành công và thất bại.
- Outbound HTTP timeout.
- Message được xử lý thành công và lỗi.
- Tác vụ async nếu ứng dụng có sử dụng.

Mục tiêu là xác nhận cấu hình mới giữ lại đủ thông tin để chẩn đoán các tình huống quan trọng.

## 11. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tắt một nhóm nhưng span vẫn xuất hiện | Span đến từ instrumentation khác hoặc code thủ công | Xác định instrumentation scope và nguồn tạo span |
| Bật nhóm nhưng không có span | Identifier sai, thư viện không được hỗ trợ hoặc agent không được nạp | Kiểm tra startup logs và phiên bản agent |
| Tắt mặc định làm mất HTTP server span | Chưa bật lại nhóm server phù hợp | Kiểm tra stack servlet/reactive và bật instrumentation cần thiết |
| Có span HTTP nhưng thiếu span database | JDBC/R2DBC instrumentation bị tắt hoặc client không được hỗ trợ | Kiểm tra driver và nhóm database |
| Span trùng sau khi bật thêm nhóm | Hai lớp instrumentation quan sát cùng thao tác | Phân tích quan hệ span trước khi tắt một nhóm |
| Thay environment variable nhưng không đổi kết quả | JVM chưa restart | Khởi động lại pod/process |
| File properties không được nạp | Sai đường dẫn hoặc thiếu quyền đọc | Kiểm tra property trỏ file cấu hình |
| Chỉ một môi trường mất span | Cấu hình khác nhau giữa các deployment | So sánh effective properties và environment |
| Trace bị đứt sau khi tắt client instrumentation | Span client hoặc propagation hook cần thiết đã bị tắt | Kiểm tra client instrumentation và header trace context |
| Số span giảm nhưng chẩn đoán khó hơn | Tắt nhầm nhóm có giá trị vận hành | Khôi phục nhóm và đánh giá lại mục tiêu |

## 12. Checklist bật/tắt instrumentation trong production

- [ ] Xác định đúng phiên bản OpenTelemetry Java Agent.
- [ ] Lập danh sách instrumentation name đang dùng.
- [ ] Xác định nhóm nào cần bật cho stack Spring Boot thực tế.
- [ ] Chọn bật/tắt riêng lẻ hoặc dùng otel.instrumentation.common.default-enabled.
- [ ] Kiểm tra identifier và property đúng theo phiên bản agent.
- [ ] Quản lý cấu hình qua một nguồn nhất quán: system properties, environment hoặc properties file.
- [ ] Nếu dùng file cấu hình, xác nhận JVM nạp đúng otel.javaagent.configuration-file.
- [ ] Đảm bảo -javaagent được truyền trước -jar.
- [ ] Không attach agent hai lần qua command và JAVA_TOOL_OPTIONS.
- [ ] Kiểm tra trace server, client, database và messaging sau khi thay đổi.
- [ ] Kiểm tra propagation và log correlation không bị mất.
- [ ] Đo lượng span, metrics và overhead trước/sau.
- [ ] Restart JVM/pod sau khi đổi cấu hình.
- [ ] Có phương án rollback nếu nhóm bị tắt làm mất dữ liệu cần thiết.

## Kết luận

OpenTelemetry Java Agent cho phép kiểm soát từng nhóm instrumentation bằng property otel.instrumentation.<name>.enabled. Có thể tắt mặc định toàn bộ nhóm bằng otel.instrumentation.common.default-enabled=false, rồi bật lại những nhóm cần thiết cho ứng dụng. Các lựa chọn có thể được truyền qua system properties, environment variables hoặc file properties. Với Java/Spring Boot, cần chọn nhóm theo stack thực tế, kiểm tra trace sau khi khởi động lại và đánh giá tác động đến span, metrics, log correlation cùng propagation trước khi đưa cấu hình vào production.
