# Tạm dừng và tiếp tục một phép tính bằng trạng thái đã lưu

Một phép tính không phải lúc nào cũng chạy liên tục từ đầu tới cuối. Chương trình có thể phải chờ dữ liệu từ mạng, nhường CPU cho công việc khác, tạm dừng để chờ người dùng xác nhận, lưu tiến độ trước khi bảo trì, hoặc khôi phục một quy trình dài sau khi process bị khởi động lại.

Để tiếp tục đúng chỗ, hệ thống cần giữ lại **trạng thái đủ để xác định công việc đã đi tới đâu và cần làm gì tiếp theo**. Trạng thái này có thể chỉ tồn tại trong bộ nhớ khi một coroutine tạm nhường quyền, hoặc được chuyển thành checkpoint bền vững để khôi phục sau nhiều giờ hay sau một lần restart.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các cơ chế tạm dừng và tiếp tục có thể được thực hiện bằng continuation, coroutine, state machine, event loop, checkpoint, workflow engine hoặc cơ chế của hệ điều hành. Cần phân biệt rõ **tạm dừng một phép tính**, **lưu trạng thái để khôi phục**, và **tạm dừng cả process** vì chúng lưu những loại trạng thái khác nhau.

## 1. Tạm dừng một phép tính có nghĩa là gì?

Một phép tính đang thực hiện có thể được mô tả bằng hai phần:

- **Trạng thái hiện tại:** dữ liệu, biến cục bộ, kết quả trung gian, vị trí thực thi, thông tin lời gọi và những tài nguyên cần thiết.
- **Phần công việc còn lại:** các thao tác cần thực hiện sau khi phép tính được tiếp tục.

Khi tạm dừng, chương trình phải giữ hoặc tái tạo được hai phần này. Khi tiếp tục, bộ thực thi khôi phục trạng thái phù hợp rồi chạy phần còn lại.

~~~mermaid
flowchart TD
    A["Bắt đầu phép tính"] --> B["Thực hiện một phần"]
    B --> C{"Có cần tạm dừng?"}
    C -->|"Không"| D["Tiếp tục thực hiện"]
    D --> E{"Đã hoàn tất?"}
    E -->|"Chưa"| D
    E -->|"Rồi"| F["Trả kết quả"]
    C -->|"Có"| G["Ghi nhận trạng thái"]
    G --> H["Chờ sự kiện / lưu checkpoint"]
    H --> I["Khôi phục trạng thái"]
    I --> D
~~~

Ví dụ, một quy trình xử lý đơn hàng gồm các bước:

1. Nhận yêu cầu.
2. Kiểm tra dữ liệu.
3. Chờ hệ thống thanh toán xác nhận.
4. Cập nhật tồn kho.
5. Gửi thông báo.
6. Trả kết quả.

Sau bước 3, chương trình có thể phải chờ một sự kiện từ dịch vụ thanh toán. Không cần giữ CPU chạy liên tục trong lúc chờ. Hệ thống chỉ cần bảo toàn trạng thái nghiệp vụ và thông tin về bước tiếp theo. Khi có xác nhận, nó tiếp tục từ bước phù hợp.

Điểm quan trọng: **tạm dừng không có nghĩa là chương trình phải lưu toàn bộ RAM**. Có thể chỉ cần lưu một số giá trị và một mã trạng thái. Mức trạng thái cần lưu phụ thuộc vào cơ chế thực thi và yêu cầu khôi phục.

## 2. Những loại trạng thái nào xác định một phép tính?

Một phép tính có thể cần nhiều lớp trạng thái:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Vị trí điều khiển** | Chỉ ra thao tác hoặc bước tiếp theo. | Program counter, instruction pointer, state ID, workflow step. |
| **Biến cục bộ và giá trị tạm** | Dữ liệu được tạo trong quá trình thực hiện. | Tổng đang tính, tham số, kết quả truy vấn. |
| **Call stack / frame** | Thông tin về các lời gọi chưa hoàn tất và nơi quay lại. | Hàm đang chờ hàm con trả kết quả. |
| **Heap / object graph** | Các đối tượng được tham chiếu bởi phép tính. | Cấu trúc cây, danh sách công việc, đối tượng yêu cầu. |
| **Trạng thái đồng bộ** | Thông tin chờ, khóa, tín hiệu hoặc quan hệ giữa task. | Task đang chờ I/O, cancellation token, dependency. |
| **Trạng thái môi trường** | Những điều kiện ảnh hưởng kết quả. | Phiên bản cấu hình, tenant, quyền, locale, feature flag. |
| **Tài nguyên bên ngoài** | Tài nguyên mà phép tính đang sử dụng. | File handle, socket, transaction, cursor, session. |
| **Kết quả và side effect đã thực hiện** | Những thay đổi đã xảy ra bên ngoài phép tính. | Đã ghi bản ghi, đã gửi yêu cầu, đã trừ tồn kho. |

Không phải tất cả đều cần được lưu theo cùng cách. Một số là dữ liệu có thể serialize; một số là tham chiếu chỉ có ý nghĩa trong process; một số là trạng thái bên ngoài phải được truy vấn lại; một số cần được hoàn tác hoặc thực hiện bù.

### 2.1. Vị trí thực thi và dữ liệu không giống nhau

