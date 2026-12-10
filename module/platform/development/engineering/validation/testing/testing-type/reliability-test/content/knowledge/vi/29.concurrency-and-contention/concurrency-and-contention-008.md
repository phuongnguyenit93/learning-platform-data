# Điều phối lịch thực thi để tái hiện lỗi có kiểm soát

Lỗi đồng thời thường phụ thuộc vào thứ tự các tác vụ được thực thi. Hai request có thể cùng đọc một giá trị rồi ghi đè kết quả của nhau; worker có thể nhận cùng một message trước khi trạng thái đã được cập nhật; một node có thể tiếp tục ghi sau khi quyền lease đã chuyển sang node khác. Các lỗi này có thể xuất hiện rất hiếm trong production vì chỉ một số cách xen kẽ giữa các bước mới kích hoạt được điều kiện lỗi.

Điều phối lịch thực thi (execution schedule coordination) là cách kiểm soát thời điểm các tác vụ được phép tiến lên tại những điểm đồng bộ đã chọn. Thay vì hy vọng hệ điều hành hoặc runtime tình cờ tạo đúng thứ tự cần kiểm tra, bài thử đặt các actor vào những trạng thái xác định, giữ chúng tại các điểm chờ, rồi giải phóng theo lịch đã mô tả. Cách làm này giúp tái hiện race condition, deadlock, lost update, stale read, duplicate processing và các lỗi chuyển giao quyền một cách có thể lặp lại.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Đồng thời và tranh chấp, nội dung giải thích cách xây dựng lịch thực thi có kiểm soát, xác định quan hệ happens-before, phối hợp actor bằng barrier/latch/channel, ghi lại interleaving và xác minh kết quả bằng oracle dữ liệu. Mục tiêu là biến một lỗi khó tái hiện thành một kịch bản kiểm thử rõ ràng, an toàn và có bằng chứng.

## 1. Vì sao cần điều phối lịch thực thi?

Một test chạy nhiều thread hoặc gửi nhiều request đồng thời không đảm bảo sẽ tái hiện cùng một interleaving ở mỗi lần chạy. Scheduler của hệ điều hành, runtime, garbage collector, CPU load, network latency và I/O đều ảnh hưởng đến thứ tự thực tế.

Ví dụ, hai request cùng cập nhật số lượng tồn kho:

1. Request A đọc `stock = 1`.
2. Request B đọc `stock = 1`.
3. A kiểm tra đủ hàng.
4. B kiểm tra đủ hàng.
5. A ghi `stock = 0` và tạo đơn.
6. B ghi `stock = 0` và tạo thêm đơn.

Kết quả cuối cùng có thể là hai đơn được xác nhận dù chỉ có một sản phẩm. Nếu test chỉ gửi hai request gần nhau, có lần lỗi xảy ra, có lần không. Điều phối lịch cho phép giữ A và B ngay sau bước đọc, rồi cho cả hai đi qua kiểm tra trước khi tiếp tục ghi. Khi đó, test chủ động tạo đúng điều kiện race cần kiểm tra.

Điều phối lịch đặc biệt hữu ích khi:

- Lỗi chỉ xuất hiện ở một thứ tự đọc/ghi cụ thể.
- Cần chứng minh một lock, transaction hoặc compare-and-set thật sự bảo vệ invariant.
- Cần kiểm tra worker crash hoặc pause tại ranh giới giữa hai thao tác.
- Cần tạo network delay, duplicate delivery hoặc response reorder theo kịch bản.
- Cần tái hiện failover trong lúc một transaction hoặc lease renewal đang diễn ra.
- Cần giữ một test ổn định để điều tra regression sau khi sửa lỗi.

## 2. Concurrency, parallelism và interleaving

**Concurrency** là việc nhiều tác vụ có thể tiến triển trong cùng khoảng thời gian, với các bước của chúng xen kẽ nhau. **Parallelism** là việc nhiều bước thực sự chạy đồng thời trên nhiều CPU/core hoặc execution resource. Một lỗi concurrency có thể xuất hiện ngay cả khi runtime chỉ chạy một thread tại một thời điểm, vì scheduler vẫn có thể xen kẽ các bước theo thứ tự gây lỗi.

Một **interleaving** là thứ tự các bước của nhiều actor được xen kẽ. Nếu actor A có các bước A1, A2, A3 và actor B có B1, B2, thì lịch có thể là:

```text
A1 -> B1 -> A2 -> B2 -> A3
```

hoặc:

```text
B1 -> A1 -> A2 -> A3 -> B2
```

Mỗi actor vẫn giữ thứ tự nội bộ của nó, nhưng thứ tự giữa các actor thay đổi. Một lỗi race thường chỉ xuất hiện ở một tập con interleaving.

### 2.1. Lịch thực thi có kiểm soát

Một schedule test định nghĩa:

