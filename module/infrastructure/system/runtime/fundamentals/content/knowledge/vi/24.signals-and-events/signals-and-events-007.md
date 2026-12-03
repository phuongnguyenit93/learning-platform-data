# Giới hạn an toàn của thao tác trong bộ xử lý tín hiệu

Signal là một cơ chế thông báo bất đồng bộ: hệ điều hành hoặc môi trường thực thi có thể chuyển quyền điều khiển tới một bộ xử lý tín hiệu trong khi chương trình đang chạy. Tín hiệu có thể báo yêu cầu dừng, thay đổi trạng thái tiến trình, sự kiện terminal hoặc một điều kiện bất thường. Vì thời điểm nhận tín hiệu không do đoạn code hiện tại lựa chọn, handler có thể chạy giữa lúc chương trình đang cập nhật cấu trúc dữ liệu, đang giữ khóa hoặc đang ở giữa một thao tác của thư viện.

Do đó, **bộ xử lý tín hiệu phải thực hiện rất ít thao tác và chỉ dùng những thao tác được nền tảng bảo đảm an toàn trong ngữ cảnh bất đồng bộ**. Nếu handler gọi hàm không an toàn, nó có thể re-enter thư viện đang bị ngắt, deadlock, làm hỏng trạng thái nội bộ hoặc khiến chương trình lỗi theo cách khó tái hiện. Công việc phức tạp nên được chuyển sang ngữ cảnh thực thi bình thường, nơi runtime có thể dùng scheduler, mutex, cấp phát bộ nhớ và các API thông thường.

Bài học thuộc chương **Tín hiệu và sự kiện** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ signal handler cụ thể chủ yếu mô tả mô hình POSIX; Windows và các runtime khác có cơ chế thông báo, giới hạn handler và API riêng nên phải tuân theo hợp đồng nền tảng.

## 1. Signal là gì và vì sao handler đặc biệt?

Signal là một thông báo được chuyển tới tiến trình hoặc một luồng thực thi để biểu thị một sự kiện. Ví dụ:

- Người dùng yêu cầu dừng chương trình từ terminal.
- Tiến trình con kết thúc.
- Timer hết hạn.
- Một điều kiện phần cứng hoặc CPU bất thường được báo.
- Một tiến trình khác gửi tín hiệu điều khiển.
- Runtime cần thông báo một sự kiện quản lý tiến trình.

Handler là đoạn xử lý được đăng ký để chạy khi một signal phù hợp được giao. Khác với callback thông thường được gọi tại một điểm đã biết, signal handler có thể được gọi bất ngờ tại một điểm bất kỳ mà signal được phép giao.

Ví dụ, chương trình có thể đang ở giữa một thao tác:

```text
lock(shared_state_mutex)
update(shared_state.part_a)
<signal được giao tại đây>
update(shared_state.part_b)
unlock(shared_state_mutex)
```

Nếu handler cố lấy lại cùng mutex, nó có thể chờ chính luồng đang bị ngắt nhả khóa. Nhưng luồng đó không thể tiếp tục cho tới khi handler kết thúc. Đây là một dạng deadlock do reentrancy.

## 2. Ngữ cảnh thực thi của signal handler

Trong mô hình POSIX truyền thống, handler thường chạy trên luồng đang nhận signal, chen vào luồng điều khiển hiện tại. Nó không phải một worker bình thường được scheduler đưa vào hàng đợi như task ứng dụng.

Một số điểm cần hiểu:

- Handler có thể ngắt code ở một thời điểm bất kỳ mà signal được phép giao.
- Luồng bị ngắt có thể đang giữ mutex hoặc trạng thái nội bộ của thư viện.
- Handler có thể chạy trên stack của luồng bị ngắt; một số nền tảng hỗ trợ alternate signal stack.
- Một signal khác có thể bị chặn trong lúc handler chạy hoặc có thể lồng nhau tùy mask/flags.
- Handler không được giả định rằng runtime, allocator, logger hoặc scheduler đang ở trạng thái có thể gọi lại.

