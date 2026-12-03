# Giảm coupling của security-sensitive code

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **coupling** (mức độ phụ thuộc giữa các thành phần) và lý do coupling quá chặt gây rủi ro đặc biệt đối với mã **security-sensitive** như xác thực, phân quyền, quản lý khóa, tạo token, kiểm tra trạng thái tài nguyên và ghi audit.
- Phân biệt **coupling cần thiết để thi hành chính sách** với coupling ngẫu nhiên do dùng chung biến toàn cục, model hạ tầng, API nội bộ hoặc lớp tiện ích có quá nhiều quyền.
- Thiết kế ranh giới module và hướng phụ thuộc để lớp nghiệp vụ sử dụng **hợp đồng bảo mật rõ ràng**, thay vì biết chi tiết cache, database, HTTP, IAM hay nhà cung cấp token.
- Tách trách nhiệm **policy decision** và **policy enforcement** mà vẫn bảo đảm không thể bỏ qua kiểm soát trên các đường truy cập khác nhau.
- Xử lý trường hợp dependency bảo mật trả lỗi, timeout, dữ liệu cũ hoặc kết quả không xác định theo hướng **fail secure**, tránh một thay đổi nhỏ làm nhiều nơi vô tình cấp quyền.
- Đánh giá khả năng thay thế thành phần, kiểm thử âm, tác dụng phụ, quyền máy và tác động khi thay đổi kiến trúc trước khi triển khai.

## 1. Coupling ảnh hưởng an toàn hệ thống như thế nào?

Trong kỹ thuật phần mềm, **coupling** mô tả mức một thành phần phải biết, dựa vào hoặc thay đổi theo thành phần khác. Coupling không tự động xấu: API thực hiện chuyển tiền **phải** phụ thuộc vào quyết định xác thực và phân quyền hợp lệ. Rủi ro xuất hiện khi logic bảo mật gắn quá sâu vào những chi tiết không cần thiết, khiến nó khó kiểm chứng, dễ bị bỏ sót hoặc có hiệu ứng dây chuyền khi một thành phần thay đổi.

**Security-sensitive code** là mã hoặc cấu hình có thể quyết định một chủ thể được làm gì, tài sản nào được bảo vệ, hay mức độ ảnh hưởng khi hệ thống bị lỗi. Ví dụ:

- Kiểm tra chữ ký token, trạng thái phiên và yêu cầu xác thực.
- Phân quyền theo vai trò, quan hệ, tenant, đối tượng, hành động và bối cảnh.
- Phát URL ký, truy cập secret, quản lý khóa, lựa chọn thuật toán mật mã.
- Kiểm soát thay đổi trạng thái như `PENDING_APPROVAL → APPROVED`.
- Áp dụng giới hạn quyền tài khoản dịch vụ, quy tắc IAM và tác vụ quản trị.
- Kiểm tra dữ liệu trước khi phát tệp hoặc trước khi cho phép worker xử lý.
- Ghi bằng chứng audit cho quyết định nhạy cảm.

Nếu logic quyền nằm trong nhiều controller, gọi trực tiếp database, đọc cấu hình từ biến toàn cục và tự quyết định fallback khi policy service timeout, một thay đổi schema hoặc một route mới có thể làm mất kiểm soát ở vị trí không ai để ý.

> **Mục tiêu thiết kế:** Tạo **ít phụ thuộc không cần thiết**, nhưng giữ **mọi phụ thuộc bảo mật bắt buộc** thành những hợp đồng tường minh, dễ phân tích và không thể bị bỏ qua.

### Ví dụ ngắn

Một API tải hóa đơn có thể được triển khai theo hai cách.

**Coupling chặt:** từng controller tự đọc `req.user`, tra bảng `users`, so sánh `owner_id`, lấy cache `isAdmin`, rồi tự truy cập storage. Đường tải PDF, xem trước và xuất ZIP có thể dùng quy tắc khác nhau.

**Coupling được kiểm soát:** các đường truy cập sử dụng một hợp đồng quyết định quyền có tên hành động, principal, resource và context rõ ràng; điểm thực thi quyền nằm trước thao tác nhạy cảm; database/cache/policy service được truy cập qua adapter có semantics lỗi xác định; các đường tới storage vẫn chịu kiểm soát phù hợp.

Việc tách module không tự động làm API an toàn. Điều quan trọng là **hợp đồng và vị trí enforcement**, chứ không chỉ số lượng package hoặc tên class.

## 2. Modularity và layering: ranh giới nào nên rõ?

**Modularity** chia hệ thống thành các khối có trách nhiệm riêng, giao diện nhỏ và lý do thay đổi độc lập. **Layering** sắp xếp thành phần theo mức trừu tượng hoặc vai trò, giúp giới hạn phần nào được gọi phần nào.

Một mô hình tham khảo gồm:

1. **Transport/entry:** HTTP, gRPC, queue consumer, scheduled task.
2. **Application/use case:** thực hiện một nghiệp vụ cụ thể như tải hóa đơn hoặc cấp quyền.
3. **Security contracts:** danh tính đã xác minh, yêu cầu phân quyền, quyết định quyền, chính sách trạng thái.
4. **Domain:** invariant và quyền hành động dựa trên đối tượng/ngữ cảnh nghiệp vụ.
5. **Infrastructure adapters:** token verifier, policy engine, repository, cache, secret store, object storage, audit backend.

