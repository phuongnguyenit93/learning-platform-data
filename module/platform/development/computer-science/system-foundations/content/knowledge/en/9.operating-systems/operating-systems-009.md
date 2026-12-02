# Tính đồng thời và khả năng bị ngắt trong hoạt động của nhân

## Vì sao nhân hệ điều hành phải quan tâm đến tính đồng thời?

Nhân hệ điều hành (kernel) điều phối CPU, bộ nhớ, thiết bị và các tiến trình. Nhiều sự kiện có thể xảy ra trong lúc một đoạn mã kernel đang chạy: một CPU khác có thể truy cập cùng dữ liệu; thiết bị có thể phát interrupt; bộ lập lịch có thể chuyển CPU sang luồng khác; hoặc một luồng kernel có thể bị đánh thức bởi sự kiện bất đồng bộ. Vì vậy, kernel phải được thiết kế để xử lý nhiều luồng thực thi có thể xen kẽ hoặc chạy đồng thời trên nhiều CPU.

**Tính đồng thời (concurrency)** là khả năng nhiều hoạt động cùng tiến triển trong một khoảng thời gian. Chúng có thể thay phiên nhau trên một CPU hoặc thực sự chạy song song trên nhiều CPU. **Tính song song (parallelism)** là việc nhiều hoạt động thực thi cùng lúc trên các đơn vị xử lý khác nhau. Một hệ thống đơn nhân vẫn có concurrency nhờ ngắt và chuyển ngữ cảnh; một hệ thống đa nhân có thể có cả concurrency lẫn parallelism.

Tính đồng thời giúp kernel phản hồi thiết bị, phục vụ nhiều tiến trình và tận dụng nhiều lõi. Nó cũng tạo ra các vấn đề khó: dữ liệu có thể bị cập nhật đồng thời, một đoạn mã có thể bị gọi lại trước khi lần chạy trước kết thúc, và một thao tác tưởng như đơn lẻ có thể bị chia cắt bởi interrupt hoặc preemption.

Bài học tập trung vào cách kernel tổ chức các ngữ cảnh thực thi, khi nào một đoạn mã có thể bị ngắt, cách bảo vệ dữ liệu chia sẻ và cách tìm lỗi race condition, deadlock hoặc độ trễ interrupt. Các ví dụ cụ thể dùng thuật ngữ và API Linux để minh họa; chi tiết triển khai có thể thay đổi theo kiến trúc CPU, phiên bản kernel và cấu hình preemption.

## 1. Concurrency, parallelism và các ngữ cảnh thực thi

### Xen kẽ trên một CPU và chạy song song trên nhiều CPU

Trên một CPU, scheduler có thể tạm dừng luồng A để chạy luồng B. Một interrupt cũng có thể tạm dừng luồng đang chạy để xử lý sự kiện thiết bị. Các hoạt động không chạy cùng một thời điểm vật lý nhưng vẫn xen kẽ, nên trạng thái chia sẻ phải được bảo vệ như trong hệ thống đa CPU.

Trên hệ thống đa CPU, CPU 0 và CPU 1 có thể cùng chạy mã kernel. Cả hai có thể truy cập một cấu trúc dữ liệu chung trong RAM. Việc mỗi CPU có thanh ghi và stack riêng không tự bảo vệ dữ liệu dùng chung.

~~~mermaid
sequenceDiagram
    participant C0 as CPU 0
    participant C1 as CPU 1
    participant M as Shared kernel data
    C0->>M: Read counter = 10
    C1->>M: Read counter = 10
    C0->>C0: Compute 10 + 1
    C1->>C1: Compute 10 + 1
    C0->>M: Write counter = 11
    C1->>M: Write counter = 11
    Note over C0,M: Hai lần tăng nhưng giá trị cuối chỉ là 11
~~~

Ví dụ cho thấy hai thao tác tăng có thể làm mất một cập nhật nếu việc đọc, tính toán và ghi không được đồng bộ. Đây là lost update, một dạng race condition.

### Các execution context thường gặp trong kernel

Một đoạn mã kernel có thể chạy trong nhiều ngữ cảnh khác nhau. Ngữ cảnh quyết định mã có được phép ngủ (sleep), chờ tài nguyên hoặc gọi những API nào.

| Ngữ cảnh | Cách bắt đầu | Có thể bị scheduler chuyển sang luồng khác? | Có được sleep? |
|---|---|---|---|
| Process context | System call, kernel thread, workqueue | Có, nếu điểm chạy và cấu hình cho phép | Có thể, nếu không giữ spinlock hoặc ở vùng cấm sleep |
| Hard IRQ context | CPU nhận interrupt phần cứng | Không được block như process context | Không |
| Softirq context | Kernel xử lý công việc deferred dạng softirq | Không được block như process context | Không |
| Threaded IRQ | Handler chạy trong kernel thread | Có | Có, theo quy tắc của thread và lock đang giữ |
| NMI context | Non-maskable interrupt trên kiến trúc hỗ trợ | Bị giới hạn nghiêm ngặt | Không |

Bảng trên mô tả nguyên tắc chung. Một số chi tiết phụ thuộc cấu hình kernel, kiến trúc và loại handler. Điểm quan trọng là không được giả định mọi hàm kernel đều chạy trong process context.

**Process context** có một tiến trình hoặc kernel thread làm ngữ cảnh hiện tại. Mã có thể dùng current để tham chiếu task hiện hành và có thể chờ I/O, mutex hoặc sự kiện nếu đang ở trạng thái cho phép sleep.

**Hard interrupt context** được kích hoạt khi CPU nhận interrupt. Handler cần xử lý nhanh, xác nhận hoặc ghi nhận sự kiện thiết bị, lấy dữ liệu tối thiểu và lên lịch phần việc có thể làm sau. Nó không được chờ một mutex, chờ I/O đồng bộ hoặc gọi hàm có thể ngủ.

NMI có thể ngắt cả một số vùng mà maskable IRQ đã bị disable; vì vậy, local IRQ disable không phải cách bảo vệ dữ liệu trước NMI. Mã chạy trong NMI cần dùng primitive và cấu trúc dữ liệu được thiết kế riêng cho ngữ cảnh này, tránh lấy lock có thể đang bị giữ bởi luồng mà NMI vừa ngắt.

**Softirq context** là một dạng xử lý deferred trong kernel, thường phục vụ các công việc cần thông lượng cao như xử lý mạng. Nó vẫn là ngữ cảnh không được sleep. Khi cần thao tác có thể block, kernel thường chuyển phần việc đó sang workqueue hoặc threaded handler.

**Threaded IRQ** cho phép phần xử lý nặng hơn chạy trong kernel thread có thể được scheduler quản lý. Cấu hình này giúp giảm thời gian ở hard IRQ context, nhưng không có nghĩa có thể bỏ qua đồng bộ hoặc tùy tiện sleep trong mọi callback.

### Interrupt, exception, system call và preemption

Các sự kiện này đều có thể chuyển luồng điều khiển, nhưng nguồn gốc và ý nghĩa khác nhau:

- **Interrupt:** thường là sự kiện bất đồng bộ từ thiết bị hoặc bộ điều khiển interrupt; nó có thể đến giữa lúc CPU thực thi một lệnh.
- **Exception:** sự kiện đồng bộ phát sinh từ lệnh đang thực thi, chẳng hạn page fault, divide error hoặc breakpoint.
- **System call:** tiến trình chủ động yêu cầu dịch vụ kernel thông qua cơ chế chuyển quyền điều khiển do CPU cung cấp.
- **Preemption:** kernel tạm dừng một task có thể chạy tiếp để scheduler chọn task khác, thường nhằm đáp ứng ưu tiên hoặc chia sẻ CPU.

Một system call không đồng nghĩa với một interrupt thiết bị. Một page fault cũng không giống IRQ từ card mạng. Phân biệt nguồn sự kiện giúp chọn đúng quy tắc đồng bộ và cách chẩn đoán.

## 2. Interrupt đi vào kernel và phần việc được trì hoãn

### Đường đi khái quát của một hardware interrupt

Khi thiết bị cần CPU chú ý, nó phát tín hiệu interrupt hoặc thông báo qua cơ chế interrupt controller. CPU hoàn tất hoặc dừng tại ranh giới lệnh phù hợp, lưu trạng thái cần thiết và chuyển tới interrupt vector/entry tương ứng. Kernel xác định handler, xử lý sự kiện rồi khôi phục luồng trước đó hoặc chuyển sang công việc khác theo quy tắc kiến trúc.

Một chuỗi xử lý khái quát:

1. Thiết bị phát interrupt hoặc cập nhật trạng thái trong thanh ghi/buffer.
2. Interrupt controller định tuyến interrupt tới CPU đích theo cấu hình.
3. CPU chuyển sang entry code của kernel và lưu trạng thái cần thiết.
4. Kernel chạy hard IRQ handler để xác nhận nguồn và xử lý phần việc khẩn cấp.
5. Phần việc còn lại được lên lịch cho softirq, threaded IRQ hoặc workqueue.
6. Kernel kết thúc interrupt và tiếp tục luồng đã bị ngắt hoặc chạy task khác.

Chi tiết acknowledge, mask/unmask và thứ tự truy cập thanh ghi phụ thuộc thiết bị, bus và interrupt controller. Driver phải tuân theo tài liệu phần cứng và API kernel, không tự giả định một thứ tự chung cho mọi thiết bị.

~~~mermaid
flowchart TD
    A[Thiết bị phát IRQ] --> B[Interrupt controller định tuyến]
    B --> C[CPU vào interrupt entry]
    C --> D[Hard IRQ handler]
    D --> E{Còn việc nặng hoặc có thể sleep?}
    E -->|Không| F[Hoàn tất IRQ]
    E -->|Có| G[Đánh dấu và lên lịch deferred work]
    G --> H[Softirq, threaded IRQ hoặc workqueue]
    H --> I[Hoàn tất xử lý]
    I --> F
    F --> J[Khôi phục hoặc lập lịch task]
~~~

### Top half và bottom half

Trong cách diễn đạt truyền thống, **top half** là phần xử lý chạy ngay trong hard interrupt handler. Nó cần ngắn, xác nhận sự kiện và làm những việc không thể trì hoãn. **Bottom half** là phần xử lý được hoãn lại để giảm thời gian giữ CPU trong interrupt context.

Linux có nhiều cơ chế deferred work, mỗi cơ chế có ngữ cảnh và giới hạn riêng:

| Cơ chế | Ngữ cảnh | Có được sleep? | Dùng khi nào? |
|---|---|---|---|
| Hard IRQ handler | Hard interrupt | Không | Acknowledge thiết bị, đọc trạng thái, ghi nhận sự kiện, schedule phần còn lại |
| Softirq | Deferred interrupt context | Không | Công việc cần thông lượng cao, ví dụ một số đường xử lý network |
| Tasklet | Cơ chế deferred lịch sử dựa trên softirq | Không | Cơ chế cũ, không nên mặc định là lựa chọn cho driver mới nếu workqueue/threaded IRQ phù hợp hơn |
| Workqueue | Kernel worker thread | Có thể | Công việc có thể block, cần mutex hoặc thao tác chậm |
| Threaded IRQ | Kernel thread gắn với IRQ | Có thể trong thread handler | Thiết bị có thể xử lý phần lớn công việc trong thread |

Trong driver hiện đại, lựa chọn cơ chế phải xét yêu cầu latency, khả năng sleep, khả năng chạy song song và API được kernel phiên bản đó hỗ trợ. Tasklet vẫn tồn tại trong nhiều hệ thống nhưng là cơ chế cũ trong thiết kế mới; workqueue hoặc threaded IRQ thường phù hợp hơn khi cần ngữ cảnh có thể sleep.

### Hard IRQ handler cần làm gì?

Handler thường thực hiện lượng công việc tối thiểu:

- Xác định interrupt có thuộc thiết bị của driver hay không, nhất là khi dùng shared IRQ.
- Đọc trạng thái hoặc nguyên nhân interrupt theo đúng quy trình của thiết bị.
- Acknowledge hoặc mask nguồn interrupt nếu giao thức phần cứng yêu cầu.
- Lấy dữ liệu/descriptor tối thiểu hoặc cập nhật trạng thái an toàn.
- Đánh dấu công việc cần xử lý sau và schedule cơ chế deferred phù hợp.
- Trả kết quả cho kernel để báo đã xử lý hay không xử lý interrupt.

Một handler chạy trong hard IRQ không được gọi hàm có thể ngủ, không chờ mutex, không đợi I/O đồng bộ và không thực hiện công việc kéo dài không cần thiết. Nếu phải chờ thiết bị, cấp phát bộ nhớ có thể block hoặc thực hiện thao tác nặng, hãy thiết kế đường xử lý deferred.

### Edge-triggered và level-triggered interrupt

Với **edge-triggered interrupt**, thiết bị báo sự kiện bằng một cạnh tín hiệu. Nếu handler hoặc phần cứng bỏ lỡ cạnh, sự kiện có thể không tự lặp lại; driver phải xử lý trạng thái pending và cơ chế acknowledge đúng cách.

Với **level-triggered interrupt**, tín hiệu giữ ở trạng thái active cho tới khi nguyên nhân được xử lý hoặc được mask/acknowledge. Nếu handler kết thúc mà nguồn vẫn active, interrupt có thể được phát lại liên tục. Điều này có thể tạo interrupt storm.

Đây là khác biệt ở giao diện phần cứng. Driver cần đọc tài liệu thiết bị, cấu hình trigger type đúng và xử lý nguyên nhân trước khi cho phép interrupt tiếp tục. Không nên sao chép thứ tự thao tác từ một driver khác mà không kiểm tra đặc tính phần cứng.

## 3. Kernel preemption và khả năng bị ngắt

### Preemption là gì?

Preemption cho phép kernel tạm dừng một task đang chạy để scheduler chọn task khác. Trong kernel có preemption, một đoạn mã kernel chạy trong process context có thể bị tạm dừng ở những điểm được phép, rồi tiếp tục sau đó. Điều này cải thiện độ phản hồi nhưng làm tăng số tình huống cần bảo vệ dữ liệu chia sẻ.

