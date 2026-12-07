# Phân biệt backpressure với giới hạn tốc độ và giới hạn tần suất

## 1. Ba cơ chế thường bị nhầm lẫn

Trong **Dataflow Programming**, dữ liệu đi qua các actor, operator và queue. Một nguồn có thể phát dữ liệu nhanh hơn khả năng xử lý của các nút phía sau. Nếu không điều tiết, hàng đợi tăng dần, bộ nhớ bị chiếm dụng, độ trễ kéo dài và cuối cùng hệ thống có thể quá tải.

Ba thuật ngữ thường xuất hiện trong bài toán này là **backpressure**, **rate limiting** và **throttling**. Chúng có liên quan nhưng giải quyết các câu hỏi khác nhau:

- **Backpressure (áp lực ngược):** downstream báo cho upstream biết nó có thể tiếp nhận thêm bao nhiêu dữ liệu hoặc yêu cầu upstream giảm phát. Mục tiêu là phối hợp tốc độ giữa các thành phần theo năng lực tiếp nhận hiện tại.
- **Rate limiting (giới hạn tốc độ):** áp một chính sách về số lượng yêu cầu hoặc sự kiện được phép trong một khoảng thời gian. Mục tiêu có thể là bảo vệ tài nguyên, thực thi quota hoặc giữ SLA.
- **Throttling (điều tiết/giảm tốc):** kiểm soát lưu lượng vượt mức bằng cách trì hoãn, làm mượt, xếp hàng hoặc loại bỏ dữ liệu. Trong một số API, từ này chỉ một operator cụ thể như chỉ phát tối đa một sự kiện trong mỗi khoảng thời gian; ý nghĩa chính xác phụ thuộc thư viện.

Ví dụ, một service có thể xử lý ổn định 800 yêu cầu/giây. Nếu nguồn gửi 1.200 yêu cầu/giây:

- Backpressure có thể yêu cầu nguồn chỉ gửi thêm khi service có demand hoặc chỗ trống.
- Rate limiter có thể cho phép tối đa 800 yêu cầu/giây theo quota; phần vượt có thể bị từ chối hoặc chờ.
- Traffic shaper có thể giữ phần vượt trong queue và phát dần theo tốc độ 800 yêu cầu/giây.

Các cơ chế có thể phối hợp. Một hệ thống tốt thường vừa giới hạn tốc độ theo chính sách, vừa giới hạn số công việc đang chờ, vừa dùng backpressure ở các ranh giới có thể truyền demand.

## 2. Backpressure: downstream điều tiết upstream

**Backpressure** là cơ chế phản hồi từ phía tiêu thụ dữ liệu về phía sản xuất. Thay vì để producer phát vô hạn vào một queue, consumer thể hiện khả năng tiếp nhận của mình. Producer hoặc operator ở giữa điều chỉnh lượng dữ liệu phát ra theo tín hiệu đó.

Trong Reactive Streams, Subscriber yêu cầu số phần tử thông qua `Subscription.request(n)`. Publisher chỉ được phát tối đa số phần tử đã được yêu cầu nhưng chưa giao. Khi Subscriber nhận dữ liệu và còn khả năng, nó có thể yêu cầu thêm.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant O as Operator
    participant P as Publisher
    S->>O: request(10)
    O->>P: request(10)
    P->>O: onNext(x1 ... x10)
    O->>S: onNext(x1 ... x10)
    Note over S: Xử lý xong một phần
    S->>O: request(5)
    O->>P: request(5)
    P->>O: onNext(x11 ... x15)
    O->>S: onNext(x11 ... x15)
