# Liên kết tín hiệu quan sát với dịch vụ, chủ sở hữu và môi trường

## Tín hiệu chỉ hữu ích khi biết chúng thuộc về đâu

Một hệ thống quan sát có thể thu thập hàng triệu log record, metric và trace mỗi ngày. Khi một request chậm hoặc một service bắt đầu trả lỗi, đội phát triển cần nhanh chóng biết tín hiệu đó thuộc ứng dụng nào, đang xảy ra ở môi trường nào và nhóm nào chịu trách nhiệm xử lý. Nếu mỗi nhóm đặt tên service, environment và owner theo cách riêng, người vận hành phải ghép thông tin thủ công giữa dashboard, log search, hệ thống triển khai và service catalog.

Trong Internal Developer Platform (IDP), việc liên kết tín hiệu quan sát với dịch vụ, chủ sở hữu và môi trường là một phần của hợp đồng vận hành. Service catalog cung cấp định danh và quan hệ ownership; ứng dụng cùng hạ tầng phát telemetry; collector chuẩn hóa và bổ sung metadata; observability backend lưu trữ, truy vấn và cảnh báo; Developer Portal kết hợp các nguồn này để hiển thị đúng ngữ cảnh.

Một tín hiệu quan sát có ngữ cảnh cần giúp trả lời:

- Tín hiệu đến từ service hoặc workload nào?
- Nó thuộc môi trường development, staging hay production?
- Phiên bản ứng dụng và deployment nào đang tạo ra tín hiệu?
- Nhóm nào đang sở hữu service và nhận cảnh báo?
- Tín hiệu liên quan tới dependency hoặc thành phần hạ tầng nào?
- Có thể đi từ cảnh báo tới log, trace, deployment event, dashboard và runbook hay không?

Nếu thiếu những liên kết này, telemetry vẫn có thể được thu thập nhưng khó chuyển thành hành động. Nếu metadata sai, hệ thống có thể định tuyến cảnh báo tới nhầm nhóm hoặc khiến người dùng điều tra nhầm môi trường.

## Mô hình định danh chung cho service và telemetry

### Phân biệt service, workload, instance và environment

Một service logic có thể chạy nhiều workload và instance trong nhiều môi trường. Ví dụ, orders-api là một service; Kubernetes Deployment của nó là workload; mỗi Pod là một instance; staging và production là hai environment khác nhau.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Service | Thành phần phần mềm có owner và vòng đời trong catalog | orders-api |
| Workload | Đơn vị được triển khai hoặc lập lịch trên runtime | Kubernetes Deployment orders-api |
| Instance | Một bản chạy cụ thể của workload | Pod orders-api-7d9c |
| Environment | Ngữ cảnh triển khai có mục đích và chính sách riêng | staging, production |
| Deployment | Một lần triển khai artifact và cấu hình vào environment | dep-921 |
| Release | Tập hợp thay đổi hoặc artifact được phát hành | orders-api 2.8.0 |
| Owner | Nhóm chịu trách nhiệm về service | team-commerce |
| Dependency | Service hoặc tài nguyên mà service sử dụng | orders-db, catalog-api |

Không nên dùng hostname hoặc Pod name làm định danh service. Instance có thể bị thay thế liên tục trong khi service logic và owner vẫn giữ nguyên. Tương tự, một service có thể có nhiều deployment cùng lúc trong quá trình rolling update hoặc canary.

Nên có một service identifier ổn định trong catalog, một quy ước environment thống nhất và định danh deployment/runtime đủ để truy ngược tới lần phát hành. Tên hiển thị có thể thay đổi; định danh máy đọc được cần ổn định hoặc có cơ chế alias khi đổi tên.

### Các thuộc tính telemetry quan trọng

OpenTelemetry Semantic Conventions cung cấp tên thuộc tính chuẩn để mô tả service, deployment và tài nguyên runtime. Một tập thuộc tính thường hữu ích gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| service.name | Tên service logic đang phát telemetry | orders-api |
| service.namespace | Nhóm hoặc miền chứa service | commerce |
| service.version | Phiên bản ứng dụng | 2.8.0 |
| service.instance.id | Định danh instance cụ thể | orders-api-stg-7d9c |
| deployment.environment.name | Tên environment | staging |
| service.id | ID ổn định trong catalog nếu tổ chức định nghĩa thêm | svc-commerce-orders-api |
| deployment.id | ID lần triển khai nếu có thể bổ sung | dep-921 |
| k8s.namespace.name | Namespace Kubernetes | commerce-staging |
| k8s.cluster.name | Tên cluster | dev-cluster-01 |
| cloud.region | Region của tài nguyên cloud | ap-southeast-1 |

