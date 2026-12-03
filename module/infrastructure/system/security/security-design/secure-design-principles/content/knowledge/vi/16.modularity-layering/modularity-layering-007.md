# Kiểm soát chiều phụ thuộc

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **chiều phụ thuộc (dependency direction)** giữa các module/layer và vai trò của nó trong thiết kế hệ thống an toàn.
2. Phân biệt **phụ thuộc mã nguồn**, **luồng gọi runtime**, **luồng dữ liệu** và **chiều tin cậy/quyền hạn**; tránh đánh đồng chúng khi vẽ kiến trúc.
3. Áp dụng **dependency inversion**, interface/port, adapter và composition root để logic nghiệp vụ và chính sách bảo mật không phụ thuộc cứng vào framework, database hay một công cụ bên ngoài.
4. Nhận diện chu kỳ phụ thuộc, đường đi vòng qua use case, shared module có quyền quá rộng và sự đảo chiều kiểm soát tin cậy.
5. Thiết kế cách thực thi xác thực, phân quyền, validation, transaction và audit tại các ranh giới thích hợp mà không tạo “đường tắt” qua các lớp.
6. Viết kiểm thử kiến trúc và kiểm thử an ninh để phát hiện import sai hướng, truy cập dữ liệu trái quyền, lỗi policy service, race condition và thay đổi phụ thuộc có rủi ro.

## 1. Vì sao chiều phụ thuộc là một vấn đề bảo mật?

Trong một hệ thống, các thành phần thường phụ thuộc nhau: controller gọi service, service truy cập repository, worker gọi queue, thư viện nghiệp vụ sử dụng framework. Điều đáng quan tâm là **thành phần nào được phép biết và quyết định về thành phần nào**.

Giả sử một dịch vụ thanh toán có logic “hoàn tiền chỉ khi giao dịch được ủy quyền, đúng tenant và không vượt hạn mức”. Nếu logic này nằm trong controller HTTP và một script vận hành ghi thẳng vào database, đường script có thể **bỏ qua** chính sách. Nếu module nghiệp vụ tự import một SDK cloud, đọc biến môi trường `DISABLE_AUTH` hoặc nhận một đối tượng request từ web framework, việc kiểm thử và chứng minh tính đúng đắn của chính sách trở nên khó hơn.

**Kiểm soát chiều phụ thuộc** là thiết kế quy tắc: module có mức ổn định và chứa **quy tắc nghiệp vụ/bảo mật cốt lõi** không nên buộc phải biết các chi tiết triển khai dễ thay đổi hoặc kém tin cậy ở bên ngoài. Những chi tiết đó phụ thuộc vào các **hợp đồng** do bên trong định nghĩa.

> **Bất biến tư duy:** sự thay đổi của transport, database, cloud provider hay giao diện người dùng **không được âm thầm thay đổi chính sách cấp quyền và điều kiện an toàn** của hành động nghiệp vụ.

Đây là một cách bổ sung cho **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **complete mediation**, **non-bypassability** và **fail secure**. Tuy nhiên, **phụ thuộc đúng chiều không tự động biến code thành an toàn**: quyền runtime, ranh giới dữ liệu và kiểm tra thực tế vẫn phải được chứng minh riêng.

## 2. Những loại “chiều” phải phân biệt

Một lỗi phổ biến khi review kiến trúc là nhìn mũi tên “Service → Database” rồi kết luận business layer phải import thư viện database. Thực tế có nhiều loại quan hệ:

| Quan hệ | Ý nghĩa | Ví dụ | Câu hỏi bảo mật |
|---|---|---|---|
| **Phụ thuộc mã nguồn** (*compile/import dependency*) | Module nào import kiểu, hàm hoặc package của module nào? | `infrastructure/postgres.py` import `InvoiceRepository` protocol | Thay DB có buộc sửa core policy không? |
| **Gọi runtime** | Thành phần nào gọi một hành vi khi chạy? | `ApproveInvoice` gọi method `repository.save` qua port | Kết quả từ adapter có được coi là nguồn quyền tuyệt đối không? |
| **Luồng dữ liệu** | Dữ liệu đi từ nguồn nào sang đích nào? | HTTP → use case → DB/outbox | Dữ liệu không tin cậy được xác minh ở đâu? |
| **Chiều tin cậy** | Bên nào được tin để cấp danh tính, điều kiện hoặc quyết định? | Identity provider/Policy Engine → application | Ai có thẩm quyền nói “được phép”? Có thể giả mạo không? |
| **Chiều quyền thực thi** | Credential nào có thể đọc/ghi hoặc thay trạng thái thật? | Worker role chỉ được ghi output job | Một adapter có quyền DB owner có thể bỏ mọi điều kiện không? |
| **Chiều triển khai/quản trị** | Ai có thể sửa module, policy, runtime config và artifact? | CI/CD triển khai code sau review | Có đường tự sửa policy rồi deploy không qua kiểm soát không? |

Một hệ thống có thể có **phụ thuộc source đi vào trong** nhưng **runtime call đi ra ngoài** qua interface. Đây không phải mâu thuẫn; đó chính là mục đích của **dependency inversion**.

## 3. Các layer và quy tắc phụ thuộc khuyến nghị

Xét một ứng dụng xử lý hóa đơn có bốn lớp khái niệm:

- **Domain/core:** thực thể, giá trị, quy tắc bất biến của hóa đơn; logic thuần không phụ thuộc HTTP, ORM hoặc cloud SDK.
- **Application/use case:** điều phối hành động như `ApproveInvoice`, `ExportInvoice`; nhận principal đã xác minh, gọi chính sách quyền và các port dữ liệu.
- **Adapters/interfaces:** HTTP controller, CLI, queue consumer, GraphQL resolver; chuyển đổi giao thức và lấy danh tính từ nguồn tin cậy.
- **Infrastructure:** PostgreSQL/ORM, Redis, cloud object storage, policy provider, audit/outbox implementation.

Một biểu diễn chiều import:

```mermaid
flowchart TD
    WEB["HTTP adapter / CLI / Worker consumer"] --> APP["Application use cases"]
    APP --> DOM["Domain invariants / entities"]
    APP --> PORT["Ports / interfaces bên trong"]
    INF["DB, queue, policy, audit adapters"] --> PORT
    INF --> DOM
    BOOT["Composition root / bootstrap"] --> WEB
    BOOT --> APP
    BOOT --> INF
```

**Mũi tên trong hình chỉ chiều phụ thuộc mã nguồn**, không khẳng định dịch vụ gửi dữ liệu qua đúng các mũi tên đó khi chạy. Application có thể gọi interface `InvoiceRepository`; tại runtime instance thực thi là `PostgresInvoiceRepository`. Nhưng file use case **không cần import** `psycopg`, `SQLAlchemy` hoặc class PostgreSQL cụ thể.

### 3.1. Dependency Rule

