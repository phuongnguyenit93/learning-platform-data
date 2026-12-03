# Callback, luồng gọi vào và truyền lỗi giữa các môi trường

Một chương trình có thể gọi hàm của thư viện khác, nhưng chiều gọi cũng có thể đảo ngược: chương trình đăng ký một hàm để thư viện, hệ điều hành, plugin host hoặc runtime khác gọi lại khi có sự kiện. Cơ chế đó gọi là **callback**. Khi callback được gọi qua ranh giới giữa các module, process hoặc runtime, hệ thống phải thống nhất cách biểu diễn hàm, truyền tham số, trả kết quả, quản lý bộ nhớ và xử lý lỗi.

Ranh giới này thường được mô tả bởi **ABI (Application Binary Interface)**. ABI quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân, bao gồm calling convention, cách truyền tham số, kiểu dữ liệu, bố cục cấu trúc, symbol, quy tắc trả về và đôi khi cả cơ chế unwind hoặc xử lý lỗi. Hai thành phần có thể dùng ngôn ngữ khác nhau nhưng vẫn tương tác nếu cùng tuân thủ một ABI và hợp đồng dữ liệu.

Khi một callback đi từ thư viện native vào runtime managed, từ plugin vào host, hoặc từ OS vào ứng dụng, cần làm rõ ba luồng:

- **Luồng gọi vào (entry/call-in):** ai gọi callback, callback chạy trên thread hoặc execution context nào, và có thể gọi lại API nào.
- **Luồng trả về (return path):** callback trả kết quả theo ABI nào, ai tiếp tục công việc sau khi callback kết thúc.
- **Luồng lỗi (error path):** lỗi được trả bằng status, error object, exception, callback riêng hay kênh bất đồng bộ nào.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các ví dụ dùng pseudocode và khái niệm hệ thống; quy tắc cụ thể phụ thuộc ABI, OS, runtime, compiler và thư viện.

## 1. Callback là gì?

Callback là một hàm hoặc callable được một thành phần cung cấp cho thành phần khác để thành phần nhận gọi lại vào thời điểm hoặc trong điều kiện đã thỏa thuận.

Thay vì thư viện quyết định toàn bộ hành vi, caller truyền một điểm mở rộng để thư viện thông báo kết quả, yêu cầu xử lý hoặc chuyển quyền điều khiển về ứng dụng.

Ví dụ khái niệm:

~~~text
register_callback(on_data, context)

library_receives_data():
    on_data(data, context)
~~~

Callback có thể được gọi:

- Ngay trong lời gọi đăng ký hoặc lời gọi API hiện tại.
- Sau đó trên cùng thread.
- Trên worker thread của thư viện.
- Trên event loop hoặc UI thread.
- Trong một execution context do OS hoặc framework quản lý.
- Nhiều lần cho tới khi được unregister hoặc resource kết thúc.

Từ callback chỉ mô tả vai trò gọi lại; nó không tự quy định đồng bộ, bất đồng bộ, thread nào, số lần gọi hay cách truyền lỗi. Những điều đó phải nằm trong contract.

## 2. Luồng gọi thông thường và luồng gọi vào callback

Trong lời gọi thông thường, ứng dụng gọi thư viện và chờ thư viện trả về. Với callback, thư viện có thể gọi ngược vào mã ứng dụng trong khi lời gọi thư viện đang chạy hoặc ở một thời điểm sau.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant L as Library / host
    A->>L: Gọi API và truyền callback
    L-->>A: Lưu callback/context
    L->>L: Thực hiện công việc
    L->>A: Gọi callback khi có kết quả/sự kiện
    A->>A: Xử lý callback
    A-->>L: Trả status hoặc kết quả
    L-->>A: API tiếp tục hoặc hoàn tất
~~~

Điểm quan trọng là callback tạo ra một luồng điều khiển đi ngược qua ranh giới module. Thư viện phải gọi hàm của ứng dụng theo đúng ABI mà hai bên đã thống nhất, còn ứng dụng phải tuân thủ các quy tắc gọi lại của thư viện.

