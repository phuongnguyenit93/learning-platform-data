# Coroutine và lưu trạng thái giữa các lần tạm dừng

> **Chương:** Bất đồng bộ
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích coroutine như một đơn vị thực thi có thể tạm dừng rồi tiếp tục, cách runtime bảo toàn trạng thái qua các điểm suspension, và cách scheduler, continuation, stack/frame cùng vòng đời tác vụ phối hợp để thực hiện công việc bất đồng bộ.

## 1. Vì sao cần coroutine?

Một chương trình thường phải chờ nhiều việc: đọc dữ liệu từ mạng, chờ thiết bị, đợi timer, chờ một tác vụ khác hoặc đợi một tài nguyên sẵn sàng. Nếu một luồng thực thi bị giữ lại trong lúc chờ, nó có thể không làm được công việc khác. Nếu chương trình tự chia mọi quy trình thành callback nhỏ, luồng điều khiển lại có thể trở nên khó theo dõi.

Coroutine cung cấp một cách tổ chức khác: một đơn vị công việc có thể **tạm dừng tại điểm được phép và tiếp tục từ trạng thái đã lưu khi điều kiện sẵn sàng**. Phần mã mô tả quy trình vẫn có thể được viết theo trình tự logic, trong khi runtime chuyển quyền thực thi cho công việc khác trong thời gian chờ.

Một coroutine có thể:

- Bắt đầu chạy và thực hiện một phần công việc.
- Tạm dừng tại điểm suspension.
- Lưu thông tin cần thiết để tiếp tục.
- Nhường quyền cho scheduler hoặc caller.
- Được tiếp tục khi sự kiện, timer hoặc tác vụ phụ hoàn tất.
- Kết thúc bình thường, phát sinh lỗi hoặc bị hủy.

Coroutine là mô hình điều khiển thực thi. Nó không tự quyết định công việc chạy trên thread nào, có song song hay không, hoặc I/O được thực hiện bằng cách nào. Những điều đó phụ thuộc runtime và scheduler.

Sau bài học, bạn cần có khả năng:

1. Phân biệt coroutine với thread, task, callback và continuation.
2. Giải thích suspension, resumption và trạng thái phải được giữ qua điểm tạm dừng.
3. Phân biệt coroutine stackful và stackless ở mức mô hình.
4. Mô tả state machine, continuation và coroutine frame.
5. Hiểu vai trò của scheduler và execution carrier.
6. Phân tích cancellation, exception, context propagation và vòng đời tài nguyên.
7. Nhận diện reentrancy, race condition và lỗi khi giữ trạng thái qua suspension.

## 2. Coroutine là gì?

**Coroutine** là một đơn vị tính toán có luồng điều khiển có thể tạm dừng và tiếp tục từ một trạng thái đã lưu. Điểm tạm dừng được xác định bởi cơ chế thực thi, thường là một thao tác suspension, yield, await hoặc một giao thức tương đương.

Mô hình khái niệm:

~~~text
coroutine:
    thực hiện bước A
    tạm dừng để chờ điều kiện
    tiếp tục từ đây
    thực hiện bước B
    trả kết quả
~~~

Khi coroutine tạm dừng, runtime phải biết:

- Nó đang ở bước nào.
- Những giá trị nào cần dùng sau khi tiếp tục.
- Những tác vụ hoặc sự kiện nào cần được chờ.
- Ai chịu trách nhiệm tiếp tục nó.
- Nó còn đang hoạt động, đã hoàn tất hay đã bị hủy.

Trạng thái có thể được biểu diễn bằng stack được bảo toàn, continuation, state machine hoặc frame. Cách lưu cụ thể tùy runtime.

### 2.1. Coroutine không đồng nghĩa với một thread

Thread là đơn vị thực thi được hệ điều hành hoặc runtime lập lịch. Coroutine là đơn vị điều khiển có khả năng suspension/resumption. Nhiều coroutine có thể dùng chung một thread; một coroutine cũng có thể tiếp tục trên thread khác nếu runtime cho phép.

### 2.2. Coroutine không tự tạo song song

Một scheduler có thể chạy nhiều coroutine luân phiên trên một thread. Khi coroutine A chờ I/O, coroutine B có thể chạy. Đây là concurrency, nhưng không nhất thiết là parallelism.

Parallelism chỉ xảy ra khi nhiều thao tác thực sự được thực thi đồng thời trên nhiều execution carrier hoặc đơn vị xử lý. Coroutine có thể được dùng trong hệ thống song song, nhưng bản thân khả năng suspension không bảo đảm điều đó.

## 3. Phân biệt coroutine với thread, task và callback

| Khái niệm | Vai trò chính | Có thể tạm dừng? | Ai điều phối? |
|---|---|---|---|
| **Thread** | Execution carrier có stack và trạng thái thực thi riêng | Có thể bị block hoặc preempt | OS scheduler hoặc runtime |
| **Coroutine** | Luồng điều khiển có thể suspension/resumption | Có, tại điểm được hỗ trợ | Caller, coroutine runtime hoặc scheduler |
| **Task** | Đơn vị công việc được quản lý, thường có trạng thái hoàn tất/lỗi/hủy | Có thể chứa coroutine hoặc chờ công việc khác | Task scheduler/runtime |
| **Callback** | Hàm được gọi khi một sự kiện xảy ra | Thường không lưu luồng điều khiển của caller | Event dispatcher hoặc API gọi callback |
| **Continuation** | Đại diện cho phần tính toán còn lại sau một điểm | Là cơ chế có thể dùng để tiếp tục | Runtime hoặc caller |
| **Generator/iterator** | Tạm dừng để trả từng giá trị cho consumer | Có, thường qua yield | Consumer gọi bước tiếp theo |

