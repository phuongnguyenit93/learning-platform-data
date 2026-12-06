# Kiểm tra thư viện và phiên bản được agent hỗ trợ

OpenTelemetry Java Agent có thể tự động tạo traces, metrics và logs cho nhiều framework, client và thư viện Java mà không cần sửa mã nghiệp vụ. Tuy nhiên, việc thêm file agent vào lệnh khởi động JVM chưa bảo đảm mọi thư viện trong ứng dụng đều được instrument. Mỗi instrumentation chỉ hỗ trợ một số thư viện, module và dải phiên bản nhất định; khả năng hoạt động còn phụ thuộc JDK, cách đóng gói ứng dụng, class loader và phiên bản agent đang triển khai.

Khi kiểm tra khả năng hỗ trợ, cần đối chiếu **phiên bản Java runtime**, **phiên bản thư viện thực sự được nạp lúc chạy** và **dải phiên bản instrumentation trong đúng bản Java Agent**. Sau đó xác minh bằng một thao tác thực tế và kiểm tra span ở Collector/backend. Cách làm này giúp phân biệt lỗi tương thích thư viện với lỗi cấu hình exporter hoặc lỗi context propagation.

## Phân biệt các lớp tương thích

Không có một câu trả lời duy nhất cho câu hỏi “ứng dụng này có được Java Agent hỗ trợ không?”. Cần kiểm tra từng lớp:

| Lớp | Cần xác minh | Vì sao quan trọng |
| --- | --- | --- |
| JDK/JVM | Phiên bản Java, vendor và cách khởi chạy JVM có nằm trong phạm vi agent hỗ trợ không. | Agent phải nạp được bytecode transformer và chạy được trên runtime. |
| Java Agent | Phiên bản JAR, bản phân phối và extension đang dùng. | Mỗi release có thể bổ sung instrumentation, sửa lỗi hoặc thay đổi dải phiên bản hỗ trợ. |
| Framework | Phiên bản Spring MVC, Spring WebFlux, Servlet container hoặc framework khác thực tế được nạp. | Agent thường instrument module và API cụ thể, không phải mọi ứng dụng có tên framework đó. |
| Client/driver | Phiên bản HTTP client, JDBC driver, messaging client hoặc thư viện database. | Span phụ thuộc instrumentation tương ứng và API/bytecode mà thư viện sử dụng. |
| Cấu hình instrumentation | Instrumentation có được bật, tắt hoặc loại trừ không. | Một thư viện được hỗ trợ vẫn có thể không tạo span nếu instrumentation bị disable hoặc thao tác không đi qua API được instrument. |
| Runtime packaging | Fat JAR, application server, shaded JAR, module system và class loader. | Cách nạp lớp có thể ảnh hưởng tới việc agent nhận diện và biến đổi bytecode. |

Ví dụ, Spring Boot là tên nền tảng đóng gói ứng dụng. Một ứng dụng Spring Boot có thể chạy Spring MVC trên Servlet, Spring WebFlux trên reactive runtime hoặc chỉ có một số starter mà không có HTTP server. Không thể kết luận instrumentation HTTP server sẽ hoạt động chỉ từ phiên bản Spring Boot; cần xác định module web và runtime thực tế.

## Đối chiếu đúng phiên bản Java Agent

Ma trận hỗ trợ của Java Agent thay đổi theo release. Một instrumentation có thể hỗ trợ nhiều dải phiên bản của thư viện, nhưng dải đó có thể được mở rộng hoặc điều chỉnh ở release sau. Vì vậy, hãy tra danh sách **Supported libraries** hoặc tài liệu instrumentation gắn với đúng phiên bản agent đang triển khai.

Khi tra cứu, ghi lại ít nhất:

- Phiên bản OpenTelemetry Java Agent, ví dụ phiên bản artifact được pin trong image hoặc deployment manifest.
- Tên instrumentation tương ứng với thư viện, chẳng hạn Spring Web MVC, JDBC hoặc một HTTP client cụ thể.
- Artifact/module mà instrumentation nhận diện.
- Dải phiên bản thư viện được công bố hỗ trợ cho release agent đó.
- Điều kiện bổ sung, giới hạn hoặc trạng thái experimental nếu tài liệu có nêu.
- Cấu hình bật/tắt riêng của instrumentation và các dependency cần có.

