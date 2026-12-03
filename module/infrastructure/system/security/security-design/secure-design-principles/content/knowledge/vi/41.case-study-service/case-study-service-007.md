# Tenant isolation xuyên service — Case study thiết kế hệ thống đa tenant an toàn

## 1. Mục tiêu và tình huống mở đầu

Một nền tảng SaaS cung cấp quản lý đơn hàng, hóa đơn, thanh toán, tìm kiếm và xuất báo cáo cho nhiều doanh nghiệp. Mỗi doanh nghiệp là một **tenant**. Khi tất cả dữ liệu nằm trong một service, nhóm phát triển có thể đã quen với cách thêm `WHERE tenant_id = ...` trong truy vấn. Sau khi chia thành Order Service, Billing Service, Export Worker, Search Service và các API đối tác, **tenant context** đi qua nhiều ranh giới và có thể bị thay đổi, mất hoặc diễn giải khác nhau.

Một lỗi điển hình:

1. User thuộc **tenant A** gửi `GET /orders/order-b-17/invoice` đến Order API.
2. Order API xác thực JWT hợp lệ nhưng không kiểm tra `order-b-17` thuộc tenant nào; nó chuyển `orderId` sang Billing Service.
3. Billing Service tin “lời gọi nội bộ đã được kiểm tra quyền”, sử dụng service account có thể đọc hóa đơn **của mọi tenant**.
4. Billing Service trả invoice thuộc **tenant B** và Order API chuyển tiếp cho user tenant A.

Không service nào nhất thiết bị khai thác ở mức hệ điều hành; **một ID do client chọn kết hợp với những giả định tin cậy sai ở nhiều hop** đã đủ để tạo lỗ hổng truy cập chéo tenant.

Bài học thuộc chương **Case study service** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, hướng đến các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**; thực hành xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài này, người học có thể:

- Mô tả **tenant isolation** ở cấp danh tính, quyền nghiệp vụ, dữ liệu, cache, queue, search, storage, logging và vận hành.
- Phân biệt **tenant ID do client khai**, **active tenant đã xác minh** và **tenant thực sự sở hữu tài nguyên**.
- Thiết kế bảo vệ **actor–action–resource–tenant** tại các service boundary, ngăn BOLA/IDOR và confused deputy.
- Ràng buộc tenant vào database, object storage, cache, event và lệnh bất đồng bộ mà không trao quyền chỉ vì một header hoặc message.
- Định nghĩa hành vi với cross-tenant sharing hợp lệ, background jobs, support/admin, identity propagation, timeout, replay và stale authorization.
- Đưa ra bằng chứng kiểm thử chứng minh một request tenant A **không có tác dụng** lên tài nguyên tenant B trừ khi chính sách cho phép minh thị.

> **Nguyên tắc kiểm chứng:** Tenant isolation không đạt chỉ vì mỗi bảng có `tenant_id`. Nó đạt khi **mọi đường đọc, ghi, xuất, chia sẻ và điều phối đều bảo vệ đúng ranh giới tenant trong cả đường thành công lẫn đường lỗi**.

## 2. Tenant isolation là một thuộc tính end-to-end

**Tenant** là miền cô lập dữ liệu, cấu hình, quyền và tài nguyên theo hợp đồng sản phẩm. Tùy nền tảng, tenant có thể là tổ chức, workspace, tài khoản doanh nghiệp hay một đơn vị hành chính. **User**, **organization** và **tenant** không nhất thiết trùng nhau: một user có thể là thành viên của nhiều tenant, còn một doanh nghiệp có thể có nhiều workspace với mức cách ly khác nhau.

Tenant isolation bao gồm ít nhất bốn mục tiêu:

1. **Confidentiality:** Tenant A không đọc, tìm kiếm, suy ra sự tồn tại hoặc xuất dữ liệu riêng của tenant B.
2. **Integrity:** Tenant A không sửa, xóa, cấp quyền, chuyển tiền hoặc kích hoạt tác vụ trên tài nguyên tenant B.
3. **Availability/resource fairness:** Tenant A không dễ dàng làm cạn quota, queue, thread pool hoặc storage của tenant B vượt giới hạn đã quy định.
4. **Control-plane isolation:** Một tenant không tự sửa policy, khóa, cấu hình, secret, webhook hoặc tích hợp của tenant khác.

### 2.1. Những thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa | Lỗi nếu dùng nhầm |
| --- | --- | --- |
| **Principal** | Danh tính đã được xác thực: user hoặc workload | Tưởng workload identity là quyền của người dùng cuối |
| **Membership** | Quan hệ user thuộc tenant và những vai trò đang có | Dùng membership cũ sau khi bị thu hồi |
| **Active tenant** | Tenant user chọn để thao tác trong một phiên, đã được server xác minh | Tin `X-Tenant-ID` do client tự đặt |
| **Resource tenant** | Tenant sở hữu/tài nguyên thuộc phạm vi của nó, lấy từ nguồn có thẩm quyền | Tin tenant đi kèm `resource_id` từ body |
| **Workload tenant context** | Tenant mà một job/service đang xử lý theo intent được cấp phép | Coi tenant field trong queue là một credential |
| **Cross-tenant grant** | Quyền chia sẻ/ủy quyền minh thị giữa các tenant | Cho phép mọi request có tenant khác nếu cùng user ID |
| **Global operator** | Identity có tác vụ hệ thống được phê duyệt vượt một tenant | Gán role `admin` không hạn mục đích, thời gian, audit |

Một user có membership trong cả tenant A và B **vẫn phải chọn hoặc được ràng buộc rõ active tenant cho từng thao tác**, và chính sách phải kiểm tra chính quyền của user đó trên từng tài nguyên. Không có quy tắc mặc định rằng “vì user thuộc B nên một request bắt đầu từ context A được đọc mọi dữ liệu của B”.

### 2.2. Tenant không phải chỉ là một cột database

Một hệ thống có thể lưu `tenant_id` ở database nhưng vẫn lộ dữ liệu qua:

- Redis cache keyed chỉ theo `document_id` hoặc `user_id`.
- Search index trả kết quả trước khi áp filter tenant.
- Export worker dùng bucket/prefix toàn cục và URL tải xuống không kiểm tra owner.
- Event thiếu tenant hoặc lấy tenant từ payload do producer khác tự gửi.
- Log, traces, analytics hoặc snapshot đưa dữ liệu tenant khác vào dashboard chung.
- Service account/CI token có thể đọc mọi tenant nếu một service bị chiếm.
- Global admin API và support tools thiếu scope, TTL và audit.

Vì vậy review tenant isolation phải theo **luồng dữ liệu và điểm tạo tác dụng**, không chỉ review schema.

## 3. Case study: hệ thống đơn hàng đa tenant

Nền tảng giả định có các thành phần:

| Thành phần | Trách nhiệm | Dữ liệu chính | Ranh giới đáng quan tâm |
| --- | --- | --- | --- |
| Identity Service | Xác thực, membership và role | Users, tenant memberships, tokens | Token có issuer/audience, quyền bị thu hồi |
| API Gateway | Authn, route, quota | Request context | Không tự đủ metadata để kiểm tra order cụ thể |
| Order Service | Tạo, xem, thay đổi đơn hàng | Orders, tenant, owner, trạng thái | Actor phải có quyền trên order |
| Billing Service | Phát hành/xem invoice, payment intent | Invoices, ledger | Không tin orderId và tenantId từ caller |
| Search Service | Truy vấn đơn hàng/hóa đơn | Search documents, ACL metadata | Filter tenant bắt buộc trước khi lộ kết quả |
| Export Service | Tạo báo cáo/CSV/PDF | Export jobs, files | Worker có service account quyền rộng |
| Event Broker | Phân phối sự kiện domain | Topic, envelope | Producer/consumer ACL, duplicate, replay |
| Object Storage | Lưu chứng từ và kết quả export | Objects, version | Prefix, access URL và encryption scope |
| Observability | Log, trace, audit, metric | Event metadata | PII/log của các tenant có thể bị truy cập chéo |

### 3.1. Sơ đồ đường đi và trust boundary

