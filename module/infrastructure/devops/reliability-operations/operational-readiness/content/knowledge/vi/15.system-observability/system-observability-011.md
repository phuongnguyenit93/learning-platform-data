# Xác định cách chẩn đoán khi chính hệ thống quan sát bị gián đoạn

Khi dashboard ngừng cập nhật, log không xuất hiện hoặc cảnh báo không đến người trực, đội vận hành mất đi một phần công cụ thường dùng để chẩn đoán production. Một biểu đồ trống không chứng minh dịch vụ đã dừng; nó có thể cho thấy ứng dụng không phát telemetry, collector bị lỗi, đường truyền bị nghẽn, backend không ingest dữ liệu hoặc giao diện truy vấn đang gặp sự cố. Ngược lại, dashboard vẫn hiển thị dữ liệu cũ không có nghĩa hệ thống đang khỏe.

Hệ thống quan sát (observability platform) cũng là một hệ thống production với nhiều thành phần và phụ thuộc riêng: instrumentation trong ứng dụng, agent/collector, network, queue, ingestion endpoint, processor, storage, query engine, dashboard, rule evaluation và kênh thông báo. Nếu chính các thành phần này bị gián đoạn, đội cần một cách chẩn đoán độc lập, xác định điểm cuối cùng còn hoạt động, ước lượng khoảng telemetry bị thiếu và khôi phục có kiểm soát.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, khả năng chẩn đoán khi observability bị gián đoạn là một phần của readiness. Dịch vụ cần biết cách duy trì nhận biết tối thiểu về sức khỏe của mình ngay cả khi nền tảng telemetry gặp lỗi. Operational Readiness Review (ORR) cần kiểm tra failure domain, nguồn tín hiệu độc lập, cảnh báo giám sát chính hệ thống quan sát, chế độ suy giảm, runbook và bằng chứng diễn tập.

## 1. Phân biệt sự cố ứng dụng với sự cố observability

Khi telemetry biến mất, có ít nhất ba khả năng:

1. **Ứng dụng hoặc hạ tầng thực sự gặp sự cố:** process dừng, node mất kết nối, request lỗi hoặc dependency không hoạt động; telemetry có thể biến mất vì nguồn phát đã dừng.
2. **Đường telemetry bị gián đoạn:** ứng dụng vẫn phục vụ nhưng SDK, agent, collector, network hoặc backend không chuyển dữ liệu được.
3. **Cả hai cùng xảy ra:** ứng dụng suy giảm và telemetry pipeline cũng bị ảnh hưởng, khiến đội không có đủ dữ liệu để xác định phạm vi.

Không được kết luận “dịch vụ khỏe” chỉ vì không thấy alert; cũng không được kết luận “dịch vụ down” chỉ vì dashboard không có điểm mới. Cần xác minh bằng ít nhất một nguồn độc lập với pipeline đang nghi ngờ.

### 1.1. Những dấu hiệu dễ nhầm lẫn

| Triệu chứng | Có thể là lỗi observability | Có thể là lỗi ứng dụng/hạ tầng | Cách phân biệt ban đầu |
|---|---|---|---|
| Dashboard không có dữ liệu mới | Query backend, ingestion hoặc collector dừng | Instance hoặc node phát telemetry đã dừng | Kiểm tra synthetic request từ ngoài và heartbeat độc lập |
| Metrics đứng yên ở một giá trị | Scrape/export không cập nhật, timestamp bị trễ | Ứng dụng bị treo nhưng process vẫn tồn tại | So sánh probe bên ngoài, request thực và thời điểm sample |
| Log không xuất hiện | Agent/file tailer, buffer hoặc log backend lỗi | Ứng dụng không ghi log hoặc process không chạy | Kiểm tra log local, file descriptor, agent và log canary |
| Trace thiếu span | SDK/exporter, sampling hoặc collector drop | Request không đi qua đường code dự kiến | Gửi trace canary đã biết và đối chiếu request từ gateway |
| Không có cảnh báo dù SLI xấu | Rule evaluator, notifier hoặc routing lỗi | Metric đầu vào không phản ánh đúng lỗi | Kiểm tra alert test độc lập và dữ liệu rule evaluation |
| Alert đến chậm | Queue, evaluation lag hoặc notification provider chậm | Sự kiện nguồn được phát hiện muộn | So sánh event timestamp, ingest timestamp và delivery timestamp |
| Một region mất telemetry | Collector, network hoặc endpoint vùng đó lỗi | Region hoặc workload thực sự mất kết nối | Kiểm tra từ probe đặt ngoài region và control plane khác |

### 1.2. Dùng tín hiệu độc lập để xác minh dịch vụ

Khi observability chính không đáng tin cậy, ưu tiên các nguồn không phụ thuộc cùng pipeline:

- Synthetic transaction từ bên ngoài, chạy qua DNS, TLS, load balancer và API như người dùng.
- Health endpoint hoặc service status được truy vấn trực tiếp qua một đường mạng độc lập.
- Metric do cloud/platform control plane cung cấp, chẳng hạn instance state, load balancer health hoặc managed database status.
- Log local hoặc file log trên node, nếu còn truy cập được và có quyền phù hợp.
- Kết quả kiểm tra nghiệp vụ từ hệ thống khác, ví dụ trạng thái giao dịch hoặc queue acknowledgement.
- Thông tin từ người dùng, support, đối tác hoặc các đội phụ thuộc.
- Audit log của identity, network, storage hoặc control plane.

Mỗi nguồn có giới hạn riêng. Health endpoint nội bộ không chứng minh người dùng truy cập được; cloud metric không chứng minh nghiệp vụ đúng; log local có thể bị mất khi node bị hỏng. Kết hợp các nguồn sẽ giảm nguy cơ kết luận sai.