Các thuộc tính như service.name, service.namespace, service.version, service.instance.id và deployment.environment.name có thể được gắn vào resource metadata của telemetry. Resource mô tả nguồn phát ra telemetry và được kế thừa bởi các log, metric hoặc span thuộc resource đó.

service.id và deployment.id có thể là thuộc tính bổ sung theo quy ước nội bộ để liên kết trực tiếp với catalog và hệ thống delivery. Hãy định nghĩa rõ ý nghĩa, nguồn cấp và tính ổn định của chúng; không nên tạo nhiều tên trường khác nhau cho cùng một khái niệm ở các nhóm.

Ví dụ cấu hình thuộc tính resource qua biến môi trường:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging,service.instance.id=orders-api-stg-7d9c,service.id=svc-commerce-orders-api
~~~

Giá trị cụ thể cần được cung cấp bởi pipeline, deployment manifest hoặc runtime platform. Không nên để lập trình viên tự điền environment production vào cấu hình local rồi tin rằng giá trị đó phản ánh nơi ứng dụng đang chạy.

### Resource attribute khác với span attribute

Resource attribute mô tả nguồn phát telemetry tương đối ổn định, chẳng hạn service, version, environment, container hoặc cluster. Span attribute mô tả một thao tác hoặc request cụ thể, chẳng hạn HTTP method, route, status code hoặc loại truy vấn.

Ví dụ, service.name và deployment.environment.name phù hợp ở cấp resource. http.request.method và http.response.status_code phù hợp ở cấp span hoặc log liên quan tới request. Không nên đặt request ID hoặc user ID thành resource attribute vì chúng thay đổi theo từng request và có thể làm sai ngữ nghĩa của toàn bộ telemetry từ instance.

## Lấy ownership từ service catalog

### Catalog là nguồn sự thật cho owner

Owner thường thay đổi theo cơ cấu nhóm, bàn giao sản phẩm hoặc tổ chức lại hệ thống. Nếu mỗi ứng dụng tự hard-code tên team trong cấu hình telemetry, dữ liệu ownership sẽ nhanh chóng lỗi thời. Service catalog nên là nguồn sự thật cho quan hệ service-to-team, system, tier, lifecycle và dependency.

Ví dụ bản ghi catalog có thể mô tả:

~~~yaml
apiVersion: catalog.example.io/v1
kind: Service
metadata:
  name: orders-api
  id: svc-commerce-orders-api
  owner: team-commerce
  system: commerce
spec:
  lifecycle: production
  tier: critical
  repository: commerce/orders-api
~~~

Khi nhận telemetry có service.id hoặc cặp service.namespace và service.name, lớp Portal, alert router hoặc metadata enrichment có thể tra catalog để xác định owner hiện tại. Cách này tránh phải gửi team name trong mọi metric hoặc log.

Không phải hệ thống nào cũng có thể truy vấn catalog trực tiếp ở thời điểm ingest. Có thể đồng bộ một bản đồ service-to-owner vào alert routing hoặc metadata store. Bản đồ đó cần được cập nhật khi ownership thay đổi và có timestamp hoặc version để điều tra lịch sử.

### Không suy owner từ hostname hoặc namespace một cách tùy tiện

Hostname, Kubernetes namespace hoặc cloud account có thể gợi ý nơi chạy nhưng không luôn đại diện cho owner. Một namespace có thể chứa nhiều service của nhiều nhóm; một team có thể vận hành nhiều namespace. Dùng các quy tắc suy đoán như tên namespace bắt đầu bằng tên team có thể dẫn tới định tuyến sai khi quy ước thay đổi.

Ưu tiên ánh xạ qua service ID hoặc catalog entity. Nếu metadata thiếu hoặc không khớp, hãy hiển thị owner là unknown/unmapped và tạo cảnh báo chất lượng dữ liệu để sửa nguồn. Không nên âm thầm gán tín hiệu cho một nhóm mặc định vì điều đó che giấu lỗi định danh.

### Ownership tại thời điểm hiện tại và lịch sử

Khi một service được chuyển từ team-commerce sang team-orders, tín hiệu mới nên được định tuyến tới owner mới sau khi thay đổi có hiệu lực. Tuy nhiên, điều tra một sự cố cũ cần biết owner hoặc nhóm trực tại thời điểm đó.

