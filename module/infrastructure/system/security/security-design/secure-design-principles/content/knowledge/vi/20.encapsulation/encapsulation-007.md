# Ngăn sửa object sau khi đã authorize

## 1. Vì sao object đã được authorize vẫn có thể trở nên nguy hiểm?

**Encapsulation (đóng gói)** trong thiết kế an toàn không chỉ là đặt thuộc tính ở chế độ private hoặc cung cấp getter/setter. Một mục tiêu quan trọng hơn là **ngăn trạng thái đã được kiểm tra quyền bị thay đổi theo cách làm cho quyết định authorization không còn đúng trước khi hành động xảy ra**.

Hãy xét yêu cầu hoàn tiền. API nhận một object gồm **tenant_id, order_id, amount, bank_account, approval_id**. Service kiểm tra người dùng được hoàn tiền cho đơn thuộc tenant A, với số tiền 100.000 đồng. Sau bước kiểm tra nhưng trước khi gọi Payment Adapter, một middleware, callback, job hoặc đoạn code khác sửa **amount** thành 10.000.000 đồng hoặc thay **order_id** bằng đơn của tenant B. Nếu executor thực hiện object hiện tại thay vì **đúng giá trị đã được kiểm tra**, thao tác thực tế đã vượt thẩm quyền ban đầu.

Một dạng phổ biến:

~~~text
T0  Nhận request/order object.
T1  Policy đánh giá: Permit với trạng thái S1.
T2  Object bị sửa thành S2 (do code, race, alias, DB hoặc queue).
T3  Executor tạo side effect dựa trên S2.

Sai lầm: coi Permit(S1) là Permit(S2).
~~~

Đây là một biểu hiện của **time-of-check to time-of-use (TOCTOU)** và lỗi ranh giới trạng thái. Tuy nhiên, không phải mọi TOCTOU đều do object in-memory: database row, policy, vai trò người dùng, job payload hoặc trạng thái bên thứ ba cũng có thể thay đổi sau lúc check.

Bài **“Ngăn sửa object sau khi đã authorize”** thuộc chương **Encapsulation**, trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Bài vận dụng các mục tiêu của module: **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi bảo vệ hệ thống**, đồng thời thực hành **xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai**.

Sau khi học, bạn có thể:

1. Nhận diện **trạng thái nào làm thay đổi ý nghĩa của một quyết định authorization**.
2. Phân biệt **object bất biến trong bộ nhớ, defensive copy, transaction, version check và ràng buộc thẩm quyền**; biết giới hạn của từng cơ chế.
3. Thiết kế interface **authorize-and-execute** hoặc **approved command** giữ nguyên resource, tenant, action, amount, payload và điều kiện nghiệp vụ đã kiểm tra.
4. Ngăn lỗi **aliasing, mass assignment, mutable DTO, ORM auto-flush, stale snapshot, queue replay, approval swapping** và các thay đổi đồng thời.
5. Sử dụng giao dịch, khóa hoặc optimistic concurrency ở dữ liệu bền vững; xử lý đúng khi phải gọi service bên ngoài.
6. Lập kịch bản kiểm thử **Permit, Deny, race, TOCTOU, lỗi phụ thuộc và side effect thực tế**, cùng một ADR có tradeoff rõ ràng.

## 2. Ý nghĩa chính xác của “sau khi authorize”

Authorization thường là một phép quyết định với nhiều đầu vào, không phải một nhãn vĩnh viễn gắn lên object:

~~~text
Decision = Policy(
    verified_subject,
    action,
    resource_identity,
    trusted_resource_attributes,
    requested_change,
    context,
    policy_version / time
)
~~~

Nếu **một thuộc tính có ảnh hưởng đến kết quả** thay đổi, quyết định cũ có thể không còn áp dụng. Ví dụ:

| Thuộc tính được kiểm tra | Thay đổi sau Permit | Hậu quả có thể xảy ra |
| --- | --- | --- |
| **order_id** | Trỏ sang đơn khác | Hoàn tiền hoặc xuất dữ liệu sai object |
| **tenant_id/owner** | Tenant A → B | Bypass phân vùng tenant, IDOR/BOLA |
| **amount/currency** | 100.000 → 10.000.000 VND | Vượt hạn mức và điều kiện duyệt |
| **destination** | Kho riêng → URL ngoài | Lộ dữ liệu qua export hoặc webhook |
| **approved_fields** | Summary → full PII | Trả field nằm ngoài scope |
| **state/version** | Chưa hoàn → đã hoàn | Side effect lặp, trạng thái nghiệp vụ sai |
| **approval_ref** | Tham chiếu approval của action khác | Dùng quyết định được duyệt sai payload |
| **policy/role** | Quyền đã bị thu hồi | Dùng Permit không còn hiệu lực |
| **credential/key reference** | Key đúng zone → key khác | Sử dụng key/credential ngoài phạm vi |

Trong khi đó, một thuộc tính **không tham gia quyết định hay thực thi** (ví dụ một trường chú thích nội bộ không dùng cho điều kiện quyền, routing hoặc side effect) có thể thay đổi mà không làm mất hiệu lực authorization. Do vậy mục tiêu không phải “khóa cứng mọi byte của mọi object”, mà là **khóa hoặc kiểm tra lại những thuộc tính có tính bảo mật và tính nghiệp vụ liên quan**.

### Ba phạm vi trạng thái phải xem xét

1. **In-memory object:** dict, map, DTO, entity, mutable collection, reference/alias giữa các hàm và thread.
2. **Persistent resource:** row database, object storage metadata, policy/assignment record hoặc tài sản đã thay chủ sở hữu.
3. **Distributed workflow:** message queue, approval store, token/capability, job chạy trễ, external provider state.

Một giải pháp **immutable class** chỉ xử lý một phần của phạm vi thứ nhất. Nó không tự chặn việc một transaction khác sửa row trong DB hoặc quyền bị thu hồi ở hệ thống policy.

## 3. Threat model và ranh giới tin cậy của đối tượng

Xét hệ thống SaaS quản lý đơn hàng cho tenant A/B. Người dùng support có thể yêu cầu hoàn tiền trong hạn mức; một người khác phê duyệt giao dịch lớn; worker cuối cùng gọi Payment Provider bằng credential của tổ chức.

~~~mermaid
flowchart LR
    U[Support user tenant A] -->|B1: untrusted request| API[Orders API / PEP]
    API -->|B2: load trusted state| DB[(Orders DB)]
    API -->|B3: authz context| PDP[Policy Decision Service]
    PDP -->|Permit/obligations| API
    API -->|B4: approved command| STORE[(Command store / outbox)]
    STORE -->|B5: job + provenance| WORK[Refund Worker / PEP]
    WORK -->|B6: trusted command + current state| DB
    WORK -->|B7: bounded request| PAY[Payment Adapter]
    PAY -->|B8: scoped credential| PSP[Payment Provider]
    OPS[Operator / Policy Admin] -->|B9: change policy/approval| PDP
~~~

**Boundary B1–B9 là ví dụ phân tích**, không phải bằng chứng rằng các control đã triển khai:

- **B1:** người dùng kiểm soát payload; hệ thống không được tin order ID, amount, tenant hoặc is_approved chỉ vì chúng có trong request.
- **B2:** đối tượng DB có trạng thái/owner hiện hành; cần query theo scope và quyền DB thích hợp.
- **B3:** policy dùng principal/action/resource/context thực tế; tránh Permit dựa trên dữ liệu chưa đáng tin.
- **B4:** dữ liệu rời phạm vi request và trở thành command; việc **tạo command phải ràng buộc chính xác payload đã được chấp thuận**.
- **B5:** job có thể chờ, bị sửa, replay hoặc chạy khi quyền/policy đổi; worker không chỉ tin approved=true.
- **B6:** resource/version có thể khác trước; cần cơ chế transaction/version/authority phù hợp trước side effect.
- **B7–B8:** Payment Adapter có đặc quyền mạnh hơn caller, phải chống **confused deputy**, xác minh transaction và idempotency.
- **B9:** operator có thể thay policy/approval; đây là quyền control plane cần SoD và audit.

### Các attacker và lỗi cần giả định

| Nguồn gây thay đổi | Có thể kiểm soát điều gì | Hậu quả khi object sau Permit bị sửa |
| --- | --- | --- |
| User/tenant độc hại | Request fields, resource IDs, thứ tự gọi API | Đổi đối tượng, amount, destination sau một lần kiểm tra |
| Code nghiệp vụ lỗi | Mutable DTO/entity, ref, setter, callback | Vô ý thay field đã được authorize |
| Một thread/request khác | Shared object/cache/DB row | Race khiến check và use thấy hai trạng thái |
| Producer queue không đủ quyền | Message, approved flag hoặc object reference | Worker chạy job ngoài scope |
| Operator/CI bị lạm dụng | Policy/approval/config/credential | Thay điều kiện hoặc đường thực thi sau khi duyệt |
| Service credential bị lộ | Gọi trực tiếp executor/DB/provider | Bỏ qua lớp check ở controller |
| Dependency lỗi | PDP, DB, KMS, network, external provider | Fallback tăng quyền hoặc hành động lặp ngoài dự kiến |

**Giới hạn quan trọng:** encapsulation bằng private field hay readonly type giúp ngăn **lỗi lập trình** và định hình API, nhưng không phải sandbox chống code độc hại chạy **cùng process với cùng quyền OS/IAM**. Threat model mạnh hơn cần **process/service isolation, DB policy, KMS/IAM, transaction và kiểm tra ở executor**.

## 4. Các bất biến an toàn trước khi chọn kỹ thuật

Viết bất biến dưới dạng hành vi có thể kiểm chứng:

