# Lựa chọn chờ, bỏ bản ghi, giữ bản mới nhất hoặc báo lỗi

Trong một pipeline dataflow, producer có thể tạo token nhanh hơn tốc độ consumer xử lý. Nếu cạnh giữa hai nút dùng **buffer hữu hạn**, hàng đợi sẽ dần đầy. Khi không còn chỗ, runtime phải có một chính sách rõ ràng: **chờ cho tới khi có chỗ**, **bỏ một bản ghi**, **thay dữ liệu đang chờ bằng bản mới nhất**, hoặc **báo lỗi tràn buffer**.

Đây không chỉ là lựa chọn kỹ thuật về queue. Mỗi chính sách quyết định dữ liệu nào được giữ, dữ liệu nào có thể mất, producer bị điều tiết ra sao và consumer có thể quan sát được tình trạng quá tải hay không. Ví dụ, bỏ một mẫu telemetry cũ có thể chấp nhận được nếu chỉ cần trạng thái mới nhất; bỏ một lệnh chuyển tiền hoặc một sự kiện kiểm toán có thể làm sai nghiệp vụ.

Bài này thuộc chương **Điều tiết luồng** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ phân tích bốn chính sách khi buffer đầy, phân biệt các kiểu drop, tính thời gian buffer bị lấp, chọn chính sách theo ý nghĩa dữ liệu, xử lý deadlock và hiện thực bằng Java cùng Reactive Streams.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao buffer hữu hạn cần chính sách overflow khi tốc độ đầu vào vượt tốc độ xử lý.
2. Phân biệt chờ/backpressure, drop-newest, drop-oldest/keep-latest và error.
3. Ước lượng thời gian buffer đầy từ capacity, occupancy và chênh lệch tốc độ producer-consumer.
4. Chọn chính sách theo yêu cầu mất dữ liệu, độ trễ, thứ tự và khả năng phục hồi.
5. Nhận diện deadlock, thread starvation và áp lực bị đẩy ngược upstream khi chọn chờ.
6. Hiểu cách demand trong Reactive Streams khác với việc bỏ dữ liệu hoặc báo lỗi.
7. Hiện thực các chính sách bằng queue hữu hạn và đo lường hành vi khi quá tải.

## 1. Vì sao cần chính sách khi buffer đầy?

Một cạnh dataflow thường có thể được hiện thực bằng một queue để producer ghi token và consumer lấy token. Với queue hữu hạn có capacity `K`, occupancy `q` nằm trong khoảng:

\[
0 \le q \le K
\]

Khi `q = K`, producer không thể thêm token mới nếu chưa có token cũ được tiêu thụ hoặc bị loại bỏ. Nếu không định nghĩa hành vi tại thời điểm này, ứng dụng dễ rơi vào một trong các tình trạng: block không rõ thời hạn, tăng bộ nhớ ở nơi khác, âm thầm mất dữ liệu hoặc lỗi xuất hiện quá muộn.

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded buffer\ncapacity K"]
    Q --> C["Consumer"]
    Q --> F{"Buffer đầy?"}
    F -->|"Chưa"| A["Enqueue token"]
    F -->|"Rồi"| W["Wait / backpressure"]
    F -->|"Rồi"| D["Drop record"]
    F -->|"Rồi"| L["Keep latest"]
    F -->|"Rồi"| E["Signal error"]
```

Một queue đầy là **tín hiệu tải vượt khả năng tiếp nhận hiện tại**. Nó có thể do burst ngắn, consumer tạm thời chậm hoặc producer duy trì tốc độ cao hơn consumer. Chính sách phù hợp phụ thuộc nguyên nhân và ý nghĩa của token.

### Các khái niệm cần phân biệt

- **Capacity:** số token tối đa queue có thể giữ.
- **Occupancy:** số token đang chờ consumer lấy.
- **Backpressure:** cơ chế làm chậm hoặc giới hạn producer theo khả năng tiếp nhận downstream.
- **Overflow policy:** hành vi được chọn khi buffer không còn chỗ.
- **Data loss:** token đã được tạo nhưng không còn được chuyển tới consumer.

Chờ và demand-based backpressure thường cố gắng giữ mọi token. Drop và keep-latest chấp nhận mất một phần dữ liệu theo quy tắc. Error làm cho quá tải trở thành sự kiện có thể quan sát và xử lý.

## 2. Bốn chính sách chính

| Chính sách | Hành vi khi buffer đầy | Dữ liệu được giữ | Tác động chính |
| --- | --- | --- | --- |
| **Wait / backpressure** | Producer chờ tới khi có chỗ hoặc nhận thêm demand | Giữ các token đã được chấp nhận; token mới chưa được nhận cho tới khi có chỗ | Bảo toàn dữ liệu nếu upstream có thể tạm dừng, nhưng tăng latency và có thể truyền áp lực ngược. |
| **Drop record** | Từ chối một token theo quy tắc drop | Tùy drop-newest hay drop-oldest | Giới hạn bộ nhớ và độ trễ bằng cách chấp nhận mất dữ liệu. |
| **Keep latest** | Thay token đang chờ cũ bằng token mới nhất | Giữ trạng thái mới nhất chưa được consumer lấy | Hợp với snapshot/state update; bỏ các trạng thái trung gian. |
| **Error** | Từ chối enqueue và phát tín hiệu lỗi | Giữ queue hiện có; token mới không được nhận | Làm quá tải hiển thị rõ để caller hoặc stream xử lý. |

Không có chính sách mặc định đúng cho mọi cạnh. Một pipeline có thể dùng wait cho sự kiện nghiệp vụ, keep-latest cho trạng thái UI, và error cho một queue mà overflow đồng nghĩa cấu hình sai.

## 3. Wait: chờ cho tới khi buffer có chỗ

Với chính sách **wait**, producer chỉ tiếp tục ghi khi consumer đã lấy bớt token và queue có chỗ. Nếu producer có thể tạm dừng, tốc độ phát thực tế sẽ bị giới hạn theo tốc độ downstream tiếp nhận.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Buffer (capacity 2)
    participant C as Consumer
    P->>Q: write(A)
    P->>Q: write(B)
    Note over Q: Queue đầy [A, B]
    P->>Q: write(C)
    Note over P,Q: Producer chờ, C chưa được nhận
    C->>Q: read() -> A
    Q-->>P: Có chỗ trống
    P->>Q: write(C)
    Note over Q: Queue [B, C]
```