Biết biến đang có giá trị nào chưa đủ để tiếp tục nếu không biết **bước tiếp theo**. Ngược lại, biết bước tiếp theo nhưng thiếu dữ liệu trung gian cũng không đủ.

Ví dụ, phép tính tổng một dãy số đã xử lý tới phần tử thứ 500 cần ít nhất:

- Vị trí phần tử tiếp theo.
- Tổng tích lũy tới hiện tại.
- Nguồn dữ liệu hoặc cách lấy phần còn lại.
- Quy tắc tính toán và phiên bản logic tương ứng.

Nếu chỉ lưu tổng mà không lưu vị trí, khi tiếp tục có thể tính lại dữ liệu cũ. Nếu chỉ lưu vị trí mà không lưu tổng, có thể phải tính lại từ đầu.

## 3. Continuation: lưu phần công việc còn lại

**Continuation** là một cách biểu diễn phần điều khiển còn lại của phép tính: nếu tiếp tục từ đây, chương trình cần thực hiện những thao tác nào và quay về đâu sau mỗi bước.

Có thể hiểu continuation như một mô tả về **“phần còn lại của chương trình tại một điểm cụ thể”**. Tùy runtime, nó có thể được biểu diễn bằng:

- Một đối tượng chứa callback và dữ liệu cần thiết.
- Một frame hoặc stack có thể tiếp tục thực thi.
- Một state machine với trạng thái và dữ liệu tương ứng.
- Một đối tượng task/future gắn với scheduler.
- Một bản ghi workflow mô tả bước tiếp theo.

Ví dụ khái niệm:

~~~text
continuation = {
    next_step: "calculate_shipping",
    order_id: "ORD-2048",
    subtotal: 125000,
    address: saved_address,
    pricing_version: 3
}

when shipping_result_arrives:
    resume(continuation, shipping_result)
~~~

Đây là dữ liệu minh họa. Một continuation thực tế không nhất thiết có cấu trúc như vậy; nó có thể chứa tham chiếu tới frame, function hoặc dữ liệu runtime.

### 3.1. Continuation khác callback thông thường ở đâu?

Callback thường chỉ là hàm được gọi khi một sự kiện xảy ra. Continuation có thể chứa **toàn bộ phần điều khiển cần tiếp tục**, bao gồm dữ liệu và quan hệ quay lại. Callback có thể được dùng để triển khai continuation, nhưng hai khái niệm không đồng nhất.

Một phép tính lồng nhiều bước có thể có nhiều điểm chờ. Nếu mỗi điểm chờ phải tự viết callback và chuyển tiếp dữ liệu thủ công, luồng điều khiển có thể khó đọc. Coroutine hoặc async runtime giúp biểu diễn phần tiếp tục theo cách có cấu trúc hơn.

## 4. Coroutine: tạm nhường quyền rồi tiếp tục

**Coroutine** là đơn vị thực thi có thể tạm dừng tại những điểm được xác định và tiếp tục sau đó. Khác với một hàm thông thường luôn chạy tới khi trả về hoặc gặp lỗi, coroutine có thể giữ trạng thái thực thi giữa các lần chạy.

Một coroutine thường có thể:

- Giữ biến cục bộ qua điểm tạm dừng.
- Tạm nhường quyền cho scheduler hoặc chờ sự kiện.
- Tiếp tục từ điểm đã dừng khi điều kiện được đáp ứng.
- Trả kết quả cuối cùng hoặc phát ra nhiều giá trị theo thiết kế.

~~~mermaid
sequenceDiagram
    participant C as Coroutine
    participant S as Scheduler
    participant N as Nguồn sự kiện / I/O

    C->>S: Chạy tới điểm chờ
    C->>C: Lưu trạng thái cần tiếp tục
    C->>S: Suspend
    S->>N: Đăng ký chờ sự kiện
    Note over C,S: Coroutine không cần chiếm CPU trong lúc chờ
    N-->>S: Sự kiện đã sẵn sàng
    S->>C: Resume
    C->>C: Tiếp tục phần tính toán
    C-->>S: Hoàn tất hoặc suspend lần nữa
~~~

Coroutine không nhất thiết tương ứng với một OS thread riêng. Nhiều coroutine có thể được điều phối trên một thread hoặc một nhóm worker. Khi coroutine chờ I/O, runtime có thể lưu trạng thái của nó rồi chạy coroutine khác.

### 4.1. Stackful và stackless coroutine

Có nhiều cách triển khai coroutine:

| Kiểu | Đặc điểm | Đánh đổi |
| --- | --- | --- |
| **Stackful** | Có stack thực thi riêng hoặc cơ chế lưu/khôi phục stack; có thể suspend từ nhiều điểm trong call stack tùy runtime. | Cần quản lý stack và context; chi phí bộ nhớ có thể cao hơn. |
| **Stackless** | Trạng thái được lưu thành cấu trúc/frame hoặc state machine; suspend tại các điểm đã được chuyển đổi hoặc khai báo. | Dễ tích hợp scheduler và quản lý nhiều task, nhưng có thể có ràng buộc về điểm suspend và cách gọi. |

Đây là phân loại khái niệm. Một runtime có thể dùng cơ chế lai hoặc tối ưu riêng. Không thể suy ra stackful/stackless chỉ từ cú pháp mà người dùng viết.

### 4.2. Coroutine khác OS thread

