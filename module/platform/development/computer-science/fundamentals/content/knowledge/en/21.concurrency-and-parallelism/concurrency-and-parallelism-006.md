# Semaphore, biến điều kiện và phối hợp tiến triển

Giả sử một nền tảng học tập phải chấm hàng nghìn bài nộp. Có **tám kết nối** tới dịch vụ chấm bài, một hàng đợi chứa những bài chưa được xử lý và nhiều worker cùng hoạt động. Ba câu hỏi xuất hiện ngay:

1. Làm sao không có quá tám worker đồng thời sử dụng dịch vụ có giới hạn kết nối?
2. Worker chưa có bài cần làm phải **đợi** như thế nào, thay vì liên tục kiểm tra hàng đợi và đốt CPU?
3. Khi có bài mới, khi hệ thống ngừng nhận việc hoặc khi một worker gặp lỗi, làm sao những worker đang đợi vẫn có cơ hội **tiến triển**?

**Semaphore** giải quyết một lớp vấn đề về số suất sử dụng tài nguyên hoặc tín hiệu sẵn có. **Biến điều kiện (condition variable)** giúp tác vụ đợi **một điều kiện trên trạng thái dùng chung**, đồng thời phối hợp với mutex để tránh bỏ lỡ thay đổi. Cả hai có thể hỗ trợ khả năng tiến triển, nhưng bản thân không tự bảo đảm hệ thống không deadlock, không starvation hay luôn hoàn thành công việc.

Đây là bài **“Semaphore, biến điều kiện và phối hợp tiến triển”**, thuộc chương **Đồng thời và song song** trong mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta sẽ kết nối các cấu trúc đồng bộ với mô hình trạng thái, bất biến, đồ thị chờ, thuật toán hàng đợi, hệ điều hành, mạng, cơ sở dữ liệu và ví dụ Python thực hành. Mục tiêu không chỉ biết dùng acquire(), release(), wait() và notify(), mà còn biết **vì sao một cách phối hợp đúng**, **điều gì có thể khiến nó đứng yên** và **làm sao kiểm chứng**.

## 1. Nền tảng: đồng thời, song song và trạng thái chia sẻ

### 1.1. Đồng thời không đồng nghĩa song song

**Concurrency (đồng thời)** là việc nhiều hoạt động có vòng đời chồng lấn, có thể xen kẽ. **Parallelism (song song)** là việc nhiều thao tác thật sự được thực thi cùng lúc, chẳng hạn trên những core CPU khác nhau.

~~~text
Một core, hai tác vụ đồng thời:
Thời gian ->
Tác vụ A: [A1]    [A2]      [A3]
Tác vụ B:     [B1]     [B2]

Hai core, hai tác vụ song song:
Core 1:  [A1][A2][A3]
Core 2:  [B1][B2][B3]
~~~

Một chương trình có semaphore và condition vẫn có thể chạy trên một core. **Đồng bộ cần thiết vì các hoạt động có thể xen kẽ và tác động tới trạng thái chung**, không chỉ vì chúng cùng chạy trên hai core.

### 1.2. Dữ liệu chia sẻ và race condition

Cho một bộ đếm ban đầu bằng 0. Hai luồng đều thực hiện phép đọc–tăng–ghi:

~~~text
A đọc count=0
B đọc count=0
A tính 1, ghi count=1
B tính 1, ghi count=1
~~~

Sau hai lần tăng, kết quả vẫn là 1. Đây là ví dụ **lost update**, một race condition do các thao tác không được phối hợp như một đơn vị nguyên tử.

Một **mutex** có thể ngăn các luồng tuân thủ cùng khóa đồng thời đi vào vùng cập nhật. Nhưng khi phải **đợi điều kiện** như “hàng đợi có dữ liệu” hoặc “còn suất trống”, giữ mutex và chờ thụ động là chưa đủ: có thể chặn chính luồng cần sửa trạng thái để giải phóng điều kiện đó.

### 1.3. Trạng thái và điều kiện tiến triển

Hãy mô hình hóa một hàng đợi hữu hạn kích thước C:

\[
0\leq q\leq C,
\]

với q là số phần tử hiện có.

- Producer chỉ được thêm khi \(q<C\).
- Consumer chỉ được lấy khi \(q>0\).
- Khi \(q=C\), producer có thể phải chờ consumer.
- Khi \(q=0\), consumer có thể phải chờ producer.

Hai điều kiện \(q<C\) và \(q>0\) là **predicate trên trạng thái**, không phải bản thân thông báo. Việc signal/notify chỉ giúp một tác vụ đang đợi có **cơ hội kiểm tra lại predicate**.

### 1.4. Safety và liveness

Một thiết kế đồng thời thường cần kiểm tra hai nhóm tính chất:

**Safety (tính an toàn):** Điều không được phép **không bao giờ xảy ra**. Ví dụ:

- Không có quá tám kết nối được mượn đồng thời.
- Không lấy phần tử từ queue rỗng.
- Không ghi đè dữ liệu mà không có đồng bộ.
- Không release semaphore nhiều hơn số permit được sở hữu theo hợp đồng.

**Liveness (khả năng tiến triển):** Điều cần xảy ra **cuối cùng có cơ hội xảy ra**, với những giả định thích hợp. Ví dụ:

- Khi producer thêm việc và consumer được scheduler chạy, consumer có thể lấy việc.
- Worker không chờ vô hạn khi hệ thống đã shutdown.
- Các tác vụ không kẹt trong chu trình chờ nhau.

Không phải cứ safety đúng là liveness đúng. Có thể viết một chương trình **không bao giờ đọc queue rỗng**, đơn giản vì consumer ngủ vĩnh viễn. Nó an toàn theo một bất biến nhưng **không phục vụ công việc**.

### 1.5. Bốn câu hỏi cho mọi primitive đồng bộ

1. **Đại lượng gì được bảo vệ?** Một biến, một queue, một tập kết nối hay một điều kiện?
2. **Ai có quyền thay đổi?** Luồng/process nào cập nhật trạng thái?
3. **Ai chờ và chờ điều gì?** Chờ lock, permit, predicate, sự kiện hay kết quả I/O?
4. **Điều gì đánh thức và cho phép tiến triển?** Release, notify, timeout, cancellation, shutdown hoặc dữ liệu mới?

Nếu chưa trả lời được, thêm semaphore hay condition thường chỉ khiến chương trình khó hiểu hơn.

## 2. Semaphore là gì?

Một **counting semaphore** duy trì một bộ đếm logic đại diện cho số permit đang khả dụng theo giao thức. Hai thao tác căn bản thường được gọi là **wait/P/down/acquire** và **signal/V/up/release**.

### 2.1. Mô hình permit

Giả sử semaphore khởi đầu với 3 permit:

~~~text
Ban đầu: available = 3

Worker A acquire -> available = 2
Worker B acquire -> available = 1
Worker C acquire -> available = 0

Worker D acquire -> phải chờ / không thành công ngay

Worker B release -> permit được trả; D có thể tiến triển
~~~

Một giao thức đúng phải bảo đảm việc kiểm tra permit và trừ permit **được đồng bộ**. Nếu hai luồng cùng thấy available=1 và đều tự trừ theo phép đọc–ghi không nguyên tử, cả hai có thể tin rằng mình được cấp permit cuối. Primitive semaphore thực sự xử lý bước này.

### 2.2. Định nghĩa mô hình đơn giản

Với S là số permit khả dụng, một mô hình lý tưởng có:

\[
S\geq 0.
\]

- **acquire:** nếu S>0, giảm S đi một và tiếp tục; nếu S=0, chờ theo chính sách.
- **release:** trả một permit hoặc giúp một waiter phù hợp tiến triển theo giao thức triển khai.

Trong vài định nghĩa semaphore kinh điển, số đếm nội bộ có thể được biểu diễn âm để mã hóa số waiter; mô hình \(S\geq0\) ở đây chỉ mô tả **số permit khả dụng ở tầng API**, không khẳng định cách lưu nội bộ của mọi implementation.

Không phải semaphore nào cũng có giới hạn trên tự động: một **counting semaphore không bounded** có thể cho phép release nhiều lần làm tăng số đếm theo API. Nếu một semaphore đại diện cho tài nguyên thật hữu hạn, cần kiểm soát ownership và số permit.

### 2.3. Counting semaphore và binary semaphore

- **Counting semaphore:** có nhiều permit, ví dụ tối đa 8 kết nối đang được sử dụng.
- **Binary semaphore:** chỉ biểu diễn một suất theo mô hình 0/1, có thể sử dụng cho một số dạng đồng bộ hoặc tín hiệu.

Một binary semaphore có thể trông giống mutex khi giới hạn chỉ một tác vụ, nhưng **không nên xem chúng hoàn toàn tương đương**. Mutex có thể có khái niệm **chủ sở hữu lock**, chỉ cho chính luồng sở hữu release, và hỗ trợ cơ chế như priority inheritance tùy OS. Semaphore ở một số API cho phép một tác vụ release permit để đánh thức một tác vụ khác dù không phải bên acquire ban đầu.

### 2.4. Semaphore giới hạn tài nguyên

Trong Python:

~~~python
import threading


capacity = threading.BoundedSemaphore(value=3)


def use_limited_service(operation):
    with capacity:
        return operation()
~~~

Nếu nhiều thread cùng gọi use_limited_service, semaphore giúp giới hạn **số thread đồng thời vào phạm vi** xuống tối đa ba, giả sử mọi đường sử dụng tài nguyên đều tuân thủ cùng semaphore.

Hàm operation() ở đây được truyền từ bên gọi; nó có thể là I/O, tính toán hoặc code khác. **Semaphore không tự giới hạn thời gian chạy**, không tự đặt timeout mạng và không đảm bảo operation là thread-safe bên trong phạm vi có tới ba tác vụ.

### 2.5. BoundedSemaphore và lỗi release quá mức

Python threading.BoundedSemaphore kiểm tra số permit khi release để phát hiện một số trường hợp release vượt giá trị ban đầu.

~~~python
import threading


sem = threading.BoundedSemaphore(1)
assert sem.acquire(blocking=False)

sem.release()

# sem.release() lần nữa sẽ là lỗi:
# Có thể phát sinh ValueError do vượt giá trị ban đầu.
~~~

Ví dụ không thực thi dòng release thứ hai. Dù một semaphore thông thường có thể chấp nhận nó, **không được release tùy tiện** nếu semaphore đại diện cho quyền sử dụng hữu hạn.

### 2.6. Semaphore không chứa dữ liệu của queue

Semaphore có thể báo “có một suất / một công việc”, nhưng không tự lưu **công việc là gì**, không tự bảo vệ một list khi nhiều luồng cùng sửa nó và không tự đảm bảo một lần release tương ứng đúng một phần tử.

Mẫu queue dùng semaphore thường cần **thêm cấu trúc dữ liệu** và cơ chế đồng bộ bảo vệ queue. Nếu bộ đếm permit và số phần tử queue bị lệch do lỗi hoặc cancellation, consumer có thể được đánh thức mà không có dữ liệu để lấy.

## 3. Acquire, release, timeout và ownership

### 3.1. Acquire blocking và nonblocking

~~~python
import threading


sem = threading.Semaphore(1)

first = sem.acquire(blocking=False)
assert first

second = sem.acquire(blocking=False)
assert second is False

sem.release()
~~~

- Lần đầu có permit nên thành công.
- Lần hai không còn permit và vì nonblocking nên trả False.
- Chỉ **một** acquire thành công, do đó chỉ **một** release tương ứng.

### 3.2. Acquire có timeout

~~~python
import threading


def run_with_slot(sem, task) -> bool:
    acquired = sem.acquire(timeout=0.5)
    if not acquired:
        return False

    try:
        task()
        return True
    finally:
        sem.release()
~~~

Trong đoạn này, timeout chỉ giới hạn **thời gian đợi permit**, không phải thời gian chạy task(). Nếu task() mất 30 giây, permit có thể bị giữ 30 giây.

Khi acquire trả False, code **không gọi release**. Khi task() lỗi, finally trả permit rồi exception tiếp tục lan truyền.

### 3.3. Giới hạn thời gian giữ permit

Nếu cần **deadline toàn bộ nghiệp vụ**, còn phải đặt timeout hoặc cơ chế cancel cho operation được thực hiện bên trong. Không thể chỉ viết acquire(timeout=0.5) rồi kết luận tổng thời gian thực thi sẽ dưới 0.5 giây.

Ngoài ra, việc cancel một thao tác từ xa không chứng minh phía kia chưa thực hiện tác dụng phụ. Ví dụ timeout khi gửi yêu cầu thanh toán cần idempotency và đối soát, không chỉ trả semaphore.

### 3.4. Không giữ permit lâu hơn mục đích

Ví dụ không hiệu quả:

~~~python
with db_semaphore:
    rows = read_rows_from_db()
    slow_transform_rows(rows)
    call_other_http_service(rows)
~~~

Nếu semaphore giới hạn **số truy vấn DB đồng thời** và việc transform/call HTTP không cần cùng quota, giữ permit suốt hai việc sau làm giảm thông lượng.

Một cách tách phạm vi nếu hợp đồng cho phép:

~~~python
with db_semaphore:
    rows = read_rows_from_db()

processed = slow_transform_rows(rows)
call_other_http_service(processed)
~~~

**Cảnh báo:** Nếu đây là một transaction cần snapshot nhất quán hoặc lock bảo vệ trạng thái, không tự thu hẹp chỉ để tăng tốc rồi phá tính đúng nghiệp vụ. Phân biệt **permit quota** với **lock dữ liệu/transaction**.

### 3.5. Permit không nhất thiết gắn với một object duy nhất

Một semaphore đếm “tối đa N thao tác đồng thời” mà không gắn mỗi permit với một kết nối cụ thể. Nó không tự phân phối connection instance số 1, 2 hay 3. Nếu cần pool thực sự, phải kết hợp với cấu trúc quản lý object và quy tắc borrow/return.

Một lỗi hay gặp là acquire semaphore thành công nhưng code lấy object từ pool theo một đường không được đồng bộ, tạo race hoặc dùng một connection hai lần. **Quota và quyền sở hữu object là hai trách nhiệm khác nhau.**

## 4. Mutex và semaphore: so sánh trong thực hành

| Đặc điểm | Mutex/Lock | Counting semaphore |
| --- | --- | --- |
| Ý tưởng chính | Cho một tác vụ vào critical section theo khóa | Cấp tối đa N permit cho các tác vụ |
| Giới hạn đồng thời thông thường | 1 | Từ 0 đến N theo cấu hình |
| Bảo vệ read–modify–write | Phù hợp khi mọi tác vụ tuân thủ lock | Chỉ phù hợp như bảo vệ độc quyền nếu mô hình là 1 permit và giao thức đúng |
| Dùng để giới hạn connection | Có thể quá chặt | Thường phù hợp |
| Có thể biểu diễn “có sẵn việc” | Không trực tiếp | Có, theo giao thức cấp tín hiệu |
| Quyền release của thread khác | Phụ thuộc loại lock/API | Phụ thuộc API; nhiều semaphore dùng để báo giữa tác vụ |
| Có bảo đảm FIFO/fairness? | Không mặc nhiên | Không mặc nhiên |
| Có tự bảo vệ cấu trúc queue? | Nếu dùng để bao mọi truy cập | Không, trừ khi thiết kế phối hợp đặc biệt |
| Có tự chống deadlock? | Không | Không |

**Chọn primitive theo bất biến cần giữ**, không chỉ theo cảm giác “mutex chậm hơn semaphore” hoặc “semaphore hiện đại hơn lock”. Một semaphore N=1 thường vẫn không có mọi bảo đảm về ownership mà mutex chuyên dụng cung cấp.

