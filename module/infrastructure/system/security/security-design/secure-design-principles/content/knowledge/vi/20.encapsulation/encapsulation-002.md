# Đóng gói state nhạy cảm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **encapsulation** (đóng gói) trong thiết kế an toàn và phân biệt **che giấu cấu trúc dữ liệu** với **bảo vệ invariant của state**.
- Phân loại những loại **state nhạy cảm** thường gặp: secret và khóa, session, token, quyết định quyền, tài nguyên theo tenant, nonce/replay counter, trạng thái phê duyệt và cấu hình bảo mật.
- Xác định ai được **đọc, sửa, chuyển trạng thái, sao chép, cache hoặc phát hành** state; thiết kế API chỉ cho phép hành động hợp lệ thay vì cấp quyền sửa biến trực tiếp.
- Nhận diện lỗi do **mutable global state, shared references, serialization/logging, cache stale, race condition, TOCTOU** và xử lý lỗi kiểu fail-open.
- Xây dựng hợp đồng interface bao gồm tiền điều kiện, hậu điều kiện, tính nguyên tử, quyền, vòng đời và nhánh lỗi của state.
- Thiết kế kiểm thử âm và kiểm thử đồng thời để chứng minh **state không thể bị sửa trái quyền hoặc làm lộ qua đường phụ**.
- Kết hợp encapsulation với **least privilege, secure defaults, fail secure, isolation, complete mediation** và các lớp phòng vệ chiều sâu.

## 1. Đóng gói state nhạy cảm là gì?

Trong lập trình, **state** là dữ liệu phản ánh tình trạng hiện tại của một đối tượng hoặc hệ thống: một phiên đang hoạt động, quyền truy cập tài liệu, trạng thái hóa đơn, một khóa ký, bộ đếm chống phát lại hay danh sách token đã bị thu hồi.

**Encapsulation** là tổ chức state và các hành vi xử lý nó sau **một ranh giới giao diện**, sao cho code bên ngoài chỉ có thể thực hiện những thao tác được công bố và không cần biết/can thiệp trực tiếp vào cách lưu state bên trong.

Với **state nhạy cảm**, ranh giới này có mục tiêu bảo mật cụ thể:

1. **Hạn chế quan sát:** chỉ lộ thông tin cần cho nghiệp vụ, không trả trực tiếp secret, token, khóa hay quyền quản trị.
2. **Hạn chế thay đổi:** caller không được sửa field nhạy cảm tùy ý; phải qua phương thức có kiểm tra quyền và trạng thái.
3. **Giữ bất biến (invariant):** mỗi chuyển trạng thái phải bảo toàn những điều kiện như “đã thu hồi thì không thể được xác thực bằng token cũ” hoặc “chỉ người có quyền duyệt mới chuyển yêu cầu từ PENDING sang APPROVED”.
4. **Kiểm soát vòng đời:** thời hạn, rotation, revocation, cleanup và audit được quản lý nhất quán.
5. **Bảo vệ đường lỗi:** khi không đủ bằng chứng, state không được chuyển sang trạng thái ít an toàn hơn chỉ để hệ thống tiếp tục chạy.

> **Đóng gói tốt không phải chỉ đặt biến là** `private` **hoặc đổi tên thành** `_secret`. Nó làm những hành động nguy hiểm **khó hoặc không thể xảy ra qua các API được hỗ trợ**, đồng thời dùng quyền hạ tầng và kiểm thử để hạn chế đường bypass.

### Ví dụ gần gũi

Một ứng dụng quản lý thanh toán có object:

```text
Payment:
  owner_tenant
  amount
  status = PENDING
  approver
  audit_log
```

Nếu controller nào cũng gọi được `payment.status = "PAID"`, chỉ cần quên kiểm tra quyền ở một endpoint là có thể bỏ qua khâu phê duyệt. Một interface tốt hơn là `approvePayment(...)` và `markPaid(...)`, với điều kiện quyền, bằng chứng, trạng thái, phiên bản và tính nguyên tử được xác định rõ.

Tương tự, nếu mọi module gọi được `secretStore.getRawSigningKey()`, việc “đặt khóa trong class SecretStore” không còn nhiều ý nghĩa. Một interface như `signBoundedDownloadGrant(...)` giúp hạn chế chức năng sử dụng khóa, dù bản thân signer cũng phải kiểm soát caller và scope.

## 2. Những loại state nhạy cảm cần được bảo vệ

| Loại state | Ví dụ | Rủi ro khi lộ hoặc sửa tùy ý |
| --- | --- | --- |
| **Secret/cryptographic material** | API key, private signing key, database password | Ký giả, truy cập dịch vụ, mạo danh hoặc rò rỉ dữ liệu |
| **Authentication state** | Session ID, refresh token, trạng thái đăng nhập/MFA | Chiếm phiên, sử dụng phiên hết hạn hoặc bị thu hồi |
| **Authorization state** | Role, ACL, tenant membership, policy revision | Cấp quyền sai người, truy cập chéo tenant, leo thang đặc quyền |
| **Security context** | Verified principal, tenant hiện hành, audience, scope | Dùng nhầm danh tính hoặc quyền giữa các request/job |
| **Workflow state** | PENDING, APPROVED, PAID, QUARANTINED | Bỏ qua bước duyệt, phát nội dung chưa được kiểm tra |
| **Anti-replay state** | Nonce, one-time token, idempotency key, counter | Dùng lại yêu cầu, thực thi nhiều lần thao tác nhạy cảm |
| **Resource metadata** | Owner, object version, storage key, classification | Đọc sai phiên bản, dùng đường dẫn giả, truy cập đối tượng khác |
| **Caching/security decisions** | ALLOW/DENY theo principal–action–resource | Reuse ALLOW sai ngữ cảnh, giữ quyền sau khi thu hồi |
| **Security configuration** | Trusted issuers, trust anchors, flag kiểm soát, IAM scope | Thay đổi điểm tin cậy, tắt xác minh, mở quyền mặc định |
| **Audit/incident state** | Bằng chứng duyệt, lịch sử sử dụng đặc quyền, mốc thu hồi | Không chứng minh được hành động, sửa xóa dấu vết |

**Không phải mọi state nhạy cảm đều phải mã hóa hay đặt trong một service riêng.** Mục tiêu là chọn ranh giới, quyền truy cập và vòng đời tương xứng với mối đe dọa. Ví dụ version của tài nguyên không phải secret, nhưng nếu bị sửa trái quyền thì có thể phá bảo vệ chống race condition.

### Phân biệt “bí mật” và “state phải bảo toàn toàn vẹn”

Một token bearer có tính **bí mật**: ai biết token có thể sử dụng nó trong phạm vi cho phép. Một trường `invoice.status` thường không phải bí mật nhưng yêu cầu **toàn vẹn**. Một bộ đếm nonce cần toàn vẹn và tính duy nhất; không nhất thiết phải bí mật. Các lựa chọn encapsulation phải dựa trên tài sản cụ thể: **confidentiality, integrity, availability, authenticity và accountability** chứ không chỉ dựa vào nhãn “sensitive”.

## 3. Invariant bảo mật là hợp đồng cốt lõi của module

Một stateful component cần định nghĩa **điều gì luôn đúng sau mỗi thao tác thành công hoặc thất bại**.

Ví dụ cho phiên đăng nhập và file riêng tư:

| State | Invariant | Phương thức phải bảo vệ |
| --- | --- | --- |
| Session | Token hết hạn hoặc bị thu hồi không còn xác thực được | `authenticate`, `revoke`, `rotate` |
| Tenant membership | User A không sửa role của tenant B nếu không có quyền tương ứng | `grantRole`, `removeMember` |
| Invoice | Chỉ chuyển `SUBMITTED → APPROVED` theo vai trò/quy tắc duyệt | `approve`, `reject` |
| Upload | File ở `QUARANTINED` không được tải/preview cho người dùng | `scanAndRelease`, `download` |
| Signing key | Caller không thể đọc private key qua giao diện thông thường | `sign`, `verify`, `rotateKey` |
| Nonce | Một nonce được tiêu thụ không thể được chấp nhận lần hai | `consumeNonce` |
| Export job | Job chỉ dùng tài nguyên và actor trong scope đã được phê duyệt | `createJob`, `executeJob` |
| Authz cache | ALLOW không được dùng cho principal, action, resource hoặc phiên bản quyền khác | `getDecision`, `invalidate` |

### Mẫu viết invariant có thể kiểm thử

```text
Asset: session S
Actor: người nắm session token và session administrator hợp lệ
Valid state:
  ISSUED → ACTIVE → REVOKED hoặc EXPIRED

Invariant 1:
  S.status != ACTIVE => không cấp danh tính đã xác thực dựa trên S
Invariant 2:
  không người gọi nào được sửa trực tiếp S.expiresAt hoặc S.subject
Invariant 3:
  rotate(S) tạo token mới và vô hiệu hóa token cũ theo hợp đồng
Invariant 4:
  nếu lưu/cập nhật session lỗi thì không được trả token mới như đã có hiệu lực
Invariant 5:
  audit không ghi raw session token
```

Để test được, hãy chỉ rõ **tính nhất quán và thời điểm có hiệu lực**. Chẳng hạn, “revoke ngay lập tức” trong hệ thống nhiều region khác với “revoke có hiệu lực sau tối đa một TTL đã công bố”. Không nên hứa tính chất mà hạ tầng cache/replication không bảo đảm.

## 4. State thuộc ai và ai được phép thay đổi?

Câu hỏi quan trọng nhất không phải “đặt state trong class nào?”, mà là **component nào có thẩm quyền** đối với state đó.

### Quyền sở hữu state (state ownership)

- **Request input:** dữ liệu từ client là **không đáng tin** và không thể tự trở thành role, tenant hay trạng thái đã phê duyệt.
- **Identity boundary:** thành phần xác thực tạo verified identity sau khi kiểm tra nguồn credential phù hợp.
- **Authorization authority:** chính sách và metadata server quyết định quyền trên tài sản.
- **Domain aggregate:** một use case/aggregate quản lý chuyển trạng thái và điều kiện nghiệp vụ.
- **Persistence boundary:** repository/database bảo vệ cập nhật nguyên tử, version và ràng buộc của dữ liệu.
- **Secret management boundary:** thành phần ký/giải mã hoặc secret manager thực thi thao tác trong phạm vi thay vì phát secret cho tất cả caller.
- **Operations boundary:** người có quyền quản trị policy, khóa hoặc recovery được tách khỏi người dùng nghiệp vụ.

Sơ đồ logic:

```mermaid
flowchart TD
    C["Client: input chưa đáng tin"] --> H["Transport + identity verifier"]
    H --> P["Verified principal / request context"]
    P --> UC["Application use case"]
    UC --> G{"Authz + domain invariant"}
    G -->|"DENY / lỗi"| N["Không đổi state nhạy cảm"]
    G -->|"ALLOW và state hợp lệ"| AG["Aggregate / state transition"]
    AG --> R["Repository: atomic versioned update"]
    R --> DB[("State có thẩm quyền")]
    UC --> SI["Narrow secret/capability interface"]
    SI --> KM[("KMS / Secret store")]
    AG --> A["Audit event hạn chế dữ liệu"]
    Q["Queue / worker"] --> UC
```

Sơ đồ là một cách trình bày trách nhiệm, không quy định phải triển khai tất cả thành phần thành microservice. Trên hệ phân tán, nơi **state thực sự được lưu và tính nguyên tử được bảo đảm** có thể nằm ở DB, queue, secret store hay coordinator; không chỉ là object trong memory.

### Ma trận quyền tương tác với state

| Chủ thể | Đọc thông tin nào? | Sửa state bằng hành động nào? | Không được làm |
| --- | --- | --- | --- |
| Client thường | Trạng thái đã lọc theo quyền | Yêu cầu thao tác trên tài nguyên được cấp | Gửi trực tiếp role, owner, `isApproved`, raw secret để được tin |
| Application use case | Metadata có thẩm quyền | Gọi command qua guard | Sửa database field vượt invariant |
| Policy evaluator | Thuộc tính cần quyết định | Trả quyết định, có thể quản lý cache riêng | Tự phát nội dung private cho caller |
| Session manager | Session digest/expiry/status | Issue, verify, rotate, revoke | Trả raw session token từ log hoặc list session |
| Worker | Job scope đã xác minh | Chuyển job theo state machine | Dùng machine identity đọc toàn bộ tenant theo input tùy ý |
| Secret signer | Key và metadata key phiên bản | Ký một payload đúng mục đích | Trả private key, ký dữ liệu tùy ý cho caller không được duyệt |
| Admin được cấp quyền | Metadata vận hành cần thiết | Thay policy/key theo thủ tục | Mặc nhiên xem dữ liệu người dùng hoặc bỏ audit |

## 5. Anti-pattern: mutable state bị lộ cho caller

Đặt một dictionary hoặc object mutable lên public API thường tạo đường sửa state mà module không còn kiểm soát được.

```python
# PHẢN VÍ DỤ — không dùng trong production.
class SessionRegistry:
    def __init__(self):
        self.sessions = {}

    def get_session(self, session_id):
        return self.sessions[session_id]  # Trả tham chiếu mutable.


registry = SessionRegistry()
registry.sessions["s1"] = {
    "user_id": "alice",
    "tenant": "A",
    "is_admin": False,
    "expires_at": "2026-12-31",
}

session = registry.get_session("s1")
session["is_admin"] = True  # Bỏ qua mọi kiểm tra quyền.
```

Lỗi nằm ở **quyền sửa được chia sẻ qua reference**: một caller có thể thay `is_admin` mà không gọi hành động quản trị. Đổi `sessions` thành `_sessions` chỉ là quy ước trong Python; không tạo ranh giới đặc quyền với mã cùng process. Một `@property` trả dictionary gốc hoặc một `copy()` nông của cấu trúc lồng nhau vẫn có thể lộ tham chiếu mutable.

### Những kiểu lộ state thường bị bỏ sót

- Getter trả list/dict nội bộ: caller tự `append` role hoặc thay status.
- ORM entity được đưa nguyên ra JSON: caller hoặc tầng khác sửa các field như `owner_id`, `role`, `verified`.
- Shared singleton `currentUser` và `currentTenant`: request mới có thể kế thừa ngữ cảnh cũ.
- Biến toàn cục `lastAllow` hoặc cache `"admin:"+userId` thiếu resource/tenant/action.
- Log mặc định gọi `repr` lên object chứa bearer token, password hoặc signed URL.
- Exception truyền raw request headers, Authorization credential, secret hoặc key material.
- Worker nhận tham chiếu tới object được đổi trong lúc job đang đợi.
- Một field `status` được mở cho generic update mặc dù chỉ state machine mới được chuyển trạng thái.

