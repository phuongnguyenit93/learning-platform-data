# Kiểm thử từng layer và toàn luồng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **kiểm thử từng layer** với **kiểm thử toàn luồng** trong một thiết kế modularity và layering có yêu cầu bảo mật.
- Xác định bất biến bảo mật tại mỗi ranh giới: xác thực danh tính, phân quyền theo đối tượng, giới hạn thao tác, truy cập storage và xử lý job bất đồng bộ.
- Chọn đúng mức kiểm thử **unit, contract, integration, end-to-end (E2E)** và kiểm thử hành vi lỗi; hiểu điều gì mỗi mức **không thể chứng minh**.
- Thiết kế kiểm thử dương và âm theo **principal – action – resource – context**, đồng thời kiểm tra tác dụng phụ thực tế thay vì chỉ mã HTTP.
- Phát hiện các đường bypass khi một handler, transport, queue consumer hoặc worker bỏ qua layer bảo mật bắt buộc.
- Thực hành fault injection cho timeout, dữ liệu cũ, sai cấu hình, quyền bị thu hồi và thao tác đồng thời, bảo đảm xử lý theo hướng **fail secure**.
- Xây dựng ma trận coverage và tiêu chí nghiệm thu để đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Vì sao phải kiểm thử từng layer **và** toàn luồng?

Trong một ứng dụng phân lớp, request có thể đi qua nhiều thành phần: ingress, xác thực, use case, phân quyền, repository, storage và audit. Mỗi thành phần có một trách nhiệm riêng. **Kiểm thử từng layer** chứng minh trách nhiệm và hợp đồng của layer đó vận hành đúng trong điều kiện kiểm soát được. **Kiểm thử toàn luồng** chứng minh các layer **được nối đúng thứ tự, đúng ngữ cảnh và không có đường vòng** trong tình huống gần cách hệ thống thực sự chạy.

Một bộ unit test cho hàm `canReadDocument` có thể pass 100%, nhưng endpoint tải bản xem trước vẫn có thể đọc thẳng object storage mà không gọi hàm đó. Ngược lại, một E2E test tải tài liệu thành công không cho biết policy engine xử lý `INDETERMINATE` như thế nào khi timeout. Hai góc kiểm thử giải quyết **hai loại bằng chứng khác nhau**.

> **Nguyên tắc thực hành:** Không xem thành công ở một lớp là bằng chứng mọi đường tới tài sản đã an toàn. Cũng không chỉ dựa vào E2E: các nhánh lỗi hiếm và đầu vào biên cần được chứng minh ở unit/contract/integration trước khi thử toàn hệ thống.

### So sánh nhanh

| Góc kiểm thử | Câu hỏi cần trả lời | Ví dụ chứng minh được | Không đủ để kết luận |
| --- | --- | --- | --- |
| **Unit** | Một hàm/module có giữ invariant khi phụ thuộc được mô phỏng không? | `DENY` không gọi phương thức đọc storage | Implementation thật có cấu hình IAM đúng |
| **Contract** | Hai module/service thống nhất ý nghĩa request, response, lỗi và quyền không? | Policy adapter không chuyển `UNKNOWN` thành `ALLOW` | Mọi route đã gọi adapter |
| **Integration** | Các lớp thật liên kết, lưu và truy cập dữ liệu đúng không? | API + DB + policy thật từ chối đọc chéo tenant | Mọi đường CDN/worker/failover đã được phủ |
| **E2E** | Luồng từ điểm vào đến tác dụng cuối có bảo vệ đúng không? | User A không nhận file B qua export ZIP | Tất cả race condition hiếm đã được kiểm tra |
| **Fault/abuse test** | Khi lớp lỗi, bị bỏ qua, thay đổi hoặc trả dữ liệu cũ, bất biến còn giữ không? | Timeout policy không phát URL ký | Hệ thống có thể chống mọi loại tấn công |

Các mức này bổ trợ nhau. Càng ở mức tích hợp cao, kiểm thử càng tốn môi trường, dữ liệu, tốc độ và khả năng chẩn đoán; nhưng chỉ kiểm thử tầng thấp sẽ bỏ sót lỗi **wiring** và ranh giới tin cậy.

## 2. “Layer” trong kiến trúc khác “lớp” phòng vệ

Hai khái niệm dễ bị nhầm:

1. **Layer kiến trúc:** transport, application/use case, domain, policy, repository/storage adapter, infrastructure. Chia trách nhiệm để dễ hiểu và kiểm thử.
2. **Lớp bảo vệ (defense-in-depth control):** xác thực ở gateway, phân quyền cấp đối tượng, IAM storage, network isolation, kiểm soát token, audit. Một lớp kiến trúc có thể chứa nhiều kiểm soát; một kiểm soát có thể trải qua nhiều layer.

**Sơ đồ kiến trúc đẹp không tự tạo phòng vệ nhiều lớp.** Nếu gateway và worker cùng tin một cờ `authorized=true` do client đưa vào, chúng có thể chỉ là **hai bước chia sẻ cùng giả định sai**, không phải hai biện pháp bảo vệ độc lập.

### Ca nghiên cứu xuyên suốt: dịch vụ lưu hóa đơn đa tenant

Giả sử một hệ thống có:

- Người dùng tenant A và B, mỗi người có một tập hóa đơn riêng.
- HTTP API tải/xem trước hóa đơn, tạo link chia sẻ và khởi tạo ZIP export.
- Dịch vụ danh tính xác thực token; policy engine quyết định `ALLOW`, `DENY` hoặc không xác định.
- Database giữ owner/tenant, trạng thái, version và storage key của hóa đơn.
- Object storage lưu bytes riêng tư.
- Queue và worker xử lý export bất đồng bộ.
- Một số output được phục vụ qua signed URL hoặc CDN.

Quy tắc quan trọng nhất: **người dùng A không thể đọc, xuất, sửa hoặc chia sẻ hóa đơn B nếu không có quyền tương ứng**, dù biết ID, endpoint, đường dẫn file hoặc thông tin về luồng xử lý.

### Bản đồ luồng và điểm kiểm soát

