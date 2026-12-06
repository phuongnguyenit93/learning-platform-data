# Debug agent và xác minh không phát sinh dữ liệu trùng

OpenTelemetry Java Agent tự động instrument nhiều framework và thư viện trong JVM, chủ yếu để tạo traces và một số metrics mà không cần sửa từng điểm gọi trong mã ứng dụng. Logs cần được nối qua appender hoặc logging bridge tương thích; chỉ đặt cấu hình exporter cho logs không tự động chuyển mọi sự kiện Logback/Log4j thành LogRecord. Khi tích hợp vào Spring Boot, cần kiểm tra agent có thực sự được nạp, đang dùng cấu hình nào, instrumentation nào được bật và dữ liệu có đi qua nhiều pipeline cùng lúc hay không.

Hai vấn đề thường gặp khi vận hành là agent không hoạt động như mong đợi và dữ liệu bị ghi nhận nhiều lần. Log khởi động không có thông tin agent, endpoint OTLP sai hoặc cấu hình bị ghi đè có thể khiến telemetry không xuất hiện. Ngược lại, chạy đồng thời Java Agent, Spring Boot starter, SDK tự cấu hình, appender và Collector đọc log từ file có thể tạo các đường instrument hoặc export chồng lấn.

Bài này hướng dẫn debug Java Agent trong JVM/Spring Boot và xác minh tính duy nhất của dữ liệu traces, metrics, logs. Trọng tâm là kiểm tra cấu hình hiệu lực, nhận diện nguồn phát, phân biệt dữ liệu lặp với các span hợp lệ, cô lập từng signal và kiểm tra pipeline từ ứng dụng đến Collector/backend.

## Java Agent hoạt động ở đâu?

OpenTelemetry Java Agent được nạp vào JVM bằng tùy chọn javaagent khi khởi chạy tiến trình. Agent sử dụng cơ chế instrumentation của JVM để biến đổi hoặc bọc các lớp của framework và thư viện đã hỗ trợ. Nhờ vậy, các thao tác như nhận HTTP request, gọi HTTP client, truy vấn JDBC hoặc xử lý messaging có thể tạo span mà không cần thêm mã thủ công ở từng nơi.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["JVM khởi động"] --> B["Nạp OpenTelemetry Java Agent"]
    B --> C["Đọc cấu hình và khởi tạo SDK"]
    C --> D["Instrument framework / thư viện"]
    D --> E["Ứng dụng Spring Boot xử lý request"]
    E --> F["Traces / Metrics / Logs nếu có appender hoặc bridge"]
    F --> G["Processors và exporters"]
    G --> H["OpenTelemetry Collector"]
    H --> I["Backend quan sát"]
~~~

Java Agent không thay thế JVM, Spring Boot hoặc logging backend. Agent thêm instrumentation và SDK vào tiến trình. Ứng dụng vẫn có thể có mã instrumentation thủ công, Micrometer, logging appender hoặc một SDK khác; vì vậy cần biết mỗi thành phần đang tạo hoặc gửi loại dữ liệu nào.

## Xác minh agent đã được nạp

Tùy chọn javaagent phải xuất hiện trong lệnh khởi chạy JVM và trỏ đến file JAR hợp lệ. Ví dụ:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar application.jar
~~~

Với container, đường dẫn sau javaagent phải tồn tại bên trong container. Một file có trên máy host nhưng không được mount vào container sẽ không thể được JVM nạp.

Kiểm tra theo thứ tự:

1. Xác nhận file agent JAR tồn tại trong môi trường chạy và tài khoản tiến trình có quyền đọc.
2. Kiểm tra lệnh khởi chạy có đúng một tùy chọn javaagent trỏ đến agent mong muốn.
3. Xác nhận javaagent được đặt trước tùy chọn -jar và đường dẫn không bị cắt do dấu cách hoặc lỗi quoting.
4. Kiểm tra stdout/stderr lúc JVM khởi động để tìm banner và thông báo của OpenTelemetry Java Agent.
5. Kiểm tra agent version và Java runtime version có tương thích.
6. Nếu chạy trong Kubernetes hoặc container, kiểm tra entrypoint, command, volume mount và image thực tế.

