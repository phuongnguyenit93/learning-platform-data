# Đánh đổi thông lượng với độ bền và khả năng điều tra

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này phân tích cách cân bằng ba mục tiêu thường cạnh tranh khi vận hành Jaeger v2: thông lượng ingest, độ bền của trace và khả năng điều tra khi có sự cố. Thông lượng cao giúp hệ thống tiếp nhận nhiều span với chi phí trên mỗi span thấp. Độ bền giúp dữ liệu không biến mất khi process, pod, node hoặc backend gặp lỗi. Khả năng điều tra đòi hỏi giữ đủ trace, attributes, events và thời gian lưu để giải thích nguyên nhân của lỗi hoặc độ trễ.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu trong pipeline Collector và chuyển tới storage được cấu hình. Batch lớn, sampling thấp, queue trong RAM và retention ngắn có thể cải thiện một số chỉ số hiệu năng hoặc chi phí, nhưng làm giảm lượng dữ liệu còn lại khi sự cố xảy ra. Ngược lại, replication cao, persistent queue, retry dài, sampling rộng và retention lâu làm tăng mức bảo vệ và khả năng phân tích, đồng thời tiêu thụ thêm CPU, memory, network, disk và chi phí storage. Không có một cấu hình tối ưu cho mọi workload; cần chọn theo mục tiêu dịch vụ, failure model và ngân sách đã đo.

## 1. Ba mục tiêu và các ranh giới cần phân biệt

Ba mục tiêu có quan hệ với nhau nhưng không thể dùng thay thế:

| Mục tiêu | Câu hỏi vận hành | Chỉ số đại diện |
|---|---|---|
| Thông lượng | Hệ thống xử lý được bao nhiêu span trong một đơn vị thời gian? | Accepted spans/s, exported spans/s, storage writes/s |
| Độ bền | Span đã được xác nhận ở mức nào và còn tồn tại sau loại sự cố nào? | Queue persistence, broker acknowledgements, storage durability, dropped spans |
| Khả năng điều tra | Khi có sự cố, có đủ dữ liệu để tìm và giải thích nguyên nhân không? | Trace completeness, sampling coverage, attribute quality, queryability, retention |

Cần phân biệt ít nhất bốn trạng thái:

1. **Được receiver chấp nhận:** OTLP endpoint trả response theo hợp đồng của receiver; response có thể chứa partial success.
2. **Được queue tiếp nhận:** batch đã vào queue, nhưng độ bền phụ thuộc queue nằm trong RAM, disk hay broker.
3. **Được storage xác nhận:** writer nhận kết quả ghi thành công; với Bulk API phải xem cả kết quả từng item.
4. **Có thể truy vấn:** trace đã xuất hiện qua Query API/UI sau khi backend cập nhật search/index.

Một trace có thể đạt trạng thái đầu nhưng chưa đạt trạng thái thứ ba. Một storage write có thể đã được xác nhận nhưng trace chưa query-visible do refresh hoặc indexing delay. Vì vậy, không dùng một chỉ số “ingestion success” duy nhất để đại diện cho cả ba mục tiêu.

## 2. Xác định workload và mức quan trọng của trace

Trước khi điều chỉnh cấu hình, phân loại trace theo giá trị vận hành và nghiệp vụ. Không phải mọi span đều cần cùng sampling rate, cùng retention hoặc cùng mức độ chi tiết.

Ví dụ các nhóm:

| Nhóm telemetry | Giá trị điều tra | Chính sách có thể cân nhắc |
|---|---|---|
| Giao dịch thanh toán hoặc thay đổi trạng thái | Cao; cần tái hiện lỗi và audit kỹ thuật | Sampling cao hơn, giữ error/status và dependency context |
| Request đọc thông thường có lưu lượng lớn | Trung bình; cần phân tích xu hướng và latency | Head sampling theo tỷ lệ, attributes đã chuẩn hóa |
| Health/readiness probe | Thấp trong điều tra request | Loại hoặc sampling rất thấp |
| Batch job chạy lâu | Cao khi thất bại; trace có thể kéo dài | Giữ error/slow trace, theo dõi span và event quan trọng |
| Consumer xử lý message | Cao khi cần truy nguyên message và retry | Giữ context propagation và metadata tương quan cần thiết |
| Query service của Jaeger | Cao trong chẩn đoán chính lớp quan sát | Sampling có kiểm soát, service name riêng, retention phù hợp |

