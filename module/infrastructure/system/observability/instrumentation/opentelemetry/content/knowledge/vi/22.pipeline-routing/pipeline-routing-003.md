# Định tuyến theo tài nguyên, thuộc tính hoặc đơn vị sử dụng

OpenTelemetry Collector có thể nhận telemetry từ nhiều service, môi trường và khách hàng rồi chuyển từng nhóm dữ liệu đến pipeline hoặc backend phù hợp. Việc định tuyến thường dựa trên thông tin đã gắn vào telemetry như Resource attributes, span/log attributes hoặc mã đơn vị sử dụng (tenant). Cách làm này giúp tách dữ liệu theo môi trường, khu vực, service, nhóm khách hàng hay chính sách lưu trữ mà không buộc ứng dụng phải biết chi tiết backend cuối.

Để định tuyến chính xác, cần chọn đúng cấp dữ liệu. Resource attributes mô tả nguồn phát như service, instance, cluster hoặc region; chúng thường ổn định với nhiều record được phát từ cùng một tiến trình. Attributes của span, log record hoặc metric data point mô tả một thao tác cụ thể và có thể thay đổi theo request. Với hệ thống multi-tenant, tenant của từng request thường là thuộc tính ở cấp record; chỉ đặt tenant trên Resource khi một tiến trình hoặc workload thực sự được cô lập cho một tenant.

Bài này trình bày cách định tuyến theo Resource, thuộc tính và tenant bằng OpenTelemetry Collector routing connector và OTTL; cách chuẩn bị thuộc tính trước khi route; cấu hình pipeline đích và default route; lựa chọn theo signal; kiểm soát bảo mật, cardinality và fan-out; cùng quy trình kiểm thử để xác nhận dữ liệu đến đúng backend.

## Định tuyến hoạt động ở đâu?

Collector nhận telemetry qua receiver, chạy qua processors rồi chuyển đến exporter. Routing connector là một connector có thể nhận dữ liệu từ pipeline đầu vào và chuyển dữ liệu sang các pipeline đích dựa trên điều kiện:

~~~mermaid
flowchart LR
    A["Java / Spring Boot services"] --> B["OTLP receiver"]
    B --> C["Enrich / normalize attributes"]
    C --> D["Routing connector"]
    D --> E["Pipeline nhóm A"]
    D --> F["Pipeline nhóm B"]
    D --> G["Default pipeline"]
    E --> H["Exporter / backend A"]
    F --> I["Exporter / backend B"]
    G --> J["Exporter / backend mặc định"]
~~~

Routing connector không tự tạo backend hoặc lưu telemetry. Nó chỉ lựa chọn pipeline đích đã được khai báo trong cấu hình. Mỗi pipeline đích tiếp tục dùng processor và exporter của nó để xử lý, gửi dữ liệu.

Các khái niệm cần phân biệt:

| Thành phần | Vai trò trong routing |
|---|---|
| Receiver | Nhận telemetry từ ứng dụng hoặc agent |
| Resource attributes | Mô tả service, instance, cluster, region hoặc workload |
| Record attributes | Mô tả span, log record hoặc metric data point cụ thể |
| Routing connector | Đánh giá điều kiện và chuyển record đến pipeline đích |
| OTTL | Ngôn ngữ biểu thức dùng để đọc thuộc tính và xác định điều kiện route |
| Pipeline đích | Áp dụng processor/exporter theo nhóm dữ liệu |
| Default pipeline | Nhận dữ liệu không khớp route cụ thể nếu được cấu hình |

Với cấu hình mới, ưu tiên kiểm tra routing connector có trong Collector distribution đang dùng. Một số phiên bản còn có routing processor cũ; trạng thái hỗ trợ và migration phụ thuộc version. Không trộn cấu hình của processor cũ với connector mới vì cách khai báo và vị trí trong pipeline khác nhau.

## Chọn đúng cấp thuộc tính

Định tuyến chỉ đúng khi điều kiện đọc đúng nơi chứa dữ liệu. OpenTelemetry tổ chức dữ liệu theo Resource, instrumentation scope và record:

~~~mermaid
flowchart TD
    A["Telemetry signal"] --> B["Resource"]
    B --> C["Instrumentation scope"]
    C --> D["Span / LogRecord / Metric data point"]
    B --> E["Resource attributes"]
    C --> F["Scope name and version"]
    D --> G["Record attributes"]
