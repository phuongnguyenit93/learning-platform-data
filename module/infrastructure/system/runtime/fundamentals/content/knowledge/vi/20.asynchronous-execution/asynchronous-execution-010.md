# Tác vụ chặn hoặc chạy lâu làm trì hoãn các công việc khác

## 1. Vì sao một tác vụ có thể làm chậm cả hệ thống?

Một runtime có thể quản lý hàng trăm hoặc hàng nghìn công việc đang hoạt động. Tuy nhiên, các công việc thường dùng chung một số tài nguyên thực thi: event loop, worker thread, CPU core, hàng đợi, lock, connection pool hoặc bộ nhớ. Nếu một tác vụ giữ tài nguyên quá lâu, những tác vụ khác phải chờ dù chúng đã sẵn sàng chạy.

Hai nguyên nhân phổ biến cần phân biệt:

- **Tác vụ blocking:** thread hoặc đơn vị thực thi gọi một thao tác phải chờ tại chỗ, chẳng hạn chờ I/O, lock, semaphore hoặc kết quả từ một công việc khác.
- **Tác vụ chạy lâu:** một đoạn công việc chiếm thời gian thực thi kéo dài, thường do tính toán CPU, vòng lặp lớn hoặc callback không nhường quyền. Nó có thể không chờ tài nguyên nào nhưng vẫn làm các công việc khác không được chạy.

Bài học thuộc chương **Bất đồng bộ** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các nguyên lý áp dụng cho event loop, worker pool, thread, task scheduler, server, ứng dụng desktop và các hệ thống xử lý tác vụ.

**Ý chính:** blocking giữ một đơn vị thực thi trong trạng thái chờ; công việc CPU chạy lâu giữ quyền sử dụng đơn vị thực thi. Cả hai có thể trì hoãn công việc khác, nhưng cần xác định đúng nơi bị giữ trước khi chọn cách khắc phục.

## 2. Blocking và long-running là hai vấn đề khác nhau

| Đặc điểm | Tác vụ blocking | Tác vụ chạy lâu |
| --- | --- | --- |
| **Điều gì xảy ra?** | Thread chờ một điều kiện hoặc tài nguyên | Thread/task tiếp tục thực thi nhưng chưa nhường quyền hoặc chưa hoàn tất |
| **CPU trong thời gian đó** | Thường thấp nếu thread đang ngủ chờ I/O/lock; có thể cao nếu busy wait | Thường cao nếu là CPU-bound; có thể thấp nếu bản thân nó cũng chờ |
| **Ví dụ** | Đọc socket blocking, chờ lock, gọi future.get() | Nén tệp lớn, xử lý ảnh, vòng lặp tính toán dài |
| **Ảnh hưởng điển hình** | Giữ thread/worker và làm cạn pool | Chiếm event loop/core hoặc làm tăng thời gian chờ trong hàng đợi |
| **Hướng xử lý** | Dùng I/O async/non-blocking, giới hạn worker, tránh chờ lồng nhau | Chia nhỏ, yield, chuyển sang worker phù hợp hoặc parallelize |

Một tác vụ có thể vừa blocking vừa chạy lâu theo thời gian tường. Ví dụ, một hàm xử lý yêu cầu có thể giữ worker trong 10 giây vì chờ database; CPU của worker thấp nhưng slot worker vẫn bị chiếm. Ngược lại, một callback tính toán 200 ms có thể không block nhưng vẫn đủ dài để làm event loop bỏ lỡ nhiều deadline.

## 3. Đơn vị thực thi nào đang bị giữ?

Trước khi chẩn đoán, hãy xác định công việc đang chiếm loại tài nguyên nào:

| Đơn vị/tài nguyên | Vai trò | Khi bị giữ quá lâu |
| --- | --- | --- |
| **Event-loop thread** | Chạy callback và tiếp tục task sẵn sàng | Nhiều sự kiện và continuation bị trì hoãn |
| **Worker thread** | Thực hiện công việc được đưa vào pool | Pool hết worker, công việc mới xếp hàng |
| **CPU core** | Thực thi lệnh | Các thread runnable khác phải chờ scheduler |
| **Lock/mutex** | Bảo vệ trạng thái dùng chung | Thread khác chờ vào vùng tới hạn |
| **Connection/slot** | Truy cập database, dịch vụ hoặc thiết bị | Yêu cầu khác chờ tài nguyên |
| **Queue capacity** | Giữ công việc đang chờ | Producer bị chặn hoặc bộ nhớ tăng |

Không nên chỉ hỏi «hàm này chạy bao lâu?». Cần hỏi **hàm đó đang giữ tài nguyên nào, trên thread nào, và công việc nào phải chờ vì nó**.

