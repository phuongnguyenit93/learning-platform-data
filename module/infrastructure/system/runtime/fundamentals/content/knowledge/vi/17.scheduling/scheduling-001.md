# Đơn vị được lập lịch ở hệ điều hành và trong runtime

Một máy tính có thể có hàng trăm luồng công việc cần xử lý nhưng chỉ có vài CPU logic. Hệ thống phải quyết định **đơn vị nào được chạy trên CPU, vào thời điểm nào và trong bao lâu**. Ở tầng hệ điều hành, đơn vị được lập lịch thường là luồng hệ điều hành (*OS thread*). Ở tầng runtime ứng dụng, đơn vị được điều phối có thể là task, coroutine, fiber hoặc một công việc logic khác. Hai tầng này phối hợp với nhau nhưng không nhất thiết lập lịch cùng một loại đơn vị.

Bài thuộc chương **Lập lịch** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ. Vì vậy, bài tập trung vào mô hình chung: **hệ điều hành lập lịch thực thể thực thi mà kernel quản lý; runtime có thể lập lịch các đơn vị công việc logic lên những thực thể đó**. Tên gọi và chi tiết triển khai khác nhau giữa hệ điều hành, runtime và thư viện.

Sau bài học, bạn có thể:

- Phân biệt process, OS thread, runtime task, fiber và coroutine.
- Xác định tầng nào thực sự chọn đơn vị để chạy trên CPU.
- Giải thích quan hệ giữa OS scheduler và runtime scheduler.
- So sánh mô hình ánh xạ 1:1, M:1 và M:N giữa task/runtime thread với OS thread.
- Hiểu khác biệt giữa lập lịch preemptive và cooperative.
- Giải thích event loop, thread pool, work stealing và tác động của thao tác blocking.
- Nhận diện oversubscription, starvation, affinity, priority và quota CPU.
- Chọn cách quan sát, đo lường và chẩn đoán hiệu năng lập lịch.

## 1. Lập lịch thực thi là gì?

**Lập lịch (scheduling)** là việc quyết định đơn vị công việc hoặc thực thể thực thi nào được sử dụng tài nguyên xử lý, khi nào được chạy và điều kiện nào khiến nó nhường lượt hoặc chờ. Trong phạm vi bài này, trọng tâm là lập lịch CPU và điều phối công việc trong runtime.

Một hệ thống có thể có:

- Nhiều tiến trình đang tồn tại.
- Nhiều luồng trong mỗi tiến trình.
- Nhiều task hoặc coroutine trong runtime.
- Một số CPU logic có thể thực thi tại cùng thời điểm.

Không phải mọi đơn vị đang tồn tại đều đang chạy. Một đơn vị có thể sẵn sàng nhưng chờ CPU, đang chạy, chờ I/O, chờ khóa hoặc đã hoàn tất.

### 1.1. Ba câu hỏi cần tách

Khi nói một công việc được lập lịch, cần hỏi:

1. **Đơn vị nào được chọn?** Process, OS thread, runtime task hay coroutine?
2. **Ai chọn?** Kernel scheduler, runtime scheduler, event loop hay một bộ điều phối khác?
3. **Được chạy trên đâu?** CPU logic, OS thread, worker thread hay một executor cụ thể?

Nếu không tách ba câu hỏi này, rất dễ nhầm rằng mỗi task luôn tương ứng với một OS thread hoặc mỗi process luôn chiếm một CPU riêng.

### 1.2. Lập lịch không tạo thêm năng lực CPU

Lập lịch phân phối thời gian và tài nguyên xử lý sẵn có. Nếu có 20 luồng runnable nhưng máy chỉ có 4 CPU logic, tại một thời điểm thông thường chỉ tối đa khoảng 4 luồng có thể thực thi đồng thời trên các CPU đó. Các luồng còn lại chờ lượt hoặc bị chặn.

Runtime có thể quản lý hàng nghìn task logic trên một nhóm worker nhỏ, nhưng điều đó không biến một CPU thành nhiều CPU. Nó giúp tổ chức công việc và tận dụng thời gian chờ hiệu quả hơn.

## 2. Phân biệt process, OS thread và đơn vị công việc của runtime

Các khái niệm này thường xuất hiện cùng nhau nhưng đại diện cho những vai trò khác nhau.

| Đơn vị | Vai trò | Ai thường quản lý/lập lịch? |
|---|---|---|
| **Process** | Miền tài nguyên, bộ nhớ, định danh và bảo vệ của chương trình đang chạy | Hệ điều hành quản lý vòng đời; trên nhiều OS hiện đại, CPU scheduler chọn thread bên trong process |
| **OS thread** | Luồng thực thi có ngữ cảnh kernel và có thể được kernel lập lịch lên CPU | Kernel scheduler |
| **Runtime task/job** | Đơn vị công việc logic do runtime hoặc ứng dụng quản lý | Runtime scheduler/executor |
| **Fiber** | Đơn vị thực thi nhẹ, thường có stack hoặc trạng thái tiếp tục riêng | Thư viện/runtime điều phối; cách ánh xạ tới OS thread tùy mô hình |
| **Coroutine** | Đơn vị thực thi có thể tạm dừng và tiếp tục từ trạng thái đã lưu | Runtime/event loop/executor, hoặc cơ chế kết hợp |
| **Callback/continuation** | Phần công việc được tiếp tục khi sự kiện hoặc điều kiện xảy ra | Event loop hoặc scheduler gọi tiếp |

