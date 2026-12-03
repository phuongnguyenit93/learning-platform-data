# Thiết kế thay thế khi dependency lỗi: Duy trì dịch vụ mà không phá vỡ ranh giới tin cậy

## 1. Vì sao một phương án dự phòng có thể trở thành lỗ hổng?

Một hệ thống thương mại điện tử sử dụng dịch vụ xác thực để kiểm tra người dùng, dịch vụ chính sách để xác định quyền truy cập và cổng thanh toán để ghi nhận giao dịch. Khi một dịch vụ phụ thuộc không phản hồi, đội phát triển có thể muốn “bỏ qua bước kiểm tra” để website tiếp tục hoạt động. Ví dụ, nếu policy engine hết thời gian chờ, API mặc định cho phép truy cập; nếu cổng thanh toán trả lỗi, ứng dụng đánh dấu đơn hàng đã thanh toán để người mua không bị gián đoạn.

Những lựa chọn ấy tăng tỷ lệ trả HTTP thành công trong ngắn hạn nhưng có thể **vượt qua kiểm soát truy cập, cấp hàng chưa trả tiền hoặc gây sai lệch dữ liệu**. Một hệ thống vẫn trả kết quả nhưng làm sai điều kiện bảo mật không thể được coi là phục hồi thành công.

**Thiết kế thay thế khi dependency lỗi (secure fallback design)** là việc xác định trước các chế độ hoạt động khi một thành phần phụ thuộc không còn đáp ứng hợp đồng về tính sẵn sàng, độ chính xác, tính toàn vẹn hoặc độ tin cậy. Phương án thay thế phải được kiểm soát bằng chính sách, có điều kiện kích hoạt, giới hạn phạm vi, khả năng quan sát, đường phục hồi và tiêu chí kết thúc rõ ràng.

Chủ đề thuộc chương **Dependency trust** của module **Secure Design Principles**. Nó vận dụng trực tiếp:

- **Least privilege:** đường fallback không được tự có quyền lớn hơn đường chính.
- **Secure by default:** khi không thể đánh giá điều kiện nhạy cảm, trạng thái mặc định bảo vệ tài sản.
- **Defense in depth:** lỗi ở một dependency không làm vô hiệu các lớp bảo vệ độc lập.
- **Fail secure:** xử lý lỗi theo hướng bảo vệ dữ liệu, quyền và trạng thái nghiệp vụ.
- **Trust boundaries:** kết quả từ cache, replica, bên thứ ba và thao tác thủ công đều phải được kiểm chứng.
- **Attack-surface reduction:** fallback có thời hạn và được gỡ khi hết nhu cầu.

### Kết quả học tập

Sau bài học, người học có thể:

1. Xây dựng dependency graph và xác định nguồn tin cậy, điểm lỗi chung, tác động khi thành phần suy giảm.
2. Phân biệt **fail closed**, **fail open**, **graceful degradation**, **read-only mode**, **queue-and-reconcile** và **failover**.
3. Chọn phương án thay thế phù hợp cho xác thực, phân quyền, KMS, thanh toán, dữ liệu và các tính năng không trọng yếu.
4. Thiết kế timeout, retry, circuit breaker, bulkhead và giới hạn tài nguyên mà không tạo đường vượt kiểm soát.
5. Xác định hợp đồng fallback, kiểm thử sự cố và thu thập bằng chứng rằng hệ thống vẫn tuân thủ bất biến bảo mật.

## 2. Xác định dependency và điều gì khiến nó “lỗi”

**Dependency** là dịch vụ, hạ tầng, thư viện, dữ liệu hoặc quyết định từ thành phần khác mà hệ thống cần để hoàn thành một hành động. Dependency có thể nằm trong cùng cụm Kubernetes, cùng cloud account, hệ thống nội bộ hoặc tại nhà cung cấp bên ngoài.

Các dạng thường gặp:

| Loại dependency | Ví dụ | Điều hệ thống trông cậy |
| --- | --- | --- |
| Identity | IdP, OAuth/OIDC provider, session service | Danh tính và phiên được xác thực |
| Authorization | Policy engine, IAM service, entitlement store | Quyền trên tài nguyên cụ thể |
| Cryptography | KMS/HSM, secret manager, PKI, CA | Khóa và tính xác thực của vật liệu tin cậy |
| Data | Primary DB, read replica, cache, search index | Tính toàn vẹn và độ mới của dữ liệu |
| Business | Payment gateway, inventory, shipping | Trạng thái giao dịch đáng tin |
| Operational | DNS, service discovery, config/feature flag | Endpoint hoặc chính sách cấu hình |
| Security operations | Fraud engine, risk scoring, abuse detection | Thông tin để ra quyết định bảo mật |
| Observability | Logging, metrics, tracing, alerting | Phát hiện và điều tra lỗi |

Một dependency được coi là **không đáp ứng hợp đồng** khi xảy ra một trong các tình huống sau:

1. **Không truy cập được:** mạng phân vùng, DNS lỗi, endpoint không hoạt động, rate limit từ nhà cung cấp.
2. **Quá chậm:** phản hồi đến sau deadline của request.
3. **Trả lỗi rõ ràng:** HTTP 5xx, timeout hoặc lỗi giao thức được xác nhận.
4. **Trả dữ liệu thiếu hoặc sai định dạng:** không đủ field hoặc không qua schema validation.
5. **Trả dữ liệu hợp lệ về cú pháp nhưng không đáng tin:** chữ ký sai, phiên bản quá cũ, quyền đã bị thu hồi, checksum không khớp.
6. **Trả kết quả mâu thuẫn:** primary và replica bất đồng, hai vùng có trạng thái khác nhau.
7. **Bị nghi compromise:** hệ thống bị chiếm quyền, chứng chỉ sai, thay đổi cấu hình ngoài luồng.

**Dependency còn sống không đồng nghĩa với dependency đáng tin.** Lệnh ping thành công hoặc HTTP 200 không chứng minh kết quả authorization đúng hay dữ liệu còn đủ mới.

## 3. Phân biệt availability với các bất biến bảo mật

Một thiết kế fallback có ít nhất bốn tiêu chí độc lập:

| Thuộc tính | Câu hỏi cần giải đáp |
| --- | --- |
| Availability | Người dùng còn hoàn thành được tác vụ nào khi dependency lỗi? |
| Confidentiality | Dữ liệu hoặc bí mật có bị lộ do đường thay thế không? |
| Integrity | Trạng thái, số tiền, quyền và quan hệ dữ liệu còn đúng không? |
| Authorization | Có bằng chứng hiện hành để chủ thể thực hiện thao tác không? |

Ví dụ, hệ thống có thể tiếp tục **hiển thị danh mục sản phẩm công khai** khi search index không hoạt động, bằng cách dùng snapshot đã được duyệt. Nhưng khi không thể đánh giá quyền trên hồ sơ cá nhân, cùng một cách “trả dữ liệu gần nhất” có thể làm lộ bản ghi vừa bị thu hồi quyền.

### Bất biến không được phá vỡ

- Không cấp quyền truy cập nhạy cảm nếu chưa chứng minh điều kiện cần thiết.
- Không bỏ qua xác thực danh tính hoặc xác thực kết nối TLS chỉ để đạt uptime.
- Không ghi nhận giao dịch tài chính thành công khi chưa có bằng chứng từ hệ thống có thẩm quyền.
- Không trả dữ liệu của tenant khác khi chuyển nguồn dữ liệu.
- Không giải mã bằng khóa khác hoặc xuất secret từ nơi kém tin cậy hơn vì KMS đang lỗi.
- Không cho bản sao lỗi thời ghi đè dữ liệu mới hơn hoặc làm sống lại dữ liệu đã xóa.
- Không che giấu trạng thái pending, degraded hoặc partial bằng thông báo “thành công”.

**Ranh giới tin cậy được định nghĩa bởi kiểm chứng và chính sách**, không phải bởi việc hai dịch vụ cùng nằm trong một mạng nội bộ.

## 4. Bản đồ phụ thuộc và các điểm lỗi chung

Trước khi chọn fallback, cần vẽ **dependency graph** từ request người dùng đến các thành phần đưa ra kết quả. Ghi cả dependency có tác dụng bảo mật.

~~~mermaid
flowchart TD
    User["Người dùng"] --> API["API Gateway / Service"]
    API --> Auth["IdP / Token verification"]
    API --> Policy["Policy engine"]
    API --> DB["Primary database"]
    API --> Pay["Payment provider"]
    Policy --> Ent["Entitlement store"]
    DB --> Replica["Read replica"]
    API --> Cache["Cache / snapshot"]
    API --> Event["Outbox / queue"]
    API --> Audit["Audit pipeline"]
    Auth --> Trust["JWKS / Trust anchors"]
    Pay --> Recon["Reconciliation worker"]
