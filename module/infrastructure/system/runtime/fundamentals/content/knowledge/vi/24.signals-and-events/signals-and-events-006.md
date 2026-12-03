# Che, hoãn và phân phối tín hiệu theo khả năng của nền tảng

## 1. Vì sao chương trình cần che và hoãn tín hiệu?

Một tiến trình có thể nhận tín hiệu từ hệ điều hành hoặc môi trường thực thi để biết rằng một sự kiện cần được xử lý: người vận hành yêu cầu dừng, tiến trình con kết thúc, terminal thay đổi trạng thái hoặc một điều kiện bất thường xảy ra. Nhưng tín hiệu có thể đến đúng lúc chương trình đang cập nhật cấu trúc dữ liệu, giữ khóa hoặc thực hiện một đoạn xử lý chỉ an toàn khi không bị ngắt.

**Che tín hiệu (signal masking/blocking)** tạm thời ngăn một luồng nhận một số tín hiệu. Tín hiệu bị chặn thường được giữ ở trạng thái pending thay vì bị bỏ đi ngay. Khi tín hiệu được bỏ chặn, hệ thống có thể phân phối nó theo disposition và quy tắc của nền tảng.

**Hoãn phân phối (deferred delivery)** là cách thiết kế để xử lý tín hiệu tại một thời điểm an toàn hơn, thường bằng cách ghi nhận yêu cầu trong ngữ cảnh xử lý tín hiệu rồi để event loop hoặc một luồng điều phối thực hiện công việc thật.

Bài thuộc chương **Tín hiệu và sự kiện** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Tín hiệu ở cấp hệ điều hành, sự kiện của runtime và thông điệp ứng dụng có thể cùng dùng để thông báo sự kiện nhưng có semantics khác nhau. Các ví dụ POSIX trong bài cần được hiểu theo nền tảng; Windows và runtime khác có mô hình tương đương nhưng không hoàn toàn giống.

Sau bài này, người học có thể:

- Phân biệt signal disposition, signal mask, pending signal và signal delivery.
- Hiểu mask theo luồng và disposition theo tiến trình trong mô hình POSIX.
- Phân biệt process-directed signal với thread-directed signal.
- Nhận diện khác biệt giữa standard signal và real-time signal.
- Che tín hiệu trong vùng tới hạn và khôi phục mask đúng cách.
- Hoãn xử lý nặng ra khỏi signal handler.
- Dùng mô hình chờ tín hiệu hoặc tích hợp tín hiệu vào event loop.
- Tránh race giữa kiểm tra trạng thái và thao tác chờ.
- Hiểu giới hạn của signal masking và khác biệt giữa các nền tảng.

## 2. Signal, event và message không phải một khái niệm

Các cơ chế thông báo có thể trông giống nhau nhưng khác về nguồn phát, khả năng lưu hàng đợi, đối tượng nhận và bảo đảm phân phối.

| Cơ chế | Mục đích thường gặp | Đặc điểm |
| --- | --- | --- |
| **OS signal** | Thông báo sự kiện tới process/thread theo semantics hệ điều hành. | Có disposition, mask và pending state trên nền tảng hỗ trợ. |
| **Runtime event** | Đánh thức callback, task hoặc event loop. | Thường được runtime xếp hàng và điều phối theo API riêng. |
| **Application message** | Truyền dữ liệu hoặc lệnh giữa thành phần. | Có thể chứa payload, ID, thứ tự và acknowledgment. |
| **Hardware interrupt** | Thông báo sự kiện phần cứng tới kernel/firmware. | Được xử lý ở lớp đặc quyền; không đồng nhất với signal của ứng dụng. |

OS signal thường phù hợp cho những sự kiện điều khiển có phạm vi nhỏ như yêu cầu dừng hoặc thông báo child process. Nó không phải hàng đợi message tổng quát. Nếu ứng dụng cần giữ mọi sự kiện cùng payload, nên dùng queue, pipe, socket hoặc message broker có hợp đồng rõ.

## 3. Disposition, mask và trạng thái pending

Trong mô hình POSIX, ba khái niệm quan trọng:

- **Signal disposition:** quy định cách tiến trình phản ứng với một signal: dùng hành động mặc định, bỏ qua hoặc gọi handler.
- **Signal mask:** tập signal đang bị chặn đối với một luồng.
- **Pending signal:** signal đã phát sinh nhưng hiện chưa được phân phối tới handler hoặc hành động tương ứng.

Mask không giống disposition. Chặn signal không có nghĩa là bỏ qua nó vĩnh viễn; khi bỏ chặn, signal pending có thể được phân phối. Ngược lại, disposition ignore quy định hệ thống bỏ qua signal theo semantics của nền tảng.

~~~mermaid
flowchart TD
    A["Signal phát sinh"]
    B{"Signal bị block trong luồng nhận?"}
    C["Được giữ pending"]
    D["Xét disposition"]
    E["Default action"]
    F["Ignore"]
    G["Chạy handler"]
    H["Bỏ block / đủ điều kiện phân phối"]
    A --> B
    B -->|"Có"| C --> H --> D
    B -->|"Không"| D
    D --> E
    D --> F
    D --> G
~~~

Sơ đồ mô tả khái niệm. Việc signal nào được chọn, pending ở cấp thread hay process và thời điểm handler chạy còn phụ thuộc loại signal cùng quy tắc của hệ điều hành.

## 4. Block không có nghĩa là mất signal

Khi một signal bị block, hệ thống thường không gọi handler trong lúc nó đang bị chặn. Signal có thể chuyển sang trạng thái pending và được phân phối sau khi mask cho phép.

Điều này tạo ra một cách hoãn xử lý:

1. Chặn signal cần kiểm soát.
2. Thực hiện đoạn cập nhật ngắn cần bảo vệ.
3. Khôi phục mask cũ.
4. Xử lý signal pending theo disposition và chính sách của chương trình.

Không được hiểu rằng mọi signal đều được lưu thành một event riêng trong lúc bị block. Standard signal có thể bị coalesce: nhiều lần phát cùng một signal khi nó đã pending thường chỉ để lại một trạng thái pending. Real-time signal có quy tắc queue riêng.

## 5. Signal mask theo luồng và disposition theo tiến trình

Trong POSIX đa luồng:

- Signal disposition về cơ bản là trạng thái chung của process.
- Mỗi thread có signal mask riêng.
- Signal pending có thể thuộc thread cụ thể hoặc process.
- Một process-directed signal có thể được phân phối tới một thread phù hợp không block signal đó.

Vì mask là trạng thái theo thread, việc một thread block signal không có nghĩa mọi thread trong process đều block signal đó. Nếu một signal hướng tới process, hệ thống có thể chọn một thread đủ điều kiện khác để nhận.

### 5.1. Vì sao chỉ block trong một thread có thể không đủ?

Giả sử thread A block SIGTERM, nhưng thread B vẫn để SIGTERM được phép nhận. Một SIGTERM hướng tới process có thể được phân phối tới B. Nếu mục tiêu là tập trung xử lý signal ở một nơi, chương trình cần thiết lập mask nhất quán trên các thread, thường trước khi tạo worker.

Không nên suy luận từ mask của thread hiện tại rằng toàn bộ process đang được bảo vệ.

## 6. Process-directed và thread-directed signal

Một signal có thể được gửi tới process hoặc nhắm tới một thread cụ thể:

- **Process-directed:** gửi tới process; hệ điều hành chọn một thread đủ điều kiện nhận theo quy tắc nền tảng.
- **Thread-directed:** gửi trực tiếp tới một thread; signal gắn với thread đó và không tự chuyển sang thread khác chỉ vì thread đích đang block.

Điều này quan trọng khi thiết kế mask. Với process-directed signal, thread không block có thể nhận thay. Với thread-directed signal, signal có thể tiếp tục pending ở thread đích cho tới khi được phép phân phối hoặc thread kết thúc theo quy tắc hệ thống.

Trong POSIX, các API như kill thường gửi tới process hoặc process group theo PID; pthread_kill gửi signal tới một thread cụ thể trong process. Đây là ví dụ API nền tảng, không phải giao diện chung của mọi runtime.

## 7. Standard signal và real-time signal

POSIX phân biệt standard signal với real-time signal:

| Đặc điểm | Standard signal | Real-time signal |
| --- | --- | --- |
| Pending lặp lại | Nhiều lần cùng signal thường coalesce thành một pending indication. | Có thể được queue thành nhiều instance theo giới hạn hệ thống. |
| Payload | Thường không mang payload tùy ý. | Có thể mang giá trị hoặc dữ liệu nhỏ theo API. |
| Thứ tự | Không nên dựa vào thứ tự giữa nhiều signal khác nhau nếu không có bảo đảm cụ thể. | Có quy tắc thứ tự riêng; cùng loại thường được nhận theo thứ tự queue. |
| Mục tiêu | Thông báo trạng thái/sự kiện điều khiển. | Một số giao thức cần nhiều notification riêng biệt. |

Real-time signal vẫn không phải message queue không giới hạn. Queue có thể đầy, giới hạn tài nguyên có thể áp dụng và ứng dụng vẫn cần xử lý lỗi khi gửi hoặc nhận.

Nếu mọi sự kiện phải được giữ lại, có payload lớn hoặc cần acknowledgment, một queue/message channel thường phù hợp hơn signal.

## 8. Che tín hiệu trong vùng tới hạn

Một vùng tới hạn có thể cần tránh bị một handler cụ thể chạy chen vào giữa lúc cấu trúc dữ liệu đang ở trạng thái tạm thời. Trong POSIX, chương trình có thể lưu mask hiện tại, block các signal cần kiểm soát, thực hiện cập nhật, rồi khôi phục mask ban đầu.

~~~text
old_mask = get_current_mask()
block(signals_to_defer)

try:
    cập nhật invariant trong vùng tới hạn
finally:
    restore_mask(old_mask)
~~~

Đây là mã giả. Trên POSIX, pthread_sigmask thường được dùng để thay đổi mask của thread hiện tại. Việc khôi phục mask cũ quan trọng hơn việc luôn gọi unblock một tập signal cố định.

### 8.1. Khôi phục mask cũ thay vì đoán trạng thái trước đó

Một hàm có thể được gọi khi caller đã block một số signal từ trước. Nếu hàm tự ý unblock toàn bộ khi kết thúc, nó vô tình thay đổi chính sách của caller.

Mẫu đúng là lưu trạng thái cũ và phục hồi chính xác trạng thái đó. Điều này cũng giúp các vùng block lồng nhau hoạt động theo quy tắc dễ hiểu hơn.

## 9. Mask lồng nhau và quản lý phạm vi

Nếu nhiều lớp code cùng thay đổi mask, cần có quy tắc ownership rõ:

1. Lớp ngoài lưu mask ban đầu.
2. Lớp trong block thêm signal cần thiết.
3. Lớp trong phục hồi mask mà nó nhận lúc bắt đầu.
4. Lớp ngoài tiếp tục công việc và cuối cùng phục hồi mask ban đầu.

Không nên dùng một biến global duy nhất để lưu mask cho nhiều thread. Mask là trạng thái theo thread trong mô hình POSIX; mỗi thread cần quản lý riêng.

Một abstraction kiểu scope guard hoặc cleanup handler có thể giúp khôi phục mask trên mọi đường thoát, gồm return sớm và lỗi. Nếu có cancellation của thread, cần xét thứ tự cleanup và trạng thái mask sau khi cancellation được xử lý.

## 10. Signal handler không phải callback thông thường

Signal handler có thể chạy bất đồng bộ tại một thời điểm khó dự đoán, chen vào luồng đang thực hiện bất kỳ đoạn code nào. Handler không được giả định rằng chương trình đang ở trạng thái ổn định hoặc các lock nội bộ đều có thể sử dụng an toàn.

Trong POSIX, handler chỉ nên gọi các thao tác được quy định là **async-signal-safe**. Nhiều hàm tiện ích thông thường không an toàn trong handler, ví dụ thao tác cấp phát bộ nhớ, nhiều hàm thư viện chuẩn, logging có buffer hoặc khóa mutex.

### 10.1. Vì sao gọi hàm thông thường trong handler nguy hiểm?

Giả sử thread đang gọi printf và bị signal ngắt. Nếu handler lại gọi printf, hai lần thực thi có thể cùng truy cập trạng thái nội bộ của thư viện I/O. Tương tự, nếu thread bị ngắt khi đang giữ mutex rồi handler cố lấy chính mutex đó, handler có thể tự deadlock với luồng đã bị ngắt.

