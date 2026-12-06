# Chính sách lưu giữ và trách nhiệm của hệ lưu trữ đích

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vòng đời telemetry từ lúc ứng dụng tạo dữ liệu đến khi hệ lưu trữ đích hết hạn và xóa dữ liệu.
- Phân biệt trách nhiệm của nhóm ứng dụng, nhóm Collector/platform, chủ sở hữu backend, nhóm bảo mật và người dùng dữ liệu.
- Thiết kế chính sách lưu giữ riêng cho traces, metrics và logs dựa trên mục đích, mức độ nhạy cảm, chi phí và yêu cầu vận hành.
- Phân biệt retention, sampling, queue, backup, archive, replication và deletion.
- Xác định nơi cấu hình TTL/retention, giới hạn lưu trữ, downsampling, quyền truy cập và audit trong hệ thống đích.
- Xây dựng quy trình xóa dữ liệu xuyên qua index, replica, cache, archive, backup và các hệ thống downstream.
- Đánh giá trách nhiệm chia sẻ khi dùng backend SaaS và khi tự vận hành hệ lưu trữ.
- Lập ma trận retention, kiểm thử thời hạn hết hạn và chứng minh dữ liệu đã được xử lý theo chính sách.

## Bối cảnh

Bài thuộc chương **Bảo mật dữ liệu** của module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Telemetry có giá trị khi giúp điều tra sự cố, theo dõi hiệu năng và hiểu hành vi hệ thống. Tuy nhiên, mỗi trace, metric point hoặc log record được lưu lại đều tạo chi phí và có thể chứa dữ liệu nhạy cảm. Nếu giữ dữ liệu quá lâu, tổ chức tăng chi phí lưu trữ, mở rộng phạm vi truy cập và kéo dài thời gian dữ liệu nhạy cảm tồn tại. Nếu xóa quá sớm, nhóm vận hành có thể mất bằng chứng cần cho điều tra, phân tích xu hướng hoặc kiểm toán.

OpenTelemetry cung cấp data model, API, SDK và Collector để tạo, nhận, xử lý và export telemetry. **OpenTelemetry không tự đặt một thời hạn lưu trữ thống nhất cho mọi backend.** Hệ lưu trữ đích và tổ chức vận hành nó phải xác định, cấu hình và chứng minh chính sách retention. Tài liệu OpenTelemetry cũng nêu rõ người triển khai chịu trách nhiệm hiểu dữ liệu instrumentation phát ra, bảo vệ thông tin nhạy cảm và thực hiện các biện pháp lưu trữ phù hợp.

## 1. Retention là gì và nằm ở đâu trong pipeline?

**Retention** là khoảng thời gian hoặc giới hạn tài nguyên mà hệ thống giữ dữ liệu trước khi dữ liệu hết hạn và được loại bỏ theo chính sách. Chính sách có thể dựa trên tuổi dữ liệu, dung lượng, loại tín hiệu, tenant, môi trường, mức độ nhạy cảm hoặc tổ hợp các điều kiện đó.

Một pipeline OpenTelemetry thường có dạng:

```mermaid
flowchart LR
    A[Java / Spring Boot SDK] --> B[Collector receiver]
    B --> C[Collector processors]
    C --> D[Exporter]
    D --> E[Backend ingestion]
    E --> F[Hot storage and index]
    F --> G[Downsample / archive]
    G --> H[Expiration and deletion]
    H --> I[Backup expiry and purge evidence]
```

Các bước có mục đích khác nhau:

- **Instrumentation:** quyết định trường dữ liệu nào được tạo và ghi nhận.
- **Collector processing:** có thể lọc, biến đổi, định tuyến, lấy mẫu hoặc làm giàu dữ liệu.
- **Exporter/transport:** chuyển telemetry đến hệ thống đích, có thể có queue và retry.
- **Backend ingestion:** xác thực, chuẩn hóa, gắn tenant và nhận dữ liệu.
- **Storage/index:** lưu bản ghi, time series, trace spans, log events và cấu trúc phục vụ truy vấn.
- **Archive/downsampling:** chuyển dữ liệu sang lớp rẻ hơn hoặc giảm độ chi tiết.
- **Expiration/deletion:** loại dữ liệu khỏi các nơi được chính sách quy định.

Retention dài hạn thường được thực thi ở backend, database, object storage hoặc nền tảng phân tích. Queue của Collector chỉ hỗ trợ chuyển tiếp và chịu lỗi trong một khoảng thời gian; nó không phải kho lưu telemetry để truy vấn trong nhiều tuần/tháng.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Retention | Xác định dữ liệu tồn tại bao lâu | Log vận hành được giữ 30 ngày |
| Sampling | Giảm số trace được ghi nhận/export | Chọn 5% trace bình thường |
| Aggregation/downsampling | Giảm độ chi tiết nhưng giữ xu hướng | Chuyển metric 10 giây thành trung bình 5 phút |
| Sending queue | Giữ tạm dữ liệu đang chờ export | Collector chờ backend hồi phục |
| Retry | Thử gửi lại khi downstream lỗi | Exporter retry sau HTTP 503 |
| Backup | Tạo bản sao để phục hồi | Snapshot storage mỗi ngày |
| Replication | Duy trì bản sao phục vụ HA/khả năng chịu lỗi | Replica database ở zone khác |
| Archive | Chuyển dữ liệu sang lớp lưu trữ dài hạn/rẻ hơn | Object storage chứa log đã nén |
| Deletion/purge | Loại dữ liệu khỏi các hệ thống thuộc phạm vi xóa | Xóa index, object và bản sao theo lịch |