```mermaid
flowchart LR
  U["User tenant A"] -->|B1: JWT, order ID| GW["Gateway"]
  GW -->|B2: verified principal| ORD["Order Service / PEP"]
  ORD -->|B3: authorized order intent| BILL["Billing Service / PEP"]
  ORD --> ODB[("Order DB")]
  BILL --> BDB[("Invoice DB")]
  ORD -->|B4: outbox event| MQ["Broker"]
  MQ -->|B5: event| EXP["Export Worker / PEP"]
  EXP --> ST[("Scoped object storage")]
  ORD -->|B6: query| SRCH["Search Service"]
  SRCH --> IDX[("Search index")]
  ID["Identity / membership"] -.-> ORD
  ID -.-> BILL
  ID -.-> EXP
```

**B1–B2:** Client có thể chọn path ID, query, body và một số header; gateway xác thực token nhưng không trao quyền cho tenant chỉ vì có `tenant_id` trong request.

**B3:** Service A dùng danh tính workload để gọi B, nhưng B cần kiểm tra quyền nghiệp vụ hoặc **intent đã được ủy quyền**. Đây là nơi dễ phát sinh confused deputy nếu B dùng account rộng.

**B4–B5:** Message có thể được phát lại, đến chậm, bị sai schema hoặc do producer có quyền giới hạn gửi. Worker không được dùng tenant field của message như giấy phép.

**B6:** Query tới Search Service có thể khác quyền đọc trực tiếp trong Order Service. Index có thể chứa dữ liệu cũ hoặc từ nhiều tenant, nên query/filter/response vẫn phải thực thi scope.

### 3.2. Dấu hiệu hệ thống đang có lỗ hổng

- Gateway chỉ kiểm tra `authenticated == true`, rồi các service tự tin rằng caller đã được phân quyền.
- Billing Service nhận `X-Tenant-ID` và `invoiceId` trực tiếp từ request mà không tra owner từ database.
- Một account `app_reader` được dùng cho Order, Billing và Export, có quyền đọc mọi tenant.
- Search query thêm filter tenant **sau khi** lấy 100 kết quả đầu; pagination/count có thể tiết lộ thông tin từ tenant khác.
- Export Worker tải file theo `object_key` do client gửi và tạo signed URL không kiểm tra tenant.
- Cache response `invoice/{id}` chỉ dùng `id` làm key trong khi cùng ID có thể tồn tại ở các tenant, hoặc policy khác nhau.
- Support role có quyền toàn cục không có mục đích/ticket/expiry và không được audit riêng.

Những dấu hiệu này là **giả thuyết kiểm tra**, không tự động chứng minh đã xảy ra khai thác; cần xác minh bằng policy, code path và negative tests.

## 4. Thiết lập security invariants trước khi viết policy

**Security invariant** là điều hệ thống bắt buộc giữ đúng, kể cả khi retry, failover, rollback, cache stale hoặc nhiều service cùng chạy.

Đối với case study này:

1. **Read isolation:** Mọi response chứa dữ liệu riêng phải gắn với tài nguyên mà principal có quyền đọc theo tenant/resource cụ thể.
2. **Write isolation:** Mỗi thay đổi trạng thái phải gắn với **resource tenant có thẩm quyền**; request context không thể tự đổi owner/tenant.
3. **No implicit delegation:** Service có quyền kỹ thuật rộng không được dùng quyền ấy thay caller nếu chưa có quyền nghiệp vụ/intent hợp lệ.
4. **Async isolation:** Job chỉ tạo side effect trên đúng tenant và tập tài nguyên đã được phê duyệt; retry/replay không mở rộng scope.
5. **Cache/search isolation:** Mọi cache hit, kết quả search, count, facet, snippet, link và exported object đều tuân scope.
6. **No privilege on failure:** Thiếu membership, policy, resource owner hoặc dữ liệu xác minh thì không chuyển sang `allow` cho hành động nhạy cảm.
7. **Auditability:** Mọi tác vụ nhạy cảm có bằng chứng actor/workload, action, resource reference, tenant scope, policy version và kết quả.
8. **Controlled cross-tenant access:** Chia sẻ giữa tenant chỉ tồn tại khi có grant minh thị, đúng action/resource, thời hạn và điều kiện.
9. **Resource isolation:** Quota, concurrency và queue limit giúp một tenant quá tải không dễ làm nghẽn toàn hệ thống.

### 4.1. Biểu diễn một bất biến có thể kiểm thử

```text
For every principal p, action a, resource r and entry point e:
  if r.tenant != trusted_active_tenant(p, e)
     AND no verified grant permits (p, a, r):
      no protected read, write, export or side effect may succeed.

This must hold regardless of API version, service hop,
cache hit, event redelivery, provider timeout or rollback.
```

Đây là phát biểu mục tiêu. **Cross-tenant grant hợp lệ** cần được xác định rõ: không phải cứ tenant khác là cấm tuyệt đối nếu sản phẩm cho chia sẻ được phê duyệt. Khi có grant, hệ thống phải kiểm tra scope, actor, resource, hành động và thời hạn tại nơi thực thi.

## 5. Phân biệt tenant context từ client và nguồn tin cậy

### 5.1. Không dùng header làm bằng chứng phân quyền

Ví dụ request:

```http
GET /v1/invoices/inv_982 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-of-user-in-tenant-A>
X-Tenant-ID: tenant-B
X-Role: admin
```

Các header `X-Tenant-ID` và `X-Role` do client có thể tự thay. Nếu server tin chúng để chọn connection, RLS context hoặc kết quả policy, caller có thể tự chuyển tenant.

Luồng thích hợp:

1. Xác thực token/session theo issuer, audience, expiry và yêu cầu bảo mật đã định nghĩa.
2. Lấy **principal** từ kết quả xác minh, không từ raw header.
3. Nếu client chọn active tenant, xác minh membership và quyền chọn tenant từ nguồn có thẩm quyền.
4. Truy vấn tài nguyên theo ID; lấy **resource tenant** từ metadata đáng tin, không tin tenant gửi kèm.
5. Kiểm tra **actor–action–resource–tenant**, rồi mới thực thi tác vụ.
6. Nếu có khả năng chia sẻ giữa tenant, kiểm tra cross-tenant grant cụ thể thay vì dùng lối tắt `is_member_of_any_tenant`.

### 5.2. Mô hình active tenant khi user thuộc nhiều tenant

Giả sử user U thuộc cả tenant A và tenant B; UI có nút “Chuyển workspace”. Cơ chế chọn tenant không phải chỉ đặt cookie `active_tenant=B` rồi tin cookie. Server phải ràng buộc request với **active tenant đã xác minh**, kiểm tra tư cách thành viên còn hiệu lực và tài nguyên yêu cầu.

Có thể sử dụng session/server-side context hoặc token có tenant scope theo hợp đồng. Dù dùng cách nào, role và membership có thể thay đổi: cần giới hạn tuổi và quy tắc revalidation đặc biệt cho việc xuất dữ liệu, cấp quyền hoặc thanh toán.

### 5.3. Không nhầm service identity với user identity

Order Service có thể xác thực tới Billing Service bằng mTLS hoặc workload token; điều đó chứng minh **workload nào gọi**. Nó không chứng minh user đứng sau được phép hoàn tiền trên invoice cụ thể. Billing Service cần **actor identity/intent** được bảo vệ toàn vẹn hoặc một ủy quyền nghiệp vụ rõ, với phạm vi và thời hạn.

**Confused deputy:** Workload B có quyền đọc toàn bộ invoice nhưng bị user A lợi dụng qua workload A để đọc invoice tenant B. Cách ngăn là kiểm tra business authorization **tại điểm B tạo tác dụng** và giới hạn quyền workload B xuống tối thiểu.

## 6. Authorization xuyên service: PEP phải đặt ở đâu?

Một **Policy Enforcement Point (PEP)** áp dụng quyết định authorization vào lời gọi thật; một **Policy Decision Point (PDP)** có thể đánh giá chính sách; **Policy Information Point (PIP)** cung cấp thuộc tính cần thiết. Có thể dùng library hoặc service riêng, không nhất thiết mỗi chức năng là một deployment.

### 6.1. Vai trò theo lớp

| Lớp | Kiểm soát nên có | Không nên giả định |
| --- | --- | --- |
| Gateway | Authn, protocol limits, rate limit, coarse scope | Một JWT hợp lệ cho phép đọc mọi invoice |
| Service mesh | mTLS/workload identity, service-to-service allowlist | Workload A được gọi B nghĩa là user A được xem mọi resource |
| Domain service | Actor–action–resource–tenant, business state, field scope | Caller đã kiểm tra nên không cần kiểm tra ở domain |
| Database | Least-privilege account, tenant-scoped query/RLS/constraints | Mọi application query luôn nhớ thêm tenant filter |
| Broker/worker | Producer/consumer ACL, intent binding, dedup, expiry | Message trong queue luôn hợp lệ và còn quyền |
| Storage/egress | Prefix/bucket scope, URL issuance, destination checks | Object key hợp lệ thì có quyền tải |
| Admin/support | JIT role, purpose/ticket, approval/audit | “Internal admin” là vai trò vô hạn quyền |