Trên các nền tảng khác, callback điều khiển hoặc notification handler có thể có mô hình riêng. Nguyên tắc chung vẫn là: handler chạy trong một ngữ cảnh có giới hạn và không nên gọi tùy tiện các API thông thường.

## 3. Async-signal-safe là gì?

**Async-signal-safe** là thuộc tính của một thao tác/hàm cho phép nó được gọi an toàn từ signal handler theo hợp đồng của nền tảng. Trong POSIX, chỉ những hàm được tiêu chuẩn hoặc tài liệu nền tảng xác định là async-signal-safe mới được xem là an toàn để gọi từ handler.

Không thể suy ra một hàm an toàn chỉ vì:

- Hàm nhỏ hoặc chạy nhanh.
- Hàm không cấp phát bộ nhớ trong trường hợp thử nghiệm.
- Hàm thường hoạt động đúng trong chương trình đơn luồng.
- Hàm được gọi an toàn từ nhiều thread.
- Hàm có tên giống một thao tác hệ thống đơn giản.

**Thread-safe không đồng nghĩa async-signal-safe.** Một hàm thread-safe có thể dùng mutex nội bộ. Nếu signal ngắt đúng lúc mutex đó đang bị giữ, handler gọi lại hàm có thể deadlock.

### 3.1. Vì sao cần danh sách bảo đảm rõ ràng?

Handler có thể chạy trong lúc một hàm thư viện chưa hoàn tất cập nhật trạng thái nội bộ. Nếu handler gọi lại cùng thư viện, hai lần thực thi có thể cùng thao tác trên một cấu trúc đang ở trạng thái trung gian.

Các thư viện thường không thiết kế để bị gọi lại từ một signal handler bất kỳ. Vì vậy, chỉ dùng những thao tác có bảo đảm rõ ràng và giữ handler càng nhỏ càng tốt.

## 4. Những thao tác thường không an toàn trong handler

Bảng dưới mô tả các nhóm cần tránh trong signal handler POSIX thông thường, trừ khi tài liệu nền tảng nói rõ một API cụ thể được phép:

| Nhóm thao tác | Ví dụ | Vì sao nguy hiểm |
| --- | --- | --- |
| Cấp phát/giải phóng bộ nhớ | malloc, free, allocator của runtime | Allocator có thể đang giữ lock hoặc cập nhật metadata |
| I/O có buffering | printf, fprintf, thao tác stream | Thư viện I/O có thể giữ lock và buffer ở trạng thái trung gian |
| Logging tổng quát | Logger, formatter, telemetry SDK | Có thể cấp phát, lấy lock, ghi queue hoặc gọi nhiều thư viện |
| Đồng bộ thông thường | Mutex lock, condition wait, semaphore API không được bảo đảm | Có thể block hoặc deadlock với luồng bị ngắt |
| Quản lý runtime | Tạo task, schedule callback, cấp phát object | Scheduler/heap có thể không an toàn trong ngữ cảnh handler |
| Xử lý phức tạp | Parse dữ liệu lớn, duyệt cấu trúc dùng chung | Thời gian chạy không giới hạn và trạng thái có thể đang cập nhật |
| Exception/unwind | Ném exception, stack unwinding tùy runtime | Runtime exception có thể cấp phát, khóa hoặc sửa trạng thái |
| Thao tác khóa tài nguyên | Đóng nhiều handle, flush, cleanup phức tạp | Có thể block, gọi callback hoặc đụng trạng thái đang dùng |

Đừng gọi các thao tác này chỉ để ghi log rằng signal đã tới hoặc để shutdown toàn bộ ứng dụng ngay trong handler.

## 5. Reentrancy và deadlock

**Reentrancy** là khả năng một đoạn code được gọi lại trước khi lần gọi trước hoàn tất mà vẫn giữ đúng trạng thái. Nhiều API thư viện không reentrant trong mọi ngữ cảnh.

