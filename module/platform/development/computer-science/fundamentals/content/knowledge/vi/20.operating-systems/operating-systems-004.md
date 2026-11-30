# Lập lịch, chuyển ngữ cảnh và chia sẻ CPU

Trên một máy tính, bạn có thể vừa nghe nhạc, gõ mã nguồn, tải tệp qua mạng, vừa để ứng dụng đồng bộ dữ liệu chạy nền. Nếu CPU chỉ có một lõi thực thi, làm sao nhiều công việc vẫn có vẻ tiến triển cùng lúc? Điều gì quyết định tác vụ nào được chạy trước, tác vụ nào phải đợi, và chuyện gì xảy ra khi hệ điều hành tạm ngừng một chương trình để chuyển CPU cho chương trình khác?

Câu trả lời nằm ở **lập lịch CPU** (*CPU scheduling*) và **chuyển ngữ cảnh** (*context switching*). Hệ điều hành quản lý những đơn vị thực thi, chọn ai được sử dụng CPU tại từng thời điểm, lưu trạng thái cần thiết của đơn vị đang bị ngừng rồi khôi phục trạng thái của đơn vị tiếp theo. Trên nhiều lõi, nó còn phân phối các tác vụ để tận dụng năng lực xử lý song song mà không gây chi phí di chuyển và tranh chấp tài nguyên quá lớn.

Lập lịch không chỉ là “chia CPU thật đều”. Một ứng dụng tương tác cần phản hồi nhanh; tác vụ tính toán dài muốn thông lượng; hệ thống thời gian thực quan tâm đến **hạn chót**; tác vụ đang chờ ổ đĩa hoặc mạng cần được đánh thức khi dữ liệu sẵn sàng. Các mục tiêu có thể xung đột, nên mọi chính sách đều có **đánh đổi**.

Bài thuộc chương **Hệ điều hành** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Kiến thức được nối với mô hình chương trình, trạng thái, thuật toán, hàng đợi, độ phức tạp, quản lý bộ nhớ, thiết bị I/O, mạng và cơ sở dữ liệu để giải thích hành vi quan sát được của một hệ thống thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chương trình**, **tiến trình**, **luồng** và **đơn vị được lập lịch**.
2. Mô tả các trạng thái **running, ready, blocked/waiting, terminated** và nguyên nhân chuyển trạng thái.
3. Giải thích sự khác nhau giữa **đa nhiệm hợp tác** và **đa nhiệm có quyền thu hồi CPU** (*preemptive multitasking*).
4. Mô tả **scheduler, dispatcher, run queue, quantum, timer interrupt** và vai trò của kernel.
5. Nêu những gì cần lưu/khôi phục trong một lần chuyển ngữ cảnh và tại sao việc này có chi phí.
6. Tính **waiting time, turnaround time, response time**, nhận biết **throughput** và **CPU utilization** với giả định rõ.
7. Lần vết và so sánh **FCFS, SJF, SRTF, Round Robin, priority scheduling** bằng biểu đồ Gantt.
8. Giải thích **starvation, aging, fairness, convoy effect, priority inversion**, cùng các đánh đổi của MLFQ.
9. Phân biệt **concurrency** và **parallelism**, làm rõ tác động của I/O, đa lõi, affinity, cache và NUMA.
10. Liên hệ lập lịch với **độ trễ API, xử lý nền, deadline, container quota, đồng bộ** và những phương pháp quan sát hiệu năng.
11. Viết một mô phỏng nhỏ để kiểm tra cách lập lịch mà **không nhầm mô phỏng với scheduler thực của hệ điều hành**.

## 1. Chương trình, tiến trình, luồng: cái gì thực sự dùng CPU?

Một **chương trình** (*program*) là mã và dữ liệu mô tả công việc, thường được lưu trong tệp hay một biểu diễn phần mềm. **Tiến trình** (*process*) là một thực thể thực thi được hệ điều hành quản lý, có những tài nguyên và trạng thái như không gian địa chỉ, các handle tệp, thông tin bảo mật và một hoặc nhiều luồng.

**Luồng** (*thread*) là một luồng điều khiển có thể thực thi instruction: nó có trạng thái thanh ghi, vị trí instruction và ngăn xếp thực thi của mình theo mô hình hệ thống.

| Đối tượng | Nội dung đặc trưng | Vai trò đối với lịch CPU |
| --- | --- | --- |
| **Tệp chương trình** | Mã máy/bytecode, metadata và dữ liệu | Không tự “chiếm CPU” khi chỉ nằm trên đĩa |
| **Tiến trình** | Không gian địa chỉ, tài nguyên, thông tin quản lý | Ranh giới tài nguyên/bảo vệ thường gặp |
| **Luồng kernel** | Trạng thái thực thi, stack và thông tin lập lịch | Thường là đơn vị được scheduler OS lựa chọn |
| **Coroutine/user-space task** | Trạng thái tác vụ do runtime/thư viện quản lý | Có thể chạy trên một hoặc nhiều luồng OS; không nhất thiết được kernel lập lịch riêng |
| **Lõi CPU/hardware thread** | Khả năng thực thi instruction của phần cứng | Tài nguyên mà các đơn vị thực thi cạnh tranh sử dụng |

Trong nhiều hệ điều hành hiện đại, scheduler lựa chọn **luồng hoặc tác vụ cấp kernel**, chứ không đơn thuần chọn “toàn bộ tiến trình” như một khối duy nhất. Một tiến trình có thể có nhiều luồng và một số luồng có thể chạy song song trên các lõi khác nhau.

### 1.1. Một tiến trình có nhiều luồng

Ví dụ một ứng dụng xử lý ảnh:

~~~text
Process: image-editor
    |
    +-- Thread A: nhận thao tác UI
    +-- Thread B: giải mã ảnh
    +-- Thread C: thực hiện phép lọc
    +-- Thread D: ghi dữ liệu ra đĩa
~~~

Các luồng có thể chia sẻ nhiều dữ liệu trong không gian địa chỉ của tiến trình, nhưng **mỗi luồng có ngữ cảnh thực thi riêng**. Sự chia sẻ này tiện lợi nhưng đòi hỏi đồng bộ khi cùng sửa dữ liệu.

### 1.2. Không phải mọi luồng phần mềm đều chạy song song

Nếu chỉ có một lõi logic đang được phép chạy chúng, các luồng được **xen kẽ thời gian**, không có nghĩa hai instruction từ hai luồng đang đồng thời chạy trên hai lõi vật lý. Nếu có nhiều lõi/hardware thread, hệ điều hành có thể cho nhiều luồng tiến triển đồng thời theo năng lực và trạng thái tài nguyên.

**Đừng đồng nhất** số luồng đã tạo với số luồng đang thực sự sử dụng CPU đúng lúc ấy.

## 2. Vì sao cần lập lịch CPU?

Một lõi có khả năng thực thi hữu hạn. Nhiều tác vụ cùng muốn sử dụng lõi đó, trong khi:

- Tác vụ A đang **tính toán**.
- Tác vụ B chờ người dùng **nhấn phím**.
- Tác vụ C chờ **dữ liệu mạng**.
- Tác vụ D vừa được đánh thức vì **ổ đĩa hoàn tất I/O**.
- Tác vụ E cần chạy trước **deadline**.

Không nên để lõi CPU ngồi rảnh chỉ vì tác vụ B đang chờ bàn phím. Hệ điều hành phải chọn một tác vụ **sẵn sàng chạy** khác.

### 2.1. Khái niệm chia sẻ CPU theo thời gian

Giả sử một lõi, ba tác vụ A/B/C, mỗi ô thời gian dưới đây là một khoảng có thể do chính sách tạo ra:

~~~text
Thời gian:  0    1    2    3    4    5    6
CPU:        | A  | B  | C  | A  | B  | A  |
~~~

Tại từng đoạn có **một** tác vụ dùng lõi; nhưng trong toàn khoảng cả ba đều có thể tiến triển. Người dùng có thể có cảm giác “cùng chạy” nếu hệ điều hành chuyển đủ thường xuyên và các tác vụ đáp ứng kịp thời.

### 2.2. Concurrency khác parallelism

**Concurrency** là quản lý nhiều công việc cùng đang tiến triển về mặt hệ thống, có thể luân phiên và tương tác khi một việc chờ. **Parallelism** là thực thi công việc đồng thời trên nhiều đơn vị xử lý.

~~~text
Một lõi:
    A A | B B | A | C C
    (xen kẽ, không đồng thời trên hai lõi)

Hai lõi:
Core 0: A A A A
Core 1: B B B B
    (A và B có thể thực thi song song)
~~~

Trên CPU có **SMT/hardware multithreading**, hai hardware thread có thể chia sẻ nhiều tài nguyên vật lý trong một lõi. Vì vậy “hai CPU logic” không đồng nghĩa hai lõi vật lý độc lập với hiệu năng gấp đôi.

## 3. Các trạng thái thực thi của một tác vụ

Mô hình học thuật cơ bản có bốn trạng thái:

- **Ready**: có thể thực thi nhưng chưa được cấp CPU.
- **Running**: đang sử dụng CPU.
- **Blocked/Waiting**: chưa thể tiếp tục tới khi sự kiện/điều kiện nào đó xảy ra.
- **Terminated**: đã hoàn tất hoặc bị kết thúc.

Có thể thêm **New**, **Suspended** hoặc những trạng thái chuyên biệt tùy hệ điều hành.

~~~mermaid
flowchart LR
    N["New"] --> R["Ready"]
    R -->|"Dispatch"| U["Running"]
    U -->|"Hết quantum / bị thu hồi"| R
    U -->|"Chờ I/O, lock, event"| W["Blocked"]
    W -->|"Sự kiện hoàn tất"| R
    U -->|"Hoàn tất / exit"| T["Terminated"]
~~~

Sơ đồ biểu diễn **trạng thái khái niệm**, không phải tên trạng thái nguyên văn của mọi kernel.

### 3.1. Ready không phải blocked

Một luồng **ready** có đủ điều kiện chạy nhưng phải **đợi CPU**; nó cạnh tranh trong run queue hay cấu trúc tương đương.

Một luồng **blocked** đang đợi sự kiện, chẳng hạn dữ liệu socket, kết quả ổ đĩa hoặc mutex; cấp CPU ngay **không làm nó tự có dữ liệu**. Hệ điều hành thường không chọn nó để chạy cho tới khi điều kiện chờ được thỏa hoặc tác vụ được đánh thức vì lý do khác.

### 3.2. Một ví dụ I/O

~~~text
t = 0: Process A đang chạy, gọi read() khi chưa có dữ liệu
t = 1: A bị blocked, scheduler chọn B
t = 5: Thiết bị/kết nối báo dữ liệu sẵn sàng, A được wakeup
t = 5: A chuyển sang ready, KHÔNG mặc nhiên running ngay
t = 7: Scheduler chọn A, A tiếp tục xử lý kết quả read()
~~~

Việc A được đánh thức ở t=5 **không bảo đảm nó lập tức chạy ở t=5**, vì còn chính sách lập lịch, mức ưu tiên, các tác vụ khác và số lõi có sẵn.

### 3.3. Chuyển trạng thái có thể do nhiều nguyên nhân

- **Running → Ready**: quantum hết, tác vụ ưu tiên cao hơn xuất hiện, hoặc một chính sách thu hồi CPU khác.
- **Running → Blocked**: chờ điều kiện, tệp, mạng, khóa.
- **Blocked → Ready**: điều kiện chờ được thỏa, timeout hoặc tín hiệu theo quy tắc.
- **Running → Terminated**: kết thúc bình thường hoặc bị hủy.

Một chương trình cũng có thể **tự nhường CPU** (*yield*) thay vì chờ bị thu hồi.

## 4. Scheduler, dispatcher và run queue

Ba khái niệm cần phân biệt:

| Thành phần | Trách nhiệm |
| --- | --- |
| **Scheduler** | Quyết định tác vụ ready nào có quyền sử dụng CPU theo chính sách |
| **Dispatcher** | Thực hiện công việc chuyển quyền thực thi cho tác vụ đã được chọn |
| **Run queue** | Cấu trúc quản lý những tác vụ đủ điều kiện chạy theo cách của scheduler |

Một hệ điều hành có thể có **nhiều lớp/chính sách lập lịch** hoặc nhiều hàng đợi cho các lõi; không phải lúc nào cũng tồn tại một queue FIFO duy nhất cho toàn máy.

### 4.1. Vì sao không chọn ngẫu nhiên?

Nếu chọn ngẫu nhiên, tác vụ tương tác có thể chờ quá lâu trong khi chương trình chạy nền nhận nhiều lượt CPU. Một thuật toán lập lịch cần phản ánh mục tiêu:

- **Đáp ứng nhanh** cho thao tác người dùng.
- **Thông lượng tốt** cho công việc batch.
- **Fairness** khi nhiều tác vụ cùng tranh CPU.
- **Giới hạn deadline** khi được yêu cầu và có khả năng bảo đảm.
- **Tài nguyên và ưu tiên** theo quy định của hệ thống.

### 4.2. Scheduler phải đủ nhẹ

Mỗi lần cần chọn tác vụ, hệ điều hành cũng tiêu tốn CPU để cập nhật queue, cân nhắc độ ưu tiên và chuyển thực thi. Một scheduler lý tưởng về toán học nhưng tốn quá nhiều thời gian quyết định sẽ **làm giảm thời gian còn lại cho công việc hữu ích**.