Sampling không phải retention: trace không được chọn có thể không bao giờ tới backend; trace đã được chọn vẫn có thể bị xóa theo retention. Backup cũng không kéo dài retention nghiệp vụ một cách mặc định; bản backup phải có chính sách vòng đời riêng.

### 1.2. Không nhầm Collector queue với retention backend

Collector có thể dùng in-memory sending queue hoặc persistent queue với storage extension nếu exporter hỗ trợ. Những queue này nhằm chịu outage và restart trên đường export. Chúng có capacity, retry window, disk budget và vòng đời riêng. Khi backend đã nhận dữ liệu, retention của dữ liệu trong backend do hệ lưu trữ đích quản lý.

Không dùng persistent queue để thay cho log archive hoặc trace store. Không coi `file_storage` của Collector là nơi đáp ứng yêu cầu giữ telemetry nhiều tháng, tìm kiếm lịch sử hoặc đáp ứng yêu cầu xóa ở backend.

## 2. Ai chịu trách nhiệm?

Chính sách retention chỉ hoạt động khi trách nhiệm được phân công rõ. Việc “Collector đã gửi thành công” không có nghĩa backend đã lưu bền vững, đặt đúng TTL hoặc xóa đúng hạn.

| Vai trò | Trách nhiệm chính | Bằng chứng cần có |
|---|---|---|
| Nhóm ứng dụng | Chỉ phát telemetry cần thiết; phân loại attributes/log fields; đặt service identity; không đưa secret/PII không cần thiết vào telemetry | Danh mục trường, review instrumentation, test dữ liệu mẫu |
| Nhóm OpenTelemetry/Collector platform | Bảo vệ receiver/exporter, TLS/auth, routing, filtering/redaction theo thiết kế, queue/retry và quan sát pipeline | Config versioned, network policy, pipeline metrics, change record |
| Chủ sở hữu backend/storage | Ingestion, tenant isolation, encryption at rest, retention/TTL, index/compaction, backup, restore, deletion, audit và capacity | Storage policy, access logs, backup/restore test, expiry evidence |
| Security/privacy/data governance | Đưa ra phân loại, mục đích, giới hạn, yêu cầu pháp lý và quy trình xử lý dữ liệu | Policy được phê duyệt, risk assessment, data inventory |
| SRE/operations | Theo dõi availability, capacity, retention jobs, queue, backup và cảnh báo hết hạn | Dashboard, alert, runbook, incident record |
| Người dùng dữ liệu | Truy cập đúng mục đích, không xuất dữ liệu ra ngoài phạm vi cho phép, tuân thủ thời hạn sử dụng | Role assignment, audit trail, query/export logs |
| Nhà cung cấp SaaS | Vận hành hạ tầng theo hợp đồng, bảo vệ nền tảng, thực hiện retention/deletion theo dịch vụ đã cam kết | DPA/contract, security controls, service documentation, deletion report |

Một người hoặc một nhóm có thể giữ nhiều vai trò ở tổ chức nhỏ. Điều quan trọng là mỗi quyết định có owner chịu trách nhiệm, người phê duyệt và bằng chứng kiểm chứng.

### 2.1. Trách nhiệm của nhóm ứng dụng

Nhóm ứng dụng hiểu ý nghĩa nghiệp vụ của telemetry tốt nhất. Họ cần:

- Đặt `service.name`, `service.version`, `deployment.environment.name` nhất quán.
- Chọn log level, span attributes, events và metric dimensions phục vụ chẩn đoán.
- Không ghi password, access token, cookie, session secret, dữ liệu thanh toán hoặc PII không có mục đích rõ ràng.
- Tránh ghi toàn bộ request/response body, URL query nhạy cảm hoặc câu SQL chứa dữ liệu người dùng.
- Xác định trường nào là dữ liệu định danh, dữ liệu bí mật hoặc có thể liên kết với một cá nhân.
- Thông báo thay đổi schema/attributes có thể ảnh hưởng routing, retention hoặc access policy.

Backend không thể tự biết `customer.email` là dữ liệu cần xóa theo một yêu cầu cụ thể nếu ứng dụng không cung cấp metadata hoặc định danh có thể quản lý. Vì vậy data minimization phải bắt đầu từ nguồn.

### 2.2. Trách nhiệm của nhóm Collector/platform

Nhóm platform chịu trách nhiệm đường truyền và xử lý ở tầng Collector:

- Chỉ mở OTLP endpoints cho nguồn được phép; xác thực sender và bảo vệ transport.
- Kiểm tra receiver, processors, exporters và component versions.
- Áp dụng filtering/redaction/routing theo chính sách đã được phê duyệt.
- Không biến attributes nhạy cảm thành labels hoặc Resource attributes toàn cục ngoài ý muốn.
- Bảo vệ persistent queues, file storage, local disks và các secret cần cho exporter.
- Giám sát receive/export failures, queue, retry, dropped data và cấu hình pipeline.
- Xác nhận backend đích đúng tenant, cluster, environment và data class.

Collector có thể là điểm thực thi một phần policy, nhưng không thay thế owner của retention ở backend. Một processor filter không thể xóa bản sao đã được export trước đó hoặc bản archive đã được tạo ở một hệ thống khác.

### 2.3. Trách nhiệm của chủ sở hữu hệ lưu trữ đích

Backend/storage owner phải định nghĩa và vận hành:

- Thời hạn giữ raw data, index, rollups và archive.
- TTL theo signal, tenant, môi trường, mức độ nhạy cảm hoặc mục đích.
- Dung lượng tối đa, quota, compaction và cách xử lý khi vượt quota.
- Encryption at rest, key management, access control và tenant isolation.
- Backup, snapshot, replication, restore và thời hạn giữ backup.
- Quy trình xóa dữ liệu, tombstone, purge, cache invalidation và kiểm tra bản sao.
- Audit truy cập, export, thay đổi retention và hành động xóa.
- Data residency, cross-region replication và nơi đặt backup.

Nếu backend là dịch vụ SaaS, cần đọc rõ phần nào nhà cung cấp quản lý, phần nào khách hàng phải cấu hình. Không mặc định retention của SaaS bằng retention mong muốn của tổ chức.

## 3. Thiết kế chính sách theo từng signal

Traces, metrics và logs có đặc tính khác nhau. Không nên đặt cùng một thời hạn cho cả ba chỉ vì chúng được gửi qua cùng Collector.

### 3.1. Traces

Trace thường có số lượng lớn, mỗi request có thể tạo nhiều spans và attributes. Giá trị chẩn đoán tập trung vào:

- Điều tra lỗi và request chậm.
- Phân tích latency giữa các service.
- Xác định dependency và bottleneck.
- Liên kết với log records, exemplars và deployment version.

Chính sách có thể phân tầng:

- Trace bình thường được giữ trong hot storage đủ lâu cho điều tra vận hành thường ngày.
- Trace lỗi, latency cao hoặc giao dịch quan trọng có thể được chọn bằng sampling policy hoặc route sang storage phù hợp nếu backend hỗ trợ phân loại.
- Trace chứa dữ liệu nhạy cảm phải có giới hạn truy cập và thời hạn phù hợp với data class.
- Trace đã archive cần giữ Trace ID, service identity và timestamp để hỗ trợ truy vấn theo quy trình được thiết kế.

Tail sampling hoặc head sampling giảm lượng dữ liệu đi vào backend, nhưng không phải chính sách xóa dữ liệu đã lưu. Nếu backend không hỗ trợ retention theo thuộc tính, cần route các nhóm dữ liệu sang tenant/dataset riêng trước khi lưu.

### 3.2. Metrics

Metrics thường là chuỗi thời gian với metric name và dimensions/labels. Giá trị của chúng gồm:

- Giám sát SLO, alerting và capacity.
- Phân tích xu hướng theo giờ/ngày/tháng.
- So sánh trước/sau deployment.
- Điều tra hiệu năng qua recording rules hoặc rollups.

Có thể giữ raw/high-resolution samples trong khoảng thời gian cần cho điều tra chi tiết, sau đó giữ aggregate/rollup lâu hơn. Phải xác định cách downsampling ảnh hưởng đến percentile, histogram buckets, counter rates và các phép tính tổng hợp.

Metrics có cardinality cao làm tăng index và storage cost. Tránh label động như user ID, request ID, session ID hoặc URL đầy đủ. Nếu cần thống kê lâu dài theo nhóm khách hàng, dùng dimensions có giới hạn và được phê duyệt.

### 3.3. Logs

Logs thường có body dài, exception stack traces, request metadata và nội dung tự do. Chúng có thể chứa nhiều thông tin nhạy cảm hơn metrics/traces.

Chính sách logs nên phân biệt:

- Application diagnostic logs.
- Security/audit logs.
- Access logs và network logs.
- Business event logs.
- Debug/verbose logs.

Mỗi nhóm có mục đích và yêu cầu retention khác nhau. Security/audit logs có thể cần thời hạn riêng và kiểm soát chống sửa đổi. Debug logs thường chỉ cần thời hạn ngắn hơn production diagnostic logs. Không dùng severity level làm căn cứ duy nhất: log INFO vẫn có thể chứa dữ liệu cá nhân hoặc bí mật.

### 3.4. Liên kết giữa signals

LogRecord có Trace ID/Span ID và metrics có exemplars có thể liên kết người điều tra từ signal này sang signal khác. Nếu trace bị xóa sau 7 ngày nhưng log còn 30 ngày, link từ log sang trace cũ có thể không còn mở được. Nếu metric exemplar giữ trace ID lâu hơn trace, đường dẫn điều tra cũng có thể bị đứt.

Khi thiết kế retention, kiểm tra quan hệ giữa:

- Trace retention và log retention.
- Exemplars và trace availability.
- Recording rules/rollups và raw metric retention.
- Deployment metadata và các tín hiệu lịch sử.

Không bắt buộc tất cả signals có cùng thời hạn; cần nêu rõ trải nghiệm điều tra nào được hỗ trợ trong từng khoảng thời gian.

## 4. Vòng đời lưu trữ: hot, warm, archive và deletion

Một backend có thể chia dữ liệu thành các lớp:

| Lớp | Mục đích | Đặc tính |
|---|---|---|
| Hot | Truy vấn tương tác và alerting | Nhanh, index đầy đủ, chi phí cao |
| Warm | Điều tra lịch sử gần | Có thể nén, ít tài nguyên hơn, truy vấn chậm hơn |
| Archive | Giữ dài hạn hoặc phục vụ audit theo yêu cầu | Chi phí thấp hơn, có thể cần restore trước khi truy vấn |
| Expired/deleted | Dữ liệu hết thời hạn hoặc có yêu cầu xóa hợp lệ | Không còn được truy vấn qua luồng sử dụng thông thường; purge theo chính sách |

Downsampling hoặc archive không tự động đồng nghĩa dữ liệu đã được xóa. Một bản raw có thể vẫn còn trong snapshot, backup hoặc object archive. Policy cần xác định dữ liệu nào được giữ, dữ liệu nào được biến đổi, và dữ liệu nào phải bị xóa hoàn toàn.