Một quy tắc thường dùng trong kiến trúc phân lớp/hexagonal là:

> **Source-code dependency hướng vào phần chính sách cốt lõi hoặc các abstraction do lớp trong kiểm soát.**

Không bắt buộc mỗi dự án dùng cùng cách chia folder. Điều cần giữ là **chiều phụ thuộc có chủ đích**, dễ kiểm thử và khó phá vỡ âm thầm.

| Thành phần | Được phụ thuộc theo thiết kế | Cần tránh |
|---|---|---|
| Domain | Thư viện thuần cần thiết, value objects và hợp đồng miền | HTTP request, controller, ORM entity, DB session, cloud SDK, secret manager |
| Application | Domain, policy abstraction, repository/outbox port | Controller, framework response, PostgreSQL session, Redis client, hàm global “admin override” |
| HTTP/CLI/queue adapter | Application DTO/use case, giao thức cần thiết | Tự viết lại quy tắc duyệt, cập nhật bảng trực tiếp ngoài use case |
| Infrastructure adapter | Port/application contract và thư viện hạ tầng | Tự cấp quyền nghiệp vụ hoặc tạo workflow không qua chính sách |
| Composition root | Module cụ thể để lắp ghép | Trở thành nơi quyết định quyền runtime dựa vào input người dùng |

**Lưu ý:** một lớp domain có thể chứa policy nghiệp vụ thuần, còn kiểm tra với IAM/PDP bên ngoài thường cần application phối hợp qua port. Không nên biến “domain không import HTTP” thành “domain chứa tất cả xác thực, network policy và audit”.

### 3.2. Interface nằm bên nào?

Đặt interface tại module **cần năng lực**, không nhất thiết tại module cung cấp triển khai. Ví dụ `ApproveInvoice` cần khả năng `find_approval_target` và `approve_if_unchanged`. Vì vậy application có thể định nghĩa `InvoiceRepository` như một port. PostgreSQL adapter import và triển khai port này.

Nếu application phải import `PostgresRepository` chỉ để gọi một method thì adapter đã kéo chi tiết hạ tầng vào lớp điều phối. Kết quả là test an ninh có thể cần khởi động database hoặc framework dù chỉ muốn kiểm tra một quy tắc quyền.

## 4. Phân biệt hướng import và đường gọi thực tế

```mermaid
sequenceDiagram
    participant C as HTTP / Worker adapter
    participant U as Application use case
    participant P as Authorization port
    participant R as Repository port
    participant DB as PostgreSQL adapter / DB
    C->>U: ApproveInvoice(principal, invoice_id)
    U->>R: load_target(tenant, id)
    R->>DB: Runtime dispatch tới implementation
    DB-->>U: Target snapshot
    U->>P: can_approve(principal, target)?
    P-->>U: PERMIT / DENY / error
    alt PERMIT và bất biến hợp lệ
        U->>R: approve_if_unchanged(version)
        R->>DB: Conditional update trong transaction
        DB-->>U: Updated / conflict
    else DENY hoặc kiểm tra lỗi
        U-->>C: Không tạo side effect
    end
```

Đường gọi runtime có thể đi từ core ra hạ tầng **qua abstraction**. Ngược lại, một adapter hạ tầng có thể gọi callback/use case trong phạm vi hợp đồng mà không tạo chu kỳ import. Điều cần kiểm soát là **ai định nghĩa hợp đồng** và **nơi quyền được quyết định**, không phải cấm mọi cuộc gọi hai chiều ở runtime.

Một lưu ý: sơ đồ sequence trên nhằm minh họa interface. Trong code thật, repository port thường được triển khai bằng adapter trực tiếp, nên mũi tên `Repository port → PostgreSQL adapter` là **dispatch tới implementation đã inject**, không phải một lời gọi mạng bắt buộc tới một dịch vụ “port” riêng.

## 5. Chiều phụ thuộc và ranh giới tin cậy

Quy tắc import đúng không tự xác minh nguồn dữ liệu. Có những ranh giới hoàn toàn độc lập:

| Ranh giới | Điều có thể đến từ phía không tin cậy | Thành phần có trách nhiệm |
|---|---|---|
| Browser/API | `tenant_id`, `role`, `is_admin`, `resource_id`, field cập nhật | Adapter xác minh token/nguồn danh tính; use case kiểm tra quyền với resource thật |
| Gateway → backend | Header danh tính giả hoặc request đi vòng gateway | Backend xác thực ngữ cảnh được tin cậy, không nhận header client tùy ý |
| Queue → worker | Job ID, `approved=true`, tenant do sender chọn | Worker adapter và use case kiểm tra job record có thẩm quyền |
| Application → DB | Tham số truy vấn hoặc schema thay đổi | Repository giới hạn query theo nguồn tin cậy; DB role/RLS theo chính sách |
| Application → policy provider | `PERMIT`, `DENY`, timeout, thiếu attribute | Application chỉ thực hiện khi quyết định có hiệu lực; lỗi không thành allow |
| CI/CD → runtime | Artifact và cấu hình thay auth/policy | Protected deployment, review quyền, admission/audit và kiểm thử sau triển khai |

**Không nên import `UserContext` từ một controller tùy tiện rồi tin trường `role`.** Các lớp trong nên nhận một kiểu `Principal` được adapter tạo từ bằng chứng xác thực phía server, với contract rõ ràng về nguồn gốc. Tuy vậy, type hint không thể tự bảo đảm nguồn gốc: cần kiểm thử và bảo vệ đường tạo object đó ở runtime.

## 6. Anti-pattern: phụ thuộc ngược và đường tắt bảo mật

### 6.1. Domain import web framework

```python
# PHẢN VÍ DỤ: không phải kiến trúc khuyến nghị.
from flask import request

def approve_invoice(invoice):
    if request.headers.get("X-Admin") == "true":
        invoice.status = "APPROVED"
```

Lỗi ở đây không chỉ là import Flask trong domain; logic còn coi header người gọi kiểm soát là quyền. Khi có CLI hoặc queue consumer, một đường khác có thể không truyền header và được xử lý không nhất quán. Domain càng cần biết web framework thì việc chứng minh use case chạy đúng với mọi entrypoint càng khó.

### 6.2. Controller tự gọi database và bỏ use case

```python
# PHẢN VÍ DỤ: endpoint vận hành đi vòng qua chính sách nghiệp vụ.
def admin_force_approve(db, invoice_id):
    db.execute(
        "UPDATE invoices SET status = 'APPROVED' WHERE id = :id",
        {"id": invoice_id},
    )
```

Một use case có phân quyền đúng vẫn không bảo vệ được đường này. Những đường **HTTP, worker, CLI, admin console, scheduled job** gây cùng tác động nên sử dụng chung policy/invariant hoặc một quy trình ngoại lệ được thiết kế rõ, không tự viết các nhánh “force”.