Có thể lưu lịch sử ownership trong catalog hoặc hệ thống audit, với effective time và actor thay đổi. Alert event nên lưu team nhận cảnh báo tại thời điểm phát sinh hoặc tham chiếu tới routing decision. Không nên chỉ tra owner hiện tại rồi kết luận nhóm nào đã chịu trách nhiệm cho sự cố trong quá khứ.

### Owner không đồng nghĩa với người nhận mọi cảnh báo

Owner chịu trách nhiệm về service, nhưng không phải mọi tín hiệu đều cần paging. Cảnh báo production nghiêm trọng có thể được định tuyến tới on-call rotation; cảnh báo chất lượng dữ liệu có thể tới đội Platform; cảnh báo build hoặc test có thể hiển thị cho nhóm phát triển mà không đánh thức người trực.

Nên tách các thông tin:

- Service owner: nhóm chịu trách nhiệm sản phẩm và kỹ thuật.
- On-call destination: lịch trực hoặc kênh nhận cảnh báo theo thời gian.
- Platform owner: nhóm chịu trách nhiệm thành phần nền tảng dùng chung.
- Escalation policy: quy tắc chuyển cấp khi cảnh báo không được xử lý.

Service catalog có thể lưu owner và liên kết tới on-call configuration thay vì hard-code một email hoặc Slack channel trong ứng dụng.

## Chuẩn hóa tên môi trường

### Dùng một vocabulary nhất quán

Environment cần có tên canonical để dashboard, metric, log, trace, deployment và alert dùng cùng một giá trị. Ví dụ:

- development
- test
- staging
- production
- preview

Tổ chức có thể có thêm sandbox, performance hoặc disaster-recovery. Điều quan trọng là định nghĩa rõ ý nghĩa và tránh các biến thể như prod, production, prd, live cùng xuất hiện cho một môi trường.

Nếu các hệ thống cũ dùng tên khác nhau, collector hoặc lớp chuẩn hóa có thể ánh xạ về tên canonical. Không nên đổi giá trị một cách tùy tiện trong dashboard vì truy vấn lịch sử có thể bị phân mảnh.

### Environment khác với region, cluster và tenant

Environment trả lời “đây là môi trường nào?”. Region trả lời “tài nguyên nằm ở đâu?”. Cluster trả lời “workload chạy trên runtime nào?”. Tenant hoặc customer context trả lời “dữ liệu hoặc request thuộc phạm vi nào?”.

Không nên dùng region hoặc cluster làm thay thế environment. Production có thể chạy ở nhiều region và cluster; staging cũng có thể có nhiều bản triển khai. Nếu chỉ có trường cluster, người dùng khó phân biệt staging và production khi chúng cùng nằm trong một cluster.

### Preview environment có định danh riêng

Preview có thể được tạo cho từng PR hoặc change request. Không nên tạo một environment name mới tùy tiện trong mọi metric label nếu số lượng preview rất lớn. Có thể dùng deployment.environment.name=preview và lưu preview ID hoặc change ID ở resource, log hoặc trace metadata theo chính sách cardinality.

Nếu cần phân biệt từng preview trong dashboard, có thể dùng deployment.id hoặc preview.id trong log/trace và truy vấn chi tiết; với metric, chỉ thêm nhãn có giới hạn khi số lượng preview được kiểm soát. Khi preview bị xóa, metadata cần giúp truy vết lịch sử mà không làm tăng cardinality vô hạn.

## Gắn metadata ở đâu trong pipeline telemetry

### Instrumentation tại ứng dụng

Ứng dụng có thể khai báo service name và version khi khởi tạo OpenTelemetry SDK. Ưu điểm là mã ứng dụng biết phiên bản và tên logic. Tuy nhiên, environment và runtime metadata nên được cung cấp bởi deployment platform để tránh cấu hình sai hoặc khác nhau giữa các nhóm.

Nên xác định rõ nguồn của từng thuộc tính:

| Thuộc tính | Nguồn phù hợp |
|---|---|
| service.name | Service metadata hoặc cấu hình ứng dụng theo contract |
| service.namespace | Service catalog hoặc quy ước domain |
| service.version | Build/release metadata |
| deployment.environment.name | Deployment manifest hoặc runtime environment |
| service.instance.id | Runtime platform hoặc process identity |
| k8s.namespace.name | Kubernetes metadata |
| cloud.region | Cloud resource metadata |
| service.id | Platform/catalog binding |

Nếu cả ứng dụng và collector cùng gán một thuộc tính nhưng giá trị khác nhau, cần có quy tắc ưu tiên. Không nên âm thầm giữ giá trị tùy thuộc thứ tự processor.