Handler nên làm rất ít việc:

- Ghi nhận một cờ trạng thái phù hợp.
- Gửi một notification an toàn tới event loop nếu API cho phép.
- Trả về để luồng tiếp tục ở ngữ cảnh bình thường.

Không nên parse file, cấp phát bộ nhớ, gọi mạng, log phức tạp hoặc thực hiện shutdown toàn bộ ứng dụng ngay trong handler.

## 11. Cờ báo và volatile sig_atomic_t

Trong chương trình C/POSIX, một mẫu thường gặp là handler chỉ gán một biến cờ có kiểu volatile sig_atomic_t; vòng lặp chính kiểm tra cờ rồi thực hiện công việc bình thường.

~~~text
signal_handler:
    shutdown_requested = 1
    return

main_loop:
    while running:
        xử lý công việc bình thường
        nếu shutdown_requested:
            bắt đầu graceful shutdown
~~~

Đây là ví dụ theo mô hình C. volatile sig_atomic_t được thiết kế cho một số tương tác đơn giản giữa handler và luồng bị ngắt trong cùng chương trình; nó không phải primitive đồng bộ đa luồng tổng quát, không thay thế atomic/thread synchronization và không bảo vệ một cấu trúc dữ liệu phức tạp.

Nếu nhiều thread cùng đọc/ghi trạng thái, cần dùng cơ chế đồng bộ phù hợp với memory model và quy tắc signal của nền tảng. Không được giả định mọi thao tác atomic của thư viện đều async-signal-safe; nếu dùng atomic trong handler, phải xét yêu cầu lock-free và hợp đồng ngôn ngữ/API.

## 12. Chờ tín hiệu nguyên tử để tránh lost wakeup

Một race phổ biến:

1. Chương trình kiểm tra cờ pending và thấy chưa có yêu cầu.
2. Signal tới và handler cập nhật cờ.
3. Chương trình đi ngủ chờ signal mới.
4. Không còn signal mới để đánh thức; chương trình có thể ngủ trong khi điều kiện đã đúng.

Trong POSIX, các API như sigsuspend, pselect hoặc ppoll cung cấp cách thay đổi mask và chờ theo một thao tác phối hợp nguyên tử theo semantics API, giúp tránh khoảng trống giữa unblock và sleep.

~~~mermaid
sequenceDiagram
    participant T as Thread chờ
    participant K as Kernel
    T->>K: Thiết lập mask chờ và ngủ nguyên tử
    K->>T: Signal đến
    K->>T: Đánh thức / phân phối theo mask
    T->>T: Kiểm tra lại điều kiện
~~~

Điểm quan trọng: sau khi thức dậy, chương trình vẫn phải kiểm tra lại điều kiện trong vòng lặp. Việc được đánh thức không bảo đảm điều kiện nghiệp vụ vẫn đúng; có thể có wakeup giả hoặc một thread khác đã xử lý trạng thái trước.

## 13. Chờ signal đồng bộ bằng sigwait

Thay vì chạy handler bất đồng bộ, một chương trình POSIX có thể block tập signal cần quản lý rồi dùng sigwait hoặc API tương đương để nhận signal đồng bộ trong một thread chuyên trách.

Mô hình:

1. Thread khởi tạo block tập signal cần quản lý.
2. Tạo các worker; worker mới thường kế thừa mask của thread tạo trong POSIX.
3. Một signal-management thread gọi sigwait trên tập signal đã block.
4. Khi nhận signal, thread quản lý chuyển nó thành event nội bộ, cập nhật trạng thái hoặc yêu cầu shutdown.

~~~mermaid
flowchart TD
    A["Thread khởi tạo"]
    B["Block tập signal quản lý"]
    C["Tạo worker threads"]
    D["Signal manager: sigwait"]
    E["Signal được nhận đồng bộ"]
    F["Phát application event"]
    G["Worker / event loop xử lý"]
    A --> B --> C
    B --> D --> E --> F --> G
~~~

Ưu điểm là xử lý signal trong ngữ cảnh thread bình thường, có thể dùng nhiều API thông thường theo quy tắc thread, thay vì bị giới hạn bởi async-signal-safe handler. Cần bảo đảm các thread khác vẫn block tập signal đó để signal không bị phân phối tới nơi ngoài dự kiến.

