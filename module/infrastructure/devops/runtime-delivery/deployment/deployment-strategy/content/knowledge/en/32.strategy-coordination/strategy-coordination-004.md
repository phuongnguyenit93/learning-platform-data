# Dùng shadow traffic để bổ sung bằng chứng trước giai đoạn phục vụ thật

Trước khi chuyển traffic production sang một phiên bản mới, nhóm triển khai có thể gửi bản sao của một phần request đang chạy tới candidate để quan sát cách phiên bản đó xử lý. Cách làm này thường được gọi là **shadow traffic**, **traffic mirroring** hoặc **request mirroring**. Người dùng vẫn nhận response từ phiên bản Stable; response của candidate không được trả về caller và không quyết định kết quả giao dịch. Nhờ vậy, nhóm có thể kiểm tra khả năng parse request thật, tương thích API, lỗi runtime, latency và mức tiêu thụ tài nguyên trước khi cho candidate phục vụ người dùng.

Shadow traffic bổ sung bằng chứng cho các chiến lược Recreate, Rolling Update, Blue-Green và Canary. Nó đặc biệt hữu ích khi test tổng hợp chưa đại diện đủ cho request production hoặc khi muốn kiểm tra candidate trên dữ liệu đầu vào thật. Tuy nhiên, shadow traffic không tự chứng minh candidate an toàn để ghi dữ liệu hoặc thực hiện side effect: request bị nhân đôi có thể tạo hai đơn hàng, gửi hai email, charge hai lần hoặc làm tăng tải lên database dùng chung nếu candidate không được cô lập đúng cách.

Bài học này hướng dẫn thiết kế luồng mirroring, chọn tỷ lệ traffic, cô lập side effect, bảo vệ dữ liệu, so sánh kết quả Stable/Candidate, quan sát tài nguyên và dùng evidence để quyết định bước tiếp theo. Shadow là một giai đoạn kiểm chứng trước khi phục vụ thật; nó không thay thế Canary có phản hồi thật, kiểm thử migration hay diễn tập rollback.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích shadow traffic và phân biệt nó với Canary, A/B testing, replay và dark launch.
2. Thiết kế traffic mirroring sao cho response của candidate không ảnh hưởng caller.
3. Ngăn candidate tạo side effect trùng và bảo vệ database, queue, payment, email hoặc webhook.
4. Chọn tỷ lệ mirror, sampling, concurrency và observation window theo capacity.
5. So sánh response/behavior của Stable và Candidate bằng semantic diff.
6. Bảo vệ PII, credential, tenant boundary và dữ liệu nhạy cảm trong request được mirror.
7. Kiểm tra request đồng bộ và event/message bất đồng bộ theo semantics phù hợp.
8. Dùng metrics, traces, logs và business invariant để tạo evidence bundle.
9. Đưa shadow evidence vào quality gate trước Canary, Blue-Green hoặc Rolling Update.
10. Nhận biết giới hạn của shadow và xác định các kiểm thử vẫn cần thực hiện trên traffic phục vụ thật.

## 1. Shadow traffic là gì?

### 1.1. Nguyên lý hoạt động

Trong traffic mirroring, proxy/gateway hoặc tầng ứng dụng tạo một bản sao request và gửi tới candidate. Request gốc tiếp tục tới Stable và response từ Stable được trả về client. Candidate xử lý bản sao trong luồng riêng; response của candidate chỉ dùng để quan sát, so sánh hoặc ghi nhận metrics.

```mermaid
flowchart LR
    C[Client] --> P[Gateway / Proxy]
    P -->|Request gốc| S[Stable v1]
    S -->|Response chính thức| P
    P -->|Mirror copy| M[Shadow Candidate v2]
    M --> D[Shadow telemetry / diff]
    P -->|Chỉ response Stable| C
```

Điểm quan trọng: response candidate không được trộn vào response chính thức. Nếu candidate timeout hoặc crash, request gốc vẫn được xử lý theo đường Stable, miễn là mirror path được thiết kế non-blocking và không làm proxy chờ candidate.

### 1.2. Shadow traffic cung cấp bằng chứng gì?

- Candidate có parse được request production không?
- Contract/API field, header, enum và payload có tương thích không?
- Candidate có exception, timeout hoặc dependency error không?
- Kết quả tính toán có khác Stable ngoài mức cho phép không?
- Latency và CPU/memory của candidate ra sao dưới traffic đại diện?
- Candidate có xử lý được request từ client version cũ hoặc tenant đặc biệt không?
- Có lỗi chỉ xuất hiện với payload hiếm hoặc traffic pattern thật không?

Shadow giúp giảm bất định trước khi candidate phục vụ thật, nhưng kết quả tốt chỉ áp dụng cho phạm vi request đã mirror, dữ liệu được tái tạo và dependency đã kết nối trong test.

### 1.3. Response candidate không phải response của người dùng

Với shadow mode chuẩn:

- Client chỉ nhận response từ Stable.
- Candidate không được quyết định status code/body cho client.
- Candidate failure không được làm hỏng request gốc.
- Candidate response được thu thập nội bộ để diff/metrics.
- Candidate side effect bị tắt, giả lập hoặc chuyển sang môi trường cô lập.

Nếu hệ thống vô tình route response candidate tới client, đó không còn là shadow-only path; cần xem lại routing policy và kiểm thử trước khi dùng production traffic.

## 2. Phân biệt Shadow, Canary, A/B testing và Replay

| Cách làm | Candidate nhận input gì? | Response/behavior nào ảnh hưởng người dùng? | Mục tiêu chính |
| --- | --- | --- | --- |
| **Shadow traffic** | Bản sao request/event thật | Stable vẫn trả response chính; candidate không tạo side effect production | Kiểm chứng behavior và compatibility trước phục vụ thật |
| **Canary** | Một phần request thật được route tới candidate | Candidate trả response thật cho cohort được chọn | Đo chất lượng trên người dùng/traffic thật với exposure giới hạn |
| **A/B testing** | Các biến thể được phân cohort | Mỗi cohort nhận trải nghiệm của một variant | So sánh outcome sản phẩm/UX theo experiment design |
| **Replay** | Request/event đã lưu từ trước được phát lại | Thường không trực tiếp ảnh hưởng caller; phụ thuộc replay environment | Tái hiện lỗi, regression hoặc kiểm thử offline |
| **Synthetic testing** | Input do test tạo | Không phải response của người dùng thật | Kiểm tra luồng đã biết và health cơ bản |
| **Dark launch** | Feature/code mới được triển khai nhưng chưa mở cho người dùng | Feature mới không được hiển thị hoặc kích hoạt công khai | Kiểm tra khả năng deploy và chuẩn bị tính năng |

