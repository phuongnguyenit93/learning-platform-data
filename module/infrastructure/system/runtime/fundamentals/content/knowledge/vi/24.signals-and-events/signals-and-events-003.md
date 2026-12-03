# Nguồn sự kiện từ bộ định thời, I/O, tiến trình khác và môi trường

Một runtime không chỉ thực thi công việc đã được đưa vào hàng đợi. Nó còn phải nhận biết khi nào có điều gì đó xảy ra: một deadline tới hạn, socket có dữ liệu, thao tác đọc đã hoàn tất, tiến trình con kết thúc, một message IPC được gửi, thiết bị được kết nối hoặc người dùng tạo ra hành động mới.

Những điều xảy ra đó được đưa vào chương trình dưới dạng **sự kiện** (*event*) hoặc **tín hiệu** (*signal*). Nguồn phát có thể là bộ định thời, hệ thống I/O, tiến trình khác, hệ điều hành, thiết bị hoặc môi trường bên ngoài. Runtime tiếp nhận, chuẩn hóa và phân phối chúng tới thành phần chịu trách nhiệm xử lý.

Bài học thuộc chương **Tín hiệu và sự kiện** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Bài này tập trung vào nguồn phát sự kiện, cách sự kiện đi vào runtime, các khác biệt về semantics và cách xử lý khi sự kiện đến trễ, lặp, bị gộp hoặc vượt quá khả năng tiêu thụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt event, signal, notification, interrupt và completion ở mức khái niệm.
2. Nhận diện các nguồn sự kiện từ timer, I/O, process/IPC, hệ điều hành, thiết bị và người dùng.
3. Giải thích khác biệt giữa I/O readiness và I/O completion.
4. Mô tả timer one-shot, periodic timer, deadline, clock monotonic và clock wall-clock.
5. Giải thích cách tiến trình khác thông báo trạng thái hoặc trao đổi dữ liệu với runtime.
6. Phân biệt sự kiện phản ánh một lần xảy ra với sự kiện chỉ báo trạng thái hiện tại đã thay đổi.
7. Thiết kế event loop, event queue và adapter để chuẩn hóa nhiều nguồn sự kiện.
8. Xử lý ordering, timestamp, duplicate, coalescing, lost event và event storm.
9. Áp dụng backpressure, cancellation và shutdown cho nguồn sự kiện.
10. Kiểm thử các nguồn sự kiện dưới điều kiện tải, lỗi và thay đổi môi trường.

## 1. Event, signal và notification

**Event** là biểu diễn một sự việc hoặc một thay đổi mà chương trình cần phản ứng. Ví dụ: timer hết hạn, socket có thể đọc, child process đã thoát, thiết bị được tháo ra hoặc cấu hình cần reload.

**Signal** thường chỉ một cơ chế báo hiệu hoặc yêu cầu chú ý. Từ này có thể được dùng cho tín hiệu ở cấp hệ điều hành, tín hiệu giữa các thành phần hoặc thao tác đánh thức một waiter. Semantics phụ thuộc API.

**Notification** là thông báo rằng một điều kiện hoặc trạng thái có thể đã thay đổi. Notification không nhất thiết chứa toàn bộ dữ liệu hay bảo đảm điều kiện vẫn đúng lúc consumer xử lý.

### 1.1. Những khái niệm gần nhau

| Khái niệm | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| Event | Một occurrence hoặc thay đổi được biểu diễn cho chương trình. | Người dùng nhấn nút, child process thoát. |
| Signal | Cơ chế báo hiệu hoặc yêu cầu một thành phần phản ứng. | Tín hiệu yêu cầu dừng tiến trình. |
| Notification | Thông báo rằng cần kiểm tra lại trạng thái. | Socket readiness, file watcher notification. |
| Interrupt | Cơ chế phần cứng/CPU làm gián đoạn luồng thực thi hiện tại để xử lý một điều kiện. | Thiết bị báo hoàn tất I/O. |
| Completion | Kết quả của một thao tác bất đồng bộ đã được báo hoàn tất. | Đọc 4 KB thành công hoặc thao tác trả lỗi. |
| Poll result | Kết quả truy vấn trạng thái tại một thời điểm. | Kiểm tra có socket nào readable không. |

Các khái niệm này có thể liên quan trong một đường đi. Ví dụ thiết bị tạo interrupt, kernel cập nhật trạng thái I/O, runtime nhận completion notification rồi tạo event cho callback ứng dụng.

### 1.2. Event không nhất thiết là một gói dữ liệu

Một event có thể mang payload như dữ liệu nhận được, mã lỗi hoặc process ID. Nhưng cũng có event chỉ mang ý nghĩa “trạng thái có thể đã đổi”. Khi nhận notification kiểu này, consumer phải truy vấn nguồn để biết trạng thái hiện tại.

Ví dụ, file watcher có thể báo thư mục thay đổi nhưng không bảo đảm mỗi thay đổi tương ứng một notification riêng. Ứng dụng có thể cần quét lại thư mục để xác định nội dung thực tế.

### 1.3. Event source và event consumer

- **Event source:** thành phần tạo ra hoặc quan sát được sự kiện.
- **Event adapter:** chuyển sự kiện từ API nguồn thành định dạng chung của runtime.
- **Event queue/broker:** giữ hoặc phân phối sự kiện tới consumer.
- **Event dispatcher:** chọn consumer/handler cần chạy.
- **Event handler:** thực hiện logic phản ứng với sự kiện.

```mermaid
flowchart LR
    S1["Timer"] --> A["Event adapters"]
    S2["I/O subsystem"] --> A
    S3["Other process / IPC"] --> A
    S4["OS / device / user"] --> A
    A --> Q["Event queue"]
    Q --> D["Dispatcher"]
    D --> H1["Handler A"]
    D --> H2["Handler B"]
    D --> H3["Handler C"]
```

Cách tổ chức có thể đơn giản hơn: event loop trực tiếp chờ nhiều nguồn và gọi handler. Nhưng việc tách vai trò giúp hệ thống lớn dễ kiểm thử, thay nguồn và quản lý tải hơn.

## 2. Nguồn sự kiện từ bộ định thời

Timer tạo sự kiện theo thời gian. Chương trình dùng timer để thực hiện timeout, retry, heartbeat, lịch chạy định kỳ, flush buffer hoặc kích hoạt công việc sau một khoảng chờ.