### Ưu điểm

- **Không chủ động loại token** chỉ vì queue đầy.
- Áp lực được truyền ngược tới producer nếu producer tuân thủ cơ chế chờ.
- Hữu ích với lệnh, giao dịch và sự kiện cần xử lý đầy đủ.
- Làm rõ nơi hệ thống bắt đầu chậm lại thay vì che giấu quá tải bằng drop.

### Rủi ro

- **Latency tăng:** producer phải chờ downstream giải phóng capacity.
- **Áp lực lan ngược:** nếu upstream cũng có queue hữu hạn, queue upstream có thể đầy tiếp.
- **Deadlock:** hai process có thể cùng bị block khi ghi vào queue đầy trước khi đọc queue còn lại.
- **Thread starvation:** nếu thread pool nhỏ và tất cả worker đều block khi enqueue, các worker cần thiết để consumer giải phóng queue có thể không còn.
- **Event loop bị chặn:** block một event-loop thread có thể ngăn chính consumer chạy để giải phóng buffer.

Vì vậy, “wait” nên được thực hiện bằng cơ chế phù hợp với runtime: blocking queue trên thread dành riêng cho blocking, asynchronous admission, hoặc demand-based backpressure. Không nên gọi `put()` trên event loop hoặc trong worker duy nhất đang chịu trách nhiệm xử lý dữ liệu downstream.

### Chờ không đồng nghĩa hệ thống đã giải quyết quá tải

Wait chỉ chuyển áp lực về phía producer. Nếu nguồn bên ngoài không thể tạm dừng, nó có thể tiếp tục giữ dữ liệu ở socket, broker, SDK hoặc queue khác. Cần xác định nơi áp lực dừng lại: producer có thể giảm tốc, upstream có durable buffer, hay request bị timeout/reject ở một ranh giới khác.

## 4. Drop: bỏ token theo một quy tắc rõ ràng

“Drop record” có thể mang hai nghĩa khác nhau. Khi buffer đầy, hệ thống phải xác định **bỏ token mới đến** hay **bỏ token cũ đang chờ**. Hai cách này giữ lại những tập dữ liệu khác nhau.

### Drop-newest: bỏ token mới đến

Nếu queue đầy, từ chối token vừa được producer gửi; các token đã nằm trong queue vẫn được giữ nguyên.

```text
Capacity = 3
Queue trước: [A, B, C]
Nhận D:      DROP D
Queue sau:   [A, B, C]
```

Chính sách này giữ backlog cũ để consumer xử lý theo thứ tự. Nó phù hợp khi các token đã chờ có giá trị cao hơn token mới, hoặc khi muốn tránh thay đổi dữ liệu đã được chấp nhận. Tuy nhiên, nếu producer liên tục phát mới, các token mới có thể bị loại liên tục và dữ liệu consumer nhìn thấy sẽ ngày càng cũ.

### Drop-oldest: bỏ token cũ nhất đang chờ

Nếu queue đầy, loại token đầu queue rồi thêm token mới vào cuối:

```text
Capacity = 3
Queue trước: [A, B, C]
Nhận D:      DROP A, enqueue D
Queue sau:   [B, C, D]
```

Consumer vẫn nhận các token theo FIFO trong số token còn được giữ, nhưng một phần tử cũ chưa xử lý bị loại. Chính sách này ưu tiên dữ liệu mới hơn và thường được dùng cho telemetry, cập nhật tiến độ hoặc trạng thái gần thời gian thực khi dữ liệu cũ nhanh chóng mất giá trị.

### So sánh hai cách drop

| Tiêu chí | Drop-newest | Drop-oldest |
| --- | --- | --- |
| Token bị loại | Token vừa đến | Token cũ nhất đang chờ |
| Queue còn lại | Giữ nguyên | Dịch cửa sổ dữ liệu về phía mới |
| Dữ liệu consumer nhận | Backlog cũ hơn | Dữ liệu mới hơn, có thể bỏ mất lịch sử chưa xử lý |
| Trường hợp phù hợp | Ưu tiên xử lý những gì đã nhận | Ưu tiên độ tươi của dữ liệu |

