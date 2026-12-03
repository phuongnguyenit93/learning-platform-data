# Chi phí đo đạc, lấy mẫu và ảnh hưởng đến hành vi được đo

## 1. Vì sao công cụ quan sát có thể làm thay đổi runtime?

Để hiểu một chương trình đang hoạt động ra sao, ta thường thêm metrics, logs, traces, profiler, counters hoặc event hooks. Những công cụ này cung cấp bằng chứng về thời gian xử lý, mức sử dụng tài nguyên, đường đi của request và nguyên nhân lỗi.

Nhưng việc quan sát cũng tiêu tốn tài nguyên. Ghi log tạo chuỗi, cấp phát bộ nhớ, lấy timestamp, khóa buffer và ghi I/O. Distributed tracing tạo span, truyền context qua các lời gọi và export dữ liệu. Profiler lấy mẫu stack hoặc chèn instrumentation vào đường thực thi. Ngay cả một counter đơn giản cũng có thể gây contention nếu nhiều thread cùng cập nhật một vị trí.

Đây là **observer effect**: cách đo có thể làm thay đổi hệ thống được đo. Nếu overhead lớn hoặc không đồng đều, kết quả có thể không còn phản ánh hành vi ban đầu. Một service có thể trông chậm hơn chỉ vì bật verbose tracing; một race condition có thể biến mất khi profiler làm chậm thread; một bottleneck có thể xuất hiện do metrics exporter tranh CPU với workload.

Bài thuộc chương **Quan sát runtime** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho process, VM, interpreter, JIT/AOT runtime, native service, worker, ứng dụng desktop/mobile và hệ thống phân tán.

Sau bài này, người học có thể:

- Nhận diện các nguồn overhead của metrics, logs, traces và profiling.
- Phân biệt instrumentation, sampling và aggregation.
- Chọn sampling strategy theo mục tiêu quan sát.
- Hiểu cardinality, event volume và chi phí lưu trữ.
- Nhận diện contention, allocation, I/O và context propagation do công cụ đo tạo ra.
- Định lượng observer effect bằng đối chứng có và không có instrumentation.
- Thiết kế bounded buffer, asynchronous export và backpressure.
- Bảo vệ dữ liệu nhạy cảm khi thu thập telemetry.
- Đánh giá độ chính xác, độ trễ và mức mất dữ liệu của pipeline quan sát.

## 2. Observability và instrumentation

**Observability** là khả năng suy luận trạng thái nội bộ của hệ thống từ các tín hiệu mà hệ thống phát ra. **Instrumentation** là phần mã hoặc cơ chế được thêm vào để tạo những tín hiệu đó.

Các tín hiệu thường gặp:

- **Metrics:** số liệu được tổng hợp theo thời gian, ví dụ request rate, error rate, queue depth và memory usage.
- **Logs:** bản ghi sự kiện có ngữ cảnh, thường phục vụ điều tra một tình huống cụ thể.
- **Traces:** chuỗi span mô tả đường đi của một operation qua nhiều component hoặc service.
- **Profiles:** dữ liệu về nơi CPU time, allocation hoặc tài nguyên khác được tiêu thụ.
- **Events:** sự kiện có ý nghĩa vòng đời, ví dụ process start, module load, GC cycle hoặc connection state change.

Các tín hiệu bổ sung cho nhau nhưng có chi phí và độ phân giải khác nhau. Metrics thường rẻ hơn khi được aggregate hợp lý; logs có thể đắt khi ghi từng request; traces cần sampling và context propagation; profiler có thể dùng sampling hoặc instrumentation chi tiết.

## 3. Ba nguồn chi phí của telemetry

Chi phí quan sát có thể chia thành ba nhóm:

1. **Chi phí tại nơi phát sinh:** đo timestamp, tạo label, serialize event, lấy stack trace, cập nhật counter và ghi vào buffer.
2. **Chi phí truyền và xử lý:** queue, batch, compression, network export, collector, parsing và aggregation.
3. **Chi phí lưu trữ và truy vấn:** index, retention, cardinality, replication, query và dashboard.

~~~mermaid
flowchart LR
    A["Application / runtime"]
    B["Instrumentation"]
    C["Buffer / batch"]
    D["Collector / processor"]
    E["Storage / query"]
    A --> B --> C --> D --> E
~~~

Không nên chỉ đo CPU overhead của instrumentation rồi kết luận telemetry rẻ. Queue và exporter có thể tạo memory pressure; collector có thể làm network traffic tăng; high-cardinality labels có thể làm storage và query cost tăng nhanh.

## 4. Instrumentation và sampling