### 2.1. One-shot timer

One-shot timer được thiết lập cho một thời điểm hoặc sau một khoảng thời gian. Khi tới hạn, nó phát một lần rồi kết thúc hoặc chuyển sang trạng thái đã hết hạn.

Ví dụ:
- Timeout một thao tác connect.
- Hết hạn lease.
- Đóng request nếu quá deadline.
- Thử lại một thao tác sau backoff.
- Kích hoạt cleanup sau một thời gian không hoạt động.

One-shot timer thường phù hợp với deadline của một công việc cụ thể. Cần xác định timer có thể bị hủy, reset hoặc thay thế trước khi hết hạn hay không.

### 2.2. Periodic timer

Periodic timer tạo sự kiện lặp lại theo chu kỳ, ví dụ mỗi 10 giây kiểm tra health hoặc mỗi phút flush metrics.

Có hai cách tính lịch phổ biến:
- **Fixed-rate:** các mốc dự kiến dựa trên một nhịp cố định, ví dụ T0, T0 + P, T0 + 2P.
- **Fixed-delay:** bắt đầu khoảng chờ P sau khi lần xử lý trước hoàn tất.

Hai cách có hành vi khác nhau khi handler chạy lâu. Fixed-rate có thể tạo nhiều mốc đã quá hạn; runtime có thể gộp, bỏ qua hoặc xếp hàng các tick tùy API. Fixed-delay thường tránh tích lũy tick nhưng chu kỳ thực tế kéo dài theo thời gian xử lý.

```mermaid
flowchart LR
    A["Mốc T0"] --> B["Timer tick 1"]
    B --> C["Xử lý"]
    C --> D["Timer tick 2"]
    D --> E["Xử lý"]
    E --> F["Timer tick 3"]
```

### 2.3. Monotonic clock và wall clock

Hai loại đồng hồ thường có vai trò khác nhau:

- **Monotonic clock:** dùng đo khoảng thời gian và deadline; không đi lùi do người dùng chỉnh giờ hoặc đồng bộ thời gian hệ thống.
- **Wall clock:** biểu diễn ngày/giờ lịch mà người dùng nhìn thấy; có thể thay đổi do đồng bộ NTP, chỉnh múi giờ hoặc thay đổi cấu hình.

Dùng wall clock để đo timeout có thể tạo kết quả sai nếu đồng hồ bị chỉnh. Dùng monotonic clock để lập lịch một sự kiện theo giờ lịch cụ thể cũng không đủ nếu cần tuân theo thay đổi múi giờ hoặc lịch dân sự.

### 2.4. Deadline và timeout

Deadline là thời điểm muộn nhất mà một công việc được phép tiếp tục hoặc phải hoàn tất theo policy. Timeout thường là khoảng thời gian tối đa chờ một thao tác hoặc điều kiện.

Một request tổng thể có thể có deadline 5 giây, nhưng nó gồm nhiều bước: connect, gửi request, chờ response và xử lý. Mỗi bước cần dùng phần thời gian còn lại của deadline tổng, không nên cộng thêm timeout độc lập khiến tổng thời gian vượt giới hạn.

### 2.5. Timer không bảo đảm chạy đúng thời điểm tuyệt đối

Timer thường chỉ làm công việc trở nên eligible hoặc đưa notification vào queue khi tới hạn. Handler thực sự chạy còn phụ thuộc:
- Độ phân giải timer.
- Scheduler và tải CPU.
- Event loop có đang bận không.
- Queue có backlog không.
- Hệ điều hành có trì hoãn đánh thức không.
- Runtime có gộp tick hoặc điều chỉnh độ chính xác không.

Do đó, timer đặt 1 giây không có nghĩa callback chắc chắn chạy đúng tại giây thứ nhất. Cần đo timer lateness nếu độ trễ quan trọng.

### 2.6. Missed tick, drift và coalescing

Nếu handler định kỳ chạy lâu hơn chu kỳ, có thể xảy ra:
- Nhiều tick chờ trong queue.
- Các tick bị gộp thành một notification.
- Tick quá hạn bị bỏ qua.
- Lịch chạy bị trượt dần.
- Handler chạy liên tiếp để bắt kịp lịch.

Chính sách nên phù hợp với ý nghĩa công việc. Ví dụ:
- Metrics có thể chỉ cần một lần thu thập mới nhất, không cần bù mọi tick đã lỡ.
- Mô phỏng cần xử lý từng bước thời gian, nên bỏ tick có thể làm sai kết quả.
- Heartbeat có thể bỏ qua nhịp cũ và gửi nhịp mới nhất.
- Billing hoặc deadline nghiệp vụ có thể cần lưu mốc tuyệt đối và xử lý bù có kiểm soát.

### 2.7. Timer cancellation và stale event

Khi hủy timer, event đã được đưa vào queue có thể vẫn đang chờ xử lý. Handler cần kiểm tra generation, trạng thái công việc hoặc deadline hiện tại để không thực hiện hành động đã hết hiệu lực.

Một cách thiết kế là gắn timer với token/generation:
- Mỗi lần reset timer tăng generation.
- Event mang generation tại thời điểm được tạo.
- Handler chỉ xử lý nếu generation còn trùng với trạng thái hiện tại.

## 3. Nguồn sự kiện từ I/O

I/O là nguồn sự kiện quan trọng vì nhiều thao tác cần chờ thiết bị, filesystem, socket hoặc dịch vụ từ xa.

Hai mô hình thông báo phổ biến là **readiness notification** và **completion notification**.

### 3.1. Readiness notification

Readiness báo rằng một handle có thể thực hiện thao tác mà không block theo điều kiện tại thời điểm thông báo.

Ví dụ:
- Socket có dữ liệu có thể đọc.
- Socket có khả năng nhận thêm dữ liệu gửi.
- Listener có kết nối đang chờ accept.
- Handle có thể được đọc/ghi mà không phải chờ lâu theo semantics API.

Readiness không nói rằng một message hoàn chỉnh đã sẵn sàng hoặc thao tác sẽ xử lý hết số byte yêu cầu. Ứng dụng vẫn cần xử lý partial read/write và trạng thái would-block.

### 3.2. Completion notification

Completion báo rằng một thao tác I/O đã được submit trước đó và nay có kết quả:
- Số byte đã đọc/ghi.
- EOF hoặc trạng thái kết thúc.
- Mã lỗi.
- Handle/request ID tương ứng.

