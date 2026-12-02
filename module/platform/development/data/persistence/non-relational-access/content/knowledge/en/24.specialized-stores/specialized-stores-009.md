# Chọn kho chuyên dụng khi nhu cầu truy cập được xác định và có thể đo lường

## 1. Một hệ thống, nhiều nhu cầu đọc: có nên thêm kho dữ liệu?

Giả sử nền tảng Java lưu hồ sơ thiết bị và đơn bảo trì trong MongoDB, dùng Redis để cache, Cassandra cho chuỗi sự kiện quy mô lớn và Neo4j cho một số quan hệ thiết bị–địa điểm. Đội sản phẩm đưa ra bốn yêu cầu mới:

1. Trên màn hình vận hành, biểu đồ nhiệt độ theo từng thiết bị phải hiển thị **30 ngày dữ liệu** theo từng khoảng phút.
2. Nhân viên hỗ trợ cần tìm ticket theo **từ khóa, lỗi chính tả, ngữ cảnh và thứ tự liên quan**.
3. Kỹ sư cần tìm những thiết bị có quan hệ gián tiếp với bộ phận bị lỗi qua **nhiều bước liên kết**.
4. Ban quản lý cần phân tích doanh thu, lỗi thiết bị và thời gian khắc phục theo **nhiều chiều trên dữ liệu lịch sử**.

Các yêu cầu nghe có vẻ tương ứng với time-series, search, graph và analytical stores. Nhưng kết luận “phải triển khai bốn kho mới” là quá sớm. Có thể một aggregation có index phù hợp ở MongoDB đáp ứng biểu đồ hiện tại; Neo4j đã tồn tại có thể giải quyết traversal; một read model tổng hợp trên Cassandra có thể đủ cho một số truy vấn.

**Chọn kho chuyên dụng là quyết định đầu tư có điều kiện**, không phải phản xạ khi nhìn thấy tên một tính năng. Chỉ nên chọn khi nhu cầu truy cập đã mô tả được, có số đo thực tế và lợi ích vượt chi phí duy trì thêm một hệ thống phân tán.

Bài thuộc chương **Kho chuyên dụng** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key–value, wide-column và graph, sử dụng MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trọng tâm bài này là phương pháp **định nghĩa access pattern, đo bằng workload, so sánh phương án và ra quyết định có thể kiểm chứng**; ví dụ công nghệ chỉ phục vụ việc giải thích các tiêu chí đó.

Sau bài học, bạn có thể:

- Viết một **access-pattern contract** thay vì yêu cầu mơ hồ “cần truy vấn nhanh”.
- Phân biệt tình huống cần search index, time-series, vector, graph, analytical/columnar store và khi nào kho hiện có đủ.
- Đặt SLO về p95/p99 latency, throughput, freshness, độ chính xác truy vấn, availability, retention, phân quyền và ngân sách.
- Thiết kế benchmark công bằng với dữ liệu, độ lệch, concurrency và loại query giống production.
- Xây read projection có version/checkpoint từ nguồn dữ liệu mà không biến kho chuyên dụng thành hai nguồn chân lý.
- Tính tổng chi phí vận hành, rủi ro vendor lock-in, mức độ phức tạp của Java client và các bước migration/rollback.
- Lập một architecture decision record (ADR) có điều kiện **go/no-go**, không chỉ danh sách công nghệ yêu thích.

> **Nguyên tắc:** Một kho chuyên dụng là lựa chọn tốt khi nó **giải quyết access pattern quan trọng đã được đo**, với **mức nhất quán và rủi ro chấp nhận được**, với **tổng chi phí thấp hơn lợi ích**. Không có kho nào tối ưu đồng thời cho mọi kiểu truy vấn.

## 2. Bắt đầu bằng access pattern, không bắt đầu bằng tên database

### 2.1. Access pattern là gì?

Một access pattern mô tả **ai đọc dữ liệu gì, theo khóa/bộ lọc/sắp xếp nào, bao nhiêu dữ liệu, với SLA nào**. Ví dụ:

~~~text
Query ID: TELEMETRY-01
Actor: kỹ sư vận hành trong một tenant
Input: tenantId, deviceId, fromTime, toTime, resolution
Output: các bucket 1 phút (count/min/max/avg temperature)
Window: 30 ngày gần nhất
Read concurrency: 300 queries đang chạy trong giờ cao điểm
Freshness: dữ liệu mới nhất trễ không quá 15 giây
Latency objective: p95 <= 250 ms tại service API
Retention: raw 90 ngày, aggregate 24 tháng
Authorization: tenant + quyền thiết bị
Consistency: eventual hợp lệ; thiếu bucket phải được đánh dấu
~~~

Tất cả giá trị số trong ví dụ là **mục tiêu giả định để hướng dẫn**, không phải kết quả benchmark hay ngưỡng chung cho mọi hệ thống. Để quyết định thực tế, đội cần lấy chúng từ product SLA, traces và ước lượng tăng trưởng.

Yêu cầu “lưu telemetry thật nhanh” không cho biết liệu cần truy xuất theo device + time, quét toàn bộ thiết bị, tính rolling average hay phát cảnh báo tức thời. Bốn mục tiêu đó có thể cần mô hình lưu trữ, aggregation và compute khác nhau.

### 2.2. Mẫu phiếu đặc tả một truy vấn

| Trường | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Người sử dụng | API người dùng, batch, hệ thống cảnh báo? | Dashboard điều hành |
| Khóa truy cập | Biết ID/tenant hay cần tìm kiếm toàn bộ? | `tenantId + deviceId` |
| Điều kiện | Range, equality, text, vector, graph traversal? | `timestamp BETWEEN a AND b` |
| Sắp xếp | Theo thời gian, giá trị, relevance? | `timestamp DESC` |
| Kích thước | Bao nhiêu records scan/return? | 1.000.000 raw, 1.440 buckets |
| Tải đọc | QPS đồng thời, burst, p95/p99? | 200 QPS, p95 250 ms |
| Tải ghi | Events/s, trung bình/đỉnh, kích thước? | 20.000 điểm/s |
| Độ mới | Chấp nhận lag bao nhiêu? | 15 giây |
| Tính đúng | Exact, approximate, recall@k, snapshot? | Aggregate gần chính xác |
| Phân quyền | Tenant, tài liệu nhạy cảm, ACL cạnh? | User chỉ thấy thiết bị được cấp |
| Vòng đời | TTL, archive, delete, compliance? | Raw 90 ngày |
| Tăng trưởng | 3/12/24 tháng, skew/hot key? | Tăng gấp 5 trong 1 năm |
| Chi phí | Ngân sách tiền và on-call? | Cost/query, đội vận hành 2 người |

**Không biết QPS hoặc dữ liệu thực** thì có thể ghi rõ giả định, rồi thiết kế bước đo để xác nhận. Không được ghi một con số đoán là “thực tế hệ thống”.

### 2.3. Phân biệt truy vấn theo khóa và truy vấn khám phá

~~~text
Known key:
    GET order by tenantId + orderId
    GET most recent device state by ID

Exploration:
    Search tickets by text and typo tolerance
    Find nearest neighbors in embedding space
    Traverse multi-hop dependencies
    Group/slice billions of events by many dimensions
~~~

Truy vấn theo khóa có đường đọc rõ ràng thường xử lý tốt bằng bảng/index hiện có. Truy vấn khám phá có thể cần **cấu trúc chỉ mục khác**: inverted index, approximate nearest neighbor graph, adjacency/traversal index hoặc columnar vectorized scan.

Tuy nhiên không phải mọi truy vấn khám phá cần database mới: đôi khi có thể precompute một read model trong chính kho đang có, dùng batch hoặc một thư viện chỉ mục phù hợp quy mô.

## 3. Định nghĩa thành công bằng SLO và kiểm thử, không bằng cảm giác

### 3.1. Những chỉ tiêu cốt lõi

| Chiều đo | Ví dụ tiêu chí | Tại sao quan trọng? |
|---|---|---|
| Latency | `p95 <= 250 ms`, `p99 <= 700 ms` | Mean có thể che tail latency ảnh hưởng người dùng |
| Throughput | `200 QPS` steady, `800 QPS` burst | Hệ tốt ở 1 request chưa chắc chịu tải |
| Freshness | P99 sự kiện phản ánh trong search ≤ 15s | Index dẫn xuất có lag |
| Result size | 50 kết quả/trang, payload ≤ 200 KB | Network/heap có thể là nút thắt |
| Correctness | Không mất đơn, không trả lùi revision | Độ nhanh không bù được dữ liệu sai |
| Relevance | NDCG@10, precision/recall được đánh giá | Search/vector không chỉ có latency |
| Availability | SLO đọc khi một node bị lỗi | Xác định failover/degraded behavior |
| Security | 0 cross-tenant disclosure ở test | Store/index mới tạo bề mặt rủi ro |
| Cost | Tổng tiền ở tải thực và tăng trưởng | Query nhanh hơn nhưng tiền gấp 20 lần có thể không đáng |
| Operability | RTO/RPO, thời gian repair/reindex | Hệ mới phải có người vận hành |

Một số số đo như `recall@k` áp dụng cho nearest-neighbor/search quality; với query theo ID thì yêu cầu thường là **exact lookup**, không đánh đổi recall.

### 3.2. Đừng dùng p95 từ một phút “đẹp nhất”

Một benchmark có 50 truy vấn trên dữ liệu thử không nói được p95 production nếu thực tế có:

- Một tenant sở hữu 40% tổng documents và gây hot partition.
- Truy vấn đường dài/ngữ nghĩa hiếm được chạy vào cao điểm.
- Cập nhật đồng thời, compaction, refresh, GC và background reindex.
- Mạng từ Java service tới kho nằm ở khác zone/region.
- Cold cache, index chưa warm, dữ liệu mới/tombstone lớn.

Phải đo p50/p95/p99 trên **nhiều khoảng thời gian đủ đại diện**, chia theo query class, trạng thái warm/cold, và xem error rate. SLO phải được đo từ ranh giới có ý nghĩa (ví dụ HTTP request end-to-end, không chỉ thời gian server execution).

### 3.3. Baseline trước khi giới thiệu kho mới

~~~mermaid
flowchart TD
    R["Yêu cầu mới"]
    E["Viết access pattern và SLO"]
    B["Đo baseline trên kho hiện tại"]
    Q{"Baseline đạt SLO\nvà cost/risk chấp nhận?"}
    KEEP["Giữ kho hiện tại\nTối ưu query/index khi cần"]
    CAND["Thử phương án chuyên dụng\nbằng workload tương đương"]
    DEC{"Cải thiện có ý nghĩa?\nTCO và consistency hợp lệ?"}
    R --> E --> B --> Q
    Q -->|"Có"| KEEP
    Q -->|"Không"| CAND --> DEC
    DEC -->|"Không"| KEEP
    DEC -->|"Có"| GO["Chọn có điều kiện\nkèm rollback/observability"]
~~~

Đôi khi baseline không đạt SLO chỉ vì thiếu index hoặc vì API quét rồi filter ở Java. Sửa thiết kế khóa và truy vấn có thể giảm latency nhiều lần với rủi ro thấp hơn việc đưa thêm một cluster vào production.

## 4. Những gì các kho hiện có đã làm tốt

### 4.1. Không đánh giá quá thấp MongoDB, Redis, Cassandra và Neo4j

| Kho / mô hình | Access pattern phù hợp để đánh giá | Khi nào bắt đầu gặp giới hạn? |
|---|---|---|
| MongoDB (document) | Lookup theo field/index, document-centric CRUD, aggregation trong giới hạn workload | Full-text/relevance phức tạp, traversal sâu, analytical scan cực lớn hoặc vector quality với yêu cầu riêng có thể cần công cụ chuyên |
| Redis (key–value/in-memory) | Session, cache, counter, data structure nhỏ, state cần độ trễ thấp | Lưu trữ lịch sử khổng lồ, full-text/vector/analytics không phù hợp cấu hình hiện có, ngân sách RAM cao |
| Cassandra (wide-column) | Write lớn, query xác định theo partition key/time bucket, dữ liệu phân tán theo mô hình | Ad-hoc filters/joins/aggregations xuyên nhiều partitions, search relevance |
| Neo4j (graph) | Traverse nhiều hops, tìm đường, quan hệ cạnh/nút có ý nghĩa miền nghiệp vụ | Quét số liệu raw lớn theo thời gian hoặc full-text/vector scale có nhu cầu tách workloads riêng |
| Relational DB đã có | Transactions, joins, SQL queries, một số aggregate/index | Analytics đa chiều trên dữ liệu cực lớn hoặc yêu cầu throughput đặc biệt cần columnar read model |

Các khả năng thật của từng sản phẩm tùy version, licensing/edition, extensions và cách vận hành. Bảng là **gợi ý về mô hình truy cập**, không phải khẳng định rằng một kho hoàn toàn không có tính năng của kho khác.

### 4.2. “Có hỗ trợ tính năng” khác “đạt SLO ở tải cần thiết”

Một document store có thể hỗ trợ text/vector search, nhưng câu hỏi kỹ thuật thực tế là:

~~~text
Với 15 triệu tickets, 300 QPS, cùng metadata filter/ACL,
update 2.000 documents/s, topK=20,
p95 có dưới 200ms và recall@20 có đạt ngưỡng không?
Bao nhiêu CPU/RAM/storage, bao nhiêu công vận hành?
~~~

Chưa có thử nghiệm phù hợp thì không thể kết luận từ tên tính năng. Ngược lại, một search engine mạnh chưa chắc cần thiết cho 30 nghìn documents và 2 QPS nếu query có thể đáp ứng bằng index sẵn có.

