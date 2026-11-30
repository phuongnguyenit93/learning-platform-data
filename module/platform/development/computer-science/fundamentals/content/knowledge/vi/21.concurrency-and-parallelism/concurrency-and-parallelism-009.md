# Nhóm luồng, hàng đợi công việc và giới hạn số việc đang xử lý

## 1. Vì sao không tạo một luồng mới cho mỗi công việc?

Giả sử một nền tảng học tập phải xử lý nhiều yêu cầu cùng lúc: chấm điểm bài kiểm tra, ghi tiến độ vào cơ sở dữ liệu, gửi thông báo và tổng hợp thống kê. Một yêu cầu có thể tốn rất ít CPU nhưng phải **chờ mạng hoặc DB**. Nếu thực hiện mọi việc tuần tự, công việc đang chờ có thể khiến công việc khác bị trì hoãn.

Phản ứng đơn giản là tạo một luồng (*thread*) cho từng yêu cầu. Nhưng nếu hàng chục nghìn yêu cầu đến cùng lúc, cách làm này có thể gây:

- Tốn bộ nhớ cho stack và dữ liệu trạng thái mỗi thread.
- Tăng chi phí tạo/hủy thread và context switching.
- Tranh chấp CPU, lock, socket hoặc connection DB.
- Tăng số hoạt động đang thực thi vượt khả năng phục vụ của tài nguyên phía sau.
- Khó dừng chương trình, xử lý lỗi và kiểm soát quá tải.

Thay vì tạo thread không giới hạn, ta sử dụng **nhóm luồng (thread pool)**: một tập worker có thể tái sử dụng, lấy công việc từ **hàng đợi công việc (work queue)** và thực thi trong phạm vi **giới hạn đồng thời**.

~~~text
            Công việc đến từ nhiều nơi
                       |
                       v
                 [ Bộ tiếp nhận ]
                       |
                  Bounded queue
             +---------+---------+
             | T1 | T2 | T3 | ... |
             +----+----+----+-----+
                  |       | 
             +----+-------+------+
             |                   |
          Worker 1            Worker 2       ... Worker C
             |                   |
             v                   v
        CPU / I/O / DB      CPU / I/O / DB
             |                   |
             +------ kết quả ----+
~~~

Trong sơ đồ, **`C`** là số worker tối đa đang làm việc cùng lúc theo pool; hàng đợi chứa các việc **đang chờ được nhận**. Giới hạn số worker và giới hạn độ dài queue **là hai tham số khác nhau**.

Bài này thuộc chương **Đồng thời và song song**, module **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung giúp nối tư duy thuật toán, cấu trúc dữ liệu, độ phức tạp, hệ điều hành, I/O, mạng và cơ sở dữ liệu với cách tổ chức một chương trình phục vụ nhiều công việc thực tế.

### 1.1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt **thread, worker, task, pool, queue, in-flight** và **backpressure**.
2. Vẽ quá trình một task từ lúc đến, đợi trong queue, chạy trên worker đến khi thành công hoặc thất bại.
3. Giải thích vì sao `max_workers=8` **không tự giới hạn hàng đợi ở tám phần tử**.
4. Sử dụng `ThreadPoolExecutor` và `Future` của Python, nhận kết quả/ngoại lệ đúng cách.
5. Viết worker queue có **giới hạn dung lượng**, `task_done` và quá trình shutdown được kiểm soát.
6. Dùng **semaphore** để giới hạn số công việc đang xử lý hoặc đang được gửi vào executor.
7. Đọc các đại lượng **arrival rate, service rate, queueing delay, utilization, Little's Law**.
8. Nhận diện **race condition, deadlock, starvation, retry storm, unbounded backlog**.
9. Phân biệt bài toán **I/O-bound** với **CPU-bound**, chọn thread/process/async phù hợp.
10. Thiết kế một phương án xử lý yêu cầu có timeout, cancellation, kết quả và metrics rõ ràng.

### 1.2. Ranh giới mô hình

Các ví dụ dùng Python 3 và API tiêu chuẩn để minh họa. Chúng không thay thế kiểm thử, giám sát hay cấu hình của hệ thống production. Hiệu năng và mức độ song song phụ thuộc **Python implementation**, phiên bản, khả năng GIL/free-threading, hệ điều hành, phần cứng, loại tác vụ và tài nguyên ngoài như DB.

Không được đọc một sơ đồ pool như cam kết “hai worker luôn chạy trên hai CPU core khác nhau”: **đồng thời** và **song song vật lý** là hai ý niệm khác nhau.

## 2. Thread, task, worker, pool và queue là gì?

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Process** | Đơn vị thực thi có không gian tài nguyên và bảo vệ của OS theo mô hình | Một tiến trình chạy dịch vụ |
| **Thread** | Luồng điều khiển có stack/trạng thái thực thi; các thread trong process thường chia sẻ bộ nhớ | Thread đọc socket, thread ghi DB |
| **Task / job / work item** | Một đơn vị công việc logic có đầu vào và kết quả/lỗi | “Chấm bài của S-101” |
| **Worker** | Thực thể nhận và thực thi task, có thể là thread/process/coroutine tùy kiến trúc | Worker thread 1 |
| **Pool** | Tập worker hoặc tài nguyên được quản lý/tái sử dụng | 8 worker threads |
| **Work queue** | Cấu trúc giữ task chưa được worker nhận xử lý | Queue chờ 200 bài |
| **Concurrency limit** | Số công việc có thể hoạt động đồng thời trong phạm vi quy định | Tối đa 8 task chạy |
| **Queue capacity** | Số task chờ tối đa mà queue lưu | Tối đa 100 task chưa chạy |
| **In-flight** | Các việc đã được chấp nhận nhưng chưa kết thúc theo định nghĩa của hệ thống | Đang chờ + đang chạy |
| **Backpressure** | Cơ chế yêu cầu bên tạo task chậm lại khi bên tiêu thụ không theo kịp | `queue.put` chờ khi đầy |
| **Future / Promise** | Đại diện kết quả của công việc có thể hoàn tất về sau | `Future.result()` |

Một số hệ thống dùng từ **worker** cho process thay vì thread. Muốn trao đổi chính xác, nên ghi rõ “thread worker”, “process worker” hoặc “async task worker”.

### 2.1. Task không phải thread

Một task là **đơn vị việc phải làm**. Thread là **tài nguyên thực thi**. Một thread worker có thể chạy nhiều task **lần lượt** trong suốt vòng đời của nó:

~~~text
Worker 1:
  nhận T1 -> hoàn tất T1 -> nhận T4 -> hoàn tất T4 -> nhận T7 ...
~~~

Do đó `N` task không đồng nghĩa tạo `N` thread. Đây là lợi ích cơ bản của mô hình pool.

### 2.2. Thread chia sẻ bộ nhớ trong cùng process

Hai thread thường có stack riêng nhưng có thể truy cập những đối tượng chung trên heap hoặc dữ liệu toàn cục của process. Điều đó cho phép dùng chung queue và cache kết quả, nhưng cũng tạo rủi ro **race condition** khi nhiều thread đọc/ghi cùng trạng thái mà thiếu đồng bộ.

### 2.3. Queue chứa dữ liệu hay chức năng?

Một queue có thể chứa:

- Cặp `(function, args)` để worker gọi.
- Đối tượng `Job` có `id`, payload, deadline và metadata.
- ID của bản ghi trong database, để worker tự tải dữ liệu.
- Một thông điệp đã serialize nếu queue nằm ngoài process.

Thiết kế task nên mô tả rõ **kết quả**, **lỗi**, **khả năng retry** và **quyền sở hữu dữ liệu**, không chỉ “chạy một hàm nào đó”.

## 3. Đồng thời khác song song và khác bất đồng bộ

**Concurrency (đồng thời)** là khả năng nhiều công việc cùng tiến triển trong một khoảng thời gian, có thể được xen kẽ.

**Parallelism (song song)** là việc nhiều phép xử lý thực sự diễn ra cùng lúc trên nhiều đơn vị thực thi.

**Asynchrony (bất đồng bộ)** là cách tổ chức lấy kết quả về sau thay vì yêu cầu người gọi giữ luồng điều khiển đợi kết quả ngay.

~~~text
Đồng thời trên một lõi (mô hình):
Thời gian --->
CPU: [T1][T2][T1][T3][T2][T3]

Song song trên hai lõi:
Thời gian --->
Core A: [T1------][T3------]
Core B: [T2----------][T4--]
~~~

Một thread pool có thể tạo concurrency vì nhiều task đang chạy hoặc chờ độc lập; nó **có thể** chạy song song thật nếu runtime và OS cho phép, nhưng điều đó không được bảo đảm chỉ từ tên “thread pool”.

### 3.1. I/O-bound và CPU-bound

- **I/O-bound:** phần lớn thời gian chờ network, file, DB hoặc thiết bị; nhiều task có thể chồng lấp thời gian đợi.
- **CPU-bound:** phần lớn thời gian dành cho tính toán; tăng số task/thread chưa chắc tăng throughput nếu CPU hoặc runtime đã là giới hạn.

Ví dụ gọi API mạng rồi chờ 200 ms có thể phù hợp với nhiều thread hoặc async. Ví dụ chạy một thuật toán tính toán thuần Python hàng tỷ phép toán có thể cần hướng khác để tận dụng đa lõi.

### 3.2. “Có 16 thread” không nói lên hiệu năng

Cần biết:

- Bao nhiêu thread **runnable** hay đang chờ I/O?
- Có bao nhiêu CPU core và mức sử dụng CPU?
- Có GIL hoặc khóa chung nào giới hạn thực thi?
- Các task có tranh một connection DB hay một mutex?
- Mỗi task chiếm bao nhiêu bộ nhớ và bao lâu?

Một pool lớn hơn không tự giải quyết bottleneck ở DB hoặc CPU.

## 4. Vì sao thread pool tồn tại?

Một pool tạo hoặc duy trì worker để **tái sử dụng** thay vì tạo và hủy thread cho từng task. Nó có thể cung cấp:

1. **Giới hạn worker:** không cho quá nhiều thread thực thi task cùng lúc trong pool.
2. **Lập lịch hàng đợi:** task mới chờ khi tất cả worker đang bận.
3. **Tái sử dụng:** giảm chi phí khởi tạo/hủy cho nhiều task nhỏ.
4. **Thu thập kết quả:** future, callback hoặc kênh kết quả riêng.
5. **Quản lý vòng đời:** shutdown, từ chối submit mới, đợi task đang chạy.
6. **Điều phối lỗi:** ghi nhận exception, retry hoặc báo thất bại theo hợp đồng.

Một số pool tạo thread **lười (lazy)** khi có công việc, một số tạo sẵn. Một số hỗ trợ thay đổi quy mô động, ưu tiên hoặc work stealing. Không nên suy rằng mọi pool có cùng chính sách scheduling và queue.

### 4.1. Vòng lặp của một worker

~~~text
while pool chưa dừng:
    task = chờ_lấy_từ_queue()
    nếu task là tín hiệu dừng:
        kết thúc
    thử:
        result = execute(task)
        thông_báo_thành_công(result)
    nếu có lỗi:
        thông_báo_thất_bại(error)
    cuối cùng:
        đánh_dấu_task_đã_được_xử_lý()
~~~

Đây là **pseudo-code**. Vị trí đánh dấu hoàn tất và cách xử lý cancellation phải được lựa chọn cẩn thận; “đánh dấu đã lấy ra khỏi queue” không có nghĩa “nghiệp vụ đã commit”.

### 4.2. Worker có thể bị chặn

Nếu một worker gọi một API blocking, nó không nhận task tiếp theo cho tới khi cuộc gọi trả về. Pool vẫn có thể làm việc vì worker khác xử lý những task khác; nếu **tất cả** worker đều bị chặn, queue sẽ tích lũy công việc mới.

### 4.3. Thread không phải tài nguyên miễn phí

Thêm worker có thể tăng stack memory, context switch, cache contention và số hoạt động đồng thời ở tầng dưới. Nếu hệ thống có giới hạn 10 connection DB, một pool 500 worker cùng đợi lấy connection có thể tạo rất nhiều overhead mà không tăng throughput DB.

## 5. Dòng đời task: submitted, queued, running và terminal

Một task có thể đi qua những trạng thái logic:

~~~text
        SUBMITTED
            |
      được chấp nhận?
        /          \
      Có           Không
      |              |
      v              v
    QUEUED         REJECTED
      |
  worker nhận
      |
      v
    RUNNING
      |
      +--------+-------------+
      |        |             |
      v        v             v
   SUCCESS   FAILED       CANCELLED
~~~

Sơ đồ đơn giản hóa; một task có thể được thực thi ngay khi submit, hoặc cancellation có thể thành công **trước khi chạy** và không dừng một task đã chạy.

### 5.1. Từ “in-flight” phải có định nghĩa

Có hai cách đếm thường gặp:

- **Active / running:** task đang thực sự được worker thực thi.
- **Outstanding / in-flight:** task đã được chấp nhận và chưa đạt trạng thái terminal, gồm **queued + running**.

Một API nói “giới hạn in-flight = 20” có thể khác một API chỉ giới hạn “running = 20”. Khi thiết kế alert và quota cần ghi rõ đang đếm theo cách nào.

### 5.2. Hàng đợi không nói gì về thứ tự hoàn thành

Một queue FIFO có thể cấp task theo thứ tự `T1,T2,T3`. Nhưng nếu có hai worker, `T2` có thể hoàn thành trước `T1` vì thời gian xử lý khác nhau.

**FIFO dequeue order ≠ FIFO completion order.**

### 5.3. Task bị lỗi vẫn phải có trạng thái kết thúc

Nếu một worker gặp exception rồi bỏ qua nó mà không đánh dấu việc đã lấy khỏi queue, hệ thống có thể đợi mãi ở `queue.join()`. Ngược lại, nếu đánh dấu xong trước khi lưu kết quả đúng cách, phía điều phối có thể tưởng tác vụ nghiệp vụ đã hoàn tất. Cần một **hợp đồng lifecycle** rõ ràng.

## 6. Hai giới hạn cần tách bạch: số worker và độ dài queue

Giả sử:

- `C=4` worker tối đa.
- Queue giữ được `Q=20` task đang chờ.

Trong một thiết kế đơn giản với một pool cố định, ở trạng thái đầy:

~~~text
4 task đang chạy trên worker
20 task đang chờ trong queue
--------------------------------
24 task đã được chấp nhận nhưng chưa hoàn tất
~~~

Tổng outstanding lý tưởng tối đa:

\[
N_{\text{outstanding}}\le C+Q.
\]

Công thức đúng trong **mô hình** mà mỗi worker giữ tối đa một task, tất cả công việc chờ đều nằm trong queue được giới hạn và không có buffer/queue phụ khác. Nếu phía tiếp nhận giữ thêm task ở danh sách tạm, hoặc có retry queue riêng, tổng thực tế có thể lớn hơn.

### 6.1. max_workers không đồng nghĩa max_queue_size

Nếu chỉ giới hạn `max_workers=4` nhưng cho phép submit hàng triệu task vào một hàng đợi không bị ràng buộc, ta đã giới hạn **số task đang chạy**, nhưng **không giới hạn số task đang chờ**.

Đây là một nguyên nhân phổ biến gây:

- Memory pressure hoặc out-of-memory.
- Task chờ quá lâu đến khi không còn có ích.
- Shutdown kéo dài.
- Timeout dây chuyền khi backlog tiếp tục lớn.
- Khó quan sát vì CPU chưa chắc quá cao trong khi hàng đợi tăng.

### 6.2. Queue capacity khác số request chờ ngoài hệ thống

Ngay cả khi `queue.maxsize=20`, producer có thể còn chờ ở:

- Socket receive buffer.
- HTTP server accept queue.
- Gateway hoặc load balancer.
- Bounded semaphore trước khi submit.
- DB pool hoặc message broker.

Giới hạn ở một điểm **không có nghĩa toàn bộ hệ thống chỉ có 20 việc đang chờ**. Nên xét ranh giới và đường đi của request.

## 7. FIFO queue, bounded queue và tính đúng đồng thời

Một **queue** thường cung cấp phép đưa vào (*enqueue/put*) và lấy ra (*dequeue/get*). Với FIFO, phần tử vào trước được cấp ra trước theo chính sách queue.

### 7.1. Queue đồng bộ giữa các thread

Một queue dùng chung cho nhiều worker cần cơ chế đồng bộ để tránh:

- Hai worker cùng lấy một phần tử vì race.
- Một producer ghi đè vùng dữ liệu chưa tiêu thụ.
- Mất task khi nhiều producer submit cùng lúc.
- Trạng thái queue bị hỏng do cập nhật không nguyên tử.

Python `queue.Queue` được thiết kế cho **giao tiếp nhiều thread** và cung cấp `put/get` cùng cơ chế chờ phù hợp. Không nên tự dùng một `list` chia sẻ rồi giả định mọi chuỗi thao tác `append/pop/check-length` đều là giao thức đa luồng an toàn trong mọi Python runtime.

### 7.2. Bounded queue

Với `queue.Queue(maxsize=10)`, tại thời điểm đó queue giữ nhiều nhất 10 phần tử **đang chờ trong queue** theo hợp đồng của nó. `put` mặc định có thể chờ khi đầy, hoặc `put_nowait` có thể báo `queue.Full`.

### 7.3. FIFO chỉ là một chính sách

Một hệ thống có thể cần:

- **Priority queue:** việc quan trọng được ưu tiên, nhưng dễ gây starvation nếu liên tục có ưu tiên cao.
- **Deadline-aware scheduling:** việc quá hạn được loại bỏ/ưu tiên theo policy.
- **Fair scheduling:** chia lượt giữa người dùng/tenant/loại công việc.
- **Work stealing:** worker rảnh lấy việc từ queue của worker khác theo cơ chế pool.
- **Per-key serialization:** mọi cập nhật cùng một học viên/tài khoản không được chạy song song nếu yêu cầu tính đúng.

Mỗi chính sách có chi phí và điều kiện đúng riêng. Không có một queue duy nhất tối ưu cho mọi nghiệp vụ.

## 8. Backpressure: khi đầu vào nhanh hơn tốc độ xử lý

**Backpressure** là phản hồi từ hệ thống xử lý tới nguồn tạo công việc để **giảm tốc, chờ, từ chối hoặc điều chỉnh lượng công việc**, thay vì tích lũy backlog không giới hạn.

Giả sử:

- Tốc độ task đến `\lambda=100` task/s.
- Pool hoàn tất tối đa `\mu_{\text{total}}=60` task/s, giả định bền vững.

Nếu hệ thống cứ nhận hết và không có giới hạn, trong một khoảng tải ổn định backlog tăng trung bình:

\[
\Delta Q\approx(\lambda-\mu_{\text{total}})\Delta t.
\]

Sau 10 giây theo mô hình:

\[
(100-60)\times10=400\text{ task}.
\]

Nếu mỗi task đang chờ giữ một payload lớn, RAM có thể tăng nhanh ngay cả khi tất cả worker đều bận tối đa.

### 8.1. Bốn chiến lược khi queue đầy

| Chính sách | Cách làm | Đánh đổi |
| --- | --- | --- |
| **Block producer** | `put` chờ có chỗ | Truyền áp lực ngược lại; tăng latency bên gửi |
| **Reject** | Báo overloaded/busy | Bảo vệ hệ thống; phía gọi cần retry hợp lệ |
| **Drop** | Bỏ việc theo quy tắc rõ ràng | Mất dữ liệu; chỉ hợp lệ khi nghiệp vụ cho phép |
| **Coalesce/replace** | Gộp hoặc chỉ giữ sự kiện mới nhất | Giảm tải nhưng thay ngữ nghĩa sự kiện |

Với sự kiện “cập nhật biểu đồ tạm thời”, bỏ các giá trị cũ có thể chấp nhận. Với sự kiện “ghi nhận học viên đã hoàn thành bài kiểm tra”, **âm thầm drop** có thể vi phạm nghiệp vụ. Chính sách khi đầy phải dựa vào **hợp đồng dữ liệu**, không chỉ tối ưu tốc độ.

### 8.2. Từ chối là một phần của thiết kế chịu tải

Một server có thể trả HTTP `429` hoặc `503` theo ý nghĩa và chính sách thích hợp khi quá tải. Mức thành công/thất bại phải được **quan sát và xử lý có chủ đích**, không được lén cho request chờ vô hạn.

### 8.3. Queue hữu hạn không tự tạo throughput

Tăng queue từ 100 lên 10.000 giúp **hấp thụ burst lớn hơn**, nhưng **không làm worker thực thi nhanh hơn** khi nguồn lực giới hạn. Nếu arrival rate liên tục cao hơn service rate, mọi queue hữu hạn cuối cùng sẽ đầy.

## 9. Arrival rate, service rate và utilization

Để chọn quy mô pool, cần hiểu một số đại lượng:

- `\lambda`: **arrival rate** (task/s đến hệ thống).
- `S`: **service time** trung bình của một task khi chạy trên worker, không tính thời gian chờ queue nếu định nghĩa theo mô hình.
- `\mu=1/E[S]`: service rate trung bình của **một worker**, khi mô hình đơn giản cho phép.
- `C`: số worker.
- `\rho`: tỷ lệ tải tương đối so với năng lực xử lý danh nghĩa.

Với `C` worker tương đương, công việc độc lập, không có bottleneck chia sẻ và overhead đáng kể, có thể ước tính:

\[
\rho=\frac{\lambda}{C\mu}
     =\frac{\lambda E[S]}{C}.
\]

Ví dụ `\lambda=40` task/s, mỗi worker cần trung bình `E[S]=0.1` s/task, `C=5`:

\[
\rho=\frac{40\times0.1}{5}=0.8.
\]

Đây là **80% năng lực danh nghĩa** trong mô hình. Trong thực tế, service time có thể tăng khi concurrency tăng do tranh chấp CPU/DB, nên công thức không phải bảo đảm throughput thực tế.

### 9.1. Tại sao ρ gần 1 làm queue nhạy cảm?

Khi một hệ thống gần bão hòa, các biến động đến ngẫu nhiên hoặc service time dài có thể làm queue tăng mạnh. Chỉ vì `\lambda<C\mu` trên trung bình **không có nghĩa không bao giờ có hàng chờ**.

Một hệ thống với tải ổn định gần 100% thường thiếu biên dự phòng để hấp thụ burst và những task chậm.

### 9.2. Không thay công thức cho các tài nguyên không độc lập

Nếu mọi worker dùng chung một DB chỉ xử lý tối đa 20 query/s, mở thêm 100 worker không làm DB tự xử lý 100 query/s. Công thức `C\mu` chỉ hợp lý khi giả định năng lực worker **không bị giới hạn bởi nguồn chung**.

Phải xác định bottleneck thực: CPU, network, DB pool, lock, disk, memory bandwidth hoặc rate limit của dịch vụ ngoài.

## 10. Little's Law: liên hệ concurrency, throughput và thời gian

**Little's Law** cho hệ thống ổn định theo điều kiện thích hợp:

\[
L=\lambda W.
\]

Trong đó:

- `L`: số công việc trung bình **trong phạm vi hệ thống đang xét**.
- `\lambda`: tốc độ công việc qua hệ thống (theo phạm vi nhất quán).
- `W`: thời gian trung bình một công việc ở trong phạm vi ấy.

### 10.1. Ví dụ concurrency trung bình

Một API hoàn tất `200` request/s với thời gian trung bình end-to-end `0.05` s:

\[
L=200\times0.05=10.
\]

Trung bình có khoảng **10 request** ở trong hệ thống theo ranh giới đo. Không được coi đây là 10 thread cần thiết trong mọi thiết kế: request có thể ở queue, đang đợi I/O, đang tính toán hoặc đi qua những dịch vụ khác.

### 10.2. Little's Law cho queue riêng

Nếu một queue ổn định có arrival/throughput `100` task/s và **queue wait trung bình** `0.02` s:

\[
L_q=100\times0.02=2\text{ task đang chờ trung bình}.
\]

Phải dùng **queue wait** nếu đang tính độ dài queue, không dùng tổng response time gồm cả service.

### 10.3. Công thức ước lượng số công việc đồng thời cần thiết

Với workload I/O-bound và thời gian hoạt động `W` tương đối ổn định, số công việc concurrent thường được ước lượng sơ bộ:

\[
C_{\text{needed}}\approx \lambda W.
\]

Đây là **điểm xuất phát để thử nghiệm**, không phải đáp án tối ưu khi có các giới hạn CPU, DB connections, tail latency, variation hoặc queueing. Nên đo load thật và chọn biên an toàn.

### 10.4. Không suy p99 từ giá trị trung bình

Little's Law liên hệ **các giá trị trung bình**, không hứa request p99 hoàn thành trong `W` hoặc queue không vượt `L` tại một thời điểm burst. Để kiểm soát tail latency cần xét phân bố service time, deadline, admission control và các giới hạn cụ thể.

## 11. Python queue.Queue: giao tiếp có giới hạn giữa nhiều thread

Python `queue.Queue` hỗ trợ nhiều producer và consumer thao tác `put/get` với đồng bộ phù hợp.

~~~python
import queue

tasks = queue.Queue(maxsize=3)
tasks.put("A")
tasks.put("B")
tasks.put("C")

try:
    tasks.put_nowait("D")
except queue.Full:
    print("Queue đang đầy")

print(tasks.get())  # A
tasks.task_done()
~~~

Trong ví dụ đơn giản này, queue giữ tối đa ba item đang chờ. Nếu producer gọi `put` khi queue đầy, lời gọi có thể đợi cho tới khi có vị trí trống; `put_nowait` báo `queue.Full`.

### 11.1. Những thao tác quan trọng

