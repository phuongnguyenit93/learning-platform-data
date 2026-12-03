# Bộ định thời một lần, định kỳ và điều kiện kích hoạt

Runtime cần bộ định thời để đánh thức công việc vào một thời điểm hoặc sau một khoảng thời gian, lặp lại một nhịp, hoặc kiểm tra lại một điều kiện sau khi chờ. Timeout của request, lịch flush buffer, heartbeat, retry sau lỗi, idle timeout và watchdog đều dựa trên những dạng timer khác nhau.

**One-shot timer** phát sinh một lần khi tới hạn. **Periodic timer** phát sinh theo chu kỳ. **Condition-triggered timer** gắn thời gian với một điều kiện: khi timer tới hạn, runtime đánh giá lại predicate hoặc kích hoạt hành động nếu điều kiện vẫn còn phù hợp. Ba dạng này không chỉ khác nhau ở tần suất; chúng còn khác về clock, cách xử lý tick bị lỡ, khả năng reset, cancellation và ý nghĩa khi handler chạy chậm.

Bài học thuộc chương **Thời gian và bộ định thời** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là hiểu timer như một cơ chế lập lịch công việc theo thời gian, không nhầm thời điểm hết hạn với thời điểm callback thực sự được chạy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của timer trong runtime và phân biệt timer với clock, sleep và event.
2. Phân biệt one-shot timer, periodic timer và timer gắn với điều kiện.
3. Chọn clock phù hợp cho deadline tương đối, thời điểm lịch và đo thời lượng.
4. Giải thích fixed-rate, fixed-delay, drift, jitter, missed tick và coalescing.
5. Mô tả cách runtime lưu, chọn và dispatch timer đã tới hạn.
6. Thiết kế debounce, throttle, idle timeout, lease expiration và retry timer.
7. Xử lý reset, cancellation, stale callback và race giữa timeout với completion.
8. Phối hợp timer với event loop, I/O bất đồng bộ và worker pool.
9. Thiết kế timeout theo deadline tổng và chính sách phục hồi khi timer trễ.
10. Kiểm thử timer bằng fake clock, controlled scheduler và workload có tải.

## 1. Timer là gì và timer không phải là gì?

**Timer** là một đăng ký yêu cầu runtime hoặc hệ điều hành làm một hành động trở nên sẵn sàng tại một thời điểm hoặc sau một khoảng thời gian. Hành động đó có thể là:
- Đánh thức một waiter.
- Đưa callback vào event queue.
- Đánh dấu một task timeout.
- Phát notification cho event loop.
- Kích hoạt một lần thử lại.
- Yêu cầu kiểm tra một điều kiện.
- Cập nhật trạng thái của một đối tượng.

Timer thường không tự thực hiện logic nghiệp vụ. Nó làm cho công việc đủ điều kiện được xử lý; scheduler, event loop hoặc worker mới quyết định lúc nào chạy handler.

### 1.1. Phân biệt clock, timer và scheduler

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Clock | Cung cấp thông tin thời gian hoặc thời điểm hiện tại. | Monotonic clock, wall clock. |
| Timer | Đăng ký một mốc thời gian cần đánh thức hoặc kích hoạt. | Timeout 2 giây, tick mỗi phút. |
| Scheduler | Chọn đơn vị công việc nào được chạy. | Chọn task runnable tiếp theo. |
| Dispatcher/event loop | Nhận sự kiện và gọi handler hoặc đưa task vào queue. | Dispatch timer callback. |

Clock trả lời “bây giờ là khi nào?”; timer trả lời “khi nào cần báo?”; scheduler trả lời “công việc nào được chạy tiếp?”. Một timer có thể tới hạn nhưng callback vẫn phải chờ queue hoặc CPU.

### 1.2. Timer khác sleep

Sleep thường tạm dừng đơn vị thực thi hiện tại trong một khoảng thời gian tối thiểu hoặc tới khi bị đánh thức theo API. Timer thường đăng ký một sự kiện để runtime xử lý sau này.

| Tiêu chí | Sleep | Timer |
| --- | --- | --- |
| Tác động | Tạm dừng caller. | Đăng ký mốc kích hoạt. |
| Caller có thể làm việc khác? | Thường không trong cùng luồng điều khiển đồng bộ. | Có thể tiếp tục và xử lý công việc khác. |
| Nhiều mốc cùng lúc | Thường cần nhiều thread/task đang ngủ. | Runtime có thể quản lý nhiều timer trong một queue. |
| Hủy/reset | Tùy API và cách chờ. | Thường có thao tác cancel/reset/reschedule. |
| Trường hợp dùng | Chờ đơn giản trong một worker. | Timeout, lịch định kỳ, debounce, deadline và event loop. |

Sleep không tự tạo một lịch định kỳ chính xác. Nếu lặp sleep rồi làm việc, thời gian xử lý của mỗi vòng có thể cộng dồn vào chu kỳ.

### 1.3. Timer expiration và callback execution

Cần phân biệt ít nhất ba mốc:
1. **Due time:** thời điểm timer được lên lịch tới hạn.
2. **Expiration/notification:** runtime hoặc hệ điều hành ghi nhận timer đã tới hạn.
3. **Handler start:** callback hoặc task thực sự bắt đầu chạy.

Độ trễ từ due time tới handler start gọi là timer lateness hoặc dispatch delay tùy cách đo. Queue backlog, scheduler, CPU load và handler khác có thể làm callback chạy muộn.

```mermaid
sequenceDiagram
    participant C as Clock
    participant T as Timer subsystem
    participant Q as Event queue
    participant H as Handler
    C->>T: Đạt due time
    T->>Q: Enqueue timer event
    Note over Q: Event có thể phải chờ
    Q->>H: Dispatcher gọi handler
    H->>H: Thực hiện công việc
```

