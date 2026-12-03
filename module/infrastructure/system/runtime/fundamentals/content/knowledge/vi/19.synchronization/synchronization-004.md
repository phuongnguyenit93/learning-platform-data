# Biến điều kiện, chờ theo điều kiện và kiểm tra lại trạng thái

## 1. Vì sao cần chờ theo điều kiện?

Trong chương trình đồng thời, một thread có thể cần chờ cho tới khi một trạng thái trở nên đúng: queue có dữ liệu, buffer còn chỗ trống, tác vụ con hoàn tất, kết nối sẵn sàng hoặc một tài nguyên được giải phóng. Nếu thread liên tục đọc trạng thái trong vòng lặp để xem điều kiện đã đúng chưa, nó đang **busy waiting (chờ bận)** và tiêu thụ CPU dù chưa thể làm việc hữu ích.

Một cách hiệu quả hơn là cho thread ngủ khi điều kiện chưa đúng, rồi đánh thức nó khi trạng thái có thể đã thay đổi. **Condition variable (biến điều kiện)** cung cấp cơ chế phối hợp việc chờ và đánh thức đó. Thread chờ trên condition variable cùng với một mutex hoặc cơ chế đồng bộ tương ứng; khi được đánh thức, nó lấy lại quyền khóa và **kiểm tra lại điều kiện thực tế** trước khi tiếp tục.

Bài học thuộc chương **Đồng bộ hóa** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt condition variable với điều kiện/predicate mà chương trình cần bảo vệ, hiểu vì sao phải chờ trong vòng lặp, tránh lost wakeup và tổ chức notify, timeout, cancellation an toàn.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Condition variable (CV)** | Cơ chế cho thread ngủ và được đánh thức khi có thông báo về thay đổi trạng thái |
| **Predicate** | Biểu thức logic mô tả điều kiện mà thread cần đúng trước khi tiếp tục |
| **Mutex/lock** | Cơ chế bảo vệ trạng thái dùng chung và phối hợp kiểm tra/cập nhật predicate |
| **Wait** | Thao tác nhả lock theo giao thức, đưa thread vào trạng thái chờ và lấy lại lock trước khi trả về |
| **Notify/signal** | Thông báo cho một hoặc nhiều thread đang chờ rằng trạng thái có thể đã thay đổi |
| **Lost wakeup** | Thông báo xảy ra vào thời điểm không có waiter được ghi nhận, khiến thread sau đó ngủ dù điều kiện đã đúng |
| **Spurious wakeup** | Wait kết thúc dù không có notify tương ứng hoặc không thể suy ra điều kiện đã đúng |
| **Mesa-style semantics** | Thread được đánh thức chỉ trở thành runnable; nó phải cạnh tranh lấy lock và kiểm tra lại predicate |

**Condition variable không lưu trạng thái nghiệp vụ thay cho chương trình.** Predicate nằm trong dữ liệu dùng chung; condition variable chỉ hỗ trợ chờ và đánh thức. Một lần notify không tự chứng minh điều kiện đã đúng.

## 2. Condition variable và predicate là hai thứ khác nhau

Giả sử một worker cần lấy công việc từ queue. Điều kiện thực sự cần là:

~~~text
predicate: queue không rỗng
~~~

Queue và số phần tử của nó là trạng thái nghiệp vụ. Condition variable là cơ chế để worker ngủ khi queue rỗng và được báo khi producer thêm công việc.

| Thành phần | Vai trò |
|---|---|
| **Shared state** | Dữ liệu chứa trạng thái thật, ví dụ queue, counter hoặc cờ hoàn tất |
| **Predicate** | Quy tắc xác định thread có thể tiếp tục hay chưa |
| **Mutex** | Bảo vệ thao tác đọc/ghi shared state và phối hợp với wait |
| **Condition variable** | Cho phép thread chờ thay đổi và nhận thông báo |

Ví dụ:

~~~text
shared:
    queue
    mutex
    not_empty_condition

worker:
    lock(mutex)
    while queue is empty:
        wait(not_empty_condition, mutex)
    item = queue.pop()
    unlock(mutex)
    process(item)
~~~

Worker không chờ vì “condition variable có giá trị true”. Nó chờ vì predicate `queue is empty` chưa cho phép lấy việc. Sau khi được đánh thức và lấy lại mutex, worker kiểm tra predicate đó trên trạng thái mới nhất theo hợp đồng đồng bộ.