```

Demand trong Reactive Streams là **số phần tử**, không phải số byte, số giây hay số task đang chạy. Một request `request(10)` cho phép phát tối đa 10 phần tử theo giao thức; nếu mỗi phần tử có kích thước rất lớn, consumer vẫn có thể thiếu bộ nhớ. Muốn giới hạn byte, cần thêm chính sách kích thước payload hoặc weighted demand ở tầng ứng dụng. Sơ đồ trên mô tả luồng demand đơn giản; operator thực tế có thể prefetch và buffer, nên không phải lúc nào cũng chuyển tiếp request theo tỷ lệ 1:1.

### 2.1. Vì sao backpressure hữu ích?

Giả sử producer phát 1.500 phần tử/giây, consumer xử lý được 1.000 phần tử/giây. Nếu không có giới hạn, backlog tăng xấp xỉ:

\[
\Delta Q(t)=(1500-1000)t=500t
\]

Sau 60 giây, queue tăng khoảng **30.000 phần tử**. Nếu mỗi phần tử chiếm trung bình 2 KiB, payload backlog đã vào khoảng 60 MiB, chưa tính overhead object, queue và metadata.

Backpressure có thể giảm lượng dữ liệu đang được gửi vào consumer, nhờ đó queue có thể được giữ trong giới hạn. Tuy nhiên, nó chỉ hoạt động xuyên suốt khi các operator và nguồn upstream thực sự tôn trọng demand.

### 2.2. Backpressure không phải lúc nào cũng làm nguồn vật lý chậm lại

Một số nguồn không thể tạm dừng:

- Card mạng hoặc socket đang nhận dữ liệu.
- Thiết bị cảm biến phát theo clock cố định.
- Log append-only hoặc broker đang nhận dữ liệu từ nhiều producer.
- Callback từ một thư viện không hỗ trợ demand.

Ở các ranh giới này, ứng dụng cần một chính sách bổ sung: buffer có giới hạn, lưu bền vững, drop có kiểm soát, sampling hoặc từ chối kết nối. Backpressure ở downstream không thể buộc một thiết bị vật lý ngừng phát nếu giao thức của thiết bị không hỗ trợ điều đó.

### 2.3. Backpressure và buffer

Backpressure thường phối hợp với buffer để hấp thụ dao động ngắn hạn. Nhưng buffer chỉ trì hoãn vấn đề nếu tốc độ trung bình của producer vẫn cao hơn consumer.

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    C -. "Demand / backpressure" .-> P
    Q -. "Queue full" .-> P
```

Khi queue đầy, hệ thống phải chọn một hành động có ý nghĩa:

- **Block/pause:** producer chờ hoặc tạm ngừng phát.
- **Propagate demand:** không yêu cầu thêm dữ liệu từ upstream.
- **Reject:** từ chối dữ liệu mới.
- **Drop:** bỏ phần tử theo chính sách đã định nghĩa.
- **Spill:** ghi dữ liệu ra đĩa hoặc broker để xử lý sau.

Không có chính sách overflow nào phù hợp với mọi ứng dụng. Bỏ frame video cũ có thể chấp nhận được; bỏ một giao dịch tài chính thì thường không.

## 3. Rate limiting: giới hạn theo một chính sách thời gian

**Rate limiter** quyết định một client, tenant, API key hoặc loại công việc được phép thực hiện bao nhiêu thao tác trong một khoảng thời gian. Ví dụ:

- Tối đa 100 request mỗi phút cho mỗi API key.
- Tối đa 5 lần gửi mã xác minh trong 10 phút cho mỗi số điện thoại.
- Tối đa 20 tác vụ xuất báo cáo mỗi giờ cho mỗi tenant.
- Một dịch vụ thanh toán chỉ nhận 500 lệnh/giây từ toàn bộ hệ thống.

Khác với backpressure, rate limiting thường dựa trên **quota hoặc giới hạn chính sách**. Một consumer đang rảnh vẫn có thể từ chối yêu cầu nếu client đã dùng hết quota. Ngược lại, một consumer quá tải có thể tạo backpressure dù client chưa chạm quota.

### 3.1. Rate, quota và burst

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rate** | Tốc độ trung bình hoặc giới hạn số thao tác trong đơn vị thời gian. | 100 request/giây. |
| **Quota** | Tổng số thao tác được cấp trong một khoảng dài hơn. | 10.000 request/ngày. |
| **Burst** | Lượng thao tác được phép đến dồn trong thời gian ngắn. | Cho phép tối đa 20 request cùng lúc ở đầu một đợt. |
| **Concurrency limit** | Số thao tác đang chạy đồng thời tối đa. | Không quá 32 request in-flight. |
| **Frequency cap** | Số lần một hành động được phép lặp trong một cửa sổ. | Không quá 3 lần thử đăng nhập trong 5 phút. |

Rate và concurrency không giống nhau. Một API có thể nhận 100 request/giây nhưng mỗi request mất 10 giây; số request đang chạy có thể lên tới khoảng 1.000 nếu không có giới hạn concurrency.

Theo định luật Little trong điều kiện hệ thống ổn định:

\[
L=\lambda W
\]

Trong đó `L` là số yêu cầu trung bình đang ở trong hệ thống, `\lambda` là throughput trung bình (yêu cầu/giây), và `W` là thời gian trung bình một yêu cầu ở trong hệ thống (giây). Nếu `\lambda=100` request/giây và `W=2` giây, số yêu cầu in-flight trung bình khoảng 200.

Vì vậy, chỉ đặt rate limit chưa chắc bảo vệ được số kết nối, thread hoặc bộ nhớ; có thể cần thêm concurrency limit.

## 4. Các thuật toán rate limiting phổ biến

### 4.1. Fixed window counter

Chia thời gian thành các cửa sổ cố định, ví dụ mỗi phút. Mỗi khóa client có một bộ đếm; mỗi request làm tăng bộ đếm. Nếu bộ đếm vượt giới hạn, request bị từ chối.

```text
Giới hạn: 5 request / phút

10:00:00 - 10:00:59  -> tối đa 5
10:01:00 - 10:01:59  -> tối đa 5
```