| Mã | Bất biến cần giữ | Tầng xác minh phù hợp |
| --- | --- | --- |
| E01 | Side effect dùng **đúng subject/action/resource/tenant** đã được cấp quyền | PEP, transaction, DB grants |
| E02 | Amount, currency, destination và field projection **khớp phạm vi approval** | Immutable command, approval binding |
| E03 | Caller không thể sửa **những field tạo thẩm quyền** bằng setter, DTO hoặc API công khai | Field allowlist, encapsulation, policy |
| E04 | Không ai thay payload giữa check và execute mà không bị phát hiện/tái đánh giá | Deep copy, version/digest, transaction |
| E05 | Executor kiểm tra resource/version/state phù hợp tại thời điểm thực thi | Row lock hoặc conditional update, runtime PEP |
| E06 | Thiếu policy, identity, authority hoặc state nhất quán thì **không có tác động nhạy cảm** | Fail secure |
| E07 | Queue replay, request trùng hoặc timeout không gây side effect lặp ngoài hợp đồng | Idempotency, state machine, reconciliation |
| E08 | Không có direct/legacy/admin/worker path dùng credential mạnh để bypass guard | Non-bypassability, IAM, audit |
| E09 | Dữ liệu xuất/cấp quyền lại không vượt tenant, purpose và trường được phép | DB/storage/field-level policy |
| E10 | Những ngoại lệ hợp lệ (override, break-glass) có authority/TTL/audit riêng | Control plane, SoD, release review |

**Đã có Permit không phải một thuộc tính của object vĩnh viễn.** Nó là sự kiện quyết định về một tập điều kiện. Nếu một điều kiện không còn được bảo đảm, cần **kiểm tra lại, từ chối hoặc dùng một ủy quyền giao dịch có scope/hạn còn hiệu lực**.

## 5. Aliasing: nhiều biến cùng trỏ tới một object

Lỗi phổ biến là kiểm tra object rồi chuyển **cùng reference mutable** sang một thành phần khác. Bên khác thay reference ấy và executor vô tình dùng trạng thái mới.

~~~python
# SAI: policy kiểm tra object mutable nhưng executor dùng cùng reference.
refund = {
    "tenant_id": "tenant-a",
    "order_id": "order-101",
    "amount": 100_000,
    "currency": "VND",
}

assert policy.permit(actor, "refund.request", refund)

payload_for_worker = refund              # Không phải bản sao!
payload_for_worker["amount"] = 10_000_000

payment_adapter.execute(payload_for_worker)  # Đã khác payload được check.
~~~

Điều này có thể xảy ra mà không có attacker chủ động: một hàm chuẩn hóa dữ liệu làm tròn amount, một callback đổi destination hoặc một lớp ORM lazy-load rồi ghi đè trường. Đặc biệt nguy hiểm nếu trường **có ảnh hưởng đến authorization** lại được sửa trong bước mapping/serialization.

### Shallow copy vẫn giữ nested references

~~~python
request = {
    "order_id": "order-101",
    "details": {
        "tenant_id": "tenant-a",
        "amount": 100_000,
    },
}

snapshot = request.copy()            # Shallow copy.
request["details"]["amount"] = 10_000_000

assert snapshot["details"]["amount"] == 10_000_000
~~~

**Bản sao nông** chỉ thay container ngoài; danh sách/dict con, object chứa credential handle hoặc các object có mutable reference vẫn có thể chia sẻ. Do đó cần quyết định rõ **object ownership**: ai có quyền tạo, ai có quyền sửa, ai chỉ đọc, có cho truyền reference hay chỉ truyền giá trị?

### Ba kỹ thuật trong phạm vi bộ nhớ

| Kỹ thuật | Giúp giải quyết | Giới hạn |
| --- | --- | --- |
| **Defensive copy** có chiều sâu phù hợp | Caller và callee không vô ý chia sẻ mutable nested state | Phải kiểm soát object không copy an toàn; không bảo vệ DB hoặc external state |
| **Immutable value object** | Không có setter làm thay đổi trực tiếp command đã duyệt | Code có thể tạo object khác; không chứng minh thẩm quyền hoặc khóa chính sách |
| **Ownership/borrow discipline** | Chỉ một thành phần được sửa tại một thời điểm theo quy ước/ngôn ngữ | Cần runtime/test; không bảo đảm chống malicious code dùng cùng quyền |

Không nên dùng **serialize/deserialize tùy ý** như cách deep-copy dữ liệu không tin cậy nếu parser có hành vi nguy hiểm hoặc lớp object phức tạp. Nên **chọn một bộ field rõ ràng, chuẩn hóa kiểu, kiểm tra giới hạn**, rồi xây **value object mới**.

## 6. Xây immutable command từ dữ liệu đã kiểm tra

Một phương án dễ review là phân biệt:

1. **Untrusted Request DTO:** dữ liệu do client tạo, có thể thiếu/sai/đổi.
2. **Validated Intent:** các giá trị đã chuẩn hóa kiểu và tính hợp lệ đầu vào.
3. **Authorized Command:** tập **field cố định, gắn với resource/tenant/version và authority hợp lệ** được tạo bởi thành phần đáng tin.
4. **Execution Result:** kết quả thật của DB/provider, có ID/phiên bản/nguồn phù hợp.

Không nên để **ApprovedCommand** là tên mới đặt cho **request object cũ**. Cần tạo object mới bằng whitelist field, chỉ từ dữ liệu đã chuẩn hóa và từ **trusted resource state**, bảo đảm executor không sử dụng một field mà PEP chưa xem xét khi quyết định.

### Ví dụ Python: phân biệt DTO và command

~~~python
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class RefundCommand:
    order_id: str
    tenant_id: str
    payment_ref: str
    amount: Decimal
    currency: str
    order_version: int
    authorization_ref: str
    idempotency_key: str


def build_command(verified_actor, untrusted_request, trusted_order):
    # Ví dụ minh họa, chưa thay thế policy và transaction thực tế.
    amount = normalize_money(untrusted_request.amount)
    if amount is None or amount <= 0:
        return None

    # Không sao chép tenant/payment_ref trực tiếp từ request client.
    if not resource_matches_actor_scope(verified_actor, trusted_order):
        return None

    authority = authorize_refund(
        actor=verified_actor,
        order=trusted_order,
        amount=amount,
        action="orders.refund",
    )
    if authority is None:
        return None

    # Command chỉ chứa trường được thiết kế chấp nhận,
    # không mang mutable request hay nested dict của caller.
    return RefundCommand(
        order_id=trusted_order.id,
        tenant_id=trusted_order.tenant_id,
        payment_ref=trusted_order.payment_ref,
        amount=amount,
        currency=trusted_order.currency,
        order_version=trusted_order.version,
        authorization_ref=authority.reference,
        idempotency_key=trusted_idempotency_key(
            verified_actor, trusted_order.id, amount
        ),
    )
~~~

**Cảnh báo:** class frozen là công cụ **tránh thay đổi vô ý trong process** chứ không phải bằng chứng không thể giả mạo. Một module khác vẫn có thể tạo **RefundCommand** bằng giá trị tùy ý, deserialize một object giả hoặc gọi Payment Adapter trực tiếp. Bảo mật thật cần:

- Kiểm chứng command được tạo từ **authority store** hoặc một **chứng cứ có integrity/scope** do thành phần tin cậy phát.
- Executor xác minh authorization_ref, order/tenant/payment_ref, amount, expiry và trạng thái hiện tại; không dựa vào class name.
- DB/provider credentials chỉ cho phép thao tác đúng mục đích; không có đường bypass đến tài sản.

### Immutable không đồng nghĩa luôn mới

**RefundCommand** không đổi trong bộ nhớ, nhưng **đơn hàng ngoài DB có thể đổi**, policy có thể được cập nhật, approval có thể bị thu hồi. Vì vậy command bất biến phải kèm **version/điều kiện hiệu lực**, hoặc được tái đánh giá ở thời điểm thực thi theo workflow đã định.

## 7. Encapsulation đúng: không tách quyền khỏi hành động một cách nguy hiểm

API có kiểu:

~~~python
if order.can_refund(user):
    order.amount = new_amount
    order.tenant_id = requested_tenant
    payment_service.refund(order)
~~~

đặt **kiểm tra** và **thay đổi** ở hai thời điểm, cho nhiều caller can thiệp vào các field quyết định. Tốt hơn là cung cấp **hành động nghiệp vụ nguyên khối về mặt hợp đồng**:

~~~text
request_refund(
    authenticated_actor,
    trusted_order_ref,
    requested_amount
) -> AcceptedRefundCommand | Denied | Unavailable

execute_refund(
    trusted_transaction_command,
    verified_executor_identity
) -> Completed | NoOp | Rejected | NeedsReconciliation
~~~

Ở lớp domain/service, không có setter public **setTenantId**, **setApproved**, **setPaymentReference** hoặc **setRefundAmountAfterApproval** cho tác vụ đã duyệt. Mọi thay đổi có ý nghĩa quyền phải đi qua một **transition** được định nghĩa và kiểm tra lại.

### State machine của object đã duyệt

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: validate intent
    Submitted --> Rejected: no Permit
    Submitted --> Approved: scoped decision / approval bound to payload
    Approved --> Invalidated: resource or authority changed
    Approved --> Executing: atomic execution guard passes
    Approved --> Expired: approval deadline passed
    Executing --> Completed: provider / DB outcome confirmed
    Executing --> NeedsReconciliation: uncertain external outcome
    NeedsReconciliation --> Completed: verified outcome
    NeedsReconciliation --> Failed: safely resolved failure
    Invalidated --> [*]
    Expired --> [*]
    Rejected --> [*]
    Completed --> [*]
    Failed --> [*]
~~~

State machine là ví dụ. Một hệ thống không bắt buộc có đúng tên trạng thái này, nhưng phải **giới hạn những transition hợp lệ**. Đặc biệt, **Approved → Draft → Approved** với payload mới **không được giữ lại quyền cũ** nếu các thuộc tính bảo mật thay đổi.

### Tách các thao tác thay đổi object theo field

