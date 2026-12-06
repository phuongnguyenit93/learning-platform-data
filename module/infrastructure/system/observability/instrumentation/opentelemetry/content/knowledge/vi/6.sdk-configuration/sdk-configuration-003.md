# Thứ tự ưu tiên cấu hình và giá trị thực tế được áp dụng

OpenTelemetry SDK trong ứng dụng Java/Spring Boot có thể nhận cấu hình từ nhiều nguồn: giá trị mặc định của SDK, biến môi trường, thuộc tính JVM, cấu hình do Spring Boot cung cấp hoặc mã Java tự khởi tạo SDK. Nếu nhiều nguồn cùng đặt một thuộc tính, giá trị cuối cùng phụ thuộc vào cơ chế khởi tạo đang được dùng và quy tắc ưu tiên của từng loại cấu hình. Vì vậy, đọc một file cấu hình hoặc nhìn thấy một biến môi trường chưa đủ để kết luận ứng dụng đang áp dụng giá trị nào.

Khi vận hành, điều quan trọng là xác định được **effective configuration**: cấu hình thực sự được SDK hoặc Java Agent sử dụng sau khi đọc các nguồn, áp dụng giá trị mặc định và giải quyết các quy tắc ưu tiên. Bài này trình bày thứ tự ưu tiên của OpenTelemetry Java autoconfigure, các quy tắc riêng của exporter và Resource, cách Spring Boot tham gia, cũng như cách kiểm tra giá trị runtime khi cấu hình bị ghi đè.

## Những nguồn có thể cung cấp cấu hình

Trong ứng dụng Java/Spring Boot, các nguồn thường gặp gồm:

| Nguồn | Ví dụ | Vai trò |
|---|---|---|
| Giá trị mặc định | Sampler mặc định, batch processor mặc định, cấu hình exporter mặc định của integration | Được dùng khi không có giá trị cấu hình khác phù hợp |
| Biến môi trường | OTEL_SERVICE_NAME, OTEL_EXPORTER_OTLP_ENDPOINT | Cung cấp cấu hình từ container, Kubernetes, VM hoặc môi trường triển khai |
| JVM system properties | -Dotel.service.name, -Dotel.traces.sampler | Truyền cấu hình khi khởi chạy tiến trình Java |
| Spring Boot configuration | application.yml, application.properties, command-line arguments | Cung cấp cấu hình ứng dụng; chỉ ảnh hưởng OpenTelemetry nếu starter hoặc mã tích hợp có đọc và ánh xạ các property đó |
| Cấu hình bằng Java code | SdkTracerProvider.builder(), SdkMeterProvider.builder() | Ứng dụng tự tạo và kiểm soát provider, sampler, processor, exporter hoặc Resource |
| Cấu hình của Java Agent | Biến môi trường và system properties mà agent hỗ trợ | Agent khởi tạo SDK và instrumentation trước khi ứng dụng chạy |
| Cấu hình Collector | Receiver, processor, exporter, routing, sampling | Xử lý telemetry sau khi ứng dụng đã xuất dữ liệu; không trực tiếp ghi đè cấu hình SDK trong tiến trình ứng dụng |

Không phải mọi nguồn đều tham gia vào cùng một cơ chế. OpenTelemetry Java autoconfigure đọc các thuộc tính OpenTelemetry; Spring Boot có hệ thống property source riêng; Java Agent tự khởi tạo SDK; còn mã Java có thể tự xây dựng một SDK độc lập. Trước khi so sánh giá trị, cần xác định thành phần nào đang sở hữu SDK mà ứng dụng thực sự sử dụng.

## Thứ tự ưu tiên trong OpenTelemetry Java autoconfigure

Khi dùng OpenTelemetry Java SDK autoconfigure hoặc cơ chế cấu hình của Java Agent dựa trên autoconfigure, quy tắc phổ biến của các thuộc tính cấu hình là:

1. **JVM system properties** có độ ưu tiên cao hơn biến môi trường tương ứng.
2. **Environment variables** được dùng nếu không có system property tương ứng.
3. **Giá trị mặc định** được dùng khi cả hai nguồn trên đều không cung cấp giá trị phù hợp.