Ưu điểm là dễ triển khai và ít state. Nhược điểm là **boundary burst**: client có thể gửi 5 request ở cuối phút thứ nhất và 5 request ngay đầu phút thứ hai, tức 10 request trong một khoảng thời gian rất ngắn.

### 4.2. Sliding window log

Lưu timestamp của từng request trong cửa sổ gần nhất. Khi có request mới, loại các timestamp đã cũ hơn cửa sổ rồi đếm số còn lại.

Ví dụ giới hạn 5 request trong 60 giây: chỉ chấp nhận request nếu trong 60 giây trước thời điểm hiện tại có ít hơn 5 timestamp.

Ưu điểm là kiểm soát chính xác hơn theo cửa sổ trượt. Nhược điểm là lưu nhiều timestamp, tốn bộ nhớ và chi phí cập nhật khi lưu lượng cao.

### 4.3. Sliding window counter

Kết hợp bộ đếm cửa sổ hiện tại và cửa sổ trước, ước lượng số request trong cửa sổ trượt bằng trọng số thời gian. Cách này giảm lượng state so với lưu toàn bộ timestamp, đổi lại kết quả có thể là xấp xỉ.

### 4.4. Token bucket

Token bucket duy trì một số token có giới hạn:

- Token được bổ sung đều đặn với tốc độ `r` token/giây.
- Bucket có dung lượng tối đa `B`.
- Mỗi request cần `c` token (thường là 1).
- Request được chấp nhận nếu bucket có đủ token; sau đó trừ `c` token.
- Nếu không đủ token, request bị từ chối hoặc chờ cho đến khi có token.

```mermaid
flowchart LR
    R["Refill r tokens/sec"] --> B["Token bucket<br/>capacity B"]
    Q["Incoming request<br/>cost c"] --> D{"Tokens >= c?"}
    B --> D
    D -->|"Yes"| A["Accept; subtract c"]
    D -->|"No"| X["Reject or wait"]
```

Token bucket cho phép burst tối đa gần `B` token nếu bucket đã đầy, nhưng tốc độ dài hạn bị giới hạn bởi tốc độ refill `r`. Ví dụ `r=10` request/giây và `B=20` cho phép một burst tối đa 20 request khi bucket đầy; sau đó, nếu không có request nào, token lại tích lũy về mức tối đa.

Trong khoảng thời gian `T`, tổng số request được chấp nhận bị giới hạn xấp xỉ:

\[
N(T)\le B+rT
\]

với mỗi request tiêu thụ một token, giả sử bucket ban đầu không vượt B.

### 4.5. Leaky bucket / traffic shaping

Leaky bucket thường được mô tả như một queue được phục vụ với tốc độ ổn định. Request đến nhanh được xếp vào queue; bộ phát ra xử lý theo nhịp cố định. Nếu queue đầy, request mới phải bị từ chối hoặc bỏ theo chính sách.

Nó phù hợp khi muốn **làm mượt burst** để downstream nhận lưu lượng đều hơn. Khác với token bucket, leaky bucket không tích lũy quyền phát burst theo cùng cách.

### 4.6. So sánh nhanh

| Thuật toán | Burst | Độ chính xác theo cửa sổ | State | Trường hợp phù hợp |
| --- | --- | --- | --- | --- |
| Fixed window | Có thể có burst lớn tại ranh giới | Thấp ở boundary | Thấp | Quota đơn giản theo phút/giờ. |
| Sliding log | Bị giới hạn chính xác trong cửa sổ | Cao | Cao | Hành động nhạy cảm, cần cửa sổ chính xác. |
| Sliding counter | Có, theo mô hình xấp xỉ | Trung bình/cao | Thấp | API có lưu lượng lớn, cần giảm state. |
| Token bucket | Có, tối đa theo bucket | Kiểm soát rate dài hạn và burst | Thấp | API cần cho phép burst ngắn. |
| Leaky bucket | Làm mượt đầu ra | Tốc độ phục vụ ổn định | Queue + state | Traffic shaping, bảo vệ downstream. |

Tên gọi và chi tiết triển khai có thể khác giữa gateway, thư viện và hệ thống phân tán. Khi chọn thuật toán, cần đọc rõ giới hạn là theo giây, phút hay cửa sổ trượt; burst được phép bao nhiêu; và request vượt mức sẽ bị xử lý thế nào.

## 5. Giới hạn tần suất (frequency limiting)

**Frequency limit** tập trung vào số lần một hành động được phép xảy ra trong một khoảng thời gian hoặc trong vòng đời của một thực thể. Nó thường được diễn đạt như “tối đa N lần trong T”.

Đây thường là **một cách diễn đạt cụ thể của rate limiting**, nhấn mạnh một hành động và một chủ thể như user, thiết bị hoặc tài khoản. Nó không phải một giao thức điều tiết riêng tương đương Reactive Streams backpressure.