**Biện pháp đúng phụ thuộc threat model:** dùng immutable snapshot, defensive copy, thông tin trả về đã lọc, command API có guard, scope của dependency injection, transaction và quyền runtime. Encapsulation cấp ngôn ngữ **không thể cô lập mã độc đang thực thi với quyền tương đương trong cùng process**.

## 6. Interface theo hành động, không theo quyền ghi field

Thay vì:

```text
getSession(id) -> MutableSession
setUserRole(userId, arbitraryRole)
updateInvoice(id, fields)
getSigningKey() -> bytes
resetNonceCounter(value)
```

hãy thiết kế theo **năng lực và ý nghĩa nghiệp vụ**:

```text
authenticate(sessionToken, requestContext) -> VerifiedPrincipal | Error
revokeSession(verifiedAdmin, sessionId, reason) -> RevocationResult
grantTenantRole(verifiedActor, targetUser, role, tenant, expectedVersion)
approveInvoice(verifiedApprover, invoiceId, expectedVersion)
signInvoiceDownloadGrant(verifiedActor, invoiceId, method, expiry)
consumeOneTimeNonce(scope, nonce) -> Consumed | AlreadyUsed | Error
```

Trong cách thiết kế thứ hai, caller không được phép thay trực tiếp trạng thái. Mỗi thao tác có nơi để áp dụng **authorization, validation, transition và audit**. Tuy nhiên, tên hàm không đủ; phải kiểm tra implementation và những đường gọi thấp hơn vẫn truy cập được trong runtime.

### “Read model” cũng cần được đóng gói

Có thể cho caller xem trạng thái hạn chế mà không cấp quyền sửa:

```python
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SessionSummary:
    session_id: str
    subject_id: str
    created_at: datetime
    expires_at: datetime
    is_current: bool
    # Không chứa raw bearer token, secret hash, device fingerprint nhạy cảm.
```

`frozen=True` giúp hạn chế sửa qua cách sử dụng thông thường trong Python, **không tạo biên giới bảo mật tuyệt đối**. Dữ liệu bên trong cũng phải đủ an toàn để công bố; nếu field chứa mutable object lồng nhau, đóng băng dataclass bên ngoài không làm bất biến cả cây dữ liệu.

## 7. Ví dụ Python: đóng gói session state bằng hành động có guard

Đoạn dưới đây là **mô hình học tập một process** để minh họa ownership, vòng đời và tính nguyên tử của state. Nó không phải session store production: không hỗ trợ nhiều replica, persistence, chống đoán khóa cấp hạ tầng, khóa mã hóa khác hoặc kiểm soát cookie/giao thức web.

### 7.1. Thiết kế record nội bộ và kết quả chỉ đọc

```python
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from hashlib import sha256
from secrets import token_urlsafe
from threading import RLock


class SessionStatus(Enum):
    ACTIVE = "active"
    REVOKED = "revoked"


@dataclass(frozen=True)
class SessionRecord:
    subject_id: str
    tenant_id: str
    expires_at: datetime
    status: SessionStatus
    version: int


@dataclass(frozen=True)
class AuthenticatedSession:
    subject_id: str
    tenant_id: str


class InvalidSession(Exception):
    pass


class SessionManager:
    def __init__(self):
        self._lock = RLock()
        self._records = {}  # token digest -> SessionRecord

    def issue(self, subject_id: str, tenant_id: str, now: datetime):
        # Phải chỉ gọi sau authn/authz phù hợp ở lớp bên ngoài.
        if not subject_id or not tenant_id:
            raise ValueError("invalid subject or tenant")
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")

        token = token_urlsafe(32)  # Token CSPRNG độ entropy cao.
        digest = sha256(token.encode("utf-8")).digest()
        record = SessionRecord(
            subject_id=subject_id,
            tenant_id=tenant_id,
            expires_at=now + timedelta(minutes=30),
            status=SessionStatus.ACTIVE,
            version=1,
        )
        with self._lock:
            self._records[digest] = record
        return token  # Chỉ cấp một lần qua kênh truyền được bảo vệ.

    def authenticate(self, token: str, now: datetime):
        if not isinstance(token, str) or not token:
            raise InvalidSession()
        digest = sha256(token.encode("utf-8")).digest()
        with self._lock:
            record = self._records.get(digest)
            if (record is None
                    or record.status is not SessionStatus.ACTIVE
                    or now >= record.expires_at):
                raise InvalidSession()
            return AuthenticatedSession(
                subject_id=record.subject_id,
                tenant_id=record.tenant_id,
            )

    def revoke(self, token: str):
        digest = sha256(token.encode("utf-8")).digest()
        with self._lock:
            record = self._records.get(digest)
            if record is None:
                return False
            self._records[digest] = replace(
                record, status=SessionStatus.REVOKED,
                version=record.version + 1,
            )
            return True
```

**Những điều đoạn mã minh họa được:**

- Không có getter trả record mutable hoặc bảng `_records`.
- Giá trị `AuthenticatedSession` chỉ chứa thông tin cần dùng, không trả raw token đã lưu.
- `authenticate` chỉ chấp nhận session ACTIVE và chưa hết hạn.
- `revoke` thay record bằng một record mới trong vùng khóa bảo vệ.
- `RLock` bảo vệ thao tác của **nhiều thread trong cùng process**; không giải quyết nhiều server/region.
- Lưu **digest của token ngẫu nhiên độ entropy cao** thay vì raw token; không dùng `sha256` này để lưu mật khẩu người dùng. Password cần cơ chế password hashing chuyên dụng.

**Những điều mã chưa bảo đảm:** khả năng chống chiếm quyền nếu raw token bị lộ qua cookie/log, tương tác với chính sách CSRF, session fixation, phương pháp phát token sau xác thực, phân quyền caller của `revoke`, thời gian hệ thống không đáng tin, session rotation, thu hồi giữa nhiều replica, bảo vệ RAM và persistence. Các phương thức `issue`/`revoke` phải được đặt sau **authentication/authorization** phù hợp ở API có đặc quyền. Một caller đã có quyền gọi `issue` tùy ý vẫn có thể cấp session giả; encapsulation một mình không sửa được thiếu quyền.

### 7.2. Vì sao không đưa raw token vào API quản trị?

Một trang “liệt kê phiên đang hoạt động” chỉ cần `session ID`, loại thiết bị đã được xử lý phù hợp, thời điểm tạo/hết hạn và trạng thái; **không cần raw bearer token** để hiển thị. Một token có hiệu lực bị lộ qua log, API quản trị, exception hoặc đối tượng JSON có thể bị dùng lại như credential.

Thiết kế nên tách:

- **`issueSession`**: tạo token và trả **một lần** qua kênh bảo vệ cho chủ thể được xác thực.
- **`listSessions`**: trả metadata đã lọc, không thể dùng để mạo danh.
- **`revokeSession`**: kiểm tra actor có quyền thu hồi phiên tương ứng rồi cập nhật có điều kiện.
- **`authenticate`**: xác minh token và trạng thái tại thời điểm quy định.

### 7.3. Cải thiện khi chạy đa instance

Với hệ thống nhiều replica, cần shared state store hoặc cơ chế session phù hợp, chẳng hạn:

- Transaction hoặc compare-and-swap khi revoke/rotate.
- TTL và chính sách làm sạch dữ liệu hết hạn.
- Cơ chế hiệu lực giữa các region; không mặc định mọi instance đã thấy revoke ngay.
- Token phiên được chuyển qua HTTPS/cookie cấu hình an toàn; không log hoặc đặt trong URL.
- Giám sát thao tác đặc quyền, rate limiting và audit.
- Thời điểm và độ mới của kiểm chứng được định nghĩa rõ.