## 5. Biến điều kiện (condition variable) là gì?

**Condition variable** hỗ trợ luồng chờ cho tới khi **một predicate của trạng thái chia sẻ** trở thành đúng. Thường nó được dùng cùng một **mutex**. Điều quan trọng là **condition variable không phải bản thân điều kiện** và không tự lưu giá trị nghiệp vụ cần kiểm tra.

Ví dụ, một consumer chỉ được lấy hàng khi queue không rỗng:

\[
P(queue)\equiv |queue|>0.
\]

Producer thêm phần tử, rồi gửi thông báo cho những consumer đang chờ. Consumer thức dậy phải **kiểm tra lại** P trong khi giữ mutex.

### 5.1. Ba thành phần tách biệt

1. **Shared state:** queue chứa các phần tử, số slot còn trống, cờ shutdown.
2. **Mutex:** bảo vệ việc đọc/ghi state và predicate.
3. **Condition variable:** cho phép wait và notify gắn với việc thay đổi trạng thái được bảo vệ.

~~~text
                   Mutex bảo vệ
        +--------------------------------+
        | queue = [...]                  |
        | closed = false                 |
        | predicate: queue có phần tử?   |
        +--------------------------------+
                 ^              |
                 |              | state đổi
             kiểm tra           v
            predicate       notify condition
                 ^              |
                 |              v
             waiter thức dậy, lấy mutex,
             kiểm tra lại predicate
~~~

Chỉ gọi notify() mà **không sửa state** thường không giúp consumer làm được việc: nó có thể thức dậy, thấy queue rỗng rồi lại đợi.

### 5.2. Giao thức wait của condition

Một thao tác wait trong giao thức condition thường:

1. Được gọi khi thread **đang giữ mutex liên quan**.
2. Nhả mutex **một cách nguyên tử cùng việc bước vào cơ chế chờ** theo hợp đồng primitive, để các thread khác có thể cập nhật state.
3. Đợi thông báo, timeout, đánh thức ngoài dự kiến hoặc một nguyên nhân khác theo API.
4. **Tái acquire mutex trước khi trả về**, rồi caller kiểm tra lại predicate.

Tính nguyên tử của hành động **nhả mutex và đăng ký đợi** là mấu chốt để tránh “khe hở” giữa kiểm tra điều kiện và thực sự ngủ.

### 5.3. Ví dụ Python: condition và queue đơn giản

~~~python
import threading


items = []
condition = threading.Condition()


def produce(item):
    with condition:
        items.append(item)
        condition.notify()


def consume():
    with condition:
        condition.wait_for(lambda: len(items) > 0)
        return items.pop(0)
~~~

Trong Python, một Condition có lock liên quan; nếu không truyền lock, nó tạo và quản lý một lock theo quy tắc của thư viện. Khối with condition acquire và release lock liên quan.

- Producer thêm phần tử **khi giữ lock**, rồi notify.
- Consumer dùng wait_for để kiểm tra predicate và chờ; khi predicate đúng, nó tiếp tục trong phạm vi lock.
- Consumer lấy phần tử **khi vẫn giữ lock**, giúp tránh hai consumer cùng lấy một phần tử trong cùng queue.

Ví dụ là một queue tối giản để minh họa cơ chế, không có shutdown, giới hạn dung lượng hoặc timeout. Thực tế Python cung cấp **queue.Queue** với cơ chế đồng bộ đã được đóng gói.

### 5.4. wait_for không tự thay thế hợp đồng dữ liệu

Nếu predicate chỉ là len(items)>0, consumer có thể thức dậy khi có phần tử nhưng **không chắc phần tử hợp lệ nghiệp vụ**. Có thể cần kiểm tra kiểu, trạng thái job hoặc quyền truy cập sau khi lấy dữ liệu.

Ngoài ra wait_for không phải một bộ thực thi công việc độc lập: nó chỉ hỗ trợ đợi một predicate. Mỗi nơi thay đổi state liên quan phải phối hợp với lock/condition phù hợp.

### 5.5. Bảng khác biệt condition và semaphore

| Câu hỏi | Semaphore | Condition variable |
| --- | --- | --- |
| Trừu tượng chính | Số permit hoặc tín hiệu được tích lũy theo giao thức | Chờ predicate của trạng thái được bảo vệ |
| Có lưu số thông báo đã phát? | Có thể qua số permit tăng bởi release | Notify thường không được giữ để phát sau |
| Có tự bảo vệ một queue? | Không | Condition đi với lock bảo vệ queue |
| Waiter khi được đánh thức có chắc điều kiện đúng? | Có permit nếu acquire hoàn tất thành công theo giao thức | Không; phải kiểm tra lại predicate |
| Dùng khi nào? | Giới hạn N thao tác, token tài nguyên, đếm job với giao thức đúng | Chờ queue không rỗng/không đầy, trạng thái job, cờ shutdown |
| Có yêu cầu lock khi notify? | Không phải cùng mô hình API | Thường thao tác dưới lock bảo vệ predicate, theo giao thức condition |
| Có bảo đảm fairness? | Không mặc nhiên | Không mặc nhiên |

Một semaphore có thể được dùng để đếm job có sẵn; condition thường linh hoạt hơn khi có **nhiều predicate** như queue có việc, còn chỗ hoặc cần shutdown.

## 6. Tại sao phải dùng vòng while quanh wait?

### 6.1. Predicate có thể không còn đúng khi thread chạy tiếp

Giả sử hai consumer C1, C2 đang chờ. Producer thêm một item rồi notify_all:

~~~text
queue ban đầu = []

C1: chờ queue không rỗng
C2: chờ queue không rỗng

P: thêm item X, notify_all
C1: lấy lock trước, pop X
C2: lấy lock sau, queue lại rỗng
~~~

Nếu C2 tin rằng “được notify nghĩa là có item dành riêng”, nó có thể pop từ queue rỗng. C2 phải **kiểm tra lại điều kiện**, và tiếp tục wait nếu cần.

### 6.2. Spurious wakeup

Trong nhiều mô hình condition variable, một luồng có thể thức dậy mà **không có notify tương ứng** theo kỳ vọng của lập trình viên. Đây thường gọi là **spurious wakeup**; API chuẩn có thể cho phép.

Vì vậy mẫu đúng:

~~~python
with condition:
    while not predicate():
        condition.wait()

    use_shared_state()
~~~

Mẫu dễ sai:

~~~python
with condition:
    if not predicate():
        condition.wait()

    # Sai nếu cứ giả định sau wait điều kiện luôn đúng.
    use_shared_state()
~~~

Hàm wait_for(predicate) giúp viết mẫu lặp một cách thuận tiện, nhưng vẫn phải sử dụng **return và predicate** phù hợp khi có timeout.

### 6.3. Mesa và Hoare semantics

Trong tài liệu về monitor/condition variable, có các mô hình đáng phân biệt:

- **Hoare-style monitor**: tín hiệu có thể được mô tả bằng việc chuyển quyền thực thi trực tiếp cho waiter theo quy tắc monitor cổ điển; trạng thái predicate khi báo thường được kiểm soát chặt ở thời điểm chuyển giao.
- **Mesa-style condition**: notify làm waiter trở thành **có khả năng chạy**, không bắt buộc người gửi nhường lock ngay; trước khi waiter chạy, các thread khác có thể sửa state.

Những API condition phổ biến trong thực hành thường cần **recheck predicate**; đây là quy tắc an toàn ngay cả khi không cần học hết lịch sử các mô hình monitor.

Không nên viết “notify giao một phần tử cho thread đang chờ”. Nó **báo có thể đã có thay đổi**; quyền lấy phần tử vẫn phải tuân theo mutex và trạng thái thực tế.

### 6.4. notify một waiter hay notify_all?

- **notify()** trong Python cố đánh thức một waiter theo giao thức và phiên bản thư viện. Không nên dựa vào **thứ tự FIFO cố định** hoặc một người nhận được chọn theo tên.
- **notify_all()** đánh thức tất cả waiter hiện có; chúng lần lượt cạnh tranh lock và kiểm tra predicate.

Ví dụ khi thêm một item vào queue, notify một consumer thường đủ nếu chỉ cần một consumer lấy item đó. Khi trạng thái thay đổi theo cách có thể cho **nhiều waiter khác nhau** tiến triển, notify_all có thể phù hợp.

Tuy vậy notify_all có thể gây **thundering herd**: nhiều thread thức dậy, tranh lock, nhưng đa số lại ngủ. Chọn phương pháp theo **predicate, số điều kiện khác nhau và tính đúng**, sau đó mới tối ưu.

### 6.5. Không dùng notify để thay thế cập nhật state

Một mẫu sai:

~~~python
with condition:
    condition.notify()
    # Chưa thêm item; waiter có thể thức dậy và chờ tiếp.
~~~

Notify không tự làm queue chứa dữ liệu. Nếu mục tiêu báo rằng queue có phần tử, hãy **thay state rồi notify dưới giao thức khóa đúng**.

Một mẫu rõ:

~~~python
with condition:
    items.append(new_item)
    condition.notify()
~~~

Việc gọi notify khi giữ lock theo giao thức này giúp trạng thái được công bố đồng bộ. Waiter thường chỉ có thể tiếp tục qua vùng bảo vệ khi producer release lock.

## 7. Lost wakeup: lỗi kiểm tra rồi ngủ không nguyên tử

**Lost wakeup** là tình huống một thông báo xảy ra khi phía chờ chưa thực sự bước vào cơ chế đợi, khiến nó có thể ngủ vô thời hạn dù điều kiện đã đúng.

### 7.1. Kịch bản sai

Giả sử code giả kiểm tra queue ngoài lock:

~~~text
C: thấy queue rỗng
C: chuẩn bị đi ngủ

P: thêm item X
P: notify condition, lúc ấy chưa có waiter nào

C: bắt đầu wait thực sự
C: ngủ dù queue đã có X
~~~

Nếu không có lượt cập nhật nào nữa, C có thể chờ mãi. Vấn đề không chỉ là “notify tới trước” mà là **kiểm tra predicate và đăng ký chờ không phối hợp nguyên tử với cập nhật state**.

### 7.2. Giao thức đúng giải quyết khe hở

~~~text
C: acquire mutex
C: kiểm tra queue rỗng
C: condition.wait():
       nhả mutex và đăng ký wait theo thao tác phối hợp
P: acquire mutex
P: thêm item X
P: notify condition
P: release mutex
C: thức dậy, acquire mutex
C: kiểm tra lại queue, thấy X
~~~

Producer không thể chèn thay đổi giữa “consumer kiểm tra predicate dưới lock” và “consumer nhả lock/đăng ký wait” theo cách làm mất điều kiện, nếu mọi thao tác tuân thủ cùng cơ chế monitor.

Nếu producer sửa queue **ngoài mutex**, tính đúng của giao thức bị phá; không thể vá bằng notify_all gọi thêm một lần.

### 7.3. Predicate là nguồn chân lý, notification chỉ là tín hiệu

Một thông báo có thể bị mất nếu chưa có người chờ. Điều đó **không nhất thiết là lỗi**: nếu trạng thái đã đổi thành đúng, consumer đến sau sẽ kiểm tra predicate và không cần ngủ.

~~~text
P: acquire lock
P: thêm item X; notify (chưa ai chờ)
P: release lock

C: acquire lock
C: kiểm tra queue -> đã có X
C: không wait; lấy X
~~~

Điểm quan trọng là **trạng thái tồn tại độc lập với notification**. Không cần cố lưu lại mọi notification của condition variable như một hàng đợi sự kiện.

### 7.4. Một predicate bị sai cũng có thể làm waiter treo

~~~python
with condition:
    while len(items) == 1:
        condition.wait()
~~~

Nếu ý định là “đợi cho tới khi queue không rỗng”, predicate trên là sai: khi items rỗng, code không đợi và có thể pop thất bại. Nếu ý định là “đợi tới khi có chính xác một phần tử”, code lại không mô tả đúng điều kiện. Phải ghi rõ **điều kiện tiếp tục**, ví dụ while not items hoặc wait_for(lambda: bool(items)).

## 8. Producer–consumer với condition variable

### 8.1. Queue không giới hạn: mô hình tối giản

~~~python
import threading


class WorkQueue:
    def __init__(self):
        self._items = []
        self._condition = threading.Condition()

    def put(self, item):
        with self._condition:
            self._items.append(item)
            self._condition.notify()

    def take(self):
        with self._condition:
            while not self._items:
                self._condition.wait()
            return self._items.pop(0)
~~~

Những bất biến:

- _items chỉ được sửa khi giữ lock liên quan đến _condition.
- take chỉ pop khi queue không rỗng.
- put thêm dữ liệu rồi thông báo có thay đổi.
- take nhả lock trong thời gian wait, để put có thể đi vào.

**Hạn chế:** Queue là list với pop(0), có chi phí dịch chuyển phần tử và có thể chậm khi queue lớn. Không có capacity, shutdown hoặc cancellation. Khi production, deque hoặc queue.Queue thường phù hợp hơn.

### 8.2. Vì sao không busy-wait?

Một giải pháp kém:

~~~python
while not items:
    pass
item = items.pop(0)
~~~

Vấn đề:
- Có thể tiêu tốn CPU không cần thiết.
- Truy cập state không đồng bộ.
- Không ngăn nhiều consumer cùng pop.
- Không bảo đảm nhìn thấy thay đổi theo mô hình bộ nhớ của ngôn ngữ/runtime.
- Có thể làm producer khó giành thời gian chạy trong những cấu hình không phù hợp.

Condition.wait cho phép thread **đợi thay đổi thay vì quay vòng kiểm tra liên tục**, đồng thời đi cùng mutex bảo đảm kiểm tra và cập nhật state có kỷ luật.

### 8.3. Thuật toán hàng đợi được dùng thế nào?

Một queue lưu được nhiều phần tử cần một cấu trúc dữ liệu:

- List Python với pop(0): loại phần tử đầu có thể tốn O(n) do dịch chuyển.
- collections.deque với popleft(): thường O(1) cho thao tác loại đầu.
- Ring buffer: lưu trong mảng có capacity cố định, dùng chỉ số head/tail.
- Concurrent queue chuyên dụng: có primitive đồng bộ hoặc thuật toán lock-free.

**Condition variable không quyết định cấu trúc dữ liệu**, và độ phức tạp thao tác queue không tự biến thành O(1) chỉ nhờ có lock.

## 9. Bounded buffer: phối hợp producer và consumer khi dung lượng hữu hạn

Giả sử queue chỉ chứa tối đa C=4 công việc. Ngoài điều kiện “consumer không được lấy khi rỗng”, ta có thêm “producer không được thêm khi đầy”.

\[
0\leq q\leq C.
\]

Hai predicate:

\[
canTake\iff q>0,\qquad
canPut\iff q<C.
\]

Để xử lý đúng, producer cần có cách đợi **canPut**, consumer đợi **canTake**, và cả hai phải phối hợp khi trạng thái thay đổi.

### 9.1. Hai condition variable, một mutex

Một cấu trúc phổ biến là dùng:

- Một mutex bảo vệ queue và những biến liên quan.
- Condition **not_empty** cho consumer.
- Condition **not_full** cho producer.

Hai condition cùng dùng **một lock** để mọi predicate được đánh giá nhất quán.

~~~text
                 Shared state dưới mutex
        +----------------------------------+
        | queue, capacity, closed          |
        +----------------------------------+
                    /           \
                   /             \
            not_empty          not_full
          consumer đợi       producer đợi
          queue có item      queue còn chỗ
~~~