Shadow và Canary khác nhau ở quyền ảnh hưởng response và side effect. Canary candidate thực sự phục vụ một phần traffic; shadow candidate quan sát bản sao trong khi Stable vẫn là đường trả response. A/B testing trả các variant khác nhau cho cohort để đo outcome; shadow không đo trực tiếp hành vi người dùng với variant mới.

## 3. Vị trí của shadow trong quy trình triển khai

### 3.1. Chuỗi kiểm chứng đề xuất

Một luồng có thể dùng:

1. Unit/integration/contract test trên artifact đã pin.
2. Deploy candidate ở chế độ không nhận user traffic.
3. Chạy startup/readiness và synthetic smoke test.
4. Bật shadow traffic với tỷ lệ nhỏ, giới hạn concurrency và thời gian.
5. So sánh Candidate với Stable, kiểm tra side effect và dependency load.
6. Mở rộng tỷ lệ mirror nếu capacity và evidence cho phép.
7. Đánh giá quality gate và ghi quyết định.
8. Chuyển sang Canary/Blue-Green/Rolling/Recreate theo policy.
9. Quan sát response thật và giữ rollback path.

```mermaid
flowchart TD
    A[Build artifact + contract tests] --> B[Deploy Candidate, chưa phục vụ user]
    B --> C[Startup/readiness + synthetic smoke]
    C --> D[Shadow traffic nhỏ]
    D --> E[Response diff + health + capacity + side-effect checks]
    E --> F{Đủ sample và đạt gate?}
    F -->|Chưa đủ| G[Hold / thêm sample / sửa telemetry]
    G --> D
    F -->|Fail| H[Pause mirror, điều tra hoặc loại candidate]
    F -->|Pass| I[Canary / Blue-Green / Rolling / Recreate]
    I --> J[Quan sát traffic thật + rollback readiness]
```

### 3.2. Shadow không phải một deployment strategy độc lập

Shadow là kỹ thuật tạo bằng chứng và kiểm chứng candidate. Nó có thể đi trước nhiều chiến lược:

- Trước Canary: kiểm tra candidate với bản sao traffic trước khi cho một cohort nhận response mới.
- Trước Blue-Green: kiểm tra Green bằng traffic mirror trước cutover.
- Trước Rolling Update: kiểm tra bản mới trên một số instance candidate trước khi thay từng batch.
- Trước Recreate: xác minh artifact và behavior trên môi trường tương tự trước maintenance window.

Shadow không thay thế việc tính capacity khi Stable bị rút khỏi pool, cũng không chứng minh downtime của Recreate hay cutover của Blue-Green đã đạt mục tiêu.

### 3.3. Khi nào nên dùng?

Shadow đặc biệt hữu ích khi:

- Request production đa dạng và khó tổng hợp đầy đủ bằng test fixture.
- Candidate thay đổi parser, serializer, query, business calculation hoặc runtime.
- Muốn kiểm tra compatibility với client/API version cũ.
- Cần đo latency/resource dưới traffic có hình dạng thực tế.
- Muốn phát hiện khác biệt kết quả trước khi candidate trả response thật.
- Có thể cô lập side effect và bảo vệ dữ liệu.

Không nên mirror mọi request nếu candidate chưa có cơ chế ngăn side effect, nếu dữ liệu không được phép sao chép, hoặc nếu candidate sẽ làm quá tải dependency production.

## 4. Thiết kế kiến trúc traffic mirroring

### 4.1. Mirror tại gateway/proxy

Gateway hoặc service mesh nhận request, gửi request chính tới Stable và tạo bản sao gửi tới Candidate. Đây là cách phù hợp khi muốn mirror một tỷ lệ request mà không thay đổi nhiều code producer.

Ưu điểm:

- Có thể chọn route, header, cohort hoặc tỷ lệ mirror ở một điểm tập trung.
- Không cần sửa từng client.
- Có thể giữ response candidate ngoài đường trả về client.
- Dễ đo traffic share theo route/cluster nếu proxy hỗ trợ.

Giới hạn:

- Proxy có thể không sao chép chính xác body stream, connection context hoặc timing.
- Request mirror có thể bị drop khi proxy quá tải hoặc candidate chậm.
- Một số protocol/upgrade/stream không được hỗ trợ giống HTTP request thông thường.
- Header/identity có thể bị biến đổi hoặc loại bỏ.
- Cần xác minh mirror path không block request gốc.

### 4.2. Mirror tại tầng ứng dụng

Service có thể gửi bản sao input tới candidate qua client nội bộ, message bus hoặc một shadow adapter. Cách này cho phép chọn field và chuẩn hóa payload trước khi mirror.

Ưu điểm:

- Có thể loại bỏ dữ liệu nhạy cảm hoặc chuyển sang test token.
- Có thể mirror domain command/event sau khi xác thực.
- Có thể kiểm soát timeout, retry, sampling và metadata chi tiết.

Giới hạn:

- Tăng coupling giữa producer và shadow infrastructure.
- Code mirror có nguy cơ làm tăng latency nếu thực hiện đồng bộ.
- Nếu lỗi xử lý mirror làm fail request gốc, shadow path không còn độc lập.
- Cần quản lý phiên bản adapter và schema.

### 4.3. Mirror bất đồng bộ qua queue/topic

Đối với event-driven service, producer có thể phát bản sao event vào shadow topic/queue riêng. Candidate consumer xử lý bản sao để kiểm tra schema, logic và latency.

```mermaid
flowchart LR
    P[Event Producer] --> B[Production Event Bus]
    B --> C1[Production Consumer]
    B -->|Controlled copy| Q[Shadow Topic / Queue]
    Q --> C2[Shadow Consumer]
    C2 --> X[Diff / Metrics / Logs]
    C2 -.-> S[(Isolated shadow state)]
```

