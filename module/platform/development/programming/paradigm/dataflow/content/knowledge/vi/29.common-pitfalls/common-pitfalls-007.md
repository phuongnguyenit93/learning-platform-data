# Quên token khởi tạo hoặc điều kiện dừng của vòng phản hồi

## 1. Vì sao vòng phản hồi dễ bị treo hoặc chạy mãi?

Trong **Dataflow Programming**, một vòng phản hồi (feedback loop) đưa output của một phần graph quay lại làm input cho phần xử lý trước đó. Vòng lặp có thể dùng để lan truyền trạng thái, tính toán lặp, xử lý graph traversal, cập nhật mô hình, thử lại công việc hoặc điều phối luồng sự kiện.

Một vòng phản hồi cần hai điều kiện độc lập:

1. **Token khởi tạo (initial token/seed):** dữ liệu hoặc trạng thái ban đầu giúp ít nhất một node trong chu trình có thể bắt đầu thực thi.
2. **Điều kiện dừng (termination condition):** quy tắc xác định khi nào vòng lặp đã hoàn thành, hội tụ, hết việc hoặc cần bị hủy.

Quên điều kiện thứ nhất có thể làm chu trình không bao giờ bắt đầu. Quên điều kiện thứ hai có thể khiến chu trình chạy vô hạn, tạo thêm công việc hoặc tiêu thụ tài nguyên liên tục.

```mermaid
flowchart LR
    S["Initial seed"] --> D["Delay / feedback state"]
    D --> P["Process"]
    P --> C{"Stop condition?"}
    C -->|"No: emit next token"| D
    C -->|"Yes: complete"| E["End"]
```

Vòng phản hồi không tự tạo ra dữ liệu đầu tiên và cũng không tự biết lúc nào đã đủ. Hai quyết định này phải nằm trong thiết kế graph hoặc hợp đồng của operator.

## 2. Hiểu đúng token trong dataflow

Từ token được dùng trong nhiều mô hình, nhưng ý nghĩa có thể khác nhau:

| Khái niệm | Ý nghĩa | Vai trò |
| --- | --- | --- |
| Data token | Một giá trị/record được truyền trên edge. | Cung cấp dữ liệu để node xử lý. |
| Initial token | Token ban đầu đặt trên edge/state của chu trình. | Khởi động chu trình có feedback. |
| Control token | Tín hiệu điều khiển như stop, continue, barrier hoặc completion. | Điều khiển luồng thực thi. |
| Demand/request credit | Quyền nhận thêm item trong Reactive Streams. | Điều tiết tốc độ theo backpressure. |
| Work item | Đơn vị công việc đang chờ xử lý. | Đại diện cho phần việc còn lại. |

Các khái niệm này có liên hệ nhưng không thay thế nhau. Một request trong Reactive Streams không phải business record. Một control token báo dừng không nhất thiết chứa dữ liệu nghiệp vụ. Một seed có thể là giá trị ban đầu, tập node bắt đầu hoặc trạng thái accumulator.

### 2.1. Initial token không nhất thiết là một record nghiệp vụ

Tùy thuật toán, seed có thể là:

- Giá trị ban đầu của accumulator.
- Node bắt đầu khi duyệt graph.
- Tập frontier ban đầu.
- Trạng thái rỗng đã được khởi tạo.
- Message điều khiển yêu cầu bắt đầu một iteration.
- Giá trị ban đầu trên feedback edge hoặc delay operator.

Điều quan trọng là node đầu tiên có đủ input/state theo contract để được kích hoạt.

### 2.2. Initial state và initial token

Một số runtime biểu diễn seed dưới dạng state được khởi tạo, số khác biểu diễn nó như token trên edge. Hai cách có thể tương đương về mặt thuật toán nhưng khác cách runtime lập lịch.

Không nên giả định state rỗng tự động tạo ra token. Nếu operator chỉ chạy khi nhận record, state đã tồn tại nhưng không có record kích hoạt vẫn có thể khiến graph đứng yên.

## 3. Chu trình không có token khởi tạo gây deadlock

Trong mô hình dataflow dựa trên token, một node chỉ có thể fire khi đủ token ở các input theo firing rule. Với một chu trình mà mọi node đều chờ input từ node đứng trước, nếu feedback edge ban đầu rỗng thì không node nào có thể bắt đầu.

Ví dụ:

```mermaid
flowchart LR
    A["A: transform"] --> B["B: aggregate"]
    B --> C["C: decide"]
    C -->|"feedback edge"| A
```

Nếu A chờ token từ C, B chờ output của A, C chờ output của B và feedback edge không có token, cả chu trình bị khóa.

### 3.1. Dấu hiệu nhận biết

