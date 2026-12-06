# Cấu hình khai báo bằng YAML và mức hỗ trợ theo phiên bản

Một ứng dụng Java/Spring Boot có thể nhận cấu hình OpenTelemetry từ biến môi trường, Java system properties, mã khởi tạo SDK hoặc một tệp YAML khai báo. YAML giúp gom cấu hình Resource, propagator, sampler, processor, metric reader và exporter vào một tài liệu có cấu trúc. Nhờ vậy, nhóm vận hành có thể xem xét và quản lý cấu hình telemetry cùng với cấu hình triển khai.

Tuy nhiên, không phải mọi bản OpenTelemetry Java SDK, Java agent hoặc Spring Boot integration đều đọc cùng một định dạng YAML. Cần phân biệt **định dạng cấu hình khai báo**, **phiên bản schema của tệp** và **mức hỗ trợ của implementation đang chạy**. Một tệp YAML đúng cú pháp vẫn có thể không được SDK nhận diện, hoặc chứa component mà bản phân phối hiện tại chưa hỗ trợ.

## 1. Các cách cấu hình OpenTelemetry

Có ba cách thường gặp để cấu hình SDK:

| Cách cấu hình | Đặc điểm | Khi phù hợp |
|---|---|---|
| Biến môi trường và system properties | Các khóa đơn giản, thuận tiện khi triển khai container và JVM | Cấu hình ít, thay đổi theo môi trường |
| Khởi tạo bằng Java API | Kiểm soát chi tiết provider, processor, reader, sampler và exporter | Ứng dụng cần logic khởi tạo riêng hoặc tích hợp sâu |
| Tệp khai báo YAML | Gom nhiều thành phần vào một cấu trúc có thể review và quản lý phiên bản | Hệ thống muốn chuẩn hóa cấu hình giữa các ứng dụng và môi trường |

Các cách này có thể cùng xuất hiện trong một hệ thống, nhưng không nên để nhiều nguồn cùng sở hữu một thuộc tính mà không có quy tắc ưu tiên. Ví dụ, nếu service.name được khai báo trong YAML, biến môi trường và mã Java, cần xác định rõ nguồn nào là nguồn chuẩn và xác minh giá trị cuối cùng trong telemetry.

### 1.1. YAML khai báo khác với application.yml của Spring Boot

Spring Boot hỗ trợ application.yml để cấu hình bean và thuộc tính của ứng dụng. OpenTelemetry Declarative Configuration là một schema riêng mô tả các thành phần của OTel SDK. Hai định dạng cùng dùng YAML nhưng không có nghĩa SDK tự động đọc mọi khóa trong application.yml.

Có thể lưu tệp cấu hình OTel riêng, ví dụ otel-sdk.yaml, rồi chỉ định đường dẫn bằng cơ chế mà Java SDK hoặc Java agent đang hỗ trợ. Với implementation hỗ trợ biến chuẩn OTEL_CONFIG_FILE, có thể đặt biến này trỏ đến tệp YAML. Nếu bản SDK hoặc agent đang dùng chưa hỗ trợ cơ chế này, việc đặt biến không tự làm cho cấu hình được nạp.

Không nên chép nguyên cấu trúc khai báo OTel vào application.yml rồi giả định Java agent sẽ hiểu. Nếu muốn quản lý qua Spring configuration, cần một integration hoặc đoạn mã rõ ràng đọc thuộc tính Spring và khởi tạo SDK tương ứng.

### 1.2. YAML không thay thế việc quản lý SDK lifecycle

Tệp YAML mô tả SDK nên được khởi tạo như thế nào. Ứng dụng vẫn cần có một thành phần chịu trách nhiệm vòng đời provider, exporter và worker nền. Khi SDK do Java agent hoặc starter sở hữu, hãy để integration đó khởi tạo và dừng SDK. Khi ứng dụng tự cấu hình SDK bằng Java API, ứng dụng phải quản lý shutdown tương ứng.

Không nên vừa nạp cấu hình YAML để tạo một SDK, vừa khởi tạo một SDK độc lập trong code mà không có mục đích cụ thể. Hai pipeline có thể tạo telemetry trùng lặp, dùng Resource khác nhau hoặc áp dụng sampler và exporter không đồng nhất.