### 4.1. Bắt đầu tính retention từ mốc nào?

Backend có thể áp dụng thời hạn dựa trên:

- Event timestamp do SDK/producer ghi.
- Ingestion timestamp khi backend nhận dữ liệu.
- Thời điểm block/index được tạo hoặc hoàn tất.
- Thời điểm tenant/dataset được tạo hoặc chính sách được áp dụng.

Các cách tính khác nhau khi telemetry đến muộn, được replay từ queue hoặc backfill. Ví dụ, một log event xảy ra 20 ngày trước nhưng được gửi lại hôm nay có thể được giữ thêm đủ 30 ngày nếu TTL tính từ ingestion time; nếu TTL tính theo event time, nó có thể hết hạn gần như ngay khi nhận. Phải xác minh behavior của backend và ghi rõ trong policy.

### 4.2. TTL và compaction không luôn xóa ngay

Một số storage engines đánh dấu dữ liệu hết hạn hoặc xóa bằng tombstone trước khi compaction/cleanup vật lý hoàn tất. Trong thời gian đó, dữ liệu có thể không còn xuất hiện trong query thông thường nhưng bytes vẫn còn trên disk hoặc snapshot.

Ví dụ Prometheus local TSDB dùng tombstone cho series được xóa qua API; block cleanup và compaction diễn ra theo chu kỳ. Vì vậy, “đã gửi lệnh delete” và “đã purge vật lý khỏi mọi bản sao” là hai trạng thái khác nhau. Quy trình xóa phải phân biệt logical deletion, query visibility và physical purge.

## 5. Đặt retention policy ở hệ lưu trữ đích

Collector export telemetry đến backend theo pipeline; backend tiếp nhận và lưu dữ liệu. Retention cần được cấu hình tại storage/database hoặc control plane của dịch vụ đích.

### 5.1. Xác định scope áp dụng

Retention có thể được áp dụng ở các scope:

- Toàn bộ cluster hoặc project.
- Tenant/account.
- Dataset/index/table/bucket.
- Signal: traces, metrics hoặc logs.
- Environment: development, staging, production.
- Data class hoặc nhóm sự kiện.
- Namespace/service nếu backend hỗ trợ policy tương ứng.

Chọn scope đủ chi tiết để tách dữ liệu có yêu cầu khác nhau, nhưng tránh tạo hàng nghìn policy khó quản lý. Nếu backend chỉ hỗ trợ TTL theo dataset, có thể cần route telemetry từ Collector sang dataset riêng dựa trên Resource attributes đã được chuẩn hóa.

### 5.2. Dùng Resource attributes làm metadata định tuyến

Các Resource attributes thường hữu ích:

- `service.name`
- `service.version`
- `deployment.environment.name`
- `cloud.region`
- `k8s.cluster.name`
- `k8s.namespace.name`

Chỉ dùng tenant identifier khi có mô hình multi-tenant được thiết kế rõ và backend bảo vệ đúng tenant boundary. Không đưa email, customer name, account secret hoặc user ID vào Resource chỉ để tiện lọc.

Resource metadata có thể được ánh xạ thành labels/tags/index fields. Việc đó ảnh hưởng cardinality, index size và quyền truy cập; phải kiểm tra mapping của backend thay vì giả định mọi Resource attribute đều trở thành field có thể query.

### 5.3. Ví dụ chính sách theo signal

Bảng dưới đây là mẫu để nhóm vận hành điền và phê duyệt, không phải thời hạn mặc định:

| Signal/dataset | Mục đích | Hot retention | Archive/rollup | Điều kiện xóa |
|---|---|---|---|---|
| Traces vận hành | Điều tra request và latency | Theo thời hạn được SRE phê duyệt | Chỉ archive nếu có yêu cầu điều tra dài hạn | Hết TTL, trừ hold hợp lệ |
| Traces lỗi/critical | Điều tra incident trọng yếu | Có thể dài hơn trace thường nếu backend hỗ trợ phân loại | Archive có kiểm soát nếu yêu cầu | Hết TTL riêng và hết legal hold |
| Raw metrics | Alerting và điều tra chi tiết | Theo độ phân giải cần thiết | Rollup thành chu kỳ dài hơn | Hết TTL raw |
| Aggregated metrics | Phân tích xu hướng | Có thể không cần hot index đầy đủ | Lưu lâu hơn theo mục đích | Hết hạn aggregate |
| Application logs | Debug và vận hành | Theo class và log level | Archive nếu có yêu cầu | TTL và quy trình purge |
| Security/audit logs | Điều tra và audit | Theo security policy | Archive chống sửa đổi nếu cần | Hết thời hạn chính sách và legal hold |

Không điền số ngày theo cảm tính. Chủ sở hữu dữ liệu cần cân bằng thời gian phát hiện incident, thời gian điều tra, yêu cầu kiểm toán, độ nhạy cảm và chi phí.

### 5.4. Ví dụ cấu hình retention của Prometheus

Prometheus local TSDB có retention theo thời gian và theo dung lượng. Trong cấu hình Prometheus hiện hành, có thể khai báo dưới `storage.tsdb.retention`:

```yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 80GB
```

Đây chỉ là ví dụ minh họa cho Prometheus local storage. Nếu không đặt cả hai tùy chọn time và size, retention time mặc định là 15 ngày. Khi cả hai được cấu hình, điều kiện nào đạt trước sẽ kích hoạt xóa block cũ. Dung lượng cần chừa cho WAL, head chunks và compaction; không cấp volume đúng bằng giá trị retention size. Các command-line flags cũ cho time/size retention đã deprecated để chuyển sang cấu hình file; kiểm tra hướng dẫn đúng Prometheus version trước khi áp dụng.

