# Ước lượng số span mỗi giây, kích thước span và dung lượng theo retention

## Mục tiêu và bối cảnh

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý span trong pipeline rồi ghi vào storage để người vận hành tìm kiếm và phân tích. Khi thiết kế một backend Jaeger, ba câu hỏi ảnh hưởng trực tiếp đến hiệu năng và chi phí là:

1. Hệ thống gửi bao nhiêu span mỗi giây ở giờ bình thường và giờ cao điểm?
2. Mỗi span chiếm bao nhiêu dung lượng sau khi được lưu và lập chỉ mục?
3. Cần giữ dữ liệu trong bao lâu trước khi xóa theo retention policy?

Ước lượng thiếu sẽ khiến storage nhanh đầy, write queue tăng, query chậm hoặc dữ liệu cũ bị xóa sớm. Ước lượng quá cao làm tăng chi phí node, disk, replica và vận hành. Vì vậy, capacity plan cần dựa trên traffic thực tế, sampling, kích thước span đo được, replication và khoảng trống dành cho tăng trưởng.

Bài học này thuộc chương **Hiệu năng và mở rộng** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là tính span rate từ request/trace volume, đo kích thước span ở tầng lưu trữ, ước lượng primary storage theo retention, tính thêm replica và headroom, sau đó đối chiếu dự báo với metrics của Jaeger và storage backend.

## Phân biệt trace, span và tốc độ ingest

Một trace mô tả đường đi của một request hoặc công việc qua nhiều thành phần. Trace gồm một hoặc nhiều span; mỗi span mô tả một operation có thời gian bắt đầu/kết thúc, quan hệ cha-con hoặc link, status, attributes và events.

Các đại lượng cần phân biệt:

| Đại lượng | Ý nghĩa | Đơn vị |
|---|---|---|
| Request rate | Số request nghiệp vụ đến ứng dụng mỗi giây | request/s |
| Trace rate | Số trace được tạo hoặc được sampling gửi đi mỗi giây | trace/s |
| Spans per trace | Số span trung bình trong một trace | span/trace |
| Span rate | Số span Jaeger nhận mỗi giây | span/s |
| Ingest byte rate | Số byte telemetry Jaeger nhận mỗi giây | byte/s hoặc MiB/s |
| Stored byte rate | Số byte storage tăng mỗi giây sau index/encoding | byte/s hoặc MiB/s |

Không thể lấy request/s làm span/s nếu chưa biết mỗi request tạo bao nhiêu span và sampling giữ lại bao nhiêu trace. Một request có thể tạo span ở API gateway, service, database, cache và message broker; một trace bất đồng bộ còn có thể chứa span của consumer chạy sau đó.

## Ước lượng span mỗi giây

### Công thức cơ bản

Nếu một nhóm service nhận `R` request/giây, mỗi request tạo trung bình `S` span và tỷ lệ trace được lấy mẫu là `P`, ước lượng span được gửi đến Jaeger là:

\[
SpanRate \approx R \times S \times P
\]

Trong đó `P` được biểu diễn dưới dạng số từ 0 đến 1. Ví dụ sampling 25% thì `P = 0.25`.

Ví dụ: một service xử lý 2.000 request/s, mỗi request tạo trung bình 6 span, head sampling giữ 25% trace:

\[
2{,}000 \times 6 \times 0.25 = 3{,}000\;spans/s
\]

Ước lượng này chỉ đúng khi số span trung bình và tỷ lệ sampling đại diện cho traffic đang đo. Với nhiều service, cần cộng đóng góp của từng nhóm request hoặc đo trực tiếp số span mà Jaeger nhận.

### Cộng theo service và loại workload

Trong một hệ thống thực tế, API request, scheduled job, Kafka consumer và background worker có thể có số span/request khác nhau. Có thể lập bảng riêng:

| Workload | Request/job mỗi giây | Span trung bình mỗi request/job | Sampling | Span/s ước lượng |
|---|---:|---:|---:|---:|
| API gateway | 2.000 | 2 | 25% | 1.000 |
| Checkout service | 1.000 | 5 | 25% | 1.250 |
| Payment service | 300 | 4 | 50% | 600 |
| Kafka consumer | 500 message/s | 3 span/message | 50% | 750 |
| **Tổng** | | | | **3.600 span/s** |

Không cộng request rate giữa các service nếu chúng cùng xử lý một request phân tán rồi lại nhân spans-per-trace; cách đó có thể đếm trùng. Hãy chọn một trong hai cách:

- Tính từ root request/trace rate nhân với số span trung bình trên toàn trace.
- Tính từng nguồn span/service độc lập rồi cộng lại, bảo đảm không tính trùng các span đã được tính ở nhóm khác.

Với Kafka, consumer span có thể phát sinh sau khi producer request kết thúc. Hãy tính message processing như một workload riêng hoặc dùng metric receiver accepted spans để bao gồm đầy đủ lượng dữ liệu thực tế.

### Ảnh hưởng của sampling

Sampling quyết định trace nào được gửi đến backend. Head sampling ở SDK thường đưa ra quyết định sớm, trước khi toàn bộ trace hoàn tất. Tail sampling ở Collector/gateway cần nhận các span trước khi quyết định giữ hay loại trace.

Hai trường hợp có ảnh hưởng khác nhau:

| Vị trí sampling | Tải trước sampler | Tải ghi Jaeger storage |
|---|---|---|
| Head sampling ở SDK | Chỉ các span của trace được chọn đi tiếp | Gần bằng lượng span đã sampled và gửi đến Jaeger. |
| Tail sampling ở Collector/gateway | Collector phải nhận và giữ các span ứng viên để ra quyết định | Storage chỉ nhận trace được giữ lại sau sampler. |

Nếu tính capacity cho Jaeger storage, dùng span rate sau sampling và trước storage exporter. Nếu tính CPU, memory, network và queue cho Collector tail-sampling, phải dùng rate trước quyết định tail sampling. Không dùng tỷ lệ cuối cùng để sizing buffer của tail sampler vì các span bị loại vẫn tiêu thụ tài nguyên ở tầng trước đó.

Tỷ lệ sampling có thể thay đổi theo service, environment, error rate hoặc latency. Với tail sampling giữ 100% trace lỗi nhưng chỉ 5% trace thành công, `P` là tỷ lệ tổng hợp theo phân bố thực tế, không phải một hằng số áp dụng cho mọi trace.

### Dùng metric thực tế để kiểm tra dự báo

Jaeger v2 dựa trên OpenTelemetry Collector. Internal telemetry thường có các metric receiver accepted/refused spans. Tên metric và suffix có thể thay đổi theo phiên bản Collector và Prometheus exporter, vì vậy hãy kiểm tra endpoint metrics của deployment trước khi viết query cố định.

Nếu counter được expose là `otelcol_receiver_accepted_spans`, span rate trong 5 phút có thể ước lượng bằng:

```promql
sum(rate(otelcol_receiver_accepted_spans[5m]))
```

Để xem theo receiver hoặc instance, giữ các label phù hợp:

```promql
sum by (receiver) (rate(otelcol_receiver_accepted_spans[5m]))
```

Counter tích lũy nên dùng `rate()` hoặc `increase()`, không lấy giá trị counter hiện tại làm span/s. Khi có nhiều replica, không chỉ xem tổng; cần tìm Pod có traffic lệch hoặc refused spans tăng.

Có thể đối chiếu thêm:

- Receiver accepted/refused spans để biết lượng đến và lượng bị từ chối.
- Processor accepted/dropped spans nếu processor phát các metric tương ứng.
- Exporter sent/failed spans để biết lượng chuyển đến storage.
- Exporter queue size/capacity để nhận ra backend drain không kịp.
- Network ingress bytes nếu cần tính tốc độ byte OTLP.

Accepted spans và stored spans không nhất thiết bằng nhau trong cùng một cửa sổ vì batching, retry, sampling, processor drop và độ trễ ghi. Hãy so sánh theo khoảng thời gian đủ dài và điều tra chênh lệch thay vì kỳ vọng các counter luôn khớp tức thời.

