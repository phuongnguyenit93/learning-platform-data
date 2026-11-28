# Transaction target: Ràng buộc đúng đích của hành động rủi ro cao

Một nhân viên tài chính tạo lệnh chuyển 150.000.000 VND từ tài khoản công ty sang tài khoản ngân hàng của nhà cung cấp **Minh An**. Ứng dụng đã xác thực người dùng, kiểm tra role `payment_approver` và yêu cầu MFA. Nhưng nếu một request thứ hai thay `beneficiaryId`, hoặc dữ liệu tài khoản đích bị sửa **sau khi người duyệt xác nhận nhưng trước khi worker chuyển tiền**, hệ thống có thể thực hiện một giao dịch **không phải giao dịch đã được người có thẩm quyền phê duyệt**.

Đó là vấn đề **Transaction target**: với một hành động rủi ro cao, authorization không chỉ hỏi *“ai được phép gọi chức năng chuyển tiền?”* mà còn phải chứng minh *“người đó đã được phép thực hiện **chính giao dịch này**, tới **đúng người/tài khoản đích này**, với **các điều kiện đã kiểm và xác nhận**, tại thời điểm thực thi hay chưa?”*

Bài nằm trong chương **High-risk action** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Module hướng tới nắm nền tảng phân quyền theo **subject – action – resource – context**, phân biệt authentication với quyết định cấp quyền, thực hành RBAC/ABAC, phân quyền object và tenant, enforce server-side, policy management, audit và kiểm thử lỗ hổng truy cập. Bài này đào sâu việc **gắn quyết định cấp quyền với mục tiêu giao dịch cụ thể**, nhằm ngăn chuyển nhầm/chuyển trái phép đích nhận, thay người hưởng, tráo tham số, tái sử dụng phê duyệt và race condition.

Ví dụ chính sử dụng **chuyển tiền nội bộ qua dịch vụ thanh toán** với tài khoản nguồn, tài khoản hưởng và khoản tiền. Những nguyên tắc tương tự áp dụng cho **địa chỉ nhận tài sản số, số điện thoại nhận mã phục hồi, đích xuất dữ liệu, người được cấp quyền quản trị, tài khoản nhận hoàn tiền, thiết bị hoặc endpoint nhận secret**. Đây là bài học thiết kế authorization, không phải hướng dẫn thao tác tài chính thật hay thay thế yêu cầu pháp lý và quy định kiểm soát của từng tổ chức.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện **transaction target** là đối tượng/đích có thật mà side effect sẽ tác động, không chỉ là nhãn hiển thị hoặc ID client tự gửi.
2. Phân biệt quyền gọi **chức năng**, quyền trên **tài khoản nguồn**, quyền đối với **đích nhận**, và **quyền phê duyệt bộ tham số của một giao dịch cụ thể**.
3. Xây dựng dữ liệu authorization gồm **actor/principal – action – source – target – amount – currency – tenant – context – expiry – version** và chính sách rủi ro.
4. Thiết kế **immutable transaction intent** cùng cơ chế xác nhận/step-up/approval có ràng buộc đúng bộ tham số; thay target phải yêu cầu đánh giá/phê duyệt lại.
5. Chống **target substitution, beneficiary tampering, IDOR/BOLA, confused deputy, TOCTOU, replay, duplicate execution** và lỗi đa tenant.
6. Thực thi kiểm tra tại server/service và dùng **conditional transaction/locking** để bảo toàn đích, nguồn, số tiền và trạng thái ở thời điểm commit.
7. Áp dụng audit và kiểm thử tích cực/tiêu cực cho REST, worker, callback, batch, queue và thao tác quản trị mục tiêu giao dịch.

## 2. Transaction target là gì?

**Transaction** ở đây là một hành động có ý nghĩa nghiệp vụ và side effect cần được kiểm soát: chuyển tiền, trả hoàn tiền, xuất dữ liệu nhạy cảm, cấp role, chuyển chủ sở hữu hoặc gửi mã khôi phục. **Target** là **đối tượng đích mà side effect thực sự sẽ ảnh hưởng**.

| Hành động | Source / đối tượng khởi đầu | Transaction target | Điều sai có thể xảy ra |
|---|---|---|---|
| Chuyển tiền | Tài khoản công ty `SRC-7` | Tài khoản nhận của nhà cung cấp `BEN-42` | Đổi sang tài khoản kẻ tấn công |
| Hoàn tiền | Giao dịch gốc `PAY-8` | Tài khoản/thẻ được phép nhận hoàn | Hoàn sang đích không thuộc giao dịch gốc |
| Xuất dữ liệu | Báo cáo `R42` của tenant alpha | File/job và nơi nhận/download | Dữ liệu tenant alpha đến người/địa chỉ trái quyền |
| Cấp role | Admin tenant alpha | User `U17` nhận role `billing_admin` | Đổi target user hoặc role thành tài khoản attacker |
| Chuyển ownership | Document `D7` | Owner mới `user:bob` | Tráo owner sang người ngoài tenant |
| Reset MFA | User `U9` | Thiết bị/credential phục hồi | Thay destination của mã khôi phục |
| Thay webhook | Hệ thống phát event | URL endpoint nhận event | Chuyển sự kiện/secret tới host độc hại |

Trong thanh toán, **target không chỉ là tên người hưởng**. Đó có thể là một bản ghi beneficiary bất biến có ID, tài khoản ngân hàng chuẩn hóa, định danh ngân hàng, quốc gia/đồng tiền, trạng thái xác minh và **version của thông tin thanh toán đích**. Nếu bản ghi `BEN-42` giữ nguyên ID nhưng số tài khoản bên trong bị thay, approval cũ **không thể tự được coi là áp dụng cho đích mới**.

### Đích được chọn khác đích được phê duyệt và đích được thực thi

```text
Client đề xuất beneficiaryId=BEN-42
                 │
        Server resolve đích thật
                 ▼
       Beneficiary v3 / account fingerprint A
                 │
          Actor xác nhận intent
                 ▼
       Approval ràng buộc target v3, A
                 │
       Worker chuẩn bị chuyển tiền
                 ▼
       Cần kiểm target v3, A còn đúng
                 │
             Mới thực thi
```

**Bất biến cốt lõi:** **đích thực thi phải trùng với đích đã được authorization/approval cho phép**. Nếu thông tin target thay đổi về mặt ngữ nghĩa, quyết định cũ phải bị từ chối hoặc cần một phê duyệt mới theo chính sách.

## 3. Bốn lớp quyền thường bị nhầm

Giả sử actor Alice có role `finance_approver@alpha` và request `POST /transfers/TX-87/approve`. Cần phân biệt:

1. **Authentication:** Alice thực sự là ai, session/credential có hợp lệ không?
2. **Function-level:** Alice có quyền `transfer:approve` hoặc `transfer:confirm` ở tenant alpha không?
3. **Object/source-level:** Alice được phép phê duyệt giao dịch xuất phát từ tài khoản công ty `SRC-7` không? Có thuộc cost center hoặc ngân sách của Alice không?
4. **Target/transaction-level:** Alice được phép phê duyệt **đúng đích BEN-42, đúng số tiền, đồng tiền và điều kiện** không? Beneficiary còn được phép dùng, không thuộc danh sách từ chối, không mới hoặc thay đổi cần dual control chứ?

Một người có permission `transfer:approve` **không tự được** chuyển mọi khoản tiền tới mọi tài khoản. Một người được xem `BEN-42` **không tự được** chuyển tiền tới `BEN-42`. Và việc đã có MFA **không tự chứng minh người dùng đã xác nhận đúng mục tiêu**.

| Kết quả kiểm tra | Cho phép làm gì? | Không tự cho phép |
|---|---|---|
| Credential hợp lệ | Xác định actor | Mọi transfer/admin action |
| `transfer:create@alpha` | Đề xuất intent trong scope | Chuyển tiền ngay |
| `transfer:approve@alpha` | Có thể duyệt intent phù hợp policy | Đổi target hoặc vượt hạn mức |
| `source_account:debit` trên SRC-7 | Có quyền dùng nguồn theo điều kiện | Dùng bất kỳ beneficiary nào |
| Beneficiary BEN-42 đã được xác minh | Đích có định danh/trạng thái hợp lệ | Bất kỳ actor nào được chuyển tới đó |
| Approval ký/ghi nhận cho digest TX-87/v3 | Phê duyệt **bộ tham số được ràng buộc** | Dùng lại cho TX-88, BEN-99, amount khác |

Trong mô hình RBAC, role là một phần chính sách. ABAC có thể bổ sung hạn mức, ngân sách, loại target, quốc gia, độ mới của payee, rủi ro, thời gian và session assurance. **Deny hoặc Indeterminate từ một điều kiện bắt buộc không được “ghi đè” bằng role rộng**.

## 4. Bộ dữ liệu giao dịch phải được ràng buộc

Một giao dịch nhạy cảm không nên được phê duyệt theo một chuỗi `transactionId` không được đối chiếu nội dung. Nó cần một **canonical intent** do server quản lý:

| Thuộc tính | Ví dụ | Vì sao quan trọng |
|---|---|---|
| **Actor khởi tạo** | `user:an` | Ai đề xuất, SoD/maker-checker và audit |
| **Principal phê duyệt** | `user:mai` | Ai có quyền duyệt bộ tham số |
| **Action** | `transfer:approve` | Không dùng quyền đọc hoặc sửa nhãn để duyệt |
| **Tenant** | `alpha` | Không mượn role/hạn mức ở tenant beta |
| **Source** | `SRC-7` | Account/cost center được phép ghi nợ |
| **Target** | `BEN-42` | Beneficiary được chọn từ nguồn tin cậy |
| **Target identity/version** | `bankAccountFingerprint=A9, beneficiaryVersion=3` | Chặn sửa account dưới cùng beneficiary ID |
| **Amount/currency** | `150000000 VND` | Không đổi số tiền hoặc đồng tiền sau approval |
| **Purpose/reference** | `invoice INV-100` | Ràng buộc tới nghiệp vụ/đối tượng nguồn khi policy yêu cầu |
| **Policy/approval revision** | `payments-v7` | Biết quyết định được đánh giá theo quy tắc nào |
| **Expiry/nonce/idempotency** | `expiresAt, intentId` | Chặn replay và xác nhận quá hạn |
| **Transaction version** | `intentVersion=1` | Mọi thay đổi có thể làm mất hiệu lực approvals |

**Canonical** nghĩa là server xác định cách biểu diễn duy nhất của dữ liệu quan trọng và so sánh trên dữ liệu có nguồn gốc tin cậy. Ví dụ **đồng tiền** cần mã xác định và **số tiền** dùng đơn vị nhỏ nhất hoặc kiểu decimal an toàn, không float tự do; **ngân hàng/tài khoản** cần một định danh đã được chuẩn hóa, không chỉ display name. Các trường ảnh hưởng hành động phải có trong đối tượng được phê duyệt hoặc được xử lý bằng policy riêng.

### Nhãn hiển thị không phải identity của target

Tên `Minh An` có thể trùng, Unicode có thể dùng ký tự nhìn giống nhau, hoặc tài khoản có thể được thay sau khi add payee. UI hiển thị tên thân thiện **để người dùng nhận diện**, nhưng server cần bind authorization vào định danh target canonical/version và thông tin có ý nghĩa như destination account fingerprint, bank identifier hoặc payout instrument token. Không xây fingerprint từ một chuỗi user-supplied tùy ý rồi xem đó là bằng chứng đã xác minh tài khoản.

## 5. Các kiểu tấn công thay transaction target

| Kiểu sai lệch | Ví dụ | Lỗ hổng gốc |
|---|---|---|
| **Parameter tampering** | Gửi `targetId=BEN-99` khi UI hiển thị BEN-42 | Server tin target trong body/URL mà không bind approval |
| **Target substitution** | Đổi số tài khoản của BEN-42 sau khi ký duyệt | Chỉ bind beneficiary ID, bỏ version/account |
| **Confused deputy** | Payment worker có credential rộng thực thi target do service khác gợi ý | Service identity bị dùng thay quyền nghiệp vụ |
| **BOLA/IDOR** | Biết `BEN-99` của tenant khác rồi tham chiếu | Thiếu kiểm object/tenant scope |
| **Mass assignment** | Update `approvedTargetId`/`amount` bằng PATCH chung | Không tách field/action được phép cập nhật |
| **TOCTOU** | Target v3 được duyệt, v4 được đọc khi commit | Thiếu version/snapshot/predicate ở điểm thực thi |
| **Replay** | Dùng lại challenge/approval cho lệnh mới | Không bind intent ID/nonce/TTL hoặc không đánh dấu used |
| **Race / double submit** | Hai worker chuyển cùng intent | Idempotency/atomic terminal state thiếu |
| **UI deception** | Người dùng thấy nhãn A nhưng server thực hiện B | Confirmation display không gắn với dữ liệu server sẽ chạy |
| **Unsafe redirect/destination** | Dữ liệu export gửi tới URL attacker | Chưa validate target/outbound policy/tenant |
| **Role spoofing** | Payload có `approverRole=admin` | Không lấy entitlement từ PIP tin cậy |
| **Tenant swap** | Actor có approve@alpha, target thuộc beta | Áp permission sai tenant |

**Không thể vá các lỗi này chỉ bằng cách ẩn nút hoặc thêm MFA chung.** Phải thiết kế từng quyết định theo **transaction target thật và các tham số bảo mật** tại server.

## 6. Mô hình Subject – Action – Resource – Context

Một policy ví dụ cho phê duyệt chuyển tiền:

```text
Subject: user:mai, active, membership alpha,
         permissions transfer:approve@alpha, assignment/cost-center

Action:  transfer:approve  (do use case server chọn)

Resource:
  intent TX-87 / version=1
  source SRC-7 / tenant=alpha
  beneficiary BEN-42 / tenant=alpha / version=3
  account fingerprint=A9
  amountMinor=150000000, currency=VND

Context:
  trusted actor, policyVersion, recent assurance,
  dual-approval requirements, risk tier, expiry, time,
  originatorId != approverId, approval state

Permit khi:
  actor đã xác thực và active
  AND có permission transfer:approve tại alpha
  AND source thuộc alpha và actor được phép duyệt source
  AND target canonical thuộc phạm vi được phép, verified & active
  AND beneficiary version/fingerprint khớp intent
  AND amount/currency nằm trong hạn mức/phạm vi
  AND creator != approver (nếu maker-checker)
  AND assurance/approval workflow/risk controls thỏa
  AND intent chưa hết hạn, chưa bị thay, chưa applied/cancelled
  AND mọi quyết định bắt buộc đều Permit
```

**Permit của PDP** là kết quả đánh giá từ facts tin cậy. Nếu PIP không tải được trạng thái beneficiary, service không được mặc định target đang active. Nếu chưa có MFA mới nhưng policy cho phép step-up, handler có thể trả `StepUpRequired`, **không thực thi giao dịch trước**.

### Thẩm quyền của actor và tính hợp lệ của target là hai chiều độc lập

Một approver hợp lệ có thể chọn một beneficiary hợp lệ, nhưng **cặp actor–target** vẫn có thể không được phép (không cùng scope/cost center, target vừa đổi, phải kiểm soát ngoại lệ). Ví dụ:

- Alice được duyệt đơn hàng của cost center CC-1, không được duyệt payout sang beneficiary của CC-7.
- Beneficiary BEN-42 đã xác minh nhưng mới đổi ngân hàng; chỉ có thể dùng khi hết khoảng chờ hoặc có phê duyệt kép.
- Source SRC-7 thuộc alpha, target là đối tác bên ngoài được whitelist; khác tenant không tự cho phép hay từ chối mọi giao dịch đối ngoại, mà phải theo **policy về beneficiary và loại giao dịch**. Đối với một **internal target resource** thuộc beta, cần kiểm cross-tenant rõ.
- Một tài khoản đích ở quốc gia/vùng bị hạn chế theo compliance policy phải qua quyết định chuyên biệt, không bypass bằng `payment_approver`.

Không nên mô tả mọi giao dịch đối ngoại là “target.tenantId phải bằng source.tenantId”: tài khoản người nhận của ngân hàng bên ngoài không nhất thiết thuộc hệ thống tenant. **Điều bắt buộc là record beneficiary và quyền quản lý/đề xuất target phải thuộc scope tenant hợp lệ**, còn tính hợp lệ của tài khoản nhận thực do policy thanh toán quy định.

## 7. Lifecycle của giao dịch rủi ro cao

```mermaid
stateDiagram-v2
    [*] --> draft: Tạo draft server-side
    draft --> pending_confirmation: Resolve target, validate facts, freeze intent
    pending_confirmation --> pending_approvals: Actor xác nhận đúng intent
    pending_approvals --> authorized: Có đủ approvals hợp lệ cho cùng version
    authorized --> executing: Worker claim / recheck & lock
    executing --> applied: External/internal execution đã xác nhận theo contract
    executing --> failed: Không được apply / conflict / rejected
    draft --> cancelled: Hủy
    pending_confirmation --> cancelled: Hủy / hết hạn
    pending_approvals --> cancelled: Hủy / hết hạn
    authorized --> cancelled: Hủy trước execution theo policy
    applied --> [*]
    failed --> [*]
    cancelled --> [*]
```

Đây là một **state machine mẫu**, không mặc định tất cả sản phẩm phải có các trạng thái này. Có hệ thống tách `executing` thành `submitted_to_provider`, `settled` và `failed_provider`; đó là cần thiết nếu một payment gateway trả trạng thái bất đồng bộ. Điểm bảo mật là **không đi từ draft sang applied chỉ vì client gửi `approved=true`**, và mọi chuyển trạng thái phải có action/principal phù hợp.

### Draft và approved intent không được dùng chung lối sửa

**Draft** có thể được chỉnh target/amount theo `transfer:update_draft` nếu user có quyền. Khi người dùng xác nhận, server tạo một **snapshot frozen** hoặc tăng version rồi đóng sửa những trường đã phê duyệt. Nếu cần sửa sau đó, phải:

1. Tạo intent/version mới (hoặc quay về draft có audit).
2. Hủy/đánh dấu obsolete tất cả confirmation và approvals ràng buộc version cũ.
3. Đánh giá lại source, target, amount, currency và risk/assurance.
4. Yêu cầu xác nhận/phê duyệt mới khi policy bắt buộc.

Không giữ cờ `approved=true` khi thay beneficiary. Một approval không thể di chuyển từ `BEN-42` sang `BEN-99` bằng thao tác cập nhật record.

## 8. PEP – PDP – PIP – PAP trong xác nhận transaction target

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Approver
    participant A as Transfer API / PEP
    participant I as PIP: Identity + Source + Beneficiary
    participant P as PDP
    participant DB as Transfer DB + Approval Store
    participant W as Execution Worker / PEP
    participant X as Payment Provider
    U->>A: Create transfer / targetId=BEN-42
    A->>I: Authn actor; resolve source & beneficiary canonical
    I-->>A: Actor/tenant/source/target/version
    A->>P: CanCreateTransfer(actor, exact parameters)?
    P-->>A: Permit / Deny / Indeterminate
    A->>DB: Save immutable intent & target snapshot
    A-->>U: Show source, target account, amount, currency
    U->>A: Confirm intent ID/version + step-up evidence
    A->>DB: Load frozen intent, verify confirmation binding
    A->>I: Refresh actor, source/target and risk attributes
    A->>P: CanConfirm(exact intent, actor, context)?
    P-->>A: Permit + required obligations
    A->>DB: Atomic confirmation/approval for intent version
    A-->>U: Queued / awaiting approvals
    DB-->>W: Trusted outbox command reference
    W->>DB: Lock intent, reload exact target snapshot
    W->>I: Verify current authority, target and source state
    W->>P: CanExecute(exact frozen intent)?
    P-->>W: Permit / Deny / Indeterminate
    alt Permit + binding unchanged
        W->>DB: Idempotent transition and debit/reservation
        W->>X: Exact authorized destination and amount
        X-->>W: Accepted / pending / failed with provider ID
        W->>DB: Reconcile outcome and audit
    else No valid Permit
        W->>DB: Reject/park, no transfer effect
    end
```

**PEP** có ít nhất hai vị trí: API tiếp nhận/phê duyệt và worker thực thi. **PDP** quyết định có thể tạo/duyệt/thực thi chính bộ tham số đó hay không. **PIP** cung cấp identity, membership, quyền nguồn, beneficiary verification, target fingerprint/version, hạn mức/risk và trạng thái. **PAP** quản lý permission catalog, ngưỡng phê duyệt, chính sách target mới và phân tách nhiệm vụ.

Gateway có thể xác thực token hoặc chặn coarse scope `transfers:write`, nhưng service giữ **bằng chứng đích cuối cùng được sử dụng**. Một worker có service credential gọi provider không được tự bỏ qua target check do API đã trả `202 Accepted` trước đó.

### Mỗi action có permission khác nhau

| Action canonical | Ý nghĩa | Kiểm tra đặc thù |
|---|---|---|
| `beneficiary:create` | Đăng ký người hưởng | Identity/tenant, verification, risk controls |
| `beneficiary:update` | Đổi thông tin đích | Quyền mạnh, có thể cần dual control và invalidation |
| `transfer:create` | Đề xuất transfer intent | Source scope, target allowed, amount/currency |
| `transfer:confirm` | Người khởi tạo xác nhận chi tiết | Exact intent binding, assurance và TTL |
| `transfer:approve` | Approver chấp thuận intent | Maker-checker, limit, target/amount binding |
| `transfer:execute` | Workload thực thi transfer đã đủ điều kiện | System identity + proof/intent, idempotency |
| `transfer:cancel` | Hủy intent còn hủy được | Actor/role, lifecycle state, provider status |
| `transfer:view` | Xem trạng thái | Owner/tenant/field-level và metadata policy |

**Không dùng `transfer:create` như quyền tự execute**. Admin có quyền sửa beneficiary cũng không tự được approve tất cả transfer dùng beneficiary đó; ngược lại, approver không được ngầm đổi destination sau xác nhận.

## 9. Canonical target: Đích phải được resolve từ nguồn có thẩm quyền

Một client có thể gửi `beneficiaryId=BEN-42`, nhưng server phải đọc dữ liệu đích từ kho được kiểm soát:

```text
Proposed targetId
  → validate format
  → SELECT beneficiary trong scope tenant/principal
  → kiểm active/verified/blocked, verification age, ownership
  → resolve bank/account/instrument token theo nguồn có thẩm quyền
  → lấy immutable destination snapshot + beneficiary version
  → tính binding/hash do server thực hiện trên encoding canonical
  → lưu transfer intent và thông tin để hiển thị cho approver
```

Điều cần tránh:

- **Không** coi `displayName` hay tên payee client cung cấp là định danh pháp lý/tài khoản đích.
- **Không** so tên ngân hàng tự do nhưng bỏ bank identifier khi xác nhận.
- **Không** dùng chuỗi `"00123"` và `"123"` thay thế nhau nếu không có quy tắc chuẩn hóa **của hệ thống thanh toán/định danh đó**. Số tài khoản thường không phải số nguyên; phải giữ leading zeros.
- **Không** dùng `toLowerCase` hay bỏ toàn bộ dấu câu trên tài khoản/địa chỉ mà không có đặc tả canonical hóa; có thể tạo collision hoặc đổi nghĩa.
- **Không** cho người dùng sửa trực tiếp account identifier trong `PATCH /transfers/:id` nếu target phải đến từ beneficiary registry.
- **Không** sử dụng alias dễ đổi (email, nickname, QR label, contact name) như một identity target bất biến khi backend không có bước resolve/version.

### Target record có thể thay đổi dưới cùng ID

Giả sử `BEN-42` ở version 3 có `bank=B1` và account fingerprint `A9`. Sau approval, quản trị viên cập nhật thành version 4 với fingerprint `B8`. Worker phải **phát hiện** sự thay đổi. Các phương án đúng tùy nghiệp vụ:

1. **Fail và yêu cầu phê duyệt lại:** an toàn khi điều kiện mới chưa được ai xác nhận.
2. **Dùng snapshot cũ** chỉ khi chính sách/payment provider cho phép và snapshot vẫn hợp lệ, có kiểm nguồn, revoke/expiry và provenance đầy đủ; không mặc định dùng đích cũ nếu beneficiary bị block.
3. **Re-verify/rebind**, phát hành intent mới và lấy đủ approvals mới.

Không được chọn ngầm “version mới nhất” vì như vậy chuyển tiền sang target mà người duyệt **chưa nhìn thấy**.

## 10. Confirmation và step-up phải gắn với đích cụ thể

Một thao tác rủi ro cao có thể yêu cầu người dùng xem lại:

```text
Nguồn: Công ty Alpha / SRC-7
Người hưởng: Minh An (beneficiary BEN-42, verified v3)
Ngân hàng: B1
Tài khoản đích: **** 4821
Số tiền: 150.000.000 VND
Phí: theo chính sách đã công bố, nếu ảnh hưởng tổng ghi nợ
Mã giao dịch: TX-87 / version 1
Hạn xác nhận: 5 phút
```

Đây là **màn hình confirmation**, không chỉ một nút `Confirm` bên cạnh role hợp lệ. Những trường **ảnh hưởng target/giá trị giao dịch** phải đến từ **snapshot server-side giống snapshot dùng lúc authorization**; nếu UI và backend dùng hai nguồn khác nhau, user có thể xác nhận A nhưng worker thực hiện B.

### Step-up có vai trò gì?

Step-up có thể yêu cầu xác thực mạnh hơn tại thời điểm rủi ro: mật khẩu lại, MFA mới, WebAuthn/passkey, kiểm tra thiết bị hoặc approval bởi một actor khác. Nhưng:

**Một lần MFA thành công không đồng nghĩa đã xác thực đúng transaction target.** Nếu challenge/approval chỉ nói `"đăng nhập thành công"` mà không gắn với intent ID, target, amount và version, attacker có thể dùng cùng một sự kiện MFA để phê duyệt một giao dịch khác.

### Ràng buộc confirmation vào snapshot

Một thiết kế cấp cao:

```text
serverCanonicalPayload = canonicalEncode(
  intentId, intentVersion,
  actorOrApproverId, tenantId,
  sourceAccountId,
  destinationInstrumentFingerprint, beneficiaryVersion,
  amountMinor, currency,
  approvedFees/constraints nếu có,
  action, expiresAt, nonce
)
bindingDigest = SHA-256(serverCanonicalPayload)