Ví dụ:

- Một người dùng chỉ được gửi tối đa 3 yêu cầu đặt lại mật khẩu trong 15 phút.
- Một thiết bị chỉ được thử ghép nối 10 lần trong một giờ.
- Một tenant chỉ được tạo 2 chiến dịch mỗi ngày.
- Một tài khoản chỉ được thử một thao tác nhạy cảm sau mỗi 30 giây.

Frequency limit có thể được triển khai bằng fixed/sliding window, token bucket hoặc bộ đếm kèm cooldown. Nó thường có **khóa phạm vi** rõ ràng: theo user, tài khoản, thiết bị, tenant, số điện thoại hoặc loại hành động.

Không nên dùng một khóa quá rộng. Nếu giới hạn gửi mã xác minh theo toàn hệ thống, một người dùng có thể làm cạn quota của mọi người khác. Ngược lại, chỉ giới hạn theo IP có thể không đủ nếu nhiều người dùng cùng NAT hoặc một người dùng thay đổi IP.

### 5.1. Cooldown khác với rate trung bình

Cooldown yêu cầu chờ một khoảng thời gian sau một hành động:

```text
Sau khi gửi OTP lúc 10:00:00,
không cho gửi lại trước 10:00:30.
```

Điều này khác với “tối đa 2 lần trong 1 phút”. Hai yêu cầu có thể được gửi cách nhau 1 giây rồi bị chặn cho đến khi cửa sổ thay đổi; cooldown lại đo thời gian từ hành động gần nhất. Một hệ thống có thể cần cả hai.

### 5.2. Giới hạn theo nhiều chiều

Một API có thể áp dụng đồng thời:

- 10 request/giây cho mỗi API key.
- 100 request/giây cho mỗi tenant.
- 1.000 request/giây cho toàn dịch vụ.
- Tối đa 20 request đang xử lý cho mỗi tenant.

Request phải thỏa tất cả các quota liên quan. Nếu một quota bị vượt, hệ thống cần trả lý do và thời điểm có thể thử lại khi biết được.

## 6. Throttling: trì hoãn, làm mượt hoặc bỏ dữ liệu

Trong tài liệu hệ thống, **throttling** thường được dùng như một tên gọi rộng cho việc giảm tốc lưu lượng. Tuy nhiên, operator có tên `throttle` trong thư viện stream có thể có hành vi cụ thể khác nhau.

Các kiểu thường gặp:

| Kiểu điều tiết | Hành vi | Ví dụ |
| --- | --- | --- |
| **Delay / shaping** | Giữ phần tử trong queue rồi phát theo nhịp cho phép. | Gửi tối đa 10 message/giây. |
| **Throttle-first** | Phát phần tử đầu tiên, bỏ hoặc bỏ qua các phần tử tiếp theo trong một cửa sổ. | UI chỉ phản ứng click đầu tiên trong 500 ms. |
| **Throttle-latest** | Trong cửa sổ, giữ phần tử mới nhất; khi hết cửa sổ phát nó. | UI chỉ hiển thị trạng thái mới nhất. |
| **Debounce** | Chờ một khoảng yên lặng; mỗi sự kiện mới reset timer. | Chỉ tìm kiếm sau khi người dùng ngừng gõ 300 ms. |
| **Drop on overflow** | Queue đầy thì bỏ phần tử theo chính sách. | Bỏ frame video cũ để giữ độ trễ thấp. |

Throttle-first, throttle-latest và debounce thường được dùng để điều tiết sự kiện UI hoặc tín hiệu có thể gộp. Chúng **không tương đương** với rate limiter bảo đảm quota cho API. Ví dụ debounce có thể không phát gì nếu sự kiện liên tục đến mà không có khoảng yên lặng.

### 6.1. Ví dụ chọn hành vi theo loại dữ liệu

- **Video thời gian thực:** nếu mục tiêu là hình ảnh mới nhất và độ trễ thấp, có thể bỏ frame cũ khi queue đầy.
- **Telemetry:** có thể sample hoặc aggregate theo cửa sổ, nhưng phải xác định metric nào được phép mất mẫu.
- **Thanh toán:** không được drop lệnh chỉ vì quá tải; cần queue bền vững, phản hồi từ chối rõ hoặc cơ chế retry/idempotency.
- **Tìm kiếm khi gõ:** debounce giúp tránh gửi request cho từng phím.
- **API công khai:** rate limiter thường trả lỗi quota khi vượt; nếu muốn làm mượt, gateway có thể xếp hàng trong giới hạn.

## 7. So sánh trực tiếp ba cơ chế

