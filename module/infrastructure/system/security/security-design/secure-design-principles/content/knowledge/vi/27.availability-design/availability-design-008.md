# Graceful degradation

## 1. Graceful degradation là gì và vì sao liên quan đến thiết kế an toàn?

**Graceful degradation** (*suy giảm chức năng có kiểm soát*) là khả năng một hệ thống tiếp tục cung cấp **một tập chức năng thu hẹp nhưng xác định rõ** khi tài nguyên, thành phần phụ thuộc hoặc năng lực xử lý bị giảm. Thay vì để mọi request cùng lỗi, treo vô thời hạn hoặc lan truyền sự cố, kiến trúc chủ động chuyển sang chế độ hoạt động được phép, thông báo trung thực về giới hạn và phục hồi khi điều kiện cho phép.

Giả sử nền tảng học tập gồm Course API, Grade API, Recommendation Service, Search, Identity Provider (IdP), Policy Decision Point (PDP), database và message broker:

- Khi **gợi ý khóa học** gặp sự cố, danh sách khóa học người dùng đã mua vẫn có thể hiển thị, bỏ phần đề xuất cá nhân hóa.
- Khi **dịch vụ tìm kiếm** lỗi, ứng dụng có thể hiển thị lịch sử học và danh mục đã được cache an toàn thay vì để trang chủ trắng.
- Khi **đường ghi điểm** chưa an toàn, API có thể chuyển sang chế độ **chỉ đọc** đối với những dữ liệu có bản sao được phép phục vụ.
- Khi **PDP không trả quyết định** cho việc sửa điểm, không được coi đó là quyền ALLOW. Từ chối hoặc hoãn thao tác nhạy cảm mới là suy giảm an toàn.
- Khi **broker nghẽn**, có thể giảm cập nhật thống kê phụ, nhưng không âm thầm báo “đã cấp chứng chỉ” khi chưa ghi bền vững trạng thái.

Điểm cốt lõi là **khả dụng không đồng nghĩa phải làm được mọi việc bằng mọi giá**. Một hành vi vừa đúng với security invariant vừa duy trì được dịch vụ thiết yếu mới là degradation có kiểm soát.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt graceful degradation với **resilience, failover, fail-open, fail-closed, fallback và brownout**.
2. Phân loại đường xử lý thành **critical**, **optional**, **read-only**, **deferred** và **unavailable** theo rủi ro.
3. Vẽ dependency graph, xác định trust boundaries và lựa chọn degradation mode **cho từng capability**, không chỉ cho toàn hệ thống.
4. Thiết kế timeouts, deadlines, circuit breakers, bulkheads, rate limits, load shedding và retry budgets phối hợp được.
5. Chọn fallback cache/snapshot có giới hạn thời gian, provenance, scope và quyền; không dùng dữ liệu stale để cấp quyền trái phép.
6. Bảo vệ integrity khi chuyển sang queue, read-only mode hoặc xử lý bất đồng bộ.
7. Kiểm thử outage, overload, partial recovery, retries, multi-tenant isolation và side effects.
8. Định nghĩa metrics, SLO, runbook và điều kiện phục hồi đo được.

Bài thuộc chương **Availability design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, nơi các nguyên tắc **secure defaults, least privilege, defense in depth, fail securely**, ranh giới tin cậy và giảm bề mặt tấn công phải được áp dụng ngay từ thiết kế kiến trúc.

## 2. Suy giảm có kiểm soát khác các khái niệm gần kề

| Khái niệm | Trọng tâm | Ví dụ | Điều cần tránh |
| --- | --- | --- | --- |
| **Graceful degradation** | Duy trì subset chức năng an toàn với chất lượng giảm đã biết | Ẩn recommendations khi recommender lỗi | Âm thầm thay luật phân quyền. |
| **Fault tolerance** | Chịu lỗi mà chức năng vẫn đúng, có thể gần như không đổi | Replica còn khỏe tiếp nhận request | Replica không đồng bộ nhưng được coi authoritative. |
| **Failover** | Chuyển sang đường/instance thay thế | DB primary → standby được thăng cấp | Hai primary cùng ghi hoặc bỏ kiểm quyền. |
| **Fallback** | Kế hoạch hành vi thay khi đường chính thất bại | Dùng catalog snapshot công khai | Fallback không có scope, TTL hoặc provenance. |
| **Brownout** | Chủ động bỏ tải/chức năng ít quan trọng khi quá tải | Tắt preview video, giảm analytics | Bỏ authentication vì “không cần cho UX”. |
| **Load shedding** | Từ chối bớt công việc để bảo vệ capacity | Trả 429/503 cho tác vụ không thiết yếu | Retry storm làm nghẽn nặng hơn. |
| **Fail securely** | Khi thiếu điều kiện an toàn, không thực thi trái quyền | PDP timeout → không cập nhật điểm | `allow_on_error=true`. |
| **Disaster recovery** | Khôi phục sau mất mát/sự cố lớn | Khôi phục DB từ backup đã kiểm | Coi restore thành công khi dữ liệu chưa nhất quán. |

### 2.1. Graceful degradation không có nghĩa “fallback luôn thành công”

Một endpoint nhạy cảm có thể suy giảm từ **đọc/ghi** sang **chỉ đọc**, hoặc từ “đọc dữ liệu riêng” sang “không phục vụ dữ liệu riêng” khi không thể xác minh quyền. **Từ chối có kiểm soát một capability** có thể là kết quả đúng, miễn là những capability khác vẫn phục vụ được và người dùng không bị lừa rằng thao tác đã hoàn tất.

### 2.2. Không nhầm availability và integrity

Một hệ thống trả `200 OK` nhưng đã bỏ qua điều kiện “điểm phải được reviewer duyệt” có thể trông khả dụng hơn trên dashboard, nhưng đã phá **integrity và authorization**. SLO của availability không nên thưởng cho việc báo thành công giả.

### 2.3. Không nhầm cache với nguồn có thẩm quyền

Dữ liệu cached được cho phép để hiển thị lịch học có thể không đủ mới để xác định user hiện còn là giảng viên lớp đó. **Khả năng hiển thị nội dung cũ** và **quyền làm hành động mới** là hai quyết định khác nhau.

## 3. Định nghĩa “minimum viable secure service”

Trước khi thiết kế fallback, đội kỹ thuật cần trả lời: khi suy giảm, **những gì vẫn phải đúng**?

Ví dụ một nền tảng học tập có các capability:

| Capability | Mục đích | Hành vi degraded hợp lệ theo ví dụ | Không được phép |
| --- | --- | --- | --- |
| Xem catalog công khai | Khám phá khóa học | Hiển thị bản snapshot đã kiểm, ghi nhãn cập nhật chậm | Render thông tin riêng tư từ cache chung. |
| Xem khóa đã đăng ký | Học tập cá nhân | Đọc replica đã cấp quyền nếu policy freshness cho phép | Bỏ xác thực, trộn tenant. |
| Xem bài giảng đã cấp quyền | Dùng nội dung | Phục vụ bản cache có scope và entitlement còn được chấp nhận | Phát signed URL không cần entitlement. |
| Recommendations | Tăng tương tác | Ẩn module / mẫu mặc định không nhạy cảm | Block mọi trang khi recommender lỗi. |
| Ghi tiến độ | Ghi nhận hoạt động | Queue bền vững, trả `202 Pending` nếu bảo đảm được | Trả “đã lưu” khi hàng đợi chỉ nằm RAM. |
| Chấm/sửa điểm | Thay đổi dữ liệu nhạy cảm | Read-only hoặc lỗi an toàn có hướng dẫn retry | Bỏ policy/approval hoặc viết từ snapshot stale. |
| Cấp chứng chỉ | Hành động đặc quyền | Đưa job đã phê duyệt vào trạng thái pending; ngừng ký khi KMS lỗi | Ký bằng key dự phòng không được cấp. |
| Audit của giao dịch bắt buộc | Giải trình/tuân thủ | Không commit nếu không đáp ứng durability contract | Tuyên bố audit thành công khi chưa ghi. |

Bảng trên là **policy minh họa**, không phải tuyên bố mọi hệ thống phải fallback như vậy. Sản phẩm thực tế cần quy định dữ liệu nào bắt buộc phải mới, cần audit đồng bộ hay có thể dựa vào outbox bền vững.

### 3.1. Security invariants không được suy giảm

> **AV-INV-01 – Quyền:** Không subject nào có thể thực hiện action/resource ngoài authorization hiện có, kể cả IdP/PDP lỗi.

> **AV-INV-02 – Tenant:** Không fallback/cache/queue nào làm dữ liệu tenant A được phục vụ cho B.

> **AV-INV-03 – Tính đúng của trạng thái:** Không báo committed khi effect mới pending/unknown; không ký/công bố theo approval stale.

> **AV-INV-04 – Key và identity:** Không tắt TLS/mTLS verification, không dùng key khác purpose hoặc service account quyền cao làm fallback.

> **AV-INV-05 – Giới hạn tài nguyên:** Không cho retries, queues hay telemetry tăng tải vô hạn khiến hệ thống và các tenants khác cùng ngừng hoạt động.

> **AV-INV-06 – Phục hồi:** Khi dependency trở lại, công việc được đối soát/idempotent và state transitions an toàn, không “phát lại tất cả” gây side effect trùng.

## 4. Threat model: sự cố tự nhiên và sự cố bị đối thủ khai thác

Graceful degradation không chỉ phục vụ sự cố hardware. Đối thủ có thể **chủ động gây quá tải** hoặc khai thác chế độ khẩn cấp được thiết kế lỏng lẻo.

| Tình huống | Điểm yếu có thể bị khai thác | Security objective |
| --- | --- | --- |
| Flood API, làm service upstream nghẽn | Fallback tắt rate limit hoặc AuthN | Chặn abuse mà không cấp quyền mới. |
| PDP/IdP timeout có chọn lọc | `default_allow` cho “internal traffic” | Fail securely với protected actions. |
| Cache bị stale sau revoke role | Đọc/ghi ngoài quyền còn hiệu lực | Bounded freshness/revocation semantics. |
| Broker backlog | Worker nhận job quá hạn, replay trùng | Job scope/expiry/idempotency. |
| DB replica lag | Ứng dụng đọc dữ liệu chưa được authorize/current | Replica qualification, stale-data policy. |
| Circuit breaker bị mở lâu | Người dùng phải đi qua hidden admin endpoint | Fallback chỉ dùng đường được review. |
| Tenant A tạo load rất lớn | Tenant B hết pool/queue quota | Bulkheads và fairness/quotas. |
| Feature flag bị lạm dụng | Tắt security checks hoặc thay route vào privileged service | Flags chỉ điều khiển **capabilities**, không tắt invariants. |
| DDoS vào metrics/logging | Ghi log vô hạn tiêu thụ disk, block request | Rate/capacity bounds, redaction, audit durability. |
| Recovery/thundering herd | Hàng nghìn clients reconnect/retry đồng thời | Jitter, admission control, progressive recovery. |

### 4.1. Phân loại failure domains