Tùy thiết kế, policy và logic domain có thể nằm cùng một domain module hoặc tách thành dịch vụ chuyên trách. Không có một thứ tự layer bắt buộc cho mọi hệ thống. **Hướng phụ thuộc cần ổn định và có thể review**: nghiệp vụ không nên bị buộc biết SQL table, HTTP status của policy provider hoặc định dạng dữ liệu vendor chỉ để quyết định quyền.

### Sơ đồ phụ thuộc đề xuất

```mermaid
flowchart TD
    H["HTTP / gRPC handler"] --> UC["Use case: DownloadInvoice"]
    Q["Queue consumer"] --> UC
    UC --> AC["Authorization contract"]
    UC --> RC["Repository contract"]
    UC --> SC["Storage contract"]
    UC --> AU["Audit contract"]
    AC -. "implements" .-> PA["Policy adapter"]
    RC -. "implements" .-> RA["Database adapter"]
    SC -. "implements" .-> SA["Object storage adapter"]
    AU -. "implements" .-> AA["Audit backend adapter"]
    PA --> PE["Policy engine / IAM"]
    RA --> DB[("DB")]
    SA --> OS[("Storage")]
    AA --> LOG[("Audit system")]
```

Đường nét đứt từ contract đến adapter trong hình chỉ quan hệ **thực thi giao diện**. Về **phụ thuộc mã nguồn**, adapter thường phụ thuộc vào contract, còn use case phụ thuộc vào contract; hệ thống khởi tạo sẽ nối các implementation tương ứng. Chiều gọi lúc chạy có thể đi từ use case sang adapter. Phải phân biệt **compile-time dependency** và **runtime call** để tránh hiểu nhầm layering.

Một điều kiện then chốt: cả handler và queue consumer **đều** phải đến use case hoặc enforcement tương đương. Nếu một endpoint “tối ưu” gọi thẳng `StorageAdapter.read` bằng quyền máy rộng, sơ đồ kiến trúc không còn phản ánh bảo mật thực tế.

## 3. Những dạng coupling cần phát hiện khi review

| Dạng coupling | Biểu hiện trong security-sensitive code | Rủi ro |
| --- | --- | --- |
| **Implementation coupling** | Business logic import SDK policy/IAM/token vendor cụ thể | Đổi vendor hoặc API dễ làm sai semantics quyền |
| **Data/schema coupling** | Controller truy vấn trực tiếp bảng quyền, dựa vào cột `is_admin` | Schema đổi hoặc dữ liệu stale làm quyết định lệch |
| **Control-flow coupling** | Bảo mật chỉ hoạt động nếu middleware chạy đúng thứ tự | Một route/gRPC/worker bỏ middleware có thể bypass |
| **Temporal coupling** | Kiểm tra quyền một lần rồi dùng mãi; job chạy sau lâu | Thu hồi quyền, TTL và TOCTOU bị bỏ sót |
| **Shared-state coupling** | Singleton `currentUser`, cache `lastAllow`, flag toàn cục | Rò rỉ quyền giữa request/tenant |
| **Infrastructure coupling** | Domain code biết bucket path, Redis key, SQL, HTTP status vendor | Khó thử nhánh lỗi và khó thay đổi môi trường |
| **Deployment coupling** | Thay cấu hình policy đồng thời yêu cầu sửa nhiều service | Version drift và cửa sổ fail-open |
| **Privilege coupling** | Nhiều module dùng chung service account đọc mọi tài nguyên | Lỗi một module có thể ảnh hưởng toàn hệ thống |
| **Failure coupling** | Authentication/authorization bị trộn với telemetry không bắt buộc | Lỗi dịch vụ phụ làm bỏ kiểm tra hoặc gây gián đoạn sai cách |

**Không phải mọi coupling cần loại bỏ.** Use case tải hóa đơn phải phụ thuộc vào một quyết định quyền hợp lệ trước khi phát dữ liệu. Mục tiêu là làm phụ thuộc đó **bắt buộc, đúng phạm vi và dễ kiểm chứng**, đồng thời giảm những phụ thuộc vào trình tự gọi, cache ẩn hoặc chi tiết provider.

## 4. Phản ví dụ: mã bảo mật dính chặt vào controller và hạ tầng

Giả sử nhiều controller xử lý cùng loại tài liệu. Mỗi controller thực hiện riêng một đoạn như sau:

```python
# PHẢN VÍ DỤ: minh họa thiết kế không an toàn.
def download_invoice_unsafe(request, database, redis, storage):
    invoice = database.query(
        "SELECT * FROM invoices WHERE id = ?", request.path["invoice_id"]
    )

    # Quyền nằm rải rác trong controller; đọc cache theo user_id đơn thuần.
    admin = redis.get("admin:" + request.user.id)
    if invoice.owner_id == request.user.id or admin == "true":
        return storage.get(invoice.storage_path)

    # Tránh làm gián đoạn khi cache lỗi?
    if redis.unavailable:
        return storage.get(invoice.storage_path)  # FAIL OPEN

    raise Forbidden()
```

Các vấn đề thiết kế gồm:

1. **Policy nằm trong controller:** endpoint preview hoặc export mới phải sao chép logic và dễ quên một điều kiện.
2. **Dependency vào schema:** controller biết `owner_id` và truy vấn SQL trực tiếp.
3. **Cache key thiếu ngữ cảnh:** `admin:<user>` có thể không phân biệt tenant, scope hoặc phiên bản quyền.
4. **Fallback nguy hiểm:** cache lỗi biến thành quyền đọc hóa đơn.
5. **Phạm vi quyền storage quá mạnh:** `storage.get` có thể đọc toàn bộ hóa đơn bằng service account chung.
6. **Không có hợp đồng lỗi:** timeout, không xác định, không tồn tại hoặc denied bị xử lý bằng nhánh riêng ở từng handler.
7. **Khó kiểm thử:** muốn test authz phải dựng thật database/Redis/storage hoặc giả lập nhiều chi tiết cùng lúc.