## 5. Bản đồ các loại kho chuyên dụng

### 5.1. So sánh theo tổ chức dữ liệu và câu hỏi

| Loại | Truy vấn trung tâm | Cấu trúc/lợi thế | Đánh đổi |
|---|---|---|---|
| **Time-series** | Theo entity + time range; downsampling/retention | Time-partition, append, aggregate theo cửa sổ | Late/out-of-order points, cardinality labels, compaction |
| **Search/inverted index** | Full-text, relevance, filters, facets | Inverted index, analyzer, scoring | NRT visibility, index lag, schema/reindex, relevance tuning |
| **Vector/ANN** | Semantic similarity, nearest neighbors | Embedding index, ANN tìm gần đúng | Recall–latency, model drift, embedding version, filter ACL |
| **Graph** | Multi-hop traversal, path, community/dependency | Node–edge adjacency và traversal | Supernode/fan-out, query explosion, data governance |
| **OLAP/columnar** | Scan/filter/group by lượng dữ liệu lớn | Lưu theo cột, nén, vectorized execution | Ingest/freshness, write/row update, phân phối dữ liệu |
| **Geospatial** | Radius, polygon, nearest locations | Spatial index/geometry operators | Hệ tọa độ, sai số, cập nhật chuyển động, quyền vị trí |
| **Object/archive** | Lưu blob lớn, backup, scan batch | Durability/cost theo tầng storage, không cần row-level query | Không có query row trực tiếp, retrieval latency, lifecycle |
| **Stream/log store** | Replay event theo offset/key, streaming | Append log, partitioned ordering, consumer checkpoints | Không thay point lookup/search tùy ý; retention/ordering |

Một sản phẩm có thể kết hợp nhiều khả năng. “Kho chuyên dụng” là **nhóm tối ưu access pattern**, không có ranh giới thương mại tuyệt đối.

### 5.2. Dấu hiệu nên dừng trước khi mua thêm kho

Hãy dừng khi:

- Chưa có query cụ thể hoặc chỉ dựa vào một demo với ít dữ liệu.
- Chưa xác định nguồn dữ liệu có thẩm quyền, cách đồng bộ hoặc nhu cầu đọc nhất quán.
- Dự án không có người chịu trách nhiệm capacity, backup, security, recovery và nâng cấp phiên bản.
- Tổng chi phí write amplification, index/embedding rebuild và egress chưa được ước lượng.
- Kho hiện có đáp ứng SLO sau một thay đổi index/partition hợp lý.
- “Cải thiện” duy nhất là một metric ở microbenchmark, nhưng p95 API hay chất lượng kết quả không đổi.

**Thêm một kho không miễn phí:** mỗi projection bổ sung có một pipeline, một schema, độ trễ, điểm lỗi, credential, quy trình khôi phục và câu chuyện xóa dữ liệu riêng.

## 6. Time-series store: chọn khi đường đọc tập trung vào chuỗi thời gian

### 6.1. Access pattern thật sự của telemetry

Ví dụ một hệ IoT nhận:

~~~text
tenant: t01
device: d327
measurement: temperature
timestamp: 2026-11-29T09:10:00.123Z
value: 27.4
quality: OK
~~~

Hai kiểu query khác nhau:

1. **Latest value:** nhiệt độ mới nhất của thiết bị d327 để hiển thị.
2. **Historical aggregation:** min/max/avg trong mỗi phút của 30 ngày, vẽ thành biểu đồ.

Chỉ query latest theo device ID có thể được đáp ứng bằng một record cập nhật mới nhất trong Redis, MongoDB hoặc Cassandra. Query lịch sử trên hàng tỷ điểm có thể phù hợp hơn với time-series store hoặc **một bảng Cassandra theo device + time bucket** với retention/aggregation thiết kế đúng. Hai nhu cầu không bắt buộc dùng cùng một kho.

### 6.2. Schema/key phải phù hợp truy vấn

Ví dụ access pattern:

~~~text
Partitioning / series identity:
    tenantId, deviceId, metricName, timeBucket

Sort/order:
    observedAt ASC/DESC

Metrics:
    value, quality, ingestAt

Retention:
    raw points: 90 days
    1-minute rollups: 24 months
~~~

Một time-series store thường hữu ích khi workload cần ingestion liên tục, time-range scan, downsampling và retention/time partitioning được vận hành tốt. Nhưng **cardinality** của nhãn là yếu tố quan trọng: nếu biến `requestId` duy nhất của từng HTTP request thành tag cho series, số series có thể bùng nổ.

### 6.3. Baseline SQL trước khi mua TSDB

Một truy vấn minh họa trên PostgreSQL có timestamp lưu UTC hoặc timezone được chuẩn hóa:

~~~sql
SELECT
    date_trunc('minute', observed_at) AS minute_bucket,
    COUNT(*) AS samples,
    MIN(temperature_c) AS min_c,
    MAX(temperature_c) AS max_c,
    AVG(temperature_c) AS avg_c
FROM device_telemetry
WHERE tenant_id = :tenant_id
  AND device_id = :device_id
  AND observed_at >= :from_time
  AND observed_at < :to_time
GROUP BY date_trunc('minute', observed_at)
ORDER BY minute_bucket;
~~~

Đây là **SQL theo ý tưởng**, cú pháp tham số `:tenant_id` thường do framework thay bằng bind variables. Nếu dùng JDBC `PreparedStatement` thuần, dùng dấu `?`. Cần index/partition thích hợp cho `(tenant_id, device_id, observed_at)` và kiểm tra `EXPLAIN` trên dữ liệu thực.

Một time-series engine hoặc extension có thể có time bucketing/continuous aggregates/compression/TTL chuyên dụng. Điều cần đo là **p95 query và write cost trên lượng dữ liệu thực**, không chỉ so cú pháp query ngắn hơn.

### 6.4. Điểm phải đo khi thử TSDB

| Thử nghiệm | Lỗi dễ bỏ sót |
|---|---|
| Write points/s trong giờ cao điểm | Batch overhead, hot series, network backpressure |
| Query 1 giờ, 1 ngày, 30 ngày | Chi phí time-range scan tăng khác nhau |
| 99% query “latest” | Có thể cache/materialize; không cần TSDB cho tất cả |
| Late arrivals từ thiết bị offline | Rollup đã tính có được cập nhật lại đúng không? |
| Duplicate measurement/event ID | AVG/COUNT bị đếm đôi nếu ingestion at-least-once |
| Raw TTL và rollup retention | Xóa dữ liệu raw không được làm mất dữ liệu aggregate cần giữ |
| High-cardinality tags | RAM, metadata, indexing và cost vượt dự kiến |
| Tenant isolation | Query series không vô tình quét dữ liệu tenant khác |

### 6.5. Cần phân biệt event time và ingest time

~~~text
Device observedAt = 09:00
Network offline -> server ingestAt = 12:00
Dashboard hiển thị 09:00 theo thời điểm đo,
không lấy 12:00 làm thời điểm phát sinh giá trị.
~~~

Nếu aggregate 1 phút được tính một lần rồi đóng vĩnh viễn ngay tại 09:01, dữ liệu đến muộn lúc 12:00 có thể bị thiếu. Phải định nghĩa watermark, cửa sổ sửa lại, revision của aggregate hoặc trạng thái “đang tính” theo SLA. Một TSDB không tự biết nghiệp vụ có cho chấp nhận trễ 3 giờ hay không.

## 7. Search store: chọn theo chất lượng truy vấn và cập nhật index

### 7.1. Vì sao inverted index khác B-tree lookup

Yêu cầu:

~~~text
Tìm ticket chứa nghĩa gần với "không nhận thông báo"
hoặc từ khóa "mất kết nối máy chủ",
ưu tiên ticket mới, lọc tenantId và trạng thái OPEN,
hiển thị 20 kết quả với highlight.
~~~

Một `LIKE '%...%'` hoặc quét từng document trên kho chính có thể không đạt yêu cầu về relevance/latency. Search engine có inverted index, analyzers/tokenization, ranking, highlighting, facet và field filtering phù hợp.

Nhưng việc cần **exact prefix search trên một trường có index** chưa chắc biện minh cho cluster search riêng. Phải đo:

- Phần trăm query có fuzzy/phrase/full-text/relevance thực sự.
- Chất lượng top-K được người dùng đánh giá; tiếng Việt có dấu, không dấu, viết tắt.
- Search p95/p99 theo lượng document, concurrency và filter/ACL.
- Ingest/index latency, refresh, chi phí cập nhật và reindex.

### 7.2. Search index thường là projection

~~~mermaid
flowchart LR
    A["Java Ticket Service"]
    M[("MongoDB\nTicket canonical")]
    O["Outbox/CDC\nrevision và event ID"]
    W["Indexer\nvalidate + map + upsert"]
    S[("Search index\nfields để tìm")]
    R["Search API\nfilter tenant + relevance"]
    A --> M --> O --> W --> S --> R
~~~

Khi ticket đổi trạng thái từ OPEN sang CLOSED, data source có thể commit trước khi index phản ánh thay đổi. Search result trả về cần có **freshness contract**; thao tác nghiệp vụ như “đóng ticket” phải được xác nhận ở nguồn, không dựa vào việc query search không thấy ticket.

### 7.3. Ranking và accessibility là yêu cầu chất lượng, không chỉ tốc độ

Một search engine có p95 30 ms nhưng xếp tài liệu phù hợp xuống trang 5 **không đạt** mục tiêu người dùng. Nên đo:

~~~text
Evaluation set:
  query -> các ticket được chuyên gia đánh dấu liên quan

Quality:
  precision@10
  recall@20
  NDCG@10
  tỷ lệ query không có kết quả hợp lý

Performance:
  p95/p99 query
  indexing freshness
  filter/ACL correctness
~~~

Đừng cho mô hình ranking học từ dữ liệu tenant khác hoặc vô tình lộ kết quả qua snippet/highlight. Kiểm tra quyền cả ở candidate retrieval lẫn bước trả kết quả, kể cả khi dữ liệu quyền thay đổi giữa lúc indexing và search.

### 7.4. Chi phí reindex thường bị đánh giá thiếu

Thay analyzer, tokenizer, mapping hoặc schema có thể buộc xây index mới. Phải trả lời:

1. Copy hoặc rebuild từ source mất bao lâu?
2. Trong lúc rebuild, những ghi/xóa mới được theo dõi bằng checkpoint nào?
3. Search API chuyển alias sang index mới khi nào?
4. Nếu source revision 100 đến trước backfill revision 98, ai thắng?
5. Có rollback an toàn khi writer đã chuyển sang schema mới?

Một search store phù hợp không chỉ vì tốc độ truy vấn; khả năng **reindex trong SLA vận hành** cũng là tiêu chí.

## 8. Vector store: khi ý nghĩa gần giống nhau quan trọng hơn chuỗi ký tự

### 8.1. Bài toán semantic similarity

Người dùng nhập: “thiết bị hay rớt mạng khi trời mưa”. Ticket cũ ghi “mất kết nối Wi-Fi trong môi trường độ ẩm cao”. Hai câu có thể liên quan dù không trùng nhiều từ. Một pipeline thường gồm:

~~~mermaid
flowchart LR
    Q["User query"]
    E["Embedding model\ncùng version với corpus"]
    V["Query vector"]
    A["ANN / vector index\nmetadata filter"]
    K["Top-K candidates"]
    R["Rerank / authorization\nvà hydrate từ source"]
    O["Kết quả người dùng"]
    Q --> E --> V --> A --> K --> R --> O
~~~

**Vector store** hoặc vector index chuyên dụng có thể tối ưu nearest-neighbor search với nhiều embeddings. Nhưng embedding search không tự bảo đảm kết quả đúng; approximate nearest-neighbor (ANN) có thể bỏ sót hàng xóm thật. Điều cần đo là **recall@k so với exact nearest-neighbor baseline**, đồng thời với latency và filtering.

### 8.2. Chất lượng phải đo trên dữ liệu miền nghiệp vụ

Một bộ đánh giá gồm:

- Truy vấn thật đã loại bỏ thông tin cá nhân theo chính sách.
- Tập documents có nhãn liên quan từ chuyên gia/đội hỗ trợ.
- Những trường hợp khó: từ viết tắt, từ đồng nghĩa tiếng Việt, mã thiết bị, số lỗi, phủ định.
- Filter bắt buộc theo tenant, loại tài liệu, quyền người dùng và thời gian.
- So sánh keyword-only, vector-only và hybrid keyword + vector.

| Chỉ số | Điều nó kiểm tra |
|---|---|
| `recall@k` vs brute-force | Index ANN bỏ sót bao nhiêu nearest neighbors |
| `precision@k`/`NDCG@k` | Ứng dụng có trả tài liệu hữu ích không |
| p95/p99 | Tốc độ end-to-end gồm embedding, ANN, rerank |
| Filter selectivity | Với tenant hiếm, retrieval có chậm hoặc thiếu kết quả không |
| Re-embedding time | Đổi model cần bao lâu để vectorize corpus |
| Storage/index memory | Vector dimension/precision, metadata và ANN structures |
| Data governance | Tài liệu đã xóa/đổi quyền có còn bị retrieve không |

### 8.3. Model version là một phần của schema

~~~json
{
  "documentId": "ticket-410",
  "tenantId": "t01",
  "embeddingModel": "support-embed-v3",
  "embeddingDimension": 768,
  "sourceRevision": 12,
  "visibility": "TENANT_ONLY"
}
~~~

Số `768` và tên model chỉ minh họa. Query vector và corpus vector phải cùng một embedding space/version đã được kiểm định; không dùng vector từ model A để tìm trên index model B rồi mặc định cosine score có cùng ý nghĩa.