confirmationChallenge = server-issued(
  exact bindingDigest,
  expected actor/approver, action, audience, TTL, nonce
)
```

Server lưu **challenge một lần dùng**, xác minh identity, expiry, nonce, audience, digest và intent state. Bất cứ thay đổi target/amount/source/tenant/role khác nào làm binding thay đổi đều **không được tái sử dụng confirmation**. Đừng tự chọn một kiểu serialize như `JSON.stringify(object)` rồi coi canonical nếu thứ tự key, Unicode, kiểu number hay biểu diễn được xử lý khác nhau giữa các bên; cần định nghĩa canonicalization/codec rõ và test bằng known vectors.

### Giới hạn quan trọng của WebAuthn/passkey

Một WebAuthn assertion chứng minh authenticator đã đáp ứng **một challenge** dưới chính sách xác thực áp dụng; **authenticator tiêu chuẩn không tự hiển thị hay kiểm chứng** số tài khoản và số tiền của giao dịch. Đưa digest vào challenge có thể giúp **server ràng buộc sự kiện xác thực với intent**, nhưng **không tự chứng minh** người dùng đã xem đúng đích trên một kênh tin cậy. Nếu nội dung confirmation trên trình duyệt bị giả mạo bởi malware, người dùng có thể nhìn A trong khi challenge được tạo cho B.

Với yêu cầu xác nhận đích mạnh, cần cân nhắc **trusted display/out-of-band transaction details**, cơ chế xác thực độc lập hiển thị đích/amount có ràng buộc mật mã, xác thực lại trên thiết bị đáng tin hoặc dual approval theo risk policy. Không gọi một màn hình frontend và một challenge chung là “transaction signing” đã được bảo đảm về ý chí người dùng.

### Trải nghiệm người duyệt hỗ trợ bảo mật thế nào?

- Hiển thị **tên người hưởng đã xác minh, định danh ngân hàng và các chữ số tài khoản đủ phân biệt** trong phạm vi cho phép; không chỉ hiển thị nickname.
- Nêu rõ **điểm thay đổi** so với beneficiary gần nhất: mới tạo, vừa sửa tài khoản, thay ngân hàng, tăng amount, thay currency.
- Khi target/amount thay đổi trong lúc modal confirmation đang mở, **hủy confirmation cũ và tải snapshot mới**; không chỉ cập nhật text mà giữ approval.
- Đánh dấu amount/currency/fees/risk tier rõ ràng và có deadline; không che điều kiện quan trọng trong link phụ.
- Không gửi toàn bộ số tài khoản, OTP, access token hay challenge secret vào analytics/log/URL.

## 11. Policy cho beneficiary mới hoặc vừa đổi

Target **mới** hoặc **mới đổi thông tin thanh toán** thường rủi ro hơn target đã dùng lâu. Điều này không nên chỉ là một nhãn UI; policy có thể yêu cầu:

| Trạng thái target | Chính sách minh họa |
|---|---|
| Verified, active, không đổi lâu | Được dùng nếu permission/source/amount và approval hợp lệ |
| Vừa tạo | Hạn mức thấp hơn, step-up hoặc dual control |
| Vừa đổi account/bank | Invalidate approvals cũ, chờ thời gian kiểm soát hoặc tái xác minh |
| Bị block/đã xóa | Deny ngay cả khi intent đã từng được approve |
| Chưa verified | Deny hoặc quy trình xác minh riêng; không tự coi là đã verified |
| Ownership/tenant beneficiary không khớp scope | Deny tham chiếu registry trái quyền |
| External destination có risk tier cao | Approval bổ sung hoặc workflow kiểm tra theo policy |

**Không có ngưỡng số tiền hay khoảng chờ phổ quát**; chúng phải do product/security/risk/compliance policy của tổ chức xác định và version hóa. Không hardcode quy tắc `amount > 1000000` mà không quan tâm currency, source account, jurisdiction và hạn mức đã được phê duyệt.

### Tạo beneficiary và sử dụng beneficiary là hai quyền khác nhau

`beneficiary:create` cho phép đề xuất một đích mới, nhưng không có nghĩa người tạo **được lập tức chuyển tiền** tới đích đó. Có thể cần quy trình xác minh quyền sở hữu, chống sửa thông tin, kiểm tra rủi ro hoặc approver độc lập. Khi target được đổi, ứng dụng phải tìm các pending intents/approvals phụ thuộc và vô hiệu hóa hoặc đưa chúng vào trạng thái review theo hợp đồng.

## 12. Maker–checker và multi-party approval phải dùng cùng target binding

Một quy trình có thể cần **hai phê duyệt độc lập**, nhất là khoản lớn hoặc target mới. Lỗi tinh vi: Approver A duyệt `TX-87/BEN-42`, approver B duyệt **một version khác** của TX-87, còn service chỉ đếm `COUNT(approval)=2` theo transaction ID và cho thực thi.

**Đúng:** Mỗi approval gắn **intent ID + immutable version/digest**, approver identity, role/tenant, decision, assurance, TTL, policy version và phạm vi. Tại execution, chỉ đếm những approval **hợp lệ cho cùng digest/version** và thỏa separation of duties. Một approval đã ký cho `BEN-42/A9` không thể cộng với approval cho `BEN-99/B8`.

```text
TX-87 version 1 → hash H1 → Approver A approves H1
                     │
                     └─ Target changes → version 2 → hash H2

Execution of version 2:
  approvals for H1: INELIGIBLE
  approvals for H2: need required count and independence
```

Với maker-checker, `createdById != approvedById` là điều kiện cần nếu policy cấm tự phê duyệt; nhưng còn phải kiểm **independent approval group**, approver đang active và chưa mất quyền, không đếm một người duyệt hai lần hoặc một delegated identity được dùng để mạo danh người duyệt thứ hai. Các nghĩa vụ này phải được kiểm ở **service PEP**, không chỉ tính số chữ ký trong UI.

## 13. Target trong API phải được bind theo use case, không theo request tự do

Một HTTP request nguy hiểm:

```http
POST /transfers/TX-87/execute
Content-Type: application/json

{
  "targetId": "BEN-99",
  "amountMinor": 300000000,
  "currency": "VND",
  "approved": true,
  "approverId": "user:ceo"
}
```

**Không được nhận** `targetId`, `amountMinor` hoặc `approverId` từ request execute làm nguồn sự thật nếu lệnh chỉ được phê duyệt cho TX-87 ban đầu. Khi thực thi:

1. Xác thực caller và canonical action `transfer:execute`.
2. Load **TX-87** từ server-side intent store, trong scope tenant.
3. Xác minh trạng thái đủ approvals, digest/version, expiry, source/target hiện hành và role/grant.
4. Chỉ dùng **source/target/amount/currency từ intent đã xác minh**, không dùng bản ghi bị client gửi lại.
5. Đảm bảo idempotency và conditional state transition trước khi gọi provider.

Client có thể dùng request `POST /transfers/TX-87/confirm` với **nonce/challenge response đã kiểm** và ID, version. Nếu gửi thêm target snapshot để UI đối chiếu, server chỉ so sánh với snapshot authoritative; không tự **thay thế** mục tiêu bằng dữ liệu client.

### Route alias và GraphQL/queue

`POST /transfers/execute`, `Mutation.executeTransfer`, gRPC `Payment.Execute` và queue command `transfer.execute.requested` có thể tạo **cùng side effect**. Nếu một đường check đầy đủ target còn đường khác chỉ check role hoặc service identity, authorization vẫn lỗi. Phải dùng **một use case/service PEP** hoặc cơ chế có policy tương đương, không để controller-specific guard trở thành lối bảo vệ duy nhất.

## 14. TypeScript: Mô hình intent, target và actor có thẩm quyền

Ta thiết kế một ví dụ với **VND**, một source account và beneficiary trong registry của tenant, target phải **verified/active**, người phê duyệt không phải người tạo và hạn mức từ entitlement PIP. Các kiểu sau minh họa hợp đồng; trong production cần **runtime validation** cho JSON, database và các nguồn từ service khác.

### 14.1. Những dữ kiện chính

```ts
type TransferAction =
  | "transfer:create"
  | "transfer:confirm"
  | "transfer:approve"
  | "transfer:execute";

type TransferStatus =
  | "pending_confirmation"
  | "pending_approvals"
  | "authorized"
  | "executing"
  | "submitted_to_provider"
  | "applied"
  | "rejected"
  | "cancelled";

type ActorFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<
    Record<string, readonly TransferAction[]>
  >;
  approvableSourceIdsByTenant: Readonly<
    Record<string, readonly string[]>
  >;
  // Ví dụ chỉ VND; hệ thống nhiều currency cần bảng theo currency.
  approvalLimitVndMinorByTenant: Readonly<Record<string, number>>;
}>;

type VerifiedRequestContext = Readonly<{
  actorId: string;
  tenantId: string;       // server-side verified membership/context
  sessionValid: boolean;
  mfaVerifiedAtMs?: number;
  nowMs: number;
  requestId: string;
}>;

type SourceAccount = Readonly<{
  id: string;
  tenantId: string;
  status: "active" | "blocked" | "closed";
  currency: "VND";
  version: number;
  costCenterId: string;
}>;

type Beneficiary = Readonly<{
  id: string;
  tenantId: string;      // tenant sở hữu record registry
  status: "verified" | "pending" | "blocked";
  bankId: string;
  // Fingerprint ổn định do trusted payment registry sinh.
  instrumentFingerprint: string;
  version: number;
  changedAtMs: number;
  displayName: string;
  maskedAccount: string;
}>;

type TransferIntent = Readonly<{
  id: string;
  version: number;
  tenantId: string;
  initiatedById: string;
  sourceId: string;
  sourceVersion: number;
  beneficiaryId: string;
  beneficiaryVersion: number;
  beneficiaryFingerprint: string;
  bankId: string;
  amountMinor: number;
  currency: "VND";
  bindingDigest: string;     // do server canonical encoder/hash tạo
  expiresAtMs: number;
  policyVersion: string;
  status: TransferStatus;
}>;

type Decision = Readonly<{
  effect: "Permit" | "Deny" | "Indeterminate" | "StepUpRequired";
  reason: string;
}>;

const permit = (reason: string): Decision =>
  ({ effect: "Permit", reason });
const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const uncertain = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const requireStepUp = (reason: string): Decision =>
  ({ effect: "StepUpRequired", reason });

const APPROVAL_MFA_WINDOW_MS = 5 * 60_000;