Trong mô hình completion, ứng dụng thường gửi yêu cầu trước, sau đó nhận kết quả khi thao tác kết thúc. Buffer có thể phải giữ ổn định cho tới completion theo hợp đồng API.

| Tiêu chí | Readiness | Completion |
| --- | --- | --- |
| Ý nghĩa | Có thể thử thực hiện thao tác. | Thao tác đã hoàn tất và có kết quả. |
| Thời điểm submit | Thường consumer gọi I/O sau khi nhận notification. | Yêu cầu I/O được submit trước notification. |
| Kết quả byte | Chưa biết cho tới khi gọi thao tác. | Thường có trong completion result. |
| Buffer lifetime | Theo lời gọi I/O thực tế. | Có thể phải giữ tới completion. |
| Ví dụ sử dụng | Event polling trên socket. | Async read/write completion queue. |

### 3.3. Level-triggered và edge-triggered

Một số readiness API có hai kiểu báo hiệu:

- **Level-triggered:** nếu điều kiện vẫn đúng, hệ thống có thể tiếp tục báo ở các lần poll sau.
- **Edge-triggered:** thông báo chủ yếu khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng hoặc có một thay đổi tương ứng theo API.

Với edge-triggered, ứng dụng thường phải đọc/ghi cho tới khi thao tác báo would-block, nếu không có thể bỏ lỡ cơ hội nhận notification mới dù dữ liệu vẫn còn. Với level-triggered, nếu chưa xử lý hết, điều kiện vẫn đúng và có thể tiếp tục được báo.

Semantics chính xác phụ thuộc API và hệ điều hành. Không nên áp dụng quy tắc của một readiness API cho mọi hệ thống.

```mermaid
flowchart TD
    A["Socket có dữ liệu"] --> B{"Kiểu notification"}
    B -->|Level-triggered| C["Tiếp tục báo khi vẫn readable"]
    B -->|Edge-triggered| D["Báo khi trạng thái chuyển đổi"]
    C --> E["Đọc dữ liệu và kiểm tra lại"]
    D --> F["Đọc tới would-block theo hợp đồng"]
```

### 3.4. I/O completion có thể tới khác thứ tự submit

Nếu nhiều yêu cầu I/O được gửi đồng thời, chúng có thể hoàn tất theo thứ tự khác thứ tự submit. Ứng dụng cần request ID hoặc sequence number để ghép completion đúng yêu cầu và sắp xếp lại nếu thứ tự nghiệp vụ quan trọng.

Không nên giả định completion đầu tiên tương ứng với yêu cầu đầu tiên.

### 3.5. Partial completion và EOF

Một completion có thể báo chỉ chuyển được một phần dữ liệu. Consumer cần theo dõi offset và tiếp tục nếu hợp đồng cho phép. Với stream, readiness đọc không bảo đảm đủ một message; framing thuộc protocol ứng dụng.

EOF, reset, timeout, cancellation và would-block là các trạng thái khác nhau. Adapter không nên gộp chúng thành một event “không có dữ liệu” nếu consumer cần phân biệt.

### 3.6. File system watcher

File watcher hoặc directory watcher có thể báo:
- File được tạo, xóa hoặc đổi tên.
- Nội dung có thể đã thay đổi.
- Directory có sự kiện mới.
- Watch registration bị lỗi hoặc buffer notification bị tràn.

Một notification không nhất thiết tương ứng một thay đổi duy nhất. Nhiều thay đổi có thể được gộp; sự kiện có thể bị mất khi queue nội bộ tràn. Khi nhận overflow hoặc trạng thái không chắc chắn, ứng dụng nên quét lại trạng thái thực tế thay vì cố tái dựng từ notification thiếu.

## 4. Nguồn sự kiện từ tiến trình khác

Một tiến trình có thể cần thông báo cho tiến trình khác rằng dữ liệu đã sẵn sàng, một công việc hoàn tất hoặc trạng thái đã thay đổi. Những sự kiện này thường đi qua IPC (inter-process communication).

### 4.1. Pipe và named pipe

Pipe cung cấp kênh byte giữa các endpoint. Khi writer ghi dữ liệu, reader có thể nhận notification rằng pipe readable. Khi writer đóng đầu ghi, reader có thể quan sát EOF sau khi đọc hết dữ liệu còn lại.

Pipe có thể dùng để:
- Gửi lệnh điều khiển.
- Truyền output của tiến trình con.
- Kết nối pipeline tiến trình.
- Đánh thức event loop thông qua một byte/tín hiệu nhỏ.

Pipe là luồng byte, không tự bảo đảm ranh giới message nếu ứng dụng không định nghĩa framing.

### 4.2. Message queue và broker

Message queue truyền message có cấu trúc hơn pipe. Sự kiện có thể mang:
- Loại sự kiện.
- Payload.
- ID hoặc correlation ID.
- Sequence number.
- Timestamp.
- Mức ưu tiên hoặc routing key.

Queue có thể lưu message khi consumer chưa chạy, nhưng retention, delivery guarantee, ordering và duplicate handling phụ thuộc hệ thống. Không nên mặc định mọi queue đều bảo đảm exactly-once.

### 4.3. Shared memory và notification

Hai tiến trình có thể chia sẻ vùng nhớ để trao đổi dữ liệu. Tuy nhiên, việc dữ liệu được ghi vào shared memory không tự đánh thức tiến trình kia. Cần một cơ chế notification riêng như semaphore, event, futex-like primitive hoặc IPC channel phù hợp.

Quy trình thường có hai phần:
1. Producer ghi dữ liệu và công bố trạng thái theo memory-order contract.
2. Producer phát notification; consumer thức dậy, đồng bộ và kiểm tra predicate/sequence.

Notification không thay thế giao thức bảo vệ dữ liệu dùng chung.

### 4.4. Process signal và process lifecycle event

Hệ điều hành có thể cung cấp cơ chế báo hiệu giữa các tiến trình hoặc báo cho parent khi child process thay đổi trạng thái.

Ví dụ:
- Parent được báo child process đã thoát.
- Một tiến trình nhận yêu cầu terminate.
- Một tiến trình nhận tín hiệu reload hoặc dump trạng thái.
- Supervisor nhận biết process bị crash và cần restart.