### 6.3. Service locator và dependency ẩn

```python
# PHẢN VÍ DỤ: core tự tìm service đặc quyền tại runtime.
def export_invoice(invoice_id):
    db = GlobalContainer.get("admin_db")
    return db.fetch_all(invoice_id)
```

Một global registry làm mờ quyền thực sự được cấp cho module; thay đổi cấu hình có thể lặng lẽ đưa database admin vào đường xử lý thường. **Constructor injection** và interface cụ thể giúp review dependency, nhưng vẫn phải kiểm tra identity và phạm vi quyền của instance được inject.

### 6.4. Chu kỳ phụ thuộc

```text
web -> application -> infrastructure -> web
```

Khi infrastructure phải import controller để biết “ai là admin”, và controller import infrastructure để truy cập DB, chính sách phụ thuộc cấu hình web và dễ xuất hiện đường vòng. Chu kỳ khiến test, deploy và review khó cô lập một thay đổi.

### 6.5. Shared utilities chứa đặc quyền

Một package `common-utils` được dùng khắp nơi nhưng chứa `get_admin_db()`, `skip_auth_for_internal()`, `sign_any_token()` hoặc cloud credential chung là một **cơ chế chia sẻ quyền rộng**. Tách module không giải quyết nếu mọi nơi đều có thể import capability đặc biệt. Cần kiểm soát **dependency và privilege**, không chỉ tên package.

## 7. Thiết kế lại bằng port và adapter

Ví dụ xuyên suốt: một SaaS nhiều tenant cho phép phê duyệt hóa đơn. Bất biến:

- Chỉ danh tính đã được xác thực mới thực hiện thao tác.
- Người dùng phải có quyền `invoice:approve` trên **hóa đơn cụ thể**.
- Không duyệt hóa đơn ngoài tenant và không tự duyệt hóa đơn do chính mình tạo khi chính sách yêu cầu phân tách nhiệm vụ.
- Chỉ hóa đơn trạng thái `SUBMITTED` mới được duyệt.
- Hai yêu cầu đồng thời không cùng duyệt một phiên bản.
- Khi không lấy được quyết định quyền, không tạo side effect.

### 7.1. Hợp đồng thuộc lớp application

Các interface chỉ mô tả **năng lực được phép yêu cầu**, không phơi ra toàn bộ client SQL hoặc HTTP.

```python
# secureapp/application/approve_invoice.py — ví dụ khái niệm.
from dataclasses import dataclass
from typing import Protocol


class PermissionDenied(Exception):
    pass


class AuthorizationUnavailable(Exception):
    pass


class ApprovalConflict(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class ApprovalTarget:
    invoice_id: str
    tenant_id: str
    created_by: str
    status: str
    version: int


class InvoiceRepository(Protocol):
    def find_target(
        self, tenant_id: str, invoice_id: str
    ) -> ApprovalTarget | None: ...

    def approve_if_unchanged(
        self, *, tenant_id: str, invoice_id: str,
        expected_version: int, actor_id: str
    ) -> bool: ...


class ApprovalPolicy(Protocol):
    def may_approve(
        self, principal: Principal, target: ApprovalTarget
    ) -> bool: ...


class ApproveInvoice:
    def __init__(
        self, repository: InvoiceRepository, policy: ApprovalPolicy
    ):
        self._repository = repository
        self._policy = policy

    def execute(self, principal: Principal, invoice_id: str) -> None:
        if not principal.authenticated or not principal.user_id:
            raise PermissionDenied()
        if not principal.tenant_id or not invoice_id:
            raise PermissionDenied()

        # Truy vấn metadata tối thiểu trong tenant đã xác minh.
        target = self._repository.find_target(
            principal.tenant_id, invoice_id
        )
        if target is None or target.tenant_id != principal.tenant_id:
            raise PermissionDenied()

        # Các bất biến nghiệp vụ không được bỏ qua ở CLI/worker.
        if target.created_by == principal.user_id:
            raise PermissionDenied()
        if target.status != "SUBMITTED":
            raise PermissionDenied()

        # False/None/không xác minh được != quyền cho phép.
        permitted = self._policy.may_approve(principal, target)
        if permitted is not True:
            raise PermissionDenied()

        # Repository triển khai UPDATE có điều kiện, cùng tenant/version.
        updated = self._repository.approve_if_unchanged(
            tenant_id=principal.tenant_id,
            invoice_id=target.invoice_id,
            expected_version=target.version,
            actor_id=principal.user_id,
        )
        if not updated:
            raise ApprovalConflict()
```

Ở đây `ApproveInvoice` chỉ biết **port**, không import PostgreSQL, API gateway hay lớp HTTP. `Principal` phải do adapter xác thực tạo ra; **không đưa `authenticated=True` từ JSON client**.

**Quan trọng:** ví dụ cố ý rút gọn để giải thích chiều phụ thuộc. Trong production cần transaction, audit bền vững, chính sách dữ liệu chi tiết, chống race khi quyền bị thu hồi ở hệ thống khác, quy tắc số tiền, idempotency và xử lý lỗi adapter; không coi đoạn code là triển khai hoàn chỉnh.

### 7.2. Adapter hạ tầng triển khai port, không nắm quyền nghiệp vụ

