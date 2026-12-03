# Luồng hệ điều hành và đơn vị thực thi do runtime quản lý

## 1. Một chương trình có thể có nhiều luồng thực thi

Một ứng dụng thường cần xử lý nhiều việc: nhận dữ liệu mạng, cập nhật giao diện, ghi log, tính toán và chờ thiết bị. Nếu mọi công việc đều phải chạy lần lượt trên một luồng duy nhất, một thao tác chờ có thể khiến các công việc khác bị đình trệ. Hệ thống vì vậy tổ chức chương trình thành những **luồng thực thi (threads)** hoặc các đơn vị công việc có thể được điều phối độc lập.

Trong nhiều hệ điều hành, **OS thread (luồng hệ điều hành)** là đơn vị được kernel lập lịch để chạy trên CPU. Nhưng ở tầng phần mềm, một **runtime** có thể tạo thêm những đơn vị thực thi nhẹ hơn như task, coroutine, fiber hoặc green thread. Những đơn vị này có thể được runtime điều phối trên một hay nhiều OS thread.

Bài học thuộc chương **Luồng thực thi** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Các tên gọi task, coroutine hay fiber có thể khác giữa các hệ thống; điều quan trọng là xác định **ai tạo đơn vị thực thi, ai lập lịch, trạng thái nào được lưu và đơn vị đó chạy trên tài nguyên nào**.

### Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ai thường quản lý/lập lịch? |
|---|---|---|
| **Process (tiến trình)** | Thực thể OS quản lý, có không gian địa chỉ và tài nguyên | Kernel quản lý vòng đời và tài nguyên |
| **OS thread / kernel thread** | Luồng thực thi được kernel nhận biết và lập lịch | Kernel scheduler |
| **User-level thread / green thread** | Luồng logic được runtime quản lý; có thể được ánh xạ lên OS thread | Runtime scheduler |
| **Task** | Đơn vị công việc do OS hoặc runtime định nghĩa; thường có trạng thái hoàn thành/chờ | Tùy mô hình |
| **Coroutine** | Đơn vị thực thi có thể tạm dừng và tiếp tục tại điểm đã lưu trạng thái | Runtime hoặc cơ chế ngôn ngữ |
| **Fiber** | Thường là luồng nhẹ ở user space, có ngữ cảnh riêng và được chuyển theo cơ chế hợp tác hoặc runtime | Runtime hoặc ứng dụng |
| **Event/callback** | Công việc được kích hoạt khi sự kiện xảy ra | Event loop hoặc hệ thống sự kiện |

**Tên gọi không có một định nghĩa duy nhất áp dụng cho mọi nền tảng.** Một hệ thống có thể gọi đơn vị của nó là task nhưng thực chất ánh xạ trực tiếp tới OS thread; hệ thống khác có thể gọi task là công việc nhẹ chạy trên một nhóm worker thread. Cần đọc mô hình thực thi của runtime cụ thể thay vì suy ra chỉ từ tên.

## 2. Process và thread khác nhau thế nào?

Process thường là **phạm vi tài nguyên và cô lập**, còn thread là **một luồng điều khiển** bên trong phạm vi đó.

| Đặc điểm | Process | OS thread |
|---|---|---|
| Không gian địa chỉ | Thường có không gian địa chỉ ảo riêng | Dùng không gian địa chỉ của process chứa nó |
| Code và dữ liệu dùng chung | Process khác không tự động chia sẻ vùng nhớ riêng | Các thread cùng process thường truy cập được heap, global data và mapping chung |
| Stack | Có thể chứa nhiều stack tương ứng với các thread | Mỗi thread có stack riêng theo mô hình OS/runtime |
| Thanh ghi/PC/IP | Không phải một trạng thái luồng đơn nhất | Có trạng thái CPU riêng để tiếp tục thực thi |
| Tài nguyên hệ thống | Quản lý handles, file descriptors và tài nguyên process | Có thể dùng tài nguyên chung của process và có một số trạng thái riêng |
| Chi phí tạo/chuyển | Thường cần thiết lập phạm vi tài nguyên/cô lập rộng hơn | Thường nhẹ hơn process mới, nhưng vẫn có chi phí kernel và bộ nhớ |
| Lỗi/crash | Lỗi nghiêm trọng có thể ảnh hưởng toàn process | Thread lỗi không được cô lập như process riêng; thường có thể làm hỏng hoặc kết thúc process |

Sơ đồ khái niệm:

~~~mermaid
flowchart TD
    P["Process: không gian địa chỉ và tài nguyên chung"]
    P --> T1["OS thread A: PC, registers, stack A"]
    P --> T2["OS thread B: PC, registers, stack B"]
    P --> T3["OS thread C: PC, registers, stack C"]
    P --- H["Heap / global data / shared libraries"]
~~~

Các thread cùng process thường chia sẻ dữ liệu và tài nguyên, nên việc trao đổi dữ liệu có thể nhanh và trực tiếp. Nhưng điều đó cũng có nghĩa một thread có thể làm thay đổi trạng thái mà thread khác đang đọc; cần đồng bộ để tránh race condition.

**Một process có thể chỉ có một thread hoặc có nhiều thread.** Một chương trình cũng có thể tạo nhiều process để đạt cô lập tốt hơn. Không có quy tắc “mỗi chương trình chỉ có một process và một thread”.

## 3. OS thread: luồng được kernel quản lý