Ví dụ:

1. Luồng chính gọi logger.
2. Logger lấy lock nội bộ và đang ghi vào buffer.
3. Signal ngắt luồng chính.
4. Handler gọi lại logger.
5. Logger cố lấy lock đang được chính luồng bị ngắt giữ.
6. Handler chờ mãi; luồng chính không thể tiếp tục để nhả lock.

Các nguy cơ tương tự xuất hiện với allocator, locale, resolver, runtime object manager và thư viện I/O.

### 5.1. Vì sao mutex thông thường không giải quyết được?

Mutex được thiết kế cho các luồng chạy bình thường và có thể chờ nhau. Signal handler có thể ngắt ngay luồng đang giữ mutex. Nếu handler chờ mutex đó, scheduler không thể giải quyết tình huống bằng cách chạy luồng bị ngắt tiếp tục, vì luồng đó chỉ tiếp tục sau khi handler trả quyền điều khiển.

Do đó, không dùng mutex hoặc condition variable thông thường trong handler trừ khi nền tảng cung cấp primitive được thiết kế riêng và tài liệu xác nhận rõ tính an toàn trong ngữ cảnh này.

## 6. Handler nên làm gì?

Một handler tốt thường chỉ thực hiện một trong các việc tối thiểu:

- Ghi nhận một cờ cho biết signal đã tới.
- Ghi nhận loại sự kiện ở một biến có bảo đảm phù hợp.
- Gửi một byte/tín hiệu đánh thức qua primitive được phép dùng.
- Thực hiện hành động tối thiểu mà nền tảng cho phép và thực sự cần thiết.
- Trả quyền điều khiển để luồng bình thường tiếp tục.

Không nên parse request, ghi log phức tạp, giải phóng toàn bộ tài nguyên hoặc chạy quy trình shutdown dài trong handler.

### 6.1. Cờ yêu cầu xử lý

Trong môi trường POSIX/C, một mẫu thường gặp là đặt một biến kiểu phù hợp như sig_atomic_t rồi để luồng chính kiểm tra cờ:

```text
shutdown_requested = false

signal_handler(signal):
    shutdown_requested = true

main_loop:
    while not shutdown_requested:
        process_normal_work()

    perform_graceful_shutdown()
```

Đây là pseudocode mô tả mẫu. Trong C/POSIX, cần dùng kiểu và quy tắc truy cập được bảo đảm cho việc chia sẻ giữa handler và code bị ngắt; volatile sig_atomic_t thường dùng cho cờ đơn giản. Không nên suy rộng rằng mọi biến volatile hoặc mọi atomic operation trong mọi runtime đều an toàn trong handler. Atomic chỉ phù hợp nếu nền tảng bảo đảm thao tác đó lock-free và signal-safe.

### 6.2. Lưu và khôi phục errno

Trong POSIX, nếu handler gọi một hàm hệ thống an toàn như write, giá trị errno của luồng có thể bị thay đổi. Nếu code bị ngắt dựa vào errno sau khi handler trả về, handler nên lưu errno khi bắt đầu và khôi phục trước khi kết thúc theo hướng dẫn nền tảng.

Đây là chi tiết nhỏ nhưng giúp tránh làm sai trạng thái lỗi của thao tác đang bị ngắt.

## 7. Chuyển signal thành công việc bình thường bằng self-pipe

Một kỹ thuật POSIX phổ biến là **self-pipe**:

1. Chương trình tạo một pipe không chặn.
2. Handler chỉ ghi một byte nhỏ vào đầu ghi bằng thao tác được bảo đảm async-signal-safe.
3. Event loop theo dõi đầu đọc của pipe.
4. Khi pipe readable, event loop thức dậy và xử lý signal trong ngữ cảnh bình thường.

Mô hình:

```mermaid
flowchart TD
    A["Signal được giao"] --> B["Handler đặt cờ / ghi byte vào self-pipe"]
    B --> C["Handler trả về nhanh"]
    C --> D["Event loop nhận pipe readable"]
    D --> E["Drain pipe và đọc trạng thái"]
    E --> F["Thực hiện cleanup / reload / shutdown"]
```

Pseudocode:

```text
signal_handler(signal):
    save_errno()
    pending_signal_flag = true
    write(nonblocking_pipe_write_end, one_byte)
    restore_errno()
    return

event_loop:
    wait_for_readable(pipe_read_end)
    drain_pipe()
    if pending_signal_flag:
        pending_signal_flag = false
        handle_signal_in_normal_context()
```

### 7.1. Pipe đầy thì sao?

Đầu ghi nên được cấu hình non-blocking để handler không bị block. Nếu pipe đầy, write có thể thất bại với would-block. Điều này không nhất thiết làm mất yêu cầu đánh thức nếu:

- Cờ pending đã được đặt trước khi ghi.
- Pipe đã có dữ liệu nên event loop vẫn được đánh thức.
- Event loop kiểm tra cờ sau khi drain.

Self-pipe ở mẫu này là **wake-up hint**, không phải nhật ký chính xác một record cho mỗi signal. Nếu cần đếm chính xác từng sự kiện, phải dùng cơ chế có semantics lưu hàng đợi phù hợp; signal thông thường có thể bị gộp.

## 8. Eventfd và các cơ chế đánh thức khác

Trên Linux, **eventfd** cung cấp một file descriptor có bộ đếm để báo hiệu giữa các ngữ cảnh thực thi. Handler có thể dùng thao tác được tài liệu nền tảng cho phép để ghi thông báo vào eventfd; event loop theo dõi descriptor và xử lý ở ngữ cảnh bình thường.

Các cơ chế khác có thể gồm:

- Pipe hoặc socketpair.
- Event object hoặc completion queue của hệ điều hành.
- Một task/worker chuyên nhận sự kiện.
- Một message queue có thao tác gửi được bảo đảm phù hợp.

Không phải mọi primitive đánh thức đều an toàn để gọi từ signal handler. Cần kiểm tra danh sách async-signal-safe và hợp đồng của hệ điều hành; không tự suy luận rằng một API thread-safe cũng dùng được trong handler.

## 9. sigwait và nhận signal trong luồng bình thường

Thay vì chạy handler bất đồng bộ, POSIX cung cấp cách chặn một nhóm signal và đợi chúng trong một luồng bình thường bằng sigwait/sigwaitinfo.

Mô hình:

1. Chặn nhóm signal cần quản lý trong các luồng ứng dụng.
2. Tạo một signal-waiting thread.
3. Luồng đó gọi sigwait hoặc API tương đương.
4. Khi signal tới, lời gọi trả về trong ngữ cảnh bình thường của luồng chờ.
5. Luồng có thể dùng mutex, logger, scheduler và cleanup thông thường theo quy tắc thread.

Ưu điểm:

- Tránh chạy phần lớn logic trong signal handler bất đồng bộ.
- Có thể dùng API bình thường trong signal-waiting thread.
- Dễ chuyển signal thành message/task cho thành phần quản lý.

### 9.1. Thiết lập mask trước khi tạo worker

Trong POSIX, signal mask của thread mới thường được kế thừa từ thread tạo nó. Vì vậy, chương trình thường chặn signal cần quản lý trước khi tạo worker threads, rồi để một thread chuyên biệt nhận chúng. Nếu không, signal có thể được giao cho một thread không mong muốn.

Chi tiết process-directed và thread-directed signal phải được hiểu theo tài liệu nền tảng.

## 10. signalfd và tích hợp với event loop trên Linux

Linux cung cấp **signalfd**, cho phép nhận các signal đã được block thông qua một file descriptor có thể theo dõi bằng poll/epoll.

Mô hình:

1. Block nhóm signal cần quản lý trong các thread phù hợp.
2. Tạo signalfd cho nhóm đó.
3. Đăng ký descriptor với event loop.
4. Khi signal pending, descriptor trở nên readable.
5. Event loop đọc thông tin signal và xử lý trong ngữ cảnh bình thường.

signalfd là cơ chế đặc thù Linux, không phải API POSIX phổ quát. Nó hữu ích khi muốn tích hợp signal vào cùng vòng lặp sự kiện với socket, timer và các descriptor khác.

Không nên cài handler và đồng thời dùng signalfd cho cùng signal mà không hiểu rõ cách disposition/mask tương tác; thiết kế nên chọn một mô hình nhận nhất quán.

## 11. Signal mask, delivery và thread

Trong POSIX, mỗi thread có signal mask xác định những signal nào đang bị chặn ở thread đó. Một signal gửi tới process có thể được giao cho một thread phù hợp chưa block signal; signal hướng đích tới thread có quy tắc khác.

Điều này ảnh hưởng tới:

- Handler có thể chạy trên thread nào.
- Thread đó có thể đang giữ lock nào.
- Signal có bị trì hoãn do mask hay không.
- Một signal-waiting thread có nhận được signal hay không.
- Các luồng có xử lý signal nhất quán hay không.

### 11.1. Chặn và mở chặn signal

Mask có thể được dùng để tạo vùng mà một signal chưa được giao tới thread. Tuy nhiên, việc block không phải cơ chế bảo vệ chung cho mọi dữ liệu chia sẻ; nó chỉ điều khiển việc giao signal theo semantics nền tảng.

Không dùng signal mask như thay thế mutex cho các thread bình thường. Các thread khác vẫn có thể truy cập dữ liệu dùng chung.

### 11.2. Signal lồng nhau

Trong lúc handler đang chạy, signal hiện tại thường bị block theo mặc định trong handler trên POSIX, nhưng cấu hình mask/flags có thể thay đổi hành vi. Nếu cho phép lồng nhau, handler có thể bị gọi lại hoặc bị một handler khác ngắt.

Handler nên được thiết kế sao cho không phụ thuộc vào việc chỉ có một lần gọi đang hoạt động, trừ khi nền tảng và cấu hình bảo đảm điều đó.

## 12. Signal thông thường có thể bị gộp

Không nên coi signal như một message queue có khả năng lưu mọi lần phát.

Trên POSIX:

- Standard signals thường được biểu diễn dưới dạng pending state; nhiều lần gửi cùng loại khi signal đang pending có thể được gộp thành một lần giao.
- Real-time signals có quy tắc xếp hàng và thứ tự riêng, nhưng vẫn có giới hạn tài nguyên và semantics cần tuân thủ.

Vì vậy, một handler nhận signal một lần không nhất thiết chứng minh sự kiện chỉ xảy ra một lần.

### 12.1. Dùng signal để báo trạng thái, không đếm sự kiện nếu semantics không bảo đảm

Nếu mục tiêu là “có yêu cầu reload” hoặc “đang cần shutdown”, một cờ pending có thể đủ; nhiều signal trùng nhau có thể được gộp thành cùng một trạng thái.

Nếu cần đếm từng event, lưu payload hoặc bảo đảm không mất sự kiện, hãy dùng queue/counter/event mechanism có semantics phù hợp thay vì dựa vào số lần handler chạy.

## 13. Signal bất đồng bộ và lỗi đồng bộ của CPU

Không phải mọi signal đều là thông báo điều khiển có thể xử lý rồi tiếp tục chương trình.

Một số signal có thể xuất phát từ điều kiện đồng bộ như truy cập bộ nhớ sai, lệnh CPU không hợp lệ hoặc lỗi số học. Chúng thường gắn với instruction gây lỗi.

Khác biệt:

| Loại | Nguồn | Cách nhìn nhận |
| --- | --- | --- |
| Asynchronous notification | Timer, terminal, process khác hoặc sự kiện bên ngoài | Có thể là yêu cầu điều khiển hoặc thông báo |
| Synchronous fault/exception signal | Instruction hoặc điều kiện thực thi gây lỗi | Có thể cho biết chương trình đang ở trạng thái không thể tiếp tục an toàn |

Không nên bắt mọi fault signal rồi bỏ qua để tiếp tục chạy. Nếu instruction gây lỗi vẫn được thực hiện lại, chương trình có thể lặp fault hoặc tiếp tục với trạng thái không xác định. Phục hồi chỉ hợp lệ khi nền tảng và ứng dụng có giao thức rõ ràng.

## 14. Signal handler không phải nơi thực hiện graceful shutdown

Graceful shutdown thường cần nhiều bước:

- Ngừng nhận request mới.
- Đánh dấu trạng thái shutdown.
- Đánh thức worker đang chờ.
- Drain queue hoặc từ chối công việc mới.
- Chờ operation đang chạy hoặc yêu cầu cancellation.
- Flush dữ liệu và đóng tài nguyên.
- Ghi log và phát telemetry.

Phần lớn các bước này có thể block, cấp phát, lấy lock hoặc gọi nhiều thư viện. Vì vậy handler chỉ nên ghi nhận yêu cầu shutdown và đánh thức luồng quản lý; luồng bình thường mới thực hiện quy trình đầy đủ.

### 14.1. Hai giai đoạn shutdown

1. **Signal context:** ghi nhận yêu cầu tối thiểu, phát wake-up an toàn, trả quyền điều khiển.
2. **Normal context:** kiểm tra trạng thái, ngừng nhận việc, drain/cancel task, cleanup, log và kết thúc.

Nếu handler gọi exit/cleanup phức tạp tùy tiện, chương trình có thể bỏ qua cleanup cần thiết hoặc deadlock trong thư viện.

## 15. Runtime được quản lý và bộ nhớ tự động

Trong runtime có garbage collector, object heap, scheduler task hoặc exception system, signal handler có thể ngắt chương trình ngay giữa lúc runtime đang:

- Di chuyển hoặc quét object.
- Cập nhật metadata allocator.
- Giữ lock của garbage collector.
- Thay đổi trạng thái thread/task.
- Thực hiện stack unwinding hoặc exception handling.
- Quản lý handle hoặc callback registry.

Gọi API cấp phát object, tạo task, ném exception hoặc tương tác với runtime từ handler có thể làm hỏng invariant nội bộ.

Nếu runtime cung cấp API riêng để nhận signal hoặc chuyển signal sang event loop, hãy dùng đúng API đó. Không giả định rằng một hàm thư viện thông thường an toàn chỉ vì nó được viết bằng cùng ngôn ngữ với handler.

## 16. Ví dụ: chuyển yêu cầu dừng thành sự kiện event loop

Một server cần dừng khi nhận yêu cầu điều khiển:

1. Handler nhận signal dừng.
2. Handler đặt cờ pending và ghi wake-up vào self-pipe theo API an toàn.
3. Event loop nhận pipe readable.
4. Event loop đọc trạng thái và gọi hàm bắt đầu shutdown.
5. Server ngừng accept connection mới.
6. Worker hoàn tất hoặc hủy request theo grace period.
7. Completion được drain, socket và buffer được cleanup.
8. Logger ghi báo cáo cuối trong ngữ cảnh bình thường.

```mermaid
sequenceDiagram
    participant OS as OS
    participant H as Signal handler
    participant P as Self-pipe
    participant E as Event loop
    participant W as Workers
    OS->>H: Deliver shutdown signal
    H->>H: Set pending flag
    H->>P: Write wake-up byte
    H-->>OS: Return
    E->>P: Observe readable
    E->>E: Begin graceful shutdown
    E->>W: Stop new work / drain or cancel
    W-->>E: Complete and cleanup
    E->>E: Close resources and report
```