**Drop không phải retry.** Nếu cần giữ bản ghi bị loại, phải có kênh lưu trữ hoặc dead-letter riêng. Retry token bị drop mà không có giới hạn có thể làm queue đầy thêm và tạo vòng lặp quá tải.

## 5. Keep latest: thay trạng thái đang chờ bằng bản mới nhất

**Keep latest** thường được hiện thực bằng một slot hoặc mailbox có khả năng thay token đang chờ bằng token mới đến. Nếu consumer chưa lấy giá trị cũ, giá trị mới ghi đè nó. Nếu consumer đã lấy giá trị cũ, lần cập nhật mới trở thành giá trị đang chờ tiếp theo.

```text
Capacity = 1 (latest slot)
Publish A: [A]
Publish B: [B]   // A bị thay thế khi consumer chưa lấy
Publish C: [C]   // B bị thay thế
Consumer read: C
```

Khác với drop-oldest trên một queue nhiều phần tử, **conflation/keep-latest** thường chỉ giữ một giá trị pending cho mỗi khóa hoặc thực thể. Nếu consumer chậm, nó có thể bỏ qua nhiều trạng thái trung gian và nhận trạng thái gần nhất.

### Khi nào keep-latest phù hợp?

- UI chỉ cần vị trí hiện tại của một thiết bị, không cần mọi vị trí trung gian.
- Dashboard cần giá trị gauge mới nhất như CPU utilization hoặc nhiệt độ hiện tại.
- Một tác vụ render chỉ cần cấu hình mới nhất; render theo từng phiên bản cũ đã trở nên vô ích.
- Đồng bộ trạng thái có thể tái tạo từ snapshot mới nhất, với điều kiện snapshot đầy đủ.

### Khi nào không phù hợp?

- Giao dịch, lệnh và sự kiện kiểm toán phải được xử lý đầy đủ.
- Delta/incremental update cần áp dụng lần lượt; bỏ một delta có thể làm trạng thái sai.
- Sự kiện mang ý nghĩa lịch sử hoặc dùng để tính tổng chính xác.
- Một token chứa side effect phải thực hiện đúng theo từng lần phát.

Ví dụ, nếu trạng thái tài khoản được gửi dưới dạng snapshot đầy đủ (`balance=100`, sau đó `balance=120`), giữ snapshot mới nhất có thể hợp lý. Nếu dữ liệu là hai lệnh `deposit(100)` và `withdraw(20)`, giữ lại mỗi lệnh cuối sẽ làm mất một phần lịch sử và cho kết quả sai.

### Keep latest theo khóa

Trong một luồng có nhiều thiết bị, chỉ giữ một slot toàn cục có thể khiến cập nhật của thiết bị này ghi đè thiết bị khác. Khi đó phải giữ **latest per key**, ví dụ một slot cho mỗi `sensorId` hoặc `deviceId`. Điều này làm tăng số slot theo số khóa; cần giới hạn số khóa hoạt động, thời gian sống và cách dọn trạng thái của thiết bị đã ngừng gửi.

## 6. Error: báo lỗi khi không thể tiếp nhận token

Với chính sách **error**, thao tác enqueue thất bại khi buffer đầy và hệ thống phát tín hiệu lỗi rõ ràng. Có hai phạm vi cần phân biệt:

1. **Từ chối một lần ghi:** caller nhận kết quả thất bại và có thể quyết định chờ, retry có giới hạn, ghi sang nơi lưu trữ khác hoặc trả lỗi cho request hiện tại. Consumer và các token đã xếp hàng vẫn tiếp tục hoạt động.
2. **Làm hỏng stream/pipeline:** overflow được xem là lỗi terminal; luồng phát tín hiệu lỗi và dừng theo semantics của framework. Các token đang buffer có thể bị giữ, được drain hoặc bị hủy tùy chính sách shutdown.

Hai hành vi này không tương đương. API queue `offer()` trả `false` chỉ cho biết token không được nhận; nó không tự phát `onError` và không tự dừng consumer. Ngược lại, `onError` trong Reactive Streams là tín hiệu kết thúc subscription, không phải một thông báo lỗi thông thường rồi stream tiếp tục.

### Khi nào nên chọn error?

- Overflow cho thấy sizing hoặc giới hạn tải đã bị vi phạm và cần can thiệp.
- Không được phép mất dữ liệu, nhưng producer cũng không thể chờ an toàn.
- Muốn từ chối sớm để caller điều chỉnh tải hoặc trả trạng thái overload.
- Dữ liệu vượt giới hạn cho thấy cấu hình, hợp đồng hoặc giả định hệ thống không còn đúng.

Thông báo lỗi nên có mã nguyên nhân hữu hạn như `BUFFER_FULL`, `OVERLOADED` hoặc `CAPACITY_EXCEEDED`; có thể kèm queue/edge và thời điểm. Tránh đưa payload nhạy cảm hoặc định danh từng record thành nhãn metrics.

## 7. Ước lượng khi nào buffer sẽ đầy

Gọi:

- `K`: capacity của buffer (token).
- `q0`: occupancy hiện tại.
- `λ`: tốc độ token đi vào (token/giây).
- `μ`: tốc độ token được consumer lấy ra (token/giây).

Nếu tốc độ ổn định và `λ > μ`, occupancy tăng gần theo:

\[
q(t) = q_0 + (\lambda - \mu)t
\]

