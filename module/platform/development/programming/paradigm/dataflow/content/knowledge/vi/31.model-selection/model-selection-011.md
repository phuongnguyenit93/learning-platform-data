# Ghi lại giả thiết và điều kiện cần thay đổi mô hình

Lựa chọn mô hình xử lý không phải quyết định đúng mãi mãi. Một pipeline có thể bắt đầu bằng hàm đồng bộ chạy trong một process, sau đó phát triển thành dataflow bất đồng bộ, stream liên tục hoặc graph phân tán khi workload, latency, độ tin cậy hay cách vận hành thay đổi. Điều quan trọng là biết **quyết định ban đầu dựa trên những giả thiết nào, giả thiết nào đang được kiểm chứng và tín hiệu nào buộc ta đánh giá lại mô hình**.

Nếu giả thiết chỉ nằm trong đầu người thiết kế, đội ngũ thường chỉ nhận ra chúng đã sai khi queue tăng, p99 vượt SLO, state phình to hoặc một thay đổi nghiệp vụ làm graph khó kiểm soát. Một decision record tốt biến giả thiết thành điều có thể đo, gắn người chịu trách nhiệm và quy định hành động khi điều kiện không còn đúng.

Bài này thuộc chương **Lựa chọn mô hình** của module `DATAFLOW_PROGRAMMING`. Nội dung hướng dẫn lập decision record cho dataflow, phân biệt fact/assumption/hypothesis/constraint, xác định ngưỡng thay đổi mô hình, theo dõi bằng chứng, quản lý vòng đời quyết định và thực hiện migration có kiểm soát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dữ kiện đã xác minh, giả thiết, giả thuyết cần thử nghiệm và ràng buộc bắt buộc.
2. Ghi lại vì sao chọn imperative, dataflow, batch, stream, async, reactive hoặc distributed execution.
3. Chuyển các giả thiết thành chỉ số, ngưỡng và cửa sổ quan sát có thể kiểm chứng.
4. Xác định trigger khiến mô hình hiện tại không còn đáp ứng yêu cầu.
5. Phân biệt thay đổi mô hình với tuning tham số hoặc tăng capacity.
6. Lập decision record có owner, evidence, review date, rollback và trạng thái.
7. Thiết kế thử nghiệm trước khi chuyển execution model.
8. Theo dõi quyết định sau triển khai và cập nhật khi workload/requirement đổi.

## 1. Vì sao cần ghi lại giả thiết?

Mô hình dataflow thường được chọn dựa trên một bức tranh workload tại thời điểm thiết kế: số record, kích thước payload, số nhánh độc lập, mức độ stateful, latency budget, khả năng replay và capacity của downstream. Những điều này có thể thay đổi.

Ví dụ, một pipeline đồng bộ xử lý 200 record mỗi phút có thể đơn giản và dễ vận hành. Khi một đối tác bắt đầu gửi burst 20.000 record, cùng pipeline có thể giữ request quá lâu, tạo backlog và không còn đáp ứng p99. Vấn đề không nhất thiết là thuật toán sai; giả thiết về tốc độ đầu vào và mức concurrency đã không còn đúng.

Ghi lại giả thiết giúp:

- Làm rõ lý do chọn mô hình và những điều kiện khiến lựa chọn đó hợp lý.
- Phân biệt yêu cầu thật sự với dự đoán chưa có bằng chứng.
- Biết cần đo gì sau khi triển khai và ai theo dõi.
- Phát hiện sớm khi workload hoặc business requirement lệch khỏi thiết kế.
- Tránh thay framework chỉ vì một metric xấu có thể được giải quyết bằng tuning.
- Giúp người tiếp quản hiểu quyết định lịch sử và giới hạn của nó.
- Có căn cứ để so sánh chi phí migration với lợi ích dự kiến.

### Quyết định mô hình có thời hạn hiệu lực

Một quyết định nên được xem là hợp lệ trong một miền điều kiện: loại input, tốc độ, kích thước state, latency, failure rate, dependency và khả năng vận hành. Khi hệ thống rời miền đó, quyết định cần được xem xét lại.

Không phải mọi thay đổi đều yêu cầu đổi mô hình. Có khi chỉ cần tăng batch size, điều chỉnh partition, tối ưu operator hoặc cấp thêm connection. Decision record cần nêu rõ tín hiệu nào chỉ kích hoạt tuning và tín hiệu nào cho thấy giả thiết nền đã bị phá vỡ.

## 2. Phân biệt fact, assumption, hypothesis và constraint

Bốn loại thông tin này không nên bị ghi chung thành “requirement”.

| Loại | Ý nghĩa | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| Fact | Đã được đo hoặc xác nhận từ nguồn đáng tin | Input hiện tại trung bình 5.000 event/giây trong giờ cao điểm | Ghi nguồn, thời điểm và phạm vi đo. |
| Assumption | Tạm coi là đúng để thiết kế, chưa đủ bằng chứng | Burst không vượt 2 lần mức trung bình trong 15 phút | Gắn owner, confidence và cách xác minh. |
| Hypothesis | Dự đoán cần kiểm chứng bằng thử nghiệm | Chuyển sang async fan-out sẽ giảm p95 30% | Đặt experiment, baseline và tiêu chí pass/fail. |
| Constraint | Điều kiện bắt buộc do nghiệp vụ/kỹ thuật/vận hành | Dữ liệu phải được xử lý trong region quy định | Xem như giới hạn thiết kế; nếu đổi phải có phê duyệt. |

### Ví dụ phân loại

- “Producer gửi trung bình 2 MB/s” là fact nếu lấy từ broker metrics trong một cửa sổ đủ đại diện.
- “Mức tải sẽ không tăng quá 10% mỗi quý” là assumption nếu chưa có cam kết hoặc forecast được duyệt.
- “Partition thêm sẽ cải thiện throughput tuyến tính” là hypothesis cần benchmark; contention và hot key có thể làm điều đó sai.
- “Không được mất event đã xác nhận” là constraint về durability/delivery, cần chuyển thành guarantee và test cụ thể.