## 2. Cấu trúc cơ bản của tệp cấu hình khai báo

Tệp khai báo theo OpenTelemetry Declarative Configuration có trường nhận diện định dạng và các phần mô tả cấu hình cho Resource, propagator và provider của từng tín hiệu. Ví dụ dưới đây minh họa một cấu hình có Resource, W3C propagator, sampler cho traces, exporter OTLP, metric reader và log processor.

~~~yaml
file_format: "1.0"

resource:
  attributes:
    - name: service.name
      value: checkout-service
    - name: service.namespace
      value: commerce
    - name: service.version
      value: "1.8.0"
    - name: deployment.environment.name
      value: production

propagator:
  composite:
    - tracecontext
    - baggage

tracer_provider:
  sampler:
    parent_based:
      root:
        trace_id_ratio_based:
          ratio: 0.10
  processors:
    - batch:
        exporter:
          otlp:
            protocol: grpc
            endpoint: http://otel-collector:4317

meter_provider:
  readers:
    - periodic:
        interval: 60000
        exporter:
          otlp:
            protocol: grpc
            endpoint: http://otel-collector:4317

logger_provider:
  processors:
    - batch:
        exporter:
          otlp:
            protocol: http/protobuf
            endpoint: http://otel-collector:4318
~~~

Đây là cấu hình minh họa theo cấu trúc declarative; cần xác nhận schema và các component được hỗ trợ bởi phiên bản implementation đang triển khai trước khi dùng trong production. Một số bản SDK có thể chưa hỗ trợ toàn bộ phần logs, detector hoặc exporter được mô tả trong schema.

### 2.1. Trường file_format

file_format xác định phiên bản định dạng cấu hình mà tệp tuân theo. Đây là phiên bản schema của tệp, không phải phiên bản Java SDK, Java agent hay Spring Boot.

Ví dụ file_format: "1.0" cho biết tài liệu sử dụng phiên bản định dạng 1.0. Implementation phải hiểu phiên bản schema đó và các trường được khai báo. Không nên tự nâng số file_format chỉ để làm mất cảnh báo parser; phải kiểm tra tài liệu schema tương ứng và khả năng hỗ trợ của SDK.

Có hai trục phiên bản cần theo dõi:

- **Schema version:** định nghĩa cấu trúc YAML và ý nghĩa của các trường.
- **Implementation version:** phiên bản Java SDK, agent hoặc integration có khả năng đọc schema và khởi tạo component.

Schema mới có thể bổ sung trường hoặc component mà implementation cũ chưa hiểu. Ngược lại, implementation mới vẫn có thể giữ hỗ trợ các schema cũ theo chính sách tương thích của nó.

### 2.2. Resource attributes

Phần resource khai báo thông tin nhận diện nguồn tạo telemetry, chẳng hạn tên dịch vụ, namespace, version và môi trường. Các thuộc tính này được dùng chung để nhóm traces, metrics và logs.

Nên dùng một quy ước thống nhất cho các giá trị:

- service.name giống nhau giữa các replica của cùng một dịch vụ.
- service.version phản ánh đúng bản phát hành đang chạy.
- deployment.environment.name phân biệt rõ development, staging và production.
- service.instance.id được cấp riêng cho từng instance nếu cần phân biệt replica.

Không đặt request ID, user ID hoặc order ID vào Resource vì các giá trị này thay đổi theo từng thao tác. Những dữ liệu đó thuộc span hoặc log attributes nếu có lý do thu thập và đã kiểm soát cardinality, quyền riêng tư.

### 2.3. Propagator

Phần propagator xác định cách truyền context qua ranh giới dịch vụ. Ví dụ kết hợp tracecontext và baggage để dùng W3C Trace Context và W3C Baggage.

Propagator cần thống nhất giữa các dịch vụ giao tiếp với nhau. Nếu một service chỉ trích xuất định dạng context khác với service gửi, trace có thể bị tách rời. Baggage có thể được truyền xuyên dịch vụ nên không đưa token, mật khẩu, dữ liệu cá nhân hoặc bí mật vào đó.

### 2.4. Tracer provider và sampler

