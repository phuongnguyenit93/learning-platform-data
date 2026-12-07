# Đọc kế hoạch thực thi để kiểm chứng tối ưu thực sự

## 1. Vì sao cần đọc execution plan?

Một thay đổi trong code hoặc cấu hình chưa chứng minh graph chạy tốt hơn. Ta có thể thêm filter, tăng parallelism, bật operator fusion hoặc thay join strategy, nhưng runtime có thể tạo physical plan khác với điều ta dự kiến. Optimizer có thể bỏ qua hint, không đẩy được predicate xuống source, thêm một shuffle mới hoặc chọn join phù hợp với statistics cũ nhưng không phù hợp với dữ liệu hiện tại.

**Execution plan** cho biết runtime dự định hoặc đang thực hiện phép tính bằng những operator, task, exchange, partition và dependency nào. Đọc plan giúp trả lời:

- Operator nào thực sự được chạy?
- Filter và projection có được đẩy xuống source không?
- Dữ liệu có phải shuffle qua network không?
- Join dùng broadcast, hash join hay nested-loop?
- Aggregate có partial/final stage không?
- Operator nào được fusion vào cùng chain?
- Parallelism và partitioning có phù hợp workload không?
- State, queue và checkpoint có thể trở thành bottleneck ở đâu?

Plan chỉ là một phần bằng chứng. Plan tĩnh có thể chứa estimated rows/cost; runtime có thể thay đổi plan, gặp skew hoặc backpressure. Muốn xác nhận tối ưu thực sự, phải đối chiếu plan với metric thực thi, output correctness và thời gian phục hồi.

Bài này thuộc chương **Tối ưu đồ thị** của module **DATAFLOW_PROGRAMMING**. Ta sẽ học cách đọc logical plan, physical plan và runtime execution graph; nhận diện operator và boundary; so sánh plan trước/sau tối ưu; rồi xác minh bằng số liệu throughput, latency, network, state, checkpoint và recovery.

Sau bài học, bạn có thể:

1. Phân biệt logical plan, optimized logical plan, physical plan và runtime graph.
2. Đọc source, transformation, exchange, join, aggregate, sink và operator chain.
3. Diễn giải estimated rows, actual rows, cardinality, cost và parallelism.
4. Nhận diện filter pushdown, projection pruning, partial aggregation và join strategy.
5. Tìm network shuffle, data skew, spill, queue growth và backpressure.
6. Đối chiếu plan với metric thực tế để xác nhận tối ưu có hiệu quả.
7. Thiết kế phép đo baseline/candidate công bằng và kiểm tra correctness.
8. Viết kết luận tối ưu dựa trên bằng chứng, kể cả khi plan đẹp hơn nhưng runtime không nhanh hơn.

## 2. Bốn góc nhìn của một execution plan

Không phải mọi công cụ đều dùng cùng tên, nhưng thường có thể phân biệt bốn góc nhìn.

| Góc nhìn | Mô tả | Câu hỏi chính |
|---|---|---|
| Logical plan | Các phép tính nghiệp vụ và dependency | Hệ thống cần tính điều gì? |
| Optimized logical plan | Logical plan sau rewrite/optimization | Optimizer đã biến đổi phép tính ra sao? |
| Physical plan | Cách thực hiện bằng operator, join strategy, exchange, partition | Runtime dự định thực thi bằng cơ chế nào? |
| Runtime execution graph | Task, worker, chain, channel và trạng thái thực tế | Hệ thống đang chạy như thế nào? |

### 2.1. Logical plan

Logical plan thường biểu diễn những phép toán như:

```text
Source
  -> Filter(status = 'PAID')
  -> Project(account_id, amount)
  -> GroupBy(account_id, sum(amount))
  -> Sink
```

Nó mô tả ý nghĩa phép tính, chưa nhất thiết chỉ rõ dữ liệu đi qua network, dùng bao nhiêu worker hoặc join bằng thuật toán nào.

### 2.2. Optimized logical plan

Optimizer có thể:
- Đẩy filter gần source.
- Loại cột không cần dùng.
- Kết hợp các phép biến đổi tương đương.
- Đổi thứ tự join theo statistics.
- Rút gọn expression.
- Tạo partial aggregation để giảm dữ liệu trước shuffle.

Một rewrite hợp lệ phải giữ semantics. Nếu filter có side effect, expression không deterministic hoặc thứ tự xử lý có ý nghĩa, optimizer có thể không được phép đổi vị trí tùy tiện.

### 2.3. Physical plan

Physical plan chọn cách thực hiện cụ thể: scan loại nào, hash exchange hay broadcast exchange, hash join hay sort-merge join, aggregate local hay global, operator chain hay task riêng.

Đây là nơi kiểm tra một ý tưởng tối ưu đã được chuyển thành cấu trúc thực thi chưa.

### 2.4. Runtime graph

