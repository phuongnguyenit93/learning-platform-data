# Tương tác với hệ điều hành hoặc thư viện native qua lớp giao tiếp

## 1. Vì sao máy ảo cần một lớp giao tiếp với native?

Một chương trình chạy trong máy ảo (virtual machine — VM) hoặc managed runtime thường làm việc với object, kiểu dữ liệu và cơ chế quản lý bộ nhớ do runtime cung cấp. Nhưng nhiều khả năng của máy tính vẫn nằm bên ngoài VM: đọc tệp, mở socket, truy cập thiết bị, gọi API hệ điều hành, dùng thư viện mật mã, giải mã media hoặc tận dụng một thư viện native đã có.

VM cần một cơ chế để đi qua ranh giới đó. Cơ chế này thường được gọi là **native interface**, **foreign function interface (FFI)**, **interop layer**, **bridge** hoặc **binding layer**. Nó chuyển lời gọi, dữ liệu, quyền sở hữu và kết quả giữa thế giới do VM quản lý với mã native chạy trong cùng process hoặc qua một thành phần hệ thống.

Bridge không chỉ đổi tên hàm. Nó phải xử lý khác biệt về ABI, layout dữ liệu, calling convention, memory lifetime, garbage collector, thread, exception, callback và bảo mật. Một lời gọi native sai hợp đồng có thể làm hỏng heap, deadlock hoặc khiến toàn bộ process chứa VM bị crash.

Bài thuộc chương **Máy ảo** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Ở đây, VM được hiểu là môi trường thực thi có lớp quản lý riêng; bài không giới hạn ở một ngôn ngữ hoặc một VM cụ thể. Các ví dụ như JNI, P/Invoke, Python C API, Node-API hay WebAssembly imports chỉ minh họa những cách triển khai khác nhau.

Sau bài này, người học có thể:

- Giải thích vai trò của bridge giữa VM và OS/native code.
- Phân biệt native interface với system call và giao thức IPC.
- Hiểu đường đi của lời gọi qua stub, marshalling và ABI.
- Nhận diện rủi ro khi chuyển string, array, struct, pointer và handle.
- Quản lý ownership, lifetime, pinning và garbage collection qua ranh giới.
- Xử lý callback, thread attachment, exception và asynchronous completion.
- Hiểu ảnh hưởng của blocking, reentrancy và deadlock.
- Đánh giá bảo mật, portability, hiệu năng và rủi ro crash.

## 2. VM, native code và ranh giới thực thi

VM thường cung cấp một môi trường thực thi riêng: object model, runtime services, memory manager, scheduler hoặc execution engine. Native code là mã được thực thi trực tiếp theo ABI của nền tảng, thường thông qua CPU instruction set và thư viện hệ thống.

Khi VM gọi một hàm native, hai phía có thể khác nhau về:

- Cách biểu diễn object, string, array và boolean.
- Quy tắc truyền tham số và trả kết quả.
- Cách quản lý bộ nhớ và lifetime.
- Cơ chế exception/error.
- Thread model và đồng bộ.
- Quy tắc load module và resolve symbol.

~~~mermaid
flowchart LR
    A["VM application"]
    B["VM runtime"]
    C["Bridge / native interface"]
    D["Native library"]
    E["OS API"]
    F["Kernel / device"]
    A --> B --> C --> D
    C --> E --> F
~~~

Sơ đồ mô tả một đường đi khái quát. Tùy API, bridge có thể gọi thẳng native library, gọi API hệ điều hành, hoặc đi qua nhiều lớp wrapper. Một số lời gọi OS cuối cùng vẫn phải đi qua system call vào kernel.

## 3. Native interface không đồng nghĩa system call

Ba ranh giới thường bị nhầm:

| Cơ chế | Ranh giới | Ví dụ |
| --- | --- | --- |
| **VM/native bridge** | Từ runtime VM sang hàm native trong process hoặc binding được cung cấp. | JNI, P/Invoke, FFI, Python extension API. |
| **System call** | Từ user mode vào kernel để yêu cầu dịch vụ hệ điều hành. | Mở tệp, tạo process, gửi dữ liệu qua socket ở cấp OS. |
| **IPC/RPC** | Từ process hoặc máy này sang process/máy khác qua một kênh giao tiếp. | Pipe, socket protocol, RPC, message queue. |

Một bridge có thể gọi native library; thư viện đó có thể gọi system call. Nhưng không phải mọi lời gọi native đều là system call. Một thư viện nén dữ liệu có thể chạy hoàn toàn trong user mode mà không gọi kernel.

Tương tự, nếu VM giao tiếp với một process khác qua socket, đó là IPC/RPC; nó không phải lời gọi hàm native trong cùng process, dù wrapper ở VM có thể làm API trông giống một lời gọi thông thường.