Vì vậy, timer 1 giây thường có nghĩa “không kích hoạt trước mốc được quy định và trở nên eligible quanh mốc đó”, chứ không phải cam kết callback bắt đầu chính xác tại 1.000 giây.

## 2. Clock dùng để lập lịch timer

Timer chỉ có ý nghĩa khi biết nó dựa trên loại clock nào. Chọn sai clock có thể làm timeout kéo dài bất thường, hết hạn sớm hoặc lệch lịch khi hệ thống thay đổi giờ.

### 2.1. Monotonic clock

Monotonic clock là clock tiến về phía trước theo một thang thời gian không bị lùi do người dùng chỉnh giờ hoặc đồng bộ wall clock. Nó phù hợp cho:
- Đo thời lượng.
- Timeout tương đối.
- Deadline của request.
- Khoảng backoff.
- Đo timer lateness.
- Tính idle duration.

Giá trị monotonic thường không có ý nghĩa như ngày giờ lịch; nó chủ yếu dùng để so sánh các mốc trong cùng clock domain.

### 2.2. Wall clock

Wall clock biểu diễn thời gian lịch mà người dùng nhìn thấy, ví dụ ngày và giờ địa phương hoặc UTC. Nó phù hợp cho:
- Chạy báo cáo lúc 09:00 theo lịch.
- Lập lịch công việc vào một ngày cụ thể.
- Nhắc lịch theo ngày/tháng.
- Ghi timestamp phục vụ con người và hệ thống nghiệp vụ.

Wall clock có thể thay đổi do NTP, người quản trị chỉnh giờ, thay đổi múi giờ hoặc quy tắc giờ mùa hè. Nếu dùng nó để đo “chờ 30 giây”, đồng hồ nhảy có thể làm thời lượng đo sai.

### 2.3. Relative timer và absolute timer

- **Relative timer:** đặt thời gian tương đối từ hiện tại, ví dụ sau 5 giây.
- **Absolute timer:** đặt tại một mốc cụ thể trên clock, ví dụ 2027-01-01T00:00:00Z.

Một deadline request thường thuận tiện khi chuyển thành absolute deadline trên monotonic clock: lấy monotonic now cộng thời lượng cho phép. Các bước con tính thời gian còn lại bằng cách trừ monotonic now khỏi deadline đó.

### 2.4. Calendar timer

Lịch theo giờ dân sự phức tạp hơn timer định kỳ theo số giây. Ví dụ “mỗi ngày lúc 08:30 theo giờ địa phương” cần xử lý:
- Múi giờ.
- Ngày có thay đổi offset.
- Giờ địa phương bị lặp hoặc không tồn tại khi chuyển DST.
- Thay đổi quy tắc múi giờ.
- Hệ thống thức dậy sau thời gian suspend.

Calendar scheduler thường cần tính lần chạy tiếp theo từ quy tắc lịch, thay vì chỉ cộng cố định 24 giờ vào lần chạy trước.

### 2.5. Suspend và sleep của máy

Một số clock tiếp tục tính thời gian trong lúc máy suspend; loại khác có thể dừng hoặc có semantics riêng. Điều này quan trọng với:
- Timeout bảo mật.
- Lease expiration.
- Nhắc lịch.
- Retry nền.
- Idle timeout.
- Watchdog.

Cần xác định yêu cầu thời gian có tiếp tục trôi khi thiết bị ngủ hay không, rồi chọn clock/API phù hợp với nền tảng.

## 3. One-shot timer

**One-shot timer** là timer chỉ phát sinh một lần khi tới hạn hoặc khi điều kiện thời gian đã đạt. Sau khi kích hoạt, nó thường chuyển sang trạng thái expired/completed và không tự lặp.

### 3.1. Các trường hợp sử dụng

- Connect timeout.
- Request deadline.
- Read/write timeout.
- Retry sau lỗi tạm thời.
- Lease expiration.
- Idle timeout.
- Trễ một hành động sau khi người dùng thao tác.
- Watchdog cho một giai đoạn khởi tạo.

### 3.2. Vòng đời one-shot timer

Một timer one-shot có thể đi qua các trạng thái:
- Created: đã tạo nhưng chưa đăng ký.
- Armed: đã đăng ký và chờ tới hạn.
- Expired: đã tới hạn.
- Queued: event đã được đưa vào queue.
- Running: handler đang chạy.
- Cancelled: đã hủy trước khi được xử lý.
- Completed: handler hoặc hành động liên quan đã hoàn tất.

Không phải API nào cũng biểu diễn đủ trạng thái này. Đây là mô hình giúp phân tích race giữa cancel và expiration.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Armed: schedule
    Armed --> Expired: due time
    Armed --> Cancelled: cancel
    Expired --> Queued: enqueue event
    Queued --> Running: dispatch
    Queued --> Cancelled: invalidate before dispatch
    Running --> Completed: handler returns
    Cancelled --> [*]
    Completed --> [*]