Không nên để shadow consumer cùng đọc queue production theo cách cạnh tranh message với consumer chính nếu mục tiêu là sao chép. Với queue work-sharing, một message thường được giao cho một consumer trong nhóm; thêm consumer mới có thể lấy mất task của Stable thay vì tạo bản sao. Cần dùng fan-out subscription, event bus rule, producer-side copy hoặc cơ chế mirror chuyên dụng.

### 4.4. Bảo đảm shadow path không block đường chính

Shadow path cần có:

- Timeout ngắn và độc lập.
- Queue/buffer bounded nếu mirror bất đồng bộ.
- Drop policy rõ khi candidate hoặc shadow broker quá tải.
- Không retry vô hạn.
- Không propagate lỗi candidate về response Stable.
- Circuit breaker hoặc kill switch để tắt mirror nhanh.
- Metrics về số request được mirror, bỏ qua, lỗi gửi và lỗi xử lý.

Nếu mirror copy không thể gửi, request gốc vẫn phải hoàn tất theo contract. Tuy nhiên, cần ghi nhận tỷ lệ mirror bị mất; sample không đầy đủ thì quality gate phải Hold/Unknown thay vì coi candidate pass.

## 5. An toàn side effect: nguyên tắc quan trọng nhất

### 5.1. Vì sao nhân đôi request có thể gây hại?

Một request production có thể:

- Tạo đơn hàng hoặc invoice.
- Charge/capture/refund payment.
- Giảm tồn kho hoặc giữ reservation.
- Gửi email, SMS, push notification.
- Gọi webhook/partner API.
- Ghi audit event hoặc publish message.
- Tạo file, object hoặc job.

Nếu Stable và Candidate cùng chạy logic side effect trên cùng hệ thống production, một request được mirror có thể thực hiện hành động hai lần. Việc bỏ response candidate không tự ngăn side effect.

### 5.2. Các lớp bảo vệ

Ưu tiên kết hợp nhiều lớp:

1. **Read-only mode:** candidate không có quyền ghi database hoặc gọi API ghi.
2. **Side-effect adapter:** thay email/payment/webhook/queue publisher bằng stub hoặc sink chỉ ghi nhận ý định.
3. **Isolated data store:** dùng database/schema/bucket/queue riêng cho candidate.
4. **Sandbox credentials:** dùng credential sandbox cho payment và partner API.
5. **Network policy:** chặn candidate gọi endpoint production có side effect.
6. **Feature guard:** kiểm tra shadow mode ở server side, không chỉ dựa vào header từ client.
7. **Audit:** ghi mọi attempt side effect bị chặn để phát hiện code path ngoài dự kiến.

Không dựa duy nhất vào một biến môi trường `SHADOW=true` nếu candidate vẫn có credential production và không có guardrail ở tầng network/permission.

### 5.3. Shadow mode ở application layer

Một interface có thể tách business logic khỏi side effect:

```python
class PaymentGateway:
    def capture(self, payment):
        raise NotImplementedError


class ShadowPaymentGateway(PaymentGateway):
    def capture(self, payment):
        # Chỉ ghi nhận ý định; tuyệt đối không gọi provider thật.
        return {
            "mode": "shadow",
            "wouldCapture": True,
            "amount": payment.amount,
            "currency": payment.currency,
        }
```

Đây là ví dụ minh họa. Cần bảo đảm mọi đường side effect đều đi qua adapter được kiểm soát. Code có thể gọi trực tiếp SDK hoặc database ở một nhánh khác; vì vậy phải kiểm tra quyền IAM/network và audit log, không chỉ review một interface.

### 5.4. Database và cache

Candidate có thể cần đọc production data để tính kết quả giống Stable. Rủi ro:

- Query mới làm tăng CPU/IO/lock trên database dùng chung.
- Candidate tạo connection pool riêng làm cạn connection limit.
- Cache miss gây tải dồn lên database.
- Candidate ghi cache key trùng làm thay đổi response của Stable.
- Candidate chạy migration hoặc background cleanup ngoài ý muốn.

Biện pháp:

- Dùng database read replica hoặc snapshot/sanitized copy khi phù hợp.
- Nếu đọc production, cấp read-only identity và query budget.
- Giới hạn concurrency, query timeout và connection pool.
- Dùng cache namespace riêng, không ghi đè key của Stable.
- Tắt migration, cleanup, scheduler và consumer ghi dữ liệu.
- Theo dõi DB saturation, query latency, lock wait và cache hit ratio.

Read replica có replication lag; kết quả diff có thể khác Stable vì snapshot không đồng thời. Ghi rõ data freshness khi diễn giải mismatch.

### 5.5. Queue, email và webhook

Candidate không được publish message production hoặc gửi notification thật. Dùng shadow topic, fake provider hoặc sink. Nếu cần kiểm tra payload gửi đi, lưu payload đã được làm sạch và không chứa token/PII không cần thiết.

### 5.6. Payment và nghiệp vụ không thể lặp

Không dùng production mirror để thực hiện charge/refund thật. Dùng sandbox provider, deterministic simulation hoặc read-only reconciliation. Đối với các thao tác không thể lặp, chỉ so sánh quyết định/tính toán trước side effect, không thực hiện side effect trong candidate.

## 6. Bảo vệ dữ liệu và quyền riêng tư

### 6.1. Request mirror có thể chứa dữ liệu nhạy cảm

Request production có thể chứa:

- PII như tên, email, số điện thoại, địa chỉ.
- Access token, cookie, API key hoặc session identifier.
- Dữ liệu thanh toán hoặc thông tin định danh.
- Payload nội bộ, dữ liệu tenant và thông tin nghiệp vụ bí mật.

Việc mirror tạo thêm bản sao dữ liệu ở candidate, proxy buffer, log, trace và storage. Cần xác định mục đích, quyền truy cập, retention và vị trí lưu trữ trước khi bật.

### 6.2. Data minimization