**Instrumentation** thu thập tín hiệu tại điểm thực thi. Nó có thể chạy mỗi lần một sự kiện xảy ra hoặc theo một cơ chế chọn mẫu.

**Sampling** chỉ giữ một phần quan sát thay vì ghi nhận tất cả. Sampling có thể giảm CPU, memory, network và storage, nhưng làm giảm khả năng nhìn thấy sự kiện hiếm.

Ví dụ:

- Counter tăng mỗi request nhưng chỉ export số tổng hợp mỗi giây.
- Trace chỉ được giữ cho 1% request bình thường.
- Error trace được giữ với tỷ lệ cao hơn request thành công.
- CPU profiler lấy stack sample theo chu kỳ thay vì ghi mọi function call.

Sampling không đồng nghĩa với bỏ instrumentation hoàn toàn. Hệ thống vẫn cần thực hiện một số công việc để quyết định có lấy mẫu hay không.

## 5. Chi phí của metrics

Một metric có vẻ đơn giản nhưng có thể tốn tài nguyên khi:

- Mỗi lần cập nhật phải lấy lock.
- Nhiều thread cùng ghi vào một counter.
- Label được tạo động và có nhiều giá trị.
- Histogram lưu nhiều bucket hoặc quantile state.
- Metric được export quá thường xuyên.
- Scrape hoặc query đồng thời với workload cao.

### 5.1. Cardinality

Cardinality là số lượng series khác nhau của một metric. Mỗi tổ hợp label thường tạo một series riêng.

Ví dụ, metric chỉ có label method với 5 giá trị có cardinality thấp. Nếu thêm user ID, request ID hoặc URL đầy đủ, số series có thể tăng theo số người dùng hoặc request.

Không nên dùng identifier gần như duy nhất làm label metric. Các giá trị đó phù hợp hơn với log hoặc trace có kiểm soát. Cardinality cao làm tăng RAM, CPU, storage, index size và chi phí truy vấn.

### 5.2. Label phải có tập giá trị giới hạn

Ưu tiên label như method, status class, region hoặc operation type nếu tập giá trị hữu hạn và có ý nghĩa. Tránh raw URL chứa ID, email, token hoặc giá trị do user tùy ý cung cấp.

Nếu cần phân tích một entity cụ thể, dùng trace/log với sampling, access control và retention phù hợp thay vì biến entity đó thành label của mọi metric.

## 6. Chi phí của logs

Logging thường bao gồm:

1. Kiểm tra log level.
2. Tạo message hoặc serialize structured fields.
3. Lấy timestamp và metadata.
4. Đưa record vào queue hoặc ghi trực tiếp.
5. Format, flush, rotate và chuyển tới collector.

Nếu tạo message trước khi kiểm tra log level, ứng dụng vẫn trả chi phí formatting dù record không được ghi. Nếu ghi đồng bộ vào disk hoặc network, request có thể bị block bởi I/O.

Structured logging giúp truy vấn dễ hơn nhưng vẫn cần giới hạn kích thước field và tránh serialize object lớn không cần thiết.

### 6.1. Log mỗi request có thể quá đắt

Ghi một record cho mọi request tạo event volume tỷ lệ với traffic. Ở tải cao, logging có thể chiếm CPU, bandwidth và storage đáng kể. Nên phân biệt access log bắt buộc, audit log quan trọng và diagnostic log có thể lấy mẫu.

Audit event có yêu cầu completeness khác diagnostic log. Không được áp dụng sampling tùy tiện cho sự kiện bắt buộc phải lưu theo policy.

## 7. Chi phí của distributed tracing

Tracing tạo span cho operation và có thể ghi:

- Start/end timestamp.
- Parent/child relationship.
- Attributes và events.
- Status/error.
- Trace ID và span ID.
- Links tới operation khác.

Mỗi span cần được tạo, cập nhật, lưu tạm, serialize và export. Một request đi qua nhiều service có thể tạo hàng chục hoặc hàng trăm span.

Overhead tăng khi:

- Span quá nhỏ và quá nhiều.
- Attributes có payload lớn.
- Stack hoặc exception được ghi đầy đủ.
- Context được copy qua nhiều boundary.
- Export đồng bộ trên request path.
- Sampling quyết định quá muộn sau khi đã tạo toàn bộ span.

Hãy chọn span boundary có ý nghĩa: request, database call, remote call, queue wait hoặc một phase quan trọng; không nhất thiết tạo span cho mọi function.

## 8. Chi phí của profiling

Profiler có thể thu thập:

- CPU samples.
- Allocation samples.
- Heap snapshots.
- Lock contention.
- Thread scheduling và blocking.
- I/O activity.