## 3. Vì sao phải kiểm tra predicate trong vòng lặp `while`?

Đây là quy tắc quan trọng nhất khi dùng condition variable:

~~~text
lock(mutex)
while not predicate:
    wait(condition, mutex)
use_shared_state()
unlock(mutex)
~~~

Không nên thay vòng lặp bằng một lần kiểm tra `if` rồi mặc định rằng thread được đánh thức có thể tiếp tục.

### 3.1. Spurious wakeup

Một số API condition variable cho phép **spurious wakeup**: wait có thể trả về dù không có notify tương ứng. Điều này có thể xuất phát từ cách triển khai runtime/OS, tín hiệu, hoặc chính sách đánh thức. Ngay cả khi một API cụ thể không thường tạo spurious wakeup, code portable và an toàn vẫn nên kiểm tra predicate trong vòng lặp.

Nếu dùng `if`, thread có thể tiếp tục khi điều kiện vẫn sai:

~~~text
lock(mutex)
if queue is empty:
    wait(condition, mutex)
item = queue.pop()       // có thể queue vẫn rỗng
unlock(mutex)
~~~

Điều đó có thể dẫn tới truy cập dữ liệu không hợp lệ, lỗi logic hoặc crash.

### 3.2. Một notify có thể đánh thức nhiều waiter cạnh tranh cùng trạng thái

Giả sử queue đang rỗng và có ba worker chờ. Producer thêm một item rồi notify một worker. Trong một số API hoặc tình huống, nhiều waiter có thể trở nên runnable; một worker lấy item trước, những worker còn lại lấy lại mutex sau và thấy queue đã rỗng.

Do đó, kể cả khi waiter được đánh thức bởi notify hợp lệ, predicate vẫn có thể sai vào thời điểm nó lấy lại lock. Vòng `while` đưa thread trở lại trạng thái chờ.

### 3.3. Wait chỉ báo “hãy kiểm tra lại”

Một cách hiểu chính xác là:

> Wait trả về nghĩa là thread có cơ hội kiểm tra lại trạng thái dưới lock; nó không phải bằng chứng rằng predicate đã đúng.

Đây là lý do condition variable thường được gọi là cơ chế **wait on a predicate**, thay vì một biến boolean tự thay đổi giá trị.

## 4. Wait phối hợp nhả lock và ngủ như thế nào?

### 4.1. Bài toán nếu nhả lock và ngủ thành hai thao tác rời

Giả sử worker làm:

1. Khóa mutex.
2. Kiểm tra queue rỗng.
3. Nhả mutex.
4. Gọi sleep.

Có một khoảng đua giữa bước 3 và bước 4. Producer có thể thêm item và notify trong khoảng đó, khi worker chưa thật sự đăng ký chờ. Worker sau đó ngủ và không nhận được thông báo đã xảy ra. Đây là **lost wakeup**.

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant P as Producer
    W->>W: Kiểm tra queue rỗng dưới mutex
    W->>W: Unlock mutex
    P->>P: Thêm item
    P->>P: Notify
    W->>W: Bắt đầu sleep sau notify
    Note over W: Worker có thể ngủ dù queue đã có item
~~~

### 4.2. Wait nguyên tử theo giao thức condition variable

API condition variable phối hợp việc **nhả mutex và đăng ký/ngủ trên condition variable** như một thao tác nguyên tử theo hợp đồng của API. Nhờ đó, producer tuân thủ cùng mutex không thể chen vào khoảng trống giữa kiểm tra predicate và việc waiter trở thành waiter đã đăng ký.

Trình tự khái quát:

1. Waiter khóa mutex.
2. Waiter kiểm tra predicate.
3. Nếu predicate sai, waiter gọi wait.
4. Wait atomically nhả mutex và đưa waiter vào cơ chế chờ.
5. Producer lấy mutex, thay đổi shared state và notify theo giao thức.
6. Waiter được đánh thức, cạnh tranh lấy lại mutex.
7. Wait chỉ trả về sau khi waiter đã lấy lại mutex.
8. Waiter kiểm tra predicate lần nữa.

~~~mermaid
sequenceDiagram
    participant W as Waiter
    participant CV as Condition variable
    participant P as Producer
    W->>W: Lock mutex
    W->>W: Predicate false
    W->>CV: wait(condition, mutex)
    Note over W,CV: Atomically unlock + register/block
    P->>P: Lock cùng mutex
    P->>P: Cập nhật shared state
    P->>CV: Notify
    P->>P: Unlock mutex
    CV-->>W: Đánh thức waiter
    W->>W: Reacquire mutex
    W->>W: Recheck predicate