## Đo kích thước span

### Kích thước payload OTLP không bằng dung lượng storage

Một span có thể chứa:

- Trace ID, span ID, parent span ID, timestamps, name và kind.
- Status và status description.
- Resource attributes như `service.name`, environment, host và container.
- Span attributes như HTTP method, route, status code, database operation hoặc messaging destination.
- Events, exception attributes và stack trace.
- Links đến span/trace khác.
- Instrumentation scope và metadata của resource.

Kích thước protobuf/OTLP trên đường truyền không bằng dung lượng được lưu trong Elasticsearch/OpenSearch. Storage còn có document structure, inverted index, doc values, metadata, segment và overhead theo mapping. Compression có thể làm dung lượng trên disk thấp hơn một số biểu diễn trung gian, trong khi index có thể làm kích thước lớn hơn payload gốc.

Do đó, capacity plan nên dùng **bytes per span ở tầng storage** nếu mục tiêu là sizing storage. Payload bytes per span vẫn hữu ích cho network và Collector memory, nhưng phải có hệ số chuyển đổi được đo riêng.

### Đo bằng index statistics

Với Elasticsearch/OpenSearch, có thể lấy primary store size và document count của các index Jaeger:

```bash
curl --fail --silent --show-error \
  --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/indices/jaeger-*?v&h=index,docs.count,pri.store.size,store.size"
```

`pri.store.size` là dung lượng primary shards; `store.size` bao gồm primary và replica shards. Để ước lượng bytes/span ở primary storage:

\[
AvgPrimaryBytesPerSpan \approx \frac{PrimaryStoreBytes}{PrimaryDocumentCount}
\]

Ví dụ một tập index có 120 triệu documents và `pri.store.size` là 180 GiB:

\[
\frac{180 \times 1024^3}{120{,}000{,}000} \approx 1{,}611\;bytes/span
\]

Giá trị trung bình khoảng 1,57 KiB/span. Dùng index đã ổn định, không bao gồm index mới đang ingest dở hoặc index có loại dữ liệu khác nếu chúng không đại diện cho workload cần sizing.

### Đo qua chênh lệch theo thời gian

Đo một lần có thể bị lệch do segment merge, replica recovery, retention deletion hoặc dữ liệu cũ có cấu trúc khác. Cách tốt hơn là lấy hai snapshot cách nhau một khoảng thời gian đủ dài:

\[
AvgBytesPerSpan \approx \frac{\Delta PrimaryStoreBytes}{\Delta PrimaryDocuments}
\]

Ví dụ trong 24 giờ:

- Primary store tăng thêm 75 GiB.
- Primary documents tăng thêm 50 triệu span.

Kích thước trung bình tăng thêm:

\[
\frac{75 \times 1024^3}{50{,}000{,}000} \approx 1{,}611\;bytes/span
\]

Nếu trong khoảng đo có retention xóa index cũ, replica recovery hoặc force merge, chênh lệch store size không còn phản ánh riêng lượng dữ liệu mới. Chọn cửa sổ đo không có lifecycle event lớn hoặc điều chỉnh số liệu theo các sự kiện đó.

### Đo kích thước OTLP để sizing network

Để ước lượng network và buffer trước storage, đo bytes nhận tại receiver hoặc tại proxy/gateway ở cùng cửa sổ:

\[
AvgOTLPBytesPerSpan \approx \frac{ReceivedOTLPBytes}{AcceptedSpans}
\]

Giá trị này phụ thuộc batch size, protobuf encoding, compression và overhead HTTP/gRPC. Nếu proxy đo compressed bytes còn receiver metric đếm span, phải ghi rõ phép đo đang dùng compressed hay uncompressed bytes. Không dùng `AvgOTLPBytesPerSpan` thay cho `AvgPrimaryBytesPerSpan` khi tính disk.

## Các yếu tố làm span lớn hơn