## 3. ABI là hợp đồng nhị phân

ABI quy định những chi tiết mà binary cần thống nhất để gọi hàm và trao đổi dữ liệu. Các thành phần thường gồm:

- Calling convention: tham số nằm ở register hay stack, ai dọn stack.
- Quy tắc return value: giá trị trả về nằm ở đâu và có cấu trúc thế nào.
- Register preservation: register nào caller hoặc callee phải bảo toàn.
- Stack alignment và layout.
- Kiểu dữ liệu, kích thước, alignment và struct layout.
- Symbol name, symbol visibility và linking.
- Quy tắc truyền pointer, string, array và callback.
- Quy tắc ownership, allocator và lifetime nếu API quy định.
- Exception/unwind và error representation nếu ABI hỗ trợ.

Một hàm có cùng tên và logic nhưng khác calling convention hoặc layout tham số vẫn có thể không tương thích nhị phân. Callback function pointer cũng phải tuân thủ đúng ABI, không chỉ có số tham số tương tự.

## 4. Callback signature và calling convention

Callback signature mô tả kiểu tham số, kiểu trả về và quy ước gọi. Ví dụ một contract trừu tượng:

~~~text
Callback(
    event_type,
    payload_pointer,
    payload_size,
    user_context
) -> callback_status
~~~

Hai bên cần thống nhất:

- Số lượng và thứ tự tham số.
- Kiểu và kích thước của từng tham số.
- Alignment và cách truyền tham số.
- Quy tắc truyền pointer có thể null hay không.
- Kiểu trả về và ý nghĩa từng giá trị.
- Calling convention và ABI version.
- Thread-safety và reentrancy.
- Lifetime của payload và user context.

Không được truyền một function pointer có signature gần giống rồi hy vọng ABI tự chuyển đổi. Sai calling convention hoặc kiểu tham số có thể làm hỏng register, stack hoặc dữ liệu mà lỗi chỉ xuất hiện ở một số kiến trúc.

## 5. Function pointer và callable có môi trường

Một function pointer native thường trỏ tới mã thực thi có signature xác định. Nhưng một callable ở runtime cấp cao có thể bao gồm cả mã và môi trường, ví dụ closure giữ biến đã capture.

Vì vậy, một closure không nhất thiết có thể chuyển trực tiếp thành function pointer C hoặc ABI thuần. Một số runtime cần tạo trampoline hoặc adapter có ABI phù hợp, rồi lưu context riêng.

Mô hình phổ biến:

~~~text
native_callback_function(event, context):
    managed_callable = lookup_or_recover(context)
    result = invoke_managed_callable(managed_callable, event)
    return convert_result_to_abi(result)
~~~

Trampoline là cầu nối giữa representation callable của runtime và function pointer mà ABI bên ngoài có thể gọi. Nó cũng là nơi thích hợp để kiểm tra context, bắt exception và chuyển đổi kiểu dữ liệu.

## 6. User context và opaque pointer

Callback API thường có tham số context/user-data để caller gắn trạng thái riêng cho mỗi lần đăng ký. Thư viện không cần hiểu nội dung context; nó chỉ chuyển lại giá trị đó khi gọi callback.

Ví dụ:

~~~text
context = create_application_state()

register_callback(
    callback = on_event,
    user_context = context
)

on_event(event, user_context):
    state = recover_application_state(user_context)
    update_state(state, event)
~~~

Context có thể là pointer opaque, integer token hoặc handle. Hợp đồng cần xác định:

- Ai tạo và ai sở hữu context.
- Context phải sống tới khi nào.
- Thư viện có giữ context sau khi hàm đăng ký trả về không.
- Có thể dùng cùng context cho nhiều callback hay không.
- Ai giải phóng context và vào thời điểm nào.
- Callback đang chạy có thể truy cập context trong lúc unregister không.

Không nên truyền địa chỉ của biến tạm trên stack nếu callback có thể được gọi sau khi hàm đăng ký đã trả về.

## 7. Lifetime: đăng ký, gọi, unregister và giải phóng

