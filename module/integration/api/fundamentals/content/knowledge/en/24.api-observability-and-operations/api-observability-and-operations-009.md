# Xây dựng SLI và SLO phản ánh trải nghiệm của bên tiêu thụ

## 1. API trả 200 nhanh, nhưng khách hàng vẫn không tạo được đơn

Một nhóm vận hành API công bố rằng dịch vụ đạt **99,99% availability** và thời gian xử lý tại application server dưới **100 ms**. Tuy nhiên, đối tác tích hợp thường xuyên gặp tình huống:

```text
POST /v1/orders → gateway trả 202 Accepted sau 70 ms
GET  /v1/operations/op_901 → RUNNING
GET  /v1/operations/op_901 → RUNNING
GET  /v1/operations/op_901 → FAILED (không có đơn được tạo)

Dashboard server:
  HTTP 2xx: 100%
  Application p95: 80 ms

Trải nghiệm đối tác:
  Tạo đơn thất bại.
  Phải chờ 45 giây mới biết không tạo được đơn.
```

Ở lần khác, API tạo đơn thành công, nhưng gateway trả `504 Gateway Timeout` vì không nhận response đúng hạn. Client retry với khóa idempotency mới và tạo hai đơn. Dashboard backend vẫn có thể xem hai lần POST là hai yêu cầu thành công, trong khi người dùng phải hủy đơn trùng.

Vấn đề không nằm ở việc dashboard tính sai số học. **Nó đo sai điều có ý nghĩa đối với người sử dụng API.** Một API có thể “up” theo health check, 2xx cao và CPU thấp nhưng không hỗ trợ consumer hoàn thành tác vụ đáng tin cậy.

Bài **“Xây dựng SLI và SLO phản ánh trải nghiệm của bên tiêu thụ”** thuộc chương **Khả năng quan sát và vận hành API** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu module là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, trao đổi dữ liệu và HTTP đến lỗi, phiên bản, tương thích, bảo mật, độ tin cậy và hiệu năng. Một hợp đồng tích hợp tốt phải nêu không chỉ “request có cấu trúc gì”, mà còn **trải nghiệm và mức độ tin cậy nào đang được đo và cam kết vận hành**.

**Sau bài học**, bạn có thể:

1. Phân biệt **SLI**, **SLO**, **SLA**, chỉ số chẩn đoán và **error budget**.
2. Chuyển một hành trình consumer thành **sự kiện đủ điều kiện**, **sự kiện tốt**, **khoảng quan sát** và **phạm vi đo** cụ thể.
3. Xây dựng SLI cho availability, latency, correctness, freshness và kết quả tác vụ bất đồng bộ.
4. Phân loại `4xx`, `5xx`, `429`, timeout, cancel, retry và partial response sao cho không “làm đẹp” số liệu.
5. Đọc và xây dashboard, burn-rate alert và kiểm thử instrumentation ở gateway, service, queue và client.
6. Dùng SLO để ưu tiên cải tiến API mà không nhầm **mức tin cậy kỹ thuật** với **cam kết pháp lý**.

## 2. Bắt đầu từ hành trình của consumer, không bắt đầu từ máy chủ

Giả sử có ba nhóm tích hợp một nền tảng đơn hàng:

| Consumer | Tác vụ cần hoàn tất | Trải nghiệm thành công | Điều họ thấy là lỗi |
|---|---|---|---|
| Ứng dụng bán hàng | Tạo một đơn hợp lệ | Một đơn được tạo và có mã tra cứu trong thời gian chấp nhận | Không rõ outcome, tạo trùng, chờ quá lâu |
| Nhân viên kho | Xem danh sách đơn cần đóng gói | Danh sách đúng quyền, đủ mới và tải nhanh | Trả 200 nhưng thiếu dữ liệu, sai kho hoặc stale quá giới hạn |
| Hệ thống đối soát | Xuất báo cáo cho kỳ đã chốt | Job kết thúc thành công, file đủ dữ liệu, tải được trước deadline | 202 nhanh nhưng job thất bại, file lỗi hoặc sai số liệu |

Không thể chọn một chỉ số chung “% request trả 2xx” rồi cho rằng nó đại diện tốt như nhau cho cả ba.

**Tác vụ của consumer** là đơn vị tư duy trước tiên: người dùng hoặc hệ thống muốn đạt kết quả gì, nhận biết kết quả đó ra sao và trong bao lâu. Sau đó mới chọn ranh giới đo và công cụ.

### Bộ câu hỏi khai thác yêu cầu

- Consumer là browser, mobile, máy chủ tích hợp hay batch worker?
- Họ gọi một endpoint hay một chuỗi operations?
- Họ coi **được tiếp nhận**, **hoàn tất**, **nhìn thấy kết quả** hay **được đối soát** là thành công?
- Hợp đồng có cho phép dữ liệu trễ, kết quả một phần hoặc xử lý nền không?
- Consumer có thể retry an toàn không, và sau timeout biết outcome bằng cách nào?
- Từng nhóm consumer có cùng kỳ vọng về giờ hoạt động, hạn mức và độ mới?
- Điểm đo nằm ở client, gateway, origin hay hệ thống downstream?
- Lỗi của caller được phân biệt với lỗi của provider như thế nào?
- Có cần theo dõi tính đúng đắn, không chỉ thời gian và status?
- Mỗi nhóm tài nguyên có đủ lưu lượng để đo SLO theo cửa sổ dự kiến không?

### Mục tiêu thiết kế

**Chọn một tập SLI nhỏ nhưng phản ánh tốt những thất bại consumer quan tâm**, sau đó dùng các chỉ số thấp tầng để giải thích nguyên nhân. CPU, pool connections, GC, queue depth và số 5xx ở một microservice rất hữu ích để chẩn đoán; chúng **không đương nhiên là SLI trực tiếp của trải nghiệm consumer**.

## 3. SLI, SLO, SLA và error budget

| Thuật ngữ | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| **SLI — Service Level Indicator** | Phép đo định lượng khía cạnh chất lượng của dịch vụ | Tỷ lệ các lần tạo đơn hợp lệ hoàn tất trong 5 giây |
| **SLO — Service Level Objective** | Mục tiêu nội bộ hoặc được công bố cho một SLI trong một khoảng thời gian | Ít nhất 99,9% eligible order intents đạt kết quả tốt trong 30 ngày |
| **SLA — Service Level Agreement** | Thỏa thuận có thể mang hệ quả hợp đồng/chế tài nếu không đạt điều kiện | Điều khoản cung cấp dịch vụ, phạm vi, ngoại lệ và trách nhiệm |
| **Error budget** | Mức “không tốt” được cho phép bởi một SLO dạng tỷ lệ trong cửa sổ đo | Với SLO 99,9%, budget là 0,1% eligible events |

### 3.1. SLI không phải mục tiêu

Một SLI có thể báo:

```text
Trong 30 ngày:
  Eligible order intents = 1.000.000
  Intents completed correctly within 5 s = 998.800

SLI = 998.800 / 1.000.000 = 99,88%
```

Một mục tiêu **SLO ≥ 99,9%** sẽ không đạt, vì 1.200 intents không tốt so với ngân sách 1.000 intents. Con số 99,88% không tự nói tốt hay xấu nếu chưa có SLO, định nghĩa eligibility và giá trị nghiệp vụ.

### 3.2. Không đồng nhất SLO với SLA

SLO thường là công cụ kỹ thuật để ưu tiên độ tin cậy và đánh đổi với tốc độ phát hành. SLA có thể quy định thời điểm đo, thời gian loại trừ, bồi thường và cách giải quyết tranh chấp. **Một SLO nội bộ 99,9% không tự trở thành SLA pháp lý 99,9%.**

### 3.3. Error budget không phải quyền cố ý gây lỗi

Một budget còn lại không có nghĩa team được tùy tiện gây sự cố hoặc bỏ qua bảo mật. Nó là tín hiệu quản trị rủi ro: nên ưu tiên cải tiến tính ổn định hay có thể tiếp tục phát hành thay đổi với mức bảo vệ phù hợp. **Sự cố lộ dữ liệu hoặc sai tiền** có thể cần ưu tiên khẩn cấp dù SLI request success vẫn cao.

## 4. Công thức SLI dựa trên sự kiện đủ điều kiện

Với một SLI dạng tỷ lệ:

\[
\mathrm{SLI} =
\frac{\text{số sự kiện tốt trong tập đủ điều kiện}}
{\text{tổng số sự kiện đủ điều kiện}}
\]

Trong đó hai khái niệm cần được định nghĩa trước khi viết PromQL:

- **Eligible event:** sự kiện thuộc phạm vi dịch vụ và hành vi đã cam kết để đưa vào mẫu số.
- **Good event:** eligible event đáp ứng đầy đủ tiêu chí thành công đã công bố.

Ví dụ với các GET đọc danh sách đơn theo quyền:

```text
Eligible:
  GET /v1/orders?status=READY
  gửi qua public gateway được hỗ trợ,
  có credential hợp lệ và request hợp schema,
  trong cửa sổ đo.

Good:
  Trả response hợp đồng,
  đúng tenant và projection,
  kết quả khả dụng trong ≤ 500 ms tại gateway/client boundary.

Bad:
  Lỗi do provider, timeout, body sai hợp đồng,
  hoặc quá 500 ms dù HTTP 200.
```

### 4.1. Tại sao phải viết rõ mẫu số?

Nếu chỉ đếm `200` và `500`, có thể vô tình:

- Bỏ gateway timeout vì request không tới application server.
- Bỏ client abort/cancellation dù xảy ra do server chậm.
- Đưa request độc hại/không hợp lệ vào denominator và làm méo SLO.
- Loại toàn bộ `429`, kể cả khi provider chặn **request hợp lệ dưới quota**.
- Đếm một intent retry năm lần thành năm thất bại dù consumer cuối cùng thành công, hoặc ngược lại chỉ đếm retry thành công và bỏ lần lỗi đầu.
- Bỏ giờ không có request, làm hệ thống hoàn toàn mất kết nối có vẻ “không lỗi”.

**Mẫu số là một phần của hợp đồng SLI.** Thay đổi eligibility definition có thể làm chỉ số đổi mạnh dù hệ thống không thay đổi.

## 5. Định nghĩa event: request, attempt, intent hay hoàn tất tác vụ?

Một nghiệp vụ có thể tạo nhiều lần gọi HTTP:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as API Gateway
    participant A as Order API
    participant W as Async Worker
    C->>G: POST /orders, intent K
    G->>A: Forward request
    A-->>G: 202 + operationId
    G-->>C: 202 Accepted
    C->>G: GET /operations/op_901
    G-->>C: 200 RUNNING
    W->>A: Commit order / mark success
    C->>G: GET /operations/op_901
    G-->>C: 200 SUCCEEDED