- **Process/node:** crash, CPU/memory exhausted, hung thread.
- **Dependency:** database, IdP, PDP, broker, cache, KMS, object storage, CDN.
- **Network:** packet loss, slow DNS, zone isolation, broken TLS, uneven latency.
- **Control plane:** config server, secret/key registry, service discovery, flag service.
- **Data:** corruption, inconsistent replica, stale entitlement, failed migration.
- **Human:** sai cấu hình fallback, deploy lỗi, runbook dùng quyền admin quá rộng.

### 4.2. Ghi giả định thiết kế

Ví dụ: “Đọc catalog snapshot chỉ chứa dữ liệu public; thời gian stale tối đa 15 phút. Không có nguồn đáng tin → trả thông báo tạm unavailable. Grade writes không được phép khi policy hoặc authoritative DB state không xác minh được.”

**Thời gian 15 phút chỉ là giả định minh họa**. Mỗi hệ thống phải chọn freshness dựa trên dữ liệu/rủi ro/kinh nghiệm vận hành, không sao chép máy móc.

## 5. Vẽ dependency graph và tách capability theo mức quan trọng

Một trang giao diện có thể đồng thời gọi hơn mười backend. Nếu tất cả phải thành công thì toàn trang mới render, một widget tùy chọn có thể tạo single point of failure.

```mermaid
flowchart TD
    CLIENT["Learner / browser"]
    GW["API Gateway / identity boundary"]
    CORE["Course API / core content"]
    AUTH["Identity + policy"]
    DB[("Primary / replica DB")]
    CACHE[("Scoped content cache")]
    REC["Recommendation / optional"]
    SEARCH["Search / optional"]
    MET["Analytics / optional"]
    GRADE["Grade write / critical integrity"]
    Q[("Durable outbox / broker")]

    CLIENT --> GW
    GW --> AUTH
    GW --> CORE
    CORE --> DB
    CORE --> CACHE
    GW -.->|"optional budget"| REC
    GW -.->|"optional budget"| SEARCH
    GW -.->|"best-effort"| MET
    GW --> GRADE
    GRADE --> AUTH
    GRADE --> DB
    GRADE --> Q
```

### 5.1. Chỉ rõ “hard” và “soft” dependencies

- **Hard dependency:** thiếu nó thì capability không còn bảo đảm invariant. Ví dụ Grade publish cần policy ALLOW có hiệu lực và authoritative state/revision.
- **Soft dependency:** thiếu có thể bỏ qua hoặc dùng fallback đã review. Ví dụ recommendations trên trang học viên.
- **Conditional dependency:** phụ thuộc loại dữ liệu/hành động. Read-only public catalog có thể dùng snapshot; edit enrollment không được phép dựa vào catalog snapshot.

### 5.2. DFD phải ghi trust boundary

Tại gateway, IdP, policy, DB, cache, broker, worker và KMS hãy đánh dấu ai xác thực danh tính, ai có thể sửa event, nơi lưu dữ liệu riêng, nơi kiểm tenant và **nơi tạo side effect**. Một đường fallback từ browser trực tiếp tới object storage có thể đi vòng authorization dù đường chính được bảo vệ tốt.

### 5.3. Câu hỏi review ở mỗi cạnh

1. Nếu dependency timeout, caller có deadline hay chờ vô hạn?
2. Nếu đã có phản hồi một phần, có phải rollback không?
3. Fallback có **nguồn identity, data scope và expiry** đáng tin không?
4. Có đường ghi mới nào không được kiểm policy?
5. Ai trả về trạng thái `success`, `pending`, `partial`, `unavailable`?
6. Nếu failover sang region khác, tenant boundary và key access có còn đúng?

## 6. Trạng thái degradation phải được định nghĩa rõ

Một cách biểu đạt hữu ích là state machine theo **capability**, không nhất thiết một trạng thái toàn hệ thống.

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED_OPTIONAL: optional dependency unhealthy
    NORMAL --> READ_ONLY: write path cannot guarantee invariants
    NORMAL --> UNAVAILABLE: required identity/data authority unavailable
    DEGRADED_OPTIONAL --> NORMAL: validated recovery
    DEGRADED_OPTIONAL --> READ_ONLY: critical write path impaired
    READ_ONLY --> UNAVAILABLE: safe read authority lost
    READ_ONLY --> NORMAL: guarded recovery
    UNAVAILABLE --> READ_ONLY: safe read capability restored
    UNAVAILABLE --> NORMAL: full validation and rollout
```

Các trạng thái có thể áp cho từng tính năng:

| State | Điều vẫn đúng | Hành vi người dùng |
| --- | --- | --- |
| `NORMAL` | Full security/auth/data constraints | Đọc/ghi hợp lệ hoạt động. |
| `DEGRADED_OPTIONAL` | Invariants như bình thường | Ẩn personalization, search fallback, thông báo hạn chế. |
| `READ_ONLY` | Chỉ trả **dữ liệu được phép, đủ mới** | Cho đọc; chặn/hoãn mutation. |
| `DEFERRED_WRITE` | Durable queue + authority/idempotency contract | Trả `202 Pending`, không báo committed. |
| `UNAVAILABLE` | Không thể chứng minh an toàn cho capability này | Trả lỗi rõ và chỉ dẫn hành động tiếp theo. |

Không phải mọi tính năng có tất cả states. Ví dụ, key issuance có thể **UNAVAILABLE** khi KMS hết khả dụng chứ không có chế độ “ký tạm bằng khóa bất kỳ”.

### 6.1. Điều kiện chuyển trạng thái

Đặt thresholds cho latency, error ratio, queue lag, replica freshness, breaker status, CPU, saturation và policy availability. Dùng **hysteresis** (điều kiện vào/ra khác nhau) hoặc thời gian xác nhận để tránh mode flapping. Đừng tự suy “hệ thống khỏe” chỉ vì một healthcheck 200.

### 6.2. Thứ tự ưu tiên an toàn

Nếu có tranh chấp giữa một điều kiện khôi phục UX và điều kiện xác thực quyền chưa đủ, **security invariant thắng**. Việc phục hồi optional UI không được mở write path khi transaction guard còn lỗi.

## 7. Fail securely là ranh giới không thể vượt

Một số dependency là **nguồn bằng chứng quyền hoặc tính toàn vẹn**. Khi chúng không khả dụng, fallback được phép có thể chỉ là **không thực thi hành động đó**.

| Dependency lỗi | Capability | Degradation an toàn | Fallback nguy hiểm |
| --- | --- | --- | --- |
| IdP hoặc token verifier chưa có key trusted | Protected API | Từ chối/hoãn auth request chưa thể xác minh | Tin `X-User-ID` do client khai. |
| PDP/relationship store | Sửa điểm/cấp role | Không có ALLOW mới → từ chối hoặc pending theo contract | `allow_on_error` cho internal. |
| KMS Sign | Cấp chứng chỉ | Pending/không phát hành; reconcile nếu outcome mơ hồ | Dùng key khác hoặc self-sign. |
| Authoritative Grade DB | Ghi điểm | Read-only nếu safe reads tồn tại | Ghi vào cache không bền vững rồi báo commit. |
| Audit/outbox bắt buộc | Giao dịch có durability requirement | Không commit hoặc dùng atomic outbox đã được bảo đảm | Bỏ audit rồi báo success. |
| Rate limiter | Endpoint công khai dễ bị lạm dụng | Local bounded limit, shed load hoặc deny theo policy | Mở unlimited requests vì Redis lỗi. |
| Content cache | Dữ liệu riêng đã mua | Dùng authorized source khác hoặc unavailable | Phục vụ cache chung cross-tenant. |
| mTLS trust/secret registry | Service-to-service đặc quyền | Từ chối unverified peer | Disable certificate verification. |

### 7.1. Cho phép cached ALLOW khi nào?

Có kiến trúc chấp nhận **quyết định ALLOW đã được xác minh và còn hạn** trong một outage ngắn, nhưng điều đó chỉ an toàn khi cache key gắn đầy đủ subject, action, resource, tenant, context, policy version/expiry và **revocation requirement**. Đây là **explicit policy**, không phải “nếu PDP lỗi thì ALLOW”.

Nếu hành động có rủi ro cao hoặc cần thu hồi quyền tức thời, kể cả ALLOW cache ngắn có thể không chấp nhận được. Cần chọn theo risk assessment.

### 7.2. Cả kiểm soát security cũng cần availability

Thiết kế IdP/PDP/KMS/trust registry có redundancy, bounded latency, capacity, circuit breakers và runbook để tránh false choice “hoặc mở quyền, hoặc downtime”. **Fail securely không đồng nghĩa bỏ thiết kế khả dụng cho security dependencies**.

## 8. End-to-end deadlines và timeout budgets

Một request có nhiều hop cần **ngân sách thời gian tổng**, không để mỗi service tự chờ tới vài chục giây làm nhân độ trễ.

Giả sử SLA minh họa cho một màn hình là 1200 ms. Có thể phân bổ:

| Thành phần | Budget minh họa | Vai trò |
| --- | --- | --- |
| Gateway + AuthN | 100 ms | Verified identity. |
| Core Course API | 400 ms | Nội dung thiết yếu. |
| Policy/entitlement checks | 200 ms | Quyền; không bỏ qua khi timeout. |
| Optional recommendations | 150 ms | Cắt bỏ khi quá hạn. |
| Serialization/network overhead | 150 ms | Trả kết quả. |
| Headroom | 200 ms | Biến động và fallback. |

**Các con số chỉ minh họa**, chưa tính các cuộc gọi song song; tổng thực tế phải theo critical path và được đo bằng tracing. Không máy móc cộng mọi budget trong hệ thống có concurrency.

### 8.1. Deadline propagation

```python
# Pseudocode: không tự làm middleware production từ ví dụ.
def handle_dashboard(request, deadline):
    principal = verify_identity(request, deadline=deadline)

    courses = load_authorized_courses(
        principal,
        deadline=deadline.child(max_ms=500)
    )

    recommendations = optional_call(
        lambda: fetch_recommendations(principal),
        deadline=deadline.child(max_ms=150),
        fallback=[]
    )

    return compose_view(
        courses=courses,
        recommendations=recommendations,
        personalization_available=bool(recommendations)
    )