Có thể dùng jcmd để xem lệnh và system properties của một tiến trình đang chạy:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

VM.command_line giúp xác minh tùy chọn javaagent thực tế. VM.system_properties giúp kiểm tra các system properties của JVM. Kết quả có thể chứa endpoint nội bộ hoặc thông tin nhạy cảm; chỉ chia sẻ bản đã loại bỏ secret và dữ liệu môi trường riêng.

Nếu không thấy thông tin agent trong log khởi động, chưa nên điều tra Collector trước. Hãy xác minh JVM đã nạp đúng agent JAR; nếu agent không được nạp thì các bước cấu hình exporter phía sau không thể có tác dụng.

## Bật debug cho Java Agent

Khi cần chẩn đoán sâu, có thể bật chế độ debug của Java Agent bằng environment variable:

~~~bash
OTEL_JAVAAGENT_DEBUG=true
~~~

Hoặc dùng system property:

~~~bash
-Dotel.javaagent.debug=true
~~~

Sau đó khởi động lại ứng dụng trong môi trường phát triển hoặc staging và thu thập stdout/stderr từ lúc JVM bắt đầu. Debug mode có thể tạo rất nhiều thông tin về instrumentation, class transformation và cấu hình. Chỉ bật trong khoảng thời gian cần điều tra rồi tắt lại.

Khi đọc log debug, tìm các nhóm thông tin:

- Agent version và Java runtime.
- Instrumentation nào được cài đặt, kích hoạt hoặc bỏ qua.
- Lỗi khi transform class hoặc khi framework không tương thích.
- Cấu hình Resource và service identity.
- TracerProvider, MeterProvider, LoggerProvider và exporter được khởi tạo.
- Lỗi kết nối OTLP, timeout, authentication hoặc TLS.

Không nhầm debug log của agent với log nghiệp vụ của ứng dụng. Debug output có thể đi ra stderr và không nhất thiết được gửi vào OpenTelemetry Logs pipeline. Không bật debug vô thời hạn trong production vì log rất lớn và có thể làm lộ cấu hình nội bộ.

## Xác minh cấu hình hiệu lực

Java Agent có thể nhận cấu hình từ system properties, environment variables và file cấu hình được hỗ trợ. Một cấu hình đúng trong file chưa chắc là cấu hình đang có hiệu lực nếu command line, container manifest hoặc nền tảng triển khai truyền giá trị khác.

Các biến thường cần kiểm tra:

| Cấu hình | Mục đích | Ví dụ |
|---|---|---|
| OTEL_SERVICE_NAME | Định danh service trong Resource | orders-service |
| OTEL_RESOURCE_ATTRIBUTES | Thuộc tính Resource bổ sung | service.version=1.4.0,deployment.environment.name=staging |
| OTEL_EXPORTER_OTLP_ENDPOINT | Endpoint OTLP mặc định | http://otel-collector:4317 |
| OTEL_TRACES_EXPORTER | Exporter cho traces | otlp |
| OTEL_METRICS_EXPORTER | Exporter cho metrics | otlp |
| OTEL_LOGS_EXPORTER | Exporter cho Logs SDK nếu có nguồn LogRecord | otlp |
| OTEL_JAVAAGENT_DEBUG | Bật log debug của agent | true |

Ví dụ cấu hình tường minh:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Không phải mọi ứng dụng đều cần bật cả ba signal. Chỉ bật signal mà pipeline đã được cấu hình và có nhu cầu thu thập. Đặc biệt, OTEL_LOGS_EXPORTER chỉ cấu hình exporter cho Logs SDK; ứng dụng vẫn cần appender hoặc bridge đưa event từ Logback/Log4j vào Logs API. Giá trị exporter none có thể dùng để tạm tắt một signal trong một lần thử nghiệm có kiểm soát. Cần kiểm tra đúng cơ chế cấu hình và version agent đang triển khai.