PostgreSQL adapter có thể triển khai method cập nhật bằng truy vấn có điều kiện:

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :trusted_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :trusted_actor_id
RETURNING id;
```

Các placeholder được bind an toàn. Adapter phải bảo đảm người gọi không thể tự cấp `:trusted_actor_id` và `:trusted_tenant_id` ngoài luồng principal đã xác minh. Nếu không có hàng được cập nhật, use case trả conflict; **không retry bằng query bỏ điều kiện** để “chắc chắn thành công”.

Lớp database có thể thêm giới hạn bằng role, Row-Level Security khi thích hợp và audit/outbox. Nhưng adapter không nên tự quyết định `is_admin` từ tham số của client, rồi bỏ các điều kiện tenant. Quyền cuối cùng phải có nơi chịu trách nhiệm rõ.

### 7.3. Thành phần cung cấp policy cũng là adapter

Một `ApprovalPolicy` có thể được triển khai bởi policy library cục bộ hoặc dịch vụ PDP có thẩm quyền. Nếu policy service timeout, adapter có thể ném `AuthorizationUnavailable`. Use case không bắt exception đó rồi đổi thành `True`.

Chính sách có thể phụ thuộc action, target, người duyệt, quan hệ nhóm, thời hạn và trạng thái. Đặt **API policy port** rõ ràng giúp thay triển khai mà không thay ý nghĩa `PERMIT`/ `DENY`.

### 7.4. Composition root lắp ghép adapter và use case

```python
# secureapp/bootstrap.py — hình dung cách gắn triển khai với port.
# Các class PostgresInvoiceRepository, RemoteApprovalPolicy
# và HttpController thuộc module ngoài, chỉ nêu tên để minh họa.
repository = PostgresInvoiceRepository(db_connection)
policy = RemoteApprovalPolicy(policy_client)
use_case = ApproveInvoice(repository, policy)
controller = HttpController(use_case, verified_identity_provider)
```

**Composition root** là nơi có thể biết cả các lớp trong và ngoài. Nó phải được bảo vệ khỏi input người dùng và không nên tạo đường cấp quyền đặc biệt tùy ý:

```python
# PHẢN VÍ DỤ: tuyệt đối không cho client quyết định wiring bảo mật.
policy = AllowAllPolicy() if request.args.get("debug") else RealPolicy()
```

Trong hệ thống thật, cấu hình runtime gây thay đổi policy, service account hoặc dependency phải được quản lý và review. Dependency inversion **không tự chặn một người triển khai inject `AllowAllPolicy`**.

## 8. Kiểm thử use case không cần hạ tầng thật

Ưu điểm của phụ thuộc vào port là kiểm tra được **bất biến an toàn** bằng fake nhỏ, không cần Redis/DB/container.

```python
class FakeRepository:
    def __init__(self, target: ApprovalTarget | None):
        self.target = target
        self.writes = 0

    def find_target(
        self, tenant_id: str, invoice_id: str
    ) -> ApprovalTarget | None:
        if (
            self.target is None
            or self.target.tenant_id != tenant_id
            or self.target.invoice_id != invoice_id
        ):
            return None
        return self.target

    def approve_if_unchanged(
        self, *, tenant_id: str, invoice_id: str,
        expected_version: int, actor_id: str
    ) -> bool:
        t = self.target
        if (
            t is None or t.tenant_id != tenant_id
            or t.invoice_id != invoice_id
            or t.version != expected_version
            or t.status != "SUBMITTED"
            or t.created_by == actor_id
        ):
            return False
        self.writes += 1
        self.target = ApprovalTarget(
            t.invoice_id, t.tenant_id, t.created_by,
            "APPROVED", t.version + 1
        )
        return True


class FakePolicy:
    def __init__(self, allowed: bool, unavailable: bool = False):
        self.allowed = allowed
        self.unavailable = unavailable

    def may_approve(
        self, principal: Principal, target: ApprovalTarget
    ) -> bool:
        if self.unavailable:
            raise AuthorizationUnavailable()
        return self.allowed


def test_authorized_approval_updates_once():
    repo = FakeRepository(
        ApprovalTarget("inv-1", "tenant-a", "maker", "SUBMITTED", 3)
    )
    use_case = ApproveInvoice(repo, FakePolicy(True))
    use_case.execute(Principal("approver", "tenant-a", True), "inv-1")
    assert repo.writes == 1
    assert repo.target is not None and repo.target.status == "APPROVED"


def test_denied_or_unavailable_policy_never_writes():
    for policy in (FakePolicy(False), FakePolicy(True, unavailable=True)):
        repo = FakeRepository(
            ApprovalTarget("inv-1", "tenant-a", "maker", "SUBMITTED", 3)
        )
        try:
            ApproveInvoice(repo, policy).execute(
                Principal("approver", "tenant-a", True), "inv-1"
            )
            assert False, "Must reject denied/unavailable authorization"
        except (PermissionDenied, AuthorizationUnavailable):
            pass
        assert repo.writes == 0


def test_cross_tenant_and_self_approval_are_blocked():
    for target, actor in (
        (
            ApprovalTarget("inv-1", "tenant-b", "maker", "SUBMITTED", 3),
            Principal("approver", "tenant-a", True),
        ),
        (
            ApprovalTarget("inv-1", "tenant-a", "maker", "SUBMITTED", 3),
            Principal("maker", "tenant-a", True),
        ),
    ):
        repo = FakeRepository(target)
        try:
            ApproveInvoice(repo, FakePolicy(True)).execute(actor, "inv-1")
            assert False, "Must not approve outside authorization boundary"
        except PermissionDenied:
            pass
        assert repo.writes == 0
```

Unit test giúp review policy dễ hơn nhưng **chưa chứng minh** rằng HTTP/queue adapter luôn tạo principal từ nguồn đáng tin, repository thật không bỏ điều kiện, database role bị giới hạn, hoặc tất cả entrypoint đều dùng use case. Phải bổ sung test tích hợp và kiểm tra kiến trúc.

## 9. Chiều phụ thuộc không được tạo đường bypass

Hệ thống có thể có layering đẹp trong mã nhưng vẫn có quyền runtime quá rộng. Ví dụ:

- `HttpController` sử dụng use case đúng, nhưng `AdminController` dùng `db.execute` trực tiếp.
- `ReportWorker` gọi API sử dụng port chuẩn, nhưng còn giữ một connection `root_db` riêng cho debug.
- Adapter dữ liệu triển khai giao diện đúng, nhưng tài khoản DB có quyền `BYPASSRLS` không cần thiết.
- Policy adapter trả `True` khi timeout để tránh gián đoạn.
- `bootstrap.py` dùng cấu hình từ request hoặc biến `SKIP_SECURITY` không được kiểm soát.

Để tránh, cần xác định **đường duy nhất được phê duyệt** tới một side effect; gọi qua use case và policy ở những đường thông thường, đồng thời hạn chế khả năng ghi trực tiếp bằng IAM/DB permissions. Các thao tác khẩn cấp thực sự cần quyền đặc biệt phải có **chính sách riêng, chủ thể, phạm vi, thời hạn, audit và hậu kiểm**, không là một import hoặc flag bí mật.

### 9.1. Complete mediation tại đúng tầng

Không nên đặt tất cả authorization trong UI, gateway hoặc controller. Những nơi này có thể kiểm tra điều kiện sớm để tiết kiệm tài nguyên, nhưng **application use case vẫn cần quyền theo hành động và đối tượng**. Với dữ liệu nhạy cảm, database policy hoặc storage capability có thể tạo lớp bảo vệ bổ sung.

### 9.2. Fail secure khi adapter lỗi

Adapter có thể trả `DENY`, `UNKNOWN`, `UNAVAILABLE`. Application chỉ tiếp tục thao tác nhạy cảm khi được cấp `PERMIT` hợp lệ. Không dùng kết quả policy đã quá hạn hoặc tự chuyển timeout thành `allow`.

### 9.3. Transaction và TOCTOU

Authorization có thể đúng khi bắt đầu request nhưng quyền hoặc trạng thái tài nguyên thay đổi trước lúc ghi. Repository nên thực hiện **conditional update** và transaction theo bất biến cần thiết, kết hợp version, trạng thái và tenant; khi có nguồn quyền độc lập, cần định nghĩa ngữ nghĩa thu hồi theo thời điểm.

### 9.4. Audit và giao dịch

Không nên phát event “đã duyệt” rồi mới cập nhật DB, hoặc cập nhật DB nhưng audit bắt buộc có thể mất mà không phát hiện. Nếu cần tính bền vững giữa database và event, cân nhắc **transactional outbox** hoặc cơ chế tương đương. Quá trình thực thi phải có nơi chịu trách nhiệm bảo đảm audit và hậu điều kiện; interface chỉ là hợp đồng, không thay transaction.

## 10. Phát hiện và loại bỏ chu kỳ phụ thuộc

Trong một directed graph của module, chu kỳ xuất hiện khi có đường từ module quay lại chính nó, ví dụ:

```mermaid
flowchart LR
    A["web"] --> B["application"]
    B --> C["infrastructure"]
    C --> A
