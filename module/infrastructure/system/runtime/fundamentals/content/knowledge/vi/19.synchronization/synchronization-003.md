# Semaphore và giới hạn số đơn vị truy cập đồng thời

Một hệ thống có thể nhận hàng nghìn yêu cầu cùng lúc, nhưng tài nguyên phía sau chỉ đủ phục vụ một số lượng nhỏ tại một thời điểm. Ví dụ, dịch vụ chỉ có 20 kết nối cơ sở dữ liệu, bộ xử lý ảnh chỉ có 4 worker hoặc một thiết bị chỉ cho phép một số thao tác đang hoạt động đồng thời. Nếu mọi công việc đều truy cập tài nguyên ngay khi được tạo, hệ thống có thể quá tải, tăng độ trễ hoặc làm cạn tài nguyên.

**Semaphore** là primitive đồng bộ dùng một bộ đếm permit để kiểm soát số đơn vị công việc có thể đi vào một vùng xử lý hoặc sử dụng một nhóm tài nguyên cùng lúc. Một công việc phải lấy được permit trước khi đi tiếp; khi hoàn tất, nó trả permit để công việc khác có thể sử dụng.

Bài học thuộc chương **Đồng bộ hóa** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Semaphore có thể được dùng giữa các luồng, tác vụ do runtime quản lý hoặc tiến trình, tùy primitive và phạm vi chia sẻ mà nền tảng cung cấp.

## 1. Semaphore giải quyết vấn đề gì?

Giả sử một dịch vụ có 20 connection tới cơ sở dữ liệu. Có thể có 500 request cùng muốn truy vấn, nhưng chỉ 20 request được phép giữ connection tại cùng thời điểm. Các request còn lại phải chờ, được xếp hàng hoặc bị từ chối theo chính sách.

Nếu không giới hạn:

- Quá nhiều connection có thể được mở hoặc mượn cùng lúc.
- Bộ nhớ và tài nguyên phụ trợ cho mỗi request tăng cao.
- Cơ sở dữ liệu bị quá tải và phản hồi chậm.
- Request timeout có thể lan truyền thành retry storm.

Nếu giới hạn bằng semaphore có 20 permit:

- Mỗi request cần lấy một permit trước khi dùng connection.
- Tối đa 20 request giữ permit cùng lúc.
- Request thứ 21 trở đi phải đợi hoặc xử lý timeout.
- Khi một request trả permit, một waiter có thể được đánh thức.

Semaphore vì thế có thể kiểm soát **mức đồng thời (concurrency limit)** độc lập với số lượng công việc đang tồn tại.

## 2. Permit và bộ đếm semaphore

Semaphore duy trì một số lượng **permit** (quyền truy cập). Với counting semaphore có giá trị hiện tại là N:

- Nếu còn permit, thao tác acquire/wait lấy một permit và bộ đếm giảm một.
- Nếu không còn permit, caller phải chờ cho tới khi có permit hoặc thao tác kết thúc do timeout/cancellation.
- Thao tác release/post trả một permit; bộ đếm tăng hoặc một waiter được đánh thức theo cơ chế primitive.

Ví dụ semaphore được khởi tạo với 3 permit:

```text
Ban đầu: 3 permit

Worker A acquire -> còn 2
Worker B acquire -> còn 1
Worker C acquire -> còn 0
Worker D acquire -> phải chờ

Worker B release -> một waiter có thể được đánh thức
Worker D nhận permit -> tiếp tục
```

Sơ đồ:

```mermaid
flowchart TD
    A["Semaphore có 3 permit"] --> B["A, B, C acquire"]
    B --> C["Bộ đếm còn 0"]
    C --> D["D acquire: chờ"]
    D --> E["B release permit"]
    E --> F["D được cấp permit"]
    F --> G["D tiếp tục công việc"]
```

Permit là quyền được vào vùng giới hạn, không nhất thiết là một đối tượng tài nguyên cụ thể. Với connection pool, permit có thể đại diện cho một connection slot; với giới hạn request, nó có thể chỉ đại diện cho một suất xử lý.

## 3. Hai thao tác cơ bản: acquire và release

Tên API có thể khác nhau giữa nền tảng, nhưng ý nghĩa thường tương đương:

| Thao tác | Tên gọi khác có thể gặp | Tác dụng |
| --- | --- | --- |
| Acquire | wait, P, down, take | Lấy một permit; chờ nếu không còn permit |
| Release | post, signal, V, up, give | Trả/thêm một permit và có thể đánh thức waiter |

Pseudocode:

```text
semaphore = Semaphore(initial_permits = 3)

function do_work():
    semaphore.acquire()
    try:
        use_limited_resource()
    finally:
        semaphore.release()
```