Khi job được submit, runtime có thể:
- Chia stage thành task/subtask.
- Gán worker và slot.
- Chọn hoặc điều chỉnh parallelism.
- Tạo channel và network connection.
- Áp dụng adaptive execution nếu engine hỗ trợ.
- Retry task hoặc thay đổi execution region khi lỗi.

Plan được in trước khi chạy có thể không phản ánh mọi thay đổi khi chạy thật. Hãy lấy cả plan trước thực thi và execution graph/plan sau khi runtime đã quyết định.

## 3. Đọc một graph từ source đến sink

Bắt đầu từ source và lần theo hướng dữ liệu đến sink. Với mỗi node, xác định input, output, số record/byte, parallelism, state và boundary.

```mermaid
flowchart LR
    S[Source scan] --> F[Filter]
    F --> P[Projection]
    P --> X["Exchange / repartition"]
    X --> A[Aggregate]
    A --> K[Sink]
```

| Thành phần | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| Source/Scan | Đọc file, log, database hoặc stream | Partition, split, bytes read, pushdown |
| Map/Transform | Biến đổi record | CPU time, input/output rate |
| Filter | Loại record không thỏa điều kiện | Selectivity và vị trí filter |
| Projection | Chỉ giữ field cần thiết | Bytes/record và field pruning |
| Exchange | Chuyển dữ liệu giữa task/partition | Network bytes, shuffle, buffer |
| Join | Kết hợp hai input | Join key, strategy, skew, state |
| Aggregate | Gom nhóm và tính toán | Partial/final stage, state size |
| Window/Timer | Tính theo event-time hoặc processing-time | Watermark, timer, late event |
| Sink | Ghi kết quả | Commit latency, throughput, retry |

### 3.1. Đọc hướng dữ liệu

Một số công cụ in sink ở đầu và source ở cuối; công cụ khác hiển thị source ở đầu. Đừng dựa vào vị trí dòng. Hãy đọc mũi tên hoặc quan hệ parent/child để xác định hướng dữ liệu.

### 3.2. Đừng nhầm node với worker

Một node trong physical plan có thể chạy nhiều parallel subtask. Một task chain có thể chứa nhiều operator. Một worker có thể chạy nhiều task. Vì vậy, số node trên sơ đồ không phải số worker, số thread hay số partition.

Cần tìm các trường như parallelism, task count, partition count, slot assignment và operator chain.

## 4. Các trường thường gặp trong plan

Tên trường tùy engine, nhưng những khái niệm sau thường xuất hiện.

| Trường | Ý nghĩa | Cách dùng |
|---|---|---|
| Operator/type | Loại phép tính | Nhận diện scan, filter, join, aggregate |
| Estimated rows | Số record optimizer dự đoán | Phát hiện cardinality estimate sai |
| Actual rows | Số record thực tế | Đo selectivity và amplification |
| Estimated bytes | Dung lượng dự đoán | Ước lượng network/storage |
| Cost | Điểm chi phí theo model | So sánh trong cùng optimizer/model |
| Parallelism | Số execution unit song song | Đối chiếu capacity và skew |
| Partitioning | Cách chia dữ liệu | Xác định locality và exchange |
| Distribution | Hash, broadcast, singleton... | Nhận diện data movement |
| Output fields | Các cột/field còn lại | Xác minh projection pruning |
| State size | State operator đang giữ | Dự đoán checkpoint/restore |
| Chained operators | Các operator trong cùng task | Xác minh fusion/chaining |
| Exchange/shuffle | Ranh giới trao đổi dữ liệu | Tìm network cost |
| Spill | Dữ liệu tạm ghi xuống disk | Phát hiện thiếu memory hoặc skew |

### 4.1. Estimated rows và actual rows

Nếu optimizer dự đoán 1 triệu record nhưng runtime nhận 100 triệu, join order hoặc memory sizing có thể sai. Chênh lệch lớn có thể đến từ statistics cũ, skew, correlation giữa các field hoặc nguồn stream không có cardinality ổn định.

Một tỷ lệ đơn giản:

\[
EstimateError=\frac{ActualRows}{EstimatedRows}
\]

Tỷ lệ này giúp nhận diện sai lệch, nhưng không tự chỉ ra nguyên nhân. Nếu estimated rows bằng 0 nhưng actual rows lớn hơn 0, tỷ lệ không xác định; hãy dùng absolute difference và kiểm tra statistics/assumption của optimizer. Cần xem từng operator và partition.

### 4.2. Cost không phải thời gian thực

Cost thường là điểm do optimizer tính từ CPU, I/O, cardinality hoặc quy tắc riêng. Cost 100 không có nghĩa 100 ms. Chỉ so sánh cost trong cùng engine, phiên bản và cấu hình optimizer; dùng runtime duration để kết luận hiệu năng thực tế.

## 5. Đọc Source và kiểm tra pushdown

Source thường là nơi có thể giảm dữ liệu sớm nhất. Hãy kiểm tra:
- Đọc bao nhiêu partition/split?
- Có partition pruning không?
- Filter có được đẩy xuống connector/database không?
- Có projection pushdown không?
- Source đọc bytes hay records nhiều hơn cần thiết?
- Có predicate nào chỉ chạy sau khi dữ liệu đã qua network?