- Job đã submit nhưng không có record nào được xử lý.
- Các operator trong chu trình đều idle hoặc blocked.
- Queue/feedback buffer rỗng.
- Không có source event nào kích hoạt chu trình.
- CPU thấp nhưng job không tiến triển.
- Không có exception rõ ràng vì runtime chỉ đang chờ input.

### 3.2. Phân biệt deadlock với source rỗng hợp lệ

Một source rỗng có thể là trạng thái hợp lệ nếu job chờ dữ liệu mới. Deadlock xuất hiện khi graph cần một token khởi tạo để tiến triển nhưng không có đường nào tạo token đó.

Hãy kiểm tra contract của source, seed initializer và feedback edge trước khi kết luận job bị treo.

## 4. Khởi tạo seed đúng cách

Seed cần được tạo tại boundary rõ ràng, có kiểu dữ liệu, phạm vi và semantics xác định.

Một quy trình:

1. Xác định node/edge đầu tiên cần token.
2. Xác định seed đại diện cho dữ liệu, state hay tín hiệu bắt đầu.
3. Tạo seed đúng một lần cho mỗi execution/partition/key theo yêu cầu.
4. Đặt seed vào source, initial state hoặc feedback buffer.
5. Xác định seed có được phát lại khi retry/recovery hay không.
6. Kiểm tra seed không bị tạo trùng hoặc bị bỏ mất.

### 4.1. Seed ở mức job

Một job có thể có một seed chung, ví dụ thuật toán bắt đầu từ node gốc của graph. Khi phân tán, seed cần được định tuyến tới đúng partition hoặc broadcast nếu tất cả worker cần nhận.

### 4.2. Seed ở mức key

Với keyed state, mỗi key có thể cần trạng thái khởi tạo riêng. Cần xác định seed được tạo khi key xuất hiện lần đầu, khi job khởi động hay từ một stream cấu hình.

### 4.3. Seed ở mức partition

Nếu mỗi partition tự xử lý một vùng dữ liệu, seed có thể cần một bản cho mỗi partition. Tạo seed toàn cục nhưng chỉ gửi một partition có thể khiến các partition còn lại không tiến triển.

### 4.4. Tránh seed trùng

Seed trùng có thể khiến thuật toán xử lý lặp, nhân đôi output hoặc cập nhật state nhiều lần. Dùng seed ID, execution ID và idempotency policy để phân biệt lần khởi tạo hợp lệ với retry.

## 5. Vòng phản hồi cần điều kiện dừng tường minh

Có seed mới chỉ giải quyết việc bắt đầu. Vòng lặp còn cần quy tắc dừng.

Các dạng termination condition phổ biến:

| Loại | Điều kiện kết thúc | Ví dụ |
| --- | --- | --- |
| Bounded iteration | Đạt số vòng tối đa. | Chạy 20 epoch. |
| Work exhaustion | Không còn work item. | Frontier rỗng khi duyệt graph. |
| Convergence | Thay đổi nhỏ hơn ngưỡng. | Sai số dưới epsilon. |
| Fixed point | Kết quả không đổi giữa hai vòng. | Tập quan hệ không tăng nữa. |
| External signal | Nhận tín hiệu stop/cancel. | Người vận hành dừng job. |
| Deadline | Đạt giới hạn thời gian. | Dừng sau 30 giây. |
| Domain condition | Đạt mục tiêu nghiệp vụ. | Đủ số bản ghi hợp lệ. |

Một vòng lặp production thường cần nhiều hơn một điều kiện: ví dụ hội tụ hoặc đạt max iteration, kèm cancellation và deadline để bảo vệ tài nguyên.

### 5.1. Điều kiện dừng phải kiểm tra trên trạng thái đúng

Nếu kiểm tra trước khi cập nhật state, có thể dừng sớm một vòng. Nếu kiểm tra sau khi phát output nhưng trước khi cập nhật counter, có thể phát dư một iteration.

Hãy định nghĩa rõ điều kiện được đánh giá ở đầu vòng, cuối vòng hay sau khi toàn bộ output của vòng đã hoàn tất.

### 5.2. Không dùng timeout làm điều kiện hội tụ

Timeout chỉ giới hạn thời gian chạy. Nó không chứng minh kết quả đã hội tụ hoặc hoàn tất đúng nghiệp vụ. Nếu hết deadline, trạng thái nên được báo là timed out/cancelled, không phải completed.

## 6. Phân biệt deadlock, livelock và infinite loop

