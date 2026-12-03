# Phân biệt ngắt phần cứng, bẫy bộ xử lý, tín hiệu và sự kiện ứng dụng

Khi thiết bị mạng nhận được gói tin, CPU có thể nhận một ngắt phần cứng. Khi chương trình thực hiện phép toán không hợp lệ, CPU có thể phát sinh một exception. Hệ điều hành có thể thông báo một tiến trình bằng signal. Còn ứng dụng có thể phát một event để báo rằng đơn hàng đã được tạo hoặc dữ liệu đã sẵn sàng. Bốn cơ chế này đều có thể khiến một phần mã được xử lý, nhưng chúng khác nhau về nguồn phát sinh, tầng sở hữu, cách phân phối và ngữ nghĩa.

Bài thuộc chương **Tín hiệu và sự kiện** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ lập trình. Bài phân biệt cơ chế ở tầng phần cứng, CPU, hệ điều hành và ứng dụng; đồng thời mô tả cách một sự kiện từ thiết bị có thể đi qua driver, kernel và runtime trước khi trở thành callback hoặc thông điệp mà ứng dụng xử lý.

Sau bài học, bạn có thể:

- Phân biệt hardware interrupt, CPU exception/trap, OS/process signal và application event.
- Nhận diện nguồn phát sinh và thành phần chịu trách nhiệm xử lý từng loại.
- Giải thích interrupt handler, deferred work, exception handling và signal delivery.
- Hiểu vì sao trap là thuật ngữ phụ thuộc kiến trúc và ngữ cảnh.
- Phân biệt signal do phần mềm gửi với signal phát sinh từ một lỗi CPU.
- Theo dõi đường đi từ thiết bị tới driver, runtime và event handler.
- Nhận diện các vấn đề về masking, priority, reentrancy, coalescing, ordering và lost events.
- Thiết kế xử lý sự kiện có giới hạn thời gian, đồng bộ và khả năng quan sát.

## 1. Bốn khái niệm và bốn tầng xử lý

Các khái niệm trong bài có thể được phân biệt bằng câu hỏi: **ai hoặc điều gì phát sinh thông báo, và thông báo được xử lý ở tầng nào?**

| Cơ chế | Nguồn phát sinh điển hình | Tầng xử lý chính | Mục đích |
|---|---|---|---|
| **Hardware interrupt** | Thiết bị, timer, interrupt controller hoặc phần cứng | CPU/kernel/driver | Báo CPU rằng cần xử lý một điều kiện phần cứng |
| **CPU exception/trap** | Lệnh đang thực thi hoặc điều kiện CPU phát hiện | CPU, kernel hoặc cơ chế exception của runtime | Báo lỗi, điều kiện đặc biệt hoặc yêu cầu chuyển quyền điều khiển |
| **OS/process signal** | Kernel, tiến trình khác hoặc API gửi signal | Kernel phân phối; tiến trình nhận và xử lý | Thông báo một điều kiện hoặc yêu cầu tới process/thread |
| **Application event** | Logic ứng dụng, message broker, event source hoặc runtime | Event loop, dispatcher, subscriber | Thông báo một thay đổi hoặc kết quả ở miền ứng dụng |

Các cơ chế có thể liên quan trong cùng một chuỗi nhưng không đồng nghĩa. Ví dụ, thiết bị mạng có thể phát hardware interrupt; driver xử lý rồi cập nhật trạng thái socket; runtime nhận readiness notification; cuối cùng ứng dụng phát một event nghiệp vụ. Event nghiệp vụ không phải hardware interrupt.

## 2. Hardware interrupt là gì?

**Hardware interrupt (ngắt phần cứng)** là tín hiệu từ phần cứng hoặc bộ điều khiển ngắt khiến CPU tạm dừng luồng thực thi hiện tại tại một ranh giới được kiến trúc cho phép và chuyển tới mã xử lý ngắt tương ứng.

Nguồn thường gặp:

- Bộ điều khiển mạng báo có dữ liệu hoặc sự kiện thiết bị.
- Bộ điều khiển lưu trữ báo một thao tác I/O hoàn tất.
- Timer phần cứng báo tới hạn.
- Thiết bị USB hoặc thiết bị ngoại vi báo thay đổi trạng thái.
- Bộ điều khiển ngắt báo một interrupt đang chờ.

Ngắt cho phép CPU phản ứng với thiết bị mà không cần liên tục hỏi từng thiết bị xem đã có việc hay chưa. Tuy nhiên, hệ thống cũng có thể kết hợp interrupt với polling hoặc cơ chế điều tiết ngắt để tối ưu tải.

### 2.1. Đường đi khái quát

