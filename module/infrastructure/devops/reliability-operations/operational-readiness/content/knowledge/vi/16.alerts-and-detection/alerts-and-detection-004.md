# Phát hiện thiếu dữ liệu thay vì coi đó là hệ thống khỏe mạnh

Một dashboard không có cảnh báo đỏ chưa chắc đang cho thấy hệ thống khỏe mạnh. Có thể ứng dụng đã ngừng gửi metric, collector bị treo, log pipeline bị nghẽn, exporter không scrape được dữ liệu hoặc một job quan trọng không còn phát sinh sự kiện. Nếu màn hình chỉ hiển thị các giá trị đang nhận được, sự im lặng có thể bị hiểu nhầm thành không có lỗi.

Đây là một dạng silent failure: hệ thống giám sát mất khả năng quan sát một thành phần nhưng không phát hiện chính sự mất mát đó. Ví dụ, một dịch vụ thanh toán ngừng phát sinh transaction metric. Dashboard có thể hiển thị số giao dịch bằng 0 và người trực nghĩ lưu lượng đang thấp, trong khi thực tế request bị chặn trước khi tới ứng dụng. Một pipeline xử lý đơn có thể ngừng tiêu thụ message nhưng không phát alert vì metric consumer lag không còn được cập nhật. Một backup job không chạy có thể khiến dashboard backup không có lỗi mới, dù dữ liệu không còn được bảo vệ.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nhóm cần chứng minh rằng dữ liệu quan sát quan trọng có hợp đồng về sự hiện diện, độ mới, tính đầy đủ và nguồn phát; đồng thời có cảnh báo khi dữ liệu đó biến mất hoặc đến muộn. Operational Readiness Review (ORR) phải kiểm tra cả tình trạng dịch vụ lẫn sức khỏe của chính đường ống monitoring. Mục tiêu là phân biệt được “không có sự kiện” với “không nhận được dữ liệu”, và bảo đảm sự im lặng không tự động được coi là trạng thái tốt.

## 1. Vì sao thiếu dữ liệu là một tín hiệu vận hành?

Monitoring thường tập trung vào giá trị metric: CPU cao, error rate tăng, latency vượt ngưỡng hoặc queue depth lớn. Nhưng để diễn giải một giá trị, người vận hành phải biết dữ liệu có được thu thập đầy đủ và cập nhật đúng nhịp hay không.

Thiếu dữ liệu có thể chỉ ra:

- Service không còn hoạt động hoặc không phát metric.
- Exporter, agent hoặc collector bị dừng.
- Scrape target bị mất, DNS lỗi hoặc credential hết hạn.
- Telemetry bị drop do queue đầy, backpressure hoặc rate limit.
- Log/trace pipeline bị lỗi sau khi dữ liệu rời ứng dụng.
- Một job định kỳ không chạy hoặc không gửi kết quả.
- Một consumer không còn xử lý message nhưng heartbeat cũng ngừng.
- Một tenant, region hoặc shard biến mất khỏi tập dữ liệu.
- Dashboard hoặc query bị đổi filter khiến một phần dữ liệu không còn được hiển thị.
- Schema/label thay đổi làm truy vấn cũ không tìm thấy series.

Không phải mọi trường hợp không có dữ liệu đều là lỗi. Một hệ thống có thể không có request vào ban đêm, một batch job có thể không chạy vào ngày nghỉ, hoặc một metric chỉ xuất hiện khi có lỗi. Điều cần thiết là xác định trước dữ liệu nào phải xuất hiện, với tần suất nào và trong điều kiện nào.

### Ba trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Zero / không phát sinh | Nguồn vẫn hoạt động và xác nhận giá trị bằng 0 | Có thể là trạng thái hợp lệ nếu phù hợp với hoạt động dự kiến |
| Missing / không có mẫu | Không nhận được dữ liệu hoặc không có series trong truy vấn | Chưa thể kết luận hệ thống khỏe; cần xác minh nguồn và đường thu thập |
| Stale / dữ liệu cũ | Có mẫu nhưng thời điểm cập nhật đã quá giới hạn | Dữ liệu hiện tại không còn đại diện cho trạng thái thật |

Giá trị 0, giá trị null và không có series là ba trường hợp khác nhau. Dashboard cần thể hiện chúng rõ ràng. Không chuyển missing thành 0 chỉ để biểu đồ liên tục hoặc tránh khoảng trống; thao tác đó có thể che giấu sự cố thu thập.

## 2. Xác định hợp đồng dữ liệu quan sát

Hợp đồng dữ liệu quan sát (observability data contract) mô tả dữ liệu nào cần được phát, nguồn nào phát, chu kỳ dự kiến, độ mới tối đa, mức đầy đủ cần đạt và cách phát hiện khi hợp đồng bị vi phạm.

Với mỗi metric, log stream, trace stream hoặc kết quả job quan trọng, cần ghi:

- **Producer:** Service, exporter, agent, scheduler hoặc hệ thống tạo dữ liệu.
- **Signal:** Metric, log, trace, heartbeat, event hoặc job result.
- **Identity:** Service, environment, region, tenant, shard hoặc job name.
- **Expected cadence:** Chu kỳ dự kiến hoặc điều kiện phát sinh.
- **Freshness objective:** Thời gian tối đa từ lúc dữ liệu được tạo đến khi có thể truy vấn.
- **Completeness objective:** Tỷ lệ hoặc số lượng dữ liệu dự kiến phải nhận.
- **Timestamp semantics:** Thời điểm sự kiện xảy ra, được tạo, gửi và ingest.
- **Validation:** Kiểm tra schema, sequence, counter, checksum hoặc expected event.
- **Owner:** Nhóm chịu trách nhiệm khi dữ liệu thiếu.
- **Failure action:** Cảnh báo, chuyển cấp, chuyển sang nguồn quan sát khác hoặc đánh dấu monitoring degraded.