```

### 3.3. Reset và reschedule

Một one-shot timer có thể được:
- Tạo mới cho mỗi lần sử dụng.
- Reset lại due time.
- Hủy rồi đăng ký lại.
- Thay thế bằng một timer generation mới.

Reset không nhất thiết xóa event đã được enqueue. Nếu event cũ đã tới queue, handler có thể vẫn chạy sau khi reset. Cần generation/token hoặc kiểm tra trạng thái công việc để bỏ callback cũ.

### 3.4. Timeout của một thao tác

Ví dụ một thao tác chờ phản hồi trong 3 giây. Timer không nên tự ý kết luận thao tác thất bại nếu completion đã xảy ra nhưng callback đang chờ dispatch. Cần một state machine quyết định bên nào thắng giữa:
- Operation completed.
- Timeout expired.
- Cancellation requested.
- Connection closed.

Việc chuyển sang terminal state phải có tính nguyên tử hoặc được bảo vệ bằng một giao thức đồng bộ.

### 3.5. Deadline tổng và timeout từng bước

Một request có thể gồm nhiều bước: connect, gửi dữ liệu, chờ response và xử lý kết quả. Nếu mỗi bước tự đặt timeout 5 giây, tổng thời gian có thể dài hơn rất nhiều so với mục tiêu 5 giây.

Nên đặt một deadline tổng:
- Khi bắt đầu, tính deadline theo monotonic clock.
- Trước mỗi bước, tính thời gian còn lại.
- Đặt timeout bước không vượt quá phần thời gian còn lại.
- Khi deadline hết, hủy các bước còn lại theo policy.

## 4. Periodic timer

**Periodic timer** tạo sự kiện lặp lại theo một chu kỳ. Nó phù hợp cho công việc cần lặp như health check, metrics sampling, heartbeat, polling, flush định kỳ và housekeeping.

### 4.1. Fixed-rate

Fixed-rate lên lịch các mốc dựa trên một nhịp cố định:

- T0
- T0 + P
- T0 + 2P
- T0 + 3P

Trong đó P là period. Lịch không phụ thuộc thời điểm handler trước kết thúc.

Nếu handler chạy lâu hơn P, các tick có thể bị dồn, bỏ qua hoặc gộp theo semantics runtime. Fixed-rate giúp giữ nhịp danh nghĩa, nhưng cần policy cho missed tick.

### 4.2. Fixed-delay

Fixed-delay lên lịch lần tiếp theo sau khi lần xử lý hiện tại hoàn tất một khoảng P:

- Handler 1 bắt đầu và kết thúc.
- Chờ P.
- Handler 2 bắt đầu.
- Chờ tới khi handler 2 kết thúc rồi cộng P tiếp.

Chu kỳ thực tế bằng thời gian xử lý cộng khoảng delay. Cách này tránh tích lũy nhiều tick nếu handler chạy lâu, nhưng lịch có thể trôi dần so với mốc ban đầu.

```mermaid
sequenceDiagram
    participant T as Timer
    participant H as Handler
    Note over T,H: Fixed-rate
    T->>H: Tick tại T0
    T->>H: Tick tại T0 + P
    T->>H: Tick tại T0 + 2P
    Note over T,H: Fixed-delay
    T->>H: Tick
    H->>H: Xử lý trong thời gian D
    T->>H: Tick sau D + P
```

### 4.3. So sánh fixed-rate và fixed-delay

| Tiêu chí | Fixed-rate | Fixed-delay |
| --- | --- | --- |
| Mốc lần tiếp theo | Dựa trên lịch gốc và period. | Dựa trên lúc lần trước hoàn tất. |
| Drift | Có thể giữ nhịp danh nghĩa nhưng cần xử lý tick trễ. | Chu kỳ thực tế cộng thêm thời gian handler. |
| Handler lâu hơn period | Có thể missed tick, catch-up hoặc overlap tùy API. | Lần tiếp theo thường chờ handler xong rồi mới đếm delay. |
| Phù hợp | Sampling theo mốc, nhịp mô phỏng, lịch đều. | Polling sau khi xử lý xong, housekeeping không cần nhịp tuyệt đối. |
| Rủi ro | Tick backlog hoặc handler overlap. | Lịch trôi khi xử lý lâu. |

Tên gọi fixed-rate/fixed-delay có thể khác giữa API; cần đọc rõ cách xử lý khi handler chưa kết thúc tại tick tiếp theo.

### 4.4. Overlap hay serialize handler?

Khi tick mới tới trong lúc handler trước vẫn chạy, runtime có thể:
- Cho phép handler overlap.
- Xếp tick vào queue.
- Gộp nhiều tick thành một.
- Bỏ tick mới.
- Chờ handler trước xong rồi mới chạy lần tiếp.

Nếu handler cập nhật cùng trạng thái, overlap có thể gây race hoặc thực hiện công việc trùng. Cần chọn chính sách rõ ràng. Nếu chỉ cần một lần xử lý tại một thời điểm, có thể dùng guard, queue single-consumer hoặc fixed-delay.

### 4.5. Missed tick và catch-up

Nếu runtime hoặc process bị pause trong một khoảng dài, nhiều mốc định kỳ có thể đã qua. Chính sách phổ biến:
- **Catch-up all:** xử lý từng tick đã lỡ.
- **Skip missed:** bỏ tick cũ, chờ mốc tương lai.
- **Coalesce:** gộp nhiều tick thành một lần xử lý.
- **Run once now:** chạy một lần ngay để cập nhật trạng thái mới nhất rồi quay lại lịch.

Chọn theo ý nghĩa nghiệp vụ. Một bộ đếm mô phỏng có thể cần catch-up; thu thập metrics thường chỉ cần một mẫu mới nhất; heartbeat thường không cần gửi lại mọi nhịp đã lỡ.

### 4.6. Drift và jitter

**Drift** là độ lệch giữa lịch dự kiến và thời điểm thực tế. Nó có thể tích lũy nếu lịch được tính từ thời điểm handler kết thúc hoặc do clock không phù hợp.

**Jitter** là biến thiên thời điểm kích hoạt giữa các lần hoặc giữa nhiều instance. Jitter có thể đến từ scheduler, tải hệ thống, timer resolution hoặc được thêm có chủ đích để phân tán tải.

Một periodic job chạy đồng loạt trên hàng nghìn instance có thể tạo burst lên dependency. Thêm jitter vào lịch heartbeat hoặc polling giúp tránh tất cả instance gọi cùng lúc.

## 5. Timer gắn với điều kiện kích hoạt

**Condition-triggered timer** là timer được dùng để kích hoạt việc kiểm tra hoặc hành động khi một điều kiện liên quan tới thời gian đạt tới. Điều kiện có thể là “đã chờ đủ lâu”, “không có hoạt động trong một khoảng”, “đã tới thời hạn”, hoặc “sau lần thay đổi cuối cùng đã yên lặng đủ lâu”.

Timer không thay thế predicate. Khi timer kích hoạt, handler thường phải kiểm tra lại trạng thái để xác nhận điều kiện còn đúng.

### 5.1. Idle timeout

Idle timeout hết hạn nếu không có hoạt động trong một khoảng thời gian. Ví dụ:
- Đóng session không hoạt động.
- Thu hồi connection nhàn rỗi.
- Hủy request không nhận thêm dữ liệu.
- Dừng worker không có việc trong pool co giãn.

Mỗi hoạt động mới có thể reset timer hoặc cập nhật last-activity timestamp. Khi timer cũ tới hạn, handler kiểm tra last-activity hiện tại trước khi đóng session.

### 5.2. Debounce timer

Debounce chờ một khoảng yên lặng sau event cuối cùng rồi mới thực hiện hành động. Mỗi event mới reset one-shot timer.

Ví dụ:
- Người dùng nhập liên tục; chỉ tìm kiếm sau khi ngừng gõ 300 ms.
- File cấu hình thay đổi nhiều lần; chỉ reload sau khi ghi xong.
- Nhiều event resize; chỉ tính lại layout sau khi chuỗi resize tạm dừng.

```mermaid
sequenceDiagram
    participant U as Nguồn thay đổi
    participant T as Debounce timer
    participant H as Handler
    U->>T: Event 1, arm timer
    U->>T: Event 2, reset timer
    U->>T: Event 3, reset timer
    Note over T: Không có event mới trong khoảng chờ
    T->>H: Kích hoạt một lần
    H->>H: Xử lý trạng thái mới nhất
