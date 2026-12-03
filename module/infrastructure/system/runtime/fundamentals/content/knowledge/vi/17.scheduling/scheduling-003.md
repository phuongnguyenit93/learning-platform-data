# Lập lịch chiếm quyền và lập lịch hợp tác

Một máy tính có thể có nhiều tiến trình, luồng hoặc tác vụ cùng muốn sử dụng CPU. Bộ lập lịch quyết định đơn vị thực thi nào được chạy, trong bao lâu và khi nào quyền sử dụng CPU được chuyển sang đơn vị khác. Hai cách tổ chức quan trọng là **lập lịch chiếm quyền** (*preemptive scheduling*) và **lập lịch hợp tác** (*cooperative scheduling*).

Với lập lịch chiếm quyền, scheduler có thể tạm dừng đơn vị đang chạy và cấp CPU cho đơn vị khác theo chính sách của hệ thống. Với lập lịch hợp tác, đơn vị đang chạy thường phải chủ động nhường quyền tại một điểm phù hợp. Hai mô hình ảnh hưởng đến độ phản hồi, tính công bằng, chi phí chuyển ngữ cảnh, khả năng cô lập lỗi và cách thiết kế tác vụ.

Bài học thuộc chương **Lập lịch** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Ta xem xét cả lập lịch ở cấp hệ điều hành lẫn scheduler do runtime hoặc host quản lý; không giả định mọi môi trường đều dùng cùng một đơn vị lập lịch hay cùng một thuật toán.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích lập lịch chiếm quyền và lập lịch hợp tác, cùng điều kiện chuyển quyền CPU của mỗi mô hình.
2. Phân biệt scheduler, dispatcher, đơn vị thực thi và trạng thái của đơn vị được lập lịch.
3. Mô tả vai trò của timer interrupt, time slice, yield, blocking và điểm an toàn.
4. So sánh hai mô hình theo độ phản hồi, công bằng, throughput, độ trễ và chi phí chuyển ngữ cảnh.
5. Nhận diện starvation, priority inversion, convoy effect và tác động của tác vụ chặn.
6. Giải thích cách runtime, event loop, worker pool và hệ điều hành phối hợp lập lịch.
7. Chọn mô hình hoặc cách kết hợp phù hợp với loại công việc và yêu cầu hệ thống.
8. Phân tích sơ đồ lịch chạy và đề xuất cách kiểm thử tính công bằng, khả năng tiến triển và độ trễ.

## 1. Vì sao cần lập lịch?

CPU hoặc một lõi CPU chỉ có thể thực thi một luồng lệnh tại một thời điểm. Trong khi đó, một hệ thống thường có nhiều đơn vị công việc cần tiến triển: tiến trình nền, giao diện, xử lý mạng, tác vụ tính toán, bộ ghi log, dịch vụ hệ thống hoặc worker của runtime.

**Lập lịch** (*scheduling*) là quyết định đơn vị thực thi nào được cấp tài nguyên xử lý tiếp theo. Trong bài này, trọng tâm là lập lịch CPU. Một số hệ thống còn lập lịch I/O, GPU, tác vụ phân tán hoặc tài nguyên khác với quy tắc riêng.

### 1.1. Đơn vị nào được lập lịch?

Tùy lớp hệ thống, đơn vị được lập lịch có thể là:

- **Process:** tiến trình do hệ điều hành quản lý.
- **Kernel thread:** luồng thực thi mà kernel có thể chọn để chạy trên CPU.
- **User-level thread / fiber:** đơn vị luồng do runtime hoặc thư viện quản lý.
- **Coroutine / task:** đơn vị công việc có thể tạm dừng và tiếp tục theo cơ chế runtime.
- **Event handler:** callback được event loop chọn để thực thi.
- **Job:** một đơn vị công việc lớn hơn, có thể được chia thành nhiều task hoặc bước.

Không được mặc định một task ứng dụng luôn tương ứng một kernel thread. Một runtime có thể chạy nhiều task trên một thread, phân phối task lên một nhóm worker hoặc kết hợp nhiều mô hình.

### 1.2. Scheduler và dispatcher

Hai vai trò thường được phân biệt:

- **Scheduler:** chọn đơn vị thực thi tiếp theo dựa trên trạng thái và chính sách.
- **Dispatcher:** thực hiện chuyển giao quyền chạy, chẳng hạn khôi phục trạng thái CPU, đổi ngữ cảnh địa chỉ và chuyển điều khiển tới đơn vị được chọn.

Trong một hệ thống nhỏ, hai vai trò có thể nằm trong cùng thành phần. Trong hệ điều hành, phần lựa chọn và phần chuyển ngữ cảnh có thể phân chia qua nhiều lớp.

### 1.3. Mục tiêu của chính sách lập lịch

Một scheduler có thể phải cân bằng nhiều mục tiêu:

| Mục tiêu | Ý nghĩa |
| --- | --- |
| Responsiveness | Công việc tương tác được phản hồi đủ nhanh. |
| Fairness | Các đơn vị đủ điều kiện có cơ hội nhận CPU theo chính sách công bằng. |
| Throughput | Hoàn tất nhiều công việc trong một khoảng thời gian. |
| Latency | Giảm thời gian chờ hoặc thời gian từ yêu cầu tới phản hồi. |
| Predictability | Thời gian chạy và thời điểm đáp ứng có thể dự đoán. |
| Utilization | Hạn chế để CPU nhàn rỗi khi vẫn có việc sẵn sàng. |
| Isolation | Một tác vụ không chiếm CPU vô hạn và làm đình trệ phần còn lại. |
| Energy efficiency | Giảm chuyển trạng thái, thức dậy và tiêu thụ năng lượng không cần thiết. |

