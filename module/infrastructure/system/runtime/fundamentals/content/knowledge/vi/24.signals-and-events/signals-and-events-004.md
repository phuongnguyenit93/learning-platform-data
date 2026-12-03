# Đăng ký bộ xử lý, hành vi mặc định và phạm vi nhận thông báo

Một chương trình đang chạy có thể nhận thông báo rằng người dùng yêu cầu dừng, tiến trình con đã kết thúc, thiết bị có sự kiện, bộ hẹn giờ đã hết hạn hoặc một thành phần khác vừa hoàn thành công việc. Runtime và hệ điều hành cần một cơ chế để chuyển thông báo tới đúng nơi xử lý. Cơ chế đó có thể là **signal (tín hiệu)** do hệ điều hành cung cấp, hoặc **event (sự kiện)** do runtime, thư viện, thiết bị hay ứng dụng phát ra.

Khi thiết kế cơ chế nhận thông báo, cần trả lời ba câu hỏi:

1. **Ai đăng ký xử lý?** Thành phần nào thiết lập handler, callback hoặc subscription?
2. **Điều gì xảy ra nếu không có bộ xử lý tùy chỉnh?** Hệ thống có hành vi mặc định nào, có bỏ qua hay lưu thông báo không?
3. **Thông báo được gửi trong phạm vi nào?** Một luồng, một tiến trình, một đối tượng, một queue, một session hay toàn hệ thống?

Bài học thuộc chương **Tín hiệu và sự kiện** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Signal POSIX được dùng làm ví dụ cụ thể cho cơ chế tín hiệu của hệ điều hành; event subscription được trình bày như mô hình tổng quát có thể xuất hiện trong runtime, GUI, I/O, thiết bị và dịch vụ. Tên API, hành vi mặc định, quy tắc thread/process và khả năng đăng ký phụ thuộc nền tảng.

## 1. Signal và event là gì?

**Signal (tín hiệu)** là một thông báo có định danh được hệ điều hành hoặc môi trường thực thi gửi tới tiến trình hay luồng để biểu thị một sự kiện cần chú ý. Trong hệ thống POSIX, signal có thể báo thao tác từ terminal, lỗi đồng bộ khi thực thi, trạng thái tiến trình con hoặc yêu cầu kết thúc.

**Event (sự kiện)** là một thông báo biểu diễn một điều đã xảy ra trong hệ thống hoặc trong ứng dụng. Event có thể được đưa vào event loop, queue, callback registry hoặc cơ chế subscription. Ví dụ: dữ liệu socket sẵn sàng, nút được nhấn, tác vụ hoàn tất, timer hết hạn hoặc kết nối bị đóng.

Hai khái niệm có điểm chung là chuyển thông tin về một sự kiện tới thành phần quan tâm, nhưng semantics khác nhau:

| Đặc điểm | Signal | Event tổng quát |
| --- | --- | --- |
| Nguồn | Kernel, tiến trình khác hoặc cơ chế hệ thống | Runtime, thư viện, thiết bị, ứng dụng hoặc dịch vụ |
| Đơn vị nhận | Tiến trình hoặc luồng theo quy tắc nền tảng | Subscriber, callback, queue, object hoặc event loop |
| Hành vi mặc định | Có thể được hệ điều hành định nghĩa cho từng signal | Do event source, runtime hoặc ứng dụng quy định |
| Đăng ký | Thay đổi disposition/handler hoặc mask theo API | Đăng ký callback/subscription với nguồn sự kiện |
| Ngữ cảnh xử lý | Có thể chạy bất đồng bộ trong luồng bị chọn | Thường chạy theo event loop/dispatcher hoặc worker |
| Lưu trữ và giao lại | Thường hạn chế; nhiều signal có thể bị gộp | Tùy queue, broker và delivery contract |

Không nên xem mọi callback là signal handler. Một callback event thông thường có thể gọi nhiều API, cấp phát bộ nhớ hoặc chờ; signal handler bất đồng bộ thường bị giới hạn nghiêm ngặt về thao tác an toàn.

## 2. Vòng đời của một signal

Một signal có thể được tạo bởi nhiều nguồn:

- Người dùng nhấn tổ hợp phím trong terminal.
- Một tiến trình gửi signal tới tiến trình khác.
- Kernel phát hiện điều kiện đặc biệt trong lúc thực thi.
- Bộ hẹn giờ hoặc cơ chế hệ thống phát signal.
- Một tiến trình con thay đổi trạng thái.

Vòng đời khái quát:

1. Signal được phát sinh.
2. Kernel xác định đích theo loại signal và cách gửi.
3. Signal có thể được đánh dấu pending nếu chưa thể giao ngay.
4. Kernel xét disposition và mask của tiến trình/luồng.
5. Signal được giao tới ngữ cảnh thực thi phù hợp hoặc tiếp tục pending.
6. Hành vi mặc định được áp dụng hoặc handler tùy chỉnh được chạy.
7. Sau khi xử lý, luồng tiếp tục, bị dừng, kết thúc hoặc chuyển sang trạng thái khác theo semantics.

~~~mermaid
flowchart TD
    A["Signal được phát sinh"] --> B["Kernel xác định đích"]
    B --> C{"Signal đang bị block?"}
    C -- "Có" --> D["Đánh dấu pending"]
    D --> E["Mask cho phép giao"]
    C -- "Không" --> F["Chọn ngữ cảnh nhận"]
    E --> F
    F --> G{"Disposition"}
    G -- "Default" --> H["Áp dụng hành vi mặc định"]
    G -- "Ignore" --> I["Bỏ qua theo semantics"]
    G -- "Handler" --> J["Chạy signal handler"]
    J --> K["Tiếp tục hoặc quay lại luồng"]
~~~

Đây là mô hình giải thích. Chi tiết pending, chọn thread và thời điểm giao phụ thuộc signal type, hệ điều hành và trạng thái tiến trình.