```

Debounce phù hợp khi chỉ cần xử lý trạng thái cuối cùng sau một chuỗi thay đổi. Nó không phù hợp nếu mọi event đều mang một giao dịch riêng cần xử lý.

### 5.3. Throttle timer

Throttle giới hạn tần suất thực hiện hành động. Ví dụ chỉ cập nhật UI tối đa 10 lần mỗi giây dù event đến nhanh hơn.

Khác với debounce:
- Debounce chờ tới khi chuỗi event ngừng.
- Throttle cho phép hành động định kỳ trong lúc event vẫn tiếp tục, nhưng giới hạn tần suất.

Có thể dùng leading-edge (chạy ngay lần đầu), trailing-edge (chạy với trạng thái mới nhất ở cuối khoảng) hoặc kết hợp. Cần xác định event trung gian có bị bỏ hay được gộp.

### 5.4. Lease expiration

Lease là quyền sử dụng tài nguyên trong một khoảng thời gian có giới hạn. Khi lease hết hạn, owner phải gia hạn hoặc mất quyền.

Timer có thể đánh thức supervisor để kiểm tra lease, nhưng timer cục bộ không tự chứng minh lease đã hết hạn theo nguồn authoritative. Trong hệ thống phân tán, clock skew và network delay khiến lease cần token/generation hoặc fencing token để ngăn owner cũ tiếp tục ghi sau khi lease đã được cấp cho owner mới.

### 5.5. Retry timer và backoff

Sau lỗi transient, task có thể lên lịch thử lại sau một khoảng chờ. Khoảng chờ có thể tăng theo exponential backoff và thêm jitter.

Timer retry cần gắn với:
- Retry count.
- Deadline tổng.
- Cancellation state.
- Idempotency hoặc outcome của lần thử trước.
- Giới hạn retry budget.
- Trạng thái dependency/circuit breaker.

Timer chỉ xác định khi nào được thử lại; nó không làm thao tác trở nên an toàn để lặp.

### 5.6. Watchdog timer

Watchdog kiểm tra một thành phần có tiến triển trong thời hạn hay không. Ví dụ worker cần heartbeat trong mỗi 10 giây. Nếu quá hạn, supervisor có thể thu thập diagnostics, đánh dấu unhealthy hoặc khởi động lại thành phần.

Watchdog cần tránh false positive khi hệ thống quá tải hoặc event loop bị trì hoãn. Có thể dùng nhiều ngưỡng, heartbeat sequence, grace period và kiểm tra liveness độc lập.

## 6. Cơ chế quản lý timer trong runtime

Một runtime có thể phải quản lý hàng nghìn hoặc hàng triệu timer. Nếu mỗi timer tạo một thread riêng để ngủ, chi phí thread và stack sẽ lớn. Thay vào đó, runtime thường quản lý timer trong một cấu trúc dữ liệu và dùng một hoặc vài nguồn đánh thức.

### 6.1. Timer queue

Một timer entry có thể chứa:
- Due time.
- Timer ID.
- Generation/version.
- Loại timer.
- Callback hoặc task continuation.
- Trạng thái armed/cancelled.
- Owner hoặc cancellation token.
- Metadata để tracing.

Runtime chọn timer có due time sớm nhất, chờ tới khi timer đó tới hạn hoặc có event khác đánh thức.

### 6.2. Min-heap

Min-heap sắp xếp timer theo due time nhỏ nhất ở đỉnh. Khi thêm timer, runtime đưa entry vào heap; khi timer đầu heap tới hạn, runtime lấy ra và enqueue event.

Ưu điểm là thao tác thêm/xóa/lấy timer có độ phức tạp phù hợp cho nhiều workload. Hạn chế là xóa timer tùy ý có thể cần index hoặc đánh dấu lazy-cancel; số lượng timer lớn và cập nhật liên tục có thể tạo overhead.

### 6.3. Timer wheel

Timer wheel chia thời gian thành các bucket hoặc slot. Timer được đặt vào slot tương ứng với tick hoặc vòng. Khi wheel tiến, runtime kiểm tra các bucket tới hạn.

Timer wheel có thể hiệu quả với số lượng timer lớn và độ phân giải đủ thô. Độ chính xác phụ thuộc tick, số tầng wheel và cách xử lý timer có thời hạn xa.

### 6.4. Polling và OS timer

Runtime có thể:
- Dùng timer của hệ điều hành.
- Chờ chung timer và I/O trong một poller.
- Dùng timer queue nội bộ.
- Kết hợp coarse timer cho housekeeping với high-resolution timer cho deadline nhạy.

Thiết kế phụ thuộc độ chính xác cần thiết, số timer, nền tảng và chi phí đánh thức CPU.

```mermaid
flowchart TD
    A["Đăng ký / reset timer"] --> Q["Timer data structure"]
    Q --> N["Tìm due time gần nhất"]
    N --> W["Arm OS wait / poll timeout"]
    W --> X{"Có I/O hoặc timer tới hạn?"}
    X -->|I/O| E["Dispatch I/O event"]
    X -->|Timer| D["Lấy timer hết hạn"]
    D --> R["Kiểm tra generation/state"]
    R --> H["Enqueue handler"]
    E --> N
    H --> N