- Các actor tham gia, ví dụ request A, request B, worker, coordinator hoặc database transaction.
- Các điểm đồng bộ mà actor phải dừng hoặc phát tín hiệu.
- Điều kiện để actor được tiếp tục.
- Thứ tự giải phóng các điểm chờ.
- Điều kiện kết thúc và oracle kiểm tra kết quả.
- Timeout/watchdog để test không treo vô hạn.

Lịch không cần điều khiển mọi instruction của CPU. Thường chỉ cần kiểm soát các ranh giới có ý nghĩa đối với invariant: sau khi đọc, trước khi ghi, trước commit, sau khi nhận message, trước ACK hoặc trước khi gia hạn lease.

### 2.2. Partial order và happens-before

Trong hệ thống đồng thời, không phải mọi sự kiện đều có một thứ tự toàn phần có thể quan sát. Quan hệ **happens-before** biểu diễn việc một sự kiện phải xảy ra trước sự kiện khác theo quy tắc đồng bộ hoặc truyền thông.

Ví dụ:

- Trong cùng một thread, bước trước trong chương trình xảy ra trước bước sau theo semantics của ngôn ngữ/runtime.
- Unlock một mutex và lần lock thành công tiếp theo có quan hệ đồng bộ theo semantics của mutex.
- Gửi message và nhận message có quan hệ nhân quả theo cơ chế truyền thông đã định.
- Barrier chỉ cho phép actor đi tiếp sau khi điều kiện tham gia đã được đáp ứng.

Nếu hai thao tác không có quan hệ happens-before, chúng có thể được quan sát theo nhiều thứ tự. Schedule test cần tạo đúng quan hệ cần kiểm tra và tránh giả định một thứ tự không được hệ thống bảo đảm.

### 2.3. Atomicity không đồng nghĩa với nhiều bước liên tiếp

Một biểu thức như `counter = counter + 1` thường gồm đọc, tính toán và ghi. Nếu không có atomic operation hoặc lock phù hợp, hai actor có thể cùng đọc một giá trị rồi ghi cùng kết quả, làm mất một lần tăng.

Tương tự, đoạn “kiểm tra tồn tại rồi tạo nếu chưa có” không tự động là atomic. Hai actor có thể cùng thấy chưa tồn tại và cùng tạo. Cần transaction, unique constraint, compare-and-set hoặc cơ chế đồng bộ phù hợp với invariant.

## 3. Xác định điểm đồng bộ trước khi viết test

Không nên chèn barrier tùy ý rồi hy vọng tạo ra lỗi. Trước tiên, mô tả invariant và các bước có thể phá vỡ nó.

Ví dụ invariant tồn kho:

- Số lượng tồn không âm.
- Một reservation ID chỉ được tạo một lần.
- Không có nhiều đơn được xác nhận hơn số lượng hàng có thể phân bổ.

Đường thực thi có thể gồm:

1. Đọc tồn kho.
2. Kiểm tra số lượng đủ.
3. Tạo reservation.
4. Giảm tồn kho.
5. Commit transaction.
6. Trả kết quả cho client.

Các điểm đồng bộ đáng quan tâm là sau bước đọc, trước bước ghi, ngay trước commit và sau commit nhưng trước khi response đến client. Mỗi điểm giúp kiểm tra một giả thuyết khác nhau.

### 3.1. Lập bảng actor và điểm dừng

| Actor | Điểm dừng | Mục đích |
|---|---|---|
| Request A | Sau khi đọc tồn kho | Giữ snapshot trước khi B đọc |
| Request B | Sau khi đọc tồn kho | Tạo tình huống cả hai cùng thấy giá trị cũ |
| Request A | Trước commit | Kiểm tra transaction/lock giữ invariant |
| Request B | Trước commit | Điều phối thứ tự commit và phát hiện lost update |
| Worker | Sau khi nhận message, trước ACK | Kiểm tra redelivery và idempotency |
| Leader cũ | Sau khi mất lease, trước write | Kiểm tra fencing khi process resume |

Mỗi điểm dừng cần có tên ổn định, ví dụ `after_read`, `before_commit`, `after_delivery`, `before_ack`. Tên điểm đồng bộ giúp log và trace dễ đọc hơn so với các sleep hoặc delay không có ý nghĩa.

### 3.2. Tránh kiểm soát quá sâu

Nếu điều phối từng instruction nhỏ, test trở nên mong manh, phụ thuộc implementation và khó duy trì. Chọn điểm đồng bộ ở ranh giới nghiệp vụ hoặc thao tác có thể quan sát. Khi implementation thay đổi nhưng invariant không đổi, schedule test vẫn nên còn ý nghĩa.

## 4. Các primitive để phối hợp actor

Nhiều ngôn ngữ và runtime cung cấp primitive đồng bộ. Tên API khác nhau, nhưng mục đích tương tự.