Khi đổi model, thường cần **re-embed + rebuild index + cutover + rollback** như một migration dữ liệu, không chỉ thay một cấu hình Java.

### 8.4. Hybrid search khi nào hơn vector-only?

Tìm mã lỗi `ERR-4812`, ticket ID hoặc part number có thể cần exact keyword match; semantic similarity có thể trả câu “gần nghĩa” nhưng sai số hiệu. Nên thử kết hợp:

~~~text
Candidate pools:
  top 50 lexical/BM25
  top 50 semantic/ANN
Merge/rerank:
  áp tenant/ACL filter và ranking thống nhất
Output:
  top 10 kết quả đã xác thực quyền
~~~

Không chọn vector store chỉ vì tính năng AI: khi corpus nhỏ và keyword search đủ chất lượng, chi phí embedding/index/rebuild có thể không đáng.

## 9. Graph store: khi truy vấn thật sự quan tâm đường đi và quan hệ

### 9.1. Khác biệt giữa lookup một quan hệ và traversal nhiều bước

Một schema quan hệ đơn giản như `Order.customerId` có thể đọc hiệu quả qua index ở MongoDB/SQL. Nhưng:

~~~text
Tìm tất cả thiết bị có thể bị ảnh hưởng
nếu nguồn điện P-19 gặp sự cố, qua tối đa 4 bước
của quan hệ DEPENDS_ON.
~~~

Khi số cạnh lớn, truy vấn nhiều hops/variable paths và muốn kiểm tra quan hệ mạng lưới, graph engine có thể làm mô hình/query dễ đọc và có hiệu năng tốt hơn phương án join lặp hoặc precompute thủ công.

### 9.2. Cypher minh họa

~~~cypher
MATCH (source:Device {
  tenantId: $tenantId,
  id: $deviceId
})
MATCH (source)-[:DEPENDS_ON*1..4]->(affected:Device)
WHERE affected.tenantId = $tenantId
RETURN DISTINCT affected.id AS affectedId
LIMIT $limit;
~~~

Đây là ví dụ cú pháp Cypher theo mô hình một thiết bị phụ thuộc vào thiết bị khác. Hướng cạnh **phải khớp** với ý nghĩa miền nghiệp vụ; nếu muốn “ai phụ thuộc vào nguồn P-19” thì có thể cần duyệt cạnh theo chiều ngược lại.

Các vấn đề phải kiểm tra:

- Một “supernode” có hàng triệu cạnh có thể khiến traversal bùng nổ.
- `LIMIT` trên kết quả không luôn hạn chế được lượng expansion cần xét trước đó.
- Graph path permission có thể bị lộ qua cả cạnh hoặc node trung gian.
- Dữ liệu quan hệ thay đổi thường xuyên; projection lag có thể ảnh hưởng tính đúng phân tích tác động.
- Nếu cần chỉ một hop, index lookup hoặc adjacency list trong kho hiện tại có thể đủ.

### 9.3. Đo hiệu quả graph bằng độ phức tạp truy vấn thực

| Benchmark | Mục đích |
|---|---|
| 1, 2, 3, 4 hops | Tốc độ tăng thời gian theo độ sâu |
| Độ bậc node p50/p95/p99 | Nhìn thấy supernode/fan-out |
| Các loại cạnh/label thực | Tránh synthetic graph đều đẹp |
| Có chu trình | Kiểm tra quy tắc chống trùng/path cycles |
| Tenant boundary | Không lộ đường liên kết ngoài quyền |
| Có nhiều writes đồng thời | Đo lock/contention/index lag |

**Neo4j** đã là một kho thuộc phạm vi module. Nếu đang dùng Neo4j và traversal đạt SLO, không nên bổ sung một graph database thứ hai chỉ vì tên sản phẩm mới. Quyết định cần dựa trên một gap đo được (quy mô, thuật toán, chế độ vận hành hoặc chi phí).

## 10. Analytical/columnar store: khi phải quét và tổng hợp nhiều chiều

### 10.1. OLTP khác OLAP

Truy vấn quản lý:

~~~text
Tổng số đơn, doanh thu và tỷ lệ bảo hành theo:
  tenant, vùng, tháng, danh mục, trạng thái
trên dữ liệu 3 năm,
được refresh mỗi 15 phút.
~~~

Một transactional store như MongoDB/SQL có thể tính aggregate, nhưng workload quét lượng lớn dữ liệu lịch sử, lọc theo nhiều chiều và cần chạy song song nhiều reports có thể phù hợp với **columnar analytical store** (ví dụ ClickHouse hoặc một data warehouse tương ứng).

Thay vì tối ưu cập nhật một row theo khóa, columnar store thường tối ưu đọc một số cột của nhiều rows, nén và vectorized aggregate. Đánh đổi là write/update/delete/transaction semantics và freshness khác với OLTP.

### 10.2. Query shape minh họa

~~~sql
SELECT
    tenant_id,
    region,
    date_trunc('month', paid_at) AS month_bucket,
    COUNT(*) AS orders,
    SUM(total_minor) AS revenue_minor
FROM order_facts
WHERE paid_at >= :from_time
  AND paid_at < :to_time
  AND tenant_id = :tenant_id
GROUP BY
    tenant_id, region, date_trunc('month', paid_at)
ORDER BY month_bucket, region;
~~~

Đây là **SQL logic**, không bảo đảm chạy nguyên cú pháp trên mọi OLAP engine. Function date/time và partition/index strategy phải điều chỉnh theo sản phẩm. Nếu làm báo cáo theo tháng của khách hàng ở nhiều timezone, cần xác định rõ tháng theo UTC hay timezone của tenant.

### 10.3. Dữ liệu muộn, correction và duplicate rows

Nếu một đơn `PAID` đã đóng góp doanh thu vào partition tháng 11 nhưng sau đó bị hoàn tiền, chiến lược cập nhật analytical fact cần nói rõ:

- Dùng reversal event hay update fact?
- Fact table được dedup bằng `(tenantId, orderId, revision)` như thế nào?
- “Doanh thu theo ngày” đo thời điểm thanh toán hay thời điểm ingest?
- Dashboard chấp nhận lag bao lâu?
- Có đúng khi reprocess một Kafka partition hoặc replay toàn tháng không?

Không đánh giá warehouse chỉ bằng tốc độ `GROUP BY` khi correctness của aggregate chưa được xác minh. Một query nhanh trả tổng tiền sai vẫn là hệ không đạt SLO.

## 11. Geospatial, object/archive và stream log: chọn đúng ranh giới

### 11.1. Geospatial cho truy vấn không gian

Truy vấn “thiết bị trong bán kính 3 km” khác hoàn toàn với query theo thiết bị ID. Spatial index/operator giúp tìm điểm gần, polygon containment, intersects, route hoặc đối tượng di chuyển.

Ví dụ **PostGIS** (SQL cụ thể của extension, không phải SQL chuẩn áp dụng mọi kho):

~~~sql
SELECT device_id
FROM device_locations
WHERE tenant_id = :tenant_id
  AND ST_DWithin(
        geom::geography,
        ST_SetSRID(
          ST_MakePoint(:longitude, :latitude), 4326
        )::geography,
        :radius_meters
      )
LIMIT :limit;
~~~

Trong phép này, geography distance được đo theo mét theo semantics PostGIS; thứ tự `longitude, latitude` phải đúng. Muốn hiệu năng tốt cần index không gian phù hợp, kể cả index tương thích biểu thức/cast sử dụng. Không tự áp dụng khoảng cách Euclid của tọa độ kinh/vĩ độ như khoảng cách mét ở mọi vĩ độ.

**Vị trí là dữ liệu nhạy cảm:** precision, retention, cấp quyền, log và xóa dữ liệu phải có quy tắc rõ ràng. Nếu chỉ tra kho theo quận/huyện đã được chuẩn hóa, một field/index đơn giản có thể đủ; không cần GIS engine.

### 11.2. Object storage cho blob/backup không phải point query engine

Ảnh, file xuất báo cáo, backup, archive và data lake artifacts có thể đặt vào object storage với versioning/lifecycle policies. Nhưng `GET object by key` khác với `Query theo tenant và status`: metadata cần index/catalog trong một kho khác, hoặc batch scan/analytics được thiết kế rõ.

Tránh lưu hàng triệu blob lớn vào document database chỉ để một API lấy theo ID nếu object storage + metadata lookup đáp ứng SLA tốt hơn. Ngược lại, không dùng object storage như kho duy nhất để sửa từng trường của một entity trong một transaction ngắn.

### 11.3. Stream/log store cho replay, không thay transactional read model

Kafka hoặc một distributed event log có thể giữ event theo partition/offset và cho consumers phát lại. Nó phù hợp làm **đường thay đổi** đến search/time-series/warehouse:

~~~text
Authoritative DB -> Outbox -> Event log
                           -> Search projection
                           -> Time-series rollups
                           -> Analytics facts
~~~

Nhưng nếu API cần `GET /orders/O-108` tức thời theo ID, một event log thường không phải nơi trực tiếp thực hiện point lookup ngẫu nhiên; cần một materialized view hoặc nguồn dữ liệu hiện hành. Retention/compaction của log cũng quyết định liệu có thể rebuild toàn bộ projection sau 6 tháng hay không.

## 12. Chọn ứng viên qua tiêu chí bắt buộc trước khi chấm điểm

### 12.1. “Hard gate” khác “weighted preference”

Một ứng viên không đạt những điều kiện bắt buộc thì **không được chọn** chỉ vì hiệu năng cao hoặc chi phí rẻ:

| Hard gate | Ví dụ kiểm chứng | Nếu không đạt |
|---|---|---|
| Phân quyền | Query không bao giờ trả dữ liệu ngoài tenant/role | Loại cho đến khi sửa được |
| Tính đúng | Ghi, xóa, replay không làm mất/cộng đôi nghiệp vụ | Loại hoặc thay semantics dữ liệu |
| Compliance | Data residency, retention, audit, deletion phù hợp | Loại hoặc đổi triển khai |
| SLO cốt lõi | p95/p99, error rate, freshness đạt mục tiêu | Không chọn theo kỳ vọng chưa đo |
| Recovery | Có thể restore/rebuild trong RTO/RPO được chấp thuận | Chưa đủ điều kiện production |
| Tính khả thi | Kỹ năng, license, quyền, budget và hạ tầng có thật | Không thể vận hành bền vững |

**Sau khi vượt hard gates**, dùng weighted score để so ưu tiên. Nếu một giải pháp không thể hỗ trợ strongly consistent read bắt buộc trong nghiệp vụ cấp quyền, điểm throughput cao không làm nó chấp nhận được.

### 12.2. Một ma trận trọng số minh họa

Ví dụ một hệ tìm kiếm ticket chấp nhận eventual consistency:

| Tiêu chí | Trọng số | Giữ MongoDB + index | Search store chuyên dụng |
|---|---:|---:|---:|
| Latency dưới tải thực | 25% | 3/5 | 5/5 |
| Chất lượng relevance | 25% | 2/5 | 5/5 |
| Freshness, correctness | 20% | 5/5 | 3/5 |
| TCO 12 tháng | 20% | 5/5 | 2/5 |
| Vận hành/khôi phục | 10% | 5/5 | 2/5 |
| **Tổng điểm giả định** | **100%** | **3,75/5** | **3,70/5** |

Đây là **điểm ví dụ do người học cho**, không phải benchmark thực tế hay nhận xét mặc định về hai sản phẩm. Dù điểm tổng xấp xỉ nhau, nếu yêu cầu relevance tối thiểu là 0,8 và baseline MongoDB chỉ đạt 0,6, baseline có thể bị loại bởi **hard gate**. Ngược lại, nếu không có bộ đánh giá relevance và người dùng chỉ tìm exact ticket ID, điểm “search 5/5” là võ đoán.

### 12.3. Lý do ưu tiên phương án đơn giản

Một kho thứ hai thêm:

~~~text
One source of truth
    + một projection pipeline
    + một read endpoint/SDK
    + một schema và migration process
    + thêm credentials/network/monitoring
    + backup/rebuild/recovery process
    + reconciliation/lag semantics
~~~

Nếu lợi ích chỉ là giảm p95 từ 78 ms xuống 55 ms trong khi SLO là 200 ms và workload đang ổn định, quyết định hợp lý thường là **giữ kiến trúc hiện tại** và theo dõi xu hướng tăng trưởng, trừ khi có lý do khác được đo. Không biến mọi cải thiện benchmark thành ưu tiên triển khai.

## 13. Thiết kế benchmark công bằng và có thể lặp lại

### 13.1. Benchmark có hai mục tiêu

**Mục tiêu A: chứng minh nhu cầu.** Kho hiện có có thật sự không đạt access pattern khi đã dùng đúng index, schema và query plan không?

**Mục tiêu B: chứng minh phương án.** Kho chuyên dụng có đạt ngưỡng thành công khi gồm cả ingestion, data volume, query, security filter và replication/failure behavior không?

Để công bằng, không so “MongoDB chưa có index” với “search engine đã tối ưu index” rồi kết luận giải pháp nào tốt hơn. Cần so một baseline **đã được tối ưu hợp lý** với ứng viên dùng nguồn lực và mức correctness tương đương.

### 13.2. Dữ liệu thử nghiệm phải giống phân phối thật

Yêu cầu tối thiểu:

1. Số entities, documents, events và relationships gần mức production hiện tại **và mục tiêu 12 tháng**.
2. Kích thước item/field/embedding đa dạng: p50, p95, p99, không chỉ bản ghi bé.
3. Dữ liệu **skewed**: tenant lớn, hot keys, series có cardinality cao, supernode.
4. Tỷ lệ insert/update/delete và data churn thật.
5. Phân phối thời gian truy cập: 90% dữ liệu gần đây hay truy vấn lịch sử 3 năm?
6. Lượng dữ liệu đã xóa/TTL, index segment/compaction và background maintenance.
7. Nhóm truy vấn rare/expensive để tránh “average workload” che những query gây quá tải.
8. Trường hợp Unicode, tiếng Việt, timezone, null/missing/legacy schema.
9. Tenant authorization/metadata filters được bật, không đo query trần rồi giả định áp ACL miễn phí.

Nếu dữ liệu thật nhạy cảm, dùng dữ liệu tổng hợp giữ **thống kê phân phối** hoặc một tập đã được khử nhận dạng đúng policy. Không sao production PII vào sandbox thử nghiệm vì tiện.

### 13.3. Ma trận tải nên có

| Pha | Tải | Điều cần quan sát |
|---|---|---|
| Warm-up | Tốc độ thấp, index/cache warm | Khởi tạo connection, query compilation |
| Steady | QPS/ingestion trung bình | p50/p95/p99, CPU, RAM, read/write costs |
| Burst | 3–5 lần steady trong thời gian ngắn | Queue, throttle, backpressure, recovery |
| Mixed read/write | Queries và updates cùng lúc | Write amplification, refresh lag, lock contention |
| Cold cache | Restart hoặc cold data theo quy trình test | Tail latency khi không có cache lợi thế |
| Large range | Time window hoặc graph depth lớn | Query explosion, memory và timeouts |
| Partial failure | Một node/zone chậm, mất mạng có kiểm soát | Failover, availability, duplicate/replay |
| Data aging | TTL/retention/compaction/index rebuild | Tác động lên chi phí và latency dài hạn |

Giá trị burst 3–5 lần chỉ là **kịch bản tham khảo**; phải điều chỉnh theo traffic đo được. Không gây lỗi phá hủy trên production để làm benchmark bài học.

### 13.4. Tránh benchmark có “tải đóng” che hệ quá tải

Nếu chỉ dùng 50 threads, mỗi thread gửi yêu cầu mới sau khi request cũ hoàn tất, khi server chậm dần, **tốc độ phát request giảm theo**; benchmark có thể bỏ qua queueing và coordinated omission. Nếu production nhận request từ người dùng với tốc độ gần độc lập response time, cần thử mô hình arrival rate/open-loop hoặc correction phù hợp, giám sát cả rejected requests và queue delay.

Khi báo cáo, ghi:

~~~text
Workload:
    query mix (%), arrival QPS, concurrency
    record count, size/skew, retention, write rate

Environment:
    regions/zones, CPU/RAM/disk, network
    index/settings, replicas, version, pricing assumptions

Results:
    p50/p95/p99 end-to-end latency
    throughput, error/throttle rate
    freshness (p95/p99)
    quality metrics nếu search/vector
    storage and cost estimates

Reproducibility:
    seed, dataset generator, query corpus
    timestamp/duration, configuration versions
~~~

Không chỉ báo một con số “queries/second” mà không nói query mix, caching và error rate.

### 13.5. Một bảng kết quả **giả định** để luyện ra quyết định

Giả sử yêu cầu tìm ticket có SLO p95 ≤ 250 ms, `NDCG@10 ≥ 0,80`, freshness p99 ≤ 20 giây:

| Phương án | Search p95 | NDCG@10 | Freshness p99 | Chi phí tương đối |
|---|---:|---:|---:|---:|
| MongoDB + tối ưu index/aggregation | 310 ms | 0,68 | Không cần projection | 1,0× |
| Search store riêng, pipeline v1 | 115 ms | 0,86 | 9 giây | 1,7× |
| Vector-only ANN | 145 ms | 0,75 | 35 giây | 2,3× |
| Hybrid lexical+vector | 190 ms | 0,89 | 12 giây | 2,8× |

**Tất cả số liệu trong bảng là ví dụ giả định, không phải số đo từ hệ thống hay công bố của nhà sản xuất.** Theo các ngưỡng giả định, search store riêng đáp ứng các hard gates và có chi phí thấp hơn hybrid. Hybrid có quality cao hơn, nhưng phải kiểm tra giá trị tăng thêm `0,03 NDCG` có đáng chi phí tăng từ 1,7× lên 2,8× không.

Nếu SLA thay đổi thành “mỗi request sau ghi phải thấy ngay trạng thái mới”, những phương án dựa trên projection eventual có thể cần fallback/read barrier hoặc bị loại.

## 14. Tính tổng chi phí sở hữu (TCO) thay vì chỉ giá mỗi GB

### 14.1. Một công thức có thể kiểm toán

~~~text
TCO_12_months =
    compute/managed service
  + primary and replica storage
  + read/write/ingestion requests
  + backups/snapshots/restore testing
  + network/egress/cross-region replication
  + licenses/support
  + embedding/index rebuild/reindex
  + observability and security tooling
  + engineering/on-call effort
  + migration and rollback effort
  + cost of degraded operation/incident risk
~~~

Tránh double count: một báo giá managed service có thể đã bao gồm backup/support ở một mức nào đó. Cần cùng baseline định nghĩa để so các phương án.

### 14.2. Ví dụ cost theo truy vấn

Nếu một kiến trúc tốn **1.200 USD/tháng** toàn bộ chi phí vận hành quy đổi, xử lý **12 triệu queries/tháng**:

~~~text
Cost per 1.000 queries =
  (1.200 USD / 12.000.000) × 1.000
  = 0,10 USD / 1.000 queries
~~~

Đây là phép tính **minh họa**, không phải giá AWS, Azure, Elastic hay vendor nào. Một sản phẩm có ít queries/tháng nhưng vẫn phải duy trì cluster/replicas tối thiểu sẽ có cost per query rất khác.

Với vector search, cần tính thêm chi phí tạo embeddings cho documents mới và khi **đổi embedding model cho cả corpus**, không chỉ phí của ANN query. Với search, chi phí reindex có thể tăng gấp đôi footprint tạm thời khi v1 và v2 cùng tồn tại. Với OLAP, cần tính cả pipeline ETL/CDC và lưu trữ raw/curated.

### 14.3. Data duplication tạo amplification và nghĩa vụ xóa

~~~mermaid
flowchart TD
    SRC["Nguồn nghiệp vụ: 1 entity"]
    A["Search projection"]
    B["Vector projection"]
    C["Analytics facts"]
    D["Cache"]
    E["Archive"]
    SRC --> A
    SRC --> B
    SRC --> C
    SRC --> D
    SRC --> E
~~~

Mỗi projection có thể lưu bản sao một phần thông tin. Khi người dùng yêu cầu xóa dữ liệu theo chính sách, phải có quy trình xóa/ẩn danh/retention trên **tất cả nơi lưu liên quan**, bao gồm snapshots/archives trong phạm vi nghĩa vụ và quy định.

Đừng tính chi phí chỉ lúc triển khai v1; chi phí tương lai của reindex, disaster recovery, data deletion và đội trực hệ thống có thể lớn hơn phần tăng tốc truy vấn.

### 14.4. Một phương án tốt có thể được chọn theo tổng rủi ro thấp hơn

Nếu cả một kho chuyên dụng được self-host và một managed service đều đáp ứng SLO, hãy đánh giá:

- Đội đang có năng lực vận hành cluster/shards/backup/security không?
- Managed service có hỗ trợ data residency, encryption, IAM, audit như yêu cầu không?
- Chi phí vendor lock-in, export formats và migration path khi tăng trưởng là gì?
- Có cách kiểm thử failover, nâng cấp major version và khôi phục index không?

Không kết luận “managed luôn rẻ hơn” hoặc “self-host luôn kiểm soát tốt hơn” mà không tính nguồn lực tổ chức và các nghĩa vụ vận hành thực tế.

## 15. Architecture Decision Record (ADR): mẫu có thể review

### 15.1. Cấu trúc đề xuất

~~~text
ADR-026: Dedicated Search Read Model for Support Tickets

Status: Proposed / Accepted / Rejected
Owners: Support Platform + SRE + Data Governance

Context:
    Ticket source in MongoDB
    Search SLO, query mix, size, growth

Current baseline:
    query/index optimization already attempted
    measured p95/p99, quality, failures, costs

Options:
    A) Keep source with improved indexes
    B) Dedicated full-text search projection
    C) Vector/hybrid search

Hard gates:
    tenant ACL; freshness; relevance; durability;
    rebuild ability; budget; data deletion.

Evidence:
    benchmark dataset; query corpus;
    scores; observed latency; capacity; monthly TCO.

Decision:
    chosen option, explicit non-goals, trade-offs.

Rollout:
    shadow reads, dual-index, cutover, rollback.

Revisit triggers:
    QPS, cost, model quality, breach of freshness SLO.
~~~

ADR là tài liệu **quyết định theo thời điểm**, không phải tờ quảng cáo kho dữ liệu. Cần ghi cả phương án bị loại và lý do, để sau 12 tháng người khác biết điều kiện nào khiến quyết định phải xem lại.

### 15.2. Ví dụ điều kiện go/no-go

Chỉ chấp nhận kho search mới nếu:

- p95 của 95% truy vấn sản phẩm đạt ≤ 250 ms tại 200 QPS với workload đại diện.
- Tỷ lệ lỗi dưới ngưỡng SLO và p99 freshness dưới 20 giây.
- NDCG@10 cải thiện đủ theo bộ dữ liệu đánh giá.
- Tenant isolation và quyền tài liệu vượt toàn bộ security tests.
- Có thể rebuild 100% projection trong mục tiêu RTO, kể cả DELETE/revisions và CDC.
- Monthly TCO nằm trong ngân sách đã duyệt; có owner on-call và runbook.
- Có rollback nếu mapping/index migration làm giảm relevance.

Điều kiện phải được **đo/đánh giá**, không chỉ viết rồi coi như đã hoàn tất. Khi một hard gate thất bại, kết quả đúng là **NO-GO hoặc giảm phạm vi**, dù demo đẹp.

## 16. Ranh giới kiến trúc: một nguồn dữ liệu, nhiều read models

### 16.1. Không biến tất cả projections thành nguồn chân lý

~~~mermaid
flowchart LR
    API["Java domain API"]
    DB[("Source of truth\nMongoDB/Cassandra/SQL")]
    OUT["Outbox / CDC\nrevision+eventId"]
    BUS["Event bus/log"]
    TS[("Time-series\nraw + rollups")]
    SR[("Search index")]
    V[("Vector index")]
    AN[("Analytics facts")]
    R["Java read API\nchoose by access pattern"]
    API -->|"Transactional write"| DB
    DB --> OUT --> BUS
    BUS --> TS
    BUS --> SR
    BUS --> V
    BUS --> AN
    R -.-> TS
    R -.-> SR
    R -.-> V
    R -.-> AN
    R -.-> DB
~~~

Ở đây `source of truth` là một **khái niệm miền nghiệp vụ**: mỗi aggregate/field có nơi quyết định cuối cùng. Nó không nhất thiết là một database duy nhất cho toàn doanh nghiệp, nhưng không được có **hai nơi cùng tự cho mình quyền quyết định cùng trạng thái** mà không có conflict protocol.

### 16.2. Dùng version và checkpoint để kiểm soát projection

Một event:

~~~json
{
  "eventId": "evt-5103",
  "tenantId": "t01",
  "aggregateType": "Ticket",
  "aggregateId": "T-108",
  "sourceRevision": 51,
  "operation": "UPSERT",
  "schemaVersion": 2,
  "occurredAt": "2026-11-29T09:10:00Z"
}
~~~

Consumer cần bảo đảm:

- **Stable document/series key** từ `tenantId+aggregateId`, không tạo ID ngẫu nhiên mỗi retry.
- **Idempotency** khi event được giao lại.
- Không để sự kiện `revision=50` ghi đè projection revision 51.
- Với DELETE, retention/tombstone và rebuild không làm dữ liệu bị “hồi sinh”.
- Checkpoint chỉ được commit sau khi projection đã xử lý thành công hoặc lỗi vĩnh viễn đã được giải quyết theo policy.
- Lag phải đo và phản ánh vào API/read contract khi cần.

Không chỉ dựa vào thứ tự nhận message ở Java: multi-threading, retries, bulk writes và reindex có thể làm phiên bản cũ hoàn thành muộn hơn.

### 16.3. At-least-once thường thực tế hơn “exactly-once mọi nơi”

Trong chuỗi:

~~~text
Commit source DB
  -> publish event
  -> consumer updates specialized store
  -> commit broker offset
~~~

Nếu consumer cập nhật store rồi process chết trước khi commit offset, event có thể được phát lại. Đây là hành vi bình thường của at-least-once; bản cập nhật projection phải chịu được.

Một cách mạnh là sử dụng **full-state snapshot** có `sourceRevision` và conditional/version-aware update cho document. Với delta/counter events, phải bảo vệ duplicate bằng event ID ledger hoặc giao thức fold riêng; nếu đơn giản tăng một counter khi nhận event, replay có thể làm cộng hai lần.

### 16.4. Không có transaction nguyên tử xuyên tất cả stores

Một thao tác “tạo ticket” ghi thành công MongoDB không đồng nghĩa search index, vector embedding và analytics fact đều có mặt ngay:

~~~text
MongoDB commit rev 51      -> succeeded
Search projection rev 51   -> lag 3 seconds
Vector projection rev 50   -> lag 40 seconds
Analytics daily fact       -> batch next 15 minutes
~~~