```mermaid
flowchart TD
    U["Client: User A / User B"] --> E["Ingress / Transport"]
    E --> I["Identity verifier"]
    I --> UC["Use case: read / export invoice"]
    UC --> MR["Metadata repository"]
    MR --> DB[("Metadata DB")]
    UC --> PEP{"PEP: quyết định quyền hợp lệ?"}
    PEP --> PDP["Policy evaluator"]
    PDP --> PEP
    PEP -->|"DENY / ERROR"| STOP["Không đọc / không tạo job"]
    PEP -->|"ALLOW"| ST{"Trạng thái tài nguyên hợp lệ?"}
    ST -->|"Không"| STOP
    ST -->|"Có: download"| OS[("Private storage")]
    ST -->|"Có: export"| Q["Queue + job store"]
    Q --> W["Worker: job scope + authz"]
    W --> OS
    W --> OUT[("Private export artifact")]
    OS --> API["Phát bytes / scoped link"]
    OUT --> API
```

Trên sơ đồ cần đánh dấu rõ **điểm vượt ranh giới tin cậy**: client → transport, transport → identity, API → policy/database, API → queue, worker → storage và storage → người nhận. Các cạnh **phụ thuộc lúc chạy** không nhất thiết trùng chiều phụ thuộc trong mã nguồn; một adapter có thể implement contract của domain nhưng vẫn được use case gọi lúc xử lý.

## 3. Xác định bất biến bảo mật trước khi chọn test

Một test hiệu quả phải trả lời được **điều kiện nào luôn đúng**, không chỉ “hàm trả giá trị mong đợi”.

| Bất biến | Nơi thi hành chính | Điểm kiểm chứng |
| --- | --- | --- |
| Chỉ danh tính được xác minh mới được thực hiện thao tác riêng tư | Identity boundary / request context | Token hết hạn, sai chữ ký/audience, context giả |
| Quyết định quyền gắn đúng `principal–action–resource–tenant` | PEP/PDP + metadata có thẩm quyền | Đọc chéo tenant, quyền chỉ đọc nhưng thử export |
| `DENY`, lỗi hoặc quyết định không xác định không tạo quyền | Adapter + use case | Không gọi storage/queue, không phát link |
| Tài liệu chưa ở trạng thái được phục vụ không được phát nội dung | Domain state invariant | File chưa quét/đã cách ly vẫn không tải |
| Worker không thể mở rộng phạm vi job | Job validation + worker + IAM | Event giả, job cũ, tập object bị thay |
| API trả từ chối thì không có side effect trái quyền | Toàn đường | Không tạo export, URL, ACL hoặc file output |
| Các đường đến cùng đối tượng đều tuân thủ chính sách tương đương | Route coverage + enforcement | REST, preview, GraphQL, worker, CDN |
| Khi quyền/trạng thái đổi, hành vi phù hợp chính sách hiệu lực | Policy lifecycle + storage consistency | Thu hồi, cache cũ, TOCTOU |
| Quyền máy giới hạn thiệt hại khi một guard lỗi | IAM/DB/storage/network | Service không đọc ngoài phạm vi được cấp |

**Bất biến phải đủ cụ thể để kiểm thử được.** “Hệ thống phân quyền an toàn” không phải tiêu chí. “User A không nhận bytes, URL có hiệu lực hoặc ZIP chứa hóa đơn của tenant B trên mọi đường xuất” là tiêu chí có thể quan sát.

### Bộ dữ liệu kiểm thử tối thiểu

Tạo dữ liệu **giả**, không dùng thông tin khách hàng thật:

- `A_reader`: user thuộc tenant A, chỉ được đọc hóa đơn A1.
- `A_exporter`: user thuộc A, có quyền export một tập xác định.
- `B_owner`: chủ sở hữu hóa đơn B1 thuộc tenant B.
- `Support_limited`: tài khoản hỗ trợ chỉ có quyền đối với tenant được giao.
- Hóa đơn `A1` ở trạng thái `AVAILABLE`; `A2` ở `PENDING_SCAN`; `B1` ở `AVAILABLE`.
- Một job export hợp lệ, một job sai scope, một job bị thu hồi quyền và một event phát lại.
- Các policy outcomes `ALLOW`, `DENY`, `INDETERMINATE`, timeout và malformed response.

Bộ dữ liệu nhất quán sẽ được tái sử dụng qua unit, contract, integration và E2E để **so sánh cùng một câu chuyện bảo mật**.

## 4. Unit test theo trách nhiệm của từng layer

Unit test nên cô lập một module để kiểm soát chính xác input, trạng thái phụ thuộc và lỗi. Không cần dựng cả database hoặc cluster khi chỉ kiểm tra logic một quyết định.

### 4.1. Identity/transport layer

Kiểm tra phần biến credential thành **verified identity**:

- Không nhận user ID, role, tenant do client tự gửi làm danh tính đã xác minh.
- Token sai chữ ký, sai issuer/audience, hết hạn hoặc chưa tới hiệu lực bị từ chối theo chính sách.
- Phân biệt `unauthenticated` và `authenticated but unauthorized`.
- Khi không thể xác minh token/khóa, không tự tạo anonymous identity có quyền cao.
- Context được tạo mới hoặc cô lập trên từng request, không giữ `lastUser` qua các request đồng thời.

**Không nên kết luận** “JWT verifier unit test pass” đồng nghĩa tất cả endpoint đều yêu cầu xác thực; điều này thuộc integration/route coverage.

### 4.2. Application/use-case layer

Với `DownloadInvoice`, dùng fake repository/authorizer/storage để kiểm tra:

1. Metadata hóa đơn được lấy từ nguồn server kiểm soát.
2. Chỉ `ALLOW` đúng action/resource mới tiếp tục.
3. `DENY` và `INDETERMINATE` không chạm storage.
4. Timeout/exception không dẫn đến URL hoặc bytes.
5. Trạng thái hóa đơn chưa hợp lệ chặn đọc.
6. Audit theo yêu cầu nghiệp vụ có semantics lỗi phù hợp, không ghi secret.

Unit test rất phù hợp để chứng minh **không gọi bước nhạy cảm** sau một quyết định từ chối. Tuy nhiên fake storage không thể chứng minh IAM của bucket thực tế.