Mức quan trọng không chỉ dựa trên tên service. Một endpoint hiếm nhưng ảnh hưởng đến dữ liệu có thể cần giữ trace nhiều hơn endpoint đọc có lưu lượng rất lớn. Hãy kết hợp yêu cầu SLO, hậu quả nghiệp vụ, tần suất lỗi và khả năng tái tạo lỗi.

Không ghi dữ liệu nhạy cảm chỉ để tăng khả năng điều tra. Trước tiên hãy xác định attributes nào thực sự cần thiết, cách làm sạch hoặc băm định danh và thời gian lưu hợp lệ theo chính sách dữ liệu.

## 3. Các núm điều chỉnh ảnh hưởng đồng thời đến throughput và durability

Các thành phần pipeline có thể làm thay đổi nhiều mục tiêu cùng lúc:

| Thành phần | Có thể cải thiện | Rủi ro hoặc chi phí |
|---|---|---|
| Batch processor / bulk writer | Giảm overhead request, tăng throughput | Batch lớn làm tăng RAM, latency flush và kích thước retry |
| Queue trong RAM | Hấp thụ burst ngắn với chi phí thấp | Mất item chưa xử lý khi process hoặc node dừng |
| Persistent queue | Giữ backlog qua restart theo semantics của disk queue | Disk I/O, dung lượng, phục hồi và giới hạn filesystem |
| Kafka buffer | Tách ingest khỏi storage và giữ message theo retention | Broker, replication, partition, consumer lag và vận hành phức tạp |
| Retry/backoff | Chịu được lỗi tạm thời | Tăng latency, backlog và nguy cơ duplicate |
| Sampling | Giảm lượng dữ liệu và chi phí | Có thể bỏ mất trace lỗi hoặc span cần điều tra |
| Attributes/events | Tăng ngữ cảnh phân tích | Tăng payload, index cost, cardinality và rủi ro dữ liệu |
| Retention | Giữ dữ liệu lâu hơn để điều tra sự cố muộn | Tăng disk, replication, snapshot và chi phí truy vấn |

Không điều chỉnh một núm riêng lẻ mà bỏ qua các tầng phía sau. Tăng batch size có thể giảm số request nhưng làm mỗi request lâu hơn và tăng memory spike. Tăng queue capacity có thể hấp thụ burst nhưng không giải quyết tình trạng storage luôn chậm hơn ingest. Tăng retry có thể giữ dữ liệu lâu hơn nhưng nếu backend lỗi kéo dài, backlog vẫn tăng cho tới khi queue đầy.

## 4. Batch size, flush interval và số request đồng thời

Batching thường cải thiện throughput vì giảm overhead network và xử lý request. Batch có thể được flush theo số span, số byte hoặc thời gian chờ. Khi traffic thấp, flush interval giới hạn thời gian dữ liệu nằm trong buffer; khi traffic cao, byte/count limit tránh request quá lớn.

Cần đo:

- Số span mỗi batch.
- Kích thước payload sau serialization.
- Thời gian từ khi span được nhận tới khi batch được gửi.
- Bulk request duration và kết quả từng item.
- Số request đang chạy đồng thời.
- Memory của queue và writer.

Batch quá nhỏ tạo nhiều request và tăng CPU/network overhead. Batch quá lớn tăng memory, tail latency và chi phí retry. Khi một bulk request có partial failure, writer phải xử lý item-level response; HTTP 200 không chứng minh mọi span đều được ghi.

Concurrency cũng có giới hạn. Tăng số request đồng thời có thể cải thiện throughput khi backend còn capacity, nhưng có thể làm write queue, connection pool hoặc shard quá tải. Khi xuất hiện 429 hoặc rejected execution, tăng concurrency thường làm tình hình xấu hơn. Điều chỉnh từng bước và quan sát storage latency, queue depth, error rate cùng CPU/disk I/O.

## 5. Queue trong RAM, persistent queue và Kafka

Lựa chọn queue quyết định dữ liệu chịu được loại sự cố nào:

| Queue | Chịu được | Không tự bảo đảm |
|---|---|---|
| In-memory | Burst ngắn khi process vẫn chạy | Pod restart, process crash hoặc node mất |
| Persistent queue trên disk | Restart process/pod nếu volume và flush semantics được giữ | Mất disk/node nếu không có storage replication hoặc backup |
| Kafka topic | Consumer restart và một số broker failure theo replication/ack policy | Storage cuối cùng đã ghi; exactly-once xuyên Kafka tới backend |