Điểm quan trọng là **release phải tương ứng với một acquire đã thành công**. Nếu acquire thất bại do timeout hoặc cancellation, caller không được release như thể mình đã lấy permit.

### 3.1. Acquire có thể chờ hoặc không chờ

Một số primitive hỗ trợ nhiều kiểu lấy permit:

- **Blocking acquire:** chờ cho đến khi có permit.
- **Try-acquire:** thử lấy ngay; nếu không có permit thì trả kết quả thất bại.
- **Timed acquire:** chờ tối đa một khoảng thời gian.
- **Interruptible/cancellable acquire:** có thể kết thúc chờ khi bị interrupt hoặc cancellation theo hợp đồng API.

Ứng dụng cần chọn hành vi phù hợp. Một request tương tác có thể không nên chờ vô hạn; một worker nội bộ có thể được phép chờ lâu hơn nếu queue và shutdown được quản lý đúng.

## 4. Counting semaphore và binary semaphore

### 4.1. Counting semaphore

**Counting semaphore** có thể quản lý từ 0 tới nhiều permit. Nó phù hợp khi cần giới hạn số lượng đơn vị đồng thời:

- Tối đa 10 truy vấn cơ sở dữ liệu đang chạy.
- Tối đa 4 tác vụ giải mã ảnh.
- Tối đa 32 request được xử lý trong một nhóm tài nguyên.
- Có 8 slot trống trong buffer hoặc queue.

Giá trị ban đầu thường phản ánh capacity được cho phép. Nếu semaphore đại diện cho tài nguyên hữu hạn, cần bảo đảm không có release thừa làm bộ đếm vượt capacity.

### 4.2. Binary semaphore

**Binary semaphore** có hai trạng thái permit: có một permit hoặc không có permit. Nó thường được dùng để báo hiệu giữa các đơn vị thực thi hoặc bảo vệ một đoạn xử lý đơn giản.

Tuy nhiên, binary semaphore không tự động giống mutex:

- Mutex thường có khái niệm ownership: luồng đã lock là bên có trách nhiệm unlock.
- Semaphore thường quản lý permit; primitive có thể cho phép một luồng khác release permit tùy ngữ nghĩa nền tảng.
- Mutex thường có quy tắc xử lý owner chết, priority inheritance hoặc kiểm tra unlock sai chủ sở hữu trên một số hệ thống.
- Binary semaphore có thể dùng như tín hiệu sự kiện; mutex được thiết kế để bảo vệ vùng tới hạn.

Không nên thay mutex bằng binary semaphore chỉ vì cả hai đều có trạng thái 0/1. Hãy chọn primitive theo hợp đồng ownership và đồng bộ cần thiết.

## 5. Semaphore khác mutex như thế nào?

Hai primitive đều có thể khiến công việc phải chờ, nhưng mục đích khác nhau.

| Tiêu chí | Semaphore | Mutex |
| --- | --- | --- |
| Trạng thái | Một hoặc nhiều permit | Khóa đang mở/đang bị giữ |
| Mục đích chính | Giới hạn số người dùng tài nguyên hoặc báo số lượng sự kiện | Bảo vệ vùng tới hạn và dữ liệu dùng chung |
| Số đơn vị cùng đi qua | Counting semaphore có thể cho phép N | Thường chỉ một owner giữ khóa tại một thời điểm |
| Ownership | Thường không gắn owner theo cùng cách mutex | Thường gắn với luồng/tác vụ sở hữu |
| Release/unlock | Trả permit theo hợp đồng semaphore | Owner hợp lệ nhả mutex |
| Ví dụ | Giới hạn 10 kết nối, 4 worker | Bảo vệ cập nhật cấu trúc dữ liệu |

Semaphore không tự bảo vệ tính nhất quán của một cấu trúc dữ liệu. Nếu nhiều worker lấy các permit khác nhau rồi cùng sửa một queue hoặc map, vẫn cần mutex, atomic hoặc một giao thức đồng bộ khác cho dữ liệu đó.

Ngược lại, mutex không biểu diễn trực tiếp “có 10 slot khả dụng”. Có thể xây dựng bộ đếm và condition variable, nhưng semaphore đã cung cấp mô hình permit phù hợp hơn cho bài toán đếm.

## 6. Giới hạn số đơn vị truy cập đồng thời

Một ứng dụng có thể tạo nhiều tác vụ hơn số tài nguyên cho phép. Semaphore tạo một cổng kiểm soát:

1. Tác vụ được tạo hoặc nhận từ queue.
2. Tác vụ acquire permit.
3. Nếu có permit, tác vụ đi vào vùng xử lý giới hạn.
4. Nếu hết permit, tác vụ chờ hoặc bị từ chối theo chính sách.
5. Khi hoàn tất, tác vụ release permit.
6. Tác vụ đang chờ tiếp theo có thể tiếp tục.

### 6.1. Công thức giới hạn

Nếu semaphore được khởi tạo với N permit và mỗi tác vụ giữ đúng một permit trong toàn bộ thời gian sử dụng tài nguyên, số tác vụ đồng thời trong vùng được bảo vệ không vượt quá N.

Ví dụ:

```text
MAX_CONCURRENT = 8
semaphore = Semaphore(8)

function handle_request(request):
    semaphore.acquire()
    try:
        call_expensive_service(request)
    finally:
        semaphore.release()
```

Nếu 100 request cùng tới, tối đa 8 request được thực hiện đoạn xử lý có giới hạn tại cùng thời điểm. Những request còn lại có thể chờ ở semaphore; điều này không có nghĩa chỉ có 8 request tồn tại trong toàn hệ thống.

### 6.2. Semaphore giới hạn đoạn nào?

Permit chỉ giới hạn công việc nằm trong phạm vi acquire/release. Nếu acquire quá sớm, tác vụ có thể giữ permit trong lúc chờ dữ liệu hoặc thực hiện phần không cần tài nguyên, làm giảm năng lực sử dụng.

Nếu acquire quá muộn, nhiều tác vụ có thể cùng tiêu thụ tài nguyên trước khi đi qua cổng giới hạn.

Nên đặt vùng giữ permit sát với đoạn thực sự sử dụng tài nguyên cần giới hạn, đồng thời giữ permit đủ lâu để bảo đảm không vượt capacity.

## 7. Ví dụ: giới hạn connection tới cơ sở dữ liệu

Giả sử ứng dụng có pool 12 connection. Semaphore có 12 permit để giới hạn số request được phép mượn connection.

```text
db_slots = Semaphore(12)

function query_database(sql):
    db_slots.acquire()
    try:
        connection = pool.acquire_connection()
        try:
            return connection.execute(sql)
        finally:
            pool.release_connection(connection)
    finally:
        db_slots.release()
```

Trong thiết kế thực tế, connection pool có thể đã tự quản lý giới hạn và hàng đợi riêng. Khi đó thêm semaphore bên ngoài có thể là dư thừa hoặc tạo hai tầng chờ. Nên chọn một cơ chế có ownership rõ ràng hoặc định nghĩa rõ vai trò của từng lớp.

### 7.1. Vì sao cần trả permit trong mọi đường đi?

Nếu truy vấn ném lỗi hoặc timeout mà không release permit, một permit bị mất. Sau nhiều lần lỗi, semaphore có thể cạn dù không còn request nào thực sự dùng connection. Đây là **permit leak**.

Dùng finally, scope guard, defer hoặc cơ chế cleanup tương đương để bảo đảm permit được trả sau khi acquire thành công.

### 7.2. Không release hai lần

Nếu một đường lỗi release permit rồi finally lại release lần nữa, bộ đếm có thể vượt capacity. Khi đó nhiều tác vụ hơn mức giới hạn có thể đi vào vùng xử lý.

Một số semaphore không có giới hạn tối đa nên over-release làm tăng permit vô hạn; một số bounded semaphore phát hiện và báo lỗi khi release vượt số permit tối đa. Không nên dựa vào việc primitive tự phát hiện lỗi; thiết kế ownership và cleanup phải chính xác.

## 8. Producer-consumer và bounded buffer

Semaphore thường dùng để đồng bộ số lượng item và slot trong buffer có dung lượng cố định.

Giả sử buffer có N slot:

- Semaphore `empty_slots` khởi tạo N: số slot trống.
- Semaphore `full_slots` khởi tạo 0: số item có thể lấy.
- Mutex bảo vệ thao tác cập nhật cấu trúc queue.

Pseudocode:

```text
Producer:
    empty_slots.acquire()
    lock(buffer_mutex)
    buffer.push(item)
    unlock(buffer_mutex)
    full_slots.release()

Consumer:
    full_slots.acquire()
    lock(buffer_mutex)
    item = buffer.pop()
    unlock(buffer_mutex)
    empty_slots.release()
    process(item)
```

Sơ đồ:

```mermaid
flowchart TD
    P["Producer"] --> A["Acquire empty slot"]
    A --> B["Lock buffer"]
    B --> C["Push item"]
    C --> D["Unlock buffer"]
    D --> E["Release full slot"]
    E --> Q["Buffer"]
    Q --> F["Consumer acquire full slot"]
    F --> G["Lock buffer"]
    G --> H["Pop item"]
    H --> I["Unlock buffer"]
    I --> J["Release empty slot"]
    J --> A
```

