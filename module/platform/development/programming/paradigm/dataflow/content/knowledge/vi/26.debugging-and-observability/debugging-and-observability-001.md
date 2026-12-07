# Vẽ đồ thị logic và đối chiếu với kế hoạch thực thi

Khi gỡ lỗi một hệ thống dataflow, sơ đồ pipeline mà lập trình viên thiết kế chưa chắc giống cách runtime thực sự chạy. Đồ thị logic mô tả ý nghĩa của phép tính và quan hệ phụ thuộc giữa dữ liệu; kế hoạch thực thi mô tả cách runtime hiện thực các phép tính đó bằng stage, task, partition, queue, executor và worker cụ thể.

Một pipeline có thể được viết thành chuỗi Source → Filter → Map → Aggregate → Sink. Nhưng khi chạy, runtime có thể gộp nhiều operator thành một task, chia một operator thành nhiều partition, chèn shuffle hoặc buffer, chạy các nhánh song song, hoặc thêm stage để xử lý state và checkpoint. Vì vậy, khi một pipeline chậm, sai kết quả hoặc mất cân bằng tải, cần đối chiếu ba góc nhìn: graph logic mong muốn, execution plan mà engine tạo ra, và trace/metrics ghi nhận lúc chạy.

Bài học thuộc chương **Gỡ lỗi và quan sát** của module DATAFLOW_PROGRAMMING. Mục tiêu là biết vẽ graph logic rõ ràng, đọc physical execution plan, ánh xạ node logic sang stage/task thực tế, và dùng bằng chứng runtime để tìm ra nơi có sai lệch.

## 1. Đồ thị logic trả lời câu hỏi gì?

Đồ thị logic biểu diễn computation theo nghĩa nghiệp vụ. Nó cho biết:
- Dữ liệu bắt đầu từ đâu.
- Những phép biến đổi nào được áp dụng.
- Một node cần những input nào.
- Nhánh nào độc lập và nhánh nào cần hợp nhất.
- Kết quả cuối được gửi tới đâu.
- Những ràng buộc về thứ tự, state hoặc window nào phải được giữ.

Ví dụ pipeline phân tích đơn hàng:
1. Đọc sự kiện đơn hàng.
2. Loại bỏ event không hợp lệ.
3. Chuẩn hóa trường dữ liệu.
4. Tính tổng tiền theo từng đơn.
5. Gom tổng tiền theo khách hàng trong một khoảng thời gian.
6. Ghi kết quả vào kho phân tích.

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> A["Aggregate by order"]
    A --> C["Aggregate by customer/window"]
    C --> K["Analytics sink"]
~~~

Đồ thị này thể hiện ý nghĩa xử lý, chưa nói Validate chạy trên bao nhiêu worker, dữ liệu được partition theo key nào, Aggregate có state ở đâu hoặc sink ghi theo batch hay từng record.

## 2. Kế hoạch thực thi trả lời câu hỏi gì?

Execution plan (physical plan) mô tả cách runtime dự định triển khai graph logic trên tài nguyên thực thi. Tùy engine, kế hoạch có thể bao gồm:
- Operator hoặc vertex thực thi.
- Stage boundary và task.
- Số partition hoặc parallelism.
- Data exchange, shuffle và network transfer.
- Buffer, queue và batching.
- Executor, thread pool hoặc worker.
- State backend, checkpoint và source/sink connector.
- Chiến lược scheduling, retry và resource allocation.

Một logical operator có thể ánh xạ thành một hay nhiều physical operator. Nhiều logical operator có thể được fuse thành cùng một task nếu runtime có thể thực thi liên tiếp mà không cần materialize dữ liệu ở giữa.

Ví dụ, Filter và Normalize trong graph logic có thể được hợp nhất thành một pipeline task; Aggregate by customer có thể cần repartition dữ liệu theo customerId trước khi cập nhật state.

~~~mermaid
flowchart TD
    subgraph Logical["Logical graph"]
      S["Source"] --> V["Validate"]
      V --> N["Normalize"]
      N --> A["Aggregate"]
      A --> K["Sink"]
    end
    subgraph Physical["Physical plan"]
      P1["Source reader tasks"]
      P2["Fused validate + normalize tasks"]
      P3["Key partition / shuffle"]
      P4["Stateful aggregate tasks"]
      P5["Sink writer tasks"]
      P1 --> P2 --> P3 --> P4 --> P5
    end