Ví dụ, metric payment_requests_total có thể tăng theo request, nhưng chỉ số đó không cho biết pipeline metric còn hoạt động nếu không có tín hiệu heartbeat riêng. Hợp đồng cần quy định service phải phát telemetry heartbeat đều đặn ngay cả khi không có giao dịch, hoặc một probe bên ngoài phải kiểm tra đường đi của metric.

### Mẫu hợp đồng dữ liệu

~~~yaml
observability_contract:
  signal: "payment_service_heartbeat"
  producer: "payment-api"
  scope:
    environment: "production"
    regions:
      - "region-a"
      - "region-b"
  expected_cadence_seconds: 30
  maximum_freshness_seconds: 120
  completeness:
    expected_sources: 2
    minimum_reporting_sources: 2
  timestamps:
    event_time: "producer timestamp"
    ingest_time: "telemetry backend timestamp"
  validation:
    required_labels:
      - "service"
      - "environment"
      - "region"
  owner: "Payment Platform on-call"
  missing_data_action: "alert"
~~~

Đây là mẫu mô tả, không phải schema chuẩn dùng trực tiếp cho mọi monitoring platform. Chu kỳ, ngưỡng và số nguồn phải dựa trên đặc tính hệ thống thực tế.

## 3. Freshness: dữ liệu có còn mới không?

Freshness là độ mới của dữ liệu tại thời điểm người vận hành sử dụng nó. Một metric có thể tồn tại nhưng mẫu cuối cùng đã được gửi từ 30 phút trước. Nếu dashboard vẫn hiển thị giá trị đó như trạng thái hiện tại, người trực có thể đưa ra quyết định sai.

### Phân biệt event time và ingest time

- **Event time:** Thời điểm sự kiện thực sự xảy ra ở producer.
- **Send time:** Thời điểm producer hoặc agent gửi dữ liệu.
- **Ingest time:** Thời điểm backend nhận và lưu dữ liệu.
- **Query time:** Thời điểm dashboard hoặc alert đánh giá dữ liệu.

Khoảng cách giữa các mốc giúp xác định vị trí trễ:

| Quan sát | Khả năng cần điều tra |
|---|---|
| Event time mới, ingest time cũ | Đồng hồ producer hoặc timestamp bị sai |
| Event time cũ, ingest time mới | Producer gửi batch trễ hoặc replay dữ liệu cũ |
| Send time mới, ingest time không tăng | Network, collector, exporter hoặc backend ingestion |
| Ingest time mới, query không thấy | Query/filter/index/retention hoặc dashboard issue |
| Không có event, heartbeat vẫn mới | Có thể thực sự không phát sinh hoạt động |
| Cả event và heartbeat đều mất | Producer, agent hoặc đường thu thập có thể đã dừng |

Không dùng timestamp của producer làm bằng chứng duy nhất về freshness nếu đồng hồ host không được đồng bộ. Với pipeline phân tán, nên giữ cả event time và ingest time để đo độ trễ đầu-cuối.

### Đặt freshness objective

Freshness objective cần phụ thuộc vào mục đích sử dụng:

- Alert sự cố critical có thể cần dữ liệu cập nhật trong vài chục giây.
- Dashboard điều hành có thể chấp nhận độ trễ vài phút.
- Báo cáo tổng hợp hằng ngày có thể chấp nhận dữ liệu đến muộn theo batch window.
- Backup report cần có dấu thời gian lần chạy gần nhất và thời hạn tối đa giữa hai lần backup thành công.

Không áp dụng cùng một freshness threshold cho mọi signal. Ngưỡng quá ngắn tạo false positive khi có jitter bình thường; ngưỡng quá dài khiến người trực phát hiện sự cố muộn. Hãy đo phân phối độ trễ trong điều kiện bình thường và khi tải cao, sau đó đặt ngưỡng có buffer phù hợp.

### Cảnh báo dữ liệu stale

Alert stale nên kiểm tra thời gian ingest hoặc thời điểm cập nhật gần nhất. Ví dụ pseudo-query:

~~~text
IF now - last_successful_ingest_time(signal) > freshness_limit
THEN alert "telemetry_stale"
~~~

Với metric time series, cần cẩn thận khi query không trả series: biểu thức tính tuổi mẫu có thể không có kết quả để so sánh. Khi đó cần một kiểm tra riêng cho absence/no-data, hoặc một heartbeat từ nguồn độc lập.

## 4. Completeness: có nhận đủ dữ liệu dự kiến không?

Completeness là mức độ dữ liệu thực nhận so với dữ liệu lẽ ra phải có. Một pipeline có thể vẫn gửi metric nhưng mất một phần producer, region, tenant hoặc partition. Dashboard tổng hợp vẫn có thể trông bình thường vì dữ liệu còn lại che lấp phần bị thiếu.

Những dạng thiếu dữ liệu:

- **Missing source:** Một service hoặc exporter không còn gửi dữ liệu.
- **Missing dimension:** Một region, tenant, shard hoặc availability zone biến mất.
- **Missing interval:** Dữ liệu bị thiếu trong một khoảng thời gian.
- **Partial batch:** Job gửi một phần kết quả rồi dừng.
- **Dropped event:** Producer phát event nhưng collector hoặc broker không chuyển tiếp.
- **Sequence gap:** Số thứ tự event bị nhảy, cho thấy có bản ghi chưa đến.
- **Duplicate/late data:** Dữ liệu đến lặp hoặc muộn làm tổng hợp sai.

### So sánh expected và observed

Nếu mỗi region phải gửi một heartbeat mỗi 30 giây, hệ thống có thể so sánh tập region dự kiến với tập region vừa báo cáo. Nếu một region biến mất, alert cần chỉ ra chính xác region đó thay vì chỉ báo tổng heartbeat giảm.

Với batch job, expected count có thể dựa trên số partition, số file hoặc số record đầu vào. Cần ghi manifest hoặc control total để đối chiếu số đã nhận và số đã xử lý.

Với event stream, có thể dùng sequence number, offset, watermark hoặc producer counter để phát hiện khoảng trống. Cần hiểu semantics của hệ thống: sequence có thể không liên tục hợp lệ nếu producer cấp số trước khi commit hoặc phân vùng độc lập.