Không có một thuật toán luôn tối ưu tất cả mục tiêu. Hệ thống tương tác, batch, server và real-time có ưu tiên khác nhau.

## 2. Lập lịch chiếm quyền là gì?

**Lập lịch chiếm quyền** (*preemptive scheduling*) cho phép scheduler tạm dừng đơn vị đang chạy và cấp CPU cho đơn vị khác trước khi đơn vị hiện tại tự nguyện kết thúc hoặc nhường quyền.

Trong hệ điều hành phổ biến, việc chiếm quyền có thể được kích hoạt bởi timer interrupt, sự kiện đánh thức tác vụ có ưu tiên cao hơn, thay đổi trạng thái hoặc một điều kiện lập lịch khác. Runtime cũng có thể hỗ trợ preemption ở cấp task bằng timer, safe point hoặc cơ chế riêng.

### 2.1. Time slice và timer interrupt

Một số scheduler cấp cho đơn vị chạy một khoảng thời gian gọi là **time slice** hoặc **quantum**. Khi hết quantum, hệ thống có thể đánh giá lại lựa chọn và chuyển CPU sang đơn vị khác.

```mermaid
sequenceDiagram
    participant CPU as CPU
    participant A as Đơn vị A
    participant S as Scheduler
    participant B as Đơn vị B
    S->>CPU: Chọn A
    CPU->>A: A bắt đầu chạy
    Note over A: A sử dụng CPU
    CPU-->>S: Timer / sự kiện lập lịch
    S->>A: Tạm dừng và lưu trạng thái
    S->>CPU: Chọn B
    CPU->>B: B tiếp tục chạy
```

Sơ đồ minh họa một lần preemption. Timer interrupt không nhất thiết xảy ra đúng bằng một quantum tuyệt đối; thời điểm chuyển ngữ cảnh phụ thuộc timer, độ phân giải, trạng thái kernel, ưu tiên và chính sách hệ thống.

### 2.2. Đặc điểm

- Đơn vị chạy không cần tự nguyện nhường CPU mới có thể bị tạm dừng.
- Scheduler có thể phản ứng với tác vụ mới sẵn sàng hoặc ưu tiên cao hơn.
- Một đơn vị CPU-bound có thể bị ngắt để đơn vị khác tiến triển.
- Hệ thống có thể áp dụng time slice, priority, deadline hoặc chính sách khác.
- Việc tạm dừng thường cần lưu trạng thái để tiếp tục sau.

### 2.3. Lợi ích

**Độ phản hồi:** tác vụ tương tác hoặc có ưu tiên cao có thể được cấp CPU dù một tác vụ khác đang chạy lâu.

**Cách ly thời gian CPU:** một tác vụ không thể tự giữ CPU vô hạn chỉ bằng cách không gọi yield, nếu lớp lập lịch có khả năng preempt nó.

**Phù hợp tải hỗn hợp:** hệ thống có thể chạy đồng thời công việc tính toán, I/O và tương tác mà không buộc mọi thành phần tự thiết kế điểm nhường.

**Hỗ trợ ưu tiên và deadline:** scheduler có thể chuyển CPU sang đơn vị có ưu tiên cao hơn hoặc deadline gần hơn theo chính sách.

### 2.4. Chi phí và hạn chế

- **Context switch:** lưu/khôi phục trạng thái và chuyển điều khiển có chi phí.
- **Cache disruption:** chuyển giữa các đơn vị có thể làm giảm tính cục bộ của cache.
- **Đồng bộ phức tạp:** một tác vụ có thể bị tạm dừng giữa lúc cập nhật trạng thái dùng chung.
- **Timing khó dự đoán:** thời điểm bị preempt có thể phụ thuộc tải và sự kiện hệ thống.
- **Priority inversion:** tác vụ ưu tiên cao có thể chờ tài nguyên do tác vụ ưu tiên thấp giữ.
- **Không bảo đảm thời hạn tuyệt đối:** preemption giúp phản ứng, nhưng không tự tạo bảo đảm real-time nếu thiếu phân tích và chính sách phù hợp.

Preemption ở cấp kernel thread cũng không có nghĩa mọi đoạn mã ứng dụng có thể bị dừng tại mọi bytecode hoặc mọi lệnh một cách an toàn đối với trạng thái logic. Hệ thống vẫn dựa vào quy tắc đồng bộ, trạng thái CPU và các cơ chế an toàn của runtime.

## 3. Lập lịch hợp tác là gì?

**Lập lịch hợp tác** (*cooperative scheduling*) là mô hình trong đó đơn vị đang chạy thường giữ quyền CPU cho tới khi chủ động nhường quyền, hoàn tất, chờ một sự kiện hoặc đi tới điểm chuyển giao được runtime quy định.

Các cách nhường quyền thường gặp:
- Gọi thao tác yield hoặc tương đương.
- Chờ một tác vụ bất đồng bộ hoàn tất.
- Chờ I/O theo mô hình không chặn.
- Hoàn tất một callback hoặc một bước xử lý.
- Đi tới điểm scheduler kiểm soát và chọn đơn vị tiếp theo.

### 3.1. Yield chủ động

Một tác vụ có thể xử lý một phần công việc rồi nhường cho tác vụ khác:

```text
task A:
    xử lý một phần dữ liệu
    yield()
    tiếp tục phần còn lại khi được lập lịch lại
```

Yield là lời đề nghị hoặc thao tác chuyển giao theo hợp đồng của runtime. Việc gọi yield không nhất thiết bảo đảm tác vụ khác cụ thể nào sẽ chạy ngay; scheduler quyết định đơn vị tiếp theo.

### 3.2. Luồng điều khiển của scheduler hợp tác

