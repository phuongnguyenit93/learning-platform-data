# Phân biệt nhiều công việc cùng tiến triển với chạy cùng thời điểm

## 1. Vì sao cần phân biệt đồng thời và song song?

Một máy chủ có thể nhận nhiều yêu cầu cùng lúc. Trong khi yêu cầu A đang chờ dữ liệu từ ổ đĩa hoặc mạng, hệ thống có thể xử lý yêu cầu B. Một máy tính nhiều lõi còn có thể thực thi lệnh của A và B trên các lõi khác nhau trong cùng khoảng thời gian. Cả hai trường hợp đều giúp hệ thống phục vụ nhiều công việc, nhưng cơ chế thực thi không giống nhau.

Hai khái niệm cần phân biệt:

- **Đồng thời (concurrency):** nhiều công việc có tiến trình thực hiện đang mở và có thể thay phiên hoặc phối hợp để cùng tiến triển trong một khoảng thời gian.
- **Song song (parallelism):** nhiều phần việc thực sự được thực thi cùng thời điểm trên các đơn vị xử lý khác nhau.

Bài học thuộc chương **Đồng thời và song song** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các khái niệm áp dụng cho process, thread, task, event loop, worker pool, hệ thống phân tán và bộ xử lý tăng tốc.

**Ý chính:** concurrency nói về cách tổ chức nhiều công việc để chúng cùng tiến triển; parallelism nói về việc thực thi nhiều phần việc cùng thời điểm. Một chương trình có thể concurrent mà không parallel, và có thể tận dụng parallelism bên trong một hệ thống concurrent.

## 2. Concurrency là gì?

**Concurrency (đồng thời)** là khả năng một hệ thống quản lý nhiều công việc đang diễn ra trong cùng một giai đoạn. Các công việc có thể thay phiên sử dụng CPU, chờ I/O, gửi thông điệp, nhận kết quả hoặc tiếp tục khi một điều kiện được đáp ứng.

Điểm quan trọng không phải mọi công việc đều chạy trong cùng một khoảnh khắc, mà là hệ thống có thể tổ chức tiến trình của nhiều công việc sao cho chúng cùng tiến triển.

Ví dụ trên một CPU core:

```text
Thời gian →
CPU:  A A A | B B | A A | C C C | B B | A

A, B, C đều tiến triển trong cùng giai đoạn,
nhưng tại một thời điểm core chỉ thực thi một luồng lệnh.
```

CPU chuyển từ công việc này sang công việc khác. Khi A chờ I/O, hệ thống có thể chạy B; khi dữ liệu của A sẵn sàng, A lại được tiếp tục. Đây là concurrency dù không có hai luồng lệnh chạy vật lý cùng một lúc trên core đó.

### Concurrency giải quyết vấn đề gì?

- Giữ hệ thống phản hồi khi một công việc đang chờ I/O hoặc sự kiện.
- Quản lý nhiều yêu cầu, phiên, tác vụ hoặc sự kiện đang hoạt động.
- Tách công việc thành các đơn vị có thể tiến triển độc lập.
- Cho phép hệ thống tận dụng thời gian chờ để làm công việc khác.
- Tổ chức phối hợp giữa producer, consumer, worker và các thành phần.

Concurrency là vấn đề về **cấu trúc, điều phối và phối hợp công việc**. Một hệ thống concurrent vẫn có thể chạy trên một core.

## 3. Parallelism là gì?

**Parallelism (song song)** là việc nhiều phần việc được thực thi thật sự cùng thời điểm. Điều này thường cần nhiều đơn vị xử lý: nhiều CPU core, nhiều CPU, GPU compute units hoặc các tài nguyên tính toán độc lập khác.

Ví dụ:

```text
Thời gian →
Core 1:  A A A A A A A A
Core 2:  B B B B B B B B
Core 3:  C C C C C C C C

A, B, C được thực thi đồng thời trên các core khác nhau.
```

Parallelism có thể giúp giảm thời gian hoàn thành một công việc lớn bằng cách chia nó thành các phần có thể chạy độc lập. Nó cũng có thể tăng throughput bằng cách xử lý nhiều yêu cầu hoặc phần việc trong cùng khoảng thời gian.

### Điều kiện để song song có ích

- Có đủ phần việc độc lập hoặc có thể chia nhỏ.
- Có đủ đơn vị xử lý để chạy các phần việc.
- Chi phí chia việc, đồng bộ và gom kết quả không lấn át lợi ích.
- Các phần việc không tranh chấp quá mức trên dữ liệu hoặc tài nguyên chung.
- Hệ thống có đủ bộ nhớ, băng thông và năng lực I/O.

Có nhiều core không có nghĩa mọi chương trình tự động chạy song song. Công việc phải được tổ chức và runtime phải lập lịch để tận dụng các đơn vị xử lý đó.

## 4. So sánh trực tiếp