Một số cấu hình kernel có mức preemption khác nhau: kernel có thể ít preemptible, preemptible ở nhiều vùng hơn, hoặc dùng mô hình real-time với các thay đổi sâu hơn về locking và interrupt handling. Vì vậy, không nên dựa vào giả định “kernel code luôn chạy đến hết hàm mà không bị ngắt”.

**Preemption khác interrupt.** Preemption là quyết định lập lịch task; hardware interrupt là sự kiện bất đồng bộ từ phần cứng. Một interrupt có thể xảy ra khi task đang chạy và có thể khiến scheduler chọn task khác sau khi xử lý interrupt. Nhưng không phải mọi interrupt đều dẫn đến context switch.

### Các thao tác disable/enable có ý nghĩa khác nhau

Kernel có những cơ chế ngăn một loại gián đoạn trong một vùng ngắn. Chúng không thay thế lẫn nhau:

| Cơ chế | Ngăn điều gì? | Không bảo vệ điều gì? |
|---|---|---|
| Disable preemption | Ngăn scheduler preempt task hiện tại trong vùng tương ứng | Không ngăn CPU khác truy cập dữ liệu; không tự ngăn hard IRQ |
| Disable local IRQ | Ngăn/hoãn một số maskable interrupt trên CPU hiện tại | Không ngăn CPU khác chạy; không khóa dữ liệu chia sẻ trên SMP |
| Disable bottom half | Ngăn hoặc trì hoãn softirq ở CPU hiện tại theo API | Không tự khóa CPU khác và không thay thế lock |
| Spinlock | Tuần tự hóa các bên cùng dùng lock, kể cả trên CPU khác | Không tự chặn mọi interrupt nếu không dùng biến thể phù hợp |

Tên API và chi tiết lồng nhau phụ thuộc kiến trúc/kernel. Về nguyên tắc, disable IRQ chỉ có tác dụng cục bộ trên CPU đang chạy lệnh đó. Nếu CPU 0 disable IRQ rồi sửa biến toàn cục, CPU 1 vẫn có thể truy cập biến ấy cùng lúc.

### Preempt count và vùng không thể sleep

Kernel theo dõi một số trạng thái như preemption disable, interrupt disable và softirq context bằng cơ chế nội bộ (thường được phản ánh qua preempt count hoặc trạng thái tương đương). Khi task ở vùng không được sleep, gọi hàm có thể block có thể gây lỗi “sleeping while atomic”, deadlock hoặc cảnh báo từ kernel.

Không nên dùng disable preemption/IRQ như cách chung để “làm cho code an toàn”. Các vùng này phải ngắn, có mục đích rõ và được ghép cặp đúng. Nếu cần bảo vệ dữ liệu chia sẻ giữa nhiều CPU, dùng primitive đồng bộ phù hợp; nếu cần chờ điều kiện, dùng wait queue/completion trong process context.

### PREEMPT_RT và threaded interrupt

Các kernel có cấu hình PREEMPT_RT chuyển nhiều xử lý interrupt sang thread và thay đổi ngữ nghĩa của một số primitive khóa để giảm latency. Một số spinlock thông thường có thể trở thành lock có khả năng sleep theo mô hình RT, trong khi raw_spinlock vẫn giữ đặc tính không sleep cho các vùng rất thấp cần thiết.

Vì thế, driver cần tuân theo hợp đồng API thay vì dựa vào tên hàm một cách máy móc. Nếu mã phải hỗ trợ cả kernel thường và PREEMPT_RT, hãy đọc tài liệu locking của phiên bản mục tiêu và kiểm thử trên cấu hình tương ứng.

## 4. Race condition, critical section và tính nguyên tử

### Race condition xuất hiện khi kết quả phụ thuộc thứ tự xen kẽ

Race condition xảy ra khi hai hoặc nhiều luồng thực thi truy cập trạng thái chung, ít nhất một bên ghi, và kết quả phụ thuộc vào thứ tự hoặc thời điểm thực hiện. Không phải mọi truy cập đồng thời đều sai: đọc một dữ liệu bất biến có thể an toàn. Rủi ro xuất hiện khi các thao tác không được phối hợp theo một hợp đồng đồng bộ rõ ràng.

Ví dụ bộ đếm:

~~~c
/* Pseudocode: không an toàn nếu nhiều CPU cùng gọi */
counter = counter + 1;
~~~

Một phép tăng ở mức ngôn ngữ thường gồm đọc, tính toán và ghi. Nếu hai CPU cùng đọc giá trị 10 rồi cùng ghi 11, một lần tăng bị mất. Tương tự, mẫu check-then-act có thể sai:

~~~c
if (queue_is_empty(q)) {
    /* Một CPU khác có thể thêm phần tử ngay sau lần kiểm tra. */
    wait_for_item(q);
}
~~~

Nếu không có lock hoặc giao thức wait queue đúng, luồng có thể bỏ lỡ sự kiện giữa bước kiểm tra và bước ngủ. Đây là lost wakeup.

### Critical section

**Critical section** là vùng mã truy cập dữ liệu chia sẻ và cần được bảo vệ để các thao tác quan trọng không xen kẽ theo cách phá vỡ invariant.

Một critical section tốt cần:

- Bảo vệ đúng invariant của dữ liệu, không chỉ một câu lệnh đơn lẻ.
- Có phạm vi nhỏ và thời gian giữ lock ngắn.
- Không thực hiện I/O chậm, cấp phát có thể block hoặc gọi callback không kiểm soát khi đang giữ spinlock.
- Có quy tắc thứ tự lock nhất quán.
- Mọi đường thoát, gồm lỗi và return sớm, đều giải phóng lock đúng cách.

Không phải lúc nào cũng cần lock. Dữ liệu bất biến sau khi publish, dữ liệu riêng theo CPU hoặc một thuật toán atomic/RCU phù hợp có thể giảm tranh chấp. Tuy nhiên, các cách đó cần chứng minh được lifetime, memory ordering và invariant.

### Atomic operation

Atomic operation bảo đảm một thao tác trên đối tượng được quan sát như một đơn vị không bị xé nhỏ bởi các cập nhật cạnh tranh theo ngữ nghĩa API. Ví dụ atomic increment có thể giải quyết lost update cho một bộ đếm đơn giản.

~~~c
/* Ví dụ khái niệm; API thực tế tùy kernel/ngôn ngữ */
atomic_inc(&event_count);
value = atomic_read(&event_count);
~~~

Atomic operation không tự làm cho một chuỗi nhiều bước trở thành nguyên tử. Nếu cần cập nhật hai trường phải nhất quán với nhau, chỉ dùng atomic cho từng trường có thể vẫn tạo ra trạng thái trung gian không hợp lệ. Khi đó cần lock, compare-and-exchange loop được thiết kế đúng, hoặc một giao thức đồng bộ khác.