Một cách sửa chưa đủ là “chuyển toàn bộ hàm vào `utils/security.py`”. Đó có thể chỉ là **đổi vị trí coupling**, vẫn giữ logic phụ thuộc rộng và có thể bị gọi sai. Cần định nghĩa rõ **ai quyết định** và **ai thực thi**.

## 5. Tách quyết định quyền khỏi chi tiết hạ tầng

Một ranh giới hợp lý là hợp đồng `authorize` có ngữ nghĩa ổn định:

```text
authorize(
    verified_principal,
    action,
    authoritative_resource_attributes,
    relevant_context
) -> ALLOW | DENY | INDETERMINATE
```

Những phần cần quy định rõ:

- **Principal** phải được xây dựng từ nguồn danh tính đáng tin, không phải `user_id` do client tự khai.
- **Action** là tên quyền có nghĩa nghiệp vụ như `invoice:download` hay `invoice:share`, không chỉ một chuỗi route HTTP.
- **Resource** gồm ID và thuộc tính có thẩm quyền (tenant/owner/trạng thái), không lấy metadata không xác minh từ request.
- **Context** chỉ gồm dữ liệu liên quan quyết định: phạm vi tenant, loại quan hệ, policy version, thời hạn, trạng thái workflow.
- **Decision** chỉ có `ALLOW` mới cho tiếp tục; `DENY` và `INDETERMINATE` phải không cấp quyền.
- **Failure semantics** cho timeout, provider unavailable, malformed response phải tường minh.
- **Hiệu lực** cần quy định TTL, cache, quyền thu hồi và trường hợp phải đánh giá lại khi thực thi job.

Một adapter dùng OPA, IAM vendor, database hoặc engine nội bộ có thể triển khai hợp đồng này, nhưng **không được âm thầm chuyển một lỗi provider thành `ALLOW`**. Hợp đồng ổn định bảo vệ logic nghiệp vụ khỏi thay đổi không liên quan và giúp kiểm thử cùng một bộ tình huống khi đổi provider.

### Những thứ không nên gộp trong một interface

Tránh interface có tên `SecurityManager` với hàng chục phương thức như `verifyJwt`, `fetchInvoice`, `sendEmail`, `audit`, `flushCache`, `setRole`. Nó tạo một **god object** khiến nhiều module lệ thuộc vào nhau và làm mờ quyền.

Nên có giao diện nhỏ theo trách nhiệm: `IdentityVerifier`, `Authorizer`, `InvoiceRepository`, `ScopedStorage`, `AuditRecorder`. Nhưng cũng không chia quá vụn đến mức một hành động đơn giản phải đi qua mười wrapper không có ý nghĩa: **economy of mechanism** yêu cầu đơn giản đủ để review.

## 6. Ví dụ mã: use case nhận phụ thuộc qua contract

### Bước 1 — Định nghĩa đối tượng và quyết định tối thiểu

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
class ResourceAttributes:
    id: str
    tenant_id: str
    owner_id: str
    state: str
    version: int


class Authorizer(Protocol):
    def evaluate(
        self,
        principal: VerifiedPrincipal,
        action: str,
        resource: ResourceAttributes,
    ) -> Decision:
        ...


class InvoiceRepository(Protocol):
    def get_attributes(self, invoice_id: str) -> ResourceAttributes | None:
        ...


class ScopedStorage(Protocol):
    def read_invoice(self, invoice_id: str, expected_version: int) -> bytes:
        ...
```

Các interface trên chỉ minh họa. `VerifiedPrincipal` **phải do lớp xác thực đáng tin tạo**, không được xây trực tiếp từ JSON gửi đến. `ResourceAttributes` phản ánh metadata được bảo vệ phía server. Mã thực tế cần quyết định rõ loại phiên bản, thời gian hiệu lực và các hành động được hỗ trợ.

### Bước 2 — Thực thi use case với enforcement rõ ràng

```python
def download_invoice(
    principal: VerifiedPrincipal,
    invoice_id: str,
    repo: InvoiceRepository,
    authorizer: Authorizer,
    storage: ScopedStorage,
) -> bytes:
    if principal is None:
        raise Unauthorized()

    resource = repo.get_attributes(invoice_id)
    if resource is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.evaluate(
            principal=principal,
            action="invoice:download",
            resource=resource,
        )
    except Exception as exc:
        # Chỉ minh họa nguyên tắc: không chuyển lỗi thành ALLOW.
        # Production cần phân loại lỗi, log an toàn và mapping phù hợp.
        raise AuthorizationUnavailable() from exc

    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise AuthorizationUnavailable()

    if resource.state != "AVAILABLE":
        raise InvoiceUnavailable()

    # Storage phải thực thi scope, không tin object key tùy ý.
    # Cần giải pháp nhất quán giữa check và read nếu quyền/resource đổi.
    return storage.read_invoice(resource.id, resource.version)