## 3. Signal disposition: default, ignore và handler

Trong mô hình POSIX, mỗi signal có một **disposition (cách xử lý)**. Các lựa chọn chính:

1. **Default:** để hệ thống thực hiện hành vi mặc định của signal.
2. **Ignore:** yêu cầu bỏ qua signal theo quy tắc được phép.
3. **Catch:** đăng ký handler tùy chỉnh để xử lý khi signal được giao.

Disposition trả lời câu hỏi "signal này được xử lý theo cách nào?". Nó khác với signal mask, vốn trả lời "luồng nào hiện không nhận signal này?".

| Disposition | Ý nghĩa | Kết quả có thể gặp |
| --- | --- | --- |
| Default | Dùng hành vi do hệ thống định nghĩa | Kết thúc, bỏ qua, dừng, tiếp tục hoặc tạo core dump tùy signal |
| Ignore | Bỏ qua signal | Signal không gọi handler và không thực hiện default action |
| Handler | Chạy hàm xử lý đã đăng ký | Chương trình thực hiện phản ứng tùy chỉnh trong giới hạn an toàn |

Không phải mọi signal đều có thể bị bắt hoặc bỏ qua. Một số signal được dành cho điều khiển tiến trình và không cho phép thay đổi disposition hoặc block. Cần xem tài liệu hệ điều hành.

## 4. Hành vi mặc định của signal

Hành vi mặc định (default action) do hệ điều hành quy định cho từng loại signal. Trong hệ thống POSIX, các nhóm hành vi thường gặp:

- **Terminate:** kết thúc tiến trình.
- **Core dump:** kết thúc và có thể tạo core dump phục vụ chẩn đoán.
- **Ignore:** không tạo hành động đáng kể đối với tiến trình.
- **Stop:** tạm dừng tiến trình.
- **Continue:** tiếp tục tiến trình đang bị dừng.

Ví dụ một số signal phổ biến trong hệ thống POSIX:

| Signal | Ý nghĩa thường gặp | Default action điển hình |
| --- | --- | --- |
| SIGINT | Ngắt từ terminal, thường do người dùng yêu cầu | Kết thúc |
| SIGTERM | Yêu cầu tiến trình kết thúc có kiểm soát | Kết thúc |
| SIGKILL | Buộc kết thúc tiến trình | Kết thúc; không thể catch/ignore/block |
| SIGSTOP | Dừng tiến trình | Stop; không thể catch/ignore/block |
| SIGCONT | Tiếp tục tiến trình đang dừng | Continue |
| SIGCHLD | Trạng thái tiến trình con thay đổi | Ignore theo default semantics phổ biến |
| SIGPIPE | Ghi vào pipe/socket không còn reader theo một số điều kiện | Kết thúc |
| SIGSEGV | Truy cập bộ nhớ không hợp lệ | Core dump |
| SIGALRM | Timer alarm hết hạn | Kết thúc |

Bảng là ví dụ theo POSIX phổ biến; default action và chi tiết từng signal cần xác minh trên nền tảng đích. Một số signal có semantics phức tạp hơn tên gọi ngắn gọn trong bảng.

### 4.1. Vì sao default action tồn tại?

Default action cung cấp hành vi dự phòng để chương trình vẫn có phản ứng xác định khi không đăng ký handler. Ví dụ, nếu tiến trình nhận yêu cầu kết thúc mà không có handler tùy chỉnh, hệ điều hành có thể kết thúc tiến trình theo mặc định.

Default action cũng tránh yêu cầu mọi chương trình phải tự viết handler cho mọi loại tín hiệu. Với lỗi nghiêm trọng như truy cập bộ nhớ sai, kết thúc tiến trình và tạo core dump có thể hữu ích hơn việc tiếp tục chạy trong trạng thái không đáng tin cậy.

### 4.2. Ignore không đồng nghĩa với block

Hai cơ chế này khác nhau:

- **Ignore disposition:** signal được cấu hình để bỏ qua.
- **Blocked signal:** signal tạm thời không được giao tới luồng; nó có thể ở trạng thái pending.

Nếu signal bị block rồi sau đó được unblock, signal pending có thể được giao theo quy tắc của hệ thống. Signal có disposition ignore thường bị bỏ qua theo semantics riêng và không được xử lý như một handler đang chờ.

### 4.3. Không phải mọi signal đều nên catch

Signal biểu thị lỗi nghiêm trọng hoặc trạng thái không thể phục hồi không phải lúc nào cũng phù hợp để tiếp tục chương trình sau handler. Ví dụ, sau một lỗi bộ nhớ nghiêm trọng, trạng thái dữ liệu có thể đã bị hỏng. Handler chỉ nên thực hiện hành động tối thiểu, ghi nhận thông tin an toàn nếu có thể và để tiến trình kết thúc hoặc chuyển sang cơ chế phục hồi được thiết kế rõ ràng.

## 5. Đăng ký signal handler

**Signal handler** là hàm được gọi khi một signal đã đăng ký được giao tới tiến trình/luồng. Handler cho phép chương trình phản ứng tùy chỉnh thay vì chỉ dùng default action.

Trong POSIX, sigaction là giao diện thường được ưu tiên để thiết lập disposition vì có cấu trúc cấu hình rõ ràng hơn và cho phép chỉ định mask cùng flags.

Ví dụ pseudocode theo phong cách POSIX:

~~~c
struct sigaction action;

action.sa_handler = handle_signal;
sigemptyset(&action.sa_mask);
action.sa_flags = 0;

sigaction(SIGTERM, &action, NULL);
~~~

Đây là ví dụ minh họa cấu trúc API, không phải chương trình hoàn chỉnh. Cần khởi tạo đầy đủ cấu trúc, kiểm tra giá trị trả về, dùng đúng kiểu handler và tuân thủ async-signal-safety.