Thời gian ước lượng để buffer đầy:

\[
t_{full} = \frac{K-q_0}{\lambda-\mu}
\]

Ví dụ: capacity `K=600`, hiện có `q0=150`, producer phát `1200 token/s`, consumer xử lý `900 token/s`:

\[
t_{full}=\frac{600-150}{1200-900}=1.5\ \text{giây}
\]

Nếu tải giữ nguyên, buffer sẽ đầy sau khoảng 1,5 giây. Tại thời điểm đó, chính sách overflow quyết định producer chờ, token bị drop, giá trị cũ bị thay thế hay thao tác ghi báo lỗi.

### Buffer lớn chỉ hấp thụ burst, không sửa được chênh lệch dài hạn

Nếu `λ > μ` kéo dài, tăng capacity chỉ làm chậm thời điểm đầy. Nó không làm consumer xử lý nhanh hơn và không ngăn backlog tiếp tục tăng. Muốn hệ thống ổn định lâu dài, cần một hoặc nhiều cách:

- Giảm tốc producer hoặc giới hạn admission.
- Tăng năng lực consumer hoặc số worker nếu công việc có thể song song an toàn.
- Giảm chi phí mỗi token, batch hoặc loại bỏ phép tính không cần thiết.
- Chọn drop/keep-latest nếu nghiệp vụ cho phép mất dữ liệu.
- Lưu bền vững và xử lý theo tốc độ có thể kiểm soát nếu cần giữ toàn bộ sự kiện.

### Sizing theo burst

Giả sử producer có thể vượt consumer `300 token/s` trong một burst kéo dài `4 giây`. Phần capacity cần thêm để hấp thụ burst xấp xỉ:

\[
K_{burst} \ge (\lambda_{peak}-\mu)\times T_{burst}
=300\times4=1200\ \text{token}
\]

Đây là capacity bổ sung so với occupancy nền, chưa tính headroom, kích thước token, biến động thời gian xử lý và nhiều burst liên tiếp. Capacity nên được chọn theo phân phối tải và memory budget thực tế, không chỉ dựa vào tốc độ trung bình.

### Little's Law và thời gian chờ

Trong một hệ thống ổn định, với lưu lượng **được chấp nhận và hoàn tất ổn định**, định luật Little liên hệ số phần tử trung bình trong hệ thống `L`, throughput `λ_eff` và thời gian lưu lại trung bình `W`:

\[
L=\lambda_{eff}W
\]

Nếu throughput được chấp nhận là `900 token/s` và trung bình có `1800 token` đang nằm trong queue + xử lý, thời gian lưu lại trung bình xấp xỉ `2 giây`. Không dùng tốc độ đến thô `λ` thay cho `λ_eff` khi có drop; những token bị loại không đi hết hệ thống.

## 8. So sánh tác động tới dữ liệu và vận hành

| Tiêu chí | Wait/backpressure | Drop-newest | Drop-oldest | Keep latest | Error |
| --- | --- | --- | --- | --- | --- |
| Giữ mọi token | Có thể, nếu upstream dừng/giữ được dữ liệu | Không | Không | Không | Không nhận token gây overflow |
| Ưu tiên dữ liệu mới | Không trực tiếp | Thấp | Cao hơn | Rất cao với trạng thái pending | Không có thứ tự ưu tiên |
| Độ trễ khi quá tải | Tăng | Queue cũ vẫn có thể trễ | Giới hạn theo backlog còn lại | Thường thấp cho trạng thái mới nhất | Caller nhận lỗi nhanh |
| Áp lực ngược upstream | Có | Không nhất thiết | Không nhất thiết | Không nhất thiết | Từ chối/error có thể khiến caller giảm tải |
| Nguy cơ mất dữ liệu | Thấp nếu flow control đúng | Cao | Cao | Có chủ đích | Token overflow bị từ chối |
| Rủi ro deadlock do chờ | Có | Thấp hơn | Thấp hơn | Thấp hơn | Không do enqueue chờ |
| Trường hợp tiêu biểu | Lệnh, giao dịch, sự kiện cần đủ | Bảo vệ backlog đã nhận | Luồng ưu tiên dữ liệu mới | Snapshot, gauge, trạng thái hiện tại | Quá tải cần fail-fast |

### Một quyết định theo ngữ nghĩa dữ liệu

| Loại dữ liệu | Chính sách thường cân nhắc | Điều kiện |
| --- | --- | --- |
| Lệnh thanh toán/chuyển tiền | Wait có kiểm soát, durable queue hoặc error/reject | Không drop; cần idempotency và xác nhận giao nhận. |
| Log kiểm toán | Durable buffer hoặc wait; error nếu không thể bảo toàn | Không dùng keep-latest vì mất lịch sử. |
| Telemetry dạng snapshot | Keep latest hoặc drop-oldest | Mỗi token mô tả trạng thái đầy đủ, không phải delta. |
| Sự kiện đếm tăng (`increment`) | Wait/durable queue hoặc batch chính xác | Drop một increment làm sai tổng. |
| Preview/render UI | Keep latest | Kết quả cũ không còn giá trị sau khi có input mới. |
| Batch xử lý có SLA rõ | Wait có deadline hoặc error | Cần quy định timeout và cách retry. |