```

Bạn có thể đo bốn loại khác nhau:

| Đơn vị đo | Câu hỏi nó trả lời |
|---|---|
| **HTTP request attempt** | Mỗi lần truyền tới gateway nhận kết quả thế nào? |
| **Consumer intent** | Một ý định tạo đơn, kể cả retry, cuối cùng có hoàn tất đúng không? |
| **Operation/job** | Công việc bất đồng bộ có hoàn tất trước deadline không? |
| **Full consumer journey** | Người tích hợp có nhận được và dùng được kết quả cuối không? |

Một SLI theo HTTP attempt rất phù hợp để vận hành gateway/API. Một SLI theo intent/job thường gần hơn với trải nghiệm tác vụ. **Không trộn số lượng attempts với intents trong cùng tỷ lệ**; cần định danh để tránh đếm trùng.

### 5.1. Vì sao retry làm méo request success ratio?

```text
Intent 901:
  Attempt 1 → 504
  Attempt 2 → 504
  Attempt 3 → 201 Created

Theo attempt:
  good requests = 1 / 3

Theo business intent:
  successful intent = 1 / 1,
  nhưng latency và user experience có thể đã rất tệ.
```

Hai chỉ số đều có giá trị nếu được đặt tên rõ. Không dùng intent success để che dấu bão retry; không dùng attempt error ratio làm bằng chứng mọi consumer intents đều thất bại.

### 5.2. Identity của intent phải có giới hạn truy cập

`Idempotency-Key` hoặc `clientRequestId` có thể giúp tương quan attempts, nhưng không đưa raw token, user ID, order ID hay intent ID vào **metric labels** có cardinality cao. Dùng chúng trong logs/traces được kiểm soát và dùng **aggregated counters** cho SLI.

## 6. Ranh giới đo: ở đâu phản ánh điều consumer thật sự thấy?

```mermaid
flowchart LR
    C[Consumer application] --> E[Public edge / CDN]
    E --> G[Gateway]
    G --> A[API service]
    A --> D[(Database / Cache)]
    A --> Q[Async queue / worker]
    Q --> P[External partner]
    E -. request outcome .-> M[SLI metrics]
    C -. real-user observation .-> M
    Q -. terminal job outcome .-> M
    A -. traces and diagnostics .-> M
```

**Server-side latency** có thể chỉ đo từ lúc handler nhận request tới lúc trả response. Consumer còn trải nghiệm:

- DNS và kết nối mạng; TLS handshake khi cần.
- CDN/gateway, WAF, proxy và queueing.
- Retry, backoff và mất response.
- JSON download/decompression và parsing.
- Thời gian chờ operation/webhook.
- Dữ liệu stale, thiếu quyền hoặc sai nội dung.

### 6.1. Đừng dùng một thời điểm cho mọi câu hỏi

| Điểm đo | Hữu ích khi | Giới hạn |
|---|---|---|
| **Application handler** | Tìm DB/CPU/serializer chậm | Không thấy lỗi edge, network, client |
| **Gateway/edge** | Đếm lỗi/thời gian tại ranh giới server public | Không thấy toàn bộ mạng và client parsing |
| **Client SDK/RUM** | Đo trải nghiệm phía consumer | Có sampling bias, thiếu dữ liệu khi app offline/crash |
| **Synthetic probe** | Kiểm một tác vụ chuẩn theo lịch, kể cả lúc không có traffic | Không đại diện mọi consumer, region, payload |
| **Worker/job ledger** | Đo end-to-end completion của tác vụ nền | Không trực tiếp đo tải file và hiển thị kết quả |

**Một SLO có thể có ranh giới đo rõ ở gateway**, cộng với SLI bổ sung ở client/job. Không nên ghi “latency từ phía người dùng” khi thực tế chỉ đo application handler.

### 6.2. Lỗi gateway phải được đếm

Nếu gateway trả `502`/`503`/`504` trước khi handler nhận request, dashboard chỉ dựa trên metrics handler sẽ **bỏ sót những lỗi consumer đang thấy**. Nên dùng quan sát từ public boundary hoặc bổ sung gateway metrics một cách không đếm kép.

### 6.3. Không có request không đồng nghĩa hệ thống khỏe

Nếu API hoàn toàn không thể kết nối, một counter success/error ở handler có thể **không tăng**. Dùng synthetic probes và giám sát telemetry pipeline để nhận biết mất khả dụng hoặc mất dữ liệu đo.

## 7. Chọn một tập SLI đại diện cho đặc tính người dùng quan tâm

Các nhóm chỉ số thường có ích:

| Loại SLI | Sự kiện tốt minh họa | Ví dụ thất bại cần bắt |
|---|---|---|
| **Availability / successful service** | Request hợp lệ nhận response dùng được | 5xx, timeout, không kết nối |
| **Latency** | Request hợp lệ được giải quyết trong ngưỡng | 200 nhưng mất 8 giây |
| **Correctness** | Trả đúng tài nguyên, số tiền, quyền và semantics | 200 với dữ liệu tenant khác |
| **Freshness** | Dữ liệu đọc không trễ quá giới hạn | Read model lệch 15 phút khi cần ≤ 30 giây |
| **Completeness** | Kết quả gồm đủ những phần bắt buộc | Composite 200 nhưng thiếu dòng hàng |
| **Durability / async completion** | Intent được commit và có thể tra lại; job hoàn tất trong deadline | 202 nhưng job mất hoặc fail |
| **Notification delivery** | Webhook thiết yếu tới consumer trong thời gian dự kiến | Producer ghi thành công nhưng webhook bị kẹt |

Không nhất thiết tạo SLO cho mọi metrics. Một API nhỏ có thể bắt đầu với **availability, latency và correctness guardrail**, sau đó thêm freshness/async khi use case yêu cầu.

### Chỉ số chẩn đoán khác SLI trải nghiệm

- CPU utilization, heap, GC pause.
- DB connection pool, slow query count.
- Queue depth, retry attempts, lock wait.
- Cache hit ratio và cache evictions.
- Number of pods, replication lag.
- HTTP traffic volume và bytes.

Chúng giúp giải thích **vì sao** SLI suy giảm; nhưng một cache hit ratio 95% không tự chứng minh client hài lòng.

## 8. Availability: “phục vụ được tác vụ” khác “trả 2xx”

Định nghĩa đơn giản:

\[
\mathrm{AvailabilitySLI} =
\frac{\text{eligible requests nhận outcome sử dụng được}}
{\text{eligible requests}}
\]

Nhưng “outcome sử dụng được” phải là contract của operation, **không luôn là 2xx**.

### 8.1. Một 404 có thể là kết quả hợp lệ

`GET /v1/orders/ord_does_not_exist` trả `404` có cấu trúc đúng và nhanh khi tài nguyên thật sự không tồn tại. Đây có thể là **response đúng hợp đồng** cho một lookup, không phải service outage.

Với synthetic probe kiểm một resource đã biết chắc phải tồn tại, cùng `404` là **bad event**. Chính bối cảnh tác vụ quyết định kỳ vọng.

### 8.2. Một 200 có thể là bad event

`GET /v1/stock` trả `200` nhưng response chứa số tồn âm do lỗi tính toán. Một metric “non-5xx success” sẽ coi đó là thành công, trong khi tính đúng đắn nghiệp vụ không đạt.

### 8.3. Một 202 chưa có business outcome

`202 Accepted` nói server đã chấp nhận request để xử lý tiếp, **không bảo đảm công việc nền đã hoàn tất**. Nó có thể là good event cho **acceptance SLI**, nhưng chưa đủ cho **job completion SLI**.

### 8.4. Không khuyến khích “bỏ hết 4xx” vô điều kiện

Bảng diễn giải ví dụ:

| Kết quả | Có phải provider failure trong SLI? | Câu hỏi phải xét |
|---|---|---|
| `200/201/204` | Thường good nếu body/semantics đúng | Tác vụ thật đã hoàn tất chưa? |
| `202` | Good cho acceptance nếu hợp đồng cho async | Job cuối cùng đã thành công chưa? |
| `304` | Có thể good cho conditional GET hợp lệ | Client có cached representation đúng và còn quyền không? |
| `400/422` | Thường không tính provider fault khi caller gửi sai | Server có reject sai request hợp lệ không? |
| `401/403` | Thường không tính provider fault nếu thiếu quyền thật | Authn/authz outage hoặc cấu hình sai gây từ chối hợp lệ? |
| `404` | Có thể là kết quả đúng với lookup tự do | Resource đáng lẽ phải tồn tại, có drift hoặc outage không? |
| `409/412` | Có thể là conflict hợp lệ | Concurrency được xử lý đúng hay server tranh chấp giả? |
| `429` | Phụ thuộc quota và điều kiện kích hoạt | Legitimate traffic dưới quota bị throttle do overload? |
| `500/502/503/504` | Thường bad cho eligible traffic | Từ service, gateway hay upstream? |
| Timeout/reset/không nhận response | Thường bad cho eligible attempt | Có phải caller chủ động hủy ngoài ý định? |

**Một bộ quy tắc chỉ dựa trên status class thường quá thô.** Cần xác định eligibility và outcome theo endpoint/task, cùng mã lỗi ổn định hoặc metadata để phân loại.

## 9. 4xx: lỗi client, chính sách dự kiến hay lỗi nhà cung cấp?

Nếu tất cả `4xx` được loại khỏi denominator, team có thể vô tình “cải thiện availability” bằng cách trả `403` cho một lượng lớn request hợp lệ.

### 9.1. Caller gửi input không hợp lệ

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"quantity":-3}
```

Server trả `422` đúng hợp đồng. Đây có thể được loại khỏi **eligible valid request availability SLI** theo định nghĩa, nhưng vẫn nên theo dõi **4xx rate** như một tín hiệu trải nghiệm developer và chất lượng tài liệu.

### 9.2. Service từ chối request hợp lệ

Nếu người dùng có quyền và request hợp lệ nhưng permission service outage khiến `403`, đó là **provider-caused failure**. Không được phân loại là caller error chỉ vì status thuộc 4xx.

### 9.3. 429 hợp lệ và 429 bất thường

Giả sử hợp đồng cho một client 100 requests/phút:

- Client gửi 500 requests/phút: `429` theo quota có thể là **policy-enforced response**, không phải platform availability failure trong tập request được cam kết.
- Client gửi 50 requests/phút nhưng gateway overload và trả `429`: đó là **bad event** nếu yêu cầu nằm trong phần capacity đã cam kết.