```

Tại đây use case **không biết** policy engine dùng HTTP hay local library, database là PostgreSQL hay document store, storage là filesystem hay object storage. Nhưng nó vẫn **phải phụ thuộc** vào `Authorizer` và luôn kiểm tra trước khi trả bytes.

**Những việc mã giả chưa giải quyết:** TOCTOU, thay đổi quyền sau khi check, quyền service account của storage, lỗi storage, dữ liệu đồng nhất giữa repo/storage, cách ẩn sự tồn tại hóa đơn, giới hạn kích thước và kiểm toán. Các vấn đề đó phải được triển khai và kiểm thử phù hợp độ nhạy; tách lớp không tự giải quyết.

### Bước 3 — Adapter phải diễn giải lỗi an toàn

```python
class RemotePolicyAuthorizer:
    def __init__(self, policy_client):
        self._policy_client = policy_client

    def evaluate(self, principal, action, resource):
        try:
            result = self._policy_client.decide(
                subject=principal.user_id,
                subject_tenant=principal.tenant_id,
                action=action,
                object_id=resource.id,
                object_tenant=resource.tenant_id,
                object_version=resource.version,
            )
        except (TimeoutError, ConnectionError):
            return Decision.INDETERMINATE

        if result == "ALLOW":
            return Decision.ALLOW
        if result == "DENY":
            return Decision.DENY
        return Decision.INDETERMINATE
```

Đây là mô hình giao tiếp giả định, không phải SDK của một vendor thật. Adapter phải xác minh kết quả đến từ nguồn đáng tin, mối quan hệ giữa request và response, định dạng/version, và không trả `ALLOW` nếu kết quả thiếu điều kiện bắt buộc. Chỉ mapping hai chuỗi đơn giản chưa đủ để đánh giá production.

Điều quan trọng là **cả use case và adapter đều có hợp đồng fail secure**. Nếu adapter bị thay thế, test hợp đồng sẽ phát hiện trường hợp đổi `UNKNOWN` thành `ALLOW`.

## 7. Policy decision và policy enforcement không phải một việc

Có thể phân biệt:

- **Policy Decision Point (PDP):** tính quyết định dựa trên principal, action, resource và context.
- **Policy Enforcement Point (PEP):** dừng hoặc tiếp tục hành động nhạy cảm trên cơ sở quyết định hợp lệ.
- **Policy Information Point (PIP):** cung cấp thuộc tính cần cho chính sách, ví dụ owner, tenant, trạng thái tài nguyên.
- **Policy Administration Point (PAP):** nơi chính sách được cấu hình/phê duyệt và quản trị.

Đây là các **vai trò logic**, không nhất thiết là bốn microservice.

```mermaid
flowchart TD
    C["Client / queue consumer"] --> PEP["PEP tại use case / resource boundary"]
    PEP --> PIP["PIP: metadata có thẩm quyền"]
    PEP --> PDP["PDP: quyết định quyền"]
    PDP --> PIP
    PDP -->|"ALLOW / DENY / INDETERMINATE"| PEP
    PEP -->|"Chỉ ALLOW hợp lệ"| R["Thao tác nhạy cảm"]
    PEP -->|"DENY / lỗi / không xác định"| N["Không cấp quyền"]
    PAP["PAP: quản trị policy"] --> PDP
```

**Giảm coupling** có thể làm use case không biết chi tiết PDP, nhưng **không được cho phép bỏ qua PEP**. Một worker hoặc API cũ gọi storage trực tiếp có thể bypass ngay cả khi các class đã được tổ chức đẹp. Non-bypassability và complete mediation là những bất biến thiết kế phải duy trì.

### Hợp đồng bảo mật mạnh hơn một helper tùy chọn

Không nên để controller được tự chọn:

```python
# Phản ví dụ:
if feature_enabled:
    check_permission()  # Có thể bị bỏ qua khi feature flag lỗi.