Cơ chế cụ thể khác nhau giữa hệ điều hành. Tín hiệu kiểu POSIX, console control event, process handle wait và các cơ chế supervisor không có cùng semantics.

### 4.5. Tín hiệu bất đồng bộ cần handler an toàn

Một số signal ở cấp hệ điều hành có thể được giao trong ngữ cảnh bất đồng bộ với giới hạn nghiêm ngặt về thao tác được phép. Handler không nên thực hiện tùy tiện I/O phức tạp, cấp phát bộ nhớ, lấy mutex có thể bị giữ hoặc gọi logic ứng dụng lớn.

Một kiến trúc thường dùng là handler chỉ ghi nhận tín hiệu tối thiểu hoặc đánh thức một cơ chế an toàn, sau đó event loop xử lý logic chính ở ngữ cảnh bình thường. Cách bridge cụ thể phụ thuộc nền tảng, ví dụ self-pipe hoặc event descriptor trên một số hệ thống.

### 4.6. Child process exit

Khi child process kết thúc, parent cần thu nhận trạng thái thoát và giải phóng thông tin quản lý tương ứng theo API. Nếu parent không thu thập trạng thái hoặc không xử lý handle, hệ thống có thể giữ lại tài nguyên process metadata hoặc handle.

Sự kiện process exit có thể cần ghép với process ID và generation/creation identity, vì một PID có thể được tái sử dụng sau khi process cũ kết thúc.

```mermaid
sequenceDiagram
    participant P as Parent runtime
    participant C as Child process
    participant O as OS
    P->>O: Tạo child process
    O-->>P: Process handle / identity
    P->>C: Gửi công việc
    C-->>O: Process kết thúc
    O-->>P: Exit notification
    P->>O: Thu nhận exit status
    P->>P: Cleanup process handle và state
```

## 5. Nguồn sự kiện từ hệ điều hành và thiết bị

Ngoài timer, I/O và process IPC, runtime có thể nhận các event phản ánh thay đổi của môi trường thực thi.

### 5.1. User input và giao diện

Ứng dụng tương tác có thể nhận:
- Bàn phím, chuột, touch hoặc gesture.
- Thay đổi focus.
- Cửa sổ được resize, minimize hoặc đóng.
- Lệnh từ command channel.
- Accessibility event hoặc input từ thiết bị ngoại vi.

Các event này thường đi qua windowing system, input subsystem hoặc framework. Chúng có thể được gom, chuyển đổi hoặc loại bỏ theo policy, ví dụ mouse movement có thể được coalesce.

### 5.2. Device và hardware event

Thiết bị có thể tạo sự kiện:
- Thiết bị được gắn/tháo.
- DMA hoặc I/O hoàn tất.
- GPU command hoàn tất.
- Sensor có dữ liệu mới.
- Thiết bị báo lỗi hoặc mất kết nối.
- Power state thay đổi.

Hardware interrupt thường được kernel/driver xử lý trước. Runtime thường nhận một notification cấp cao hơn thay vì xử lý trực tiếp interrupt phần cứng.

### 5.3. Network và system state change

Runtime có thể nhận notification khi:
- Interface mạng lên/xuống.
- Địa chỉ IP hoặc route thay đổi.
- DNS/configuration được cập nhật.
- Proxy hoặc credential thay đổi.
- System resource gần chạm giới hạn.
- Power mode hoặc trạng thái sleep/wake thay đổi.

Notification thường là tín hiệu để refresh state. Ví dụ sau network-change event, ứng dụng có thể cần kiểm tra lại interface và route hiện hành thay vì giả định payload notification là trạng thái đầy đủ.

### 5.4. Configuration và filesystem change

Một service có thể theo dõi file cấu hình, certificate hoặc thư mục plugin. Khi nhận notification, service cần:
1. Debounce hoặc gom các thay đổi gần nhau nếu phù hợp.
2. Đọc lại nội dung hiện tại.
3. Parse và validate cấu hình mới.
4. Chuẩn bị tài nguyên mới.
5. Chuyển sang cấu hình mới một cách nhất quán.
6. Cleanup tài nguyên cũ sau khi không còn borrower.

Không nên áp dụng một nửa cấu hình nếu nhiều file liên quan phải được cập nhật cùng nhau.

### 5.5. Environment event không nhất thiết là event nghiệp vụ

Một event như “network interface changed” chỉ nói môi trường có thay đổi. Nó không tự nói request hiện tại thất bại, endpoint mới nào phải dùng hoặc kết nối cũ cần đóng ngay. Logic ứng dụng phải diễn giải event theo trạng thái và policy của nó.

## 6. Chuẩn hóa nhiều nguồn thành event runtime

Các nguồn khác nhau có định dạng, độ tin cậy và semantics khác nhau. Runtime có thể chuẩn hóa chúng thành một cấu trúc event nội bộ.

### 6.1. Các trường hữu ích

Một event envelope có thể chứa:
- **source:** timer, socket, process, filesystem, device hoặc user.
- **type:** loại sự kiện cụ thể.
- **source_id:** định danh nguồn.
- **event_id:** định danh event nếu nguồn cung cấp.
- **sequence/generation:** số thứ tự hoặc thế hệ.
- **occurred_at:** thời điểm nguồn cho biết sự kiện xảy ra.
- **received_at:** thời điểm runtime nhận event.
- **correlation_id:** liên kết với request/job/session.
- **payload:** dữ liệu đi kèm.
- **status/error:** kết quả hoặc lỗi của nguồn.

Không phải nguồn nào cũng cung cấp mọi trường. Runtime không nên tự tạo cảm giác chính xác bằng cách điền timestamp hoặc sequence không có căn cứ.

### 6.2. Occurrence time và receive time

Hai thời điểm này có thể khác nhau:
- Occurrence time là lúc sự kiện xảy ra ở nguồn, nếu nguồn đo được.
- Receive time là lúc runtime nhận hoặc enqueue event.

Độ trễ giữa hai thời điểm có thể phản ánh:
- Queue backlog.
- Scheduling delay.
- Network delay.
- Buffering ở kernel/driver.
- Clock skew giữa các máy.

Timestamp từ hai máy khác nhau có thể không so sánh chính xác nếu đồng hồ không đồng bộ. Với sự kiện phân tán, sequence number, causal token hoặc trace relationship có thể đáng tin hơn việc chỉ sắp xếp theo wall clock.

### 6.3. Event envelope và adapter

