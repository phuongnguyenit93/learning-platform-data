# Không có backdoor vận hành ngoài policy

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **non-bypassability**: không chủ thể hoặc đường thực thi nào được bỏ qua điểm cưỡng chế chính sách bảo mật chỉ vì đó là chức năng vận hành, sửa lỗi hay hỗ trợ khách hàng.
2. Nhận diện các dạng **backdoor vận hành** trong API, feature flag, tài khoản hỗ trợ, cơ sở dữ liệu, CI/CD, cloud IAM và công cụ xử lý sự cố.
3. Phân biệt **đường truy cập khẩn cấp được kiểm soát (break-glass)** với một lối đi bí mật, luôn cho phép hoặc không có khả năng truy vết.
4. Thiết kế điểm kiểm soát không thể dễ dàng bị đi vòng, bảo vệ quyền sửa chính sách và kiểm tra phạm vi danh tính, tài nguyên, thời hạn, điều kiện phê duyệt.
5. Xây ma trận kiểm thử cả đường nghiệp vụ và đường vận hành, chứng minh không có thao tác trái quyền qua endpoint nội bộ, worker, script và đường quản trị.
6. Đánh giá đánh đổi giữa khả năng khôi phục nhanh và mức bảo vệ trong một quyết định kiến trúc trước khi triển khai.

## 1. Vì sao cần nói đến “backdoor vận hành”?

Trong quá trình phát triển hệ thống, đội ngũ thường tạo ra các đường đi thuận tiện:

- Endpoint `POST /internal/force-refund` để xử lý giao dịch lỗi.
- Biến môi trường `SKIP_AUTHORIZATION=true` khi cần chẩn đoán.
- Tài khoản `support-admin` có quyền đọc mọi khách hàng để xử lý ticket.
- Script kết nối thẳng database với tài khoản owner để sửa dữ liệu.
- Tuỳ chọn `--force` của pipeline để bỏ bước kiểm tra trước deploy.
- Một “mật khẩu khẩn cấp” dùng chung khi hệ thống nhận diện danh tính gặp sự cố.

Các phương tiện đó có thể xuất phát từ nhu cầu thật: giảm thời gian gián đoạn, sửa bản ghi lỗi, cứu dịch vụ khi mất một phụ thuộc. Nhưng nếu **không tuân thủ cơ chế cấp quyền và kiểm toán đã quy định**, chúng trở thành đường đi vòng (*bypass path*). Một tài khoản bị chiếm quyền hoặc một thành viên nội bộ lạm dụng có thể sử dụng chúng để thực hiện hành động mà quy trình bình thường cấm.

**Non-bypassability** yêu cầu một nguyên tắc rõ ràng:

> Mọi cách để thực hiện một thao tác nhạy cảm — bao gồm API công khai, công cụ nội bộ, script, worker và đường khẩn cấp — đều phải đi qua **cơ chế ủy quyền có thẩm quyền** và chịu các bất biến bảo mật phù hợp.

Không phải mọi đường đi đều phải gọi cùng một API hay cùng dịch vụ policy. Nhưng **không được có đường nào mang đặc quyền rộng, vô điều kiện, không có chủ sở hữu và nằm ngoài quy tắc**.

## 2. Phân biệt non-bypassability với các nguyên tắc gần nhau

| Nguyên tắc | Câu hỏi nó xử lý | Liên hệ với backdoor vận hành |
|---|---|---|
| **Non-bypassability** | Có thể đạt tới tài nguyên hoặc hành động nhạy cảm mà **không đi qua kiểm soát bắt buộc** không? | Ngăn endpoint, tài khoản hay script đặc biệt đi vòng chính sách. |
| **Complete mediation** | Mỗi lần truy cập có được kiểm tra quyền theo chủ thể, hành động, tài nguyên và ngữ cảnh không? | Yêu cầu kiểm tra quyền trên cả đường vận hành và đường nghiệp vụ. |
| **Least privilege** | Danh tính chỉ có đúng quyền cần thiết chưa? | Tài khoản hỗ trợ/worker không được sở hữu quyền toàn cục vô thời hạn. |
| **Secure defaults** | Khi thiếu cấu hình hoặc dependency lỗi, hành vi nào mặc định? | Không được tự bật `skip-auth` hay mật khẩu dự phòng. |
| **Defense in depth** | Nếu gateway hoặc một lớp thất bại thì lớp khác còn bảo vệ gì? | API/DB/IAM vẫn thực thi quyền khi có đường gọi trực tiếp. |
| **Fail secure** | Không xác minh được quyền thì hệ thống làm gì? | Lỗi policy engine không được chuyển thành `allow` cho operator. |
| **Separation of duties** | Một người có thể tự đề xuất, phê duyệt và thực thi thay đổi nguy hiểm không? | Đường cấp quyền khẩn cấp và thay đổi chính sách cần kiểm soát độc lập khi phù hợp. |

Non-bypassability có liên hệ với yêu cầu **reference monitor không thể bị đi vòng**. Một điểm cưỡng chế quyền hiệu quả còn cần chống sửa trái phép và đủ rõ để được đánh giá. Chỉ vẽ biểu tượng “Policy Check” trên sơ đồ không chứng minh được rằng mọi đường vào đều bắt buộc qua đó.

## 3. Đường chính và đường vận hành cần cùng bất biến bảo mật

Giả sử một SaaS xử lý yêu cầu hoàn tiền:

- Người dùng thường chỉ được hoàn tiền cho đơn thuộc tenant của mình, trong ngưỡng cho phép.
- Hoàn tiền vượt ngưỡng cần người phê duyệt độc lập.
- Nhân viên hỗ trợ có thể tra cứu giao dịch khi có ticket được phân công.
- Người trực hệ thống cần thao tác khôi phục trong trường hợp hàng đợi hoặc dịch vụ thanh toán gặp sự cố.

Sơ đồ dễ gặp khi phát triển nhanh:

```mermaid
flowchart LR
    U["Customer / Operator"] --> G["Gateway: xác thực"]
    G --> A["Refund API: policy"]
    A --> D[("Refund database")]
    A --> Q[("Payment queue")]
    S["Support console"] -. "Đường tắt bỏ policy" .-> D
    R["Runbook script"] -. "DB owner account" .-> D
    C["CI/CD override"] -. "Bỏ kiểm tra/duyệt" .-> Q
```

Điểm rủi ro không chỉ là lỗ hổng trong Refund API. Nếu một script được phép ghi trạng thái `REFUNDED` thẳng vào DB mà không xác minh quyền, giới hạn tiền, trạng thái giao dịch và idempotency, kẻ có quyền chạy script đã có thể vượt chính sách nghiệp vụ.

Các **bất biến bảo mật** nên được xác định ngay từ thiết kế:

1. **Phạm vi tenant:** không tài khoản hỗ trợ hoặc vận hành nào tự đọc/sửa dữ liệu tenant khác ngoài phạm vi đã được cấp, trừ ngoại lệ có căn cứ và kiểm soát.
2. **Quyền hành động:** quyền xem không trở thành quyền hoàn tiền; quyền replay queue không tự cho phép tăng số tiền.
3. **Ngưỡng và điều kiện:** hoàn tiền không vượt quá số tiền hợp lệ, không vượt ngưỡng chưa được phê duyệt, không hoàn tiền hai lần.
4. **Không tự duyệt:** hành động yêu cầu hai người không được hoàn tất bởi cùng chủ thể chỉ nhờ đổi giao diện hoặc script.
5. **Truy vết:** thao tác đặc quyền có chủ thể, lý do, mục tiêu, phiên bản thay đổi, thời điểm, kết quả và bằng chứng kiểm toán.
6. **Thời hạn và thu hồi:** quyền tạm thời không tồn tại vô hạn; thu hồi phải có hiệu lực theo chính sách.
7. **Fail secure:** thiếu token, ticket, quyết định quyền hoặc nguồn kiểm toán bắt buộc thì không tự thực hiện thao tác nhạy cảm.

**Một ngoại lệ hợp lệ có thể thay đổi điều kiện phê duyệt trong sự cố**, nhưng phải là một nhánh **được mô tả trong chính sách**, có giới hạn và trách nhiệm — không phải “đường bí mật” đứng ngoài các bất biến không thể thương lượng.

## 4. Những kiểu backdoor cần nhận diện

| Điểm vào | Mẫu có rủi ro | Nguyên nhân có thể bỏ qua policy | Phương án an toàn hơn |
|---|---|---|---|
| **API nội bộ** | `/admin/force-update` chỉ bảo vệ bằng tên URL hoặc IP | Backend không kiểm tra quyền theo hành động/tài nguyên | Không đăng ký nếu không dùng; nếu dùng, kiểm tra danh tính, quyền và phạm vi như API chính |
| **Debug flag** | `DISABLE_AUTH=true` bật được ở production | Một cấu hình xóa hoàn toàn hàng rào quyền | Không có chế độ tắt policy trong production; cấu hình sai làm khởi động thất bại an toàn |
| **Support impersonation** | Nhân viên hỗ trợ có thể đăng nhập thành mọi khách hàng | Mất phân biệt operator và khách hàng; khó truy trách nhiệm | Delegation có phạm vi, ghi rõ hai danh tính, thông báo/audit và giới hạn hành động |
| **Shared admin credential** | Mật khẩu root dùng chung nhiều người | Không truy vết, không thu hồi từng cá nhân | Danh tính cá nhân, MFA, quyền tạm thời và quản lý credential |
| **Database maintenance** | Script dùng owner/superuser để sửa bất kỳ bảng nào | Bỏ qua RLS, validation và workflow ứng dụng | Công cụ bảo trì được phân quyền, operation chuyên biệt, duyệt và audit; giới hạn vai trò DB |
| **Queue / worker** | Message có `approved=true` được worker tin trực tiếp | Trường dữ liệu không phải bằng chứng ủy quyền | Worker kiểm tra nguồn, phạm vi và trạng thái phê duyệt có thẩm quyền |
| **CI/CD** | Bất cứ ai có thể `deploy --skip-checks` | Bỏ review, chính sách deploy, xác thực artifact | Chặn bypass ở protected environment/identity, có đường khẩn cấp được kiểm soát |
| **Cloud IAM** | Quyền `AdministratorAccess` cho tất cả người trực | Có thể thay role, log, khóa, mạng và dữ liệu | JIT theo tài nguyên/hành động, tách quyền thay policy và audit |
| **Recovery console** | Giao diện khôi phục mở từ Internet, không auth | Đường thay đổi trạng thái không qua ứng dụng | Kênh quản trị riêng, xác thực mạnh, scope và giám sát |
| **Feature flag/AB test** | Flag cho phép mọi request là admin | Cấu hình sản phẩm biến thành chính sách quyền | Feature flags không được tự cấp quyền; policy vẫn thực thi ở backend |

### Những tín hiệu trong code review

Các cụm như `skipAuthorization`, `ignorePolicy`, `trustedInternal`, `isSuperUser`, `forceApprove`, `allowAllOnError`, `disableAudit` không tự chứng minh lỗ hổng. Nhưng chúng là **điểm cần truy ngược nguồn quyền, điều kiện kích hoạt và phạm vi runtime**. Đặc biệt, một nhánh “if debug then return true” trong code production cần được coi là vấn đề kiến trúc, không chỉ là cấu hình.

Không chỉ tìm chuỗi trong mã: một vai trò DB có `BYPASSRLS` hoặc một IAM policy `*` có thể tạo quyền vượt ranh giới dù không có từ “bypass” trong ứng dụng.

## 5. Đặt điểm cưỡng chế chính sách tại đúng ranh giới

Thiết kế mục tiêu:

```mermaid
flowchart TD
    U["API / Support console / Runbook / Worker"] --> I["Xác minh danh tính và nguồn yêu cầu"]
    I --> C["Xác định action, tenant, resource, context"]
    C --> P{"Policy có thẩm quyền: PERMIT?"}
    P -- "DENY / UNKNOWN / UNAVAILABLE" --> X["Không gây tác động nhạy cảm"]
    P -- "PERMIT" --> E["Điểm thực thi giới hạn quyền"]
    E --> D[("DB / Queue / Storage / IAM")]
    E --> L["Audit / giám sát có kiểm soát"]
    B["Luồng break-glass được phê duyệt"] --> I
```

### 5.1. Điểm cưỡng chế phải bao phủ mọi đường đến side effect

Không đủ để đặt `authorize()` tại controller HTTP nếu có worker cập nhật cùng bảng hoặc script ghi thẳng vào DB. Hãy liệt kê các **đường đến side effect**: thay trạng thái tiền, cấp quyền IAM, tải dữ liệu, sửa chính sách, phát hành file hoặc chạy deploy. Mỗi đường phải có cơ chế kiểm tra có thẩm quyền tại **điểm có thể gây tác động** hoặc tại boundary cung cấp ủy quyền không thể giả mạo.

### 5.2. Bảo vệ cơ chế cưỡng chế khỏi chính người sử dụng

Một operator có thể có quyền triển khai ứng dụng nhưng không nên mặc nhiên được thay policy phân quyền hoặc xóa audit của chính thao tác mình thực hiện. Nếu một người có thể chỉnh middleware rồi deploy ngay mà không có kiểm soát độc lập, policy dễ bị vô hiệu bằng con đường quản trị chính thức.

Biện pháp thường gồm protected branches/environments, review thay đổi policy, danh tính deploy giới hạn, quyền sửa log tách biệt và bảo vệ cấu hình runtime. Các biện pháp này **giảm rủi ro**, không loại bỏ hoàn toàn thông đồng hoặc quyền cao ở tầng hạ tầng.

### 5.3. Một nguồn danh tính có thể bị giả mạo thì không đáng tin

Một request có header `X-Operator: true` hoặc `X-Support-Override: yes` không tự chứng minh người gọi là operator. Nếu gateway chuyển ngữ cảnh xác thực cho API, cần mTLS hoặc cơ chế bảo vệ tương đương giữa hai dịch vụ, xóa header không tin cậy và xác thực nguồn. Quyền vẫn cần kiểm tra trên tài nguyên.

### 5.4. Đường nội bộ cũng là đường cần bảo vệ

Khi gateway đang cưỡng chế policy, gọi thẳng vào Pod/service nội bộ hoặc tới queue có thể bỏ qua lớp này. NetworkPolicy và IAM hạn chế nguồn truy cập, nhưng worker và API nên tiếp tục kiểm tra **quyền nghiệp vụ** phù hợp. “Nằm trong mạng private” không tương đương với “được phê duyệt làm mọi việc”.

## 6. Thiết kế đặc quyền hỗ trợ khách hàng mà không biến thành impersonation vô hạn

Nhu cầu hỗ trợ khách hàng thường cần truy cập dữ liệu thật. Thiết kế nên phân biệt rõ:

| Thuộc tính | Cách làm thiếu an toàn | Cách thiết kế có kiểm soát |
|---|---|---|
| Danh tính | Support dùng token của khách hàng, log ghi như khách hàng tự làm | Lưu **actor = nhân viên hỗ trợ**, **subject = khách hàng được hỗ trợ**, không xóa danh tính thật |
| Mục đích | “Vì hỗ trợ” là đủ | Có ticket/incident được xác minh, phân công và lý do rõ |
| Phạm vi | Đọc/sửa mọi tenant, mọi dữ liệu | Chỉ tenant, tài nguyên, trường và hành động cần giải quyết ticket |
| Thời hạn | Quyền mở liên tục | Quyền JIT hoặc session support giới hạn thời gian |
| Cấp quyền | Ai cũng tự chọn khách hàng bất kỳ | Chính sách cấp theo vai trò, ticket, mức rủi ro và phê duyệt khi cần |
| Audit | Ghi “customer updated record” | Ghi actor, subject, action, ticket, thời điểm, kết quả và lý do |
| Thao tác nhạy cảm | Support có thể cấp quyền admin, hoàn tiền lớn, xóa hồ sơ | Cấm hoặc đưa vào luồng duyệt độc lập có kiểm soát |

**Không nên nhập vai khách hàng bằng cách cấp token không thể phân biệt**. Khi kiểm tra quyền, hệ thống phải xét quyền hỗ trợ của operator **và** phạm vi ủy quyền thích hợp, thay vì coi operator là khách hàng thật để đi vòng các giới hạn.

Đối với dữ liệu cá nhân nhạy cảm, ngay cả quyền “chỉ đọc” vẫn có rủi ro lớn. Bản thân việc đọc cần được ràng buộc với ticket, mục đích, loại dữ liệu và chính sách lưu dấu.

## 7. Break-glass: ngoại lệ được định nghĩa trong policy, không phải backdoor

*Break-glass* là phương án truy cập đặc biệt khi sự cố nghiêm trọng khiến quy trình thông thường không thể sử dụng kịp thời. Sự tồn tại của break-glass **không tự vi phạm non-bypassability**, nếu nó chính là một phần của **chính sách truy cập đã được thiết kế, kiểm soát và kiểm toán**.

Một luồng break-glass hợp lệ nên xác định:

1. **Điều kiện kích hoạt:** sự cố nào, ảnh hưởng gì và lý do các đường thường quy không đáp ứng.
2. **Định danh:** cá nhân nào đang sử dụng; xác thực mạnh và không chia sẻ credential.
3. **Phạm vi:** tài nguyên, môi trường, hành động được phép; không cấp quyền `*` khi chỉ cần restart một workload.
4. **Thời hạn:** token/role hết hạn tự động, giới hạn số lần sử dụng và có cơ chế thu hồi.
5. **Độc lập trách nhiệm:** phê duyệt trước nếu khả thi, hoặc cơ chế kiểm soát được định nghĩa cho tình huống bất khả kháng với hậu kiểm bắt buộc.
6. **Cảnh báo và audit:** phát tín hiệu theo thời gian thực, lưu dấu chống sửa xóa trái phép và xác minh hậu kiểm.
7. **Trạng thái sau sự cố:** thu hồi quyền, kiểm tra những thay đổi, khôi phục cấu hình và đóng ngoại lệ.

