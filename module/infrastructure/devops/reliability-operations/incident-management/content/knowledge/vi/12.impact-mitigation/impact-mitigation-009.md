# Điều chỉnh timeout, retry và circuit breaker theo bằng chứng

Trong một sự cố dịch vụ, nhiều request thất bại không chỉ vì phụ thuộc chậm hoặc ngừng hoạt động mà còn vì **cách hệ thống chờ và thử lại**. Một timeout quá dài giữ connection và thread đến khi cạn tài nguyên; retry không kiểm soát có thể khuếch đại lưu lượng; còn circuit breaker cấu hình thiếu phù hợp có thể cắt cả một phụ thuộc vừa phục hồi. Ngược lại, đặt timeout quá ngắn hoặc mở breaker quá nhạy sẽ tự biến request vốn có thể hoàn tất thành lỗi.

Bài học thuộc chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`. Mục tiêu là phát triển năng lực từ phát hiện và phân cấp sự cố, điều phối *Incident Command*, điều tra và giảm thiểu ảnh hưởng đến xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi và cải tiến runbook, diễn tập. Trọng tâm không phải “tìm một bộ số timeout tốt nhất”, mà là **dùng bằng chứng đo được để thay đổi chính sách an toàn trong đúng phạm vi và biết lúc nào cần dừng hoặc đảo lại**.

**Kết quả học tập**

1. Phân biệt timeout, deadline, retry, retry budget, backoff và circuit breaker; giải thích chúng ảnh hưởng lẫn nhau.
2. Đọc latency distribution, error rate, saturation, retry amplification và tracing để xác định một chính sách đang gây tác động.
3. Phân bổ thời gian chờ trong một yêu cầu đầu cuối, bao gồm thời gian cho các lần thử lại.
4. Quyết định khi nào **không retry**, nhất là các giao dịch có tác dụng phụ và kết quả chưa rõ.
5. Tinh chỉnh circuit breaker với ngưỡng mẫu, cửa sổ đo, thời gian mở và thử hồi phục có giới hạn.
6. Điều phối thay đổi trong Incident Command, đo trước/sau và giao lại hành động sửa chữa lâu dài.

## 1. Ba cơ chế giải quyết ba vấn đề khác nhau

| Cơ chế | Câu hỏi cần trả lời | Lợi ích khi dùng đúng | Rủi ro khi dùng sai |
|---|---|---|---|
| **Timeout / deadline** | “Đợi tối đa bao lâu khi một thao tác không còn khả năng hoàn tất có ích?” | Giải phóng tài nguyên chờ, giữ ngân sách thời gian đầu cuối | Timeout quá ngắn làm tăng lỗi; timeout phía client không hủy chắc chắn tác dụng phía server |
| **Retry** | “Sau thất bại nào, có nên thử lại, bao nhiêu lần và vào lúc nào?” | Vượt qua lỗi tạm thời, đứt kết nối ngắn hoặc throttling có thể phục hồi | Nhân tải, làm chậm hơn, tạo thao tác trùng hoặc đẩy sự cố sang phụ thuộc |
| **Circuit breaker** | “Khi phụ thuộc liên tục thất bại, có nên tạm ngừng gọi nó để tránh tổn hại thêm?” | Từ chối sớm, giảm tích tụ request và bảo vệ tài nguyên | Mở quá nhạy gây gián đoạn không cần thiết; đóng lại đột ngột gây tải dồn |

Ba cơ chế nên được xem như một **chính sách điều khiển có thứ tự**. Một request cần biết còn bao nhiêu thời gian; client chỉ thử lại khi lỗi có tính tạm thời, thao tác an toàn để lặp và còn ngân sách; breaker ngăn những lần gọi tiếp theo tới phụ thuộc đang lỗi rõ rệt. Rate limiting, load shedding và bulkhead có thể bổ sung để bảo vệ capacity, nhưng không thay thế tính đúng đắn nghiệp vụ.

### Lỗi lan truyền như thế nào?

```mermaid
flowchart LR
    U["Yêu cầu người dùng"] --> A["Service A"]
    A --> B["Service B đang chậm"]
    B --> C["Database bão hòa"]
    C --> D["Timeout tăng"]
    D --> E["Nhiều tầng tự retry"]
    E --> B
    E --> F["Connection / thread bị giữ"]
    F --> A
    X["Deadline + timeout hợp lý"] -. "Giới hạn thời gian chờ" .-> A
    Y["Retry budget + backoff"] -. "Giới hạn tải thử lại" .-> E
    Z["Circuit breaker"] -. "Dừng gọi khi phụ thuộc đang lỗi" .-> B