### 5.1. Filter pushdown

Giả sử source có 100 triệu record, chỉ 10% có status là PAID. Nếu connector hỗ trợ predicate pushdown, source có thể chỉ trả record phù hợp. Nếu filter chỉ chạy sau scan và truyền toàn bộ record, network và CPU phía sau vẫn phải xử lý 100 triệu record.

Trong plan, tìm dấu hiệu như pushed filters, predicate, partition filters hoặc điều kiện scan. Sau đó kiểm tra source input rows/bytes và output rows/bytes trong runtime.

### 5.2. Projection pruning

Nếu pipeline chỉ dùng account_id và amount, việc đọc thêm 40 field không cần thiết làm tăng I/O, serialization và network.

Plan nên cho thấy field list đã được thu hẹp. Với file columnar, projection pruning có thể giúp source chỉ đọc các column cần thiết; với source row-based, lợi ích có thể khác.

### 5.3. Predicate không pushdown được

Một predicate có thể không được pushdown vì:
- Connector không hỗ trợ expression đó.
- Hàm không được ánh xạ sang ngôn ngữ source.
- Cast hoặc timezone semantics không tương thích.
- Expression không deterministic.
- Điều kiện phụ thuộc state hoặc dữ liệu từ operator khác.

Plan cho biết predicate đang nằm ở đâu. Runtime bytes/rows giúp xác nhận nó có thực sự giảm lượng dữ liệu đọc hay chỉ giảm dữ liệu sau khi scan.

## 6. Đọc Exchange, repartition và shuffle

Exchange là một trong những node quan trọng nhất khi đọc physical plan. Nó cho biết dữ liệu cần đổi cách phân phối giữa các operator hoặc worker.

| Loại exchange | Mục đích | Rủi ro |
|---|---|---|
| Hash exchange | Đưa cùng key về cùng partition | Hot key, network shuffle |
| Range exchange | Chia dữ liệu theo khoảng giá trị | Skew ở range không đều |
| Broadcast exchange | Gửi bản sao input nhỏ đến nhiều worker | Bộ nhớ tăng theo số worker |
| Round-robin | Phân phối record đều theo lượt | Có thể phá locality/order |
| Gather/singleton | Gom về một task | Một task thành bottleneck |

### 6.1. Hash exchange

Join theo account_id hoặc aggregate theo account_id thường cần các record cùng key về cùng partition. Plan có thể thể hiện hash partitioning trên key đó.

Kiểm tra:
- Key có đúng với join/group-by không?
- Có exchange trước và sau join không?
- Số partition có phù hợp parallelism không?
- Một partition có quá nhiều record hoặc state không?
- Network bytes có giảm sau optimization không?

### 6.2. Broadcast exchange

Nếu một input nhỏ, broadcast có thể tránh shuffle input lớn. Nhưng input được sao chép đến nhiều worker, nên tổng memory/network tăng theo số worker. Nếu statistics đánh giá nhầm một bảng lớn là nhỏ, broadcast có thể gây memory pressure hoặc OOM.

### 6.3. Exchange và backpressure

Network exchange thường có buffer và channel. Nếu consumer chậm, queue tăng và backpressure có thể truyền về producer. Kiểm tra queue bytes, oldest age, network utilization và backpressure time quanh boundary đó.

## 7. Đọc Join strategy

Plan join cần cho biết:
- Hai input nào được join?
- Join key và join type là gì?
- Có filter trước join không?
- Dữ liệu được partition như thế nào?
- Có broadcast/shuffle không?
- Join có state hoặc sort buffer lớn không?

### 7.1. Broadcast hash join

Phù hợp khi một phía đủ nhỏ để broadcast và giữ trong memory ở mỗi worker. Có thể tránh shuffle input lớn, nhưng cần tính tổng bản sao và peak memory.

### 7.2. Shuffle hash join

Hai input được phân phối theo join key, sau đó mỗi partition thực hiện hash join. Chi phí network có thể cao nhưng phù hợp khi cả hai phía lớn và partitioning được cân bằng.

### 7.3. Sort-merge join

Hai input được sắp xếp hoặc đã có ordering phù hợp rồi merge theo key. Có thể hiệu quả với dữ liệu lớn, nhưng sort/spill tốn I/O nếu input chưa được sắp xếp.

### 7.4. Nested-loop join

Có thể hợp lý khi một phía rất nhỏ hoặc predicate không equi-join; có thể rất đắt nếu cả hai input lớn. Hãy kiểm tra estimated/actual rows và số lần so sánh.

### 7.5. Join skew

Trung bình partition có thể nhỏ nhưng một hot key chiếm phần lớn dữ liệu. Dấu hiệu:
- Một task có duration cao vượt trội.
- Một partition có bytes/records lớn.
- Một số worker idle trong khi một worker còn bận.
- Spill tập trung ở một vài task.
- Tail latency cao.