~~~

Mỗi cạnh cần gắn thông tin: loại dữ liệu, quyền caller, timeout, giới hạn lỗi được phép, nguồn dự phòng, chính sách và người sở hữu.

### Đừng nhầm nhiều bản sao với tính độc lập

Hai cụm chạy ở hai vùng nhưng dùng **cùng credentials, cùng control plane hoặc cùng quyền xóa** có thể thất bại vì một nguyên nhân. Một cache được cập nhật trực tiếp từ cùng primary có thể cùng chứa dữ liệu sai. Hai payment gateway sử dụng chung tài khoản merchant có thể cùng bị khóa vì lý do chính sách.

Các câu hỏi quan trọng:

1. Fallback có phụ thuộc vào chính dịch vụ đang lỗi để khởi động hay xác thực không?
2. Credential nào có thể tắt hoặc thay đổi cả primary và fallback?
3. Khi primary bị compromise, dữ liệu sao sang fallback có còn tin được không?
4. Chuyển vùng có giữ được key, tenant policy, logging và nghĩa vụ residency không?
5. Có vòng phụ thuộc khiến recovery phải gọi đến thành phần không khả dụng?

Giảm điểm lỗi chung bằng miền quyền độc lập, cơ chế sao chép có kiểm soát, kiểm tra integrity và diễn tập tình huống mất cả control plane.

## 5. Các mẫu fallback và giới hạn của từng mẫu

| Mẫu | Cơ chế | Phù hợp | Không nên dùng khi |
| --- | --- | --- | --- |
| **Fail closed** | Từ chối hoặc tạm dừng hành động khi thiếu bằng chứng | Authorization, cấp quyền, giải mã nhạy cảm | Không cần thiết cho nội dung công khai, có thể gây gián đoạn vô ích |
| **Graceful degradation** | Tắt chức năng không thiết yếu, giữ phần cốt lõi | Recommendation, ranking, hình ảnh bổ sung | Luồng bị tắt lại là kiểm soát bắt buộc |
| **Read-only mode** | Cho xem dữ liệu được phép, dừng ghi | Trang trạng thái, một số dashboard | Quyền đọc/độ mới chưa thể xác minh |
| **Cached/signed snapshot** | Dùng dữ liệu đã xác minh với tuổi tối đa | Catalog public, cấu hình có phiên bản | Quyết định rủi ro cao cần thông tin thu hồi mới |
| **Replica failover** | Đổi sang bản sao cùng hợp đồng tin cậy | Primary DB/KMS có DR được hỗ trợ | Replica thiếu dữ liệu, policy, key hoặc chưa bắt kịp |
| **Queue and reconcile** | Ghi yêu cầu bền vững, xử lý khi dependency phục hồi | Email, webhook, giao dịch có trạng thái pending | Yêu cầu phản hồi tức thì về kết quả thật |
| **Alternate provider** | Chuyển sang nhà cung cấp được kiểm chứng trước | Dịch vụ gửi thông báo, tuyến thanh toán được hỗ trợ | Chuyển nhà cung cấp phá tuân thủ, semantics hoặc identity |
| **Manual break-glass** | Quy trình khẩn cấp với phê duyệt, quyền tạm và audit | Một số thao tác quản trị/khắc phục sự cố | Dùng làm đường vượt quyền mặc định cho mọi request |

Không có mẫu nào luôn đúng. Quyết định phụ thuộc **hành động được phép làm khi thông tin không chắc chắn**. Fallback nên giảm năng lực đúng chỗ thay vì trả một kết quả giả để API trông khỏe.

## 6. Fail closed, fail open và degraded mode

### 6.1. Fail closed cho kiểm soát an ninh

**Fail closed** nghĩa là không thực hiện hành động được bảo vệ khi hệ thống không thể xác nhận điều kiện an toàn. Ví dụ policy engine timeout: backend trả trạng thái không thể hoàn tất yêu cầu; không tự suy ra “allow”.

Fail closed cần đi kèm phản hồi hữu ích và đường phục hồi: mã yêu cầu, trạng thái rõ, retry có kiểm soát, escalation hoặc chức năng thay thế ít rủi ro. “Từ chối mãi mãi mà không ai biết” không phải vận hành tốt.

### 6.2. Vì sao fail open có thể nguy hiểm?

**Fail open** cho phép hành động dù kiểm soát xác minh thất bại. Ví dụ quyền truy cập vào kho dữ liệu được mặc định chấp thuận khi policy service không kết nối được. Kẻ tấn công có thể chủ động gây lỗi dependency để kích hoạt đường yếu hơn.

Trong một số hệ thống ít nhạy cảm, tổ chức có thể chấp nhận kết quả mặc định để bảo đảm tính sẵn sàng của nội dung công khai, nhưng đó phải là **hành vi đã được định nghĩa, kiểm thử và phê duyệt**. Không được dùng fail open để thay cho quyết định authorization hoặc xác minh giao dịch trọng yếu.

### 6.3. Degraded mode là một hợp đồng riêng

Ví dụ khi recommendation service lỗi, website vẫn hiển thị danh mục sản phẩm và chức năng tìm kiếm cơ bản. Khi fraud service lỗi, đơn hàng rủi ro cao có thể được giữ ở trạng thái pending review; không đồng nghĩa phải dừng toàn bộ hoạt động xem sản phẩm.

**Mỗi degraded mode cần quy định**:

- Tính năng nào còn được phục vụ và tính năng nào tạm khóa.
- Nguồn dữ liệu nào được tin, trong thời gian tối đa bao lâu.
- Ai được phép bật chế độ này, tự động hay cần phê duyệt.
- Quyền/giới hạn được áp dụng và thông báo nào xuất hiện cho người dùng.
- Điều kiện tự thoát, thử lại và reconciliation khi dependency phục hồi.

### Ma trận ưu tiên theo loại thao tác

| Thao tác | Khi dependency lỗi | Gợi ý chính sách |
| --- | --- | --- |
| Đọc nội dung public | Search/recommendation không khả dụng | Cho phép snapshot public đã xác thực, giới hạn staleness |
| Xem dữ liệu cá nhân | Policy hoặc tenant context không xác thực được | Từ chối có kiểm soát |
| Cấp admin | IAM/approval service timeout | Từ chối, dùng runbook break-glass nếu hợp lệ |
| Ghi đơn hàng | Notification service lỗi | Commit trạng thái nghiệp vụ nếu độc lập, xếp hàng gửi email |
| Xác nhận thanh toán | Payment API trả timeout | Đánh dấu pending/unknown, đối soát trước khi hoàn tất |
| Giải mã bằng KMS | KMS không khả dụng | Chuyển replica hợp lệ hoặc dừng thao tác cần giải mã |
| Xuất dữ liệu nhạy cảm | DLP/classification service lỗi | Dừng export cho đến khi xác minh theo chính sách |

## 7. Phân biệt trạng thái lỗi với kết quả nghiệp vụ

Một sai lầm nguy hiểm là dùng boolean mặc định false/true cho mọi dependency. Cần phân biệt ba kiểu kết quả:

1. **Permit/deny hợp lệ:** hệ thống thẩm quyền đã đánh giá và trả kết quả.
2. **Unknown/unavailable:** chưa có quyết định vì timeout, lỗi kết nối hoặc thông tin không đủ.
3. **Invalid/untrusted:** nhận kết quả không đạt kiểm tra nguồn gốc, chữ ký, schema hoặc freshness.

Đối với quyết định nhạy cảm, **unknown và invalid không thể được diễn giải như permit**.

~~~typescript
type PolicyDecision =
  | { kind: "permit"; decisionId: string; validUntil: number }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; dependency: string; retryable: boolean }
  | { kind: "invalid"; reasonCode: string };

function canPerformSensitiveAction(decision: PolicyDecision): boolean {
  return decision.kind === "permit" && decision.validUntil > Date.now();
}
~~~

Đây là mã minh họa phân biệt kết quả; trong thực tế cần kiểm tra actor, action, resource, tenant, policy version, context, chữ ký và nguồn quyết định. Một decisionId hợp lệ nhưng thuộc request hoặc tenant khác **không thể được tái sử dụng**.

## 8. Fallback contract: thỏa thuận rõ trước khi dependency sập

Mỗi dependency quan trọng cần một **fallback contract** được review cùng với API contract. Nó mô tả các trạng thái chấp nhận được và các giới hạn không được vượt.