| Primitive | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| Barrier | Nhiều actor cùng chờ; chỉ đi tiếp khi đủ actor tới điểm | Buộc A và B đều đọc xong trước khi ghi |
| Latch/event | Một actor phát tín hiệu; actor khác chờ tín hiệu đó | Giữ worker đến khi test controller cho phép tiếp tục |
| Semaphore | Giới hạn số actor được vào vùng công việc | Kiểm tra concurrency limit và backpressure |
| Mutex/lock | Bảo vệ vùng critical section | Kiểm tra mutual exclusion và lock contention |
| Condition variable | Chờ một predicate thay đổi, thường kết hợp mutex | Điều phối theo trạng thái thay vì thời gian cố định |
| Channel/queue | Actor gửi/nhận message hoặc token đồng bộ | Kiểm tra thứ tự message và handoff |
| Future/promise | Một actor chờ kết quả do actor khác hoàn thành | Kiểm tra completion và cancellation |
| Test hook/scheduler hook | Runtime/test harness điều khiển điểm yield hoặc thứ tự task | Tái hiện interleaving theo lịch xác định |

Không nên dùng primitive chỉ vì quen thuộc. Barrier có thể gây deadlock nếu một actor không bao giờ tới; semaphore có thể che lỗi bằng cách giới hạn concurrency; mutex có thể khiến test không còn tạo được race cần kiểm tra. Primitive phải phục vụ giả thuyết của bài thử.

### 4.1. Barrier để tạo race có chủ đích

Barrier phù hợp khi cần bảo đảm nhiều actor đã đến cùng một điểm trước khi bất kỳ actor nào đi tiếp. Ví dụ, hai request cùng đọc tồn kho xong mới được phép kiểm tra và ghi.

Pseudocode:

```text
barrier = Barrier(parties=2)

function reserve(actor_id, quantity):
    stock = read_stock()
    signal(actor_id, "after_read", stock)
    barrier.wait(timeout=2 seconds)
    if stock >= quantity:
        write_stock(stock - quantity)
        create_reservation(actor_id, quantity)

run_parallel(
    reserve("A", 1),
    reserve("B", 1)
)
```

Đoạn mã minh họa một cách tạo điều kiện lost update; nó không phải cách triển khai reservation an toàn. Test phải dùng dataset cô lập và kiểm tra số reservation cùng tồn kho sau khi hai actor hoàn tất. Trong production, invariant cần được bảo vệ bằng transaction/locking hoặc atomic update phù hợp.

### 4.2. Latch/event để giữ actor tại một điểm

Latch/event cho phép controller quyết định lúc nào actor được tiếp tục. Ví dụ, worker nhận message rồi chờ một event `allow_ack`. Test controller có thể kiểm tra message đã được xử lý, khởi động worker thứ hai hoặc làm worker đầu crash trước khi phát event.

Pseudocode:

```text
received = Event()
allow_ack = Event()

function worker(message):
    result = apply(message)
    received.set()
    allow_ack.wait(timeout=3 seconds)
    acknowledge(message.id)

start(worker, test_message)
assert received.wait(timeout=2 seconds)
simulate_worker_restart()
allow_ack.set()
```

Test cần xác định `apply` có tác dụng phụ idempotent hay không. Nếu worker restart trước ACK, message có thể được giao lại. Kết quả cần chứng minh side effect không bị nhân đôi theo hợp đồng.

### 4.3. Semaphore để kiểm tra giới hạn concurrency

Semaphore có thể giới hạn số tác vụ cùng truy cập dependency. Test có thể giữ các permit để tạo trạng thái bão hòa, sau đó phát thêm request và xác minh backpressure, queue hoặc rejection behavior.

Kiểm tra cả số actor đang giữ permit, số actor chờ, timeout chờ và việc permit được trả lại khi actor lỗi/cancel. Một permit bị rò rỉ có thể làm hệ thống ngừng tiến triển dù không có deadlock rõ ràng.

### 4.4. Condition variable và predicate

Condition variable thường dùng cùng mutex để chờ predicate, chẳng hạn queue không rỗng hoặc trạng thái chuyển sang `READY`. Code cần kiểm tra predicate trong vòng lặp vì wakeup có thể là spurious hoặc trạng thái đã đổi trước khi actor lấy lại mutex.

Schedule test nên kiểm tra cả thứ tự signal/wakeup và điều kiện thật tại thời điểm actor tiếp tục. Không coi việc nhận notification là bằng chứng predicate vẫn đúng.

## 5. Vì sao sleep không phải công cụ đồng bộ đáng tin cậy?

Một cách viết test phổ biến là cho actor A ngủ 100 ms rồi cho B chạy. Cách này không đảm bảo B đã hoàn tất bước mong muốn. Trên máy nhanh, B có thể chạy xong sớm; trên máy bận, B có thể chưa được schedule. Thời gian sleep chỉ tạo một khoảng chờ, không tạo quan hệ happens-before.

Sleep còn có các vấn đề:

- Làm test chậm ngay cả khi điều kiện đã sẵn sàng.
- Flaky khi CPU, GC, I/O hoặc CI runner biến động.
- Không chứng minh actor đã đến đúng điểm cần kiểm tra.
- Che race thay vì tạo ra interleaving chính xác.
- Dễ dẫn đến tăng sleep duration để “sửa” test, làm suite chậm hơn mà không chắc chắn hơn.