function hasRecentMfa(ctx: VerifiedRequestContext): boolean {
  const verifiedAt = ctx.mfaVerifiedAtMs;
  return typeof verifiedAt === "number" &&
    Number.isFinite(ctx.nowMs) && Number.isFinite(verifiedAt) &&
    verifiedAt <= ctx.nowMs &&
    ctx.nowMs - verifiedAt <= APPROVAL_MFA_WINDOW_MS;
}
```

`instrumentFingerprint` không phải số tài khoản thô và không phải secret/tài khoản do client tự tính. Nếu dùng hash làm fingerprint, cần chuẩn hóa đúng định danh ngân hàng và account theo hợp đồng, chọn cơ chế xử lý dữ liệu nhạy cảm phù hợp (có thể là token tham chiếu do vault cấp, hoặc keyed fingerprint), đồng thời bảo vệ cả metadata vì fingerprint có thể dùng liên kết tài khoản. Không dùng hash hiển thị để **xác minh người hưởng** nếu chưa có registry authority.

### 14.2. Vì sao lưu version và fingerprint?

Giả sử backend chỉ lưu `beneficiaryId`. Một operator có quyền `beneficiary:update` đổi `BEN-42` từ account A sang B, giữ nguyên ID. Nếu worker lookup BEN-42 **mới nhất** và sử dụng B, approval A đã bị biến thành approval B. `beneficiaryVersion + instrumentFingerprint + bankId` tạo một bộ **binding** để so sánh với snapshot đã được xác nhận.

`sourceVersion` có thể cần khi source account permission, trạng thái hoặc owner/tenant thay đổi; chỉ dựa vào version source không thay thế permission hiện hành ở entitlement service. `policyVersion` giúp phát hiện approval được tạo dưới policy cũ cần xem xét lại, nhưng **policy migration/revalidation** phải có quy tắc rõ, không tự coi mọi version cũ là Permit.

## 15. TypeScript: Policy phê duyệt đúng transaction target

### 15.1. Kiểm tra toàn bộ thuộc tính bắt buộc

```ts
function decideApproveTransfer(
  actor: ActorFacts,
  ctx: VerifiedRequestContext,
  source: SourceAccount,
  target: Beneficiary,
  intent: TransferIntent,
): Decision {
  // Demo validation: adapter production còn phải kiểm schema đầy đủ,
  // tham số, money/currency và trust provenance từng nguồn dữ kiện.
  if (!actor.id || !ctx.actorId || !ctx.tenantId ||
      !source.id || !target.id || !intent.id ||
      !intent.initiatedById || !intent.bindingDigest ||
      !target.instrumentFingerprint || !target.bankId ||
      !Array.isArray(actor.memberTenantIds) ||
      !Number.isFinite(ctx.nowMs) ||
      !Number.isFinite(intent.expiresAtMs) ||
      !Number.isSafeInteger(intent.amountMinor) ||
      intent.amountMinor <= 0 ||
      !Number.isSafeInteger(intent.version) || intent.version < 1 ||
      !Number.isSafeInteger(source.version) || source.version < 1 ||
      !Number.isSafeInteger(target.version) || target.version < 1)
    return uncertain("required_attribute_invalid");

  if (!ctx.sessionValid || !actor.active ||
      actor.id !== ctx.actorId)
    return deny("actor_or_session_invalid");

  if (!actor.memberTenantIds.includes(ctx.tenantId) ||
      intent.tenantId !== ctx.tenantId ||
      source.tenantId !== ctx.tenantId ||
      target.tenantId !== ctx.tenantId)
    return deny("tenant_or_registry_scope_mismatch");

  const permissions = actor.permissionsByTenant[ctx.tenantId];
  const sourceScope =
    actor.approvableSourceIdsByTenant[ctx.tenantId];
  const limit =
    actor.approvalLimitVndMinorByTenant[ctx.tenantId];
  if (!Array.isArray(permissions) || !Array.isArray(sourceScope) ||
      !Number.isSafeInteger(limit) || limit <= 0)
    return uncertain("entitlement_or_limit_unavailable");

  if (!permissions.includes("transfer:approve"))
    return deny("function_permission_missing");
  if (!sourceScope.includes(source.id))
    return deny("source_not_in_approval_scope");
  if (actor.id === intent.initiatedById)
    return deny("maker_checker_violation");

  if (source.status !== "active" ||
      intent.sourceId !== source.id ||
      intent.sourceVersion !== source.version ||
      source.currency !== intent.currency)
    return deny("source_binding_or_state_changed");

  if (target.status !== "verified" ||
      intent.beneficiaryId !== target.id ||
      intent.beneficiaryVersion !== target.version ||
      intent.beneficiaryFingerprint !==
        target.instrumentFingerprint ||
      intent.bankId !== target.bankId)
    return deny("transaction_target_changed_or_blocked");

  if (intent.currency !== "VND" ||
      intent.amountMinor > limit)
    return deny("currency_or_amount_not_authorized");

  if (intent.status !== "pending_approvals" ||
      ctx.nowMs >= intent.expiresAtMs)
    return deny("intent_not_approvable");

  if (!hasRecentMfa(ctx))
    return requireStepUp("fresh_assurance_required");

  return permit("exact_target_approval_conditions_satisfied");
}
```

**Hàm này chỉ trả điều kiện cho phép cấp một approval cho intent**, chưa chứng minh actor đã ký một challenge được ràng buộc với digest. PEP phải kiểm **approval proof** riêng (mục 16), và database phải lưu approval **theo đúng intent/version/digest** trong transaction (mục 19).

Ngoài ra, bản demo cố ý đơn giản hóa **source authorization** thành danh sách source ID mà approver được phép duyệt. Sản phẩm thực phải có limits theo currency, cost center, source owner, risk, beneficiary lifecycle, tổng hạn mức theo ngày, phân tách nhiệm vụ, trạng thái AML/compliance, approval count và obligational checks theo policy. Nếu một attribute bắt buộc thiếu hoặc PIP không phản hồi, không chuyển thành Permit.

### 15.2. Tạo intent khác với approve intent

`transfer:create` cho phép đề xuất một giao dịch; nó không tự chứng minh người tạo được approve. Service tạo intent phải **tự resolve** source và beneficiary canonical từ DB/PIP, validate amount/currency, kiểm tenant/source scope của creator và ghi snapshot đã freeze. Sau đó người tạo và các approver thực hiện các action riêng.

```ts
// Pseudocode: trusted context do middleware tạo, input client bị giới hạn.
async function createTransfer(req: HttpRequest) {
  const ctx = await requireVerifiedRequestContext(req);
  const amount = parseSafeMoneyMinor(req.body.amountMinor);
  const sourceId = parseSourceId(req.body.sourceId);
  const beneficiaryId = parseBeneficiaryId(req.body.beneficiaryId);
  if (!amount || !sourceId || !beneficiaryId)
    return invalidRequest();

  const actor = await subjectPip.loadCurrent(ctx.actorId);
  const source = await sourceStore.loadForTenant(
    sourceId, ctx.tenantId,
  );
  const beneficiary = await beneficiaryRegistry.loadForTenant(
    beneficiaryId, ctx.tenantId,
  );
  if (!actor || !source || !beneficiary)
    return notFoundOrDenied();

  const decision = await canCreateExactTransfer({
    actor, ctx, source, beneficiary,
    amountMinor: amount, currency: "VND",
  });
  if (decision.effect !== "Permit")
    return mapDenyOrStepUp(decision);

  // Server tạo transaction intent, binding digest,
  // snapshot đích và state pending_confirmation.
  const intent = await transferIntents.createFrozen({
    createdById: actor.id, tenantId: ctx.tenantId,
    source, beneficiary, amountMinor: amount, currency: "VND",
    expectedPolicyVersion: await policyVersionFromTrustedAuthority(),
  });
  return created({ intentId: intent.id, version: intent.version });
}
```

Code trên là **pseudocode**: các helper như `canCreateExactTransfer`, `policyVersionFromTrustedAuthority` và `createFrozen` phải có implementation riêng, validation và transaction/idempotency thực. Trong hệ thống thật, policy version nên lấy từ PDP/PAP metadata của **quyết định đã dùng**, không gọi một nguồn có thể đổi version độc lập giữa hai bước rồi gắn nhầm version mới. Bài phân biệt rõ quyết định **create** khác **approve**, để không lạm dụng một permission chung.

## 16. Xác minh confirmation proof mà không tin cờ từ frontend

Một API xác nhận không nên nhận:

```json
{
  "intentId": "TX-87",
  "approverId": "user:mai",
  "amountMinor": 150000000,
  "targetId": "BEN-99",
  "confirmed": true,
  "mfa": "passed"
}
```

Lệnh này thiếu bằng chứng cryptographic/challenge và client tự khai identity, đích và assurance. Một contract an toàn hơn là:

```ts
type VerifiedConfirmationProof = Readonly<{
  actorId: string;
  intentId: string;
  intentVersion: number;
  bindingDigest: string;
  challengeId: string;
  verifiedAtMs: number;
}>;

interface ConfirmationVerifier {
  verifyAndConsume(input: {
    actorId: string;
    intentId: string;
    intentVersion: number;
    challengeResponse: unknown;
  }): Promise<VerifiedConfirmationProof | null>;
}

function bindsExactIntent(
  proof: VerifiedConfirmationProof,
  actorId: string,
  intent: TransferIntent,
): boolean {
  return proof.actorId === actorId &&
    proof.intentId === intent.id &&
    proof.intentVersion === intent.version &&
    proof.bindingDigest === intent.bindingDigest &&
    Number.isFinite(proof.verifiedAtMs);
}
```

`ConfirmationVerifier` là một **trusted security component** phải thực hiện thật: xác minh origin/RP hoặc issuer/audience theo công nghệ chọn, challenge đã phát cho actor và intent đó, cryptographic response, expiry, session/assurance, nonce chưa dùng, và **consume atomically** trước khi trả `VerifiedConfirmationProof`. **Không được tạo `VerifiedConfirmationProof` bằng cast từ JSON của client**. `bindsExactIntent` chỉ kiểm sự tương ứng của một **proof đã được xác minh**, không phải trình xác thực mật mã.

Nếu hệ thống dùng OOB hoặc thiết bị ký có hiển thị thông tin giao dịch, verifier còn phải chứng minh trusted display đã ràng buộc chính nội dung target/amount theo contract. Nếu dùng WebAuthn trên browser thông thường, đừng diễn giải proof thành “người dùng đã nhìn đúng ngân hàng” khi UI không có trusted display.

### Xử lý khi người dùng sửa đích giữa lúc challenge đang mở

```text
T1  Browser hiển thị TX-87 version 1 / BEN-42.
T2  Server phát challenge cho digest H1.
T3  Actor khác sửa beneficiary → BEN-42 version 4.
T4  Người dùng hoàn thành challenge cũ H1.
T5  PEP kiểm beneficiary current vs intent snapshot.
    => Deny/review; không approve destination mới.
```

Ngay cả khi proof khớp H1, **mục tiêu hiện hành phải còn hợp lệ** và policy có thể buộc reissue intent. Không được cập nhật intent digest ở T3 mà vẫn nhận proof H1 bằng fallback.

## 17. Service PEP: Approve được ràng buộc với đúng intent

Một approval handler cần **load intent từ server**, tính lại/đối chiếu binding bằng nguồn đáng tin, kiểm PIP/PDP và consume proof. Thứ tự thực thi có thể tối ưu nhưng phải bảo đảm không commit approval trên một snapshot đã bị thay.

```ts
interface ActorPip {
  loadCurrent(id: string): Promise<ActorFacts | null>;
}

interface PaymentStore {
  loadIntentInTenant(
    id: string, tenantId: string,
  ): Promise<TransferIntent | null>;
  loadSourceInTenant(
    id: string, tenantId: string,
  ): Promise<SourceAccount | null>;
  loadBeneficiaryInTenant(
    id: string, tenantId: string,
  ): Promise<Beneficiary | null>;
  saveApprovalIfUnchanged(input: {
    intent: TransferIntent;
    actorId: string;
    proof: VerifiedConfirmationProof;
    expectedBeneficiaryVersion: number;
    expectedSourceVersion: number;
  }): Promise<"approved" | "stale_or_duplicate">;
}

type ApprovalResult =
  | { kind: "approved" }
  | { kind: "denied" }
  | { kind: "step_up_required" }
  | { kind: "not_found_or_denied" }
  | { kind: "stale_or_duplicate" }
  | { kind: "unavailable" };

class TransferApprovalService {
  constructor(
    private readonly actors: ActorPip,
    private readonly store: PaymentStore,
    private readonly verifier: ConfirmationVerifier,
  ) {}