Hai semaphore biểu diễn hai điều kiện đếm khác nhau. Mutex bảo vệ cấu trúc queue khỏi các thao tác push/pop đồng thời. Chỉ dùng semaphore không tự làm cho các thao tác trên buffer trở nên an toàn nếu nhiều producer/consumer cùng sửa cấu trúc dữ liệu.

## 9. Semaphore giới hạn worker pool

Một worker pool có thể có 100 tác vụ đang chờ nhưng chỉ muốn tối đa 6 tác vụ thực hiện phần CPU hoặc I/O tốn kém tại cùng thời điểm.

Có thể dùng semaphore để giới hạn số tác vụ đi vào đoạn xử lý:

```text
expensive_slots = Semaphore(6)

worker(task):
    expensive_slots.acquire()
    try:
        perform_expensive_step(task)
    finally:
        expensive_slots.release()
```

Nếu mục tiêu là giới hạn số worker thread tồn tại, semaphore không thay thế việc cấu hình kích thước pool. Nếu mục tiêu là giới hạn số tác vụ đang dùng một tài nguyên, semaphore có thể bổ sung cho pool.

Phân biệt:

- **Worker count:** số worker thread/task runner được tạo.
- **Queue capacity:** số tác vụ có thể chờ trong hàng đợi.
- **Concurrency limit:** số tác vụ đang ở trong đoạn xử lý giới hạn.
- **Rate limit:** số thao tác được phép bắt đầu trong một đơn vị thời gian.

Semaphore thường giới hạn concurrency, không tự giới hạn tốc độ bắt đầu theo giây. Muốn rate limit cần token bucket, leaky bucket, fixed/sliding window hoặc cơ chế tương đương.

## 10. Weighted semaphore: tác vụ tiêu thụ nhiều permit

Không phải tác vụ nào cũng dùng cùng lượng tài nguyên. Một tác vụ nhỏ có thể cần một slot, còn tác vụ lớn cần bốn slot. **Weighted semaphore** cho phép acquire/release một số permit theo trọng lượng.

Ví dụ:

```text
capacity = 10 permits

small_job.acquire(1)
large_job.acquire(4)

... thực hiện công việc ...

large_job.release(4)
small_job.release(1)
```

Nếu tổng permit đang được giữ là 7, một tác vụ cần 4 permit phải chờ dù vẫn còn 3 permit. Đây là hành vi đúng nếu tác vụ cần đủ tài nguyên cùng lúc.

### 10.1. Đánh đổi fairness

Nếu waiter đầu hàng đợi cần 8 permit nhưng hiện chỉ có 5 permit rảnh, các waiter phía sau chỉ cần 1 permit có thể:

- Được phép vượt lên để tăng mức sử dụng tài nguyên, nhưng waiter lớn có thể bị đói.
- Phải đợi theo FIFO để bảo đảm thứ tự, nhưng 5 permit rảnh có thể không được dùng trong lúc chờ.

Chính sách phụ thuộc mục tiêu fairness và utilization. Không phải mọi weighted semaphore đều có cùng quy tắc cấp permit.

## 11. Fairness, starvation và thứ tự đánh thức

Khi có nhiều waiter, semaphore cần quyết định ai nhận permit tiếp theo. Một số primitive có thể gần FIFO; một số không cam kết thứ tự; một số ưu tiên waiter theo chính sách riêng.

### 11.1. FIFO fairness

Nếu waiter được phục vụ theo thứ tự vào hàng đợi, công việc đến trước thường có cơ hội nhận permit trước. Điều này giúp giảm starvation nhưng có thể làm giảm utilization trong một số trường hợp, đặc biệt với weighted acquire.

### 11.2. Starvation

**Starvation** xảy ra khi một waiter liên tục không nhận được permit dù hệ thống vẫn cấp permit cho các công việc khác. Nguyên nhân có thể là:

- Primitive không bảo đảm fairness.
- Tác vụ mới liên tục acquire trước waiter cũ.
- Một số waiter giữ permit quá lâu.
- Ưu tiên hoặc weighted request khiến một nhóm luôn bị bỏ qua.

### 11.3. Fairness có chi phí

Hàng đợi FIFO hoặc reservation có thể cần đồng bộ và bookkeeping nhiều hơn. Nếu mục tiêu là thông lượng tối đa, một primitive không fairness có thể nhanh hơn nhưng cần đánh giá tail latency và starvation.