~~~

Điểm nguyên tử là ranh giới giữa nhả lock và việc trở thành waiter, theo giao thức của condition variable. Nó không có nghĩa toàn bộ wait, notify và cập nhật dữ liệu là một giao dịch nguyên tử duy nhất.

## 5. Quy tắc phối hợp giữa mutex, predicate và notify

Một mẫu phổ biến:

~~~text
waiter:
    lock(mutex)
    while not predicate(shared_state):
        condition.wait(mutex)
    consume_or_read(shared_state)
    unlock(mutex)

notifier:
    lock(mutex)
    update(shared_state)
    condition.notify_one()
    unlock(mutex)
~~~

Các nguyên tắc:

- Đọc và ghi predicate dưới cùng mutex hoặc một giao thức đồng bộ tương đương.
- Wait phải nhả và lấy lại đúng lock theo hợp đồng API.
- Cập nhật shared state trước khi thông báo theo mẫu thông dụng.
- Waiter luôn kiểm tra predicate sau khi lấy lại lock.
- Không dựa vào notify để lưu một sự kiện cho waiter đến sau.

### 5.1. Có phải luôn notify khi đang giữ mutex?

Nhiều API cho phép notify khi đang giữ mutex hoặc sau khi đã nhả mutex. Cả hai cách có thể đúng nếu shared state được cập nhật và đồng bộ đúng. Notify sau khi unlock có thể tránh đánh thức waiter rồi để nó lập tức block trên mutex đang bị notifier giữ; nhưng nếu sắp xếp sai, có thể làm thay đổi hành vi/lifetime của condition variable.

Điều quan trọng là:

1. Cập nhật predicate dưới lock.
2. Thực hiện notify theo hợp đồng API.
3. Bảo đảm condition variable và mutex còn sống trong suốt thời gian waiter/notifier sử dụng.

Một số thư viện khuyến nghị notify trong lock hoặc ngoài lock vì hiệu năng/độ dễ hiểu. Hãy theo tài liệu của API cụ thể, nhưng không thay đổi thứ tự bảo vệ shared state.

### 5.2. Có thể dùng atomic predicate không?

Một số thiết kế dùng atomic state và condition variable. Khi đó cần một giao thức cẩn thận để tránh lost wakeup giữa việc kiểm tra atomic và đăng ký wait. Chỉ đổi biến predicate thành atomic không tự giải quyết khoảng đua. Nếu API cung cấp wait-on-address/atomic-wait, hãy dùng giao thức tương ứng; nếu dùng condition variable truyền thống, cách đơn giản và dễ kiểm chứng nhất là bảo vệ predicate bằng cùng mutex.

## 6. Notify one và notify all

### 6.1. Notify one

`notify_one`/`signal` đánh thức một waiter đang chờ, nếu có. Nó phù hợp khi một thay đổi trạng thái tạo thêm một đơn vị công việc và chỉ cần một worker tiếp tục.

Ví dụ, producer thêm một item vào queue:

~~~text
lock(mutex)
queue.push(item)
not_empty.notify_one()
unlock(mutex)
~~~

Một worker được đánh thức, lấy mutex và có thể lấy item. Nếu không có waiter, notify thường không được lưu thành một “token” để worker tương lai nhận; worker tương lai phải kiểm tra predicate trực tiếp.

### 6.2. Notify all

`notify_all`/`broadcast` đánh thức mọi waiter đang chờ trên condition variable. Nó phù hợp khi một thay đổi có thể làm predicate của nhiều waiter cùng đúng, hoặc khi trạng thái toàn cục thay đổi như shutdown.

Ví dụ:

~~~text
lock(mutex)
shutdown = true
not_empty.notify_all()
not_full.notify_all()
unlock(mutex)
~~~

Mọi worker đang chờ có cơ hội thức dậy, lấy mutex và thấy `shutdown == true` để thoát.

### 6.3. Đánh đổi của notify all

Nếu có nhiều waiter nhưng chỉ một item, tất cả có thể thức dậy, tranh mutex rồi phần lớn quay lại ngủ. Hiện tượng này có thể tạo **thundering herd**: nhiều thread được đánh thức dù chỉ một số ít có thể làm việc.