Hãy chờ tín hiệu sự kiện có deadline, đợi barrier hoặc kiểm tra predicate có đồng bộ. Sleep chỉ phù hợp khi chính thời gian là biến thử nghiệm, ví dụ đo timeout hoặc expiration; không dùng sleep thay cho synchronization.

## 6. Tái hiện các lớp lỗi đồng thời

### 6.1. Lost update

Hai actor đọc cùng version rồi ghi dựa trên snapshot cũ. Schedule test giữ cả hai sau `read`, rồi giải phóng theo thứ tự. Oracle kiểm tra version cuối, số lần cập nhật và invariant.

### 6.2. Check-then-act / TOCTOU

Một actor kiểm tra điều kiện, nhưng trạng thái thay đổi trước khi actor thực hiện hành động. Ví dụ, kiểm tra lease còn hiệu lực rồi ghi sau khi quyền đã chuyển. Đặt điểm dừng giữa check và act, chuyển trạng thái ở actor khác, rồi cho actor đầu tiếp tục. Kết quả cần xác minh resource có từ chối hành động stale hay không.

### 6.3. Duplicate message processing

Worker thực hiện side effect rồi crash trước ACK. Message được giao lại cho worker khác. Điều phối worker dừng sau `apply` và trước `ack` để xác minh idempotency, deduplication hoặc transaction outbox/inbox.

### 6.4. Deadlock

Hai actor giữ lock theo thứ tự khác nhau: A giữ L1 chờ L2, B giữ L2 chờ L1. Schedule test có thể dùng barrier sau khi mỗi actor giữ lock đầu tiên, sau đó cho cả hai thử lấy lock thứ hai. Watchdog xác định test không tiến triển trong deadline.

### 6.5. Starvation và unfair scheduling

Một actor liên tục được ưu tiên hoặc giữ resource khiến actor khác không tiến triển. Test cần đo thời gian chờ, số lần được schedule và tiến độ theo actor, không chỉ throughput tổng.

### 6.6. Stale read và reorder

Một client đọc version cũ sau khi đã quan sát version mới, hoặc event đến sai thứ tự. Schedule test giữ response/message ở các điểm khác nhau, đảo thứ tự phát hành rồi kiểm tra monotonic reads, version check hoặc sequence handling.

### 6.7. Failover giữa thao tác

Leader cũ có thể bị pause sau khi kiểm tra lease nhưng trước khi ghi. Leader mới được bầu và ghi bằng epoch mới. Khi leader cũ resume, schedule test cho nó tiếp tục từ điểm cũ để xác minh fencing tại resource.

## 7. Thiết kế schedule như một kịch bản có thể đọc lại

Một schedule tốt là tài liệu thực thi: người khác có thể hiểu actor nào đã đến đâu, controller đang chờ điều kiện gì và tại sao một actor được giải phóng.

Ví dụ lịch kiểm tra lost update:

| Thứ tự | Actor A | Actor B | Controller |
|---:|---|---|---|
| 1 | Bắt đầu | Chờ bắt đầu | Khởi chạy A và B |
| 2 | Đọc version 7 | Đọc version 7 | Chờ cả hai báo `after_read` |
| 3 | Chờ barrier | Chờ barrier | Xác nhận hai snapshot bằng nhau |
| 4 | Được tiếp tục | Chờ | Giải phóng A |
| 5 | Ghi version mới | Chờ | Chờ A báo commit |
| 6 | Hoàn tất | Được tiếp tục | Giải phóng B |
| 7 | Kết thúc | Ghi dựa trên snapshot cũ | Thu kết quả và kiểm tra invariant |

Lịch này tạo một interleaving cụ thể. Một lịch khác có thể giải phóng B trước A. Nên lưu tên schedule và version của test hook để kết quả có thể được so sánh giữa các lần chạy.

### 7.1. Mô tả schedule bằng trạng thái

Có thể biểu diễn các gate bằng state machine:

```mermaid
stateDiagram-v2
    [*] --> WaitingForActors
    WaitingForActors --> BothRead: A và B báo after_read
    BothRead --> ReleaseA: Controller mở gate A
    ReleaseA --> AwaitACommit: A báo committed
    AwaitACommit --> ReleaseB: Controller mở gate B
    ReleaseB --> AwaitBothDone: A và B kết thúc
    AwaitBothDone --> AssertInvariant: Thu kết quả
    AssertInvariant --> [*]
```

Controller nên dùng event/condition và deadline. Nếu A không báo `after_read`, test phải thất bại với thông tin actor nào chưa tới, thay vì chờ vô hạn.

### 7.2. Schedule phải ghi cả điều kiện không xảy ra

Một bài test cần ghi những điều kiện không được phép xảy ra, ví dụ:

- B không được commit trước khi controller giải phóng B.
- Worker không được ACK trước khi side effect hoàn tất.
- Owner cũ không được ghi sau khi token mới đã được chấp nhận.
- Hai actor không được cùng giữ exclusive lock.
- Một operation ID không được tạo hai side effect.