Handler không phải nơi đóng socket của mọi connection hoặc join worker. Nó chỉ đánh thức thành phần có trách nhiệm điều phối shutdown.

## 17. Kiểm thử và chẩn đoán signal handler

Các lỗi trong handler có thể hiếm vì phụ thuộc thời điểm signal ngắt chương trình. Cần kết hợp:

- Code review danh sách API được gọi trực tiếp hoặc gián tiếp từ handler.
- Kiểm tra thư viện có cấp phát, lấy lock hoặc dùng buffering không.
- Stress test gửi signal trong lúc chương trình đang đọc/ghi, cấp phát và shutdown.
- Kiểm tra signal mask ở từng thread.
- Kiểm tra hành vi khi nhiều signal cùng tới.
- Kiểm tra pipe/event queue đầy và wake-up bị gộp.
- Kiểm tra process crash hoặc handler chạy trên alternate stack nếu được dùng.
- Ghi nhận signal ở normal context thay vì logging phức tạp trong handler.

### 17.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Chương trình treo ngay khi nhận signal | Handler lấy mutex mà luồng bị ngắt đang giữ | Kiểm tra lock và API gọi trong handler |
| Heap corruption sau signal | Handler gọi allocator hoặc runtime heap API | Audit malloc/free và object allocation |
| Log bị hỏng hoặc deadlock | Handler gọi logger/stdio trong lúc buffer lock đang giữ | Chuyển logging sang normal context |
| Shutdown không bắt đầu | Cờ không được quan sát hoặc wake-up bị mất | Kiểm tra signal mask, cờ pending và self-pipe |
| Xử lý thiếu số sự kiện | Standard signals bị coalesce hoặc pipe chỉ là wake-up hint | Không dùng signal làm event counter |
| Handler chạy trên thread bất ngờ | Process-directed signal được giao cho thread chưa block | Kiểm tra mask và thiết lập trước khi tạo worker |
| Callback/task không được chạy | Handler gọi scheduler/runtime API không an toàn | Chuyển công việc qua event loop/worker |
| Fault lặp vô hạn | Bỏ qua synchronous fault mà không sửa nguyên nhân | Xác định instruction và điều kiện gây fault |

### 17.2. Checklist review

1. Liệt kê mọi thao tác handler gọi trực tiếp và gián tiếp.
2. Đối chiếu từng thao tác với danh sách async-signal-safe của nền tảng.
3. Xác nhận handler không block, không lấy mutex và không cấp phát.
4. Kiểm tra cách chia sẻ cờ/trạng thái với code bình thường.
5. Kiểm tra errno hoặc trạng thái thread cần bảo toàn.
6. Xác định thread nào có thể nhận signal và signal mask của từng thread.
7. Kiểm tra signal trùng, nested delivery và coalescing.
8. Kiểm tra wake-up channel khi queue/pipe đầy.
9. Xác minh cleanup và shutdown chỉ chạy trong normal context.

## 18. Những nhầm lẫn thường gặp

**“Thread-safe nghĩa là gọi được từ signal handler.”** Không đúng. Hàm thread-safe có thể dùng lock và vẫn deadlock khi bị gọi lại từ handler.

**“Handler có thể gọi logger để ghi lại signal.”** Thường không an toàn. Logger có thể cấp phát, lấy lock hoặc dùng stdio; hãy chuyển việc ghi log sang ngữ cảnh bình thường.

**“Chỉ cần handler chạy thật nhanh là đủ.”** Chưa đủ. Handler phải dùng thao tác được bảo đảm async-signal-safe; nhanh nhưng gọi API không an toàn vẫn có thể làm hỏng chương trình.

**“Có thể cleanup tất cả tài nguyên ngay trong handler.”** Không nên. Cleanup có thể block, lấy lock, gọi callback hoặc giải phóng bộ nhớ.

