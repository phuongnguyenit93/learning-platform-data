# Kiểm chứng độ trễ, tính đầy đủ và khả năng truy vấn dữ liệu quan sát

Telemetry chỉ hữu ích khi dữ liệu đến đủ nhanh, phản ánh đúng những gì đang xảy ra và có thể truy vấn khi người vận hành cần điều tra. Một dashboard có thể vẫn hiển thị đường biểu đồ dù một phần instance đã ngừng gửi metric; log có thể đến muộn sau khi incident kết thúc; trace có thể thiếu span ở một service quan trọng; hoặc dữ liệu vẫn được thu thập nhưng không thể truy vấn vì index, retention hay quyền truy cập không phù hợp.

Đánh giá readiness cần kiểm chứng chất lượng của toàn bộ đường đi observability: từ ứng dụng tạo metric, log và trace, qua agent/collector, buffer, network, ingest pipeline, storage, indexing cho đến dashboard, alert và truy vấn điều tra. Ba thuộc tính cần xem xét là **độ trễ (latency/freshness)**, **tính đầy đủ (completeness)** và **khả năng truy vấn (queryability)**. Chúng liên quan chặt chẽ nhưng không thay thế nhau: dữ liệu đầy đủ nhưng đến quá muộn vẫn không giúp phát hiện sự cố kịp thời; dữ liệu đến nhanh nhưng thiếu instance hoặc trace quan trọng có thể dẫn đến kết luận sai; dữ liệu đầy đủ và mới nhưng truy vấn quá chậm cũng làm chậm phản ứng.

## 1. Xác định dữ liệu quan sát cần bảo vệ

Observability thường bao gồm ba loại telemetry chính:

- **Metrics:** các phép đo được tổng hợp theo thời gian hoặc chiều phân loại, ví dụ request rate, error rate, latency percentile, CPU, queue depth và saturation.
- **Logs:** các sự kiện có timestamp và ngữ cảnh, thường ghi nhận hành động, trạng thái, lỗi hoặc thay đổi.
- **Traces:** chuỗi span mô tả đường đi của một request hoặc operation qua các thành phần và phụ thuộc.

Ngoài ba loại trên, hệ thống có thể lưu profile, event vận hành, audit record, exemplars, deployment marker và dữ liệu SLI/SLO. Mỗi loại có đặc điểm về kích thước, tần suất, độ nhạy thời gian, cardinality, retention và cách truy vấn khác nhau.

### Xác định telemetry quan trọng theo hành trình

Không phải mọi log debug đều quan trọng như nhau. Hãy xác định những tín hiệu cần thiết để:

- Phát hiện dịch vụ vi phạm SLI/SLO hoặc error budget.
- Xác định giao dịch và nhóm người dùng bị ảnh hưởng.
- Tìm service, dependency hoặc phiên bản gây ra vấn đề.
- Phân biệt lỗi ứng dụng, hạ tầng, mạng, dữ liệu và cấu hình.
- Điều tra thay đổi gần thời điểm sự cố.
- Đáp ứng yêu cầu audit, bảo mật và điều tra sau incident.

Với mỗi tín hiệu quan trọng, ghi owner, nguồn tạo, tần suất, nhãn/attribute cần có, yêu cầu freshness, retention, quyền truy cập và truy vấn thường dùng. Việc này giúp xác định dữ liệu nào cần bảo đảm cao, dữ liệu nào có thể lấy mẫu hoặc lưu trong thời gian ngắn.

### Lập bản đồ đường đi telemetry

Một đường đi phổ biến:

```mermaid
flowchart LR
    A[Application / Runtime] --> B[SDK / Agent]
    B --> C[Collector / Gateway]
    C --> D[Buffer / Queue]
    D --> E[Ingestion / Processing]
    E --> F[Storage / Index]
    F --> G[Query API]
    G --> H[Dashboard / Alert / Investigation]
```

Mỗi chặng có thể tạo độ trễ, mất dữ liệu hoặc thay đổi dữ liệu. Nếu chỉ kiểm tra trạng thái collector mà không kiểm tra storage và query, nhóm chưa chứng minh được người trực có thể dùng telemetry cuối cùng.

## 2. Phân biệt latency, freshness và query latency

Từ “độ trễ” có thể chỉ nhiều khoảng thời gian khác nhau. Cần định nghĩa rõ điểm bắt đầu, điểm kết thúc và cách đo để tránh nhầm lẫn.

### Generation-to-ingestion latency

Đây là thời gian từ lúc ứng dụng tạo telemetry đến khi hệ thống ingest hoặc chấp nhận dữ liệu. Nó phản ánh độ trễ của SDK, agent, collector, mạng và ingest endpoint.

### Ingestion-to-queryable latency

Đây là thời gian từ khi dữ liệu được ingest đến khi có thể truy vấn qua query API hoặc dashboard. Dữ liệu có thể đã được nhận nhưng chưa được parse, index, compact hoặc đưa vào storage tier phục vụ truy vấn.

### End-to-end telemetry freshness