Khi debug, lập bảng cấu hình mong đợi và cấu hình thực tế của từng môi trường. Đặc biệt kiểm tra endpoint, protocol, TLS, headers, service.name và exporter của từng signal. Không đăng toàn bộ environment hoặc JVM properties lên ticket công khai vì có thể chứa token hoặc thông tin kết nối.

## Kiểm tra Resource để phân biệt các tiến trình

Nhiều replica của cùng một service thường có cùng service.name nhưng phải có định danh instance khác nhau. Resource giúp phân biệt các tiến trình:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| service.name | Tên logic của service | orders-service |
| service.version | Phiên bản ứng dụng | 1.4.0 |
| service.instance.id | Định danh instance đang chạy | orders-pod-7f8c |
| deployment.environment.name | Môi trường triển khai | staging |

Nếu backend hiển thị nhiều bản ghi cùng service.name, chưa thể kết luận đó là duplicate. Có thể chúng đến từ nhiều replica hợp lệ. Hãy so sánh service.instance.id, pod/container identity, Resource và khoảng thời gian.

Không gán cùng một service.instance.id cho nhiều tiến trình đang chạy đồng thời. Điều này làm khó việc phân biệt nguồn phát và có thể gây xung đột khi backend tổng hợp dữ liệu.

## Phân biệt dữ liệu trùng với telemetry hợp lệ

Hai span có cùng tên không nhất thiết là duplicate. Một request có thể đi qua nhiều tầng cùng thực hiện thao tác tương tự, retry một lần hoặc gọi cùng một dependency nhiều lần. Cần so sánh định danh và cấu trúc span thay vì chỉ đếm tên.

Với traces, một span được định danh bởi cặp Trace ID và Span ID. Nếu cùng một cặp định danh xuất hiện nhiều lần trong backend, cần điều tra khả năng cùng span đã được gửi qua nhiều đường hoặc backend ingest lặp. Nếu span name giống nhau nhưng Span ID khác, đó có thể là hai lần thực thi hợp lệ.

Với metrics, kiểm tra metric name, unit, type, Resource, instrumentation scope, attributes, temporality và timestamp. Hai chuỗi có cùng tên nhưng khác service.instance.id hoặc dimensions có thể là hai nguồn hợp lệ. Với logs, OpenTelemetry không cung cấp một ID duy nhất bắt buộc cho mọi LogRecord; hãy dùng event identifier do ứng dụng tạo cho các sự kiện cần đối chiếu, cùng timestamp, Resource, trace context và body.

~~~mermaid
flowchart TD
    A["Backend hiển thị nhiều bản ghi"] --> B{"Định danh có giống hệt?"}
    B -->|"Không"| C["So sánh Resource, scope và attributes"]
    C --> D["Có thể là nhiều instance hoặc nhiều thao tác hợp lệ"]
    B -->|"Có"| E["Kiểm tra nhiều đường instrumentation/export"]
    E --> F["Agent + starter / SDK thủ công"]
    E --> G["Appender + stdout/file receiver"]
    E --> H["Collector fan-out hoặc nhiều pipeline"]
    F --> I["Cô lập từng nguồn và xác minh lại"]
    G --> I
    H --> I
~~~

## Các nguồn tạo traces trùng hoặc chồng lấn

Những trường hợp sau thường gây ra span chồng lấn:

| Nguồn | Biểu hiện | Cách kiểm tra |
|---|---|---|
| Java Agent và Spring Boot OpenTelemetry starter cùng tự instrument framework | Hai span biên cho cùng HTTP request hoặc cùng lời gọi thư viện | Xác định cơ chế auto-instrumentation nào đang bật |
| Auto instrumentation và span thủ công bao quanh cùng thao tác | Span có tên giống nhau hoặc cùng mô tả một operation | So sánh Span ID, parent, instrumentation scope và vị trí tạo span |
| Hai instrumentation module cùng bao một thư viện | Span lồng nhau hoặc hai span tương tự cho một lần gọi | Kiểm tra các instrumentation được agent bật và phiên bản framework |
| Hai Java Agent cùng được truyền vào JVM | Nhiều agent cùng biến đổi class hoặc tạo pipeline | Kiểm tra toàn bộ lệnh khởi chạy |
| Hai SDK/provider độc lập cùng export | Dữ liệu cùng nghiệp vụ xuất qua hai pipeline | Kiểm tra provider được dùng bởi mã thủ công và agent |