| Yếu tố | Ảnh hưởng | Cách kiểm soát |
|---|---|---|
| Nhiều span attributes | Tăng document size và index work | Chỉ giữ thuộc tính hỗ trợ điều tra hoặc phân tích. |
| High-cardinality values | Tăng index size và chi phí query | Tránh user ID, request ID hoặc giá trị động làm tag tìm kiếm rộng rãi. |
| Exception stack trace | Một span lỗi có thể lớn hơn nhiều span bình thường | Giữ exception cần thiết, giới hạn độ dài và tránh ghi payload nhạy cảm. |
| Events và links | Tăng số trường trong span | Chỉ phát events/links có giá trị chẩn đoán. |
| Resource attributes lặp lại | Có thể tăng payload hoặc index tùy storage model | Đặt resource attributes hợp lý và tránh metadata thừa. |
| Tên operation động | Làm tăng cardinality và kích thước index | Dùng route template như `/orders/{id}` thay cho URL chứa ID. |
| SQL/HTTP payload | Tăng kích thước và nguy cơ lộ dữ liệu | Không ghi body hoặc câu lệnh chứa dữ liệu nhạy cảm nếu không cần. |

Không tối ưu kích thước bằng cách xóa tất cả attributes. Cần giữ các trường giúp xác định service, operation, status, dependency và lỗi. Mục tiêu là giảm metadata trùng lặp/không có giá trị, không làm trace mất ý nghĩa điều tra.

## Công thức ước lượng primary storage theo retention

Khi đã có span rate và average primary bytes per span, dung lượng primary thô có thể ước lượng:

\[
PrimaryStorageBytes \approx SpanRate \times AvgPrimaryBytesPerSpan \times 86{,}400 \times RetentionDays
\]

Trong đó:

- `SpanRate`: span được lưu mỗi giây sau sampling và processor filtering.
- `AvgPrimaryBytesPerSpan`: dung lượng trung bình của một span ở primary storage, đã phản ánh index overhead nếu đo từ backend.
- `86,400`: số giây trong một ngày.
- `RetentionDays`: số ngày cần giữ dữ liệu có thể truy vấn.

Nếu dùng bytes/span lấy trực tiếp từ `pri.store.size / docs.count`, không nhân thêm hệ số index overhead lần nữa vì số đo đã bao gồm overhead quan sát được trong primary index. Nếu chỉ dùng kích thước OTLP payload, cần đo thêm hệ số storage amplification:

\[
StorageAmplification = \frac{PrimaryBytesStored}{OTLPBytesReceived}
\]

Khi đó:

\[
PrimaryStorageBytes \approx OTLPBytesPerSecond \times 86{,}400 \times RetentionDays \times StorageAmplification
\]

Hai cách là hai đường ước lượng thay thế nhau. Không áp dụng amplification vào số bytes/span đã đo ở primary storage vì sẽ tính overhead hai lần.

## Tính replica và headroom

Primary storage chỉ là lượng dữ liệu logic trước khi nhân replica. Nếu mỗi primary shard có `r` replica, ước lượng dung lượng shard trên cluster:

\[
ClusterStoreBytes \approx PrimaryStorageBytes \times (1 + r)
\]

Sau đó cộng headroom cho ingest tăng, segment merge, shard relocation, index rollover và khoảng trống cần thiết để backend vận hành an toàn:

\[
ProvisionedBytes \approx ClusterStoreBytes \times (1 + HeadroomFraction)
\]

Ví dụ `r = 1` và headroom 30% thì nhân primary storage với `2 × 1.3 = 2.6`. Đây là ước lượng dung lượng dữ liệu; khi quy đổi thành raw disk cần xét thêm filesystem reserve, disk watermark, node imbalance và chính sách vận hành của cluster. Không đặt kế hoạch để disk thường xuyên chạm high/flood-stage watermark.

Replica giúp chịu lỗi node và tăng khả năng đọc, nhưng không thay thế backup/snapshot. Nếu cần khôi phục sau xóa nhầm, lỗi vận hành hoặc sự cố toàn cluster, phải có backup/restore được kiểm chứng.