| Coroutine | OS thread |
| --- | --- |
| Được runtime hoặc thư viện điều phối. | Được hệ điều hành quản lý và lập lịch. |
| Có thể nhường quyền tại điểm suspend. | Có thể bị OS chuyển ngữ cảnh theo cơ chế lập lịch. |
| Nhiều coroutine có thể dùng chung một thread. | Mỗi thread có trạng thái thực thi và stack riêng theo OS. |
| Thường phù hợp với nhiều tác vụ chờ I/O hoặc tác vụ nhẹ. | Có thể chạy song song trên nhiều CPU core nếu điều kiện cho phép. |
| Việc tạm dừng thường được kiểm soát bởi runtime. | Việc chuyển ngữ cảnh có thể xảy ra ngoài điểm hợp tác của code ứng dụng. |

Một coroutine có thể được tiếp tục trên thread khác nếu runtime cho phép. Khi đó, không nên giả định thread-local state hoặc thread affinity luôn được giữ nguyên. Tài nguyên gắn với thread cần được quản lý theo hợp đồng của runtime.

## 5. Async/await và điểm tạm dừng

Nhiều runtime cung cấp cách biểu diễn bất đồng bộ sao cho luồng điều khiển trông gần giống tuần tự. Các từ khóa hoặc cấu trúc tương tự **async/await** thường đánh dấu một hàm có thể trả quyền điều khiển trong khi chờ một kết quả.

Ví dụ giả định:

~~~text
async function process_order(order):
    validated = validate(order)
    payment = await request_payment(validated)
    stock = await reserve_stock(validated, payment)
    receipt = await create_receipt(validated, stock)
    return receipt
~~~

Khi gặp await:

1. Nếu kết quả đã sẵn sàng, phép tính có thể tiếp tục ngay.
2. Nếu chưa sẵn sàng, runtime ghi nhận trạng thái cần thiết để tiếp tục.
3. Hàm tạm trả quyền điều khiển cho caller hoặc scheduler.
4. Khi thao tác bất đồng bộ hoàn tất, continuation được lên lịch.
5. Phép tính tiếp tục tại bước sau await, sử dụng kết quả hoặc chuyển lỗi.

**Await không nhất thiết tạo thread mới.** Nó thường biểu diễn một điểm có thể suspend. Việc thực hiện I/O, thread pool hoặc event loop phụ thuộc runtime và API được gọi.

### 5.1. Vì sao async không đồng nghĩa với song song?

Bất đồng bộ có nghĩa là chương trình không cần chặn luồng điều khiển hiện tại trong khi chờ một kết quả. Song song có nghĩa là nhiều thao tác thực sự được thực hiện đồng thời trên các đơn vị xử lý khác nhau.

Một event loop đơn thread có thể quản lý hàng nghìn thao tác I/O đang chờ mà tại một thời điểm chỉ thực hiện một đoạn code trên thread đó. Ngược lại, một tác vụ tính toán CPU nặng có thể cần worker thread/process để chạy song song.

## 6. State machine: lưu trạng thái nghiệp vụ thay vì stack thực thi

Một cách tiếp cận khác là biểu diễn phép tính thành **máy trạng thái (state machine)**. Thay vì lưu call stack đang chạy, chương trình lưu một trạng thái rõ ràng và chuyển sang trạng thái tiếp theo khi có sự kiện.

Ví dụ quy trình đặt hàng:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Validating
    Validating --> AwaitingPayment: dữ liệu hợp lệ
    Validating --> Rejected: dữ liệu không hợp lệ
    AwaitingPayment --> ReservingStock: thanh toán thành công
    AwaitingPayment --> PaymentFailed: thanh toán thất bại
    ReservingStock --> Completed: giữ hàng thành công
    ReservingStock --> Compensation: không giữ được hàng
    Compensation --> Failed
    Completed --> [*]
    Rejected --> [*]
    PaymentFailed --> [*]
    Failed --> [*]
~~~

Mỗi trạng thái có thể được lưu thành bản ghi:

~~~text
workflow_id: WF-9001
state: AwaitingPayment
order_id: ORD-2048
payment_reference: PAY-781
attempt: 1
version: 7
~~~

Khi nhận sự kiện thanh toán, worker tải bản ghi, kiểm tra state/version, rồi chuyển trạng thái. Cách này phù hợp với quy trình dài, cần khôi phục sau restart hoặc có thể tiếp tục trên máy khác.

State machine **không lưu nguyên call stack**. Nó lưu dữ liệu nghiệp vụ và mã trạng thái để chương trình quyết định hành động tiếp theo. Vì vậy, logic chuyển trạng thái phải được thiết kế tường minh.

### 6.1. Khi nào state machine hữu ích?

- Quy trình có nhiều bước chờ con người hoặc dịch vụ ngoài.
- Công việc có thể kéo dài từ vài phút tới vài ngày.
- Cần restart process mà vẫn tiếp tục được.
- Nhiều worker có thể xử lý các bước khác nhau.
- Cần audit lịch sử và lý do chuyển trạng thái.
- Cần retry, timeout và bù trừ side effect.

Đánh đổi là số trạng thái và nhánh chuyển có thể tăng nhanh. Cần mô hình hóa trạng thái hợp lệ, sự kiện trùng, sự kiện đến sai thứ tự và trạng thái kết thúc.

## 7. Checkpoint: lưu trạng thái để khôi phục sau này