| Tiêu chí | Backpressure | Rate limiting | Throttling |
| --- | --- | --- | --- |
| **Câu hỏi chính** | Consumer còn nhận được bao nhiêu? | Client/tenant được phép bao nhiêu trong thời gian? | Khi quá nhanh, ta trì hoãn hoặc bỏ dữ liệu ra sao? |
| **Tín hiệu điều khiển** | Demand/capacity từ downstream. | Quota, token, counter hoặc policy. | Timer, queue, scheduler hoặc overflow policy. |
| **Phản hồi upstream** | Có thể truyền ngược qua graph. | Thường là accept/reject/delay; không nhất thiết làm nguồn giảm tốc. | Có thể làm chậm hoặc drop; tùy triển khai. |
| **Đơn vị giới hạn** | Phần tử được yêu cầu, byte hoặc capacity tùy hệ thống. | Request/time, quota hoặc hành động/time. | Sự kiện/time, nhịp phát hoặc queue. |
| **Khi consumer rảnh** | Có thể yêu cầu thêm dữ liệu. | Quota vẫn có thể chặn nếu đã hết. | Timer/policy vẫn áp dụng. |
| **Khi consumer quá tải** | Giảm demand hoặc ngừng yêu cầu thêm. | Có thể từ chối request mới theo quota. | Có thể xếp hàng, trì hoãn hoặc bỏ. |
| **Mục tiêu thường gặp** | Bảo vệ bộ nhớ và phối hợp tốc độ xử lý. | Công bằng, quota, chống lạm dụng và bảo vệ dịch vụ. | Làm mượt burst, giảm tần suất sự kiện hoặc giữ latency. |

Một cách ghi nhớ:

- Backpressure điều tiết theo **khả năng tiếp nhận hiện tại**.
- Rate limiting điều tiết theo **chính sách số lượng trong thời gian**.
- Throttling điều tiết theo **cách xử lý lưu lượng vượt nhịp cho phép**.

## 8. Kết hợp backpressure, rate limit và concurrency limit trong một pipeline

Một pipeline API có thể tổ chức như sau:

```mermaid
flowchart LR
    client["Client"] --> gateway["Rate limiter<br/>quota per API key"]
    gateway --> ingress["Bounded ingress queue"]
    ingress --> workers["Worker pool<br/>concurrency limit"]
    workers --> stream["Reactive pipeline<br/>backpressure"]
    stream --> db["Database"]
    db -. "Demand / capacity" .-> stream
    stream -. "Queue pressure" .-> workers
```

Vai trò từng lớp:

1. **Rate limiter tại gateway:** ngăn một client sử dụng quá quota hoặc vượt mức dịch vụ đã cam kết.
2. **Bounded ingress queue:** hấp thụ burst ngắn; khi đầy, gateway phải từ chối hoặc chuyển sang lưu bền vững.
3. **Worker pool:** giới hạn số tác vụ đồng thời để không cạn thread, connection hoặc memory.
4. **Reactive pipeline:** dùng demand để điều tiết lượng phần tử được đẩy qua các operator.
5. **Database:** downstream chậm sẽ làm demand giảm; pipeline không nên tiếp tục đẩy dữ liệu vào buffer vô hạn.

Các lớp này không thay thế nhau. Rate limiter bảo vệ quota nhưng không biết chính xác queue phía database đang đầy đến đâu. Backpressure phản ánh sức tiếp nhận nhưng không thực thi quota công bằng giữa các API key. Concurrency limit bảo vệ số công việc in-flight nhưng không giới hạn tổng request trong một giờ.

## 9. Ví dụ Java 17: bounded queue tạo backpressure bằng blocking

JDK cung cấp `BlockingQueue`. Khi dùng một queue có giới hạn:

- `put(value)` sẽ chờ nếu queue đầy.
- `take()` sẽ chờ nếu queue rỗng.

Đây là một dạng **backpressure kiểu blocking**: producer bị chặn khi consumer không theo kịp. Nó không phải Reactive Streams protocol, nhưng minh họa rõ cách capacity của downstream điều tiết upstream.

Mã Java 17+, lưu thành `BoundedQueueBackpressureDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedQueueBackpressureDemo {
    private static final int STOP = -1;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(2);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 6; i++) {
                    queue.put(i); // Chờ nếu queue đã có đủ 2 phần tử.
                    System.out.println("produced " + i
                            + ", queueSize=" + queue.size());
                }
                queue.put(STOP);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "producer");

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    int value = queue.take(); // Chờ nếu queue đang rỗng.
                    if (value == STOP) {
                        break;
                    }
                    System.out.println("consumed " + value);
                    Thread.sleep(250); // Giả lập consumer xử lý chậm.
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        consumer.start();
        producer.start();
        producer.join();
        consumer.join();
    }
}
```

Queue chỉ chứa tối đa 2 phần tử. Khi producer chạy nhanh hơn consumer, lệnh `put` phải chờ cho đến khi consumer lấy bớt phần tử. Vì vậy, producer không thể tiếp tục đẩy dữ liệu vô hạn vào RAM.