```mermaid
flowchart TD
    A["Scheduler chọn task A"] --> B["Task A chạy"]
    B --> C{"A có yield, block hoặc hoàn tất?"}
    C -->|Chưa| B
    C -->|Có| D["Scheduler lấy lại quyền điều phối"]
    D --> E{"Còn task sẵn sàng?"}
    E -->|Có| F["Chọn task tiếp theo"]
    E -->|Không| G["Chờ sự kiện / I/O / timer"]
    F --> B
```

Trong mô hình hợp tác đơn giản, nếu task A không yield, không block và không kết thúc, các task khác có thể không được chạy trên cùng scheduler thread.

### 3.3. Lợi ích

- **Chuyển giao có điểm rõ:** tác vụ chọn thời điểm hợp lý để nhường quyền.
- **Ít chuyển ngữ cảnh hơn trong một số workload:** runtime có thể giữ việc điều phối trong cùng thread và chuyển task ở ranh giới đã định.
- **Dễ tổ chức trạng thái tác vụ:** mỗi task có thể tạm dừng tại điểm chờ I/O hoặc chờ kết quả.
- **Giảm một số race ở cùng event loop:** nếu callback không chạy đồng thời trên cùng loop thread, một đoạn xử lý không yield có thể chạy tới hết mà không bị task khác xen vào trên thread đó.
- **Có thể nhẹ hơn native thread:** nhiều task có thể dùng một số ít worker thread nếu runtime hỗ trợ.

### 3.4. Hạn chế và rủi ro

- **Task không hợp tác có thể chặn tất cả:** vòng lặp CPU-bound hoặc thao tác blocking dài làm các task khác chờ.
- **Công bằng phụ thuộc tác vụ:** scheduler khó lấy lại quyền nếu task không tới điểm yield hoặc block.
- **Điểm yield cần thiết kế:** yield quá ít làm giảm responsiveness; yield quá nhiều làm tăng chi phí điều phối.
- **Blocking call nguy hiểm:** một lời gọi I/O đồng bộ có thể giữ thread event loop trong thời gian dài.
- **Lỗi một task ảnh hưởng phạm vi rộng:** task bị treo trên event loop có thể làm nhiều callback khác đình trệ.
- **Không tự an toàn với nhiều worker:** nếu cooperative task chạy trên nhiều thread, dữ liệu dùng chung vẫn cần đồng bộ.

## 4. So sánh trực tiếp hai mô hình

| Tiêu chí | Chiếm quyền (preemptive) | Hợp tác (cooperative) |
| --- | --- | --- |
| Ai khởi tạo việc nhường CPU? | Scheduler/hệ thống có thể tạm dừng đơn vị đang chạy. | Đơn vị chạy chủ động yield, block hoặc hoàn tất theo hợp đồng. |
| Task CPU-bound không yield | Vẫn có thể bị preempt ở lớp có khả năng chiếm quyền. | Có thể làm các task khác trên cùng scheduler thread bị đói. |
| Điểm chuyển giao | Có thể phát sinh từ timer, interrupt hoặc sự kiện lập lịch. | Thường ở điểm yield, chờ hoặc kết thúc. |
| Độ phản hồi | Có thể tốt hơn khi chính sách và ưu tiên phù hợp. | Phụ thuộc task nhường quyền đúng lúc. |
| Chi phí | Có thể có nhiều context switch và chi phí đồng bộ. | Có thể giảm chi phí ở runtime nhẹ, nhưng vẫn có chi phí chuyển task. |
| Tính dễ dự đoán | Bị ảnh hưởng bởi preemption và tải hệ thống. | Điểm yield rõ hơn nhưng task không nhường có thể gây đình trệ. |
| Đồng bộ | Cần bảo vệ trạng thái có thể bị xen kẽ tại nhiều điểm. | Có thể đơn giản hơn trong một event loop đơn luồng; vẫn cần đồng bộ khi chia sẻ qua thread/worker. |
| Cách ly tác vụ | Scheduler có thể lấy lại CPU từ task chiếm lâu. | Task cần tuân thủ quy tắc hợp tác. |
| Trường hợp thường gặp | Kernel thread đa nhiệm, scheduler có preemption. | Event loop, cooperative fiber/task scheduler, hệ thống nhúng đơn giản. |

Hai mô hình không phải hai loại hệ thống hoàn toàn tách biệt. Một runtime có thể dùng cooperative task trên các worker thread do hệ điều hành lập lịch preemptive quản lý.

## 5. Context switch và chi phí chuyển quyền

**Context switch** là quá trình chuyển CPU từ một đơn vị thực thi sang đơn vị khác. Trạng thái cần thiết của đơn vị cũ được lưu và trạng thái của đơn vị mới được khôi phục.

Tùy cấp độ chuyển đổi, trạng thái có thể gồm:
- Program counter hoặc instruction pointer.
- Thanh ghi CPU và trạng thái điều khiển.
- Stack pointer.
- Thông tin trạng thái SIMD/FPU nếu cần.
- Thông tin không gian địa chỉ hoặc memory protection.
- Trạng thái scheduler và accounting.
- Metadata của runtime nếu chuyển giữa user-level task.

### 5.1. Context switch ở các lớp khác nhau

| Loại chuyển | Đặc điểm |
| --- | --- |
| Kernel thread switch | Hệ điều hành chuyển CPU giữa các thread mà kernel quản lý. |
| User-level task switch | Runtime chuyển giữa task/fiber/coroutine mà có thể vẫn ở cùng kernel thread. |
| Process switch | Có thể cần đổi không gian địa chỉ và nhiều trạng thái tiến trình hơn. |
| Event-loop callback transition | Có thể chỉ gọi callback kế tiếp trên cùng call stack hoặc qua một hàng đợi; không nhất thiết là context switch CPU đầy đủ. |