**Checkpoint** là bản ghi trạng thái tại một thời điểm, được dùng để tiếp tục công việc sau khi tạm dừng hoặc khởi động lại. Checkpoint có thể lưu trong RAM, file, database, object storage hoặc dịch vụ quản lý workflow.

Một checkpoint có thể bao gồm:

- Định danh phép tính hoặc workflow.
- Vị trí/bước thực thi tiếp theo.
- Dữ liệu đầu vào và kết quả trung gian.
- Phiên bản logic hoặc schema.
- Các dependency cần tái kết nối.
- Thông tin về side effect đã hoàn tất.
- Metadata như thời điểm lưu, số phiên bản và checksum.

~~~mermaid
flowchart TD
    A["Thực hiện công việc"] --> B["Đi tới checkpoint boundary"]
    B --> C["Tạo snapshot trạng thái"]
    C --> D["Ghi bền vững"]
    D --> E{"Process tiếp tục hay bị dừng?"}
    E -->|"Tiếp tục"| F["Dùng trạng thái hiện tại"]
    E -->|"Restart / failure"| G["Tải checkpoint"]
    G --> H["Kiểm tra phiên bản và tính toàn vẹn"]
    H --> I["Khôi phục dependency và trạng thái"]
    I --> J["Tiếp tục công việc"]
~~~

Checkpoint chỉ hữu ích nếu dữ liệu được lưu đủ và có thể đọc lại đúng cách. Ghi một phần snapshot rồi gặp crash có thể tạo trạng thái hỏng; vì vậy thường cần ghi nguyên tử, versioning, checksum hoặc giao thức commit phù hợp.

### 7.1. In-memory suspend và durable checkpoint

| In-memory suspend | Durable checkpoint |
| --- | --- |
| Giữ trạng thái trong bộ nhớ của process/runtime. | Ghi trạng thái vào nơi lưu bền vững. |
| Có thể tiếp tục nhanh khi process còn sống. | Có thể khôi phục sau khi process hoặc máy khởi động lại. |
| Thường giữ được tham chiếu và frame nội bộ. | Cần biểu diễn trạng thái thành dữ liệu có thể lưu và nạp. |
| Mất khi process chết nếu không có cơ chế bổ sung. | Có thể tồn tại qua restart, nhưng phụ thuộc tính bền vững của storage. |
| Thích hợp cho chờ I/O và scheduling ngắn hạn. | Thích hợp cho tác vụ dài, workflow và khôi phục lỗi. |

Một coroutine đang suspend trong RAM không tự động trở thành checkpoint có thể khôi phục sau restart. Runtime phải có cơ chế serialization/restore riêng hoặc ứng dụng phải chuyển trạng thái thành dạng dữ liệu bền vững.

## 8. Lưu toàn bộ execution context hay chỉ lưu trạng thái logic?

Đây là quyết định kiến trúc quan trọng.

### 8.1. Lưu execution context

Một số hệ thống có thể snapshot trạng thái thực thi gồm stack, register, heap hoặc trạng thái máy ảo. Việc này cho phép tiếp tục gần như từ điểm đã dừng mà không phải viết state machine thủ công.

Tuy nhiên, execution context có thể chứa:

- Con trỏ tới địa chỉ bộ nhớ chỉ có ý nghĩa trong process cũ.
- Handle kernel hoặc socket không thể serialize trực tiếp.
- Stack frame phụ thuộc phiên bản binary và ABI.
- Lock đang được giữ hoặc trạng thái đồng bộ không thể khôi phục an toàn.
- Callback, function pointer hoặc mã JIT chỉ hợp lệ trong runtime cụ thể.
- Tham chiếu tới thiết bị hoặc tài nguyên đã biến mất.

Vì vậy, snapshot toàn bộ process/VM thường cần **cùng môi trường tương thích**, cơ chế restore chuyên dụng và giới hạn rõ về những tài nguyên có thể mang theo.

### 8.2. Lưu trạng thái logic

Một ứng dụng có thể lưu các giá trị nghiệp vụ, bước tiếp theo và dữ liệu cần thiết để tiếp tục. Khi khôi phục, nó tạo lại object, mở lại kết nối, truy vấn trạng thái bên ngoài và đăng ký task mới.

Cách này đòi hỏi thiết kế rõ ràng hơn, nhưng thường bền vững hơn trước thay đổi process, máy chạy, phiên bản runtime và cấu trúc bộ nhớ.

| Tiêu chí | Snapshot execution context | Lưu trạng thái logic |
| --- | --- | --- |
| Mức độ gần điểm dừng | Có thể gần như giữ nguyên frame và bộ nhớ. | Tiếp tục từ bước nghiệp vụ được định nghĩa. |
| Khả năng di chuyển máy/phiên bản | Thường bị ràng buộc chặt với runtime và môi trường. | Có thể di chuyển tốt hơn nếu schema và logic tương thích. |
| Tài nguyên OS | Cần cơ chế snapshot/restore handle đặc biệt hoặc tái lập. | Thường mở lại hoặc tái tạo tài nguyên. |
| Độ phức tạp | Snapshot engine có thể phức tạp và có giới hạn. | Cần mô hình hóa state transition và side effect. |
| Trường hợp phù hợp | VM/process checkpoint trong môi trường được kiểm soát. | Workflow, job dài hạn, tiến trình nghiệp vụ. |