## Ví dụ capacity planning hoàn chỉnh

Giả sử một Jaeger production có số liệu đo được:

| Tham số | Giá trị |
|---|---:|
| Span rate sau sampling | 5.000 span/s |
| Primary stored size trung bình | 1,5 KiB/span (1.536 bytes) |
| Retention | 7 ngày |
| Replica | 1 |
| Headroom | 30% |

Primary storage:

\[
5{,}000 \times 1{,}536 \times 86{,}400 \times 7
= 4{,}644{,}864{,}000{,}000\;bytes
\]

Tương đương khoảng 4,64 TB thập phân (xấp xỉ 4,22 TiB) primary data.

Tính một replica:

\[
4.644864\;TB \times (1 + 1) = 9.289728\;TB
\]

Cộng 30% headroom:

\[
9.289728\;TB \times 1.3 \approx 12.08\;TB
\]

Cluster cần khoảng 12,1 TB dung lượng lưu trữ dữ liệu theo giả định trên, trước khi cộng các reserve riêng của filesystem/cluster và backup snapshots. Khi phân bổ node, phải bảo đảm mỗi node còn khoảng trống dưới watermark và shard được phân bố cân bằng; tổng disk toàn cluster đủ không có nghĩa một node riêng lẻ không thể đầy.

### Kịch bản traffic tăng gấp đôi

Nếu span rate tăng từ 5.000 lên 10.000 span/s mà kích thước span và retention không đổi, primary storage và cluster storage tăng gần tuyến tính gấp đôi. Với cùng replica/headroom:

\[
12.08\;TB \times 2 \approx 24.16\;TB
\]

Nếu sampling giảm từ 100% xuống 50% và traffic không đổi, storage có thể giảm gần một nửa, nhưng chỉ khi sampling diễn ra trước Jaeger storage. Với tail sampling, Collector vẫn phải nhận và giữ lượng span ứng viên lớn hơn trước khi loại trace; không được giảm sizing của Collector theo cùng tỷ lệ nếu chưa đo pre-sampling load.

## Tính span rate từ cửa sổ thời gian

Traffic không ổn định trong ngày. Dùng average 24 giờ có thể đánh giá thấp peak ingest và queue capacity. Nên tính tối thiểu:

- Average span/s trong ngày.
- P95/P99 span/s theo cửa sổ 1 phút hoặc 5 phút.
- Peak span/s trong đợt traffic lớn.
- Burst duration và thời gian backend cần để drain backlog sau burst.

Nếu một counter accepted spans tăng thêm 15 triệu trong 5 phút:

\[
SpanRate = \frac{15{,}000{,}000}{300} = 50{,}000\;spans/s
\]

Đây là average của cửa sổ 5 phút. Một burst 10 giây có thể cao hơn nhiều; dùng histogram/recording rule hoặc scrape interval phù hợp để quan sát ngắn hạn.

Để storage sizing theo retention, dùng trung bình có trọng số theo thời gian hoặc tổng span thực tế mỗi ngày. Để sizing CPU, network, receiver và queue, cần xét peak và burst chứ không chỉ average.

## Retention và vòng đời dữ liệu

Retention là thời gian dữ liệu cần còn truy vấn được. Nó không nhất thiết bằng thời gian trace duration. Một trace có thể hoàn tất trong vài giây nhưng được lưu nhiều ngày để điều tra sự cố. Storage backend thường quản lý vòng đời bằng cơ chế riêng:

- Elasticsearch dùng Index Lifecycle Management (ILM) hoặc policy tương đương.
- OpenSearch dùng Index State Management (ISM).
- Cassandra có TTL ở mức schema/table hoặc cơ chế xóa theo thời gian tùy cấu hình storage.
- Backend khác có cơ chế expiration/retention riêng.

Với Elasticsearch/OpenSearch, xác định đúng index pattern do Jaeger tạo trước khi áp dụng rollover/delete policy. Không áp dụng wildcard rộng có thể xóa index của service khác hoặc môi trường khác. Sau khi cấu hình, xác minh policy thực sự gắn vào index mới và index cũ.