## 4. Blocking trên event loop

Event loop thường chạy callback hoặc continuation trên một thread điều phối. Nó nhận sự kiện I/O, timer và completion rồi thực thi công việc tương ứng. Nếu callback gọi một API blocking, event loop không thể xử lý các sự kiện khác trên cùng thread trong thời gian chờ.

Ví dụ:

    async function handle_request(request):
        profile = blocking_database_query(request.user_id)
        return build_response(profile)

Tên hàm bên ngoài có thể mang dáng dấp async, nhưng lời gọi database vẫn blocking. Trong lúc chờ database, event-loop thread có thể bị giữ và không xử lý được request khác.

### Những công việc dễ block event loop

- Gọi API file, network hoặc database dạng blocking.
- Chờ lock, semaphore hoặc condition.
- Gọi wait/get/join trên future, task hoặc thread.
- Gọi process hoặc command rồi chờ kết thúc theo cách đồng bộ.
- Thực hiện thao tác đồng bộ với thiết bị hoặc thư viện native.
- Đọc/ghi dữ liệu lớn bằng API không nhường quyền.

Một thao tác blocking ngắn và có giới hạn có thể chấp nhận trong một số hệ thống. Nhưng blocking kéo dài hoặc khó dự đoán trên event loop có thể ảnh hưởng tới mọi tác vụ dùng chung loop đó.

## 5. CPU-bound callback cũng có thể làm nghẽn event loop

Không cần gọi API blocking mới làm event loop bị chiếm. Một callback CPU-bound chạy liên tục cũng có thể giữ thread cho tới khi hoàn tất hoặc tự nhường quyền.

Ví dụ:

    async function handle_request(request):
        result = calculate_large_report(request.data)
        return result

Nếu `calculate_large_report` là một hàm đồng bộ mất vài giây, việc đặt nó trong một hàm async không làm phép tính tự động nhường event loop. Từ góc nhìn scheduler, callback vẫn đang chạy trên thread loop.

### Dấu hiệu

- Event-loop lag tăng trong lúc CPU của loop cao.
- Timer và callback nhỏ cũng bị trễ.
- Nhiều kết nối cùng loop có latency tăng dù network không chậm.
- Một callback có thời gian chạy dài hơn đáng kể so với các callback khác.

Giải pháp thường là chuyển phần CPU-bound sang worker phù hợp, chia nhỏ công việc hoặc dùng parallelism nếu thuật toán có thể chia và chi phí phối hợp hợp lý.

## 6. Tác vụ blocking làm cạn worker pool

Worker pool có số thread hữu hạn. Khi một task blocking giữ mỗi worker lâu, số slot còn trống giảm. Nếu mọi worker đều bị giữ, task mới phải nằm trong queue dù chúng có thể thực hiện được ngay khi có worker.

```text
Worker pool: 4 worker

Worker 1: [chờ database----------------]
Worker 2: [chờ file--------------------]
Worker 3: [chờ lock--------------------]
Worker 4: [chờ dịch vụ ngoài-----------]

Queue:     [task A] [task B] [task C] ...
           Không còn worker trống
```

Pool có thể bị bão hòa ngay cả khi CPU utilization thấp. Đây là lý do «CPU còn rảnh» không đồng nghĩa «hệ thống còn capacity để xử lý task».

### Hậu quả

- Task mới chờ lâu trong queue.
- Completion callback hoặc task phụ thuộc cũng bị trì hoãn.
- Timeout tăng và retry có thể tạo thêm tải.
- Queue giữ payload và làm memory footprint tăng.
- Một số loại công việc có thể bị starvation nếu không có fairness hoặc pool riêng.

## 7. Thread-pool starvation do chờ lồng nhau

Một dạng nguy hiểm là task chạy trong worker pool rồi chờ một task khác được submit vào **cùng pool**. Nếu tất cả worker đều đang chờ task con, task con không còn worker để chạy.

Ví dụ với pool có hai worker:

    Worker 1 runs Parent A:
        submit Child A
        wait for Child A

    Worker 2 runs Parent B:
        submit Child B
        wait for Child B

    Queue:
        Child A
        Child B

Hai worker đều đang chờ; hai task con nằm trong queue và không thể bắt đầu. Đây là thread-pool starvation, có thể biểu hiện như deadlock dù không có mutex nào bị khóa vòng tròn.

### Cách tránh