Java Agent và mã instrumentation thủ công có thể cùng tồn tại. Đây là thiết kế hợp lệ nếu mã thủ công bổ sung span cho nghiệp vụ mà agent không instrument. Vấn đề xuất hiện khi cả hai cùng tạo span cho đúng một ranh giới thao tác mà không có chủ đích.

Nếu agent đã tạo HTTP server span, không tạo thêm một server span thủ công cho cùng request chỉ để ghi trace ID. Thay vào đó, tạo span con cho bước nghiệp vụ cụ thể bên trong request span. Nếu cần tắt một instrumentation tự động để thay bằng instrumentation riêng, dùng thuộc tính disable dành cho instrumentation đó theo đúng tên và phiên bản agent; không tắt toàn bộ agent một cách vội vàng.

## Các nguồn tạo metrics trùng

Metrics có thể bị lặp khi cùng một đại lượng được đo bởi nhiều thư viện hoặc nhiều provider:

- Java Agent instrument HTTP/JDBC trong khi ứng dụng cũng tạo metric cho cùng thao tác.
- Micrometer registry và OpenTelemetry MeterProvider cùng phát metric có cùng ý nghĩa.
- Một thư viện được instrument tự động và một instrumentation thủ công cùng ghi measurement.
- Hai tiến trình exporter hoặc hai Collector pipeline gửi cùng metric stream đến cùng backend.

Khi so sánh, kiểm tra tên metric, unit, instrument type, Resource, instrumentation scope và attributes. Cùng tên nhưng khác unit hoặc scope có thể là hai metric stream khác nhau; cùng một đại lượng với dimensions giống nhau nhưng hai nguồn phát có thể bị cộng gộp và làm tăng số đo.

Nếu ứng dụng dùng Micrometer, xác định rõ cầu nối đang dùng: Micrometer registry xuất trực tiếp, Micrometer-to-OpenTelemetry bridge hay exporter riêng. Không cấu hình đồng thời nhiều đường xuất cho cùng meter registry nếu backend đích không được thiết kế để nhận các bản sao.

## Các nguồn tạo logs trùng

Duplicate logs thường đến từ nhiều đường thu thập cùng một event:

1. Logback hoặc Log4j OpenTelemetry appender gửi LogRecord qua OTLP.
2. Console/file appender vẫn ghi cùng event ra stdout hoặc file.
3. Collector filelog receiver đọc stdout/file và gửi log vào backend.
4. Một logging bridge hoặc appender khác cũng export cùng event qua OTLP.

Console và OTLP có thể là hai đích khác nhau, không phải duplicate nếu chỉ một đường đến backend. Duplicate xuất hiện khi cả OTLP appender và Collector filelog pipeline cùng đưa một event đến cùng log backend.

Để điều tra, phát một message thử nghiệm duy nhất có event ID dễ nhận diện ở staging. Tìm ID đó ở từng nguồn và backend. Tạm tắt từng đường một để xác định đường nào đang tạo bản ghi thứ hai. Không dùng message chứa dữ liệu cá nhân hoặc secret làm marker kiểm thử.

## Kiểm tra đường đi qua Collector

Ngay cả khi ứng dụng chỉ export một lần, Collector có thể nhận dữ liệu từ nhiều receiver hoặc đưa cùng dữ liệu vào nhiều pipeline. Kiểm tra cấu hình Collector:

- Receiver nào nhận OTLP từ Java Agent?
- Receiver nào đọc stdout/file hoặc nhận dữ liệu từ agent khác?
- Receiver có được gắn vào nhiều pipeline cùng signal không?
- Các pipeline có cùng export đến một backend qua nhiều đường không?
- Có connector hoặc exporter routing nào tạo thêm bản sao có chủ đích không?
- Có nhiều Collector gateway/agent cùng nhận một nguồn log hay metric không?