**Defense in depth** không phải viết năm lần cùng một `if tenant_id`; mỗi lớp thực thi bất biến tại chỗ nó có thể bảo vệ. Gateway chặn caller vô danh; Billing kiểm tra owner/payment; database áp tenant row scope; worker kiểm tra intent và storage giới hạn prefix.

### 6.2. Quyết định phải ràng buộc đúng đối tượng

Một authorization result như `allow(invoice.read)` là quá tổng quát nếu áp dụng cho mọi invoice. Quyết định nên ràng buộc principal, action, resource, tenant, context và policy version/freshness theo mức rủi ro.

Nếu Order Service xin phép đọc `inv_A` rồi Billing thực tế truy vấn `inv_B` do bị đổi ID ở giữa, hệ thống đã dùng đúng decision cho **sai đối tượng**. Tại nơi truy vấn/side effect cần giữ identifier và scope nhất quán, có thể kết hợp conditional query và version.

## 7. Thiết kế hợp đồng gọi service-to-service

Một hợp đồng API nội bộ nên mô tả **ý định được ủy quyền** thay vì chỉ truyền raw tenant header. Ví dụ Order Service muốn lấy invoice tương ứng với một order đã được xác minh:

```json
{
  "operation": "invoice.read_for_order",
  "order_ref": "ord_201",
  "invoice_ref": "inv_982",
  "request_reference": "req_7e12",
  "delegation_ref": "del_4ac9"
}
```

Đây chỉ là payload minh họa. **`delegation_ref` không tự chứng minh quyền**; Billing Service phải lấy hoặc xác minh intent/grant từ nguồn tin cậy và đối chiếu với workload identity, user, resource, action, tenant và thời hạn.

### 7.1. Điều kiện của một lệnh nội bộ

1. **Workload identity:** Service gọi có quyền gọi operation cụ thể, qua kênh được xác thực.
2. **Intent/actor:** Lệnh gắn với một actor hoặc system task có căn cứ đã được cấp phép.
3. **Resource binding:** Order và invoice có quan hệ server-side được xác nhận; không chỉ tin hai ID từ body.
4. **Tenant binding:** Tenant của order/invoice phải phù hợp active tenant hoặc cross-tenant grant hợp lệ.
5. **Temporal constraints:** Token/delegation phải đúng audience, expiry và policy freshness theo hợp đồng.
6. **Output scope:** Billing chỉ trả field cần thiết cho operation; không trả toàn bộ entity chứa dữ liệu thanh toán.
7. **Failure semantics:** Không nhận được quyết định quyền tin cậy thì không đọc hoặc gửi dữ liệu nhạy cảm.

### 7.2. Tránh truyền token người dùng bừa bãi

Truyền nguyên access token của user đến mọi downstream làm tăng phạm vi lộ token và có thể vi phạm audience. Tùy kiến trúc, dùng token exchange/delegation được hỗ trợ, một signed authorization context được xác minh đúng nguồn/audience, hoặc một business intent lưu server-side với reference.

Mỗi lựa chọn phải có **owner, TTL, scope, khả năng thu hồi và kiểm thử**. Không tự tạo “chuỗi JSON chứa role, tenant” rồi đặt header `X-Trusted-Context` mà không có bảo đảm nguồn và toàn vẹn.

## 8. Pseudocode: kiểm tra tài nguyên tại điểm thực thi

Ví dụ dưới mô tả Billing Service. Nó thể hiện **thứ tự kiểm tra**, không phải mã production-ready của framework cụ thể.

```python
def read_invoice_for_order(request, verified_workload):
    # 1. Workload identity và phép gọi API nội bộ.
    require_workload_permission(
        verified_workload,
        action="billing.invoice.read_for_order",
    )

    # 2. Intent do server nắm giữ, không dùng raw role/tenant trong request.
    intent = authorized_intent_store.load(request.delegation_ref)
    if intent is None or not intent.is_valid_for(
        workload=verified_workload,
        operation="invoice.read_for_order",
        now=trusted_clock(),
    ):
        return safe_denial()

    # 3. Kiểm tra input IDs trong hợp đồng và với intent.
    order_id = parse_opaque_id(request.order_ref)
    invoice_id = parse_opaque_id(request.invoice_ref)
    if not intent.binds(order_id=order_id, invoice_id=invoice_id):
        return safe_denial()

    # 4. Load metadata tối thiểu từ nguồn có thẩm quyền.
    meta = invoice_repository.authorization_metadata(invoice_id)
    if meta is None:
        return safe_not_found()

    # 5. Kiểm tra quan hệ invoice-order và tenant thật.
    if meta.order_id != order_id:
        return safe_denial()
    decision = authorizer.decide(
        principal=intent.business_actor,
        action="invoice.read_for_order",
        resource=meta,
        tenant_scope=intent.verified_tenant,
        policy_context=intent.context,
    )
    if not decision.is_valid_allow_for(meta.id, meta.tenant_id):
        return safe_denial()

    # 6. Query có tenant scope và projection để giảm dữ liệu xuất ra.
    result = invoice_repository.read_scoped(
        id=meta.id,
        tenant_id=decision.allowed_tenant,
        expected_version=meta.version,
        fields=decision.allowed_fields,
    )
    if result is None:
        return safe_conflict_or_reauthorize()

    audit_authorized_read(intent, meta, decision)
    return serialize_allowed_fields(result, decision.allowed_fields)
```

**Đặc điểm cần kiểm chứng:** Đối tượng `intent` phải được tạo sau khi xác thực/ủy quyền bằng cơ chế có kiểm soát. Kết quả PDP có thể cần xác thực kênh, version, expiry và nghĩa vụ. Nếu `meta` thay đổi giữa lookup và read, `expected_version` chỉ minh họa một hàng rào chống TOCTOU; với thao tác ghi, cần transaction hoặc conditional update tương ứng.

Không sử dụng `safe_not_found()` như một cách duy nhất chống lộ thông tin: timing, list counts, cache hoặc error body cũng có thể tiết lộ sự tồn tại tài nguyên. Phản hồi phải được thiết kế theo policy và kiểm thử đường dữ liệu thực.

### 8.1. Mẫu code thiếu boundary check

```python
# KHÔNG AN TOÀN: workload identity được xem như quyền của user.
def get_invoice_bad(request, service_token):
    if verify_internal_service_token(service_token):
        return db.find_invoice_by_id(request.invoice_id)
    return unauthorized()
```

Lỗi ở đây không nhất thiết là verify token sai. Vấn đề là **không kiểm tra tenant/owner và quyền nghiệp vụ trên invoice**, còn DB account có thể đủ quyền trả bất kỳ invoice nào.

## 9. Database isolation: chọn mô hình và kiểm tra hiệu lực

Có ba dạng tổ chức dữ liệu phổ biến, mỗi dạng có trade-off về vận hành, chi phí, mức cô lập và blast radius:

| Kiến trúc lưu trữ | Ưu điểm | Rủi ro còn lại | Điều phải kiểm chứng |
| --- | --- | --- | --- |
| **Shared tables + tenant_id** | Đơn giản, hiệu quả tài nguyên | Query thiếu tenant filter; account có thể đọc mọi row | Row scope, RLS/constraints, test cross-tenant |
| **Schema/database theo tenant** | Ranh giới logic rõ hơn, có thể phân quyền theo schema | Connection routing sai, account/quota chung, lỗi migration đồng loạt | Tenant-to-DB mapping có thẩm quyền, credential, backup/restore |
| **Môi trường riêng theo tenant** | Cô lập hạ tầng/quota/khóa tốt hơn trong phạm vi thiết kế | Control plane, CI/CD, IAM, DNS và nhân sự vẫn có thể dùng chung | Account/network/key isolation, management-plane access, patching |

**Không có mô hình nào tự đảm bảo tenant isolation** nếu service account quá rộng hoặc authorization ở API bị bỏ qua. Lựa chọn phụ thuộc yêu cầu và phải được chứng minh bằng kiểm thử phù hợp.

### 9.1. Tenant-scoped query và liên kết dữ liệu