Một con số không tự động là fact. Cần ghi cách đo, khoảng thời gian, môi trường và độ tin cậy. Một assumption có confidence cao vẫn là assumption cho tới khi được xác minh.

## 3. Các nhóm giả thiết cần ghi cho dataflow

Không cần ghi mọi chi tiết triển khai. Hãy ghi các giả thiết có thể làm thay đổi correctness, execution model, capacity hoặc operational cost.

### Workload và hình dạng dữ liệu

- Event/record mỗi giây hoặc mỗi batch; average, peak, burst và tốc độ tăng trưởng.
- Payload size trung bình, p95 và maximum; tỷ lệ record lớn/nhỏ.
- Số partition, key cardinality, skew và tỷ lệ hot key.
- Fan-out/fan-in trung bình và tối đa; số dependency trên một record.
- Tỷ lệ dữ liệu lỗi, duplicate, late và out-of-order.
- Batch size, batch interval và kích thước backfill lớn nhất.

### Dependency và semantics

- Nhánh nào độc lập, nhánh nào cần thứ tự theo key hoặc global order.
- Dependency có thể biểu diễn thành DAG hay có feedback/state cycle.
- Dữ liệu có thể recompute hay cần giữ intermediate result.
- Kết quả có deterministic không; source có version/snapshot ổn định không.
- Có yêu cầu exactly-once effect, at-least-once delivery hay chỉ best effort.
- Side effect có idempotent, transactional hoặc compensatable không.

### Time và latency

- End-to-end latency budget và SLO p50/p95/p99.
- Event time, ingestion time, processing time và allowed lateness.
- Mức độ chấp nhận stale data; freshness objective.
- Deadline, timer, business calendar và thời gian sống của process.
- Tỷ lệ event đến muộn và độ trễ tối đa từ producer.

### State và durability

- State entries, bytes, cardinality và tốc độ tăng.
- State TTL, window retention, join horizon và cache lifetime.
- Checkpoint interval, snapshot size, restore duration.
- RPO/RTO, replay horizon và khả năng khôi phục source offset.
- Có cần durable workflow state qua restart/deploy hay không.

### Resource và dependency ngoài

- CPU quota, memory limit, network bandwidth và storage IOPS.
- Database connection pool, API rate limit, broker quota và concurrency cap.
- Executor size, queue capacity, in-flight limit và retry budget.
- Dependency nào có latency/availability biến động hoặc maintenance window.

### Vận hành và tổ chức

- Ai trực hệ thống, ai sở hữu schema, graph và source/sink.
- Khả năng quan sát queue, lag, watermark, state và lineage.
- Mức độ trưởng thành của deployment, rollback, schema migration và incident response.
- Số lượng service/runtime cần vận hành và kỹ năng của đội ngũ.

## 4. Decision record cho lựa chọn mô hình

Decision record là tài liệu ngắn ghi bối cảnh, lựa chọn, lý do, giả thiết, bằng chứng và điều kiện xem xét lại. Có thể dùng ADR (Architecture Decision Record) hoặc một mẫu tương đương trong repository.

Một record hữu ích nên có các trường:

| Trường | Nội dung cần ghi |
| --- | --- |
| ID và trạng thái | Mã quyết định, proposed/accepted/superseded/rejected. |
| Context | Bài toán, phạm vi graph, actor và hệ thống liên quan. |
| Decision | Mô hình được chọn và ranh giới áp dụng. |
| Alternatives | Những lựa chọn đã cân nhắc và lý do chưa chọn. |
| Assumptions | Giả thiết có ID, owner, confidence và cách xác minh. |
| Evidence | Metric, benchmark, incident, test hoặc contract hỗ trợ quyết định. |
| Consequences | Lợi ích, chi phí, failure mode và operational burden. |
| Triggers | Ngưỡng/cửa sổ quan sát khiến phải review hoặc chuyển mô hình. |
| Actions | Tuning, experiment, migration hoặc rollback cần thực hiện. |
| Ownership | Người chịu trách nhiệm theo dõi và người phê duyệt thay đổi. |
| Review date | Ngày xem lại hoặc sự kiện buộc review sớm. |

### Mẫu decision record

```yaml
decision_id: ADR-DATAFLOW-014
title: Chọn batch dataflow cho báo cáo doanh thu
status: accepted
scope: sales-reporting
decision:
  model: batch-dag
  runtime: in-process
  reason: input snapshot hữu hạn, chạy theo lịch và có thể replay
assumptions:
  - id: A1
    statement: peak_input_rate không vượt 2x baseline
    confidence: medium
    owner: data-platform
    validation: broker metrics theo giờ cao điểm
  - id: A2
    statement: report freshness 30 phút đáp ứng nghiệp vụ
    confidence: high
    owner: product-analytics
    validation: xác nhận SLA với consumer
evidence:
  - benchmark: benchmark-2026-12
  - metric_window: 30 days
triggers:
  - metric: report_completion_lag_seconds
    condition: above 1800 seconds for 3 consecutive runs
    action: review micro-batch or streaming model
  - event: consumer freshness requirement changes
    action: reopen decision
owner: data-platform
review_date: 2027-03-01
```

Các giá trị trong mẫu chỉ minh họa cấu trúc. Ngưỡng phải lấy từ SLA, benchmark và chi phí thực tế của hệ thống, không sao chép mặc định sang production.

### Viết giả thiết theo dạng có thể kiểm chứng

Một câu giả thiết tốt nên có:

- **Statement:** điều ta đang tạm coi là đúng.
- **Scope:** service, dataset, tenant, graph version hoặc workload nào.
- **Metric/observation:** dữ liệu dùng để kiểm chứng.
- **Threshold:** ranh giới được xem là còn đúng.
- **Window:** thời gian/cỡ mẫu cần quan sát.
- **Owner:** ai chịu trách nhiệm xác minh.
- **Action:** làm gì nếu giả thiết sai.