| Trạng thái | Điều xảy ra | Dấu hiệu |
| --- | --- | --- |
| Deadlock | Không node nào có thể tiến triển vì đang chờ nhau. | Throughput bằng 0, task blocked/idle. |
| Livelock | Node vẫn chạy nhưng không tạo tiến triển hữu ích. | CPU/traffic tăng, state không đạt mục tiêu. |
| Infinite loop | Điều kiện dừng không bao giờ đúng. | Iteration tăng không giới hạn. |
| Starvation | Một nhánh/key không được cấp tài nguyên hoặc token. | Một phần graph tiến triển, phần khác đứng. |
| Retry storm | Lỗi kích hoạt retry liên tục. | Request/error rate tăng theo vòng lặp. |

### 6.1. Deadlock

Thường liên quan đến thiếu initial token, dependency cycle không có delay, hoặc các node chờ tài nguyên/token từ nhau.

### 6.2. Livelock

Ví dụ hai node liên tục gửi token "thử lại" qua lại nhưng không thay đổi state. Hệ thống hoạt động nhưng không tiến gần mục tiêu.

### 6.3. Infinite loop

Ví dụ điều kiện dừng kiểm tra counter bằng 10 nhưng counter bị reset về 0 ở mỗi vòng. Vòng lặp không bao giờ đạt 10.

### 6.4. Starvation

Một key ít dữ liệu có thể không bao giờ được xử lý nếu scheduler luôn ưu tiên key nóng. Cần fairness, quota hoặc partitioning policy phù hợp.

## 7. Mô hình bounded iteration

Bounded iteration có giới hạn số vòng rõ ràng. Đây là lựa chọn tốt khi thuật toán có số bước tối đa tự nhiên hoặc cần giới hạn chi phí.

Pseudo-code:

```text
state = initialState
for iteration in 0 .. maxIterations - 1:
    nextState = step(state)
    if converged(state, nextState):
        return nextState
    state = nextState
return NOT_CONVERGED
```

Bounded iteration cần phân biệt:

- Completed: thuật toán kết thúc theo điều kiện thành công.
- Max iterations reached: đã hết ngân sách vòng lặp.
- Cancelled: bị yêu cầu dừng.
- Failed: một bước xử lý lỗi.

Không nên trả kết quả bình thường khi đã chạm max iteration mà chưa hội tụ.

## 8. Mô hình convergence và fixed point

Với thuật toán lặp để hội tụ, điều kiện dừng thường dựa trên độ thay đổi giữa hai trạng thái liên tiếp.

\[
\lVert x_{n+1} - x_n \rVert < \varepsilon
\]

Trong đó:

- \(x_n\) là trạng thái ở iteration n.
- \(\varepsilon\) là tolerance.
- Norm hoặc distance phải phù hợp với kiểu dữ liệu và mục tiêu thuật toán.

### 8.1. Chọn epsilon có ý nghĩa

Epsilon quá lớn có thể dừng sớm khi kết quả chưa đủ chính xác. Epsilon quá nhỏ có thể khiến vòng lặp chạy rất lâu hoặc không bao giờ đạt do sai số floating-point.

### 8.2. Fixed point

Với bài toán tập hợp, fixed point có thể là trạng thái mà vòng tiếp theo không tạo thêm phần tử mới. Ví dụ graph reachability kết thúc khi frontier rỗng.

### 8.3. Không so sánh floating-point bằng phép bằng tuyệt đối

Không nên dùng phép so sánh bằng tuyệt đối với số thực nếu thuật toán có sai số làm tròn. Dùng tolerance phù hợp, kiểm tra NaN/Infinity và đặt max iteration.

### 8.4. Theo dõi tiến độ hội tụ

Ghi nhận iteration count, residual/delta, số phần tử mới và thời gian mỗi vòng. Nếu delta không giảm hoặc tăng trở lại, có thể thuật toán dao động hoặc diverge.

## 9. Vòng lặp theo work exhaustion

Với graph traversal hoặc worklist processing, vòng lặp có thể dừng khi không còn công việc:

```mermaid
flowchart TB
    Q["Frontier / work queue"] --> P["Process current items"]
    P --> N["Discover new items"]
    N --> F{"New work exists?"}
    F -->|"Yes"| Q
    F -->|"No"| E["Complete"]
```

Điều kiện dừng là frontier rỗng sau khi xử lý hết work item đang in-flight. Trong hệ thống phân tán, queue cục bộ rỗng chưa đủ để kết luận toàn hệ thống hết việc; phải tính cả message đang truyền và task đang xử lý.

### 9.1. Tránh tái thêm work đã xử lý

Dùng visited set, deduplication key hoặc monotonic state để tránh node/event được đưa vào frontier vô hạn.

### 9.2. Work item lỗi

Nếu work item lỗi bị retry vô hạn, queue không bao giờ rỗng. Cần retry budget, backoff, DLQ hoặc terminal error policy.