~~~mermaid
flowchart TD
    A["Thiết bị phát tín hiệu ngắt"] --> B["Interrupt controller"]
    B --> C["CPU nhận interrupt"]
    C --> D["Lưu trạng thái cần thiết và chuyển tới handler"]
    D --> E["Kernel / driver xử lý phần khẩn cấp"]
    E --> F["Ghi nhận trạng thái và lên lịch deferred work"]
    F --> G["Trả về luồng thực thi hoặc chuyển sang công việc khác"]
    G --> H["Worker / runtime xử lý phần còn lại"]
~~~

Sơ đồ là mô hình khái niệm. Chi tiết vector, controller, mức ưu tiên, lưu trạng thái và cách kết thúc handler phụ thuộc kiến trúc CPU, hệ điều hành và driver.

### 2.2. Interrupt handler / ISR

Mã xử lý ngắt thường được gọi là interrupt handler hoặc Interrupt Service Routine (ISR). Nó cần thực hiện phần việc thiết yếu để thiết bị và kernel tiếp tục hoạt động an toàn, chẳng hạn:

- Xác định nguồn ngắt.
- Đọc hoặc xác nhận trạng thái thiết bị.
- Acknowledge/mask nguồn ngắt theo quy tắc driver.
- Ghi nhận dữ liệu hoặc trạng thái tối thiểu.
- Đánh thức worker hoặc lên lịch xử lý trì hoãn.

ISR thường cần ngắn và có giới hạn thời gian. Một handler kéo dài có thể làm tăng độ trễ xử lý ngắt khác, giữ CPU ở ngữ cảnh ưu tiên cao và ảnh hưởng toàn hệ thống.

### 2.3. Deferred work

Không phải mọi việc đều nên thực hiện ngay trong interrupt context. Driver/kernel thường có cơ chế đưa phần việc nặng sang ngữ cảnh có thể bị lập lịch bình thường, chẳng hạn worker, bottom half, tasklet hoặc cơ chế tương đương tùy hệ điều hành.

Ví dụ, handler có thể xác nhận thiết bị và ghi nhận descriptor đã hoàn tất; worker sau đó xử lý buffer, cập nhật socket queue và đánh thức tiến trình đang chờ.

### 2.4. Interrupt không nhất thiết tương ứng một đơn vị dữ liệu

Một interrupt có thể báo nhiều descriptor hoặc nhiều sự kiện đã tích lũy. Ngược lại, một thao tác thiết bị có thể tạo nhiều interrupt. Driver có thể dùng DMA, ring buffer, batching hoặc interrupt moderation để giảm số lần CPU phải vào handler.

Vì vậy, không nên giả định mỗi gói mạng, byte hoặc lần đọc đều tương ứng đúng một hardware interrupt.

## 3. Các kiểu interrupt và điều khiển ngắt

Kiến trúc phần cứng có thể hỗ trợ nhiều kiểu ngắt và cơ chế điều khiển.

### 3.1. Maskable và non-maskable interrupt

- **Maskable interrupt:** có thể bị che hoặc trì hoãn theo cơ chế điều khiển ngắt của CPU/controller.
- **Non-maskable interrupt (NMI):** loại ngắt đặc biệt thường không bị che bằng cơ chế maskable thông thường; được dùng cho các tình huống cần xử lý đặc biệt.

NMI không phải “ngắt có ưu tiên cao hơn mọi thứ” theo một quy tắc đơn giản. Handler NMI có giới hạn nghiêm ngặt và semantics phụ thuộc kiến trúc, hệ điều hành.

### 3.2. Edge-triggered và level-triggered

- **Edge-triggered:** thông báo gắn với sự chuyển trạng thái hoặc cạnh tín hiệu.
- **Level-triggered:** thông báo tiếp tục tồn tại khi điều kiện ngắt vẫn được giữ.

Với level-triggered, handler/driver thường phải xử lý hoặc xác nhận nguồn khiến tín hiệu còn được khẳng định; nếu không, ngắt có thể tiếp tục được báo. Với edge-triggered, cần bảo đảm không bỏ lỡ cạnh mới trong lúc xử lý và acknowledge.

Đây là semantics ở tầng interrupt controller/thiết bị. Không nên nhầm với level-triggered và edge-triggered readiness notification của API I/O; hai khái niệm có nét tương tự nhưng thuộc các giao diện khác nhau.

### 3.3. Interrupt vector và interrupt controller

CPU thường dùng vector hoặc cơ chế định tuyến để chuyển tới handler phù hợp. Interrupt controller có thể quản lý pending state, priority, masking và phân phối interrupt tới một CPU hoặc nhóm CPU.