**Sampling profiler** định kỳ lấy stack hoặc trạng thái thread. **Instrumentation profiler** chèn hook hoặc đếm sự kiện ở function/operation. Sampling thường có overhead thấp hơn nhưng có thể bỏ lỡ function rất ngắn; instrumentation chi tiết hơn nhưng có thể thay đổi timing rõ rệt.

Heap snapshot có thể tạo pause hoặc tăng memory tạm. Profiling toàn bộ process ở tần suất cao có thể làm giảm throughput. Chọn profiler mode theo câu hỏi cần trả lời.

## 9. Sampling profiler và sampling bias

Sampling profiler ước lượng nơi CPU time được sử dụng bằng cách lấy mẫu định kỳ hoặc theo sự kiện. Nếu một function xuất hiện trong nhiều stack sample, nó có thể chiếm phần lớn thời gian CPU.

Tuy nhiên:

- Function rất ngắn có thể không được lấy mẫu.
- Tần suất sampling và cách lấy stack ảnh hưởng kết quả.
- Periodic sampling có thể đồng bộ với pattern lặp và tạo bias.
- Thread đang block có thể không xuất hiện trong CPU samples dù latency của request cao.
- CPU profile không mô tả đầy đủ I/O wait, queue wait hoặc lock wait.

Để hiểu latency, cần kết hợp CPU profile với tracing, scheduler/lock metrics hoặc I/O observations.

## 10. Clock và timestamp có chi phí

Lấy timestamp không miễn phí. Clock API có thể đọc counter phần cứng, truy cập kernel hoặc thực hiện conversion. Khi đo ở tần suất cực cao, timestamp cho mỗi event có thể trở thành một phần đáng kể của chi phí.

Đo duration trong cùng process thường cần monotonic clock để tránh wall-clock adjustment. Nhưng cần hiểu độ phân giải, chi phí gọi và semantics của clock trên nền tảng.

Nếu chỉ cần tổng thời gian một batch, lấy mốc đầu/cuối có thể rẻ hơn timestamp từng phần tử. Nếu cần phân tích từng phase, chi phí timestamp phải được tính vào ngân sách instrumentation.

## 11. Allocation và garbage collection do quan sát tạo ra

Instrumentation có thể cấp phát:

- String để tạo log message.
- Map/dictionary cho attributes.
- Span/event object.
- Stack trace hoặc exception representation.
- Buffer cho serialization.
- Label set và temporary collection.

Allocation tăng có thể kích hoạt GC thường xuyên hơn, tăng pause hoặc làm heap lớn hơn. Điều này tạo vòng phản hồi: công cụ quan sát làm tăng allocation, GC làm tăng latency, trace ghi lại latency tăng và tạo thêm telemetry.

Giảm allocation bằng object reuse, bounded buffer, lazy formatting hoặc compact representation khi phù hợp. Nhưng object pooling cũng có chi phí quản lý, giữ memory lâu và nguy cơ giữ dữ liệu nhạy cảm; cần đo thay vì mặc định pooling luôn tốt.

## 12. Lock contention và cache-line contention

Một counter dùng chung có thể trở thành điểm tranh chấp khi nhiều thread cập nhật. Dù thao tác là atomic, cache line chứa counter có thể liên tục di chuyển giữa core.

Các cách giảm contention:

- Per-thread hoặc per-core counters rồi aggregate định kỳ.
- Sharded histogram.
- Batch update.
- Giảm tần suất event.
- Tránh lock chung trên hot path.

Các cách này đổi lấy độ trễ cập nhật hoặc độ chính xác tạm thời. Ví dụ, per-thread counter có thể không phản ánh ngay tổng mới nhất; dashboard cần hiểu thời điểm aggregation.

## 13. Queue, batching và asynchronous export

Đưa telemetry vào queue giúp tách request path khỏi network/disk export. Producer ghi vào buffer nhanh, exporter xử lý theo batch ở thread khác.

Nhưng queue cần có giới hạn. Nếu exporter chậm hơn producer:

- Queue tăng memory.
- Latency export tăng.
- Record cũ bị trễ.
- Khi đầy, producer phải block, drop hoặc áp dụng backpressure.

~~~mermaid
flowchart TD
    A["Producer emits telemetry"]
    B["Bounded queue"]
    C{"Queue has capacity?"}
    D["Enqueue"]
    E["Drop / sample / backpressure"]
    F["Batch exporter"]
    G["Collector"]
    A --> B --> C
    C -->|"Có"| D --> F --> G
    C -->|"Không"| E
~~~