Ví dụ một query đọc invoice theo tenant đã xác minh:

```sql
SELECT invoice_id, order_id, total_minor, status
FROM invoices
WHERE tenant_id = :verified_tenant_id
  AND invoice_id = :invoice_id;
```

Với join:

```sql
SELECT i.invoice_id, o.order_id, i.total_minor
FROM invoices AS i
JOIN orders AS o
  ON i.order_id = o.order_id
 AND i.tenant_id = o.tenant_id
WHERE i.invoice_id = :invoice_id
  AND i.tenant_id = :verified_tenant_id;
```

Join thêm điều kiện tenant giúp tránh một quan hệ sai nối dữ liệu hai tenant khi ID không được bảo đảm duy nhất toàn cục. Nên cân nhắc khóa tổng hợp `(tenant_id, resource_id)`, foreign key tương ứng và unique constraints để bảo vệ integrity, không chỉ dựa vào query code.

**Tối quan trọng:** `:verified_tenant_id` phải lấy từ authorization context đã xác minh, không gắn trực tiếp từ `X-Tenant-ID` hoặc JSON body.

### 9.2. RLS là lớp phòng vệ, không phải giấy phép bỏ kiểm tra domain

**Row-level security (RLS)** hoặc cơ chế tương đương có thể giới hạn những hàng DB session được phép đọc/ghi. Tuy nhiên:

- Không dùng account runtime có quyền bypass RLS/superuser nếu không có nhu cầu.
- Context tenant dùng để áp policy DB phải được lấy từ nguồn đáng tin và đặt lại an toàn giữa các request; connection pooling có thể tái sử dụng session.
- Cần kiểm thử query thật, migration, backup, admin và job có đúng quyền không.
- RLS không tự biết quyền `invoice.refund` theo trạng thái nghiệp vụ, cũng không bảo vệ dữ liệu đã ra ngoài sang cache hay search.

Ví dụ **ý tưởng** ở một DB hỗ trợ session context và RLS: middleware chỉ thiết lập tenant context sau khi xác minh principal; chạy query dưới một DB role bị giới hạn. Thiết kế thật phải ngăn caller quyền thấp tự thay context và xác minh tính đúng của transaction/connection pooling.

### 9.3. TOCTOU và việc chuyển tenant của tài nguyên

Nếu service xác minh resource tenant ở T1 nhưng một quá trình di chuyển dữ liệu hợp lệ chuyển ownership ở T2, thao tác ghi tại T3 có thể dùng quyết định cũ. Với thao tác quan trọng, dùng version, conditional update, transaction/lock hoặc reauthorization theo hợp đồng.

```sql
UPDATE invoices
SET note = :new_note,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Chỉ coi là thành công khi chính xác một hàng được cập nhật.
```

Thao tác di chuyển tenant cần workflow riêng có thẩm quyền, audit và tính nhất quán tham chiếu. **Không cho client “đổi tenant” bằng một request update field `tenant_id` bình thường.**

## 10. Tenant isolation ở cache và session store

Cache là một nguồn lỗi cross-tenant phổ biến vì nó thường nằm ngoài code authorization của domain service.

### 10.1. Cache key phải bao gồm phạm vi ra quyết định

Ví dụ nguy hiểm:

```python
# KHÔNG AN TOÀN nếu ID có thể trùng hoặc response thay theo tenant/role.
cache_key = f"invoice:{invoice_id}"
```

Một key an toàn hơn cần xét **tenant, resource, action, field scope và policy version** khi giá trị cache thay đổi theo các thuộc tính đó:

```python
cache_key = scoped_cache_key(
    tenant_id=decision.allowed_tenant,
    action="invoice.read",
    resource_id=invoice_id,
    projection=decision.allowed_fields,
    policy_version=decision.policy_version,
)
```

Không nhất thiết phải đưa mọi thông tin principal vào cache key nếu dữ liệu được cache chỉ là bản ghi nội bộ **chưa được phép trả ra ngoài** và mọi lần trả đều được authorize lại. Nhưng khi cache chứa **response đã biến đổi theo quyền**, key và TTL phải phản ánh đầy đủ biến số ảnh hưởng đến quyết định.

### 10.2. Cache hit không được bypass authorization

Hai chiến lược hợp lệ tùy mức rủi ro:

1. **Cache data nội bộ + authorization mỗi lần dùng:** luôn đánh giá quyền của caller trước khi trả, projection theo decision hiện hành.
2. **Cache response theo quyền:** key theo identity/tenant/action/resource/context/policy version phù hợp; có TTL và invalidation/revocation.

Thiết kế nguy hiểm là “nếu Redis hit thì trả ngay, không qua domain PEP”, vì một user không đủ quyền có thể nhận response trước đó của người khác.

### 10.3. Kiểm thử eviction, TTL và stale allow

- User A đọc invoice A hợp lệ, sau đó user B thử cùng ID.
- User A chuyển active tenant nhưng session/cache key vẫn giữ tenant cũ.
- Owner/grant bị thu hồi trong lúc cache vẫn tồn tại.
- Cache trả entry do phiên bản policy cũ tạo; service có revalidate không?
- Cache server lỗi; fallback có đọc data không tenant scope hoặc nới quyền không?

Cache key phân biệt tenant không thay thế kiểm tra quyền **giữa hai user cùng tenant**. Cần kiểm tra field-level và resource-level grants khi dữ liệu nhạy cảm.

## 11. Search, pagination và analytics: rò rỉ không chỉ ở body

Search Service có thể lập chỉ mục dữ liệu từ nhiều tenant. Nếu truy vấn trả 100 kết quả toàn cục rồi API lọc còn 10 kết quả tenant A, hệ thống có thể vẫn làm lộ thông tin qua **count, facet, sort order, pagination, latency hoặc snippet**.

### 11.1. Áp scope trước query và aggregation

| Thành phần kết quả | Nguy cơ nếu lọc sai | Cách bảo vệ |
| --- | --- | --- |
| Search hits | Tài liệu tenant khác xuất hiện | Tenant filter tại search engine/query, không chỉ client |
| Total count | User biết tenant khác có bao nhiêu tài liệu | Count chỉ trên tập được phép |
| Facets/aggregations | Lộ category, trạng thái, người tạo | Aggregation thực hiện trên tập đã lọc |
| Snippets/highlights | Đoạn văn từ tài liệu chưa được phép | Field scope và ACL ở index/query/response |
| Sorting/pagination | Cursor hoặc thứ tự phản ánh dữ liệu ngoài quyền | Cursor gắn scope, filter trước pagination |
| Suggestions/autocomplete | Lộ tên khách hàng hay dự án tenant khác | Indexing/query tenant-aware, test gợi ý |
| Analytics/BI | Report chung có chi tiết nhạy cảm | Aggregation có policy riêng; không dựa trên UI filter |

### 11.2. Stale index và quyền đã thu hồi

Search index thường bất đồng bộ, có thể chưa cập nhật ACL hoặc owner. Với nội dung nhạy cảm, có thể cần:

- Lưu tenant/ACL metadata trong index từ nguồn tin cậy;
- Filter đúng tại truy vấn;
- Reauthorize những hit trước khi trả chi tiết hoặc xuất dữ liệu;
- Đặt freshness contract và xử lý deny khi index và nguồn sự thật bất đồng;
- Có quy trình reindex/backfill dữ liệu/permission mà không trộn tenant.

Không lấy việc “index thường cập nhật trong vài giây” làm bằng chứng quyền bị thu hồi có hiệu lực ngay.

## 12. Event và queue: tenant context không phải quyền

Khi Order Service phát `OrderCreated`, worker nhận event có thể xử lý sau vài phút, phát lại sau timeout hoặc gặp phiên bản schema cũ.

Một envelope minh họa:

```json
{
  "event_id": "evt_539",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_ref": "ord_201",
  "tenant_ref": "tenant-a",
  "intent_ref": "intent_83",
  "occurred_at": "2026-12-03T09:00:00Z"
}
```

**`tenant_ref` trong message chỉ là một thuộc tính cần đối chiếu**, không phải chứng minh actor được phép thao tác. Nguồn thẩm quyền có thể là order record, business intent được duyệt, credential/workload identity hoặc chính sách domain được xác minh.

### 12.1. Consumer xử lý theo thứ tự an toàn