```

Các hậu quả thường gặp:

- Không thể kiểm thử use case mà không khởi động hạ tầng.
- Code sửa policy buộc thay router/ORM, dễ làm vỡ kiểm soát ở nhiều entrypoint.
- Một “shared module” trở thành nơi tập trung khả năng truy cập hạ tầng và quyền cấp phát.
- Đường phụ thuộc ngược che giấu việc core đang tin dữ liệu từ nguồn kém tin cậy.
- Deploy có thể thay một adapter mà ảnh hưởng logic nghiệp vụ khó đoán.

**Chu kỳ không tự đồng nghĩa có lỗ hổng**, nhưng là tín hiệu kiến trúc cần giải quyết. Khi chu kỳ chứa module xác thực, phân quyền, secret, account/admin hoặc database, mức ưu tiên review thường cao hơn.

### 10.1. Cách phá chu kỳ có chủ đích

1. Xác định **năng lực thực sự** mà module trong cần, ví dụ `load_invoice` chứ không phải toàn bộ `SqlSession`.
2. Định nghĩa port nhỏ ở nơi dùng hoặc module hợp đồng ổn định.
3. Đưa chi tiết implementation vào adapter ở ngoài.
4. Đưa wiring sang composition root; không để domain tự tìm service toàn cục.
5. Giảm phụ thuộc dữ liệu bằng DTO/value object thuần, không truyền framework request hoặc ORM entity đi khắp các tầng.
6. Kiểm chứng lại quyền thực thi: interface nhỏ nhưng adapter có credential toàn quyền vẫn chưa đủ.

### 10.2. Có nên tạo một package `shared`?

Chỉ đưa vào `shared` những khái niệm **ổn định và ít quyền**, như kiểu giá trị chung có hợp đồng rõ. Tránh package chung chứa:

- Session/cookie parser gắn vào một framework cụ thể nhưng mọi module import.
- Quy tắc `isAdmin` không biết tenant và resource.
- Database client toàn quyền, secret manager root token.
- Hàm `retry_without_auth` hoặc cấu hình mặc định `allow`.

Một package dùng chung nhiều nơi tạo **cơ chế chung có phạm vi ảnh hưởng lớn**. Đây là điểm gặp nhau giữa modularity/layering và **least common mechanism**.

## 11. Kiểm soát phụ thuộc bằng kiểm thử tĩnh

Quy tắc architecture nên được **tự động hóa**, không chỉ tồn tại trong slide:

```text
domain       -> không import application/interfaces/infrastructure
application  -> không import interfaces/infrastructure
interfaces   -> có thể import application và domain
infrastructure -> có thể import application ports và domain
bootstrap    -> được import cả inner và outer để wiring
```

### 11.1. Ví dụ kiểm tra import của Python

Đoạn script minh họa sau dùng `ast` để phát hiện **import trực tiếp** trái quy tắc cho một package tên `secureapp`. Chạy trong repository tương ứng sau khi điều chỉnh cấu trúc thực, không coi đây là giải pháp tổng quát cho mọi ngôn ngữ.

```python
# tests/architecture/test_dependency_direction.py
import ast
from pathlib import Path

ROOT = Path("secureapp")
FORBIDDEN = {
    "domain": ("application", "interfaces", "infrastructure"),
    "application": ("interfaces", "infrastructure"),
}


def imported_modules(path: Path):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    # Ví dụ: secureapp/application/invoice.py có package secureapp.application.
    package = ["secureapp", *path.relative_to(ROOT).parts[:-1]]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                # level=1: cùng package; level=2: package cha.
                keep = max(0, len(package) - (node.level - 1))
                base = package[:keep]
            else:
                base = []
            if node.module:
                base.extend(node.module.split("."))
            if base:
                yield ".".join(base)
                for alias in node.names:
                    if alias.name != "*":
                        yield ".".join([*base, alias.name])


def test_source_dependencies_point_inward():
    violations = []
    for layer, blocked_layers in FORBIDDEN.items():
        for path in (ROOT / layer).rglob("*.py"):
            for imported in imported_modules(path):
                for forbidden in blocked_layers:
                    name = f"secureapp.{forbidden}"
                    if imported == name or imported.startswith(name + "."):
                        violations.append(
                            f"{path}: {layer} imports {imported}"
                        )
    assert not violations, "\n".join(violations)
```

Giới hạn của đoạn kiểm tra:

- Chỉ phân tích các lệnh `import`/ `from ... import ...` mà AST nhìn thấy, không phát hiện đầy đủ dynamic import, reflection, monkey patch hay việc cấp dependency qua configuration.
- Có thể cần xử lý đặc thù cho `__init__.py`, alias/module re-export, generated code, namespace package và dependency gián tiếp.
- Không kiểm tra quyền runtime, lỗ hổng policy, IAM hoặc các đường truy cập DB trực tiếp mà không import module bị cấm.
- Rule nên áp dụng trên **code thật** trong CI và có cơ chế review ngoại lệ rõ; không lấy ví dụ này làm lệnh đã được chạy hay kết quả đã PASS.

Các hệ sinh thái khác có thể dùng tooling kiểm tra import graph, project references hoặc rule cấm phụ thuộc theo package. Nguyên tắc vẫn giống nhau: **kiểm tra cấu trúc source và xác minh hành vi runtime là hai lớp bằng chứng khác nhau**.

### 11.2. Kiểm tra chu kỳ và thành phần trung tâm

Ngoài chiều import, nên xây dependency graph ở mức module/package, tìm:

- **Strongly connected components** có nhiều hơn một module (chu kỳ).
- Module bên trong import framework/ORM/SDK không được phép.
- Package `common` có lượng phụ thuộc cực lớn, đặc biệt khi chứa secret, database client hoặc policy helper.
- Adapter mới có thể gọi DB/queue/storage bằng quyền cao mà không có use case.
- Quyền cấu hình/deploy mới làm thay đổi trust boundary.

Phát hiện chu kỳ bằng công cụ build không chứng minh rằng policy đúng, nhưng giúp giữ những giả định kiến trúc **không bị bào mòn sau nhiều lần sửa code**.

## 12. Runtime security: dependency đúng hướng vẫn có thể sai quyền

Giả sử `ApproveInvoice` chỉ phụ thuộc `InvoiceRepository` port, nhưng adapter triển khai:

```python
# PHẢN VÍ DỤ: adapter vi phạm hợp đồng về phạm vi.
def find_target(self, tenant_id, invoice_id):
    return self.admin_db.find_invoice_by_id(invoice_id)