### Retention khác nhau theo môi trường

| Môi trường | Retention tham khảo | Mục đích |
|---|---|---|
| Local/dev | Vài giờ đến vài ngày | Học tập và debug ngắn hạn. |
| Test/staging | Vài ngày đến một tuần | Điều tra test, regression và lỗi tích hợp. |
| Production | Theo SLO, incident response và chính sách tổ chức | Hỗ trợ điều tra sự cố, audit vận hành và yêu cầu lưu giữ. |

Đây chỉ là ví dụ để bắt đầu thảo luận. Retention production phải dựa trên nhu cầu điều tra, yêu cầu pháp lý/tuân thủ, ngân sách và rủi ro dữ liệu nhạy cảm.

### Tính retention theo chi phí

Nếu storage budget đã cố định, có thể ước lượng số ngày giữ:

\[
RetentionDays \approx \frac{AvailablePrimaryBytes}{SpanRate \times AvgPrimaryBytesPerSpan \times 86{,}400}
\]

Nếu budget là cluster capacity có replica và headroom, cần chia cho `(1 + replicas) × (1 + headroom)` trước khi tính retention primary. Đảm bảo `AvailablePrimaryBytes` là phần dung lượng dành riêng cho primary data, không phải toàn bộ raw disk đã gồm reserve cho hệ điều hành và watermark.

Không điều chỉnh retention chỉ dựa trên dự báo lý thuyết. So sánh với index growth thực tế, lifecycle deletion lag và disk usage theo node. Nếu policy xóa bị lỗi, dung lượng vẫn tăng dù retention đã khai báo đúng.

## Sizing storage khác với sizing buffer

Storage retention giữ dữ liệu nhiều ngày; exporter queue và Kafka buffer thường chỉ hấp thụ burst hoặc outage trong một khoảng ngắn. Không dùng retention days để tính queue memory.

Một ước lượng queue đơn giản:

\[
QueueBytes \approx IncomingBytesPerSecond \times BufferDurationSeconds
\]

Ví dụ OTLP ingest 8 MiB/s và muốn buffer 30 giây:

\[
8 \times 30 = 240\;MiB
\]

Đây là dung lượng payload lý tưởng, chưa tính overhead của queue, object allocation, retry và batch in-flight. Nếu dùng Kafka, capacity còn phụ thuộc replication factor, segment/index overhead, retention của topic và số partition. Kafka buffer không thay thế storage retention của Jaeger; sau khi consumer ghi thành công, dữ liệu vẫn cần được lưu trong Jaeger backend theo retention riêng.

## Dự báo tăng trưởng và kiểm tra định kỳ

Capacity plan cần được cập nhật khi có thay đổi:

- Traffic request hoặc message throughput tăng.
- Thêm service, instrumentation hoặc span events.
- Thay đổi head/tail sampling.
- Bật thêm attributes, exception stack trace hoặc links.
- Thay đổi storage backend, mapping, shard layout hoặc replica count.
- Kéo dài retention hoặc thêm môi trường vào cùng cluster.

Theo dõi hàng tuần hoặc theo chu kỳ vận hành:

1. Span rate average/P95/P99 và accepted/refused rate.
2. Primary store growth/day theo index prefix và môi trường.
3. Average primary bytes/span trên cửa sổ nhiều ngày.
4. Disk usage theo từng node, không chỉ tổng cluster.
5. Replica allocation, shard relocation và index lifecycle status.
6. Exporter queue size, send failures và storage write latency.
7. Query latency và chi phí truy vấn theo lookback window.
8. Dự báo ngày chạm watermark nếu không thay đổi capacity/retention.

Nếu bytes/span tăng nhưng span rate không đổi, xem lại attributes/events và mapping. Nếu span rate tăng nhưng stored bytes/span ổn định, capacity tăng gần tuyến tính theo ingest. Nếu disk tăng nhanh hơn dự báo, kiểm tra replica, index overhead, retention job và dữ liệu ghi nhầm môi trường.