## 4. Bridge giải quyết những việc gì?

Một lớp giao tiếp có thể đảm nhận nhiều trách nhiệm:

- **Symbol binding:** tìm hàm hoặc biến native theo tên/symbol.
- **Calling convention:** thiết lập tham số, register, stack và cách trả kết quả đúng ABI.
- **Marshalling:** chuyển dữ liệu từ biểu diễn của VM sang biểu diễn native và ngược lại.
- **Type conversion:** chuyển kiểu số, enum, string, array, struct và handle.
- **Lifetime management:** xác định ai giữ và giải phóng dữ liệu.
- **Exception/error translation:** chuyển lỗi giữa hai mô hình.
- **Thread integration:** bảo đảm thread native được phép tương tác với VM.
- **Callback trampoline:** cho phép native code gọi ngược vào VM.
- **Security mediation:** kiểm tra quyền và giới hạn các khả năng được expose.

Không phải bridge nào cũng tự động làm mọi việc. Một API cấp thấp có thể yêu cầu caller tự pin array, quản lý handle và chuyển error code; một binding cấp cao có thể tự tạo wrapper và kiểm tra kiểu.

## 5. Đường đi của một lời gọi native

Một lời gọi thường có các bước:

1. Code trong VM gọi wrapper hoặc method được khai báo native.
2. Runtime xác định binding và địa chỉ hàm native.
3. Bridge kiểm tra tham số và chuyển đổi dữ liệu cần thiết.
4. Runtime thiết lập calling convention và chuyển quyền điều khiển sang native code.
5. Native code thực hiện công việc và trả kết quả hoặc error.
6. Bridge chuyển kết quả về biểu diễn VM, cập nhật trạng thái exception nếu có.
7. VM tiếp tục thực thi.

~~~mermaid
sequenceDiagram
    participant V as VM code
    participant R as VM runtime
    participant B as Bridge
    participant N as Native function
    V->>R: Gọi binding
    R->>B: Resolve và chuẩn bị lời gọi
    B->>B: Validate / marshal arguments
    B->>N: Call theo ABI
    N-->>B: Return value / error
    B->>B: Convert result / cleanup temporary
    B-->>R: Kết quả hoặc exception
    R-->>V: Tiếp tục VM execution
~~~

Một số runtime tạo machine-code stub hoặc thunk để giảm chi phí gọi. Một số dùng interpreter hoặc dispatcher. Dù triển khai thế nào, hợp đồng ABI và lifetime vẫn phải được tuân thủ.

## 6. Các kiểu native interface phổ biến

| Interface | Môi trường thường gặp | Đặc điểm khái quát |
| --- | --- | --- |
| **JNI** | JVM-based runtime | Cho Java/native code trao đổi qua handle và API runtime. |
| **P/Invoke** | .NET runtime | Ánh xạ managed declaration sang hàm native theo ABI. |
| **Python C API / extension** | Python runtime | Extension dùng API của interpreter để thao tác object và gọi native code. |
| **Node-API** | Node.js runtime | API ổn định hơn cho native addon, giảm phụ thuộc trực tiếp vào internals của engine. |
| **FFI library** | Nhiều runtime | Mô tả kiểu và lời gọi foreign function bằng metadata hoặc wrapper. |
| **WebAssembly imports/host functions** | WebAssembly runtime | Module gọi các hàm do host cung cấp qua import boundary. |

Các interface không có cùng semantics. Ví dụ, WebAssembly có thể chạy trong sandbox với memory model và host capability riêng; JNI/P/Invoke thường gọi mã native trong cùng process và chia sẻ không gian địa chỉ với VM.

## 7. ABI là hợp đồng nhị phân của lời gọi

**Application Binary Interface (ABI)** quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân. ABI có thể bao gồm:

- Tên symbol và cách export/import.
- Calling convention.
- Cách truyền tham số và trả kết quả.
- Kích thước và alignment của kiểu dữ liệu.
- Layout struct/class được chia sẻ.
- Quy tắc stack, register và callee/caller-saved state.
- Quy tắc name mangling nếu có.
- Quy tắc exception/unwind ở mức nền tảng.

Hai phía có thể cùng dùng một tên hàm và cùng hiểu ý nghĩa nghiệp vụ nhưng vẫn không tương thích ABI. Ví dụ, một bên truyền số nguyên 64-bit còn bên kia khai báo 32-bit; hoặc hai bên dùng calling convention khác nhau.

### 7.1. Calling convention

Calling convention xác định cách một lời gọi được thực hiện: tham số nằm trong register hay stack, ai dọn stack, giá trị trả về ở đâu và register nào phải được bảo toàn. Bridge phải sử dụng đúng convention mà native function công bố.