```

Nếu chỉ tăng timeout của Service A để “đợi thêm”, request ở A có thể giữ connection lâu hơn mà không giúp database xử lý nhanh hơn. Nếu giảm timeout rồi retry lập tức, số yêu cầu tới B lại tăng. Nếu mở breaker toàn bộ ngay sau một lỗi đơn lẻ, người dùng có thể mất khả năng dùng một dịch vụ vẫn còn đủ năng lực. **Phải quan sát và lựa chọn cả ba như một hệ thống**.

## 2. Bằng chứng nào cần xem trước khi sửa cấu hình?

Để điều chỉnh an toàn, cần đo **trạng thái người dùng**, **trạng thái phụ thuộc** và **hành vi của chính cơ chế resilience**. Chỉ nhìn một tỷ lệ 5xx tổng thể thường không đủ.

| Bằng chứng | Cách phân tích | Điều có thể gợi ý |
|---|---|---|
| **Latency distribution** | p50, p95, p99 theo endpoint, dependency, region, nhóm request và thời điểm | Tail latency tăng ở một hop; timeout client cắt trước khi upstream phản hồi |
| **Error by cause** | Timeout kết nối, timeout chờ response, reset, connection refused, 429/503, lỗi 4xx nghiệp vụ | Lỗi có thể thử lại hay không; có phụ thuộc bị throttling? |
| **Request attempts** | Số lần gọi upstream/nguồn yêu cầu thực, attempts per original request | Retry amplification đang đẩy tải lên cao |
| **Resource saturation** | In-flight, queue depth/age, CPU, connection pool, lock wait, DB I/O | Đang nghẽn tài nguyên nào; tăng timeout có giữ thêm tài nguyên không? |
| **Tracing** | Timeline từng hop, lần thử, cancel, timeout, service được gọi | Timeout phát sinh ở đâu, retry ở tầng nào, hop nào ăn hết deadline |
| **Circuit breaker telemetry** | Trạng thái, số lần trip, tỷ lệ reject, half-open probes, rolling error rate | Breaker đang bảo vệ hay đang làm mất request hợp lệ? |
| **Business outcome** | Tỷ lệ giao dịch hợp lệ hoàn tất, giao dịch trùng/thiếu, trạng thái chưa rõ | 5xx giảm có đồng nghĩa người dùng thật được phục vụ? |

### Không trộn lỗi nguyên phát với lỗi do chính cơ chế tạo ra

Một dependency có thể chậm, nhưng lỗi người dùng xuất hiện dưới dạng “deadline exceeded” ở Service A. Ngược lại, 503 do circuit breaker **từ chối tại client**, không nhất thiết đồng nghĩa B vừa trả 503. Metric cần tách:

- **Original requests:** số hành động người dùng thực sự bắt đầu.
- **Attempts:** số lời gọi đã phát, gồm các retry.
- **Timeouts by hop and phase:** hết thời gian ở kết nối, chờ response, toàn giao dịch.
- **Breaker rejections:** lời gọi bị ngăn **trước khi** gửi tới phụ thuộc.
- **Downstream errors:** lỗi thực từ phụ thuộc trong các attempts đã gửi.

Nếu chỉ tính tỷ lệ lỗi ở upstream B trên những request còn đi được tới nó, biểu đồ có thể đẹp lên khi breaker mở hoàn toàn, dù người dùng không hoàn tất giao dịch nào.

### Dữ liệu đo cũng có sai lệch

Nhận diện **coordinated omission** và lưu lượng mất do client bỏ cuộc: một load test chỉ phát request mới sau khi request trước kết thúc có thể không đại diện cho tình huống người dùng vẫn gửi đều khi hệ thống chậm. Thống kê latency chỉ trên request thành công cũng dễ che phần timeout. Khi so sánh trước/sau, giữ cách đo, phân lớp và cửa sổ thời gian tương thích; nếu không, phải nêu rõ hạn chế của bằng chứng.

## 3. Timeout và deadline: phân bổ thời gian, không chờ vô tận

**Timeout** giới hạn thời gian một thao tác có thể chờ. **Deadline** là thời điểm cuối mà toàn bộ hoạt động còn được phép kéo dài. Hai khái niệm có liên hệ nhưng không đồng nhất:

- *Connection timeout*: giới hạn thiết lập kết nối (bao gồm các giai đoạn do client/library thực sự định nghĩa).
- *Response/read timeout*: giới hạn chờ nhận dữ liệu hoặc giữa các lần đọc, phụ thuộc semantics của thư viện.
- *Per-attempt timeout*: thời gian tối đa dành cho một lần gọi đến dependency.
- *End-to-end deadline*: tổng thời gian còn lại cho cả request, gồm việc xử lý trước/sau, các hop và retry.

Tên cờ cấu hình như `timeout_ms` có thể đại diện cho **tổng thời gian** ở SDK này nhưng chỉ là **read timeout** ở SDK khác. Trước khi đổi, kiểm tra ý nghĩa của thư viện đang sử dụng, kể cả DNS, TLS, connection pool, proxy và queue wait có được tính hay không. Không tự suy rằng mọi timeout cùng đo một đoạn thời gian.

### 3.1. Deadline phải được truyền qua các tầng

Giả sử luồng checkout được thiết kế có ngân sách khoảng **2.000 ms** đến khi trả kết quả. Trong ví dụ giả định, nhóm dành:

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Xác thực, kiểm tra request và định tuyến | 200 ms |
| Kiểm tra giá/tồn kho | 500 ms |
| Lời gọi dịch vụ thanh toán | 750 ms |
| Hoàn tất trạng thái đơn và trả response | 350 ms |
| Dự phòng cho dao động/overhead | 200 ms |
| **Tổng** | **2.000 ms** |

Các con số chỉ dùng để minh họa việc phân bổ; **không** phải khuyến nghị thời gian cho hệ thống thanh toán thật. Một phần ngân sách còn lại phải tính cả queue wait, network, retry nếu có và xử lý nội bộ. Nếu tại lúc gọi thanh toán chỉ còn 400 ms, việc đặt timeout 750 ms ở hop đó có thể khiến toàn bộ deadline bị vượt. Cách thiết kế tốt là **lấy thời gian còn lại** và phân bổ cho hop, bảo đảm còn đủ thời gian xác nhận kết quả cuối và phản hồi.

Ví dụ mã giả:

```python
remaining_ms = request_deadline.monotonic_remaining_ms()
reserve_ms = 150  # Ví dụ để hoàn tất và trả response.

if remaining_ms <= reserve_ms:
    return deadline_exceeded()