- Chỉ mirror route cần kiểm tra.
- Loại bỏ header không cần thiết như `Authorization`, `Cookie` hoặc token.
- Mask/redact field nhạy cảm trước khi lưu hoặc phát sang môi trường khác.
- Dùng token giả lập có cùng shape/format nhưng không có quyền production.
- Giới hạn payload logging; ưu tiên hash/field summary thay vì lưu body đầy đủ.
- Giới hạn retention và quyền truy cập evidence.
- Không chuyển dữ liệu production sang region/environment không được phép.

Nếu candidate cần dữ liệu chính xác để tái hiện logic, sử dụng môi trường production có kiểm soát và quyền read-only theo policy; không tự ý copy dữ liệu sang môi trường thấp hơn.

### 6.3. Tenant isolation

Không để shadow candidate của tenant A đọc hoặc ghi dữ liệu tenant B. Kiểm tra tenant context, authorization policy và database row-level security. Candidate có thể chạy cùng service identity với Stable nhưng nên dùng identity riêng, quyền tối thiểu và audit riêng để phân biệt.

### 6.4. Trace/log an toàn

Không ghi nguyên request/response body nếu chứa PII hoặc credential. Dùng request ID, trace ID, release ID, route, schema version, payload size và các field đã mask. Nếu cần lưu payload mẫu, đặt retention, encryption, access control và quy trình xóa rõ ràng.

## 7. Chọn tỷ lệ mirror và giới hạn tải

### 7.1. Mirror percentage không đồng nghĩa candidate traffic share trong Canary

Mirror 10% có nghĩa khoảng 10% request gốc được sao chép tới candidate. Candidate không phục vụ 10% người dùng; Stable vẫn phục vụ request gốc. Nếu candidate có concurrency hoặc query cost cao hơn, mirror 10% vẫn có thể tạo tải đáng kể.

Tỷ lệ thực tế có thể lệch do sampling, routing theo connection, retry, request size hoặc policy theo route/cohort. Đo actual mirrored request count và dropped mirror count thay vì chỉ nhìn cấu hình phần trăm.

### 7.2. Ước lượng tải candidate

Đặt:

- `R`: request rate tổng của route được chọn.
- `p`: tỷ lệ mirror từ 0 tới 1.
- `k`: hệ số chi phí candidate so với Stable cho mỗi request.

Ước lượng request rate candidate:

\[
R_{shadow} = R \times p
\]

Ước lượng tải tương đối lên candidate:

\[
Load_{shadow} \approx R \times p \times k
\]

Ví dụ route nhận 1.000 request/giây, mirror 5%, candidate có query cost gấp 1,5 lần Stable:

\[
R_{shadow} = 1000 \times 0.05 = 50\ request/s
\]

Tải xử lý tương đối có thể tương đương khoảng 75 request/s theo chi phí Stable nếu `k = 1.5`. Đây là ước lượng sơ bộ; benchmark theo CPU, DB query, payload size và concurrency thực tế mới xác nhận được.

### 7.3. Bắt đầu nhỏ và tăng theo gate

Ví dụ policy:

| Stage | Mirror ratio | Mục đích | Điều kiện mở rộng |
| --- | ---: | --- | --- |
| Smoke | 0% production mirror | Xác minh startup và synthetic test | Candidate healthy, side effect guard pass |
| Shadow 1 | 1% | Kiểm tra luồng request cơ bản | Không có lỗi critical, dependency còn headroom |
| Shadow 2 | 5% | Tăng payload/route coverage | Diff và error rate trong ngưỡng, đủ sample |
| Shadow 3 | 10–20% | Kiểm tra tải và case hiếm | Candidate capacity và DB/queue budget đạt |
| Pre-Canary | Theo policy | Hoàn tất evidence cho route/cohort mục tiêu | Owner chấp thuận chuyển sang traffic phục vụ thật |

Các tỷ lệ chỉ minh họa. Không tăng mirror khi DB/queue đang gần saturation hoặc mirror drop rate cao.

### 7.4. Giới hạn concurrency và backpressure

Candidate nên có:

- Maximum concurrency riêng.
- Queue bounded cho mirror event.
- Request timeout ngắn hơn đường Stable nếu không cần đợi lâu.
- Sampling/drop policy khi quá tải.
- Circuit breaker và kill switch.
- Rate limit theo route/tenant nếu phù hợp.

Khi candidate quá tải, drop mirror copy trước; không để mirror queue tăng vô hạn hoặc chiếm connection pool của Stable. Ghi nhận số mirror bị drop để điều chỉnh evidence completeness.

### 7.5. Chọn traffic đại diện

Không chỉ chọn request ngẫu nhiên nếu route critical hiếm. Có thể phân tầng sampling theo:

- Route/method và business operation.
- Region/zone.
- Client version.
- Tenant tier hoặc cohort đã được phép.
- Payload size/workload class.
- Success/error class nếu replay có thể tái hiện lỗi.

Sampling theo user ID có thể tạo bias hoặc privacy risk; nếu cần cohort ổn định, dùng hash/identifier được phép và không đưa identifier nhạy cảm vào metric label.

## 8. So sánh kết quả Stable và Candidate

### 8.1. Không so sánh response thô một cách máy móc

Response có thể khác nhau hợp lệ vì:

- Timestamp, request ID hoặc generated ID khác nhau.
- Thứ tự field trong JSON không có ý nghĩa.
- Giá trị ngẫu nhiên hoặc nonce.
- Cache state, replication lag hoặc dữ liệu thay đổi giữa hai lần đọc.
- Candidate chạy sau Stable nên nhìn thấy trạng thái dữ liệu khác.
- Response có field nội bộ chỉ xuất hiện ở một version.

Trước khi diff, định nghĩa normalization và semantic contract. Không loại bỏ field quan trọng chỉ để giảm mismatch.

### 8.2. Semantic diff

Một bộ so sánh có thể:

1. Parse response theo schema.
2. Loại/normalize field volatile đã được duyệt.
3. Chuẩn hóa thứ tự collection nếu contract không đảm bảo ordering.
4. So sánh status, business result, amount, permission và invariant.
5. Phân loại mismatch: expected, harmless, compatibility, business-critical hoặc unknown.
6. Gắn mismatch với route, release, trace và input profile.

Ví dụ pseudocode:

```python
def compare_responses(stable, candidate):
    stable_norm = normalize(stable, ignore_fields={"requestId", "servedAt"})
    candidate_norm = normalize(candidate, ignore_fields={"requestId", "servedAt"})

    if stable_norm["status"] != candidate_norm["status"]:
        return "STATUS_MISMATCH"

    if stable_norm["businessResult"] != candidate_norm["businessResult"]:
        return "BUSINESS_RESULT_MISMATCH"

    if stable_norm["amount"] != candidate_norm["amount"]:
        return "CRITICAL_AMOUNT_MISMATCH"

    return "MATCH"
```

Đây là ví dụ đơn giản. Logic normalization phải dựa trên contract; không ignore amount, permission, tenant ID hoặc field nghiệp vụ chỉ vì chúng thường khác nhau.

### 8.3. Phân loại mismatch

| Loại | Ví dụ | Hành động |
| --- | --- | --- |
| Expected | Request ID/timestamp khác | Normalize hoặc bỏ qua có kiểm soát |
| Harmless | Field debug nội bộ khác nhưng contract không ảnh hưởng | Ghi nhận và review |
| Compatibility | Candidate không parse enum/field từ client cũ | Fail/hold và sửa contract handling |
| Business | Tổng tiền, trạng thái đơn hoặc quyền truy cập khác | Hard stop, điều tra |
| Data freshness | Stable và Candidate đọc replica có lag khác nhau | Xác minh snapshot/consistency trước khi kết luận |
| Unknown | Diff không phân loại được | Hold, giữ sample/trace và điều tra |

### 8.4. Không dùng tỷ lệ match tổng để che mismatch nghiêm trọng

Nếu 99,99% response match nhưng 0,01% request bị sai quyền truy cập hoặc amount, candidate vẫn có thể không đạt. Đặt hard gate cho business invariant critical riêng; không để một score trung bình làm mất tín hiệu.

### 8.5. Candidate latency và resource metrics

So sánh:

- p50/p95/p99 candidate duration.
- Error/timeout/exception rate.
- CPU/memory/GC/cold start.
- DB query count/latency/lock/connection.
- Cache hit/miss và external dependency call.
- Queue lag/processing duration nếu async.
- Mirror delivery/drop rate.

Candidate không trả response cho client nhưng vẫn tiêu thụ tài nguyên và có thể làm shared dependency chậm đi. Theo dõi cả candidate và Stable để phát hiện tác động chéo.

## 9. Shadow cho event và background processing

### 9.1. Fan-out event, không tranh message với consumer chính

Nếu production dùng queue work-sharing, thêm shadow consumer vào cùng queue có thể khiến nó nhận message thay vì Stable. Muốn shadow, cần copy event sang topic/subscription riêng hoặc dùng broker fan-out. Giữ event ID, schema version, correlation ID và causation ID để đối chiếu.

### 9.2. Không thực hiện side effect trong shadow consumer

Shadow consumer nên:

- Parse và validate event.
- Chạy business calculation ở chế độ read-only/sandbox.
- Ghi kết quả vào shadow store riêng.
- Không ACK/modify message production thay consumer chính.
- Không publish event production downstream.
- Không gửi email/payment/webhook.
- Có TTL/retention cho shadow output.

### 9.3. Ordering và timing

Event mirror có thể tới trễ hoặc sai thứ tự so với consumer Stable. Nếu business logic phụ thuộc thứ tự, lưu sequence/aggregate version và so sánh theo entity. Không kết luận mismatch là bug khi Candidate xử lý snapshot khác thời điểm mà chưa kiểm tra data freshness.

### 9.4. Queue replay và visibility timeout

Replay event cũ có thể kích hoạt logic không giống request trực tiếp: message có thể đã hết hạn, state đã đổi hoặc consumer version khác. Dùng shadow topic, idempotent read-only handler và sample window rõ. Không reset visibility timeout hoặc ack message production chỉ để phục vụ shadow.

## 10. Observability cho shadow traffic

### 10.1. Metrics cần có

| Metric | Ý nghĩa |
| --- | --- |
| `mirror_requests_total` | Số request được tạo bản sao |
| `mirror_delivered_total` | Số bản sao tới candidate |
| `mirror_dropped_total` | Số bản sao bị drop do sampling/overload/error |
| `shadow_candidate_requests_total` | Số request candidate thực sự xử lý |
| `shadow_candidate_errors_total` | Lỗi candidate theo loại |
| `shadow_response_diff_total` | Số mismatch theo category |
| `shadow_duration_seconds` | Thời gian xử lý candidate |
| `shadow_inflight_requests` | Số request candidate đang xử lý |
| `shadow_side_effect_blocked_total` | Attempt side effect bị chặn |
| `shadow_dependency_saturation` | Tác động candidate lên dependency |
| `shadow_queue_age_seconds` | Tuổi event mirror đang chờ |

Tên metric là gợi ý; cần giữ cardinality thấp. Dùng label như service, release, route group, region và diff category. Không dùng raw URL, user ID, order ID hoặc payload làm label.

### 10.2. Correlation và trace

Giữ liên kết giữa request gốc và mirror copy bằng:

- `traceId` hoặc parent span phù hợp.
- `requestId` gốc đã được phép dùng.
- `mirrorId` riêng cho bản sao.
- `releaseId` và candidate version/digest.
- `route`, `region`, `clientVersion` ở mức phân loại an toàn.
- `shadowMode=true` trong metadata nội bộ được tin cậy.

Không cho client tự gửi `shadowMode=true` để bật quyền đặc biệt; chỉ proxy/service identity có thẩm quyền mới được đánh dấu mirror. Trace của candidate nên có span relationship để reviewer xem riêng latency và lỗi.

### 10.3. Dashboard so sánh

Dashboard nên hiển thị:

- Stable request rate và success/error rate.
- Mirror attempted/delivered/dropped rate.
- Candidate request rate và error rate.
- Response diff theo category/route.
- Candidate p95/p99 và resource saturation.
- Database/cache/queue impact lên Stable và Candidate.
- Side effect blocked count.
- Sample count, observation duration và telemetry freshness.

Nếu mirror delivery rate thấp hơn dự kiến hoặc telemetry stale, kết luận candidate pass là không hợp lệ.