~~~

Hai sơ đồ không cần giống nhau về số node. Điều quan trọng là physical plan vẫn bảo toàn semantics của logical graph.

## 3. Ba lớp cần phân biệt khi điều tra

Một cách hữu ích là tách ba lớp:

| Lớp | Nội dung | Câu hỏi gỡ lỗi |
|---|---|---|
| Logical graph | Operator, dependency, data contract và semantics | Ta định tính dữ liệu như thế nào? |
| Physical execution plan | Stage, task, partition, shuffle, queue và executor | Engine định chạy computation bằng cách nào? |
| Runtime execution | Task thực tế, thời gian, throughput, retry, lag và lỗi | Điều gì thực sự xảy ra trong lần chạy này? |

Ví dụ, logical graph có một Aggregate theo customerId. Physical plan cho thấy dữ liệu được repartition theo customerId thành 32 partition. Runtime metrics cho thấy một partition nhận 45% record và thời gian xử lý dài hơn các partition còn lại. Logic có thể đúng, physical plan có partitioning, nhưng runtime biểu hiện skew.

Không nên dùng một lớp để kết luận về lớp khác. Một graph logic đẹp không chứng minh runtime hiệu quả; physical plan hợp lý không chứng minh dữ liệu phân phối đều; metrics tổng quan tốt không chứng minh mọi key đều có latency tốt.

## 4. Xác định contract trước khi vẽ graph

Trước khi vẽ, hãy ghi rõ contract của từng node:
- Schema input/output.
- Kiểu dữ liệu và đơn vị.
- Cardinality: một input tạo không, một hay nhiều output.
- Ordering: có yêu cầu giữ thứ tự không?
- Key semantics: partition/group theo trường nào?
- Time semantics: event time, processing time hay thời gian ingestion?
- State: node có giữ state không, state có key và TTL không?
- Failure semantics: lỗi bỏ record, retry, fail job hay đưa vào dead-letter path?
- Side effect: node có ghi ra ngoài hoặc gọi dịch vụ không?

Ví dụ Filter loại bỏ đơn hàng không hợp lệ có thể giảm cardinality. Normalize phải giữ hoặc biến đổi schema theo contract. Aggregate by customer/window cần key và time window rõ ràng. Sink cần xác định delivery guarantee, idempotency và cách xử lý duplicate.

Nếu contract không rõ, việc so sánh plan với graph rất dễ tạo ra cảnh báo sai. Chẳng hạn, một Filter làm giảm số record là đúng thiết kế; một operator làm mất record ngoài điều kiện lọc có thể là bug.

## 5. Vẽ graph logic theo dependency, không theo thread

Khi vẽ graph logic, mỗi node nên đại diện cho một phép tính hoặc một ranh giới có ý nghĩa. Edge chỉ ra output của node upstream được dùng bởi node downstream nào.

Không đưa tên thread, executor hay số worker vào logical graph trừ khi đó là một phần của semantics công khai. Những chi tiết scheduling thuộc physical plan.

Ví dụ fan-out/fan-in:

~~~mermaid
flowchart TD
    O["Order event"] --> C["Lookup customer"]
    O --> P["Lookup product"]
    C --> J["Build enriched order"]
    P --> J
    J --> T["Calculate tax"]
    J --> D["Calculate discount"]
    T --> I["Build invoice"]
    D --> I
    I --> S["Save invoice"]
~~~

Lookup customer và Lookup product độc lập sau khi nhận Order event. Build enriched order cần cả hai. Tax và Discount tiếp tục là hai phép tính độc lập sau khi enriched order sẵn sàng. Build invoice là điểm fan-in tiếp theo.

Nếu một node có nhiều input, hãy ghi rõ nó chờ tất cả input hay chỉ cần input đầu tiên, input mới nhất hoặc một điều kiện khác. Điều đó ảnh hưởng semantics của join/combine.

## 6. Physical plan có thể biến đổi graph như thế nào?

Các tối ưu thường gặp gồm:

- **Operator fusion:** gộp các phép biến đổi liên tiếp vào một task để giảm overhead và tránh materialize trung gian.
- **Parallelization:** chia một operator thành nhiều task hoặc partition.
- **Repartition/shuffle:** phân phối record theo key hoặc partitioning rule mới.
- **Broadcast:** gửi một input nhỏ tới nhiều task để tránh shuffle input lớn.
- **Pipeline breaking:** tạo boundary và buffer giữa các stage khi cần exchange, state hoặc scheduling độc lập.
- **Predicate/projection pushdown:** đẩy filter hoặc chọn cột về gần source nếu connector hỗ trợ.
- **Aggregation combine:** tính partial aggregate trước khi shuffle rồi merge kết quả.
- **Resource placement:** đặt task lên executor/worker theo locality, capacity hoặc scheduling policy.

Mỗi biến đổi cần được kiểm tra về correctness. Fusion không được thay đổi thứ tự quan sát được nếu ordering là một phần contract. Partial aggregation phải có phép combine hợp lệ. Broadcast phải bảo toàn semantics join. Predicate pushdown phải tương đương với filter ở phía sau source.

## 7. Node logic không đồng nghĩa với một task

Một logical operator có thể tạo:
- Một task duy nhất nếu dữ liệu nhỏ hoặc không cần parallelism.
- Nhiều task, mỗi task xử lý một partition.
- Nhiều physical sub-operator do engine chia nhỏ công việc.
- Một stage chạy lặp lại theo batch hoặc micro-batch.
- Một operator stateful có task khôi phục từ checkpoint.

Ngược lại, một task có thể thực hiện nhiều logical operator đã được fuse. Vì vậy, đếm số node trên graph logic không cho biết số task hay mức parallelism.

Khi debug, hãy dùng identifier liên kết giữa logical operator, physical operator, stage, task và partition. Nếu engine không cung cấp ID liên kết trực tiếp, cần gắn metadata như operator name, stage name, source partition và key group vào logs/traces.

## 8. Đọc execution plan theo thứ tự từ source tới sink

Khi xem plan, bắt đầu ở source và lần theo data exchange tới sink. Với mỗi node, hãy ghi nhận:
- Tên operator và loại phép tính.
- Input/output schema.
- Parallelism hoặc số partition.
- Có state hay không.
- Có network exchange/shuffle hay không.
- Buffer và batching nếu được hiển thị.
- Stage boundary và lý do tạo boundary.
- Resource hoặc executor được chọn.

| Thành phần trong plan | Ý nghĩa cần hiểu | Dấu hiệu cần điều tra |
|---|---|---|
| Source scan/reader | Cách đọc dữ liệu và số split | Một source partition chậm hoặc thiếu dữ liệu |
| Filter/project | Điều kiện lọc và cột giữ lại | Predicate không được pushdown, output count bất thường |
| Map/flatMap | Biến đổi một record thành record khác | CPU cao, output cardinality tăng mạnh |
| Exchange/shuffle | Trao đổi dữ liệu giữa partition/stage | Network bytes lớn, spill hoặc skew |
| Aggregate/join | Kết hợp dữ liệu và quản lý state | Hot key, state lớn, join không khớp |
| Window/timer | Nhóm dữ liệu theo thời gian | Late event, watermark chậm, state không được dọn |
| Sink writer | Ghi kết quả ra ngoài | Backpressure, retry, commit latency |

Plan thường là cấu trúc cây hoặc DAG có metadata. Hãy đọc cả phần properties và edge, không chỉ tên node. Một node Exchange thường quan trọng hơn nhiều so với tên operator map ở gần đó vì nó tạo boundary truyền dữ liệu và có thể quyết định chi phí lớn nhất.

## 9. Logical plan, optimized plan và physical plan

Một số engine hiển thị nhiều dạng plan:
1. Parsed/logical plan: cấu trúc được tạo từ biểu thức hoặc API người dùng.
2. Analyzed plan: tên, kiểu và reference đã được resolve.
3. Optimized logical plan: áp dụng rewrite như pushdown, constant folding hoặc loại bỏ phép tính không cần thiết.
4. Physical plan: chọn operator/runtime strategy cụ thể như scan, hash join, sort, exchange hoặc task stage.

