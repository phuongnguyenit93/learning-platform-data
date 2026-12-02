# Sensitive transaction: Phân quyền cho giao dịch nhạy cảm

## 1. Giao dịch nhạy cảm là gì?

Một giao dịch nhạy cảm là thao tác có thể gây hậu quả lớn hoặc khó đảo ngược đối với tiền, dữ liệu, quyền truy cập hay hoạt động của tổ chức. Ví dụ: chuyển tiền, hoàn tiền, thay đổi tài khoản nhận tiền, xuất dữ liệu khách hàng, xóa hồ sơ quan trọng, cấp quyền quản trị, thay đổi cấu hình bảo mật hoặc phê duyệt một yêu cầu có giá trị cao.

Các thao tác này cần được bảo vệ bằng chính sách phân quyền rõ ràng ở phía server. Một người dùng đăng nhập hợp lệ chưa chắc được thực hiện mọi thao tác; người có quyền tạo giao dịch cũng chưa chắc được tự phê duyệt giao dịch đó. Hệ thống cần xem xét **chủ thể, hành động, tài nguyên và ngữ cảnh**, đồng thời kiểm soát toàn bộ vòng đời từ lúc tạo yêu cầu đến lúc thực thi.

Trong phạm vi module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, bài học kết nối các mô hình RBAC, ABAC, quyền cấp đối tượng và tenant với những biện pháp thực thi, quản lý chính sách, kiểm toán và kiểm thử. Sau bài này, người học có thể:

- Phân loại thao tác nhạy cảm và xác định chính sách cho từng hành động.
- Phân biệt xác thực, xác thực tăng cường (step-up authentication), phê duyệt nghiệp vụ và quyết định cấp quyền.
- Thiết kế quy tắc theo vai trò, thuộc tính, quyền sở hữu, tenant, hạn mức và ngữ cảnh rủi ro.
- Ràng buộc sự chấp thuận vào đúng nội dung giao dịch, ngăn sửa dữ liệu sau phê duyệt và chống phát lại.
- Thực thi kiểm tra quyền ở server tại thời điểm phù hợp, ghi nhận dấu vết kiểm toán và kiểm thử các đường vượt quyền.

## 2. Xác thực, cấp quyền và phê duyệt là ba quyết định khác nhau

Các cơ chế bảo vệ thường được gọi chung là “xác nhận giao dịch”, nhưng chúng trả lời những câu hỏi khác nhau:

| Cơ chế | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Xác thực (authentication) | Người đang dùng phiên này là ai? | Đăng nhập bằng mật khẩu và passkey |
| Xác thực tăng cường (step-up) | Chủ thể có chứng minh lại quyền kiểm soát tài khoản với mức tin cậy cao hơn không? | Yêu cầu WebAuthn hoặc MFA trước khi đổi người thụ hưởng |
| Phân quyền (authorization) | Chủ thể này có được thực hiện hành động này trên tài nguyên này trong ngữ cảnh hiện tại không? | Nhân viên thanh toán được tạo lệnh trong hạn mức được giao |
| Phê duyệt nghiệp vụ (approval) | Giao dịch đã có đủ sự chấp thuận theo quy trình chưa? | Người kiểm soát độc lập phê duyệt lệnh thanh toán do người khác tạo |
| Kiểm soát thực thi (execution control) | Yêu cầu có còn hợp lệ, chưa bị dùng, chưa hết hạn và chưa thay đổi không? | Chỉ thực thi đúng phiên bản giao dịch đã được duyệt |

Đăng nhập thành công hoặc hoàn tất MFA **không tự cấp quyền** chuyển tiền, xuất dữ liệu hay thay đổi quyền quản trị. Tương tự, việc một quản lý bấm nút “Approve” không đủ nếu quản lý không có quyền phê duyệt loại giao dịch đó, thuộc tenant đó hoặc trong hạn mức đó. Server phải kiểm tra các điều kiện tương ứng.

## 3. Phân loại hành động và xác định mức kiểm soát

Không phải mọi thao tác đều cần quy trình phê duyệt nhiều người. Trước tiên, xác định hậu quả có thể xảy ra nếu thao tác bị lạm dụng, thực hiện nhầm hoặc bị chiếm quyền. Có thể đánh giá theo các chiều:

- **Tác động:** giá trị tiền, số lượng bản ghi, mức độ nhạy cảm của dữ liệu, quyền mà thao tác cấp ra.
- **Khả năng đảo ngược:** có thể hoàn tác tự động, cần bên thứ ba xử lý hay gần như không thể khôi phục.
- **Phạm vi:** một tài nguyên, nhiều người dùng, toàn tenant hay toàn hệ thống.
- **Ngữ cảnh:** thiết bị và phiên có đáng tin cậy không, có dấu hiệu bất thường không, giao dịch có vượt hạn mức hay diễn ra ngoài quy trình không.
- **Yêu cầu nghiệp vụ/pháp lý:** quy tắc phân tách nhiệm vụ, số cấp phê duyệt, lưu trữ và kiểm toán.

Ví dụ ma trận khởi đầu:

| Hành động | Mức kiểm soát gợi ý | Điều kiện cần xem xét |
| --- | --- | --- |
| Xem số dư hoặc hồ sơ thông thường | Quyền đọc theo role/tenant | Tài khoản và membership còn hiệu lực |
| Tạo bản nháp chuyển tiền | Quyền tạo lệnh | Tài khoản nguồn thuộc phạm vi, hạn mức tạo lệnh |
| Gửi lệnh chuyển tiền | Kiểm tra quyền và có thể step-up | Hạn mức, người nhận, phiên, trạng thái lệnh |
| Phê duyệt chuyển tiền giá trị cao | Phê duyệt độc lập và kiểm tra quyền approver | Không tự phê duyệt, đủ số người và đúng hạn mức |
| Đổi người thụ hưởng | Step-up và/hoặc thời gian chờ | Xác minh người dùng, phát hiện thay đổi bất thường |
| Xuất hàng loạt dữ liệu nhạy cảm | Quyền đặc biệt, có thể cần phê duyệt | Phạm vi dữ liệu, mục đích, tenant, nhật ký |
| Cấp quyền quản trị hoặc tắt MFA | Quy trình đặc quyền, phê duyệt bổ sung | Phân tách nhiệm vụ, thời hạn và kiểm toán |

Ma trận chỉ là điểm bắt đầu. Chính sách thực tế phải được chủ sở hữu nghiệp vụ và bảo mật xác nhận, nêu rõ ngưỡng, ngoại lệ và người chịu trách nhiệm. Tránh dùng một cờ chung như `is_admin` hoặc `is_sensitive` làm quyết định duy nhất cho mọi loại hành động.

## 4. Mô hình quyết định quyền: chủ thể – hành động – tài nguyên – ngữ cảnh

Với một lệnh thanh toán, quyết định có thể mô tả như sau:

```text
authorize(subject, action, resource, context)

subject:
  user_id, tenant_membership, roles, groups, employment_status

action:
  payment.create, payment.submit, payment.approve, payment.execute

resource:
  payment_id, source_account, amount, currency, beneficiary, tenant_id

context:
  session_assurance, device_trust, risk_score, time,
  approval_state, policy_version, transaction_version
```

RBAC xác định vai trò nào được phép tạo, gửi hoặc duyệt giao dịch. ABAC bổ sung điều kiện như hạn mức theo cá nhân, trạng thái nhân sự, giờ làm việc, loại tiền tệ, quốc gia hoặc mức độ rủi ro. ACL/quan hệ tài nguyên xác định người dùng có quyền trên tài khoản nguồn hoặc hồ sơ cụ thể hay không. Tenant giới hạn toàn bộ quyết định vào tổ chức mà người dùng đang hoạt động.

Ví dụ chính sách đọc được:

```text
canSubmitPayment(user, payment, context) =
    authenticated(user)
    AND activeMember(user, payment.tenant_id)
    AND roleAllows(user, "payment.submit")
    AND canAccessAccount(user, payment.source_account_id)
    AND payment.status == "DRAFT"
    AND payment.amount > 0
    AND payment.amount <= user.submit_limit
    AND payment.tenant_id == context.active_tenant_id
    AND context.session_assurance >= requiredAssurance(payment)
```

Điều kiện phê duyệt phải được đánh giá riêng:

```text
canApprovePayment(approver, payment, context) =
    authenticated(approver)
    AND activeMember(approver, payment.tenant_id)
    AND roleAllows(approver, "payment.approve")
    AND approver.id != payment.created_by
    AND approver.approval_limit >= payment.amount
    AND payment.status == "PENDING_APPROVAL"
    AND approvalPolicySatisfiedBy(approver, payment, context)
```