Lưu ý tên condition variable chỉ diễn tả **ý nghĩa mà lập trình viên gán cho nó**. Nó không tự đo queue length.

### 9.2. Cài đặt Python với deque

~~~python
import threading
from collections import deque


class BoundedWorkQueue:
    def __init__(self, capacity: int):
        if capacity <= 0:
            raise ValueError("capacity phải dương")

        self._capacity = capacity
        self._items = deque()
        self._closed = False
        self._mutex = threading.Lock()
        self._not_empty = threading.Condition(self._mutex)
        self._not_full = threading.Condition(self._mutex)

    def put(self, item) -> None:
        with self._not_full:
            while len(self._items) >= self._capacity and not self._closed:
                self._not_full.wait()

            if self._closed:
                raise RuntimeError("queue đã đóng")

            self._items.append(item)
            self._not_empty.notify()

    def take(self):
        with self._not_empty:
            while not self._items and not self._closed:
                self._not_empty.wait()

            if not self._items:
                raise EOFError("queue đóng và đã hết item")

            item = self._items.popleft()
            self._not_full.notify()
            return item

    def close(self) -> None:
        with self._mutex:
            self._closed = True
            self._not_empty.notify_all()
            self._not_full.notify_all()
~~~

### 9.3. Giải thích từng đường đi

**put:**
1. Acquire mutex thông qua _not_full.
2. Nếu queue đầy và chưa đóng, wait. wait nhả mutex trong lúc ngủ.
3. Sau mỗi lần thức dậy, kiểm tra lại cả dung lượng và trạng thái đóng.
4. Nếu đã đóng, từ chối ghi; nếu chưa, thêm item.
5. Notify một consumer đang chờ _not_empty.

**take:**
1. Acquire mutex qua _not_empty.
2. Nếu queue rỗng và chưa đóng, wait.
3. Nếu queue rỗng sau khi đóng, báo EOFError theo hợp đồng bài này.
4. Nếu vẫn có item, lấy một item rồi notify producer chờ _not_full.

**close:**
1. Đánh dấu closed trong mutex.
2. Notify tất cả waiter ở cả hai condition.
3. Không xóa những item còn lại, để consumer có thể lấy hết trước khi nhận EOF.

### 9.4. Vì sao hai Condition dùng cùng lock?

Vì _capacity, _items và _closed là một trạng thái logic thống nhất. Nếu dùng hai lock độc lập nhưng không có giao thức phối hợp, có thể xuất hiện cập nhật không được nhìn đồng bộ hoặc race giữa kiểm tra và sửa queue.

Ví dụ, một producer đang thêm item và một consumer đang lấy item cần tuân theo **cùng một bất biến về q**. Sử dụng một mutex cho state chung giúp những thay đổi được tuần tự hóa ở phạm vi thích hợp.

### 9.5. Vì sao close phải notify_all?

Nếu queue đang rỗng, nhiều consumer có thể chờ _not_empty. Nếu queue đang đầy, nhiều producer có thể chờ _not_full. Khi close:

- Consumer phải có cơ hội thức dậy để nhận biết **không còn dữ liệu mới** sau khi dữ liệu còn lại được lấy hết.
- Producer phải có cơ hội thức dậy để nhận biết **không còn được phép put**.

Chỉ thay _closed=True nhưng quên notify có thể khiến waiter **không bao giờ kiểm tra lại _closed**, nếu không có tác động nào khác. Đây là một lỗi **liveness**, mặc dù state đã đúng.

### 9.6. Ví dụ sử dụng có kết thúc

~~~python
queue = BoundedWorkQueue(capacity=2)

queue.put("job-A")
queue.put("job-B")

assert queue.take() == "job-A"

queue.close()

assert queue.take() == "job-B"

try:
    queue.take()
except EOFError:
    pass
else:
    raise AssertionError("Cần báo kết thúc khi đã drain xong")

try:
    queue.put("job-C")
except RuntimeError:
    pass
else:
    raise AssertionError("Không được put sau close")
~~~

Ví dụ chạy trong một thread nên không kiểm tra lịch chạy đồng thời, nhưng minh họa **hợp đồng đóng và drain**. Kiểm thử đồng thời cần chạy producer và consumer độc lập, có deadline và khẳng định không mất/trùng item.

### 9.7. Giới hạn của mẫu

- Chưa cung cấp timeout cho put/take.
- Không có ưu tiên công việc.
- Không lưu công việc bền vững qua crash.
- Không có xác nhận xử lý thành công; take chỉ có nghĩa **đã lấy khỏi queue**.
- Một consumer lấy job rồi crash có thể làm job bị mất nếu không có giao thức retry.
- Không có chính sách ghi khi producer đã bắt đầu put nhưng shutdown xảy ra đồng thời ngoài giao thức cụ thể.

Nếu yêu cầu **at-least-once delivery**, phải có hệ thống lưu trữ, ack/requeue và định danh công việc. Condition chỉ phối hợp các thread trong bộ nhớ, không tự tạo transaction queue.

## 10. Bounded buffer với semaphore: mô hình kinh điển

Một mô hình khác dùng ba primitive:

- **empty_slots:** counting semaphore khởi đầu bằng C, đếm số ô trống.
- **filled_slots:** counting semaphore khởi đầu bằng 0, đếm số ô đã chứa item có thể lấy.
- **mutex:** bảo vệ cấu trúc dữ liệu buffer khi enqueue/dequeue.

### 10.1. Mã giả

~~~text
Khởi tạo:
    empty_slots = Semaphore(C)
    filled_slots = Semaphore(0)
    mutex       = Mutex()
    buffer      = queue rỗng

PRODUCER(item):
    acquire(empty_slots)
    acquire(mutex)
    enqueue(buffer, item)
    release(mutex)
    release(filled_slots)

CONSUMER():
    acquire(filled_slots)
    acquire(mutex)
    item = dequeue(buffer)
    release(mutex)
    release(empty_slots)
    return item
~~~

Đây là **mã giả kinh điển cho đường thành công**, giả định không có exception/cancellation giữa các bước và các thao tác queue dưới mutex tuân theo hợp đồng.

### 10.2. Bất biến về suất

Nếu không có tác vụ nào đang giữ tạm permit trong phần giữa các bước:

\[
empty\_slots+filled\_slots=C.
\]

Nhưng **trong khi tác vụ đang chạy giữa acquire và release**, công thức đơn giản đó có thể không đúng vì permit đã được acquire nhưng chưa được chuyển thành một permit ở semaphore kia.

Để phân tích chính xác trạng thái trung gian, phải tính cả:

- Ô trống đã được producer **đặt chỗ**.
- Item đã được enqueue nhưng tín hiệu filled_slots chưa được phát.
- Item đã được consumer **đặt quyền lấy** nhưng chưa dequeue.
- Ô được giải phóng nhưng chưa có release(empty_slots).

Vì vậy không nên assert mỗi thời điểm rằng hai semaphore cộng bằng C mà bỏ qua các **permit đang giữ trong đường xử lý**.

### 10.3. Vì sao acquire empty trước khi lấy mutex?

Nếu producer lấy mutex trước, rồi chờ empty_slots khi buffer đã đầy:

~~~text
Producer giữ mutex
    |
    v
Chờ empty_slots

Consumer cần mutex để dequeue và trả empty_slots
    |
    v
Consumer không thể lấy mutex
~~~

Hai tác vụ có thể rơi vào vòng chờ: producer giữ mutex chờ consumer lấy item; consumer cần mutex bị producer giữ. **Acquire permit trước, rồi mới acquire mutex** theo mã giả là một cách tránh deadlock cụ thể này.

Tương tự, consumer cần acquire filled_slots trước mutex, để producer còn vào được enqueue.

### 10.4. Vì sao mutex vẫn cần thiết?

Giả sử C=4, có hai producer và hai consumer. empty_slots có thể cho phép nhiều producer đi tiếp cùng lúc. Nó **chỉ giới hạn dung lượng**, không bảo đảm hai producer không cùng sửa chỉ số tail hoặc cấu trúc liên kết của buffer.

Mutex bảo vệ thao tác cập nhật queue. Với một queue concurrent chuyên dụng có giao thức khác, có thể dùng thuật toán riêng thay vì mutex ngoài; nhưng không thể bỏ mutex **chỉ vì đã có semaphore đếm slot**.

### 10.5. Điều gì xảy ra nếu enqueue gây exception?

Đường thành công ở mã giả chưa trả lời trường hợp:

~~~text
acquire(empty_slots) thành công
acquire(mutex) thành công
enqueue() thất bại
~~~

Nếu không xử lý, producer có thể quên trả mutex hoặc permit empty_slots, khiến hệ ngày càng kẹt.

Trong triển khai thật, cần:
- Dùng RAII/with/finally để nhả mutex.
- Nếu **chưa enqueue**, trả permit empty đã chiếm.
- Nếu **đã enqueue**, công bố filled_slots theo giao thức phù hợp.
- Định nghĩa rõ điểm enqueue được xem là **commit thành công**.
- Đề phòng exception trong chính callback ghi log hoặc notification.

Làm **exception safety** cho mô hình hai semaphore cần xác định trạng thái trung gian và trách nhiệm ở mọi bước. Một lớp queue chuẩn như queue.Queue của Python thường dễ dùng hơn nếu không có lý do phải tự hiện thực.

### 10.6. Dừng hệ thống bằng cách nào?

Nếu mọi consumer đang chờ filled_slots vì buffer rỗng, chỉ đặt biến closed=True **không đánh thức chúng**, vì acquire trên semaphore vẫn đợi permit.

Các lựa chọn cần có giao thức:

- Đưa các **poison-pill** (sentinel) cho consumer theo số lượng và chính sách rõ, nhưng sentinel phải được tính trong quota buffer và không va chạm dữ liệu hợp lệ.
- Dùng một signal/event shutdown riêng để phối hợp việc dừng, với khả năng ngắt hoặc wake waiter tương ứng.
- Dùng timeout acquire hữu hạn rồi kiểm tra trạng thái closed, chấp nhận độ trễ và chi phí wakeup.
- Dùng một queue abstraction hỗ trợ lifecycle/shutdown phù hợp phiên bản thư viện.

Một semaphore **không tự biết** hệ thống không còn producer. Liveness khi shutdown cần được **thiết kế**, không phải tự đến từ release permit.

## 11. Các tính chất cần chứng minh cho producer–consumer

Một cài đặt queue đúng cần hơn một lần chạy thành công. Có thể tổ chức lập luận bằng **bất biến** và **điều kiện tiến triển**.

### 11.1. Bất biến dung lượng

Với queue bounded dung lượng C:

\[
0\le |queue|\le C.
\]

**Cơ sở:** queue ban đầu rỗng, nên \(0\le0\le C\).

**Bước producer:** Chỉ append khi giữ mutex và biết \(|queue|<C\); sau append vẫn \(|queue|\le C\).

**Bước consumer:** Chỉ popleft khi giữ mutex và \(|queue|>0\); sau popleft vẫn không âm.

Nếu mọi thao tác cập nhật queue đều tuân theo giao thức, bất biến được duy trì. Đây là **safety proof** ở mức mô hình.

### 11.2. Không lấy phần tử không tồn tại

Consumer chỉ được pop sau khi predicate không rỗng được kiểm tra dưới mutex. Hai consumer không thể cùng pop một phần tử do thao tác được tuần tự hóa trong critical section.

Tuy nhiên **không lấy phần tử không tồn tại** khác với **không bỏ mất phần tử đã lấy nhưng chưa xử lý**. Nếu consumer crash sau khi pop, queue trong bộ nhớ không biết job đã thất bại. Với hệ có độ tin cậy cao, cần cơ chế ack và retry.

### 11.3. Tính tiến triển cần giả định

Giả sử queue có item, consumer chờ, producer đã notify, nhưng scheduler **không bao giờ cho consumer chạy**. Khi đó không có tiến triển, dù code condition đúng.

Một lập luận liveness thường cần nêu:

- Scheduler có mức công bằng thích hợp.
- Những tác vụ giữ mutex cuối cùng release.
- Không có vòng chờ deadlock.
- Producer/consumer không bị crash vô hạn.
- Notification và predicate tuân thủ giao thức.
- Công việc có thời gian xử lý hữu hạn nếu yêu cầu hoàn tất.

Do đó **condition + notify không tự chứng minh eventual completion vô điều kiện**.

### 11.4. Deadlock freedom chưa đủ cho starvation freedom

Một hệ có thể luôn có **một** worker chạy và giải phóng khóa, nên không bị deadlock, nhưng một worker ít ưu tiên có thể **chờ rất lâu**. Đó là starvation.

Để chứng minh **bounded waiting**, cần quy tắc rõ về thứ tự phục vụ, fairness của primitive hoặc thuật toán scheduling. Các primitive phổ biến không tự bảo đảm FIFO cho tất cả waiter.

### 11.5. Linearization point

Trong phân tích cấu trúc dữ liệu đồng thời, **linearizability** yêu cầu mỗi thao tác hoàn thành có thể được xem như xảy ra nguyên tử ở một thời điểm nào đó giữa invocation và response, đồng thời tôn trọng thứ tự thực đã quan sát.

Với queue dưới một mutex:
- **put** có thể được xem là có hiệu lực tại điểm append được bảo vệ.
- **take** có thể được xem là có hiệu lực tại điểm popleft được bảo vệ.

Đây là cách lập luận trực giác; một chứng minh đầy đủ cần xét API cụ thể, lỗi, close và thứ tự hoạt động. Đặc biệt, **tác vụ xử lý job sau take** không thuộc tính nguyên tử của thao tác lấy khỏi queue.

## 12. Timeout, deadline và chờ có điều kiện

### 12.1. Vì sao timeout cho wait cần predicate?

Một consumer có thể chờ 1 giây để nhận job:

~~~python
import threading


condition = threading.Condition()
items = []


def take_with_timeout(timeout: float):
    with condition:
        ready = condition.wait_for(
            lambda: len(items) > 0,
            timeout=timeout,
        )

        if not ready:
            return None

        return items.pop(0)
~~~

Hàm này dùng None làm ký hiệu timeout; vì vậy chỉ hợp lệ nếu **None không phải một item hợp lệ** theo hợp đồng. Nếu None có thể nằm trong queue, nên trả một kiểu kết quả riêng, tuple (success, item) hoặc ném một loại exception rõ ràng.

Một thread có thể thức dậy vài lần do notify/spurious nhưng predicate vẫn sai; wait_for tiếp tục đợi theo chính sách timeout mà API cung cấp.

### 12.2. Timeout không chứng minh sẽ không bao giờ có dữ liệu

Khi wait_for trả False, có thể **ngay sau khi nhả mutex** producer thêm một item. Do đó timeout diễn đạt **chưa quan sát predicate đúng trong khoảng chờ**, không phải một sự thật rằng nguồn dữ liệu đã chấm dứt.

Muốn kết luận “không còn dữ liệu”, cần trạng thái **closed/no-more-producers** được bảo vệ bởi cùng giao thức, chứ không tự dựa vào timeout.

### 12.3. Dùng deadline chung thay vì đặt lại timeout vô hạn

Một lỗi:

~~~text
while chưa đủ dữ liệu:
    wait(timeout=1 giây)

# Nếu mỗi giây đều thức dậy mà không có tiến triển,
# tổng thời gian có thể kéo dài vô hạn.
~~~

Nếu yêu cầu **tối đa D giây**, hãy tính deadline dựa trên đồng hồ đo khoảng thời gian **monotonic** phù hợp, rồi mỗi lần lặp đợi phần thời gian còn lại.

~~~python
import time


