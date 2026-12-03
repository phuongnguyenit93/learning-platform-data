# Sự kiện đồng bộ, barrier và chờ một nhóm hoàn tất

Trong hệ thống đồng thời, một tác vụ thường phải chờ một điều kiện trước khi tiếp tục: dữ liệu đã sẵn sàng, một thành phần đã khởi tạo xong, một nhóm worker đã xử lý xong công việc, hoặc tất cả tác vụ con đã kết thúc. Nếu chỉ dùng vòng lặp kiểm tra liên tục, chương trình có thể lãng phí CPU; nếu phát tín hiệu không đúng giao thức, tác vụ có thể chờ mãi hoặc tiếp tục khi điều kiện chưa thực sự đúng.

Runtime cung cấp nhiều cơ chế phối hợp như **event**, **condition variable**, **latch**, **barrier**, **join** và **wait-for-all**. Chúng có mục đích gần nhau nhưng ngữ nghĩa khác nhau: có cơ chế ghi nhớ trạng thái đã được báo, có cơ chế chỉ gửi thông báo, có cơ chế đếm số lần hoàn tất, và có cơ chế yêu cầu một nhóm cùng tới điểm đồng bộ.

Bài học thuộc chương **Đồng bộ hóa** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là hiểu hợp đồng của từng primitive, cách tránh mất tín hiệu và cách phối hợp nhiều đơn vị thực thi trong cùng một tiến trình hoặc một hệ thống.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự kiện đồng bộ và phân biệt trạng thái được lưu với thông báo nhất thời.
2. Phân biệt event, condition variable, semaphore, latch và barrier.
3. Mô tả cách chờ một điều kiện bằng predicate và vì sao phải kiểm tra lại predicate sau khi thức dậy.
4. Giải thích barrier theo phase, số participant và hành vi khi một participant không tới.
5. Phân biệt chờ một tác vụ, chờ một trong nhiều tác vụ và chờ tất cả tác vụ hoàn tất.
6. Phân tích memory visibility và quan hệ happens-before được thiết lập bởi primitive đồng bộ.
7. Thiết kế timeout, cancellation và xử lý lỗi để tránh chờ vô hạn.
8. Nhận diện deadlock, lost wakeup, spurious wakeup và barrier không đủ participant.
9. Chọn primitive phù hợp cho khởi tạo, producer-consumer, nhóm worker và pipeline.
10. Xây dựng kiểm thử cho các đường hoàn tất, lỗi, hủy và shutdown.

## 1. Vì sao cần primitive chờ và báo hiệu?

Một đơn vị thực thi không phải lúc nào cũng có thể tiếp tục ngay. Ví dụ:

- Consumer cần chờ producer đưa dữ liệu vào queue.
- Một luồng cần chờ worker khác khởi tạo xong cấu hình.
- Một nhóm worker cần cùng hoàn tất phase trước khi bắt đầu phase tiếp theo.
- Tác vụ cha cần chờ các tác vụ con trước khi trả kết quả.
- Thành phần shutdown cần chờ các borrower và callback đang chạy kết thúc.
- Một thao tác I/O bất đồng bộ cần đánh thức continuation khi kết quả sẵn sàng.

Có thể giải quyết bằng polling:

```text
while not condition_is_true():
    kiểm tra lại sau một khoảng thời gian
```

Nhưng polling có các hạn chế:
- Dùng CPU để kiểm tra dù điều kiện chưa thay đổi.
- Có độ trễ phụ thuộc chu kỳ polling.
- Nhiều tác vụ polling có thể tạo tải không cần thiết.
- Khoảng thời gian giữa kiểm tra và hành động vẫn có thể chứa race.
- Khó phối hợp chính xác khi cần chờ nhiều điều kiện.

Primitive đồng bộ cho phép tác vụ chuyển sang trạng thái chờ và được đánh thức khi có sự kiện hoặc điều kiện phù hợp. Scheduler có thể dùng CPU cho tác vụ khác trong lúc tác vụ đang chờ.

### 1.1. Mẫu cơ bản: wait và signal

Một mô hình khái niệm gồm hai vai trò:

- **Waiter:** kiểm tra điều kiện; nếu chưa thỏa thì chờ.
- **Signaler:** thay đổi trạng thái hoặc thông báo rằng điều kiện có thể đã thay đổi.

```mermaid
sequenceDiagram
    participant W as Waiter
    participant S as Trạng thái đồng bộ
    participant P as Signaler
    W->>S: Kiểm tra điều kiện
    S-->>W: Điều kiện chưa thỏa
    W->>S: Đăng ký chờ
    P->>S: Cập nhật trạng thái
    P->>S: Phát tín hiệu
    S-->>W: Đánh thức waiter
    W->>S: Kiểm tra lại điều kiện
    S-->>W: Điều kiện đã thỏa
    W->>W: Tiếp tục công việc
```

Điểm quan trọng là tín hiệu thường có nghĩa “hãy kiểm tra lại trạng thái”, không nhất thiết có nghĩa điều kiện nghiệp vụ chắc chắn vẫn đúng khi waiter chạy lại.

## 2. Sự kiện đồng bộ (event)

**Event** là primitive biểu diễn một trạng thái hoặc sự kiện mà một hay nhiều đơn vị thực thi có thể chờ. Một event API thường cung cấp thao tác tương đương với:
- Tạo event ở trạng thái chưa báo.
- Set/signal để báo sự kiện.
- Wait để chờ trạng thái đã báo.
- Reset để đưa event về trạng thái chưa báo, nếu loại event hỗ trợ reset.

Ngữ nghĩa cụ thể khác nhau giữa runtime và hệ điều hành. Cần đọc rõ event có lưu trạng thái hay chỉ phát thông báo, đánh thức một waiter hay nhiều waiter, và tín hiệu có bị gộp hay được đếm.

### 2.1. Event lưu trạng thái khác với notification nhất thời