Hai biểu thức trên chỉ minh họa cấu trúc. Trong hệ thống thật, cần xác định rõ đơn vị tiền, làm tròn, hạn mức theo ngày, loại tài khoản, quy tắc deny, nhóm phê duyệt và cách xử lý khi thuộc tính không có hoặc không cập nhật được. Mặc định từ chối khi không đủ dữ kiện đáng tin cậy để ra quyết định.

## 5. Hạn mức và phê duyệt nhiều cấp

Hạn mức cần gắn với hành động và phạm vi cụ thể. Ví dụ, một nhân viên có thể được tạo lệnh đến 100 triệu đồng, quản lý được duyệt đến 500 triệu đồng và giao dịch lớn hơn cần hai người phê duyệt độc lập. Những con số này là ví dụ minh họa, không phải ngưỡng chung cho mọi tổ chức.

| Loại hạn mức | Cách áp dụng |
| --- | --- |
| Hạn mức tạo lệnh | Giới hạn số tiền hoặc số lượng bản ghi người tạo được gửi |
| Hạn mức phê duyệt | Giới hạn giá trị mà một approver có thể chấp thuận |
| Hạn mức tích lũy | Tổng giá trị theo ngày, tuần hoặc kỳ kế toán |
| Hạn mức theo tài nguyên | Giới hạn trên một tài khoản nguồn, dự án hoặc tenant |
| Hạn mức theo rủi ro | Hạ ngưỡng hoặc yêu cầu thêm phê duyệt khi có tín hiệu rủi ro |

Với mô hình **maker-checker** (người lập – người kiểm tra), người tạo giao dịch không được tự phê duyệt giao dịch của mình. Với **four-eyes principle**, cần ít nhất hai người khác nhau thực hiện các vai trò theo quy định. Một giao dịch có thể yêu cầu nhiều cấp: quản lý bộ phận, kiểm soát tài chính và người có thẩm quyền cuối cùng.

Khi xác định “hai người khác nhau”, hãy dùng định danh chủ thể ổn định do server xác minh. Không chỉ so sánh hai phiên, hai thiết bị hoặc hai email hiển thị. Nếu cùng một tài khoản có nhiều role, tài khoản đó vẫn là một chủ thể. Nếu nghiệp vụ yêu cầu tách biệt cả nhóm lợi ích hoặc đơn vị, policy phải kiểm tra các quan hệ này.

Quy tắc phê duyệt cần định nghĩa:

- Số người tối thiểu và nhóm/role được phép duyệt.
- Có cho phép một người giữ nhiều cấp hay không.
- Cách xử lý khi người duyệt bị vô hiệu hóa hoặc thay đổi vai trò giữa quy trình.
- Thời hạn phê duyệt và điều kiện giao dịch hết hiệu lực.
- Khi sửa số tiền, người nhận, tài khoản nguồn hoặc trường trọng yếu, các phê duyệt trước đó có bị vô hiệu hay không.

Mặc định, mọi thay đổi trọng yếu phải tạo phiên bản giao dịch mới và làm mất hiệu lực các phê duyệt gắn với phiên bản cũ.

## 6. Ràng buộc sự chấp thuận vào đúng nội dung giao dịch

Một lỗi nghiêm trọng xảy ra khi người dùng phê duyệt một nội dung, nhưng server lại thực thi nội dung khác. Ví dụ: màn hình xác nhận hiển thị chuyển 5 triệu đồng cho người nhận A; sau khi xác nhận, một request khác thay số tiền thành 500 triệu hoặc đổi người nhận thành B. Nếu approval chỉ gắn với `payment_id`, hệ thống có thể dùng sự chấp thuận cũ cho nội dung đã bị thay đổi.

Sự chấp thuận phải gắn với **phiên bản và các trường trọng yếu** của giao dịch. Tối thiểu có thể bao gồm:

- ID giao dịch và tenant.
- Tài khoản nguồn, người thụ hưởng hoặc đích nhận.
- Số tiền, đơn vị tiền và phí nếu phí ảnh hưởng quyết định.
- Loại hành động, loại tài nguyên và các điều kiện thực thi quan trọng.
- Phiên bản giao dịch, thời điểm tạo, thời hạn và nonce/challenge dùng một lần.

Một cách biểu diễn là tạo bản dữ liệu giao dịch đã chuẩn hóa (canonical representation), sau đó tính digest trên dữ liệu đó:

```text
transaction_digest = HASH(
    canonical_encode(
        tenant_id,
        payment_id,
        transaction_version,
        source_account_id,
        beneficiary_id,
        amount_minor_units,
        currency,
        action,
        expires_at
    )
)
```

`amount_minor_units` là số nguyên theo đơn vị nhỏ nhất của tiền tệ (ví dụ đồng hoặc xu), tránh sai số số thực. `canonical_encode` phải có quy tắc cố định về thứ tự trường, encoding, giá trị null và biểu diễn số. Không tự ghép chuỗi tùy tiện để băm.

Server lưu digest và phiên bản cùng bản ghi phê duyệt. Khi thực thi, server dựng lại digest từ bản giao dịch hiện tại và so sánh. Nếu bất kỳ trường trọng yếu nào thay đổi, digest không còn khớp và giao dịch phải quay lại quy trình phê duyệt. Nếu dùng chữ ký số hoặc xác nhận WebAuthn gắn với challenge, challenge cũng phải ràng buộc digest, thời hạn và nonce; không dùng một chữ ký chung để xác nhận nhiều nội dung không liên quan.

**Không tin dữ liệu hiển thị do client gửi ngược lên.** Server phải lấy bản giao dịch có thẩm quyền, tự tính digest và quyết định các trường cần hiển thị/xác nhận. Một nút “Tôi đồng ý” hoặc một boolean `confirmed=true` từ browser không chứng minh người dùng đã duyệt đúng số tiền và người nhận.

## 7. Step-up authentication và xác nhận giao dịch

Step-up yêu cầu người dùng chứng minh lại quyền kiểm soát tài khoản bằng một yếu tố hoặc phương thức có mức bảo đảm phù hợp hơn với rủi ro. Ví dụ: yêu cầu passkey/WebAuthn trước khi thay đổi tài khoản nhận tiền hoặc trước giao dịch vượt ngưỡng.

Chính sách step-up nên xác định:

1. Hành động nào kích hoạt yêu cầu xác thực tăng cường.
2. Mức bảo đảm cần đạt và phương thức được chấp nhận.
3. Thời hạn của kết quả step-up, phạm vi hành động và điều kiện sử dụng lại.
4. Những thay đổi nào làm kết quả xác thực cũ không còn phù hợp.
5. Cách xử lý khi nhà cung cấp xác thực hoặc thiết bị không khả dụng.

Một phiên vừa hoàn tất step-up không nên được xem là đã được phép thực hiện mọi thao tác nhạy cảm. Ví dụ, step-up cho thao tác đổi email không nhất thiết đủ cho thao tác chuyển tiền giá trị cao. Bằng chứng step-up cần gắn với chủ thể, phiên, thời điểm, mức bảo đảm và phạm vi hành động theo policy.

Đối với giao dịch có rủi ro cao, nên hiển thị rõ nội dung sẽ được thực hiện và yêu cầu người dùng xác nhận. Khi khả thi, dùng cơ chế xác nhận ràng buộc giao dịch (transaction confirmation) để bằng chứng xác thực gắn với digest của nội dung. Đây là lớp bảo vệ chống thay đổi nội dung; nó vẫn không thay thế quyết định authorization hoặc phê duyệt nghiệp vụ.

## 8. Luồng xử lý an toàn tại server

```mermaid
flowchart TD
    A[Người dùng tạo yêu cầu] --> B[Server xác thực và xác định tenant]
    B --> C[Kiểm tra quyền tạo/gửi và hạn mức]
    C --> D{Có cần step-up?}
    D -- Có --> E[Thực hiện xác thực tăng cường]
    E --> F[Kiểm tra lại bằng chứng và phạm vi]
    D -- Không --> G[Lưu phiên bản giao dịch]
    F --> G
    G --> H{Có cần phê duyệt?}
    H -- Có --> I[Chờ approver đủ quyền]
    I --> J[Kiểm tra độc lập và gắn approval với digest]
    J --> K{Đủ điều kiện?}
    K -- Không --> L[Từ chối hoặc chờ bổ sung]
    K -- Có --> M[Kiểm tra quyền và trạng thái tại lúc commit]
    H -- Không --> M
    M --> N{Digest, hạn mức, trạng thái còn hợp lệ?}
    N -- Không --> O[Hủy hoặc yêu cầu xác nhận lại]
    N -- Có --> P[Thực thi nguyên tử và ghi audit]
```

Một luồng triển khai có thể chia thành các bước sau:

**Bước 1 – Xác định chủ thể và tenant.** Server lấy danh tính từ phiên hoặc token đã xác minh. Tenant đang hoạt động phải được đối chiếu với membership hiện hành và tài nguyên; không tin `user_id`, `role` hoặc `tenant_id` do client tự khai báo.

**Bước 2 – Kiểm tra quyền tạo và gửi.** PEP ở endpoint gọi PDP hoặc policy nội bộ để kiểm tra hành động cụ thể trên tài nguyên. Áp dụng hạn mức, trạng thái tài khoản, quyền truy cập tài khoản nguồn và điều kiện ngữ cảnh.

**Bước 3 – Tạo bản giao dịch có phiên bản.** Server chuẩn hóa và lưu các trường trọng yếu. Mỗi lần sửa nội dung quan trọng tăng `transaction_version`; không cho client sửa trực tiếp trạng thái đã phê duyệt.

**Bước 4 – Xác thực tăng cường nếu cần.** Server tạo challenge ngẫu nhiên, có thời hạn và ràng buộc với chủ thể cùng nội dung giao dịch. Server xác minh kết quả từ nhà cung cấp xác thực, đánh dấu challenge đã dùng và lưu bằng chứng cần thiết.

**Bước 5 – Thu thập phê duyệt.** Mỗi approver được xác thực và được kiểm tra quyền riêng. Hệ thống xác minh phân tách nhiệm vụ, hạn mức, số lượng người duyệt và digest/phiên bản mà họ đã chấp thuận.

**Bước 6 – Kiểm tra lại trước thực thi.** Trong cùng ranh giới giao dịch dữ liệu phù hợp, server kiểm tra trạng thái, phiên bản, digest, quyền hiện hành, hạn mức tích lũy, thời hạn và số phê duyệt. Nếu policy hoặc membership thay đổi, quyết định cũ có thể không còn hiệu lực.

**Bước 7 – Thực thi và ghi nhận.** Chuyển trạng thái và tạo lệnh thực thi theo cơ chế nhất quán, dùng idempotency key để chống xử lý trùng. Ghi audit event với correlation ID và kết quả. Nếu gọi hệ thống bên ngoài, cần mô hình outbox/retry và trạng thái rõ ràng để không gửi lặp giao dịch.

## 9. Máy trạng thái và tính toàn vẹn quy trình

Không nên cho client tự chọn trạng thái giao dịch. Server kiểm soát các chuyển trạng thái hợp lệ:

```text
DRAFT
  -> PENDING_STEP_UP
  -> PENDING_APPROVAL
  -> APPROVED
  -> EXECUTING
  -> EXECUTED

Các nhánh có thể có:
PENDING_* -> REJECTED
PENDING_* -> CANCELLED
PENDING_* -> EXPIRED
APPROVED  -> PENDING_APPROVAL   (nếu nội dung trọng yếu thay đổi)
EXECUTING -> FAILED / UNKNOWN   (khi kết quả hệ thống ngoài chưa rõ)
```

Đây là máy trạng thái minh họa. Có thể bỏ qua bước không cần thiết theo policy, nhưng mỗi chuyển trạng thái phải có điều kiện, chủ thể thực hiện và dấu vết. Không cho phép chuyển thẳng từ `DRAFT` sang `EXECUTED` bằng cách sửa field trong request.

| Trạng thái | Điều kiện chuyển tiếp tiêu biểu |
| --- | --- |
| `DRAFT` | Người tạo có quyền; dữ liệu hợp lệ |
| `PENDING_STEP_UP` | Giao dịch cần mức xác thực cao hơn |
| `PENDING_APPROVAL` | Bản giao dịch đã khóa phiên bản cần duyệt |
| `APPROVED` | Đủ approver hợp lệ, không vi phạm phân tách nhiệm vụ |
| `EXECUTING` | Quyền, hạn mức, digest, expiry và trạng thái đã được kiểm tra lại |
| `EXECUTED` | Có xác nhận thực thi từ hệ thống có thẩm quyền |
| `REJECTED/CANCELLED/EXPIRED` | Đóng quy trình; không tái sử dụng approval/challenge cũ |

Khi có cập nhật đồng thời, dùng optimistic locking hoặc khóa phù hợp để chỉ một yêu cầu hợp lệ chuyển trạng thái. Ví dụ, hai approver cùng gửi quyết định cuối hoặc hai request execute cùng lúc không được tạo hai lần chuyển tiền. Kiểm tra `version` trong câu lệnh cập nhật và xác nhận số bản ghi bị tác động như mong đợi.