Atomicity cũng không đồng nghĩa với memory ordering. Một thao tác có thể không bị xé nhỏ nhưng vẫn cần quy định khi nào các lần đọc/ghi khác trở nên nhìn thấy được giữa các CPU.

### Vì sao volatile không thay thế atomic hoặc lock?

volatile trong C chủ yếu giới hạn một số tối ưu hóa đối với truy cập volatile theo quy tắc của compiler. Nó không tự cung cấp mutual exclusion, không biến phép tăng thành atomic, không tạo quan hệ happens-before giữa các CPU và không bảo vệ nhiều trường liên quan với nhau.

Đối với dữ liệu chia sẻ giữa thread trong C, cần dùng atomic của ngôn ngữ hoặc primitive đồng bộ phù hợp. Trong kernel, dùng API locking/atomic và quy ước memory access của kernel; không tự thêm volatile với kỳ vọng giải quyết race condition.

## 5. Các primitive đồng bộ trong kernel

Không có một primitive phù hợp cho mọi ngữ cảnh. Lựa chọn phụ thuộc vào bên nào có thể truy cập dữ liệu: process context, hard IRQ, softirq hay nhiều CPU; đoạn mã có cần sleep không; reader/writer có tỷ lệ thế nào; và cần bảo vệ dữ liệu hay cả lifetime của đối tượng.

| Primitive | Đặc điểm | Ngữ cảnh thường dùng | Lưu ý |
|---|---|---|---|
| Spinlock | Bên thua tiếp tục quay chờ lock | Nhiều CPU, vùng ngắn không sleep | Không giữ lâu; không sleep khi đang giữ |
| Mutex | Chủ sở hữu chờ bằng cách sleep | Process context | Không dùng trong hard IRQ/softirq |
| Read-write semaphore | Nhiều reader hoặc một writer | Process context | Writer có thể phải chờ reader; cân nhắc starvation |
| Atomic operation | Cập nhật nguyên tử trên đối tượng hỗ trợ | Bộ đếm/flag/trạng thái đơn giản | Không bảo vệ invariant nhiều biến |
| Completion | Một bên báo sự kiện, bên kia chờ | Process context chờ kết quả | Handler có thể complete; waiter mới là bên sleep |
| Wait queue | Chờ một điều kiện trở thành đúng | Process context và event-driven kernel code | Điều kiện phải được kiểm tra trong vòng lặp theo API |
| Seqcount/seqlock | Reader đọc snapshot và retry nếu writer cập nhật | Dữ liệu đọc nhiều, ghi ngắn | Reader có thể retry; writer phải được serialize |
| RCU | Reader truy cập dữ liệu trong read-side critical section; writer publish và trì hoãn reclaim | Read-mostly data | Phải quản lý lifetime và grace period |
| Per-CPU data | Mỗi CPU có bản dữ liệu riêng | Bộ đếm/thống kê hoặc trạng thái theo CPU | Cần xử lý khi tổng hợp và khi dữ liệu được truy cập từ CPU khác |

### Spinlock

Spinlock bảo vệ vùng mã ngắn khi không thể sleep. Nếu CPU khác đang giữ lock, CPU hiện tại quay chờ cho tới khi lock được giải phóng. Vì vậy, không giữ spinlock trong lúc chờ thiết bị, gọi sleepable API, copy dữ liệu lớn hoặc thực hiện công việc có thời gian không xác định.

~~~c
struct shared_state {
    spinlock_t lock;
    unsigned long total;
};

static struct shared_state state;

static void init_shared_state(void)
{
    /* Gọi trước khi nhiều CPU/ngữ cảnh truy cập. */
    spin_lock_init(&state.lock);
}

static void increment_total(void)
{
    unsigned long flags;

    /* Process context */
    spin_lock_irqsave(&state.lock, flags);
    state.total++;
    spin_unlock_irqrestore(&state.lock, flags);
}
~~~

Đoạn ví dụ cho thấy process context bảo vệ vùng dùng chung với interrupt handler bằng biến thể irqsave. Trong code thực, lock và dữ liệu cần được khởi tạo đúng vòng đời; không được giả định một ví dụ ngắn thay thế toàn bộ xử lý lỗi hoặc memory lifetime.

### Vì sao có spin_lock_irqsave?

Giả sử process context trên CPU 0 giữ spinlock. Nếu hard IRQ cùng CPU 0 xảy ra và handler cố lấy đúng lock đó, handler sẽ quay chờ. Nhưng process context chỉ tiếp tục sau khi interrupt handler kết thúc. Cả hai chờ nhau mãi: deadlock.

spin_lock_irqsave lưu trạng thái interrupt trước đó và disable local IRQ trong khi lấy/giữ lock. Điều đó ngăn handler trên cùng CPU chen vào vùng critical section. Sau khi unlock, spin_unlock_irqrestore khôi phục trạng thái IRQ đã lưu.

Nếu handler cũng lấy lock trên CPU khác, spinlock vẫn cần để tuần tự hóa truy cập giữa CPU. Disable local IRQ đơn lẻ không đủ cho trường hợp đa CPU.

### Chọn biến thể khóa theo các execution context

| Các bên cùng truy cập | Cách bảo vệ thường gặp trong Linux | Vì sao |
|---|---|---|
| Process context với process context | spin_lock hoặc mutex tùy có được sleep | Chọn spinlock cho vùng ngắn không sleep; mutex cho vùng có thể block |
| Process context với softirq trên cùng CPU | spin_lock_bh ở process context, softirq dùng lock tương ứng | Ngăn softirq cục bộ chen vào lúc process giữ lock; spinlock bảo vệ giữa CPU |
| Process context với hard IRQ | spin_lock_irqsave ở process context; handler dùng spin_lock phù hợp | Ngăn IRQ cục bộ gây deadlock và serialize giữa CPU |
| Hard IRQ với hard IRQ trên các CPU | Spinlock với quy tắc IRQ phù hợp ở mọi bên | Bảo vệ dữ liệu dùng chung giữa CPU |
| Process context chỉ có thể ngủ | mutex hoặc rwsem | Waiter có thể sleep thay vì busy-wait |

Các mẫu trên là hướng dẫn phổ biến, không phải công thức dùng máy móc. Nếu nhiều ngữ cảnh khác nhau cùng truy cập, phải xét tất cả đường gọi, nested interrupt, lock ordering, PREEMPT_RT và hợp đồng của API driver. Không được gọi spin_lock_irqsave bên trong handler rồi mặc định nó giải quyết mọi tình huống; cần biết trạng thái IRQ và lock đã được giữ ở đâu.

spin_lock_bh chỉ vô hiệu hóa bottom-half processing trên CPU hiện tại trong vùng tương ứng; nó không chặn hard IRQ. Nếu cùng dữ liệu còn được truy cập từ hard IRQ, phải dùng thiết kế khóa có xét cả hard IRQ, thường là irqsave ở process context.

### Mutex và read-write semaphore

Mutex phù hợp khi critical section có thể kéo dài hoặc cần chờ tài nguyên. Khi mutex đang được giữ, task khác có thể sleep thay vì quay chờ. Mutex thường có quy tắc ownership: task lấy mutex là task phải nhả nó; không dùng mutex trong hard IRQ hoặc softirq context.