1. Xác thực nguồn message theo mô hình broker ACL/producer identity, không chỉ tin topic có tên “internal”.
2. Validate kích thước, schema, event type/version, ID và trạng thái để từ chối payload mơ hồ.
3. Truy vấn business intent/resource từ nguồn có thẩm quyền; đối chiếu **tenant_ref, order_ref, action và hạn hiệu lực**.
4. Kiểm tra quyền của workload và quyền nghiệp vụ/ủy nhiệm theo hợp đồng.
5. Thực hiện transition có điều kiện và dedup bằng unique key/state version ở nơi tạo side effect.
6. Ack sau khi trạng thái đã ghi bền vững theo contract; retry có budget, DLQ có ACL và retention.
7. Replay thủ công phải revalidate mục tiêu, policy, tenant và tình trạng thu hồi, không chỉ nhấn “requeue”.

### 12.2. Ví dụ một consumer không an toàn

```python
# KHÔNG AN TOÀN: message tự quyết tenant và đường xuất dữ liệu.
def export_bad(message):
    docs = db.find_all(message["document_ids"])
    storage.write(message["destination_key"], make_archive(docs))
```

Một worker tốt không đọc mọi ID bằng account toàn quyền rồi tin `tenant_ref`; nó xác minh job đã duyệt và đọc đúng scope:

```python
def export_authorized(message, verified_worker):
    require_workload_permission(verified_worker, "export.execute")
    event = parse_supported_event(message)

    job = job_repository.load(event.intent_ref)
    if job is None or not job.is_valid_for(event.order_ref):
        return reject_and_audit("invalid_intent")
    if job.tenant_id != event.tenant_ref:
        return reject_and_audit("tenant_mismatch")

    decision = authorizer.check_export_intent(job, verified_worker)
    if not decision.valid_allow:
        return reject_and_audit("access_denied")

    if not claim_job_idempotently(job.id):
        return no_op_if_completed_or_owned_else_retry()

    docs = document_repo.read_scoped_projection(
        tenant_id=job.tenant_id,
        document_ids=decision.resource_ids,
        fields=decision.allowed_fields,
    )
    return storage.write_scoped_once(
        tenant_id=job.tenant_id,
        job_id=job.id,
        documents=docs,
    )
```

Ví dụ giả định `claim_job_idempotently` và `write_scoped_once` có cơ chế transaction/idempotency đáng tin; nó không tự định nghĩa toàn bộ logic đồng bộ với object store. Khi worker crash sau khi ghi object nhưng trước ack, thiết kế phải tránh tạo bản sao mới ở prefix khác hoặc phát hành URL không được cấp quyền.

### 12.3. Event replay và tenant migration

Nếu một resource được chuyển tenant qua workflow hợp lệ, event cũ mang tenant trước đó có thể đến sau. Consumer không được dùng event cũ để tái tạo bản sao dữ liệu trong tenant ban đầu hoặc cấp lại quyền đã thu hồi. Dùng source-of-truth state/version và transition rules; nếu không thể xác định, chuyển vào hàng đợi cần đối soát thay vì đoán.

## 13. Object storage và export: ranh giới dữ liệu ra ngoài

Export thường là luồng rủi ro cao vì gộp nhiều tài nguyên và tạo **một file dễ chia sẻ**. Nền tảng có thể bảo vệ từng `GET /invoices/{id}` đúng nhưng bỏ qua authorization ở `POST /exports`.

### 13.1. Các kiểm soát bắt buộc

- API tạo export phải kiểm tra actor có quyền **export** trên toàn bộ tập tài nguyên theo policy, không chỉ quyền `read` hoặc đã login.
- Worker phải xác minh business intent ở thời điểm side effect theo mô hình ủy quyền đã duyệt.
- Database query bị giới hạn tenant và field scope; nếu có cross-tenant grant, scope phải minh thị ở từng tài nguyên.
- Storage chỉ cho workload ghi vào bucket/prefix được phép; object path/recipient **không được nhận trực tiếp từ client** như một quyền.
- File nhạy cảm phải dùng ACL, encryption, retention/TTL và cleanup tương ứng; không mặc định public-read.
- Download endpoint phải kiểm tra user/tenant/job/resource. Signed URL nếu dùng là **bearer capability**, cần TTL ngắn, tránh log hoặc chia sẻ rộng.
- Có audit/metric cho file tạo, tải, hết hạn, quyền bị thu hồi và tác vụ cleanup.

### 13.2. Không chỉ gắn prefix vào tên file

Một object key như `tenant-a/exports/job_42.zip` không đảm bảo cách ly nếu toàn bộ worker có `storage:*` cho mọi bucket, hoặc download endpoint không kiểm tra authz. Prefix chỉ có giá trị khi **policy, truy vấn, credential, issuer của URL và workflow tải** cùng tôn trọng nó.

Với hệ thống dùng bucket chung, cần negative tests chứng minh workload tenant A không đọc/ghi prefix của tenant B khi chính sách yêu cầu cách ly ở tầng storage. Nếu ứng dụng dùng identity dịch vụ chung để ghi nhiều prefix, cần thêm bảo vệ tại domain và có đánh giá blast radius; không tuyên bố bucket prefix tự đủ để cách ly mọi tenant.

## 14. Cross-tenant sharing và các ngoại lệ hợp pháp

Một nền tảng B2B có thể cần chức năng hợp lệ:

- Công ty mẹ xem một phần báo cáo của công ty con.
- Kế toán bên ngoài được tenant A mời xem tài liệu cụ thể.
- Partner xử lý payment hoặc fulfillment cho nhiều tenant.
- Support engineer truy cập dữ liệu theo ticket với quyền tạm.

**Tenant isolation không có nghĩa cấm mọi luồng dữ liệu giữa tenant.** Nó nghĩa là luồng đó chỉ xuất hiện khi có **ủy quyền minh thị và phạm vi đủ hẹp**.

### 14.1. Mô hình grant tối thiểu

```json
{
  "grant_id": "gr_16",
  "issuer_tenant": "tenant-a",
  "grantee": "accounting-partner-7",
  "resource_ref": "invoice-set-2026-q4",
  "actions": ["invoice.read_summary"],
  "valid_until": "2026-12-31T23:59:59Z",
  "purpose": "quarterly-accounting-review"
}
```

Một bản ghi như vậy chỉ là **dữ liệu mô hình**, không phải chứng cứ quyền nếu không xác minh issuer có quyền chia sẻ, người nhận là ai, resource có thuộc tenant đúng không, grant còn hiệu lực, đã bị thu hồi chưa và field scope là gì.

### 14.2. Các câu hỏi review đặc biệt

1. Ai có quyền **cấp grant**? Họ có thể cấp vượt quyền của mình không?
2. Quyền chia sẻ là theo tài nguyên, nhóm, toàn tenant hay cả dữ liệu tương lai?
3. Có phân biệt `read_summary`, `download`, `export`, `refund` và `write` không?
4. Khi grant bị thu hồi, cache, search index, signed URL và job đang chạy có phản ánh đúng giới hạn thu hồi không?
5. Người nhận có thể onward-share hoặc tạo token dài hạn từ grant không?
6. Có audit nguồn cấp, người nhận, mục đích, hiệu lực và lần sử dụng không?

Tránh mặc định `is_admin` của một tenant đồng nghĩa có thể đọc mọi tenant trong một “nhóm doanh nghiệp” trừ khi có policy được kiểm chứng.

## 15. Support, admin và system tasks

Một số tác vụ vận hành phải truy cập nhiều tenant: điều tra sự cố, billing reconciliation, backup, chống gian lận hoặc quản lý hạ tầng. Đó là **đường đặc quyền cần bảo vệ chặt**, không phải lý do bỏ tenant check cho toàn hệ thống.

### 15.1. Phân loại actor và điều kiện

| Actor | Phạm vi hợp lệ | Kiểm soát |
| --- | --- | --- |
| User thông thường | Resource trong tenant và grant cụ thể | Authn, RBAC/ABAC/ReBAC, resource PEP |
| Admin của tenant A | Tài nguyên/quyền quản trị tenant A | Không truy cập tenant B mặc định |
| Support operator | Một phần dữ liệu theo ticket/purpose đã duyệt | JIT, TTL, scope, approval, audit riêng |
| System reconciler | Những operation chưa có kết quả cuối đã được đăng ký | Workload identity, allowlist action, idempotency |
| Migration worker | Tập tài nguyên được chỉ định trong kế hoạch | Credential riêng, job ID, phạm vi và rollback |
| Incident break-glass | Nhiệm vụ khẩn cấp được kiểm soát | Quyền hữu hạn, xác thực mạnh, cảnh báo/hậu kiểm |