**“Mỗi signal gửi tới sẽ tạo một lần handler.”** Không luôn đúng. Standard signals có thể bị gộp khi đang pending.

**“Self-pipe lưu chính xác mọi signal.”** Không nhất thiết. Pipe có thể đầy và signal có thể coalesce; thường dùng nó như wake-up hint, còn trạng thái thực nằm ở cờ/queue phù hợp.

**“Non-blocking pipe làm mọi thao tác trong handler an toàn.”** Không đúng. Chỉ thao tác được nền tảng cho phép mới an toàn; non-blocking chỉ tránh một kiểu block.

**“Có thể bỏ qua synchronous fault rồi tiếp tục.”** Không an toàn nếu nguyên nhân fault vẫn tồn tại hoặc trạng thái chương trình đã hỏng.

**“Signal mask thay thế mutex.”** Không đúng. Mask điều khiển delivery signal, không bảo vệ dữ liệu dùng chung trước các thread khác.

## 19. Tự kiểm tra

**Câu 1.** Vì sao signal handler không nên gọi logger hoặc printf?

**Trả lời:** Các hàm này có thể dùng lock, buffer hoặc allocator. Nếu signal ngắt đúng lúc thư viện đang giữ trạng thái nội bộ, gọi lại có thể deadlock hoặc làm hỏng trạng thái.

**Câu 2.** Async-signal-safe khác thread-safe như thế nào?

**Trả lời:** Thread-safe bảo đảm hành vi khi nhiều thread gọi theo hợp đồng hàm; async-signal-safe còn phải an toàn khi bị gọi bất đồng bộ giữa lúc code khác đang thực thi, kể cả khi thư viện đang ở trạng thái trung gian.

**Câu 3.** Handler thường nên làm gì khi nhận yêu cầu shutdown?

**Trả lời:** Ghi nhận cờ pending và phát một wake-up an toàn; event loop hoặc luồng quản lý thực hiện graceful shutdown trong ngữ cảnh bình thường.

**Câu 4.** Vì sao self-pipe nên được dùng như wake-up hint thay vì bộ đếm sự kiện chính xác?

**Trả lời:** Pipe non-blocking có thể đầy và standard signals có thể bị gộp. Cần queue/counter có semantics phù hợp nếu phải giữ từng sự kiện.

**Câu 5.** Vì sao nên block signal trước khi tạo worker thread trong mô hình sigwait?

**Trả lời:** Thread mới thường kế thừa signal mask từ thread tạo nó. Thiết lập mask trước giúp signal được chuyển tới signal-waiting thread theo thiết kế.

**Câu 6.** Signal handler có thể lấy mutex để bảo vệ biến dùng chung không?

**Trả lời:** Không nên dùng mutex thông thường. Handler có thể ngắt chính thread đang giữ mutex và deadlock. Dùng cờ hoặc primitive được bảo đảm phù hợp.

**Câu 7.** Vì sao không thể coi mọi signal là yêu cầu có thể xử lý rồi tiếp tục?

**Trả lời:** Một số signal phản ánh synchronous fault gắn với instruction gây lỗi. Bỏ qua mà không sửa nguyên nhân có thể khiến fault lặp lại hoặc chương trình tiếp tục trong trạng thái không an toàn.

**Ghi nhớ:** Signal handler chạy trong ngữ cảnh bất đồng bộ, nơi chương trình có thể đang giữ lock hoặc cập nhật trạng thái nội bộ. Chỉ gọi các thao tác được nền tảng bảo đảm async-signal-safe; handler thường chỉ ghi nhận cờ hoặc phát wake-up rồi trả về. Chuyển cleanup, logging, scheduler work và graceful shutdown sang event loop hoặc luồng bình thường bằng self-pipe, eventfd, sigwait hay cơ chế phù hợp. Phải hiểu signal mask, thread delivery, coalescing và khác biệt giữa signal thông báo với synchronous fault. Đây là các nguyên tắc an toàn ở runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