Một **stateful event** giữ trạng thái đã được set. Nếu signal xảy ra trước khi waiter bắt đầu chờ, waiter sau đó vẫn có thể quan sát trạng thái đã báo. Đây là đặc điểm quan trọng giúp tránh mất tín hiệu trong một số giao thức.

Một **notification không lưu trạng thái** chỉ thông báo cho các waiter đang chờ tại thời điểm phát. Nếu không có waiter, notification có thể không được ghi nhớ. Condition variable thường có ngữ nghĩa notification như vậy; trạng thái điều kiện phải được lưu riêng trong predicate.

Không nên giả định mọi API có tên “event” đều có semantics giống nhau.

### 2.2. Manual-reset event

Trong mô hình manual-reset phổ biến:
- Event được set thì chuyển sang trạng thái signaled.
- Tất cả waiter hiện tại có thể được đánh thức.
- Waiter đến sau vẫn có thể đi qua khi event còn signaled.
- Event chỉ trở lại nonsignaled khi một thành phần gọi reset.

Phù hợp với tín hiệu dạng “điều kiện đã sẵn sàng” hoặc “hệ thống đã bắt đầu shutdown”, nơi nhiều bên cần quan sát cùng trạng thái.

```mermaid
flowchart TD
    A["Event: nonsignaled"] --> B["Set"]
    B --> C["Event: signaled"]
    C --> D["Đánh thức nhiều waiter"]
    C --> E["Waiter đến sau đi qua"]
    D --> F["Giữ trạng thái signaled"]
    E --> F
    F --> G["Reset"]
    G --> A
```

Nếu reset quá sớm, waiter chưa kịp quan sát có thể tiếp tục chờ. Vì vậy, quyền reset và thời điểm reset phải thuộc một giao thức sở hữu rõ ràng.

### 2.3. Auto-reset event

Trong mô hình auto-reset phổ biến:
- Set làm event signaled.
- Một waiter được đánh thức hoặc một lượt chờ được tiêu thụ.
- Sau khi waiter nhận tín hiệu, event tự trở lại nonsignaled.
- Nếu chưa có waiter, trạng thái signaled có thể được giữ cho một waiter đến sau.

Nhiều API auto-reset gộp nhiều lần set thành một trạng thái signaled thay vì đếm từng lần set. Do đó, auto-reset event không mặc nhiên tương đương counting semaphore hoặc hàng đợi thông điệp.

```mermaid
sequenceDiagram
    participant P as Producer
    participant E as Auto-reset event
    participant W1 as Waiter 1
    participant W2 as Waiter 2
    P->>E: Set
    E-->>W1: Đánh thức một waiter
    Note over E: Trở lại nonsignaled
    P->>E: Set lần nữa
    E-->>W2: Một waiter khác có thể nhận tín hiệu
```

Nếu producer phát nhiều tín hiệu trong khi event đã signaled, một số lần set có thể bị gộp. Nếu cần ghi nhận chính xác số lượng item hoặc số permit, nên dùng queue hoặc semaphore đếm.

### 2.4. Event dạng one-shot và reusable

Một event one-shot được dùng cho một mốc hoàn tất duy nhất, ví dụ “khởi tạo đã xong”. Event reusable có thể được reset và dùng lại cho phase khác. Reuse làm tăng rủi ro waiter cũ nhầm tín hiệu của phase mới hoặc reset nhầm thời điểm.

Có thể dùng generation/epoch number để phân biệt phase:
- Mỗi phase có một generation.
- Waiter chờ generation cụ thể.
- Signaler công bố generation mới.
- Waiter chỉ tiếp tục khi quan sát đúng generation.

Cách này đặc biệt hữu ích khi cùng một đối tượng đồng bộ được tái sử dụng nhiều lần.

## 3. Condition variable và predicate

**Condition variable** cho phép một tác vụ ngủ cho tới khi có thông báo rằng điều kiện có thể đã thay đổi. Bản thân condition variable thường không lưu điều kiện nghiệp vụ; điều kiện được biểu diễn bằng một hoặc nhiều biến trạng thái được bảo vệ bằng mutex hoặc giao thức đồng bộ tương đương.

Ví dụ queue có dữ liệu hay chưa là predicate; condition variable chỉ giúp waiter ngủ và được đánh thức khi producer thay đổi queue.

### 3.1. Chờ predicate trong vòng lặp

Mẫu chuẩn:

```text
lock(mutex)

while not predicate():
    wait(condition, mutex)

consume_or_update_state()

unlock(mutex)
```

Wait thường thực hiện hai việc theo một giao thức nguyên tử:
1. Đưa waiter vào trạng thái chờ.
2. Nhả mutex để signaler có thể cập nhật trạng thái.

Khi được đánh thức, waiter lấy lại mutex rồi kiểm tra predicate lần nữa. Cần dùng vòng lặp vì:
- Có thể có spurious wakeup.
- Một waiter khác có thể lấy tài nguyên trước.
- Một tín hiệu có thể chỉ báo trạng thái đã thay đổi, không bảo đảm predicate còn đúng.
- Nhiều waiter có thể cùng thức dậy nhưng chỉ một waiter có thể tiêu thụ phần tử.

### 3.2. Lost wakeup

Lost wakeup xảy ra khi waiter kiểm tra điều kiện là false, signaler thay đổi điều kiện và phát tín hiệu, rồi waiter mới bắt đầu chờ sau khi tín hiệu đã qua. Nếu giao thức không gắn việc kiểm tra predicate với việc đăng ký chờ một cách an toàn, waiter có thể ngủ mãi dù điều kiện đã đúng.

```mermaid
sequenceDiagram
    participant W as Waiter
    participant P as Producer
    participant Q as Queue
    W->>Q: Kiểm tra queue rỗng
    Q-->>W: Rỗng
    P->>Q: Thêm item
    P->>W: Signal trước khi waiter chờ
    W->>W: Bắt đầu wait
    Note over W: Có thể ngủ dù queue đã có item
```

Dùng mutex chung để bảo vệ predicate và thao tác wait theo hợp đồng condition variable giúp đóng cửa sổ race này. Chỉ gọi signal mà không phối hợp với trạng thái/predicate là chưa đủ.