Freshness đo tuổi của dữ liệu mới nhất có thể truy vấn. Ví dụ, tại thời điểm 10:05, metric mới nhất có timestamp 10:04:30 thì freshness khoảng 30 giây, nếu đồng hồ và timestamp đáng tin cậy. Cần phân biệt timestamp của sự kiện với thời điểm ingest; event có thể được tạo từ trước rồi mới gửi lên.

### Query latency

Query latency là thời gian từ khi người dùng hoặc alert engine gửi truy vấn đến khi nhận được kết quả đủ để sử dụng. Nó phụ thuộc storage, index, query plan, phạm vi thời gian, cardinality, cache và concurrency.

| Chỉ số | Đo khoảng nào? | Câu hỏi vận hành |
|---|---|---|
| Export/batch delay | Ứng dụng tạo dữ liệu đến khi agent/collector nhận | SDK hoặc agent có bị nghẽn không? |
| Ingestion latency | Telemetry được tạo/đẩy đến khi ingest chấp nhận | Dữ liệu có rời workload và đến backend kịp không? |
| Indexing/availability delay | Ingest đến khi query thấy dữ liệu | Dữ liệu đã nhận có được xử lý và index kịp không? |
| Freshness | Tuổi của dữ liệu mới nhất có thể truy vấn | Dashboard và alert đang nhìn thấy trạng thái mới đến đâu? |
| Query latency | Từ lúc gửi query đến khi kết quả trả về | Người trực có thể điều tra trong thời gian chấp nhận được không? |

Không dùng một metric duy nhất để đại diện cho tất cả các khoảng trên. Ví dụ, ingest API phản hồi nhanh không chứng minh dữ liệu đã có thể truy vấn.

## 3. Đặt mục tiêu freshness theo mục đích sử dụng

Mỗi loại telemetry và use case có yêu cầu thời gian khác nhau. Alert về giao dịch thanh toán có thể cần dữ liệu gần thời gian thực; báo cáo capacity hàng tháng có thể chấp nhận trễ hơn.

Ví dụ về mục tiêu cần xác định:

- Metrics dùng cho alert availability/error rate: cập nhật trong một khoảng ngắn đủ để phát hiện sớm.
- Logs dùng cho điều tra incident: searchable trong thời gian phù hợp với thời gian phản ứng.
- Traces cho request lỗi: có thể truy vấn ngay sau khi request hoàn tất hoặc trong ngưỡng đã thống nhất.
- Audit events: cần bảo toàn, thứ tự và độ tin cậy theo chính sách, có thể ưu tiên tính đầy đủ hơn tốc độ truy vấn tức thời.
- Batch/analytics telemetry: freshness có thể theo phút hoặc giờ, tùy nhu cầu báo cáo.

Không áp dụng một ngưỡng freshness cho toàn bộ telemetry. Cần xác định mục đích, mức độ quan trọng, khoảng thời gian phản ứng và chi phí của việc ingest gần real-time.

### Freshness SLI

Có thể định nghĩa một SLI theo tỷ lệ mẫu hoặc sự kiện có thể truy vấn trong thời hạn:

\[
Freshness\ SLI = \frac{\text{số sự kiện có thể truy vấn trong ngưỡng } T}{\text{tổng số sự kiện hợp lệ được tạo}} \times 100\%
\]

Ví dụ, 99% alert-relevant events xuất hiện trong query backend trong vòng 60 giây. Mẫu số phải được xác định rõ. Nếu chỉ lấy số sự kiện đã ingest làm mẫu số, sự kiện mất trước ingest sẽ không được tính và SLI có thể lạc quan giả.

### Đo tuổi dữ liệu theo nhiều chiều

Freshness cần phân tích theo service, environment, region, collector, signal type và partition. Một giá trị trung bình toàn hệ thống có thể che giấu một cluster không gửi dữ liệu trong 20 phút. Với mỗi nhóm quan trọng, theo dõi last-seen timestamp, ingest timestamp, indexing timestamp và số nguồn đang gửi.

## 4. Kiểm chứng tính đầy đủ của telemetry

Completeness là mức độ dữ liệu cần thiết thực sự có mặt trong backend với nội dung và phạm vi mong đợi. Không có một phép đo chung cho mọi loại telemetry; cần xác định completeness theo nguồn, loại tín hiệu, trường dữ liệu và use case.

### Completeness của metrics

Kiểm tra:

- Các service, instance, pod, node, zone và region dự kiến đều có series.
- Scrape hoặc export interval không có khoảng trống bất thường.
- Metric quan trọng có label/attribute bắt buộc như service, environment, version và region.
- Counter không bị reset hoặc trùng do cách thu thập sai.
- Histogram/bucket và exemplars cần thiết được xuất đúng.
- Các series mới hoặc biến mất có thể giải thích bằng rollout, scale hoặc lifecycle.

Một dashboard có thể vẫn hiển thị metric từ một số instance trong khi một phần workload đã mất telemetry. Vì vậy, cần so sánh expected target inventory với actual reporting sources.

### Completeness của logs