Tên gọi và cách hoạt động thay đổi theo kiến trúc. Driver và kernel che giấu phần lớn chi tiết này khỏi ứng dụng thông thường.

## 4. CPU exception là gì?

**CPU exception** là điều kiện đặc biệt mà CPU phát hiện trong khi thực thi lệnh hoặc khi xử lý một sự kiện kiến trúc. CPU chuyển quyền điều khiển tới handler đã được cấu hình để xử lý điều kiện đó.

Ví dụ:

- Chia cho 0 trong ngữ cảnh mà kiến trúc định nghĩa exception.
- Truy cập địa chỉ không hợp lệ hoặc vi phạm quyền trang nhớ.
- Thực thi lệnh không hợp lệ.
- Breakpoint/debug event.
- Lỗi căn chỉnh hoặc lỗi máy theo kiến trúc.

Exception thường gắn với luồng thực thi hiện tại và có thể xảy ra đồng bộ với một lệnh, nhưng cách phân loại và thời điểm báo lỗi phụ thuộc kiến trúc.

### 4.1. Fault, trap và abort

Một số kiến trúc, đặc biệt trong tài liệu x86, phân biệt các nhóm exception như:

- **Fault:** thường được báo theo cách cho phép sửa điều kiện rồi thử lại lệnh gây lỗi; instruction pointer có thể chỉ tới lệnh đó.
- **Trap:** thường được báo sau khi lệnh liên quan đã thực thi theo semantics kiến trúc; instruction pointer có thể trỏ tới lệnh tiếp theo.
- **Abort:** điều kiện nghiêm trọng mà vị trí/lệnh gây lỗi có thể không xác định chính xác hoặc không thể phục hồi thông thường.

Đây là cách phân loại của một số kiến trúc/tài liệu. Không nên áp dụng cứng nhắc cho mọi CPU. Từ “trap” còn được dùng theo nghĩa rộng cho một chuyển quyền điều khiển có chủ đích hoặc cơ chế system call.

### 4.2. Page fault

Page fault xảy ra khi CPU/MMU không thể hoàn tất một truy cập bộ nhớ theo trạng thái page table hiện tại. Nó không nhất thiết là lỗi chương trình.

Kernel có thể:

- Nạp trang từ backing store.
- Cấp phát hoặc ánh xạ trang mới.
- Xử lý copy-on-write.
- Từ chối truy cập nếu quyền không hợp lệ.

Nếu kernel xử lý thành công, lệnh gây page fault có thể được tiếp tục. Nếu không, process có thể nhận signal hoặc bị kết thúc theo chính sách hệ điều hành.

### 4.3. Exception không giống hardware interrupt

Exception thường được CPU phát sinh do điều kiện trong quá trình thực thi lệnh hoặc trạng thái kiến trúc. Hardware interrupt thường đến từ nguồn bên ngoài luồng lệnh đang chạy, như thiết bị hoặc timer.

Trong thực tế, cả hai đều có thể làm CPU chuyển tới handler và đều được mô tả trong cơ chế exception/interrupt của kiến trúc. Nhưng nguồn và ngữ nghĩa của chúng khác nhau.

## 5. Trap và system call

Ứng dụng cần yêu cầu kernel thực hiện thao tác đặc quyền như mở file, tạo process hoặc gửi dữ liệu. Một cơ chế system call tạo chuyển đổi có kiểm soát từ user mode sang kernel mode.

Tùy kiến trúc, system call có thể dùng instruction chuyên biệt hoặc một cơ chế trap/exception được định nghĩa. Vì vậy, trong tài liệu kỹ thuật, “trap” đôi khi nói về cơ chế chuyển quyền điều khiển chứ không phải lỗi bất thường.

~~~mermaid
flowchart TD
    A["Ứng dụng ở user mode"] --> B["Gọi system call API"]
    B --> C["Instruction / cơ chế chuyển sang kernel"]
    C --> D["Kernel system-call handler"]
    D --> E["Kiểm tra quyền và thực hiện yêu cầu"]
    E --> F["Trả kết quả về user mode"]
    F --> G["Ứng dụng tiếp tục"]
~~~

System call không phải hardware interrupt do thiết bị phát ra. Nó là một yêu cầu có chủ đích từ chương trình, được CPU/kernel thực hiện qua một cơ chế chuyển privilege đã định nghĩa.

## 6. Exception trong runtime và ứng dụng

Runtime có thể cung cấp exception handling ở mức phần mềm. Khi một phép toán hoặc API báo lỗi, runtime có thể tạo đối tượng exception, unwind stack hoặc chuyển điều khiển tới handler.

Cần phân biệt:

- **CPU exception:** điều kiện được CPU phát hiện và chuyển tới handler kiến trúc.
- **OS exception/fault report:** hệ điều hành diễn giải điều kiện CPU và quyết định xử lý process.
- **Language/runtime exception:** cơ chế lỗi do runtime hoặc thư viện biểu diễn và phân phối trong chương trình.
- **Application error:** lỗi nghiệp vụ hoặc trạng thái thất bại do logic ứng dụng định nghĩa.

Các tầng có thể liên hệ. Ví dụ, truy cập bộ nhớ vi phạm quyền có thể gây CPU exception; kernel chuyển nó thành signal hoặc exception report; runtime có thể chuyển thành lỗi phần mềm nếu nền tảng hỗ trợ. Nhưng không phải mọi exception phần mềm đều bắt nguồn từ CPU exception.

### 6.1. Exception không phải event thông thường

Exception thường biểu diễn một luồng điều khiển bất thường hoặc một kết quả lỗi cần xử lý theo stack/call context. Application event thường là thông điệp hoặc thông báo về một điều đã xảy ra, có thể được xử lý bởi nhiều subscriber và không nhất thiết làm luồng hiện tại nhảy sang handler exception.

## 7. OS/process signal là gì?

Trong các hệ điều hành kiểu Unix, **signal** là cơ chế thông báo bất đồng bộ hoặc đồng bộ tới process/thread để báo một điều kiện hoặc yêu cầu thực hiện hành động. Kernel quản lý việc tạo, pending, mask và delivery signal; process có thể dùng disposition mặc định, bỏ qua hoặc cài handler cho những signal được phép xử lý.

Ví dụ quen thuộc gồm:

- Signal yêu cầu kết thúc process.
- Signal báo child process đã thay đổi trạng thái.
- Signal báo terminal interrupt.
- Signal liên quan tới lỗi như truy cập bộ nhớ không hợp lệ hoặc phép toán bất hợp lệ.
- Signal do một process khác hoặc API quản lý process gửi tới.

Signal là khái niệm có semantics cụ thể trong hệ điều hành hỗ trợ nó; không phải mọi OS đều có POSIX signal giống nhau.

### 7.1. Signal có thể đến từ nhiều nguồn

Signal có thể được tạo bởi:

- Kernel khi phát hiện điều kiện hệ thống.
- Một process khác có đủ quyền gửi.
- Chính process gửi cho mình.
- Runtime hoặc thư viện gọi API gửi signal.
- Một số lỗi đồng bộ được ánh xạ thành signal theo OS.

Vì vậy, không phải signal nào cũng bắt nguồn từ hardware interrupt. Signal có thể là cơ chế phần mềm hoàn toàn.

### 7.2. Signal delivery

Ở mức khái niệm, kernel ghi nhận signal đang pending, xét mask/disposition và giao signal tới process hoặc thread theo quy tắc của hệ điều hành. Khi handler được chạy, luồng có thể tạm rời luồng thực thi bình thường rồi quay lại hoặc kết thúc tùy loại signal và handler.

Chi tiết signal được chọn thread nào, có thể coalesce hay không, thứ tự delivery và hành vi khi process đang chờ phụ thuộc OS/API.

### 7.3. Default disposition

Signal có thể có hành vi mặc định như:

- Kết thúc process.
- Kết thúc và tạo core dump.
- Dừng process.
- Tiếp tục process đang dừng.
- Bỏ qua signal.

Ứng dụng không nên dựa vào giả định mọi signal đều có thể bắt hoặc bỏ qua. Một số signal có hành vi đặc biệt và không thể được xử lý theo cách thông thường.

## 8. Signal handler và giới hạn an toàn

Signal handler có thể được chạy tại một thời điểm bất ngờ so với luồng mã bình thường. Vì vậy, handler phải tuân thủ các giới hạn nghiêm ngặt.

### 8.1. Async-signal-safety

Trong môi trường POSIX, chỉ một tập hàm được quy định là async-signal-safe có thể được gọi an toàn từ signal handler. Nhiều hàm tiện ích tưởng như vô hại có thể dùng lock nội bộ hoặc trạng thái dùng chung, dẫn đến deadlock hoặc hỏng dữ liệu nếu bị gọi khi signal ngắt đúng lúc thư viện đang chạy.

### 8.2. Handler nên làm ít việc

Một chiến lược thường dùng:

1. Handler chỉ ghi nhận một cờ an toàn hoặc ghi một byte vào self-pipe/event mechanism được thiết kế phù hợp.
2. Luồng/event loop chính nhận thông báo.
3. Phần xử lý phức tạp được thực hiện trong ngữ cảnh bình thường.

