# Tránh vòng lặp xử lý, gửi lặp và các nhánh không có nơi nhận

OpenTelemetry Collector tổ chức dữ liệu thành các pipeline theo signal. Mỗi pipeline nhận telemetry từ receiver, xử lý qua processors rồi chuyển đến exporters. Khi cần chia sẻ dữ liệu cho nhiều backend hoặc chuyển kết quả từ signal này sang signal khác, cấu hình có thể tạo thành một đồ thị gồm nhiều pipeline và connector. Nếu không kiểm soát đồ thị này, cùng một record có thể bị gửi nhiều lần, dữ liệu có thể quay lại nhánh đã xử lý, hoặc một connector tạo ra nhánh đầu ra nhưng không có pipeline tiếp nhận.

Với ứng dụng Java/Spring Boot, một OTLP receiver có thể nhận spans, metrics và logs rồi đưa từng signal vào các pipeline tương ứng. Từ đó, traces có thể được gửi đến backend tracing và đồng thời đi qua spanmetrics connector để tạo metrics; logs có thể được phân nhánh đến các đích khác nhau sau khi áp dụng chính sách bảo vệ dữ liệu. Mỗi nhánh cần có mục đích, processor và nơi nhận rõ ràng.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Nối và định tuyến dữ liệu. Nội dung giải thích cách đọc pipeline graph, fan-out/fan-in, connector, cách phát hiện vòng lặp, gửi lặp và nhánh mồ côi, cùng quy trình kiểm chứng topology trước khi triển khai.

## 1. Mô hình dữ liệu đi qua Collector

Một pipeline xử lý một loại signal: traces, metrics hoặc logs. Cấu trúc cơ bản:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Dữ liệu đi theo thứ tự:

1. Receiver nhận dữ liệu từ ứng dụng hoặc nguồn khác.
2. Processor thực hiện biến đổi, lọc, sampling hoặc batching.
3. Exporter gửi dữ liệu đến backend hoặc connector.
4. Nếu exporter là connector, connector có thể chuyển dữ liệu sang một pipeline khác thông qua receiver side của chính connector đó.

~~~mermaid
flowchart LR
    A["Source"] --> B["Receiver"]
    B --> C["Pipeline: signal"]
    C --> D["Processors"]
    D --> E["Exporters"]
    E --> F["Backend"]
~~~

Mỗi component có ID. Pipeline tham chiếu ID đã khai báo trong các section tương ứng. Việc khai báo một receiver hoặc exporter trong YAML chưa đủ để nó tham gia luồng dữ liệu; cần có pipeline sử dụng component đó.

## 2. Đọc pipeline như một đồ thị có hướng

Có thể biểu diễn cấu hình Collector thành đồ thị:

- Node nguồn: ứng dụng, agent, Prometheus target hoặc file.
- Node receiver: điểm đưa dữ liệu vào Collector.
- Node pipeline: chuỗi xử lý của một signal.
- Node connector: cầu nối giữa pipeline.
- Node exporter/backend: điểm nhận cuối.

Mỗi cạnh thể hiện hướng dữ liệu. Pipeline thông thường có hướng từ receiver qua processor đến exporter. Connector tạo cạnh từ pipeline nguồn sang pipeline đích.

~~~mermaid
flowchart TD
    A["OTLP receiver"] --> B["Traces pipeline"]
    B --> C["Batch processor"]
    C --> D["OTLP traces exporter"]
    C --> E["Spanmetrics connector"]
    E --> F["Metrics pipeline"]
    F --> G["Batch processor"]
    G --> H["Metrics backend"]
~~~

Đồ thị dễ vận hành khi mỗi nhánh có thể trả lời ba câu hỏi:

1. Dữ liệu bắt đầu từ receiver nào?
2. Những processor nào tác động lên dữ liệu trên nhánh đó?
3. Dữ liệu kết thúc ở exporter/backend nào, hoặc được connector chuyển đến pipeline nào?