Không nên mặc định semaphore là FIFO. Nếu ứng dụng phụ thuộc thứ tự, cần chọn primitive có cam kết rõ ràng hoặc xây dựng hàng đợi cấp quyền ở tầng ứng dụng.

## 12. Async semaphore và không chặn worker

Trong runtime có event loop hoặc user-level task, acquire có thể được thiết kế theo kiểu bất đồng bộ:

```text
async function handle_request(request):
    await async_semaphore.acquire()
    try:
        await call_remote_service(request)
    finally:
        async_semaphore.release()
```

Nếu hết permit, task có thể chuyển sang trạng thái waiting và nhường worker/event loop để xử lý tác vụ khác. Khi permit được trả, runtime đánh thức task.

Khác biệt chính:

- **Blocking semaphore:** caller/OS thread có thể bị chặn khi chờ.
- **Async semaphore:** task bị suspend; worker có thể tiếp tục chạy task khác.

Async semaphore không tự làm thao tác bên trong trở nên bất đồng bộ. Nếu task gọi một API blocking trên worker duy nhất, worker vẫn có thể bị chặn. Cần dùng API I/O phù hợp và hiểu mô hình scheduler.

## 13. Timeout, cancellation và shutdown

Một tác vụ chờ permit có thể cần kết thúc trước khi permit xuất hiện:

- Request hết deadline.
- Người dùng hủy thao tác.
- Service đang shutdown.
- Tài nguyên phía sau không còn khả dụng.

Một số API hỗ trợ timed acquire hoặc cancellable acquire. Khi acquire timeout/cancel, thao tác phải báo rõ là permit chưa được lấy. Caller chỉ release nếu acquire đã thành công.

Pseudocode:

```text
acquired = semaphore.try_acquire(timeout)
if not acquired:
    return BUSY_OR_TIMEOUT

try:
    perform_work()
finally:
    semaphore.release()
```

Khi shutdown, cần xác định:

- Tác vụ đang giữ permit được phép hoàn tất hay bị yêu cầu hủy?
- Waiter chưa lấy permit được đánh thức và trả lỗi thế nào?
- Permit có được trả khi tác vụ bị cancel không?
- Callback hoàn tất muộn có thể release trùng không?
- Resource thực tế có được đóng trước khi permit được trả không?

Trả permit quá sớm có thể khiến tác vụ mới đi vào trong khi tài nguyên cũ vẫn đang được sử dụng. Trả quá muộn có thể làm giảm capacity. Thời điểm release phải khớp với thời điểm tài nguyên thực sự không còn bị chiếm dụng.

## 14. Lỗi thường gặp khi dùng semaphore

### 14.1. Permit leak

Acquire thành công nhưng một đường thực thi không release. Sau nhiều lần, semaphore cạn dù tài nguyên không còn được sử dụng.

**Cách phòng tránh:** đặt cleanup trong finally/scope guard; kiểm tra mọi nhánh return, exception, timeout và cancellation.

### 14.2. Over-release

Release nhiều lần hơn số acquire thành công. Bộ đếm có thể vượt capacity và làm mất tác dụng giới hạn.

**Cách phòng tránh:** gắn ownership của permit với một scope hoặc token; chỉ một nơi chịu trách nhiệm release; dùng bounded semaphore hoặc assertion nếu nền tảng hỗ trợ.

### 14.3. Giữ permit quá lâu

Tác vụ acquire rồi thực hiện công việc không cần tài nguyên, chờ người dùng hoặc đợi một hệ thống khác. Capacity bị chiếm dù tài nguyên mục tiêu không được sử dụng.

**Cách phòng tránh:** đặt acquire/release quanh đoạn thực sự dùng tài nguyên; không giữ permit qua thời gian chờ không cần thiết.

### 14.4. Acquire theo thứ tự gây deadlock

Một tác vụ lấy permit từ semaphore A rồi chờ B; tác vụ khác lấy B rồi chờ A. Nếu không còn permit có thể giải phóng, cả hai có thể chờ mãi.

**Cách phòng tránh:** quy định thứ tự lấy tài nguyên nhất quán, tránh nested acquire không cần thiết, dùng timeout hoặc thiết kế lại để không giữ permit khi chờ permit khác.

### 14.5. Semaphore đặt sai phạm vi

Semaphore được tạo riêng cho từng request hoặc từng worker thay vì dùng chung. Khi đó mỗi bản có capacity riêng và tổng concurrency có thể vượt giới hạn mong muốn.

**Cách phòng tránh:** đặt semaphore ở đúng phạm vi chia sẻ của tài nguyên cần giới hạn: process, service instance, host hoặc cụm phân tán tùy mục tiêu.