Đây là mẫu thiết kế khái quát; cách ghi cờ, đồng bộ và đánh thức phải tuân thủ API/OS cụ thể.

### 8.3. Reentrancy

Nếu signal handler gọi vào cùng một thư viện mà luồng chính đang ở giữa thao tác, thư viện có thể bị gọi lồng trong trạng thái chưa nhất quán. Đây là một lý do không nên cấp phát bộ nhớ, ghi log phức tạp hoặc lấy mutex tùy tiện trong handler.

### 8.4. Signal mask

Một thread có thể chặn tạm thời một số signal theo cơ chế OS. Signal bị chặn có thể trở thành pending cho tới khi được mở mask, theo semantics hệ điều hành. Mask per-thread và signal process-directed có quy tắc phân phối riêng; cần hiểu đúng trước khi thiết kế nhiều luồng.

## 9. Application event là gì?

**Application event (sự kiện ứng dụng)** là thông điệp do ứng dụng, runtime hoặc một thành phần phần mềm định nghĩa để biểu diễn một thay đổi hoặc điều kiện có ý nghĩa ở tầng ứng dụng.

Ví dụ:

- Người dùng nhấn nút lưu.
- Một đơn hàng được tạo.
- Tệp tải lên đã sẵn sàng.
- Một task hoàn tất.
- Kết nối đã được thiết lập.
- Cache entry bị vô hiệu hóa.
- Một message được nhận từ broker.

Application event có thể được truyền qua callback, event loop, queue nội bộ, message broker hoặc event bus.

### 9.1. Event có thể đồng bộ hoặc bất đồng bộ

Một event handler có thể được gọi trực tiếp trong cùng luồng, hoặc event có thể được enqueue và xử lý sau. Event có thể được xử lý tuần tự, song song hoặc bởi nhiều subscriber tùy thiết kế.

Do đó, từ “event” không tự cho biết:

- Có thread mới được tạo hay không.
- Handler chạy ngay hay sau.
- Event có được lưu bền vững hay không.
- Có bảo đảm thứ tự hay không.
- Có thể giao event nhiều lần hay không.

Những thuộc tính này thuộc hợp đồng của event system.

### 9.2. Event, command và message

- **Event:** mô tả điều đã xảy ra hoặc một trạng thái đã thay đổi.
- **Command:** yêu cầu một thành phần thực hiện điều gì đó.
- **Message:** thuật ngữ rộng cho dữ liệu được truyền giữa các thành phần; có thể mang event hoặc command.

Ví dụ, OrderCreated là event mô tả đơn hàng đã được tạo; CreateOrder là command yêu cầu tạo đơn hàng. Phân biệt này giúp tránh xử lý thông điệp như thể side effect đã hoàn tất khi nó mới chỉ là yêu cầu.

## 10. Từ hardware interrupt tới application event

Một thay đổi ở thiết bị có thể đi qua nhiều tầng trước khi ứng dụng nhìn thấy:

~~~mermaid
flowchart TD
    A["Thiết bị nhận dữ liệu"] --> B["Hardware interrupt"]
    B --> C["CPU và kernel interrupt handler"]
    C --> D["Driver xử lý / cập nhật buffer"]
    D --> E["Deferred work hoặc I/O completion"]
    E --> F["Kernel đánh thức thread / phát readiness"]
    F --> G["Runtime event loop hoặc worker"]
    G --> H["Callback / task xử lý dữ liệu"]
    H --> I["Application event: DataReceived"]
    I --> J["Subscriber / business logic"]
~~~

Không phải mọi hệ thống đều đi qua đủ các bước hoặc dùng đúng tên này. Ví dụ, một API completion có thể đưa kết quả trực tiếp vào completion queue; một thiết bị dùng polling có thể không tạo interrupt cho từng lần dữ liệu tới.

Điểm cần nhớ là application event ở cuối chuỗi đã được phần mềm diễn giải và đóng gói theo ngữ nghĩa ứng dụng. Nó khác với tín hiệu điện hoặc vector ngắt ban đầu.

## 11. So sánh bốn cơ chế