def wait_for_predicate(condition, predicate, total_timeout: float) -> bool:
    if total_timeout < 0:
        raise ValueError("timeout phải không âm")

    deadline = time.monotonic() + total_timeout

    with condition:
        while not predicate():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            condition.wait(timeout=remaining)

        return True
~~~

Đoạn này là mẫu nguyên lý. Nó giả định predicate đọc trạng thái được bảo vệ bởi lock của condition và **không tự block lâu**. Bản thân việc lấy lock trước khi bắt đầu đo trong ví dụ xảy ra sau khi đã tạo deadline, nên thời gian tranh lock được tính vào ngân sách; nhưng thời gian chạy đoạn code sau khi predicate đúng không nằm trong cam kết.

### 12.4. Điều cần xem khi timeout trùng lúc điều kiện chuyển đúng

Ranh giới timeout là một **race hợp lệ**: producer có thể thêm item gần chính xác thời điểm hết hạn. Hàm phải có một hợp đồng rõ về **điểm quan sát**: khi giữ lock, nếu predicate đúng thì lấy item; nếu hết hạn mà vẫn sai thì báo timeout.

Không tự ghép hai lần kiểm tra rời rạc ngoài lock rồi khẳng định một thứ tự tuyệt đối giữa sự kiện producer và deadline.

### 12.5. Hủy tác vụ phải làm waiter có đường thoát

Với thread đang chờ một condition vô hạn, chương trình không thể giả định chỉ set stopped=True ở ngoài lock là đủ. Cần:

1. Đặt cờ shutdown theo lock bảo vệ state.
2. Notify những waiter liên quan.
3. Để waiter kiểm tra điều kiện **stopped hoặc predicate** và rời vòng lặp.
4. Join/chờ thread kết thúc **ngoài mutex** để tránh tự gây deadlock.

Nếu wait đang bị chặn ở một primitive khác (semaphore, socket, I/O), phải có **cơ chế hủy riêng phù hợp primitive đó**.


## 13. Deadlock: nhiều tác vụ chờ nhau mà không tiến triển

Một chương trình có thể sử dụng mutex, semaphore và condition đúng từng API nhưng vẫn **deadlock** do quan hệ chờ giữa các tác vụ.

### 13.1. Chu trình chờ giữa hai mutex

~~~text
Thread A: giữ Lock X
Thread B: giữ Lock Y

A: chờ acquire Y
B: chờ acquire X
~~~

Trong trường hợp không có can thiệp, A và B chờ nhau. Cả hai đều không thực hiện đoạn code release lock.

Một biện pháp phổ biến là quy định **thứ tự acquire toàn cục**: mọi tác vụ cần cả X và Y phải lấy X trước Y, và nhả theo thứ tự ngược khi phù hợp.

### 13.2. Deadlock vì chờ condition khi giữ sai lock

Một consumer cần chờ producer cập nhật state, nhưng lại giữ một lock khác mà producer cần:

~~~text
C: acquire(resource_lock)
C: acquire(condition_lock)
C: wait(condition)
   -> chỉ nhả condition_lock
   -> vẫn giữ resource_lock

P: cần acquire(resource_lock) để tạo item
   -> bị C chặn
~~~

Condition.wait **chỉ nhả lock gắn với condition**, không tự nhả mọi lock khác mà thread đã lấy. Do đó tránh đợi condition trong lúc giữ lock không liên quan nếu luồng cần đánh thức cũng phải lấy lock ấy.

### 13.3. Lỗi đợi semaphore khi giữ mutex

Trong producer–consumer bounded buffer, một producer có thể chờ **empty_slots** trong khi giữ mutex mà consumer cần để dequeue:

~~~text
Producer: giữ mutex, chờ empty_slots
Consumer: có thể làm rỗng bớt buffer
          nhưng không lấy được mutex
~~~

Một thiết kế đúng thường acquire permit/quyền chờ trước rồi mới vào critical section, hoặc dùng condition.wait để **nhả đúng mutex trong lúc chờ**.

### 13.4. Bốn điều kiện Coffman trong mô hình cổ điển

Một mô hình kinh điển nêu bốn điều kiện cho deadlock tài nguyên:

1. **Mutual exclusion:** tài nguyên không chia sẻ tự do.
2. **Hold and wait:** giữ tài nguyên trong lúc chờ tài nguyên khác.
3. **No preemption:** không thể cưỡng bức thu hồi an toàn trong mô hình.
4. **Circular wait:** tồn tại chu trình chờ.

Thiết kế có thể phá một trong các điều kiện khi khả thi, ví dụ đặt thứ tự khóa, không chờ trong lúc giữ lock khác, hoặc dùng try-lock với rollback và backoff.

### 13.5. Deadlock, livelock, starvation và contention

| Hiện tượng | Dấu hiệu | Ví dụ |
| --- | --- | --- |
| Deadlock | Tập tác vụ cùng chờ, không tiến triển | Giữ khóa A chờ B, giữ B chờ A |
| Livelock | Vẫn thay đổi trạng thái nhưng không tạo tiến triển hữu ích | Hai bên liên tục nhường và thử lại cùng lúc |
| Starvation | Một tác vụ không được phục vụ trong thời gian rất dài | Waiter luôn bị tác vụ khác vượt qua |
| Contention | Cạnh tranh cùng khóa/permit, có thể vẫn tiến triển | Nhiều thread dùng một pool nhỏ |
| Convoying | Một tác vụ chậm kéo theo nhiều tác vụ cùng chờ | Mutex giữ lâu bởi worker chậm |
| Priority inversion | Tác vụ ưu tiên cao đợi tài nguyên do tác vụ ưu tiên thấp giữ | Thread thấp giữ lock, bị thread trung bình chiếm CPU |

Không phải mọi thời gian chờ dài là deadlock. Cần quan sát **đồ thị chờ**, ai đang giữ resource, thời gian giữ và điều kiện đánh thức.

### 13.6. Timeout không tự sửa deadlock ở mọi trường hợp

Một waiter có timeout có thể thoát sau thời gian chờ, giảm nguy cơ đợi vĩnh viễn. Nhưng nếu nó vẫn **giữ một tài nguyên khác** khi timeout, hoặc một thread khác không có timeout, toàn hệ có thể vẫn kẹt. Ngoài ra hủy một tác vụ giữa chừng cần đảm bảo **rollback/cleanup state và release đúng permit**.

Chọn timeout không thay thế một **giao thức thứ tự và ownership rõ ràng**.

## 14. Fairness, starvation và khả năng tiến triển mạnh hơn

### 14.1. “Một người sẽ chạy” khác “mọi người cuối cùng đều được chạy”

Giả sử có 100 worker tranh cùng một semaphore cho pool 4 kết nối. Tại mọi thời điểm hệ thống vẫn thực hiện công việc, nhưng một worker cụ thể có thể phải chờ lâu nếu thuật toán cấp permit không công bằng.

- **System-wide progress:** luôn có ai đó tiến triển.
- **Per-task progress:** một tác vụ được chỉ định cuối cùng tiến triển.
- **Bounded waiting:** thời gian hoặc số lượt bị vượt qua có một giới hạn theo hợp đồng.

Các tính chất này khác nhau. Một semaphore có thể hỗ trợ system-wide progress mà **không bảo đảm FIFO** hay bounded waiting.

### 14.2. Semaphore thường không bảo đảm FIFO

Nhiều API semaphore không cam kết luồng chờ lâu nhất được tiếp tục trước. Khi permit được trả, scheduler và cách triển khai quyết định ai chạy.

Nếu nghiệp vụ yêu cầu xử lý job theo thứ tự đến, chỉ sử dụng semaphore chưa đủ. Cần:

- Queue có ngữ nghĩa thứ tự rõ.
- Cơ chế chọn worker, cấp phát hoặc service discipline tương ứng.
- Cân nhắc ưu tiên, deadline và retry.
- Kiểm tra kết quả quan sát được thay vì suy từ thứ tự notify.

**Queue FIFO** cũng không tự làm **thời điểm hoàn tất** của các job tuân FIFO nếu có nhiều worker xử lý song song; job đến sau có thể hoàn thành trước.

### 14.3. Priority inversion và cơ chế giảm thiểu

Một luồng ưu tiên cao H cần lock do luồng ưu tiên thấp L giữ. Luồng ưu tiên trung bình M liên tục có CPU khiến L khó được chạy để nhả lock. H vì thế bị chậm, dù có ưu tiên cao.

Một số hệ/primitive hỗ trợ **priority inheritance** để tăng ưu tiên của L trong phạm vi thích hợp khi H chờ, giúp L sớm hoàn thành critical section. Đây là cơ chế tùy OS và primitive, không phải thuộc tính mặc định của mọi mutex hay semaphore.

Giảm phạm vi giữ lock và tránh I/O lâu trong critical section cũng là chiến lược quan trọng.

### 14.4. Thundering herd khi notify_all

Khi một item xuất hiện và có 50 consumer đang đợi, notify_all có thể đánh thức nhiều thread. Chỉ một thread lấy được item; những thread còn lại tranh lock rồi lại ngủ.

Đây là chi phí không cần thiết trong những trường hợp chỉ cần một waiter. Tuy vậy, notify_all có thể cần khi:

- Trạng thái shutdown khiến mọi waiter phải rời.
- Nhiều predicate khác nhau có thể đổi sang đúng.
- Một thay đổi cấp đủ tài nguyên cho nhiều waiter.
- Giao thức không thể xác định waiter cụ thể nào đủ điều kiện.

**Đúng trước, tối ưu sau**: không thay notify_all bằng notify nếu điều đó làm một số loại waiter chờ mãi trong hệ nhiều predicate.

### 14.5. Granularity của lock và semaphore

**Coarse-grained locking** bảo vệ một vùng lớn, dễ suy luận nhưng có thể tạo contention. **Fine-grained locking** giảm phạm vi cạnh tranh nhưng tăng số khóa, nguy cơ thứ tự khóa không nhất quán và độ khó kiểm chứng.

Với semaphore, tăng capacity có thể tăng thông lượng tới khi backend đạt giới hạn; vượt nữa có thể làm tăng latency, queueing hoặc lỗi. **Giá trị N phù hợp phải dựa vào năng lực tài nguyên, throughput và thời gian giữ permit**, không đoán từ số CPU core.

### 14.6. Định luật Little và số công việc đồng thời

Trong hệ ổn định theo các giả định của mô hình hàng đợi:

\[
L=\lambda W,
\]

với L là số công việc trung bình trong hệ, \(\lambda\) là throughput trung bình và W là thời gian trung bình một công việc ở trong hệ.

Nếu một công việc giữ permit để gọi dịch vụ mất trung bình 0,1 giây và hệ đạt 80 lời gọi/giây, số permit **đang bị chiếm trung bình** trong giai đoạn đó có thể xấp xỉ:

\[
80\times0{,}1=8.
\]

Điều này giúp ước lượng nhưng **không tự xác định capacity tối ưu**: cần thêm burst, phân phối latency đuôi, năng lực upstream, retry, head-of-line blocking và fairness.

## 15. Memory visibility và vì sao lock phải bảo vệ mọi truy cập liên quan

### 15.1. Không chỉ vấn đề hai thread sửa cùng lúc

Khi hai thread chia sẻ state, cần xem:

- **Atomicity:** Thao tác có thể bị xen kẽ không?
- **Visibility:** Một thread có thấy cập nhật của thread khác theo giao thức không?
- **Ordering:** Những thao tác trước/sau đồng bộ được quan sát theo thứ tự nào?

Một mutex và condition đúng API giúp xây dựng **quan hệ đồng bộ** giữa các thao tác liên quan trong các runtime có mô hình bộ nhớ tương ứng. Chỉ dùng notify ngoài protocol không thay thế việc bảo vệ state.

### 15.2. Ví dụ flag không đồng bộ

~~~text
Thread A:
    ready = true

Thread B:
    while not ready:
        pass
    use(data)
~~~

Trong ngôn ngữ/lập trình hệ thống có mô hình bộ nhớ rõ, nếu ready và data được truy cập không đồng bộ, điều này có thể tạo data race, đọc giá trị cũ hoặc hành vi không xác định tùy ngôn ngữ. Busy-loop cũng tiêu tốn CPU.

Một cách thiết kế tốt là:
- Lock bảo vệ ready và data, condition wait trên predicate ready.
- Hoặc dùng atomic biến trạng thái với memory ordering thích hợp khi thật sự cần mức thấp.

**Không thể chỉ thêm volatile ở mọi ngôn ngữ rồi coi như có mutex và condition.** volatile có ngữ nghĩa rất khác nhau trong C/C++, Java và các runtime khác.

### 15.3. GIL của CPython không phải hợp đồng đồng bộ ứng dụng

Trong những bản CPython có **Global Interpreter Lock**, GIL có thể hạn chế đồng thời thực thi bytecode Python trong một số môi trường. Nhưng không có bảo đảm tổng quát rằng toàn bộ nghiệp vụ đọc–sửa–ghi nhiều bước là nguyên tử hoặc không cần mutex.

Các thao tác I/O, extension, các runtime khác và cấu hình Python không GIL có thể làm mô hình thực thi khác đi. **Dùng primitive đồng bộ có hợp đồng rõ thay vì dựa vào chi tiết GIL.**

### 15.4. Condition predicate cần đọc dưới lock

Ví dụ sai về mặt protocol:

~~~python
if ready:
    process()

with condition:
    condition.wait()
~~~

Giữa kiểm tra ready và wait có thể có thay đổi khiến notification bị bỏ lỡ. Cách tiếp cận đúng:

~~~python
with condition:
    while not ready:
        condition.wait()
    process_state_under_lock()
~~~

Nếu process_state_under_lock thực hiện I/O hoặc tính toán chậm, cần cân nhắc chỉ lấy snapshot hoặc chuyển trạng thái tối thiểu trong lock rồi xử lý bên ngoài, **miễn là không phá bất biến**.

### 15.5. Không dựa vào “chương trình chạy đúng trên máy tôi”

Race condition có thể không xuất hiện trên máy phát triển vì lịch CPU, số core, GIL hoặc timing khác production. Thêm logging hoặc debug có thể vô tình thay đổi interleaving khiến bug biến mất.

Cần lập luận trên **mọi lịch xen kẽ được mô hình cho phép**, kết hợp test áp lực, instrument và các primitive đồng bộ đúng hợp đồng.

## 16. Các primitive liên quan: Event, Barrier, Latch và Queue

Semaphore và condition không phải công cụ duy nhất cho phối hợp tiến triển. Một số primitive có ngữ nghĩa khác thích hợp hơn.

### 16.1. Event: một cờ trạng thái và tín hiệu

Trong Python threading.Event, một cờ nội bộ có thể được set(), clear(), kiểm tra is_set() và đợi bằng wait().

~~~python
import threading


ready = threading.Event()


def producer():
    prepare_data()
    ready.set()


def consumer():
    ready.wait()
    use_prepared_data()
~~~

Đây là ví dụ ý tưởng; prepare_data và use_prepared_data là các hàm ứng dụng giả định. Event thường phù hợp cho điều kiện kiểu **đã khởi tạo xong** hoặc **có tín hiệu shutdown**. Nó không tự đếm “đã đến N job”; nhiều lần set liên tiếp khi cờ đã true không tạo N permit như semaphore.

### 16.2. Barrier: nhiều tác vụ phải tới cùng điểm

Một **barrier** phối hợp một nhóm tác vụ: mỗi tác vụ đợi cho đến khi đủ số thành viên tham gia một giai đoạn, rồi các thành viên có thể tiến sang giai đoạn tiếp theo theo giao thức.

~~~python
import threading


barrier = threading.Barrier(parties=3)


def worker():
    do_first_phase()
    barrier.wait()
    do_second_phase()
~~~