Một receiver có thể được dùng trong nhiều pipeline. Đây là cách cấu hình hợp lệ khi mỗi pipeline phục vụ một đích khác nhau, nhưng nếu hai pipeline gửi cùng signal đến cùng backend thì dữ liệu có thể xuất hiện hai lần. Phân biệt fan-out có chủ đích với duplicate ngoài ý muốn.

Trong staging, có thể dùng debug exporter của Collector để xem dữ liệu nhận được trước khi gửi đến backend. Giữ thời gian bật ngắn và giảm lượng dữ liệu nếu có thể; log chi tiết có thể lớn và chứa attributes nhạy cảm.

## Quy trình cô lập từng signal

Khi chưa biết duplicate đến từ traces, metrics hay logs, hãy điều tra từng signal riêng:

1. Ghi nhận một thao tác kiểm thử duy nhất và thời điểm thực hiện.
2. Kiểm tra backend cho traces, metrics và logs riêng biệt.
3. Tạm tắt exporter của một signal trong staging bằng cấu hình phù hợp, giữ hai signal còn lại.
4. Chạy lại cùng thao tác và quan sát dữ liệu thay đổi.
5. Khôi phục signal vừa tắt, chuyển sang signal tiếp theo.
6. Sau khi xác định signal bị lặp, cô lập từng nguồn instrumentation hoặc receiver.
7. Chỉ thay đổi một nguồn mỗi lần để kết quả có thể đối chiếu.

Ví dụ chỉ để cô lập traces trong staging:

~~~bash
OTEL_TRACES_EXPORTER=none
~~~

Không để cấu hình chẩn đoán này thành cấu hình production nếu hệ thống cần traces. Ghi lại giá trị ban đầu và khôi phục sau thử nghiệm. Nếu SDK được cấu hình bằng system property hoặc file khác, cần xác minh giá trị hiệu lực thay vì chỉ thay environment variable.

## Quy trình debug Java Agent theo từng lớp

### Lớp 1: JVM và agent

- Kiểm tra javaagent path và quyền đọc file.
- Kiểm tra agent JAR version và Java runtime.
- Xác nhận chỉ có một agent instance dự kiến.
- Thu startup log và tìm lỗi class transformation.
- Dùng jcmd kiểm tra command line của tiến trình thật.

### Lớp 2: cấu hình SDK

- Kiểm tra service.name và Resource attributes.
- Kiểm tra exporter của từng signal.
- Kiểm tra OTLP endpoint, protocol, TLS và headers.
- Xác minh không có system property hoặc environment variable ghi đè ngoài dự kiến.
- Kiểm tra agent và mã thủ công đang dùng cùng OpenTelemetry instance hay các provider riêng.

### Lớp 3: instrumentation

- Xác định framework và thư viện nào được agent instrument.
- Tìm span đầu tiên và span có cùng tên trong một request.
- So sánh Span ID, Parent Span ID, Span Kind và instrumentation scope.
- Xác định span nào đến từ agent, starter hoặc mã thủ công.
- Tắt riêng instrumentation chồng lấn trong staging rồi chạy lại.

### Lớp 4: exporter và Collector

- Kiểm tra lỗi kết nối, retry, timeout và batch processor.
- Xác nhận Collector nhận đúng số bản ghi từ nguồn kiểm thử.
- Kiểm tra receiver, processor và exporter của từng pipeline.
- Xác minh không có hai đường gửi cùng dữ liệu đến cùng backend.
- So sánh dữ liệu trước và sau Collector để xác định nơi bản sao xuất hiện.

### Lớp 5: backend

- Truy vấn theo Trace ID, Span ID hoặc event ID thử nghiệm.
- So sánh timestamp, Resource, service.instance.id và instrumentation scope.
- Kiểm tra backend có retry ingestion hoặc cơ chế indexing làm hiển thị lặp không.
- Phân biệt bản ghi lặp vật lý với hai span khác nhau trong cùng trace.