### 3.1. OS thread có trạng thái gì?

Để một OS thread có thể tạm dừng rồi tiếp tục, hệ thống cần quản lý trạng thái như:

- **Program counter/instruction pointer (PC/IP):** vị trí lệnh cần tiếp tục.
- **Stack pointer (SP):** vị trí stack của thread.
- **General-purpose registers:** các giá trị trung gian, địa chỉ và toán hạng.
- **Flags và trạng thái kiến trúc:** các bit trạng thái cần bảo toàn.
- **Floating-point/vector state:** trạng thái FPU/SIMD nếu được sử dụng.
- **Kernel stack và thông tin quản lý:** phục vụ system call, interrupt và chuyển ngữ cảnh.
- **Scheduling state:** ready, running, waiting hoặc trạng thái tương ứng.

Kernel scheduler chọn thread nào được cấp CPU. Trên hệ thống nhiều core, nhiều OS thread có thể thực sự chạy đồng thời trên các core khác nhau. Trên một core, nhiều thread luân phiên sử dụng CPU theo lịch chạy.

### 3.2. Thread bị block thì điều gì xảy ra?

Nếu thread gọi thao tác I/O đồng bộ và phải chờ, kernel có thể đưa thread sang trạng thái waiting. CPU được giải phóng cho thread khác. Khi I/O hoàn tất hoặc sự kiện chờ xảy ra, thread có thể được đánh dấu ready và đợi scheduler cấp CPU.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Được thiết lập
    Ready --> Running: Scheduler cấp CPU
    Running --> Ready: Preempt / yield
    Running --> Waiting: Block trên I/O / lock / event
    Waiting --> Ready: Điều kiện chờ hoàn tất
    Running --> Finished: Kết thúc
    Finished --> [*]
~~~

Đây là mô hình khái niệm. Tên trạng thái và chi tiết chuyển đổi tùy OS. Thread ở trạng thái waiting không tiêu thụ CPU để tiếp tục vòng lặp chờ, dù vẫn chiếm một số tài nguyên như stack và thông tin quản lý.

### 3.3. Ưu điểm và chi phí của OS thread

OS thread có lợi thế:

- Kernel có thể lập lịch và preempt thread mà không cần ứng dụng chủ động nhường ở mọi điểm.
- Một thread bị block trong system call thường không bắt buộc block các thread khác cùng process.
- Có thể tận dụng nhiều CPU core để chạy song song.
- OS cung cấp cơ chế ưu tiên, affinity, chờ, đồng bộ và quan sát thread.

Đổi lại, OS thread cần tài nguyên kernel, stack và thao tác quản lý. Tạo quá nhiều thread có thể làm tăng bộ nhớ, scheduler overhead, contention và context switch. Thread cũng không tự làm cho code an toàn đa luồng; dữ liệu dùng chung vẫn cần đồng bộ.

## 4. Đơn vị thực thi do runtime quản lý

### 4.1. Vì sao runtime cần đơn vị nhẹ hơn OS thread?

Một dịch vụ có thể phải quản lý hàng chục nghìn kết nối hoặc công việc logic, nhưng không nhất thiết cần số lượng OS thread tương ứng. Nhiều công việc dành phần lớn thời gian chờ mạng, đĩa hoặc timer. Nếu mỗi công việc chiếm một OS thread trong suốt thời gian chờ, hệ thống có thể phải giữ rất nhiều stack và trạng thái kernel.

Runtime có thể tạo **đơn vị thực thi nhẹ** rồi lập lịch chúng lên một nhóm OS thread. Khi một đơn vị chờ sự kiện theo cơ chế bất đồng bộ, runtime lưu trạng thái cần thiết và dùng OS thread đó chạy một đơn vị khác.

Ví dụ khái niệm:

~~~text
Runtime scheduler:
    worker_thread_1:
        task A → chờ network → task C
    worker_thread_2:
        task B → xử lý CPU → task D

Task A:
    bắt đầu request
    await dữ liệu mạng
    tiếp tục xử lý khi dữ liệu sẵn sàng
~~~

Trong ví dụ, task A không nhất thiết giữ worker thread trong suốt thời gian chờ mạng. Runtime có thể lưu continuation/state của task, cho worker thread thực hiện task khác và đưa task A trở lại hàng chờ khi sự kiện hoàn tất.

### 4.2. Runtime quản lý những gì?

Tùy thiết kế, runtime có thể quản lý:

- Định danh và trạng thái task/coroutine/fiber.
- Stack riêng hoặc trạng thái tiếp tục (continuation) của đơn vị thực thi.
- Hàng đợi ready, waiting và timer.
- Cơ chế đánh thức khi I/O hoặc sự kiện hoàn tất.
- Ánh xạ đơn vị nhẹ lên OS thread.
- Cơ chế đồng bộ, hủy công việc, timeout và xử lý lỗi.
- Theo dõi vòng đời, kết quả và quan hệ giữa các task.

Runtime scheduler thường hoạt động **ở user space**. Nó có thể chuyển task giữa các OS thread theo chính sách riêng, nhưng bản thân OS vẫn lập lịch những worker thread lên CPU.

## 5. Green thread, fiber, coroutine và task

Những tên gọi này có phần giao nhau nhưng nhấn mạnh các khía cạnh khác nhau.