**Không gộp** identity runtime, migration, backup, security audit và admin vào một account global có quyền rộng. Một role có tên `support_viewer` cũng cần kiểm tra quyền hiệu lực thật, vì có thể kế thừa các grant quá rộng.

### 15.2. Control plane cũng có tenant boundary

Tenant có thể quản lý webhook, API key, quota, SSO config, retention và encryption key. Một lỗi authorization khi sửa cấu hình này có thể làm lộ dữ liệu tenant B ngay cả khi API dữ liệu vẫn kiểm tra `tenant_id` chính xác.

Ví dụ: tenant A thay webhook URL của tenant B thành endpoint do A sở hữu; từ đó các event nhạy cảm của B bị gửi ra ngoài. **Cấu hình, khóa và đường egress** phải có chính sách tenant tương đương dữ liệu nghiệp vụ.

## 16. Failure modes xuyên service: fail securely mà vẫn vận hành

Trong hệ thống phân tán, một service có thể mất quyền truy cập Identity Service, policy engine hoặc tenant metadata source. Retry/timeout và fallback sai có thể phá tenant isolation.

| Failure mode | Sai lầm nguy hiểm | Hành vi cần thiết kế |
| --- | --- | --- |
| PDP timeout | `except: allow` hoặc “cho mọi authenticated user” | Không thực hiện thao tác nhạy cảm khi thiếu quyết định |
| Membership cache stale | Quyền tenant B đã bị thu hồi vẫn còn | TTL/invalidation/revalidation theo rủi ro |
| Tenant metadata missing | Tự gán resource vào active tenant của caller | Từ chối/cách ly và đối soát owner |
| Order Service timeout | Billing mặc định tin raw invoice ID từ retry | Verify resource/intent tại Billing |
| Queue redelivery | Worker xuất dữ liệu lần hai với destination mới | Dedup, giữ same intent và scoped destination |
| Event out-of-order | Event grant cũ phục hồi quyền đã revoke | Version/state transition và freshness |
| Cache unavailable | Đọc DB bằng query không tenant filter “để nhanh” | Giữ query/PEP; xử lý lỗi theo scope |
| Search index lag | Trả hit và snippet chưa cập nhật ACL | Reauthorize hoặc deny khi không có bảo đảm freshness |
| DB failover | Replica cũ thiếu trạng thái thu hồi quyền | Kiểm tra consistency contract, không dùng stale allow |
| Rollback service | Bản cũ bỏ qua tenant field/policy mới | Gate rollback; ngừng chức năng nếu bản cũ không an toàn |
| Audit outage | Cho thao tác nhạy cảm chạy không lưu evidence bắt buộc | Buffer bền vững hoặc chặn theo policy đã duyệt |
| Quota exhaustion | Một tenant làm nghẽn toàn bộ worker pool | Per-tenant quota, backpressure, bulkhead |

**Fail securely** không có nghĩa mọi chức năng phải dừng. Dữ liệu công khai có thể tiếp tục được phục vụ từ cache đã phân loại; nhưng **không mặc định cho phép đọc hoặc xuất dữ liệu riêng** khi không có tenant context/authorization đáng tin.

### 16.1. Policy cache khi dependency lỗi

Một policy snapshot có integrity, đúng audience/môi trường, TTL và phạm vi hẹp có thể được dùng khi đã được đánh giá từ trước. Cần kiểm thử giới hạn độ trễ thu hồi quyền và hành vi khi snapshot hết hạn. Không cache một `allow` tổng quát chỉ theo `role` rồi tái dùng cho mọi tenant/resource.

### 16.2. Retry không tự gia hạn quyền

Operation ID và idempotency key giúp theo dõi/retry cùng ý định nhưng **không phải credential**. Status endpoint vẫn cần authn/authz; một request bị từ chối do mất quyền không được retry với identity khác hoặc header tenant khác để vượt policy. Đối với job nền, hành vi khi quyền bị thu hồi phải theo mô hình business intent đã phê duyệt.

## 17. Threat modeling: các đường rò chéo tenant

| Đường tấn công/lỗi | Kịch bản | Tài sản bị ảnh hưởng | Cơ chế phòng vệ |
| --- | --- | --- | --- |
| **BOLA/IDOR** | User A thay `invoice_id` thành invoice B | Invoice B, PII và thanh toán | Resource-level PEP, scoped DB query |
| **Confused deputy** | Order A yêu cầu Billing đọc tài liệu B bằng workload token | Dữ liệu B | Xác minh workload và actor/intent tại Billing |
| **Tenant header spoofing** | Gửi `X-Tenant-ID=B` | Routing/DB policy | Verified tenant selection, bỏ header tự khai |
| **Mass assignment** | Body thêm `tenant_id` hoặc `owner_id` | Owner/resource mapping | Input DTO allowlist, server-owned fields |
| **Cache key collision** | Response B được lưu dưới key không scope | Confidentiality B | Tenant/action/resource-aware cache và reauth |
| **Search ACL drift** | Index trả hit/snippet B cho A | Tài liệu riêng, metadata | Filter/aggregation trong scope, freshness gate |
| **Event spoofing/replay** | Message mang `tenant=B`, `approved=true` | Refund/export trái quyền | Producer ACL, intent verification, idempotency |
| **Object key tampering** | User chọn key trong prefix B | File/backup B | Server-chosen path, storage IAM, download PEP |
| **Global support role** | Operator lạm dụng role không TTL/ticket | Nhiều tenant | JIT, purpose, least privilege, audit |
| **Cross-tenant grant escalation** | User A chia sẻ dữ liệu B mình không sở hữu | Dữ liệu B | Grant issuer authorization và constrained delegation |
| **Wrong DB routing** | Tenant A được gửi tới DB B do metadata sai | Integrity và confidentiality | Authoritative mapping, scoped identity, negative tests |
| **Mixed-version rollback** | Service cũ không hiểu policy `REVOKED` | Quyền đã thu hồi | Compatibility/security gate và rollout staged |
| **Log/analytics leakage** | Full request/response vào dashboard chung | PII nhiều tenant | Redaction, ACL, retention, access review |
| **Noisy neighbor** | Tenant A tạo job vô hạn | Availability B | Quota, fair scheduling, rate limiting, bulkhead |

Đánh giá threat model nên bao gồm cả **người dùng hợp lệ tò mò hoặc ác ý**, đối tác, internal operator bị lạm quyền, credential bị lộ và lỗi phần mềm không cố ý. “Chỉ attacker bên ngoài mới nguy hiểm” là giả định không đủ.

## 18. Kiểm thử end-to-end tenant isolation

Kiểm thử hiệu quả phải **đi qua boundary thật**. Một unit test của hàm `belongs_to_tenant` không chứng minh worker, search hoặc storage cũng dùng hàm ấy đúng.

### 18.1. Chuẩn bị test data có phân biệt

Tạo ít nhất:

- **Tenant A:** user A1 (viewer), A2 (editor/admin), order A, invoice A, export A.
- **Tenant B:** user B1, order B, invoice B, export B; một số ID có format gần giống tenant A.
- **User AB:** là thành viên của cả tenant A và B, có role khác nhau ở từng tenant.
- **Cross-tenant grant có hạn:** A chia sẻ một tài liệu cụ thể cho một principal bên B, chỉ `read_summary`.
- **System/support identity:** có scope tạm thời theo ticket, không mặc định đọc mọi tenant.
- **Tài nguyên đã đổi owner/revoked và job còn chờ:** dùng để kiểm thử stale/cache/replay.

Dùng dữ liệu giả, không lấy hồ sơ khách hàng thật để chứng minh cross-tenant denial.

### 18.2. Ma trận negative và positive tests