### 5.1. Handler có thể thay đổi disposition

Một chương trình có thể thay đổi cách xử lý signal trong vòng đời tiến trình, chẳng hạn:

- Ban đầu dùng default action.
- Khi khởi động dịch vụ, cài handler để ghi nhận yêu cầu shutdown.
- Khi bắt đầu giai đoạn teardown, chặn hoặc thay đổi cách xử lý một số signal theo chính sách.
- Trước khi kết thúc, khôi phục disposition ban đầu nếu hợp đồng thành phần yêu cầu.

Thay đổi disposition cần được phối hợp với các luồng khác vì trong mô hình POSIX, disposition của một signal là thuộc tính dùng chung ở cấp tiến trình.

### 5.2. Đăng ký handler không có nghĩa signal đã được xử lý ngay

Thiết lập handler chỉ thay đổi cách xử lý signal khi nó được giao trong tương lai. Nó không nhất thiết xử lý các signal đã xảy ra trước đó, và không bảo đảm một signal đang pending sẽ được giao ngay nếu vẫn bị block.

Thời điểm cài handler rất quan trọng. Nếu chương trình cần xử lý một signal ngay từ lúc khởi động, nên thiết lập disposition và mask phù hợp trước khi tạo worker hoặc bắt đầu hoạt động có thể phát sinh signal.

## 6. Signal handler phải an toàn trong ngữ cảnh bất đồng bộ

Signal có thể đến trong lúc luồng đang thực hiện gần như bất kỳ đoạn mã user-space nào. Handler có thể ngắt luồng giữa một thao tác chưa hoàn tất hoặc khi thư viện đang giữ trạng thái nội bộ.

Vì vậy, trong POSIX, handler bị ràng buộc bởi quy tắc **async-signal-safe**. Chỉ một tập thao tác được phép gọi an toàn trong ngữ cảnh signal handler. Gọi hàm thư viện không an toàn có thể gây deadlock, hỏng trạng thái nội bộ hoặc hành vi không xác định.

### 6.1. Những việc thường không nên làm trong handler

Tránh:

- Cấp phát hoặc giải phóng bộ nhớ nếu allocator không được bảo đảm async-signal-safe.
- Gọi logger hoặc formatter thông thường.
- Dùng mutex, condition variable hoặc khóa của ứng dụng.
- Gọi callback tùy ý.
- Thực hiện I/O phức tạp.
- Truy cập cấu trúc dữ liệu có thể đang bị luồng khác sửa.
- Thực hiện công việc dài hoặc chờ một điều kiện.

Ví dụ, nếu signal ngắt luồng ngay khi luồng đó đang giữ mutex của logger, handler gọi logger lần nữa có thể chờ chính mutex đang bị giữ. Luồng bị ngắt không thể tiếp tục để nhả khóa cho đến khi handler kết thúc, dẫn tới deadlock.

### 6.2. Handler tối thiểu

Một mẫu thường dùng là handler chỉ đặt một cờ an toàn theo quy tắc nền tảng:

~~~c
volatile sig_atomic_t shutdown_requested = 0;

void handle_termination(int signal_number) {
    shutdown_requested = 1;
}
~~~

Luồng điều khiển chính kiểm tra cờ ở điểm an toàn rồi thực hiện shutdown đầy đủ:

~~~text
while service_is_running:
    perform_normal_work()

    if shutdown_requested:
        stop_accepting_new_work()
        drain_or_cancel_pending_work()
        close_resources()
        exit_cleanly()
~~~

Đây là mẫu khái niệm cho POSIX C. volatile sig_atomic_t có mục đích giới hạn cho giao tiếp đơn giản giữa handler và luồng bị ngắt; nó không phải primitive đồng bộ tổng quát cho nhiều thread và không thay thế atomic/thread synchronization trong mọi tình huống.

### 6.3. Self-pipe hoặc cơ chế đánh thức an toàn

Nếu luồng chính đang chờ trong event loop, chỉ đặt cờ có thể không đủ để đánh thức nó ngay. Một kỹ thuật trên một số hệ thống POSIX là handler ghi một byte vào pipe không blocking; event loop theo dõi đầu đọc của pipe và thức dậy để xử lý công việc trong ngữ cảnh bình thường.

~~~mermaid
sequenceDiagram
    participant S as Signal handler
    participant P as Self-pipe
    participant L as Event loop
    participant M as Main logic
    S->>P: Ghi tín hiệu đánh thức tối thiểu
    P-->>L: File descriptor trở nên readable
    L->>M: Dispatch công việc shutdown
    M->>M: Thực hiện cleanup an toàn
~~~

Thao tác ghi pipe phải tuân thủ giới hạn async-signal-safe, xử lý pipe đầy và không được block trong handler. Self-pipe là kỹ thuật nền tảng cụ thể; hệ thống khác có thể cung cấp eventfd, signal-wait API hoặc cơ chế đánh thức riêng.

## 7. Signal disposition và signal mask là hai lớp khác nhau

Một lỗi thiết kế thường gặp là nhầm lẫn handler với mask:

- **Disposition** xác định default, ignore hay handler.
- **Mask** xác định signal nào hiện đang bị block đối với một luồng.

Một signal có thể đã đăng ký handler nhưng vẫn chưa được giao vì luồng đích đang block signal đó. Khi unblock, signal pending có thể được giao.

### 7.1. Block và unblock

Trong POSIX, luồng có thể thay đổi signal mask bằng API như pthread_sigmask hoặc sigprocmask theo ngữ cảnh được phép.

~~~text
block selected signals
perform a protected setup operation
unblock selected signals
~~~

Việc block/unblock thường được dùng để kiểm soát thời điểm handler có thể chạy, tránh signal đến giữa lúc trạng thái đang được thiết lập.

### 7.2. Pending signal

