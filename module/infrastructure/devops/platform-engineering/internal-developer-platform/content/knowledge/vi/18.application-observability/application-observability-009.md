# Phân định nền tảng quan sát dùng chung với trách nhiệm theo dõi nghiệp vụ

## 1. Vì sao cần phân định trách nhiệm observability?

Internal Developer Platform (IDP) thường cung cấp một nền tảng quan sát dùng chung để các nhóm gửi log, metric, trace và sự kiện vận hành tới nơi lưu trữ, tìm kiếm và phân tích tập trung. Nền tảng có thể cung cấp agent, collector, SDK, dashboard mẫu, alert routing, truy vấn và tích hợp với hệ thống quản lý sự cố.

Tuy nhiên, có nền tảng thu thập telemetry không đồng nghĩa dịch vụ đã được quan sát đầy đủ. Chỉ nhóm phát triển mới hiểu một request nghiệp vụ được xem là thành công khi nào, một giao dịch bị treo có ảnh hưởng gì, hoặc một hàng đợi tăng backlog ở mức nào sẽ làm trễ cam kết với khách hàng. Nếu đội nền tảng phải tự định nghĩa mọi chỉ số nghiệp vụ, họ thiếu ngữ cảnh. Nếu mỗi nhóm tự triển khai toàn bộ hệ thống thu thập và lưu trữ, tổ chức dễ có nhiều công cụ, cách đặt tên và mức bảo vệ dữ liệu không nhất quán.

Vì vậy, cần phân định rõ hai lớp trách nhiệm:

- **Nền tảng observability dùng chung** cung cấp khả năng kỹ thuật, tiêu chuẩn, tích hợp, bảo vệ dữ liệu và vận hành hệ thống telemetry.
- **Đội sở hữu dịch vụ và sản phẩm** chịu trách nhiệm về ý nghĩa nghiệp vụ, instrumentation của ứng dụng, SLI/SLO, cảnh báo, dashboard, runbook và phản ứng khi dịch vụ gây ảnh hưởng người dùng.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP giúp hai lớp này gặp nhau qua template, service catalog, telemetry contract và workflow. Nền tảng giảm công việc lặp lại; đội dịch vụ vẫn sở hữu hiểu biết và quyết định về hành vi mà họ cung cấp.

## 2. Phân biệt observability platform và business monitoring

Hai khái niệm có liên quan nhưng trả lời những câu hỏi khác nhau.

**Observability platform** trả lời: telemetry có được thu thập, truyền, lưu trữ, truy vấn và bảo vệ đáng tin cậy không? Ví dụ, collector có nhận log không, trace có được liên kết qua các service không, metric có thể truy vấn không, dữ liệu có tuân theo retention và access policy không?

**Business monitoring** trả lời: dịch vụ có thực hiện đúng chức năng và đáp ứng cam kết với người dùng không? Ví dụ, tỷ lệ đơn hàng được xác nhận trong một phút là bao nhiêu, thanh toán thành công có giảm không, backlog giao hàng có vượt ngưỡng gây trễ cam kết không?

| Khía cạnh | Nền tảng observability dùng chung | Đội dịch vụ/sản phẩm |
|---|---|---|
| Mục tiêu | Cung cấp khả năng telemetry dùng chung, tin cậy và an toàn | Hiểu và duy trì sức khỏe kỹ thuật lẫn nghiệp vụ của dịch vụ |
| Thu thập | Collector, agent, pipeline, transport và buffering | Instrumentation ứng dụng và chọn sự kiện có ý nghĩa |
| Chuẩn hóa | Schema, resource attributes, naming conventions và SDK hỗ trợ | Định nghĩa metric, event và trace span theo nghiệp vụ |
| Lưu trữ | Backend, partition, retention, backup và capacity | Chọn dữ liệu cần giữ theo mục đích điều tra và cam kết dịch vụ |
| Truy vấn | Query engine, API và khả năng khám phá | Query phục vụ câu hỏi vận hành và nghiệp vụ cụ thể |
| Dashboard | Mẫu dùng chung và khả năng hiển thị | Dashboard theo service, user journey và business outcome |
| Alerting | Engine, routing, deduplication và notification integration | Điều kiện cảnh báo, mức độ nghiêm trọng, owner và hành động |
| SLO | Có thể cung cấp công cụ tính toán và báo cáo | Định nghĩa SLI/SLO phù hợp với người dùng và sản phẩm |
| Incident | Vận hành hệ thống observability và hỗ trợ telemetry | Chẩn đoán, khắc phục và truyền thông về sự cố dịch vụ |
| Chi phí | Đơn giá, quota, capacity và tối ưu pipeline chung | Chọn telemetry có giá trị, tránh dữ liệu dư thừa hoặc cardinality cao |

