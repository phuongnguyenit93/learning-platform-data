# Interface bảo vệ invariant bảo mật

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **security invariant** (bất biến bảo mật) và vai trò của **interface rõ ràng** trong việc khiến các điều kiện bảo mật được bảo vệ xuyên suốt vòng đời một thao tác.
- Phân biệt một interface chỉ giúp tái sử dụng mã với một interface có **hợp đồng bảo mật**: đầu vào đáng tin, điều kiện tiên quyết, kết quả hợp lệ, tác dụng phụ được phép và hành vi khi lỗi.
- Thiết kế các API có phạm vi quyền nhỏ, bắt buộc đi qua kiểm soát trước khi đọc/ghi tài nguyên, thay vì để caller tự ghép các thao tác rời rạc dễ bỏ sót.
- Xác định ranh giới giữa **authentication, authorization, domain state, persistence, storage và worker**; nhận biết nơi một interface có thể bị bypass.
- Vận dụng **least privilege, secure defaults, fail secure, complete mediation và defense in depth** để bảo vệ invariant cả trên đường trực tiếp và bất đồng bộ.
- Thiết kế **unit, contract, integration và end-to-end tests** cho điều kiện ALLOW/DENY/ERROR, quyền chéo tenant, trạng thái thay đổi, race condition và tác dụng phụ.
- Đánh giá các đánh đổi giữa tính dễ sử dụng của interface, phạm vi đặc quyền, độ phức tạp và khả năng kiểm chứng trước khi triển khai kiến trúc.

## 1. “Interface bảo vệ invariant bảo mật” có nghĩa gì?

**Interface** là ranh giới giao tiếp giữa các thành phần: một hàm, lớp, service API, command handler, message schema hay giao diện đến storage. Interface mô tả **thành phần khác được yêu cầu điều gì**, các điều kiện cần đáp ứng và những kết quả được phép xuất hiện.

**Invariant bảo mật** là mệnh đề cần **luôn đúng tại những thời điểm và phạm vi được quy định**, bất kể hệ thống xử lý một request hợp lệ, request trái quyền, exception, retry hay job chạy trễ. Ví dụ:

> Với tài liệu riêng tư D của tenant B, người dùng A thuộc tenant A và không được chia sẻ D thì **không có đường đọc nào trả nội dung D hoặc cấp một capability đọc D có hiệu lực cho A**.

Một interface bảo vệ invariant không đơn giản là đặt tên `checkPermission()`. Nó thiết kế đường đi dữ liệu và thao tác sao cho:

1. **Input và nguồn thẩm quyền rõ:** không dùng `tenantId` hoặc `role` do client tự gửi làm bằng chứng quyền.
2. **Điều kiện tiên quyết rõ:** danh tính đã được xác minh; tài nguyên có metadata đáng tin; action cụ thể được phân quyền.
3. **Điểm thi hành không tùy chọn:** thao tác nhạy cảm không được xảy ra nếu chưa có quyết định quyền hợp lệ.
4. **Kết quả và hậu điều kiện rõ:** chỉ trả nội dung đúng tài nguyên/phạm vi; không tạo side effect ngoài quyền.
5. **Lỗi không làm mở quyền:** `DENY`, timeout và kết quả không xác định không biến thành `ALLOW`.
6. **Khó dùng sai:** caller không cần tự nhớ nhiều bước rời rạc hoặc thao tác trực tiếp một adapter đặc quyền không bị giới hạn.
7. **Có bằng chứng kiểm thử:** interface có thể được test độc lập, đồng thời được kiểm chứng trong toàn luồng và trên ranh giới hạ tầng.

Đây là tinh thần **clear abstractions**: diễn đạt đúng một khả năng, trách nhiệm và giới hạn bảo mật. Những chi tiết không cần thiết như cấu trúc SQL, đường dẫn bucket hoặc định dạng token của vendor nên được giấu sau một hợp đồng phù hợp, nhưng **các điều kiện an toàn không được giấu đến mức reviewer không còn thấy nơi chúng được thực thi**.

### Ví dụ ngắn

**Thiết kế dễ dùng sai:** controller tự gọi `loadInvoice()`, `isOwner()`, `readObject()`. Endpoint mới có thể quên `isOwner()` mà vẫn gọi `readObject()`.

**Thiết kế rõ hơn:** controller gọi `InvoiceApplication.download(principal, invoiceId)`. Use case tự lấy metadata đáng tin, quyết định quyền cho action `invoice:download`, xác minh trạng thái và chỉ sau đó yêu cầu storage đọc đúng object. Storage adapter còn được giới hạn bởi IAM và scope.

**Điểm quan trọng:** interface thứ hai tốt hơn nếu đường bypass bị kiểm soát. Nếu controller vẫn có quyền truy cập một `storage.readAnyObject(path)` toàn quyền, invariant vẫn có thể bị phá vỡ.

## 2. Định nghĩa invariant trước khi vẽ lớp và đặt tên API

Để thiết kế interface an toàn, trước hết cần trả lời **cái gì phải luôn được bảo vệ**, không chỉ “có cần class mới không”.

### 2.1. Các loại invariant thường gặp

| Nhóm | Invariant có thể kiểm chứng | Tài sản hoặc tác dụng |
| --- | --- | --- |
| **Identity** | Không thực hiện thao tác riêng tư khi chưa có danh tính được xác minh đúng ngữ cảnh | Session, token, workload identity |
| **Object authorization** | User A không đọc/ghi object thuộc tenant B khi thiếu quyền | Hóa đơn, tài liệu, metadata |
| **Action separation** | Quyền xem không tự động cấp quyền export, share, delete hoặc admin | Các thao tác nhạy cảm |
| **Domain state** | Tệp chưa được quét hoặc đơn hàng chưa phê duyệt không được công bố/chuyển tiền | Trạng thái workflow |
| **Delegation** | Quyền được ủy thác không vượt actor, action, resource, tenant, thời hạn và scope | Capability, job, URL ký |
| **Secret handling** | Caller không nhận khóa ký, plaintext secret hoặc quyền đọc secret nếu không thực sự cần | Key, credential |
| **Failure** | Không có quyết định ALLOW hợp lệ thì không phát dữ liệu, job hoặc URL mới | Nội dung và side effect |
| **Consistency** | Metadata và nội dung được sử dụng nhất quán với quyết định quyền theo chính sách | TOCTOU, version, cache |
| **Isolation** | Một worker/job không sửa hoặc tải artifact của job/tenant khác ngoài quyền | File tạm, queue, storage |
| **Audit** | Hành động nhạy cảm có bằng chứng phù hợp, không để lộ secret trong log | Giám sát và điều tra |