## 2. Hiểu đường đi của telemetry và các failure domain

Muốn tìm điểm hỏng, cần biết dữ liệu quan sát đi qua những thành phần nào. Một pipeline phổ biến có thể được mô tả như sau:

```mermaid
flowchart LR
    A[Application instrumentation] --> B[SDK / local exporter]
    B --> C[Agent hoặc sidecar collector]
    C --> D[Gateway / message queue]
    D --> E[Ingestion API]
    E --> F[Processor / enrichment]
    F --> G[Metrics, logs, traces storage]
    G --> H[Query API / dashboard]
    G --> I[Alert rule evaluator]
    I --> J[Notification / on-call]
    K[External synthetic watchdog] --> L[Independent alert channel]
    J --> M[Responder]
    L --> M
```

Không phải hệ thống nào cũng có đủ các lớp trên. Một nền tảng managed có thể gộp ingestion, processing và storage; một hệ thống tự quản có thể tách nhiều cluster. Hãy vẽ đúng topology đang triển khai và ghi owner, region, network, identity, quota cùng dependency của từng lớp.

### 2.1. Nguồn phát và instrumentation

Nguồn phát gồm ứng dụng, runtime, host, container, database, gateway và thiết bị nền tảng. Sự cố có thể bắt đầu từ:

- SDK không khởi tạo hoặc exporter cấu hình sai endpoint.
- Credential, certificate hoặc quyền ghi telemetry hết hạn.
- Sampling hoặc filter thay đổi làm loại bỏ dữ liệu cần thiết.
- Instrumentation gây exception hoặc chặn luồng xử lý.
- Agent không đọc được file, socket hoặc runtime metric.
- Phiên bản thư viện mới không tương thích với collector.

Để chẩn đoán, kiểm tra số lượng telemetry được tạo, exporter error, dropped record, retry và timestamp ở nguồn. Nếu ứng dụng không phát telemetry, cần phân biệt do ứng dụng dừng hay do instrumentation bị lỗi.

### 2.2. Agent, sidecar và collector

Collector nhận dữ liệu từ workload, xử lý batch, bổ sung metadata, lọc hoặc chuyển tiếp đến backend. Các lỗi thường gặp:

- Collector process dừng, restart loop hoặc không đủ CPU/memory.
- Receiver không bind được port hoặc không nhận được traffic.
- Queue nội bộ đầy, exporter timeout hoặc retry liên tục.
- File tailer mất vị trí đọc, permission thay đổi hoặc disk spool đầy.
- Processor cấu hình sai, loại nhầm attribute hoặc làm dữ liệu quá lớn.
- Collector upgrade không tương thích với protocol hoặc schema.

Theo dõi riêng collector health, receiver accepted/refused, exporter sent/failed, queue size, queue capacity, retry, dropped records, process restart và tài nguyên. Một collector báo `healthy` ở cấp process vẫn có thể không chuyển được telemetry.

### 2.3. Transport, gateway và queue

Đường truyền có thể bị gián đoạn bởi DNS, TLS, firewall, routing, proxy, quota hoặc network partition. Nếu dùng message queue, queue có thể đầy, consumer lag tăng hoặc message bị dead-letter.

Kiểm tra từ cả hai phía: collector có kết nối được endpoint không, endpoint có nhận request không, queue có tăng backlog không và consumer có tiến triển không. Phân biệt timeout trước khi gửi, lỗi xác thực, lỗi HTTP response, throttling và lỗi xác nhận message.

### 2.4. Ingestion và processing

Ingestion API có thể trả lỗi do rate limit, quota, authentication, schema validation hoặc capacity. Processor có thể bị nghẽn do enrichment, parsing, cardinality hoặc thay đổi schema.

Theo dõi request rate, accepted/rejected, status code theo loại, ingest latency, processing lag, batch size, retry và dead-letter. Nếu ingestion báo nhận thành công nhưng backend không truy vấn được dữ liệu, tiếp tục kiểm tra lớp processing và storage.

### 2.5. Storage, indexing và query

Dữ liệu có thể đã được ingest nhưng không xuất hiện trên dashboard do:

- Storage write hoặc index build bị lỗi.
- Disk, object store, database hoặc shard hết capacity.
- Retention/lifecycle policy xóa dữ liệu sớm.
- Query engine timeout, cache query cũ hoặc quyền truy cập thay đổi.
- Timestamp lệch khiến dữ liệu nằm ngoài khoảng thời gian đang xem.
- Label/schema thay đổi làm dashboard truy vấn sai.

So sánh ingest timestamp với query result, kiểm tra một bản ghi canary theo ID hoặc marker đã biết, và chạy truy vấn đơn giản trực tiếp qua API nếu có quyền. Không vội restart storage hoặc xóa index trước khi đánh giá nguy cơ mất dữ liệu.

### 2.6. Rule evaluation và notification

Alerting là một đường riêng sau khi dữ liệu được lưu hoặc truy vấn. Metrics có thể đầy đủ nhưng rule evaluator dừng; rule có thể chạy nhưng notifier không gửi; provider gửi nhưng routing hoặc escalation sai.

Kiểm tra:

- Rule evaluation timestamp, duration, error và trạng thái rule.
- Alert queue, deduplication, grouping và suppression.
- Notification delivery attempt, provider response và retry.
- Routing key, team ownership, schedule và escalation policy.
- Kênh dự phòng có hoạt động khi kênh chính lỗi không.

Một cảnh báo test được gửi thành công từ UI chưa chứng minh đường từ metric đến on-call hoạt động. Cần kiểm tra end-to-end bằng tín hiệu canary.