Kiểm tra:

- Các nguồn log quan trọng có gửi dữ liệu trong khoảng thời gian dự kiến.
- Log có timestamp, severity, service identity, environment và correlation context cần thiết.
- Parser không loại bỏ hoặc làm hỏng event có cấu trúc.
- Log bị drop, truncate, sampling hoặc redaction có được đo và phân loại không.
- Các sự kiện quan trọng như deploy, authentication failure, permission change và transaction failure có được ghi nhận.
- Có thể phân biệt “không có sự kiện xảy ra” với “nguồn không gửi log”.

Không yêu cầu mọi debug log phải có mặt nếu hệ thống chủ động lọc theo policy. Cần phân biệt loại log được phép drop với audit/security event bắt buộc bảo toàn.

### Completeness của traces

Trace có thể thiếu span do sampling, SDK chưa được instrument, context propagation lỗi, exporter queue overflow hoặc backend drop. Kiểm tra:

- Tỷ lệ request có trace context ở entry point.
- Tỷ lệ trace có đủ span ở các service quan trọng.
- Parent/child relationship và trace ID có được giữ qua HTTP/RPC/message boundary không.
- Error span, status, duration và dependency attributes có đầy đủ không.
- Sampling policy có giữ đủ trace lỗi, slow trace và trace của luồng quan trọng không.
- Tỷ lệ orphan span, incomplete trace và exporter failure.

Một trace không có span ở downstream có thể do context propagation bị mất, sampling không nhất quán hoặc service chưa instrument. Không kết luận downstream không được gọi chỉ vì trace thiếu span.

## 5. Đo completeness bằng expected sources và canary telemetry

Để biết dữ liệu có bị mất, cần một cách ước lượng nguồn hoặc sự kiện đáng lẽ phải xuất hiện. Một số cách:

- So sánh danh sách target/instance mong đợi với target đang scrape hoặc gửi telemetry.
- Dùng heartbeat metric từ mỗi agent/collector để phát hiện nguồn im lặng.
- Gắn sequence number hoặc event ID vào canary event để phát hiện khoảng trống hoặc duplicate.
- So sánh số event tạo tại source với số event ingest/accepted/indexed theo cửa sổ thời gian.
- Dùng audit counter hoặc control total độc lập cho event quan trọng.
- Theo dõi exporter queue drop, collector refused, backend rejected và storage write failure.

Canary telemetry là một tín hiệu thử nghiệm được phát định kỳ từ một nguồn đã biết, với ID hoặc sequence có thể truy vấn. Nếu canary được tạo nhưng không xuất hiện đúng hạn, nhóm có thể phát hiện lỗi trong pipeline. Tuy nhiên, canary chỉ chứng minh đường đi của chính nó; cần nhiều điểm phát và nhiều loại payload để bao phủ các đường đi khác nhau.

### Tính tỷ lệ completeness

Một phép tính đơn giản:

\[
Completeness = \frac{\text{số sự kiện hợp lệ được xác nhận ở đích}}{\text{số sự kiện hợp lệ được tạo ở nguồn}} \times 100\%
\]

Phép tính cần xử lý event đến muộn, duplicate, retry và cửa sổ đối soát. Nếu so sánh hai bộ đếm tại cùng một thời điểm, dữ liệu đang trên đường truyền có thể bị hiểu nhầm là mất. Có thể dùng watermark hoặc đợi một grace period trước khi xác định event thiếu.

Với metrics dạng time series, “số event” không phải lúc nào cũng là đơn vị phù hợp. Có thể đo tỷ lệ scrape thành công, tỷ lệ target có sample mới, khoảng trống theo series hoặc độ phủ của các source quan trọng.

## 6. Hiểu sampling, filtering và cardinality

Sampling và filtering giúp kiểm soát chi phí nhưng ảnh hưởng đến completeness. Cần biết rõ dữ liệu nào được giữ, dữ liệu nào có thể loại bỏ và theo quy tắc nào.

### Sampling

Sampling chọn một phần telemetry để lưu hoặc xử lý. Với trace, head-based sampling quyết định ở đầu request; tail-based sampling quyết định sau khi đã quan sát thêm thuộc tính như error hoặc duration. Head sampling đơn giản và giảm tải sớm nhưng có thể bỏ lỡ trace lỗi hiếm. Tail sampling có thể ưu tiên lỗi và trace chậm nhưng cần buffer, state và tài nguyên để chờ quyết định.

Sampling policy nên:

- Giữ tỷ lệ đủ đại diện cho luồng bình thường.
- Ưu tiên trace lỗi, slow trace và giao dịch quan trọng theo policy.
- Nhất quán qua các service để trace không bị thiếu span do quyết định sampling khác nhau.
- Ghi nhận sampling rate và dropped count để người điều tra hiểu giới hạn dữ liệu.
- Có khả năng điều chỉnh khi incident mà không gây overload backend.

### Filtering và redaction