Không chỉ kiểm tra tổng. Ví dụ, một hệ thống có 5 region. Bốn region gửi 100 event/phút mỗi region, còn region thứ năm ngừng gửi hoàn toàn. Tổng event giảm từ 500 xuống 400, nhưng nếu dashboard chỉ có một biểu đồ tổng và lưu lượng biến động theo giờ, mức giảm 20% có thể không rõ ràng. Kiểm tra completeness theo region sẽ phát hiện ngay nguồn bị mất.

Tương tự, một tenant lớn có thể che lấp sự biến mất của nhiều tenant nhỏ. Với dịch vụ multi-tenant, cần xác định dimension nào phải được giám sát riêng và cách giới hạn cardinality.

## 5. Heartbeat và dead-man signal

Heartbeat là tín hiệu định kỳ cho biết một producer, worker hoặc pipeline vẫn có khả năng phát dữ liệu. Dead-man signal là cơ chế phát hiện khi tín hiệu lẽ ra phải đến nhưng không xuất hiện trong thời gian quy định.

### Heartbeat cần đại diện cho điều gì?

Một heartbeat chỉ chứng minh phần code phát heartbeat đã chạy. Nó không nhất thiết chứng minh request nghiệp vụ có thể hoàn tất, database có thể đọc/ghi, queue consumer đang xử lý message, telemetry đã đến backend hoặc toàn bộ replica đều khỏe.

Do đó, cần chọn vị trí phát heartbeat phù hợp với điều cần chứng minh. Heartbeat từ process có thể chứng minh process còn sống; synthetic transaction từ bên ngoài có thể chứng minh đường nghiệp vụ hoạt động; ingestion heartbeat có thể chứng minh telemetry backend đang nhận dữ liệu.

### Heartbeat nội bộ và probe độc lập

| Loại tín hiệu | Chứng minh điều gì | Giới hạn |
|---|---|---|
| Process heartbeat | Process còn chạy và có thể thực thi đoạn code phát tín hiệu | Không chứng minh dependency hoặc request path khỏe |
| Worker heartbeat | Worker còn sống và có thể cập nhật trạng thái | Có thể vẫn sống nhưng không xử lý được queue |
| Job completion event | Job đã báo kết quả hoàn tất | Cần xác minh kết quả và số lượng đầu vào/đầu ra |
| Exporter heartbeat | Exporter đang phát dữ liệu | Không chứng minh backend ingest thành công |
| Ingestion canary | Backend đã nhận một mẫu thử | Không chứng minh mọi producer hoặc mọi partition đều đến |
| External synthetic check | Hành trình từ ngoài vào hoạt động | Có thể chỉ kiểm tra một vùng hoặc một tài khoản thử |

Kết hợp tín hiệu ở các ranh giới khác nhau để tránh một thành phần tự báo khỏe cho chính nó trong khi đường thu thập phía sau đã lỗi.

### Dead-man switch

Dead-man switch tạo alert khi heartbeat hoặc completion signal không xuất hiện đúng hạn. Ví dụ, một backup job phải hoàn thành mỗi ngày; nếu không có completion event thành công trong 26 giờ, alert được kích hoạt. Một consumer phải cập nhật heartbeat mỗi phút; nếu quá 3 phút không có cập nhật, cần kiểm tra worker hoặc telemetry path.

Không phát heartbeat từ một scheduler độc lập nếu scheduler đó không biết job thật có hoàn thành hay không. Hãy phát completion event sau khi xác minh kết quả và gắn trạng thái success, failed hoặc partial.

## 6. Phát hiện pipeline telemetry bị đứt đoạn

Dữ liệu quan sát thường đi qua nhiều bước:

~~~text
Application -> SDK/Agent -> Collector -> Queue/Exporter -> Ingestion endpoint -> Storage/Index -> Query/Dashboard/Alert
~~~

Một điểm lỗi ở bất kỳ bước nào có thể khiến dữ liệu biến mất. Nếu chỉ kiểm tra application metric, nhóm có thể bỏ sót lỗi ở collector hoặc backend.

| Lớp | Failure mode | Dấu hiệu cần theo dõi |
|---|---|---|
| Application/SDK | Instrumentation lỗi, exporter không flush | Queue nội bộ tăng, export error, heartbeat mất |
| Agent | Process chết, config sai, permission thiếu | Agent health, restart count, target coverage |
| Collector | Pipeline processor lỗi, memory limiter drop | Accepted/refused/dropped records, queue usage |
| Network | DNS, TLS, firewall hoặc route lỗi | Connection failure, retry, send latency |
| Queue/broker | Partition unavailable, backlog, retention | Consumer lag, oldest event age, publish failure |
| Exporter | Credential hết hạn, rate limit, endpoint đổi | Export error, HTTP status, retry exhaustion |
| Ingestion backend | Quota, storage, index hoặc tenant limit | Rejected samples, ingest latency, write errors |
| Storage/index | Disk full, shard unavailable, retention issue | Write failure, indexing lag, storage watermark |
| Query/dashboard | Filter sai, schema đổi, query timeout | No data trong panel, query error, panel coverage |
| Alerting | Rule không evaluate, notification route lỗi | Evaluation timestamp, pending alert, delivery receipt |

### Giám sát chính hệ thống monitoring

Monitoring stack cần có health signal độc lập với chính đường dữ liệu mà nó giám sát. Một số cách:

- Gửi canary metric/event qua cùng pipeline và xác minh backend nhận được.
- Theo dõi collector accepted/refused/dropped count.
- Kiểm tra số target đang scrape so với inventory dự kiến.
- Theo dõi queue lag và tuổi record cũ nhất.
- Kiểm tra ingestion latency và rejected sample.
- Theo dõi thời điểm rule evaluation và notification delivery.
- Có probe ngoài hệ thống chính để kiểm tra dashboard/alert endpoint.

