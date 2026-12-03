# Chi phí chuyển luồng, tạo quá nhiều luồng và quản lý luồng bị chặn

## 1. Vì sao số lượng luồng ảnh hưởng đến hiệu năng?

Luồng thực thi (thread) cho phép một tiến trình tổ chức nhiều dòng công việc có thể tiến triển độc lập. Khi cần xử lý nhiều yêu cầu cùng lúc, việc dùng nhiều luồng có thể tăng khả năng đáp ứng và tận dụng CPU trong lúc một luồng chờ I/O. Tuy nhiên, mỗi luồng cũng cần bộ nhớ, trạng thái lập lịch và thời gian quản lý. Khi số luồng tăng quá mức, hệ thống có thể dành nhiều thời gian chuyển đổi và điều phối hơn cho công việc thực tế.

Bài thuộc chương **Luồng thực thi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là các cơ chế phục vụ việc thực thi chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Việc tạo, lập lịch, chuyển trạng thái và đánh thức luồng có thể do hệ điều hành, runtime hoặc sự phối hợp giữa hai thành phần thực hiện.

Bài tập trung vào ba vấn đề:

- **Chi phí chuyển luồng (context switching):** điều gì xảy ra khi CPU chuyển từ luồng này sang luồng khác và vì sao chi phí không chỉ là lưu/khôi phục thanh ghi.
- **Tạo quá nhiều luồng (oversubscription):** vì sao số luồng runnable vượt quá năng lực CPU có thể làm tăng độ trễ và giảm thông lượng.
- **Quản lý luồng bị chặn (blocked threads):** cách xử lý các luồng đang chờ I/O, khóa hoặc sự kiện; vì sao luồng không chạy CPU vẫn tiêu tốn tài nguyên.

Sau bài này, người học có thể phân biệt runnable với blocked, nhận diện chi phí trực tiếp và gián tiếp của context switch, lựa chọn số worker hợp lý theo loại tải, và thiết kế cơ chế chờ có giới hạn để tránh cạn tài nguyên hoặc deadlock.

## 2. Trạng thái luồng và vai trò của bộ lập lịch

Một luồng thường luân chuyển giữa một số trạng thái khái niệm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Running** | Đang được CPU thực thi trên một lõi tại thời điểm xét. |
| **Runnable/Ready** | Đủ điều kiện chạy nhưng đang chờ được bộ lập lịch cấp CPU. |
| **Blocked/Waiting** | Chưa thể tiếp tục vì đang chờ một điều kiện, tài nguyên hoặc sự kiện. |
| **Terminated** | Đã kết thúc và không còn được lập lịch thực thi. |

Tên trạng thái và cách biểu diễn phụ thuộc hệ điều hành/runtime. Một luồng có thể chuyển từ running sang blocked khi chờ I/O hoặc khóa; từ blocked sang runnable khi điều kiện chờ được đáp ứng; từ running sang runnable khi bị tạm dừng để nhường CPU hoặc hết lượt; và từ running sang terminated khi hoàn tất.

~~~mermaid
stateDiagram-v2
    [*] --> Runnable: tạo luồng
    Runnable --> Running: được cấp CPU
    Running --> Runnable: bị preempt / nhường CPU
    Running --> Blocked: chờ I/O / khóa / sự kiện
    Blocked --> Runnable: điều kiện chờ được đáp ứng
    Running --> Terminated: kết thúc
    Runnable --> Terminated: hủy trước khi chạy
    Terminated --> [*]
~~~

**Blocked không đồng nghĩa với đang sử dụng CPU.** Luồng bị chặn thường không được bộ lập lịch chọn chạy cho đến khi điều kiện chờ thay đổi. Nhưng nó vẫn có thể giữ stack, cấu trúc quản lý, handle, bộ đệm và các tài nguyên khác. Vì vậy, hàng nghìn luồng blocked vẫn có thể gây áp lực bộ nhớ và làm phức tạp việc quản lý.

Trong hệ thống đa lõi, nhiều luồng có thể chạy song song trên các lõi khác nhau. Trên một lõi, nhiều luồng runnable thường được xen kẽ theo chính sách lập lịch. Có nhiều luồng không tự động tạo thêm năng lực tính toán; số lõi, thời gian CPU và tài nguyên khác vẫn là giới hạn.