```

## 7. Timer và event loop

Event loop thường chờ đồng thời nhiều nguồn: socket, I/O completion, process notification và timer. Khi một timer tới hạn, loop đưa handler tương ứng vào lượt dispatch.

### 7.1. Timer không nên block event loop

Một handler định kỳ chạy lâu có thể trì hoãn:
- Timer khác.
- Socket readiness.
- Completion của I/O.
- Cancellation.
- Shutdown event.

Công việc CPU dài nên được chia nhỏ hoặc chuyển sang worker pool. Handler timer nên cập nhật trạng thái, tạo task hoặc gửi công việc tới executor phù hợp.

### 7.2. Timer callback và reentrancy

Nếu callback có thể kích hoạt callback khác hoặc reset chính timer đang chạy, cần xác định:
- Callback chạy đồng bộ hay được enqueue.
- Timer đã được đánh dấu expired trước khi callback bắt đầu chưa.
- Reset trong callback áp dụng cho timer hiện tại hay generation tiếp theo.
- Callback có thể chạy đồng thời với chính nó không.
- Exception trong callback được xử lý ở đâu.

Không nên giả định callback định kỳ không bao giờ overlap nếu API không bảo đảm.

### 7.3. Timer và async wait

Một task có thể chờ timer mà không giữ worker thread. Runtime lưu continuation, đăng ký due time và trả worker về pool. Khi timer tới hạn, continuation được đưa lại vào runnable queue.

Đây là một trong những cách triển khai delay bất đồng bộ. Nó khác với việc tạo một thread riêng rồi sleep cho mỗi task.

## 8. Cancellation, reset và race với completion

Timer có thể bị hủy bởi timeout không còn cần thiết, request đã hoàn tất, session đóng hoặc shutdown. Tuy nhiên, cancellation và expiration có thể xảy ra gần như đồng thời.

### 8.1. Cancel có thể tới quá muộn

Một timer đã hết hạn có thể được enqueue trước khi cancel được gọi. API có thể:
- Báo cancel thành công chỉ nếu timer chưa expire.
- Cho phép cancel event chưa dispatch.
- Không thể thu hồi callback đã bắt đầu.
- Trả trạng thái cho biết timer đã chạy hoặc đã hoàn tất.

Caller phải dựa vào kết quả API và state machine, không giả định cancel luôn ngăn callback.

### 8.2. Generation token

Khi reset timer, tăng generation. Event mang generation tại thời điểm được tạo. Handler chỉ thực hiện side effect nếu generation còn khớp với đối tượng hiện tại.

```text
schedule_or_reset():
    generation = generation + 1
    timer = arm_timer(due_time, generation)

on_timer(event):
    if event.generation != current_generation:
        ignore_stale_event()
    else if operation_is_still_pending():
        handle_timeout()