attempt_timeout_ms = min(
    payment_policy.max_per_attempt_ms,
    remaining_ms - reserve_ms,
)
# Chỉ thử gọi nếu còn ngân sách và thao tác được bảo vệ về dữ liệu.
```

Đoạn này là **minh họa thiết kế**: không thể hiện một thư viện cụ thể, không phải mẫu hoàn chỉnh cho thanh toán. Truyền deadline qua nhiều hop cần làm rõ định dạng và giả định đồng hồ: ở trong một tiến trình có thể dùng *monotonic clock*; giữa các máy cần thống nhất cách mã hóa thời điểm hết hạn hoặc ngân sách còn lại và tính sai lệch đồng hồ. Tránh tính toán dựa trên đồng hồ tường không được đồng bộ mà không có biện pháp kiểm soát.

### 3.2. Chọn timeout dựa trên phân phối độ trễ và mức chấp nhận lỗi

Quy trình định tính:

1. **Lấy baseline đủ đại diện**: p50/p95/p99 theo endpoint, vùng, tải bình thường/cao điểm và loại request; đối chiếu với SLO đầu cuối.
2. **Tìm phần tail có nguyên nhân**: cold start, lock wait, GC, network, lỗi ngoại vi hay queueing. Một timeout lớn không sửa được bottleneck.
3. **Chọn ngưỡng thử nghiệm**: đủ thời gian cho request hợp lệ thông thường và phù hợp deadline đầu cuối; cân nhắc false timeout rate chấp nhận được.
4. **Tính chi phí giữ tài nguyên**: một request chờ lâu có chiếm connection, thread, memory và quota downstream hay không?
5. **Kiểm thử ở tải đại diện**: số timeout, hoàn tất nghiệp vụ, retry amplification, độ trễ tail và ảnh hưởng tới các tầng khác.
6. **Triển khai theo phạm vi kiểm soát**, lưu trạng thái trước và có ngưỡng dừng/rollback.

Không áp dụng máy móc “timeout bằng p99” cho mọi dịch vụ: p99 quan sát được có thể bị nhiễu hoặc không tính các request timeout, và phần trăm false timeout chấp nhận được phụ thuộc nghiệp vụ. Với kết nối đi xa hoặc phụ thuộc bên thứ ba, độ biến thiên có thể khác hoàn toàn với lời gọi nội bộ cùng datacenter.

### 3.3. Timeout không phải lệnh hoàn tác

Nếu client gửi lệnh tạo thanh toán rồi timeout, server hoặc nhà cung cấp **có thể đã xử lý thành công**. Ngắt kết nối không tự hủy side effect. Phải tra cứu trạng thái bằng ID/idempotency key và đối soát khi cần; **không** tự retry như thể thao tác chắc chắn thất bại. Đây là điều kiện an toàn quan trọng hơn việc chọn timeout 500 hay 800 ms.

## 4. Retry: chỉ thử lại khi có lý do và có ngân sách

Retry hữu ích cho lỗi **tạm thời và có khả năng hồi phục trong ngân sách còn lại**: connection reset ngắn, service discovery cập nhật, bị throttling và được phép thử lại. Nó không giải quyết bug logic, dữ liệu sai định dạng, thiếu quyền hoặc database bão hòa kéo dài; trong các tình huống đó retry có thể làm nặng hơn.

### Ma trận chọn retry theo loại lỗi

| Hiện tượng | Có nên retry? | Điều kiện |
|---|---|---|
| DNS/network glitch tạm thời, chưa gửi thao tác có tác dụng phụ | Có thể | Deadline còn, lỗi thực sự tạm thời, retry budget và backoff |
| HTTP 429 / 503 do overload hoặc quota | Có thể khi được hợp đồng cho phép | Tuân thủ `Retry-After` khi thích hợp, có jitter và giới hạn số lần |
| HTTP 500 từ service phụ | Có thể trong phạm vi hẹp | Đánh giá có phải lỗi tạm thời, breaker và năng lực downstream |
| HTTP 400/401/403 từ yêu cầu sai/quyền không hợp lệ | Thường không | Phải sửa request hoặc quyền; retry cùng dữ liệu ít có ích |
| Timeout của truy vấn chỉ đọc, không có side effect | Có thể | Truy vấn an toàn để lặp, còn deadline, tránh quá tải |
| Timeout sau gửi lệnh thu tiền hoặc tạo đơn | **Không retry mù quáng** | Cần idempotency key, trạng thái giao dịch đáng tin và đối soát |
| Lỗi validation hoặc xung đột nghiệp vụ không tự hết | Không | Trả lỗi có ý nghĩa cho người dùng/ứng dụng |
| Breaker đang mở vì dependency quá tải | Thường không gọi tiếp | Trả fallback/từ chối sớm theo hợp đồng; chờ half-open thăm dò |

Một lệnh **GET** thường được thiết kế không tạo side effect nhưng không thể suy ra mọi API dùng GET đều an toàn trong hệ thống thực. Ngược lại, một POST có idempotency key và lưu trạng thái bền vững có thể được retry **theo hợp đồng đã kiểm thử**. Phải dựa vào **tính chất nghiệp vụ, không chỉ HTTP method**.

### 4.1. Retry budget khác với số lần thử tối đa

- **Max attempts:** tổng số lần gửi một thao tác, thường gồm cả lần đầu. Nếu max attempts là 3, tối đa có **2 lần retry**.
- **Retry budget:** giới hạn tổng lượng công việc retry được phép tạo trong một khoảng thời gian/hệ thống, có thể dựa trên tỷ lệ request gốc hoặc token riêng.
- **Deadline:** ngăn các lần retry kéo dài quá thời gian request còn có ý nghĩa.

Chỉ giới hạn mỗi request 3 attempts **chưa đủ** nếu toàn hệ thống nhận nhiều request và ba tầng đều tự retry. Giả sử bốn tầng đều có thể gửi tối đa ba attempts, số lần gọi ở tầng sâu nhất trong kịch bản xấu có thể tăng tới \(3^4=81\) cho một yêu cầu gốc, **nếu mỗi lần thử của tầng trên kích hoạt đầy đủ các lần thử của tầng dưới**. Đây là trần ví dụ, không phải giá trị cố định ở mọi kiến trúc. Nó giải thích vì sao cần **chọn tầng thực hiện retry có chủ đích**, hạn chế retry lồng nhau và quan sát attempts per request.

### 4.2. Backoff và jitter: tránh tất cả client thử lại cùng lúc

Với backoff cấp số nhân, một chuỗi trì hoãn minh họa có thể là:

\[
b_k = \min(b_{\max},b_0 \times 2^k)
\]

trong đó \(b_0\) là độ trễ khởi đầu, \(b_{\max}\) là trần và \(k\) là chỉ số retry. Dùng **jitter** để rải thời điểm retry, tránh hàng nghìn client đồng thời dồn tải sau một thời gian chờ giống nhau.

Ví dụ *full jitter* chọn ngẫu nhiên thời gian trong khoảng từ 0 đến \(b_k\); thuật toán thực tế phải phù hợp deadline, chính sách quota và đặc tính client. `Retry-After` do server cung cấp cũng cần được xem xét theo hợp đồng; không được để một header không được kiểm chứng khiến request vượt deadline hoặc trì hoãn vô hạn.

**Nhầm lẫn quan trọng:** backoff không biến một thao tác **không an toàn để lặp** thành an toàn. Nếu kết quả thanh toán chưa rõ, chờ thêm một giây rồi thu tiền lần nữa vẫn có thể gây trùng giao dịch.

### 4.3. Pseudocode retry có kiểm soát

Đoạn sau mô tả luồng **đọc dữ liệu không có tác dụng phụ**. Các thành phần clock, retry policy và breaker chỉ là giao diện giả định, không phải mã production:

```python
async def fetch_catalog_safely(catalog, deadline, budget, breaker):
    max_attempts = 3  # Tổng attempts; con số minh họa.

    for attempt in range(max_attempts):
        if deadline.remaining_ms() <= 0:
            raise DeadlineExceeded()

        if not breaker.allow():
            raise DependencyUnavailable("circuit_open")

        # Không tạo retry nếu không có ngân sách retry của toàn dịch vụ.
        if attempt > 0 and not budget.try_take_retry_token():
            raise DependencyUnavailable("retry_budget_exhausted")

        timeout_ms = min(
            200,  # Ngưỡng minh họa từ policy đã thử nghiệm.
            deadline.remaining_ms(),
        )
        try:
            result = await catalog.read(timeout_ms=timeout_ms)
            breaker.observe_success()
            return result
        except TransientDependencyError as error:
            breaker.observe_failure(error)
            if attempt == max_attempts - 1:
                raise

            sleep_ms = retry_policy.jittered_delay(attempt, error)
            if sleep_ms >= deadline.remaining_ms():
                raise DeadlineExceeded()
            await sleep(sleep_ms)

    raise DependencyUnavailable("unexpected_exit")
```

Mã giả bỏ qua nhiều chi tiết cần giải quyết trong hệ thống thật: half-open probe ownership, circuit breaker thread safety, cancellation, error classification theo SDK, circuit/budget race, cách giới hạn per-attempt timeout khi chỉ còn ít thời gian và xử lý khi retry bị từ chối sau khi ghi. **Không sao chép sang giao dịch ghi** mà chưa thiết kế idempotency, đối soát và hợp đồng chính xác.

## 5. Circuit breaker: giảm tích tụ lỗi, không chữa phụ thuộc hỏng

Circuit breaker theo dõi kết quả các lời gọi tới một phụ thuộc và có thể **ngăn gọi mới tạm thời** khi dấu hiệu thất bại vượt ngưỡng. Nó bảo vệ phía gọi khỏi việc chờ, retry và giữ tài nguyên vô ích; phụ thuộc có thời gian hồi phục khi giảm tải.

### Ba trạng thái khái niệm

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Đủ mẫu và tỷ lệ lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian mở / đến mốc thăm dò
    HalfOpen --> Closed: Số probe giới hạn đạt tiêu chí hồi phục
    HalfOpen --> Open: Probe thất bại hoặc chưa ổn định
```

- **Closed:** cho các lời gọi đi qua, ghi nhận kết quả. “Closed” không có nghĩa phụ thuộc chắc chắn khỏe; nó chỉ là breaker hiện cho phép gọi.
- **Open:** phần lớn lời gọi mới bị từ chối ngay hoặc đi vào fallback an toàn; không tiếp tục gọi upstream chỉ để “thử vận may”.
- **Half-open:** chỉ một lượng nhỏ lời gọi thăm dò đi tới upstream, tránh vừa phục hồi đã nhận 100% traffic.

### 5.1. Không mở breaker chỉ vì một vài lỗi lẻ

Một chính sách breaker thường cần xác định:

| Cấu hình | Ý nghĩa | Rủi ro nếu đặt sai |
|---|---|---|
| **Failure classification** | Loại lỗi nào được tính: timeout, connect error, 5xx, một số slow call | Đếm cả 400/403 do caller sai có thể cắt một dependency đang khỏe |
| **Rolling window** | Cửa sổ thời gian hoặc số lượng request được dùng để tính tỷ lệ | Cửa sổ quá ngắn gây dao động, quá dài phản ứng chậm |
| **Minimum sample count** | Phải có đủ lời gọi trước khi kết luận tỷ lệ lỗi đáng kể | Một request thất bại trên tổng một request thành 100% lỗi |
| **Trip threshold** | Ngưỡng tỷ lệ lỗi/slow call dẫn tới Open | Quá thấp tự cắt dịch vụ; quá cao giữ request đang thất bại |
| **Open duration** | Thời gian chờ trước khi cho phép probe | Quá ngắn gây thử lại liên tục, quá dài trì hoãn khôi phục |
| **Half-open concurrency** | Số request probe được phép | Quá nhiều dồn tải, quá ít dễ kết luận sai do nhiễu |
| **Breaker scope** | Theo endpoint, host, region, dependency hay tenant | Phạm vi quá rộng kéo theo lỗi khác; quá hẹp không cắt được tải chung |
| **Fallback/rejection policy** | Điều xảy ra khi Open | Có thể trả thành công giả hoặc gọi thêm một dependency cũng đang lỗi |

Một cấu hình breaker chỉ có ý nghĩa khi hiểu lưu lượng và topology. Ví dụ, 50% lỗi trên hai request không đủ chắc chắn như 50% trên 1.000 request; nhưng một phụ thuộc có lưu lượng rất thấp vẫn có thể gặp lỗi nặng, cần cơ chế cảnh báo hoặc health check khác thay vì đợi đủ mẫu tùy tiện.

### 5.2. Phạm vi breaker cần khớp failure domain

Nếu chỉ region A của Recommendation API lỗi, mở breaker **toàn bộ Recommendation ở mọi vùng** có thể làm mất chức năng với vùng B đang khỏe. Nếu nhiều instance cùng dùng một database sập, chỉ mở breaker theo từng instance có thể không giảm đủ tải. Cần biết địa chỉ route, pool, region, tenant và phụ thuộc chung để chọn phạm vi.

Breaker cũng cần phân biệt **read** và **write** nếu hai loại gọi có độ quan trọng, timeout và tính an toàn khác nhau. Không dùng một fallback “trả danh sách rỗng” của tính năng gợi ý cho lệnh xác nhận thanh toán.

### 5.3. Half-open là thăm dò có giới hạn, không mở ồ ạt

Khi hết thời gian Open, có thể cho **một số probe** đi qua để kiểm tra độ trễ, kết quả đúng và năng lực xử lý. Thử nghiệm theo phạm vi nhỏ, dùng *hysteresis* hoặc điều kiện đủ ổn định trước khi đóng hoàn toàn. Nếu upstream vừa khôi phục nhưng cache lạnh hoặc queue còn cao, tăng traffic quá nhanh có thể làm nó sập lần nữa.

Cần lưu ý một thay đổi cấu hình breaker có thể **reset số liệu thống kê hoặc trạng thái** tùy thư viện; không tự suy rằng đổi threshold chỉ ảnh hưởng các request tương lai. Ghi lại rule/revision, kiểm tra trạng thái từng instance và quan sát request thực tế sau thay đổi.

### 5.4. Circuit breaker khác bulkhead và rate limit

| Cơ chế | Quyết định dựa trên | Bảo vệ điều gì? |
|---|---|---|
| Circuit breaker | Lỗi/độ trễ của phụ thuộc trong thời gian quan sát | Ngừng gọi đường đang không khỏe |
| Bulkhead | Hạn mức tài nguyên dùng đồng thời theo lớp công việc | Không để một đường chiếm hết pool |
| Rate limit | Số/cost request được phép đến trong một khoảng | Ngăn tải vượt ngân sách chính sách |
| Load shedding | Năng lực còn lại và độ bão hòa hiện tại | Từ chối sớm khi quá tải |

Khi database bão hòa, **breaker một mình không đủ** nếu các caller khác vẫn mở connection. Có thể kết hợp giới hạn concurrency, backpressure và load shedding để giảm áp lực đầu cuối.

## 6. Phân biệt tín hiệu “phụ thuộc chậm” với “client cấu hình sai”

Khi thấy timeout tăng, đừng tự động kéo timeout lên hoặc hạ xuống. Một quy trình chẩn đoán nên đi theo chuỗi:

1. **Đúng endpoint/region nào?** Phân tách request theo operation, phiên bản, kích thước dữ liệu và vùng.
2. **Thời gian đi đâu?** Tracing thể hiện queue wait, DNS/connect/TLS, network, xử lý downstream, DB lock, response serialization?
3. **Có dấu hiệu saturation không?** Connection pool cạn, CPU tăng, backlog hoặc retry tăng?
4. **Timeout do client hay do upstream?** Giá trị cấu hình và sự kiện actual timeout có khớp không, proxy hay service mesh có cắt sớm hơn không?
5. **Request có thực sự được hủy không?** Server tiếp tục xử lý sau khi client đã bỏ cuộc có gây tải và side effect không?
6. **Nếu thay đổi policy, điều gì sẽ đo để biết đúng?** Tỷ lệ hoàn tất nghiệp vụ, attempt amplification, in-flight và lỗi dữ liệu.

**Không dùng kết quả “latency giảm” làm bằng chứng duy nhất** nếu hệ thống loại bỏ các request chậm khỏi mẫu đo bằng cách timeout sớm. Cần đo latency của cả request hoàn tất, tỷ lệ timeout, tỷ lệ từ chối và đầu ra nghiệp vụ.

## 7. Quy trình ra quyết định trong Incident Command

```mermaid
flowchart TD
    A["Sự cố: timeout / lỗi / retry tăng"] --> B["IC xác nhận tác động và mở điều phối"]
    B --> C["Technical lead thu trace, latency, attempts, saturation"]
    C --> D{"Nguồn tác động chính là gì?"}
    D -->|Chờ quá lâu| E["Xem lại timeout / deadline / pool"]
    D -->|Retry khuếch đại| F["Giảm retry, tăng backoff, áp retry budget"]
    D -->|Phụ thuộc thất bại kéo dài| G["Circuit breaker / cô lập / fallback an toàn"]
    E --> H["Kiểm tra dữ liệu và tính an toàn của phương án"]
    F --> H
    G --> H
    H --> I{"Phù hợp rủi ro nghiệp vụ?"}
    I -->|Chưa| J["Từ chối có kiểm soát, tham vấn dữ liệu/nghiệp vụ"]
    J --> C
    I -->|Có| K["IC chốt owner, phạm vi, ngưỡng dừng và rollback"]
    K --> L["Áp dụng thay đổi có audit và theo dõi"]
    L --> M{"Người dùng tốt hơn, tải/dữ liệu an toàn?"}
    M -->|Không| N["Dừng, đánh giá lại, hoàn tác khi an toàn"]
    N --> C
    M -->|Có| O["Theo dõi ổn định, thông báo, sửa nguyên nhân"]
```

### Bước 1 — Xác nhận ảnh hưởng của người dùng và hệ thống

Incident Commander (IC) phân cấp theo quy định SEV của tổ chức, dựa trên chức năng bị hỏng, số khách hàng, thời gian, tỉ lệ giao dịch thành công, tính đúng đắn dữ liệu và tốc độ lan rộng. Không suy cấp độ chỉ từ CPU hay số timeout tổng. *Technical lead* trình bày **số request gốc, số attempts, nơi phát sinh retry, p95/p99, lỗi theo nguyên nhân, tình trạng pool/queue và trạng thái breaker**.