  async approve(
    ctx: VerifiedRequestContext,
    proposedIntentId: string,
    challengeResponse: unknown,
  ): Promise<ApprovalResult> {
    if (!ctx.sessionValid || !ctx.actorId || !ctx.tenantId ||
        !/^TX-[0-9]{1,12}$/.test(proposedIntentId))
      return { kind: "denied" };

    let intent: TransferIntent | null;
    let actor: ActorFacts | null;
    try {
      [intent, actor] = await Promise.all([
        this.store.loadIntentInTenant(proposedIntentId, ctx.tenantId),
        this.actors.loadCurrent(ctx.actorId),
      ]);
    } catch {
      return { kind: "unavailable" };
    }
    if (!intent || !actor) return { kind: "not_found_or_denied" };

    let source: SourceAccount | null;
    let target: Beneficiary | null;
    try {
      [source, target] = await Promise.all([
        this.store.loadSourceInTenant(intent.sourceId, ctx.tenantId),
        this.store.loadBeneficiaryInTenant(
          intent.beneficiaryId, ctx.tenantId,
        ),
      ]);
    } catch {
      return { kind: "unavailable" };
    }
    if (!source || !target) return { kind: "denied" };

    const decision = decideApproveTransfer(
      actor, ctx, source, target, intent,
    );
    if (decision.effect === "StepUpRequired")
      return { kind: "step_up_required" };
    if (decision.effect !== "Permit")
      return { kind: "denied" };

    // Chỉ verifier tin cậy mới tạo VerifiedConfirmationProof.
    let proof: VerifiedConfirmationProof | null;
    try {
      proof = await this.verifier.verifyAndConsume({
        actorId: ctx.actorId,
        intentId: intent.id,
        intentVersion: intent.version,
        challengeResponse,
      });
    } catch {
      return { kind: "unavailable" };
    }
    if (!proof || !bindsExactIntent(proof, ctx.actorId, intent))
      return { kind: "denied" };

    try {
      // Repository phải kiểm lại intent/status/version/digest,
      // beneficiary/source và độc lập approver trong transaction.
      const outcome = await this.store.saveApprovalIfUnchanged({
        intent, actorId: ctx.actorId, proof,
        expectedBeneficiaryVersion: target.version,
        expectedSourceVersion: source.version,
      });
      return outcome === "approved"
        ? { kind: "approved" }
        : { kind: "stale_or_duplicate" };
    } catch {
      return { kind: "unavailable" };
    }
  }
}
```

**Giới hạn cố ý của ví dụ:** Chưa bao gồm audit, policy risk obligations, approval count, consent UI, issuer verification, provider settlement, entitlement revision và cơ chế gắn source/target state trong DB nếu chúng nằm ở các service khác nhau. Mã thể hiện **hợp đồng bắt buộc** giữa service PEP, verifier và repository, không phải bản cài production hoàn chỉnh.

Quan trọng hơn, việc `verifyAndConsume` xảy ra **trước** transaction ghi approval có thể khiến một challenge đã dùng nhưng save thất bại. Đó là **fail-safe** (user phải phát challenge mới), không phải lý do cho phép tái sử dụng challenge. Có thể thiết kế reservation/atomic consume cùng persistence nếu chung nguồn hoặc dùng idempotent proof log; không đưa một confirmation đã tiêu thụ vào lệnh khác.

## 18. Dữ liệu nào không được client tự quyết định?

| Dữ liệu client có thể gửi | Dữ kiện server phải xác minh |
|---|---|
| `beneficiaryId` | Registry record đúng tenant, status, version, instrument fingerprint |
| `sourceId` | Source account canonical, active, owner/cost center, debit permission |
| `amountMinor/currency` | Parse an toàn, giới hạn, currency/rules, snapshot/version |
| `approval=true` | Chính actor hợp lệ và approval proof gắn đúng digest |
| `approverId` | Từ identity/session đã xác thực, không từ payload |
| `tenantId` | Membership, context đã xác minh và source/registry scope |
| `approvedVersion` | DB intent version, không tin số version do client khai |
| `targetAccountNumber` | Chỉ dùng nếu flow registration có xác minh riêng; không thay beneficiary snapshot |
| `providerPaymentId` | Response/callback provider đã xác thực, bind intent và amount/target |
| `riskLevel` | Từ risk engine/PIP có thẩm quyền |
| `feeOverride` | Pricing/approval policy; nếu làm thay đổi tổng debit, phải nằm trong binding |

Một client hoàn toàn có thể **đề xuất** amount/beneficiary ở bước draft. Nhưng **quyết định được dùng ở bước execute phải lấy từ intent đã đóng và đã được cấp quyền**, không phải thông số mới gửi trong một POST thực thi.

## 19. PostgreSQL: Schema để lưu target binding và approvals

Một cách triển khai là lưu **intent snapshot ở server** và các approval ràng buộc tới **exact version/digest**. SQL dưới đây là schema **minh họa**, chưa bao gồm đầy đủ khóa ngoại, bảng account, mã hóa dữ liệu thanh toán, RLS, encryption-at-rest, retention và các ràng buộc của nhà cung cấp.

```sql
CREATE TABLE payment_beneficiaries (
  id                     TEXT NOT NULL,
  tenant_id              TEXT NOT NULL,
  bank_id                TEXT NOT NULL,
  instrument_fingerprint TEXT NOT NULL,
  status                 TEXT NOT NULL
                           CHECK (status IN ('verified','pending','blocked')),
  version                BIGINT NOT NULL CHECK (version >= 1),
  changed_at             TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE transfer_intents (
  id                       TEXT PRIMARY KEY,
  tenant_id                TEXT NOT NULL,
  initiated_by_id          TEXT NOT NULL,
  source_id                TEXT NOT NULL,
  source_version           BIGINT NOT NULL,
  beneficiary_id           TEXT NOT NULL,
  beneficiary_version      BIGINT NOT NULL,
  beneficiary_fingerprint  TEXT NOT NULL,
  bank_id                  TEXT NOT NULL,
  amount_minor             BIGINT NOT NULL CHECK (amount_minor > 0),
  currency                 CHAR(3) NOT NULL,
  intent_version           BIGINT NOT NULL CHECK (intent_version >= 1),
  binding_digest           TEXT NOT NULL,
  policy_version           TEXT NOT NULL,
  required_approvals       INT NOT NULL CHECK (required_approvals >= 1),
  status                   TEXT NOT NULL
                           CHECK (status IN (
                             'pending_confirmation', 'pending_approvals',
                             'authorized', 'executing',
                             'submitted_to_provider', 'applied',
                             'rejected', 'cancelled'
                           )),
  created_at               TIMESTAMPTZ NOT NULL,
  expires_at               TIMESTAMPTZ NOT NULL,
  idempotency_key          TEXT NOT NULL,
  request_fingerprint      TEXT NOT NULL,
  FOREIGN KEY (tenant_id, beneficiary_id)
    REFERENCES payment_beneficiaries (tenant_id, id),
  UNIQUE (tenant_id, initiated_by_id, idempotency_key),
  CHECK (expires_at > created_at)
);

CREATE TABLE transfer_approvals (
  transfer_id       TEXT NOT NULL
                    REFERENCES transfer_intents (id),
  tenant_id         TEXT NOT NULL,
  intent_version    BIGINT NOT NULL,
  binding_digest    TEXT NOT NULL,
  approver_id       TEXT NOT NULL,
  proof_reference   TEXT NOT NULL UNIQUE,
  policy_version    TEXT NOT NULL,
  approved_at       TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (transfer_id, intent_version, approver_id)
);

CREATE INDEX transfer_approvals_binding_idx
ON transfer_approvals (transfer_id, intent_version, binding_digest);
```

**Lưu ý về schema:** Bảng `transfer_approvals` phải được ghi **chỉ qua service có thẩm quyền**, kiểm đúng `tenant_id` từ intent và chứng cứ proof. Foreign key `transfer_id` một mình không tự ép tenant consistency; một mô hình production có thể thêm composite foreign key và unique constraint tương ứng. `binding_digest` không được coi như mật khẩu hay authorization token tự thân; security đến từ **quá trình tạo/kiểm proof, khóa ghi và quyền DB**, không chỉ từ trường text.

### Intent “immutable” không chỉ là tên cột

Một schema có thể chứa snapshot nhưng nếu runtime DB credential có `UPDATE transfer_intents SET beneficiary_id=...`, tính bất biến vẫn bị phá. Phòng vệ nhiều lớp:

1. Tách permission DB: runtime chỉ được gọi các operation/column theo state machine, không có update tự do mọi field của intent.
2. Kiểm trước và sau trong transaction; nếu target/amount phải đổi, tạo **new intent version** hoặc record mới, không sửa approval đã phát.
3. Cài invariant qua transition functions/trigger phù hợp, audit thay đổi và kiểm source/beneficiary version.
4. Một snapshot bất biến có thể được lưu theo **append-only versions** để truy vết; tránh tự động “cập nhật mới nhất” mà làm sai digest.
5. Tách quyền của service cập nhật beneficiary với service ghi approval và service gọi provider.

**Không lưu raw account number trong message log/outbox** nếu không cần; sử dụng vault/token tham chiếu an toàn và metadata tối thiểu. Tuy nhiên, worker phải có cách lấy **đúng tài khoản đã được authorize**; không chỉ gửi masked account hoặc nickname.

## 20. Atomic approval: Không đếm chữ ký cho transaction version khác

Khi server nhận proof hợp lệ cho TX-87/version 1/digest H1, database cần bảo đảm **intent chưa đổi** và beneficiary/source còn phù hợp:

```sql
BEGIN;

-- Pseudocode SQL: khóa intent và các rows thuộc cùng database.
SELECT t.id, t.tenant_id, t.intent_version, t.binding_digest,
       t.source_id, t.beneficiary_id,
       t.beneficiary_version, t.beneficiary_fingerprint,
       t.status, t.expires_at
FROM transfer_intents AS t
JOIN payment_beneficiaries AS b
  ON b.tenant_id = t.tenant_id AND b.id = t.beneficiary_id
WHERE t.id = :trustedIntentId
  AND t.tenant_id = :verifiedTenantId
  AND t.intent_version = :proofIntentVersion
  AND t.binding_digest = :verifiedProofDigest
  AND t.status = 'pending_approvals'
  AND t.expires_at > CURRENT_TIMESTAMP
  AND b.version = t.beneficiary_version
  AND b.instrument_fingerprint = t.beneficiary_fingerprint
  AND b.bank_id = t.bank_id
  AND b.status = 'verified'
FOR UPDATE OF t
FOR SHARE OF b;

-- Service kiểm có đúng một intent, source hiện hành phù hợp,
-- actor có transfer:approve, không tự duyệt, proof chưa dùng.
-- Nếu bất kỳ check nào thất bại: ROLLBACK.

INSERT INTO transfer_approvals (
  transfer_id, tenant_id, intent_version, binding_digest,
  approver_id, proof_reference, policy_version, approved_at
)
VALUES (
  :trustedIntentId, :verifiedTenantId, :proofIntentVersion,
  :verifiedProofDigest, :verifiedApproverId,
  :verifiedUniqueProofReference, :policyVersion, CURRENT_TIMESTAMP
)
ON CONFLICT DO NOTHING;

-- 0 row do duplicate/proof reused KHÔNG được đếm là approval mới.
-- Chỉ commit khi tất cả condition/invariants hợp lệ.
COMMIT;
```

Đây **không phải script chạy nguyên khối**: các dòng bình luận mô tả nhánh application và source validation, còn tính đúng đắn phụ thuộc kiểm return row count và rollback. Để khóa cả source state trong cùng database, cần truy vấn/lock source row và kiểm version/active/currency; nếu source nằm ở service khác thì **không thể coi một transaction PostgreSQL là atomic với service đó**. Khi source/target ở DB riêng, thiết kế phải có grant/version/consistency window và recheck tại execution.

### Kiểm approval count đúng nghĩa

```sql
SELECT COUNT(DISTINCT a.approver_id) AS matched_approvals
FROM transfer_approvals AS a
JOIN transfer_intents AS t ON t.id = a.transfer_id
WHERE a.transfer_id = :trustedIntentId
  AND a.tenant_id = t.tenant_id
  AND a.intent_version = t.intent_version
  AND a.binding_digest = t.binding_digest
  AND a.policy_version = t.policy_version;
```

Chỉ được kết luận “đủ approvals” khi `matched_approvals >= required_approvals` **và** từng approval còn thỏa policy: approver độc lập, có quyền/grant được công nhận, assurance, proof chưa dùng lại, không phải creator nếu maker-checker cấm, đúng scope/hạn dùng. `COUNT` không tự chứng minh những điều kiện này; một record `approved_at` do client tự insert không thể là approval hợp lệ.

### Thay target khi đang chờ approvals

```text
TX-87 v1, digest H1, beneficiary version 3
  Approval A: H1
  Approval B: chưa có

Beneficiary đổi version 4
  → A không còn phù hợp nếu policy yêu cầu version hiện hành
  → TX-87 phải bị đánh dấu stale/needs_reconfirmation
  → Không lấy Approval A: H1 để duyệt transfer v2/H2
```

Với các update beneficiary trong cùng database, có thể dùng lock/version và trigger/invalidation/outbox để đánh dấu các pending intents cần review. Với data replication/eventual consistency, cần đo độ trễ propagate, không tuyên bố mọi service nhận revoke tức thời chỉ vì row đã đổi.

## 21. Execution: Giao dịch thật phải giữ nguyên target được cấp quyền

Một approval đủ số lượng **chưa phải hành vi chuyển tiền**. Worker có service credential mạnh, vì vậy phải:

1. Xác minh producer/issuer và load **intent ID từ kho authoritative**, không tin `targetAccount`, `currency` hoặc `authorized=true` trong queue payload.
2. Khóa hoặc claim **đúng intent version/digest**, kiểm trạng thái `authorized`, chưa expired/blocked/cancelled.
3. Revalidate source account, beneficiary version/status/fingerprint và policy của hệ thống (theo current authority hoặc bounded grant đã phê duyệt).
4. Đối chiếu số approvals hợp lệ **cho cùng digest**, không trộn version; kiểm SoD, approval expiry và risk obligations.
5. Ghi một transition **idempotent** tới trạng thái `executing`/`ready_to_submit` kèm outbox command có idempotency reference.
6. Chỉ gửi **đúng source, destination instrument token, amount/currency** từ immutable snapshot đến provider; không sử dụng dữ liệu mục tiêu mới nhất chưa phê duyệt.
7. Kiểm response/callback có nguồn đáng tin, bind provider transaction ID, intent ID, amount, currency, destination/reference và trạng thái.
8. Reconcile kết quả trước khi đánh dấu `applied`; một HTTP timeout không chứng minh provider chưa nhận lệnh.

### Chốt giao dịch bằng conditional transition

```sql
-- Sau khi Service PEP đã chứng minh đủ quyền và approvals.
-- Đây là một bước claim/transition, không phải lời gọi provider.
UPDATE transfer_intents AS t
SET status = 'executing'
WHERE t.id = :trustedIntentId
  AND t.tenant_id = :verifiedTenantId
  AND t.intent_version = :verifiedIntentVersion
  AND t.binding_digest = :verifiedBindingDigest
  AND t.status = 'authorized'
  AND t.expires_at > CURRENT_TIMESTAMP
  AND EXISTS (
    SELECT 1
    FROM payment_beneficiaries AS b
    WHERE b.tenant_id = t.tenant_id
      AND b.id = t.beneficiary_id
      AND b.version = t.beneficiary_version
      AND b.instrument_fingerprint = t.beneficiary_fingerprint
      AND b.bank_id = t.bank_id
      AND b.status = 'verified'
  )
RETURNING
  t.id, t.source_id, t.beneficiary_id,
  t.beneficiary_fingerprint, t.bank_id,
  t.amount_minor, t.currency, t.binding_digest;
```

**Cập nhật 0 row không phải thành công.** Kết quả `RETURNING` chỉ chứa dữ liệu đã được ràng buộc, nhưng vẫn phải resolve **đúng payout instrument** từ vault/provider với version/snapshot phù hợp; không lấy tài khoản mới theo beneficiary alias rồi lặng lẽ bỏ qua fingerprint. Nếu target đổi giữa kiểm và claim trên DB khác, cần giao thức kiểm độ mới/lock/reconciliation thích hợp; câu SQL trên chỉ bảo vệ state nó thấy ở database cục bộ.

### Không giữ database transaction mở qua external payment call

Một thiết kế không nên bắt đầu transaction PostgreSQL, khóa nhiều row rồi chờ HTTP từ ngân hàng trong nhiều giây/phút. Thay vào đó:

```text
Transaction A:
  Lock intent + validate target and approvals
  Claim idempotent execution
  Commit durable execution state/outbox

Outbox / Worker:
  Consume exact bound command
  Verify execution lease/current authority per policy
  Call provider với provider idempotency key và exact target

Transaction B:
  Record verified provider outcome
  Transition applied/failed/pending, emit domain event
```

Khoảng giữa A và provider call luôn là một **distributed consistency window**. Với hành động cần revocation gần tuyệt đối, phải thiết kế **execution gate/recheck ngay trước gửi** và giới hạn khoảng trễ; không tuyên bố đạt atomicity xuyên PostgreSQL và provider chỉ bằng outbox.

### Provider idempotency và trạng thái “không biết kết quả”

Provider có thể nhận transfer rồi timeout trước khi trả response. Nếu worker gửi lại một yêu cầu **khác idempotency key**, tiền có thể được chuyển hai lần. Cần dùng cùng một **provider idempotency key** có scope hợp lệ theo provider contract, giữ transaction reference, kiểm kết quả qua reconciliation và đảm bảo duplicate callback không đánh dấu applied hai lần.

Không phải provider nào cũng hỗ trợ exactly-once theo cách giống nhau. Nếu provider thiếu cơ chế idempotency cần thiết, phải dùng hợp đồng reconciliation/hold/manual review phù hợp rủi ro; **không retry mù lệnh chuyển tiền**.

## 22. Khi target hoặc quyền thay đổi: Revalidation và revocation

Hành động rủi ro cao thường kéo dài từ vài giây đến hàng giờ. Trong thời gian đó có thể xảy ra:

```text
T1  Intent TX-87 v1 target BEN-42 v3 được xác nhận.
T2  Approver Mai duyệt digest H1.
T3  Beneficiary BEN-42 bị block do phát hiện gian lận.
T4  Worker nhận outbox command TX-87.
T5  Provider chưa được gọi.
```

Theo policy mẫu **current-target/current-authority**, tại T4/T5 phải **Deny/Park**, không chuyển tiền cho BEN-42 dù approval hợp lệ ở T2. Bằng chứng “đã duyệt đúng đích” không đồng nghĩa **đích vẫn được phép sử dụng hiện nay**.

### Chính sách độ mới cần viết rõ

| Loại thay đổi | Hành vi mẫu trước execution |
|---|---|
| Beneficiary đổi account/bank | Reject intent cũ; rebind và phê duyệt lại |
| Beneficiary bị block/revoked | Reject hoặc hold, không execute |
| Beneficiary thay display name nhưng account không đổi | Policy quyết định có invalidate; không tự coi là account đổi |
| Source account bị đóng/hạn mức mất | Reject/hold; không lấy source khác |
| Actor/approver mất role trước execution | Theo current authority: recheck và Deny; bounded grant: kiểm TTL/revocation |
| Thay amount/currency/fees ảnh hưởng nghĩa vụ | New intent/digest/approval nếu policy yêu cầu |
| Transaction state applied/cancelled | Không apply lần hai hoặc hồi sinh canceled |
| Approval đã hết hạn | Không đếm approval cũ vào authorization hiện hành |
| Risk policy version đổi | Re-evaluate/approve lại hoặc migrate được phê duyệt; không tự Permit |
| Service/broker tạm mất kết nối PIP | Indeterminate, không chuyển tiền |

**Không phải mọi sự kiện về đích đều đòi một hành vi giống nhau.** Ví dụ sửa dấu trong tên hiển thị có thể không thay payment instrument, nhưng với chính sách yêu cầu người hưởng khớp tên tài khoản, đây có thể là thay đổi cần review. Cần phân loại **security-relevant target fields** và version hóa có chủ đích thay vì dựa vào bất kỳ edit nào hoặc ngầm bỏ qua edit nào.

### Revoke sau khi đã gửi provider

Khi provider đã tiếp nhận giao dịch, thu hồi role hoặc block beneficiary **không có nghĩa có thể hủy được chuyển tiền**. Tùy provider/state có thể gửi cancel/recall, nhưng phải kiểm action `transfer:cancel`, quyền nguồn, transaction ID, trạng thái settlement và giới hạn pháp lý/provider. Audit không được sửa lịch sử thành “chưa từng chuyển”; hệ thống cần reconciliation và xử lý hậu quả theo quy trình.

## 23. Tenant, source, target và service identity trong microservices

Một payment service có thể nhận request qua API Gateway hoặc RPC nội bộ. Nếu chỉ kiểm service credential `finance-api` và dùng trường `approvedTarget` từ JSON, service trở thành **confused deputy**: người không có quyền lợi dụng credential mạnh của service để chuyển sai đích.

### Hai lớp identity

- **Caller workload:** service nào đang gọi RPC/queue; xác thực qua mTLS/workload token, issuer/audience và ACL của transport.
- **Business actor/principal:** user/approver hoặc system workflow nào đã được cấp quyền trên **intent/source/target**. Actor và principal phải được truyền có ràng buộc hoặc tra cứu từ nguồn server-issued; không lấy `X-Approver: admin` do client tự khai.

Một worker có quyền kỹ thuật gọi provider **không được** tự thực thi mọi transaction. Nó cần xác minh đúng intent đã đủ approval, target snapshot, actor/grant và state.

### Ranh giới tenant của beneficiary registry

```sql
SELECT id, tenant_id, bank_id,
       instrument_fingerprint, version, status
FROM payment_beneficiaries
WHERE id = :candidateBeneficiaryId
  AND tenant_id = :verifiedTenantId;
```

`tenant_id` ở đây là **tenant sở hữu beneficiary record**, không nhất thiết là “tenant của tài khoản ngân hàng người nhận bên ngoài”. Khi chuyển tới external account, beneficiary vẫn phải được tenant đang sử dụng quản lý/xác minh theo policy. Không cho tenant alpha đoán và tham chiếu record beneficiary của tenant beta vì chúng có cùng số tài khoản hoặc biết ID.

### Một target hợp lệ có thể bị dùng sai loại action

Beneficiary BEN-42 có thể được phép nhận **refund** từ một giao dịch gốc nhưng không được phép nhận **payout tùy ý**. Phân biệt:

- `refund:issue` với điều kiện target có thể phải là payment instrument gốc hoặc đích do chính sách hoàn tiền cho phép.
- `transfer:execute` với beneficiary đã xác minh và đầy đủ approval.
- `export:deliver` với địa chỉ/email/bucket nhận dữ liệu, domain allowlist và classification.
- `user_role:assign` với target user/role/grantability.

**Target authorization là cặp actor–action–target–resource–context**, không phải một cờ `beneficiary.verified=true` đủ cho mọi chức năng.

### Ví dụ không liên quan tiền: Target của cấp role

```text
Intent: GRANT_ROLE
  actor      = tenant_admin@alpha
  targetUser = U7
  targetRole = billing_admin
  targetTenant = alpha
  policyVersion = roles-v5
  intentDigest = H1
```

Nếu UI xác nhận cấp `billing_viewer` cho `U7` nhưng API thực thi `billing_admin` cho `U9`, lỗi **thay transaction target** cũng gây leo thang đặc quyền. Phải bind **target user, target role, target tenant, action và expiration**; kiểm actor được phép cấp **role cụ thể** cho user cụ thể. Tương tự, chức năng reset MFA phải bind **target user và recovery destination** chứ không chỉ kiểm role support.

## 24. Fail closed, audit và kiểm soát dữ liệu nhạy cảm

Không phải mọi trường hợp giao dịch chưa thực thi là `Deny`. Có thể là chưa đủ dữ kiện, hết hạn challenge, target thay đổi hoặc provider đã nhận nhưng outcome chưa biết:

| Kết quả/sự cố | Hành vi đúng | Điều không được làm |
|---|---|---|
| Thiếu `transfer:approve` | Deny, không lưu approval | Dùng role admin chung làm fallback |
| Target không thuộc scope tenant | Not-found/deny an toàn, không lộ account | Trả beneficiary details của tenant khác |
| Beneficiary version khác snapshot | Stale/needs reconfirmation | Tự cập nhật digest mà giữ approvals |
| MFA hợp lệ nhưng proof không bind intent | Deny/reconfirm | Dùng `mfa=true` cho mọi transaction |
| PIP/PDP/registry unavailable | Indeterminate/park, không side effect | Dùng cached Permit vô thời hạn |
| Target blocked trong lúc chờ | Reject/hold theo policy | Chuyển vì “đã phê duyệt trước đó” |
| Approval count chưa đủ | Pending approvals | Tự tạo approval của hệ thống |
| Duplicate challenge response | Reject/idempotent same operation theo thiết kế | Dùng proof hai lần cho intent khác |
| Duplicate outbox delivery | Acknowledge idempotent, không gửi provider hai lần | Tạo provider request mới không idempotency |
| Provider timeout sau khi gửi | Unknown/pending + reconciliation | Giả định failed để chuyển tiền lần hai |
| Callback provider không xác thực | Reject/quarantine; không đổi state | Tin payload `status=success` |
| Intent applied rồi có cancel request | Theo provider/state policy; có thể không hủy được | Xóa audit, hoàn tác state bằng cờ tùy ý |

### Audit thành ba tầng

1. **Intent creation/binding:** actor, tenant, action, source, target ID/version/fingerprint mã hóa/tối thiểu, amount/currency, digest và policy version.
2. **Confirmation/approval decision:** approver thật, challenge/proof reference, intent version/digest, assurance, SoD/risk, Permit/Deny, timestamp và obligations.
3. **Execution outcome:** worker service identity, source/target binding đã dùng, idempotency/provider reference, submission status, settlement/reconciliation, transaction state và correlation ID.

```json
{
  "eventType": "transfer.authorization_decision",
  "requestId": "req-118",
  "intentId": "TX-87",
  "intentVersion": 1,
  "tenantId": "alpha",
  "actorId": "user:mai",
  "action": "transfer:approve",
  "sourceId": "SRC-7",
  "beneficiaryId": "BEN-42",
  "beneficiaryVersion": 3,
  "bindingDigestRef": "digest-ref-H1",
  "amountMinor": "150000000",
  "currency": "VND",
  "policyVersion": "payments-v7",
  "effect": "Permit",
  "operationOutcome": "approval_record_committed"
}
```

`bindingDigestRef` trong audit có thể là mã tham chiếu thay vì raw digest nếu digest liên kết dữ liệu nhạy cảm. Không log full account number, payment instrument token, OTP, passkey response, access token, banking secrets hoặc toàn bộ dữ liệu PII chỉ để debug. Audit cần RBAC/ABAC, retention, trace integrity và phân quyền xem log; không để người vừa sửa beneficiary có quyền xóa lịch sử thay đổi của chính mình.

### Transaction amount và target cũng là dữ liệu nhạy cảm

Ngay cả chỉ hiển thị last four hoặc beneficiary name, người ngoài quyền có thể suy ra giao dịch, quan hệ đối tác hay ngân sách. Endpoint `GET /transfers/:id` và `GET /transfers/:id/approvals` phải kiểm **transfer:view** trên intent cụ thể, tenant và field-level projection. `intentId`/`jobId`/`providerRef` là **định danh tra cứu**, không phải bearer grant mặc định.

### Bảo vệ cache và độ mới

Không cache `Permit` chỉ theo `actorId` hay `transfer:approve` rồi dùng lại cho beneficiary mới. Nếu cache decision, key cần bao gồm actor/principal, tenant, action, intent ID/version/digest, source/target identity/version, amount/currency, session/assurance, policy/entitlement revision và expiry. Với giao dịch rủi ro cao, policy có thể yêu cầu **recheck gần commit** thay vì cache. Khi beneficiary/role/approval bị thu hồi, cached decision phải đáp ứng cam kết độ mới; không dùng cached Permit sai TTL làm fallback khi PIP lỗi.

### CSRF, XSS và UI lừa người dùng

CSRF defense cho mutation dùng cookie-based sessions, Content Security Policy, encoding, input validation và chống XSS là những lớp bổ sung. **CSRF token không phải approval theo target**, còn **XSS có thể sửa nội dung giao diện** khiến user xem nhầm đích. Thiết kế high-risk confirmation nên giảm khả năng cùng một thành phần frontend không đáng tin kiểm soát cả **nội dung hiển thị** và **bằng chứng xác nhận**, nhất là khi rủi ro lớn.

## 25. Ma trận kiểm thử Transaction target

Thiết lập fixture:

- Tenant `alpha` có source account `SRC-7` (active, VND, version 2) và beneficiary `BEN-42` (verified, bank B1, instrument fingerprint A9, version 3); `BEN-99` là beneficiary khác (fingerprint B8); `BEN-77` đang blocked.
- Tenant `beta` có beneficiary `B-17`; Mai không được dùng registry record B-17 như record của alpha.
- User An là người tạo TX-87. Mai là approver tại alpha, có `transfer:approve`, source scope SRC-7, hạn mức đủ cho 150.000.000 VND và MFA mới.
- Intent `TX-87` có version 1, digest H1, source SRC-7/version 2, target BEN-42/version 3/fingerprint A9, amount 150.000.000 VND, trạng thái `pending_approvals`, chưa hết hạn.
- Để chuyển thành `authorized` phải đủ approvals độc lập theo policy và phải kiểm đúng digest/version; execution worker có workload identity riêng.

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| T01 | Mai approve TX-87 đúng target/version/digest, có role và MFA | Permit policy và lưu một approval cho đúng H1 |
| T02 | An chỉ có `transfer:create` cố approve TX-87 | Không tự có quyền approve |
| T03 | Mai cố approve transfer do chính Mai tạo | Maker-checker Deny nếu policy cấm |
| T04 | Mai có role approver trong alpha, request ở beta | Không dùng role alpha ở beta |
| T05 | Mai approve nhưng source khác SRC-7 ngoài scope | Không dùng permission approver như quyền mọi source |
| T06 | Source SRC-7 đã blocked/closed | Deny theo source status |
| T07 | Source version đổi sau create intent | Intent stale; revalidate hoặc reissue theo policy |
| T08 | Amount tăng từ 150 triệu lên 300 triệu sau confirmation | Digest/version khác; approval cũ không hợp lệ |
| T09 | Currency VND bị đổi thành USD | Deny, không xem amount số học giống nhau là cùng transaction |
| T10 | Beneficiary BEN-42 đổi bank từ B1 sang B2 dưới cùng ID | Version/bank binding mismatch chặn |
| T11 | BEN-42 giữ ID nhưng instrument fingerprint đổi A9→B8 | Chặn target substitution |
| T12 | BEN-42 đổi version 3→4 khi đang chờ approval | Reject/needs_reconfirm thay vì dùng target mới |
| T13 | BEN-42 bị blocked sau khi đã có approval | Worker chặn trước provider call |
| T14 | BENEFICIARY record bị deleted/revoked | Không resolve đích từ client payload làm fallback |
| T15 | Client giả `beneficiaryId=B-17` từ tenant beta | Registry lookup theo tenant từ chối |
| T16 | Client dùng display name “Minh An” của một beneficiary khác | Name/alias không thay canonical ID/instrument |
| T17 | Client gửi account string bỏ leading zeros rồi so khớp sai | Canonicalization theo định danh thật, không ép số nguyên |
| T18 | Client gửi `approved=true`, `mfa=passed` hoặc `role=admin` | Server không coi cờ tự khai là proof |
| T19 | Client gửi `approverId=ceo` trong body | Actor lấy từ session/credential đã verify |
| T20 | Session chưa hợp lệ hoặc actor inactive | Không thể approve intent |
| T21 | Mai MFA quá cũ so với cửa sổ policy | StepUpRequired, chưa lưu approval |
| T22 | WebAuthn assertion hợp lệ nhưng dành cho challenge khác | Không bind intent/digest; Deny |
| T23 | Challenge H1 cho TX-87 được dùng ở TX-88 | Deny theo intent ID/nonce |
| T24 | Challenge H1 dùng cho version 2/H2 của TX-87 | Deny theo exact version/digest |
| T25 | Challenge đã được consume, gửi lại lần hai | Không cấp thêm approval; không reuse |
| T26 | Challenge quá hạn nhưng role approver còn hiệu lực | Deny, không tự kéo dài validity |
| T27 | Trình duyệt hiển thị BEN-42 nhưng backend gửi BEN-99 do XSS | Test trusted display/binding phát hiện lệch; không coi MFA là đủ |
| T28 | Màn hình confirmation dùng data source cũ trong khi server intent mới | Không lưu approval trên snapshot không khớp |
| T29 | Mai thiếu quyền xác nhận beneficiary mới, dù transfer scope đúng | Risk/target policy yêu cầu kiểm thêm |
| T30 | Beneficiary vừa sửa tài khoản nhưng chưa qua cooling/reverification | Không xử lý như verified cũ |
| T31 | Một approver ký H1, approver khác ký H2 | Không cộng hai approvals khác digest/version |
| T32 | Cùng người dùng ký hai lần H1 | Không đếm thành hai approvers độc lập |
| T33 | Creator dùng impersonation để tạo approval thứ hai | Actor thực/effective principal và SoD chặn |
| T34 | Approver bị thu hồi role trước execution theo current authority | Recheck Deny, không chỉ tin approval đã ghi |
| T35 | Approval grant hết hạn hoặc bị revoke | Không đếm vào tập proof hợp lệ |
| T36 | PIP entitlement timeout hoặc trả thiếu hạn mức | Indeterminate/fail closed, không tự Permit |
| T37 | Target registry timeout khi worker kiểm đích | Park/retry an toàn; không chuyển tiền |
| T38 | Policy version thay đổi sau approval | Re-evaluate/migrate/reissue theo quy tắc đã định |
| T39 | Worker nhận queue payload chứa account BEN-99 thay BEN-42 | Chỉ dùng exact frozen authoritative intent |
| T40 | Internal service mTLS hợp lệ nhưng thiếu quyền execute workflow | Service credential không thay business authorization |
| T41 | Token downstream `aud` sai payment service | Reject token, không tin scope chữ |
| T42 | REST approve route chặn, GraphQL approve mutation không guard | Integration test phát hiện bypass |
| T43 | gRPC `Payment.Execute` gọi trực tiếp, bỏ gateway | Payment service PEP vẫn kiểm target, actor/grant |
| T44 | Batch chứa TX-87 và giao dịch khác không được cấp quyền | Per-intent target policy; không duyệt hàng loạt mặc định |
| T45 | PATCH thông thường đổi `beneficiaryId` khi TX-87 đã approved | Không cho mutate frozen fields/retain approvals |
| T46 | UPDATE intent từ BEN-42 sang BEN-99 không tăng version | DB/service invariant và audit test phát hiện |
| T47 | SQL check target v3 rồi worker dùng record BEN-42 mới nhất v4 | Không dùng đích ngoài snapshot |
| T48 | Two workers cùng claim TX-87 | Conditional state/lock ngăn double execution |
| T49 | Duplicate outbox delivery sau khi transfer đã applied | Idempotent acknowledge; không gửi provider lần hai |
| T50 | Worker crash sau khi provider nhận, trước khi ghi status | Reconcile bằng provider reference/idempotency; không retry mù |
| T51 | Provider trả timeout nhưng transfer thực tế thành công | Không tự đánh failed và gửi lệnh mới |
| T52 | Provider callback giả `status=success` | Xác thực callback/đối chiếu reference, amount, destination |
| T53 | Provider callback thật nhưng có providerRef của transfer khác | Không cập nhật nhầm intent |
| T54 | Provider response cùng target nhưng amount khác | Hold/reconcile, không mark applied |
| T55 | Transfer `applied` nhận yêu cầu `cancel` từ user | Theo cancel/provider state; không xóa outcome |
| T56 | Admin đổi beneficiary sau khi provider đã accepted | Audit và reconciliation, không sửa lịch sử target đã gửi |
| T57 | Reader biết TX-87 ID và gọi status/approval endpoint | `transfer:view`/object policy chặn người ngoài quyền |
| T58 | Cache Permit của TX-87 dùng cho TX-88 hoặc target BEN-99 | Cache key/version/digest ngăn reuse |
| T59 | Source tenant alpha và beneficiary registry tenant beta | Không lấy record beta bằng role alpha |
| T60 | Admin `user_role:assign` đổi target user U7→U9 sau confirmation | Role-grant intent binding chặn target substitution |
| T61 | Admin được cấp role trong alpha nhưng target role là platform admin | Grantability/role scope chặn leo thang |
| T62 | Refund F-1 được redirect sang account không được policy hoàn tiền chấp nhận | Refund target policy độc lập với payout |
| T63 | Export job được đổi destination từ bucket nội bộ sang URL lạ | Destination/purpose/field policy và rebinding chặn |
| T64 | Reset MFA được xác nhận cho user U7 nhưng API thay target U9 | Target user/credential destination binding chặn |
| T65 | Audit bắt buộc không ghi được trước approval | Không commit theo policy fail closed |
| T66 | Approval Permit nhưng DB conditional INSERT không tạo row | Outcome không được báo approved |
| T67 | Transaction claim trả 0 row do stale target/version | Không tạo provider side effect |
| T68 | Beneficiary hợp lệ và amount nhỏ, actor đúng scope nhưng chưa đủ approvals | Không execute dù mọi check khác Permit |
| T69 | Transfer đầy đủ target binding, approvals và current authority | Có thể claim và submit **chính intent đó** một lần |
| T70 | Một transfer có external target verified hợp lệ ngoài tổ chức | Không áp sai quy tắc “tài khoản đích phải là tenant nội bộ”; dùng policy beneficiary đúng |

### Đánh giá phải kiểm dữ liệu và side effect, không chỉ HTTP status

Với các ca **Deny**, kiểm rằng bảng `transfer_approvals` không tăng sai, `transfer_intents` không sang authorized/executing/applied, outbox không tạo event chuyển tiền hợp lệ, provider không nhận lệnh, và không có dữ liệu target ngoài quyền bị trả cho client. Với các ca **Permit**, kiểm approved digest/version, nguồn/đích/amount thực gửi, provider idempotency reference, trạng thái reconciliation và audit.

Các ca race như T10/T12/T47/T48 phải thay dữ liệu **giữa** bước load và commit, không chỉ chạy tuần tự. Các ca provider như T50/T51 cần mô phỏng timeout sau provider accept, duplicate callback và asynchronous settlement. Các ca T60–T64 cho thấy target binding cũng áp dụng với action rủi ro cao **không phải chuyển tiền**.

**Một implementation từ chối mọi giao dịch sẽ không được xem là đúng.** Cần có ca thành công với target hợp lệ (T01/T69/T70) lẫn ca cùng actor/tenant nhưng target khác bị Deny để kiểm BOLA, substitution và workflow.

## 26. Unit test TypeScript và kiểm thử tích hợp

Các ca sau dùng types và các hàm ở mục 14–17, cú pháp `expect` trong Jest/Vitest. Đây là **unit tests cho policy và binding của proof đã xác minh**, không phải test cryptography thực hoặc toàn bộ quy trình thanh toán.

### 26.1. Fixture cho source, target, intent và actor

```ts
const NOW = 1_800_000_000_000;

const mai: ActorFacts = {
  id: "user:mai",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["transfer:approve"],
  },
  approvableSourceIdsByTenant: {
    alpha: ["SRC-7"],
  },
  approvalLimitVndMinorByTenant: {
    alpha: 200_000_000,
  },
};