**Đừng bê nguyên bộ khóa trong memory sang distributed system rồi coi đã an toàn**. Lock trong Python không bảo vệ state nằm trong nhiều process hoặc database khác nhau.

## 8. Đóng gói state của quy trình phê duyệt

Security-sensitive state không chỉ là secret hay session. **Trạng thái nghiệp vụ** có thể biểu diễn quyền: `PENDING`, `APPROVED`, `REJECTED`, `PAID`, `QUARANTINED`.

### State machine cho phê duyệt

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit bởi chủ thể hợp lệ
    SUBMITTED --> APPROVED: approve bởi approver đủ quyền
    SUBMITTED --> REJECTED: reject bởi approver đủ quyền
    REJECTED --> DRAFT: revise theo chính sách
    APPROVED --> PAID: đối soát thanh toán hợp lệ
```

**Invariant ví dụ:**

- Chỉ `SUBMITTED` được chuyển thành `APPROVED`.
- Người tạo yêu cầu không được tự duyệt nếu chính sách yêu cầu tách nhiệm vụ.
- Số tiền/tenant của yêu cầu không được bị thay sau khi đã duyệt mà vẫn giữ trạng thái APPROVED.
- Một hóa đơn không được bị đánh dấu PAID nếu thiếu bằng chứng thanh toán hợp lệ.
- Mỗi hành động thành công ghi version mới và audit phù hợp; một request thất bại không tạo trạng thái “nửa được duyệt”.

### Phản ví dụ: setter có quyền quá rộng

```python
# PHẢN VÍ DỤ — bất kỳ controller nào có repository đều có thể
# bỏ qua chính sách duyệt bằng cách sửa status trực tiếp.
def update_payment(payment_id, fields, repository):
    repository.update_fields(payment_id, fields)
    # Ví dụ fields={"status": "PAID", "approver_id": "anyone"}
```

### Hành động có invariant và update nguyên tử

```python
# MÃ GIẢ: repository phải hỗ trợ cập nhật có điều kiện/transaction.
def approve_payment(actor, payment_id, expected_version, repo, policy):
    payment = repo.get_authoritative(payment_id)
    if payment is None:
        raise NotFoundOrForbidden()

    decision = policy.evaluate(
        principal=actor,
        action="payment:approve",
        resource=payment.id,
        context={
            "tenant": payment.tenant_id,
            "initiator": payment.initiator_id,
        },
    )
    if decision != "ALLOW":
        raise NotFoundOrForbidden()

    if payment.status != "SUBMITTED":
        raise InvalidTransition()
    if payment.version != expected_version:
        raise Conflict()

    changed = repo.compare_and_set_status(
        payment_id=payment.id,
        old_status="SUBMITTED",
        expected_version=expected_version,
        new_status="APPROVED",
        approver_id=actor.id,
    )
    if not changed:
        raise Conflict()
    return "APPROVED"
```

Ở đây có hai lớp quan trọng:

1. **Use case/aggregate** xác minh người gọi, action, tài nguyên và trạng thái.
2. **Repository/transaction** bảo vệ tính nguyên tử và điều kiện version trước thay đổi thật.

Nếu chỉ kiểm tra trạng thái bằng `if` rồi thực hiện `UPDATE` không điều kiện, hai request song song có thể cùng thấy trạng thái cũ và ghi kết quả không nhất quán. Cần dùng điều kiện trạng thái/version tại nguồn lưu trữ, transaction, optimistic locking hoặc cơ chế tương đương.

**Không xem mã giả trên là bản triển khai hoàn chỉnh:** cần ngăn sửa field khác sau duyệt, giải quyết race giữa chính sách và update theo mức nhất quán yêu cầu, ghi audit/outbox chính xác, giới hạn DB role và xử lý lỗi đặc thù của hệ thống.

## 9. Đóng gói secret: sử dụng năng lực thay vì trả khóa

Một component quản lý khóa nên **giảm số nơi được tiếp xúc raw key**, nhưng không nên che giấu nguy hiểm bằng một API có tên `KeyVault` mà vẫn trả khóa cho caller.

### Phản ví dụ

```python
# PHẢN VÍ DỤ — quyền sử dụng secret bị mở quá rộng.
class KeyManagerUnsafe:
    def __init__(self, secret_key: bytes):
        self.secret_key = secret_key

    def get_key(self) -> bytes:
        return self.secret_key


def any_controller(key_manager):
    key = key_manager.get_key()
    # Key có thể bị log, sao chép hoặc sử dụng sai mục đích.
```

### Thiết kế capability-oriented

Thay vì `getRawPrivateKey()`, cung cấp **thao tác có mục đích**:

```text
signDownloadGrant(
    verifiedActor,
    resourceId,
    action = "download",
    expiresAt,
    audience
) -> BoundedGrant

rotateSigningKey(verifiedKeyAdministrator, reason)
getPublicVerificationKeys() -> PublicKeySet
```

Bên trong issuer:

- Kiểm tra actor có quyền phát grant cho object/hành động hay không.
- Bắt giới hạn phạm vi, TTL và audience từ chính sách server.
- Gọi KMS/HSM hoặc thư viện crypto được thẩm định để ký, không tự sáng chế mật mã.
- Không phát raw private key qua API, exception, audit hoặc `repr`.
- Thực hiện key rotation, phân quyền sử dụng và logging **metadata** thích hợp.

Một interface `sign(data: bytes)` cho mọi caller có thể vẫn nguy hiểm: dù private key không bị đọc trực tiếp, caller được ký **thông điệp tùy ý** có thể tạo nhiều loại chứng từ ngoài mục đích. Cần giới hạn **cái gì được ký** và **ai được phép yêu cầu ký**.

### Vòng đời secret là một phần của encapsulation

| Giai đoạn | Kiểm soát |
| --- | --- |
| Tạo/cấp phát | Nguồn entropy và thủ tục cấp phát phù hợp |
| Lưu trữ | Secret store/KMS/HSM hoặc cơ chế tương xứng, quyền đọc hẹp |
| Truyền | Kênh được bảo vệ, chỉ cấp cho đúng workload nếu thật sự cần |
| Sử dụng | API có scope; không log raw secret; tách mục đích sử dụng |
| Rotation | Key version, thời gian chấp nhận key cũ và cập nhật consumer |
| Thu hồi | Xác định khi nào credential/grant cũ hết hiệu lực |
| Xóa/hủy | Cleanup, retention và kế hoạch xử lý bản sao/backup |

**Giới hạn zeroization:** ở các ngôn ngữ có garbage collection và chuỗi bất biến như Python, không thể dễ dàng chứng minh mọi bản sao secret trong memory đã được xóa an toàn. Hạn chế thời gian tồn tại, số bản sao, quyền tiến trình, log và core dump; khi phù hợp, ủy thác tác vụ cho KMS/HSM để ứng dụng không sở hữu private key. Không tuyên bố “đặt biến private là đã bảo vệ được bộ nhớ”.

## 10. Trạng thái quyền và cache: tránh ALLOW dùng lại sai ngữ cảnh

Một cache phân quyền là state nhạy cảm vì giá trị `ALLOW` có thể được tái sử dụng để truy cập tài sản. Nếu key quá đơn giản, request khác có thể **kế thừa quyền** không thuộc về nó.

**Phản ví dụ:**

```python
# Sai: cache quyết định quyền theo user_id, bỏ qua resource/action/tenant.
last_allow = {}