Đội nền tảng có thể cung cấp mẫu SLO và alert rule, nhưng service owner cần xác nhận các ngưỡng đó phản ánh tác động thực tế. Một dashboard chung không thể thay thế dashboard nghiệp vụ của từng sản phẩm.

## 3. Trách nhiệm của đội nền tảng observability

Đội nền tảng chịu trách nhiệm vận hành khả năng quan sát như một sản phẩm nội bộ. Người dùng cần biết cách tích hợp, mức dịch vụ được cung cấp, giới hạn, chi phí và nơi nhận hỗ trợ.

### 3.1. Cung cấp đường thu thập telemetry

Đội nền tảng triển khai và duy trì collector, agent, gateway hoặc SDK wrapper phù hợp với môi trường. Họ định nghĩa cách ứng dụng gửi log, metric, trace và event, cách buffer khi backend gián đoạn, cách retry và cách xử lý khi telemetry không thể tiếp nhận.

Đường thu thập cần có health check, capacity monitoring, kiểm soát backpressure và cơ chế giảm tải. Nếu backend chậm, collector không nên làm ứng dụng chính bị treo hoặc cạn tài nguyên. Telemetry thường phải được gửi bất đồng bộ, có giới hạn buffer và chính sách drop ưu tiên rõ ràng.

### 3.2. Vận hành backend và khả năng truy vấn

Đội nền tảng quản lý ingestion endpoint, storage, index, query engine, dashboard service và các thành phần liên quan. Họ chịu trách nhiệm về availability, latency, capacity, backup/restore, upgrade và disaster recovery của chính hệ thống observability.

Họ cũng công bố retention theo loại dữ liệu, giới hạn truy vấn, quota ingest, kích thước payload và cách truy cập dữ liệu cũ. Các giới hạn này cần minh bạch để đội dịch vụ thiết kế instrumentation và điều tra sự cố phù hợp.

### 3.3. Cung cấp tiêu chuẩn và công cụ tích hợp

Đội nền tảng duy trì schema telemetry, quy ước tên, resource attributes bắt buộc, SDK được hỗ trợ, instrumentation library và template dashboard cơ bản. Các chuẩn cần đủ ổn định để nhiều ngôn ngữ và runtime có thể tích hợp.

Họ có thể cung cấp thư viện cho correlation ID, trace context propagation, structured logging và metric export. Tuy nhiên, thư viện chung không thể tự suy ra ý nghĩa của `order_confirmed`, `payment_authorized` hay `shipment_delayed`; đội sản phẩm cần định nghĩa các sự kiện này.

### 3.4. Bảo mật và quản trị dữ liệu telemetry

Đội nền tảng triển khai xác thực, phân quyền theo tenant/service/team, mã hóa khi truyền và khi lưu, audit truy cập, retention và cơ chế xử lý dữ liệu nhạy cảm. Họ cần cung cấp hướng dẫn về dữ liệu không được gửi vào log, trace hoặc metric label.

Nếu backend hỗ trợ nhiều mức phân loại dữ liệu, nền tảng cần công bố nơi lưu và quyền truy cập cho từng loại. Việc có quyền xem dashboard không mặc nhiên đồng nghĩa có quyền xem payload log hoặc trace chứa dữ liệu nhạy cảm.

### 3.5. Đo chất lượng của chính nền tảng

Đội observability phải tự quan sát hệ thống của mình. Các chỉ số gồm ingest success, dropped telemetry, queue lag, collector availability, query latency, storage growth, retention compliance, cost per volume và thời gian khắc phục lỗi backend.

Nếu telemetry pipeline bị mất dữ liệu, đội dịch vụ cần biết khoảng thời gian hoặc phạm vi bị ảnh hưởng để đánh giá mức độ tin cậy của dashboard và alert trong incident.

