# Nhận diện retry, timeout và lỗi dây chuyền trong hệ phân tán

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **timeout ở client/gateway**, **deadline tổng**, **timeout của từng lần gọi**, **retry** và **lỗi dây chuyền**; xác định vì sao cùng một request có thể tạo ra nhiều lần gọi downstream.
- Truy vết đường lan truyền từ một phụ thuộc chậm hoặc lỗi đến **queueing, cạn connection/thread pool, retry amplification, circuit breaker, load shedding** và thất bại ở hành trình người dùng.
- Thu thập bằng chứng từ **SLI nghiệp vụ, metrics, structured logs, distributed traces** và lịch sử thay đổi để tách triệu chứng, sự kiện kích hoạt và yếu tố khuếch đại.
- Đánh giá an toàn của retry với **idempotency, request deadline, retry budget, exponential backoff có jitter, giới hạn concurrency** và khả năng kết quả không xác định sau timeout.
- Đề xuất lựa chọn giảm thiểu trong **Incident Command**, nhận biết điều kiện dừng, truyền thông mức chắc chắn và xác nhận khôi phục cả đường đồng bộ lẫn trạng thái nghiệp vụ bất đồng bộ.
- Biến phân tích thành cải tiến **runbook, kiểm thử resilience, game day và postmortem không đổ lỗi**.

## 1. Vấn đề: một lỗi cục bộ có thể trở thành sự cố hệ thống

Giả sử người dùng bấm **Đặt hàng**. Dịch vụ checkout gọi inventory để giữ hàng. Inventory chậm đột ngột vì chờ khóa cơ sở dữ liệu, nên checkout timeout và thử gọi lại. Các lần thử thêm không tạo ra người dùng mới, nhưng vẫn chiếm kết nối, CPU và hàng đợi của inventory. Khi inventory càng chậm, càng nhiều checkout timeout và retry. Những yêu cầu không bị lỗi ban đầu cũng bắt đầu chờ lâu hơn.

Đó là một ví dụ của **retry amplification** dẫn tới **cascading failure**: sự cố ở một thành phần làm quá tải những tài nguyên hoặc thành phần khác, khiến phạm vi và thời gian ảnh hưởng vượt quá lỗi khởi phát.

Trong module `DEVOPS_INCIDENT_MANAGEMENT`, mục tiêu không chỉ là tìm một dòng log `timeout`. Đội ứng cứu cần biết:

1. **Người dùng đang chịu điều gì?** Checkout timeout, đơn không xác nhận, thanh toán chưa rõ kết quả hay chỉ một request phụ bị chậm?
2. **Timeout xảy ra tại ranh giới nào?** Client, reverse proxy, checkout, inventory, database hay provider?
3. **Có bao nhiêu attempt cho một logical operation?** Nhiều request downstream có thể cùng xuất phát từ một thao tác người dùng.
4. **Retry có giúp phục hồi hay đang khuếch đại sự cố?** Đo kết quả thành công bổ sung, tổng attempts và tải thực tế.
5. **Biện pháp nào giảm tác động an toàn nhất?** Điều chỉnh traffic, tạm ngừng retry bất lợi, cô lập phụ thuộc hoặc rollback thay đổi theo runbook và quyền hạn.
6. **Đã khôi phục thật chưa?** Ngoài tỷ lệ HTTP xanh, phải kiểm tra những giao dịch còn pending, trạng thái cuối và khả năng xử lý trùng.

> **Nguyên tắc:** Timeout là giới hạn thời gian chờ tại một ranh giới, **không tự chứng minh thao tác downstream đã thất bại hay được hoàn tác**. Retry là một hành động chủ động có chi phí và side effect, không phải thao tác “miễn phí” để tăng độ tin cậy.

## 2. Từ vựng cần phân biệt khi đọc log và trace

| Khái niệm | Diễn giải vận hành | Dấu hiệu thường thấy | Điểm dễ hiểu sai |
| --- | --- | --- | --- |
| **Connection timeout** | Không thiết lập kết nối được trong giới hạn | Kết nối TCP/TLS hoặc pool acquire chờ quá hạn | Không chứng minh server đã thực thi request |
| **Per-attempt timeout** | Một lần gọi đến phụ thuộc vượt giới hạn riêng | `inventory attempt=2 timed_out` | Chưa biết phụ thuộc có hoàn thành sau khi client bỏ chờ không |
| **Overall deadline** | Ngân sách thời gian tối đa cho toàn bộ thao tác | `deadline_exceeded` dù từng attempt có timeout dài hơn | Retry sau khi gần hết deadline thường vô ích |
| **Gateway timeout** | Proxy/gateway đợi upstream quá thời hạn của nó | Thường HTTP `504` | Không đồng nghĩa upstream trả 504; gateway có thể tự phát sinh |
| **Upstream 5xx** | Server phía sau trả phản hồi lỗi | HTTP `500`/`502`/`503` theo ngữ cảnh | Không phải mọi 5xx đều nên retry hoặc có cùng cơ chế |
| **Rate limit / overload** | Dịch vụ từ chối nhằm bảo vệ năng lực | `429`, `503`, retry hint hoặc limit metric | Phải xem hợp đồng; retry tức thì có thể gây quá tải nặng hơn |
| **Retry attempt** | Một lần thử mới cho cùng thao tác logic | `attempt_no`, `retry_reason`, `backoff_ms` | 3 attempts = 1 lần ban đầu + 2 lần thử lại |
| **Retry storm** | Nhiều client đồng loạt thử lại, gây tải tăng đột biến | Downstream RPS tăng trong khi user RPS ít đổi | RPS downstream không còn đại diện lượng người dùng |
| **Cascading failure** | Lỗi/tải lan từ một phụ thuộc sang nhiều thành phần | Pool chờ, queue tăng, timeout lan qua các service | Circuit breaker mở có thể là cơ chế tự vệ, không phải nguyên nhân gốc |
| **Unknown outcome** | Caller timeout nhưng không rõ side effect đã commit chưa | Client báo lỗi, payment/order cuối chưa rõ | Retry có thể tạo tác dụng phụ lặp nếu không có idempotency |

**Lưu ý về mã HTTP:** `504 Gateway Timeout` là mã có định nghĩa HTTP; `499` thường là mã ghi log riêng của một số proxy cho client đóng kết nối, **không phải mã HTTP chuẩn dùng phổ quát**. Cần xem thực tế server/proxy đã phát mã hay chỉ dùng nó để phân loại log.

### 2.1. Một deadline không giống một timeout của mỗi hop

Một thao tác có thể có giới hạn do người dùng chờ, giới hạn của gateway, giới hạn handler, timeout khi kết nối và thời gian chờ cho mỗi lời gọi downstream. Những giới hạn này tạo thành **cây ngân sách thời gian**, không phải các giá trị độc lập muốn đặt bao nhiêu cũng được.

Ví dụ giả định:

```text
Client chờ tối đa:       3.000 ms
  Gateway budget:       2.500 ms
    Checkout deadline:  1.900 ms
      Inventory attempt timeout: 900 ms
      Config: 1 lần đầu + tối đa 2 retry
      Backoff theo cấu hình: 150 ms, rồi 350 ms
```

Nếu cả ba attempts đều dùng hết 900 ms, tổng thời gian chỉ tính gọi và chờ đã là:

```text
3 × 900 + 150 + 350 = 3.200 ms
```

**3.200 ms lớn hơn deadline 1.900 ms của checkout.** Kế hoạch thử lại không thể hoàn thành đúng hạn trong trường hợp xấu nhất. Runtime có thể hủy attempt khi deadline của caller hết; nhưng việc **caller ngừng chờ không bảo đảm downstream đã dừng xử lý**.

Quy tắc thiết kế: trước mỗi attempt, xét thời gian còn lại của **deadline cha**, dự phòng chi phí xử lý kết quả và chỉ thử khi còn đủ thời gian. Không cấp timeout 900 ms mới tinh sau khi đã tiêu gần hết ngân sách 1.900 ms.

### 2.2. Timeout xảy ra không đồng nghĩa có lỗi hoàn tất

Một payment provider có thể **đã ghi nhận giao dịch** nhưng response đến quá muộn. Client thấy timeout và không biết giao dịch có thành công không. Nếu lập tức gửi một thanh toán mới với định danh nghiệp vụ mới, rủi ro thu tiền trùng xuất hiện.

Phải phân biệt:

- **Transport/result đã biết thất bại:** ví dụ kết nối chưa được thiết lập, request không gửi đi được theo bằng chứng đáng tin.
- **Result chưa biết:** request có thể đã được gửi, xử lý hoặc commit nhưng response không đến.
- **Kết quả nghiệp vụ cuối:** trạng thái được đối soát qua hợp đồng idempotency, query trạng thái hoặc webhook xác thực.

Khi kết quả chưa biết, hành động an toàn thường là **tra cứu/đối soát theo operation hoặc idempotency key** chứ không tự động tạo thao tác kinh doanh mới.

## 3. Retry có ích khi nào, có hại khi nào?

### 3.1. Phân biệt lỗi tạm thời với lỗi bền vững

| Dấu hiệu | Có thể cân nhắc retry? | Điều kiện bắt buộc |
| --- | --- | --- |
| Lỗi kết nối tạm thời, reset, upstream gián đoạn ngắn | **Có thể** | Deadline còn, giới hạn attempts, idempotency phù hợp, không dồn tải |
| `429` hoặc `503` kèm `Retry-After` | **Theo hợp đồng** | Tôn trọng tín hiệu overload/rate limit và deadline; có thể không retry ngay |
| Một số `502`/`504` do gateway | **Tùy nguyên nhân** | Kiểm tra khả năng đã có side effect và tình trạng overload |
| Request sai schema, `400` hoặc dữ liệu không hợp lệ | **Thông thường không** | Sửa request/contract; lặp lại vô ích |
| `401`/`403` | **Không retry mù quáng** | Xử lý xác thực/phân quyền theo luồng được thiết kế |
| Business rejection có chủ đích | **Không** | Thông báo kết quả đúng; không biến thành retry storm |
| Timeout sau khi gọi thao tác có side effect | **Chỉ khi có cơ chế an toàn** | Idempotency, trạng thái giao dịch và quy trình đối soát |
| Dịch vụ đang bão hòa, pool wait/queue tăng | **Thường cần giảm retry** | Đánh giá lợi ích thực của retry so với tải bổ sung |

Không có một ma trận “mọi 5xx nên retry” dùng chung. Đặc tính tạm thời, an toàn thực hiện lặp, số lần và thời gian còn lại phụ thuộc hợp đồng của từng API và **tác động đang xảy ra**.

### 3.2. Retry amplification và fan-out qua nhiều tầng

Giả sử user gửi một logical checkout. Checkout gọi service A, A gọi B, B gọi DB; **mỗi trong ba tầng lời gọi** tự cho phép tối đa 3 attempts (lần đầu + 2 retry). Trong trường hợp cực đoan, các vòng retry lồng nhau có thể tạo tới:

```text
3 × 3 × 3 = 27 lời gọi ở tầng sâu nhất cho một thao tác đầu vào
```

Đây là **giới hạn minh họa trong cấu trúc lồng nhau**, không phải dự báo mọi hệ thống sẽ tạo đúng 27 lần; deadline, các bước fail-fast, việc lỗi phát sinh ở đâu và số nhánh fan-out có thể làm kết quả khác. Nhưng phép nhân cho thấy vì sao việc mỗi team tự thêm “2 retries để an toàn” có thể khiến toàn hệ thống nguy hiểm hơn.

Ở một hệ thống thực tế, cần biết **ai sở hữu chính sách retry** và có tầng nào nên để lỗi truyền lên thay vì tự thử lại. Những lời gọi đa nhánh hoặc batch có thể nhân số RPC thêm nữa; phải đo cả **attempts/logical operation**, không chỉ số request đi vào.

### 3.3. Backoff, jitter và retry budget

**Exponential backoff** giãn thời gian chờ theo số lần thử; **jitter** thêm ngẫu nhiên để nhiều client không cùng dồn vào một thời điểm. **Retry budget** giới hạn chi phí retry theo mức lưu lượng/nguồn lực đang có; nó bổ sung cho giới hạn số lần thử.

Một mô hình minh họa, **không phải chính sách khuyến nghị áp dụng nguyên xi**:

```text
wait_cap = min(max_backoff, base_backoff × 2^(retry_index - 1))
wait     = random_uniform(0, wait_cap)  # full jitter
```

Các điều kiện cần có:

- **Giới hạn tối đa attempts** và giới hạn tổng thời gian theo parent deadline.
- **Ngân sách retry ở caller/đội dịch vụ**, tránh nhiều tầng tự thử vô hạn.
- **Jitter** để giảm đồng bộ; không coi backoff thay thế giới hạn concurrency.
- **Tôn trọng hướng dẫn server**, ví dụ `Retry-After` khi phù hợp; nếu thời gian cần chờ vượt deadline người dùng thì trả kết quả có kiểm soát thay vì giữ request vô hạn.
- **Metric theo nguyên nhân retry** và kết quả attempts để đánh giá retry thực sự giúp tăng success đến đâu.

Dưới áp lực quá tải, retry có thể không tăng tỷ lệ thành công mà chỉ làm giảm throughput hữu ích. **Giảm hoặc vô hiệu hóa retry trên một đường cụ thể** đôi khi là biện pháp giảm thiểu, nhưng phải theo runbook, quyền hạn và đánh giá tác động nghiệp vụ.

### 3.4. Idempotency không đồng nghĩa “lặp gì cũng an toàn”

Một thao tác đọc trạng thái không tạo side effect thường dễ thử lại hơn thao tác **thu tiền, tạo đơn, giữ hàng, gửi thông báo**. Nhưng ngay cả thao tác đọc vẫn tiêu tốn tài nguyên, và một endpoint `GET` có thể bị triển khai không đúng tính chất an toàn.