Vì vậy hiệu quả của dữ liệu cấu trúc run queue, ví dụ hàng đợi, heap ưu tiên, cây cân bằng hoặc cấu trúc chuyên dụng, cũng là một phần của thiết kế OS.

## 5. Đa nhiệm hợp tác và đa nhiệm có quyền thu hồi

### 5.1. Cooperative scheduling

Trong mô hình **hợp tác** (*cooperative*), tác vụ thường giữ quyền chạy cho tới khi **tự nhường**, chờ I/O hoặc hoàn tất.

Ưu điểm có thể có:

- Ít điểm chuyển thực thi bất ngờ trong một mô hình đơn giản.
- Có thể giảm overhead ở những hệ được kiểm soát chặt.

Nhược điểm:

- Nếu một tác vụ không yield và chạy vòng lặp dài, các tác vụ khác có thể **không tiến triển**.
- Khó đảm bảo đáp ứng khi chạy code không tin cậy hoặc nhiều chương trình độc lập.

### 5.2. Preemptive scheduling

Trong mô hình **có quyền thu hồi CPU** (*preemptive*), hệ điều hành có cơ chế tạm ngừng một tác vụ ngay cả khi nó không chủ động yield, nhằm cho tác vụ khác sử dụng CPU.

Một nguồn thường gặp là **timer interrupt**, nhưng tác vụ có thể bị thu hồi vì nhiều sự kiện và chính sách khác. Kernel phải đảm bảo việc chuyển diễn ra tại những điểm an toàn theo cơ chế đồng bộ của nó.

### 5.3. Time slice/quantum

**Time quantum** là một khoảng CPU mà một chính sách như Round Robin thường cho tác vụ sử dụng trước khi xét chuyển lượt.

Ví dụ:

~~~text
Quantum q = 2 ms
A chạy tối đa một lượt q nếu không block hoặc hoàn tất sớm
Sau lượt: tác vụ chưa xong có thể được đưa về hàng đợi ready
~~~

Không nên suy rằng **mọi** scheduler thực cấp cho mọi tiến trình đúng 2 ms hoặc mọi timer interrupt đều dẫn tới context switch. Quantum là tham số của **mô hình chính sách cụ thể**, không phải chu kỳ thực thi chung của CPU.

## 6. Chuyển ngữ cảnh (*context switch*) thực sự là gì?

Chuyển ngữ cảnh là quá trình hệ thống chuyển khả năng thực thi từ một tác vụ/luồng sang tác vụ khác, bảo toàn đủ **trạng thái kiến trúc và quản lý** để tác vụ cũ có thể tiếp tục đúng từ nơi nó bị dừng.

Những thành phần có thể cần lưu/khôi phục:

- **Program counter/instruction pointer**.
- **Stack pointer** và những thanh ghi tổng quát.
- **Thanh ghi trạng thái** theo cơ chế CPU, trạng thái floating-point/SIMD khi cần.
- Thông tin scheduler, trạng thái thread/kernel stack.
- **Địa chỉ không gian nhớ/MMU context** nếu chuyển sang tiến trình dùng không gian địa chỉ khác.
- Một số trạng thái an ninh hoặc bộ xử lý chuyên dụng tùy kiến trúc.

### 6.1. Sơ đồ chuyển giữa hai luồng

~~~mermaid
flowchart TB
    A["Luồng A đang thực thi"] --> S["Kernel lưu trạng thái cần giữ của A"]
    S --> Q["Cập nhật trạng thái A và run queue"]
    Q --> D["Scheduler chọn luồng B"]
    D --> R["Khôi phục ngữ cảnh B"]
    R --> B["B tiếp tục tại instruction đã lưu"]
~~~

**Chú ý:** đây là sơ đồ logic. Trình tự thực hiện bên trong kernel, việc gọi scheduler hay mã switch thực tế khác giữa OS/kiến trúc.

### 6.2. Chuyển ngữ cảnh không phải sao chép toàn bộ RAM

Một lần switch **không thông thường sao chép tất cả trang nhớ của tiến trình A sang nơi khác rồi sao chép trang của B trở lại**. Bộ nhớ của mỗi tiến trình vẫn được quản lý bởi OS; CPU chỉ cần thay đổi trạng thái thích hợp để **tham chiếu đúng không gian địa chỉ** khi cần.

Việc thay không gian địa chỉ có thể ảnh hưởng **TLB** hoặc bộ nhớ cache, nhưng tính chất đó còn phụ thuộc phần cứng và tối ưu. Không phải mọi lần chuyển luồng đều cần flush toàn bộ TLB.

### 6.3. Stack của các luồng

Mỗi luồng thường có **stack riêng** để lưu trạng thái lời gọi của mình. Khi CPU chuyển sang luồng khác, nó khôi phục stack pointer phù hợp; stack cũ **không bị xóa chỉ vì luồng đang tạm dừng**.

Vì thế một hàm đang chạy dở có thể được tiếp tục sau nhiều lần preemption với biến cục bộ, địa chỉ trả về và trạng thái điều khiển vẫn được bảo toàn theo ngôn ngữ/ABI.

## 7. Interrupt, syscall, đổi chế độ và context switch không đồng nghĩa

Các cơ chế sau liên quan nhưng khác nhau:

| Sự kiện | Bản chất | Có chắc đổi sang tác vụ khác? |
| --- | --- | --- |
| **Timer interrupt** | Phần cứng báo sự kiện thời gian | **Không**; kernel có thể cho tác vụ cũ chạy tiếp |
| **System call** | Tác vụ yêu cầu dịch vụ kernel | **Không**; syscall có thể trả về cùng tác vụ |
| **Page fault** | Điều kiện liên quan ánh xạ/quyền bộ nhớ | **Không**; có thể xử lý rồi tiếp tục hoặc phát lỗi |
| **Yield** | Tác vụ chủ động nhường | Không nhất thiết; có thể được chọn lại |
| **Task/context switch** | CPU đổi đơn vị thực thi đang dùng | **Có** theo định nghĩa switch sang tác vụ khác |
| **User ↔ kernel mode** | Đổi mức đặc quyền thực thi | Không nhất thiết đổi tác vụ |

### 7.1. Một ví dụ syscall không gây switch

~~~text
Thread A ở user mode
    -> thực hiện syscall ngắn
    -> kernel xử lý và trả kết quả
    -> Thread A tiếp tục user mode
~~~

Trong đường đi này, **mức đặc quyền thay đổi** nhưng kernel không cần chọn luồng B để thay A.

### 7.2. Một ví dụ syscall gây block

~~~text
Thread A gọi read() trên nguồn chưa có dữ liệu
    -> kernel đưa A vào trạng thái chờ
    -> scheduler chọn B đang ready
    -> B sử dụng CPU
~~~

Ở đây có thể có **context switch** vì A không tiếp tục được.

### 7.3. Chuyển luồng trong cùng tiến trình và chuyển tiến trình

Hai luồng cùng tiến trình thường dùng chung không gian địa chỉ; đổi giữa chúng **không nhất thiết** phải đổi toàn bộ thông tin bảng trang. Hai luồng thuộc hai tiến trình có không gian địa chỉ riêng có thể cần đổi context bộ nhớ.

Tuy nhiên **không thể kết luận chính xác chi phí** nếu không biết OS, ISA, cache/TLB, mức độ chia sẻ dữ liệu và tải máy thực tế.

## 8. Chi phí của context switching

Chuyển ngữ cảnh cung cấp **tính công bằng/khả năng đáp ứng** nhưng tiêu tốn tài nguyên:

1. Kernel thực hiện xử lý timer/trap nếu cần.
2. Scheduler cập nhật cấu trúc quản lý và chọn luồng tiếp theo.
3. Lưu/khôi phục register và những trạng thái liên quan.
4. Có thể làm mất lợi thế của dữ liệu/instruction đang nóng trong cache.
5. Có thể gây ảnh hưởng TLB, branch predictor hoặc tính cục bộ.

### 8.1. Overhead trực tiếp và gián tiếp

- **Trực tiếp**: instruction của kernel dùng để quản lý switch.
- **Gián tiếp**: cache miss và khôi phục working set sau khi chuyển.

Overhead không phải một **hằng số cố định chung** cho mọi CPU hoặc mọi lần switch. Đo trong benchmark cụ thể mới có ý nghĩa thực tế.

### 8.2. Quantum quá nhỏ hay quá lớn

| Quantum | Lợi ích tiềm năng | Rủi ro |
| --- | --- | --- |
| **Rất nhỏ** | Các tác vụ chờ CPU ít lâu hơn trong RR lý tưởng | Nhiều lần switch, overhead cao |
| **Rất lớn** | Ít switch, tận dụng cache thuận lợi hơn | Tác vụ tương tác có thể đợi lâu |
| **Vừa phải** | Cân bằng đáp ứng và overhead | Vẫn phụ thuộc workload, ưu tiên và chính sách |

Nếu q = 1 ms nhưng một lần switch và hệ quả trực tiếp/gián tiếp đáng kể, phần trăm thời gian tiêu cho việc quản lý có thể tăng. Nhưng không nên dùng một con số overhead giả định để kết luận quantum chuẩn cho toàn bộ OS.

## 9. Các thước đo khi đánh giá thuật toán lập lịch

Xét một **mô hình CPU đơn**, không có I/O và không tính chi phí chuyển ngữ cảnh, với các đại lượng cho tiến trình i:

- \(a_i\): **arrival time** — thời điểm tiến trình đến hàng đợi ready.
- \(b_i\): **CPU burst** — tổng thời gian cần CPU.
- \(s_i\): **first start time** — thời điểm được cấp CPU lần đầu.
- \(c_i\): **completion time** — thời điểm hoàn tất.

Ta định nghĩa:

\[
\begin{aligned}
\text{Turnaround}_i &= c_i-a_i,\\
\text{Response}_i &= s_i-a_i,\\
\text{Waiting}_i &= c_i-a_i-b_i
\end{aligned}
\]

với **Waiting** là tổng thời gian ready nhưng không được chạy trong mô hình chỉ có CPU burst. Nếu có thời gian blocked chờ I/O, không được dùng công thức cuối một cách máy móc khi chưa trừ các thành phần thời gian chờ không thuộc run queue.

### 9.1. Ý nghĩa

| Metric | Câu hỏi | Mong muốn chung |
| --- | --- | --- |
| **Turnaround** | Từ lúc đến tới lúc xong mất bao lâu? | Thấp đối với batch/job |
| **Response** | Từ lúc đến tới lần được chạy đầu tiên là bao lâu? | Thấp đối với tương tác |
| **Waiting** | Tổng thời gian sẵn sàng chạy mà phải chờ CPU? | Thấp, không để đói tài nguyên |
| **Throughput** | Hoàn tất bao nhiêu job mỗi đơn vị thời gian? | Cao, nhưng tính theo chất lượng/công việc tương đương |
| **CPU utilization** | CPU làm việc trong bao nhiêu phần của cửa sổ đo? | Cao khi cần làm việc, nhưng không phải mục tiêu tuyệt đối |
| **Fairness** | Những tác vụ cạnh tranh có được chia CPU theo chính sách? | Không bỏ đói tác vụ hợp lệ |
| **Deadline miss rate** | Có bao nhiêu công việc trễ hạn? | Theo mục tiêu thời gian thực |

### 9.2. Response không phải thời gian hoàn tất

Một job được bắt đầu ngay khi đến có **response time = 0**, nhưng nếu cần CPU 30 giây thì **turnaround** của nó vẫn có thể là 30 giây hoặc hơn. Ngược lại, một job ngắn bị xếp cuối có response cao dù CPU burst rất nhỏ.

### 9.3. Thông lượng và sử dụng CPU

Trong một cửa sổ có độ dài T:

\[
\text{Throughput}=\frac{\text{số job hoàn tất}}{T},
\quad
\text{Utilization}=\frac{\text{thời gian CPU bận theo định nghĩa đo}}{T}.
\]

Khi làm việc với nhiều lõi, cần nêu rõ đang xét **một lõi, tổng core-time hay tỷ lệ chuẩn hóa trên số lõi**. CPU utilization cao không chứng minh người dùng nhận phản hồi nhanh: máy có thể bận 100% xử lý việc ít ưu tiên và khiến giao diện giật.

## 10. Bộ dữ liệu thống nhất để so sánh các thuật toán

Ta xét **một CPU**, mỗi tiến trình chỉ có **một CPU burst**, không I/O, không chuyển ngữ cảnh mất thời gian, không ưu tiên khác nhau và không có tiến trình mới ngoài bảng:

| Tiến trình | Thời điểm đến \(a\) | CPU burst \(b\) |
| --- | ---: | ---: |
| **P1** | 0 | 8 |
| **P2** | 1 | 4 |
| **P3** | 2 | 2 |

Tổng CPU burst:

\[
8+4+2=14.
\]

Nếu CPU luôn có tác vụ ready, thời điểm hoàn tất cuối cùng trong mô hình này là t=14. Điểm cần so sánh là **ai được chạy khi nào, thời gian chờ và thời điểm từng tiến trình hoàn thành**.

### 10.1. Cách đọc biểu đồ Gantt