Prometheus local storage là storage đơn node, không tự cung cấp replication/cluster durability. Nếu cần lưu trữ dài hạn hoặc HA, cần thiết kế remote storage/backend riêng. Không áp dụng ví dụ Prometheus này cho trace/log backends.

## 6. Backup, restore và retention là ba chính sách liên quan

Backup giúp phục hồi khi storage hỏng hoặc dữ liệu bị xóa nhầm. Retention xác định thời gian dữ liệu được phép tồn tại trong hệ thống sử dụng. Restore đưa dữ liệu từ backup trở lại. Ba hoạt động này phải phối hợp:

- Backup không được giữ vô hạn nếu dữ liệu gốc đã hết retention.
- Restore không được vô tình hồi sinh dữ liệu đã bị xóa hợp lệ.
- Snapshot/replica có thể chứa bản sao cũ sau khi bản chính đã hết TTL.
- Archive có thể có thời hạn riêng nhưng vẫn thuộc cùng data governance.
- Backup encryption keys và quyền khôi phục cũng cần quản lý.

### 6.1. Backup retention

Định nghĩa riêng:

- Tần suất snapshot/backup.
- Số bản full/incremental giữ lại.
- Vị trí và region lưu backup.
- Mức mã hóa và quyền truy cập.
- Thời hạn backup.
- Thời gian phục hồi mục tiêu (RTO) và điểm phục hồi (RPO).
- Cách loại trừ hoặc tái áp dụng deletion requests sau restore.

Không nên coi snapshot là một archive truy vấn được nếu chưa có quy trình restore/index. Ngược lại, archive queryable vẫn cần retention, access control và deletion policy.

### 6.2. Restore và deletion ledger

Nếu một subject/tenant đã được xóa nhưng backup cũ vẫn tồn tại, restore có thể đưa dữ liệu đó trở lại. Một cách quản lý là giữ deletion ledger có kiểm soát: danh sách yêu cầu xóa, phạm vi dữ liệu, thời điểm, hệ thống đã xử lý và trạng thái backup. Sau restore, chạy lại các thao tác purge/TTL cần thiết trước khi mở dữ liệu cho người dùng.

Deletion ledger cũng là dữ liệu cần bảo vệ. Chỉ lưu định danh và trạng thái tối thiểu đủ để thực thi, giới hạn quyền truy cập và không biến ledger thành một bản sao chứa đầy đủ dữ liệu đã xóa.

### 6.3. Replica và disaster recovery

Replication giúp availability nhưng không nhất thiết tạo bản sao độc lập trước thao tác xóa. Một delete có thể được replicate đến mọi replica; snapshot cũ vẫn có thể còn. Xác định rõ:

- Replica đồng bộ hay bất đồng bộ.
- Retention được thực thi ở primary, shard hay từng object store.
- Snapshot có được xóa/expire theo cùng policy không.
- DR region có nhận dữ liệu vượt biên giới hoặc residency boundary không.
- Sau failover, retention jobs có tiếp tục chạy không.

## 7. Xóa dữ liệu xuyên qua các bản sao

Một yêu cầu xóa không kết thúc khi query không còn trả về record. Dữ liệu có thể còn ở:

- Raw data tables/chunks.
- Inverted indexes, search indexes và metadata indexes.
- Replicas, shards và read replicas.
- Query caches, materialized views và rollups.
- Object storage archives.
- Backups, snapshots và disaster recovery copies.
- Export files, data lake, SIEM hoặc hệ thống downstream.
- Persistent queues của Collector hoặc message broker.
- Developer laptops, incident attachments và report exports.

### 7.1. Xác định phạm vi xóa

Trước khi xóa, xác định:

1. Chủ thể/tenant/service hoặc data class liên quan.
2. Khoảng thời gian và timezone.
3. Trace IDs, log IDs, metric dimensions hoặc identifiers có thể tìm kiếm.
4. Dataset/index/bucket và mọi bản sao downstream.
5. Backup/snapshot chứa cùng khoảng dữ liệu.
6. Có yêu cầu giữ lại do legal hold, audit hoặc incident investigation hợp lệ hay không.

Telemetry thường được tối ưu cho query theo thời gian và dimensions, không phải mọi record đều có định danh người dùng ổn định. Nếu cần thực hiện deletion theo subject, phải thiết kế identifier phù hợp ngay từ đầu và không tạo metric labels có cardinality cao chỉ để hỗ trợ xóa.

### 7.2. Logical delete và physical purge

Quy trình nên có trạng thái:

- Requested: yêu cầu được ghi nhận.
- Scoped: đã xác định dataset, thời gian và bản sao.
- Blocked/held: bị giữ lại theo quy trình phê duyệt hợp lệ.
- Logical delete: dữ liệu không còn hiển thị trong query thông thường.
- Physical purge: dữ liệu đã được loại khỏi storage/index/replica theo khả năng hệ thống.
- Backup expiry: bản sao backup đã hết vòng đời hoặc được xử lý theo policy.
- Verified: có bằng chứng từ các hệ thống trong phạm vi.

Không đánh dấu “xóa hoàn tất” khi mới chạy một lệnh delete trên primary mà chưa kiểm tra index, replica và backup policy.

### 7.3. Late-arriving telemetry và replay

Dữ liệu có thể đến trễ do SDK batch, Collector retry, persistent queue hoặc message broker. Nếu một record đã bị xóa nhưng bản sao cũ vẫn còn trong queue, nó có thể được gửi lại sau khi backend phục hồi. Vì vậy deletion policy cần cân nhắc:

- Có chặn ingest đối với tenant/subject đã bị xóa không?
- Có lọc dữ liệu cũ dựa trên event timestamp không?
- Có xóa backlog tương ứng trong queue/broker không?
- Có cơ chế chống replay hoặc quarantine trước khi ghi vào backend không?
- TTL dựa trên event time hay ingestion time?

Nếu không kiểm soát replay, dữ liệu đã xóa có thể xuất hiện lại. Retention job cần phối hợp với ingestion policy và deletion ledger.

## 8. Access control và audit của hệ lưu trữ

Retention không giảm rủi ro nếu mọi người vẫn có thể đọc và export dữ liệu nhạy cảm. Backend cần:

- RBAC theo role và tenant.
- Quyền query, export, delete và thay đổi retention tách biệt.
- Least privilege cho service accounts, dashboards và automation.
- MFA/SSO cho quyền quản trị khi nền tảng hỗ trợ.
- Audit log cho query nhạy cảm, export lớn, thay đổi policy và delete actions.
- Giới hạn truy vấn rộng, export hàng loạt và API tokens.
- Quy trình cấp quyền tạm thời cho incident responders.

Ví dụ phân quyền:

| Role | Quyền phù hợp |
|---|---|
| Application developer | Xem telemetry của service/môi trường được giao |
| On-call engineer | Query traces/logs phục vụ incident trong phạm vi |
| Platform operator | Quản lý pipeline và exporter, không mặc định đọc mọi payload |
| Storage administrator | Quản lý cluster, capacity, backup và retention |
| Security auditor | Xem audit/policy evidence theo phạm vi |
| Data export operator | Export theo phê duyệt và có audit |

Quyền thay đổi retention có thể làm dữ liệu bị xóa sớm hoặc giữ lâu hơn. Hãy tách quyền này khỏi quyền query thông thường và ghi lại người phê duyệt.

## 9. Encryption, tenant isolation và data residency

### 9.1. Encryption in transit

Collector gửi dữ liệu đến backend qua TLS/mTLS khi đi qua network không tin cậy. Quản lý CA, certificate rotation, authentication và secret theo vòng đời. Không dùng cấu hình bỏ kiểm tra certificate chỉ để xử lý lỗi kết nối.

### 9.2. Encryption at rest

Storage backend cần mã hóa volume/database/object storage theo khả năng nền tảng. Xác định:

- Ai quản lý encryption keys.
- Cách xoay key và thu hồi key.
- Snapshot/backup có dùng cùng cơ chế mã hóa không.
- Có thể giới hạn key theo tenant hoặc data class không.
- Quy trình phục hồi khi key bị mất hoặc hết hạn.

### 9.3. Tenant isolation

Trong môi trường nhiều team hoặc khách hàng, tách tenant bằng cơ chế backend hỗ trợ như account/project/dataset/index/namespace và RBAC. Không chỉ dựa trên một label tenant mà không có enforcement ở query/storage layer.

Kiểm thử rằng user của tenant A không thể query, export hoặc delete dữ liệu tenant B. Kiểm tra cả dashboard variables, API tokens, alert rules và archive access.

### 9.4. Data residency

Telemetry có thể chứa thông tin về người dùng, hạ tầng, request path hoặc hành vi hệ thống. Khi backend replicate sang region khác hoặc dùng SaaS, xác định nơi dữ liệu chính, replica, backup, support bundle và disaster recovery được lưu. Việc route telemetry đến một endpoint gần ứng dụng không tự bảo đảm dữ liệu không rời region.

## 10. Dùng SaaS hay tự vận hành backend

### 10.1. Backend SaaS

Nhà cung cấp thường vận hành storage infrastructure, replication, encryption platform và một phần backup. Khách hàng vẫn cần:

- Chọn retention plan/setting phù hợp với mục đích.
- Xác minh TTL thực tế cho traces, metrics, logs và archive.
- Cấu hình tenant, RBAC, SSO và audit.
- Kiểm tra export API, deletion workflow và backup expiration.
- Xác định data residency, subprocessor và thời hạn xóa theo hợp đồng.
- Giới hạn dữ liệu nhạy cảm trước khi gửi.

Không dựa duy nhất vào mô tả marketing “secure” hoặc “compliant”; cần kiểm tra cấu hình và thỏa thuận dịch vụ áp dụng cho tenant.

### 10.2. Self-hosted backend

Tổ chức chịu trách nhiệm vận hành toàn bộ hoặc phần lớn:

- Database/cluster lifecycle và patching.
- Disk, object storage, capacity, compaction và retention jobs.
- Backup, restore, replication và disaster recovery.
- Encryption keys, RBAC, audit và tenant isolation.
- Monitoring của storage và job xóa.
- Incident response khi dữ liệu bị lộ, mất hoặc không xóa đúng hạn.

Self-hosted cho phép kiểm soát sâu hơn nhưng làm tăng gánh nặng vận hành. Chọn mô hình theo năng lực đội ngũ, yêu cầu kiểm soát và chi phí toàn vòng đời.

## 11. Thiết kế ma trận retention

Mỗi dataset nên có một bản ghi chính sách có thể review. Mẫu:

| Trường | Nội dung cần ghi |
|---|---|
| Dataset/signal | traces, metrics, logs hoặc archive |
| Data owner | Team chịu trách nhiệm nghiệp vụ |
| Storage owner | Team quản lý backend |
| Purpose | Điều tra, SLO, audit, capacity hoặc mục đích khác |
| Data classification | Public/Internal/Confidential/Restricted theo taxonomy tổ chức |
| Source and route | SDK, Collector pipeline, exporter và destination |
| Retention basis | Event time, ingestion time hoặc mốc khác |
| Hot retention | Thời hạn trong lớp truy vấn nhanh |
| Archive/rollup | Có chuyển lớp hoặc downsample không |
| Maximum retention | Giới hạn cuối cùng bao gồm archive |
| Access groups | Role/tenant được query/export |
| Deletion workflow | TTL, API delete, purge, backup expiry |
| Residency | Region, replica và backup location |
| Evidence | Dashboard, audit, job status và test report |
| Review date | Ngày xem xét lại policy |

### 11.1. Ví dụ ma trận minh họa

| Dataset | Purpose | Hot | Archive | Access | Owner |
|---|---|---|---|---|---|
| Production traces | Incident và latency investigation | Thời hạn do SRE phê duyệt | Chỉ khi có yêu cầu điều tra dài hạn | On-call, service team | Observability |
| Production application logs | Debug và vận hành | Theo class và log level | Theo policy đã phê duyệt | Service team, on-call | Application + platform |
| Security audit logs | Điều tra và audit | Theo security policy | Archive chống sửa đổi nếu cần | Security/auditor | Security |
| Raw infrastructure metrics | Alert và capacity | Độ phân giải cao trong khoảng vận hành | Có thể downsample | SRE/platform | Infrastructure |
| Aggregated business metrics | Xu hướng kinh doanh | Theo nhu cầu dashboard | Có thể giữ dài hơn raw | Business roles | Data owner |

Đây là mẫu minh họa không chứa số ngày. Tổ chức phải xác định thời hạn cụ thể từ mục đích, luật/quy định áp dụng, hợp đồng và yêu cầu vận hành.

### 11.2. Cơ chế phê duyệt thay đổi

Một thay đổi retention nên có:

1. Lý do và dataset bị ảnh hưởng.
2. Owner dữ liệu và owner storage.
3. Tác động đến điều tra incident, audit và chi phí.
4. Kế hoạch migration/rollup/archive nếu có.
5. Cách xử lý dữ liệu cũ khi rút ngắn thời hạn.
6. Cách xác minh policy mới có hiệu lực.
7. Rollback/mitigation nếu xóa nhầm.

Rút ngắn retention có thể xóa dữ liệu lịch sử; kéo dài retention có thể tăng rủi ro và chi phí. Cả hai đều cần change control.

## 12. Kiểm thử retention và deletion

Không chỉ đọc cấu hình rồi kết luận policy đang hoạt động. Cần kiểm thử từ đầu đến cuối:

### 12.1. Sentinel records

Tạo dữ liệu test có marker duy nhất cho từng signal:

- Trace có span attribute test marker.
- Log record có body/attribute test marker.
- Metric series có label test có cardinality thấp.

Ghi lại event timestamp, ingestion time, tenant, dataset và backend query result. Dùng marker không chứa PII hoặc bí mật.

### 12.2. Kiểm tra hết hạn

1. Đặt retention ngắn trong môi trường test.
2. Gửi dữ liệu trước và sau mốc thời gian.
3. Xác nhận query visibility theo thời gian.
4. Chờ chu kỳ TTL/compaction thực tế của backend.
5. Kiểm tra index, raw store, archive và replica theo công cụ quản trị.
6. Ghi lại độ trễ từ lúc hết hạn logic đến lúc purge vật lý.

Không giả định TTL chạy tức thì. Một số hệ thống thực thi cleanup nền theo block/partition hoặc lịch compaction.

### 12.3. Kiểm tra backup và restore

1. Tạo snapshot chứa marker test.
2. Xóa marker khỏi primary theo policy.
3. Restore snapshot vào môi trường cô lập.
4. Xác nhận deletion ledger hoặc quy trình purge được áp dụng trước khi dữ liệu được mở lại.
5. Xác nhận marker không xuất hiện trong nơi truy cập bình thường sau restore.

### 12.4. Kiểm tra tenant isolation

Tạo hai tenant test với marker khác nhau. Dùng role thuộc tenant A thử query/export/delete dữ liệu tenant B; kết quả phải bị từ chối. Thử cả API, dashboard và archive storage.

### 12.5. Kiểm tra late data và replay

Đưa một record có event timestamp cũ qua queue/replay sau khi policy retention đã chạy. Xác nhận backend áp dụng đúng TTL basis và deletion rule. Nếu dữ liệu thuộc subject đã xóa, kiểm tra ingestion filter/quarantine có ngăn nó xuất hiện lại hay không.

## 13. Theo dõi và bằng chứng vận hành

Chủ sở hữu backend và platform nên theo dõi:

- Dung lượng raw/index/archive theo signal và tenant.
- Ingestion rate và storage growth.
- Retention job success/failure và thời gian cleanup.
- Dữ liệu quá hạn nhưng chưa purge.
- Backup age, backup expiration và restore test results.
- Delete requests: pending, blocked, completed, failed.
- Số bản sao/region và replication lag.
- RBAC changes, query/export audit và admin operations.
- Collector exporter failures, queue backlog và persistent queue disk usage.