Filtering loại bỏ signal hoặc field theo policy; redaction che hoặc xóa dữ liệu nhạy cảm. Cần phân biệt lọc để giảm nhiễu với loại bỏ bằng chứng cần thiết. Thay đổi filter/parser phải được review, version và kiểm thử trên dữ liệu mẫu.

### Cardinality

Cardinality là số lượng giá trị khác nhau của một label hoặc tổ hợp label. Label như user ID, request ID, email hoặc raw URL có thể tạo cardinality rất cao, làm tăng số series, index size, memory và query cost.

Tránh dùng identifier có giá trị gần như duy nhất cho mỗi request làm metric label. Đưa request ID vào trace/log context hoặc exemplar phù hợp hơn. Dùng route template thay vì raw URL, nhóm status code và giới hạn tập giá trị label. Cardinality limit có thể bảo vệ backend nhưng nếu vượt ngưỡng, hệ thống có thể drop series; cần theo dõi overflow và biết tín hiệu nào bị ảnh hưởng.

## 7. Kiểm chứng pipeline không làm mất hoặc biến dạng dữ liệu

Telemetry có thể bị mất ở nhiều chặng. Cần quan sát từng bước thay vì chỉ nhìn ingest rate tổng.

### SDK và exporter

Kiểm tra batch size, flush interval, retry, queue size, memory limit và shutdown flush. Nếu process bị kill đột ngột, dữ liệu còn trong memory buffer có thể mất. Cần hiểu mức bảo đảm của exporter và cách xử lý khi backend unavailable.

### Agent và collector

Theo dõi:

- Receiver accepted/refused records.
- Processor errors, transform failures và dropped records.
- Exporter sent/failed/retried records.
- Queue occupancy, queue capacity, enqueue failure và send latency.
- CPU, memory, disk buffer, file descriptor và restart count.
- Config reload, pipeline version và endpoint đích.

Một collector có thể nhận telemetry nhanh nhưng exporter bị nghẽn. Nếu queue đầy, collector có thể drop hoặc backpressure về source tùy cấu hình. Cần xác định hành vi chính xác khi downstream chậm.

### Network và ingest endpoint

Kiểm tra DNS, TLS, authentication, rate limit, request size, compression, retry-after, network loss và endpoint availability. Retry không giới hạn có thể làm tăng tải khi backend phục hồi. Cần có exponential backoff, jitter và giới hạn queue để tránh retry storm.

### Processing, parsing và indexing

Parser có thể loại bỏ event không đúng schema; enrichment có thể lỗi; indexer có thể chậm; storage có thể từ chối ghi. Theo dõi số record vào/ra mỗi processor, parse error, schema mismatch, indexing delay và write failure. Lưu một mẫu lỗi đã redaction để có thể điều tra.

### Storage và retention

Kiểm tra write availability, shard/partition health, replication, compaction, retention deletion và quota. Dữ liệu có thể được ingest nhưng biến mất sớm hơn mong muốn do lifecycle policy hoặc thiếu dung lượng. Với hệ thống lưu nhiều tier, xác nhận dữ liệu cần thiết có thể truy vấn ở tier phù hợp trong thời gian retention.

## 8. Buffering, backpressure và hành vi khi backend mất kết nối

Buffer giúp hấp thụ biến động tạm thời nhưng không thể lưu vô hạn. Cần tính dung lượng và thời gian chịu đựng khi backend không nhận dữ liệu.

### Ước lượng buffer

Nếu nguồn tạo telemetry với tốc độ trung bình \(R\) byte/giây và cần chịu gián đoạn trong \(T\) giây, dung lượng buffer tối thiểu lý thuyết là:

\[
Buffer_{min} = R \times T
\]

Ví dụ, pipeline tạo 2 MB/s và cần chịu backend outage 15 phút (900 giây), lượng dữ liệu lý thuyết là 1.800 MB trước overhead, compression, metadata và headroom. Cần thêm dự phòng, giới hạn disk và chính sách khi đầy. Nếu có nhiều nguồn hoặc tốc độ burst, dùng peak rate và profile thực tế thay vì chỉ lấy trung bình.

### Backpressure

Backpressure làm chậm hoặc giới hạn nguồn khi downstream không theo kịp. Nó giúp bảo vệ hệ thống nhưng có thể tác động đến ứng dụng nếu exporter đồng bộ hoặc queue dùng chung tài nguyên. Cần xác định:

- Nguồn có block request nghiệp vụ khi telemetry backend chậm không?
- Có thể drop telemetry theo policy hay phải buffer bền vững?
- Khi buffer đầy, loại dữ liệu nào bị drop trước?
- Có cảnh báo trước khi đạt giới hạn không?
- Sau khi backend phục hồi, tốc độ drain có làm backend quá tải không?

Telemetry không nên làm sập dịch vụ nghiệp vụ. Với log/trace không thiết yếu, thường cần giới hạn CPU/memory và tránh blocking critical path. Với audit/security event bắt buộc, cần cơ chế lưu bền vững và cảnh báo khi không thể ghi nhận, theo yêu cầu tổ chức.

### Replay sau outage