## 10. Chống phát lại, xử lý trùng và lỗi giữa chừng

Giao dịch nhạy cảm thường đi qua mạng, hàng đợi và dịch vụ bên ngoài. Request có thể bị gửi lại do timeout, người dùng bấm hai lần hoặc worker retry. Cần phân biệt **gửi lại cùng yêu cầu** với **tạo một giao dịch mới**.

- Dùng idempotency key duy nhất cho một ý định thực thi; lưu key cùng chủ thể, tenant, action và kết quả. Một key được tái sử dụng với payload khác phải bị từ chối.
- Challenge step-up và nonce phê duyệt phải có thời hạn, dùng một lần và được đánh dấu đã tiêu thụ theo thao tác nguyên tử.
- Không coi việc client không nhận được response là bằng chứng giao dịch thất bại. Nếu trạng thái hệ thống ngoài chưa rõ, truy vấn trạng thái hoặc đối soát trước khi retry.
- Dùng transactional outbox hoặc cơ chế tương đương để gắn thay đổi trạng thái nội bộ với việc phát sự kiện; consumer phải idempotent.
- Không cho phép tái sử dụng approval đã thuộc một giao dịch khác, tenant khác hoặc phiên bản khác.

Ví dụ hợp đồng API:

```http
POST /payments/{paymentId}/execute
Authorization: Bearer <access-token>
Idempotency-Key: 7e8...unique-value
Content-Type: application/json

{
  "expectedVersion": 4,
  "approvalDigest": "server-issued-reference"
}
```

Server phải tự tải giao dịch và approval, tính lại digest, kiểm tra quyền và trạng thái. `expectedVersion` giúp phát hiện cập nhật cạnh tranh; `approvalDigest` chỉ là tham chiếu để tìm bằng chứng server đã lưu, không phải giá trị do client gửi mà server mặc nhiên tin tưởng. Không đưa bí mật, OTP hay token step-up vào URL hoặc log.

## 11. Kiểm tra quyền tại thời điểm thực thi và lỗi TOCTOU

TOCTOU (time-of-check to time-of-use) xuất hiện khi điều kiện được kiểm tra ở một thời điểm nhưng tài nguyên được sử dụng sau đó, lúc trạng thái đã đổi. Ví dụ: approver có quyền lúc 10:00, bị loại khỏi nhóm lúc 10:02, nhưng giao dịch được thực thi lúc 10:05 dựa trên approval cũ.

Để giảm rủi ro:

- Xác định rõ policy nào cần đánh giá lại tại lúc `submit`, `approve` và `execute`.
- Kiểm tra membership, role, ACL, trạng thái tài khoản, hạn mức và tenant theo yêu cầu nhất quán tại thời điểm commit.
- Gắn phê duyệt với phiên bản và digest; thay đổi nội dung trọng yếu làm vô hiệu phê duyệt cũ.
- Dùng transaction/optimistic locking để kiểm tra và chuyển trạng thái không bị một request cạnh tranh chen vào.
- Với quyết định phụ thuộc dịch vụ ngoài, lưu policy version, thời điểm, nguồn dữ kiện và quy tắc hiệu lực; xác định cách xử lý khi dữ kiện đã cũ.

Không phải mọi policy đều cần gọi lại mọi dịch vụ trong cùng một transaction cơ sở dữ liệu. Hãy xác định nguồn dữ kiện có thẩm quyền, mức độ nhất quán cần thiết và khoảng trễ chấp nhận được. Với giao dịch có hậu quả lớn, khi không thể xác minh điều kiện bắt buộc, dừng thực thi và chuyển sang trạng thái cần xử lý thay vì tự nới quyền.

## 12. Audit, thông báo và quyền đặc biệt

Nhật ký kiểm toán cần trả lời được ai đã làm gì, trên tài nguyên nào, khi nào, trong tenant nào, theo policy nào và kết quả ra sao. Một audit event hữu ích thường chứa:

- `event_id`, `correlation_id`, timestamp và loại sự kiện.
- Subject ID, vai trò/nhóm liên quan tại thời điểm quyết định và tenant ID.
- Action, resource ID, transaction version và digest đã được phê duyệt.
- Quyết định allow/deny, lý do theo mã policy, policy version và nguồn dữ kiện cần thiết.
- Step-up/approval reference, approver ID, trạng thái trước/sau và idempotency key đã được che hoặc băm phù hợp.
- Kết quả thực thi, mã phản hồi từ hệ thống ngoài và thông tin đối soát.