| Lựa chọn | Khi phù hợp | Chi phí/rủi ro |
|---|---|---|
| **notify_one** | Một thay đổi chỉ cần một waiter tiến triển | Có thể không đủ nếu nhiều loại predicate/waiter cần được đánh thức |
| **notify_all** | Shutdown, thay đổi trạng thái ảnh hưởng nhiều waiter | Nhiều thread thức dậy và tranh lock không cần thiết |

Không nên chọn notify theo cảm tính. Hãy xem predicate của waiter nào có thể trở thành true sau thay đổi và liệu một waiter được đánh thức có thể tiếp tục tạo tiến triển cho những waiter khác hay không.

## 7. Ví dụ đầy đủ: producer-consumer với bounded queue

Một queue có giới hạn dung lượng cần hai điều kiện:

- `not_empty`: queue có ít nhất một item để consumer lấy.
- `not_full`: queue còn chỗ để producer thêm item.

~~~text
shared:
    queue
    capacity
    mutex
    not_empty
    not_full
    shutdown = false

producer(item):
    lock(mutex)
    while queue.size == capacity and not shutdown:
        wait(not_full, mutex)

    if shutdown:
        unlock(mutex)
        return cancelled

    queue.push(item)
    notify_one(not_empty)
    unlock(mutex)
    return success

consumer():
    lock(mutex)
    while queue.empty and not shutdown:
        wait(not_empty, mutex)

    if queue.empty and shutdown:
        unlock(mutex)
        return end_of_stream

    item = queue.pop()
    notify_one(not_full)
    unlock(mutex)
    return item
~~~

### 7.1. Vì sao có hai condition variable?

Producer chờ queue có chỗ trống; consumer chờ queue có item. Hai nhóm waiter có predicate khác nhau. Tách condition variable giúp đánh thức đúng nhóm cần quan tâm và giảm việc worker thức dậy rồi nhận ra predicate của mình vẫn sai.

Có thể dùng một condition variable chung nếu giao thức được thiết kế đúng, nhưng khi đó thường phải broadcast hoặc chấp nhận đánh thức nhầm nhóm waiter. Hai condition variable giúp biểu đạt ý nghĩa rõ ràng hơn.

### 7.2. Shutdown phải đánh thức cả hai phía

Khi hệ thống dừng, producer có thể đang chờ queue not full và consumer có thể đang chờ queue not empty. Nếu chỉ đặt `shutdown = true` mà không notify, các thread có thể ngủ mãi. Vì vậy shutdown thường cập nhật state dưới mutex rồi broadcast cả hai condition variable.

### 7.3. Queue rỗng khi shutdown có ý nghĩa gì?

Ví dụ trên chọn chính sách: consumer tiếp tục lấy item còn tồn tại; khi queue rỗng và shutdown đã bật thì trả `end_of_stream`. Một hệ thống khác có thể bỏ các item còn lại hoặc drain queue theo timeout. Đây là chính sách nghiệp vụ, cần được thể hiện trong predicate và logic sau wait.

## 8. Mesa semantics và Hoare semantics

Condition variable có thể được mô tả theo hai mô hình lịch sử:

### 8.1. Hoare-style semantics

Trong mô hình Hoare, khi notifier signal, quyền thực thi được chuyển ngay cho một waiter theo quy tắc của monitor; waiter có thể giả định điều kiện vừa được bảo đảm tại thời điểm chuyển giao. Notifier có thể tiếp tục sau đó.

### 8.2. Mesa-style semantics

Trong mô hình Mesa, notify chỉ làm waiter trở thành runnable. Notifier tiếp tục chạy; waiter phải cạnh tranh lấy mutex sau đó. Khi waiter lấy được lock, trạng thái có thể đã thay đổi lần nữa.

Nhiều condition variable API hiện đại có hành vi gần với Mesa semantics. Đây là lý do vòng `while` kiểm tra predicate là quy tắc thiết yếu.

| Đặc điểm | Hoare-style | Mesa-style |
|---|---|---|
| Sau signal | Waiter được trao quyền thực thi theo monitor semantics | Waiter chỉ được đánh thức/runnable |
| Trạng thái khi waiter chạy | Điều kiện được bảo đảm theo handoff protocol | Có thể đã thay đổi trước khi waiter lấy lock |
| Kiểm tra lại predicate | Mô hình cổ điển có thể dùng invariant mạnh hơn | Phải kiểm tra lại bằng vòng lặp |
| Tính phổ biến trong API hiện đại | Ít gặp hơn | Phổ biến |