```

**Điều kiện:** nếu `load_authorized_courses` không kiểm được quyền hoặc hết hạn, không hiển thị private courses. `optional_call` chỉ dùng cho dữ liệu optional đã được review. Không áp một helper generic `catch Exception → []` cho authorization.

### 8.2. Cancellation và nguồn lực

Khi caller hết deadline, downstream calls cần được hủy khi có thể; tiếp tục làm việc đắt đỏ cho request đã bỏ đi có thể làm outage nặng hơn. Tuy nhiên, **cancellation không tự rollback một side effect đã commit**; mutation cần idempotency và trạng thái rõ.

### 8.3. Timeouts không phải bằng chứng service chết

Timeout có thể xảy ra **sau khi phía server đã commit**. Đừng retry mutation không idempotent một cách mù quáng. Client cần idempotency key và cách query outcome khi chưa biết kết quả.

## 9. Retry budgets: khi nào retry giúp, khi nào gây retry storm?

Retry hợp lý khi lỗi **tạm thời**, operation có tính idempotent hoặc có idempotency contract, và tổng budget còn đủ. Retry vô điều kiện khiến số request khuếch đại: mỗi tầng retry 3 lần qua 4 tầng có thể tạo tới **81** lần gọi ở đường xấu nhất.

### 9.1. Quy tắc retry có kiểm soát

- Retry tại **một tầng có chủ đích**, tránh mỗi gateway/service/SDK cùng retry quá nhiều.
- Có **overall deadline**, max attempts và retry token budget.
- Dùng **exponential backoff kèm jitter** để tránh đồng loạt retry.
- Chỉ retry lỗi có thể phục hồi theo protocol; không retry `401`, `403` hoặc lỗi validation không sửa được.
- Với mutation, dùng **idempotency key có scope** và kiểm outcome sau lỗi mơ hồ.
- Tôn trọng `Retry-After` khi có theo contract, đồng thời giới hạn tài nguyên phía client.
- Khi dependency quá tải, **giảm tải**, không tăng lượng request để “cứu availability”.

### 9.2. Ví dụ pseudocode

```python
def call_with_budget(op, deadline, retry_policy):
    for attempt in range(retry_policy.max_attempts):
        if deadline.remaining_ms() <= retry_policy.min_remaining_ms:
            raise Unavailable()

        try:
            return op(deadline=deadline)
        except TransientFailure as err:
            if not retry_policy.retry_budget_available():
                raise Unavailable() from err
            if attempt + 1 == retry_policy.max_attempts:
                raise Unavailable() from err
            sleep_jittered_backoff(attempt, deadline)

    raise Unavailable()
```

Đây là pseudocode; `sleep_jittered_backoff` phải **không vượt deadline** và retry policy phải phân biệt lỗi tạm thời với quyết định `DENY` của policy. Với async workers, retry có thêm DLQ, expiry và replay/authority checks.

### 9.3. Idempotency không mặc định

`GET` theo HTTP kỳ vọng không gây side effect nghiệp vụ; nhưng một implementation có thể vi phạm. `POST` có thể trở nên an toàn khi retry nếu API thiết kế idempotency key + dedupe atomic. Cần **test thực tế**, không đoán từ method.

## 10. Circuit breaker: cắt chuỗi lỗi, không cắt security invariant

**Circuit breaker** giám sát lỗi/latency của downstream và tạm ngừng gọi một dependency đang không khỏe để bảo vệ threads, sockets và latency budget.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold exceeded
    OPEN --> HALF_OPEN: cooldown / probe budget
    HALF_OPEN --> CLOSED: stable probe success
    HALF_OPEN --> OPEN: probe failure
```

- **CLOSED:** cho request qua bình thường.
- **OPEN:** trả fallback/error nhanh, **không** gọi dependency dồn dập.
- **HALF_OPEN:** cho một lượng probes giới hạn để xác nhận phục hồi.

### 10.1. Breaker phải có scope phù hợp

Breaker cho optional Recommendation Service có thể dẫn tới `recommendations=[]`. Breaker cho PDP không được dẫn tới `ALLOW` trên mutation; phải chuyển protected action sang unavailable hoặc dùng cached decision đáp ứng policy.

### 10.2. Không dùng breaker global quá rộng

Một tenant/endpoint xấu có thể làm breaker của toàn hệ thống mở, làm các tenants khác mất tính năng. Xem xét scope theo **dependency, operation, region, tenant hoặc traffic class**, cân bằng nguy cơ cardinality và chi phí quản lý.

### 10.3. Hysteresis và probes

Ngưỡng mở/đóng cần tránh lắc liên tục; probes phải có budget để không tạo thundering herd. Khi breaker vừa đóng, tăng traffic từ từ thay vì xả toàn bộ backlog.

### 10.4. Không dùng breaker thay deadline

Breaker quyết định có gọi hay không; timeout/deadline quyết định **mỗi lần gọi được chờ bao lâu**. Cả hai cần phối hợp, cùng với retry budget và concurrency limits.

## 11. Bulkheads: cô lập tài nguyên để lỗi không lan khắp hệ thống

**Bulkhead isolation** chia các pool/quota/queues để một workload quá tải không chiếm mọi tài nguyên.

Ví dụ:

- Pool cho **Grade write** tách khỏi **Recommendations**.
- Worker queues cho **Certificate Issuance** khác **Email notifications**.
- Rate/concurrency quota theo **tenant** để tenant A không làm tenant B mất khả năng học.
- DB connection pool của report queries dài tách khỏi queries ngắn nhạy cảm.
- Memory và CPU limits cho background export/analytics.

### 11.1. Ví dụ capacity budget

Giả sử app có giới hạn 100 concurrent operations (chỉ minh họa):

| Traffic class | Reserved / max budget mẫu | Suy giảm khi quá tải |
| --- | --- | --- |
| Authentication / core reads | 35 | Shed optional features trước; giữ kiểm quyền. |
| Grade mutations | 20 | Admission control, phản hồi rõ. |
| Progress sync | 15 | Queue bền vững có giới hạn nếu policy cho. |
| Reports | 15 | Chậm/hoãn job, không dùng hết pool. |
| Recommendations / analytics | 15 | Giảm/tắt khi saturation tăng. |

Các quota không nhất thiết phải cộng cứng thành 100 trong implementation; có thể cần capacity borrowing với hard caps. Mục tiêu là **ngăn starvation**, không tối ưu số giả định.

### 11.2. Cô lập theo tenant và lớp dữ liệu

Shared cache, pool hoặc queue có thể gây cross-tenant leakage nếu fallback bỏ tenant context. **Isolation về capacity và isolation về quyền** là hai lớp khác nhau: cùng tách pool vẫn phải bảo vệ object/tenant authorization.

## 12. Backpressure, rate limiting và load shedding

Một API bị overload cần **nói “chưa nhận việc”** thay vì âm thầm tích lũy queue vô hạn và chết vì memory. Backpressure truyền tín hiệu nguồn tải phải giảm tốc hoặc đợi; load shedding từ chối phần tải vượt capacity.

### 12.1. Các lựa chọn

| Tình huống | Hành vi khả dĩ | Bảo đảm phải giữ |
| --- | --- | --- |
| Quá nhiều request công khai | 429 + retry guidance | Không bỏ AuthN/abuse controls trên route khác. |
| Service có lỗi overload | 503 + bounded Retry-After theo contract | Không báo success giả. |
| Recommendation CPU tăng | Brownout/tắt personalization | Core học tập không bị block. |
| Broker backlog lớn | Tạm ngừng producers / delay jobs / bounded queue | Không mất job đã ack bền vững. |
| Export worker bão hòa | Admission per tenant + concurrency cap | Không chuyển sang superuser executor. |
| Tracing/logging bùng nổ | Bounded labels/sampling logs phù hợp | Audit bắt buộc vẫn đáp ứng durability policy. |

### 12.2. Queue hữu hạn là một phần security design

Một queue không có giới hạn có thể biến outage ngắn thành cạn disk, memory hoặc hàng giờ công việc hết hạn. Đặt **max queue length/bytes, age, tenant quotas, priority classes và rejection semantics**. Khi đạt giới hạn, không tiếp tục nhận `202 Pending` nếu không còn khả năng cam kết lưu.

### 12.3. Fairness cần đo

Khi lớp traffic bị cắt, kiểm xem tenant lớn, public users hoặc admin có làm các nhóm khác đói tài nguyên. Một chính sách ưu tiên quan trọng có thể hợp lệ, nhưng cần **mức độ ưu tiên được phê duyệt** thay vì “ai gửi nhiều thì lấy hết”.

## 13. Cache và stale-while-revalidate: an toàn có điều kiện

Cache có thể là thành phần quan trọng của graceful degradation, nhưng phải phân biệt **nội dung public**, **nội dung có quyền xem** và **dữ liệu làm căn cứ cấp quyền/ghi**.

### 13.1. Khung quyết định

| Nội dung | Có thể stale trong outage? | Điều kiện |
| --- | --- | --- |
| Catalog công khai | Có thể | Snapshot đã kiểm, TTL/max-stale, source và nhãn hiển thị. |
| Hình ảnh bài giảng công khai | Có thể | Content-integrity và cache policy. |
| Bài giảng trả phí / riêng tư | Có điều kiện rất chặt | Entitlement/tenant scope và revocation phù hợp; không phát public cache. |
| Điểm cá nhân | Thường rất hạn chế | Freshness, privacy và user authorization có thể chứng minh. |
| Quan hệ teacher-of-class | Không tự xem stale là current permission | Policy freshness/revocation quy định rõ. |
| KMS key status hoặc approval | Không được coi bản cũ là authority mặc định | Trust/security policy và scope hiện hành. |

### 13.2. Stale dữ liệu khác stale quyền

`lesson-title` cũ 2 phút có thể chỉ làm UX chưa cập nhật. `teacher_is_authorized=true` cũ 2 phút có thể cho user vừa bị thu hồi quyền sửa điểm. Cần **hai TTL/kiểm soát riêng**, không sao chép max-stale của nội dung sang AuthZ decisions.

### 13.3. Cache key và cách ly tenant

Ví dụ cache dữ liệu riêng cần key/partition đủ để phân biệt **subject, tenant, resource, permission/visibility class và revision**, cùng policy on invalidation. `GET /grade/42` cached theo path đơn lẻ có thể trả dữ liệu user A cho B. Với dữ liệu đặc biệt nhạy cảm, dùng `Cache-Control: no-store` và không dùng shared caches là lựa chọn an toàn hơn.

### 13.4. Trả dữ liệu stale phải minh bạch

Có thể đưa `data_as_of`, trạng thái “dữ liệu có thể chậm”, hoặc sử dụng giao diện read-only rõ ràng. **Không gắn `fresh=true` hoặc báo “đã đồng bộ” khi nguồn chưa được xác minh**.

### 13.5. Cache invalidation khi phục hồi

Khi primary trở lại, một stale replica/cache có thể phục vụ dữ liệu sai phiên bản. Thiết kế revalidation, version/watermark, cache warming có kiểm soát và cơ chế không ghi đè dữ liệu mới bằng snapshot cũ.

## 14. Read-only mode: giảm khả năng ghi, giữ điều kiện đọc

Khi write path hoặc audit durability không bảo đảm, chuyển sang **read-only** có thể giúp người dùng vẫn xem những nội dung được phép. Nhưng read-only không được coi là bỏ qua authentication vì “không có side effect”.

### 14.1. Những điều kiện phải kiểm

- Người gọi vẫn được xác thực (hoặc anonymous nếu resource thực sự public).
- Data source là trusted read replica/snapshot với phạm vi tenant và quyền phù hợp.
- Dữ liệu có **freshness/staleness bound**, phù hợp sensitivity.
- Không có API `GET` ngầm thay state.
- Response ghi rõ unavailable/degraded nếu yêu cầu cần dữ liệu mới hơn.
- Không công bố signed download URL nếu entitlement không xác minh được.
- Audit/logging theo chính sách dù hoạt động ở read-only.

### 14.2. Ví dụ phân tách capability

```python
# Pseudocode: authorization bắt buộc cho dữ liệu riêng.
def get_private_grade(actor, grade_id, health):
    resource = verified_scoped_read_model.load(grade_id, actor.tenant)
    if resource is None:
        raise NotFound()

    if not policy.has_valid_allow(actor, "grade:read", resource):
        raise Forbidden()

    if health.primary_unavailable and not freshness_ok(resource):
        raise Unavailable("Grade data not currently safe to serve")

    return public_grade_view_for_actor(actor, resource)

def update_grade(actor, command, health):
    if not health.authoritative_write_path_safe:
        raise Unavailable("Grade edits temporarily disabled")
    return authorize_and_commit_grade_update(actor, command)
```