Muốn phân biệt cần trusted admission/quota outcome labels từ gateway và hợp đồng rate limit, **không chỉ dựa vào status**. Đừng đổi quota trong production rồi để denominator mới tự làm số đẹp hơn.

### 9.4. Cancel và 499 (không phải mã HTTP chuẩn)

Một số proxy dùng **499** để mô tả client đóng kết nối. Đây là mã do sản phẩm cụ thể dùng, **không phải status chuẩn HTTP**. Client có thể hủy vì chuyển màn hình; nhưng cũng có thể vì request mất 30 giây. Loại mọi 499 khỏi SLI có thể che độ trễ hoặc trải nghiệm rất kém.

Cần phân biệt cancellation hợp lệ, deadline của consumer và downstream timeout, với telemetry có giới hạn riêng tư.

## 10. Latency: đo tới kết quả dùng được, không chỉ tới response headers

Một latency SLI có thể định nghĩa:

\[
\mathrm{FastRequestSLI}_{500ms} =
\frac{\text{eligible requests trả outcome đúng trong } \le 500\,ms}
{\text{eligible requests}}
\]

Điều kiện **đúng và nhanh** rất quan trọng. Nếu đo chỉ thời gian dưới 500 ms mà bỏ qua request lỗi trả 20 ms, một service “fail fast” có thể trông rất tốt.

### 10.1. Các mốc thời gian khác nhau

```text
t0: client bắt đầu request
t1: gateway nhận
t2: application handler bắt đầu
t3: handler tạo kết quả
t4: gateway gửi xong response
t5: client nhận đủ body
t6: client parse JSON và có thể hành động
```

Các khoảng:

- `t3 - t2`: xử lý ở handler.
- `t4 - t1`: từ gateway nhận tới phục vụ xong response theo ranh giới đo.
- `t5 - t0`: thời gian request từ client, gồm mạng và body delivery.
- `t6 - t0`: thời gian client có dữ liệu sử dụng được.
- Với async job: `job_terminal_time - intent_created_time` là chỉ số khác.

Chọn một ranh giới đo nhất quán, tránh gọi metric `api_latency_seconds` mà không biết đo đến byte đầu tiên hay cuối body.

### 10.2. Phần trăm vị (percentile) và tỷ lệ dưới ngưỡng

`p95 latency = 400 ms` có nghĩa theo phân phối được đo, khoảng 95% quan sát không vượt mức đó. Nó **không nói** các quan sát này có đúng nghiệp vụ hay không.

Một SLO dạng:

> Ít nhất 99% eligible requests có outcome đúng và hoàn tất trong 500 ms trên cửa sổ 30 ngày.

là **good-event ratio** và thường dễ gắn với error budget. Percentile vẫn hữu ích cho dashboard và chẩn đoán, nhưng **đừng trung bình các p95 của từng instance** để kết luận p95 toàn hệ thống.

### 10.3. Phân phối có đuôi dài

Nếu 99% requests nhanh nhưng 1% mất 30 giây, average có thể che trải nghiệm tệ của một nhóm. Hãy quan sát p50/p95/p99 và tỷ lệ vượt ngưỡng đã chọn; đồng thời tách những thao tác khác hẳn về workload thay vì trộn tất cả endpoints vào một đường p95.

### 10.4. Kích thước response cũng ảnh hưởng latency

Một `GET /orders` trả 20 summaries có thể nhanh, nhưng endpoint khác trả file 100 MB thì không nên dùng chung một latency threshold 500 ms. Chia SLI theo **user journey/operation class**, có giới hạn payload rõ và đo tới mốc phù hợp.

## 11. Tác vụ bất đồng bộ: đo acceptance và completion riêng

Với `POST /v1/report-exports`, có hai thời điểm:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json

{"operationId":"op_901","state":"QUEUED"}
```

và sau đó:

```json
{
  "operationId": "op_901",
  "state": "SUCCEEDED",
  "downloadUrl": "/v1/report-exports/exp_901/content"
}
```

Một **acceptance SLI** có thể đo:

```text
Good: eligible POST được tiếp nhận hợp lệ,
      có operationId/Location có thể tra,
      và HTTP response trong ≤ 500 ms.

Bad: POST timeout hoặc response không có cách theo dõi.
```

Một **completion SLI** riêng:

```text
Eligible: export jobs hợp lệ đã được tiếp nhận.

Good: job đạt SUCCEEDED trước 10 phút
      và file kết quả tồn tại, đọc được,
      đúng định dạng và phạm vi dữ liệu.

Bad: FAILED, mất job, file không đọc được,
     hoặc hết deadline chưa hoàn thành.
```

### 11.1. Đếm theo job, không đếm mỗi lần polling

Một job có thể được poll 100 lần mà chỉ là một task. Đếm 100 GET `200 RUNNING` làm 100 successes sẽ bóp méo completion SLI. Nên có `operationId` để gắn outcome cuối và timestamp.

### 11.2. Deadline và nhóm job

Một export 500 bản ghi và một export 10 triệu bản ghi có mục tiêu thời gian khác nhau. Nếu cả hai đều được hỗ trợ, hãy xác định nhóm job/giới hạn tải/tiêu chí thành công; không dùng một ngưỡng không thực tế rồi loại mọi job lớn khỏi báo cáo **sau khi chúng thất bại**.

### 11.3. Không tạo khoảng “mất khỏi mẫu số”

Nếu chỉ ghi nhận completed jobs, những job treo mãi không có terminal event sẽ biến mất khỏi chỉ số. Eligible accepted jobs **phải được tính là bad sau deadline** hoặc theo quy tắc xử lý thời gian chưa đủ quan sát. Cần kiểm **right-censoring** ở cuối cửa sổ: job mới tiếp nhận chưa hết deadline không nên được gắn success hay failure tùy ý.

## 12. Correctness: một response hợp schema chưa chắc giúp consumer

Một API có thể trả `200` trong 100 ms nhưng:

- Lấy giá tiền sai đơn vị.
- Trả dữ liệu tenant khác.
- Không áp filter đúng.
- Trả trang tiếp có bản ghi trùng/lọt.
- Báo tác vụ `SUCCEEDED` dù không tạo kết quả.
- Khi retry POST tạo hai đơn.
- Trả bản đã bị thu hồi quyền từ cache.

Đó là **lỗi đúng đắn**, không phải lỗi availability theo HTTP status.

### 12.1. Correctness SLI cần oracle đáng tin

Muốn đo “% response đúng”, phải có cách xác minh độc lập:

- **Synthetic test với fixture** có kết quả kỳ vọng xác định.
- **Reconciliation** giữa output và authoritative ledger.
- **Sampling audits** có kiểm soát quyền và dữ liệu.
- **Business invariant checks**, ví dụ tổng tiền/currency, uniqueness, không oversell.
- **Cross-tenant negative probes** trong môi trường an toàn.
- **Consumer-reported invalid outcome** có phân loại và đối chiếu, không tự dùng báo cáo làm chân lý tuyệt đối.

Không chỉ đếm “schema validation PASS” như correctness SLI tổng quát; schema không chứng minh số tiền hoặc quyền đúng.

### 12.2. Các lỗi rất hiếm nhưng có mức độ nghiêm trọng cao

Một lỗi lộ dữ liệu hoặc ghi sai tiền có thể chỉ ảnh hưởng vài requests trong một triệu. Nó vẫn cần **security/integrity guardrail và quy trình sự cố riêng**, không được xếp ngang một request chậm 10 ms trong tỷ lệ thành công tổng thể.

### 12.3. Chỉ số correctness khó có denominator đầy đủ

Nếu chỉ audit 1.000 requests trong 1 triệu, bạn đo **sampled correctness**, không được công bố như 100% traffic đã được kiểm. Cần nêu sampling method, coverage, bias và độ tin cậy; nếu không có đủ dữ liệu thì đánh dấu “chưa đủ bằng chứng” thay vì tự điền 100%.

## 13. Freshness: dữ liệu đúng nhưng quá cũ vẫn là trải nghiệm sai

Một dashboard kho hiển thị đơn chờ đóng gói từ read model có độ trễ. Trả `200` nhanh với danh sách từ 15 phút trước có thể khiến nhân viên đóng gói sai đơn.

Một freshness SLI:

\[
\mathrm{FreshSLI} =
\frac{\text{eligible reads có độ trễ dữ liệu trong giới hạn}}
{\text{eligible reads}}
\]

Để đo, cần định nghĩa **mốc nguồn** và **mốc đọc**. Ví dụ:

```json
{
  "warehouseId": "wh_9",
  "asOf": "2026-11-27T08:59:55Z",
  "generatedAt": "2026-11-27T09:00:00Z",
  "items": [{"id":"ord_401","status":"READY"}]
}
```

`asOf` ở đây là mốc dữ liệu của nguồn/read model, còn `generatedAt` là thời điểm tạo response — **không tự chứng minh toàn bộ items cùng một snapshot**. Nếu composite nhiều nguồn, có thể phải công bố mốc riêng cho từng phần.

### 13.1. Độ trễ replication không phải luôn độ trễ consumer thấy

Replica lag trung bình 2 giây có thể tốt nhưng một vài warehouse partitions trễ 2 phút. Một freshness SLI theo consumer cần tính tới **các reads thực sự trả dữ liệu**, không chỉ metric replication lag toàn DB.

### 13.2. Không coi thông tin stale là quyền thực hiện command

UI có thể chấp nhận read model chậm vài giây, nhưng khi `POST /orders/{id}/start-packing`, service có thẩm quyền phải kiểm version, trạng thái và quyền hiện tại. Freshness target của read không thay concurrency control của write.

## 14. Partial results và tính đầy đủ: 200 không đủ để gọi là good

Một endpoint tổng hợp đơn hàng, trạng thái thanh toán và kho. Nếu Warehouse Service timeout, có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orders": [{"id":"ord_401","status":"READY"}],
  "warehouse": null,
  "meta": {
    "completeness": "PARTIAL",
    "unavailableSections": ["warehouse"]
  }
}
```

Đây là **hợp đồng JSON minh họa**, không phải cách HTTP mặc định diễn giải partial success. Một API có thể trả `200` với metadata đầy đủ hoặc từ chối toàn request; phải chọn theo tác vụ.

Nếu consumer chỉ cần order IDs để hiển thị danh sách, kết quả trên có thể vẫn **dùng được**. Nếu cần warehouse để quyết định vận chuyển, nó là **bad event**.

### Định nghĩa quality theo tác vụ