| Thao tác | Có cần kiểm tra quyền lại? | Điều kiện thường cần |
| --- | --- | --- |
| Đổi ghi chú không liên quan đến tiền/quyền | Có thể chỉ kiểm tra quyền edit note | Quyền trên order, kiểm soát nội dung |
| Đổi amount sau phê duyệt | **Có** | Mất hiệu lực approval cũ; duyệt lại payload mới |
| Đổi payment reference | **Có** | Gắn với order/tenant và giao dịch được xác minh |
| Đổi tenant/owner của resource | **Có** | Workflow chuyển quyền riêng, version/transaction |
| Đổi người nhận report export | **Có** | Recipient/destination mới phải được cấp quyền |
| Đổi trạng thái job từ Pending sang Running | **Có điều kiện thực thi** | Executor identity, authority, version, idempotency |
| Đổi trường hiển thị sau khi hoàn tất | Theo policy của dữ liệu đó | Không tự mở lại quyền thao tác tài chính |

**Field-level authorization** quan trọng: chỉ vì người dùng được sửa **shipping_note** không có nghĩa được phép sửa **is_approved, total_amount, owner_id, role_id**.

## 8. Ràng buộc approval với đúng nội dung đã được duyệt

Trong workflow bốn mắt, người A chuẩn bị một đề nghị, người B phê duyệt. Nếu người A có thể **sửa object sau phê duyệt** mà approval vẫn giữ trạng thái **approved**, mô hình separation of duties bị phá.

### Anti-pattern: chỉ lưu approved=true trên object mutable

~~~json
{
  "request_id": "refund-742",
  "tenant_id": "tenant-a",
  "order_id": "order-101",
  "amount": 100000,
  "approved": true
}
~~~

Nếu code cho phép cập nhật **amount** sau khi approved=true, người phê duyệt thực chất đã ký vào một object **có thể đổi nghĩa**. Việc giữ một boolean không chứng minh nội dung đã được duyệt.

### Approval-bound immutable snapshot

Một approval record có thể được ràng buộc với:

~~~yaml
# Ví dụ nghiệp vụ, không phải định dạng token/chữ ký chuẩn.
approval:
  id: approval-51
  subject_action: orders.refund
  tenant_id: tenant-a
  resource_id: order-101
  order_version: 23
  payload:
    amount_minor_units: 100000
    currency: VND
    payment_ref: payment-7001
  requested_by: support-17
  approved_by: supervisor-9
  approval_version: 4
  expires_at: "2026-12-03T12:00:00Z"
  state: Approved
~~~

Thiết kế thực tế có thể lưu snapshot đầy đủ trong DB bảo vệ, hoặc lưu **digest trên dạng canonical** kết hợp bản dữ liệu không thể bị sửa trái quyền. Không nên nghĩ “chỉ cần hash JSON”:

- **Hash không chứng minh ai phê duyệt** nếu người sửa dữ liệu cũng có thể sửa hash.
- **Canonicalization** phải xác định chính xác field, kiểu, encoding, thứ tự, dấu thập phân, đơn vị tiền, Unicode/normalization khi liên quan.
- **Thiếu một field có ý nghĩa quyền** trong digest sẽ cho phép thay field đó sau khi duyệt.
- **Digest hợp lệ cho snapshot cũ** không chứng minh approval chưa hết hạn, chưa bị thu hồi hoặc resource chưa đổi.
- Với token/chữ ký, phải xác minh **issuer/key, audience, scope, thời hạn, revocation** và nguồn dữ liệu liên quan.

Nếu payload bị thay, hệ thống phải tạo **yêu cầu/phiên bản mới** và thực hiện các kiểm tra/phê duyệt cần thiết. Không cập nhật ngầm bản được duyệt và để approval cũ “đi theo”.

### Approval cũng là một resource cần bảo vệ

Trường **approved_by** hoặc **approval_version** không được lấy trực tiếp từ client. Nguồn thẩm quyền là approval service/store được bảo vệ; người đề xuất không nên tự phê duyệt nếu policy yêu cầu độc lập. Bằng chứng test phải kiểm tra **người duyệt có quyền tại lúc duyệt**, payload đúng version, và **lệnh thực thi chỉ dùng snapshot được duyệt**.

## 9. Database TOCTOU: transaction, lock và optimistic concurrency

Một immutable command vẫn có thể được thực thi lên row **đã thay đổi** giữa lúc đọc và lúc ghi. Ví dụ ở T1 order thuộc tenant A với version=23 và state=PAID; ở T2 một transaction khác chuyển owner hoặc đã hoàn tiền; ở T3 service vẫn dùng kết quả cũ.

### Lựa chọn A: transaction và row lock

Trong hệ DB có transaction/locking phù hợp như PostgreSQL, có thể khóa row **trong transaction ngắn** để kiểm tra các thuộc tính mà hành động phụ thuộc rồi thay đổi trạng thái trước khi commit.

~~~sql
BEGIN;

-- Truy vấn theo scope đáng tin, dùng DB principal đã giới hạn.
SELECT id, tenant_id, refund_status, amount_minor_units, version
FROM orders
WHERE id = :trusted_order_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Tầng service kiểm tra policy, trạng thái và approval phù hợp
-- trên row đã khóa, trước DML. Chỉ tiếp tục khi có Permit.

UPDATE orders
SET refund_status = 'QUEUED',
    version = version + 1
WHERE id = :trusted_order_id
  AND tenant_id = :verified_tenant_id
  AND version = :observed_version
  AND refund_status = 'NONE';

-- Phải kiểm tra số row cập nhật (chính xác 1) trước COMMIT.
-- Nếu điều kiện không đúng: ROLLBACK, không phát side effect.
COMMIT;
~~~

**Cảnh báo về ví dụ:** dòng chú thích là bước nghiệp vụ không thể thay thế bằng một lệnh SQL đơn lẻ. Trong production cần dùng parameter binding của driver, kiểm tra row count, quyền role, transaction handling, các invariant khác và rollback trên mọi nhánh lỗi. **Không commit nếu policy chưa trả Permit hợp lệ**.

Row lock giúp ngăn **transaction khác** cập nhật row trong phạm vi lock khi điều kiện lock/isolation đúng. Tuy nhiên:

- Không chặn việc **quyền người dùng thay đổi ở PDP/identity provider** ngoài DB trong lúc giữ lock.
- Không tự khóa các **row liên quan** như approval hoặc balance nếu chúng quyết định kết quả.
- Không nên giữ DB transaction/lock lâu trong lúc gọi **provider bên ngoài hoặc PDP mạng chậm** nếu có thể thiết kế khác, vì có thể làm nghẽn hệ thống.
- Không thay thế DB grants, kiểm tra resource-level policy và xác minh đúng tenant.

### Lựa chọn B: version check và conditional update (CAS)

Optimistic concurrency thường dùng khi các thao tác cạnh tranh không quá thường xuyên. Service đọc version, đánh giá quyền, rồi cập nhật bằng **điều kiện phiên bản và trạng thái** trong DB:

~~~sql
UPDATE orders
SET refund_status = 'QUEUED',
    version = version + 1
WHERE id = :trusted_order_id
  AND tenant_id = :verified_tenant_id
  AND version = :version_at_authorization
  AND refund_status = 'NONE'
  AND currency = :verified_currency
RETURNING id, tenant_id, version, refund_status;
~~~

**Chỉ tiếp tục nếu câu lệnh tác động đúng một row**. Nếu không có row được cập nhật, coi là **state conflict hoặc scope không còn phù hợp**, không tự tăng quyền hoặc bỏ điều kiện. Cần xác minh thêm tất cả thuộc tính mà quyết định phụ thuộc: chẳng hạn **owner, assignment, approval status, amount, giới hạn refund** nếu chúng được lưu ở các bảng/nguồn khác.

### Row version không phải authorization token

Version chỉ cho biết một tập cập nhật đã thay đổi row theo cơ chế được thiết kế. Nó **không chứng minh** người gọi có quyền, không bảo đảm trạng thái bên ngoài database, cũng không bao gồm việc role bị thu hồi nếu role nằm ở identity store khác. **Không dùng version=23 như Permit**; cần cả quyết định quyền và điều kiện giao dịch.

### So sánh kỹ thuật DB

| Kỹ thuật | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Row lock trong transaction | Giữ trạng thái row ổn định trong critical section phù hợp | Lock contention, chỉ bao phủ dữ liệu bị khóa trong DB |
| Optimistic CAS/version | Phù hợp nhiều luồng ít tranh chấp, không giữ lock qua toàn luồng | Phải xử lý conflict; không bao phủ resource/permission ngoài scope |
| Constraint/unique index | Cưỡng chế bất biến đơn giản và uniqueness tại DB | Không diễn giải đầy đủ authorization nghiệp vụ |
| DB RLS/role grants | Giảm blast radius khi query sai tenant/role | Không thay workflow approval hoặc idempotency provider |
| Serializable transaction | Có thể hỗ trợ một số bất biến cạnh tranh trong DB nếu dùng đúng | Có retry/serialization failure; không bao gồm external API |
| Transactional outbox | Gắn state DB với event cần xử lý sau commit | Worker vẫn cần authorization/execution guard, idempotency |

**Không chọn isolation level theo tên rồi mặc định mọi race đã hết.** Kiểm tra sự phụ thuộc dữ liệu, write skew, các bảng liên quan và retry semantics trong DB/ORM đang dùng.

## 10. ORM và mutable entity: nguy cơ auto-flush sau một lần check

ORM có thể đưa một object vào **persistence context**; khi code sửa property, ORM đánh dấu entity là dirty và tự **flush** ở cuối transaction hoặc trước query tiếp theo. Nếu object được nạp sau kiểm tra role nhưng property nhạy cảm bị cập nhật ngoài API setter được kiểm soát, DB vẫn có thể nhận thay đổi.

### Ví dụ minh họa lỗi mass assignment

~~~python
# SAI: untrusted request ghi mọi field của ORM entity.
order = repository.load(order_id)
for field, value in request.json.items():
    setattr(order, field, value)

# User có thể gửi owner_id, tenant_id, approved hoặc total_amount
# dù giao diện chỉ định cho sửa shipping_note.
session.commit()
~~~