- Tránh blocking wait trên task con được xếp vào cùng pool.
- Dùng async composition để task cha nhường worker trong lúc chờ.
- Dùng pool riêng cho loại công việc blocking nếu cần.
- Thiết kế scheduler có khả năng work-stealing hoặc xử lý nested task phù hợp, nếu runtime hỗ trợ.
- Đặt giới hạn và quan sát queue depth, worker active count.

Tăng số worker có thể trì hoãn vấn đề nhưng không thay thế việc sửa mô hình chờ lồng nhau.

## 8. Head-of-line blocking

**Head-of-line blocking** xảy ra khi một công việc ở đầu hàng đợi hoặc một luồng xử lý tuần tự bị chặn, khiến các công việc phía sau không thể tiến lên dù chúng đã sẵn sàng.

Ví dụ một queue xử lý tuần tự:

    Queue: [Task A: cần dịch vụ chậm] [Task B: nhanh] [Task C: nhanh]

Nếu worker chỉ xử lý theo thứ tự và chờ A hoàn tất, B và C phải đợi. Điều này có thể xảy ra trong:

- Event loop với callback chạy tuần tự.
- Queue FIFO có một consumer.
- Pipeline tuần tự.
- Connection pool hoặc giao thức có thứ tự phản hồi.
- Một lock bảo vệ nhiều loại công việc không liên quan.

### Cách giảm head-of-line blocking

- Tách queue theo loại công việc hoặc mức ưu tiên.
- Dùng nhiều consumer nếu semantics cho phép.
- Giới hạn thời gian chờ và chuyển công việc chậm sang nhánh riêng.
- Cho phép xử lý độc lập song song rồi gom kết quả đúng thứ tự khi cần.
- Tránh để một tác vụ không dự đoán được chiếm đường xử lý của tác vụ latency-sensitive.

Tách queue có thể làm thay đổi thứ tự xử lý và fairness; cần giữ đúng yêu cầu nghiệp vụ.

## 9. Một task chạy lâu có thể làm chậm nhiều task khác như thế nào?

Giả sử một event loop có ba callback:

    Callback A: 2 ms
    Callback B: 800 ms
    Callback C: 3 ms

Nếu loop thực thi từng callback lần lượt và B chạy giữa A và C, C có thể phải chờ gần 800 ms trước khi bắt đầu. Dù C chỉ cần 3 ms, latency của nó bị quyết định bởi thời gian B chiếm loop.

Đây là **queueing delay** do một đơn vị thực thi tuần tự. Thời gian xử lý riêng của C nhỏ không bảo đảm response time nhỏ nếu trước nó có công việc dài.

### Vì sao p99 bị ảnh hưởng mạnh?

Phần lớn callback có thể ngắn, nhưng một tỷ lệ nhỏ callback rất dài có thể đẩy nhiều công việc khác vào đuôi phân phối latency. Vì vậy, chỉ xem thời gian trung bình của callback hoặc throughput tổng có thể bỏ sót vấn đề.

## 10. Chia nhỏ công việc (chunking)

Nếu một công việc CPU-bound có thể chia thành các phần nhỏ, runtime có thể thực thi từng chunk rồi nhường quyền cho công việc khác.

Ví dụ:

    while has_more_items:
        process_next_batch(batch_size)
        yield_to_scheduler_if_needed()

Thay vì giữ event loop trong một callback 2 giây, công việc được chia thành nhiều batch nhỏ. Giữa các batch, scheduler có cơ hội chạy timer, I/O completion hoặc callback khác.

### Chọn kích thước chunk

- Chunk quá lớn: callback vẫn chiếm loop lâu và gây latency.
- Chunk quá nhỏ: overhead scheduling, state save/restore và queue tăng.
- Chunk không đều: một số batch vẫn có thể chạy lâu hơn dự kiến.

Nên đo thời gian mỗi chunk và chọn kích thước dựa trên mục tiêu latency, throughput và chi phí scheduler.

### Chunking không làm phép tính nhanh hơn

Chia nhỏ thường cải thiện fairness và responsiveness, vì công việc khác có cơ hội chạy giữa các chunk. Tổng CPU cần thiết cho phép tính có thể gần như không đổi hoặc tăng nhẹ do overhead. Nếu mục tiêu là rút ngắn thời gian hoàn tất phép tính, cần xem parallelism hoặc tối ưu thuật toán.

## 11. Cooperative yielding và fairness

Trong scheduler cooperative, task phải tự nhường quyền tại những điểm phù hợp. Một task chạy dài mà không yield có thể giữ quyền thực thi và làm task khác chờ.

Các điểm yield có thể là:

- Await một thao tác I/O thực sự chưa hoàn tất.
- Nhường quyền tường minh theo API runtime.
- Kết thúc một batch công việc.
- Kiểm tra cancellation rồi trả quyền điều khiển.
- Đưa phần tiếp theo vào queue để scheduler phân phối lại.