return storage.read(invoice_id)
```

Một lựa chọn an toàn hơn là thiết kế thao tác nhạy cảm **chỉ thực hiện qua use case/port có guard**, đồng thời dùng IAM/database policy ở tầng dưới để giới hạn tác hại nếu một caller không tuân thủ. Tuy nhiên, một method công khai hoặc một import bypass vẫn có thể tồn tại; cần kiểm thử tích hợp và review dependency thực tế thay vì chỉ tin quy ước đặt tên.

## 8. Cô lập security-sensitive code khỏi trạng thái và chi tiết không đáng tin

### 8.1. Không đọc ambient context trong sâu bên trong

Các biến toàn cục như `currentTenant`, `lastAllow`, `isSupportMode` hoặc thread-local không có vòng đời kiểm soát có thể làm kết quả quyền lệ thuộc thứ tự request. Trong hệ thống bất đồng bộ, context còn có thể bị mất khi chuyển task hoặc bị dùng lại từ job trước.

Ưu tiên **context đã xác minh có phạm vi request/job rõ ràng**, truyền qua các ranh giới có hợp đồng. Không cần truyền quá nhiều tham số rời; một giá trị context bất biến với cấu trúc nhỏ có thể dễ kiểm chứng hơn.

### 8.2. Không để domain phụ thuộc trực tiếp vào cache quyền

Cache là tối ưu hóa, không phải nguồn cấp quyền vô hạn. Nếu use case chỉ biết `Authorizer.evaluate`, adapter có thể kiểm soát TTL, key và invalidation một cách nhất quán. Với quyền động, cache key phải xét đủ các thuộc tính liên quan như principal, action, resource, tenant và phiên bản policy/quyền; **chỉ thêm policy version không chứng minh việc thu hồi đã được xử lý**.

Khi cache unavailable, thiếu hoặc stale, không lấy `lastAllow` của request khác làm fallback. Hành vi phải theo chính sách hiệu lực rõ ràng, đặc biệt với hành động nhạy cảm.

### 8.3. Không để nghiệp vụ tự thao tác secret hoặc SDK ký token

Controller không cần biết nơi lưu khóa bí mật hoặc cách gọi HSM để ký token. Một contract hẹp như `TokenIssuer.issue(subject, audience, scope, expiry)` hoặc `TokenVerifier.verify(...)` có thể giảm lộ secret và cho phép dùng cơ chế thẩm định được. Tuy nhiên, **ký token** và **cấp quyền nghiệp vụ** không phải một: token hợp lệ không mặc nhiên cho phép đọc mọi tài nguyên.

Không tự viết mật mã chỉ để “giảm dependency”. Giữ thư viện đáng tin và giảm **quyền truy cập vào khóa** của từng thành phần thường an toàn hơn.

### 8.4. Không để telemetry không bắt buộc điều khiển quyết định quyền

Nếu ghi metric lỗi, nó không được tự động bỏ qua bước authz hoặc khiến một nhánh fallback thành ALLOW. Audit bắt buộc có thể cần semantics khác metric tùy nghiệp vụ: nếu không ghi được bằng chứng pháp lý bắt buộc cho một thao tác, chính sách có thể yêu cầu dừng thao tác. Phải phân biệt **audit bắt buộc** và **telemetry best-effort** bằng hợp đồng rõ ràng, tránh coupling tùy tiện.

## 9. Ranh giới và quyền ở hệ thống phân tán

Sự tách lớp trong cùng một process giúp code dễ hiểu nhưng không tự tạo **ranh giới tin cậy**. Khi use case gọi service từ xa, có thêm danh tính máy, mạng, timeout, retry, serialization và khả năng replay. Một module nằm ở process khác vẫn có thể dùng cùng service account hoặc storage rộng.

| Quyết định thiết kế | Lợi ích | Rủi ro/điều kiện phải xử lý |
| --- | --- | --- |
| Module trong cùng process | Ít call mạng, đơn giản triển khai | Lỗi process có thể ảnh hưởng tất cả module, chia sẻ quyền OS |
| Dịch vụ policy tập trung | Chính sách nhất quán, dễ cập nhật và audit | Dependency khả dụng; caller phải fail secure khi policy không sẵn sàng |
| Sidecar hoặc thư viện shared authz | Thực thi gần workload, giảm latency | Version drift, cấu hình khác nhau và đường bypass sidecar |
| Adapter cho DB/storage | Giảm phụ thuộc provider, test dễ hơn | Adapter cần thực thi scope/IAM, không tạo API “read anything” |
| Worker tách theo loại job | Giảm blast radius và quyền machine identity | Queue phải bảo vệ nguồn/scope; trạng thái job cần bền vững |
| API gateway chung | Lọc lưu lượng, nhận dạng ở edge | Endpoint/worker/storage đi vòng gateway phải có guard khác |

### Thiết kế job có scope thay vì gọi storage tùy ý

Đường gián tiếp thường là điểm coupling khó phát hiện:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API
    participant PDP as Policy
    participant DB as Job store
    participant W as Worker
    participant S as Storage
    U->>API: Yêu cầu export invoice X
    API->>PDP: authorize(user, export, X)
    PDP-->>API: ALLOW / DENY / ERROR
    alt ALLOW hợp lệ
        API->>DB: Lưu job, actor, scope, version
        DB-->>W: Worker lấy job có thẩm quyền
        W->>DB: Xác minh nguồn và trạng thái
        W->>PDP: Đánh giá hiệu lực theo chính sách
        PDP-->>W: ALLOW / DENY / ERROR
        alt ALLOW
            W->>S: Chỉ đọc object trong scope
            W->>DB: Ghi kết quả có điều kiện
        else DENY / ERROR
            W->>DB: Dừng job, không xuất tài liệu
        end
    else DENY / ERROR
        API-->>U: Không tạo export trái quyền
    end
```

Bước đánh giá lại khi worker chạy là một lựa chọn bảo mật cần phù hợp cam kết **thu hồi và hiệu lực phê duyệt**. Nếu doanh nghiệp cho phép grant đã cấp tiếp tục tới thời hạn nhất định, grant phải gắn scope/version/expiry và được worker kiểm tra. Không để message `authorized: true` trở thành lý do duy nhất để worker dùng service account đọc toàn bucket.

## 10. Khi nào cần tách module, khi nào không?

Không phải security-sensitive code càng phân mảnh càng tốt. Một bộ guard chia quá nhỏ, khó theo dõi, có thể **tăng coupling về orchestration và trạng thái**.

### Các tiêu chí quyết định

1. **Trách nhiệm có tách biệt không?** Token verification, object authorization và storage read phục vụ các mục tiêu khác nhau, có lý do thay đổi riêng.
2. **Hợp đồng có nhỏ và ổn định không?** Có thể diễn đạt đầu vào/đầu ra/semantics lỗi mà không nói về vendor cụ thể?
3. **Mức nhạy cảm có khác không?** Quản lý khóa hoặc admin IAM cần danh tính, logging và quyền cao hơn API thông thường.
4. **Số đường gọi và bypass tăng hay giảm?** Tách service không nên mở direct endpoint mới cho tất cả caller.
5. **Khả năng kiểm thử có tốt hơn không?** Có thể thay adapter giả và kiểm thử lỗi/chính sách mà không dựng cả hệ thống?
6. **Độ trễ và vận hành có chấp nhận được không?** Một call policy từ xa trên mọi thao tác có thể ảnh hưởng latency/availability; cache đúng ngữ cảnh hoặc policy local được thẩm định có thể cần thiết.
7. **Mức phơi lộ và blast radius có giảm không?** Service tách riêng nhưng có cùng role admin và mount storage toàn bộ có thể chỉ là phân tách hình thức.

### Dấu hiệu over-abstraction