Read-write semaphore phù hợp với dữ liệu có nhiều reader và ít writer trong process context. Nhiều reader có thể đồng thời giữ read lock, trong khi writer cần quyền độc quyền. Chi phí quản lý và khả năng writer phải chờ khiến nó không phải lúc nào cũng nhanh hơn mutex.

### Completion và wait queue

Completion biểu diễn một sự kiện cần được báo hoàn tất. Một task trong process context có thể đợi completion; interrupt handler hoặc worker có thể đánh dấu complete theo API. Nếu cần đợi dữ liệu hoặc điều kiện thay đổi liên tục, wait queue cho phép task ngủ cho tới khi điều kiện được thỏa.

Nguyên tắc quan trọng là **điều kiện là nguồn sự thật**. Task phải kiểm tra điều kiện theo mẫu mà wait queue API yêu cầu; không chỉ đợi một tín hiệu rời rạc rồi giả định dữ liệu luôn còn đó. Điều này tránh lost wakeup và xử lý đúng trường hợp sự kiện xảy ra trước khi task bắt đầu chờ.

### Seqcount và seqlock

Seqcount cho phép reader đọc một snapshot có thể bị writer cập nhật. Reader lấy sequence value trước và sau khi đọc; nếu writer đã bắt đầu hoặc hoàn tất cập nhật trong khoảng đó, reader retry. Writer phải được serialize bằng cơ chế phù hợp.

Seqlock kết hợp sequence counter với khóa writer theo cách triển khai của kernel. Reader không chặn writer nhưng có thể phải đọc lại nhiều lần nếu writer hoạt động thường xuyên. Cơ chế này phù hợp với dữ liệu nhỏ, reader nhiều và chấp nhận snapshot retry; nó không tự bảo vệ lifetime của con trỏ mà reader dereference.

### RCU

Read-Copy-Update (RCU) là cơ chế đồng bộ cho workload đọc nhiều. Writer tạo phiên bản mới, publish con trỏ tới phiên bản mới theo API RCU, rồi chờ grace period trước khi giải phóng bản cũ. Reader trong read-side critical section có thể đọc mà không cần lấy một spinlock thông thường.

RCU không phải “không cần đồng bộ”. Writer vẫn phải serialize các cập nhật nếu nhiều writer có thể chạy đồng thời; reader phải tuân thủ quy tắc RCU; đối tượng cũ chỉ được reclaim sau grace period. Nếu reader cần giữ tham chiếu sau read-side section, cần cơ chế lifetime bổ sung.

### Per-CPU data

Per-CPU data giảm tranh chấp bằng cách mỗi CPU cập nhật bản riêng. Ví dụ, bộ đếm packet có thể được tăng ở CPU xử lý packet rồi tổng hợp định kỳ. Cách này giảm cache-line bouncing nhưng việc đọc tổng cần xử lý cập nhật đồng thời, migration và interrupt context đúng cách.

Per-CPU không tự an toàn nếu cùng một CPU có thể bị re-enter bởi interrupt hoặc softirq và cả hai cập nhật cùng một slot. Cần xem xét preemption/IRQ và API per-CPU phù hợp với ngữ cảnh truy cập.

## 6. Memory ordering và khả năng nhìn thấy dữ liệu giữa CPU

CPU và compiler có thể sắp xếp lại một số thao tác đọc/ghi nếu việc đó vẫn giữ ngữ nghĩa của chương trình đơn luồng. Nhưng với nhiều CPU, thứ tự quan sát có thể khác điều mà người viết mã trực giác mong đợi. Một CPU có thể ghi dữ liệu rồi đặt cờ báo sẵn sàng; CPU khác đọc thấy cờ nhưng chưa quan sát được dữ liệu nếu thiếu cơ chế đồng bộ phù hợp.

### Ví dụ publish dữ liệu và cờ ready

~~~c
/* Pseudocode minh họa vấn đề ordering */
payload = 42;
ready = 1;

/* CPU khác */
if (ready == 1)
    use(payload);
~~~

Nếu không có quy tắc memory ordering, compiler hoặc CPU có thể làm cho thứ tự quan sát giữa hai CPU khác với thứ tự trong mã nguồn. CPU đọc có thể thấy ready trước khi thấy payload mới. Đây không đơn thuần là lost update; đây là vấn đề visibility và ordering.

### Acquire và release

Một cơ chế publish/consume thường dùng quan hệ release/acquire:

- Writer ghi payload, sau đó publish trạng thái bằng thao tác release.
- Reader quan sát trạng thái bằng thao tác acquire; nếu acquire đọc giá trị đã được publish bởi release tương ứng, các thao tác trước release trở nên nhìn thấy theo quan hệ đồng bộ.

Trong kernel, lock/unlock, atomic API và các primitive đồng bộ có quy tắc memory ordering riêng. Dùng đúng API thường dễ kiểm chứng hơn tự đặt barrier rời rạc.

~~~c
/* Pseudocode theo ý tưởng acquire/release */
WRITE_ONCE(payload, 42);
smp_store_release(&ready, 1);

/* CPU khác */
if (smp_load_acquire(&ready))
    value = READ_ONCE(payload);
~~~

Ví dụ chỉ minh họa thứ tự publish. Cần dùng API và kiểu dữ liệu đúng với kernel mục tiêu; READ_ONCE/WRITE_ONCE hạn chế một số tối ưu hóa và truy cập compiler nhưng không tự thay thế acquire/release, lock hoặc quy tắc lifetime.

### Memory barrier

Memory barrier giới hạn việc sắp xếp lại các thao tác bộ nhớ theo một thứ tự xác định. Kernel có các dạng barrier cho compiler/CPU và các API chuyên biệt cho thiết bị. Không nên thêm barrier tùy tiện: barrier phải gắn với một giao thức producer-consumer cụ thể, nếu không rất dễ tạo cảm giác an toàn giả.

| Cơ chế | Mục đích chính | Giới hạn |
|---|---|---|
| Lock/unlock | Mutual exclusion và ordering theo hợp đồng lock | Chỉ bảo vệ bên cùng tuân thủ lock |
| Atomic acquire/release | Publish trạng thái và đồng bộ dữ liệu liên quan | Cần xác định đúng cặp producer/consumer |
| READ_ONCE/WRITE_ONCE | Kiểm soát cách compiler truy cập một biến | Không tự tạo mutual exclusion hoặc full ordering |
| CPU memory barrier | Đặt ràng buộc thứ tự truy cập bộ nhớ | Phải dùng đúng loại barrier và giao thức |
| DMA barrier/API | Đồng bộ thứ tự giữa CPU và thiết bị DMA theo nền tảng | Không thay thế DMA mapping/cache maintenance API |

### CPU và thiết bị DMA

Thiết bị có thể đọc/ghi RAM qua DMA độc lập với CPU. Driver phải dùng DMA API để map/unmap buffer, quản lý cache coherency và tuân thủ thứ tự descriptor/data theo tài liệu thiết bị. Trên một số kiến trúc, CPU và device không tự nhìn thấy cập nhật cache theo cùng cách; chỉ dùng spinlock giữa hai CPU không giải quyết được coherency với thiết bị.