Nếu không xác định được một trong ba điểm, cần kiểm tra xem cấu hình có component chưa được nối hoặc nhánh chưa có nơi nhận hay không.

## 3. Fan-out: một nguồn chia dữ liệu thành nhiều nhánh

Fan-out xảy ra khi cùng dữ liệu được chuyển đến nhiều pipeline hoặc exporter. Đây là hành vi hợp lệ khi có mục đích rõ ràng, ví dụ gửi traces đến backend chính và đồng thời tạo metrics tổng hợp.

### 3.1 Một pipeline có nhiều exporters

Một pipeline có thể tham chiếu nhiều exporter. Mỗi exporter nhận dữ liệu của pipeline đó:

~~~yaml
exporters:
  otlp/primary:
    endpoint: traces-backend:4317
  otlp/archive:
    endpoint: archive-gateway:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/archive]
~~~

Cấu hình trên gửi cùng tập traces đến hai đích. Đây là gửi nhiều đích có chủ đích, không phải load balancing. Mỗi exporter cần được tính dung lượng, timeout, retry và chính sách bảo mật riêng.

Nếu hai exporter khác ID nhưng cùng trỏ đến một backend/tenant, backend có thể nhận record trùng. Kiểm tra endpoint, tenant, routing headers và ingestion path trước khi xem việc có hai exporter là vô hại.

### 3.2 Một receiver được dùng bởi nhiều pipeline

Cùng một receiver có thể được tham chiếu trong nhiều pipeline cùng signal. Khi đó, dữ liệu nhận được được chuyển đến từng pipeline, tạo ra fan-out:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  attributes/privacy:
    actions:
      - key: user.email
        action: delete
  batch:

exporters:
  otlp/secure:
    endpoint: secure-backend:4317
  otlp/archive:
    endpoint: archive-backend:4317

service:
  pipelines:
    traces/secure:
      receivers: [otlp]
      processors: [attributes/privacy, batch]
      exporters: [otlp/secure]
    traces/archive:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/archive]
~~~

Ví dụ minh họa hai nhánh cùng nhận traces nhưng có processor khác nhau. Trong production, nhánh archive cũng phải đáp ứng chính sách bảo vệ dữ liệu; không được giả định dữ liệu thô có thể lưu ở bất kỳ đích nào. Nếu hai nhánh cùng phải che dữ liệu, áp dụng chính sách ở cả hai hoặc đặt processor chung trước khi phân nhánh.

### 3.3 Processor trong các pipeline được tách biệt

Khi một receiver được dùng bởi nhiều pipeline, mỗi pipeline có chuỗi processor của riêng nó. Không giả định processor ở pipeline A tự động chạy trước khi dữ liệu sang pipeline B. Mỗi nhánh cần khai báo rõ các bước bắt buộc.

Vì vậy, khi đọc fan-out, hãy kiểm tra từng nhánh độc lập:
- Có nhận đúng signal không?
- Có sanitize/filter/sampling theo policy không?
- Có batch và giới hạn tài nguyên phù hợp không?
- Có exporter nhận cuối cùng không?

## 4. Fan-in: nhiều nguồn vào một pipeline

Fan-in xảy ra khi một pipeline nhận dữ liệu từ nhiều receiver cùng signal. Ví dụ metrics pipeline có thể nhận metrics qua OTLP push và Prometheus pull:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  prometheus:
    config:
      scrape_configs:
        - job_name: legacy-service
          static_configs:
            - targets: [legacy-service:9464]

processors:
  batch: {}

exporters:
  otlp/metrics:
    endpoint: metrics-backend:4317

service:
  pipelines:
    metrics:
      receivers: [otlp, prometheus]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

Cả hai nguồn được đưa vào cùng metrics pipeline. Điều này không tự động hợp nhất các series có cùng tên thành một giá trị duy nhất. Nếu metric name, Resource và attributes trùng nhau, backend có thể xem chúng là cùng series hoặc gặp xung đột tùy temporality và timestamp. Cần xác định identity của nguồn và tránh ingestion trùng.

