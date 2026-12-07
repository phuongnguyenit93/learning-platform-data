# Chờ đủ đầu vào và xử lý chênh lệch tốc độ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích điều kiện **sẵn sàng (readiness)** của operator và cách một nút kết hợp đợi đủ đầu vào theo tag, khóa hoặc cửa sổ.
- Phân biệt `join`, `zip`, `combineLatest`, `merge` và `aggregate`, lựa chọn phép kết hợp phù hợp với ý nghĩa dữ liệu.
- Phân tích điều gì xảy ra khi **producer nhanh hơn consumer**, khi một nhánh chậm hơn các nhánh khác hoặc khi dữ liệu đến không đều.
- Thiết kế buffer có giới hạn, backpressure, điều tiết tốc độ, giới hạn concurrency và chính sách xử lý khi queue đầy.
- Hiểu trade-off giữa throughput, latency, bộ nhớ, tính đầy đủ dữ liệu và thứ tự sự kiện.
- Hiện thực ví dụ kết hợp future hữu hạn bằng `CompletableFuture` và pipeline producer-consumer có backpressure bằng Java.
- Xác định cách xử lý timeout, dữ liệu trễ, lỗi một nhánh, cancellation và quan sát backlog trong hệ thống streaming.

Trong **Dataflow Programming**, một operator chỉ có thể thực hiện phép tính khi dữ liệu cần thiết đã sẵn sàng. Khi nhiều nhánh cùng cấp dữ liệu cho một nút, hệ thống phải biết **cần chờ những đầu vào nào và đầu vào nào thuộc cùng một lần tính toán**. Khi tốc độ các nhánh khác nhau, dữ liệu có thể phải đợi trong buffer. Nếu producer phát nhanh hơn consumer trong thời gian dài, hàng đợi tăng, độ trễ tăng và cuối cùng có thể cạn bộ nhớ. Bài học này kết nối hai vấn đề: **điều kiện kết hợp dữ liệu** và **điều tiết tốc độ giữa các bước xử lý**.

## 1. Khi nào một operator đã đủ đầu vào?

Xét phép tính giá cuối cùng:

\[
total = subtotal + shipping
\]

`subtotal` và `shipping` được tính ở hai nhánh độc lập. Operator `Total` chỉ có thể chạy khi đã nhận được **cả hai giá trị thuộc cùng một đơn hàng và cùng phiên bản tính toán**.

```mermaid
flowchart LR
    ORDER["Order"] --> PRICE["Tính tiền hàng"]
    ORDER --> DELIVERY["Tính phí giao"]
    PRICE --> TOTAL["Total: chờ đủ hai đầu vào"]
    DELIVERY --> TOTAL
    TOTAL --> RESULT["Kết quả"]
```

Nếu `Price` phát `subtotal(O-101)` nhưng `Delivery` chưa phát `shipping(O-101)`, nút `Total` chưa sẵn sàng cho đơn `O-101`. Trong lúc đó, nút vẫn có thể sẵn sàng cho `O-102` nếu hai kết quả của đơn này đã có đủ. Như vậy, readiness có thể được xét **riêng theo từng tag/khóa**, thay vì khóa cả operator cho đến khi mọi dữ liệu của mọi đơn đến.

### 1.1. Điều kiện sẵn sàng theo cổng

Với một operator có các cổng đầu vào `A`, `B`, `C`, điều kiện kích hoạt có thể là:

| Quy tắc | Điều kiện | Ví dụ |
| --- | --- | --- |
| **All required inputs** | Có token ở mọi cổng bắt buộc | `Price` và `Shipping` đều có kết quả |
| **Any input** | Chỉ cần một cổng có token | `Merge` chuyển tiếp phần tử đầu tiên đến |
| **Selected branch** | Có token từ nhánh được chọn, các nhánh khác không cần có | `if/else` rồi conditional merge |
| **Count-based** | Đủ `N` token hoặc đủ số phần tử theo hợp đồng | Chờ 3 shard trả kết quả |
| **Window/condition-based** | Đủ dữ liệu của cửa sổ hoặc nhận tín hiệu đóng | Tổng hợp sự kiện trong một phút |
| **Latest-value** | Có giá trị hiện tại của mọi nguồn được yêu cầu | Kết hợp nhiệt độ và độ ẩm mới nhất |

**Có token ở mọi cổng chưa chắc đã đủ để kết hợp đúng.** Các token còn phải thỏa điều kiện tương thích: cùng `requestId`, `orderId/version`, cùng cửa sổ hoặc cùng phần tử theo quy tắc nghiệp vụ.

### 1.2. Readiness không đồng nghĩa chạy ngay

Khi operator đã đủ đầu vào, runtime có thể đưa nó vào hàng đợi sẵn sàng. Việc thực thi còn phụ thuộc:

- Thread hoặc worker có sẵn hay không.
- Giới hạn số tác vụ đồng thời.
- Kết nối mạng, CPU, bộ nhớ và quota của dịch vụ ngoài.
- Độ ưu tiên hoặc chính sách lập lịch.
- Các tác vụ trước đó có đang giữ tài nguyên mà operator cần không.

Do đó cần phân biệt:

1. **Data-ready:** dữ liệu phù hợp đã có.
2. **Scheduled:** runtime đã xếp tác vụ vào lịch thực thi.
3. **Running:** tác vụ đang sử dụng tài nguyên.
4. **Completed:** tác vụ đã tạo kết quả hoặc kết thúc lỗi.

Nếu chỉ đo số operator đang chạy, ta không thấy được bao nhiêu operator đã sẵn sàng nhưng đang chờ worker. Nếu chỉ đo số token trong queue, ta cũng chưa biết token nào đang chờ một đầu vào ghép cặp.

## 2. Các phép kết hợp luồng thường gặp

Những operator có nhiều đầu vào có ngữ nghĩa khác nhau. Chọn sai phép kết hợp có thể làm mất dữ liệu, ghép nhầm phần tử hoặc khiến luồng chờ mãi.

### 2.1. Join theo khóa/tag

`Join` kết hợp các kết quả có quan hệ với nhau theo khóa hoặc tag:

```text
Price:  (O-101, 120000), (O-102, 80000)
Risk:   (O-102, LOW),    (O-101, HIGH)

Join:
  O-101 -> (120000, HIGH)
  O-102 -> (80000, LOW)
```

Join phải giữ tạm kết quả đến trước trong khi chờ phần còn lại. Nó cần chính sách khi một phía không bao giờ đến: timeout, kết quả thiếu, retry, dead-letter hoặc đóng phiên.

### 2.2. Zip theo vị trí

`Zip` ghép phần tử thứ `i` của luồng A với phần tử thứ `i` của luồng B:

```text
A: A0, A1, A2, A3
B: B0, B1, B2

Zip:
   (A0, B0)
   (A1, B1)
   (A2, B2)
```

Luồng kết quả thường chỉ có số phần tử bằng luồng ngắn hơn nếu zip kết thúc khi một nguồn hoàn tất. Một số thư viện có biến thể khác, nên phải đọc rõ hợp đồng. Zip phù hợp khi hai luồng đã được đồng bộ theo vị trí, ví dụ hai mảng cùng index. Nó không tự bảo đảm hai phần tử ở cùng vị trí thuộc cùng đối tượng nghiệp vụ nếu nguồn có thể bỏ, lặp hoặc sắp xếp lại sự kiện.

### 2.3. Combine latest

`combineLatest` phát kết quả khi có thay đổi ở một nguồn, sử dụng **giá trị mới nhất đã biết của mỗi nguồn**:

```text
Temperature: 20, 21, 22
Humidity:    50,     55

Khi đã có giá trị ban đầu ở cả hai:
  (20, 50)
  (21, 50)
  (22, 50)
  (22, 55)
```

Thứ tự thực tế tùy thời điểm phát. `combineLatest` thường phù hợp với dashboard hoặc trạng thái tổng hợp, nơi muốn kết hợp snapshot mới nhất. Nó không phải phép join lịch sử theo khóa: cùng một output có thể dùng giá trị humidity đã tồn tại từ trước.

### 2.4. Merge/union

`Merge` đưa phần tử từ nhiều nguồn vào một luồng đầu ra khi từng phần tử đến:

```text
A: A1 -------- A2 ----
B: ---- B1 -------- B2

Merge (một thứ tự có thể xảy ra):
   A1, B1, A2, B2
```

Merge không đợi mỗi nguồn phát một phần tử tương ứng. Thứ tự đầu ra giữa các nguồn thường phụ thuộc lịch đến và lập lịch. Nếu cần thứ tự nghiệp vụ, phải bổ sung khóa, sequence hoặc một bước tái sắp xếp.

### 2.5. Aggregate/window

`Aggregate` gom nhiều phần tử thành một kết quả theo nhóm hoặc cửa sổ:

```text
Events: E1, E2, E3, E4, ...
Window 10:00-10:01 -> count=120
Window 10:01-10:02 -> count=98
```

Operator phải biết **khi nào cửa sổ hoàn tất**. Với batch hữu hạn, tín hiệu hoàn tất nguồn có thể đóng nhóm. Với streaming liên tục, thường cần thời gian sự kiện, watermark, trigger và chính sách dữ liệu đến trễ.

| Phép kết hợp | Quy tắc ghép | Có chờ nguồn chậm? | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| Join theo khóa | Cùng khóa/tag/phiên bản | Có, cho từng khóa | Ghép sai version hoặc giữ state mãi |
| Zip | Cùng vị trí/index | Có, theo cặp vị trí | Hai phần tử cùng index không tương ứng |
| Combine latest | Giá trị mới nhất mỗi nguồn | Chờ giá trị đầu tiên từ các nguồn bắt buộc | Kết quả trộn giá trị khác thời điểm |
| Merge | Bất kỳ nguồn nào phát | Không cần đợi nguồn khác | Thứ tự giữa nguồn không ổn định |
| Aggregate/window | Nhóm theo khóa/cửa sổ | Thường chờ trigger/điều kiện đóng | Cửa sổ không bao giờ đóng hoặc mất late data |

## 3. Join thực tế: ghép đúng dữ liệu và xử lý đầu vào thiếu