```mermaid
flowchart TB
    A["Timer API"] --> X["Timer adapter"]
    B["I/O API"] --> Y["I/O adapter"]
    C["Process / IPC"] --> Z["IPC adapter"]
    D["OS / device"] --> W["Platform adapter"]
    X --> E["Normalized event"]
    Y --> E
    Z --> E
    W --> E
    E --> Q["Queue / dispatcher"]
    Q --> H["Application handler"]
```

Adapter nên giữ được semantics quan trọng của nguồn, ví dụ readiness hay completion, signal có thể bị gộp hay không, và event có thể bị mất hay không. Chuẩn hóa không có nghĩa xóa hết khác biệt.

## 7. Event ordering và quan hệ nhân quả

Khi nhiều nguồn cùng phát event, runtime cần quyết định thứ tự dispatch. Tuy nhiên, không phải lúc nào cũng tồn tại một thứ tự toàn cục phản ánh chính xác thứ tự xảy ra ngoài môi trường.

### 7.1. Thứ tự trong cùng một nguồn

Một nguồn có thể bảo đảm thứ tự event theo queue hoặc protocol. Nhưng cần đọc hợp đồng:
- Có giữ FIFO không?
- Có nhiều producer cùng gửi không?
- Event có thể được gộp không?
- Có sequence number không?
- Khi overflow, event nào bị bỏ?

### 7.2. Thứ tự giữa các nguồn

Timer event, socket completion và process exit có thể tới runtime gần như cùng lúc. Runtime có thể dispatch theo thứ tự queue, mức ưu tiên hoặc thứ tự poll. Thứ tự dispatch không nhất thiết là thứ tự xảy ra thực tế.

Nếu logic phụ thuộc quan hệ nhân quả, hãy biểu diễn dependency rõ:
- Request ID hoặc correlation ID.
- Sequence/version number.
- State machine có transition hợp lệ.
- Explicit dependency giữa các task.
- Timestamp chỉ dùng trong phạm vi clock đáng tin cậy.

### 7.3. Event stale

Một event có thể tới sau khi đối tượng mà nó liên quan đã kết thúc hoặc được thay thế. Ví dụ:
- Timer cũ hết hạn sau khi request đã hoàn tất.
- Completion tới sau khi caller đã hủy thao tác.
- Process exit event tới sau khi supervisor đã tạo process mới với PID tái sử dụng.
- Filesystem notification tới sau khi file đã bị đổi tên lần nữa.

Dùng generation, request ID hoặc lifecycle state để xác định event còn hợp lệ không. Không chỉ dựa vào tên hoặc số handle có thể được tái sử dụng.

## 8. Duplicate, coalescing và lost event

Không phải mọi nguồn đều cung cấp một event duy nhất cho mỗi thay đổi.

### 8.1. Duplicate event

Event có thể được gửi lặp do retry, delivery semantics, reconnect hoặc adapter xử lý lại. Consumer cần xác định:
- Event có idempotent không?
- Có event ID hoặc sequence number không?
- Có thể deduplicate trong khoảng thời gian nào?
- Nếu xử lý lặp, side effect có bị lặp không?

Với event tạo side effect, idempotency key hoặc trạng thái đã xử lý có thể cần thiết.

### 8.2. Coalesced event

Nhiều thay đổi có thể được gộp thành một notification. Ví dụ nhiều thay đổi file liên tiếp chỉ tạo một event “directory changed”; nhiều timer tick bị gộp thành một wakeup; mouse movement được gom thành vị trí mới nhất.

Coalescing phù hợp khi consumer chỉ cần trạng thái mới nhất. Nó không phù hợp nếu mỗi occurrence đều mang ý nghĩa cần được xử lý, ví dụ mỗi giao dịch hoặc mỗi bước mô phỏng.

### 8.3. Lost event và overflow

Event có thể bị mất do:
- Queue hữu hạn bị tràn.
- Buffer notification của OS overflow.
- Consumer bị dừng hoặc mất kết nối.
- Tiến trình nguồn crash trước khi gửi.
- Event chỉ là notification không lưu trạng thái.
- Hệ thống không bảo đảm delivery.

Khi event loss có thể xảy ra, cần cơ chế reconcile:
- Quét lại trạng thái nguồn.
- Đọc sequence number và phát hiện khoảng trống.
- Resubscribe rồi lấy snapshot.
- Dùng durable log/queue nếu mọi occurrence cần được giữ.
- Có checkpoint để tiếp tục sau restart.

### 8.4. Event là thông báo hay nguồn sự thật?

Trong nhiều hệ thống, event chỉ là lời nhắc “hãy kiểm tra lại”. Nguồn sự thật vẫn là socket, filesystem, database, process handle hoặc trạng thái thiết bị.

Nếu event bị gộp hoặc mất mà state hiện tại vẫn truy vấn được, consumer có thể phục hồi bằng rescan. Nếu mỗi event là một giao dịch độc lập, cần queue/log có retention và delivery guarantee phù hợp.

## 9. Event loop và dispatch

Event loop là một mô hình runtime chờ sự kiện từ nhiều nguồn, sau đó dispatch handler tương ứng.

### 9.1. Vòng lặp khái niệm

```text
while runtime_is_active:
    ready_sources = wait_for_events()
    for event in ready_sources:
        enqueue_or_dispatch(event)
    process_runnable_tasks()
```

Event loop có thể dùng readiness polling, completion queue, timer heap, message queue hoặc kết hợp nhiều cơ chế. Một runtime lớn có thể có nhiều loop hoặc nhiều worker xử lý event song song.

### 9.2. Không xử lý handler quá lâu

Nếu event loop có một thread dispatch chính, handler chạy quá lâu sẽ làm:
- Timer event bị trễ.
- Socket readiness không được xử lý.
- Completion queue tăng.
- UI hoặc service không phản hồi.
- Cancellation và shutdown bị trì hoãn.

Công việc CPU dài có thể cần chia chunk hoặc chuyển sang worker pool. Handler nên xử lý event nhanh, cập nhật state rồi giao phần công việc nặng cho thành phần phù hợp.

### 9.3. Event dispatch không đồng nghĩa xử lý tuần tự toàn hệ thống

Một event loop đơn luồng có thể dispatch callback tuần tự trên thread đó. Nhưng các worker, process khác, thiết bị và dịch vụ bên ngoài vẫn hoạt động đồng thời. Event handler có thể nhận kết quả đã lỗi thời hoặc phải đồng bộ với trạng thái được cập nhật ở nơi khác.