- Mỗi câu lệnh `if` được bọc trong nhiều class nhưng các lớp đều chia sẻ cùng một `SecurityContext` có thể sửa.
- Hợp đồng trả `bool` nhưng không phân biệt `DENY` với `ERROR`.
- Một helper làm cả token parse, authorize, query DB, gửi email và phát URL ký.
- Mỗi service tự định nghĩa lại tên quyền khác nhau cho cùng hành động.
- Mọi module được phép gọi trực tiếp adapter privileged “để tiện test”.
- Đổi một policy nhỏ bắt buộc sửa hàng chục mock và transport model.

Thiết kế tốt hướng tới **high cohesion, low unnecessary coupling**: mã liên quan quyết định quyền cùng ở nơi có trách nhiệm rõ, nhưng không buộc các phần còn lại biết chi tiết provider.

## 11. Threat modeling theo coupling và ranh giới

Một buổi đánh giá nên đặt câu hỏi: **Nếu thành phần X bị thay đổi, lỗi hoặc bị chiếm, thành phần bảo mật nào bị ảnh hưởng theo?**

| Kịch bản | Nguồn coupling | Hậu quả tiềm tàng | Kiểm soát |
| --- | --- | --- | --- |
| Cache authz đổi schema | Controller tự đọc key cache | Một số đường trả ALLOW sai ngữ cảnh | Interface quyết định tập trung, cache adapter và contract test |
| Vendor policy trả kết quả mới | Logic nghiệp vụ phụ thuộc trực tiếp response vendor | Giá trị không biết được coi là cấp quyền | Parse nghiêm ngặt, `INDETERMINATE` không cấp quyền |
| Queue message bị sửa | Worker tin scope từ payload ngoài | Worker đọc dữ liệu ngoài quyền người yêu cầu | Job store có thẩm quyền, nguồn job được kiểm tra, IAM hẹp |
| API mới gọi thẳng storage | PEP bị coi là tùy chọn | Bypass object-level authorization | Entry-to-use-case guard, storage scope và negative tests |
| Policy engine timeout | Controller có fallback riêng | Một số endpoint fail open | Quy ước lỗi ở contract và enforcement, kiểm thử fault injection |
| Hai tenant dùng mutable context | Security helper đọc global state | Quyền hoặc tenant từ request khác bị dùng lại | Immutable verified context, request/job isolation |
| Khóa ký dùng chung nhiều module | Cùng service account truy cập KMS | Một module bị chiếm có thể ký token rộng | Tách signer, role/key policy tối thiểu |
| Thay đổi role/permission model | Nhiều service sao chép policy | Drift cho phép hành động không đồng nhất | Semantic contract và ma trận hành động thống nhất |
| Audit outage | Audit và authz dùng chung đường lỗi | Gây fail open hoặc tắc toàn bộ không chủ đích | Phân loại audit bắt buộc, chính sách lỗi tường minh |
| Dịch vụ policy bị giả mạo | Remote adapter không xác minh nguồn | ALLOW giả | Xác thực workload, bảo vệ đường truyền, xác minh kết quả |

### Liên hệ với bốn nguyên tắc secure design

- **Least privilege:** adapter và worker nhận quyền máy theo nhiệm vụ; tách interface không đồng nghĩa tách đặc quyền thật.
- **Defense in depth:** enforcement tại use case bổ sung bằng IAM, DB row policy hoặc storage scope; tránh một lớp bảo mật duy nhất.
- **Secure defaults:** thiếu implementation hoặc cấu hình policy không được mặc định dùng `AllowAllAuthorizer`.
- **Fail secure:** lỗi từ adapter trở thành không cấp quyền; không dùng cache hoặc telemetry làm fallback cấp quyền.

Ngoài ra, **complete mediation** và **non-bypassability** bảo đảm các module khác không thể chọn một đường gọi tiện hơn để bỏ qua guard.

## 12. Kiểm thử coupling và khả năng thay thế dependency

### 12.1. Test thuần logic của use case

Với `Authorizer` giả định trả từng loại quyết định:

- `ALLOW` đúng principal/resource cho phép hành động hợp lệ.
- `DENY` không gọi storage.
- `INDETERMINATE` không gọi storage.
- Exception/timeout không tạo output, URL hay job trái quyền.
- Metadata resource do server kiểm soát, không dùng `tenant` từ client tự khai.
- Một principal có token hợp lệ nhưng không có quyền trên object khác vẫn bị chặn.

### 12.2. Contract tests cho adapter

Thử các trường hợp provider trả:

- Decision hợp lệ cho đúng action/object/tenant.
- Response thiếu một trường bắt buộc hoặc phiên bản không được hỗ trợ.
- Timeout, 5xx, lỗi xác thực giữa service, body không parse được.
- Quyết định `ALLOW` nhưng ràng buộc không khớp request.
- Cache miss và quyền mới bị thu hồi theo chính sách hiệu lực.

Mọi adapter được dùng thay thế phải thỏa **cùng hợp đồng**; test pass với fake authorizer không chứng minh adapter thật có cấu hình đúng.

### 12.3. Integration tests chống bypass

Cần chạy test trên mọi đường tới cùng tài sản: REST, GraphQL, preview, export, worker, admin và URL ký nếu có. Kiểm tra **trạng thái DB, storage, queue, artifact, IAM** sau request âm. Nếu API trả `403` nhưng đã enqueue một job export trước đó, kiểm soát chưa đạt.

### Ma trận kiểm thử mẫu