Một ring descriptor thường có giao thức: driver điền dữ liệu, publish descriptor/ownership bit theo barrier phù hợp, rồi thông báo thiết bị; khi nhận completion, driver đọc trạng thái theo thứ tự yêu cầu trước khi sử dụng dữ liệu. Các API DMA và barrier của kernel giúp diễn đạt hợp đồng này. Không tự thay bằng volatile hoặc giả định kiến trúc x86 luôn đại diện cho mọi nền tảng.

## 7. Deadlock, lock ordering và priority inversion

### Deadlock là gì?

Deadlock xảy ra khi một nhóm task không thể tiếp tục vì mỗi task đang chờ tài nguyên do task khác giữ. Một mô hình kinh điển có bốn điều kiện có thể cùng tồn tại:

1. **Mutual exclusion:** tài nguyên chỉ một bên được giữ tại một thời điểm.
2. **Hold and wait:** task giữ một tài nguyên trong khi chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị cưỡng bức thu hồi an toàn.
4. **Circular wait:** tồn tại vòng chờ A giữ lock 1, chờ lock 2; B giữ lock 2, chờ lock 1.

Trong kernel, deadlock có thể xảy ra giữa mutex, spinlock, completion, wait queue, IRQ handler và các callback. Không phải lúc nào cũng có hai thread rõ ràng: một task có thể giữ lock rồi bị interrupt trên cùng CPU; handler lại chờ chính lock đó.

### Ví dụ đảo thứ tự lấy lock

~~~c
/* CPU 0 */
mutex_lock(&lock_a);
mutex_lock(&lock_b);

/* CPU 1 */
mutex_lock(&lock_b);
mutex_lock(&lock_a);
~~~

Nếu CPU 0 lấy được lock_a và CPU 1 lấy được lock_b, cả hai có thể chờ vô hạn. Một quy tắc đơn giản để tránh vòng chờ là định nghĩa thứ tự toàn cục: mọi đường đi phải lấy lock_a trước lock_b.

Quy tắc này phải áp dụng cho mọi đường gọi, kể cả error path, callback và handler. Khi cần nhiều lock, ghi rõ thứ tự trong thiết kế và không thay đổi thứ tự tùy tiện ở một hàm con.

### Những nguyên tắc giảm deadlock

- Không sleep khi đang giữ spinlock hoặc ở hard IRQ/softirq context.
- Tránh gọi hàm ngoài module hoặc callback không kiểm soát khi đang giữ lock.
- Giữ critical section ngắn và chỉ làm công việc cần bảo vệ.
- Xác định lock ordering và tuân thủ nhất quán.
- Không chờ completion hoặc wait queue trong khi giữ lock mà bên đánh thức cần lấy chính lock đó.
- Xem xét đường interrupt/reentrancy khi process context chia sẻ lock với handler.
- Xử lý mọi đường lỗi để lock luôn được nhả đúng cách.

### Priority inversion

Priority inversion xảy ra khi task ưu tiên cao phải chờ lock do task ưu tiên thấp giữ. Nếu task ưu tiên trung bình liên tục chiếm CPU, task thấp có thể không chạy đủ nhanh để nhả lock; task ưu tiên cao vì vậy bị trì hoãn gián tiếp bởi task trung bình.

Một số cơ chế mutex có priority inheritance: khi task ưu tiên cao chờ lock, ưu tiên của owner có thể được nâng tạm thời để nó chạy và nhả lock. Linux có RT-mutex phục vụ các trường hợp cần priority inheritance. Cơ chế này giảm một dạng inversion nhưng không sửa critical section quá dài, deadlock hay thiết kế lock không hợp lý.

### Lockdep và phát hiện lỗi khóa

Linux lockdep theo dõi quan hệ phụ thuộc giữa các lớp lock và có thể cảnh báo khi phát hiện khả năng đảo thứ tự, recursive locking hoặc một số mẫu deadlock. Lockdep không chứng minh chương trình hoàn toàn không deadlock: nó chỉ phát hiện những đường đi và quan hệ đã quan sát được trong quá trình chạy.

Khi xử lý cảnh báo lockdep, đọc toàn bộ stack trace và chuỗi lock acquisition; xác định lock class, thứ tự lấy lock, ngữ cảnh IRQ và các đường gọi lồng nhau. Không tắt cảnh báo chỉ để làm log sạch.

## 8. Ví dụ thực hành: chia sẻ trạng thái giữa process context và interrupt handler

Giả sử driver có bộ đếm số sự kiện nhận từ thiết bị. Hard IRQ handler tăng bộ đếm; một ioctl hoặc sysfs operation trong process context đọc giá trị để hiển thị. Cả hai bên cùng truy cập biến nên cần một hợp đồng đồng bộ.

### Mẫu khóa dùng chung

~~~c
struct device_state {
    spinlock_t lock;
    struct mutex io_lock;
    unsigned long event_count;
};

static void device_state_init(struct device_state *state)
{
    /* Gọi sau khi state được cấp phát và trước khi đăng ký handler. */
    spin_lock_init(&state->lock);
    mutex_init(&state->io_lock);
}

static irqreturn_t device_irq(int irq, void *data)
{
    struct device_state *state = data;

    spin_lock(&state->lock);
    state->event_count++;
    spin_unlock(&state->lock);

    return IRQ_HANDLED;
}

static unsigned long read_event_count(struct device_state *state)
{
    unsigned long flags;
    unsigned long value;

    spin_lock_irqsave(&state->lock, flags);
    value = state->event_count;
    spin_unlock_irqrestore(&state->lock, flags);

    return value;
}
~~~

Trong ví dụ:

- IRQ handler dùng spin_lock vì nó chạy trong hard IRQ context và cần vùng bảo vệ ngắn.
- Process context dùng spin_lock_irqsave để ngăn hard IRQ trên cùng CPU chen vào khi process đang giữ lock.
- Spinlock tuần tự hóa cập nhật/đọc giữa nhiều CPU.
- flags lưu trạng thái IRQ trước đó để khôi phục chính xác bằng spin_unlock_irqrestore.

Đây là ví dụ minh họa mẫu đồng bộ. Trong driver thật, phải khởi tạo lock trong vòng đời device, xác minh handler thực sự dùng cùng lock, xử lý shared IRQ đúng cách và bảo vệ lifetime của device_state cho tới khi IRQ được giải phóng đồng bộ. Không dùng con trỏ state sau khi tài nguyên đã bị giải phóng.

### Chuyển công việc có thể sleep sang threaded IRQ

Nếu sau khi nhận IRQ, driver cần truy cập bus chậm hoặc gọi API có thể sleep, phần việc đó không được thực hiện trong hard IRQ handler. Có thể đăng ký threaded IRQ để primary handler xác định sự kiện và đánh thức thread handler.