| Tác vụ | Có thể coi partial là good? | Điều kiện |
|---|---|---|
| List đơn để tìm mã đơn | Có thể, nếu trường bị thiếu không bắt buộc | Consumer biết phần bị thiếu và không diễn giải sai |
| Tính phí vận chuyển | Không, nếu thiếu warehouse/tariff | Không được default một mức phí giả |
| Dashboard điều hành | Có thể với nhãn “dữ liệu chưa đầy đủ” | Contract không coi KPI thiếu là giá trị chính xác |
| Xác nhận thanh toán | Không, nếu thiếu kết quả authoritative | Phải reconcile, không giả định success |

Không dùng `206 Partial Content` để biểu diễn “JSON thiếu một số phần theo nghiệp vụ”; `206` có semantics HTTP byte range. `207 Multi-Status` thuộc ngữ cảnh WebDAV và không tự bắt buộc cho composite API.

## 15. Xác định SLO cụ thể theo từng consumer journey

SLO tốt phải có **đối tượng, phép đo, tiêu chí good, denominator, cửa sổ, ngưỡng và ngoại lệ** rõ.

| Consumer journey | SLI gợi ý | SLO minh họa |
|---|---|---|
| Đọc danh sách đơn của kho | Tỷ lệ eligible list requests trả dữ liệu đúng quyền, đủ field và hoàn tất ≤ 500 ms tại gateway | ≥ 99,0% trong 30 ngày |
| Tra cứu đơn theo ID đã biết | Tỷ lệ lookup hợp lệ trả representation đúng hoặc error đúng ngữ nghĩa trong ≤ 300 ms | ≥ 99,5% trong 30 ngày |
| Tạo đơn đồng bộ | Tỷ lệ eligible create intents commit một lần và có kết quả tra cứu ≤ 5 s | ≥ 99,9% trong 30 ngày |
| Tạo export job | Tỷ lệ eligible submissions có operation ID bền vững ≤ 1 s | ≥ 99,9% trong 30 ngày |
| Hoàn tất export | Tỷ lệ eligible jobs có file hợp lệ ≤ 10 phút | ≥ 99,0% trong 30 ngày |
| Đồng bộ thay đổi đơn | Tỷ lệ eligible updates được thấy ở change feed trước 30 s | ≥ 99,5% trong 30 ngày |
| Webhook sự kiện thiết yếu | Tỷ lệ eligible events tới endpoint consumer trước deadline đã thoả thuận | Phụ thuộc trách nhiệm mạng/client, định nghĩa ranh giới rõ |

**Các ngưỡng đều là giả định để học thiết kế**, không phải số chuẩn bắt buộc. Nên chọn từ nhu cầu người dùng, quan sát hiện tại, ngân sách và khả năng kỹ thuật, không copy mọi SLO ở bảng sang production.

### 15.1. Tránh biến mọi thứ thành một con số duy nhất

Nếu tạo đơn nhanh và đúng nhưng webhook thất bại, một SLI overall “các POST 2xx” sẽ che lỗi downstream. Với các quality dimensions độc lập, dùng **một số SLO liên quan** hoặc một good-event được định nghĩa chặt (đúng *và* đủ nhanh), không gộp kiểu trung bình tùy ý như 50% latency + 50% availability.

### 15.2. Có mục tiêu theo hành động, không chỉ endpoint

Một user journey có thể phụ thuộc GET catalog, POST order, poll operation và nhận webhook. Một SLO theo **“checkout completed”** có thể được đo qua business intent ledger hoặc client telemetry; các endpoint SLO giúp định vị nguồn lỗi. Hai lớp này bổ sung nhau.


## 16. Cửa sổ đo: 5 phút, 7 ngày hay 30 ngày?

Một tỷ lệ thành công không có cửa sổ thời gian là số liệu khó diễn giải:

```text
Trong 5 phút:  100 / 100 requests tốt = 100%
Trong 24 giờ: 9.700 / 10.000 tốt = 97%
Trong 30 ngày: 299.000 / 300.000 tốt ≈ 99,667%
```

Cùng dịch vụ nhưng các cửa sổ cho góc nhìn khác nhau.

**Rolling window** như 30 ngày gần nhất phản ánh sự cố mới và tránh ranh giới lịch cố định, nhưng sự cố đã qua có thể tiếp tục ảnh hưởng SLO đến khi bad events rời cửa sổ. **Calendar window** như tháng UTC dễ báo cáo định kỳ nhưng có thời điểm reset, rất ít mẫu ở đầu kỳ.

Cần định nghĩa:

- Khoảng nhìn lại (rolling 7/28/30 ngày hoặc calendar month).
- Múi giờ và quy tắc timestamp cho request/job kéo dài qua ranh giới.
- Cách đếm những job chưa đến deadline ở cuối cửa sổ.
- Những khoảng bảo trì được loại trừ **đã được thống nhất từ trước**, không tự loại sau sự cố.
- Các vùng, consumer và môi trường thuộc phạm vi.
- Giữ version cho định nghĩa SLO khi thay đổi time window/eligibility.

**Thay cửa sổ đo sẽ thay kết quả ngay cả khi hệ thống không đổi.** Không so hai số như cùng một metric nếu định nghĩa đã khác.

## 17. Error budget: chuyển mục tiêu thành mức không tốt được phép

Với SLO dựa trên tỷ lệ events:

\[
\mathrm{AllowedBadEvents} = N \times (1-T)
\]

Trong đó `N` là số eligible events, `T` là target ở dạng tỷ lệ.

Ví dụ:

```text
SLO: 99,9% over rolling 30 days
Eligible order intents: 1.000.000
Allowed bad: 1.000.000 × (1 - 0,999) = 1.000
Actual bad: 1.200
Budget consumed: 120%
Over budget: 200 bad intents
```

### 17.1. Request budget khác time-based downtime

Nếu SLO đo **thời gian sẵn sàng** 24/7 trong 30 ngày, 0,1% của 30 × 24 × 60 phút là **43,2 phút**. Nhưng nếu SLO đo **tỷ lệ request**, 0,1% là phần trăm bad requests, **không thể tự đổi thành 43,2 phút outage**. Một phút vào giờ cao điểm có thể ảnh hưởng nhiều người hơn một giờ không có traffic.

### 17.2. Budget không phải quyền cố tình tạo lỗi

Một team có budget còn nhiều vẫn phải sửa sự cố security, tính sai tiền hoặc trả dữ liệu ngoài quyền. Error budget dùng để điều phối đánh đổi độ tin cậy và tiến độ phát hành, không miễn trừ trách nhiệm đúng hợp đồng.

### 17.3. Không gộp ba loại rủi ro thành một trung bình

Lỗi catalog chậm, lỗi checkout thất bại và lộ thông tin cá nhân không tương đương. Có thể có SLO theo journey cùng **security/integrity guardrails** có quy trình xử lý riêng.

## 18. Burn rate: phát hiện tốc độ tiêu thụ budget

**Burn rate** so bad-event fraction hiện tại với tỷ lệ lỗi mà SLO cho phép:

\[
\mathrm{BurnRate} =
\frac{\mathrm{ObservedBadFraction}}{1-\mathrm{SLOTarget}}
\]

Với SLO 99,9%:

```text
Allowed bad fraction = 0,1% = 0,001
Observed bad in recent 1h = 0,6% = 0,006
Burn rate = 0,006 / 0,001 = 6
```

Burn rate `6` có nghĩa mức lỗi trong cửa sổ đang cao gấp sáu lần mức trung bình mà mục tiêu cho phép. Nó **không có nghĩa đã dùng 600% tổng ngân sách** vì còn thời lượng và phân bố traffic.

### Vì sao dùng nhiều cửa sổ cảnh báo?

Cửa sổ ngắn như 5 phút bắt sự cố mới nhưng nhạy với ít mẫu. Cửa sổ dài như 1 giờ giảm nhiễu nhưng báo trễ hơn. Một chính sách multi-window có thể yêu cầu:

```text
Fast burn for a rolling-30-day 99.9% request SLO:
  error ratio in 1h > 14.4 × 0.001
  AND error ratio in 5m > 14.4 × 0.001

Slow burn:
  pairs of longer windows, such as 6h and 30m,
  with lower thresholds chosen for the workload.
```

**Các ngưỡng là ví dụ kỹ thuật, không phải mặc định bắt buộc cho mọi API.** Một endpoint chỉ có vài requests mỗi giờ cần quan sát và cách alert khác với một hệ thống có hàng triệu requests/phút.

### No traffic khác zero errors

Nếu không có eligible events, tỷ lệ có thể không xác định. Không tự hiển thị 100% tốt. Cần thêm synthetic probe, heartbeat/telemetry health và chỉ số phát hiện traffic giảm về zero bất thường.

## 19. Một bản định nghĩa SLO hoàn chỉnh nên trông như thế nào?

Ví dụ tài liệu **do ứng dụng tự quy ước**, không phải schema chuẩn của Prometheus/OpenAPI:

```yaml
id: warehouse-queue-read-v1
owner: warehouse-api-team
consumer_journey: render_packable_orders
event_kind: http_request_attempt
measurement_boundary: public_api_gateway
scope:
  route: GET /v1/warehouse-work-queue
  environment: production
  supported_regions: all_published_regions
eligible:
  authenticated: true
  valid_input: true
  within_contract_quota: true
good:
  response_contract_valid: true
  response_complete_for_task: true
  duration_ms_lte: 500
target: 0.99
window:
  kind: rolling
  length_days: 30
reporting:
  minimum_eligible_events: 1000
  no_data_state: insufficient_observations
diagnostics:
  - gateway_http_status
  - upstream_error_rate
  - request_duration_histogram
```

Nó làm rõ phạm vi, ranh giới, mẫu số, điều kiện good, target và data sufficiency.

**Không phải gateway nào cũng biết response thật sự đúng tenant hoặc tính tiền đúng.** Khi correctness chỉ kiểm được bằng probe/audit, tách thành **online HTTP SLI** và **correctness guardrail**, kèm coverage và thời điểm đo. Không gắn nhãn “correct” cho toàn traffic nếu chỉ kiểm status/latency.

### Version của SLO definition

Thay cách xử lý `429`, `404` hoặc tính latency từ response headers sang nhận đủ body sẽ làm SLI thay đổi. Lưu `slo_definition_version`, ghi chú đổi và đừng giả định đồ thị trước/sau dùng cùng semantics.

## 20. Metrics, logs và traces hỗ trợ nhau

Ba nguồn observability chính:

| Nguồn | Tác dụng | Giới hạn |
|---|---|---|
| **Metrics** | Counters và histograms tổng hợp cho SLI/alert | Ít thông tin từng request nếu labels được giới hạn đúng |
| **Logs** | Kết quả, error codes và context điều tra | Có rủi ro PII và chi phí cao nếu ghi raw body |
| **Distributed traces** | Đường đi qua gateway, service, DB, queue, upstream | Sampling có thể không đại diện toàn traffic |

Cho SLI rộng khắp traffic, counters ở đúng boundary thường tốt hơn **đếm trên sampled traces**.

### Ví dụ metrics

```text
api_sli_events_total{
  journey="warehouse_queue_read",
  result="good"
}

api_sli_events_total{
  journey="warehouse_queue_read",
  result="bad"
}

api_http_request_duration_seconds_bucket{
  route="/v1/warehouse-work-queue",
  method="GET",
  le="0.5"
}

api_job_sli_decisions_total{
  job_class="small_export",
  result="good"
}
```

Các tên này là **instrumentation do bài học định nghĩa**, không tự tồn tại trong framework. Counter `api_sli_events_total` chỉ tăng cho eligible attempts khi outcome đã được phân loại; requests không đủ điều kiện đo ở metric khác.

### 20.1. Một event chỉ được đếm một lần

Đừng cộng counters ở gateway và origin để đo cùng public request. Cần rõ `boundary=public_gateway` và xác định **điểm nào có thẩm quyền quyết định good/bad**. Nếu metrics bị emit cả lúc bắt đầu và lúc kết thúc, phải tránh double count.

### 20.2. Labels phải có cardinality có kiểm soát

Nên dùng route template, method, region, journey, release tier và result có số lượng hữu hạn. Không dùng raw user ID, tenant ID với cardinality rất cao, order ID, request ID, idempotency key, email, token hoặc URL chứa query bí mật làm labels.

Traces/logs có thể lưu correlation IDs theo chính sách an toàn, **không dùng credential hoặc raw PII**.

## 21. PromQL: SLI từ good events và eligible events

Giả sử chỉ các requests đủ điều kiện mới xuất hiện trong `api_sli_events_total`; result là `good` hoặc `bad`.

```promql
sum(
  increase(
    api_sli_events_total{
      journey="warehouse_queue_read",
      result="good"
    }[30d]
  )
)
/
sum(
  increase(
    api_sli_events_total{
      journey="warehouse_queue_read"
    }[30d]
  )
)
```

Đếm denominator:

```promql
sum(
  increase(
    api_sli_events_total{
      journey="warehouse_queue_read"
    }[30d]
  )
)
```

### 21.1. Tránh đo sai khi không có traffic

Nếu denominator bằng zero, tỷ lệ là **không xác định**, không phải đạt 100%. Hiển thị `No data` hoặc `Insufficient traffic` theo policy và dùng synthetic availability probe riêng.

### 21.2. Prometheus counters có giới hạn

`increase`/`rate` có logic xử lý counter reset và nội suy theo samples. Kết quả không thay event ledger giao dịch chính xác tuyệt đối. Kiểm tra retention 30 ngày, scrape gaps, label change, duplicate exporters và metric ingestion delay.

Với SLO đo jobs và dedup theo intent, có thể cần dữ liệu ledger/warehouse bền vững ngoài metrics.

### 21.3. Đừng biến event-based SLI thành time-based SLI

Query trên đếm requests, không đo số phút online. Nếu có thời gian 30 phút không ai gọi, nó không tự biết endpoint có sẵn sàng trong 30 phút đó không.

## 22. PromQL: p95 để chẩn đoán, tỷ lệ good để cam kết

Một histogram ở public gateway:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      api_http_request_duration_seconds_bucket{
        route="/v1/warehouse-work-queue",
        method="GET"
      }[5m]
    )
  )
)
```

Đây là ví dụ **Prometheus classic histogram**. Native histograms có cú pháp/tổ hợp khác. Kết quả p95 từ buckets là ước lượng tùy resolution.

### 22.1. Tại sao cần bucket đúng ngưỡng SLO?

Nếu SLO nói ≤ 500 ms, cần bucket `le="0.5"` hoặc instrument một good-event condition đo được ở thời điểm kết thúc. Nếu histogram chỉ có buckets 0.1, 1.0 và 10.0 seconds, không thể đếm chính xác bao nhiêu request ≤ 0.5 seconds từ những buckets đó.

### 22.2. Không lấy trung bình p95 của các pod

```text
p95 pod A = 100 ms
p95 pod B = 900 ms

(100 + 900) / 2 = 500 ms
→ KHÔNG phải p95 của toàn hệ thống.
```

Phải tổng hợp **phân phối** trước khi tính quantile hoặc đo good-event ratio trực tiếp. Một 500 trả nhanh không thể là good latency event trong SLO “correct response within deadline”.

### 22.3. Phân biệt đo đến first byte và last byte

Một endpoint streaming/file lớn có thể trả response headers nhanh nhưng tải hết body lâu. Nếu consumer cần toàn file trước khi thao tác, time-to-first-byte không đại diện cho trải nghiệm. Hãy chọn đúng endpoint class và kết thúc đo đã công bố.

## 23. Prometheus alert theo multi-window burn rate

Một ví dụ alert dùng SLO 99,9%:

```yaml
groups:
  - name: consumer-api-slo
    rules:
      - alert: WarehouseQueueErrorBudgetFastBurn
        expr: |
          (
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read",
              result="bad"
            }[1h]))
            /
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read"
            }[1h]))
          ) > (14.4 * 0.001)
          and
          (
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read",
              result="bad"
            }[5m]))
            /
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read"
            }[5m]))
          ) > (14.4 * 0.001)
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "Warehouse queue consumer SLO burn is high"
```

**Đây là minh họa rule, không phải cấu hình áp mọi nơi.** Cần đúng metric semantics, đầy đủ dữ liệu, minimum-event thresholds ở nơi low traffic, cùng no-data alert. Alert như trên không cho biết lỗi do gateway, auth, DB hay network; dashboard/runbook phải giúp điều tra.

### 23.1. Đừng page mãi vì lỗi đã qua nhưng SLO tháng chưa đạt

SLO rolling 30 ngày có thể vẫn dưới target sau khi sự cố đã hết. Sử dụng **burn rate** để báo sự cố đang tiêu ngân sách; dùng báo cáo budget cho ưu tiên cải tiến và đánh giá phát hành.

## 24. Chia nhóm để không che một consumer bị ảnh hưởng nặng

Một overall success ratio có thể che nhóm nhỏ:

```text
Consumer group A:
  999.000 requests, 99,99% good

Consumer group B:
    1.000 requests, 60% good

Overall:
  gần 99,95% good, trong khi group B rất tệ.
```

Những nhóm hữu ích:

- Journey: create order, list orders, export.
- Region/edge POP.
- Client class hoặc SDK version.
- Priority tier có hợp đồng riêng.
- Read/write và sync/async.
- Error source: gateway, policy, storage, partner.

Dùng guardrail/synthetic probes cho một vùng hoặc nhóm khách ít lưu lượng, nhưng **đừng tạo metric label cho từng user/order**. Chọn segmentation có ý nghĩa vận hành và giữ cardinality trong giới hạn.

### Tỷ lệ tổng có thể tốt trong khi rủi ro không chấp nhận được

Một tenant bị sự cố 100% trong 5 phút nhưng nhóm khác hoạt động bình thường có thể không làm overall SLO hạ nhiều. Cần có alert theo phạm vi hoặc incident classification để không bỏ qua tác động cục bộ.

## 25. Low traffic: một bad event có thể làm SLO thấp mạnh

Một endpoint nhận 10 requests/ngày, 300 requests/30 ngày. Với target 99,9%:

```text
Allowed bad = 300 × 0,001 = 0,3 events

1 bad event:
  success = 299 / 300 ≈ 99,667%
  under SLO target 99,9%.
```

Cần xem xét:

- Target có phù hợp với tác vụ không?
- Synthetic traffic có đại diện được các lỗi khi không ai gọi?
- Có nên đo scheduled runs/jobs thay vì raw HTTP attempts?
- Có đủ mẫu để phân biệt tín hiệu với biến thiên nhỏ không?
- Có cần cửa sổ khác, không phải hạ target sau sự cố?

**Hai attempts thành công không chứng minh dịch vụ đạt độ tin cậy cao.** Cần ghi độ phủ dữ liệu và không mặc định no traffic = 100%.

## 26. Synthetic probes, client telemetry và real-user monitoring

| Điểm đo | Lợi ích | Hạn chế |
|---|---|---|
| Synthetic HTTP GET | Phát hiện mất kết nối kể cả lúc không có traffic | Chỉ một số path/region đã định nghĩa |
| Synthetic business journey | Kiểm create→poll→result và kết quả đúng | Có side effects, cần fixture/cleanup |
| Client SDK telemetry | Thấy retries, deadline, parsing | Không phải mọi đối tác gửi; sampling bias |
| Browser/mobile RUM | Đo mạng và hành vi thực | Ad blockers/offline/crash có thể mất metrics |
| Gateway metrics | Có độ phủ requests vào edge | Không biết full journey hoặc mạng trước gateway |
| Job ledger/reconciliation | Đo terminal outcomes cho intents | Cần lưu trạng thái bền vững và deadline policy |

Synthetic probe có POST hoặc payment phải dùng **test tenant, idempotency keys, cleanup và dependencies giả lập theo chính sách**, không tạo side effect thật trên khách hàng.

### Đừng coi những client gửi telemetry là toàn bộ consumer

Một SDK chỉ gửi telemetry sau response thành công sẽ bỏ mất trường hợp app crash/không có mạng. SLI client-side phải mô tả collection/sampling, những lần mất đo và mức độ đại diện. **Tách user-perceived SLI với provider-attributed SLI** khi có lỗi mạng ngoài phạm vi được cam kết, đừng âm thầm loại tất cả network failures.

## 27. Distributed tracing giúp giải thích vì sao SLI giảm

Một request mất 2,4 giây:

```text
Gateway queueing          250 ms
Order API logic           150 ms
Inventory DB               40 ms
Payment upstream        1.800 ms
Serialization              30 ms
Other/network          remaining
```

Các spans có thể **chồng lấp**, nên không cộng bừa mọi duration để ra end-to-end latency. Xem critical path và đường retry/upstream.

`traceparent`/`tracestate` theo W3C Trace Context giúp tương quan cuộc gọi, **không phải chứng cứ quyền**; không tin trace ID do caller cung cấp như xác thực tenant.

Một số trace fields an toàn: operation name, route template, status, downstream service, region, deployment version và correlation ID trong hệ truy cập có kiểm soát. Tránh ghi raw token, cookie, URL chứa secrets hoặc request/response body có PII.

### Sampling caveat

Nếu chỉ giữ 1% traces, hoặc dùng tail-based sampling chọn nhiều traces lỗi, tỷ lệ success trong trace store **không đại diện toàn traffic**. SLI nên dùng metrics/ledger đầy đủ hoặc phép ước lượng đã được chứng minh, không dùng sampled traces làm denominator một cách trực tiếp.

## 28. Logging có cấu trúc và sức khỏe của phép đo

Một log minh họa:

```json
{
  "timestamp": "2026-11-27T09:00:00Z",
  "requestId": "req_example_901",
  "operation": "POST /v1/orders",
  "apiVersion": "v1",
  "httpStatus": 504,
  "durationMs": 2480,
  "outcomeClass": "PROVIDER_TIMEOUT",
  "sliEligibility": "ELIGIBLE",
  "sliResult": "BAD",
  "region": "example-region"
}
```

Không cần ghi raw payload, bearer token, cookie, card data, địa chỉ hay signed URLs. Request ID nên được dùng ở log/traces có phân quyền, không phải high-cardinality metric label.

### Những lý do metrics có thể sai

- Gateway mất metrics khi quá tải.
- Collector/scraper ngừng nhận dữ liệu.
- Label route đổi giữa release.
- Counter chỉ tăng trên success path, không tăng khi exception.
- Worker crash trước khi ghi terminal status.
- Region mới không có exporter.
- Job pending bị quên khỏi sample do quá deadline.
- RUM không gửi được các trải nghiệm tệ.

Cần giám sát **ingestion lag, missing series, exporter health, synthetic heartbeat, counter resets và unclassified outcomes**. Monitoring hỏng không nên được hiển thị là API đạt SLO.


## 29. Dùng SLO để điều hành phát hành và xử lý sự cố

Một SLO hữu ích cần **hành động khi đạt hoặc không đạt**, không chỉ một biểu đồ phần trăm.

```mermaid
flowchart TD
    A[Quan sát SLI và error budget] --> B{Consumer đang chịu hại / fast burn?}
    B -- Có --> C[On-call: giảm tác động trước]
    C --> D[Rollback / feature gate / phục hồi dependency]
    D --> E[Xác minh journey hồi phục]
    E --> F[Phân tích nguyên nhân và thêm regression tests]
    B -- Không --> G{Budget còn đủ theo policy?}
    G -- Không --> H[Ưu tiên reliability work / giảm release risk]
    G -- Có --> I[Tiếp tục phát hành kèm canary guardrail]
    H --> A
    I --> A
    F --> A