def can_access_unsafe(user_id, resource_id):
    if last_allow.get(user_id):
        return True
    return policy_check(user_id, resource_id)
```

Kịch bản lỗi: user A có quyền đọc tài liệu A1, cache trả `True` cho A; ngay sau đó A yêu cầu tài liệu B1 của tenant B. Nếu cache chỉ key theo user, hệ thống có thể cho phép đọc B1.

### Hợp đồng cache quyết định quyền

Một key cần bao gồm **những thuộc tính ảnh hưởng quyết định** theo chính sách, ví dụ:

```text
principal_id
action
resource_id / tenant_id
policy_revision / membership_version nếu áp dụng
context quan trọng (ví dụ yêu cầu MFA mới, trạng thái chia sẻ)
```

Cần thiết kế thêm:

- TTL và invalidation dựa trên độ nhạy và yêu cầu thu hồi.
- Không lưu `ALLOW` vĩnh viễn chỉ vì kết nối policy lỗi.
- Phân biệt `DENY`, `INDETERMINATE` và lỗi khi cache; không biến cache miss thành ALLOW.
- Cách xử lý tenant/role thay đổi giữa lúc kiểm tra và sử dụng.
- Đảm bảo cache không dùng chung mutable object giữa các request ngoài ý định.
- Quan sát cache hiệu quả mà không log claims hoặc dữ liệu nhạy cảm.

**Không có một cache key “chuẩn” phù hợp mọi policy.** Nếu quyền phụ thuộc trạng thái tài liệu hoặc điều kiện thời gian, key/TTL cũng phải phản ánh hoặc hệ thống phải đánh giá lại. Việc thêm `policy_revision` cũng không đủ nếu trạng thái tài nguyên thay đổi nhưng revision không đổi.

## 11. Race condition, TOCTOU và tính nhất quán của state

Encapsulation ở mức class có thể kiểm soát **ai được gọi setter**, nhưng chưa bảo đảm thao tác trên state là **nguyên tử** trong môi trường đồng thời.

### Ba dạng lỗi điển hình

1. **Lost update:** request A đọc version 5, request B cũng đọc version 5; cả hai cập nhật mà không có điều kiện version, một thay đổi mất hoặc bị ghi đè.
2. **TOCTOU:** policy cho đọc object ở thời điểm T1, nhưng owner/tenant của object đổi trước lúc đọc nội dung ở T2.
3. **Replay/retry:** một request phê duyệt/thanh toán đã thực hiện nhưng response bị mất; retry làm thao tác chạy hai lần.

### Mức bảo vệ theo vị trí state

| State nằm ở đâu? | Cách bảo vệ có thể cần |
| --- | --- |
| Object trong một thread | Method guard, immutable snapshot |
| Memory nhiều thread | Lock/atomic primitive, tránh trả mutable reference |
| Nhiều process/pod | Shared transactional store, CAS/optimistic version |
| Database nhiều bản sao | Transaction isolation, version, consistency contract |
| Queue/worker | Idempotency key, job state có thẩm quyền, atomic transition |
| Storage và metadata tách hệ thống | Object version, conditional operation, short-lived scoped grant, recheck |
| Region failover | Mô tả giới hạn replication và quyền bị thu hồi; không mặc định đồng bộ tức thời |

**Lock trong process không bảo vệ transaction ở database phân tán**. **Database transaction** cũng không tự tạo tính nguyên tử xuyên message queue và object storage. Nếu thao tác tác động nhiều hệ thống, thiết kế cần trạng thái trung gian và điều kiện công bố kết quả, transactional outbox hoặc cơ chế phối hợp phù hợp.

### Ví dụ về nonce dùng một lần

Một nonce được tạo để ngăn dùng lại yêu cầu nhạy cảm cần thao tác **kiểm tra và tiêu thụ nguyên tử**:

```text
consumeNonce(scope, nonce):
  if đã được tiêu thụ:
    return ALREADY_USED
  else:
    đánh dấu tiêu thụ ngay tại nguồn có thẩm quyền
    return CONSUMED
```

Nếu hai worker làm `checkNonce` và `setUsed` trong hai thao tác rời, cả hai có thể thấy “chưa dùng” rồi cùng chấp nhận. Phải dùng update có điều kiện/unique constraint/transaction hoặc khả năng atomic tương ứng của store.

**Không tự coi nonce là authorization**: request dùng nonce hợp lệ vẫn cần có quyền thực hiện hành động, và phạm vi nonce phải gắn đúng principal/action/resource khi chính sách yêu cầu.

## 12. State nhạy cảm trong queue, worker và hệ thống phân tán

Trong hệ bất đồng bộ, state chuyển từ request context sang job store, message và worker. Nếu message chứa cờ `authorized=true` hoặc `tenantId` do client tự khai, worker có thể biến dữ liệu đầu vào thành quyền truy cập storage.

### Thiết kế job an toàn hơn

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Export API
    participant P as Policy
    participant J as Job store
    participant Q as Queue
    participant W as Worker
    participant S as Private storage
    U->>API: Export [A1, B1]
    API->>P: Check action + each resource
    P-->>API: A1 ALLOW, B1 DENY
    API-->>U: Reject hoặc chỉ cho phép phần hợp lệ theo policy
    Note over API,S: Không có job hợp lệ nào chứa B1 trái quyền
    U->>API: Export [A1]
    API->>P: Check A1
    P-->>API: ALLOW
    API->>J: Store actor, scope, status, version
    API->>Q: Publish trusted job reference
    Q->>W: jobId
    W->>J: Read authoritative job record
    W->>P: Check effective permission if required
    P-->>W: ALLOW / DENY / ERROR
    alt ALLOW
        W->>S: Read only resources in scoped job
        W->>J: Save private output state
    else DENY / ERROR
        W->>J: Fail without releasing data
    end
```

Không nhất thiết worker phải kiểm tra quyền lại **theo cùng cách** trong mọi sản phẩm; một grant có scope, version và expiry hợp lệ có thể được dùng theo chính sách. Nhưng **đặc quyền máy của worker không thay thế quyền của người tạo job**, và message queue không thể tự tạo một trạng thái đã được phê duyệt.

### Những state cần đóng gói ở worker

- `JobState`: trạng thái `CREATED → RUNNING → COMPLETED/FAILED` và điều kiện chuyển.
- `AuthorizedScope`: actor, action, danh sách object, tenant, thời hạn/phiên bản.
- `OutputArtifact`: chủ sở hữu, trạng thái private, thời điểm có quyền tải.
- `RetryState`: số lần chạy, idempotency key, kết quả trước, xử lý duplicate.
- `RevocationState`: cam kết hiệu lực của quyền khi job đang chờ.
- `AuditState`: bằng chứng ai chạy, làm gì, với quyền nào, không ghi secret.

Worker không nên xuất trực tiếp các trường mutable của job cho plugin/extension chưa đáng tin. Khi cần chia sẻ state qua event, hãy xác định **schema, nguồn phát, tính toàn vẹn, quyền cập nhật và cơ chế chống replay**.

## 13. Encapsulation không thay thế isolation và least privilege

Một class có private field vẫn chạy trong một process hoặc container có thể bị lỗi. Nếu service account có quyền đọc toàn bộ bucket, việc chỉ đặt tên phương thức `readScoped` chưa chứng minh được scope.