| Tiêu chí | Concurrency (đồng thời) | Parallelism (song song) |
| --- | --- | --- |
| **Trọng tâm** | Nhiều công việc cùng tiến triển | Nhiều phần việc thực thi cùng thời điểm |
| **Câu hỏi chính** | Làm thế nào quản lý nhiều công việc đang hoạt động? | Làm thế nào thực thi nhiều phần việc cùng lúc? |
| **Số core tối thiểu** | Có thể chỉ cần một core | Thường cần nhiều đơn vị xử lý độc lập |
| **Cách thực hiện** | Interleaving, preemption, event loop, async hoặc nhiều thread | Nhiều core/CPU/compute unit thực thi các phần việc |
| **Lợi ích thường thấy** | Phản hồi tốt, tận dụng thời gian chờ, quản lý nhiều tác vụ | Tăng năng lực tính toán hoặc throughput khi có thể chia việc |
| **Thách thức** | Điều phối, trạng thái, đồng bộ, race condition | Chia việc, cân bằng tải, đồng bộ, tranh chấp tài nguyên và chi phí phối hợp |
| **Có thể tồn tại riêng?** | Có thể concurrent trên một core mà không parallel | Parallel execution thường cũng là một dạng nhiều công việc cùng tiến triển |

Không nên dùng hai từ như từ đồng nghĩa. Concurrency không bảo đảm có thực thi đồng thời về mặt vật lý; parallelism không chỉ là việc có nhiều task được tạo ra.

## 5. Hình dung bằng hai timeline

### Concurrent nhưng không parallel

```text
Một CPU core
Time ─────────────────────────────────────>
        | A | B | A | C | B | A | C |

Chỉ một công việc dùng core tại mỗi thời điểm.
Các công việc thay phiên và cùng tiến triển.
```

### Concurrent và parallel

```text
Nhiều CPU core
Time ─────────────────────────────────────>
Core 1: | A | A | A | A | A |
Core 2: | B | B | B | B | B |
Core 3: | C | C | C | C | C |

A, B, C có đoạn thực thi chồng lấp về thời gian.
```

Hai timeline thể hiện sự khác nhau giữa **đan xen theo thời gian** và **thực thi cùng thời điểm**. Một ứng dụng thực tế có thể chuyển đổi giữa hai trạng thái: một số tác vụ chờ và thay phiên, trong khi các tác vụ khác đang chạy trên nhiều core.

## 6. Concurrency trên một core: interleaving và context switch

Trên một core, hệ điều hành hoặc runtime có thể chia thời gian CPU thành các lượt. Một thread chạy một khoảng, sau đó bị tạm dừng để thread khác chạy. Việc chuyển từ một ngữ cảnh thực thi sang ngữ cảnh khác thường được gọi là **context switch (chuyển ngữ cảnh)**.

Context switch có thể cần lưu trạng thái của thread đang chạy và khôi phục trạng thái của thread tiếp theo, chẳng hạn program counter, stack pointer, thanh ghi và thông tin lập lịch.

### Preemptive scheduling

Với **lập lịch cưỡng chế (preemptive scheduling)**, scheduler có thể tạm dừng một thread đang chạy để cấp CPU cho thread khác, ví dụ khi hết time slice hoặc có thread ưu tiên cao hơn cần chạy.

### Cooperative scheduling

Với **lập lịch hợp tác (cooperative scheduling)**, một tác vụ thường tự nhường quyền điều khiển tại các điểm yield, await, chờ sự kiện hoặc hoàn tất công việc. Nếu một tác vụ không nhường quyền và chạy quá lâu, những tác vụ khác trên cùng event loop có thể bị đói CPU.

### Context switch có chi phí

- Lưu và khôi phục trạng thái thực thi.
- Ảnh hưởng tới locality của cache CPU và TLB.
- Thay đổi lịch sử branch prediction.
- Chi phí scheduler và đồng bộ nội bộ.
- Có thể làm tăng latency nếu chuyển đổi quá thường xuyên.

Concurrency không có nghĩa càng nhiều thread càng tốt. Số lượng đơn vị thực thi phải phù hợp với workload và tài nguyên.

## 7. Vì sao I/O-bound workload hưởng lợi từ concurrency?

Một công việc **I/O-bound** dành nhiều thời gian chờ mạng, đĩa, database hoặc thiết bị. Trong lúc một yêu cầu chờ, CPU có thể xử lý yêu cầu khác.

Ví dụ một server nhận ba yêu cầu:

```text
Request A: xử lý ── chờ database ───────── xử lý kết quả
Request B:      xử lý ─ chờ network ──── xử lý kết quả
Request C:          xử lý ── chờ file ─ xử lý kết quả

CPU có thể làm việc khác trong thời gian một request đang chờ.
```

Concurrency giúp tăng số yêu cầu đang được quản lý và giảm thời gian CPU bị bỏ phí vì chờ I/O. Tuy nhiên, nếu downstream service đã quá tải, nhận thêm yêu cầu đồng thời có thể làm queue dài hơn và latency tăng.

### Blocking I/O và asynchronous I/O

- **Blocking I/O:** thread gọi thao tác và có thể bị chặn cho tới khi thao tác hoàn tất.
- **Asynchronous I/O:** chương trình khởi tạo thao tác rồi tiếp tục công việc khác; khi kết quả sẵn sàng, runtime thông báo hoặc tiếp tục task tương ứng.