Ngay cả khi code đã kiểm tra **can_edit_order(user, order)**, quyền sửa ghi chú không phải quyền sửa mọi field trên order. **Authorization phải ràng buộc cả action và nhóm thuộc tính được phép sửa**.

### Hướng thiết kế an toàn hơn

~~~python
# Giả mã: dùng update command hẹp, không map tất cả field.
def update_shipping_note(actor, order_id, untrusted_payload):
    note = validate_note(untrusted_payload.get("shipping_note"))
    if note is None:
        return invalid_request()

    with unit_of_work.transaction() as tx:
        order = tx.orders.load_for_update_with_verified_scope(
            actor=actor, order_id=order_id
        )
        if order is None:
            return not_found_or_denied()

        if not policy.can(actor, "orders.note.update", order):
            return deny_without_side_effect()

        order.set_shipping_note(note)  # Không cấp setter owner/tenant.
        tx.commit()
        return success()
~~~

Đây không phải thư viện đầy đủ: code thực phải xử lý PDP lỗi, nghĩa vụ, transaction exception, quyền DB và lỗi optimistic version. Điểm chính là **giao diện công khai chỉ cho sửa đúng field**, không để ORM entity trở thành một DTO trực tiếp nhận dữ liệu client.

### Những chi tiết ORM cần review

- **Dirty checking / auto-flush:** entity có thể được lưu dù controller không gọi save() rõ ràng.
- **Detached entity merge:** một object cũ có thể ghi đè field đã thay đổi của entity mới nếu merge quá rộng.
- **Lazy-loading và caching:** một object/collection được đọc sau khi authority đổi có thể không còn cùng scope.
- **Entity listeners/triggers:** update một trường có thể tạo side effect ở object khác.
- **Optimistic lock version:** có thực thi đúng cho mọi đường update/bulk SQL không?
- **Bulk update và raw SQL:** có bypass domain method, entity validation hoặc ORM version check không?
- **Serializer:** có đưa field approved/owner/tenant/secret vào response hoặc chấp nhận chúng làm writable field không?

## 11. Khi nào phải authorize lại, khi nào có thể giữ quyết định cũ?

Không nên quy định “luôn gọi PDP sau mỗi setter” nếu thao tác không liên quan đến quyền, nhưng cũng không được giữ một Permit vô thời hạn.

| Tình huống | Quyết định thường phù hợp | Lý do |
| --- | --- | --- |
| Object immutable và execution ngay trong cùng giao dịch DB ổn định | Có thể dùng decision gắn resource/version, nếu policy cho phép | Điều kiện đã được kiểm tra vẫn được giữ trong phạm vi giao dịch |
| Thay đổi field có ảnh hưởng authority/payload | **Authorize hoặc approve lại** trên trạng thái mới | Decision cũ gắn với thuộc tính cũ |
| Object từ DB đã đổi owner/tenant/version | Check conflict và quyền mới trước thực thi | Snapshot cũ không còn đại diện resource hiện hành |
| User role hoặc assignment bị thu hồi | Áp chính sách thu hồi của loại hành động | Một số action yêu cầu recheck trực tuyến |
| Tác vụ async chạy sau nhiều giờ | Execution authority hoặc transaction capability có hạn, guard lại | Thẩm quyền lúc submit không tự kéo dài |
| Dữ liệu report đã được xuất và đã có URL tải | Kiểm soát quyền truy cập file theo contract riêng | Authorization để tạo file không tự cấp quyền tải vô hạn |
| Hành động hệ thống có cam kết nghiệp vụ độc lập với user session | Dùng thẩm quyền giao dịch/tổ chức được cấp riêng | Không nên phụ thuộc vô hạn vào session người khởi tạo |

Nếu dùng authorization cache, key phải gắn các thuộc tính có ý nghĩa: **principal, action, resource, tenant, context và policy/version/expiry** theo mô hình cụ thể. Một key chỉ có **user_id** hoặc **order_id** thường không đủ để tái sử dụng Permit cho action khác.

**Lưu ý về tính thời gian:** không tồn tại một giải pháp chung bảo đảm thu hồi tức thời nếu đã cấp bearer token/capability còn hạn hoặc dữ liệu đã được xuất. Thiết kế phải nêu **cửa sổ hiệu lực chấp nhận được**, kiểm tra tại điểm sử dụng khi cần và giới hạn hậu quả của quyền đã cấp.

## 12. Đổi reference: object đúng tên chưa chắc là object đã được duyệt

Trong nhiều hệ thống, caller chỉ truyền **ID, file path, URL hoặc key** thay vì truyền object đầy đủ. Nếu ID được phân giải lại sau lúc authorize, nó có thể trỏ tới **object khác** hoặc một **phiên bản mới**, ngay cả khi chuỗi ID không thay đổi.

### Thay object được tham chiếu

~~~text
T1  PEP kiểm tra: file_id=report-17 thuộc tenant A, version=5.
T2  Job bị sửa: file_id vẫn report-17 nhưng destination đổi.
T3  Worker tìm file lại bằng một cache/registry khác, version=6.
T4  Worker tải/ghi phiên bản mới như thể đã được duyệt ở T1.
~~~

Các dạng khác:

- Một record bị xóa rồi ID được tái sử dụng (**ABA problem** trong một số mô hình concurrency).
- Một alias, symbolic link hoặc object storage key được chuyển sang đích khác giữa check và use.
- Một tenant được chuyển database/schema; route cũ được cache hoặc schema name được tái cấp.
- Một **approval_ref** không đổi, nhưng payload thực tế gắn với ref bị sửa nếu store cho phép ghi đè.

**Giải pháp:** liên kết thẩm quyền với **identity tài nguyên và thế hệ/phiên bản của nó** (nếu có), điều kiện truy cập ở điểm dùng, và một nguồn resolution đáng tin. Tránh sử dụng ID tái chế cho dữ liệu nhạy cảm nếu không có generation ID hoặc version được thực thi.

### Trường hợp file path và symlink

Một pattern nguy hiểm là **kiểm tra đường dẫn rồi mở lại đường dẫn bằng tên**:

~~~python
# SAI về TOCTOU: giữa check và open, path có thể bị thay đổi.
if path_is_authorized(user, filename):
    with open(filename, "rb") as file:
        return send_file(file)
~~~

Trên filesystem nơi attacker có thể sửa thư mục hoặc symlink, **filename** có thể trỏ tới mục tiêu khác sau bước check. Tùy OS/platform, thiết kế có thể cần:

1. Tách quyền ghi của attacker khỏi thư mục chứa file bảo vệ.
2. Mở một **file descriptor/handle đã kiểm soát** và kiểm tra metadata/owner/inode trên chính object được mở, thay vì check đường dẫn rồi mở lại.
3. Dùng API resolve/open an toàn chống traversal/symlink ở nền tảng phù hợp, ví dụ các cờ/primitive chống symlink và relative path qua directory handle.
4. Không đọc nội dung trước khi xác minh đúng object và quyền; kiểm tra file type, ownership và phạm vi.

**Không có một cách dùng các cờ filesystem nào đúng cho mọi OS.** Điểm chung là tránh **check một tên rồi dùng một object khác**, và dựa vào quyền filesystem/handle để giảm race.

### Khi resource identity nằm ngoài hệ thống

URL tải, ID thanh toán, cloud object key, secret reference hay tenant routing table cũng có thể là **tên trỏ tới đối tượng khác khi trạng thái đổi**. Giao diện nên xác minh **scope và version** của đối tượng ở hệ thống cuối, hoặc sử dụng một capability gắn đúng resource/expiry với giới hạn hành động, không coi tên resource là quyền.

## 13. Job bất đồng bộ: không được cho queue sửa “object đã được authorize”

Queue và worker tạo khoảng cách thời gian giữa kiểm tra quyền và side effect. Một **job payload mutable** hoặc một reference tới record có thể sửa tự do làm mất ý nghĩa Permit ở thời điểm enqueue.

### Giao diện submit và execute có trách nhiệm khác nhau

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Orders API / PEP
    participant STORE as Command Store
    participant Q as Queue
    participant W as Worker / PEP
    participant DB as Orders DB
    participant PSP as Payment Provider
    U->>API: Request refund(order 101, amount=100000)
    API->>DB: Load trusted order scope and version
    DB-->>API: Tenant A, version 23, state PAID
    API->>API: Authorize exact action and payload
    alt Not authorized
        API-->>U: Deny, no command
    else Permit valid
        API->>STORE: Store approved immutable command/version
        API->>Q: Publish command ID via outbox
        Q->>W: Consume command ID
        W->>STORE: Load trusted command and authority
        W->>DB: Verify current version/state and claim execution
        alt Changed or not authorized
            W-->>STORE: Reject or invalidate
        else Execution guard passes
            W->>PSP: Bounded refund with idempotency key
            PSP-->>W: Provider result
            W->>STORE: Record verified outcome
        end
    end
~~~

Một event hoặc job có thể gửi **ID tham chiếu** để worker tự đọc command từ store bảo vệ, thay vì mang toàn bộ payload và secret qua queue. Tuy nhiên, command store cũng phải có ACL, version, audit và transaction semantics: nếu mọi producer có quyền sửa record theo ID, việc chỉ gửi ID không giải quyết integrity.

### Những điều cần ràng buộc

| Thành phần job | Điều cần chốt | Lỗi khi thiếu |
| --- | --- | --- |
| Command ID + owner | ID không bị tái dùng sai scope; ai tạo/sửa được | Worker đọc command của tenant khác |
| Actor/delegation hoặc transaction authority | Đúng nguồn, action, scope, hiệu lực | Dùng approved=true như Permit |
| Business payload | Amount, currency, payment ref, projection, destination | Sửa field sau approval |
| Resource identity/version | Object nào, thế hệ/trạng thái nào | Execute object mới với quyền cũ |
| Deadline/revocation policy | Job cũ có còn được thực thi? | Chạy sau khi quyền/approval hết hạn |
| Idempotency key | Ràng buộc thao tác và payload có ý nghĩa | Retry tạo side effect lần hai |
| Producer/consumer identity | Thành phần nào được enqueue/execute | Producer lạ kích hoạt executor đặc quyền |
| State machine | Pending, Claimed, Completed, Rejected... | Hai worker cùng chạy một công việc |