Khi backend phục hồi, buffer có thể được gửi lại. Cần kiểm tra duplicate handling, timestamp gốc, ordering, retention và tốc độ replay. Nếu replay quá nhanh, backend có thể tiếp tục quá tải. Có thể giới hạn drain rate hoặc ưu tiên telemetry mới để alert hoạt động trước, đồng thời vẫn bảo toàn dữ liệu lịch sử theo policy.

## 9. Khả năng truy vấn và chất lượng query

Dữ liệu chỉ thực sự hữu ích khi người vận hành có thể tìm và phân tích nó trong thời gian phù hợp. Queryability không chỉ là query API trả HTTP 200; kết quả phải đúng phạm vi, đủ trường, có thể diễn giải và phản hồi trong ngưỡng.

### Các chiều truy vấn cần hỗ trợ

Với một dịch vụ production, operator thường cần lọc theo:

- Service, environment, version và region.
- Instance/pod/node hoặc workload identity.
- Time range và event timestamp.
- Severity, status code, error type và operation.
- Trace ID, span ID, request/correlation ID hoặc business transaction ID đã được bảo vệ.
- Dependency, route template và tenant group khi được phép.
- Deployment/change marker và incident window.

Không phải mọi chiều cần có trên cả metrics, logs và traces. Hãy thiết kế semantic conventions và correlation fields để liên kết được các tín hiệu mà không tạo cardinality quá cao hoặc làm lộ dữ liệu nhạy cảm.

### Correlation giữa metrics, logs và traces

Một luồng điều tra hiệu quả có thể bắt đầu từ metric bất thường, chuyển đến exemplar hoặc trace đại diện, rồi mở log liên quan theo trace ID/request ID. Deployment marker giúp xác định thay đổi gần thời điểm sự cố.

Để correlation hoạt động:

- Trace context được truyền qua HTTP/RPC và message boundary theo chuẩn đã chọn.
- Log ghi trace ID/span ID khi có context.
- Metrics có exemplar hoặc liên kết phù hợp nếu nền tảng hỗ trợ.
- Timestamp có timezone/precision nhất quán và clock synchronization phù hợp.
- Service name, environment, version và operation dùng giá trị chuẩn hóa.
- Các trường correlation không bị redaction hoặc parser loại bỏ ngoài ý muốn.

Không dùng trace ID hoặc request ID làm metric label có cardinality cao. Chúng phù hợp hơn trong log, trace và exemplar.

### Query latency và khả năng mở rộng

Kiểm thử query với các tình huống đại diện:

- Truy vấn dashboard thường dùng trong incident.
- Truy vấn time range ngắn và dài.
- Lọc theo service/version/region và nhiều điều kiện kết hợp.
- Tìm trace theo ID và tìm log theo correlation ID.
- Aggregation, percentile, group-by và truy vấn cardinality cao.
- Nhiều operator và alert rule chạy đồng thời.
- Truy vấn trong lúc ingest tăng hoặc backend đang replay buffer.

Đo p50/p95/p99 query latency, timeout, result size, scan bytes, cache hit, concurrency và tài nguyên backend. Query trả kết quả đúng sau 60 giây có thể không đáp ứng nhu cầu incident response.

### Tránh truy vấn gây quá tải

Query không giới hạn time range, wildcard rộng hoặc group-by trên label cardinality cao có thể tạo tải lớn. Dùng default time range hợp lý, giới hạn result size, query timeout, concurrency quota và index phù hợp. Cần có cách nhận diện query chậm và owner để tối ưu dashboard hoặc saved query.

## 10. Retention, index và khả năng truy vấn theo thời gian

Retention cần đáp ứng cả điều tra vận hành, audit và chi phí. Dữ liệu có thể được chia thành hot, warm và cold tier với thời gian truy vấn khác nhau.

Nhóm cần xác định:

- Retention của metrics, logs, traces, audit events và profile.
- Dữ liệu nào cần query nhanh và dữ liệu nào có thể truy xuất chậm hơn.
- Index/partition theo thời gian, tenant hoặc service có phù hợp workload không.
- Lifecycle/TTL có xóa dữ liệu trước khi hết thời hạn yêu cầu không.
- Dữ liệu cold/archive có thể restore hoặc query trong thời gian nào.
- Chi phí ingest, index, storage, replication và query theo dự báo tăng trưởng.
- Quyền xóa/retention lock và yêu cầu legal hold nếu có.

Không áp dụng retention đồng nhất cho mọi loại telemetry. Trace sampling có thể giữ ít dữ liệu hơn log audit; audit record có thể cần chính sách bảo toàn riêng. Cần thống nhất với Security, Legal, Data Owner và vận hành theo chính sách của tổ chức.

## 11. Bảo mật và quyền truy vấn telemetry

Telemetry có thể chứa thông tin cá nhân, token, URL có tham số nhạy cảm, SQL statement, payload hoặc metadata nội bộ. Khả năng truy vấn phải đi cùng quyền truy cập và kiểm soát dữ liệu.

Kiểm tra:

- RBAC theo nhóm người dùng, service, environment và loại dữ liệu.
- Masking/redaction ở nguồn hoặc ingest trước khi lưu.
- Không ghi password, token, private key, session cookie hoặc payload nhạy cảm vào log/trace.
- Tenant isolation và query filter không thể bị bỏ qua bởi người dùng thông thường.
- Audit log cho truy vấn hoặc export dữ liệu nhạy cảm theo policy.
- Encryption in transit/at rest và quản lý key.
- Giới hạn export, download, API token và thời hạn credential.
- Quy trình cấp quyền khẩn cấp và review sau khi sử dụng.

Không dùng redaction quá rộng khiến mất trường cần điều tra. Cần kiểm thử bằng dữ liệu mẫu để xác nhận secret được che nhưng trace ID, error type và metadata vận hành vẫn còn đủ.

## 12. Đo chất lượng telemetry như một dịch vụ

Observability platform cần có SLI/SLO riêng hoặc mục tiêu vận hành rõ ràng. Một số chỉ số có thể dùng:

| Thuộc tính | SLI gợi ý | Cách diễn giải |
|---|---|---|
| Ingestion availability | Tỷ lệ request/record hợp lệ được ingest chấp nhận | Backend có nhận dữ liệu không? |
| Freshness | Tỷ lệ sample/event queryable trong ngưỡng thời gian T | Dữ liệu mới đến đâu khi operator truy vấn? |
| Completeness | Tỷ lệ target/sample/event kỳ vọng xuất hiện ở đích | Có nguồn hoặc sự kiện nào bị thiếu không? |
| Query availability | Tỷ lệ truy vấn hợp lệ trả kết quả thành công | Operator có thể truy cập dữ liệu không? |
| Query latency | p95/p99 thời gian truy vấn theo loại query | Điều tra có đủ nhanh không? |
| Retention compliance | Tỷ lệ dữ liệu được giữ đúng thời hạn theo policy | Có bị xóa sớm hoặc giữ quá lâu không? |
| Correlation coverage | Tỷ lệ trace/log cần thiết có correlation context | Có thể nối các tín hiệu khi điều tra không? |

SLI cần định nghĩa mẫu số, nguồn đo, cửa sổ, loại trừ và owner. Ví dụ, ingestion availability có thể cao dù collector drop một phần dữ liệu trước khi gửi; do đó cần source-side counter hoặc canary để đo completeness độc lập.

Không nên đặt một SLO duy nhất cho mọi telemetry. Metrics dùng cho alert, logs audit và traces lấy mẫu có mục tiêu khác nhau. Cần phân loại theo criticality và nêu rõ những giới hạn do sampling hoặc retention.

## 13. Kiểm thử latency, completeness và queryability

Kiểm thử cần bao phủ cả đường đi bình thường và điều kiện suy giảm.

### Kiểm thử latency/freshness

- Phát canary event có timestamp và sequence đã biết.
- Đo thời gian từ source đến collector, ingest, index và queryable.
- Tăng ingest rate để quan sát queueing và indexing delay.
- Thử backend chậm hoặc mất kết nối trong thời gian giới hạn.
- Khôi phục backend và đo thời gian drain backlog.
- Kiểm tra freshness theo từng region, signal type và collector.

### Kiểm thử completeness

- So sánh expected targets với reporting targets.
- Tạo canary metric/log/trace ở các nguồn đại diện.
- Mô phỏng exporter queue overflow, collector restart hoặc network interruption trong môi trường test.
- Kiểm tra dropped/refused/parse-error counters.
- Xác minh duplicate, out-of-order và late arrival được xử lý đúng.
- Đối chiếu event ID/sequence hoặc control total sau replay.

### Kiểm thử queryability

- Chạy saved queries và dashboard quan trọng.
- Truy vấn theo trace ID, request ID, service/version và time range.
- Kiểm tra kết quả sau ingest và sau indexing delay.
- Chạy nhiều truy vấn đồng thời và query nặng trong giới hạn an toàn.
- Kiểm tra quyền: user hợp lệ đọc được dữ liệu cần thiết; user không có quyền bị từ chối.
- Xác minh retention, tier transition và truy vấn dữ liệu cũ.

### Kiểm thử end-to-end

Tạo một request nghiệp vụ test có correlation ID, sau đó xác minh metric, log và trace tương ứng có thể được tìm thấy trong thời gian mục tiêu. Kiểm tra trace có span ở các service quan trọng, log không lộ secret và dashboard có thể drill down. Đây là bằng chứng mạnh hơn việc kiểm tra riêng từng collector hoặc storage endpoint.

## 14. Vận hành khi observability backend suy giảm

Observability platform cũng có thể gặp sự cố. Dịch vụ production cần biết cách tiếp tục vận hành khi metrics/logs/traces không đầy đủ.

### Xác định mức suy giảm