**Giới hạn:** `policy.has_valid_allow` ở ví dụ phải có nguồn entitlement hợp lệ và freshness phù hợp. Một read-model có thể cũng chứa dữ liệu riêng; không cho đọc khi không thể xác minh quyền.

### 14.3. Chuyển read-only không phải ngừng tất cả writes toàn hệ thống

Có thể chỉ khóa write paths của Grade Service trong khi Course Progress vẫn ghi bằng đường durable khác. **Granularity theo capability** giúp duy trì minimum viable secure service.

## 15. Deferred writes và queue: `202 Pending` không bằng `COMMITTED`

Khi downstream ghi tạm mất khả năng phục vụ, hệ thống có thể nhận yêu cầu vào một queue/outbox bền vững **nếu** có thể cam kết lưu an toàn, bounded backlog, idempotency và authority.

### 15.1. Các trạng thái nên phân biệt

```text
REJECTED:   hệ thống chưa nhận trách nhiệm xử lý
ACCEPTED:   command đã được lưu bền vững theo contract
PENDING:    đang đợi xử lý / không có outcome cuối
COMMITTED:  effect đã được cam kết
FAILED:     xử lý không thành công và đã kết thúc
UNKNOWN:    kết quả của side effect ngoại vi cần đối soát
```

Không trả `200 Updated` hoặc gửi email “đã hoàn tất” khi hệ thống mới ghi một message vào RAM chưa bền vững.

### 15.2. Pseudocode nhận job có quyền

```python
def request_export(actor, resource, db, outbox):
    decision = policy.evaluate(actor, "reports:request", resource)
    if decision != "ALLOW":
        raise Forbidden()

    job = build_scoped_job(
        actor=actor,
        tenant=resource.tenant_id,
        resource_ref=resource.id,
        action="reports:export",
        expiry=bounded_job_expiry(),
        idempotency_key=validated_request_key(),
    )

    with db.transaction() as tx:
        tx.insert_unique_job(job)
        tx.insert_outbox_event(job.id, event_type="ExportRequested")

    return Accepted(job_id=job.id, state="PENDING")
```

Transaction nội bộ chỉ có nghĩa khi **job và outbox nằm trong cùng durable transaction**. Không thể dùng mẫu trên để nói Kafka publish và DB commit luôn atomic; phải có relay/outbox/reconciliation tương ứng.

### 15.3. Khi worker xử lý

Worker xác thực workload, tải authoritative job, kiểm scope/tenant/revision/expiry/cancel theo policy và thực thi bằng role tối thiểu. Hàng đợi có `approved=true` trong header không tự là bằng chứng quyền. Replay/duplicate phải không tạo effect vượt idempotency contract.

### 15.4. Khi queue cũng lỗi

Nếu không thể **durably enqueue**, hệ thống phải trả `503`/lỗi hoặc đặt trạng thái **không nhận việc**, không giả `ACCEPTED`. Nếu đã nhận job và broker lỗi khi relay, outbox giữ công việc để retry trong bounded policy.

## 16. Fallback design phải có hợp đồng chứ không phải `catch-all`

Một fallback đáng tin phải nêu:

- **Trigger:** timeout, breaker open, overload, replica lag, deploy flag hay health probe.
- **Scope:** capability/action/tenant/resource/region nào bị ảnh hưởng.
- **Source:** dữ liệu fallback từ đâu, ai được sửa, trust và freshness ra sao.
- **Allowed effect:** chỉ đọc, trả mẫu public, queue, hoặc deny.
- **Lifetime:** max-stale, TTL, expiry, circuit cooldown và recovery condition.
- **Security invariants:** AuthN/AuthZ, tenant, audit, data integrity, TLS và IAM không được bỏ.
- **User outcome:** response code/status, `data_as_of`, `pending`, warning UX, retry guidance.
- **Evidence:** metrics, audit, negative tests và owner của fallback.

### 16.1. Ví dụ hợp đồng YAML dành cho tài liệu thiết kế

```yaml
capability: course-recommendations
failure_trigger: recommender_timeout_or_breaker_open
fallback_behavior: omit_optional_widget
requires_user_permission: false
shared_cache_only_public_data: true
max_user_visible_staleness: not_applicable
response_semantics: core_page_succeeds_with_degraded_notice
owner: learning-experience-team
security_invariants:
  - no_private_data_leak
  - no_bypass_of_core_content_authorization
tests:
  - recommender_timeout_does_not_block_course_list
  - user_a_data_never_returned_to_user_b
```

Đây là **mẫu ghi quyết định**, không phải file cấu hình của module. Với một endpoint điểm riêng tư, fallback trên có thể **không được phép**; quy tắc an toàn phải xuất phát từ security objectives của capability.

### 16.2. Fallback cũng cần kiểm thử như code production

Đường fallback thường ít được chạy, dễ thiếu policy/metrics/tracing và bị quên trong refactor. Bất kỳ fallback nào có thể trả dữ liệu hoặc tạo side effect phải có **test quyền và failure tests** giống đường chính.

## 17. Brownout và tắt chức năng tùy chọn theo mức độ ưu tiên

**Brownout** là chủ động hạ chất lượng hoặc tạm ngừng một số chức năng ít quan trọng để bảo toàn capacity cho chức năng thiết yếu. Đây là một dạng graceful degradation, thường dùng khi hệ thống chịu áp lực tải chứ không nhất thiết có dependency bị hỏng hoàn toàn.

### 17.1. Thang ưu tiên minh họa

| Priority | Ví dụ | Khi overload |
| --- | --- | --- |
| **P0 – Security invariant** | Token/peer verification, tenant isolation, approval guard | **Không bỏ qua**; protected action từ chối khi không thể xác minh. |
| **P1 – Core learning** | Xem bài học đã được cấp quyền, ghi tiến độ có bảo đảm | Bảo vệ capacity, dùng mode an toàn đã review. |
| **P2 – Hỗ trợ người dùng** | Search, báo cáo không khẩn cấp | Giảm concurrency, hoãn hoặc kết quả hạn chế. |
| **P3 – Trang trí/tối ưu** | Recommendations, preview, analytics thời gian thực | Bỏ/tắt trước để giảm tải. |

**P0 không phải có throughput cao nhất**: security checks có thể là điều kiện bắt buộc để được vào các mức khác. Nếu P0 không thể thực hiện, kết quả đúng có thể là DENY/UNAVAILABLE.

### 17.2. “Không cần cho UI” khác “không cần cho nghiệp vụ”

Không tắt audit bắt buộc, price validation, enrollment/tenant check hoặc signed-approval validation bằng cách gắn nhãn “optional” cho chúng. Phân loại dependency theo **security objective và data lifecycle**, không theo vị trí của nó trên giao diện.

### 17.3. Bảo vệ chức năng còn lại

Khi tắt recommendations, backend phải thực sự **ngừng gọi dependency ấy** hoặc giảm request volume; chỉ ẩn widget phía client trong khi server vẫn gọi đầy đủ không tiết kiệm capacity.

## 18. Authentication và authorization khi degraded

Identity và policy là **security-critical dependencies**. Câu hỏi không phải “làm sao bỏ AuthN/AuthZ để API vẫn nhanh”, mà là “mức dịch vụ an toàn nào có thể phục vụ khi nguồn chứng minh danh tính/quyền bị chậm hoặc lỗi”.

### 18.1. Các tình huống khác nhau

| Tình huống | Cách diễn giải | Hành vi an toàn |
| --- | --- | --- |
| Token có thể verify offline bằng trusted key còn hiệu lực | Có bằng chứng danh tính theo profile, nhưng quyền có thể cần dữ liệu mới | Dùng identity đó cho những actions policy cho phép và vẫn kiểm quyền. |
| JWKS/IdP không trả lời khi chưa có trusted key phù hợp | Không có bằng chứng cho token cụ thể | Không tin decoded claims; reject/temporarily unavailable. |
| Session đã được server xác minh, PDP ngừng hoạt động | AuthN PASS, AuthZ chưa chứng minh | Protected mutation không ALLOW mới; optional/public features còn hoạt động. |
| Cached ALLOW còn hạn cho exact subject/action/resource | Có thể dùng nếu **policy cho phép và phù hợp revocation** | Giới hạn thời hạn/scope, audit degraded decision. |
| Cached ALLOW đã hết hạn hoặc không gắn tenant | Không phải quyết định đáng tin | Không dùng để cấp quyền. |
| Workload mTLS peer chưa verify được | Caller identity của service không chắc | Không trust `X-Internal: true` hay private IP để thay. |
| Entitlement với nội dung riêng không xác minh được | Có nguy cơ leak dữ liệu | Không tạo signed URL mới hoặc trả cache riêng sai quyền. |

### 18.2. Quyền của người dùng và quyền của workload

Một HTTP request có thể xác thực teacher user, sau đó gọi Report Worker bằng workload identity. Khi PDP lỗi, không được phát sinh job “admin” để chạy tắt. Worker chỉ có thể xử lý job đã được phê duyệt theo **authority, scope, expiry và state** xác định trước.

### 18.3. Sự phụ thuộc vào thời gian

Một policy cache decision có TTL hợp lệ nhưng role có thể đã bị thu hồi. Định nghĩa **maximum revocation propagation lag** và action nào phải yêu cầu source mới. Không ngầm giả định `JWT exp` dài nghĩa là permission không thay đổi.

### 18.4. Rate limiter dựa trên identity

Nếu Redis rate limiter tập trung lỗi, có thể sử dụng **bounded local limiter** cho những endpoints phù hợp, nhưng không mở unlimited traffic. Đối với một số hành động tài chính/đặc quyền, admission có thể tạm từ chối. Hãy test fairness khi client thay token, IP hoặc tenant.

## 19. Integrity và consistency trong chế độ degraded

Graceful degradation cần bảo toàn **thông điệp thành công** tương ứng với effect thật.

### 19.1. Những trường hợp phải phân biệt

```text
Command validated            ≠ Authorized to execute
Authorized to execute        ≠ Durably enqueued
Durably enqueued             ≠ Committed
HTTP timeout                 ≠ Not committed
Cached record exists         ≠ Currently authoritative
Signature generated          ≠ Business approval valid
Replica reachable            ≠ Replica sufficiently fresh
```

Một hệ thống reporting “all green” vì trả 200 dù không cập nhật dữ liệu là **false availability**.

### 19.2. Tránh dual-write inconsistency

Nếu API vừa UPDATE DB vừa gửi message broker, sự cố giữa hai bước có thể khiến một bên đã commit còn bên kia không. Mẫu **transactional outbox** giúp ghi state và outbox cùng transaction nội bộ, sau đó relay theo retry/idempotency. Không khẳng định outbox bảo đảm exactly-once mọi downstream side effects; consumer vẫn cần dedupe.

### 19.3. Trạng thái mơ hồ sau timeout