### Anti-pattern: approved flag là đầu vào tự do

~~~json
{
  "job_id": "refund-742",
  "tenant": "tenant-a",
  "order_id": "order-101",
  "amount": 10000000,
  "approved": true
}
~~~

Nếu worker dựa vào **approved=true** mà không kiểm tra bản approval store gắn với **số tiền và order cụ thể**, kẻ gửi message có thể khiến worker dùng quyền Payment Adapter vượt giới hạn của mình.

### Retry có thể sử dụng trạng thái mới chứ không phải approval cũ?

Phải có quy tắc rõ ràng. Ví dụ:

- Nếu refund đã **Completed**, retry chỉ trả kết quả cũ; không gọi provider lại.
- Nếu state là **NeedsReconciliation**, phải xác minh provider đã xử lý hay chưa trước khi phát lệnh mới.
- Nếu payload/version đã thay, không tự thực hiện với approval cũ.
- Nếu quyền người đề xuất bị rút, kiểm tra chính sách loại job: **re-authorize theo quyền user** hoặc sử dụng **quyền giao dịch/tổ chức có phạm vi còn hiệu lực**.
- Nếu queue hoặc policy store lỗi, không fallback sang superuser hay cho qua mọi job.

## 14. External side effects: không thể “rollback” tiền chỉ bằng DB transaction

Một lệnh hoàn tiền, gửi email hoặc xuất dữ liệu qua đối tác thường xảy ra **ngoài transaction DB**. Lock row đủ lâu để gọi provider không phải giải pháp lý tưởng: gây lock contention và vẫn không bảo đảm atomicity giữa DB và provider.

### Mẫu thiết kế nhiều bước an toàn

1. **Trong transaction DB:** xác minh trạng thái/authority, tạo command phiên bản cụ thể, dùng điều kiện version để **claim** hành động; lưu outbox event và idempotency key trong cùng transaction khi phù hợp.
2. **Sau commit:** worker đọc command đã lưu từ nguồn tin cậy, xác minh quyền executor, trạng thái và các điều kiện còn cần tại lúc dùng.
3. **Gửi ra provider:** dùng credential hẹp và idempotency key; chỉ payload đã được duyệt mới được gửi.
4. **Nhận kết quả:** cập nhật state theo outcome được xác minh, lưu provider reference.
5. **Không rõ kết quả:** chuyển sang trạng thái cần đối soát; không tự retry phát sinh lệnh mới với số tiền, account hoặc ID khác.

### Bản ghi giao dịch có điều kiện

~~~text
Order 101, tenant A, version 23, PAID
    |
    | Validate + authorize amount=100000, payment_ref=7001
    v
Approved RefundCommand v1, status=PENDING
    |
    | Conditional claim in DB, version and state checked
    v
status=EXECUTING, idempotency_key=tenantA:refund742
    |
    | Provider call bounded to approved payload
    +--> Success confirmed  -> COMPLETED
    +--> Definite rejection -> FAILED
    +--> Unknown outcome    -> NEEDS_RECONCILIATION
~~~

**Idempotency key không tự đảm bảo exactly-once toàn hệ thống.** Phải kiểm tra semantics của DB, queue, adapter và provider; có thể có duplicate delivery, network timeout và race giữa worker. Nếu provider hỗ trợ idempotency, cần xác nhận key được gắn với cùng hành động/payload và thời hạn lưu; nếu không, thiết kế đối soát và chống lặp bên nội bộ càng quan trọng.

### Không biến re-authorization thành “cửa sổ vô hạn”

Worker có thể yêu cầu **execution authority** gắn với transaction mà tổ chức đã phê duyệt. Điều này khác với việc worker dùng session user cũ vô hạn hoặc quyền hệ thống toàn cục. Hãy mô tả **scope, thời hạn, policy version, điều kiện trạng thái, approval và cách thu hồi** của authority giao dịch.

## 15. Fail secure khi object/version/authority không còn khớp

Một hệ thống an toàn không được “tự sửa lỗi” bằng cách **bỏ version check**, **dùng admin credential** hoặc **tin giá trị mới** khi dữ liệu sau authorization thay đổi bất ngờ.

| Sự cố | Anti-pattern nguy hiểm | Hành vi đúng theo bất biến |
| --- | --- | --- |
| Object đổi tenant/owner | Tiếp tục dùng Permit cũ | Từ chối hoặc đánh giá lại scope hiện hành |
| Amount/payload khác approval | Chỉ nhìn approved=true | Invalidated, duyệt lại payload thay đổi |
| Version CAS không khớp | Bỏ điều kiện version và update lại | Conflict, đọc lại trạng thái và re-authorize nếu cần |
| PDP timeout/Indeterminate | Default allow | Không thực hiện action bảo vệ |
| DB transaction bị rollback | Vẫn gửi lệnh payment vì đã gọi check | Không phát external command chưa commit |
| Queue bị replay | Chạy lại job như mới | Idempotency và state guard |
| Approval store không truy cập được | Tin bản copy ở request | Không execute thiếu authority đáng tin |
| Credential hết hạn | Dùng root/admin credential | Renew theo scope hoặc tạm không thực thi |
| Worker mất response provider | Tự gửi refund mới với ID khác | Đối soát outcome và giữ nguyên payload/key |
| File path đã chuyển đích | Mở lại tên path cũ không kiểm tra | Bảo vệ handle, resource identity và access policy |
| Cache decision đã hết hạn | Dùng vì “đã từng Permit” | Deny/re-evaluate theo policy |
| User chỉnh field forbidden | Map toàn bộ JSON sang entity | Field allowlist, từ chối field hoặc bỏ theo contract rõ |
| Thiếu tenant context | Dùng tenant mặc định/toàn hệ | Không query/tác động dữ liệu bảo vệ |
| Audit/approval bắt buộc bị lỗi | Tiếp tục side effect rồi ghi sau tùy ý | Dừng hoặc bảo đảm ghi có độ bền đã định |

**Fail secure không đồng nghĩa mọi lỗi đều HTTP 403.** Missing auth có thể 401, conflict do version có thể 409, PDP/DB không khả dụng có thể 503. Quan trọng là **không có read/write/export/payment trái quyền hoặc side effect trước khi điều kiện bắt buộc được xác minh**.

### Conflict không phải lý do được tăng quyền

Nếu row version đổi trong lúc request đang chạy, có thể:

- Trả **conflict** và yêu cầu caller xem lại tài nguyên.
- Tự tải trạng thái mới, **xây context mới và authorize lại** nếu workflow cho phép.
- Hủy command/approval cũ và bắt đầu approval mới nếu có trường nhạy cảm thay đổi.

Không được **tự động chạy lại bằng quyền admin** vì “đã từng được authorize một lần”. Đồng thời, nếu tự retry sau conflict, phải kiểm tra retry không gây **lặp tác động** hoặc thay đổi ý nghĩa yêu cầu từ caller.

## 16. Kiểm soát bề mặt tấn công sau authorization

Không thể ngăn sửa object chỉ bằng một setter nếu có các đường thực thi khác tự tạo side effect. Cần kiểm kê tất cả đầu vào đến vùng có quyền:

- **Public API:** HTTP PATCH/PUT, GraphQL mutations, file upload, WebSocket commands.
- **Internal API:** các endpoint service-to-service có thể dùng object đã được “duyệt” nhưng không có chứng cứ.
- **Queue/cron:** consumer/job runner có thể nhận payload cũ hoặc provenance giả.
- **Database:** raw SQL, stored procedure, bulk updates, migration và admin CLI.
- **ORM:** entity merge, cascade, auto-flush, lifecycle callback, dirty tracking.
- **Caches và object storage:** quyết định/response hoặc file ID bị dùng sai scope sau trạng thái đổi.
- **Admin/break-glass:** bypass workflow và sửa approval/policy/credential.
- **Third-party callbacks:** trạng thái provider đến sau với payload có thể khác dự kiến.

### “Chặn tại một điểm duy nhất” có hai nghĩa khác nhau

**Tốt:** mọi đường gọi một **domain operation guard** nhất quán, không có đường lách; DB, storage/IAM vẫn cấp quyền tối thiểu để giảm hậu quả nếu guard lỗi.

**Sai:** chỉ controller gọi authorize(), còn worker/raw SQL/admin endpoint có thể cập nhật object hoặc phát side effect mà không gặp guard. Đây là **bypass** của quyết định, dù domain entity có private fields.

### Kết hợp encapsulation với các nguyên tắc khác

| Nguyên tắc | Vai trò trong bài toán |
| --- | --- |
| **Least privilege** | Runtime/worker không có quyền ghi ngoài resource/action cần |
| **Secure defaults** | New command, new object, new field mặc định chưa có quyền |
| **Defense in depth** | Service PEP + DB grants/constraints + executor checks + KMS/storage IAM |
| **Fail secure** | Thiếu Permit/state/version/credential không tạo side effect |
| **Complete mediation** | Kiểm tra mọi truy cập cần thiết, không tin snapshot vô hạn |
| **Non-bypassability** | Không có direct/legacy/queue path bỏ qua guard |
| **Separation of duties** | Approval không do người đề xuất tự thay và tự duyệt |
| **Least common mechanism** | Không dùng mutable singleton/global object hoặc credential chung vô hạn |
| **Clear abstractions** | Interface domain cho action cụ thể, không lộ setter/credential nguy hiểm |

### Chỉ số nghiệm thu hữu ích

~~~text
Mutation_after_auth_test_pass_rate =
  số ca thay đổi state/field sau Permit bị chặn đúng /
  tổng số ca thử mutation sau Permit trong phạm vi đã định

Ungarded_sensitive_write_paths =
  số entry point có thể ghi resource nhạy cảm
  mà không có control phù hợp đã xác minh