## 3. Context switch là gì?

**Context switch** là quá trình chuyển CPU từ thực thi một luồng sang thực thi một luồng khác. Để có thể tiếp tục luồng cũ về sau, hệ thống phải lưu trạng thái thực thi cần thiết; để chạy luồng mới, nó khôi phục trạng thái của luồng đó.

Trạng thái có thể gồm:

- Bộ đếm chương trình hoặc địa chỉ lệnh tiếp theo.
- Các thanh ghi CPU và con trỏ stack.
- Trạng thái bộ xử lý cần thiết để tiếp tục thực thi.
- Thông tin lập lịch, mức ưu tiên và trạng thái luồng.
- Thông tin quản lý bộ nhớ hoặc bảo vệ cần thiết theo nền tảng.

~~~mermaid
sequenceDiagram
    participant C as CPU
    participant S as Bộ lập lịch / hệ điều hành
    participant A as Luồng A
    participant B as Luồng B
    A->>C: Đang thực thi
    C->>S: Có sự kiện chuyển luồng
    S->>S: Lưu trạng thái A
    S->>S: Chọn B đủ điều kiện chạy
    S->>S: Khôi phục trạng thái B
    S->>C: Chuyển quyền thực thi
    C->>B: Tiếp tục tại điểm đã lưu
~~~

Context switch có thể xảy ra khi luồng đang chạy bị ngắt để nhường CPU, khi nó tự nhường quyền, khi chờ I/O/khóa hoặc khi một luồng khác đủ điều kiện và được chọn theo chính sách lập lịch. Chi tiết phụ thuộc OS, runtime và kiến trúc.

**Context switch khác lời gọi hàm.** Lời gọi hàm thường chuyển điều khiển trong cùng luồng và dùng quy ước gọi để lưu một phần trạng thái. Context switch chuyển CPU sang một luồng thực thi khác, cần khôi phục bối cảnh độc lập của luồng đó.

## 4. Chi phí trực tiếp của chuyển luồng

Khi chuyển luồng, hệ thống có thể phải:

1. Nhận diện lý do chuyển và cập nhật trạng thái luồng hiện tại.
2. Lưu các thanh ghi và trạng thái cần thiết để luồng hiện tại có thể tiếp tục.
3. Chạy hoặc cập nhật cấu trúc lập lịch, chọn luồng tiếp theo.
4. Khôi phục trạng thái của luồng được chọn.
5. Chuyển quyền thực thi về đúng chế độ và vị trí cần tiếp tục.

Các bước này tiêu tốn thời gian CPU. Ngoài ra, việc cập nhật queue, bộ đếm, đồng hồ, thống kê và đồng bộ nội bộ của bộ lập lịch cũng có chi phí. Khi context switch xảy ra thường xuyên, phần thời gian dành cho điều phối tăng lên.

Không có một con số context switch cost cố định cho mọi hệ thống. Chi phí phụ thuộc CPU, OS, cấu hình bảo vệ, trạng thái cache/TLB, loại chuyển đổi, mức tranh chấp và cách đo. Chuyển giữa hai luồng trong cùng tiến trình thường khác chuyển giữa hai tiến trình có không gian địa chỉ khác nhau.

## 5. Chi phí gián tiếp: cache, TLB và tính cục bộ

Chi phí chuyển luồng không dừng ở số lệnh lưu/khôi phục trạng thái. Luồng mới có thể cần dữ liệu khác với dữ liệu đang nằm trong cache của CPU. Khi đó, CPU phải nạp lại dữ liệu và lệnh từ các cấp bộ nhớ thấp hơn, làm tăng thời gian chờ.

Những ảnh hưởng thường gặp:

- **Cache miss:** dữ liệu hoặc lệnh mà luồng mới cần chưa có trong cache gần lõi CPU.
- **TLB miss:** bản dịch địa chỉ ảo sang địa chỉ vật lý chưa có trong Translation Lookaside Buffer và cần được tra cứu lại.
- **Pipeline disruption:** việc đổi luồng có thể làm gián đoạn chuỗi lệnh đã được CPU dự đoán hoặc chuẩn bị.
- **Core migration:** nếu luồng chuyển sang lõi khác, dữ liệu nóng ở cache riêng của lõi trước có thể không còn sẵn tại lõi mới.
- **NUMA locality:** trên hệ thống nhiều vùng bộ nhớ, chạy luồng ở lõi xa vùng RAM chứa dữ liệu có thể làm truy cập chậm hơn.

Một chuyển luồng không nhất thiết làm mất toàn bộ cache hay TLB. Cache có thể vẫn chứa dữ liệu hữu ích của luồng trước; kiến trúc có thể dùng ASID/PCID hoặc cơ chế tương đương để giữ một số bản dịch địa chỉ. Điểm cần nhớ là **tính cục bộ của dữ liệu và vị trí chạy ảnh hưởng chi phí thực tế**, chứ không phải mỗi lần chuyển đều xóa sạch bộ nhớ đệm.

## 6. Chuyển luồng trong cùng tiến trình và giữa các tiến trình

Các luồng thuộc cùng một tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình, nhưng mỗi luồng có trạng thái thực thi và stack riêng. Khi CPU chuyển giữa hai luồng cùng tiến trình, hệ thống vẫn phải lưu/khôi phục trạng thái luồng, nhưng có thể không cần đổi sang không gian địa chỉ khác.

Khi chuyển sang luồng thuộc tiến trình khác, OS có thể phải thay đổi bối cảnh không gian địa chỉ, quyền và thông tin bảo vệ. Điều này có thể kéo theo chi phí bổ sung, dù phần cứng hiện đại có các cơ chế giảm chi phí.

| Trường hợp | Đặc điểm | Tác động có thể có |
| --- | --- | --- |
| **Chuyển giữa hai luồng cùng tiến trình** | Chia sẻ không gian địa chỉ; mỗi luồng có stack và trạng thái riêng. | Vẫn có chi phí lưu/khôi phục, lập lịch, cache và tranh chấp dữ liệu dùng chung. |
| **Chuyển giữa hai tiến trình** | Có thể đổi không gian địa chỉ và bối cảnh bảo vệ. | Có thể phát sinh thêm chi phí quản lý ánh xạ, TLB và tài nguyên tiến trình. |
| **Chuyển sang lõi CPU khác** | Luồng được chạy trên lõi khác với lần trước. | Có thể giảm tính cục bộ cache/NUMA; không phải lúc nào cũng xảy ra. |

Không nên kết luận rằng chuyển giữa hai luồng cùng tiến trình luôn rẻ hoặc chuyển giữa hai tiến trình luôn đắt hơn theo một tỷ lệ cố định. Tranh chấp khóa, cache miss và dữ liệu chia sẻ có thể khiến một workload nhiều thread trong cùng tiến trình rất tốn kém.

## 7. Tạo quá nhiều luồng: oversubscription

**Oversubscription** xảy ra khi số luồng runnable vượt đáng kể số CPU logic có thể thực thi chúng đồng thời. Ví dụ, máy có 8 CPU logic nhưng ứng dụng thường xuyên giữ 100 luồng runnable. Hệ điều hành phải chia thời gian CPU giữa nhiều luồng, làm tăng việc chuyển đổi và thời gian chờ được chạy.

~~~mermaid
flowchart TD
    A["Nhiều luồng được tạo"]
    B{"Số luồng runnable so với CPU"}
    C["Vừa sức: CPU có thể phục vụ tải"]
    D["Vượt mức: nhiều luồng chờ lượt"]
    E["Tăng context switch và thời gian chờ"]
    F["Độ trễ tăng, thông lượng có thể giảm"]
    A --> B
    B -->|"Phù hợp"| C
    B -->|"Quá nhiều"| D --> E --> F
~~~

Tác động không chỉ là context switch:

- Mỗi luồng có thể cần stack và cấu trúc quản lý riêng, làm tăng bộ nhớ.
- Nhiều luồng tranh chấp lock, queue, allocator hoặc tài nguyên I/O.
- Scheduler phải quản lý tập luồng runnable lớn hơn.
- Nhiều luồng cùng thức dậy có thể tạo **thundering herd**, tức nhiều luồng cạnh tranh cùng một sự kiện/tài nguyên dù chỉ một số ít có thể tiến triển.
- Cache locality giảm khi luồng bị di chuyển hoặc luân phiên quá thường xuyên.
- Nếu hệ thống bắt đầu paging/swap do áp lực bộ nhớ, độ trễ có thể tăng mạnh.

Tuy nhiên, không có một ngưỡng số luồng đúng cho mọi chương trình. Số luồng hợp lý phụ thuộc số CPU, tỷ lệ CPU-bound/I/O-bound, thời gian chờ, bộ nhớ, cấu trúc dữ liệu dùng chung và mục tiêu độ trễ.

## 8. CPU-bound và I/O-bound cần cách tổ chức khác nhau

### 8.1. Công việc CPU-bound

CPU-bound là công việc chủ yếu cần thời gian xử lý của CPU, chẳng hạn nén dữ liệu, mã hóa, tính toán ảnh hoặc mô phỏng. Nếu có nhiều luồng CPU-bound hơn số CPU logic, chúng cạnh tranh cùng một tài nguyên. Tăng số luồng vượt xa số CPU thường không làm tăng khả năng tính toán; nó có thể làm tăng overhead.

Với workload CPU-bound, điểm khởi đầu thường là số worker gần với số CPU có thể dùng, sau đó đo và điều chỉnh theo đặc tính thực tế. Có thể cần ít hơn số CPU nếu một số lõi dành cho OS/dịch vụ khác, hoặc nhiều hơn một chút trong một số mô hình có chi phí chờ/đồng bộ. Không nên coi số lõi là công thức cứng.

### 8.2. Công việc I/O-bound

I/O-bound là công việc thường dành nhiều thời gian chờ mạng, đĩa, thiết bị hoặc dịch vụ khác. Trong lúc một luồng bị chặn chờ I/O, CPU có thể chạy luồng khác. Vì vậy, số luồng có thể lớn hơn số CPU logic mà vẫn hữu ích, nếu chúng thực sự dành phần đáng kể thời gian ở trạng thái blocked.

Nhưng tạo một luồng OS cho mỗi yêu cầu cũng có giới hạn: mỗi luồng tiêu tốn bộ nhớ, handle và trạng thái; số yêu cầu tăng có thể làm số luồng chờ tăng vô hạn. Khi đó cần pool, giới hạn đồng thời, queue hoặc I/O bất đồng bộ.

| Đặc tính tải | Hướng tổ chức thường cân nhắc |
| --- | --- |
| Tính toán nặng, ít chờ | Worker pool giới hạn gần năng lực CPU; tránh quá nhiều luồng runnable. |
| Nhiều thao tác chờ I/O | Pool có giới hạn phù hợp hoặc cơ chế I/O bất đồng bộ; quản lý timeout và số yêu cầu đang chờ. |
| Hỗn hợp CPU và I/O | Tách giai đoạn I/O với giai đoạn CPU, hoặc dùng pool riêng để tránh worker CPU bị chiếm bởi chờ dài. |
| Tải tăng đột biến | Queue có giới hạn, backpressure và chính sách từ chối/giảm tải. |

## 9. Luồng bị chặn: chờ điều gì và giữ tài nguyên nào?

Một luồng có thể bị blocked vì nhiều lý do:

| Nguyên nhân chờ | Ví dụ | Cần chú ý |
| --- | --- | --- |
| **I/O** | Đọc tệp, chờ phản hồi mạng, chờ thiết bị. | Thời gian chờ có thể không dự đoán được; có thể dùng I/O bất đồng bộ. |
| **Mutex/lock** | Chờ luồng khác nhả khóa. | Nếu thời gian giữ khóa dài, nhiều luồng có thể bị dồn hàng. |
| **Condition variable/event** | Chờ một điều kiện hoặc tín hiệu. | Cần kiểm tra lại điều kiện sau khi được đánh thức. |
| **Semaphore/permit** | Chờ quyền sử dụng tài nguyên giới hạn. | Số luồng chờ có thể tăng khi tài nguyên bị giữ lâu. |
| **Join/wait** | Chờ luồng hoặc tác vụ khác kết thúc. | Có thể tạo chuỗi phụ thuộc hoặc deadlock. |
| **Timer/sleep** | Chờ đến thời điểm tiếp theo. | Không nên tạo quá nhiều luồng chỉ để ngủ chờ định kỳ. |