```

Generation giúp bỏ callback cũ nhưng không tự giải quyết race giữa timeout và completion nếu cả hai cùng chuyển state. Việc chọn terminal state vẫn cần atomic compare-and-set, mutex hoặc state transition được serialize.

### 8.3. Timeout và completion cùng lúc

Một request có thể hoàn tất đúng lúc timeout event được dispatch. Cần định nghĩa quy tắc:
- Nếu completion commit trước deadline thì thành công.
- Nếu deadline đã được xác nhận trước thì timeout.
- Nếu kết quả không xác định, trả trạng thái timeout/unknown và tra cứu outcome.
- Chỉ một bên được phép chuyển request sang terminal state.

Quy tắc phải dựa trên timestamp/sequence hoặc thứ tự commit được bảo vệ, không chỉ dựa vào handler nào chạy trước trên CPU.

### 8.4. Hủy timer trong shutdown

Khi runtime shutdown:
1. Ngừng tạo timer mới.
2. Hủy timer không còn cần.
3. Vô hiệu hóa generation của callback cũ.
4. Drain event đã enqueue theo policy.
5. Chờ callback đang chạy.
6. Giải phóng timer queue và context sau khi không còn borrower.

Nếu callback còn giữ tham chiếu tới object đã giải phóng, có thể xảy ra use-after-free hoặc truy cập trạng thái đã hết lifetime.

## 9. Timer accuracy, resolution và latency

Timer resolution là mức chi tiết thời gian mà hệ thống có thể biểu diễn hoặc lên lịch. Độ chính xác thực tế còn chịu ảnh hưởng scheduler và tải.

### 9.1. Resolution không đồng nghĩa accuracy

- **Resolution:** bước thời gian nhỏ nhất mà clock/timer API có thể biểu diễn hoặc phân biệt.
- **Accuracy:** mức gần đúng với thời gian tham chiếu thực tế.
- **Precision:** độ ổn định/lặp lại của phép đo hoặc thời điểm.
- **Lateness:** callback bắt đầu trễ bao nhiêu so với due time.

Một timer có resolution 1 ms không bảo đảm callback chạy trong vòng 1 ms. Hệ thống có thể có scheduler delay lớn hơn.

### 9.2. Coarse và high-resolution timer

Coarse timer có thể tiết kiệm năng lượng và overhead khi không cần chính xác cao. High-resolution timer hữu ích cho deadline ngắn hoặc đo lường nhạy, nhưng có thể tăng số lần wakeup và tiêu thụ CPU.

Không nên yêu cầu độ phân giải cao hơn nhu cầu thực tế. Timer quá chính xác có thể làm hệ thống đánh thức thường xuyên, giảm khả năng gom wakeup và tăng năng lượng.

### 9.3. Timer coalescing

Hệ điều hành có thể gộp nhiều timer gần nhau để đánh thức CPU một lần thay vì nhiều lần. Điều này giảm năng lượng nhưng có thể làm một số callback trễ trong giới hạn cho phép.

Với tác vụ maintenance, coalescing thường chấp nhận được. Với deadline chặt hoặc giao thức thời gian thực, cần xác định rõ độ trễ tối đa được phép và API có cung cấp guarantee tương ứng không.

### 9.4. Real-time deadline

Timer đơn thuần không tạo ra bảo đảm real-time. Để đáp ứng deadline nghiêm ngặt còn cần:
- Scheduler và priority phù hợp.
- Phân tích worst-case execution time.
- Giới hạn blocking và lock contention.
- Kiểm soát interrupt và I/O latency.
- Tài nguyên được cấp đủ.
- Kiểm thử trên cấu hình triển khai thực.

## 10. Kết hợp timer với điều kiện và event khác

Timer thường là một phần trong state machine lớn hơn. Timer có thể kích hoạt kiểm tra điều kiện nhưng event khác có thể làm điều kiện thay đổi trước khi timer tới hạn.

### 10.1. Chờ predicate với timeout

Ví dụ consumer chờ queue có item nhưng chỉ chờ tối đa 2 giây. Khi queue nhận item, condition event đánh thức consumer; khi timer hết hạn, consumer cũng được đánh thức để kiểm tra deadline.

Cần một predicate chung:
- Queue có item?
- Request đã bị cancel?
- Deadline đã hết?
- Shutdown đã bắt đầu?

Sau khi thức dậy, consumer kiểm tra lại trạng thái dưới cơ chế đồng bộ thích hợp.

### 10.2. Timer không thay thế event notification

Polling mỗi 100 ms để phát hiện socket readable thường kém hiệu quả hơn readiness notification phù hợp. Timer chỉ nên dùng cho việc kiểm tra theo chu kỳ hoặc timeout; khi nguồn có event-driven API, hãy dùng notification và timer cho deadline dự phòng.

### 10.3. Timer-triggered state transition

Một state machine có thể có transition khi:
- Event đến.
- Timer hết hạn.
- Operation hoàn tất.
- Cancellation được yêu cầu.
- Retry budget cạn.

Mọi transition cần xác định điều kiện hợp lệ và trạng thái đích. Timer event cũ phải bị bỏ nếu đối tượng đã chuyển sang state khác.

## 11. Các pattern timer thường dùng

### 11.1. Request deadline

Đặt deadline tổng cho request. Mọi bước con nhận thời gian còn lại. Khi deadline hết, request chuyển sang timed out và các thao tác còn lại được cancel theo policy.

### 11.2. Debounce

Reset one-shot timer sau mỗi thay đổi; chỉ xử lý khi không có event mới trong khoảng yên lặng.

### 11.3. Throttle

Giới hạn tần suất hành động; event tới quá nhanh được gộp hoặc giữ trạng thái mới nhất để xử lý ở lần tiếp theo.

### 11.4. Idle timeout

Cập nhật last-activity mỗi khi có hoạt động. Timer tới hạn kiểm tra lại last-activity trước khi đóng session.

### 11.5. Retry backoff

Sau lỗi transient, lên lịch thử lại với delay tăng dần, jitter và retry budget. Hủy timer nếu request bị cancel hoặc deadline tổng đã hết.

### 11.6. Lease renewal

Lên lịch gia hạn trước khi lease hết hạn. Cần theo dõi token/generation và xác nhận từ nguồn authoritative; không để timer cũ của lease trước gia hạn nhầm lease mới.

### 11.7. Watchdog

Timer hoặc heartbeat monitor phát hiện worker không báo tiến triển trong thời gian quy định. Cần grace period và diagnostics để tránh restart nhầm khi scheduler chỉ đang quá tải.

### 11.8. Periodic maintenance

Dùng fixed-delay hoặc fixed-rate tùy việc có cần giữ nhịp lịch hay không. Maintenance nên có giới hạn thời gian và tránh overlap nếu cập nhật cùng trạng thái.

## 12. Thiết kế timer an toàn

Trước khi đăng ký timer, hãy trả lời:
- Timer dựa trên monotonic hay wall clock?
- Relative, absolute hay calendar schedule?
- One-shot, periodic hay condition-triggered?
- Điều gì xảy ra khi handler chạy lâu?
- Tick bị lỡ được catch-up, skip hay coalesce?
- Callback có được overlap không?
- Timer có thể reset/cancel không?
- Event cũ được nhận diện bằng generation nào?
- Timeout và completion cùng lúc thì ai thắng?
- Handler chạy ở event loop hay worker pool?
- Buffer/context nào phải sống tới callback?
- Shutdown có drain hoặc cancel timer không?

### 12.1. Quy tắc thực hành

- Dùng monotonic clock cho timeout và thời lượng tương đối.
- Dùng wall clock/calendar scheduler cho giờ lịch.
- Truyền deadline tổng thay vì cộng timeout độc lập ở từng bước.
- Xác định fixed-rate/fixed-delay và missed-tick policy.
- Dùng jitter cho lịch retry/heartbeat có nhiều instance.
- Giữ callback ngắn và không block event loop.
- Dùng generation/token để bỏ event stale sau reset/cancel.
- Serialize state transition giữa timeout và completion.
- Giới hạn số timer và queue event nếu workload lớn.
- Cleanup timer registration và callback context theo ownership.

## 13. Quan sát và đo lường timer

Chỉ đếm số timer đã đăng ký không đủ để biết timer có đáp ứng đúng yêu cầu không.

### 13.1. Metrics

- Active timer count.
- Timer created, cancelled, expired và completed.
- Timer lateness: handler start trừ due time.
- Handler execution duration.
- Missed tick và coalesced tick count.
- Periodic overlap count.
- Timeout count theo operation type.
- Retry count và retry delay.
- Stale callback dropped.
- Queue depth và timer dispatch delay.
- Số timer reset liên tục hoặc churn cao.

### 13.2. Phân tích latency

Nên đo phân vị p50, p95, p99 thay vì chỉ trung bình. Một timer thường đúng giờ nhưng đôi lúc trễ vài giây có thể gây lỗi timeout hoặc heartbeat. Cần tách:
- Timer engine lateness.
- Queue wait.
- Scheduler wait.
- Handler runtime.

### 13.3. Correlation

Gắn timer với request ID, task ID, generation hoặc operation ID. Khi timer event đến, có thể xác định nó còn thuộc request hiện tại không và callback đã bị reset hay cancel chưa.

Tránh ghi log mỗi tick ở tần suất cao nếu điều đó tạo thêm tải. Có thể dùng sampling, counters và histogram.

## 14. Kiểm thử timer

Timer test không nên phụ thuộc hoàn toàn vào sleep thật vì test sẽ chậm và dễ flaky theo tải máy.

### 14.1. Fake clock

Fake clock cho phép test điều khiển thời gian:
- Tạo timer tại thời điểm giả lập.
- Advance clock tới ngay trước due time.
- Xác nhận callback chưa chạy.
- Advance tới due time.
- Dispatch event và kiểm tra kết quả.

Cần phân biệt fake monotonic clock với fake wall clock nếu logic dùng cả hai.

### 14.2. Controlled scheduler

Controlled scheduler cho phép kiểm soát lúc callback được dispatch, để kiểm tra trường hợp timer đã expire nhưng chưa chạy, hoặc completion xảy ra trước khi timeout handler được dispatch.

### 14.3. Các kịch bản cần kiểm thử

- One-shot chạy đúng một lần.
- Cancel trước expiration.
- Cancel sau khi event đã enqueue.
- Reset timer nhiều lần và bỏ stale callback.
- Fixed-rate handler chậm hơn period.
- Fixed-delay handler chạy lâu.
- Missed tick theo từng policy.
- Wall clock nhảy tiến/lùi.
- Timer khi máy suspend/resume.
- Timeout và completion xảy ra gần như đồng thời.
- Retry timer bị cancel khi deadline tổng hết.
- Debounce với event liên tục.
- Idle timeout được reset bởi hoạt động mới.
- Queue timer quá tải.
- Shutdown khi callback đang chạy.

### 14.4. Stress và production validation

Sau unit test bằng fake clock, vẫn cần kiểm thử trên runtime/OS thực tế để đo scheduler lateness, clock behavior, timer coalescing và tải. Fake clock kiểm tra logic; nó không mô phỏng đầy đủ timing phần cứng hoặc kernel.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Timer tới hạn nghĩa callback chạy ngay." | Timer chỉ làm công việc eligible; queue và scheduler còn quyết định lúc handler chạy. |
| "Sleep 1 giây luôn tạo chu kỳ đúng 1 giây." | Thời gian xử lý và scheduler delay có thể cộng vào chu kỳ. |
| "Wall clock phù hợp cho mọi timeout." | Clock có thể bị chỉnh; monotonic clock phù hợp hơn cho thời lượng và deadline tương đối. |
| "Fixed-rate và fixed-delay giống nhau." | Fixed-rate theo lịch gốc; fixed-delay tính khoảng chờ sau khi handler hoàn tất. |
| "Periodic timer luôn chạy đủ mọi tick." | Tick có thể bị bỏ, gộp, dồn hoặc chạy catch-up theo API. |
| "Reset timer xóa callback cũ chắc chắn." | Event cũ có thể đã enqueue; cần generation hoặc state validation. |
| "Cancel timer bảo đảm callback chưa chạy." | Callback có thể đã bắt đầu hoặc đang chờ dispatch; semantics cancel phụ thuộc API. |
| "Timer chính xác 1 ms bảo đảm callback trễ tối đa 1 ms." | Resolution khác accuracy và scheduler lateness. |
| "Debounce và throttle là một." | Debounce chờ chuỗi event yên lặng; throttle giới hạn tần suất hành động. |
| "Lease hết hạn theo timer cục bộ là đủ." | Hệ thống phân tán cần token/fencing và nguồn thời gian/trạng thái authoritative. |
| "Timer thay thế được I/O notification." | Timer polling không thay thế readiness/completion event khi nguồn cung cấp event-driven API. |
| "Mỗi timer cần một thread riêng." | Runtime có thể quản lý nhiều timer trong heap, wheel hoặc OS wait mechanism chung. |
| "Timer bảo đảm real-time." | Deadline nghiêm ngặt còn phụ thuộc scheduler, execution time, blocking và tài nguyên. |
| "Handler định kỳ không bao giờ overlap." | Overlap phụ thuộc semantics timer và cách dispatch; phải xác định rõ. |

## 16. Bài tập tự kiểm tra

### Bài 1. Chọn clock cho timeout

Một request cần hoàn tất trong 4 giây. Trong lúc xử lý, quản trị viên chỉnh giờ hệ thống lùi 10 phút.

- Nếu dùng wall clock để tính timeout, có thể xảy ra điều gì?
- Nên dùng clock nào?
- Làm sao truyền deadline qua nhiều bước con?

**Gợi ý:** Dùng monotonic clock; tính deadline một lần và mỗi bước con dùng phần thời gian còn lại.

### Bài 2. Fixed-rate hay fixed-delay

Một job đồng bộ cache mất 3 giây, period danh nghĩa là 5 giây.

- Fixed-rate đặt các mốc tiếp theo thế nào?
- Fixed-delay đặt mốc tiếp theo thế nào?
- Khi job có lúc mất 8 giây, cần policy nào?

**Gợi ý:** Fixed-rate theo lịch gốc; fixed-delay đợi 5 giây sau khi job xong. Chọn skip/coalesce/catch-up hoặc không overlap tùy ý nghĩa đồng bộ cache.

### Bài 3. Debounce

Một file cấu hình được ghi thành 6 lần liên tiếp trong 500 ms.

- Nếu reload ngay mỗi notification, có vấn đề gì?
- Debounce 300 ms hoạt động ra sao?
- Vì sao handler vẫn cần đọc và validate file hiện tại?

**Gợi ý:** Nhiều lần reload tốn tài nguyên và có thể đọc file dở dang. Mỗi notification reset timer; sau 300 ms yên lặng mới reload. Event chỉ báo thay đổi, không bảo đảm file đã ở trạng thái hợp lệ.

### Bài 4. Timeout và completion race

Một request completion xảy ra gần đúng deadline, trong khi timeout event đã nằm trong queue.

- Vì sao cancel timer có thể không đủ?
- Cần state transition nào?
- Generation giải quyết phần nào?

**Gợi ý:** Callback cũ có thể vẫn dispatch. Dùng transition nguyên tử giữa pending và completed/timed-out; generation bỏ event thuộc timer cũ.

### Bài 5. Periodic timer và event storm

Một heartbeat chạy mỗi giây trên 20.000 instance cùng khởi động lúc 00:00.

- Vì sao có thể tạo burst?
- Jitter giúp gì?
- Khi process pause 30 giây, có nên gửi 30 heartbeat bù không?

**Gợi ý:** Các instance đồng bộ mốc gây tải dồn. Jitter phân tán lịch. Heartbeat thường chỉ cần trạng thái mới nhất, nên skip/coalesce tick cũ thay vì gửi bù tất cả.

### Bài 6. Idle timeout

Một connection có idle timeout 60 giây. Có activity ở giây 59 và timer cũ fire ở giây 60.

- Nếu handler đóng connection ngay, lỗi gì có thể xảy ra?
- Cần kiểm tra trạng thái nào?
- Generation hoặc last-activity timestamp giúp ra sao?

**Gợi ý:** Activity mới đã reset thời gian idle. Handler đọc last-activity hoặc generation hiện tại và chỉ đóng nếu vẫn đủ 60 giây không hoạt động.

### Bài 7. Lease expiration

Một worker mất mạng, lease có thể hết hạn và được cấp cho worker khác. Worker cũ quay lại sau đó.

- Vì sao timer cục bộ không đủ để ngăn worker cũ ghi?
- Fencing token giúp gì?
- Cần kiểm tra token ở đâu?

**Gợi ý:** Worker cũ có thể không biết lease đã bị thu hồi. Token tăng theo mỗi lần cấp; storage hoặc resource authoritative từ chối thao tác mang token cũ.

### Bài 8. Kiểm thử fake clock

Hãy thiết kế test cho một one-shot timer bị reset ba lần trước khi hết hạn.

- Các mốc thời gian cần advance là gì?
- Làm sao chứng minh chỉ callback generation mới chạy?
- Cần test thêm trường hợp event cũ đã enqueue chưa?

**Gợi ý:** Advance tới trước từng due time, reset generation rồi advance tới due time cuối. Dispatch event cũ đã enqueue để xác nhận handler bỏ stale generation.

## Ghi nhớ

- Timer đăng ký một mốc kích hoạt; callback chỉ chạy khi event được dispatch và scheduler cấp thời gian thực thi.
- One-shot dùng cho một lần hết hạn; periodic tạo nhịp lặp; condition-triggered timer dùng thời gian để kiểm tra hoặc thực hiện hành động khi predicate còn phù hợp.
- Monotonic clock phù hợp với timeout và thời lượng; wall clock/calendar phù hợp với giờ lịch.
- Fixed-rate theo lịch gốc; fixed-delay tính khoảng chờ sau khi handler kết thúc.
- Drift, jitter, missed tick và coalescing cần policy theo ý nghĩa công việc.
- Debounce chờ chuỗi event yên lặng; throttle giới hạn tần suất; idle timeout kiểm tra thời gian không hoạt động.
- Timer engine có thể dùng heap, timer wheel hoặc cơ chế OS chung; không cần một thread riêng cho mỗi timer.
- Cancel/reset không nhất thiết thu hồi event đã enqueue; generation và state transition giúp bỏ callback stale.
- Timeout và completion phải cạnh tranh qua một state transition nhất quán để chỉ một kết quả terminal được chấp nhận.
- Timer resolution không bảo đảm callback chạy đúng hạn; cần đo lateness, queue wait và handler duration.
- Dùng fake clock và controlled scheduler để test logic, sau đó đo trên môi trường thực để đánh giá timing.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