Đừng chọn chính sách chỉ dựa vào throughput. Hãy xác định **mất một token có làm thay đổi kết quả nghiệp vụ không** và **consumer cần lịch sử hay chỉ trạng thái hiện tại**.

## 9. Deadlock và các rủi ro khi chọn chờ

Chờ khi buffer đầy có thể tạo một vòng phụ thuộc tài nguyên. Xét hai process `A` và `B` với hai queue hữu hạn:

```mermaid
flowchart LR
    A["Process A"] -->|"Queue A→B đầy"| Q1["Channel A→B"]
    Q1 --> B["Process B"]
    B -->|"Queue B→A đầy"| Q2["Channel B→A"]
    Q2 --> A
```

Giả sử cả hai process đều thực hiện `write()` trước rồi mới `read()`. Khi cả hai queue đã đầy, `A` chờ chỗ trống ở `A→B`, còn `B` chờ chỗ trống ở `B→A`. Nếu không process nào đi tới thao tác đọc để giải phóng queue, cả hai không thể tiến triển. Đây là deadlock do bounded buffer và thứ tự thao tác.

### Các tình huống dễ gây deadlock hoặc starvation

- **Blocking trong cùng thread pool:** tất cả worker bị block khi enqueue, trong khi consumer cần một worker trong chính pool đó.
- **Event-loop bị block:** producer block trên event loop và ngăn callback consumer chạy.
- **Chu trình bounded queue:** mỗi process giữ một tài nguyên/queue và chờ tài nguyên/queue kế tiếp.
- **Giữ lock khi chờ:** producer giữ mutex trong lúc chờ capacity; consumer cần mutex đó để lấy token.
- **Retry không giới hạn:** producer liên tục retry tức thời, chiếm worker và làm consumer khó có tài nguyên chạy.

### Cách giảm rủi ro

1. Không giữ lock hoặc transaction lâu trong lúc chờ queue.
2. Tránh blocking trên event loop và worker duy nhất chịu trách nhiệm drain queue.
3. Phân tích chu trình producer-consumer, thứ tự read/write và capacity tối thiểu.
4. Dùng asynchronous backpressure hoặc semaphore/admission control khi phù hợp.
5. Đặt timeout và chính sách overload rõ ràng; timeout phải dẫn tới hành vi có thể quan sát, không âm thầm bỏ dữ liệu.
6. Nếu retry, dùng backoff có giới hạn và idempotency khi có side effect.

**Chờ an toàn khi producer có thể nhường quyền và consumer vẫn có tài nguyên để tiến triển.** Nếu không chứng minh được điều đó, chọn chờ đơn thuần có thể biến quá tải thành deadlock.

## 10. Hiện thực các chính sách bằng Java

`BlockingQueue` là abstraction hữu ích cho producer-consumer giữa các thread. Với `ArrayBlockingQueue`, capacity được giới hạn rõ. Một số thao tác quan trọng:

| API | Khi queue đầy |
| --- | --- |
| `put(item)` | Chờ cho tới khi có chỗ hoặc thread bị interrupt. |
| `offer(item)` | Trả `false` ngay, không chờ. |
| `offer(item, timeout, unit)` | Chờ tối đa timeout; trả `false` nếu vẫn không có chỗ. |
| `add(item)` | Ném `IllegalStateException` nếu không thể thêm. |

### Wait, drop-newest và error

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class QueueOverflowPolicies {
    static void publishWait(BlockingQueue<String> queue, String item)
            throws InterruptedException {
        queue.put(item); // Chờ đến khi queue có chỗ.
    }

    static boolean publishDropNewest(BlockingQueue<String> queue, String item) {
        return queue.offer(item); // false: bỏ item mới đến.
    }

    static boolean publishWaitWithTimeout(BlockingQueue<String> queue,
                                          String item,
                                          long timeoutMillis)
            throws InterruptedException {
        return queue.offer(item, timeoutMillis, TimeUnit.MILLISECONDS);
    }

    static void publishOrFail(BlockingQueue<String> queue, String item) {
        if (!queue.offer(item)) {
            throw new IllegalStateException("BUFFER_FULL");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);
        queue.add("A");
        queue.add("B");

        System.out.println(publishDropNewest(queue, "C")); // false
        System.out.println(queue); // [A, B]

        System.out.println(queue.take()); // A, giải phóng một slot
        System.out.println(publishDropNewest(queue, "C")); // true
        System.out.println(queue); // [B, C]
    }
}
```

`publishWait` cần một consumer chạy độc lập để giải phóng queue. `publishDropNewest` cho caller biết token có được nhận hay không; nếu caller bỏ qua giá trị `false`, dữ liệu vẫn bị mất nhưng hệ thống khó quan sát. `publishOrFail` biến overflow thành lỗi của thao tác ghi; caller cần bắt và xử lý theo hợp đồng.

### Keep-latest bằng mailbox một slot

Một mailbox latest-only giữ tối đa một giá trị đang chờ. `publish()` thay thế giá trị cũ nếu consumer chưa lấy; `take()` chờ khi chưa có giá trị. Tất cả thao tác trên trạng thái đều được đồng bộ:

```java
import java.util.Objects;

public final class LatestMailbox<T> {
    private T latest;
    private boolean available;

    public synchronized void publish(T value) {
        latest = Objects.requireNonNull(value);
        available = true;
        notifyAll();
    }