Không dùng ma trận của bản agent mới nhất để kết luận cho một bản JAR cũ đang chạy trong production. Cũng không suy ra hỗ trợ chỉ từ việc dependency có tên gần giống tên instrumentation. Hãy khớp artifact và module thực tế với danh sách hỗ trợ.

## Xác định phiên bản thư viện thực tế trong ứng dụng

File khai báo dependency không phải lúc nào cũng cho biết phiên bản được nạp lúc chạy. Dependency management của Spring Boot, BOM, transitive dependencies, version constraint, dependency substitution hoặc application server có thể làm phiên bản runtime khác với điều người phát triển dự đoán.

### Maven

Xem cây dependency liên quan tới thư viện cần kiểm tra:

```bash
mvn dependency:tree -Dincludes=org.springframework:spring-webmvc
mvn dependency:tree -Dincludes=org.springframework:spring-webflux
mvn dependency:tree -Dincludes=org.apache.tomcat.embed:tomcat-embed-core
mvn dependency:tree -Dincludes=org.postgresql:postgresql
```

Để xem cấu hình Maven sau khi áp dụng parent POM và BOM, có thể tạo effective POM:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Kiểm tra cả dependency trực tiếp lẫn dependency bắc cầu. Nếu có nhiều phiên bản cùng xuất hiện trong cây, xác định phiên bản được chọn và module nào thực sự nằm trên runtime classpath.

### Gradle

Liệt kê dependency của runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Dùng `dependencyInsight` để biết vì sao Gradle chọn một phiên bản:

```bash
./gradlew dependencyInsight \
  --dependency spring-webmvc \
  --configuration runtimeClasspath
```

Thực hiện tương tự với Spring WebFlux, Servlet container, JDBC driver, HTTP client hoặc messaging client đang được ứng dụng sử dụng. Đối với ứng dụng chạy trên application server, cần kiểm tra cả thư viện do server cung cấp, vì chúng có thể không nằm trong dependency tree của WAR/EAR.

### Kiểm tra artifact được đóng gói

Với Spring Boot executable JAR, thư viện runtime thường nằm trong `BOOT-INF/lib`. Có thể liệt kê nội dung artifact để xác nhận module được đóng gói:

```bash
jar tf target/application.jar
```

Nếu thư viện được shaded, relocated hoặc do container cung cấp, tên artifact trong build file có thể không đủ để xác định lớp thực tế. Khi đó cần kiểm tra cấu trúc gói, class loader và dependency của môi trường triển khai. Không nên kết luận instrumentation không hỗ trợ chỉ vì tên package đã bị thay đổi bởi quá trình đóng gói.

## Kiểm tra đúng module framework

Một framework lớn có thể có nhiều module và nhiều cách triển khai. Cần xác định chính xác đường xử lý mà request đi qua:

| Ứng dụng sử dụng | Cần kiểm tra |
| --- | --- |
| Spring MVC | Có Spring Web MVC và Servlet runtime; kiểm tra instrumentation Spring Web MVC/Servlet phù hợp với agent release. |
| Spring WebFlux | Có Spring WebFlux và reactive server/client tương ứng; kiểm tra instrumentation reactive đang được hỗ trợ. |
| Servlet container | Xác định Tomcat, Jetty, Undertow hoặc container do application server cung cấp và phiên bản thực tế. |
| HTTP client | Xác định client cụ thể như Apache HttpClient, OkHttp, JDK HttpClient hoặc thư viện khác. |
| JDBC | Xác định driver và API JDBC được gọi; kiểm tra instrumentation JDBC và các tùy chọn capture statement. |
| Messaging | Xác định Kafka, RabbitMQ, JMS hoặc client cụ thể; kiểm tra instrumentation producer/consumer và propagation. |

Không phải mọi thư viện cùng một nhóm đều dùng chung instrumentation. Ví dụ, một ứng dụng có Spring WebFlux nhưng gửi request ra ngoài bằng một HTTP client cụ thể; span server và span client có thể do hai instrumentation khác nhau tạo ra. Nếu chỉ kiểm tra Spring WebFlux mà bỏ qua client runtime, trace có thể thiếu span của lời gọi đi.