Assertions âm này thường quan trọng hơn việc chỉ xác nhận tất cả actor đã chạy xong.

## 8. Ghi lại interleaving và replay lỗi

Khi test thất bại, cần đủ dữ liệu để tái hiện cùng thứ tự. Một bản ghi hữu ích gồm:

- Test/run ID và schedule ID/version.
- Actor ID, task ID, operation ID và correlation ID.
- Tên synchronization point và thời điểm actor tới/được giải phóng.
- Sequence hoặc logical clock của sự kiện.
- Lock/lease owner, version, epoch hoặc transaction ID liên quan.
- Quyết định scheduler/test controller.
- Random seed nếu có thành phần randomized.
- Kết quả assertion và trạng thái cuối của dữ liệu.

Không chỉ dựa vào timestamp wall clock để sắp xếp các sự kiện giữa thread/node. Đồng hồ có thể lệch; nhiều sự kiện có cùng timestamp độ phân giải. Dùng sequence per actor, logical event ID và quan hệ happens-before để dựng lại thứ tự nhân quả.

### 8.1. Deterministic replay

Deterministic replay cố gắng phát lại cùng các quyết định scheduling và input để tái hiện lỗi. Một hệ thống test có thể ghi lại điểm yield, thứ tự task được chọn, message delivery order và seed.

Replay chỉ ổn định nếu các nguồn nondeterminism quan trọng cũng được kiểm soát hoặc ghi lại, chẳng hạn:

- Random number generator và seed.
- Clock/time provider.
- Network message order và delay.
- Database result/version.
- External service response.
- Thread/task scheduling decisions.
- Retry, timeout và cancellation events.

Nếu external dependency thay đổi kết quả giữa hai lần chạy, cùng schedule vẫn có thể tạo kết quả khác. Khi đó cần stub có hợp đồng, record/replay traffic hoặc dataset snapshot phù hợp.

### 8.2. Randomized schedule kết hợp deterministic seed

Randomized scheduling giúp khám phá interleaving chưa được nghĩ tới. Ghi seed và scheduler decision để có thể phát lại một failure cụ thể. Một chiến lược hiệu quả là:

1. Chạy deterministic schedules cho các race đã biết.
2. Chạy randomized schedules trong một ngân sách thời gian riêng.
3. Khi phát hiện failure, lưu seed và trace.
4. Rút gọn trace thành lịch tối thiểu có thể tái hiện.
5. Chuyển lịch rút gọn thành regression test ổn định.

Không xem một test randomized “đã chạy 10.000 lần không lỗi” là bằng chứng mọi interleaving đều an toàn. Báo số lịch đã khám phá, thời lượng, seed và giới hạn coverage.

## 9. Điều phối lịch trong hệ thống nhiều process hoặc nhiều node

Barrier trong một process không điều phối được các process độc lập trên nhiều máy. Với hệ thống phân tán, cần một test controller hoặc coordination service gửi lệnh và thu acknowledgement tại các điểm instrumented.

Ví dụ các điểm kiểm soát:

- Trước khi gửi message.
- Sau khi broker nhận message nhưng trước khi consumer nhận.
- Sau khi consumer xử lý side effect nhưng trước ACK.
- Sau khi primary commit nhưng trước replication acknowledgement.
- Sau khi node mất lease nhưng trước write.
- Sau khi leader mới được promote nhưng trước routing update.

Mỗi actor phát event có run ID, actor ID và operation ID. Controller chờ đủ điều kiện rồi phát lệnh release, delay, duplicate hoặc drop theo profile thử nghiệm.

### 9.1. Không đặt test controller trên critical path production

Test hook nên được bật rõ ràng trong môi trường thử nghiệm hoặc qua cấu hình có phạm vi. Nếu hook có thể chặn request production, nó tạo thêm failure mode và rủi ro vận hành. Nên có:

- Feature flag chỉ bật trong test environment.
- Run ID bắt buộc để giới hạn actor chịu tác động.
- Deadline tự giải phóng gate nếu controller biến mất.
- Kill switch để mở tất cả gate và dừng thử nghiệm.
- Audit log cho mọi lệnh pause/release/drop/duplicate.
- Kiểm tra không còn gate bị giữ sau khi test kết thúc.

### 9.2. Network fault và schedule

Network fault injection có thể phối hợp với schedule: giữ message tại proxy, trì hoãn ACK, reorder message hoặc ngắt một chiều trong một khoảng. Cần ghi rõ tầng tiêm fault và điểm quan sát. “Message bị delay” có thể là delay ở producer, broker, network, proxy hoặc consumer; các vị trí khác nhau tạo semantics khác nhau.

Không dùng delay ngẫu nhiên không có seed khi cần tái hiện một interleaving chính xác. Có thể dùng profile delay định danh theo message ID hoặc actor ID.

## 10. Kiểm tra deadlock, livelock và starvation