Fan-in cũng không có nghĩa có thể nối traces trực tiếp vào metrics pipeline. Chuyển đổi giữa signal cần connector hỗ trợ phép biến đổi tương ứng, ví dụ spanmetrics nhận spans từ traces pipeline và tạo metric data points cho metrics pipeline.

## 5. Connector nối các pipeline

Connector vừa có vai trò exporter ở pipeline nguồn, vừa có vai trò receiver ở pipeline đích. Nó là một điểm nối có ngữ nghĩa, có thể chuyển đổi hoặc tổng hợp dữ liệu giữa các pipeline.

Ví dụ `spanmetrics` nhận spans và tạo metrics:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  spanmetrics: {}

processors:
  batch:

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
  otlp/metrics:
    endpoint: metrics-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

Trong ví dụ:
- `spanmetrics` được khai báo trong section `connectors`.
- Traces pipeline tham chiếu connector như một exporter.
- Metrics pipeline tham chiếu cùng connector như một receiver.
- Connector chuyển đổi spans thành metrics; dữ liệu traces vẫn có thể được gửi đến traces backend qua exporter riêng.

Cấu hình chi tiết của connector có thể khác theo Collector distribution/version. Kiểm tra component availability và schema của bản đang chạy.

### 5.1 Connector phải có hai đầu được nối đúng

Khi kiểm tra connector, xác minh:
- Component ID được khai báo trong `connectors`.
- Pipeline nguồn dùng connector trong danh sách exporters.
- Pipeline đích dùng cùng ID trong danh sách receivers.
- Pipeline đích có processor/exporter tiếp tục xử lý dữ liệu.
- Signal đầu ra của connector phù hợp với loại pipeline đích.

Chỉ khai báo connector mà không tham chiếu ở pipeline nguồn thì connector không nhận dữ liệu. Chỉ tham chiếu connector như exporter mà không có pipeline đích tiếp nhận có thể tạo nhánh không hoàn chỉnh hoặc không có nơi sử dụng output. Validate và startup bằng đúng distribution để phát hiện cấu hình không được nối.

## 6. Vòng lặp xử lý và cách tránh

Vòng lặp có thể xuất hiện khi connector hoặc đường định tuyến đưa output trở lại pipeline đã tạo ra input đó, trực tiếp hoặc qua nhiều pipeline trung gian.

Ví dụ đồ thị sai về mặt thiết kế:

~~~text
traces pipeline
  -> connector A
  -> metrics pipeline
  -> connector B
  -> traces pipeline
  -> connector A
  -> ...
~~~

Dữ liệu có thể quay lại vùng xử lý trước đó, gây lặp, tăng tải hoặc làm topology không hợp lệ. Không thiết kế pipeline như một vòng feedback. Hãy coi các pipeline và connector như đồ thị có hướng không chu trình (DAG).

### 6.1 Cách phát hiện chu trình

Tạo danh sách cạnh cho từng connector:
- Từ pipeline có connector trong exporters.
- Đến pipeline có cùng connector trong receivers.

Sau đó lần theo các cạnh từ mỗi pipeline. Nếu có đường quay về node đã đi qua, đồ thị có chu trình.

Ví dụ:

~~~mermaid
flowchart LR
    A["Traces pipeline"] --> B["Connector X"]
    B --> C["Metrics pipeline"]
    C --> D["Connector Y"]
    D --> A
~~~

Đồ thị trên có chu trình Traces → Connector X → Metrics → Connector Y → Traces. Thiết kế đúng nên bỏ cạnh quay về hoặc tách thành một luồng xử lý độc lập có điểm kết thúc rõ ràng.

### 6.2 Không nhầm fan-out với vòng lặp

Fan-out là một node có nhiều cạnh đi ra. Nó không phải vòng lặp nếu các nhánh kết thúc ở backend hoặc tiếp tục theo hướng không quay lại node đã đi qua.