Callback có vòng đời riêng. Unregister thường ngăn lời gọi mới trong tương lai, nhưng không phải API nào cũng bảo đảm callback đang chạy đã kết thúc tại thời điểm unregister trả về.

~~~mermaid
stateDiagram-v2
    [*] --> Unregistered
    Unregistered --> Registered: Register callback
    Registered --> Invoking: Event arrives
    Invoking --> Registered: Callback returns
    Registered --> Unregistering: Unregister
    Invoking --> Unregistering: Unregister while callback in flight
    Unregistering --> Quiescent: No new/in-flight calls
    Quiescent --> Unregistered: Release context
~~~

Một contract an toàn cần phân biệt:

- **Disable:** không lên lịch callback mới.
- **Unregister:** gỡ callback khỏi nguồn phát.
- **Drain/quiesce:** chờ các callback đã bắt đầu hoàn tất.
- **Release context:** giải phóng user data sau khi không còn callback có thể dùng.
- **Unload module:** gỡ code chứa callback sau khi mọi lời gọi đã kết thúc.

Nếu giải phóng context hoặc unload module ngay sau unregister trong khi callback vẫn đang chạy, có thể xảy ra use-after-free hoặc gọi vào code đã unload.

## 8. Callback đồng bộ và bất đồng bộ

**Synchronous callback** được gọi ngay trong luồng thực thi của API hoặc trước khi API hoàn tất. Caller có thể quan sát kết quả callback trước khi lời gọi ban đầu trả về.

**Asynchronous callback** được gọi sau đó, thường trên event loop hoặc worker thread. API đăng ký hoặc khởi chạy công việc có thể trả về trước khi callback chạy.

| Thuộc tính | Callback đồng bộ | Callback bất đồng bộ |
| --- | --- | --- |
| Thời điểm gọi | Trong call stack hiện tại | Sau đó, theo scheduler/event source |
| Thread | Thường là thread gọi, trừ khi contract nói khác | Có thể là worker/event-loop thread |
| Lifetime context | Ít nhất tới khi call kết thúc | Phải sống tới khi callback và mọi operation liên quan hoàn tất |
| Truyền lỗi | Có thể trả qua call stack/status | Cần result callback, future, queue hoặc error channel |
| Reentrancy | Có thể gọi lại ngay trong API hiện tại | Có thể xảy ra đồng thời hoặc sau khi state đã đổi |
| Shutdown | API có thể chờ callback kết thúc | Cần cancel, drain hoặc join theo contract |

Tên hàm như register hoặc start không cho biết callback là sync hay async. Phải xem contract và cả hành vi khi có lỗi.

## 9. Thread affinity và execution context

Callback có thể chạy trên thread của caller, thread nội bộ của thư viện, thread do OS cấp hoặc event loop được chỉ định. Đây là một phần quan trọng của ABI/application contract.

Cần xác định:

- Callback có luôn chạy trên một thread cố định không?
- Nhiều callback có thể chạy song song không?
- Callback có được phép gọi API của host/runtime không?
- Có cần dispatch về UI/main thread không?
- Thread có gắn với runtime state, garbage collector hoặc thread-local storage không?
- Callback có thể chạy trong signal/interrupt context bị hạn chế không?

Một callback chạy trên thread không được attach vào managed runtime có thể không được phép truy cập object managed trực tiếp. Host có thể cần API attach/detach thread hoặc dispatch công việc về runtime thread phù hợp.

Không được tự giả định callback chạy trên thread đã đăng ký nó.

## 10. Reentrancy: callback có thể gọi ngược vào thư viện

Reentrancy xảy ra khi một API đang chạy gọi callback, rồi callback lại gọi vào API của cùng thư viện hoặc một thành phần liên quan trước khi lời gọi ban đầu hoàn tất.

Ví dụ:

~~~text
library_operation():
    lock(internal_mutex)
    invoke_callback()
    continue_operation()
    unlock(internal_mutex)

application_callback():
    library_query()  # có thể cố lấy lại internal_mutex
~~~