### Enrichment tại OpenTelemetry Collector

Collector có thể nhận telemetry, xử lý và chuyển tiếp tới backend. Các processor có thể chuẩn hóa resource attributes, thêm Kubernetes metadata, lọc dữ liệu nhạy cảm, batch hoặc điều chỉnh sampling.

Một pipeline khái niệm:

~~~mermaid
flowchart LR
    A[Application SDK] --> C[OpenTelemetry Collector]
    K[Kubernetes metadata] --> C
    D[Deployment metadata] --> C
    C --> N[Normalize attributes]
    N --> E[Enrich resource context]
    E --> F[Filter and redact]
    F --> B[Observability backend]
    B --> P[Portal and service dashboards]
    B --> R[Alert routing]
    R --> O[Owner / on-call]
~~~

Collector có thể bổ sung metadata từ runtime như namespace, Pod, node hoặc cluster. Với Kubernetes, processor phù hợp có thể liên kết telemetry với metadata của Pod dựa trên connection hoặc resource attributes. Cần kiểm tra quyền truy cập API Kubernetes và chỉ thu thập các thuộc tính cần thiết.

Owner thường phù hợp hơn khi được tra từ catalog hoặc routing service thay vì cố nhúng vào mọi metric. Nếu enrichment thực hiện ở ingest, cần kiểm soát cache và cập nhật owner khi catalog thay đổi. Nếu enrichment thực hiện lúc query hoặc alert routing, cần bảo đảm lookup nhanh và có fallback rõ.

### Tránh làm sai nguồn gốc telemetry

Collector có thể bổ sung metadata nhưng không nên ghi đè service identity do nguồn tin cậy cung cấp bằng một giá trị suy đoán. Nếu service.name thiếu, có thể đưa telemetry vào nhóm unmapped để xử lý. Nếu service.name không khớp catalog, cần phát hiện và thông báo owner của pipeline hoặc nhóm Platform.

Mọi bước enrichment cần có quy tắc kiểm tra, ghi nhận lỗi và version cấu hình. Khi một processor thay đổi cách ánh xạ environment, cần biết từ thời điểm nào dữ liệu mới dùng quy tắc mới.

## Liên kết log, metric và trace

### Logs: sự kiện chi tiết có ngữ cảnh

Log nên có timestamp, severity, message và các trường giúp xác định service, environment, version cùng request hoặc trace liên quan. Với log có cấu trúc, nên dùng tên trường nhất quán và tránh nhúng mọi metadata vào chuỗi tự do.

Ví dụ JSON log:

~~~json
{
  "timestamp": "2026-12-01T03:04:22Z",
  "severity": "ERROR",
  "service.name": "orders-api",
  "service.namespace": "commerce",
  "service.version": "2.8.0",
  "deployment.environment.name": "production",
  "service.id": "svc-commerce-orders-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Database connection timed out"
}
~~~

Tên trường log thực tế phụ thuộc logger và backend. Nếu sử dụng OpenTelemetry Logs, trace context có thể được lưu trong các trường chuẩn của log record; nếu xuất JSON, cần quy định mapping nhất quán.

Không ghi password, token, connection string đầy đủ, dữ liệu cá nhân hoặc payload nhạy cảm chỉ để tăng khả năng tìm kiếm. Log cần được lọc và phân quyền theo độ nhạy.

### Metrics: số liệu tổng hợp theo service và environment

Metric giúp theo dõi xu hướng và ngưỡng vận hành. Những chiều dữ liệu thường hữu ích gồm service, environment, region và một số thuộc tính workload có cardinality giới hạn.

Ví dụ, metric request count có thể được nhóm theo service.name, deployment.environment.name và HTTP status class. Nhờ đó, dashboard có thể so sánh tỷ lệ lỗi của orders-api ở staging và production.

Không nên đưa các giá trị thay đổi liên tục như request ID, user ID, raw URL chứa ID đơn hàng hoặc commit SHA vào metric labels. Mỗi tổ hợp label tạo một time series; cardinality cao có thể làm tăng chi phí lưu trữ và làm query chậm. Dữ liệu chi tiết nên nằm trong log hoặc trace. Exemplars có thể cung cấp liên kết từ một điểm metric tới trace tương ứng mà không cần biến trace ID thành label của mọi time series.

### Traces: đường đi của một request qua nhiều service

Trace phân rã một request thành các span qua service và dependency. Để trace có ý nghĩa, các service cần truyền trace context qua ranh giới HTTP, gRPC hoặc message. W3C Trace Context với traceparent là một cơ chế phổ biến để truyền ngữ cảnh.