```

### 29.1. Error budget policy phải do tổ chức thống nhất

Một policy minh họa:

- **Fast burn tác động tạo đơn:** page on-call và đánh giá rollback/feature flag.
- **Budget còn rất ít:** xem xét hoãn thay đổi rủi ro cao, ưu tiên sửa các nguyên nhân lặp.
- **Budget vẫn còn nhưng correctness/security incident:** vẫn xử lý theo mức độ nghiêm trọng, không viện SLO chung để trì hoãn.
- **Triển khai canary:** so SLI mới và baseline cùng phân nhóm consumer, đồng thời xem các guardrails.
- **Sau incident:** cập nhật runbook, test, SLI assumptions và phương án giảm thời gian phát hiện/khôi phục.

Không có quy tắc bắt buộc “hết budget là ngừng toàn bộ deploy”. Chính sách nên phản ánh rủi ro khách hàng, tính có thể phục hồi và trách nhiệm vận hành.

### 29.2. Alert cần nối tới quyết định cụ thể

Một alert có giá trị thường ghi:

1. Consumer journey nào bị ảnh hưởng.
2. SLO target, recent bad rate và thời lượng cửa sổ cảnh báo.
3. Region/client cohort bị tác động.
4. Dashboard và trace filter tương ứng mà không lộ PII.
5. Dấu hiệu để khoanh vùng: gateway, auth, DB, cache, queue, external service.
6. Hành động giảm tác động **không làm hỏng correctness**.
7. Owner/on-call/escalation.
8. Cách xác nhận khôi phục bằng **trải nghiệm consumer**, không chỉ health check xanh.

### 29.3. SLO và release guardrails khác nhau

Một deployment làm p95 tăng 30% trong 10 phút có thể chưa làm SLO 30 ngày vi phạm; canary vẫn nên dừng nếu có tín hiệu chắc chắn rằng tail latency/error rate đang xấu đi. Ngược lại, một tháng có SLO thấp do sự cố cũ nhưng release mới cải thiện hệ thống không nhất thiết phải bị chặn. Kết hợp **short-window canary criteria** với **long-window budget policy**.

## 30. Kiểm thử hệ thống đo lường như kiểm thử một API contract

Telemetry là một thành phần được dùng để đưa ra quyết định. Nếu người viết chỉ số sai, dashboard có thể đạt 99,99% trong khi khách hàng đang gặp lỗi.

### 30.1. Test từng trường hợp phân loại

| Input / kết quả | Kỳ vọng trong HTTP-attempt SLI ví dụ |
|---|---|
| Request GET hợp lệ, 200 đúng body, 100 ms | Eligible, good |
| GET hợp lệ, 200 đúng body, 800 ms; target 500 ms | Eligible, bad |
| GET hợp lệ, 500 trong 10 ms | Eligible, bad |
| GET hợp lệ, 504 từ gateway | Eligible, bad, dù handler không nhận |
| Request sai type, 422 đúng validator | Ngoài eligible tập valid requests; theo dõi 4xx riêng |
| GET ID không tồn tại, 404 hợp contract | Phân loại theo loại lookup và kỳ vọng resource |
| Request hợp lệ dưới quota bị 429 vì platform overload | Eligible, bad |
| Request vượt quota đã công bố bị 429 | Policy response; eligibility theo hợp đồng |
| Client đóng kết nối vì bỏ màn hình | Cần policy cancellation, không tự bỏ toàn bộ |
| Bị browser mất mạng trước khi đến gateway | Gateway không thấy; client/synthetic có tín hiệu riêng |
| 202 tạo job nhưng job FAILED | Acceptance có thể good; completion phải bad |
| 200 partial response thiếu phần bắt buộc | Bad theo completion/correctness SLI |
| 304 với cached copy hợp lệ, đúng quyền | Có thể good cho conditional GET |
| 304 khi caller đã mất quyền | Security/contract failure dù response nhanh |

**Đừng mặc định một status luôn tốt/xấu cho tất cả tasks.** Trong test fixture phải biết đó là request hợp lệ, caller có quyền, loại workflow và kỳ vọng output.

### 30.2. Test logic counter và histogram

- Mỗi eligible attempt đã kết thúc đóng góp **đúng một event** vào good hoặc bad.
- Attempts invalid không len lỏi vào denominator qua một code path khác.
- Counter tăng cả khi exception/gateway rejection, không chỉ khi handler return.
- Response bị retry được đếm là **nhiều attempts**, nhưng ở intent SLI chỉ có một intent.
- Duration histogram ghi đúng đơn vị seconds/ms và ranh giới start/stop.
- Labels route templates không sinh path/raw IDs có cardinality cao.
- Metric version/labels vẫn nhất quán khi rolling deployment.
- Nếu collector lỗi, hệ thống ghi missing-data warning/health signal.
- Worker/job cuối cùng được phân loại một lần, không đếm cả FAILED lẫn SUCCEEDED vì retry event.
- Canary/synthetic traffic được phân biệt, không vô tình bóp méo production user SLO.

### 30.3. Test những điều không thể chứng minh bằng counter

Cross-tenant leaks, sai tổng tiền, làm mất một đơn hoặc duplicate charge cần **contract/security/invariant tests**, reconciliation và incident monitoring riêng. Counter `result="good"` do gateway tính từ status không thể tự kiểm business correctness.

## 31. SLI của tác vụ nền phải xử lý cohort và deadline

Một lỗi thường gặp là chỉ đếm jobs đã kết thúc:

```text
Trong ngày:
  95 jobs SUCCEEDED
   5 jobs FAILED
  20 jobs RUNNING bị kẹt vô hạn

Nếu chỉ tính terminal jobs:
  95 / (95 + 5) = 95%