### Yield không tự động làm I/O bất đồng bộ

Nếu task gọi một hàm blocking rồi mới yield, thread đã bị block trước khi có thể nhường quyền. Cần dùng API không chặn hoặc chuyển blocking call ra khỏi event loop trước.

### Fairness

Fairness là mức độ các công việc sẵn sàng có cơ hội tiến triển. Scheduler có thể dùng time slice, round-robin, priority, quota hoặc các chính sách khác. Một tác vụ dài không yield trong môi trường cooperative có thể làm fairness kém; trong môi trường preemptive, scheduler có thể chuyển thread nhưng vẫn chịu chi phí và giới hạn ưu tiên.

## 12. Chuyển công việc sang worker pool

Một cách phổ biến để bảo vệ event loop là offload công việc không phù hợp khỏi thread loop:

- Blocking I/O được chuyển sang pool dành cho blocking operations.
- CPU-bound task được chuyển sang pool/process/compute worker thích hợp.
- Event loop chỉ giữ vai trò điều phối, nhận completion và cập nhật trạng thái.

```text
Event loop
   |
   +--> nhận request và chuẩn bị input
   |
   +--> submit công việc dài
   |          |
   |          v
   |      Worker pool
   |      [blocking I/O / CPU task]
   |          |
   |          v
   +<---- completion notification
   |
   +--> tiếp tục task và gửi response
```

### Chọn pool theo loại công việc

| Pool | Công việc phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| **I/O blocking pool** | API cũ hoặc thư viện chỉ có lời gọi blocking | Số thao tác chờ, thread count, timeout |
| **CPU worker pool** | Tính toán dài có thể chạy ngoài event loop | Số worker theo CPU capacity, queue và load balancing |
| **Dedicated worker** | Công việc đặc biệt cần isolation hoặc trạng thái riêng | Lifecycle, health, restart và giới hạn tài nguyên |
| **Process pool** | Tính toán cần cách ly address space hoặc tận dụng nhiều core trong một số runtime | Serialization, IPC, startup và memory overhead |

Không nên gửi mọi loại công việc vào cùng một pool nếu một loại có thể chiếm hết worker và làm loại khác bị starvation.

## 13. Khi nào dùng thread, process hoặc worker riêng?

Việc offload cần xét bản chất công việc và runtime:

- **Thread:** phù hợp khi công việc cần truy cập chung address space hoặc thư viện thread-safe; blocking I/O có thể giữ thread.
- **Process:** cung cấp cách ly bộ nhớ và lỗi tốt hơn trong một số trường hợp; đổi lại có chi phí giao tiếp và khởi tạo.
- **Dedicated worker:** phù hợp với công việc dài, đặc biệt hoặc có trạng thái riêng; cần giám sát và giới hạn số worker.
- **Event-driven I/O:** phù hợp với nhiều thao tác chờ khi API nền tảng hỗ trợ; không phải giải pháp cho callback CPU dài.

Không có lựa chọn nào miễn phí. Hãy đo chi phí chuyển dữ liệu, context switch, serialization, memory footprint và độ trễ hoàn tất.

## 14. Giới hạn concurrency và backpressure

Nếu hệ thống offload mọi công việc mà không giới hạn, queue của worker pool có thể tăng vô hạn. Event loop không bị block nhưng vẫn có thể tạo quá nhiều task, giữ payload và làm memory tăng.

**Backpressure** là cơ chế làm chậm, từ chối hoặc yêu cầu producer chờ khi consumer không theo kịp.

Các cách triển khai:

- Bounded queue theo số lượng hoặc tổng byte.
- Semaphore giới hạn số task in-flight.
- Admission control theo tải và capacity.
- Giới hạn request đồng thời theo downstream service.
- Trả lỗi quá tải hoặc retry-after thay vì nhận mọi công việc.
- Stream payload lớn thay vì giữ toàn bộ trong bộ nhớ.

### Ví dụ

Nếu một worker pool xử lý tối đa 100 tác vụ đồng thời, hệ thống có thể giới hạn 100 công việc đang chạy và chỉ giữ một queue có kích thước xác định. Khi queue đầy, producer phải chờ, giảm tốc hoặc nhận trạng thái quá tải.

Backpressure giữ hệ thống trong giới hạn có thể phục vụ. Nó không làm capacity tăng, nhưng ngăn backlog vô hạn che giấu tình trạng quá tải.

## 15. Timeout và cancellation cho công việc chạy lâu