Không ghi mật khẩu, OTP, access token, secret, dữ liệu thẻ đầy đủ hoặc toàn bộ nội dung nhạy cảm vào log. Giới hạn quyền đọc audit, bảo vệ tính toàn vẹn, đặt thời hạn lưu trữ theo chính sách và giám sát việc sửa/xóa log. Nhật ký ứng dụng hỗ trợ điều tra nhưng không thay thế kiểm soát giao dịch.

Thông báo cho người tạo và approver nên nêu trạng thái, thời hạn và các trường cần xác nhận. Nội dung thông báo không được trở thành kênh tiết lộ dữ liệu vượt quyền; liên kết trong email hoặc notification vẫn phải yêu cầu đăng nhập và kiểm tra quyền khi mở.

Với **break-glass** (truy cập khẩn cấp), chỉ cấp quyền trong phạm vi và thời gian giới hạn, yêu cầu lý do, ghi audit riêng, cảnh báo người chịu trách nhiệm và rà soát sau sự kiện. Không biến tài khoản khẩn cấp thành role thường trực hoặc cơ chế bỏ qua toàn bộ policy. Nếu cần quyền vượt quy trình thông thường, hãy xác định trước các hành động được phép, cách thu hồi và người kiểm tra độc lập.

## 13. Các lỗi thiết kế phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra đã đăng nhập | Người dùng hợp lệ gọi hành động vượt quyền | Authorization theo subject/action/resource/context tại server |
| MFA thành công được xem là quyền giao dịch | Kẻ có tài khoản vẫn vượt hạn mức hoặc tenant | Tách step-up khỏi policy cấp quyền |
| Chỉ kiểm tra quyền khi tạo bản nháp | Quyền bị thu hồi trước khi thực thi nhưng lệnh vẫn chạy | Kiểm tra lại ở các mốc nhạy cảm, nhất là commit |
| Approval chỉ gắn với ID giao dịch | Nội dung có thể bị đổi sau khi duyệt | Gắn approval với digest và version của trường trọng yếu |
| Người tạo tự phê duyệt | Một người kiểm soát toàn quy trình | Maker-checker và kiểm tra subject ID ổn định |
| Tin `role`, `limit`, `tenant_id` từ client | Người dùng tự nâng quyền hoặc hạn mức | Lấy thuộc tính từ nguồn server có thẩm quyền |
| Không chống replay/double submit | Giao dịch bị thực thi nhiều lần | Idempotency, nonce một lần và cập nhật trạng thái nguyên tử |
| Approver bị thu hồi quyền nhưng approval vẫn dùng được | Quyết định dựa trên quyền đã hết hiệu lực | Định nghĩa rõ hiệu lực approval và kiểm tra lại theo policy |
| Log chứa OTP/token hoặc dữ liệu đầy đủ | Log trở thành nguồn rò rỉ | Redact, tối thiểu hóa và phân quyền audit |
| Fail open khi PDP lỗi | Giao dịch được thực hiện khi không thể xác minh quyền | Fail closed với điều kiện bắt buộc; trạng thái lỗi rõ ràng |

## 14. Kiểm thử phân quyền giao dịch nhạy cảm

Kiểm thử cần bao gồm cả quyết định quyền, quy trình phê duyệt và tính toàn vẹn dữ liệu. Tạo fixture với hai tenant, người lập lệnh, approver cùng tenant, approver tenant khác, người dùng có hạn mức thấp, người dùng bị thu hồi membership và một giao dịch đã có approval.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người chưa xác thực gửi lệnh | Bị từ chối; không tạo hoặc thực thi giao dịch |
| Người dùng có role đọc nhưng không có `payment.submit` | Không thể gửi lệnh |
| Người tạo tự gọi endpoint approve | Bị từ chối theo maker-checker |
| Approver thuộc tenant khác | Không thể duyệt giao dịch |
| Số tiền vượt hạn mức của người tạo hoặc approver | Bị từ chối hoặc chuyển cấp theo policy |
| MFA thành công nhưng người dùng không có quyền action | Vẫn bị từ chối |
| Sửa số tiền/người nhận sau khi duyệt | Digest/version không khớp; phải duyệt lại |
| Dùng challenge hoặc approval đã hết hạn/đã tiêu thụ | Bị từ chối |
| Gửi đồng thời hai request execute | Chỉ một lần thực thi có hiệu lực |
| Tái sử dụng idempotency key với payload khác | Bị từ chối và ghi nhận bất thường |
| Thu hồi role hoặc membership trước commit | Giao dịch không được thực thi nếu policy yêu cầu quyền hiện hành |
| PDP hoặc nguồn membership bắt buộc bị lỗi | Không thực thi khi chưa xác minh được quyền |
| Client sửa `status=APPROVED` hoặc `EXECUTED` | Server bỏ qua/từ chối thay đổi trái phép |
| Hệ thống ngoài timeout sau khi nhận lệnh | Đối soát trạng thái; retry không tạo giao dịch thứ hai |
| Tài khoản break-glass được dùng | Có giới hạn, audit, cảnh báo và bước rà soát sau đó |