### 9.4. Event priority

Một số runtime phân loại event theo ưu tiên:
- Shutdown/cancellation.
- I/O completion.
- Deadline quan trọng.
- User input.
- Background maintenance.

Ưu tiên giúp phản ứng với event quan trọng nhưng có thể gây starvation cho nhóm thấp hơn. Cần quota, fairness hoặc aging nếu nhiều nhóm cùng chia sẻ dispatcher.

## 10. Event storm và backpressure

**Event storm** xảy ra khi event đến nhanh hơn tốc độ consumer xử lý. Queue tăng, latency tăng và hệ thống có thể cạn bộ nhớ.

Nguyên nhân:
- Một thiết bị phát quá nhiều notification.
- Timer chạy nhanh hơn handler.
- Nhiều client cùng reconnect.
- Filesystem thay đổi liên tục.
- Một lỗi tạo vòng retry và event lặp.
- Event loop bị block trong khi nguồn tiếp tục enqueue.

### 10.1. Biện pháp kiểm soát

- Giới hạn kích thước event queue.
- Áp dụng backpressure hoặc flow control tới producer nếu có thể.
- Coalesce event chỉ khi semantics cho phép.
- Debounce event thay đổi liên tục.
- Batch nhiều event cùng loại.
- Đặt quota xử lý cho mỗi source.
- Loại bỏ event stale theo generation.
- Tách event quan trọng khỏi event telemetry có thể mất.
- Ghi nhận overflow và kích hoạt rescan/recovery.

### 10.2. Debounce và throttle

- **Debounce:** chờ một khoảng yên lặng sau event cuối rồi mới xử lý, phù hợp với nhiều thay đổi gần nhau như file save liên tục.
- **Throttle:** giới hạn tần suất xử lý, ví dụ tối đa một lần mỗi khoảng thời gian.

Hai kỹ thuật này làm giảm tải nhưng có thể trì hoãn hoặc bỏ qua intermediate state. Chỉ dùng khi consumer cần trạng thái mới nhất hoặc semantics cho phép gộp.

### 10.3. Bounded queue và policy đầy

Khi queue đầy, runtime cần policy rõ:
- Block producer.
- Reject event mới.
- Drop event cũ hoặc mới.
- Coalesce theo key.
- Persist ra storage.
- Tạm dừng subscription.
- Chuyển sang rescan khi có thể phục hồi từ state.

Không có policy phù hợp cho mọi event. Không được âm thầm drop event quan trọng mà không có metrics hoặc recovery path.

## 11. Timeout, cancellation và vòng đời event source

Event source cũng là tài nguyên có vòng đời. Ví dụ timer registration, socket subscription, process watcher hoặc filesystem watcher cần được tạo, hủy và giải phóng đúng lúc.

### 11.1. Đăng ký và hủy đăng ký

Khi đăng ký nguồn:
- Tạo subscription/handle.
- Lưu owner và token đăng ký.
- Xác định callback/queue nhận event.
- Đặt giới hạn queue hoặc concurrency nếu cần.

Khi hủy:
- Ngừng nhận event mới.
- Hủy timer hoặc unregister watcher.
- Xử lý event đã enqueue.
- Đợi callback đang chạy nếu nó dùng context sắp bị thu hồi.
- Giải phóng handle và metadata.

Unregister thường không bảo đảm callback đã enqueue hoặc đang chạy biến mất ngay. Cần đọc semantics API.

### 11.2. Cancellation token và generation

Một event có thể đến sau khi operation bị cancel. Handler nên kiểm tra cancellation state hoặc generation trước khi thực hiện side effect. Nếu generation không còn hiện hành, event được xem là stale.

### 11.3. Shutdown nhiều nguồn

Một runtime có thể cần shutdown timer, I/O, process watcher và event loop theo thứ tự phụ thuộc:
1. Ngừng nhận công việc mới.
2. Hủy timer tạo công việc mới.
3. Ngừng đăng ký nguồn hoặc ngắt subscription.
4. Drain event quan trọng đã nhận.
5. Cancel hoặc chờ handler đang chạy.
6. Đóng handle nguồn và queue.
7. Thu hồi context sau khi không còn borrower.

Thứ tự cụ thể phụ thuộc việc nguồn nào còn cần để hoàn tất cleanup của nguồn khác.

## 12. Độ tin cậy và an toàn của event bên ngoài

Event từ tiến trình khác, mạng, thiết bị hoặc người dùng phải được xem là dữ liệu đầu vào. Không nên tin payload chỉ vì nó được đưa vào event queue.

### 12.1. Validate payload

Cần kiểm tra:
- Kích thước và cấu trúc payload.
- Loại event có được phép không.
- Source identity có hợp lệ không.
- Sequence/generation có hợp lệ không.
- Request/session còn tồn tại không.
- Quyền của source đối với thao tác yêu cầu.
- Rate limit và giới hạn tài nguyên.

### 12.2. Không để event tự cấp quyền

Một event “user authenticated” hoặc “permission changed” cần được kiểm chứng theo nguồn sự thật. Không nên tin một payload do client gửi để tự xác nhận quyền truy cập.

### 12.3. Event replay

Nếu event có thể được ghi log hoặc gửi lại, attacker hoặc lỗi hệ thống có thể replay event cũ. Dùng event ID, nonce, sequence, timestamp trong phạm vi đáng tin cậy và idempotency để chống xử lý lặp khi phù hợp.

### 12.4. Event payload và lifetime

Nếu event chỉ chứa tham chiếu tới buffer do nguồn quản lý, consumer phải biết tham chiếu đó còn hợp lệ bao lâu. Nhiều adapter nên copy payload cần giữ hoặc chuyển ownership theo hợp đồng trước khi nguồn tái sử dụng buffer.

## 13. Quan sát và chẩn đoán nguồn sự kiện

Để hiểu runtime có phản ứng đúng không, cần quan sát toàn bộ hành trình event chứ không chỉ lúc source phát.

### 13.1. Metrics hữu ích