Nếu monitoring stack mất khả năng cảnh báo, cần một đường báo động dự phòng như synthetic check từ provider khác, dead-man alert hoặc kênh escalation độc lập.

## 7. Phân biệt không có hoạt động và không có telemetry

Đây là điểm quan trọng nhất khi thiết kế cảnh báo missing data. Nếu hệ thống không có request, transaction metric có thể hợp lệ bằng 0. Nếu hệ thống không có heartbeat hoặc dữ liệu ingest, chưa thể kết luận không có hoạt động.

| Dữ liệu | Zero có thể hợp lệ khi | Missing cần điều tra khi |
|---|---|---|
| Request count | Không có người dùng truy cập trong khoảng đó | Service không còn gửi metric hoặc target biến mất |
| Error count | Không có lỗi | Không có sample mới trong khi service phải phát heartbeat |
| Queue depth | Queue đang rỗng và exporter cập nhật liên tục | Exporter không cập nhật hoặc consumer/broker mất kết nối |
| Backup success | Job hoàn tất và báo số thành công | Không có completion event trong lịch dự kiến |
| Payment transaction | Không có giao dịch trong khoảng được phép | Synthetic/canary traffic có gửi nhưng metric không xuất hiện |
| Consumer processed count | Không có message và consumer vẫn heartbeat | Có message nhưng offset/heartbeat không tiến triển |
| Audit event | Không có hành động cần audit | Producer hoặc pipeline audit bị gián đoạn |

### Không dùng quy tắc thay missing thành 0 thiếu ngữ cảnh

Một số query language cho phép thay series không tồn tại bằng giá trị 0 để dashboard dễ đọc. Cách này có thể hữu ích cho metric đếm sự kiện khi nguồn được xác nhận còn hoạt động. Nhưng nếu áp dụng trước khi kiểm tra availability/freshness của producer, missing series sẽ bị biến thành zero và che giấu telemetry outage.

Mô hình an toàn hơn:

1. Kiểm tra producer/target còn được phát hiện không.
2. Kiểm tra sample mới nhất có trong freshness window không.
3. Kiểm tra ingestion path có hoạt động không.
4. Sau đó mới diễn giải giá trị metric, kể cả giá trị 0.

Nếu không thể xác minh dữ liệu, hiển thị unknown hoặc no data và phát cảnh báo phù hợp thay vì tự động hiển thị khỏe mạnh.

## 8. Thiết kế cảnh báo cho missing, stale và incomplete data

Một cảnh báo tốt mô tả điều gì đang thiếu, phạm vi nào bị ảnh hưởng, dữ liệu cuối cùng được nhận khi nào và ai cần hành động. Cảnh báo không nên chỉ ghi “No data”.

| Alert | Điều kiện | Hành động gợi ý |
|---|---|---|
| Producer heartbeat missing | Không có heartbeat trong freshness window | Kiểm tra process, agent và nguồn phát |
| Target missing | Target biến mất khỏi discovery/inventory | Kiểm tra service discovery, endpoint và quyền scrape |
| Telemetry stale | Mẫu cuối cùng quá cũ | Xác định điểm cuối cùng nhận dữ liệu |
| Ingestion gap | Canary/event không tới backend trong thời gian quy định | Kiểm tra collector, network, queue và ingestion |
| Completeness below threshold | Số nguồn/partition báo cáo thấp hơn dự kiến | Xác định nguồn hoặc dimension bị thiếu |
| Sequence gap | Có khoảng trống trong sequence/offset | Kiểm tra producer, broker, replay và consumer |
| Job completion missing | Không có kết quả job trong lịch dự kiến | Kiểm tra scheduler, job run và dependency |
| Alert pipeline unhealthy | Rule không evaluate hoặc notification không gửi | Chuyển sang monitoring fallback/escalation |

### Alert condition cần có

- Expected source hoặc inventory rõ ràng.
- Evaluation window và freshness threshold.
- Tối thiểu số mẫu hoặc số lần thiếu liên tiếp để tránh false positive.
- Severity theo tác động.
- Service/region/tenant/partition bị ảnh hưởng.
- Last-seen timestamp và ingest lag.
- Owner và runbook link.
- Hành vi khi dữ liệu trở lại.

Không đặt một alert missing data toàn cục cho mọi metric. Một metric chỉ phát khi có lỗi sẽ thường xuyên không tồn tại trong điều kiện bình thường. Hãy phân loại signal theo cadence và semantics trước khi tạo rule.

### Alert theo tầng tác động

Có thể phân loại:

- **Critical:** Mất telemetry của service cốt lõi hoặc alert path không thể phát hiện sự cố quan trọng.
- **High:** Một region, partition hoặc nguồn dữ liệu thiết yếu không báo cáo.
- **Warning:** Dữ liệu trễ hoặc completeness giảm nhưng còn nguồn dự phòng.
- **Info:** Một nguồn test hoặc thành phần không thiết yếu ngừng báo cáo trong khoảng đã biết.

Severity cần dựa trên mức độ mù giám sát và hậu quả, không chỉ dựa trên số lượng sample bị thiếu.

## 9. Kiểm tra expected-vs-observed và inventory

Để phát hiện một target biến mất, hệ thống phải biết target nào đáng lẽ phải tồn tại. Đây là lý do cần inventory hoặc danh sách nguồn dự kiến.

### Source inventory

Inventory có thể được sinh từ service registry, deployment platform, CMDB hoặc cấu hình monitoring. Cần giữ:

- Service name và owner.
- Environment, region, cluster, namespace.
- Target/endpoint hoặc exporter identity.
- Expected scrape/heartbeat cadence.
- Trạng thái active/inactive và thời điểm thay đổi.
- Các ngoại lệ có thời hạn.

Nếu inventory tự lấy từ cùng discovery path đang bị lỗi, nó có thể cùng biến mất với target. Nên có một nguồn tham chiếu độc lập hoặc kiểm tra chéo với deployment inventory.

### So sánh tập nguồn