Tên gọi khác nhau theo framework, nhưng nguyên tắc chung là từ ý định xử lý đến kế hoạch thực thi cụ thể.

Ví dụ một query lọc theo ngày, chỉ chọn ba cột rồi group theo customerId. Optimizer có thể đẩy filter và projection xuống source, sau đó tạo partial aggregate trước exchange và final aggregate sau exchange. Nếu chỉ xem code API, ta có thể không nhận ra có shuffle hoặc partial aggregation.

Khi điều tra, lưu cả logical plan lẫn physical plan. Nếu chỉ giữ physical plan, khó biết optimizer đã biến đổi ý định ban đầu ra sao. Nếu chỉ giữ logical plan, khó xác định chi phí và scheduling thật.

## 10. Ví dụ đọc plan của pipeline tổng hợp

Giả sử pipeline đọc order events, chỉ giữ đơn đã thanh toán, chọn customerId và amount, sau đó tính tổng amount theo customerId.

Logical graph:

~~~mermaid
flowchart LR
    S["Read orders"] --> F["Filter paid"]
    F --> P["Project customerId, amount"]
    P --> G["Group by customerId"]
    G --> K["Write totals"]
~~~

Một physical plan giả định có thể là:

~~~text
SourceScan(partitions=24)
  -> FilterPaid
  -> Project(customerId, amount)
  -> PartialAggregate(sum(amount), key=customerId)
  -> Exchange(hash(customerId), partitions=16)
  -> FinalAggregate(sum(partialAmount), key=customerId)
  -> SinkWriter(partitions=16)
~~~

Plan có thể được giải thích như sau:
- Source đọc 24 partition.
- Filter và Project được fuse vào reader pipeline.
- PartialAggregate tính subtotal ở mỗi partition.
- Exchange phân phối các subtotal theo customerId để cùng key về đúng partition.
- FinalAggregate hợp nhất subtotal của cùng customerId.
- Sink ghi kết quả từ 16 partition downstream.

Graph logic có một node Group by customerId. Physical plan lại có PartialAggregate và FinalAggregate, kèm Exchange. Đây là biến đổi hợp lệ nếu tổng hợp có phép kết hợp associative phù hợp và semantics dữ liệu được giữ nguyên.

## 11. Stage boundary thường xuất hiện ở đâu?

Stage boundary là nơi runtime cần tách một phần computation khỏi phần khác. Những nguyên nhân thường gặp:
- Shuffle hoặc network exchange.
- Blocking sort hoặc materialization.
- Checkpoint hoặc durable boundary.
- Thay đổi partitioning.
- Một operator cần chờ dữ liệu từ nhiều upstream.
- Một stage có resource hoặc scheduling policy riêng.

Không phải mọi boundary đều là vấn đề. Boundary có thể cần thiết để bảo đảm dữ liệu cùng key đến cùng task, hoặc để tách workload có thời gian sống khác nhau. Tuy nhiên, quá nhiều boundary có thể tạo overhead serialization, scheduling, queue và network.

Khi thấy một stage chậm, cần xác định:
1. Stage đang chờ upstream hay đang xử lý dữ liệu?
2. Có partition nào chậm hơn phần còn lại không?
3. Input/output records và bytes thay đổi ra sao?
4. Có spill, retry, backpressure hoặc queue wait không?
5. Boundary có được tạo do shuffle, sort hay checkpoint?

Stage duration tổng thể thường bị chi phối bởi task chậm nhất, không phải trung bình task. Vì vậy cần xem phân phối latency theo task/partition.

## 12. Partitioning và data skew

Partitioning quyết định dữ liệu được chia cho task nào. Với keyed aggregation, partitioner thường đưa cùng key tới cùng partition. Nhưng phân phối key không đều có thể tạo skew.

Ví dụ 80% order events thuộc một customerId lớn. Một partition nhận phần lớn dữ liệu, trong khi các partition khác gần như rảnh. Kết quả là một task kéo dài stage dù tổng CPU cluster còn trống.

Dấu hiệu:
- Input records/bytes chênh lệch lớn giữa partition.
- Task duration có đuôi dài.
- Một vài task spill hoặc state size lớn bất thường.
- Throughput tổng thể dừng tăng dù thêm worker.
- Downstream stage chờ một partition cuối cùng.