Các lỗi tiến triển thường không làm dữ liệu sai ngay, nhưng có thể khiến dịch vụ không hoàn tất request hoặc giảm throughput theo thời gian.

### 10.1. Deadlock

Deadlock xảy ra khi các actor chờ lẫn nhau theo một chu trình phụ thuộc. Bốn điều kiện thường được dùng để phân tích gồm mutual exclusion, hold-and-wait, no preemption và circular wait. Schedule test có thể tạo thứ tự lấy lock có chủ đích để kiểm tra deadlock có xảy ra.

Bằng chứng nên gồm thread/task dump, lock owner/waiter, wait-for graph, thời gian không tiến triển và watchdog timeout. Khi test timeout, không chỉ ghi “test hung”; cần ghi actor nào đang chờ resource nào.

### 10.2. Livelock

Livelock xảy ra khi actor vẫn hoạt động và liên tục phản ứng nhưng không đạt tiến triển hữu ích. Ví dụ hai node liên tục nhường lock cho nhau rồi thử lại cùng lúc. Randomized backoff hoặc coordinator có thể phá vòng lặp. Test cần đo số lần retry, state transition và throughput hữu ích, không chỉ CPU activity.

### 10.3. Starvation

Starvation xảy ra khi một actor liên tục không được cấp resource hoặc không được scheduler cho tiến triển. Đo thời gian chờ theo actor, số lần được cấp permit/lock và mức chênh lệch giữa các actor. Throughput tổng cao không chứng minh mọi actor đều có tiến triển.

### 10.4. Watchdog và giới hạn chờ

Mọi barrier, latch, lock wait và controller gate cần timeout. Timeout phải đủ dài cho môi trường test nhưng hữu hạn. Khi timeout, báo actor, gate, trạng thái hiện tại và trace gần nhất. Sau đó giải phóng hoặc hủy actor theo quy trình cleanup để không làm rò thread/process.

## 11. Kiểm tra tính đúng đắn của kết quả đồng thời

Điều phối lịch tạo ra tình huống; oracle xác định tình huống đó có vi phạm hợp đồng hay không.

### 11.1. Invariant

Invariant là điều kiện phải luôn đúng, bất kể lịch thực thi. Ví dụ:

- Số dư không được âm.
- Một idempotency key chỉ tạo một giao dịch.
- Version của aggregate không được giảm.
- Một partition chỉ có một owner hợp lệ tại resource ghi.
- Mọi order đã xác nhận phải có trạng thái payment tương ứng theo hợp đồng.

Kiểm tra invariant sau mỗi bước quan trọng hoặc sau khi tất cả actor hoàn tất. Với lỗi transient, có thể cần xác định invariant phải đúng ngay lập tức hay chỉ sau khi hệ thống hội tụ.

### 11.2. Linearizability và history

Với một API concurrent, ghi lại history gồm invocation, response và operation ID. Linearizability yêu cầu mỗi operation có thể được xem như xảy ra tại một điểm nguyên tử nằm giữa lúc bắt đầu và kết thúc, đồng thời giữ thứ tự real-time giữa các operation không overlap.

Một test có thể thu history của các thao tác đọc/ghi rồi kiểm tra có tồn tại thứ tự tuần tự hợp lệ thỏa specification hay không. Đây là cách mạnh hơn so với chỉ so sánh giá trị cuối, vì một số lịch có thể tạo kết quả cuối đúng nhưng trả response trung gian không hợp lệ.

Không phải mọi hệ thống đều yêu cầu linearizability. Với eventual consistency, oracle phải kiểm tra hợp đồng eventual/bounded staleness, read-your-writes hoặc monotonic reads thay vì áp dụng tiêu chí mạnh hơn thiết kế.

### 11.3. Đối soát tác dụng phụ

Kiểm tra database row thôi có thể bỏ sót side effect ngoài database. Một operation có thể phát event, gửi email, trừ tồn kho hoặc gọi payment provider. Dùng operation ID/correlation ID để đối chiếu tất cả side effect thuộc cùng logical operation.

## 12. Tích hợp với reliability, soak test và failover

Schedule test có thể kiểm tra lỗi đồng thời ở quy mô nhỏ và tái hiện được; soak/stress test giúp tìm vấn đề dưới tải dài hạn. Hai cách bổ trợ nhau.

### 12.1. Controlled schedule và stress test

| Phương pháp | Mục tiêu | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Controlled schedule | Tạo một interleaving cụ thể | Tái hiện ổn định, dễ điều tra | Chỉ khám phá lịch được mô tả |
| Randomized schedule | Khám phá nhiều thứ tự chưa biết | Có thể tìm race khó dự đoán | Cần seed/trace để replay |
| Stress test | Tạo concurrency và tải cao | Tìm saturation và contention | Không bảo đảm kích hoạt đúng race |
| Soak test | Chạy lâu để tìm suy giảm tích lũy | Phát hiện leak, queue growth và starvation | Lỗi hiếm vẫn có thể không xuất hiện |
| Fault injection | Làm dependency/node/network suy giảm | Kiểm tra behavior khi có lỗi | Cần phối hợp với schedule để tái hiện timing |