| Loại | Đặc điểm thường gặp | Cách chuyển thực thi |
|---|---|---|
| **Green thread** | Thread nhẹ do runtime quản lý, không nhất thiết tương ứng một kernel thread | Runtime scheduler chuyển giữa các green thread |
| **Fiber** | Đơn vị thực thi user-space có context riêng; thường stackful | Thường chuyển theo cơ chế hợp tác hoặc API của runtime |
| **Coroutine** | Có thể suspend và resume tại điểm xác định; thường lưu trạng thái tiếp tục | Khi gặp điểm suspend/await/yield hoặc theo cơ chế runtime |
| **Task** | Mô tả công việc có trạng thái, kết quả và vòng đời; có thể được thực hiện bởi coroutine hoặc thread | Scheduler quyết định khi nào chạy; task có thể không sở hữu thread riêng |
| **Event/callback** | Hàm xử lý được gọi khi một sự kiện xảy ra | Event loop gọi callback khi event sẵn sàng |

Đây là mô tả **xu hướng**, không phải ranh giới chuẩn hóa. Một runtime có thể gọi coroutine là task, task có thể được thực hiện bằng fiber, và green thread có thể được hiện thực như một coroutine stackful.

### 5.1. Stackful và stackless coroutine

- **Stackful coroutine/fiber:** mỗi đơn vị có stack riêng hoặc một cơ chế stack tương đương. Có thể tạm dừng ở nhiều điểm trong call stack và tiếp tục với trạng thái lời gọi đã lưu.
- **Stackless coroutine:** không giữ một stack gọi hàm độc lập theo cách thông thường; compiler/runtime chuyển trạng thái cần tiếp tục thành một cấu trúc như state machine hoặc continuation. Việc tạm dừng thường xảy ra tại những điểm được xác định.

Stackful có thể giúp chuyển đổi luồng điều khiển linh hoạt hơn nhưng cần bộ nhớ cho stack và chi phí chuyển context. Stackless có thể giảm chi phí stack và phù hợp với nhiều tác vụ bất đồng bộ, nhưng cấu trúc mã và cách xử lý điểm suspend phụ thuộc runtime/compiler.

### 5.2. Coroutine không tự động có nghĩa chạy song song

Một coroutine có thể tạm dừng rồi tiếp tục trên cùng một OS thread. Nhiều coroutine chạy trên một event loop có thể **đồng thời về mặt tiến độ (concurrency)** nhưng không thực sự thực thi song song trên nhiều core.

Muốn chạy song song trên nhiều core, runtime cần sử dụng nhiều worker OS thread hoặc cơ chế thực thi đa nhân khác. Vì vậy:

- **Concurrency:** nhiều công việc có tiến độ đan xen trong một khoảng thời gian.
- **Parallelism:** nhiều công việc thực sự chạy cùng thời điểm trên các đơn vị xử lý khác nhau.

Hai khái niệm liên quan nhưng không đồng nhất.

## 6. Các mô hình ánh xạ giữa runtime thread và OS thread

Một runtime có thể tổ chức ánh xạ theo ba mô hình khái quát:

### 6.1. Mô hình 1:1

Mỗi thread logic của ứng dụng tương ứng một OS thread:

~~~mermaid
flowchart TD
    U1["Application thread A"] --> K1["OS thread A"]
    U2["Application thread B"] --> K2["OS thread B"]
    U3["Application thread C"] --> K3["OS thread C"]
    K1 --> CPU["Kernel scheduler / CPU cores"]
    K2 --> CPU
    K3 --> CPU
~~~

**Ưu điểm:** mô hình đơn giản; OS quản lý scheduling và preemption; thread có thể chạy song song trên nhiều core.

**Chi phí:** mỗi thread có tài nguyên và trạng thái kernel tương ứng; số lượng quá lớn có thể tốn bộ nhớ và tăng áp lực scheduler. Nếu một thread block, thread đó không chạy tiếp nhưng các thread khác vẫn có thể hoạt động.

### 6.2. Mô hình N:1

Nhiều đơn vị thực thi user-space được runtime xếp lên một OS thread:

~~~mermaid
flowchart TD
    U1["Runtime unit A"] --> R["Runtime scheduler"]
    U2["Runtime unit B"] --> R
    U3["Runtime unit C"] --> R
    R --> K["Một OS thread"]
    K --> CPU["CPU"]
~~~

**Ưu điểm:** tạo và chuyển đơn vị nhẹ có thể nhanh; runtime tự kiểm soát lịch chạy; có thể quản lý số lượng công việc logic lớn.

**Giới hạn:** các đơn vị chỉ có thể chạy trên một OS thread tại một thời điểm, nên không tận dụng song song nhiều core trong mô hình đơn giản này. Nếu một thao tác blocking làm OS thread duy nhất bị block, mọi đơn vị runtime trên đó có thể bị đình trệ, trừ khi runtime có cơ chế chuyển sang worker khác.

### 6.3. Mô hình M:N

Nhiều đơn vị runtime được phân phối lên một nhóm OS thread:

~~~mermaid
flowchart TD
    U1["Task A"] --> R["Runtime scheduler"]
    U2["Task B"] --> R
    U3["Task C"] --> R
    U4["Task D"] --> R
    R --> K1["OS worker 1"]
    R --> K2["OS worker 2"]
    R --> K3["OS worker 3"]
    K1 --> CPU["Kernel scheduler / CPU cores"]
    K2 --> CPU
    K3 --> CPU
~~~