Nếu chỉ hai trong ba thread tới barrier, hai thread đó có thể chờ mãi nếu không có timeout/broken barrier xử lý. Barrier không thể dùng như “queue có item”, và không tự bảo vệ shared state trước hoặc sau barrier.

### 16.3. Countdown latch và one-shot completion

Một **countdown latch** (tên khái niệm phổ biến, ví dụ trong Java) có thể khởi đầu bằng N và giảm khi mỗi tác vụ hoàn tất; waiter tiếp tục khi bộ đếm về 0.

Khác semaphore cấp permit cho công việc lặp lại, latch thường phục vụ một **mốc hoàn tất một lần**. Các runtime cung cấp API khác nhau; không tự giả định Python threading có tên primitive y hệt Java CountDownLatch.

### 16.4. Thread-safe Queue là abstraction cấp cao

~~~python
import queue


jobs = queue.Queue(maxsize=10)

jobs.put("A")
item = jobs.get()

try:
    process(item)
finally:
    jobs.task_done()

jobs.join()
~~~

Đây là ví dụ nếu process(item) được định nghĩa phù hợp. queue.Queue đã kết hợp quản lý dung lượng, locking và condition theo giao thức của thư viện. task_done báo **đã hoàn tất xử lý** một item sau get; join đợi tất cả item đã được put đến thời điểm/giao thức liên quan được task_done đầy đủ.

**Điểm cần nhớ:** task_done trong finally làm cho join không kẹt do bỏ quên đánh dấu, nhưng nếu process(item) thất bại, báo task_done **không tự retry công việc**. Cần chính sách ghi nhận lỗi và requeue phù hợp. join cũng có thể treo nếu item được lấy mà không có task_done.

### 16.5. Chọn primitive theo yêu cầu

| Yêu cầu | Primitive thường phù hợp |
| --- | --- |
| Một thread tại một thời điểm sửa state | Mutex/lock |
| Tối đa N tác vụ cùng dùng tài nguyên | Counting semaphore hoặc pool có quota |
| Đợi state chia sẻ thỏa predicate | Condition variable + mutex |
| Một cờ ready/stop không cần đếm | Event |
| N tác vụ phải gặp nhau tại một mốc | Barrier |
| Đợi N tác vụ hoàn tất theo giao thức | Latch / task group / join |
| Truyền dữ liệu giữa producer-consumer | Queue thread-safe |
| Chờ xử lý I/O mạng | Event loop/readiness/completion API |
| Giao dịch trạng thái xuyên DB | Transaction/atomic update của DB |

Một hệ thực tế có thể kết hợp nhiều primitive, nhưng mỗi primitive nên có **phạm vi trách nhiệm** rõ ràng.

## 17. Semaphore và condition trong chương trình bất đồng bộ

Trong Python, **asyncio.Semaphore**, **asyncio.Lock** và **asyncio.Condition** hỗ trợ phối hợp **task bất đồng bộ** trong event loop. Dù tên giống threading primitives, chúng có hợp đồng và phạm vi sử dụng riêng.

### 17.1. Giới hạn số request đồng thời

~~~python
import asyncio


async def process_many(items, fetch):
    limit = asyncio.Semaphore(5)

    async def fetch_limited(item):
        async with limit:
            return await fetch(item)

    tasks = [fetch_limited(item) for item in items]
    return await asyncio.gather(*tasks)
~~~

**Ý nghĩa:** tối đa năm task cùng ở trong khối dùng semaphore tại một thời điểm. Điều này không tự giới hạn **số task được tạo**: biểu thức tasks có thể chứa hàng chục nghìn coroutine nếu items rất lớn. Với tập công việc lớn, cần thêm queue có giới hạn hoặc thiết kế worker pool.

Đoạn ví dụ giả định fetch là hàm async do bên gọi cung cấp. Nếu fetch lỗi, gather có các quy tắc lan truyền lỗi/cancellation của phiên bản asyncio; cần hiểu chúng nếu nhiệm vụ phải ngừng đồng loạt hay thu nhận mọi lỗi. Semaphore chỉ giới hạn phạm vi đã được bao trong async with.

### 17.2. Tại sao không dùng threading.Lock trong đoạn await dài?

Nếu một coroutine acquire **threading.Lock** và sau đó await trong khi vẫn giữ lock, tác vụ khác trên **cùng event-loop thread** cũng cố dùng threading.Lock có thể **block cả thread của event loop**, làm coroutine giữ lock không được tiếp tục để nhả.

Ví dụ thiết kế cần tránh:

~~~text
Coroutine A:
    acquire(threading.Lock)
    await network_request()  # đã nhường event loop nhưng vẫn giữ lock

Coroutine B trên cùng event-loop thread:
    acquire(threading.Lock)  # blocking event-loop thread
~~~

Có thể xảy ra một dạng deadlock. Với state do các task asyncio cùng chia sẻ, dùng **asyncio.Lock hoặc async-aware primitive** phù hợp. Nếu cần khóa giữa nhiều OS thread, phải đặt ranh giới giao tiếp và tránh blocking event loop.

### 17.3. asyncio.Condition và predicate

~~~python
import asyncio


class AsyncInbox:
    def __init__(self):
        self.items = []
        self.condition = asyncio.Condition()

    async def put(self, item):
        async with self.condition:
            self.items.append(item)
            self.condition.notify()

    async def take(self):
        async with self.condition:
            await self.condition.wait_for(lambda: bool(self.items))
            return self.items.pop(0)
~~~

Đây là ví dụ minh họa. Tương tự phiên bản thread, condition phối hợp một lock; wait nhả lock trong thời gian chờ, acquire lại trước khi tiếp tục. Predicate cần kiểm tra lại sau thức dậy.

**Không dùng asyncio.Condition như cơ chế đồng bộ giữa nhiều process hoặc trên nhiều host**. Nó quản lý những coroutine trong môi trường runtime phù hợp.

### 17.4. Cancellation và finally

~~~python
import asyncio


async def do_limited_work(sem, work):
    acquired = False
    try:
        await sem.acquire()
        acquired = True
        return await work()
    finally:
        if acquired:
            sem.release()
~~~

Nếu task bị cancel trong khi đang đợi acquire, chưa lấy permit thì acquired vẫn False nên **không release**. Nếu đã acquire rồi task bị cancel hoặc work() lỗi, finally trả permit.

Trong mã thông thường, **async with sem** rõ hơn:

~~~python
async def do_limited_work_simple(sem, work):
    async with sem:
        return await work()
~~~

Hai mẫu chỉ giải quyết **permit lifecycle** trong điều kiện runtime có thể chạy cleanup. Nếu process bị kill hoặc tác vụ giữ một nguồn lực bên ngoài không thể hủy, cần thêm cơ chế recovery.

### 17.5. Giới hạn timeout không phải giới hạn tác dụng bên ngoài

~~~python
import asyncio


async def try_get_slot(sem: asyncio.Semaphore):
    try:
        await asyncio.wait_for(sem.acquire(), timeout=0.5)
    except TimeoutError:
        return False

    try:
        return True
    finally:
        sem.release()
~~~

Mẫu này minh họa **timeout khi chờ permit**. Khi acquire thành công, finally được dùng để trả permit. Dù vậy, công việc hữu ích cần được đặt bên trong try sau acquire; ví dụ trả True ngay chỉ minh họa vòng đời.

Trong asyncio, timeout/cancellation có ngữ nghĩa cụ thể theo phiên bản, và quá trình chờ cleanup có thể khiến thời gian quan sát khác đúng 0.5 giây. Không tự suy một deadline cho toàn bộ giao dịch từ timeout acquire.

### 17.6. TaskGroup và structured concurrency

Một hệ worker dùng nhiều task nên có cách **giám sát vòng đời task con**:

~~~python
import asyncio


async def run_all(jobs, work):
    sem = asyncio.Semaphore(4)

    async def worker(job):
        async with sem:
            await work(job)

    async with asyncio.TaskGroup() as group:
        for job in jobs:
            group.create_task(worker(job))
~~~

TaskGroup có trong các phiên bản Python hỗ trợ. Nó phối hợp việc chờ task con và xử lý một số lỗi/cancellation theo hợp đồng. Nhưng tạo tất cả task trước khi chúng có permit vẫn có thể tiêu tốn RAM với lượng job khổng lồ. Với luồng công việc dài, **queue và một số worker cố định** có thể phù hợp hơn.

### 17.7. Không tự nuốt CancelledError

Nếu một coroutine bắt và bỏ qua cancellation nhưng vẫn giữ permit hoặc lock, những task khác có thể bị treo lâu. Khi thực sự cần cleanup rồi tiếp tục hủy, nên để cơ chế cancellation được lan truyền theo quy tắc runtime.

Không nên thêm blanket exception handler chỉ để “chương trình không báo lỗi” mà quên giải phóng resource hoặc làm task supervisor tưởng công việc đã hoàn thành.

## 18. Từ luồng đến tiến trình và hệ phân tán

### 18.1. threading primitive có phạm vi sử dụng

**threading.Lock/Semaphore/Condition** trong Python thường dùng để đồng bộ thread **cùng process**. Chúng không tự tạo một khóa được chia sẻ giữa hai chương trình độc lập, hai container hoặc hai host.

Nếu web service có bốn worker processes và mỗi process tạo riêng một Semaphore(5), tổng số lời gọi đồng thời đến backend có thể lên tới **20**, chứ không phải 5, nếu mỗi process hoạt động độc lập và đều đạt giới hạn của nó.

~~~text
Process A: 5 permits
Process B: 5 permits
Process C: 5 permits
Process D: 5 permits

Tổng giới hạn cục bộ: có thể đến 20 thao tác
~~~

Muốn một quota **toàn dịch vụ**, cần một cơ chế giới hạn chung ở tầng thích hợp, như một pool tập trung, gateway, broker hoặc dịch vụ điều phối được thiết kế riêng.

### 18.2. multiprocessing primitives

Python có các primitive trong **multiprocessing** cho các trường hợp phối hợp giữa processes theo cơ chế chia sẻ được hỗ trợ. Nhưng code phải biết cách tạo, truyền và quản lý các primitive ấy theo phương thức khởi động process và OS.

Không được lấy một threading.Condition được khởi tạo riêng trong mỗi process rồi giả định chúng cùng nhìn thấy một queue hoặc cờ global. Sau khi process được tách, **bộ nhớ global không tự đồng bộ** theo cách của thread trong một process.

### 18.3. Semaphore trên nhiều host không chỉ là bộ đếm

Trong hệ phân tán, việc giới hạn N tác vụ chạy đồng thời cần xét:

- Một client có thể mất mạng sau khi được cấp quyền.
- Server cho phép/không cho phép cấp mới dựa trên trạng thái nào?
- Permit bị giữ vô hạn nếu client chết không?
- Quyền cấp có **lease/TTL** không?
- Nếu lease hết hạn mà client cũ vẫn chạy, có hai client cùng thực hiện tác vụ không?
- Cơ chế failover, đồng hồ, consistency và fencing token ra sao?

Một bộ đếm trên database hoặc Redis **không tự trở thành distributed semaphore đúng cho mọi lỗi**. Atomic counter có thể là thành phần, nhưng cần giao thức acquire/release/expiry/ownership và tính nhất quán khi lỗi.

### 18.4. Fencing token và tài nguyên bên ngoài

Giả sử client A lấy lease, bị treo lâu; lease hết hạn. Client B lấy lease mới và bắt đầu ghi dữ liệu. Nếu A thức dậy rồi tiếp tục ghi, A và B có thể cùng tác động lên tài nguyên.

**Fencing token** là một kỹ thuật: mỗi lượt cấp quyền đi kèm token tăng theo thứ tự; tài nguyên nhận ghi từ client có thể từ chối token cũ hơn token đã chấp nhận. Kỹ thuật này chỉ có ích khi **hệ thống đích thật sự kiểm tra token theo hợp đồng**.

Mô hình:

~~~text
Client A nhận token 41 -> tạm dừng
Lease A hết hạn
Client B nhận token 42 -> ghi được
Client A tỉnh dậy, gửi token 41
Storage từ chối token 41 vì đã chấp nhận 42
~~~

Đây là ví dụ khái niệm, không phải một giao thức hoàn chỉnh cho mọi storage. **Chỉ TTL không đủ** để bảo đảm không có tác vụ cũ tiếp tục tác động sau khi lease hết hạn.

### 18.5. DB transaction khác mutex tại ứng dụng

Nếu hai server instance cùng cập nhật tồn kho trong DB, một threading.Lock ở mỗi process **không bảo vệ** nhau. Các giải pháp có thể là:

- Transaction có isolation phù hợp.
- Atomic UPDATE với điều kiện.
- Unique/check constraints.
- Row locking ở DBMS thích hợp.
- Optimistic concurrency control bằng version.
- Một hàng đợi công việc có cơ chế cấp quyền xử lý.

Chọn giải pháp phải theo nơi **trạng thái có thẩm quyền** được lưu, không theo vị trí code dễ thêm lock nhất.

### 18.6. Message queue và delivery semantics

Một queue trong bộ nhớ dùng condition có thể giúp consumer lấy item, nhưng không tự cung cấp độ bền, ack, retry hoặc replay sau crash. Một message broker có thể bổ sung các cơ chế này, nhưng cũng phải hiểu:

- At-most-once, at-least-once và những dạng bảo đảm khác tùy hệ.
- Trạng thái ack và retry.
- Consumer group, phân vùng và thứ tự.
- Giới hạn số message đang in-flight.
- Idempotency của xử lý nghiệp vụ.

**Một permit thể hiện có khả năng xử lý một việc** không có nghĩa việc đã được xử lý thành công hoặc được commit vào DB.

## 19. Backpressure: khi producer nhanh hơn consumer

### 19.1. Vì sao unbounded queue có thể gây quá tải?

Giả sử producer tạo 1000 công việc/giây, consumer chỉ xử lý 800 công việc/giây. Nếu không có giới hạn và tốc độ giữ nguyên, độ dài queue xấp xỉ tăng:

\[
\Delta q/\Delta t\approx1000-800=200\text{ việc/giây}.
\]

Sau 60 giây, backlog **có thể tăng khoảng 12.000 việc** trong mô hình không có cơ chế drop, retry hoặc thay đổi tải. Điều đó tiêu tốn bộ nhớ, làm latency tăng và có thể khiến hệ thống cạn tài nguyên.

### 19.2. Bounded queue tạo áp lực ngược

Khi queue đầy, producer bị chặn hoặc nhận tín hiệu từ chối. **Backpressure** làm tốc độ sản xuất chịu tác động bởi khả năng tiêu thụ.

~~~text
Producer nhanh
      |
      v
Bounded queue [MAX 100 jobs]
      |
      v
Consumer chậm
      |
Queue đầy -> producer chờ / giảm tốc / từ chối
~~~

Không phải lúc nào chờ cũng phù hợp: một endpoint HTTP không thể giữ vô hạn request đang đợi queue. Cần timeout, giới hạn số request đang chờ và phản hồi có thể retry theo chính sách.

### 19.3. Semaphore giới hạn concurrent work khác capacity queue

Giả sử:

- Queue chứa tối đa 100 job chưa được worker lấy.
- Có 8 worker đang xử lý.
- Mỗi worker cần một permit từ semaphore 4 khi gọi một API bên ngoài.

Ba giới hạn khác nhau:

1. **100** là capacity của queue chưa xử lý.
2. **8** là số worker/tác vụ có thể đang hoạt động.
3. **4** là số tác vụ đồng thời được vào khu vực dùng API.

Không nên dùng một số đếm duy nhất mà tự cho rằng nó kiểm soát toàn bộ hệ thống.

### 19.4. Head-of-line blocking