| Lệnh | Ý nghĩa |
| --- | --- |
| `put(item)` | Đưa item vào; có thể chờ khi đầy |
| `put(item, timeout=t)` | Đợi tối đa theo timeout, đầy thì báo `Full` |
| `put_nowait(item)` | Không đợi; đầy thì báo `Full` |
| `get()` | Đợi có item rồi lấy |
| `get(timeout=t)` | Đợi có giới hạn; hết thời gian thì báo `Empty` |
| `task_done()` | Đánh dấu một item đã lấy được xử lý xong ở mức quản lý queue |
| `join()` | Đợi bộ đếm item chưa được `task_done` trở về 0 |
| `qsize()` | Số item quan sát được tại thời điểm gọi, có thể thay đổi ngay sau đó |

### 11.2. Đừng dùng qsize để thay cơ chế đồng bộ

Trong chương trình có nhiều thread, kết quả `qsize()` có thể **thay đổi ngay sau khi hàm trả**. Vì thế:

~~~python
# KHÔNG phải giao thức đồng bộ đáng tin cậy:
# if tasks.qsize() < 3:
#     tasks.put_nowait(item)
~~~

Một producer khác có thể đưa item vào giữa phép kiểm tra và `put_nowait`. Code vẫn phải xử lý `queue.Full` hoặc dùng `put` có timeout đúng hợp đồng.

### 11.3. task_done không phải commit DB

`task_done` thông báo item đã được xử lý theo quy trình queue; nó **không bảo đảm** công việc nghiệp vụ đã hoàn tất hay một transaction đã commit. Worker cần báo kết quả/lỗi ở một cơ chế khác nếu ứng dụng phải biết thành công thực sự.

### 11.4. queue.Queue khác asyncio.Queue

`queue.Queue` dành cho giao tiếp giữa **các OS thread**. `asyncio.Queue` dùng cho **coroutine trên event loop**, có các thao tác `await queue.put/get` và không được mặc định dùng như một queue thread-safe xuyên các OS thread.

## 12. ThreadPoolExecutor: submit hàm, tái sử dụng worker

`concurrent.futures.ThreadPoolExecutor` quản lý một nhóm thread và cung cấp `Future` đại diện kết quả của các hàm đã gửi.

~~~python
from concurrent.futures import ThreadPoolExecutor, as_completed
import time


def fetch_record(record_id: int) -> str:
    time.sleep(0.05)  # Mô phỏng chờ I/O.
    return f"record-{record_id}"


with ThreadPoolExecutor(max_workers=3) as pool:
    futures = [pool.submit(fetch_record, i) for i in range(6)]

    for future in as_completed(futures):
        print(future.result())
~~~

Kết quả có thể in **không theo đúng thứ tự submit** vì `as_completed` trả future theo thứ tự hoàn thành.

### 12.1. max_workers chỉ giới hạn worker

`max_workers=3` giới hạn số thread worker mà executor tạo và dùng để thực thi hàm đồng thời trong pool này. Nó **không** đặt một giới hạn công khai về tổng số task mà chương trình có thể submit.

~~~python
with ThreadPoolExecutor(max_workers=3) as pool:
    futures = [pool.submit(fetch_record, i) for i in range(100_000)]
~~~

Dù chỉ ba worker đang chạy, rất nhiều task/future có thể ở trạng thái chưa hoàn tất, tạo áp lực bộ nhớ. Không được suy từ tên `max_workers` rằng “hàng đợi tối đa cũng chỉ ba”.

### 12.2. Khối with và shutdown

Khi thoát khối `with` theo hợp đồng executor, thread pool thực hiện shutdown và đợi các task đã gửi hoàn tất theo cách quản lý của thư viện. Nếu một task chặn mãi ở I/O không có timeout, việc shutdown đợi cũng có thể bị kéo dài.

## 13. Future: lấy kết quả, lỗi, timeout và cancellation

Một `Future` có thể ở trạng thái chưa chạy, đang chạy, đã hoàn tất, đã lỗi hoặc đã được hủy thành công theo điều kiện API.

### 13.1. Nhận kết quả hoặc exception

~~~python
from concurrent.futures import ThreadPoolExecutor


def divide(a: int, b: int) -> float:
    return a / b


with ThreadPoolExecutor(max_workers=2) as pool:
    good = pool.submit(divide, 10, 2)
    bad = pool.submit(divide, 10, 0)

    print(good.result())  # 5.0

    try:
        bad.result()
    except ZeroDivisionError:
        print("Task thất bại vì chia cho 0")
~~~

Lỗi từ hàm worker được chuyển vào Future để bên dùng `result()` biết và xử lý. **Bỏ qua mọi Future** có thể khiến lỗi nghiệp vụ không được quan sát/đối soát đúng.

### 13.2. Timeout của result không dừng task

~~~python
from concurrent.futures import TimeoutError

try:
    answer = future.result(timeout=1.0)
except TimeoutError:
    print("Chờ quá giới hạn, task có thể vẫn đang chạy")
~~~

`result(timeout=1)` giới hạn thời gian **người gọi đợi**; nó không tự đặt deadline cho công việc đang làm tại worker.

### 13.3. cancel thường không ngắt thread đã chạy

`future.cancel()` có thể thành công khi task chưa bắt đầu. Nếu worker đã chạy, `cancel` thường không hủy được và không cung cấp cách an toàn để tùy tiện giết thread. Muốn dừng task đang chạy cần **cooperative cancellation** hoặc API I/O hỗ trợ timeout/hủy.

### 13.4. Callback trạng thái hoàn tất

~~~python
def on_done(future):
    try:
        print("Kết quả:", future.result())
    except Exception as exc:
        print("Lỗi task:", exc)


with ThreadPoolExecutor(max_workers=1) as pool:
    f = pool.submit(lambda: 42)
    f.add_done_callback(on_done)
~~~

Callback có thể được gọi ngay nếu Future đã hoàn tất khi đăng ký, hoặc chạy trong ngữ cảnh thread theo hợp đồng `Future`. Không nên thực hiện I/O lâu hoặc khóa phức tạp trong callback giải phóng tài nguyên quan trọng.

## 14. BoundedSemaphore: chặn submit khi có quá nhiều task outstanding

Một cách đặt **global in-flight limit** cho một executor là lấy một permit **trước khi submit** và trả permit **khi Future trở thành terminal**.

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
import time

MAX_OUTSTANDING = 8
permits = BoundedSemaphore(MAX_OUTSTANDING)


def work(x: int) -> int:
    time.sleep(0.02)
    return x * 2


def bounded_submit(pool, fn, *args, **kwargs):
    permits.acquire()  # Producer đợi nếu đã đủ 8 task outstanding.

    try:
        future = pool.submit(fn, *args, **kwargs)
    except BaseException:
        permits.release()
        raise

    def on_terminal(_future):
        permits.release()

    future.add_done_callback(on_terminal)
    return future


with ThreadPoolExecutor(max_workers=3) as pool:
    futures = [bounded_submit(pool, work, i) for i in range(12)]
    results = [future.result() for future in futures]

print(results)
~~~

### 14.1. Hai ngưỡng có ý nghĩa khác nhau

- `max_workers=3`: tối đa ba task **đang chạy** trong pool ở thời điểm tương ứng.
- `MAX_OUTSTANDING=8`: theo giao thức submit này, tối đa tám task **đã submit mà chưa terminal**.
- Khi ba worker bận và đủ tám outstanding, có thể có **tối đa năm task queued** trong mô hình này.

`BoundedSemaphore(8)` không có nghĩa chính internal queue được định nghĩa là `maxsize=8`.

### 14.2. Khi submit thất bại phải trả permit

Nếu executor đã shutdown hoặc `submit` ném exception, đoạn `except` trả permit để không mất capacity vĩnh viễn.

### 14.3. Future callback và hủy

Khi task hoàn tất, lỗi hoặc được cancel thành công, done callback được thực thi theo hợp đồng và permit được trả. Callback được viết **rất ngắn** để tránh làm chậm luồng xử lý completion.

### 14.4. Không giữ hàng triệu Future đã kết thúc

Trong ví dụ chỉ có 12 Future nên `futures` là list nhỏ. Nếu ứng dụng dài hạn **cất mọi Future vào một list** dù chúng đã hoàn tất, bộ nhớ vẫn tăng theo tổng số task lịch sử. Global outstanding limit không giới hạn kích thước **kho lưu kết quả/đối tượng Future đã hoàn tất**.

Cần **thu kết quả rồi bỏ tham chiếu**, ghi kết quả theo stream hoặc quản lý một cửa sổ nhỏ.

### 14.5. Bẫy submit lồng nhau

Một worker giữ permit rồi chờ có permit để submit task con vào **cùng pool và cùng semaphore** có thể deadlock nếu mọi permit đã bị giữ. Nên tránh blocking dependency lồng nhau trên cùng nhóm tài nguyên hoặc dùng coordinator/tầng pool phù hợp.

## 15. Worker queue hoàn chỉnh ở mức tối giản

Ví dụ này minh họa **bounded queue**, hai worker, kết quả, exception và cơ chế dừng rõ ràng.

~~~python
from queue import Queue
from threading import Thread
import time

STOP = object()
tasks = Queue(maxsize=3)
results = Queue()  # Demo hữu hạn; sản xuất phải giới hạn kênh kết quả.


def process(item: int) -> int:
    time.sleep(0.02)  # Mô phỏng I/O.
    return item * item


def worker(worker_id: int) -> None:
    while True:
        item = tasks.get()

        try:
            if item is STOP:
                return

            try:
                value = process(item)
            except Exception as exc:
                results.put((worker_id, item, False, repr(exc)))
            else:
                results.put((worker_id, item, True, value))
        finally:
            tasks.task_done()


threads = [
    Thread(target=worker, args=(i,), name=f"worker-{i}")
    for i in range(2)
]
for t in threads:
    t.start()

for value in range(10):
    tasks.put(value)  # Producer đợi khi 3 vị trí queue đều bận.

tasks.join()  # Mọi item thật đã có task_done.

for _ in threads:
    tasks.put(STOP)
tasks.join()

for t in threads:
    t.join()

collected = [results.get_nowait() for _ in range(10)]
print(len(collected))  # 10
~~~

### 15.1. Vì sao task_done nằm trong finally?

Mỗi `get` cần có một `task_done` tương ứng để bộ đếm unfinished tasks về 0. Nếu `process` ném exception hoặc item là `STOP` mà quên `task_done`, `tasks.join()` có thể **chờ mãi**.

### 15.2. Một sentinel cho mỗi worker

Vì mỗi worker đang `get` trong vòng lặp riêng, ta đặt **mỗi worker một tín hiệu STOP**, sau khi đã chắc mọi producer không còn gửi task mới và các item trước đó đã xử lý theo hợp đồng.

`STOP=object()` tạo một giá trị chỉ dùng để báo dừng, được kiểm tra bằng `is`, tránh lẫn với payload hợp lệ như `None`.

### 15.3. Phân biệt queue kết quả

`results` được dùng để báo thành công/thất bại. Nếu sản phẩm chạy vô hạn mà không có consumer lấy kết quả, `results` vẫn tăng vô hạn dù `tasks` bounded. Trong production, cần giới hạn/kênh lưu phù hợp để **toàn bộ hệ thống** không giữ dữ liệu không giới hạn.

### 15.4. task_done không chứng minh DB commit

Worker đánh dấu task_done sau khi bắt exception và đưa kết quả thất bại vào `results`. Phía điều phối phải kiểm tra **success flag** hoặc trạng thái nghiệp vụ tương ứng trước khi công bố thành công.

### 15.5. Phạm vi minh họa

Code này có **một producer hữu hạn**, không có admission sau khi bắt đầu shutdown, xử lý các exception kế thừa từ `Exception` nhưng không thiết kế cho mọi trường hợp dừng bất thường như process kill. Thiết kế lâu dài cần quy tắc producer lifecycle, stop deadlines, metrics và hồi phục khi worker chết.

## 16. Shutdown có kiểm soát: đừng bỏ task hoặc treo mãi

Một quy trình **graceful shutdown** thường gồm:

1. **Ngừng nhận task mới** và thông báo cho producer.
2. **Drain hoặc cancel** các task đã nhận theo hợp đồng.
3. **Dừng worker** bằng sentinel/cancellation sau khi quyết định số phận backlog.
4. **Giải phóng tài nguyên**: file, socket, DB connection, thread/process.
5. **Đối soát kết quả**: task nào hoàn tất, thất bại, chưa được xử lý.

~~~text
RUNNING
   |
   v
STOP_ACCEPTING
   |
   v
DRAINING_OR_CANCELLING
   |
   v
STOP_WORKERS
   |
   v
TERMINATED
~~~

### 16.1. Vấn đề timeout ở worker

Nếu worker đang chặn trong một syscall mạng không có deadline, `join` hoặc `shutdown(wait=True)` có thể chờ rất lâu. Dùng timeout ở I/O và cooperative cancellation phù hợp để giới hạn thời gian dừng.