### 3.3. Spurious wakeup

Một số condition variable cho phép waiter thức dậy dù không có signal tương ứng hoặc dù điều kiện nghiệp vụ chưa thỏa. Đây là lý do phải dùng while thay vì if.

Không nên xem wakeup là bằng chứng rằng item đã có trong queue, lock đã rảnh hoặc công việc đã hoàn tất. Chỉ predicate được kiểm tra dưới giao thức đồng bộ mới quyết định waiter có thể tiếp tục hay không.

### 3.4. Signal một waiter hay broadcast?

Tùy tình huống:
- Signal/notify-one thường đánh thức một waiter.
- Broadcast/notify-all đánh thức nhiều waiter để mỗi bên kiểm tra predicate.

Notify-one phù hợp khi một item mới chỉ cần một consumer. Notify-all phù hợp khi trạng thái thay đổi ảnh hưởng tới nhiều waiter, ví dụ shutdown hoặc một điều kiện toàn cục. Broadcast quá thường xuyên có thể tạo thundering herd: nhiều waiter thức dậy, tranh mutex rồi phần lớn lại ngủ.

### 3.5. Condition variable không phải queue

Nếu cần lưu từng sự kiện hoặc từng item, hãy dùng queue hoặc cấu trúc đếm. Condition variable chỉ là cơ chế phối hợp chờ; nó không tự lưu payload và không bảo đảm mỗi lần notify tương ứng một lần xử lý.

## 4. Semaphore và bộ đếm permit

**Semaphore** quản lý một bộ đếm permit. Wait/acquire giảm số permit nếu còn; nếu không còn, caller chờ. Signal/release tăng số permit và có thể đánh thức waiter.

Semaphore thường phù hợp khi cần giới hạn số hoạt động đồng thời hoặc đếm số đơn vị công việc/tài nguyên sẵn có.

### 4.1. Counting semaphore

Ví dụ một pool có tối đa N slot:
- Khởi tạo semaphore với N permit.
- Mỗi worker acquire trước khi dùng slot.
- Worker release khi trả slot.
- Nếu hết permit, worker chờ.

```mermaid
flowchart TD
    A["Semaphore: N permits"] --> B["Worker acquire"]
    B --> C{"Còn permit?"}
    C -->|Có| D["Giảm permit và dùng slot"]
    C -->|Không| E["Chờ"]
    D --> F["Hoàn tất, release"]
    F --> A
    E --> F
```

Counting semaphore giữ số lượng permit, khác với event boolean thường chỉ biểu diễn signaled/nonsignaled. Dù vậy, semaphore không tự xác định tài nguyên cụ thể nào được cấp; caller vẫn phải quản lý slot hoặc item tương ứng.

### 4.2. Binary semaphore và event

Binary semaphore giới hạn bộ đếm trong hai trạng thái logic, nhưng semantics về waiter và ownership có thể khác event hoặc mutex. Một số binary semaphore không có khái niệm owner; một tác vụ có thể release permit do tác vụ khác acquire. Mutex thường có quy tắc owner rõ hơn.

Chọn primitive theo hợp đồng cần có, không chỉ dựa vào việc cả hai đều có wait và signal.

## 5. Latch và countdown latch

**Latch** là primitive giữ một trạng thái hoặc bộ đếm cho tới khi một điều kiện hoàn tất. Một **countdown latch** thường bắt đầu với số đếm N; mỗi participant hoàn tất một bước thì giảm count; khi count về 0, mọi waiter được mở.

### 5.1. Chờ N hoạt động hoàn tất

Ví dụ một công việc được chia cho bốn worker. Tác vụ điều phối chờ tới khi cả bốn worker báo hoàn tất.

```mermaid
flowchart TD
    S["Countdown latch = 4"] --> A["Worker A hoàn tất: count 3"]
    A --> B["Worker B hoàn tất: count 2"]
    B --> C["Worker C hoàn tất: count 1"]
    C --> D["Worker D hoàn tất: count 0"]
    D --> E["Mở tất cả waiter"]
    E --> F["Coordinator tiếp tục"]
```

### 5.2. Latch thường là one-shot

Sau khi count về 0, latch thường ở trạng thái mở vĩnh viễn và không được reset để dùng lại. Nếu cần nhiều phase với cùng nhóm participant, barrier thường phù hợp hơn.

### 5.3. Latch không tự biết worker có thật sự thành công

Count down thường chỉ nói “participant đã tới mốc báo hoàn tất”. Nó không nhất thiết nói worker thành công. Nếu worker thất bại mà không count down, coordinator có thể chờ mãi; nếu worker count down dù lỗi, coordinator cần có kênh riêng để nhận lỗi.

Thiết kế nên xác định:
- Ai chịu trách nhiệm count down?
- Worker có count down trong mọi đường thoát không?
- Lỗi được ghi ở đâu?
- Coordinator phân biệt success, failure và cancellation thế nào?
- Nếu worker không bao giờ bắt đầu, ai điều chỉnh count hoặc abort latch?

## 6. Barrier và đồng bộ theo phase

**Barrier** là điểm đồng bộ mà một nhóm participant phải cùng tới trước khi các participant được phép tiếp tục sang phase kế tiếp. Khi participant tới barrier, nó chờ cho tới khi đủ số participant hoặc điều kiện hoàn tất được thỏa.

Barrier thường dùng trong:
- Tính toán chia thành nhiều phase.
- Mô phỏng theo bước thời gian.
- Xử lý ma trận hoặc dữ liệu phân vùng.
- Pipeline có ranh giới phase.
- Kiểm thử đồng bộ nhiều worker.
- Thuật toán song song cần mọi worker hoàn tất bước hiện tại trước bước kế tiếp.

### 6.1. Barrier một phase

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Worker C
    participant G as Barrier
    A->>G: Arrive
    Note over A: Chờ
    B->>G: Arrive
    Note over B: Chờ
    C->>G: Arrive
    G-->>A: Release
    G-->>B: Release
    G-->>C: Release
    Note over A,C: Cùng tiếp tục phase sau