## Bảng dấu hiệu và nguyên nhân

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không có span nào được xuất | Agent chưa nạp, traces exporter tắt hoặc endpoint sai | JVM command line, startup log, exporter config |
| Có hai server span gần như giống nhau | Agent và starter hoặc manual instrumentation cùng bao request | Span ID, parent, scope và instrumentation bật |
| Cùng Span ID xuất hiện hai lần | Cùng span được export qua nhiều đường hoặc backend ingest lặp | Kiểm tra SDK/provider, Collector và backend |
| Span name giống nhau nhưng ID khác | Hai thao tác hợp lệ, retry hoặc hai tầng instrumentation | Parent-child relationship và timestamp |
| Metrics tăng gần gấp đôi | Hai meter registry/provider cùng ghi một đại lượng | Scope, Resource, attributes và đường export |
| Mỗi log xuất hiện hai lần | OTLP appender và Collector filelog cùng gửi | Event ID, appender và Collector receiver |
| Dữ liệu xuất hiện dưới hai service | Resource/service.name bị cấu hình khác nhau hoặc nhiều provider | So sánh Resource và config hiệu lực |
| Chỉ một số pod bị duplicate | Image, agent version hoặc biến môi trường giữa pod không đồng nhất | So sánh startup args và Resource từng instance |
| Debug agent không có thông tin instrumentation | Debug flag không được áp dụng hoặc agent chưa nạp | Kiểm tra javaagent và property/env |

## Kiểm thử xác minh không phát sinh duplicate

Một bài kiểm thử có thể dùng endpoint thử nghiệm phát một request có correlation ID duy nhất, sau đó xác nhận:

- Chỉ có một server span cho ranh giới HTTP request mà instrumentation đang sở hữu.
- Các span con tương ứng với thao tác nghiệp vụ có parent đúng.
- Cùng một span không xuất hiện hai bản có cùng Trace ID và Span ID.
- Metric tăng đúng một lượng dự kiến theo số lần thao tác.
- Log marker thử nghiệm xuất hiện đúng số lần ở backend.
- Resource và instrumentation scope cho thấy nguồn phát mong đợi.
- Khi tắt một đường export trong staging, chỉ dữ liệu từ đường đó biến mất.

Không đặt kỳ vọng mọi request chỉ có một span. Một request thực tế có thể tạo server span, service span, client span, database span và các span con hợp lệ khác. Mục tiêu là mỗi ranh giới thao tác được instrument đúng một lần theo thiết kế, không phải ép toàn trace còn một span.

## Nguyên tắc sửa lỗi và rollout

- Chọn một cơ chế chính để sở hữu auto-instrumentation cho mỗi framework boundary.
- Dùng Java Agent khi cần instrument rộng mà không sửa mã; dùng starter hoặc SDK tự cấu hình khi kiến trúc ứng dụng yêu cầu quyền kiểm soát rõ ràng.
- Cho phép manual instrumentation bổ sung span nghiệp vụ, tránh lặp lại span mà agent đã tạo.
- Dùng một OpenTelemetry SDK/provider thống nhất cho mã thủ công nếu muốn dữ liệu cùng đi vào pipeline của agent.
- Chọn một đường export cho mỗi signal đến một backend, trừ khi fan-out được thiết kế có chủ đích.
- Đối với logs, quyết định rõ dùng OTLP appender hay thu stdout/file qua Collector; tránh gửi cùng event qua cả hai đường đến cùng backend.
- Chuẩn hóa service.name, service.instance.id và instrumentation scope để điều tra nguồn phát.
- Thay đổi instrumentation hoặc Collector pipeline từng bước, kiểm thử staging rồi mới rollout.
- Sau khi xác nhận hết duplicate, tắt debug mode và lưu cấu hình đã kiểm chứng.

Java Agent giúp tự động thu thập telemetry trong JVM, nhưng độ tin cậy phụ thuộc vào việc biết rõ agent nào đang chạy, cấu hình nào có hiệu lực và dữ liệu đi qua những đường nào. Khi debug theo lớp JVM, SDK, instrumentation, Collector và backend, đồng thời so sánh định danh span, Resource và instrumentation scope, nhóm phát triển có thể phân biệt duplicate thật với các span hợp lệ. Mỗi signal nên có đường instrumentation và export rõ ràng; đó là cơ sở để vận hành OpenTelemetry ổn định trong ứng dụng Java/Spring Boot.