## 10. Token marking và khả năng kích hoạt của chu trình

Trong mô hình token-based, marking mô tả số token hiện có trên từng edge. Firing rule xác định khi nào node đủ token để chạy.

Một chu trình có thể cần một hoặc nhiều initial token trên feedback edge. Số lượng và vị trí token ảnh hưởng:

- Node nào có thể chạy đầu tiên.
- Mức độ song song trong chu trình.
- Số vòng có thể chạy đồng thời.
- Khả năng deadlock.
- Buffering và throughput.

### 10.1. Một token có thể đủ để khởi động

Với một vòng lặp tuần tự, một initial token trên delay edge có thể đủ để bắt đầu. Nhưng với node có nhiều input hoặc cần nhiều token để fire, phải cấp đủ theo firing rule.

### 10.2. Token không được nhân bản tùy tiện

Nếu mỗi iteration phát nhiều token hơn số token được tiêu thụ hoặc hoàn tất, queue có thể tăng không giới hạn. Cần kiểm tra production/consumption rate và giới hạn buffer.

### 10.3. Delay operator

Delay operator giữ state/token qua ranh giới iteration. Nó có thể tạo initial value và phân tách phụ thuộc theo vòng. Phải định nghĩa rõ giá trị đầu, update semantics và thời điểm phát giá trị mới.

## 11. Synchronous Dataflow và initial tokens

Trong Synchronous Dataflow (SDF), mỗi actor có production/consumption rate xác định. Graph cần một lịch thực thi hợp lệ để các actor luôn có đủ token.

Với cycle, initial tokens trên edge có thể cần thiết để tạo lịch khả thi. Nếu thiếu initial tokens, không actor nào trong chu trình có thể fire. Nếu token rate mất cân bằng, buffer có thể tăng hoặc schedule không tồn tại.

### 11.1. Balance equation

Với edge nối actor A tới B, số lần firing và production/consumption rate phải tương thích. Một repetition vector hợp lệ giúp xác định số lần mỗi actor cần chạy trong chu kỳ schedule.

Không cần tính toán repetition vector cho mọi pipeline, nhưng cần hiểu rằng token rate là một phần của contract graph, không phải chi tiết runtime ngẫu nhiên.

### 11.2. Initial tokens và latency

Initial tokens trên feedback edge thường biểu diễn độ trễ/giá trị trạng thái ban đầu. Thay đổi số token có thể thay đổi latency, throughput và semantics.

### 11.3. Kiểm tra schedule

Với graph SDF, nên kiểm tra balance, initial marking và buffer bound trước khi triển khai. Một graph chạy được với một seed có thể vẫn có schedule không ổn định khi thay production rate.

## 12. Reactive Streams: demand không phải seed dữ liệu

Reactive Streams dùng Subscription.request(n) để Subscriber yêu cầu Publisher phát tối đa n item bổ sung theo demand. Demand là credit/backpressure, không phải token nghiệp vụ của feedback loop.

Một Subscriber không request item nào có thể khiến Publisher không phát dữ liệu dù source có record. Đây là thiếu demand, không phải thiếu initial data token.

### 12.1. Hai điều kiện riêng

- Seed/data availability: có dữ liệu hoặc trạng thái để bắt đầu công việc.
- Demand: downstream có yêu cầu nhận thêm item hay chưa.

Một pipeline có thể có seed nhưng không có demand, hoặc có demand nhưng không có seed. Cả hai đều có thể dẫn đến không có output, nhưng nguyên nhân và cách sửa khác nhau.

### 12.2. Tránh request vô hạn để chữa vòng lặp

Gọi request(Long.MAX_VALUE) có thể bỏ qua backpressure và làm queue/buffer tăng nếu producer nhanh hơn consumer. Nó không sửa được termination condition bị thiếu.

### 12.3. Cancel là một control signal

Subscriber có thể gọi cancel để ngừng nhận dữ liệu. Cancel cần được truyền qua graph và giải phóng resource. Nó không đồng nghĩa với thuật toán đã hội tụ hoặc hoàn tất thành công.

## 13. CompletableFuture: dependency cycle và vòng lặp async

CompletableFuture biểu diễn completion dependency. Một chuỗi future chỉ hoàn tất khi dependency của nó hoàn tất.

Ví dụ dependency cycle:

```text
futureA waits for futureB
futureB waits for futureA

Neither future can complete first.
```

Đây là deadlock logic dù không nhất thiết có thread bị khóa bằng monitor.

### 13.1. Không tạo future chờ chính nó