- **Metrics unavailable:** alert dựa trên metric có thể không phát hiện sự cố; cần health check hoặc kênh tín hiệu độc lập.
- **Logs delayed/lost:** điều tra nguyên nhân có thể thiếu bằng chứng; cần bảo toàn log cục bộ hoặc nguồn audit riêng theo yêu cầu.
- **Traces sampled/dropped:** trace không đầy đủ; dựa thêm vào metrics và logs, ghi nhận sampling limitation.
- **Query backend slow:** dashboard/alert có thể timeout; dùng dashboard tối giản hoặc status channel dự phòng.
- **Storage unavailable:** collector buffer có thể đầy; cần chính sách ưu tiên và cảnh báo trước khi drop.

### Runbook và fallback

Runbook nên nêu:

1. Cách xác định vấn đề nằm ở source, collector, network, ingest, storage hay query.
2. Dashboard/metric độc lập để kiểm tra health của observability pipeline.
3. Giới hạn buffer và thời gian backend có thể gián đoạn trước khi mất dữ liệu.
4. Cách giảm ingest volume hoặc thay đổi sampling theo quyền được phép.
5. Cách bảo toàn audit/security event bắt buộc.
6. Cách truy cập log cục bộ hoặc công cụ dự phòng trong thời gian backend lỗi.
7. Cách khôi phục, replay, phát hiện duplicate và xác minh completeness sau outage.
8. Owner, escalation và điều kiện tuyên bố incident của observability platform.

Không nên phụ thuộc hoàn toàn vào chính backend đang lỗi để cảnh báo về sự cố của backend đó. Có thể dùng synthetic probe, heartbeat độc lập hoặc monitoring path riêng để phát hiện khi telemetry pipeline không còn hoạt động.

## 15. Ví dụ: ingest thành công nhưng dashboard vẫn thiếu dữ liệu

Một dịch vụ chạy ở ba region gửi metrics và logs qua collector gateway đến observability backend. Ingest endpoint báo tỷ lệ request thành công cao, nhưng dashboard cho thấy một số pod ở Region C không có log mới trong 12 phút.

Nhóm kiểm tra từng chặng và phát hiện:

- Agent ở Region C vẫn tạo log và ghi nhận vào local queue.
- Collector gateway nhận được dữ liệu nhưng exporter retry do backend throttling.
- Queue tăng dần và đạt ngưỡng cảnh báo; một phần log debug bị drop theo policy khi buffer đầy.
- Audit event được gửi qua một pipeline riêng nên vẫn được bảo toàn.
- Metrics của dịch vụ có freshness tốt hơn logs vì dùng exporter và storage path khác.

Nhóm kết luận ingest availability tổng hợp không phản ánh completeness của từng signal. Họ bổ sung dashboard theo region/signal, alert queue occupancy và dropped count, giới hạn tốc độ replay sau phục hồi, đồng thời thêm canary log có sequence để đo end-to-end freshness. Sau khi backend phục hồi, nhóm đối chiếu sequence, xác nhận phần log bị drop thuộc loại được phép mất và kiểm tra audit pipeline không có gap.

Trong ORR, nhóm cung cấp sơ đồ pipeline, freshness/completeness SLI, buffer sizing, dropped counters, query test, quyền truy vấn, runbook backend outage và kết quả replay. Bằng chứng này giúp người review hiểu dữ liệu nào được bảo đảm, dữ liệu nào được lấy mẫu hoặc có thể mất trong điều kiện cụ thể.

## 16. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận telemetry có thể hỗ trợ phát hiện và điều tra sự cố trong thời gian phù hợp.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Telemetry inventory | Metrics/logs/traces quan trọng, owner, source và use case | Có đủ tín hiệu cho các hành trình quan trọng không? |
| Pipeline map | SDK, agent, collector, queue, ingest, processing, storage và query | Dữ liệu đi qua những chặng nào và điểm mất dữ liệu ở đâu? |
| Freshness | Source-to-ingest, ingest-to-queryable và end-to-end freshness | Dữ liệu có đến trong thời hạn cần thiết không? |
| Completeness | Expected targets, heartbeat, canary, drop/refused/parse errors | Có phát hiện được nguồn im lặng hoặc dữ liệu bị thiếu không? |
| Sampling/cardinality | Sampling policy, filtering, label policy và overflow | Có biết phần dữ liệu nào bị loại bỏ hoặc lấy mẫu không? |
| Buffer/recovery | Queue capacity, disk buffer, backpressure, retry và replay | Backend outage kéo dài bao lâu trước khi mất dữ liệu? |
| Queryability | Saved query, dashboard, trace/log correlation và query latency | Operator có thể tìm đúng dữ liệu đủ nhanh không? |
| Retention/security | Retention tier, access policy, redaction, encryption và audit | Dữ liệu được giữ và truy cập đúng chính sách không? |
| Resilience test | Backend outage, collector restart, replay và end-to-end canary | Pipeline phục hồi và hội tụ dữ liệu thế nào? |
| Operations | Alert, runbook, owner, on-call và fallback path | Ai xử lý khi observability platform suy giảm? |

Bằng chứng nên ghi môi trường, thời điểm, pipeline version, signal type, phạm vi nguồn, query, kết quả và giới hạn. Một dashboard chụp tại thời điểm review không chứng minh dữ liệu luôn đầy đủ; cần có lịch sử freshness, drop rate, canary và test report.