### 10.4. Logs có cấu trúc

Ví dụ event log an toàn:

```json
{
  "event": "shadow.response_compared",
  "releaseId": "rel-2026-11-30-08",
  "candidateVersion": "v2",
  "routeGroup": "order-read",
  "mirrorId": "mir_123",
  "diffCategory": "MATCH",
  "durationMs": 42,
  "dataMode": "read-only"
}
```

Ví dụ này không chứa request body, token, PII hoặc business identifier. Khi cần điều tra một request cụ thể, dùng trace access có kiểm soát thay vì log toàn bộ payload.

## 11. Quality gate trước khi chuyển sang phục vụ thật

### 11.1. Các điều kiện bắt buộc

Một shadow stage chỉ nên pass khi:

- Candidate artifact/config đúng release identity đã được kiểm chứng.
- Candidate startup/readiness và synthetic smoke pass.
- Side effect được chặn hoặc cô lập và có evidence.
- Mirror delivery đủ sample/coverage theo policy.
- Candidate error/timeout nằm trong ngưỡng.
- Business-critical response diff không có mismatch.
- Shared dependency còn headroom; Stable không bị degradation do mirror.
- Telemetry fresh, có version mapping và có thể truy vết.
- Event/schema/API compatibility pass cho client/consumer versions cần hỗ trợ.

### 11.2. Pass, Warn, Hold, Fail và Unknown

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| `PASS` | Đủ sample/coverage, side-effect isolation pass, critical diff không có lỗi và capacity ổn định | Có thể xem xét chuyển sang Canary/strategy tiếp theo |
| `WARN` | Có mismatch nhỏ đã phân loại hoặc regression trong tolerance | Giữ mirror stage, yêu cầu review/owner |
| `HOLD` | Sample chưa đủ, mirror drop cao, route chưa được bao phủ hoặc cần thêm chu kỳ | Không promote; bổ sung evidence |
| `FAIL` | Business-critical mismatch, side effect lọt ra production, shared dependency saturation hoặc security issue | Tắt mirror/candidate, điều tra và sửa |
| `UNKNOWN` | Telemetry stale, correlation mất hoặc evaluator không đáng tin | Không promote; khôi phục quan sát |

Không coi mirror drop là request candidate thành công. Không coi candidate không có error khi candidate thực tế không nhận request. Thiếu bằng chứng phải là Hold/Unknown.

### 11.3. Observation window và sample floor

Đặt trước:

- Minimum duration.
- Minimum mirrored request/event count.
- Route/cohort/region coverage.
- Candidate concurrency/throughput.
- Mirror delivery/drop threshold.
- Business invariant check.
- Telemetry freshness.

Nếu candidate nhận 20 request/giây và cần 12.000 request hợp lệ, sample floor cần 600 giây, tức 10 phút. Nếu một route critical chỉ có 0,1 request/giây ở tỷ lệ mirror hiện tại, cần khoảng 33 giờ để đạt 12.000 mẫu; hãy bổ sung test chuyên biệt hoặc chọn cohort đại diện thay vì tăng mirror toàn hệ thống một cách thiếu kiểm soát.

### 11.4. Shadow pass không đồng nghĩa production canary pass

Shadow chưa chứng minh:

- Candidate response được client chấp nhận.
- Client retry/cancel behavior hoạt động đúng.
- Candidate side effect thật hoạt động đúng.
- Write transaction và concurrency control an toàn.
- Rollback sau khi candidate ghi dữ liệu thực tế thành công.
- Candidate đủ capacity ở 100% traffic.

Vì vậy, sau shadow pass vẫn cần Canary/Blue-Green/Rolling test có response thật trong exposure được kiểm soát, cùng migration/rollback evidence phù hợp.

## 12. Áp dụng shadow trước bốn chiến lược triển khai

### 12.1. Trước Recreate

Recreate có thể dừng workload cũ trước khi workload mới phục vụ. Shadow giúp kiểm tra candidate trên request thật trước maintenance window:

- Deploy candidate riêng và không đăng ký vào pool user-facing.
- Mirror các route cần kiểm chứng.
- So sánh business result và latency.
- Xác minh startup, config, schema và dependency.
- Diễn tập khởi động lại artifact cũ và tính downtime/recovery.

Shadow không loại bỏ downtime nếu Recreate không có pool/failover khác. Nó giảm rủi ro logic trước thời điểm dừng phiên bản cũ.

### 12.2. Trước Rolling Update

Shadow candidate có thể chạy song song với Stable trước khi bắt đầu thay batch:

- Xác minh candidate chịu được request shape thật.
- Kiểm tra mixed-version API/schema behavior.
- Đo CPU/DB query cost để chọn `maxSurge`/batch size.
- Kiểm tra side effect và worker compatibility.
- Sau khi pass, rollout từng batch và tiếp tục theo dõi Candidate/Stable.

Shadow không chứng minh capacity sau khi rút một số Pod/VM; cần load/capacity test riêng cho trạng thái reduced pool.

### 12.3. Trước Blue-Green

Green có thể nhận mirror traffic trong khi Blue tiếp tục trả response:

- Deploy Green với artifact/config đã pin.
- Chưa chuyển traffic user-facing.
- Mirror request vào Green, so sánh với Blue.
- Warm cache và đánh giá capacity Green.
- Kiểm tra schema/data compatibility để Blue còn rollback-ready.
- Chỉ cutover khi routing và business gates đạt.

Green cần dùng side-effect adapter hoặc sandbox; nếu Green ghi database production, Blue có thể không đọc được state mới dù shadow response diff đẹp.

### 12.4. Trước Canary

Shadow là bước pre-canary:

- Bắt đầu mirror tỷ lệ thấp.
- Đạt sample floor và critical route coverage.
- Phân loại mismatch, sửa candidate.
- Xác minh dependency load và side-effect isolation.
- Sau đó chuyển một tỷ lệ nhỏ request thật tới candidate và để candidate trả response cho cohort đó.

Canary cần gate riêng cho user-facing response, client behavior, transaction correctness và rollback. Không chuyển thẳng 100% chỉ vì shadow diff match.

## 13. Hạn chế và sai lầm thường gặp