## 3. Thiết kế monitoring-of-monitoring

Hệ thống quan sát không nên tự là nguồn duy nhất để xác định chính nó đã ngừng hoạt động. Nếu dashboard, rule evaluator và notification cùng phụ thuộc một backend, một lỗi backend có thể làm mất cả dữ liệu lẫn cảnh báo về sự cố đó.

### 3.1. Heartbeat độc lập

Một workload hoặc synthetic agent định kỳ gửi heartbeat có định danh và timestamp. Một watchdog độc lập theo dõi thời điểm heartbeat đến; nếu không nhận trong cửa sổ quy định, nó gửi cảnh báo qua kênh khác.

Heartbeat cần đi qua phần lớn đường telemetry thật để kiểm tra end-to-end. Nếu chỉ kiểm tra collector process, nó không phát hiện lỗi storage hoặc query. Có thể có nhiều canary:

- Metric canary với giá trị và label đã biết.
- Log canary chứa marker duy nhất, không chứa dữ liệu nhạy cảm.
- Trace canary đi qua một luồng thử được kiểm soát.
- Alert canary phải kích hoạt rule và đến đúng người nhận thử nghiệm.

Watchdog nên nằm ở failure domain khác với observability platform chính, ví dụ account, region, network hoặc nhà cung cấp khác. Nếu watchdog gửi cảnh báo qua chính notification service đang kiểm tra, nó có thể cùng thất bại và tạo cảm giác an toàn giả.

### 3.2. Đo độ mới và độ trễ dữ liệu

Một pipeline có thể vẫn nhận dữ liệu nhưng chậm đến mức không hữu ích cho incident response. Vì vậy, đo:

- **Source-to-ingest lag:** chênh lệch giữa thời điểm tạo và thời điểm backend nhận.
- **Ingest-to-query lag:** thời gian từ ingest đến khi truy vấn được.
- **Alert delivery latency:** từ khi điều kiện xảy ra đến khi người nhận được thông báo.
- **Heartbeat age:** thời gian từ heartbeat thành công gần nhất.
- **Data completeness:** tỷ lệ record/sample dự kiến đến được backend.

Đồng bộ thời gian và ghi rõ clock skew. Nếu timestamp nguồn sai, chỉ số lag có thể âm hoặc tăng giả. Dùng server receive time và monotonic duration khi thích hợp để đối chiếu.

### 3.3. Kiểm tra từng lớp bằng canary

Một canary tốt có thể trả lời “dữ liệu đã đi đến đâu?” thay vì chỉ báo “monitoring có xanh không?”. Ví dụ, phát một metric với marker duy nhất, xác nhận collector nhận, ingestion chấp nhận, query trả đúng marker và watchdog nhận kết quả trong SLA. Log và trace canary có thể kiểm tra tương tự.

Canary nên có tần suất thấp, dữ liệu không nhạy cảm và được loại khỏi SLI nghiệp vụ. Khi test thất bại, lưu thời điểm và điểm cuối cùng xác nhận thành công để rút ngắn thời gian khoanh vùng.

### 3.4. Giám sát cả cảnh báo và kênh liên lạc

Đường cảnh báo cần một phép thử độc lập định kỳ:

1. Tạo sự kiện test với rule hoặc endpoint chuyên dụng.
2. Xác minh rule evaluator nhận sự kiện.
3. Xác minh notification provider chấp nhận gửi.
4. Xác minh đúng on-call/team nhận được thông báo thử.
5. Ghi kết quả, thời gian và lỗi vào hệ thống theo dõi độc lập.

Không gửi test alert thường xuyên đến kênh incident thật nếu gây nhiễu. Dùng route thử hoặc lịch diễn tập đã thống nhất; nhưng phải kiểm tra đúng cơ chế routing và escalation production.

## 4. Xác định nguồn sự thật khi telemetry thiếu

Khi hệ thống quan sát mất một phần hoặc toàn bộ dữ liệu, đội cần biết nguồn nào còn đáng tin và giới hạn của chúng. Đây là nội dung nên chuẩn bị trước trong runbook.

### 4.1. Nguồn thay thế và câu hỏi có thể trả lời

| Nguồn | Có thể xác minh | Giới hạn |
|---|---|---|
| Synthetic checks bên ngoài | Người dùng có truy cập được luồng chính không | Không giải thích đầy đủ nguyên nhân bên trong |
| Load balancer/gateway | Request count, status code, upstream health | Có thể không thấy lỗi nghiệp vụ phía sau |
| Cloud/platform control plane | Instance, node, managed service và network resource state | Không chứng minh ứng dụng hoặc dữ liệu đúng |
| Host/container local state | Process, CPU/memory hiện tại, file log và agent | Mất khi node không truy cập được; dữ liệu có thể chưa được chuyển đi |
| Database native diagnostics | Connection, query, replication, lock và transaction state | Chỉ bao phủ database và có thể cần quyền đặc biệt |
| Queue/broker admin metrics | Depth, consumer lag, ack và dead-letter | Không xác nhận downstream đã hoàn tất nghiệp vụ |
| Audit logs | Thay đổi IAM, config, network, deploy và admin action | Thường không phải telemetry thời gian thực đầy đủ |
| Support/user reports | Tác động thực tế và phạm vi khách hàng | Có độ trễ, thiên lệch và thông tin không đồng nhất |

### 4.2. Duy trì công cụ kiểm tra tối thiểu

Đội trực nên có quyền truy cập đã chuẩn bị trước tới:

- CLI hoặc console của nền tảng để xem trạng thái resource và event.
- Endpoint health/synthetic được bảo vệ bằng danh tính phù hợp.
- Log local hoặc journal có retention đủ để điều tra ngắn hạn.
- Công cụ truy vấn database, queue hoặc gateway ở chế độ read-only khi có thể.
- Danh bạ owner, incident channel và thông tin liên hệ của nhà cung cấp.
- Tài liệu topology, dependency map và release history.

Không chờ đến lúc monitoring down mới xin quyền truy cập. Quyền khẩn cấp cần được cấp trước theo quy trình, có audit và thời hạn; tài khoản break-glass phải được kiểm soát và thử định kỳ.

### 4.3. Ghi nhận khoảng mù

Trong incident, ghi rõ:

- Loại telemetry bị mất: metrics, logs, traces, alerts hay toàn bộ.
- Workload, region, tenant hoặc thời gian bị ảnh hưởng.
- Timestamp cuối cùng có dữ liệu đáng tin cậy.
- Nguồn thay thế được dùng và mức tin cậy.
- Những kết luận chưa thể xác minh.
- Quyết định vận hành được đưa ra khi thiếu bằng chứng.

Điều này giúp người nhận incident không hiểu nhầm dashboard cũ là trạng thái hiện tại và giúp post-incident review xác định các khoảng mù cần khắc phục.

## 5. Chẩn đoán theo trình tự từ đầu đến cuối

Một trình tự rõ ràng giúp tránh thay đổi nhiều thành phần cùng lúc và làm mất bằng chứng.

### Bước 1: Xác nhận triệu chứng và phạm vi

Xác định người báo, dashboard/panel hoặc alert nào bị ảnh hưởng, thời điểm bắt đầu, dữ liệu nào ngừng cập nhật và phạm vi region/workload. Kiểm tra xem có release, config change, certificate rotation, quota change hoặc incident nền tảng gần thời điểm đó không.

### Bước 2: Xác minh dịch vụ bằng nguồn độc lập

Chạy synthetic transaction hoặc kiểm tra từ bên ngoài. Đối chiếu gateway/load balancer, trạng thái instance và dependency. Phân loại ban đầu thành ứng dụng lỗi, observability lỗi hoặc chưa đủ dữ liệu để kết luận.

### Bước 3: Kiểm tra heartbeat và canary

Xác định heartbeat cuối cùng được nhận và canary cuối cùng đi qua toàn pipeline thành công. Nếu metric canary đến storage nhưng alert canary không đến on-call, tập trung vào rule/notification; nếu không đến ingestion, lùi về collector/transport.

### Bước 4: Tìm điểm cuối cùng còn hoạt động

Lần theo từng hop: source → SDK/exporter → agent/collector → network/queue → ingestion → processor → storage/index → query/dashboard → rule → notification. Dùng request ID, marker, timestamp hoặc counter phù hợp. Tìm lớp đầu tiên mà số liệu đầu vào không khớp đầu ra.

### Bước 5: Kiểm tra capacity và dependency

Kiểm tra queue fullness, disk, CPU/memory, connection, quota, certificate, DNS, IAM, KMS và network. Xác định lỗi đơn vùng hay toàn cục; một collector lỗi có thể là nguyên nhân cục bộ, trong khi credential hết hạn có thể ảnh hưởng mọi region.

### Bước 6: Bảo toàn bằng chứng và giới hạn tác động

Lưu log local, event, config version, queue depth và thời điểm. Không flush queue, restart toàn cluster, xóa index hoặc tăng retry vô hạn trước khi biết tác động. Nếu cần thay đổi, ghi change/incident event và người thực hiện.

### Bước 7: Khôi phục theo lớp

Sửa lớp gốc, xác minh canary qua toàn pipeline, sau đó mới tăng lại ingestion hoặc replay backlog. Nếu cần, chuyển sang nguồn tín hiệu dự phòng và thông báo rõ trạng thái observability đang degraded.

### Bước 8: Đánh giá dữ liệu bị mất và đóng incident

Định lượng khoảng dữ liệu không được thu thập hoặc không thể truy vấn; xác định có thể replay từ spool hay không. Cập nhật dashboard, alert, runbook và người dùng phụ thuộc. Chỉ đóng khi telemetry mới và alert end-to-end hoạt động, không chỉ khi process collector báo healthy.

```mermaid
flowchart TD
    A[Dashboard/alert/telemetry gián đoạn] --> B[Xác định thời điểm và phạm vi]
    B --> C[Xác minh ứng dụng qua nguồn độc lập]
    C --> D{Ứng dụng có dấu hiệu lỗi?}
    D -->|Có| E[Điều phối incident dịch vụ và observability song song]
    D -->|Không rõ hoặc có vẻ khỏe| F[Kiểm tra heartbeat và canary]
    E --> F
    F --> G[Lần theo source, collector, transport, ingest, storage, query, alert]
    G --> H[Xác định hop cuối cùng còn hoạt động]
    H --> I[Kiểm tra capacity, quyền, network và dependency]
    I --> J[Khắc phục có kiểm soát, giữ bằng chứng]
    J --> K[Replay backlog và xác minh canary end-to-end]
    K --> L{Telemetry và alert đã đáng tin?}
    L -->|Chưa| G
    L -->|Rồi| M[Đánh giá data gap, cập nhật incident và runbook]
```

## 6. Chế độ suy giảm khi observability không khả dụng

Không phải lúc nào cũng có thể khôi phục observability ngay. Dịch vụ cần biết phần nào có thể tiếp tục và phần nào cần hạn chế khi mất khả năng giám sát.

### 6.1. Xác định mức observability tối thiểu

Với mỗi dịch vụ, xác định bộ tín hiệu tối thiểu cần có để vận hành an toàn, ví dụ:

- Synthetic availability cho luồng người dùng quan trọng.
- Error rate và latency ở gateway hoặc load balancer.
- Process/node health và resource saturation cơ bản.
- Database/queue status và backlog của luồng quan trọng.
- Alert ngoài băng cho SLO hoặc dead-man heartbeat.
- Audit log cho deployment, config và quyền quản trị.

Nếu mất dashboard chi tiết nhưng các tín hiệu tối thiểu còn hoạt động, dịch vụ có thể tiếp tục trong một khoảng thời gian theo quyết định của Service Owner/Incident Commander. Nếu mất cả khả năng xác minh giao dịch quan trọng hoặc phát hiện lỗi, cần cân nhắc giới hạn rollout, tạm dừng thay đổi hoặc giảm chức năng rủi ro.

### 6.2. Không để telemetry làm hỏng ứng dụng

Ứng dụng không nên block request nghiệp vụ vô thời hạn chỉ vì exporter không gửi được telemetry. Thiết kế SDK/exporter cần:

- Gửi bất đồng bộ và có timeout ngắn.
- Buffer có giới hạn theo memory/disk.
- Retry có backoff và jitter.
- Drop hoặc sample theo chính sách khi buffer đầy.
- Metric nội bộ cho dropped records và exporter failure.
- Không ghi đệ quy lỗi telemetry vào cùng pipeline đang lỗi.

Đối với audit hoặc sự kiện bắt buộc lưu bền vững theo yêu cầu nghiệp vụ, không được coi telemetry best-effort là kho audit. Dùng hệ thống lưu trữ/audit chuyên biệt có durability và kiểm soát phù hợp.

### 6.3. Buffer và spool cục bộ

Buffer có thể giữ telemetry tạm thời trong lúc backend gián đoạn. Cần xác định:

- Dung lượng tối đa và thời gian lưu.
- Loại dữ liệu được ưu tiên giữ lại.
- Mã hóa, quyền đọc và vị trí lưu spool.
- Hành vi khi disk đầy hoặc node restart.
- Cách replay, deduplicate và giới hạn tốc độ gửi lại.
- Cách xử lý record hết hạn hoặc không còn giá trị.

Không dùng disk không giới hạn hoặc buffer vô hạn. Spool đầy có thể làm đầy filesystem và ảnh hưởng chính ứng dụng. Nếu phải drop dữ liệu, ghi rõ số lượng và khoảng thời gian mất bằng một counter hoặc event độc lập nếu có thể.

### 6.4. Giảm tải telemetry có kiểm soát

Trong thời gian backend thiếu capacity, có thể giảm sampling trace, hạ mức log không quan trọng hoặc tạm dừng enrichment tốn tài nguyên. Giữ lại tín hiệu thiết yếu cho incident và bảo mật. Mọi thay đổi cần có owner, thời hạn và kế hoạch khôi phục sampling sau sự cố.

Không giảm sampling hoặc tắt log một cách mù quáng. Nếu sự cố cần forensic hoặc audit, việc mất dữ liệu có thể làm tăng rủi ro. Phân loại telemetry theo mục đích, mức ưu tiên và nghĩa vụ lưu trữ trước.

### 6.5. Dùng quy trình thủ công có thời hạn

Nếu nền tảng chính không hoạt động, đội có thể chuyển sang:

- Synthetic checks và kiểm tra trực tiếp từ một host độc lập.
- Cloud console hoặc control-plane metrics.
- Local logs và diagnostics ở các node có thể truy cập.
- Kiểm tra nghiệp vụ read-only và đối chiếu với hệ thống nguồn.
- Ghi nhận thủ công thời điểm, kết quả, người thực hiện và quyết định.

Quy trình thủ công cần có biểu mẫu hoặc nơi ghi nhận thống nhất, owner và thời hạn. Khi observability phục hồi, nhập lại các sự kiện vận hành quan trọng để timeline incident không bị đứt đoạn. Không để thao tác thủ công trở thành trạng thái thường trực.

## 7. Khôi phục telemetry pipeline an toàn

Khôi phục từng lớp theo thứ tự và xác minh dữ liệu trước khi mở toàn bộ tải. Nếu backend vừa phục hồi nhưng mọi collector đồng thời replay backlog, chính đợt replay có thể làm backend quá tải lần nữa.

### 7.1. Khôi phục lớp gốc trước

Xác nhận dependency gây lỗi đã được khắc phục: credential/certificate, DNS/network, quota, storage capacity, schema hoặc config. So sánh config version với bản cuối cùng được biết là tốt. Thay đổi một yếu tố mỗi lần khi có thể để giữ khả năng xác định nguyên nhân.

### 7.2. Tăng tải trở lại theo từng giai đoạn

Một thứ tự tham khảo:

1. Khôi phục một collector hoặc canary workload.
2. Xác nhận ingest và query cho metric/log/trace canary.
3. Khôi phục một phần workload hoặc một region.
4. Replay backlog với concurrency và rate giới hạn.
5. Theo dõi queue depth, ingest lag, storage write và query latency.
6. Mở rộng dần đến toàn bộ nguồn phát.
7. Kiểm tra rule evaluation và notification end-to-end.

Không tăng đồng thời collector count, batch size và retry concurrency mà không theo dõi capacity backend. Có thể cần ưu tiên telemetry critical trước và bỏ record đã hết hạn theo policy.

### 7.3. Replay, duplicate và thứ tự dữ liệu

Replay có thể tạo duplicate hoặc dữ liệu đến sai thứ tự. Hệ thống cần hiểu semantics của từng signal:

- Metrics có thể cần timestamp gốc, temporality và quy tắc xử lý sample trùng.
- Logs cần event ID hoặc metadata để tránh đếm đôi trong phân tích.
- Traces cần trace/span ID ổn định và giữ timestamp gốc.
- Alert event cần deduplication để không gửi lại hàng loạt thông báo cũ.

