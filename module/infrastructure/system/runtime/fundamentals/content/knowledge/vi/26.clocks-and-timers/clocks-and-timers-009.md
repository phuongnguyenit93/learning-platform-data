# Hủy bộ định thời và cuộc đua với thao tác đang hoàn thành

## 1. Vì sao hủy timer có thể tạo ra cuộc đua?

Một timer được đăng ký để báo rằng một thời hạn đã đến hoặc một khoảng thời gian đã trôi qua. Trước khi timer kích hoạt, chương trình có thể đổi ý và muốn hủy nó: request đã hoàn thành, người dùng đã rời màn hình, tác vụ cha bị hủy hoặc dịch vụ đang shutdown.

Tuy nhiên, timer không chỉ có hai trạng thái “đang chờ” và “đã hủy”. Khi chương trình gửi yêu cầu hủy, timer có thể vừa hết hạn, callback có thể đã được đưa vào event queue, hoặc callback có thể đang chạy. Vì vậy, lời gọi cancel có thể đến quá muộn để ngăn callback.

Một tình huống phổ biến là:

- Một thao tác bắt đầu và đăng ký timeout.
- Thao tác hoàn tất gần đúng lúc timeout hết hạn.
- Một phía cố công bố kết quả thành công, phía kia cố công bố timeout.
- Nếu không có quy tắc phân xử, callback có thể chạy sau khi tài nguyên đã được giải phóng hoặc cả success và timeout cùng được công bố.

**Hủy timer (timer cancellation)** là yêu cầu ngăn một lần kích hoạt trong tương lai theo semantics của API. **Hủy thao tác (operation cancellation)** là yêu cầu dừng công việc mà timer có thể đã kích hoạt. Hai việc này liên quan nhưng không đồng nghĩa.

Bài thuộc chương **Thời gian và bộ định thời** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho timer của hệ điều hành, runtime, event loop, worker scheduler, job scheduler và dịch vụ; chi tiết API phụ thuộc nền tảng.

Sau bài này, người học có thể:

- Mô tả vòng đời timer từ đăng ký tới hủy hoặc callback hoàn tất.
- Phân biệt timer cancellation với cancellation của operation được timer kích hoạt.
- Hiểu vì sao cancel có thể thất bại hoặc không ngăn callback đã được xếp lịch.
- Thiết kế quy tắc phân xử giữa timeout và completion.
- Dùng trạng thái terminal duy nhất và generation ID để loại callback cũ.
- Quản lý tài nguyên callback đang tham chiếu và chờ timer đạt trạng thái quiescent.
- Tránh deadlock khi hủy đồng bộ một timer.
- Chọn chính sách hủy cho timer một lần và timer định kỳ.
- Kiểm tra khác biệt giữa các API timer và nền tảng.

## 2. Vòng đời của một timer

Một timer thường trải qua nhiều giai đoạn:

- **Created:** đối tượng hoặc handle timer đã được tạo.
- **Armed/Scheduled:** timer đã được đăng ký với deadline.
- **Expired:** thời hạn đã tới theo clock mà timer sử dụng.
- **Queued:** callback hoặc notification đã được đưa vào hàng đợi thực thi.
- **Running:** callback đang được thực thi.
- **Completed:** callback đã kết thúc.
- **Cancelled:** timer đã được hủy theo hợp đồng API.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Armed: schedule
    Armed --> Cancelled: cancel trước expiration
    Armed --> Expired: deadline đến
    Expired --> Queued: enqueue callback
    Queued --> Cancelled: suppress nếu API hỗ trợ
    Queued --> Running: scheduler dispatch
    Running --> Completed: callback return
    Completed --> [*]
    Cancelled --> [*]
~~~

Đây là mô hình khái niệm. Một API có thể gộp Expired và Queued, không cho hủy callback đã enqueue, hoặc có thêm trạng thái như Disarmed, Pending, Closing và Destroyed.