```

Nếu code repository bỏ tenant và phương thức phía sau có quyền đọc tất cả hóa đơn, application có thể nhận một target ngoài quyền. Việc application kiểm tra `target.tenant_id` là một lớp phòng vệ, nhưng thiết kế nên kiểm soát cả:

- Quyền DB theo service account, không dùng owner/superuser thường quy.
- Query bắt buộc lọc tenant và resource; PostgreSQL RLS nếu hợp lý và được thử bằng role ứng dụng thật.
- Cơ chế truy cập dữ liệu cho worker, CLI và endpoint cũ.
- Thao tác bulk/export phải kiểm tra quyền trên **tập tài nguyên**, không chỉ một ID mẫu.
- Các trường metadata và kết quả tìm kiếm cũng có thể tiết lộ thông tin.

**Một abstraction không phải hàng rào IAM.** Nó giúp giữ cấu trúc và test; quyền thực thi vẫn do token, network, database, policy và code runtime quyết định.

### 12.1. Direct backend

Gateway có thể chặn user không xác thực, nhưng nếu worker hoặc Pod nội bộ gọi thẳng backend, logic quyền ở gateway có thể bị bỏ qua. Vì vậy backend/use case phải xác minh danh tính và quyền theo thỏa thuận tin cậy giữa các dịch vụ, không tự tin mọi request nội bộ.

### 12.2. Worker và queue

Queue consumer là **một inbound adapter khác**. Nó phải biến job record đã được xác minh thành input use case, không lấy `approved=true` từ message làm quyết định cuối. Worker có danh tính và quyền riêng; không có quyền viết bảng chính sách hoặc sửa job ngoài phạm vi.

### 12.3. Cơ sở dữ liệu và stored procedure

Stored procedure có thể giúp đóng gói điều kiện nguyên tử, nhưng một procedure `force_approve(id)` chạy dưới quyền owner và cho phép mọi caller `EXECUTE` lại là đường bypass. Cần kiểm tra quyền `EXECUTE`, ngữ nghĩa `SECURITY DEFINER`, input, chính sách DB và cơ chế giám sát phù hợp.

### 12.4. Dependency vào dịch vụ bên ngoài

Khi ứng dụng phụ thuộc thư viện xác thực, policy provider hoặc key service bên ngoài, phải xác định **failure mode** và hợp đồng tin cậy. Thay provider không được biến `timeout` thành `PERMIT`, bỏ kiểm tra chữ ký hoặc chấp nhận default credential.

## 13. Đánh đổi khi thiết kế layer

| Lựa chọn | Lợi ích | Rủi ro/điều kiện |
|---|---|---|
| Layered monolith, port rõ | Dễ kiểm soát import, ít overhead mạng, test độc lập | Dễ bị import trực tiếp hoặc chia credential DB quá rộng nếu không có guardrail |
| Microservices theo bounded context | Tách triển khai, danh tính và dữ liệu theo miền khi thiết kế đúng | Thêm network/API, identity giữa dịch vụ và failure mode phân tán |
| Dependency inversion + DI | Thay adapter, test policy bằng fake, kiểm soát chiều source | Sai wiring hoặc fake `allow-all` trong production gây rủi ro |
| Gateway kiểm tra quyền tập trung | Dễ áp dụng kiểm soát đầu vào chung | Backend gọi trực tiếp có thể bypass; không đủ cho quyền object |
| DB RLS và application policy | Phòng vệ chiều sâu với tenant/object khi đúng policy | RLS bypass bởi owner/role, context tenant không đáng tin, vận hành phức tạp |
| Policy service tập trung | Quản trị quyết định nhất quán, audit rõ | Độ trễ, availability, stale cache và dependency lỗi |
| Shared generic repository | Ít mã lặp, thuận tiện CRUD | Dễ lộ truy vấn toàn quyền, mass assignment, thiếu điều kiện theo tài nguyên |

**Layer không phải mục tiêu cuối cùng.** Mục tiêu là chính sách đủ độc lập để được kiểm thử, các thao tác nguy hiểm không có đường bypass và rủi ro thay đổi công nghệ không âm thầm thay quyền hệ thống.

### 13.1. Có phải cứ nhiều lớp hơn thì an toàn hơn?

Không. Nhiều abstraction rỗng có thể làm đường gọi khó hiểu hơn mà không cải thiện bảo vệ. Một codebase nhỏ với domain/use case/adapter rõ ràng và IAM đúng có thể an toàn hơn hệ thống nhiều service nhưng mọi service cùng dùng cloud admin credential.

Một lớp chỉ có ý nghĩa khi nó **đóng ranh giới trách nhiệm hoặc bảo mật cụ thể**: kiểm tra dữ liệu từ client, quyết định quyền, áp dụng bất biến, cung cấp transaction hoặc kiểm soát side effect.

### 13.2. Khi nào được phép “đi tắt” lớp?

Các đường chỉ đọc dữ liệu công khai, health check hoặc metrics có thể không cần đi qua mọi use case nghiệp vụ. Nhưng nếu đụng dữ liệu nhạy cảm, cấu hình, trạng thái nghiệp vụ hoặc quyền, phải có **chính sách tương ứng**; không gọi đó là “đi tắt hợp lệ” chỉ vì lệnh chạy từ mạng nội bộ.

Migration và recovery đôi khi phải dùng quyền DB đặc biệt. Đây là **đường vận hành riêng có kiểm soát**, không phải lý do mở `admin_db` cho mọi module.

## 14. Ma trận kiểm thử kiến trúc và bảo mật

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| D01 | Domain import web framework/ORM | Build/architecture test phát hiện dependency sai hướng |
| D02 | Application import `PostgresRepository` trực tiếp | Test kiến trúc chặn; sử dụng port ở layer trong |
| D03 | Infrastructure import ngược controller tạo chu kỳ | Import graph phát hiện cycle; refactor qua interface/composition root |
| D04 | Thêm generic `common.admin_db()` dùng bởi domain | Review phát hiện chia sẻ capability đặc quyền |
| D05 | HTTP controller cho phép thiếu session | API từ chối; không chạy use case trái phép |
| D06 | HTTP request tự đặt `X-Admin=true` hoặc `tenant_id` | Không biến header/payload thành principal có quyền |
| D07 | Người tenant A gọi ID của tenant B | Không đọc/ghi dữ liệu B; test side effect |
| D08 | Approver thử tự duyệt hóa đơn do mình tạo | Bị chặn bởi bất biến ở use case/domain |
| D09 | Đã đăng nhập nhưng thiếu `invoice:approve` | Policy trả DENY, không cập nhật |
| D10 | Policy service timeout/UNKNOWN | Không chuyển thành PERMIT; không tạo side effect |
| D11 | Tác vụ duyệt gặp trạng thái/version thay đổi | Conditional update thất bại an toàn |
| D12 | Worker gọi use case với job có `approved=true` tự khai | Không tin cờ; kiểm tra nguồn job và danh tính |
| D13 | CLI/admin bypass use case và gọi DB trực tiếp | Quyền/hợp đồng chặn hoặc đường vận hành chịu policy riêng |
| D14 | DB role service có quyền quá rộng | Test IAM/DB phát hiện và giới hạn; không dựa vào abstraction |
| D15 | Query dùng tenant filter nhưng RLS cấu hình sai | Kiểm tra bằng role runtime, test chéo tenant |
| D16 | Adapter audit thất bại giữa giao dịch | Có chính sách lỗi/outbox; không thành công không truy vết khi audit bắt buộc |
| D17 | Tạo endpoint mới không thêm kiểm tra object-level | Integration test và review coverage phát hiện |
| D18 | Composition root inject `AllowAllPolicy` do config ngoài ý muốn | Release gate/kiểm tra cấu hình chặn production |
| D19 | Thay policy provider hoặc SDK | Contract test giữ ngữ nghĩa PERMIT/DENY/UNAVAILABLE |
| D20 | Module nội bộ gọi backend bỏ gateway | Backend vẫn xác minh quyền hoặc network chặn |
| D21 | Refactor package `shared` thêm secret manager root client | Dependency review và IAM test phát hiện phạm vi mở rộng |
| D22 | Rollback sau đổi adapter/migration | Không để lại credential/rule rộng hoặc bản ghi quyền bị hỏng |

### Phân loại kết quả kiểm chứng

- **Static tests:** chiều import, chu kỳ, dependency/module rule, package bất thường.
- **Unit tests:** bất biến nghiệp vụ và fail secure khi policy trả `DENY`/`UNAVAILABLE`.
- **Integration tests:** route/worker, DB query và RLS, policy provider, outbox và transaction.
- **Runtime security tests:** identity thật, direct backend, tài khoản ít quyền, chéo tenant, lỗi dependency, concurrency.
- **Deployment checks:** cấu hình wiring, feature flags, quyền IAM, namespace/network, artifact/policy drift.

Không kết luận an toàn chỉ vì unit test fake policy PASS hoặc linter không thấy import sai. Cần bằng chứng **sự kiện và tác động thực tế** khi một đường truy cập bị từ chối.

### Mẫu lưu bằng chứng

```text
TEST_ID: D12
ENVIRONMENT: staging cô lập, dữ liệu tenant tổng hợp
ENTRY_POINT: queue consumer -> ApproveInvoice
ACTOR: worker identity thực
INPUT: job chứa approved=true nhưng không có grant hợp lệ
EXPECTED: không gọi update, không phát event duyệt
OBSERVED: <điền sau khi chạy>
DB_SIDE_EFFECT: <đối chiếu version/status>
QUEUE_OUTBOX: <kiểm tra event và retry>
POLICY_EVIDENCE: <quyết định từ nguồn đáng tin>
RESULT: <PASS/FAIL>
OWNER: <người kiểm tra>
```

Không ghi `PASS` khi chưa chạy. Các thử nghiệm quyền DB/queue/network và fault injection phải thực hiện trong phạm vi được ủy quyền, với dữ liệu không nhạy cảm và phương án khôi phục.

## 15. Tình huống thực hành: kiến trúc hóa đơn nhiều tenant

Một SaaS đang chuyển từ một controller “tất cả trong một” sang architecture phân lớp. Thiết kế hiện tại:

1. `billing_controller.py` xác thực người dùng và gọi thẳng `db.update_invoice()`.
2. `invoice_domain.py` import `request.headers` để biết người dùng có phải admin.
3. `billing_worker.py` đọc job từ queue và trực tiếp cập nhật trạng thái hóa đơn.
4. `policy_client.py` phụ thuộc `billing_controller.py` để lấy request hiện tại.
5. `shared/utils.py` tạo `root_db_connection()` dùng chung cho tất cả.
6. Khi policy provider timeout, controller kiểm tra `if internal: allow`.
7. Hóa đơn được phê duyệt có thể được cập nhật hai lần bởi request đồng thời.

### 15.1. Vẽ dependency graph hiện tại

```mermaid
flowchart TD
    W["Billing Controller"] --> DB["SQL client / database"]
    W --> P["Policy Client"]
    P --> W
    DOM["Invoice Domain"] --> W
    WORK["Billing Worker"] --> DB
    SH["Shared Utils: root DB"] --> DB
    WORK --> SH