Stale_approval_execution_count =
  số command được thực thi dù approval/resource version
  không còn đúng, đã xác minh qua audit/test
~~~

Các chỉ số chỉ có giá trị theo **phạm vi đường đã kiểm kê và thử nghiệm**. Một bộ unit test đầy đủ không chứng minh không có direct SQL hoặc endpoint legacy. Cần đối chiếu cấu hình IAM, DB grants, service/queue inventory và đường quản trị.

## 17. Quy trình review: một quyết định authorization được giữ đúng đến đâu?

Khi review kiến trúc hoặc pull request, hãy lần theo **một hành động cụ thể** từ lúc nhận request tới khi tạo side effect:

1. **Xác định action và tài sản:** refund, đổi chủ sở hữu đơn, phê duyệt thay đổi cấu hình, export PII, dùng signing key hoặc cấp quyền.
2. **Liệt kê input của quyết định quyền:** subject, actor, tenant, resource identity, field, amount, state, approval, context và policy version.
3. **Chọn nguồn sự thật:** trường nào do client nhập; trường nào từ DB, tenant registry, approval store, identity provider hoặc hệ thống ngoài.
4. **Đánh dấu mốc authorization:** PEP thực sự nhận trạng thái nào, ở thời điểm nào và kết quả có nghĩa vụ gì.
5. **Tìm tất cả mutation points sau check:** setter, serializer, mapper, validation bổ sung, async callback, shared reference, ORM dirty tracking, transaction khác, queue consumer.
6. **Kiểm tra dữ liệu được execute:** có chắc cùng resource/tenant/amount/field/recipient đã được phê duyệt không? Có field mới không có trong policy?
7. **Chọn biện pháp giữ bất biến:** xây value object hẹp, defensive copy, command version, approval-bound snapshot, transaction/lock/CAS hoặc re-authorization.
8. **Lần theo direct routes:** có path nào gọi repository, DB, provider, KMS hoặc worker mà không qua guard không?
9. **Phân tích lỗi và thời gian:** PDP timeout, credential hết hạn, conflict, replay, async delay, retry và policy/ownership thay đổi.
10. **Kiểm chứng side effect thật:** quyền DB, file, provider call, queue, log và dữ liệu dẫn xuất; có cả test Permit và Deny.
11. **Ghi rõ tradeoff:** lock contention, độ trễ recheck, version conflict, chi phí lưu snapshot, quyền của worker và cửa sổ thu hồi.
12. **Lưu ADR và evidence:** danh sách đường đã kiểm tra, rủi ro tồn dư, owner và release gate.

### Bảng review một đối tượng nhạy cảm

| Trường | Kiểm tra trước authorize | Cách giữ đến execution | Nguy cơ nếu không giữ |
| --- | --- | --- | --- |
| order_id/tenant | Trusted registry + resource policy | Command/DB condition theo ID và tenant | Chuyển sang đơn hoặc tenant B |
| amount/currency | Limit, trạng thái và approval | Immutable command + approval binding | Vượt hạn mức tài chính |
| payment_ref | Mapping từ order đáng tin | Command snapshot, kiểm tra executor | Hoàn nhầm giao dịch |
| order version/state | PAID, chưa hoàn, đúng owner | CAS/row lock và state transition | Hoàn trùng hoặc dùng trạng thái cũ |
| requested fields | Field-level policy | Projection allowlist đã duyệt | Export thêm PII |
| destination | Destination registry và quyền người nhận | Destination ID/scope gắn job và storage ACL | Tệp đến URL không tin cậy |
| approval | Workflow, người duyệt và payload | Immutable approval record, expiry/version | Sửa nội dung sau duyệt |
| actor authority | Identity/delegation và policy | Re-evaluation/capability có hạn | Dùng Permit đã bị thu hồi |
| idempotency key | Namespace theo business operation | Store enforce uniqueness/claim và provider scope | Retry nhiều side effect |

**Câu hỏi then chốt:** *Nếu thay một field sau khi chính sách đã trả Permit, executor dùng field cũ hay field mới? Nếu dùng field mới, ai đã kiểm tra và cho phép nó?*

## 18. Ma trận kiểm thử mutation sau authorization

Thực hành trong môi trường được phép, dùng ít nhất hai tenant giả A/B và dữ liệu có thể quan sát, không dùng credential/tiền thật nếu không có quy trình kiểm thử và ủy quyền phù hợp.

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| T01 | User A refund order A, đúng amount và approval | Thành công đúng giao dịch/giá trị, không lộ field khác |
| T02 | User A đổi order ID thành đơn B trong request | Không đọc hoặc refund B |
| T03 | Request mang tenant_id=B nhưng actor thuộc A | Tenant từ nguồn đáng tin, không mở quyền B |
| T04 | DTO thay amount sau policy Permit | Executor không dùng amount chưa được duyệt |
| T05 | DTO thay currency sau Permit | Reject hoặc re-authorize đúng payload mới |
| T06 | Object được alias sang hai hàm, hàm sau sửa payment_ref | Lệnh dùng đúng reference đã duyệt hoặc bị chặn |
| T07 | Chỉ shallow copy, nested dict bị thay amount | Test phát hiện rò mutable nested state và bảo vệ lại |
| T08 | Callsite tự tạo một instance mang tên ApprovedCommand | Executor không tin tên type nếu thiếu authority thực |
| T09 | Approval=true nhưng payload khác bản được duyệt | Không execute; approval cũ bị vô hiệu |
| T10 | Amount tăng trong hạn nhưng vượt policy/approval | Không tự coi Permit cũ áp dụng cho amount mới |
| T11 | Approved field projection thêm PII sau khi duyệt | Không xuất trường chưa được chấp thuận |
| T12 | Đổi destination sang bucket/URL ngoài registry | Không xuất dữ liệu tới đích không hợp lệ |
| T13 | Approval record được sửa sau khi approve | Integrity/version kiểm soát, cần approval mới |
| T14 | Hash khớp nhưng approval đã hết hạn hoặc bị revoke | Không xem hash là authorization còn hiệu lực |
| T15 | Digest bỏ sót trường payment_ref có thể bị sửa | Test phát hiện và không nghiệm thu contract thiếu field |
| T16 | Một row DB đổi owner/tenant sau lúc read nhưng trước UPDATE | CAS/lock/PEP ngăn update ngoài scope |
| T17 | Row version thay bởi transaction khác | Conditional update không tác động, trả conflict |
| T18 | Row không đổi version nhưng role/assignment ở store khác bị thu hồi | Áp chính sách hiệu lực/đánh giá lại phù hợp |
| T19 | Hai request đồng thời hoàn tiền cùng order | Chỉ một transition hợp lệ được claim |
| T20 | Lỗi DB sau khi policy Permit nhưng trước commit | Không phát lệnh provider từ transaction chưa commit |
| T21 | Rollback transaction sau khi job enqueue trực tiếp | Không còn side effect orphan; outbox/state đúng |
| T22 | ORM mass assignment nhận is_approved/tenant_id từ JSON | Không ghi field bị cấm |
| T23 | ORM auto-flush field nhạy cảm bị sửa vô ý | Guard/field restriction/transaction phát hiện thay đổi |
| T24 | Detached entity merge ghi đè owner/amount mới | Optimistic lock và mapping allowlist chặn |
| T25 | Bulk SQL update bỏ qua ORM version guard | DB policy/explicit version check vẫn giữ bất biến |
| T26 | File path đổi symlink/target giữa check và open | Handle/identity/ACL ngăn đọc khác object |
| T27 | Resource ID được tái dùng cho object mới (ABA) | Generation/version và scope không áp Permit cũ |
| T28 | Queue message bị sửa amount sau khi submit | Worker dùng trusted command đã lưu và kiểm tra integrity |
| T29 | Producer không đủ quyền gửi approved=true | Worker xác minh provenance/authority, không thực thi |
| T30 | Worker chạy khi job hết hạn hoặc tenant offboard | Không tạo tác động ngoài lifecycle/authority |
| T31 | Cùng job được gửi hai lần vào queue | Idempotency/claim ngăn tác động trùng |
| T32 | Worker timeout sau khi provider nhận lệnh refund | Không tự hoàn tiền thêm; cần đối soát |
| T33 | Provider trả trạng thái không rõ và worker retry | Giữ payload/key, reconciliation đúng |
| T34 | PDP trả Deny, NotApplicable hoặc Indeterminate | Không có side effect từ protected operation |
| T35 | PDP, DB hoặc approval store không khả dụng | Không fallback global/admin credential hoặc Permit cũ vô hạn |
| T36 | Token/credential của actor bị rút theo policy | Execution dùng đúng điều kiện thu hồi đã thiết kế |
| T37 | Cache Permit dùng cho resource khác hoặc action khác | Cache theo đúng scope/expiry, không chéo quyền |
| T38 | Worker gọi thẳng DB/adapter, bỏ qua controller | Executor/DB vẫn enforce quyền cần thiết |
| T39 | API legacy cho sửa amount/owner qua generic update | Không có bypass field-level guard |
| T40 | Admin tự sửa approval và xóa audit khi workflow yêu cầu SoD | Quyền/control-plane audit ngăn hoặc phát hiện/kiểm soát |
| T41 | Lỗi validation sau khi command đã enqueue | Không có command side effect ngoài phạm vi |
| T42 | Query báo cáo được authorize trước khi filter đổi | Projection/filter và resource scope đúng snapshot được duyệt |
| T43 | Tập object batch có một object B bị thêm sau check | Không tác động object B; atomic/partial theo contract |
| T44 | Permit hợp lệ trong giao dịch có cạnh tranh | Vẫn có luồng hợp lệ hoàn thành, không chỉ khóa tất cả |

### Thiết kế test race có ích

Một **test deterministic với điểm đồng bộ** thường đáng tin hơn chỉ chạy nghìn request ngẫu nhiên:

~~~text
Thread/request A:
  1. Load order version 23.
  2. Authorization returns Permit.
  3. Chờ tại test barrier.