Nếu thư viện giữ non-recursive lock khi gọi callback và callback gọi lại API cần lock đó, hệ thống có thể deadlock. Ngay cả khi không deadlock, callback có thể quan sát state ở giữa một transaction hoặc invariant chưa hoàn tất.

Contract nên quy định callback có được gọi API reentrant không, thư viện có giữ lock khi callback chạy không, state nào đã commit, và API nào an toàn để gọi lại. Thiết kế tốt thường tránh gọi mã bên ngoài khi đang giữ lock nội bộ.

## 11. Callback đồng thời và chia sẻ state

Nếu thư viện gọi callback trên nhiều worker thread, nhiều invocation có thể cùng truy cập context hoặc state của ứng dụng.

Cần chọn một mô hình rõ:

- Serialize mọi callback trên một executor.
- Cho phép concurrent callback và yêu cầu callback thread-safe.
- Partition callback theo key hoặc resource.
- Dùng queue để callback chỉ enqueue công việc nhẹ cho worker riêng.
- Dùng lock/atomic để bảo vệ state chia sẻ.

Nếu API bảo đảm callback tuần tự, bảo đảm đó cần ghi rõ phạm vi: trên một registration, một object, một connection hay toàn process. Hai registration khác nhau vẫn có thể chạy đồng thời.

## 12. Callback trong event loop và quy tắc không block

Event loop thường xử lý nhiều nguồn event trên một thread hoặc một nhóm thread nhỏ. Callback chạy quá lâu có thể chặn các callback khác, làm tăng latency và gây backlog.

Callback event-loop nên:

- Thực hiện công việc ngắn và có giới hạn.
- Không block chờ network/disk nếu runtime yêu cầu nonblocking.
- Không giữ lock lâu.
- Chuyển công việc nặng sang worker pool.
- Trả quyền điều khiển về event loop nhanh chóng.
- Xử lý cancellation và shutdown theo contract.

Nếu callback cần chờ một thao tác bất đồng bộ, nên submit operation và tiếp tục khi có completion thay vì block thread điều phối.

## 13. Callback qua ranh giới runtime

Một callback có thể đi từ native code vào managed runtime, từ plugin vào host, hoặc từ một runtime nhúng vào ứng dụng chủ.

Các khác biệt cần xử lý gồm:

- Representation của function/callable.
- Cách attach thread vào runtime.
- Garbage collector và object handle.
- String encoding và string lifetime.
- Exception model.
- Memory allocator.
- Thread-local state và runtime initialization.
- Shutdown order giữa host, plugin và runtime.

Không nên giữ raw pointer tới object managed nếu runtime yêu cầu handle/root để ngăn garbage collector di chuyển hoặc thu hồi object. Adapter cần dùng cơ chế interop được runtime hỗ trợ.

## 14. Callback qua process hoặc network không phải function pointer trực tiếp

Function pointer chỉ có ý nghĩa trong address space và ABI phù hợp. Nó không thể gửi qua network để process hoặc máy khác gọi trực tiếp.

Khi callback đi qua process boundary, hệ thống thường chuyển thành IPC message, RPC request, event subscription hoặc protocol command. Phía nhận dùng registration ID, endpoint hoặc routing key để tìm handler cục bộ.

~~~mermaid
flowchart LR
    A["Process A: callback registration"]
    A --> B["IPC / RPC message"]
    B --> C["Process B: dispatch table"]
    C --> D["Local handler"]
    D --> E["Response / error message"]
    E --> A
~~~

Trong mô hình này, callback là khái niệm logic. Cơ chế thực tế là message exchange; cần thêm timeout, retry, authentication, correlation ID và serialization. Không được truyền raw pointer hoặc địa chỉ code giữa process.

## 15. Dữ liệu và kiểu tham số qua ABI

Hai bên phải thống nhất layout và semantics của dữ liệu callback:

- Integer width và signedness.
- Floating-point representation.
- Boolean representation.
- Enum width và giá trị hợp lệ.
- Struct field order, size, alignment và padding.
- Pointer width và null representation.
- Array length và ownership.
- String encoding, terminator và length.
- Versioning của payload.