Cả hai có thể hỗ trợ concurrency. Blocking I/O thường cần đủ thread để quản lý các thao tác đang chờ; asynchronous I/O có thể quản lý nhiều thao tác chờ bằng ít thread hơn nếu runtime và API hỗ trợ.

## 8. CPU-bound workload và parallelism

Một công việc **CPU-bound** dành phần lớn thời gian cho tính toán: xử lý ảnh, nén dữ liệu, mô phỏng, mã hóa, phân tích số liệu hoặc xử lý ma trận.

Nếu công việc có thể chia thành các phần độc lập, chạy các phần trên nhiều core có thể rút ngắn thời gian hoàn thành.

Ví dụ tính tổng các phần của một mảng lớn:

```text
Input: [ ... dữ liệu lớn ... ]

Worker 1: xử lý phần tử 0       đến N/4
Worker 2: xử lý phần tử N/4     đến N/2
Worker 3: xử lý phần tử N/2     đến 3N/4
Worker 4: xử lý phần tử 3N/4    đến N

Coordinator: kết hợp bốn kết quả con
```

Nếu các vùng dữ liệu không chồng lấp và việc gom kết quả có chi phí thấp, công việc có thể chạy song song. Nếu mọi worker phải liên tục khóa cùng một cấu trúc dữ liệu, lợi ích có thể giảm mạnh.

### Nhiều thread không tự tạo parallelism

Nếu runtime hoặc môi trường chỉ có một đơn vị thực thi tại một thời điểm, nhiều thread vẫn có thể chỉ thay phiên. Ngược lại, một runtime có thể dùng worker pool để đưa các task lên nhiều core khi có tài nguyên.

## 9. Một hệ thống có thể vừa concurrent vừa parallel

Trong thực tế, hai khái niệm thường kết hợp:

- Hệ thống nhận nhiều yêu cầu đồng thời.
- Mỗi yêu cầu được chia thành các task nhỏ.
- Scheduler phân phối task lên worker.
- Nhiều worker chạy song song trên các core.
- Một số task chờ I/O và nhường tài nguyên cho task khác.
- Kết quả được gom lại và trả về theo đúng request.

```mermaid
flowchart TD
    IN["Nhiều request cùng hoạt động"] --> SCHED["Runtime / task scheduler"]
    SCHED --> Q["Ready queue"]
    Q --> W1["Worker trên Core 1"]
    Q --> W2["Worker trên Core 2"]
    Q --> W3["Worker trên Core 3"]
    W1 --> IO["Một số task chờ I/O"]
    W2 --> DONE["Task hoàn tất"]
    W3 --> DONE
    IO --> Q
    DONE --> OUT["Kết quả / response"]
```

Sơ đồ thể hiện concurrency ở cấp hệ thống và parallelism ở cấp thực thi worker. Task chờ I/O có thể quay lại hàng đợi sẵn sàng khi sự kiện hoàn tất.

## 10. Process, thread và task là gì trong bức tranh này?

Các đơn vị thực thi khác nhau cung cấp cách tổ chức concurrency và parallelism:

| Đơn vị | Mô tả | Vai trò thường gặp |
| --- | --- | --- |
| **Process** | Tiến trình do hệ điều hành quản lý, thường có không gian địa chỉ riêng | Cách ly và triển khai nhiều thành phần độc lập |
| **Thread** | Luồng thực thi được scheduler lập lịch trong process | Chạy đồng thời và có thể song song trên nhiều core |
| **Task/job** | Đơn vị công việc logic do ứng dụng/runtime quản lý | Chia nhỏ công việc, đưa vào queue và lập lịch |
| **Coroutine/fiber** | Đơn vị thực thi nhẹ có thể tạm dừng và tiếp tục theo runtime | Quản lý nhiều tác vụ chờ với chi phí thấp hơn thread trong một số môi trường |
| **Event/callback** | Công việc được kích hoạt khi sự kiện xảy ra | Phản hồi I/O, timer hoặc thông điệp |

Task không nhất thiết bằng thread. Một task có thể được chạy trên thread pool; nhiều task có thể lần lượt chạy trên một thread; hoặc nhiều task được phân phối trên nhiều thread để parallel.

## 11. Event loop và concurrency không cần một thread cho mỗi tác vụ

**Event loop** là cơ chế lặp nhận sự kiện, chọn callback/task sẵn sàng và thực thi chúng. Khi một thao tác I/O bất đồng bộ đang chờ, event loop có thể xử lý sự kiện khác thay vì giữ một thread riêng bị block cho từng thao tác.

Ví dụ:

```text
while event_loop_is_running:
    events = wait_for_ready_events()
    for event in events:
        run_callback_or_resume_task(event)
```

Một event loop có thể chạy trên một thread và quản lý nhiều hoạt động I/O concurrent. Điều đó không tự tạo parallelism cho các callback CPU-bound: nếu một callback chạy tính toán dài mà không nhường quyền, các sự kiện khác trên cùng loop phải chờ.

### Khi cần thêm worker

Một thiết kế thường dùng là event loop nhận sự kiện và chuyển công việc CPU-bound sang worker pool. Khi worker hoàn tất, kết quả được đưa về event loop để cập nhật trạng thái hoặc gửi response.