Đây có thể là kiến trúc hợp lệ nếu SLO/UX nói rõ. Nếu một hành động nghiệp vụ **không thể chấp nhận** delay này (ví dụ kiểm tra quyền truy cập), phải thực hiện ở authoritative store hoặc thiết kế cơ chế đồng bộ/transaction khác phù hợp, **không lấy search/vector projection làm trọng tài**.

## 17. Java: thiết kế cổng truy cập theo nhu cầu, không rải tên vendor trong nghiệp vụ

### 17.1. Một service có thể dùng nhiều read ports

Thay vì để controller gọi MongoDB, Redis, search engine và vector client tùy ý:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public record AuthenticatedContext(
        String tenantId,
        String principalId
) {}

public record TicketDetails(
        String ticketId,
        String title,
        String status,
        long revision
) {}

public record TicketHit(
        String ticketId,
        String summary,
        double relevanceScore,
        long sourceRevision
) {}

public record TicketSearchQuery(
        String text,
        String status,
        int limit
) {}

public interface TicketSourcePort {
    Optional<TicketDetails> getById(
            AuthenticatedContext context, String ticketId);
}

public interface TicketSearchPort {
    List<TicketHit> search(
            AuthenticatedContext context, TicketSearchQuery query);
}
~~~

Trong dự án Java thật, mỗi `public` top-level class/record/interface nên nằm trong file riêng đúng quy tắc Java; khối trên đặt cạnh nhau **để trình bày hợp đồng**. `AuthenticatedContext` phải được tạo từ authentication/authorization layer và kiểm tra ở adapter, **không lấy tenantId do người dùng tự truyền rồi tin tưởng**.

Controller hoặc application service chọn cổng theo **ý nghĩa truy vấn**:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class TicketReadService {
    private final TicketSourcePort source;
    private final TicketSearchPort search;

    public TicketReadService(
            TicketSourcePort source,
            TicketSearchPort search
    ) {
        this.source = Objects.requireNonNull(source);
        this.search = Objects.requireNonNull(search);
    }

    public Optional<TicketDetails> getCurrentTicket(
            AuthenticatedContext context, String ticketId
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(ticketId);
        return source.getById(context, ticketId);
    }

    public List<TicketHit> searchTickets(
            AuthenticatedContext context,
            TicketSearchQuery query
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(query);
        if (query.text() == null
                || query.text().isBlank()
                || query.text().length() > 500
                || query.limit() < 1
                || query.limit() > 50) {
            throw new IllegalArgumentException(
                    "Invalid search query/limit");
        }
        return search.search(context, query);
    }
}
~~~

Điểm quan trọng:

- `getCurrentTicket` gọi nguồn có thẩm quyền khi business contract cần trạng thái hiện hành; không lấy hit từ search index làm bằng chứng ticket có/không tồn tại.
- `searchTickets` dùng read projection tối ưu relevance/filters, có giới hạn số kết quả và validated query. Adapter vẫn phải kiểm tra quyền tài liệu.
- Thay Elasticsearch bằng công nghệ search khác chỉ ảnh hưởng adapter nếu **semantics** của `TicketSearchPort` vẫn giữ nguyên. Port không che giấu những khác biệt bắt buộc như freshness/approximation/partial results.
- Controller không được phép “fallback qua Redis/Cassandra” một cách tùy tiện chỉ vì adapter search gặp timeout. Một lookup theo khóa không thay thế được full-text ranking; fallback phải có **nghĩa tương đương đã được kiểm thử** hoặc phải trả lỗi/degraded mode rõ ràng.

### 17.2. Port phải bộc lộ các bảo đảm dữ liệu quan trọng

Đừng định nghĩa mỗi port chỉ có `List<T> query(String)` rồi giấu mọi khác biệt. Một contract thực tế nên mô tả:

~~~text
TicketSearchPort:
  eventual consistency
  maximum acceptable index lag (target)
  topK relevance semantics
  tenant/ACL filter and result visibility
  pagination/cursor integrity
  failure and partial-result policy

TicketSourcePort:
  identity lookup
  current authoritative revision
  authorization at source
  stronger read consistency options when required
~~~

Nếu user vừa sửa ticket cần thấy status mới nhưng vẫn muốn full-text search, một số UI có thể **overlay state mới** từ response của write lên kết quả tạm thời hoặc hiển thị “đang cập nhật chỉ mục”. Không gọi đó là strongly consistent global search.

### 17.3. Lifecycle Java client phải khớp phạm vi

Các adapter có thể dùng:

- MongoDB `MongoClient` dùng chung trong ứng dụng và đóng khi shutdown.
- Redis/Jedis hoặc Lettuce với quy tắc thread safety/pool đúng thư viện.
- Cassandra `CqlSession` dùng chung theo configuration, prepared statements, timeout.
- Neo4j `Driver` dùng chung, `Session` ngắn hạn cho mỗi operation.
- Search/vector/TSDB clients và HTTP pools dùng chung theo SDK, không tạo mới mỗi query.

**Không suy rằng mọi đối tượng SDK đều thread-safe** vì driver gốc dùng chung được. Session, cursor, transaction và mutable request builder có quy tắc khác; xác minh theo library/version và giữ phạm vi ngắn.

## 18. Java: đo thời gian truy vấn và dữ liệu trả về

### 18.1. Một bộ đo tối giản có thể cắm Metrics backend

Để tránh phụ thuộc vào thư viện monitoring cụ thể trong bài, định nghĩa một interface:

~~~java
public interface QueryMetrics {
    void record(
            String operation,
            boolean success,
            long elapsedNanos
    );
}
~~~

Wrapper dùng `System.nanoTime()`, đo cả đường ném exception:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class ObservedQueryRunner {
    private final QueryMetrics metrics;

    public ObservedQueryRunner(QueryMetrics metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> T run(
            String operation,
            Supplier<T> query
    ) {
        Objects.requireNonNull(operation);
        Objects.requireNonNull(query);
        long started = System.nanoTime();
        boolean success = false;
        try {
            T result = query.get();
            success = true;
            return result;
        } finally {
            metrics.record(
                    operation,
                    success,
                    System.nanoTime() - started);
        }
    }
}
~~~

Sử dụng:

~~~java
List<TicketHit> hits = observed.run(
        "ticket_search",
        () -> searchPort.search(context, query));
~~~

**Giới hạn kỹ thuật của ví dụ:** Wrapper chỉ đo **độ trễ của supplier đồng bộ**. Nếu supplier trả `CompletableFuture`/`Publisher`, thời gian đo sẽ dừng trước khi kết quả thực sự hoàn tất. Với async/reactive, phải ghi metric ở callback completion/cancellation của pipeline, không gói mỗi lời gọi tạo future.

Production cần histogram/summary aggregation, timeout, rate limits và tracing. Nên dùng Micrometer/OpenTelemetry hoặc hệ tương đương; không tự gom hàng triệu `elapsedNanos` vào Java `List` để tính percentile trong request thread.

### 18.2. Metric labels phải hữu hạn

Đúng:

~~~text
operation=ticket_search
store=search
result=success/error/timeout
query_class=keyword/hybrid/semantic
tenant_tier=small/medium/large
~~~

Sai:

~~~text
label=query_text="thông tin khách hàng A..."
label=order_id="O-108"
label=embedding_vector="[0.1,0.3,...]"
~~~

Raw query, document IDs và vector có thể gây cardinality rất cao, lộ PII hoặc secrets. Giữ operation names theo allowlist, tránh để caller đưa một chuỗi tùy ý làm tag.

### 18.3. Độ trễ ở tầng nào cần đo?

~~~text
HTTP request
  authentication/authorization
  query validation
  request to specialized store
  DB query execution + fetch
  mapping/rerank
  optional source hydration
  serialization
  HTTP response
~~~

Database `took=40ms` không có nghĩa API p95=40 ms; network, connection pool wait, embeddings và rerank có thể chiếm phần lớn. Nếu API p95=300 ms với store execution p95=50 ms, đầu tư store mới có thể không giải quyết nút thắt.

### 18.4. Tính tỷ lệ lỗi và freshness riêng

Để đo projection lag, gắn event/revision và thời điểm commit nguồn với thời điểm áp dụng projection:

~~~text
sourceCommittedAt = 09:10:00.000
projectionAppliedAt = 09:10:03.000
searchVisibleAt = 09:10:03.400

ingest lag ≈ 3.0 s
visibility lag ≈ 3.4 s
~~~

Đây là ví dụ số đo đơn giản. Nếu đồng hồ giữa máy không đồng bộ, trừ wall-clock timestamps có thể sai; nên dùng checkpoint và timestamps từ nguồn tin cậy, xác định semantics thời gian đo. Không dùng nhận xét “eventual consistency thường chỉ vài mili-giây” như một SLA chưa được kiểm chứng.

## 19. Một trường hợp Java time-series đọc bằng SQL có giới hạn

### 19.1. Khi ứng dụng đã có DataSource hỗ trợ SQL

Một gateway JDBC có thể phục vụ telemetry nếu time-series store hoặc baseline SQL hỗ trợ query phù hợp. Ví dụ minh họa PostgreSQL/Timescale-style schema; tính đúng của `date_trunc` và timestamp phụ thuộc kiểu dữ liệu và timezone đã chuẩn hóa:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class TelemetryReader {
    public record MinuteBucket(
            Instant minuteUtc,
            long samples,
            double averageCelsius
    ) {}

    private final DataSource dataSource;

    public TelemetryReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<MinuteBucket> readMinutes(
            String authenticatedTenantId,
            String deviceId,
            Instant from,
            Instant to
    ) throws SQLException {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(deviceId);
        Objects.requireNonNull(from);
        Objects.requireNonNull(to);
        Duration window = Duration.between(from, to);
        if (window.isNegative() || window.isZero()
                || window.compareTo(Duration.ofDays(31)) > 0) {
            throw new IllegalArgumentException(
                    "invalid time window");
        }

        String sql = """
            SELECT
                date_trunc(
                    'minute', observed_at AT TIME ZONE 'UTC'
                ) AS minute_utc,
                COUNT(*) AS sample_count,
                AVG(temperature_c) AS average_celsius
            FROM device_telemetry
            WHERE tenant_id = ?
              AND device_id = ?
              AND observed_at >= ?
              AND observed_at < ?
            GROUP BY minute_utc
            ORDER BY minute_utc
            """;

        List<MinuteBucket> buckets = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, authenticatedTenantId);
            statement.setString(2, deviceId);
            statement.setObject(
                    3, OffsetDateTime.ofInstant(
                            from, ZoneOffset.UTC));
            statement.setObject(
                    4, OffsetDateTime.ofInstant(
                            to, ZoneOffset.UTC));
            statement.setQueryTimeout(5);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    LocalDateTime bucket = rows
                            .getObject(
                                    "minute_utc",
                                    LocalDateTime.class);
                    buckets.add(new MinuteBucket(
                            bucket.toInstant(ZoneOffset.UTC),
                            rows.getLong("sample_count"),
                            rows.getDouble("average_celsius")));
                }
            }
        }
        return List.copyOf(buckets);
    }
}
~~~

Các lưu ý:

- Java text block yêu cầu Java phiên bản phù hợp, ví dụ Java 17. `date_trunc(... AT TIME ZONE 'UTC')` là **SQL PostgreSQL**, không phải cú pháp chuẩn của Cassandra hoặc mọi TSDB.
- Code giả định `observed_at` có kiểu timestamp with time zone phù hợp và JDBC driver xử lý `OffsetDateTime`. Với hệ khác, cần adapter/codec tương ứng.
- Một kết quả `AVG` có thể NULL nếu tập/tên cột không hợp lệ trong một cách aggregate khác; code minh họa giả định bucket có ít nhất một giá trị hợp lệ. Production cần kiểm tra null/quality.
- Tối đa 31 ngày nhưng một device có thể phát hàng triệu điểm mỗi phút. Cần **server-side aggregation, index/partition và giới hạn số buckets**; time window không tự giới hạn chi phí query.
- `setQueryTimeout(5)` có semantics theo JDBC driver; vẫn cần HTTP request deadline, pool acquisition timeout và cơ chế cancellation.
- `DataSource`/connection pool thuộc lifecycle của ứng dụng; `Connection`/`PreparedStatement`/`ResultSet` được đóng trong phạm vi một request.

Khi chuyển sang TSDB chuyên dụng, giữ hợp đồng `readMinutes` nếu semantics giống nhau và thay adapter. Một thay đổi kho **không nên làm Controller phải biết câu SQL vendor-specific hoặc cách phân mảnh series**.

## 20. Freshness, fallback và degraded mode phải là quyết định sản phẩm

### 20.1. Kết quả đang cũ không nhất thiết phải trả như kết quả mới

Giả sử:

~~~text
MongoDB: Ticket T-108 revision 52, CLOSED
Search index: Ticket T-108 revision 51, OPEN
Search API: lọc status=OPEN trả T-108
~~~

Nếu một worker dùng kết quả search để tự động gửi email nhắc mở ticket, nó có thể gửi sai. Với giao diện danh sách, có thể chấp nhận độ trễ vài giây; với **hành động thay đổi trạng thái**, phải kiểm tra nguồn dữ liệu theo ID/condition trước khi thực hiện.

### 20.2. Khi nào được fallback?