Hướng xử lý có thể gồm salting key, two-stage aggregation, xử lý riêng hot key, điều chỉnh partition count hoặc thay đổi partition strategy. Mỗi cách có trade-off. Salting có thể giảm skew nhưng cần merge kết quả bổ sung và phải bảo đảm semantics của phép tổng hợp.

Không tăng parallelism một cách mù quáng. Nếu key skew không đổi, thêm task có thể chỉ tạo thêm task rỗng trong khi hot partition vẫn là bottleneck.

## 13. Đối chiếu graph logic với physical plan

Tạo một bảng ánh xạ cho từng logical node:

| Logical node | Physical operator/stage | Điều cần xác nhận |
|---|---|---|
| Read orders | SourceScan / reader tasks | Đủ source partitions, đúng offset/range |
| Filter paid | Filter trong fused stage | Điều kiện tương đương, output count hợp lý |
| Project fields | Projection | Schema và kiểu dữ liệu đúng |
| Group by customer | Partial + Exchange + Final Aggregate | Key partitioning, combine semantics và state |
| Write totals | SinkWriter | Delivery semantics, commit và duplicate policy |

Mỗi dòng nên có một kỳ vọng cụ thể. Ví dụ, Filter paid phải giảm số record theo tỷ lệ hợp lý; Group by customer phải bảo đảm tất cả record cùng key được tổng hợp đúng; Sink phải ghi đúng số key và không duplicate ngoài contract.

Nếu một logical node không xuất hiện riêng trong physical plan, hãy kiểm tra nó có được fuse hoặc pushdown hay không. Việc không thấy node không tự động có nghĩa là phép tính bị bỏ qua. Ngược lại, nếu physical plan có operator không xuất hiện trong graph logic, hãy tìm lý do: Exchange, Sort, Repartition, Materialize, Checkpoint hoặc runtime-generated operator.

## 14. Đối chiếu plan với runtime trace

Execution plan mô tả cách runtime dự định chạy. Trace ghi nhận những gì xảy ra trong một lần thực thi cụ thể. Để nối hai góc nhìn, cần correlation identifiers:
- Job/run ID.
- Logical operator ID hoặc stable operator name.
- Physical stage/vertex ID.
- Task/partition ID.
- Attempt/retry number.
- Source partition/offset hoặc window/key group khi phù hợp.

Trace có thể biểu diễn đường đi của một record hoặc một batch qua các stage:

~~~mermaid
sequenceDiagram
    participant SRC as Source task
    participant FIL as Filter/Project
    participant SH as Exchange
    participant AG as Aggregate task
    participant SN as Sink task
    SRC->>FIL: batch 42
    FIL->>SH: filtered records
    SH->>AG: partitioned batch
    AG->>SN: aggregate result
    SN-->>SRC: commit acknowledged
~~~

Trong hệ thống streaming, một record có thể đi qua nhiều operator trong thời gian dài và qua nhiều lần checkpoint. Trace cần giới hạn cardinality; không nhất thiết tạo một span cho mỗi event nếu throughput rất lớn. Có thể trace theo sample, batch hoặc correlation key tùy mục tiêu điều tra.

## 15. Metrics để đối chiếu plan và thực tế

Metrics bổ sung cho trace bằng số liệu tổng hợp theo thời gian. Với mỗi stage/operator, nên quan sát:
- Input records/bytes và output records/bytes.
- Processing time và busy/idle time.
- Queue wait, backpressure time và buffer occupancy.
- Parallelism, active tasks và task duration distribution.
- Shuffle read/write bytes, network time và spill.
- State size, checkpoint duration và checkpoint failures.
- Retry count, failure count và restart count.
- Watermark, event-time lag và late-event count nếu có window.
- Sink commit latency và write error.

Không chỉ xem average. P50, P95, P99, max và histogram theo partition giúp phát hiện tail latency hoặc skew. Một stage có average tốt nhưng max rất cao có thể đang bị một hot partition giữ chân.

Đặt metrics theo logical operator name và physical stage ID để so sánh hai góc nhìn. Khi plan thay đổi sau deploy, có thể phát hiện operator nào bị đổi parallelism, thêm shuffle hoặc chuyển sang strategy khác.