~~~

| Cấp | Ví dụ | Đặc điểm | Dùng khi |
|---|---|---|---|
| Resource | service.name, service.instance.id, cloud.region | Thường dùng chung cho các record của cùng nguồn phát | Route theo service, instance, cluster, region hoặc môi trường |
| Instrumentation scope | Tên và version thư viện instrument | Xác định thành phần tạo telemetry | Phân luồng theo nguồn instrument khi có nhu cầu rõ ràng |
| Span attributes | http.request.method, tenant.id, order.type | Có thể thay đổi theo từng thao tác | Route traces theo request hoặc nghiệp vụ |
| Log record attributes | tenant.id, event.category, severity | Có thể thay đổi theo từng log | Route logs theo tenant hoặc loại sự kiện |
| Metric data point attributes | region, operation, result | Là dimensions của từng data point | Route metrics theo dimension khi connector/version hỗ trợ context đó |

Các tên như **service.name**, **service.instance.id**, **cloud.region** và **deployment.environment.name** thuộc nhóm Resource attributes thường gặp trong semantic conventions. **tenant.id** thường là thuộc tính tùy chỉnh của tổ chức; cần thống nhất tên, kiểu dữ liệu và nguồn gán.

Không đặt tenant.id ở Resource nếu cùng một JVM xử lý request của nhiều tenant. Resource được chia sẻ bởi telemetry của tiến trình; khi đó tenant A có thể vô tình gắn vào span/log của tenant B. Hãy đặt tenant ở span hoặc log record tương ứng, hoặc cô lập workload theo tenant trước khi dùng Resource-level routing.

## Routing connector và OTTL

Routing connector dùng bảng các điều kiện. Mỗi điều kiện là một OTTL statement; khi điều kiện đúng, connector chuyển dữ liệu đến các pipeline được khai báo. Có thể cấu hình default pipeline để xử lý record không khớp điều kiện nào.

Ví dụ định tuyến traces theo Resource service.name và cloud.region:

~~~yaml
connectors:
  routing/traces:
    table:
      - statement: route() where resource.attributes["service.name"] == "orders-service"
        pipelines: [traces/orders]
      - statement: route() where resource.attributes["cloud.region"] == "ap-southeast-1"
        pipelines: [traces/apac]
    default_pipelines: [traces/default]

processors:
  batch:

exporters:
  otlp/orders:
    endpoint: orders-traces:4317
    tls:
      insecure: true
  otlp/apac:
    endpoint: apac-traces:4317
    tls:
      insecure: true
  otlp/default:
    endpoint: shared-traces:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/in:
      receivers: [otlp]
      exporters: [routing/traces]

    traces/orders:
      receivers: [routing/traces]
      processors: [batch]
      exporters: [otlp/orders]

    traces/apac:
      receivers: [routing/traces]
      processors: [batch]
      exporters: [otlp/apac]

    traces/default:
      receivers: [routing/traces]
      processors: [batch]
      exporters: [otlp/default]
~~~

Đây là ví dụ cấu trúc; cần thay endpoint và cấu hình TLS theo môi trường. Routing connector được khai báo ở mục connectors, được dùng như exporter của pipeline đầu vào và receiver của pipeline đích. Tên pipeline phải khớp chính xác với các tên trong pipelines của routing table.

route() là hàm đánh dấu điều kiện route trong OTTL. resource.attributes[...] đọc thuộc tính của Resource, còn attributes[...] trong ngữ cảnh span hoặc log đọc thuộc tính của record tương ứng. Chọn đúng context của signal; không sao chép một biểu thức attributes từ traces sang metrics mà chưa kiểm tra OTTL context mà phiên bản connector hỗ trợ.

Nếu điều kiện không khớp và không khai báo default_pipelines, dữ liệu có thể không có pipeline đích. Với telemetry production, nên định nghĩa rõ default route hoặc chính sách từ chối có quan sát được, để record không bị bỏ sót âm thầm.

## Định tuyến theo Resource attributes

Resource phù hợp với thuộc tính ổn định của workload. Ví dụ:

- service.name để gửi service quan trọng đến trace backend chuyên biệt.
- deployment.environment.name để tách dữ liệu production và non-production.
- cloud.region hoặc cluster identity để chọn vùng lưu trữ gần hoặc đáp ứng yêu cầu residency.
- service.namespace để tách nhóm domain hoặc business unit.