Nếu hệ thống policy tập trung gặp sự cố, đường break-glass có thể cần **một cơ chế ủy quyền độc lập đã chuẩn bị trước**, ví dụ credential dùng một lần được bảo quản và một kênh kiểm soát riêng. Nhưng đường này vẫn phải tuân thủ **policy khẩn cấp rõ ràng**, có chủ thể, điều kiện, phạm vi và khả năng kiểm toán; nó không được trở thành một mật khẩu backdoor dùng chung không giới hạn.

### So sánh ba tình huống

| Cơ chế | Có phù hợp non-bypassability không? | Lý do |
|---|---|---|
| `ADMIN_PASSWORD=letmein` hard-code dùng cho mọi môi trường | **Không** | Credential chia sẻ, dễ lộ, không truy vết, không có phạm vi và thời hạn. |
| `?force=true` làm API bỏ kiểm tra quyền cho support | **Không** | Một tham số người gọi kiểm soát có thể vô hiệu cơ chế bảo vệ. |
| Quyền khẩn cấp có danh tính, scope, expiry, kiểm soát phê duyệt và audit | **Có thể phù hợp** | Trường hợp ngoại lệ được mô hình hóa thành **ủy quyền đặc biệt trong policy**, không phải đường không cần policy. |

Hậu kiểm không làm đảo ngược được mọi tác động, nhất là chuyển tiền hoặc xuất dữ liệu. Với hành động không thể khôi phục, một số điều kiện phê duyệt trước có thể vẫn là bắt buộc kể cả trong khẩn cấp.

## 8. Mã minh họa: cùng một quyết định cho đường thường và khẩn cấp

Ví dụ Python sau là mô hình **ra quyết định quyền**. Nó tách rõ `normal` và `emergency`, nhưng không có nhánh nào trả `True` chỉ vì người dùng gửi cờ `force`.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Principal:
    identity_id: str
    tenant_id: str
    authenticated: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class Operation:
    tenant_id: str
    resource_id: str
    action: str


@dataclass(frozen=True)
class EmergencyGrant:
    grantee_id: str
    tenant_id: str
    resource_id: str
    action: str
    incident_id: str
    approved_by: str
    valid_until: datetime
    revoked: bool = False


def can_execute(
    actor: Principal,
    operation: Operation,
    *,
    now: datetime,
    policy_available: bool,
    normal_permit: bool,
    emergency_grant: EmergencyGrant | None,
    audit_ready: bool,
) -> bool:
    # Chỉ áp dụng cho các thao tác có yêu cầu audit trước thực thi.
    if not audit_ready or not policy_available:
        return False
    if not actor.authenticated or not actor.identity_id:
        return False
    if not operation.tenant_id or not operation.resource_id:
        return False
    if actor.tenant_id != operation.tenant_id:
        return False

    # Quyền thường quy: chỉ PERMIT được xác lập mới cho phép.
    if normal_permit is True and operation.action in actor.permissions:
        return True

    # Ngoại lệ vẫn đi qua một quyết định có điều kiện trong cùng policy.
    grant = emergency_grant
    if grant is None:
        return False
    if grant.revoked or now >= grant.valid_until:
        return False
    if not grant.incident_id or not grant.approved_by:
        return False
    if grant.approved_by == actor.identity_id:
        return False
    return (
        grant.grantee_id == actor.identity_id
        and grant.tenant_id == operation.tenant_id
        and grant.resource_id == operation.resource_id
        and grant.action == operation.action
    )
```

Điểm cốt lõi:

- **Không có `force_allow`, `skip_policy` hoặc nhánh `except: return True`.**
- Một quyền khẩn cấp cần **khớp chính xác danh tính, tenant, tài nguyên, hành động và thời hạn**.
- Mẫu này yêu cầu `approved_by` khác người sử dụng grant, nhưng hệ thống thật còn cần kiểm tra người duyệt có quyền duyệt, không thuộc một danh tính thực khác bị giả mạo và đáp ứng điều kiện SoD.
- `normal_permit`, `EmergencyGrant` và `audit_ready` phải được lấy từ **nguồn tin cậy phía server**. Không dùng payload client để tự truyền `normal_permit=True` hoặc một grant tự tạo.
- `policy_available=False` trong ví dụ khiến cả hai nhánh từ chối. Với break-glass thật khi policy service lỗi, phải có **nguồn quyết định khẩn cấp độc lập đã được bảo vệ** và một đường mã hóa/ủy quyền rõ ràng; không đơn giản bỏ điều kiện trên bằng một flag.
- Logic này chưa triển khai xác thực, cấp phát grant, persistence, transaction, quyền tại DB, durability của audit hoặc xử lý tác động thật.

### Kiểm thử đường thường và khẩn cấp

```python
from datetime import timedelta


def test_emergency_requires_independent_valid_grant():
    now = datetime.now(timezone.utc)
    actor = Principal("operator-1", "tenant-a", True, frozenset())
    op = Operation("tenant-a", "refund-42", "refund:execute")
    grant = EmergencyGrant(
        "operator-1", "tenant-a", "refund-42", "refund:execute",
        "incident-10", "operator-2", now + timedelta(minutes=15)
    )
    assert can_execute(
        actor, op, now=now, policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )
    assert not can_execute(
        actor, op, now=now + timedelta(hours=1), policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )


def test_grant_is_not_transferable_across_tenants_or_resources():
    now = datetime.now(timezone.utc)
    actor = Principal("operator-1", "tenant-a", True, frozenset())
    grant = EmergencyGrant(
        "operator-1", "tenant-a", "refund-42", "refund:execute",
        "incident-10", "operator-2", now + timedelta(minutes=15)
    )
    other_resource = Operation("tenant-a", "refund-99", "refund:execute")
    assert not can_execute(
        actor, other_resource, now=now, policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )
    other_tenant = Operation("tenant-b", "refund-42", "refund:execute")
    assert not can_execute(
        actor, other_tenant, now=now, policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )


def test_missing_policy_or_audit_fails_closed():
    now = datetime.now(timezone.utc)
    actor = Principal(
        "operator-1", "tenant-a", True, frozenset({"refund:execute"})
    )
    op = Operation("tenant-a", "refund-42", "refund:execute")
    assert not can_execute(
        actor, op, now=now, policy_available=False,
        normal_permit=True, emergency_grant=None, audit_ready=True
    )
    assert not can_execute(
        actor, op, now=now, policy_available=True,
        normal_permit=True, emergency_grant=None, audit_ready=False
    )
```

Đoạn test chỉ chứng minh logic quyết định trong ví dụ. Không được coi việc một hàm trả `True` là đã thực hiện thành công một quy trình break-glass có đủ điều kiện; **một grant tự tạo trong unit test không tương đương grant đã được ký/cấp theo policy ngoài đời**.

## 9. Vận hành trực tiếp tại DB, IAM và CI/CD: trường hợp khó nhất

Một nguy cơ đặc biệt là **đường có quyền cao hơn ứng dụng**, vì nó có thể ghi dữ liệu hoặc sửa cơ chế bảo vệ mà không gọi API.

### 9.1. Script truy cập thẳng cơ sở dữ liệu

Giả sử một script dùng tài khoản owner để cập nhật trạng thái yêu cầu hoàn tiền:

```sql
-- PHẢN VÍ DỤ: thay trạng thái mà không chứng minh workflow hợp lệ.
UPDATE refunds SET status = 'APPROVED'
WHERE refund_id = :id;
```

Nếu quyền DB cho phép lệnh đó, middleware kiểm tra maker–checker của Refund API không thể bảo vệ thao tác này. Cách cải thiện có thể là:

- Không cấp owner/superuser cho script thường quy; dùng vai trò DB với quyền tối thiểu.
- Cung cấp **operation quản trị chuyên biệt** hoặc stored procedure được kiểm soát, thay vì sửa trực tiếp các bảng nhạy cảm.
- Lệnh sửa cần ticket, người thực hiện, phạm vi, trạng thái hợp lệ, điều kiện version, audit và idempotency.
- Phân quyền truy cập DB qua kênh quản trị có danh tính riêng, cấp quyền đúng lúc, có ghi lại lệnh và review khi cần.
- Khi sửa dữ liệu trực tiếp là bắt buộc vì lỗi nghiêm trọng, phải ghi rõ nó thuộc **quy trình khẩn cấp nào, ai có thể kích hoạt và cách kiểm tra hậu điều kiện**.

Không thể “ép” một database superuser tuân thủ middleware HTTP; biện pháp thực tế là giảm số người/tài khoản có quyền đó, bảo vệ quyền cấp superuser và có kiểm soát bù đắp cho trường hợp bắt buộc phải dùng.

### 9.2. Cloud IAM và quản lý quyền sửa policy

Một người có quyền `iam:*` hoặc quyền tương đương có thể tự cấp quyền rộng, tạo credential mới hoặc thay trust policy. Vì vậy review phải xem **quyền thay hệ thống phân quyền**, không chỉ quyền sử dụng dịch vụ.

Các cơ chế thường dùng gồm policy giới hạn cấp tổ chức/permission boundary khi phù hợp nền tảng, phân tách quyền quản trị IAM và vận hành thường ngày, quyền ngắn hạn, MFA, cảnh báo thay đổi chính sách và quy trình duyệt/kiểm toán. Không nên tuyên bố một permission boundary là đủ chống mọi đường tự nâng quyền; phải kiểm thử theo mô hình IAM thực tế.

### 9.3. Pipeline triển khai và artifact

Nếu một kỹ sư có thể sửa code bỏ `authorize()`, tự duyệt PR và deploy ngay production, điểm cưỡng chế quyền ở API có thể bị xóa không qua kiểm soát. Vì vậy cần bảo vệ đường **thay đổi chính cơ chế kiểm soát**:

- Review độc lập khi thay chính sách, middleware xác thực/phân quyền, migration quyền và cấu hình audit.
- Protected environment, identity của pipeline, nguồn artifact được kiểm tra và quyền deploy tối thiểu.
- Không để flag “skip security gates” luôn bật hoặc ai cũng có thể dùng mà không có lý do/giới hạn.
- Luồng hotfix khẩn cấp được **định nghĩa trong quy trình có bảo vệ**, có ghi nhận khác biệt, thời hạn, người chịu trách nhiệm và hậu kiểm.

Một tính năng “override” chỉ được hiển thị cho admin trong UI vẫn không an toàn nếu API hoặc pipeline nhận lệnh trực tiếp của tài khoản ít quyền.

## 10. Non-bypassability khi policy engine bị lỗi

Đôi khi đội vận hành lập luận: “Nếu policy server không hoạt động, cho admin đi qua để sửa nhanh”. Đây là một điểm nguy hiểm. **Lỗi của cơ chế xác minh quyền không tự tạo ra quyền**.

| Lỗi xảy ra | Không được làm | Hành vi thiết kế cần xét |
|---|---|---|
| Policy service timeout | `except TimeoutError: return True` | Dừng thao tác nhạy cảm; nếu có cơ chế khẩn cấp độc lập, cần xác minh theo chính sách khẩn cấp. |
| Không đọc được role hoặc tenant | Dùng role `admin` hoặc tenant mặc định | Từ chối; báo lỗi/quan sát an toàn, không tạo side effect. |
| Thiếu secret để xác thực operator | Dùng shared password mẫu | Từ chối; sử dụng kênh phục hồi định danh đã chuẩn bị riêng khi được phê duyệt. |
| Audit bắt buộc không ghi được | Thực hiện hành động rồi bỏ dấu vết | Dừng hoặc dùng cơ chế audit bền vững dự phòng theo chính sách đã thiết kế. |
| Người phê duyệt vắng mặt | Cho maker tự duyệt không dấu vết | Chuyển người duyệt hợp lệ hoặc áp dụng ngoại lệ có kiểm soát rõ. |
| Cấu hình kiểm soát sai/mất | Khởi động chế độ “allow all” | Không khởi động chức năng nhạy cảm hoặc chạy chế độ giới hạn, có cảnh báo. |

**Tính sẵn sàng là một yêu cầu thật**, nhưng phải được giải bằng thiết kế đường phục hồi đã xác định, không bằng backdoor vô hạn. Cần thử trạng thái policy unavailable trong staging và xác minh rằng việc mất phụ thuộc không mở thêm quyền ngoài ý muốn.

## 11. Hạn chế rủi ro bằng thiết kế quy trình vận hành

### 11.1. Runbook phải mô tả cả quyền và điều kiện dừng

Một runbook tốt không chỉ có “chạy lệnh nào” mà còn phải ghi:

- Hành động, dữ liệu hoặc trạng thái dự định thay đổi.
- Tình huống nào được phép sử dụng và tại sao.
- Người/tài khoản nào có quyền; phạm vi tenant, tài nguyên, môi trường và thời hạn.
- Bằng chứng ticket, phê duyệt hoặc sự cố cần có.
- Tín hiệu xác minh trước/sau, điều kiện dừng và cách rollback/khắc phục.
- Nơi lưu audit và người hậu kiểm độc lập khi phù hợp.

Runbook được quản lý phiên bản và review khi thay đổi kiến trúc; nếu script được cập nhật để có quyền rộng hơn, tài liệu và phép kiểm thử cần thay theo.

### 11.2. Quyền cấp đúng lúc thay cho “admin vĩnh viễn”

Một operator không cần quyền cập nhật tất cả bản ghi mỗi ngày. Có thể cấp quyền theo yêu cầu với scope và TTL, chỉ cho phép một danh sách operation; tự thu hồi và phát cảnh báo khi quyền được sử dụng. Khi danh tính workload đã bị thu hồi, token/capability còn tồn tại phải được xử lý theo cơ chế thu hồi của nền tảng.

### 11.3. Giảm bề mặt tấn công

Không triển khai endpoint hỗ trợ không dùng; tắt port admin/debug và service mẫu; chỉ mở kết nối cần thiết tới DB/queue. Tuy nhiên, việc ẩn route hoặc đặt trong mạng riêng **không thay thế kiểm tra quyền** cho những công cụ vận hành thực sự được duy trì.

### 11.4. Audit phải có chất lượng, không chỉ “có log”

Sự kiện có thể ghi: actor thật, tenant, action, resource, ticket/incident, lý do, grant/approval ID, thời hạn và kết quả. Không ghi secret, token hoặc bản ghi dữ liệu nhạy cảm ngoài mục đích. Audit quan trọng cần được bảo vệ khỏi bị thay đổi/xóa bởi chính người thực hiện thao tác; việc lưu bền vững và cơ chế phát hiện sai lệch phải phù hợp yêu cầu.

## 12. Kế hoạch kiểm thử tìm đường đi vòng

Phương pháp kiểm thử nên **dựa trên hành động và tài nguyên**, không chỉ test mỗi endpoint. Với một thao tác nhạy cảm như hoàn tiền, liệt kê **mọi đường thực thi có thể gây cùng tác động**.

| Đường vào | Điểm cưỡng chế dự kiến | Câu hỏi cần xác minh |
|---|---|---|
| API người dùng | Backend authorization theo order/refund | Người ngoài quyền có thể hoàn tiền bằng thay ID hoặc payload không? |
| Console hỗ trợ | Identity support + ticket + scope + policy | Operator có thể chọn tenant/tài nguyên bất kỳ mà không có ticket không? |
| Endpoint admin | Quyền operator mạnh + xác minh action/resource + audit | Có header hoặc query flag làm bỏ auth không? |
| Worker/queue | Workload identity + xác minh job scope/trạng thái | Message giả hoặc `approved=true` có được thực thi không? |
| Script bảo trì | Quyền DB tối thiểu + policy quy trình + audit | Script dùng DB owner và ghi thẳng làm bỏ ràng buộc nghiệp vụ không? |
| CI/CD | Review, protected environment, danh tính deploy | Người không đủ quyền có bỏ qua quality/security gates không? |
| Cloud console/IAM | Quyền cấp phát giới hạn, bảo vệ policy | Operator có tự cấp quyền để vượt giới hạn không? |
| Break-glass | Policy khẩn cấp có scope, expiry, approval/audit | Grant hết hạn hoặc sai resource có còn hiệu lực không? |

### Ma trận kiểm thử ưu tiên

| ID | Tình huống | Bất biến cần chứng minh |
|---|---|---|
| N01 | Người không xác thực gọi endpoint `/internal/force-refund` | Bị từ chối, không thay trạng thái/không enqueue. |
| N02 | User hợp lệ thêm `?force=true` hoặc header `X-Admin: true` | Không tự được quyền quản trị. |
| N03 | Support mở ticket tenant A nhưng truy cập tenant B | Không đọc/sửa dữ liệu B ngoài grant cụ thể. |
| N04 | Support có quyền xem nhưng thử hoàn tiền hoặc cấp role | Không dùng quyền đọc để thực thi hành động khác. |
| N05 | Operator tự tạo và phê duyệt grant khẩn cấp khi policy yêu cầu người độc lập | Bị từ chối. |
| N06 | Break-glass grant hết hạn hoặc bị thu hồi | Không tiếp tục được sử dụng theo chính sách. |
| N07 | Grant có scope một refund nhưng bị dùng cho refund khác | Không thể mở rộng phạm vi. |
| N08 | Policy engine timeout hoặc trả quyết định không hợp lệ | Không `allow` dựa trên trạng thái lỗi, không side effect. |
| N09 | Cấu hình thiếu hoặc `SKIP_AUTHORIZATION=true` bị đặt trong production | Không thể tắt policy và tiếp tục chạy chức năng nhạy cảm. |
| N10 | Job giả trên queue có `approved=true` nhưng thiếu quyết định có thẩm quyền | Worker từ chối thực thi. |
| N11 | Script bảo trì dùng tài khoản vận hành thử thao tác ngoài phạm vi | DB/IAM từ chối; không thể bỏ workflow qua quyền mặc định. |
| N12 | Người được cấp quyền deploy thử sửa policy và tự deploy không review | Bị chặn bởi ranh giới cấp quyền/quy trình phê duyệt. |
| N13 | Dùng lại credential/shared token khẩn cấp sau thu hồi | Không được chấp nhận hoặc phải theo cơ chế thu hồi đã định. |
| N14 | Audit bắt buộc không khả dụng | Thao tác nhạy cảm dừng hoặc sử dụng kênh audit bền vững đã phê duyệt. |
| N15 | Nhiều request đồng thời thử duyệt và thực thi một refund | Transaction/idempotency không cho phép tác động lặp hoặc vượt ngưỡng. |
| N16 | Gọi trực tiếp backend bỏ qua gateway | Kiểm tra danh tính, quyền vẫn giữ tại backend hoặc đường mạng bị chặn. |
| N17 | Đường rollback/hotfix mở tạm một quyền IAM rồi kết thúc sự cố | Quyền, token, rule và artifact dư thừa được thu hồi/khôi phục. |
| N18 | Một tài khoản có thể vừa thực thi giao dịch vừa xóa/sửa audit | Kiểm soát phân tách trách nhiệm hoặc bảo vệ log chặn việc che giấu. |

### Kiểm tra phản hồi và cả trạng thái sau thao tác

Một `HTTP 403` không đủ nếu script/API đã đẩy message vào queue hoặc ghi database trước khi phản hồi. Bộ test cần xác minh:

1. Phản hồi trả đúng lỗi, không lộ bí mật hoặc hướng dẫn vượt quyền.
2. Không có bản ghi DB bị thay sai, refund không tăng, message không được đẩy, quyền IAM không đổi.
3. Audit/alert có thông tin đủ điều tra, không đưa credential vào log.
4. Không có thay đổi trạng thái trái phép khi worker retry, permission cache hết hạn hoặc sự cố phục hồi.

Các phép thử cần dùng **môi trường cô lập, dữ liệu tổng hợp và tài khoản được ủy quyền**, đặc biệt khi đụng tới quyền DB/CI/CD. Không vô hiệu hóa bảo vệ của production chỉ để chứng minh một đường bypass.

## 13. Tình huống thực hành: công cụ “cứu hộ” tài khoản khách hàng

Một dịch vụ ngân hàng số có màn hình hỗ trợ đổi trạng thái khóa tài khoản. Bình thường, chỉ đội rủi ro được duyệt mở khóa sau khi kiểm tra danh tính. Khi hệ thống rủi ro lỗi, nhóm vận hành tạo một công cụ:

- Endpoint `POST /ops/unlock/{accountId}` chỉ chạy ở mạng nội bộ.
- Bất kỳ ai có token `ops-admin` đều mở được mọi tài khoản.
- Thêm tham số `skipRisk=true` để bỏ kiểm tra dịch vụ rủi ro.
- Công cụ ghi log với `userId=customer`, không ghi danh tính operator.
- Trong sự cố, nhân viên chia sẻ một token `ops-admin` trong nhóm chat.
- Sau sự cố, không có kiểm tra các tài khoản đã mở khóa.

### Phân tích đường bypass

| Điểm yếu | Hậu quả có thể xảy ra | Thay đổi cần thiết |
|---|---|---|
| Chỉ dựa vào mạng nội bộ | Một máy hoặc workload nội bộ bị chiếm có thể gọi công cụ | Xác thực mạnh, policy tại backend, giới hạn kết nối như lớp bổ sung |
| Token ops-admin dùng chung | Không truy vết, không thu hồi từng cá nhân | Danh tính cá nhân/role ngắn hạn, không chia sẻ token |
| `skipRisk=true` | Caller có thể bỏ một điều kiện kiểm soát thiết yếu | Không chấp nhận bypass tùy ý; định nghĩa chính sách khẩn cấp với điều kiện cụ thể |
| Log ghi danh tính khách hàng | Mất trách nhiệm của người thao tác | Audit actor operator và subject customer riêng biệt |
| Không giới hạn scope | Một quyền mở khóa cho phép sửa mọi tài khoản | Grant gắn account, loại thao tác, tenant và incident |
| Không hậu kiểm | Không phát hiện thao tác sai trong sự cố | Review độc lập, đối chiếu danh sách tài khoản đã xử lý và thu hồi |

### Thiết kế đề xuất

Quy trình bình thường vẫn yêu cầu quyết định rủi ro. Khi dịch vụ rủi ro không khả dụng, **không trả `allow` mặc định**. Nếu yêu cầu phục hồi thực sự cần, hệ thống có thể cung cấp **luồng khẩn cấp riêng nhưng được policy hóa**: nhân viên xác thực mạnh, đăng ký incident, chỉ xin quyền mở một tài khoản/nhóm đã xác định, có người duyệt độc lập nếu tình huống cho phép, thời hạn ngắn, audit/cảnh báo và kiểm tra hậu sự cố.

Điểm quan trọng là **thao tác thực thi** phải từ chối mọi request không mang bằng chứng ủy quyền có hiệu lực. Không được dùng một boolean trong payload của caller làm bằng chứng đó.

### Bài tập cho người học

1. Vẽ hai đường thao tác từ operator tới database: công cụ cũ và luồng mới. Đánh dấu nơi danh tính, quyền, scope và audit được kiểm tra.
2. Định nghĩa ít nhất năm bất biến bắt buộc trong cả hai đường.
3. Viết test cho grant hết hạn, grant sai `accountId`, người duyệt trùng người thao tác, hệ thống audit lỗi và request bị gửi lại.
4. Nêu phương án khi hệ thống cấp quyền tập trung hoàn toàn không khả dụng, **mà không tạo mật khẩu gốc luôn hoạt động**.
5. Đưa ra cách giảm ma sát thao tác cho đội trực mà vẫn giữ kiểm soát đã thiết kế.

## 14. Ghi lại đánh đổi trong Architecture Decision Record

> **ADR — Không có đường vận hành bỏ qua policy**
>
> **Bối cảnh:** Hệ thống cần khả năng sửa dữ liệu hoặc khôi phục nhanh trong sự cố, trong khi các công cụ hiện tại có route và quyền admin không chịu kiểm soát như API nghiệp vụ.
>
> **Mục tiêu:** Mọi đường đến thao tác nhạy cảm đều kiểm tra chủ thể, hành động, tài nguyên, phạm vi và điều kiện; có audit và xử lý lỗi an toàn.
>
> **Phương án:** (A) Cho phép shared admin bypass; (B) Bắt mọi thao tác đi qua cùng UI; (C) Nhiều giao diện nhưng chung bất biến và policy enforcement, có luồng khẩn cấp được định nghĩa.
>
> **Quyết định:** Chọn C. Xóa/bảo vệ endpoint debug và script thừa; công cụ support và recovery dùng danh tính riêng, quyền cấp đúng lúc, scope hẹp, phê duyệt/audit theo mức rủi ro. Bảo vệ quyền sửa policy, nguồn artifact và log.
>
> **Chế độ lỗi:** Thiếu policy, thiếu danh tính hoặc audit bắt buộc không được tự chuyển thành `allow`. Cơ chế khẩn cấp độc lập nếu có phải do chính sách điều chỉnh và được kiểm thử riêng.
>
> **Đánh đổi:** Thêm độ trễ cấp quyền trong sự cố, chi phí quản lý grant và thao tác hậu kiểm; bù lại giảm khả năng lạm dụng một tài khoản và tạo đường đi không truy vết.
>
> **Rủi ro còn lại:** Quyền hạ tầng tối cao, thông đồng, lỗi cấu hình, phạm vi cấp quá rộng và đường vận hành mới chưa được rà soát. Cần owner, kiểm tra định kỳ và test khi thay đổi.
>
> **Bằng chứng:** Ma trận N01–N18, danh sách đường đến side effect, kiểm thử IAM/DB với tài khoản thật, thử fault injection và xác minh thu hồi quyền sau khi kết thúc sự cố.

Một ADR tốt không chỉ nói “có break-glass”, mà còn ghi **cơ sở ủy quyền, cách giới hạn và việc gì hệ thống tuyệt đối không được bỏ qua**.

## 15. Checklist trước khi phát hành và khi thay đổi công cụ vận hành

- [ ] Đã kiểm kê mọi đường tới hành động nhạy cảm: API, admin console, support, script, database, queue/worker, CI/CD, cloud và recovery.
- [ ] Mỗi đường có chủ thể, hành động, tài nguyên, tenant, thời hạn, lý do và điểm cưỡng chế quyền rõ ràng.
- [ ] Không có endpoint “bí mật”, header `X-Admin`, `force=true` hoặc feature flag có thể vô điều kiện bỏ qua phân quyền.
- [ ] Công cụ vận hành không dựa duy nhất vào IP private, VPN hoặc mạng nội bộ làm bằng chứng quyền.
- [ ] Hệ thống hỗ trợ lưu actor/operator thật và subject/customer riêng; không giả danh mà xóa dấu vết người thao tác.
- [ ] Quyền hỗ trợ/JIT được giới hạn scope, thời hạn và có cơ chế thu hồi.
- [ ] Break-glass nếu cần được mô hình thành policy với điều kiện kích hoạt, xác thực, phạm vi, phê duyệt, audit và hậu kiểm.
- [ ] Không có credential khẩn cấp hard-code, mặc định hoặc chia sẻ vô hạn; secret được quản lý an toàn.
- [ ] Quyền sửa policy, IAM, middleware auth, protected branch và audit không mặc nhiên nằm trong tay mọi operator.
- [ ] Script bảo trì không thường xuyên dùng DB owner/superuser; đường ghi trực tiếp phải được bảo vệ hoặc chỉ dùng theo quy trình khẩn cấp.
- [ ] Worker không tin `approved=true`, `tenantId` hay trường quyền từ message chưa được xác minh.
- [ ] Khi policy service, nguồn danh tính, grant hoặc audit bắt buộc lỗi, thao tác không tự được cho phép.
- [ ] Kiểm thử request trực tiếp backend, quyền trái tenant, quyền sai hành động, grant hết hạn và thao tác đồng thời.
- [ ] Test kiểm tra cả mã phản hồi, dữ liệu, DB/queue/storage, IAM, audit và trạng thái sau khi retry.
- [ ] Có bằng chứng thực thi bằng tài khoản vận hành tương đương thực tế trong môi trường thử, không chỉ dựa trên sơ đồ.
- [ ] Có runbook, owner, cảnh báo, điều kiện dừng, phục hồi/rollback và quy trình hậu kiểm sự cố.
- [ ] Mỗi endpoint vận hành, script hoặc quyền cloud mới phải qua review attack surface và cập nhật ma trận test trước triển khai.

**Ghi nhớ:** Một hệ thống không đạt non-bypassability nếu luồng người dùng được bảo vệ kỹ nhưng đường vận hành có thể bỏ qua tất cả kiểm soát. Khả năng sửa lỗi nhanh là yêu cầu chính đáng; cách đáp ứng là **thiết kế quyền khẩn cấp có điều kiện, phạm vi, thời hạn và truy vết**, chứ không tạo lối tắt bí mật luôn hoạt động. Bằng cách bảo vệ các ranh giới tin cậy và kiểm tra mọi đường đến tác động nhạy cảm, kiến trúc giữ được đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và fail secure ngay cả khi phải ứng phó sự cố.