Không nên gọi mọi lần callback đổi lượt là một kernel context switch. Chi phí và trạng thái được lưu phụ thuộc lớp thực thi.

### 5.2. Preemption và cooperative switch

Với preemption, hệ thống có thể phải lưu trạng thái tại một thời điểm không do tác vụ chọn. Với cooperative switch, runtime thường chuyển ở một điểm đã biết, có thể giúp đơn giản hóa việc lưu trạng thái và xử lý một số invariant.

Tuy nhiên, cooperative switch không miễn phí: runtime vẫn cần lưu vị trí tiếp tục, stack/task state, cập nhật queue và khôi phục tác vụ tiếp theo.

### 5.3. Quantum quá dài hoặc quá ngắn

- Quantum quá dài có thể làm tác vụ tương tác chờ lâu trước khi nhận CPU.
- Quantum quá ngắn có thể làm context switch dày, tăng overhead và giảm cache locality.
- Quantum phù hợp phụ thuộc workload, số lõi, ưu tiên, mục tiêu latency và chính sách scheduler.
- Một số scheduler không dùng quantum cố định đơn giản mà dựa trên fairness, deadline hoặc mức ưu tiên động.

## 6. Trạng thái của đơn vị được lập lịch

Một đơn vị thực thi thường chuyển qua các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| New / Created | Được tạo nhưng chưa sẵn sàng chạy. |
| Ready / Runnable | Có thể chạy nhưng đang chờ CPU. |
| Running | Đang được cấp CPU. |
| Blocked / Waiting | Đang chờ I/O, khóa, sự kiện hoặc điều kiện. |
| Suspended | Bị tạm dừng theo yêu cầu hoặc chính sách. |
| Completed / Terminated | Đã hoàn tất hoặc kết thúc. |

### 6.1. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: được đưa vào hàng đợi
    Ready --> Running: scheduler chọn
    Running --> Ready: preempt hoặc yield
    Running --> Waiting: chờ I/O / sự kiện / khóa
    Waiting --> Ready: điều kiện hoàn tất
    Running --> Completed: kết thúc
    Waiting --> Suspended: tạm dừng
    Suspended --> Ready: resume
    Completed --> [*]
```

Preemption thường tạo chuyển trạng thái Running → Ready. Yield hợp tác cũng có thể tạo chuyển tương tự. Khi đơn vị chờ I/O, nó thường chuyển sang Waiting; sau khi sự kiện hoàn tất, nó trở lại Ready. Tên trạng thái và các cạnh chuyển cụ thể tùy hệ thống.

### 6.2. Ready khác Waiting

- Ready: đơn vị có thể chạy ngay nếu được cấp CPU.
- Waiting: đơn vị chưa thể chạy vì đang chờ một điều kiện hoặc tài nguyên.

Một scheduler CPU thường chọn từ tập runnable/ready. Nếu không có đơn vị ready, CPU có thể idle hoặc chạy một đơn vị idle/kernel khác. Không nên coi tác vụ đang chờ I/O là tác vụ bị scheduler bỏ đói.

## 7. Blocking, yielding và asynchronous waiting

Ba hành vi này có liên quan nhưng khác nhau.

### 7.1. Blocking

Một thao tác **blocking** khiến đơn vị gọi không thể tiếp tục cho tới khi điều kiện hoàn tất. Với native thread, thread có thể chuyển sang Waiting và scheduler cấp CPU cho thread khác. Nhưng nếu blocking call chạy trên thread duy nhất của event loop, toàn bộ loop có thể bị chặn.

### 7.2. Yield

Yield là chủ động nhường quyền điều phối. Tác vụ thường vẫn còn runnable và có thể được chọn lại sau. Yield không nhất thiết chờ một I/O cụ thể.

### 7.3. Asynchronous wait

Với asynchronous wait, task đăng ký tiếp tục khi sự kiện hoàn tất rồi nhường worker để làm công việc khác. Khi I/O hoặc timer hoàn tất, runtime đưa continuation trở lại hàng đợi runnable.

```mermaid
sequenceDiagram
    participant T as Task
    participant R as Runtime
    participant I as I/O subsystem
    participant W as Worker
    T->>R: Yêu cầu I/O bất đồng bộ
    R->>I: Đăng ký thao tác
    R-->>W: Trả worker về pool
    Note over W: Worker chạy task khác
    I-->>R: Sự kiện hoàn tất
    R->>W: Đưa continuation vào hàng đợi
    W->>T: Tiếp tục task
