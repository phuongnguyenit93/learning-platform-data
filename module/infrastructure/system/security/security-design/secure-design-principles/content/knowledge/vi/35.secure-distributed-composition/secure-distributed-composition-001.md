# Compose nhiều service mà vẫn an toàn

Một hệ thống phân tán thường được tạo nên từ nhiều API, microservice, queue, worker, cơ sở dữ liệu, công cụ nhận dạng và dịch vụ bên thứ ba. Mỗi thành phần có thể **được xây dựng và kiểm thử an toàn khi đứng riêng**, nhưng điều đó **không tự chứng minh toàn bộ hệ thống an toàn khi phối hợp**. Một gateway xác thực đúng token vẫn có thể chuyển sai danh tính; một service chỉ cho đọc dữ liệu tenant của mình vẫn có thể trở thành công cụ để service khác truy xuất chéo tenant; một workflow thanh toán có thể trừ tiền hai lần khi queue phát lại message.

**Compose nhiều service mà vẫn an toàn** là thiết kế các thành phần, hợp đồng giao tiếp, luồng danh tính, phân quyền, trạng thái nghiệp vụ và hành vi lỗi sao cho **những bất biến bảo mật của toàn hệ thống vẫn đúng xuyên qua mọi service và thời điểm xử lý**. Tính an toàn không nằm riêng trong từng service mà còn nằm ở **đường nối giữa chúng**.

Trong chương **Secure distributed composition** của module **Secure Design Principles**, chủ đề này vận dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi bảo vệ hệ thống**; thực hành xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá lựa chọn kiến trúc trước khi triển khai.

> **Nguyên tắc trọng tâm:** không suy luận “toàn hệ thống an toàn” chỉ từ việc “mọi service đều xác thực”. Với mỗi hành động xuyên service, phải chứng minh **ai yêu cầu, ai thực thi, quyền nào được sử dụng, dữ liệu nào được chạm tới, trạng thái nào được commit và điều gì xảy ra khi một mắt xích lỗi**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **compositional security** và lý do các bảo đảm cục bộ không tự động trở thành bảo đảm end-to-end.
2. Vẽ trust boundary và data flow cho chuỗi service, xác định nơi xác thực danh tính, cấp quyền và phát sinh side effect.
3. Phân biệt **end-user identity**, **workload identity** và **delegated identity/on-behalf-of**; không tin metadata hay header tự khai.
4. Thiết kế kiểm tra authorization theo **principal – action – resource – context** tại từng điểm thực thi.
5. Xử lý an toàn các workflow bất đồng bộ với **idempotency, chống replay, outbox, state machine, saga/compensation và audit**.
6. Quy định hành vi khi IdP, PDP, queue, cache, service phụ thuộc hoặc vùng triển khai bị lỗi, không mở rộng quyền vì lý do khôi phục.
7. Review kiến trúc và kiểm thử end-to-end khi kết hợp nhiều service, kể cả request giả mạo, mất kết nối, cạnh tranh đồng thời và thay đổi phiên bản.

## 1. Bài toán bảo mật xuất hiện tại điểm giao giữa các service

Xét một ứng dụng đặt hàng gồm:

- `API Gateway`: tiếp nhận request của người dùng.
- `Order Service`: tạo và thay trạng thái đơn.
- `Inventory Service`: giữ và giải phóng tồn kho.
- `Payment Service`: tạo yêu cầu thu tiền.
- `Shipping Service`: tiếp nhận lệnh giao hàng.
- `Event Broker` và các worker: chạy các bước bất đồng bộ.

Mỗi service đều yêu cầu xác thực. Tuy vậy, những câu hỏi sau vẫn chưa có lời giải:

- Token của người dùng dành cho `Order Service` có được phép gửi nguyên sang `Payment Service` không?
- Nếu `Order Service` nhận `tenantId` từ client rồi truyền xuống, `Inventory Service` có thể tin trường ấy không?
- Khi `Payment Service` timeout, retry có thể dẫn đến **hai giao dịch thu tiền** không?
- Một worker nhận lệnh hủy đơn sau khi giao hàng đã khởi tạo có được phép thực thi không?
- Khi người dùng bị thu hồi quyền giữa lúc job chờ, service nào phải kiểm tra quyền hiện hành?
- Nếu một service bị chiếm quyền, liệu nó có thể giả làm service khác hoặc yêu cầu tải dữ liệu ngoài phạm vi?

Các vấn đề này là **rủi ro do phối hợp** (*composition risks*), không chỉ lỗi lập trình trong một service.