| Thuộc tính hợp đồng | Ví dụ |
| --- | --- |
| Dependency | Catalog service / policy engine / KMS |
| Mức thiết yếu | Critical, required-for-write, optional-for-display |
| Failure signals | Timeout, 5xx, chữ ký sai, dữ liệu stale, high latency |
| Primary behavior | Gọi dependency và xác minh đáp ứng |
| Fallback allowed | Cache/replica/queue/read-only/deny theo loại tác vụ |
| Trust source | Cert, key, policy version, tenant binding, checksum |
| Data freshness bound | Tuổi tối đa cho phép trong từng tác vụ |
| Maximum exposure | Giới hạn tenant, quyền, số request, rate, duration |
| Retry and deadline | Timeout budget, backoff và max attempts |
| Recovery | Probe, reconciliation, xử lý backlog, rollback |
| Owner and audit | Nhóm sở hữu, ticket, chỉ số, người phê duyệt ngoại lệ |

Ví dụ hợp đồng giả định cho dịch vụ catalog:

~~~yaml
dependency: product-catalog
criticality: display_only
primary:
  timeout_ms: 350
  retry_attempts: 1
fallback:
  mode: signed_cached_snapshot
  max_age_seconds: 120
  allowed_classification: public
  allow_mutation: false
  on_invalid_snapshot: unavailable
security:
  require_tenant_scope: true
  do_not_cache_private_prices: true
  validate_signature_and_version: true
observability:
  alert_on_fallback_rate: true
  audit_configuration_change: true
~~~

Các giá trị 350 ms và 120 giây chỉ là ví dụ. Chúng không phải SLO mặc định và phải được đánh giá theo hệ thống thật. Nếu bảng giá khác nhau theo tenant, không được dùng cache public chung chỉ vì tên dịch vụ là catalog.

## 9. Tín hiệu lỗi: kiểm tra độ tin cậy, không chỉ trạng thái mạng

Fallback chỉ có ích nếu được kích hoạt bởi những điều kiện có thể quan sát và **không bị điều khiển tùy tiện bởi đầu vào không tin cậy**.

### Nhóm tín hiệu cần xử lý

- **Liveness:** dịch vụ có trả lời không?
- **Readiness:** dịch vụ đủ điều kiện phục vụ loại request này không?
- **Correctness:** kết quả có vượt qua schema, chữ ký, invariant và authorization không?
- **Freshness:** dữ liệu hoặc quyết định còn nằm trong cửa sổ được phép không?
- **Provenance:** kết quả đến từ đúng principal, môi trường, tenant hoặc nhà cung cấp được tin không?
- **Consistency:** có mâu thuẫn giữa primary, replica và nguồn sự thật không?

Health check trả OK không đủ. Cần synthetic transactions hoặc canary có kiểm soát để xác minh các chức năng quan trọng. Dùng canary không chứa secret thật hoặc dữ liệu nhạy cảm không cần thiết.

**Tránh phản ứng mù:** một lỗi 403 do user không có quyền không phải dấu hiệu “policy service chết” để chuyển sang fallback chấp thuận. Một lỗi chữ ký không hợp lệ cũng không phải lý do thử HTTP không xác thực.

## 10. Timeout, deadline và retry budget

Một service có thể gọi nhiều dependency nối tiếp. Nếu mỗi call timeout năm giây và retry ba lần, request có thể treo hàng chục giây, giữ tài nguyên và khuếch đại sự cố.

### Deadline lan truyền

Đặt deadline toàn request, phân bổ ngân sách cho từng dependency và dừng khi không còn thời gian. Một call con không nên có timeout dài hơn thời gian còn lại của request cha.

Ví dụ minh họa:

~~~text
Request deadline: 1200 ms
  Identity validation (local): 40 ms
  Authorization lookup: tối đa 250 ms
  Business data: tối đa 450 ms
  Serialization/response reserve: 100 ms
  Buffer: phần còn lại cho sai số hệ thống
~~~

Số liệu chỉ để giải thích cách phân bổ, không đại diện hệ thống cụ thể.

### Retry có giới hạn

1. Chỉ retry lỗi có khả năng phục hồi; không retry permission denied hoặc dữ liệu có chữ ký sai như lỗi mạng.
2. Dùng exponential backoff với jitter, tối đa số lần và tổng deadline.
3. Với POST/ghi, phải có **idempotency key** và biết tác vụ đã commit hay chưa.
4. Dùng retry budget toàn hệ thống để không gây **retry storm** khi dependency suy giảm.
5. Tôn trọng rate limit và tín hiệu quá tải từ downstream.
6. Khi deadline hết, trả trạng thái chính xác; không tự chuyển “unknown” thành “success”.

Nếu timeout xảy ra sau khi downstream đã commit nhưng trước khi client nhận response, retry ngây thơ có thể tạo giao dịch trùng. Thiết kế phải xác định trạng thái bằng idempotency key hoặc reconciliation.

## 11. Circuit breaker, bulkhead và load shedding

Ba cơ chế giúp giảm lan truyền lỗi, nhưng mỗi cơ chế có vai trò khác nhau.

| Cơ chế | Tác dụng | Bẫy thường gặp |
| --- | --- | --- |
| **Circuit breaker** | Tạm ngừng gọi downstream đang liên tục lỗi, cho thử lại hạn chế | Mở mạch rồi tự bỏ authorization |
| **Bulkhead** | Cách ly pool/thread/connection theo chức năng hoặc dependency | Một pool chung vẫn làm cạn tài nguyên toàn hệ thống |
| **Load shedding** | Từ chối công việc quá tải theo mức ưu tiên | Từ chối không công bằng hoặc làm mất tác vụ quan trọng chưa lưu bền |
| **Rate limiting** | Giới hạn tốc độ request để bảo vệ hạ tầng | Dùng rate limit như xác thực/ủy quyền |
| **Queue buffering** | Hấp thụ đợt tăng tải, làm việc bất đồng bộ | Queue vô hạn, mất thứ tự hoặc báo thành công giả |

### State machine của circuit breaker

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng
    Open --> HalfOpen: Qua khoảng chờ
    HalfOpen --> Closed: Probe đạt điều kiện
    HalfOpen --> Open: Probe thất bại
~~~

Trong **Open**, hệ thống thực hiện fallback đã định nghĩa; nếu đây là authz service và không có quyết định còn hiệu lực thì trả deny/unavailable, không tự permit. Trong **HalfOpen**, chỉ cho một số lượng probe nhỏ, tránh làm downstream quá tải ngay khi vừa phục hồi.

**Không tạo fallback cascade vô hạn:** service A lỗi → B chuyển sang C → C lại gọi A, khiến request quay vòng và làm cả hạ tầng kiệt sức. Dependency graph cần có đường hồi phục kết thúc rõ ràng.

## 12. Dùng cache hoặc snapshot: độ mới cũng là thuộc tính bảo mật

Cache có thể giúp vượt qua lỗi đọc dữ liệu, nhưng giá trị cũ có thể đã bị thu hồi, thay đổi hoặc xóa vì quyền riêng tư.

### Điều kiện cho cache fallback

1. Dữ liệu phải có phân loại rõ: public, tenant-specific, user-specific, security-critical.
2. Cache key bao gồm **ngữ cảnh cô lập** cần thiết, ví dụ tenant, resource, policy version; tránh cache poisoning và cross-tenant leak.
3. Dữ liệu được tạo bởi nguồn đáng tin, có kiểm soát integrity/provenance thích hợp.
4. Tuổi dữ liệu được đo bằng đồng hồ/metadata đáng tin và nằm dưới max staleness của tác vụ.
5. Cơ chế vô hiệu hóa khi thu hồi quyền, xóa dữ liệu hoặc đổi chính sách được tính đến.
6. Khi không đủ bằng chứng độ mới, chuyển sang chế độ kém năng lực hoặc từ chối.
7. Không dùng một cache hit như bằng chứng authorization nếu không còn ràng buộc actor/action/resource hiện hành.

### Phân biệt stale-while-revalidate với stale-forever

Với ảnh minh họa công khai, có thể cho phép hiển thị bản cũ thêm một khoảng ngắn rồi cập nhật. Với quyết định “người dùng này có quyền xóa hồ sơ khách không”, vài phút stale có thể là quá lâu nếu quyền vừa bị thu hồi.

Một số hệ thống cho phép **signed policy snapshot** có phiên bản và TTL ngắn để kiểm tra offline. Cơ chế này chỉ an toàn khi được thiết kế trước với mô hình thu hồi rõ và phạm vi phù hợp. Chữ ký chứng minh snapshot đến từ nguồn được tin tại thời điểm phát hành; **không chứng minh chính sách đó vẫn còn hiệu lực hiện tại**.