Plan có thể cho thấy key và partition strategy, nhưng cần runtime per-task metrics để xác nhận skew.

## 8. Đọc Aggregate và Window operator

Aggregate phân tán thường có thể chia thành hai giai đoạn:

```text
Source
  -> Partial Aggregate (local worker)
  -> Hash Exchange (group key)
  -> Final Aggregate
  -> Sink
```

Partial aggregate tính kết quả tạm tại worker, giảm số record phải gửi qua network. Final aggregate hợp nhất các partial result theo key.

### 8.1. Khi nào partial aggregation hiệu quả?

Nếu mỗi worker nhận nhiều record nhưng số group key ít hơn nhiều, partial aggregate có thể giảm mạnh shuffle volume.

Nếu gần như mỗi record có một key riêng, số partial result gần bằng số input record và lợi ích có thể thấp. Plan cho biết có partial/final stage; runtime rows in/out và shuffle bytes cho biết nó có giảm dữ liệu thực sự không.

### 8.2. Stateful aggregate và window

Trong stream processing, aggregate/window có thể giữ keyed state, timer và watermark. Đọc plan cần xem:
- State backend hoặc state descriptor.
- Key partitioning.
- Window assigner và trigger.
- Allowed lateness/cleanup.
- Watermark input/output.
- State bytes và checkpoint duration.

Một operator aggregate nhanh trong steady state nhưng state tăng vô hạn hoặc checkpoint quá lâu không phải tối ưu tốt.

## 9. Đọc operator fusion và task chain

Một plan có thể hiển thị operator chain hoặc fused stage. Hãy kiểm tra:
- Operator nào được chain?
- Có boundary nào tạo network exchange?
- Chain có chứa stage I/O-bound không?
- Parallelism của chain được quyết định thế nào?
- Khi task lỗi, restart unit gồm những operator nào?
- State của từng operator có identity ổn định không?

Fusion thường giảm scheduling, serialization và network overhead giữa operator. Nhưng nó cũng có thể khiến stage chậm giữ cả chain và mở rộng restart scope. Đọc plan chỉ cho biết cấu trúc; cần operator-level metric để xem chain có thật sự cải thiện.

## 10. Đọc parallelism và partitioning

Parallelism quá thấp có thể không tận dụng CPU/network; quá cao có thể tăng scheduling, connection, buffer và state metadata.

Kiểm tra:
- Source partitions/splits có đủ để sử dụng worker không?
- Parallelism có vượt số partition hữu ích không?
- Exchange có tạo đúng số downstream partition không?
- Key group có phân bố đều không?
- Sink có đủ partition/concurrency không?
- Có singleton operator nằm trên đường throughput chính không?

Một operator chạy parallelism 1 có thể là bottleneck dù các stage khác chạy 64 task. Đừng chỉ nhìn tổng số worker.

### 10.1. Parallelism và capacity

Tăng parallelism chỉ giúp nếu workload có thể chia và downstream có capacity. Nếu bottleneck là API quota, sink transaction hoặc một hot key, thêm worker có thể chỉ làm tăng số request, queue và contention.

### 10.2. Partition count và state ownership

Với stateful operator, thay parallelism có thể thay key-group ownership. Cần xác minh runtime hỗ trợ rescale từ checkpoint và state mapping đúng. Plan mới có thể hợp lý nhưng không thể restore từ checkpoint cũ nếu topology/state mapping không tương thích.

## 11. Đọc plan trong batch và streaming

Một số khái niệm giống nhau nhưng ý nghĩa runtime khác nhau.

| Chủ đề | Batch | Streaming |
|---|---|---|
| Input | Phạm vi hữu hạn | Có thể vô hạn |
| Stage completion | Có thể đợi toàn stage hoàn tất | Operator chạy liên tục |
| Exchange | Shuffle theo stage | Network channel/partition liên tục |
| Backpressure | Có thể ảnh hưởng stage và spill | Truyền demand/pressure liên tục |
| State | Thường gắn với stage/job | Có thể sống lâu qua nhiều event |
| Progress | Rows/bytes/task completion | Watermark/frontier, lag và in-flight |
| Recovery | Retry stage/task và đọc lại input | Checkpoint, replay, state restore |
| Finality | Job/batch hoàn tất | Window/epoch có thể final khi graph còn chạy |

### 11.1. Đọc progress trong streaming plan

Plan tĩnh không thể nói watermark hiện tại đang ở đâu. Cần runtime graph hoặc dashboard để xem watermark theo source/operator, input lag, backpressure, state size và checkpoint.

### 11.2. Đọc async boundary

Một async operator có thể giữ nhiều request in-flight. Plan có thể cho biết concurrency hoặc async stage; runtime metric phải cho biết pending request, queue age, timeout, retry và response latency.

Nếu concurrency quá cao, API hoặc memory có thể bị quá tải. Nếu quá thấp, throughput giảm dù CPU rảnh.

## 12. Estimated plan và executed plan