```

Cơ chế này có thể cho phép nhiều task I/O-bound dùng ít thread hơn. Tuy nhiên, nếu callback hoặc continuation thực hiện công việc CPU dài mà không nhường, worker vẫn có thể bị chiếm lâu.

### 7.4. Blocking trên event loop

Một event loop đơn luồng thường chạy callback tuần tự. Nếu một callback gọi thao tác blocking kéo dài, các callback khác không được xử lý trên loop trong khoảng đó.

Cách giảm rủi ro:
- Dùng API I/O bất đồng bộ khi phù hợp.
- Chuyển CPU-bound work sang worker pool.
- Chia công việc thành chunk và yield giữa các chunk.
- Đặt timeout và cancellation.
- Không giữ khóa hoặc tài nguyên trong lúc chờ lâu nếu không cần.

## 8. Công bằng, starvation và priority inversion

### 8.1. Fairness

**Fairness** là mức độ các đơn vị đủ điều kiện được chia sẻ CPU theo chính sách. Fairness không nhất thiết nghĩa mọi đơn vị nhận lượng CPU bằng nhau. Một scheduler có thể cân bằng theo trọng số, mức ưu tiên, deadline hoặc quota.

Trong cooperative scheduler, fairness phụ thuộc việc các task có yield hợp lý. Một task không yield có thể giữ worker. Trong preemptive scheduler, scheduler có thể lấy lại CPU, nhưng ưu tiên cao liên tục vẫn có thể làm đơn vị ưu tiên thấp bị đói.

### 8.2. Starvation

**Starvation** xảy ra khi một đơn vị đủ điều kiện liên tục không được cấp tài nguyên cần thiết trong khi đơn vị khác vẫn tiến triển.

Nguyên nhân:
- Ưu tiên quá cao của nhóm tác vụ khác.
- Một task hợp tác không chịu yield.
- Hàng đợi không công bằng.
- Tác vụ liên tục bị vượt qua bởi công việc mới.
- Lock hoặc tài nguyên luôn được cấp cho bên khác.

Biện pháp:
- Aging: tăng ưu tiên theo thời gian chờ.
- Fair queue hoặc weighted scheduling.
- Giới hạn quota cho nhóm tác vụ.
- Yield/chunking trong cooperative task.
- Backpressure để hạn chế công việc mới lấn át công việc cũ.

### 8.3. Priority inversion

**Priority inversion** xảy ra khi tác vụ ưu tiên cao bị chặn bởi tài nguyên do tác vụ ưu tiên thấp giữ, trong khi tác vụ ưu tiên trung bình có thể tiếp tục chạy và làm tác vụ thấp không có cơ hội giải phóng tài nguyên.

```mermaid
flowchart TD
    L["Task thấp: giữ mutex"] --> H["Task cao: chờ mutex"]
    M["Task trung bình: runnable"] --> M2["Được chạy, làm task thấp chậm lại"]
    H --> W["Task cao bị trì hoãn"]
```

Một số hệ thống dùng:
- **Priority inheritance:** tạm nâng ưu tiên của owner đang giữ khóa để nó có thể chạy và giải phóng khóa.
- **Priority ceiling:** đặt quy tắc ưu tiên trần cho tài nguyên.
- Giảm thời gian giữ khóa.
- Tránh chờ I/O hoặc gọi callback dài trong khi giữ khóa.
- Thiết kế ownership rõ để hạn chế tranh chấp.

Preemption không tự giải quyết priority inversion; nó có thể làm tình trạng này rõ hơn nếu chính sách ưu tiên và đồng bộ không phù hợp.

## 9. Cooperative scheduler và event loop

Một **event loop** thường có vòng lặp lấy sự kiện từ hàng đợi rồi gọi handler tương ứng. Các handler chạy tới khi kết thúc hoặc nhường quyền theo cơ chế của runtime.

### 9.1. Vòng lặp sự kiện

```text
while runtime_is_active:
    event = wait_for_next_event()
    handler = find_handler(event)
    run(handler)
```

Trong một event loop đơn luồng, handler thường không bị một handler khác xen vào giữa đoạn đồng bộ nếu runtime chỉ dispatch handler tiếp theo sau khi handler hiện tại trả quyền. Nhưng handler có thể gọi API reentrant, kích hoạt callback lồng nhau hoặc chạy trên worker khác; cần hiểu đúng hợp đồng thực thi.

### 9.2. Cooperative task scheduler

Một scheduler hợp tác có thể quản lý hàng đợi task:
- Chọn task runnable.
- Chạy task tới điểm yield, await, block hoặc hoàn tất.
- Lưu continuation/state.
- Đưa task vào hàng đợi chờ hoặc runnable phù hợp.
- Chọn task tiếp theo.

Nhiều coroutine/task runtime hoạt động theo mô hình này ở cấp task, dù worker thread bên dưới vẫn được OS lập lịch preemptive.

### 9.3. CPU-bound task trên event loop

Nếu một handler thực hiện vòng lặp dài không yield:
- Event loop không xử lý callback khác.
- Timer có thể bị trễ.
- I/O hoàn tất nhưng continuation chưa được dispatch.
- Độ trễ hàng đợi tăng.
- Người dùng có thể thấy giao diện hoặc dịch vụ không phản hồi.

Giải pháp thường là chia chunk, đưa phần tính toán sang worker pool hoặc dùng runtime có khả năng preempt task theo thiết kế. Không nên đưa công việc CPU dài lên event loop đơn luồng mà không đo tác động.

## 10. Preemption ở cấp OS và cooperative scheduling ở cấp runtime

Một hệ thống có thể kết hợp hai lớp:

- Hệ điều hành lập lịch kernel thread theo cơ chế preemptive.
- Runtime chạy nhiều task hợp tác trên mỗi kernel thread.
- Worker pool phân phối task runnable lên các thread.
- Một task await I/O thì nhường worker; khi hoàn tất, continuation trở lại queue.
- OS vẫn có thể preempt worker thread khi cần.

```mermaid
flowchart TB
    A["Ứng dụng tạo nhiều task"] --> R["Runtime task scheduler"]
    R --> Q["Hàng đợi runnable"]
    Q --> W1["Worker thread 1"]
    Q --> W2["Worker thread 2"]
    W1 --> OS["OS preemptive scheduler"]
    W2 --> OS
    OS --> C["Các lõi CPU"]
    W1 -->|await/yield| Q
    W2 -->|await/yield| Q