Ví dụ, hai cách biểu diễn cùng một thuộc tính:

| Loại | Tên thuộc tính | Ví dụ giá trị |
|---|---|---|
| Environment variable | OTEL_SERVICE_NAME | orders-api |
| JVM system property | otel.service.name | checkout-canary |

Nếu cả hai được đọc bởi cùng một phiên bản Java autoconfigure, system property otel.service.name sẽ thắng và service name thực tế là checkout-canary. Nếu bỏ system property, giá trị orders-api từ biến môi trường sẽ được dùng. Nếu cả hai đều không có, SDK hoặc integration áp dụng giá trị mặc định tương ứng.

Có thể truyền system property trực tiếp khi chạy Java:

~~~bash
java -Dotel.service.name=checkout-canary -jar app.jar
~~~

Hoặc truyền biến môi trường từ shell/container:

~~~bash
OTEL_SERVICE_NAME=orders-api
java -jar app.jar
~~~

Trong Kubernetes, biến môi trường thường được khai báo ở Deployment hoặc được nạp từ ConfigMap/Secret. System properties thường được đưa vào JVM arguments thông qua JAVA_TOOL_OPTIONS hoặc tham số khởi chạy. Cần kiểm tra cấu hình của đúng container và tiến trình Java đang chạy; giá trị ở máy phát triển không chứng minh giá trị trong pod production.

Quy tắc trên áp dụng cho cùng một thuộc tính khi cơ chế autoconfigure đọc các nguồn đó. Không nên suy rộng nó thành một thứ tự duy nhất cho mọi hệ thống cấu hình, mọi Spring bean hoặc mọi đoạn mã Java tự tạo SDK.

## Quy tắc ưu tiên riêng của thuộc tính

Ngoài thứ tự giữa system properties và environment variables, một số nhóm thuộc tính có quy tắc cụ thể để giải quyết cấu hình tổng quát và cấu hình chuyên biệt.

### Endpoint chung và endpoint theo tín hiệu

OTLP hỗ trợ cấu hình endpoint chung cho nhiều tín hiệu và endpoint riêng cho từng tín hiệu. Endpoint riêng có độ ưu tiên cao hơn endpoint chung đối với tín hiệu đó.

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Trong ví dụ, traces được gửi đến trace-gateway; các tín hiệu khác dùng endpoint chung nếu exporter tương ứng được bật và endpoint đó được hỗ trợ. Cần kiểm tra endpoint riêng theo đúng tín hiệu và giao thức đang dùng. Với OTLP/HTTP, endpoint chung thường là URL gốc để SDK thêm đường dẫn theo tín hiệu; endpoint riêng của tín hiệu thường phải chứa đường dẫn đầy đủ theo đặc tả exporter.

Quy tắc tương tự có thể áp dụng cho headers, timeout và protocol khi cấu hình chung và cấu hình riêng theo tín hiệu cùng tồn tại. Hãy kiểm tra tên thuộc tính chính xác của phiên bản SDK/Agent vì mỗi tín hiệu có biến môi trường và system property tương ứng.

### Service name và Resource attributes

Service name có thể được khai báo bằng OTEL_SERVICE_NAME, trong khi Resource attributes có thể được khai báo bằng OTEL_RESOURCE_ATTRIBUTES. Nếu cả hai cùng cung cấp service.name, OTEL_SERVICE_NAME có ưu tiên cao hơn service.name nằm trong OTEL_RESOURCE_ATTRIBUTES.

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.name=legacy-name,service.namespace=commerce,deployment.environment.name=production
~~~

Resource hiệu lực sẽ dùng service.name là orders-api, đồng thời giữ các thuộc tính Resource khác như service.namespace và deployment.environment.name nếu chúng hợp lệ. Điều này giúp service name có một cấu hình chuyên biệt, tránh bị một chuỗi Resource attributes tổng quát vô tình thay thế.

Khi system property otel.service.name được đặt, nó tiếp tục tham gia vào thứ tự ưu tiên system property so với environment variable. Vì vậy, cần xem cả system properties lẫn biến môi trường khi điều tra một service name không đúng mong đợi.