**Giới hạn:** nếu nguồn vật lý không thể block, thread nhận dữ liệu có thể không được phép chờ; khi đó cần chuyển sang queue/broker bền vững hoặc overflow policy. Blocking queue cũng không cung cấp quota theo user, request/second hay cancellation theo Reactive Streams.

## 10. Ví dụ Java 17: token bucket rate limiter

Ví dụ sau cài đặt một token bucket đơn giản dùng đồng hồ monotonic `System.nanoTime()`:

- Bucket bắt đầu đầy với `capacity` token.
- Token được nạp theo `tokensPerSecond`.
- `tryAcquire` trả về ngay việc có được phép tiếp tục hay không.
- `acquire` chờ đến khi đủ token.

```java
import java.util.concurrent.TimeUnit;

public final class TokenBucket {
    private final double capacity;
    private final double tokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    public TokenBucket(double capacity, double tokensPerSecond) {
        if (!Double.isFinite(capacity) || !Double.isFinite(tokensPerSecond)
                || capacity < 1 || tokensPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid bucket settings");
        }
        this.capacity = capacity;
        this.tokensPerNano = tokensPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    private void refill() {
        long now = System.nanoTime();
        long elapsed = now - lastRefillNanos;
        if (elapsed > 0) {
            tokens = Math.min(
                    capacity, tokens + elapsed * tokensPerNano);
            lastRefillNanos = now;
        }
    }

    public synchronized boolean tryAcquire() {
        refill();
        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }

    public synchronized void acquire() throws InterruptedException {
        while (true) {
            refill();
            if (tokens >= 1.0) {
                tokens -= 1.0;
                return;
            }

            long waitNanos = (long) Math.ceil(
                    (1.0 - tokens) / tokensPerNano);
            TimeUnit.NANOSECONDS.timedWait(
                    this, Math.max(1L, waitNanos));
        }
    }

    public static void main(String[] args) throws InterruptedException {
        TokenBucket limiter = new TokenBucket(5, 2);

        // Bucket ban đầu đầy: tối đa 5 request có thể qua ngay.
        for (int i = 1; i <= 7; i++) {
            if (limiter.tryAcquire()) {
                System.out.println("accepted request " + i);
            } else {
                System.out.println("limited request " + i);
            }
        }

        // acquire() chờ đến khi refill đủ một token.
        limiter.acquire();
        System.out.println("accepted after waiting");
    }
}
```

Với capacity 5 và refill 2 token/giây, bucket đầy cho phép burst ban đầu tối đa 5 request. Sau khi dùng hết token, trung bình cần khoảng 0,5 giây để có thêm một token. Kết quả thời gian chính xác phụ thuộc scheduler và thời điểm chạy, nên không nên kiểm tra demo bằng cách so sánh output theo timestamp tuyệt đối.

**Giới hạn của demo:** đây là limiter trong một JVM, đồng bộ bằng monitor, chỉ giới hạn một loại request với cost bằng 1. Trong hệ thống nhiều instance, mỗi instance có bucket riêng sẽ khiến quota tổng tăng theo số instance. Muốn áp quota toàn cụm, cần state dùng chung hoặc phân bổ quota cho từng instance bằng một giao thức nhất quán.

## 11. Giới hạn tốc độ trong hệ thống phân tán

Khi chạy nhiều replica, rate limiter cục bộ không thể tự bảo đảm quota toàn hệ thống. Ví dụ, mỗi replica cho phép 100 request/giây; nếu có 10 replica, tổng mức cho phép có thể lên tới khoảng 1.000 request/giây.

Các cách triển khai:

- **Gateway tập trung:** mọi request đi qua một điểm kiểm soát quota. Dễ quản lý chính sách nhưng gateway phải có khả năng mở rộng và sẵn sàng cao.
- **Shared counter/store:** các replica cập nhật quota trong Redis hoặc storage dùng chung bằng thao tác atomic/script. Phải tính độ trễ và tính nhất quán.
- **Quota phân bổ trước:** coordinator cấp một phần quota cho từng replica; giảm round-trip nhưng có thể lãng phí quota ở replica ít tải.
- **Hierarchical limits:** giới hạn cục bộ, theo tenant và toàn hệ thống phối hợp theo thứ tự.

### 11.1. Atomicity và race condition

Một triển khai sai thường làm:

1. Đọc counter.
2. Kiểm tra counter nhỏ hơn limit.
3. Tăng counter.

Nếu hai request cùng đọc giá trị 99 khi limit là 100, cả hai có thể cùng được chấp nhận và counter thành 101. Kiểm tra và cập nhật phải là một thao tác atomic hoặc transaction phù hợp.

### 11.2. Clock và cửa sổ thời gian