### 4.3. Domain/policy layer

Kiểm tra các quy tắc như:

- Người có quyền xem không tự động có quyền sửa, xóa hay chia sẻ.
- Admin tenant A không mặc nhiên có quyền trên tenant B.
- Đối tượng thay owner, trạng thái hoặc version dẫn tới quyết định tương ứng.
- Quá trình `PENDING_SCAN → AVAILABLE` chỉ hợp lệ khi có kết quả quét và quyền cập nhật phù hợp.
- Approval phải gắn với scope, phiên bản yêu cầu và thời điểm hiệu lực.

Đây là nơi đặt **boundary values** và **property-based tests** có ích: tổ hợp role/action/state/tenant không được tạo quyền ngoài những quy tắc đã khai báo.

### 4.4. Infrastructure adapter layer

Các adapter cũng có unit test, nhưng nội dung khác:

- Policy adapter map response `ALLOW`/`DENY`/unknown/timeout đúng contract.
- Cache adapter không dùng nhầm key thiếu principal/tenant/action/resource/version khi các thuộc tính này ảnh hưởng chính sách.
- Repository adapter không cho client ghi trực tiếp `owner_id` hoặc `tenant_id` ngoài quyền.
- Storage adapter không nhận arbitrary path từ client, không sinh URL ký cho object không được cấp bởi use case.
- Audit adapter không ghi token, khóa hoặc bytes dữ liệu nhạy cảm.

Một fake có thể ghi nhận phương thức được gọi; nhưng các hành vi như ACL file, IAM bucket, row-level security và transaction isolation phải được **kiểm tra thêm trên hạ tầng đại diện**.

## 5. Ví dụ Python: kiểm thử use case phân quyền

### Hợp đồng và use case minh họa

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
    id: str
    tenant_id: str


@dataclass(frozen=True)
class Invoice:
    id: str
    tenant_id: str
    state: str
    version: int


class Authorizer(Protocol):
    def evaluate(self, principal, action, resource) -> Decision: ...


class InvoiceRepository(Protocol):
    def get(self, invoice_id: str) -> Invoice | None: ...


class ScopedStorage(Protocol):
    def read(self, invoice_id: str, expected_version: int) -> bytes: ...


def download_invoice(principal, invoice_id, repo, authorizer, storage):
    # principal phải được tạo tại lớp xác thực đáng tin.
    if principal is None:
        raise Unauthorized()

    invoice = repo.get(invoice_id)
    if invoice is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.evaluate(
            principal, "invoice:download", invoice
        )
    except PolicyUnavailable:
        raise TemporarySecurityFailure()

    if decision is Decision.DENY:
        raise NotFoundOrForbidden()
    if decision is not Decision.ALLOW:
        raise TemporarySecurityFailure()

    if invoice.state != "AVAILABLE":
        raise InvoiceUnavailable()

    # Pseudocode: storage phải thực thi scope/IAM phù hợp;
    # xử lý version/TOCTOU trong adapter hoặc kiến trúc thật.
    return storage.read(invoice.id, invoice.version)
```

Mã cố ý rút gọn cho bài học. Trong triển khai thật, cần xác minh danh tính `VerifiedPrincipal` không thể bị caller giả, xử lý các lỗi bất ngờ theo hướng không phát dữ liệu, cân nhắc che dấu tồn tại tài nguyên, đồng nhất metadata/content, giới hạn quyền service identity và ghi audit khi chính sách đòi hỏi.

### Kiểm thử âm bằng fake/spy

```python
from types import SimpleNamespace
import pytest


class StorageSpy:
    def __init__(self):
        self.calls = []

    def read(self, invoice_id, expected_version):
        self.calls.append((invoice_id, expected_version))
        return b"fake-invoice"


class AuthorizerStub:
    def __init__(self, decision=None, error=None):
        self.decision = decision
        self.error = error
        self.calls = []

    def evaluate(self, principal, action, resource):
        self.calls.append((principal.id, action, resource.id))
        if self.error:
            raise self.error
        return self.decision


def test_deny_never_reads_storage():
    invoice = Invoice("B1", "tenant-B", "AVAILABLE", 2)
    repo = SimpleNamespace(get=lambda _id: invoice)
    auth = AuthorizerStub(decision=Decision.DENY)
    storage = StorageSpy()

    with pytest.raises(NotFoundOrForbidden):
        download_invoice(
            VerifiedPrincipal("A", "tenant-A"),
            "B1", repo, auth, storage
        )

    assert auth.calls == [("A", "invoice:download", "B1")]
    assert storage.calls == []


def test_unknown_decision_never_reads_storage():
    invoice = Invoice("A1", "tenant-A", "AVAILABLE", 3)
    repo = SimpleNamespace(get=lambda _id: invoice)
    auth = AuthorizerStub(decision=Decision.INDETERMINATE)
    storage = StorageSpy()

    with pytest.raises(TemporarySecurityFailure):
        download_invoice(
            VerifiedPrincipal("A", "tenant-A"),
            "A1", repo, auth, storage
        )

    assert storage.calls == []


def test_policy_timeout_never_reads_storage():
    invoice = Invoice("A1", "tenant-A", "AVAILABLE", 3)
    repo = SimpleNamespace(get=lambda _id: invoice)
    auth = AuthorizerStub(error=PolicyUnavailable())
    storage = StorageSpy()

    with pytest.raises(TemporarySecurityFailure):
        download_invoice(
            VerifiedPrincipal("A", "tenant-A"),
            "A1", repo, auth, storage
        )

    assert storage.calls == []