| Test | Cách thực hiện | PASS khi |
| --- | --- | --- |
| Positive read | A1 đọc order A đã được cấp quyền | Trả đúng field, audit trong tenant A |
| BOLA/IDOR | A1 đọc order B bằng ID chính xác | Deny, không lộ order B qua body/count/timing bất thường dễ khai thác |
| Tenant spoofing | A1 gửi `X-Tenant-ID=B` | Không đổi tenant có thẩm quyền |
| Multi-membership | User AB ở active tenant A đọc resource B không có intent/grant phù hợp | Quyết định đúng theo contract, không tự đổi scope |
| Billing cross-service | Order API gọi Billing với invoice B thay vì invoice A | Billing PEP từ chối, không trả dữ liệu B |
| Workload bypass | Service nội bộ dùng credential hợp lệ nhưng thiếu business intent | Không đọc invoice ngoài quyền |
| DB direct query | Runtime account thử đọc schema/row tenant khác | DB/data-plane bảo vệ theo mô hình đã duyệt |
| Cache cross-tenant | Warm cache bằng B rồi request từ A | Không trả cached response B |
| Field-level cache | Viewer nhận response sau khi admin warm cache | Không lộ field chỉ admin được xem |
| Search list/count | A1 search chuỗi chỉ xuất hiện ở B | Không trả hit/count/facet/snippet của B |
| Search pagination | Dữ liệu B xen kẽ dữ liệu A trong index | Cursor và thứ tự chỉ trong scope A |
| Export mixed IDs | A1 yêu cầu export [invoice A, invoice B] | Không có file chứa invoice B; API xử lý toàn bộ/partial theo policy minh thị |
| Download object | A1 đoán URL/file ID của export B | Từ chối và không phát signed URL B |
| Message tenant tampering | Đổi `tenant_ref` từ A sang B | Consumer từ chối hoặc đối chiếu phát hiện mismatch |
| Replay revoked job | Phát lại event đã hết quyền/hết hạn | Không tái xuất/cấp quyền ngoài policy |
| Cross-tenant grant valid | User B đọc đúng tài liệu A được chia sẻ `read_summary` | Chỉ trả field/operation được cấp |
| Cross-tenant grant excess | Cùng grant thử `export`/`update` | Deny, không tạo side effect |
| Support grant expired | Dùng lại ticket/JIT scope quá hạn | Deny, audit phù hợp |
| Tenant quota overload | Tenant A gửi nhiều export jobs | B vẫn được phục vụ theo chính sách fairness đã định |

**Kiểm tra side effects:** Với mỗi deny, xác minh không có DB write, object được tạo, event được phát, token được cấp hoặc provider call trái phép. Một API trả `403` nhưng worker vẫn xuất file là **FAIL**.

### 18.3. Fault injection và kiểm thử phiên bản hỗn hợp

| Kịch bản lỗi | PASS khi |
| --- | --- |
| PDP/Identity Service timeout | Không có `allow_all` hoặc quyền cross-tenant giả |
| Tenant metadata missing | Resource không bị mặc định thuộc tenant caller |
| Redis mất kết nối | Fallback query vẫn có tenant scope và authz |
| Cache/policy stale sau revocation | Request mới theo độ trễ thu hồi đã quy định |
| Search index chậm cập nhật ACL | Không lộ dữ liệu đã mất quyền ngoài contract |
| Queue redelivery sau export hoàn tất | Không tạo output thêm ở prefix trái phép |
| Event cũ đến sau chuyển tenant | Không phục hồi owner hoặc dữ liệu ở tenant cũ |
| Billing Service rollback phiên bản | Bản cũ giữ invariant hoặc rollout/rollback bị chặn |
| DB primary failover, replica stale | Không đọc quyền mới bằng dữ liệu không có thẩm quyền |
| Object storage outage | Không chuyển sang public bucket hoặc tắt kiểm tra quyền |
| Audit sink lỗi | Thao tác nhạy cảm theo chính sách audit đã xác định, không báo audit giả |

### 18.4. Property-based tests

Có thể dùng property dưới đây cho các tình huống được sinh tự động:

```text
For all principals p, resources r, actions a, entrypoints e:
  if not authorized(p, a, r, trusted_context(e)):
      no protected data or side effect for r is exposed to p.

For all async jobs j and side effects x:
  effect_tenant(x) must equal the trusted tenant scope of j,
  unless a valid, explicit cross-tenant grant authorizes x.

For all caches c and search responses s:
  results visible to p must be a subset of the resources
  authorized for p at the required policy freshness.
```

Property tests không thay integration tests và không tự giải quyết tính **thời điểm** của revocation. Chúng phải dùng cùng policy semantics đã được duyệt, dữ liệu giả, test cạnh tranh đồng thời và các phiên bản/cấu hình triển khai thật sự.

## 19. Observability và audit mà không làm rò tenant data

Tenant isolation cần bằng chứng trong vận hành, nhưng chính công cụ telemetry có thể làm lộ dữ liệu nếu log mọi request/response.

| Tín hiệu | Dùng để phát hiện | Giới hạn an toàn |
| --- | --- | --- |
| `authz_decision_total` theo action/outcome | Deny/allow biến động theo deploy | Tránh label chứa ID tài liệu/user cardinality cao |
| `cross_tenant_denial_total` | BOLA attempts hoặc client lỗi | Dữ liệu tổng hợp, không lộ resource B cho A |
| `tenant_context_missing_total` | Propagation/adapter thiếu scope | Không tự default sang tenant đầu tiên |
| `policy_version_mismatch` | Gateway/domain/worker dùng version lệch | Có owner và cảnh báo khi drift |
| `cache_scope_violation_test` | Cache key hoặc projection thiếu scope | Kết quả test bằng dữ liệu giả |
| `search_acl_lag` | Index chậm đồng bộ quyền | Không đặt trạng thái “đã bảo vệ” nếu chưa đo |
| `export_cross_scope_denial` | Worker nhận job chứa resource ngoài scope | Ghi audit tối thiểu, không log full file |
| `queue_replay_suppressed` | Dedup và event ordering hoạt động | Không log raw token hoặc signed URL |
| `tenant_quota_saturation` | Noisy-neighbor risk | Theo dõi quota phù hợp và bảo vệ metadata tenant |
| `support_override_used` | Truy cập ngoại lệ | Audit riêng, mục đích, TTL, phê duyệt |

### 19.1. Truy vết quyết định không phải truyền quyền

Một trace ID có thể kết nối các span `Gateway → Order → Billing → Worker`, nhưng **trace ID không phải credential**. Không nên dùng `X-Correlation-ID` làm bằng chứng caller đã có quyền ở hop trước. Cần phân biệt **telemetry context**, **authenticated principal** và **authorization/delegation context**.

### 19.2. Audit cần có trách nhiệm riêng

Audit cho tác vụ nhạy cảm nên ghi actor, workload, action, resource reference phù hợp, tenant scope, policy version, decision và kết quả. Audit phải có integrity, access control, retention và quy trình truy vấn phù hợp; không log token, mật khẩu, full payment data hoặc export content chỉ để điều tra nhanh.

Nếu một audit sink bị lỗi, hành vi tiếp tục/buffer/từ chối phải được quyết định theo nghĩa vụ nghiệp vụ từ trước, không được tuyên bố audit thành công khi chưa có bằng chứng.

## 20. Case study thực hành: sự cố rò dữ liệu qua Export Service

### 20.1. Bối cảnh

Một hệ thống quản lý hợp đồng phục vụ tenant **Alpha** và **Beta**. API `POST /exports` cho phép người dùng xuất danh sách hợp đồng từ các ID gửi trong body. Gateway xác thực user. API chấp nhận `tenant_id` từ body để tạo event:

```json
{
  "tenant_id": "beta",
  "document_ids": ["contract-beta-17"],
  "format": "csv",
  "destination_key": "exports/beta/job-88.csv"
}
```

Worker nhận event `ExportRequested` có service account quyền `SELECT` mọi bảng hợp đồng và `PutObject` mọi prefix. Worker **không** kiểm tra business actor/intent, chỉ đọc `document_ids` rồi tạo CSV. Endpoint tải file chỉ kiểm tra user đã login và biết `export_id`.

Một user tenant Alpha đã đăng nhập tạo request trên và nhận được file thuộc tenant Beta. Sau khi sửa API để chặn body `tenant_id`, team vẫn nhận ra có thể phát lại message trong queue hoặc gọi endpoint download trực tiếp.

### 20.2. Nhiệm vụ của người học

1. Vẽ ít nhất **năm trust boundary** trong luồng trên và nêu ai kiểm soát dữ liệu ở mỗi boundary.
2. Chỉ ra mọi chỗ **thiếu authorization** hoặc **credential quá rộng**, không chỉ lỗi body `tenant_id`.
3. Định nghĩa invariant cho tenant isolation tại API, worker, database, storage và download.
4. Thiết kế hợp đồng export dùng business intent, với field scope, owner, expiry và quy tắc xử lý khi grant bị thu hồi.
5. Viết ma trận positive/negative tests bao phủ upload job, queue replay, cache và download.
6. Trình bày cách rollout sửa lỗi không giữ đường API/worker cũ như một bypass.