## 14. Thiết lập mask trước khi tạo worker

Trong chương trình đa luồng, nếu mục tiêu là tập trung một nhóm signal vào signal-management thread, nên block chúng ở thread khởi tạo trước khi tạo worker. Theo POSIX, thread mới kế thừa signal mask của thread tạo nó.

Nếu tạo worker trước rồi mới block ở thread chính, worker có thể đã để signal được phép nhận. Khi đó process-directed signal có thể được phân phối tới worker thay vì thread quản lý.

Đây là quy tắc khởi tạo quan trọng. Nó cần được thực hiện sớm, trước khi thư viện hoặc thành phần khác tạo thread nền mà chương trình không kiểm soát trực tiếp.

### 14.1. Fork và exec

Trong POSIX, child process thường kế thừa signal mask của parent khi fork; exec giữ signal mask. Disposition của signal có quy tắc riêng khi exec: handler đã cài thường được đặt lại về default, còn disposition ignore có quy tắc duy trì riêng.

Vì vậy, tiến trình con có thể bắt đầu với signal bị block ngoài dự kiến nếu parent không chuẩn bị mask trước khi spawn. Khi khởi chạy child, cần xác định mask/disposition mà child cần và khôi phục/chỉnh sửa theo hợp đồng tạo process.

## 15. Hoãn signal bằng event loop

Một chương trình event-driven thường muốn mọi công việc được thực hiện trong event loop thay vì trong signal handler. Có một số cách tích hợp tùy nền tảng:

- Handler đặt cờ và đánh thức event loop qua một primitive an toàn.
- Dùng self-pipe: handler ghi một byte notification vào pipe non-blocking; event loop theo dõi đầu đọc.
- Dùng API nhận signal thành file descriptor hoặc event source, ví dụ signalfd trên Linux hoặc cơ chế tương đương trên nền tảng khác.
- Dùng signal-waiting thread rồi gửi event vào queue của event loop.

~~~mermaid
flowchart LR
    A["OS signal"]
    B["Cơ chế notification an toàn"]
    C["Event loop"]
    D["Application event"]
    E["Graceful shutdown / reload"]
    A --> B --> C --> D --> E
~~~

Mục tiêu là handler hoặc lớp tiếp nhận chỉ chuyển tín hiệu thành notification nhỏ; phần logic ứng dụng chạy ở ngữ cảnh bình thường, nơi có thể khóa, cấp phát, log và gọi API theo quy tắc thông thường.

### 15.1. Self-pipe cần xử lý pipe đầy

Self-pipe thường được cấu hình non-blocking. Nếu pipe đầy, write notification có thể thất bại với trạng thái would-block. Điều này không nhất thiết làm mất yêu cầu nếu chương trình có cờ pending riêng và event loop kiểm tra cờ sau khi thức dậy.

Không nên dùng mỗi byte trong pipe làm bộ đếm sự kiện chính xác nếu signal có thể coalesce hoặc pipe có thể đầy. Self-pipe là cơ chế đánh thức; trạng thái ứng dụng nên được lưu ở nơi có semantics phù hợp.

## 16. Signal masking không phải message queue

Masking giúp trì hoãn delivery nhưng không tự cung cấp hàng đợi không giới hạn. Standard signal cùng loại có thể coalesce khi pending; vì thế nhiều lần phát có thể chỉ được quan sát như một pending signal.

Nếu chương trình cần đếm chính xác mọi lần xảy ra hoặc cần payload, hãy dùng:

- Pipe hoặc socket.
- Queue trong process có đồng bộ.
- Message queue của hệ điều hành.
- Event counter hoặc primitive notification có semantics đếm.
- Giao thức message giữa process.

Chọn cơ chế theo yêu cầu: chỉ cần biết “có yêu cầu shutdown” khác với cần nhận mọi sample sensor hoặc mọi giao dịch.

## 17. Signal có thể ngắt system call

Signal có thể được phân phối khi thread đang ở trong một system call. Tùy API, signal disposition, cờ restart và hệ điều hành, system call có thể tự khởi động lại hoặc trả lỗi interrupted (ví dụ EINTR trên POSIX).