Xét hai dịch vụ xử lý đơn hàng:

```mermaid
flowchart LR
    SOURCE["OrderCreated"] --> PRICE["Tính giá"]
    SOURCE --> RISK["Chấm điểm rủi ro"]
    PRICE --> JOIN["Join theo orderId + version"]
    RISK --> JOIN
    JOIN --> DECIDE["Quyết định"]
```

Giả sử kết quả đến theo thứ tự:

| Thứ tự | Nhánh | Khóa | Kết quả |
| ---: | --- | --- | --- |
| 1 | Price | `(O-201, v1)` | `120000` |
| 2 | Price | `(O-202, v1)` | `80000` |
| 3 | Risk | `(O-202, v1)` | `LOW` |
| 4 | Risk | `(O-201, v1)` | `HIGH` |

Join phải phát hai cặp theo khóa, bất kể thứ tự đến. Dùng riêng `orderId` có thể chưa đủ nếu đơn có nhiều lần cập nhật; `version` giúp phân biệt kết quả thuộc phiên bản nào.

### 3.1. State của join

Một join đơn giản có thể lưu map:

```text
pendingPrice[(O-201,v1)] = 120000
pendingRisk[(O-202,v1)]  = LOW
```

Khi một phía đến:

1. Tìm phần tử đối ứng theo khóa.
2. Nếu đã có, xóa hai phần tử khỏi vùng chờ, phát kết quả kết hợp.
3. Nếu chưa có, giữ token hiện tại và chờ.
4. Khi có timeout hoặc tín hiệu kết thúc, xử lý các khóa chưa đủ theo chính sách.

State này phải được giới hạn và khôi phục đúng khi phân tán. Nếu một nhánh không bao giờ phát, join có thể giữ hàng triệu token không ghép được. Cần timeout/TTL, giới hạn số khóa chờ, metric về tuổi token và nhánh lỗi.

### 3.2. Timeout và kết quả từng phần

Không phải nghiệp vụ nào cũng yêu cầu đợi vô hạn:

| Chính sách | Hành vi | Ví dụ |
| --- | --- | --- |
| Fail fast | Một nhánh lỗi thì kết thúc join bằng lỗi | Kiểm tra an toàn bắt buộc |
| Timeout | Quá hạn thì phát lỗi hoặc kết quả thiếu | API chấm điểm không phản hồi |
| Partial result | Phát kết quả với cờ `riskPending` | Dashboard có thể cập nhật trước |
| Default/fallback | Dùng giá trị mặc định được nghiệp vụ chấp thuận | Phí giao hàng dự phòng |
| Retry | Yêu cầu lại nhánh thất bại trong giới hạn | Lỗi mạng tạm thời |
| Dead-letter | Đưa khóa không ghép được sang luồng xử lý riêng | Dữ liệu lỗi schema |

Fallback không được tự ý đặt. Ví dụ, nếu risk score thiếu, mặc định `LOW` có thể tạo quyết định sai; cần quy tắc nghiệp vụ cụ thể.

## 4. Chênh lệch tốc độ giữa producer và consumer

**Producer** tạo hoặc phát phần tử; **consumer** nhận và xử lý phần tử. Nếu producer nhanh hơn consumer, các phần tử chưa xử lý sẽ tích lũy trong buffer hoặc queue.

```mermaid
flowchart LR
    P["Producer: 1000 events/s"] --> Q["Queue / Buffer"]
    Q --> C["Consumer: 600 events/s"]
    C -.->|"Demand / backpressure"| P
```

Giả sử:

- Producer phát \( \lambda = 1000 \) sự kiện/giây.
- Consumer xử lý \( \mu = 600 \) sự kiện/giây.
- Ban đầu queue rỗng, không bỏ dữ liệu và tốc độ ổn định.

Tốc độ tồn đọng tăng:

\[
\lambda-\mu=1000-600=400\ \text{sự kiện/giây}
\]

Sau 30 giây, queue tăng xấp xỉ:

\[
400 \times 30 = 12000\ \text{sự kiện}
\]

Nếu mỗi payload là 2 KiB, riêng payload tồn đọng khoảng **23,4 MiB**, chưa tính metadata, object wrapper, queue node và các buffer khác.

### 4.1. Queue tăng khi nào?

| Quan hệ tốc độ | Kết quả dài hạn (giả sử ổn định) |
| --- | --- |
| `λ < μ` | Consumer có khả năng xử lý nhanh hơn tốc độ đến; queue có xu hướng giảm hoặc thường xuyên rỗng |
| `λ = μ` | Không có dư năng lực; dao động và burst có thể tạo queue, khó hấp thụ tăng tải |
| `λ > μ` | Backlog tăng theo thời gian nếu không có điều tiết, lưu bền, giảm tải hoặc mở rộng năng lực |

Với tốc độ đến biến động, chỉ so sánh trung bình là chưa đủ. Một nguồn trung bình 500 sự kiện/giây có thể phát burst 5.000 sự kiện/giây trong vài giây. Buffer hữu hạn giúp hấp thụ burst ngắn, nhưng không sửa được tình trạng quá tải kéo dài.