## 4. Trách nhiệm của service owner và đội phát triển

Đội sở hữu dịch vụ chịu trách nhiệm làm cho ứng dụng phát ra telemetry phản ánh đúng hành vi mà họ cần vận hành.

### 4.1. Instrumentation theo ngữ cảnh ứng dụng

Service owner chọn điểm đo trong code: request bắt đầu/kết thúc, dependency call, message publish/consume, retry, cache hit/miss và các bước quan trọng trong workflow. Họ cần gắn service identity, version, environment và trace context để dữ liệu có thể được phân tích theo phiên bản và môi trường.

Instrumentation cần có chủ đích. Ghi mọi biến hoặc toàn bộ payload vào log không làm ứng dụng dễ quan sát hơn; nó có thể tăng chi phí, làm lộ dữ liệu và khiến tín hiệu quan trọng bị chìm trong nhiễu.

### 4.2. Định nghĩa SLI và SLO

Đội dịch vụ xác định các chỉ số mức dịch vụ (SLI) và mục tiêu (SLO) phù hợp với chức năng. Ví dụ:

- Availability: tỷ lệ request hợp lệ nhận được phản hồi thành công.
- Latency: tỷ lệ request hoàn tất dưới một ngưỡng thời gian.
- Correctness: tỷ lệ kết quả nghiệp vụ đúng theo quy tắc sản phẩm.
- Freshness: độ trễ từ khi sự kiện phát sinh tới khi consumer xử lý.
- Durability: tỷ lệ dữ liệu đã xác nhận được bảo toàn theo cam kết.

Không phải metric kỹ thuật nào cũng là SLI. CPU usage có thể giúp chẩn đoán nguyên nhân nhưng người dùng thường quan tâm request có hoàn tất đúng hạn hay không. SLO phải được định nghĩa bằng cửa sổ đo, population, điều kiện loại trừ và cách tính rõ ràng.

### 4.3. Xây dựng cảnh báo có hành động

Đội dịch vụ chịu trách nhiệm chọn tín hiệu cần cảnh báo, ngưỡng, mức độ nghiêm trọng, owner và hành động tiếp theo. Alert nên phản ánh triệu chứng ảnh hưởng người dùng hoặc nguy cơ sắp vi phạm SLO, không chỉ phản ánh mọi thay đổi metric.

Mỗi cảnh báo cần liên kết tới dashboard, runbook và service owner. Nếu một alert không có hành động cụ thể hoặc thường xuyên không cần xử lý, đội sở hữu cần điều chỉnh hoặc loại bỏ nó.

### 4.4. Duy trì dashboard và runbook

Đội dịch vụ duy trì dashboard cho health, traffic, errors, latency, saturation, dependency và business flow. Họ cũng viết runbook để người trực biết cách xác minh, giảm thiểu, rollback hoặc liên hệ đúng owner.

Nền tảng có thể cung cấp dashboard mẫu và runbook template; nội dung cuối cùng phải phản ánh kiến trúc, dependency và quy trình thực tế của dịch vụ.

### 4.5. Phản ứng với sự cố

Service owner chịu trách nhiệm phân loại mức độ ảnh hưởng, điều tra, giảm thiểu, phục hồi và cập nhật incident. Họ cần xác định telemetry nào đáng tin cậy, có khoảng trống thu thập hay không và business impact là gì. Đội nền tảng observability hỗ trợ khi nguyên nhân nằm ở collector, storage, query, routing hoặc dữ liệu bị mất trên pipeline chung.

## 5. Trách nhiệm của product owner và business owner

Một số chỉ số chỉ có ý nghĩa khi hiểu quy tắc sản phẩm và hành trình người dùng. Product owner, domain owner hoặc business owner cần xác nhận định nghĩa sự kiện và kết quả nghiệp vụ.

Ví dụ với luồng đơn hàng, “order created” có thể chỉ có nghĩa request đã được tiếp nhận, còn “order confirmed” có thể yêu cầu thanh toán và tồn kho đã được xác nhận. Nếu hai nhóm dùng cùng một tên metric nhưng định nghĩa khác nhau, dashboard sẽ đưa ra kết luận sai.

Business owner cần phối hợp với service team để xác định:

- Sự kiện nào đánh dấu một bước nghiệp vụ thực sự hoàn tất.
- Mẫu số và tử số của conversion hoặc success rate.
- Những trường hợp hợp lệ bị loại khỏi phép đo.
- Ngưỡng trễ hoặc lỗi gây ảnh hưởng khách hàng.
- Phân đoạn cần theo dõi như kênh, loại sản phẩm hoặc khu vực, trong giới hạn bảo vệ dữ liệu.
- Owner có quyền quyết định khi chỉ số nghiệp vụ suy giảm.

Product team không nhất thiết vận hành collector hoặc backend, nhưng phải chịu trách nhiệm về ý nghĩa và chất lượng của business KPI. Service team chịu trách nhiệm instrument và duy trì đường dữ liệu để KPI được tính đúng.

## 6. Ma trận trách nhiệm và cơ chế phối hợp

Ranh giới có thể được thể hiện qua ma trận trách nhiệm. Một tổ chức có thể điều chỉnh vai trò theo quy mô, nhưng cần tránh để một capability không có owner.

| Hoạt động | Observability platform team | Service team | Product/business owner |
|---|---|---|---|
| Collector, ingestion và storage | Chịu trách nhiệm chính | Tích hợp và cung cấp feedback | Được thông tin về mức dịch vụ |
| Telemetry schema chung | Định nghĩa và duy trì chuẩn | Áp dụng và đề xuất mở rộng | Xác nhận ngữ nghĩa business event khi liên quan |
| Instrumentation ứng dụng | Cung cấp SDK và hướng dẫn | Chịu trách nhiệm chính | Cung cấp ngữ cảnh sự kiện nghiệp vụ |
| Resource attributes | Quy định trường bắt buộc | Gắn metadata chính xác | Xác nhận domain dimensions cần thiết |
| Technical SLI/SLO | Cung cấp công cụ/mẫu | Định nghĩa và chịu trách nhiệm | Tham vấn mức cam kết với người dùng |
| Business KPI | Cung cấp pipeline và khả năng truy vấn | Instrument dữ liệu nguồn | Định nghĩa và sở hữu ý nghĩa KPI |
| Alert rule | Cung cấp engine và routing | Định nghĩa alert cho dịch vụ | Xác định tác động nghiệp vụ và mức ưu tiên |
| Dashboard | Cung cấp nền tảng và template | Duy trì dashboard service | Duy trì góc nhìn sản phẩm/kinh doanh |
| Runbook | Cung cấp mẫu và liên kết công cụ | Viết và duy trì hướng dẫn xử lý | Xác nhận hành động ảnh hưởng nghiệp vụ |
| Incident service | Hỗ trợ khi nền tảng telemetry lỗi | Incident owner cho dịch vụ | Điều phối quyết định nghiệp vụ khi cần |
| Privacy và retention | Thực thi control chung | Không phát dữ liệu nhạy cảm trái phép | Xác định yêu cầu dữ liệu nghiệp vụ và tuân thủ |
| Chi phí telemetry | Quản lý backend, quota và đơn giá | Tối ưu instrumentation và volume | Ưu tiên dữ liệu có giá trị cho sản phẩm |

Điểm phối hợp quan trọng là telemetry contract. Nền tảng công bố schema và giới hạn; service team cam kết cung cấp trường và tín hiệu; product owner xác nhận định nghĩa sự kiện. Khi một bên thay đổi, các consumer dashboard, alert và báo cáo cần được thông báo.

## 7. Thiết kế telemetry contract cho service catalog

IDP có thể yêu cầu mỗi service đăng ký một telemetry contract khi tạo dự án hoặc cập nhật service catalog. Contract mô tả dữ liệu nào được phát ra, ai sở hữu và cách sử dụng.

Các trường thường cần có:

- Service ID ổn định, owner team và môi trường.
- Runtime, version và repository.
- Các loại telemetry được hỗ trợ: logs, metrics, traces, events.
- Resource attributes bắt buộc.
- Metric hoặc event quan trọng và định nghĩa.
- SLI/SLO hoặc liên kết tới tài liệu tương ứng.
- Dashboard, alert và runbook URL.
- Phân loại dữ liệu, retention cần thiết và nhóm được quyền truy cập.
- Contact hoặc on-call ownership.

Ví dụ metadata khái niệm:

```yaml
apiVersion: platform.example/v1
kind: ObservabilityContract
metadata:
  service: order-status-api
  owner: team-commerce
spec:
  telemetry:
    logs: structured
    metrics: prometheus
    traces: otlp
  resourceAttributes:
    - service.name
    - service.version
    - deployment.environment
  serviceSignals:
    - name: http.server.request.duration
      purpose: request-latency
    - name: order.confirmation.success
      purpose: business-success
  links:
    dashboard: https://observe.example/services/order-status-api
    runbook: https://docs.example/order-status-api/runbook
  dataClassification: internal
```

Đây là ví dụ minh họa, không phải schema bắt buộc. IDP cần validate contract, kiểm tra owner và liên kết, đồng thời tránh yêu cầu các metric nghiệp vụ giống nhau cho những workload có chức năng khác nhau.

## 8. Chuẩn hóa telemetry nhưng không xóa mất ngữ nghĩa

Chuẩn chung giúp dữ liệu từ nhiều dịch vụ có thể truy vấn cùng cách. Các trường như `service.name`, `service.version`, `deployment.environment`, `cloud.region` và `k8s.namespace.name` hỗ trợ lọc và tương quan.

Tuy nhiên, chuẩn hóa không có nghĩa mọi metric phải dùng chung tên hoặc cùng định nghĩa. Nền tảng nên phân biệt:

- **Resource attributes:** mô tả service, process, host, container, cluster hoặc môi trường.
- **Instrumentation scope:** thư viện hoặc component tạo telemetry.
- **Metric attributes/labels:** chiều phân tích có giới hạn và được kiểm soát.
- **Trace attributes:** ngữ cảnh của span và dependency call.
- **Business event fields:** thuộc tính mô tả sự kiện theo domain.

Đội dịch vụ cần giữ tên và đơn vị metric nhất quán. Ví dụ latency nên có đơn vị rõ ràng; success count cần định nghĩa chính xác thế nào là thành công. Đội nền tảng có thể kiểm tra schema và convention nhưng không thể tự xác định logic nghiệp vụ trong code.

### 8.1. Cardinality và chi phí

Metric label có cardinality cao có thể làm tăng mạnh bộ nhớ và chi phí index. Không nên dùng request ID, user ID, email hoặc giá trị tùy ý làm label metric. Những giá trị có độ đa dạng lớn thường phù hợp hơn với log hoặc trace có kiểm soát.

Đội nền tảng nên đặt giới hạn, cảnh báo và hướng dẫn dimension được phép. Đội dịch vụ chịu trách nhiệm thiết kế label có cardinality hợp lý và kiểm tra volume trước khi mở rộng instrumentation.

### 8.2. Privacy và dữ liệu nhạy cảm

Log và trace có thể vô tình chứa access token, email, địa chỉ, nội dung request hoặc dữ liệu cá nhân. Nền tảng cần hỗ trợ filtering/redaction ở collector hoặc backend, nhưng service team vẫn phải tránh ghi dữ liệu nhạy cảm ngay từ nguồn.

Không gửi secret hoặc payload đầy đủ chỉ để thuận tiện debug. Hãy dùng correlation ID, resource reference hoặc dữ liệu đã được làm mờ. Quyền truy cập log/trace cần được phân tách theo service và nhóm; thời hạn lưu cần phù hợp với mục đích và policy.

## 9. Phân định technical monitoring và business monitoring

Một dịch vụ có thể khỏe về kỹ thuật nhưng thất bại về nghiệp vụ. Ví dụ API trả HTTP 200 nhưng đơn hàng không được xác nhận do một bước xử lý bị bỏ qua. Ngược lại, business KPI có thể giảm do nhu cầu thấp chứ không phải lỗi hệ thống.

Nên kết hợp nhiều lớp tín hiệu:

| Lớp tín hiệu | Ví dụ | Owner chính |
|---|---|---|
| Hạ tầng | CPU, memory, disk, network, pod restart | Platform/infra team và service team theo phạm vi |
| Ứng dụng | Request rate, error rate, latency, dependency failure | Service team |
| Workflow | Queue lag, job duration, retry, dead-letter count | Team sở hữu worker/workflow |
| Nghiệp vụ | Order confirmation rate, payment success, shipment delay | Product/business owner cùng service team |
| Trải nghiệm người dùng | Journey completion, page error, time-to-complete | Product team và frontend/service owners |