Mỗi span nên mang resource metadata của service phát ra nó và các span attributes phù hợp với thao tác. Khi trace đi qua orders-api, catalog-api và database adapter, người điều tra có thể xác định service nào tạo độ trễ và environment nào bị ảnh hưởng.

Không phải mọi request đều được lấy mẫu. Sampling có thể làm trace không đầy đủ, vì vậy dashboard và hướng dẫn điều tra cần giải thích sampling policy. Với lỗi nghiêm trọng, tail-based sampling có thể ưu tiên giữ trace có lỗi hoặc latency cao nếu kiến trúc collector hỗ trợ.

### Tương quan ba tín hiệu

Một quy trình điều tra phổ biến:

1. Alert cho biết error rate của orders-api trong production vượt ngưỡng.
2. Dashboard hiển thị khoảng thời gian và deployment version liên quan.
3. Người vận hành mở log đã lọc theo service, environment và thời gian.
4. Một log record có trace ID dẫn tới trace phân tán.
5. Trace chỉ ra span gọi database bị timeout.
6. Service catalog cho biết owner của orders-api và owner của database dependency.
7. Deployment view cho biết cấu hình connection pool vừa thay đổi ở release gần nhất.

Các liên kết này giảm thời gian chuyển giữa nhiều công cụ và giúp nhóm đi từ triệu chứng tới phạm vi nguyên nhân khả dĩ.

## Thiết kế dashboard theo service và environment

### Trang tổng quan service

Một trang service trong Developer Portal nên là điểm vào chung cho thông tin vận hành. Có thể hiển thị:

- Tên, mô tả, owner, system và tier.
- Các environment đang có deployment.
- Phiên bản, commit và deployment ID theo từng environment.
- Health summary và thời điểm cập nhật cuối.
- Request rate, error rate, latency và saturation.
- Dependency cùng trạng thái liên quan.
- Cảnh báo đang mở và lịch sử incident.
- Liên kết tới log, trace, dashboard chi tiết và runbook.

Thông tin owner nên lấy từ catalog. Nếu service chưa có owner hoặc mapping telemetry không hợp lệ, trang cần hiển thị rõ trạng thái cần bổ sung metadata thay vì gán mặc định.

### Dashboard so sánh môi trường

Dashboard so sánh giúp phát hiện lỗi chỉ xuất hiện ở một environment. Ví dụ, cùng một service version có error rate thấp ở staging nhưng cao ở production. Có thể xem thêm traffic volume, dependency endpoint, config revision, region và deployment time.

Không nên so sánh hai môi trường mà không xét khác biệt về traffic, dữ liệu và cấu hình. Một môi trường staging có ít traffic không chứng minh service chịu được tải production. Dashboard nên hiển thị những khác biệt quan trọng để người xem diễn giải đúng.

### Service map và dependency view

Service map có thể dựng từ quan hệ trong catalog, trace hoặc service mesh. Catalog thể hiện dependency đã khai báo; trace thể hiện đường đi quan sát được trong một khoảng thời gian; service mesh có thể cung cấp thông tin kết nối ở runtime.

Ba nguồn có thể khác nhau. Một dependency được khai báo có thể chưa có traffic trong khoảng quan sát; một kết nối quan sát được có thể là health check hoặc telemetry chứ không phải dependency nghiệp vụ. Portal nên phân biệt declared và observed relationship, kèm thời điểm dữ liệu.

Khi có sự cố, service map giúp xác định dependency phía sau hoặc consumer phía trước. Quyền xem topology cần được kiểm soát vì nó có thể tiết lộ cấu trúc nội bộ.

## Định tuyến cảnh báo theo service owner và environment

### Alert cần có nhãn định danh

Một alert có thể mang các thuộc tính:

- service ID hoặc service name.
- environment.
- severity.
- alert rule hoặc SLI liên quan.
- deployment/release ID nếu có.
- owner hoặc routing key.
- runbook reference.

Owner có thể được bổ sung từ catalog hoặc alert routing service. Nên dùng service ID ổn định làm khóa ánh xạ. Không nên định tuyến chỉ dựa vào tên hiển thị hoặc chuỗi hostname.

### Phân biệt cảnh báo theo môi trường

Một lỗi ở development thường không cần paging như lỗi production. Có thể áp dụng chính sách:

| Environment | Cách xử lý tham khảo |
|---|---|
| development | Hiển thị trên dashboard hoặc thông báo cho người tạo workspace |
| test | Gắn với pipeline/test result, thường không paging on-call |
| preview | Gửi trạng thái tới PR hoặc owner của change, có TTL |
| staging | Thông báo cho nhóm release/QA khi ảnh hưởng release gate |
| production | Định tuyến theo severity, service owner và on-call policy |

Đây là quy ước tham khảo. Tổ chức cần định nghĩa severity, thời gian phản hồi và escalation phù hợp với dịch vụ. Không nên chỉ dựa vào environment để quyết định mức nghiêm trọng; một hệ thống test dùng chung có thể ảnh hưởng nhiều nhóm và cần cảnh báo nhanh.

### Routing và escalation

Alert router có thể thực hiện:

1. Đọc service ID và environment từ alert labels.
2. Tra owner và on-call destination từ catalog hoặc routing directory.
3. Áp dụng severity và thời gian hoạt động.
4. Gửi tới kênh phù hợp.
5. Chuyển cấp nếu alert không được acknowledge theo chính sách.
6. Ghi lại routing decision và destination đã chọn.

Nếu không tìm được owner, alert không nên bị loại bỏ. Có thể chuyển tới nhóm Platform hoặc hàng đợi ownership-unmapped để xử lý. Cần theo dõi số lượng alert không có owner vì đây là dấu hiệu chất lượng metadata kém.

### Tránh alert fatigue

Nhiều alert trùng lặp hoặc không có hành động rõ sẽ khiến người trực bỏ qua cảnh báo. Nên dùng alert dựa trên triệu chứng ảnh hưởng người dùng hoặc SLO, gom nhóm theo service/environment và liên kết với runbook.

Không nên tạo một alert cho mọi metric. Metric có thể dùng để phân tích; alert cần biểu thị điều kiện cần hành động. Alert rule cũng cần owner, mô tả, severity, cửa sổ đánh giá và điều kiện resolve rõ ràng.

## Đảm bảo chất lượng metadata và phát hiện telemetry không được ánh xạ

### Kiểm tra metadata khi deploy

Platform có thể kiểm tra các trường bắt buộc trước khi cho phép deployment:

- Service ID tồn tại trong catalog.
- Owner hợp lệ và còn hoạt động.
- Environment nằm trong vocabulary được hỗ trợ.
- Service name khớp với catalog binding.
- Version hoặc artifact digest được cung cấp.
- Deployment ID được tạo và liên kết với release.

Không phải mọi workload tạm thời đều cần đăng ký như service độc lập, nhưng chúng cần có parent service hoặc owner reference để định tuyến và quản lý vòng đời.

### Theo dõi unmapped telemetry

Collector hoặc backend có thể phát hiện telemetry thiếu service.name, environment không hợp lệ hoặc service ID không tìm thấy trong catalog. Nên đưa các bản ghi này vào một nhóm riêng và tạo báo cáo theo source, repository, namespace hoặc deployment.

Một quy trình khắc phục:

1. Xác định nguồn telemetry và workload phát ra.
2. Kiểm tra instrumentation và deployment metadata.
3. Đối chiếu service identity với catalog.
4. Sửa pipeline/template hoặc collector mapping ở nguồn.
5. Xác minh telemetry mới được gắn đúng.
6. Theo dõi tỷ lệ unmapped giảm sau thay đổi.

Không nên âm thầm gán mọi telemetry thiếu metadata vào một service mặc định. Cách đó khiến dashboard có vẻ đầy đủ nhưng dữ liệu không còn đáng tin.

### Quản lý thay đổi tên và chuyển ownership

Khi service đổi tên, cần giữ alias hoặc mapping từ ID cũ tới ID mới trong thời gian chuyển đổi. Khi owner thay đổi, catalog và routing directory cần cập nhật theo effective time. Dashboard lịch sử nên giữ service identity và owner context phù hợp với thời điểm phát sinh.

Nếu thay đổi environment naming, cần migration truy vấn và dashboard. Nếu không, metric lịch sử có thể bị chia thành nhiều nhóm như prod và production, làm sai biểu đồ xu hướng.

## Bảo mật và quyền riêng tư của telemetry

Telemetry có thể chứa URL, user identifiers, payload, stack trace, database statement hoặc thông tin topology. Liên kết metadata không có nghĩa mọi người dùng đều được xem mọi dữ liệu.

Các nguyên tắc nên áp dụng:

- Phân quyền theo service, team, environment và loại dữ liệu.
- Tách quyền xem dashboard tổng quan khỏi quyền đọc log/trace chi tiết.
- Không thu thập secret, access token, password hoặc payload nhạy cảm.
- Mask hoặc loại bỏ dữ liệu cá nhân trước khi lưu nếu không cần cho mục đích vận hành.
- Mã hóa telemetry khi truyền và khi lưu.
- Giới hạn retention theo loại dữ liệu và yêu cầu tổ chức.
- Audit việc truy cập log, trace và dashboard nhạy cảm khi cần.
- Bảo vệ collector credentials và quyền truy cập metadata API.
- Giới hạn cardinality và tránh đưa thông tin nhạy cảm vào metric labels.

Một developer có thể xem error rate production của service mình nhưng không nhất thiết có quyền đọc request payload chứa dữ liệu khách hàng. Portal phải truyền quyền truy cập nhất quán tới backend observability, không chỉ ẩn liên kết ở giao diện.

## Ví dụ xuyên suốt: liên kết telemetry của orders-api

Giả sử orders-api chạy trên Kubernetes ở staging và production, do team-commerce sở hữu. Ứng dụng phát log, metric và trace qua OpenTelemetry Collector.

**1. Định danh service:** Catalog có service ID svc-commerce-orders-api, service name orders-api, namespace commerce và owner team-commerce. Deployment pipeline cung cấp version 2.8.0, commit SHA và deployment ID cho từng environment.

**2. Gắn resource metadata:** Ứng dụng khai báo service.name, service.namespace và service.version. Deployment manifest cung cấp deployment.environment.name cùng service.id. Kubernetes metadata processor bổ sung namespace, cluster và Pod identity.

**3. Thu thập telemetry:** Collector nhận OTLP, chuẩn hóa thuộc tính, bổ sung runtime metadata và lọc trường nhạy cảm. Log record giữ trace ID/span ID; metric dùng nhãn service và environment có cardinality giới hạn; trace truyền context qua catalog-api và database adapter.

**4. Ánh xạ owner:** Portal và alert router tra service ID trong catalog để tìm team-commerce và on-call destination. Owner không cần được lặp lại trong mọi metric series.

**5. Hiển thị:** Trang orders-api cho thấy staging và production riêng biệt, cùng version, deployment ID, health summary, dependency và liên kết dashboard. Người xem có thể lọc log/trace theo quyền.

**6. Cảnh báo:** Error rate production vượt ngưỡng SLO. Alert mang service ID, environment và severity. Router gửi tới on-call của team-commerce, kèm runbook và dashboard. Một cảnh báo test không paging production on-call.

**7. Khắc phục metadata:** Một Pod mới phát telemetry thiếu environment. Collector đưa dữ liệu vào nhóm unmapped; Platform phát hiện deployment template thiếu binding, sửa template và xác minh telemetry sau đó được gắn đúng.

Sơ đồ dưới đây thể hiện mối liên kết giữa catalog, runtime metadata và observability:

~~~mermaid
flowchart TD
    Catalog[Service Catalog: service ID and owner] --> Map[Identity and ownership mapping]
    Deploy[Deployment pipeline: version and environment] --> Runtime[Application runtime]
    Runtime --> SDK[OpenTelemetry SDK]
    K8s[Kubernetes metadata] --> Collector[OpenTelemetry Collector]
    SDK --> Collector
    Collector --> Backend[Logs, metrics and traces backend]
    Map --> Portal[Developer Portal]
    Backend --> Portal
    Backend --> Alerts[Alert router]
    Map --> Alerts
    Alerts --> OnCall[Service owner / on-call]
~~~

## Đo lường chất lượng liên kết telemetry

Đội Platform cần theo dõi chất lượng metadata, khả năng truy vấn và hiệu quả định tuyến, không chỉ tổng số telemetry đã ingest.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Service identity coverage | Tỷ lệ telemetry có service identity hợp lệ | Phát hiện service thiếu metadata |
| Environment coverage | Tỷ lệ telemetry có environment canonical | Phát hiện dữ liệu không phân biệt được môi trường |
| Catalog mapping success | Tỷ lệ service ID ánh xạ được tới entity | Đo chất lượng tích hợp catalog |
| Ownership coverage | Tỷ lệ service có owner hợp lệ | Phát hiện service chưa có nhóm chịu trách nhiệm |
| Unmapped telemetry rate | Tỷ lệ tín hiệu thiếu hoặc sai mapping | Theo dõi lỗi instrumentation và collector |
| Telemetry freshness | Độ trễ từ lúc phát sinh tới lúc hiển thị | Đánh giá khả năng quan sát gần thời gian thực |
| Alert routing success | Tỷ lệ alert được định tuyến tới destination hợp lệ | Phát hiện routing rule hoặc ownership lỗi |
| Trace-log correlation rate | Tỷ lệ log/trace có thể liên kết khi cần | Đánh giá khả năng điều tra request |
| Metric cardinality | Số time series và tốc độ tăng | Kiểm soát chi phí và hiệu năng backend |
| Time to identify owner | Thời gian xác định nhóm chịu trách nhiệm | Đo hiệu quả của catalog integration |