Một luồng blocked thường không chiếm CPU liên tục, nhưng vẫn giữ bộ nhớ stack, trạng thái, tham chiếu dữ liệu và có thể giữ một số tài nguyên khác. Nếu luồng bị chặn trong khi đang giữ lock, các luồng cần lock đó cũng có thể bị chặn theo.

### 9.1. Phân biệt I/O wait và lock wait

I/O wait thường là chờ một thiết bị hoặc hệ thống bên ngoài hoàn tất. Lock wait là chờ một luồng khác nhả tài nguyên đồng bộ. Hai loại chờ cần cách xử lý khác nhau:

- Với I/O, xem xét timeout, hủy, retry, async I/O và giới hạn số yêu cầu đang chờ.
- Với lock, giảm thời gian giữ khóa, thu hẹp vùng tới hạn, tránh gọi I/O khi đang giữ khóa và phân tích thứ tự lấy khóa.

Chỉ tăng số luồng không giải quyết được lock contention. Nếu một lock bảo vệ vùng dữ liệu dùng chung quá lớn, nhiều worker hơn có thể làm tranh chấp nặng hơn.

## 10. Quản lý blocked threads bằng pool và queue

Thay vì tạo một luồng mới cho mọi yêu cầu, ứng dụng có thể dùng **thread pool**: một tập worker có giới hạn nhận công việc từ hàng đợi. Khi một worker hoàn tất, nó lấy công việc tiếp theo.