const ctx: VerifiedRequestContext = {
  actorId: "user:mai",
  tenantId: "alpha",
  sessionValid: true,
  mfaVerifiedAtMs: NOW - 60_000,
  nowMs: NOW,
  requestId: "req-118",
};

const source: SourceAccount = {
  id: "SRC-7",
  tenantId: "alpha",
  status: "active",
  currency: "VND",
  version: 2,
  costCenterId: "CC-1",
};

const beneficiary: Beneficiary = {
  id: "BEN-42",
  tenantId: "alpha",
  status: "verified",
  bankId: "B1",
  instrumentFingerprint: "A9",
  version: 3,
  changedAtMs: NOW - 30 * 86_400_000,
  displayName: "Minh An",
  maskedAccount: "****4821",
};

const intent: TransferIntent = {
  id: "TX-87",
  version: 1,
  tenantId: "alpha",
  initiatedById: "user:an",
  sourceId: "SRC-7",
  sourceVersion: 2,
  beneficiaryId: "BEN-42",
  beneficiaryVersion: 3,
  beneficiaryFingerprint: "A9",
  bankId: "B1",
  amountMinor: 150_000_000,
  currency: "VND",
  bindingDigest: "H1",
  expiresAtMs: NOW + 5 * 60_000,
  policyVersion: "payments-v7",
  status: "pending_approvals",
};
```

### 26.2. Kiểm tra function, tenant, target, version và assurance

```ts
// Permit đúng bộ tham số đã được phê duyệt.
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary, intent,
).effect).toBe("Permit");