Ví dụ route traces production và staging:

~~~yaml
connectors:
  routing/environment:
    table:
      - statement: route() where resource.attributes["deployment.environment.name"] == "production"
        pipelines: [traces/production]
      - statement: route() where resource.attributes["deployment.environment.name"] == "staging"
        pipelines: [traces/staging]
    default_pipelines: [traces/other]
~~~

Resource attributes có thể đến từ Java Agent/SDK, resource detector hoặc Collector processor. Nếu ứng dụng không cung cấp deployment.environment.name, có thể bổ sung bằng cấu hình Resource hoặc processor trước routing. Điều kiện route phải chạy sau bước enrich đó.

Không dùng service.name để đại diện cho tenant nếu một service phục vụ nhiều tenant. service.name mô tả service logic, còn tenant là ngữ cảnh của dữ liệu hoặc request.

## Định tuyến theo span hoặc log attributes

Attributes ở cấp record phù hợp với dữ liệu thay đổi theo từng request. Ví dụ tenant.id, event.category, order.type hoặc data.classification. Khi route theo thuộc tính này, mỗi record có thể được chuyển đến pipeline phù hợp dù cùng một JVM phát ra nhiều nhóm dữ liệu.

Ví dụ route traces theo tenant:

~~~yaml
connectors:
  routing/tenant-traces:
    table:
      - statement: route() where attributes["tenant.id"] == "tenant-a"
        pipelines: [traces/tenant_a]
      - statement: route() where attributes["tenant.id"] == "tenant-b"
        pipelines: [traces/tenant_b]
    default_pipelines: [traces/shared]
~~~

Ở đây attributes là span attributes trong trace routing context. Nếu tenant chỉ có ở log record, hãy tạo một routing connector riêng cho logs và dùng biểu thức theo log context:

~~~yaml
connectors:
  routing/tenant-logs:
    table:
      - statement: route() where attributes["tenant.id"] == "tenant-a"
        pipelines: [logs/tenant_a]
      - statement: route() where attributes["tenant.id"] == "tenant-b"
        pipelines: [logs/tenant_b]
    default_pipelines: [logs/shared]
~~~

Không mặc định rằng thuộc tính ở span sẽ tự xuất hiện trên log record. Muốn log và trace được định tuyến giống nhau, phải bảo đảm cả hai signal có cùng tenant identity ở cấp phù hợp. Trace correlation qua Trace ID/Span ID không tự sao chép mọi span attribute sang logs.

## Định tuyến theo tenant hoặc đơn vị sử dụng

Trong hệ thống multi-tenant, một tenant có thể là khách hàng, tài khoản doanh nghiệp, nhóm nội bộ hoặc đơn vị sử dụng chung nền tảng. Routing theo tenant có thể phục vụ:

- Tách backend hoặc data stream theo hợp đồng lưu trữ.
- Tách vùng lưu trữ theo khu vực hoặc yêu cầu residency.
- Áp dụng retention và quyền truy cập khác nhau.
- Cô lập dữ liệu của khách hàng trong môi trường quan sát.
- Chuyển nhóm tenant thử nghiệm sang backend canary.

Trước khi route, cần xác định nguồn tenant identity đáng tin cậy:

1. Xác thực request hoặc message tại gateway/service.
2. Ánh xạ principal hoặc credential sang tenant ID từ nguồn tin cậy.
3. Chuẩn hóa tenant ID theo định dạng đã thống nhất.
4. Gắn tenant ID vào span/log record hoặc Resource nếu workload thực sự tenant-isolated.
5. Collector kiểm tra thuộc tính đã có rồi mới route.

Không tin trực tiếp header X-Tenant-ID do client tùy ý gửi. Client có thể giả mạo header để chuyển dữ liệu sang pipeline hoặc backend của tenant khác. Gateway phải xác minh danh tính và ghi đè/loại bỏ header không đáng tin trước khi tạo attribute được dùng cho routing.

Ví dụ quy ước thuộc tính:

| Thuộc tính | Nguồn nên dùng | Mục đích |
|---|---|---|
| tenant.id | Identity/authentication layer | Định tuyến và truy vấn theo tenant |
| tenant.region | Registry hoặc cấu hình tenant tin cậy | Chọn vùng xử lý/lưu trữ |
| data.classification | Policy nghiệp vụ hoặc gateway | Chọn pipeline có chính sách dữ liệu phù hợp |
| service.name | Resource SDK/Agent hoặc deployment config | Nhận diện service phát telemetry |