| Sự cố | Fallback hợp lệ? | Điều kiện |
|---|---|---|
| Search store timeout nhưng user chỉ GET ticket by ID | Có thể đọc source | Có authoritative key, quyền và SLA cho phép |
| Keyword/fuzzy search bị lỗi | Không thể tự đổi sang source lookup tương đương | Nếu có chế độ tìm kiếm giới hạn đã thiết kế, nói rõ giảm chất lượng |
| Vector ANN không sẵn sàng | Có thể fallback keyword search | UX chấp nhận mất semantic ranking, relevance/cursor đổi |
| Dashboard time-series bị lag | Có thể hiển thị last updated + partial chart | Tránh bịa điểm hoặc im lặng trả dữ liệu đã cũ |
| OLAP báo cáo chưa có dữ liệu ngày hiện tại | Có thể gắn nhãn “as of” | Không trả số cũ như số liệu realtime |
| Graph projection cũ khi kiểm tra quyền | Không dùng để quyết định cấp quyền | Đọc authoritative ACL/source |

**Không thực hiện fallback silently nếu semantics khác nhau.** Response nên mang metadata như `dataAsOf`, `projectionRevision`, `partial` hoặc một code degraded mode theo contract. Những metadata đó phải được lấy từ trạng thái thật, không tự tạo timestamp “bây giờ” rồi bảo đã đồng bộ.

### 20.3. Circuit breaker và rate limiter

Khi kho chuyên dụng chậm, API nên có:

1. Timeout rõ cho request và từng downstream.
2. Giới hạn concurrency/cost của query nặng.
3. Circuit breaker dựa trên lỗi/latency, với chính sách half-open.
4. Bounded retries theo loại lỗi, không retry mapping/permission failures.
5. Graceful degradation hoặc thông báo không sẵn sàng.
6. Không làm nguồn nghiệp vụ cạn pool bằng một fallback đột ngột của toàn bộ search traffic.

Một hành vi xấu là “search timeout thì tất cả request fallback sang MongoDB full collection scan”, gây cascading failure từ projection sang nguồn chính. Cần **admission control** và chỉ fallback khi truy vấn tương đương, có index và có capacity budget.

## 21. Triển khai kho mới: backfill, catch-up, cutover và rollback

### 21.1. Không chuyển traffic ngay sau khi tạo cluster

Khi chọn một kho mới, việc tạo database/index và viết Java adapter chỉ là bước đầu. Dữ liệu nguồn đang tiếp tục thay đổi trong lúc copy, vì vậy:

~~~mermaid
flowchart TD
    ADR["ADR Accepted\nHard gates đã xác nhận"]
    SCHEMA["Tạo schema/index + credential + alarms"]
    W["Chọn replay watermark W0"]
    COPY["Backfill canonical source"]
    REPLAY["Catch-up CDC/outbox >= W0\nxử lý cả UPDATE/DELETE"]
    VERIFY{"Version/data diff?\nFreshness/SLO đạt?"}
    REPAIR["Repair gaps / mapping / retry"]
    SHADOW["Shadow reads / canary"]
    CUT["Cutover read routing"]
    WATCH["Theo dõi + rollback window"]
    FIN["Retire đường cũ theo policy"]
    ADR --> SCHEMA --> W --> COPY --> REPLAY --> VERIFY
    VERIFY -->|"Không"| REPAIR --> REPLAY
    VERIFY -->|"Có"| SHADOW --> CUT --> WATCH --> FIN
~~~

Với dữ liệu sự kiện phân tán, watermark có thể là một **tập offsets/checkpoints theo partition**, không phải một số duy nhất. Nếu việc lấy snapshot không nguyên tử với việc chọn watermark, phải thiết kế overlap và reconciliation để không mất event ở ranh giới.

### 21.2. Backfill và live consumer có thể tranh chấp cùng document

~~~text
Backfill đọc ticket T-108 revision 20
Live CDC ghi ticket T-108 revision 21 vào search
Backfill gửi revision 20, hoàn tất sau revision 21
~~~

Nếu cả hai ghi không điều kiện, projection lùi phiên bản. Để khắc phục:

1. Có `sourceRevision` đơn điệu theo aggregate.
2. Backfill **và** live consumer dùng cùng cơ chế source-version/OCC guard.
3. Với delete, lưu tombstone hoặc đối chiếu nguồn cuối cùng để không hồi sinh item.
4. Nếu index v2 thay embedding model, toàn bộ writer phải dùng model/schema version thống nhất cho v2.
5. Khi replay, xử lý duplicate và out-of-order theo snapshot/delta semantics.

Không được miễn version check cho backfill với lý do “job này chỉ chạy một lần”.

### 21.3. Dual-write không phải transaction nguyên tử

~~~text
Source DB write success
Search index write success
Vector index write timeout
Analytics ingestion pending
~~~

Gọi bốn APIs tuần tự từ Java không tạo distributed ACID transaction. Nếu nghiệp vụ cho phép eventual projections, dùng outbox/event log, idempotency và riêng checkpoint cho mỗi consumer. Nếu business rule cần cập nhật nhiều state atomically, giải quyết ở nơi có thẩm quyền phù hợp trước khi tạo projections.

**Shadow reads** cũng phải có chiến lược:

- Chạy query trên đường cũ và mới, chỉ trả response đường cũ.
- So p95/p99, result quality, data freshness, tenant/ACL correctness.
- Không “đánh đồng” các kết quả full-text khác nhau là lỗi nếu mapping/analyzer cố ý đổi; có expected relevance test corpus.
- Giới hạn shadow traffic để không làm kho mới hoặc nguồn cũ quá tải.
- Không ghi raw query có PII vào logs khi so sánh.

### 21.4. Rollback cần dữ liệu lẫn schema tương thích

Nếu chuyển reads sang search index v2 và ngừng index v1, sau một tuần v1 có thể thiếu hàng triệu updates. Chuyển alias/feature flag về v1 **không phải rollback an toàn** nếu chưa catch-up v1 hoặc chấp nhận stale data theo phương án degraded.

Một kế hoạch rollback phải trả lời:

| Câu hỏi | Điều kiện an toàn |
|---|---|
| V1 còn được cập nhật không? | Có dual-target hoặc replay từ source |
| App reader cũ còn hiểu schema không? | Backward compatibility đã kiểm thử |
| Đã xóa dữ liệu nhạy cảm ở v2, v1 còn giữ không? | Data deletion policy được áp dụng cả hai |
| Tiến trình backfill có còn chạy không? | Dừng/khóa việc ghi ngược theo version |
| Source lag bao nhiêu? | Có mốc checkpoint và số liệu về staleness |
| Ai được phép switch? | Deployment controller có audit/rollback guard |

Không xóa kho cũ ngay sau một canary query thành công. Giữ đúng thời hạn rollback window và retention chính sách, sau đó mới giải phóng tài nguyên.

### 21.5. Zero downtime khác zero lag

Một deployment có thể không ngừng phục vụ HTTP, nhưng search/analytics projection vẫn có độ trễ. Nói rõ:

~~~text
Availability goal: no HTTP downtime
Freshness goal: p99 lag <= 20 seconds
Recovery: rebuild index under 4 hours
Correctness: no stale revision overwrites / tenant leaks
~~~

Các con số là ví dụ. “Chuyển không downtime” không có nghĩa mọi dữ liệu ở source và mọi projection đều được commit cùng một thời điểm.

## 22. Security, privacy và compliance khi nhân bản dữ liệu

### 22.1. Mỗi kho mới là một bề mặt truy cập mới

Một document MongoDB có thể chứa:

~~~json
{
  "ticketId": "T-108",
  "tenantId": "t01",
  "title": "Thiết bị mất kết nối",
  "customerEmail": "user@example.test",
  "internalNotes": "Có dữ liệu nghiệp vụ nhạy cảm",
  "accessToken": "REDACTED"
}
~~~

Không đưa cả document vào search/vector index chỉ vì copy toàn `_source` dễ hơn. Nên **allowlist fields**:

~~~json
{
  "ticketId": "T-108",
  "tenantId": "t01",
  "title": "Thiết bị mất kết nối",
  "status": "OPEN",
  "sourceRevision": 21
}
~~~

`accessToken` không được sao, `internalNotes` chỉ dùng nếu đã có quyền và chính sách phù hợp, `customerEmail` có thể được hash/tokenize hoặc không đưa vào projection nếu không phục vụ truy vấn.

### 22.2. Đặt ACL cả ở truy vấn và source hydration

Nếu vector search trả candidates của nhiều tenant rồi Java chỉ lọc tại bước cuối:

- Có thể gây lộ thông tin qua logging/metrics, result count, latency hoặc snippets.
- Top-K candidates bị chiếm bởi tài liệu không được xem, khiến recall của tenant thật thấp.
- Một lỗi filter cuối có thể trả tài liệu trái quyền.

Nên dùng metadata filtering khi truy vấn và **kiểm tra quyền lại** ở nơi trả kết quả/hydration theo hợp đồng. Cách thực hiện phụ thuộc engine và khả năng filter-selective của ANN; phải benchmark correctness và recall khi filter được bật.

### 22.3. Encryption, identity và vùng dữ liệu

Kiểm tra ở từng kho:

1. Xác thực/mã hóa đường truyền và credentials rotate.
2. Mã hóa storage, snapshots và backups theo policy.
3. IAM/RBAC và quyền riêng cho query, index writes, schema admin và restore.
4. Network isolation, endpoint policy và egress control.
5. Data residency/region và cross-region replication có được cho phép không.
6. Quy trình kiểm tra/audit truy cập dữ liệu nhạy cảm.
7. Vòng đời secrets trong Java client: không hardcode, không log.

Một dịch vụ managed có chứng nhận chung không tự chứng minh ứng dụng đã tuân thủ mọi yêu cầu; đội vẫn phải cấu hình và kiểm thử tenant boundary/permissions.

### 22.4. Xóa dữ liệu là một workflow nhiều đích

Nếu người dùng yêu cầu xóa hồ sơ:

~~~text
Canonical source deletion
  -> event DELETE với revision mới
  -> search document deletion / tombstone
  -> vector embedding deletion
  -> cache invalidation
  -> analytics anonymization/deletion nếu chính sách yêu cầu
  -> archive/backup retention xử lý theo quy định
~~~

Mỗi consumer phải hỗ trợ replay và delete idempotent. Nếu một consumer offline 3 ngày rồi nhận event UPSERT cũ sau DELETE, không được hồi sinh dữ liệu đã xóa. Thiết kế retention/tombstone/checkpoint phải dựa trên thời gian replay có thể xảy ra.

### 22.5. Embedding không phải bằng chứng đã ẩn danh

Một embedding không luôn loại bỏ rủi ro suy đoán dữ liệu cá nhân từ văn bản nguồn hoặc metadata. Nếu input chứa PII, phải đánh giá privacy trước khi gửi sang embedding service hoặc lưu vector ở kho khác; kiểm tra quyền khi retrieve, retention và việc xóa embedding theo document/source ID.

## 23. Runbook vận hành: nếu kho chuyên dụng không đáp ứng

### 23.1. Phân loại sự cố trước khi thay đổi kiến trúc

| Triệu chứng | Khả năng cần điều tra | Hành động |
|---|---|---|
| p95 search tăng | Query plan, heavy filter, shard/segment pressure | Trace query, capacity, index settings |
| Search trả dữ liệu cũ | Consumer lag, refresh, missed events, stale revision | So source revision và projection checkpoint |
| Vector trả tài liệu kém liên quan | Model quality, data drift, ANN recall, ACL filter | Offline evaluation, exact baseline, rerank tests |
| Dashboard time-series thiếu bucket | Late arrivals, TTL, failed rollup, timezone | Audit raw/event time, replay/repair |
| OLAP số liệu cộng đôi | Event replay, join fan-out, fact dedup | Reconcile facts theo business key/revision |
| Graph traversal timeout | Supernode, quá nhiều hops, query thiếu giới hạn | Đo degree distribution, revise query/index |
| Kho mới bị throttle | Burst, hotspot, batch, index amplification | Backoff/jitter, rate limit, capacity/key design |
| Mất dữ liệu sau reindex | Không catch-up hoặc backfill stale overwrite | Dừng cutover, replay từ source có guard |
| Pool Java bị cạn | Client tạo per request, resource leak, query dài | Kiểm tra lifecycle/connection metrics |
| Khó rollback | Kho cũ dừng được cập nhật, schema không tương thích | Rebuild/catch-up kho cũ theo plan |

### 23.2. Chuỗi kiểm tra khi nhận “dữ liệu trên dashboard sai”

~~~mermaid
flowchart TD
    ISSUE["Người dùng báo dữ liệu sai"]
    AUTH["Xác nhận tenant, quyền,\nquery parameters và mốc thời gian"]
    SOURCE["Đọc nguồn có thẩm quyền\nvà revision"]
    PROJ["Đọc projection theo ID\nvà checkpoint"]
    CAUSE{"Nguồn và projection khác?"}
    QUERY["Nếu bằng nhau: xem logic query,\nfilter, timezone, aggregation"]
    LAG["Nếu khác: xem CDC lag,\nconsumer errors, replay và deletes"]
    FIX["Repair từ source theo version,\nkhông ghi đè mù"]
    ISSUE --> AUTH --> SOURCE --> PROJ --> CAUSE
    CAUSE -->|"Không"| QUERY
    CAUSE -->|"Có"| LAG --> FIX
~~~

Runbook phải có **người sở hữu** nguồn và projection. Nếu mỗi đội đổ lỗi cho đội khác, thời gian khắc phục sẽ tăng. Nên định nghĩa rõ trách nhiệm của service owner, data platform, SRE và security.

### 23.3. Khi nào nên gỡ bỏ một kho chuyên dụng?

Architecture decision là lựa chọn có thể đảo:

- Nhu cầu chỉ còn vài QPS và baseline hiện tại đã đáp ứng.
- Tính năng chuyên dụng không còn được sản phẩm sử dụng.
- Chi phí vận hành/migration vượt lợi ích sau khi đo.
- Nguồn khác đã cung cấp cùng semantics với SLA tốt hơn.
- Vấn đề bảo mật/compliance không thể khắc phục trong giới hạn tổ chức.

Nếu gỡ bỏ, phải có lộ trình chuyển readers, dừng producers, drain/replay backlog, export/xóa dữ liệu theo policy, thu hồi credentials và giải phóng billing resources. Không xóa index trước khi xác minh mọi đường đọc đã được thay.

## 24. Các anti-pattern thường gặp

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| “Chúng ta cần vector DB vì có AI” | Không có quality/test corpus hoặc access pattern | So keyword/hybrid/vector trên query có nhãn |
| “MongoDB có Scan chậm, thay database” | Có thể chỉ thiếu index/partition/query design | Tối ưu baseline trước khi thử công nghệ mới |
| “DB query 10ms nên API sẽ 10ms” | Network, mapping, rerank, auth, queue chưa đo | Đo p95 end-to-end và breakdown |
| Chọn theo mean latency | Che p99, error rate và hot tenants | Đo tail latency theo workload |
| Benchmark mỗi 100 records | Không đại diện production dataset/skew | Sinh data theo phân phối, chạy cold/warm/mixed |
| So ứng viên ở máy mạnh gấp 10 lần | Không công bằng về chi phí/capacity | Quy đổi TCO và hạ tầng tương đương |
| Search index làm source of truth cho thanh toán | NRT/eventual có thể stale | Quyết định ở authoritative store |
| Dual-write mong atomic xuyên MongoDB/search | Sự cố giữa hai writes tạo lệch | Outbox/CDC, checkpoints, reconciliation |
| Reindex chỉ copy rồi switch alias | Miss event/delete, stale overwrite | Snapshot W0, catch-up, version guard, verify |
| Tất cả event dùng server timestamp để chọn winner | Đồng hồ lệch, retry đến muộn | Revision từ nguồn theo aggregate |
| Dùng ANN không kiểm tra recall@k | Kết quả có thể thiếu hàng xóm tốt nhất | Đo với exact baseline và labeled corpus |
| Chỉ test vector không bật tenant filter | Perf và recall production khác xa | Benchmark filter/ACL thật |
| Một graph query không giới hạn độ sâu | Expansion bùng nổ | Giới hạn hops, fan-out, timeout |
| Một time series có tag=requestId | Cardinality gần bằng số requests | Chỉ dùng labels có tập giá trị kiểm soát |
| Dùng cache làm bằng chứng dữ liệu không tồn tại | Cache miss/stale không có tính authority | Lookup/conditional write ở nguồn |
| Thêm OLAP nhưng không dedup events | Aggregates đếm đôi khi replay | Fact identity/version, reconciliation |
| Silent fallback search→full scan nguồn | Cascade overload và semantics khác | Admission control + degraded mode rõ |
| Chỉ tính tiền storage/index | Bỏ ingestion, backup, network, on-call | TCO gồm toàn bộ vòng đời |
| Bật system mới rồi bỏ hệ cũ ngay | Không rollback khi lỗi dữ liệu | Shadow/canary, checkpoint, rollback window |
| Không chuẩn bị data deletion cho projection | PII có thể còn trong index/vector/backup | Delete workflow và kiểm tra retention |
| Để client tự chọn tenant hoặc index name | Rủi ro cross-tenant/data access | Mapping allowlist và authZ server-side |

## 25. Bốn tình huống ra quyết định có thể bảo vệ bằng số liệu

### 25.1. Tình huống A — Telemetry lớn nhưng chưa cần TSDB mới

Một dịch vụ Java đang ghi Cassandra theo `(tenant, device, day)`, sort theo timestamp. Yêu cầu mới là biểu đồ 24 giờ, độ phân giải 5 phút, retention raw 90 ngày.

Giả định benchmark:

| Chỉ tiêu | Cassandra hiện có, đã tối ưu | TSDB ứng viên |
|---|---:|---:|
| Query p95 ở 300 QPS | 180 ms | 125 ms |
| SLO | ≤ 250 ms | ≤ 250 ms |
| Freshness p99 | 8 giây | 7 giây |
| Lỗi query | 0,05% | 0,05% |
| Relative 12-month TCO | 1,0× | 1,8× |
| Rebuild/operate | Đã có runbook | Cần năng lực mới |

**Mọi con số là giả định.** Cả hai đạt SLO; TSDB nhanh hơn 55 ms nhưng tốn nhiều hơn và tạo pipeline mới. Nếu nhu cầu sản phẩm hiện tại chỉ là biểu đồ theo device và bucket, một quyết định có cơ sở là **chưa thêm TSDB**, giữ Cassandra và theo dõi p99/hot partitions/tăng trưởng.

**Điều kiện xét lại:** các truy vấn ad-hoc time-window trên hàng nghìn devices tăng mạnh; retention/rollup trở thành nút thắt; baseline thường xuyên vi phạm SLO hoặc chi phí Cassandra tăng bất hợp lý.

### 25.2. Tình huống B — Search ticket chất lượng không đạt

Hệ có 8 triệu tickets, khoảng 250 QPS, người dùng thường tìm theo câu tự nhiên và từ đồng nghĩa. Query exact trên MongoDB vẫn nhanh, nhưng UX cần relevance/fuzzy search.

Kết quả thử **giả định**:

~~~text
Requirement:
  p95 < 300ms
  NDCG@10 >= 0.82
  search freshness p99 <= 30s

MongoDB baseline with indexes:
  p95 = 210ms
  NDCG@10 = 0.62

Dedicated search index:
  p95 = 145ms
  NDCG@10 = 0.88
  freshness p99 = 9s
  extra estimated TCO = +45%
~~~

Ở đây baseline đạt latency nhưng **không đạt chất lượng kết quả**. Search store vượt hard gates và có lợi ích đo được. Có thể **GO có điều kiện** sau khi kiểm thử tenant ACL, source revision, deletion, replay và khả năng reindex.

Điều quan trọng là không giải thích rằng MongoDB “không hỗ trợ tìm kiếm”; quyết định cụ thể chỉ nói **cấu hình/giải pháp baseline đang thử không đạt bộ tiêu chí nghiệp vụ**, còn phương án đề xuất đạt trong benchmark.

### 25.3. Tình huống C — Vector search demo đẹp nhưng chất lượng kém

Một nhóm thử semantic search cho 120 nghìn tài liệu tiếng Việt. Demo có vài truy vấn khớp rất tốt, nhưng trên bộ đánh giá có nhãn:

~~~text
Keyword baseline:
  NDCG@10 = 0.81
  p95 = 90ms

Vector-only ANN:
  NDCG@10 = 0.74
  p95 = 160ms
  recall@20 (vs exact ANN baseline) = 0.91
  metadata filter làm giảm recall ở tenant nhỏ
~~~

Tất cả con số là ví dụ giả định. Vector-only không cải thiện quality và còn tăng latency/cost; quyết định hợp lý là **NO-GO đối với vector-only**. Có thể nghiên cứu lại embedding model, hybrid retrieval hoặc query intent classification, nhưng phải có experiment kế tiếp và tiêu chí go/no-go riêng.

Không để một bản demo chọn lọc thay cho bộ đánh giá đại diện.

### 25.4. Tình huống D — Graph traversal là nhu cầu cốt lõi

Hệ thiết bị có 5 triệu nodes và 40 triệu relationships. Sản phẩm cần phân tích ảnh hưởng lan truyền qua 1–5 hops, trả tập thiết bị bị tác động trong vài giây.

Một mô hình document thuần phải truy vấn nhiều vòng ở Java, trong khi graph engine hiện có xử lý traversal có giới hạn và index phù hợp. Benchmark nên đo theo **fan-out và loại node**, không chỉ tổng số node. Nếu kết quả theo workload thật tốt hơn đáng kể, Neo4j/graph store có thể là **kho chuyên dụng phù hợp**.

Tuy nhiên nếu tổ chức **đã sử dụng Neo4j**, quyết định đúng có thể là mở rộng read model trên Neo4j hiện tại, **không thêm graph vendor thứ hai**. Một vấn đề nghiêm trọng hơn vẫn phải giải quyết: nếu graph bị cập nhật bất đồng bộ từ nguồn thiết bị, việc phân tích ảnh hưởng cần biết “graph as of time/revision nào”.

### 25.5. Cách ghi quyết định cuối cho bốn ca

| Ca | Lựa chọn minh họa | Lý do chính | Revisit trigger |
|---|---|---|---|
| A: telemetry | Giữ Cassandra hiện tại | Đã đạt SLO, TSDB chưa tạo đủ lợi ích | Vi phạm SLO/cost khi mở rộng query |
| B: ticket full-text | Dùng search projection | Quality cải thiện có số đo | Lag/rebuild/TCO vượt budget |
| C: vector-only | Chưa triển khai | Không đạt quality gate | Model/hybrid mới vượt benchmark |
| D: dependency graph | Dùng graph store hiện có | Truy vấn traversal là access pattern rõ | Fan-out/consistency không đạt |

Đây là **bài tập quyết định minh họa**, không phải khuyến nghị mua một sản phẩm cụ thể. Thực tế cần kết quả benchmark, constraints và đội vận hành của dự án.

## 26. Kế hoạch kiểm thử để chứng minh quyết định

### 26.1. Ma trận kiểm thử tích hợp

| Kịch bản | Cách tạo | Điều phải xác minh |
|---|---|---|
| Point lookup nguồn | Đọc entity theo ID đã biết | Trả bản có quyền, revision đúng, p95 đạt |
| Search theo từ khóa | Corpus tiếng Việt có nhãn relevance | NDCG/precision/recall đạt ngưỡng |
| Search filter nhiều tenant | Hai tenant có tài liệu cùng từ khóa | Không có result/snippet của tenant khác |
| Vector ANN exact baseline | Exact KNN trên tập đánh giá | Recall@k, latency và model quality phù hợp |
| Vector filter rất chọn lọc | Tenant nhỏ với 1% documents | Không trả sai ACL, quality đạt |
| Vector model upgrade | Tạo v2 embeddings | Không trộn embedding spaces, rollback được |
| TSDB late events | Device offline rồi gửi dữ liệu quá khứ | Rollup sửa đúng hoặc ghi rõ dữ liệu late bị loại |
| Duplicate telemetry | Gửi lại cùng measurement event | COUNT/AVG không tăng sai nếu dedup là yêu cầu |
| Cassandra hot partition | Một device/tenant gửi phần lớn events | Latency/compaction không làm toàn hệ tắc |
| Graph supernode | Node có degree rất lớn | Có limit, timeout, bounded expansion |
| Graph cycles | Quan hệ có chu trình | Query không lặp vô hạn/đếm sai |
| OLAP replay | Consumer replay một ngày events | Fact aggregates không cộng đôi |
| OLAP late correction | Refund sau tháng đóng sổ | Công thức fact/reversal đúng |
| Search index lag | Ghi nguồn và trì hoãn indexer | API thể hiện freshness đúng |
| Reindex overlap | Backfill rev 10 đến sau CDC rev 11 | Rev 11 thắng; không data regression |
| DELETE replay | Delete rồi nhận UPSERT cũ | Không hồi sinh dữ liệu |
| Multi-target partial failure | Search thành công, vector timeout | Mỗi target checkpoint riêng, replay idempotent |
| Database unavailable | Kho chuyên dụng mất kết nối | Circuit breaker/fallback không làm nguồn chính sập |
| Request cancellation | Client bỏ HTTP request | Không giữ connection/query vô hạn |
| Cost spike | Burst QPS và ingestion | Auto-scaling/throttle, budget alerts hoạt động |
| Shutdown/restart | Process dừng trong lúc xử lý event | Không mất checkpoint, replay được |
| Data deletion | Xóa entity thuộc diện cần xóa | Tất cả projections/indexes được xử lý đúng policy |

### 26.2. Một test về dữ liệu nguồn và projection

~~~text
Given:
  Source Ticket T-108 revision=10, status=OPEN
  Search projection revision=10

When:
  Source commits revision=11, status=CLOSED
  Consumer receives rev 11 and writes search
  Consumer crashes before committing offset
  Broker replays rev 11
  An older rev 10 is delivered late

Then:
  Source remains rev 11, CLOSED
  Search projection remains rev 11
  Replay rev 11 is idempotent
  Stale rev 10 is skipped/rejected
  No duplicate side effects
~~~

Test này kiểm tra **consistency protocol** của một kho dẫn xuất, không chỉ việc Java SDK gọi thành công. Với time-series delta events hoặc aggregate counters, cần thiết kế dedup riêng thay vì dùng last-write-wins một cách tùy tiện.

### 26.3. Test tài nguyên Java và performance

Ví dụ môi trường test có 100 concurrent API requests:

- Các clients/pools được dùng chung, không tạo mỗi request.
- Session/connection/cursor được đóng ở đường success, timeout và exception.
- Query response có limit/page size, không materialize vô hạn.
- Số retries/batch concurrency không vượt budgets.
- HTTP request timeout được phản ánh xuống downstream, không giữ tài nguyên quá lâu.
- Thống kê latency không bị skew bởi bỏ các requests lỗi hoặc coordinated omission.
- Security filter được bật trong mọi benchmark, không chỉ production.

Kiểm thử production-like nên chạy ở staging hoặc môi trường cô lập với quota, ngân sách và dữ liệu không nhạy cảm. Không phá tải cluster production hay xóa index thật để “thử rollback”.

### 26.4. Cách viết báo cáo benchmark trung thực

Một kết quả có giá trị cần chứa:

~~~text
Decision candidate: search-read-model-v2
Query workload: ticket search, 200 QPS, 8M docs
Dataset: synthetic, derived distribution, seed 2026
Environment: node sizes / replicas / zones / settings
Baseline: MongoDB with specified indexes
Candidate: Search store with specified analyzers/index schema
Warm/cold: both tested
Results: latency percentiles, error rate, freshness, relevance
Cost: hardware/managed, network, pipeline, people
Limits: not tested during full AZ outage
Decision: conditional GO, pending failure/ACL tests
~~~

Không công bố “production-ready” nếu chưa chạy fault tests, security tests hoặc cost model. Một benchmark có giới hạn vẫn hữu ích khi những giới hạn được ghi rõ.

## 27. Bài tập thực hành kèm đáp án định hướng

### Bài tập 1 — “Cần kho tìm kiếm vì SQL chậm”

API tìm đơn theo `orderId` mất p95 1.200 ms, bảng chưa có index theo `orderId`. Có nên triển khai search engine?

**Đáp án:** Chưa. Query theo khóa định danh nên kiểm tra index/query plan, partitioning, mạng và N+1 trước. Chỉ cân nhắc search engine khi có nhu cầu full-text/relevance/facets hoặc một gap đo được mà baseline đúng cách vẫn không đạt.

### Bài tập 2 — SLO đã đạt nhưng phương án mới nhanh hơn

Baseline MongoDB p95 90 ms, SLO 250 ms. Search store mới p95 45 ms nhưng tăng TCO 2,5 lần và cần một đội trực. Cần GO ngay không?

**Đáp án:** Không mặc định. Nếu không có quality/feature/scale gap khác, mức cải thiện 45 ms có thể chưa bù chi phí/độ phức tạp. Ghi no-go và revisit trigger.

### Bài tập 3 — Mỗi thiết bị một series hay mỗi request một series?

Telemetry pipeline đưa `requestId` vào tags của mỗi point. Điều gì có thể xảy ra?

**Đáp án:** Cardinality số series tăng gần số request, gây áp lực metadata/index/RAM. Chỉ dùng dimension/tags có tính ổn định phù hợp query; giữ request ID ở field/event metadata nếu cần audit/dedup.

### Bài tập 4 — Read lag là lỗi hay đặc tính?

Ticket được ghi MongoDB revision 7, search query sau 100 ms vẫn trả revision 6. Đội sản phẩm chấp nhận freshness ≤ 10 giây. Có phải vi phạm SLO?

**Đáp án:** Chưa chắc. Đây có thể nằm trong lag budget; phải đo p99 source→search visibility theo hợp đồng. Với thao tác ảnh hưởng nghiệp vụ, dùng source revision/authoritative read chứ không dựa vào search.

### Bài tập 5 — Bộ đánh giá vector

Vector store có latency 30 ms, nhưng recall@20 chỉ 0,60 khi metadata filter theo tenant. Có được chọn vì nhanh?

**Đáp án:** Không nếu recall là hard gate cao hơn. Tối ưu filter/index, ANN parameters hoặc hybrid retrieval rồi benchmark lại. Nếu quality không đạt, NO-GO.

### Bài tập 6 — Đổi embedding model

Bạn đổi model từ v1 sang v2 nhưng giữ nguyên vectors cũ và dùng query embedding mới. Rủi ro?

**Đáp án:** Hai embedding spaces không nhất thiết tương thích. Cần re-embed corpus, dựng index v2, kiểm thử quality, cutover và rollback, lưu model/schema version.

### Bài tập 7 — Graph supernode

Truy vấn Cypher 5 hops từ một node có 500 nghìn neighbors timeout. Có chắc phải đổi graph vendor?

**Đáp án:** Không. Trước tiên xem query semantics, hướng cạnh, index, degree distribution, bound traversal, filter và fan-out. Nếu workload vẫn không đạt sau tối ưu hợp lý mới so ứng viên khác.

### Bài tập 8 — OLAP cộng đôi doanh thu

Event thanh toán được gửi hai lần vì consumer chết sau commit. Warehouse có hai fact rows giống nhau. Làm sao sửa?

**Đáp án:** Chọn identity/revision cho fact hoặc event ID dedup, thiết kế upsert/reversal theo nghiệp vụ và reconcile nguồn. Đừng chỉ trừ một bản ghi thủ công mà không sửa replay protocol.

### Bài tập 9 — Backfill đến sau live update

Backfill ghi revision 10 vào search sau khi CDC đã ghi revision 11. Điều kiện cần?

**Đáp án:** Source-version/OCC guard chung giữa backfill và live consumer. Nếu không, index đi lùi; không thể giải quyết chỉ bằng refresh.

### Bài tập 10 — Fallback sang nguồn chính

Search cluster bị lỗi; toàn bộ 1.000 QPS search chuyển thành MongoDB `Scan`. Điều gì có thể xảy ra?

**Đáp án:** Cascading failure làm nguồn có thẩm quyền nghẽn. Fallback phải là truy vấn tương đương, được index và có capacity/rate limit; nếu không, trả degraded/unavailable có kiểm soát.

### Bài tập 11 — Data residency

Một vector service được thử ở Region nước ngoài và yêu cầu nhập tài liệu khách hàng thật. Có thể GO chỉ vì chất lượng cao?

**Đáp án:** Không. Data residency, quyền riêng tư, mã hóa, cách lưu embeddings và retention là hard gates. Phải dùng tập test phù hợp chính sách và xác minh nền tảng trước.

### Bài tập 12 — Không thể rebuild projection

Search index mới truy vấn rất nhanh nhưng hệ chỉ giữ event log 7 ngày, trong khi rebuild corpus mất 12 ngày; không có snapshot nguồn đầy đủ. Hệ đã sẵn sàng production chưa?

**Đáp án:** Chưa nếu không có đường rebuild/reconciliation bảo đảm dữ liệu đầy đủ. Cần kéo dài retention/log, tạo snapshot/canonical rebuild hoặc rút ngắn RTO bằng kiến trúc khác.

### Bài tập 13 — Đọc báo cáo “as of”

Warehouse batch cập nhật mỗi 30 phút; UI hiển thị doanh thu như dữ liệu realtime. Sai ở đâu?

**Đáp án:** Consistency contract bị che giấu. Trả metadata `asOf`/refresh watermark hoặc đọc authoritative source cho tác vụ bắt buộc realtime, đồng thời có kỳ vọng UI rõ.

### Bài tập 14 — Weighted score và hard gate

Kho A đạt 4,8/5 tổng điểm nhưng không hỗ trợ yêu cầu xóa dữ liệu theo policy; kho B đạt 4,1/5 và đáp ứng tất cả hard gates. Chọn gì?

**Đáp án:** Loại hoặc sửa phương án A trước khi so điểm. Không để trọng số thấp của security/compliance cho phép vượt qua ràng buộc bắt buộc.

### Bài tập 15 — Đánh giá chi phí reindex

Kho search dùng 1 TB storage; khi đổi mapping cần có cả v1 và v2 trong 3 ngày. Bảng cost chỉ tính 1 TB. Thiếu gì?

**Đáp án:** Footprint tạm thời của hai indexes/replicas, reindex I/O/compute, network, backup, cluster headroom, monitoring và thời gian vận hành. TCO không thể chỉ tính steady-state storage.

### Bài tập 16 — Khi nào có thể bỏ kho đã triển khai?

Một ứng dụng còn 1 QPS truy vấn graph, dữ liệu chỉ 20 nghìn nodes và câu hỏi luôn là adjacency 1 hop. Có nên giữ cluster riêng vô hạn?

**Đáp án:** Cần đánh giá lại baseline ở kho hiện có, tổng chi phí và migration risk. Nếu quyền/truy vấn vẫn đạt sau chuyển, có thể lập phương án retire kho chuyên dụng; không giữ chỉ vì chi phí sunk đã bỏ ra.

## 28. Checklist ra quyết định trước khi thêm kho chuyên dụng

1. **Access pattern:** Đã có ít nhất một query cụ thể gồm input, filter, sort, output, cardinality và người sử dụng?
2. **SLO:** p95/p99, QPS, error rate, freshness, quality và retention được viết thành ngưỡng đo được?
3. **Nguồn:** Đã xác định authoritative entity/field và consistency contract giữa source với read projection?
4. **Baseline:** Có benchmark sau khi tối ưu hợp lý index/key/query hiện tại, không chỉ scan tệ?
5. **Data distribution:** Dataset test có size, skew, hot keys, cardinality, late events và tenant profiles đại diện?
6. **Benchmark fairness:** Các ứng viên dùng hạ tầng/budget và phương pháp đo có thể so sánh, có warm/cold và mixed workload?
7. **Quality:** Search/vector có labeled corpus, recall/NDCG; graph có depth/fan-out; analytical có kiểm tra aggregate correctness?
8. **Hard gates:** Security/ACL, correctness, data residency, availability, restore/rebuild và budget đã đạt?
9. **Consistency:** Eventual/NRT/read-your-writes khác nhau được bộc lộ trong API và UX, không che lag?
10. **Versions:** Event có revision, ID cố định, dedup/replay protocol; backfill không ghi ngược live updates?
11. **Data deletion:** Có thiết kế xóa trên source, cache, search, vector, analytics và archives theo policy?
12. **Java SDK:** Driver/client lifecycle, pooling, limits, timeouts, retries và cursor/stream management đúng?
13. **TCO:** Đã tính compute, storage, network, ingest, write amplification, reindex, backup, license và on-call?
14. **Capacity:** Đã thử burst, hot partitions, supernodes, high-cardinality series và hệ quá tải?
15. **Recovery:** Có runbook DR, RTO/RPO, checkpoint, restore/reindex và fault injection?
16. **Migration:** Có snapshot watermark, backfill, CDC catch-up, shadow/canary, cutover và rollback window?
17. **Metrics:** Có đo ingestion lag, projection freshness, query quality/latency, error/throttle rate và cost?
18. **Ownership:** Ai chịu trách nhiệm schema, backup, security, upgrades, trực sự cố và dọn tài nguyên?
19. **No-go:** Có điều kiện loại phương án rõ ràng; không biến điểm weighted thành cách bỏ qua hard gates?
20. **Revisit:** Đã ghi mốc QPS/tài liệu/chi phí/chất lượng để xem xét lại sau 3–6 tháng?

## 29. Các nguồn tài liệu chính thức nên kiểm tra khi triển khai

Tính năng, quota, SDK và khả năng của từng sản phẩm thay đổi theo phiên bản, edition, loại triển khai và vùng dịch vụ. Khi quyết định một giải pháp thật, hãy đối chiếu tài liệu của **phiên bản đang dùng**:

- [MongoDB Manual — Indexes](https://www.mongodb.com/docs/manual/indexes/) — baseline index/query design và hạn chế của phương án document.
- [Redis Documentation](https://redis.io/docs/latest/) — data structures, persistence, memory/caching trade-offs.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — mô hình partition/query, consistency, retention và vận hành.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — traversal/query plans và mô hình graph.
- [Elasticsearch Reference](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html) — search relevance, mappings, refresh, reindex và aliases.
- [OpenSearch Documentation](https://docs.opensearch.org/) — API search/vector, query DSL, indexing và vận hành theo phiên bản.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/) — SQL/index/`EXPLAIN` cho baseline relational.
- [Timescale Documentation](https://docs.timescale.com/) — time-series hypertable/aggregation/retention theo sản phẩm.
- [ClickHouse Documentation](https://clickhouse.com/docs) — mô hình analytical/columnar, ingestion và query processing.

**Không dùng việc một trang giới thiệu công nghệ có tính năng X làm bằng chứng đạt SLO Y.** Tài liệu chính thức dùng để biết cơ chế và giới hạn; quyết định vẫn cần benchmark, security review và workload của ứng dụng.

## 30. Kết luận: công nghệ đúng là công nghệ giải quyết được nhu cầu đã đo

Chọn kho chuyên dụng không bắt đầu bằng “nên dùng công nghệ nào” mà bắt đầu bằng:

~~~text
1. Người dùng cần trả lời câu hỏi nào?
2. Hình dạng truy vấn và dữ liệu thật là gì?
3. Kho hiện tại đã được dùng đúng cách chưa?
4. SLO/quality nào chưa đạt, bằng số đo nào?
5. Ứng viên có giải quyết được gap đó trong cùng ngân sách/rủi ro?
6. Ai sở hữu dữ liệu, version, replay, deletion và khôi phục?
7. Chúng ta có thể rollout, quan sát, rollback và retire không?
~~~

Time-series store phù hợp khi time-range/rollup/retention là đường đọc được đo và trở thành nút thắt. Search/vector stores phù hợp khi relevance/semantic retrieval vượt khả năng hoặc SLO của đường đọc hiện có. Graph store phù hợp khi multi-hop traversal, path và quan hệ thực sự là lõi truy vấn. Analytical/columnar store phù hợp với aggregate scan nhiều chiều trên dữ liệu lớn. Nhưng **không cần thêm kho** nếu MongoDB, Redis, Cassandra, Neo4j hoặc một giải pháp hiện hữu đã đáp ứng nhu cầu đủ tốt.

Khi lựa chọn phải thêm kho, hãy xem nó là một **read model với hợp đồng riêng**: key/schema, consistency, freshness, cost, IAM, version/replay, tests và vòng đời rebuild. Mục tiêu của thiết kế NoSQL trong Java không phải sở hữu càng nhiều cơ sở dữ liệu càng tốt, mà là cung cấp **đúng dữ liệu, đúng quyền, đúng thời điểm và đúng ngân sách** cho những truy vấn quan trọng.