Các hệ thống có thể kết hợp những khái niệm này. Ví dụ, task có thể quản lý một coroutine; coroutine có thể await một task; task có thể được scheduler chạy trên thread pool.

## 4. Suspension và resumption

**Suspension** là thời điểm coroutine tạm dừng và trả quyền điều khiển cho caller hoặc scheduler. **Resumption** là việc tiếp tục thực thi coroutine từ trạng thái đã lưu.

Một vòng đời đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running
    Running --> Suspended: Đến suspension point
    Suspended --> Ready: Điều kiện chờ hoàn tất
    Ready --> Running: Scheduler tiếp tục
    Running --> Completed: Trả kết quả
    Running --> Failed: Lỗi
    Suspended --> Cancelled: Hủy
    Ready --> Cancelled: Hủy
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Runtime thường phân biệt trạng thái đang chờ với trạng thái đã sẵn sàng:

- **Suspended/Waiting:** chưa thể tiếp tục vì sự kiện hoặc điều kiện chưa xảy ra.
- **Ready:** điều kiện đã hoàn tất, coroutine có thể được lập lịch.
- **Running:** coroutine đang chiếm quyền thực thi trên một carrier.
- **Completed/Failed/Cancelled:** coroutine đã đi đến trạng thái kết thúc.

Tên trạng thái và số trạng thái cụ thể khác nhau giữa các runtime.

### 4.1. Suspension point

Suspension point là vị trí mà luồng điều khiển có thể nhường quyền. Nó thường xuất hiện tại thao tác chờ một kết quả bất đồng bộ, yield một giá trị hoặc gọi một primitive suspension.

Không phải mọi lời gọi hàm đều là suspension point. Một hàm có thể chạy đồng bộ đến khi trả về. Chỉ những điểm được compiler/runtime hỗ trợ mới có thể bảo toàn và tiếp tục luồng điều khiển theo cơ chế coroutine.

### 4.2. Tạm dừng không có nghĩa là thread bị block

Khi coroutine suspension đúng nghĩa, thread đang chạy nó thường được giải phóng để làm công việc khác. Đây là khác biệt quan trọng với thao tác blocking, trong đó thread tiếp tục bị giữ tại lời gọi chờ.

Một API có tên await không bảo đảm luôn non-blocking. Nếu implementation bên dưới block thread, coroutine có thể vẫn làm mất lợi ích của mô hình bất đồng bộ.

## 5. Trạng thái nào phải được giữ qua suspension?

Hãy xem quy trình:

~~~text
function handle_request(request):
    user = đọc_thông_tin(request)
    profile = await tải_profile(user.id)
    result = tạo_kết_quả(user, profile)
    return result
~~~

Trong lúc tải profile, coroutine tạm dừng. Khi tiếp tục, nó vẫn cần:

- Biết phải thực hiện bước tạo kết quả.
- Giữ giá trị user vì bước sau còn dùng.
- Giữ thông tin request nếu phần tiếp theo cần.
- Biết kết quả của thao tác tải profile đã hoàn tất hay phát sinh lỗi.

Runtime không nhất thiết lưu mọi biến trong hàm. Nó chỉ cần bảo toàn các giá trị và thông tin điều khiển còn cần sau điểm suspension, theo semantics của môi trường.

### 5.1. Trạng thái thường cần lưu

| Thành phần | Vì sao cần lưu? |
|---|---|
| Vị trí tiếp tục/program counter logic | Biết chạy tiếp từ bước nào |
| Local variables còn sống | Dùng trong phần sau suspension |
| Tham số và kết quả trung gian | Cần cho các bước tiếp theo |
| Thông tin exception/unwind | Truyền lỗi đúng qua continuation |
| Context/task metadata | Deadline, cancellation, tracing hoặc identity tác vụ |
| Quan hệ với tác vụ đang chờ | Biết sự kiện nào sẽ đánh thức coroutine |
| Trạng thái cleanup | Biết tài nguyên nào cần đóng khi kết thúc/hủy |

### 5.2. Giá trị không còn dùng có thể không cần lưu

Nếu một biến chỉ được dùng trước suspension và không còn được tham chiếu sau đó, compiler có thể không đưa nó vào frame sống qua suspension. Việc xác định biến nào còn sống tương tự phân tích liveness trong compiler.

Điều này có thể giảm kích thước frame và lượng dữ liệu phải bảo toàn. Nhưng khi debug, layout thực tế có thể khác cách người viết hình dung từ mã nguồn.

## 6. Stackful và stackless coroutine

Có nhiều cách triển khai coroutine. Một phân biệt phổ biến là stackful và stackless.

### 6.1. Stackful coroutine

Stackful coroutine có stack thực thi riêng hoặc một vùng stack được bảo toàn khi coroutine suspension. Khi tiếp tục, runtime khôi phục stack và tiếp tục chuỗi lời gọi ở vị trí cũ.

Đặc điểm thường gặp:

- Có thể suspension sâu bên trong call chain nếu runtime hỗ trợ.
- Trạng thái lời gọi và local có thể được giữ trong stack.
- Việc lưu/chuyển stack có chi phí bộ nhớ và chuyển đổi.
- Runtime phải quản lý stack, guard page, kích thước và vòng đời.