Process thường là miền chứa tài nguyên; thread là thực thể thực thi mà kernel có thể điều phối; task/coroutine mô tả công việc ở mức cao hơn. Một runtime có thể dùng task để quyết định công việc nào chạy tiếp, rồi giao công việc đó cho một OS thread.

### 2.1. Ví dụ một dịch vụ

Giả sử một tiến trình dịch vụ nhận yêu cầu từ mạng. Bên trong nó có:

- 8 OS thread làm worker.
- 2.000 task đại diện cho yêu cầu đang xử lý hoặc chờ I/O.
- Một event loop theo dõi socket và sự kiện hoàn tất.

Tại một thời điểm, 8 worker có thể chạy tối đa 8 đoạn mã trên CPU nếu có đủ CPU logic và không bị giới hạn. 2.000 task không đồng nghĩa có 2.000 OS thread. Nhiều task có thể đang chờ dữ liệu mạng mà không giữ một worker thread chạy liên tục.

### 2.2. Một OS thread có thể chạy nhiều task theo thời gian

Runtime có thể chọn task A, chạy nó đến khi hoàn tất hoặc tạm dừng, sau đó dùng cùng OS thread để chạy task B. Khi A được đánh thức bởi sự kiện, runtime có thể xếp A trở lại hàng đợi và tiếp tục trên một worker khác nếu mô hình cho phép.

Vì vậy, **đơn vị được runtime lập lịch không nhất thiết là đơn vị được kernel lập lịch**.

## 3. OS scheduler: kernel chọn luồng nào chạy trên CPU

Trên nhiều hệ điều hành đa nhiệm hiện đại, đơn vị CPU scheduler chọn thường là **OS thread** hoặc thực thể lập lịch tương đương. Kernel duy trì trạng thái runnable, waiting, priority, affinity và các thông tin cần thiết để phân phối CPU.

### 3.1. Những trạng thái thường gặp

| Trạng thái | Ý nghĩa |
|---|---|
| **Running** | Thread đang thực thi trên CPU |
| **Runnable/Ready** | Thread có thể chạy nhưng đang chờ CPU |
| **Blocked/Waiting** | Thread chờ I/O, khóa, sự kiện hoặc điều kiện khác |
| **Suspended** | Thread bị đình chỉ theo cơ chế nền tảng, không được lập lịch bình thường |
| **Terminated** | Thread đã kết thúc và không còn thực thi |

Tên trạng thái và cách biểu diễn cụ thể phụ thuộc OS. Một thread đang blocked không cần CPU trong lúc chờ điều kiện; khi được đánh thức, nó thường trở lại trạng thái có thể chạy.

### 3.2. Hàng đợi runnable

Kernel cần quản lý những thread có thể chạy. Cách tổ chức có thể là một hoặc nhiều hàng đợi, cấu trúc theo CPU, theo mức ưu tiên hoặc theo nhóm tài nguyên. Khi CPU cần chọn công việc tiếp theo, scheduler áp dụng chính sách của hệ thống.

Mô hình khái niệm:

~~~mermaid
flowchart TD
    A["OS threads"] --> B{"Trạng thái"}
    B --> C["Runnable"]
    B --> D["Blocked / Waiting"]
    C --> E["Run queue"]
    E --> F["Kernel scheduler"]
    F --> G["CPU logic 0"]
    F --> H["CPU logic 1"]
    F --> I["CPU logic N"]
    D --> J["I/O / event / lock được đáp ứng"]
    J --> E
~~~

Đây là sơ đồ đơn giản. Kernel thực tế có thể dùng nhiều run queue, cân bằng tải và cơ chế đánh thức phức tạp.

### 3.3. Context switch

Khi CPU chuyển từ thread A sang thread B, kernel lưu trạng thái cần thiết của A và khôi phục trạng thái của B. Việc này gọi là **context switch**.

Context switch có chi phí:

- Lưu/khôi phục thanh ghi và trạng thái thực thi.
- Thay đổi một số thông tin quản lý bộ nhớ hoặc bảo vệ tùy tình huống.
- Ảnh hưởng tới cache CPU và TLB.
- Công việc quản lý của kernel.

Không phải mọi lần chuyển task trong runtime đều là context switch của OS. Nếu runtime chuyển từ task A sang task B trên cùng OS thread, nó có thể chỉ lưu/khôi phục trạng thái task mà không cần kernel chuyển thread.

## 4. Runtime scheduler: chọn task nào được chạy tiếp

Runtime có thể cung cấp scheduler riêng để quản lý task, coroutine, fiber hoặc job. Scheduler này quyết định:

- Task nào được đưa vào hàng đợi runnable.
- Task nào được chạy trên worker tiếp theo.
- Task nào phải chờ sự kiện.
- Khi nào task được tiếp tục sau khi chờ.
- Có bao nhiêu worker hoạt động và cách phân phối công việc.