### Sampler và tham số sampler

Sampler có thể được cấu hình bằng thuộc tính chọn loại sampler và thuộc tính tham số của sampler:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Nếu có system properties tương ứng, ví dụ otel.traces.sampler.arg, chúng có thể ghi đè biến môi trường theo quy tắc autoconfigure. Giá trị sampler argument phải hợp lệ với sampler được chọn. Ví dụ tỷ lệ 0.10 có ý nghĩa với sampler hỗ trợ tỷ lệ; nó không phải một tham số chung có cùng ý nghĩa cho mọi sampler.

## Spring Boot configuration không tự động đồng nghĩa với OpenTelemetry configuration

Spring Boot có hệ thống externalized configuration và thứ tự ưu tiên riêng giữa command-line arguments, system properties, environment variables, file cấu hình và các property source khác. Tuy nhiên, một giá trị nằm trong application.yml chỉ ảnh hưởng đến OpenTelemetry khi thành phần tích hợp thực sự đọc hoặc bind thuộc tính đó.

Ví dụ:

~~~properties
otel.service.name=orders-api
otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
~~~

Đoạn application.properties trên minh họa tên property theo dạng phẳng. Việc nó có hiệu lực phụ thuộc vào phiên bản OpenTelemetry Spring Boot starter, cơ chế binding của integration và cách ứng dụng khởi tạo SDK. Không nên giả định rằng mọi phiên bản Java Agent hoặc SDK autoconfigure đều tự đọc application.properties.

Phân biệt các trường hợp:

- **Spring Boot starter:** có thể tích hợp OpenTelemetry vào ApplicationContext và cung cấp property binding/auto-configuration theo phiên bản starter. Dùng đúng tên property mà starter công bố.
- **Java Agent:** agent thường khởi tạo SDK trước khi Spring ApplicationContext được tạo. Cấu hình agent đọc các nguồn mà agent hỗ trợ, chẳng hạn system properties và environment variables; không mặc định đợi application.yml của Spring Boot.
- **SDK tự khởi tạo bằng Java:** mã ứng dụng tạo provider và gắn sampler/exporter/Resource trực tiếp. Các giá trị trong application.yml chỉ có hiệu lực nếu ứng dụng bind chúng rồi truyền vào builder hoặc autoconfigure.
- **Micrometer/Actuator:** cấu hình metrics exporter của Spring Boot Actuator là một cơ chế riêng. Nó không tự động trở thành cấu hình OpenTelemetry SDK chỉ vì cùng xuất metrics.

Nếu nhiều cơ chế cùng khởi tạo SDK, ứng dụng có thể có nhiều provider hoặc hai luồng telemetry trùng nhau. Hãy xác định một thành phần sở hữu SDK chính, rồi để Spring bean, Java Agent hoặc mã ứng dụng sử dụng đúng provider đó theo thiết kế.

## Cấu hình bằng Java code và giá trị autoconfigure

Khi ứng dụng tự xây dựng SDK bằng builder, giá trị truyền trực tiếp vào builder là cấu hình của provider được tạo từ builder đó. Thứ tự ưu tiên system property/environment/default của autoconfigure không tự động áp dụng cho một builder không đọc các thuộc tính này.

Ví dụ:

~~~java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.25)))
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();
~~~

Trong ví dụ, sampler được cấu hình trực tiếp là parent-based với tỷ lệ 0.25. Nếu ứng dụng muốn các giá trị trong environment variables hoặc system properties điều khiển sampler, cần dùng cơ chế autoconfigure hoặc tự đọc và ánh xạ cấu hình vào builder. Không nên nghĩ rằng chỉ cần đặt OTEL_TRACES_SAMPLER_ARG là mọi SDK được tạo thủ công sẽ tự thay đổi.

Tương tự, nếu Spring Boot tạo bean SDK từ property binding, giá trị thực tế phụ thuộc property source và thứ tự binding của Spring Boot cùng logic của bean. Hãy kiểm tra bean được tạo và các customizer đã áp dụng, thay vì suy luận từ thứ tự OpenTelemetry autoconfigure.