### Không làm dữ liệu đã xóa xuất hiện lại

Nếu primary chứa tombstone sau yêu cầu xóa, fallback không được đọc snapshot cũ rồi phục vụ dữ liệu đã xóa. Cần reconciliation hoặc deletion journal được bảo vệ, kiểm tra generation/epoch và chỉ mở đường đọc sau khi các quyết định xóa còn hiệu lực đã được áp dụng. Tombstone cũng cần giới hạn dữ liệu và retention phù hợp.

## 13. Fallback cho xác thực: IdP lỗi không có nghĩa “không cần đăng nhập”

Một Identity Provider có thể ngừng phục vụ login/token refresh trong khi các request đang dùng token đã cấp vẫn tới backend. Cần phân biệt **xác thực token hiện có** và **cấp phiên/quyền mới**.

### Mô hình chấp nhận được trong một số kiến trúc

Với JWT đã phát hành, backend có thể tiếp tục xác minh **cục bộ** bằng public key/JWKS được lưu có kiểm soát, nếu tất cả điều kiện cần còn hợp lệ:

- Chữ ký đạt; chỉ thuật toán được cấu hình cho phép, không tin thuật toán tự khai trong payload.
- Đúng issuer, audience, purpose và ràng buộc tenant/tài nguyên cần thiết.
- Kiểm tra exp, nbf, iat khi phù hợp và chính sách clock skew hạn chế.
- Key ID/verification key đến từ nguồn đáng tin, trong thời hạn và chính sách rotation đã đặt.
- Mô hình thu hồi: những loại phiên cần introspection trực tuyến hoặc có yêu cầu thu hồi tức thời **không thể mặc định dùng cache offline**.
- Backend vẫn áp dụng authorization độc lập; token hợp lệ không tự đồng nghĩa có quyền mọi tài nguyên.

Khi IdP lỗi, **login mới, refresh token, thay đổi MFA hoặc khôi phục tài khoản** thường cần tạm dừng hoặc dùng đường DR đã được hỗ trợ và kiểm chứng. Không cấp session “guest” mang quyền người dùng và không tắt xác minh chứng chỉ kết nối.

### Cẩn trọng với cache JWKS

Nếu khóa ký vừa bị thu hồi do compromise, dùng JWKS quá cũ có thể tiếp tục chấp nhận token giả. Cần đặt TTL, xử lý đổi khóa và cơ chế khẩn cấp theo chính sách. Một hệ thống có yêu cầu thu hồi quyền ngay lập tức không thể dựa vào khả năng xác minh chữ ký offline một cách vô hạn.

**Lỗi xác thực** và **lỗi hệ thống xác thực** phải có response khác nhau; không biến token sai chữ ký thành trạng thái cho retry qua đường yếu hơn.

## 14. Fallback cho authorization và policy engine

Đây là dependency có ảnh hưởng trực tiếp tới **bảo mật truy cập**. Nếu bộ máy chính sách không thể đưa ra quyết định, đường thay thế phải đặc biệt thận trọng.

### Hợp đồng cơ bản

~~~text
Input đáng tin:
  actor, action, resource, tenant, environment,
  policy version, authentication assurance

Result:
  PERMIT (có điều kiện)
  DENY
  UNAVAILABLE
  INVALID

Rule:
  DENY / UNAVAILABLE / INVALID => không thực hiện hành động nhạy cảm
~~~

Có thể sử dụng policy bundle được phân phối trước hoặc bản sao policy engine độc lập, nhưng vẫn cần:

- Tính toàn vẹn và phiên bản chính sách.
- Giới hạn thời gian dùng quyết định cũ, nhất là cho thao tác quản trị/xuất dữ liệu.
- Cơ chế xử lý thu hồi quyền và thay đổi trạng thái tài nguyên.
- Cách bind kết quả với actor, action, resource và tenant.
- Audit đầy đủ cả khi fallback.

**Không chấp nhận** logic như: “Nếu Policy API lỗi thì cho phép vì người dùng đã đăng nhập”, hoặc “chỉ dùng role trong JWT, bỏ điều kiện theo tài nguyên”. Hai đường có tập điều kiện khác nhau tạo ra bề mặt tấn công có thể kích hoạt bằng cách làm lỗi dependency.

### Phân loại tác vụ khi authorization suy giảm

| Tác vụ | Có thể phục vụ khi policy service lỗi? | Điều kiện |
| --- | --- | --- |
| Đọc trang public | Có | Dữ liệu thực sự công khai; không cần quyền cá nhân |
| Đọc quyền lợi hiển thị đã xác minh | Tùy | Snapshot đúng scope, TTL, semantics và revocation |
| Đọc hồ sơ PII | Thường dừng | Cần quyết định hiện hành theo quyền và tenant |
| Xuất dữ liệu nhạy cảm | Dừng | Không suy quyền từ cache không đủ tin |
| Tạo/chuyển quyền admin | Dừng hoặc break-glass riêng | Phê duyệt, MFA và JIT có kiểm toán |
| Thay đổi policy | Dừng | Cần nguồn sự thật và phê duyệt đáng tin |

## 15. KMS, secret manager và PKI: không “giải cứu” bằng việc làm lộ bí mật

Khi KMS/HSM không khả dụng, đội phát triển có thể muốn lưu khóa giải mã dài hạn trong biến môi trường hoặc cấu hình dự phòng để ứng dụng vẫn chạy. Đây là thay đổi đáng kể về ranh giới tin cậy và có thể khiến một lỗi availability trở thành rò rỉ bí mật diện rộng.

### Các phương án được cân nhắc

- Dùng khả năng replication/DR của KMS/HSM **được nhà cung cấp và chính sách hỗ trợ**, thử nghiệm trước sự cố.
- Phân tách chức năng cần giải mã với chức năng không cần giải mã; có thể chuyển tính năng phụ sang degraded mode.
- Tận dụng cache khóa dữ liệu ngắn hạn **chỉ khi** sản phẩm, chính sách, quản lý bộ nhớ, TTL, phạm vi và mô hình thu hồi cho phép; không tự nhân bản khóa gốc ra file.
- Với secret manager, dùng credential đang hợp lệ trong thời hạn đã cấp nếu chính sách cho phép, nhưng không cho credential hết hạn trở thành hợp lệ vĩnh viễn.
- Dừng cấp chứng chỉ hoặc secret mới khi nguồn cấp không đáng tin; không tắt TLS certificate validation hoặc bỏ qua certificate revocation một cách tùy tiện.

Nếu vật liệu khóa không thể xuất theo thiết kế, fallback phải giữ ranh giới đó. Một cổng giải mã “khẩn cấp” trả plaintext cho mọi ứng dụng thường làm mất chính điều kiện bảo mật mà KMS được chọn để cung cấp.

### Vòng phụ thuộc đáng lưu ý

Nếu backup KMS được mã hóa bằng khóa chỉ tồn tại trong chính KMS đã mất khả năng phục hồi, kế hoạch DR có thể không thực thi được. Cần mô hình hóa chuỗi bảo vệ khóa, nơi lưu bản sao và đường khôi phục độc lập trước khi xảy ra sự cố.

## 16. Fallback cho thanh toán, kho hàng và giao dịch nhiều bước

Một lệnh thanh toán có thể **thành công ở cổng** nhưng ứng dụng timeout trước khi nhận phản hồi. Nếu hệ thống tự đánh dấu thất bại và gửi lại một giao dịch mới, khách có thể bị trừ tiền hai lần. Nếu đánh dấu thành công dù không có bằng chứng, đơn hàng có thể được giao miễn phí.

### State machine bảo vệ tính toàn vẹn

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Submitted: Gửi request có idempotency key
    Submitted --> Paid: Có xác nhận có thẩm quyền
    Submitted --> Failed: Có kết luận từ chối rõ ràng
    Submitted --> Unknown: Timeout / mất kết quả
    Unknown --> Reconciling: Tra trạng thái theo transaction ID
    Reconciling --> Paid: Đã xác minh thành công
    Reconciling --> Failed: Đã xác minh thất bại
    Reconciling --> Unknown: Chưa đủ bằng chứng
~~~

**Unknown không phải Paid và cũng không mặc nhiên Failed.** Nếu thanh toán đang không rõ trạng thái, hệ thống nên báo “Đang xác minh thanh toán”, chưa giao hàng theo logic yêu cầu thanh toán trước, rồi đối soát qua API/webhook tin cậy.

### Nếu có payment provider dự phòng

Chuyển provider cần xem kỹ:

- Giao dịch đã được gửi sang provider chính có thể đã commit hay chưa.
- Idempotency key có cùng semantics giữa các provider không? Thường không thể giả định.
- Token thanh toán/PCI, hợp đồng merchant, phí, luật khu vực và cơ chế dispute có tương thích?
- Có thể đối soát và hoàn tiền nếu hai provider cùng xử lý?

**Không chuyển sang provider thứ hai chỉ vì provider thứ nhất timeout** khi chưa xác định trạng thái giao dịch. Tương tự, tồn kho thiếu tín hiệu nhất quán không nên tự trừ hàng ở cả hai nguồn mà không có chiến lược reservation hoặc reconciliation.

## 17. Queue-and-reconcile: giữ ý định, không giả kết quả

Một số hành động không cần hoàn tất ngay: gửi email thông báo, webhook, đồng bộ phân tích, lập báo cáo nền. Khi dependency lỗi, có thể tiếp nhận công việc bền vững và xử lý sau.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as API
    participant DB as Transaction + Outbox
    participant Q as Queue
    participant W as Worker
    participant Dep as Dependency
    U->>API: Yêu cầu tạo tác vụ
    API->>DB: Ghi ý định và outbox
    DB-->>API: Commit
    API-->>U: 202 Accepted + request ID
    DB->>Q: Publish outbox
    Q->>W: Deliver (có thể lặp)
    W->>Dep: Thực hiện theo idempotency key
    Dep-->>W: Kết quả / timeout
    W->>DB: Cập nhật trạng thái có xác minh
~~~

### Những điều kiện an toàn

1. Chỉ trả “đã tiếp nhận” khi ý định được lưu bền vững; không tuyên bố “đã gửi” hoặc “đã thanh toán”.
2. Outbox hoặc cơ chế tương đương giúp tránh tình huống database commit nhưng message bị mất.
3. Worker phải xử lý idempotent hoặc biết cách đối soát, vì message thường có thể được giao lặp.
4. Có giới hạn tuổi, số lần retry, kích thước queue và quy trình xử lý dead-letter queue.
5. Trước khi thực hiện công việc chậm, cân nhắc **kiểm tra lại quyền, consent, retention và trạng thái tài nguyên**, bởi yêu cầu có thể đã bị thu hồi trong lúc chờ.
6. Không chứa secret hoặc PII không cần thiết trong queue, DLQ và log.
7. Người dùng có API xem trạng thái, thu hồi nếu phù hợp, và thông báo khi kết quả đã xác định.

Một email hủy tài khoản hoặc xóa dữ liệu cũng là công việc nhạy cảm; không được để hàng đợi tồn tại vô hạn và quên xử lý nghĩa vụ privacy.

## 18. Fallback cho read replica, search và analytics

Đối với hệ thống đọc nhiều, replica và search có thể thay primary trong một số trường hợp. Tuy nhiên, sự **nhất quán** quyết định xem đường đó có an toàn không.

### Read-after-write và quyết định thời điểm

Nếu người dùng vừa thay đổi quyền chia sẻ, read replica trễ có thể tiếp tục trả quyền cũ. Nếu tác vụ cần read-your-writes hoặc yêu cầu thu hồi quyền tức thì, replica phải có bằng chứng đã tới version/LSN cần thiết hoặc request phải đợi/đi đến nguồn tin cậy khác.

Một catalog công khai có thể chấp nhận staleness trong giới hạn; danh sách người có quyền xuất PII thường không.

### Search index không phải nguồn sự thật về quyền

Search index có thể giữ kết quả cũ sau khi tài liệu bị xóa hoặc chuyển sang private. Trước khi trả nội dung nhạy cảm, API phải áp dụng authorization và trạng thái xóa hiện hành theo kiến trúc. Không đưa nguyên văn snippet nhạy cảm từ index chưa được lọc ra client rồi mới hỏi policy.

### Analytics và báo cáo

Fallback sang warehouse hoặc dataset phục vụ phân tích cần kiểm tra:

- Có chứa dữ liệu định danh hoặc dữ liệu của tenant khác?
- Có chính sách retention và deletion đã được áp dụng?
- Snapshot có được dùng cho mục đích hiện tại không?
- Các số liệu có được phép xem với độ trễ hiện tại không?

Kho analytics “sẵn sàng” không có nghĩa được phép thay nguồn giao dịch và trả dữ liệu cá nhân qua API production.

## 19. Thiết kế fallback cho cấu hình và feature flags

Config service hoặc feature-flag provider có thể ngừng phản hồi. Một ứng dụng có thể cần snapshot cấu hình được xác minh để tiếp tục chạy.

### Phân biệt flag tính năng và flag bảo mật

| Loại cấu hình | Fallback đề xuất |
| --- | --- |
| Giao diện tùy chọn hoặc A/B test | Giá trị mặc định được kiểm thử, không tác động quyền |
| Bật tính năng thử nghiệm | Mặc định tắt nếu không có quyết định còn hiệu lực |
| Khả năng xuất dữ liệu hoặc quyền admin | Chỉ bật khi policy hiện hành cho phép |
| Chính sách xác thực/MFA | Không tắt vì config service lỗi; cần giá trị đáng tin hoặc từ chối |
| Cấu hình trust anchor/certificate | Sử dụng bản đã xác thực, còn hiệu lực; không chấp nhận nguồn bất kỳ |
| Kill switch khẩn cấp | Có đường điều khiển độc lập, audit và hạn chế quyền |

Một snapshot cấu hình cần có version, nguồn, chữ ký/checksum nếu phù hợp, TTL và điều kiện hết hạn. Hệ thống không được dùng tùy chọn **security_disabled: true** chỉ vì không tải được config.

### Ngăn downgrade attack

Kẻ tấn công có thể gây lỗi mạng đúng lúc thay đổi policy rồi khiến service dùng cấu hình cũ yếu hơn. Cần cơ chế chống quay về version thấp không được phép, ví dụ minimum accepted policy version hoặc epoch được quản lý an toàn, song phải có kế hoạch phục hồi khi policy mới bị lỗi.

“Lấy được cấu hình từ cache” chưa đủ; cần chứng minh cấu hình ấy **được phép áp dụng ở thời điểm đó**.

## 20. Fallback sang provider khác: tương đương chức năng chưa chắc tương đương trust

Hai nhà cung cấp có thể cùng trả dữ liệu JSON nhưng khác nhau về:

- Mô hình danh tính và xác thực API.
- Chính sách quyền, isolation, encryption và lưu trú dữ liệu.
- Mức độ chính xác và nguồn gốc của kết quả.
- Retention, quyền xóa và trách nhiệm của bên xử lý thay.
- Idempotency, thứ tự xử lý và báo cáo trạng thái.
- Cơ chế revoke, audit, incident response và hợp đồng chất lượng.

**Thay thế an toàn cần được onboard trước sự cố**: review security/privacy, kiểm chứng hợp đồng dữ liệu, secret management, rate limit, runbook và test failover. Nếu nhà cung cấp dự phòng yếu hơn tiêu chuẩn tối thiểu, không nên tự động chuyển lưu lượng nhạy cảm sang đó.

Ví dụ, dịch vụ gửi email marketing có thể đổi vendor nếu đồng bộ consent và danh sách unsubscribe đúng. Nếu fallback bỏ mất danh sách từ chối nhận, hệ thống có thể vi phạm lựa chọn của người dùng và chính sách áp dụng. Với dịch vụ định danh, không thể coi hai provider là tương đương chỉ vì đều có endpoint login.

## 21. Mẫu triển khai: chính sách fallback theo loại hành động

Một implementation tốt tách **quyết định fallback** khỏi đoạn xử lý request. Không nên rải các câu “catch error rồi return true” trong code.

### Bản đồ quyết định

~~~mermaid
flowchart TD
    A["Request cần dependency"] --> B{"Đáp ứng primary hợp lệ?"}
    B -->|"Có"| C["Thực thi theo kết quả hợp lệ"]
    B -->|"Không"| D["Phân loại lỗi / trust state"]
    D --> E{"Đây là hành động bảo mật nhạy cảm?"}
    E -->|"Có"| F{"Có nguồn dự phòng đủ tin và còn hiệu lực?"}
    F -->|"Không"| G["Deny / unavailable + audit"]
    F -->|"Có"| H["Xác thực lại decision và scope"]
    H --> I{"Qua tất cả security gates?"}
    I -->|"Không"| G
    I -->|"Có"| J["Thực thi theo quyền nhỏ nhất"]
    E -->|"Không"| K{"Có degraded path đã phê duyệt?"}
    K -->|"Không"| L["Báo unavailable rõ ràng"]
    K -->|"Có"| M["Thực thi giới hạn + gắn nhãn degraded"]
    C --> N["Quan sát / đối soát"]
    J --> N
    M --> N