Một số bất biến có thể dùng trong kiểm thử tự động:

```text
assert execute(payment) implies authorize(actor, "payment.execute", payment) == ALLOW
assert execute(payment) implies payment.digest == approved_digest
assert execute(payment) implies approvals_satisfy_policy(payment)
assert execute(payment) implies payment.version == approved_version
assert count_successful_executions(idempotency_key) <= 1
assert approver_id != creator_id when maker_checker_is_required
```

Ngoài unit test cho policy, cần integration test gọi API bằng nhiều chủ thể và tenant; thử sửa payload, replay request, gửi đồng thời, thu hồi quyền giữa các bước và mô phỏng timeout. Kiểm tra audit event để bảo đảm các quyết định từ chối, phê duyệt và thực thi đều truy vết được mà không lộ bí mật.

## 15. Bài tập thực hành và checklist triển khai

**Bài tập:** Thiết kế API phê duyệt chuyển tiền cho tenant `Acme` với ba vai trò `PAYMENT_MAKER`, `PAYMENT_APPROVER` và `PAYMENT_EXECUTOR`. Người tạo được lập lệnh đến hạn mức cấu hình; giao dịch vượt hạn mức phê duyệt của một người cần hai approver khác nhau. Bản giao dịch gồm tài khoản nguồn, người nhận, số tiền, tiền tệ và phiên bản.

Hãy triển khai hoặc mô tả:

1. Policy cho `create`, `submit`, `approve`, `reject`, `cancel` và `execute` theo chủ thể, hành động, tài nguyên và ngữ cảnh.
2. Quy tắc step-up cho giao dịch có rủi ro cao; giải thích vì sao MFA không thay thế authorization.
3. Digest được tính từ dữ liệu giao dịch chuẩn hóa và được lưu cùng từng approval.
4. Máy trạng thái có kiểm soát phiên bản, hết hạn và thu hồi phê duyệt khi sửa trường trọng yếu.
5. Idempotency cho endpoint execute và cách đối soát khi hệ thống thanh toán ngoài timeout.
6. Bộ kiểm thử gồm khác tenant, tự phê duyệt, vượt hạn mức, sửa payload sau duyệt, replay và thu hồi quyền trước commit.

Trước khi triển khai thật, xác nhận các câu hỏi sau:

- Hành động nào được xếp loại nhạy cảm và ai sở hữu policy đó?
- Ai được tạo, gửi, duyệt, hủy và thực thi; có tách biệt nhiệm vụ không?
- Hạn mức được tính theo người, tài khoản, tenant và kỳ thời gian nào?
- Bằng chứng step-up và approval được ràng buộc vào chủ thể, phiên bản và nội dung nào?
- Những điều kiện quyền nào được kiểm tra lại ngay trước commit?
- Thay đổi dữ liệu hoặc policy làm approval cũ hết hiệu lực trong trường hợp nào?
- Cơ chế chống replay, xử lý đồng thời và retry có bảo đảm một lần thực thi hiệu lực không?
- Audit có đủ thông tin điều tra và được bảo vệ khỏi truy cập/sửa đổi trái phép không?

**Ghi nhớ:** Giao dịch nhạy cảm cần một chuỗi quyết định có thể kiểm chứng: chủ thể được xác thực, hành động được cấp quyền theo tài nguyên và ngữ cảnh, sự chấp thuận gắn với đúng phiên bản nội dung, quy trình phê duyệt đáp ứng chính sách, và server xác minh lại trước khi thực thi. Step-up, approval, authorization, idempotency và audit bổ trợ cho nhau để bảo vệ toàn bộ vòng đời giao dịch.