Một kiểu có cùng tên ở hai runtime không nhất thiết có cùng binary layout. Ví dụ, boolean, enum hoặc string có thể có representation khác nhau. Dùng kiểu ABI ổn định như fixed-width integer và struct có version/size thường an toàn hơn khi cần tương tác lâu dài.

## 16. Ownership của tham số và giá trị trả về

Callback có thể nhận pointer tới payload hoặc trả pointer tới kết quả. Contract phải xác định ai sở hữu bộ nhớ và ai chịu trách nhiệm giải phóng.

Các mô hình thường gặp:

- **Borrowed input:** callback chỉ được đọc/dùng trong thời gian callback chạy.
- **Transferred ownership:** quyền sở hữu chuyển cho callback hoặc caller.
- **Copied data:** bên nhận nhận bản sao độc lập.
- **Opaque handle:** dữ liệu được quản lý bởi API; phải release bằng hàm tương ứng.
- **Caller-provided buffer:** caller cấp buffer và công bố capacity.

Không nên giải phóng memory do runtime khác cấp bằng allocator của mình nếu contract không bảo đảm allocator tương thích. Cách an toàn thường là module tạo dữ liệu cũng cung cấp hàm destroy/release tương ứng.

## 17. Exception không nên vượt qua ABI boundary tùy tiện

Exception của một runtime có thể dựa vào metadata unwind, stack frame layout, personality routine hoặc runtime-specific state. Runtime khác có thể không hiểu hoặc không hỗ trợ cơ chế đó.

Nếu exception vượt qua boundary không tương thích, hậu quả có thể gồm:

- Stack không unwind đúng.
- Destructor/finalizer không chạy theo kỳ vọng.
- Runtime state bị hỏng.
- Exception type không thể nhận diện.
- Process terminate hoặc hành vi không xác định theo ABI.

Quy tắc an toàn là bắt exception ở phía runtime phát sinh, sau đó chuyển thành status code, error object hoặc error callback theo ABI đã định. Chỉ cho exception đi qua boundary nếu hai bên có contract và ABI unwind tương thích rõ ràng.

## 18. Truyền lỗi bằng status code

Một ABI đơn giản thường trả status code:

~~~text
status = perform_operation(input, output)

if status != SUCCESS:
    handle_status(status)
~~~

Status code phù hợp khi cần giao diện nhị phân ổn định, ít phụ thuộc runtime và dễ gọi từ nhiều ngôn ngữ.

Cần quy định:

- Giá trị success và từng nhóm lỗi.
- Status có phải enum cố định width không.
- Có mã lỗi unknown/future version không.
- Output có hợp lệ khi status thất bại không.
- Có partial result không.
- Caller có được retry không.
- Error detail lấy qua API nào.

Không nên dùng một giá trị số mơ hồ mà không có error domain hoặc tài liệu. Nếu nhiều module có thể trả cùng một số, caller cần biết số đó thuộc namespace lỗi nào.

## 19. Error object và error domain

Khi cần nhiều thông tin, API có thể trả error object hoặc cấu trúc kết quả gồm status và detail.

Một error record có thể chứa:

~~~text
domain:
code:
message:
cause:
operation:
resource:
retryable:
correlation_id:
detail_handle:
~~~

**Error domain** xác định nguồn/namespace của mã lỗi, ví dụ OS, transport, protocol, database hoặc application. Code 5 trong domain này có thể khác code 5 ở domain khác.

Message dành cho người đọc không nên là cơ sở duy nhất để logic máy quyết định. Caller nên dùng domain + code hoặc typed status; message có thể được bản địa hóa hoặc thay đổi.

Error object cũng cần ownership/lifetime rõ: caller có phải release không, message có borrowed không, cause chain sâu tối đa bao nhiêu, và object có thể được giữ sau callback không.

## 20. Truyền lỗi qua callback bất đồng bộ

Trong callback bất đồng bộ, lỗi xảy ra sau khi API khởi tạo đã trả về. Vì vậy, return value của hàm khởi tạo chỉ có thể báo việc đăng ký/submit thành công, không thể đại diện cho mọi lỗi xảy ra sau đó.