Không nhất thiết mọi hệ thống đều có đủ các invariant trên. Với mỗi invariant được chọn, cần mô tả **phạm vi và ngoại lệ được phép**. Ví dụ một hệ thống chủ động cấp bearer capability để chia sẻ tài liệu phải nói rõ ai có quyền phát capability và khi nào người giữ capability được truy cập, thay vì viết quy tắc tuyệt đối cấm mọi truy cập không dùng session.

### 2.2. Mẫu mô tả contract của một thao tác

```text
Operation: downloadInvoice
Caller: authenticated HTTP handler hoặc worker có ủy quyền hợp lệ
Input:
  verified principal (không lấy trực tiếp từ request body)
  invoice ID (opaque ID, không phải đường dẫn hệ thống)
Authoritative metadata:
  invoice.tenant_id, invoice.state, invoice.version, storage key
Preconditions:
  principal được xác minh
  authorizer trả ALLOW cho invoice:download trên invoice cụ thể
  invoice.state == AVAILABLE
Allowed result:
  nội dung đúng invoice được cấp phép
Forbidden effects:
  không đọc/phát nội dung invoice khác; không phát URL tải trái quyền
Errors:
  DENY -> không cấp quyền
  INDETERMINATE/timeout -> không cấp quyền
Consistency:
  phiên bản tài nguyên được đọc phải phù hợp hợp đồng đã chọn
```

Contract này giúp reviewer biết **ai được gọi, dữ liệu nào đáng tin và kết quả cấm nào cần test**. Nếu chỉ viết “trả `bytes` hoặc ném exception”, nội dung bảo mật quan trọng đã biến mất khỏi interface.

## 3. Thiết kế abstraction theo trust boundary

Một hệ thống SaaS đa tenant có nhiều ranh giới: client không tin cậy, API được xác thực, lớp nghiệp vụ, policy service, database, queue, worker và storage. Đặt interface đúng chỗ giúp giữ các bằng chứng tin cậy **không bị đánh tráo** giữa các vùng.

```mermaid
flowchart TD
    U["Client / request chưa đáng tin"] --> T["Transport + token verifier"]
    T --> V["VerifiedPrincipal"]
    V --> APP["Application interface: downloadInvoice"]
    APP --> META["Repository: metadata có thẩm quyền"]
    META --> DB[("Metadata DB")]
    APP --> PEP{"Authorization + state invariant"}
    PEP --> PDP["Policy decision contract"]
    PDP --> PEP
    PEP -->|"DENY / ERROR"| STOP["Không phát dữ liệu / side effect"]
    PEP -->|"ALLOW và state hợp lệ"| S["Scoped storage interface"]
    S --> OBJ[("Private object storage")]
    APP -->|"Export được cấp phép"| J["Job store / queue"]
    J --> W["Worker: xác minh job + scope"]
    W --> S
```

Sơ đồ mang tính logic, không bắt buộc phải tạo một microservice cho mỗi khối. Hãy đánh dấu những **điểm đặc quyền thực tế**:

- **Transport → VerifiedPrincipal:** token hay chứng thư chỉ được chuyển thành danh tính khi đã được kiểm chứng bằng nguồn tin cậy. Body/header do client tự khai không thể tự tạo principal có đặc quyền.
- **Application → policy:** API phải hỏi đúng action, resource và context; quyết định `ALLOW` không được dùng cho một đối tượng khác.
- **Application → storage:** storage không tiếp nhận arbitrary path từ client; access phải được ràng buộc với object đã xác minh.
- **API → job store:** message bất đồng bộ chỉ là tín hiệu; job có scope được giữ ở nguồn đáng tin.
- **Worker → storage:** machine identity phải có quyền tối thiểu và worker phải giữ invariant khi job chạy trễ.

**Lỗi phổ biến:** xây một `FileStorage` toàn quyền và cho mọi module import trực tiếp. Dù lớp nghiệp vụ có `AuthorizedDocumentService`, một đường preview hoặc cron job mới vẫn có thể đọc `FileStorage.get(path)` mà bỏ qua kiểm tra quyền. Interface chỉ có tác dụng bảo vệ khi **kiến trúc, quyền truy cập và kiểm thử** không cho phép cách dùng nguy hiểm đó.

## 4. Interface “khó dùng sai” khác với helper thông thường

Xét một luồng tải file:

| Helper rời rạc, dễ quên | Interface có hợp đồng bảo mật |
| --- | --- |
| `getFile(fileId)` trả metadata, sau đó caller tự đọc | `downloadAuthorizedFile(principal, fileId)` kiểm tra quyền và đọc đúng file |
| `isAuthorized(user, file) -> bool` thiếu action/context | `authorize(principal, action, resource, context) -> Decision` |
| `storage.read(path)` nhận arbitrary path | `storage.readScoped(objectId, expectedVersion)` với key do server quản lý |
| `createSignedUrl(path)` ai cũng gọi được | Issuer chỉ cấp capability sau kiểm tra quyền và scope |
| `queue.publish({"path": ..., "approved": true})` | `createExportJob(actor, boundedResourceIds)` ghi scope có thẩm quyền |
| `updateOrderStatus(newStatus)` không có guard | `approveOrder(verifiedActor, orderId, expectedVersion)` thực thi điều kiện phê duyệt |
| Catch exception rồi trả `True` | `ALLOW`, `DENY`, `INDETERMINATE` và lỗi có semantics rõ |

**Nguyên tắc thiết kế:** API của module nên thể hiện **hành động nghiệp vụ có ý nghĩa bảo mật**, không chỉ các thao tác hạ tầng cấp thấp. Điều này không đòi giấu hoàn toàn repository/storage nội bộ; nó đòi biết rõ **caller nào được phép tiếp cận** và quyền của những thành phần ấy.

### Clear abstraction gồm bốn phần

1. **Trách nhiệm:** component này bảo vệ invariant nào?
2. **Đầu vào đáng tin:** field nào được caller tự chọn, field nào phải có nguồn thẩm quyền?
3. **Hậu điều kiện và lỗi:** nếu thành công/thất bại, cái gì chắc chắn đã/không xảy ra?
4. **Ranh giới bypass:** có đường nào đạt cùng tác dụng mà không qua interface đó không?

Một interface có tên đẹp nhưng dùng `RequestContext` là một dictionary tùy ý, chứa `isAdmin` do caller có thể sửa, **không phải abstraction bảo mật rõ ràng**.

## 5. Phân biệt kiểm soát quyền và năng lực mang theo (capability)

Có hai phương pháp hay gặp khi bảo vệ hành động:

- **Kiểm tra quyền tại thời điểm thực hiện:** service nhận danh tính đã xác minh và object ID, tra chính sách cùng metadata có thẩm quyền rồi thực hiện.
- **Capability được cấp có phạm vi:** sau khi kiểm tra, service phát một bằng chứng hạn chế đối tượng/hành động/thời gian; bên thực thi xác minh capability thay vì hỏi lại policy trong mọi lần.

Không nên coi mọi object có tên `AuthorizedHandle` là capability an toàn. Nếu caller có thể tự tạo `AuthorizedHandle("tenant-B")` bằng một struct/dataclass hoặc truyền chuỗi `approved=true`, kiểu dữ liệu đó **không chứng minh** quyền.

### Bảng đánh giá một capability

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Nguồn phát** | Chỉ thành phần có thẩm quyền mới cấp được hay caller có thể tự chế? |
| **Scope** | Đúng action, object, tenant, audience, resource version hay không? |
| **Thời hạn** | Có expiry và chính sách thu hồi phù hợp không? |
| **Tính toàn vẹn** | Bên thực thi có thể phát hiện capability bị sửa/giả mạo không? |
| **Khả năng chuyển tiếp** | Đây là bearer capability hay ràng buộc với người nhận? Điều này có được công bố rõ không? |
| **Chống phát lại** | Khi tác vụ chỉ được thực hiện một lần, có nonce/state/idempotency thích hợp không? |
| **Bên thực thi** | Storage/worker thực sự kiểm chứng scope, không chỉ tin nhãn “authorized”? |

Trong **cùng trust boundary/process**, một handle nội bộ có constructor hạn chế và logic khép kín có thể giúp tránh dùng sai API. Nhưng nó **không phải biện pháp chống mã độc đã thực thi trong cùng process với quyền tương đương**. Khi qua process/network/queue, phải có xác thực, kiểm tra tính toàn vẹn hoặc lookup trạng thái có thẩm quyền tùy mô hình.

## 6. Ví dụ phản diện: giao diện tiết lộ quá nhiều quyền

Giả sử SaaS có endpoint tải và xuất hóa đơn. Một implementation như sau dễ bị dùng sai:

```python
# PHẢN VÍ DỤ — KHÔNG sử dụng trong production.
def download_unsafe(request, db, storage):
    # Client tự khai tenant và đường dẫn.
    tenant = request.json["tenantId"]
    path = request.json["storagePath"]

    invoice = db.get_by_tenant_and_path(tenant, path)

    # Hàm chỉ kiểm tra user có đăng nhập, không có quyền trên invoice.
    if request.user.is_authenticated and invoice:
        return storage.read_any(path)  # Service account có quyền toàn bucket.
    raise Forbidden()


def export_unsafe(request, queue):
    # Worker được yêu cầu tin cờ approved trong message.
    queue.publish({
        "actorId": request.user.id,
        "paths": request.json["paths"],
        "approved": True,
    })
    return {"accepted": True}
```

Lỗi của thiết kế này **không chỉ** nằm ở một dòng `if`:

- Caller tự chọn đường dẫn vật lý và tenant thay vì sử dụng metadata server có thẩm quyền.
- `is_authenticated` bị nhầm với **object-level authorization**.
- `read_any` cung cấp năng lực rộng không ràng buộc action hay scope.
- Job nhận danh sách path bất kỳ; worker có thể dùng quyền máy thay cho quyền người yêu cầu.
- API có thể enqueue tác vụ trước khi kiểm tra quyền.
- Không mô tả rõ `DENY`, timeout, resource state, quyền bị thu hồi hoặc version.
- Không có ranh giới để kiểm thử **một hành động nhạy cảm chắc chắn không xảy ra sau khi bị từ chối**.

Một cách sửa không đủ là đổi tên `read_any` thành `read_secure`. Tên không tạo ra kiểm soát. Hợp đồng và quyền thật phải thay đổi.

## 7. Mẫu thiết kế: một use case bảo vệ invariant tải hóa đơn

### 7.1. Định nghĩa input và hợp đồng nhỏ

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: str
    tenant_id: str


@dataclass(frozen=True)
class InvoiceMetadata:
    id: str
    tenant_id: str
    state: str
    version: int
    storage_key: str


class InvoiceRepository(Protocol):
    def get_authoritative(self, invoice_id: str) -> InvoiceMetadata | None:
        ...


class Authorizer(Protocol):
    def decide(
        self, principal: VerifiedPrincipal, action: str, invoice: InvoiceMetadata
    ) -> Decision:
        ...


class ScopedStorage(Protocol):
    def read_versioned(
        self, tenant_id: str, object_key: str, expected_version: int
    ) -> bytes:
        ...
```

**Lưu ý quan trọng:** `VerifiedPrincipal` là mô hình dữ liệu bất biến **sau khi xác thực**, không phải bảo đảm mật mã; trong Python một caller có thể tạo dataclass này nếu được chạy cùng process. Việc tạo principal chỉ có ý nghĩa khi nằm ở **ranh giới được kiểm soát** và dịch vụ không tin đối tượng nhận qua mạng chỉ vì đúng kiểu. Tương tự `ScopedStorage` là tên một contract; implementation phải **thực sự** thực thi scope, version và IAM.

### 7.2. Viết use case với điểm quyết định quyền rõ

```python
def download_invoice(principal, invoice_id, repo, authorizer, storage):
    if principal is None:
        raise Unauthorized()

    invoice = repo.get_authoritative(invoice_id)
    if invoice is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.decide(
            principal, action="invoice:download", invoice=invoice
        )
    except AuthorizationDependencyError as exc:
        raise SecurityServiceUnavailable() from exc

    # Chỉ một trường hợp duy nhất cho phép tiếp tục.
    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise SecurityServiceUnavailable()

    if invoice.state != "AVAILABLE":
        raise InvoiceUnavailable()

    # Giới hạn bằng object key/tenant/version do server quản lý.
    # Storage adapter phải bảo vệ quyền IAM và tính nhất quán thực tế.
    return storage.read_versioned(
        tenant_id=invoice.tenant_id,
        object_key=invoice.storage_key,
        expected_version=invoice.version,
    )
```

Ví dụ chỉ mô tả một hợp đồng ứng dụng. `AuthorizationDependencyError` và các exception khác là loại giả định. Production cần xử lý cả lỗi bất ngờ, chính sách ẩn thông tin tồn tại tài nguyên, đồng nhất metadata với content, logging an toàn và transaction/consistency theo độ nhạy.

**Công thức bảo mật được thể hiện rõ:**

```text
verify principal
  -> load authoritative resource
  -> authorize principal + action + resource + context
  -> validate state/version
  -> perform strictly scoped storage operation
  -> return only authorized content

DENY / unknown / dependency error
  -> no content
  -> no signed URL
  -> no export job