### Bước 2 — Chọn giả thuyết và biện pháp có thể kiểm chứng

Những quyết định minh họa:

- “Client timeout 3 giây nhưng proxy đã cắt tại 1 giây; cần xác định cấu hình nào kiểm soát đường thực tế trước khi thay đổi.”
- “Một service gọi dependency ba lần khi nó đang 503; giảm retry tối đa, tăng backoff và có circuit breaker đã thử nghiệm để cắt tải.”
- “Đường phụ gợi ý đang chờ đồng bộ khiến checkout nghẽn; có thể mở breaker hoặc tắt feature flag để luồng chính tiếp tục, nhưng không bỏ qua xác thực/thanh toán.”
- “Lệnh thanh toán timeout ở client và chưa rõ kết quả; tạm ngừng retry và đối soát theo idempotency key trước khi thử lại.”

**Mỗi giả thuyết cần chỉ số thành công và phương án thất bại.** Không cần biết chính xác mọi root cause mới được giảm thiểu, nhưng phải biết thay đổi dự kiến cắt đường tác động nào và rủi ro nếu dự đoán sai.

### Bước 3 — Chốt phạm vi và quyền quyết định

**IC** thống nhất mục tiêu, mức ưu tiên, phạm vi và mốc kiểm tra; **on-call/technical lead** xác minh ý nghĩa cấu hình, thực hiện, đo tác động; **communications lead** thông báo phần người dùng đang chịu ảnh hưởng và tiến trình khôi phục. Huy động chuyên gia nghiệp vụ/dữ liệu/bảo mật nếu thay đổi liên quan giao dịch ghi, quyền truy cập hoặc hậu quả khó đảo ngược.

Ghi trạng thái trước như **service/endpoint, SDK/version, timeout theo loại, max attempts, retry budget, backoff/jitter, breaker threshold/window/scope, fallback**, cùng người thao tác và thời điểm. Đảm bảo có khả năng truy lại cấu hình ban đầu, nhưng không tự động khôi phục trạng thái cũ nếu nó đang gây tổn hại.

### Bước 4 — Thay đổi có kiểm soát, tránh chồng chéo

Ưu tiên điểm áp dụng nhỏ nhất đủ hiệu quả: một dependency, một endpoint, một region hoặc một phiên bản client. Nếu cần can thiệp toàn cục vì rủi ro dữ liệu đang tăng, đặt mốc kiểm tra nhanh, giảm tối đa thay đổi đồng thời và ghi lý do.

Theo dõi **config đã đổi → request thực sự áp dụng config → tác động người dùng cải thiện**. Một số SDK, proxy hoặc service mesh có cache, policy precedence hoặc rollout chậm; nhìn dashboard cấu hình thành công chưa đủ. Khi điều chỉnh cùng lúc timeout, retry và breaker, có thể khó xác định thay đổi nào tạo tác động; nên chia thành bước khi mức khẩn cấp cho phép.

### Bước 5 — Quyết định tiếp tục, dừng hoặc chuyển phương án

Đừng tiếp tục siết timeout nếu số giao dịch hoàn tất giảm; đừng bật retry nếu downstream vừa bị quá tải; đừng đóng breaker ngay khi một probe thành công. Nếu có tác dụng dữ liệu bất thường hoặc retry tạo giao dịch trùng, **chặn nguồn gây hại trước**, đối soát và escalations thay vì tối ưu độ trễ cho bằng được.

Theo dõi ổn định trong cửa sổ phù hợp với cơ chế lỗi, vì rò rỉ connection hoặc retry storm có thể tái diễn sau một khoảng thời gian dài. Cập nhật trạng thái: **đã giảm tác động**, **đã khôi phục luồng chính**, **còn suy giảm tính năng**, hay **đã sửa nguyên nhân lâu dài**.

## 8. Tình huống xuyên suốt: retry storm do database chậm

**Bối cảnh giả định:** Checkout API gọi Inventory API để kiểm tra tồn kho. Inventory dùng database đang chịu lock contention sau một đợt batch. Một thay đổi client mới làm timeout từ 800 ms xuống 300 ms và tự retry hai lần ngay lập tức. Request gốc chưa hẳn thất bại, nhưng nhiều lời gọi Inventory còn đang chạy sau khi client bỏ cuộc.

Số liệu minh họa dùng để suy luận, **không phải ngưỡng SLO hoặc khuyến nghị production**:

| Mốc | Bằng chứng | Quyết định / ý nghĩa |
|---|---|---|
| 10:02 | Checkout p95 tăng từ 500 ms lên 3 giây; tỷ lệ đơn thất bại tăng | IC mở sự cố, ưu tiên tác động đến đặt hàng |
| 10:05 | Trace cho thấy Inventory query lock wait cao, client timeout 300 ms | Timeout chưa phù hợp với thời gian xử lý dưới tải hiện tại |
| 10:08 | Số attempts/checkout request tăng từ gần 1 lên khoảng 2,7; connection DB tăng | Retry góp phần khuếch đại áp lực lên Inventory |
| 10:10 | Đội kỹ thuật giới hạn retry và đặt backoff/jitter theo policy đã kiểm thử | Chặn phần tải thứ cấp thay vì tăng liên tục số lần thử |
| 10:12 | Tạm giới hạn batch gây lock contention và giữ concurrency của Inventory trong ngân sách DB | Xử lý điểm nghẽn và giảm nguồn tải |
| 10:15 | Attempts per request giảm, DB lock wait giảm; checkout vẫn lỗi ở một số nhóm | Có bằng chứng giảm tải nhưng **chưa** khôi phục đầy đủ |
| 10:22 | Tỷ lệ đặt hàng hợp lệ và p95 trở về ngưỡng chấp nhận; đối soát đơn dở dang | Có bằng chứng luồng chính phục hồi, tiếp tục quan sát |
| Sau ổn định | Phân tích query, transaction lock, timeout/deadline, retry policy và test tải | Sửa nguyên nhân và ngăn tái diễn |

### Nên tăng timeout từ 300 lên 800 ms ngay không?

**Không thể trả lời chỉ từ một biểu đồ.** Nếu 300 ms tạo false timeouts trong khi Inventory thường hoàn tất an toàn ở 500 ms và checkout còn đủ deadline, điều chỉnh timeout có thể giúp giảm retry thừa. Nhưng nếu database đang không thể phục vụ, tăng timeout có thể giữ thêm connection và làm mất khả năng xử lý request mới. Quyết định nên đi kèm phân tích **phân phối latency, số in-flight, tài nguyên DB, request đã thành công sau khi client timeout** và các mốc đánh giá lại.

### Circuit breaker trong tình huống này nên được dùng ra sao?

Nếu Inventory thực sự liên tục thất bại và checkout có cơ chế từ chối **an toàn**, breaker có thể ngăn retry vô ích. Nhưng không được trả “còn hàng” khi không kiểm tra được tồn kho. Hành vi phù hợp có thể là trả trạng thái tạm không thể xác nhận đơn, thay vì giả mạo thành công. Khi Inventory phục hồi, half-open probes cần có giới hạn, theo dõi độ đúng và không làm DB quá tải lần nữa.

### Bài học