Không ghi thông tin nhận dạng cá nhân hoặc bí mật vào tenant attributes. Dùng mã định danh nội bộ không mang ý nghĩa nhạy cảm và chỉ cấp quyền truy cập cho đúng nhóm vận hành.

## Chuẩn bị thuộc tính trước khi định tuyến

Điều kiện routing chỉ đánh giá dữ liệu đã có tại thời điểm connector nhận record. Nếu thuộc tính chưa được tạo hoặc tên không thống nhất, route sẽ không khớp.

Các bước chuẩn bị:

- Xác định nguồn tạo thuộc tính: Java SDK, Java Agent, Spring Observation, gateway hoặc Collector processor.
- Chọn cấp Resource hay record dựa trên phạm vi áp dụng.
- Chuẩn hóa key và value; tránh TenantID, tenantId, tenant.id cùng tồn tại.
- Chuyển đổi kiểu dữ liệu về dạng thống nhất, thường là string cho tenant ID.
- Dùng transform/resource processor trước routing nếu cần bổ sung hoặc đổi tên.
- Kiểm tra record ở Collector trước khi bật route production.

Ví dụ, nếu Java service gắn tenant.id vào span, traces pipeline có thể route theo span attribute. Nếu Collector chỉ nhận tenant.id trong Resource, điều kiện phải đọc resource.attributes["tenant.id"]. Hai đường dẫn này không tương đương.

Không thêm thuộc tính từ payload thô hoặc header chưa xác thực chỉ để thỏa điều kiện route. Dữ liệu định tuyến là một phần của ranh giới bảo mật và cần cùng mức kiểm soát với authorization.

## Routing cho metrics

Metrics có thể được định tuyến theo Resource attributes như service, cluster, environment hoặc region. Với dimensions ở cấp data point, cần xác minh routing connector và OTTL metric context trong đúng Collector version. Metric data point attributes không giống span attributes; đường dẫn truy cập và cách xử lý aggregation có thể khác.

Khi route metrics, cân nhắc:

- Route theo Resource để tách nguồn phát hoặc môi trường.
- Route theo dimension ổn định như region hoặc business unit nếu connector hỗ trợ context đó.
- Tránh tạo một pipeline riêng cho từng giá trị có cardinality rất cao.
- Kiểm tra histogram, temporality, exemplars và Resource attributes sau khi chuyển pipeline.
- Không route cùng một metric stream đến cùng backend qua nhiều nhánh ngoài chủ đích.

Nếu mục tiêu chỉ là thêm tenant dimension để truy vấn, có thể giữ chung metrics backend và dùng label/attribute đã được kiểm soát thay vì tạo pipeline/exporter riêng cho từng tenant. Việc chọn tách pipeline cần cân bằng với số lượng time series, chi phí và chính sách cô lập.

## Default route và trường hợp không có thuộc tính

Một route table production nên có hành vi rõ ràng cho các trường hợp:

- Thuộc tính tồn tại và khớp một route.
- Thuộc tính không tồn tại.
- Thuộc tính có giá trị rỗng hoặc sai định dạng.
- Giá trị không nằm trong danh sách được phép.
- Có nhiều điều kiện cùng khớp.

default_pipelines là nơi chuyển record không khớp điều kiện cụ thể. Default có thể là pipeline chung, pipeline quarantine để điều tra hoặc pipeline từ chối theo chính sách. Không nên đưa dữ liệu tenant không xác định vào pipeline của một tenant cụ thể.

Nếu nhiều điều kiện có thể cùng khớp, hãy làm cho điều kiện loại trừ lẫn nhau hoặc cấu hình hành vi matching theo đúng version connector. Đọc tài liệu match_once và semantics của routing connector đang triển khai; không giả định thứ tự bảng luôn tạo fan-out như mong muốn.

Đối với tenant bắt buộc phải có ID, cân nhắc route record thiếu ID vào quarantine pipeline và phát metric/log cảnh báo. Tránh để thiếu tenant ID âm thầm rơi vào backend mặc định có quyền truy cập rộng.

## Pipeline riêng theo tenant hoặc nhóm dữ liệu

Pipeline riêng cho một vài tenant lớn hoặc nhóm dữ liệu có yêu cầu khác nhau có thể làm rõ retention, credentials và quyền truy cập:

~~~yaml
connectors:
  routing/tenant:
    table:
      - statement: route() where attributes["tenant.id"] == "tenant-a"
        pipelines: [logs/tenant_a]
      - statement: route() where attributes["tenant.id"] == "tenant-b"
        pipelines: [logs/tenant_b]
    default_pipelines: [logs/quarantine]

processors:
  batch:

exporters:
  otlphttp/tenant_a:
    endpoint: https://tenant-a-logs.example.net
  otlphttp/tenant_b:
    endpoint: https://tenant-b-logs.example.net
  otlphttp/quarantine:
    endpoint: https://quarantine-logs.example.net

service:
  pipelines:
    logs/in:
      receivers: [otlp]
      exporters: [routing/tenant]
    logs/tenant_a:
      receivers: [routing/tenant]
      processors: [batch]
      exporters: [otlphttp/tenant_a]
    logs/tenant_b:
      receivers: [routing/tenant]
      processors: [batch]
      exporters: [otlphttp/tenant_b]
    logs/quarantine:
      receivers: [routing/tenant]
      processors: [batch]
      exporters: [otlphttp/quarantine]
~~~

Ví dụ minh họa route logs theo record attribute. Cần bổ sung TLS, authentication, retry/queue và kiểm tra component có trong Collector distribution. Không dùng endpoint quarantine để lưu dữ liệu nhạy cảm nếu chính sách truy cập của nó không phù hợp.

Routing table là cấu hình tĩnh. Nó chuyển đến pipeline đã khai báo; không tự sinh pipeline mới khi có tenant mới. Với hàng nghìn hoặc hàng triệu tenant, không nên tạo một pipeline/exporter riêng cho từng tenant. Thay vào đó, dùng một số nhóm route ổn định như region, tier hoặc classification, giữ tenant ID làm attribute trong backend multi-tenant, hoặc dùng gateway có cơ chế tenant-aware được thiết kế cho quy mô đó.

## Định tuyến khác gì fan-out?

Routing và fan-out có mục đích khác nhau:

| Cơ chế | Hành vi | Mục đích |
|---|---|---|
| Routing | Chọn pipeline theo điều kiện | Phân luồng dữ liệu đến đúng đích |
| Fan-out | Gửi cùng dữ liệu đến nhiều exporter | Sao lưu, migration hoặc nhiều hệ thống cùng tiêu thụ |

Một route có thể được cấu hình đến nhiều pipeline tùy connector/version và nhu cầu, nhưng không nên dùng routing như cách ngầm tạo bản sao. Nếu cần bản sao, ghi rõ lý do, kiểm soát dữ liệu được gửi đến từng đích và tính chi phí ingest/retention.

## Bảo mật và cô lập dữ liệu

Định tuyến theo tenant không tự động tạo ranh giới bảo mật. Cần bảo đảm:

- Tenant identity được xác thực và không do client tùy ý quyết định.
- Pipeline đích dùng endpoint và credentials đúng tenant hoặc trust zone.
- Không gửi dữ liệu của tenant A đến exporter có quyền đọc dữ liệu tenant B.
- Default route không làm lộ dữ liệu chưa xác định sang backend dùng chung có quyền truy cập rộng.
- Attributes nhạy cảm được lọc/redact trước khi export.
- Collector không mở receiver cho mạng không tin cậy nếu không có authentication và network policy.
- Quyền truy cập backend được kiểm thử bằng principal thực tế của từng nhóm vận hành.

Khi một Collector xử lý nhiều tenant, lỗi cấu hình route có thể làm rò dữ liệu chéo tenant. Hãy xem routing config là cấu hình bảo mật quan trọng, review thay đổi và kiểm thử negative case trước rollout.

## Kiểm thử routing

Tạo bộ dữ liệu thử nghiệm có Resource và record attributes khác nhau:

| Record | Resource attributes | Record attributes | Kết quả mong đợi |
|---|---|---|---|
| Trace A | service.name=orders-service | tenant.id=tenant-a | Pipeline orders hoặc tenant A theo rule được chọn |
| Trace B | cloud.region=ap-southeast-1 | tenant.id=tenant-b | Pipeline APAC nếu rule Resource được ưu tiên |
| Log A | service.name=orders-service | tenant.id=tenant-a | Logs pipeline tenant A |
| Log thiếu tenant | service.name=unknown | Không có tenant.id | Default/quarantine pipeline |
| Record sai tenant | service.name=unknown | tenant.id không nằm trong bảng | Default/quarantine pipeline |