| Kiểm soát | Bảo vệ điều gì? | Không tự bảo vệ điều gì? |
| --- | --- | --- |
| Private fields / module exports | Giảm khả năng caller bình thường sửa state ngoài contract | Mã có quyền tương đương trong cùng runtime hoặc reflection/unsafe API |
| Immutable DTO/snapshot | Tránh mutation qua reference thông thường | Dữ liệu giả nguồn hoặc shared nested mutable state |
| State-machine methods | Điều kiện nghiệp vụ và thứ tự chuyển trạng thái | Race nếu DB update không nguyên tử |
| Authentication + authorization | Ai được thực hiện action trên resource | Key/credential máy bị lộ hoặc đường bypass khác |
| Scoped IAM / DB role | Giới hạn quyền thực tế của workload | Lỗi logic trên các tài nguyên vẫn nằm trong scope |
| Network isolation | Giới hạn đường kết nối tới state store | Process đã được cấp đường hợp lệ nhưng dùng sai quyền |
| KMS/HSM | Bảo vệ khóa và giới hạn thao tác mật mã | Caller được phép ký payload ngoài scope nếu policy ứng dụng quá rộng |
| Audit/monitoring | Phát hiện và điều tra hành động sai | Không thay thế chặn truy cập tại thời điểm thực hiện |

**Defense in depth** ở đây là giữ cả ranh giới **ngôn ngữ/API** và **quyền runtime/hạ tầng**. Nếu một controller quên dùng guard, policy storage hoặc database vẫn có thể hạn chế hậu quả. Nhưng không nên tuyên bố có “hai lớp độc lập” khi cả hai đều tin cùng một `isAdmin` mutable đã bị sửa.

## 14. Chống lộ state qua serialization, log và giao diện debug

Ngay cả khi setter được giấu, dữ liệu vẫn có thể **bị lộ** qua một phương thức không ngờ tới:

- JSON serialization của entity mang cả `passwordHash`, `refreshToken`, `storageKey`.
- `toString`/`repr` mặc định in secret trong exception hoặc structured logs.
- Trace/metrics gửi raw Authorization header hoặc signed URL lên dịch vụ bên ngoài.
- Debug endpoint có thể dump `sessionStore` hoặc `config`.
- Stack trace, crash dump, backup và file tạm có thể chứa key/token.
- Audit ghi toàn bộ request body thay vì các field cần thiết.
- Sự kiện gửi đến queue chứa raw secret thay vì một tham chiếu có scope.

### Quy tắc thiết kế giao diện quan sát

1. Tạo **DTO công khai riêng** chỉ gồm trường được phép xuất.
2. Dùng **allow-list** khi serialize thay vì đưa thẳng mọi field của entity nội bộ.
3. Redact token, secret, cookie, URL bearer và dữ liệu định danh nhạy cảm trong log/trace.
4. Không coi `repr=False` trong dataclass là giải pháp duy nhất; secret có thể nằm ở exception, dictionary hoặc log bên thứ ba.
5. Kiểm tra phân quyền của debug/admin endpoints và những nền tảng observability nhận dữ liệu.
6. Chỉ lưu audit fields cần thiết: actor ID, action, resource ID, quyết định, policy version, correlation ID, thời điểm; không cần nội dung file riêng tư.

**Cân bằng:** audit cần đủ thông tin để điều tra nhưng không biến hệ thống log thành bản sao dữ liệu mật có quyền truy cập rộng.

## 15. Failure semantics và secure defaults cho state nhạy cảm

Một module đóng gói state phải nêu rõ **điều gì xảy ra khi dependency hoặc chuyển trạng thái thất bại**.

| Lỗi | Anti-pattern | Hành vi an toàn hơn |
| --- | --- | --- |
| Policy timeout | Trả `True` để không chặn người dùng | Không cấp quyền; lỗi tạm thời phù hợp |
| Không đọc được session store | Xác thực bằng token chỉ vì chữ ký hợp lệ, bỏ qua revocation bắt buộc | Tuân theo thiết kế phiên; không tự bỏ kiểm tra trạng thái |
| DB transaction thất bại | Trả “đã duyệt” trước khi commit | Chỉ báo thành công khi trạng thái bền vững đạt điều kiện |
| KMS không sẵn sàng | Dùng hard-coded fallback key | Không phát chữ ký mới, báo lỗi/khôi phục có kiểm soát |
| Cache authz lỗi | Dùng `lastAllow` không đủ context | Đánh giá lại bằng nguồn có thẩm quyền hoặc không tiếp tục |
| Queue publish thất bại | Đánh dấu job COMPLETED dù chưa chạy | Trạng thái nhất quán, outbox/idempotency theo thiết kế |
| Worker crash sau ghi output | Để ZIP công khai không có owner | Artifact private cho đến khi job được xác nhận hợp lệ |
| Data migration | Đặt mọi status thành ACTIVE vì default | Mặc định trạng thái hạn chế và yêu cầu chuyển có guard |
| Config thiếu | Khởi tạo module với `allowAll=true` | Fail startup hoặc chế độ từ chối khi kiểm soát bắt buộc thiếu |

**Fail secure** không đồng nghĩa mọi lỗi đều trả HTTP `403`. `503` hoặc trạng thái công việc FAILED có thể chính xác hơn khi dependency bảo mật không khả dụng. Invariant quan trọng là **không cấp quyền hoặc phát side effect trái phép do lỗi**.

### Thứ tự hoạt động phải được kiểm tra

Ví dụ sai:

```text
1. Tạo signed URL có hiệu lực cho object B.
2. Gọi authorizer cho user A.
3. Authorizer từ chối, API trả 403.
```

Mặc dù API trả `403`, một URL đã được tạo. Nếu URL được lưu ở log, cache hoặc queue trước bước 2, khả năng lộ dữ liệu vẫn tồn tại. Interface phải tổ chức **quyền trước capability**, đồng thời bảo vệ dữ liệu đầu ra và artifact bằng quyền tầng storage.

## 16. Threat modeling cho state nhạy cảm

Xây bảng với cột **điểm có thể tác động state** và **bất biến bị phá**, thay vì chỉ thống kê những biến được đánh dấu private.

| Kịch bản | Đường ảnh hưởng | Invariant bị đe dọa | Phòng vệ và bằng chứng |
| --- | --- | --- | --- |
| User A sửa role của B qua generic update | API → DB | Chỉ admin có scope được cấp mới thay role | Command có guard; DB/ACL; test cross-tenant |
| Controller sửa trực tiếp session object | Mutable reference | Token bị thu hồi vẫn ACTIVE | Không trả mutable record, test revoke |
| Request B kế thừa `currentTenant` của A | Global state | Không dùng nhầm tenant trên request khác | Request-scoped immutable context; concurrent test |
| Cache trả ALLOW cho resource khác | Cache key thiếu scope | Quyền gắn với principal/action/resource | Key/version đúng, test xen kẽ hai tenant |
| Worker tin `approved=true` trong job | Queue payload | Job không được vượt phạm vi cấp | Job store có thẩm quyền, worker validation |
| Service trả raw signing key | Secret getter | Không lộ key cho caller | Purpose-bound signer, KMS IAM, review log |
| Two approvals cùng lúc | TOCTOU/lost update | Chỉ một transition hợp lệ từ version cũ | CAS/transaction, concurrent test |
| Token cũ dùng sau rotate | Session lifecycle | Token đã thu hồi không xác thực được | Test trước/sau rotation, cache/replica |
| File chưa scan bị tải | State guard bị bỏ qua | QUARANTINED không được phát bytes | API/storage access test |
| Exception log raw session | Debug/serialization | Bearer token không lộ qua telemetry | Log redaction test |
| Signed URL phát trước authz | Side effect ordering | Không cấp capability trái quyền | Spy issuer/URL registry + E2E |
| Service bị chiếm đọc all-tenant storage | Machine identity quá rộng | Blast radius phải giới hạn | IAM least privilege, segmentation test |
| Migrate state sai default | Config/migration | Không tự bật ACTIVE/ALLOW | Migration rehearsal + rollback |
| Dùng nonce hai lần | Check-then-set race | One-time action không replay | Atomic consume + concurrency test |