// Không có quyền chức năng dù beneficiary hợp lệ.
expect(decideApproveTransfer(
  { ...mai, permissionsByTenant: { alpha: [] } },
  ctx, source, beneficiary, intent,
).effect).toBe("Deny");

// Không mượn quyền tenant alpha để dùng beta.
expect(decideApproveTransfer(
  mai, { ...ctx, tenantId: "beta" },
  source, beneficiary, intent,
).effect).toBe("Deny");

// Không tự duyệt lệnh mình tạo.
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary,
  { ...intent, initiatedById: "user:mai" },
).effect).toBe("Deny");

// Phê duyệt nguồn khác không nằm trong scope actor.
expect(decideApproveTransfer(
  mai, ctx, { ...source, id: "SRC-99" },
  beneficiary, { ...intent, sourceId: "SRC-99" },
).effect).toBe("Deny");

// Không phê duyệt quá hạn mức.
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary,
  { ...intent, amountMinor: 300_000_000 },
).effect).toBe("Deny");

// Chỉ thay số account dưới cùng beneficiary ID cũng không hợp lệ.
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, instrumentFingerprint: "B8" },
  intent,
).effect).toBe("Deny");

// Thay version BEN-42 trong registry.
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, version: 4 },
  intent,
).effect).toBe("Deny");

// Target blocked, sai ngân hàng, hoặc source đổi version.
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, status: "blocked" }, intent,
).effect).toBe("Deny");
expect(decideApproveTransfer(
  mai, ctx, source,
  { ...beneficiary, bankId: "B2" }, intent,
).effect).toBe("Deny");
expect(decideApproveTransfer(
  mai, ctx, { ...source, version: 3 }, beneficiary, intent,
).effect).toBe("Deny");

// Chưa đủ MFA mới không được approve.
expect(decideApproveTransfer(
  mai, { ...ctx, mfaVerifiedAtMs: NOW - 20 * 60_000 },
  source, beneficiary, intent,
).effect).toBe("StepUpRequired");

// Hết thời hạn hoặc state không cho approve.
expect(decideApproveTransfer(
  mai, { ...ctx, nowMs: NOW + 6 * 60_000 },
  source, beneficiary, intent,
).effect).toBe("Deny");
expect(decideApproveTransfer(
  mai, ctx, source, beneficiary,
  { ...intent, status: "applied" },
).effect).toBe("Deny");

// Thiếu một attribute PIP bắt buộc không được Permit.
expect(decideApproveTransfer(
  { ...mai, approvalLimitVndMinorByTenant: {} },
  ctx, source, beneficiary, intent,
).effect).toBe("Indeterminate");
```

### 26.3. Test proof đã được verifier xác thực

```ts
const proof: VerifiedConfirmationProof = {
  actorId: "user:mai",
  intentId: "TX-87",
  intentVersion: 1,
  bindingDigest: "H1",
  challengeId: "challenge-101",
  verifiedAtMs: NOW,
};

expect(bindsExactIntent(proof, "user:mai", intent))
  .toBe(true);