Ví dụ tốt: “Trong 30 ngày gần nhất, p99 event-to-sink dưới 5 giây ở peak 8.000 event/giây; nếu p99 vượt 5 giây trong 3 cửa sổ 15 phút liên tiếp dù queue và downstream còn capacity, đội Data Platform chạy benchmark operator parallelism và đánh giá lại synchronous boundary.”

Ví dụ yếu: “Hệ thống sẽ nhanh và tải không lớn.” Câu này không có scope, metric, ngưỡng hoặc hành động.

## 5. Gắn confidence và mức độ rủi ro

Không phải mọi assumption đều đáng ưu tiên kiểm chứng như nhau. Có thể đánh giá theo hai trục:

- **Confidence:** mức tin cậy dựa trên bằng chứng hiện có (low/medium/high).
- **Impact if false:** hậu quả nếu giả thiết sai (low/medium/high).

| Confidence | Impact | Ưu tiên | Cách xử lý |
| --- | --- | --- | --- |
| High | Low | Thấp | Theo dõi định kỳ. |
| Low | Low | Trung bình thấp | Kiểm chứng khi có cơ hội hoặc trước mở rộng. |
| High | High | Trung bình | Giữ metric guardrail và review khi context đổi. |
| Low | High | Cao | Thử nghiệm sớm, giới hạn rollout hoặc thiết kế fallback. |

Một assumption low-confidence/high-impact có thể làm lựa chọn mô hình mất hiệu lực hoàn toàn. Ví dụ chưa biết source có thể replay hay không nhưng quyết định dựa vào at-least-once replay; cần xác minh trước khi dựa vào cơ chế recovery đó.

### Risk register liên kết decision record

Với mỗi assumption quan trọng, ghi failure mode nếu sai, khả năng phát hiện, biện pháp giảm thiểu và người sở hữu. Tránh tạo risk register tách rời mà không liên kết về quyết định hoặc metric cụ thể.

## 6. Biến giả thiết thành ngưỡng đo được

Ngưỡng thay đổi mô hình phải gắn với điều hệ thống cần bảo vệ. Không chọn một con số chỉ vì metric có thể đo được.

### Workload thresholds

| Giả thiết | Chỉ số | Trigger review có thể dùng |
| --- | --- | --- |
| Batch kết thúc trong cửa sổ vận hành | Job duration, schedule lag | Job vượt deadline trong nhiều lần chạy liên tiếp. |
| Số record nằm trong capacity | Input rate, queue age, queue depth | Queue age tăng liên tục và completion rate không theo kịp input. |
| Partition phân bố tương đối đều | Per-partition lag/throughput | Một số partition có lag lớn kéo dài dù tổng capacity còn. |
| Payload nằm trong memory budget | p95/max payload bytes, heap, GC | Heap/GC vượt budget khi tải đại diện. |
| Fan-out vẫn kiểm soát được | Child tasks per parent, in-flight | Fan-out vượt limit và tạo burst/rejection. |

### Latency and freshness thresholds

- End-to-end p95/p99 so với SLO.
- Event-to-processing lag và processing-to-sink lag.
- Watermark delay và late-event ratio.
- Batch completion lag so với consumer freshness requirement.
- Time spent in queue so với compute time.

### State and recovery thresholds

- State bytes/entries so với storage/memory budget.
- Checkpoint duration và checkpoint failure rate.
- Restore time so với RTO.
- Replay duration so với recovery window.
- State cleanup lag và tỷ lệ expired state còn được đọc.

### Correctness and business thresholds

- Duplicate side effect, missing record hoặc reconciliation mismatch.
- Stale result/version mismatch giữa graph và consumer.
- Late event vượt allowed lateness.
- Workflow transition bị reject hoặc compensation tăng.
- Số process phải manual recovery.

### Operational thresholds

- Incident frequency, time-to-detect và time-to-recover.
- Số thao tác manual mỗi lần deploy/recovery.
- Số component cần on-call và số failure mode đội ngũ chưa có runbook.
- Chi phí compute/storage/network theo đơn vị output.

## 7. Chọn trigger đúng: cảnh báo, tuning hay đổi mô hình?

Một metric vượt ngưỡng không tự động có nghĩa cần đổi execution model. Phân loại phản ứng thành ba mức:

| Mức | Khi nào | Ví dụ hành động |
| --- | --- | --- |
| Observe/alert | Có dấu hiệu lệch nhưng chưa vi phạm requirement | Điều tra queue age, dependency latency và data skew. |
| Tune/capacity | Mô hình vẫn phù hợp; tham số/cấu hình chưa tối ưu | Tăng partition, chỉnh batch size, tối ưu operator, điều chỉnh executor. |
| Re-evaluate/change model | Giả thiết nền không còn đúng hoặc correctness/durability không thể đáp ứng | Batch → stream, sync → async graph, in-process → distributed, dataflow → hybrid workflow. |

### Ví dụ phân biệt

- Queue tăng do executor có parallelism thấp, trong khi dependency vẫn độc lập và downstream còn capacity: thử tuning worker/partition trước.
- Queue tăng vì producer liên tục vượt capacity và không thể backpressure: cần xem lại admission, contract và có thể đổi streaming architecture.
- p99 cao do một SQL query chậm: tối ưu query/connection pool trước khi phân tán graph.
- Process cần sống qua restart nhiều ngày nhưng chỉ được lưu trong future in-memory: đây là mismatch durability; cần durable workflow/job state.
- Business yêu cầu approval và compensation nhưng logic đang nằm rải rác trong callback: cần đánh giá tách workflow boundary.

### Trigger phải mô tả hành động

Một trigger tốt trả lời ba câu hỏi: điều kiện nào xảy ra, trong bao lâu/cỡ mẫu nào và ai sẽ làm gì. “Nếu hệ thống chậm thì xem lại” không phải trigger vận hành được.

## 8. Tránh trigger nhiễu và phản ứng quá mức