## Ví dụ xác định giá trị hiệu lực

Giả sử một container chạy ứng dụng checkout-service có cấu hình:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.name=legacy-name,service.namespace=commerce
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4317
~~~

JVM lại được khởi chạy với:

~~~bash
-Dotel.service.name=checkout-canary
-Dotel.traces.sampler.arg=0.25
~~~

Nếu ứng dụng dùng cùng một Java autoconfigure pipeline và các thuộc tính trên được hỗ trợ, có thể xác định kết quả như sau:

| Thuộc tính | Giá trị từ environment | Giá trị system property | Giá trị được áp dụng |
|---|---|---|---|
| service.name | orders-api | checkout-canary | checkout-canary |
| service.namespace | commerce | Không đặt | commerce |
| traces.sampler | parentbased_traceidratio | Không đặt | parentbased_traceidratio |
| traces.sampler.arg | 0.10 | 0.25 | 0.25 |
| OTLP endpoint chung | otel-collector:4317 | Không đặt | otel-collector:4317 cho tín hiệu không có endpoint riêng |
| Traces endpoint | trace-gateway:4317 | Không đặt | trace-gateway:4317 |

Ví dụ này giả định exporter OTLP và sampler tương ứng được bật, endpoint có thể truy cập và không có cấu hình bằng code hoặc integration khác tạo một SDK riêng. Giá trị hiệu lực trong ứng dụng thực tế cần được xác minh bằng runtime, không chỉ dựa trên bảng tính từ file cấu hình.

## Cách kiểm tra cấu hình thực tế trong Java/Spring Boot

Khi giá trị telemetry không như mong đợi, kiểm tra theo thứ tự:

1. **Xác định SDK owner.** Ứng dụng dùng Java Agent, Spring Boot starter, SDK autoconfigure hay builder tự tạo? Xác định provider mà instrumentation thực sự gọi.
2. **Kiểm tra tiến trình đang chạy.** Xem command line của JVM, JAVA_TOOL_OPTIONS, biến môi trường trong đúng container/pod và profile Spring Boot đang kích hoạt.
3. **Tìm các thuộc tính trùng tên.** So sánh system properties với environment variables; tìm các cấu hình theo tín hiệu có thể ghi đè thuộc tính chung.
4. **Kiểm tra Resource.** Xác minh service.name, service.namespace, service.version và deployment environment trong telemetry thực tế.
5. **Kiểm tra sampler và exporter.** Xác minh sampler đã chọn, tỷ lệ, endpoint, protocol, headers, timeout và tín hiệu được bật.
6. **Quan sát dữ liệu ở Collector/backend.** Kiểm tra resource attributes, span attributes, tỷ lệ trace được giữ lại, lỗi export và backend nhận dữ liệu từ đúng service.
7. **Đối chiếu phiên bản.** Một thuộc tính có thể chưa được hỗ trợ hoặc có tên/ý nghĩa khác ở phiên bản Java Agent, SDK hay starter đang dùng.

Có thể bật log chẩn đoán của Java Agent trong môi trường thử nghiệm nếu cần biết quá trình khởi tạo. Không nên bật log debug rộng trong production nếu chưa đánh giá dung lượng và khả năng lộ thông tin nhạy cảm. Cũng không nên in toàn bộ system properties hoặc environment variables vào log, vì chúng có thể chứa mật khẩu, token hoặc thông tin kết nối.

Một cách kiểm chứng đáng tin cậy là phát một request thử nghiệm, sau đó xem Resource và spans được backend nhận. Kiểm tra cả trace sampling và exporter endpoint để phân biệt trường hợp SDK áp dụng cấu hình sai với trường hợp dữ liệu đã được tạo đúng nhưng bị Collector hoặc backend loại bỏ.