Runtime có thể điều phối nhiều đơn vị nhẹ lên một pool OS thread để giảm chi phí quản lý và tận dụng nhiều core. Mô hình này phức tạp hơn vì phải xử lý worker bị block, work stealing, đồng bộ, affinity, thread-local state và việc task có thể tiếp tục trên worker khác.

### 6.4. So sánh ba mô hình

| Tiêu chí | 1:1 | N:1 | M:N |
|---|---|---|---|
| Ai lập lịch đơn vị chính? | Kernel | Runtime | Runtime và kernel ở hai tầng |
| Một đơn vị block OS thread | Chỉ block thread đó | Có thể block toàn bộ đơn vị trên OS thread duy nhất | Có thể làm giảm worker khả dụng; runtime có thể dùng worker khác |
| Chạy song song đa core | Có thể | Không trong mô hình một OS thread | Có thể qua nhiều OS worker |
| Chi phí tạo nhiều đơn vị | Thường cao hơn | Thường thấp hơn | Thường thấp hơn OS thread thuần, nhưng runtime phức tạp |
| Quản lý trạng thái | Kernel và runtime | Chủ yếu runtime | Cả runtime và kernel |
| Thách thức | Nhiều thread và contention | Blocking, thiếu parallelism | Scheduler, đồng bộ, migration và tương tác OS |

Không phải mọi runtime đều công bố rõ mình dùng M:N. Một số runtime dùng pool thread, event loop hoặc mô hình lai. Cần xem **đơn vị nào được kernel nhìn thấy** và **đơn vị nào runtime tự điều phối**.

## 7. Scheduling ở hai tầng

Trong mô hình có runtime scheduler, có thể tồn tại hai bộ lập lịch:

1. **Runtime scheduler** chọn task/coroutine/fiber nào được chạy trên worker thread.
2. **Kernel scheduler** chọn OS thread nào được chạy trên CPU core.

~~~mermaid
flowchart TD
    A["Task / coroutine / fiber"]
    A --> R["Runtime ready queue"]
    R --> W["Worker OS thread"]
    W --> K["Kernel run queue"]
    K --> C["CPU core"]
    C --> K
    K --> W
    W --> R
~~~

Một task ở runtime ready queue chưa chắc được chạy ngay: nó cần worker thread, và worker thread lại cần CPU. Ngược lại, một worker OS thread có thể được kernel cấp CPU nhưng runtime không có task ready, nên worker có thể chờ sự kiện hoặc làm công việc quản lý.

### 7.1. Cooperative scheduling

Với **lập lịch hợp tác (cooperative scheduling)**, đơn vị thực thi chủ động nhường quyền tại các điểm như yield, await hoặc khi chờ một thao tác bất đồng bộ. Runtime chuyển sang đơn vị khác khi đơn vị hiện tại cho phép.

Ưu điểm:

- Chi phí chuyển đổi có thể thấp và dễ kiểm soát.
- Runtime có thể tránh preemption giữa một số đoạn logic nếu hợp đồng yêu cầu.
- Phù hợp với event loop và các tác vụ I/O bất đồng bộ.

Hạn chế:

- Một đoạn mã chạy lâu mà không yield có thể chặn các task khác trên cùng worker.
- Runtime khó cưỡng chế công bằng nếu đơn vị thực thi không hợp tác.
- Cần thiết kế điểm suspend/yield hợp lý.

### 7.2. Preemptive scheduling

Với **lập lịch có thể bị ngắt (preemptive scheduling)**, scheduler có thể tạm dừng đơn vị đang chạy mà không cần nó tự nguyện nhường quyền. OS thread thường được kernel lập lịch theo cơ chế này. Một số runtime cũng hỗ trợ preemption hoặc giới hạn thời gian chạy task.

Preemption tăng khả năng phản hồi khi một đơn vị chạy quá lâu, nhưng cần bảo toàn trạng thái và xử lý đồng bộ cẩn thận. Việc dừng ở thời điểm bất kỳ có thể làm lộ race condition nếu chương trình không được thiết kế thread-safe.

### 7.3. Work stealing và cân bằng tải

Runtime có nhiều worker có thể dùng **work stealing**: worker hết việc lấy task từ hàng đợi của worker khác. Cơ chế này giúp phân phối công việc khi một nhóm task tạo ra nhiều nhánh hoặc tải không đồng đều.

Work stealing có thể cải thiện utilization, nhưng vẫn có chi phí đồng bộ hàng đợi, di chuyển dữ liệu, cache locality và quyết định nơi task tiếp tục chạy. Nó không đảm bảo mọi task được phân bố hoàn hảo.

## 8. Blocking, non-blocking và asynchronous execution

### 8.1. Blocking operation

Một thao tác **blocking** giữ luồng gọi ở trạng thái chờ cho đến khi thao tác hoàn tất hoặc bị hủy. Nếu đó là OS thread, kernel có thể block thread. Nếu là runtime task nhưng task chạy đồng bộ trên worker, worker thread có thể bị giữ lại trong lúc chờ.

~~~text
worker:
    result = read_from_network_blocking()
    process(result)
~~~

Trong thời gian `read_from_network_blocking()` chưa hoàn tất, worker có thể không chạy được task khác. Nếu có nhiều worker và ít request, điều này có thể chấp nhận; nếu số tác vụ chờ lớn, worker pool có thể bị cạn.

### 8.2. Non-blocking và asynchronous operation