Không phải telemetry nào cũng cần replay toàn bộ. Một số dữ liệu thời gian thực đã hết giá trị sau vài giờ; audit hoặc security event có thể có yêu cầu giữ riêng. Chính sách replay cần dựa trên loại dữ liệu và retention.

### 7.4. Xác minh tính đầy đủ sau khôi phục

So sánh số record/sample phát ra, collector accepted, backend ingested và queryable trong các cửa sổ thời gian. Đối chiếu với heartbeat, queue offsets và spool metadata. Nếu không thể phục hồi một khoảng dữ liệu, ghi nhận data gap thay vì hiển thị đường biểu đồ nối liền khiến người xem hiểu nhầm không có sự cố.

Kiểm tra alert rule sau khi data flow trở lại. Một rule có thể vẫn bị mute, silenced hoặc cấu hình sai sau incident. Xác minh cả notification route và người trực thực tế nhận được test alert.

## 8. Chỉ số sức khỏe của chính observability platform

Observability platform cần SLI/SLO riêng. Các chỉ số nên đo end-to-end và theo từng lớp để phân biệt tính sẵn sàng của giao diện với tính đầy đủ của dữ liệu.

### 8.1. SLI gợi ý

| Nhóm | SLI | Ý nghĩa |
|---|---|---|
| Source coverage | Tỷ lệ workload gửi heartbeat/canary đúng hạn | Bao nhiêu nguồn telemetry còn kết nối |
| Delivery availability | Tỷ lệ canary đến được backend | Đường truyền và ingestion có hoạt động không |
| Freshness | p95/p99 source-to-query lag | Dữ liệu có đủ mới cho điều tra không |
| Completeness | Tỷ lệ record/sample dự kiến được nhận | Có mất dữ liệu vượt ngưỡng không |
| Collector health | Queue utilization, exporter failure, dropped records | Collector có theo kịp nguồn phát không |
| Backend health | Ingest error, storage write, index/query latency | Backend có ghi và truy vấn được không |
| Alert reliability | Tỷ lệ alert canary đến đúng recipient trong thời hạn | Đường cảnh báo có hoạt động end-to-end không |
| Recovery | Thời gian khôi phục pipeline và replay backlog | Observability outage được xử lý nhanh đến đâu |

### 8.2. Đặt SLO cho observability

SLO có thể quy định tỷ lệ canary đến query trong một khoảng thời gian, độ trễ tối đa cho dữ liệu critical và tỷ lệ alert test được gửi đúng hạn. Ví dụ, tổ chức có thể yêu cầu 99% metric canary xuất hiện trong query trong vòng 2 phút; log/trace có thể có ngưỡng khác tùy chi phí và mục đích.

Các giá trị cần dựa trên yêu cầu incident response và năng lực nền tảng, không dùng như mặc định chung. Xác định rõ mẫu số, cửa sổ đo, xử lý maintenance, missing canary và ngoại lệ. SLO tổng không được che một region hoặc một nhóm workload critical mất telemetry.

### 8.3. Theo dõi capacity và tăng trưởng

Theo dõi ingestion bytes/second, samples/second, active time series, log volume, trace spans, queue depth, storage growth, index size, query concurrency và retention. Cardinality cao, log burst hoặc trace sampling tăng có thể làm backend suy giảm dù số host không đổi.

Dự báo capacity cần xét đến traffic tăng, số workload mới, release có thêm instrumentation, retention và thời gian replay sau outage. Dành headroom cho burst và recovery, không vận hành backend sát giới hạn liên tục.

## 9. Bảo vệ observability và dữ liệu chẩn đoán

Khi pipeline gián đoạn, đội có thể chuyển log sang file local hoặc bật debug để điều tra. Những thao tác này làm tăng rủi ro lộ dữ liệu và cạn disk nếu không có giới hạn.

Kiểm soát cần có:

- Không ghi password, token, secret, private key hoặc payload nhạy cảm vào log/trace.
- Mã hóa spool và giới hạn quyền đọc local diagnostics.
- Dùng retention và rotation cho log local; theo dõi disk usage.
- Kiểm soát ai được bật debug, thay sampling hoặc thay exporter endpoint.
- Audit thay đổi config, alert suppression, dashboard permission và admin action.
- Bảo vệ credential giữa collector và backend; dùng certificate/identity có vòng đời.
- Không mở endpoint diagnostics chi tiết ra Internet hoặc mạng không tin cậy.
- Khi export dữ liệu phục vụ incident, giới hạn phạm vi, người nhận và thời gian lưu.

Một observability outage không phải lý do để bỏ qua chính sách bảo vệ dữ liệu. Nếu cần bật log chi tiết tạm thời, ghi rõ phạm vi, thời hạn, owner và cách hoàn nguyên.

## 10. Runbook khi hệ thống quan sát bị gián đoạn

Runbook cần dễ dùng khi dashboard chính không truy cập được. Vì vậy, bản hướng dẫn và thông tin liên hệ phải có bản sao ngoài chính observability platform.

### 10.1. Khi không có metrics hoặc dashboard stale

1. Ghi thời điểm cuối cùng có sample đáng tin cậy và dashboard/query bị ảnh hưởng.
2. Chạy synthetic transaction từ nguồn độc lập để xác minh dịch vụ.
3. Kiểm tra heartbeat, exporter error và collector queue ở một workload đại diện.
4. Kiểm tra ingestion endpoint, quota, auth, network và storage write.
5. Truy vấn marker canary trực tiếp nếu query API còn hoạt động.
6. Chuyển sang cloud/platform metrics hoặc local diagnostics nếu cần.
7. Thông báo data freshness đang degraded và không dùng biểu đồ cũ như trạng thái hiện tại.