### 13.1. Shadow không tái hiện đúng state

Stable và Candidate có thể xử lý cùng request ở thời điểm khác nhau; database, cache hoặc inventory state đã thay đổi. Response diff có thể là do state drift, không phải code regression. Ghi data snapshot/version và kiểm tra consistency.

### 13.2. Shadow candidate gây tải lên production dependency

Candidate read-only vẫn có thể làm tăng query, connection và cache miss. Giới hạn concurrency, dùng read replica/snapshot và theo dõi shared dependency. Read-only không có nghĩa là zero impact.

### 13.3. Mirror drop nhưng dashboard vẫn xanh

Proxy có thể drop bản sao khi quá tải; candidate nhận ít request hơn mong đợi. Nếu chỉ xem candidate error rate mà không xem mirror delivery ratio, sample có thể thiếu nghiêm trọng.

### 13.4. Side effect bị bỏ sót ở một nhánh code

Một route có thể gửi email trực tiếp hoặc publish message qua SDK không đi qua adapter. Kiểm tra IAM/network egress, audit log, mock provider và test mọi branch side effect.

### 13.5. Candidate dùng dữ liệu đã bị mask không còn đại diện

Masking có thể làm thay đổi format/length/uniqueness hoặc quan hệ giữa các field. Thiết kế dữ liệu synthetic giữ đặc tính cần kiểm tra nhưng không tiết lộ dữ liệu thật. Ghi rõ giới hạn khi kết luận.

### 13.6. Mirror request không bao phủ client behavior

Request mirror không tái hiện việc client nhận response, đọc cookie/header, retry, cancel hoặc follow redirect. Những behavior đó cần Canary, contract test hoặc end-to-end test.

### 13.7. Shadow pass bị hiểu nhầm là rollback-ready

Shadow thường không thực hiện write thật và không thử cutover. Nó không chứng minh rollback sau migration hoặc side effect đã an toàn. Cần rollback rehearsal riêng.

### 13.8. Không có kill switch

Nếu candidate làm DB quá tải hoặc mirror gây latency, cần tắt mirroring nhanh mà không ảnh hưởng request chính. Kiểm tra kill switch và fallback trước khi bật production mirror.

## 14. Runbook bật và tắt shadow traffic

### 14.1. Preflight

1. Xác định release ID, artifact digest và candidate endpoint.
2. Xác minh candidate không nằm trong pool phục vụ user traffic.
3. Kiểm tra side-effect guard, IAM, network policy và sandbox credential.
4. Xác minh request data handling, redaction và retention.
5. Kiểm tra timeout, concurrency, queue capacity và kill switch.
6. Xác nhận dashboard có Stable/Candidate version, mirror delivery/drop và dependency metrics.
7. Chạy synthetic smoke trước khi bật mirror.

### 14.2. Bật mirror

1. Bắt đầu với route/cohort và tỷ lệ thấp.
2. Xác minh request gốc vẫn chỉ trả response Stable.
3. Kiểm tra candidate nhận đúng bản sao và không ghi side effect production.
4. Theo dõi mirror delivery, candidate errors, response diff và shared dependency.
5. Chờ đủ sample/window trước khi tăng tỷ lệ.
6. Ghi lại policy version, actual ratio và decision.

### 14.3. Tắt mirror

1. Đưa mirror ratio về 0 hoặc disable route policy.
2. Xác minh không còn request copy mới.
3. Drain shadow queue/in-flight candidate theo policy.
4. Giữ evidence/log cần thiết theo retention đã duyệt.
5. Xóa/expire shadow data và resource khi hết thời hạn.
6. Xác minh Stable không còn bị ảnh hưởng bởi candidate.

### 14.4. Khi cần dừng khẩn cấp

Tắt mirror ngay nếu:

- Có side effect production lọt khỏi shadow candidate.
- Candidate gây DB/cache/queue saturation hoặc ảnh hưởng Stable.
- PII/credential được gửi tới nơi lưu trữ không được phép.
- Mirror path làm tăng latency/error của request gốc.
- Candidate tạo retry storm hoặc queue backlog không kiểm soát.
- Telemetry mất khiến không thể biết mirror đang làm gì.

Sau khi tắt, giữ evidence và đối soát side effect đã xảy ra. Không xóa log hoặc queue trước khi xác định impact.

## 15. Evidence bundle cho shadow stage

Một evidence bundle nên gồm:

1. Release manifest: service, release ID, commit, digest, config và candidate version.
2. Shadow policy: route/cohort, mirror ratio, sampling, concurrency và timeout.
3. Data handling: redaction, identity, network policy, retention và side-effect controls.
4. Mirror statistics: attempted, delivered, dropped, candidate processed.
5. Response diff: match/mismatch theo category, route và version.
6. Runtime evidence: error, timeout, duration, CPU/memory/cold start.
7. Dependency evidence: DB/cache/queue saturation và tác động lên Stable.
8. Business evidence: invariant checks, duplicate/side-effect blocked count.
9. Sample/window report: request count, duration, route/region/cohort coverage.
10. Decision record: Pass/Warn/Hold/Fail/Unknown, owner, timestamp và next strategy.

### 15.1. Mẫu decision record

```yaml
shadowDecision:
  service: orders-api
  releaseId: rel-2026-11-30-08
  candidateDigest: sha256:<verified-digest>
  environment: production-shadow
  policy:
    mirrorPercent: 5
    routes: [order-read, order-preview]
    maxConcurrency: 20
  observation:
    durationMinutes: 15
    mirrorAttempted: 15000
    mirrorDelivered: 14980
    candidateProcessed: 14980
    telemetryFresh: true
  checks:
    readiness: PASS
    sideEffectIsolation: PASS
    criticalResponseDiff: PASS
    candidateErrors: PASS
    dependencyHeadroom: PASS
    dataHandling: PASS
  decision: PASS
  nextStage: CANARY
  recordedAt: "2026-11-30T08:30:00Z"
```

Đây là schema minh họa, không phải dữ liệu production. `mirrorAttempted`, `mirrorDelivered` và `candidateProcessed` phải lấy từ metric/log thực tế. Nếu có chênh lệch lớn giữa các số, cần giải thích trước khi đánh giá sample floor.