Điều chỉnh resilience policy phải gắn với **nguồn lỗi và rủi ro dữ liệu**, không tối ưu riêng request latency. Thử lại ít hơn đôi khi giúp tỷ lệ thành công chung tăng nếu nó giải phóng dependency; ngược lại, với lỗi mạng rất ngắn và phụ thuộc khỏe, một retry an toàn trong ngân sách có thể mang lại lợi ích.

## 9. Tình huống dữ liệu nhạy cảm: thanh toán timeout không rõ kết quả

**Bối cảnh giả định:** Client gọi Payment Gateway để thu tiền. Gateway trả chậm, client timeout sau khi gửi payload; người dùng có thể bấm “Thanh toán” lần nữa. Không có bằng chứng giao dịch trước đã thất bại.

Không nên thực hiện “giảm timeout, tăng retry” theo thói quen. Một kế hoạch an toàn hơn:

1. **Gắn định danh idempotency** được thiết kế cho thao tác thanh toán và dùng lại khi truy vấn/thử lại theo hợp đồng nhà cung cấp.
2. **Ghi nhận kết quả chưa rõ** khi request đã gửi nhưng không nhận được phản hồi xác định; không biến timeout thành “chưa thu tiền”.
3. **Tra cứu trạng thái** từ phía nhà cung cấp hoặc qua sự kiện xác nhận đáng tin, đồng bộ và đối soát các bản ghi nội bộ.
4. **Chặn retry mù quáng** từ client/worker khi chưa có cơ chế bảo vệ. Có thể giới hạn tiếp nhận thanh toán mới hoặc đặt giao dịch ở trạng thái pending để tránh tổn hại.
5. Chỉ sau khi có bằng chứng trạng thái và cơ chế chống trùng mới thử lại, hoàn tiền, hủy hoặc bù trừ theo quy trình nghiệp vụ.

Circuit breaker trong trường hợp này có thể bảo vệ hệ thống khỏi một gateway đang lỗi nhưng khi Open, checkout phải phản hồi **trung thực**: không thông báo thu tiền thành công nếu chưa xác nhận. Đội ứng trực cần phối hợp người phụ trách thanh toán, dữ liệu và hỗ trợ khách hàng.

## 10. Khi fallback là không an toàn

Thành công của breaker phụ thuộc rất nhiều vào **nhánh xảy ra khi đường chính bị chặn**.

| Loại lời gọi | Fallback có thể chấp nhận khi đã kiểm thử | Fallback không được phép coi là thành công |
|---|---|---|
| Gợi ý sản phẩm | Danh sách rỗng hoặc gợi ý phổ biến được phép công bố | Chặn luôn trang sản phẩm vì dịch vụ phụ chậm |
| Metadata bổ sung | Bỏ trường tùy chọn, hiển thị trạng thái suy giảm | Gắn nhầm thông tin của người dùng khác |
| Báo cáo thống kê | Bản snapshot với thời điểm rõ nếu nghiệp vụ cho phép | Giả là dữ liệu thời gian thực |
| Kiểm tra tồn kho | Từ chối/đặt pending khi không xác minh được | Mặc định còn hàng và xác nhận đơn |
| Xác thực/phân quyền | Chế độ bảo vệ theo chính sách truy cập | Tắt kiểm tra quyền khi dependency lỗi |
| Thanh toán | Trạng thái chưa rõ, tra cứu và đối soát | Tự thông báo “thành công” hoặc thử thu tiền vô điều kiện |

Khi không có fallback an toàn, **từ chối sớm có chủ đích** thường tốt hơn tiếp tục gọi một phụ thuộc đã chắc chắn lỗi. Tuy nhiên, người dùng sẽ chịu gián đoạn rõ ràng; phải đo và truyền thông phần tác động này, không che bằng success rate trên những request còn được xử lý.

## 11. Mẫu runbook thay đổi resilience policy

Mẫu YAML sau dùng để **ghi quyết định trong sự cố**, không phải cấu hình thực thi của một SDK/service mesh. Các con số policy cần lấy từ baseline, thử nghiệm và quy trình phê duyệt của hệ thống thật.

```yaml
incident_id: "INC-EXAMPLE-709"
service: "checkout"
dependency: "inventory-api"
operation: "check_stock"
phase: "impact_mitigation"
severity: "Theo thang SEV nội bộ"
decision:
  incident_commander: "IC ca trực"
  technical_owner: "On-call checkout/inventory"
  communications_owner: "Communications lead"
  data_owner: "Owner đơn hàng và tồn kho"
impact:
  observed: "Checkout timeout; attempts tăng; Inventory DB lock wait cao"
  critical_journey: "Xác nhận đơn hàng đúng và an toàn"
  data_risk: "Không xác nhận tồn kho khi chưa có bằng chứng"
baseline:
  end_to_end_slo: "Tham chiếu mục tiêu thực tế của checkout"
  original_rps: "Đo theo request gốc"
  attempt_ratio: "Đo attempts / original request"
  per_attempt_timeout: "Ghi giá trị và semantics của SDK"
  end_to_end_deadline: "Ghi deadline truyền giữa các hop"
  retry_policy: "Ghi max attempts, budget, backoff và jitter"
  circuit_breaker: "Ghi scope, window, sample, threshold, open/half-open"
hypothesis: "Retry sau timeout làm tăng tải lên Inventory đang chờ lock"
planned_changes:
  - "Giảm retry khuếch đại và giới hạn toàn tuyến"
  - "Duy trì deadline; chỉ đổi timeout khi có bằng chứng"
  - "Áp breaker/fallback từ chối an toàn khi phụ thuộc không khỏe"
preconditions:
  - "Biết rõ loại lỗi và thao tác có an toàn để retry không"
  - "Chức năng checkout không bỏ qua xác minh tồn kho"
  - "Có số liệu phân tách request gốc, attempts, timeout, breaker reject"
scope: "Endpoint check_stock ở phạm vi được đánh giá"
expected_results:
  - "Attempts per original request và DB in-flight giảm"
  - "Checkout hoàn tất đúng, p95 và tỷ lệ lỗi cải thiện"
  - "Không xuất hiện đơn hoặc cập nhật tồn kho sai"
stop_conditions:
  - "Tỷ lệ giao dịch hoàn tất hợp lệ giảm thêm"
  - "Breaker reject tăng nhưng phụ thuộc đã khỏe"
  - "Phát sinh trạng thái dữ liệu không nhất quán"
  - "Retry hoặc DB saturation tiếp tục tăng"
failure_response: "Dừng mở rộng; đánh giá rollback an toàn hoặc cô lập phụ thuộc"
verification:
  - "Metric latency p50/p95/p99 gồm timeout và kết quả thất bại"
  - "Trace theo hop và theo lần thử"
  - "Breaker state, half-open probes, số request bị reject"
  - "DB pool, lock wait, queue age và tỷ lệ checkout thành công"
  - "Đối soát đơn trạng thái chưa xác định"
remaining_impact: "Một phần request có thể bị từ chối an toàn khi Inventory lỗi"
review_at: "Theo mốc IC xác nhận và lúc bàn giao ca"
restoration:
  - "Điều tra nguyên nhân lock contention và sửa"
  - "Kiểm thử tải/retry storm; nới policy theo canary khi an toàn"
  - "Theo dõi tính đúng đắn và độ ổn định qua cửa sổ phù hợp"
follow_up:
  - "Cập nhật SLO, dashboard, alert và runbook"
  - "Postmortem không đổ lỗi và diễn tập resilience"
```