Với thao tác **non-blocking**, lời gọi không giữ thread chờ toàn bộ thời gian I/O. Nó có thể trả về ngay trạng thái “chưa sẵn sàng”; ứng dụng/runtime nhận sự kiện khi có thể tiếp tục.

Với mô hình **asynchronous**, chương trình đăng ký thao tác và tiếp tục công việc khác. Khi I/O hoàn tất, runtime đánh thức task hoặc gọi continuation tương ứng.

~~~mermaid
sequenceDiagram
    participant T as Task A
    participant R as Runtime
    participant IO as OS / I/O subsystem
    participant W as Worker thread
    T->>R: Yêu cầu I/O bất đồng bộ
    R->>IO: Đăng ký thao tác
    R->>W: Worker chạy task khác
    IO-->>R: Sự kiện hoàn tất
    R->>R: Đưa Task A vào ready queue
    R->>W: Worker tiếp tục Task A
~~~

Sơ đồ mô tả một mô hình event-driven điển hình. API và cơ chế hoàn tất khác nhau giữa hệ điều hành; một số runtime dùng completion port, readiness notification, callback hoặc cơ chế tương đương.

### 8.3. Async không nhất thiết là parallel

Một event loop đơn thread có thể quản lý hàng nghìn task I/O-bound. Chúng đan xen tiến độ và cùng chờ sự kiện, nhưng chỉ một task chạy trên thread tại một thời điểm. Để tính toán CPU-bound song song, cần đưa công việc lên nhiều worker thread/process hoặc cơ chế parallel phù hợp.

**Asynchronous** nói về cách xử lý thời gian chờ và tiếp tục công việc; **parallel** nói về thực thi đồng thời trên nhiều đơn vị xử lý. Hai khái niệm không đồng nghĩa.

## 9. Stack, heap và trạng thái của đơn vị runtime

### 9.1. OS thread và stack riêng

OS thread thường có stack riêng để lưu khung gọi hàm, biến cục bộ, địa chỉ trả về và dữ liệu phục vụ luồng. Stack được cấp phát theo chính sách OS/runtime; kích thước và cách cấp phát khác nhau giữa nền tảng.

Một thread có stack riêng nhưng vẫn chia sẻ heap và global data với thread khác trong cùng process. Điều này tạo điều kiện giao tiếp nhanh, nhưng cũng yêu cầu đồng bộ.

### 9.2. Runtime task không nhất thiết có stack riêng

Một task có thể:

- Có stack riêng (ví dụ một số fiber/green thread stackful).
- Lưu continuation hoặc state machine thay vì stack độc lập.
- Dùng stack của worker trong thời gian chạy và lưu trạng thái khi suspend.
- Chỉ đại diện một callback nhỏ, không có stack riêng.

Vì vậy, số task có thể lớn hơn số stack OS thread. Nhưng task vẫn cần bộ nhớ để lưu state, closure, dữ liệu đầu vào, kết quả và các đối tượng liên quan.

### 9.3. Thread-local storage và task-local context

**Thread-local storage (TLS)** gắn trạng thái với OS thread. Nếu runtime chuyển một task từ worker thread này sang worker khác, giá trị TLS mà task quan sát có thể thay đổi. Vì vậy TLS không tự động là **task-local state**.

Một số runtime cung cấp **task-local/context-local storage** để trạng thái đi theo task khi nó suspend/resume hoặc chuyển worker. Hai cơ chế này giải quyết phạm vi khác nhau:

| Cơ chế | Gắn với | Ví dụ |
|---|---|---|
| **Global/process-wide** | Toàn process hoặc module | Cấu hình bất biến dùng chung |
| **Thread-local** | OS thread | Buffer hoặc trạng thái riêng của worker |
| **Task-local/context-local** | Task hoặc execution context | Trace ID, request context, thông tin giao dịch |
| **Local variable/continuation state** | Một lần thực thi hoặc frame cụ thể | Giá trị tạm trong coroutine |

Không nên lưu request identity, transaction context hoặc thông tin người dùng vào TLS nếu task có thể chuyển thread, trừ khi runtime bảo đảm worker affinity hoặc có cơ chế truyền context rõ ràng.

## 10. Đồng bộ và chia sẻ dữ liệu giữa các luồng

### 10.1. Vì sao cần synchronization?

Khi nhiều thread truy cập cùng một vùng dữ liệu, kết quả phụ thuộc thứ tự đọc/ghi nếu không có quy tắc đồng bộ. Ví dụ:

~~~text
shared_counter = 0

Thread A: shared_counter = shared_counter + 1
Thread B: shared_counter = shared_counter + 1
~~~

Mỗi phép tăng có thể gồm đọc, tính toán và ghi. Nếu hai thread đọc cùng giá trị cũ trước khi ghi, một lần cập nhật có thể bị mất. Đây là **race condition**.

### 10.2. Công cụ đồng bộ phổ biến

| Cơ chế | Công dụng | Điểm cần lưu ý |
|---|---|---|
| **Mutex/lock** | Bảo vệ critical section, cho một thread vào tại một thời điểm theo hợp đồng lock | Có thể block và gây contention/deadlock |
| **Semaphore** | Giới hạn số đơn vị được truy cập tài nguyên hoặc báo hiệu | Phải quản lý số permit đúng |
| **Condition variable** | Cho thread chờ điều kiện và được đánh thức khi điều kiện thay đổi | Luôn kiểm tra điều kiện trong vòng lặp dưới lock phù hợp |
| **Atomic operation** | Cập nhật hoặc đọc/ghi nguyên tử với memory ordering xác định | Atomic không tự bảo vệ một cấu trúc dữ liệu nhiều trường |
| **Channel/queue** | Truyền thông điệp hoặc công việc giữa các đơn vị | Có thể có backpressure, giới hạn dung lượng và chính sách đóng |
| **Read-write lock** | Cho nhiều reader hoặc một writer theo quy tắc | Có thể gây starvation tùy chính sách |