~~~c
static irqreturn_t device_irq_top(int irq, void *data)
{
    struct device_state *state = data;

    if (!device_has_pending_event(state))
        return IRQ_NONE;

    acknowledge_or_mask_device_irq(state);
    return IRQ_WAKE_THREAD;
}

static irqreturn_t device_irq_thread(int irq, void *data)
{
    struct device_state *state = data;

    mutex_lock(&state->io_lock);
    read_device_data_and_process(state);
    mutex_unlock(&state->io_lock);

    return IRQ_HANDLED;
}

/* Đăng ký minh họa:
 * request_threaded_irq(irq, device_irq_top, device_irq_thread,
 *                      IRQF_ONESHOT, "example", state);
 */
~~~

Primary handler phải tuân thủ yêu cầu phần cứng và xác nhận interrupt đúng cách. IRQF_ONESHOT có thể giữ nguồn IRQ được mask trong lúc thread handler chạy theo semantics của IRQ subsystem; lựa chọn flag và cách acknowledge phụ thuộc thiết bị. Thread handler chạy trong process context nên có thể dùng mutex nếu các điều kiện khác cho phép.

### Producer-consumer và wait queue

Một driver có thể có IRQ producer ghi nhận dữ liệu vào ring buffer, còn process context consumer đọc dữ liệu. Producer cập nhật trạng thái và đánh thức waiter; consumer ngủ khi buffer rỗng. Cần dùng lock để bảo vệ chỉ số buffer và wait queue để chờ điều kiện.

~~~c
/* Pseudocode rút gọn, không phải driver hoàn chỉnh */
spin_lock_irqsave(&state->lock, flags);
ring_push(&state->ring, event);
spin_unlock_irqrestore(&state->lock, flags);

wake_up_interruptible(&state->readers);

/* Process context */
ret = wait_event_interruptible(state->readers,
                              ring_has_data_or_stopping(state));
if (ret)
    return ret;

spin_lock_irqsave(&state->lock, flags);
if (!ring_empty(&state->ring))
    event = ring_pop(&state->ring);
spin_unlock_irqrestore(&state->lock, flags);
~~~

Trong ví dụ, ring_has_data_or_stopping là helper kiểm tra điều kiện theo cách race-safe, chẳng hạn lấy cùng lock để đọc chỉ số hoặc dùng snapshot lockless đã được thiết kế và chứng minh đúng. Nó không được đọc tùy tiện các trường đang thay đổi. Ví dụ nhấn mạnh điều kiện và dữ liệu được bảo vệ bằng lock. Driver thật phải xử lý buffer đầy, nhiều producer/consumer, tín hiệu dừng, copy_to_user có thể fault/sleep, thứ tự wakeup và việc task kiểm tra lại điều kiện sau khi thức dậy. Không giữ spinlock khi copy_to_user hoặc thực hiện thao tác có thể sleep.

## 9. Độ trễ interrupt, thông lượng và khả năng mở rộng

### Vì sao handler cần ngắn?

Thời gian CPU ở hard IRQ context là thời gian các công việc khác trên CPU phải chờ hoặc bị trì hoãn. Handler kéo dài làm tăng latency cho task, các interrupt khác và đường xử lý thời gian thực. Nếu thiết bị phát interrupt nhanh hơn khả năng xử lý, interrupt có thể dồn hàng hoặc tạo interrupt storm.

Một số nguồn làm tăng latency:

- Handler thực hiện quá nhiều công việc hoặc lặp polling lâu.
- Interrupt bị mask/disable quá lâu.
- Critical section hoặc spinlock bị giữ lâu.
- Nhiều CPU tranh chấp cùng cache line/lock.
- IRQ affinity đặt interrupt lên CPU đang quá tải.
- Softirq backlog hoặc worker queue tăng.
- Thiết bị phát quá nhiều interrupt nhỏ thay vì batching.
- Scheduler và priority configuration không phù hợp với workload.

### Affinity, batching và NAPI

IRQ affinity cho phép định tuyến một interrupt tới một CPU hoặc tập CPU phù hợp. Phân phối IRQ có thể cải thiện locality và giảm tải một CPU, nhưng cấu hình kém có thể làm CPU khác nhàn rỗi trong khi CPU xử lý IRQ bị bão hòa.

Batching gộp nhiều sự kiện hoặc packet vào một lần xử lý để giảm overhead trên mỗi sự kiện. Điều này thường tăng thông lượng nhưng có thể tăng latency chờ đủ batch.

Trong Linux networking, NAPI kết hợp interrupt với polling: thiết bị báo có công việc, driver schedule poll, rồi xử lý một batch packet trong giới hạn budget. Khi backlog được xử lý, cơ chế có thể bật lại interrupt. Cách này giúp giảm interrupt-per-packet dưới tải cao nhưng vẫn cần quản lý budget, queue và latency.

### Lock contention và cache-line bouncing

Trên SMP, một lock hoặc biến toàn cục được nhiều CPU cập nhật có thể khiến cache line di chuyển qua lại giữa các core. Chi phí này làm giảm thông lượng ngay cả khi critical section ngắn. Các hướng giảm tranh chấp gồm:

- Dùng per-CPU counters và tổng hợp theo lô.
- Chia nhỏ lock theo shard hoặc theo queue khi invariant cho phép.
- Giảm công việc bên trong critical section.
- Dùng RCU hoặc seqcount cho workload đọc nhiều phù hợp.
- Tránh false sharing giữa các biến độc lập nằm cùng cache line khi đo đạc cho thấy đó là nút thắt.

Không nên chọn lock-free chỉ vì tên gọi có vẻ nhanh. Thuật toán lock-free cần xử lý ABA, memory reclamation, memory ordering và starvation; một mutex/spinlock đơn giản có thể dễ chứng minh đúng hơn và đủ nhanh.

### Cân bằng latency và throughput

Tối ưu kernel thường là cân bằng:

| Lựa chọn | Có thể cải thiện | Chi phí/đánh đổi |
|---|---|---|
| Deferred work | Giảm thời gian hard IRQ | Tăng độ trễ đến lúc xử lý xong |
| Batching | Tăng throughput, giảm overhead | Có thể tăng thời gian chờ batch |
| Nhiều lock nhỏ | Giảm contention không liên quan | Tăng độ phức tạp và nguy cơ deadlock |
| Per-CPU state | Giảm chia sẻ cache line | Cần tổng hợp và xử lý đồng bộ khi đọc |
| IRQ affinity | Tăng locality, phân bố tải | Cấu hình sai có thể tạo CPU hotspot |
| Critical section ngắn | Giảm thời gian chờ lock | Có thể phải tách giao dịch thành nhiều bước có invariant rõ |

Không tối ưu dựa trên một con số đơn lẻ. Cần đo cả latency phân vị (p50/p95/p99), throughput, CPU utilization, lock contention, IRQ rate và backlog dưới tải đại diện.

## 10. Quan sát và chẩn đoán trên Linux

Các công cụ sau giúp tìm dấu hiệu về interrupt, softirq, preemption, lock contention và race. Tên option hoặc tracer có thể thay đổi theo kernel, quyền truy cập và cấu hình build.

### Kiểm tra interrupt và softirq