## 12. Asynchronous không đồng nghĩa với parallel

**Asynchronous (bất đồng bộ)** mô tả cách khởi tạo và tiếp tục một thao tác mà không cần chặn luồng gọi trong suốt thời gian chờ. Nó thường hỗ trợ concurrency, nhưng không nhất thiết thực thi nhiều lệnh CPU cùng thời điểm.

Ví dụ:

```text
start request A ──> await response
start request B ──> await response
handle event C
resume request B
resume request A
```

Một event loop đơn có thể luân phiên quản lý A, B và C. Các thao tác mạng có thể đang được thiết bị/hệ điều hành xử lý trong lúc event loop làm công việc khác, nhưng phần callback CPU trên event loop vẫn thực thi lần lượt.

Ngược lại, một API đồng bộ cũng có thể được gọi từ nhiều thread trên nhiều core và chạy song song. Vì vậy:

- Async thường là kỹ thuật hỗ trợ concurrency.
- Parallelism là thuộc tính thực thi cùng thời điểm.
- Async không bảo đảm parallelism; synchronous không loại trừ parallelism.

## 13. Lập lịch: ai quyết định công việc nào chạy?

**Scheduler (bộ lập lịch)** quyết định đơn vị thực thi nào được cấp tài nguyên xử lý và khi nào. Tùy hệ thống, scheduler có thể nằm trong hệ điều hành, runtime, framework hoặc nhiều tầng phối hợp.

Một số chiến lược:

- **Time slicing:** chia thời gian CPU thành các lượt.
- **Priority scheduling:** ưu tiên tác vụ theo mức ưu tiên.
- **Work stealing:** worker rảnh lấy task từ hàng đợi của worker khác.
- **Work sharing:** một worker chuyển task sang hàng đợi khác để cân bằng.
- **Cooperative yielding:** task tự nhường quyền khi chờ hoặc tới điểm phù hợp.
- **Event-driven scheduling:** kích hoạt task khi sự kiện sẵn sàng.

### Work stealing

Trong một worker pool, mỗi worker có thể giữ một hàng đợi task. Khi worker hết việc, nó lấy task từ worker khác. Cơ chế này có thể giúp cân bằng tải khi thời lượng task khác nhau.

Tuy nhiên, work stealing có chi phí truy cập queue, đồng bộ, di chuyển dữ liệu và locality. Nó không bảo đảm mọi workload đều cân bằng hoàn hảo.

## 14. Throughput, latency và responsiveness

Concurrency và parallelism có thể cải thiện những mục tiêu khác nhau:

- **Latency (độ trễ):** thời gian một yêu cầu hoặc công việc cần để hoàn tất.
- **Throughput (thông lượng):** số yêu cầu hoặc lượng công việc hoàn thành trong một đơn vị thời gian.
- **Responsiveness (khả năng phản hồi):** hệ thống có tiếp tục nhận và phản hồi sự kiện/người dùng trong khi công việc khác đang chờ hoặc chạy dài hay không.

| Mục tiêu | Concurrency có thể giúp | Parallelism có thể giúp |
| --- | --- | --- |
| Phản hồi trong lúc chờ I/O | Có, bằng cách chạy công việc khác | Có thể, nhưng không phải điều kiện bắt buộc |
| Tăng số request đang được quản lý | Có | Có thể tăng năng lực xử lý |
| Rút ngắn một phép tính CPU lớn | Không nhất thiết | Có, nếu chia việc hiệu quả |
| Tăng throughput | Có thể, nhất là I/O-bound | Có, nếu CPU-bound và đủ tài nguyên |
| Giảm latency p99 | Có thể giảm chờ, nhưng queue/lock có thể làm xấu đi | Có thể giảm thời gian xử lý, nhưng contention có thể tăng |

Một hệ thống có thể có throughput cao nhưng latency cao nếu queue dài. Thêm concurrency có thể làm số tác vụ đang chờ tăng mà không tăng năng lực xử lý thực tế.

## 15. Giới hạn mở rộng: overhead và Amdahl's law

Khi chia công việc thành nhiều phần chạy song song, phần tuần tự vẫn phải thực hiện. Ngoài ra còn có chi phí tạo task, lập lịch, đồng bộ, truyền dữ liệu và gom kết quả.

**Amdahl's law** mô tả giới hạn speedup khi một phần công việc không thể song song hóa. Nếu tỷ lệ tuần tự là (S) và phần còn lại được chia cho (N) đơn vị xử lý lý tưởng, speedup tối đa gần đúng:

[
	ext{Speedup}(N)=rac{1}{S+rac{1-S}{N}}
]

Ví dụ, nếu 20% thời gian là tuần tự ((S=0.2)), dù có vô hạn core thì speedup lý tưởng cũng không vượt quá 5 lần:

[
lim_{N	oinfty}	ext{Speedup}(N)=rac{1}{0.2}=5
]

Đây là mô hình lý tưởng. Trong thực tế, đồng bộ, contention, memory bandwidth, load imbalance và scheduling overhead có thể làm speedup thấp hơn.

## 16. Vì sao thêm thread hoặc task có thể làm hệ thống chậm hơn?

Thêm đơn vị thực thi có thể làm tăng:

- Context switch và chi phí scheduler.
- Tranh chấp lock, atomic và cấu trúc dữ liệu chung.
- Cache miss, false sharing và áp lực memory bandwidth.
- Số stack, buffer, queue và metadata cần giữ.
- Số kết nối tới database hoặc dịch vụ ngoài.
- Thời gian chờ do oversubscription (nhiều thread runnable hơn số đơn vị xử lý).

### Oversubscription

Nếu một máy có ít core nhưng có quá nhiều thread CPU-bound runnable, scheduler phải chuyển đổi thường xuyên. Mỗi thread nhận ít thời gian CPU hơn, cache locality kém hơn và throughput có thể giảm.

### Queue growth

Nếu producer tạo task nhanh hơn tốc độ worker xử lý, queue tăng. Hệ thống có vẻ đang quản lý nhiều công việc concurrent hơn, nhưng latency và memory footprint có thể tăng trong khi throughput không đổi.

Concurrency cần giới hạn phù hợp, không phải càng nhiều càng tốt.

## 17. Chia việc để chạy song song

Một công việc có thể được chia theo hai hướng:

- **Data parallelism:** áp dụng cùng một phép xử lý lên nhiều phần dữ liệu độc lập.
- **Task parallelism:** chạy các loại công việc hoặc bước xử lý khác nhau đồng thời.

### Data parallelism

Ví dụ xử lý ảnh lớn theo các vùng không chồng lấp:

```text
Image
┌────────────┬────────────┐
│ Tile 1     │ Tile 2     │
├────────────┼────────────┤
│ Tile 3     │ Tile 4     │
└────────────┴────────────┘

Worker 1 → Tile 1
Worker 2 → Tile 2
Worker 3 → Tile 3
Worker 4 → Tile 4
```

Các worker áp dụng cùng thuật toán lên những vùng dữ liệu khác nhau.

### Task parallelism

Ví dụ xử lý đơn hàng có thể thực hiện xác thực, kiểm tra tồn kho và tính phí vận chuyển đồng thời nếu các bước độc lập:

```text
                Order
                  |
          ┌───────┼────────┐
          v       v        v
       Validate  Inventory Shipping
          └───────┼────────┘
                  v
             Combine result
```

Nếu một bước phụ thuộc kết quả của bước khác, không thể chạy chúng hoàn toàn song song. Cần xác định dependency graph trước khi chia task.

## 18. Dependency graph và critical path

Một công việc lớn thường có các bước phụ thuộc. **Dependency graph (đồ thị phụ thuộc)** mô tả bước nào phải hoàn tất trước bước nào. **Critical path (đường găng)** là chuỗi phụ thuộc có tổng thời gian dài nhất và quyết định thời gian hoàn thành tối thiểu trong điều kiện lý tưởng.

Ví dụ:

```mermaid
flowchart TD
    A["Đọc dữ liệu"] --> B["Tiền xử lý"]
    B --> C["Tính toán phần 1"]
    B --> D["Tính toán phần 2"]
    B --> E["Tính toán phần 3"]
    C --> F["Gom kết quả"]
    D --> F
    E --> F
    F --> G["Ghi kết quả"]
```

Ba bước tính toán có thể chạy song song sau khi tiền xử lý hoàn tất. Nhưng bước gom kết quả phải chờ cả ba. Nếu phần 2 chậm hơn nhiều, nó có thể nằm trên critical path và quyết định thời gian hoàn thành.

Thêm worker cho phần 1 hoặc phần 3 không nhất thiết giúp nếu phần 2 vẫn là nút thắt.

## 19. Chia sẻ trạng thái và đồng bộ

Concurrency và parallelism làm tăng khả năng nhiều đơn vị thực thi cùng truy cập dữ liệu. Nếu dữ liệu có thể thay đổi, cần xác định:

- Ai được đọc và ai được ghi?
- Có nhiều writer cùng lúc không?
- Thao tác nào phải nguyên tử?
- Khi nào dữ liệu mới được nhìn thấy ở thread khác?
- Một công việc có thể bị hủy hoặc chạy lại không?

Các chiến lược phổ biến:

| Chiến lược | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Immutable data** | Dữ liệu sau khi tạo không thay đổi | Có thể cần tạo bản mới hoặc sao chép |
| **Ownership transfer** | Một thời điểm chỉ một đơn vị sở hữu quyền cập nhật | Cần quản lý chuyển quyền |
| **Message passing** | Trao đổi thông điệp thay vì cùng sửa trạng thái | Có chi phí truyền/tuần tự hóa |
| **Mutex/lock** | Bảo vệ vùng dữ liệu dùng chung | Có thể gây contention hoặc deadlock |
| **Atomic operations** | Cập nhật một giá trị theo thao tác nguyên tử | Ordering và cấu trúc lock-free phức tạp |
| **Transactional approach** | Gom thay đổi thành giao dịch có quy tắc commit/rollback | Có thể tốn chi phí và cần xử lý xung đột |

Không có một cách đồng bộ phù hợp cho mọi tình huống. Dữ liệu ít thay đổi có thể phù hợp với immutable sharing; dữ liệu cập nhật thường xuyên có thể cần lock hoặc ownership rõ ràng.