### 4.2. Thời gian chờ và Little's Law

Trong hệ thống ổn định, định luật Little mô tả:

\[
L = \lambda W
\]

Trong đó:

- `L`: số phần tử trung bình đang ở trong hệ thống (đang chờ và/hoặc đang xử lý theo ranh giới đo).
- `λ`: throughput trung bình qua hệ thống trong trạng thái ổn định.
- `W`: thời gian trung bình một phần tử ở trong hệ thống.

Ví dụ, nếu pipeline xử lý ổn định 200 sự kiện/giây và trung bình có 1.000 sự kiện đang chờ hoặc xử lý, thời gian lưu lại trung bình là khoảng `1.000 / 200 = 5 giây`. Định luật này hữu ích để hiểu mối liên hệ giữa queue, throughput và latency; **không dùng trực tiếp để dự báo hệ thống đang tăng backlog không ổn định** như khi `λ > μ` kéo dài.

## 5. Buffer: hấp thụ burst nhưng có giới hạn

Buffer là vùng lưu tạm giữa producer và consumer:

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded buffer"]
    Q --> C["Consumer"]
    Q --> FULL{"Buffer đầy?"}
    FULL -->|"Có"| POLICY["Chính sách overflow"]
    FULL -->|"Không"| C
```

Buffer hữu ích khi producer và consumer có tốc độ khác nhau **trong khoảng thời gian ngắn**, ví dụ source phát nhanh khi có burst nhưng consumer bắt kịp sau đó. Tuy nhiên, buffer không tạo thêm năng lực xử lý; nó chỉ dời thời điểm phải giải quyết chênh lệch tốc độ.

### 5.1. Chính sách khi buffer đầy

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| **Block producer** | Producer chờ đến khi có chỗ | Không được bỏ dữ liệu, producer có thể chờ |
| **Reject/fail** | Từ chối phần tử mới và báo lỗi | Caller có thể retry hoặc xử lý quá tải |
| **Drop latest** | Bỏ phần tử mới nhất | Giá trị mới không bắt buộc, có tín hiệu lỗi/mất dữ liệu |
| **Drop oldest** | Bỏ phần tử cũ nhất để giữ dữ liệu mới | Dashboard hoặc trạng thái mới nhất quan trọng hơn lịch sử |
| **Latest-value/coalesce** | Giữ một giá trị mới nhất cho mỗi khóa | Telemetry trạng thái, cập nhật UI |
| **Spill to durable storage** | Ghi backlog ra đĩa/log/broker | Cần giữ dữ liệu và có thể xử lý trễ |

Chọn chính sách dựa trên **ngữ nghĩa nghiệp vụ**. Bỏ một mẫu nhiệt độ cũ có thể chấp nhận được với màn hình giám sát; bỏ một giao dịch thanh toán có thể không chấp nhận được.

### 5.2. Dung lượng buffer

Giả sử:

- Tốc độ producer `λ = 900 event/s`.
- Consumer `μ = 700 event/s`.
- Muốn hấp thụ burst hoặc mất cân bằng trong tối đa 10 giây.

Dung lượng tối thiểu theo chênh lệch trung bình:

\[
B \approx (\lambda-\mu)\times 10 = 2000\ \text{event}
\]

Đây chỉ là ước tính cho giả định tốc độ ổn định. Khi thiết kế thật phải cộng dự phòng cho burst, kích thước payload phân bố không đều, overhead queue, số nhánh và thời gian phục hồi; đồng thời kiểm tra dung lượng bộ nhớ thực tế.

### 5.3. Head-of-line blocking

Trong một queue FIFO, phần tử đầu tiên có thể chặn các phần tử sau nếu nó cần tài nguyên hoặc đầu vào chưa sẵn sàng. Đây là **head-of-line blocking**. Có thể giảm ảnh hưởng bằng cách tách queue theo khóa/partition, giới hạn thời gian chờ, hoặc đưa công việc có phụ thuộc khác nhau sang queue riêng. Tuy nhiên, phân chia queue có thể làm thay đổi thứ tự và yêu cầu logic ghép dữ liệu bổ sung.

## 6. Backpressure: điều tiết từ consumer về producer

**Backpressure** cho phép consumer thông báo năng lực tiếp nhận để producer không phát quá nhiều phần tử. Trong Reactive Streams, subscriber dùng `Subscription.request(n)` để yêu cầu tối đa `n` phần tử tiếp theo theo hợp đồng demand.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: request(2)
    P-->>S: onNext(E1)
    P-->>S: onNext(E2)
    Note over P,S: Demand hiện tại đã dùng hết
    S->>P: request(1)
    P-->>S: onNext(E3)
    S->>P: cancel()
```

`request(n)` là tín hiệu về **số phần tử có thể nhận**, không phải lời hứa rằng producer chỉ có đúng `n` phần tử trong toàn hệ thống. Các operator trung gian phải truyền/điều chỉnh demand đúng cách; queue nội bộ, fan-out và prefetch có thể giữ thêm dữ liệu.

### 6.1. Các dạng backpressure