Đồng bộ không chỉ bảo vệ giá trị mà còn thiết lập quan hệ **happens-before/memory visibility** theo mô hình bộ nhớ. Một thread ghi dữ liệu rồi báo hiệu thread khác cần dùng cơ chế đảm bảo thread nhận thấy dữ liệu đã được công bố đúng cách.

### 10.3. Runtime-managed task cũng có thể có race

Ngay cả khi task chạy trên một OS thread tại một thời điểm, nhiều task vẫn có thể xen kẽ và truy cập chung dữ liệu. Một task có thể bị suspend tại điểm await, trong lúc task khác thay đổi trạng thái dùng chung. Vì thế, “chỉ có một OS thread” không có nghĩa logic luôn không có race.

Ngược lại, một số primitive đồng bộ được thiết kế cho OS thread không phù hợp nếu giữ lock qua điểm suspend của coroutine: task giữ khóa có thể nhường worker, task khác chạy trên cùng worker và chờ khóa, làm cạn worker hoặc deadlock. Cần dùng primitive đồng bộ tương thích với mô hình runtime.

## 11. Hủy, timeout và lỗi của đơn vị thực thi

Một đơn vị thực thi có thể hoàn tất, thất bại hoặc bị yêu cầu dừng:

- **Completion:** công việc kết thúc bình thường và tạo kết quả.
- **Failure:** lỗi được truyền qua exception, error result hoặc trạng thái thất bại.
- **Cancellation:** bên sở hữu yêu cầu công việc dừng theo cơ chế runtime.
- **Timeout:** hết thời hạn chờ, dẫn tới hủy hoặc trả kết quả timeout theo chính sách.

Cancellation thường cần **cooperative cancellation**: task kiểm tra tín hiệu dừng tại các điểm an toàn và giải phóng tài nguyên. Ép dừng một thread ở thời điểm bất kỳ có thể làm dữ liệu dùng chung dở dang, khóa không được nhả hoặc tài nguyên không được cleanup.

~~~text
Task:
    acquire resource
    while còn công việc:
        if cancellation_requested:
            cleanup resource
            return cancelled
        process next item
    cleanup resource
    return success
~~~

Đây là giả mã. Cách truyền cancellation và đảm bảo cleanup tùy runtime. Hủy task cũng không tự động hủy mọi thao tác bên ngoài đã được gửi đi; ví dụ một yêu cầu mạng có thể đã được server xử lý dù client ngừng chờ.

Nếu task cha tạo task con, runtime có thể dùng mô hình **structured concurrency**: phạm vi sở hữu và vòng đời task con được gắn với task cha, giúp chờ hoàn tất hoặc hủy theo nhóm. Không phải runtime nào cũng hỗ trợ mô hình này.

## 12. Chi phí và đánh đổi của các đơn vị thực thi

### 12.1. Chi phí OS thread

OS thread cần tài nguyên kernel, stack, thông tin scheduling và thao tác context switch. Tạo quá nhiều thread có thể:

- Tăng mức sử dụng bộ nhớ do stack và metadata.
- Tăng số thread runnable, làm scheduler phải quản lý nhiều công việc.
- Tăng context switch và cạnh tranh cache/TLB.
- Làm lock contention, memory bandwidth hoặc I/O queue tăng.
- Gây oversubscription khi số worker CPU-bound vượt số core khả dụng.

### 12.2. Chi phí runtime task/coroutine/fiber

Đơn vị nhẹ thường giảm chi phí tạo và chuyển đổi so với OS thread, nhưng vẫn có chi phí:

- Cấp phát và quản lý state/continuation/stack.
- Runtime scheduler, hàng đợi và đồng bộ.
- Đăng ký, nhận và xử lý sự kiện I/O.
- Chuyển task giữa worker và ảnh hưởng locality.
- Debugging, tracing và quan sát stack phức tạp hơn trong một số mô hình.

Một runtime có thể quản lý rất nhiều task nhưng vẫn bị giới hạn bởi CPU, bộ nhớ, file descriptors, socket và các tài nguyên khác. **Số lượng task lớn không tự tạo thêm năng lực xử lý**.

### 12.3. So sánh tổng quát

| Tiêu chí | OS thread | Runtime-managed unit |
|---|---|---|
| Đơn vị kernel nhìn thấy | Có | Có thể không |
| Ai lập lịch trực tiếp | Kernel | Runtime, rồi kernel lập lịch worker |
| Tài nguyên riêng | Kernel state và stack theo OS | Task state, continuation hoặc stack tùy loại |
| Blocking I/O | Có thể block thread | Có thể nhường task nếu dùng API async; blocking call vẫn có thể chiếm worker |
| Parallelism | Nhiều thread có thể chạy trên nhiều core | Cần nhiều worker OS thread hoặc cơ chế song song |
| Số lượng lớn | Có thể tốn tài nguyên | Thường nhẹ hơn nhưng vẫn có giới hạn |
| Quan sát/debug | Công cụ OS nhận diện thread | Có thể cần công cụ runtime để xem task/coroutine |