Không nên tự đoán calling convention từ tên hàm hoặc ngôn ngữ đã viết thư viện. Dùng header, metadata binding và tài liệu ABI chính thức.

### 7.2. Symbol và version

Native library có thể export nhiều symbol với version khác nhau. Một symbol tồn tại không bảo đảm semantics hoặc cấu trúc dữ liệu vẫn tương thích. Ứng dụng cần kiểm tra phiên bản thư viện, ABI version hoặc capability trước khi gọi.

## 8. Vì sao C ABI thường được dùng làm cầu nối?

C ABI thường được dùng vì có quy tắc tương đối đơn giản và được nhiều compiler/runtime hỗ trợ. Một thư viện có thể export hàm với kiểu dữ liệu đơn giản, rồi cung cấp binding cho nhiều ngôn ngữ.

Một API dạng C thường dùng:

- Kiểu số có độ rộng xác định.
- Pointer đi kèm length/capacity.
- Opaque handle thay vì expose cấu trúc nội bộ.
- Error code thay vì exception xuyên qua runtime khác.
- Hàm create/destroy rõ ràng.

Tuy nhiên, “dùng C ABI” không tự làm API portable. Vẫn phải xác định width, alignment, encoding, ownership, calling convention, thread safety và versioning. Các kiểu như `long`, `wchar_t` hoặc layout struct có thể khác giữa nền tảng.

## 9. Marshalling và unmarshalling

**Marshalling** chuyển tham số từ biểu diễn của VM sang dạng mà native function hiểu. **Unmarshalling** chuyển kết quả hoặc dữ liệu native trở lại VM.

Ví dụ:

- Managed string thành UTF-8 byte buffer.
- Managed array thành vùng nhớ liên tục hoặc pinned array.
- Enum thành integer có width cụ thể.
- Object thành opaque handle hoặc native structure.
- Native error code thành exception/result object trong VM.

Marshalling có thể cần cấp phát bộ nhớ tạm, copy dữ liệu, chuyển encoding hoặc kiểm tra range. Chi phí này có thể lớn hơn bản thân lời gọi native đối với các hàm nhỏ.

### 9.1. Conversion không phải lúc nào cũng lossless

Nếu VM dùng integer 64-bit nhưng native API chỉ nhận 32-bit, bridge cần kiểm tra overflow. Nếu string chứa ký tự không biểu diễn được trong encoding đích, phải xác định reject, replace hay chuyển đổi theo quy tắc khác. Không nên âm thầm truncate hoặc thay đổi dữ liệu.

## 10. Truyền kiểu số, boolean và enum

Các kiểu có cùng tên ở hai môi trường chưa chắc có cùng binary representation:

- `int` có thể có width phụ thuộc ABI.
- `long` có thể là 32 hoặc 64 bit tùy data model.
- Boolean có thể là 1 byte, 4 byte hoặc quy ước integer.
- Enum có thể dùng width phụ thuộc compiler/options.
- Signedness và overflow semantics có thể khác.

Ở ranh giới ABI, nên dùng kiểu fixed-width khi hợp đồng cần kích thước ổn định, ví dụ số nguyên 32-bit hoặc 64-bit. Với boolean/enum, quy định rõ giá trị hợp lệ và cách xử lý giá trị không nhận diện.

## 11. String và encoding

VM có thể dùng string object theo UTF-16, UTF-8 hoặc biểu diễn nội bộ riêng. Native API có thể nhận `char*`, UTF-8, locale-dependent bytes hoặc wide-character string.

Bridge cần xác định:

- Encoding đầu vào và đầu ra.
- Buffer có null terminator hay không.
- Length tính theo byte, code unit hay ký tự.
- Có cho phép embedded null không.
- Ai sở hữu buffer đã chuyển đổi.
- Buffer hợp lệ trong bao lâu.

Không nên mặc định `char*` luôn là UTF-8 hoặc `wchar_t*` luôn có cùng width giữa các hệ điều hành. Nếu API yêu cầu UTF-8, hãy chuyển đổi tường minh và truyền length theo byte nếu hợp đồng quy định.

## 12. Array, struct và layout dữ liệu

Array managed có thể không liên tục hoặc có header/metadata riêng. Native code thường mong đợi pointer tới vùng dữ liệu liên tục. Bridge có thể:

- Copy array sang native buffer.
- Pin array để địa chỉ không di chuyển trong thời gian sử dụng.
- Tạo view có kiểm soát nếu runtime cho phép.
- Dùng API truy cập từng phần tử thay vì expose raw pointer.

Struct chia sẻ trực tiếp cần thống nhất layout, padding, alignment, field width và version. Không nên truyền một object managed phức tạp như thể nó là một C struct chỉ vì các field trông tương tự.