~~~text
0      8     12    14
|  P1  | P2  | P3  |
~~~

Các mốc là **thời điểm**, không phải chỉ số thứ tự hàng. Chiều rộng ký tự trên màn hình **chỉ minh họa**, nên khi tính toán phải dựa vào các mốc số ghi trong biểu đồ.

### 10.2. Quy tắc xử lý trường hợp hòa

Để kết quả tái lập, ta quy định:

- Khi nhiều tác vụ đủ điều kiện và mọi tiêu chí chính ngang nhau, ưu tiên **thời điểm đến sớm hơn**, rồi **ID tiến trình** nếu cần.
- Với Round Robin, ở **mốc hết quantum**, những tiến trình đã đến **tại hoặc trước mốc đó** được đưa vào queue trước khi tiến trình đang chạy được đặt lại cuối queue.
- Mọi thời điểm được xét theo đơn vị tùy ý, có thể hiểu là ms trong mô hình; không rút kết luận về độ chính xác timer của OS thật.

Quy tắc hòa **không phổ quát**: đổi quy tắc đưa vào queue có thể đổi thứ tự và một số metric dù tên thuật toán không thay đổi.

## 11. FCFS — đến trước phục vụ trước

**First-Come, First-Served (FCFS)** phục vụ theo thứ tự đến hàng đợi ready, không tự thu hồi CPU trong khi một CPU burst đang chạy.

Với bảng đầu vào:

~~~text
t=0         t=8       t=12    t=14
|    P1      |   P2     |  P3   |
~~~

P1 đến trước nên chạy từ 0 tới 8. P2 đã tới lúc 1 nên chạy từ 8 tới 12; P3 chạy từ 12 tới 14.

### 11.1. Tính metric

| Job | Start | Complete | Waiting = complete − arrival − burst | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 8 | 0 | 8 | 0 |
| P2 | 8 | 12 | 7 | 11 | 7 |
| P3 | 12 | 14 | 10 | 12 | 10 |

\[
\overline W_{\mathrm{FCFS}}=\frac{0+7+10}{3}=\frac{17}{3}\approx5{,}67.
\]

\[
\overline T_{\mathrm{FCFS}}=\frac{8+11+12}{3}=\frac{31}{3}\approx10{,}33.
\]

### 11.2. Ưu và nhược

**Ưu:** dễ hiểu, chi phí quản lý hàng đợi thấp, thứ tự đến được bảo toàn trong mô hình.

**Nhược:** một job dài ở đầu queue giữ CPU khiến nhiều job ngắn phía sau phải đợi, thường gọi là **convoy effect**. Nó có thể gây thời gian đáp ứng kém cho tương tác.

**Lưu ý:** FCFS không phải là chính sách hoàn chỉnh mô tả scheduler của mọi OS hiện đại. Đây là mô hình nền tảng để phân tích các đánh đổi.

## 12. SJF — ưu tiên CPU burst ngắn nhất trong số đã sẵn sàng

**Shortest Job First (SJF)** trong dạng **không thu hồi CPU** chọn tác vụ có CPU burst ngắn nhất trong các job **đã đến và đang ready** khi CPU trở nên rảnh.

Vì tại t=0 chỉ có P1, scheduler **không thể chọn P3 chưa đến**. Kết quả:

~~~text
t=0           t=8    t=10       t=14
|      P1      | P3  |    P2     |
~~~

Tại t=8, P2 cần 4 đơn vị còn P3 cần 2 đơn vị, nên P3 đi trước.

### 12.1. Tính metric

| Job | Start | Complete | Waiting | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 8 | 0 | 8 | 0 |
| P2 | 10 | 14 | 9 | 13 | 9 |
| P3 | 8 | 10 | 6 | 8 | 6 |

\[
\overline W_{\mathrm{SJF}}=\frac{0+9+6}{3}=5.
\]

\[
\overline T_{\mathrm{SJF}}=\frac{8+13+8}{3}=\frac{29}{3}\approx9{,}67.
\]

### 12.2. Điều khó ở SJF

Hệ điều hành thường **không biết chính xác** một tác vụ sẽ cần CPU bao lâu trước khi nó chạy. Có thể dùng dự đoán dựa vào lịch sử CPU burst, nhưng dự đoán sai ảnh hưởng kết quả.

Nếu các job ngắn liên tục đến, job dài có thể bị **starvation** khi chính sách không có bảo vệ. SJF chỉ cho kết quả tối ưu trong những **mô hình và điều kiện nhất định**, không được tuyên bố là scheduler tốt nhất cho mọi workload thực.

## 13. SRTF — còn ít CPU nhất được chạy trước

**Shortest Remaining Time First (SRTF)** là biến thể **có thu hồi CPU** của chọn burst ngắn: khi job mới đến, nếu thời gian CPU còn lại của nó ngắn hơn tác vụ đang chạy theo quy tắc hòa, scheduler có thể chuyển CPU.

Theo bộ dữ liệu:

1. **0–1:** P1 chạy một đơn vị; còn 7.
2. **1–2:** P2 đến, burst 4 nhỏ hơn 7 của P1, nên P2 chạy; còn 3.
3. **2–4:** P3 đến, burst 2 nhỏ hơn 3 của P2, nên P3 chạy hết.
4. **4–7:** P2 còn 3 nhỏ hơn 7 của P1, nên P2 hoàn tất.
5. **7–14:** P1 hoàn tất 7 đơn vị còn lại.

~~~text
0    1    2       4        7             14
| P1 | P2 |  P3   |   P2   |      P1      |
~~~

### 13.1. Tính metric

| Job | First start | Complete | Waiting | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 14 | 6 | 14 | 0 |
| P2 | 1 | 7 | 2 | 6 | 0 |
| P3 | 2 | 4 | 0 | 2 | 0 |

\[
\overline W_{\mathrm{SRTF}}=\frac{6+2+0}{3}=\frac83\approx2{,}67.
\]

\[
\overline T_{\mathrm{SRTF}}=\frac{14+6+2}{3}=\frac{22}{3}\approx7{,}33.
\]

### 13.2. Vì sao SRTF có thể cải thiện trung bình?

Job ngắn được hoàn tất sớm, nên các chỉ số turnaround/waiting trung bình trong ví dụ giảm. Nhưng P1 bị trì hoãn đến cuối; khi liên tục có những job ngắn mới, một job dài có thể chờ rất lâu.

Hơn nữa, SRTF có thể tạo **nhiều lần preemption** và cần ước lượng thời gian còn lại. Nếu tính overhead thực tế, thứ tự tối ưu theo mô hình lý tưởng có thể không còn cho độ trễ tốt nhất.

## 14. Round Robin — chia theo lượt thời gian

**Round Robin (RR)** dùng hàng đợi ready dạng vòng: mỗi tác vụ được chạy tối đa một **quantum q**; nếu chưa xong và không block, nó được đặt lại cuối queue.

Chọn **q = 2** và quy tắc hòa đã công bố tại phần 10:

~~~text
0    2    4    6    8   10   12   14
| P1 | P2 | P3 | P1 | P2 | P1 | P1 |
~~~

Giải thích:

- P1 chạy 0–2, còn 6; P2 đến t=1, P3 đến đúng t=2. Queue tại t=2 có P2, P3 rồi P1.
- P2 chạy 2–4, còn 2; sau đó xếp cuối.
- P3 chạy 4–6 và hoàn tất.
- P1 chạy 6–8, còn 4.
- P2 chạy 8–10 và hoàn tất.
- P1 chạy 10–12, còn 2, rồi chạy tiếp 12–14 vì không có job khác ready.

**Hai đoạn P1 liên tiếp cuối** là hai lượt quantum trên biểu đồ khái niệm. Nếu không có tác vụ khác cần CPU, một triển khai có thể tiếp tục cho P1 chạy mà **không cần context switch sang một tiến trình khác rồi quay lại**.

### 14.1. Tính metric

| Job | First start | Complete | Waiting | Turnaround | Response |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 14 | 6 | 14 | 0 |
| P2 | 2 | 10 | 5 | 9 | 1 |
| P3 | 4 | 6 | 2 | 4 | 2 |

\[
\overline W_{\mathrm{RR}}=\frac{6+5+2}{3}=\frac{13}{3}\approx4{,}33.
\]

\[
\overline T_{\mathrm{RR}}=\frac{14+9+4}{3}=9.
\]

\[
\overline R_{\mathrm{RR}}=\frac{0+1+2}{3}=1.
\]

### 14.2. Vì sao RR thường giúp tương tác?

Khi nhiều job luôn ready, một job không nhất thiết phải đợi job trước chạy **hết cả burst dài** mới có lượt đầu. RR có thể cải thiện response so với FCFS trong tình huống tương tác.

RR **không tự biết deadline hay độ ưu tiên nghiệp vụ**. Và RR không luôn tối ưu waiting/turnaround trung bình: trong bộ dữ liệu trên, SRTF đạt trung bình thấp hơn.

### 14.3. Quantum ảnh hưởng mạnh đến hành vi

Nếu q rất lớn so với mọi burst, RR có thể gần với FCFS. Nếu q quá nhỏ, số lần scheduler cần quản lý lượt tăng và **chi phí switch** có thể chiếm tỷ trọng đáng kể.

**Chọn quantum là đánh đổi**, không có một q lý tưởng cho mọi máy và mọi workload.

## 15. Đặt kết quả các thuật toán cạnh nhau

Trong đúng **mô hình giả định không I/O và không có overhead**:

| Thuật toán | Thứ tự/lược đồ | Waiting TB | Turnaround TB | Response TB |
| --- | --- | ---: | ---: | ---: |
| **FCFS** | P1 → P2 → P3 | 5,67 | 10,33 | 5,67 |
| **SJF, nonpreemptive** | P1 → P3 → P2 | 5,00 | 9,67 | 5,00 |
| **SRTF** | P1 → P2 → P3 → P2 → P1 | **2,67** | **7,33** | **0,00** |
| **RR, q=2** | P1 → P2 → P3 → P1 → P2 → P1 | 4,33 | 9,00 | 1,00 |

Các giá trị làm tròn tới hai chữ số thập phân. Ở đây:

- CPU luôn có công việc, hoàn tất cả ba tại t=14.
- **Tổng CPU tính toán** đều là 14.
- Không có thời gian dành cho context switch, interrupt hoặc lập lịch.
- SRTF biết thời gian CPU còn lại, một điều khó đảm bảo trong thực tế.
- RR ở hàng cuối có hai quantum liên tiếp cho P1, biểu diễn gộp trong tên thứ tự.

**Không kết luận “SRTF luôn thắng RR trong mọi hệ thống”.** Bảng chỉ đo một vài chỉ tiêu cho ba job với giả định rất cụ thể. Fairness, deadline, thay đổi tải, độ dài CPU burst chưa biết và chi phí chuyển ngữ cảnh có thể làm quyết định khác.

## 16. Lập lịch theo mức ưu tiên (*priority scheduling*)

Một scheduler có thể gán **priority** cho tác vụ; những tác vụ được xem là quan trọng hơn được ưu tiên sử dụng CPU khi đủ điều kiện. Priority có thể:

- Được đặt cố định theo chính sách.
- Thay đổi động theo việc sử dụng CPU, loại tác vụ, thời gian chờ hoặc cơ chế fairness.
- Kết hợp với deadline hay một lớp lịch khác.

**Đừng giả định** số priority càng lớn luôn ưu tiên cao hơn: quy tắc mã hóa mức ưu tiên khác nhau giữa các API/hệ điều hành.

### 16.1. Preemptive và nonpreemptive priority

Nếu tác vụ ưu tiên cao tới trong lúc tác vụ thấp đang chạy:

- Chính sách **preemptive** có thể thu hồi CPU và chuyển sang tác vụ cao.
- Chính sách **nonpreemptive** thường chờ tác vụ hiện tại hết CPU burst hoặc chủ động nhường.

### 16.2. Starvation

Nếu tác vụ ưu tiên cao liên tục sẵn sàng, tác vụ thấp có thể không bao giờ được chạy, gây **starvation (bỏ đói)**.

Một cách giảm rủi ro là **aging**: dần nâng mức ưu tiên hiệu dụng của tác vụ chờ lâu. Nhưng mức tăng và tác động chính xác phải được định nghĩa trong thuật toán, không có quy tắc phổ quát.

### 16.3. Priority không thay thế phân quyền

Priority quyết định **cơ hội dùng CPU**, không có nghĩa tác vụ ưu tiên cao được tự ý đọc bộ nhớ tiến trình khác, bỏ qua xác thực hay ghi DB không có quyền. Điều khiển tài nguyên và **an ninh** là những lớp khác của hệ điều hành.

## 17. MLFQ — hàng đợi nhiều cấp có phản hồi

**Multilevel Feedback Queue (MLFQ)** là họ chính sách dùng **nhiều mức queue**, thường liên hệ mức ưu tiên với hành vi sử dụng CPU và lịch sử chờ.

Một thiết kế minh họa có thể quy định:

- Queue Q0 có ưu tiên cao và quantum nhỏ.
- Queue Q1 có ưu tiên trung bình và quantum lớn hơn.
- Queue Q2 có ưu tiên thấp và quantum dài hơn.
- Một job mới bắt đầu ở Q0.
- Nếu dùng hết quantum mà vẫn cần CPU, job có thể bị chuyển xuống cấp thấp hơn.
- Nếu job chờ quá lâu, có thể được nâng cấp/đưa về mức cao hơn.