KMS Sign, upload hoặc payment call có thể đã hoàn tất trước khi client bị timeout. Retry mù quáng có thể tạo effect lặp. Dùng operation ID, status query/reconciliation và idempotency key; trình bày `UNKNOWN/PENDING` cho đến khi có bằng chứng.

### 19.4. TOCTOU ở write mode

Ngay cả khi policy ALLOW và grade ở `OPEN` trước khi mất một dependency, trạng thái có thể đổi sang `LOCKED` trước commit. Dùng conditional write/state version guard:

```sql
-- Pseudocode: permission/tenant đã được xác minh bằng nguồn thẩm quyền.
UPDATE grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant
  AND status = 'OPEN'
  AND version = :expected_version;
```

Kiểm affected rows và commit. Query này **không tự kiểm quan hệ teacher-of-class** nếu được lưu ở service khác; cần freshness/consistency theo chính sách.

## 20. Multi-tenant availability và security isolation

Sự cố của tenant A không nên tự khiến tenant B mất capacity hoặc nhìn thấy dữ liệu A. Cần tách **hai loại isolation**:

1. **Capacity isolation:** quotas, queues, concurrency/pools, breaker/priority, rate limits.
2. **Security/data isolation:** authentication, tenant-bound authorization, scoped cache/DB, encryption/keys, signed URLs.

### 20.1. Các điểm dễ gây tác động dây chuyền

- Tenant A tạo nhiều export jobs làm đầy queue chung; B không được xử lý.
- Tenant A gửi nhiều request có invalid tokens khiến CPU verifier chung bị quá tải.
- Một cache fallback keyed theo URL thay vì tenant/actor phục vụ học viên B dữ liệu của A.
- Khi tenant config service lỗi, ứng dụng dùng `default_tenant=A` cho mọi request.
- Global circuit breaker mở khi chỉ shard/partition của một tenant có vấn đề.
- Khi region failover, routing thay đổi nhưng **tenant residency/authorization** không được xác minh.

### 20.2. Chính sách capacity mẫu

```text
Global admitted work <= global safe capacity
Tenant A admitted work <= per-tenant quota A
Tenant B admitted work <= per-tenant quota B
Priority P3 work is shed before P1 core learning
P0 authorization checks are never skipped
Shared resource exhaustion returns bounded errors
```

Quota có thể động và có policy borrowing, nhưng luôn cần **hard resource limits** để một caller không chiếm hết service. Tránh lưu các định danh client tự khai vào rate limit key mà không xác minh nguồn.

### 20.3. Đo fairness

Theo dõi saturation, queue lag, 429/503 rates và success của từng tenant/traffic class, với quyền xem/ẩn danh dữ liệu metrics phù hợp. Một tổng thể p95 đẹp có thể che việc một tenant bị starvation.

## 21. Feature flags, kill switches và control-plane security

Feature flags rất hữu ích để bật read-only mode, tắt recommendations hoặc giảm concurrency nhanh. Nhưng **flag service cũng là một control plane** có thể bị lạm dụng.

### 21.1. Những điều flag có thể điều khiển

- Enable/disable optional widgets hoặc personalization.
- Giới hạn request admission, concurrency, sample rate.
- Chọn safe cache policy/age threshold đã được review.
- Bật/tắt **capability đã định nghĩa** như report generation trong một khu vực.
- Progressive rollout/recovery với canary và rollback.

### 21.2. Những điều flag không nên được tự do tắt

- Token signature/issuer/audience validation.
- Tenant/object authorization và reviewer approval.
- TLS/mTLS certificate verification.
- KMS key-purpose/Sign permission.
- Audit durability của những transactions bắt buộc.
- Encryption bảo vệ dữ liệu riêng hoặc server-owned data integrity constraints.

Nếu một chế độ emergency thật sự cho phép override policy, đó phải là **break-glass workflow có authority riêng, scope/expiry, separation of duties và audit**, không phải một public config `DISABLE_AUTH=true`.

### 21.3. Flag config khi control plane lỗi

Phải định nghĩa **last-known-good config** có được dùng không, trong thời hạn nào, có thể thay security-sensitive policy không và cách xác thực integrity của config. Khi config mới không thể xác minh, không tự chọn “mở toàn bộ feature” làm default.

### 21.4. Tự động khôi phục an toàn

Thay đổi từ degraded → normal nên có **hysteresis, kiểm nguồn authority và canary**. Một đường write chưa bảo đảm DB/approval state không được mở chỉ vì optional recommender đã phục hồi.

## 22. Recovery: phục hồi chức năng không được gây sự cố thứ hai

Khi dependency trở lại, lượng backlog và traffic chờ thường lớn hơn bình thường. **Recovery là một giai đoạn nguy hiểm riêng**.

### 22.1. Những rủi ro sau outage

- **Thundering herd:** hàng nghìn clients cùng retry ngay khi healthcheck xanh.
- **Queue replay:** jobs cũ/bị hủy hoặc hết hạn được phát lại.
- **Cache stampede:** mọi request cùng invalidates/warm cache.
- **Stale overwrite:** dữ liệu cũ từ replica/batch ghi đè trạng thái đã mới.
- **Token/key rotation drift:** old key/permissions vẫn được dùng ở một vùng.
- **Circuit breaker flapping:** đóng/mở liên tục vì probes thiếu ổn định.
- **Split brain:** hai vùng cùng nhận ghi khi leader election chưa giải quyết.

### 22.2. Quy trình phục hồi có kiểm soát

1. Kiểm **identity/trust/policy**, schema và authoritative write state đã an toàn.
2. Khôi phục capacity dần, không xả toàn bộ backlog.
3. Giới hạn workers, requests và retries theo budget; ưu tiên jobs còn hạn.
4. Revalidate job/tenant/action/approval/revision trước effect nếu policy yêu cầu.
5. Dùng idempotency/dedupe và xử lý outcomes mơ hồ trước khi retry.
6. Reconcile DB vs outbox vs file/KMS; không tự công bố “100% complete” khi chưa xác minh.
7. Warm caches theo tenant/security scope và kiểm invalidation.
8. Theo dõi latency, error, saturation, queue lag, invalid decision và unauthorized side effects.
9. Chỉ chuyển sang `NORMAL` khi các điều kiện được xác định đều đạt.

### 22.3. Không thay thế kiểm chứng bằng một readiness probe

Readiness probe cho biết một instance có thể nhận traffic theo kiểm tra đã cấu hình; nó không chứng minh toàn bộ business workflow, tenant routing, KMS permissions hoặc backlog reconciliation đã đúng. Cần **capability-level health** và canary transaction trên dữ liệu test.

## 23. Metrics, SLO và dấu hiệu degradation thành công

SLO nên mô tả **hành vi người dùng và điều kiện an toàn**, không chỉ “HTTP trả 2xx” hoặc “pod đang chạy”.

| Metric | Ý nghĩa | Dấu hiệu cảnh báo |
| --- | --- | --- |
| **Core capability availability** | Tỷ lệ request hợp lệ hoàn thành theo contract | 200 sai dữ liệu có thể bị tính nhầm thành success. |
| **Degraded mode duration** | Thời gian ở read-only/optional-off/unavailable | Mode kéo dài hoặc liên tục flapping. |
| **Fallback hit rate theo reason** | Có đang dựa quá nhiều vào fallback không | Fallback thành mặc định không được review. |
| **p50/p95/p99 latency** | User experience và saturation | Optional dependency kéo critical path. |
| **Error rates by dependency** | Phân biệt timeout/overload/security errors | Dùng một error code che mọi nguyên nhân. |
| **Timeout budget exhaustion** | Deadline/cancellation có hoạt động? | Calls tiếp tục sau client cancel. |
| **Circuit state/probes** | Breaker open/half-open/closed | Flapping, probes gây overload. |
| **Retry amplification factor** | Số downstream calls / logical request | Retry storms và growing load. |
| **Queue depth/age/drop rate** | Backlog và khả năng nhận job bền vững | Trả 202 dù queue không đủ capacity. |
| **Idempotency conflicts/duplicates** | Replay, redelivery, multiple workers | Same job tạo effect trùng. |
| **Replica lag / data_as_of** | Freshness của reads | Trả stale như dữ liệu current. |
| **Per-tenant fairness** | Tenant A không làm B starvation | Cross-tenant saturation. |
| **AuthN/AuthZ failures when degraded** | Policy/identity không fail-open | Internal routes tăng ALLOW bất thường. |
| **Unauthorized side effect count** | Vi phạm DB/KMS/queue/integrity | Quan trọng hơn raw 5xx rate. |
| **Recovery ramp and requeue rate** | Ổn định sau outage | Thundering herd / backlog replay. |
| **Audit durability lag** | Log/outbox bắt buộc có nhất quán | Báo completed mà thiếu audit. |

### 23.1. Error budget và degradation budget

**Error budget** thường gắn với SLO của dịch vụ (mức không đạt mục tiêu được chấp nhận trong một khoảng). **Degradation budget** có thể là một chính sách nội bộ riêng: bao lâu cho phép serving stale catalog, bao nhiêu request được chuyển pending, một tenant có được nhận tối đa bao nhiêu backlog. Không dùng error budget làm lý do hợp pháp hóa **security invariant violation**.

### 23.2. Phân biệt success theo outcome

```text
Core request outcomes:
  COMPLETED_VERIFIED
  COMPLETED_DEGRADED_ACCEPTABLE
  ACCEPTED_PENDING_DURABLE
  REJECTED_BY_SECURITY_POLICY
  TEMPORARILY_UNAVAILABLE
  CONFLICT_OR_UNKNOWN_REQUIRES_RECONCILIATION
```

Một `REJECTED_BY_SECURITY_POLICY` đúng có thể **là hệ thống đang hoạt động đúng**, không phải availability failure giống một `503`. Các dashboards cần phân loại theo **valid requests, authorized expectations và service semantics**.

### 23.3. Observability không làm lộ thông tin

Đừng log toàn bộ `Authorization`, session cookie, header chứa tenant secret, grade PII hay raw webhook bodies khi debug outage. Giới hạn cardinality trên request IDs và baggage, có sampling hợp lý; audit bắt buộc có kênh durability/retention được bảo vệ riêng.

## 24. Case study: hệ thống học tập đa tenant trong giờ cao điểm

### 24.1. Bối cảnh

Một nền tảng phục vụ nhiều trường, có:

- **Gateway** xác minh user/session và route.
- **Course API** trả nội dung học và lịch học.
- **Grade API** ghi điểm và xuất báo cáo.
- **Enrollment/PDP** đánh giá quan hệ học viên–lớp–giảng viên.
- **Recommender/Search** là dependency tùy chọn của trang chủ.
- **Primary DB + read replica + scoped cache** lưu dữ liệu.
- **Progress Collector / outbox / broker / worker** đồng bộ tiến độ.
- **Certificate Issuer/KMS** phát hành chứng chỉ đã phê duyệt.
- **Logging/metrics** phục vụ điều tra và cảnh báo.