## 16. Logging có cấu trúc và correlation ID

Log hữu ích cần cho biết sự kiện thuộc job, stage, task và partition nào. Tránh log một chuỗi tự do chỉ ghi processing failed mà không có context.

Ví dụ một log có cấu trúc:

~~~json
{
  "event": "operator_failed",
  "run_id": "run-2026-042",
  "operator": "aggregate_by_customer",
  "stage_id": "stage-3",
  "task_id": "task-3-07",
  "partition": 7,
  "attempt": 2,
  "error_type": "StateBackendTimeout"
}
~~~

Correlation ID giúp nối log của source, operator và sink. Với record nhạy cảm, không ghi payload đầy đủ; dùng event ID hoặc hash ổn định, đồng thời áp dụng retention và access control cho log.

Không đưa customer ID, email, token hoặc dữ liệu bí mật vào metric label có cardinality cao. Metric label nên là dimension có tập giá trị giới hạn; định danh từng record phù hợp hơn với trace hoặc log có kiểm soát.

## 17. Explain plan và explain analyze

Trong các hệ thống có lệnh EXPLAIN, hãy phân biệt plan ước lượng với thông tin runtime. Explain plan thường cho thấy operator và strategy mà optimizer chọn; explain analyze hoặc execution profile có thể bổ sung số liệu thực tế như row count, elapsed time, loops hoặc memory.

Đối chiếu estimated rows với actual rows để tìm sai lệch cardinality. Nếu optimizer dự đoán 10.000 record nhưng thực tế có 50 triệu, join strategy hoặc memory allocation có thể không phù hợp. Nếu estimated bytes thấp hơn nhiều actual bytes, shuffle và buffer có thể lớn hơn dự kiến.

EXPLAIN không phải lúc nào cũng chạy query; semantics phụ thuộc engine và command. Hãy xác nhận liệu lệnh chỉ lập kế hoạch hay thực sự thực thi trước khi dùng trong môi trường production.

## 18. Lưu plan theo phiên bản và cấu hình

Execution plan có thể thay đổi khi code, schema, statistics, connector, engine version, optimizer setting, parallelism hoặc resource configuration thay đổi. Khi sự cố xuất hiện sau deploy, cần so sánh plan trước và sau thay đổi.

Một bộ thông tin hữu ích cho mỗi run:
- Application build/version và configuration revision.
- Engine/runtime version.
- Logical graph hoặc graph fingerprint.
- Optimized/physical plan snapshot.
- Source schema và relevant statistics snapshot.
- Parallelism, partition count và executor sizing.
- Run ID, start/end time và deployment ID.
- Metrics, traces và error summary.

Không cần lưu mọi payload để tái hiện sự cố. Lưu cấu hình, plan, schema/version và identifiers đủ để biết lần chạy nào dùng topology nào.

## 19. Quy trình điều tra khi kết quả sai

Khi output sai, đừng bắt đầu bằng việc thay parallelism hoặc tắt optimizer. Hãy tìm điểm đầu tiên mà dữ liệu thực tế khác contract.

1. Chụp logical graph và ghi contract của source, filter, transform, join/aggregate và sink.
2. Chụp optimized/physical plan của đúng run bị lỗi.
3. Chọn một input sample có event ID hoặc key có thể truy vết.
4. So sánh schema, count và giá trị tại ranh giới từng operator.
5. Tìm node đầu tiên tạo ra sai lệch.
6. Kiểm tra optimizer rewrite có giữ semantics hay không.
7. Kiểm tra partitioning, ordering, state và window nếu lỗi chỉ xuất hiện ở một số key hoặc thời điểm.
8. Kiểm tra retry, duplicate, late event và sink commit nếu số liệu cuối bị thiếu hoặc lặp.
9. Tạo test nhỏ tái hiện cùng input và dependency.
10. Chỉ thay đổi một yếu tố mỗi lần, rồi so sánh output và plan mới.

Ví dụ, tổng doanh thu thấp hơn kỳ vọng. Hãy đối chiếu số record sau Source, sau Filter, sau Join và trước Sink. Nếu count giảm bất thường ngay sau Filter, kiểm tra predicate và null semantics. Nếu count đúng nhưng amount sai sau Aggregate, kiểm tra type conversion, precision và combine function. Nếu aggregate đúng nhưng sink thiếu record, kiểm tra commit, retry và delivery semantics.