Một plan trước khi chạy thường dựa trên statistics. Một số runtime có adaptive execution có thể thay đổi join strategy, partition count hoặc stage sau khi quan sát dữ liệu thực.

Cần thu thập:

1. Plan ban đầu trước khi submit.
2. Optimized/physical plan sau optimizer.
3. Runtime graph sau khi scheduling.
4. Executed plan hoặc SQL query profile sau khi hoàn tất.
5. Per-operator/per-task metrics.

### 12.1. Vì sao plan có thể thay đổi?

- Statistics hoặc cardinality estimate sai.
- Runtime adaptive execution.
- Source split/partition được phát hiện lúc chạy.
- Retry hoặc rescale.
- Dynamic filtering.
- Broadcast threshold thay đổi theo dữ liệu thực.
- Operator chain được tạo theo runtime configuration.

Nếu chỉ lưu plan trước khi chạy, ta có thể phân tích một graph chưa từng thực thi đúng như vậy.

### 12.2. Công cụ hiển thị plan

Tùy engine, công cụ có thể cung cấp:
- SQL EXPLAIN ở dạng logical/physical.
- EXPLAIN ANALYZE hoặc query profile có actual rows/time.
- Job graph/DAG visualization.
- Operator/task metrics.
- Checkpoint detail và backpressure view.
- Runtime trace hoặc execution event log.

Tên lệnh, mức chi tiết và semantics khác nhau giữa engine. Hãy dùng tài liệu đúng phiên bản; không giả định một lệnh EXPLAIN luôn hiển thị actual runtime behavior.

## 13. Ví dụ trước và sau tối ưu: aggregate doanh thu

Giả sử source chứa 100 triệu order record. Mỗi record trung bình 1 KB. Pipeline chỉ cần đơn hàng PAID, hai field account_id và amount, rồi tính tổng theo account.

### 13.1. Plan trước tối ưu

```text
Source Scan: 100,000,000 rows, 1 KB/row
  -> Deserialize all fields
  -> Exchange (all order columns)
  -> Filter status = 'PAID'
  -> Project account_id, amount
  -> Final Aggregate by account_id
  -> Sink
```

Vấn đề có thể thấy:
- Filter chạy sau exchange, nên record không phù hợp vẫn đi qua network.
- Tất cả field được deserialize và truyền, dù chỉ cần hai field.
- Aggregate chỉ có một stage, nên toàn bộ record có thể phải shuffle theo account_id.
- Chưa có evidence rằng source pruning hoặc partial aggregation hoạt động.

### 13.2. Plan sau tối ưu kỳ vọng

```text
Source Scan:
  pushed filter = status = 'PAID'
  projected fields = account_id, amount
  -> Partial Aggregate by account_id (local)
  -> Hash Exchange (account_id)
  -> Final Aggregate by account_id
  -> Sink
```

Plan mới kỳ vọng:
- Source chỉ trả record PAID nếu connector hỗ trợ filter pushdown.
- Chỉ đọc hai field cần thiết nếu source hỗ trợ projection pruning.
- Partial aggregate giảm record trước shuffle.
- Hash exchange chỉ chuyển partial result theo account_id.
- Final aggregate hợp nhất kết quả.

### 13.3. Kiểm tra bằng số liệu minh họa

Giả sử 10% order là PAID, projection làm record còn 100 byte và partial aggregation giảm còn 2 triệu partial rows:

| Chỉ số | Trước | Sau kỳ vọng |
|---|---:|---:|
| Source rows đọc | 100 triệu | Có thể 10 triệu nếu filter pushdown thật |
| Field được deserialize | Tất cả | 2 field nếu projection pushdown thật |
| Bytes gửi qua exchange | Có thể gần 100 GB | Phụ thuộc partial rows và kích thước partial |
| Rows vào final aggregate | 100 triệu trước filter/shuffle | 2 triệu partial rows |
| Aggregate stage | Final | Partial + final |

Các con số chỉ minh họa. Nếu source không hỗ trợ predicate pushdown, source vẫn có thể đọc 100 triệu record rồi filter local. Nếu mỗi account gần như chỉ có một order, partial aggregation giảm rất ít. Chỉ runtime metrics mới chứng minh được lợi ích.

## 14. Quy trình đọc plan để xác minh một tối ưu

### Bước 1 — Xác định thay đổi cần kiểm chứng

Viết giả thuyết cụ thể, ví dụ:
- Filter được đẩy xuống source.
- Exchange bytes giảm nhờ partial aggregate.
- Join tránh shuffle lớn nhờ broadcast input nhỏ.
- Fusion giảm serialization và scheduling overhead.
- Parallelism mới giảm task duration mà không làm state/queue tăng.

Tránh giả thuyết chung như “plan trông gọn hơn”.

### Bước 2 — Lấy baseline

Lưu:
- Logical/physical plan.
- Runtime graph.
- Source input rows/bytes.
- Operator input/output rows.
- Exchange/shuffle bytes.
- CPU/busy/backpressure.
- State/checkpoint size và duration.
- Latency p50/p95/p99.
- Sink throughput/commit latency.
- Restore/replay time nếu tối ưu ảnh hưởng recovery.