    public synchronized T take() throws InterruptedException {
        while (!available) {
            wait();
        }
        T result = latest;
        latest = null;
        available = false;
        return result;
    }
}
```

Nếu producer publish `A`, rồi `B`, rồi `C` trước khi consumer gọi `take()`, consumer nhận `C`. Nếu consumer lấy `A` trước khi `B` đến, nó nhận `A`; `B` sau đó trở thành giá trị pending và có thể tiếp tục bị thay thế. Đây là semantics **latest pending value**, không phải bảo đảm consumer chỉ nhìn thấy giá trị cuối cùng của toàn bộ vòng đời hệ thống.

### Drop-oldest trên queue nhiều slot

Nếu muốn giữ `K` phần tử gần nhất thay vì chỉ một slot, có thể thực hiện thao tác “loại đầu, thêm cuối” trong một vùng đồng bộ:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public final class RecentBuffer<T> {
    private final int capacity;
    private final Deque<T> queue = new ArrayDeque<>();

    public RecentBuffer(int capacity) {
        if (capacity <= 0) throw new IllegalArgumentException("capacity");
        this.capacity = capacity;
    }

    public synchronized boolean publish(T value) {
        if (value == null) throw new NullPointerException("value");
        if (queue.size() == capacity) {
            queue.removeFirst(); // Drop-oldest.
        }
        queue.addLast(value);
        return true;
    }

    public synchronized T poll() {
        return queue.pollFirst();
    }
}
```

Vì cả thao tác kiểm tra capacity, loại token cũ và thêm token mới đều nằm trong cùng synchronized method, producer/consumer không xen vào giữa chuỗi cập nhật đó. Mã là ví dụ tối giản; production cần quy định thêm hành vi khi đóng buffer, giá trị rỗng, interruption và quan sát số token bị loại.

## 11. Reactive Streams: demand thay cho việc đẩy vô hạn

Trong Reactive Streams, subscriber báo nhu cầu bằng `Subscription.request(n)`. Publisher tuân thủ demand chưa sử dụng và chỉ phát tối đa số `onNext` tương ứng. Đây là một cách **điều tiết luồng hợp tác**: downstream cho biết mình có thể nhận bao nhiêu phần tử, thay vì producer luôn đẩy dữ liệu vào một queue vô hạn.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: request(2)
    P-->>S: onNext(A)
    P-->>S: onNext(B)
    Note over P,S: Demand hiện tại đã dùng hết
    S->>P: request(1)
    P-->>S: onNext(C)