Đối với thao tác có side effect:

1. Gắn **logical operation ID** và **idempotency key** với phạm vi được xác định rõ, ví dụ một payment intent.
2. Lưu và kiểm tra kết quả theo key, kể cả khi caller đã timeout.
3. Giữ **cùng key cho các attempts của cùng thao tác**; không sinh key mới mỗi lần retry.
4. Xử lý đồng thời hai attempts trùng key bằng cơ chế atomic/transaction phù hợp.
5. Có quy tắc hết hạn key và đối soát những kết quả không rõ, nhất là khi webhook hoặc broker giao sự kiện nhiều lần.

**Correlation ID dùng để liên kết telemetry, không thay thế idempotency key.** Hai attempts cùng correlation ID chưa đảm bảo downstream không thực hiện side effect lặp.

### 3.5. Circuit breaker, bulkhead, queue và load shedding

| Cơ chế | Mục tiêu | Quan sát khi nó hoạt động | Điều cần thận trọng |
| --- | --- | --- | --- |
| **Circuit breaker** | Hạn chế lời gọi vào phụ thuộc đang lỗi để fail-fast, cho phép thử phục hồi có kiểm soát | Tỷ lệ circuit open/rejected tăng, latency phía caller có thể giảm | Lỗi trả về sớm vẫn là lỗi người dùng; circuit mở có thể là **hệ quả tự vệ**, không phải trigger |
| **Bulkhead/concurrency limit** | Giữ một phụ thuộc không chiếm hết tài nguyên của các luồng khác | In-flight đạt ngưỡng, request chờ/bị từ chối | Giới hạn quá thấp có thể gây fail-fast cả khi downstream khỏe |
| **Load shedding/admission control** | Từ chối hoặc trì hoãn một phần tải để bảo vệ throughput hữu ích | 429/503, hàng đợi đầu vào hoặc tỉ lệ từ chối | Cần chính sách ưu tiên nghiệp vụ và thông báo phù hợp |
| **Bounded queue/backpressure** | Ngăn tích lũy yêu cầu không giới hạn | Queue depth/age, thời gian chờ, tỷ lệ nhận/từ chối | Queue tràn có thể dời lỗi sang người dùng; phải có DLQ/đối soát phù hợp |
| **Timeout/deadline propagation** | Tránh làm việc vượt thời gian hữu ích của caller | Deadline exceeded, cancelled, remaining budget | Cancellation best-effort, không bảo đảm đảo ngược transaction |

Các cơ chế này **không chữa mọi nguyên nhân gốc**. Chúng giúp **giới hạn blast radius** và có thể đổi cách biểu hiện lỗi: thay vì đợi 5 giây rồi timeout, người dùng có thể nhận 503 nhanh. Khi đánh giá giảm thiểu, phải xem **SLI tổng và kết quả người dùng**, không chỉ latency của request bị từ chối.

## 4. Lỗi dây chuyền diễn ra như thế nào?

### 4.1. Mô hình lan truyền

```mermaid
flowchart TD
    A[DB lock wait hoặc downstream chậm] --> B[Inventory RPC latency tăng]
    B --> C[Checkout per-attempt timeout]
    C --> D[Caller retry nhiều lần]
    D --> E[Inventory RPS và in-flight tăng]
    E --> F[Connection pool/threads/queue bão hòa]
    F --> B
    F --> G[Request không lỗi ban đầu cũng chờ]
    G --> H[Gateway deadline exceeded / 504]
    H --> I[User checkout thất bại hoặc trạng thái chưa rõ]
    J[Circuit breaker / load shedding] -. giới hạn tải .-> E
    J --> K[Fail-fast và giảm blast radius]
```

Sơ đồ là một **cơ chế có thể xảy ra**, không phải chứng minh mọi incident timeout đều có vòng lặp này. Có thể một dịch vụ chậm do mạng thay vì DB, hoặc upstream timeout vì DNS mà chưa gửi request. Cần đo theo đúng cạnh phụ thuộc.

Một đặc tính nguy hiểm là **positive feedback**: tải cao khiến latency tăng; latency tăng làm timeout; timeout gây retry; retry tạo thêm tải. Nếu không có giới hạn, hệ thống khó tự phục hồi ngay cả khi lỗi ban đầu đã giảm.

### 4.2. Phân biệt tải người dùng với tải do hệ thống tự tạo

Giả sử 300 checkout logic/phút ổn định:

| Giai đoạn minh họa | Checkout logic/phút | Inventory attempts/checkout | Inventory calls/phút (ước lượng) |
| --- | ---: | ---: | ---: |
| Bình thường | 300 | 1,0 | 300 |
| Trong retry storm | 300 | 2,4 | 720 |

**Lưu lượng người dùng không đổi**, nhưng inventory phải xử lý nhiều hơn **420 lời gọi/phút**. Nếu số attempts được phát bởi job bất đồng bộ khác thời điểm với checkout mới, phép nhân là ước lượng trực quan; để đo chính xác cần ghép attempts với logical operations và cửa sổ thời gian đúng.

Khi so đồ thị, đừng kết luận “traffic bùng nổ” chỉ từ RPS của inventory. Hãy tách:

- **New logical operations** tại biên người dùng.
- **Total attempts** đến downstream, gồm retry/hedge.
- **Unique operations completed** và thất bại cuối.
- **Concurrency/in-flight** và thời gian xếp hàng.
- **Offered load, rejected load** và throughput thực sự hoàn thành.

### 4.3. Queueing và saturation

Khi request đến nhanh hơn tốc độ xử lý bền vững, hàng đợi tăng. Một hàng đợi dài lại làm thời gian phản hồi tăng ngay cả khi bản thân thao tác phục vụ không chậm nhiều. Số CPU thấp **không loại trừ bão hòa**: service có thể đợi lock, pool acquire, I/O hoặc downstream.

Quan sát kết hợp:

| Chỉ số | Điều nó trả lời | Không được suy luận vội |
| --- | --- | --- |
| In-flight/concurrent requests | Bao nhiêu thao tác đang được giữ tài nguyên? | Không đồng nghĩa request đang thực thi CPU |
| Connection pool wait | Caller mất bao lâu chờ được quyền gọi? | Không đồng nghĩa downstream xử lý chậm |
| Queue depth/oldest age | Tác vụ đang tích lại và chờ lâu tới đâu? | Không nói rõ do producer tăng hay consumer giảm |
| p50/p95/p99 duration | Phân bố thời gian thay đổi ra sao? | p95 cao không tự chỉ ra nơi bị nghẽn |
| Attempt count / retry reason | Tải nội bộ phát sinh từ retry là bao nhiêu? | Không mặc nhiên là số user requests |
| Rejected / circuit-open count | Hệ thống đang tự bảo vệ ở đâu? | Không nhất thiết là nguồn gây incident đầu tiên |
| Business completion SLI | Hành trình thực sự thành công đúng hạn không? | Không thay thế nhu cầu xem tính nhất quán giao dịch |