~~~

### Pseudocode TypeScript

~~~typescript
type VerifiedPermit = {
  kind: "permit";
  actorId: string;
  resourceId: string;
  tenantId: string;
  action: "read" | "export";
  policyVersion: number;
  expiresAtMs: number;
  provenance: "primary" | "approved-replica";
};

type AuthorizationResult =
  | VerifiedPermit
  | { kind: "deny"; reason: string }
  | { kind: "unavailable"; reason: string };

async function decideAuthorization(input: {
  actorId: string;
  resourceId: string;
  tenantId: string;
  action: "read" | "export";
}): Promise<AuthorizationResult> {
  try {
    const result = await primaryPolicyWithDeadline(input);
    if (isVerifiedDecisionForInput(result, input)) return result;
    return { kind: "unavailable", reason: "invalid-primary-result" };
  } catch (error) {
    if (!isTransientDependencyFailure(error)) {
      return { kind: "unavailable", reason: "invalid-policy-response" };
    }
  }

  // Export nhạy cảm yêu cầu quyết định hiện hành từ nguồn thẩm quyền.
  if (input.action === "export") {
    return { kind: "unavailable", reason: "live-policy-required" };
  }

  // Chỉ dùng replica đã được kiểm chứng, còn hiệu lực và đúng scope.
  const fallback = await readApprovedDecisionReplica(input);
  if (
    fallback?.kind === "permit" &&
    fallback.expiresAtMs > Date.now() &&
    fallback.provenance === "approved-replica" &&
    isVerifiedDecisionForInput(fallback, input) &&
    isPolicyVersionAcceptable(fallback.policyVersion)
  ) {
    return fallback;
  }

  return { kind: "unavailable", reason: "no-trusted-fallback" };
}
~~~

Đây là **pseudocode kiến trúc**, chưa phải code production. Những hàm xác minh phải kiểm tra chữ ký hoặc nguồn tin cậy, phiên bản, actor/action/resource/tenant, thời hạn, trạng thái thu hồi và policy chuyên biệt. Không được cho phép read fallback đối với PII hoặc tài nguyên nhạy cảm chỉ vì action có tên “read”; phân loại dữ liệu cũng phải là điều kiện quyết định.

### Định nghĩa các trạng thái HTTP cho người dùng

Không nên trả 200 cùng dữ liệu trống nếu đó là lỗi authorization hoặc dữ liệu chưa thể lấy. Tùy hợp đồng API, có thể dùng:

- 403 khi quyết định được xác minh là người dùng không được phép.
- 503 hoặc mã lỗi miền nghiệp vụ khi dependency cần thiết tạm thời không khả dụng.
- 202 và request ID khi một công việc bất đồng bộ đã được **ghi nhận bền vững**.
- Trạng thái degraded và tuổi dữ liệu khi hiển thị snapshot có thể chấp nhận.

Không tiết lộ thông tin nhạy cảm như sự tồn tại của account/tenant hoặc nội dung policy nội bộ qua thông báo lỗi.

## 22. Bảo vệ circuit breaker và cơ chế chuyển chế độ khỏi bị lạm dụng

Một fallback dễ bị kích hoạt có thể tạo **đường tấn công có điều kiện**. Ví dụ attacker gửi lượng lớn request khiến policy engine timeout, rồi khai thác đường cache yếu hơn; hoặc giả mạo health signal khiến hệ thống chuyển sang một provider thiếu bảo vệ.

Biện pháp:

1. Tách tín hiệu lỗi kỹ thuật khỏi lỗi nghiệp vụ (403/invalid signature không phải lý do failover).
2. Ngưỡng circuit breaker theo dependency và hoạt động được kiểm thử, tránh một khách hàng làm ảnh hưởng toàn bộ tenant khác.
3. Giới hạn quyền bật/tắt fallback, feature flag và kill switch; audit mọi thay đổi.
4. Không cho client gửi tham số force_fallback hoặc debug_unsecured trong môi trường production.
5. Thực thi security gates ở cả primary và fallback tại backend.
6. Giới hạn thời gian degraded mode và có cảnh báo khi kéo dài bất thường.
7. Không vô hiệu rate limiting, credential validation hoặc audit vì hệ thống đang quá tải.
8. Kiểm tra việc trở lại primary không làm ghi đè quyết định mới hơn hoặc tạo duplicate.

### Chú ý lỗi lan truyền

Khi nhiều service cùng fallback sang một database hoặc một provider, hệ thống dự phòng có thể quá tải. Cần capacity planning, quota, bulkhead và chính sách ưu tiên; **đừng mặc định vùng dự phòng có sức chứa bằng vùng chính**.

## 23. Observability: biết đang phục vụ bằng đường nào

Nếu không đo được fallback đang hoạt động, một đường suy giảm có thể trở thành chế độ vận hành vĩnh viễn, gây nợ kỹ thuật và rủi ro bảo mật.

| Chỉ số/tín hiệu | Ý nghĩa |
| --- | --- |
| Dependency health theo loại lỗi | Phân biệt timeout, 5xx, invalid/expired, policy deny |
| Fallback activation rate | Tỷ lệ request chuyển sang nguồn thay thế |
| Degraded duration | Thời gian ở trạng thái suy giảm, vượt ngưỡng |
| Result provenance | Dữ liệu/quyết định đến từ primary, replica hay cache |
| Staleness distribution | Độ tuổi dữ liệu/decision so với max cho phép |
| Unauthorized access canary | Kiểm tra quyền trái phép vẫn bị chặn trong sự cố |
| Reconciliation backlog | Số công việc pending/unknown, độ trễ đối soát |
| Duplicate/idempotency conflicts | Số retry tạo trạng thái bất định hoặc xung đột |
| Circuit breaker state | Closed/open/half-open và lý do chuyển |
| Sensitive operation denied | Các thao tác cần policy bị dừng an toàn |
| Manual break-glass usage | Ai bật, phê duyệt, phạm vi, thời điểm hết quyền |

### Log và audit theo cách an toàn

- Ghi correlation ID, dependency, loại lỗi, mode và policy version.
- Ghi mã lý do và trạng thái quyết định, không ghi token, secret hoặc dữ liệu PII không cần thiết.
- Có thể dùng tenant reference nội bộ nếu thực sự cần để điều tra, với quyền và retention tương ứng.
- Phân biệt **request đã nhận** với **hành động đã hoàn tất**.
- Ghi sự kiện chuyển chế độ và sự kiện phục hồi để postmortem có bằng chứng.

Giám sát cần phân biệt: hệ thống có hoạt động tốt về latency nhưng lại từ chối quá nhiều giao dịch hợp lệ; hoặc latency đẹp nhưng bỏ qua chính sách. **Đo cả availability lẫn security/integrity**, không chỉ uptime.

## 24. Kiểm thử sự cố và fault injection

Fallback chỉ được coi là sẵn sàng khi có bằng chứng từ thử nghiệm. Không đủ nếu code chứa một nhánh catch chưa từng chạy trong điều kiện thực tế.

### Các kịch bản kiểm thử cần có

1. Dependency mất mạng, DNS lỗi hoặc kết nối bị reset.
2. Downstream trả lỗi 5xx hoặc rate limit trong thời gian dài.
3. Timeout sau khi giao dịch đã commit, không nhận được phản hồi.
4. Service trả 200 nhưng body sai schema, sai chữ ký hoặc sai tenant.
5. Cache còn dữ liệu nhưng quá hạn hoặc liên quan quyền đã bị revoke.
6. Primary và replica không nhất quán; một vùng có dữ liệu stale.
7. IdP không thể cấp token nhưng request còn JWT đã phát hành.
8. Policy engine lỗi trong lúc thao tác cấp admin hoặc export PII.
9. KMS không thể decrypt nhưng dịch vụ danh mục public vẫn hoạt động.
10. Queue bị đầy, worker restart, message duplicate/out-of-order và DLQ quá tải.
11. Circuit breaker đóng/mở liên tục do traffic không ổn định.
12. Nhà cung cấp chính bị nghi compromise; không chỉ bị outage thông thường.
13. Restore từ backup làm dữ liệu bị xóa xuất hiện lại.
14. Kẻ tấn công chủ động tạo tải để ép kích hoạt đường fallback.

### Bất biến kiểm thử