Không nên tối ưu coverage bằng cách gán metadata giả hoặc owner mặc định. Một tỷ lệ mapping cao nhưng sai có thể nguy hiểm hơn việc đánh dấu rõ dữ liệu chưa được ánh xạ. Nên đo cả độ chính xác, freshness và khả năng xử lý các trường hợp unmapped.

## Những sai lầm thường gặp

- **Dùng Pod name làm service identity**: Pod thay đổi liên tục và làm dữ liệu phân mảnh. Hãy dùng service name ổn định, tách instance ID.
- **Mỗi nhóm tự đặt tên environment**: dashboard bị chia thành prod, prd, production và live. Hãy chuẩn hóa vocabulary.
- **Hard-code owner trong ứng dụng**: ownership lỗi thời sau khi bàn giao. Hãy lấy owner từ catalog hoặc routing directory.
- **Suy owner từ namespace hoặc hostname**: quan hệ không luôn một-một. Hãy dùng service ID và mapping có kiểm tra.
- **Gộp environment với region hoặc cluster**: không phân biệt được production ở nhiều vùng. Hãy lưu từng chiều riêng.
- **Đưa request ID hoặc user ID vào metric labels**: cardinality tăng nhanh. Hãy dùng log/trace và exemplars cho liên kết chi tiết.
- **Dùng cùng một status cho deployment và health**: deploy hoàn tất có thể bị hiểu nhầm là service khỏe. Hãy tách trạng thái rollout và sức khỏe runtime.
- **Không truyền trace context qua service boundary**: trace bị đứt khi đi qua dependency. Hãy chuẩn hóa propagation.
- **Định tuyến mọi cảnh báo tới service owner**: cảnh báo test có thể làm nhiễu on-call production. Hãy xét environment, severity và alert purpose.
- **Gán owner mặc định cho telemetry unmapped**: che giấu lỗi metadata. Hãy đưa vào hàng đợi unmapped và xử lý tại nguồn.
- **Không lưu lịch sử ownership**: điều tra sự cố cũ có thể quy trách nhiệm sai. Hãy lưu effective time hoặc routing decision.
- **Mở quyền đọc toàn bộ log/trace qua Portal**: có thể lộ dữ liệu nhạy cảm. Hãy áp dụng quyền ở backend observability.

## Checklist liên kết tín hiệu quan sát

- [ ] Service có định danh ổn định trong catalog.
- [ ] service.name và service.namespace theo quy ước chung.
- [ ] service.version gắn với release hoặc artifact đã triển khai.
- [ ] deployment.environment.name dùng vocabulary canonical.
- [ ] Service instance, workload, deployment, cluster và region được phân biệt.
- [ ] service.id hoặc khóa mapping liên kết telemetry với catalog.
- [ ] Owner được lấy từ nguồn sự thật và có lịch sử thay đổi khi cần.
- [ ] On-call destination được quản lý riêng với service owner.
- [ ] Resource attributes và span attributes được dùng đúng ngữ nghĩa.
- [ ] Collector enrichment có quy tắc ưu tiên, quyền và xử lý unmapped.
- [ ] Logs, metrics và traces có thể tương quan bằng trace context.
- [ ] Metric labels có cardinality giới hạn.
- [ ] Dashboard cho phép lọc theo service và environment, có version/deployment context.
- [ ] Alert routing xét service, environment, severity và owner.
- [ ] Có quy trình phát hiện và khắc phục telemetry thiếu hoặc sai metadata.
- [ ] Quyền đọc telemetry, masking và retention phù hợp với độ nhạy dữ liệu.

Liên kết tín hiệu quan sát với dịch vụ, chủ sở hữu và môi trường giúp telemetry trở thành ngữ cảnh vận hành có thể hành động. Khi service identity ổn định, environment được chuẩn hóa, ownership lấy từ catalog và log/metric/trace được tương quan, lập trình viên có thể tìm đúng thông tin còn đội Platform định tuyến cảnh báo và cải thiện chất lượng dữ liệu trên toàn nền tảng.