```

`request(n)` không giống `put()` chặn: subscriber phát tín hiệu nhu cầu, publisher điều chỉnh việc giao dữ liệu theo giao thức. Nó cũng không tự đảm bảo mọi operator nội bộ không có prefetch hoặc buffer. Một pipeline vẫn cần kiểm tra capacity, concurrency và chính sách overflow của từng stage.

### Buffer, drop, latest và error trong stream

Các thư viện Reactive Streams có thể cung cấp operator để buffer, drop hoặc chỉ giữ giá trị mới nhất. Tên API và chi tiết semantics phụ thuộc thư viện; khi dùng cần xác minh:

- Drop phần tử **đầu vào mới** hay loại phần tử **đang chờ cũ nhất**?
- Keep-latest áp dụng toàn stream hay latest theo key/inner stream?
- Khi buffer đầy, có phát metric/hook để đếm phần tử bị loại không?
- Overflow error làm hỏng subscription hay chỉ từ chối một lần phát?
- Operator có prefetch và buffer nội bộ bao nhiêu phần tử?
- Cancellation có giải phóng buffer và tác vụ upstream không?

Trong Reactive Streams chuẩn, `onError` và `onComplete` là tín hiệu terminal của subscription. Nếu một record sai hợp đồng cần được từ chối nhưng stream vẫn tiếp tục, có thể biểu diễn lỗi đó thành **một giá trị kết quả** như `Accepted<T>`/`Rejected<T>` hoặc dùng nhánh xử lý lỗi cấp phần tử của thư viện. Không nên phát `onError` cho mọi bản ghi bị drop nếu ý định là tiếp tục luồng.

### Backpressure không đồng nghĩa drop

Backpressure đúng nghĩa cố gắng làm upstream giảm tốc hoặc chỉ phát theo demand. Drop/keep-latest là chính sách **mất dữ liệu có chủ đích** khi không thể hoặc không muốn giữ toàn bộ token. Error là cách làm cho quá tải trở thành thất bại có thể quan sát. Ba lựa chọn có thể cùng tồn tại trong các ranh giới khác nhau của một pipeline, nhưng cần công bố semantics cho consumer.

## 12. Đóng pipeline, EOS và dữ liệu còn trong buffer

Overflow policy không phải chính sách duy nhất cần xác định cho queue. Khi pipeline dừng bình thường, bị hủy hoặc gặp lỗi, các token còn chờ phải được xử lý theo một quy tắc rõ.

| Sự kiện | Câu hỏi cần trả lời |
| --- | --- |
| **End-of-stream bình thường** | Có drain hết token đã nhận trước khi báo hoàn tất không? |
| **Graceful shutdown** | Ngừng nhận token mới rồi chờ consumer xử lý hết queue trong thời hạn nào? |
| **Timeout khi drain** | Nếu hết thời hạn mà vẫn còn token, lưu bền vững, drop có ghi nhận hay báo lỗi? |
| **Cancellation** | Có bỏ token pending và truyền hủy về upstream không? |
| **Lỗi terminal** | Token đã buffer được drain, giữ lại để replay hay bị bỏ theo chính sách? |

Ví dụ, hệ thống xử lý đơn hàng thường cần drain các lệnh đã chấp nhận trước khi shutdown; một pipeline render preview có thể bỏ các yêu cầu cũ khi người dùng rời màn hình. Nếu không định nghĩa rõ, một queue có thể chứa dữ liệu nhưng không còn consumer nào đọc, hoặc producer tiếp tục chờ mãi vì consumer đã dừng.

### Không dùng trạng thái queue rỗng để suy ra EOS

Queue rỗng chỉ có nghĩa **hiện tại không có token đang chờ**. Producer có thể phát token mới sau đó. EOS là tín hiệu riêng cho biết nguồn đã kết thúc theo hợp đồng. Nếu dùng `null` làm sentinel, phải bảo đảm `null` không phải dữ liệu hợp lệ; nhiều queue Java còn không cho phép `null`.

## 13. Retry, lưu bền vững và bảo toàn dữ liệu

Nếu token không được nhận vì buffer đầy, retry có thể là một lựa chọn, nhưng cần phân biệt nguyên nhân và nơi giữ dữ liệu:

- **Retry tức thời vô hạn** thường làm tình trạng quá tải tệ hơn vì producer liên tục thử lại và chiếm CPU.
- **Retry có backoff và giới hạn** có thể hữu ích khi consumer chỉ tạm thời chậm; cần có deadline và nơi giữ token trong lúc chờ.
- **Durable queue/broker** có thể lưu token ra đĩa hoặc dịch vụ ngoài để hấp thụ chênh lệch thời gian dài hơn, nhưng vẫn cần quota, retention, xử lý đầy đĩa và consumer lag.
- **Idempotency/deduplication** cần thiết nếu producer không biết lần ghi trước đã được nhận hay chưa và gửi lại cùng một sự kiện.

Không thể gọi một chính sách là “không mất dữ liệu” chỉ vì nó dùng retry. Cần biết token đã được xác nhận ở thời điểm nào, khi nào producer có thể xóa bản sao, và hệ thống xử lý ra sao nếu crash giữa ghi queue và xác nhận.

### Admission control

Một lựa chọn khác là từ chối công việc ngay từ ranh giới tiếp nhận trước khi nó đi sâu vào graph. Ví dụ, API có thể trả `429 Too Many Requests` hoặc `503 Service Unavailable` theo hợp đồng HTTP khi hệ thống đã đạt giới hạn. Đây là **từ chối admission**, khác với việc drop âm thầm một token đã được chấp nhận vào pipeline.

Admission control có thể kết hợp với retry-after, quota theo tenant và giới hạn số request đang xử lý. Nếu caller retry, cần backoff và jitter để nhiều producer không đồng loạt gửi lại cùng lúc.

## 14. Quan sát và cảnh báo overflow

Mọi chính sách cần có metrics để biết hệ thống đang chờ, loại dữ liệu hay từ chối công việc. Các chỉ số hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `buffer_occupancy{edge}` | Số token đang chờ trên cạnh. |
| `buffer_capacity{edge}` | Capacity được cấu hình. |
| `buffer_utilization{edge}` | Tỷ lệ occupancy/capacity. |
| `buffer_wait_seconds{edge}` | Thời gian producer phải chờ capacity. |
| `dropped_records_total{edge,policy}` | Số token bị drop theo chính sách. |
| `overwritten_records_total{edge}` | Số token cũ bị thay thế bởi keep-latest. |
| `overflow_errors_total{edge}` | Số lần ghi bị từ chối hoặc stream fail do overflow. |
| `consumer_lag_seconds{edge}` | Độ trễ dữ liệu chờ xử lý, nếu có timestamp phù hợp. |

Nên cảnh báo khi occupancy duy trì gần capacity, thời gian chờ tăng, drop/error tăng hoặc consumer lag vượt SLA. Một lần queue đầy ngắn có thể chỉ là burst; queue đầy liên tục thường cho thấy throughput hoặc sizing không phù hợp.

Tránh dùng `eventId`, `userId`, `deviceId` hoặc nội dung token làm label metrics vì cardinality có thể tăng không giới hạn. Dùng tên edge hữu hạn, tên policy và mã nguyên nhân chuẩn hóa. Nếu cần điều tra một bản ghi cụ thể, dùng log/trace có quyền truy cập và retention phù hợp.

## 15. Quy trình chọn overflow policy

Trước khi chọn, hãy trả lời các câu hỏi sau:

1. **Token mang ý nghĩa gì?** Lệnh, sự kiện lịch sử, delta, snapshot hay giá trị tạm thời?
2. **Có được phép mất token không?** Nếu không, loại drop và keep-latest.
3. **Producer có thể dừng không?** Nếu có, wait/demand là lựa chọn; nếu không, cần durable buffer hoặc từ chối admission.
4. **Consumer có thể chậm bao lâu?** Dùng burst profile, queue capacity và deadline để sizing.
5. **Chờ có an toàn không?** Kiểm tra event loop, thread pool, lock và chu trình queue.
6. **Khi quá tải cần tiếp tục hay fail-fast?** Xác định phạm vi error: một lần ghi hay toàn stream.
7. **Dữ liệu cần thứ tự nào?** FIFO, latest per key hay cho phép kết quả ngoài thứ tự?
8. **Làm sao biết policy đang kích hoạt?** Đếm wait/drop/overwrite/error và theo dõi queue depth.

### Ma trận quyết định nhanh

| Điều kiện nghiệp vụ | Lựa chọn khởi đầu |
| --- | --- |
| Mọi sự kiện phải được xử lý và upstream có thể dừng | Wait/backpressure, kèm timeout và giới hạn tài nguyên. |
| Mọi sự kiện phải được xử lý nhưng upstream không thể dừng | Durable queue hoặc admission control; error khi không thể bảo toàn. |
| Giữ backlog đã nhận, token mới có thể bỏ | Drop-newest và ghi nhận số lượng bị loại. |
| Ưu tiên dữ liệu mới, token cũ chưa xử lý có thể bỏ | Drop-oldest. |
| Chỉ cần trạng thái gần nhất cho từng thực thể | Keep-latest/conflation theo key. |
| Overflow cho thấy cấu hình sai hoặc không được phép tiếp nhận | Error/reject rõ ràng. |

Đây là điểm xuất phát. Cần xác nhận bằng workload thực tế, semantics của thư viện và hợp đồng với consumer.

## 16. Bài tập tự kiểm tra

**Câu 1.** Queue capacity 3 đang chứa `[A, B, C]`. Với drop-newest khi nhận `D`, queue còn gì?

**Đáp án:** `D` bị từ chối; queue vẫn là `[A, B, C]`.

**Câu 2.** Cùng trạng thái `[A, B, C]`, với drop-oldest khi nhận `D`, queue còn gì?

**Đáp án:** `A` bị loại, `D` được thêm vào cuối; queue trở thành `[B, C, D]`.

**Câu 3.** Một UI chỉ cần vị trí mới nhất của thiết bị. Vì sao keep-latest có thể hợp lý hơn wait?

**Đáp án:** Các vị trí cũ chưa hiển thị nhanh chóng mất giá trị; giữ snapshot mới nhất giảm độ trễ và tránh backlog. Điều này chỉ đúng nếu mỗi token là snapshot đầy đủ, không phải delta cần áp dụng tuần tự.

**Câu 4.** Producer phát `1200 token/s`, consumer xử lý `900 token/s`, capacity `600`, occupancy ban đầu `150`. Bao lâu buffer đầy theo giả định tốc độ ổn định?

**Đáp án:** `(600 - 150) / (1200 - 900) = 1,5 giây`.

**Câu 5.** Tại sao không nên gọi `BlockingQueue.put()` trên event-loop thread?

**Đáp án:** Nếu queue đầy, event loop bị chặn và có thể không chạy được callback consumer cần thiết để giải phóng queue. Điều này gây thread starvation hoặc deadlock. Nên dùng cơ chế async/demand hoặc worker dành riêng cho blocking.

**Câu 6.** Subscriber gọi `request(2)`. Có thể hiểu là publisher sẽ drop mọi phần tử thứ ba không?

**Đáp án:** **Không.** `request(2)` báo nhu cầu nhận tối đa hai phần tử theo giao thức. Publisher cần tuân thủ demand; drop là một overflow policy riêng, không phải ý nghĩa của request.

**Câu 7.** Một lệnh thanh toán bị drop vì queue đầy. Có thể retry bằng cách tạo một lệnh mới với ID mới không?

**Đáp án:** Không nên. Cần giữ định danh/idempotency key của cùng một thao tác để tránh xử lý trùng nếu lần gửi trước thực tế đã được nhận nhưng phản hồi bị mất. Cần xác minh trạng thái nhận và retry theo hợp đồng.

## Ghi nhớ

- **Wait/backpressure** giữ token bằng cách điều tiết producer; cần bảo đảm producer có thể chờ an toàn và consumer còn tài nguyên để tiến triển.
- **Drop-newest** bỏ token vừa đến; **drop-oldest** loại token cũ nhất đang chờ để nhận token mới.
- **Keep-latest** thay giá trị pending cũ bằng snapshot mới; chỉ phù hợp khi trạng thái mới nhất đủ thay thế các trạng thái trung gian.
- **Error** phải xác định rõ là từ chối một lần ghi hay kết thúc cả stream; `onError` là tín hiệu terminal trong Reactive Streams.
- **Capacity lớn chỉ hấp thụ burst.** Nếu tốc độ đến dài hạn lớn hơn tốc độ xử lý, backlog vẫn tăng.
- **Chờ có thể gây deadlock/starvation** nếu block event loop, chiếm hết worker hoặc tạo vòng chờ bounded queue.
- **Đóng pipeline, retry, lưu bền vững và metrics** là phần của hợp đồng điều tiết, không phải chi tiết phụ.

Khi buffer đầy, hãy quyết định dựa trên câu hỏi **token nào phải được giữ, token nào được phép mất và ai chịu trách nhiệm giảm tải**. Khi ba điều đó được ghi rõ trên từng cạnh dataflow, overflow trở thành một hành vi có thể dự đoán, kiểm thử và vận hành.