| Tiêu chí | Hardware interrupt | CPU exception/trap | OS/process signal | Application event |
|---|---|---|---|---|
| Nguồn | Thiết bị/controller/timer | CPU và instruction execution | Kernel/process/API | Ứng dụng, runtime, broker |
| Tầng | Phần cứng và kernel | CPU, kernel, runtime | Kernel và process | Runtime/application |
| Thời điểm | Có thể bất đồng bộ với lệnh đang chạy | Thường gắn với instruction/điều kiện CPU; semantics kiến trúc | Có thể bất đồng bộ hoặc do lỗi đồng bộ | Theo logic phát event |
| Đích nhận | CPU handler/kernel/driver | Exception vector/handler | Process hoặc thread | Subscriber/handler/task |
| Mục tiêu | Phản ứng với thiết bị | Xử lý điều kiện CPU/chuyển privilege | Thông báo điều kiện tới process | Điều phối logic ứng dụng |
| Có thể queue/coalesce? | Có pending state và cơ chế phần cứng tùy loại | Thường xử lý theo luồng exception cụ thể | Một số signal có thể coalesce; semantics phụ thuộc loại/OS | Tùy event queue/broker |
| Ví dụ | NIC báo packet | Page fault | Yêu cầu kết thúc process | OrderCreated |

## 12. Thứ tự, ưu tiên và khả năng mất/gộp thông báo

Không nên giả định mọi loại tín hiệu đều được xếp hàng và giao đúng một lần theo thứ tự phát sinh.

### 12.1. Interrupt pending và coalescing

Interrupt controller/driver có thể giữ trạng thái pending, gộp sự kiện hoặc dùng interrupt moderation. Một interrupt có thể báo rằng có nhiều công việc đang chờ. Driver phải đọc trạng thái/ring buffer để xử lý đủ dữ liệu.

### 12.2. Signal coalescing

Trong một số hệ thống Unix, signal chuẩn cùng loại có thể được gộp khi đã pending thay vì lưu một bản cho mỗi lần gửi. Real-time signals có quy tắc queue khác. Không được giả định mọi signal được giao đúng một lần cho mỗi lần gửi.

### 12.3. Application event delivery

Event queue có thể:

- Giữ FIFO trong một queue.
- Có priority queue.
- Gộp các event tương đương.
- Bỏ event khi quá tải theo chính sách.
- Giao ít nhất một lần hoặc có thể giao lặp nếu dùng broker bền vững.

Ứng dụng cần biết semantics delivery để thiết kế idempotency, sequence number và xử lý duplicate.

### 12.4. Ordering giữa các tầng không tự truyền nguyên vẹn

Thứ tự interrupt, thứ tự driver xử lý, thứ tự runtime enqueue và thứ tự subscriber hoàn tất là các thứ tự khác nhau. Khi cần bảo đảm nghiệp vụ, nên gắn sequence/version hoặc thiết kế một miền tuần tự rõ ràng thay vì dựa vào thời điểm vật lý của interrupt.

## 13. Context, privilege và giới hạn xử lý

Các cơ chế khác nhau chạy trong những ngữ cảnh với quyền và giới hạn khác nhau.

### 13.1. Interrupt context

Interrupt handler thường chạy trong ngữ cảnh đặc biệt của kernel, có thể bị hạn chế về sleep, blocking, lock và thời gian thực thi. Một số thao tác chỉ được phép ở deferred/thread context.

### 13.2. Exception context

CPU exception có thể chuyển sang kernel handler với trạng thái CPU được lưu theo kiến trúc. Kernel phải xác định có thể phục hồi, sửa trạng thái rồi tiếp tục hay phải báo lỗi cho process.

### 13.3. Signal handler context

Signal handler chạy theo quy tắc delivery của OS và có giới hạn về hàm được gọi an toàn, reentrancy và trạng thái thread. Handler không phải một callback ứng dụng bình thường.

### 13.4. Application event context

Event handler thường chạy trong event loop, worker hoặc thread pool. Nó có thể được phép dùng nhiều API hơn, nhưng vẫn cần chú ý blocking, thread safety, exception propagation và ownership.

## 14. Polling và interrupt: hai cách phát hiện công việc

Interrupt không phải lựa chọn duy nhất. Hệ thống có thể dùng polling, nghĩa là CPU hoặc driver chủ động kiểm tra trạng thái thiết bị theo chu kỳ hoặc khi có worker chạy.

| Cách | Cách phát hiện | Điểm mạnh | Đánh đổi |
|---|---|---|---|
| Interrupt-driven | Thiết bị/controller thông báo khi có điều kiện | Tránh kiểm tra liên tục khi tải thấp | Chi phí interrupt và context/handler; có thể tăng interrupt rate |
| Polling | Chủ động kiểm tra trạng thái/buffer | Có thể giảm interrupt overhead ở tải cao và kiểm soát batching | Có thể tốn CPU khi không có việc; cần chọn chu kỳ |
| Hybrid/adaptive | Kết hợp interrupt và polling theo tải | Cân bằng latency và overhead | Logic điều khiển phức tạp hơn |

Một số driver mạng dùng polling sau khi nhận interrupt đầu tiên để xử lý một đợt packet, rồi quay lại interrupt-driven khi queue trống. Đây là ví dụ về tối ưu theo workload.