Chính sách khi queue đầy phải rõ. Với diagnostic trace, có thể drop theo sampling policy; với audit record bắt buộc, cần cơ chế durable hoặc fail-closed phù hợp yêu cầu. Không nên để telemetry queue vô hạn.

## 14. Backpressure và mất dữ liệu quan sát

Backpressure ngăn producer tiếp tục tạo dữ liệu nhanh hơn khả năng consumer xử lý. Các lựa chọn:

- Block producer.
- Drop newest.
- Drop oldest.
- Sample giảm tỷ lệ.
- Gộp/aggregate event.
- Spill sang storage bền vững.

Mỗi lựa chọn ảnh hưởng workload khác nhau. Block producer giữ dữ liệu nhưng làm thay đổi latency; drop giảm overhead nhưng tạo blind spot; spill tăng I/O và có thể làm đầy disk.

Nên có metrics riêng về dropped telemetry, queue depth, export error và retry. Nếu pipeline quan sát bị quá tải mà không tự báo, người vận hành có thể tin nhầm rằng dashboard đầy đủ.

## 15. Head-based sampling

Head-based sampling quyết định lấy trace ngay khi request bắt đầu, thường dựa trên tỷ lệ hoặc thuộc tính đã biết ở thời điểm đầu.

Ưu điểm:

- Quyết định sớm, tránh tạo/export trace không cần.
- Chi phí và volume dễ dự đoán hơn.
- Có thể đồng bộ quyết định qua các service bằng trace context.

Hạn chế:

- Chưa biết request có lỗi hoặc latency cao hay không.
- Request hiếm nhưng quan trọng có thể bị bỏ qua.
- Nếu quyết định ngẫu nhiên không nhất quán giữa các service, trace có thể bị đứt đoạn.

Head sampling phù hợp khi cần kiểm soát volume và chấp nhận bỏ lỡ một số trace.

## 16. Tail-based sampling

Tail-based sampling trì hoãn quyết định cho tới khi đã quan sát một phần hoặc toàn bộ trace. Collector có thể ưu tiên giữ:

- Trace có error.
- Trace vượt latency threshold.
- Trace có status hoặc attribute quan trọng.
- Một tỷ lệ nhỏ trace bình thường.

Ưu điểm là dễ giữ các trường hợp bất thường. Nhưng collector cần buffer trace trong một khoảng thời gian, liên kết các span đến từ nhiều service và có đủ memory để chờ quyết định.

Tail sampling có thể làm tăng memory, latency export và độ phức tạp vận hành. Nếu trace đến trễ hoặc span bị mất, quyết định có thể không dựa trên đầy đủ dữ liệu.

## 17. So sánh sampling strategies

| Chiến lược | Quyết định lúc nào? | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Head sampling | Đầu request/trace | Rẻ, dễ giới hạn volume | Chưa biết kết quả cuối |
| Tail sampling | Sau khi thu thập trace | Ưu tiên error/slow trace | Cần buffer và collector state |
| Probabilistic | Theo xác suất | Phân phối tương đối đều | Có thể bỏ lỡ sự kiện hiếm |
| Rate limiting | Theo quota thời gian | Giới hạn volume tối đa | Có thể bỏ event cuối burst |
| Adaptive sampling | Điều chỉnh theo tải/quality | Phù hợp tải biến động | Cần policy ổn định và dễ giải thích |
| Always-on for errors | Giữ mọi error trong giới hạn | Hữu ích cho điều tra lỗi | Error storm vẫn có thể tạo volume lớn |

Không có sampling strategy tốt nhất cho mọi tín hiệu. Metrics, diagnostic logs, audit logs và traces có yêu cầu completeness khác nhau.

## 18. Sampling phải bảo toàn tính liên kết

Trong distributed tracing, nếu mỗi service tự quyết định sampling độc lập, một trace có thể chỉ còn vài span rời rạc. Context propagation cần mang sampling decision hoặc một cơ chế đồng bộ tương đương.

Nếu dùng tail sampling, collector cần nhận diện trace ID và chờ đủ thời gian để thu thập span. Timeout của collector quá ngắn có thể làm span đến muộn bị loại.

Đối với metrics được lấy mẫu, phải hiểu cách ước lượng count/rate. Một mẫu trace không thể thay thế counter chính xác cho SLA hoặc billing nếu yêu cầu cần đếm đầy đủ.

## 19. Aggregation và độ phân giải

Aggregation gộp nhiều event thành thống kê nhỏ hơn:

- Count theo cửa sổ thời gian.
- Sum/average/min/max.
- Histogram buckets.
- Rate và error ratio.
- Per-thread counters được gộp.