~~~text
expected_sources = inventory của các nguồn phải báo cáo
observed_sources = các nguồn có dữ liệu mới trong freshness window
missing_sources = expected_sources - observed_sources
completeness = observed_sources / expected_sources
~~~

Với tập nguồn động, cần đồng bộ inventory với scale-up/scale-down để tránh báo động khi instance đã được chủ động xóa. Có thể dùng grace period sau deployment, nhưng grace period phải có giới hạn và được ghi nhận.

### Kiểm tra theo dimension

Đừng chỉ so sánh tổng số series. Kiểm tra coverage theo các dimension quan trọng:

- Region hoặc availability zone.
- Cluster, namespace hoặc node pool.
- Service instance hoặc workload group.
- Tenant/partition nếu yêu cầu vận hành.
- Job type, queue hoặc consumer group.
- Version/release đang chạy.

Không đưa mọi user ID hoặc request ID vào label để đạt completeness. Chọn dimension có tập giá trị được quản lý, tránh cardinality explosion và rò rỉ dữ liệu.

## 10. Phát hiện dữ liệu batch và job định kỳ bị thiếu

Batch job thường có lịch chạy rõ nên dễ định nghĩa expected completion. Tuy nhiên, job có thể chạy muộn, chạy một phần, bị retry hoặc hoàn thành nhưng không phát báo cáo.

### Completion event đáng tin cậy

Một job completion record nên chứa:

- Job name và run ID.
- Scheduled time và actual start/end time.
- Input partition/file/record count.
- Output count và trạng thái.
- Retry count.
- Checksum/control total nếu phù hợp.
- Error summary và link log.
- Producer/worker version.

Trạng thái nên phân biệt success, failed, partial, cancelled và unknown. Không coi process exit code 0 là đủ nếu job còn bước commit, upload hoặc publish output sau đó.

### Deadline và grace period

Ví dụ, báo cáo tài chính phải hoàn tất trước 06:00. Job được lên lịch 04:00, thời gian bình thường 20 phút. Có thể đặt:

- Alert warning khi chưa bắt đầu sau 04:10.
- Alert high khi chưa hoàn tất trước 05:00.
- Escalation critical khi quá 06:00 hoặc dữ liệu đầu ra không đủ.

Các mốc này phải dựa trên SLA nghiệp vụ và phân phối thời gian chạy thực tế. Không đặt grace period dài hơn thời điểm mà dữ liệu cần được sử dụng.

### Phát hiện partial success

Job có thể báo success dù chỉ xử lý một phần partition. Hãy so sánh expected input count với processed count, kiểm tra manifest và trạng thái từng partition. Một completion event tổng không đủ nếu không có bằng chứng completeness.

## 11. Phát hiện mất dữ liệu trong event stream và queue

Với event-driven system, việc không có message mới có thể là bình thường hoặc dấu hiệu producer/consumer đã dừng. Cần phân biệt trạng thái queue rỗng với trạng thái telemetry không cập nhật.

Các tín hiệu cần kết hợp:

- Producer publish rate.
- Broker accepted/rejected count.
- Consumer processed rate.
- Consumer heartbeat và offset/sequence progress.
- Queue depth và oldest message age.
- Dead-letter count.
- Event timestamp và ingest timestamp.
- Expected event volume hoặc canary message.

Ví dụ:

- Queue depth bằng 0, broker và consumer heartbeat mới: có thể không có message cần xử lý.
- Queue depth tăng, consumer processed rate bằng 0: consumer có thể bị kẹt.
- Producer publish rate bằng 0 nhưng synthetic producer canary không tới broker: có thể lỗi đường publish hoặc telemetry.
- Broker accepted count tăng nhưng consumer offset không tiến triển: cần điều tra consumer hoặc subscription.
- Không có metric nào cập nhật: chưa thể suy luận queue đang rỗng.

Với stream có partition, theo dõi từng partition hoặc nhóm partition quan trọng. Một partition không tiến triển có thể bị che bởi tổng throughput của các partition khác.

## 12. Kiểm tra synthetic và canary telemetry

Synthetic check tạo một tín hiệu có chủ đích để xác minh đường đi từ nguồn đến nơi quan sát. Canary telemetry có thể là metric, log hoặc event test được gửi theo lịch và xác minh tại backend.

Synthetic check nên kiểm tra:

- Producer hoặc probe có thể tạo tín hiệu.
- Tín hiệu đi qua agent/collector và network.
- Backend ingest và lưu dữ liệu.
- Query có thể tìm thấy tín hiệu theo ID.
- Alert/detection rule hoạt động nếu tín hiệu bị cố ý ngừng.
- Notification route gửi đến đúng kênh thử nghiệm.

Một synthetic check chỉ kiểm tra endpoint health có thể bỏ qua database, queue hoặc telemetry pipeline. Chọn probe theo mục tiêu: health, dependency, user journey hoặc telemetry ingestion.

### Canary phải được phân biệt với traffic thật

Dùng label hoặc event type rõ ràng như traffic_type=synthetic, nhưng không để label này làm thay đổi cách xử lý alert production. Canary nên dùng tài khoản và dữ liệu test an toàn; không tạo giao dịch tài chính hoặc email tới người dùng thật.

### Kiểm tra từ nhiều failure domain

Nếu tất cả probe chạy trong cùng cluster với ứng dụng, một lỗi cluster có thể làm cả service và probe biến mất. Có thể đặt một probe độc lập ở region khác hoặc dịch vụ monitoring bên ngoài để xác minh endpoint và ingestion path.

## 13. Thiết kế SLI cho chất lượng dữ liệu quan sát

Monitoring data cũng cần được xem như một dịch vụ có mục tiêu chất lượng. Một số SLI có thể đo:

| SLI | Cách hiểu |
|---|---|
| Telemetry freshness | Tỷ lệ mẫu được ingest trong freshness window |
| Source coverage | Tỷ lệ nguồn dự kiến có báo cáo mới |
| Event completeness | Tỷ lệ event/partition dự kiến được nhận và xác minh |
| Ingestion success | Tỷ lệ record được backend chấp nhận |
| Pipeline delivery latency | Thời gian từ event time đến ingest time |
| Alert evaluation freshness | Thời điểm rule được evaluate gần nhất so với lịch |
| Notification delivery | Tỷ lệ alert được gửi tới endpoint/kênh dự kiến |

Ví dụ, SLI freshness có thể được tính:

\[
\text{Freshness SLI} =
\frac{\text{số khoảng đo có dữ liệu mới trong giới hạn}}
{\text{tổng số khoảng đo dự kiến}}
\]

Với source coverage:

\[
\text{Coverage} =
\frac{\text{số nguồn expected có dữ liệu mới}}
{\text{tổng số nguồn expected}}
\]

Mẫu số phải lấy từ expected inventory hoặc lịch chạy, không chỉ từ số nguồn đang quan sát được. Nếu mẫu số được tính từ dữ liệu hiện có, nguồn mất tích sẽ tự biến mất khỏi phép đo và coverage vẫn có thể là 100%.

### SLO cho telemetry

Không nhất thiết mọi metric cần một SLO riêng. Chọn các signal cần thiết để vận hành và phát hiện sự cố. Ví dụ:

- 99,9% heartbeat của service critical được ingest trong vòng 2 phút.
- 100% backup job có completion result được ghi nhận trong deadline.
- 99,5% expected scrape target được quan sát trong mỗi cửa sổ.
- Alert critical được evaluate và gửi đến kênh on-call trong thời gian quy định.

Các con số phải do owner và stakeholder phê duyệt theo rủi ro. SLO telemetry không thay thế SLO dịch vụ; nó cho biết khả năng quan sát đủ tin cậy để vận hành theo SLO dịch vụ.

## 14. Tránh false positive và alert fatigue

No-data alert có thể gây nhiều cảnh báo sai nếu không hiểu lịch hoạt động và semantics. Một job không chạy vào cuối tuần, một service scale về 0 theo kế hoạch hoặc một metric chỉ xuất hiện khi có lỗi có thể tạo absence hợp lệ.

Biện pháp giảm false positive:

- Dùng expected schedule và maintenance window có owner.
- Đồng bộ inventory với deployment/scale event.
- Đặt grace period có giới hạn khi target mới khởi động.
- Dùng heartbeat riêng thay cho event count nếu cần biết producer còn sống.
- Chỉ alert khi nguồn lẽ ra phải báo cáo.
- Dùng nhiều mẫu liên tiếp hoặc cửa sổ đánh giá phù hợp với cadence.
- Phân biệt stale, missing, zero và partial data.
- Có suppression cho maintenance nhưng suppression phải hết hạn tự động.
- Không suppress alert về monitoring stack nếu chính nó là đường phát hiện duy nhất.

### Maintenance và suppression

Suppression cần ghi lý do, người yêu cầu, phạm vi, thời điểm bắt đầu/kết thúc và ticket liên quan. Không dùng maintenance window không thời hạn. Nếu thời gian bảo trì vượt dự kiến, owner phải gia hạn có chủ đích và đánh giá rủi ro mù giám sát.

### Tách alert theo tác động

Một exporter của môi trường development mất dữ liệu có thể chỉ cần ticket; một region production mất telemetry cho service thanh toán có thể cần page ngay. Severity cần xét mức quan trọng của service, phạm vi nguồn bị mất, probe thay thế, mức độ mù đối với incident và thời gian dự kiến để phục hồi dữ liệu.

## 15. Runbook khi dữ liệu quan sát biến mất

Runbook phải giúp người trực xác định dữ liệu bị mất ở lớp nào và liệu service thật có lỗi hay chỉ monitoring path gặp vấn đề.

### Bước 1: Xác nhận phạm vi

- Signal nào không còn cập nhật?
- Producer, service, region, tenant hoặc partition nào bị ảnh hưởng?
- Dữ liệu cuối cùng được nhận lúc nào?
- Chỉ một dashboard/query mất dữ liệu hay backend cũng không có record?
- Synthetic canary còn tới được backend không?

### Bước 2: Kiểm tra producer và target

- Service/process có còn hoạt động?
- Exporter/agent có chạy và scrape endpoint được không?
- Target có còn trong service discovery/inventory?
- Credential, certificate hoặc permission có hết hạn không?
- Cấu hình instrumentation có thay đổi trong release gần đây không?

### Bước 3: Theo dõi pipeline

- Collector có accepted/refused/dropped record?
- Queue có backlog hoặc oldest event age tăng?
- Exporter có retry, timeout hoặc rate limit?
- Backend có ingestion error, quota hoặc storage issue?
- Query/index có lỗi hoặc filter mới không?

### Bước 4: Đối chiếu trạng thái service bằng nguồn độc lập

- Synthetic user journey có thành công không?
- Gateway/access log hoặc provider metric có lưu lượng không?
- Database, broker hoặc external dependency có tín hiệu độc lập?
- Có deployment/config change trùng thời điểm dữ liệu biến mất không?

### Bước 5: Khôi phục và xác minh

- Khôi phục producer/agent/collector/backend theo runbook tương ứng.
- Xác nhận canary và dữ liệu thật xuất hiện lại.
- Kiểm tra completeness theo region/partition/tenant.
- Xác minh alert rule evaluate và notification được gửi.
- Ghi khoảng thời gian telemetry bị mất và các quyết định vận hành trong thời gian mù.
- Nếu dữ liệu không thể replay, ghi rõ khoảng trống bằng chứng và đánh giá tác động.

Không đóng incident chỉ vì dashboard có dữ liệu trở lại. Cần xác nhận đường thu thập, alerting và notification đã hoạt động; đồng thời xem xét các sự kiện có thể đã xảy ra trong khoảng thời gian không quan sát được.

## 16. Ví dụ: transaction metric biến mất nhưng dashboard không báo lỗi