## 20. Race condition và data race

**Race condition** xảy ra khi kết quả phụ thuộc vào thứ tự hoặc thời điểm các công việc đồng thời diễn ra. **Data race** là một dạng lỗi truy cập bộ nhớ, khi nhiều thread có truy cập xung đột (ít nhất một thao tác ghi) mà không có đồng bộ phù hợp theo hợp đồng runtime.

Ví dụ race condition nghiệp vụ:

1. Hai yêu cầu cùng đọc số lượng hàng còn lại là 1.
2. Cả hai đều quyết định rằng hàng còn đủ.
3. Cả hai cùng tạo đơn hàng.
4. Hệ thống bán vượt số lượng tồn.

Ví dụ data race:

```text
shared counter = 0

Thread A: read counter
Thread B: read counter
Thread A: write counter + 1
Thread B: write counter + 1
```

Kết quả có thể mất một lần cập nhật. Cần atomic increment, lock hoặc một giao thức ownership phù hợp.

Hai khái niệm không đồng nghĩa: một race condition có thể tồn tại ở cấp nghiệp vụ dù mọi thao tác bộ nhớ riêng lẻ đều atomic; data race là vấn đề ở cấp truy cập bộ nhớ.

## 21. Message passing và actor-style concurrency

Thay vì nhiều thread cùng sửa một cấu trúc dữ liệu, hệ thống có thể giao công việc cho một thành phần sở hữu trạng thái và gửi thông điệp tới nó.

Ví dụ:

```text
Client A ── message ──┐
                      v
                  Account worker
                      ^
Client B ── message ──┘

Account worker xử lý lần lượt các thông điệp
và cập nhật trạng thái tài khoản của mình.
```

Đây là một dạng tổ chức concurrency theo message passing/actor-style. Nhiều actor có thể xử lý song song; mỗi actor có thể tuần tự hóa các thao tác trên trạng thái riêng.

Lợi ích:

- Giảm chia sẻ mutable state trực tiếp.
- Ranh giới sở hữu trạng thái rõ hơn.
- Dễ đưa công việc vào queue và phân phối.

Đánh đổi:

- Cần quản lý queue, backpressure và thứ tự thông điệp.
- Message có thể trễ, trùng hoặc thất lạc tùy hệ thống.
- Cần thiết kế retry, idempotency và phục hồi trạng thái.

Message passing không tự động loại bỏ mọi race condition; nó thay đổi nơi và cách phối hợp xảy ra.

## 22. Concurrency trong hệ thống phân tán

Concurrency không chỉ xuất hiện trong một máy. Nhiều service hoặc node có thể xử lý các yêu cầu và sự kiện cùng lúc. Chúng không chia sẻ một bộ nhớ vật lý chung theo cách thread trong một process có thể làm.

Trong hệ thống phân tán:

- Mỗi node có clock và trạng thái cục bộ.
- Thông điệp có độ trễ và có thể tới không theo thứ tự gửi.
- Hai node có thể cùng cập nhật một thực thể.
- Lỗi mạng khiến không biết chắc một thao tác đã hoàn tất hay chưa.
- Cần quy tắc consistency, versioning, transaction hoặc conflict resolution.

Một hệ thống phân tán có thể có concurrency cao mà không có parallelism theo nghĩa các lệnh chạy trên cùng một CPU. Các node độc lập cũng có thể thực thi song song trên những máy khác nhau.

### Ví dụ cập nhật cùng một bản ghi

Hai service cùng đọc version 5 của một bản ghi rồi cùng cập nhật. Nếu không có optimistic concurrency control, transaction hoặc cơ chế phân xử, một cập nhật có thể ghi đè cập nhật kia.

Đây là vấn đề phối hợp trạng thái đồng thời; tăng số máy không tự giải quyết nó.

## 23. Giới hạn tài nguyên và backpressure

Concurrency làm tăng số công việc đang hoạt động. Mỗi công việc có thể giữ bộ nhớ, socket, file handle, kết nối database hoặc slot worker.

Nếu hệ thống nhận công việc không giới hạn:

- Queue có thể tăng vô hạn.
- Bộ nhớ giữ payload tăng.
- Connection pool bị cạn.
- Downstream service bị quá tải.
- Latency tăng dù CPU không bận.

Các biện pháp:

- Bounded queue: giới hạn số lượng hoặc tổng byte.
- Backpressure: yêu cầu producer giảm tốc hoặc chờ.
- Admission control: từ chối hoặc trì hoãn công việc khi quá tải.
- Concurrency limit: giới hạn số tác vụ đang chạy.
- Timeout/cancellation: kết thúc công việc không còn cần thiết.
- Bulkhead: chia tài nguyên theo nhóm để một workload không chiếm hết toàn hệ thống.

Concurrency tốt là concurrency nằm trong giới hạn hệ thống có thể xử lý và có cơ chế phản ứng khi quá tải.

## 24. Cách lựa chọn giữa concurrency và parallelism