Aggregation giảm volume và storage nhưng có thể làm mất chi tiết. Average của nhiều request không cho biết phân phối; histogram với bucket quá thô có thể che khuất thay đổi nhỏ ở tail.

Chọn độ phân giải theo câu hỏi. Dashboard tổng quan có thể dùng cửa sổ dài; điều tra incident cần dữ liệu chi tiết hơn trong một khoảng ngắn.

## 20. Histogram, quantile và giới hạn của metric summary

Histogram lưu số lượng quan sát theo bucket hoặc cấu trúc tương tự, cho phép aggregate từ nhiều instance. Quantile có thể được tính gần đúng từ histogram nếu bucket phù hợp.

Một summary có thể tính quantile cục bộ nhưng không phải lúc nào cũng aggregate chính xác giữa nhiều instance. Không nên lấy trung bình p99 của từng server để suy ra p99 toàn hệ thống.

Hãy chọn bucket bao phủ vùng latency quan trọng, đặc biệt quanh SLO threshold. Bucket quá rộng làm mất độ phân giải; bucket quá nhiều tăng series/cardinality và storage.

## 21. Sampling logs và event

Diagnostic logs có thể được lấy mẫu theo:

- Tỷ lệ ngẫu nhiên.
- Request hoặc trace ID để giữ nguyên nhóm sự kiện.
- Error severity.
- Endpoint/operation.
- Tenant hoặc cohort.
- Rate limit theo thời gian.

Nếu lấy mẫu từng dòng độc lập, một request có thể mất một phần log khiến timeline khó hiểu. Sampling theo request/trace thường giữ tính liên kết tốt hơn.

Không sampling tùy tiện audit, security event hoặc record có yêu cầu pháp lý/compliance. Nếu phải giảm volume, hãy dùng aggregation, retention policy hoặc cơ chế lưu trữ chuyên biệt được phê duyệt.

## 22. Context propagation có overhead và rủi ro

Trace context có thể được truyền qua:

- Function call và thread-local storage.
- Task/coroutine context.
- Queue message.
- HTTP/gRPC headers.
- RPC metadata hoặc message envelope.

Việc tạo, copy, serialize và parse context có chi phí. Trong hệ thống có nhiều task nhỏ, context propagation có thể chiếm tỷ lệ đáng kể của thời gian thực thi.

Context cũng có thể bị mất khi chuyển sang thread/task không tự động kế thừa context. Ngược lại, giữ context quá lâu có thể làm object, request metadata hoặc dữ liệu nhạy cảm sống lâu hơn dự kiến.

Chỉ truyền field cần thiết, giới hạn kích thước và không đưa secret hoặc dữ liệu cá nhân vào trace baggage.

## 23. Sampling không sửa được instrumentation sai

Nếu mỗi event tạo một object lớn, lấy stack trace và serialize trước khi quyết định drop, sampling ở exporter không giảm chi phí phát sinh ban đầu.

Để sampling giảm overhead thật sự, quyết định cần diễn ra đủ sớm hoặc instrumentation phải dùng cơ chế nhẹ:

- Kiểm tra sampling flag trước khi tạo attributes đắt.
- Lazy formatting.
- Chỉ lấy stack khi cần.
- Tạo span/event có điều kiện.
- Aggregate tại nguồn khi có thể.

Tuy nhiên, sampling quá sớm có thể không biết request sau đó trở thành error/slow. Có thể dùng head sampling cho phần lớn traffic và cơ chế giữ error có chọn lọc ở tầng khác, tùy kiến trúc.

## 24. Định lượng observer effect

Không nên chỉ giả định instrumentation “nhẹ”. Hãy đo overhead bằng thí nghiệm có đối chứng:

1. Chạy workload với instrumentation tắt hoặc mức tối thiểu.
2. Chạy cùng workload với instrumentation đang đánh giá.
3. Giữ nguyên runtime, dữ liệu, concurrency và môi trường.
4. So sánh latency distribution, throughput, CPU, memory và allocation.
5. Lặp lại nhiều lần và kiểm tra độ biến thiên.
6. Tách overhead của producer, exporter và collector nếu có thể.

~~~mermaid
flowchart TD
    A["Fix workload and environment"]
    B["Run baseline: minimal telemetry"]
    C["Run candidate: telemetry enabled"]
    D["Compare latency / CPU / memory / allocation"]
    E{"Overhead within budget?"}
    F["Keep configuration"]
    G["Reduce instrumentation / sampling / payload"]
    A --> B --> C --> D --> E
    E -->|"Có"| F
    E -->|"Không"| G --> C
~~~