- **Pull-based:** consumer chủ động yêu cầu phần tử khi sẵn sàng. `request(n)` là ví dụ.
- **Push có kiểm soát:** producer phát khi nhận tín hiệu demand hoặc credit từ downstream.
- **Credit-based flow control:** bên nhận cấp số credit; bên gửi tiêu thụ credit khi truyền dữ liệu và chỉ tiếp tục khi có credit mới.
- **Blocking handoff:** producer bị chặn khi queue đầy; `BlockingQueue.put` là ví dụ trong một tiến trình.
- **Rate limiting/throttling:** giới hạn tốc độ theo thời gian, ví dụ tối đa 500 request/giây. Đây là điều tiết tốc độ, có liên quan nhưng không đồng nhất với demand theo từng phần tử.

Backpressure giúp bảo vệ downstream và giới hạn lượng công việc đang bay, nhưng có thể làm tăng latency hoặc giảm throughput của toàn chuỗi. Nếu một nhánh broadcast chậm và mọi nhánh đều bắt buộc nhận đủ, nhánh chậm nhất có thể điều tiết source. Nếu các nhánh được phép chạy độc lập, queue/log riêng có thể tách nhịp.

### 6.2. Backpressure không giống buffer

| Cơ chế | Vai trò |
| --- | --- |
| Buffer | Lưu tạm phần tử đã được phát nhưng chưa xử lý |
| Backpressure | Điều tiết lượng phần tử được phát/nhận theo năng lực downstream |
| Rate limit | Giới hạn tốc độ theo đơn vị thời gian |
| Concurrency limit | Giới hạn số tác vụ đang thực thi hoặc đang chờ I/O |
| Retry | Thử lại công việc thất bại; có thể làm tăng tải nếu thiết kế kém |

Một hệ thống có buffer lớn nhưng không backpressure vẫn có thể hết bộ nhớ. Một hệ thống có backpressure nhưng mỗi operator tự tạo hàng nghìn tác vụ con không được giới hạn vẫn có thể cạn tài nguyên.

## 7. Java: kết hợp hai kết quả hữu hạn bằng `CompletableFuture`