## 9. Tạm dừng do chờ I/O và tạm dừng do chủ động nhường quyền

Không phải mọi điểm suspend đều có cùng nguyên nhân.

- **Chờ I/O:** phép tính cần kết quả từ file, network, database hoặc thiết bị. Runtime có thể đăng ký chờ sự kiện và tiếp tục khi dữ liệu sẵn sàng.
- **Cooperative yield:** tác vụ chủ động nhường quyền để scheduler chạy tác vụ khác.
- **Wait for synchronization:** task chờ lock, event, semaphore hoặc điều kiện.
- **Pause theo điều khiển:** ứng dụng tạm dừng một quy trình theo yêu cầu người dùng hoặc supervisor.
- **Checkpoint boundary:** ứng dụng lưu trạng thái để có thể tiếp tục sau khi process dừng.
- **OS process suspension:** hệ điều hành tạm ngừng lập lịch process/thread theo cơ chế nền tảng; đây là tầng khác với coroutine suspend.

| Nguyên nhân | CPU có cần tiếp tục chạy task đó trong lúc chờ? | Điều kiện resume |
| --- | --- | --- |
| I/O pending | Thường không. | I/O hoàn tất hoặc timeout/error. |
| Yield | Không trong lúc task đã nhường quyền. | Scheduler chọn task chạy lại. |
| Chờ event/lock | Thường không nếu wait không busy-loop. | Event được phát hoặc lock có thể lấy. |
| Pause nghiệp vụ | Không nhất thiết. | Người dùng hoặc hệ thống phát lệnh tiếp tục. |
| Durable checkpoint | Process có thể đã kết thúc. | Worker khác hoặc process mới tải checkpoint. |
| OS process suspension | Không, nếu process/thread đang bị suspend. | OS hoặc tác nhân có quyền resume. |

## 10. Process suspension khác coroutine suspension

Hệ điều hành có thể suspend một process hoặc thread. Khi đó, OS giữ trạng thái cần thiết để tiếp tục thực thi sau khi resume, chẳng hạn trạng thái CPU và bộ nhớ theo mô hình của nền tảng. Ứng dụng thường không phải tự chuyển từng biến thành state machine.

Coroutine suspension lại là hành vi do runtime điều phối tại điểm suspend. Runtime lưu frame hoặc continuation cần thiết rồi có thể chạy tác vụ khác trên cùng thread.

Checkpoint nghiệp vụ là tầng khác nữa: ứng dụng lưu dữ liệu logic có thể khôi phục sau khi process không còn tồn tại.

~~~mermaid
flowchart TD
    A["Một phép tính đang chạy"]
    A --> B["Coroutine suspend"]
    A --> C["OS suspend process/thread"]
    A --> D["Ứng dụng ghi durable checkpoint"]
    B --> B1["Runtime giữ continuation/frame"]
    C --> C1["OS giữ context theo cơ chế nền tảng"]
    D --> D1["Storage giữ trạng thái logic"]
    B1 --> B2["Resume trong runtime tương thích"]
    C1 --> C2["OS tiếp tục process/thread"]
    D1 --> D2["Process/worker mới khôi phục và tiếp tục"]
~~~

Các cách này có thể kết hợp. Ví dụ, ứng dụng dùng coroutine để chờ I/O trong một process; định kỳ ghi checkpoint logic để có thể phục hồi nếu process bị terminate.

## 11. Tạm dừng ở đâu? Safe point và tính nhất quán

Một phép tính không phải lúc nào cũng có thể dừng ở bất kỳ lệnh nào. Tạm dừng khi dữ liệu đang được cập nhật dở có thể để lại trạng thái không nhất quán.

**Safe point** là điểm mà runtime hoặc ứng dụng có thể tạm dừng, kiểm tra hoặc chuyển trạng thái mà vẫn bảo toàn các invariant cần thiết. Tùy hệ thống, safe point có thể là:

- Sau khi hoàn thành một đơn vị công việc.
- Sau khi commit transaction.
- Khi không giữ khóa quan trọng.
- Sau khi cập nhật xong cấu trúc dữ liệu.
- Tại điểm await/yield được runtime hỗ trợ.
- Sau khi lưu checkpoint và xác nhận ghi bền vững.

Ví dụ, một tác vụ chuyển tiền không nên checkpoint giữa lúc đã trừ tiền tài khoản A nhưng chưa cộng tiền tài khoản B, trừ khi có transaction hoặc giao thức phục hồi bảo đảm tính nhất quán. Điểm checkpoint nên đặt sau commit, hoặc workflow cần lưu trạng thái trung gian cùng bước bù trừ.

### 11.1. Checkpoint nhất quán với nhiều thành phần

Nếu một phép tính phụ thuộc nhiều thành phần, chỉ lưu trạng thái của một thành phần có thể không đủ. Ví dụ, ứng dụng ghi checkpoint “đã gửi yêu cầu thanh toán” nhưng chưa lưu payment reference; sau restart, nó có thể gửi lại yêu cầu và tạo thanh toán trùng.

Một số kỹ thuật:

- **Atomic commit:** lưu trạng thái và thay đổi liên quan trong cùng transaction khi hệ thống hỗ trợ.
- **Write-ahead log:** ghi ý định hoặc sự kiện trước khi áp dụng thay đổi.
- **Outbox pattern:** ghi sự kiện cần phát cùng transaction dữ liệu, rồi worker gửi sau.
- **Idempotency key:** dùng định danh để thao tác lặp không tạo side effect trùng.
- **Saga/compensation:** lưu từng bước và hành động bù khi quy trình không thể hoàn tất.