| Kiểm thử | Kết quả phải được chứng minh |
| --- | --- |
| Authz timeout | Không có request vượt quyền thành công |
| JWT/JWKS stale | Token sai chữ ký, hết hạn, sai issuer/audience bị từ chối |
| KMS outage | Không có khóa plaintext bị xuất sang nơi yếu hơn |
| Payment timeout | Đơn hàng không tự thành Paid nếu chưa có xác nhận |
| Cache failover | Không có cross-tenant leakage hoặc data resurrection |
| Queue retry | Không phát sinh thanh toán/trừ kho/ghi bản ghi trùng |
| Provider switch | Không vi phạm retention, consent, policy hoặc hợp đồng dữ liệu |
| Recovery to primary | Không ghi đè phiên bản dữ liệu mới hơn |

Nên dùng fault injection có kiểm soát tại staging hoặc canary có giới hạn, kết hợp dữ liệu giả lập. Thử nghiệm trên production nhạy cảm cần kế hoạch, điều kiện dừng và quyền triển khai phù hợp; không được tự tạo outage lớn chỉ để đo resilience.

## 25. Runbook xử lý sự cố dependency

Một runbook cần trả lời **được phép tiếp tục làm gì**, **điều gì phải dừng** và **khi nào quay lại bình thường**.

### Bước 1 — Xác định dependency và phạm vi

Ghi incident ID, loại lỗi (unavailable/invalid/stale/compromised), dịch vụ và tenant bị ảnh hưởng. Xác định dependency thuộc đường **authn/authz/crypto**, dữ liệu nghiệp vụ hay tính năng không trọng yếu.

**Đầu ra:** phân loại nguy cơ, người chịu trách nhiệm và danh sách hành động cần bảo vệ.

### Bước 2 — Khoanh vùng và bảo toàn ranh giới tin cậy

Giới hạn traffic đến dependency lỗi bằng deadline, circuit breaker, bulkhead. Nếu nghi compromise, vô hiệu đường dữ liệu không đáng tin và bảo toàn bằng chứng; không tự chuyển sang bản sao có cùng nguồn nhiễm.

**Đầu ra:** lỗi không tiếp tục lan rộng; chưa có đường bypass được mở.

### Bước 3 — Áp fallback theo hợp đồng

Kích hoạt chế độ đã phê duyệt: read-only, signed snapshot, queue-and-reconcile, trusted replica hoặc deny. Gắn nhãn degraded, hạn chế quyền, scope, tuổi dữ liệu và thời gian.

**Đầu ra:** danh sách tính năng còn dùng được và các giới hạn được công bố.

### Bước 4 — Giám sát và bảo vệ tính toàn vẹn

Theo dõi authorization canary, staleness, queue backlog, lỗi thanh toán không rõ trạng thái, replication lag, audit và hiện tượng retry storm. Tạm dừng hoặc thu hẹp phạm vi nếu có dấu hiệu vi phạm bất biến.

**Đầu ra:** bằng chứng hệ thống hoạt động trong giới hạn an toàn.

### Bước 5 — Phục hồi dependency và đối soát

Xác minh integrity, certificate/trust anchor, policy version và trạng thái primary trước khi đưa traffic trở lại. Chạy reconciliation cho queue, payment, inventory, dữ liệu cache và các bản ghi xử lý bất đồng bộ. Không cho nguồn cũ ghi đè dữ liệu mới.

**Đầu ra:** dịch vụ phục hồi đúng semantics, backlog được xử lý có kiểm chứng.

### Bước 6 — Đóng chế độ và hậu kiểm

Tắt đường khẩn cấp, thu hồi quyền tạm, xóa credential/feature flag không còn cần, ghi audit, cập nhật tài liệu và bài test. Nếu từng có khả năng truy cập sai, cần điều tra tác động; trả HTTP 200 trở lại không đồng nghĩa sự cố đã được giải quyết hoàn toàn.

**Đầu ra:** đường dự phòng trở về trạng thái sẵn sàng, rủi ro tồn dư có chủ và thời hạn xử lý.

## 26. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Thiết kế thay thế |
| --- | --- | --- |
| Policy engine timeout → allow | Người dùng có thể vượt quyền | Deny/unavailable hoặc policy replica còn hiệu lực, đúng scope |
| Bỏ qua xác minh TLS khi chuyển endpoint | Dễ MITM, lộ token và dữ liệu | Kênh được kiểm chứng bằng trust anchor đúng |
| Cache key không có tenant | Rò dữ liệu giữa khách hàng | Scope cache theo tenant và authorization |
| Dùng JWT hết hạn vì IdP lỗi | Cho phép phiên không còn hợp lệ | TTL và trust policy, dừng thao tác cần xác thực mới |
| Phục vụ PII từ snapshot cũ | Hiển thị dữ liệu đã bị thu hồi hoặc xóa | Kiểm tra freshness/revocation và restore gating |
| Payment timeout → Paid | Giao hàng thiếu bằng chứng thu tiền | Unknown/pending + idempotent reconciliation |
| Retry POST vô hạn | Giao dịch trùng và quá tải | Retry budget, idempotency key, status lookup |
| Hai provider dùng idempotency key với semantics khác | Có thể tạo hai giao dịch | Kiểm tra trạng thái provider chính trước khi failover |
| Hết KMS → lưu master key plaintext trong config | Mất ranh giới bảo vệ khóa | DR/replica hợp lệ hoặc dừng giải mã |
| Circuit breaker mở → tắt authz | Kẻ tấn công cố tình tạo outage để vượt kiểm soát | Fallback giữ nguyên security gate |
| Backup/replica chung quyền xóa | Một sự cố phá cả primary và fallback | Miền quản trị độc lập, restore test |
| Degraded mode không hết hạn | Đường yếu trở thành trạng thái thường trực | TTL, alert, tự thoát và review |
| Queue ACK khi vừa nhận message | Báo hoàn tất sai | Durable outbox, trạng thái pending và completion contract |
| Tắt audit để giảm latency | Mất khả năng điều tra sự cố | Audit tối thiểu, bền vững và có quy trình xử lý overload |
| Fallback API trả 200 với dữ liệu giả | Sai semantics, che lỗi và gây ra quyết định sai | Status rõ, partial/degraded có điều kiện |
| Không kiểm tra dữ liệu khi chuyển replica | Rò cross-tenant, đọc trạng thái stale | Provenance, epoch/LSN, consistency validation |

## 27. Tình huống ứng dụng A — Authorization service mất kết nối

**Bối cảnh:** Một SaaS đa tenant quản lý hóa đơn dùng policy engine trung tâm. Hệ thống phát hiện policy engine timeout; người dùng vẫn có access token hợp lệ và muốn tải CSV chứa dữ liệu tài chính.

**Thiết kế sai:** bắt exception rồi cho phép export nếu user đã đăng nhập. Điều này biến lỗi dependency thành quyền xuất dữ liệu, bỏ qua điều kiện theo tenant và phân loại.

**Thiết kế được cân nhắc:**

1. Xác thực token theo quy tắc còn hiệu lực; không thay thế authorization bằng authentication.
2. Đối với export PII/tài chính, yêu cầu policy hiện hành, thiếu thì trả unavailable theo hợp đồng.
3. Cho tiếp tục đọc trang public hoặc trang hướng dẫn không phụ thuộc quyền nhạy cảm.
4. Nếu có policy replica được phê duyệt, giới hạn loại action được sử dụng và yêu cầu TTL, scope, phiên bản, revocation hợp lệ.
5. Ghi audit và alert khi tỷ lệ bị từ chối vì unavailable vượt ngưỡng, có runbook phục hồi.

**Câu hỏi kiểm tra:** một chủ thể vừa bị thu hồi quyền trước outage có thể export không? Nếu câu trả lời phụ thuộc cache và không chứng minh được trạng thái thu hồi, phương án đó không đủ an toàn cho export.

## 28. Tình huống ứng dụng B — Cổng thanh toán trả timeout

**Bối cảnh:** Người mua gửi thanh toán, phía provider có thể đã xử lý nhưng API của cửa hàng không nhận được kết quả.

**Thiết kế sai:** gọi lại không có idempotency hoặc gửi sang nhà cung cấp khác ngay, rồi báo “Thanh toán thành công” cho đơn hàng.

**Thiết kế phù hợp:**

1. Ghi payment attempt và idempotency key bền vững.
2. Trả trạng thái pending/unknown cùng request ID, không cấp hàng khi chưa có bằng chứng.
3. Dùng status lookup/webhook có xác thực để đối soát giao dịch đã gửi.
4. Nếu chưa xác định được kết quả, giữ trạng thái và escalation theo thời hạn đã công bố.
5. Chỉ xem xét provider khác khi đã xác định không gây giao dịch trùng và đáp ứng hợp đồng tin cậy, thanh toán và compliance.