Signal đã phát sinh nhưng chưa được giao có thể được giữ ở trạng thái **pending**. Nguyên nhân có thể là signal đang bị block hoặc hệ thống chưa giao được ngay.

Pending không đồng nghĩa với một queue đầy đủ chứa mọi lần phát sinh. Với standard signals trong POSIX, nhiều lần phát sinh cùng loại có thể được gộp thành một pending indication; real-time signals có quy tắc queue riêng.

## 8. Phạm vi signal: process-directed và thread-directed

Trong chương trình đa luồng POSIX, cần phân biệt signal hướng tới tiến trình và signal hướng tới một luồng cụ thể.

- **Process-directed signal:** gửi tới tiến trình. Kernel chọn một luồng phù hợp trong tiến trình để giao theo signal mask và quy tắc hệ thống.
- **Thread-directed signal:** gửi trực tiếp tới một luồng cụ thể. Chỉ luồng đích nhận signal đó theo semantics tương ứng.

Disposition của signal là dùng chung ở cấp tiến trình, trong khi signal mask là thuộc tính của từng luồng. Đây là điểm quan trọng khi thiết kế chương trình đa luồng.

~~~mermaid
flowchart TD
    S["Process-directed signal"] --> K["Kernel xét các thread trong process"]
    K --> M{"Thread nào không block signal?"}
    M --> T1["Thread 1 đủ điều kiện"]
    M --> T2["Thread 2 đủ điều kiện"]
    M --> T3["Thread 3 đủ điều kiện"]
    T1 --> D["Một thread phù hợp được chọn"]
    T2 --> D
    T3 --> D
    D --> H["Handler chạy trong ngữ cảnh thread được chọn"]
~~~

Sơ đồ thể hiện nguyên tắc chọn một luồng phù hợp, không cam kết kernel luôn chọn cùng một thread. Nếu mọi luồng đều block signal, signal có thể pending ở cấp tiến trình cho tới khi có luồng phù hợp.

### 8.1. Disposition thường dùng chung, mask riêng từng thread

Trong mô hình POSIX:

- Handler/default/ignore disposition được thiết lập ở cấp tiến trình.
- Mỗi thread có signal mask riêng.
- Một signal gửi tới tiến trình có thể được giao cho một thread không block signal đó.
- Signal hướng tới thread được giao cho thread đích, không tự chuyển sang thread khác chỉ vì thread đích đang block.

Điều này có nghĩa thay đổi handler ở một thread không tạo ra handler riêng cho thread đó; nó thay đổi disposition chung của tiến trình.

### 8.2. Tạo thread mới

Thread mới thường kế thừa signal mask từ thread tạo ra theo POSIX, nhưng không có một bản disposition riêng. Nếu ứng dụng muốn tập trung xử lý signal trong một thread, cần thiết lập mask có chủ đích trước khi tạo worker để các thread khác không nhận process-directed signal ngoài dự kiến.

### 8.3. Tập trung nhận signal

Một kiến trúc phổ biến:

1. Luồng khởi động block các signal cần quản lý.
2. Tạo các worker; worker kế thừa mask đang block.
3. Một thread điều phối dùng API chờ signal đồng bộ, hoặc cơ chế tương ứng, để nhận signal.
4. Thread điều phối chuyển thông báo thành event nội bộ.
5. Event loop thực hiện shutdown/reload trong ngữ cảnh an toàn.

Trong POSIX, sigwait và các API liên quan có thể dùng để chờ signal đã được block thay vì chạy handler bất đồng bộ. Cách sử dụng cần tuân thủ quy tắc mask và signal được chọn.

## 9. Standard signals và real-time signals

POSIX phân biệt standard signals và real-time signals:

| Đặc điểm | Standard signals | Real-time signals |
| --- | --- | --- |
| Pending cùng loại nhiều lần | Có thể bị gộp | Có thể được queue theo semantics |
| Thứ tự | Không nên giả định thứ tự giữa các signal khác loại | Có quy tắc ordering riêng theo dải signal và nguồn |
| Payload | Hạn chế | Có thể mang giá trị dữ liệu kèm theo qua API phù hợp |
| Mục đích | Thông báo trạng thái/sự kiện hệ thống phổ biến | Thông báo ứng dụng cần queue hoặc dữ liệu bổ sung |

Real-time signal không có nghĩa hệ thống chắc chắn xử lý trong deadline thời gian thực. Tên gọi này mô tả một nhóm signal trong POSIX, không phải cam kết latency cứng.

Nếu ứng dụng cần giữ từng thông báo, standard signal có thể không phù hợp vì các lần phát sinh có thể bị coalesce. Có thể cần real-time signal, queue hoặc event broker với delivery contract rõ ràng.

## 10. Signal đồng bộ và bất đồng bộ

Một signal có thể phát sinh đồng bộ với thao tác của luồng hoặc bất đồng bộ từ nguồn bên ngoài.

- **Synchronous signal:** liên quan trực tiếp tới lệnh đang thực thi, ví dụ một số lỗi truy cập bộ nhớ hoặc lỗi số học.
- **Asynchronous signal:** phát sinh độc lập với vị trí lệnh hiện tại, ví dụ yêu cầu từ terminal hoặc signal do tiến trình khác gửi.

Sự khác nhau quan trọng vì synchronous fault thường gắn với trạng thái lỗi tại instruction cụ thể. Handler không thể tùy tiện bỏ qua rồi tiếp tục như thể lệnh lỗi chưa xảy ra; hành vi phục hồi cần được thiết kế theo kiến trúc và nguyên nhân lỗi.

Asynchronous signal có thể đến tại nhiều điểm khác nhau trong luồng thực thi, vì vậy handler phải giả định nó có thể ngắt một thao tác thư viện hoặc trạng thái ứng dụng đang dở dang.

## 11. Event subscription là gì?