Không có lựa chọn tốt nhất cho mọi workload. Mô hình phù hợp phụ thuộc tỷ lệ CPU-bound/I/O-bound, yêu cầu latency, thư viện sử dụng, khả năng hỗ trợ async và yêu cầu cô lập.

## 13. Ví dụ thực tế: dịch vụ xử lý nhiều kết nối

Giả sử một dịch vụ nhận nhiều kết nối mạng. Mỗi kết nối có thể gửi request, chờ dữ liệu, xử lý và trả kết quả.

### 13.1. Mô hình thread-per-connection

Mỗi kết nối được gắn với một OS thread. Khi kết nối chờ I/O, thread có thể bị block. Mô hình dễ hình dung và tận dụng được OS scheduling, nhưng nếu số kết nối rất lớn thì số thread và tài nguyên stack có thể tăng đáng kể.

~~~mermaid
flowchart TD
    R1["Connection 1"] --> T1["OS thread 1"]
    R2["Connection 2"] --> T2["OS thread 2"]
    R3["Connection 3"] --> T3["OS thread 3"]
    R4["Connection N"] --> TN["OS thread N"]
    T1 --> CPU["Kernel scheduler / CPU"]
    T2 --> CPU
    T3 --> CPU
    TN --> CPU
~~~

### 13.2. Mô hình event loop và task

Một event loop hoặc runtime scheduler có thể quản lý nhiều connection/task trên một nhóm worker nhỏ hơn. Khi task chờ I/O bất đồng bộ, nó suspend; runtime tiếp tục task khác và đánh thức task cũ khi có sự kiện.

~~~mermaid
flowchart TD
    R["Nhiều kết nối / request"] --> Q["Runtime task queue"]
    Q --> S["Event loop / runtime scheduler"]
    S --> W1["Worker OS thread 1"]
    S --> W2["Worker OS thread 2"]
    S --> W3["Worker OS thread 3"]
    IO["I/O completion"] --> S
    W1 --> CPU["Kernel scheduler / CPU"]
    W2 --> CPU
    W3 --> CPU
~~~

Mô hình này có thể giảm số OS thread cần thiết cho workload I/O-bound. Nhưng một task thực hiện tính toán CPU dài mà không yield có thể chiếm worker và làm chậm task khác; công việc CPU-bound thường cần pool riêng hoặc cơ chế song song.

### 13.3. Không có mô hình nào luôn nhanh hơn

Thread-per-connection có thể phù hợp khi số kết nối vừa phải, code đồng bộ đơn giản và OS thread đủ rẻ trong môi trường triển khai. Event loop có thể phù hợp khi có rất nhiều kết nối chờ I/O và runtime/thư viện hỗ trợ async tốt. Nếu workload chủ yếu tính toán, điều quan trọng là phân phối công việc lên số core phù hợp và tránh contention, bất kể dùng tên gọi task hay thread.

## 14. Đo lường và chẩn đoán

Khi ứng dụng chậm hoặc không đáp ứng, cần xác định bottleneck thuộc OS thread, runtime scheduler, blocking hay công việc CPU.

| Dấu hiệu | Nguyên nhân có thể | Cần quan sát |
|---|---|---|
| Số OS thread tăng rất cao | Thread-per-request, pool không giới hạn, rò rỉ thread | Thread count, stack memory, vòng đời worker |
| CPU thấp nhưng request chờ lâu | I/O, lock, event không được đánh thức hoặc worker pool bị block | I/O latency, waiting state, queue depth |
| CPU cao và throughput không tăng | Oversubscription, contention, busy loop | Run queue, CPU profile, context switch, lock profile |
| Một worker bận, các worker khác rảnh | Phân phối task kém, task dài hoặc affinity | Worker utilization, queue per worker, work stealing |
| Task bị treo sau await | Event không hoàn tất, continuation không được schedule | Async trace, cancellation, event registration |
| Dữ liệu sai khi nhiều task chạy | Race, thiếu synchronization, context không được truyền | Shared state, lock/atomic, task-local context |
| Stack trace khó hiểu | Coroutine/fiber suspend ở nhiều frame hoặc task chuyển worker | Runtime-aware debugger, async trace |

### 14.1. Các chỉ số hữu ích

- **OS thread count:** số thread kernel đang quản lý.
- **Runnable/blocked thread count:** bao nhiêu thread sẵn sàng hoặc đang chờ.
- **Runtime task count:** số task đang chạy, ready, waiting hoặc hoàn tất.
- **Worker utilization:** mức sử dụng từng worker thread.
- **Queue depth và wait time:** số công việc đang chờ và thời gian chờ.
- **Context switches:** số lần chuyển ngữ cảnh ở tầng kernel.
- **Task switches/suspensions:** số lần suspend/resume hoặc chuyển task ở tầng runtime nếu công cụ cung cấp.
- **Throughput và p95/p99 latency:** lượng công việc hoàn tất và độ trễ của request.

Không thể kết luận chỉ từ một chỉ số. Ví dụ, số task lớn có thể bình thường nếu phần lớn đang chờ I/O; nhưng queue ready dài và worker utilization 100% có thể cho thấy runtime thiếu năng lực xử lý.

### 14.2. Câu hỏi chẩn đoán