```

Barrier không nhất thiết làm các participant chạy tiếp chính xác cùng một thời điểm vật lý. Nó chỉ bảo đảm không participant nào vượt qua mốc đồng bộ trước khi điều kiện barrier được thỏa; scheduler vẫn quyết định thứ tự thực thi sau đó.

### 6.2. Reusable barrier và phase number

Barrier có thể tái sử dụng cho nhiều vòng. Sau khi đủ participant, barrier hoàn tất phase hiện tại và chuyển sang phase kế tiếp.

```mermaid
flowchart TD
    A["Phase 0: participants làm việc"] --> B["Mọi participant arrive"]
    B --> C["Barrier release phase 0"]
    C --> D["Phase 1: participants làm việc"]
    D --> E["Mọi participant arrive"]
    E --> F["Barrier release phase 1"]
    F --> G["Phase 2..."]
```

Barrier reusable cần phân biệt participant thuộc phase nào. Một participant đến trễ từ phase trước không được tính nhầm vào phase mới. Runtime thường quản lý generation/phase internally; nếu tự xây, cần có generation counter hoặc giao thức tương đương.

### 6.3. Barrier action

Một số barrier cho phép chạy một hành động khi phase hoàn tất, trước khi các participant tiếp tục. Ví dụ:
- Tổng hợp kết quả cục bộ.
- Hoán đổi buffer hiện tại và buffer kế tiếp.
- Cập nhật tham số chung.
- Chuẩn bị dữ liệu cho phase mới.

Barrier action phải có hợp đồng rõ về thread thực thi, exception và quyền truy cập trạng thái. Nếu action thất bại, cần biết barrier chuyển sang trạng thái broken, tiếp tục hay báo lỗi cho tất cả participant.

### 6.4. Participant rời nhóm

Một barrier đếm cố định có thể bị kẹt nếu participant bị hủy hoặc kết thúc trước khi tới barrier. Các hệ thống có thể hỗ trợ:
- Drop participant để giảm số participant của phase sau.
- Abort/break barrier để đánh thức waiter và báo lỗi.
- Timeout để phá chờ vô hạn.
- Cancellation group để kết thúc cả nhóm.

Nếu một participant có thể bỏ qua barrier, mọi participant còn lại phải được thông báo về thay đổi membership hoặc barrier sẽ chờ một participant không bao giờ tới.

### 6.5. Barrier khác latch

| Tiêu chí | Countdown latch | Barrier |
| --- | --- | --- |
| Mục tiêu | Chờ một nhóm đạt mốc hoàn tất. | Đồng bộ nhóm qua một hoặc nhiều phase. |
| Bộ đếm | Thường đếm về 0. | Thường đếm participant tới trong từng phase. |
| Tái sử dụng | Thường one-shot. | Thường hỗ trợ nhiều phase. |
| Participant | Có thể là các công việc hoàn tất độc lập. | Thường là nhóm participant tiếp tục cùng vòng tính toán. |
| Khi một bên rời nhóm | Cần xử lý để count không kẹt. | Cần drop, resize hoặc break theo hợp đồng. |

## 7. Chờ một nhóm hoàn tất

Nhiều công việc cần chờ một nhóm task hoặc thread kết thúc trước khi tổng hợp kết quả, trả response hoặc giải phóng dữ liệu dùng chung.

Các cơ chế phổ biến:
- Join một thread.
- Await một task.
- Wait-all trên tập handle.
- Countdown latch.
- Task group hoặc structured concurrency scope.
- Future/promise hoặc completion object.

### 7.1. Join một đơn vị thực thi

Join thường chờ một thread hoặc task hoàn tất. Khi join trả về, caller có thể biết đơn vị đó đã kết thúc theo hợp đồng API. Cần đọc rõ join có truyền lỗi/kết quả hay chỉ báo kết thúc.

```text
start(worker)
do_other_work()
join(worker)
collect_worker_result()
```

Join một thread không tự join các thread khác mà worker đó đã tạo, trừ khi kiến trúc hoặc API quy định rõ.

### 7.2. Wait-all

Wait-all chờ mọi phần tử trong một tập hoàn tất hoặc đạt trạng thái đã định.

```text
tasks = start_all(work_items)
wait_all(tasks)

for each task in tasks:
    collect_result_or_error(task)