Ứng dụng cần biết API nào có thể bị ngắt:

- Read/write trên file hoặc socket.
- Chờ readiness.
- Sleep/timer.
- Chờ child process.
- Chờ khóa hoặc primitive đồng bộ.

Không nên retry mọi lỗi vô điều kiện. Với EINTR, có thể cần lặp lại thao tác nếu chưa có tiến triển và điều kiện vẫn phù hợp; với partial progress, phải cập nhật offset trước khi retry. Với timeout, cần tính lại thời gian còn lại theo deadline tổng để tránh kéo dài vô hạn.

## 18. Masking không thay thế synchronization

Chặn signal trong một thread chỉ điều khiển việc phân phối signal tới thread đó theo semantics nền tảng. Nó không tự khóa dữ liệu dùng chung trước các thread khác.

Ví dụ, thread A block SIGUSR1 rồi cập nhật biến shared. Thread B vẫn có thể truy cập biến đó đồng thời. Signal mask không ngăn data race giữa A và B.

Để bảo vệ dữ liệu giữa nhiều thread, cần mutex, atomic, message passing hoặc cơ chế đồng bộ phù hợp. Signal masking chỉ giải quyết một phần vấn đề reentrancy/handler interruption trong phạm vi signal.

## 19. Signal handler và mutex có thể tự gây deadlock

Giả sử thread A đang giữ mutex M và bị signal handler ngắt. Handler cố lấy M. Thread A không thể tiếp tục để nhả M cho tới khi handler trả về; handler lại chờ M. Đây là deadlock ngay trong cùng thread.

Ngay cả khi handler không lấy cùng mutex, nó có thể gọi logger hoặc allocator sử dụng lock khác. Nếu signal ngắt đúng lúc lock nội bộ đó đang được giữ, handler vẫn có thể treo.

Đó là lý do handler phải tuân thủ danh sách async-signal-safe và giữ logic tối thiểu. Không nên dùng signal handler như callback ứng dụng thông thường.

## 20. Những signal không thể hoặc không nên che

Trong POSIX:

- SIGKILL và SIGSTOP không thể bị bắt, block hoặc ignore.
- Một số signal đồng bộ do lỗi thực thi hiện tại tạo ra, như SIGSEGV hoặc SIGFPE, không nên được block để trì hoãn xử lý.
- Với một số trường hợp signal đồng bộ do phần cứng tạo ra nhưng bị block, hành vi có thể không xác định theo chuẩn.

Signal đồng bộ khác signal bất đồng bộ từ bên ngoài. Ví dụ lỗi truy cập bộ nhớ có thể được tạo bởi chính lệnh mà thread đang thực hiện; trì hoãn nó không biến trạng thái thực thi thành an toàn.

Không dùng signal mask như cơ chế phục hồi chung cho lỗi bộ nhớ hoặc lỗi CPU. Những tình huống đó cần cơ chế xử lý lỗi riêng và thường là kết thúc tiến trình hoặc phục hồi ở mức được nền tảng hỗ trợ.

## 21. Shutdown và reload an toàn

Một mẫu phổ biến là signal handler chỉ ghi nhận yêu cầu:

- SIGTERM: yêu cầu tiến trình dừng có trật tự trên nhiều hệ POSIX.
- SIGHUP: thường được ứng dụng Unix dùng làm tín hiệu reload cấu hình, nhưng semantics ứng dụng do chương trình định nghĩa.
- SIGINT: thường xuất hiện khi người dùng yêu cầu ngắt từ terminal.

Ứng dụng chuyển signal thành event nội bộ rồi:

1. Ngừng nhận công việc mới.
2. Thông báo worker dừng tại điểm an toàn.
3. Hoàn tất hoặc hủy công việc đang chạy theo deadline.
4. Flush dữ liệu cần thiết.
5. Đóng handle và giải phóng tài nguyên.
6. Ghi nhận trạng thái kết thúc.

Không nên thực hiện toàn bộ quy trình shutdown trong handler. Handler có thể chạy ở thời điểm bất kỳ và bị giới hạn nghiêm ngặt về thao tác an toàn.

## 22. Khác biệt giữa POSIX, Windows và runtime khác

Không phải mọi nền tảng đều có signal mask theo POSIX:

| Nền tảng/mô hình | Cơ chế liên quan | Lưu ý |
| --- | --- | --- |
| POSIX | Signal disposition, per-thread mask, pending signal, sigwait. | Có semantics được chuẩn hóa nhưng vẫn có khác biệt hệ điều hành/API. |
| Linux | POSIX signal và các API như signalfd. | signalfd là phần mở rộng Linux, không phải POSIX portable. |
| BSD/macOS | POSIX signal cùng cơ chế event như kqueue. | Chi tiết tích hợp event và signal phụ thuộc API hệ thống. |
| Windows | Console control handler, process/thread events, exception/APC và waitable objects. | Không có signal mask POSIX tương đương cho mọi trường hợp. |
| Managed runtime | Runtime có thể ánh xạ một số OS signal thành callback hoặc event riêng. | Không nên giả định mọi signal được expose trực tiếp hoặc có cùng thread semantics. |

Một lớp runtime portable nên định nghĩa abstraction như shutdown request, reload event hoặc child-exit notification, rồi ánh xạ sang cơ chế của nền tảng. Không nên để logic nghiệp vụ phụ thuộc trực tiếp vào một signal number hoặc API chỉ có trên một OS nếu ứng dụng cần chạy đa nền tảng.

## 23. Chẩn đoán sự cố signal và event

Khi signal không được xử lý, xử lý trễ hoặc đi vào sai thread, cần kiểm tra:

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Disposition là gì? | Default, ignore hay handler. |
| Thread nào block signal? | Mask của từng thread, không chỉ thread chính. |
| Signal hướng tới đâu? | Process-directed hay thread-directed. |
| Signal có pending không? | Phân biệt blocked với ignored/discarded. |
| Loại signal nào? | Standard coalescing hay real-time queue. |
| Handler có an toàn không? | Có gọi lock, allocator, logger hoặc API không an toàn không? |
| Thread quản lý đã khởi tạo chưa? | Mask đã được thiết lập trước khi spawn worker chưa? |
| Event loop có được đánh thức không? | Self-pipe/notification có đầy hoặc bị bỏ lỡ không? |
| System call có bị EINTR không? | Retry có bảo toàn offset/deadline không? |
| Nền tảng nào? | POSIX, Windows, container hay runtime riêng. |

### 23.1. Triệu chứng và hướng điều tra

- **Handler chạy trên worker không dự kiến:** kiểm tra process-directed signal và mask của mọi thread.
- **Signal chỉ được xử lý một lần dù gửi nhiều lần:** kiểm tra standard signal coalescing.
- **Chương trình treo trong handler:** tìm mutex, logging, allocator hoặc callback không async-signal-safe.
- **Signal manager không nhận signal:** kiểm tra worker có được tạo sau khi block mask hay không.
- **Event loop ngủ dù cờ đã bật:** kiểm tra race giữa check và wait; dùng cơ chế wait nguyên tử hoặc notification.
- **System call trả lỗi gián đoạn:** kiểm tra EINTR, partial progress và deadline còn lại.
- **Shutdown bị trễ:** xác định cancellation point và worker đang giữ tài nguyên nào.
- **Signal không thể trì hoãn an toàn:** kiểm tra đó có phải synchronous fault hay signal không thể block không.

## 24. Những nhầm lẫn thường gặp

**“Block signal là ignore signal.”** Không. Block thường trì hoãn delivery và để signal pending; ignore là disposition bỏ qua signal.

**“Mask của thread chính áp dụng cho mọi thread.”** Không. Trong POSIX, mỗi thread có mask riêng.

**“Process-directed signal luôn chạy trên main thread.”** Không. Hệ điều hành có thể chọn một thread đủ điều kiện theo quy tắc phân phối.

**“Gửi cùng standard signal nhiều lần thì handler chạy đủ số lần.”** Không. Các lần phát có thể coalesce khi signal đang pending.

**“Handler có thể gọi mọi hàm thư viện.”** Không. Handler bị giới hạn bởi async-signal-safe operations.

**“Signal masking bảo vệ shared data giữa mọi thread.”** Không. Nó không thay thế mutex/atomic hoặc synchronization.

**“sigwait có thể nhận signal bất kể thread khác block hay không.”** Không. Cần thiết lập mask nhất quán để signal được giữ cho luồng chờ theo thiết kế.