### 16.2. ThreadPoolExecutor.shutdown

~~~python
from concurrent.futures import ThreadPoolExecutor

pool = ThreadPoolExecutor(max_workers=2)

try:
    future = pool.submit(lambda: 42)
    print(future.result())
finally:
    pool.shutdown(wait=True)
~~~

Ở các phiên bản hỗ trợ `cancel_futures=True`, các Future **chưa chạy** có thể bị hủy; những task đang chạy **không tự bị giết**. `shutdown(wait=False)` cũng không nên được hiểu là đảm bảo process chấm dứt ngay.

### 16.3. Producer đang chặn trên queue đầy

Nếu shutdown đợi producer dừng, nhưng producer bị chặn ở `queue.put` vì queue đầy trong lúc worker đã bị yêu cầu dừng, có thể xảy ra deadlock. Cần tổ chức thứ tự dừng và timeout/đóng admission sao cho **luôn tồn tại đường tiến**.

## 17. Race condition: queue thread-safe không làm mọi dữ liệu tự an toàn

Các thread chia sẻ bộ nhớ và có thể cùng cập nhật một biến. Nếu phép tính cần đọc–sửa–ghi bị xen kẽ, có thể xảy ra **lost update**.

~~~text
counter = 0
Worker A đọc 0
Worker B đọc 0
Worker A ghi 1
Worker B ghi 1
=> Hai lần tăng nhưng kết quả chỉ 1 trong mô hình này.
~~~

Đây là mô hình xen kẽ để minh họa, không phải cam kết đúng lịch thực thi của một đoạn Python cụ thể.

### 17.1. Dùng lock để bảo vệ invariant

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

count = 0
lock = Lock()


def add_many(n: int) -> None:
    global count
    for _ in range(n):
        with lock:
            count += 1


with ThreadPoolExecutor(max_workers=4) as pool:
    futures = [pool.submit(add_many, 1000) for _ in range(4)]
    for future in futures:
        future.result()

print(count)  # 4000
~~~

Lock bảo vệ cập nhật nhiều bước trong **critical section**, miễn những đường truy cập cạnh tranh khác cũng dùng giao thức đồng bộ thích hợp.

### 17.2. Giữ critical section ngắn khi có thể

Một worker giữ global mutex trong lúc gọi API mạng chờ 2 giây có thể khiến những worker khác **chờ lock** dù CPU còn rảnh. Khi hợp đồng cho phép, nên tách I/O chậm khỏi vùng cập nhật trạng thái nhỏ.

Nhưng **không tùy tiện bỏ lock** nếu bất biến yêu cầu giữ nguyên tử qua nhiều bước; có thể cần transaction hoặc state machine.

### 17.3. queue.Queue chỉ đồng bộ thao tác queue

Nếu producer đưa một list mutable vào queue rồi vẫn sửa list trong lúc worker xử lý, queue thread-safe không loại bỏ race/aliasing trên **chính list ấy**. Có thể dùng immutable payload, copy hoặc chuyển quyền sở hữu rõ ràng.

### 17.4. Không dựa vào GIL để bảo đảm logic thread-safe

CPython có những phiên bản/cấu hình sử dụng GIL trong thực thi Python, nhưng không được suy rằng mọi biểu thức nhiều bước, thao tác extension hoặc bản Python free-threaded đều tự nguyên tử. Cần dùng những primitive được bảo đảm bởi API và hiểu mô hình bộ nhớ của runtime thực tế.

## 18. Deadlock: worker chờ task khác trong pool đã hết capacity

Một tình huống deadlock rất khó nhìn thấy là một task **giữ worker** rồi submit task con vào cùng pool và đợi kết quả.

~~~python
from concurrent.futures import ThreadPoolExecutor

# MÃ MINH HỌA DEADLOCK -- KHÔNG CHẠY TRỰC TIẾP!
def parent():
    child = pool.submit(lambda: 42)
    return child.result()

pool = ThreadPoolExecutor(max_workers=1)
outer = pool.submit(parent)
# parent chờ child, nhưng child cần chính worker đang chạy parent.
~~~

### 18.1. Vì sao thêm vài worker không là giải pháp tổng quát?

Với hai worker, hai task cha có thể **đồng thời** submit task con và đợi, khiến cả hai worker đều bị giữ. Nguyên nhân thực là **vòng phụ thuộc tài nguyên**, không chỉ số worker quá nhỏ.

### 18.2. Đổi kiến trúc phụ thuộc

Có thể để coordinator ở ngoài pool chịu trách nhiệm submit và thu kết quả; thay một bước blocking wait bằng callback, continuation hoặc event loop phù hợp; hoặc dùng pool riêng nếu thực sự có nhiều loại tác vụ cần độc lập.

### 18.3. Deadlock khác starvation/overload

- **Deadlock:** các bên chờ lẫn nhau, không bên nào tạo tiến độ.
- **Starvation:** một task liên tục không nhận tài nguyên do scheduling/priority.
- **Overload:** tốc độ task đến vượt năng lực phục vụ.
- **Livelock:** các bên hoạt động/đổi trạng thái nhưng không tiến đến mục tiêu.

Mỗi nguyên nhân cần cách xử lý khác. “Tăng max_workers” không tự sửa lock order sai hoặc một hàng đợi thiếu backpressure.

## 19. Thứ tự và fairness: FIFO nhận việc không phải FIFO kết quả

Giả sử queue có:

~~~text
T1: 500 ms
T2:  20 ms
T3:  20 ms

Worker A nhận T1.
Worker B nhận T2 và sau đó T3.
=> T2, T3 có thể hoàn thành trước T1.
~~~

Dù dequeue theo FIFO, **completion order** không nhất thiết là FIFO khi worker chạy nhiều task đồng thời.

### 19.1. Thứ tự cho cùng một key

Nếu nghiệp vụ yêu cầu các bản cập nhật của **cùng học viên** chạy theo thứ tự phiên bản, có thể dùng:

- **Partition theo student_id** để cùng key đi qua một worker/queue.
- **Per-key lock**, chú ý dọn lock khi key không còn dùng.
- **DB transaction/version check** hoặc optimistic concurrency.
- **Reorder buffer** nếu phải công bố kết quả theo đúng sequence.

Không được cho rằng một hàng đợi FIFO với nhiều worker tự bảo đảm thứ tự commit DB.

### 19.2. Priority và starvation

Priority queue ưu tiên việc gấp, nhưng nếu task ưu tiên cao đến liên tục, task ưu tiên thấp có thể **không được xử lý**. Có thể dùng aging, quota theo nhóm hoặc weighted fairness để giữ tiến độ cho mọi lớp workload quan trọng.

### 19.3. Task dài làm tăng tail latency

Một task rất dài giữ worker khiến các task ngắn sau đó chờ. Chia task dài thành bước nhỏ, tách pool theo lớp công việc hoặc giới hạn tối đa thời gian mỗi task có thể hữu ích; tuy nhiên cần kiểm tra thay đổi này không làm sai transaction hoặc overhead tăng quá nhiều.

## 20. Batching: nhiều việc nhỏ có thể được gom thành một việc lớn

Một task quá nhỏ có thể tốn gần hết thời gian cho submit, scheduling, Future allocation, syscall hoặc DB round-trip. **Batch processing** gom nhiều item trước khi chạy:

~~~text
Không batch: T1->DB, T2->DB, T3->DB ... T100->DB
Batch size 20: [T1..T20]->DB, [T21..T40]->DB, ...
~~~

Batching có thể giảm overhead, cải thiện data locality và tận dụng các API bulk. Nhưng nó **đổi lấy độ trễ**: item đầu trong batch phải chờ các item khác hoặc timeout.

Một thiết kế thường cần cả **max_batch_size** và **max_batch_wait**. Đừng đợi vô hạn chỉ để gom đủ batch. Nếu batch chỉ thành công một phần, cần hợp đồng báo kết quả từng item; retry cả batch phải tránh lặp side effect bằng idempotency.

## 21. Tách pool theo loại việc: bulkhead isolation

Một pool chung có thể bị nhóm công việc chậm chiếm hết:

~~~text
8 worker đều đang đợi API email 5 giây
1 request quan trọng để ghi kết quả học viên đến sau
=> request phải chờ dù CPU/DB còn năng lực.
~~~

**Bulkhead isolation** chia capacity theo loại task:

~~~text
             Admissions
               |
       +-------+-------+
       |               |
   Critical pool   Background pool
   4 workers       2 workers
   queue 100       queue 500
       |               |
  DB update         Email/API
~~~

Số liệu chỉ minh họa. Tách pool có thể giảm việc email chậm ảnh hưởng nhiệm vụ quan trọng. Tuy nhiên, các pool vẫn có thể chia sẻ CPU, RAM, NIC hoặc DB. **Pool isolation không tự cô lập mọi tài nguyên**.

Quá nhiều pool cũng có chi phí thread, memory và khó giám sát. Chỉ tách khi có khác biệt rõ về ưu tiên, thời gian chờ và tài nguyên downstream.

## 22. I/O-bound và CPU-bound: thread phù hợp việc nào?

### 22.1. Công việc I/O-bound

Một worker gọi API mạng có thể chờ 200 ms trong khi CPU thực dùng rất ít. Một nhóm worker giúp **chồng lấp những khoảng đợi** nếu mỗi yêu cầu độc lập và downstream cho phép concurrency.

~~~python
from concurrent.futures import ThreadPoolExecutor
import time


def simulated_api(x: int) -> int:
    time.sleep(0.1)
    return x * 10


with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(simulated_api, range(8)))

print(results)
~~~

`time.sleep` chỉ mô phỏng chờ; network thực có connection pool, timeout, rate limits và lỗi.

### 22.2. Công việc CPU-bound

~~~python
def cpu_heavy(n: int) -> int:
    total = 0
    for i in range(n):
        total += i * i
    return total
~~~

Với CPython thông thường có **GIL**, tăng số thread thường không làm đoạn tính toán thuần Python nặng này tăng tốc tuyến tính theo số core. Nhưng một số thư viện native có thể **giải phóng GIL**, và các bản build Python **free-threaded** hoặc runtime khác có đặc tính riêng. Không được tuyên bố “thread Python không bao giờ song song” cho mọi cấu hình.

### 22.3. Đọc nút thắt thật

Nếu CPU đã bão hòa, tăng thread thường làm thêm context switching và tranh chấp cache. Nếu các worker đang chờ connection DB, thêm worker không tăng số connection. Cần đo **CPU time, wall time, queue wait, external latency, throughput** trước khi chọn.

## 23. ProcessPoolExecutor: song song bằng nhiều process

Khi task CPU-bound độc lập và có thể chia nhỏ, `ProcessPoolExecutor` có thể dùng nhiều process để khai thác nhiều CPU core tùy môi trường.

~~~python
from concurrent.futures import ProcessPoolExecutor


def square_sum(n: int) -> int:
    return sum(i * i for i in range(n))


def main():
    jobs = [100_000, 200_000, 300_000, 400_000]

    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(square_sum, jobs))

    print(results)


if __name__ == "__main__":
    main()
~~~

### 23.1. Chi phí của process pool

- Process thường có **không gian địa chỉ riêng**.
- Task, input và output có thể phải serialize/deserialize qua IPC.
- Runtime và dữ liệu có thể dùng thêm RAM.
- Khởi tạo process tốn chi phí hơn nhiều thao tác thread thường gặp.
- Hàm/đối số phải có khả năng chuyển qua cơ chế multiprocessing phù hợp.

Không nên gửi object khổng lồ qua lại cho từng phép toán nhỏ rồi kỳ vọng luôn nhanh hơn.

### 23.2. max_workers vẫn không giới hạn toàn bộ outstanding

Chỉ có hai process worker không nghĩa hàng triệu task đã gửi đều không gây áp lực. Vẫn cần bounded admission, giới hạn dữ liệu giữ chờ, thu kết quả và lifecycle shutdown.

## 24. asyncio.Semaphore: concurrency limit cho coroutine

`asyncio.Semaphore` giới hạn số coroutine có thể đồng thời bước vào một vùng xử lý.

~~~python
import asyncio

sem = asyncio.Semaphore(4)


async def call_api(item: int) -> int:
    async with sem:
        await asyncio.sleep(0.05)
        return item * 10


async def main():
    results = await asyncio.gather(
        *(call_api(i) for i in range(12))
    )
    print(results)


if __name__ == "__main__":
    asyncio.run(main())
~~~

### 24.1. Task count có thể lớn hơn semaphore count

Trong ví dụ, `gather` có thể tạo/lập lịch 12 task, nhưng chỉ tối đa bốn task cùng thực thi đoạn trong semaphore. Nếu thay 12 bằng hàng triệu, ứng dụng vẫn có thể giữ hàng triệu **coroutine/task object đang chờ**.

Muốn giới hạn **bộ nhớ và số task được tạo**, cần queue hữu hạn hoặc **sliding window**: chỉ sinh thêm task khi task trước đã terminal.