Có thể dùng ý tưởng **Little's Law** (trong điều kiện hệ thống ổn định): số thao tác trung bình đang ở hệ thống xấp xỉ tốc độ đến nhân với thời gian nằm trong hệ thống, **L ≈ λ × W**. Nhưng khi backlog đang tăng mạnh thì hệ thống **chưa ở trạng thái ổn định**; đừng sử dụng công thức như công cụ tính chính xác queue length ngay trong giai đoạn quá tải.

### 4.4. Timeout lan truyền không có nghĩa lỗi xảy ra cùng lúc

Một request có thể:

1. Chờ 400 ms trong checkout pool.
2. Gửi inventory attempt, hết timeout ở 900 ms.
3. Bắt đầu retry sau backoff nhưng **deadline tổng đã gần hết**.
4. Gateway hết 2.500 ms và gửi 504.
5. Inventory tiếp tục xử lý attempt cũ thêm một lúc, hoặc đã commit reservation.
6. Hệ thống bất đồng bộ cập nhật order sau khi user nhận lỗi.

Lịch sử trên cho thấy vì sao cần **timestamp theo hop và attempt**, không chỉ xem một mã 504 ở gateway. Việc proxy ghi 504 là **triệu chứng ở ranh giới proxy**, chưa nói inventory “trả lỗi 504”. Tương tự, client đóng kết nối không có nghĩa worker đã dừng.

## 5. Quan sát bằng metrics, logs và distributed traces

### 5.1. Các trường telemetry nên thống nhất

Một structured log tại mỗi attempt có thể chứa:

```json
{
  "event_time_utc": "2026-12-01T07:08:14.820Z",
  "service": "checkout-api",
  "version": "v3.2",
  "region": "region-A",
  "route": "POST /checkout",
  "dependency": "inventory-service",
  "correlation_id": "c_a913de",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "logical_operation_ref": "op_2084",
  "attempt_no": 2,
  "retry_reason": "per_attempt_timeout",
  "attempt_duration_ms": 900,
  "remaining_budget_ms": 310,
  "outcome": "timeout"
}
```

Dữ liệu này chỉ là **ví dụ minh họa**, các ID rút gọn không phản ánh cơ chế sinh ID production. Cần ghi đủ để:

- Nối nhiều attempts của **cùng một operation**, phân biệt retry với người dùng khác.
- Biết timeout xảy ra trong **connect, pool acquire, transport/read hay tổng deadline**.
- Nhìn được **remaining budget tại thời điểm quyết định retry** và vì sao một attempt được hoặc không được thực hiện.
- So version, region, route, dependency và mốc thời gian.
- Che/redact thông tin cá nhân, payment credential, token và payload nhạy cảm.

Nếu log chỉ có `exception=TimeoutException` mà không ghi dependency, stage, attempt, deadline và thời gian, người điều tra dễ kết luận sai dịch vụ nào lỗi đầu tiên.

### 5.2. Trace phải thể hiện từng attempt, không gộp tất cả vào một span mơ hồ

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant C as Checkout
    participant I as Inventory
    participant D as Inventory DB
    U->>G: Checkout request
    G->>C: Forward + deadline
    C->>I: Reserve attempt #1
    I->>D: Query / lock wait
    Note over C,I: Caller per-attempt timeout
    C->>C: Backoff, check remaining deadline
    C->>I: Reserve attempt #2
    I->>D: Query competing for same capacity
    Note over G,C: Parent deadline near expiration
    G-->>U: Gateway timeout (504)
    Note over I,D: Attempt may continue or stop; verify outcome