- Event rate theo source và type.
- Số event enqueue, dispatch, hoàn tất và lỗi.
- Queue depth và tuổi event lâu nhất.
- Event receive-to-dispatch latency.
- Handler execution time.
- Timer lateness và số missed/coalesced tick.
- I/O readiness count và completion latency.
- Process exit, restart và IPC failure count.
- Queue overflow, dropped event và rescan count.
- Số subscription/timer đang hoạt động.
- Số event stale hoặc duplicate bị loại.

### 13.2. Trace và correlation

Một event envelope có source ID, event ID, correlation ID và sequence giúp nối các bước:
1. Source phát hoặc phát hiện event.
2. Adapter nhận.
3. Event được enqueue.
4. Dispatcher chọn.
5. Handler bắt đầu.
6. Side effect hoặc state transition hoàn tất.

Với event phân tán, timestamp không luôn phản ánh thứ tự nhân quả do clock skew. Trace relationship và sequence theo nguồn có thể giúp hiểu quan hệ tốt hơn.

### 13.3. Phân biệt source delay và consumer delay

Nếu event tới handler muộn, cần biết:
- Nguồn phát event muộn?
- Adapter poll chậm?
- Queue backlog?
- Dispatcher ưu tiên source khác?
- Worker bị block?
- Handler trước chạy quá lâu?
- Network/IPC delay?

Đo receive time, enqueue time, dispatch time và handler completion time giúp tách các khoảng này.

## 14. Kiểm thử nguồn sự kiện

### 14.1. Timer

- Timer one-shot hết hạn đúng một lần theo hợp đồng.
- Periodic timer handler chạy lâu hơn chu kỳ.
- Timer bị reset hoặc cancel sát lúc hết hạn.
- Đồng hồ wall-clock thay đổi.
- Deadline tổng gồm nhiều thao tác con.
- Missed tick được gộp hoặc bỏ theo policy.

### 14.2. I/O

- Readiness tới nhưng thao tác trả would-block.
- Edge-triggered source còn dữ liệu sau một lần read.
- I/O completion tới partial.
- Completion tới sai thứ tự submit.
- Buffer bị cancel hoặc đóng trước completion.
- File watcher queue overflow và rescan.
- Socket reset trong lúc có thao tác pending.

### 14.3. Process và IPC

- Child process thoát bình thường hoặc crash.
- Parent nhận event exit trễ.
- Pipe writer đóng và reader nhận EOF.
- Message được gửi lặp hoặc sai thứ tự.
- Shared memory được cập nhật nhưng notification bị mất.
- Process restart làm ID cũ được tái sử dụng.

### 14.4. Environment và thiết bị

- Thiết bị được gắn rồi tháo ngay.
- Network interface lên/xuống liên tiếp.
- Cấu hình thay đổi nhiều lần trong thời gian ngắn.
- User input bị coalesce.
- Power suspend/resume.
- Notification payload không hợp lệ hoặc quá lớn.

### 14.5. Event storm và shutdown

- Producer phát event nhanh hơn consumer.
- Queue đầy và áp dụng từng policy.
- Event stale tới sau cancellation.
- Unregister trong lúc callback đang chạy.
- Shutdown khi có event quan trọng đã enqueue.
- Handler bị treo hoặc ném lỗi.
- Một nguồn không thể hủy ngay.

Không nên dùng sleep cố định làm cách duy nhất để kiểm thử timing. Hãy dùng fake clock, controlled scheduler, barrier, test hook hoặc nguồn sự kiện giả lập khi runtime cho phép.

## 15. Ví dụ tổng hợp: service nhận nhiều loại event

Giả sử một service vừa nhận kết nối mạng, vừa theo dõi timer và child process. Runtime cần phản ứng với:
- Socket readable/writable.
- Request deadline.
- Child process exit.
- Configuration file changed.
- Shutdown signal.

### 15.1. Chuẩn hóa và dispatch

```mermaid
flowchart TD
    A["Socket readiness/completion"] --> N["Network adapter"]
    B["Deadline timer"] --> T["Timer adapter"]
    C["Child process exit"] --> P["Process adapter"]
    D["Config file change"] --> F["Filesystem adapter"]
    E["Shutdown request"] --> O["OS/control adapter"]
    N --> Q["Normalized event queue"]
    T --> Q
    P --> Q
    F --> Q
    O --> Q
    Q --> D1["Dispatcher"]
    D1 --> H1["Network handler"]
    D1 --> H2["Deadline handler"]
    D1 --> H3["Process supervisor"]
    D1 --> H4["Config reload handler"]
    D1 --> H5["Shutdown coordinator"]
```

### 15.2. Các nguyên tắc xử lý

- Network readiness handler chỉ đọc/ghi theo khả năng hiện tại và xử lý partial result.
- Deadline handler kiểm tra request ID/generation để bỏ timer cũ.
- Process handler ghép exit event với đúng process identity trước khi restart.
- Config handler debounce notification rồi đọc và validate trạng thái file hiện tại.
- Shutdown handler ngừng nhận việc mới, hủy timer, drain I/O và chờ worker.

### 15.3. Vì sao cần event identity?

Nếu request đã hoàn tất nhưng timer cũ tới sau, handler không được timeout một request mới dùng lại slot. Nếu child process được restart và PID cũ được tái sử dụng, event exit cũ không được áp dụng lên process mới. Generation và correlation ID giúp phân biệt các vòng đời.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Mỗi thay đổi luôn tạo đúng một event." | Nguồn có thể gộp, lặp hoặc bỏ event; semantics tùy API. |
| "Timer callback chạy chính xác tại thời điểm đặt." | Timer thường chỉ làm handler eligible; scheduler và queue có thể làm callback trễ. |
| "Wall clock phù hợp để đo mọi timeout." | Clock có thể bị chỉnh; monotonic clock phù hợp hơn để đo khoảng thời gian. |
| "Readiness nghĩa là có một message hoàn chỉnh." | Readiness chỉ báo thao tác có thể tiến triển; stream vẫn có partial data. |
| "Completion luôn theo thứ tự submit." | Nhiều I/O request có thể hoàn tất khác thứ tự; cần request ID/sequence nếu thứ tự quan trọng. |
| "File watcher báo đủ mọi thay đổi." | Notification có thể coalesce hoặc overflow; đôi khi cần rescan. |
| "Shared memory tự đánh thức process khác." | Cần primitive notification riêng và memory-order protocol. |
| "Process ID là định danh vòng đời duy nhất." | PID có thể được tái sử dụng; cần process handle hoặc generation/identity phù hợp. |
| "Unregister nghĩa là không còn callback nào chạy." | Event đã enqueue hoặc callback đang chạy có thể còn tồn tại. |
| "Event queue càng lớn càng tốt." | Queue lớn có thể che nghẽn và tăng latency/memory; cần backpressure và policy đầy. |
| "Timestamp đủ để sắp xếp event từ nhiều máy." | Clock skew làm thứ tự wall-clock không phản ánh chắc chắn quan hệ nhân quả. |
| "Signal handler có thể chạy logic ứng dụng tùy ý." | Handler bất đồng bộ ở cấp OS có thể bị giới hạn; nên chuyển xử lý sang ngữ cảnh an toàn. |
| "Hủy timer sẽ xóa mọi event đã phát." | Event cũ có thể đã enqueue; handler cần kiểm tra generation/lifecycle. |
| "Event là nguồn sự thật." | Nhiều event chỉ là notification; cần đọc lại trạng thái nguồn hiện tại. |