### 24.2. Scope của semaphore

Nếu mỗi handler HTTP tự tạo `Semaphore(4)` thì nhiều handler có thể cùng thực hiện nhiều lần bốn request. Muốn **global limit trong process**, các handler phải chia sẻ một semaphore phù hợp. Chạy nhiều instance thì semaphore trong process không tự tạo limit toàn cụm.

### 24.3. Async không tự tăng tốc CPU-bound

Một coroutine CPU-heavy không có điểm nhường vẫn có thể chặn một event loop thread. Async phù hợp với việc **chồng lấp I/O waiting**, không tự tăng số CPU core tính toán.

## 25. asyncio.Queue: số worker cố định và hàng đợi có giới hạn

~~~python
import asyncio

STOP = object()


async def process_item(item: int) -> int:
    await asyncio.sleep(0.02)
    return item * item


async def run_pipeline():
    tasks = asyncio.Queue(maxsize=3)
    results = []  # Demo hữu hạn 10 item.
    errors = []

    async def worker():
        while True:
            item = await tasks.get()
            try:
                if item is STOP:
                    return

                try:
                    result = await process_item(item)
                except Exception as exc:
                    errors.append((item, repr(exc)))
                else:
                    results.append((item, result))
            finally:
                tasks.task_done()

    workers = [asyncio.create_task(worker()) for _ in range(2)]

    for item in range(10):
        await tasks.put(item)

    await tasks.join()

    for _ in workers:
        await tasks.put(STOP)

    await tasks.join()
    await asyncio.gather(*workers)

    return results, errors


if __name__ == "__main__":
    results, errors = asyncio.run(run_pipeline())
    print(len(results), len(errors))  # 10 0
~~~

### 25.1. Queue và worker thực hiện vai trò khác nhau

- Hai coroutine worker ⇒ tối đa hai `process_item` đang hoạt động trong pipeline này.
- `maxsize=3` ⇒ tối đa ba item **chờ trong queue**.
- `await tasks.put` đợi nếu queue đầy ⇒ backpressure tới producer.
- `task_done` trong `finally` giữ bộ đếm unfinished items cân bằng.
- `STOP` được gửi **mỗi worker một lần** sau khi xử lý các item thật.

### 25.2. Demo chưa tự là một hệ thống production

Ví dụ này không xử lý đầy đủ **external cancellation**: nếu mọi worker bị cancel khi queue còn item, `join` có thể kẹt vì không ai tiêu thụ item đó. Trong production cần state machine shutdown, cancel deadline, error policy và nơi lưu kết quả phù hợp.

`asyncio.Queue` không được coi là container **thread-safe** giữa nhiều OS threads. Nếu có thread ngoài cần gửi dữ liệu vào event loop, hãy dùng primitive được runtime hỗ trợ cho thread-safe scheduling.

## 26. Giới hạn theo tài nguyên: DB pool, API quota và buffer

Một task có thể cần nhiều tài nguyên liên tiếp:

~~~text
Task admitted
    |
    v
Worker permit
    |
    v
DB connection
    |
    v
External API concurrency permit
    |
    v
Result buffer / queue
~~~

| Giới hạn | Ý nghĩa |
| --- | --- |
| Worker count = 8 | Tối đa 8 task chạy trong thread pool |
| Waiting queue = 100 | Queue này chứa tối đa 100 item chờ |
| In-flight permits = 50 | Giới hạn tổng task đã submit và chưa terminal theo hợp đồng |
| DB connection pool = 10 | Tối đa 10 connection được pool cấp tại một thời điểm |
| External API = 20 calls | Tối đa 20 cuộc gọi đồng thời trong phạm vi điều phối |
| Rate limit = 100/s | Giới hạn **tốc độ** chấp nhận/gọi trong khoảng thời gian |
| Byte budget = 128 MiB | Giới hạn dung lượng payload đang được giữ |
| FD/socket count | Giới hạn file descriptor hoặc kết nối theo hệ điều hành |

### 26.1. Rate limit khác concurrency limit

Concurrency limit kiểm soát **bao nhiêu việc đang hoạt động**, rate limit kiểm soát **bao nhiêu việc bắt đầu trong một cửa sổ thời gian**.

Cùng concurrency = 10, nếu mỗi task mất 0,01 s thì thông lượng lý tưởng có thể cao; nếu mỗi task mất 10 s thì thông lượng rất thấp. Vì thế concurrency không tự xác định số task/s.

### 26.2. Thứ tự lấy permit cũng có thể gây deadlock

Nếu Task A giữ DB permit chờ API permit, còn Task B giữ API permit chờ DB permit, có thể hình thành **vòng đợi**. Cần thống nhất thứ tự lấy tài nguyên, trả trong `finally` và tránh giữ permit không cần thiết qua những chặng I/O dài.

### 26.3. Nhiều instance cần quota tổng

Mười instance, mỗi instance có giới hạn 20 calls ⇒ cụm có thể tạo tới 200 calls nếu mọi instance cùng bận. Nếu downstream chỉ chịu được 50, phải phân phối quota hoặc dùng một điều phối chung; semaphore riêng trong process không tạo global limit 50.

## 27. Queue wait, service time, timeout và deadline

Một request có thể hết thời hạn **khi chưa được worker lấy khỏi queue**.

### 27.1. Ba khoảng thời gian

- **Queue wait:** từ khi accepted đến khi worker bắt đầu.
- **Service time:** thời gian worker xử lý, có thể gồm blocking I/O.
- **Response time:** thời gian người gọi chờ theo phạm vi đo.

Trong mô hình đơn giản:

\[
ResponseTime\approx QueueWait+ServiceTime.
\]

Nếu có nhiều chặng mạng, retry, gateway hoặc DB queue, cần cộng đúng các khoảng liên quan theo định nghĩa thực tế.

### 27.2. Deadline end-to-end

Nếu client đặt deadline **2 giây**, task chờ queue 1,8 giây chỉ còn khoảng **0,2 giây** theo ngân sách thời gian từ lúc được nhận. Không nên cấp thêm 2 giây mới mỗi khi task chuyển từ queue sang running nếu mục tiêu là deadline tổng.

### 27.3. Cancellation hợp tác

`Future.cancel()` có thể hủy task chưa chạy, không buộc thread đã chạy tự dừng. Một task có thể cần kiểm tra stop event định kỳ, đặt timeout cho I/O và cleanup tài nguyên trong `finally`.

Một thao tác DB đã commit **không tự rollback** chỉ vì caller hủy Future hoặc timeout. Trạng thái nghiệp vụ cần được tra cứu/đối soát riêng.

### 27.4. Bỏ task quá hạn có hợp lệ không?

Với telemetry không quan trọng, bỏ một item quá hạn có thể được phép. Với giao dịch đã được chấp nhận theo cam kết **phải xử lý**, âm thầm bỏ có thể vi phạm hợp đồng. Có thể cần durable queue hoặc ghi trạng thái chờ xử lý để hoàn tất sau.

## 28. Retry, idempotency và hàng đợi bền vững

Nếu task lỗi do mạng/DB, producer có thể thử lại. Nhưng thử lại vô hạn và ngay lập tức có thể gây **retry storm** khi downstream vốn đã quá tải.

### 28.1. Một chính sách retry phù hợp có thể gồm

1. Chỉ retry những lỗi **tạm thời** hoặc thao tác có hợp đồng retry an toàn.
2. Sử dụng **backoff tăng dần** và jitter.
3. Giới hạn số lần thử và deadline tổng.
4. Đặt capacity cho retry queue/scheduler.
5. Theo dõi tỷ lệ retry, lỗi và thời gian chờ.
6. Dùng idempotency key cho các thao tác có side effect cần tránh trùng.

### 28.2. Timeout không chứng minh thất bại

Ví dụ client gửi “hoàn thành bài học” tới server, nhưng response bị mất sau khi DB đã commit. Client timeout rồi retry có thể tạo hai bản ghi nếu server không kiểm soát duplicate.

Một cách là gắn `request_id` duy nhất và ghi nhận request/result trong giao dịch phù hợp. Khi nhận lại cùng ID, server trả kết quả cũ thay vì lặp side effect.

### 28.3. Queue trong memory không phải durable broker

`queue.Queue` và backlog của executor nằm trong process và có thể mất khi process crash. Nếu yêu cầu **không mất công việc đã chấp nhận**, cần thiết kế lưu bền như message broker, DB job table hoặc transactional outbox theo contract.

### 28.4. ACK sau commit cũng có thể tạo duplicate

Với một message broker giao hàng lại khi worker chưa ACK:

~~~text
Worker nhận event
Worker commit DB
Worker crash trước ACK
Broker giao lại event
~~~

Do đó **at-least-once delivery** yêu cầu xử lý duplicate/idempotency. ACK trước commit có nguy cơ mất việc, ACK sau commit có thể nhận lại; lựa chọn phải phối hợp transaction và hợp đồng.

## 29. Queue bounded theo số item chưa chắc bounded theo số byte

Giả sử 500 item chờ, mỗi payload có thể dài 100 KiB:

\[
500\times100\text{ KiB}
=50000\text{ KiB}
\approx48.8\text{ MiB}.
\]

Đó mới là payload, chưa tính object Python, metadata, Future, thread stack và result buffer.

Một closure được submit có thể giữ tham chiếu tới cả một object graph lớn, khiến vài nghìn item chờ giữ hàng GB RAM. Muốn kiểm soát memory cần:

- Giới hạn kích thước từng payload.
- Quota **total queued bytes**, không chỉ số item, khi cần.
- Truyền ID rồi nạp dữ liệu lúc worker xử lý thay vì giữ toàn bộ dữ liệu.
- Stream chunk cho file lớn.
- Không giữ lịch sử mọi Future và kết quả vô hạn.
- Giới hạn theo tenant để một khách hàng không chiếm hết memory.

Queue quá lớn tăng tail latency và RAM; queue quá nhỏ dễ từ chối burst hợp lệ. Chọn dung lượng theo **burst budget, thời hạn request, memory/item và tốc độ phục vụ**.

## 30. Co giãn số worker: cần biết vì sao backlog tăng

Tăng worker có thể giúp khi các task chủ yếu đợi I/O độc lập và CPU/downstream còn năng lực. Nó có thể **làm hại** khi CPU đã bão hòa, DB hết connection, API bị rate limit hoặc nhiều task retry storm.

### 30.1. Nên quan sát

- Active workers và utilization.
- Queue length **và tuổi của item lâu nhất**.
- Queue wait p50/p95/p99.
- CPU usage, context switch, thread count.
- DB connection wait và external API latency.
- Tỷ lệ lỗi, timeout và retry.
- RSS/heap và số bytes đang chờ.

### 30.2. Tránh scale theo một tín hiệu tức thời

Một burst 100 ms có thể không cần tăng thêm hàng trăm worker. Thường cần ngưỡng bền vững, hysteresis, min/max limits và scale rate limit để tránh dao động và tranh chấp.

### 30.3. Thêm process/instance khác tăng thread trong process

Thêm worker tăng concurrency trong một process, còn thêm instance làm tăng cả số process, RAM, pool connections và backlog độc lập. Nếu cụm có nhiều instance, cần xét **global quotas** và cách phân phối công việc, không chỉ cấu hình local.

## 31. Metrics: biết pool đang chậm ở đâu

Chỉ biết “pool có tám thread” chưa đủ để biết hệ thống có phục vụ tốt không. Nên đo **lượng việc tới, số việc đang làm, số việc chờ, thời gian chờ và tỷ lệ thành công**.

| Metric | Câu hỏi giúp trả lời |
| --- | --- |
| Arrival rate | Có bao nhiêu task/s đi vào ranh giới hệ thống? |
| Accepted/rejected rate | Có bao nhiêu task được nhận hoặc bị từ chối? |
| Completion rate | Pool thực sự hoàn tất bao nhiêu task/s? |
| Active/idle workers | Bao nhiêu worker bận/rảnh? |
| Queue length | Có bao nhiêu item chưa được lấy ra? |
| Oldest queue age | Công việc lâu nhất đang chờ bao lâu? |
| Queue wait p50/p95/p99 | Task có bị đợi quá lâu trước khi chạy? |
| Service time | Một worker giữ task bao lâu? |
| Outstanding count | Bao nhiêu task accepted nhưng chưa terminal? |
| Error/timeout/retry | Bao nhiêu task không tiến triển đúng? |
| DB pool wait | Task phải chờ connection bao lâu? |
| Queued payload bytes | Có nguy cơ tăng RAM quá mức không? |
| CPU, RSS, thread count | Hệ thống đang dùng tài nguyên nào? |

### 31.1. Vì sao queue age có thể hữu ích hơn queue length?

Hai hệ thống đều có 100 item trong queue:

- Hệ A hoàn tất 1000 item/s ⇒ số task chờ tương đương khoảng 0,1 s công việc trong mô hình đơn giản.
- Hệ B chỉ hoàn tất 10 item/s ⇒ backlog tương đương khoảng 10 s công việc.