```

Wait-all cần xử lý trường hợp một task:
- Không bao giờ hoàn tất.
- Bị hủy.
- Thất bại.
- Chờ một task khác đang chờ parent.
- Giữ tài nguyên mà parent định giải phóng.

Chỉ chờ mọi task mà không có timeout hoặc cancellation policy có thể khiến hệ thống kẹt vô hạn.

### 7.3. Wait-any

Wait-any trả về khi ít nhất một phần tử hoàn tất hoặc một điều kiện trong tập được thỏa. Nó phù hợp khi:
- Chọn phản hồi đầu tiên.
- Chờ một trong nhiều nguồn dữ liệu.
- Đua nhiều phương án có thể thay thế.
- Xử lý sự kiện từ nhiều handle.

Sau khi một task hoàn tất, các task còn lại vẫn có thể đang chạy. Caller cần quyết định có hủy chúng, chờ chúng hay tiếp tục sử dụng kết quả về sau.

### 7.4. Future và promise

**Promise** đại diện cho bên sẽ hoàn thành và công bố kết quả; **future** là handle cho bên khác quan sát kết quả đó. Future có thể cho phép:
- Chờ hoàn tất.
- Lấy kết quả.
- Nhận lỗi.
- Đăng ký continuation.
- Kết hợp nhiều future theo all/any.

Tên gọi và semantics khác nhau giữa runtime. Future có thể chỉ đại diện một kết quả; nó không nhất thiết là một thread hay một task đang chạy.

### 7.5. Task group và structured concurrency

Task group gom các task con vào một phạm vi sở hữu chung. Khi phạm vi kết thúc, parent thường phải chờ task con hoàn tất hoặc hủy chúng theo chính sách. Điều này giúp tránh task con chạy vượt lifetime của dữ liệu mà parent sở hữu.

Một hợp đồng task group nên xác định:
- Task con có được phép sống lâu hơn parent không?
- Lỗi của một task có hủy các task còn lại không?
- Parent bị hủy thì child được xử lý thế nào?
- Có giới hạn số task và thời gian chờ không?
- Kết quả được tổng hợp theo thứ tự nào?

## 8. Chờ tất cả khác với barrier

Cả wait-all và barrier đều có thể khiến một bên chờ nhiều bên khác, nhưng mục đích khác nhau.

- **Wait-all:** một coordinator chờ một tập công việc độc lập hoàn tất; các task thường không cần đồng bộ tại nhiều phase.
- **Barrier:** nhiều participant cùng dừng tại ranh giới phase; sau khi đủ nhóm, mọi participant có thể tiếp tục phase kế tiếp.

Ví dụ:
- Gửi 10 request độc lập rồi đợi cả 10 response: wait-all.
- 10 worker cùng tính một vòng mô phỏng, cần tổng hợp trạng thái sau mỗi vòng rồi mới tính vòng tiếp: barrier.
- Tạo 5 worker và chờ tất cả khởi tạo xong một lần: countdown latch hoặc wait-all.
- Nhiều worker lặp lại nhiều phase với cùng ranh giới đồng bộ: reusable barrier.

| Tình huống | Primitive thường phù hợp |
| --- | --- |
| Chờ một thread kết thúc | Join. |
| Chờ một task trả kết quả | Future/task await. |
| Chờ tất cả task độc lập | Wait-all hoặc task group. |
| Chỉ cần một task đầu tiên hoàn tất | Wait-any / select. |
| Đếm N worker hoàn tất một lần | Countdown latch. |
| N worker cùng đồng bộ qua nhiều phase | Barrier. |
| Chờ predicate trên trạng thái có thể đổi | Condition variable. |
| Chờ một tín hiệu trạng thái được lưu | Event. |
| Giới hạn N quyền sử dụng tài nguyên | Counting semaphore. |

## 9. Memory visibility và thứ tự đồng bộ

Primitive đồng bộ không chỉ đánh thức tác vụ. Nhiều primitive còn thiết lập quan hệ bộ nhớ để một tác vụ quan sát dữ liệu mà tác vụ khác đã công bố.

Ví dụ worker ghi kết quả rồi báo hoàn tất; coordinator chờ event/latch/future rồi đọc kết quả. Nếu primitive có semantics đồng bộ phù hợp, các ghi trước khi công bố có thể được bảo đảm hiển thị cho bên đọc sau khi wait hoàn tất.

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Primitive đồng bộ
    participant C as Coordinator
    W->>W: Ghi kết quả
    W->>S: Signal / complete (release)
    C->>S: Wait (acquire)
    S-->>C: Wait hoàn tất
    C->>C: Đọc kết quả đã công bố
```

Cần phân biệt:
- Một API chỉ gửi notification có thể không tự bảo vệ dữ liệu dùng chung nếu không có memory-order contract.
- Mutex, event, latch, future hoặc barrier có thể có semantics visibility cụ thể.
- Cần dùng đúng cặp thao tác signal/wait hoặc release/acquire mà API quy định.
- Không nên dựa vào timing hoặc việc “wait đã trả về” nếu hợp đồng primitive không thiết lập quan hệ cần thiết.

## 10. Timeout, cancellation và lỗi participant

Chờ vô hạn có thể làm một hệ thống mất khả năng tiến triển. Primitive chờ thường cần được dùng cùng timeout, cancellation hoặc cơ chế phá chờ.

### 10.1. Timeout

Timeout giới hạn thời gian chờ. Khi hết hạn, waiter cần xử lý kết quả timeout theo hợp đồng:
- Thử lại.
- Hủy nhóm công việc.
- Báo lỗi cho caller.
- Chuyển sang fallback.
- Ghi nhận trạng thái chưa xác định và tiếp tục phục hồi.

Timeout không chứng minh công việc phía bên kia đã thất bại. Task có thể hoàn tất ngay sau timeout hoặc tác động bên ngoài đã xảy ra nhưng phản hồi tới trễ.

### 10.2. Cancellation

Cancellation thường bắt đầu bằng một yêu cầu hủy. Tác vụ có thể cần tới điểm an toàn để quan sát yêu cầu và cleanup. Do đó, cần phân biệt:
- Cancel requested.
- Cancellation observed.
- Task stopped.
- Resources released.

Không được thu hồi buffer hoặc đóng tài nguyên mà task còn đang dùng chỉ vì đã gửi tín hiệu cancel.

### 10.3. Participant thất bại trước barrier

Nếu barrier yêu cầu 4 participant nhưng một worker gặp lỗi trước khi arrive, ba worker còn lại có thể chờ mãi. Cần một chính sách:
- Break barrier và đánh thức mọi waiter.
- Giảm participant count nếu có thể chứng minh worker đã rời nhóm.
- Hủy cả phase.
- Retry worker và xác định generation của phase.
- Báo lỗi cho coordinator.

Không được tự giảm count chỉ vì timeout nếu participant cũ vẫn có thể quay lại và arrive muộn; điều đó có thể làm sai số participant hoặc trộn phase.

### 10.4. Failure propagation trong nhóm task

Một task group nên quy định lỗi của child ảnh hưởng parent và sibling thế nào. Các lựa chọn:
- Chờ mọi child rồi tổng hợp tất cả lỗi.
- Lỗi đầu tiên kích hoạt cancellation cho sibling.
- Cho phép một số child thất bại nếu kết quả còn lại đủ.
- Retry child theo giới hạn.
- Trả kết quả partial với trạng thái rõ.

Chính sách phải nhất quán với side effect. Nếu child đã gửi yêu cầu ra ngoài trước khi bị hủy, việc retry có thể lặp tác động nếu thiếu idempotency.

## 11. Deadlock và các lỗi chờ thường gặp