## 15. Các lỗi thiết kế thường gặp

### 15.1. Làm quá nhiều việc trong interrupt handler

Nếu handler thực hiện parsing lớn, cấp phát bộ nhớ hoặc chờ khóa, thời gian xử lý ngắt tăng và có thể làm chậm hệ thống. Phần nặng nên được chuyển sang deferred work khi kiến trúc cho phép.

### 15.2. Dùng signal handler như callback bình thường

Gọi logging, allocator, mutex hoặc thư viện không async-signal-safe có thể gây deadlock và hỏng trạng thái. Handler nên ghi nhận tối thiểu rồi chuyển việc sang context bình thường.

### 15.3. Nhầm CPU exception với application exception

Không phải exception phần mềm nào cũng là CPU exception. Một lỗi kiểm tra dữ liệu hoặc lỗi nghiệp vụ có thể được runtime biểu diễn thành exception mà không có trap CPU nào xảy ra.

### 15.4. Giả định event được giao đúng một lần

Event có thể bị gộp, lặp hoặc giao lại sau phục hồi. Consumer xử lý event có side effect nên cân nhắc idempotency và event ID.

### 15.5. Dựa vào ordering không được bảo đảm

Nhiều nguồn và nhiều worker có thể làm thứ tự xử lý khác thứ tự phát sinh. Nếu logic cần tuần tự, hãy dùng queue/partition/lock/version có hợp đồng rõ.

### 15.6. Không phân biệt interrupt với readiness notification

Hardware interrupt là cơ chế báo CPU/kernel về sự kiện phần cứng. Readiness notification là giao diện I/O ở tầng OS/runtime báo rằng thao tác có thể tiến triển. Readiness có thể được cung cấp sau nhiều bước xử lý kernel/driver và không nhất thiết tương ứng một interrupt riêng.

## 16. Đo lường và chẩn đoán

Khi hệ thống phản hồi chậm hoặc bỏ lỡ công việc, cần xác định độ trễ phát sinh ở tầng nào.

| Chỉ số/quan sát | Tầng | Câu hỏi |
|---|---|---|
| Interrupt rate | Phần cứng/kernel | Thiết bị phát quá nhiều interrupt không? |
| Interrupt handling time | Kernel/driver | Handler có quá dài không? |
| Deferred work queue depth | Kernel/driver | Công việc sau interrupt có bị tồn đọng không? |
| CPU exception/fault count | CPU/OS | Có lỗi trang, lỗi truy cập hoặc exception bất thường không? |
| Pending signal count/behavior | OS/process | Signal có bị mask, pending hoặc coalesce không? |
| Event queue depth/age | Runtime/application | Event có chờ lâu trước khi dispatch không? |
| Handler duration | Runtime/application | Callback có chạy quá lâu hoặc block không? |
| Event delivery/duplicate rate | Application/broker | Có mất, gộp hoặc giao lặp event không? |
| End-to-end latency | Toàn hệ thống | Tổng thời gian từ nguồn phát sinh tới xử lý hoàn tất là bao lâu? |

### 16.1. Gắn correlation ID và timestamp

Với một luồng xử lý nhiều tầng, có thể ghi timestamp hoặc trace marker tại các điểm:

1. Thiết bị/driver ghi nhận dữ liệu.
2. Kernel đánh thức hoặc công bố I/O readiness/completion.
3. Runtime enqueue task.
4. Worker bắt đầu callback.
5. Application event được phát.
6. Subscriber hoàn tất.

Không phải tầng nào cũng cho phép ứng dụng quan sát trực tiếp. Dùng tracing và công cụ hệ điều hành phù hợp; không suy ra thời gian phần cứng chỉ từ timestamp callback.

## 17. Ví dụ tổng hợp: nhận gói tin và cập nhật ứng dụng

Giả sử máy chủ nhận dữ liệu mạng và ứng dụng cần cập nhật trạng thái kết nối.

1. NIC nhận frame và ghi dữ liệu vào vùng buffer theo cơ chế DMA/driver.
2. Thiết bị hoặc controller phát interrupt, hoặc driver phát hiện dữ liệu qua polling.
3. Kernel/driver xử lý trạng thái thiết bị và cập nhật hàng đợi nhận.
4. Kernel đánh thức thread đang chờ hoặc cung cấp readiness/completion notification.
5. Runtime event loop nhận notification và dispatch callback đọc socket.
6. Ứng dụng parse dữ liệu giao thức.
7. Khi thông điệp hợp lệ được nhận, ứng dụng phát event nghiệp vụ như MessageReceived.
8. Subscriber cập nhật state hoặc gửi phản hồi.