Không có checkpoint nào tự bảo đảm exactly-once cho side effect ở hệ thống bên ngoài. Cần giao thức phối hợp giữa lưu trạng thái và thực hiện tác động.

## 12. Resume: khôi phục trạng thái và tiếp tục đúng cách

Khi tiếp tục, runtime hoặc ứng dụng cần xác minh:

1. Checkpoint có đầy đủ và toàn vẹn không?
2. Phiên bản schema/trạng thái có được hỗ trợ không?
3. Logic tiếp tục có tương thích với phiên bản chương trình hiện tại không?
4. Các tài nguyên ngoài process còn tồn tại không, hay phải mở lại?
5. Quyền hiện tại có còn cho phép tiếp tục không?
6. Có sự kiện mới nào đã đến trong lúc task tạm dừng không?
7. Có một worker khác đang xử lý cùng checkpoint không?

Một quy trình khôi phục thường là:

~~~text
checkpoint = load_checkpoint(work_id)

if not verify_integrity(checkpoint):
    stop_and_report_corrupt_state()

if not is_supported_version(checkpoint.schema_version):
    migrate_or_reject(checkpoint)

context = rebuild_runtime_context(checkpoint)
resources = reopen_required_resources(context)
reconcile_external_effects(checkpoint, resources)

claim = acquire_exclusive_work_lease(work_id)
if claim succeeds:
    continue_from(checkpoint.next_step, context)
else:
    avoid_duplicate_execution()
~~~

Đây là giả mã kiến trúc. Trong thực tế, cần xử lý race giữa tải checkpoint và nhận quyền xử lý; lease có thời hạn và fencing token có thể cần thiết nếu worker cũ bị treo nhưng vẫn tiếp tục hoạt động.

### 12.1. Khôi phục tài nguyên thay vì serialize handle

File handle, socket, mutex, thread ID hoặc database connection thường không thể được lưu thành một con số rồi dùng lại sau restart. Chúng thuộc process, OS hoặc phiên kết nối cụ thể.

Thông thường, checkpoint lưu **mô tả tài nguyên** như đường dẫn, định danh bản ghi, endpoint hoặc cursor logic. Khi resume, chương trình mở lại hoặc tạo tài nguyên mới, kiểm tra trạng thái và tiếp tục.

Một cursor database có thể hết hạn; một socket có thể mất kết nối; một file có thể đã bị thay đổi. Khôi phục phải có chiến lược kiểm tra và xử lý các trường hợp này.

## 13. Versioning và tương thích checkpoint

Trạng thái được lưu hôm nay có thể được đọc bởi phiên bản chương trình ngày mai. Nếu cấu trúc dữ liệu, logic hoặc tên trạng thái thay đổi, checkpoint cũ có thể không còn tương thích.

Cần cân nhắc:

- **Schema version:** phiên bản cấu trúc dữ liệu checkpoint.
- **Workflow version:** phiên bản đồ thị bước và quy tắc chuyển trạng thái.
- **Program/runtime version:** phiên bản thực thi có thể ảnh hưởng ngữ nghĩa.
- **Migration:** chuyển checkpoint cũ sang schema mới.
- **Compatibility policy:** hỗ trợ tiếp tục, chuyển đổi hoặc từ chối checkpoint cũ.
- **Rollback policy:** nếu deploy mới phải rollback, checkpoint được tạo bởi bản mới có đọc được bởi bản cũ không?

Không nên lưu trực tiếp object graph nội bộ hoặc stack frame rồi giả định có thể đọc sau khi cập nhật runtime. Nếu cần snapshot nội bộ, thường phải khóa chặt phiên bản và môi trường restore; nếu cần bền vững qua nhiều phiên bản, nên ưu tiên schema dữ liệu có kiểm soát.

## 14. Nhiều worker cùng muốn tiếp tục một phép tính

Trong hệ thống phân tán, một checkpoint có thể được nhìn thấy bởi nhiều worker. Nếu hai worker cùng resume, cả hai có thể thực hiện side effect trùng.

Một số cơ chế điều phối:

- **Exclusive lease:** một worker giữ quyền xử lý trong một khoảng thời gian.
- **Optimistic concurrency/version check:** chỉ cập nhật nếu checkpoint vẫn ở version mà worker đã đọc.
- **Fencing token:** số thứ tự tăng dần để hệ thống phụ thuộc từ chối thao tác của worker cũ.
- **Atomic state transition:** cập nhật trạng thái và claim công việc trong một thao tác nguyên tử.
- **Idempotent operation:** thao tác có thể lặp mà không làm sai kết quả.

~~~mermaid
sequenceDiagram
    participant W1 as Worker A
    participant S as Checkpoint store
    participant W2 as Worker B

    W1->>S: Claim work version 12
    S-->>W1: Lease granted
    W2->>S: Claim work version 12
    S-->>W2: Lease denied
    W1->>S: Save next state version 13
    S-->>W1: Commit accepted
    Note over W1,W2: Worker B phải đọc trạng thái mới trước khi xử lý
~~~