Nhưng 20 jobs kẹt đã bị bỏ ngoài mẫu số.
```

Với yêu cầu hoàn thành trước deadline, định nghĩa **cohort**:

> Mỗi eligible job được tiếp nhận trong khoảng thời gian chọn trước. Sau khi hết deadline cá nhân của job, đánh dấu một lần: good nếu trước deadline đã SUCCEEDED và tạo kết quả dùng được; bad nếu FAILED hoặc chưa đạt kết quả đúng trước deadline.

### 31.1. Job chưa đến hạn không nên bị phân loại tùy ý

Giả sử deadline là 10 phút và cửa sổ đo kết thúc lúc 12:00:

- Job nhận lúc 11:20, đến 12:00 chưa thành công → bad.
- Job nhận lúc 11:55, đến 12:00 vẫn RUNNING → **chưa đủ thời gian kết luận**, cần pending/cohort lag hoặc chờ đến 12:05.
- Job nhận lúc 11:20, thành công 11:35 → bad với SLO ≤ 10 phút, dù cuối cùng thành công.
- Job nhận 11:55, thành công 12:03 → good khi quyết định sau 12:05, nếu nội dung file hợp lệ.

Không phải mọi dashboard phải chờ xong toàn bộ ngày để hiển thị, nhưng phải tránh đếm sớm các job mới như success hoặc làm chúng biến mất khỏi mẫu số.

### 31.2. Khi nào công bố “completion within X”?

Phải định nghĩa:

- Start time: khi request hợp lệ được **durably accepted** hay khi worker bắt đầu?
- End time: khi job ghi `SUCCEEDED` hay khi file có thể **được tải**?
- Cách tính retries/cancel: một intent hay nhiều executions?
- Job lớn và job nhỏ có cùng class không?
- Output checksum/row count/snapshot được xác minh thế nào?
- Nếu upload downstream bị chậm hoặc notification mất, task đã hoàn thành chưa?
- Retention của operation/resource có đủ để consumer tra lại không?

### 31.3. Không dùng HTTP 200 của polling làm job success

`GET /operations/{id}` trả `200 RUNNING` là response tốt của **status lookup**, nhưng công việc nền chưa hoàn tất. Đây phải là hai SLI khác nhau nếu cần đo cả availability của poll endpoint và completion của job.

## 32. Webhook và sự phụ thuộc vào consumer khác

Một producer có thể cam kết:

> Ít nhất 99,9% events quan trọng được **giao đến endpoint đã đăng ký** trong 60 giây, theo định nghĩa giao thành công của webhook.

Nhưng cần làm rõ **endpoint downstream có do bên tiêu thụ vận hành không** và producer có quyền quan sát kết quả đến đâu.

| Mốc | Producer có thể đo? | Có đồng nghĩa tác vụ của consumer hoàn tất? |
|---|---|---|
| Event được ghi vào outbox | Có | Chưa |
| Webhook được đưa vào queue | Có | Chưa |
| HTTP request tới consumer nhận 2xx | Có theo quan sát delivery | Chưa chắc consumer đã xử lý nghiệp vụ |
| Consumer ghi event vào inbox bền vững | Chỉ nếu contract có ACK semantics rõ | Gần hơn, nhưng vẫn chưa chắc side effect |
| Consumer hoàn thành nghiệp vụ | Thường cần callback/ack hoặc đối soát riêng | Có theo hợp đồng outcome |

### 32.1. 2xx acknowledgement không phải end-to-end business success

Một bên nhận webhook có thể trả 200 ngay khi queue được event nhưng worker của họ sau đó thất bại. Producer không thể đo **business completion** ở consumer nếu không có feedback/contract bổ sung.

### 32.2. Lỗi do consumer gây ra vẫn là trải nghiệm

Một endpoint webhook của đối tác bị 503 có thể nằm ngoài khả năng sửa của producer, nhưng sự kiện đó vẫn không được giao đúng hạn. Giữ hai quan điểm:

- **Delivery experience SLI:** điều consumer thực sự nhận.
- **Provider-attributed SLI:** chỉ những lỗi trong phạm vi trách nhiệm đã được xác định.

Nếu loại lỗi bên ngoài khỏi provider SLO, cần phân loại từ bằng chứng có thể kiểm chứng, không tự bỏ mọi 5xx của external endpoint mà không công bố.

### 32.3. Đếm attempts và events riêng

Một webhook được retry 10 lần vẫn là **một event cần giao**. Nếu đo successful attempts / total attempts, một event fail nhiều lần có thể khiến tỷ lệ rất thấp; nếu chỉ đếm thành công cuối, bỏ thời gian chậm. Dùng event identity, delivery deadline và dedup để đo đúng mục đích.

## 33. Bảo mật, dữ liệu cá nhân và fairness là guardrail độc lập

Không thể coi SLI tốt là dấu hiệu một API đã bảo vệ privacy.

Một response trong 70 ms, HTTP 200 và đúng JSON schema nhưng trả thông tin tenant A cho tenant B là **sự cố bảo mật**, không phải good event chỉ vì nhanh và 2xx.

### 33.1. Những kiểm soát cần đi cùng SLO

- Kiểm object-level và field-level authorization ở tất cả paths, kể cả cache hit/batch/include.
- Theo dõi tỷ lệ denied requests nhưng không biến mọi `403` thành provider fault.
- Audit những hành động nhạy cảm theo data classification.
- Đảm bảo metrics không chứa token, raw user ID hoặc PII như labels.
- Kiểm logs/traces và dashboards về retention, quyền truy cập và redaction.
- Giám sát request payload và response size để phòng resource abuse.
- Không làm đẹp latency bằng cách từ chối lưu lượng hợp lệ của một nhóm tenant.
- Có synthetic cross-tenant negative tests và chính sách incident riêng cho data exposure.

### 33.2. Tính công bằng với consumer tải lớn và tải nhỏ

Một SLI gộp theo volume có thể bị nhóm consumer lớn chi phối. Nếu hợp đồng công bố mức dịch vụ theo tenant class hoặc region, phải kiểm riêng các cohort này. Không nên “tối ưu SLO” bằng cách phục vụ tenant lớn tốt và bỏ mặc nhóm ít lưu lượng.

### 33.3. Quyền dữ liệu của bên tiêu thụ telemetry

Client SDK có thể thu thời gian request, status, môi trường và phiên bản, nhưng không được tự thu token, customer names hay chi tiết giao dịch ngoài mục đích/cơ sở được phép. Cần công bố chính sách dữ liệu/telemetry phù hợp khi SDK chia sẻ logs về producer.

## 34. Tình huống tính SLI/SLO từ dữ liệu thật giả lập

Một API `GET /v1/warehouse-work-queue` được đo từ public gateway với target:

> Ít nhất **99,5% eligible requests** có response hợp đồng và hoàn tất trong **500 ms**, trên rolling 30 ngày.

Trong 30 ngày có **100.000 eligible requests**. Phân loại theo những nhóm **không trùng nhau**:

| Nhóm outcome | Số events | Chất lượng |
|---|---:|---|
| Đúng response, ≤ 500 ms | 99.180 | Good |
| 5xx/timeout phía provider | 300 | Bad |
| 429 không đúng quota cho requests hợp lệ | 100 | Bad |
| 2xx đúng response nhưng > 500 ms | 400 | Bad |
| 2xx nhanh nhưng body thiếu field bắt buộc | 20 | Bad |
| **Tổng** | **100.000** |  |

Ngoài ra, có 3.000 requests từ caller không hợp lệ bị trả `400`/`422` đúng contract; theo SLI definition đã phê duyệt, **chúng không thuộc denominator 100.000** và có metric riêng.

### 34.1. Tính tỷ lệ

\[
\mathrm{SLI}=\frac{99{,}180}{100{,}000}=99.18\%
\]

Target là 99,5%, vậy:

```text
Allowed bad = 100.000 × (1 - 0,995) = 500
Observed bad = 300 + 100 + 400 + 20 = 820
Budget consumed = 820 / 500 = 164%
Exceeded by = 320 bad requests
```

**Kết luận: SLO không đạt**, dù có thể báo cáo server `2xx rate` cao hơn vì nó không tính các response 2xx chậm/thiếu field là lỗi trải nghiệm.

### 34.2. Tại sao không cộng các lỗi nếu bị chồng lấp?

Trong ví dụ này, các hàng được tuyên bố **không trùng nhau**. Trong môi trường thực, một response 500 cũng có thể mất 3 giây. Nếu cộng “5xx count” và “slow count” mà không xác định ranh giới, cùng event bị đếm hai lần.

**Mỗi eligible event phải có một kết luận good/bad cho good-event ratio**; error categories có thể đa nhãn để chẩn đoán, nhưng tổng bad events phải là **hợp (union)** chứ không phải tổng các tập chồng nhau.

### 34.3. Bổ sung lát cắt

Giả sử phần lớn 400 slow responses đến từ region B. SLI overall phát hiện không đạt, nhưng việc chia theo region giúp khoanh vùng và ngăn nhóm đông ở region A che sự cố của B. Không suy luận root cause chỉ từ slice; dùng traces và dependency metrics để kiểm chứng.

## 35. Viết contract tests cho SLI instrumentation

Một test harness có thể gửi traffic có kết quả biết trước và đối chiếu **SLO counter** với response thực. Đây là cách phát hiện những đường ghi metrics bỏ sót exception hoặc đếm nhiều lần.

### 35.1. Một kịch bản test tất định

```text
Given:
  synthetic test tenant, 10 valid GETs, max latency 500 ms

Outcomes induced:
  6 correct responses under threshold
  2 responses HTTP 200 but take 800 ms
  1 gateway 504 before origin handler runs
  1 response HTTP 200 under threshold but missing required field

Expected:
  eligible SLI decisions = 10
  good = 6
  bad = 4
  SLI = 60%

Additionally:
  2 invalid GETs produce correct 400 validation errors
  and do NOT appear in this valid-request SLI denominator.