### Câu hỏi review trước go-live

- Telemetry quan trọng của mỗi hành trình đã được xác định và có owner chưa?
- Có đo riêng generation, ingestion, indexing, freshness và query latency không?
- Có expected source inventory hoặc heartbeat để phát hiện instance/collector ngừng gửi không?
- Sampling/filtering có được tài liệu hóa; error/slow trace và audit event có được bảo vệ theo policy không?
- Queue, buffer, retry và backpressure có giới hạn; có biết thời gian chịu outage không?
- Parser/indexing/storage có metric cho rejected, dropped, delayed và failed record không?
- Operator có thể truy vấn theo service, version, region, time range và correlation ID không?
- Query phổ biến có đáp ứng latency khi ingest tăng và nhiều người truy cập không?
- Metrics, logs và traces có thể liên kết mà không tạo cardinality hoặc lộ dữ liệu nhạy cảm không?
- Retention, quyền truy cập, redaction và audit có đáp ứng yêu cầu không?
- Có monitoring độc lập, runbook và fallback khi observability backend lỗi không?
- Sau outage, replay và reconciliation có phát hiện gap, duplicate và late arrival không?

## 17. Những sai lầm thường gặp

- **Ingest API trả thành công nghĩa là dữ liệu đã query được:** indexing và storage có thể còn chậm hoặc lỗi.
- **Dashboard có đường biểu đồ nghĩa là mọi instance đều gửi dữ liệu:** một phần nguồn có thể đã im lặng.
- **Không thấy log nghĩa là không có lỗi:** agent, parser hoặc pipeline có thể đang drop dữ liệu.
- **Dùng freshness trung bình toàn hệ thống:** một region hoặc signal quan trọng có thể trễ nghiêm trọng.
- **Sampling không ảnh hưởng điều tra:** sampling có thể bỏ lỡ lỗi hiếm nếu policy không ưu tiên error/slow trace.
- **Tăng cardinality chỉ ảnh hưởng chi phí:** nó có thể làm backend chậm, từ chối series và giảm completeness.
- **Buffer càng lớn càng tốt:** buffer lớn tiêu thụ disk/memory và có thể tạo replay storm sau outage.
- **Retry vô hạn bảo đảm không mất dữ liệu:** retry có thể làm queue đầy và tạo tải khuếch đại.
- **Query API trả kết quả là đủ:** kết quả có thể thiếu field, sai time range hoặc bị giới hạn quyền.
- **Một canary chứng minh mọi pipeline:** canary chỉ kiểm tra đường đi mà nó thực sự đi qua.
- **Dùng observability backend để giám sát chính nó:** khi backend lỗi, cảnh báo có thể cũng mất.
- **Retention dài nghĩa là dữ liệu luôn truy vấn nhanh:** cold tier hoặc archive có thể có latency và quy trình truy xuất khác.

## 18. Checklist kiểm chứng observability trước go-live

1. Metrics, logs, traces và tín hiệu audit quan trọng đã có inventory, owner và use case chưa?
2. Đã lập bản đồ từ SDK/agent đến collector, ingest, processing, storage và query chưa?
3. Có đo riêng generation-to-ingestion, ingestion-to-queryable, freshness và query latency không?
4. Freshness SLI có định nghĩa mẫu số, cửa sổ, signal và ngưỡng theo use case không?
5. Có expected target inventory, heartbeat hoặc canary để phát hiện nguồn ngừng gửi không?
6. Có theo dõi dropped, refused, retried, parse error, indexing delay và storage failure không?
7. Sampling, filtering, redaction và cardinality policy có rõ; giới hạn mất dữ liệu có được biết không?
8. Buffer, disk queue, retry, backpressure và replay có capacity/guardrail phù hợp không?
9. Dashboard và query quan trọng có thể tìm theo service, version, region, time range và correlation context không?
10. Query p95/p99 có đạt mục tiêu khi ingest và concurrency tăng không?
11. Trace/log/metric correlation hoạt động; timestamp và semantic conventions nhất quán không?
12. Retention, indexing tier, quyền truy cập, masking và audit đáp ứng policy không?
13. Đã thử backend outage, collector restart, buffer recovery và đối soát sau replay chưa?
14. Có monitoring độc lập, runbook, owner và fallback khi observability platform lỗi không?
15. Các giới hạn, ngoại lệ và rủi ro còn lại có owner, thời hạn và người chấp nhận phù hợp không?

Kiểm chứng độ trễ, tính đầy đủ và khả năng truy vấn giúp nhóm biết telemetry có thể hỗ trợ phát hiện và điều tra sự cố trong điều kiện thực tế hay không. Khi từng chặng của pipeline có chỉ số, dữ liệu thiếu được phát hiện, query quan trọng đáp ứng thời gian mục tiêu và quy trình phục hồi đã được thử, ORR có bằng chứng rõ ràng để đánh giá mức sẵn sàng vận hành của observability trước go-live.