### 10.2. Khi log hoặc trace bị thiếu

1. Xác định phạm vi source, agent, file tailer hoặc SDK.
2. Kiểm tra file permission, disk, spool, exporter retry và dropped count.
3. Kiểm tra sampling/filter/schema và thay đổi gần đây.
4. Dùng log local, gateway access log hoặc audit log độc lập để bổ sung timeline.
5. Bảo toàn spool và tránh restart/xóa agent trước khi lưu bằng chứng cần thiết.
6. Sau khôi phục, xác minh log/trace canary và ghi nhận khoảng mất dữ liệu.

### 10.3. Khi cảnh báo không đến on-call

1. Kiểm tra heartbeat watchdog ngoài băng và test notification route.
2. Xác minh rule evaluation, alert queue, suppression/silence và routing key.
3. Kiểm tra provider response, quota, credential và schedule on-call.
4. Dùng kênh liên lạc dự phòng đã được phê duyệt để thông báo incident đang diễn ra.
5. Xác nhận người trực nhận được thông tin bằng phản hồi, không chỉ dựa trên trạng thái “sent”.
6. Khôi phục test alert end-to-end và kiểm tra escalation.

### 10.4. Khi collector hoặc backend quá tải

1. Xác định queue, disk, memory, CPU, ingestion rate và storage write.
2. Ưu tiên telemetry critical; giảm sampling hoặc enrichment theo policy.
3. Giới hạn replay/retry và giữ buffer trong dung lượng cho phép.
4. Mở rộng capacity hoặc khôi phục dependency gốc theo change process.
5. Tăng traffic telemetry theo từng batch và theo dõi lag.
6. Kiểm tra không có dropped data hoặc duplicate bất thường.

### 10.5. Thông tin tối thiểu cần ghi trong incident

- Incident ID, thời điểm bắt đầu/kết thúc và người điều phối.
- Thành phần observability bị ảnh hưởng và failure domain.
- Workload, region, signal type và thời gian telemetry gap.
- Trạng thái dịch vụ được xác minh bằng nguồn độc lập.
- Điểm cuối cùng còn hoạt động trong pipeline.
- Dữ liệu được buffer, replay, drop hoặc không thể xác định.
- Hành động thay đổi cấu hình/capacity và người phê duyệt.
- Alert fallback, owner, quyết định vận hành và rủi ro còn lại.
- Bằng chứng khôi phục canary, query và notification.

## 11. Ví dụ: collector ngừng gửi telemetry nhưng checkout vẫn hoạt động

Giả sử dịch vụ checkout tiếp tục xử lý đơn hàng bình thường theo synthetic test, nhưng dashboard metrics không cập nhật và alert rule không phát hiện lỗi. Một thay đổi certificate khiến collector không xác thực được với ingestion gateway.

**Phát hiện:** watchdog độc lập không nhận metric canary trong ba cửa sổ liên tiếp và gửi cảnh báo qua kênh on-call dự phòng. Synthetic checkout từ bên ngoài vẫn thành công; load balancer cho thấy upstream healthy. Nhóm phân loại đây là observability incident, đồng thời tiếp tục theo dõi dịch vụ bằng nguồn độc lập.

**Khoanh vùng:** collector trên nhiều workload báo TLS/authentication failure; local queue tăng nhưng chưa đầy. Ingestion gateway không ghi nhận request hợp lệ. Backend query vẫn hoạt động với dữ liệu cũ, vì vậy dashboard có vẻ bình thường nếu không xem timestamp.

**Khắc phục:** Platform/Security xác minh certificate chain và quyền của collector identity; triển khai certificate mới theo batch cho một collector canary. Nhóm xác nhận metric, log và trace canary xuất hiện ở query, sau đó mở rộng sang các collector còn lại.

**Replay:** backlog được gửi lại với concurrency giới hạn. Nhóm theo dõi queue depth, ingest lag và storage capacity để tránh tạo đợt quá tải thứ hai. Alert test đi từ canary qua rule evaluator đến đúng on-call recipient.

**Đóng incident:** xác định khoảng thời gian và workload bị thiếu telemetry; so sánh spool metadata để ước lượng dữ liệu replay thành công và dữ liệu bị mất. Ghi nhận dashboard gap, certificate expiry alert và action bổ sung watchdog cho collector authentication. Service Owner được thông báo rằng trạng thái ứng dụng trong incident được xác minh bằng synthetic và control-plane evidence.

Ví dụ này minh họa vì sao cần tách trạng thái ứng dụng khỏi trạng thái observability. Dịch vụ có thể vẫn hoạt động trong khi công cụ quan sát bị lỗi; nhưng đội phải duy trì nguồn tín hiệu độc lập và ghi rõ giới hạn bằng chứng.

## 12. Bằng chứng trong Operational Readiness Review