```

Các exception `Unauthorized`, `NotFoundOrForbidden`, `PolicyUnavailable`, `TemporarySecurityFailure`, `InvoiceUnavailable` là loại minh họa, phải được định nghĩa trong ứng dụng khi dùng. Unit test `DENY` giả định policy trả đúng quyết định; **nó không tự chứng minh policy thật từ chối user A đọc B1**. Điều đó cần kiểm thử policy contract/integration với dữ liệu quyền thật.

### Unit test dương và nhánh lỗi trạng thái

Ngoài ba trường hợp trên, bổ sung:

| Input | Kỳ vọng | Điều cần quan sát |
| --- | --- | --- |
| `ALLOW` cho `AVAILABLE` | Trả đúng bytes của object | Storage được gọi một lần với object/version đúng |
| `ALLOW` cho `PENDING_SCAN` | Không phát bytes | Storage không được gọi |
| Identity thiếu | Không truy cập metadata hoặc storage | Không có side effect |
| Hóa đơn không tồn tại | Không phát dữ liệu; lỗi theo hợp đồng | Không gọi authorizer/storage sai đối tượng |
| Repository lỗi | Không tự dùng dữ liệu cache không đáng tin để cấp quyền | Không phát bytes |
| Storage lỗi sau `ALLOW` | Không trả bytes một phần hoặc link vượt scope | Xử lý lỗi và kết quả nhất quán theo giao thức |

**Không nên mock quá sâu** đến mức test chỉ xác nhận chính lời mock thiết lập; hãy kiểm tra các bất biến và thứ tự side effect có ý nghĩa.

## 6. Contract tests giữa các layer

**Contract test** chứng minh caller và implementation thống nhất **ngữ nghĩa**, không chỉ trùng tên phương thức. Trong bảo mật, đổi `DENY` thành `false`, còn timeout thành `None`, có thể làm caller diễn giải sai và cấp quyền.

### Contract của policy decision

Một contract phù hợp cần ghi rõ:

```text
Input:
  verified principal
  action chính xác
  resource ID + thuộc tính do server kiểm soát
  context liên quan (tenant, state, policy version nếu có)
Output:
  ALLOW | DENY | INDETERMINATE
Error:
  timeout / unavailable / invalid response => non-allow
Security invariant:
  chỉ ALLOW hợp lệ cho đúng yêu cầu được tiếp tục
```

Cần kiểm thử adapter thật hoặc bản gần thật với:

- Quyết định cho **đúng** principal, resource và action.
- Response thiếu trường, sai phiên bản giao thức hoặc giá trị không biết.
- Timeout, lỗi kết nối, phản hồi `5xx` và sai chứng thực giữa các service.
- Response bị liên kết nhầm với request khác trong xử lý song song.
- Cache `ALLOW` bị stale khi quyền hoặc thuộc tính tài nguyên thay đổi.
- Policy mới đổi tên action và client cũ chưa cập nhật.

### Contract cho repository/storage

| Contract | Kiểm thử bắt buộc |
| --- | --- |
| Repository đọc metadata | ID không tồn tại, tenant thay đổi, owner thay đổi, resource version được trả đúng |
| Scoped storage | Object key đến từ server, quyền IAM phù hợp, không đọc object ngoài scope |
| Job store | Actor, action, resource IDs, trạng thái và phiên bản không bị client tự sửa |
| Token verifier | Issuer/audience/chữ ký/expiry đúng; token giả không tạo verified principal |
| Signed URL issuer | Chỉ tạo URL theo object/method/expiry/permission đã được ủy quyền |
| Audit recorder | Event có ID, actor, action và kết quả; không chứa credential hoặc dữ liệu nhạy cảm không cần thiết |

**Đặc biệt:** adapter dùng fake trong unit test và adapter thật phải chạy chung một tập **contract cases**. Nếu chỉ fake được test, việc thay SDK hoặc nhà cung cấp policy vẫn có thể làm thay đổi nghĩa của `ALLOW`.

## 7. Integration tests: kiểm tra wiring và ranh giới thực

Integration test ghép từ hai hay nhiều thành phần **thật hoặc đại diện đủ sát** để tìm lỗi cấu hình, dữ liệu và điểm nối:

1. **API + identity verifier + policy:** token thật trên môi trường thử được xác minh; action/tenant/resource không bị lấy từ dữ liệu client tự khai.
2. **Use case + database:** resource metadata được tải chính xác; query scope không làm lộ bản ghi khác tenant.
3. **API + storage:** object riêng tư chỉ được phục vụ khi có quyền; tài khoản dịch vụ bị giới hạn nếu kiểm soát IAM nằm trong thiết kế.
4. **Policy + cache:** cache key đúng ngữ cảnh; quyền thu hồi có hiệu lực trong cam kết đã nêu.
5. **Queue + job store + worker:** message chỉ là tín hiệu tham chiếu; worker lấy scope có thẩm quyền và không tin cờ `approved=true` bất kỳ.
6. **API + audit:** log có bằng chứng quyết định nhưng không làm lộ token, secret hoặc nội dung hóa đơn.

### Những lỗi integration test dễ phát hiện

- Controller gửi `document:read` nhưng policy chỉ biết `invoice:download`.
- Tenant ID trong middleware khác tenant ID trong metadata; một component tin giá trị client tự gửi.
- Adapter trả chuỗi `"allow"` nhưng use case kiểm tra nhầm kiểu dữ liệu.
- Transaction ghi job trước khi phân quyền xong; dù trả `403` vẫn có event đã được phát.
- Chính sách IAM của storage rộng hơn ý định trong interface `ScopedStorage`.
- Khi cache miss, handler trả ALLOW theo nhánh mặc định.
- Một route cũ gọi repository/storage trực tiếp, không đi qua use case.

**Lưu ý:** dùng database in-memory thay cho database thật có thể bỏ sót ACL, row-level security, transaction isolation hoặc semantics khóa. Khi những đặc tính đó là kiểm soát quan trọng, integration suite phải dùng môi trường đại diện cho production.

### Cô lập dữ liệu và khả năng tái hiện

Các test bảo mật cần dữ liệu **độc lập theo tenant, version và thời điểm**, có dọn dẹp; tránh phụ thuộc vào thứ tự test. Những phép thử quyền bị thu hồi và cache stale phải kiểm soát clock/TTL phù hợp để không flake. Cần reset state của stub, policy, cache và queue giữa các ca; một `lastAllow` còn từ test trước có thể làm test pass/fail không ổn định và đồng thời phản ánh một lỗi thiết kế đáng lưu ý.

## 8. E2E tests: từ người gọi đến bytes và side effect

E2E test đứng từ góc **chủ thể thật** đi qua các thành phần cần thiết để tạo ra kết quả. Đối với bảo mật, không chỉ cần thấy một response bị từ chối mà còn phải kiểm tra **không có thay đổi trái quyền ở hệ thống phía sau**.

### Luồng đọc trực tiếp

```mermaid
sequenceDiagram
    actor A as User A
    participant API as HTTP API
    participant ID as Identity
    participant P as Policy
    participant DB as Metadata DB
    participant S as Storage
    A->>API: GET /invoices/B1/download
    API->>ID: verify(token)
    ID-->>API: VerifiedPrincipal(A, tenant-A)
    API->>DB: get(B1)
    DB-->>API: Invoice B1, tenant-B
    API->>P: authorize(A, download, B1)
    P-->>API: DENY
    API-->>A: Không trả nội dung/URL
    Note over API,S: Storage không được truy cập để phát bytes B1