```

Trong tracing, nên phân biệt **logical operation span** và **client spans cho mỗi attempt**; annotate retry reason, attempt number, error category và timeout budget. Tùy thư viện, span của retry có thể là con của một span logic chung hoặc nằm trong cấu trúc tương đương. Không yêu cầu mọi SDK phải có layout giống hệt ví dụ.

So trace của request lỗi với request thành công **cùng route, region và phiên bản**. Chọn nhiều mẫu đại diện vì tracing thường sampling; một trace đơn lẻ không cho biết tỷ lệ lỗi toàn hệ thống. Span bị mất cũng không chứng minh RPC không được gửi.

### 5.3. Một số truy vấn PromQL minh họa

**Giả định** hệ thống có metrics như dưới đây. Tên/nhãn và đơn vị phải chỉnh theo instrumentation thật; queries chỉ hỗ trợ quan sát, **không tự động chứng minh quan hệ nhân quả**.

Tỷ lệ HTTP 5xx của checkout theo region và version:

```promql
sum by (region, version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Nếu không có series lỗi cho một nhóm, kết quả phép chia có thể **thiếu chuỗi** thay vì hiển thị 0. Đối chiếu số requests và 4xx/timeout do client báo; HTTP 5xx không bao phủ toàn bộ thất bại nghiệp vụ.

p95 độ trễ inventory với **classic histogram**, thời gian tính bằng giây:

```promql
histogram_quantile(
  0.95,
  sum by (le, region) (
    rate(rpc_client_duration_seconds_bucket{
      caller="checkout-api",
      peer="inventory-service"
    }[5m])
  )
)
```

Không lấy trung bình của p95 nhiều vùng để tính p95 chung; cần gộp histogram buckets phù hợp. Nếu metric đo mỗi RPC attempt, p95 này không phải p95 thời gian hoàn tất logical checkout.

Số lần gọi inventory trên mỗi checkout logic, **chỉ dùng như ước lượng theo cùng cửa sổ**:

```promql
sum by (region) (
  rate(inventory_rpc_attempts_total{
    caller="checkout-api"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(checkout_operations_started_total{
      service="checkout-api"
    }[5m])
  ),
  1e-6
)
```

Tỷ số có thể lệch khi retry của checkout cũ nằm trong cửa sổ mới, hoặc có một checkout tạo nhiều lời gọi inventory hợp lệ. Muốn biết **attempts thực sự trên mỗi operation**, hãy đo theo logical operation ID, đồng thời cân nhắc sampling, fan-out và retry khác loại.

Số request bị circuit breaker từ chối hoặc bị hết deadline theo service:

```promql
sum by (service, dependency, reason) (
  rate(outbound_requests_rejected_total{
    dependency="inventory-service"
  }[5m])
)
```

Metric trên giả định các nguyên nhân được đặt trong label `reason`; nếu hệ thống không có metric đó, phải quan sát qua logs/traces hoặc bổ sung instrumentation sau incident. Không gắn correlation ID hoặc request ID làm label Prometheus vì cardinality quá cao.

### 5.4. Bộ câu hỏi khi thấy nhiều timeout

| Câu hỏi chẩn đoán | Bằng chứng ưu tiên | Kết quả có thể đổi quyết định |
| --- | --- | --- |
| Timeout đầu tiên ở đâu? | Timeline spans, kết quả pool/connect/read, proxy logs | Chọn đúng phụ thuộc để kiểm tra |
| Input traffic tăng hay retry tự nhân tải? | Logical checkout rate vs inventory attempts | Giảm retry/giới hạn fan-out nếu amplification |
| Downstream có đang phục vụ được request nào không? | Successful throughput, queue depth, pool wait | Phân biệt mất hoàn toàn với quá tải từng phần |
| Timeout có xảy ra trước khi gửi request? | Connect/TLS metrics, client instrumentation | Đánh giá nguy cơ side effect và đường đối soát |
| Có lưu lượng bị từ chối chủ động? | 429/503, circuit-open, load-shed counters | Đánh giá guardrails và tác động người dùng |
| Cancellation có tới downstream không? | Canceled spans/logs, server completion, DB state | Kiểm tra thao tác vẫn chạy sau caller timeout |
| Biện pháp có cải thiện business SLI không? | Checkout completion, pending, giao dịch cuối | Chỉ tuyên bố khôi phục khi đủ tiêu chí |

## 6. Quy trình chẩn đoán an toàn theo thời gian thực

### Bước 1. Đo ảnh hưởng người dùng và phân cấp sự cố

Chốt hành trình bị lỗi, tỷ lệ thành công đầu-cuối, trạng thái thanh toán/đơn, vùng/phiên bản, thời điểm triệu chứng bắt đầu (**T0**) và độ bất định của telemetry. Severity theo chính sách tổ chức, không tự lấy một tỷ lệ 504 cố định làm ngưỡng phổ quát.

**Phân biệt:** HTTP `504` là một tín hiệu ở proxy, nhưng có thể còn timeout client, abandonment hoặc giao dịch pending không được ghi thành 5xx.

### Bước 2. Dựng đường đi và xác định timeout boundary

Từ một vài operations lỗi cùng operations khỏe tương đương, ghép correlation/trace IDs qua gateway, checkout, inventory và database. Ghi connect/pool acquire/attempt timeout/deadline cùng timestamp và version. Chú ý clock skew, ingest lag và sampling.

Nếu request đã đến server và timeout ở caller, **outcome có thể chưa biết**. Không test lại bằng giao dịch thật thiếu idempotency.

### Bước 3. So tải logic với tải attempts và saturation

Đặt lên cùng biểu đồ inbound checkout RPS, inventory RPC attempts, attempts/operation, error/timeout by stage, active requests, pending queue, pool wait, p95/p99 và successful throughput. Xem **điểm phân kỳ sớm nhất**: upstream traffic tăng trước hay downstream chậm trước khi attempts bùng lên?

### Bước 4. Phân loại ba lớp hiện tượng

- **Triệu chứng:** người dùng timeout, gateway 504, order pending, inventory p95 tăng.
- **Trigger/điều kiện khởi phát (ứng viên):** lock wait DB tăng, provider latency tăng, rollout đổi timeout, campaign tăng traffic.
- **Yếu tố góp phần/khuếch đại:** retries nhiều tầng, budget không hợp lý, thiếu jitter, pool không được giới hạn, không có backpressure, circuit breaker chưa hoạt động đúng.

Những dữ kiện này phải được kiểm chứng; **trùng thời điểm với deploy không đủ để gọi deploy là root cause**.

### Bước 5. Kiểm tra giả thuyết có dự đoán và phản chứng

Ví dụ:

> **H1:** Inventory chậm do lock contention trước khi retry storm. Nếu đúng, lock wait và inventory p95 phải tăng trước số attempts/checkout; những request không retry cũng có thể bị chậm. **Bằng chứng làm yếu:** lock wait bình thường và độ trễ chỉ tăng sau khi lượng RPC từ retry tăng.
>
> **H2:** Retry ở checkout khuếch đại incident. Nếu đúng, attempts/checkout tăng trong khi inbound checkout không tăng tương ứng; pool wait và lỗi dây chuyền tăng theo. Sau khi hạn chế retry an toàn, tải downstream và số request chờ có thể giảm. **Bằng chứng làm yếu:** attempts không đổi, hoặc retry tạo thêm success đủ bù chi phí mà không làm saturation xấu đi.

Hai giả thuyết **có thể cùng đúng**: một trigger làm chậm ban đầu, một thiết kế retry làm tác động lớn hơn. Dùng ngôn ngữ “được ủng hộ”, “bị làm yếu”, “chưa đủ bằng chứng” thay vì gán một nguyên nhân duy nhất quá sớm.

### Bước 6. Chọn giảm thiểu theo tác động và rủi ro

Trong incident nghiêm trọng, IC có thể điều phối giảm thiểu **trước khi** phân tích xong mọi chi tiết. Các lựa chọn tùy hệ thống và runbook:

- Tắt/giảm một tầng retry có hại, tạm dừng rollout retry policy hoặc rollback thay đổi có cơ sở.
- Điều tiết **new load** hoặc load shedding theo ưu tiên nghiệp vụ; tôn trọng Retry-After thay vì đẩy thêm requests vào phụ thuộc quá tải.
- Giới hạn concurrency, cô lập pool và dùng circuit breaker hợp lý để hạn chế lan truyền.
- Phục hồi nguyên nhân gây chậm ban đầu, ví dụ xử lý contention theo thủ tục được phép; không chạy truy vấn hay thao tác production rủi ro chỉ để thử đoán.
- Ưu tiên bảo toàn tính đúng đắn với thao tác có side effect; kiểm tra idempotency trước mọi replay/retry thủ công.

**Không** tăng timeout, tăng replica, bật circuit breaker hoặc tắt retry một cách mù quáng: mỗi thao tác có thể làm thời gian chờ, sức chứa hàng đợi, tải downstream hoặc tỷ lệ lỗi nhìn thấy thay đổi. Cần owner, guardrails, quyền hạn, điều kiện dừng và khả năng hoàn tác.

### Bước 7. Xác nhận phục hồi rồi điều tra sâu

Sau biện pháp, quan sát cùng route/cohort qua cửa sổ đủ dài:

- Tỷ lệ checkout hoàn tất, p95/p99 và lỗi có trở về ngưỡng nghiệp vụ?
- Attempts/operation, pool wait, in-flight, queue depth và circuit-open có giảm?
- Có giao dịch đã timeout phía client nhưng **thành công muộn** phía server không?
- Có đơn pending, thanh toán chưa chắc chắn, duplicate reservation hoặc DLQ cần đối soát?
- Khi traffic tăng trở lại theo cách được kiểm soát, hệ thống có còn ổn định không?

Khi kết quả người dùng đã ổn định và các trường hợp tồn có phương án xử lý, IC mới xác nhận mức độ khôi phục. Phân tích kỹ nguyên nhân, sửa retry policy và thử tải phù hợp có thể chuyển sang postmortem và diễn tập sau đó.

## 7. Case study giả định: retry khuếch đại một đợt lock wait ở inventory

> **Tất cả số liệu, thời điểm, tên phiên bản và chỉ số dưới đây là giả định.** Chúng được thiết kế để luyện suy luận, không phải cấu hình hoặc SLO chuẩn của một hệ thống thật.

### 7.1. Kiến trúc và các thay đổi liên quan

Một dịch vụ checkout gọi inventory để giữ hàng; inventory đọc và cập nhật một phần dữ liệu trong database. Sau đó checkout chờ kết quả trước khi ghi order và tiếp tục xử lý thanh toán.

```mermaid
flowchart LR
    U[Khách hàng] --> G[Gateway]
    G --> C[Checkout API]
    C --> I[Inventory Service]
    I --> D[(Inventory DB)]
    C --> O[(Order state)]
    C --> P[Payment workflow]
```

Ở trạng thái bình thường, inbound checkout là khoảng **300 logical operations/phút**. Inventory có p95 khoảng **0,18 giây**, đa số mỗi checkout chỉ gọi inventory một lần và checkout completion đạt khoảng **99,2%** trong thời hạn nghiệp vụ.

- **14:02:** Inventory DB bắt đầu có lock wait tăng do một luồng ghi batch; đây là **ứng viên trigger**. Cần kiểm tra nguyên nhân sâu hơn của contention, không tự gán lỗi cho người chạy batch.
- **14:03:** Một retry policy mới trong checkout được bật ở region A, cho tối đa **3 attempts** thay vì một. Đó là thay đổi có thể làm **khuếch đại** sự cố khi downstream đã chậm.
- **14:05:** Inventory p95, pool wait và attempts/checkout tăng, gateway bắt đầu có 504.
- **14:09:** Alert báo completion SLI giảm; IC điều phối ứng cứu.
- **14:16:** Theo runbook và sau đánh giá idempotency/capacity, đội giảm retry policy ở region A.
- **14:21:** Nhóm phụ trách DB xử lý contention bằng biện pháp đã được phê duyệt.
- **14:35:** Sau quan sát và đối soát giao dịch tồn, đội xác nhận khôi phục theo tiêu chí nghiệp vụ.

Phân biệt **T0 của suy giảm** và **T_detect**: nếu metrics cho thấy inventory chậm lúc 14:02 nhưng completion SLI bắt đầu giảm lúc 14:05, T0 của ảnh hưởng người dùng có thể khoảng 14:05; alert 14:09 đến sau, còn thay đổi retry 14:03 không được tự động xem là nguyên nhân ban đầu.

### 7.2. Bảng đo trước, trong và sau hai biện pháp giảm thiểu

| Chỉ số giả định | Baseline 13:50–14:00 | Incident 14:06–14:16 | Sau giảm retry 14:17–14:21 | Phục hồi 14:25–14:35 |
| --- | ---: | ---: | ---: | ---: |
| Checkout logic/phút | 300 | 305 | 301 | 297 |
| Inventory attempts/checkout (ước lượng) | 1,0 | 2,4 | 1,1 | 1,0 |
| Inventory RPC/phút (xấp xỉ) | 300 | 732 | 331 | 297 |
| Inventory p95 | 0,18 giây | 1,9 giây | 1,1 giây | 0,21 giây |
| Gateway 504 rate | 0,2% | 8,0% | 3,0% | 0,3% |
| Checkout hoàn tất đúng hạn | 99,2% | 84,5% | 92,0% | 99,0% |
| Pool wait queue | Thấp | Cao | Giảm dần | Gần baseline |

Bảng cho thấy:

1. Inbound checkout gần như không đổi; sự gia tăng inventory RPC chủ yếu đi cùng **attempts/operation**.
2. Sau khi giảm retry, attempts và pool wait giảm rõ nhưng completion **chưa về baseline**: dấu hiệu upstream retry là yếu tố khuếch đại, không đủ giải thích toàn bộ độ trễ inventory.
3. Sau khi DB contention được giải quyết, inventory p95 và completion tiếp tục cải thiện. Điều này phù hợp với **nhiều mắt xích cùng góp phần**.
4. Bảng chưa chứng minh được phần đóng góp chính xác của từng biện pháp vì chúng diễn ra gần nhau, telemetry có độ trễ và có thể có yếu tố khác (autoscaling, tải batch kết thúc).

Các tỷ lệ là ví dụ; metric “attempts/checkout” ở đây phải được đo theo cùng logical operations hoặc xem là xấp xỉ theo thời gian. Không coi `305 × 2,4` là tổng RPC đã đối soát chính xác nếu attempts từ operation cũ còn chạy trong cửa sổ mới.

### 7.3. Phân biệt triệu chứng, trigger và yếu tố khuếch đại

| Vai trò | Bằng chứng tương ứng | Mức kết luận trong ví dụ |
| --- | --- | --- |
| **Tác động người dùng** | Completion giảm còn 84,5%; gateway 504 tăng | Được quan sát trong số liệu giả định |
| **Triệu chứng kỹ thuật** | Inventory p95/pool wait tăng | Được quan sát; chưa tự chứng minh nguyên nhân |
| **Ứng viên trigger** | DB lock wait tăng trước khi retry policy bật | Được ủng hộ về thứ tự và cơ chế, cần xác minh transaction gây lock |
| **Yếu tố khuếch đại** | Attempts/checkout từ 1,0 lên 2,4; RPC tăng khi user traffic gần như phẳng | Có cơ chế và bằng chứng phù hợp |
| **Lỗi dây chuyền** | Inventory pool chờ; checkout/gateway bắt đầu timeout | Phù hợp với đường phụ thuộc |
| **Nguy cơ dữ liệu** | Client timeout khi reservation có thể đã commit | Cần tra business operation/idempotency, không suy từ 504 |
| **Phòng vệ** | Giảm retry và xử lý contention đều cải thiện metrics | Phù hợp với giảm thiểu; không kết luận một thay đổi duy nhất |

Có thể có trường hợp **retry khiến những lock waits tăng thêm**, tạo vòng lặp phản hồi. Để khẳng định điều đó, cần so timeline lock metrics, transaction attempts và các request không retry, thay vì chỉ thấy lock wait cao sau sự cố.

### 7.4. Truy vết một checkout mẫu

Một trace lỗi, được rút gọn, có thể cho thấy:

```text
operation_id = op_2084, correlation_id = c_a913de
14:07:10.000  gateway receive, deadline ≈ 2.500 ms
14:07:10.120  checkout handler starts
14:07:10.200  inventory attempt #1 begins
14:07:11.100  checkout sees attempt #1 timeout (900 ms)
14:07:11.250  inventory attempt #2 begins after backoff
14:07:12.150  checkout sees attempt #2 timeout
14:07:12.500  gateway deadline expires; returns 504
later           inventory attempt outcome needs DB/trace verification
```

Đây là trace **giả định về diễn tiến**, không phải bằng chứng rằng attempt #2 đã bị hủy hoặc reservation đã được rollback. Đến gateway deadline, checkout có thể đang giữ công việc và cần cancellation propagation. Nếu downstream đã commit, người dùng có thể nhận 504 dù reservation đã tồn tại.

Điều tra viên so với một checkout khỏe tại cùng region/version: mỗi request khỏe có một inventory span ngắn, không đợi pool, còn request lỗi có nhiều spans timeout và queue wait. Nhiều mẫu và metrics tổng vẫn cần thiết để tránh suy từ một trace cá biệt.

### 7.5. Truyền thông và điều phối IC

**Bản cập nhật giả định lúc 14:11:**

> Checkout tại region A đang bị tăng thời gian chờ và một phần yêu cầu không hoàn tất đúng hạn từ khoảng 14:05. Lưu lượng người dùng gần như không đổi, nhưng số lần gọi inventory cho mỗi checkout tăng cùng độ trễ phụ thuộc. Đội đã ghi nhận lock wait tại inventory database và đang kiểm tra mức độ liên quan của chính sách retry mới; chưa xác nhận một nguyên nhân duy nhất. Incident Commander đang phối hợp giảm tải an toàn và kiểm tra các giao dịch có kết quả chưa rõ.

**Bản cập nhật giả định lúc 14:23:**

> Sau khi giới hạn retry và xử lý tình trạng chờ tại inventory, số lời gọi lặp và độ trễ đã giảm, tỷ lệ hoàn tất checkout đang phục hồi. Một số request từng timeout có thể cần đối soát trạng thái cuối; đội tiếp tục theo dõi ảnh hưởng và đảm bảo không tạo reservation/thanh toán trùng trước khi công bố khôi phục hoàn toàn.

Không công bố “đã xử lý xong” chỉ vì circuit breaker không còn mở hoặc 504 giảm; cần hoàn thành **nghĩa vụ nghiệp vụ với những thao tác đang tồn**.

### 7.6. Điều còn phải đưa vào postmortem

Postmortem không đổ lỗi cần trả lời:

- Điều gì khiến DB lock wait bắt đầu? Có cạnh tranh transaction, chỉ mục, transaction scope hay tải batch bất thường không?
- Vì sao retry policy mới cho phép 3 attempts trong khi deadline của checkout không đủ?
- Vì sao rollout guardrail không chặn khi attempts/operation, p95 hoặc completion SLI xấu đi?
- Khi timeout, ai chịu trách nhiệm đối soát reservation/payment unknown outcome?
- Có cảnh báo theo **business completion**, số attempts trên operation, queue wait và deadline exhausted hay không?
- Runbook đã có phương án giới hạn retry và khôi phục giao dịch tồn an toàn chưa?
- Cần diễn tập gì: downstream chậm, overload, retry storm, circuit breaker mở và cancellation không truyền hết?

Không kết luận “người deploy retry gây incident” hay “DBA tạo lock sai” chỉ bằng việc ai thao tác gần sự cố; tập trung vào khả năng kiểm soát thay đổi, capacity, quan sát và phòng vệ.

## 8. Runbook ứng cứu: từ phát hiện đến khôi phục

### 8.1. Mẫu triage trên incident bridge

```text
INCIDENT / CORRELATION: [mã nội bộ]
User impact & business SLI: [đường đi, nhóm, tỷ lệ, mốc T0]
Timeline: [T0 / T_detect / deploy / mitigation / recovery]
Timeout boundary: [client/gateway/handler/dependency/DB]
Deadline hierarchy: [parent budget, per-attempt, backoff, max attempts]
Retries: [attempts/operation, rate, reason, success-after-retry]
Saturation: [pool wait, in-flight, queue, CPU/I/O/lock]
Unknown outcomes: [operation refs, trạng thái cuối, đối soát]
Hypotheses & confidence: [trigger? amplifier? dấu hiệu bác bỏ]
Decision: [giảm thiểu nào, owner, điều kiện dừng]
Guardrails: [business success, extra load, duplicate side effects]
Communications: [đã biết, chưa biết, cập nhật tiếp]
```

Trong cuộc họp khẩn, người điều phối cần duy trì **một nguồn sự thật về quyết định**, không cho nhiều người cùng chỉnh timeout/retry/concurrency mà không biết những thay đổi khác. Những phép quan sát độc lập có thể làm song song, còn thay đổi production phải có phối hợp.

### 8.2. Checklist giảm thiểu an toàn

- [ ] Đã đo **tác động người dùng**, không chỉ CPU hoặc mã 504.
- [ ] Đã xác định timeout **ở tầng nào** và deadline tổng còn bao nhiêu.
- [ ] Đã kiểm tra **attempts/operation**, new logical traffic và chi phí retry ở các tầng.
- [ ] Đã biết liệu thao tác có side effect, idempotency và unknown outcome không.
- [ ] Đã xét overload signal, `Retry-After`, pool/queue saturation và circuit breaker.
- [ ] Đã chuẩn bị owner, quyền hạn, thao tác hoàn tác, metrics guardrails và điều kiện dừng.
- [ ] Không thực hiện load test, gửi lại payment hoặc replay message hàng loạt khi production đang suy giảm.
- [ ] Đã cập nhật giả thuyết về trigger và amplifier, không gộp mọi lỗi thành “timeout”.
- [ ] Sau thay đổi đã theo dõi cả lỗi **fail-fast** và lỗi **chờ quá lâu**, không che lỗi bằng cách đổi status code.
- [ ] Đã đối soát những operation có outcome chưa rõ trước khi xác nhận phục hồi.

## 9. Những bẫy chẩn đoán phổ biến

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Thấy 504 rồi khẳng định inventory trả 504 | Nhầm tầng phát sinh lỗi, điều tra sai service | Xem gateway logs, upstream status và per-hop traces |
| Coi caller timeout là giao dịch đã rollback | Retry có thể gây double side effect | Kiểm tra trạng thái cuối, idempotency và đối soát |
| Đếm RPS downstream như lượng người dùng | Retry amplification bị hiểu nhầm là traffic campaign | Đo logical operations và total attempts riêng |
| Đặt per-attempt timeout độc lập với parent deadline | Các retry không còn cơ hội hoàn thành kịp | Propagate deadline và kiểm tra ngân sách trước retry |
| Bật retry ở mọi tầng | Số attempts lồng nhau có thể tăng theo cấp số nhân | Chọn retry owner, budget và giới hạn theo hợp đồng |
| Không có jitter hoặc retry đúng một lúc | Gây herd effect, spike lặp lại sau timeout | Backoff có jitter và giới hạn concurrency |
| Tăng timeout vô điều kiện | Giữ tài nguyên lâu hơn, tăng queueing | Tìm nơi nghẽn, deadline hợp lý và guardrails |
| Xem circuit breaker mở là nguyên nhân đầu tiên | Bỏ qua lỗi downstream trước đó | Xem timeline dependency errors và circuit state |
| Tắt retry rồi tuyên bố hoàn toàn phục hồi | Còn trigger chậm ban đầu, lỗi fail-fast và pending | Đo business SLI, queue và unknown outcomes |
| Tự replay payment/order sau timeout | Giao dịch trùng, sai trạng thái | Idempotency, reconciliation và runbook có giới hạn |
| Đánh giá từ một trace lỗi | Không đại diện cho toàn bộ incident | Traces mẫu nhiều cohort, metric tổng và logs |
| Gán lỗi cho người triển khai gần T0 | Thiếu học hỏi về phòng vệ và capacity | Dùng chuỗi bằng chứng, postmortem không đổ lỗi |

## 10. Từ sự cố tới phòng ngừa và diễn tập

Các cải tiến cần liên kết với **mắt xích được xác minh**:

| Mắt xích | Hướng cải tiến | Cách kiểm định |
| --- | --- | --- |
| Deadline chồng chéo, retry vượt tổng thời gian | Truyền deadline xuyên service, bảo lưu ngân sách cho hoàn tất | Unit/integration tests có clock giả lập và latency injection |
| Attempts tăng khi phụ thuộc chậm | Retry owner, retry budget, exponential backoff + jitter, bounded concurrency | Diễn tập downstream timeout và đo attempts/operation |
| Một phụ thuộc chậm kéo cạn toàn bộ pool | Bulkhead, pool isolation, circuit breaker và fail-fast thích hợp | Game day giới hạn một dependency và kiểm tra luồng khác còn khỏe |
| Chịu tải cao dẫn tới backlog vô hạn | Bounded queue, backpressure, admission control, load shedding | Load test trên staging, theo dõi queue age và user SLI |
| Timeout có unknown outcomes | Idempotency, tra trạng thái, transactional safeguards, reconciliation | Test retry sau timeout, gửi trùng webhook/message trên dữ liệu kiểm thử |
| Không phát hiện retry storm sớm | Alert attempts/operation, pool wait, p95/p99, rejection, completion SLI | Diễn tập cho alert kích hoạt trước khi ảnh hưởng lan rộng |
| Khó khôi phục sau khi lỗi hạ tầng hết | Runbook backlog drain, đối soát order/payment, giám sát DLQ | Game day xử lý giao dịch tồn, xác nhận không trùng hoặc mất dữ liệu |

Định kỳ diễn tập các tình huống **phụ thuộc chậm chứ không chết**, timeout xảy ra sau khi ghi dữ liệu, client đồng loạt retry sau 503 và circuit breaker fail-fast. Dùng sandbox/staging hoặc khuôn khổ game day production đã được phê duyệt với guardrails. **Không gây lỗi hoặc tạo thanh toán thật ngoài phạm vi được phép** để thử giả thuyết.

## 11. Bài tập thực hành và đáp án gợi ý

**Bài 1 — Ai timeout?** Gateway ghi 504 sau 2,5 giây, trong khi inventory trace có HTTP 200 trả sau 3,1 giây. Có thể nói inventory đã trả 504 không?

**Gợi ý:** Không. Gateway có thể đã hết deadline và tự trả 504; inventory xử lý xong muộn hơn. Cần xác minh thời gian, proxy logs, cancellation propagation và liệu side effect đã commit. 200 muộn cũng chưa chứng minh người dùng đã nhận thành công.

**Bài 2 — Có bao nhiêu lần gọi?** Ba tầng lồng nhau, mỗi tầng tối đa 1 attempt + 2 retries. Giới hạn lý thuyết ở tầng sâu nhất cho một operation là bao nhiêu khi mọi lần đều chạy?

**Gợi ý:** `3 × 3 × 3 = 27` attempts; đây là cực trị minh họa, không phải số đo thật. Deadline, lỗi ở những tầng khác nhau và circuit breaking có thể giảm attempts.

**Bài 3 — Budget sai.** Checkout deadline 1.900 ms nhưng cấu hình ba attempts 900 ms và backoff 150 ms + 350 ms. Vấn đề là gì?

**Gợi ý:** Worst-case chờ 3.200 ms, vượt 1.900 ms trước cả overhead xử lý. Retry phải kiểm tra thời gian còn lại, rút ngắn hoặc bỏ attempts không kịp deadline, và không coi cancellation là rollback dữ liệu.

**Bài 4 — Người dùng hay retry tạo tải?** Checkout logic vẫn 300/phút, inventory RPC tăng từ 300 lên 720/phút. Điều gì cần đo tiếp?

**Gợi ý:** Attempts trên logical checkout, retry reasons, downstream pool wait, kết quả thành công bổ sung do retry, user SLI. 720/300 = 2,4 attempts/checkout là tỷ số xấp xỉ khi cùng cửa sổ/cohort; có thể bị lệch bởi bất đồng bộ và fan-out.

**Bài 5 — Timeout sau khi trừ tiền.** Client timeout, không biết payment provider đã thu tiền chưa. Có nên thử lại với idempotency key mới?

**Gợi ý:** Không. Trước hết tra cứu/đối soát trạng thái theo operation và provider contract; nếu được retry, giữ cùng key trong scope thích hợp và tuân thủ cơ chế idempotency. Tạo key mới có thể biến một logical payment thành giao dịch thứ hai.

**Bài 6 — Circuit breaker mở nhiều.** Sau khi bật breaker, p95 của checkout giảm nhưng tỷ lệ fail-fast 503 tăng. Có thể kết luận đã phục hồi không?

**Gợi ý:** Chưa. Breaker có thể bảo vệ tài nguyên nhưng user requests vẫn thất bại. Đo completion SLI, rejected rate, trạng thái downstream và đối soát. Đây có thể là giảm blast radius, không phải phục hồi đầy đủ.

**Bài 7 — Trigger và amplifier.** Lock wait DB tăng từ 14:02; retry bật lúc 14:03 và attempts/operation tăng mạnh từ 14:05. Phân loại hai yếu tố.

**Gợi ý:** Lock contention là ứng viên khởi phát độ trễ, policy retry mới là ứng viên khuếch đại tải; cả hai cần kiểm chứng bằng timeline, trace, lock metrics và nhóm không retry. Cùng thời điểm chưa tự chứng minh quan hệ nhân quả duy nhất.

**Bài 8 — Hành động on-call.** Có 5.000 order pending; một người đề xuất replay toàn bộ queue để “đẩy nhanh phục hồi”. Nên làm gì?

**Gợi ý:** Không replay hàng loạt khi chưa hiểu backlog và idempotency. Đo consumer throughput, downstream capacity, lỗi retry/DLQ và trạng thái nghiệp vụ; nếu cần phục hồi dùng runbook giới hạn tốc độ, dry-run/nhóm mẫu, guardrails, quyền hạn và đối soát kết quả.

---

**Ghi nhớ:** **Timeout** cho biết một ranh giới đã ngừng chờ; **retry** có thể giúp vượt lỗi tạm thời nhưng cũng nhân tải và side effect; **lỗi dây chuyền** xảy ra khi sự chậm trễ hoặc quá tải lan qua tài nguyên dùng chung và các tầng gọi lồng nhau. Hãy đọc **deadline, attempts trên logical operation, saturation và kết quả nghiệp vụ** cùng nhau, phân biệt nguyên nhân khởi phát với yếu tố khuếch đại, giảm thiểu an toàn qua Incident Command và xác nhận khôi phục tới trạng thái cuối. Những cải tiến lâu dài đến từ retry policy có ngân sách, idempotency, cơ chế cô lập, observability, runbook và postmortem không đổ lỗi.