Phần tracer_provider cấu hình sampler và các span processor. Ví dụ dùng parent-based sampler với tỷ lệ 10% cho trace root. Các span con kế thừa quyết định từ parent theo quy tắc của sampler.

ratio: 0.10 là tỷ lệ minh họa. Trong thực tế, cần cân nhắc lưu lượng, yêu cầu điều tra và ngân sách lưu trữ. Nếu dùng tail sampling tại Collector, cần thiết kế việc định tuyến span cùng Trace ID đến đúng Collector để giữ đủ dữ liệu cho một trace.

Processor batch gom span trước khi exporter gửi OTLP. Đây là lựa chọn thường dùng cho ứng dụng phục vụ request liên tục vì giảm số lần export. Với tác vụ chạy ngắn, cần chú ý flush hoặc shutdown để dữ liệu còn trong queue được xử lý.

### 2.5. Meter provider và reader

Phần meter_provider mô tả cách SDK thu thập và xuất metric. Periodic reader đọc dữ liệu theo chu kỳ rồi gửi đến exporter. Trong ví dụ, interval: 60000 biểu thị chu kỳ 60.000 mili giây nếu implementation áp dụng đơn vị mili giây theo schema.

Chu kỳ quá ngắn làm tăng số lần export và tải lên Collector; chu kỳ quá dài làm dashboard cập nhật chậm. Hãy chọn chu kỳ theo mục đích quan sát, lượng metric và giới hạn của backend.

### 2.6. Logger provider

Phần logger_provider mô tả pipeline Logs SDK, ví dụ batch processor và OTLP exporter qua HTTP/protobuf. Chỉ khai báo phần này không bảo đảm mọi log SLF4J hoặc Logback trong ứng dụng sẽ tự động trở thành OTel log record. Cần có logging bridge, appender hoặc cơ chế instrumentation phù hợp để chuyển log của framework vào Logs SDK.

Nếu ứng dụng chỉ xuất logs qua stdout và một agent thu thập log riêng, có thể chưa cần cấu hình OTLP logs trong SDK. Hãy chọn một đường thu thập rõ ràng để tránh gửi cùng một bản ghi qua nhiều pipeline.

## 3. Chỉ định tệp YAML khi chạy Java

Khi Java SDK hoặc Java agent hỗ trợ Declarative Configuration, đường dẫn tệp có thể được cung cấp bằng biến môi trường chuẩn OTEL_CONFIG_FILE.

Ví dụ trên Linux:

~~~bash
export OTEL_CONFIG_FILE=/etc/otel/otel-sdk.yaml
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Ví dụ cấu hình trong container:

~~~yaml
services:
  checkout:
    image: example/checkout:1.8.0
    environment:
      OTEL_CONFIG_FILE: /etc/otel/otel-sdk.yaml
    volumes:
      - ./otel-sdk.yaml:/etc/otel/otel-sdk.yaml:ro
~~~

Đoạn container trên chỉ minh họa cách mount tệp cấu hình. Cần bảo đảm đường dẫn tồn tại bên trong container, process có quyền đọc và Java agent/SDK thực sự hỗ trợ cơ chế nạp tệp ở phiên bản đang chạy.

Nếu implementation không hỗ trợ OTEL_CONFIG_FILE, hãy dùng cơ chế cấu hình mà phiên bản đó cung cấp, thường là biến môi trường, Java system properties hoặc Java API. Không nên giả định một biến không được hỗ trợ sẽ tự động chuyển thành các thuộc tính tương đương.

## 4. Mức hỗ trợ theo phiên bản

Khả năng đọc YAML phụ thuộc implementation và phiên bản. Không thể suy ra mức hỗ trợ chỉ từ việc ứng dụng dùng Java, Spring Boot hay một phiên bản OpenTelemetry API cụ thể.

Có thể đánh giá theo các lớp sau:

| Thành phần | Điều cần xác minh |
|---|---|
| OpenTelemetry API | API dùng trong code; bản thân API không đồng nghĩa có YAML parser |
| OpenTelemetry SDK | Có module hoặc cơ chế nạp declarative config hay không |
| SDK autoconfigure | Có nhận đường dẫn tệp và chuyển cấu hình thành provider hay không |
| Java agent | Phiên bản agent có hỗ trợ file config và các trường cần dùng hay không |
| Spring Boot starter | Có tích hợp schema declarative hay chỉ hỗ trợ property riêng của starter |
| Exporter | Artifact và protocol cần thiết có trong classpath hoặc bản phân phối không |
| Resource detector | Detector có được đóng gói, bật và cấp quyền truy cập phù hợp không |

### 4.1. Bản SDK hoặc agent chưa hỗ trợ YAML khai báo

Một bản cũ có thể chỉ hỗ trợ các cấu hình quen thuộc như OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES, OTEL_EXPORTER_OTLP_ENDPOINT, Java system properties hoặc autoconfiguration bằng Java. Khi đó, tệp YAML declarative không được nạp theo schema mới.

Cách xử lý:

1. Xác nhận phiên bản SDK, agent và autoconfigure artifact thực sự chạy.
2. Đọc tài liệu cấu hình đúng phiên bản đó.
3. Dùng biến môi trường hoặc system properties đã được hỗ trợ, hoặc cấu hình bằng Java API.
4. Nếu cần YAML, lập kế hoạch nâng cấp implementation lên bản có hỗ trợ schema phù hợp.
5. Kiểm thử lại sampler, exporter, Resource và propagator sau nâng cấp.

Không nên tự viết một parser YAML rồi ánh xạ một phần trường vào SDK nếu chưa có thiết kế rõ ràng. Một parser riêng dễ tạo hành vi khác với schema chuẩn và khó tương thích khi nâng cấp.

### 4.2. Bản implementation có hỗ trợ declarative configuration

Khi Java SDK hoặc agent có hỗ trợ file config, cần kiểm tra các trường cụ thể mà implementation đã triển khai. Có thể schema định nghĩa nhiều component hơn số component được đóng gói trong bản Java đang dùng.

Ví dụ, parser có thể đọc cấu trúc tracer_provider, nhưng bản phân phối không chứa OTLP exporter tương ứng; hoặc phần logs chưa được hỗ trợ trong bản hiện tại. Cấu hình hợp lệ về cú pháp vẫn có thể thất bại khi khởi tạo do thiếu component.

Hãy kiểm tra log khởi động để tìm thông báo về file không đọc được, schema version không được hỗ trợ, trường không nhận diện hoặc component không có trên classpath. Sau đó kiểm tra dữ liệu xuất thực tế, vì khởi động thành công chưa chứng minh cả ba tín hiệu đều hoạt động.

### 4.3. Khi nâng cấp schema hoặc SDK

Khi thay đổi file_format, Java agent, SDK hoặc exporter, cần thực hiện thay đổi theo từng bước:

- Đọc ghi chú phát hành của đúng artifact và schema.
- Kiểm tra các trường đã dùng có còn được hỗ trợ và giữ nguyên ý nghĩa không.
- Kiểm tra tên component, protocol và đơn vị thời gian.
- Chạy thử với cấu hình ở môi trường staging.
- So sánh Resource, sampler, metric reader và dữ liệu export trước/sau nâng cấp.
- Chỉ đưa vào production sau khi xác nhận hành vi.

Không nâng cấp riêng một artifact OpenTelemetry Java nếu các module liên quan đang dùng phiên bản không tương thích. Dùng BOM hoặc cơ chế quản lý dependency phù hợp để đồng bộ API, SDK, autoconfigure và exporter theo hướng dẫn của bản phát hành.

## 5. Kết hợp YAML với biến môi trường và system properties

Một cấu hình khai báo thường được quản lý cùng cấu hình triển khai. Tuy nhiên, khi cùng một thuộc tính xuất hiện ở nhiều nguồn, phải biết implementation chọn giá trị nào.

Ví dụ, service.name có thể xuất hiện trong YAML và OTEL_SERVICE_NAME; endpoint có thể xuất hiện trong YAML và OTEL_EXPORTER_OTLP_ENDPOINT. Thứ tự ưu tiên giữa tệp và các nguồn cấu hình khác phụ thuộc implementation và phiên bản. Không nên tự giả định rằng biến môi trường luôn thắng hoặc YAML luôn thắng.