### 12.2. Failover trong lúc thao tác đang chạy

Một lịch có thể giữ transaction sau khi primary commit nhưng trước khi client nhận response, sau đó kích hoạt failover. Khi client retry, hệ thống cần bảo đảm idempotency và xác định operation đã commit hay chưa.

Một lịch khác giữ leader cũ sau khi lease hết hạn, cho leader mới nhận quyền và ghi trước, rồi resume leader cũ. Oracle kiểm tra fencing token ngăn stale write và dữ liệu không phân nhánh.

### 12.3. Queue và duplicate delivery

Giữ worker sau side effect nhưng trước ACK, restart worker và cho message redeliver. Kiểm tra duplicate suppression, transaction boundary và queue offset. Đây là tình huống thường gặp khi consumer có at-least-once delivery.

### 12.4. SLI/SLO và bằng chứng

Schedule test không thay thế SLI/SLO. Nó cung cấp một điều kiện tái hiện để đo:

- Request success/error và latency khi interleaving xảy ra.
- Số lần retry, duplicate và operation unresolved.
- Lock wait, queue age, worker progress và dependency saturation.
- Thời gian failover và thời gian phục hồi sau schedule/fault.
- Data integrity, version, transaction marker và reconciliation result.

Ghi rõ schedule ID và fault profile trong telemetry để liên kết kết quả test với các metric reliability.

## 13. Ví dụ thực tế: hai request đặt chỗ cuối cùng

Một dịch vụ đặt chỗ còn một chỗ trống. Hai client A và B gửi request gần như đồng thời. Hệ thống hiện tại đọc số chỗ, kiểm tra `available > 0`, sau đó tạo reservation và giảm số chỗ.

### 13.1. Schedule tái hiện lỗi

| Bước | Request A | Request B | Controller |
|---:|---|---|---|
| 1 | Bắt đầu | Bắt đầu | Khởi chạy hai actor |
| 2 | Đọc `available = 1` | Đọc `available = 1` | Chờ cả hai tại `after_read` |
| 3 | Chờ | Chờ | Xác nhận hai snapshot giống nhau |
| 4 | Kiểm tra đủ chỗ | Chờ | Giải phóng A |
| 5 | Tạo reservation A | Chờ | Chờ A báo `before_commit` |
| 6 | Chờ commit | Kiểm tra đủ chỗ | Giải phóng B |
| 7 | Commit A | Tạo reservation B | Thu kết quả |
| 8 | Hoàn tất | Commit B | Kiểm tra invariant |

Nếu cả hai reservation được commit trong khi chỉ có một chỗ, test chứng minh check-then-act không được bảo vệ nguyên tử.

### 13.2. Kiểm tra bản sửa

Sau khi sửa bằng transaction/row lock hoặc atomic conditional update, chạy lại đúng schedule. Hệ thống có thể:

- Cho A commit, B đọc lại trạng thái mới và bị từ chối; hoặc
- Một actor bị chặn tại lock/transaction rồi tiếp tục sau khi trạng thái đã đổi.

Tiêu chí đạt là chỉ một reservation được xác nhận, số chỗ không âm, operation của actor thua cuộc có kết quả nghiệp vụ rõ ràng và không có side effect trùng.

### 13.3. Kiểm tra timeout và cleanup

Nếu actor A hoặc B không bao giờ tới barrier, test phải timeout và báo actor thiếu. Controller cần giải phóng gate hoặc hủy task, thu thread dump/trace và dọn reservation test. Không để một barrier bị treo làm các test sau không thể chạy.

## 14. Ví dụ: worker crash giữa xử lý và ACK

Một consumer nhận message `M-42`, ghi trạng thái đơn và phát một side effect, sau đó process crash trước khi ACK broker. Broker giao lại message cho consumer khác.

Schedule điều phối:

1. Worker A nhận `M-42`.
2. A thực hiện side effect và báo `after_effect`.
3. Controller giữ A trước `ack`.
4. Controller dừng A.
5. Broker redeliver `M-42` cho worker B.
6. B xử lý lại message.
7. Oracle đối chiếu operation ID và số side effect.

Nếu side effect bị tạo hai lần, hệ thống cần idempotency/deduplication hoặc transaction pattern phù hợp. Nếu message được ACK trước khi side effect bền vững, có thể mất công việc. Schedule giúp kiểm tra cả hai hướng lỗi bằng cách dừng worker tại những ranh giới khác nhau.

## 15. Quy trình xây dựng schedule test