## Xác minh instrumentation được nạp và được bật

Sau khi đối chiếu phiên bản, xác nhận agent thực sự được JVM nạp. Lệnh khởi chạy cần có `-javaagent` trỏ tới đúng file JAR:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar application.jar
```

Kiểm tra deployment manifest, Docker entrypoint hoặc lệnh Java thực tế; việc có file JAR trong image không có nghĩa JVM đã nạp agent. Nếu dùng `JAVA_TOOL_OPTIONS` hoặc biến môi trường tương đương để bổ sung JVM arguments, xác nhận biến đó được áp dụng cho đúng tiến trình.

Trong môi trường kiểm thử, có thể bật log debug của Java Agent:

```bash
export OTEL_JAVAAGENT_DEBUG=true
java -javaagent:/opt/opentelemetry-javaagent.jar -jar application.jar
```

Log debug giúp xem quá trình khởi tạo agent, cấu hình và các thông báo liên quan tới instrumentation. Nội dung log và mức chi tiết phụ thuộc phiên bản agent; không nên bật debug lâu dài trong production vì output có thể lớn và chứa thông tin môi trường.

Một instrumentation được hỗ trợ vẫn có thể bị tắt bằng cấu hình. Java Agent cho phép điều khiển từng instrumentation theo tên cấu hình mà tài liệu release công bố. Trước khi thay đổi, tra đúng tên instrumentation và thuộc tính enable/disable tương ứng; không tự đoán tên từ package Java. Kiểm tra cả cấu hình chung tắt instrumentation và cấu hình riêng ghi đè.

## Kiểm tra bằng smoke test đầu cuối

Sau khi xác nhận runtime và cấu hình, tạo một thao tác nhỏ đi qua đúng thư viện cần kiểm tra. Ví dụ, nếu muốn xác minh Spring MVC và JDBC:

1. Khởi động ứng dụng với agent và cấu hình OTLP tới Collector thử nghiệm.
2. Gọi một endpoint HTTP đã biết có truy vấn database.
3. Mở log Collector hoặc backend tracing.
4. Tìm server span của request và span database tương ứng.
5. Đối chiếu tên span, SpanKind, Resource và thời gian.
6. Lặp lại với HTTP client hoặc messaging client nếu đó là instrumentation cần xác minh.

Một Collector tối giản để kiểm tra traces có thể dùng OTLP receiver và debug exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Smoke test phải tạo đúng thao tác mà instrumentation theo dõi. Một endpoint không gọi database sẽ không tạo JDBC span; một ứng dụng không gửi HTTP request ra ngoài sẽ không tạo client span. Không xem việc thiếu một loại span là bằng chứng thư viện không được hỗ trợ nếu thao tác tương ứng chưa diễn ra.

## Diễn giải khi không thấy span

Khi không thấy span mong đợi, kiểm tra theo thứ tự để khoanh vùng:

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| Không có span nào từ tiến trình | JVM có nạp agent không, exporter/endpoint có đúng không, Collector có nhận OTLP không. |
| Có server span nhưng không có span framework mong đợi | Request có đi qua module framework được instrument không; instrumentation có bị disable không. |
| Có HTTP server span nhưng không có JDBC span | Driver/runtime version có trong dải hỗ trợ không; request có thực sự truy vấn DB không; JDBC instrumentation có được bật không. |
| Có span ở local nhưng mất trong production | Phiên bản dependency, JDK, agent, class loader hoặc cấu hình production có khác không. |
| Span có nhưng không liên kết trace | Kiểm tra context propagation, client/server instrumentation và các ranh giới thread. |
| Span trùng | Kiểm tra agent, starter, bridge hoặc manual instrumentation cùng tạo một ranh giới. |

Phân biệt ba lớp lỗi: **không instrument** (không tạo span), **không export** (span có thể được tạo nhưng không tới Collector) và **không hiển thị** (Collector/backend nhận nhưng pipeline hoặc truy vấn không cho thấy dữ liệu). Kiểm tra log agent, log ứng dụng, log Collector và backend để xác định lớp xảy ra lỗi.

## Các yếu tố có thể làm instrumentation không hoạt động dù phiên bản có trong danh sách

Danh sách hỗ trợ là điều kiện tương thích quan trọng, nhưng không phải bảo đảm mọi cấu hình ứng dụng đều tự động tạo span. Một số yếu tố thực tế:

- **Instrumentation bị disable:** thuộc tính cấu hình hoặc profile môi trường tắt instrumentation.
- **Không đi qua API được instrument:** ứng dụng dùng adapter, wrapper hoặc đường gọi riêng không chạm vào API mà instrumentation quan sát.
- **Class loader đặc biệt:** application server, plugin runtime hoặc isolated class loader có thể ảnh hưởng quá trình biến đổi bytecode.
- **Shading/relocation:** package hoặc class đã bị đổi tên khiến matcher của instrumentation không nhận diện được.
- **Agent nạp quá muộn hoặc không nạp:** JVM khởi động theo một entrypoint khác với cấu hình đã kiểm tra.
- **Xung đột instrumentation:** agent khác, profiler, APM hoặc manual instrumentation can thiệp cùng lớp.
- **Thao tác không xảy ra:** smoke test không thực hiện request, query hoặc publish/consume cần quan sát.
- **Sampling:** span có thể bị loại khỏi dữ liệu export theo quyết định sampler.

Khi gặp trường hợp này, hãy thử một ứng dụng tối giản với cùng JDK, agent và thư viện để tách lỗi tương thích khỏi cấu hình phức tạp của ứng dụng chính. Chỉ thay đổi một yếu tố mỗi lần để kết quả kiểm tra có ý nghĩa.

## Quản lý nâng cấp agent và thư viện

Java Agent có thể được nâng cấp độc lập với dependency ứng dụng, nhưng thay đổi agent cũng có thể thay đổi instrumentation, semantic conventions, thuộc tính mặc định hoặc hành vi propagation. Vì vậy, không nên thay JAR agent mới nhất trực tiếp vào production mà không kiểm tra.

Quy trình nâng cấp có kiểm soát:

1. Ghi nhận JDK, agent version và runtime dependency versions đang chạy.
2. Đọc release notes và supported library matrix của agent đích.
3. Kiểm tra các instrumentation đang dùng có còn hỗ trợ dải phiên bản hiện tại không.
4. Chạy smoke test trên staging với request đại diện.
5. So sánh tên span, attributes, Resource, propagation và số lượng span trước/sau.
6. Kiểm tra duplicate instrumentation, exporter errors và overhead.
7. Pin phiên bản agent đã xác minh trong image/deployment manifest và lưu lại kết quả tương thích.

Nếu nâng cấp framework hoặc client library, cũng cần lặp lại bước đối chiếu ma trận hỗ trợ. Không giả định agent mới tự động tương thích với mọi phiên bản thư viện mới; hãy kiểm tra dải được công bố và thử nghiệm thực tế.

## Checklist xác nhận thư viện được hỗ trợ

- Xác định đúng phiên bản JDK và loại runtime đang chạy.
- Ghi nhận phiên bản Java Agent thực tế được JVM nạp.
- Xác định module/framework và artifact runtime thực tế, không chỉ nhìn vào starter hoặc file khai báo.
- Đối chiếu artifact cùng dải phiên bản với supported library list của đúng agent release.
- Kiểm tra instrumentation có bị tắt bởi cấu hình chung hoặc riêng không.
- Xác nhận request/test thực sự đi qua API được instrument.
- Dùng log debug của agent trong môi trường test khi cần chẩn đoán.
- Xác minh span ở Collector/backend bằng smoke test.
- Phân biệt lỗi instrumentation, export, sampling và hiển thị.
- Ghi nhận phiên bản đã kiểm tra để kiểm soát các lần nâng cấp sau.

Kiểm tra thư viện và phiên bản được agent hỗ trợ là bước cần thiết trước khi dựa vào auto-instrumentation trong ứng dụng Java/Spring Boot. Hãy đối chiếu JDK, agent release và runtime dependency với ma trận hỗ trợ tương ứng; sau đó xác minh bằng thao tác thực tế. Khi hiểu rõ instrumentation nào được nạp, bật và tạo span ở đâu, nhóm có thể quyết định chính xác khi nào cần cập nhật agent, thay đổi dependency hoặc bổ sung manual instrumentation.