### 12.1. Pointer cộng length

Một pointer không nói lên kích thước vùng nhớ. API an toàn hơn thường truyền pointer cùng length hoặc capacity:

~~~c
int process_bytes(
    const unsigned char *data,
    size_t length,
    unsigned char *output,
    size_t output_capacity,
    size_t *output_length
);
~~~

Caller và callee cần thống nhất null/zero-length semantics, giới hạn kích thước, quyền đọc/ghi và trường hợp buffer output không đủ.

## 13. Object managed không phải native pointer thông thường

Object do VM quản lý có thể chứa metadata nội bộ, được di chuyển bởi garbage collector hoặc chỉ truy cập được qua runtime handle. Không nên lấy địa chỉ object rồi truyền thẳng cho native code như một pointer ổn định.

Bridge có thể cung cấp:

- **Managed handle:** định danh để runtime tìm lại object.
- **Global/persistent reference:** giữ object sống qua nhiều lần gọi.
- **Local reference:** chỉ hợp lệ trong phạm vi call hoặc scope được định nghĩa.
- **Pinning:** tạm ngăn object di chuyển.
- **Copy:** tạo native buffer độc lập.

Chọn cơ chế theo lifetime và hiệu năng cần thiết. Pointer thô chỉ an toàn nếu runtime và API cam kết địa chỉ ổn định trong toàn bộ thời gian native code sử dụng.

## 14. Garbage collection và pinning

Garbage collector có thể di chuyển object để compact heap. Nếu native code đang giữ raw pointer tới object đó mà GC di chuyển, pointer cũ có thể trở thành địa chỉ không hợp lệ.

Pinning giữ object ở vị trí ổn định trong một khoảng thời gian, nhưng pin quá lâu có thể làm giảm khả năng compact hoặc gây phân mảnh heap. Một lựa chọn khác là copy dữ liệu sang native-owned buffer.