Trong mô hình event tổng quát, một thành phần đăng ký quan tâm tới một loại sự kiện từ event source. Khi sự kiện xảy ra, hệ thống dispatch tới subscriber hoặc đưa event vào queue.

Các thành phần:

- **Event source:** nơi phát sinh sự kiện, ví dụ socket, timer, thiết bị hoặc service.
- **Event type:** loại sự kiện như readable, timeout, completed hoặc disconnected.
- **Subscriber/listener:** thành phần đăng ký nhận sự kiện.
- **Handler/callback:** logic được gọi khi event được dispatch.
- **Dispatcher/event loop:** nơi nhận và phân phối sự kiện.
- **Subscription token/registration:** định danh để hủy hoặc thay đổi đăng ký.

~~~mermaid
flowchart LR
    S1["Socket source"] --> E["Event dispatcher / queue"]
    S2["Timer source"] --> E
    S3["Device source"] --> E
    E --> H1["Network handler"]
    E --> H2["Timer handler"]
    E --> H3["Device handler"]
~~~

Một event source có thể có nhiều subscriber; một subscriber có thể quan tâm nhiều event type. Quy tắc này phụ thuộc framework và API.

## 12. Đăng ký và hủy đăng ký event handler

Một subscription thường có vòng đời:

1. Xác định event source.
2. Chọn event type hoặc điều kiện lọc.
3. Đăng ký callback/handler.
4. Nhận registration token hoặc handle.
5. Dispatcher gọi handler khi event phù hợp xảy ra.
6. Thành phần hủy subscription khi không còn quan tâm hoặc trước khi bị hủy.

Ví dụ pseudocode:

~~~text
subscription = event_source.subscribe(
    event_type = "completed",
    handler = on_task_completed
)

...

event_source.unsubscribe(subscription)
~~~

API thực tế có thể trả subscription object, numeric token hoặc không trả giá trị. Một số hệ thống dùng RAII/disposable object hoặc listener registry để quản lý lifetime.

### 12.1. Hủy subscription không nhất thiết hủy event đã được queue

Nếu event đã được dispatch hoặc đưa vào queue trước khi unsubscribe, callback có thể vẫn được gọi tùy semantics. Một số API bảo đảm hủy đồng bộ và chờ callback đang chạy kết thúc; một số chỉ ngăn event mới được lên lịch.

Do đó cần xác định:

- Unsubscribe có ngăn callback mới không?
- Callback đang chạy có được chờ hoàn tất không?
- Event đã queue có bị loại bỏ không?
- Có thể gọi unsubscribe từ chính callback không?
- Handler có thể chạy đồng thời ở nhiều worker không?

Không nên giải phóng trạng thái mà callback có thể còn tham chiếu tới trước khi bảo đảm subscription và callback đã hết lifetime.

### 12.2. Đăng ký lặp

Đăng ký cùng callback nhiều lần có thể tạo nhiều subscription hoặc được framework gộp lại. Nếu không biết semantics, ứng dụng có thể xử lý một event nhiều lần ngoài dự kiến.

Nên lưu registration token, định nghĩa rõ owner của subscription và hủy đăng ký đúng một lần theo hợp đồng API.

## 13. Phạm vi nhận event

Event có thể được giới hạn hoặc phân phối theo nhiều phạm vi:

| Scope | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Object-local** | Một đối tượng hoặc component | Event trạng thái của một connection |
| **Thread-local** | Một luồng hoặc event loop của luồng | Completion được dispatch trên loop của worker |
| **Process-local** | Một tiến trình | Event bus nội bộ của dịch vụ |
| **Session/request** | Một phiên hoặc request cụ thể | Hủy một request đang xử lý |
| **System-wide** | Nhiều tiến trình hoặc toàn hệ thống | Notification thiết bị hoặc service manager |
| **Distributed** | Nhiều máy hoặc service | Event qua broker hoặc message bus |

Scope quyết định ai có thể đăng ký, ai nhận được event và lifetime của subscription. Một event bus nội bộ tiến trình không tự gửi event sang tiến trình khác; muốn vượt ranh giới đó cần IPC, socket, broker hoặc cơ chế hệ thống.

### 13.1. Scope của callback và thread chạy callback

Một event được phát sinh trên thread A không có nghĩa handler chắc chắn chạy trên thread A. Dispatcher có thể:

- Gọi callback ngay trên thread phát sinh.
- Đưa event vào event loop của một thread cụ thể.
- Đưa event vào thread pool.
- Gửi event qua queue tới một process khác.

Handler phải hiểu rõ thread affinity của API. Nếu callback chạy trên worker bất kỳ, không được giả định có thể truy cập trực tiếp tài nguyên chỉ được phép dùng từ thread khác.

### 13.2. Event bubbling và propagation

Một số hệ thống event có mô hình propagation theo cây hoặc quan hệ cha-con, ví dụ GUI hoặc component tree. Event có thể đi từ target lên ancestor hoặc qua capture/bubble phase.

Đây là semantics của framework cụ thể, không phải thuộc tính chung của mọi event system. Với event bus hoặc queue thông thường, event có thể chỉ được định tuyến tới subscriber đã đăng ký.

## 14. Handler chạy trong ngữ cảnh nào?

Ngữ cảnh gọi handler ảnh hưởng những thao tác handler được phép thực hiện.

| Ngữ cảnh | Đặc điểm | Lưu ý |
| --- | --- | --- |
| Signal handler bất đồng bộ | Có thể ngắt luồng tại điểm không dự đoán trước | Chỉ dùng thao tác async-signal-safe theo nền tảng |
| Synchronous signal wait | Luồng chủ động chờ signal | Xử lý trong luồng bình thường, theo API |
| Event loop callback | Chạy trên dispatcher thread | Handler dài có thể chặn event loop |
| Worker-pool callback | Chạy trên worker | Có thể chạy song song; cần đồng bộ state |
| Device/interrupt callback | Có thể chạy trong ngữ cảnh bị giới hạn nghiêm ngặt | Phụ thuộc driver/OS; không gọi thao tác blocking tùy tiện |