```

Chu kỳ `Controller ↔ Policy Client` và dependency Domain → Controller khiến chính sách khó kiểm tra độc lập. Worker → database tạo **đường ghi trạng thái ngoài use case**. Shared Utils tập trung quyền DB rất rộng và lan tới nhiều module.

### 15.2. Đề xuất refactor từng bước

| Bước | Việc cần làm | Bằng chứng thành công |
|---|---|---|
| 1 | Định nghĩa bất biến duyệt hóa đơn, principal có nguồn đáng tin và loại hành động | Có test DENY, SoD, tenant và trạng thái |
| 2 | Tách `ApproveInvoice` use case khỏi controller | HTTP/worker đều gọi được một điểm kiểm soát |
| 3 | Định nghĩa `InvoiceRepository`, `ApprovalPolicy`, `AuditSink`/outbox port đủ hẹp | Application không import DB/framework |
| 4 | Chuyển SQL/policy HTTP sang adapters; wiring ở composition root | Không có chu kỳ, test kiến trúc PASS |
| 5 | Gỡ quyền root DB khỏi worker/API thường quy | Runtime principal không sửa bảng/tenant ngoài phạm vi |
| 6 | Thêm transaction/conditional update và xử lý kết quả không có hàng | Request đồng thời không duyệt hai lần |
| 7 | Thêm kiểm tra policy error và đường admin riêng có policy nếu thật sự cần | Timeout không tạo side effect |
| 8 | Mở rộng integration tests tới CLI, worker, endpoint cũ, audit và storage | Không còn đường ghi bypass |
| 9 | Kiểm tra thay đổi attack surface và quyền IAM khi rollout | Không phát sinh listener/credential quá rộng |

Một thay đổi chỉ chuyển code từ controller sang `service.py` nhưng vẫn import `request` và `root_db` **không giải quyết chiều phụ thuộc**. Cần thay đổi hợp đồng, nguồn quyền và cách lắp ghép.

### 15.3. Câu hỏi nâng cao

1. **Domain được phép import một thư viện validation thuần không?** Có thể, nếu thư viện không kéo ranh giới framework/hạ tầng không cần thiết và phù hợp chính sách dependency của dự án.
2. **Tại sao runtime use case gọi database mà application không import Postgres?** Vì gọi qua repository port đã inject, còn adapter phụ thuộc hợp đồng bên trong.
3. **Nếu API và worker cùng gọi use case, đã bảo đảm non-bypassability chưa?** Chưa: phải ngăn các đường DB/queue khác ghi trực tiếp và kiểm tra runtime identity.
4. **Nếu policy port trả boolean `True` khi timeout, chiều import có cứu được không?** Không. Đó là lỗi ngữ nghĩa bảo mật của adapter và cách use case xử lý thất bại.
5. **Nếu controller kiểm tra tenant nhưng repository dùng service account DB owner, rủi ro gì?** Một lỗi ở controller/adapter hoặc đường gọi trực tiếp có thể vượt tenant; cần quyền DB tối thiểu và kiểm soát bổ sung.
6. **Một monolith nhiều layer có chắc an toàn hơn microservice không?** Không. Chọn mô hình phù hợp, rồi chứng minh cơ chế thực thi quyền, ranh giới và kiểm soát thay đổi.

## 16. Architecture Decision Record (ADR)

> **ADR-SEC-MOD-007 — Kiểm soát chiều phụ thuộc giữa business policy và infrastructure**
>
> **Bối cảnh:** Controller, worker và script đang gọi DB theo nhiều đường; domain phụ thuộc framework; policy service có chu kỳ import; khó bảo đảm mọi đường thực thi tuân thủ kiểm tra quyền.
>
> **Mục tiêu:** Logic nghiệp vụ và các bất biến an toàn không phụ thuộc chi tiết transport/DB/cloud. Thay adapter hoặc thêm entrypoint không làm mất authorization, tenant isolation, SoD và xử lý lỗi an toàn.
>
> **Phương án:** (A) Giữ controller-centric với helpers chung; (B) Layered/hexagonal với application/domain ports và adapters; (C) Tách microservices theo chức năng nhưng giữ trực tiếp kết nối DB.
>
> **Quyết định:** Chọn B. Domain và application không import outer adapters; các entrypoint bắt buộc gọi use case phù hợp; adapter chỉ có quyền dữ liệu cần thiết. Composition root quản lý wiring được review.
>
> **Ranh giới:** Principal do authentication adapter xác lập; use case quyết định quyền theo action/resource; repository giới hạn tenant, transaction và trạng thái; worker có workload identity riêng; DB/IAM là lớp bảo vệ bổ sung.
>
> **Chế độ lỗi:** DENY/UNKNOWN/UNAVAILABLE không tạo tác động nhạy cảm; không có `AllowAllPolicy` hoặc `skip-auth` trong production. Timeout không làm tăng quyền.
>
> **Đánh đổi:** Tăng số interface/adapter, chi phí tổ chức package và test. Đổi lại, policy dễ kiểm thử, ít chu kỳ, dễ thay hạ tầng, giảm khả năng bypass khi mở rộng hệ thống.
>
> **Bằng chứng:** Rule import trong CI, đồ thị dependency không có chu kỳ ngoài ngoại lệ được review, unit tests bất biến và integration tests D01–D22, IAM/DB credential thực tế, kiểm thử đường worker/admin và fault injection.
>
> **Rủi ro còn lại:** Adapter không tuân hợp đồng, composition root wiring sai, dynamic import/reflection, IAM quá rộng, TOCTOU phân tán, đường vận hành ngoài use case và cấu hình đổi khi deploy. Có owner và quy trình rà soát.

## 17. Checklist kiểm soát chiều phụ thuộc trước khi triển khai

- [ ] Đã liệt kê các module/domain/use case, entrypoint, infrastructure adapters và composition root.
- [ ] Có dependency graph thể hiện **chiều import** rõ, khác với sequence runtime và luồng dữ liệu.
- [ ] Domain không import controller, HTTP request, ORM, database client, Redis/cloud SDK hoặc secret manager ngoài nhu cầu đã được review.
- [ ] Application phụ thuộc vào domain và port/hợp đồng thuộc lớp trong, không import adapter cụ thể.
- [ ] Infrastructure và transport adapters triển khai giao diện rõ; không viết lại chính sách nghiệp vụ tùy ý.
- [ ] HTTP, worker, CLI, cron và admin entrypoint tác động cùng tài nguyên đều tuân thủ use case/policy hoặc quy trình ngoại lệ có kiểm soát.
- [ ] Principal, tenant và quyền có nguồn có thẩm quyền; không tin header/flag `is_admin` hoặc `approved=true` từ client/message.
- [ ] Phân quyền trên **hành động và tài nguyên** được kiểm tra phía server, không chỉ ở UI/gateway.
- [ ] Query/transaction giới hạn tenant, trạng thái và version; có kiểm thử chéo tenant và TOCTOU.
- [ ] Adapter policy trả quyết định rõ; DENY/UNKNOWN/UNAVAILABLE không tự trở thành PERMIT.
- [ ] Không có global service locator hoặc shared package cấp DB owner, root secret hay bypass bảo mật cho mọi module.
- [ ] Composition root và các cấu hình wiring được kiểm soát; production không inject `AllowAllPolicy` hay tắt auth bằng flag dễ thay.
- [ ] Không có chu kỳ phụ thuộc không được biện minh; có static test trong CI và review ngoại lệ.
- [ ] Có kiểm thử âm cho direct backend, worker job giả, endpoint cũ, admin script và các đường có cùng side effect.
- [ ] Unit tests với fake bảo vệ bất biến, integration tests chứng minh adapter thật và role DB/IAM không vượt quyền.
- [ ] Có kiểm soát lỗi, transaction, outbox/audit và idempotency khi hành động tạo tác động không thể bỏ qua.
- [ ] Thay database, policy SDK hoặc cloud adapter có contract tests, đánh giá mode lỗi và phân quyền sau thay đổi.
- [ ] Review security dependency và attack surface khi thêm library/package, shared utils hoặc entrypoint mới.
- [ ] Test kiểm tra dữ liệu/DB/queue/storage/audit sau request bị từ chối, không chỉ status HTTP.
- [ ] Có ADR, chủ sở hữu kiến trúc, bằng chứng runtime, giới hạn chấp nhận được và phương án rollback.

**Ghi nhớ:** Kiểm soát chiều phụ thuộc không phải phép trang trí folder. Mục tiêu là **đưa quy tắc nghiệp vụ và các bất biến bảo mật vào những hợp đồng có thể kiểm chứng**, để controller, queue, database và cloud chỉ là chi tiết phục vụ chúng. Khi kết hợp dependency inversion với kiểm tra quyền tại điểm thực thi, danh tính đáng tin, đặc quyền tối thiểu, phân tách ranh giới và fail secure, hệ thống dễ thay đổi hơn mà không âm thầm tạo đường đi vòng chính sách.