Độ dài queue giống nhau nhưng trải nghiệm người dùng rất khác. Đặc biệt khi request có deadline, nên đo **thời gian chờ thực tế** chứ không chỉ số lượng chờ.

### 31.2. Theo dõi task theo ID

~~~text
task_id=evt-101
accepted_at=...
enqueued_at=...
dequeued_at=...
db_wait_start=...
db_wait_end=...
terminal_at=...
status=success
attempt=1
~~~

Các mốc giúp tách **queue wait**, **DB wait**, **service time** và **end-to-end latency**. Chỉ ghi thông tin đủ để quan sát; không đưa dữ liệu cá nhân nhạy cảm vào log không cần thiết.

### 31.3. Phân bố quan trọng hơn chỉ trung bình

`p50/p95/p99` theo loại task có thể cho thấy một nhóm bị starvation dù toàn bộ pool có throughput cao. Đừng chỉ báo số trung bình hoặc chọn lần chạy tốt nhất khi báo cáo hiệu năng.

## 32. Load testing: kiểm tra backpressure trước khi sản xuất bị quá tải

Một kế hoạch thử tải minh họa:

~~~text
Pool: 4 worker
Queue: maxsize 20

Bước 1: 10 task/s
Bước 2: 30 task/s
Bước 3: 60 task/s
Bước 4: 100 task/s

Mỗi bước giữ tải đủ thời gian quan sát.
Ghi latency, queue age, reject, error, CPU/RAM, DB wait.
~~~

Các con số là **giả định**, không phải phép đo đã thực hiện hay lời khuyên cấu hình.

### 32.1. Open-loop và closed-loop

- **Open-loop:** phát task theo nhịp định sẵn, không nhất thiết đợi server trả lời trước khi gửi task mới.
- **Closed-loop:** mỗi client thường gửi task mới sau khi task cũ hoàn tất hoặc theo số request đồng thời giới hạn.

Closed-loop có thể làm arrival rate giảm khi server chậm, che đi một số rủi ro backlog; cần biết loại load generator được dùng khi đọc số liệu.

### 32.2. Các thử nghiệm lỗi quan trọng

1. Queue đầy: producer bị chặn hay nhận reject đúng hợp đồng?
2. Worker gặp exception: `task_done`/semaphore permit có được trả?
3. Worker giữ lock lâu: những task khác có bị starvation?
4. DB pool cạn: queue upstream có tăng vượt hạn mức?
5. Process bị kill: task được cam kết nhận có được phục hồi?
6. Client retry khi timeout: duplicate side effect có bị ngăn?
7. Một tenant gửi burst: tenant khác còn capacity?
8. Kênh kết quả không tiêu thụ: RAM tăng không?
9. Task cha đợi task con trên cùng pool: có deadlock?
10. Shutdown có producer đang chặn ở `put`: có thoát đúng?

### 32.3. Đo cả tính đúng, không chỉ throughput

Hai biến thể chỉ so được nếu cùng nghiệp vụ, validation, transaction và cách tính lỗi. Một biến thể âm thầm bỏ task có thể đạt throughput “cao” nhưng không xử lý đủ việc.

**Từ chối có kiểm soát** có thể tốt hơn nhận quá tải rồi crash, nếu hợp đồng cho phép từ chối.

## 33. Security và công bằng trong hệ thống đa tenant

Pool là nơi nhiều nguồn chia sẻ CPU, RAM và I/O, nên cần chính sách admission theo nguồn và loại task.

### 33.1. Một task có thể giữ quá nhiều tài nguyên

Một item có payload hàng trăm MiB hoặc một task không bao giờ dừng có thể tiêu tốn tài nguyên hơn hàng nghìn task nhỏ. Cần quota **kích thước input, queued bytes, deadline và tài nguyên bên dưới**, không chỉ số task.

### 33.2. Noisy neighbor

Nếu tenant A liên tục submit task dài, tenant B có thể chờ quá lâu dù cả hai có quyền truy cập hợp lệ. Một số giải pháp:

- Per-tenant rate limit và outstanding quota.
- Priority/fair scheduling có aging hoặc weighted fairness.
- Pool/queue riêng cho các lớp dịch vụ.
- Giới hạn task duration và admission.
- Metrics theo tenant/loại công việc, có bảo vệ dữ liệu nhạy cảm.

### 33.3. Thread pool không phải sandbox

Một callback thực thi trong worker thread của cùng process thường có quyền truy cập nhiều dữ liệu/tài nguyên của process ấy. Không được coi pool là biện pháp cô lập mã không đáng tin cậy. Nếu chạy code do người dùng cung cấp, cần sandbox và chính sách quyền ở cấp phù hợp.

### 33.4. Lock trong process không tạo tính nhất quán toàn cụm

Một lock Python chỉ có phạm vi những thread dùng chung lock trong process đó. Nếu hai server instance cùng cập nhật một bản ghi, cần transaction/constraint/version ở DB hoặc một cơ chế phân tán phù hợp, không dựa vào lock local.

## 34. Ca tích hợp: xử lý bài nộp của nền tảng học tập

Dịch vụ giả định tiếp nhận hàng nghìn lượt nộp bài, chấm điểm, lưu kết quả và trả trạng thái cho người học.

### 34.1. Yêu cầu nghiệp vụ

- `submission_id` định danh duy nhất một lượt nộp.
- Đầu vào cần được xác thực và kiểm tra định dạng trước khi xử lý.
- Không thực hiện tác dụng phụ chấm/ghi DB trùng khi client retry.
- Không nhận vô hạn task/buffer vào RAM.
- Giới hạn tác vụ CPU-bound và truy cập DB riêng nếu cần.
- Có thể tra cứu trạng thái khi client timeout.
- Task chỉ thành công khi mốc nghiệp vụ như **DB commit** đạt được.

### 34.2. Sơ đồ pipeline

~~~text
             HTTP / API ingress
                     |
            Authenticate / Validate
                     |
             Bounded Admission
                     |
             +-------+-------+
             |   Work queue  |
             +-------+-------+
                     |
             Worker pool (C)
              /      |      \
           Worker  Worker  Worker
              \      |      /
                 DB pool (D)
                     |
        Transaction + idempotency
                     |
             Results / status
                     |
               API response
~~~

`C` và `D` là **hai giới hạn riêng**. Nếu `C=12` mà DB chỉ có `D=4` connection, các worker có thể đợi DB; tăng `C` lên 100 chưa chắc giúp.

### 34.3. State machine theo job ID

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
ACCEPTED (theo hợp đồng có thể phải lưu bền)
   |
   v
QUEUED -> RUNNING
             |
      +------+----------+
      |      |          |
      v      v          v
  COMMITTED FAILED   RETRY_WAIT
      |                 |
      v                 +--> QUEUED sau backoff
     DONE
~~~

Tình huống queue đầy có thể chuyển tới `REJECTED` trước khi hệ thống cam kết nhận. Task quá hạn có thể chuyển `EXPIRED` theo hợp đồng; không âm thầm bỏ công việc đã cam kết lưu bền.

### 34.4. Giới hạn mô hình

Giả sử `C=8` worker, queue `Q=32` item, mỗi payload chờ tối đa `64 KiB`, DB pool `D=5`:

\[
N_{\text{outstanding}}\le C+Q=40
\]

trong mô hình một task mỗi worker, không có queue phụ. Dung lượng payload **riêng queue** tối đa:

\[
32\times64\text{ KiB}=2\text{ MiB}.
\]

Chưa tính kết quả, object overhead, buffer socket, worker stack và dữ liệu ở gateway.

### 34.5. Khi quá tải

Hệ thống có thể **từ chối có trạng thái** trước khi cam kết nhận hoặc ghi job vào durable queue rồi trả receipt, nếu cần hoàn tất sau. Không được nhận vô hạn rồi âm thầm bỏ việc.

### 34.6. Đúng nghiệp vụ quan trọng hơn số việc submit

- Worker tính xong điểm trong RAM chưa nghĩa đã commit DB.
- Process chết sau commit trước ACK có thể dẫn đến job được giao lại; cần idempotency.
- Timeout của caller không chứng minh task chưa chạy.
- Một queue FIFO nhiều worker không tự đảm bảo cập nhật cùng học viên được commit đúng thứ tự.
- “100.000 task accepted” không phải “100.000 task được xử lý thành công”.

### 34.7. Phương pháp tối ưu

1. Đo arrival/completion/rejection rate và queue wait.
2. Xác định bottleneck CPU, DB, lock, memory hay network.
3. Tách workload có hành vi khác nhau khi cần.
4. Chọn worker/queue/db quota theo tải đại diện.
5. Thử batching nếu giữ được tính đúng.
6. Kiểm tra retry, crash và concurrent updates.
7. Đo p95/p99, RAM và throughput cùng lúc.
8. Chỉ scale khi downstream còn capacity.

**Thông điệp:** một hệ thống nhanh nhưng ghi trùng hoặc mất kết quả học tập không phải hệ thống đúng. Bounded concurrency phải đi cùng **tính đúng, giới hạn tài nguyên, quan sát và cơ chế phục hồi**.

## 35. Bài tập có đáp án và lời giải

Các bài dưới đây dùng **mô hình và giả định được cho trong đề**. Hãy thử giải hoặc vẽ sơ đồ trạng thái trước khi đọc lời giải.

### Bài 1. Task khác thread ở đâu?

**Đề:** Một pool có ba worker và nhận 100 task. Có cần tạo 100 thread không?

**Lời giải:** Không. Ba worker có thể lần lượt thực thi nhiều task. **Task** là đơn vị công việc, **thread** là tài nguyên thực thi được tái sử dụng.

### Bài 2. Concurrency và parallelism

**Đề:** Một CPU core xen kẽ ba thread theo thời gian. Có concurrency không? Có bắt buộc parallelism thật không?

**Lời giải:** Có **concurrency** vì nhiều công việc cùng tiến triển qua xen kẽ. Không bắt buộc có **parallelism** vật lý vì chỉ một core có thể chạy từng phần tại một thời điểm.

### Bài 3. Số worker

**Đề:** `max_workers=4` và có 12 task I/O-bound. Tối đa bao nhiêu hàm có thể đang được worker của pool thực thi cùng lúc?

**Lời giải:** **4**, trong mô hình mỗi worker chạy một task tại thời điểm đó. Tám task khác có thể chờ trong queue hoặc trạng thái khác.

### Bài 4. Worker và queue đều có giới hạn

**Đề:** Pool cố định `C=6`, queue `Q=14`. Nếu mọi task waiting đều ở queue này, tối đa bao nhiêu task outstanding được giữ trong mô hình?

**Lời giải:**

\[
C+Q=6+14=20.
\]

Trong đó tối đa 6 running và 14 queued. Đây là giới hạn của **mô hình**, không tính queue/buffer khác.

### Bài 5. max_workers có giới hạn queue không?

**Đề:** `ThreadPoolExecutor(max_workers=2)` được submit 100.000 task. Có được kết luận hệ thống chỉ giữ tối đa hai task chưa hoàn tất?

**Lời giải:** Không. `max_workers` giới hạn worker chạy, không tự tạo giới hạn public về toàn bộ outstanding. Cần bounded admission và không giữ lịch sử Future vô hạn.

### Bài 6. Queue đầy

**Đề:** `Queue(maxsize=3)` đã chứa ba item, không consumer nào lấy. `put_nowait("X")` làm gì?

**Lời giải:** Báo `queue.Full`, thay vì chờ có chỗ.

### Bài 7. put blocking

**Đề:** Cũng queue đầy ở bài 6, `put("X")` mặc định có thể làm gì?

**Lời giải:** Có thể **chờ** tới khi consumer lấy bớt item hoặc có điều kiện lỗi/dừng theo API. Đây là cách truyền **backpressure** về producer.

### Bài 8. qsize có phải phép giữ chỗ?

**Đề:** Một producer kiểm tra `qsize()<maxsize` rồi sau đó gọi `put_nowait`. Có chắc không bị `Full` không?

**Lời giải:** Không. Producer khác có thể xen vào giữa phép kiểm tra và phép thêm. Phải dùng API nguyên tử phù hợp, xử lý `Full` hoặc `put` với timeout.

### Bài 9. task_done

**Đề:** Worker lấy một item bằng `get` rồi exception khiến nó không gọi `task_done`. `queue.join()` có thể gặp gì?

**Lời giải:** Có thể chờ **mãi**, vì bộ đếm item chưa hoàn tất không được giảm tương ứng. Thường đặt `task_done` trong `finally` theo hợp đồng worker.

### Bài 10. Hai worker, một STOP

**Đề:** Hai worker đều lặp `get()` vô hạn, nhưng coordinator chỉ gửi một sentinel STOP. Có đảm bảo cả hai dừng không?

**Lời giải:** Không. Chỉ một worker nhận sentinel; worker kia có thể tiếp tục chờ ở `get`. Ví dụ phổ biến đặt một sentinel **cho mỗi worker** khi đã ngừng nhận task mới.