| Loại workload | Hướng tiếp cận thường phù hợp | Lý do |
| --- | --- | --- |
| Nhiều yêu cầu chờ network/database | Concurrency, async I/O hoặc thread pool | Tận dụng thời gian chờ |
| Tính toán số học lớn, chia được dữ liệu | Parallelism trên nhiều core | Tăng năng lực tính toán |
| Nhiều tác vụ độc lập, thời lượng khác nhau | Task scheduler/worker pool | Cân bằng tải và điều phối |
| Một event loop xử lý nhiều socket | Concurrency event-driven | Không cần một thread bị block cho mỗi socket |
| Pipeline có nhiều giai đoạn | Concurrency giữa stage; parallelism bên trong stage nếu có lợi | Chồng lấp I/O và tính toán |
| Tác vụ chia sẻ nhiều trạng thái mutable | Giảm chia sẻ, dùng ownership hoặc đồng bộ | Tránh contention và lỗi dữ liệu |
| Downstream đã quá tải | Giới hạn concurrency/backpressure | Không tạo thêm queue và latency |

Không nên chọn mô hình chỉ theo số core. Cần xét thời gian chờ, lượng tính toán, mức độc lập, tài nguyên chung, mục tiêu latency/throughput và chi phí phối hợp.

## 25. Đo lường hiệu quả

Để biết concurrency hoặc parallelism có thực sự giúp ích, hãy đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Throughput** | Số công việc hoàn tất mỗi giây |
| **Latency percentiles** | p50, p95, p99 của thời gian hoàn thành |
| **CPU utilization** | Mức sử dụng CPU và phân bố giữa các core |
| **Runnable/ready queue** | Số thread/task sẵn sàng nhưng chưa được chạy |
| **Queue depth/age** | Số công việc chờ và tuổi công việc lâu nhất |
| **Context switches** | Tần suất chuyển ngữ cảnh |
| **Lock wait/hold time** | Thời gian chờ và giữ khóa |
| **Worker utilization** | Mức bận của worker pool |
| **I/O wait** | Thời gian chờ network, disk hoặc dịch vụ ngoài |
| **Memory footprint** | Bộ nhớ giữ bởi task, stack, queue và buffer |

### Cách đọc một số mẫu số liệu

- CPU thấp, nhiều thread blocked vì I/O: concurrency hoặc async I/O có thể giúp tận dụng thời gian chờ.
- CPU cao, nhiều core rảnh: có thể công việc chưa được chia hoặc scheduler chưa tận dụng parallelism.
- CPU cao trên mọi core, throughput không tăng: có thể đã chạm giới hạn tính toán hoặc contention.
- Queue tăng, worker bận tối đa: producer nhanh hơn capacity; cần backpressure hoặc tăng năng lực phù hợp.
- Context switch và lock wait tăng mạnh: quá nhiều đơn vị thực thi hoặc vùng chia sẻ gây tranh chấp.

Đo trên workload thực tế và so sánh cùng điều kiện tải. Một microbenchmark ngắn không luôn dự đoán được hành vi của toàn hệ thống.

## 26. Ví dụ tổng hợp: dịch vụ xử lý đơn hàng

Một dịch vụ nhận đơn hàng cần:

1. Nhận request.
2. Đọc thông tin khách hàng.
3. Kiểm tra tồn kho.
4. Tính phí vận chuyển.
5. Ghi đơn hàng và trả response.

### Concurrency

Trong khi request A chờ database, dịch vụ có thể tiếp tục xử lý request B. Event loop hoặc worker pool quản lý nhiều request đang hoạt động.

### Parallelism

Với một request, kiểm tra tồn kho ở nhiều kho độc lập hoặc tính phí cho nhiều kiện hàng có thể được chia thành task và chạy trên nhiều worker nếu các bước không phụ thuộc nhau.

### Phối hợp

Khi các task con hoàn tất, hệ thống gom kết quả, kiểm tra điều kiện nghiệp vụ rồi ghi đơn hàng. Ghi đơn cần transaction hoặc cơ chế nhất quán phù hợp để tránh hai request cùng bán vượt tồn kho.

### Những rủi ro cần kiểm soát

- Quá nhiều request concurrent làm cạn connection pool.
- Task song song tranh chấp cache hoặc cấu trúc dữ liệu chung.
- Một task con chậm làm request chờ trên critical path.
- Retry không idempotent tạo đơn trùng.
- Queue không giới hạn làm tăng memory footprint.