### 1.1. Mô hình luồng và ranh giới tin cậy

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"] --> G["API Gateway"]
    G --> O["Order Service / PEP"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    O --> Q["Broker / Queue"]
    Q --> W["Shipping Worker"]
    W --> S["Shipping Service"]
    O --> DB1[("Order DB")]
    I --> DB2[("Inventory DB")]
    P --> DB3[("Payment DB")]
    O --> A[("Audit / Outbox")]
    W --> A
```

Các đường mũi tên chỉ mô tả quan hệ gọi và trao đổi dữ liệu, **không mang nghĩa tin cậy mặc định**. Cần xác thực caller và kiểm tra quyền trong từng quan hệ. Broker hoặc mạng nội bộ là một thành phần hạ tầng, không phải bằng chứng rằng nội dung message hoặc lệnh nghiệp vụ luôn hợp lệ.

### 1.2. An toàn thành phần khác với an toàn khi ghép

| Bảo đảm của thành phần | Điều chưa được chứng minh khi ghép |
|---|---|
| Gateway xác minh chữ ký JWT | Service đích có nhận đúng audience, tenant và subject không? |
| Order API kiểm tra quyền tạo đơn | Payment Service có chỉ thu tiền cho đơn được phép và trạng thái hợp lệ không? |
| Queue yêu cầu đăng nhập để publish | Producer được phép phát **loại event** và **resource scope** ấy không? |
| Database hỗ trợ transaction | Nhiều database cùng commit hoặc rollback theo nghiệp vụ hay không? |
| Worker có retry | Retry không tạo nhiều side effect trái dự kiến hay không? |
| Network sử dụng TLS/mTLS | Caller có đúng quyền gọi action cụ thể trên resource cụ thể không? |
| Mỗi service có log | Có nối được actor, decision, commit và tác động cuối mà không ghi lộ secret không? |

Muốn đảm bảo end-to-end, phải **xác định bất biến xuyên hệ thống** và kiểm thử chúng qua những đường đi thực tế.

## 2. Những bất biến bảo mật cấp hệ thống

Một **security invariant** là điều kiện cần giữ đúng dù một request đi qua bao nhiêu service, bị retry bao nhiêu lần hoặc được thực thi vào thời điểm nào.

Ví dụ:

1. **Tenant isolation:** principal thuộc tenant A không được xem hoặc thay đổi dữ liệu tenant B nếu không có ủy quyền hợp lệ và được kiểm chứng.
2. **Least privilege:** không service nào sử dụng credential hoặc quyền vượt quá nhiệm vụ được giao.
3. **Authenticated provenance:** một message nhạy cảm phải có nguồn phát được xác thực và gắn với lệnh có căn cứ.
4. **Authorized transition:** trạng thái đơn hàng hoặc giao dịch chỉ thay đổi qua transition hợp lệ theo quyền và phiên bản hiện tại.
5. **No replayed effect:** cùng một lệnh thanh toán đã xử lý không được tạo thêm lần thu tiền ngoài nghiệp vụ.
6. **No unauthorized fallback:** mất PDP, IdP hoặc cache không được biến thành cho phép xuất dữ liệu hay cấp quyền admin.
7. **Audit completeness:** mọi commit nhạy cảm được liên kết với bằng chứng bền vững theo chính sách.
8. **Secret containment:** không có raw token, cookie, khóa hoặc mật khẩu bị đưa vào queue, log hay hệ thống quan sát ngoài phạm vi.

### 2.1. Đặt invariant đúng mức

| Diễn đạt yếu | Diễn đạt có thể kiểm chứng |
|---|---|
| “Microservice phải an toàn.” | “Không đường API/worker nào đọc được hàng của tenant B bằng principal tenant A.” |
| “Thanh toán có retry an toàn.” | “Tất cả attempt có cùng payment intent và idempotency scope chỉ tạo tối đa một kết quả thu tiền hợp lệ.” |
| “Đã có kiểm tra quyền.” | “Mọi thao tác ghi gọi PEP với principal, action, resource và state đã xác minh trước commit.” |
| “Message có nguồn đáng tin.” | “Consumer từ chối producer ngoài allowlist cho event type, tenant và resource scope được cấp.” |
| “Hệ thống fail closed.” | “Khi PDP không sẵn sàng, lệnh đổi hạn mức bị từ chối; việc hiển thị dữ liệu công khai được phục vụ theo policy sẵn có.” |

Một invariant phải có **điểm kiểm tra** và **oracle** (nguồn chứng minh đúng/sai) rõ: trạng thái DB, authorization decision, token verifier, event/outbox, quyền truy cập storage hoặc kết quả thực tế từ đối tác.

## 3. Trust boundary trong kiến trúc phân tán

**Trust boundary** là nơi dữ liệu hoặc yêu cầu chuyển từ miền có đặc tính tin cậy này sang miền khác. Ranh giới không chỉ ở Internet → Gateway; có thể nằm giữa service và service, giữa API và worker, giữa tenant, tài khoản cloud, namespace cluster, vùng triển khai hoặc hệ thống vendor.

### 3.1. Ba loại niềm tin không thể đánh đồng

| Niềm tin | Ví dụ | Không đồng nghĩa với |
|---|---|---|
| **Identity trust** | mTLS hoặc workload token chứng minh `service-A` gọi | Service A được sửa mọi dữ liệu |
| **Authorization trust** | Policy cho service A gọi `inventory.reserve` | Nội dung payload đúng hay state transition hợp lệ |
| **Data/provenance trust** | Lệnh tham chiếu order đã xác minh và version đúng | Dịch vụ đích không cần validate lại |

Không được suy luận `internal network = trusted actor`. Một pod lỗi, tài khoản service bị lộ hoặc SSRF có thể tạo lưu lượng “nội bộ” nhưng không có quyền nghiệp vụ.

### 3.2. Bảng review ranh giới

| Ranh giới | Dữ liệu đi qua | Điều phải kiểm tra |
|---|---|---|
| Client → Gateway | Cookie/token, route, body, header | Authn, request validation, size/quota, chống CSRF khi phù hợp |
| Gateway → Domain API | Principal, action, correlation | Audience cho API, nguồn principal, quyền tại domain |
| Domain API → Domain API | Workload identity và request nghiệp vụ | Xác thực service, action scope, resource ownership |
| API → Broker | Event, causation/job reference | Producer identity, topic/event type, schema, partition/tenant |
| Broker → Consumer | Message có thể phát lại/đến trễ | Authenticity, authorization, TTL, idempotency, trạng thái |
| Service → Data store/cache | Query, key, policy/data state | Tenant filtering, quyền DB tối thiểu, cache scoping |
| Service → Vendor | Dữ liệu/token được phép gửi | Egress allowlist, vendor authn, data minimization, callback verification |
| Logs → Observability | Event, trace/span, identifiers | Redaction, quyền đọc, retention, audit/export |

### 3.3. Threat modeling theo luồng thay vì chỉ theo hộp

Các câu hỏi thiết kế cần áp dụng cho **mỗi cạnh**:

- Kẻ tấn công kiểm soát được trường, header, message hoặc URL nào?
- Caller là user, workload hay service acting on behalf? Bằng chứng ở đâu?
- Thành phần nhận có thể trở thành **confused deputy** (bên có quyền bị lợi dụng) hay không?
- Nếu nội dung bị phát lại, thay thứ tự, mất hoặc sửa, side effect nào có thể xảy ra?
- Thông tin bí mật có vượt khỏi miền xử lý được phép hay bị nhân bản trong telemetry?
- Khi dependency timeout, service có thể tạo kết quả "success" hoặc quyền mặc định sai không?

## 4. Xác thực service-to-service: danh tính workload trước, quyền sau

Một service thường giao tiếp với service khác bằng mTLS, workload token, OAuth client credentials hoặc danh tính do nền tảng cấp. Lựa chọn kỹ thuật tùy môi trường, nhưng các yêu cầu chung là:

1. **Mỗi workload có danh tính riêng**; không dùng một secret chia sẻ cho toàn bộ cluster nếu có thể tránh.
2. Credentials và certificate có phạm vi/TTL/rotation phù hợp, được phân phối qua kênh bảo vệ.
3. Receiver kiểm chứng issuer/trust chain, audience/target, hiệu lực và ràng buộc giao thức cần thiết.
4. Danh tính máy được ánh xạ tới **quyền gọi action** cụ thể, không chỉ “đã có chứng chỉ”.
5. TLS/mTLS bảo vệ kênh và danh tính endpoint, nhưng không tự kiểm chứng input nghiệp vụ hoặc quyền với resource.
6. Khi phát hiện service bị chiếm, có thể thu hồi credential và giảm phạm vi ảnh hưởng mà không phải dùng chung khóa của mọi service.

### 4.1. Đừng sử dụng token sai audience

Một access token được phát cho `orders-api` không nên được chuyển nguyên sang `payment-api` nếu `payment-api` không phải intended audience. Resource server cần kiểm tra `iss`, `aud`, chữ ký, thuật toán được phép, `exp`/`nbf`, scope và trạng thái thu hồi khi chính sách yêu cầu.

Thay vì truyền bearer token của người dùng xuyên toàn bộ topology, hãy chọn mô hình phù hợp:

- **Backend-for-Frontend (BFF):** giữ phiên bên server, chỉ gửi token đúng đối tượng tới API cần thiết.
- **Token exchange/delegation:** cấp token giới hạn audience, scope, thời hạn và subject/actor theo cơ chế được hỗ trợ.
- **Workload authorization:** service thực thi bằng danh tính máy, dùng một command/job đã được xác minh nguồn và quyền.

Không có một mô hình đúng cho mọi trường hợp; điểm chung là tránh tạo một **super-token** mà mọi service đều tin.

## 5. Phân biệt user identity, workload identity và delegation

Trong luồng đa service, thường có ít nhất ba câu trả lời cho câu hỏi “ai đang thực hiện?”:

```text
Người dùng ban đầu (initiator):      user:alice
Caller đã xác thực tại Payment API:  workload:order-service
Chủ thể được ủy nhiệm (on behalf):   user:alice, action=order.pay
Resource và phạm vi:                order:ORD-204, tenant=alpha
```

Nếu `payment-api` chỉ ghi `actor=order-service`, audit không nối được người khởi xướng. Nếu nó chỉ tin `user=alice` từ HTTP header, một workload bị chiếm có thể giả danh Alice. Cần xác minh **cả service caller lẫn tham chiếu ủy quyền/căn cứ lệnh**.

### 5.1. Identity propagation có bảo vệ

| Giá trị | Được lấy từ đâu? | Nguyên tắc |
|---|---|---|
| `end_user_subject` | IdP/session/token đã xác minh | Không chép từ query/body tự khai |
| `caller_workload` | mTLS/workload identity đã xác minh | Không chép tên service từ header không bảo vệ |
| `tenant_scope` | Principal + resource ownership/policy | Kiểm chứng tại service sở hữu tài nguyên |
| `delegation_reference` | Authorization grant/command được ghi bền vững | Scope, thời hạn và tính hợp lệ phải xác minh |
| `trace_id` | W3C trace context hoặc ID do hệ thống quản lý | Chỉ để tương quan, **không** phải chứng cứ cấp quyền |
| `request_id` | Server/edge sinh hoặc chấp nhận sau validation | Không dùng để chứng minh user đã được xác thực |

**Mọi thứ xuất hiện trong message/header đều là dữ liệu cần được xem xét nguồn gốc**, kể cả khi format là JWT hoặc JSON Web Signature. Chữ ký chứng minh một issuer đã ký, không tự chứng minh issuer ấy được quyền cấp action hoặc token còn đáp ứng trạng thái bảo mật.

### 5.2. Ví dụ nguy cơ “confused deputy”

`Reporting Service` có quyền đọc database cho nhiều tenant để tổng hợp báo cáo. Một API cho phép caller gửi:

```json
{
  "report_id": "monthly",
  "tenant_id": "beta",
  "notify_url": "https://example.invalid/receive"
}
```

Nếu service dùng quyền DB rộng của mình để xuất báo cáo tenant `beta` và đẩy tới URL do caller tự chọn, attacker tenant `alpha` có thể lợi dụng quyền của service.

Biện pháp:

- Resolve tenant và quyền từ principal đã xác thực và policy; kiểm tra report thuộc phạm vi hợp lệ.
- Kiểm tra đích giao dữ liệu theo danh sách/đối tượng đã phê duyệt; không tùy ý fetch hoặc POST tới URL có thể trỏ vào mạng nội bộ (nguy cơ SSRF).
- Giảm quyền DB và quyền network egress của Reporting Service.
- Đưa kết quả vào private storage, dùng luồng download có reauthorization thay vì gửi đến URL bất kỳ.
- Audit actor, scope, job, đích đã chuẩn hóa và kết quả thật.

**Confused deputy** cho thấy một service có quyền cao hợp lệ vẫn có thể bị lạm dụng nếu nó thực thi lệnh thay mặt người khác mà không kiểm tra quyền tương ứng.

## 6. Authorization phải theo action và resource ở điểm thực thi

Một Gateway có thể kiểm tra token, quota hoặc policy sơ bộ, nhưng resource owner thường là service hiểu chính xác quan hệ giữa actor, action và dữ liệu. Vì vậy:

```text
Decision = Evaluate(
  verified_principal,
  requested_action,
  authoritative_resource,
  tenant_and_delegation_context,
  current_state,
  policy_version
)
```

Điểm thực thi (PEP) không được thay quyết định này bằng “caller có role chung `user`” hoặc “request đến từ mạng nội bộ”.

### 6.1. Bảng quyết định minh họa

| Caller | Action | Resource | Điều kiện | Kết quả |
|---|---|---|---|---|
| User `alice` tenant A | `order.read` | Order thuộc A | User có quyền đọc, phiên hợp lệ | Permit |
| User `alice` tenant A | `order.read` | Order thuộc B | Không có delegation đặc biệt | Deny |
| Workload `order-service` | `inventory.reserve` | Stock thuộc cửa hàng A | Command từ order A đã được xác minh | Permit |
| Workload `order-service` | `inventory.adjust_all` | Tất cả kho | Không có quyền điều chỉnh toàn cục | Deny |
| Workload `shipping-worker` | `order.refund` | Order A | Shipping không được cấp quyền refund | Deny |
| Support impersonation | `customer.view` | Customer A | Actor hỗ trợ, scope/ticket/time hạn hợp lệ | Permit có audit |

### 6.2. Các lớp kiểm soát bổ trợ

1. **Network policy:** chỉ service/namespace cần thiết được kết nối.
2. **Workload authentication:** biết chính xác caller.
3. **Service-level authorization:** caller có được yêu cầu action này không?
4. **Resource/tenant authorization:** được tác động lên resource cụ thể nào?
5. **State validation:** action có hợp lệ trong trạng thái hiện tại?
6. **Data-level policy:** DB/object storage áp quyền phù hợp, giảm phạm vi khi service lỗi.
7. **Audit:** có bằng chứng về quyết định và tác động.

Một lớp không thay thế tất cả lớp khác. Đặc biệt, **ẩn nút trên UI** hay **cấu hình mesh mTLS** không thể thay authorization theo tài nguyên ở ứng dụng.

## 7. Dữ liệu và tenant không được “mất scope” khi chuyển qua service

Trong một SaaS đa tenant, các đường sau đều phải duy trì phạm vi:

- API read/list/search và pagination.
- Job export hoặc batch xử lý.
- Cache, event, index tìm kiếm, warehouse phân tích.
- Object storage và signed URL.
- Callback/webhook và tích hợp bên ngoài.
- Audit/log/search API.

### 7.1. Ví dụ truy vấn DB

```sql
-- Chỉ minh họa điều kiện dữ liệu; còn cần authorization phía service.
SELECT id, status, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

**Không** lấy `verified_tenant_id` từ trường `tenant_id` do client tự khai mà chưa xác thực quyền. Nếu service đọc dữ liệu chung nhiều tenant theo một nhiệm vụ hợp lệ, phải có cơ chế delegation/authorization rõ và lưu dấu, không bỏ luôn điều kiện tenant.

### 7.2. Cache key và response filtering

```text
Nguy hiểm:
  cache_key = "order:" + order_id
  cache_value = raw_order_with_sensitive_fields

Cần thiết kế theo quyền:
  - Phạm vi tenant/resource nằm trong lookup hoặc được enforce trước trả.
  - Cache response gắn với authorization scope nếu response khác nhau theo actor.
  - Quyền/role bị thu hồi không giữ Permit mãi qua cache stale.
  - Không trả field vượt quyền qua serializer dùng chung.
```

Một cache object chung **có thể được dùng an toàn** nếu mọi lần trả đều kiểm tra quyền và lọc trường theo principal; vấn đề không chỉ nằm ở tên key mà còn ở **thời điểm và vị trí authorization**.

## 8. Workflow phân tán và tính toàn vẹn nghiệp vụ

Một thao tác đặt hàng có thể thay đổi nhiều hệ thống:

1. Tạo order ở trạng thái `PENDING`.
2. Reserve inventory.
3. Authorize/capture payment.
4. Confirm order.
5. Gửi lệnh giao hàng.

Không có lý do để giả định các database độc lập cùng hỗ trợ một transaction nguyên tử. Nếu Inventory đã reserve nhưng Payment từ chối, workflow cần biết trạng thái nào đã xảy ra, có được giải phóng tồn kho hay không và có cần người xử lý hay không.

### 8.1. State machine rõ nghĩa

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED: Inventory reserved
    CREATED --> CANCELLED: User cancels
    RESERVED --> PAYMENT_PENDING: Authorize payment
    RESERVED --> CANCEL_PENDING: Cancel requested
    PAYMENT_PENDING --> CONFIRMED: Payment accepted
    PAYMENT_PENDING --> CANCEL_PENDING: Payment denied or timeout policy
    CANCEL_PENDING --> CANCELLED: Compensation completed
    CONFIRMED --> FULFILLMENT: Shipping accepted
    FULFILLMENT --> COMPLETED: Delivered
    CONFIRMED --> REVIEW_REQUIRED: Uncertain external outcome
```

Sơ đồ **minh họa** chứ không phải state machine bắt buộc. Tên state và transition phải phù hợp nghiệp vụ. Một bước `PAYMENT_PENDING` không được bị coi là `CONFIRMED` chỉ vì API Payment nhận request.

### 8.2. Các bất biến của workflow

| Invariant | Ý nghĩa kiểm thử |
|---|---|
| Không confirm order chưa có inventory reservation hợp lệ theo policy | Không oversell hoặc xử lý nhầm stock |
| Không tạo hai payment capture từ cùng intent không cho phép | Retry không thu tiền trùng |
| Shipping không bắt đầu khi order chưa đạt trạng thái đủ điều kiện | Không giao đơn bị từ chối thanh toán |
| Không chuyển từ `CANCELLED` trực tiếp sang `SHIPPED` ngoài nghiệp vụ | Message đến trễ không khôi phục state cũ |
| Chỉ workflow được phép thực thi compensation | Attacker không giả mạo lệnh refund/release |
| Mọi side effect quan trọng có reference và audit | Điều tra, đối soát và phục hồi sau timeout |

**Bất biến nghiệp vụ cũng là một phần bảo mật** khi attacker có thể lợi dụng race, replay hoặc trạng thái trung gian để gian lận.

## 9. Saga, compensation và giới hạn của rollback phân tán

**Saga** phối hợp nhiều local transaction qua các bước và hành động bù trừ khi một bước thất bại. Có thể tổ chức kiểu orchestration (một điều phối viên kiểm soát) hoặc choreography (các service phản ứng với event). Cả hai đều cần kiểm soát nguồn lệnh và state.

| Vấn đề | Hướng thiết kế |
|---|---|
| Một bước đã commit, bước sau lỗi | Có compensation phù hợp và ghi trạng thái trung gian |
| Compensation bị retry | Idempotency và điều kiện version/state |
| Worker chết khi đang bù trừ | Ghi durable intent và cơ chế retry/đối soát |
| Actor mất quyền trong lúc saga chạy | Quy tắc rõ: tiếp tục theo grant được phê duyệt hay reauthorize |
| Event đến ngoài thứ tự | Kiểm tra state machine và sequence/version |
| Service bị chiếm phát lệnh bù trừ | Workload authn, event provenance, scope và action authorization |

**Compensation không phải phép đảo ngược thần kỳ**: đã gửi email chứa dữ liệu nhạy cảm, phát link công khai hay chuyển tiền qua nhà cung cấp thì không chắc có thể lấy lại tác động. Với hiệu ứng khó đảo ngược, cần đặt kiểm soát **trước khi side effect xảy ra**, dùng phê duyệt, thời gian chờ hoặc kiểm tra kép khi phù hợp.

### 9.1. So sánh orchestration và choreography từ góc bảo mật

| Mô hình | Ưu điểm | Rủi ro cần kiểm soát |
|---|---|---|
| Orchestration | Luồng và state rõ ở điều phối viên, dễ giám sát | Orchestrator trở thành quyền lực lớn; không được dùng super-account vô hạn |
| Choreography | Các service có thể độc lập hơn | Khó nhìn toàn bộ causal chain; một event giả có thể kích hoạt nhiều effect |

Không chọn mô hình chỉ vì ít code hơn. Cần chứng minh **sự kiện nào được phép gây ra hành động nào**, và cách truy vết, chặn replay, thu hồi quyền, khôi phục sau lỗi.

## 10. Messaging an toàn: producer, consumer, schema và provenance

Một queue có thể bảo đảm vận chuyển message, nhưng không chứng minh **message chứa ý định hợp lệ** hoặc hành động đã được authorization.

### 10.1. Envelope của message

```json
{
  "schema_version": 1,
  "event_id": "evt-3f14",
  "event_type": "order.payment.requested",
  "causation_id": "cmd-221",
  "correlation_id": "flow-908",
  "order_id": "ORD-204",
  "tenant_id": "alpha",
  "order_version": 6,
  "payment_intent_id": "pay-intent-101",
  "occurred_at": "2026-12-03T04:00:00Z",
  "source_workload": "order-service"
}
```

Đây là **schema minh họa**; các ID được rút gọn và không phải thông tin xác thực. Trường `source_workload` chỉ là lời khai trong payload. Consumer vẫn phải xác thực nguồn từ broker identity/chữ ký/kênh tin cậy theo thiết kế và kiểm tra nguồn đó có quyền phát `order.payment.requested` cho phạm vi này.

**Không đưa raw access token, refresh token, cookie, private key hoặc thông tin thẻ thanh toán vào message** chỉ để downstream biết caller. Dùng tham chiếu lệnh/job có scope đã được kiểm chứng, phù hợp retention của broker và dead-letter queue.

### 10.2. Consumer cần kiểm tra gì?

1. Producer/workload có quyền xuất bản event type vào topic/queue không?
2. Schema và event version có hợp lệ, kích thước/TTL có trong giới hạn không?
3. `event_id` hoặc business command đã được xử lý chưa?
4. Resource/tenant/state/version có khớp nguồn authority không?
5. Đường gọi có yêu cầu reauthorization hoặc revoke check tại thời điểm thực thi không?
6. Mỗi attempt có được ghi nhận nhưng business effect không bị nhân đôi không?
7. Lỗi có được phân loại vào retry, dead-letter, quarantine hoặc deny an toàn không?

### 10.3. Replay và message đến trễ

```text
10:00  Order v6: PAYMENT_PENDING
10:01  PaymentAuthorized event v6 được publish
10:02  Người dùng hủy, order chuyển CANCEL_PENDING v7
10:03  Worker xử lý lại PaymentAuthorized v6 do retry

Kỳ vọng:
  - Không ghi đè state v7 bằng dữ liệu cũ.
  - Không tự chuyển thành CONFIRMED khi state transition đã không còn hợp lệ.
  - Có idempotency, audit và phương án đối soát tác động bên ngoài.
```

Timestamp chỉ giúp điều tra; nguồn quyết định thứ tự/hiệu lực nên là **aggregate version, state machine và idempotency record** được duy trì ở nơi có thẩm quyền.

## 11. Idempotency và transactional outbox

Trong mạng phân tán, timeout không phân biệt được “request chưa đến service” với “service đã commit nhưng phản hồi bị mất”. Vì vậy, retry là một phần bình thường của vận hành.

**Idempotency** giúp nhiều attempt của cùng một lệnh có chung kết quả theo phạm vi đã định, thay vì tạo nhiều side effect ngoài ý muốn. Cần làm rõ:

- Idempotency key được ràng buộc với **actor/tenant/action/resource và tham số quan trọng**, không được caller tái sử dụng một key cho lệnh khác.
- Record key và kết quả được lưu **bền vững** ở nguồn có thẩm quyền, có thời hạn phù hợp vòng đời lệnh.
- Thao tác ghi và record idempotency phải được phối hợp nguyên tử khi có thể.
- Với side effect từ provider ngoài, dùng provider idempotency/reference và quy trình reconciliation; không chỉ dựa vào trạng thái local.
- Retry policy phải có deadline, budget và backoff để không làm DoS dependency.

### 11.1. Transactional outbox

Một lỗi thường gặp:

```text
1. Order DB commit thành công.
2. Service crash trước khi publish event.
3. Inventory hoặc Payment không nhận được lệnh.

Hoặc:
1. Event được publish trước.
2. Order DB rollback.
3. Worker vẫn thực thi một lệnh chưa từng được commit.
```

Mẫu **transactional outbox** ghi business state và bản ghi event cần phát trong **cùng local transaction**, sau đó publisher gửi event tới broker theo cơ chế retry. Nó giảm nguy cơ mất event ở khoảng trống giữa DB commit và publish; không tự tạo atomic transaction giữa tất cả service.

### 11.2. SQL minh họa

```sql
BEGIN;

UPDATE orders
SET state = 'PAYMENT_PENDING',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND state = 'RESERVED'
  AND version = :expected_version;

-- Ứng dụng phải xác minh có chính xác 1 dòng được cập nhật.
-- Nếu không: ROLLBACK, không tạo event yêu cầu thanh toán.

INSERT INTO outbox_events
    (event_id, event_type, aggregate_id, aggregate_version,
     tenant_id, causation_id, payload)
VALUES
    (:event_id, 'order.payment.requested', :order_id,
     :next_version, :verified_tenant_id, :command_id,
     :validated_minimal_payload);

COMMIT;
```

Đây là **mã mô tả khái niệm**, không phải script có thể chạy nguyên văn: còn thiếu xác thực input, authorization, transaction error handling, kiểm tra số dòng cập nhật, idempotency uniqueness và schema. Payload outbox vẫn phải được kiểm tra để tránh chứa secret hoặc thông tin vượt phạm vi.

### 11.3. Inbox/deduplication ở consumer

Consumer có thể dùng một inbox/processed-command record trong local transaction của nó; nếu cùng event được nhận lại, không chạy side effect lần nữa. **Dedupe event ID** hữu ích nhưng chưa đủ cho external payment: cùng business command có thể được phát thành event ID khác sau lỗi. Cần một **business idempotency key** gắn vào payment intent tại nguồn và tại provider.

## 12. Mã giả: xử lý lệnh xuyên service theo quyền và trạng thái

Ví dụ TypeScript sau minh họa cách `Order Service` tạo lệnh thanh toán, không giả định token user hợp lệ cho mọi API và không để caller tự chọn tenant.

```typescript
type CommandResult =
  | { kind: "ACCEPTED"; orderId: string; commandId: string }
  | { kind: "FORBIDDEN" }
  | { kind: "CONFLICT" }
  | { kind: "UNAVAILABLE" };

async function requestPayment(
  principal: VerifiedPrincipal,
  input: RequestPaymentInput
): Promise<CommandResult> {
  const commandId = validateScopedIdempotencyKey(
    principal,
    "order.request_payment",
    input
  );

  const order = await orderRepository.findOne({
    id: input.orderId,
    tenantId: principal.tenantId
  });
  if (!order) return { kind: "FORBIDDEN" };

  const decision = await policy.evaluate({
    subject: principal,
    action: "order.request_payment",
    resource: order
  });
  if (decision.effect !== "Permit") {
    // Không phân biệt thiếu quyền và lỗi policy bằng cách mặc định Permit.
    return decision.effect === "Deny"
      ? { kind: "FORBIDDEN" }
      : { kind: "UNAVAILABLE" };
  }

  if (order.state !== "RESERVED") {
    return { kind: "CONFLICT" };
  }

  const accepted = await orderRepository.transaction(async (tx) => {
    const existing = await tx.commands.findByScopedKey(commandId);
    if (existing) return existing.result;

    const changed = await tx.orders.transitionIfVersionMatches({
      orderId: order.id,
      tenantId: principal.tenantId,
      expectedVersion: order.version,
      from: "RESERVED",
      to: "PAYMENT_PENDING"
    });
    if (!changed) return { kind: "CONFLICT" };

    await tx.outbox.append({
      type: "order.payment.requested",
      orderId: order.id,
      tenantId: principal.tenantId,
      orderVersion: order.version + 1,
      commandId,
      actorRef: principal.id
    });
    const result = { kind: "ACCEPTED", orderId: order.id, commandId };
    await tx.commands.recordResult(commandId, result);
    return result;
  });
  return accepted;
}
```

Đây là **mã giả phục vụ giải thích**: cần hiện thực unique constraint, race-safe idempotency, transaction rollback, policy timeout, concurrency, audit và cách chuẩn hóa lỗi của từng hệ thống. Nếu `policy.evaluate` ném exception thì không được tự biến nó thành `Permit`. Với quy trình nghiêm ngặt, có thể cần kiểm tra chính sách/phiên bản quyền một lần nữa gần lúc commit hoặc thiết kế transaction guard phù hợp.

### 12.1. Receiver không tin hoàn toàn producer

`Payment Service` nên nhận yêu cầu từ workload được xác thực, kiểm tra scope của lệnh và trạng thái payment intent. Nó **không** mặc định tin rằng `Order Service` được phép yêu cầu bất kỳ số tiền hoặc người nhận nào chỉ vì đã có mTLS.

```typescript
async function handlePaymentRequested(
  caller: VerifiedWorkload,
  event: PaymentRequestedEvent
) {
  requireWorkloadPermission(caller, "payment.request", event.eventType);
  const message = parseValidatedEvent(event);
  const intent = await paymentIntents.findByBusinessKey({
    tenantId: message.tenantId,
    orderId: message.orderId,
    paymentIntentId: message.paymentIntentId
  });
  if (!intent || !intent.isAuthorizedForOrder(message.orderId)) {
    throw new ForbiddenCommand("INVALID_PAYMENT_INTENT");
  }

  await paymentProcessor.processIdempotently({
    intentId: intent.id,
    expectedAmount: intent.authorizedAmount,
    expectedCurrency: intent.currency
  });
}
```

Mã cũng chỉ là minh họa, không chạy độc lập. Trong thực tế, kiểm soát cần bảo đảm **resource state, amount/currency, provider idempotency key, replay và commit logic** nhất quán; không lấy số tiền thanh toán quyết định cuối chỉ từ event payload không đáng tin.

## 13. Policy composition và sự không nhất quán quyền

Các service thường áp dụng nhiều lớp policy:

- Gateway: token hợp lệ, quota và coarse-grained routing.
- Order Service: user có quyền tạo/đọc đơn.
- Payment Service: lệnh thanh toán đúng merchant, tenant, trạng thái.
- Data service: row/object access.
- Compliance service: giới hạn vùng, mục đích hoặc yêu cầu phê duyệt.

### 13.1. Permit ở một lớp không phủ quyết Deny lớp khác

Nếu Gateway trả Permit nhưng Payment Service yêu cầu step-up hoặc từ chối do lệnh chưa hợp lệ, kết quả cuối phải là **Deny hoặc yêu cầu điều kiện bổ sung**, không lấy Permit đầu tiên làm đủ.

Có thể diễn đạt điều kiện cần:

```text
Execute(action, resource) only if:
  authenticatedCaller
  AND authorizedWorkload
  AND authorizedEndUserOrGrantWhenRequired
  AND resourceOwnershipAndTenantValid
  AND businessStateAllowsAction
  AND requiredAuditOrApprovalSatisfied
```

Danh sách chỉ minh họa. Với hệ thống cụ thể, phải xác định rõ **service nào là authority** cho mỗi điều kiện và khi nào kiểm chứng lại; không tự động tổng hợp một danh sách permission ở client.

### 13.2. Đồng bộ policy qua nhiều service

| Rủi ro | Biện pháp |
|---|---|
| Service A dùng policy v8, Service B dùng v6 | Version contract và kiểm tra khả năng tương thích |
| Cache Permit stale sau revoke | TTL/freshness, invalidation, epoch hoặc introspection theo rủi ro |
| Một action được gọi bằng tên khác ở service B | Schema action và policy mapping được version hóa |
| Default rule khác nhau giữa service | Deny khi thiếu thông tin bắt buộc; test negative |
| Rollback tái mở quyền | Giữ security state/revocation có authority; rollback code không rollback permission |
| Service tin role từ header | Workload identity và verified delegation, không tin self-asserted metadata |

Một “policy service trung tâm” giúp nhất quán quy tắc nhưng cũng có nguy cơ trở thành single point of failure. Cần thiết kế độ sẵn sàng, cache freshness và hành vi khi không xác định được quyết định cho từng action.

## 14. Fail-safe composition và tính sẵn sàng

Trong phân tán, một dependency có thể timeout, trả lỗi tạm thời hoặc trả thông tin đã lỗi thời. Khi một mắt xích không có kết quả, service khác **không được tự chuyển trạng thái không biết thành có quyền**.

### 14.1. Bảng hành vi khi lỗi

| Sự cố | Không nên | Phương án có kiểm soát |
|---|---|---|
| IdP không sẵn sàng | Phát session mới không xác minh | Không đăng nhập mới; duy trì phiên hợp lệ trong giới hạn chính sách nếu có thể xác minh |
| PDP timeout | `catch { return Permit }` | Từ chối action nhạy cảm hoặc dùng state cache đủ mới theo policy |
| Payment timeout | Retry vô hạn hoặc báo đã thu tiền | Giữ `PENDING_CONFIRMATION`, đối soát provider, retry theo intent |
| Broker tạm ngừng | Giả định event đã đến | Outbox bền vững, bounded retry và giám sát backlog |
| Inventory lỗi | Tự xác nhận đã giữ hàng | Không confirm order cho tới khi có bằng chứng phù hợp |
| Cache stale | Trả bản ghi và quyền cũ không kiểm tra | Freshness/invalidations; deny khi không thể chứng minh quyền |
| Audit storage lỗi | Commit action nhạy cảm mà bỏ toàn bộ audit | Dùng audit intent/outbox bền vững hoặc chặn theo policy |
| Vùng dự phòng dữ liệu cũ | Chấp nhận token/quyền đã thu hồi | Đối soát security epoch, revocation và permission state |

### 14.2. Fail closed không đồng nghĩa “đóng toàn bộ dịch vụ”

Hành động có mức rủi ro khác nhau:

- Đọc nội dung công khai hoặc phục vụ response đã ký/được cache đúng scope có thể tiếp tục trong ngưỡng cho phép.
- Đổi IAM, xuất dữ liệu nhạy cảm, phát token mới, refund hoặc mở chia sẻ công khai cần quyết định quyền và trạng thái đủ mới.
- Các thay đổi đã commit nhưng đang chờ side effect ngoài phải được biểu diễn bằng trạng thái **pending/unknown**, không khẳng định success hoặc tự lặp side effect.

**Thiết kế suy giảm có kiểm soát** phải được duyệt từ trước trong threat model và kiểm thử; nó không phải là hành động “tắt auth để dịch vụ chạy lại” trong lúc khẩn cấp.

## 15. Chống DoS lan truyền và giới hạn tài nguyên

Một request từ người dùng có thể fan-out thành hàng chục lệnh. Nếu mỗi service tự retry ba lần, một sự cố nhỏ có thể nhân tải lên hàng trăm request.

Các nguyên tắc:

1. **Deadline propagation:** tổng thời gian xử lý có giới hạn, không để mỗi hop tự reset deadline vô hạn.
2. **Retry budget:** giới hạn số lần thử và tránh retry ở mọi tầng đồng thời.
3. **Rate limit/quota:** theo principal, tenant, action và service khi thích hợp; giới hạn lệnh đắt tiền.
4. **Concurrency limit và backpressure:** tránh queue, worker, pool hoặc storage bị cạn tài nguyên.
5. **Circuit breaker:** ngăn gọi vô ích tới dependency lỗi; fallback phải giữ policy bảo mật.
6. **Resource isolation:** workload nhạy cảm và critical path không bị batch job tùy ý chiếm toàn bộ tài nguyên.
7. **Input/cost validation:** giới hạn kích thước event, số item batch, độ sâu query và số fan-out.

### 15.1. Mối đe dọa fan-out

```text
1 user request
  -> 3 service calls
  -> mỗi service retry 3 lần
  -> mỗi retry phát 5 event

Nếu không có budget và idempotency:
  - Có thể tạo nhiều effect nghiệp vụ;
  - Queue và log phình to;
  - Dependency quan trọng bị quá tải;
  - Operator có thể bị thúc đẩy bỏ guard để giảm độ trễ.
```

**Không dùng quyền rộng hoặc tắt validation để khắc phục bottleneck.** Tối ưu luồng, cache có scope/TTL, gom lệnh và kiểm soát tài nguyên là hướng cần đánh giá.

## 16. Data minimization và bảo vệ thông tin giữa service

Mỗi service nên nhận **đúng dữ liệu cần cho nhiệm vụ**. Đừng gửi toàn bộ hồ sơ khách hàng tới Shipping Service nếu chỉ cần địa chỉ giao hàng đã xác minh và tham chiếu đơn. Đừng gửi thông tin thẻ thanh toán tới service chỉ có nhiệm vụ gửi email.

| Dữ liệu | Nơi cần xử lý | Tránh |
|---|---|---|
| Token user | IdP/BFF hoặc API có audience phù hợp | Đưa raw token vào queue và log |
| Dữ liệu thẻ thanh toán | Payment boundary được phê duyệt | Chuyển tới Order/Shipping/Analytics |
| Địa chỉ giao hàng | Shipping service và thành phần thực sự cần | Truyền toàn bộ hồ sơ cá nhân |
| User/tenant references | Domain service, audit theo policy | Dùng email làm metric label ở mọi service |
| Key/secret workload | Secret manager/runtime được phân quyền | Đưa vào config version control, trace, exception |
| Audit decision | Kho audit được bảo vệ | Copy event chứa PII vào message chat rộng |

### 16.1. Lộ dữ liệu qua observability

Distributed tracing hữu ích để nối request xuyên service, nhưng:

- Không gắn raw token, cookie, full URL có query secret hoặc request body vào span.
- Baggage truyền qua nhiều hop phải có key allowlist, giá trị giới hạn và không dùng làm authority.
- Metric labels không nên dùng email, user ID, order ID hay tenant ID có cardinality lớn khi không phù hợp.
- Audit event và trace khác mục đích; trace có thể sampling, còn audit bắt buộc cần tính đầy đủ theo chính sách.
- Người có quyền xem dashboard không mặc nhiên được quyền xem dữ liệu nhạy cảm của mọi tenant.

## 17. Observability và accountability end-to-end

Một hành động trải qua nhiều service cần đủ thông tin để **tái dựng đường nhân quả**, nhưng không cần lộ bí mật.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant O as Order API
    participant DB as Order DB + Outbox
    participant B as Broker
    participant P as Payment Worker
    participant X as Payment Provider
    U->>O: Command ID C1, order ORD-204
    O->>O: Authn + authz + state guard
    O->>DB: Commit order state + event E1
    DB-->>O: Version v6
    O-->>U: 202 Accepted, không phải paid
    DB->>B: Publish E1, causation C1
    B->>P: Deliver E1
    P->>P: Check source, scope, idempotency
    P->>X: Capture payment by intent I1
    X-->>P: Provider reference / outcome
    P->>P: Persist verified outcome + audit
```

Các định danh nên phân biệt:

| Định danh | Mục đích | Lưu ý |
|---|---|---|
| `request_id` | Một request HTTP | Retry tạo request mới |
| `correlation_id` | Gom nhiều bước cùng workflow | Có thể đi qua queue |
| `causation_id` | Lệnh/sự kiện trực tiếp tạo event sau | Hỗ trợ đồ thị nguyên nhân |
| `event_id` | Nhận diện event và hỗ trợ dedupe | Không thay authorization |
| `business_command_id` | Idempotency theo nghiệp vụ | Phải gắn principal/scope/payload |
| `resource_version` | Thứ tự thay đổi của một resource | Không chỉ dựa timestamp |
| `provider_reference` | Đối soát side effect bên ngoài | Bảo vệ như dữ liệu nghiệp vụ |

Log **không bao giờ ghi raw credential**. Audit cần actor được xác thực, executing workload, resource/scope, policy decision, outcome thật và reference phù hợp. Sự kiện `job.accepted` chưa chứng minh `payment.captured` hoặc `file.downloaded`.

## 18. Bảo vệ API Gateway, service mesh và control plane

Gateway và service mesh có ích cho bảo mật kết nối, routing, certificate và policy coarse-grained. Nhưng không nên đưa toàn bộ trách nhiệm bảo mật vào một điểm mà service khác có thể bỏ qua.

### 18.1. Vai trò và giới hạn

| Thành phần | Làm tốt | Không tự làm thay |
|---|---|---|
| Gateway | Edge authentication, routing, rate limit, input size limit | Authorization chi tiết theo resource ở service |
| Service mesh | mTLS và policy kết nối workload, telemetry | Policy nghiệp vụ, tenant ownership, state transition |
| IdP/Authorization Server | Phát và xác minh danh tính/grant theo giao thức | Xác định mọi dữ liệu ứng dụng mà actor được đọc |
| Policy Decision Point | Trả quyết định dựa trên input và policy | Chứng minh caller đã cung cấp resource/context trung thực |
| Domain Service/PEP | Kiểm tra quyền/tài nguyên trước side effect | Tự đảm bảo nguồn xác thực token nếu phụ thuộc cấu hình sai |
| Database/Object storage | Data-level isolation, durability, access control | Quy trình nghiệp vụ và delegation đầy đủ |

### 18.2. Control plane không phải data plane

Những ai đổi cấu hình routing, network policy, mesh authorization, workload identity hoặc secret có thể thay đổi toàn bộ bảo mật runtime. Vì vậy:

- Quyền control plane phải tối thiểu, JIT/MFA theo rủi ro và được audit.
- Config và policy phải được review, kiểm thử và triển khai có version.
- Không cấp quyền sửa mesh/gateway cho một service nghiệp vụ thông thường.
- Có đường rollback/roll forward an toàn; rollback không khôi phục credential/permission đã bị thu hồi.
- Khi control plane outage, data plane chỉ dùng **trạng thái chính sách đã được xác minh còn hiệu lực** trong giới hạn đã duyệt; không tự mở rộng quyền.

## 19. Đối phó thay đổi phiên bản và cấu hình giữa nhiều service

Khi triển khai, service A có thể chạy v2 còn service B chạy v1. Tình huống này thường nguy hiểm nếu hợp đồng bảo mật đã đổi.

| Thay đổi | Nguy cơ trong mixed-version | Kiểm soát |
|---|---|---|
| Event schema | Consumer v1 bỏ qua field tenant/scope mới | Version/validation, không default quyền rộng |
| Token profile | Một verifier chấp nhận claim/algorithm cũ không an toàn | Security floor và trust set thống nhất |
| Authorization policy | PEP cũ cho Permit, PEP mới Deny | Version gates, shadow diff và xử lý deny theo risk |
| Database migration | Bản ghi chưa gắn tenant | Cách ly, không hiểu NULL là public |
| Cache key | Instance cũ dùng key thiếu tenant | Version key và invalidation |
| State machine | Worker cũ chấp nhận transition đã loại bỏ | Guard ở nguồn state có thẩm quyền |
| Feature flag | Một cohort bỏ kiểm tra cần thiết | Flag không được override bất biến |

### 19.1. Hợp đồng chuyển đổi an toàn

1. **Expand:** hỗ trợ schema mới nhưng không đưa dữ liệu thiếu điều kiện ra ngoài.
2. **Migrate:** kiểm chứng dữ liệu/role/policy và theo dõi sự khác biệt.
3. **Enforce:** bật policy mới khi mọi đường hoạt động đã đạt security floor.
4. **Contract:** ngừng API/field/credential/flag cũ có rủi ro và xóa quyền tạm.

Nếu service cũ không thể bảo đảm invariant, phải **hạn chế hoặc loại bỏ** đường cũ; không thể viện dẫn backward compatibility để giữ lỗ hổng vô thời hạn.

## 20. Tình huống thực hành: BFF, Order, Billing và Analytics

**Bối cảnh:** một SaaS đa tenant có BFF, Order Service, Billing Service, Analytics Service và Report Worker. Người dùng tenant A yêu cầu xuất báo cáo doanh thu; Order Service nắm dữ liệu đơn, Billing nắm thanh toán. Report Worker dùng tài khoản database có quyền đọc cả hai nguồn. Nhóm phát triển muốn đẩy request vào queue và để worker truy vấn tất cả dữ liệu rồi lọc tenant ở cuối.

### 20.1. Các rủi ro cần nhận diện

1. **Lọc tenant quá muộn:** dữ liệu tenant B có thể được đọc, cache hoặc ghi log trước khi bị lọc.
2. **Confused deputy:** worker có quyền DB rộng bị yêu cầu xuất dataset bất kỳ bằng metadata do client tự khai.
3. **Identity confusion:** user token từ BFF bị đưa vào message, service khác có thể chấp nhận sai audience.
4. **Queue replay:** một job được chạy nhiều lần và tạo nhiều file/link.
5. **Revocation lag:** quyền export bị thu hồi khi job còn chờ.
6. **Dữ liệu ngoài phạm vi:** Analytics có thể cần số tổng hợp chứ không cần raw payment/card data.
7. **Storage leak:** file được đặt vào bucket chung hoặc link tồn tại lâu không có kiểm soát.
8. **Audit gap:** BFF ghi “export succeeded” khi thực tế worker chưa tạo file.

### 20.2. Phương án kiến trúc

```mermaid
flowchart TD
    U["Authenticated user A"] --> B["BFF / Session"]
    B --> API["Report API / PEP"]
    API --> PDP["Authorize dataset + tenant + action"]
    PDP --> API
    API --> JOB[("Scoped durable job + outbox")]
    JOB --> Q["Authenticated Broker"]
    Q --> W["Report Worker / workload identity"]
    W --> O["Order API: tenant-scoped"]
    W --> P["Billing API: purpose-scoped"]
    W --> ST[("Private artifact storage")]
    ST --> DL["Authorized download gateway"]
    W --> AUD[("Audit outcome")]
```

Các quyết định cụ thể:

- BFF/API xác thực subject, kiểm tra quyền `reports.export` trên dataset và tenant; user không tự quyết tenant bằng body.
- Job lưu actor, tenant, dataset, filter được kiểm chứng, expiry, mức phân loại và trạng thái, không giữ raw token.
- Worker xác thực nguồn message, kiểm tra job còn hiệu lực; dùng workload identity có scope đúng để gọi domain API.
- Order và Billing thực hiện resource authorization cho yêu cầu hợp lệ; không để worker truy vấn DB của mọi tenant nếu không thật sự cần.
- Billing chỉ cung cấp giá trị/tổng hợp đã cho phép, không chuyển dữ liệu thanh toán vượt mục đích.
- Artifacts lưu private, có TTL và download authorization; file path/URL không được coi là bằng chứng quyền duy nhất.
- Dùng idempotency, state machine và audit tách `requested / accepted / completed / downloaded / failed`.
- Nếu quyền export bị thu hồi trong lúc job chờ, xử lý theo **policy có định nghĩa trước**, không tùy tiện tiếp tục vì đã có message trong queue.

### 20.3. Điều kiện chấp nhận thiết kế

| Điều kiện | Bằng chứng |
|---|---|
| Tenant A không nhận dữ liệu tenant B qua mọi đường | Test API, worker, cache, object storage và search |
| Workload bị chiếm không có quyền đọc/ghi toàn bộ hệ thống | IAM/RBAC/egress review và test direct call |
| Retry không tạo nhiều báo cáo trái hợp đồng | Idempotency test với broker redelivery/timeout |
| Quyền đã thu hồi có hiệu lực theo policy | Test revoke giữa queue và xử lý |
| File không bị tải ngoài quyền | Test direct object access, URL TTL, download gateway |
| Audit đủ actor, workload, scope, outcome | Reconciliation job state ↔ audit event |
| Dependency lỗi không mở quyền | Fault injection cho PDP, IdP, data API, broker |
| Telemetry không chứa dữ liệu/secret | Marker giả qua log, trace, alert và DLQ |

## 21. Ma trận kiểm thử bảo mật khi compose service

| Ca thử | Kích thích | Kết quả kỳ vọng |
|---|---|---|
| User hợp lệ | Đúng principal, permission và resource | Hoàn tất đúng phạm vi |
| Thiếu token | Caller không xác thực ở edge | Không vào chức năng riêng tư |
| Sai audience | JWT dành cho Order được gửi tới Billing | Billing từ chối |
| Sai issuer/chữ ký | Token do nguồn không tin hoặc ký sai | Từ chối |
| Token hết hạn/thu hồi | Token không còn hợp lệ theo policy | Không được cấp quyền |
| Service mạo danh | Workload A tự khai header là workload B | Receiver dùng identity đã xác minh, từ chối |
| Tenant spoofing | Client đổi `tenant_id` trong body/header | Không truy cập tenant khác |
| BOLA/IDOR | Đoán ID order/report tenant khác | Không đọc/sửa dữ liệu |
| Quyền service quá rộng | Shipping gọi `billing.refund` | Deny bởi policy workload/action |
| Confused deputy | Reporting nhận đích URL/tenant tùy ý | Không truy xuất/gửi data trái quyền |
| Queue producer giả | Không đúng producer cho event type | Consumer từ chối |
| Message replay | Broker giao cùng event nhiều lần | Không tạo duplicate side effect |
| Same command new event ID | Lệnh nghiệp vụ được publish lại với ID mới | Business idempotency vẫn ngăn effect lặp |
| Message đến trễ | Event v6 đến khi resource đã là v7 | Không ghi đè state cũ |
| Concurrent requests | Hai request đổi cùng order | CAS/version/state guard bảo vệ |
| Order DB rollback | Event được tạo trong outbox transaction lỗi | Không publish action chưa commit |
| Broker outage | Outbox có event chưa phát | Gửi lại, không mất event và có alert backlog |
| Payment timeout | Provider có thể đã thu tiền | Không tự tạo lần thu mới; đối soát reference |
| Compensation retry | Giải phóng inventory/refund bị retry | Idempotent và có authorization |
| PDP down | Action tăng quyền hoặc export nhạy cảm | Không Permit mặc định |
| Cache Permit stale | Role đã thu hồi | Không giữ quyền quá freshness cho phép |
| Mixed-version | v1/v2 cùng chạy khi thay schema | Không bypass security invariant |
| API cũ | Legacy endpoint còn mở | Áp cùng security floor |
| Cross-region failover | Revocation state ở vùng dự phòng cũ | Không phục hồi quyền/session đã hủy |
| Data minimization | Shipping yêu cầu raw payment data | Không có quyền hoặc không nhận dữ liệu dư |
| Audit correctness | Order accepted, payment pending | Audit không ghi paid/completed giả |
| Log/trace leak | Marker giả giống token trong request/event | Không ghi raw secret vào sink |
| Quota/fan-out | User gửi request lớn hoặc liên tục | Giới hạn cost, rate, concurrency |
| Retry storm | Nhiều tầng cùng retry khi dependency lỗi | Retry budget/backpressure ngăn lan truyền |
| Callback webhook | Attacker gửi callback giả | Xác thực nguồn, reference và state, không commit giả |
| Object storage | User đoán object key của tenant khác | Không đọc được ngoài quyền |
| Valid recovery | Sau sự cố, các service được khôi phục | Luồng hợp lệ chạy lại mà invariant vẫn đúng |

### 21.1. Oracle không chỉ là HTTP response

Đối với kiểm thử end-to-end, HTTP 403 chưa đủ nếu hệ thống đã ghi dữ liệu trước khi trả lỗi. Cần kiểm tra:

- Dữ liệu DB và aggregate version.
- Số payment capture/refund thực từ provider hoặc sandbox.
- Số event outbox, số lần delivery và số business effect.
- Policy decision, session/role revocation và trust set.
- File/object được tạo, người có thể tải và TTL.
- Audit outcome và độ đầy đủ của causal chain.

Không ghi nhận test PASS chỉ vì controller trả status mong đợi.

## 22. Review kiến trúc và vận hành trước khi triển khai

### 22.1. Checklist bảo mật

- [ ] Đã vẽ data flow/trust boundary cho mọi edge: client, gateway, service, queue, DB, vendor, telemetry và admin.
- [ ] Có security invariants cấp hệ thống cho identity, resource authorization, tenant, state và audit.
- [ ] Mỗi workload có danh tính và quyền tối thiểu; không dùng credential dùng chung quyền rộng nếu có thể tránh.
- [ ] Service đích kiểm tra token đúng issuer/audience/scope/thời hạn; không truyền raw user token tới mọi hop.
- [ ] Phân biệt initiator, executing workload và delegation; không tin header/message tự khai làm nguồn cấp quyền.
- [ ] Mọi điểm side effect kiểm tra action/resource/tenant/state/permission ở nguồn đáng tin.
- [ ] Gateway/mesh/network policy là phòng vệ bổ sung, không thay domain authorization.
- [ ] Cache, DB, object storage, search và worker đều giữ tenant/data scope, không để lọt đường nội bộ bỏ guard.
- [ ] Message có schema/version, producer authentication, quyền event type, scope và TTL phù hợp.
- [ ] Command/job được ghi bền vững, có idempotency; retry/replay/out-of-order không tạo side effect trái phép.
- [ ] Local transaction và outbox/inbox hoặc cơ chế tương đương được dùng ở nơi cần tính đúng đắn.
- [ ] Saga/compensation có quyền, state machine, reference và quy trình xử lý hiệu ứng khó đảo ngược.
- [ ] PDP/IdP/cache/queue/vendor lỗi không biến thành Permit hoặc báo thành công giả.
- [ ] Có retry budget, deadline, quota, backpressure và giới hạn fan-out/chặn DoS lan truyền.
- [ ] Dữ liệu giữa service được tối thiểu hóa; không gửi credential/PII vào queue, log, trace, alert.
- [ ] Audit nối được actor → decision → commit → worker → external outcome, không đồng nhất accepted với completed.
- [ ] Control plane, IAM, key/secret và chính sách mesh/gateway có quyền quản trị tối thiểu, review và audit.
- [ ] API/event/token/policy giữa phiên bản cũ/mới có kế hoạch migration, security floor và sunset.
- [ ] Failover/restore không phục sinh credential, phiên hoặc quyền đã bị thu hồi.
- [ ] Có ma trận positive/negative/concurrency/fault/mixed-version test và oracle end-to-end đúng.

### 22.2. Câu hỏi phản biện

1. Tại sao mTLS giữa Order và Payment không đủ để chứng minh một khoản tiền được phép thu?
2. Nếu Gateway đã authorize user, trong trường hợp nào domain service vẫn phải kiểm tra resource?
3. Vì sao message có `user_id` và `tenant_id` chưa đủ làm bằng chứng ủy quyền?
4. Điều gì khác nhau giữa `event_id` và business idempotency key khi một command có thể được phát lại?
5. Nếu saga đã gửi dữ liệu nhạy cảm ra ngoài, có thể “rollback” hoàn toàn bằng compensation không?
6. Khi payment provider timeout, tại sao tự gửi lệnh thu tiền mới là nguy hiểm?
7. Nếu policy A Permit còn policy B Deny, có thể sử dụng Permit của Gateway để bỏ qua Billing không?
8. Làm sao phát hiện truy cập chéo tenant từ worker, cache, storage hoặc API cũ khi các test UI đều PASS?
9. Vì sao sampling distributed trace không thể thay audit trail cho thao tác tài chính quan trọng?
10. Khi hệ thống cần giảm tải, đâu là khác biệt giữa “suy giảm có kiểm soát” và “bỏ kiểm tra bảo mật”?

## Ghi nhớ

**Compose nhiều service mà vẫn an toàn** đòi hỏi nhìn **toàn bộ hệ thống như một chuỗi quyết định tin cậy, quyền và trạng thái**. Xác thực caller ở một service, mã hóa kênh hay có transaction trong một database chỉ là các phần của lời giải. Phải bảo vệ từng trust boundary, xác định rõ người khởi xướng và workload thực thi, kiểm tra quyền trên từng resource, giữ trạng thái đúng khi retry hoặc lỗi, chống confused deputy, bảo vệ dữ liệu và có bằng chứng audit end-to-end. Một kiến trúc phân tán an toàn là kiến trúc mà **những bất biến bảo mật vẫn đúng khi nhiều service cùng hoạt động, khi một service lỗi và khi hệ thống phải thay đổi hoặc phục hồi**.