~~~mermaid
flowchart TD
    C[Coroutine] --> S[Stack riêng]
    S --> F1[Frame hàm A]
    F1 --> F2[Frame hàm B]
    F2 --> F3[Frame hàm C]
    F3 --> P[Suspension point]
    P -. Lưu hoặc đổi stack .-> R[Scheduler chạy việc khác]
~~~

Stackful không nhất thiết có nghĩa một OS thread riêng cho mỗi coroutine. Stack có thể được chuyển giữa các thread nếu runtime và quy tắc dữ liệu cho phép.

### 6.2. Stackless coroutine

Stackless coroutine không giữ nguyên toàn bộ call stack theo cách stackful. Compiler hoặc runtime thường biến đổi coroutine thành state machine và lưu các giá trị cần thiết trong một frame/continuation.

Đặc điểm thường gặp:

- Suspension xảy ra tại những điểm compiler nhận diện.
- Các local sống qua suspension được chuyển vào frame.
- Trạng thái tiếp tục được biểu diễn bằng state/index.
- Có thể giảm chi phí stack riêng cho số lượng coroutine lớn.
- Các lời gọi sâu cần tham gia giao thức suspension hoặc được chuyển đổi phù hợp.

~~~mermaid
flowchart TD
    A[Coroutine frame] --> B[State = 0]
    B --> C[Thực hiện bước A]
    C --> D[Lưu local cần giữ]
    D --> E[State = 1 / Suspended]
    E --> F[Scheduler tiếp tục]
    F --> G[Đọc frame và state]
    G --> H[Thực hiện bước B]
~~~

### 6.3. So sánh khái quát

| Tiêu chí | Stackful | Stackless |
|---|---|---|
| Lưu trạng thái | Stack/frame được bảo toàn | State machine/frame/continuation |
| Điểm suspension | Có thể nằm sâu trong call chain nếu runtime hỗ trợ | Thường cần điểm được compiler/runtime nhận diện |
| Bộ nhớ | Có thể cần stack riêng cho mỗi coroutine | Frame có thể chỉ chứa state và local còn sống |
| Chuyển đổi | Có thể cần chuyển stack/context | Thường chuyển state và continuation |
| Debug | Có thể giữ hình dạng call stack gần với luồng thông thường | Stack trace có thể cần tái dựng qua nhiều frame |
| Phù hợp | Fiber, coroutine có stack hoặc môi trường cần suspension sâu | Số lượng lớn tác vụ, async state machine |

Đây là phân loại triển khai, không phải tiêu chuẩn bắt buộc. Một runtime có thể dùng mô hình lai hoặc thay đổi cách triển khai theo loại tác vụ.

## 7. Continuation: phần công việc còn lại

**Continuation** là biểu diễn của phần tính toán còn lại sau một điểm trong luồng điều khiển. Khi coroutine suspension, runtime có thể lưu continuation để biết cần tiếp tục thực hiện phần nào sau khi kết quả sẵn sàng.

Ví dụ:

~~~text
value = await operation()
use(value)
finish()
~~~

Có thể hiểu continuation sau await là:

~~~text
continuation(value):
    use(value)
    finish()
~~~

Đây là cách diễn giải khái niệm. Implementation thực tế có thể dùng callback, state machine, frame hoặc cấu trúc nội bộ khác.

### 7.1. Continuation có thể chứa gì?

- Địa chỉ hoặc định danh bước tiếp tục.
- Các local còn sống.
- Liên kết đến continuation cha hoặc tác vụ bao quanh.
- Context và thông tin cancellation.
- Nơi nhận kết quả hoặc exception.
- Trạng thái đã được resume hay chưa.

### 7.2. Continuation có thể được gọi một lần

Nhiều coroutine continuation được thiết kế theo kiểu one-shot: khi đã resume và hoàn tất, không được resume lần nữa. Nếu hai sự kiện cùng cố đánh thức một continuation, runtime phải bảo vệ trạng thái để tránh double resume.

Một số abstraction cho phép continuation nhiều lần hoặc replay, nhưng đó là semantics riêng. Không nên giả định mọi continuation đều có thể gọi lặp.

## 8. Coroutine frame và state machine

Trong triển khai stackless, compiler có thể chuyển một hàm coroutine thành một cấu trúc lưu trạng thái và một hàm điều khiển.

Ví dụ nguồn:

~~~text
async function load_and_process(id):
    item = await load(id)
    validate(item)
    result = await transform(item)
    return result
~~~

Mô hình state machine khái niệm:

~~~text
Frame:
    state
    id
    item
    result

resume(frame):
    switch frame.state:
        case 0:
            bắt đầu load(id)
            frame.state = 1
            return SUSPENDED
        case 1:
            frame.item = lấy_kết_quả_load()
            validate(frame.item)
            bắt đầu transform(frame.item)
            frame.state = 2
            return SUSPENDED
        case 2:
            frame.result = lấy_kết_quả_transform()
            return COMPLETED(frame.result)
~~~

Đây là pseudocode minh họa, không phải layout chung cho mọi compiler.

### 8.1. Vì sao cần frame?

Nếu hàm đã trả quyền cho scheduler, các local từng nằm trong stack frame của lần gọi thông thường không thể bị xem như vẫn luôn có sẵn ở cùng vị trí. Coroutine frame giữ những giá trị cần sống qua suspension và trạng thái để tiếp tục.

Frame có thể được cấp phát trên heap, vùng quản lý riêng, stack được bảo toàn hoặc nơi khác tùy implementation. Không nên mặc định mọi coroutine frame đều là heap object.