Không nên áp dụng quy tắc của signal handler cho mọi event callback, cũng không nên giả định event callback luôn an toàn như hàm thông thường. Một số callback được gọi trong ngữ cảnh đặc biệt hoặc có ràng buộc thread affinity.

## 15. Thứ tự, queueing và coalescing

Một event system có thể:

- Giữ mọi event trong queue.
- Gộp nhiều event giống nhau thành một notification.
- Chỉ giữ trạng thái mới nhất.
- Bỏ event khi queue đầy.
- Áp dụng backpressure.
- Giao event ít nhất một lần hoặc có thể giao trùng.

Signal standard POSIX cũng có thể coalesce nhiều lần phát sinh cùng loại khi pending. Vì vậy, signal/event không phải lúc nào cũng là bộ đếm số lần sự kiện xảy ra.

Ví dụ, nếu timer phát signal mười lần trong lúc signal bị block, ứng dụng không nên giả định chắc chắn sẽ nhận mười handler call sau khi unblock. Nếu cần đếm mỗi tick, hãy dùng timer/event queue hoặc counter được bảo vệ theo semantics phù hợp.

### 15.1. Event queue đầy

Nếu producer phát event nhanh hơn consumer xử lý, queue có thể tăng đến giới hạn. Chính sách có thể:

- Block producer.
- Từ chối event mới.
- Drop event cũ hoặc mới.
- Gộp event cùng loại.
- Ghi tràn ra storage.
- Tăng số consumer.

Mỗi lựa chọn có trade-off về latency, memory, ordering và độ tin cậy. Ứng dụng cần chọn theo ý nghĩa event thay vì dùng một chính sách chung cho mọi loại thông báo.

### 15.2. Ordering không phải lúc nào cũng toàn cục

Một queue có thể bảo đảm thứ tự enqueue trong một partition, nhưng nhiều worker xử lý song song có thể hoàn tất không theo thứ tự đó. Nhiều source có thể phát event đồng thời và không có thứ tự tổng thể xác định.

Nếu thứ tự nghiệp vụ quan trọng, cần sequence number, key-based partitioning, serialization hoặc state machine có quy tắc ordering rõ ràng.

## 16. Lifetime và quyền sở hữu của handler

Handler thường tham chiếu tới state của component. Nếu component bị hủy nhưng subscription còn hoạt động, callback có thể truy cập vùng nhớ đã hết lifetime.

Một thiết kế an toàn cần xác định:

- Ai sở hữu subscription?
- Khi nào đăng ký?
- Khi nào hủy?
- Có callback đang chạy khi component bị dispose không?
- Callback có thể chạy đồng thời với teardown không?
- State có được bảo vệ bằng lock/atomic hoặc message passing không?

Một quy trình teardown khái quát:

~~~text
stop_accepting_new_events()
unsubscribe_from_sources()
wait_for_or_cancel_in_flight_callbacks()
release_handler_state()
destroy_component()
~~~

Thứ tự chính xác tùy framework. Nếu unsubscribe không chờ callback đang chạy, cần cơ chế reference counting, cancellation, join hoặc ownership khác để bảo đảm state còn sống đến khi callback kết thúc.

### 16.1. Tránh callback giữ tham chiếu không còn hợp lệ

Các nguồn lỗi thường gặp:

- Callback capture một object đã bị giải phóng.
- Subscription được giữ lâu hơn component.
- Timer vẫn hoạt động sau khi request kết thúc.
- Event đã queue được dispatch sau khi session đóng.
- Callback gọi lại teardown gây reentrancy.

Có thể dùng subscription token có scope, cancellation token, weak reference, reference counting hoặc structured concurrency tùy runtime.

## 17. Signal shutdown và event-driven cleanup

Một dịch vụ thường cần phản ứng với yêu cầu dừng. Trong POSIX, SIGTERM có thể được dùng làm yêu cầu kết thúc; SIGINT thường đến từ terminal. Thay vì thực hiện cleanup phức tạp ngay trong signal handler, handler có thể chuyển thông tin sang luồng điều phối.

Luồng điều phối thực hiện:

1. Ngừng nhận request mới.
2. Đánh dấu service đang shutdown.
3. Hủy hoặc drain công việc đang chờ theo policy.
4. Đóng listener và resource khi phù hợp.
5. Chờ worker kết thúc hoặc áp dụng timeout.
6. Flush dữ liệu cần thiết.
7. Giải phóng handle và kết thúc tiến trình.

~~~mermaid
flowchart TD
    A["Signal yêu cầu shutdown"] --> B["Handler tối thiểu / signal-wait thread"]
    B --> C["Phát internal shutdown event"]
    C --> D["Ngừng nhận công việc mới"]
    D --> E["Drain hoặc cancel queue"]
    E --> F["Đóng resource và flush dữ liệu"]
    F --> G["Join worker / kết thúc"]
~~~

Đây là cách tách thông báo hệ điều hành khỏi logic teardown của ứng dụng. Internal event có thể được xử lý trong event loop bình thường, nơi có thể dùng lock, logging và API ứng dụng theo quy tắc của runtime.

### 17.1. Shutdown phải idempotent

Ứng dụng có thể nhận nhiều yêu cầu shutdown hoặc nhiều thành phần cùng yêu cầu dừng. Logic shutdown nên an toàn khi được yêu cầu lặp lại:

- Chuyển trạng thái service sang stopping một cách đồng bộ.
- Không đóng cùng handle nhiều lần nếu API không cho phép.
- Không drain queue đồng thời theo cách làm mất công việc.
- Không chờ chính thread đang thực hiện teardown.
- Đặt deadline cho giai đoạn graceful shutdown.