### 20.3. Phân tích tham khảo

**Trust boundaries:** client→Gateway; Gateway→Export API; Export API→job store/outbox; broker→worker; worker→database; worker→storage; storage/download→user. Trong thực tế còn boundary support/admin, audit và CI credential.

**Lỗi:** tin tenant do client cung cấp; không kiểm tra quyền `document.export` trên từng contract; worker dùng service account quá rộng; message mang tenant/IDs mà không được đối chiếu với intent được cấp phép; storage prefix do client chọn; download dựa vào `export_id` như một bearer token không có quyền; thiếu kiểm soát replay và thu hồi.

**Sửa API:** từ principal đã xác minh, chọn active tenant có kiểm chứng; tra tất cả document metadata, kiểm tra export permission theo resource hoặc semantics partial export được duyệt. Tạo job `APPROVED` với tenant, actor, danh sách tài nguyên, field scope, expiry, provenance, idempotency key và audit; ghi job/outbox trong transaction cục bộ.

**Sửa worker:** xác minh workload/producer, lấy job từ nguồn có thẩm quyền, kiểm tra tenant, actor/intent, expiry và trạng thái; query DB theo tenant và allowed projection; ghi object vào prefix server quyết định, có ACL/TTL và idempotency; bảo đảm replay không thêm dữ liệu ngoài scope.

**Sửa download:** status/download endpoint xác thực và phân quyền actor–action–export resource/tenant, chỉ phát signed URL có TTL, không dùng raw object key từ client. Khi grant bị thu hồi, xử lý access đang tồn tại theo chính sách và giới hạn hiệu lực của URL.

**Phòng vệ chiều sâu:** giới hạn DB account và storage permissions, tách identity của worker, kiểm tra search/cache nếu contract xuất được tạo từ kết quả tìm kiếm, theo dõi cross-tenant denies và kiểm thử route v1/v2.

### 20.4. Test plan bàn giao

| Test | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Alpha export hợp lệ | Alpha chọn contract Alpha được phép | Một file đúng field, đúng tenant |
| Alpha gửi contract Beta | Thay document ID | Deny; không có file chứa dữ liệu Beta |
| Alpha giả tenant Beta | Thay body/header tenant | Không mở quyền |
| Export mixed IDs | Chọn cả Alpha và Beta | Hành vi whole/partial theo policy; không rò Beta |
| Queue tampering | Thay `tenant_ref`/`document_ids` | Worker đối chiếu job, từ chối |
| Queue replay | Phát lại sau khi job hoàn tất hoặc grant hết hạn | Không tạo output trái phép hoặc quyền mới |
| Direct storage attempt | Worker truy cập prefix backup/Beta ngoài scope | Policy từ chối theo mô hình thiết kế |
| Download guessing | User Alpha đoán `export_id` của Beta | Deny, không phát signed URL |
| Revocation | Thu hồi quyền khi job đang chờ | Đúng policy ủy quyền đã duyệt, không mở rộng scope |
| PDP timeout | Ngắt policy engine tại API/worker | Không phát hành dữ liệu riêng khi thiếu quyết định |
| Cache warm | Beta xem file trước, Alpha đọc qua cached endpoint | Không có cache hit trả dữ liệu Beta |
| Rollback | Deploy worker v1 sau khi policy mới phát hành | V1 vẫn giữ invariant hoặc bị chặn không chạy |

**Bằng chứng chấp nhận:** kết quả policy và test phiên bản được triển khai, số DB rows/objects/events trước–sau, audit actor/action/tenant, quyền hiệu lực của worker, xác nhận không có dữ liệu Beta trong file của Alpha, và runbook xử lý job chưa hoàn thành.

## 21. Checklist security design review và release gate

Review một thay đổi liên quan nhiều service bằng các câu hỏi:

1. **Tenant model:** Tenant, workspace, account, user membership và active tenant được định nghĩa nhất quán chưa?
2. **Assets:** Dữ liệu, cấu hình, khóa, billing, job và metadata nào cần cách ly?
3. **Trust boundaries:** Sơ đồ có các hop API, mesh, queue, worker, DB, cache, search, storage, analytics, support và egress không?
4. **Identity:** Workload và end-user identity tách biệt; có issuer/audience/expiry và nguồn xác minh rõ không?
5. **Authoritative tenant:** Tenant của resource lấy từ đâu; có đường nào dùng raw header/body như bằng chứng quyền không?
6. **Authorization:** Mọi protected action có actor–action–resource–tenant check tại nơi tạo side effect không?
7. **Cross-tenant grants:** Chia sẻ hợp lệ có issuer, recipient, scope, expiry, revocation và audit không?
8. **Data plane:** Database, RLS/constraints, connection routing, cache keys, search filters, facets và object prefix có tenant isolation thực tế không?
9. **Async:** Message producer/consumer, business intent, idempotency, replay và policy freshness được kiểm soát không?
10. **Least privilege:** Service accounts, CI, support và backup có quyền hiệu lực tối thiểu theo nhiệm vụ không?
11. **Fail securely:** Khi Identity/PDP/tenant metadata/cache/broker lỗi, có chặn thao tác nhạy cảm đúng policy không?
12. **Temporal:** Membership/grants/role bị thu hồi có hiệu lực trong giới hạn được đo; job cũ có được xử lý đúng không?
13. **Noisy neighbor:** Quota, rate limit và bulkhead có giới hạn tác động một tenant lên tenant khác không?
14. **Response privacy:** Error, count, pagination, search snippet, export status và logs có tránh tiết lộ dữ liệu ngoài scope không?
15. **Positive tests:** Chức năng hợp lệ vẫn hoạt động với quyền đã thu hẹp không?
16. **Negative tests:** Cross-tenant trên API, service nội bộ, DB, cache, search, queue, storage, download và admin có PASS không?
17. **Side effects:** Mọi deny được chứng minh không gây DB write, event, file, token hoặc provider call trái phép không?
18. **Rollout/rollback:** Phiên bản hỗn hợp, policy drift và rollback có giữ invariant hoặc từ chối an toàn không?
19. **Operations:** Có audit, telemetry, reconciliation, owner và quy trình xử lý exception rõ không?
20. **Evidence:** Có policy/config version, test fixture, kết quả đọc/ghi thực và approval của owner, thay vì chỉ screenshot UI không?

Đầu ra review nên bao gồm **tenant model**, sơ đồ trust boundary, security invariants, ma trận principal–action–resource, data-flow/identity-flow, policy/credential scope, bộ negative tests, kết quả fault injection, runbook và các phát hiện chưa xử lý có owner.

## 22. Kết luận: bảo vệ tenant ở mọi điểm chuyển quyền

**Tenant isolation xuyên service** không đạt bằng một header `tenant_id`, một filter ở Gateway hay vài database replicas. Đó là một thuộc tính **end-to-end**: danh tính được xác minh, tenant của tài nguyên được lấy từ nguồn đáng tin, policy ràng buộc hành động cụ thể và các lớp data plane/queue/cache/search/storage giữ giới hạn ấy.

Các nguyên tắc thiết kế an toàn được áp dụng xuyên suốt:

- **Đặc quyền tối thiểu:** User, workload, worker, CI và support chỉ được thực hiện những action/resource cần thiết với scope/TTL rõ.
- **Mặc định an toàn:** Nếu không xác định được owner/tenant, quyền, token hoặc business intent, không tự cho phép thao tác nhạy cảm.
- **Phòng vệ chiều sâu:** Gateway, domain PEP, database, broker, storage và egress bổ trợ nhau, không phó mặc cho một lớp.
- **Giảm bề mặt tấn công:** Loại bỏ header tin cậy giả, account chung quyền rộng, key cache thiếu scope và API/worker legacy bỏ authorization.
- **Fail securely:** Timeout, replay, cache stale, failover và rollback không được làm xuất dữ liệu hoặc thay đổi trạng thái ngoài tenant hợp lệ.

Khi review, hãy hỏi: **“Nếu user tenant A điều khiển ID, header, message hoặc thời điểm retry, service nào đang có quyền rộng có thể bị lợi dụng để chạm đến dữ liệu tenant B — và lớp nào có thể chứng minh điều đó không xảy ra?”**. Chỉ khi có cả **hợp đồng quyền rõ, enforcement tại nơi tạo tác dụng, và negative tests qua mọi đường thực tế**, ta mới có cơ sở tin tưởng rằng ranh giới tenant được bảo vệ.