### 8.2. Frame có thể được giải phóng khi nào?

Frame thường cần tồn tại đến khi coroutine hoàn tất, bị hủy hoặc không còn continuation nào cần nó. Nếu task/callback giữ tham chiếu đến frame sau khi hoàn tất, bộ nhớ có thể bị giữ lâu hơn cần thiết. Runtime cần xóa liên kết hoặc giải phóng frame theo lifecycle.

## 9. Await và chờ một thao tác bất đồng bộ

Await là một cách biểu đạt rằng coroutine cần kết quả của một thao tác trước khi tiếp tục. Nếu thao tác đã hoàn tất, runtime có thể tiếp tục ngay. Nếu chưa, coroutine được suspension và đăng ký tiếp tục khi có completion.

~~~mermaid
flowchart TD
    A[Coroutine gọi await] --> B{Kết quả đã sẵn sàng?}
    B -->|Có| C[Lấy kết quả và tiếp tục]
    B -->|Chưa| D[Lưu state / continuation]
    D --> E[Đăng ký completion]
    E --> F[Coroutine suspended]
    F --> G[I/O hoặc tác vụ hoàn tất]
    G --> H[Đưa continuation vào ready queue]
    H --> I[Scheduler resume]
    I --> C
~~~

### 9.1. Await không nhất thiết tạo thread

Await thường chỉ đăng ký một quan hệ chờ và trả quyền cho scheduler. Một thao tác I/O có thể được hệ điều hành báo completion; một timer có thể được timer service đánh thức; một tác vụ CPU-bound có thể được worker khác thực hiện.

### 9.2. Await có thể tiếp tục đồng bộ

Nếu kết quả đã có sẵn, await có thể không suspension. Điều này ảnh hưởng đến reentrancy: phần code sau await đôi khi chạy ngay trong cùng call path, đôi khi chạy sau khi scheduler tiếp tục coroutine. Thiết kế không nên dựa vào giả định rằng await luôn nhường thread.

### 9.3. Await một thao tác blocking

Nếu hàm được await bên trong vẫn block thread cho đến khi hoàn tất, coroutine không mang lại lợi ích nhường carrier trong thời gian đó. Muốn đạt non-blocking cần API tích hợp với completion, event loop hoặc cơ chế I/O bất đồng bộ của runtime.

## 10. Scheduler và execution carrier

Coroutine cần một thành phần quyết định khi nào và ở đâu nó được tiếp tục. Thành phần đó có thể là scheduler của runtime, event loop, task executor hoặc caller trực tiếp.

Một scheduler thường quản lý:

- Ready queue chứa coroutine có thể chạy.
- Cơ chế nhận completion từ I/O, timer hoặc task phụ.
- Chính sách chọn coroutine tiếp theo.
- Execution carrier như thread, worker hoặc event loop.
- Giới hạn số tác vụ đang chạy và chính sách backpressure.

~~~mermaid
flowchart TD
    A[Sự kiện hoàn tất] --> B[Completion handler]
    B --> C[Ready queue]
    C --> D[Scheduler]
    D --> E[Chọn coroutine]
    E --> F[Execution carrier]
    F --> G[Resume coroutine]
    G --> H{Hoàn tất hay suspension tiếp?}
    H -->|Suspension| I[Đăng ký lần chờ mới]
    H -->|Hoàn tất| J[Publish kết quả]
~~~

### 10.1. Coroutine có thể đổi thread không?

Điều này phụ thuộc scheduler. Có runtime bảo đảm coroutine tiếp tục trên cùng thread; có runtime cho phép chuyển sang worker khác. Nếu có thể đổi thread, dữ liệu thread-local, thread affinity, lock gắn với thread và API chỉ được gọi trên một thread cần được xem xét.

### 10.2. Event loop và worker pool

Event loop thường xử lý sự kiện và tiếp tục coroutine trên một hoặc một số thread điều phối. Worker pool dùng các thread để chạy công việc sẵn sàng, đặc biệt là tác vụ CPU-bound hoặc blocking được cô lập.

Một runtime có thể kết hợp event loop cho I/O với worker pool cho công việc cần CPU. Coroutine không bắt buộc phải chạy theo một mô hình scheduler duy nhất.

### 10.3. Fairness và starvation

Nếu một coroutine chạy quá lâu mà không suspension hoặc nhường quyền, nó có thể chiếm carrier và làm coroutine khác chờ. Scheduler có thể dùng quota, cooperative yield hoặc preemption để tăng fairness. Nhưng nếu coroutine thực hiện vòng lặp CPU dài không có điểm nhường, một scheduler cooperative không thể tự giành lại carrier.

## 11. Coroutine và I/O bất đồng bộ

I/O bất đồng bộ thường tách việc khởi tạo thao tác khỏi thời điểm hoàn tất. Runtime gửi yêu cầu đến hệ điều hành hoặc thiết bị, giữ continuation, rồi nhận thông báo completion để đánh thức coroutine.

~~~mermaid
sequenceDiagram
    participant C as Coroutine
    participant R as Runtime
    participant OS as I/O subsystem
    C->>R: await read(buffer)
    R->>OS: submit read
    R-->>C: suspension
    Note over C: Trạng thái được giữ trong lúc chờ
    OS-->>R: completion
    R->>R: Đưa continuation vào ready queue
    R-->>C: resume với kết quả
~~~

### 11.1. Completion-based và readiness-based