Một API có thể dùng callback completion:

~~~text
start_operation(input, on_complete, context)

on_complete(status, result, error, context):
    if status == SUCCESS:
        consume(result)
    else:
        record(error)
~~~

Hoặc dùng future/promise, event queue hay error channel. Contract phải nói rõ callback completion được gọi đúng một lần, có thể bị hủy, có thể không gọi nếu submit thất bại, hoặc có một callback riêng cho cancellation.

Nếu callback completion cũng có thể lỗi, cần quy định lỗi callback được ghi log, trả về đâu hoặc có thể làm hỏng operation gốc hay không. Không thể truyền lỗi ngược về call stack đã kết thúc.

## 21. Error propagation qua nhiều tầng

Một operation có thể đi qua nhiều lớp: ứng dụng, adapter, thư viện native, OS và dịch vụ từ xa. Mỗi tầng có thể chuyển đổi lỗi.

~~~mermaid
flowchart TD
    A["Application"]
    B["Interop adapter"]
    C["Native library"]
    D["OS / transport"]
    E["Remote service"]
    A --> B --> C --> D --> E
    E -.->|"Error at source"| D
    D -.->|"Map / wrap"| C
    C -.->|"Preserve cause"| B
    B -.->|"Stable API error"| A
~~~

Một lỗi tốt nên giữ được:

- Error domain và code gốc.
- Operation đang thực hiện.
- Resource hoặc endpoint liên quan.
- Cause chain khi có chuyển đổi.
- Retryability và transient/permanent classification.
- Correlation/request ID.
- Partial progress nếu operation không atomic.

Không nên thay mọi lỗi thành một thông báo chung như “operation failed”. Cũng không nên để caller phụ thuộc vào chuỗi message nội bộ của OS hoặc thư viện.

## 22. Thread-local last-error và lỗi dễ bị ghi đè

Một số API hệ điều hành hoặc thư viện cung cấp cơ chế last-error, ví dụ trạng thái lỗi gắn với thread. Caller phải đọc error ngay sau thao tác thất bại theo đúng contract.

Nếu gọi thêm một API khác trước khi lấy error, giá trị có thể bị ghi đè hoặc không còn liên quan tới thao tác ban đầu. Last-error cũng không tự truyền qua thread khác hoặc callback bất đồng bộ.

Mẫu an toàn:

~~~text
result = system_call()

if result indicates failure:
    error_code = get_last_error_immediately()
    translate_and_record(error_code)
~~~

Không nên lưu last-error toàn cục cho nhiều thread. Nếu cần chuyển lỗi sang thread khác, hãy copy code/domain/detail vào error object hoặc message sở hữu độc lập.

## 23. Lỗi trong callback và lỗi của operation gốc

Có ít nhất hai lỗi khác nhau:

1. **Operation error:** công việc do thư viện hoặc runtime thực hiện thất bại.
2. **Callback error:** handler của ứng dụng thất bại khi xử lý notification hoặc kết quả.

Hai lỗi có thể xảy ra đồng thời. Ví dụ operation hoàn tất thành công nhưng callback không thể cập nhật state; hoặc operation thất bại rồi callback báo lỗi khi ghi log.

Contract cần xác định callback return value có được thư viện diễn giải không, callback exception có bị bắt không, lỗi callback có hủy operation khác không, và lỗi nào là primary/cause.

Không nên âm thầm thay operation error bằng callback error hoặc ngược lại. Có thể lưu cả hai trong một error aggregate hoặc log riêng với cùng correlation ID.

## 24. Cancellation và lỗi khi callback đang chạy

Cancellation là một yêu cầu điều khiển, không nhất thiết là lỗi. Một callback có thể nhận cancellation notification hoặc completion với status canceled.

Cần phân biệt:

- Cancel được yêu cầu.
- Cancel được chấp nhận.
- Operation thực sự dừng.
- Callback đã bắt đầu và không thể bị dừng tức thời.
- Side effect đã commit trước khi cancellation tới.
- Resource được release sau khi callback hoàn tất.