Ví dụ hợp lệ:

~~~mermaid
flowchart TD
    A["Traces pipeline"] --> B["OTLP backend"]
    A --> C["Spanmetrics connector"]
    C --> D["Metrics pipeline"]
    D --> E["Metrics backend"]
~~~

Traces được gửi đến backend và đồng thời chuyển thành metrics. Không có cạnh nào đưa metrics quay trở lại traces pipeline.

## 7. Gửi lặp: phân biệt duplicate với fan-out có chủ đích

Một record xuất hiện ở nhiều nơi không nhất thiết là lỗi. Nó có thể là fan-out có chủ đích. Duplicate ngoài ý muốn xảy ra khi cùng một dữ liệu được ingest nhiều lần vào cùng đích hoặc cùng một logical dataset.

Các nguyên nhân phổ biến:

1. Một receiver được tham chiếu bởi nhiều pipeline cùng signal, trong khi các nhánh đều gửi về cùng backend.
2. Một pipeline có nhiều exporter cùng trỏ đến một endpoint hoặc tenant.
3. Ứng dụng cấu hình hai exporter độc lập gửi cùng telemetry đến cùng Collector/backend.
4. Nhiều Collector replica cùng scrape một Prometheus target.
5. Hai instrumentation path cùng tạo span cho một operation, ví dụ Java agent và manual instrumentation.
6. Một connector output bị nối vào nhiều pipeline đích mà các pipeline đều export về cùng nơi.
7. Retry hoặc replay ở tầng transport/backend được xử lý sai, làm record được ingest nhiều lần.

### 7.1 Dấu hiệu duplicate

- Số lượng spans/log records tăng gần gấp đôi sau khi bật nhánh mới.
- Cùng Trace ID và Span ID xuất hiện nhiều lần trong cùng backend.
- Metrics có series trùng Resource/attributes và timestamp.
- Log event giống nhau có timestamp/body/scope trùng.
- Một target Prometheus có scrape count tăng tương ứng với số Collector replica.

Dùng khóa phù hợp để xác minh: Trace ID + Span ID cho span; timestamp, scope và body/attributes cho logs; Resource + metric name + attributes + temporality/time window cho metrics.

### 7.2 Cách ngăn duplicate

- Vẽ topology trước khi thêm pipeline/exporter.
- Ghi rõ mỗi backend nhận dữ liệu từ những pipeline nào.
- Tránh hai exporter cùng gửi một dataset đến cùng tenant nếu không chủ đích.
- Chia target scrape giữa các Collector replica.
- Không instrument cùng operation hai lần nếu không cần hai span khác ngữ nghĩa.
- Theo dõi số record đầu vào và đầu ra ở từng nhánh.
- Dùng idempotency/deduplication ở backend chỉ khi backend hỗ trợ và có yêu cầu rõ ràng; không coi nó thay thế topology đúng.

## 8. Nhánh không có nơi nhận (orphan branch)

Một nhánh mồ côi là một phần cấu hình không dẫn đến nơi xử lý hoặc export hữu ích. Một số trường hợp:

- Receiver được khai báo nhưng không được tham chiếu trong pipeline.
- Connector được dùng như exporter nhưng không có pipeline đích dùng nó làm receiver.
- Pipeline đích nhận connector nhưng không có exporter hoặc connector tiếp theo.
- Exporter được khai báo nhưng không được pipeline nào sử dụng.
- Pipeline có receiver nhưng không có đích xuất dữ liệu theo cấu hình hợp lệ.
- Component ID bị sai khiến cạnh trong đồ thị không được nối.

Ví dụ connector không có pipeline đích:

~~~yaml
connectors:
  spanmetrics:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces, spanmetrics]
~~~

Trong ví dụ này, `spanmetrics` được dùng ở phía exporter của traces pipeline nhưng chưa được tham chiếu làm receiver trong metrics pipeline. Không có nơi tiếp nhận output metrics của connector.

Cấu hình hoàn chỉnh cần thêm pipeline đích:

~~~yaml
service:
  pipelines:
    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

Pipeline metrics cần có exporter đã khai báo và endpoint hợp lệ. Chỉ thêm receiver mà không có nơi export tiếp vẫn chưa hoàn tất đường đi.

### 8.1 Kiểm tra component chưa được sử dụng

Đối chiếu các khai báo:
- Mỗi receiver cần được tham chiếu bởi ít nhất một pipeline.
- Mỗi processor cần được tham chiếu ở pipeline phù hợp.
- Mỗi exporter cần được tham chiếu bởi pipeline hoặc connector flow phù hợp.
- Mỗi connector cần có phía nguồn và phía đích được nối theo signal contract.
- Mỗi extension cần được kích hoạt trong `service.extensions`.

Một component không được tham chiếu có thể không được khởi tạo; đừng coi việc nó xuất hiện trong YAML là bằng chứng nó đang xử lý dữ liệu.

## 9. Routing theo điều kiện và phân nhánh dữ liệu

Ngoài việc gửi cùng dữ liệu đến nhiều đích, có thể cần định tuyến các nhóm telemetry đến đích khác nhau. Ví dụ, traces của service production đi đến backend chính, còn telemetry test đi đến backend staging.

Routing cần có điều kiện rõ ràng, thứ tự rule có thể dự đoán và nhánh mặc định được xác định. Cấu hình cụ thể phụ thuộc routing processor/connector có trong distribution và phiên bản. Không dùng một component routing chỉ vì tên của nó; kiểm tra signal support và semantics.

Các câu hỏi cần trả lời:
- Điều kiện dựa trên Resource, span attributes, log attributes hay metric attributes?
- Rule có overlap không?
- Một record có thể đi vào nhiều nhánh hay chỉ nhánh đầu tiên?
- Nếu không khớp rule nào, record bị drop hay đi vào default branch?
- Nhánh nào thực hiện redaction trước khi export?
- Có nhánh nào đưa cùng record về cùng backend không?

### 9.1 Default branch và dữ liệu không khớp

Một cấu hình routing thiếu default behavior có thể làm record không khớp bị loại hoặc không đến đích dự kiến, tùy component. Hãy tạo fixture cho:
- Record khớp rule đầu.
- Record khớp rule sau.
- Record khớp nhiều rule.
- Record không khớp rule nào.
- Record thiếu attribute dùng làm điều kiện.
- Record có kiểu dữ liệu khác dự kiến.

Expected output phải nêu rõ mỗi fixture đi tới nhánh nào và số lần xuất hiện ở mỗi đích.

## 10. Thứ tự processor và fan-out

Processor nằm trong từng pipeline và chạy theo thứ tự khai báo. Nếu có nhiều nhánh, mỗi nhánh có thể có chuỗi processor riêng. Điều này tạo ra rủi ro một nhánh đã sanitize trong khi nhánh khác vẫn giữ dữ liệu thô.

Ví dụ, cùng receiver được dùng ở hai pipeline:
- Pipeline A xóa token trước khi export.
- Pipeline B chỉ batch rồi export.
- Dữ liệu thô vẫn có thể đi qua pipeline B.

Vì vậy, nếu một chính sách áp dụng cho mọi đích, hãy thực thi trước khi phân nhánh hoặc lặp lại policy ở từng nhánh. Kiểm thử từng nhánh bằng input/output fixtures; không chỉ kiểm tra backend chính.

### 10.1 Bảo vệ mọi exporter

Vẽ tất cả exporter reachable từ receiver. Với mỗi đường đi, xác minh:
- Redaction/filter/sampling policy.
- TLS và authentication.
- Backend/tenant đích.
- Retry/queue/timeout.
- Data retention và quyền truy cập.

Một exporter debug trong pipeline test cũng có thể làm lộ dữ liệu nếu đặt trước processor privacy hoặc dùng dữ liệu production. Không bật debug exporter raw trong production để quan sát nhánh.