Một số hệ thống báo khi thao tác đã hoàn tất (completion-based). Hệ thống khác báo khi tài nguyên sẵn sàng để đọc/ghi, sau đó runtime thực hiện thao tác tương ứng (readiness-based). Cả hai có thể hỗ trợ coroutine, nhưng cách quản lý trạng thái và xử lý retry hoặc completion khác nhau.

### 11.2. Coroutine không làm I/O tự nhanh hơn

Coroutine giúp sử dụng carrier hiệu quả hơn trong lúc chờ và tổ chức luồng điều khiển. Thời gian mạng, thiết bị hoặc máy chủ từ xa vẫn phụ thuộc tài nguyên bên ngoài. Tăng số coroutine không làm tăng vô hạn thông lượng; nó có thể tăng hàng đợi, bộ nhớ và áp lực lên dịch vụ phụ thuộc.

### 11.3. Blocking work cần được cô lập

Nếu một thư viện chỉ có API blocking, runtime có thể chạy nó trên worker pool riêng để không chặn event loop. Cần giới hạn pool và số tác vụ chờ; nếu mọi worker đều bị block, các coroutine chờ công việc đó vẫn có thể bị đình trệ.

## 12. Kết quả, exception và lỗi qua suspension

Một thao tác được await có thể hoàn tất bằng kết quả hoặc lỗi. Coroutine cần tiếp tục với đúng nhánh xử lý tương ứng.

~~~text
try:
    response = await send_request()
    xử_lý(response)
catch error:
    ghi_nhận_lỗi(error)
finally:
    cleanup()
~~~

Runtime có thể lưu thông tin exception trong continuation/frame và ném lại lỗi tại điểm tiếp tục tương ứng. Cấu trúc try/catch/finally hoặc cơ chế cleanup tương đương phải giữ semantics qua suspension.

### 12.1. Lỗi của coroutine và lỗi của task cha

Một task có thể sở hữu hoặc chờ nhiều coroutine con. Khi một coroutine con thất bại, runtime cần quy định lỗi được:

- Trả về cho caller đang await.
- Chuyển lên task cha.
- Lưu trong trạng thái task để quan sát sau.
- Gửi đến error handler hoặc supervisor.

Nếu lỗi bị bỏ qua, task có thể thất bại âm thầm hoặc tài nguyên liên quan tiếp tục bị giữ. Cần xác định ai có trách nhiệm quan sát kết quả và lỗi.

### 12.2. Finally và cleanup không đồng nghĩa luôn chạy tức thì

Cấu trúc cleanup có thể được thực thi khi coroutine đi qua đường kết thúc hoặc cancellation được xử lý. Nhưng việc dừng tiến trình, crash, force termination hoặc runtime không còn cơ hội chạy có thể làm cleanup không xảy ra. Tài nguyên quan trọng cần được quản lý bằng hợp đồng rõ ràng và cơ chế hệ thống phù hợp.

## 13. Cancellation và cooperative suspension

Cancellation là yêu cầu dừng một coroutine hoặc task đang chạy/chờ. Nhiều runtime dùng cancellation hợp tác: coroutine kiểm tra trạng thái hoặc đi qua các điểm có thể nhận cancellation rồi tự kết thúc theo quy tắc.

Một coroutine bị cancellation có thể cần:

- Ngừng chờ thao tác không còn cần thiết.
- Hủy hoặc bỏ qua completion đến muộn.
- Trả buffer, handle hoặc tài nguyên đang mượn.
- Hoàn thành cleanup.
- Truyền trạng thái cancelled đến caller hoặc task cha.

### 13.1. Cancellation không nhất thiết dừng ngay lập tức

Nếu coroutine đang chạy một đoạn CPU dài không có điểm kiểm tra cancellation, yêu cầu hủy có thể chỉ được xử lý khi nó đến điểm hợp tác tiếp theo. Không nên giả định cancellation có thể cưỡng bức dừng an toàn mọi lệnh ở giữa.

### 13.2. Cancellation và I/O đang diễn ra

Hủy coroutine không tự bảo đảm thao tác I/O bên dưới cũng đã dừng. Runtime cần quy định cancellation có hủy yêu cầu, đóng handle, đánh dấu kết quả bỏ qua hay chờ completion. Buffer được I/O sử dụng không được tái sử dụng cho đến khi hệ thống xác nhận không còn truy cập.

### 13.3. Cancellation propagation

Nếu task cha bị hủy, các task con có thể nhận cancellation theo chính sách cấu trúc. Một số tác vụ được đánh dấu detached hoặc supervisor có vòng đời riêng. Phải hiểu quan hệ cha-con để tránh task mồ côi tiếp tục chạy và giữ tài nguyên sau khi request đã kết thúc.

## 14. Context propagation và dữ liệu gắn với tác vụ

Coroutine có thể tiếp tục trên thread khác. Vì vậy, dữ liệu gắn với thread không nhất thiết đi theo coroutine. Runtime thường có cơ chế context/task-local để truyền các thông tin cần thiết theo đơn vị công việc.

Ví dụ context có thể chứa:

- Request identifier hoặc trace span.
- Deadline và cancellation token.
- Security principal hoặc tenant context.
- Locale hoặc cấu hình xử lý.
- Metadata phục vụ logging và metrics.

### 14.1. Thread-local khác task-local

Thread-local gắn dữ liệu với thread hiện tại. Nếu coroutine đổi thread sau suspension, lần tiếp tục có thể đọc thread-local khác. Task-local/coroutine context gắn dữ liệu với tác vụ và được runtime khôi phục khi resume, nếu runtime hỗ trợ.