```

### 7.3. Tại sao “một hàm” chưa đủ ngăn bypass?

Giả sử `download_invoice` được gọi từ REST nhưng GraphQL resolver lại dùng `storage.read_versioned` trực tiếp. Vì adapter có thể đọc nội dung bằng service identity rộng, GraphQL trở thành một đường bypass.

Có thể giảm rủi ro bằng:

- Chỉ cho các entrypoint gọi **application use case** đã có guard, không đưa storage adapter đặc quyền vào handler tùy ý.
- Đặt phân quyền tại **resource boundary** có khả năng bao phủ nhiều đường, hoặc thiết kế **API yêu cầu scoped grant được xác minh** cho thao tác nhạy cảm.
- Cấp service account/IAM giới hạn để nếu handler bị gọi sai, hậu quả vẫn được thu hẹp.
- Viết integration/E2E tests cho REST, GraphQL, preview, export, worker và đường đọc trực tiếp liên quan.
- Review dependency và quyền thực sự: code review, cấu hình DI, manifest, policy hạ tầng và các đường API/queue.

Interface là **một phần của kiến trúc**, không phải ranh giới bảo mật tự động chống lại mọi caller có cùng đặc quyền runtime.

## 8. Thiết kế state transition để invariant không bị bỏ qua

Không chỉ đọc dữ liệu mới cần contract rõ. Hành động **chuyển trạng thái** thường nhạy cảm hơn vì gây side effect vĩnh viễn.

Ví dụ trạng thái hóa đơn:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit đúng quyền
    SUBMITTED --> APPROVED: approve đúng vai trò và điều kiện
    SUBMITTED --> REJECTED: reject đúng vai trò
    APPROVED --> PAID: markPaid sau xác nhận thanh toán
    REJECTED --> DRAFT: revise theo chính sách
```

**Invariant đề xuất:** không có hóa đơn nào được chuyển từ `DRAFT` sang `PAID` bằng cách tự đặt field `status="PAID"` hoặc gọi một repository update không kiểm tra quyền. Những thay đổi chỉ được phép qua hành động miền nghiệp vụ với tiền điều kiện rõ.

### Anti-pattern: setter trạng thái tùy ý

```python
# PHẢN VÍ DỤ: giao diện cho phép vượt invariant.
def update_invoice(invoice_id, fields, repository):
    repository.update_fields(invoice_id, fields)
    # Caller có thể gửi {"status": "PAID"} dù chưa được duyệt.
```

### Thiết kế hướng hành động

```text
approveInvoice(verifiedApprover, invoiceId, expectedVersion)
markInvoicePaid(verifiedPaymentProcessor, invoiceId, paymentEvidence)
rejectInvoice(verifiedApprover, invoiceId, reason)
```

Các thao tác này cần **kiểm tra quyền và guard trạng thái** tại ranh giới ghi, cập nhật có điều kiện/transaction phù hợp để chống race condition, không chỉ đọc `status` trước rồi ghi tùy ý. Tên hàm có ý nghĩa giúp reviewer đặt câu hỏi: *ai được duyệt, trong trạng thái nào, với chứng cứ nào, và sau lỗi có thể đã duyệt hay chưa?*

### Invariant và tính nguyên tử

Nếu hai request cùng thực hiện `approve` và `reject`, cả hai có thể thấy `SUBMITTED` ở thời điểm đọc. Một interface “đúng” ở tầng application vẫn có thể vi phạm invariant nếu database update không có **optimistic concurrency control**, khóa hoặc transaction nhất quán tương ứng.

Một contract hữu ích cần nói thêm:

```text
approveInvoice:
  preconditions:
    - actor có quyền invoice:approve
    - current_state == SUBMITTED
    - current_version == expectedVersion
  atomic effect:
    - chỉ một chuyển trạng thái được ghi thành công
    - version tăng có kiểm soát
  failure:
    - conflict/denied/error không tạo trạng thái PAID hoặc APPROVED trái điều kiện
```

Điều này cũng là cách kết nối **interface design** với **TOCTOU** và ranh giới giao dịch.

## 9. Interface cho queue/worker: bảo vệ invariant khi bất đồng bộ

Một luồng bất đồng bộ có nhiều thời điểm: request được xác minh khi tạo, job nằm trong queue, worker chạy sau, artifact được ghi và URL tải được phát. Giữa các bước, **quyền hoặc tài nguyên có thể thay đổi**.

### Sai lầm thường gặp

API cho phép client tạo message:

```json
{
  "actorId": "user-A",
  "tenantId": "tenant-A",
  "resourcePaths": ["/storage/tenant-B/invoice.pdf"],
  "authorized": true
}
```

Nếu worker tin `authorized` và `resourcePaths`, một message không đáng tin có thể khiến worker dùng credential của chính nó để đọc hóa đơn B. Đây là **confused deputy** và phá invariant cross-tenant.

### Hợp đồng job được giới hạn

Một interface `createInvoiceExport(verifiedPrincipal, invoiceIds)` nên:

1. Giới hạn tập input, loại bỏ duplicate và kiểm tra kích thước.
2. Truy metadata có thẩm quyền và phân quyền **từng đối tượng** theo action `invoice:export`.
3. Quy định semantics khi một item trái quyền: ví dụ **all-or-nothing** hoặc trả phần hợp lệ minh bạch; không bao giờ chứa item bị cấm.
4. Lưu job với `actor, action, resource IDs, scope, trạng thái, version/expiry` ở nguồn tin cậy.
5. Phát message chỉ chứa `jobId` và thông tin xác thực nguồn phù hợp, không tin đường dẫn/flag do client tự khai.
6. Worker xác minh job hợp lệ và **quyền có hiệu lực tại thời điểm chạy theo chính sách đã công bố**.
7. Worker dùng quyền storage/IAM tối thiểu và ghi artifact riêng tư, gắn owner/scope.
8. Chỉ cấp URL tải kết quả sau khi quyền trên artifact được xác minh.

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Export interface
    participant P as Policy
    participant J as Job store
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>API: createExport([A1, B1])
    API->>P: Check export on each resource
    P-->>API: A1 ALLOW, B1 DENY
    API-->>U: Reject; no authorized job
    Note over J,S: Không có artifact chứa B1
    U->>API: createExport([A1])
    API->>P: Check A1
    P-->>API: ALLOW
    API->>J: Store actor + A1 scope
    API->>Q: Publish trusted job reference
    Q->>W: jobId
    W->>J: Load authoritative job
    W->>P: Check effective permission per policy
    P-->>W: ALLOW / DENY / ERROR
    alt Valid ALLOW
        W->>S: Read only scoped A1
        W->>J: Save private result state
    else DENY / ERROR
        W->>J: Fail job without leaking data
    end