## 20. Quy trình điều tra khi pipeline chậm

Khi pipeline chậm, hãy xác định latency nằm ở đâu trước khi tối ưu:

| Triệu chứng | Kiểm tra trong plan | Kiểm tra runtime | Hướng điều tra tiếp |
|---|---|---|---|
| Source throughput thấp | Số split, source parallelism, scan strategy | Read latency, source lag, throttling | Connector, storage, partition count |
| Filter/Map tốn CPU | Fusion, pushdown, projection | CPU time, records/sec, allocation | Biểu thức, serialization, object creation |
| Shuffle lớn | Exchange type, partition count, key | Network bytes, spill, skew | Partitioning, partial aggregation, hot key |
| Aggregate chậm | Stateful operator, key distribution | State size, checkpoint, task tail latency | State backend, TTL, key skew |
| Queue tăng liên tục | Stage boundary, buffer sizing | Backpressure, queue wait, producer/consumer rate | Tìm downstream bottleneck và bounded flow |
| Sink chậm | Writer parallelism, batch/commit plan | Commit latency, retry, throttling | Sink quota, idempotency, batch size |
| Một task rất chậm | Partition mapping và locality | Max/P99 task duration, input skew | Hot key, straggler, resource contention |

Không tăng mọi parallelism cùng lúc. Tăng worker có thể làm tăng network, file handles, database connections và scheduling overhead. Hãy xác định bottleneck và kiểm tra giới hạn downstream trước.

## 21. Phân biệt backpressure với queueing và resource starvation

Backpressure là tín hiệu downstream không xử lý kịp tốc độ upstream và cần điều tiết lượng công việc. Queue growth là một biểu hiện có thể đi cùng backpressure, nhưng không đồng nghĩa hoàn toàn.

Các tình huống khác nhau:
- Backpressure: downstream phát tín hiệu giảm demand hoặc upstream bị chặn theo flow-control protocol.
- Queue buildup: producer tiếp tục gửi nhanh hơn consumer xử lý, khiến backlog tăng.
- Resource starvation: task sẵn sàng nhưng không có CPU/thread/connection để chạy.
- Blocking wait: worker đang giữ thread trong lúc chờ I/O hoặc future.
- Hot partition: một phần dữ liệu xử lý lâu hơn các partition còn lại.

Khi metrics cho thấy queue wait cao, cần kiểm tra consumer rate, executor active threads, pool saturation và downstream latency. Chỉ nhìn queue size không đủ để xác định nguyên nhân.

## 22. Một tình huống end-to-end: thêm một shuffle làm job chậm

Một pipeline trước đây chạy ổn định sau khi thay đổi yêu cầu: output cần group theo region thay vì customerId. Developer thay key ở Aggregate, job bắt đầu chậm rõ rệt.

Graph logic trước:

~~~mermaid
flowchart LR
    S["Order source"] --> F["Filter paid"]
    F --> A["Aggregate by customerId"]
    A --> K["Sink"]
~~~

Graph logic sau:

~~~mermaid
flowchart LR
    S["Order source"] --> F["Filter paid"]
    F --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

Physical plan trước và sau đều có Exchange, nhưng phân phối key thay đổi. Metrics cho thấy region có phân phối lệch: một region nhận phần lớn event. Một task của FinalAggregate xử lý lâu hơn nhiều task khác, trong khi các task còn lại hoàn tất sớm.

Quy trình điều tra:
1. So sánh graph diff và xác nhận chỉ key aggregation thay đổi.
2. So sánh physical plan, partition count và partitioner.
3. So sánh records/bytes theo partition.
4. Kiểm tra task duration P50/P95/P99/max.
5. Xác định hot region và đo tỷ lệ record.
6. Thử partial aggregation hoặc xử lý hot region riêng nếu semantics cho phép.
7. Chạy lại với input snapshot giống nhau và so sánh output correctness.