Nếu callback của future tạo một future mới rồi ghép lại theo cách phụ thuộc vào completion của chính kết quả đó, graph dependency có thể tự tham chiếu và không bao giờ hoàn tất.

### 13.2. Dùng loop điều khiển rõ ràng

Với iteration async, biểu diễn trạng thái lặp, max iteration, cancellation và completion rõ ràng. Tránh tạo chuỗi future đệ quy vô hạn mà không có giới hạn hoặc điều kiện dừng.

### 13.3. Xử lý exception

Nếu một iteration fail, quyết định rõ fail-fast, retry có giới hạn hay chuyển lỗi sang nhánh khác. Không để future bị bỏ quên ở trạng thái incomplete.

## 14. Vòng phản hồi phân tán và termination detection

Trong hệ thống phân tán, một worker không thể kết luận toàn graph đã hết việc chỉ vì local queue rỗng.

Có thể vẫn còn:

- Message đang truyền trên network.
- Task đang chạy ở worker khác.
- Async request chưa trả kết quả.
- Retry đang chờ backoff.
- Timer chưa kích hoạt.
- Token đang nằm trong broker hoặc buffer.

### 14.1. Global termination

Global termination thường cần coordinator/protocol theo dõi trạng thái active/idle của worker và message in-flight. Một worker chỉ báo idle chưa đủ; coordinator phải biết không còn công việc đang được xử lý hoặc đang truyền.

### 14.2. Epoch hoặc barrier

Một số thuật toán dùng epoch, barrier hoặc quiescence detection để xác định một vòng đã hoàn tất. Tất cả participant phải báo trạng thái của cùng epoch trước khi chuyển iteration.

### 14.3. Watermark không phải termination signal

Watermark biểu diễn tiến độ event time theo semantics của stream processor. Watermark tiến tới một mốc không có nghĩa source đã kết thúc hoặc toàn bộ feedback loop đã hoàn tất.

### 14.4. Infinite stream

Với source vô hạn, work exhaustion không thể xảy ra tự nhiên. Cần explicit cancellation, bounded window, deadline, stop event hoặc domain condition.

## 15. Backpressure và token capacity trong feedback loop

Feedback loop có thể khuếch đại lượng dữ liệu nếu một iteration tạo nhiều token hơn iteration trước tiêu thụ.

Các thông số cần theo dõi:

- Token/record production rate.
- Consumption rate.
- Feedback buffer capacity.
- Số iteration đang in-flight.
- Queue length và oldest-item age.
- Retry count và delay.
- Downstream demand.

### 15.1. Fan-out lớn

Nếu một token tạo 10 token mới ở mỗi vòng, lượng công việc có thể tăng theo cấp số nhân. Cần deduplication, pruning, quota hoặc giới hạn depth.

### 15.2. Buffer không giới hạn

Unbounded queue che giấu việc consumer không theo kịp cho đến khi memory cạn. Dùng bounded buffer và định nghĩa hành vi khi đầy: block, reject, drop theo policy hoặc backpressure.

### 15.3. Retry feedback

Nếu lỗi tạo retry token nhưng retry lại đi vào cùng nhánh gây lỗi, hệ thống có thể tạo retry storm. Dùng exponential backoff có jitter, retry budget và DLQ/terminal state.

## 16. Cancellation, timeout và graceful shutdown

Một vòng lặp cần đường dừng ngoài điều kiện nghiệp vụ:

- Cancellation từ caller/operator.
- Deadline hoặc timeout.
- Shutdown của job.
- Resource budget bị vượt.
- Error không thể phục hồi.

### 16.1. Cancellation phải lan truyền

Khi vòng lặp dừng, cần ngăn phát token mới, hủy async operation có thể hủy, giải phóng resource và xử lý token đang in-flight theo policy.

### 16.2. Timeout không phải success

Nếu deadline hết trước khi hội tụ, trả trạng thái timed out hoặc incomplete. Không chuyển kết quả trung gian thành success nếu contract không cho phép.

### 16.3. Graceful shutdown

Một shutdown có thể dừng nhận input mới nhưng cho phép work in-flight hoàn tất. Phải định nghĩa checkpoint/drain semantics để không làm mất token hoặc phát lại không kiểm soát.

## 17. Retry, checkpoint và khôi phục vòng phản hồi

Sau lỗi, runtime có thể khôi phục state và phát lại input. Vòng phản hồi cần bảo toàn:

- Initial seed đã được áp dụng hay chưa.
- Iteration/epoch hiện tại.
- Feedback token đang chờ.
- Work item đã xử lý/chưa xử lý.
- Retry count và idempotency key.
- Termination/cancellation state.

### 17.1. Seed phải idempotent