### 11.1. Wait cycle

Deadlock có thể xảy ra khi các đơn vị chờ nhau theo vòng:
- Task A chờ task B.
- Task B chờ task C.
- Task C chờ A.

Hoặc parent giữ tài nguyên rồi chờ child, trong khi child cần chính tài nguyên parent đang giữ.

```mermaid
flowchart LR
    A["Parent giữ lock L"] -->|"chờ child"| C["Child task"]
    C -->|"cần lock L"| L["Lock L"]
    L --> A
```

Cách giảm rủi ro:
- Không giữ lock khi join/await task nếu child cần lock đó.
- Tránh chờ đồng bộ trên cùng event loop thread.
- Thiết lập thứ tự chờ và thứ tự khóa.
- Dùng timeout có phục hồi.
- Phân tích dependency graph giữa task.

### 11.2. Wait on same single-thread executor

Nếu một task chạy trên executor chỉ có một worker, rồi task đó gửi child task vào cùng executor và chờ child hoàn tất, child không có worker để chạy. Parent giữ worker trong lúc chờ child.

Đây là một dạng starvation/deadlock do cấu hình executor và cách chờ. Có thể tránh bằng async continuation, executor phù hợp, không chờ đồng bộ trên cùng pool hoặc dành đủ năng lực thực thi theo thiết kế.

### 11.3. Lost wakeup

Waiter kiểm tra predicate ngoài giao thức khóa, signaler cập nhật và signal trước khi waiter thực sự chờ. Nếu tín hiệu không được lưu, waiter có thể ngủ mãi.

### 11.4. Barrier mismatch

Các participant không cùng gọi barrier theo phase hoặc số lượng participant không đúng. Một số có thể đi tới barrier lần thứ hai trong khi participant khác còn ở phase trước, gây chờ sai thế hệ.

### 11.5. Thundering herd

Broadcast đánh thức quá nhiều waiter cùng lúc. Họ tranh mutex hoặc tài nguyên rồi phần lớn quay lại chờ. Điều này gây tải CPU và latency tăng dù chỉ một phần nhỏ có thể tiến triển.

## 12. Chờ trong event loop và môi trường bất đồng bộ

Trong event loop, thay vì block thread để chờ, task có thể đăng ký continuation rồi trả quyền cho loop. Khi event hoàn tất, continuation được đưa vào queue runnable.

```mermaid
sequenceDiagram
    participant T as Task
    participant L as Event loop
    participant E as I/O / timer
    T->>L: Đăng ký chờ event
    L->>E: Bắt đầu thao tác bất đồng bộ
    L-->>T: Suspend task, trả worker
    Note over L: Xử lý callback khác
    E-->>L: Event hoàn tất
    L->>T: Đưa continuation vào queue
    T->>T: Tiếp tục sau await
```

Một async wait không nhất thiết tạo kernel thread mới. Nó có thể lưu continuation/task state rồi cho worker làm việc khác. Ngược lại, gọi blocking wait trên event loop thread có thể làm toàn bộ loop dừng xử lý callback.

Cần phân biệt:
- **Blocking wait:** thread hiện tại không tiếp tục cho tới khi điều kiện hoàn tất.
- **Async wait:** task được suspend; worker có thể xử lý công việc khác.
- **Busy wait:** tiếp tục chạy và kiểm tra điều kiện liên tục.
- **Yield:** nhường quyền điều phối nhưng không nhất thiết chờ một điều kiện cụ thể.

## 13. Chọn primitive theo hợp đồng

Trước khi chọn primitive, hãy mô tả rõ điều cần bảo đảm.

1. Có cần ghi nhớ tín hiệu nếu nó xảy ra trước khi waiter tới không?
2. Cần đánh thức một waiter hay tất cả waiter?
3. Có cần đếm từng lần signal/permit không?
4. Có một predicate phức hợp trên nhiều biến không?
5. Có một nhóm participant cố định hay membership thay đổi?
6. Chỉ chờ một lần hay nhiều phase?
7. Cần kết quả và lỗi của từng task không?
8. Điều gì xảy ra khi timeout, cancellation hoặc participant thất bại?
9. Primitive có thiết lập memory visibility theo yêu cầu không?
10. Có thể chờ bất đồng bộ mà không block worker không?

### 13.1. Bảng lựa chọn nhanh

| Nhu cầu | Primitive nên cân nhắc | Điểm cần xác nhận |
| --- | --- | --- |
| Báo trạng thái sẵn sàng cho nhiều waiter | Manual-reset event hoặc trạng thái + condition | Ai reset và khi nào? |
| Báo một waiter nhận một lượt tín hiệu | Auto-reset event | Signal có bị gộp không? |
| Chờ điều kiện trên cấu trúc mutable | Condition variable + mutex | Predicate được bảo vệ thế nào? |
| Giới hạn số slot | Counting semaphore | Permit có cân bằng acquire/release không? |
| Chờ N công việc hoàn tất một lần | Countdown latch / wait-all | Mọi đường lỗi có báo hoàn tất không? |
| Đồng bộ nhóm qua nhiều vòng | Barrier | Participant count và phase được quản lý ra sao? |
| Chờ một thread | Join | Kết quả/lỗi được lấy ở đâu? |
| Chờ task và lấy kết quả | Future / task await | Cancellation và exception semantics? |
| Chờ task con trong phạm vi | Task group / structured concurrency | Child có thể vượt lifetime parent không? |
| Chờ event bất đồng bộ | Event loop / async wait | Có tránh blocking loop không? |

## 14. Ví dụ tổng hợp: nhóm worker xử lý dữ liệu theo phase

Giả sử một tác vụ lớn được chia cho bốn worker. Mỗi worker xử lý một phân vùng. Sau khi mọi worker hoàn tất phase hiện tại, coordinator tổng hợp kết quả và phát lệnh bắt đầu phase tiếp theo.

### 14.1. Dùng barrier cho nhiều phase