~~~mermaid
flowchart TB
    N["Job mới"] --> Q0["Q0: ưu tiên cao, quantum ngắn"]
    Q0 -->|"Dùng hết quantum theo chính sách"| Q1["Q1: ưu tiên giữa"]
    Q1 -->|"Tiếp tục CPU-bound"| Q2["Q2: ưu tiên thấp"]
    Q2 -->|"Aging/boost định kỳ"| Q0
    Q1 -->|"Boost theo luật"| Q0
~~~

Sơ đồ này chỉ là **một ví dụ MLFQ**, không phải đặc tả scheduler của mọi hệ điều hành.

### 17.1. Tại sao MLFQ được quan tâm?

Một tác vụ tương tác thường có những đợt CPU **ngắn**, sau đó chờ phím, mạng hoặc ổ đĩa. Một tác vụ batch CPU-bound có thể **dùng hết lượt** nhiều lần. Một MLFQ có thể dựa vào hành vi quan sát được để ưu tiên những tác vụ cần đáp ứng nhanh mà **không phải biết trước tổng burst**.

### 17.2. Những rủi ro và quyết định khó

- Nếu nâng hạng liên tục cho tác vụ hay yield sớm, một ứng dụng có thể hưởng lợi bất công theo quy tắc cũ.
- Nếu hạ tác vụ CPU-bound quá sâu và không có boost/aging, job dài có thể starvation.
- Nếu có nhiều cấp và tham số, hành vi phụ thuộc workload và phức tạp hơn RR đơn giản.
- Một tác vụ I/O-bound cũng có thể tiêu nhiều CPU theo đợt; phân loại không bao giờ hoàn hảo.

Vì vậy MLFQ là **một họ phương pháp thích nghi**, không phải thuật toán có duy nhất một bảng kết quả.

## 18. Fairness: chia CPU công bằng nghĩa là gì?

“Công bằng” có nhiều nghĩa:

1. **Equal share**: hai tác vụ cùng đủ điều kiện được nhận thời gian CPU gần như ngang nhau trong cửa sổ dài.
2. **Weighted share**: tác vụ có trọng số cao nhận phần CPU lớn hơn.
3. **No starvation**: tác vụ hợp lệ không bị chặn vô hạn chỉ vì liên tục có tác vụ khác.
4. **Isolation**: nhóm người dùng hoặc container không thể chiếm hết tài nguyên của nhóm khác.
5. **Deadline fairness**: những công việc có ràng buộc thời gian được đối xử theo chính sách thời gian thực, không chỉ chia đều.

### 18.1. Chia có trọng số

Giả sử hai tác vụ A và B đều CPU-bound, luôn ready, trọng số lần lượt:

\[
w_A=3,\quad w_B=1.
\]

Trong một mô hình chia CPU theo tỷ lệ trọng số lý tưởng:

\[
\text{share}_A=\frac{3}{3+1}=\frac34,\qquad
\text{share}_B=\frac{1}{3+1}=\frac14.
\]

Điều này không yêu cầu cứ mỗi 4 ms phải chính xác 3 ms cho A và 1 ms cho B. Hệ thống thường cần xem **khoảng thời gian đủ dài** và những điều kiện như tác vụ thực sự ready, giới hạn nhóm hoặc tác vụ khác xuất hiện.

### 18.2. Thời gian CPU ảo

Một họ scheduler công bằng dùng khái niệm **thời gian chạy ảo/đã chuẩn hóa** (*virtual runtime*): tác vụ nhận nhiều CPU so với trọng số có thể giảm ưu tiên tương đối để tác vụ khác bắt kịp.

Đây là ý tưởng minh họa. **Không đồng nhất một công thức giáo khoa với thuật toán nội bộ của mọi phiên bản Linux**: chi tiết scheduler, cấu trúc dữ liệu và cơ chế chọn tác vụ thay đổi theo kernel và chính sách lập lịch.

### 18.3. Công bằng trung bình và latency phần đuôi

Hai tác vụ có thể được chia 50/50 trong một phút nhưng một tác vụ phải **đợi liên tục 20 giây** trước khi nhận phần của nó. Vì vậy fairness tổng thời gian không tự bảo đảm **response latency**. Cần quan sát cả khoảng chờ tối đa, p95/p99 latency và những điều kiện phục vụ của hệ thống.

## 19. CPU-bound, I/O-bound và các đợt thực thi

**CPU-bound**: thời gian chủ yếu tiêu vào tính toán mà CPU phải thực hiện. Ví dụ một thuật toán duyệt, nén hoặc mã hóa có ít thời gian chờ ngoại vi.

**I/O-bound**: tiến độ công việc thường bị giới hạn bởi đĩa, mạng, cơ sở dữ liệu hoặc thiết bị thay vì tốc độ tính toán nội bộ.

Nhiều chương trình **xen kẽ** các đoạn CPU burst và I/O wait:

~~~text
Tác vụ A:
    CPU 2 ms -> Chờ mạng 10 ms -> CPU 1 ms
                (blocked)       (sẵn sàng/running sau wake)

Tác vụ B:
    CPU 12 ms liên tục (CPU-bound trong ví dụ)
~~~

### 19.1. Tại sao scheduler cần biết ready/blocked?

Nếu A chờ mạng trong 10 ms, việc cho A quyền CPU liên tục không làm gói tin đến sớm hơn. Scheduler nên chọn **một tác vụ ready khác**, chẳng hạn B, để CPU vẫn hữu ích trong lúc A blocked.

Khi sự kiện mạng hoàn tất, A có thể chuyển sang ready. Độ trễ từ lúc A được wake tới lúc được chạy gọi chung là **scheduler/run-queue latency** trong nhiều phép đo, nhưng cách đo cụ thể còn tùy công cụ.

### 19.2. Waiting time với I/O

Xét A đến t=0, chạy CPU 0–2, blocked vì I/O 2–7, rồi chạy CPU 7–8 và hoàn tất. Nếu không có tác vụ khác khiến A chờ CPU:

- Total turnaround = 8.
- Total CPU time = 3.
- Total blocked I/O time = 5.
- **Ready waiting time = 0**.

Nếu áp công thức của phần 9 `turnaround − CPU burst` một cách máy móc, ta sẽ nhận `8 − 3 = 5`, nhưng **5 ở đây là thời gian chờ I/O**, không phải thời gian chờ trong run queue. Với mô hình nhiều đoạn CPU/I/O, cần ghi riêng các thành phần thời gian.

### 19.3. CPU utilization cao không phải luôn tốt

Một API chờ DB thường xuyên có thể tiêu rất ít CPU nhưng trả lời chậm. Tăng số thread tới mức CPU đạt 100% có thể làm tăng **tranh chấp khóa, bộ nhớ và latency** mà không nâng throughput.

**Thước đo phải bám nút thắt và mục tiêu người dùng**: latency, request/giây, số kết nối chờ, DB time, queue depth và CPU utilization nên được quan sát cùng nhau.

## 20. Chặn, đánh thức và đợi sự kiện

Một tác vụ không có công việc tính toán có thể:

- **Chặn trên I/O**: chờ tệp, socket hoặc thiết bị.
- **Chặn trên đồng bộ**: chờ mutex/condition variable/semaphore.
- **Ngủ theo timer**: chỉ đủ điều kiện lại sau mốc thời gian.
- **Chờ tiến trình/luồng khác**: join, wait, message.

Hệ điều hành cần kết nối **sự kiện hoàn tất** với thao tác **wakeup**.

### 20.1. Mô hình chờ socket

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant K as Kernel
    participant B as Thread B
    A->>K: recv(socket)
    Note over A: Blocked nếu chưa có dữ liệu và chế độ chặn
    K-->>B: Dispatcher chọn B ready
    Note over B: Dùng CPU thực hiện việc khác
    K-->>A: Socket có dữ liệu, wakeup A
    Note over A: Ready, chờ tới khi scheduler chọn
    K-->>A: A tiếp tục thực thi
~~~

Sơ đồ mô tả một **blocking socket** trong trường hợp chưa có dữ liệu. Với **nonblocking socket** hoặc API bất đồng bộ, hành vi có thể khác: syscall có thể trả ngay với trạng thái “chưa sẵn sàng” và một event loop quản lý việc đợi.

### 20.2. Spinning và blocking

Một luồng có thể liên tục kiểm tra:

~~~python
# Mã minh họa thiết kế KHÔNG NÊN dùng để chờ sự kiện lâu.
# while not condition_ready():
#     pass
~~~

Đây là **busy waiting**: luồng vẫn tiêu CPU dù chưa có việc hữu ích. Một cơ chế **blocking wait** để kernel đưa luồng ra khỏi ready/running thường tiết kiệm CPU hơn khi thời gian chờ đáng kể.

Tuy vậy **spinlock** có thể hợp lý trong một số đường đi kernel/ngắn, khi ngủ gây chi phí lớn hoặc không được phép. Không thể kết luận mọi vòng spin đều sai; phải xét ngữ cảnh, độ dài chờ và chính sách tiền nhiệm.

### 20.3. Wakeup không bảo đảm quyền chạy tức thì

Khi I/O kết thúc, luồng có thể mới chỉ được chuyển tới ready. Nếu CPU đang chạy tác vụ có độ ưu tiên cao hơn hoặc bị quota giới hạn, luồng vừa wake vẫn có thể đợi. Vì vậy **I/O latency** và **CPU scheduling latency** là hai thành phần khác nhau.

## 21. Event loop, async và coroutine không thay thế scheduler kernel

Một ứng dụng có thể chạy hàng nghìn tác vụ bất đồng bộ trên một hoặc vài **luồng OS**. Ví dụ một web server async xử lý nhiều request:

~~~python
import asyncio