Một Collector running hoặc exporter trả success không chứng minh dữ liệu đã được lưu bền vững và queryable ở destination. Hãy xác minh dữ liệu đến nơi, truy vấn được khi còn hạn và biến mất sau khi policy hết hạn. Internal telemetry của Collector giúp quan sát đường nhận/xuất, còn backend metrics/audit mới chứng minh storage và retention hoạt động.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một retention cho mọi signal | Logs nhạy cảm có thể bị giữ quá lâu; metrics lịch sử có thể bị xóa quá sớm | Tách policy theo signal, data class và mục đích |
| Nghĩ Collector quyết định retention backend | Dữ liệu vẫn nằm lâu trong storage đích | Cấu hình TTL/retention tại backend |
| Nghĩ sampling là deletion | Dữ liệu đã được export vẫn tồn tại đến khi TTL/xóa | Quản lý sampling và retention riêng |
| Nghĩ backup tuân theo TTL primary | Snapshot có thể giữ dữ liệu lâu hơn | Đặt backup lifecycle và deletion workflow |
| Chỉ xóa primary index | Replica/archive/cache còn bản sao | Xây dựng deletion inventory và xác minh purge |
| Dùng event time nhưng không kiểm soát late arrival | Dữ liệu cũ có thể được ingest lại | Định nghĩa TTL basis, replay filter và deletion ledger |
| Không tách quyền query và delete | Người dùng có thể xóa hoặc export ngoài nhiệm vụ | RBAC/least privilege và audit |
| Gắn PII vào metric labels | Cardinality và phạm vi dữ liệu nhạy cảm tăng | Data minimization và label allowlist |
| Dùng service.name làm tenant boundary duy nhất | Tenant isolation không được enforce ở storage | Dùng backend tenant controls và RBAC |
| Không test restore | Dữ liệu đã xóa có thể quay lại | Test deletion ledger sau restore |
| Không giám sát retention job | TTL có thể ngừng chạy mà không ai biết | Alert job failures và stale expired data |
| Coi archive là đã xóa raw data | Raw/index/backup vẫn còn | Xác định rõ archive, purge và maximum retention |

## 15. Quy trình áp dụng trong module Java/Spring Boot

1. **Kiểm kê telemetry:** liệt kê Resource attributes, span attributes/events, metric dimensions và log fields do ứng dụng phát.
2. **Phân loại dữ liệu:** xác định trường nào là dữ liệu vận hành, bí mật, PII hoặc dữ liệu bị hạn chế.
3. **Định nghĩa mục đích:** mỗi dataset phục vụ điều tra, SLO, audit hay phân tích nào.
4. **Chọn sampling/minimization:** giảm dữ liệu không cần thiết ngay ở nguồn; không dùng retention để bù cho thu thập quá mức.
5. **Thiết kế Collector route:** tách signals hoặc data classes sang destination phù hợp khi backend cần policy khác nhau.
6. **Chọn backend:** xác minh TTL, index, backup, deletion, RBAC, residency và API vận hành.
7. **Ghi ma trận retention:** owner, scope, clock basis, hot/archive/max retention và deletion workflow.
8. **Cấu hình storage:** đặt TTL/retention/compaction/rollup ở destination và backup lifecycle tương ứng.
9. **Bảo vệ truy cập:** TLS/mTLS, encryption at rest, tenant isolation, RBAC và audit.
10. **Kiểm thử:** sentinel expiry, deletion, late data, replay, restore và tenant isolation.
11. **Theo dõi:** retention jobs, storage growth, delete backlog và query/export access.
12. **Review định kỳ:** rà soát khi thêm service, attributes, tenant, backend hoặc thay đổi yêu cầu dữ liệu.

## 16. Checklist tự đánh giá

- [ ] Tôi giải thích được retention khác sampling, queue, retry, backup và archive.
- [ ] Tôi biết OpenTelemetry không quy định một TTL chung cho mọi backend.
- [ ] Tôi xác định được owner ứng dụng, Collector, storage, security và consumer.
- [ ] Tôi có retention riêng cho traces, metrics và logs.
- [ ] Tôi định nghĩa mốc tính TTL: event time, ingestion time hay mốc khác.
- [ ] Tôi biết raw data, index, rollup, archive và backup đều có lifecycle riêng.
- [ ] Tôi cấu hình TTL ở đúng hệ lưu trữ đích.
- [ ] Tôi có RBAC, tenant isolation, encryption và audit.
- [ ] Tôi có quy trình xóa cả replica, cache, archive và backup.
- [ ] Tôi kiểm soát late arrival/replay để dữ liệu đã xóa không xuất hiện lại.
- [ ] Tôi kiểm thử retention expiry, restore và deletion.
- [ ] Tôi có bằng chứng vận hành cho retention jobs và purge.

## Kết luận

Chính sách lưu giữ telemetry là trách nhiệm phối hợp giữa nhóm phát dữ liệu, nhóm Collector/platform, chủ sở hữu backend và nhóm quản trị dữ liệu. Ứng dụng phải giảm thiểu và phân loại dữ liệu ngay từ nguồn; Collector bảo vệ, xử lý và định tuyến theo pipeline; hệ lưu trữ đích chịu trách nhiệm TTL/retention, index, archive, backup, access control và deletion. Traces, metrics và logs có đặc tính khác nhau nên cần policy theo signal và mục đích. Backup, replica, cache và queue cũng có lifecycle riêng; xóa khỏi primary chưa chắc đã purge mọi bản sao. Hãy lập ma trận retention có owner, cấu hình tại destination, kiểm thử expiry/restore/replay và duy trì bằng chứng để chứng minh dữ liệu được giữ đúng thời hạn và xóa đúng phạm vi.

## Tài liệu tham khảo

- [OpenTelemetry — Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [OpenTelemetry — Collector architecture](https://opentelemetry.io/docs/collector/architecture/)
- [OpenTelemetry — Collector security](https://opentelemetry.io/docs/security/)
- [OpenTelemetry — Collector internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [Prometheus — Storage and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration and retention settings](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