Với một yêu cầu hữu hạn, `CompletableFuture` giúp khai báo hai nhánh và đợi đủ kết quả:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class JoinFutureDemo {
    record Price(String orderId, long subtotalCents) {}
    record Risk(String orderId, String level) {}
    record Decision(String orderId, long subtotalCents, String riskLevel) {}

    static Decision combine(Price price, Risk risk) {
        if (!price.orderId().equals(risk.orderId())) {
            throw new IllegalArgumentException("Mismatched orderId");
        }
        return new Decision(price.orderId(),
            price.subtotalCents(), risk.level());
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            String orderId = "O-201";
            CompletableFuture<Price> price = CompletableFuture.supplyAsync(
                () -> new Price(orderId, 120_000), executor);
            CompletableFuture<Risk> risk = CompletableFuture.supplyAsync(
                () -> new Risk(orderId, "LOW"), executor);

            CompletableFuture<Decision> decision =
                price.thenCombine(risk, JoinFutureDemo::combine);

            System.out.println(decision.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac JoinFutureDemo.java
java JoinFutureDemo
```

Kết quả:

```text
Decision[orderId=O-201, subtotalCents=120000, riskLevel=LOW]
```

Hai future có thể hoàn tất theo thứ tự bất kỳ. `thenCombine` đợi cả hai và gọi hàm kết hợp một lần khi chúng hoàn tất thành công. Hàm `combine` kiểm tra khóa để tránh ghép nhầm dữ liệu. Trong ví dụ này hai future thuộc cùng một request, nên **chính cấu trúc future** đã giữ mối liên hệ. Với nhiều stream độc lập, cần join state theo khóa/tag như các mục trước.

### 7.1. `allOf` không phải join theo khóa

`CompletableFuture.allOf(a, b, c)` tạo một future hoàn tất khi tất cả future đầu vào hoàn tất. Nó không tự tạo record kết hợp, không kiểm tra các kết quả cùng `orderId`, và không trả danh sách giá trị có kiểu. Sau `allOf`, chương trình vẫn cần gọi `join()` từng future và áp dụng quy tắc ghép.

`CompletableFuture` phù hợp với **tập tác vụ hữu hạn**. Nếu tạo future cho mọi phần tử của nguồn vô hạn mà không giới hạn số future in-flight, số tác vụ chờ có thể tăng không giới hạn. Cần semaphore, bounded executor, queue có giới hạn hoặc một API streaming có backpressure.

## 8. Java: producer-consumer với queue có giới hạn

Ví dụ sau minh họa một producer phát nhanh và một consumer xử lý chậm. `ArrayBlockingQueue` có dung lượng hữu hạn; `put()` của producer sẽ **chờ khi queue đầy**, qua đó tạo backpressure kiểu blocking trong cùng JVM.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedQueueDemo {
    private static final int STOP = -1;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(3);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 8; i++) {
                    queue.put(i); // Chờ nếu buffer đã đầy
                    System.out.println("Produced " + i
                        + ", queue size=" + queue.size());
                }
                queue.put(STOP);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    int value = queue.take(); // Chờ nếu queue rỗng
                    if (value == STOP) {
                        break;
                    }
                    System.out.println("Consumed " + value);
                    Thread.sleep(200); // Mô phỏng consumer chậm
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();
    }
}
```

Chạy:

```bash
javac BoundedQueueDemo.java
java BoundedQueueDemo
```

Thứ tự log cụ thể có thể thay đổi do scheduling, nhưng producer không thể tích lũy vô hạn trong queue có capacity `3`. Khi queue đầy, `put()` phải đợi consumer lấy bớt phần tử.

**Giới hạn của ví dụ:** sentinel `STOP` là cách đơn giản cho một producer/consumer. Với nhiều producer cần giao thức kết thúc phù hợp; với hệ thống thực tế còn phải xử lý producer lỗi, consumer lỗi, cancellation và shutdown để không thread nào chờ mãi. `ArrayBlockingQueue` là cơ chế blocking trong JVM, không phải triển khai Reactive Streams `request(n)`.

## 9. Xử lý chênh lệch tốc độ trong pipeline nhiều nhánh

Một pipeline có thể có nhiều nhánh với năng lực khác nhau:

```mermaid
flowchart LR
    SOURCE["Source"] --> F["Fan-out"]
    F --> A["A: 1200/s"]
    F --> B["B: 500/s"]
    F --> C["C: 900/s"]
    B --> QB["Queue B"]
```

Nếu A, B, C đều bắt buộc nhận mọi sự kiện và queue được quản lý chung theo chiến lược **slowest branch**, throughput có thể bị giới hạn bởi B. Nếu mỗi nhánh có queue riêng, A và C có thể tiến nhanh hơn trong một khoảng thời gian; queue B vẫn tích lũy cho đến khi đầy. Sau đó cần backpressure, durable storage hoặc overflow policy.

### 9.1. Tách nhịp bằng queue riêng

```mermaid
flowchart LR
    SRC["Source"] --> LOG["Durable log"]
    LOG --> QA["Queue/offset A"]
    LOG --> QB["Queue/offset B"]
    LOG --> QC["Queue/offset C"]
    QA --> A["Consumer A"]
    QB --> B["Consumer B"]
    QC --> C["Consumer C"]
```

Queue riêng hoặc log lưu bền giúp mỗi consumer tiến theo tốc độ riêng. Nó chuyển vấn đề từ “producer có phải chờ nhánh chậm ngay lập tức không?” thành “backlog của nhánh chậm được lưu ở đâu và giữ được bao lâu?”. Phải quản lý dung lượng, retention, consumer lag và chính sách khi vượt quota.

### 9.2. Giới hạn concurrency

Nếu mỗi phần tử gọi một API chậm, tạo một tác vụ bất đồng bộ không giới hạn có thể làm cạn socket, thread, memory hoặc quota dịch vụ. Giới hạn concurrency cho biết tối đa bao nhiêu tác vụ được phép in-flight cùng lúc.

Ví dụ, nếu giới hạn `C = 50` và thời gian xử lý trung bình là 200 ms, năng lực lý thuyết theo thời gian xử lý trung bình xấp xỉ:

\[
\mu \approx \frac{C}{W} = \frac{50}{0.2}=250\ \text{tác vụ/giây}
\]

Đây chỉ là ước lượng đơn giản, giả sử các tác vụ có thời gian tương tự và worker luôn bận; thực tế còn phụ thuộc latency phân bố, giới hạn dịch vụ và overhead. Tăng concurrency có thể tăng throughput đến một điểm, sau đó chỉ tăng contention hoặc làm hệ thống phụ thuộc quá tải hơn.

### 9.3. Khi nhánh chậm là bắt buộc

Nếu một nhánh phải xử lý đầy đủ mọi sự kiện nhưng thường xuyên chậm, các phương án gồm:

- Tối ưu operator, I/O, truy vấn và batch size.
- Mở rộng worker/partition khi tác vụ có thể song song an toàn.
- Tăng buffer để hấp thụ burst ngắn, kèm quota và cảnh báo.
- Ghi bền sự kiện để consumer tiếp tục sau khi phục hồi.
- Điều tiết producer để không vượt năng lực xử lý bền vững.

Không có lựa chọn nào cho phép **giữ dữ liệu vô hạn, dùng bộ nhớ hữu hạn và nhận nhanh hơn xử lý mãi mãi**. Phải chọn giữa chặn/giảm tốc, lưu bền, mở rộng năng lực hoặc giảm/bỏ dữ liệu theo hợp đồng.

## 10. Event time, watermark và dữ liệu đến trễ

Trong streaming, hai nguồn có thể phát dữ liệu theo thời gian sự kiện khác nhau. Ví dụ một cảm biến gửi nhiệt độ, một cảm biến khác gửi độ ẩm. Gói tin của độ ẩm có thể bị trễ vì mạng. Nếu chỉ đợi “mỗi nguồn một phần tử tiếp theo”, operator có thể tạo kết quả có độ trễ không giới hạn.

Cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra, được ghi trong dữ liệu.
- **Processing time:** thời điểm hệ thống nhận/xử lý sự kiện.
- **Watermark:** ước lượng tiến độ event time theo quy ước của runtime, dùng để quyết định khi nào có thể xem một cửa sổ đã đủ dữ liệu trong giới hạn trễ được chấp nhận.

```mermaid
flowchart LR
    E["Events có eventTime"] --> WINDOW["Window aggregate"]
    WM["Watermark"] --> TRIGGER["Trigger/đóng cửa sổ"]
    WINDOW --> TRIGGER
    TRIGGER --> OUT["Kết quả cửa sổ"]
    LATE["Late events"] --> POLICY["Late-data policy"]
    POLICY --> OUT
```

Watermark **không chứng minh tuyệt đối rằng không còn sự kiện cũ hơn**; nó là tiến độ ước lượng dựa trên đặc tính nguồn và chính sách hệ thống. Sự kiện đến sau watermark có thể bị bỏ, đưa vào nhánh late-data, cập nhật kết quả đã phát hoặc xử lý bù, tùy engine và yêu cầu.

Với `window` cần đợi tất cả sự kiện, phải xác định **điều kiện đóng cửa sổ** và giới hạn giữ state. Nếu không có watermark, end-of-stream hoặc trigger khác, một cửa sổ streaming có thể không bao giờ hoàn tất.

## 11. Lỗi, timeout và cancellation trong kết hợp luồng

Nút join thường chờ nhiều nhánh. Nếu một nhánh lỗi, có thể xảy ra:

1. **Fail fast:** hủy hoặc đánh dấu lỗi toàn phép kết hợp.
2. **Wait for all:** tiếp tục chờ các nhánh còn lại để thu thập đủ kết quả/lỗi.
3. **Partial result:** phát kết quả có trạng thái thiếu dữ liệu.
4. **Fallback:** dùng giá trị thay thế đã được nghiệp vụ chấp thuận.
5. **Retry:** thử lại nhánh lỗi trong giới hạn.
6. **Dead-letter:** lưu khóa không thể ghép để xử lý riêng.

Không nên retry mù quáng nếu nhánh có tác dụng phụ. Một lần gọi có thể đã thành công ở server nhưng phản hồi bị mất. Retry cần idempotency key hoặc cơ chế giao dịch phù hợp.

### 11.1. Cancellation và giải phóng state

Khi join timeout hoặc workflow bị hủy, runtime cần:

- Hủy tác vụ con nếu có thể và truyền tín hiệu cancellation.
- Giải phóng token/buffer không còn dùng.
- Xóa hoặc lưu trạng thái join chưa hoàn tất theo chính sách.
- Ngăn kết quả đến muộn ghi đè kết quả đã kết thúc.
- Ghi nhận nguyên nhân timeout/cancellation để quan sát.

`CompletableFuture.cancel()` không bảo đảm mọi tác vụ bên dưới đều dừng ngay; tác vụ đang chạy có thể không phản ứng với interrupt hoặc đã thực hiện side effect. Với Reactive Streams, `Subscription.cancel()` báo subscriber không muốn nhận thêm phần tử, nhưng không thay thế cơ chế dừng và rollback ở các dịch vụ bên ngoài.

## 12. Quan sát và kiểm thử

Muốn phát hiện mất cân bằng tốc độ, cần đo các điểm khác nhau trong pipeline:

| Metric | Ý nghĩa |
| --- | --- |
| `records_in_total` | Số phần tử source phát |
| `records_out_total` | Số phần tử operator chuyển tiếp |
| `queue_depth` | Số phần tử đang chờ trong queue |
| `in_flight` | Số tác vụ đã nhận nhưng chưa hoàn tất |
| `processing_rate` | Số phần tử xử lý mỗi giây |
| `processing_latency` | Thời gian xử lý mỗi phần tử |
| `oldest_pending_age` | Tuổi phần tử đang chờ lâu nhất |
| `join_pending_keys` | Số khóa đang đợi đủ các nhánh |
| `join_timeout_total` | Số khóa kết hợp hết hạn |
| `late_events_total` | Số sự kiện đến sau tiến độ watermark |
| `dropped_records_total` | Số phần tử bị bỏ theo overflow policy |
| `consumer_lag` | Mức tụt tiến độ của consumer so với log/source |

Đo **throughput, latency và backlog cùng lúc**. Throughput có thể ổn định nhưng queue vẫn tăng; latency p50 thấp có thể che giấu một nhóm nhỏ phần tử bị chờ rất lâu. Không nên dùng `orderId` hoặc `requestId` riêng cho từng sự kiện làm metric label có cardinality cao; các ID cụ thể nên nằm trong log/trace.

### 12.1. Các tình huống cần kiểm thử

1. Hai nhánh hoàn tất theo thứ tự đảo ngược nhưng join vẫn ghép đúng khóa.
2. Một nhánh không bao giờ phát: timeout và cleanup có hoạt động không?
3. Một nhánh phát trùng token: dedup hoặc idempotency xử lý thế nào?
4. Producer nhanh hơn consumer: queue có giới hạn và overflow/backpressure đúng hợp đồng không?
5. Consumer chậm đột ngột: source bị điều tiết hay backlog tăng vượt quota?
6. Nguồn hoàn tất: zip, join và window có kết thúc đúng không?
7. Dữ liệu đến trễ: watermark và late-data policy có cho kết quả mong muốn không?
8. Cancellation khi có future đang chạy: state và buffer có được giải phóng an toàn không?
9. Một nhánh đã commit side effect nhưng phản hồi mất: retry có tạo hiệu ứng lặp không?

## 13. Bài tập thực hành

### Bài 1: chọn operator

Chọn `join`, `zip`, `combineLatest`, `merge` hoặc `window/aggregate` cho từng tình huống:

1. Ghép `Price(orderId)` với `Risk(orderId)` của cùng phiên bản đơn.
2. Kết hợp hai mảng có cùng index, mỗi phần tử tương ứng vị trí.
3. Dashboard hiển thị nhiệt độ và độ ẩm mới nhất.
4. Đưa sự kiện từ ba nguồn vào một pipeline xử lý độc lập, không cần cặp tương ứng.
5. Đếm số đơn theo từng phút event time.

### Bài 2: tính backlog

Producer phát 1.200 event/giây, consumer xử lý 850 event/giây. Ban đầu queue rỗng, không bỏ dữ liệu và tốc độ giữ nguyên trong 40 giây.

1. Backlog tăng trung bình bao nhiêu event/giây?
2. Sau 40 giây có khoảng bao nhiêu event tồn đọng?
3. Nếu mỗi payload 3 KiB, riêng payload backlog chiếm khoảng bao nhiêu MiB?
4. Nêu hai cách vận hành và trade-off.

### Bài 3: join theo khóa

Hai nhánh phát:

```text
A: (K1, 10), (K2, 20), (K3, 30)
B: (K3, 3),  (K1, 1)
```

Join theo khóa và nhân hai giá trị.

1. Kết quả nào có thể phát ngay sau khi hai nhánh đã phát đủ các phần tử trên?
2. Khóa nào còn pending?
3. Cần điều kiện nào để biết `K2` sẽ không bao giờ có đối tác?

### Bài 4: chọn backpressure

Một source phát sự kiện thanh toán và hai nhánh tiêu thụ:

- Nhánh A ghi ledger, phải nhận đầy đủ.
- Nhánh B cập nhật dashboard, chỉ cần trạng thái mới nhất theo tài khoản.

Hãy đề xuất chính sách buffer/backpressure cho từng nhánh. Vì sao không nên dùng chung chính sách `drop oldest` cho cả hai?

### Bài 5: điều kiện kết thúc cửa sổ

Một cửa sổ event-time dài 1 phút nhận sự kiện đến trễ tối đa 20 giây theo quy ước vận hành. Hãy giải thích vai trò của watermark và đề xuất cách xử lý sự kiện đến sau khi cửa sổ đã phát kết quả.

### Đáp án tham khảo

- **Bài 1:** (1) Join theo khóa/version; (2) Zip; (3) Combine latest; (4) Merge; (5) Window/aggregate theo event time.
- **Bài 2:** Chênh lệch `1.200 - 850 = 350 event/s`; backlog `350 × 40 = 14.000 event`; payload `14.000 × 3 KiB = 42.000 KiB ≈ 41,0 MiB`. Có thể backpressure để giảm tốc source (giữ đầy đủ nhưng tăng thời gian chờ) hoặc lưu bền backlog (tách nhịp nhưng cần retention và consumer lag); cũng có thể tăng năng lực consumer.
- **Bài 3:** Phát `K1 -> 10` và `K3 -> 90` khi có đủ hai phía; `K2` còn pending. Cần tín hiệu hoàn tất nguồn/partition, watermark, timeout hoặc hợp đồng biết tập khóa dự kiến để xác định khóa không có đối tác.
- **Bài 4:** Ledger dùng queue/durable log và backpressure, không bỏ sự kiện; dashboard có thể dùng latest-value/coalesce theo tài khoản và giới hạn buffer. `drop oldest` trên ledger có thể làm mất giao dịch; với dashboard có thể chấp nhận bỏ snapshot cũ nếu snapshot mới nhất đầy đủ.
- **Bài 5:** Watermark ước lượng tiến độ event-time để đóng cửa sổ sau khi cho phép độ trễ theo quy ước. Sự kiện đến sau có thể bị đưa vào late-data stream, cập nhật kết quả bằng correction/retraction hoặc bị bỏ theo chính sách đã công bố; phải thống nhất tính idempotent của kết quả cập nhật.

## Tổng kết

Kết hợp luồng đúng bắt đầu từ việc xác định **operator cần đủ đầu vào nào, ghép theo khóa/tag hay vị trí, và khi nào được phép phát kết quả**. `Join`, `zip`, `combineLatest`, `merge` và `window` phục vụ những ngữ nghĩa khác nhau. Khi tốc độ producer và consumer lệch nhau, buffer giúp hấp thụ burst ngắn nhưng backpressure, giới hạn concurrency, lưu bền và overflow policy mới quyết định hệ thống chịu tải ra sao. Readiness, timeout, dữ liệu trễ, cancellation và trạng thái chờ đều phải có vòng đời rõ ràng để pipeline dataflow vừa đúng dữ liệu vừa ổn định khi vận hành.