Lease đơn thuần không đủ nếu worker cũ tiếp tục chạy sau khi lease hết hạn. Fencing token hoặc kiểm tra version ở nơi thực hiện side effect giúp ngăn worker cũ ghi đè trạng thái mới.

## 15. Xử lý lỗi, timeout và cancellation trong lúc suspend

Một phép tính đang suspend có thể gặp:

- I/O thất bại hoặc timeout.
- Người dùng hủy yêu cầu.
- Process bị dừng trước khi checkpoint hoàn tất.
- Checkpoint hỏng hoặc thiếu.
- Tài nguyên ngoài process đã hết hạn.
- Worker bị crash khi đang xử lý.
- Logic resume phát hiện dữ liệu đã thay đổi.
- Một event đến trùng hoặc sai thứ tự.

Cần phân biệt ba loại kết quả:

1. **Resume thành công:** tiếp tục đúng bước và hoàn tất.
2. **Resume với lỗi có thể xử lý:** tiếp tục bằng nhánh retry, fallback hoặc bù trừ.
3. **Không thể resume an toàn:** chuyển sang trạng thái failed/needs-review, lưu thông tin chẩn đoán và tránh lặp side effect mù quáng.

Cancellation cũng cần được lưu nếu công việc có thể resume sau restart. Nếu một workflow đã bị hủy, checkpoint cũ không được phép tiếp tục như bình thường khi một worker khác đọc lại nó.

## 16. Ví dụ: xử lý tệp lớn có checkpoint

Giả sử chương trình đọc một tệp lớn, xử lý từng khối rồi ghi kết quả. Nếu process bị dừng giữa chừng, không muốn xử lý lại toàn bộ.

Một checkpoint logic có thể lưu:

~~~text
job_id: JOB-500
input_identity: file-hash-abc
input_version: 4
next_chunk: 120
records_processed: 119000
running_total: 8275000
output_partition: part-03
checkpoint_version: 18
status: RUNNING
~~~

Quy trình:

1. Đọc một nhóm chunk.
2. Xử lý dữ liệu và tính tổng.
3. Ghi output theo partition hoặc transaction.
4. Sau khi output được xác nhận, ghi checkpoint cho chunk tiếp theo.
5. Nếu process dừng, worker mới tải checkpoint.
6. Kiểm tra tệp đầu vào còn cùng phiên bản/hash.
7. Kiểm tra output đã commit tới đâu.
8. Tiếp tục từ chunk tiếp theo chưa hoàn tất.

**Thứ tự ghi output và checkpoint rất quan trọng.** Nếu ghi checkpoint trước khi output bền vững, restart có thể bỏ qua dữ liệu chưa được ghi. Nếu ghi output xong nhưng checkpoint chưa cập nhật, restart có thể xử lý lại chunk và tạo kết quả trùng. Có thể dùng transaction, idempotent output key hoặc log để giải quyết.

## 17. Ví dụ: một quy trình chờ sự kiện bên ngoài

Một quy trình phê duyệt cần người dùng xác nhận:

1. Tạo yêu cầu.
2. Lưu trạng thái WAITING_FOR_APPROVAL.
3. Phát thông báo.
4. Kết thúc worker hiện tại; không giữ thread chỉ để chờ nhiều giờ.
5. Khi có sự kiện approve/reject, nhận event và claim workflow.
6. Kiểm tra event có đúng workflow/version không.
7. Chuyển trạng thái và thực hiện bước tiếp theo.
8. Lưu kết quả và lịch sử.

~~~mermaid
flowchart TD
    A["Tạo yêu cầu"] --> B["Lưu WAITING_FOR_APPROVAL"]
    B --> C["Phát thông báo"]
    C --> D["Không giữ worker để chờ"]
    D --> E["Nhận approval event"]
    E --> F{"Event hợp lệ và đúng version?"}
    F -->|"Không"| G["Bỏ qua / đưa vào xử lý lỗi"]
    F -->|"Có"| H["Claim workflow"]
    H --> I["Lưu trạng thái mới"]
    I --> J["Tiếp tục công việc"]
~~~

Đây là ví dụ **durable workflow**. Nó lưu trạng thái nghiệp vụ chứ không nhất thiết lưu call stack. Cách làm này tiết kiệm worker và cho phép quy trình tồn tại qua restart hoặc scale.

## 18. Chẩn đoán khi phép tính không tiếp tục đúng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Resume nhưng chạy lại từ đầu | Không lưu vị trí hoặc state transition không được commit. | Kiểm tra next step, version và checkpoint commit. |
| Bỏ qua một phần dữ liệu | Checkpoint được ghi trước output hoặc sai offset. | Đối chiếu input position với output đã commit. |
| Tạo side effect trùng | Retry/resume không idempotent, event được xử lý nhiều lần. | Idempotency key, event ID, transaction/outbox log. |
| Resume báo thiếu object/handle | Đã serialize tham chiếu process-local. | Kiểm tra schema checkpoint và bước rebuild resource. |
| Worker cũ và mới cùng xử lý | Lease hết hạn nhưng worker cũ vẫn chạy; thiếu fencing. | Lease history, token, version và log side effect. |
| Checkpoint không đọc được sau deploy | Schema hoặc logic workflow thay đổi. | Version, migration và compatibility policy. |
| Coroutine không được tiếp tục | Event không được dispatch, task bị hủy hoặc scheduler lỗi. | Queue, cancellation state, continuation registry. |
| Process chết khi đang suspend | Chỉ có trạng thái trong RAM, không có durable checkpoint. | Kiểm tra điểm lưu bền vững và khôi phục. |
| Resume dùng cấu hình/quyền cũ | Không xác minh môi trường hiện tại. | Config version, identity và policy lúc khôi phục. |