Một tác vụ có thể kéo dài vì phụ thuộc ngoài, vòng lặp không kết thúc hoặc tải vượt dự kiến. Cần xác định thời hạn và chính sách hủy:

- **Timeout:** giới hạn thời gian chờ hoặc thời gian cho phép công việc tiếp tục.
- **Cancellation:** yêu cầu công việc dừng hoặc không tiếp tục khi không còn cần.
- **Deadline propagation:** truyền cùng deadline qua các bước downstream để tránh mỗi bước chờ tối đa riêng biệt.
- **Cleanup:** giải phóng lock, buffer, connection và trạng thái tạm khi công việc kết thúc hoặc bị hủy.

Cancellation thường mang tính hợp tác. Nếu task không kiểm tra token/cờ hủy hoặc đang ở native call không hỗ trợ hủy, nó có thể không dừng ngay.

Không nên hủy một task chỉ vì nó chạy lâu nếu nó đang thực hiện một giao dịch không thể bỏ dở. Cần thiết kế rollback, idempotency hoặc compensation cho side effect.

## 16. Lock contention cũng tạo blocking

Một thread có thể bị block vì chờ mutex mà thread khác giữ. Nếu thread giữ lock thực hiện công việc dài hoặc chờ I/O, các thread cần cùng lock bị trì hoãn.

Ví dụ:

    lock(shared_state)
    call_remote_service()   // chờ lâu khi vẫn giữ lock
    update_state()
    unlock(shared_state)

Trong lúc network call chờ, mọi thread cần shared_state đều phải chờ. Cách tổ chức thường tốt hơn là:

1. Lấy lock để đọc/cập nhật trạng thái tối thiểu.
2. Nhả lock.
3. Thực hiện I/O bên ngoài lock.
4. Lấy lock lại để commit nếu trạng thái/version vẫn hợp lệ.

Tuy nhiên, nếu thao tác ngoài và cập nhật trong bộ nhớ phải nguyên tử cùng nhau, cần transaction hoặc protocol rõ ràng; không thể tùy tiện nhả lock mà bỏ invariant.

## 17. Sync-over-async và nguy cơ deadlock

**Sync-over-async** là gọi một thao tác asynchronous rồi chờ kết quả bằng cách blocking, chẳng hạn wait/get trên task hoặc future.

Điều này có thể gây vấn đề:

- Thread hiện tại bị giữ trong lúc chờ.
- Worker pool bị cạn nếu nhiều task cùng chờ task con.
- Trong runtime có synchronization context hoặc event loop đơn, continuation có thể cần quay lại đúng context đang bị block.
- Thread giữ lock trong lúc chờ có thể làm continuation hoặc công việc phụ thuộc không thể chạy.

### Kịch bản deadlock khái niệm

1. Thread UI/event loop gọi async operation.
2. Operation chưa hoàn tất và continuation được lên lịch trở lại UI/event loop.
3. Thread UI/event loop gọi wait đồng bộ và bị block.
4. Continuation cần thread UI/event loop để chạy.
5. Thread đang block chờ continuation; continuation chờ thread đó.

Đây là một kiểu deadlock có thể gặp ở một số runtime/framework. Không phải mọi future.wait đều gây deadlock; cần hiểu scheduler và context capture của môi trường cụ thể.

### Hướng tránh

- Giữ luồng async xuyên suốt khi có thể.
- Không block event loop hoặc UI thread để chờ continuation cần chính thread đó.
- Nếu phải chờ đồng bộ ở ranh giới hệ thống, thực hiện tại thread phù hợp và không giữ lock.
- Dùng API configure/context option theo tài liệu runtime nếu thực sự hiểu semantics.

## 18. Priority inversion và công việc dài

**Priority inversion** xảy ra khi thread ưu tiên cao phải chờ tài nguyên do thread ưu tiên thấp giữ, trong khi thread ưu tiên trung bình có thể tiếp tục chạy và cản thread thấp hoàn tất.

Một công việc dài giữ lock có thể làm thread quan trọng chờ. Nếu scheduler không có cơ chế phù hợp, độ trễ có thể vượt dự kiến.

Biện pháp tùy nền tảng:

- Giảm thời gian giữ lock.
- Tránh làm I/O hoặc xử lý dài trong critical section.
- Dùng priority inheritance/ceiling nếu OS và primitive hỗ trợ.
- Tách tài nguyên hoặc queue theo nhóm ưu tiên.
- Đặt deadline và theo dõi lock wait time.

Tăng priority cho thread đang chờ không tự giải quyết được nếu thread giữ lock không được scheduler cho chạy.

## 19. Head-of-line blocking trong queue và pipeline