Không nên lưu trạng thái nghiệp vụ cần theo request vào thread-local nếu scheduler có thể migrate coroutine mà không có cơ chế truyền context phù hợp.

### 14.2. Context có thể bị kế thừa hoặc sao chép

Khi tạo coroutine con, context có thể được kế thừa, chia sẻ hoặc sao chép một phần. Dữ liệu mutable được chia sẻ có thể tạo race giữa các coroutine con. Cần phân biệt context bất biến với object mutable được tham chiếu từ context.

## 15. Reentrancy và trạng thái có thể thay đổi khi coroutine tạm dừng

Khi coroutine suspension, các thành phần khác có thể chạy và thay đổi trạng thái dùng chung. Khi coroutine tiếp tục, giả định trước suspension có thể không còn đúng.

Ví dụ:

~~~text
async function update_account(account):
    old_balance = account.balance
    payment = await request_payment()
    account.balance = old_balance - payment.amount
~~~

Trong lúc chờ request_payment, một coroutine khác có thể cập nhật account.balance. Nếu code dùng old_balance đã đọc trước suspension để ghi lại, nó có thể ghi đè thay đổi mới.

### 15.1. Reentrancy

Reentrancy xảy ra khi một luồng logic được gọi lại hoặc một thao tác khác đi vào cùng đối tượng/trạng thái trước khi lần xử lý trước hoàn tất. Suspension tạo cơ hội cho reentrancy vì quyền điều khiển được nhường cho công việc khác.

### 15.2. Cách bảo vệ invariant

- Đọc lại trạng thái sau suspension nếu cần giá trị mới nhất.
- Dùng lock hoặc primitive đồng bộ phù hợp cho đoạn cập nhật ngắn.
- Dùng version number để phát hiện trạng thái đã đổi.
- Dùng compare-and-swap hoặc thao tác atomic khi hợp đồng cho phép.
- Thiết kế dữ liệu bất biến và publish snapshot mới.
- Kiểm tra cancellation hoặc trạng thái đối tượng trước khi commit kết quả.

Không nên giữ lock qua một thao tác chờ dài nếu điều đó làm block công việc khác hoặc có nguy cơ deadlock. Nếu runtime cho phép suspension khi đang giữ lock, cần hiểu rõ lock gắn với thread hay task và các quy tắc reentrancy.

## 16. Tài nguyên và lifetime qua suspension

Coroutine có thể giữ tham chiếu đến tài nguyên trong khi chờ: buffer, file, socket, transaction, lock, handle hoặc vùng nhớ tạm. Thời gian suspension có thể dài hơn dự kiến, vì vậy lifetime của tài nguyên cần được thiết kế rõ.

Một số nguyên tắc:

- Không return buffer về pool khi I/O hoặc consumer còn dùng.
- Không reset arena nếu frame/continuation còn tham chiếu dữ liệu trong vùng.
- Không giữ lock lâu qua await nếu có thể tránh.
- Đóng file/socket/transaction trong cleanup khi hoàn tất hoặc cancellation.
- Không để callback hoàn tất muộn truy cập tài nguyên đã đóng.
- Xác định ai sở hữu tài nguyên nếu coroutine được chuyển sang thread khác.

### 16.1. Cleanup theo scope

Một runtime có thể cung cấp scope guard, defer, finally, RAII hoặc resource manager để bảo đảm cleanup khi coroutine đi qua đường kết thúc. Cơ chế đó phải hỗ trợ suspension đúng cách: trạng thái cleanup cần được giữ trong frame/stack và thực thi theo thứ tự khi coroutine hoàn tất hoặc bị hủy.

### 16.2. Tài nguyên thread-affine

Một số tài nguyên chỉ được thao tác trên thread đã tạo hoặc thread được chỉ định. Nếu coroutine có thể migrate, runtime phải giữ affinity hoặc code cần marshal thao tác về đúng thread. Không thể giả định coroutine luôn tiếp tục trên thread ban đầu.

## 17. Structured concurrency và vòng đời tác vụ con

Structured concurrency là cách tổ chức tác vụ theo quan hệ phạm vi cha-con. Tác vụ con thường được tạo trong một scope, và scope chỉ hoàn tất sau khi các tác vụ con đã hoàn tất hoặc được hủy theo chính sách.

~~~mermaid
flowchart TD
    P[Task cha / scope] --> A[Coroutine con A]
    P --> B[Coroutine con B]
    P --> C[Coroutine con C]
    A --> D[Kết quả hoặc lỗi]
    B --> E[Kết quả hoặc lỗi]
    C --> F[Kết quả hoặc lỗi]
    D --> G[Scope tổng hợp kết quả]
    E --> G
    F --> G
~~~

Lợi ích thường gặp:

- Dễ xác định ai chịu trách nhiệm quan sát lỗi của task con.
- Cancellation có thể truyền theo quan hệ cha-con.
- Tránh task mồ côi tiếp tục giữ context và tài nguyên.
- Vòng đời request hoặc operation có điểm kết thúc rõ hơn.

### 17.1. Detached task

Một số runtime cho phép tạo task tách khỏi scope hiện tại. Khi đó caller không còn tự động chờ hoặc hủy task cùng scope. Detached task cần owner, error handling, cancellation policy và giới hạn tài nguyên riêng.

Không nên tách task chỉ để tránh chờ. Nếu không có thành phần chịu trách nhiệm theo dõi task, lỗi và tài nguyên có thể bị bỏ quên.