~~~mermaid
flowchart TD
    A["Managed object"]
    B{"Native cần truy cập thế nào?"}
    C["Runtime handle"]
    D["Pin trong scope ngắn"]
    E["Copy sang native buffer"]
    F["Native call"]
    G["Release handle / unpin / free copy"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F --> G
    D --> F
    E --> F
~~~

Pinning không phải một cách chuyển ownership. Runtime vẫn quản lý object; pinning chỉ điều chỉnh khả năng di chuyển trong thời gian được cho phép.

## 15. Ownership và lifetime qua bridge

Hợp đồng cần xác định:

- VM hay native module cấp phát dữ liệu?
- Bên nào giải phóng?
- Dữ liệu chỉ được mượn trong thời gian gọi hay được giữ lại?
- Nếu native code lưu pointer, caller phải giữ nó sống tới khi nào?
- Khi async operation bị hủy, buffer được giải phóng ở mốc nào?
- Nếu hàm trả lỗi sau khi cấp phát một phần, ai cleanup?

Quy tắc an toàn là module cấp phát cung cấp API release tương ứng, hoặc hai phía dùng chung allocator theo hợp đồng rõ. Không được giải phóng buffer của native module bằng allocator của VM hoặc ngược lại nếu không có bảo đảm tương thích.

### 15.1. Borrowed và transferred data

Nếu VM cho native code mượn buffer, native code không được giữ pointer sau lifetime đã nêu. Nếu muốn giữ, bridge phải copy hoặc có retain/transfer protocol.

Nếu ownership được chuyển cho native module, VM phải ngừng sử dụng buffer theo đúng thời điểm transfer. API cần nói rõ transfer xảy ra khi gọi hàm, khi hàm trả success hay khi operation bất đồng bộ hoàn tất.

## 16. Opaque handle và native resource

Một native library có thể trả về handle đại diện cho socket, decoder, database connection hoặc object nội bộ. Handle không nhất thiết là địa chỉ có thể dereference; nó có thể là integer ID hoặc pointer tới cấu trúc opaque.

Ví dụ:

~~~text
handle = native_create(configuration)
native_execute(handle)
native_destroy(handle)
~~~

Module tạo handle nên cung cấp hàm destroy/release tương ứng. VM không nên tự giải phóng hoặc đọc layout bên trong. Cần quy định handle null, double-destroy, concurrent use và trạng thái sau destroy.

## 17. Callback từ native code quay lại VM

Interop không chỉ có hướng VM → native. Native library có thể cần gọi ngược vào VM khi hoàn tất công việc, phát event hoặc yêu cầu dữ liệu.

Bridge thường tạo một **callback trampoline**: native code gọi function pointer do bridge cung cấp; trampoline tìm đúng VM/runtime context, chuyển thread nếu cần, chuyển tham số rồi gọi callback managed.

Hợp đồng cần xác định:

- Callback chạy trên thread nào?
- Thread đó đã attach vào VM chưa?
- Callback có thể chạy đồng thời hoặc re-enter API không?
- Callback context sống tới khi unregister hay tới completion?
- Ai giữ callback object sống trước GC?
- Unregister có chờ callback đang chạy kết thúc không?

## 18. Native thread và VM thread attachment

Một thread do VM tạo thường đã có runtime context. Nhưng native library có thể tự tạo thread bằng API hệ điều hành rồi gọi callback vào VM. Thread này có thể cần **attach** vào VM trước khi dùng managed API.

Trong một số runtime, thread native phải:

1. Attach vào VM hoặc interpreter.
2. Lấy thread-local runtime context.
3. Tạo/giữ handle tới object managed nếu cần.
4. Gọi callback hoặc thao tác runtime theo API được phép.
5. Release local reference và detach khi kết thúc nếu hợp đồng yêu cầu.

Không phải mọi runtime đều cho phép native thread attach tự do. Một số yêu cầu callback quay về dispatcher hoặc thread đã được runtime quản lý.

### 18.1. Thread affinity

Một số API OS hoặc native library yêu cầu gọi từ thread đã tạo object hoặc từ một thread cụ thể. Bridge phải giữ thread affinity hoặc marshal công việc về đúng dispatcher. Việc attach vào VM không tự làm một thread thỏa mọi yêu cầu thread affinity của native library.

## 19. Blocking native call và scheduler của VM

Một lời gọi native có thể block lâu vì chờ disk, mạng, lock hoặc thiết bị. Nếu gọi trên thread quan trọng của VM, nó có thể làm dừng event loop, giữ worker pool hoặc làm giảm khả năng chạy task khác.

Runtime có thể cung cấp cơ chế đánh dấu thread đang ở native/blocking state, dùng dedicated thread pool hoặc API async để không chiếm worker chính. Nhưng bridge cần biết liệu native call có thể block và có thể được hủy hay không.

### 19.1. Blocking có thể ảnh hưởng garbage collection

Một số VM cần thread đi qua safepoint hoặc báo trạng thái phù hợp để GC có thể dừng/quan sát các thread. Nếu native call giữ thread ở trạng thái runtime không nhận diện hoặc giữ pointer managed không được pin/handle đúng cách, GC có thể bị trì hoãn hoặc không thể hoạt động đúng.

Dùng API transition/critical-region do runtime cung cấp. Không tự giả định thread native có thể giữ raw pointer managed trong khi VM thực hiện GC.

## 20. Exception và error qua ranh giới

VM có thể dùng exception; native library có thể dùng error code, errno, status object hoặc cơ chế exception riêng. Không nên để exception hoặc cơ chế unwind vượt ranh giới ABI nếu hai phía không có cùng runtime và ABI exception.

Một bridge có thể:

- Chuyển native error code thành exception của VM.
- Chuyển exception managed thành error object/status trước khi quay lại native.
- Lưu thông tin lỗi trong thread-local error state.
- Trả result object gồm status và payload.

### 20.1. Không bỏ qua trạng thái lỗi của native API

Một số API báo lỗi qua giá trị trả về; một số dùng out parameter hoặc thread-local error code. Bridge cần đọc trạng thái lỗi ngay theo hợp đồng, trước khi lời gọi khác làm thay đổi error state. Nếu bỏ qua, VM có thể nhận dữ liệu không hợp lệ hoặc báo lỗi sai nguyên nhân.

### 20.2. Exception không nên unwind tùy tiện qua native frame

Nếu managed callback ném exception trong khi native library đang gọi callback, bridge phải bắt và chuyển lỗi theo giao thức. Unwind qua native frame không được hỗ trợ có thể làm hỏng stack, bỏ qua cleanup hoặc gây undefined behavior.

## 21. Asynchronous native operation

Một native API có thể submit công việc rồi trả về ngay. Completion xảy ra sau đó trên thread khác hoặc event source khác. Bridge cần giữ các tham chiếu cần thiết cho tới completion:

- Input buffer.
- Callback và callback context.
- Native handle.
- VM global/persistent reference.
- Cancellation state.

Nếu VM trả về future/promise/task, bridge phải chuyển completion thành đúng một kết quả terminal và xử lý race giữa completion với cancellation.

~~~mermaid
sequenceDiagram
    participant V as VM
    participant B as Bridge
    participant N as Native async API
    V->>B: submit request
    B->>B: retain/pin/copy resources
    B->>N: start operation
    N-->>B: return operation handle
    Note over N: Work continues asynchronously
    N-->>B: completion callback
    B->>B: attach thread / convert result
    B-->>V: complete future/task
    B->>B: release retained resources
~~~

Nếu completion callback có thể đến sau khi caller đã timeout, bridge vẫn phải xử lý kết quả muộn và cleanup đúng một lần. Không được giải phóng callback context ngay sau khi gửi yêu cầu cancel nếu native API chưa bảo đảm operation đã dừng.

## 22. Reentrancy và deadlock

Native function có thể gọi callback vào VM; callback lại gọi native function khác hoặc gọi lại cùng API. Đây là **reentrancy**. Nếu bridge giữ lock nội bộ trong suốt native call, callback có thể cố lấy lại lock và deadlock.

Các nguyên tắc:

- Tránh giữ lock bridge trong khi gọi code native hoặc callback không kiểm soát.
- Định nghĩa API nào reentrant và API nào không.
- Xác định thread được phép gọi callback.
- Tránh gọi vào VM từ thread chưa attach.
- Thiết lập lock ordering giữa VM, bridge và native library.
- Xử lý callback lồng nhau và exception theo hợp đồng.

Không nên giả định lời gọi native là một đoạn đồng bộ đơn giản; nó có thể gọi lại vào VM trước khi trả về.

## 23. Load native library và resolve symbol

Trước khi gọi hàm, runtime hoặc ứng dụng thường phải load native module và resolve symbol. Các lỗi có thể xuất hiện:

- Không tìm thấy library hoặc dependency của library.
- Binary sai kiến trúc CPU hoặc định dạng.
- Symbol không được export hoặc tên bị name-mangling khác.
- Phiên bản ABI không tương thích.
- Thiếu runtime native hoặc system dependency.
- Quyền truy cập file/module không đủ.

Load thành công không có nghĩa init logic đã thành công. Tương tự, resolve được symbol không chứng minh function signature, struct layout hoặc semantics version tương thích.

### 23.1. Library search path và dependency resolution

Native loader có thể tìm library theo search path, system directory, application directory hoặc cấu hình nền tảng. Search path không rõ ràng có thể khiến chương trình load nhầm phiên bản hoặc module do người khác kiểm soát.

Với ứng dụng có yêu cầu bảo mật, nên dùng đường dẫn và chính sách load được kiểm soát, xác minh nguồn binary và hạn chế thư mục tìm kiếm không tin cậy.

## 24. Security boundary và capability

Native code thường chạy trong cùng process với VM và có quyền truy cập gần như toàn bộ quyền của process. Nếu native library bị lỗi hoặc độc hại, nó có thể đọc/ghi memory của VM, gọi OS API, mở tệp hoặc kết nối mạng theo quyền process.

Vì vậy, bridge trong cùng process thường là **compatibility boundary**, không phải security sandbox hoàn chỉnh.

Nếu cần cách ly mã không tin cậy:

- Chạy native component trong process riêng.
- Dùng IPC với protocol giới hạn.
- Chạy trong sandbox/OS container có quyền tối thiểu.
- Chỉ expose capability cần thiết.
- Kiểm tra dữ liệu và giới hạn kích thước tại boundary.
- Xác minh chữ ký/nguồn gốc thư viện khi phù hợp.

### 24.1. Validate mọi dữ liệu qua boundary

Không tin length, enum, pointer, handle ID hoặc string từ native module nếu chúng có thể bị sai hoặc bị sửa. Kiểm tra range, nullability, overflow, encoding và trạng thái handle trước khi dùng trong VM.

Một pointer native tùy ý không thể được làm an toàn chỉ bằng cách kiểm tra khác null; bridge cần biết vùng nhớ thuộc ai, kích thước bao nhiêu và còn hợp lệ hay không.

## 25. Portability giữa hệ điều hành và kiến trúc

Native interface thường phụ thuộc nền tảng:

- Windows, Linux, macOS và BSD có loader, calling convention và system API khác nhau.
- x86-64, ARM64 và kiến trúc khác có ABI, alignment và register rules riêng.
- 32-bit và 64-bit có khác biệt pointer width và data model.
- Encoding, path, handle và error code có thể khác.
- Native library có thể chỉ build cho một tập nền tảng.

Một ứng dụng đa nền tảng nên đặt native interop sau một abstraction ổn định. Phần nghiệp vụ gọi interface chung; mỗi nền tảng có binding/adapter riêng. Không nên để layout hoặc mã lỗi native rò rỉ khắp toàn bộ ứng dụng.

## 26. Hiệu năng của lời gọi qua bridge

Chi phí một lời gọi native có thể gồm:

- Dispatch qua runtime và bridge.
- Kiểm tra kiểu, quyền và trạng thái.
- Marshalling/unmarshalling.
- Copy hoặc pin buffer.
- Chuyển thread hoặc attach/detach.
- Chuyển trạng thái GC/safepoint.
- Chuyển context giữa managed và native code.

Với một hàm tính toán lớn, chi phí bridge có thể nhỏ so với công việc. Với hàng triệu lời gọi nhỏ, overhead có thể trở thành bottleneck.

### 26.1. Batching

Thay vì gọi native cho từng phần tử:

~~~text
for item in items:
    native_process_one(item)
~~~

có thể gom dữ liệu:

~~~text
native_process_batch(items, count)
~~~

Batching giảm số lần qua boundary, nhưng cần kiểm tra kích thước batch, latency, memory footprint và cách báo lỗi một phần tử. Không nên batch nếu API cần phản hồi tương tác ngay hoặc mỗi phần tử có side effect cần xác nhận riêng.

### 26.2. Copy, pin và zero-copy

Copy đơn giản hóa lifetime nhưng tốn CPU/băng thông bộ nhớ. Pin tránh copy nhưng có thể ảnh hưởng GC. Zero-copy có thể giảm overhead nhưng đòi hỏi ownership, alignment và lifetime nghiêm ngặt hơn. Không có lựa chọn luôn tốt nhất; hãy đo bằng workload thực tế.

## 27. Crash và lỗi native

Một exception được quản lý trong VM thường có thể được bắt theo runtime semantics. Nhưng segmentation fault, access violation, heap corruption hoặc lỗi native nghiêm trọng có thể làm sập toàn bộ process chứa VM.

Bridge không tự cô lập lỗi native. Việc bắt một số OS exception/fault không đồng nghĩa có thể phục hồi trạng thái process an toàn; sau heap corruption, tiếp tục chạy có thể gây hỏng dữ liệu.

Nếu native component không đáng tin hoặc cần fault isolation, dùng process boundary và IPC. Process riêng tạo ranh giới lỗi mạnh hơn lời gọi hàm trong cùng address space.

## 28. Kiểm thử native bridge

Một binding cần được kiểm thử cả kiểu dữ liệu, lifetime và tình huống bất thường:

- Giá trị biên, overflow và enum không hợp lệ.
- String rỗng, Unicode, embedded null và encoding sai.
- Buffer null, zero-length, thiếu capacity và alignment.
- Native error, exception và partial initialization.
- Callback đồng bộ, bất đồng bộ, lồng nhau và chạy đồng thời.
- Thread attach/detach và shutdown khi callback còn pending.
- GC trong lúc native operation đang giữ dữ liệu.
- Cancel/complete race và callback đến muộn.
- Load sai library version hoặc symbol thiếu.
- Stress test nhiều thread và lặp load/unload.

Address sanitizer, memory checker, leak detector, runtime verifier và native debugger có thể hỗ trợ. Nên kiểm thử trên từng OS/architecture được hỗ trợ vì ABI mismatch có thể chỉ xuất hiện trên một nền tảng.

## 29. Chẩn đoán lỗi interop

Khi lời gọi native thất bại, hãy kiểm tra theo lớp:

| Lớp | Câu hỏi |
| --- | --- |
| Load | Đúng library, kiến trúc và dependency chưa? |
| Symbol | Symbol có tồn tại và đúng version không? |
| ABI | Calling convention, width, alignment và layout có khớp không? |
| Marshalling | Encoding, length, nullability và range có đúng không? |
| Ownership | Ai cấp phát, ai release, lifetime còn hiệu lực không? |
| GC | Object có được giữ sống hoặc pin đúng cách không? |
| Thread | Thread đã attach và đúng affinity chưa? |
| Callback | Context còn sống, callback có reentrant không? |
| Error | Native error được đọc và chuyển đổi đúng không? |
| Security | Module và dữ liệu đầu vào có đáng tin, quyền có đúng không? |

### 29.1. Triệu chứng và hướng điều tra

- **Crash ngay khi gọi:** kiểm tra signature, calling convention, pointer và ABI mismatch.
- **Crash sau GC:** kiểm tra raw pointer tới managed object, pinning và handle lifetime.
- **Unicode bị lỗi:** kiểm tra encoding, terminator và length unit.
- **Heap corruption khi cleanup:** kiểm tra allocator/deallocator mismatch hoặc double-free.
- **Callback crash trên thread nền:** kiểm tra attach, thread affinity và callback context.
- **Shutdown treo:** kiểm tra callback đang chạy, lock order và operation chưa quiescent.
- **Chỉ lỗi trên 32-bit/ARM64:** kiểm tra pointer width, alignment và ABI theo kiến trúc.
- **Load nhầm thư viện:** kiểm tra search path, dependency và version resolution.
- **VM bị treo khi gọi native:** kiểm tra blocking call trên thread quan trọng hoặc deadlock reentrant.

## 30. Những nhầm lẫn thường gặp

**“Native interface chính là system call.”** Không. Bridge có thể gọi thư viện user-mode; thư viện mới có thể gọi system call.

**“Cùng tên hàm nghĩa là ABI tương thích.”** Không. Calling convention, width, alignment, layout và version có thể khác.

**“Object managed có thể truyền raw pointer cho native code.”** Không an toàn nếu GC có thể di chuyển hoặc thu hồi object; cần handle, pinning hoặc copy.

**“Pinning chuyển ownership sang native.”** Không. VM vẫn quản lý object; pinning chỉ giữ địa chỉ ổn định trong scope.

**“Lời gọi native luôn chạy trên thread an toàn cho VM.”** Không. Native thread có thể cần attach hoặc marshal callback về thread runtime.

**“Exception có thể đi xuyên mọi ABI.”** Không. Cần quy tắc chuyển error và giới hạn unwind rõ ràng.

**“Cancel async native operation nghĩa là callback không thể tới nữa.”** Không. Phải theo completion/cancellation contract và chờ quiescence khi cần.

**“Native library cùng process là sandbox.”** Không. Native code thường có quyền truy cập cùng address space và quyền process.

**“Dùng FFI là luôn nhanh hơn IPC.”** Không. Marshalling, copy, thread transition và call frequency có thể tạo overhead đáng kể; IPC còn cung cấp isolation.

**“Load library thành công nghĩa là có thể gọi mọi symbol.”** Không. Cần resolve symbol và kiểm tra ABI/version/signature.

## 31. Tình huống tự kiểm tra

**Tình huống A — Phân biệt boundary.** VM gọi một hàm trong thư viện nén dữ liệu chạy cùng process. Đây có nhất thiết là system call không? **Không.** Đó là lời gọi native qua bridge; thư viện có thể chỉ chạy ở user mode.

**Tình huống B — ABI mismatch.** VM truyền số nguyên 64-bit nhưng native function khai báo 32-bit. Rủi ro gì? **Truncation, sai tham số hoặc vi phạm ABI**, tùy calling convention và cách binding.

**Tình huống C — GC.** Native code giữ raw pointer tới managed array trong lúc VM chạy compacting GC. Cần cơ chế gì? **Handle, pinning theo scope hoặc copy sang native buffer.**

**Tình huống D — Ownership.** Native library cấp phát output buffer. VM có nên giải phóng bằng allocator riêng không? **Không.** Dùng release function hoặc allocator được library quy định.

**Tình huống E — Callback.** Native library tạo thread riêng rồi gọi callback vào VM. Cần xác minh gì? **Thread attachment, thread affinity, callback context lifetime và quy tắc đồng bộ.**

**Tình huống F — Blocking.** Một lời gọi native chờ thiết bị 20 giây trên event-loop thread. Hậu quả có thể là gì? **Event loop bị chặn và các task khác không được xử lý; cần async API hoặc thread phù hợp.**

**Tình huống G — Exception.** Callback managed ném exception khi native library đang gọi nó. Nên làm gì? **Bắt tại bridge và chuyển thành error/result theo ABI, không unwind tùy tiện qua native frame.**

**Tình huống H — Async cancellation.** Caller timeout nhưng native completion callback vẫn có thể đến. Buffer/context được release khi nào? **Sau khi native API xác nhận không còn truy cập hoặc callback đã đạt quiescence theo hợp đồng.**

**Tình huống I — Security.** Plugin native không đáng tin được load vào cùng process VM. Bridge có cách nào tự biến nó thành sandbox không? **Không.** Cần process isolation và OS sandbox/capability nếu cần ranh giới bảo mật.

**Tình huống J — Portability.** Binding chạy tốt trên x86-64 nhưng lỗi trên ARM64. Cần kiểm tra gì? **ABI, alignment, pointer width, calling convention, layout và build target.**

## 32. Ghi nhớ

VM/native bridge là lớp chuyển lời gọi và dữ liệu giữa runtime với mã native. Nó khác system call và IPC: native function có thể chạy ngay trong user mode cùng process, trong khi system call đi vào kernel và IPC đi qua ranh giới process/máy. Bridge phải tuân thủ ABI, marshalling, encoding, calling convention, ownership và error contract của cả hai phía.

Đặc biệt chú ý managed object, GC và lifetime: dùng handle, pinning có giới hạn hoặc copy thay vì giữ raw pointer không được bảo đảm. Callback và native thread cần thread attachment, context lifetime và quy tắc reentrancy; async operation cần giữ tài nguyên tới completion/quiescence. Native code cùng process có thể làm crash VM và không phải sandbox. Hãy đặt interop sau abstraction rõ ràng, kiểm tra version/architecture, đo chi phí boundary và dùng process isolation khi cần bảo vệ độ tin cậy hoặc bảo mật.