### 14.6. Dùng semaphore thay cho rate limiter

Semaphore giới hạn số tác vụ đang hoạt động, nhưng nếu tác vụ hoàn thành rất nhanh, số lần bắt đầu mỗi giây vẫn có thể rất cao.

**Cách phòng tránh:** nếu cần giới hạn request/giây, dùng rate limiter; có thể kết hợp semaphore để giới hạn số request đang chạy.

## 15. Semaphore và giới hạn tài nguyên ở nhiều phạm vi

Một giới hạn có thể áp dụng ở nhiều cấp:

| Phạm vi | Ví dụ | Điều cần lưu ý |
| --- | --- | --- |
| Một hàm hoặc một thành phần | Tối đa 4 tác vụ xử lý ảnh trong module | Semaphore phải được chia sẻ giữa các caller cần cùng giới hạn |
| Một tiến trình | Tối đa 12 kết nối DB cho toàn process | Các thread/task phải dùng cùng primitive |
| Nhiều tiến trình trên một máy | Nhiều worker cùng chia sẻ thiết bị | Cần semaphore liên tiến trình hoặc cơ chế OS phù hợp |
| Nhiều máy trong cụm | Tối đa 30 job cùng dùng một dịch vụ ngoài | Cần cơ chế phân tán, lease, timeout và xử lý lỗi mạng |

Semaphore trong bộ nhớ của một tiến trình không tự giới hạn tổng tài nguyên trên nhiều tiến trình. Nếu mỗi tiến trình có semaphore 10 permit và có 5 tiến trình, tổng có thể lên tới 50 đơn vị đồng thời.

### 15.1. Distributed semaphore

Trong hệ thống phân tán, semaphore có thể được xây dựng bằng một dịch vụ điều phối hoặc kho dữ liệu có thao tác nguyên tử. Cần xử lý thêm:

- Máy khách mất kết nối sau khi lấy permit.
- Lease hết hạn trong khi công việc cũ vẫn đang chạy.
- Client cũ tiếp tục thao tác sau khi permit đã được cấp cho client mới.
- Đồng hồ và timeout giữa các máy không hoàn toàn đồng nhất.
- Retry có thể tạo acquire/release trùng.

Một số thiết kế dùng **lease** có thời hạn và **fencing token** tăng đơn điệu để hệ thống tài nguyên từ chối thao tác từ owner cũ. Lease đơn thuần không đủ nếu client cũ vẫn có thể tiếp tục ghi sau khi hết hạn.

Distributed semaphore là bài toán điều phối có lỗi mạng và failure mode riêng; không thể thay bằng một semaphore local trên từng máy nếu giới hạn cần áp dụng toàn cụm.

## 16. Semaphore có bảo đảm visibility không?

Primitive semaphore thường có ngữ nghĩa đồng bộ đi kèm, nhưng chi tiết memory ordering phụ thuộc API và nền tảng. Nếu một luồng ghi dữ liệu rồi release semaphore, luồng khác acquire permit tương ứng có thể được bảo đảm nhìn thấy cập nhật trước đó theo hợp đồng của primitive.

Tuy nhiên, không nên tự suy ra mọi semaphore trên mọi hệ thống đều cung cấp cùng một memory-order guarantee. Cần đọc tài liệu của primitive cụ thể, nhất là khi dùng shared memory, thiết bị hoặc cơ chế liên tiến trình.

Ngoài ra, semaphore chỉ bảo vệ dữ liệu nếu giao thức sử dụng nó thực sự bao quanh thao tác đọc/ghi cần bảo vệ. Lấy một permit rồi sửa một cấu trúc dữ liệu không liên quan tới vùng được giới hạn không tự làm cấu trúc đó an toàn.

## 17. Chọn giá trị permit như thế nào?

Không nên chọn capacity chỉ theo số CPU hoặc số request tối đa. Giá trị phù hợp phụ thuộc tài nguyên thực sự cần giới hạn:

- Với connection pool, giới hạn thường liên quan tới số connection được cấp và khả năng chịu tải của database.
- Với CPU-bound work, concurrency hợp lý có thể gần với số CPU khả dụng, nhưng cần đo và xét các tác vụ khác.
- Với I/O-bound work, có thể cho phép nhiều tác vụ chờ I/O hơn số CPU, nhưng cần giới hạn memory, socket và downstream.
- Với API bên ngoài, cần tuân thủ quota và khả năng phục vụ của hệ thống đích.
- Với buffer, capacity cần cân bằng burst absorption và bộ nhớ.

### 17.1. Ví dụ ước lượng ban đầu