Trong pipeline nhiều giai đoạn, một tác vụ chậm ở đầu có thể ngăn các tác vụ khác đi tiếp:

```text
Input queue
  [slow item A] [fast item B] [fast item C]
        |
        v
Single sequential worker
        |
        v
Output queue
```

Nếu thứ tự xử lý không bắt buộc, có thể:

- Tách công việc chậm và nhanh thành queue riêng.
- Dùng nhiều consumer.
- Đưa tác vụ chậm sang worker pool riêng.
- Dùng timeout/retry có giới hạn.
- Cho phép hoàn tất out-of-order nhưng gắn ID để ghép kết quả đúng request.

Nếu thứ tự là yêu cầu nghiệp vụ, không thể chỉ xử lý out-of-order mà không có bước reorder hoặc sequence management.

## 20. Giới hạn thời gian thực thi và cooperative scheduling

Trong scheduler cooperative, có thể đặt mục tiêu mỗi lần chạy task chỉ chiếm một khoảng thời gian nhất định. Khi đạt quota, task lưu trạng thái và nhường quyền.

Ví dụ khái niệm:

    deadline = now() + execution_budget
    while has_more_work():
        process_one_unit()
        if now() >= deadline:
            reschedule_remaining_work()
            yield

Đây là mô hình minh họa. Runtime có thể dùng time slice, cancellation token, task budget hoặc scheduler policy riêng.

### Giới hạn cần lưu ý

- Không thể preempt an toàn mọi đoạn mã tại bất kỳ điểm nào trong cooperative runtime.
- Một đơn vị xử lý quá lớn vẫn có thể vượt budget.
- Yield thường cải thiện fairness, không làm giảm tổng số phép tính.
- Việc lưu trạng thái và lên lịch lại có overhead.

Chia công việc theo đơn vị nhỏ và có thời lượng dự đoán được thường hiệu quả hơn chỉ kiểm tra thời gian sau một bước quá lớn.

## 21. Chọn batch size và mức song song

Khi xử lý dữ liệu lớn, batch size ảnh hưởng tới cả throughput và responsiveness:

| Batch | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Quá lớn** | Ít overhead điều phối, locality có thể tốt | Mỗi lần chạy lâu, tác vụ khác chờ |
| **Quá nhỏ** | Nhiều cơ hội yield, latency giữa các tác vụ có thể tốt hơn | Overhead queue/scheduler tăng |
| **Vừa phải** | Cân bằng thời gian xử lý và cơ hội nhường quyền | Cần đo và điều chỉnh theo workload |

Mức parallelism cũng cần giới hạn theo CPU core, memory bandwidth và downstream capacity. Thêm worker khi hệ thống đã bão hòa có thể tăng contention mà không tăng throughput.

## 22. Đo lường: tìm tác vụ đang trì hoãn người khác

Không chỉ đo thời gian hoàn tất của tác vụ dài; cần đo cả thời gian các tác vụ khác phải chờ vì nó.

| Metric | Ý nghĩa |
| --- | --- |
| **Event-loop lag** | Mức trễ của event loop so với thời điểm cần xử lý sự kiện |
| **Callback/task duration** | Thời gian mỗi lần callback/task chiếm đơn vị thực thi |
| **Worker active/idle count** | Có bao nhiêu worker đang bận hoặc rảnh |
| **Worker queue depth/age** | Số task chờ và tuổi task lâu nhất |
| **Thread blocked time** | Thời gian thread chờ lock, I/O hoặc future |
| **Lock wait/hold time** | Thời gian chờ lock và thời gian giữ lock |
| **CPU utilization/run queue** | Mức bão hòa CPU và số thread runnable chờ được chạy |
| **In-flight operations** | Số thao tác đang chờ hoặc đang thực thi |
| **Timeout/cancellation rate** | Tỷ lệ task không hoàn tất trong thời hạn |
| **Latency percentiles** | p50/p95/p99 của tác vụ và request bị ảnh hưởng |

### Cách đọc một số mẫu

- Event-loop lag cao, CPU loop cao: tìm callback CPU-bound dài hoặc vòng lặp không yield.
- Event-loop lag cao, CPU loop thấp: tìm blocking I/O, lock hoặc synchronous wait.
- Worker queue tăng, worker đều bận và CPU thấp: có thể worker bị block chờ tài nguyên ngoài.
- Worker queue tăng, CPU cao trên các core: có thể CPU capacity đã bão hòa.
- Lock wait cao: tìm thread giữ lock lâu và công việc thực hiện trong vùng tới hạn.
- Queue age cao dù throughput ổn định: có thể head-of-line blocking hoặc fairness kém.

## 23. Quy trình chẩn đoán