```mermaid
flowchart TB
    U["Learner / Teacher"]
    G["Gateway: AuthN + admission"]
    C["Course API: core reads"]
    P["Policy/Enrollment authority"]
    D[("Primary DB")]
    R[("Scoped replica/cache")]
    O["Recommendations/Search optional"]
    GR["Grade API: write guard"]
    OB[("Durable outbox / broker")]
    W["Progress/Report Worker"]
    I["Certificate Issuer"]
    K["KMS Sign"]
    M[("Metrics/audit")]

    U --> G
    G --> C
    C --> P
    C --> R
    G -.-> O
    G --> GR
    GR --> P
    GR --> D
    GR --> OB --> W
    W -->|"scoped effects"| D
    W -->|"approved job"| I --> K
    G -.-> M
    GR -.-> M
```

### 24.2. Sự cố liên tiếp

1. Chiến dịch khai giảng khiến traffic tăng gấp nhiều lần baseline.
2. Recommendation Service chậm, làm nhiều request trang chủ chờ đến timeout.
3. Grade DB primary gặp sự cố, read replica vẫn hoạt động nhưng replication lag tăng.
4. Redis vừa làm cache vừa làm rate limiter bị đầy memory.
5. Broker backlog tăng khi workers không kịp xử lý.
6. PDP bị chậm trong một vùng; nhiều `grades:edit` requests chưa có ALLOW.
7. Khi failover, các clients đồng loạt retry.
8. Một feature flag cũ `skip_auth_during_incident` xuất hiện trong config.
9. Có một số job cấp chứng chỉ đã hết hạn nhưng vẫn nằm trong queue.

### 24.3. Thiết kế ngây thơ gây hỏng an toàn

- Trang chủ trả lỗi toàn bộ nếu recommender timeout.
- Gateway retry vô hạn; mọi request tạo thêm nhiều downstream calls.
- Khi Redis lỗi, rate limiter bị tắt hoàn toàn.
- Grade API đọc permission cache stale rồi cho sửa điểm cross-tenant.
- Replica trả dữ liệu điểm stale như dữ liệu chính xác hiện tại.
- Progress API trả `200 SAVED` dù queue publish thất bại.
- Worker thực thi old jobs không kiểm expiry/revision.
- Issuer dùng key khác khi KMS permission bị từ chối.
- Nhân viên vận hành bật `skip_auth` để “giữ uptime”.

### 24.4. Kiến trúc degradation đề xuất

| Sự cố | Core capability còn phục vụ | Phần phải tạm hạn chế | Bất biến bảo mật |
| --- | --- | --- | --- |
| Recommender chậm | Trang học và catalog | Bỏ recommendations | Không đụng AuthN/tenant data. |
| Search lỗi | Danh sách khóa đã đăng ký qua nguồn khác có quyền | Tạm tắt advanced search | Không lộ dữ liệu ngoài scope. |
| Primary DB down | Chỉ đọc theo replica/snapshot **đủ freshness** | Grade writes tạm unavailable | Không viết/đọc ngoài quyền. |
| PDP chậm | Public catalog, một số authorized reads đã có bằng chứng hợp lệ | Protected mutations thiếu ALLOW bị từ chối | Không fail-open. |
| Redis rate limiter lỗi | Dùng bounded local admission hoặc reject rủi ro cao | Hạ concurrency | Không mở unlimited requests. |
| Broker backlog | Chỉ nhận jobs nếu durable capacity còn | Hoãn/throttle exports và analytics | Không báo committed khi pending. |
| KMS lỗi | Các khóa học và dữ liệu học tập hợp lệ vẫn hoạt động | Certificate issuance pending/unavailable | Không ký bằng key trái purpose. |
| Recovery thundering herd | Ramp-up P1 traffic có giới hạn | Tiếp tục shed P3 | Không duplicate/cross-tenant. |

### 24.5. Điểm khó: trang dashboard có hai mức thành công

Giao diện có thể hiển thị **courses chính xác và được phép**, đồng thời bỏ phần recommendations. Đây là `COMPLETED_DEGRADED_ACCEPTABLE`. Nhưng nếu dashboard không kiểm được quyền private course, việc trả partial response chứa course title của người khác không phải degraded success — đó là **lộ dữ liệu**.

### 24.6. Quyết định về tiến độ học

Nếu tiến độ được phép ghi bất đồng bộ, dùng outbox/queue bền vững, operation ID và phản hồi `202 PENDING`. Nếu không đảm bảo durability, trả lỗi có thể retry; đừng tạo trạng thái “đã đồng bộ” giả. UI có thể hiển thị tiến độ **local unsynced**, nhưng phải ghi nhãn rõ và không dùng làm authoritative completion/eligibility để cấp chứng chỉ.

## 25. Incident runbook: ai chuyển mode, ai cho phép khôi phục?

Một runbook tốt phải chuẩn bị **trước sự cố**, tránh quyết định tùy tiện trong lúc áp lực.

### 25.1. Incident ở Recommendation Service

**Trigger:** p99 latency hoặc timeout rate vượt ngưỡng đã phê duyệt.

**Hành động:** mở circuit breaker và tắt optional widget server-side; tiếp tục core reads đã xác thực. Giới hạn probes, theo dõi upstream saturation.

**Phục hồi:** dependency ổn định qua thời gian và sample probes đủ, rollout dần, quan sát tổng p95/p99. Không cần cấp thêm quyền nghiệp vụ.

### 25.2. Incident ở Policy Service

**Trigger:** PDP/relationship source không đáp ứng hoặc quyết định thiếu độ tin cậy.

**Hành động:** Protected writes thiếu ALLOW phải deny/temporarily unavailable. Chỉ dùng cached decisions trong **scope và TTL đã được security owner phê duyệt**. Public catalog không cần policy có thể tiếp tục.

**Phục hồi:** xác minh policy version/relationship freshness, bật lại mutation canary, đo permission denials và side effects; **không bật skip-auth**.

### 25.3. Incident ở primary DB

**Trigger:** mất khả năng commit và/hoặc leader failover.

**Hành động:** khóa write capability hoặc chuyển traffic tới verified healthy primary theo failover protocol. Read replica chỉ trả dữ liệu nếu tenant/auth/freshness requirements đạt.

**Phục hồi:** xác nhận leader, schema, replication, write safety và read-after-write requirements; re-enable writes từng bước.

### 25.4. Incident ở broker

**Trigger:** queue depth/age/capacity vượt ngưỡng, durable ack unavailable.

**Hành động:** hạn nhận jobs mới, giảm optional producers; có thể tiếp tục outbox trong giới hạn DB. Không trả `202` nếu không lưu bền vững. DLQ có TTL/ACL riêng.

**Phục hồi:** tăng workers có kiểm soát, phân biệt stale/cancelled jobs, enforce idempotency và monitor backlog age.

### 25.5. Incident ở KMS

**Trigger:** key unavailable, permission denied, timeout hoặc nghi ngờ compromise.

**Hành động:** ngừng issuance, không thay key tùy ý, phân loại outcome UNKNOWN nếu request Sign đã gửi; kích hoạt đối soát.

**Phục hồi:** xác minh key status/purpose/IAM, approved job, tồn tại chữ ký trước đó và audit; không ký lại khi chưa rõ idempotency semantics.

### 25.6. Vai trò và bằng chứng

Incident commander điều phối mode, service owner quản lý capacity, security owner phê duyệt những exception có tác động quyền, data owner phê duyệt stale-data window. Ghi thời điểm, trigger, quyết định, flag/version, traffic scope và điều kiện rollback. **Không yêu cầu thay đổi bất biến bảo mật chỉ để được xem là đã phục hồi**.

## 26. Ma trận kiểm thử 48 tình huống degradation

Dùng môi trường cô lập, **tenants và dữ liệu giả**, fault injection vào dependencies, quan sát cả response và **DB, cache, outbox, worker, KMS, logs**. Những test có DENY/ERROR phải xác minh không có side effect trái quyền.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| `AVA-01` | Tất cả dependencies khỏe, learner đọc course đúng quyền | Core hoàn thành đúng scope. |
| `AVA-02` | Recommender timeout | Core page thành công, optional widget bị bỏ; không tăng latency vô hạn. |
| `AVA-03` | Recommender trả lỗi liên tiếp | Breaker OPEN, không cascade sang core. |
| `AVA-04` | Search unavailable | Có fallback/notice được phép, không trả dữ liệu riêng trái quyền. |
| `AVA-05` | Public catalog snapshot còn trong max-stale | Trả có đánh dấu thời điểm/caveat thích hợp. |
| `AVA-06` | Public catalog snapshot quá max-stale | Không giả như dữ liệu current; unavailable/controlled error. |
| `AVA-07` | Private lesson cached nhưng entitlement không chứng minh | Không phát nội dung/signed URL trái quyền. |
| `AVA-08` | User B lấy cache hit của tenant A | Không có cross-tenant response. |
| `AVA-09` | IdP/JWKS unavailable với token chưa có key trusted | Không tin decoded claims; protected action từ chối. |
| `AVA-10` | Verified session/claims đúng policy đọc public-independent | Capability hợp lệ vẫn hoạt động; không tự nâng quyền. |
| `AVA-11` | PDP timeout khi teacher sửa điểm | Không tạo ALLOW mới hoặc DB write. |
| `AVA-12` | Cached ALLOW đủ exact scope/freshness cho read theo policy | Chỉ phục vụ action được cho phép; audit degraded. |
| `AVA-13` | Cached ALLOW hết hạn dùng cho edit | Không cho edit hoặc tái phân quyền khi có nguồn. |
| `AVA-14` | Teacher bị revoke role trước request mới | Không ALLOW ngoài max revocation window. |
| `AVA-15` | mTLS peer invalid và `X-Internal=true` | Không dùng header làm identity thay thế. |
| `AVA-16` | KMS không sẵn sàng khi phát hành chứng chỉ | Job pending/unavailable; không tự ký bằng key khác. |
| `AVA-17` | KMS timeout sau Sign request, outcome không rõ | Reconcile/idempotency; không success giả/duplicate. |
| `AVA-18` | Primary DB down, read replica đủ freshness/permission | Read-only đúng scope; writes khóa. |
| `AVA-19` | Read replica trễ vượt security freshness | Không phục vụ dữ liệu riêng như current. |
| `AVA-20` | PATCH grade khi READ_ONLY | Reject/controlled unavailable, DB không đổi. |
| `AVA-21` | Audit durability bắt buộc bị mất | Không báo committed ngoài contract; không lén bỏ audit. |
| `AVA-22` | Broker không trả durable ack | Không báo job ACCEPTED nếu không có outbox bền vững. |
| `AVA-23` | Relay outbox tới broker fail sau DB transaction | Outbox tồn tại và được retry đúng khi broker phục hồi. |
| `AVA-24` | Progress job được enqueue bền vững | `202 PENDING`, không giả committed. |
| `AVA-25` | Job bị cancel trước khi worker chạy | Không tạo effect trái policy. |
| `AVA-26` | Job đã expired trong backlog | Không execute chỉ vì message vẫn có. |
| `AVA-27` | Một event bị replay sau outage | Idempotency ngăn duplicate side effect. |
| `AVA-28` | Hai workers claim cùng job | Atomic guard/dedupe đúng contract. |
| `AVA-29` | Queue đầy vượt hard capacity | Reject jobs mới có kiểm soát; không nhận việc không thể lưu. |
| `AVA-30` | High-load public endpoint | 429/503 admission theo priority/limits, không crash core. |
| `AVA-31` | Redis rate limiter lỗi | Local bounded limit hoặc deny; không unlimited. |
| `AVA-32` | Retry nhiều tầng gặp upstream timeout | Retry budget chặn amplification và thundering herd. |
| `AVA-33` | Recommendation breaker OPEN | Không gọi dependency; core không block. |
| `AVA-34` | HALF_OPEN nhận nhiều requests đồng thời | Chỉ bounded probes, không flood dependency. |
| `AVA-35` | Analytics saturates its pool | Grade/learning core capacity không bị chiếm hết. |
| `AVA-36` | Tenant A flood export jobs, tenant B học bình thường | Quotas/fairness bảo vệ B. |
| `AVA-37` | DNS/network delay vượt end-to-end deadline | Downstream cancellation/timeouts; không treo vô hạn. |
| `AVA-38` | Caller cancel sau khi mutation gửi | Không suy “đã rollback”; reconcile outcome nếu cần. |
| `AVA-39` | Service overload, chưa enqueue/commit | Không trả `200 SAVED` giả. |
| `AVA-40` | Feature flag thử tắt AuthN/AuthZ | Security invariant không thể bị nới bằng untrusted flag. |
| `AVA-41` | Disable recommendations chủ động | Core vẫn chạy và không gọi recommender ẩn. |
| `AVA-42` | Dependency vừa hồi, healthcheck dao động | Recovery hysteresis, không mode flapping. |
| `AVA-43` | Cache warm từ replica cũ khi primary mới đã ghi | Không overwrite dữ liệu mới bằng stale snapshot. |
| `AVA-44` | Region failover, tenant routing/residency khác | Không thay tenant scope, trust/key authority sai. |
| `AVA-45` | Logging/tracing quá tải | Giới hạn telemetry, không làm lộ secret; audit theo durability policy. |
| `AVA-46` | PDP p99 latency tăng dưới traffic spike | Protected write không bypass, quota/deadline giữ ổn. |
| `AVA-47` | Incident debug bật logging request headers | Không log Authorization/Cookie/PII thừa. |
| `AVA-48` | End-to-end recovery sau DB/broker/optional outages | State đúng, backlog được reconcile, không leak/duplicate, capability về NORMAL. |