Nếu unregister callback trong lúc invocation đang chạy, API cần định nghĩa có chờ callback đó hay không. Nếu cancel từ bên trong callback, cần tránh deadlock do chờ chính invocation hiện tại kết thúc.

## 25. Versioning và ổn định ABI

Callback API thường được dùng qua nhiều phiên bản thư viện hoặc plugin. Cần có cách tiến hóa mà không phá binary cũ.

Các kỹ thuật phổ biến:

- Version number cho API hoặc callback table.
- Struct có size/version field.
- Reserved fields để mở rộng trong tương lai.
- Opaque handle thay vì công khai layout nội bộ.
- Fixed-width integer và enum representation rõ.
- Symbol versioning hoặc entry point versioned.
- Feature negotiation/capability query.
- Quy tắc tương thích ngược và deprecation.

Không nên thêm field vào struct công khai mà không xem xét alignment, size và cách caller cũ cấp buffer. Một callback table có thể được truyền kèm struct size để host chỉ đọc những field mà plugin thực sự hỗ trợ.

## 26. Shutdown order giữa host, plugin và callback

Một lỗi phổ biến xảy ra khi host unload plugin hoặc dừng runtime trong khi callback vẫn có thể được gọi.

Shutdown an toàn thường gồm:

1. Ngừng nhận công việc mới.
2. Ngăn nguồn phát tạo callback mới.
3. Unregister callback.
4. Cancel operation đang chờ nếu contract cho phép.
5. Drain callback/in-flight invocation.
6. Release user context và object handle.
7. Detach thread khỏi runtime nếu cần.
8. Unload module hoặc destroy runtime sau cùng.

Thứ tự chính xác phụ thuộc host và API. Nguyên tắc là code và dữ liệu mà callback cần phải còn sống cho tới khi không còn lời gọi nào có thể truy cập chúng.

## 27. Bảo mật tại callback boundary

Callback là một điểm gọi vào code của thành phần khác. Nếu plugin hoặc module không tin cậy có thể đăng ký callback, host cần kiểm soát quyền và dữ liệu truyền vào.

Các điểm cần xem xét:

- Xác thực nguồn đăng ký và quyền được cấp.
- Không truyền pointer nhạy cảm nếu không cần.
- Kiểm tra length, count, enum và pointer trước khi dùng.
- Giới hạn thời gian và tài nguyên callback.
- Tránh callback chạy trong context đặc quyền nếu không cần.
- Không để callback sửa state nội bộ khi invariant chưa được bảo vệ.
- Có timeout/cancellation cho callback từ process hoặc service khác.
- Cách ly crash của plugin nếu yêu cầu độ tin cậy cao.

Không nên xem function pointer hoặc registration token là bằng chứng đủ về danh tính hay quyền. Quyền phải được xác định bởi host/security model.

## 28. Kiểm thử và chẩn đoán callback boundary

Một bộ kiểm thử ABI/callback nên bao gồm:

- Gọi callback bình thường và kiểm tra tham số/return.
- Callback nhận null, payload rỗng hoặc size biên theo contract.
- Callback sync và async.
- Callback trên thread khác hoặc nhiều thread đồng thời.
- Callback reentrant gọi lại API.
- Callback ném exception hoặc báo lỗi.
- Unregister trong khi callback đang chạy.
- Shutdown/unload khi có operation in-flight.
- Context hết lifetime hoặc bị release sớm.
- ABI mismatch, version mismatch và struct size khác.
- Error code/domain được giữ qua từng tầng.
- Cancellation và timeout tại mọi giai đoạn.

Log/trace nên ghi registration ID, callback ID, thread ID, operation ID, correlation ID, thời điểm gọi/bắt đầu/kết thúc, status và error domain/code. Tránh ghi raw pointer hoặc dữ liệu nhạy cảm không cần thiết.

## 29. Checklist thiết kế callback và error contract