```

### Kiểm soát thời gian và thu hồi

Không có một lựa chọn áp dụng cho mọi sản phẩm. Có hệ thống yêu cầu **kiểm tra lại quyền lúc worker chạy**, có hệ thống cho phép grant đã cấp tiếp tục trong thời hạn và scope định sẵn. Interface phải diễn đạt **hợp đồng hiệu lực** và kiểm thử nó; không để một cờ `approved` tồn tại vô hạn.

Một job đã bắt đầu xử lý còn cần cơ chế **idempotency, tránh xử lý lặp, chống đổi scope và cleanup an toàn**. Việc một thao tác trả `403` ở API không đủ nếu artifact trái quyền đã được worker tạo trước đó.

## 10. Failure semantics là một phần của interface, không phải ngoại lệ tùy tiện

Nhiều lỗi bảo mật bắt đầu từ việc một hàm trả `bool` và caller hiểu “không có kết quả” thành cho phép.

Một hợp đồng quyết định quyền nên phân biệt tối thiểu:

| Kết quả | Ý nghĩa | Hành động nhạy cảm |
| --- | --- | --- |
| `ALLOW` | Chính sách cho phép **đúng yêu cầu** trong phạm vi được xác minh | Có thể tiếp tục sau các guard khác |
| `DENY` | Chính sách xác định không có quyền | Không thực hiện |
| `INDETERMINATE` | Chưa đủ bằng chứng hoặc không xác định | Không thực hiện |
| Timeout/unavailable | Dependency không thể xác minh | Không thực hiện, trả lỗi phù hợp |
| Malformed response | Không thể tin/diễn giải kết quả | Không thực hiện, ghi nhận lỗi an toàn |

“Không thực hiện” nghĩa là **không phát dữ liệu hay tạo side effect trái quyền**, không nhất thiết là một mã HTTP duy nhất. Với policy service tạm thời lỗi, có thể trả `503` thay vì `403`; điều kiện quan trọng là không biến lỗi thành quyền.

### Hợp đồng side effect trước và sau quyết định

Một thứ tự dễ nguy hiểm:

```text
1. createSignedUrl(object)
2. authorize(user, object)
3. nếu DENY thì trả 403
```

Dù bước 3 có trả lỗi, **URL có hiệu lực đã được tạo ở bước 1**. Một interface bảo mật tốt giới hạn việc cấp capability và không cho caller lấy link trước khi quyết định quyền hợp lệ. Tương tự, việc enqueue job trước lúc authorize có thể tạo tác dụng phụ sau khi endpoint đã từ chối.

Khi thao tác có nhiều bước giữa DB và queue, nên thiết kế trạng thái bền vững, transaction/outbox hoặc cơ chế bù/tránh công bố artifact phù hợp. Không giả định có transaction nguyên tử xuyên mọi dịch vụ chỉ vì use case là một hàm.

## 11. Các rủi ro mà type system và abstraction không tự giải quyết

**Type safety hỗ trợ bảo mật, nhưng không tự bảo đảm quyền runtime.** Các phân biệt quan trọng:

1. **Immutable không có nghĩa authentic.** Một `VerifiedPrincipal` dataclass có thể bất biến mà vẫn được caller giả tạo trong cùng process. Cần ranh giới xác thực thật.
2. **Opaque ID không có nghĩa authorized.** UUID khó đoán không thay thế object-level auth.
3. **Private method không chống privileged caller.** Nếu process bị chiếm và có credential toàn storage, private visibility trong ngôn ngữ không tạo isolation OS.
4. **Interface không tự bảo vệ network path.** Một endpoint nội bộ đi thẳng DB/worker có thể bypass PEP.
5. **Scoped name không chứng minh IAM hẹp.** `readScoped` có thể bị implement bằng `readAny` rồi chỉ kiểm tra chuỗi prefix yếu.
6. **Kiểm tra path một lần không chống TOCTOU.** Symlink, object version hoặc quyền thay đổi giữa check và read cần cơ chế nhất quán.
7. **Sơ đồ lớp không thay policy deployment.** Service chạy cùng role admin, mount chung hoặc network mở rộng có thể phá ý định cô lập.
8. **Test mock không thay integration.** Mock `Authorizer` trả `DENY` không chứng minh policy production diễn giải đúng tenant/action.
9. **Không có một “secure abstraction” vĩnh viễn.** Khi thêm route, worker, storage provider hoặc capability, phải review invariant và điểm thực thi lại.

### Khi nào nên dùng type nâng cao?

Một số ngôn ngữ hỗ trợ **newtypes, phantom types, sealed constructors hoặc refinement types** để làm rõ trạng thái như `UnverifiedToken` và `VerifiedIdentity`, `RawInvoiceId` và `AuthorizedInvoice`. Các kỹ thuật này giảm lỗi lập trình do dùng nhầm type, nhưng reviewer cần xác minh **ai có thể tạo type**, dữ liệu xuất phát ở đâu và những gì xảy ra tại ranh giới serialization/network.

Nếu một type được khôi phục từ JSON mà không kiểm tra nguồn, chỉ đổi tên sang `AuthorizedInvoice` không tạo quyền thật.

## 12. Giảm coupling nhưng không đánh mất nơi bảo vệ invariant

Tính modularity tốt giữ **cohesion cao** trong module chịu trách nhiệm bảo mật và **coupling thấp** với chi tiết không liên quan.

| Quyết định | Lợi ích | Cần kiểm tra |
| --- | --- | --- |
| Use case phụ thuộc `Authorizer` interface | Không gắn vào vendor, dễ test `DENY/ERROR` | Caller không được bỏ qua Authorizer |
| Repository chỉ cung cấp metadata có thẩm quyền | Không để controller suy diễn tenant từ request | Query scope, cache, version có đúng không |
| Storage port bị giới hạn theo object/action | Giảm bề mặt quyền của caller | Adapter thực thi scope/IAM chứ không chỉ đặt tên |
| Token verification được tách thành boundary | Ngăn controller tự parse claims chưa xác minh | Creator của verified principal có được bảo vệ không |
| Job store riêng với trạng thái có thẩm quyền | Worker không tin message tùy ý | Nguồn event, idempotency, revocation và scope |
| Tách policy decision và enforcement | Có thể thay provider và review nhất quán | E2E có chứng minh mọi entrypoint đều qua PEP không |
| API domain operation theo action cụ thể | Khó tạo trạng thái vượt quy trình | DB transaction/optimistic locking bảo vệ invariant thật |
| Audit có contract riêng | Truy vết và hạn chế dữ liệu nhạy cảm trong log | Lỗi audit bắt buộc được xử lý theo chính sách |

**Đừng lạm dụng abstraction**: tạo quá nhiều wrapper không có trách nhiệm rõ có thể khiến reviewers không thấy điểm quyết định quyền, khó xác định nhánh lỗi và làm tăng số đường gọi. “Clear” nghĩa là **dễ hiểu đúng và khó dùng sai**, không phải “càng nhiều lớp càng tốt”.

### Chia sẻ logic và điểm enforcement

Một thư viện `isAllowed` dùng chung có thể giảm trùng lặp, nhưng nó **không buộc mọi endpoint sử dụng**. Nếu muốn bảo đảm complete mediation, cần kiểm tra **đường thực thi thật**: application facade, resource service, database permission, capability verifier hoặc các biện pháp tương đương. Có thể dùng nhiều lớp để giới hạn hậu quả khi một đường bị quên.

## 13. Threat modeling cho security invariant của interface

Hãy đặt câu hỏi: **Nếu một caller không đáng tin hoặc một module bị lỗi, nó có thể làm điều gì mà interface đáng lẽ không cho phép?**

| Kịch bản | Invariant bị đe dọa | Nguyên nhân ở interface | Biện pháp và test |
| --- | --- | --- | --- |
| Client tự khai `tenantId=B` | Không truy cập chéo tenant | Trust dữ liệu request làm metadata | Metadata server-side, test A đọc B |
| Endpoint preview gọi `storage.readAny` | Mọi đường đọc phải authorize | Low-level API bị lộ cho handler | Restrict adapter, test alternate route |
| Policy trả unknown hoặc timeout | Lỗi không cấp quyền | Bool/nullable result diễn giải sai | Enum và fault injection |
| Cache `lastAllow` dùng giữa requests | Quyền đúng principal/action/resource | Shared mutable state không đủ key | Request isolation, test xen kẽ A/B |
| Job dùng `approved=true` | Worker chỉ dùng job có scope hợp lệ | Tin dữ liệu queue chưa có thẩm quyền | Signed/verified job hoặc job store, negative tests |
| Bản export chứa item B ngoài quyền | Chỉ export từng object được phép | Chỉ authorize quyền gọi endpoint | Kiểm tra từng ID, inspect ZIP |
| Ghi `status=PAID` qua generic update | State transition được kiểm soát | Setter quá tổng quát | Operation-specific command + transaction |
| Quyền bị thu hồi giữa check và read | Consistency/thu hồi theo hợp đồng | Check/use tách thời gian | Version binding/recheck/transaction, race tests |
| Capability sống quá lâu | Quyền có giới hạn thời gian/scope | API phát token không giới hạn | Bind object/method/expiry, test use/revocation |
| Service identity đọc toàn bucket | Blast radius phải giới hạn | Storage facade không phản ánh IAM | IAM least privilege + staging test |
| Dịch vụ chính lỗi rồi dùng fallback | Không có fail-open | Nhánh lỗi bỏ guard | Fail-secure contract và fallback tests |
| Adapter trả URL có thể log lại | Không rò bearer capability | Result/interface thiếu quy tắc bảo mật | Redaction và kiểm tra log/analytics |

Lập bảng threat model trước khi triển khai giúp xác định **điểm cần thiết kế interface riêng** và **điểm chỉ cần ràng buộc quyền hạ tầng**, tránh thêm lớp trừu tượng không giải quyết một mối đe dọa nào.

## 14. Kiểm thử invariant ở unit, contract, integration và toàn luồng

### 14.1. Unit test của use case

Test từng kết quả quyết định quyền và trạng thái. Phải chứng minh **storage không được gọi** trên nhánh từ chối/lỗi, không chỉ xác nhận một exception được ném.

```python
# Pseudocode pytest: các exception/fixture được định nghĩa trong ứng dụng.
import pytest