Trong runbook thực tế cần bổ sung **đường dẫn cấu hình, bản phát hành/SDK, phạm vi propagation, quy trình rollback, quyền sửa và nơi xem trace/metric**. Không lưu token hoặc thông tin bí mật vào nhật ký sự cố.

## 12. Kiểm chứng tác động sau khi điều chỉnh

Để kết luận một thay đổi thực sự giúp hệ thống, cần kiểm chứng đồng thời các lớp:

| Lớp | Bằng chứng đạt | Dấu hiệu phương án sai hoặc chưa đủ |
|---|---|---|
| **Config có hiệu lực** | Giá trị timeout/retry/breaker mới được nạp ở đúng instance và scope | Dashboard đổi nhưng client cũ, proxy hoặc route khác còn dùng policy cũ |
| **Amplification giảm** | Attempts/original request giảm; retry rate có giới hạn | Attempts vẫn tăng do retry ở tầng khác hoặc client bên ngoài |
| **Điểm nghẽn bớt áp lực** | DB pool, queue wait, in-flight, downstream saturation giảm | Retry giảm nhưng lock contention vẫn kéo dài; bottleneck chưa xử lý |
| **Breaker hoạt động đúng** | Open khi dependency lỗi đủ điều kiện, half-open probe giới hạn, đóng lại khi ổn định | Trip vì ít mẫu hoặc chặn toàn bộ region khỏe |
| **Luồng chính hồi phục** | Tỷ lệ giao dịch hoàn tất hợp lệ, p95/p99, lỗi và từ chối có chủ đích trong mức chấp nhận | 5xx giảm nhưng tỷ lệ giao dịch pending/từ chối vẫn cao |
| **Dữ liệu đúng** | Không có thao tác trùng, thiếu hoặc sai; kết quả chưa rõ được đối soát | Client timeout rồi retry gây thu tiền hoặc tạo đơn lặp |
| **Ổn định theo thời gian** | Quan sát qua tải đại diện; không tái phát khi breaker đóng và backlog giảm | Một số phút xanh trong lúc breaker mở hoàn toàn rồi tái diễn |

Nếu kết quả **không đạt**, không coi thay đổi là thành công chỉ vì metric cục bộ tốt. IC có thể điều chỉnh lại một policy, cô lập phụ thuộc, giảm chức năng hoặc chọn chiến lược khác phù hợp rủi ro. Cần tránh *config thrashing*: thay ngưỡng liên tục khiến số liệu khó đọc và hệ thống dao động.

### Hysteresis và thời gian quan sát

Đặt điều kiện trở lại bình thường nghiêm ngặt hơn điều kiện kích hoạt biện pháp bảo vệ khi phù hợp: ví dụ breaker chỉ đóng sau một số probe đủ đại diện, retry budget tăng chậm hơn so với tốc độ siết khi quá tải. Không có khoảng thời gian tối thiểu chung; lỗi tích tụ theo giờ cần quan sát lâu hơn sự cố thoáng qua một phút.

## 13. Truyền thông khi hệ thống đang suy giảm

Timeout, retry và breaker là chi tiết kỹ thuật. Người dùng và bên liên quan cần biết **chức năng nào hiện hoạt động, yêu cầu nào bị trì hoãn/từ chối và trạng thái khôi phục đã được xác minh tới đâu**.

Ví dụ thông báo nội bộ trong quá trình giảm thiểu:

> “Checkout đang có độ trễ và lỗi tăng do phụ thuộc kiểm tra tồn kho phản hồi chậm. Đội ứng trực đã giới hạn retry và bật cơ chế bảo vệ để giảm tải lên phụ thuộc. Một phần yêu cầu có thể được từ chối tạm thời thay vì chờ lâu; chúng tôi đang theo dõi giao dịch hoàn tất và tính đúng đắn dữ liệu. Chưa xác nhận khôi phục đầy đủ. Cập nhật tiếp theo theo mốc IC đã thông báo.”

Sau khi có bằng chứng:

> “Tỷ lệ đặt hàng hợp lệ đã cải thiện và độ trễ đang trở về mức chấp nhận. Hệ thống vẫn áp dụng giới hạn thử lại và có thể từ chối một phần yêu cầu khi dịch vụ tồn kho bất ổn. Đội tiếp tục kiểm tra giao dịch chưa rõ và theo dõi trước khi gỡ biện pháp tạm thời.”

Không gán thời hạn khôi phục cụ thể nếu chưa có dữ kiện. Với giao dịch thanh toán/đơn hàng, ưu tiên thông điệp có thể giúp khách hàng **kiểm tra trạng thái** thay vì bấm thử lại liên tục.

## 14. Phục hồi chính sách sau khi phụ thuộc ổn định

Nới timeout, retry hoặc đóng breaker không nên là thao tác “đặt lại như cũ” vô điều kiện:

1. **Xác nhận nguyên nhân đã được kiểm soát:** database hết lock contention, dịch vụ phụ phục hồi, lỗi mạng/triển khai được sửa hoặc có thiết kế fallback đúng.
2. **Xác nhận capacity và backlog:** phụ thuộc còn headroom, các request/job tồn, queue, cache và connection pool ở trạng thái an toàn.
3. **Giữ retry budget:** nới dần nếu cần, không để nhiều tầng cùng bật retry toàn phần.
4. **Thăm dò và mở traffic có kiểm soát:** half-open với số probe giới hạn, tăng tải theo bậc sau khi có bằng chứng thành công; giữ ngưỡng dừng.
5. **Đối soát dữ liệu:** các giao dịch chưa xác định, duplicate effects, việc bị từ chối có chủ đích phải có đường xử lý.
6. **Đóng vòng lặp:** cập nhật trạng thái khách hàng, bàn giao ca, gỡ workaround có owner và tạo action item postmortem, thử nghiệm tải, diễn tập.

Một policy tạm thời có thể trở thành **nợ vận hành** nếu không có owner và mốc review; chẳng hạn breaker bị giữ Open lâu làm chức năng phụ biến mất, hoặc retry bị tắt khiến lỗi mạng ngắn không còn được chịu đựng. Hãy phân biệt **biện pháp thời sự cố** với **thay đổi cấu hình dài hạn** đã được kiểm thử và phê duyệt.

## 15. Sai lầm thường gặp