Metric dao động theo giờ, ngày, campaign và maintenance. Nếu mỗi lần vượt ngưỡng đều đổi cấu hình hoặc mô hình, hệ thống sẽ liên tục chuyển trạng thái mà không có đủ bằng chứng.

### Dùng cửa sổ và độ bền của tín hiệu

- Yêu cầu vượt ngưỡng trong nhiều cửa sổ liên tiếp thay vì một điểm đo đơn lẻ.
- So sánh cùng khung thời gian (weekday/weekend, peak/off-peak) khi workload có tính chu kỳ.
- Dùng percentile và phân phối, không chỉ average.
- Tách transient spike khỏi sustained saturation.
- Yêu cầu một lượng request/record tối thiểu trước khi kết luận p99 có ý nghĩa.

### Hysteresis

Đặt ngưỡng kích hoạt và ngưỡng phục hồi khác nhau để tránh flip-flop. Ví dụ chỉ mở review khi queue age trên 10 giây trong 3 cửa sổ 5 phút; sau khi thay đổi, chỉ xem đã ổn định khi queue age dưới 4 giây trong 6 cửa sổ liên tiếp. Số liệu này chỉ minh họa cách đặt hysteresis, không phải chuẩn chung.

### Kết hợp nhiều tín hiệu

Một trigger có thể cần nhiều điều kiện đồng thời:

```text
REVIEW nếu:
  p99_latency > SLO trong 3 cửa sổ liên tiếp
  AND queue_age tăng
  AND downstream_latency không giải thích phần lớn độ trễ
  AND tuning hiện tại đã chạm capacity budget
```

Điều này tránh đổi mô hình khi nguyên nhân thực tế nằm ở một dependency ngoài hoặc một regression đơn lẻ.

### Không dùng metric cardinality cao làm trigger tổng hợp

Trigger vận hành nên dựa trên metric aggregate theo operator, partition group, tenant tier hoặc dependency. Event ID/user ID thuộc log/trace điều tra; không đưa chúng thành label metric.

## 9. Điều kiện thay đổi theo từng trục mô hình

Mỗi kiểu chuyển đổi cần có trigger khác nhau. Ghi rõ assumption bị phá vỡ và mô hình thay thế giải quyết giới hạn nào.

### Imperative pipeline → dataflow graph

Cân nhắc khi:

- Nhánh độc lập tăng lên và phải quản lý bằng nested callback/condition phức tạp.
- Thời gian chạy bị chi phối bởi dependency chain và có cơ hội parallelize rõ ràng.
- Nhiều consumer cần cùng intermediate result hoặc cần cache/recompute theo node.
- Cần quan sát lineage, retry hoặc scheduling theo từng stage.
- Thay đổi một bước thường buộc sửa nhiều đoạn điều khiển thứ tự.

Không chuyển chỉ vì có hai hàm có thể chạy song song. Nếu dependency ít, thời gian ngắn và không cần scheduler riêng, imperative code vẫn có thể dễ bảo trì hơn.

### Synchronous → asynchronous composition

Cân nhắc khi:

- I/O latency chiếm phần lớn thời gian và các dependency độc lập có thể overlap.
- Request thread bị giữ trong lúc chờ remote call, làm giảm throughput.
- Fan-out/fan-in có thể biểu diễn bằng future/continuation mà không cần block.
- Có executor, cancellation, timeout, admission control và error policy phù hợp.

Không chuyển chỉ để giảm thread count. Async làm phức tạp error propagation, tracing, cancellation và lifecycle; nếu công việc CPU nhỏ hoặc cần thứ tự tuần tự, sync có thể tốt hơn.

### Batch → micro-batch/stream

Cân nhắc khi:

- Freshness requirement thấp hơn batch interval hiện tại một cách bền vững.
- Batch thường xuyên trễ deadline dù đã tối ưu compute và I/O.
- Consumer cần phản ứng với event trước lần batch tiếp theo.
- Có thể xác định event time, late-event policy, state TTL, replay và backpressure.

Giữ batch nếu dữ liệu có snapshot hữu hạn, consumer chấp nhận freshness hiện tại và chi phí streaming state/operations lớn hơn lợi ích.

### In-process → distributed dataflow

Cân nhắc khi:

- Một process không thể đáp ứng CPU/memory/network budget sau khi đã tối ưu và scale dọc hợp lý.
- Partition độc lập có thể phân phối mà không phá ordering/consistency.
- Cần fault isolation hoặc scale-out theo từng stage/resource.
- Dữ liệu và compute có thể partition/rebalance; checkpoint và recovery semantics đã rõ.

Không phân tán chỉ vì số record tăng. Network, serialization, coordination, checkpoint và vận hành có thể làm latency/cost cao hơn. Nếu hot key hoặc global state là bottleneck, thêm node không tự giải quyết.

### Dataflow → hybrid workflow + dataflow

Cân nhắc khi:

- Bước tiếp theo phụ thuộc approval, policy decision, human action, timer hoặc business state.
- Process phải durable qua restart/deploy và cần pause/resume/manual intervention.
- Side effect cần compensation hoặc audit theo process.
- Callback graph đang giữ business lifecycle trong memory hoặc logic rẽ nhánh khó truy vết.

Workflow nên sở hữu trạng thái nghiệp vụ; dataflow sở hữu computation graph và data state. Đặt contract có process ID, input version, result status, idempotency key và lineage reference.

## 10. Ví dụ decision record: báo cáo doanh thu

### Bối cảnh ban đầu

Một nhóm xây báo cáo doanh thu theo cửa hàng. Source tạo file snapshot mỗi đêm; graph đọc file, validate, normalize, group theo cửa hàng/ngày, enrich catalog/tỷ giá rồi ghi bảng report. Consumer chấp nhận kết quả trước 06:00.

Quyết định ban đầu là batch DAG chạy trong một runtime. Các giả thiết chính:

| ID | Giả thiết | Bằng chứng ban đầu | Owner |
| --- | --- | --- | --- |
| A1 | Input đóng theo snapshot mỗi ngày | Source contract và manifest | Source team |
| A2 | Report hoàn tất trong 20 phút | Benchmark dữ liệu 30 ngày | Data platform |
| A3 | Consumer chỉ cần kết quả trước 06:00 | SLA consumer | Product analytics |
| A4 | Có thể replay snapshot khi job lỗi | Retention và read permission của object store | Data platform |
| A5 | Group key phân bố đủ đều | Phân tích key histogram | Analytics engineering |

### Điều kiện review

- Job completion p95 vượt 20 phút trong 5 lần chạy liên tiếp.
- Job có nguy cơ vượt 06:00 trong hai ngày liên tiếp.
- Consumer thay đổi freshness requirement thành cập nhật dưới 2 phút.
- Snapshot không còn đóng hoặc source bắt đầu phát event liên tục.
- Một hot store/partition gây straggler không thể xử lý bằng repartition/local combine.

### Hành động theo trigger

| Trigger | Bước đầu | Khi nào đổi mô hình |
| --- | --- | --- |
| Job chậm nhưng CPU còn thấp | Profile I/O, query và object-store latency | Chỉ khi dependency/latency pattern yêu cầu async hoặc parallel I/O rộng hơn. |
| Một partition chậm | Kiểm tra skew, key và partition strategy | Nếu cần rebalancing/scale-out, đánh giá distributed graph. |
| Job vượt deadline do input tăng đều | Benchmark chunk, worker và incremental processing | Nếu batch không còn đáp ứng freshness/deadline sau tuning, chuyển micro-batch/stream. |
| Consumer cần freshness dưới 2 phút | Xác nhận event source và event-time semantics | Chuyển stream nếu source, state, replay và operations đáp ứng được. |

Quyết định mới không nên ghi “chuyển sang stream vì dữ liệu lớn”. Hãy ghi giả thiết nào đã sai, bằng chứng nào cho thấy batch không còn đáp ứng requirement và chi phí mới được chấp nhận là gì.

## 11. Ghi trigger bằng metric và sự kiện

Không phải mọi điều kiện thay đổi mô hình đều thể hiện bằng metric. Có ba nhóm trigger:

| Nhóm | Ví dụ | Cách phát hiện |
| --- | --- | --- |
| Quantitative trigger | p99, queue age, state bytes, checkpoint duration, cost/output | Metrics, SLO dashboard, capacity report. |
| Qualitative/contract trigger | Consumer yêu cầu freshness mới, source đổi delivery semantics, cần human approval | Contract review, product change, architecture review. |
| Failure/incident trigger | Mất dữ liệu, restore không đạt RTO, retry lặp side effect, manual recovery tăng | Incident/postmortem, recovery drill, reconciliation. |

### Metric cần gắn với giả thiết

| Assumption | Metric/evidence | Trigger ví dụ |
| --- | --- | --- |
| Input burst nằm trong capacity | `input_rate`, `queue_age`, `queue_depth` | Queue age vượt SLO trong nhiều cửa sổ và completion rate thấp hơn input rate. |
| Batch đủ freshness | `batch_completion_lag_seconds` | Job không còn hoàn tất trước deadline. |
| State nằm trong budget | `state_bytes`, `state_entries`, `checkpoint_duration` | State tăng liên tục và checkpoint vượt RTO budget. |
| Partition đủ cân bằng | `partition_lag`, `records_per_partition` | Một partition giữ lag trong khi các partition khác idle. |
| Async giúp overlap I/O | `dependency_latency`, `request_thread_occupancy`, `p99` | Worker bị giữ khi chờ I/O và latency SLO vi phạm. |
| Workflow chưa cần durable state | `process_restart_loss`, `manual_replay_count` | Process phải resume qua restart nhưng state hiện tại không durable. |

Dùng tên metric ổn định, đơn vị rõ, scope và label có cardinality kiểm soát. Mỗi trigger cần link tới dashboard/runbook hoặc owner có thể điều tra.

### Trigger theo event

Một số sự kiện phải mở decision review ngay cả khi metric hiện tại vẫn tốt:

- Business contract thay đổi SLA/freshness hoặc yêu cầu approval/audit mới.
- Source chuyển từ file snapshot sang event liên tục.
- Downstream bỏ hỗ trợ batch API hoặc áp rate limit mới.
- Quy định retention/residency buộc thay đổi nơi lưu state.
- Team ownership hoặc on-call capability thay đổi đáng kể.
- Runtime/library hết support hoặc có lỗ hổng ảnh hưởng execution model.

## 12. Hysteresis, escalation và quyết định không tự động

Trigger nên mở một review, không nhất thiết tự động đổi kiến trúc. Thay đổi model có thể kéo theo schema, checkpoint, deployment, cost và semantics mới.

### Ba mức escalation

1. **Watch:** metric tiến gần threshold; tăng quan sát hoặc kiểm tra data quality.
2. **Review:** threshold bị vượt đủ lâu/cỡ mẫu; owner phân tích nguyên nhân và quyết định tune hay đổi mô hình.
3. **Migration:** có quyết định được phê duyệt, experiment đạt tiêu chí và rollback plan sẵn sàng.

### Ví dụ state transition của decision

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted: evidence and owner approved
    Accepted --> Watch: trigger approaches
    Watch --> Accepted: signal recovers
    Watch --> Review: threshold sustained
    Review --> Accepted: tune is sufficient
    Review --> Migration: model mismatch confirmed
    Migration --> Superseded: new model validated
    Migration --> Accepted: rollback
    Superseded --> [*]