Các bước kiểm thử:

1. Validate cấu hình bằng đúng Collector binary/version.
2. Dùng debug exporter hoặc backend test riêng cho từng pipeline đích.
3. Gửi record có Resource attribute khớp và không khớp.
4. Gửi record có span/log attribute khớp, thiếu và sai giá trị.
5. Kiểm tra đúng pipeline nhận record và pipeline khác không nhận ngoài chủ đích.
6. Kiểm tra Resource, Trace ID, Span ID và tenant attribute còn nguyên sau routing.
7. Thử thuộc tính giả mạo hoặc không được xác thực ở ingress.
8. Kiểm tra metric routing nếu dùng OTTL metric context.
9. Kiểm tra queue, exporter errors, dropped data và behavior khi backend đích lỗi.

Không chỉ dựa vào log “export succeeded”. Hãy truy vấn từng backend đích và xác nhận record marker xuất hiện đúng nơi, đúng số lượng.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Record luôn đi default | Attribute thiếu, sai key hoặc sai cấp Resource/record | Inspect record tại Collector trước routing |
| Trace route đúng nhưng log route sai | Tenant attribute chỉ có trong span, không có trong LogRecord | Kiểm tra log context và logging bridge |
| Tất cả tenant đi cùng một pipeline | Tenant được đặt ở Resource chung cho cả process hoặc rule đọc sai context | Xác định tenant theo request và chuyển sang record attribute |
| Pipeline đích không nhận dữ liệu | Sai pipeline ID hoặc connector chưa được nối vào receiver/exporter | Kiểm tra connectors và service.pipelines |
| Collector không khởi động | Routing connector/component không có trong distribution hoặc OTTL sai | Kiểm tra component list và validate theo version |
| Một record đến nhiều backend | Nhiều rule cùng khớp hoặc route cấu hình nhiều pipeline | Kiểm tra matching semantics và target pipelines |
| Record thiếu tenant bị gửi sai đích | Default pipeline không an toàn | Chuyển sang quarantine hoặc chính sách từ chối |
| Route theo metrics không khớp | Dùng sai OTTL metric context hoặc attribute nằm ở data point | Kiểm tra context và connector version |
| Tenant mới không được route | Routing table là cấu hình tĩnh chưa có rule | Cập nhật route table hoặc dùng mô hình multi-tenant backend |
| Dữ liệu chéo tenant | Identity không tin cậy hoặc rule/default sai | Kiểm thử negative case, auth và quyền exporter |

## Checklist triển khai

- Chọn routing connector có trong Collector distribution và version.
- Xác định route theo Resource, instrumentation scope hay record attributes.
- Chuẩn hóa key/value và bảo đảm attribute được tạo trước routing.
- Đặt tenant ID ở record level nếu service phục vụ nhiều tenant trong cùng tiến trình.
- Chỉ dùng Resource-level tenant khi workload thực sự được cô lập theo tenant.
- Xác thực tenant identity ở gateway/service; không tin header client tự gửi.
- Viết OTTL statement đúng context của traces, logs hoặc metrics.
- Khai báo pipeline đích và default pipeline tường minh.
- Đưa record thiếu/sai tenant vào quarantine hoặc chính sách an toàn.
- Không tạo pipeline tĩnh cho từng tenant khi số lượng tenant lớn.
- Tách exporter/credentials theo trust boundary và kiểm soát TLS.
- Kiểm thử route khớp, không khớp, thiếu thuộc tính và giá trị giả mạo.
- Theo dõi exporter errors, queue, dropped data và backend ingest.
- Review routing changes như thay đổi bảo mật trước khi rollout.

Định tuyến theo Resource phù hợp với service, instance, môi trường và vùng triển khai; định tuyến theo record attributes phù hợp với thao tác hoặc tenant thay đổi theo request. Routing connector dùng OTTL để chuyển telemetry đến các pipeline đã khai báo, còn default route xử lý dữ liệu không khớp. Khi xác thực tenant identity, chọn đúng cấp thuộc tính, kiểm soát matching và kiểm thử cả trường hợp sai, Collector có thể phân luồng traces, metrics và logs đến đúng backend mà vẫn giữ được khả năng truy vết và cô lập dữ liệu.