Một dịch vụ thanh toán phát metric payment_requests_total từ application exporter. Dashboard có biểu đồ request rate và error rate. Sau một lần deploy, cấu hình exporter bị thay đổi khiến metric không còn được expose. Ứng dụng vẫn nhận request nhưng dashboard không có series mới. Query của panel được cấu hình để hiển thị giá trị thiếu như 0, vì vậy biểu đồ trông giống như không có giao dịch và không phát alert error rate.

**Phát hiện:** Một synthetic payment test được chạy từ bên ngoài. Gateway ghi nhận request, nhưng metric canary không xuất hiện trong monitoring backend. Alert freshness của producer heartbeat cũng chuyển sang stale.

**Khoanh vùng:** Nhóm kiểm tra application và xác nhận transaction vẫn xử lý. Exporter endpoint thiếu metric sau deploy; collector và backend vẫn ingest canary từ service khác. Vấn đề nằm ở instrumentation/configuration của payment service.

**Khắc phục:** Khôi phục cấu hình exporter, xác minh metric schema và label; bỏ quy tắc chuyển missing series thành zero trước khi kiểm tra freshness. Thêm alert khi heartbeat mất và khi expected metric không được ingest.

**Xác minh:** Synthetic transaction thành công, request counter tăng, heartbeat mới xuất hiện, source coverage đạt và notification test đến on-call. Nhóm ghi nhận khoảng thời gian dashboard không đáng tin cậy và đối chiếu giao dịch từ nguồn payment ledger.

Bài học là một dashboard không có số liệu không chứng minh request rate bằng 0. Cần có tín hiệu độc lập xác nhận producer và telemetry path còn hoạt động.

## 17. Mẫu cấu hình phát hiện missing data

Mẫu dưới đây mô tả cách khai báo expected source, freshness, completeness và hành động. Cần chuyển thành rule phù hợp với monitoring platform thực tế.

~~~yaml
missing_data_detection:
  signal: "payment_service_heartbeat"
  owner: "Payment Platform on-call"
  expected_sources:
    - "region-a/payment-api"
    - "region-b/payment-api"
  cadence:
    expected_interval_seconds: 30
    freshness_limit_seconds: 120
    consecutive_missed_windows: 2
  completeness:
    minimum_sources: 2
    required_dimensions:
      - "environment"
      - "region"
  validation:
    require_event_time: true
    require_ingest_time: true
    reject_unknown_schema: true
  alerts:
    source_missing:
      severity: "critical"
      notify: "payment-on-call"
    telemetry_stale:
      severity: "high"
      notify: "observability-on-call"
    completeness_below_target:
      severity: "high"
      notify: "service-owner"
  maintenance:
    suppression_requires_ticket: true
    maximum_suppression_minutes: 60
  recovery:
    require_canary_delivery: true
    verify_source_coverage: true
~~~

Đây là ví dụ về cấu trúc chính sách. expected_sources cần được đồng bộ với inventory có thẩm quyền; nếu danh sách này tự biến mất cùng service discovery thì no-data detection vẫn có thể bỏ sót target.

## 18. Kiểm thử khả năng phát hiện thiếu dữ liệu

Không thể chứng minh no-data alert hoạt động chỉ bằng cách đọc rule. Cần cố ý làm mất một tín hiệu trong môi trường thử nghiệm và xác nhận alert xuất hiện đúng thời hạn, đúng severity và đến đúng người.

| Kịch bản | Cách tạo trong môi trường test | Kết quả cần xác minh |
|---|---|---|
| Producer heartbeat dừng | Dừng emitter hoặc chặn endpoint test | Missing heartbeat alert trong freshness window |
| Exporter không expose metric | Thay config test hoặc tắt exporter | Target/metric absence được phát hiện |
| Collector drop record | Cấu hình drop có kiểm soát | Dropped count tăng và completeness alert kích hoạt |
| Ingestion endpoint lỗi | Chặn endpoint hoặc dùng test sink lỗi | Canary không đến backend và pipeline alert phát |
| Một region biến mất | Tắt source ở một region test | Expected-vs-observed chỉ ra region thiếu |
| Batch job không hoàn tất | Bỏ completion event hoặc làm job fail | Dead-man alert kích hoạt theo deadline |
| Partial batch | Chỉ xử lý một phần partition | Completeness/control total phát hiện thiếu |
| Queue consumer đứng | Dừng consumer trong test | Heartbeat/offset không tiến triển và queue age alert |
| Dashboard query sai | Thay label/filter test | Query health hoặc synthetic panel test phát hiện |
| Alert notification lỗi | Chặn route test | Delivery failure hoặc dead-man alert từ kênh độc lập |
| Maintenance suppression hết hạn | Tạo suppression test ngắn | Alert được khôi phục sau expiry |

### Tiêu chí pass

- Alert xuất hiện trong thời gian đã cam kết.
- Alert nêu đúng signal, service, environment và dimension bị thiếu.
- Severity phù hợp với tác động.
- Notification đến đúng on-call hoặc owner.
- Runbook liên kết được và có bước điều tra phù hợp.
- Khi dữ liệu trở lại, alert resolve theo điều kiện đã định.
- Không biến missing thành zero hoặc healthy.
- Có bằng chứng timestamp, rule evaluation và notification delivery.

Thử nghiệm cần tránh làm gián đoạn telemetry production. Dùng test namespace, synthetic signal hoặc failure injection có giới hạn. Nếu phải kiểm tra alert route production, dùng canary notification đã được phê duyệt để không gây hiểu nhầm thành incident thật.