## 11. Fan-out có thể tạo tải và lỗi một phần

Khi một pipeline gửi đến nhiều exporter, các exporter có tốc độ, timeout và khả năng sẵn sàng khác nhau. Một nhánh lỗi không nhất thiết đồng nghĩa các nhánh khác cũng lỗi.

Cần xem xét:
- Một backend chậm có làm tăng queue hoặc thời gian xử lý không?
- Retry của từng exporter có độc lập không?
- Một nhánh đầy queue có ảnh hưởng nhánh khác không?
- Dữ liệu đã được export thành công ở backend A nhưng thất bại ở B được xử lý thế nào?
- Có chấp nhận trạng thái partial delivery không?

Không giả định fan-out là giao dịch nguyên tử. Collector không bảo đảm mọi backend nhận cùng một batch hoặc rollback các nhánh đã thành công nếu nhánh khác thất bại. Theo dõi trạng thái từng exporter và quyết định rõ mức độ chấp nhận partial delivery.

## 12. Kiểm chứng topology bằng fixture và telemetry

Trước khi deploy, chuẩn bị một fixture nhỏ có thể nhận diện:
- Một trace với nhiều span.
- Một metric data point có attributes.
- Một log record có trace correlation.
- Các thuộc tính dùng để routing.
- Một canary để xác định dữ liệu đi qua nhánh nào.

Gửi fixture vào Collector test và kiểm tra output ở từng exporter/debug sink. Với mỗi record, ghi expected destinations và expected count.

| Test | Input | Kết quả mong đợi |
|---|---|---|
| Single route | Một trace thuộc service A | Chỉ backend A nhận |
| Fan-out | Một trace cần gửi hai đích | Mỗi backend nhận một bản |
| Connector bridge | Trace qua spanmetrics | Trace đến backend trace; metric sinh ra đến backend metrics |
| Orphan connector | Connector không có receiver pipeline | Validate/graph review phát hiện nhánh chưa nối |
| Cycle attempt | Connector chain quay về pipeline nguồn | Bị loại trong topology review/validation trước deploy |
| Duplicate exporter | Hai exporter cùng backend/tenant | Test phát hiện record lặp |
| Missing route attribute | Record thiếu key routing | Đi vào default branch hoặc bị loại theo policy đã định |
| Privacy branch | Dữ liệu có canary secret | Không nhánh nào export canary |
| Partial backend failure | Một exporter lỗi, một exporter hoạt động | Xác nhận trạng thái từng nhánh và retry/drop |

### 12.1 Kiểm tra bằng debug exporter

Trong môi trường test, có thể dùng các debug exporter riêng cho từng nhánh để phân biệt output:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

connectors:
  spanmetrics: {}

processors:
  batch:

exporters:
  debug/trace-branch:
    verbosity: detailed
  debug/metrics-branch:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug/trace-branch, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [debug/metrics-branch]
~~~

Debug exporter chỉ giúp quan sát nội dung mà pipeline gửi đến exporter đó. Dùng fixture synthetic, giới hạn thời gian test và không để output chứa dữ liệu nhạy cảm.

### 12.2 Đếm record ở từng nhánh

So sánh số lượng record:
- Input receiver nhận bao nhiêu spans/logs/metrics.
- Pipeline source phát bao nhiêu record đến từng exporter.
- Connector tạo bao nhiêu output.
- Pipeline đích nhận bao nhiêu record.
- Backend xác nhận ingest bao nhiêu record.

Số lượng không phải lúc nào cũng bằng nhau vì connector có thể aggregate, filter hoặc sampling. Khi khác nhau, expected transformation phải giải thích chênh lệch.

## 13. Validate và kiểm tra graph trước triển khai

Dùng đúng Collector binary/distribution và version dự kiến deploy:

~~~bash
otelcol-contrib validate --config=./collector.yaml
~~~