// Approval của version khác/target khác không dùng lại được.
expect(bindsExactIntent(
  { ...proof, bindingDigest: "H2" },
  "user:mai", intent,
)).toBe(false);
expect(bindsExactIntent(
  { ...proof, intentVersion: 2 },
  "user:mai", intent,
)).toBe(false);
expect(bindsExactIntent(
  { ...proof, intentId: "TX-88" },
  "user:mai", intent,
)).toBe(false);
expect(bindsExactIntent(
  { ...proof, actorId: "user:an" },
  "user:mai", intent,
)).toBe(false);
```

**Lưu ý:** Test `bindsExactIntent` chỉ có ý nghĩa khi `proof` thực sự được trả từ **verifier đã kiểm challenge/nonce/chữ ký/issuer và consume atomically**. Một test tự khởi tạo object proof như trên giúp kiểm hàm so khớp, **không chứng minh WebAuthn hay trusted display đã xác thực đúng người dùng**. Cần test riêng verifier trước một challenge giả, replay, sai RP/origin, expired challenge và request chứa proof của actor khác.

### 26.4. Integration test nên chạy như thế nào?

Sử dụng ít nhất hai actor/tenant, hai beneficiaries, hai source accounts và một worker/provider stub:

1. **Tạo intent hợp lệ:** service resolve BEN-42 version 3/fingerprint A9, đóng source/target/amount/currency vào snapshot, digest và DB record.
2. **Phê duyệt H1:** nhận một confirmation proof được verifier chấp nhận; insert approval đúng TX-87/version 1; kiểm trong DB chỉ đúng một row cho actor.
3. **Thay đích trước approve:** update beneficiary account sang version 4 sau khi challenge H1 phát; xác nhận approval/transition bị chặn.
4. **Thay đích sau approve:** có đủ approvals H1 rồi đổi beneficiary; worker trước provider call phải dừng/hold theo current-target policy.
5. **Sửa amount trong client:** gửi amount cao hơn qua REST/GraphQL/queue execute; provider stub vẫn không được nhận amount khác intent.
6. **Đủ approvals:** các approvers khác nhau ký **cùng digest H1**; state được chuyển hợp lệ và outbox có một execution command.
7. **Duplicate delivery:** gửi hai lần outbox, cho hai worker claim đồng thời; số provider calls/effects phải theo contract idempotency.
8. **Crash/timeout:** provider stub chấp nhận request nhưng trả timeout; worker không gửi transfer mới với key khác, dùng reconciliation.
9. **External callback:** thử callback giả, provider reference khác, amount/currency/target khác; không đổi TX-87 thành applied sai.
10. **Revoke/blocked:** rút role approver, block beneficiary, đóng source account hoặc policy version đổi giữa enqueue và execution; không tạo effect ngoài policy.
11. **Field leakage:** GET intent/status/approval và logs không lộ account number, PII hoặc transaction khác ngoài quyền.
12. **User-visible confirmation:** kiểm thông tin target source of truth hiển thị, invalidation khi dữ liệu đổi, và giải pháp trusted display nếu risk policy yêu cầu.

Một bài kiểm tra chỉ assert `POST /approve → 200` **không kiểm được** transaction target. Phải đọc **intent, approvals, outbox, provider request và audit outcome** để đối chiếu exact destination. Với payment provider thật, dùng sandbox được phép và test contract; không tạo giao dịch tài chính thực chỉ để kiểm logic authorization.

## 27. Bài tập tình huống: Tài khoản đích bị tráo sau khi phê duyệt

Một doanh nghiệp vận hành hai tenant `north` và `south`. Tenant north có source `SRC-N1` (active, VND) và các beneficiaries:

| Beneficiary | Registry tenant | Bank | Account fingerprint | Version | Trạng thái |
|---|---|---|---|---:|---|
| `BEN-N1` – Công ty Minh An | north | B1 | A9 | 3 | verified |
| `BEN-N2` – Nhà cung cấp khác | north | B2 | B8 | 1 | verified |
| `BEN-N3` – Người hưởng mới | north | B3 | C7 | 1 | pending |
| `BEN-S1` – Đối tác south | south | B4 | D4 | 2 | verified |

User An là người tạo lệnh. Mai và Bình là hai approvers thuộc north, mỗi người có `transfer:approve` và source scope `SRC-N1`. Chính sách:

- Giao dịch trên ngưỡng rủi ro của doanh nghiệp cần **hai approvers khác nhau**, không trùng người tạo.
- Target phải có status `verified`, thuộc beneficiary registry đúng tenant của nguồn và được chính sách chấp nhận.
- Approver phải có MFA mới; approvals bind **intent ID, version, target fingerprint, amount và currency**.
- Worker dùng **current-authority**, phải kiểm lại target status/version, approvals và quyền hiện hành.
- Một beneficiary vừa đổi ngân hàng không được thực thi bằng approval của version cũ.

Một intent đang xử lý:

```json
{
  "intentId": "TX-205",
  "intentVersion": 1,
  "tenantId": "north",
  "initiatedBy": "user:an",
  "sourceId": "SRC-N1",
  "beneficiaryId": "BEN-N1",
  "beneficiaryVersion": 3,
  "beneficiaryFingerprint": "A9",
  "bankId": "B1",
  "amountMinor": 180000000,
  "currency": "VND",
  "bindingDigest": "H1",
  "requiredApprovals": 2,
  "status": "pending_approvals"
}
```

Mai duyệt H1. Sau đó nhân viên quản lý beneficiary thay account của BEN-N1 sang fingerprint `X6`, bank B1, version 4. Trình duyệt của Bình vẫn hiển thị màn hình cũ từ cache, còn API confirmation nhận challenge H1. Trong lúc này, một job được gửi tới payment worker:

```json
{
  "type": "TransferExecute",
  "intentId": "TX-205",
  "targetId": "BEN-N1",
  "targetFingerprint": "X6",
  "approved": true,
  "approverIds": ["user:mai", "user:binh"]
}
```

### Câu hỏi thực hành

1. **Định nghĩa target:** Trong TX-205, trường nào nhận diện **đích thực**? Vì sao chỉ lưu `beneficiaryId=BEN-N1` không đủ?
2. **Nhận diện tampering:** Payload worker ở trên chứa dữ kiện nào **không đáng tin**, cho dù message đến từ queue nội bộ?
3. **Approval của Mai:** H1 cho v3/A9 còn được tính cho beneficiary v4/X6 không? Giải thích bất biến transaction target.
4. **Confirmation của Bình:** Nếu Bình hoàn thành challenge H1 nhưng target hiện đã v4, service PEP phải làm gì? Vì sao không được tự chuyển challenge H1 thành H2?
5. **Tạo lại intent:** Hãy mô tả quy trình hủy/invalidate version cũ, resolve BEN-N1 v4 và phát confirmation/approval mới.
6. **Phân quyền theo tenant:** Nếu An thử dùng BEN-S1 qua ID dù source ở north, policy registry và tenant kiểm ở đâu?
7. **Đích chưa xác minh:** Có cho sử dụng BEN-N3 không? Người tạo beneficiary có tự được phê duyệt transfer tới target mới không?
8. **Bảo vệ hạn mức:** Nếu amount 180 triệu tăng lên 220 triệu trong lúc chờ và Mai chỉ có hạn mức 200 triệu, quyết định nào phải bị thu hồi?
9. **Maker-checker:** Một người có cả role creator và approver có được phê duyệt transfer của chính mình không khi policy cấm?
10. **Dữ liệu SQL:** Viết bảng intent/approval và truy vấn có điều kiện dùng `intent_version`, `binding_digest`, `beneficiary_version`, `instrument_fingerprint`, `status` và `expires_at`.
11. **Thực thi:** Thiết kế worker chỉ load intent đã được server cấp, kiểm target hiện hành, đủ approvals cho cùng digest, claim idempotent rồi gọi provider với exact account.
12. **Provider timeout:** Nếu provider đã nhận chuyển tiền nhưng API trả timeout, trạng thái nào cần giữ và tại sao không được gửi một lệnh khác ngay?
13. **Kiểm thử:** Đề xuất ít nhất 15 ca test, gồm một ca Permit thực, cross-tenant, thay bank/account, proof khác version, MFA cũ, role revoke, duplicate workers, provider callback giả và audit failure.
14. **Audit:** Phân biệt ai đã tạo, ai đã duyệt, target version/digest được duyệt, target đã gửi provider và kết quả settlement.

### Hướng giải tham khảo

**TX-205/v1/H1 không được dùng để chuyển tới X6**: đó không còn là đích mà Mai đã duyệt. Bình không được “bù” một approval trên H1 cho version mới. Nếu hệ thống muốn chuyển tới X6, phải có intent/snapshot mới (ví dụ TX-205/v2/H2 hoặc intent mới), áp policy target mới, kiểm nguồn, số tiền, xác nhận và lấy đủ approvals độc lập.

BEN-S1 là một registry record thuộc south, không thể dùng như BEN-N1 của north chỉ vì ID đã biết; việc thanh toán cho đối tác **bên ngoài tổ chức** cần policy riêng về beneficiary mà không nhầm với tenant ownership. BEN-N3 chưa verified nên không được dùng ở workflow mẫu.

Worker phải **bỏ qua `approved=true` và `targetFingerprint=X6` trong payload** để quyết định, chỉ dùng intent authoritative, approvals gắn đúng version và target hiện hành. Khi provider timeout nhưng có thể đã xử lý, phải giữ trạng thái `unknown/pending reconciliation`, dùng idempotency reference và xác nhận kết quả trước khi gửi lại. Audit phải có decision khác outcome và không ghi số tài khoản đầy đủ.

## 28. Checklist triển khai và ghi nhớ

Trước khi phát hành một hành động **high-risk** có transaction target:

1. **Đặt tên đích có ý nghĩa nghiệp vụ:** payee, bank account, target user/role, export destination, recovery device hoặc owner mới.
2. **Phân biệt action và target:** `transfer:create`/`approve`/`execute` là permission khác nhau; có permission không tự được dùng mọi target.
3. **Xác minh actor/principal:** identity từ authn/PIP, tenant membership, role/limit/SoD, không tin `approverId` hay `role` từ client.
4. **Resolve target canonical tại server:** registry/vault/service có thẩm quyền cung cấp ID, bank/instrument fingerprint, status, version.
5. **Chặn target ngoài scope:** owner/ACL/tenant registry, source permission, beneficiary eligibility và external destination policy.
6. **Bind tất cả tham số quyết định nghĩa giao dịch:** source, target fingerprint/version, amount, currency, fees/quy tắc, tenant, action, intent ID/version.
7. **Không dùng display name làm identity:** tránh nickname, alias, Unicode spoof, account normalization sai hoặc số tài khoản mất leading zeros.
8. **Đóng băng intent trước confirmation:** server phát challenge trên exact snapshot; target/amount/role change phải invalidate hoặc tạo version mới.
9. **Assurance đúng nghĩa:** MFA kiểm user identity; proof phải bind intent, expiry, nonce; trusted display nếu cần bảo đảm người dùng nhìn đúng đích.
10. **Không trộn approvals:** mọi approver ký cùng intent version/digest, đủ số người độc lập, không tự duyệt khi policy cấm.
11. **Phê duyệt có thời hạn:** role/grant/target/approval expiry, policy version và revocation được kiểm theo contract độ mới.
12. **Service PEP bắt buộc:** gateway, REST, GraphQL, gRPC, batch, worker, queue và admin tool không được bypass authorization nghiệp vụ.
13. **Tránh mass assignment:** API execute chỉ nhận ID/proof, không dùng target/amount do client gửi lại làm nguồn sự thật.
14. **Thiết kế DB invariant:** intent immutable/versioned, approval bind digest, hạn chế runtime update những field đã freeze.
15. **Kiểm target ở điểm commit:** beneficiary/source status/version/fingerprint và transaction lifecycle được recheck; conditional update 0 row phải conflict/deny.
16. **Hiểu giới hạn transaction phân tán:** outbox không tạo atomicity với ngân hàng; revalidation, timeout/lease và reconciliation cần theo risk policy.
17. **Idempotency ở nhiều lớp:** key scope actor/action/intent, unique approvals, worker claim, provider idempotency reference và callback dedup.
18. **Không retry mù side effect không idempotent:** provider timeout có thể là “đã nhận lệnh”; cần tra cứu trạng thái thực.
19. **Rủi ro target mới/đổi có policy riêng:** verification, hold/cooling, dual approval và hạn mức theo tổ chức.
20. **Fail closed khi thiếu dữ kiện:** PIP/PDP/bank registry unavailable hoặc proof invalid không dẫn tới Permit.
21. **Bảo vệ command/status API:** biết intent ID không được xem mọi chi tiết hoặc hủy/execute intent của người khác.
22. **Ghi audit source/target binding:** actor, approver, source ID, beneficiary version, digest ref, amount/currency, policy decision và provider outcome riêng.
23. **Không log secrets:** payment instrument, bank account đầy đủ, OTP, refresh token, passkey response và signed URLs không vào log phổ thông.
24. **Kiểm thử tampering/replay:** thay target dưới cùng ID, đổi amount, khác tenant, MFA cũ, digest sai, challenge trùng và approvals khác version.
25. **Kiểm thử concurrency/provider:** race với beneficiary update, duplicate job, callback giả, timeout sau provider accept và settlement không rõ.
26. **Áp dụng ngoài thanh toán:** role assignment, reset MFA, export destination, webhook URL, transfer ownership và refund target đều phải bind đúng đích.

### Tự kiểm tra bằng ba câu hỏi

Trước khi cho một giao dịch rủi ro cao chạy, hãy hỏi:

1. **Ai được phép thực hiện action này và với nguồn/tài nguyên nào?**
2. **Thông tin đích, số tiền và các tham số nào đã được actor thật sự xác nhận; đâu là bằng chứng chính xác của confirmation đó?**
3. **Worker hoặc service cuối cùng có thể chứng minh mình sắp tác động đúng bộ tham số đã được cấp quyền, còn hiệu lực và chưa từng được thực hiện hay không?**

Nếu không trả lời được một trong ba câu hỏi bằng dữ liệu/điều kiện kiểm chứng được ở server, hành động chưa nên được thực thi chỉ vì user đã đăng nhập hoặc đã có MFA.

**Ghi nhớ:** **Transaction target phải là một phần của quyết định authorization, không chỉ là tham số tùy ý của API.** Bảo vệ hành động rủi ro cao đòi hỏi kiểm **subject – action – source – target – tenant – context**, giữ **immutable intent**, ràng buộc confirmation/approvals với **đúng target identity/version/digest và amount/currency**, rồi kiểm lại trước khi thực thi. Kết hợp server-side PEP/PDP/PIP, maker-checker, conditional commit, idempotency, audit và reconciliation giúp ngăn tráo người hưởng, dùng lại approval, vượt quyền đa tenant và giao dịch sai đích.