Persistent queue chỉ có ý nghĩa nếu dữ liệu thực sự được ghi bền vững trước khi thành phần upstream nhận xác nhận tương ứng. Cần kiểm tra queue directory, volume mount, disk full behavior, fsync/flush semantics và cách pod được reschedule. Một queue lưu trên filesystem ephemeral vẫn có thể mất khi pod bị thay.

Kafka có thể hấp thụ backlog và tách tốc độ producer/consumer. Tuy nhiên, mức durability phụ thuộc replication factor, ISR, producer acks, min.insync.replicas và cấu hình broker. Producer acknowledgement chỉ xác nhận Kafka nhận record theo policy đó; consumer vẫn phải ghi dữ liệu vào trace storage. Không coi Kafka ack là storage persistence.

Khi dùng Kafka, theo dõi consumer lag và tuổi record cũ nhất. Retention topic phải đủ dài cho thời gian storage có thể gián đoạn và thời gian khôi phục. Nếu consumer chậm hơn producer trong thời gian dài, Kafka chỉ trì hoãn thời điểm queue đầy; nó không tạo thêm năng lực xử lý vô hạn.

## 6. Retry, backpressure và khả năng phục hồi

Retry giúp vượt qua lỗi tạm thời như timeout, connection reset, HTTP 429 hoặc một số lỗi 5xx. Cần phân loại lỗi cố định như mapping sai, payload không hợp lệ hoặc thiếu quyền để tránh retry vô hạn.

Một chính sách retry có thể dùng exponential backoff với jitter, giới hạn số lần thử và tổng tuổi dữ liệu. Khi backend quá tải, backoff làm giảm áp lực; retry ngay lập tức có thể tạo retry storm.

Backpressure là cơ chế kiểm soát khi tốc độ nhận lớn hơn tốc độ xử lý. Tùy pipeline, có thể giảm tốc độ gửi, tạm dừng consumer, trả lỗi tạm thời hoặc giới hạn queue. Nếu không có giới hạn, backlog có thể tiêu thụ hết memory hoặc disk và gây mất dữ liệu ở nhiều tầng.

Cần định nghĩa rõ hành vi khi queue đầy:

- Upstream bị từ chối và có thể retry hay không?
- Batch bị drop có được đếm và cảnh báo không?
- Consumer có pause partition hoặc giảm poll không?
- Có persistent buffer đủ dung lượng không?
- Có chính sách ưu tiên hoặc loại telemetry ít giá trị hơn không?

Không dùng sampling như phản ứng duy nhất khi queue đầy nếu quyết định sampling nằm ở SDK trước khi biết trạng thái storage. Cần phân biệt điều chỉnh sampling dài hạn với cơ chế bảo vệ quá tải tức thời.

## 7. Sampling: giảm chi phí mà vẫn giữ bằng chứng quan trọng

Sampling là một trong những yếu tố tác động lớn nhất tới ingest volume và storage cost. Tuy nhiên, sampling thấp làm giảm xác suất có trace của một request lỗi cụ thể.

Head sampling quyết định sớm khi trace bắt đầu. Nó ít tốn tài nguyên và dễ dự đoán, nhưng thường không biết request có lỗi hoặc chậm hay không tại thời điểm quyết định. Tail sampling có thể giữ trace theo kết quả như status lỗi hoặc latency cao, nhưng cần buffer đủ lâu, memory và cơ chế đưa các span cùng Trace ID về cùng nơi xử lý.

Một chiến lược kết hợp có thể gồm:

- Head sampling theo tỷ lệ cơ sở cho lưu lượng thông thường.
- Tail sampling ưu tiên trace lỗi hoặc vượt ngưỡng latency nếu pipeline hỗ trợ.
- Giữ tỷ lệ cao hơn cho nhóm service/giao dịch có mức độ quan trọng cao.
- Loại health check và telemetry lặp lại ít giá trị sau khi xác nhận không cần cho điều tra.
- Dùng khoảng sampling tăng tạm thời trong sự cố có kiểm soát và có ngân sách.

Không tuyên bố head sampling giữ được tất cả trace lỗi khi quyết định đã đưa ra trước khi lỗi xuất hiện. Nếu dùng tail sampling, cần đánh giá memory, decision wait, trace completeness và routing theo Trace ID. Nếu các span của một trace đi tới các tail sampler instance khác nhau, quyết định có thể thiếu dữ liệu để giữ trace hoàn chỉnh.