### Bước 3 — Đọc đúng node liên quan

Theo đường dữ liệu từ source đến sink. Kiểm tra node filter, projection, exchange, join, aggregate, chain và sink. Ghi lại operator nào đã thay đổi và node nào bị thêm do optimizer.

### Bước 4 — So sánh estimated và actual

Tìm node có estimate lệch lớn. Nếu optimizer dự đoán sai cardinality, plan mới có thể chọn join strategy hoặc parallelism không phù hợp. Cập nhật statistics hoặc dùng dynamic/adaptive strategy nếu engine hỗ trợ.

### Bước 5 — Đo runtime dưới cùng workload

Giữ input distribution, concurrency, parallelism, checkpoint interval, sink semantics và warm-up giống nhau. Dùng cùng khoảng đo, tránh so sánh lúc hệ thống đang warm cache với lúc cold start.

### Bước 6 — Kiểm tra tail và skew

Không chỉ so sánh average. Xem task chậm nhất, partition lớn nhất, queue age p95/p99, spill và worker utilization. Một task skew có thể chi phối completion time toàn stage.

### Bước 7 — Kiểm tra correctness

So sánh count, aggregate, key coverage, event ID, late record, duplicate và output revision. Tối ưu chỉ hợp lệ khi giữ đúng semantics.

### Bước 8 — Kiểm tra failure path

Inject worker failure, checkpoint failure hoặc downstream slowdown. Đo restart scope, restore duration, replay distance và time-to-catch-up. Plan nhanh khi khỏe nhưng recovery vượt SLA là trade-off cần được công bố.

### Bước 9 — Kết luận bằng bằng chứng

Ghi:
- Plan nào thay đổi.
- Metric nào cải thiện và bao nhiêu.
- Metric nào xấu đi.
- Correctness check nào đã chạy.
- Giới hạn workload hoặc engine version.
- Có cần rollback hoặc tiếp tục quan sát không.

## 15. Metric cần đối chiếu với plan

| Metric | Liên hệ với plan | Dùng để xác minh |
|---|---|---|
| Source rows/bytes | Scan, filter, projection | Pushdown/pruning |
| Operator input/output rows | Filter, map, aggregate | Selectivity và amplification |
| Exchange bytes | Shuffle/broadcast/gather | Data movement |
| Per-task rows/bytes | Partitioning | Skew |
| CPU time/busy time | Operator/chain | Compute bottleneck |
| Queue depth/age | Boundary/channel | Buffer và backpressure |
| Network throughput | Exchange/channel | Network bottleneck |
| Spill bytes | Join/sort/aggregate | Memory pressure |
| State bytes | Stateful operator | Checkpoint/restore cost |
| Watermark lag | Streaming operator | Event-time progress |
| Checkpoint duration/size | State/channel topology | Recovery overhead |
| Restore duration | State placement/restart scope | Recovery performance |
| Replay records/bytes | Source offset/checkpoint | Recovery work |
| Sink commit latency | Sink strategy | End-to-end completion |

### 15.1. Throughput tăng nhưng latency xấu đi

Có thể batch lớn hơn làm throughput tăng nhưng queueing latency và p99 tăng. Plan mới chỉ có lợi nếu SLA chấp nhận trade-off đó.

### 15.2. CPU giảm nhưng network tăng

Fusion hoặc pushdown có thể giảm CPU ở một stage nhưng tạo exchange/broadcast lớn hơn. Kiểm tra tổng bytes và thời gian end-to-end.

### 15.3. Checkpoint nhanh hơn nhưng restore chậm hơn

Checkpoint có thể ghi ít state hơn hoặc bỏ alignment, nhưng recovery có thể phải replay nhiều input hoặc đọc nhiều channel data. Đánh giá cả write path và restore path.

## 16. Đọc plan khi có backpressure

Khi downstream chậm, physical plan giúp xác định boundary mà pressure có thể truyền qua. Nhưng plan không cho biết queue hiện đang đầy bao nhiêu; cần kết hợp runtime metrics.

Hãy lần theo:
1. Sink có commit chậm hoặc giới hạn throughput không?
2. Operator ngay trước sink có busy hay bị block?
3. Queue/channel giữa hai stage có tăng không?
4. Backpressure bắt đầu ở stage nào?
5. Pressure truyền ngược đến source ra sao?
6. Có một partition bị skew khiến các partition khác chờ không?
7. Checkpoint barrier có bị kẹt tại cùng boundary không?

Nếu plan có exchange nhưng runtime bytes thấp, exchange có thể không phải bottleneck. Nếu plan gọn nhưng operator chain bị backpressured phần lớn thời gian, fusion không giúp throughput thực tế.

## 17. Đọc plan để dự đoán recovery

Khi đọc plan, đánh dấu các thành phần ảnh hưởng recovery:

- Stateful operator và state owner.
- Checkpoint barrier path.
- Network channel và in-flight data.
- Durable queue/log.
- Source offset/partition.
- Sink transaction/commit boundary.
- Operator ID và topology version.
- Restart region hoặc task chain.

### 17.1. Những câu hỏi cần trả lời

- Khi task nào lỗi, runtime restart task, region hay toàn graph?
- State nào phải restore?
- Source phải replay bao nhiêu record?
- Channel data có nằm trong checkpoint không?
- Sink đã commit output chưa?
- Operator identity có tương thích checkpoint cũ không?
- Parallelism mới có thể restore state từ key group cũ không?
- Recovery capacity có đủ để bắt kịp live input không?

### 17.2. Plan không thay thế recovery drill

Một plan có thể cho thấy boundary và state owner, nhưng không chứng minh restore thành công. Cần chạy failure drill để kiểm tra checkpoint thực, compatibility, source retention, sink idempotency và RTO.

## 18. Java 17: đo thời gian và lỗi theo từng stage

Ví dụ sau thêm instrumentation đơn giản cho từng function trong pipeline. Nó ghi số lần gọi, lỗi, tổng thời gian và thời gian lớn nhất. Có thể dùng để bổ sung metric operator-level khi thử nghiệm một pipeline Java nhỏ.

Đây không phải execution-plan parser hay benchmark production. Với hệ thống thực, nên dùng metric runtime, tracing và profiler của engine; instrumentation tự viết chỉ là một lớp quan sát bổ sung.

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;

public class StageProbeDemo {
    static final class StageProbe<I, O> {
        private final String name;
        private final Function<I, O> function;
        private final LongAdder calls = new LongAdder();
        private final LongAdder failures = new LongAdder();
        private final LongAdder totalNanos = new LongAdder();
        private final AtomicLong maxNanos = new AtomicLong();

        StageProbe(String name, Function<I, O> function) {
            this.name = name;
            this.function = function;
        }

        O apply(I input) {
            long started = System.nanoTime();
            calls.increment();

            try {
                return function.apply(input);
            } catch (RuntimeException error) {
                failures.increment();
                throw error;
            } finally {
                long elapsed = System.nanoTime() - started;
                totalNanos.add(elapsed);
                maxNanos.accumulateAndGet(elapsed, Math::max);
            }
        }

        void printStats() {
            long count = calls.sum();
            double averageMicros = count == 0
                ? 0.0
                : totalNanos.sum() / 1_000.0 / count;
            double maximumMicros = maxNanos.get() / 1_000.0;

            System.out.printf(
                "%s calls=%d failures=%d avg=%.2f us max=%.2f us%n",
                name, count, failures.sum(), averageMicros, maximumMicros
            );
        }
    }