- [ ] ABI và calling convention được chỉ rõ.
- [ ] Callback signature, parameter layout và return type ổn định.
- [ ] Callable/closure được adapter bằng trampoline phù hợp nếu cần.
- [ ] User context có ownership và lifetime rõ.
- [ ] Xác định callback sync hay async.
- [ ] Xác định thread affinity và concurrency.
- [ ] Xác định reentrancy và lock policy.
- [ ] Unregister, cancel, drain và shutdown có semantics rõ.
- [ ] Payload, string, buffer và error object có ownership rõ.
- [ ] Exception được xử lý tại boundary hoặc có ABI unwind tương thích.
- [ ] Error domain/code và cause chain được bảo toàn.
- [ ] Callback error tách biệt operation error.
- [ ] Last-error được đọc đúng thời điểm và đúng thread.
- [ ] API có versioning và quy tắc tương thích.
- [ ] Có kiểm thử crash, race, duplicate invocation và unload.

## 30. Những nhầm lẫn cần tránh

**“Callback chỉ là truyền function pointer.”** Không. Còn có calling convention, context, lifetime, threading, reentrancy và error contract.

**“Hàm có signature giống nhau thì ABI tương thích.”** Không. Calling convention, layout, alignment và return convention cũng phải khớp.

**“Closure có thể truyền thẳng như function pointer.”** Không nhất thiết. Closure có captured environment; thường cần trampoline và context.

**“Unregister nghĩa là không còn callback đang chạy.”** Không nhất thiết. Có thể còn invocation in-flight; cần drain/quiesce theo contract.

**“Callback luôn chạy trên thread đăng ký.”** Không. Nó có thể chạy trên worker, event loop hoặc thread do OS quản lý.

**“Callback bất đồng bộ có thể trả lỗi qua return của hàm start.”** Không. Hàm start đã trả trước khi lỗi xảy ra; cần completion/error channel riêng.

**“Exception có thể đi qua mọi ABI.”** Không. Unwind/runtime model phải tương thích; nếu không, cần catch và translate tại boundary.

**“Mọi mã lỗi cùng số có cùng nghĩa.”** Không. Cần error domain và contract của từng API.

**“Last-error là trạng thái toàn process.”** Không. Nhiều API gắn nó với thread và yêu cầu đọc ngay sau lời gọi thất bại.

**“Đóng plugin là callback tự hết.”** Không. Phải ngăn callback mới và drain invocation trước khi unload code/context.

**“Callback chạy thành công nghĩa operation thành công.”** Không. Callback có thể chỉ báo trạng thái; cần xem operation status và callback status riêng.

## 31. Ghi nhớ

Callback cho phép một thành phần gọi ngược vào thành phần đã đăng ký handler. Khi callback đi qua ABI hoặc runtime boundary, hai bên cần một hợp đồng nhị phân và vòng đời rõ ràng.

Hãy nhớ:

1. **ABI là hợp đồng:** calling convention, signature, layout, return và error representation phải khớp.
2. **Entry flow phải rõ:** callback chạy lúc nào, trên thread nào và trong execution context nào.
3. **Context phải sống đủ lâu:** unregister không tự chứng minh invocation đã kết thúc.
4. **Reentrancy và concurrency phải được quy định:** tránh deadlock, race và state chưa nhất quán.
5. **Exception không tự xuyên boundary:** bắt và chuyển thành status/error object nếu unwind không tương thích.
6. **Error có domain và nguồn:** giữ code gốc, cause, operation và correlation ID.
7. **Async error cần kênh riêng:** completion callback, future, queue hoặc error event.
8. **Shutdown phải drain:** chỉ release context hoặc unload module khi không còn callback có thể chạy.

Một callback boundary đáng tin cậy không chỉ chuyển được quyền điều khiển. Nó phải xác định được ai sở hữu dữ liệu, ai chịu trách nhiệm kết thúc lời gọi, callback chạy trong điều kiện nào và lỗi được chuyển về đâu. Khi các quy tắc đó được định nghĩa ở ABI và tuân thủ bởi runtime cùng các thành phần tích hợp, chương trình có thể tương tác an toàn giữa các module và môi trường thực thi khác nhau, không phụ thuộc ngôn ngữ lập trình.