Ngay cả khi một API có semantics đặc biệt, viết theo predicate loop thường dễ bảo trì và chống được các tình huống đánh thức không bảo đảm điều kiện.

## 9. Timed wait: chờ có thời hạn

Một thread không phải lúc nào cũng nên chờ vô hạn. **Timed wait** cho phép chờ tới một deadline hoặc timeout:

~~~text
lock(mutex)
deadline = monotonic_now() + timeout

while not predicate:
    result = wait_until(condition, mutex, deadline)
    if result == timeout and not predicate:
        unlock(mutex)
        return timeout

use_shared_state()
unlock(mutex)
~~~

### 9.1. Timeout không chứng minh predicate sai

Một wait có thể trả về do timeout đúng lúc predicate vừa thay đổi. Hoặc waiter có thể được đánh thức nhưng mất thời gian chờ lock tới khi deadline đã qua. Vì vậy phải kiểm tra predicate dưới lock sau khi wait trả về, kể cả khi kết quả báo timeout.

### 9.2. Dùng deadline thay vì cộng timeout lặp lại

Nếu vòng lặp gặp spurious wakeup nhiều lần, mỗi lần cộng thêm toàn bộ timeout có thể khiến tổng thời gian chờ dài hơn dự kiến. Nên tính deadline một lần rồi mỗi lần wait dùng thời gian còn lại.

### 9.3. Clock monotonic

Nếu API cho phép chọn clock, deadline timeout thường nên dựa trên **monotonic clock** thay vì wall clock có thể nhảy do đồng bộ thời gian hoặc người dùng chỉnh đồng hồ. Quy tắc cụ thể phụ thuộc API và nền tảng.

## 10. Cancellation, shutdown và lifetime của condition variable

### 10.1. Cancellation khi đang wait

Một waiter có thể bị yêu cầu dừng khi đang chờ. Runtime/API cần quy định:

- Wait có thể bị interrupt/cancel không?
- Khi cancel, mutex có được reacquire trước khi cleanup không?
- Có callback/cleanup handler nào phải chạy?
- Ai bảo đảm waiter không còn sử dụng condition variable sau khi object chứa nó bị hủy?

Không nên tự giả định cancellation có thể xảy ra tại mọi thời điểm hoặc mutex luôn ở trạng thái nào đó khi API trả về. Cần tuân thủ hợp đồng của runtime/OS cụ thể.

### 10.2. Shutdown là một predicate, không chỉ là notify

Thông báo đánh thức không lưu ý định shutdown. State như `shutdown = true` phải được ghi vào shared state; waiter kiểm tra state sau khi thức dậy và quyết định thoát.

~~~text
lock(mutex)
shutdown = true
condition.notify_all()
unlock(mutex)
~~~

Nếu chỉ gọi notify mà không cập nhật `shutdown`, waiter thức dậy có thể thấy predicate cũ vẫn sai và ngủ lại.

### 10.3. Không hủy condition variable khi còn waiter

Condition variable và mutex phải còn sống trong suốt thời gian thread có thể wait, notify hoặc reacquire lock. Hủy object đồng bộ khi còn waiter là lỗi vòng đời và có thể gây undefined behavior, crash hoặc deadlock tùy API.

Một quy trình shutdown thường cần:

1. Công bố trạng thái dừng.
2. Notify tất cả waiter liên quan.
3. Chờ worker thoát/join hoặc xác nhận không còn waiter.
4. Sau đó mới hủy condition variable, mutex và shared state.

## 11. Nhiều predicate và nhiều nhóm waiter

Một monitor hoặc object có thể bảo vệ nhiều điều kiện:

- Queue không rỗng.
- Queue không đầy.
- Công việc hoàn tất.
- Tài nguyên được mở khóa.
- Hệ thống đang shutdown.

Có thể dùng một hay nhiều condition variable tùy nhóm waiter và cách thay đổi state. Khi chọn, cần xem:

- Waiter nào có predicate nào?
- Một state transition có thể làm bao nhiêu predicate đúng?
- Notify một waiter có đủ tạo tiến triển không?
- Có nguy cơ đánh thức nhầm nhóm rồi tất cả ngủ lại không?
- Có thể xảy ra starvation nếu luôn đánh thức cùng một nhóm?