### Bài 11. FIFO không phải FIFO completion

**Đề:** T1 cần 500 ms, T2 cần 10 ms; hai worker nhận T1 và T2 theo thứ tự. T2 có thể hoàn thành trước T1 không?

**Lời giải:** **Có.** FIFO chỉ quy định thứ tự lấy item từ queue trong mô hình, không bảo đảm thứ tự kết thúc khi xử lý song song.

### Bài 12. Outstanding semaphore

**Đề:** Executor có `max_workers=3` và bounded semaphore có tám permit, được lấy trước submit và trả sau terminal. Khi đầy, tối đa bao nhiêu task queued trong mô hình?

**Lời giải:** Nếu cả ba worker đều bận và đã có tám outstanding, tối đa **5 task queued**. Semaphore giới hạn **queued + running**, không chỉ queued.

### Bài 13. Quên trả permit

**Đề:** Một hàm bounded submit lấy permit rồi `pool.submit` ném ngoại lệ vì pool đã shutdown; code quên `release`. Rủi ro gì?

**Lời giải:** Permit bị mất, làm capacity quan sát thấp hơn thiết kế hoặc khiến producer khác chờ vô thời hạn. Cần trả permit nếu submit thất bại và khi Future terminal.

### Bài 14. Future.result

**Đề:** Hàm worker ném `ValueError`. Nếu caller gọi `future.result()` sau khi task kết thúc, điều gì xảy ra?

**Lời giải:** `result()` thường **nêu lại exception tương ứng**, để caller xử lý. Không phải mọi task đều trả một giá trị “thành công”.

### Bài 15. Timeout của Future

**Đề:** `future.result(timeout=1)` báo timeout. Có chắc worker đã dừng không?

**Lời giải:** **Không.** Timeout áp cho **thread gọi result đang đợi**, không tự hủy tác vụ đang chạy.

### Bài 16. Cancellation

**Đề:** `future.cancel()` được gọi khi task đã chạy. Có thể dùng nó để cưỡng bức dừng thread bất kỳ không?

**Lời giải:** Không. Hủy Future đã running thường không thành công và không bảo đảm dừng thread; dùng cooperative cancellation, timeout ở I/O hoặc kiến trúc có contract phù hợp.

### Bài 17. Lost update

**Đề:** Hai worker đọc chung `count=0`, mỗi worker tính `count+1` rồi ghi. Vì sao có thể chỉ nhận kết quả 1 trong mô hình?

**Lời giải:** Cả hai đọc 0 trước khi bên nào ghi, rồi cùng ghi 1. Đó là **race condition/lost update**. Cần lock/atomic/transaction theo phạm vi chia sẻ.

### Bài 18. Deadlock trong pool một worker

**Đề:** Worker duy nhất đang chạy một task cha; task cha submit task con vào cùng pool rồi gọi `child.result()`. Vì sao có thể deadlock?

**Lời giải:** Task cha giữ worker trong khi chờ con; task con cần worker rảnh để chạy. Không còn đường tiến triển. Nên đổi cách biểu diễn phụ thuộc hoặc tách nguồn thực thi phù hợp.

### Bài 19. Utilization

**Đề:** `\lambda=40` task/s, service time trung bình `0.1` s, `C=5` worker độc lập. Tính utilization danh nghĩa.

**Lời giải:**

\[
\rho=\frac{\lambda E[S]}{C}
=\frac{40\times0.1}{5}=0.8.
\]

Đó là 80% trong mô hình đơn giản, không phải số đo CPU của máy.

### Bài 20. Nếu ρ lớn hơn 1

**Đề:** Một pool tối đa 60 task/s nhưng đầu vào ổn định 90 task/s. Nếu cứ nhận hết vào queue không giới hạn thì sao?

**Lời giải:** Backlog trung bình **tăng khoảng 30 task/s** trong mô hình năng lực cố định. Hàng đợi hữu hạn cuối cùng đầy; cần backpressure, tăng năng lực thực hoặc giảm đầu vào.

### Bài 21. Số item tồn đọng

**Đề:** Arrival 100 task/s, completion 60 task/s, duy trì 10 giây, không reject. Backlog tăng khoảng bao nhiêu?

**Lời giải:**

\[
(100-60)\times10=400\text{ task}.
\]

Nếu mỗi task giữ nhiều dữ liệu, memory tăng cùng backlog.

### Bài 22. Little's Law cho hệ thống

**Đề:** Dịch vụ ổn định hoàn tất 200 request/s, response time trung bình 50 ms. Trung bình có bao nhiêu request trong hệ thống?

**Lời giải:**

\[
L=200\times0.05=10.
\]

Đây là số **công việc trong hệ thống**, không tự là số worker tối ưu.

### Bài 23. Little's Law cho queue

**Đề:** Queue ổn định xử lý 100 task/s, queue wait trung bình 20 ms. Queue length trung bình bao nhiêu?

**Lời giải:**

\[
L_q=100\times0.02=2.
\]

Phải dùng **queue wait**, không dùng tổng response time nếu chỉ muốn queue length.

### Bài 24. Concurrency khác rate

**Đề:** Hai hệ thống đều cho 10 task chạy cùng lúc. A xử lý mỗi task trong 0,01 s; B trong 10 s. Throughput lý tưởng có giống nhau không?

**Lời giải:** Không. A có thể phục vụ gần `10/0.01=1000` task/s, B gần `10/10=1` task/s trong mô hình các task độc lập, không overhead và luôn đủ tải. **Concurrency limit không phải rate limit.**

### Bài 25. Memory của queue

**Đề:** Queue tối đa 500 item, mỗi payload 100 KiB. Dung lượng payload chờ tối đa khoảng bao nhiêu?

**Lời giải:**

\[
500\times100\text{ KiB}=50000\text{ KiB}\approx48.8\text{ MiB}.
\]

Chưa tính Future, metadata, stack và buffer khác.

### Bài 26. asyncio.Semaphore và task creation

**Đề:** `asyncio.gather` tạo/lập lịch một triệu task, mỗi task `async with Semaphore(5)` trước khi gọi API. Có chắc chỉ giữ năm task object trong memory không?

**Lời giải:** **Không.** Chỉ tối đa năm task vào critical section, nhưng phần lớn task còn lại vẫn có thể tồn tại và đợi semaphore. Muốn bounded memory cần bounded task creation/queue.

### Bài 27. I/O-bound và CPU-bound

**Đề:** Một chương trình CPython thông thường có GIL tính tổng số học thuần Python rất nặng. Tăng từ 4 lên 40 worker thread có chắc giảm thời gian theo tỷ lệ 10 lần không?

**Lời giải:** Không. GIL/cpu contention/scheduling có thể hạn chế; hãy xem process pool, native code, thuật toán hoặc mô hình thích hợp. Những bản Python free-threaded và thư viện native có đặc tính khác.

### Bài 28. Worker pool và DB connection pool

**Đề:** Pool có 100 worker, DB pool 5 connection, mỗi task phải giữ connection để chạy query. Có chắc 100 query chạy song song trong DB không?

**Lời giải:** Không. Nhiều worker phải chờ connection; số query đang dùng connection do **DB pool limit** và điều kiện DB quyết định.

### Bài 29. Global limit trên nhiều instance

**Đề:** Có 10 instance, mỗi instance giữ semaphore 20. Global concurrent calls tới API có thể lên tới bao nhiêu?

**Lời giải:** Lên tới **200** trong mô hình tất cả instance bận và có đủ request. Semaphore local không tự cấp global limit 20.

### Bài 30. Retry và duplicate commit

**Đề:** Task cập nhật kết quả bài thi đã commit DB nhưng worker chết trước ACK. Broker giao lại task. Làm thế nào tránh ghi trùng?

**Lời giải:** Dùng `submission_id/request_id` và kiểm tra idempotency trong transaction/constraint phù hợp; ACK phải theo đúng mốc nghiệp vụ. Chỉ dựa vào FIFO hoặc số worker không ngăn duplicate.

### Bài 31. Thread pool có cô lập mã không tin cậy không?

**Đề:** Chạy một hàm do người dùng gửi trong worker thread của dịch vụ. Có thể coi nó là sandbox bảo mật không?

**Lời giải:** Không. Thread cùng process thường chia sẻ bộ nhớ/quyền. Muốn chạy code không tin cậy cần sandbox và hạn mức chuyên biệt theo yêu cầu bảo mật.

### Bài 32. Burst và bounded queue

**Đề:** Queue bị đầy trong một đợt tải ngắn. Có nhất thiết cần tăng worker ngay không?

**Lời giải:** Không. Cần đo queue age, tải theo thời gian, CPU/DB capacity và deadline. Một burst có thể được hấp thụ bởi buffer hiện có hoặc cần reject hợp lệ; tăng worker quá nhanh có thể làm downstream quá tải.

### Bài 33. Shutdown với producer bị chặn

**Đề:** Coordinator đợi producer dừng, nhưng producer đang chờ `put` trên queue đầy và worker đã dừng. Nguy cơ gì?

**Lời giải:** Có thể **deadlock**. Cần dừng admission theo thứ tự phù hợp, cho các consumer tiến triển hoặc chủ động hủy/thoát producer bằng cơ chế có deadline.

### Bài 34. Queue FIFO và thứ tự cập nhật học viên

**Đề:** Hai task cập nhật cùng học viên đi vào FIFO theo thứ tự phiên bản 1 rồi 2. Có hai worker. Có chắc DB commit phiên bản 1 trước 2 không?

**Lời giải:** Không. Worker xử lý có tốc độ khác nhau. Cần version check, transaction hoặc serialization theo key.

### Bài 35. Tăng queue capacity có tăng throughput không?

**Đề:** Pool chỉ phục vụ 10 task/s, input ổn định 30 task/s. Tăng queue từ 100 lên 10000 có làm throughput bền vững thành 30 task/s không?

**Lời giải:** Không. Queue lớn chỉ giữ được backlog nhiều hơn và trì hoãn quá tải, không tăng năng lực xử lý. Cần backpressure và điều chỉnh bottleneck thực.

### Bài 36. Lỗi bị che

**Đề:** Submit 100 task, tất cả trả Future, nhưng code không lấy `result()`, không đăng ký callback và không ghi status. Rủi ro gì?

**Lời giải:** Exception/tình trạng thất bại của task có thể không được ứng dụng quan sát/đối soát đúng. Cần thu kết quả hoặc có cơ chế trạng thái/giám sát phù hợp.

## 36. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Một task tương đương một thread.” | Task là đơn vị việc; worker thread có thể xử lý nhiều task lần lượt. |
| “Nhiều thread luôn có nghĩa tính toán song song trên nhiều lõi.” | Concurrency không bảo đảm parallelism thật; phụ thuộc scheduler/runtime/CPU. |
| “Đặt `max_workers=4` thì tối đa chỉ nhận bốn task.” | Executor có thể nhận thêm task đang chờ; cần giới hạn admission/queue riêng. |
| “Một queue hữu hạn sẽ làm hệ thống xử lý nhanh hơn.” | Nó kiểm soát backlog và memory, không tự tăng service capacity. |
| “Nếu queue dài thì chỉ cần tăng worker.” | Nút thắt có thể là CPU, DB, lock, rate limit hoặc retry storm. |
| “Queue có `maxsize=100` thì dùng nhiều nhất 100 byte.” | Đây thường là **100 item**; tổng byte tùy payload. |
| “Queue thread-safe nên mọi object gửi qua queue thread-safe.” | Đồng bộ queue không bảo vệ nội dung mutable payload sau khi lấy ra. |
| “`qsize()` rồi `put_nowait` là thao tác giữ chỗ an toàn.” | Hai thao tác không là một giao dịch; có thể gặp race. |
| “`task_done` có nghĩa đã commit DB.” | Nó chỉ cập nhật bộ đếm queue theo quy trình, không báo thành công nghiệp vụ. |
| “Task ném exception thì thread pool chắc chắn crash.” | Executor thường giữ exception trong Future; caller phải kiểm tra/thu kết quả. |
| “`Future.result(timeout=1)` dừng task sau một giây.” | Chỉ giới hạn thời gian caller chờ; worker có thể vẫn chạy. |
| “`future.cancel()` giết được mọi thread đang thực thi.” | Task running thường không bị hủy cưỡng bức theo cách này. |
| “FIFO queue ⇒ FIFO hoàn thành.” | Nhiều worker có service time khác nhau nên hoàn thành có thể đảo thứ tự. |
| “Thêm worker luôn sửa deadlock.” | Vòng phụ thuộc lock/future vẫn có thể tồn tại khi pool lớn hơn. |
| “GIL tự bảo đảm `counter += 1` an toàn với mọi Python.” | Không được dựa vào giả định này; dùng primitive đồng bộ/hợp đồng runtime. |
| “Thread Python không bao giờ chạy song song.” | Native extension, free-threaded build và runtime khác có thể khác. |
| “Process pool không có overhead.” | Có serialization, IPC, startup và RAM của process riêng. |
| “`asyncio.Semaphore(4)` nghĩa chỉ tạo bốn coroutine.” | Có thể tạo rất nhiều task đang chờ permit; cần bounded creation. |
| “`asyncio.Queue` thread-safe như `queue.Queue`.” | Hai API dành cho mô hình scheduling khác nhau. |
| “Bounded queue bảo đảm mọi buffer đều bounded.” | Result queue, retries, task list và network buffer cũng cần xem xét. |
| “Outstanding limit = active worker count.” | Outstanding thường gồm **queued + running**, tùy định nghĩa. |
| “Số queue length cho biết đủ thời gian chờ.” | Cần completion rate, queue wait/age và phân bố service time. |
| “Little's Law đưa ra p99 và số worker tối ưu.” | Nó liên hệ giá trị **trung bình ở trạng thái ổn định** theo phạm vi thống nhất. |
| “Concurrency limit = rate limit.” | Concurrency đếm việc đang hoạt động; rate giới hạn số việc trên đơn vị thời gian. |
| “Nhiều pool nghĩa cô lập hoàn toàn.” | Các pool vẫn chia sẻ CPU, RAM, DB, mạng hoặc lock. |
| “Giới hạn 10 mỗi instance là giới hạn 10 toàn cụm.” | Tổng có thể nhân với số instance; cần quota global nếu nghiệp vụ yêu cầu. |
| “Đã accepted task vào RAM queue là không thể mất.” | Process crash có thể làm mất queue; muốn durable cần cơ chế lưu bền. |
| “Timeout nghĩa task không commit.” | Task có thể đã commit rồi mới timeout ở caller/ACK. |
| “Retry luôn an toàn.” | Phải xét idempotency, duplicate side effects và retry storm. |
| “Priority queue chắc chắn công bằng.” | Ưu tiên cao liên tục có thể khiến task thấp bị starvation. |
| “Batching luôn giảm latency.” | Batch có thể tăng queue wait, dù giảm overhead/round-trip. |
| “Thread pool là sandbox bảo mật.” | Thread cùng process không tạo ranh giới bảo mật cho mã tùy ý. |
| “Báo throughput mà không báo lỗi/reject là đủ.” | Có thể đang bỏ task hoặc vi phạm nghiệp vụ; đo correctness cùng performance. |