```text
create barrier(participants = 4)

for each phase:
    worker computes its partition
    worker arrives at barrier
    wait until all four participants arrive
    continue with next phase
```

Barrier phù hợp vì cùng một nhóm cần đồng bộ tại nhiều phase. Nếu một worker thất bại, coordinator phải break/cancel phase thay vì để ba worker còn lại chờ vô hạn.

### 14.2. Dùng latch cho khởi tạo một lần

Trước khi bắt đầu, mỗi worker cần nạp cấu hình và chuẩn bị buffer. Coordinator có thể dùng countdown latch ban đầu bằng 4. Mỗi worker báo hoàn tất khởi tạo; khi count về 0, coordinator bắt đầu phase đầu tiên.

### 14.3. Dùng wait-all cho các công việc độc lập

Nếu bốn worker chỉ xử lý bốn phân vùng độc lập rồi trả kết quả cuối, không có phase đồng bộ giữa chừng, coordinator có thể chờ tất cả future/task hoàn tất. Sau đó tổng hợp kết quả hoặc xử lý lỗi từng task.

### 14.4. Bảng phân biệt

| Giai đoạn | Primitive | Lý do |
| --- | --- | --- |
| Chờ worker khởi tạo xong một lần | Countdown latch hoặc wait-all | Một mốc hoàn tất. |
| Đồng bộ sau mỗi vòng tính | Barrier | Cùng nhóm qua nhiều phase. |
| Thu kết quả cuối của từng worker | Future/task group | Cần kết quả và lỗi từng task. |
| Báo shutdown bắt đầu cho nhiều worker | Manual-reset event hoặc cancellation token | Nhiều bên cần quan sát cùng trạng thái dừng. |
| Chờ queue có item | Condition variable hoặc event phù hợp | Predicate là queue không rỗng. |

## 15. Kiểm thử và quan sát

Primitive đồng bộ cần được kiểm thử cả khi mọi việc diễn ra bình thường lẫn khi một participant bị chậm hoặc thất bại.

### 15.1. Các tình huống cần kiểm thử

- Signal xảy ra trước khi waiter bắt đầu wait.
- Nhiều waiter cùng chờ một event.
- Event bị reset trước hoặc sau khi waiter thức dậy.
- Condition variable thức dậy nhưng predicate vẫn false.
- Producer phát tín hiệu sát thời điểm waiter chuyển sang chờ.
- Một latch participant thất bại trước khi count down.
- Một barrier participant bị hủy hoặc timeout.
- Barrier được tái sử dụng qua nhiều generation.
- Wait-all có một task không bao giờ hoàn tất.
- Wait-any trả về khi một task xong nhưng các task còn lại vẫn chạy.
- Parent bị hủy khi child đang dùng dữ liệu của parent.
- Event loop bị gọi blocking wait.
- Cleanup bắt đầu trong khi callback hoặc worker vẫn đang chạy.

### 15.2. Công cụ và số liệu

Có thể theo dõi:
- Số waiter đang chờ trên mỗi primitive.
- Thời gian chờ trung bình và phân vị cao.
- Số timeout, cancellation và broken barrier.
- Số participant đã arrive theo từng generation.
- Số task hoàn tất, thất bại và còn pending.
- Queue depth và tuổi task lâu nhất.
- Thời gian từ signal tới khi waiter thực sự chạy.
- Số lần broadcast và số waiter thức dậy nhưng predicate vẫn false.
- Thread/task ID và trace/span liên quan.

Tên chỉ số và khả năng thu thập tùy runtime. Không nên chỉ log “signal đã gọi”; cần quan sát waiter có thức dậy, predicate có đúng và công việc có thật sự hoàn tất hay không.

### 15.3. Kiểm thử có điều khiển lịch chạy

Để kiểm tra lost wakeup hoặc barrier mismatch, có thể dùng barrier phụ, latch hoặc hook kiểm thử để điều khiển thứ tự:
1. Dừng waiter sau khi kiểm tra predicate.
2. Cho signaler thay đổi trạng thái.
3. Tiếp tục waiter và xác minh giao thức không bỏ lỡ trạng thái.
4. Lặp lại với signal trước wait, signal trong lúc wait và nhiều waiter.
5. Chèn lỗi/cancellation tại từng điểm chuyển phase.

Không nên dùng sleep cố định làm công cụ điều khiển chính vì timing phụ thuộc máy và tải.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Signal luôn được lưu cho waiter tương lai." | Chỉ primitive có semantics lưu trạng thái mới bảo đảm điều đó; notification của condition variable có thể bị mất nếu không có predicate. |
| "Một lần signal tương ứng đúng một lần xử lý." | Event có thể gộp tín hiệu; semaphore hoặc queue phù hợp hơn nếu cần đếm/lưu từng item. |
| "Wait trả về nghĩa là predicate chắc chắn đúng." | Phải kiểm tra lại predicate; có thể spurious wakeup hoặc waiter khác đã tiêu thụ tài nguyên. |
| "Condition variable tự giữ trạng thái điều kiện." | Predicate nằm trong dữ liệu được bảo vệ; condition variable chỉ phối hợp chờ và đánh thức. |
| "Barrier làm mọi worker chạy tiếp cùng một thời điểm." | Barrier chỉ chặn vượt phase sớm; scheduler vẫn quyết định thời điểm chạy thực tế. |
| "Latch và barrier giống nhau." | Latch thường chờ một mốc đếm về 0; barrier đồng bộ một nhóm qua phase và thường có thể tái sử dụng. |
| "Wait-all và barrier là một." | Wait-all chờ tập task hoàn tất; barrier tạo rendezvous giữa các participant trước phase tiếp. |
| "Cancel task là task đã dừng." | Cancellation request có thể cần thời gian để task quan sát và cleanup. |
| "Wait-any hoàn tất thì các task khác tự dừng." | Các task còn lại có thể vẫn chạy; caller phải chọn cancel, drain hoặc tiếp tục theo dõi. |
| "Barrier timeout chỉ ảnh hưởng participant timeout." | Barrier có thể cần chuyển sang broken/aborted để giải phóng tất cả waiter. |
| "Dùng async wait luôn tạo thread mới." | Async wait thường suspend task và trả worker; không nhất thiết tạo thread. |
| "Có thể join child ngay trên worker duy nhất." | Parent có thể chiếm worker khiến child không bao giờ được chạy. |