Runtime scheduler thường không trực tiếp chọn CPU vật lý. Nó giao một task cho OS thread/worker; sau đó kernel scheduler quyết định thread đó được chạy trên CPU nào và khi nào.

### 4.1. Hai tầng lập lịch nối tiếp

~~~mermaid
flowchart TD
    A["Task / coroutine / job"] --> B["Runtime scheduler"]
    B --> C["Worker OS thread 1"]
    B --> D["Worker OS thread 2"]
    B --> E["Worker OS thread N"]
    C --> F["OS scheduler"]
    D --> F
    E --> F
    F --> G["CPU logic"]
~~~

Runtime quyết định **task nào được giao cho worker**; OS quyết định **worker thread nào được cấp CPU**. Một task có thể chờ trong hàng đợi runtime ngay cả khi có CPU rảnh, nếu runtime chưa đưa task đó cho worker. Ngược lại, một worker thread có thể runnable nhưng vẫn chờ kernel cấp CPU.

### 4.2. Scheduler và executor

Một số hệ thống phân biệt:

- **Scheduler:** quyết định công việc nào sẵn sàng hoặc nên chạy tiếp.
- **Executor:** thực thi công việc bằng worker thread, CPU pool hoặc cơ chế khác.

Trong nhiều thư viện, hai vai trò được gộp vào một thành phần. Khi đọc tài liệu, cần hiểu hợp đồng cụ thể thay vì dựa hoàn toàn vào tên gọi.

### 4.3. Runtime có thể không có scheduler riêng

Một chương trình có thể tạo OS thread trực tiếp và để kernel scheduler quản lý toàn bộ việc phân phối CPU. Runtime mỏng hoặc chương trình native đơn giản có thể không cần task scheduler riêng.

Ngược lại, runtime quản lý nhiều task nhẹ có thể có scheduler/executor riêng để tránh tạo một OS thread cho từng đơn vị công việc.

## 5. Mô hình ánh xạ giữa runtime thread và OS thread

Một câu hỏi quan trọng là các đơn vị thực thi do runtime quản lý được ánh xạ tới OS thread như thế nào. Có ba mô hình khái niệm thường dùng.

### 5.1. Mô hình 1:1

Mỗi thread do runtime cung cấp tương ứng với một OS thread.

~~~text
Runtime thread A ──► OS thread A
Runtime thread B ──► OS thread B
Runtime thread C ──► OS thread C
~~~

Đặc điểm:

- Mỗi thread có thể được kernel lập lịch độc lập.
- Nếu một thread bị block trong syscall hoặc I/O đồng bộ, các thread khác vẫn có thể chạy.
- Chi phí tạo, stack và quản lý thường cao hơn đơn vị task nhẹ.
- Tạo quá nhiều thread có thể gây oversubscription và tốn bộ nhớ.

Đây là mô hình phổ biến với nhiều API thread hệ điều hành và runtime sử dụng thread trực tiếp.

### 5.2. Mô hình M:1

Nhiều runtime thread/fiber được multiplex lên một OS thread.

~~~text
Runtime task A ─┐
Runtime task B ─┼──► Một OS thread
Runtime task C ─┘
~~~

Đặc điểm:

- Chuyển giữa các đơn vị nhẹ có thể do runtime thực hiện.
- Không nhất thiết tạo nhiều OS thread.
- Nếu OS thread duy nhất bị block trong thao tác không được runtime chuyển đổi, mọi đơn vị được multiplex trên nó có thể bị đình trệ.
- Không tận dụng nhiều CPU song song qua OS thread duy nhất.

Mô hình này có thể phù hợp với một số runtime cooperative hoặc hệ thống có event loop đơn luồng.

### 5.3. Mô hình M:N

Nhiều task/fiber/coroutine được phân phối lên một nhóm OS thread.

~~~text
Task A ─┐             ┌──► OS thread 1
Task B ─┼── Runtime ──┼──► OS thread 2
Task C ─┤  scheduler  └──► OS thread 3
Task D ─┘
~~~

Đặc điểm:

- Có thể quản lý nhiều đơn vị nhẹ hơn số OS thread.
- Có thể tận dụng nhiều CPU logic thông qua nhóm worker.
- Runtime cần xử lý hàng đợi, đồng bộ và phân phối công việc.
- Blocking không được quản lý có thể chiếm worker và làm giảm năng lực thực thi.
- Task có thể tiếp tục trên worker khác nếu mô hình và hợp đồng cho phép.

Đây là mô hình khái niệm; tên gọi và cách triển khai thực tế có thể khác nhau. Một số hệ thống dùng task thay vì tạo runtime thread riêng cho từng đơn vị.

### 5.4. So sánh nhanh