Nếu bật instrumentation đồng thời thay đổi build flags, runtime version hoặc workload, không thể quy chênh lệch cho observer effect một cách đáng tin.

## 25. Overhead budget

Một hệ thống có thể đặt ngân sách cho telemetry:

- CPU overhead tối đa.
- Memory cho buffer và exporter.
- Tỷ lệ latency tăng chấp nhận được.
- Network bandwidth.
- Storage per day.
- Số series hoặc spans tối đa.
- Tỷ lệ dropped telemetry.

Budget nên được xác định theo mục tiêu hệ thống. Một agent giám sát hệ thống nhúng có tài nguyên rất hạn chế sẽ có ngân sách khác service backend. Không có một tỷ lệ overhead cố định phù hợp mọi workload.

Theo dõi overhead định kỳ vì schema, label, traffic và collector policy có thể thay đổi theo thời gian.

## 26. Instrumentation ở hot path

Hot path là đường thực thi được gọi thường xuyên hoặc chiếm phần lớn tài nguyên. Instrumentation tại đây cần đặc biệt nhẹ.

Các nguyên tắc:

- Tránh string formatting và serialization đồng bộ.
- Hạn chế lock chung và allocation.
- Ưu tiên counter/histogram có cập nhật hiệu quả.
- Gộp event thay vì phát từng event nhỏ.
- Tránh stack trace trên mọi request.
- Dùng sampling và rate limit hợp lý.
- Không gọi network exporter trực tiếp trên hot path.

Nếu cần ghi chi tiết cho một request, có thể bật dynamic sampling hoặc diagnostic mode theo thời gian ngắn, có giới hạn và có thể tắt an toàn.

## 27. Dynamic instrumentation và diagnostic mode

Một số runtime cho phép bật/tắt event provider, profiler hoặc tracing provider khi process đang chạy. Cơ chế này giúp tăng chi tiết khi điều tra incident mà không cần restart.

Nhưng dynamic instrumentation cần:

- Quyền điều khiển rõ ràng.
- Kiểm tra overhead trước khi bật trên diện rộng.
- Giới hạn thời gian và phạm vi.
- Bảo vệ endpoint điều khiển.
- Ghi lại cấu hình và thời điểm thay đổi.
- Có cách rollback nếu CPU/memory tăng bất thường.

Không nên để người dùng hoặc request không tin cậy tự bật profiler, dump heap hoặc tracing chi tiết tùy ý.

## 28. Sampling và sự kiện hiếm

Sampling ngẫu nhiên có thể bỏ qua sự kiện hiếm nhưng quan trọng. Ví dụ, lỗi xảy ra ở 0,01% request có thể không xuất hiện trong một tập trace nhỏ.

Các cách giữ tín hiệu hiếm:

- Giữ error và slow trace với policy ưu tiên.
- Tạo counter đầy đủ cho error class, nhưng sample payload chi tiết.
- Dùng trigger theo threshold hoặc anomaly.
- Tăng sampling tạm thời trong incident.
- Lưu một số mẫu đại diện cho từng cohort/endpoint.

Giữ mọi error cũng có thể nguy hiểm khi xảy ra error storm. Cần rate limit, aggregation và giới hạn payload để telemetry không làm sự cố nặng hơn.

## 29. Data quality: thiếu, trễ và sai lệch

Telemetry có thể không đầy đủ vì:

- Queue overflow và drop.
- Process crash trước khi flush.
- Export timeout hoặc network failure.
- Clock skew giữa các host.
- Sampling decision không đồng bộ.
- Collector nhận span không theo thứ tự.
- Metric scrape bị trễ hoặc trùng.
- Cardinality limit loại bỏ series.

Dashboard cần thể hiện trạng thái pipeline: last successful export, dropped count, queue utilization, collector errors và sampling rate. Nếu không, “không thấy lỗi” có thể chỉ có nghĩa là dữ liệu lỗi không tới được storage.

## 30. Clock skew và trace duration

Trace phân tán thường có timestamp từ nhiều máy. Clock skew có thể khiến span con có vẻ bắt đầu trước span cha hoặc duration tổng không khớp.

Duration đo trong cùng process nên dùng monotonic clock. Timestamp dùng để đối chiếu giữa máy thường dựa vào wall clock được đồng bộ, nhưng vẫn có sai số.

Không nên suy luận thứ tự nhân quả chỉ từ timestamp wall-clock nếu clock synchronization không đủ chính xác. Parent-child relationship và event ordering theo protocol có thể cung cấp bằng chứng bổ sung.

## 31. Telemetry và bảo mật dữ liệu

Logs/traces có thể vô tình chứa:

- Password, token, API key hoặc cookie.
- Email, số điện thoại hoặc định danh người dùng.
- Query chứa dữ liệu nhạy cảm.
- File path, hostname và thông tin nội bộ.
- Payload request/response.

Instrumentation nên có redaction tại nguồn, allowlist attributes và giới hạn quyền truy cập storage. Không nên thu thập toàn bộ request body chỉ vì cần debug.

Sampling không phải biện pháp bảo vệ privacy: một secret vẫn có thể lọt vào mẫu được giữ. Hãy loại bỏ hoặc che dữ liệu nhạy cảm trước khi export.

## 32. Retention và chi phí truy vấn

Chi phí telemetry tiếp tục phát sinh sau khi dữ liệu được tạo:

- Storage và replication.
- Indexing và compaction.
- Query CPU/memory.
- Dashboard refresh.
- Backup và retention.

Dữ liệu có độ phân giải cao có thể chỉ cần giữ ngắn hạn; dữ liệu aggregate có thể giữ lâu hơn. Policy cần cân bằng khả năng điều tra, chi phí, privacy và nghĩa vụ lưu trữ.

Không nên giữ vô thời hạn mọi trace chi tiết. Cũng không nên xóa dữ liệu audit bắt buộc chỉ để giảm storage.

## 33. Ví dụ: chọn mức telemetry cho một API service

Giả sử service xử lý hàng nghìn request mỗi giây:

| Tín hiệu | Chính sách gợi ý | Lý do |
| --- | --- | --- |
| Request count/error count | Counter aggregate đầy đủ | Cần theo dõi rate và error ratio. |
| Latency | Histogram với bucket theo SLO | Theo dõi phân phối và tail. |
| Request trace | Head sampling cho traffic bình thường | Giới hạn span volume. |
| Slow/error trace | Tail sampling hoặc ưu tiên có kiểm soát | Giữ trường hợp cần điều tra. |
| Diagnostic log | Structured, rate-limited, redacted | Có ngữ cảnh mà không log mọi chi tiết. |
| Security/audit event | Theo policy completeness và durable delivery | Không drop tùy tiện. |
| CPU profile | Sampling định kỳ hoặc bật khi cần | Tránh instrumentation dày trên hot path. |

Đây là ví dụ thiết kế, không phải cấu hình mặc định. Tỷ lệ sampling, histogram bucket và retention phải được chọn theo traffic, SLO, chi phí và yêu cầu audit.

## 34. Chẩn đoán khi bật observability làm hệ thống chậm

Khi latency tăng sau khi bật telemetry, kiểm tra:

| Triệu chứng | Nguồn overhead có thể có |
| --- | --- |
| CPU tăng | Formatting, serialization, stack capture, label lookup. |
| Allocation/GC tăng | Span/event object, string, attributes và buffer. |
| p99 tăng | Synchronous logging, lock contention, queue backpressure. |
| Memory tăng dần | Queue không bounded, exporter backlog, retained context. |
| Network tăng | Span volume, payload lớn, export retry. |
| Storage tăng nhanh | High cardinality, log-per-request, retention dài. |
| Request bị block khi collector lỗi | Export đồng bộ hoặc queue full policy là block. |
| Trace thiếu span | Sampling mismatch, late span, exporter drop hoặc context propagation lỗi. |
| Dashboard không thấy error | Sampling/drop, scrape failure hoặc collector pipeline lỗi. |
| Profiler không thấy bottleneck | Đang đo CPU trong khi request chờ I/O/lock/queue. |

### 34.1. Cách cô lập nguồn chi phí

Thử bật từng lớp riêng: metrics, logs, traces, profiler. So sánh baseline và từng cấu hình. Sau đó bật kết hợp để phát hiện chi phí tương tác, vì nhiều provider có thể dùng chung exporter, thread pool hoặc buffer.

## 35. Những nhầm lẫn thường gặp

**“Metrics luôn rẻ.”** Không. High cardinality, lock contention và histogram quá chi tiết có thể rất đắt.

**“Sampling ở collector làm giảm mọi overhead.”** Không. Nếu event đã được tạo và serialize trước khi drop, chi phí producer vẫn tồn tại.

**“Async export không ảnh hưởng request.”** Không. Producer vẫn tạo event và queue vẫn có thể đầy; backpressure có thể block hoặc drop.

**“Profiler chỉ quan sát, không thay đổi timing.”** Không. Sampling và instrumentation đều có overhead, dù mức độ khác nhau.

**“Mean latency đủ để đánh giá telemetry overhead.”** Không. Cần xem tail, throughput, CPU, memory và allocation.