| ID | Điều kiện | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| C01 | Người A tải hóa đơn được phép | Trả đúng nội dung của A | API + storage |
| C02 | Người A tải hóa đơn tenant B | Từ chối; không phát bytes/URL | API + storage |
| C03 | PDP trả `DENY` | Không gọi adapter đọc | Mock call + integration result |
| C04 | PDP timeout | Không cấp quyền hoặc tạo artifact | API + queue + storage |
| C05 | Adapter trả giá trị không biết | Không mặc định ALLOW | Contract test |
| C06 | Endpoint preview bypass use case | Test phải phát hiện hoặc đường bị chặn bởi enforcement tương đương | Route coverage |
| C07 | Worker nhận job sai scope | Không thực thi quyền máy để đọc sai object | Job + storage |
| C08 | Quyền thay đổi sau lúc tạo job | Kết quả theo hợp đồng thu hồi/hiệu lực | Policy + job state |
| C09 | Thay adapter policy bằng implementation khác | Quy tắc ALLOW/DENY/ERROR giữ nguyên | Contract suite chung |
| C10 | Storage adapter bị cấu hình role rộng | Phát hiện quyền ngoài phạm vi | IAM/policy và test có ủy quyền |
| C11 | Token xác thực đúng nhưng sai audience | Không tạo verified principal | Verification integration |
| C12 | Sửa schema DB hoặc cache | Không thay semantics quyền ngoài ý muốn | Migration/contract regression |

### Pseudocode kiểm thử fault injection

```python
# Chỉ minh họa kỹ thuật kiểm thử; các fixture cần hiện thực.
def test_authorization_failure_never_reads_storage(
    principal_a, invoice_a, repo, auth_stub, storage_spy
):
    auth_stub.raise_timeout()
    try:
        download_invoice(principal_a, invoice_a.id, repo, auth_stub, storage_spy)
    except AuthorizationUnavailable:
        pass
    else:
        raise AssertionError("Expected authorization failure")

    assert storage_spy.read_count == 0


def test_cross_tenant_invoice_is_denied(
    principal_a, invoice_b, repo, auth_stub, storage_spy
):
    auth_stub.return_decision(Decision.DENY)
    try:
        download_invoice(principal_a, invoice_b.id, repo, auth_stub, storage_spy)
    except NotFoundOrForbidden:
        pass
    else:
        raise AssertionError("Expected denial")

    assert storage_spy.read_count == 0
```

Một unit test chỉ xác minh **luồng mã giả**. Để chứng minh production an toàn, cần kiểm tra implementation thật, quyền storage, đường gọi ngoài use case, cache và cấu hình mạng. Đừng coi số lượng unit test là coverage của mọi ranh giới tin cậy.

## 13. Quản lý thay đổi không làm policy drift

Khi một module bảo mật được tách thành contract, nhóm cần bảo vệ **ý nghĩa hợp đồng** trong quá trình phát triển và triển khai:

1. **Định nghĩa danh mục action và resource thống nhất.** `invoice:read`, `invoice:export`, `invoice:share` là quyền khác nhau.
2. **Duy trì compatibility.** Với policy API/version mới, contract test phải xác minh mọi caller diễn giải `ALLOW/DENY/ERROR` nhất quán.
3. **Không có fallback không an toàn.** Nếu adapter không khởi tạo được, dịch vụ không được âm thầm chuyển sang authorizer cho phép toàn bộ.
4. **Có owner cho thay đổi policy.** Quy tắc quyền và scope mới phải được review như thay đổi kiến trúc nhạy cảm.
5. **Đặt các điểm enforcement vào kiểm thử hồi quy.** Route mới, queue consumer mới và đường xuất dữ liệu cần cùng bộ trường hợp âm.
6. **Ghi nhận quyết định kiến trúc.** ADR nêu vì sao tách module, phần còn phải chia sẻ, giới hạn vận hành và rủi ro còn lại.

### Mẫu ADR rút gọn

```yaml
# Minh họa tài liệu quyết định, không phải cấu hình thực thi.
decision_id: ADR-SEC-COUPLING-006
title: separate-invoice-authorization-contract
status: proposed
goal:
  - remove-controller-dependency-on-policy-vendor
  - keep-object-authorization-mandatory
context:
  - rest-and-export-worker-access-same-sensitive-invoices
  - policy-engine-and-storage-adapters-may-change
decision:
  - use-explicit-verified-principal-and-resource-context
  - require-authorizer-decision-before-sensitive-use-case
  - map-unknown-and-timeout-to-non-allow
  - enforce-storage-scope-with-least-privilege-identity
alternatives:
  - duplicate-permission-checks-in-each-controller
  - gateway-only-authorization
security_invariants:
  - cross-tenant-invoice-read-is-denied
  - no-output-on-authorization-error
verification:
  - authorization-contract-tests
  - negative-tests-across-rest-preview-export-worker
  - iam-scope-validation
residual_risks:
  - authorization-and-storage-consistency-needs-design
owner: invoice-platform-team
```

## 14. Bài thực hành: giảm coupling trong một dịch vụ xuất báo cáo

**Bối cảnh:** Một hệ thống báo cáo đa tenant có ba đường: REST `GET /reports/{id}`, API tạo ZIP `POST /exports` và worker chạy từ queue. Mỗi đường tự kiểm tra quyền bằng cách đọc bảng `roles` và một Redis cache `is_admin`. Worker nhận `report_path` cùng cờ `approved=true` từ message; service account đọc được toàn bộ shared storage. Khi Redis timeout, REST từ chối nhưng worker vẫn chạy để “không gián đoạn”, còn export trả link trước khi kiểm tra xong.

### Nhiệm vụ