| Mô hình | Số đơn vị runtime | Số OS thread | Điểm mạnh | Hạn chế chính |
|---|---:|---:|---|---|
| 1:1 | N | N | Kernel quản lý từng thread; blocking một thread không nhất thiết chặn thread khác | Chi phí thread và oversubscription |
| M:1 | N | 1 | Đơn vị nhẹ, chuyển đổi do runtime kiểm soát | Một blocking call có thể chặn cả nhóm; không chạy song song CPU trên nhiều OS thread |
| M:N | N | M, thường M nhỏ hơn N | Tách số task khỏi số worker; có thể tận dụng nhiều CPU | Scheduler phức tạp; cần quản lý blocking và đồng bộ |

## 6. Preemptive và cooperative scheduling

Hai cách điều phối thường được nhắc đến là **preemptive** và **cooperative**.

### 6.1. Preemptive scheduling

Trong lập lịch preemptive, scheduler có thể lấy CPU khỏi một thread đang chạy và chuyển sang thread khác theo timer, ưu tiên hoặc chính sách hệ thống. Thread không cần tự nguyện nhường CPU tại mọi điểm.

Lợi ích:

- Một thread chạy quá lâu không nhất thiết giữ CPU mãi.
- Hệ thống có thể chia thời gian giữa nhiều thread runnable.
- Kernel có thể phản ứng với ưu tiên và tải.

Đánh đổi:

- Thread có thể bị ngắt ở nhiều vị trí khác nhau.
- Cần đồng bộ dữ liệu chia sẻ vì thứ tự xen kẽ khó dự đoán.
- Context switch và timer/scheduling có chi phí.

### 6.2. Cooperative scheduling

Trong lập lịch cooperative, đơn vị thực thi thường phải nhường quyền tại điểm đã định, chẳng hạn yield, await hoặc khi chờ một sự kiện được runtime quản lý.

Lợi ích:

- Runtime có thể chuyển task tại những điểm đã biết.
- Có thể giảm chi phí chuyển đổi so với OS thread.
- Dễ tổ chức nhiều tác vụ chờ I/O trên ít worker.

Rủi ro:

- Một task chạy quá lâu mà không yield có thể làm task khác bị đói.
- Một thao tác blocking không được hỗ trợ có thể giữ worker.
- Lập trình viên cần hiểu điểm nhường quyền và quy tắc reentrancy.

### 6.3. Hai tầng có thể dùng chính sách khác nhau

Một runtime có thể lập lịch task theo kiểu cooperative trên worker pool, trong khi kernel vẫn preempt OS thread của worker. Vì vậy, task có thể chỉ yield tại await, nhưng worker thread vẫn có thể bị kernel lấy CPU để chạy thread khác.

Nói cách khác, **cooperative ở tầng runtime không có nghĩa toàn bộ hệ thống mất preemption**.

## 7. Event loop và lập lịch theo sự kiện

Một event loop thường chạy một vòng lặp nhận sự kiện, chọn callback hoặc continuation tương ứng rồi thực thi chúng. Khi không có công việc, nó có thể chờ hệ điều hành thông báo socket, timer hoặc sự kiện I/O.

~~~mermaid
flowchart TD
    A["Event loop"] --> B["Chờ sự kiện / I/O / timer"]
    B --> C["Sự kiện sẵn sàng hoặc hoàn tất"]
    C --> D["Đưa callback/task vào hàng đợi"]
    D --> E["Chạy callback/task"]
    E --> F{"Còn công việc đồng bộ?"}
    F -- "Có" --> E
    F -- "Không" --> A
~~~

### 7.1. Event loop không phải một OS thread cho mỗi kết nối

Một event loop có thể theo dõi nhiều socket hoặc timer trên một hay vài OS thread. Khi một socket chưa có dữ liệu, event loop không cần giữ một thread riêng bị chặn cho socket đó.

Khi có sự kiện, loop nhận thông báo, đưa callback hoặc task liên quan vào hàng đợi và thực thi khi đến lượt.

### 7.2. Callback dài làm chậm event loop

Nếu một callback chạy CPU lâu mà không nhường quyền, event loop có thể không xử lý kịp các sự kiện khác. Hệ quả gồm:

- Độ trễ xử lý sự kiện tăng.
- Timer bị trễ.
- Socket đã sẵn sàng nhưng callback chưa được chạy.
- Những kết nối khác cùng event loop bị ảnh hưởng.

Một công việc CPU nặng có thể cần chuyển sang worker pool hoặc executor phù hợp để không chiếm event loop quá lâu.

### 7.3. Readiness và completion

Một số API thông báo rằng I/O đã **sẵn sàng** để thực hiện; một số API thông báo thao tác I/O đã **hoàn tất**. Đây là hai mô hình khác nhau:

- Readiness-based: runtime được báo socket có thể đọc/ghi mà không block theo điều kiện hiện tại, rồi thực hiện thao tác.
- Completion-based: runtime nhận kết quả khi thao tác bất đồng bộ đã hoàn thành.

Event loop cần hiểu đúng semantics của API I/O đang dùng. Một sự kiện readiness không đảm bảo toàn bộ dữ liệu yêu cầu đã có; thao tác có thể đọc được ít hơn dự kiến hoặc vẫn cần thử lại.

## 8. Blocking và ảnh hưởng lên worker