Nếu worker lấy một job rất chậm và chỉ có một worker, những job ngắn đến sau vẫn chờ. Với nhiều worker, một job chậm có thể làm giảm năng lực nhưng không chặn toàn bộ.

Có thể cân nhắc phân loại queue, ưu tiên, giới hạn thời gian job hoặc tác vụ chuyên dụng. Nhưng ưu tiên có thể tạo **starvation** cho những job ít ưu tiên; cần chính sách rõ.

### 19.5. Queue ổn định cần đủ service capacity

Nếu arrival rate \(\lambda\) thường xuyên lớn hơn tổng service rate \(\mu\) của consumer, không có primitive đồng bộ nào tự biến hệ thành ổn định. Bounded queue chỉ làm backlog **có giới hạn**, sau đó producer phải chờ, giảm tải hoặc từ chối.

Đây là một nguyên lý quan trọng: **đồng bộ giúp phối hợp công việc, không tự tạo thêm tài nguyên xử lý**.

## 20. Ví dụ xuyên suốt: nền tảng chấm bài với giới hạn kết nối

### 20.1. Yêu cầu

Một dịch vụ học tập có:

- Producer nhận bài nộp đã xác thực.
- Bounded queue tối đa 30 bài chưa được lấy.
- Sáu consumer workers xử lý.
- Tối đa ba lời gọi đồng thời tới dịch vụ chấm bài.
- Có shutdown: ngừng nhận bài mới, cho phép worker xử lý hết những bài đã enqueue.
- Nếu worker gặp lỗi, hệ phải **ghi nhận trạng thái job**, không được im lặng báo thành công.

### 20.2. Kiến trúc

~~~text
HTTP request handlers
  |
  | validate, authorize
  v
BoundedWorkQueue(capacity=30)
  |       ^
  |       | not_full giúp producer chờ khi đầy
  |       | not_empty giúp consumer chờ khi rỗng
  v
Six consumer workers
  |
  | acquire grade_service_semaphore (3 permits)
  v
Remote grading service
  |
  | response/error/timeout
  v
Record result / retry policy / status
  |
  v
release permit and continue
~~~

Có **hai cơ chế khác nhau**:
- Condition quản lý trạng thái queue.
- Semaphore quản lý quota khi gọi grading service.

### 20.3. Worker mẫu

Giả sử dùng lớp BoundedWorkQueue ở Mục 9:

~~~python
import threading


grade_service_limit = threading.BoundedSemaphore(3)


def grade_worker(work_queue, grading_client, record_success, record_failure):
    while True:
        try:
            job = work_queue.take()
        except EOFError:
            return

        try:
            with grade_service_limit:
                result = grading_client.grade(job)
            record_success(job, result)
        except Exception as exc:
            record_failure(job, exc)
~~~

Đây là mẫu kiến trúc, không phải production implementation hoàn chỉnh: grading_client, record_success và record_failure là các đối tượng/hàm do hệ thống cung cấp.

**Điểm quan trọng:**
- Worker **không giữ mutex queue** trong lúc gọi grading service; take đã trả item và nhả lock.
- Permit được giữ chỉ quanh grading_client.grade(job), không trong record_success nếu việc ghi kết quả không cần cùng quota.
- Nếu grade gây exception Python thông thường, with semaphore trả permit.
- Nếu record_failure cũng lỗi, worker có thể kết thúc ngoài ý định; phải có supervisor theo dõi và cơ chế ghi lỗi bền vững phù hợp.
- Một crash giữa lúc grade bên ngoài đã chạy và record_success chưa commit tạo **trạng thái chưa chắc chắn**; cần ID job/idempotency/đối soát.

### 20.4. Dừng có trật tự

Một kế hoạch đơn giản:

~~~text
1. Ngừng nhận request/job mới ở cửa vào.
2. Gọi work_queue.close() để đánh thức producer/consumer chờ.
3. Consumer tiếp tục take những job vẫn ở queue.
4. Khi queue đã rỗng và closed, take báo EOFError.
5. Worker thoát.
6. Bên điều phối join worker ngoài mọi mutex của queue.
7. Kiểm tra số job đã xử lý và trạng thái chưa hoàn tất.
~~~

Có một vấn đề quan trọng: trong hệ thực tế, **bên điều phối phải bảo đảm không còn producer đang có quyền submit sau khi close**, hoặc các producer ấy phải nhận một lỗi có thể hiểu. Việc set closed trong queue đảm bảo put mới sẽ bị từ chối theo giao thức, nhưng API/HTTP phải truyền lỗi và chính sách retry phù hợp.

### 20.5. Khi nào không dùng queue trong bộ nhớ?

Nếu bài nộp là dữ liệu có giá trị và không được mất khi process chết, BoundedWorkQueue trong RAM **không đủ**. Cần lưu trạng thái job bền vững và cơ chế ack/retry, ví dụ DB cùng job table, transactional outbox hoặc message broker có bảo đảm được chọn.

Semaphore và condition vẫn hữu ích **trong từng worker process** để giới hạn I/O đồng thời và điều phối task, nhưng **không thay thế** giao thức lưu bền.

### 20.6. Một số liệu tải ví dụ

Giả sử mỗi lời gọi chấm bài giữ permit trung bình 0,25 giây. Với ba permit và bỏ qua overhead, thông lượng lý tưởng ở giai đoạn gọi service xấp xỉ:

\[
\mu_{\text{ideal}}\approx\frac{3}{0{,}25}=12
\text{ lượt/giây}.
\]

Đây không phải cam kết throughput thật: có phân phối latency, retry, lỗi, thời gian worker ngoài vùng permit, giới hạn phía service và nhiều điều kiện khác. Nếu producer ổn định gửi 20 job/giây nhưng service chỉ xử lý được khoảng 12 job/giây, **queue sẽ đầy** và tạo backpressure, bất kể semaphore code đúng.


## 21. Kiểm thử phối hợp đồng thời và phát hiện lỗi tiến triển

Một chương trình có thể chạy đúng một nghìn lần rồi lỗi lần thứ một nghìn lẻ một vì lịch thread hiếm gặp. Kiểm thử đồng thời cần quan sát **bất biến** và **liveness**, không chỉ đầu ra của một lần chạy.

### 21.1. Những thuộc tính nên kiểm tra

Với bounded queue:

- Không bao giờ có nhiều hơn capacity item trong queue.
- Không lấy item khi queue rỗng.
- Mỗi item được đưa vào thành công có thể được consumer lấy **đúng một lần** ở cấp queue trong điều kiện không có crash và chính sách không xóa item.
- Queue không bị mất/trùng item do race khi nhiều producer và consumer cùng hoạt động.
- put bị từ chối sau close.
- take vẫn có thể drain item còn lại sau close.
- take báo kết thúc khi closed và rỗng.
- Producer chờ khi đầy có thể thức dậy sau take hoặc close.
- Consumer chờ khi rỗng có thể thức dậy sau put hoặc close.
- Mọi thread có đường kết thúc khi shutdown theo deadline và giả định hoạt động.

Với semaphore:

- Số tác vụ trong critical quota không vượt N.
- Không release nếu acquire chưa thành công.
- Không giữ permit sau exception/cancellation theo đường xử lý bình thường.
- Không giữ permit quá lâu do I/O không liên quan.

### 21.2. Unit test cho bất biến tuần tự

Dùng BoundedWorkQueue ở Mục 9:

~~~python
def test_queue_sequence():
    q = BoundedWorkQueue(capacity=2)

    q.put("first")
    q.put("second")

    assert q.take() == "first"
    q.close()
    assert q.take() == "second"

    try:
        q.take()
    except EOFError:
        pass
    else:
        raise AssertionError("Phải báo kết thúc")
~~~

Test này không tạo interleaving nhưng hữu ích để kiểm tra **hợp đồng chính xác** của API trước khi làm test nhiều luồng.

### 21.3. Test nhiều producer–consumer

~~~python
import threading


def test_many_threads():
    q = BoundedWorkQueue(capacity=5)
    produced = list(range(100))
    consumed = []
    consumed_lock = threading.Lock()

    def producer():
        for item in produced:
            q.put(item)
        q.close()

    def consumer():
        while True:
            try:
                item = q.take()
            except EOFError:
                return

            with consumed_lock:
                consumed.append(item)

    workers = [
        threading.Thread(target=consumer)
        for _ in range(3)
    ]
    for worker in workers:
        worker.start()

    producer_thread = threading.Thread(target=producer)
    producer_thread.start()

    producer_thread.join(timeout=5)
    assert not producer_thread.is_alive(), "Producer bị treo"

    for worker in workers:
        worker.join(timeout=5)
        assert not worker.is_alive(), "Consumer bị treo"

    assert sorted(consumed) == produced
~~~

Ví dụ có **một producer** nên producer có thể gọi close khi đã put xong mà không phối hợp với producer khác. Nếu có nhiều producer, không được để producer đầu tiên close queue trong lúc producer khác vẫn còn việc; cần **đếm producer còn hoạt động hoặc giao thức shutdown từ coordinator**.

Mốc năm giây chỉ là timeout test minh họa, có thể gây test flakiness trên máy quá tải; nên chọn giá trị theo môi trường CI và thu thập trạng thái khi timeout. **Một test qua nhiều lần không phải bằng chứng toán học không bao giờ deadlock.**

### 21.4. Test semaphore giữ đúng capacity

~~~python
import threading
import time


def test_max_active():
    sem = threading.BoundedSemaphore(3)
    state_lock = threading.Lock()
    active = 0
    peak = 0

    def task():
        nonlocal active, peak
        with sem:
            with state_lock:
                active += 1
                peak = max(peak, active)

            try:
                time.sleep(0.01)
            finally:
                with state_lock:
                    active -= 1

    threads = [threading.Thread(target=task) for _ in range(20)]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()

    assert peak <= 3
    assert active == 0
~~~

Cần kiểm tra active bằng một lock khác để phép đo không có race. Test cho thấy capacity không bị vượt trong những lịch chạy đã quan sát. Nó **không chứng minh fairness** và không chứng minh tất cả lịch chạy đều đúng.

### 21.5. Fault injection

Một kỹ thuật mạnh là cố tình ném exception hoặc kích hoạt timeout ở các thời điểm:

~~~text
1. Trước acquire permit
2. Sau acquire, trước công việc
3. Trong công việc
4. Sau công việc, trước trả kết quả
5. Khi close queue nhưng có waiter
6. Khi producer đang chờ queue đầy
7. Khi consumer đang chờ queue rỗng
8. Khi worker đang gọi dịch vụ từ xa
~~~

Với mỗi điểm, kiểm tra:
- Permit/lock có được trả không?
- Item trong queue có bị mất hoặc nhận lặp không?
- Waiter có đường thoát không?
- Giao dịch ngoài đã hoàn tất hay chưa?
- Hệ thống có báo đúng trạng thái lỗi không?

Một số lỗi nên được mô phỏng bằng **fake service** thay vì gây sự cố trên hệ production.

### 21.6. Kiểm thử race không đồng nghĩa kiểm thử logic nghiệp vụ

Một worker lấy hai job đúng lần lượt nhưng ghi trạng thái sai học viên vẫn là lỗi, dù semaphore không bao giờ vượt N. Đồng bộ giải quyết **quy tắc xen kẽ và quan sát state**, không thay thế validation, authorization và transaction của nghiệp vụ.

## 22. Mô hình trạng thái và chứng minh tiến triển

### 22.1. Mô hình một queue có capacity=2

Để đơn giản, mô hình hóa số phần tử \(q\in\{0,1,2\}\). Tập chuyển trạng thái hợp lệ:

\[
q\xrightarrow{\mathrm{put}}q+1
\quad\text{khi }q<2,
\]

\[
q\xrightarrow{\mathrm{take}}q-1
\quad\text{khi }q>0.
\]

Đồ thị:

~~~text
q=0 <---- take ---- q=1 <---- take ---- q=2
 |                      |                     ^
 +------ put ---------->+------ put ----------+
~~~

Ở q=0, không được take; ở q=2, không được put. Nếu chờ, các tác vụ phải được **đánh thức khi trạng thái chuyển sang nơi đáp ứng predicate**.

### 22.2. Thêm trạng thái closed

Một queue có đóng có thể mô hình hóa bằng cặp:

\[
State=(q,closed),
\]

với \(closed\in\{\mathrm{false},\mathrm{true}\}\).

Quy tắc:

- put được phép khi closed=false và q<C.
- take được phép khi q>0, bất kể closed.
- close đặt closed=true.
- take khi q=0 và closed=true trả trạng thái kết thúc.
- put khi closed=true bị từ chối.

Điểm mấu chốt: **close là một sự kiện có thể thay đổi kết quả của điều kiện chờ**, dù q không đổi. Vì vậy những consumer đang chờ “q>0 hoặc closed” phải được đánh thức khi closed chuyển thành true.

### 22.3. Safety invariant

Một bất biến của mô hình:

\[
I(q,closed)\equiv0\leq q\leq C.
\]

Kiểm tra:
- Trạng thái đầu: q=0 thỏa I.
- Mỗi put hợp lệ từ q<C tạo q+1<=C.
- Mỗi take hợp lệ từ q>0 tạo q-1>=0.
- close không đổi q.

Suy ra mọi trạng thái tới được qua các chuyển hợp lệ thỏa I.

**Nhưng:** lập luận này giả định các thao tác kiểm tra điều kiện và thay đổi q thực hiện nguyên tử ở mức mô hình. Nếu thực thi dùng hai luồng không có mutex, cả hai có thể cùng thấy q=C-1 rồi cùng append, phá bất biến. Do đó phải nối **mô hình logic** với **cơ chế đồng bộ thực thi**.

### 22.4. Liveness và fairness

Một mệnh đề mong muốn:

> Nếu queue tiếp tục chứa một item, có consumer sẵn sàng làm việc và scheduler cho consumer cơ hội chạy, thì cuối cùng sẽ có một thao tác take.

Để bảo đảm, cần xét:
- Không có consumer giữ mutex vô hạn.
- Condition được notify khi q chuyển từ 0 sang lớn hơn 0.
- Những consumer có thể thức dậy và giành lock.
- Có chính sách công bằng thích hợp.
- Không có exception hoặc crash ngăn các bước được thực thi.

Một property mạnh hơn “mỗi consumer cuối cùng nhận được ít nhất một job” **không được suy ra** chỉ từ queue có item và notify, vì sự phân công có thể không công bằng hoặc lượng job không đủ cho mọi consumer.

### 22.5. Temporal logic ở mức giới thiệu

Trong logic thời gian, có thể biểu diễn:

- **Always:** một thuộc tính đúng ở mọi trạng thái. Ký hiệu thường dùng \(\Box P\).
- **Eventually:** một thuộc tính đúng ở một trạng thái tương lai. Ký hiệu \(\Diamond P\).

Bất biến dung lượng:

\[
\Box(0\le q\le C).
\]

Một liveness property có điều kiện, ví dụ:

\[
\Box\bigl(
request\_accepted
\Rightarrow \Diamond(request\_completed\lor request\_failed)
\bigr).
\]

Biểu thức thứ hai nói mọi request được chấp nhận cuối cùng được **kết thúc rõ ràng** bằng hoàn thành hoặc thất bại, không treo vô hạn. Đó là **mục tiêu thiết kế**, không phải điều tự động đúng chỉ vì có semaphore.

Nếu muốn chứng minh nó, cần mô hình hóa scheduler, faults, timeout và chính sách xử lý lỗi cùng những giả định fairness thích hợp.

### 22.6. Petri net: token và semaphore

Một **Petri net** có thể mô tả những vị trí (places) chứa token và các transition tiêu thụ/sinh token. Semaphore counting tự nhiên gợi ý cách nhìn token:

~~~text
[Available permits: 3 tokens]
          |
          | acquire consumes 1 token
          v
[Task using resource]
          |
          | release produces 1 token
          v
[Available permits]
~~~

Mô hình này giúp nhìn thấy:
- Bảo toàn số permit nếu không tạo/mất token sai.
- Giới hạn số task cùng dùng tài nguyên.
- Các trạng thái không thể chuyển tiếp khi thiếu token.
- Nguy cơ deadlock nếu nhiều transition đòi token theo thứ tự sai.

Tuy nhiên Petri net cần được xây dựng đủ chi tiết để chứa **exception, shutdown và ownership**. Một sơ đồ token quá đơn giản có thể che mất lỗi cleanup khi task crash.

### 22.7. Model checking

Với hệ nhỏ như hai producer, hai consumer và capacity=2, có thể liệt kê các trạng thái trừu tượng và kiểm tra các chuyển được phép. **Model checking** hỗ trợ phát hiện chu trình deadlock, vi phạm bất biến và đường chạy không đạt tiến triển trong phạm vi mô hình.

Nhưng kết quả chỉ đúng theo **mô hình được xây dựng**. Nếu mô hình bỏ qua một nhánh exception hoặc callback lỗi, một bằng chứng thành công có thể không áp dụng cho hệ thực tế.

## 23. Quan sát và xử lý sự cố trong production

### 23.1. Khi hệ “đứng” cần hỏi gì?

Một hệ không xử lý thêm job có thể do:

- Producer không còn tạo dữ liệu.
- Consumer chờ condition nhưng không có notify khi state đổi.
- Queue đầy và producer chờ not_full.
- Semaphore có 0 permit vì mọi worker đang dùng tài nguyên.
- Một worker quên release permit khi exception.
- Worker giữ mutex quá lâu hoặc deadlock.
- Upstream service chậm/timeout.
- Consumer đã crash nhưng supervisor không thay thế.
- Có job đang xử lý nhưng ghi trạng thái kết quả bị lỗi.

**Không kết luận ngay “condition hỏng” chỉ vì nhiều thread WAITING.** Waiting có thể là trạng thái hoàn toàn đúng nếu queue rỗng và không có việc.

### 23.2. Các metric cần có

| Metric | Ý nghĩa | Dấu hiệu |
| --- | --- | --- |
| queue_depth | Số job đang đợi | Tăng lâu dài cho thấy tiêu thụ không theo kịp |
| queue_capacity | Dung lượng tối đa | Độ bão hòa của backlog |
| producer_wait_seconds | Thời gian chờ chỗ trống | Cao khi queue thường đầy |
| consumer_wait_seconds | Thời gian chờ job | Cao khi queue ít việc hoặc wakeup lỗi |
| active_permits | Số permit đang dùng | Bám N lâu có thể quá tải hoặc leak |
| semaphore_wait_seconds | Thời gian chờ permit | Cao khi quota thành điểm nghẽn |
| lock_hold_seconds | Thời gian giữ mutex | Đuôi dài làm tăng contention |
| lock_wait_seconds | Thời gian chờ acquire lock | Cao có thể do critical section quá lớn |
| in_flight_jobs | Job đã take nhưng chưa hoàn tất | Tăng cho thấy xử lý chậm/lỗi |
| worker_alive | Số worker còn sống | Giảm đột ngột có thể là crash |
| job_latency | Tổng thời gian một job | Quan trọng ở P95/P99 |
| timeout/error_rate | Tỷ lệ lỗi và timeout | Giúp phân biệt chậm với thất bại |

Tất cả chỉ số cần xác định **thời điểm lấy và trả tài nguyên**. Một active_permits gauge không được tăng/giảm ngoài đồng bộ khiến metric tự có race.

### 23.3. Thread dump và stack trace

Trong môi trường hỗ trợ, có thể chụp stack của những thread đang chờ để biết:
- Đang chờ lock nào?
- Có đang giữ lock khác?
- Đang block ở socket/DB call?
- Có đang chờ condition với predicate gì?
- Thread có còn chạy công việc hoặc vào vòng lặp không?

Trong Java có các công cụ/thread dump và một số cơ chế phát hiện monitor deadlock; trong Python có các kỹ thuật logging, thread inspection và faulthandler trong môi trường phù hợp; công cụ cụ thể tùy runtime/OS.

**Không thu thập hoặc chia sẻ stack dump chứa dữ liệu nhạy cảm** ngoài phạm vi được phép.

### 23.4. Đo lock hold time và condition wait time khác nhau

Một consumer có thể chờ 10 giây trong condition.wait nhưng **không giữ mutex suốt 10 giây**. Nếu nhìn nhầm thời gian ấy là lock hold time, người vận hành có thể kết luận sai rằng consumer đang chặn producer.

Khi chẩn đoán, phân biệt:
- **Chờ condition:** lock được nhả trong lúc chờ.
- **Chờ acquire mutex:** chưa có lock.
- **Giữ mutex:** code đang ở critical section.
- **Giữ semaphore permit:** tác vụ đã acquire thành công, có thể đang làm I/O.
- **Chờ I/O:** có thể giữ hoặc không giữ những resource khác.

### 23.5. Metrics không thay thế tính đúng

Một hệ có queue_depth=0 không chứng minh mọi job đã hoàn tất: có thể tất cả job đã được take rồi crash trước khi ghi kết quả. Cần theo dõi **in-flight, success, failure, retry và trạng thái bền**.

Tương tự semaphore available=N không chứng minh mọi kết nối DB đều healthy; có thể pool chứa các kết nối chết hoặc đang có transaction bị bỏ lại ở tầng khác.

### 23.6. Mẫu điều tra theo thứ tự

~~~text
Hiện tượng: không có job hoàn tất
    |
    v
1. Producer có đưa job vào không?
    |
    v
2. Queue có đang chứa job không?
    |
    v
3. Worker nào còn sống và chờ ở đâu?
    |
    v
4. Có permit nào bị giữ quá lâu không?
    |
    v
5. Lock nào đang bị giữ, holder đang làm gì?
    |
    v
6. Có notify/shutdown bị bỏ sót không?
    |
    v
7. Upstream, DB, network có timeout/lỗi không?
    |
    v
8. Sửa protocol, viết regression test, đo lại
~~~

Tránh “cứ tăng semaphore capacity” như cách xử lý đầu tiên: nếu gốc rễ là quên release, tăng N chỉ trì hoãn lỗi; nếu upstream đã quá tải, tăng N có thể làm tình hình tệ hơn.

## 24. Checklist thiết kế và các ngộ nhận phổ biến

### 24.1. Checklist triển khai

**Bước 1 — Viết bất biến trước khi code.** Ví dụ \(0\leq q\leq C\), \(active\leq N\), không lấy từ queue rỗng, trạng thái job không bị ghi hai lần trái phép.

**Bước 2 — Xác định phạm vi state chia sẻ.** State nằm trong một thread, một process, nhiều process hay nhiều máy? Primitive cần có phạm vi tương ứng.

**Bước 3 — Ghi predicate được chờ.** Không viết “chờ notification”; viết rõ “chờ queue có item hoặc closed”, “chờ còn slot hoặc closed”, “chờ count đạt N”.

**Bước 4 — Chọn mutex bảo vệ các predicate.** Mọi cập nhật và kiểm tra liên quan phải tuân thủ cùng protocol; không đọc state ngoài lock theo cách có thể tạo lost wakeup.

**Bước 5 — Dùng while/wait_for.** Sau notification, kiểm tra lại predicate; không dựa vào số lần notify hoặc thứ tự waiter.

**Bước 6 — Phân biệt permit với dữ liệu.** Semaphore đếm một quyền logic; queue phải lưu item và có cơ chế đồng bộ riêng khi cần.

**Bước 7 — Chọn thứ tự acquire.** Không đợi condition hay permit khi giữ một khóa cần thiết cho tác vụ sẽ làm điều kiện đúng.

**Bước 8 — Gắn release với acquire thành công.** Dùng with/async with/try-finally/RAII; nếu acquire timeout thì không release.

**Bước 9 — Quy định shutdown.** Ai ngừng producer? Ai đặt closed? Ai notify? Consumer có drain job cũ không? Join được gọi ở đâu?

**Bước 10 — Xác định timeout và deadline.** Dùng đồng hồ monotonic; timeout không chứng minh không có job và không chứng minh thao tác từ xa chưa xảy ra.

**Bước 11 — Xử lý lỗi ở mọi trạng thái.** Enqueue thất bại sau khi lấy permit? Worker crash sau take? Save kết quả thất bại? Release gây lỗi? Định nghĩa recovery.

**Bước 12 — Đo fairness và throughput.** Queue depth, time waiting, lock hold, active permits, P95/P99 latency và số request bị từ chối.

**Bước 13 — Kiểm thử interleaving.** Có nhiều producer/consumer, queue capacity nhỏ, close trong lúc waiter chờ, lỗi sau acquire và cancellation.

**Bước 14 — Tách cơ chế đồng bộ cục bộ khỏi giao dịch phân tán.** Semaphore không thể một mình bảo vệ DB giữa các process; message queue trong RAM không tự bền vững.

### 24.2. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Concurrency là nhiều core chạy cùng lúc” | Một core cũng xen kẽ được nhiều task | Concurrency khác parallelism |
| “Semaphore và mutex luôn thay thế được nhau” | Owner, permit và phạm vi bảo vệ khác nhau | Chọn theo bất biến cần giữ |
| “Semaphore(5) chỉ cho một thread vào” | Có tới 5 permit | Dùng mutex hoặc semaphore 1 đúng giao thức nếu cần độc quyền |
| “Semaphore chứa sẵn dữ liệu queue” | Primitive chỉ quản lý permit/tín hiệu | Queue phải lưu item riêng |
| “release bao nhiêu lần cũng được” | Có thể cấp thừa permit | Chỉ release sau acquire thành công, theo hợp đồng |
| “Timeout acquire vẫn được release” | Chưa sở hữu permit | Không release nếu acquire thất bại |
| “Có condition là khỏi cần mutex” | Predicate/state cần bảo vệ | Condition phối hợp với mutex |
| “Condition giữ mutex suốt lúc đợi” | wait nhả mutex theo giao thức | Tác vụ khác có thể thay state |
| “notify luôn có một người nhận” | Khi chưa có waiter, notify có thể không lưu lại | Predicate là nguồn chân lý |
| “Đã notify thì state chắc chắn đúng” | Thread khác có thể sửa state trước waiter | Luôn recheck predicate |
| “if quanh wait là đủ” | Spurious wakeup và cạnh tranh sau notify | Dùng while hoặc wait_for |
| “notify_all luôn tốt hơn notify” | Có thể đánh thức hàng loạt vô ích | Chọn theo predicate và tính đúng |
| “notify là thay đổi state” | Notification không sửa queue/flag | Đổi state dưới lock rồi notify |
| “Chỉ set closed=True là mọi waiter thoát” | Waiter có thể đang ngủ | Notify các condition liên quan |
| “Số permit luôn bằng số item trong buffer” | Trạng thái trung gian có permit đang giữ | Mô hình đầy đủ từng bước |
| “Acquire mutex trước, chờ permit sau luôn an toàn” | Có thể giữ mutex khiến consumer không tiến triển | Tránh giữ lock cần thiết cho tác vụ giải phóng permit |
| “Không deadlock nghĩa mọi thread đều công bằng” | Có thể starvation | Fairness và liveness là tính chất riêng |
| “Semaphore mặc nhiên FIFO” | Nhiều API không cam kết thứ tự | Đừng dựa vào FIFO nếu không có contract |
| “GIL bảo đảm mọi read–modify–write đúng” | Race/atomicity phụ thuộc thao tác/runtime | Dùng đồng bộ rõ |
| “asyncio.Semaphore dùng được giữa mọi process” | Phạm vi thường là task trong event loop | Dùng cơ chế liên process/distributed tương ứng |
| “Semaphore ở mỗi container là quota toàn cluster” | Mỗi instance có bộ đếm riêng | Cần quota chung nếu yêu cầu global |
| “Lease hết hạn nghĩa client cũ ngừng tác động” | Client bị treo có thể tỉnh và tiếp tục | Cần thiết kế fencing khi thích hợp |
| “Queue rỗng nghĩa mọi job đã xử lý xong” | Job có thể đang in-flight | Track completion/ack riêng |
| “task_done có nghĩa tác vụ thành công” | Chỉ thông báo bookkeeping theo giao thức | Tách completion bookkeeping và thành công nghiệp vụ |
| “Timeout nghĩa không có dữ liệu về sau” | Producer có thể thêm ngay sau timeout | Timeout là trạng thái quan sát có giới hạn |
| “Thêm nhiều permit luôn tăng throughput” | Backend có năng lực hữu hạn | Đo tải, latency và rate limit |
| “Test chạy 100 lần chứng minh không race” | Có thể chưa gặp lịch xen kẽ hiếm | Dùng bất biến, stress/fault injection và model checking |
| “Primitive đồng bộ sửa được crash trong hệ phân tán” | RAM và thread state không bền | Dùng transaction/ack/recovery phù hợp |

### 24.3. Bảng quyết định nhanh

| Tình huống | Công cụ thường chọn | Điều phải bảo đảm bổ sung |
| --- | --- | --- |
| Tối đa 10 request tới backend | Semaphore(10) cục bộ nếu một process | Timeout, release, quota theo instance |
| Worker chờ queue có item | Condition + mutex hoặc Queue chuẩn | Predicate, shutdown, notify |
| Queue bounded nhiều producer/consumer | Bounded queue chuẩn hoặc condition protocol | Capacity, wakeup, fairness, error paths |
| Dữ liệu chia sẻ có đọc–sửa–ghi | Mutex/atomic thích hợp | Bất biến và memory ordering |
| N task phải cùng tới một mốc | Barrier | Timeout, broken barrier, task crash |
| Thông báo service đã khởi tạo | Event | Tín hiệu đúng thời điểm và shutdown |
| Nhiều process cùng sửa DB | Transaction/atomic DB operation | Isolation, rollback và retry |
| Quota toàn cluster | Cơ chế điều phối global | Crash, lease, fencing, consistency |
| Worker nhận job từ broker | Queue/broker + worker semaphore | Ack, retry, idempotency, dedup |


## 25. Bài tập thực hành và hướng giải

### Bài tập 1 — Concurrency và parallelism

Hai tác vụ A, B luân phiên thực thi trên một CPU core, mỗi tác vụ đều có thể dừng chờ I/O rồi chạy tiếp. Hệ thống có concurrency không? Có bắt buộc có parallelism không?

**Đáp án:** Có **concurrency** vì các tác vụ có vòng đời chồng lấn và có thể xen kẽ. Không bắt buộc có **parallelism** vì một core chỉ thực thi một dòng lệnh tại một thời điểm trong mô hình đơn giản. Đồng bộ vẫn cần khi chúng cùng sửa state chia sẻ.

### Bài tập 2 — Đếm permit

Semaphore ban đầu có bốn permit. Ba worker acquire thành công; một worker release. Nếu không có acquire/release nào khác, còn bao nhiêu permit khả dụng?

**Đáp án:** Ban đầu S=4, ba acquire còn 1, một release trở thành **2 permit**. Hai worker có thể acquire ngay, theo điều kiện của semaphore; thứ tự worker được cấp không tự có cam kết FIFO.

### Bài tập 3 — Binary semaphore và mutex

Một chương trình dùng binary semaphore để bảo vệ biến counter. Có thể khẳng định nó có cùng ownership và cơ chế priority inheritance như mọi mutex không?