Đồng hồ hệ thống giữa các máy có thể lệch. Trong một JVM, `System.nanoTime()` phù hợp để đo thời lượng vì không phụ thuộc việc đồng hồ lịch bị chỉnh; nó không phải timestamp dùng để lưu giữa các máy. Với limiter phân tán theo cửa sổ thời gian, cần chọn nguồn thời gian và quy tắc làm tròn cửa sổ nhất quán.

### 11.3. Retry và Retry-After

Khi API từ chối vì quota, response có thể cung cấp:

- Mã trạng thái thích hợp, thường là HTTP 429 cho rate limit.
- Header `Retry-After` nếu có thể ước lượng thời điểm thử lại.
- Thông tin quota còn lại và thời điểm reset theo chính sách API.

Client không nên retry liên tục ngay lập tức khi nhận 429. Có thể dùng exponential backoff với jitter và tôn trọng `Retry-After`. Retry phải có giới hạn và idempotency key nếu request có side effect.

## 12. Chọn chính sách overflow: block, queue, reject hay drop?

Khi downstream không theo kịp, cách xử lý dữ liệu phụ thuộc mức độ quan trọng và khả năng phát lại.

| Chính sách | Hành vi | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Block** | Producer chờ queue có chỗ. | Không bỏ dữ liệu trong luồng có thể pause. | Có thể chiếm thread hoặc làm nghẽn upstream khác. |
| **Bounded queue** | Giữ burst trong capacity hữu hạn. | Giới hạn memory rõ ràng. | Queue đầy vẫn cần quyết định tiếp theo. |
| **Reject** | Trả lỗi cho producer/client. | Phản hồi rõ, không giữ thêm công việc. | Caller cần xử lý retry hoặc báo lỗi. |
| **Drop oldest** | Bỏ dữ liệu cũ để nhận dữ liệu mới. | Giữ trạng thái mới nhất, latency thấp. | Mất lịch sử. |
| **Drop latest** | Bỏ phần tử mới khi đầy. | Giữ dữ liệu đã xếp hàng trước. | Có thể bỏ trạng thái mới quan trọng. |
| **Sample/aggregate** | Giảm số phần tử bằng lấy mẫu hoặc gộp. | Giảm tải mà vẫn giữ xu hướng. | Mất chi tiết; phải phù hợp semantics. |
| **Spill to disk/broker** | Ghi dữ liệu bền vững rồi xử lý sau. | Hấp thụ burst dài hơn và có khả năng replay. | Tăng latency, storage và vận hành. |

Không nên mặc định dùng drop để “giải quyết” quá tải. Đối với giao dịch, dữ liệu có thể phải được lưu bền vững hoặc từ chối rõ để client thử lại. Đối với telemetry tần suất cao, aggregation có thể phù hợp hơn giữ mọi mẫu.

## 13. Các chỉ số cần quan sát

Một hệ thống điều tiết luồng cần theo dõi cả **tốc độ**, **khả năng tiếp nhận** và **hành động khi vượt giới hạn**.

| Metric | Ý nghĩa | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Input rate | Phần tử/yêu cầu đến mỗi giây. | Tăng đột biến hoặc vượt capacity. |
| Output/processing rate | Phần tử xử lý xong mỗi giây. | Thấp kéo dài so với input. |
| Queue depth | Số phần tử đang chờ. | Tăng liên tục, gần capacity. |
| Queue age | Tuổi phần tử cũ nhất đang chờ. | Latency tăng dù queue chưa đầy. |
| Demand / outstanding requests | Số phần tử downstream còn cho phép. | Demand bằng 0 kéo dài. |
| In-flight concurrency | Số task đang chạy. | Chạm giới hạn liên tục. |
| Rate-limit accepted/rejected | Số request được nhận/từ chối. | Tỷ lệ reject tăng bất thường. |
| Throttle delay/drop | Số phần tử bị trì hoãn hoặc bỏ. | Drop tăng có thể làm giảm chất lượng dữ liệu. |
| Retry count | Số lần client/worker thử lại. | Retry storm có thể làm quá tải nặng hơn. |

Đo theo từng tenant, route, partition hoặc consumer group khi cần tìm nguồn gây skew. Tránh đưa ID có cardinality rất lớn vào label metric nếu hệ thống giám sát không chịu được số chuỗi thời gian tăng mạnh.

## 14. Quy trình chọn cơ chế điều tiết

### Bước 1 — Xác định thứ cần bảo vệ

Đó là CPU, memory, database connection, số request của một tenant, SLA của API hay độ trễ hiển thị? Mỗi mục tiêu có thể cần một giới hạn khác nhau.

### Bước 2 — Xác định nguồn có thể pause hay không

Nếu upstream hỗ trợ demand hoặc pause/resume, backpressure là lựa chọn tự nhiên. Nếu nguồn không thể dừng, cần buffer hữu hạn, broker, drop/sample hoặc reject.