~~~bash
cat /proc/interrupts
cat /proc/softirqs
watch -n 1 cat /proc/interrupts
~~~

/proc/interrupts cho thấy số interrupt theo CPU và tên handler; /proc/softirqs cho thấy số lần xử lý từng loại softirq theo CPU. Số đếm tăng nhanh bất thường có thể gợi ý IRQ storm, phân phối affinity không đều hoặc workload dồn vào một CPU. Cần đối chiếu với tải và loại thiết bị trước khi kết luận.

### Xem thread và CPU

~~~bash
ps -eLo pid,tid,cls,rtprio,pri,psr,stat,comm
top -H
mpstat -P ALL 1
~~~

Các lệnh giúp quan sát thread, scheduling class, CPU đang chạy và mức tải từng CPU. Một thread ưu tiên cao bị block trên lock có thể không tiêu thụ CPU nhưng vẫn gây latency cho công việc phụ thuộc.

### Tracer và công cụ chuyên biệt

- **ftrace/tracefs:** ghi nhận scheduler events, IRQ entry/exit, softirq và function tracing khi kernel hỗ trợ.
- **irqsoff/preemptoff tracer:** tìm vùng tắt interrupt hoặc vùng không preemptible kéo dài; tên tracer khả dụng phụ thuộc kernel config.
- **lockstat:** phân tích contention và thời gian chờ lock nếu kernel được build hỗ trợ.
- **lockdep:** phát hiện một số quan hệ khóa nguy hiểm và khả năng deadlock.
- **KCSAN:** phát hiện một số data race bằng instrumentation lấy mẫu; không bảo đảm phát hiện mọi race.
- **perf:** đo CPU cycles, cache misses, scheduling và một số sự kiện phần cứng.
- **ftrace function_graph:** giúp xem call duration và đường gọi trong phạm vi được cấu hình.

Các công cụ instrumentation có overhead. Bật tracing quá rộng trên hệ thống tải cao có thể làm thay đổi timing và tạo dữ liệu rất lớn. Nên bắt đầu từ phạm vi hẹp, lưu timestamp và tái hiện trên môi trường kiểm thử khi có thể.

### Quy trình điều tra race hoặc latency

1. Xác định dữ liệu chia sẻ và mọi ngữ cảnh có thể đọc/ghi: process, hard IRQ, softirq, threaded IRQ, workqueue và CPU khác.
2. Ghi lại invariant cần giữ, không chỉ tên biến. Ví dụ: head/tail của ring buffer phải nhất quán.
3. Vẽ đường gọi và thứ tự lấy lock, bao gồm callback và error path.
4. Kiểm tra vùng nào có thể sleep, vùng nào disable IRQ/preemption và lock nào được dùng.
5. Dùng lockdep/KCSAN/tracing phù hợp để thu thập bằng chứng.
6. Tái hiện dưới tải và nhiều CPU; thay đổi một yếu tố mỗi lần.
7. Sau khi sửa, kiểm tra cả correctness lẫn latency/throughput để chắc rằng giải pháp không tạo bottleneck mới.

### Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần tìm |
|---|---|---|
| Bộ đếm thỉnh thoảng bị thiếu | Lost update hoặc race | KCSAN, đường truy cập không cùng lock/atomic |
| Hệ thống treo khi có tải | Deadlock hoặc lock ordering | Lockdep, stack trace, task blocked trên lock |
| CPU tăng cao trong lúc xử lý IRQ | IRQ storm hoặc handler quá dài | /proc/interrupts, ftrace IRQ entry/exit |
| Một CPU quá tải, CPU khác nhàn | IRQ affinity hoặc queue locality lệch | IRQ count theo CPU, mpstat, queue mapping |
| Độ trễ tăng đột biến | Lock contention, IRQ-off section hoặc backlog | lockstat, irqsoff/preemptoff, softirq counters |
| Lỗi chỉ xuất hiện trên đa nhân | Race hoặc memory ordering | KCSAN, stress test SMP, kiểm tra acquire/release |
| “sleeping while atomic” | Sleepable API được gọi khi giữ spinlock/disable preemption hoặc trong IRQ | Stack trace, lock context, đường gọi sleepable API |
| Lỗi khi rút thiết bị/unload driver | Lifetime race giữa IRQ/workqueue và dữ liệu device | Đồng bộ disable/free IRQ, cancel/flush work, refcount |

## 11. Bài tập tự kiểm tra

1. Giải thích vì sao hệ thống một CPU vẫn có race condition dù không có hai lệnh chạy song song vật lý.
2. Phân biệt process context, hard IRQ, softirq và threaded IRQ theo khả năng sleep.
3. Mô tả một tình huống process context giữ spinlock rồi bị interrupt handler trên cùng CPU cố lấy lock đó. Vì sao cần irqsave?
4. Khi nào mutex phù hợp hơn spinlock? Nêu một ví dụ công việc cần sleep.
5. Giải thích vì sao atomic increment bảo vệ bộ đếm đơn giản nhưng không đủ để cập nhật hai trường có invariant chung.
6. So sánh seqcount và RCU về cách reader quan sát dữ liệu và cách writer thu hồi phiên bản cũ.
7. Vì sao disable local IRQ trên CPU 0 không ngăn CPU 1 truy cập biến toàn cục?
8. Đề xuất cách chuyển thao tác đọc thiết bị có thể sleep ra khỏi hard IRQ handler.
9. Một hệ thống có p99 latency tăng khi tải mạng cao. Hãy chọn ba nguồn dữ liệu Linux để phân biệt IRQ storm, softirq backlog và lock contention.
10. Giải thích vì sao lock-free không mặc nhiên nhanh hơn hoặc đơn giản hơn spinlock.

## Kết luận

Kernel luôn phải xử lý nhiều nguồn thực thi: task, interrupt, softirq, worker và CPU khác. Tính đồng thời có thể xuất hiện ngay cả trên một CPU do các hoạt động xen kẽ; trên SMP, nhiều CPU còn có thể truy cập cùng dữ liệu tại một thời điểm. Vì vậy, mọi cấu trúc dữ liệu chia sẻ cần có invariant và quy tắc đồng bộ rõ ràng.

Interrupt handler phải làm nhanh và không sleep; công việc nặng được chuyển sang softirq, threaded IRQ hoặc workqueue phù hợp. Preemption disable, local IRQ disable và spinlock giải quyết những vấn đề khác nhau. Mutex, atomic, wait queue, completion, seqcount, RCU và per-CPU data cũng có hợp đồng riêng về ngữ cảnh, memory ordering và lifetime.

Khi điều tra lỗi, hãy bắt đầu từ câu hỏi: **những ngữ cảnh nào có thể cùng truy cập dữ liệu này, và điều gì bảo đảm invariant không bị phá vỡ?** Từ đó lần theo lock, interrupt, preemption và thứ tự bộ nhớ. Cách tiếp cận này giúp phân biệt race condition, lost wakeup, deadlock và latency bottleneck, đồng thời tạo ra giải pháp có thể kiểm chứng trên cấu hình kernel thực tế.