class StorageSpy:
    def __init__(self):
        self.calls = []

    def read_versioned(self, tenant_id, object_key, expected_version):
        self.calls.append((tenant_id, object_key, expected_version))
        return b"fake-invoice"


class AuthorizerStub:
    def __init__(self, decision=None, exc=None):
        self.decision = decision
        self.exc = exc

    def decide(self, principal, action, invoice):
        if self.exc:
            raise self.exc
        return self.decision


def test_denied_invoice_never_reads_storage(
    principal_a, repo_with_invoice_b
):
    storage = StorageSpy()
    with pytest.raises(NotFoundOrForbidden):
        download_invoice(
            principal_a, "B1", repo_with_invoice_b,
            AuthorizerStub(Decision.DENY), storage
        )
    assert storage.calls == []


def test_unknown_decision_never_reads_storage(
    principal_a, repo_with_invoice_a
):
    storage = StorageSpy()
    with pytest.raises(SecurityServiceUnavailable):
        download_invoice(
            principal_a, "A1", repo_with_invoice_a,
            AuthorizerStub(Decision.INDETERMINATE), storage
        )
    assert storage.calls == []


def test_policy_timeout_never_reads_storage(
    principal_a, repo_with_invoice_a
):
    storage = StorageSpy()
    with pytest.raises(SecurityServiceUnavailable):
        download_invoice(
            principal_a, "A1", repo_with_invoice_a,
            AuthorizerStub(exc=AuthorizationDependencyError()), storage
        )
    assert storage.calls == []