Ví dụ một thread chờ `queue_not_empty`, thread khác chờ `queue_not_full`. Nếu producer thêm item, chỉ nhóm consumer cần được đánh thức. Nếu consumer lấy item, nhóm producer cần được đánh thức. Khi shutdown, cả hai nhóm cần được đánh thức.

### 11.1. Một condition variable cho nhiều predicate

Có thể dùng một CV chung cho nhiều điều kiện, nhưng `notify_one` có thể đánh thức waiter có predicate vẫn sai trong khi waiter cần thiết khác tiếp tục ngủ. Nếu dùng một CV chung, có thể cần `notify_all` hoặc một thiết kế đảm bảo chọn đúng waiter. Tách CV theo ý nghĩa predicate thường làm giao thức rõ hơn.

### 11.2. Notify không chọn waiter theo predicate

Condition variable thường không hiểu nội dung predicate của từng waiter. Nó chỉ biết danh sách waiter. Scheduler hoặc implementation có thể chọn waiter theo chính sách riêng; ứng dụng không nên giả định notify sẽ đánh thức thread “đúng nhất” trừ khi API có hợp đồng cụ thể.

## 12. Condition variable khác semaphore, event và sleep

Các primitive đồng bộ có thể cùng giúp thread chờ nhưng mang semantics khác nhau:

| Primitive | Trạng thái được lưu? | Cách dùng điển hình |
|---|---|---|
| **Condition variable** | Không lưu notification như token; predicate nằm trong shared state | Chờ predicate dưới mutex |
| **Semaphore** | Có bộ đếm permit/token | Chờ số lượng tài nguyên hoặc sự kiện tích lũy |
| **Manual-reset event** | Có trạng thái signaled/nonsignaled được giữ cho tới khi reset | Nhiều waiter có thể tiếp tục khi event đang signaled |
| **Auto-reset event** | Giữ trạng thái signal và thường giải phóng một waiter theo API | Báo một sự kiện cho một waiter |
| **Sleep/timer** | Thời gian chờ | Tạm dừng thread tới một thời điểm/khoảng thời gian |
| **Future/promise** | Trạng thái hoàn tất và kết quả/lỗi | Chờ kết quả của một công việc bất đồng bộ |

### 12.1. Condition variable không phải event có nhớ

Nếu producer notify khi không có waiter, condition variable thường không giữ notification cho waiter tới sau. Một semaphore hoặc event có trạng thái có thể giữ token/signal theo semantics riêng. Vì vậy nếu yêu cầu là “sự kiện xảy ra trước khi consumer bắt đầu chờ vẫn phải được ghi nhận”, cần lưu trạng thái hoặc dùng primitive có semantics lưu sự kiện.

### 12.2. Semaphore có thể thay cho một số queue condition

Trong producer-consumer, semaphore đếm số item có sẵn và semaphore khác đếm số slot trống có thể phù hợp. Nhưng nếu cần kiểm tra nhiều predicate phức tạp trên shared state, condition variable cùng mutex có thể dễ diễn đạt hơn.

### 12.3. Sleep không đồng bộ với predicate

Mẫu “kiểm tra biến rồi sleep 10 ms” không bảo đảm không bỏ lỡ thay đổi trạng thái, đồng thời thêm độ trễ tùy chu kỳ polling. Sleep chỉ chờ thời gian, không thiết lập giao thức nguyên tử giữa kiểm tra và đăng ký chờ.

## 13. Lost wakeup: nguyên nhân và cách phòng tránh

### 13.1. Lost wakeup là gì?

Lost wakeup xảy ra khi notifier thay đổi state và gửi notify vào lúc waiter chưa được đăng ký chờ; waiter sau đó đi ngủ mà không kiểm tra lại state đúng cách. Kết quả là predicate đã đúng nhưng waiter vẫn ngủ, có thể chờ vô hạn.

### 13.2. Ba điều kiện thường dẫn tới lỗi

- Waiter kiểm tra predicate ngoài lock hoặc không đồng bộ với notifier.
- Waiter nhả lock rồi mới đăng ký chờ bằng một thao tác riêng.
- Notifier thay đổi predicate/notify mà không tuân theo giao thức lock hoặc atomic wait tương ứng.

### 13.3. Cách phòng tránh

Với condition variable truyền thống:

1. Bảo vệ predicate bằng mutex.
2. Waiter kiểm tra predicate khi đang giữ mutex.
3. Nếu sai, gọi wait API thực hiện atomically unlock-and-wait.
4. Notifier lấy cùng mutex, cập nhật predicate.
5. Notifier notify theo giao thức.
6. Waiter lấy lại mutex và kiểm tra predicate trong `while`.

Nếu dùng atomic wait hoặc futex-like primitive, phải dùng đúng protocol so sánh giá trị và đăng ký ngủ của API đó. Không trộn nửa giao thức mutex/CV với nửa giao thức atomic wait mà không có chứng minh đồng bộ.

## 14. Deadlock và các lỗi khi dùng condition variable

### 14.1. Chờ trong khi giữ một lock khác

Một thread có thể giữ mutex A rồi wait trên condition variable dùng mutex B. Trong khi đó notifier cần mutex A để cập nhật predicate. Nếu waiter không nhả A, notifier không thể tiến triển và waiter không bao giờ được notify.

### 14.2. Notify trước khi cập nhật state

Nếu notifier gửi notify trước rồi mới cập nhật predicate mà không có giao thức đồng bộ rõ ràng, waiter có thể thức dậy, thấy predicate sai và ngủ lại; sau đó state đổi nhưng không còn notify nào. Mẫu thông dụng là cập nhật state dưới mutex trước, rồi notify.

### 14.3. Quên kiểm tra điều kiện sau wait

Nếu code dùng `if` thay vì `while`, waiter có thể tiếp tục khi predicate vẫn sai do spurious wakeup, cạnh tranh waiter hoặc thay đổi state khác.

### 14.4. Notify sai condition variable

Nếu producer thay đổi predicate của nhóm waiter A nhưng chỉ notify CV của nhóm B, waiter A có thể ngủ vô hạn. Cần lập bảng mapping giữa mỗi predicate, CV và các state transition có thể làm predicate đó đúng.

### 14.5. Hủy object đồng bộ quá sớm

Nếu condition variable hoặc mutex bị hủy khi waiter vẫn còn chờ hoặc notifier còn sử dụng, hành vi có thể không xác định theo API. Phải hoàn tất shutdown và join waiter trước khi hủy.

## 15. Ví dụ: chờ tác vụ hoàn tất

Giả sử một thread khởi chạy tác vụ nền và muốn chờ kết quả:

~~~text
shared:
    mutex
    completed_condition
    completed = false
    result
    error

worker:
    value, failure = do_work()

    lock(mutex)
    result = value
    error = failure
    completed = true
    completed_condition.notify_all()
    unlock(mutex)

caller:
    lock(mutex)
    while not completed:
        wait(completed_condition, mutex)

    if error exists:
        outcome = error
    else:
        outcome = result
    unlock(mutex)
~~~

Predicate `completed` bảo vệ quyền đọc `result` và `error`. Caller chỉ đọc kết quả sau khi đã lấy lại mutex và xác nhận task hoàn tất. Nếu chỉ notify mà không đặt `completed = true`, caller có thể thức dậy rồi ngủ lại.

Nếu chỉ có một caller chờ, `notify_one` có thể đủ. Nếu nhiều caller đang chờ cùng một completion state, `notify_all` thường phù hợp vì tất cả đều có thể đọc kết quả.

## 16. Chẩn đoán và quan sát condition variable

Khi một thread bị treo hoặc hệ thống giảm throughput, hãy kiểm tra:

| Câu hỏi | Dấu hiệu cần tìm |
|---|---|
| Thread đang chờ predicate nào? | Queue empty, queue full, completed, shutdown hay resource available |
| Predicate được bảo vệ bằng lock nào? | Waiter và notifier có dùng cùng giao thức không |
| State có được cập nhật trước notify không? | Log thứ tự update/notify |
| Wait có dùng vòng lặp không? | Có kiểm tra lại predicate sau mỗi lần return không |
| Có lost wakeup không? | Predicate đúng nhưng waiter vẫn ngủ |
| Có notify nhầm nhóm không? | CV được notify có tương ứng predicate vừa đổi không |
| Có deadlock không? | Lock owner đang chờ lock khác hoặc chờ chính waiter |
| Có thundering herd không? | Nhiều waiter thức dậy nhưng phần lớn quay lại ngủ |
| Có starvation không? | Một waiter liên tục không được chọn hoặc không tiến triển |
| Shutdown có hoàn chỉnh không? | Waiter đã được broadcast và join trước khi destroy chưa |