## 8. Giữ attributes và events đủ để điều tra

Trace có thể được lưu thành công nhưng vẫn không hữu ích nếu thiếu ngữ cảnh. Khả năng điều tra phụ thuộc vào chất lượng span: service, operation, status, error type, dependency, deployment version và context propagation.

Nên giữ các thuộc tính có giá trị chẩn đoán và cardinality được kiểm soát:

- service.name, service.version và deployment environment.
- http.route đã chuẩn hóa, HTTP method và status code.
- rpc.service/rpc.method hoặc operation tương ứng.
- db.system và thông tin database đã làm sạch.
- messaging system, destination và message correlation cần thiết.
- k8s namespace, workload và cluster nếu có chính sách cho phép.
- Error type, status và event quan trọng.

Tránh ghi raw request/response body, token, cookie, password, email, dữ liệu thanh toán hoặc SQL có thông tin nhạy cảm. Raw URL có query string động cũng có thể làm tăng cardinality và rò rỉ dữ liệu.

Trace ID và Span ID cần cho correlation nhưng không nên trở thành metric labels thông thường. Dùng structured log fields, trace context hoặc exemplars nếu backend hỗ trợ. Nếu processor xóa attributes để giảm kích thước, hãy ghi rõ chính sách để người điều tra biết giới hạn dữ liệu.

## 9. Retention và khả năng điều tra sự cố muộn

Retention quyết định có thể điều tra một lỗi được phát hiện muộn hay không. Retention quá ngắn làm trace biến mất trước khi sự cố được phân tích; retention quá dài làm tăng storage, replication, snapshot và query cost.

Cần xác định:

- Thời gian từ lúc sự cố xảy ra tới khi được phát hiện.
- Thời gian cần để đội vận hành tái hiện và phân tích.
- Trace nào cần giữ lâu hơn theo giá trị nghiệp vụ.
- Backend có hỗ trợ retention theo index, tenant, service hoặc policy không.
- Snapshot/backup có cần thiết cho dữ liệu phải bảo toàn không.
- Retention có tương thích với chính sách dữ liệu và quyền riêng tư không.

Có thể phân tầng retention: trace thành công có sampling/retention ngắn hơn; trace lỗi hoặc giao dịch quan trọng có chính sách giữ dài hơn nếu storage hỗ trợ phân loại an toàn. Metrics có thể được downsample để giữ xu hướng lâu hơn trace chi tiết. Logs cần loại secret và có retention riêng.

Không giả định sampling và retention có thể thay thế nhau. Sampling quyết định trace nào được gửi; retention quyết định dữ liệu đã lưu được giữ bao lâu. Tăng retention không khôi phục trace đã bị sampler loại.

## 10. Khả năng truy vấn cũng là một phần của điều tra

Dữ liệu đã persist chưa chắc đã query-visible ngay lập tức. OpenSearch/Elasticsearch có thể cần refresh/index; backend khác cũng có cơ chế visibility riêng. Nếu UI không tìm thấy trace ngay sau write ack, hãy phân biệt indexing delay với lỗi ghi.

Khả năng điều tra còn phụ thuộc index mapping, service/operation metadata, tag indexing, query limits và backend capacity. Index quá nhiều attributes có cardinality cao có thể làm ingest và query cùng chậm. Giảm indexing có thể tăng throughput nhưng làm một số truy vấn theo tag không còn khả dụng.

Hãy phân loại dữ liệu cần tìm kiếm trực tiếp với dữ liệu chỉ cần xem sau khi mở trace:

| Dữ liệu | Có thể cần index/search | Có thể chỉ cần lưu trong span |
|---|---|---|
| Service name | Thường cần | Có |
| Operation name | Thường cần | Có |
| Trace ID | Dùng truy xuất trace cụ thể | Có |
| Error status/type | Tùy yêu cầu tìm kiếm | Có |
| Thuộc tính động, cardinality cao | Thận trọng | Thường nên giữ có chọn lọc |
| Raw payload | Tránh index và tránh lưu nếu không cần | Chỉ lưu khi có policy rõ ràng |

Không index mọi attribute chỉ để tiện tìm kiếm. Chọn tập thuộc tính queryable dựa trên use case thực tế, đo chi phí mapping và query trước khi mở rộng.

## 11. Đo lường throughput, durability và completeness

Một dashboard cân bằng cần đo từng ranh giới và dùng cùng đơn vị khi so sánh. Ví dụ, Kafka record count không tương đương span count nếu mỗi record chứa nhiều span.