**Câu hỏi kiểm tra:** nếu người dùng refresh trang mười lần, có phát sinh mười giao dịch không? Thiết kế đúng phải kiểm soát idempotency end-to-end.

## 29. Tình huống ứng dụng C — Cache công khai và dữ liệu cá nhân

**Bối cảnh:** Dịch vụ sản phẩm có cache danh mục công khai và trang giá riêng cho doanh nghiệp theo hợp đồng. Database chính gặp sự cố; có đề xuất đọc toàn bộ từ cùng một cache global.

**Rủi ro:** giá và điều khoản có thể phụ thuộc tenant, quyền và thời gian; cache toàn cục có thể lộ dữ liệu đối tác. Một bản ghi đã xóa cũng có thể xuất hiện lại.

**Thiết kế phù hợp:**

1. Chỉ cho phép cache public với dữ liệu đã được phân loại public và giới hạn tuổi.
2. Cache tenant-specific phải có cache key và authorization phù hợp.
3. Khi không xác minh được chính sách/độ mới của dữ liệu riêng, tạm dừng tính năng đó.
4. Bảo vệ cập nhật cache khỏi poisoning và kiểm tra provenance.
5. Khi primary phục hồi, invalidate/reconcile, không đẩy phiên bản cũ lên nguồn sự thật.

**Câu hỏi kiểm tra:** một URL của tenant A có thể được lấy từ cache tenant B chỉ vì cùng product_id không?

## 30. Bài tập thiết kế tổng hợp

### Đề bài

Một nền tảng đặt phòng có các dependency:

- IdP để cấp token đăng nhập.
- Policy service để xác định quyền truy cập hồ sơ khách hàng.
- Inventory service để giữ chỗ phòng.
- Payment provider để xác nhận giao dịch.
- Search index và recommendation service để gợi ý khách sạn.
- Queue để gửi email, webhook và đồng bộ báo cáo.
- KMS để giải mã hồ sơ cá nhân.

Khi một vùng cloud bị lỗi, policy service và KMS chính không phản hồi; search cũng chậm, nhưng inventory và payment vẫn hoạt động. Một nhóm đề xuất cho tất cả request dùng token đã đăng nhập mà không cần policy, dùng khóa giải mã “khẩn cấp” đặt sẵn trong biến môi trường, bỏ recommendation và trả 200 để tránh tăng tỷ lệ lỗi.

### Yêu cầu

1. Phân loại những dependency và thao tác có thể **degrade**, **fail closed**, **queue** hoặc **failover**.
2. Viết năm bất biến bảo mật cần giữ trong outage.
3. Chỉ ra lỗi trong phương án đề xuất và một thiết kế thay thế.
4. Định nghĩa tín hiệu, giới hạn kích hoạt fallback và đường phục hồi.
5. Chọn các kịch bản fault injection để xác minh cả availability lẫn security.

### Gợi ý lời giải

| Thành phần | Chế độ được cân nhắc | Điều kiện bảo mật |
| --- | --- | --- |
| Recommendation | Bỏ qua, vẫn cho tìm kiếm cơ bản | Không ảnh hưởng quyền hoặc trạng thái giao dịch |
| Search | Trả danh mục công khai từ cache có TTL | Không dùng index chưa qua authorization để trả PII |
| IdP | Xác minh token hiện có theo chính sách offline có hạn | Không cấp phiên mới bằng đường kém tin, không chấp nhận token hết hạn |
| Policy | Dừng thao tác nhạy cảm hoặc dùng policy replica đã chứng minh | Không mặc định allow, bảo vệ tenant và revocation |
| KMS | DR/replica hợp lệ; nếu không có thì dừng chức năng giải mã | Không xuất master key hoặc tắt kiểm soát crypto |
| Inventory | Có thể tiếp tục với reservation idempotent | Không tạo booking trùng, trạng thái nhất quán |
| Payment | Duy trì xử lý đã xác nhận, timeout → pending | Không tự biến unknown thành paid |
| Notification | Queue-and-reconcile | Có durable outbox, giới hạn backlog và tránh gửi trùng |

**Bất biến:** không lộ hồ sơ khách khi thiếu policy hoặc KMS hợp lệ; không cấp quyền ngoài tenant; không giao dịch thanh toán hai lần; không xác nhận phòng khi chưa có reservation; không sử dụng dữ liệu stale đã thu hồi hoặc bị xóa.

**Thiết kế:** tính năng public không trọng yếu tiếp tục với cache hợp lệ; trang hồ sơ cá nhân trở thành unavailable theo chính sách nếu không có đường trust đáp ứng; không sử dụng khóa khẩn cấp không được quản lý; luồng đặt phòng ghi trạng thái theo nguồn thẩm quyền, notification xếp hàng và hiển thị “Đang xử lý” đúng thực tế.

**Kiểm thử:** gây timeout policy và KMS, thử token hợp lệ/hết hạn/sai tenant, mô phỏng payment đã commit nhưng timeout, làm cache quá hạn, phát lại queue message, ép circuit breaker mở, đo số request hợp lệ được hoàn thành và mọi hành động bị chặn đúng.

### Tiêu chí đánh giá

Một lời giải tốt không đặt mục tiêu “tất cả API luôn trả 200”. Nó nêu rõ **tính năng nào bị giảm**, vì sao giảm an toàn, **bất biến nào vẫn được cưỡng chế**, người dùng nhìn thấy trạng thái gì và cách đối soát để quay về chế độ bình thường. Giải pháp cũng phải xem xét sự cố chung nguồn và thao tác tấn công có chủ ý nhằm kích hoạt fallback.

## 31. Checklist review kiến trúc và triển khai

- [ ] Có dependency graph và danh sách ranh giới tin cậy, bao gồm control plane và dữ liệu.
- [ ] Đã phân loại critical/optional, loại lỗi và chủ sở hữu của từng dependency.
- [ ] Có các bất biến confidentiality, integrity, authentication, authorization và privacy.
- [ ] Mọi fallback đều có điều kiện kích hoạt, nguồn tin cậy, scope và thời hạn rõ.
- [ ] Khi thiếu quyết định authz hoặc tính hợp lệ của khóa, hành động nhạy cảm bị từ chối an toàn.
- [ ] Không có TLS bypass, token vô hạn hoặc secret plaintext trong đường dự phòng.
- [ ] Cache/replica được kiểm tra provenance, key đúng tenant, max staleness và revocation.
- [ ] Không chuyển unknown payment thành paid; retry có idempotency và đối soát.
- [ ] Queue bền vững, có retry budget, DLQ được bảo vệ và trạng thái theo dõi.
- [ ] Timeout, deadline, circuit breaker, bulkhead và rate limiting không khuếch đại lỗi.
- [ ] Dependency lỗi do trả dữ liệu sai/chữ ký sai được phân biệt với 5xx/timeout.
- [ ] Provider dự phòng được review về privacy, encryption, compliance và hợp đồng semantics.
- [ ] Cơ chế degraded mode, feature flag và break-glass có quyền tạm, audit và expiration.
- [ ] Trở lại primary cần kiểm tra integrity, phiên bản, reconciliation và dữ liệu bị xóa.
- [ ] Đã thiết kế alert, SLO, canary quyền và dashboard theo dõi degraded state.
- [ ] Đã diễn tập mất dịch vụ, stale replica, compromised response và attacker-induced failure.
- [ ] Runbook có điều kiện dừng, người quyết định, bằng chứng và hậu kiểm.
- [ ] Mọi fallback tạm có kế hoạch thu hồi để không giữ thêm bề mặt tấn công lâu dài.

## 32. Kết luận

**Thiết kế thay thế khi dependency lỗi** là khả năng duy trì những phần có thể tiếp tục vận hành an toàn, đồng thời bảo vệ các quyết định không thể đưa ra khi mất nguồn tin cậy. Cần tách sự cố availability khỏi sự cố integrity, xác thực và phân quyền; xác định degraded mode theo từng tác vụ; chuẩn bị cache/replica/queue/failover có hợp đồng; và từ chối có kiểm soát khi thiếu bằng chứng cho hành động nhạy cảm.

Một kiến trúc bền vững không hỏi duy nhất “dependency chết thì trả gì?” mà hỏi: **Điều gì còn có thể được chứng minh là đúng? Ai được phép làm gì khi bằng chứng thiếu? Dữ liệu thay thế đến từ đâu, còn hiệu lực đến khi nào, và hệ thống làm sao phục hồi mà không tạo quyền hoặc giao dịch sai?** Trả lời được các câu hỏi ấy bằng chính sách, kiểm thử và audit giúp fallback tăng resilience mà không làm suy giảm security.