### Bước 3 — Xác định quota theo thời gian

Nếu cần giới hạn số thao tác cho client/tenant, chọn rate limiter và thuật toán cửa sổ/token bucket phù hợp. Nêu rõ rate trung bình, burst, quota dài hạn và phạm vi khóa.

### Bước 4 — Xác định hành động khi vượt mức

Quyết định chờ, reject, drop, spill hoặc trả lỗi. Nếu chờ, queue phải có giới hạn và timeout; nếu reject, response phải giúp caller biết có thể thử lại khi nào.

### Bước 5 — Giới hạn concurrency riêng

Ước lượng thời gian xử lý và số công việc in-flight. Đặt giới hạn thread, connection và task đang chạy để bảo vệ tài nguyên ngay cả khi request rate hợp lệ.

### Bước 6 — Kiểm thử burst và suy giảm downstream

Kiểm tra tải bình thường, burst ngắn, burst kéo dài, consumer chậm, queue đầy, limiter store lỗi và retry đồng loạt. Đo latency, queue age, memory và tỷ lệ reject/drop.

### Bước 7 — Kiểm tra khi chạy nhiều replica

Xác định quota là cục bộ hay toàn cụm; kiểm tra atomicity, clock, failover, phân bổ quota và hành vi khi shared store không truy cập được.

## 15. Bài tập tự đánh giá

**Bài A — Phân biệt cơ chế.** Một consumer chỉ xử lý được 500 event/giây. Upstream hỗ trợ demand. Một tenant có quota 200 request/giây. Nên dùng cơ chế nào?

**Gợi ý:** dùng backpressure để phối hợp tốc độ consumer/upstream; dùng rate limiter để áp quota tenant. Hai cơ chế giải quyết hai giới hạn khác nhau.

**Bài B — Tính backlog.** Producer phát 2.400 message/giây, consumer xử lý 1.900 message/giây. Nếu không có điều tiết, backlog tăng bao nhiêu sau 2 phút?

**Gợi ý:** chênh lệch 500 message/giây; trong 120 giây backlog tăng khoảng 60.000 message, giả sử tốc độ không đổi và không có drop hoặc scale.

**Bài C — Token bucket.** Bucket có capacity 30 token và refill 6 token/giây. Khi bucket đầy, tối đa bao nhiêu request cost 1 có thể được chấp nhận ngay? Sau khi dùng hết, cần bao lâu để có thêm 12 token?

**Gợi ý:** burst ban đầu tối đa 30 request; cần 12/6 = 2 giây để refill 12 token, giả sử không có request khác tiêu thụ token.

**Bài D — Frequency limit.** Hệ thống gửi OTP cho phép tối đa 3 lần trong 10 phút và cooldown 30 giây sau mỗi lần gửi. Hai quy tắc có trùng nhau không?

**Gợi ý:** không. Cooldown giới hạn khoảng cách giữa hai lần liên tiếp; quota giới hạn tổng số lần trong cửa sổ. Có thể cần cả hai.

**Bài E — Queue overflow.** Một pipeline xử lý thanh toán dùng queue capacity 1.000. Khi queue đầy, có nên drop oldest để giữ giao dịch mới nhất không?

**Gợi ý:** thông thường không được âm thầm drop giao dịch. Cần từ chối rõ hoặc ghi vào queue bền vững, kèm idempotency/retry và phản hồi cho client.

**Bài F — Nhiều replica.** Mỗi một trong 5 replica có local limiter 100 request/giây. Nếu traffic phân phối đều, giới hạn tổng có thể đạt bao nhiêu?

**Gợi ý:** khoảng 500 request/giây; local limiter không bảo đảm quota toàn cụm 100 request/giây. Cần shared limiter hoặc phân bổ quota tổng.

## 16. Ghi nhớ

**Backpressure** phản ánh khả năng tiếp nhận của downstream và có thể truyền demand ngược qua pipeline. **Rate limiting** thực thi chính sách số lượng request/sự kiện theo thời gian, thường theo client, tenant hoặc API. **Frequency limiting** là cách diễn đạt quota cho một hành động trong cửa sổ hoặc cooldown cụ thể. **Throttling** mô tả cách trì hoãn, làm mượt hoặc bỏ dữ liệu khi tốc độ vượt mức; ý nghĩa cụ thể tùy operator.

Để xây dựng một pipeline ổn định, hãy kết hợp các cơ chế theo mục tiêu: backpressure để phối hợp tốc độ, bounded queue để giới hạn bộ nhớ, rate limiter để bảo vệ quota, concurrency limit để kiểm soát số việc in-flight và overflow policy để quyết định dữ liệu được chờ, từ chối, lưu bền vững hay bỏ. Không có một cơ chế đơn lẻ nào thay thế được tất cả các cơ chế còn lại.