1. **Nêu invariant:** xác định điều kiện dữ liệu hoặc tiến triển phải luôn đúng.
2. **Chọn lỗi cần tái hiện:** lost update, TOCTOU, deadlock, duplicate delivery, stale write hoặc race failover.
3. **Xác định actor và boundary:** liệt kê request, worker, coordinator, dependency và các bước có thể quan sát.
4. **Đặt synchronization point:** thêm test hook, barrier, latch, channel hoặc scheduler hook tại ranh giới có ý nghĩa.
5. **Viết lịch cụ thể:** định nghĩa thứ tự arrival, release, pause, message delivery và commit.
6. **Đặt deadline/watchdog:** mọi gate và actor wait phải có timeout hữu hạn.
7. **Chuẩn bị oracle:** operation ID, version, marker, invariant và nguồn dữ liệu đối chiếu.
8. **Chạy baseline:** xác minh schedule không fault vẫn hoàn tất và cleanup đúng.
9. **Chạy lịch gây lỗi:** lưu scheduler decision, trace, seed và trạng thái actor.
10. **Chạy lại sau sửa:** dùng cùng schedule để chứng minh regression đã được khắc phục.
11. **Mở rộng khám phá:** bổ sung randomized schedules/stress/soak khi cần và lưu seed cho failure.
12. **Dọn test state:** giải phóng barrier, lock, process, fault hook và dữ liệu thử; xác minh không còn actor mồ côi.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Định nghĩa invariant] --> B[Chọn concurrency failure]
    B --> C[Xác định actor và điểm đồng bộ]
    C --> D[Viết schedule và timeout]
    D --> E[Thiết lập oracle và trace]
    E --> F[Chạy baseline]
    F --> G[Điều phối interleaving gây lỗi]
    G --> H{Invariant và progress đạt?}
    H -->|Không| I[Lưu trace và tái hiện]
    H -->|Có| J[Chạy lịch bổ sung]
    I --> K[Sửa và replay regression]
    K --> L[Cleanup và báo cáo]
    J --> L
```

## 16. Những sai lầm thường gặp

- **Dùng sleep để đồng bộ:** thời gian chờ không chứng minh actor đã đến điểm cần thiết.
- **Không định nghĩa invariant:** test chỉ kiểm tra actor hoàn tất mà không biết kết quả có đúng không.
- **Đặt barrier sai ranh giới:** không tạo được interleaving có ý nghĩa hoặc khóa test vào implementation detail.
- **Barrier không có timeout:** một actor lỗi khiến toàn bộ suite treo.
- **Chỉ thử một thread/process:** bỏ sót coordination giữa nhiều instance.
- **Không lưu schedule/seed:** failure không thể replay và điều tra.
- **Dựa vào wall-clock timestamp để suy thứ tự:** clock skew và độ phân giải làm timeline sai.
- **Không kiểm tra side effect ngoài database:** duplicate email/payment/event có thể bị bỏ sót.
- **Coi singleflight/lock đã đúng chỉ vì test pass một lần:** cần điều phối race và kiểm tra owner/fencing.
- **Chỉ chạy randomized stress:** không có regression test ổn định cho lỗi đã biết.
- **Giữ test hook trong production path không có guardrail:** controller có thể chặn request thật.
- **Cleanup không chạy khi test timeout:** gate, process hoặc tài nguyên còn sót ảnh hưởng lần chạy sau.
- **Báo coverage quá mức:** một schedule cụ thể không chứng minh mọi interleaving đều an toàn.

## 17. Tiêu chí hoàn tất và báo cáo

Một schedule test có thể được xem xét lại cần ghi:

- Invariant và hợp đồng concurrency được kiểm tra.
- Actor, operation ID, task ID và môi trường chạy.
- Synchronization point và lý do chọn từng điểm.
- Schedule ID/version, thứ tự release và điều kiện chờ.
- Primitive sử dụng: barrier, latch, semaphore, channel, lock hoặc scheduler hook.
- Timeout/watchdog, cancellation behavior và cleanup.
- Trace/interleaving, seed, scheduler decisions và nguồn clock.
- Oracle: version, transaction marker, history, checksum hoặc business invariant.
- Kết quả baseline, lịch gây lỗi và replay sau sửa.
- Metric SLI/SLO: request success, latency, retry, queue, contention và recovery.
- Phạm vi chưa kiểm tra, nondeterminism còn lại và giới hạn coverage.

Không kết luận hệ thống an toàn với mọi lịch chỉ vì một schedule test pass. Hãy nêu chính xác interleaving nào đã được kiểm tra, primitive nào tạo thứ tự và oracle nào chứng minh kết quả. Khi một failure xuất hiện trong randomized test, lưu seed/trace, rút gọn lịch và chuyển thành regression test xác định. Nếu chỉ quan sát timeout mà không có actor state hoặc wait-for evidence, chưa đủ để kết luận deadlock.

Điều phối lịch thực thi biến các race khó tái hiện thành kịch bản có thể đọc, lặp và kiểm chứng. Khi đặt điểm đồng bộ đúng ranh giới, điều khiển thứ tự actor bằng primitive phù hợp, ghi lại interleaving và kiểm tra invariant bằng oracle, nhóm có thể tái hiện lỗi concurrency một cách có kiểm soát, chứng minh bản sửa và liên kết kết quả với SLI/SLO cùng mục tiêu reliability của hệ thống.