| Ngộ nhận | Vì sao nguy hiểm | Cách xử lý đúng |
|---|---|---|
| “Timeout cao hơn luôn giúp request thành công.” | Giữ tài nguyên lâu hơn, có thể làm cạn pool | Xem deadline, latency tail, saturation và outcome nghiệp vụ |
| “Timeout thấp giúp cắt lỗi nhanh, cứ retry nhiều lần.” | Retry storm khiến dependency yếu càng quá tải | Giới hạn attempts, budget, backoff/jitter và đo amplification |
| “Client timeout nghĩa là server chưa thực hiện giao dịch.” | Có thể tạo thu tiền/đơn hàng trùng | Idempotency key, truy vấn trạng thái và đối soát |
| “Mọi 5xx đều nên retry.” | Lỗi logic/overload có thể không hết khi thử lại | Phân loại lỗi theo semantics và khả năng hồi phục |
| “HTTP method GET/POST đủ để quyết định retry.” | API có thể không tuân idempotency như kỳ vọng | Dựa vào hợp đồng nghiệp vụ và tác dụng phụ thực tế |
| “Breaker mở là upstream đã hỏng hoàn toàn.” | Breaker có thể trip sai do ít mẫu hoặc config | Kiểm tra sample, rolling window, scope và telemetry |
| “Breaker đóng rồi không cần giám sát.” | Tải dồn khi phụ thuộc vừa phục hồi | Half-open probe, tăng lưu lượng dần, theo dõi quá tải |
| “Lỗi giảm nghĩa là dịch vụ khôi phục.” | Breaker có thể chặn mọi lời gọi, người dùng vẫn không hoàn tất | Đo request gốc, breaker rejects, success rate đầu cuối |
| “Cứ chỉnh một tham số rồi nhìn CPU là đủ.” | Bỏ qua dữ liệu, retry ở tầng khác, queue và SLO | So sánh trước/sau đa lớp, ghi giả thuyết và ngưỡng dừng |
| “Sau sự cố cứ khôi phục tất cả ngưỡng cũ.” | Có thể gây lại retry storm hoặc cắt request bất ngờ | Nới có kiểm soát và có bằng chứng phụ thuộc đã đủ năng lực |

## 16. Bài tập tình huống

**Tình huống A — Timeout chồng nhau.** Checkout có deadline đầu cuối 2 giây, nhưng Service B đặt timeout 3 giây cho một dependency và proxy trước B cắt kết nối sau 1 giây. Đội đề nghị tăng timeout của Checkout lên 5 giây.

*Gợi ý:* Cần xác định tầng nào cắt trước, phần thời gian nào thực sự được chờ, SLO đầu cuối và nguồn chậm. Chỉ tăng timeout ở Checkout không giải quyết proxy cắt sau 1 giây; có thể làm request giữ tài nguyên lâu hơn. Xây lại ngân sách deadline theo từng hop, kiểm thử và đo outcome thực tế.

**Tình huống B — Retry khuếch đại.** Một request gốc có thể được API gateway thử tối đa 3 attempts; service phía sau cũng thử tới 3 lần đối với database. Database bắt đầu bão hòa.

*Gợi ý:* Trong trường hợp xấu có thể có tới 9 lời gọi DB cho một request gốc nếu retry lồng nhau; cần xem tầng nào chịu trách nhiệm retry, đặt ngân sách chung, backoff+jitter và ngừng retry khi database quá tải. Xác minh attempts per original request trước/sau.

**Tình huống C — Breaker mở vì ít mẫu.** Một endpoint ít được gọi có một lỗi trong một phút; breaker có ngưỡng tỷ lệ lỗi 50% và không đặt minimum request count nên mở ngay.

*Gợi ý:* Tỷ lệ 100% trên một mẫu chưa đủ để suy phụ thuộc mất khả năng phục vụ nói chung. Điều chỉnh minimum sample count/cửa sổ theo lưu lượng, cân nhắc tín hiệu sức khỏe bổ sung, đo false trips và bảo đảm chức năng quan trọng không bị chặn thiếu lý do.

**Tình huống D — Giao dịch đã ghi nhưng không có ACK.** Client timeout sau khi gửi lệnh thu tiền; gateway gửi webhook xác nhận muộn, còn worker định retry ngay vì không thấy HTTP 200.

*Gợi ý:* Không thử lại mù quáng. Ghi trạng thái chưa rõ, dùng idempotency key/transaction ID, đối soát với gateway và webhook; chỉ thực hiện bước tiếp theo khi có bằng chứng đáng tin. Nếu cần, giới hạn nguồn giao dịch mới và truyền thông trạng thái.

**Tình huống E — Thấy breaker đóng lại là hết sự cố?** Sau 30 giây Open, breaker chuyển half-open, một probe thành công, rồi cho 100% traffic trở lại. Upstream lại quá tải.

*Gợi ý:* Một probe không nhất thiết đại diện cho tải đầy đủ. Cần giới hạn probe, điều kiện đủ ổn định, quản lý concurrency/bulkhead và nới lưu lượng theo bậc; theo dõi downstream saturation và dừng khi có dấu hiệu xấu.

**Tình huống F — 5xx giảm nhưng khách hàng vẫn thất bại.** Sau khi bật breaker, lỗi 5xx của upstream giảm gần 0 nhưng 70% request checkout bị từ chối tại client vì breaker Open.

*Gợi ý:* Không được tuyên bố sự cố đã khôi phục. Đo tỷ lệ hoàn tất giao dịch gốc và breaker rejections, đánh giá fallback/từ chối có chủ đích, truyền thông phần dịch vụ suy giảm và tiếp tục phục hồi dependency hoặc chuyển phương án khác.

## 17. Checklist ngắn cho ca trực

**Trước khi điều chỉnh**

- [ ] Xác minh tác động người dùng, độ nghiêm trọng và tính đúng đắn dữ liệu.
- [ ] Đo request gốc, attempts, timeout theo hop, p95/p99, lỗi, queue/in-flight và điểm bão hòa.
- [ ] Xác minh semantics timeout của SDK/proxy/service mesh và deadline đầu cuối.
- [ ] Phân loại thao tác có an toàn retry không; kiểm tra idempotency và kết quả chưa rõ.
- [ ] Kiểm tra breaker state, rolling window, sample count, scope, fallback và half-open probes.
- [ ] Chốt phạm vi, owner, policy trước/sau, ngưỡng dừng và phương án hoàn tác.

**Sau khi điều chỉnh**

- [ ] Xác nhận cấu hình mới thực sự được áp dụng trên các client/instance liên quan.
- [ ] So sánh attempts per original request, lỗi timeout, breaker rejects và tải downstream.
- [ ] Kiểm tra luồng nghiệp vụ chính, thông lượng hữu ích, độ trễ, dữ liệu trùng/thiếu và request bị từ chối.
- [ ] Theo dõi ổn định và retry/breaker khi phụ thuộc phục hồi, tránh thay đổi chồng chéo.
- [ ] Truyền thông trạng thái suy giảm cùng mốc cập nhật; bàn giao owner và hậu quả tồn.
- [ ] Nới policy có kiểm soát, đối soát công việc tồn, cập nhật runbook và postmortem không đổ lỗi.

## Ghi nhớ

- **Timeout/deadline** giới hạn thời gian chờ và bảo vệ ngân sách đầu cuối; timeout không chứng minh thao tác server chưa hoàn tất.
- **Retry** chỉ có ích khi lỗi tạm thời, thao tác lặp lại an toàn và còn ngân sách thời gian cùng tải; cần backoff, jitter, giới hạn attempts và retry budget.
- **Circuit breaker** ngừng đẩy tải vào phụ thuộc đang thất bại, nhưng cần đủ mẫu, phạm vi đúng, fallback an toàn và probe phục hồi có giới hạn.
- **Bằng chứng quan trọng nhất** là tỷ lệ hoàn tất nghiệp vụ đúng, dữ liệu an toàn và tải hạ nguồn ổn định — không phải riêng số timeout hay HTTP 5xx.

Trong Incident Command, hãy đổi policy dựa trên **giả thuyết kiểm chứng được, rủi ro dữ liệu và chỉ số trước/sau**, không dựa vào phản xạ tăng timeout hoặc retry. Sau khi giảm thiểu, phục hồi từng bước, làm rõ rủi ro còn tồn và dùng postmortem, runbook cùng diễn tập để các quyết định lần sau an toàn và nhất quán hơn.