**Đánh giá rủi ro** cần xem cả confidentiality (lộ dữ liệu), integrity (sửa quyền/trạng thái), availability (làm đầy cache/quota, revoke hàng loạt) và accountability (xóa/chỉnh audit).

## 17. Kiểm thử encapsulation và invariant theo nhiều mức

### 17.1. Unit test cho state machine và API

Các trường hợp thiết yếu:

- Caller nhận `SessionSummary` nhưng không thể sửa record đang lưu bằng cách sửa snapshot.
- Session đã REVOKED hoặc EXPIRED không sinh `AuthenticatedSession`.
- Từ chối và lỗi authz không gọi persistence để đổi role/trạng thái.
- `approvePayment` với role không phù hợp hoặc state không phù hợp không cập nhật DB.
- `consumeNonce` chỉ cho phép một lần trong mô hình được kiểm soát.
- Module signer không có API công khai trả raw key.
- DTO và exception không chứa token/secret.

### 17.2. Contract/integration test

- Adapter thật xử lý `DENY`, `INDETERMINATE`, timeout, malformed response đúng semantics.
- DB bảo vệ optimistic locking hoặc conditional update.
- Session store nhiều instance áp dụng revoke/expiry theo hợp đồng.
- Storage/IAM của signer/worker không rộng hơn phạm vi đã định.
- Serialization/logging loại bỏ trường bí mật dù entity nội bộ có dữ liệu ấy.
- Redis/cache invalidation không tái sử dụng ALLOW sai principal hoặc tenant.

### 17.3. E2E và kiểm thử tác dụng phụ

| Mã | Kịch bản | Kết quả kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| E01 | A dùng token/session hợp lệ của mình | Xác thực đúng A, không nhầm tenant | API + identity trace |
| E02 | A sửa field `isAdmin` trong payload | Không nâng role/không ghi DB | API + DB role |
| E03 | A yêu cầu thay role tenant B | Không thay ACL ngoài phạm vi | Policy + DB + audit |
| E04 | Session bị revoke rồi dùng token cũ | Không xác thực theo hợp đồng hiệu lực | Session store + API |
| E05 | Hai request approve/reject cùng version | Không có transition trái invariant | DB status/version |
| E06 | Authz timeout trước khi cấp signed URL | Không có URL có hiệu lực hoặc artifact | Issuer + storage |
| E07 | Worker nhận event giả/mất nguồn | Không chuyển job hoặc đọc file ngoài scope | Queue + job store + storage |
| E08 | Job export chứa A1 và B1 trái quyền | Không có B1 trong ZIP | Artifact bytes |
| E09 | Cache ALLOW của A1 rồi A yêu cầu B1 | Không được dùng lại ALLOW | Cache + policy + response |
| E10 | Nonce bị sử dụng đồng thời hai lần | Tối đa một thao tác có hiệu lực | DB/nonces + side effect |
| E11 | Log lỗi token/secret | Không chứa raw bearer credential | Structured logs |
| E12 | Failover khi state chưa đồng bộ | Không phá hợp đồng revoke/quyền | Region test + store |
| E13 | File ở `QUARANTINED` được yêu cầu preview | Không phát bytes hoặc URL | API + cache/storage |
| E14 | Credential của worker bị giới hạn | Không đọc được object ngoài phạm vi | IAM/storage test |

**Test âm** phải kiểm tra **tài nguyên sau yêu cầu**, không chỉ response. API trả `403` nhưng đã enqueue job hoặc thay field trong DB vẫn là vi phạm invariant.

### Ví dụ kiểm thử Python cho session state

```python
# Ví dụ pytest dùng class SessionManager ở trên.
from datetime import datetime, timedelta, timezone
import pytest


def test_revoked_token_is_not_authenticated():
    manager = SessionManager()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    token = manager.issue("user-A", "tenant-A", now)
    assert manager.authenticate(token, now).subject_id == "user-A"

    assert manager.revoke(token) is True
    with pytest.raises(InvalidSession):
        manager.authenticate(token, now + timedelta(seconds=1))


def test_expired_token_is_not_authenticated():
    manager = SessionManager()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    token = manager.issue("user-A", "tenant-A", now)
    with pytest.raises(InvalidSession):
        manager.authenticate(token, now + timedelta(minutes=31))


def test_session_result_does_not_expose_token():
    manager = SessionManager()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    token = manager.issue("user-A", "tenant-A", now)

    result = manager.authenticate(token, now)
    assert result.subject_id == "user-A"
    assert not hasattr(result, "token")
```

Đây là unit tests cho một **mô hình đơn giản**. Chúng không chứng minh phân quyền ai được gọi `issue/revoke`, không kiểm tra nhiều server, cookie, database, IAM hoặc phòng thủ khi process bị chiếm. Các thuộc tính đó phải được test ở integration/E2E và hạ tầng thực.

### Kiểm thử đồng thời cho quyền và version

Với state bền vững, tạo hai tác vụ cùng đọc version 5 rồi cố chuyển status. **Chỉ một thao tác** được commit theo điều kiện `expectedVersion=5`; thao tác còn lại phải báo conflict hoặc đọc lại trước khi quyết định. Không dựa vào `sleep` tùy ý để tạo race; dùng barrier/hook/transaction synchronization trong môi trường test để tái lập sự kiện.

## 18. Quy trình review thiết kế đóng gói state

Một buổi review kiến trúc có thể làm theo tám bước:

1. **Liệt kê state nhạy cảm:** secret, session, authz cache, role, owner, policy, workflow, job và audit.
2. **Xác định nguồn có thẩm quyền:** state sống ở memory, DB, KMS hay service ngoài; ai được tạo/sửa?
3. **Viết invariant:** điều gì không được phép xảy ra, kể cả khi actor có identity hợp lệ nhưng thiếu quyền.
4. **Vẽ đồ thị đường truy cập:** API, GraphQL, queue/worker, admin, direct storage, backup/cache và failover.
5. **Thiết kế interface:** expose command có ý nghĩa, immutable snapshot cần thiết, không expose raw secret hoặc mutable record.
6. **Giới hạn quyền hạ tầng:** IAM/DB role, UID, volume, network, service identity; không chỉ dựa vào `private`.
7. **Kiểm thử lỗi, race và side effect:** revoke/expiry, concurrent update, stale cache, retry, timeout, serialization, logging.
8. **Ghi quyết định và rủi ro còn lại:** owner, điều kiện nghiệm thu và khi nào phải review lại.

### Mẫu bản ghi quyết định kiến trúc