```

Test nên chạy với clock/fault injection phù hợp, không cố làm thật 800 ms bằng `sleep` dễ flaky. Dùng mốc thời gian do test harness điều khiển hoặc server test clock.

### 35.2. Kiểm metric ở đúng điểm đo

1. Kiểm raw HTTP responses qua gateway.
2. Kiểm counters `good`/`bad` tăng theo kỳ vọng, sau khi cho phép telemetry pipeline cập nhật.
3. Kiểm API handler không ghi event trùng với gateway.
4. Kiểm route labels cố định, không chứa ID/PII.
5. Kiểm no-data/telemetry-error không bị ghi thành good.
6. Kiểm khi deploy hai phiên bản labels/definitions nhất quán.
7. Với job SLI, kiểm deadline expiry và terminal event đúng một lần theo cohort.

### 35.3. Client retries và high-cardinality

Dùng cùng một `Idempotency-Key` gửi ba HTTP attempts: HTTP SLI có thể có ba outcomes nhưng **business intent SLI chỉ một**. Không dùng bản thân key làm metric label; test harness có thể dùng ID trong một ledger/trace có quyền để đối chiếu kết quả.

## 36. Ma trận kiểm thử chất lượng SLI/SLO

| Tình huống | Điều cần xác minh |
|---|---|
| 200 body đúng nhưng chậm | Bad cho SLO good-and-fast |
| 200 body sai schema | Không coi chỉ status 200 là good |
| 200 với dữ liệu tenant khác | Security incident dù response nhanh |
| 202 job sau đó FAILED | Acceptance và completion phân biệt |
| 202 job kẹt quá deadline | Bad sau deadline; không mất khỏi denominator |
| GET operation 200 RUNNING | Good cho status lookup, chưa good job completion |
| HTTP 304 với quyền hợp lệ | Đúng conditional response, được phân loại theo contract |
| 304 dù caller mất quyền | Lỗi authorization/contract |
| 400 input sai hợp lệ | Không gán provider failure nếu excluded theo định nghĩa |
| 403 do authz service outage | Được đánh giá như provider-caused failure |
| 404 với missing resource | Good/bad theo lookup scenario |
| 429 vượt quota hợp đồng | Policy outcome; metrics riêng |
| 429 do gateway overload dưới quota | Bad nếu request eligible |
| 499 do client chủ động hủy | Phân loại theo cancellation policy, không bỏ mọi 499 |
| Gateway 502/503/504 | SLI thấy lỗi dù handler không nhận |
| Client mất mạng trước gateway | Client/synthetic SLI thấy, gateway SLI không đo |
| Một intent retry 5 lần | HTTP attempts và business intent đếm khác |
| Same key retry tạo 2 resources | Correctness failure dù response 2xx |
| Partial JSON thiếu phần bắt buộc | Bad theo task semantics |
| Read model dữ liệu trễ | Freshness SLI có oracle/mốc thời gian |
| Histogram không có bucket tại 500 ms | Không tuyên bố có thể đo chính xác threshold |
| Gộp p95 của hai pods bằng trung bình | Phát hiện cách tổng hợp sai |
| Telemetry collector tắt | No data warning, không hiện đạt 100% |
| Chỉ lưu sampled error traces | Không dùng chúng làm denominator đại diện |
| Region B lỗi nặng nhưng A tốt | Dashboard slice/guardrail phát hiện |
| Một ngày không có traffic | Synthetic probe/coverage xử lý |
| Tải file hoàn tất chậm | SLI chọn last byte/usable outcome theo task |
| Quyền tenant thay đổi giữa GET và retry | Không làm lộ dữ liệu từ ledger/cache |
| Rolling vs calendar 30-day window | Định nghĩa được version và kiểm toán |
| Unknown error code/server version | Outcome classification không tự coi good |
| Canary làm 429 tăng trên khách hợp lệ | Guardrail/rollout policy phát hiện |
| SLI event bị emit hai lần | Tổng eligible count không nhân đôi |

## 37. Bài tập tình huống: “API xanh” nhưng đối tác liên tục khiếu nại

Một đội vận hành một nền tảng tích hợp đặt hàng:

- Server dashboard báo `99,99% HTTP 2xx` và `p95=80ms`.
- Gateway trả 504 cho một số requests không đi đến handler.
- `POST /orders` trả `202` nhanh, nhưng 3% jobs thất bại sau 15 phút.
- SDK tự retry tạo khóa idempotency mới, gây một số đơn trùng.
- Gateway trả 429 khi vượt quota, nhưng cũng trả 429 khi backend quá tải dưới quota.
- Một số GET orders trả `200` chứa list trễ 10 phút; UI cần độ mới ≤ 30 giây.
- RUM chỉ báo cáo requests đã thành công.
- Traces dùng tail-based sampling giữ chủ yếu những request lỗi.
- Nhóm Asia có 100.000 requests/ngày, nhóm Europe chỉ 200 requests/ngày và đang lỗi 50%.
- Metrics chỉ thu từ application handler, không từ CDN/gateway.
- On-call có alert CPU cao nhưng không có alert theo trải nghiệm người dùng.
- Team muốn công bố “SLO = 99,99%” chỉ dựa vào con số 2xx nội bộ.

### Câu hỏi thực hành

1. Chọn ba **consumer journeys** cần đo riêng, mỗi journey có tiêu chí success cụ thể.
2. Định nghĩa eligible/good/bad cho `POST /orders` theo HTTP acceptance và theo job completion.
3. Vì sao một `202` không thể được đếm là tạo đơn thành công cuối cùng?
4. Vì sao `p95=80ms` của handler không đại diện trải nghiệm client?
5. Hai loại `429` cần được phân loại khác nhau dựa trên điều gì?
6. Chọn SLI đúng cho độ mới dữ liệu; mốc nào phải được quan sát?
7. Làm sao tránh đếm một business intent thành năm tasks vì retry?
8. Với nhóm Europe chỉ 200 requests/ngày, làm sao vừa có tín hiệu đáng tin vừa tránh overall traffic che lỗi?
9. Những vấn đề gì xảy ra khi dùng tail-based traces hoặc RUM chỉ từ success làm denominator?
10. Đề xuất các gateway/worker/consumer metrics cần thiết.
11. Thiết kế một SLO 30 ngày và một fast-burn alert có hành động cụ thể.
12. Viết tám test cases chứng minh telemetry đúng khi gateway 504, 202→FAILED, 429, retry, stale read và collector outage.
13. Nếu consumer timeout nhưng server đã commit, correctness SLI nên đối soát thế nào?
14. Khi nào sự cố không vi phạm SLO tổng nhưng vẫn phải mở incident nghiêm trọng?

### Gợi ý giải quyết

- **(1)** Ví dụ list orders, create order intent, export/async completion; mỗi task có ngưỡng và oracle riêng.
- **(2)** Acceptance là có operation ID bền vững; completion là đơn được commit một lần trước deadline và có thể tra lại.
- **(3)** 202 chỉ nói tiếp nhận; cần job ledger/terminal outcome.
- **(4)** Handler không đo edge, mạng, retry, parsing, worker và polling.
- **(5)** Policy quota đã công bố và request hợp lệ trong mức được hỗ trợ; không phân loại chỉ theo status.
- **(6)** Mốc cập nhật authoritative và data watermark/asOf, với scope partition cần đo.
- **(7)** Dùng trusted intent ID/idempotency scope cho job SLI, đo attempts riêng.
- **(8)** Per-region slice, synthetic journeys, minimum sample awareness và incident guardrails.
- **(9)** Sampling có bias, không đại diện mọi requests và có thể thiếu hoàn toàn thất bại.
- **(10)** Edge counters/histograms, job terminal outcome/age, retries, gateway 5xx, freshness, authz, telemetry health.
- **(11)** Target/chủ sở hữu/cửa sổ/eligibility và alert theo burn rate; có runbook.
- **(12)** Test HTTP status/body, outcome classification, denominator và job decisions có thể tái hiện.
- **(13)** Dùng business ledger/correlation ID xác nhận một intent, không đếm POST timeout là business failure tuyệt đối.
- **(14)** Data exposure, double charge hoặc sai tiền cần xử lý nghiêm trọng ngoài tỷ lệ overall.

**Bài tập mở rộng:** Với dữ liệu của mục 34, tính lại SLI khi 400 requests chậm trở nên nhanh nhưng 20 response sai schema vẫn còn. Xác định phần budget được “khôi phục” trong cửa sổ đo theo phép đếm mới, và giải thích vì sao **cải thiện latency không chữa lỗi correctness hoặc bảo mật**.

## 38. Checklist trước khi công bố SLO cho một API

- [ ] Có danh sách consumer journeys và tác vụ thực sự cần hỗ trợ.
- [ ] Đã định nghĩa SLI, SLO, SLA và error budget không lẫn nhau.
- [ ] Mỗi SLO có owner, window, boundary, unit, target và version định nghĩa.
- [ ] Eligible events được giải thích rõ; không thay denominator sau incident để làm số đẹp.
- [ ] Good event yêu cầu **outcome đúng và trong deadline** nếu đó là kỳ vọng của consumer.
- [ ] Phân biệt HTTP attempts, business intents và async jobs.
- [ ] 202 acceptance không được đếm thay terminal completion.
- [ ] Job SLI xử lý đúng deadline, cohort, pending và jobs kẹt.
- [ ] 4xx, 429, 404, 304, 499/cancel được phân loại theo bối cảnh hợp đồng.
- [ ] Gateway errors được quan sát, không chỉ application handler.
- [ ] Có SLI client/synthetic bổ sung khi network/offline làm edge không thấy sự cố.
- [ ] Latency ranh giới đo rõ: handler, edge, last byte hoặc usable result.
- [ ] Histogram buckets đáp ứng threshold, không trung bình p95 giữa các pods.
- [ ] Correctness/freshness/completeness có oracle hoặc guardrail thật, không giả định từ 2xx.
- [ ] Các sự cố privacy/integrity có incident policy độc lập với error budget.
- [ ] Error budget được tính theo event-based hoặc time-based đúng định nghĩa.
- [ ] Fast/slow burn alerts có windows và ngưỡng phù hợp traffic.
- [ ] No traffic, low traffic và telemetry outage có trạng thái riêng.
- [ ] SLI metrics ghi good/bad đúng một lần với labels hữu hạn.
- [ ] Logs/traces không chứa credentials/PII và có phân quyền/retention.
- [ ] Tail-sampled traces không bị dùng như thống kê đại diện toàn traffic.
- [ ] Có segmentation theo journey, region và consumer class để tránh che nhóm nhỏ.
- [ ] Synthetic tests chạy trong sandbox/test tenants và không gây side effects thật.
- [ ] Có contract tests xác minh numerator/denominator với outcomes biết trước.
- [ ] Release canary dùng short-window guardrails kết hợp rolling-window budget.
- [ ] Mỗi alert dẫn tới dashboard, owner, runbook, escalation và hành động giảm tác động.
- [ ] Sau incident có phân tích ngữ nghĩa lỗi, test hồi quy và kiểm tra phép đo.
- [ ] Các ngưỡng đưa ra có bằng chứng phù hợp nhu cầu và tải, không sao chép mù từ ví dụ.

## 39. Ghi nhớ

**SLI và SLO phản ánh trải nghiệm của bên tiêu thụ khi chúng được định nghĩa từ tác vụ, chứ không chỉ từ server metrics.** HTTP `200` không chứng minh dữ liệu đúng, `202` không chứng minh tác vụ đã hoàn tất và một p95 nhanh trong handler không đo hết gateway, retry, mạng, polling hoặc downstream. Vì vậy, hãy bắt đầu với câu hỏi: **consumer nhận được kết quả gì, có đúng không và trong bao lâu?**

**Một SLI có nghĩa phải ghi rõ đơn vị sự kiện, eligibility, tiêu chí good và phạm vi đo.** Phân biệt request attempts với intents/jobs; không loại tất cả `4xx` và `429` vô điều kiện, không coi 0 traffic là 100% availability, không tự lấy sampled traces hoặc RUM chỉ ghi success làm denominator. Với dữ liệu async, cần cohort, deadline và quyết định outcome duy nhất. Với correctness và freshness, cần nguồn kiểm chứng đáng tin ngoài status code.

**SLO chỉ hữu ích khi dẫn tới hành động vận hành.** Dùng error budget và burn rate để phát hiện tốc độ mất độ tin cậy, đặt alerts gần trải nghiệm người dùng, bảo vệ các nhóm consumer nhỏ và tích hợp với canary, rollback và runbook. Đồng thời bảo vệ dữ liệu nhạy cảm trong metrics/logs/traces; một security/integrity incident không thể được “bù” bằng những requests 2xx nhanh.

Trong module `INTEGRATION_API_FUNDAMENTALS`, xây SLI/SLO đúng giúp biến lời hứa của **hợp đồng tích hợp HTTP và dữ liệu** thành kỳ vọng có thể đo, kiểm thử, quan sát và cải thiện — kể cả khi có retry, partial data, background jobs và các lỗi không xuất hiện trong dashboard application server.

**Tài liệu tham khảo để học thêm:**

- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): chọn SLI, SLO, error budgets theo mục tiêu người dùng.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): thực hành xác định sự kiện tốt, ngưỡng và cửa sổ đo.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): burn-rate alerts và multi-window concepts.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): gắn thuộc tính ổn định cho HTTP, RPC và các lớp observability.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile` và xử lý counters/histograms.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): tương quan distributed traces qua `traceparent` và `tracestate`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa HTTP status, response và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, stale behavior và validators.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): lỗi HTTP có cấu trúc giúp phân loại outcome theo hợp đồng.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả operation, request, response, status, schema và error contract.