```

Đoạn test chỉ minh họa, không chạy nguyên trạng do cần fixture và exception của dự án. Bổ sung test dương cho đúng principal/object và kiểm tra storage chỉ được đọc đúng `tenant/key/version`.

### 14.2. Contract tests của từng adapter

| Hợp đồng | Trường hợp thử |
| --- | --- |
| Identity verifier | Token đúng issuer/audience/expiry; token giả/sai scope không sinh verified principal |
| Authorizer | `ALLOW`, `DENY`, `INDETERMINATE`, timeout, malformed response; chỉ ALLOW hợp lệ |
| Repository | ID không tồn tại, tenant đổi, resource version, dữ liệu do client tự khai không được tin |
| Scoped storage | Đọc đúng object/version; IAM từ chối ngoài scope; không có `readAny` accessible ngoài thiết kế |
| Job store | Scope/actor/state do server quản lý, message không thể sửa job đã duyệt |
| Capability issuer | Bind action/object/expiry/audience; không phát link khi chưa có quyết định quyền |
| Audit | Ghi đúng actor/action/result, không log secret hoặc URL có hiệu lực không cần thiết |

Một fake adapter và implementation thật cần thỏa **cùng contract**. Test fake `AuthorizerStub` trả `DENY` không kiểm tra policy thật có nhìn đúng `tenant_id` hay không; phải có integration test cho điều đó.

### 14.3. Integration/E2E: không để đường vòng phá invariant

Kiểm tra từ client và worker tới dữ liệu thực trên môi trường thử:

- User A đọc hóa đơn B qua REST/GraphQL/preview: không nhận bytes hoặc URL được ký.
- User A yêu cầu export gồm A1 và B1: không có B1 trong artifact; semantics của API rõ ràng.
- Message worker bị giả hoặc job cũ bị replay: không tạo hoặc đọc tài nguyên ngoài scope.
- Policy unavailable: không tạo URL ký mới, không enqueue job được coi là đã duyệt.
- User chỉ có quyền đọc thử update/delete/share: không có thay đổi quyền hay trạng thái.
- Quyền bị thu hồi khi job chờ: kết quả đúng hợp đồng hiệu lực; không dựa ngầm vào cờ ALLOW cũ.
- Thử hai request cùng chuyển trạng thái: chỉ một update hợp lệ được ghi theo transaction/version.
- Worker hoặc API có credential quá rộng: test hạ tầng phải phát hiện phạm vi ngoài nhu cầu.

Với test âm, cần đối chiếu **HTTP response, database, queue, artifact, cache, URL ký, storage access và IAM** khi liên quan. Một endpoint trả `403` nhưng đã tạo bản xuất trái quyền vẫn vi phạm invariant.

## 15. Ma trận nghiệm thu cho interface

| ID | Interface/đường | Bất biến | Điều kiện âm | Bằng chứng đạt |
| --- | --- | --- | --- | --- |
| I01 | `downloadInvoice` | Chỉ đọc object được cấp | A tải B1 | Không có bytes/URL B1 |
| I02 | `downloadInvoice` | Lỗi không cấp quyền | PDP timeout | Không gọi storage |
| I03 | `downloadInvoice` | Resource state | A1 chưa `AVAILABLE` | Không trả nội dung |
| I04 | `VerifiedPrincipal` boundary | Danh tính đáng tin | Header tự khai admin | Không sinh principal admin |
| I05 | `Authorizer` adapter | Chỉ ALLOW hợp lệ | Unknown/malformed response | Không tiếp tục thao tác |
| I06 | `ScopedStorage` | Scope dữ liệu | Object key tenant B bằng identity A | Storage/IAM từ chối |
| I07 | REST/GraphQL/preview | Non-bypassability | Cùng B1 qua route khác | Mọi đường từ chối |
| I08 | `createInvoiceExport` | Phân quyền từng item | Input chứa A1 và B1 | Không artifact chứa B1 |
| I09 | Worker job | Scope và nguồn | Message giả/đổi job ID | Không đọc/ghi ngoài job |
| I10 | `approveInvoice` | State machine | Từ DRAFT thành PAID | Không có chuyển trái phép |
| I11 | `approveInvoice` | Atomic update | Hai thao tác tranh chấp version | Một kết quả hợp lệ, không trạng thái trái luật |
| I12 | Signed URL | Capability đúng scope/TTL | A xin URL cho B1; URL hết hạn | Không có capability trái quyền |
| I13 | Cache/replica | Đúng phiên bản quyền | Thu hồi rồi truy cập lại | Theo contract thu hồi, không cấp sai scope |
| I14 | Failover | Fail secure | Dependency mất, dùng backend phụ | Không mở guard |
| I15 | Logging/audit | Không lộ secret | Request bị từ chối | Log có bằng chứng phù hợp, không chứa credential |

Kết quả có thể là `PASS`, `FAIL` hoặc `UNKNOWN`. **UNKNOWN khác PASS**: nếu chưa có bằng chứng về IAM storage, không kết luận interface đã bảo vệ được hệ thống chỉ vì unit tests ở lớp application pass.

### Theo dõi coverage theo invariant

Có thể dùng tỷ lệ:

\[
\text{Coverage đã xác minh} =
\frac{\text{Số trường hợp quan trọng có bằng chứng đạt và còn hiệu lực}}
{\text{Tổng trường hợp quan trọng trong danh mục}}
\times 100\%
\]

Ví dụ danh mục có 20 trường hợp, 15 đã được kiểm thử và đối chiếu side effect thì coverage **trong danh mục đó** là 75%. Con số không phải xác suất ngăn 75% cuộc tấn công. Một đường direct storage chưa kiểm chứng có thể quan trọng hơn nhiều test nhỏ đã pass.

## 16. Quy trình review một interface security-sensitive

1. **Xác định tài sản và hành động.** Đọc, ghi, cấp quyền, xuất dữ liệu, chuyển trạng thái hay phát token?
2. **Viết invariant có thể kiểm chứng.** Ai không được làm gì trên tài nguyên nào, trong điều kiện nào?
3. **Định nghĩa đầu vào.** Phân biệt dữ liệu client tự khai với metadata, danh tính, quyết định có thẩm quyền.
4. **Rút gọn phạm vi API.** Chọn hành động nghiệp vụ rõ thay vì mở một hàm generic có quyền vô hạn.
5. **Thiết kế hậu điều kiện và lỗi.** ALLOW/DENY/ERROR, trạng thái bền vững, side effect và hành vi khi retry.
6. **Xác định điểm enforcement.** API nào, worker nào, storage nào và liệu có alternate route bypass không?
7. **Giảm đặc quyền thực.** Kiểm tra IAM, DB role, UID, filesystem, network và capability; không dừng ở type/interface.
8. **Xét đồng thời và thời gian.** TOCTOU, version, TTL, revocation, job trễ, cache stale, replay.
9. **Viết bộ kiểm thử đa mức.** Unit, contract, integration, E2E, fault injection và kiểm tra side effect.
10. **Ghi quyết định/owner.** Lý do abstraction này tồn tại, tradeoff, rủi ro còn lại và trigger review lại.

### ADR mẫu

```yaml
# Tài liệu quyết định minh họa, không phải cấu hình chạy.
decision_id: ADR-SEC-INTERFACE-002
title: protect-private-invoice-invariants-at-use-case-boundary
status: proposed
assets:
  - private-invoice-content
  - export-artifacts
invariants:
  - no-cross-tenant-read
  - no-publish-before-authorization
  - no-allow-on-authorization-error
entrypoints:
  - rest-download
  - graphql-preview
  - export-worker
decision:
  - require-verified-principal-and-object-id
  - fetch-authoritative-metadata
  - authorize-explicit-action-and-resource
  - use-scoped-storage-contract
  - keep-job-scope-in-authoritative-store
  - verify-revocation-semantics-at-execution
alternatives:
  - raw-storage-from-each-controller
  - optional-security-helper
verification:
  - unit-contract-tests
  - negative-tests-across-all-entrypoints
  - storage-iam-scope-tests
  - policy-timeout-and-concurrency-tests