```yaml
# Tài liệu minh họa, không phải cấu hình sản phẩm.
decision_id: ADR-ENCAPSULATION-002
title: encapsulate-authentication-and-payment-state
status: proposed
sensitive_state:
  - session-status-and-expiry
  - payment-approval-state
  - signing-keys
invariants:
  - revoked-session-cannot-authenticate
  - no-approval-without-verified-authority
  - no-raw-signing-key-exposed
  - no-allow-on-policy-error
interfaces:
  - authenticate-revoke-rotate-session
  - approve-payment-with-expected-version
  - issue-purpose-bound-grant
enforcement:
  - request-identity-verification
  - object-level-authorization
  - database-conditional-update
  - workload-iam-and-kms-policy
verification:
  - session-lifecycle-tests
  - cross-tenant-authorization-tests
  - concurrent-state-transition-tests
  - log-redaction-and-fault-tests
residual_risks:
  - distributed-revocation-latency
  - privileged-runtime-compromise
  - storage-and-policy-consistency
owner: security-platform-team
```

## 19. Bài thực hành: đóng gói session và trạng thái duyệt

**Bối cảnh:** Một hệ thống quản lý thanh toán đa tenant lưu phiên vào Redis và trạng thái lệnh thanh toán trong PostgreSQL. Class `SecurityContext` có field công khai `currentUser`, `tenantId` và `isAdmin`; API trả đối tượng này khi debug. Các controller sửa trực tiếp `payment.status`, còn worker đọc message `{"paymentId": "P1", "approved": true}` rồi dùng một service account có quyền cập nhật mọi tenant. Khi Redis timeout, middleware tiếp tục bằng `lastSession` từ request trước. Một helper `SigningKeyStore.getKey()` trả raw private key cho bất cứ module nào gọi.

### Nhiệm vụ

1. **Lập danh mục state nhạy cảm** và xác định nguồn có thẩm quyền của session, identity, role, status, job scope và key.
2. **Viết ít nhất sáu invariant**, gồm thu hồi session, phân tách tenant, duyệt đúng vai trò, không xuất raw key, không dùng context cũ và không ghi state khi policy lỗi.
3. **Vẽ sơ đồ ranh giới** client → identity → use case → Redis/DB → worker → storage/KMS; xác định mọi đường có thể bypass.
4. **Thiết kế lại interface** cho `SessionManager`, `PaymentApprovalService`, `JobManager` và `PurposeBoundSigner`. Định nghĩa input đáng tin, action, lỗi và hậu điều kiện.
5. **Đề xuất cách bảo vệ tính nguyên tử** khi hai approver cùng thao tác một thanh toán, và cách chống event worker bị replay.
6. **Thiết kế ít nhất tám kiểm thử âm**, gồm user sửa `isAdmin`, token bị thu hồi, request chéo tenant, Redis timeout, hai request cùng version, event giả, log lộ key và signed grant phát trước khi authorize.
7. **Phân tích đánh đổi** giữa một process chung và tách service; nêu giới hạn của `private`, dataclass bất biến và thread lock.
8. **Lập ADR** ghi policy thu hồi, mô hình vòng đời session/key, quyền máy tối thiểu và rủi ro chưa thể loại bỏ.

### Gợi ý giải pháp

- Không trả `SecurityContext` mutable hoặc duy trì `lastSession` toàn cục; chỉ tạo **verified principal** theo request từ nguồn credential hợp lệ.
- Redis/DB quản lý session và version có thẩm quyền; `revoke` là chuyển trạng thái, không sửa trực tiếp từ controller. Khi không thể xác minh session, không dùng context của người trước.
- API chỉ gọi `approvePayment` với actor được xác minh; policy kiểm tra role, tenant, nhiệm vụ; DB thực hiện **conditional update** để ngăn race.
- Worker dùng record job có phạm vi/actor/trạng thái đáng tin; không tin cờ `approved=true` trong message. Service account chỉ có quyền thực sự cần.
- Key manager cho phép **ký đúng mục đích** với giới hạn action/object/expiry; hạn chế raw private key và đường logging.
- Kiểm thử phải quan sát **Redis/DB, queue, artifact, KMS usage và log**, không chỉ status HTTP.

## 20. Checklist đóng gói state nhạy cảm

- [ ] Đã xác định mọi state liên quan tới identity, authorization, secret, workflow, queue, cache và cấu hình nhạy cảm.
- [ ] Tài sản, chủ thể, hành động, ngữ cảnh và invariant bảo mật được mô tả thành điều kiện có thể kiểm thử.
- [ ] Mỗi state có nguồn có thẩm quyền và owner rõ; không tin role/tenant/approved do client tự khai.
- [ ] Không trả mutable reference hoặc entity chứa field nhạy cảm cho caller không cần; read model có field allow-list.
- [ ] Public interface ưu tiên **action/command có guard**, không có setter trạng thái hoặc `readAny` tùy ý.
- [ ] Không dùng `currentUser`, `currentTenant`, `lastAllow`, `lastSession` dạng shared mutable global không có vòng đời bảo vệ.
- [ ] Phân quyền cho từng action/resource/tenant được thực hiện trước khi đổi state hoặc phát dữ liệu.
- [ ] Chỉ `ALLOW` hợp lệ mới tiếp tục; `DENY`, `INDETERMINATE` và lỗi không tạo quyền hay side effect trái phép.
- [ ] Session có expiry, revoke, rotation và chính sách consistency rõ; không để raw token xuất qua list/debug/log.
- [ ] Secret/key được sử dụng qua thao tác có mục đích, bảo vệ bởi IAM/KMS và quy trình rotation/revocation.
- [ ] Signing interface không cấp quyền ký payload tùy ý hoặc phát capability sai scope.
- [ ] Cache authz có key, TTL, invalidation và context đúng với yêu cầu thu hồi quyền.
- [ ] State transition dùng điều kiện hợp lệ, expected version, transaction/CAS hoặc cơ chế nguyên tử tương ứng.
- [ ] Nonce, idempotency và job replay có semantics rõ và được kiểm thử đồng thời.
- [ ] Queue/worker không nâng payload chưa xác minh thành quyền; scope job có nguồn bền vững.
- [ ] Đã kiểm tra backup, log, exception, serialization, trace, debug và audit không làm lộ state nhạy cảm.
- [ ] Không coi `private`, `frozen`, container, thread lock hoặc tên phương thức là ranh giới bảo mật tuyệt đối.
- [ ] IAM/DB role/storage/network giới hạn ảnh hưởng khi một module hoặc worker bị chiếm.
- [ ] Có unit, contract, integration, E2E và fault-injection tests cho quyền âm, lỗi, TOCTOU và side effect.
- [ ] Các rủi ro phân tán, quyền máy, bản sao dữ liệu và đường bypass chưa xác minh có owner, bằng chứng và trigger review lại.

## Kết luận

**Đóng gói state nhạy cảm** là ứng dụng quan trọng của nguyên tắc **encapsulation** trong thiết kế an toàn: state không chỉ được giấu sau một class mà phải được **sở hữu, thay đổi, quan sát và sử dụng theo những hợp đồng bảo vệ invariant**. Các API theo hành động, context đáng tin, quyền máy tối thiểu, xử lý lỗi theo hướng từ chối, cập nhật nguyên tử và vòng đời rõ ràng giúp ngăn việc một controller, worker hay request khác vô tình biến state nội bộ thành đường cấp quyền trái phép. Phối hợp encapsulation với **least privilege, secure defaults, fail secure, complete mediation, isolation và defense in depth** giúp giảm bề mặt tấn công, giới hạn blast radius và cung cấp căn cứ kiểm thử để đánh giá quyết định kiến trúc trước triển khai.