Một quy trình an toàn:

1. Chọn một nguồn chuẩn cho mỗi nhóm thuộc tính.
2. Hạn chế khai báo lặp lại cùng khóa ở nhiều nguồn.
3. Nếu cần override theo môi trường, ghi rõ cơ chế override được implementation hỗ trợ.
4. Kiểm tra giá trị Resource và exporter thực tế sau khi khởi động.
5. Ghi nhận cấu hình có hiệu lực cùng phiên bản agent/SDK trong tài liệu vận hành.

Có thể giữ thông tin không nhạy cảm như service name, version, protocol và endpoint trong YAML. Credential, token hoặc private key cần lấy từ secret store hoặc cơ chế bảo mật của nền tảng. Không commit bí mật vào tệp cấu hình được quản lý trong Git.

## 6. Tách cấu hình theo môi trường

Một nhóm dịch vụ có thể dùng cùng cấu trúc cấu hình nhưng khác giá trị môi trường, endpoint và sampling. Có thể quản lý một tệp nền rồi tạo tệp riêng cho từng môi trường, hoặc dùng cơ chế cấu hình mà implementation hỗ trợ.

Ví dụ các khác biệt thường gặp:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| service.name | checkout-service | checkout-service | checkout-service |
| deployment.environment.name | development | staging | production |
| OTLP endpoint | Collector local | Collector staging | Collector production |
| Trace sampling | Cao để thử nghiệm | Theo tải kiểm thử | Theo ngân sách và yêu cầu vận hành |
| Log verbosity | Có thể chi tiết hơn | Có kiểm soát | Theo chính sách production |

Tên service nên giữ ổn định giữa các môi trường; môi trường được thể hiện bằng Resource attribute riêng. Không tạo các tên service khác nhau chỉ để phân biệt staging và production nếu backend hỗ trợ lọc theo environment.

Nếu phải duy trì nhiều file YAML, hãy giữ cùng schema version và cùng quy ước thuộc tính. Dùng review để phát hiện trường bị thiếu, endpoint trỏ nhầm môi trường hoặc tỷ lệ sampling không phù hợp.

## 7. Kiểm tra tệp YAML trước khi triển khai

Trước khi chạy ứng dụng, cần kiểm tra cả cú pháp YAML lẫn khả năng hiểu schema:

1. **Cú pháp:** thụt lề nhất quán, dấu hai chấm và dấu nháy hợp lệ, không trộn tab và space.
2. **Schema version:** file_format có được implementation hỗ trợ.
3. **Trường cấu hình:** tên trường và kiểu dữ liệu đúng schema.
4. **Component:** sampler, processor, reader, detector và exporter có được hỗ trợ.
5. **Đường dẫn:** tệp được mount hoặc đặt tại đường dẫn process có thể đọc.
6. **Endpoint:** host, port, protocol và TLS khớp với Collector.
7. **Giá trị:** tỷ lệ sampling nằm trong miền hợp lệ; chu kỳ và timeout có đơn vị đúng.
8. **Bảo mật:** không chứa credential hoặc dữ liệu bí mật.

YAML parser chỉ kiểm tra cú pháp không đủ để chứng minh tệp hợp lệ theo OpenTelemetry schema. Nếu implementation cung cấp validator hoặc startup validation, hãy dùng nó. Nếu không, chạy thử trong môi trường cô lập và kiểm tra log khởi động.

### 7.1. Xác minh dữ liệu sau khi nạp cấu hình

Sau khi ứng dụng khởi động, kiểm tra theo từng tín hiệu:

- **Traces:** xác nhận có span từ request thử nghiệm, đúng service name và sampler hoạt động như mong đợi.
- **Metrics:** xác nhận metric được export theo chu kỳ và Resource đúng.
- **Logs:** xác nhận logging bridge hoặc appender thực sự gửi log đến pipeline đã chọn.
- **Propagation:** gửi request qua hai service và xác nhận chúng cùng trace.
- **Collector:** kiểm tra receiver đã nhận, processor không loại bỏ nhầm và exporter chuyển tiếp thành công.