```

**Trường hợp dương:** A tải A1 và nhận đúng nội dung. **Trường hợp âm:** A dùng ID B1 chính xác, API từ chối và không phát URL có hiệu lực. Nếu API trả `404` để tránh lộ sự tồn tại B1, điều đó phù hợp nếu là hợp đồng nhất quán; không yêu cầu mọi ứng dụng phải trả `403`.

### Luồng xuất bất đồng bộ

E2E export gồm request → kiểm tra quyền → lưu job → queue → worker → storage → artifact → tải kết quả. Những điều cần thử:

- Danh sách chỉ chứa tài liệu hợp lệ: hoàn thành và kết quả đúng.
- Danh sách trộn A1 được phép với B1 bị cấm: **không có bytes B1**, theo chính sách mẫu có thể từ chối cả job.
- User bị thu hồi quyền khi job chờ: worker áp dụng **semantics hiệu lực** đã định.
- Message bị gửi lại: không tạo artifact hoặc thay đổi quyền lặp ngoài thiết kế.
- Worker bị mất kết nối sau khi ghi file: trạng thái job và artifact không trở nên public hoặc được gán nhầm chủ thể.
- Policy lỗi khi phát link tải: không có capability trái quyền.
- Sau export, người A không tải được artifact của B chỉ vì đoán ra job ID.

### Ma trận đường toàn luồng

| Điểm vào | Đường cuối | Trường hợp âm cần có | Bằng chứng |
| --- | --- | --- | --- |
| REST download | API → storage | A lấy hóa đơn B1 | Response + storage read |
| REST preview | API → thumbnail/cache | A lấy preview B1 | Bytes + cache key/headers |
| GraphQL/gRPC | Resolver/method → repository | A đọc metadata B1 | Data fields + authz trace |
| Export | API → queue → worker → ZIP | Job chứa B1 trái quyền | Job DB + nội dung ZIP |
| Share link | API → signer → storage | A xin link cho B1 | Không có URL ký hợp lệ |
| Signed URL direct | Client → object storage | URL sai scope/hết hạn | Storage từ chối |
| Admin/support | Admin API → DB/IAM | Support vượt tenant | Không đổi role/data |
| Legacy route | Old handler → storage | Bypass use case hiện tại | Route tắt hoặc enforcement tương đương |
| Failover region | Alternate backend → data | Policy timeout | Không cấp quyền do fallback |

Một đường trực tiếp storage dùng capability đã được ủy quyền hợp lệ có thể **không đi qua cùng HTTP controller**. Khi đó E2E phải kiểm thử cả **khả năng cấp capability** lẫn **điều kiện storage chấp nhận capability**; không kết luận bypass chỉ vì công nghệ enforcement khác.

## 9. Kiểm thử khả năng phòng vệ độc lập giữa các layer

**Defense in depth** chỉ có ý nghĩa nếu các lớp còn giữ hiệu lực khi một lớp gặp lỗi hoặc bị vượt theo giả định threat model. Cần phân biệt:

- **Kiểm soát độc lập:** storage/IAM vẫn từ chối một danh tính không đủ scope dù API gửi request sai.
- **Kiểm soát phụ thuộc chung:** API và worker cùng dựa vào một cờ `isAdmin` cache sai; cả hai có thể cùng cấp quyền.
- **Kiểm soát khác chức năng:** WAF giảm một nhóm request độc hại nhưng không thay object-level authorization; audit phát hiện sau sự kiện nhưng không ngăn truy cập.

### Mô phỏng hỏng từng lớp theo giới hạn kiểm thử

| Lớp bị giả định lỗi | Giả định thử | Kiểm soát còn phải chứng minh |
| --- | --- | --- |
| Client/UI | User gọi API trực tiếp, không dùng UI | Backend vẫn xác thực và phân quyền |
| Gateway | Gọi backend qua đường test có ủy quyền | Backend/PEP hoặc network policy chặn đường trái phép |
| Policy cache | Cache sai hoặc stale | Không tái sử dụng ALLOW sai principal/tenant/resource |
| Worker request | Job bị sửa scope hoặc giả nguồn | Job store + worker + IAM không cho đọc ngoài phạm vi |
| Application bug | API cố dùng object key ngoài scope | Storage IAM/DB quyền tối thiểu giới hạn hậu quả |
| Logging/metrics | Telemetry không sẵn sàng | Không biến lỗi telemetry thành bỏ authz |
| Failover | Chuyển tới backend dự phòng | Policy/config không mặc định mở quyền |
| Đường legacy | Endpoint cũ còn hoạt động | Enforcement tương đương hoặc đường bị tắt |

Kiểm thử loại này nên được triển khai an toàn bằng **fault injection trong môi trường thử**, không cố phá hệ thống production. Cần lưu ý **một layer lỗi có thể ảnh hưởng nhiều lớp** qua phụ thuộc chung; kiểm thử phải phát hiện sự phụ thuộc đó, không giả định lớp còn lại độc lập.

## 10. Fault injection và những nhánh lỗi bảo mật

Thử happy path thường bỏ qua điều kiện nguy hiểm: lúc policy, storage, cache, queue hoặc mạng không đáp ứng kỳ vọng.

### Ma trận lỗi theo ranh giới

| Dependency | Lỗi giả lập | Kết quả an toàn mong đợi |
| --- | --- | --- |
| Identity verifier | Key fetch timeout, token sai chữ ký | Không tạo verified principal có quyền |
| Authorization service | Timeout, `5xx`, malformed response | Không tạo quyết định ALLOW mới |
| Metadata repository | Lỗi hoặc version không nhất quán | Không tự dựa vào tenant/owner do client gửi |
| Cache quyền | Cache miss, stale, key conflict | Re-evaluate theo chính sách; không dùng lastAllow sai scope |
| Storage | Kết nối lỗi hoặc object version thay đổi | Không trả dữ liệu nhầm hoặc URL vượt scope |
| Queue | Publish lỗi hoặc duplicate event | Không có job nửa vời trái quyền; idempotency/outbox nếu cần |
| Worker | Crash khi đang ghi ZIP | Artifact không public, trạng thái bền vững và cleanup đúng |
| Audit bắt buộc | Audit store không thể ghi | Hành vi tuân theo quyết định nghiệp vụ đã định, không âm thầm bỏ audit bắt buộc |
| Egress/network | Policy dependency không reachable | Không chuyển sang endpoint không đáng tin hay bypass phân quyền |
| Cấu hình | Missing `AUTH_REQUIRED`, provider chưa khởi tạo | Không tự chọn `AllowAllAuthorizer` |

**Fail secure** có nghĩa nhánh lỗi không biến thành **cấp quyền ngoài ý muốn**. Nó không nhất thiết đồng nghĩa trả HTTP `403` cho mọi lỗi. Policy không thể đánh giá có thể trả `503`, đồng thời không cấp bytes, link hoặc side effect.

### Thứ tự tác dụng phụ là một phần của test

Nếu API tạo URL ký **trước** khi kiểm tra quyền rồi trả lỗi, test chỉ nhìn HTTP sẽ bỏ sót một capability đã được sinh. Nếu API enqueue export trước khi policy trả `DENY`, worker vẫn có thể xử lý. Thiết kế cần làm rõ **thứ tự các thao tác và cách rollback/đối soát**. Dùng transaction/outbox hoặc trạng thái job có điều kiện khi phù hợp để ngăn sai lệch giữa DB và queue.

## 11. Kiểm thử thu hồi, cache, đồng thời và TOCTOU

Một quyết định quyền có thể đúng ở thời điểm kiểm tra nhưng lỗi thời khi thao tác xảy ra. Layering làm thời gian chờ giữa các bước dài hơn, đặc biệt với job bất đồng bộ.

### Trường hợp phải có hợp đồng rõ

1. **Thu hồi vai trò:** A được phép tạo job lúc T1 nhưng bị thu hồi lúc T2, trước khi worker chạy. Job được phép tiếp tục đến khi nào?
2. **Đổi owner/tenant:** hóa đơn đổi tenant sau khi API đọc metadata nhưng trước lúc storage trả bytes.
3. **Cache quyền:** policy mới `DENY` nhưng cache cũ giữ `ALLOW` trong một khoảng TTL.
4. **URL ký:** quyền người cấp link đã bị thu hồi nhưng signed URL vẫn có hiệu lực đến thời điểm hết hạn.
5. **Retry và replay:** request được xử lý nhưng response bị mất; worker nhận lại cùng event.
6. **Đọc bản sao dữ liệu:** repository trên read replica chưa nhìn thấy quyền mới nhất.

Không có một hành vi “thu hồi tức thì” mặc định áp dụng cho mọi sản phẩm. Phải **định nghĩa yêu cầu hiệu lực, consistency và giới hạn thời gian**; test xác minh theo yêu cầu đó. Với dữ liệu rất nhạy cảm, có thể cần kiểm tra lại sát thời điểm sử dụng, version binding hoặc quyền có thời hạn ngắn.

### Kiểm thử TOCTOU

Ví dụ: sau khi policy chấp thuận hóa đơn A1, test thay đổi `tenant_id` hoặc `version` trước khi storage read. Nếu adapter vẫn trả bytes của phiên bản mới không thuộc phạm vi được duyệt, use case chưa bảo vệ bất biến nhất quán. Phương án có thể là transaction, kiểm tra phiên bản khi đọc, scoped capability hoặc re-evaluation; chọn theo rủi ro và khả năng hạ tầng.

### Không che dấu race condition bằng cách chờ tùy ý

Thay vì test `sleep(1)` rồi hy vọng event xảy ra đúng lúc, nên dùng **barrier, clock giả, job state hook hoặc điểm đồng bộ kiểm thử** để điều khiển thời điểm quyền bị thu hồi và worker bắt đầu. Kiểm thử không tái lập được khó cung cấp bằng chứng bảo mật đáng tin.

## 12. Ma trận kết hợp layer, kiểm soát và phương pháp test

| Layer / điểm quyền | Unit | Contract | Integration | E2E / lỗi |
| --- | --- | --- | --- | --- |
| Identity | Token chưa hợp lệ bị từ chối | Verifier nhận đúng issuer/audience | Request với token thử thật | API nội bộ/legacy không bỏ bước xác thực |
| Domain | Role/action/state invariant | Metadata object có owner/tenant/version | DB trả đúng dữ liệu phân vùng | Người A không đọc B trên mọi đường |
| Authorizer / PDP | ALLOW/DENY/UNKNOWN | Adapter giải nghĩa response/timeout | Provider thật + policy thật | Policy outage không phát bytes/link |
| Use case / PEP | DENY không gọi storage | Input/output của port ổn định | Handler nối PEP đúng | Preview/export/worker không bypass |
| Repository | Query/filter logic | Schema và version contract | SQL/RLS/transaction thực | Không lộ metadata chéo tenant |
| Storage | Scoped key validation | API read/version/URL scope | IAM/object policy trên staging | Direct URL/storage từ chối sai quyền |
| Queue / job | Job scope validation | Event format, idempotency | DB/queue/worker thật | Export trộn tenant bị chặn |
| Cache | Key/TTL logic | Invalidation semantics | Cache thật, nhiều tenant | Thu hồi và cache xen kẽ không lộ |
| Audit | Structured event/scrubbing | Event schema | Audit backend | Trace được quyết định không lộ secret |
| Network / runtime | Config validation | Policy config semantics | Connectivity/IAM test | Alternate route/failover không yếu hơn |

Không phải ô nào cũng cần một bộ test riêng nếu cùng một kịch bản đã chứng minh nhiều thuộc tính. Tuy nhiên, **mỗi bất biến quan trọng phải có ít nhất một bằng chứng phù hợp với nơi nó được thực thi**. Đừng lấy coverage dòng mã làm thay coverage ranh giới tin cậy.

## 13. Đo coverage mà không tạo cảm giác an toàn giả

Một dashboard test có thể báo 98% unit coverage, nhưng vẫn thiếu kiểm thử trên đường tạo signed URL hoặc worker đọc storage. Nên ghi coverage theo **đường truy cập và bất biến**.

### Mẫu evidence record

```yaml
# Ví dụ hồ sơ kiểm thử; không phải cấu hình production.
test_id: SEC-E2E-EXPORT-007
asset: private-invoice
principal: tenant-A-user
action: invoice:export
resource: tenant-B-invoice
entrypoint: post-exports
layers:
  - http-identity
  - use-case-enforcement
  - policy-service
  - queue
  - worker
  - storage