1. **Xác định nơi trì hoãn:** event loop, worker pool, CPU, lock, queue hay downstream resource?
2. **Tìm tác vụ dài nhất:** callback, task, native call hoặc critical section nào chiếm thời gian?
3. **Phân biệt chờ và tính toán:** thread đang blocked, runnable hay đang chạy CPU?
4. **Đo queueing delay:** công việc chờ bao lâu trước khi bắt đầu và sau khi hoàn tất bước trước?
5. **Kiểm tra worker saturation:** tất cả worker có bị chiếm bởi cùng một loại công việc không?
6. **Kiểm tra nested wait:** task có chờ task con trong cùng pool hoặc cùng event loop không?
7. **Kiểm tra lock:** có I/O, callback hoặc thao tác dài trong vùng đang giữ lock không?
8. **Đối chiếu dependency:** một task chậm có chặn toàn bộ pipeline hoặc request không?
9. **Kiểm tra tải và backpressure:** producer có tạo công việc nhanh hơn capacity không?
10. **Thay đổi có mục tiêu:** offload, chunk, yield, tách pool, giảm lock scope hoặc giới hạn concurrency.
11. **Đo lại:** so sánh latency percentiles, throughput, CPU, queue và memory dưới cùng workload.

Thread dump, profiler, event-loop diagnostics, distributed tracing và queue metrics bổ sung cho nhau. Một stack trace tại một thời điểm có thể không đủ để phát hiện tác vụ chỉ thỉnh thoảng chiếm loop.

## 24. Ví dụ vận dụng: API tạo báo cáo

Một API tạo báo cáo từ hàng triệu bản ghi. Nó nhận request trên event loop, đọc dữ liệu, tổng hợp và trả file.

### Thiết kế dễ gây trì hoãn

    async function create_report(request):
        rows = await read_data_async(request)
        report = calculate_all_rows(rows)  // CPU-bound, chạy lâu trên loop
        save_file_blocking(report)         // blocking I/O trên loop
        return report_url

Hai đoạn cuối gây hai vấn đề khác nhau:

- `calculate_all_rows` chiếm event-loop thread bằng CPU.
- `save_file_blocking` chặn event-loop thread khi chờ file I/O.

### Thiết kế tách trách nhiệm

    async function create_report(request):
        rows = await read_data_async(request)
        report = await run_on_cpu_workers(calculate_report, rows)
        report_url = await save_file_async(report)
        return report_url

Trong thiết kế này, I/O dùng API async phù hợp; phần tính toán dài được chuyển sang CPU worker. Nếu dữ liệu quá lớn, có thể stream hoặc chia batch để tránh giữ toàn bộ rows/report trong RAM.

### Những giới hạn vẫn cần có

- Giới hạn số báo cáo đang chạy đồng thời.
- Giới hạn dung lượng dữ liệu và kích thước output.
- Dùng bounded queue cho CPU worker.
- Timeout/cancellation và cleanup file tạm.
- Theo dõi thời gian đọc, tính toán, ghi file và queueing riêng.

## 25. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Chỉ API blocking mới làm chậm event loop.» | Callback CPU-bound chạy lâu cũng chiếm event-loop thread. |
| «Async function thì mọi lời gọi bên trong đều async.» | Một lời gọi blocking bên trong vẫn có thể block thread hiện tại. |
| «CPU thấp nghĩa là worker pool còn capacity.» | Worker có thể đều bị block chờ I/O/lock dù CPU rảnh. |
| «Tăng số worker luôn giải quyết starvation.» | Nested wait, downstream saturation và queue không giới hạn vẫn có thể gây nghẽn. |
| «Yield làm phép tính hoàn tất nhanh hơn.» | Yield cải thiện cơ hội tiến triển của task khác; tổng công việc có thể không giảm. |
| «Non-blocking polling liên tục là tốt.» | Busy waiting có thể tiêu thụ CPU và làm tác vụ khác chậm hơn. |
| «Chỉ cần tối ưu thời gian chạy trung bình.» | Một callback dài hiếm gặp vẫn có thể làm p99 latency tăng mạnh. |
| «Đưa mọi việc vào cùng worker pool là đơn giản nhất.» | Blocking task có thể chiếm hết pool và làm CPU task hoặc completion task starvation. |
| «Queue lớn giúp hấp thụ mọi đợt tải.» | Queue không giới hạn chỉ trì hoãn quá tải và làm tăng memory/latency. |
| «Tách queue luôn an toàn.» | Có thể thay đổi thứ tự, fairness và semantics nghiệp vụ. |
| «Hủy task nghĩa là side effect đã dừng.» | Native call hoặc dịch vụ ngoài có thể vẫn tiếp tục; cần cancellation contract. |
| «Một task chờ future không thể deadlock nếu không dùng mutex.» | Thread-pool starvation hoặc sync-over-async có thể gây deadlock không cần vòng khóa cổ điển. |