Điều quan trọng là **expiration không nhất thiết đồng nghĩa callback đã chạy**. Timer subsystem có thể nhận biết deadline đã đến rồi mới đánh thức scheduler; callback có thể phải chờ event loop hoặc worker rảnh.

## 3. Hủy timer có thể mang những ý nghĩa nào?

Từ cancel thường được dùng cho nhiều bảo đảm khác nhau:

| Bảo đảm | Ý nghĩa |
| --- | --- |
| **Disarm** | Ngăn timer tạo lần kích hoạt tiếp theo. |
| **Remove pending timer** | Gỡ timer khỏi cấu trúc chờ nếu nó chưa hết hạn. |
| **Suppress queued callback** | Ngăn callback đã enqueue nhưng chưa bắt đầu chạy. |
| **Request callback stop** | Báo callback đang chạy dừng tại điểm an toàn. |
| **Wait for quiescence** | Chờ bảo đảm callback không còn chạy và sẽ không bắt đầu nữa. |
| **Destroy timer** | Giải phóng đối tượng/handle sau khi không còn tham chiếu hoặc callback. |

Không phải API nào cũng cung cấp tất cả các bảo đảm trên. Có API cancel chỉ disarm timer tương lai; có API trả về trạng thái cho biết timer đã bị hủy trước khi callback bắt đầu; có API yêu cầu hủy rồi chờ callback đang chạy kết thúc.

Khi dùng timer, cần đọc rõ hợp đồng: cancel có thể ngăn callback đang pending không, callback đã chạy có thể bị dừng không, và khi nào được phép giải phóng dữ liệu callback đang dùng.

## 4. Cancel trước expiration

Đây là trường hợp đơn giản nhất. Timer vẫn đang được đăng ký và deadline chưa tới. Nếu cancel thành công theo API, timer được tháo khỏi scheduler và callback sẽ không được phát sinh từ lần đăng ký đó.

~~~text
timer = schedule(deadline, callback)

nếu operation hoàn tất trước deadline:
    cancel(timer)
    công bố kết quả operation
~~~

Ngay cả trong trường hợp này, cần xem xét race giữa kiểm tra “operation đã hoàn tất” và timer expiration. Hai sự kiện có thể xảy ra gần như đồng thời; không thể dựa vào thứ tự hai dòng code ở caller nếu timer callback chạy trên thread khác.

## 5. Cancel sau expiration nhưng trước khi callback chạy

Timer có thể đã hết hạn và callback đã được đưa vào event queue, nhưng event loop chưa dispatch nó. Một số API có thể loại bỏ callback pending; một số API chỉ có thể disarm lần kích hoạt tiếp theo và callback đã enqueue vẫn sẽ chạy.

~~~mermaid
sequenceDiagram
    participant T as Timer subsystem
    participant Q as Event queue
    participant A as Application
    T->>Q: Enqueue callback khi hết hạn
    Note over Q: Callback đang chờ dispatch
    A->>T: Request cancel
    T-->>A: Kết quả theo semantics API
    alt API suppress được callback pending
        T->>Q: Remove / mark cancelled
    else Callback đã được commit để dispatch
        Q->>A: Callback vẫn có thể chạy
    end
~~~

Nếu callback vẫn có thể chạy, nó phải kiểm tra trạng thái operation hoặc generation token trước khi thực hiện side effect. Chỉ hủy timer handle không đủ để bảo vệ tài nguyên mà callback có thể truy cập.

## 6. Cancel khi callback đã bắt đầu chạy

Khi callback đang chạy, timer đã thực hiện lần kích hoạt của nó. Cancel timer thường không thể tự động dừng đoạn code callback đang thực thi. Nó có thể chỉ ngăn lần lặp tiếp theo của periodic timer.

Nếu cần dừng công việc callback đang làm, callback phải tham gia một giao thức cancellation riêng:

- Nhận cancellation token hoặc cờ trạng thái.
- Kiểm tra tại điểm an toàn.
- Dừng tạo công việc mới.
- Cleanup tài nguyên đã nhận.
- Công bố trạng thái cuối theo quy tắc chung.