## 27. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Concurrency và parallelism là một.» | Concurrency là nhiều công việc cùng tiến triển; parallelism là thực thi cùng thời điểm. |
| «Có nhiều thread nghĩa là đang chạy song song.» | Thread có thể chỉ thay phiên trên một core. |
| «Một core không thể chạy chương trình concurrent.» | Scheduler/event loop có thể luân phiên nhiều công việc trên một core. |
| «Async đồng nghĩa với parallel.» | Async thường giúp concurrency; callback CPU trên một event loop vẫn có thể chạy lần lượt. |
| «Synchronous thì không thể parallel.» | Nhiều lời gọi đồng bộ từ các thread khác nhau vẫn có thể chạy trên nhiều core. |
| «Thêm thread luôn tăng throughput.» | Context switch, lock, memory bandwidth và oversubscription có thể làm chậm hệ thống. |
| «CPU utilization cao nghĩa là hệ thống hiệu quả.» | CPU có thể bận vì contention, spin hoặc GC mà throughput không tăng. |
| «Concurrency chỉ dùng cho I/O.» | Nó còn dùng để điều phối task, event, pipeline và nhiều loại công việc khác. |
| «Parallelism luôn làm một tác vụ nhanh hơn.» | Chi phí chia việc, đồng bộ và phần tuần tự có thể lấn át lợi ích. |
| «Nhiều core tự động làm dữ liệu an toàn.» | Chia sẻ trạng thái vẫn cần ownership, synchronization và memory ordering. |
| «Queue càng lớn thì càng chịu được nhiều tải.» | Queue không giới hạn có thể làm latency và memory tăng tới mức cạn tài nguyên. |
| «Message passing loại bỏ mọi lỗi đồng thời.» | Queue, retry, thứ tự message và cập nhật trạng thái vẫn cần thiết kế đúng. |

## 28. Tự kiểm tra

**Câu 1.** Một CPU core luân phiên chạy ba task A, B và C. Đây là concurrency, parallelism hay cả hai?

**Câu 2.** Ba task chạy thật sự cùng thời điểm trên ba core khác nhau. Đây là thuộc tính nào?

**Câu 3.** Một event loop đơn quản lý 10.000 socket đang chờ I/O. Có thể nói nó đang quản lý concurrency không? Có thể kết luận 10.000 callback chạy song song không?

**Câu 4.** Một workload CPU-bound được chia thành bốn phần độc lập chạy trên bốn core. Cơ chế nào đang được tận dụng?

**Câu 5.** Vì sao tăng số worker có thể làm p99 latency xấu đi dù throughput gần như không đổi?

**Câu 6.** Một producer tạo task nhanh hơn worker xử lý. Cần cơ chế gì để ngăn queue tăng vô hạn?

**Câu 7.** Một hệ thống có race condition nghiệp vụ dù tất cả thao tác counter đều atomic. Điều này có thể xảy ra không?

**Câu 8.** Vì sao task parallelism cần dependency graph?

**Câu 9.** Một server xử lý nhiều request đồng thời nhưng mỗi callback CPU chỉ chạy lần lượt trên một thread. Hệ thống có concurrency không? Có parallelism trong các callback đó không?

### Gợi ý đáp án

1. **Concurrency**, vì các task cùng tiến triển theo cách thay phiên; trên một core không có thực thi song song vật lý tại cùng thời điểm.
2. **Parallelism**, vì các task được thực thi đồng thời trên nhiều đơn vị xử lý.
3. Có thể quản lý **concurrency**. Không thể kết luận 10.000 callback CPU chạy song song; event loop đơn thường thực thi callback lần lượt.
4. **Parallelism**, cụ thể là chia công việc thành các phần độc lập để chạy trên nhiều core.
5. Oversubscription, context switch, lock contention, queueing hoặc tranh chấp downstream có thể tăng latency mà không tăng capacity.
6. Bounded queue, backpressure, admission control và giới hạn concurrency.
7. **Có.** Mỗi thao tác atomic vẫn có thể tham gia một chuỗi quyết định nghiệp vụ sai nếu các bước đọc/kiểm tra/cập nhật không được phối hợp như một giao dịch.
8. Để biết bước nào có thể chạy đồng thời và bước nào phải chờ kết quả của bước khác; nó giúp tìm critical path và tránh chạy sai thứ tự.
9. Có **concurrency** vì nhiều request đang hoạt động và thay phiên tiến triển. Các callback CPU trên một thread đơn không chạy song song với nhau.

## 29. Ghi nhớ

Khi phân tích một hệ thống nhiều công việc, hãy hỏi:

1. **Có bao nhiêu công việc đang hoạt động?** Đây là góc nhìn concurrency.
2. **Chúng thay phiên hay thực thi cùng thời điểm?** Đây là khác biệt giữa interleaving và parallelism.
3. **Ai lập lịch?** OS scheduler, runtime, event loop hay worker pool?
4. **Workload đang chờ hay đang tính toán?** I/O-bound và CPU-bound cần cách tổ chức khác nhau.
5. **Phần việc có độc lập không?** Dependency graph và critical path quyết định khả năng song song hóa.
6. **Chi phí phối hợp là bao nhiêu?** Lock, queue, context switch, memory bandwidth và backpressure đều ảnh hưởng kết quả.

Concurrency giúp nhiều công việc cùng tiến triển bằng cách tổ chức và điều phối chúng; parallelism cho phép nhiều phần việc thực sự chạy cùng thời điểm trên nhiều đơn vị xử lý. Một core vẫn có thể hỗ trợ concurrency qua interleaving hoặc event loop, còn nhiều core chỉ tạo cơ hội cho parallelism khi công việc có thể chia và runtime lập lịch phù hợp.

Đối với **runtime của chương trình và phần mềm nói chung**, phân biệt hai khái niệm giúp chọn đúng mô hình thực thi, tối ưu workload I/O-bound và CPU-bound, thiết kế đồng bộ an toàn, kiểm soát queue và đánh giá hiệu năng bằng throughput, latency cùng mức sử dụng tài nguyên.