## Runbook khi dung lượng tăng nhanh hơn dự kiến

1. Kiểm tra span/s và accepted spans có tăng so với baseline không.
2. Xác định thay đổi sampling, instrumentation hoặc service mới.
3. Đọc `pri.store.size`, `store.size` và `docs.count` theo index prefix.
4. Tính lại primary bytes/span từ chênh lệch hai snapshot.
5. Kiểm tra replica count, shard relocation và node disk distribution.
6. Xác nhận ILM/ISM/TTL policy đang áp dụng và deletion/rollover không bị lỗi.
7. Kiểm tra high-cardinality attributes, events và exception payload lớn.
8. Ước lượng ngày chạm watermark với tốc độ tăng hiện tại.
9. Chọn hành động: mở rộng storage, giảm sampling có kiểm soát, giảm metadata không cần thiết hoặc điều chỉnh retention theo chính sách.
10. Sau thay đổi, đo lại span rate, bytes/span, query latency và disk growth để xác nhận dự báo mới.

Không xóa index thủ công để giải phóng disk trước khi xác định index thuộc môi trường nào, có nằm trong retention không và có cần cho incident đang điều tra không. Dùng lifecycle policy có kiểm soát, trừ khi runbook sự cố đã phê duyệt hành động khác.

## Checklist capacity planning

- [ ] Span rate được đo sau sampling tại đúng điểm trước storage exporter.
- [ ] Đã tính peak/P95/P99, không chỉ dùng average cả ngày.
- [ ] Đã tính riêng workload API, background job và messaging mà không đếm trùng.
- [ ] Đã phân biệt pre-tail-sampling load với post-sampling storage rate.
- [ ] Average bytes/span lấy từ primary store size và document count hoặc phép đo tương đương.
- [ ] OTLP payload bytes/span không bị dùng nhầm làm stored bytes/span.
- [ ] Đã tính retention days và tăng trưởng theo thời gian.
- [ ] Đã cộng replica, headroom và reserve theo disk watermark.
- [ ] Không nhân index amplification hai lần nếu số đo đã lấy từ primary index.
- [ ] ILM/ISM/TTL policy áp dụng đúng index pattern và đã kiểm tra hoạt động.
- [ ] Queue/Kafka buffer được sizing riêng với storage retention.
- [ ] Đã theo dõi bytes/span, disk growth/day và ngày dự báo chạm watermark.
- [ ] Đã có kế hoạch mở rộng và runbook khi storage tăng nhanh.

## Ghi nhớ

Storage của Jaeger phụ thuộc vào số span được giữ mỗi giây, kích thước thực tế của span sau indexing và số ngày retention. Ước lượng span rate từ request rate, spans per trace và sampling, sau đó kiểm chứng bằng receiver accepted spans. Với tail sampling, Collector vẫn phải xử lý lượng span trước sampling dù storage chỉ ghi phần được giữ lại.

Để sizing disk, ưu tiên đo `pri.store.size / docs.count` trên index đại diện và dùng chênh lệch qua thời gian để giảm sai số. Tính primary storage theo `span/s × bytes/span × 86.400 × retention days`, sau đó cộng replica và headroom. Nếu dùng OTLP payload size, phải đo storage amplification riêng và không tính overhead hai lần. Cuối cùng, theo dõi peak ingest, disk theo từng node, lifecycle policy và bytes/span định kỳ để cập nhật capacity plan.

## Tài liệu tham khảo

- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): lựa chọn backend và các đặc điểm lưu trữ trace.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình storage extension, exporter và query.
- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/sampling/): sampling và ảnh hưởng đến trace được lưu.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): cấu trúc span, attributes, events và links.
- [OpenTelemetry Collector – Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): metric receiver/exporter để đo throughput và lỗi pipeline.
- [Elasticsearch – CAT Indices API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat-indices.html): kiểm tra document count và primary/total store size.
- [Elasticsearch – Index Lifecycle Management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html): rollover, retention và quản lý vòng đời index.
- [OpenSearch – Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/): tự động hóa lifecycle và retention cho index.