Một thread bị block trong thao tác I/O đồng bộ thường không thể thực hiện task khác trong thời gian chờ. Với mô hình 1:1, những thread khác vẫn có thể chạy. Với mô hình M:1, một blocking call trên OS thread duy nhất có thể làm mọi task trên thread đó ngừng tiến triển. Với M:N, blocking có thể chiếm một worker và làm giảm số worker còn lại.

### 8.1. Blocking trong thread pool

Giả sử pool có 4 worker. Nếu cả 4 worker đều bị block chờ một dịch vụ bên ngoài, task mới có thể nằm trong hàng đợi dù CPU còn rảnh.

Đây không nhất thiết là CPU bottleneck; có thể là **worker starvation** do tất cả worker đang chờ.

### 8.2. Cách xử lý

- Dùng API I/O bất đồng bộ khi nền tảng hỗ trợ và phù hợp.
- Tách công việc blocking vào pool riêng.
- Giới hạn số thao tác blocking đồng thời.
- Đặt timeout và hủy hợp tác cho thao tác chờ lâu.
- Theo dõi queue depth, worker busy/blocked và thời gian chờ.
- Tránh gọi blocking API trực tiếp trên event loop.

Không phải mọi I/O bất đồng bộ đều không dùng thread; một số runtime có thể dùng worker nội bộ hoặc thread pool để triển khai. Điều quan trọng là hợp đồng mà ứng dụng nhìn thấy và cách tài nguyên worker được quản lý.

## 9. Thread pool, work queue và work stealing

Thread pool duy trì một số OS thread/worker để xử lý các task được đưa vào hàng đợi. Pool giúp tái sử dụng thread và giới hạn số lượng thực thể chạy.

### 9.1. Hàng đợi công việc

Một mô hình đơn giản:

~~~mermaid
flowchart LR
    A["Task producers"] --> Q["Work queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> R["Result / completion"]
    W2 --> R
    W3 --> R
~~~

Hàng đợi có thể FIFO, ưu tiên, phân vùng hoặc có nhiều hàng đợi cục bộ. Hàng đợi vô hạn có nguy cơ tăng bộ nhớ và latency khi tốc độ nhận việc cao hơn tốc độ xử lý.

### 9.2. Work stealing

Trong mô hình **work stealing**, mỗi worker có thể có hàng đợi task cục bộ. Worker rảnh có thể lấy một số task từ hàng đợi của worker khác thay vì ngồi chờ.

Lợi ích:

- Giảm thời gian worker nhàn rỗi khi tải không đều.
- Phân phối task linh hoạt.
- Có thể giảm tranh chấp trên một hàng đợi toàn cục.

Đánh đổi:

- Cần đồng bộ hàng đợi và xử lý race khi steal.
- Task có thể chạy trên worker khác, ảnh hưởng locality hoặc thread affinity.
- Hành vi thứ tự thực thi không nhất thiết FIFO toàn cục.

### 9.3. Backpressure

Nếu producer liên tục gửi task nhanh hơn worker xử lý, hàng đợi tăng không giới hạn. Backpressure giúp kiểm soát:

- Giới hạn kích thước hàng đợi.
- Làm producer chờ hoặc giảm tốc.
- Từ chối công việc khi quá tải.
- Gộp hoặc loại bỏ công việc không còn cần.
- Điều chỉnh số worker trong giới hạn tài nguyên.

Backpressure là một phần của quản lý tải; chỉ tăng số worker có thể làm tình trạng xấu hơn nếu hệ thống phụ thuộc hoặc CPU đã bão hòa.

## 10. CPU-bound và I/O-bound

Loại workload ảnh hưởng mạnh tới cách chọn số worker và mô hình lập lịch.

### 10.1. CPU-bound

CPU-bound là công việc chủ yếu cần thời gian xử lý CPU: nén dữ liệu, mã hóa, tính toán, xử lý ảnh hoặc phân tích số liệu.

Với workload CPU-bound:

- Tăng số worker vượt quá số CPU khả dụng không nhất thiết tăng throughput.
- Quá nhiều runnable thread có thể làm tăng context switch và tranh chấp cache.
- Cần phân chia công việc thành đơn vị đủ lớn để chi phí lập lịch không lấn át công việc.
- Có thể cần giới hạn mức đồng thời gần năng lực CPU thực tế.

### 10.2. I/O-bound

I/O-bound là công việc thường chờ mạng, đĩa, cơ sở dữ liệu hoặc thiết bị.

Với workload I/O-bound:

- Nhiều task có thể đang chờ cùng lúc.
- Event loop hoặc async task có thể tận dụng thời gian chờ mà không cần một OS thread cho mỗi task.
- Nếu dùng thread pool, số worker và timeout cần phù hợp với độ trễ phụ thuộc.
- Tăng đồng thời quá cao có thể làm dịch vụ bên ngoài quá tải.

### 10.3. Workload hỗn hợp

Một dịch vụ có thể nhận dữ liệu qua mạng, giải mã CPU, gọi cơ sở dữ liệu rồi mã hóa kết quả. Một chiến lược là tách giai đoạn I/O và CPU-bound thành executor hoặc giới hạn đồng thời khác nhau. Tuy nhiên, việc tách thêm hàng đợi cũng có chi phí truyền dữ liệu và đồng bộ; cần đo toàn bộ đường xử lý.

## 11. Priority, fairness và starvation

Scheduler có thể dùng mức ưu tiên hoặc chính sách công bằng để phân phối CPU. Các khái niệm này cần được hiểu trong phạm vi scheduler cụ thể.

### 11.1. Priority

Priority thể hiện mức ưu tiên tương đối mà scheduler có thể dùng khi chọn công việc. Priority cao không đồng nghĩa được chạy ngay hoặc có CPU riêng.

Đặt ưu tiên quá cao cho một thread có thể làm thread khác khó được chạy, nhất là khi workload liên tục runnable.

### 11.2. Fairness

Fairness là mức độ scheduler phân phối cơ hội chạy giữa các đơn vị theo chính sách. Công bằng không nhất thiết nghĩa mỗi thread nhận đúng thời gian CPU bằng nhau; scheduler có thể cân nhắc priority, nhóm tài nguyên, deadline hoặc trọng số.

### 11.3. Starvation

Starvation xảy ra khi một đơn vị liên tục không có đủ cơ hội tiến triển vì tài nguyên bị các đơn vị khác chiếm hoặc chính sách không công bằng với nó.

Ở tầng runtime, task có thể starvation do:

- Hàng đợi ưu tiên thấp không bao giờ được chọn.
- Worker bị task dài chiếm giữ.
- Một task giữ khóa quá lâu.
- Scheduler không có cơ chế công bằng hoặc yield phù hợp.

Giải pháp có thể gồm giới hạn thời gian chạy, aging, quota, phân vùng pool, công bằng hàng đợi hoặc chia task dài thành các phần nhỏ.

## 12. CPU affinity, processor groups và giới hạn tài nguyên

### 12.1. CPU affinity

CPU affinity là cấu hình giới hạn hoặc gợi ý những CPU logic mà thread/process được phép chạy. Nó có thể hữu ích cho workload cần locality hoặc tránh di chuyển giữa các CPU, nhưng cũng có thể làm giảm khả năng cân bằng tải.

Nếu affinity quá hẹp, một thread có thể chờ CPU trong khi CPU khác còn rảnh. Nếu không có lý do đo lường rõ, nên để scheduler tự cân bằng theo chính sách nền tảng.

### 12.2. NUMA locality

Trên máy NUMA, CPU và vùng RAM có thể có khoảng cách truy cập khác nhau. Scheduler và allocator có thể cần phối hợp để thread chạy gần vùng nhớ mà nó thường truy cập.

Di chuyển thread sang node khác có thể làm thay đổi locality. Tuy nhiên, pin thread vào CPU cố định cũng có thể gây mất cân bằng. Cần đo latency bộ nhớ, cache miss và tải theo node.

### 12.3. CPU quota và container

Trong VM/container hoặc nhóm tài nguyên, OS có thể giới hạn lượng CPU mà workload được sử dụng. Một process có nhiều thread runnable vẫn có thể bị throttling khi chạm quota.

Do đó, số CPU logic mà tiến trình nhìn thấy không nhất thiết bằng mức CPU time mà nó được phép tiêu thụ liên tục. Khi chẩn đoán chậm, cần kiểm tra cả:

- CPU utilization.
- Runnable thread count.
- CPU quota/throttling.
- Affinity/cpuset.
- Tải của host và nhóm tài nguyên.

## 13. Chuyển đổi giữa task và thread: những ràng buộc cần nhớ

Khi runtime cho phép task tiếp tục trên worker khác, một số giả định về thread-local state hoặc tài nguyên gắn với thread có thể không còn đúng.

### 13.1. Thread-local storage

Thread-local storage gắn dữ liệu với OS thread. Nếu task chạy trên worker A rồi tiếp tục trên worker B, dữ liệu thread-local không tự đi theo task.

Nếu dữ liệu cần gắn với task, nên dùng task-local context hoặc cơ chế context propagation do runtime hỗ trợ.

### 13.2. Thread affinity

Một số API hoặc tài nguyên yêu cầu thao tác trên cùng thread đã tạo hoặc đăng ký, ví dụ một số UI framework, thư viện native hoặc đối tượng đồng bộ đặc thù.

Task dùng các tài nguyên đó có thể cần được giữ trên worker/thread phù hợp. Không phải mọi task đều có thể migrate tự do.

### 13.3. Khóa và trạng thái đang giữ

Nếu một task tạm dừng khi đang giữ khóa, task khác có thể bị chặn. Một số runtime không cho phép suspend tại mọi điểm hoặc có cơ chế bảo đảm khóa được quản lý đúng. Cần hiểu quy tắc của runtime và thư viện đồng bộ đang dùng.

### 13.4. Continuation và context propagation

Coroutine/task có thể lưu trạng thái tiếp tục để chạy sau khi sự kiện xảy ra. Context như trace ID, security context, transaction context hoặc locale có thể cần được truyền theo task, thay vì phụ thuộc thread-local.

Nếu context bị mất khi chuyển worker, log/tracing có thể sai hoặc kiểm soát quyền không còn đúng như dự kiến.

## 14. Đo lường và chẩn đoán lập lịch

Một chương trình chậm không nhất thiết do CPU yếu. Nó có thể bị chậm vì task nằm trong hàng đợi runtime, worker bị block, OS thread chờ CPU, quota bị throttling hoặc lock contention.

### 14.1. Các chỉ số hữu ích

| Chỉ số | Ý nghĩa | Tầng cần quan sát |
|---|---|---|
| **Runnable thread count** | Số thread có thể chạy nhưng đang chờ CPU | OS |
| **Context switches** | Số lần chuyển ngữ cảnh | OS |
| **CPU utilization** | Mức sử dụng CPU theo thời gian | OS/host/container |
| **Run queue latency** | Thời gian thread chờ được cấp CPU | OS |
| **Task queue depth** | Số task đang chờ runtime worker | Runtime |
| **Task scheduling delay** | Thời gian từ khi task sẵn sàng đến khi bắt đầu chạy | Runtime |
| **Worker utilization** | Tỷ lệ thời gian worker đang làm việc | Runtime/executor |
| **Blocked worker count** | Số worker bị block hoặc chờ | Runtime/OS |
| **Task execution time** | Thời gian thực thi phần công việc | Runtime/application |
| **I/O wait/latency** | Thời gian chờ thao tác bên ngoài | OS/application |

Tên và cách tính chỉ số phụ thuộc công cụ. Cần tách thời gian task chờ runtime khỏi thời gian OS thread chờ CPU.

### 14.2. Các kiểu nghẽn thường gặp

| Triệu chứng | Khả năng | Điều cần kiểm tra |
|---|---|---|
| CPU cao, latency cao | CPU bão hòa hoặc quá nhiều runnable thread | CPU per core, run queue, context switch, task duration |
| CPU thấp, task queue tăng | Worker bị block hoặc số worker quá ít | Blocked worker, I/O, pool saturation |
| CPU thấp, run queue latency cao | Quota, affinity hoặc tranh chấp trên host | Throttling, cpuset, host load |
| Event loop trễ | Callback dài hoặc blocking call trên loop | Event loop lag, callback duration |
| Nhiều thread nhưng throughput thấp | Oversubscription, lock contention hoặc context switching | Thread count, lock profile, scheduler trace |
| Một số task chờ rất lâu | Starvation, priority hoặc queue policy | Queue order, task age, priority |
| Hiệu năng dao động khi task chuyển worker | Locality hoặc thread-affinity issue | Worker migration, cache/NUMA, thread-local state |

### 14.3. Đo riêng thời gian chờ và thời gian chạy

Đối với một task, nên tách:

- Thời gian từ lúc tạo đến lúc được xếp runnable.
- Thời gian chờ trong hàng đợi runtime.
- Thời gian worker bắt đầu thực thi.
- Thời gian thực thi CPU.
- Thời gian chờ I/O/lock.
- Thời gian hoàn tất và công bố kết quả.

Nếu chỉ đo tổng thời gian từ lúc nhận yêu cầu đến lúc trả kết quả, khó biết bottleneck nằm ở scheduler, CPU, I/O hay phụ thuộc bên ngoài.

## 15. Ví dụ: cùng một workload với hai mô hình điều phối

Giả sử dịch vụ nhận 1.000 yêu cầu. Mỗi yêu cầu cần khoảng 2 ms CPU và chờ mạng trung bình 80 ms.

### 15.1. Một thread cho mỗi yêu cầu

Nếu mỗi yêu cầu được gắn với một OS thread:

- Có thể tạo tới hàng trăm hoặc hàng nghìn thread khi tải dồn.
- Nhiều thread ở trạng thái blocked trong lúc chờ mạng.
- Mỗi thread có stack và metadata riêng.
- Kernel quản lý nhiều thực thể lập lịch.

Mô hình này dễ hiểu, nhưng có thể tốn bộ nhớ và chi phí quản lý khi số yêu cầu đồng thời lớn.

### 15.2. Task bất đồng bộ trên worker pool

Nếu mỗi yêu cầu là task/coroutine:

- Task chạy trên worker khi có phần việc CPU.
- Khi chờ mạng bằng API async, task lưu continuation và nhường worker.
- Khi I/O hoàn tất, task được đưa lại vào hàng đợi runnable.
- Một nhóm worker nhỏ hơn số yêu cầu có thể xử lý nhiều task chờ.

Mô hình này giảm số OS thread cần thiết cho các yêu cầu chờ I/O, nhưng cần runtime scheduler, event loop và quy tắc xử lý lỗi/hủy rõ ràng.

### 15.3. Đánh đổi

| Tiêu chí | Thread cho mỗi yêu cầu | Task async trên pool |
|---|---|---|
| Đơn vị kernel | Nhiều OS thread | Một nhóm worker OS thread |
| Đơn vị runtime | Có thể trùng với thread | Task/coroutine độc lập |
| Chi phí khi chờ I/O | Thread bị block | Task có thể nhường worker |
| Độ phức tạp | Mô hình điều khiển tuyến tính hơn | Cần hiểu continuation, cancellation và context |
| Rủi ro chính | Quá nhiều thread, stack và scheduler overhead | Blocking worker, event loop lag, queue growth |

Không có mô hình nào luôn tốt hơn. Nếu workload CPU-bound, task async không làm giảm lượng CPU cần thiết. Nếu thư viện phụ thuộc chỉ có API blocking, mô hình task có thể vẫn cần pool riêng cho các thao tác đó.

## 16. Chọn mô hình lập lịch theo workload

| Nhu cầu | Hướng thiết kế có thể cân nhắc | Điều cần kiểm soát |
|---|---|---|
| Ít luồng, công việc CPU dài | OS thread trực tiếp hoặc worker cố định | Số worker, affinity, CPU quota |
| Nhiều yêu cầu I/O chờ đồng thời | Event loop hoặc task/coroutine async | Blocking call, queue depth, timeout |
| Nhiều tác vụ CPU nhỏ | Thread pool/work stealing | Mức đồng thời, task granularity, contention |
| Công việc cần thread affinity | Thread/executor chuyên dụng | Không migrate task qua worker khác |
| Tải tăng giảm mạnh | Pool co giãn có giới hạn và backpressure | Peak worker, hàng đợi, thời gian scale |
| Công việc có deadline | Scheduler hỗ trợ deadline hoặc ưu tiên phù hợp | Admission control, deadline miss, interference |
| Nhiều workload chung host | Quota, nhóm tài nguyên và giới hạn đồng thời | Fairness giữa nhóm, throttling |

Quyết định cần dựa trên độ trễ mục tiêu, thông lượng, loại workload, giới hạn tài nguyên và hành vi của thư viện phụ thuộc.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “OS scheduler lập lịch mọi coroutine trực tiếp.” | Runtime thường lập lịch coroutine lên worker; kernel lập lịch OS thread. |
| “Mỗi task là một thread.” | Task là đơn vị công việc logic; có thể được chạy trên một trong nhiều worker. |
| “Một process luôn chiếm một CPU.” | Process có thể có nhiều thread hoặc không có thread runnable; CPU được phân phối theo chính sách scheduler. |
| “Cooperative scheduling nghĩa là kernel không preempt.” | Runtime có thể cooperative trong khi kernel vẫn preempt worker thread. |
| “Async nghĩa là không dùng thread.” | Runtime có thể dùng thread pool hoặc OS thread nội bộ để triển khai I/O. |
| “Tăng số worker luôn tăng throughput.” | Khi CPU bão hòa hoặc phụ thuộc bị quá tải, tăng worker có thể làm hiệu năng kém hơn. |
| “CPU thấp chứng minh máy còn dư năng lực.” | Worker có thể bị block, task chờ queue hoặc workload bị quota/affinity giới hạn. |
| “Task có thể chạy trên worker nào cũng được.” | Thread-local, thread-affine API và trạng thái native có thể giới hạn việc migrate. |
| “Work stealing bảo đảm thứ tự FIFO.” | Work stealing tối ưu cân bằng tải; thứ tự thực thi có thể khác hàng đợi toàn cục. |
| “Context switch chỉ xảy ra khi đổi process.” | Kernel có thể chuyển giữa các thread; runtime cũng có thể chuyển task mà không đổi OS thread. |

## 18. Ghi nhớ và áp dụng

Khi phân tích một chương trình có nhiều công việc đồng thời, hãy đặt năm câu hỏi:

1. **Đơn vị nào đang được lập lịch?** Process, OS thread, task, fiber, coroutine hay callback?
2. **Tầng nào quyết định chạy tiếp?** Kernel scheduler, runtime scheduler, event loop hay executor?
3. **Các đơn vị được ánh xạ ra sao?** 1:1, M:1 hay M:N; một task có thể migrate giữa worker không?
4. **Điều gì khiến công việc chờ?** CPU, I/O, khóa, queue, quota, priority hay affinity?
5. **Đang đo thời gian nào?** Queue delay, run queue latency, CPU time, blocking time hay tổng wall-clock latency?

**Hệ điều hành** thường lập lịch OS thread hoặc thực thể kernel tương đương lên CPU. **Runtime** có thể lập lịch task/coroutine/fiber lên một nhóm worker. Hai tầng phối hợp: runtime chọn việc cho worker, kernel chọn worker thread cho CPU. Hiểu rõ ranh giới này giúp giải thích vì sao task có thể chờ dù CPU rảnh, vì sao worker bị block làm hàng đợi tăng và vì sao thêm thread không luôn làm chương trình nhanh hơn.

Trong **RUNTIME_FUNDAMENTALS**, lập lịch là cơ chế tổ chức thời gian thực thi và chia sẻ năng lực xử lý giữa các đơn vị công việc. Các khái niệm process, thread, task, event loop và scheduler có thể xuất hiện trong nhiều hệ thống phần mềm; hiểu chúng theo vai trò và tầng quản lý giúp phân tích hiệu năng mà không phụ thuộc ngôn ngữ lập trình.