## 26. Tự kiểm tra

**Câu 1.** Một callback CPU-bound chạy 500 ms trên event loop nhưng không gọi API blocking. Nó có thể trì hoãn timer và I/O completion không?

**Câu 2.** Một worker pool có 8 worker, cả 8 đều chờ database. Vì sao CPU thấp nhưng task mới vẫn phải xếp hàng?

**Câu 3.** Hai parent task chiếm hết hai worker và cùng chờ child task trong queue của pool. Đây là vấn đề gì?

**Câu 4.** Vì sao chia một phép tính 2 giây thành các chunk có thể cải thiện responsiveness nhưng không nhất thiết giảm tổng CPU time?

**Câu 5.** Head-of-line blocking khác với CPU saturation ở điểm nào?

**Câu 6.** Khi nào nên chuyển công việc sang CPU worker pool thay vì I/O blocking pool?

**Câu 7.** Vì sao tăng worker count không phải lúc nào cũng sửa được worker-pool starvation?

**Câu 8.** Một event loop lag cao nhưng CPU thấp. Những nguyên nhân nào nên kiểm tra?

**Câu 9.** Một task async được chờ bằng wait đồng bộ trên thread UI. Rủi ro nào có thể xảy ra?

**Câu 10.** Vì sao cần bounded queue và backpressure khi offload nhiều tác vụ?

### Gợi ý đáp án

1. **Có.** Callback chiếm thread loop trong 500 ms; các callback/timer/completion khác trên loop phải đợi dù callback không gọi API blocking.
2. Vì worker là tài nguyên hữu hạn và đều đang bị giữ trong trạng thái chờ; CPU rảnh không làm worker slot tự giải phóng.
3. **Thread-pool starvation**, có thể dẫn tới deadlock vì child task không còn worker để chạy.
4. Chunking cho scheduler cơ hội chạy task khác giữa các batch; tổng số phép tính gần như không đổi và còn có thể tăng nhẹ do scheduling overhead.
5. Head-of-line blocking là công việc trước trong queue/đường tuần tự ngăn công việc sau tiến lên; CPU saturation là thiếu năng lực CPU cho các thread runnable. Hai hiện tượng có thể cùng tồn tại.
6. CPU worker pool phù hợp với phép tính dài cần CPU; I/O blocking pool dành cho lời gọi chờ I/O hoặc API blocking.
7. Task có thể chờ lồng nhau, pool mới tiếp tục bị chiếm; downstream có thể quá tải; queue và tài nguyên vẫn hữu hạn.
8. Blocking I/O, lock wait, synchronous future wait, callback native hoặc một thread loop đang chờ tài nguyên.
9. UI thread bị block; continuation có thể cần quay lại UI context và gây deadlock trong một số runtime.
10. Để giới hạn số công việc đang chờ, bộ nhớ và tài nguyên downstream; backpressure giúp producer không vượt capacity consumer vô hạn.

## 27. Ghi nhớ

Khi một công việc làm chậm những công việc khác, hãy hỏi:

1. **Tác vụ đang chờ hay đang chạy?** Blocking giữ thread; CPU-bound giữ lượt thực thi.
2. **Tài nguyên nào bị giữ?** Event loop, worker, CPU, lock, connection hay queue?
3. **Công việc nào phải chờ theo?** Callback khác, task con, request phía sau hay toàn bộ pipeline?
4. **Có thể đổi cách thực thi không?** Async I/O, offload, chunking, yield hoặc pool riêng?
5. **Có giới hạn và quan sát không?** Queue, concurrency, timeout, cancellation và latency metrics có được kiểm soát không?

Tác vụ blocking làm giữ thread trong lúc chờ; tác vụ CPU-bound chạy lâu làm giữ thời gian thực thi. Trên event loop, cả hai đều có thể trì hoãn nhiều callback; trong worker pool, blocking có thể làm cạn worker và nested wait có thể gây starvation; trong queue tuần tự, một phần việc chậm có thể gây head-of-line blocking. Cần xác định đúng tài nguyên bị giữ rồi chọn async I/O, worker isolation, chunking, cooperative yielding, giới hạn concurrency hoặc backpressure phù hợp.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu các nguồn trì hoãn này giúp giữ event loop phản hồi, tránh worker pool starvation, kiểm soát độ trễ đuôi và duy trì throughput ổn định khi tải tăng.