async def fetch_example(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"{name}: done"


async def main() -> None:
    results = await asyncio.gather(
        fetch_example("A", 0.1),
        fetch_example("B", 0.2),
    )
    print(results)


if __name__ == "__main__":
    asyncio.run(main())
~~~

Trong ví dụ, `asyncio.sleep` **nhường quyền điều khiển cho event loop** để tác vụ khác tiến triển; nó không cố chiếm CPU và không đồng nghĩa tạo hai luồng OS.

### 21.1. Hai tầng lập lịch

~~~text
Kernel scheduler
    chọn: OS Thread X
        |
        v
User-space event loop chạy trên X
    chọn coroutine A hoặc B đang sẵn sàng
~~~

Kernel thường không trực tiếp nhìn thấy từng coroutine như một luồng schedulable riêng. Nó lập lịch **luồng mang event loop**; còn event loop/thư viện quyết định coroutine nào được tiếp tục tại điểm `await`.

### 21.2. CPU-bound làm nghẽn event loop

~~~python
async def bad_cpu_task() -> int:
    total = 0
    for i in range(20_000_000):
        total += i
    return total
~~~

Một hàm `async` **không tự nhường CPU** khi chạy vòng lặp không có `await`. Trong event loop đơn luồng, nó có thể làm những coroutine khác không được tiến triển kịp thời.

Có thể:

- Chuyển tính toán nặng sang **process pool** hoặc worker phù hợp.
- Dùng thư viện native có cơ chế thực thi khác theo runtime.
- Chia việc thành những đoạn ngắn có nhường quyền hợp lý khi semantics cho phép.

**Không nhầm** `async` với **song song đa lõi**. Concurrency ở mức ứng dụng và parallelism vật lý là những khái niệm riêng.

### 21.3. Thread, process và coroutine có chi phí khác nhau

Một thread OS thường cần stack và metadata kernel; process có thêm ranh giới địa chỉ/tài nguyên; coroutine có thể có trạng thái nhỏ hơn và được quản lý trong user space. Nhưng các con số overhead cụ thể phụ thuộc runtime, kích thước stack, tối ưu và môi trường.

Chọn mô hình đồng thời theo workload, khả năng cách ly và correctness, không chỉ theo số lượng task hỗ trợ trên quảng cáo.

## 22. Lập lịch trên nhiều lõi CPU

Khi có nhiều lõi, scheduler còn phải quyết định **tác vụ nào chạy trên lõi nào**.

~~~text
Thời gian:    0      2      4      6
Core 0:       |  A   |  A   |  C   |
Core 1:       |  B   |  B   |  D   |
~~~

Hai lõi có thể làm việc song song, nhưng việc phân phối chưa chắc đơn giản như “đẩy một nửa số thread sang lõi bên kia”.

### 22.1. Load balancing

Nếu Core 0 có 20 tác vụ ready, Core 1 không có gì, có thể chuyển một số tác vụ sang Core 1 để tận dụng tài nguyên. Nhưng việc di chuyển có chi phí:

- Warm cache và locality bị ảnh hưởng.
- Dữ liệu có thể nằm gần một NUMA node hơn node khác.
- Hai lõi có thể không có cùng năng lực hoặc mức tải.
- Một số tác vụ bị ràng buộc CPU affinity.

Scheduler phải cân bằng **sử dụng tài nguyên** và **chi phí migration**.

### 22.2. Global queue và per-CPU run queue

Hai kiểu thiết kế khái niệm:

| Kiểu | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Global ready queue** | Nhiều lõi lấy tác vụ từ một cấu trúc chung | Dễ hình dung fairness, nhưng có thể tăng contention |
| **Per-CPU run queue** | Mỗi lõi quản lý nhóm ready riêng, có cân bằng tải | Có thể cải thiện locality nhưng cần cơ chế migration/cân bằng |

Hệ điều hành hiện đại có thể kết hợp nhiều cấu trúc và **lớp lập lịch**. Đây là những **mô hình thiết kế**, không phải tuyên bố một OS cụ thể chỉ có một queue đơn giản.

### 22.3. Work stealing

Trong một số runtime/thread pool, worker rảnh có thể **lấy việc** từ hàng đợi của worker khác. Đây là ý tưởng **work stealing** ở mức runtime hoặc scheduler; không đồng nghĩa mọi kernel dùng cùng thuật toán cho các luồng OS.

Work stealing giúp cân bằng công việc khi độ dài task khó dự đoán, nhưng có chi phí khóa, locality và quản lý thứ tự tác vụ.

### 22.4. CPU logic, core vật lý và SMT

Nếu một CPU có 8 lõi và hỗ trợ 2 hardware thread mỗi lõi, OS có thể thấy 16 logical CPUs. Tuy nhiên, hai logical CPUs trên cùng lõi có thể chia sẻ execution units và cache. Vì vậy không thể lấy số CPU logic nhân thẳng với hiệu năng một lõi để dự đoán thông lượng.

## 23. CPU affinity, cache locality và NUMA

**CPU affinity** là chính sách ràng buộc hoặc ưu tiên tác vụ chạy trên một tập CPU nhất định theo khả năng và giao diện của OS.

### 23.1. Tại sao không di chuyển luồng liên tục?

Một luồng đang xử lý mảng lớn có thể có dữ liệu nằm trong cache của lõi mà nó vừa chạy. Nếu liên tục chuyển sang lõi khác, có thể cần **nạp lại dữ liệu** hoặc chịu chi phí liên kết bộ nhớ. Giữ luồng gần vị trí trước đó đôi khi giúp hiệu năng tốt hơn.

Nhưng **affinity quá chặt** có thể làm một lõi quá tải trong khi lõi khác rảnh. Không thể chọn “luôn pin” hoặc “luôn di chuyển” cho mọi workload.

### 23.2. NUMA

Trong hệ thống **Non-Uniform Memory Access (NUMA)**, chi phí truy cập bộ nhớ có thể khác nhau giữa vùng bộ nhớ gắn gần một nhóm CPU và vùng xa hơn.

~~~text
NUMA Node 0: CPU group A + memory A
NUMA Node 1: CPU group B + memory B

Thread trên CPU group A:
    đọc memory A có thể nhanh hơn đọc memory B
    (tùy cấu hình và loại truy cập)
~~~

Scheduler và bộ quản lý bộ nhớ cần phối hợp để giữ **task/data locality**, nhất là với ứng dụng dùng nhiều RAM hoặc có băng thông bộ nhớ cao.

### 23.3. Cache coherence và false sharing

Hai luồng trên hai lõi sửa hai biến khác nhau nhưng nằm **cùng cache line** có thể gây cache line liên tục di chuyển giữa các lõi, gọi là **false sharing** trong tình huống phù hợp.

Vì thế tổng CPU utilization cao chưa chắc throughput tốt. Có thể cần thay đổi **layout dữ liệu, đồng bộ và phân công tác vụ**, chứ không chỉ đổi mức priority.

## 24. Lock, scheduling và priority inversion

**Priority inversion** xảy ra khi một tác vụ ưu tiên cao bị trì hoãn vì tài nguyên đang do tác vụ ưu tiên thấp giữ, trong khi những tác vụ mức trung bình có thể làm tác vụ thấp không có cơ hội tiếp tục để nhả tài nguyên.

Ví dụ:

- **L**: ưu tiên thấp, đã khóa mutex M.
- **H**: ưu tiên cao, cần mutex M nên phải chờ L.
- **M**: ưu tiên trung bình, không cần mutex M nhưng liên tục ready.

~~~text
L giữ lock M
H thức dậy, cần lock M -> blocked
M chạy và tranh CPU, có thể thu hồi CPU của L
L không được chạy để nhả lock M
H dù ưu tiên cao vẫn bị kẹt vì lock M
~~~

### 24.1. Vì sao đây không chỉ là starvation thông thường?

H không thiếu CPU trực tiếp vì scheduler luôn chọn M thay H: H đang **blocked trên lock do L giữ**. Vấn đề nằm ở **quan hệ phụ thuộc qua tài nguyên** và cách ưu tiên tác động tới việc L được tiến triển.

### 24.2. Priority inheritance

Một cơ chế giảm inversion là **priority inheritance**: trong một số tình huống lock, tác vụ L đang giữ lock có thể tạm **thừa hưởng mức ưu tiên cao của H** để được chạy và giải phóng tài nguyên sớm hơn.

Cơ chế không tự xử lý:

- Deadlock do khóa nhiều tài nguyên sai thứ tự.
- Mọi dạng chờ phụ thuộc ngoài giao thức lock được hỗ trợ.
- Mọi trường hợp tranh chấp hoặc mất deadline.

Nó là một kỹ thuật được thiết kế cho **mô hình đồng bộ và scheduler cụ thể**.

### 24.3. Mutex, spinlock và condition variable

| Primitive | Ý tưởng | Điều cần chú ý |
| --- | --- | --- |
| **Mutex** | Cho phép một owner vào critical section | Khi tranh chấp có thể block; phải unlock đúng |
| **Spinlock** | Liên tục chờ ngắn khi lock bận | Tốn CPU trong lúc quay; không phù hợp chờ dài |
| **Condition variable** | Đợi một điều kiện thay đổi phối hợp với mutex | Dùng vòng lặp kiểm tra lại điều kiện, xử lý wakeup đúng |
| **Semaphore** | Đồng bộ bằng số lượng quyền/suất | Cần định nghĩa tài nguyên và cách release |

Một scheduler “công bằng” không tự làm chương trình tránh race condition hoặc deadlock. **Tính đúng đồng thời** cần được thiết kế riêng.

## 25. Lập lịch thời gian thực: deadline khác response nhanh

**Hệ thống thời gian thực** không nhất thiết có thời gian thực thi trung bình ngắn nhất; điều quan trọng là **đáp ứng giới hạn thời gian** đã được đặc tả.

Ví dụ:

- Điều khiển động cơ cần cập nhật mỗi 5 ms.
- Bộ thu âm cần cung cấp buffer trước khi thiết bị phát hết.
- Một bộ giám sát có deadline phát cảnh báo.

### 25.1. Hard và soft real-time

- **Hard real-time**: bỏ lỡ deadline có thể vi phạm yêu cầu an toàn/đúng đắn nghiêm trọng.
- **Soft real-time**: trễ deadline làm giảm chất lượng trải nghiệm hoặc hiệu suất, nhưng hệ thống có thể tiếp tục vận hành theo chính sách.

Ranh giới giữa các loại phải dựa vào **yêu cầu ứng dụng**; không suy chỉ từ việc ứng dụng “nghe nhạc” hay “nhúng”.

### 25.2. EDF — Earliest Deadline First

**EDF** thường chọn job sẵn sàng có **deadline tuyệt đối sớm nhất**. Khi một job có deadline sớm hơn xuất hiện, scheduler có thể thu hồi CPU từ job đang chạy theo chính sách EDF preemptive.

~~~text
Job A: deadline t=10
Job B: deadline t=7
Nếu cả hai ready và không có ràng buộc khác:
    EDF ưu tiên B
~~~

Trong **một số mô hình đơn bộ xử lý có khả năng preempt, job độc lập và chi phí lập lịch/khóa được bỏ qua**, EDF có những tính chất tối ưu về khả năng đáp ứng deadline. Không được suy rộng thành “EDF luôn bảo đảm mọi deadline trên mọi phần cứng và mọi tải”.

### 25.3. Rate-Monotonic Scheduling (RMS)

Đối với những tác vụ **định kỳ**, một chiến lược *fixed-priority* là ưu tiên tác vụ có **chu kỳ ngắn hơn** cao hơn, theo những giả định tiêu chuẩn.

Gọi:

- \(C_i\): thời gian CPU cần trong mỗi kỳ.
- \(T_i\): chu kỳ phát hành.

Mức tải CPU lý tưởng:

\[
U=\sum_{i=1}^{n}\frac{C_i}{T_i}.
\]

Ví dụ A cần 1 ms mỗi 5 ms, B cần 2 ms mỗi 10 ms:

\[
U=\frac15+\frac2{10}=0{,}4.
\]

Số 0,4 chỉ cho thấy **tổng nhu cầu CPU bằng 40%** trong mô hình. Nó **không tự chứng minh** đáp ứng tất cả deadline khi có blocking, interrupt, cache miss, jitter hoặc deadline khác chu kỳ.

### 25.4. Phân tích khả năng đáp ứng lịch

Với công việc thời gian thực cần xác định:

- Deadline tương đối và tuyệt đối.
- Worst-case execution time (**WCET**) với điều kiện đo/phân tích.
- Chu kỳ, jitter phát hành, thời điểm phóng thích.
- Thời gian blocked trên lock/I/O.
- Overhead interrupt, context switching và tác vụ hệ thống.
- Số lõi, mức ưu tiên và những cơ chế ngân sách CPU.

Sự kiện CPU đạt 40% utilization **không đồng nghĩa** mọi job chạy trong hạn nếu bất ngờ có critical section dài hoặc job không được đánh thức kịp.

## 26. Jitter, độ trễ wakeup và trải nghiệm người dùng

**Jitter** là sự thay đổi không mong muốn của thời điểm/sự kiện theo một đại lượng đã định, chẳng hạn:

- Khoảng thực tế giữa những lần callback chạy.
- Thời điểm một luồng được chạy so với thời điểm dự kiến.
- Khoảng trễ so với deadline định kỳ.

Trong audio, buffer phải được điền đủ trước lúc phần cứng cần; một lần trễ lớn có thể gây tiếng giật dù **latency trung bình** của ứng dụng thấp.

### 26.1. Phân rã độ trễ

Một yêu cầu có thể trải qua:

\[
\begin{aligned}
T_{\text{total}} \approx &\;T_{\text{network}}+
T_{\text{queue}}+
T_{\text{CPU}}\\
&+T_{\text{I/O/DB}}+
T_{\text{serialization}}+
T_{\text{other}}.
\end{aligned}
\]

Đây là phép phân rã **khái niệm**: các thành phần có thể chồng lấp trong hệ bất đồng bộ, và “queue” có thể là queue của ứng dụng, kernel, DB hoặc nhiều tầng.

### 26.2. p95/p99 quan trọng khi nào?

Một API có thời gian trả lời trung bình 20 ms nhưng 1% request mất 2 giây có thể tạo trải nghiệm rất khác API có mọi request gần 25 ms. Các percentile như p95/p99 giúp nhìn phần **đuôi phân bố**, nhưng cần đủ mẫu, cửa sổ đo phù hợp và phân biệt lỗi timeout.

Khi một request chậm, không nên đổ ngay lỗi cho scheduler kernel. Có thể phần lớn thời gian nằm ở **connection pool, lock, DB query hoặc mạng**.

## 27. Container, máy ảo và ngân sách CPU

Trong hệ thống cloud, ứng dụng có thể chạy trong **container** hoặc **virtual machine**. Điều này bổ sung các lớp điều phối:

- **Host kernel scheduler** chọn các luồng có quyền chạy trên CPU host.
- **Cgroup/container policy** có thể giới hạn hoặc quy định trọng số CPU cho nhóm tác vụ, tùy OS.
- **Hypervisor** (nếu có) lập lịch virtual CPU lên CPU vật lý.
- **Guest OS** trong VM có thể tự lập lịch thread lên vCPU mà nó nhìn thấy.

### 27.1. Một vCPU không đồng nghĩa một lõi vật lý dành riêng

Tùy loại máy ảo và chính sách nhà cung cấp, vCPU có thể **chia sẻ tài nguyên** với các VM khác hoặc được gắn với tài nguyên vật lý theo cấu hình khác nhau. Không thể suy “8 vCPU = 8 lõi vật lý độc quyền” nếu hợp đồng hạ tầng không nói như vậy.

### 27.2. CPU quota và throttling

Ví dụ một container được giới hạn tổng CPU time theo **quota trong kỳ**. Nếu nó dùng hết quota trước khi kỳ kết thúc, nó có thể bị **throttled** dù host còn những CPU logic chưa bận theo quan sát tổng.

~~~text
Host còn khả năng CPU
    nhưng
Container A đã dùng hết ngân sách trong kỳ
    -> một số task A không được chạy ngay
    -> latency tăng dù ứng dụng muốn tiến triển
~~~

Các trường hợp cụ thể phụ thuộc cơ chế cgroup, cấu hình và phiên bản OS. Không nên suy mọi độ trễ trong container đều do quantum của Round Robin.

### 27.3. “CPU 100%” cần biết mẫu số

100% trong biểu đồ của ứng dụng có thể là:

- Một logical CPU bận hoàn toàn.
- Toàn bộ quota dành cho container đã được dùng.
- Tỷ lệ chuẩn hóa trên tổng số lõi host.
- Tổng thời gian core-time của nhiều luồng theo công cụ.

Không so các con số CPU% từ hai nguồn đo nếu chưa biết **cách chúng chuẩn hóa**.

## 28. CPU scheduling không thay thế lựa chọn thuật toán

Một chương trình chạy thuật toán O(n²) với n lớn có thể tiêu CPU rất lâu. Scheduler có thể **chia thời gian CPU** công bằng hơn, nhưng không biến O(n²) thành O(n) chỉ bằng cách cho chương trình nhiều lượt chạy hơn.

### 28.1. Một ví dụ

~~~python
def count_matching_pairs(values: list[int]) -> int:
    count = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                count += 1
    return count
~~~

Đoạn mã có **O(n²)** phép so sánh trong trường hợp tổng quát. Nếu mục tiêu chỉ là đếm **số cặp bằng nhau**, ta có thể cân nhắc đếm tần suất rồi tính tổng \(\binom{c_v}{2}\) cho các giá trị v:

~~~python
from collections import Counter


def count_matching_pairs_fast(values: list[int]) -> int:
    frequency = Counter(values)
    return sum(c * (c - 1) // 2 for c in frequency.values())


assert count_matching_pairs([1, 1, 2, 2, 2]) == 4
assert count_matching_pairs_fast([1, 1, 2, 2, 2]) == 4
~~~

Với giá trị có thể băm và thao tác hash có chi phí giả định O(1) trung bình, cách thứ hai có thể đạt **O(n) thời gian kỳ vọng** và O(u) bộ nhớ bổ sung cho u giá trị phân biệt.

### 28.2. Độ phức tạp và scheduler giải những câu hỏi khác nhau

- **Thuật toán**: để hoàn thành bài toán cần bao nhiêu phép toán khi n tăng?
- **Scheduler**: những tác vụ cạnh tranh được chia cơ hội thực thi CPU thế nào?
- **Microarchitecture**: mỗi lệnh/mỗi đoạn xử lý có tốc độ thực tế thế nào?
- **Hệ thống**: bao nhiêu thời gian bị mất do I/O, khóa, mạng và bộ nhớ?

Khi một API chậm, cần **profile và đo thành phần thời gian** trước khi tăng priority, tăng số thread hoặc viết lại thuật toán.

## 29. Lập lịch và hàng đợi trong kiến trúc dịch vụ

Trong ứng dụng web hay hệ thống dữ liệu, từ “scheduler” có thể chỉ nhiều lớp khác nhau:

| Tầng | Đơn vị lập lịch | Ví dụ |
| --- | --- | --- |
| **Kernel CPU scheduler** | Luồng/tác vụ OS sẵn sàng thực thi | Thread của web server nhận CPU |
| **Runtime event loop** | Coroutine/callback đang ready | Task tiếp tục sau I/O |
| **Thread/process pool** | Việc trong hàng đợi worker | Chấm bài hoặc nén ảnh |
| **Message broker/queue consumer** | Thông điệp cần xử lý | Job báo cáo, gửi thông báo |
| **Job scheduler** | Công việc có lịch thời gian | Chạy batch hằng đêm |
| **Database query scheduler** | Truy vấn/tác vụ trong DB engine | Phân bổ worker và tài nguyên truy vấn |

### 29.1. Đừng coi các hàng đợi này là cùng một queue

Một HTTP request có thể đang:

1. Chờ trong load balancer.
2. Đợi được worker ứng dụng nhận.
3. Đợi một **luồng OS** có CPU.
4. Đợi kết nối DB trong pool.
5. Đợi DB thực hiện query.
6. Đợi phản hồi về client qua mạng.

Chỉ **bước 3** trực tiếp nói về kernel CPU scheduling, mặc dù CPU cũng có liên quan tới xử lý của những tầng khác.

### 29.2. Tăng số worker không luôn cải thiện throughput

Nếu một DB chỉ phục vụ được M truy vấn/giây theo cấu hình, thêm 1.000 worker API có thể khiến hàng đợi DB dài hơn, tăng context switching và dùng thêm RAM. Có lúc **giới hạn concurrency** và **backpressure** đem lại độ trễ ổn định hơn.

### 29.3. Bản đồ nguyên nhân khi latency tăng

~~~mermaid
flowchart TD
    A["API latency tăng"] --> B{"CPU của ứng dụng có bão hòa?"}
    B -- "Có" --> C["Profile code, quota, run queue, contention"]
    B -- "Không" --> D["Đo I/O, network, DB, locks, app queue"]
    C --> E["Xác định nút thắt thực tế"]
    D --> E
    E --> F["Đổi thuật toán / tài nguyên / giới hạn hoặc lịch"]
    F --> G["Đo lại cùng workload"]
~~~

Sơ đồ chỉ minh họa **cách đặt giả thuyết**. Ngay cả khi CPU tổng không bão hòa, một core đơn hoặc một event loop vẫn có thể quá tải, nên cần quan sát đúng granularity.

## 30. Mô phỏng FCFS và Round Robin bằng Python

Để hiểu rõ quyết định lập lịch, ta có thể **mô phỏng thời gian**. Mô phỏng dưới đây:

- Dùng **thời gian nguyên**, mỗi đơn vị tượng trưng cho một đơn vị CPU.
- Có **một CPU**, mọi job chỉ cần CPU và không blocked trên I/O.
- Không có chi phí chuyển ngữ cảnh và không có interrupt bất thường.
- FCFS chạy hết burst một job trước khi sang job tiếp theo.
- Round Robin có quantum số nguyên dương; job mới đến trong lượt chạy được đưa vào cuối queue theo thứ tự arrival/ID **trước khi job đang chạy bị đưa lại vào queue** tại mốc hết lượt.
- Kết quả là **các đoạn thực thi** và metric cho từng job.

Đây là **một mô hình học thuật**, không phải mã cài đặt scheduler kernel và không dùng để đo trực tiếp hiệu năng CPU thực.

### 30.1. Kiểu dữ liệu đầu vào và kiểm tra hợp đồng

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    name: str
    arrival: int
    burst: int


JOBS = [
    Job("P1", 0, 8),
    Job("P2", 1, 4),
    Job("P3", 2, 2),
]


def validate_jobs(jobs: list[Job]) -> list[Job]:
    if not jobs:
        raise ValueError("Cần ít nhất một job")

    names = set()
    for job in jobs:
        if not isinstance(job, Job):
            raise TypeError("Mỗi phần tử phải là Job")
        if not job.name or job.name in names:
            raise ValueError("Tên job phải khác rỗng và duy nhất")
        if type(job.arrival) is not int or job.arrival < 0:
            raise ValueError("arrival phải là số nguyên không âm")
        if type(job.burst) is not int or job.burst <= 0:
            raise ValueError("burst phải là số nguyên dương")
        names.add(job.name)

    return sorted(jobs, key=lambda j: (j.arrival, j.name))
~~~

**Giải thích thiết kế:** `Job` chứa những thuộc tính bắt buộc, còn `validate_jobs` từ chối thời điểm âm, burst bằng 0 và tên trùng. Dùng `type(... ) is int` tránh nhận giá trị Boolean của Python như số nguyên.

### 30.2. Tính metric từ một lịch đã hoàn tất

Một đoạn lịch có dạng:

~~~text
(start, end, job_name)
Ví dụ: (0, 2, "P1")
~~~

Hàm sau nhận các đoạn và tính các chỉ số trong mô hình một CPU burst không có I/O:

~~~python
def summarize(jobs: list[Job], segments):
    by_name = {job.name: job for job in jobs}
    first_start = {}
    completion = {}
    cpu_used = {job.name: 0 for job in jobs}

    for start, end, name in segments:
        if name not in by_name or end <= start:
            raise ValueError("Segment không hợp lệ")
        if start < by_name[name].arrival:
            raise ValueError("Job chạy trước khi đến")
        first_start.setdefault(name, start)
        completion[name] = end
        cpu_used[name] += end - start

    metrics = {}
    for job in jobs:
        if job.name not in completion:
            raise ValueError("Job chưa hoàn tất")
        if cpu_used[job.name] != job.burst:
            raise ValueError("CPU time không khớp burst")

        turnaround = completion[job.name] - job.arrival
        waiting = turnaround - job.burst
        response = first_start[job.name] - job.arrival
        metrics[job.name] = {
            "complete": completion[job.name],
            "turnaround": turnaround,
            "waiting": waiting,
            "response": response,
        }

    return metrics
~~~

Hàm này giả định **lịch đầu vào đã được tạo theo thứ tự hợp lệ**. Nó không kiểm tra mọi lỗi như hai segment chồng lấn trên một CPU hoặc mỗi job chạy đồng thời. Để xác thực mô phỏng nghiêm ngặt hơn, cần thêm kiểm tra `start >= end` của segment trước, thời điểm không âm và các điều kiện của chính sách.

### 30.3. Bộ lập lịch FCFS

~~~python
def schedule_fcfs(jobs: list[Job]):
    ordered = validate_jobs(jobs)
    time = 0
    segments = []

    for job in ordered:
        # Nếu chưa có job ready, CPU có thể rảnh.
        time = max(time, job.arrival)
        end = time + job.burst
        segments.append((time, end, job.name))
        time = end

    return segments, summarize(ordered, segments)
~~~

Khi chỉ có một CPU, FCFS phải đợi job mới đến nếu queue rỗng; do đó `time = max(time, job.arrival)` cho phép xuất hiện khoảng **idle** giữa các job.

### 30.4. Bộ lập lịch Round Robin

~~~python
def schedule_rr(jobs: list[Job], quantum: int):
    ordered = validate_jobs(jobs)
    if type(quantum) is not int or quantum <= 0:
        raise ValueError("quantum phải là số nguyên dương")

    remaining = {job.name: job.burst for job in ordered}
    ready = deque()
    segments = []
    time = 0
    next_index = 0
    completed = 0
    total = len(ordered)

    def enqueue_arrivals(now: int):
        nonlocal next_index
        while (
            next_index < total
            and ordered[next_index].arrival <= now
        ):
            ready.append(ordered[next_index].name)
            next_index += 1

    while completed < total:
        if not ready:
            # Khi không ai ready, tiến thẳng tới job sẽ đến tiếp.
            if next_index >= total:
                raise AssertionError("Không còn job để chạy")
            time = max(time, ordered[next_index].arrival)
            enqueue_arrivals(time)

        name = ready.popleft()
        used = min(quantum, remaining[name])
        end = time + used
        segments.append((time, end, name))
        remaining[name] -= used
        time = end

        # Xếp job mới đến TRƯỚC job vừa dùng xong quantum.
        enqueue_arrivals(time)
        if remaining[name] > 0:
            ready.append(name)
        else:
            completed += 1

    return segments, summarize(ordered, segments)
~~~

Hàm `enqueue_arrivals` thêm những job có `arrival <= time` theo thứ tự đã sắp. Khi một lượt kết thúc, chương trình thêm arrivals trước rồi mới requeue job đang chạy. Đây chính là **quy tắc hòa** đã công bố cho RR.

### 30.5. Đối chiếu với bảng Gantt

~~~python
fcfs_segments, fcfs_stats = schedule_fcfs(JOBS)
assert fcfs_segments == [
    (0, 8, "P1"),
    (8, 12, "P2"),
    (12, 14, "P3"),
]
assert [fcfs_stats[name]["waiting"] for name in ("P1", "P2", "P3")] == [
    0, 7, 10
]

rr_segments, rr_stats = schedule_rr(JOBS, quantum=2)
assert rr_segments == [
    (0, 2, "P1"),
    (2, 4, "P2"),
    (4, 6, "P3"),
    (6, 8, "P1"),
    (8, 10, "P2"),
    (10, 12, "P1"),
    (12, 14, "P1"),
]
assert [rr_stats[name]["waiting"] for name in ("P1", "P2", "P3")] == [
    6, 5, 2
]
assert [rr_stats[name]["response"] for name in ("P1", "P2", "P3")] == [
    0, 1, 2
]
assert sum(job.burst for job in JOBS) == 14
~~~

Các `assert` là **mã để người học chạy và mở rộng**, không phải tuyên bố rằng bài viết đã chạy kiểm thử tự động. Kết quả được suy ra thủ công từ timeline và hợp đồng của mô hình.

### 30.6. Độ phức tạp của mô phỏng

Giả sử có n job và tổng số lượt quantum được cấp là k:

- Sắp xếp arrivals: **O(n log n)**.
- FCFS sau sắp xếp: **O(n)**.
- RR sau sắp xếp: **O(n + k)** cho các thao tác queue trong mô hình có `deque` O(1) khấu hao cho append/popleft.
- Bộ nhớ quản lý job: **O(n)**, chưa tính danh sách lưu kết quả.
- Ghi lại từng đoạn `segments`: **O(k)** dung lượng trong RR.

Nếu q rất nhỏ, k có thể lớn so với n. Độ phức tạp của **mô phỏng** không đồng nghĩa độ phức tạp chính xác của một scheduler kernel sản xuất; hệ thống thật có nhiều mức ưu tiên, core, timeout, wakeup và những cấu trúc dữ liệu khác.

## 31. Các trường hợp biên của mô phỏng

Không chỉ thử bộ dữ liệu P1/P2/P3. Một công cụ học thuật nên kiểm tra thêm:

### 31.1. Một job duy nhất

~~~python
one = [Job("A", 0, 5)]
segments, stats = schedule_rr(one, quantum=2)
assert segments == [
    (0, 2, "A"),
    (2, 4, "A"),
    (4, 5, "A"),
]
assert stats["A"]["waiting"] == 0
assert stats["A"]["response"] == 0
~~~

Trong một hệ thật, nếu không ai khác ready, có thể **không cần context switch sang tác vụ khác** ở mỗi ranh giới quantum dù mô phỏng vẫn tách thành các đoạn.

### 31.2. CPU có khoảng rảnh

~~~python
late = [
    Job("A", 3, 2),
    Job("B", 10, 1),
]
segments, stats = schedule_fcfs(late)
assert segments == [(3, 5, "A"), (10, 11, "B")]
assert stats["A"]["waiting"] == 0
assert stats["B"]["waiting"] == 0
~~~

CPU rảnh ở 0–3 và 5–10. Nếu đo utilization trong khoảng **0–11** thì CPU bận 3/11; nếu đo trên cửa sổ 3–11 thì con số khác. **Luôn công bố cửa sổ đo**.

### 31.3. Quantum không hợp lệ

~~~python
try:
    schedule_rr(JOBS, quantum=0)
except ValueError:
    pass
else:
    raise AssertionError("Quantum 0 phải bị từ chối")
~~~

### 31.4. Có arrivals đúng lúc hết quantum

Trong bộ dữ liệu gốc, P3 đến t=2 **đúng khi quantum của P1 kết thúc**. Nếu đưa P1 về cuối queue **trước** khi thêm P3, lịch RR có thể khác. Khi viết mô phỏng hay giải bài thi, phải chỉ rõ **chính sách xử lý sự kiện đồng thời**.

### 31.5. Không có định nghĩa tuyệt đối cho “thời điểm hoàn thành”

Trong mô hình, một job chạy từ t=10 tới t=12 hoàn thành tại **t=12**. Thời lượng là 2, không phải 3. Nhầm đoạn thời gian nửa mở \([10,12)\) với việc đếm cả hai đầu mút sẽ tạo lỗi tính burst.

### 31.6. Cần kiểm tra những gì trước khi tin một bộ mô phỏng?

- Không cho job chạy trước arrival.
- Một CPU chỉ chạy **một** job tại một thời điểm.
- Tổng thời gian mỗi job được cấp CPU bằng burst.
- Mọi job hoàn tất hoặc có điều kiện phát hiện deadlock/không thể tiến triển.
- Không có đoạn có thời lượng âm/0 ngoài ý muốn.
- Có chính sách rõ khi arrival/quantum trùng thời điểm.
- Xử lý khoảng idle nếu không có job ready.
- Kết quả tính metric không đếm thời gian blocked như waiting ready.

## 32. Case study: API học tập chậm dù CPU không đầy

Một dịch vụ nhận bài nộp có các bước:

~~~text
HTTP nhận request
  -> xác thực
  -> kiểm tra JSON
  -> truy vấn DB xem bài còn mở
  -> ghi submission
  -> trả response
~~~

Giả sử:

- CPU ứng dụng chỉ dùng 30% theo một cách đo nhất định.
- p99 latency tăng từ 100 ms lên 2 giây.
- Nhiều request chờ kết nối DB.

### 32.1. Điều không nên làm đầu tiên

Không nên kết luận ngay “scheduler đang chia CPU không tốt” rồi tăng priority của ứng dụng hoặc tạo thêm hàng nghìn thread. Nếu nút thắt là **connection pool/DB**, việc thêm concurrency có thể tăng hàng đợi và dùng nhiều RAM mà **không làm DB nhanh hơn**.

### 32.2. Điều cần đo

| Vị trí | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| Web server | Request queue depth, pending tasks | Job đợi ở tầng ứng dụng bao lâu? |
| Kernel/CPU | Run queue delay, per-core utilization | Luồng ready có được CPU kịp không? |
| Runtime | Event loop lag, thread pool utilization | Có task CPU-bound chặn loop không? |
| DB pool | Wait time, số connection đang dùng | Có hết connection rảnh không? |
| Database | Query latency, lock wait, I/O wait | Query nào chậm, có lock contention? |
| Network | RTT, retransmission, timeout | Trễ có nằm ngoài tiến trình không? |

### 32.3. Một hướng khắc phục có căn cứ

Nếu đo cho thấy phần lớn thời gian ở DB:

- Tối ưu câu truy vấn và chỉ mục phù hợp.
- Giảm số round-trip qua mạng.
- Đặt giới hạn concurrency và cơ chế backpressure.
- Điều chỉnh pool theo năng lực thực tế của DB.
- Kiểm tra giao dịch giữ lock quá lâu.

Sau thay đổi, đo lại **cùng workload**. Chỉ khi thấy thời gian chờ CPU tăng đáng kể mới cân nhắc sâu chính sách CPU, quota hoặc cách chia worker theo core.

## 33. Case study: audio real-time bị giật dù độ trễ trung bình thấp

Một ứng dụng phát audio cần chuẩn bị buffer mỗi 10 ms. Giả sử:

- Thời gian xử lý CPU trung bình một buffer chỉ 1 ms.
- Thi thoảng thread audio phải đợi lock lâu, bị wake trễ hoặc bị cạnh tranh CPU.
- Một vài buffer tới thiết bị sau deadline, gây tiếng giật.

### 33.1. Vì sao chỉ đo “CPU 10%” chưa đủ?

CPU trung bình thấp không bảo đảm thread được **chạy đúng thời điểm**. Một lần chậm 15 ms có thể vi phạm deadline 10 ms dù 99 lần khác chạy rất nhanh.

### 33.2. Hướng thiết kế

- Giảm hoặc loại blocking I/O trong đường đi quan trọng.
- Tránh lock không có giới hạn thời gian chờ trong audio callback.
- Ưu tiên cấu trúc dữ liệu và vùng cấp phát có latency dự đoán được.
- Kiểm soát số task chạy nền và tình trạng CPU throttling.
- Đo **jitter, wakeup latency và deadline misses** theo phần cứng thực.
- Dùng cơ chế lập lịch thời gian thực **chỉ khi hệ thống cho phép và đội ngũ hiểu rủi ro**; ưu tiên cao có thể làm tác vụ hệ thống khác thiếu CPU nếu dùng sai.

### 33.3. Lập lịch và dữ liệu âm thanh

Ngay cả khi deadline đạt, dữ liệu audio sai định dạng hoặc thiếu mẫu vẫn gây lỗi. Lập lịch là **một phần** của tính đúng; dữ liệu, buffering, đồng bộ và thiết bị cũng phải được thiết kế phù hợp.

## 34. Quy trình điều tra vấn đề lập lịch trong thực tế

Khi ứng dụng chậm hoặc giật, nên theo một trình tự có bằng chứng:

1. **Xác định hiện tượng người dùng thấy:** độ trễ, tốc độ batch, frame drop, deadline miss.
2. **Xác định phạm vi:** một tiến trình, một luồng, một core, một container hay cả host?
3. **Ghi cửa sổ thời gian:** lúc tải cao, lúc khởi động hay sau khi chạy lâu.
4. **Phân rã thời gian:** CPU running, ready waiting, blocked I/O, lock waiting, application queue.
5. **Kiểm tra per-core utilization và quota:** tránh đọc nhầm CPU% tổng.
6. **Kiểm tra tác vụ CPU-bound:** profiler, thuật toán, vòng lặp, event loop.
7. **Kiểm tra blocking:** DB, disk, network, lock, condition variable.
8. **Kiểm tra migration/cache/NUMA** nếu workload lớn và dữ liệu nhạy locality.
9. **Kiểm tra priority/deadline** nếu vấn đề liên quan tác vụ nhạy thời gian.
10. **Thay một giả định hoặc một tham số có kiểm soát**, rồi đo lại.
11. **Lưu rõ bản cấu hình và bằng chứng**, tránh quy kết từ một biểu đồ CPU duy nhất.

### 34.1. Phân biệt những chỉ số nghe giống nhau

| Thuật ngữ | Đo cái gì? | Không nên hiểu là |
| --- | --- | --- |
| **CPU time** | Tổng thời gian thực sự được CPU thực hiện theo định nghĩa công cụ | Wall-clock latency của request |
| **Wall time** | Thời gian trôi qua giữa hai mốc | Chỉ thời gian CPU bận |
| **Run-queue wait** | Thời gian ready mà chưa được cấp CPU | Thời gian chờ mạng/DB |
| **I/O wait** | Thời gian chờ ngoại vi theo công cụ/định nghĩa | Luôn là CPU bị lỗi |
| **Context switches** | Số lần chuyển theo loại đo | Mọi lần timer interrupt |
| **Thread count** | Số luồng được tạo/tồn tại | Số lõi đang chạy song song |
| **Load average** | Chỉ số tải theo định nghĩa OS, thường tổng hợp nhiều trạng thái | Luôn đúng bằng số tác vụ đang running |
| **CPU throttling** | Hạn chế chạy do budget/quota | Chắc chắn vì máy vật lý hết CPU |

### 34.2. Công cụ chỉ có ý nghĩa trong môi trường cụ thể

Trên hệ điều hành khác nhau, những nguồn thông tin có thể gồm:

- System monitor/task manager và profiler.
- Tracing kernel/performance counters theo quyền được cấp.
- Runtime profiler cho thread, lock, coroutine và GC.
- Metrics container/orchestrator.
- Tracing phân tán qua các tầng API và DB.

Không cần ghi nhớ một câu lệnh duy nhất để hiểu bài. Quan trọng là **biết đại lượng muốn đo, công cụ đo ở tầng nào và giả định nào đi kèm số liệu**.

## 35. Những ngộ nhận thường gặp

| Ngộ nhận | Điều cần sửa |
| --- | --- |
| “Có nhiều tiến trình thì chúng đều chạy cùng lúc trên một lõi” | Một lõi thông thường xen kẽ các tác vụ; parallelism cần tài nguyên thực thi đồng thời |
| “Một chương trình tương đương một luồng” | Tiến trình có thể có nhiều luồng; runtime có coroutine |
| “Blocked cũng nằm ready chờ CPU” | Blocked chờ một sự kiện; ready mới đủ điều kiện cạnh tranh CPU |
| “Mọi timer interrupt đều context switch” | Kernel có thể cho tác vụ cũ tiếp tục |
| “Mọi syscall đều chuyển sang tiến trình khác” | Có thể vào kernel rồi trả về cùng luồng |
| “Context switch là copy toàn bộ RAM” | Chủ yếu lưu/khôi phục trạng thái cần thiết; không gian địa chỉ vẫn được quản lý |
| “Quantum = tần số CPU” | Quantum là khoảng cấp CPU, clock frequency là chu kỳ phần cứng |
| “RR luôn cho turnaround trung bình thấp nhất” | Phụ thuộc dữ liệu; SRTF thường có ưu thế trong một số mô hình biết burst |
| “SJF chọn được job chưa đến” | Chỉ được xét job đã ready |
| “SRTF biết trước CPU burst thật” | OS thực thường phải dự đoán hoặc dùng heuristic |
| “Mọi thuật toán ưu tiên đều công bằng” | Có thể starvation, priority inversion |
| “Wakeup đồng nghĩa running ngay” | Thường wakeup chỉ đưa task về ready |
| “Async tự động tạo nhiều lõi CPU” | Coroutine có thể chia một luồng OS |
| “Nhiều thread luôn làm throughput tăng” | Có thể tăng contention, context switches và RAM |
| “Hai vCPU là hai lõi vật lý độc quyền” | Tùy hạ tầng và chính sách cấp phát |
| “CPU tổng 50% nghĩa mọi core còn rảnh một nửa” | Có thể một core đã bão hòa và core khác rảnh |
| “CPU utilization cao bảo đảm API nhanh” | Latency còn phụ thuộc queue, I/O, lock và lịch |
| “Priority cao có quyền truy cập dữ liệu cao hơn” | Lập lịch và phân quyền là hai cơ chế riêng |
| “Có atomic thì mọi race/deadlock biến mất” | Tính đúng đồng thời cần xem cả bất biến và thứ tự |
| “EDF luôn đảm bảo deadline nếu CPU dưới 100%” | Chỉ có tính chất xác định dưới các giả định về task, WCET, blocking, overhead |
| “Cứ tăng priority là giải được audio dropout” | Có thể do lock, I/O, GC, quota hoặc phần cứng |
| “Context switch count cao chắc chắn là lỗi” | Phải xét workload, thời gian, chính sách và chi phí thực tế |
| “Tăng số worker giúp DB trả nhanh hơn” | Có thể làm tăng hàng đợi và contention nếu DB là nút thắt |

## 36. Bài tập tự luyện

### Bài 1 — Phân biệt ba khái niệm

Giải thích sự khác nhau giữa chương trình trên đĩa, tiến trình đang chạy và luồng. Một tiến trình có thể có nhiều luồng không? Kernel thường chọn đơn vị nào để cấp CPU?

### Bài 2 — Trạng thái ready và blocked

Một tác vụ đang chờ đọc từ socket, một tác vụ vừa được đánh thức vì dữ liệu mạng đến và một tác vụ đang chạy phép nhân ma trận. Hãy phân loại trạng thái và giải thích cái nào đang cạnh tranh CPU.

### Bài 3 — Timer và context switch

Vì sao timer interrupt không luôn tạo chuyển ngữ cảnh sang tác vụ khác? Hãy cho tình huống kernel có thể cho thread đang chạy tiếp tục.

### Bài 4 — Lần vết FCFS

Với P1(0,8), P2(1,4), P3(2,2), hãy lập biểu đồ Gantt FCFS và tính waiting/turnaround/response từng job trước khi đối chiếu phần 11.

### Bài 5 — SJF và thời điểm đến

Vì sao SJF không thể chọn P3 ở t=0 dù P3 có CPU burst ngắn nhất? Nếu cả ba job đều đến tại t=0, lịch SJF sẽ đổi như thế nào?

### Bài 6 — SRTF

Hãy chỉ ra các mốc **1, 2, 4 và 7** trong lịch SRTF. Tại sao P1 bị preempt ở t=1 và P2 bị preempt ở t=2?

### Bài 7 — RR với quantum 2

Tự vẽ queue ready sau từng mốc t=2,4,6,8,10,12. Vì sao P3 đến đúng t=2 được xếp trước P1 vừa hết quantum theo quy tắc của bài?

### Bài 8 — So sánh hai quantum

Giữ nguyên ba job, hãy thử RR với q=1 và q=4. Tính số lần job thay đổi giữa các đoạn liên tiếp và các metric. Khi q lớn hơn mọi burst, RR tiến gần chính sách nào?

### Bài 9 — FCFS convoy effect

Một job CPU burst 100 đến t=0, theo sau bởi 10 job mỗi job burst 1. Giải thích vì sao FCFS có thể cho response time kém với các job ngắn.

### Bài 10 — Phản ví dụ cho công thức waiting đơn giản

Tác vụ A chạy CPU 0–2, blocked chờ I/O 2–7 rồi chạy CPU 7–8. Tính turnaround, CPU time, blocked time và ready waiting. Vì sao `turnaround − CPU time` không tự bằng ready waiting?

### Bài 11 — Metric không giống nhau

Một job chạy ngay khi đến nhưng hoàn tất sau 30 đơn vị. Response time bằng bao nhiêu? Turnaround time bằng bao nhiêu? Vì sao không thể gọi cả hai là “thời gian phản hồi” một cách mơ hồ?

### Bài 12 — Starvation và aging

Hãy tạo ví dụ những job ưu tiên cao liên tục đến khiến job ưu tiên thấp chờ rất lâu. Mô tả một cơ chế aging có thể giảm rủi ro và một giới hạn của nó.

### Bài 13 — MLFQ

Trong MLFQ giả định với quantum Q0=1, Q1=2, Q2=4, hãy mô tả số lần một CPU-bound job có thể dùng hết quantum trước khi xuống Q2. Một task thường yield sớm có thể được hưởng lợi theo những cách nào?

### Bài 14 — Fairness có trọng số

Hai job luôn ready có trọng số 3 và 1. Trong mô hình lý tưởng, sau khi phân chia 40 ms CPU thì lượng CPU kỳ vọng của mỗi job là bao nhiêu? Điều này có đảm bảo mỗi khoảng 4 ms cũng đúng tỷ lệ 3:1 không?

*Đối chiếu:* Tổng 40 ms cho A=30 ms và B=10 ms trong mô hình chia tỷ lệ lý tưởng dài hạn; không bảo đảm phân bố đúng từng khoảng ngắn.

### Bài 15 — Concurrency vs parallelism

Một event loop dùng một thread chạy 1.000 coroutine có phải 1.000 thread OS không? Tại sao một vòng lặp tính toán dài không có điểm `await` có thể làm các coroutine khác chậm?

### Bài 16 — Lập lịch đa lõi

Một core có 20 tác vụ ready, core khác rảnh. Đưa một nửa tác vụ sang core rảnh có thể lợi gì và hại gì? Hãy nêu **load balancing**, **affinity**, **cache locality**.

### Bài 17 — NUMA

Tại sao chạy một luồng trên core xa vùng RAM chứa dữ liệu của nó có thể làm tăng latency? Có nên pin mọi luồng vào một core để tránh migration không?

### Bài 18 — Priority inversion

Mô tả thứ tự L giữ mutex, H cần mutex, M chạy CPU. Vì sao H có ưu tiên cao nhưng vẫn chờ lâu? Priority inheritance giúp gì và không giúp gì?

### Bài 19 — Deadline định kỳ

Tác vụ A cần 1 ms mỗi 5 ms và B cần 2 ms mỗi 10 ms. Tính \(U\). Vì sao kết quả 0,4 không tự chứng minh an toàn thời gian thực nếu một lock có thể bị giữ trong 20 ms?

### Bài 20 — Thông lượng và latency

Hai server có throughput 100 request/giây như nhau nhưng server A có p99=100 ms, server B có p99=2 s. Điều gì khiến trải nghiệm khác? Chỉ metric CPU utilization đã đủ chưa?

### Bài 21 — Container quota

Một container hết quota CPU trong kỳ nhưng host tổng thể chưa bão hòa. Ứng dụng có thể bị trì hoãn không? Hãy phân biệt **CPU throttling** và **thread bị blocked trên DB**.

### Bài 22 — Tối ưu sai lớp

Một API có thời gian CPU 5 ms nhưng thời gian đợi DB 300 ms. Nếu tăng priority của thread API, liệu latency giảm nhiều không? Những chỉ số cần đo trước khi kết luận?

### Bài 23 — Độ phức tạp thuật toán và lịch CPU

Đoạn code so sánh mọi cặp trong một danh sách có O(n²) thao tác. RR có thể thay đổi bậc độ phức tạp thành O(n) không? Kể tên một cách giảm bậc thao tác cho bài đếm cặp bằng nhau.

### Bài 24 — Hoàn thiện simulator

Bổ sung `schedule_srtf` cho chương trình Python ở phần 30. Cho mỗi bước thời gian nguyên, chọn job ready có **remaining burst nhỏ nhất**, tie theo arrival/ID; gộp các đoạn liên tiếp cùng job khi lưu lịch. Đối chiếu:

~~~text
[(0,1,P1),(1,2,P2),(2,4,P3),(4,7,P2),(7,14,P1)]
~~~

và waiting `[6,2,0]` cho P1/P2/P3. Ghi rõ giới hạn của mô phỏng theo đơn vị thời gian nguyên.

### Bài 25 — Kiểm tra trường hợp rảnh

Với A đến 3, burst 2 và B đến 10, burst 1, vẽ Gantt có đoạn idle. CPU bận bao nhiêu phần trăm trong cửa sổ t=0 tới t=11? Nếu chỉ đo từ t=3 tới t=11 thì kết quả có khác không?

*Đối chiếu:* CPU busy=3, utilization cửa sổ 0–11 là \(3/11\approx27{,}27\%\); cửa sổ 3–11 là \(3/8=37{,}5\%\).

### Bài 26 — Chọn chính sách

Đề xuất phương pháp lập lịch phù hợp hơn cho ba trường hợp khác nhau: một máy tính để bàn có tác vụ tương tác; một hệ thống batch có burst gần như biết trước; một bộ điều khiển có deadline. Nêu **giả định**, điều cần đo và vì sao không có một lựa chọn tối ưu cho tất cả.

### Bài 27 — Phân tích quan sát vận hành

Một biểu đồ báo “CPU 100%” và “latency cao”. Hãy đặt ít nhất sáu câu hỏi về **mẫu số CPU%, run-queue wait, blocked I/O, lock, quota, per-core load** trước khi đề xuất tăng số worker.

### Bài 28 — Thiết kế phản ví dụ

Hãy bác bỏ từng nhận định bằng một tình huống cụ thể:

1. “Bị wakeup thì chắc chắn chạy ngay.”
2. “Chạy nhiều thread luôn nhanh hơn.”
3. “Quantum càng nhỏ càng tốt.”
4. “Có atomic increment là mọi giao dịch đúng.”
5. “CPU utilization cao đồng nghĩa ứng dụng đáp ứng tốt.”

## 37. Checklist ghi nhớ và áp dụng

1. **Tác vụ nào được lập lịch?** Process, kernel thread hay coroutine thuộc runtime?
2. **Có bao nhiêu lõi/hardware thread?** Đang xét một CPU hay nhiều CPU?
3. **Task đang ready, running hay blocked?** Đừng tính thời gian I/O wait thành ready wait.
4. **Ai chọn tác vụ?** Kernel scheduler, event loop, worker pool hay job queue?
5. **Chính sách có preemption không?** Khi nào task nhường hoặc bị thu hồi?
6. **Quantum và tie-breaking là gì?** Có arrivals đúng mốc hết lượt không?
7. **Context switch lưu gì?** Register, PC, stack pointer, memory context khi cần; không sao chép toàn RAM.
8. **Có phân biệt interrupt/syscall/mode switch với task switch không?**
9. **Metric nào đang tối ưu?** Waiting, turnaround, response, throughput, fairness hay deadline?
10. **Có ghi các giả định không?** Một CPU, CPU burst, I/O, overhead, cách tính thời gian?
11. **Có vẽ Gantt với mốc số cụ thể không?** Không dựa vào chiều rộng ký tự.
12. **Có kiểm tra công thức metric cho mỗi job không?** `complete − arrival − burst` chỉ đúng với mô hình tương ứng.
13. **Có rủi ro starvation không?** Priority, SJF/SRTF và biện pháp aging/boost.
14. **Có priority inversion hoặc deadlock do lock không?** Scheduler không thay thế đồng bộ.
15. **Đã xét I/O-bound và CPU-bound chưa?** Giảm busy waiting, xử lý wakeup và backpressure.
16. **Async có đang block event loop không?** Coroutine không tự tạo đa lõi CPU.
17. **Đa lõi có locality và migration cost không?** Affinity, cache, NUMA, SMT.
18. **Deadline được phân tích với WCET và blocking chưa?** Không suy chỉ từ CPU average.
19. **Container/VM có quota hoặc contention không?** CPU% phải có mẫu số rõ.
20. **Nút thắt thật là CPU hay DB/network/lock?** Profile trước khi chỉnh priority và worker count.
21. **Có kiểm thử từng chính sách trên cùng workload không?** Sự khác nhau phải có bằng chứng.
22. **Có tách kết luận mô phỏng khỏi hệ điều hành thực không?** Chính sách scheduler thay đổi theo OS và phiên bản.

## Ghi nhớ

- **Lập lịch CPU** quyết định đơn vị thực thi **ready** nào được sử dụng CPU; **chuyển ngữ cảnh** bảo toàn và khôi phục trạng thái cần thiết để nhiều tác vụ có thể tiến triển. Không phải mọi interrupt hoặc syscall đều gây chuyển tác vụ.
- **Ready khác blocked**. Tác vụ ready chờ CPU, tác vụ blocked chờ điều kiện/I/O. Wakeup thường chuyển blocked sang ready, **không bảo đảm chạy tức thì**.
- **Concurrency khác parallelism**: một lõi có thể xen kẽ các tác vụ; nhiều lõi mới tạo khả năng chạy song song. Coroutine user-space và kernel thread còn là hai cấp lập lịch khác nhau.
- **FCFS, SJF, SRTF, RR, priority và MLFQ** có mục tiêu và đánh đổi khác nhau. Không có thuật toán tối ưu mọi mặt; SRTF có thể giảm chờ trung bình trong mô hình biết burst nhưng thiếu fairness và thông tin chính xác ngoài đời thực.
- **Waiting, turnaround, response, throughput, utilization, fairness và deadline** đo những điều khác nhau. Cần khai báo mô hình, điều kiện I/O, cửa sổ thời gian và cách xử lý quantum.
- **Quantum nhỏ** có thể giúp đáp ứng nhưng tăng overhead; quantum lớn giảm số lượt switch nhưng có thể tạo độ trễ cho job tương tác. Chi phí switch không chỉ gồm lưu/khôi phục register mà còn có ảnh hưởng cache và locality.
- **Priority, aging và priority inheritance** giải quyết những vấn đề khác nhau; scheduler không tự xử lý deadlock, race condition hoặc tính nhất quán dữ liệu.
- Trên hệ nhiều lõi và cloud, **load balancing, CPU affinity, NUMA, SMT, quota và throttling** làm việc chia CPU phức tạp hơn mô hình một hàng đợi.
- Đối với **hệ thời gian thực**, điều quan trọng là giới hạn thời gian và độ trễ xấu nhất theo giả định chặt chẽ, không chỉ thời gian trung bình hay CPU% thấp.
- Trong sản phẩm thật, một request có thể chờ **ứng dụng, DB, mạng, lock hoặc CPU**. Phải đo đúng tầng trước khi thay đổi chính sách lập lịch, số thread hoặc thuật toán.

**Câu hỏi tự kiểm tra:** Một API có CPU tổng 35%, p99 latency 2 giây và 200 thread, trong khi một container xử lý ảnh có CPU 100% so với quota. Bạn sẽ phân biệt **ready waiting**, **blocked I/O**, **application queue**, **CPU throttling** và **context switch overhead** bằng những quan sát nào? Khi nào cần tối ưu thuật toán, khi nào cần giảm concurrency và khi nào chính sách lập lịch CPU thực sự là điều cần chỉnh?