```

Sơ đồ cho thấy cooperative task scheduling không đồng nghĩa toàn hệ thống là cooperative. Runtime có thể dùng task hợp tác ở tầng trên và dựa vào OS preemption ở tầng thread bên dưới.

### 10.1. Mô hình M:N

Một runtime có thể ánh xạ M task người dùng lên N kernel thread. M lớn hơn N trong nhiều workload, giúp giảm chi phí tạo quá nhiều kernel thread. Runtime quyết định task nào chạy trên worker nào; OS quyết định worker thread nào chạy trên CPU.

Nếu task chạy trên một worker và không nhường, nó có thể giữ worker đó. Nếu tất cả worker đều bị task không hợp tác chiếm giữ, task khác vẫn bị đình trệ dù OS đang preempt các worker thread giữa các lõi.

### 10.2. Một số biến thể

| Mô hình | Cách tổ chức | Điểm cần lưu ý |
| --- | --- | --- |
| 1:1 | Mỗi luồng ứng dụng tương ứng một kernel thread. | OS quản lý từng thread; context switch có thể nặng hơn task nhẹ. |
| M:N | Nhiều task/luồng người dùng chạy trên một nhóm kernel thread. | Runtime cần scheduler, queue và xử lý blocking phù hợp. |
| Event loop đơn luồng | Một thread dispatch nhiều handler/task. | Handler dài hoặc blocking có thể làm loop đình trệ. |
| Thread pool | Một nhóm worker xử lý task từ queue. | Cần giới hạn queue, điều phối và xử lý task chặn. |
| Hybrid | Kết hợp event loop, worker pool và native thread. | Cần hiểu rõ ranh giới chuyển scheduler và ownership. |

## 11. Lập lịch theo ưu tiên, thời hạn và loại công việc

Preemptive và cooperative mô tả cách quyền chạy được chuyển; chúng không phải thuật toán chọn thứ tự duy nhất. Scheduler còn có thể dùng priority, deadline, quota, fairness hoặc đặc tính workload.

### 11.1. Priority scheduling

Mỗi đơn vị được gán mức ưu tiên. Scheduler có thể chọn đơn vị ưu tiên cao hơn trước. Nếu cho phép preemption, đơn vị ưu tiên cao mới sẵn sàng có thể làm đơn vị đang chạy bị tạm dừng.

Rủi ro:
- Tác vụ ưu tiên thấp có thể starvation.
- Priority inversion qua mutex.
- Gán ưu tiên sai làm tác vụ không quan trọng chiếm CPU.
- Nhiều mức ưu tiên cao có thể làm latency của phần còn lại tăng.

### 11.2. Round-robin

Round-robin lần lượt cấp quantum cho các đơn vị trong hàng đợi theo vòng. Nó có thể tạo fairness đơn giản giữa các đơn vị cùng nhóm, nhưng không bảo đảm deadline hoặc latency cho mọi workload.

### 11.3. Deadline scheduling

Một scheduler có thể ưu tiên đơn vị có deadline gần hoặc chính sách real-time. Cần phân biệt:
- **Deadline:** thời điểm hoàn thành mong muốn hoặc bắt buộc.
- **Period:** chu kỳ công việc lặp.
- **Execution budget:** lượng CPU tối đa/dự toán.
- **Response time:** thời gian từ lúc yêu cầu tới lúc có phản hồi.

Chỉ chọn task có deadline sớm không bảo đảm mọi deadline đều đạt; cần phân tích khả năng đáp ứng, tài nguyên, blocking và overhead.

### 11.4. CPU-bound và I/O-bound

| Loại công việc | Đặc điểm | Cách tổ chức thường cân nhắc |
| --- | --- | --- |
| CPU-bound | Liên tục cần CPU để tính toán. | Chia chunk, worker pool, preemption hoặc giới hạn quota. |
| I/O-bound | Thường chờ mạng, đĩa, thiết bị hoặc dịch vụ. | Async wait, event loop, task nhẹ hoặc thread pool phù hợp. |
| Latency-sensitive | Cần phản hồi nhanh với sự kiện. | Ưu tiên, deadline, hạn chế blocking và công việc dài. |
| Batch | Ưu tiên tổng throughput, có thể chấp nhận chờ. | Queue, fairness theo nhóm, quota và xử lý theo lô. |
| Real-time | Cần đáp ứng giới hạn thời gian đã định. | Chính sách real-time và phân tích worst-case response time. |

## 12. Thiết kế tác vụ hợp tác an toàn

Nếu runtime dựa vào cooperative scheduling, mỗi task cần tuân thủ quy tắc tiến triển.

### 12.1. Chia công việc thành chunk

Thay vì xử lý một triệu phần tử trong một lượt không nhường, task có thể xử lý từng batch nhỏ rồi yield:

```text
while còn phần tử:
    xử lý tối đa B phần tử
    nếu còn việc:
        yield()
```

Kích thước batch cần cân bằng:
- Batch nhỏ: phản hồi tốt hơn nhưng overhead yield/queue cao.
- Batch lớn: throughput có thể tốt hơn nhưng task giữ worker lâu hơn.
- Dữ liệu không đồng nhất: thời gian mỗi phần tử có thể khác nhau, nên cần đo thời gian thực thay vì chỉ đếm số phần tử.

### 12.2. Tránh blocking trên worker hạn chế

Nếu worker pool có số thread nhỏ và một số task chặn đồng bộ, toàn bộ worker có thể bị chiếm. Hàng đợi runnable vẫn tăng nhưng không còn worker để chạy.

Giải pháp:
- Dùng async I/O hoặc API không chặn.
- Đưa blocking work vào pool chuyên biệt.
- Giới hạn số thao tác blocking đồng thời.
- Có timeout và cancellation.
- Theo dõi worker utilization và queue wait time.

### 12.3. Yield không phải giải pháp cho mọi thứ

Yield thường chỉ cho phép task khác chạy; nó không làm tác vụ I/O blocking trở thành non-blocking, không giải phóng khóa đang giữ và không tự sửa thuật toán CPU quá tốn kém.

Trước khi thêm yield, cần xác định điểm nào an toàn để tạm dừng:
- Trạng thái dữ liệu có nhất quán không?
- Có đang giữ khóa không?
- Có tài nguyên tạm cần giữ qua lần tiếp tục không?
- Có thể bị hủy giữa các chunk không?
- Task tiếp tục có thể chạy trên worker khác không?

## 13. Phân tích timeline và đo lường

Một timeline giúp thấy đơn vị nào chạy, đơn vị nào chờ và thời gian bị mất do blocking hoặc preemption.

### 13.1. Ví dụ preemptive

Giả sử A và B đều runnable. A bắt đầu chạy; sau một khoảng, scheduler preempt A để chạy B; sau đó A được chạy tiếp.

```mermaid
gantt
    title Timeline minh họa lập lịch chiếm quyền
    dateFormat X
    axisFormat %s
    section CPU
    Task A :a1, 0, 4
    Task B :b1, 4, 3
    Task A tiếp tục :a2, 7, 2