Giải pháp có thể là two-stage aggregation: thêm salt vào hot key để chia partial work, rồi merge các partial result theo region. Cần bảo đảm phép aggregate có thể combine đúng; với average, phải giữ sum và count thay vì lấy trung bình của các average một cách trực tiếp.

Điểm quan trọng là sự cố không nằm ở việc logical graph sai. Logical graph thể hiện đúng nghiệp vụ; physical partitioning và phân phối dữ liệu làm runtime có skew. Chỉ nhìn graph logic sẽ không phát hiện được bottleneck này.

## 23. Graph diff và plan diff sau thay đổi

Khi deploy một phiên bản mới, hãy so sánh:
- Node được thêm, bỏ hoặc đổi semantics.
- Edge/dependency được thêm hoặc loại bỏ.
- Schema và key contract thay đổi.
- Operator state hoặc window configuration thay đổi.
- Fusion boundary và Exchange/shuffle thay đổi.
- Partition count, parallelism và executor thay đổi.
- Sink mode, commit policy và retry thay đổi.

Graph diff cho biết ý định xử lý thay đổi ở đâu. Plan diff cho biết optimizer/runtime phản ứng với thay đổi đó như thế nào. Runtime metric diff cho biết tác động thực tế lên latency, throughput, resource và correctness.

Đừng so sánh plan chỉ bằng text diff nếu ID hoặc thứ tự hiển thị không ổn định. Chuẩn hóa operator name, properties và edge trước khi so sánh; giữ lại thông tin partition và strategy vì đó có thể là thay đổi quan trọng.

## 24. Những lỗi quan sát thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu graph logic | Không thấy shuffle, task và partition thực tế | Lưu cả optimized/physical plan |
| Coi mỗi logical node là một task | Ước lượng sai parallelism và overhead | Ánh xạ operator sang stage/task |
| Chỉ nhìn average latency | Bỏ sót straggler và skew | Xem histogram, P95/P99/max theo partition |
| Không gắn correlation ID | Khó nối log giữa source, stage và sink | Gắn run/operator/stage/task/partition ID |
| Trace mọi record không giới hạn | Cardinality và chi phí observability tăng cao | Sampling, batch trace hoặc key-based sampling |
| Đưa ID người dùng vào metric label | Cardinality cao và rủi ro lộ dữ liệu | Dùng label có tập giá trị giới hạn |
| Chụp plan khác run đang lỗi | Kết luận sai do config hoặc topology khác | Gắn plan với run ID và deployment version |
| Tối ưu trước khi xác định bottleneck | Tăng độ phức tạp nhưng không cải thiện | Dùng plan, trace và metrics tìm critical path |
| Bỏ qua actual row count | Không phát hiện sai lệch cardinality | So estimated với actual rows/bytes |
| Xem backpressure là lỗi mặc định | Có thể bỏ qua việc điều tiết hợp lệ | Đọc flow-control semantics và consumer rate |

## 25. Checklist trước khi kết luận một graph chạy đúng

- Logical graph có mô tả đầy đủ source, transform, branch và sink không?
- Mỗi node có input/output contract và error semantics không?
- Physical plan có giữ đúng dependency và ordering contract không?
- Operator fusion có bảo toàn semantics không?
- Exchange/shuffle có partition theo đúng key không?
- State, window, watermark và checkpoint có được cấu hình đúng không?
- Runtime task/partition có phân phối dữ liệu hợp lý không?
- Input/output count ở từng boundary có khớp kỳ vọng không?
- Retry có thể tạo duplicate hoặc side effect lặp không?
- Trace và logs có đủ ID để nối các stage không?
- Metrics có percentile, queue, backpressure, spill, state và sink latency không?
- Plan, config và build version có được lưu cùng run ID không?

### Ghi nhớ

**Logical graph mô tả điều hệ thống cần tính; physical execution plan mô tả runtime tổ chức việc tính đó; trace và metrics cho biết lần chạy thực tế đã diễn ra thế nào.** Khi gỡ lỗi, hãy ánh xạ từng logical node sang physical operator/stage/task, xác minh các biến đổi như fusion và shuffle giữ đúng contract, rồi đối chiếu row count, latency, partition, state và lỗi ở runtime. Chỉ khi ba góc nhìn khớp nhau mới có thể kết luận graph được thực thi đúng và hiệu quả.