### 16.1. Log state transition

Trong môi trường cần chẩn đoán, có thể ghi nhận:

- ID của condition variable hoặc monitor.
- Predicate trước và sau state transition.
- Số waiter đang chờ nếu runtime cung cấp.
- Thread/task phát notify và loại notify.
- Thời điểm wait bắt đầu, kết thúc hoặc timeout.
- Thời gian chờ lock sau khi được đánh thức.

Không nên log mỗi lần polling hoặc mỗi lần wakeup với tần suất quá cao trong production nếu logging làm thay đổi timing và tạo thêm contention. Có thể dùng tracing có sampling hoặc bộ đếm tổng hợp.

### 16.2. Phân biệt wakeup latency và lock contention

Một waiter có thể được notify đúng lúc nhưng vẫn phải chờ lâu để reacquire mutex vì notifier hoặc thread khác đang giữ lock. Khi đo, cần tách:

- Thời gian từ notify tới khi thread trở thành runnable.
- Thời gian chờ scheduler cấp CPU.
- Thời gian chờ lấy lại mutex.
- Thời gian từ khi lấy lock tới khi predicate cho phép tiến triển.

Điều này giúp xác định vấn đề nằm ở scheduler, lock contention hay logic predicate.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Condition variable lưu trạng thái true/false.” | Predicate nằm trong shared state; CV chỉ hỗ trợ chờ và đánh thức. |
| “Notify nghĩa là điều kiện đã đúng.” | Notify chỉ báo trạng thái có thể thay đổi; waiter phải kiểm tra lại. |
| “Wait trả về thì có thể dùng dữ liệu ngay.” | Wait thường trả về sau khi reacquire lock; vẫn phải kiểm tra predicate. |
| “Dùng if là đủ.” | Cần while để xử lý spurious wakeup và cạnh tranh giữa các waiter. |
| “Notify được lưu cho thread tới sau.” | CV thường không lưu notification như token; state phải được lưu riêng. |
| “Wait có thể unlock rồi sleep bằng hai lệnh bất kỳ.” | Cần thao tác atomically unlock-and-wait để tránh lost wakeup. |
| “Notify all luôn an toàn và tốt hơn.” | Có thể gây thundering herd và lock contention. |
| “Notify one luôn đánh thức waiter phù hợp nhất.” | CV thường không hiểu predicate riêng của từng waiter. |
| “Chỉ cần atomic predicate là không có lost wakeup.” | Cần protocol atomic wait/compare-and-block đúng; atomic đơn lẻ chưa đủ. |
| “Sleep định kỳ tương đương condition wait.” | Sleep không phối hợp nguyên tử với predicate và có thể tăng latency. |
| “Condition variable thay thế mutex.” | Mutex bảo vệ state; CV phối hợp chờ/đánh thức theo state đó. |
| “Hủy object đồng bộ khi shutdown flag đã bật là đủ.” | Phải bảo đảm không còn waiter/notifier sử dụng object trước khi destroy. |

## 18. Cách tư duy về chờ theo điều kiện

~~~text
       SHARED STATE + PREDICATE
                |
          LOCK MUTEX
                |
       PREDICATE ĐÃ ĐÚNG?
          /         \
        Có           Không
        |              |
   Tiếp tục dùng     WAIT(CV, MUTEX)
   shared state         |
        |        Atomically unlock + sleep
        |              |
        |          NOTIFY / WAKE
        |              |
        |        Reacquire mutex
        |              |
        +------ RECHECK PREDICATE
                       |
                Lặp nếu còn sai
~~~

Condition variable không phải nơi lưu điều kiện. **Predicate là sự thật mà chương trình cần kiểm tra; mutex bảo vệ trạng thái dùng để tính predicate; condition variable cho phép thread chờ mà không busy-wait và được đánh thức khi trạng thái có thể đã thay đổi.** Wait phải phối hợp nhả lock và ngủ theo giao thức nguyên tử, sau đó reacquire lock và kiểm tra predicate trong vòng lặp.

Khi thiết kế cơ chế chờ, hãy xác định **predicate chính xác là gì, ai cập nhật nó, lock nào bảo vệ, state transition nào cần notify, nên đánh thức một hay tất cả waiter, và shutdown/cancellation kết thúc lifetime của waiter ra sao**. Làm rõ các điểm này giúp tránh lost wakeup, spurious-wakeup bugs, deadlock và thundering herd trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