## 19. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh dịch vụ có thể phát hiện khi dữ liệu quan sát bị thiếu, stale hoặc không đầy đủ. Reviewer cần kiểm tra hợp đồng dữ liệu, expected inventory, rule, pipeline health và kết quả thử nghiệm.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Signal inventory | Danh sách metric/log/trace/heartbeat/job result quan trọng | Dữ liệu nào phải xuất hiện để vận hành dịch vụ? |
| Data contract | Producer, cadence, freshness, completeness, owner | Có biết khi nào dữ liệu được xem là thiếu không? |
| Source inventory | Expected target theo service/region/partition | Có phát hiện được nguồn biến mất khỏi discovery không? |
| Freshness | Event time, ingest time, last-seen và freshness SLI | Có phát hiện dữ liệu cũ dù series vẫn tồn tại không? |
| Completeness | Expected-vs-observed, sequence gap, batch control total | Có phát hiện thiếu một phần dữ liệu không? |
| Heartbeat/dead-man | Heartbeat emitter, completion event và alert rule | Có biết producer/job đã im lặng quá hạn không? |
| Pipeline health | Agent/collector/exporter/queue/ingestion metrics | Có phát hiện monitoring path bị đứt không? |
| No-data semantics | Query, dashboard và alert behavior với zero/missing/stale | Missing có bị hiển thị thành healthy hoặc zero không? |
| Synthetic/canary | Probe definition, canary result và backend query | Có kiểm tra đường dữ liệu độc lập không? |
| Alert routing | Rule evaluation, notification receipt và owner | Alert có đến đúng người khi dữ liệu mất không? |
| Runbook | Các bước khoanh vùng producer, pipeline, backend và service | Người trực có biết điều tra từ đâu không? |
| Testing | Missing/stale/partial/region loss/notification failure test | No-data alert đã được thử thực tế chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Signal quan trọng có owner và expected cadence.
- Freshness và completeness threshold được xác định theo mục đích.
- Có nguồn inventory hoặc expected schedule độc lập đủ tin cậy.
- Zero, missing, stale và partial data được phân biệt.
- Heartbeat hoặc completion event phát hiện producer/job im lặng.
- Pipeline monitoring được giám sát từ producer đến query/alert.
- Có canary/synthetic check cho đường telemetry quan trọng.
- No-data alert có severity, owner, notification và runbook.
- Maintenance suppression có ticket, scope và expiry.
- Missing data scenarios đã được kiểm thử và có bằng chứng.
- Có cách xác định khoảng thời gian monitoring bị mù và đánh giá tác động.

Nếu nhóm chỉ có dashboard hiển thị dữ liệu hiện có mà không có expected inventory hoặc no-data detection, khả năng phát hiện silent failure chưa được chứng minh. Ghi nhận đây là khoảng trống readiness thay vì xem panel không có cảnh báo là đạt.

## 20. Những sai lầm thường gặp

**Coi không có alert là khỏe mạnh.** Alert có thể không chạy hoặc dữ liệu không còn tới backend. Theo dõi freshness, rule evaluation và notification path.

**Chuyển missing thành zero.** Điều này che giấu nguồn biến mất. Chỉ dùng zero khi producer được xác nhận còn hoạt động và không phát sinh sự kiện.

**Chỉ theo dõi tổng số.** Một region hoặc tenant có thể biến mất mà tổng vẫn có vẻ hợp lý. So sánh expected-vs-observed theo dimension quan trọng.

**Heartbeat chỉ chứng minh process còn sống.** Process có thể heartbeat nhưng không xử lý request hoặc queue. Kết hợp probe nghiệp vụ và progress signal.

**Không có expected inventory.** Nếu không biết nguồn nào phải báo cáo, không thể phát hiện target bị mất. Duy trì danh sách nguồn dự kiến có owner.

**Chỉ kiểm tra producer, không kiểm tra ingestion.** Metric được tạo nhưng có thể bị drop trên đường đi. Dùng canary end-to-end và theo dõi collector/backend.

**Dùng một ngưỡng freshness cho mọi dữ liệu.** Cadence của event, batch, metric và backup khác nhau. Đặt ngưỡng theo semantics và lịch.

**Alert no-data cho metric chỉ xuất hiện khi có lỗi.** Metric absence có thể là trạng thái bình thường. Phân loại signal trước khi đặt dead-man rule.

**Maintenance suppression không hết hạn.** Monitoring có thể bị tắt trong thời gian dài. Yêu cầu ticket, owner và expiry tự động.

**Không kiểm tra notification path.** Rule có thể firing nhưng không ai nhận. Test delivery và có kênh escalation độc lập.

**Không ghi nhận khoảng thời gian mù.** Khi telemetry trở lại, nhóm quên điều tra những sự kiện có thể đã xảy ra. Ghi rõ blind window và đối chiếu nguồn độc lập.

## 21. Checklist kết thúc đánh giá

Trước khi ORR xác nhận khả năng phát hiện thiếu dữ liệu đã sẵn sàng, hãy kiểm tra:

- Signal quan trọng, producer và owner được lập danh mục.
- Expected cadence, freshness objective và completeness objective được định nghĩa.
- Event time và ingest time có thể so sánh.
- Expected source inventory không phụ thuộc hoàn toàn vào đường discovery đang được giám sát.
- Zero, missing, stale, partial và late data có cách diễn giải riêng.
- Heartbeat/dead-man phát hiện producer, worker và job im lặng quá hạn.
- Collector, exporter, queue, ingestion, storage, query và alert evaluation được giám sát.
- Có expected-vs-observed theo region, partition hoặc tenant cần thiết.
- Có synthetic/canary telemetry kiểm tra end-to-end.
- No-data alert có ngưỡng, severity, owner, runbook và notification route.
- Suppression/maintenance có phạm vi, ticket và thời hạn.
- Test missing heartbeat, stale data, partial batch, region loss và notification failure đã đạt.
- Người trực có thể xác định khoảng thời gian monitoring bị mù và đánh giá tác động.
- Các khoảng trống còn lại có owner, thời hạn và quyết định chấp nhận đúng thẩm quyền.

Một hệ thống giám sát đáng tin cậy phải biết khi nào nó không còn nhìn thấy hệ thống. Khi sự hiện diện, độ mới và tính đầy đủ của dữ liệu được kiểm tra như những tín hiệu vận hành riêng, nhóm có thể phân biệt không có hoạt động với mất khả năng quan sát, phát hiện silent failure sớm hơn và đưa ra quyết định ORR dựa trên bằng chứng.