Validate giúp kiểm tra cú pháp, component availability và một số lỗi liên kết cấu hình. Nó không chứng minh mọi nhánh có dữ liệu thực tế hoặc backend đã nhận thành công. Cần kết hợp:
1. Kiểm tra component IDs.
2. Lập danh sách pipeline source/destination.
3. Lần theo connector edges và xác nhận không có chu trình.
4. Kiểm tra orphan components và branches.
5. Chạy Collector với fixture.
6. Xác nhận từng exporter/backend.
7. Quan sát lỗi và queue dưới tải.

Không dựa hoàn toàn vào một lần validate để kết luận topology không có duplicate hoặc orphan. Một số vấn đề chỉ xuất hiện khi so sánh luồng dữ liệu thực tế.

## 14. Quy trình review pipeline routing

Khi thêm receiver, connector hoặc exporter:

1. Ghi mục tiêu của nhánh mới và signal liên quan.
2. Xác định receiver nguồn và pipeline hiện tại.
3. Vẽ đồ thị từ receiver qua processors đến exporters.
4. Nếu dùng connector, ghi rõ pipeline nguồn và pipeline đích.
5. Kiểm tra đồ thị không có đường quay về node trước đó.
6. Kiểm tra receiver reuse có tạo fan-out ngoài ý muốn không.
7. Kiểm tra các exporter có trỏ đến cùng backend/tenant không.
8. Kiểm tra mọi nhánh có consumer/exporter cuối cùng.
9. Kiểm tra processor privacy, sampling và transform ở từng nhánh.
10. Validate bằng đúng Collector distribution/version.
11. Chạy fixture và so sánh số lượng/output ở mỗi nhánh.
12. Kiểm tra partial failure, queue, retry và backend ingestion.
13. Ghi lại topology và owner của từng backend/route.

## 15. Checklist tránh loop, duplicate và orphan branch

### Đồ thị và connector
- [ ] Mỗi pipeline có signal rõ ràng.
- [ ] Mỗi connector được dùng ở đúng vai trò exporter và receiver.
- [ ] Connector source/destination được nối đầy đủ.
- [ ] Không có chu trình trong pipeline graph.
- [ ] Không có pipeline đích quay ngược về pipeline nguồn.

### Gửi lặp và fan-out
- [ ] Fan-out là chủ đích và có danh sách đích rõ ràng.
- [ ] Không có hai exporter ngoài ý muốn cùng gửi một dataset đến cùng backend/tenant.
- [ ] Receiver reuse được đánh giá tác động duplicate.
- [ ] Prometheus scrape ownership được chia giữa Collector replicas.
- [ ] Không instrument cùng operation hai lần ngoài ý muốn.

### Nhánh và nơi nhận
- [ ] Receiver được tham chiếu trong pipeline.
- [ ] Processor được gắn vào pipeline đúng.
- [ ] Exporter có backend/endpoint thực.
- [ ] Connector output có pipeline đích.
- [ ] Pipeline đích có exporter hoặc connector tiếp tục.
- [ ] Default route cho dữ liệu không khớp được xác định.

### Bảo mật và vận hành
- [ ] Mọi nhánh áp dụng privacy policy phù hợp.
- [ ] Debug exporter chỉ dùng fixture an toàn.
- [ ] TLS/authentication được cấu hình cho từng backend.
- [ ] Queue, retry và timeout được theo dõi theo exporter.
- [ ] Partial delivery có cách xử lý rõ.
- [ ] Fixture xác nhận record đến đúng số đích và không bị lặp.

Pipeline routing an toàn cần được xem như một đồ thị có hướng: fan-out và fan-in là những nhánh có chủ đích, connector nối pipeline theo signal, còn chu trình và nhánh không có consumer là dấu hiệu cấu hình cần sửa. Khi kiểm tra từng cạnh, xác định backend nhận cuối cùng, đo số record ở mỗi nhánh và xác minh bằng fixture, nhóm vận hành có thể tránh vòng lặp, gửi lặp và thất thoát dữ liệu trong hệ thống OpenTelemetry Collector.