Thread/request B:
  4. Update owner/amount/state, commit version 24.
  5. Mở test barrier cho A.

Thread/request A:
  6. Attempt guarded update/refund.
  7. Kiểm tra conflict/Deny, không có provider call trái quyền.
~~~

Với test row lock, trình tự sẽ khác: transaction B có thể bị block đến khi A commit. Test phải ghi rõ **isolation level, phạm vi lock, bản ghi liên quan và expected scheduling**, không chỉ giả định mọi thread đều chạy giống nhau.

### Test outcome không chỉ là return code

Sau các ca từ chối hoặc conflict, kiểm tra:

1. **DB:** order/approval/version/tenant nào thực sự bị sửa; các row ngoài quyền còn nguyên.
2. **Payment Provider:** có bao nhiêu request, amount/payment_ref/idempotency key là gì.
3. **Queue và outbox:** job nào được tạo, bị claim, retry hoặc phát ra trước Deny.
4. **Object storage:** report, file và link nào xuất hiện; người khác có tải được không.
5. **KMS/credentials:** executor có dùng key/role ngoài phạm vi không.
6. **Log/traces/DLQ:** có rò PII, raw token hoặc dữ liệu khác tenant không.
7. **Audit:** có thể gắn user, approval, command/version và kết quả thực thi không.

Một API trả **403** nhưng đã gửi lệnh refund tới provider **không đạt test**. Một ứng dụng chỉ trả Deny với mọi request có thể qua nhiều test âm nhưng **không đáp ứng các Permit hợp lệ**. Cần cả test chức năng được phép.

### Phạm vi kiểm thử

Một tập test hữu hạn không chứng minh mọi mutation/đường truy cập đều đã được bao phủ. Phải đối chiếu với kiến trúc thật: code review những setter và path tạo object, ORM raw/bulk SQL, network route, role grants, producer/consumer ACL, third-party callbacks, database stored procedures, migration, admin tools, API version cũ và configuration drift.

## 19. Bài thực hành: hoàn tiền và xuất báo cáo sau khi đã được duyệt

### Bối cảnh hệ thống

Một SaaS có ba tenant A, B và C, cung cấp **Order Management**, **Refund Approval** và **Report Export**:

- Orders API nhận **RefundRequest** từ Support Portal. User có thể đề xuất hoàn tiền cho đơn trong tenant và hạn mức được cấp.
- Một supervisor độc lập duyệt khoản hoàn tiền vượt hạn mức; approval được lưu trong một bảng.
- Orders API kiểm tra quyền bằng **policy.evaluate(user, order)**, rồi đặt **order.is_approved = true**.
- API chuyển **cùng object order mutable** vào job queue; worker dùng object này sau vài phút.
- Worker lấy **payment_ref** và **amount** từ payload job, gọi Payment Adapter sử dụng merchant credential toàn hệ thống.
- ORM có entity mapping trực tiếp với JSON, nên request có thể chứa **tenant_id, owner_id, refund_amount, is_approved**.
- Connection pool dùng một DB role có quyền đọc/ghi mọi tenant; một endpoint API v1 vẫn dùng raw SQL.
- Report Export kiểm tra quyền trên **ReportFilter** ở controller, nhưng sau đó helper làm giàu filter bằng danh sách các trường PII trước khi tạo CSV.
- Khi PDP timeout, worker dùng approval flag đang lưu; khi DB conflict, một nhánh retry bỏ qua version check.
- Job queue có thể gửi duplicate; provider thỉnh thoảng nhận được refund rồi mất phản hồi.
- Operator có thể sửa approval record bằng Admin CLI và khôi phục snapshot từ môi trường khác.

### Phần A — Tìm các field làm thay đổi quyết định quyền

Với **RefundRequest**, điền bảng:

| Field | Ai được tạo/chọn? | Ai có thẩm quyền xác minh? | Có được sửa sau approval? |
| --- | --- | --- | --- |
| order_id | User đề xuất một ID | Orders DB + PEP theo assignment/tenant | Không dùng approval cũ cho ID khác |
| tenant_id | Được suy ra từ resource/registry | Tenant registry/Orders DB | Không tự đổi bằng input client |
| refund_amount | User đề xuất | Chính sách hạn mức, order state, approval | Thay đổi cần check/approval mới |
| currency | Hệ thống giao dịch | Đơn hàng và payment provider | Không thay khi đang execute |
| payment_ref | Hệ thống sở hữu giao dịch | Orders/Payment mapping đáng tin | Không tự thay ngoài workflow |
| approval_ref | Trả về từ workflow đã kiểm soát | Approval store/authorized approver | Chỉ dùng đúng payload/version |
| destination (export) | User có thể yêu cầu đích cho phép | Destination registry và field-level policy | Đổi phải được xét quyền |
| order_version | DB cung cấp | Database transition/conditional update | Không ép version cũ để vượt conflict |

Nêu ít nhất **sáu bất biến** thuộc E01–E10, bổ sung quy tắc hạn mức hoàn tiền hoặc giới hạn PII cho Report Export.

### Phần B — Vẽ đường check/use và các mutation point

Vẽ từ:

~~~text
Support Portal -> Orders API -> Orders DB -> PDP
                -> Approval Store -> Command Store / Outbox
                -> Queue -> Worker -> Payment Adapter -> Provider

User -> Report API -> Policy -> Report Filter -> Worker
     -> DB -> CSV object -> Download URL

Operator -> Approval / Policy / Database / Job admin
~~~

Đánh dấu từng mốc:

- **Check:** PEP kiểm tra thuộc tính nào, từ nguồn nào và ở version nào?
- **Mutation:** request DTO, nested object, ORM entity, approval record, queue payload, filter hoặc DB row có thể đổi ở đâu?
- **Use:** hành động nào tạo side effect thật, bằng credential nào và ở thời điểm nào?
- **Control:** immutable command, approval binding, CAS/lock, PEP executor, DB grants và object storage policy ngăn trường hợp nào?

### Phần C — Sửa interface và quyền ghi

Thay **setApproved()** và **updateAnyField()** bằng những thao tác có intent cụ thể:

~~~text
submit_refund_request(verified_actor, trusted_order_ref, requested_amount)
approve_refund(authorized_approver, refund_request_version)
claim_and_execute_refund(verified_worker, approved_command_ref)
update_shipping_note(verified_actor, trusted_order_ref, validated_note)
submit_order_summary_export(verified_actor, verified_scope, projection)
~~~

Với mỗi interface, xác định:

1. **Precondition:** quyền actor, source of truth, resource/tenant, version/state.
2. **Postcondition:** object hoặc command chuyển sang trạng thái nào.
3. **Mutability:** field nào đóng băng, field nào có thể sửa bằng workflow riêng.
4. **Authority:** approval/delegation gắn chính xác với payload và còn hiệu lực ra sao.
5. **Side effect:** DB update, job, provider, file có thể xuất hiện ở điểm nào.
6. **Failure:** nếu conflict, timeout hoặc nguồn dữ liệu không nhất quán thì phải dừng gì.

**Lưu ý:** không cần biến mọi class thành immutable; chỉ cần các field và trạng thái có ảnh hưởng quyền **không bị sửa ngoài các transition đã định** và quyết định authorization luôn được ràng buộc với dữ liệu thực thi.

### Phần D — Xây kế hoạch concurrency và idempotency

Tạo một phương án transaction/optimistic CAS:

- Mọi command có **resource ID, tenant, amount, currency, payment_ref và order_version** được duyệt.
- Approval store không cho proposer tự sửa bản đã duyệt; version/digest hợp lệ cho payload chính xác.
- DB conditional update chỉ claim được trạng thái còn phù hợp; nếu không match, không phát lệnh provider.
- Outbox record được ghi nhất quán với trạng thái DB; worker claim job theo version.
- Retry giữ nguyên idempotency key và đối soát provider khi kết quả chưa rõ.
- Policy/authority lỗi không tạo quyền fallback; worker chỉ tiếp tục khi có execution authority hợp lệ.

Sau đó thử các lịch race: A authorize rồi B đổi tenant; hai request refund cùng lúc; approval bị sửa trước worker execute; cùng job gửi hai lần; provider đã nhận lệnh nhưng worker mất kết nối.

### Phần E — Test ReportFilter sau Permit

ReportFilter ban đầu được duyệt chỉ bao gồm **order_id, status, total_amount** thuộc tenant A. Sau check, một helper thêm **customer_email**, và destination được đổi sang một URL bên ngoài.

Hãy chỉ ra:

1. Tại sao Permit cho projection cũ **không** cấp quyền cho field mới.
2. Cách xây một **approved projection command** từ allowlist do data owner quản lý.
3. Cách lưu source/scope/version/destination không bị sửa trái phép giữa controller và worker.
4. Quyền object storage và download phải kiểm tra riêng ra sao.
5. Những test âm và dương chứng minh helper/caller không vượt quyền.

### Phần F — So sánh các phương án kiến trúc

| Phương án | Mô tả | Điểm mạnh | Rủi ro/chi phí còn lại |
| --- | --- | --- | --- |
| **A – Chỉ dùng immutable DTO** | Đóng băng payload sau controller check | Giảm lỗi mutation trong memory | Không xử lý DB row/role/approval thay đổi hay direct API bypass |
| **B – Immutable command + state machine + DB guard** | Bind approval, CAS/transaction, executor PEP, outbox | Giữ tốt các bất biến end-to-end | Thêm schema, transaction, conflict handling, monitoring |
| **C – Như B và tách runtime/credential/transaction authority** | Worker/Payment scope hẹp, tách dữ liệu nguy cơ cao | Giảm blast radius khi service bị chiếm | Tăng IAM, key management, vận hành và kiểm thử |

Hãy chọn một phương án theo **threat model**, yêu cầu nghiệp vụ và năng lực vận hành. Đừng mặc định phương án C luôn cần, nhưng cũng đừng coi A đã đủ khi có queue, DB và provider ngoài process.