Giả sử database chịu tải ổn định với 30 truy vấn đồng thời, còn các truy vấn khác làm p99 tăng mạnh. Có thể bắt đầu thử semaphore 24 hoặc 28 permit, rồi đo:

- Throughput truy vấn.
- p95/p99 latency.
- Thời gian chờ permit.
- Số request timeout.
- Số connection thực tế.
- CPU, memory và queue depth ở database.

Nếu tăng permit làm throughput không tăng nhưng latency tăng, giới hạn cao hơn có thể chỉ làm downstream quá tải. Nếu permit quá thấp và thời gian chờ tăng trong khi database còn dư năng lực, có thể thử tăng dần.

Đây là quy trình đo, không phải công thức capacity chung cho mọi hệ thống.

## 18. Đo lường và chẩn đoán semaphore

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Configured capacity | Tổng permit tối đa được cấu hình |
| Available permits | Số permit hiện còn khả dụng |
| Acquired permits | Số permit đang được giữ |
| Waiter count | Số tác vụ đang chờ lấy permit |
| Acquire wait duration | Thời gian chờ để lấy permit |
| Acquire timeout/cancel count | Số lần không lấy được permit do timeout/hủy |
| Hold duration | Thời gian một tác vụ giữ permit |
| Over-release/error count | Số lần release sai hoặc vượt capacity nếu đo được |
| Throughput behind semaphore | Số công việc đi qua vùng giới hạn mỗi giây |
| Downstream latency | Độ trễ của tài nguyên được bảo vệ |

Với bounded semaphore đơn giản, có thể kiểm tra invariant:

```text
available_permits + acquired_permits = capacity
```

Đẳng thức này giả định không có permit được tạo/hủy động, không tính waiter chưa acquire và số liệu được lấy nhất quán. Với weighted semaphore, cần tính tổng trọng lượng permit đang được giữ.

### 18.1. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Waiter tăng liên tục | Capacity thấp, downstream chậm hoặc hold duration dài | Đo thời gian giữ permit và latency tài nguyên |
| Không còn permit dù không thấy công việc đang chạy | Permit leak hoặc tác vụ bị kẹt | Theo dõi owner/token và mọi đường cleanup |
| Concurrency vượt giới hạn | Over-release hoặc nhiều semaphore instance độc lập | Kiểm tra phạm vi chia sẻ và số lần release |
| Throughput thấp dù tài nguyên rảnh | Capacity quá thấp hoặc semaphore đặt sai đoạn | Đo utilization và thời gian chờ |
| Một số waiter chờ rất lâu | Thiếu fairness hoặc starvation | Kiểm tra thứ tự cấp permit và hold duration |
| Shutdown bị treo | Waiter hoặc holder không được cancel/đánh thức | Kiểm tra cancellation, timeout và cleanup |
| Request timeout trước khi vào xử lý | Chờ semaphore quá lâu | Đo acquire wait, queue depth và deadline |
| DB vẫn quá tải dù có semaphore | Semaphore không dùng chung toàn phạm vi hoặc giới hạn đặt quá cao | Kiểm tra số process/instance và tổng concurrency |

## 19. Ví dụ xuyên suốt: dịch vụ xử lý ảnh

Giả sử dịch vụ nhận 200 yêu cầu xử lý ảnh cùng lúc, nhưng chỉ có 4 bộ tăng tốc phần cứng và mỗi tác vụ cần một bộ tăng tốc. Semaphore 4 permit giới hạn số tác vụ đang sử dụng nhóm thiết bị.

### 19.1. Luồng xử lý

1. Request được đưa vào queue.
2. Worker lấy request.
3. Worker acquire một permit.
4. Worker mượn thiết bị còn khả dụng và xử lý ảnh.
5. Worker hoàn tất hoặc nhận lỗi.
6. Worker trả thiết bị và release permit.
7. Worker tiếp theo được đánh thức.

### 19.2. Điều gì xảy ra nếu xử lý lỗi?

Nếu thiết bị báo lỗi sau khi acquire, worker vẫn phải trả tài nguyên và permit đúng một lần. Nếu thao tác hủy chưa thực sự dừng ở thiết bị, không được release permit quá sớm vì tác vụ phần cứng có thể vẫn chiếm thiết bị.

### 19.3. Chọn chính sách khi chờ

- Request tương tác có deadline ngắn có thể trả BUSY/429 khi không lấy được permit trong thời gian cho phép.
- Tác vụ batch có thể chờ trong queue với giới hạn dung lượng.
- Khi queue đầy, hệ thống cần backpressure hoặc từ chối sớm.
- Khi shutdown, worker đang chờ permit cần được đánh thức hoặc hủy theo chính sách.