### 15.2. Mẫu kết luận

“Candidate digest X đã nhận 14.980/15.000 mirror request trên hai route trong 15 phút. Không phát hiện mismatch business-critical; side-effect adapter chặn toàn bộ payment/email publisher; DB headroom và Stable latency không thay đổi vượt ngưỡng. Route order-write chưa được mirror do policy read-only nên chưa có bằng chứng cho write path. Quyết định: Pass cho bước Canary read/preview; Hold đối với write path tới khi hoàn tất sandbox transaction và compatibility test.”

Kết luận cần nêu rõ route chưa được kiểm chứng. Không mở rộng phạm vi kết luận vượt quá input và behavior thực tế đã mirror.

## 16. Checklist trước khi chuyển sang phục vụ thật

### Kiến trúc và routing

- [ ] Response chính thức vẫn đến từ Stable.
- [ ] Candidate không nằm trong user-facing target pool.
- [ ] Mirror path non-blocking và có timeout độc lập.
- [ ] Mirror ratio/route/cohort được đo thực tế.
- [ ] Có bounded queue, drop policy, circuit breaker và kill switch.

### Side effect và data safety

- [ ] Candidate read-only hoặc dùng sandbox/isolated state.
- [ ] Payment/email/webhook/queue publisher đã được stub hoặc chặn.
- [ ] IAM/network policy không cho candidate ghi production ngoài ý muốn.
- [ ] Database/cache load có budget và metrics.
- [ ] PII/credential được redacted/minimized.
- [ ] Tenant isolation và retention được xác minh.

### Evidence và quality gate

- [ ] Candidate artifact/config có release identity rõ.
- [ ] Sample floor, observation duration và route coverage đạt.
- [ ] Mirror delivery/drop rate nằm trong ngưỡng.
- [ ] Response diff được normalize theo contract và phân loại.
- [ ] Critical business invariant không có mismatch.
- [ ] Candidate resource và shared dependency còn headroom.
- [ ] Telemetry fresh, có correlation và version mapping.
- [ ] Decision record có owner, timestamp và giới hạn evidence.

### Bước tiếp theo

- [ ] Shadow pass không bị hiểu nhầm là Canary/rollback pass.
- [ ] Canary/Blue-Green/Rolling/Recreate có test plan riêng.
- [ ] Write path/migration/side effect được kiểm thử trong môi trường phù hợp.
- [ ] Rollback/roll-forward và data compatibility được diễn tập.

## 17. Bài tập thực hành

### Bài tập 1 — Phân biệt Shadow và Canary

Gateway mirror 10% request tới v2. Client vẫn nhận response từ v1; v2 chỉ ghi metrics và không được phép ghi database. Hãy giải thích đây là shadow hay Canary, và nêu hai bằng chứng cần có để xác nhận.

**Gợi ý:** Đây là shadow traffic. Xác minh response client đến từ v1 và candidate side effect bị chặn/read-only; kiểm tra mirror delivered count và candidate trace.

### Bài tập 2 — Candidate gây side effect trùng

Candidate nhận bản sao request tạo đơn và gọi payment provider production. Dashboard response diff đều match nhưng phát hiện hai payment cho cùng order. Hãy xác định lỗi thiết kế và hành động khẩn cấp.

**Gợi ý:** Shadow response không ngăn side effect. Tắt mirror/candidate, ngăn thêm payment, đối soát provider/order và refund/repair theo quy trình nghiệp vụ. Thay payment adapter bằng sandbox/stub, IAM/network deny và kiểm thử mọi nhánh ghi.

### Bài tập 3 — Tính tải mirror

Một route có 800 request/giây. Mirror 4%; candidate có chi phí xử lý mỗi request gấp 2 lần Stable. Ước tính request rate candidate và tải tương đối. Nêu hai guardrail cần có.

**Gợi ý:** Candidate nhận khoảng 32 request/giây; tải tương đối xấp xỉ 64 request/giây theo chi phí Stable. Giới hạn concurrency, DB connection/query budget, timeout và kill switch.

### Bài tập 4 — Response mismatch do data drift

Stable đọc primary database, Candidate đọc read replica chậm 3 giây. Một số order status khác nhau trong response diff. Hãy xác định điều cần kiểm tra trước khi kết luận candidate sai.

**Gợi ý:** Kiểm tra replication lag, snapshot/time consistency và request timing. Gắn data freshness vào evidence; không normalize bỏ field status nếu đây là business-critical.

### Bài tập 5 — Shadow pass nhưng write path chưa được kiểm chứng

Candidate pass 20.000 mirror request cho API đọc và preview. API tạo đơn chưa được mirror vì side effect bị chặn. Có thể promote thẳng 100% không? Hãy nêu bước tiếp theo.

**Gợi ý:** Không. Evidence chỉ bao phủ read/preview. Cần contract test, sandbox transaction, idempotency, schema compatibility và business invariant cho write path; sau đó Canary có response thật ở exposure nhỏ và rollback plan.

## Ghi nhớ

- Shadow traffic gửi bản sao request/event tới candidate; Stable vẫn trả response chính thức cho client.
- Candidate response không ảnh hưởng người dùng nhưng candidate vẫn có thể tạo side effect và tiêu thụ tài nguyên.
- Shadow khác Canary: Canary candidate phục vụ response thật cho một phần traffic; shadow chỉ quan sát bản sao.
- Không để shadow consumer cạnh tranh message với production consumer khi mục tiêu là fan-out bản sao.
- Dùng read-only identity, sandbox/stub, isolated state, network policy và audit để ngăn side effect.
- Bảo vệ PII/credential bằng data minimization, redaction, access control và retention.
- Mirror percentage phải đi cùng concurrency, dependency budget, drop metrics và kill switch.
- So sánh response theo semantic contract; không bỏ qua mismatch business-critical để tăng match rate.
- Shadow pass chỉ chứng minh phạm vi request đã mirror; không chứng minh write path, user experience, 100% capacity hoặc rollback.
- Lưu evidence bundle và chuyển sang Canary/Blue-Green/Rolling/Recreate chỉ khi các gate tiếp theo có kế hoạch riêng.