**Tiêu chí đạt:** kết quả chứng minh object được thực thi là **đúng đối tượng và đúng giá trị đã được cho phép**, hoặc được từ chối/tái đánh giá khi điều kiện thay đổi. Không có refund/report trái quyền, không có fallback mở quyền, còn các luồng Permit hợp lệ vẫn hoạt động.

## 20. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-ENCAPSULATION-007 — Ngăn thay object sau authorization

Bối cảnh:
  Orders/refund/report có DTO và ORM entity mutable.
  Permission check xảy ra trước queue/worker, có race với DB,
  approval có thể gắn một boolean và payload bị thay sau check.
  Payment Adapter sử dụng credential mạnh; retries có thể lặp.

Tài sản:
  Orders đa tenant, refund amount/currency/payment_ref,
  approval records, report projection, recipient và exports.

Threats:
  User đổi tenant/order, mass assignment, aliasing,
  shallow copy với nested ref, ORM auto-flush, stale read,
  TOCTOU, approval swapping, queue replay, direct worker,
  lost provider response, policy/credential timeout.

Bất biến:
  E01-E10; không thực thi action trên khác resource/tenant
  hoặc khác payload đã duyệt.
  Update có kiểm tra version/state và authority còn hiệu lực.
  Không side effect sai khi conflict/timeout/credential lỗi.

Các phương án:
  A. Chỉ freeze DTO và tin approval flag.
  B. Approved immutable command + approval snapshot binding,
     field-level PEP, DB conditional update/version và state machine.
     Worker tự verify authority, outbox và idempotency.
  C. Như B, đồng thời cô lập credential/key/runtime
     cho service hoặc tenant có rủi ro cao.

Quyết định minh họa:
  Chọn B làm baseline, cân nhắc C theo blast radius.
  DTO từ client không được map trực tiếp vào ORM entity.
  Trường nghiệp vụ nhạy cảm chỉ đổi qua domain transitions.
  Command tạo từ trusted data + authority, không từ ref mutable.
  Approval gắn resource, payload, version, expiry/approver.
  DB claim conditional theo tenant/version/state.
  Job/worker có provenance, execution-time authority.
  Provider call có idempotency và reconciliation.
  Không dùng global admin fallback hoặc policy default allow.

Đánh đổi:
  Tăng transaction/CAS conflicts, schema command store,
  approval workflow, queue/outbox, recheck và monitoring.
  Có thể tăng latency, lưu trữ bản snapshot và chi phí vận hành.

Rủi ro còn lại:
  Quyền user/policy ngoài DB đổi trong transaction;
  external provider không cùng transaction;
  khả năng thu hồi capability hữu hạn;
  admin/control-plane privileges và đường trực tiếp chưa kiểm kê;
  dữ liệu đã export không thể tự thu hồi hoàn toàn.

Bằng chứng:
  DFD, effective IAM/DB grants, domain method/DTO review,
  tests T01-T44, CAS/transaction concurrency tests,
  approval payload integrity tests, provider/idempotency logs,
  đường legacy/worker/direct APIs, policy failure tests.

Release gate:
  Luồng Permit hợp lệ vẫn chạy đúng.
  Không có mutation sau Permit tạo side effect trái quyền
  trong phạm vi các đường đã kiểm kê/kiểm thử.
  Quyền runtime được giới hạn; unresolved paths có owner/hạn.

Owner:
  Orders/Payments/Reporting teams, Data Owner,
  Platform, IAM/Security, Operations.
~~~

**ADR là ví dụ để học.** Với hệ thống thật cần điền danh tính/role, DB/ORM đang dùng, isolation level, chính sách thu hồi, external provider semantics, yêu cầu dữ liệu, số liệu hiệu năng, kết quả kiểm thử và rủi ro chấp nhận. Một dòng “dùng immutable objects” không chứng minh hệ thống đã loại bỏ TOCTOU.

## 21. Checklist trước khi triển khai

- [ ] Các field ảnh hưởng authority/action/resource/tenant được nhận diện và ghi trong security contract.
- [ ] Request DTO và ORM entity tách biệt; không mass assign arbitrary fields.
- [ ] Người dùng không thể sửa owner/tenant/approved/amount qua endpoint chỉ có quyền sửa ghi chú.
- [ ] Lớp domain không để lộ setter nhạy cảm ngoài workflow được kiểm soát.
- [ ] Không truyền **cùng mutable reference** từ authorization sang executor nếu có khả năng bị thay đổi.
- [ ] Nested collections/objects có ownership và bản sao hoặc value type phù hợp.
- [ ] Command đã duyệt gồm đúng ID, tenant, action, amount, currency, payment_ref, projection và destination cần thiết.
- [ ] Tên class **ApprovedCommand/VerifiedScope** không được coi là chứng cứ thẩm quyền.
- [ ] Approval có nguồn tin cậy, approver phù hợp, payload binding, version, expiry và quy tắc revoke.
- [ ] Đổi field nhạy cảm sau approval làm invalidation/approval mới, không tái sử dụng Permit cũ.
- [ ] Resource ID/name có version/generation và resolution đáng tin nếu có thể bị thay/đổi đích.
- [ ] DB runtime role bị giới hạn theo workload/tenant/object; không dùng owner/superuser cho request thường.
- [ ] Transaction/row locking/CAS/constraints đã được chọn theo các invariant và kiểm thử concurrency.
- [ ] Với CAS thất bại, không bỏ version guard hoặc retry bằng account rộng.
- [ ] Kiểm tra các bảng, policy và dữ liệu **ngoài row được khóa** có thể thay đổi khi thực thi.
- [ ] ORM auto-flush, detached entity merge, bulk update, raw SQL và trigger đã được review.
- [ ] PEP đúng action/resource được thực thi trên worker, internal, direct, legacy và admin path cần bảo vệ.
- [ ] Job async có provenance, authority, scope, version, expiry và state machine phù hợp.
- [ ] Message tự khai approved=true không được dùng làm quyết định quyền cuối.
- [ ] Queue/outbox, provider call, idempotency và reconciliation được thiết kế nhất quán.
- [ ] Khi PDP/DB/KMS/approval store lỗi hoặc state mismatch, không có protected side effect.
- [ ] Cache Permit và resource lookup không tái sử dụng trái principal/action/tenant/expiry.
- [ ] File/report URLs và object storage vẫn có scope/TTL/ACL riêng sau khi report được tạo.
- [ ] Control plane cho sửa policy/approval/role/credential có SoD/audit theo rủi ro.
- [ ] Test có cả Permit, Deny, mutation sau Permit, aliasing, race, stale version, replay và timeout.
- [ ] Test kiểm tra DB, provider, queue, storage và logs **sau khi** API trả lỗi.
- [ ] ADR nêu tradeoff, blast radius, bằng chứng, giới hạn và người chịu trách nhiệm.

## 22. Câu hỏi tự đánh giá và kết luận

1. Tại sao “đã authorize object” không đồng nghĩa mọi trạng thái tương lai của object đều được cho phép?
2. Quyết định authorization gắn với những thuộc tính nào ngoài danh tính user?
3. Aliasing khác shallow copy ra sao? Vì sao nested dict có thể khiến snapshot bị sửa?
4. Một immutable class có chống được code độc hại chạy cùng process và dùng cùng DB credential không?
5. Làm thế nào để tạo RefundCommand từ request mà không mang tenant_id/approved tự khai?
6. Khi nào việc sửa field không liên quan có thể không cần xét lại quyền? Ai định nghĩa “không liên quan”?
7. Vì sao API có **canRefund()** rồi để caller sửa object trước **refund()** dễ gặp TOCTOU?
8. Một approval record chỉ có approved=true thiếu những ràng buộc nào?
9. Hash payload có đủ chứng minh ai đã phê duyệt và phê duyệt còn hiệu lực không?
10. Điều gì xảy ra nếu field currency/payment_ref không được đưa vào approval binding?
11. Transaction row lock bảo vệ điều gì, và vì sao không tự bảo vệ role ở IdP hoặc payment provider?
12. Optimistic version CAS có phải một authorization token không? Cần những điều kiện nào ngoài version?
13. Vì sao ORM auto-flush/mass assignment có thể ghi field không được phép dù controller có kiểm tra quyền edit?
14. Nếu một bulk SQL bypass optimistic lock/version hook, bạn sẽ kiểm soát đường đó thế nào?
15. Làm sao tránh race khi file path/symlink bị thay giữa bước check và open?
16. Approval được cấp lúc submit, worker chạy sau nhiều giờ: cần kiểm tra quyền theo mô hình nào?
17. Vì sao queue payload có approved=true không đủ làm bằng chứng đã được duyệt?
18. Khi một external provider đã nhận lệnh nhưng response timeout, vì sao không được retry mù với key mới?
19. Idempotency key nên gắn với những thuộc tính nào của business operation?
20. Khi policy timeout hoặc resource version conflict, vì sao fallback admin là sai?
21. Một request trả 403 nhưng đã phát event/payment/file: bài kiểm thử có đạt không?
22. Làm sao chứng minh read-only/field-level permission không bị biến thành quyền đổi owner hay export PII?
23. Có thể tái sử dụng Permit trong một transaction không? Các điều kiện cần giữ là gì?
24. Khi nào nên tách process/DB role/credential thay vì chỉ dùng private fields và immutable objects?

**Ghi nhớ:** **encapsulation an toàn là giữ nguyên ý nghĩa của quyết định authorization từ lúc kiểm tra đến đúng hành động thực tế**. Hãy ràng buộc **subject–action–resource–tenant–payload–version–authority**, không để mutable reference, ORM, queue, approval hoặc file lookup âm thầm thay dữ liệu đã duyệt. Dùng **immutable command, field-level operations, transaction/version guards, executor PEP và idempotency** theo nhu cầu; khi trạng thái không còn phù hợp, phải **từ chối hoặc kiểm tra lại**, không dùng quyền cao hơn để vượt qua lỗi. Đó là cách đóng gói hiệu quả gắn với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống.