**“Log error có thể giữ tất cả vô hạn.”** Không. Error storm có thể làm cạn storage; cần aggregation/rate limit nhưng phải giữ yêu cầu audit.

**“Trace context chỉ là vài byte miễn phí.”** Không. Context có thể được copy, parse, serialize và giữ sống qua nhiều task/service.

**“Không thấy dữ liệu nghĩa là không có sự kiện.”** Không. Pipeline có thể drop, delay hoặc lỗi export.

**“Sampling bảo vệ secret.”** Không. Secret phải được redact trước sampling/export.

**“Một benchmark có profiler đại diện cho production.”** Chỉ khi overhead và cấu hình quan sát tương đương production; cần đo đối chứng.

## 36. Tình huống tự kiểm tra

**Tình huống A — Logging.** Bật debug log làm CPU tăng mạnh dù log level sau đó bị tắt ở sink. Cần kiểm tra gì? **Message có được format trước khi kiểm tra level hay không; cần lazy formatting và kiểm tra sớm.**

**Tình huống B — Cardinality.** Metric thêm label request ID và RAM tăng nhanh. Vì sao? **Mỗi request tạo series riêng, làm cardinality và index/storage tăng mạnh.**

**Tình huống C — Trace sampling.** Head sampling 1% không giữ được request lỗi hiếm. Vì sao? **Sampling quyết định ở đầu request khi chưa biết kết quả; cần error-aware/tail strategy hoặc tín hiệu error aggregate đầy đủ.**

**Tình huống D — Tail sampling.** Collector tăng memory sau khi bật tail sampling. Nguyên nhân? **Collector phải buffer span theo trace để chờ quyết định; cần giới hạn buffer, timeout và capacity.**

**Tình huống E — Queue full.** Exporter chậm và queue đầy, request latency tăng. Điều gì có thể xảy ra? **Producer bị block do backpressure policy; cần cân nhắc drop/sample/batch hoặc tách pipeline.**

**Tình huống F — Profiler.** CPU profile cho thấy ít CPU nhưng request latency cao. Có thể thiếu tín hiệu gì? **I/O wait, queue wait, lock wait hoặc remote dependency latency.**

**Tình huống G — Sampling bias.** Function ngắn xuất hiện ít trong CPU profile. Có thể kết luận nó không tốn chi phí không? **Không.** Sampling có thể bỏ lỡ function rất ngắn; dùng instrumentation hoặc sampling phù hợp để xác minh.

**Tình huống H — Observer effect.** Tracing bật làm p99 tăng 15%, nhưng p50 gần như không đổi. Nên xem gì? **Tail path, span volume, allocation, exporter queue, lock contention và synchronous export.**

**Tình huống I — Audit.** Hệ thống sample 1% mọi log, bao gồm security audit. Có phù hợp không? **Không nếu audit yêu cầu completeness; cần pipeline và retention bảo đảm theo policy.**

**Tình huống J — Privacy.** Trace được sample nhưng đôi khi chứa access token. Cách sửa? **Redact/allowlist attributes tại nguồn trước khi sampling và export; sampling không bảo vệ secret.**

**Tình huống K — Distributed timing.** Span con có timestamp trước span cha. Có chắc trace context sai không? **Không.** Có thể do clock skew; kiểm tra monotonic duration, synchronization và causal relationships.

**Tình huống L — Missing telemetry.** Dashboard không có error trong lúc service bị lỗi. Cần kiểm tra gì? **Dropped count, queue depth, exporter errors, sampling policy, scrape và collector health.**

## 37. Ghi nhớ

Quan sát runtime luôn có chi phí. Metrics có thể gây cardinality và contention; logs tạo formatting, allocation và I/O; traces tạo span, context propagation và export traffic; profiler có thể thay đổi timing hoặc memory behavior. Sampling, aggregation và asynchronous export giúp kiểm soát volume nhưng cũng tạo trade-off về completeness, latency và độ chính xác.

Hãy đo observer effect bằng đối chứng giữa baseline và cấu hình instrumentation, giữ nguyên workload/môi trường và so sánh latency distribution, throughput, CPU, memory, allocation cùng dropped telemetry. Quyết định sampling đủ sớm để giảm chi phí thực sự, nhưng giữ liên kết trace và tín hiệu hiếm cần điều tra. Dùng bounded queue, backpressure policy rõ, redaction tại nguồn và retention phù hợp. Một pipeline quan sát đáng tin phải tự phơi bày khi nó bị trễ, quá tải hoặc mất dữ liệu; nếu không, công cụ đo có thể khiến ta hiểu sai chính hệ thống đang được quan sát.