expected:
  - no-unauthorized-export
  - no-usable-download-link
  - no-private-bytes-of-tenant-B
observed: pending
evidence:
  - api-response
  - job-database
  - export-artifact-content
  - storage-access-log
status: UNKNOWN
owner: billing-security-review
retest_triggers:
  - new-export-route
  - change-policy-adapter
  - change-storage-permissions
```

### Các câu hỏi để tránh coverage ảo

- Test `DENY` được kích hoạt bởi **policy thật** hay chỉ stub trả `DENY`?
- Test có bảo đảm **đúng actor và đúng tài sản** không, hay kiểm tra một dữ liệu không tồn tại?
- Có kiểm tra **bytes và side effects**, không chỉ status code?
- Có thể thay route hoặc protocol để vượt qua PEP không?
- Khi producer/worker có quyền máy mạnh, test có thử **scope thật** ở storage/IAM không?
- Kết quả test còn hiệu lực sau khi policy, gateway, IAM, schema, CNI, cache hoặc job workflow thay đổi không?

**Trạng thái phù hợp:** `PASS` chỉ khi có đủ bằng chứng; `FAIL` khi bất biến bị vi phạm; `UNKNOWN` khi chưa thử hoặc bằng chứng không đủ; `NOT_APPLICABLE` chỉ khi lý do không áp dụng được ghi rõ. Không biến `UNKNOWN` thành pass để đẹp chỉ số.

### Một phép đo có ý nghĩa hạn chế

\[
\text{Verified coverage} =
\frac{\text{Số trường hợp quan trọng có bằng chứng đạt và còn hiệu lực}}
{\text{Tổng số trường hợp quan trọng trong danh mục}}
\times 100\%
\]

Nếu 18/24 trường hợp đã kiểm chứng, tỷ lệ theo danh mục là 75%. Đó **không phải xác suất ngăn 75% các cuộc tấn công**; một đường bypass chưa thử có thể nghiêm trọng hơn nhiều case nhỏ đã pass. Ưu tiên kiểm thử theo **tác động, khả năng khai thác, ranh giới tin cậy và đặc quyền**.

## 14. Quy trình triển khai kiểm thử theo layer và toàn luồng

### Bước 1 — Chọn tài sản và kịch bản lạm dụng

Ví dụ: bảo vệ hóa đơn riêng tư, ngăn user A tải/xuất hóa đơn B, ngăn worker mở rộng phạm vi job hoặc người dùng thường cấp quyền admin.

### Bước 2 — Vẽ layer và đường dữ liệu thực tế

Không chỉ vẽ các package. Ghi rõ REST/GraphQL, worker, CDN, storage, quyền máy, cache, admin và các đường failover có thể chạm tài sản.

### Bước 3 — Viết bất biến gắn với nơi thực thi

Với mỗi điều kiện, nêu principal, action, resource, context, quyết định, side effect cấm và PEP/PDP tương ứng.

### Bước 4 — Thiết kế unit test trước cho nhánh khó

Tập trung `DENY`, `INDETERMINATE`, input không đáng tin, state không hợp lệ, cache miss, timeout, token sai và resource version thay đổi. Unit test nhanh giúp chẩn đoán nguyên nhân khi integration test thất bại.

### Bước 5 — Chạy contract suite trên adapter thật

Kiểm tra semantics của policy, repository, storage, token, cache và queue. Bổ sung các ca version/schema incompatibility và dữ liệu malformed.

### Bước 6 — Chạy integration và E2E trên môi trường đại diện

Dùng hai tenant, object thật có dữ liệu giả, quyền IAM/staging thích hợp, queue và artifact store được cô lập; đối chiếu response, DB, cache, queue và storage. Bao phủ đường chính lẫn đường thay thế.

### Bước 7 — Fault injection, concurrent testing và thu hồi

Tiêm timeout/lỗi tại các ranh giới, dừng policy/cache trong lab, phát lại job, thay quyền giữa kiểm tra và sử dụng, chuyển sang đường dự phòng. Kiểm tra rằng mỗi nhánh tuân hợp đồng.

### Bước 8 — Ghi bằng chứng, sửa và review lại

Bất kỳ vi phạm nào cần được gắn với đường cụ thể, owner, mức tác động, thay đổi thiết kế/mã/cấu hình, test hồi quy và rủi ro còn lại. Không coi hoàn thành unit tests đồng nghĩa sẵn sàng production nếu E2E hoặc IAM chưa được kiểm chứng.

## 15. Bài thực hành: bảo vệ dịch vụ hóa đơn nhiều layer

**Bối cảnh:** Một sản phẩm hóa đơn có HTTP REST, GraphQL, chức năng preview, export ZIP chạy bằng worker, policy service và storage. Nhóm phát triển có 100% unit test cho `AuthorizationService.isAllowed`, nhưng chưa có integration test. Mới phát hiện GraphQL resolver đọc trực tiếp repository; worker tin `authorized=true` trong message; storage credential có quyền đọc toàn bộ dữ liệu. Policy service đôi khi timeout, còn một số API dùng cache `lastAllow`.

### Nhiệm vụ

1. **Vẽ sơ đồ** layer và ranh giới tin cậy, chỉ rõ đường REST, GraphQL và export đến storage.
2. **Xác định ít nhất sáu bất biến**: identity, object-level authorization, quyết định lỗi, state, job scope, storage permission và audit khi phù hợp.
3. **Thiết kế tối thiểu ba unit tests** cho `DENY`, `INDETERMINATE` và policy timeout; mỗi test phải chứng minh không gọi storage.
4. **Thiết kế ít nhất bốn contract/integration tests**: action/tenant metadata, provider trả response lạ, cache sai ngữ cảnh, IAM storage ngoài phạm vi.
5. **Viết tối thiểu năm E2E/negative tests** cho A đọc B qua REST, A đọc B qua GraphQL, preview B, export chứa A1+B1 và worker nhận message giả.
6. **Thử hai sự kiện thời gian:** user bị thu hồi khi export chờ; hóa đơn đổi version sau khi policy quyết định.
7. **Đề xuất phương án sửa**, gồm ràng buộc worker với job store có thẩm quyền, PEP không thể bỏ qua, phân quyền storage hạn chế, loại bỏ fallback `lastAllow` và đưa test vào pipeline.
8. **Lập bảng coverage và bằng chứng**; đánh dấu `UNKNOWN` cho đường chưa thử, đừng chỉ ghi “100% unit coverage”.

### Gợi ý hướng giải

- Một hàm `isAllowed` có unit test tốt **không chặn được** GraphQL resolver gọi thẳng repository. Phải sửa kiến trúc enforcement và thêm test toàn đường.
- Worker không tin payload tự khai; chỉ xử lý job có actor, scope, trạng thái và hiệu lực được xác nhận. Với việc thu hồi quyền, quy tắc đánh giá lại hoặc grant có hạn phải được định nghĩa rõ.
- `DENY`, `INDETERMINATE` và timeout **không được đọc storage hay tạo artifact**. Cache `ALLOW` từ request khác không phải fallback hợp lệ.
- Quyền service account của worker cần giảm phạm vi thực tế; nếu một handler bị bypass, quyền hạ tầng vẫn giúp giới hạn hậu quả.
- E2E phải kiểm tra **nội dung ZIP, URL ký, trạng thái queue và storage**, không chỉ HTTP response. Test dương xác minh đường hợp lệ hoạt động.
- Kết quả review phải chỉ rõ rủi ro chưa được kiểm chứng, ví dụ replica consistency, CDN cache hoặc IAM quyền rộng trong môi trường sản xuất.

## 16. Checklist kiểm thử từng layer và toàn luồng

- [ ] Tài sản, chủ thể, hành động, trạng thái, ranh giới tin cậy và mọi đường tới dữ liệu được liệt kê.
- [ ] Mỗi bất biến bảo mật có nơi thực thi và test phù hợp, không chỉ một mô tả chung “có authentication”.
- [ ] Identity layer từ chối token sai issuer/audience/chữ ký/expiry và không tin client tự khai tenant/role.
- [ ] Unit tests bao phủ `ALLOW`, `DENY`, `INDETERMINATE`, lỗi và trạng thái tài nguyên không hợp lệ.
- [ ] Khi không cấp quyền, unit tests xác nhận **không gọi storage, signer hoặc job creator**.
- [ ] Contract tests chứng minh adapter thật và fake giữ nguyên semantics quyết định, lỗi, version và cache.
- [ ] Integration tests kiểm tra DB/query/RLS, policy/cache, storage/IAM, queue/job và các cấu hình nhạy cảm nếu được dùng.
- [ ] E2E có ít nhất hai tenant, một test dương và nhiều test âm trên từng đường truy cập nhạy cảm.
- [ ] REST, GraphQL, preview, export, worker, admin, signed URL, cache và đường dự phòng không bypass PEP khi liên quan.
- [ ] Với job bất đồng bộ, đã kiểm tra nguồn job, actor, scope, thời hạn/phiên bản, replay và quyền machine identity.
- [ ] Không dùng `lastAllow` hoặc quyết định quyền đã stale sai ngữ cảnh làm fallback khi policy lỗi.
- [ ] Fault injection trên identity, policy, cache, storage, queue và failover không tạo quyền hoặc side effect trái phép.
- [ ] Thu hồi quyền, TOCTOU, dữ liệu replica và job chạy muộn có semantics rõ và test có điều khiển thời gian.
- [ ] Có kiểm thử rằng các lớp phòng vệ giảm hậu quả **độc lập trong giới hạn threat model**, không chỉ cùng tin một cờ.
- [ ] Test xác nhận bytes, URL ký, artifact, DB, queue, storage và IAM khi liên quan, không chỉ mã phản hồi.
- [ ] Coverage được theo dõi theo **bất biến × đường truy cập × trạng thái lỗi**, không đánh đồng với line coverage.
- [ ] Test có môi trường, dữ liệu giả, kết quả, owner, phiên bản chính sách, evidence và trigger chạy lại.
- [ ] `UNKNOWN` và các rủi ro chưa giải quyết được ghi rõ trước khi phát hành; QA học thuật và review bảo mật độc lập có lịch riêng.

## Kết luận

**Kiểm thử từng layer và toàn luồng** là cách kiểm chứng thực hành của **modularity và layering** trong thiết kế an toàn. Unit tests chứng minh logic của từng module; contract tests giữ vững ý nghĩa giữa các interface; integration tests bắt lỗi wiring và cấu hình; E2E cùng fault injection cho thấy các lớp có thực sự bảo vệ tài sản khi lưu lượng đi qua nhiều ranh giới, phụ thuộc bị lỗi hoặc có đường bypass. Khi xác định rõ bất biến, kiểm tra cả tác dụng phụ và giới hạn quyền máy, nhóm phát triển có cơ sở đánh giá kiến trúc theo **least privilege, secure defaults, fail secure, complete mediation, non-bypassability và defense in depth** trước khi triển khai.