## 17. Bài tập tự kiểm tra

### Bài 1. Event và notification

Một producer set event trước khi consumer bắt đầu wait.

- Consumer có thể quan sát tín hiệu sau đó trong mô hình stateful event không?
- Điều gì khác nếu dùng notification không lưu trạng thái?
- Nếu cần ghi nhận 5 item riêng biệt, nên chọn event hay queue/semaphore?

**Gợi ý:** Stateful event có thể giữ trạng thái signaled; notification nhất thời có thể không lưu. Event boolean có thể gộp nhiều signal; queue hoặc semaphore đếm phù hợp hơn khi cần bảo toàn số lượng.

### Bài 2. Condition variable

Một waiter dùng if để kiểm tra queue rỗng rồi wait.

- Vì sao cần while?
- Spurious wakeup là gì?
- Predicate và condition variable được bảo vệ thế nào?

**Gợi ý:** Waiter phải kiểm tra lại predicate sau khi thức dậy; dùng mutex chung để bảo vệ trạng thái và thao tác wait theo giao thức atomic release-and-wait.

### Bài 3. Latch hay barrier?

Bốn worker cần báo khởi tạo xong một lần, sau đó cùng chạy 20 vòng tính toán và đồng bộ sau mỗi vòng.

- Primitive nào phù hợp cho bước khởi tạo?
- Primitive nào phù hợp cho 20 vòng?
- Nếu một worker thất bại ở vòng thứ 7 thì sao?

**Gợi ý:** Countdown latch cho khởi tạo một lần; reusable barrier cho các vòng. Cần break/cancel phase và đánh thức worker còn chờ nếu một participant thất bại.

### Bài 4. Wait-all và wait-any

Một hệ thống gửi request tới ba replica và cần phản hồi đầu tiên hợp lệ.

- Wait-all hay wait-any phù hợp?
- Sau khi nhận kết quả đầu tiên, hai request còn lại xử lý thế nào?
- Có cần idempotency hoặc cancellation không?

**Gợi ý:** Wait-any/select phù hợp. Các request còn lại có thể cancel hoặc drain; nếu chúng tạo side effect, cần idempotency và chính sách xử lý kết quả đến muộn.

### Bài 5. Barrier mismatch

Barrier được tạo với 5 participant nhưng một worker trả về sớm khi gặp lỗi.

- Bốn worker còn lại có thể gặp điều gì?
- Cần báo lỗi cho barrier ra sao?
- Vì sao không thể tự giảm count tùy tiện?

**Gợi ý:** Bốn worker có thể chờ vô hạn. Cần abort/break hoặc drop participant theo API và generation; worker cũ có thể tới muộn nên giảm count không đúng có thể làm lẫn phase.

### Bài 6. Deadlock trên executor đơn luồng

Một task đang chạy trên executor một worker, tạo child task vào cùng executor rồi chờ child hoàn tất.

- Vì sao child không chạy?
- Đây là vấn đề ở scheduler hay primitive wait?
- Đề xuất cách sửa.

**Gợi ý:** Parent chiếm worker duy nhất khi chờ; child nằm trong queue. Dùng async continuation, không block worker hoặc dùng executor có năng lực phù hợp.

### Bài 7. Visibility sau completion

Worker ghi kết quả rồi báo latch hoàn tất; coordinator chờ latch rồi đọc kết quả.

- Cần biết điều gì về memory semantics của latch?
- Vì sao chỉ dựa vào timing không đủ?
- Làm sao xác minh hợp đồng này?

**Gợi ý:** Latch cần thiết lập quan hệ đồng bộ/visibility giữa thao tác trước count down và thao tác sau await theo API. Kiểm tra memory model/API contract và dùng đúng primitive.

### Bài 8. Shutdown nhiều worker

Một service phát event shutdown, chờ worker hoàn tất rồi đóng queue và buffer dùng chung.

- Event nên có semantics nào nếu nhiều worker cần quan sát?
- Wait-all/join cần được kết hợp với cancellation ra sao?
- Khi nào có thể đóng buffer?

**Gợi ý:** Manual-reset hoặc cancellation state được lưu có thể phù hợp để nhiều worker quan sát. Ngừng nhận việc, signal shutdown, cancel/drain, join/await mọi worker rồi mới đóng queue/buffer khi không còn borrower.

## Ghi nhớ

- Primitive đồng bộ giúp tác vụ chờ điều kiện hoặc phối hợp tại một mốc; **signal không phải lúc nào cũng được lưu**, nên cần biết chính xác semantics.
- Event có thể là manual-reset hoặc auto-reset; một event boolean không nhất thiết đếm từng lần signal.
- Condition variable phối hợp chờ; predicate mới là trạng thái nghiệp vụ và phải được kiểm tra lại trong vòng lặp dưới giao thức khóa.
- Semaphore đếm permit; countdown latch chờ một mốc hoàn tất; barrier đồng bộ nhóm qua một hoặc nhiều phase.
- Join, wait-all, wait-any, future và task group phục vụ các kiểu chờ kết quả/hoàn tất khác nhau.
- Barrier không bảo đảm mọi participant chạy tiếp đồng thời; nó chỉ bảo đảm không ai vượt qua phase trước khi đủ điều kiện.
- Timeout, cancellation, participant failure và shutdown phải có chính sách phá chờ và giải phóng tài nguyên.
- Primitive đồng bộ có thể thiết lập memory visibility; cần dựa vào hợp đồng memory model thay vì timing.
- Tránh giữ lock khi join/await task có thể cần chính lock đó; tránh blocking wait trên event loop hoặc executor hạn chế.
- Kiểm thử signal-before-wait, lost wakeup, spurious wakeup, barrier mismatch, cancellation và task không hoàn tất.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