Technical alert giúp phát hiện nguyên nhân hoặc triệu chứng hệ thống. Business alert cho biết kết quả mà người dùng quan tâm đang suy giảm. Hai loại nên liên kết qua trace, correlation ID, service catalog và incident timeline để người xử lý đi từ tác động tới nguyên nhân.

## 10. Thiết kế SLI, SLO và alert ownership

SLI/SLO là trách nhiệm quan trọng của service owner vì họ hiểu hợp đồng với người dùng. Nền tảng có thể cung cấp công cụ tính toán, error budget và mẫu cảnh báo.

### 10.1. Chọn SLI phản ánh trải nghiệm

Ví dụ với API tra cứu trạng thái đơn hàng:

- Availability SLI: tỷ lệ request hợp lệ trả về kết quả đúng trong thời gian quy định.
- Latency SLI: tỷ lệ request hoàn tất dưới ngưỡng mục tiêu.
- Freshness SLI: tỷ lệ cập nhật trạng thái được phản ánh trong khoảng thời gian cam kết.
- Business SLI: tỷ lệ đơn hàng có trạng thái hợp lệ sau khi workflow hoàn tất.

Phải định nghĩa rõ request nào nằm trong mẫu số, cách xử lý request bị client hủy, lỗi do người dùng nhập sai và khoảng thời gian đo. Nếu định nghĩa không rõ, dashboard có thể cho kết quả khác nhau giữa các nhóm.

### 10.2. Alert theo triệu chứng và error budget

Alert nên kích hoạt khi có nguy cơ ảnh hưởng người dùng hoặc SLO, chẳng hạn error rate tăng nhanh, latency vượt mục tiêu trong một cửa sổ đủ dài hoặc error budget burn rate bất thường. Không nên gửi page cho mọi CPU spike ngắn nếu chưa có tác động.

Mỗi alert cần có:

- Owner hoặc on-call rotation.
- Severity và điều kiện kích hoạt rõ.
- Dashboard và query liên quan.
- Runbook với bước xác minh/mitigation.
- Hành động cần thực hiện và tiêu chí đóng alert.
- Cơ chế deduplication, grouping và escalation.

Đội nền tảng chịu trách nhiệm routing engine hoạt động; service owner chịu trách nhiệm nội dung và người nhận cảnh báo của dịch vụ.

## 11. Dashboard và runbook: dùng chung mẫu, giữ quyền sở hữu nội dung

Dashboard mẫu giúp nhóm mới có góc nhìn ban đầu, ví dụ RED (Rate, Errors, Duration) cho service request hoặc USE (Utilization, Saturation, Errors) cho tài nguyên. Nhưng mỗi dịch vụ cần bổ sung các panel phản ánh dependency và nghiệp vụ của mình.

Một bộ dashboard có thể gồm:

- **Platform overview:** sức khỏe collector, ingest, storage và query.
- **Service overview:** traffic, errors, latency, saturation và deployment version.
- **Dependency view:** database, queue, cache, external API và lỗi theo dependency.
- **Business view:** conversion, completion, freshness hoặc transaction outcome.
- **Release view:** thay đổi phiên bản, rollout, rollback và SLI trước/sau release.

Đội nền tảng cung cấp dashboard nền tảng và template; service team duy trì dashboard service/dependency; product owner xác nhận dashboard business phản ánh đúng định nghĩa.

Runbook cần được gắn với alert và service catalog. Nó phải nêu cách xác định triệu chứng, câu lệnh hoặc query được phép, bước giảm thiểu, điều kiện rollback, liên hệ owner và cách xác minh phục hồi. Runbook chung chỉ nên bao phủ thao tác nền tảng; thao tác nghiệp vụ cụ thể thuộc service team.

## 12. Mô hình phản ứng sự cố và chuyển giao trách nhiệm

Khi có alert, cần xác định nhanh sự cố nằm ở telemetry platform hay ở dịch vụ được quan sát.