~~~mermaid
flowchart LR
    A["Yêu cầu đến"]
    B["Queue có giới hạn"]
    C["Worker 1"]
    D["Worker 2"]
    E["Worker N"]
    F["Kết quả"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
~~~

Pool giúp kiểm soát số luồng và lượng công việc đang chạy. Tuy nhiên, một pool không tự giải quyết mọi vấn đề:

- Nếu tất cả worker bị chặn trên I/O lâu, queue có thể không được xử lý.
- Nếu worker chờ một tác vụ khác trong cùng pool, có thể xảy ra deadlock do hết worker.
- Nếu queue không giới hạn, bộ nhớ vẫn có thể tăng theo lượng yêu cầu chờ.
- Nếu worker giữ lock trong lúc chờ, các công việc khác có thể bị đình trệ.
- Nếu pool quá nhỏ, thông lượng có thể thấp dù CPU còn rảnh.

Vì vậy, pool cần đi cùng queue có giới hạn, timeout, chính sách từ chối hoặc backpressure và quan sát số worker đang chạy/bị chặn.

### 10.1. Deadlock do worker chờ worker

Giả sử pool có hai worker. Cả hai worker đều nhận một tác vụ cha, sau đó mỗi tác vụ cha gửi một tác vụ con vào cùng pool và chờ tác vụ con hoàn tất. Nếu hai worker đều đang chờ, không còn worker rảnh để chạy tác vụ con. Hệ thống có thể rơi vào deadlock.

~~~text
Worker 1: chạy tác vụ cha A -> chờ tác vụ con A
Worker 2: chạy tác vụ cha B -> chờ tác vụ con B

Queue: tác vụ con A, tác vụ con B
Worker rảnh: 0

Hai tác vụ con không thể bắt đầu vì mọi worker đều đang chờ.
~~~

Có thể tránh bằng cách không chặn worker cha để đợi việc trong cùng pool, dùng cơ chế hoàn tất bất đồng bộ, tách pool phù hợp hoặc thiết kế bộ lập lịch có khả năng tiếp tục tác vụ khác khi một tác vụ chờ.

## 11. I/O bất đồng bộ, event loop và tác vụ nhẹ

Một cách quản lý nhiều thao tác chờ là dùng **I/O bất đồng bộ**. Thay vì giữ một luồng OS cho từng thao tác chờ, chương trình đăng ký yêu cầu I/O và nhận thông báo khi thao tác hoàn tất hoặc sẵn sàng tiếp tục. Một event loop hoặc runtime có thể điều phối nhiều yêu cầu trên một số worker nhỏ hơn số yêu cầu đang tồn tại.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Runtime / event loop
    participant I as Hệ thống I/O
    A->>R: Gửi yêu cầu I/O bất đồng bộ
    R->>I: Đăng ký thao tác
    R-->>A: Tiếp tục xử lý công việc khác
    I-->>R: Thông báo hoàn tất / sẵn sàng
    R->>A: Kích hoạt phần xử lý tiếp theo
~~~

Trong mô hình này, thao tác chờ không nhất thiết giữ một worker OS suốt thời gian chờ. Nhưng khi kết quả đến, phần xử lý tiếp theo vẫn cần CPU; nếu handler tính toán lâu, nó có thể làm chậm event loop. Vì thế công việc CPU-bound thường cần được chuyển sang worker phù hợp.

Một số runtime hỗ trợ **tác vụ nhẹ ở user space** (user-mode threads, fibers, coroutines hoặc đơn vị tương đương). Chúng có thể cho phép nhiều luồng công việc logic được điều phối trên một số ít luồng OS. Cơ chế này giảm một phần chi phí tạo và quản lý luồng OS, nhưng không biến tài nguyên thành vô hạn:

- Nếu một tác vụ nhẹ gọi thao tác blocking không được runtime quản lý, worker OS chứa nó có thể bị chặn.
- Nếu tác vụ không nhường quyền trong một runtime hợp tác (cooperative), các tác vụ khác trên cùng worker có thể bị đói.
- Nếu tác vụ CPU-bound quá lâu, nó vẫn cần CPU và có thể phải được đưa sang pool riêng.
- Việc hủy, stack, lưu trạng thái và chuyển worker phụ thuộc runtime.

Không nên đồng nhất coroutine, fiber, user-mode thread và kernel thread. Chúng có thể cung cấp trải nghiệm lập trình tương tự nhưng khác nhau về ai lập lịch, cách chờ I/O và cách chiếm tài nguyên hệ điều hành.

## 12. Giới hạn đồng thời và backpressure

Một hệ thống ổn định cần giới hạn số công việc đang chạy và số công việc đang chờ. Nếu không, tải đến cao hơn năng lực xử lý sẽ làm queue, bộ nhớ và độ trễ tăng liên tục.

Các cơ chế thường dùng:

- **Bounded queue:** giới hạn số phần tử đang chờ.
- **Concurrency limit:** giới hạn số tác vụ/luồng được chạy cùng lúc.
- **Backpressure:** báo nguồn gửi giảm tốc hoặc tạm dừng.
- **Timeout:** không chờ vô hạn một tài nguyên hoặc thao tác.
- **Cancellation:** cho phép bỏ công việc không còn cần thiết khi có thể.
- **Admission control:** từ chối hoặc trì hoãn yêu cầu mới khi hệ thống quá tải.
- **Bulkhead:** tách pool/queue theo loại công việc để một nhóm bị nghẽn không chiếm hết tài nguyên của nhóm khác.

Ví dụ, một dịch vụ có thể giới hạn 32 tác vụ chuyển đổi ảnh đang chạy và 200 tác vụ đang chờ. Khi queue đầy, dịch vụ trả phản hồi quá tải hoặc yêu cầu client thử lại sau. Những con số này chỉ là ví dụ; giới hạn phù hợp phải được xác định bằng đo đạc tải và ngân sách tài nguyên.

## 13. Ưu tiên, starvation và priority inversion

Khi nhiều luồng cùng cạnh tranh CPU hoặc lock, chính sách ưu tiên có thể ảnh hưởng thứ tự được chạy. Nhưng ưu tiên cao không đảm bảo công việc luôn hoàn thành nhanh:

- **Starvation:** luồng có ưu tiên thấp liên tục không được cấp CPU hoặc tài nguyên vì các luồng khác luôn chiếm trước.
- **Priority inversion:** luồng ưu tiên cao phải chờ lock do luồng ưu tiên thấp đang giữ; một luồng ưu tiên trung bình có thể tiếp tục chạy và khiến luồng giữ lock khó được chạy để nhả khóa.
- **Lock convoy:** nhiều luồng xếp hàng chờ cùng một khóa, lần lượt được đánh thức nhưng lại tranh chấp khóa, tạo thêm chi phí điều phối.

Một số hệ thống hỗ trợ **priority inheritance** hoặc **priority ceiling** để giảm priority inversion trong những điều kiện nhất định. Cơ chế cụ thể phụ thuộc OS/RTOS và loại mutex. Không nên chỉ tăng ưu tiên luồng bị chặn mà không hiểu luồng nào đang giữ tài nguyên.

Trong hệ thống thời gian thực, cần phân tích thời hạn và thời gian đáp ứng xấu nhất, không chỉ throughput trung bình. Một luồng điều khiển có deadline có thể bị trễ do lock, I/O, ngắt, preemption hoặc tác vụ ưu tiên cao khác.

## 14. Đo lường để chọn số luồng phù hợp

Không có công thức duy nhất cho số luồng tối ưu. Cần đo loại tải thực tế và quan sát các chỉ số:

| Chỉ số | Cho biết điều gì? |
| --- | --- |
| **CPU utilization** | CPU có bận hay còn thời gian rảnh; mức cao không tự nói hiệu năng tốt. |
| **Runnable queue length** | Có bao nhiêu luồng đủ điều kiện nhưng đang chờ CPU. |
| **Context switches per second** | Tần suất chuyển đổi; cần so sánh với throughput và độ trễ. |
| **Blocked thread count** | Số luồng đang chờ I/O, lock hoặc điều kiện khác. |
| **Queue depth / queue wait time** | Công việc đang tồn đọng và thời gian chờ trước khi bắt đầu. |
| **Lock contention / wait duration** | Mức tranh chấp khóa và thời gian bị giữ lại. |
| **Memory per thread / total memory** | Chi phí stack và cấu trúc quản lý của các luồng. |
| **Latency percentiles** | Độ trễ p50/p95/p99, giúp thấy các yêu cầu chậm ở đuôi phân phối. |
| **Throughput** | Số công việc hoàn tất trong một đơn vị thời gian. |

### Ví dụ đơn giản

Giả sử máy có 8 CPU logic. Thử nghiệm với pool CPU-bound:

| Số worker | Thông lượng giả định | Độ trễ p95 giả định | Nhận xét |
| ---: | ---: | ---: | --- |
| 4 | 720 việc/giây | 42 ms | Có thể chưa tận dụng hết CPU. |
| 8 | 1.000 việc/giây | 48 ms | Tăng thông lượng trong ví dụ này. |
| 16 | 930 việc/giây | 85 ms | Tranh chấp và điều phối tăng. |
| 64 | 610 việc/giây | 210 ms | Oversubscription gây ảnh hưởng rõ. |

Số liệu trên chỉ minh họa xu hướng, không phải benchmark hay khuyến nghị cho mọi máy. Một workload I/O-bound có thể cần nhiều worker hơn 8; một workload bị khóa chung có thể không tăng thông lượng dù tăng CPU. Cần thay đổi từng yếu tố, giữ tải đầu vào có thể so sánh và đo lặp lại.

## 15. Quy trình thiết kế và chẩn đoán

Khi ứng dụng có quá nhiều luồng hoặc phản hồi chậm, hãy làm theo trình tự:

1. **Xác định loại công việc:** CPU-bound, I/O-bound, chờ lock hay chờ sự kiện?
2. **Đo số luồng theo trạng thái:** running, runnable, blocked, terminated.
3. **Tìm điểm chờ lâu:** I/O, lock, queue, join hoặc dịch vụ phụ thuộc.
4. **Kiểm tra số worker và queue:** có vượt ngân sách CPU/bộ nhớ hoặc tích lũy vô hạn không?
5. **Quan sát context switch và cache locality:** tần suất chuyển có tăng cùng lúc thông lượng giảm không?
6. **Tách nhóm công việc nếu cần:** không để tác vụ chờ I/O chiếm hết worker dành cho CPU.
7. **Đặt giới hạn và chính sách quá tải:** queue, concurrency, timeout, cancellation, backpressure.
8. **Đo lại theo độ trễ và thông lượng:** kiểm tra cả p95/p99, không chỉ giá trị trung bình.

Một số triệu chứng và hướng điều tra:

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| CPU cao, runnable queue dài, thông lượng không tăng | Quá nhiều luồng CPU-bound, tranh chấp lock hoặc overhead chuyển đổi. |
| CPU thấp nhưng nhiều luồng blocked | I/O chậm, khóa bị giữ lâu, pool bị cạn hoặc dịch vụ phụ thuộc chậm. |
| Số luồng và bộ nhớ tăng liên tục | Tạo luồng không giới hạn, luồng chờ không timeout hoặc rò rỉ vòng đời luồng. |
| Một số yêu cầu rất chậm dù trung bình tốt | Queue wait, lock convoy, starvation hoặc tác vụ dài chiếm worker. |
| Pool đầy nhưng CPU rảnh | Worker có thể đang chờ I/O/lock hoặc thiết kế pool không phù hợp. |
| Tăng worker làm hiệu năng xấu hơn | Oversubscription, contention, cache locality kém hoặc tài nguyên phụ thuộc bị quá tải. |

## 16. Tình huống tự kiểm tra

**Tình huống A — Nhiều luồng CPU-bound.** Máy có 8 CPU logic, ứng dụng tạo 200 luồng runnable chủ yếu tính toán. Vì sao tăng số luồng có thể làm chậm? **Vì số luồng tranh nhau cùng năng lực CPU**, tăng thời gian chờ lập lịch, context switch và áp lực cache/bộ nhớ.

**Tình huống B — Nhiều luồng chờ mạng.** Dịch vụ có hàng nghìn luồng nhưng CPU sử dụng thấp. Có thể kết luận không có vấn đề vì luồng blocked không tiêu tốn CPU? **Không.** Chúng vẫn giữ stack và tài nguyên, có thể làm cạn bộ nhớ/handle và tạo tải lớn khi cùng được đánh thức.

**Tình huống C — Worker pool bị treo.** Tất cả worker đang chờ tác vụ con được đưa vào cùng queue. Vì sao không có tiến triển? **Không còn worker rảnh để chạy tác vụ con**, tạo deadlock do worker cha chiếm hết pool trong lúc chờ.

**Tình huống D — Event loop bị chậm.** Một handler thực hiện tính toán CPU lâu trên luồng event loop. Các sự kiện khác đến nhưng chưa được xử lý. Cách cải thiện? **Tách phần CPU-bound sang worker phù hợp**, giữ handler ngắn và không chặn event loop.

**Tình huống E — Khóa chung.** Tăng worker từ 8 lên 32 nhưng thông lượng giảm, thời gian chờ lock tăng. Có nên tiếp tục tăng worker? **Không nên trước khi xử lý điểm tranh chấp.** Cần thu hẹp vùng tới hạn, giảm chia sẻ hoặc thay đổi cấu trúc dữ liệu/điều phối.

**Tình huống F — Một luồng bị chặn vô hạn.** Một worker chờ phản hồi mạng nhưng không có timeout. Rủi ro gì? **Worker có thể bị giữ mãi**, dần làm cạn pool; cần timeout, hủy và chính sách phục hồi.

## 17. Ghi nhớ

**Context switch** giúp CPU luân phiên thực thi các luồng nhưng có chi phí trực tiếp và gián tiếp. **Oversubscription** làm nhiều luồng runnable cạnh tranh năng lực CPU, có thể tăng độ trễ và giảm thông lượng. **Blocked thread** không chạy CPU trong lúc chờ nhưng vẫn giữ bộ nhớ và tài nguyên, nên cần quản lý số lượng và thời gian chờ.

Khi thiết kế runtime hoặc ứng dụng đa luồng, hãy phân loại công việc, giới hạn worker và queue, tránh giữ lock khi chờ I/O, dùng cơ chế bất đồng bộ khi phù hợp, và đo cả độ trễ lẫn thông lượng. Số luồng phù hợp phụ thuộc tải, CPU, bộ nhớ và chính sách nền tảng; không có một con số cố định đúng cho mọi chương trình.