Một log hữu ích nên ghi work ID, state/version, suspend reason, checkpoint ID, thời điểm lưu/khôi phục, worker ID, cancellation status và kết quả side effect. Tránh ghi dữ liệu bí mật hoặc payload nhạy cảm không cần thiết vào log.

## 19. Hiệu năng và chi phí của việc lưu trạng thái

Tạm dừng và tiếp tục giúp tiết kiệm tài nguyên khi chờ, nhưng có chi phí:

- **Serialization/deserialization:** chuyển object/state thành dạng lưu và khôi phục.
- **Storage I/O:** ghi checkpoint thường xuyên có thể làm tăng latency và chi phí.
- **Memory retention:** continuation trong RAM có thể giữ nhiều object không còn cần thiết.
- **Scheduler overhead:** đăng ký, đánh thức và điều phối nhiều task nhỏ.
- **Versioning/migration:** tăng độ phức tạp khi logic thay đổi.
- **Reconciliation:** kiểm tra tài nguyên và side effect sau resume.
- **Coordination:** claim lease, lock hoặc version check giữa nhiều worker.

Tần suất checkpoint là một đánh đổi. Checkpoint quá thường xuyên tốn I/O và CPU; checkpoint quá thưa có thể mất nhiều công việc khi crash. Với tác vụ dài, có thể checkpoint theo số bản ghi, theo thời gian, sau một bước nghiệp vụ quan trọng hoặc trước khi đi vào vùng có side effect.

Nên đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Suspend/resume count | Số lần phép tính nhường quyền và tiếp tục. |
| Checkpoint duration/size | Chi phí tạo và lưu trạng thái. |
| Recovery time | Thời gian từ restart tới lúc công việc tiếp tục. |
| Replay work | Lượng công việc phải chạy lại sau sự cố. |
| Duplicate/compensation rate | Tần suất side effect trùng hoặc cần bù trừ. |
| Active continuation count | Số phép tính đang chờ trong runtime. |
| Resume failure rate | Tỷ lệ khôi phục thất bại theo nguyên nhân. |

## 20. Những nhầm lẫn cần tránh

**“Suspend là kết thúc phép tính.”** Không. Suspend giữ hoặc lưu trạng thái để có thể tiếp tục; kết thúc là trạng thái hoàn tất hoặc hủy theo hợp đồng.

**“Coroutine luôn tương ứng với một thread.”** Không. Coroutine thường là đơn vị do runtime điều phối và có thể dùng chung thread với nhiều coroutine khác.

**“Async/await tự tạo song song.”** Không. Nó biểu diễn điểm chờ và tiếp tục; song song cần cơ chế thực thi phù hợp.

**“Checkpoint là bản sao toàn bộ RAM.”** Không. Nhiều checkpoint chỉ lưu trạng thái logic; snapshot toàn bộ process/VM là cơ chế khác và có nhiều ràng buộc.

**“Serialize được object là có thể resume.”** Không. Cần cả vị trí điều khiển, dependency, tài nguyên, version và trạng thái side effect.

**“Retry nghĩa là an toàn để chạy lại.”** Không. Nếu thao tác có side effect, cần idempotency, transaction hoặc bù trừ.

**“Process suspend và coroutine suspend giống nhau.”** Không. Một bên thuộc cơ chế OS ở cấp process/thread; bên kia thuộc runtime ở cấp đơn vị tính toán.

**“Giữ thread chờ lâu tương đương lưu checkpoint.”** Không. Thread chờ vẫn chiếm tài nguyên process và không tự tạo khả năng khôi phục sau crash.

## 21. Ghi nhớ

Tạm dừng và tiếp tục một phép tính đòi hỏi hệ thống giữ lại **trạng thái điều khiển và dữ liệu cần thiết**. Continuation biểu diễn phần công việc còn lại; coroutine cho phép suspend/resume trong runtime; state machine lưu bước nghiệp vụ; checkpoint lưu trạng thái để khôi phục; OS process suspension giữ context ở tầng hệ điều hành.

Khi thiết kế, hãy xác định:

1. **Tạm dừng ở cấp nào?** Task, coroutine, process/thread hay workflow nghiệp vụ?
2. **Trạng thái nào phải giữ?** Vị trí điều khiển, dữ liệu trung gian, dependency và side effect.
3. **Trạng thái tồn tại bao lâu?** Chỉ trong RAM, qua restart hay qua nhiều phiên bản chương trình?
4. **Tài nguyên được khôi phục thế nào?** Mở lại handle/kết nối hay dùng cơ chế snapshot chuyên biệt?
5. **Làm sao tránh chạy trùng hoặc mất việc?** Transaction, idempotency, version, lease và reconciliation.
6. **Khi không thể resume thì sao?** Retry có kiểm soát, bù trừ, báo lỗi hoặc yêu cầu can thiệp.

Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình. Mấu chốt là lưu đúng trạng thái ở đúng tầng, bảo toàn tính nhất quán và xác định rõ điều kiện để phép tính được tiếp tục an toàn.