1. **Xác nhận tín hiệu:** kiểm tra dashboard, alert payload, thời điểm và phạm vi.
2. **Kiểm tra telemetry pipeline:** xác minh collector, ingest, query và dữ liệu có bị trễ hoặc mất không.
3. **Xác định service owner:** tra service catalog, on-call và dependency graph.
4. **Đánh giá tác động:** xem technical SLI và business KPI, xác định người dùng hoặc luồng nghiệp vụ bị ảnh hưởng.
5. **Điều tra:** nối logs, metrics, traces, deployment events và operation history.
6. **Giảm thiểu/phục hồi:** service team thực hiện hành động thuộc dịch vụ; platform team xử lý lỗi backend telemetry hoặc shared capability.
7. **Xác minh:** kiểm tra SLI/SLO và business outcome phục hồi.
8. **Review:** ghi nguyên nhân, khoảng trống telemetry, thay đổi alert/runbook và action owner.

Nếu không có telemetry do pipeline chung bị lỗi, đội observability phải thông báo phạm vi dữ liệu bị ảnh hưởng. Service team không nên kết luận dịch vụ khỏe chỉ vì dashboard không có cảnh báo khi nguồn dữ liệu đang mất.

## 13. Đưa trách nhiệm observability vào IDP và golden path

IDP có thể tích hợp trách nhiệm vào quy trình tạo và vận hành dịch vụ:

- Template sinh logging, metric, tracing và health instrumentation cơ bản.
- Project metadata yêu cầu service ID, owner, runtime và environment.
- Service catalog lưu dashboard, alert, runbook và on-call links.
- CI kiểm tra telemetry contract, schema, secret leakage và naming conventions.
- Deployment workflow gắn version, environment và release event vào telemetry.
- Portal hiển thị trạng thái tích hợp, ingest health, SLO và owner.
- Policy kiểm tra service có owner, dashboard tối thiểu và alert routing trước khi promotion production khi tổ chức yêu cầu.
- Shared platform công bố quota, retention, cost và support model.

Không nên biến observability thành một checklist hình thức. Mỗi yêu cầu cần có lý do và người chịu trách nhiệm. Ví dụ, một scheduled job không cần dashboard HTTP request, nhưng cần job success, duration, freshness và retry signals.

## 14. Ví dụ xuyên suốt: quan sát dịch vụ xử lý đơn hàng

Nhóm Commerce sở hữu `order-status-api` và `order-event-worker`. Nền tảng observability cung cấp OpenTelemetry collector, log backend, metric store, trace backend, query API và alert routing.

**Nền tảng dùng chung:** collector nhận telemetry, gắn resource attributes chuẩn, áp dụng redaction, xác thực service identity và chuyển dữ liệu tới backend. Nền tảng duy trì retention, query, access policy và dashboard template. Nó cũng cảnh báo nếu collector drop dữ liệu hoặc ingest lag tăng.

**Đội service:** API instrument request duration, error và dependency call tới database. Worker instrument message received, processed, retried và processing duration. Cả hai truyền trace context qua message để có thể nối request ban đầu với tác vụ bất đồng bộ. Service team định nghĩa SLO cho latency và availability, tạo alert cho error rate, queue lag và job failure, rồi duy trì runbook.

**Product owner:** xác định “đơn hàng được xác nhận” là khi payment và inventory đều được xác nhận, chứ không phải khi API nhận request. Họ sở hữu KPI confirmation rate và thời gian từ lúc đặt hàng tới lúc xác nhận. Service team phát business event với schema đã thống nhất; pipeline observability lưu và cung cấp khả năng truy vấn.

**Khi xảy ra sự cố:** dashboard cho thấy API vẫn trả HTTP 200 nhưng business confirmation rate giảm và queue lag tăng. Trace liên kết request với worker cho thấy consumer retry nhiều lần do database timeout. Service team xử lý dependency và worker; đội observability hỗ trợ xác minh ingest và query backend vẫn hoạt động. Product owner đánh giá số đơn bị trễ và quyết định truyền thông nghiệp vụ.

| Tín hiệu | Nguồn | Owner định nghĩa | Hành động khi bất thường |
|---|---|---|---|
| Collector dropped spans | Collector metrics | Observability platform team | Điều tra pipeline, capacity và sampling |
| API request latency | Application instrumentation | Service team | Kiểm tra code, dependency và tài nguyên |
| Queue processing lag | Worker/broker telemetry | Worker owner | Kiểm tra consumer, throughput và retry |
| Order confirmation rate | Business events | Product owner cùng service team | Đánh giá tác động và xử lý luồng nghiệp vụ |
| Dashboard access denied | Access audit | Observability platform/security | Kiểm tra quyền và chính sách truy cập |