## 18. Backpressure và giới hạn số coroutine

Coroutine nhẹ hơn thread trong nhiều implementation, nhưng mỗi coroutine vẫn có trạng thái, frame, continuation, queue entry và các tài nguyên đang chờ. Tạo vô hạn coroutine không tạo ra vô hạn năng lực xử lý.

Khi tốc độ tạo công việc cao hơn tốc độ hoàn tất, ready queue và waiting queue có thể tăng. Hệ thống cần backpressure:

- Giới hạn số tác vụ đang hoạt động.
- Giới hạn số yêu cầu đang chờ I/O.
- Dùng bounded queue hoặc semaphore.
- Từ chối, trì hoãn hoặc giảm tốc độ producer.
- Đặt timeout và deadline.
- Hủy công việc không còn giá trị.

### 18.1. Waiting coroutine vẫn dùng bộ nhớ

Một coroutine đang chờ không chiếm CPU liên tục, nhưng frame của nó và dữ liệu mà frame tham chiếu có thể vẫn sống. Nếu mỗi request giữ một payload lớn qua nhiều lần await, số lượng coroutine chờ có thể làm bộ nhớ tăng mạnh.

### 18.2. Giảm trạng thái giữ qua suspension

- Chỉ giữ local thật sự cần sau điểm await.
- Không lưu toàn bộ request object nếu chỉ cần một vài trường nhỏ.
- Chuyển dữ liệu lớn sang storage có lifecycle riêng nếu phù hợp.
- Giải phóng tham chiếu sớm sau khi không còn dùng.
- Giới hạn queue và thời gian chờ.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Coroutine là một thread nhẹ. | Coroutine là luồng điều khiển có thể suspension/resumption; thread là execution carrier. |
| Mỗi coroutine luôn có stack riêng. | Stackful có thể giữ stack; stackless thường dùng frame/state machine. |
| Await luôn nhường thread. | Nếu kết quả đã sẵn sàng, await có thể tiếp tục ngay; implementation cũng có thể block nếu API nền blocking. |
| Coroutine tự tạo parallelism. | Scheduler có thể chạy chúng luân phiên trên một carrier; parallelism cần thực thi đồng thời thực sự. |
| Mọi local đều được lưu qua suspension. | Chỉ trạng thái còn sống và cần dùng sau điểm suspension cần được bảo toàn. |
| Coroutine luôn tiếp tục trên cùng thread. | Scheduler có thể migrate coroutine tùy runtime. |
| Cancellation dừng coroutine ngay lập tức. | Nhiều runtime dùng cancellation hợp tác và cần đến điểm xử lý phù hợp. |
| Hủy coroutine đồng nghĩa I/O đã dừng. | Thao tác I/O có thể vẫn đang chạy; cần completion/cancel contract. |
| Coroutine không có data race vì thường chạy một thread. | Reentrancy và chia sẻ trạng thái vẫn có thể tạo race logic; nhiều carrier còn có thể chạy song song. |
| Frame được giải phóng ngay khi await trả quyền. | Frame phải sống đến khi coroutine hoàn tất hoặc không còn continuation cần nó. |
| Thread-local luôn đi theo coroutine. | Thread-local gắn với thread; task-local/context mới có thể đi theo tác vụ. |
| Tăng số coroutine luôn tăng thông lượng. | Queue, bộ nhớ và dịch vụ phụ thuộc có giới hạn; cần backpressure. |

## 20. Tình huống thực tế: xử lý request có hai lần suspension

Một dịch vụ nhận request, tải hồ sơ người dùng, truy vấn quyền truy cập rồi tạo phản hồi.

~~~text
async function handle(request):
    user_id = request.user_id
    profile = await load_profile(user_id)
    permissions = await load_permissions(user_id)
    return build_response(profile, permissions)
~~~

Coroutine có thể suspension hai lần. Trạng thái cần bảo toàn có thể gồm user_id, vị trí tiếp tục, context request và thông tin hai thao tác đang chờ. Sau mỗi completion, scheduler đưa coroutine về ready queue để tiếp tục.

### 20.1. Các rủi ro cần xử lý

- Request có thể bị hủy trong lúc load_profile hoặc load_permissions.
- Profile có thể thay đổi trước khi permissions hoàn tất.
- Context deadline hoặc tracing phải được truyền qua cả hai lần suspension.
- Nếu hai thao tác có thể chạy song song, cần xác định cách tổng hợp kết quả và hủy thao tác còn lại khi một bên thất bại.
- Nếu response giữ tham chiếu đến buffer tạm, buffer phải sống đến khi serialization và I/O hoàn tất.

### 20.2. Tổ chức task con

Nếu profile và permissions độc lập, runtime có thể cho phép khởi chạy hai tác vụ con trong cùng một scope rồi chờ cả hai. Scope cần quy định điều gì xảy ra nếu một tác vụ thất bại hoặc request bị hủy.

~~~text
async function handle(request):
    user_id = request.user_id
    scope = task_scope()
    profile_task = scope.start(load_profile(user_id))
    permission_task = scope.start(load_permissions(user_id))
    profile = await profile_task
    permissions = await permission_task
    return build_response(profile, permissions)
~~~

Đây là pseudocode mô tả structured concurrency. API thực tế có thể dùng tên và thứ tự chờ khác; điều cần bảo đảm là scope chịu trách nhiệm kết thúc các task con và quan sát lỗi của chúng.