| Tầng | Chỉ số | Câu hỏi |
|---|---|---|
| SDK/receiver | Export attempts, accepted/refused spans | Ứng dụng đã gửi và receiver chấp nhận bao nhiêu? |
| Processor | Filtered/dropped spans, batch size | Có bao nhiêu span bị loại hoặc gom lại? |
| Queue | Queue items/bytes, enqueue failures, oldest age | Backlog đang ở đâu và chịu được bao lâu? |
| Exporter | Sent spans, retries, send failures | Dữ liệu đã được chuyển tới backend chưa? |
| Kafka | Produce acks, consumer lag, offset progress | Message có được giữ và consumer xử lý tới đâu? |
| Storage | Write success, item failures, latency, replica/WAL health | Backend xác nhận ghi theo policy nào? |
| Query | Trace visibility delay, search errors, query latency | Người vận hành có thể tìm và đọc dữ liệu không? |
| Cost | Bytes/day, index growth, retention, replica factor | Mỗi ngày telemetry tiêu thụ bao nhiêu tài nguyên? |

Định nghĩa các tỷ lệ:

- Acceptance ratio = span được receiver chấp nhận / span gửi tới receiver.
- Persistence ratio = span được storage xác nhận / span đủ điều kiện ghi.
- Query availability = trace kiểm tra được qua Query / trace đã được xác nhận lưu và đến thời điểm query-visible.
- Drop ratio = span bị loại hoặc mất theo từng tầng / span được đưa vào tầng đó.

Các tỷ lệ chỉ có ý nghĩa nếu xác định rõ denominator, cửa sổ thời gian và cách xử lý partial success. Không cộng record, batch và span vào cùng một phép tính.

## 12. Ví dụ đánh đổi theo ba cấu hình

Giả sử một pipeline nhận 50.000 span/giây ở giờ cao điểm. Có thể so sánh ba cấu hình thử nghiệm:

| Cấu hình | Ingest | Queue/durability | Sampling/retention | Hệ quả dự kiến |
|---|---|---|---|---|
| Throughput ưu tiên | Batch lớn, concurrency vừa phải | Queue RAM ngắn, retry ngắn | Sampling thấp, retention ngắn | Chi phí thấp và throughput tốt; mất backlog khi process/node lỗi và khó điều tra trace hiếm |
| Cân bằng | Batch theo byte/count/time, concurrency giới hạn | Persistent queue hoặc Kafka có ack phù hợp, retry có backoff | Sampling theo service/error policy, retention theo lớp dữ liệu | Chi phí và độ bền trung bình; cần vận hành queue và sampling có kỷ luật |
| Điều tra ưu tiên | Batch vừa, giới hạn payload và concurrency | Queue bền vững, broker/storage replication, retry budget đủ dài | Sampling cao hơn cho nhóm quan trọng, attributes có chọn lọc, retention dài hơn | Khả năng tái dựng tốt hơn nhưng tăng disk, network, indexing và query cost |

Đây là các kiểu cấu hình để benchmark, không phải profile mặc định của Jaeger. Kết quả thực tế phụ thuộc kích thước span, backend, replication, workload, topology và tỷ lệ lỗi.

Nếu throughput ưu tiên làm mất trace khi pod restart, cần tăng durability ở ranh giới queue trước khi tăng retention. Nếu điều tra ưu tiên làm storage quá tải, giảm indexing hoặc sampling có mục tiêu và tối ưu query có thể hiệu quả hơn việc chỉ tăng số node.

## 13. Benchmark và kiểm thử failure mode

Benchmark chỉ đo throughput trong điều kiện bình thường sẽ không cho biết hệ thống giữ dữ liệu ra sao khi có sự cố. Cần chạy workload có phân phối span gần production và kiểm tra các tình huống lỗi.

Một ma trận thử nghiệm:

1. **Baseline:** traffic ổn định, đo accepted spans/s, storage writes/s, latency và resource.
2. **Burst:** tăng traffic trong khoảng ngắn, quan sát queue capacity và flush delay.
3. **Storage slowdown:** tăng latency hoặc giới hạn write throughput ở staging, quan sát backpressure và lag.
4. **Storage unavailable:** ngắt kết nối có kiểm soát, đo retry, queue growth và dropped spans.
5. **Collector restart:** restart pod khi có backlog để kiểm tra queue persistence và shutdown.
6. **Broker/consumer interruption:** nếu có Kafka, dừng consumer hoặc broker theo kịch bản staging và kiểm tra offset/replay.
7. **Partial failure:** tạo item lỗi mapping hoặc payload để kiểm tra item-level response.
8. **Query load:** chạy tìm kiếm theo service, tag và Trace ID để đo ảnh hưởng indexing/retention.
9. **Recovery:** phục hồi backend, đo thời gian xả backlog và mức tải đột biến.
10. **Trace completeness:** gửi trace có số span đã biết và đối chiếu sau ingest/query.

Ghi lại cấu hình, seed dữ liệu, tải, thời gian, lỗi và kết quả để so sánh lần chạy. Không dùng dữ liệu chỉ có span nhỏ hoặc không có attributes; chúng thường đánh giá thấp payload size và indexing cost.

## 14. Quy trình chọn cấu hình theo mục tiêu

1. Xác định SLO ingest, query latency, thời gian chịu outage và yêu cầu điều tra.
2. Phân loại trace theo mức quan trọng, độ nhạy cảm và thời gian cần giữ.
3. Đo span size, spans per trace, events/attributes và traffic burst.
4. Chọn batch size theo byte/count/flush interval, sau đó đo writer concurrency.
5. Chọn queue phù hợp failure model: memory, persistent disk hoặc Kafka.
6. Đặt retry budget, backoff và backpressure để queue không tăng vô hạn.
7. Thiết kế sampling theo giá trị trace; xác minh giới hạn head/tail sampling.
8. Chọn attributes cần giữ và tập field cần index để truy vấn.
9. Đặt retention theo lớp dữ liệu và dung lượng backend.
10. Chạy benchmark bình thường, burst, outage, restart và recovery.
11. Đối chiếu acceptance, persistence, query visibility, completeness và cost.
12. Điều chỉnh một nhóm tham số mỗi lần và lưu lại kết quả trước/sau.

Khi thay đổi cấu hình, nên giữ một baseline có thể rollback. Tăng đồng thời batch, concurrency, sampling và retention khiến khó xác định yếu tố nào gây tăng throughput hoặc quá tải.

## 15. Checklist cân bằng thông lượng, độ bền và khả năng điều tra

- [ ] Đã định nghĩa riêng SLO throughput, durability và queryability.
- [ ] Đã phân biệt OTLP acceptance, queue admission, storage acknowledgement và query visibility.
- [ ] Batch được giới hạn theo byte, số span và flush interval.
- [ ] Concurrency được điều chỉnh theo capacity thực tế của storage.
- [ ] Bulk response được kiểm tra item-level, không chỉ HTTP status.
- [ ] Queue memory, persistent disk hoặc Kafka được chọn theo failure model.
- [ ] Kafka ack, replication, ISR và retention được xác minh nếu sử dụng.
- [ ] Queue có giới hạn dung lượng và backpressure khi downstream chậm.
- [ ] Retry có backoff, jitter, retry budget và phân loại lỗi cố định.
- [ ] Sampling phản ánh giá trị trace và giới hạn của head/tail sampling.
- [ ] Attributes/events đủ điều tra nhưng không chứa secret hoặc payload nhạy cảm.
- [ ] Trace ID/Span ID không trở thành metric label cardinality cao.
- [ ] Index/search chỉ bật cho thuộc tính có use case rõ ràng.
- [ ] Retention tính tới thời gian phát hiện sự cố, điều tra và yêu cầu dữ liệu.
- [ ] Dashboard theo dõi accepted, queued, sent, persisted, dropped và query-visible.
- [ ] Cost theo dõi bytes/day, index growth, replication và retention.
- [ ] Đã benchmark burst, storage outage, restart, partial failure và recovery.
- [ ] Có baseline, ngưỡng cảnh báo và phương án rollback.

Thông lượng cao giúp Jaeger v2 tiếp nhận trace hiệu quả, nhưng chỉ có ý nghĩa khi dữ liệu không bị mất ở những ranh giới quan trọng. Queue bền vững, retry có kiểm soát và storage acknowledgement cải thiện durability; sampling hợp lý, attributes có giá trị, indexing chọn lọc và retention phù hợp giữ khả năng điều tra trong ngân sách. Hãy đo riêng từng giai đoạn từ OTLP tới Query, thử cả tình huống lỗi và recovery, rồi chọn cấu hình dựa trên failure model và mục tiêu vận hành thực tế.