Idempotency giúp xử lý duplicate notification và race giữa các nguồn shutdown.

## 18. Timer và signal/event

Timer có thể thông báo khi một khoảng thời gian đã trôi qua hoặc một deadline đến. Cách giao thông báo phụ thuộc hệ thống:

- Signal-based timer có thể phát signal.
- Event loop timer đưa callback vào queue.
- Completion timer báo event khi deadline đến.
- Hardware timer có thể tạo interrupt ở tầng thấp.

Một timer không nhất thiết bảo đảm callback chạy chính xác tại thời điểm deadline. Scheduler, tải hệ thống, độ phân giải timer và cách queue callback có thể tạo độ trễ.

Nếu timer tick mới đến khi callback trước chưa xử lý xong, runtime có thể queue nhiều tick, coalesce hoặc bỏ bớt theo policy. Cần hiểu semantics để không tính sai số lần hoặc thời gian đã trôi qua.

## 19. Windows và các nền tảng không dùng POSIX signal

Không phải hệ điều hành nào cũng cung cấp cùng mô hình POSIX signal. Trên Windows, có các cơ chế như console control handler, structured exception handling, waitable objects, I/O completion và event object. Những cơ chế này có quy tắc đăng ký, ngữ cảnh gọi và hành vi mặc định riêng.

Ví dụ:

- Console control event có thể thông báo Ctrl+C hoặc yêu cầu đóng console session.
- Structured exception xử lý một số exception đồng bộ trong tiến trình.
- Event object có thể được signal để đánh thức một hoặc nhiều waiter theo trạng thái.
- I/O completion báo một yêu cầu bất đồng bộ đã hoàn tất.

Không nên dịch máy móc SIGTERM sang một Windows event cụ thể. Cần ánh xạ theo ý nghĩa nghiệp vụ: graceful shutdown, cancellation, crash handling hay completion notification.

## 20. Phạm vi process, thread và system trong event architecture

Khi thiết kế thông báo, cần xác định chính xác phạm vi sở hữu:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Ai phát event? | Kernel, device driver, timer, component hoặc service |
| Ai đăng ký? | Process, thread, object, session hoặc service |
| Ai nhận? | Một thread, mọi subscriber, một consumer trong group |
| Event có được queue không? | Queue trong bộ nhớ, kernel pending state hoặc broker |
| Có giao trùng không? | Có thể at-least-once hoặc deduplicated |
| Có thứ tự không? | Theo source, partition, sequence hoặc không bảo đảm |
| Khi nào subscription hết hạn? | Khi unsubscribe, dispose, session close hoặc process exit |
| Handler chạy ở đâu? | Thread gọi, event loop, worker pool hoặc context đặc biệt |

Nếu không xác định scope, dễ xảy ra lỗi như nhiều worker cùng xử lý một notification, event bị xử lý hai lần, callback chạy sau khi object bị hủy hoặc một process tưởng rằng event bus nội bộ có thể nhận sự kiện từ process khác.

## 21. Đo lường và chẩn đoán

Một hệ thống signal/event cần quan sát cả số lượng thông báo lẫn vòng đời xử lý:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Generated count** | Số signal/event được phát sinh nếu nguồn cung cấp metric |
| **Delivered count** | Số thông báo thực sự được giao |
| **Pending duration** | Thời gian thông báo chờ được giao |
| **Dropped/coalesced count** | Số event bị bỏ hoặc gộp |
| **Queue depth** | Số event đang chờ consumer |
| **Dispatch latency** | Thời gian từ lúc phát sinh tới lúc handler bắt đầu |
| **Handler duration** | Thời gian callback/handler chạy |
| **Handler failure** | Số lỗi hoặc exception trong handler |
| **Subscription count** | Số listener đang đăng ký |
| **Cancellation/unsubscribe count** | Số đăng ký đã hủy |
| **Duplicate processing** | Số event được xử lý lặp nếu có ID/deduplication |

### 21.1. Một số dấu hiệu

- Signal được phát sinh nhưng handler không chạy: kiểm tra disposition, mask, pending state và signal có catchable không.
- Process-directed signal vào thread không mong muốn: kiểm tra signal mask của từng thread và kiến trúc nhận tập trung.
- Nhiều timer tick nhưng handler chỉ chạy ít lần: kiểm tra coalescing, queueing và thời gian handler bị block.
- Callback chạy sau teardown: kiểm tra unsubscribe semantics và event đã queue.
- Event queue tăng liên tục: consumer chậm, handler dài hoặc producer không có backpressure.
- Handler gây deadlock: kiểm tra thao tác không async-signal-safe hoặc lock bị giữ tại thời điểm signal đến.
- Event được xử lý trùng: kiểm tra retry, ACK, registration lặp và idempotency.

### 21.2. Logging trong signal handler

Không nên dùng logger thông thường trong signal handler vì logger có thể giữ mutex, cấp phát hoặc gọi hàm không async-signal-safe. Nên ghi nhận trạng thái tối thiểu bằng cơ chế an toàn đã được nền tảng bảo đảm, sau đó để luồng bình thường ghi log chi tiết.

## 22. Quy trình thiết kế đăng ký và nhận thông báo

Khi thêm signal handler hoặc event subscription, hãy xác định:

1. **Nguồn thông báo:** hệ điều hành, timer, thiết bị, runtime hay ứng dụng?
2. **Ý nghĩa thông báo:** yêu cầu shutdown, lỗi, completion, readiness hay trạng thái thay đổi?
3. **Disposition/default behavior:** điều gì xảy ra nếu không có handler?
4. **Đăng ký ở đâu và khi nào?** Trước khi tạo worker hay sau khi component khởi tạo?
5. **Scope:** process, thread, object, session hay toàn hệ thống?
6. **Ngữ cảnh handler:** có thể bị gọi bất đồng bộ, trên event loop hay worker bất kỳ?
7. **Mask/queue semantics:** thông báo có thể pending, coalesce, drop hoặc giao trùng không?
8. **Ordering:** có cần xử lý đúng thứ tự không?
9. **Lifetime:** ai sở hữu subscription và khi nào phải unsubscribe?
10. **Concurrency:** nhiều handler có thể chạy đồng thời và cùng sửa state không?
11. **Failure behavior:** handler lỗi, queue đầy hoặc consumer chết thì hệ thống làm gì?
12. **Shutdown/cancellation:** làm sao dừng nguồn và chờ callback đang chạy kết thúc an toàn?

## 23. Những ngộ nhận thường gặp

**“Signal và event là cùng một cơ chế.”** Không. Signal là một cơ chế thông báo của hệ điều hành với disposition và mask riêng; event là mô hình rộng hơn do runtime hoặc ứng dụng định nghĩa.

**“Đăng ký handler nghĩa là handler chạy ngay khi signal phát sinh.”** Không. Signal có thể bị block, pending hoặc được giao sau theo quy tắc hệ thống.

**“Ignore và block có nghĩa giống nhau.”** Không. Ignore thay đổi disposition; block trì hoãn việc giao signal tới luồng.

**“Mọi signal đều có thể catch.”** Không. Một số signal không cho phép thay đổi disposition hoặc block.

**“Mỗi thread có signal handler riêng.”** Trong mô hình POSIX, disposition dùng chung ở cấp process; mask mới là thuộc tính riêng từng thread.

**“Process-directed signal luôn được giao cho main thread.”** Không. Kernel chọn một thread phù hợp theo mask và quy tắc hệ thống.

**“Signal handler có thể gọi mọi hàm thư viện.”** Không. Handler bất đồng bộ phải tuân thủ async-signal-safety.

**“Một signal pending đồng nghĩa đã queue đủ mọi lần phát sinh.”** Không. Standard signals có thể coalesce.

**“Unsubscribe bảo đảm callback không còn chạy.”** Không nhất thiết. Callback đang chạy hoặc event đã queue có thể vẫn được dispatch tùy API.

**“Event được phát trên thread nào thì callback chạy trên thread đó.”** Không nhất thiết. Dispatcher có thể chuyển callback sang event loop hoặc worker pool.

**“Event boundary bảo đảm giao đúng một lần.”** Không. Delivery, ordering và processing guarantee là các thuộc tính riêng.

**“Timer callback luôn chạy đúng deadline.”** Không. Scheduler và queueing có thể tạo độ trễ.

## 24. Câu hỏi tự kiểm tra

**Tình huống 1.** Một tiến trình chưa đăng ký handler cho SIGTERM. Điều gì xảy ra khi signal được giao?

Hệ điều hành áp dụng default action của signal. Trên POSIX phổ biến, default action của SIGTERM là kết thúc tiến trình.

**Tình huống 2.** Một thread block SIGTERM, còn thread khác không block. Process-directed SIGTERM có nhất thiết chờ thread đầu không?

Không. Kernel có thể chọn thread đủ điều kiện không block signal để giao. Signal mask là thuộc tính từng thread.

**Tình huống 3.** Vì sao signal handler không nên gọi logger thông thường?

Logger có thể dùng mutex, allocator hoặc trạng thái thư viện không an toàn khi bị ngắt giữa chừng. Handler có thể deadlock hoặc làm hỏng trạng thái nội bộ.

**Tình huống 4.** Một signal standard phát sinh nhiều lần khi đang bị block. Có chắc handler được gọi một lần cho mỗi lần phát sinh không?

Không. Các lần phát sinh cùng loại có thể bị coalesce thành một pending indication.

**Tình huống 5.** Một event subscriber unsubscribe nhưng callback vẫn chạy một lần nữa. Điều này có thể hợp lệ không?

Có thể, nếu event đã được queue hoặc callback đang chạy trước khi unsubscribe hoàn tất. Cần xem contract của API và bảo đảm state còn sống đến khi callback kết thúc.

**Tình huống 6.** Một callback event chạy trên worker pool. Vì sao không nên giả định nó luôn chạy trên cùng thread?

Dispatcher có thể chọn worker bất kỳ hoặc worker khác nhau qua các lần dispatch. State dùng chung cần đồng bộ và tài nguyên có thread affinity phải được truy cập đúng context.

**Tình huống 7.** Dịch vụ cần shutdown graceful khi nhận signal. Vì sao nên chuyển signal thành internal event?

Signal handler bị giới hạn về thao tác an toàn. Internal event cho phép event loop hoặc luồng điều phối thực hiện drain queue, logging, đóng tài nguyên và chờ worker trong ngữ cảnh bình thường.

## Tổng kết

Signal và event đều truyền thông tin về một điều đã xảy ra, nhưng có quy tắc khác nhau về đăng ký, giao nhận và ngữ cảnh xử lý. Với signal, cần phân biệt **disposition (default/ignore/handler)** với **mask (block/unblock)**; trong POSIX, disposition dùng chung ở cấp tiến trình còn mask thuộc từng luồng. Signal có thể pending, được giao tới thread phù hợp hoặc bị coalesce; handler bất đồng bộ chỉ nên thực hiện thao tác an toàn theo quy tắc nền tảng.

Với event tổng quát, cần xác định event source, subscriber, dispatcher, scope, ordering, queueing và lifetime của callback. Unsubscribe, cancellation và teardown phải phối hợp với event đã queue hoặc handler đang chạy. **Đăng ký bộ xử lý chỉ là một phần của hợp đồng thông báo**; thiết kế đúng còn phải làm rõ hành vi mặc định, phạm vi nhận, ngữ cảnh thực thi và điều gì được bảo đảm khi hệ thống bận hoặc thành phần kết thúc.