## 17. Bài tập tự kiểm tra

### Bài 1. Timer và clock

Một request có deadline 3 giây. Hệ thống thay đổi wall clock trong lúc request đang chạy.

- Vì sao timeout dựa trên wall clock có thể sai?
- Nên dùng clock nào để đo deadline tương đối?
- Nếu request gồm ba bước con, mỗi bước nên tính timeout ra sao?

**Gợi ý:** Dùng monotonic clock cho khoảng thời gian; truyền deadline tuyệt đối theo cùng clock và tính phần thời gian còn lại cho từng bước, thay vì cộng timeout mới cho mỗi bước.

### Bài 2. Readiness và completion

Một socket báo readable nhưng lần read trả would-block.

- Điều này có nhất thiết là lỗi runtime không?
- Readiness và completion khác nhau thế nào?
- Với edge-triggered, consumer cần làm gì?

**Gợi ý:** Trạng thái có thể thay đổi trước khi read hoặc một consumer khác đã lấy dữ liệu; readiness không phải completion. Với edge-triggered thường cần drain tới would-block theo hợp đồng.

### Bài 3. File watcher overflow

Một service nhận notification directory changed nhưng buffer watcher bị overflow.

- Vì sao không thể tái dựng chắc chắn mọi thay đổi từ event còn lại?
- Cần recovery thế nào?
- Khi nào debounce phù hợp?

**Gợi ý:** Notification có thể đã mất; quét lại directory và đối chiếu trạng thái hiện tại. Debounce phù hợp khi chỉ cần cấu hình mới nhất sau một loạt lần ghi.

### Bài 4. Child process và PID reuse

Supervisor nhận process-exit event trễ. Một process mới đã được tạo và có thể dùng lại PID cũ.

- Vì sao chỉ so PID có thể sai?
- Cần identity nào khác?
- Cleanup process handle diễn ra khi nào?

**Gợi ý:** Dùng process handle hoặc generation/creation identity. Ghép event với đúng vòng đời, thu nhận exit status rồi đóng handle theo API.

### Bài 5. Shared memory notification

Producer ghi payload vào shared memory rồi gửi notification cho consumer.

- Vì sao notification không tự bảo đảm payload đã visible?
- Cần memory-order contract nào?
- Consumer nên làm gì sau khi thức dậy?

**Gợi ý:** Dùng cơ chế release/acquire hoặc primitive đồng bộ được API bảo đảm; consumer kiểm tra sequence/predicate dưới giao thức đồng bộ trước khi đọc payload.

### Bài 6. Event storm

Một thiết bị phát 50.000 notification mỗi giây trong khi handler chỉ xử lý 10.000 event mỗi giây.

- Queue sẽ biến đổi ra sao nếu không giới hạn?
- Khi nào coalescing an toàn?
- Cần metric và policy nào?

**Gợi ý:** Backlog tăng trung bình 40.000 event/giây. Coalesce nếu chỉ cần trạng thái mới nhất; đặt bounded queue, backpressure, quota, overflow metrics và rescan/recovery.

### Bài 7. Timer cũ sau cancellation

Request A bị hủy và slot được dùng cho request B. Timer của A vẫn được dispatch.

- Event cũ có thể gây lỗi gì?
- Generation hoặc request ID giúp ra sao?
- Vì sao cancel timer không luôn đủ?

**Gợi ý:** Timer cũ có thể timeout nhầm request B. Handler so generation/request ID và lifecycle; event có thể đã enqueue trước khi cancel.

### Bài 8. Shutdown event sources

Một service shutdown khi có socket completion, child exit và timer event đang chờ.

- Nguồn nào cần ngừng trước?
- Event đã enqueue xử lý ra sao?
- Khi nào được giải phóng event context?

**Gợi ý:** Ngừng tạo công việc mới, hủy timer/subscription, drain event quan trọng và completion, chờ handler/borrower kết thúc rồi giải phóng context và handle.

## Ghi nhớ

- Event là biểu diễn một occurrence hoặc thay đổi; signal và notification là các cơ chế báo hiệu với semantics khác nhau.
- Timer, I/O, tiến trình khác, IPC, hệ điều hành, thiết bị và người dùng đều có thể là event source.
- Monotonic clock phù hợp đo deadline tương đối; wall clock phù hợp biểu diễn thời gian lịch.
- Timer tới hạn không bảo đảm handler chạy đúng thời điểm; cần xử lý drift, missed tick, coalescing và event stale.
- I/O readiness báo có thể tiến triển; I/O completion báo thao tác đã hoàn tất và có kết quả.
- Process/IPC event cần identity, framing, ordering và recovery phù hợp; shared memory cần notification cùng giao thức đồng bộ.
- Notification từ OS hoặc filesystem có thể chỉ là gợi ý; khi thiếu hoặc overflow, hãy đối chiếu lại trạng thái nguồn.
- Event adapter nên chuẩn hóa envelope nhưng vẫn giữ semantics quan trọng như readiness/completion, sequence và delivery guarantee.
- Nhiều nguồn không tự tạo ra một thứ tự toàn cục; dùng correlation, sequence và state machine để bảo vệ quan hệ nhân quả.
- Duplicate, coalescing, lost event và event storm cần idempotency, backpressure, bounded queue hoặc rescan theo semantics.
- Unregister/cancel không nhất thiết xóa callback hoặc event đã enqueue; cần drain và xác nhận không còn borrower trước cleanup.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