1. **Vẽ đồ thị phụ thuộc** hiện tại: controller, worker, Redis, bảng role, storage, queue, provider xác thực; đánh dấu coupling về logic, trạng thái và đặc quyền.
2. **Chỉ ra ít nhất sáu rủi ro:** phân quyền sao chép, cache key sai scope, fail-open, worker tin message, service account quá rộng, phát URL sớm, TOCTOU hoặc thông tin tenant do client tự gửi.
3. **Thiết kế contract mới** cho verified principal, authorization request/decision, report metadata, storage và audit. Nêu rõ nghĩa của `ALLOW`, `DENY`, `INDETERMINATE`.
4. **Đề xuất điểm enforcement** ở REST, export và worker. Chứng minh đường queue/worker không bypass guard chỉ vì dùng danh tính máy.
5. **Phân tích lựa chọn:** tách policy thành module trong process hay service từ xa? So sánh tính sẵn sàng, quyền máy, cache và độ phức tạp vận hành.
6. **Viết ít nhất tám test** gồm cross-tenant, Redis timeout, policy trả giá trị lạ, export gồm đối tượng trái quyền, worker nhận job giả, quyền bị thu hồi trước lúc chạy, storage IAM quá rộng và test hồi quy khi thay policy adapter.
7. **Nêu hai rủi ro còn lại** không được giải quyết chỉ bằng việc tách interface.

### Gợi ý lời giải

- Không để controller hoặc worker tự đọc `roles`/Redis để ra quyết định độc lập; dùng **một hợp đồng quyền có semantics rõ** và adapter chịu trách nhiệm nối tới nguồn policy có thẩm quyền.
- REST và export phải kiểm tra đúng resource/action. Worker kiểm tra job có nguồn, scope, version/expiry và quyền hiệu lực theo chính sách; không tin cờ `approved=true` từ payload.
- Tách `ScopedStorage`, hạn chế IAM thực tế và ngăn kết quả export được cấp quyền trước khi kiểm tra xong.
- Policy timeout hoặc dữ liệu không xác định không được sinh `ALLOW`; phụ thuộc không bắt buộc như metric có thể fail-soft theo quy định, nhưng guard bắt buộc không được bypass.
- Rủi ro còn lại có thể là **TOCTOU giữa kiểm tra và đọc** và **dịch vụ policy bị cấu hình sai hoặc bị chiếm**; cần kiểm thử nhất quán, phân quyền tầng lưu trữ và phòng vệ chiều sâu.

## 15. Checklist giảm coupling cho security-sensitive code

- [ ] Đã liệt kê những nơi quyết định danh tính, quyền, trạng thái nhạy cảm, cấp token/URL ký và truy cập secret.
- [ ] Xác định coupling về implementation, dữ liệu, flow, thời điểm, shared state, deployment và đặc quyền.
- [ ] Hợp đồng bảo mật nêu rõ principal đã xác minh, action, resource, context, kết quả và semantics lỗi.
- [ ] Business use case không đọc trực tiếp cache key, token vendor hoặc schema IAM để tự suy ra quyền.
- [ ] `DENY`, `INDETERMINATE`, exception và timeout không tạo quyền hay side effect trái phép.
- [ ] Mọi đường API/worker/preview/export/admin sử dụng enforcement bắt buộc hoặc cơ chế tương đương được kiểm chứng.
- [ ] Không đặt guard ở helper tùy chọn mà caller có thể bỏ qua khi tối ưu hoặc thêm route.
- [ ] Phụ thuộc vào adapter hạ tầng có interface nhỏ, trách nhiệm rõ; không tạo god object `SecurityManager`.
- [ ] Verified context có nguồn tin cậy, vòng đời rõ, không dùng global mutable `currentTenant` hoặc `lastAllow`.
- [ ] Cache quyền có key/scope/TTL/invalidation phù hợp chính sách thu hồi; không dùng ALLOW cũ sai ngữ cảnh.
- [ ] Adapter xác minh response policy, không coi giá trị thiếu/không biết là cho phép.
- [ ] Quyền IAM, storage, key/secret và danh tính máy được giảm theo nhu cầu thực, không chỉ tách package.
- [ ] Đã xét đồng thời, TOCTOU, job trễ, idempotency và thay đổi quyền trong lúc thực thi.
- [ ] Có unit, contract, integration và fault-injection tests cho nhánh âm và tác dụng phụ.
- [ ] Thay policy vendor/cache/storage có bộ test chung chứng minh nghĩa bảo mật không đổi.
- [ ] Chỉ số, audit và đường hỗ trợ vận hành không tự trở thành fallback bypass.
- [ ] Có ADR, owner và tiêu chí review lại khi thêm API, worker, policy, dữ liệu mới hoặc thay quyền máy.

## Kết luận

**Giảm coupling của security-sensitive code** không phải làm bảo mật trở thành một module “đẹp” nhưng tùy chọn. Đó là làm **quyết định và điểm thực thi kiểm soát rõ ràng, bắt buộc, có hợp đồng ổn định và ít phụ thuộc không cần thiết vào hạ tầng hay trạng thái ẩn**. Bằng cách tách trách nhiệm, kiểm soát hướng phụ thuộc, giới hạn quyền machine identity, xử lý lỗi theo hướng không cấp quyền và kiểm thử mọi đường tới tài sản, thiết kế modularity/layering giúp giảm rủi ro thay đổi dây chuyền, thu hẹp bề mặt tấn công và giữ được **complete mediation, non-bypassability, least privilege, defense in depth và fail secure** trước khi hệ thống triển khai.