```

### Hysteresis cho review và recovery

Nếu trigger bật khi p99 vượt 2 giây, đừng đóng review ngay khi p99 giảm xuống 1,99 giây trong một phút. Chọn ngưỡng recovery thấp hơn, cửa sổ ổn định dài hơn và xác nhận các guardrail khác cũng hồi phục.

Ngưỡng escalation cần tương ứng mức độ rủi ro. Một vi phạm durability hoặc cross-tenant correctness có thể cần hành động ngay; một spike latency ngắn có thể chỉ cần quan sát.

## 13. Phân biệt thay đổi mô hình với tuning

Trước khi chuyển model, kiểm tra các tầng theo thứ tự:

| Tầng | Câu hỏi | Ví dụ điều chỉnh |
| --- | --- | --- |
| Code/algorithm | Có thuật toán hoặc query kém hiệu quả không? | Index, vectorization, tránh recompute, giảm allocation. |
| Operator tuning | Granularity, batch, buffer hoặc parallelism đã phù hợp chưa? | Chunk size, batch size, partition count, operator fusion. |
| Resource/capacity | Hệ thống có thiếu CPU, memory, connection hoặc quota không? | Scale worker trong budget, tăng pool/limit có kiểm soát. |
| Topology/model | Giả thiết về dependency, time, durability hoặc ownership đã sai chưa? | Batch → stream, in-process → distributed, dataflow → workflow hybrid. |

Nếu tăng worker chỉ chuyển bottleneck sang database, mô hình chưa chắc cần thay. Nếu mọi tuning hợp lý đều không đáp ứng freshness vì batch chờ snapshot theo lịch, đó là dấu hiệu requirement và model không còn khớp.

### Dấu hiệu model mismatch

- Yêu cầu mới không thể biểu diễn an toàn bằng abstraction hiện tại.
- Correctness phải dựa vào một loại state/durability mà runtime hiện tại không cung cấp.
- Workload shape thay đổi bản chất: hữu hạn thành liên tục, single-process thành partitioned multi-node.
- Business state/approval/compensation trở thành trung tâm của flow.
- Chi phí workaround, glue code và manual operation vượt chi phí migration.

### Dấu hiệu chưa đủ để đổi model

- Một benchmark đơn lẻ không đại diện workload production.
- Một spike queue hoặc CPU chỉ xảy ra trong maintenance window.
- Một query hoặc operator chưa được profile/tối ưu.
- Capacity chưa được cấu hình theo quota đã cấp.
- Dashboard thiếu metric nên nguyên nhân chưa rõ.

## 14. Thử nghiệm trước khi thay đổi

Mọi đề xuất đổi mô hình nên có experiment có thể bác bỏ giả thuyết, không chỉ demo happy path.

### Thiết kế experiment

1. Ghi baseline: cùng input, schema, output semantics, delivery guarantee và resource budget.
2. Chọn workload đại diện: average, peak, burst, skew, payload lớn và late event nếu có.
3. Định nghĩa metric: throughput, p95/p99, queue age, memory, state, recovery time và cost/output.
4. Đưa vào failure: worker restart, downstream timeout, duplicate, partial commit và backpressure.
5. Chạy candidate model trong shadow/canary hoặc môi trường cô lập.
6. So sánh correctness trước rồi mới so performance/cost.
7. Ghi giới hạn và trường hợp không đạt; không chỉ lưu kết quả tốt nhất.

### Bảng tiêu chí pass/fail

| Tiêu chí | Baseline | Candidate | Điều kiện pass |
| --- | --- | --- | --- |
| Output correctness | Output hiện tại | Output candidate | So sánh theo business invariant và tolerance đã duyệt. |
| p99 latency | Đo production/test | Đo cùng workload | Đạt SLO và không làm xấu consumer khác. |
| Throughput | Input rate hiện tại | Candidate capacity | Đạt peak/burst target có headroom. |
| Memory/state | Heap và state bytes | Candidate usage | Nằm trong budget và cleanup ổn định. |
| Recovery | Restore/replay hiện tại | Candidate recovery | Đạt RPO/RTO và không tạo duplicate side effect. |
| Operability | Runbook/on-call hiện tại | Candidate burden | Có metric, alert, rollback và owner. |
| Cost | Cost per output | Candidate cost | Lợi ích đủ bù migration/operation cost. |

### Không so sánh khác semantics

Một candidate stream có thể cho latency thấp hơn batch nhưng output tạm thời, late correction hoặc delivery semantics khác. So sánh phải tính cả freshness, finality, duplicate, ordering, recovery và chi phí vận hành. “Nhanh hơn” không có nghĩa “tương đương”.

## 15. Kế hoạch migration khi giả thiết bị phá vỡ

Khi quyết định đổi mô hình đã được chấp nhận, chia migration thành bước có thể quan sát và đảo ngược.

### Trình tự đề xuất

1. **Re-state decision:** ghi giả thiết cũ, bằng chứng sai lệch, requirement mới và mục tiêu của mô hình thay thế.
2. **Define semantic contract:** chốt ordering, delivery, replay, state, time, output finality và side effect.
3. **Map components:** source, operator, state store, checkpoint, sink, workflow boundary và observability.
4. **Plan data/state migration:** schema version, snapshot, backfill, dual-read/dual-write hoặc replay strategy.
5. **Build candidate:** triển khai trên workload representative và giữ capacity riêng.
6. **Shadow/canary:** so sánh output, latency, resource và failure behavior mà chưa chuyển toàn bộ traffic.
7. **Cutover:** chuyển theo partition/tenant/traffic slice với checkpoint/offset rõ ràng.
8. **Observe:** theo dõi guardrail, reconciliation, duplicate, lag và cost.
9. **Retire old path:** chỉ sau khi hết rollback window và dữ liệu/state đã được xác nhận.
10. **Supersede decision:** cập nhật record cũ trỏ tới quyết định mới và lưu lý do.

### Những gì phải giữ tương thích

- Event/schema version và serialization compatibility.
- Key/partition mapping và ordering guarantee.
- Idempotency key và sink commit semantics.
- Checkpoint/savepoint format hoặc quy trình rebuild state.
- Offset/replay boundary để tránh mất hoặc xử lý lặp record.
- Correlation/lineage để nối execution cũ và mới.

### Dual-run cần kiểm soát

Chạy song song hai mô hình giúp so sánh nhưng có thể nhân đôi side effect. Candidate nên dùng shadow sink/read-only output hoặc namespace riêng. Nếu cả hai ghi production, phải có ownership/cutover rule và idempotency rõ ràng; không để cùng event được hai pipeline commit hai lần.

## 16. Rollback và điều kiện dừng migration

Migration cần rollback plan trước khi canary, không đợi sự cố mới nghĩ cách quay lại.

### Rollback trigger

- Output mismatch vượt tolerance hoặc invariant bị vi phạm.
- Duplicate/missing side effect xuất hiện.
- Candidate không đạt p99/throughput/cost guardrail trong cửa sổ đánh giá.
- Checkpoint/restore hoặc replay không đạt RPO/RTO.
- Queue/state tăng không kiểm soát hoặc downstream bị quá tải.
- On-call không thể quan sát hoặc phục hồi lỗi theo runbook.

### Điều kiện rollback phải thực thi được

- Biết traffic/partition nào đã chuyển và offset/version cuối cùng.
- Có thể dừng candidate mà không mất dữ liệu đã commit.
- Sink có idempotency/reconciliation để xử lý output đã ghi.
- State mới có thể được bỏ, rebuild hoặc chuyển ngược theo kế hoạch.
- Old path còn đủ khả năng phục vụ rollback trong khoảng thời gian đã cam kết.
- Có người có quyền quyết định và thực hiện rollback.

Rollback không phải lúc nào cũng là “bật code cũ”. Nếu candidate đã ghi state/format mới hoặc phát side effect không thể đảo ngược, có thể cần forward-fix hoặc compensation. Ghi rõ giới hạn này trong decision record.

## 17. Version hóa và quản lý vòng đời quyết định

Decision record là tài liệu sống nhưng lịch sử quyết định phải được giữ nguyên. Khi điều kiện thay đổi, tạo revision hoặc decision mới thay vì âm thầm sửa lý do cũ.

### Trạng thái gợi ý

| Status | Ý nghĩa |
| --- | --- |
| Proposed | Đang thu thập evidence và alternatives. |
| Accepted | Đã phê duyệt và đang áp dụng. |
| Watch | Một hoặc nhiều assumption gần ngưỡng. |
| Under review | Trigger đã xảy ra; đang phân tích. |
| Superseded | Có decision mới thay thế; giữ link tới record mới. |
| Rejected | Đã cân nhắc nhưng không chọn. |
| Deprecated | Không còn áp dụng cho scope hiện tại. |

### Nội dung cần cập nhật khi review

- Assumption nào còn đúng, sai hoặc chưa đủ dữ liệu.
- Metric/evidence mới và thời điểm đo.
- Trigger nào đã xảy ra, hành động nào đã thực hiện.
- Có cần tune, experiment, migration hay chấp nhận risk không.
- Owner, review date và decision status mới.

### Review theo lịch và theo sự kiện

Đặt review cadence phù hợp với tốc độ thay đổi: sau rollout lớn, sau peak season, khi thêm source/consumer, khi đổi SLA, sau incident hoặc theo chu kỳ kiến trúc. Không nên review chỉ theo lịch nếu một trigger correctness/durability nghiêm trọng đã xảy ra; sự kiện rủi ro cao phải mở review ngay.

## 18. Ownership và trách nhiệm

Decision record không có owner thường trở thành tài liệu không được cập nhật.

| Vai trò | Trách nhiệm |
| --- | --- |
| Decision owner | Chịu trách nhiệm về lựa chọn, review và cập nhật record. |
| Data/platform owner | Cung cấp metrics, benchmark, capacity và runtime constraints. |
| Domain/product owner | Xác nhận freshness, correctness, business state và SLA. |
| Source/sink owner | Xác nhận schema, delivery, replay, rate limit và commit semantics. |
| SRE/operations | Xác nhận alert, runbook, recovery, on-call và rollback readiness. |
| Security/data governance | Xác nhận access, retention, residency và audit constraints khi liên quan. |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ, nhưng trách nhiệm phê duyệt requirement và vận hành vẫn cần được ghi rõ. Assumption thuộc service khác nên có owner xác nhận, không để team dataflow tự đoán.

## 19. Các lỗi thường gặp khi ghi giả thiết

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Viết assumption như fact | Người đọc không biết điều gì chưa được xác minh | Gắn type, confidence, source và owner. |
| Chỉ ghi average workload | Bỏ qua burst, skew và tail latency | Ghi peak, p95/p99, payload distribution và cửa sổ tải. |
| Không có trigger định lượng | Không biết khi nào phải review | Gắn metric, threshold, duration và action. |
| Trigger chỉ dựa trên một metric | Đổi model sai nguyên nhân | Kết hợp queue, dependency latency, capacity và correctness. |
| Mọi threshold đều tự động migration | Tạo thay đổi liên tục và rủi ro | Trigger mở review; migration cần evidence/approval. |
| Không ghi alternatives | Không hiểu trade-off và lý do loại bỏ | Ghi ít nhất lựa chọn gần nhất và chi phí của nó. |
| Không ghi assumption owner | Không ai xác minh dependency ngoài | Giao owner theo source/domain/platform. |
| Không có review date | Quyết định cũ tồn tại sau khi context đổi | Review theo lịch và event trigger. |
| Không ghi rollback | Migration không thể đảo ngược an toàn | Xác định offset/state/side effect và rollback window. |
| So sánh candidate khác semantics | Chọn theo latency nhưng làm sai correctness | So sánh cùng delivery, ordering, finality và recovery guarantee. |
| Dùng metric label có ID duy nhất | Cardinality tăng và hệ thống monitoring quá tải | Giữ ID trong log/trace; metric dùng dimension hữu hạn. |

## 20. Checklist cho một decision record có thể vận hành

**Context và lựa chọn**

- [ ] Mục tiêu hệ thống, scope và consumer đã được mô tả.
- [ ] Data dependency và business control dependency đã được phân biệt.
- [ ] Mô hình được chọn, alternatives và lý do loại bỏ đã được ghi.
- [ ] Ranh giới source, graph, state, sink và workflow được xác định.

**Assumptions và evidence**

- [ ] Mỗi assumption có ID, statement, scope, confidence và owner.
- [ ] Fact có nguồn, khoảng thời gian và phương pháp đo.
- [ ] Hypothesis có experiment và pass/fail criteria.
- [ ] Constraint có owner/authority và cách kiểm tra tuân thủ.
- [ ] Impact nếu assumption sai đã được đánh giá.

**Trigger và phản ứng**

- [ ] Trigger có metric/event, threshold, window và action.
- [ ] Có hysteresis hoặc rule tránh false positive.
- [ ] Phân biệt observe, tune/capacity và model change.
- [ ] Có owner và link tới dashboard/runbook.

**Migration và vòng đời**

- [ ] Experiment dùng workload/semantics đại diện.
- [ ] Có shadow/canary, cutover và reconciliation plan.
- [ ] Có rollback trigger, state/offset plan và rollback owner.
- [ ] Có review date, trạng thái và link decision thay thế.

## 21. Mẫu ngắn để dùng trong review

Có thể dùng mẫu dưới đây trong pull request hoặc architecture review khi thay đổi mô hình:

```text
DECISION:
  Chọn mô hình nào, cho scope nào?