## 21. Bài tập vận dụng

### Bài 1 — Xác định trạng thái cần lưu

Một coroutine đọc request, tính checksum, await tải cấu hình, rồi tạo phản hồi từ request và cấu hình. Hãy xác định local nào cần sống qua suspension, local nào có thể bỏ sau khi tính xong và thông tin điều khiển nào frame cần giữ.

**Đáp án định hướng:** request hoặc phần dữ liệu của request còn được dùng phải được giữ; checksum nếu dùng sau await phải giữ; biến tạm chỉ dùng trước await có thể bỏ; frame cần vị trí tiếp tục, trạng thái chờ và context cần thiết.

### Bài 2 — Stackful hay stackless

Một runtime muốn chạy hàng trăm nghìn tác vụ chờ I/O. So sánh stackful và stackless theo bộ nhớ, chi phí chuyển đổi, điểm suspension và khả năng debug. Nêu vì sao không thể kết luận một mô hình luôn tốt hơn.

### Bài 3 — Await và blocking

Một coroutine gọi await trên hàm thư viện nhưng hàm thư viện thực hiện đọc file theo kiểu blocking. Hãy giải thích điều gì xảy ra với execution carrier và đề xuất cách cô lập hoặc thay thế thao tác đó.

### Bài 4 — Cancellation khi I/O đang dùng buffer

Một coroutine submit thao tác đọc dữ liệu vào buffer rồi bị cancellation. Hãy xác định khi nào buffer có thể được return về pool và runtime cần thông tin gì để biết I/O đã ngừng truy cập buffer.

### Bài 5 — Reentrancy

Một coroutine đọc số dư tài khoản, await gọi dịch vụ thanh toán, rồi ghi số dư mới dựa trên giá trị cũ. Trong lúc chờ, một coroutine khác cũng cập nhật tài khoản. Hãy giải thích lỗi có thể xảy ra và đề xuất cách bảo vệ invariant.

### Bài 6 — Context propagation

Một coroutine bắt đầu trên thread A và tiếp tục trên thread B. Hãy phân biệt thông tin nên lưu trong thread-local và thông tin cần đi theo task context. Nêu nguy cơ khi request identity chỉ được lưu trong thread-local.

### Bài 7 — Structured concurrency

Một request khởi chạy ba tác vụ con nhưng trả response ngay khi tác vụ đầu tiên hoàn tất. Hãy xác định chính sách cần có cho hai tác vụ còn lại: chờ, hủy, detach hay tiếp tục trong scope riêng. Ai quan sát lỗi và giải phóng tài nguyên?

### Bài 8 — Backpressure

Một dịch vụ tạo coroutine nhanh hơn tốc độ hoàn tất I/O. Hãy nêu các dấu hiệu queue và memory tăng, sau đó đề xuất giới hạn concurrency, bounded queue, timeout và chính sách từ chối/chờ phù hợp.

## 22. Checklist thiết kế coroutine và trạng thái suspension

Khi thiết kế hoặc điều tra một coroutine, hãy hỏi:

1. **Coroutine có suspension point nào?** Await, yield, I/O completion hay primitive nào có thể nhường quyền?
2. **Trạng thái nào cần giữ?** Local nào còn sống, program state nào cần để tiếp tục?
3. **Mô hình triển khai là gì?** Stackful, stackless, state machine, continuation hay mô hình lai?
4. **Frame được cấp phát và giải phóng khi nào?** Có task/callback nào giữ frame sau khi hoàn tất không?
5. **Ai tiếp tục coroutine?** Caller, event loop, scheduler hay worker pool?
6. **Coroutine có thể migrate thread không?** Có thread-local, thread affinity hoặc lock gắn với thread không?
7. **Await có thật sự non-blocking không?** API bên dưới có giữ carrier trong lúc chờ không?
8. **Completion được xử lý thế nào?** Có thể resume hai lần, completion đến muộn hoặc callback chạy sau cancellation không?
9. **Exception được truyền đi đâu?** Caller, task cha, supervisor hay error handler nào quan sát lỗi?
10. **Cancellation có hợp tác không?** I/O và task con được hủy hoặc chờ completion ra sao?
11. **Context nào phải theo task?** Request identity, deadline, tracing, security và tenant context được truyền thế nào?
12. **Trạng thái dùng chung có thể đổi trong lúc suspension không?** Có reentrancy hoặc race logic không?
13. **Tài nguyên nào được giữ qua await?** Buffer, arena, file, socket, transaction và lock có lifetime hợp lệ không?
14. **Task con có owner không?** Scope có chờ, hủy và quan sát lỗi của chúng không?
15. **Có backpressure không?** Ready/waiting queue, số coroutine và tài nguyên đang mượn có giới hạn không?
16. **Có đo lường được không?** Số coroutine đang chờ, thời gian suspension, resume latency, queue depth, cancellation và frame memory được theo dõi ra sao?

Coroutine giúp mô tả một luồng công việc có thể tạm dừng rồi tiếp tục mà không buộc thread phải chờ trong mọi tình huống. Để làm được điều đó, runtime phải bảo toàn đúng **vị trí tiếp tục, local còn sống, context và quan hệ với thao tác đang chờ**. Stackful, stackless, continuation và state machine là các cách triển khai khác nhau của yêu cầu này. Khi thiết kế coroutine, cần đồng thời xem scheduler, cancellation, exception, reentrancy, lifetime tài nguyên và backpressure để trạng thái được giữ đủ lâu nhưng không bị giữ vô hạn.