Ví dụ cho thấy một nền tảng telemetry duy nhất có thể phục vụ nhiều góc nhìn, nhưng mỗi tín hiệu cần owner chịu trách nhiệm về ý nghĩa và hành động.

## 15. Quản lý chi phí và chất lượng telemetry

Chi phí observability tăng theo volume, cardinality, retention và truy vấn. Nền tảng cần cung cấp quota và dữ liệu sử dụng; service team cần chọn tín hiệu có giá trị và tránh phát dữ liệu không cần thiết.

Các cách tối ưu:

- Sampling trace theo policy, đồng thời giữ trace cho lỗi hoặc transaction quan trọng khi phù hợp.
- Giảm metric label cardinality cao.
- Dùng log level hợp lý và tránh ghi payload lặp lại.
- Áp dụng retention theo loại dữ liệu và mục đích điều tra.
- Loại bỏ metric trùng, dashboard không còn owner và alert không có hành động.
- Cung cấp quota hoặc budget theo team/service với cảnh báo trước khi vượt.
- Đo tỷ lệ telemetry hữu ích so với volume ingest.

Không nên tối ưu chi phí bằng cách bỏ telemetry thiết yếu mà không đánh giá rủi ro. Nếu giảm sampling hoặc retention, cần xác định ảnh hưởng tới khả năng điều tra incident và yêu cầu kiểm toán.

## 16. Những sai lầm thường gặp

- **Cho rằng cài agent là đã có observability:** ứng dụng vẫn cần instrumentation, SLI, alert và owner rõ ràng.
- **Để đội nền tảng định nghĩa mọi business KPI:** họ không sở hữu ngữ nghĩa sản phẩm. Product owner và service team phải xác nhận định nghĩa.
- **Để từng nhóm tự vận hành toàn bộ telemetry stack:** gây trùng lặp và thiếu chuẩn. Nền tảng nên cung cấp ingestion, storage và query dùng chung.
- **Chỉ có dashboard kỹ thuật:** API có thể khỏe nhưng hành trình người dùng vẫn lỗi. Hãy bổ sung business signals.
- **Không gắn owner vào alert:** cảnh báo không được xử lý. Mỗi alert cần on-call và escalation rõ.
- **Dùng request ID hoặc user ID làm metric label:** cardinality và privacy risk tăng mạnh. Dùng log/trace có kiểm soát thay thế.
- **Ghi toàn bộ payload vào log:** có thể lộ dữ liệu và làm tăng chi phí. Hãy chọn trường cần thiết và redact.
- **Coi dashboard im lặng là dịch vụ khỏe:** pipeline telemetry có thể đang mất dữ liệu. Cần quan sát chính observability platform.
- **Dùng template chung cho mọi workload:** API, worker và batch job cần tín hiệu khác nhau. Hãy điều chỉnh theo hành vi.
- **Không cập nhật runbook và service catalog:** người trực không tìm được owner hoặc hướng dẫn đúng. Hãy quản lý như tài sản có vòng đời.

## 17. Kết luận

Nền tảng observability dùng chung chịu trách nhiệm cung cấp đường thu thập, lưu trữ, truy vấn, tiêu chuẩn, bảo mật, retention và độ tin cậy của telemetry. Đội sở hữu dịch vụ chịu trách nhiệm instrumentation theo ngữ cảnh, technical SLI/SLO, alert, dashboard, runbook và phản ứng sự cố của dịch vụ. Product hoặc business owner chịu trách nhiệm định nghĩa ý nghĩa của business event, KPI và mức tác động tới người dùng.

IDP kết nối các trách nhiệm này bằng telemetry contract, template, service catalog, CI checks và workflow vận hành. Khi mỗi lớp có owner rõ ràng, telemetry được chuẩn hóa nhưng vẫn giữ ngữ nghĩa, và dashboard kỹ thuật được liên kết với kết quả nghiệp vụ, tổ chức có thể dùng một nền tảng chung mà vẫn quan sát được điều thực sự quan trọng với từng sản phẩm.