Nếu restart làm seed được phát lại, có thể tạo duplicate work. Gắn execution ID/seed ID và lưu trạng thái khởi tạo trong checkpoint hoặc dùng initializer idempotent.

### 17.2. Checkpoint không nên lưu control state thiếu nhất quán

Nếu checkpoint lưu data state nhưng không lưu iteration counter hoặc feedback queue tương ứng, sau restore vòng lặp có thể chạy lại sai số vòng hoặc bỏ mất token.

### 17.3. Exactly-once không thay thế termination

Checkpoint/replay có thể bảo vệ state consistency nhưng không tự tạo điều kiện dừng. Một vòng lặp vô hạn vẫn tiếp tục sau recovery nếu không có stop rule.

## 18. Quan sát vòng phản hồi

Để debug, mỗi vòng nên có metadata:

| Metric/field | Ý nghĩa |
| --- | --- |
| iteration_id | Nhận diện vòng lặp/epoch. |
| seed_count | Số token khởi tạo. |
| input_token_count | Token nhận vào vòng. |
| output_token_count | Token phát ra vòng tiếp theo. |
| queue_depth | Công việc đang chờ. |
| in_flight_count | Công việc đang xử lý/truyền. |
| progress/delta | Mức thay đổi hoặc tiến độ hội tụ. |
| stop_reason | Converged, exhausted, max iterations, cancelled, timeout. |
| retry_count | Số lần thử lại. |

### 18.1. Phân biệt không bắt đầu và không kết thúc

- Không bắt đầu: seed_count bằng 0 hoặc không có node nào enabled.
- Không kết thúc: iteration tăng, queue/traffic còn hoạt động hoặc delta không đạt ngưỡng.
- Deadlock: queue rỗng nhưng dependency/in-flight state chưa giải quyết.
- Livelock: hoạt động tiếp diễn nhưng progress/delta không đổi.

### 18.2. Tránh metric cardinality cao

Không dùng từng event ID làm metric label. Dùng pipeline/operator/stop reason và histogram iteration duration; đưa ID cụ thể vào log hoặc trace.

### 18.3. Log stop reason

Khi kết thúc, ghi rõ lý do: converged, no work, max iterations, cancelled, deadline hoặc failed. Một dòng "loop finished" không đủ để phân biệt hoàn tất hợp lệ với bị cắt do timeout.

## 19. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Feedback edge rỗng nhưng không có source seed | Chu trình deadlock. | Khởi tạo token/state rõ ràng. |
| Seed được phát ở mọi retry | Duplicate work hoặc output. | Seed ID và initializer idempotent. |
| Không có max iteration | Infinite loop không giới hạn. | Bounded iteration và stop condition. |
| So sánh floating-point bằng equals | Không hội tụ hoặc dừng sai. | Tolerance, finite check và max iteration. |
| Dừng khi local queue rỗng | Kết luận sớm khi còn message in-flight. | Global termination detection. |
| Coi watermark là end-of-stream | Dừng sớm khi source vẫn hoạt động. | Dùng completion/cancel signal đúng semantics. |
| Dùng request(Long.MAX_VALUE) để chạy cho xong | Mất backpressure, buffer có thể tăng. | Request theo demand và giới hạn capacity. |
| Retry vô hạn trong feedback path | Retry storm/livelock. | Retry budget, backoff, DLQ. |
| Fan-out không giới hạn | Token/work tăng theo cấp số nhân. | Quota, pruning, dedup và depth bound. |
| Không lưu iteration trong checkpoint | Restore chạy sai vòng hoặc lặp lại seed. | Snapshot data và control state nhất quán. |
| Timeout được xem là success | Trả kết quả chưa hoàn tất. | Trả stop reason timed out. |
| Không có progress metric | Khó phân biệt livelock với xử lý chậm. | Theo dõi delta, queue và token rate. |

## 20. Ví dụ Java 17: graph traversal có seed và work exhaustion

Ví dụ sau tìm các node có thể đi tới từ một node bắt đầu. Seed là node đầu tiên. Mỗi vòng xử lý frontier hiện tại và tạo frontier tiếp theo. Thuật toán kết thúc khi không còn node mới; max iteration là hàng rào bảo vệ.