residual_risks:
  - policy-misconfiguration
  - consistency-between-check-and-read
owner: billing-platform-team
```

## 17. Bài thực hành: sửa interface cho dịch vụ xuất hóa đơn

**Bối cảnh:** Nền tảng SaaS cho nhiều tenant sử dụng `StorageClient.read(path)` và `StorageClient.createSignedUrl(path)` từ nhiều controller. Một helper `canRead(userId, fileId)` trả `True/False`; controller được tùy chọn có gọi helper hay không. `POST /exports` gửi message `{"paths": [...], "approved": true}` cho worker. Worker dùng credential có thể đọc toàn bucket. Một số trường hợp policy service timeout khiến `canRead` trả `True` để “không ảnh hưởng trải nghiệm”.

### Nhiệm vụ

1. **Xác định ít nhất sáu invariant** cho đọc, xuất, chia sẻ, state, lỗi, ủy thác và quyền máy.
2. **Liệt kê điểm bypass** trong REST, GraphQL/preview, URL ký, queue/worker và storage; phân biệt thiếu guard với IAM quá rộng.
3. **Thiết kế lại interface** gồm `VerifiedPrincipal`, `InvoiceRepository`, `Authorizer`, `ScopedStorage`, `createExportJob` và `downloadAuthorizedInvoice`. Nêu rõ ai tạo principal và metadata.
4. **Chỉ ra các hành động không nên có trên public interface**, ví dụ `readAny(path)`, `setStatus(any)` và `approveJob(clientFlag)`.
5. **Định nghĩa semantics lỗi** cho `DENY`, `INDETERMINATE`, timeout, unavailable, malformed response và storage failure; không phát side effect trái quyền.
6. **Vẽ lại luồng direct download và export** có PEP, job store và machine identity tối thiểu. Xác định nơi kiểm tra lại quyền khi job chạy.
7. **Thiết kế ít nhất tám tests**: A đọc B, token sai audience, user chỉ đọc thử export, PDP timeout, URL ký sai scope, job giả, thu hồi khi job chờ, state/version race và worker IAM.
8. **Lập ADR** mô tả vì sao lựa chọn abstraction này tốt hơn các helper rời, cùng giới hạn: code trong cùng process có thể gọi adapter đặc quyền, consistency của dữ liệu và sai cấu hình policy.

### Gợi ý lời giải

- Client chỉ đưa **object ID**; không đưa đường dẫn lưu vật lý làm bằng chứng quyền.
- Lớp xác thực tạo `VerifiedPrincipal` từ credential đã xác minh; lớp metadata lấy owner/tenant/version phía server.
- Use case gọi `Authorizer` với action rõ; **chỉ ALLOW** mới tiếp tục; state guard và scoped storage cũng phải được áp dụng.
- Export API kiểm tra từng object trước khi ghi job, dùng job store có thẩm quyền; message không truyền quyết định `approved=true` chưa được xác minh.
- Worker kiểm tra nguồn, scope và hiệu lực theo chính sách; service identity chỉ có quyền cần thiết. Bản ZIP/output riêng tư đến khi bước cấp quyền tải hoàn tất.
- Unit test xác nhận không gọi storage trên DENY/ERROR; E2E test xác nhận không có **bytes, URL, job, artifact hoặc cập nhật quyền** trái phép.
- Các rủi ro còn lại (policy cấu hình sai, TOCTOU, credential bị chiếm) đòi hỏi phòng vệ chiều sâu, monitoring và kiểm thử hạ tầng.

## 18. Checklist interface bảo vệ invariant bảo mật

- [ ] Đã viết invariant rõ cho principal, action, resource, context và side effect cấm.
- [ ] Mọi dữ liệu có thẩm quyền như identity, tenant, owner, state và storage key có nguồn tin cậy xác định.
- [ ] Public API không mở arbitrary path/secret/role hoặc lệnh cập nhật trạng thái tùy ý không có guard.
- [ ] Interface thể hiện hành động có ý nghĩa nghiệp vụ, trách nhiệm rõ và phạm vi nhỏ.
- [ ] Phân quyền là **điều kiện bắt buộc trước thao tác nhạy cảm**, không phải helper tùy chọn.
- [ ] `ALLOW`, `DENY`, `INDETERMINATE` và lỗi có semantics không mơ hồ; không có fail-open.
- [ ] Không tự cho rằng một dataclass `VerifiedPrincipal` hoặc tên hàm `readScoped` tạo ra ranh giới bảo mật runtime.
- [ ] Storage/IAM/DB thực thi phạm vi quyền phù hợp với hợp đồng, hạn chế hậu quả nếu layer trên bị lỗi.
- [ ] REST, GraphQL, preview, batch, worker, URL ký và đường quản trị liên quan không bypass enforcement.
- [ ] Capability được cấp có authority, scope, action, resource, expiry và cơ chế xác minh phù hợp.
- [ ] Job/queue có nguồn thẩm quyền, actor, scope, state, version và semantics thu hồi rõ ràng.
- [ ] State transition được kiểm soát bằng guard và update có điều kiện/transaction cần thiết.
- [ ] Đã xem cache stale, TOCTOU, race, retry, replay, dữ liệu replica và quyền bị thu hồi.
- [ ] Các nhánh lỗi không phát URL, export, nội dung hoặc thay đổi dữ liệu trái quyền dù response báo từ chối.
- [ ] Có unit, contract, integration và E2E tests, gồm test dương, test âm và fault injection.
- [ ] Test âm đối chiếu bytes, DB, queue, storage, cache, IAM và audit khi liên quan, không chỉ status HTTP.
- [ ] Các đường chưa kiểm chứng được ghi `UNKNOWN` với owner và tiêu chí nghiệm thu.
- [ ] Mỗi thay đổi interface, action, storage provider, policy hoặc workflow phát sinh review lại invariant.

## Kết luận

**Interface bảo vệ invariant bảo mật** là một ứng dụng thực tế của **clear abstractions**: cho phép thành phần khác yêu cầu hành động một cách rõ ràng, nhưng không để họ vô tình hoặc cố ý bỏ qua những điều kiện bảo mật bắt buộc trong phạm vi được bảo vệ. Thiết kế nên bắt đầu từ invariant, nguồn dữ liệu có thẩm quyền, tiền/hậu điều kiện và nhánh lỗi; sau đó mới chọn interface, type, adapter hay service. Khi kết hợp **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, isolation và defense in depth**, các abstraction rõ ràng giúp giảm coupling, giảm bề mặt tấn công và cung cấp bằng chứng có thể kiểm thử về quyết định kiến trúc trước khi triển khai.