**“Unblock rồi mới sleep luôn an toàn.”** Không. Signal có thể đến giữa hai bước; dùng API chờ phối hợp mask nguyên tử.

**“Mọi signal đều có thể block rồi xử lý sau.”** Không. SIGKILL/SIGSTOP không thể block; synchronous fault không phù hợp để trì hoãn như signal điều khiển.

**“Signal là message queue.”** Không. Signal không bảo đảm giữ mọi lần phát hoặc payload tổng quát; dùng queue khi cần semantics message.

## 25. Tình huống tự kiểm tra

**Tình huống A — Block và pending.** Thread block một standard signal rồi signal phát sinh. Handler có chạy ngay không? **Không.** Signal thường ở trạng thái pending cho tới khi được phép phân phối theo disposition.

**Tình huống B — Hai thread.** Thread A block SIGTERM, thread B không block. Một process-directed SIGTERM có thể được gửi tới đâu? **Có thể tới thread B**, nếu thread đó đủ điều kiện nhận theo quy tắc nền tảng.

**Tình huống C — Standard signal lặp.** Cùng một standard signal phát sinh nhiều lần khi đang pending. Có thể nhận đủ mọi lần không? **Không.** Những lần phát có thể coalesce thành một pending indication.

**Tình huống D — Lock trong handler.** Thread đang giữ mutex rồi bị signal ngắt; handler lấy cùng mutex. Rủi ro gì? **Deadlock trong cùng thread**, vì thread bị ngắt chưa thể nhả khóa.

**Tình huống E — Signal manager.** Vì sao cần block signal trước khi tạo worker? **Worker kế thừa mask của thread tạo trong POSIX; việc block sớm giúp các worker không nhận signal ngoài ý muốn.**

**Tình huống F — Race khi chờ.** Chương trình kiểm tra cờ rồi unblock signal rồi sleep. Có thể bỏ lỡ wakeup không? **Có.** Dùng sigsuspend/pselect/ppoll hoặc cơ chế phối hợp tương đương để tránh khoảng trống check-to-sleep.

**Tình huống G — Event loop.** Handler ghi notification vào self-pipe nhưng pipe đầy. Điều gì cần bảo đảm? **Có trạng thái pending riêng hoặc cơ chế coalesce để event loop vẫn biết cần xử lý; không coi mỗi byte là bộ đếm sự kiện chính xác.**

**Tình huống H — Signal và data race.** Thread A block signal rồi cập nhật biến shared; thread B cùng truy cập biến. Mask có bảo vệ dữ liệu giữa hai thread không? **Không.** Cần synchronization đa luồng phù hợp.

**Tình huống I — SIGSEGV.** Có nên block SIGSEGV để xử lý sau critical section không? **Không.** Đây thường là synchronous fault của lệnh hiện tại; trì hoãn không làm trạng thái thực thi an toàn.

**Tình huống J — Cần đếm mọi sự kiện.** Một ứng dụng cần nhận chính xác từng notification có payload. Có nên dùng standard signal không? **Không nên.** Dùng message queue, pipe, socket hoặc cơ chế có semantics queue phù hợp.

## 26. Ghi nhớ

Trong mô hình POSIX, **disposition** quyết định cách xử lý signal, **mask** quyết định signal nào đang bị chặn ở từng thread, còn **pending** biểu thị signal đã phát sinh nhưng chưa được phân phối. Block thường trì hoãn chứ không đồng nghĩa ignore; standard signal có thể coalesce, trong khi real-time signal có queue với giới hạn riêng. Process-directed signal có thể được phân phối tới một thread đủ điều kiện, vì vậy mask của một thread không đại diện cho cả process.

Hãy giữ signal handler ngắn và chỉ dùng thao tác async-signal-safe; chuyển công việc thật sang event loop hoặc signal-waiting thread. Thiết lập mask trước khi tạo worker, lưu và khôi phục mask cũ, tránh race giữa kiểm tra và chờ bằng API phối hợp nguyên tử, và dùng mutex/atomic riêng để bảo vệ dữ liệu giữa các thread. Không xem signal masking là message queue hoặc cơ chế phục hồi synchronous fault. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, với semantics cụ thể phụ thuộc nền tảng.