Lưu thành ReachabilityLoop.java:

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class ReachabilityLoop {
    record Edge(String from, String to) {}

    static Set<String> reachable(
            String initialToken,
            List<Edge> edges,
            int maxIterations) {
        if (initialToken == null || initialToken.isBlank()) {
            throw new IllegalArgumentException(
                    "An initial token is required");
        }
        if (maxIterations <= 0) {
            throw new IllegalArgumentException(
                    "maxIterations must be positive");
        }

        Set<String> visited = new LinkedHashSet<>();
        Set<String> frontier = new LinkedHashSet<>(
                Set.of(initialToken));

        int iteration = 0;
        while (!frontier.isEmpty()) {
            if (iteration >= maxIterations) {
                throw new IllegalStateException(
                        "Iteration limit reached before exhaustion");
            }
            iteration++;

            visited.addAll(frontier);
            Set<String> next = new LinkedHashSet<>();
            for (Edge edge : edges) {
                if (frontier.contains(edge.from())
                        && !visited.contains(edge.to())) {
                    next.add(edge.to());
                }
            }
            next.removeAll(visited);
            frontier = next;
        }
        return Set.copyOf(visited);
    }

    public static void main(String[] args) {
        List<Edge> graph = new ArrayList<>(List.of(
                new Edge("A", "B"),
                new Edge("B", "C"),
                new Edge("C", "A"),
                new Edge("C", "D")
        ));

        Set<String> result = reachable("A", graph, 10);
        Set<String> expected = Set.of("A", "B", "C", "D");
        if (!result.equals(expected)) {
            throw new AssertionError(
                    "Unexpected reachable set: " + result);
        }
        System.out.println(result);
    }
}
```

### 20.1. Vì sao ví dụ này dừng?

- Initial token là node A.
- Frontier chứa các node cần xử lý trong vòng hiện tại.
- Visited ngăn node đã xử lý được thêm lại do cycle.
- Vòng lặp kết thúc khi frontier rỗng.
- maxIterations bảo vệ trường hợp graph hoặc logic phát sinh không tiến triển như dự kiến.

Nếu bỏ initial token, frontier không có phần tử và thuật toán trả tập rỗng mà không xử lý graph. Nếu bỏ visited/deduplication, chu trình A -> B -> C -> A có thể lặp mãi.

## 21. Ví dụ Java 17: convergence có giới hạn

Ví dụ sau tìm gần đúng nghiệm của phép lặp x(n+1) = (x(n) + a/x(n))/2, với a dương. Đây là một dạng iteration hội tụ về căn bậc hai của a khi seed dương.

```java
public final class ConvergenceLoop {
    record Result(
            double value,
            int iterations,
            boolean converged) {}

    static Result squareRoot(
            double value,
            double initialToken,
            double epsilon,
            int maxIterations) {
        if (!(value > 0.0)
                || !(initialToken > 0.0)
                || !(epsilon > 0.0)
                || maxIterations <= 0) {
            throw new IllegalArgumentException(
                    "Invalid iteration parameters");
        }

        double current = initialToken;
        for (int i = 1; i <= maxIterations; i++) {
            double next = 0.5 * (current + value / current);
            if (!Double.isFinite(next)) {
                throw new ArithmeticException(
                        "Iteration produced a non-finite value");
            }
            if (Math.abs(next - current) <= epsilon) {
                return new Result(next, i, true);
            }
            current = next;
        }
        return new Result(current, maxIterations, false);
    }

    public static void main(String[] args) {
        Result result = squareRoot(2.0, 1.0, 1.0e-12, 100);
        if (!result.converged()) {
            throw new AssertionError("Did not converge");
        }
        System.out.println(result);
    }
}
```

### 21.1. Ý nghĩa của seed và stop condition

- initialToken là giá trị x ban đầu.
- Mỗi vòng tính giá trị kế tiếp.
- epsilon xác định mức thay đổi đủ nhỏ.
- maxIterations giới hạn chi phí.
- Result phân biệt hội tụ với hết giới hạn.

Không nên chỉ trả double cuối cùng mà không cho caller biết thuật toán có hội tụ hay đã dừng do hết vòng.

## 22. Ví dụ kiểm thử các trường hợp thiếu seed và thiếu termination

Một test suite nên kiểm tra cả trường hợp hợp lệ và lỗi cấu hình:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReachabilityLoopTest {
    @Test
    void requiresAnInitialToken() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ReachabilityLoop.reachable(
                        " ", List.of(), 10));
    }

    @Test
    void stopsWhenNoNewWorkRemains() {
        var edges = List.of(
                new ReachabilityLoop.Edge("A", "B"),
                new ReachabilityLoop.Edge("B", "A"));

        assertEquals(
                java.util.Set.of("A", "B"),
                ReachabilityLoop.reachable("A", edges, 10));
    }

    @Test
    void enforcesAnIterationLimit() {
        assertThrows(
                IllegalStateException.class,
                () -> ReachabilityLoop.reachable(
                        "A",
                        List.of(
                                new ReachabilityLoop.Edge("A", "B"),
                                new ReachabilityLoop.Edge("B", "C")),
                        1));
    }
}
```