WHY NOW:
  Requirement/trigger nào khiến cần đánh giá?

ASSUMPTIONS:
  A1: Statement | confidence | owner | evidence
  A2: Statement | confidence | owner | evidence

CURRENT EVIDENCE:
  Baseline, workload window, p95/p99, throughput, state, failures

TRIGGER:
  Metric/event + threshold + duration/sample + action

ALTERNATIVES:
  Tune current model | candidate model A | candidate model B

MIGRATION:
  Experiment, semantic compatibility, canary, cutover

ROLLBACK:
  Trigger, offset/state handling, side-effect reconciliation, owner

REVIEW:
  Decision owner, review date, status, superseding record
```

Mẫu ngắn không thay thế decision record đầy đủ cho thay đổi có ảnh hưởng lớn. Nó giúp review phát hiện thiếu evidence hoặc trigger trước khi triển khai.

## 22. Bài tập tự kiểm tra

**Câu 1.** Fact khác assumption ở điểm nào?

**Đáp án:** Fact đã được đo/xác nhận với nguồn và phạm vi cụ thể; assumption là điều tạm coi đúng để thiết kế và cần được theo dõi/xác minh.

**Câu 2.** “Hệ thống sẽ xử lý tải lớn” có phải assumption tốt không?

**Đáp án:** Không. Cần xác định input rate, peak/burst, payload size, cửa sổ đo, threshold, owner và hành động khi vượt.

**Câu 3.** Vì sao p99 vượt SLO một lần chưa đủ để tự động đổi mô hình?

**Đáp án:** Có thể là transient spike hoặc downstream incident. Cần cửa sổ, cỡ mẫu, dependency metrics và phân tích nguyên nhân; trigger thường mở review.

**Câu 4.** Khi nào batch nên được đánh giá chuyển sang stream?

**Đáp án:** Khi freshness requirement thấp hơn batch interval hoặc batch liên tục trễ deadline sau tuning, và hệ thống có event-time, state, replay, backpressure cùng năng lực vận hành phù hợp.

**Câu 5.** Nếu p99 cao do database query chậm, có nên phân tán dataflow ngay không?

**Đáp án:** Không. Profile/tối ưu query và connection/capacity trước; phân tán graph không sửa được bottleneck nằm ở database.

**Câu 6.** Một decision record cần ghi gì ngoài mô hình được chọn?

**Đáp án:** Context, alternatives, assumptions, evidence, consequences, trigger, action, owner, review date và rollback.

**Câu 7.** Hysteresis giúp gì cho trigger?

**Đáp án:** Tạo ngưỡng kích hoạt và phục hồi khác nhau, tránh review/scale/rollback lặp lại do metric dao động quanh một ngưỡng.

**Câu 8.** Vì sao cần kiểm tra correctness trước khi so performance của candidate?

**Đáp án:** Candidate có thể nhanh hơn nhưng thay đổi ordering, finality, duplicate, delivery hoặc recovery semantics; performance không bù được kết quả sai.

**Câu 9.** Khi nào đổi `CompletableFuture` sang durable workflow?

**Đáp án:** Khi process phải sống qua restart/deploy, chờ approval/timer nhiều giờ/ngày, có pause/resume, audit hoặc compensation mà future in-memory không đảm bảo.

**Câu 10.** Ai nên sở hữu assumption về rate limit của downstream API?

**Đáp án:** Owner của API/service xác nhận contract; decision owner của dataflow liên kết assumption đó với concurrency limit và trigger review.

## Ghi nhớ

- Mô hình chỉ phù hợp trong miền giả thiết về workload, dependency, time, state, durability, resource và vận hành.
- Phân biệt fact, assumption, hypothesis và constraint; ghi source, confidence, owner và cách xác minh.
- Decision record cần context, lựa chọn, alternatives, evidence, consequences, trigger, action, owner và review date.
- Trigger phải có metric/event, threshold, cửa sổ/cỡ mẫu và hành động cụ thể.
- Dùng nhiều tín hiệu và hysteresis để tránh phản ứng với spike hoặc metric nhiễu.
- Phân biệt observe, tune/capacity và model change; kiểm tra bottleneck trước khi migration.
- Thay đổi requirement như freshness, durability, approval hoặc event continuity có thể làm giả thiết nền mất hiệu lực.
- Candidate phải được kiểm chứng bằng workload và semantics tương đương, gồm failure/recovery và cost/operability.
- Migration cần shadow/canary, state/offset plan, reconciliation và rollback trigger.
- Decision record phải có owner và được review khi trigger xảy ra hoặc context thay đổi.

Một lựa chọn mô hình tốt không phải là lựa chọn không bao giờ thay đổi. Đó là lựa chọn có **giả thiết được công khai, bằng chứng có thể kiểm tra và điều kiện chuyển đổi được thống nhất trước khi hệ thống vượt khỏi giới hạn an toàn**.