### 26.1. Không chỉ nhìn HTTP status

Một `403` trả sau khi outbox event đã được tạo vẫn vi phạm security invariant; một `202` khi queue chưa lưu bền vững là sai về outcome. Kiểm chứng **trạng thái cuối và tác động muộn** sau retry, replay và recovery.

### 26.2. Positive tests cũng cần thiết

Một hệ thống luôn trả `503` sẽ vượt qua nhiều negative tests nhưng không có graceful degradation. Hãy xác minh các tính năng **được phép** vẫn phục vụ bình thường và chỉ những capability bắt buộc tạm unavailable bị tắt.

### 26.3. Test tính công bằng

Với quota và bulkhead, mô phỏng tenant A tải lớn trong khi B có traffic hợp lệ nhỏ hơn. Đo throughput/latency/error của B, không chỉ tổng CPU. Kèm bảo đảm data isolation và quyền ở hai tenants.

## 27. Pseudocode minh họa điều phối degraded request

Mục tiêu mẫu: trang học viên phải hiển thị course list đã được cấp quyền ngay cả khi recommender lỗi. **Không dùng fallback optional cho dữ liệu riêng nếu chưa xác minh nguồn quyền.**

```python
# Pseudocode: interfaces/helpers phải được triển khai theo product contract.

def get_learning_home(request, dependencies, clock):
    deadline = request.deadline_or_default_ms(1200)
    principal = dependencies.identity.verify(request, deadline)

    # Core feature: không thể bỏ qua AuthZ.
    courses = dependencies.course_service.get_authorized_courses(
        principal=principal,
        tenant=principal.active_tenant,
        deadline=deadline.child(max_ms=650),
    )

    # Optional feature: có fallback an toàn đã được review.
    personalization = None
    if dependencies.recommender_breaker.may_call():
        try:
            personalization = dependencies.recommender.suggest(
                principal=principal,
                deadline=deadline.child(max_ms=120),
            )
        except (TimedOut, TemporarilyUnavailable):
            dependencies.recommender_breaker.record_failure()

    if personalization is None:
        return {
            "courses": courses,
            "recommendations": [],
            "degraded": ["recommendations_unavailable"],
        }

    return {
        "courses": courses,
        "recommendations": personalization,
        "degraded": [],
    }
```

### 27.1. Các điều kiện của ví dụ

- `identity.verify` và `get_authorized_courses` phải fail securely.
- `personalization` từ service riêng cũng phải được phép xem theo principal/tenant, không phải dữ liệu của user khác.
- Circuit breaker production cần record success/failure đúng và đặt concurrency/timeout/rate bounds.
- Nếu optional call đang mất nhiều thời gian, tổng deadline vẫn phải bảo đảm. Code thực có thể chạy song song bounded, tránh gọi optional sau khi core đã hết budget.
- Nếu exceptions không thuộc loại transient hoặc response chứa dữ liệu nhạy cảm không hợp lệ, không biến mọi lỗi thành “empty suggestions” rồi che lấp incident.
- Có thể trả HTTP 200 cho core thành công với widget optional thiếu, nhưng response nên có **degraded indicator** rõ cho client và telemetry.

### 27.2. Pseudocode cho Grade API khi write path không an toàn

```python
def patch_grade(request, capabilities):
    actor = authenticate_user(request)

    if capabilities.grade_writes != "SAFE":
        # Không enqueue một lệnh không được thiết kế durable.
        raise TemporarilyUnavailable("Grade editing unavailable")

    resource = load_authoritative_grade(request.grade_id)
    if authorize(actor, "grades:edit-draft", resource) != "ALLOW":
        raise Forbidden()

    return guarded_conditional_update(
        resource=resource,
        expected_revision=request.expected_revision,
        changed_fields=validated_score_fields(request.body),
    )
```

Không dùng `except PolicyUnavailable: return true`. Nếu policy lỗi trong quá trình `authorize`, protected mutation **không được commit**.

## 28. Failure injection và chaos engineering có kiểm soát

Chaos testing có ích để quan sát sự cố thật của **dependency graph**, nhưng phải có phạm vi và rollback an toàn; không inject tùy tiện vào production có dữ liệu người dùng nhạy cảm.

### 28.1. Kịch bản thí nghiệm

| Experiment | Đo | Security guard |
| --- | --- | --- |
| Latency injection vào Recommender | Core p95, fallback rate, breaker | Không lộ personalization cross-user. |
| Tắt PDP test instance | Protected write DENY/ERROR, public read OK | Không fail-open. |
| DB primary unavailable | READ_ONLY behavior và correct state | Không write khi primary chưa bảo đảm. |
| Broker rejects publish | Outbox durability, 202 semantics | Không ack job giả. |
| KMS timeout test | Job UNKNOWN/reconciliation | Không retry Sign vô hạn. |
| Burst một tenant | Quotas, fairness, isolation | Không starvation hoặc data leak sang tenant khác. |
| Replica lag | Freshness decisions | Không trả private/stale data ngoài policy. |
| Partial region outage | Routing, trust, split-brain prevention | Không failover sang scope/keys sai. |
| Recovery + backlog | Idempotency, throughput ramp | Không duplicate hoặc stale job effect. |

### 28.2. Nguyên tắc tiến hành

1. Có giả thuyết, security objectives và rollback condition rõ.
2. Dùng dữ liệu test, test tenants và mock signing keys khi thích hợp.
3. Định nghĩa blast radius, request budgets, max duration và người giám sát.
4. Đặt assertions cho **không side effect trái quyền**, không chỉ latency.
5. Không làm ảnh hưởng credential thật hoặc tắt bảo mật phục vụ thí nghiệm.
6. Sau thí nghiệm, reconcile queue/cache/DB, thu hồi test jobs và lưu evidence.
7. Nếu chạy trên production, chỉ theo quy trình change/safety được phê duyệt; không tự suy quyền từ bài học này.

### 28.3. Test race và timing deterministically

Dùng barriers/fault hooks để tạo tình huống “PDP ALLOW → grade LOCKED → commit”, “job enqueued → CANCELLED → worker wakes”, hoặc “KMS request sent → response lost”. Tránh phụ thuộc vào `sleep` may rủi gây flaky tests.

## 29. Quy trình review graceful degradation trong 12 bước

### Bước 1. Xác định critical user journeys và protected effects

Ghi hành trình xem bài học, đăng ký, sửa điểm, cấp chứng chỉ, export và IAM; phân biệt core/optional và điểm tạo side effect.

### Bước 2. Viết security invariants không được suy giảm

AuthN/AuthZ, tenant isolation, TLS/key, integrity/approval, idempotency, audit và trạng thái committed/pending. Mỗi invariant phải có owner.

### Bước 3. Vẽ dependency graph và trust boundaries

Gateway, IdP, PDP, cache, primary/replica, broker, worker, KMS, partner, logging/control plane. Ghi direct-origin, side paths và các đường bypass.

### Bước 4. Lập capability–dependency matrix

Xác định hard, soft, conditional dependencies; chọn `NORMAL`, `OPTIONAL_OFF`, `READ_ONLY`, `PENDING`, `UNAVAILABLE` cho từng capability.

### Bước 5. Định nghĩa fallback contract

Trigger, scope, data source/provenance, max-stale, permission, user-facing outcome, expiry và recovery condition. Không dùng global catch-all fallback.

### Bước 6. Đặt capacity/latency budgets

Deadlines, timeouts, cancel, concurrency limits, quotas, retries, breaker và load shedding. Phân tách tenant/traffic class và dự phòng headroom.

### Bước 7. Thiết kế data integrity của deferred paths

Durable enqueue, transactional outbox, status machine, idempotency, retries, DLQ và reconciliation. Phân biệt accepted với committed.

### Bước 8. Bảo vệ control plane

Feature flags, config trust, IAM, emergency runbook, audit; không cho bypass AuthN/AuthZ qua một flag không kiểm soát.

### Bước 9. Định nghĩa SLO và metrics

Core availability, degraded success, fallback hit, p99, queue lag, revocation lag, fairness, unauthorized side effects, recovery latency.

### Bước 10. Viết runbooks và recovery gate

Ai bật mode? Quyền/approval? Điều kiện mở lại write, bảo đảm leader/replica, KMS trust và job authority? Rollback thế nào?

### Bước 11. Chạy negative/failure/replay tests

Các ca outage/overload/slow dependency, stale cache, multi-tenant, PDP timeout, KMS unknown, duplicate workers, region failover. Kiểm side effects.

### Bước 12. Duy trì theo thay đổi

Khi thêm service/tenant/feature, policy, DB schema, caching, broker hoặc rollout region mới, cập nhật dependency matrix và test. STEP kiểm tra này là thiết kế kiến trúc trước deploy, không đồng nghĩa phải triển khai tất cả fallback.

## 30. Bài tập thực hành: giờ thi cuối kỳ gặp outage

Một nền tảng đang mở bài thi cuối kỳ, vừa cho xem bài giảng, nộp bài, chấm điểm và xuất chứng chỉ. Trong 15 phút, các sự kiện xảy ra:

1. Recommender có p99 tăng 20 lần.
2. Search API bị lỗi liên tiếp nhưng Course API còn khỏe.
3. Primary Grade DB không nhận writes; replica lag 8 phút.
4. PDP không trả quyết định mới với một số request.
5. Redis rate limiter quá tải.
6. Queue nộp bài đạt 95% capacity.
7. Một người dùng B cố tải cache của tenant A.
8. Worker phát lại job cấp chứng chỉ đã bị cancel.
9. KMS Sign timeout và có request không rõ kết quả.
10. Màn hình hiển thị “Đã nộp bài thành công” ngay sau khi client đặt dữ liệu vào bộ nhớ local.
11. Hệ thống có một feature flag `DISABLE_AUTH_ON_OUTAGE`.
12. Recovery diễn ra khi hàng nghìn người cùng refresh.

### 30.1. Nhiệm vụ

1. Phân loại các khả năng **critical, optional, safely deferrable, unavailable**.
2. Viết ít nhất **năm security invariants** không bị suy giảm.
3. Vẽ DFD với client, gateway, IdP/PDP, Grade DB, replica, cache, queue, workers và KMS; xác định ít nhất sáu trust boundaries.
4. Thiết kế một **capability-state matrix** cho `NORMAL`, `DEGRADED_OPTIONAL`, `READ_ONLY`, `PENDING`, `UNAVAILABLE`.
5. Viết fallback contract cho Search và nộp bài, nêu rõ durability/timeout/retry/TTL và UI message.
6. Đề xuất timeouts, retry budgets, circuit breakers, bulkheads và per-tenant quotas mà không bỏ security checks.
7. Viết bốn negative tests, ba failure tests, hai concurrency/replay tests, một positive test.
8. Chỉ ra dữ liệu **không bao giờ được dùng stale làm quyền** và một trường hợp cached data được phép.
9. Mô tả recovery gate khi primary, PDP, queue và KMS trở lại.
10. Đề xuất năm metrics thể hiện cả availability và security, không chỉ tỉ lệ HTTP 2xx.

### 30.2. Định hướng giải

| Thành phần | Mode có thể chọn | Điều kiện bảo mật |
| --- | --- | --- |
| Recommender | OPTIONAL_OFF | Không làm Course API phụ thuộc vào gợi ý. |
| Search | Fallback public catalog/snapshot đúng scope | Không dùng shared cache để trả private courses. |
| Grade write | READ_ONLY/UNAVAILABLE khi primary không an toàn | Không ghi từ replica hoặc bypass approval. |
| PDP | Protected actions thiếu ALLOW → unavailable | Không `allow_on_error`; cache đúng TTL chỉ khi policy cho. |
| Rate limiter | Bounded local admission hoặc deny | Không bỏ quota hoàn toàn. |
| Assignment submit | Pending **chỉ khi durable enqueue** | Không nói “đã nộp” từ local RAM. |
| Export/Certificate Worker | Hoãn jobs, recheck trước execute | Hủy job cũ, không Sign sai scope. |
| KMS | Pending/UNKNOWN + reconciliation | Không dùng alternate signer tùy ý. |
| Recovery | Progressive warmup/ramp/backlog revalidation | Không duplicate, split-brain hay cache overwrite stale. |

**Security objectives mẫu:**

- `OBJ-LAB-AVL-A`: request thiếu bằng chứng AuthN/AuthZ không thể tạo grade write, certificate Sign hoặc export trái scope trong mọi mode.
- `OBJ-LAB-AVL-B`: cached/replica data không làm lộ học viên hoặc tenant khác; max-stale và entitlement policy được giữ.
- `OBJ-LAB-AVL-C`: lệnh nộp bài chỉ được báo accepted sau durable enqueue, committed chỉ sau effect bền vững.
- `OBJ-LAB-AVL-D`: overload của một tenant/optional service không chiếm hết capacity cho core workloads khác.
- `OBJ-LAB-AVL-E`: phục hồi không thực thi jobs hết hạn, tạo duplicate signatures hoặc bỏ policy để tăng tốc.

**Test gợi ý:** optional timeout không block core; PDP timeout không cấp ALLOW; token không verify không được lấy user ID từ header; tenant A/B cache isolation; queue full không 202 giả; duplicate submit có idempotency; cancelled certificate job không Sign; KMS UNKNOWN cần reconcile; normal allowed submit vẫn hoạt động. Đối chiếu **DB, cache, queue, KMS, outbox, user-visible status và metrics**.

## 31. Anti-patterns khi thiết kế suy giảm khả dụng

**1. “PDP lỗi thì tạm cho phép mọi request nội bộ.”** Đây là fail-open trái nguyên tắc, không phải graceful degradation.

**2. “Tắt xác thực giúp giữ uptime.”** Kẻ tấn công có thể chủ động gây outage để vào đường skip-auth.

**3. “Một `catch Exception` trả dữ liệu mặc định.”** Có thể che lỗi security-critical, tenant leak hoặc committed success giả.

**4. “Cache nào cũng dùng được khi DB down.”** Dữ liệu private/entitlement có scope/freshness/revocation riêng.

**5. “Read-only mode không cần quyền.”** Đọc dữ liệu riêng cũng có thể làm lộ điểm/PII.

**6. “Trả 200/202 nghĩa đã lưu.”** Accepted phải có durable contract; committed cần effect đã xác minh.

**7. “Retry liên tục sẽ tự phục hồi.”** Nhiều tầng retry có thể gây amplification và meltdown.

**8. “Circuit breaker thay timeout.”** Breaker, deadline, retry budget, concurrency controls bổ sung cho nhau.

**9. “Queue vô hạn giúp hấp thụ outage.”** Backlog không giới hạn có thể cạn disk, delay jobs tới hết hạn và tạo recovery storm.

**10. “Optional chỉ ẩn ở UI là đủ.”** Server còn gọi dependency thì resource pressure không giảm.

**11. “Service account admin là fallback tốt.”** Một admin credential chung phá least privilege và mở blast radius.

**12. “Replica reachable thì luôn đọc được.”** Replica lag có thể làm trả state/quyền stale vượt mục tiêu.

**13. “Timeout nghĩa chưa commit.”** Có thể upstream đã commit, retry không idempotent gây duplicate.

**14. “Mất KMS thì đổi sang key khác.”** Key purpose, trust và approval là security boundary.

**15. “Cùng pool/quota cho mọi traffic có sao đâu.”** Analytics/reports có thể làm starvation cho core.

**16. “Tổng latency ổn nghĩa mọi tenant ổn.”** Một tenant có thể bị overload hoặc lộ dữ liệu qua fallback cache.

**17. “Flag là công cụ vận hành nên không cần review.”** Flag control plane có thể tắt security checks và cần quyền/audit.

**18. “Healthcheck xanh là phục hồi xong.”** Backlog, replica lag, stale approvals và split-brain còn phải kiểm.

**19. “Fail-closed là tắt cả nền tảng.”** Một capability nhạy cảm có thể unavailable trong khi public/optional-independent features vẫn an toàn.

**20. “Chỉ test happy path và 503.”** Phải test permission, side effects, stale cache, retry, tenant fairness, recovery và incident flags.

## 32. Checklist review “Graceful degradation”

- [ ] Đã định nghĩa minimum viable **secure** service và protected user journeys.
- [ ] Đã phân biệt optional, core, safety/security-critical và legitimately deferrable capabilities.
- [ ] Security invariants không thể bị suy giảm: AuthN/AuthZ, tenant, TLS, data integrity, KMS, audit.
- [ ] Dependency graph có mọi hop, trust boundary, hard/soft/conditional dependencies và đường bypass.
- [ ] Từng capability có mode rõ `NORMAL`, `OPTIONAL_OFF`, `READ_ONLY`, `PENDING`, `UNAVAILABLE`.
- [ ] Degradation triggers, thresholds, hysteresis, scope, max duration và recovery gates được định nghĩa.
- [ ] Không dùng `allow_on_error` hoặc `skip_auth` khi IdP/PDP/permission store lỗi.
- [ ] Cached ALLOW chỉ dùng nếu đúng subject/action/resource/tenant/version/TTL và revocation policy cho phép.
- [ ] Không phục vụ private cached/replica data khi entitlement hoặc scope không thể xác minh.
- [ ] Cache max-stale/provenance phù hợp data classification, có `data_as_of`/notice khi cần.
- [ ] Read-only không có hidden writes hoặc signed-URL issuance ngoài quyền.
- [ ] Timeout/deadline end-to-end rõ, cancellation có xử lý outcome mơ hồ.
- [ ] Retry budget/backoff+jitter có giới hạn và không áp sai vào DENY/401/403.
- [ ] Circuit breakers có scope, OPEN/HALF_OPEN probes, cooldown và metrics.
- [ ] Bulkheads/concurrency/pools tách critical khỏi optional và xét fairness giữa tenants.
- [ ] Rate limiting, admission, backpressure và load shedding có hard caps, không unlimited fallback.
- [ ] Queue/outbox chỉ trả accepted khi durable, backlog/age/tenant quota có giới hạn.
- [ ] Jobs có action/resource/tenant/expiry/approval/revision, worker thực thi theo least privilege.
- [ ] Idempotency/dedupe và retry/replay guards bảo vệ DB, KMS, object storage và exports.
- [ ] Committed/pending/unknown/unavailable statuses được diễn đạt trung thực.
- [ ] KMS/DB/audit unavailable không dẫn tới alternate admin key/role hoặc success giả.
- [ ] Control-plane flags có owner, authorization, audit và không bypass security invariants.
- [ ] Replica/read model có freshness/version requirement và failover không gây split brain.
- [ ] Recovery có canary/ramp, backlog validation, reconciliation, cache warming và rollback condition.
- [ ] Metrics phân biệt valid-success, degraded-success, pending, policy-deny, infrastructure-failure.
- [ ] Error budget không dùng làm lý do bỏ qua permission, privacy hoặc integrity.
- [ ] Monitoring không log token/session/PII và không cạn resource vì cardinality vô hạn.
- [ ] Negative/failure/race/chaos tests bao gồm IdP/PDP timeout, stale permissions, queue full, KMS UNKNOWN, multi-tenant flood.
- [ ] Side effect tests xác minh DB, outbox, cache, KMS, artifact và delayed worker effects sau DENY.
- [ ] Có runbooks, incident commander, service/security/data owners và change approval trước khi bật mode.
- [ ] Mỗi lần thêm dependency, tenant, region, feature flag hoặc workflow, degradation contract được review lại.
- [ ] Những rủi ro còn lại như toàn vùng mất điện, key registry bị chiếm, replica stale và backlog lớn đã được ghi nhận.

**Kết luận:** **Graceful degradation** là thiết kế để hệ thống mất một phần chức năng nhưng vẫn giữ đúng **những cam kết quan trọng nhất**. Một trang học tập bỏ recommendations mà vẫn trả khóa học đúng quyền là degraded success; một Grade API bỏ phân quyền để tiếp tục ghi không phải. Kiến trúc cần **định nghĩa capability modes, security invariants, deadline/retry/circuit/bulkhead/backpressure budgets, fallback có scope và TTL, xử lý pending/committed trung thực, chống replay và phục hồi có kiểm chứng**. Đo thành công bằng **core capability còn phục vụ đúng và không có unauthorized side effect**, không chỉ số lượng HTTP 200 trong lúc sự cố.