Nếu một tín hiệu không xuất hiện, kiểm tra từ ứng dụng đến Collector rồi backend. Không kết luận YAML hoạt động đầy đủ chỉ vì ứng dụng không báo lỗi khi khởi động.

## 8. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| YAML không có tác dụng | SDK/agent không hỗ trợ file config hoặc không đọc đúng đường dẫn | Kiểm tra phiên bản và cơ chế nạp file |
| Parser báo schema không hỗ trợ | file_format mới hơn khả năng của implementation | Đối chiếu schema và phiên bản SDK |
| Không tìm thấy exporter | Thiếu artifact hoặc component trong bản phân phối | Kiểm tra dependency và component support |
| Traces có nhưng metrics không có | Meter provider hoặc reader chưa được cấu hình/hỗ trợ | Kiểm tra meter_provider và metric pipeline |
| Logs không xuất hiện | Chưa có bridge/appender đưa log framework vào Logs SDK | Kiểm tra đường thu thập logs |
| Endpoint không đúng | Nhiều nguồn cấu hình cùng khai báo endpoint | Kiểm tra precedence và cấu hình có hiệu lực |
| Resource khác nhau giữa các tín hiệu | Các provider được khởi tạo từ nguồn cấu hình khác nhau | So sánh Resource của từng provider |
| Nâng cấp làm mất một trường | Schema hoặc component thay đổi theo phiên bản | Đọc release notes và kiểm thử tương thích |

## 9. Nguyên tắc quản lý cấu hình

- Dùng YAML declarative khi implementation thực sự hỗ trợ schema và các component cần thiết.
- Phân biệt file_format với phiên bản Java SDK, Java agent và Spring Boot.
- Không coi application.yml là tệp OTel declarative nếu chưa có integration đọc nó.
- Chọn một nguồn chuẩn cho mỗi thuộc tính và ghi rõ quy tắc override.
- Giữ service.name, Resource và propagator nhất quán giữa các tín hiệu và dịch vụ.
- Quản lý exporter, sampler và metric reader theo tải thực tế.
- Không đặt credential hoặc private key trong tệp cấu hình được commit.
- Đồng bộ phiên bản API, SDK, autoconfigure và exporter bằng BOM hoặc dependency management.
- Kiểm thử schema, component và dữ liệu export trước khi nâng cấp production.
- Lưu lại phiên bản schema, SDK, agent và cấu hình có hiệu lực để phục vụ điều tra.

## 10. Checklist triển khai

- [ ] Đã xác nhận Java SDK hoặc Java agent hỗ trợ declarative configuration.
- [ ] file_format nằm trong tập phiên bản schema mà implementation hỗ trợ.
- [ ] Đường dẫn YAML được truyền bằng cơ chế được phiên bản đó hỗ trợ.
- [ ] Resource attributes phản ánh đúng service, version và environment.
- [ ] Propagator tương thích với các dịch vụ giao tiếp.
- [ ] Sampler và span processor đã được cấu hình theo mục tiêu quan sát.
- [ ] Meter provider và periodic reader có chu kỳ phù hợp.
- [ ] Logs pipeline có bridge/appender nếu cần xuất log framework.
- [ ] Exporter và Collector khớp protocol, endpoint và TLS.
- [ ] Không có cấu hình trùng lặp gây override ngoài ý muốn.
- [ ] Đã kiểm tra log khởi động và dữ liệu thực tế của traces, metrics, logs.
- [ ] Đã thử cấu hình trong staging trước khi triển khai production.

## Kết luận

YAML khai báo giúp quản lý cấu hình Resource, propagator, sampler, processor, reader và exporter trong một tài liệu có cấu trúc. Khả năng sử dụng phụ thuộc vào schema version và mức hỗ trợ của từng Java SDK, Java agent hoặc Spring Boot integration. Hãy xác nhận implementation có đọc tệp, hỗ trợ đúng component và áp dụng đúng quy tắc override; sau đó kiểm tra dữ liệu thực tế của cả traces, metrics và logs. Khi quản lý phiên bản và nguồn cấu hình rõ ràng, nhóm phát triển có thể triển khai telemetry nhất quán giữa các môi trường và nâng cấp có kiểm soát.