ORR cần xác minh observability platform có thể được chẩn đoán và vận hành khi chính nó gặp sự cố. Bằng chứng nên bao gồm:

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Topology/failure domain | Sơ đồ source, collector, transport, ingest, storage, query, alert | Có biết từng hop, owner và dependency không? |
| Independent signals | Synthetic checks, cloud/control-plane metrics, external watchdog | Có thể xác minh dịch vụ khi dashboard chính mất không? |
| Monitoring-of-monitoring | Heartbeat, metric/log/trace canary và alert canary | Có phát hiện được pipeline im lặng hoặc notification hỏng không? |
| Freshness/completeness | Ingest lag, query lag, dropped count và data gap | Có biết telemetry trễ hoặc thiếu đến mức nào không? |
| Degraded mode | Buffer/spool limit, sampling policy, manual fallback | Ứng dụng có tiếp tục an toàn khi exporter/backend lỗi không? |
| Recovery | Runbook, replay plan, rate limit và capacity headroom | Có khôi phục mà không tạo overload lần hai không? |
| Alert routing | Test event, provider delivery và on-call acknowledgement | Cảnh báo có đến đúng người qua kênh độc lập không? |
| Security | Spool encryption, local log retention, access audit | Chẩn đoán dự phòng có bảo vệ dữ liệu không? |
| Ownership | Platform owner, service owner, observability on-call, escalation | Ai điều phối và ai xác nhận service health? |
| Exercise | Kết quả diễn tập collector/backend/alert outage | Runbook đã được thực hành và có action khắc phục chưa? |

### Checklist readiness

- [ ] Có sơ đồ pipeline telemetry và dependency/failure domain cập nhật.
- [ ] Có nguồn synthetic hoặc control-plane độc lập để xác minh sức khỏe dịch vụ.
- [ ] Có heartbeat watchdog không phụ thuộc cùng backend và notification path.
- [ ] Có metric/log/trace canary và alert canary kiểm tra end-to-end.
- [ ] Theo dõi freshness, completeness, queue, dropped records và alert delivery lag.
- [ ] Runbook xác định cách tìm hop cuối cùng còn hoạt động.
- [ ] Đội trực có quyền truy cập đã chuẩn bị tới local diagnostics và control plane.
- [ ] Exporter không block ứng dụng; buffer/spool có giới hạn và chính sách drop rõ.
- [ ] Có degraded mode và bộ tín hiệu tối thiểu cho luồng nghiệp vụ quan trọng.
- [ ] Có quy trình giảm sampling/enrichment và khôi phục sau incident.
- [ ] Replay có rate limit, xử lý duplicate và bảo vệ capacity backend.
- [ ] Alert dự phòng có owner, escalation và được test định kỳ.
- [ ] Local logs/spool được mã hóa, rotate và kiểm soát quyền truy cập.
- [ ] Có quy trình ghi nhận telemetry gap và thông báo giới hạn bằng chứng.
- [ ] Đã diễn tập ít nhất các failure mode quan trọng và đóng action còn mở.

Nếu một tín hiệu độc lập hoặc kênh cảnh báo dự phòng chưa có, cần ghi nhận rõ khoảng mù và biện pháp bù trừ. Với dịch vụ có yêu cầu SLO nghiêm ngặt, mất khả năng xác minh sức khỏe có thể là lý do tạm dừng rollout hoặc giới hạn thay đổi production cho đến khi nguồn tín hiệu tối thiểu được khôi phục.

## 13. Những sai lầm thường gặp

- **Dùng dashboard để kiểm tra chính dashboard:** cùng backend lỗi sẽ làm mất cả dữ liệu lẫn cảnh báo. Dùng watchdog ngoài băng.
- **Coi không có metric là không có traffic:** nguồn phát hoặc pipeline có thể bị lỗi. Xác minh qua synthetic và gateway.
- **Chỉ kiểm tra collector process:** process sống không chứng minh dữ liệu đến storage và query được. Dùng canary end-to-end.
- **Chỉ kiểm tra alert API trả thành công:** provider có thể nhận nhưng không chuyển tới người trực. Kiểm tra acknowledgement thực tế.
- **Không đo freshness:** dashboard vẫn có dữ liệu cũ khiến người xem hiểu nhầm trạng thái hiện tại. Hiển thị last sample và ingest/query lag.
- **Retry không giới hạn:** có thể làm đầy queue, disk hoặc backend. Dùng backoff, jitter và buffer có giới hạn.
- **Replay toàn bộ cùng lúc:** backend vừa phục hồi lại quá tải. Tăng tải theo batch và ưu tiên telemetry quan trọng.
- **Restart hoặc flush trước khi bảo toàn bằng chứng:** làm mất queue/spool và khó xác định nguyên nhân. Ghi nhận trạng thái trước thay đổi.
- **Bật debug vô thời hạn:** log volume và dữ liệu nhạy cảm tăng. Đặt owner, thời hạn, retention và điều kiện hoàn nguyên.
- **Không chuẩn bị quyền truy cập dự phòng:** đến lúc incident mới phát hiện on-call không vào được cloud console hoặc node. Chuẩn bị và thử quyền trước.
- **Không phân biệt telemetry với audit:** log best-effort có thể bị drop, không thay thế kho audit bền vững. Tách yêu cầu lưu trữ theo mục đích.
- **Không ghi data gap:** biểu đồ nối qua khoảng mất dữ liệu làm người đọc suy ra hệ thống ổn định. Đánh dấu khoảng thiếu và giới hạn kết luận.
- **Không diễn tập:** runbook có thể lỗi thời hoặc phụ thuộc vào chính dashboard đang mất. Thử failure mode và kênh liên lạc độc lập.

Khả năng chẩn đoán khi observability bị gián đoạn phụ thuộc vào việc hiểu đường đi telemetry, xác minh dịch vụ bằng nguồn độc lập và theo dõi chính pipeline bằng watchdog/canary ngoài băng. Khi có runbook để tìm điểm cuối cùng còn hoạt động, buffer và replay được giới hạn, dữ liệu gap được ghi nhận và owner biết cách chuyển sang chế độ suy giảm, đội vận hành vẫn có thể đưa ra quyết định an toàn trong lúc khôi phục nền tảng quan sát. Những bằng chứng đó giúp ORR đánh giá khả năng duy trì nhận biết và ứng phó sự cố ngay cả khi công cụ giám sát gặp sự cố.