## 37. Checklist thiết kế và review worker pool

Trước khi triển khai hoặc điều chỉnh một pool, hãy kiểm tra:

1. **Task được định nghĩa rõ chưa?** Input, output, lỗi, deadline và side effect?
2. **Tác vụ I/O-bound hay CPU-bound?** Có căn cứ bằng đo thực tế?
3. **Chọn thread, process hay coroutine vì lý do gì?**
4. **Giới hạn worker có phù hợp tài nguyên CPU/OS không?**
5. **Có giới hạn số item đang chờ không?** `max_queue_size` của queue do ứng dụng kiểm soát?
6. **Có giới hạn tổng outstanding không?** Queued + running có được đếm nhất quán?
7. **Có giới hạn bytes và kích thước payload không?**
8. **Producer làm gì khi queue đầy?** Chờ, từ chối, drop hay coalesce theo hợp đồng?
9. **Đã xem xét retry queue và result queue chưa?** Chúng có thể lớn vô hạn không?
10. **Có global quota cho downstream DB/API không?**
11. **Quota có phải toàn process hay toàn cụm?** Nhiều instance cần cách điều phối nào?
12. **Có nhầm concurrency limit với rate limit không?**
13. **Có kiểm tra timeout và deadline từ lúc admission không?**
14. **Task đã quá hạn trong queue được xử lý theo policy nào?**
15. **Cancellation có phải hợp tác và có cleanup đúng không?**
16. **Mỗi Future có được thu kết quả/exception hoặc báo trạng thái không?**
17. **Mỗi queue.get có task_done tương ứng không?**
18. **Shutdown có dừng producer trước khi gửi STOP không?**
19. **Có deadline shutdown để không chờ worker treo mãi không?**
20. **Có đường deadlock do worker chờ task con trong cùng pool không?**
21. **Có lock order hoặc semaphore order nhất quán không?**
22. **Shared mutable state có được bảo vệ theo đúng phạm vi không?**
23. **Có cần bảo đảm thứ tự theo key không?** Queue FIFO nhiều worker chưa đủ.
24. **Có nguy cơ starvation do ưu tiên hoặc task dài không?**
25. **Có nên tách pool theo workload/bulkhead không?** Tài nguyên còn chia sẻ ở đâu?
26. **Batching có làm tăng thời gian chờ quá mức không?**
27. **Task có thể bị giao lại không?** Cần idempotency, request ID, durable queue?
28. **Điểm ACK của message broker đã đúng mốc nghiệp vụ chưa?**
29. **Có thể khôi phục sau process crash/instance restart không?**
30. **Có per-tenant limit và chính sách công bằng không?**
31. **Metrics arrival/accepted/completed/rejected có đầy đủ không?**
32. **Đã đo queue wait, queue age và service time riêng không?**
33. **Có p95/p99 latency, error/timeout và queued bytes không?**
34. **Đã thử tải burst, open-loop và giới hạn quá tải chưa?**
35. **Có xác minh correctness khi retry, concurrent updates, shutdown không?**
36. **Kết luận về worker count có đúng OS, Python version và workload thật không?**

## 38. Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Concurrency** | Nhiều tác vụ tiến triển trong cùng một khoảng thời gian, có thể xen kẽ |
| **Parallelism** | Nhiều công việc thật sự thực thi cùng lúc trên nhiều đơn vị |
| **Process** | Đơn vị thực thi/tài nguyên được OS quản lý với không gian địa chỉ phù hợp |
| **Thread** | Luồng điều khiển có stack/trạng thái riêng, thường chia sẻ memory trong process |
| **Task / Job / Work item** | Đơn vị công việc logic mà hệ thống cần thực hiện |
| **Worker** | Thực thể thực thi task, có thể là thread, process hoặc coroutine |
| **Thread pool** | Tập worker thread được quản lý và tái sử dụng |
| **Process pool** | Tập worker process để thực thi những task phù hợp |
| **Work queue** | Hàng đợi giữ những công việc chờ được worker nhận |
| **FIFO** | First In First Out, item vào trước được lấy trước theo chính sách |
| **Bounded queue** | Hàng đợi giới hạn số item hoặc byte theo hợp đồng |
| **Queue capacity** | Lượng item hoặc dữ liệu tối đa được queue chấp nhận |
| **Queue length** | Số item đang ở trong queue tại một thời điểm |
| **Queue wait** | Thời gian một item chờ trước khi bắt đầu được xử lý |
| **Active worker** | Worker đang thực thi task |
| **Idle worker** | Worker không thực thi task, sẵn sàng nhận việc |
| **Outstanding / in-flight** | Task đã accepted mà chưa terminal, có thể gồm queued và running |
| **Admission control** | Quy tắc quyết định nhận, chặn hoặc từ chối việc mới |
| **Backpressure** | Cơ chế truyền áp lực quá tải về producer để điều hòa đầu vào |
| **Semaphore** | Primitive kiểm soát số permit cùng được giữ |
| **BoundedSemaphore** | Semaphore kiểm tra giới hạn số permit được release theo API |
| **Mutex / Lock** | Primitive bảo vệ critical section hoặc trạng thái chia sẻ |
| **Future** | Đối tượng đại diện kết quả/lỗi của một task có thể hoàn tất sau |
| **Callback** | Hàm được gọi khi một sự kiện/kết quả có trạng thái phù hợp |
| **Cancellation** | Yêu cầu dừng task, có giới hạn theo cơ chế và trạng thái |
| **Cooperative cancellation** | Task chủ động kiểm tra tín hiệu dừng và cleanup |
| **Deadline** | Thời điểm muộn nhất cho phép hoàn tất theo hợp đồng |
| **Timeout** | Giới hạn thời gian chờ một thao tác |
| **Graceful shutdown** | Ngừng admission, xử lý/hủy backlog có kiểm soát rồi dừng worker |
| **Poison pill / Sentinel** | Item đặc biệt báo worker kết thúc |
| **Race condition** | Kết quả phụ thuộc lịch xen kẽ các thao tác không được phối hợp đúng |
| **Deadlock** | Vòng chờ khiến các tác vụ không thể tiến |
| **Starvation** | Tác vụ không nhận đủ cơ hội xử lý do chính sách/tải |
| **Livelock** | Các tác vụ hoạt động nhưng không tạo tiến độ hữu ích |
| **Fair scheduling** | Chính sách phân chia tài nguyên nhằm tránh bất công/bỏ đói |
| **Priority queue** | Queue có chính sách chọn item dựa trên mức ưu tiên |
| **Bulkhead isolation** | Phân chia capacity theo nhóm công việc để giảm lan truyền chậm/lỗi |
| **Batching** | Gom nhiều item vào một lượt xử lý để giảm overhead |
| **Arrival rate** | Tốc độ task mới đến một ranh giới hệ thống |
| **Service time** | Thời gian worker phục vụ một task theo phạm vi đã định nghĩa |
| **Service rate** | Số task hoàn tất một đơn vị thời gian theo mô hình |
| **Utilization** | Tỷ lệ dùng năng lực phục vụ theo mô hình hoặc phép đo |
| **Little's Law** | Quan hệ trung bình `L=\lambda W` ở hệ thống ổn định theo điều kiện |
| **Throughput** | Số task/byte hoàn tất trên mỗi đơn vị thời gian |
| **Latency** | Thời gian một task đi qua một phạm vi xử lý |
| **Tail latency** | Phần đuôi phân bố thời gian như p95/p99 |
| **GIL** | Global Interpreter Lock trong những cấu hình CPython, ảnh hưởng khả năng song song Python bytecode |
| **Coroutine** | Đơn vị thực thi có thể tạm dừng/tiếp tục theo runtime |
| **asyncio.Queue** | Queue cho coroutine trong event loop Python |
| **IPC** | Inter-process communication, trao đổi giữa các process |
| **Retry** | Thử lại công việc khi thất bại hoặc chưa rõ trạng thái |
| **Backoff** | Tăng khoảng chờ giữa những lần retry theo policy |
| **Idempotency** | Thực hiện lại cùng thao tác không lặp hiệu ứng nghiệp vụ theo hợp đồng |
| **Durable queue** | Hàng đợi có cơ chế tồn tại qua những lỗi/crash thuộc phạm vi cam kết |
| **Acknowledgment** | Xác nhận task/message đã đạt một mốc xử lý theo protocol |
| **Autoscaling** | Tự điều chỉnh số worker/instance theo tín hiệu và giới hạn |
| **Multi-tenant fairness** | Chính sách phân chia capacity giữa nhiều nhóm người dùng/khách hàng |
| **Observability** | Metrics, traces, logs giúp suy ra trạng thái và nguyên nhân hệ thống |

## 39. Tổng kết: giới hạn đúng chỗ để hệ thống tiến triển ổn định

**Nhóm luồng** giúp tái sử dụng worker để nhiều task tiến triển mà không tạo một thread mới cho mỗi việc. **Hàng đợi** cho phép hấp thụ các đợt công việc đến nhanh hơn tốc độ xử lý trong một khoảng thời gian. Nhưng nếu chỉ giới hạn số worker mà để backlog tăng không giới hạn, hệ thống có thể hết RAM, tăng p99 latency hoặc mất kiểm soát khi shutdown.

Ba giới hạn phải được hiểu riêng:

- **Số worker đang chạy**: bao nhiêu task có thể thực thi đồng thời trong pool.
- **Số task đang chờ**: queue giữ bao nhiêu item trước khi producer phải đợi hoặc bị từ chối.
- **Tổng outstanding và tài nguyên downstream**: bao nhiêu việc đã được nhận mà chưa terminal, bao nhiêu DB connection, external API call hoặc byte payload được phép tồn tại đồng thời.

`ThreadPoolExecutor` phù hợp cho nhiều việc I/O-bound, nhưng cần thêm bounded admission nếu số task submit lớn. `ProcessPoolExecutor` có thể phù hợp cho tính toán CPU-bound độc lập, đánh đổi bằng IPC và memory. `asyncio` giúp tổ chức các công việc chờ I/O, nhưng semaphore chỉ giới hạn đoạn chạy, không tự giới hạn số task đã được tạo.

Một hệ thống production còn cần **deadline, cancellation, exception handling, graceful shutdown, retry idempotent, công bằng giữa workload và metrics theo dõi queue wait**. Việc tăng worker chỉ có ích khi tài nguyên phía sau còn khả năng phục vụ; nếu DB đã quá tải, thêm thread có thể khiến mọi thứ chậm hơn.

Nguyên tắc thiết kế cuối cùng là: **“Giới hạn số việc đang thực thi, giới hạn số việc được phép chờ và giới hạn cả tài nguyên mà mỗi việc chiếm giữ; khi quá tải, phải có một hành vi rõ ràng, quan sát được và đúng với hợp đồng nghiệp vụ.”**