~~~mermaid
flowchart TD
    A["NIC nhận frame"] --> B["DMA / receive buffer"]
    B --> C["Interrupt hoặc polling"]
    C --> D["Driver và kernel network stack"]
    D --> E["Socket receive queue"]
    E --> F["Readiness / completion notification"]
    F --> G["Runtime event loop"]
    G --> H["Application đọc và parse"]
    H --> I["Phát MessageReceived"]
    I --> J["Subscriber cập nhật nghiệp vụ"]
~~~

Chuỗi trên cho thấy nhiều loại tín hiệu và sự kiện có thể xuất hiện liên tiếp, nhưng mỗi loại có nguồn và hợp đồng riêng. Hardware interrupt không trực tiếp có nghĩa ứng dụng đã nhận được một message hoàn chỉnh.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Interrupt và signal là cùng một thứ.” | Interrupt thuộc cơ chế phần cứng/CPU; signal là cơ chế thông báo của OS tới process/thread. |
| “Mọi signal đều do phần cứng tạo ra.” | Signal có thể do kernel, process khác hoặc API phần mềm gửi. |
| “CPU exception luôn là lỗi không thể phục hồi.” | Page fault có thể được kernel xử lý rồi tiếp tục lệnh. |
| “Trap luôn có nghĩa là lỗi.” | Trap còn được dùng cho chuyển quyền điều khiển có chủ đích như một số cơ chế system call. |
| “Application event là signal của hệ điều hành.” | Application event là thông điệp theo semantics do ứng dụng/runtime định nghĩa. |
| “Một interrupt tương ứng một packet.” | Interrupt có thể báo nhiều descriptor hoặc được điều tiết/gộp. |
| “Signal handler có thể gọi mọi hàm như callback.” | Handler có giới hạn async-signal-safety và reentrancy. |
| “Event queue luôn giao đúng một lần và đúng thứ tự phát.” | Delivery và ordering phụ thuộc queue/broker; có thể gộp, lặp hoặc thay đổi thứ tự. |
| “Readiness notification chính là hardware interrupt.” | Readiness là giao diện I/O sau khi OS/runtime diễn giải trạng thái; không tương ứng một-một với interrupt. |
| “Interrupt handler nên làm toàn bộ xử lý dữ liệu.” | Handler thường chỉ làm phần tối thiểu; công việc nặng được deferred. |
| “Mọi OS đều có POSIX signal giống nhau.” | Signal semantics và API phụ thuộc hệ điều hành. |
| “Exception của runtime luôn do CPU exception.” | Nhiều exception phần mềm được tạo bởi runtime hoặc thư viện mà không có CPU trap. |

## 19. Ghi nhớ và áp dụng

Khi gặp một thông báo làm chương trình chuyển sang xử lý một công việc khác, hãy hỏi:

1. **Nguồn phát sinh là gì?** Thiết bị, CPU, kernel, process khác, runtime hay logic ứng dụng?
2. **Tầng nào sở hữu cơ chế?** Interrupt controller/driver, CPU exception handler, OS signal subsystem hay event dispatcher?
3. **Thông báo biểu diễn điều gì?** Điều kiện phần cứng, lỗi/điều kiện CPU, yêu cầu tới process hay thay đổi nghiệp vụ?
4. **Handler chạy trong context nào?** Interrupt context, kernel exception context, signal handler hay worker/event loop?
5. **Có bảo đảm ordering và delivery nào?** Pending, coalescing, FIFO, duplicate hay retry?
6. **Phần việc nặng được xử lý ở đâu?** ISR, deferred work, runtime task hay application subscriber?
7. **Đo được độ trễ tại những ranh giới nào?** Từ nguồn phát sinh, kernel, runtime dispatch tới xử lý hoàn tất?

**Hardware interrupt** báo CPU/kernel về một điều kiện phần cứng. **CPU exception/trap** phát sinh từ quá trình thực thi hoặc cơ chế chuyển quyền điều khiển của CPU. **OS signal** thông báo điều kiện tới process/thread theo semantics hệ điều hành. **Application event** biểu diễn thay đổi hoặc kết quả ở miền ứng dụng. Chúng có thể nối tiếp nhau trong cùng một luồng xử lý nhưng không thể thay thế tên gọi hay hợp đồng của nhau.

Trong **RUNTIME_FUNDAMENTALS**, hiểu ranh giới giữa phần cứng, CPU, hệ điều hành và ứng dụng giúp lần theo đường đi của một thông báo từ nguồn phát sinh tới nơi xử lý. Điều này hữu ích khi thiết kế driver, runtime, event loop, signal handling và hệ thống message; các nguyên lý áp dụng cho chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