Semaphore giới hạn số tác vụ đang sử dụng thiết bị; queue giới hạn số tác vụ chờ. Hai giới hạn này giải quyết hai vấn đề khác nhau.

## 20. Các nhầm lẫn thường gặp

**“Semaphore luôn là mutex.”** Không đúng. Counting semaphore quản lý nhiều permit; mutex bảo vệ vùng tới hạn với ownership rõ ràng.

**“Có 10 permit nghĩa là chỉ có 10 task tồn tại.”** Không đúng. Nó chỉ giới hạn số task đã acquire và đang ở trong phạm vi được bảo vệ.

**“Semaphore tự giới hạn request mỗi giây.”** Không đúng. Nó giới hạn số công việc đồng thời, không trực tiếp giới hạn tốc độ bắt đầu.

**“Release lúc nào cũng an toàn.”** Không đúng. Release thừa có thể làm bộ đếm vượt capacity; release sau acquire thất bại là lỗi.

**“Mọi semaphore đều FIFO.”** Không đúng. Fairness tùy primitive và triển khai; cần kiểm tra hợp đồng nếu thứ tự quan trọng.

**“Một semaphore local giới hạn được toàn cụm.”** Không đúng. Mỗi process có thể có bộ đếm riêng; giới hạn toàn cụm cần primitive phân tán hoặc một bộ điều phối dùng chung.

**“Semaphore bảo vệ mọi dữ liệu dùng chung.”** Không đúng. Nó chỉ điều phối permit; cấu trúc dữ liệu vẫn cần đồng bộ phù hợp nếu nhiều worker cùng sửa.

**“Async semaphore làm mọi thao tác không block.”** Không đúng. Nó có thể suspend task khi chờ permit, nhưng một API blocking bên trong vẫn có thể chặn worker.

## 21. Tự kiểm tra

**Câu 1.** Semaphore khởi tạo với 5 permit. Tối đa bao nhiêu tác vụ có thể giữ permit cùng lúc nếu mỗi tác vụ chỉ acquire một permit?

**Trả lời:** Tối đa 5 tác vụ trong phạm vi được bảo vệ, miễn là không có over-release hoặc nhiều instance semaphore độc lập.

**Câu 2.** Một request acquire permit thành công rồi gặp exception. Khi nào cần release?

**Trả lời:** Khi request đã ngừng sử dụng tài nguyên được giới hạn và cleanup hoàn tất theo hợp đồng; release phải được thực hiện đúng một lần, kể cả trên đường lỗi.

**Câu 3.** Vì sao semaphore có 10 permit không có nghĩa chỉ 10 request tồn tại?

**Trả lời:** Các request chưa acquire có thể đang ở queue hoặc chờ semaphore. Permit chỉ giới hạn số request đang giữ quyền đi qua vùng giới hạn.

**Câu 4.** Khi nào dùng counting semaphore thay mutex?

**Trả lời:** Khi cần cho phép một số lượng N công việc hoặc tài nguyên cùng hoạt động, ví dụ giới hạn connection hoặc worker. Nếu cần bảo vệ dữ liệu với một owner độc quyền, mutex thường phù hợp hơn.

**Câu 5.** Semaphore có thể giới hạn 100 request/giây không?

**Trả lời:** Không trực tiếp. Semaphore giới hạn số request đang chạy đồng thời; giới hạn tốc độ cần rate limiter.

**Câu 6.** Vì sao distributed semaphore cần lease hoặc fencing token?

**Trả lời:** Client có thể mất kết nối hoặc tiếp tục chạy sau khi quyền đã hết hạn và được cấp cho client khác. Lease giới hạn thời gian giữ quyền; fencing token giúp tài nguyên từ chối thao tác đến muộn từ owner cũ.

**Câu 7.** Vì sao producer-consumer thường dùng cả semaphore lẫn mutex?

**Trả lời:** Semaphore đếm số slot trống và item có sẵn; mutex bảo vệ thao tác cập nhật cấu trúc queue. Hai primitive giải quyết hai khía cạnh khác nhau.

**Ghi nhớ:** **Semaphore quản lý permit để giới hạn số đơn vị truy cập đồng thời.** Acquire lấy quyền và có thể phải chờ; release trả quyền để công việc khác tiếp tục. Counting semaphore phù hợp với giới hạn N, binary semaphore có thể dùng để báo hiệu nhưng không mặc nhiên thay mutex. Muốn dùng an toàn, phải trả permit đúng một lần sau acquire thành công, đặt phạm vi giới hạn đúng, xử lý timeout/cancellation và đo cả thời gian chờ lẫn thời gian giữ permit trong runtime của chương trình/phần mềm nói chung.