## Các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Service name khác biến môi trường | System property ghi đè, service name chuyên biệt ghi đè thuộc tính trong Resource attributes, hoặc một SDK khác đang phát dữ liệu | Kiểm tra -Dotel.service.name, OTEL_SERVICE_NAME và provider thực tế |
| Thay đổi application.yml nhưng telemetry không đổi | Java Agent không đọc file Spring config; starter không bind property đó; SDK được tạo bằng builder riêng | Kiểm tra integration và đường đi cấu hình của SDK owner |
| Traces gửi sai endpoint | Endpoint theo tín hiệu ghi đè endpoint chung hoặc JVM system property đang được đặt | Kiểm tra OTEL_EXPORTER_OTLP_TRACES_ENDPOINT và otel.exporter.otlp.traces.endpoint |
| Sampling không đúng tỷ lệ mong muốn | System property ghi đè sampler argument, sampler không hỗ trợ argument đó, hoặc trace cha quyết định sampling | Kiểm tra sampler, sampler argument và cờ sampled trong context |
| Một số dịch vụ dùng cấu hình khác nhau | ConfigMap, Secret, JVM args, image hoặc phiên bản agent không đồng nhất | So sánh cấu hình triển khai và runtime theo từng workload |
| Thấy dữ liệu ở log ứng dụng nhưng backend không có | Exporter chưa được bật, endpoint sai, Collector từ chối hoặc backend ingest lỗi | Kiểm tra exporter, Collector receiver/pipeline/exporter và backend |

## Quy trình thay đổi cấu hình an toàn

Khi thay đổi giá trị cấu hình, nên thực hiện theo các bước:

1. Ghi lại giá trị hiện tại và nguồn cung cấp của từng thuộc tính quan trọng.
2. Xác định một nguồn cấu hình chính cho mỗi thuộc tính, tránh đặt cùng giá trị ở nhiều lớp nếu không cần.
3. Chọn phạm vi thay đổi: một service, một môi trường hoặc toàn bộ workload.
4. Thay đổi một nhóm thuộc tính liên quan và triển khai canary.
5. Xác minh effective configuration bằng Resource, telemetry mẫu, log khởi tạo hoặc cơ chế quan sát phù hợp.
6. Kiểm tra Collector và backend để bảo đảm dữ liệu được tiếp nhận như mong đợi.
7. Mở rộng triển khai và gỡ cấu hình cũ gây ghi đè sau khi đã xác nhận.

Đối với thuộc tính nhạy cảm như endpoint có credential, headers xác thực hoặc thông tin Resource có thể nhận diện người dùng, dùng Secret hoặc cơ chế quản lý bí mật của nền tảng. Không đưa secret vào mã nguồn, dashboard công khai hoặc log debug.

## Danh sách kiểm tra khi điều tra effective configuration

- Đã xác định thành phần sở hữu SDK: Java Agent, Spring Boot starter, autoconfigure hay builder thủ công.
- Đã kiểm tra system properties và environment variables của đúng tiến trình.
- Đã áp dụng đúng thứ tự system properties, environment variables và defaults trong autoconfigure.
- Đã kiểm tra các quy tắc riêng như endpoint theo tín hiệu và service.name so với Resource attributes.
- Đã xác minh Spring Boot property thực sự được integration bind và sử dụng.
- Đã kiểm tra sampler, exporter, protocol, endpoint và Resource trong telemetry thực tế.
- Đã kiểm tra Collector/backend khi dữ liệu không xuất hiện hoặc bị biến đổi.
- Đã gỡ các giá trị cũ hoặc cấu hình trùng sau khi thay đổi được xác nhận.
- Không ghi secret hoặc toàn bộ environment vào log chẩn đoán.

Thứ tự ưu tiên cấu hình chỉ có ý nghĩa khi xác định đúng cơ chế tạo SDK. Với OpenTelemetry Java autoconfigure, system properties thường ghi đè environment variables và giá trị mặc định được dùng khi không có cấu hình tương ứng. Các thuộc tính chuyên biệt như endpoint theo tín hiệu và service name có quy tắc riêng. Spring Boot, Java Agent và SDK builder có cách sở hữu và nạp cấu hình khác nhau; do đó, cần xác minh provider cùng dữ liệu telemetry thực tế để biết giá trị cuối cùng đang được áp dụng.