```

Đây là timeline khái niệm với trục thời gian giả định, không đại diện cho quantum hoặc số đo của hệ thống cụ thể.

### 13.2. Ví dụ cooperative

Task A chạy cho tới khi yield; sau đó B chạy và hoàn tất; scheduler mới quay lại A.

```mermaid
gantt
    title Timeline minh họa lập lịch hợp tác
    dateFormat X
    axisFormat %s
    section CPU
    Task A trước yield :a1, 0, 4
    Task B :b1, 4, 3
    Task A tiếp tục :a2, 7, 2
```

Nếu A không yield ở mốc 4, B không thể chạy trên cùng scheduler thread trong mô hình cooperative đơn giản.

### 13.3. Các chỉ số nên theo dõi

- **Ready queue wait:** thời gian đơn vị runnable nhưng chưa được cấp CPU.
- **Run time:** thời gian thực sự chạy trên CPU.
- **Blocked time:** thời gian chờ I/O, khóa hoặc sự kiện.
- **Preemption count:** số lần bị tạm dừng bởi scheduler.
- **Context switch count:** số lần chuyển ngữ cảnh ở lớp đo cụ thể.
- **Yield count:** số lần task chủ động nhường.
- **Queue depth:** số task chờ.
- **Tail latency:** các phân vị latency cao, không chỉ trung bình.
- **Starvation indicators:** task runnable chờ quá lâu.
- **Worker utilization:** tỷ lệ worker đang chạy, chờ hoặc bị block.

Cần ghi rõ chỉ số thuộc OS thread, runtime task hay event handler. Đếm context switch kernel không phản ánh đầy đủ số lần task người dùng chuyển lượt.

## 14. Chọn mô hình phù hợp

### 14.1. Khi nào ưu tiên preemptive?

- Có nhiều loại công việc và một số task không thể tin cậy sẽ yield đúng lúc.
- Cần hệ thống tương tác phản ứng khi tác vụ khác chạy lâu.
- Có tác vụ ưu tiên cao cần lấy CPU từ tác vụ thấp.
- Hệ thống đa nhiệm tổng quát.
- Cần cách ly CPU giữa các đơn vị ở cấp scheduler.

Cần đi kèm đồng bộ dữ liệu, giới hạn ưu tiên, xử lý priority inversion và đo overhead.

### 14.2. Khi nào cooperative phù hợp?

- Tác vụ được thiết kế theo bước nhỏ và có điểm yield rõ.
- Event loop cần dispatch nhiều I/O-bound task nhẹ.
- Runtime có thể quản lý continuation và async wait.
- Cần giảm số native thread cho lượng lớn tác vụ chờ I/O.
- Phạm vi scheduler có thể kiểm soát hợp đồng của mọi task.

Cần kiểm soát blocking, chunking, queue growth và tác vụ không hợp tác.

### 14.3. Khi nào kết hợp?

Nhiều hệ thống dùng:
- OS preemption cho kernel thread.
- Cooperative task scheduler ở tầng ứng dụng.
- Worker pool cho CPU-bound hoặc blocking work.
- Event loop cho I/O và timer.
- Priority hoặc quota cho nhóm công việc.

Kết hợp giúp tận dụng ưu điểm từng lớp nhưng làm tăng độ phức tạp quan sát. Khi một task bị trễ, cần xác định nó đang chờ OS thread, chờ runtime queue, chờ I/O hay bị một task khác giữ worker.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Preemptive nghĩa là ngắt ở mọi lệnh bất kỳ." | Hệ thống có các điểm và cơ chế preemption theo kiến trúc, trạng thái kernel và runtime; không phải mọi thao tác logic đều có thể bị dừng an toàn tùy ý. |
| "Cooperative luôn công bằng." | Một task không yield có thể làm task khác trên cùng scheduler thread bị đói. |
| "Yield bảo đảm task cụ thể khác chạy ngay." | Yield trả quyền cho scheduler; scheduler chọn đơn vị tiếp theo theo chính sách. |
| "Blocking và yield là một." | Blocking chờ điều kiện; yield chủ động nhường quyền, có thể vẫn runnable. |
| "Async nghĩa là chạy trên nhiều thread." | Async có thể dùng một event loop; thread pool là lựa chọn triển khai khác. |
| "Mỗi task tương ứng một kernel thread." | Runtime có thể ánh xạ nhiều task lên một hoặc nhiều worker thread. |
| "Preemption loại bỏ mọi race condition." | Preemption cho phép chuyển quyền; dữ liệu dùng chung vẫn cần đồng bộ. |
| "Context switch nào cũng có chi phí như nhau." | Chuyển kernel thread, process, user-level task và callback có trạng thái/chi phí khác nhau. |
| "Tăng số worker luôn làm throughput tăng." | Có thể tăng contention, memory use, context switch hoặc làm downstream quá tải. |
| "Scheduler ưu tiên cao bảo đảm deadline." | Cần phân tích execution budget, blocking, tải và worst-case response time. |
| "Event loop không cần đồng bộ." | Một loop đơn luồng giảm một số race trong callback, nhưng dữ liệu chia sẻ với worker/OS thread vẫn cần đồng bộ. |
| "Tăng quantum luôn tốt cho throughput." | Quantum dài có thể giảm switch nhưng tăng latency và giảm responsiveness. |

## 16. Bài tập tự kiểm tra

### Bài 1. Task CPU-bound trên event loop

Một callback tính toán liên tục trong vài giây mà không yield. Trong lúc đó, các sự kiện mạng và timer đến.

- Vì sao callback khác bị trễ?
- Đây là vấn đề của cooperative scheduling ở lớp nào?
- Đề xuất hai cách xử lý.

**Gợi ý:** Callback giữ event-loop thread cho tới khi kết thúc hoặc nhường. Có thể chia chunk và yield, hoặc chuyển tính toán sang worker pool.

### Bài 2. Preemption và dữ liệu dùng chung

Hai thread cùng cập nhật một cấu trúc gồm ba trường có quan hệ bất biến. Scheduler có thể preempt một thread giữa các lần ghi.

- Vì sao reader có thể thấy trạng thái dở dang?
- Nên dùng cơ chế nào để bảo vệ bất biến?
- Preemption có phải nguyên nhân duy nhất của lỗi không?

**Gợi ý:** Cần mutex, transaction hoặc cơ chế đồng bộ phù hợp để reader quan sát trạng thái nhất quán. Lỗi đến từ truy cập đồng thời không được bảo vệ; preemption làm khả năng xen kẽ xuất hiện.

### Bài 3. Blocking trong worker pool

Một runtime có bốn worker. Bốn task đều gọi một API blocking chờ phản hồi chậm; trong queue còn nhiều task runnable.

- Vì sao task mới không chạy dù CPU có thể không bận?
- Cần quan sát chỉ số nào?
- Có cách tổ chức pool nào phù hợp hơn?

**Gợi ý:** Cả bốn worker bị block nên không còn worker thực thi task khác. Theo dõi blocked worker, queue wait, worker utilization; dùng async I/O hoặc pool chuyên cho blocking work.

### Bài 4. Starvation trong cooperative scheduler

Task A xử lý một vòng lặp dài không yield. Task B liên tục được đưa vào queue.

- B có thể bị starvation không?
- Vì sao OS preemption của worker thread không tự giúp B chạy trên cùng cooperative scheduler?
- Cần thay đổi ở đâu?

**Gợi ý:** A giữ worker và runtime không lấy lại quyền task. OS có thể preempt worker để chạy thread khác, nhưng khi worker tiếp tục, A vẫn là task đang chạy. A cần yield/chunk hoặc runtime cần cơ chế preempt task.

### Bài 5. Priority inversion

Task ưu tiên thấp giữ mutex. Task ưu tiên cao cần mutex đó; task ưu tiên trung bình liên tục runnable.

- Mô tả chuỗi trì hoãn.
- Priority inheritance giải quyết phần nào?
- Vì sao vẫn cần giảm thời gian giữ khóa?

**Gợi ý:** Task cao chờ task thấp; task trung bình chiếm CPU làm thấp không chạy để nhả khóa. Inheritance nâng ưu tiên owner thấp; critical section ngắn vẫn giảm thời gian chặn và rủi ro.

### Bài 6. Mô hình M:N

Một runtime chạy hàng nghìn task trên tám worker thread. Một task CPU-bound không yield.

- Nó ảnh hưởng tối thiểu tới worker đang chạy nó như thế nào?
- Nếu cả tám worker bị task không hợp tác chiếm thì sao?
- Vai trò của OS scheduler và runtime scheduler khác nhau ở đâu?

**Gợi ý:** Task chiếm một worker; nếu cả tám worker đều bị giữ, các task khác không có worker. OS lập lịch tám thread; runtime lập lịch task lên các thread đó.

### Bài 7. Đọc timeline

Một task có thời gian chờ queue tăng mạnh nhưng run time ổn định. Hãy nêu các giả thuyết và dữ liệu cần kiểm tra.

**Gợi ý:** Có thể thiếu worker, task khác chiếm worker, priority không công bằng, blocking hoặc queue tăng nhanh hơn throughput. Kiểm tra worker utilization, blocked time, queue depth, task priority và latency phân vị.

## Ghi nhớ

- **Preemptive scheduling** cho phép scheduler tạm dừng đơn vị đang chạy; **cooperative scheduling** dựa vào yield, wait hoặc hoàn tất để chuyển quyền.
- Scheduler chọn đơn vị tiếp theo; dispatcher thực hiện chuyển giao và khôi phục trạng thái cần thiết.
- Timer, quantum, yield, blocking và asynchronous wait là các cơ chế khác nhau, không nên dùng lẫn.
- Context switch ở kernel thread khác chuyển task người dùng hoặc chuyển callback trong event loop.
- Preemption hỗ trợ responsiveness và cách ly CPU nhưng vẫn cần đồng bộ; cooperative có thể nhẹ và rõ điểm chuyển giao nhưng task không yield có thể làm đình trệ worker.
- Fairness, starvation và priority inversion phụ thuộc cả chính sách scheduler lẫn cách tác vụ giữ tài nguyên.
- Runtime có thể chạy cooperative task trên worker thread do OS lập lịch preemptive; hai mô hình có thể cùng tồn tại ở các lớp khác nhau.
- Chọn mô hình dựa trên workload, latency, throughput, khả năng blocking, deadline và hợp đồng tiến triển của task.
- Đo ready-queue wait, run time, blocked time, yield/preemption, queue depth và tail latency để xác định nút thắt đúng lớp.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