Test trên minh họa validation đầu vào và termination. Với runtime dataflow thực tế, bổ sung test cho feedback channel, state restore, distributed termination và cancellation.

## 23. Quy trình thiết kế feedback loop an toàn

### Bước 1 — Xác định chu trình

Vẽ các node, edge, delay/state operator và vị trí feedback quay về graph.

### Bước 2 — Xác định token khởi tạo

Chọn seed/data/state/control signal. Ghi rõ số lượng, vị trí, scope theo job/key/partition và quy tắc tạo lại khi recovery.

### Bước 3 — Xác định firing rule

Nêu rõ mỗi node cần bao nhiêu token ở input nào mới được kích hoạt; kiểm tra cycle có thể bắt đầu.

### Bước 4 — Xác định tiến triển

Định nghĩa mỗi iteration phải tiêu thụ/phát token gì, state thay đổi ra sao và progress metric nào chứng minh có tiến triển.

### Bước 5 — Chọn termination condition

Chọn work exhaustion, convergence, fixed point, iteration bound, external stop hoặc deadline. Có thể kết hợp nhiều điều kiện.

### Bước 6 — Kiểm soát token và backpressure

Đặt buffer capacity, in-flight limit, fan-out bound, retry budget và demand policy.

### Bước 7 — Thiết kế distributed termination

Theo dõi message in-flight, active worker, timer và async request; không dựa vào local queue rỗng.

### Bước 8 — Thiết kế recovery

Checkpoint cả data state và control state cần thiết: seed applied, iteration, feedback queue và stop status.

### Bước 9 — Thêm cancellation và deadline

Đảm bảo vòng lặp có thể dừng khi caller, runtime hoặc operator yêu cầu.

### Bước 10 — Quan sát và kiểm thử

Theo dõi seed count, iteration, queue, in-flight, progress, stop reason và retry. Test thiếu seed, thiếu stop condition, cycle, duplicate seed và restore.

## 24. Bài tập tự đánh giá

**Bài A — Initial token.** Một chu trình A -> B -> C -> A mà mọi node đều chờ input có thể bắt đầu nếu feedback edge rỗng không?

**Gợi ý:** Không. Nếu không có source/seed khác kích hoạt, mọi node đều chờ token và chu trình deadlock.

**Bài B — Seed scope.** Vì sao seed ở mức job có thể chưa đủ cho graph partitioned?

**Gợi ý:** Mỗi partition/key có thể cần seed riêng hoặc cần broadcast/route seed tới đúng participant.

**Bài C — Termination.** Vòng lặp có seed và mỗi vòng tạo token mới. Điều gì xảy ra nếu không có stop condition?

**Gợi ý:** Nó có thể chạy vô hạn, tăng queue hoặc tiêu thụ CPU/network/state liên tục.

**Bài D — Convergence.** Vì sao cần max iteration bên cạnh epsilon?

**Gợi ý:** Thuật toán có thể dao động hoặc không hội tụ; max iteration giới hạn tài nguyên và giúp báo trạng thái không hội tụ.

**Bài E — Reactive Streams.** request(1) có phải initial data token không?

**Gợi ý:** Không. Nó là demand credit cho phép Publisher phát item; seed là dữ liệu/state khởi tạo của thuật toán.

**Bài F — Distributed termination.** Local queue rỗng có đủ chứng minh graph đã hết việc không?

**Gợi ý:** Không. Vẫn có thể có message in-flight, task active, async request hoặc timer.

**Bài G — Recovery.** Vì sao cần checkpoint cả iteration counter và seed-applied state?

**Gợi ý:** Để restore không khởi tạo lại seed hoặc lặp sai iteration.

**Bài H — Deadlock hay livelock?** CPU cao, token liên tục qua lại nhưng state không tiến gần mục tiêu là trạng thái nào?

**Gợi ý:** Livelock; hệ thống hoạt động nhưng không tạo tiến triển hữu ích.

## 25. Ghi nhớ

**Một vòng phản hồi cần cả token khởi tạo để bắt đầu và điều kiện dừng để kết thúc.** Seed phải được tạo đúng scope, đúng một lần theo semantics và có thể khôi phục an toàn. Termination có thể dựa trên work exhaustion, convergence, fixed point, iteration bound, external signal hoặc deadline.

Phân biệt deadlock, livelock, starvation và infinite loop; theo dõi token, queue, in-flight work và progress. Trong hệ thống phân tán, phải dùng global termination detection thay vì chỉ nhìn queue cục bộ. Với Reactive Streams, demand/request là cơ chế backpressure, không phải seed dữ liệu. Cuối cùng, checkpoint cả data state lẫn control state để retry/recovery không làm mất hoặc nhân token.