**Đáp án:** Không. Một số semaphore cho phép release từ thread khác, trong khi một mutex có thể yêu cầu chủ sở hữu release và có các quy tắc khác. Hai primitive đều có thể giới hạn một số thao tác theo mô hình 0/1, nhưng **không hoàn toàn đồng nghĩa** ở mọi hệ.

### Bài tập 4 — Release khi acquire thất bại

~~~python
acquired = sem.acquire(timeout=1.0)
if not acquired:
    return False
try:
    run_job()
finally:
    sem.release()
~~~

Vì sao phải kiểm tra acquired?

**Đáp án:** Nếu acquire timeout/trả False, thread **không sở hữu permit** và không được release để “bù”. Làm vậy có thể tăng sai số permit, khiến quá nhiều worker vào vùng giới hạn. Mẫu chỉ release ở đường đã acquire thành công.

### Bài tập 5 — Một semaphore không bảo vệ queue thế nào?

Giả sử một semaphore có 4 permit và queue là một list được nhiều producer sửa. Có thể bỏ mutex vì “đã có semaphore” không?

**Đáp án:** Không theo giả định đó. Bốn permit vẫn cho phép tối đa **bốn tác vụ** đồng thời sửa list; các thao tác nhiều bước và bất biến head/tail có thể bị race. Cần mutex hoặc concurrent queue phù hợp. Semaphore đếm quota, không tự tuần tự hóa mọi cập nhật.

### Bài tập 6 — Lost wakeup

Một consumer kiểm tra queue rỗng ngoài lock, producer thêm item và notify trước khi consumer gọi wait. Vì sao consumer có thể ngủ mãi?

**Đáp án:** Notification của condition **không được giữ như một permit** khi chưa có waiter. Consumer sau đó ngủ dù queue đã có item. Cần giữ lock trong lúc kiểm tra predicate và gọi condition.wait theo giao thức **nhả mutex + đăng ký chờ nguyên tử**, và producer sửa state/notify dưới cùng lock.

### Bài tập 7 — Vì sao while tốt hơn if?

~~~python
with condition:
    if not items:
        condition.wait()
    item = items.pop(0)
~~~

Nêu một lịch chạy khiến chương trình sai.

**Đáp án:** Hai consumer cùng chờ, một producer thêm đúng một item và notify_all; consumer thứ nhất lấy item, consumer thứ hai thức dậy sau đó, thấy queue rỗng nhưng không kiểm tra lại nên pop thất bại. Ngoài ra có spurious wakeup. Dùng **while not items: condition.wait()** hoặc wait_for tương ứng.

### Bài tập 8 — Condition có giữ mutex khi wait?

Consumer đang chờ condition của queue. Producer có thể acquire mutex ấy để thêm item không?

**Đáp án:** Có nếu consumer đã vào condition.wait theo giao thức: **wait nhả mutex trong lúc chờ**, rồi acquire lại trước khi trả. Nếu wait giữ mutex suốt thời gian ngủ, producer không thể sửa queue để tạo điều kiện cần thiết.

### Bài tập 9 — notify không sửa dữ liệu

Producer gọi notify() nhưng không append item. Consumer thức dậy, thấy queue vẫn rỗng rồi lại wait. Đây có phải lỗi của condition?

**Đáp án:** Không. Condition không tạo item; nó chỉ phát thông báo. **Predicate trên trạng thái** mới quyết định có được xử lý hay không. Producer phải thêm item đúng lock rồi thông báo phù hợp.

### Bài tập 10 — notify hay notify_all khi shutdown?

Có 20 consumer chờ queue rỗng. Coordinator đặt closed=True. Nên chỉ notify một consumer hay phải đánh thức các waiter cần thoát?

**Đáp án:** Cần một giao thức làm **tất cả waiter có đường thoát**. Với condition và cờ closed, thường dùng notify_all để mọi consumer thức dậy và kiểm tra predicate “items có dữ liệu hoặc closed”. Chỉ notify một consumer có thể để các consumer khác ngủ mãi nếu không còn item hoặc event khác.

### Bài tập 11 — Bounded queue và invariant

Queue dung lượng 3 đang có q=3. Producer được phép append ngay không? Nếu consumer lấy một item trước, điều gì thay đổi?

**Đáp án:** Ở q=3, producer phải đợi hoặc bị từ chối tùy API vì điều kiện q<C sai. Consumer take một item làm q=2, tạo một slot trống; nó nên thông báo producer chờ not_full. Producer khi lấy lock phải kiểm tra lại q<3 trước append để giữ \(0\le q\le3\).

### Bài tập 12 — Thứ tự semaphore trong bounded buffer

Một producer giữ mutex rồi chờ empty_slots khi buffer đầy. Vì sao có thể deadlock?

**Đáp án:** Consumer cần mutex để dequeue và sau đó release empty_slots. Producer giữ mutex trong lúc chờ empty_slots, nên consumer không thể giải phóng slot. Cần acquire empty_slots **trước** khi vào critical section hoặc dùng condition.wait nhả đúng mutex khi chờ.

### Bài tập 13 — Bảo toàn permit ở trạng thái trung gian

Capacity C=4, có producer đã acquire empty_slots nhưng chưa enqueue và chưa release filled_slots. Có luôn đúng empty_slots+filled_slots=4 không?

**Đáp án:** Không nếu chỉ cộng **permit đang khả dụng** và bỏ qua permit producer đang giữ. Công thức bằng C chỉ đúng ở trạng thái ổn định không có reservation in-flight trong mô hình đơn giản. Phân tích đúng phải tính cả permit đang được các bước xử lý giữ tạm.

### Bài tập 14 — Timeout không phải EOF

Consumer đợi queue có item trong 0,5 giây rồi timeout; producer thêm item sau 0,6 giây. Consumer có thể kết luận mọi producer đã dừng không?

**Đáp án:** Không. Timeout chỉ cho biết predicate chưa đúng trong khoảng đợi tương ứng. Nó không nói **không còn job trong tương lai**. Muốn biết kết thúc, cần cờ closed hoặc giao thức producer-count/terminal state được bảo vệ.

### Bài tập 15 — Deadline trong vòng lặp

Một worker mỗi lần thức dậy đặt lại timeout 1 giây. Sau 100 lần notify vô ích, thời gian chờ tối đa có còn là 1 giây không?

**Đáp án:** Không. Nếu đặt lại nguyên timeout mỗi lần, tổng thời gian có thể kéo dài rất lâu. Cần tạo **deadline chung bằng đồng hồ monotonic** rồi mỗi lần chờ tính phần thời gian còn lại, hoặc dùng wait_for có timeout theo hợp đồng phù hợp.

### Bài tập 16 — Deadlock với hai mutex

Thread A lấy X rồi chờ Y; thread B lấy Y rồi chờ X. Nêu một thay đổi giao thức giúp tránh chu trình này.

**Đáp án:** Quy định thứ tự toàn cục: mọi tác vụ cần cả hai phải lấy **X trước Y**, rồi nhả theo thứ tự phù hợp. Có thể dùng try-lock/rollback hoặc giảm số khóa giữ đồng thời. Timeout chỉ hữu ích nếu đường timeout **trả tài nguyên và xử lý trạng thái** đúng.

### Bài tập 17 — Starvation và deadlock

Một worker liên tục không được nhận permit, nhưng các worker khác vẫn acquire/release và xử lý công việc. Đây có phải deadlock toàn hệ không?

**Đáp án:** Không nhất thiết. Hệ vẫn có tiến triển, nhưng worker cụ thể có thể bị **starvation**. Không có cam kết fairness/FIFO từ mọi semaphore; phải chọn cơ chế lập lịch hoặc giao thức ưu tiên nếu bounded waiting là một yêu cầu.

### Bài tập 18 — Cờ ready và notify

Một producer đặt ready=True ngoài lock rồi notify. Consumer kiểm tra ready trong một lock khác. Tại sao chương trình khó chứng minh đúng?

**Đáp án:** Kiểm tra và cập nhật predicate không cùng giao thức đồng bộ, có thể tạo race/visibility hoặc lost wakeup. Cần **một lock bảo vệ shared state**, và condition.wait thực hiện chờ dưới lock đó; hoặc dùng primitive atomic/event có hợp đồng tương ứng nếu bài toán thực sự chỉ cần một cờ.

### Bài tập 19 — Event và semaphore khác nhau

Một producer gọi Event.set() mười lần trước khi consumer đợi. Consumer có thể lấy mười permit bằng Event.wait() không?

**Đáp án:** Không. Event đại diện cho một **cờ trạng thái**; nhiều lần set khi đã set không tạo mười token. Nếu muốn đếm mười công việc cần semaphore đếm hoặc queue lưu từng item theo giao thức.

### Bài tập 20 — Barrier

Ba worker phải hoàn thành giai đoạn A trước khi bất kỳ worker nào bước sang B. Primitive nào phù hợp? Nếu một worker crash trước barrier thì sao?

**Đáp án:** Barrier cho ba parties là một lựa chọn. Nếu một worker không tới, hai worker còn lại có thể chờ mãi nếu không có timeout/broken-barrier handling. Cần chính sách lỗi và hủy để hệ thống không bị treo.

### Bài tập 21 — asyncio Semaphore và số task

Một chương trình tạo 100.000 coroutine rồi dùng asyncio.Semaphore(10) trong mỗi coroutine. Nó có bảo đảm chỉ có 10 coroutine tồn tại trong bộ nhớ không?

**Đáp án:** Không. Semaphore chỉ giới hạn số task **đi qua vùng acquire** cùng lúc. Nhiều coroutine/task vẫn có thể được tạo và chờ permit, tiêu tốn RAM. Cần một queue có giới hạn hoặc số worker cố định nếu muốn kiểm soát tổng số task đang tồn tại.

### Bài tập 22 — Quota trên bốn process

Một web service có bốn worker processes, mỗi process tạo semaphore 5 permit để gọi API. Quota toàn dịch vụ có chắc chỉ là 5 không?

**Đáp án:** Không. Nếu các semaphore hoàn toàn độc lập, có thể có **tối đa khoảng 20 lời gọi đồng thời** theo cấu hình cục bộ. Muốn một quota toàn cụm cần cơ chế điều phối chung hoặc áp đặt giới hạn ở upstream/gateway tương ứng.

### Bài tập 23 — Queue đã take nhưng job chưa hoàn thành

Queue depth=0, nhưng có ba worker đang xử lý và chưa ghi kết quả. Có được báo “mọi job đã hoàn tất” không?

**Đáp án:** Không. Queue rỗng chỉ nói không còn item **đang chờ lấy**; có thể có **in-flight jobs**. Cần theo dõi ack, trạng thái completed/failed và cơ chế retry nếu cần. task_done/join của queue in-memory cũng phải dùng đúng hợp đồng và không thay thế commit dữ liệu bền.

### Bài tập 24 — Phân tích throughput

Có ba permit dùng API chấm bài; mỗi lời gọi giữ permit trung bình 0,25 giây. Producer gửi 20 job/giây ổn định. Trong mô hình bỏ qua overhead, năng lực gọi API lý tưởng là bao nhiêu và queue sẽ ra sao?

**Đáp án:**

\[
\mu\approx\frac{3}{0{,}25}=12\text{ job/giây}.
\]

Nếu producer đưa vào 20 job/giây lâu dài, tốc độ tạo lớn hơn năng lực tiêu thụ: backlog tăng khoảng 8 job/giây cho đến khi bounded queue đầy và gây **backpressure** hoặc từ chối công việc. Tăng permit chỉ có ích nếu upstream có đủ năng lực; cần đo latency, giới hạn dịch vụ và trạng thái lỗi.

### Bài tập 25 — Hợp đồng distributed lease

Client A nhận lease với token 41, tạm dừng. Lease hết hạn, B nhận token 42 rồi ghi dữ liệu. A tỉnh dậy và gửi thao tác ghi bằng token 41. Chỉ có TTL đã bảo đảm an toàn chưa?

**Đáp án:** Chưa. A có thể tiếp tục tác động sau khi lease hết hạn nếu hệ thống đích không từ chối. Một giải pháp là **fencing token** được resource đích kiểm tra để từ chối token cũ theo thứ tự đã quan sát, kết hợp với cơ chế lease/ownership và giả định nhất quán phù hợp.

### Bài tập 26 — Sửa shutdown có thể treo

Một thread consumer dùng while True: sem.acquire(); item=pop(); process(item). Coordinator chỉ đặt stop=True rồi join consumer, nhưng queue đã rỗng và sem không còn permit. Vì sao join có thể treo?

**Đáp án:** Consumer đang ngủ trong sem.acquire, không được đánh thức chỉ vì stop=True. Cần giao thức hủy rõ như poison pills có số lượng phù hợp, cơ chế event/wakeup riêng, acquire có timeout kiểm tra cờ hoặc queue abstraction hỗ trợ close/shutdown. Không được giải quyết bằng cách release permit giả rồi pop trên queue rỗng **mà không có nhánh phân biệt shutdown**.

## 26. Tóm tắt và nguyên tắc ghi nhớ

**Semaphore** và **condition variable** đều giúp các tác vụ phối hợp, nhưng giải quyết những phần khác nhau của bài toán đồng thời:

\[
\boxed{
\begin{aligned}
\text{Semaphore:}\;&\text{cấp/đếm số permit theo giao thức},\\
\text{Condition:}\;&\text{đợi predicate của trạng thái dùng chung},\\
\text{Mutex:}\;&\text{bảo vệ critical section và bất biến state}.
\end{aligned}
}
\]

Semaphore rất phù hợp để giới hạn số lời gọi đồng thời tới tài nguyên có quota, còn condition dùng cùng mutex để đợi **queue không rỗng, queue còn chỗ, công việc đã sẵn sàng hoặc trạng thái shutdown**. Với condition, luôn kiểm tra predicate trong **while/wait_for**, bởi notification không giữ sẵn như permit và waiter có thể thức dậy khi trạng thái đã đổi.

Mô hình **producer–consumer** cho thấy cần quan tâm cả safety lẫn liveness. Queue hữu hạn phải giữ bất biến \(0\leq q\leq C\); semaphore phải không cấp quá N quyền; lock phải được nhả khi lỗi; notification phải phát khi predicate thay đổi; waiter cần có đường thoát khi đóng hệ. Một chương trình không vi phạm bất biến vẫn có thể **đứng mãi** do deadlock, starvation hoặc quên wakeup.

Trong chương trình thực tế, phải phân biệt **tài nguyên đang được bảo vệ** với **cơ chế thông báo** và **trạng thái nghiệp vụ**. Giới hạn queue capacity khác số worker và số permit gọi backend. Primitive trong một process không tự tạo giới hạn chung giữa các process/máy. Timeout không chứng minh công việc từ xa chưa xảy ra; consumer lấy job không đồng nghĩa job đã được xử lý và commit thành công.

Khi lựa chọn giải pháp, hãy lần lượt hỏi: **“Predicate nào phải đúng?”, “State ấy được bảo vệ bằng lock nào?”, “Ai có thể làm predicate đổi?”, “Tác vụ chờ có nhả đúng khóa không?”, “Ai đánh thức khi state thay đổi hoặc khi shutdown?”, “Permit được trả ở mọi đường lỗi chưa?”, “Điều kiện fairness và deadline là gì?”** và **“Có cơ chế bền vững/ack nếu process chết không?”**

Trả lời rõ những câu hỏi này sẽ giúp xây dựng các chương trình đồng thời **an toàn, có khả năng tiến triển và chịu lỗi tốt**, từ một hàng đợi trong bộ nhớ đến dịch vụ mạng, cơ sở dữ liệu và hệ thống xử lý công việc phân tán.