Không nên dùng timer cancel như một cơ chế force-stop callback. Một callback có thể đang giữ lock, cập nhật dữ liệu hoặc thực hiện I/O; dừng cưỡng bức có thể để lại trạng thái không nhất quán.

## 7. Cuộc đua giữa timer và thao tác hoàn thành

Một timeout thường được dùng để kết thúc thao tác nếu nó không hoàn thành kịp. Nhưng thao tác có thể hoàn tất đúng lúc timer hết hạn.

~~~mermaid
flowchart TD
    A["Operation đang chạy"]
    B["Completion event"]
    C["Timer expiration"]
    D["Hai sự kiện cạnh tranh"]
    E["Completion thắng"]
    F["Timeout thắng"]
    G["Một kết quả terminal duy nhất"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
    D --> F
    E --> G
    F --> G
~~~

Nếu completion thắng, timeout callback đến sau phải trở thành no-op. Nếu timeout thắng, completion đến muộn không được ghi đè kết quả timeout hoặc settle promise/future lần thứ hai. Nếu không có quy tắc này, ứng dụng có thể gọi callback hai lần, giải phóng tài nguyên hai lần hoặc trả hai kết quả mâu thuẫn.

## 8. Linearization point: nơi phân xử ai thắng

Một thiết kế cần một điểm logic mà tại đó operation được xem là đã hoàn tất hoặc đã timeout. Điểm này có thể là một atomic state transition, một thao tác dưới mutex, hoặc một quyết định của event loop được tuần tự hóa.

Ví dụ dùng trạng thái Pending:

~~~text
state = Pending

on_completion(result):
    nếu chuyển Pending -> Completed thành công:
        cancel timeout timer
        publish success(result)
    ngược lại:
        xử lý như completion đến muộn

on_timeout():
    nếu chuyển Pending -> TimedOut thành công:
        request operation cancellation
        publish timeout
    ngược lại:
        bỏ qua timeout đã thua cuộc đua
~~~

Đây là mã giả. Trong triển khai thực tế, cần bảo đảm dữ liệu kết quả sẵn sàng trước khi công bố Completed và cleanup không chạy đồng thời hai lần. Nếu state transition được thực hiện bằng atomic compare-and-swap, chỉ một bên có thể chuyển Pending sang terminal state thành công.

### 8.1. Không dựa vào thứ tự callback được chạy

Timer callback có thể được dispatch trước completion callback dù thao tác đã hoàn tất ở tầng I/O trước đó nhưng completion notification chưa được xử lý. Nếu nghiệp vụ yêu cầu so sánh thời điểm hoàn tất thực tế, cần có timestamp/sequence theo cùng clock domain và semantics rõ; thông thường hệ thống chọn thời điểm ghi nhận trạng thái terminal làm điểm phân xử.

### 8.2. Timeout có thể là kết quả của caller, không phải của operation

Một wrapper có thể ngừng chờ và trả timeout trong khi operation nền vẫn tiếp tục. Nếu wrapper chọn TimedOut làm kết quả của caller, operation nền vẫn cần được quản lý, hủy hoặc thu hồi kết quả muộn theo hợp đồng. Không được bỏ handle của operation khi nó còn chạy.

## 9. Cancel timer khác cancel operation

Giả sử timer được dùng để khởi động một tác vụ sau 5 giây:

~~~text
timer callback:
    start_background_operation()
~~~

Nếu timer bị hủy trước khi callback chạy, operation có thể chưa từng được tạo. Nhưng nếu callback đã chạy và operation đã bắt đầu, hủy timer không dừng operation đó.

Một thao tác timeout thường có hai đối tượng:

1. Timer chịu trách nhiệm báo thời hạn.
2. Operation chịu trách nhiệm thực hiện công việc.

Khi timeout thắng, ứng dụng có thể cần hủy timer (để không kích hoạt thêm), đồng thời yêu cầu operation dừng. Khi operation hoàn tất trước deadline, ứng dụng hủy timer; operation không cần bị hủy vì nó đã xong.

## 10. Timeout wrapper và operation chạy nền

Một wrapper kiểu race giữa future và timer thường có dạng:

~~~text
timer = schedule(deadline, on_timeout)

on_operation_complete(result):
    nếu claim_terminal(Completed):
        cancel(timer)
        deliver(result)
    else:
        dispose_late_result(result)

on_timeout:
    nếu claim_terminal(TimedOut):
        request_cancel(operation)
        deliver(timeout_error)
~~~

Wrapper phải có ownership rõ ràng đối với operation và timer. Nếu timer thắng, wrapper có thể trả timeout ngay nhưng vẫn cần theo dõi operation cho tới khi nó dừng hoặc chuyển ownership cho một manager khác.

Nếu completion thắng, timer cancel có thể không ngăn callback đã enqueue. Callback timeout cần kiểm tra terminal state và thoát mà không tạo side effect.

## 11. Timer cancellation và callback queue

Event loop thường có ít nhất hai cấu trúc logic:

- Timer queue: lưu timer theo deadline.
- Ready queue: lưu callback đã đủ điều kiện chạy.

Khi deadline tới, timer subsystem có thể chuyển callback từ timer queue sang ready queue. Từ thời điểm đó, cancel timer có thể không còn tác dụng nếu API không hỗ trợ remove callback pending.

~~~mermaid
flowchart LR
    A["Timer queue"]
    B["Deadline đến"]
    C["Ready callback queue"]
    D["Event loop dispatch"]
    E["Callback running"]
    A --> B --> C --> D --> E
~~~

Đây là một mô hình phổ biến, không phải cấu trúc bắt buộc của mọi runtime. Một số hệ thống dùng completion port, kernel timer, worker queue hoặc callback trực tiếp. Dù kiến trúc khác nhau, vẫn cần phân biệt timer còn chờ với callback đã được chuyển sang tầng thực thi.

## 12. Synchronous cancel và asynchronous cancel

API hủy timer có thể có các semantics khác:

| Kiểu hủy | Hành vi thường gặp | Điều caller cần lưu ý |
| --- | --- | --- |
| **Non-blocking cancel** | Ghi nhận yêu cầu hoặc disarm timer rồi trả về ngay. | Callback đã chạy hoặc đang chạy có thể tiếp tục. |
| **Synchronous cancel** | Chờ tới khi callback không còn chạy hoặc không thể bắt đầu nữa theo hợp đồng. | Có thể block; cần tránh giữ lock mà callback cần. |
| **Async cancel** | Trả về một operation/future báo khi quá trình hủy hoàn tất. | Caller cần await/join nếu phải bảo đảm quiescence. |
| **Best-effort cancel** | Thử hủy nhưng không bảo đảm ngăn callback đã được dispatch. | Callback vẫn phải tự kiểm tra trạng thái. |

Không được suy ra semantics chỉ từ tên hàm cancel. Một API có thể trả boolean, status enum, future hoặc không trả thông tin; cần đọc tài liệu để biết “thành công” nghĩa là gì.

## 13. Chờ callback kết thúc: quiescence

**Quiescence** là trạng thái mà callback không còn đang chạy và hệ thống bảo đảm callback của timer đó sẽ không bắt đầu thêm. Điều này quan trọng khi callback giữ tham chiếu tới object, buffer hoặc tài nguyên mà caller muốn giải phóng.

Một quy trình an toàn có thể là:

1. Đánh dấu timer không còn được phép khởi chạy công việc mới.
2. Gửi cancel/disarm.
3. Chờ callback đang chạy kết thúc nếu API hỗ trợ.
4. Xác nhận không còn callback pending.
5. Giải phóng trạng thái và tài nguyên callback tham chiếu.

Chỉ khi đạt điều kiện quiescence theo hợp đồng mới được coi tài nguyên callback không còn bị truy cập.

## 14. Tránh deadlock khi synchronous cancel

Một lỗi tinh vi xảy ra khi caller giữ mutex rồi gọi hàm cancel đồng bộ. Hàm cancel chờ callback kết thúc; callback lại cần cùng mutex để hoàn tất. Hai bên chờ nhau.

~~~mermaid
sequenceDiagram
    participant A as Caller
    participant L as Mutex
    participant C as Timer callback
    A->>L: lock
    C->>C: bắt đầu callback
    A->>A: synchronous cancel, chờ callback
    C->>L: cần lock để kết thúc
    Note over A,C: Caller chờ callback; callback chờ mutex
~~~

Cách tránh:

- Không gọi cancel-and-wait khi đang giữ lock mà callback có thể cần.
- Tách bước disarm khỏi bước chờ callback.
- Đánh dấu trạng thái dưới lock, nhả lock rồi mới chờ quiescence.
- Thiết kế callback không phụ thuộc lock mà caller đang giữ khi cancel.

## 15. Generation ID và callback cũ

Một timer có thể được hủy rồi đăng ký lại trên cùng đối tượng hoặc cùng slot. Callback cũ có thể đã được enqueue trước khi hủy và chạy sau khi timer mới được tạo. Nếu callback chỉ nhìn vào trạng thái chung, nó có thể nhầm là callback của lần đăng ký mới.

Một cách bảo vệ là dùng **generation ID** hoặc token tăng đơn điệu:

~~~text
schedule():
    generation += 1
    my_generation = generation
    register_timer(callback = () => on_timer(my_generation))

on_timer(callback_generation):
    nếu callback_generation != generation:
        return  // callback cũ
    xử lý lần timer hiện tại

cancel_or_reschedule():
    generation += 1
    cancel(previous_timer)
~~~

Khi generation thay đổi, mọi callback mang generation cũ trở thành stale callback và không được thực hiện side effect. Việc so sánh generation cần được đồng bộ nếu nhiều thread có thể schedule/cancel cùng lúc.

### 15.1. Generation ID không thay thế lifetime management

Callback cũ vẫn có thể được gọi và cần đọc generation để tự thoát. Vì vậy, object chứa generation phải còn sống tới khi callback không còn khả năng truy cập nó. Dùng generation giúp ngăn logic cũ chạy nhầm, nhưng không tự ngăn use-after-free.

## 16. Timer handle reuse và ABA

Một số scheduler hoặc thư viện tái sử dụng slot/handle sau khi timer bị hủy. Nếu một callback cũ chỉ giữ numeric handle, handle đó có thể đã được cấp cho timer mới. Callback cũ có thể vô tình tác động tới đối tượng mới.

Đây là dạng vấn đề ABA: giá trị nhận dạng có vẻ giống trước, nhưng đối tượng/lần đăng ký đã thay đổi. Generation counter, unique operation ID hoặc object reference có lifetime được quản lý có thể giúp phân biệt các lần đăng ký.

Không nên dùng timer ID nhỏ có thể tái sử dụng như bằng chứng duy nhất rằng callback thuộc cùng một lần schedule.

## 17. Tài nguyên được callback tham chiếu

Callback có thể capture hoặc giữ tham chiếu tới:

- Object nghiệp vụ.
- Buffer dữ liệu.
- Socket/file handle.
- Context của request.
- Promise/future hoặc completion state.
- Timer handle và scheduler.

Khi hủy timer, cần xác định ai sở hữu các tài nguyên này và thời điểm nào được phép giải phóng. Nếu callback đã enqueue hoặc đang chạy, giải phóng object ngay sau cancel non-blocking có thể gây use-after-free.

Các chiến lược phổ biến:

- Chờ callback quiescent trước khi release.
- Dùng shared ownership/reference counting để tài nguyên sống đủ lâu.
- Dùng weak reference và kiểm tra object còn tồn tại khi callback chạy.
- Dùng generation/token để loại callback stale.
- Chuyển cleanup sang completion handler cuối cùng.

Không có chiến lược nào thay thế việc hiểu chính xác callback có thể bắt đầu hoặc kết thúc lúc nào.

## 18. Timer một lần và timer định kỳ

Timer một lần chỉ có một lần expiration. Timer định kỳ được kích hoạt lặp lại theo chu kỳ hoặc theo chính sách scheduler.

Hủy periodic timer thường cần trả lời:

- Có ngăn lần kích hoạt tiếp theo không?
- Callback của tick hiện tại có tiếp tục không?
- Nếu tick tiếp theo đã enqueue, có bị suppress không?
- Timer có tự động re-arm trước hay sau callback không?
- Khi cancel được gọi từ chính callback, semantics ra sao?

Một số API chỉ dừng các tick tương lai; callback hiện tại vẫn phải return. Nếu callback đang chạy lâu hơn chu kỳ, có thể có tick chồng lấn hoặc tick bị coalesce tùy API.

## 19. Fixed-rate và fixed-delay timer

Timer định kỳ thường có hai cách tính lịch:

- **Fixed-rate:** các deadline dựa trên mốc ban đầu cộng bội số chu kỳ.
- **Fixed-delay:** deadline tiếp theo được tính từ khi lần callback trước kết thúc cộng thêm delay.

| Chính sách | Mốc tính lần kế tiếp | Hệ quả |
| --- | --- | --- |
| Fixed-rate | Mốc dự kiến trước đó + period | Giữ pha lịch; có thể cần catch-up/skip khi trễ. |
| Fixed-delay | Thời điểm callback kết thúc + delay | Không chồng lịch theo thời gian thực thi, nhưng có thể drift. |

Hủy timer định kỳ cần ngăn re-arm hoặc tick tiếp theo theo đúng semantics. Nếu callback tự schedule lần tiếp theo, chỉ hủy timer handle cũ có thể không đủ; cần cancellation state chung cho cả chuỗi.

## 20. Hủy từ bên trong callback

Một callback có thể quyết định không muốn có lần kích hoạt tiếp theo và tự hủy timer. Điều này cần phân biệt:

- Callback đang chạy hủy chính timer hiện tại.
- Callback hủy một timer khác.
- Callback yêu cầu scheduler không re-arm sau khi return.
- Callback tự hủy operation mà nó vừa khởi động.

Một số API cho phép self-cancel không chờ; một số API synchronous cancel có thể deadlock nếu callback chờ chính nó kết thúc. Không gọi một hàm cancel-and-wait từ chính callback nếu API không định nghĩa rõ trường hợp này.

## 21. Timer cancellation khi shutdown

Khi runtime hoặc service shutdown, timer có thể vẫn còn:

- Timer timeout của request.
- Timer retry/backoff.
- Timer định kỳ cập nhật trạng thái.
- Timer cleanup hoặc lease renewal.
- Timer callback đã enqueue nhưng chưa chạy.

Một trình tự shutdown thường cần:

1. Ngừng nhận công việc mới.
2. Đánh dấu scope/service đang đóng để callback mới không tạo work mới.
3. Disarm các timer không còn cần.
4. Yêu cầu hủy operation do timer đã kích hoạt nếu cần.
5. Chờ callback và operation đạt trạng thái an toàn theo deadline shutdown.
6. Giải phóng scheduler, timer handle và context.

Không nên giải phóng scheduler trước khi các callback có thể truy cập nó đã kết thúc. Nếu shutdown có deadline, cần định nghĩa cách xử lý callback không thể dừng đúng hạn.

## 22. Khác biệt giữa các timer API và nền tảng

Tên hàm cancel không đủ để suy ra bảo đảm. Các API có thể khác nhau về việc callback pending có bị remove, callback running có được chờ, timer có tự re-arm và handle có được tái sử dụng.

| Nhóm API | Ví dụ mô hình | Điều cần kiểm tra |
| --- | --- | --- |
| POSIX timer | Timer hệ thống và notification signal/thread. | Signal pending, notification delivery và delete semantics. |
| Linux timerfd | Timer expiration được đọc như bộ đếm qua file descriptor. | Đọc số lần expiration, disarm và lifetime descriptor. |
| Event loop | Timer callback trong loop. | Callback đã vào ready queue có còn hủy được không. |
| Managed runtime | Timer object/cancellation token. | Callback đang chạy, dispose semantics và thread safety. |
| Thread-pool scheduler | Callback được đưa vào worker queue. | Cancel có thể loại work chưa chạy hay chỉ ngăn lần schedule sau. |
| Embedded/RTOS | Software timer hoặc hardware timer. | ISR context, task context, callback restrictions và timing guarantees. |

Đây là các nhóm ví dụ, không phải danh sách API có cùng semantics. Luôn xem tài liệu của nền tảng và phiên bản runtime đang triển khai.

## 23. Chẩn đoán race và lỗi hủy timer

Khi callback vẫn chạy sau cancel hoặc timeout thắng sai, cần thu thập:

| Thông tin | Câu hỏi |
| --- | --- |
| Timer ID và generation | Callback thuộc lần đăng ký nào? |
| Scheduled deadline | Timer được đặt tới hạn lúc nào trên clock domain nào? |
| Expiration time | Timer subsystem ghi nhận hết hạn lúc nào? |
| Enqueue time | Callback đã vào ready queue trước cancel chưa? |
| Callback start/end | Callback đã chạy hay vẫn đang chạy? |
| Cancel request/result | Cancel chỉ disarm hay bảo đảm quiescence? |
| Operation terminal state | Completion, timeout hay cancellation thắng? |
| Resource lifetime | Context/buffer còn sống trong lúc callback truy cập không? |
| Lock ownership | Cancel-and-wait có đang giữ lock callback cần không? |
| Periodic re-arm | Có lần schedule tiếp theo được tạo từ callback không? |

### 23.1. Triệu chứng và hướng điều tra

- **Callback chạy sau cancel:** timer đã expired/enqueued hoặc API cancel không suppress callback pending.
- **Callback chạy hai lần:** nhiều registration, periodic tick chồng lấn hoặc terminal state không được bảo vệ.
- **Success và timeout cùng được trả:** completion/timeout thiếu điểm phân xử nguyên tử.
- **Crash sau khi cancel:** context bị giải phóng trước khi callback pending/running kết thúc.
- **Shutdown treo:** synchronous cancel chờ callback đang cần lock mà shutdown giữ.
- **Timer cũ tác động dữ liệu mới:** thiếu generation ID hoặc handle bị tái sử dụng.
- **Periodic callback vẫn xuất hiện:** chỉ hủy tick hiện tại nhưng callback đã re-arm lần tiếp theo.
- **Cancel trả thành công nhưng callback vẫn chạy:** hợp đồng chỉ disarm lần kích hoạt tương lai, không bảo đảm quiescence.

## 24. Những nhầm lẫn thường gặp

**“Cancel trả về nghĩa callback chắc chắn không chạy.”** Không. API có thể chỉ disarm timer tương lai; callback đã enqueue hoặc đang chạy có thể tiếp tục.

**“Timer đã expired thì callback đã chạy.”** Không. Callback có thể vẫn nằm trong ready queue và chờ scheduler.

**“Hủy timer cũng hủy operation mà timer đã kích hoạt.”** Không. Operation cần cancellation riêng.

**“Callback không chạy nữa thì có thể release context ngay sau cancel.”** Chỉ khi API bảo đảm quiescence hoặc caller đã chờ callback pending/running kết thúc.

**“Timeout callback chạy trước thì operation chắc chắn chưa hoàn tất.”** Không. Completion có thể đã xảy ra nhưng notification chưa được dispatch; cần điểm phân xử được định nghĩa.

**“Một boolean cancelled là đủ cho mọi lần schedule lại.”** Không. Callback cũ có thể chạy sau lần schedule mới; generation ID giúp phân biệt từng registration.

**“Synchronous cancel luôn an toàn.”** Không. Nó có thể deadlock nếu caller giữ lock callback cần hoặc gọi từ chính callback.

**“Hủy periodic timer luôn dừng callback hiện tại.”** Không. Thường chỉ ngăn tick tương lai; callback đang chạy có lifetime riêng.

**“Timer handle không bao giờ được tái sử dụng.”** Không. Một số scheduler tái sử dụng ID/slot; cần generation hoặc identity đủ mạnh.

**“Timer expiration và callback execution xảy ra cùng lúc.”** Không. Scheduler và event loop có thể dispatch callback muộn.

## 25. Tình huống tự kiểm tra

**Tình huống A — Cancel trước deadline.** Timer còn đang Armed và cancel thành công theo API. Điều gì được ngăn? **Lần kích hoạt tương lai của registration đó**, theo hợp đồng API.

**Tình huống B — Callback đã enqueue.** Deadline đã tới, callback nằm trong ready queue. Caller cancel timer. Có chắc callback không chạy không? **Không.** Cần biết API có hỗ trợ suppress callback pending hay không.

**Tình huống C — Callback đang chạy.** Timer cancel được gọi khi callback đang thực thi. Cancel có dừng code callback ngay không? **Thông thường không.** Cần cancellation protocol riêng trong operation.

**Tình huống D — Timeout race.** Completion và timeout cùng cố chuyển state Pending. Cần điều gì để chỉ có một kết quả? **Một linearization point**, ví dụ atomic transition hoặc quyết định được tuần tự hóa.

**Tình huống E — Timer vs operation.** Timer đã kích hoạt và operation bắt đầu. Hủy timer có dừng operation không? **Không.** Phải yêu cầu hủy operation riêng.

**Tình huống F — Synchronous cancel.** Caller giữ mutex M rồi chờ callback kết thúc; callback cần M. Có thể xảy ra gì? **Deadlock.** Nhả lock trước khi chờ quiescence.

**Tình huống G — Reschedule.** Timer cũ bị cancel nhưng callback cũ đã enqueue; cùng object được schedule lại. Làm sao ngăn callback cũ xử lý state mới? **Gắn generation ID vào từng registration và bỏ qua callback có generation cũ.**

**Tình huống H — Periodic timer.** Callback tự đăng ký tick tiếp theo. Hủy handle của tick hiện tại có đủ dừng chuỗi không? **Không nhất thiết.** Cần trạng thái cancellation chung hoặc hủy registration kế tiếp.

**Tình huống I — Resource lifetime.** Callback giữ tham chiếu tới buffer. Cancel non-blocking trả về; có thể giải phóng buffer ngay không? **Không**, trừ khi API bảo đảm callback không còn có thể truy cập buffer.

**Tình huống J — Shutdown.** Service giải phóng event loop trong khi callback timeout đã enqueue. Rủi ro gì? **Callback có thể truy cập scheduler/context đã bị giải phóng.** Shutdown cần drain hoặc chờ quiescence theo hợp đồng.

## 26. Ghi nhớ

Timer có thể đang được schedule, đã expired, đã enqueue callback hoặc đang chạy. Hủy trước expiration thường có thể ngăn lần kích hoạt; hủy sau khi callback đã enqueue hoặc bắt đầu phụ thuộc vào semantics API. **Cancel timer không đồng nghĩa cancel operation** mà callback đã khởi động, và cancel trả về không nhất thiết bảo đảm callback đã quiescent.

Hãy xác định rõ hợp đồng cancel, chọn một điểm phân xử giữa completion và timeout để chỉ có một terminal state, dùng generation ID để loại callback cũ sau reschedule, và giữ tài nguyên sống cho tới khi callback không còn truy cập. Tránh synchronous cancel khi đang giữ lock callback cần; với timer định kỳ, bảo đảm không có lần re-arm mới sau khi scope đã đóng. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