1. **Đơn vị nào đang bị chờ?** OS thread bị block hay runtime task đang waiting?
2. **Ai đang lập lịch?** Kernel scheduler, event loop hay runtime worker pool?
3. **Worker có bị chiếm bởi thao tác blocking hoặc CPU-bound quá lâu không?**
4. **Dữ liệu dùng chung có gây lock contention hoặc race không?**
5. **Số lượng đơn vị thực thi có phù hợp với CPU, bộ nhớ và workload không?**

## 15. Chọn mô hình thực thi phù hợp

| Loại workload | Hướng tổ chức thường cân nhắc | Lý do |
|---|---|---|
| Tính toán CPU-bound, có thể song song | Nhóm OS worker thread hoặc runtime task trên nhiều worker | Tận dụng nhiều core và kiểm soát mức song song |
| Nhiều thao tác I/O chờ lâu | Event loop, async task hoặc runtime-managed unit | Không cần giữ một OS thread cho toàn bộ thời gian chờ |
| Công việc nền ít, thời gian dài | Một số OS thread chuyên trách hoặc worker pool nhỏ | Dễ cô lập và theo dõi |
| Tác vụ độc lập cần cô lập mạnh | Nhiều process | Không gian địa chỉ và quyền riêng; lỗi được cô lập tốt hơn |
| Công việc nhỏ, ngắn, tạo số lượng lớn | Task/coroutine/fiber nếu runtime phù hợp | Giảm chi phí tạo OS thread cho từng công việc |
| Hệ thống nhúng/RTOS | Task theo mô hình scheduler của RTOS | Có thể cần ưu tiên, deadline và tài nguyên xác định |

Đây là định hướng, không phải công thức chọn số worker. Cần xét cả thư viện có blocking call hay không, mức độ an toàn đa luồng, yêu cầu deadline, khả năng hủy và cách quan sát khi lỗi.

### 15.1. Tránh những lựa chọn gây vấn đề

- Không tạo OS thread mới cho mọi thao tác rất ngắn nếu pool hoặc task phù hợp hơn.
- Không chạy CPU-bound dài trên event loop đơn thread mà không chuyển sang worker phù hợp.
- Không giả định mọi API I/O đều non-blocking chỉ vì được gọi từ coroutine.
- Không giữ mutex qua điểm suspend nếu primitive và mô hình runtime không hỗ trợ.
- Không lưu request context vào TLS khi task có thể tiếp tục trên thread khác.
- Không đặt số worker quá cao hoặc quá thấp mà chưa đo workload.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Task, thread và process là một.” | Process quản lý tài nguyên; OS thread là luồng kernel lập lịch; task là đơn vị công việc tùy OS/runtime. |
| “Mỗi coroutine là một OS thread.” | Coroutine thường là đơn vị có thể suspend/resume, có thể chạy trên một nhóm OS thread. |
| “Async nghĩa là chạy song song.” | Async quản lý thời gian chờ; parallelism cần nhiều đơn vị xử lý thực sự chạy cùng lúc. |
| “Một thread bị block sẽ block toàn process.” | OS thread bị block; các thread khác trong process có thể tiếp tục, trừ khi chúng phụ thuộc vào nó. |
| “Green thread luôn chạy nhanh hơn OS thread.” | Hiệu năng tùy workload, scheduler, blocking, memory và chi phí runtime. |
| “Chỉ có một OS thread thì không thể có race.” | Task có thể xen kẽ tại điểm suspend và cùng truy cập shared state. |
| “TLS là dữ liệu riêng của task.” | TLS gắn với OS thread; task-local context là cơ chế khác. |
| “Nhiều task hơn luôn tăng throughput.” | Task ready có thể tranh chấp worker, CPU, lock và tài nguyên khác. |
| “Runtime scheduler thay thế kernel scheduler.” | Với worker OS thread, cả hai tầng cùng tồn tại và có trách nhiệm khác nhau. |
| “Hủy task có thể dừng an toàn ở bất kỳ lệnh nào.” | Cancellation thường cần hợp tác tại điểm an toàn và cleanup tài nguyên. |

## 17. Tổng hợp: ai quản lý đơn vị nào?

~~~mermaid
flowchart TD
    A["Ứng dụng / runtime"] --> B["Task, coroutine, fiber hoặc green thread"]
    B --> C["Runtime scheduler"]
    C --> D["OS worker thread"]
    D --> E["Kernel scheduler"]
    E --> F["CPU core"]
    F --> G["Thực thi lệnh máy"]
    H["OS process: address space và tài nguyên"] --- D
    H --- C
~~~

Trong mô hình đơn giản 1:1, lớp runtime scheduler có thể không tồn tại: một thread ứng dụng tương ứng một OS thread. Trong mô hình N:1 hoặc M:N, runtime quản lý thêm đơn vị nhẹ và phân phối chúng lên một hay nhiều worker. Một số hệ thống còn kết hợp event loop, callback và thread pool.

Để hiểu đúng runtime của bất kỳ phần mềm nào, hãy xác định **đơn vị logic mà ứng dụng tạo ra**, **đơn vị mà kernel lập lịch**, **cách hai tầng ánh xạ với nhau**, và **điều gì xảy ra khi một đơn vị chờ hoặc bị hủy**. Khi nắm được những ranh giới này, ta có thể giải thích concurrency, parallelism, chi phí thread, blocking, đồng bộ và hiệu năng mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