    public static void main(String[] args) {
        StageProbe<String, Integer> parse =
            new StageProbe<>("parse", Integer::parseInt);

        StageProbe<Integer, Integer> normalize =
            new StageProbe<>("normalize", value -> value * 2);

        StageProbe<Integer, Boolean> filter =
            new StageProbe<>("filter", value -> value % 4 == 0);

        long accepted = 0;

        for (int index = 0; index < 100_000; index++) {
            Integer parsed = parse.apply(Integer.toString(index));
            Integer normalized = normalize.apply(parsed);

            if (filter.apply(normalized)) {
                accepted++;
            }
        }

        parse.printStats();
        normalize.printStats();
        filter.printStats();
        System.out.println("Accepted records=" + accepted);
    }
}
```

Lưu thành **StageProbeDemo.java**, biên dịch bằng **javac StageProbeDemo.java** và chạy **java StageProbeDemo** với JDK 17 trở lên.

### 18.1. Cách dùng kết quả

- Số calls giúp đối chiếu số record qua mỗi stage.
- Failures giúp phát hiện stage có lỗi hoặc dữ liệu không hợp lệ.
- Average time giúp xem chi phí trung bình mỗi lần gọi.
- Maximum time chỉ là giá trị lớn nhất trong lần chạy, không thay thế p95/p99 histogram.
- So sánh trước/sau với cùng input và warm-up; không kết luận từ một lần chạy ngắn.

## 19. Các lỗi thường gặp khi đọc execution plan

**Chỉ đọc logical plan.** Nó chưa cho biết exchange, join strategy hoặc task parallelism.

**Tin estimated rows như số đo thực tế.** Statistics có thể cũ hoặc không phản ánh skew.

**Coi cost là milliseconds.** Cost là điểm theo model optimizer.

**Thấy filter trong plan rồi kết luận pushdown.** Filter có thể nằm sau source scan; cần kiểm tra pushed predicate và bytes đọc.

**Thấy partial aggregate rồi kết luận shuffle giảm.** Nếu key gần như duy nhất, partial result vẫn gần bằng input.

**Đếm node để suy ra worker.** Node, task, subtask và worker là các khái niệm khác nhau.

**Chỉ nhìn average task time.** Một partition chậm có thể quyết định stage completion.

**Bỏ qua adaptive execution.** Runtime plan cuối có thể khác plan ban đầu.

**Đánh giá throughput mà bỏ p99.** Queue và batch có thể tăng latency tail.

**Bỏ qua checkpoint và restore.** Plan nhanh khi khỏe có thể tốn kém khi lỗi.

**So sánh hai plan với workload khác nhau.** Khác input distribution, cache hoặc parallelism làm kết quả không công bằng.

**Không kiểm tra output correctness.** Plan nhanh hơn nhưng thay đổi semantics không phải tối ưu hợp lệ.

## 20. Bài thực hành: kiểm chứng tối ưu pipeline đơn hàng

### Bối cảnh

Một pipeline nhận order event, lọc đơn PAID, join thông tin account và tính doanh thu theo account. Plan hiện tại có:
- Source scan đọc mọi field.
- Filter PAID sau exchange.
- Join bằng shuffle hash join.
- Aggregate một giai đoạn.
- Sink ghi theo batch.

Đội phát triển đề xuất:
- Đẩy filter và projection xuống source.
- Broadcast bảng account nhỏ.
- Thêm partial aggregate.
- Tăng parallelism của stage source và aggregate.

### Yêu cầu

Đọc plan trước/sau và chứng minh thay đổi có lợi cho workload thực tế, đồng thời không làm xấu recovery.

### Các bước triển khai

1. Lưu logical plan, optimized plan, physical plan và runtime graph baseline.
2. Ghi estimated/actual rows ở source, filter, join và aggregate.
3. Kiểm tra source có thực hiện filter/projection pushdown không.
4. Kiểm tra broadcast table có thực sự nhỏ và nằm trong memory budget của mỗi worker không.
5. Kiểm tra partial aggregate có giảm rows/bytes trước exchange không.
6. Kiểm tra parallelism, partition count và skew theo account key.
7. Đo exchange bytes, spill, CPU, queue age và p95/p99 latency.
8. Đo state bytes, checkpoint size/duration và restore time.
9. Chạy cùng input distribution, warm-up và sink semantics cho cả hai plan.
10. Inject worker failure và đo replay distance/time-to-catch-up.
11. So sánh output count, total amount, account coverage, event ID và duplicate.
12. Viết kết luận với metric cải thiện, metric xấu đi và giới hạn.

### Tiêu chí nghiệm thu

- Plan thực thi thể hiện đúng pushdown/projection/partial aggregation đã đề xuất.
- Actual source bytes/rows và exchange bytes được đo, không chỉ dựa trên estimated cost.
- Broadcast không gây memory pressure hoặc spill bất thường.
- Parallelism tăng không tạo hot partition hoặc sink bottleneck mới.
- p95/p99 latency và queue age nằm trong SLA.
- Checkpoint/restore vẫn nằm trong RTO.
- Output giữ nguyên correctness và không duplicate/lost.
- Kết luận có baseline, candidate, workload, metric và cách đo có thể tái hiện.

## 21. Checklist đọc plan trước khi kết luận tối ưu

1. **Plan type:** đang đọc logical, optimized logical, physical hay runtime graph?
2. **Source:** partition pruning, filter pushdown và projection pruning có thực sự xuất hiện?
3. **Rows/bytes:** estimated và actual rows/bytes lệch nhau bao nhiêu?
4. **Operator:** filter, map, join, aggregate và sink có đúng thứ tự/semantics?
5. **Exchange:** có hash, broadcast, range, gather hoặc shuffle nào mới?
6. **Join:** strategy, key, cardinality và skew có phù hợp?
7. **Aggregate:** partial/final stage có giảm dữ liệu trước exchange?
8. **Fusion:** chain nào được tạo, chain có stage I/O-bound hoặc state lớn?
9. **Parallelism:** task/partition count có phù hợp input và capacity?
10. **State:** state bytes, timer và key-group ownership có thay đổi?
11. **Backpressure:** queue, channel, oldest age và blocked time ra sao?
12. **Checkpoint:** alignment, in-flight bytes, snapshot size và duration?
13. **Recovery:** restart scope, restore bytes, replay distance và catch-up time?
14. **Sink:** commit latency, retry và idempotency có giữ đúng semantics?
15. **Correctness:** output count, key coverage, event ID và aggregate có khớp?
16. **Experiment:** baseline/candidate có cùng workload, warm-up và thời gian đo?
17. **Conclusion:** có chỉ ra metric cải thiện, regression và giới hạn không?

Đọc execution plan là cách nối ý định tối ưu với cấu trúc mà runtime thực sự chọn. Logical plan cho biết phép tính cần làm; physical plan cho biết operator, exchange, join và partition được tổ chức ra sao; runtime graph cùng metric cho biết những lựa chọn đó hoạt động thế nào dưới tải thật. Một tối ưu chỉ được xác nhận khi plan thể hiện thay đổi dự kiến, số liệu thực tế cho thấy lợi ích ở đúng bottleneck, output vẫn đúng và recovery vẫn đáp ứng mục tiêu.
