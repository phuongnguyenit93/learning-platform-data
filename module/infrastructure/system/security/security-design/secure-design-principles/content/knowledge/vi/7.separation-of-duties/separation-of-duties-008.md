# Thiết kế approval workflow

## 1. Tại sao cần quy trình phê duyệt trong thiết kế an toàn?

**Approval workflow** (quy trình phê duyệt) là một chuỗi bước có kiểm soát để xác nhận một hành động nhạy cảm được đề xuất, được xem xét bởi người hoặc vai trò có thẩm quyền, rồi mới được thực thi. Trong **separation of duties (SoD – phân tách nhiệm vụ)**, quy trình được thiết kế để **một người không thể tự mình đề xuất, phê duyệt và hoàn tất toàn bộ một thao tác rủi ro cao** nếu chính sách yêu cầu các chủ thể độc lập.

Ví dụ, nhân viên vận hành muốn thay đổi quy tắc bảo mật ở production. Nếu cùng một tài khoản vừa tạo thay đổi vừa tự chấp thuận và triển khai, kẻ chiếm được tài khoản đó có thể nhanh chóng nới quyền truy cập. Nếu yêu cầu phải được người có trách nhiệm khác kiểm tra và hệ thống chỉ cho triển khai **đúng thay đổi đã được duyệt**, nguy cơ từ một danh tính bị lạm dụng sẽ giảm.

Bài này thuộc chương **Separation of duties** của module SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES. Nó vận dụng **đặc quyền tối thiểu, mặc định từ chối, phòng vệ chiều sâu, xử lý lỗi theo hướng an toàn**, đồng thời xác định **ranh giới tin cậy, giảm bề mặt tấn công và thẩm định quyết định kiến trúc trước triển khai**.

Kết thúc bài, người học có thể:

1. Xác định thao tác nào cần một hay nhiều người phê duyệt dựa trên tác động và phạm vi quyền.
2. Thiết kế **maker–checker**, hai người kiểm soát hoặc nhiều cấp duyệt mà không để cùng một người lách yêu cầu độc lập qua tài khoản khác.
3. Xây dựng **máy trạng thái** và điều kiện chuyển trạng thái an toàn cho yêu cầu, phê duyệt, từ chối, hết hạn, thu hồi và thực thi.
4. Ràng buộc quyết định duyệt với **đúng nội dung thay đổi** và kiểm tra lại các điều kiện khi thực thi.
5. Xử lý ủy quyền, người phê duyệt vắng mặt, timeout, thao tác đồng thời và trường hợp khẩn cấp mà không tự bỏ lớp kiểm soát.
6. Thiết kế bằng chứng kiểm toán, kiểm thử lạm dụng và bản ghi quyết định kiến trúc (ADR).

## 2. Phân tách nhiệm vụ khác với phân quyền thông thường

**Least privilege** trả lời câu hỏi: “Một người hoặc dịch vụ được làm những gì?” **Separation of duties** bổ sung: “Những bước nào **không được thực hiện hoặc chấp thuận bởi cùng một chủ thể** trong cùng một giao dịch/quy trình?” Hai nguyên tắc cùng cần thiết.

Một quản trị viên có quyền đề xuất thay đổi production có thể **không** được quyền phê duyệt đề xuất của chính mình. Một nhân viên có quyền duyệt hóa đơn có thể **không** được phép duyệt hóa đơn mà mình tạo. Do đó, việc kiểm tra riêng hai vai trò Requester và Approver chưa đủ: phải kiểm tra **quan hệ giữa hai người trong đúng yêu cầu**.

| Khái niệm | Câu hỏi bảo mật | Ví dụ |
| --- | --- | --- |
| **Phân quyền** | Chủ thể có quyền thực hiện hành động này không? | Chỉ nhóm vận hành được gửi đề nghị triển khai |
| **SoD tĩnh** | Có được nắm đồng thời hai vai trò xung đột không? | Không gán đồng thời vai trò tạo nhà cung cấp và duyệt thanh toán cho cùng người |
| **SoD động** | Có được thực hiện hai bước xung đột của cùng giao dịch không? | Một người có thể là người duyệt, nhưng không được duyệt chính yêu cầu họ tạo |
| **Dual control / four-eyes** | Có yêu cầu hai chủ thể độc lập tham gia không? | Một người đề xuất, người khác phê duyệt thay đổi cấu hình production |
| **N-of-M approval** | Cần bao nhiêu phê duyệt độc lập từ tập người đủ điều kiện? | Hai người khác nhau trong nhóm được phân công cùng duyệt thao tác nhạy cảm |
| **Phê duyệt nhiều cấp** | Có cần kiểm tra từ những trách nhiệm chuyên môn khác nhau? | Chủ dữ liệu xác nhận phạm vi; nhóm bảo mật xác nhận kiểm soát; chủ vận hành xác nhận lịch triển khai |

**Hai lần bấm “Approve” không chứng minh có hai người phê duyệt.** Cần định danh người thực, nguồn xác thực, cơ chế ủy quyền và quy tắc chống dùng nhiều tài khoản của cùng một người. Cũng không thể bảo đảm tuyệt đối chống thông đồng giữa những người được duyệt: SoD chủ yếu giới hạn khả năng một chủ thể đơn lẻ vượt qua kiểm soát, bổ sung cho giám sát và trách nhiệm giải trình.

## 3. Xây dựng mô hình đe dọa trước khi thêm nút Approve

Hãy dùng tình huống xuyên suốt: hệ thống đa tenant cho phép **xuất dữ liệu khách hàng** và **thay đổi chính sách truy cập**. Những thao tác này ảnh hưởng thông tin cá nhân, quyền truy cập dữ liệu và khả năng khắc phục sự cố. Một yêu cầu xuất dữ liệu có thể chứa: tenant, tập khách hàng, trường dữ liệu, mục đích, thời hạn liên kết tải và nơi nhận.

Các đường tấn công cần xét:

- **Tự phê duyệt:** người yêu cầu cũng có vai trò approver, hoặc sử dụng tài khoản phụ.
- **Thay nội dung sau duyệt:** người yêu cầu xin duyệt 100 bản ghi nhưng sửa thành toàn bộ khách hàng trước lúc chạy.
- **Giả mạo người duyệt:** endpoint duyệt tin tên approver trong body do client gửi.
- **Chạy lặp:** cùng một yêu cầu được thực thi nhiều lần vì retry, double-click hoặc xử lý hàng đợi trùng.
- **Duyệt khi đã hết quyền:** người duyệt bị thu hồi vai trò nhưng một phiên/cached decision vẫn chấp nhận.
- **Duyệt theo thông tin cũ:** tài nguyên, phạm vi tenant hoặc chính sách thay đổi sau lúc duyệt.
- **Lách workflow:** gọi trực tiếp API thực thi hoặc thay đổi DB mà không qua kiểm tra phê duyệt.
- **Lợi dụng tình huống lỗi:** dịch vụ approval timeout khiến ứng dụng tạm coi yêu cầu là đã duyệt.
- **Xung đột lợi ích:** approver có quan hệ với lợi ích của yêu cầu, là người nhận dữ liệu hoặc chủ thể hưởng lợi trực tiếp theo chính sách.

Các **ranh giới tin cậy** trong quy trình gồm: người dùng → API; API → dịch vụ danh tính và phân quyền; dịch vụ workflow → kho yêu cầu; workflow → bộ thực thi/queue; bộ thực thi → dữ liệu hoặc hạ tầng. Người duyệt có tài khoản hợp lệ không tự chứng minh nội dung đã duyệt chưa bị sửa.

~~~mermaid
flowchart LR
    R[Requester] -->|Tạo đề nghị| API[Workflow API]
    A[Approver độc lập] -->|Xem và quyết định| API
    API --> IDP[Danh tính / Policy]
    API --> DB[(Kho yêu cầu, quyết định, audit)]
    API -->|Chỉ khi đủ điều kiện| Q[Hàng đợi thực thi]
    Q --> W[Executor / PEP]
    W -->|Kiểm tra trạng thái và quyền lại| DB
    W -->|Hành động được phép| SYS[(Dữ liệu hoặc Production)]
~~~

**Điểm kiểm soát cuối cùng phải nằm gần thao tác thực tế.** Ngay cả khi UI đã chặn nút “Deploy”, một API deploy không kiểm tra yêu cầu được duyệt vẫn tạo đường tắt nguy hiểm.

## 4. Xác định phạm vi, mức rủi ro và chính sách duyệt

Không phải thao tác nào cũng cần hai hoặc ba phê duyệt. Đặt quá nhiều bước không phù hợp có thể tạo thói quen bấm duyệt máy móc, đồng thời kéo dài thời gian triển khai. Hãy chọn yêu cầu theo **tài sản, tác động, khả năng đảo ngược, phạm vi và khả năng khôi phục**.

| Loại thao tác | Rủi ro ví dụ | Chính sách duyệt minh họa | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Sửa nhãn hiển thị không nhạy cảm | Thấp | Có thể dùng kiểm tra code thông thường | Test chức năng, lịch sử thay đổi |
| Thay đổi cấu hình quyền của một nhóm | Trung bình/cao | Người đề xuất khác người duyệt có thẩm quyền | Ghi phạm vi và danh sách quyền cũ/mới |
| Xuất dữ liệu cá nhân số lượng lớn | Cao | Chủ dữ liệu duyệt, có thể cần thêm người kiểm tra theo chính sách | Mục đích, tập dữ liệu, người nhận, hạn lưu |
| Cấp quyền quản trị production | Cao | Chủ dịch vụ + người độc lập được ủy quyền | Quyền tối thiểu, thời hạn, xác thực tăng cường |
| Vô hiệu hóa một kiểm soát phòng vệ | Rất cao | Phê duyệt từ vai trò độc lập với người triển khai theo chính sách | Lý do, kiểm soát bù, hạn, rollback |
| Thu hồi khóa lộ hoặc cô lập tài khoản bị chiếm | Khẩn cấp | Kịch bản phản ứng sự cố đã duyệt trước, kiểm soát tương xứng | Phát cảnh báo, giới hạn hành động, rà soát hậu kiểm |

Đây là **ví dụ phân loại**, không phải ngưỡng chuẩn chung. Nhóm cần xác định ai có thẩm quyền duyệt, số lượng người cần duyệt, các vai trò phải khác nhau, thời gian hiệu lực và điều kiện từ chối theo rủi ro thực tế.

Một chính sách rõ ràng thường chỉ ra:

1. **Action và resource:** hành động nào, áp dụng lên tài nguyên/tenant nào.
2. **Requester eligibility:** ai được tạo yêu cầu.
3. **Approver eligibility:** vai trò, nhóm, cấp thẩm quyền, phạm vi tài nguyên và xung đột lợi ích.
4. **Separation constraints:** những chủ thể nào không thể đồng thời giữ các bước; người duyệt có cần khác người thực thi không.
5. **Quorum hoặc thứ tự:** bao nhiêu quyết định, có cần từ những nhóm chuyên môn khác nhau hay theo trình tự không.
6. **Validity:** hiệu lực bao lâu, thay đổi nội dung hay chính sách có làm mất hiệu lực không.
7. **Execution constraints:** có được chạy nhiều lần không, có giới hạn khối lượng, thời gian hoặc môi trường không.
8. **Failure behavior:** thiếu người duyệt, lỗi hạ tầng, tranh chấp trạng thái, sự cố khẩn cấp sẽ dẫn tới hành vi gì.

**Quy tắc mặc định:** khi không có chính sách phê duyệt phù hợp hoặc không xác minh được điều kiện, hệ thống không cho thực thi thao tác nhạy cảm. Quyền cấp cho workflow service hay executor cũng cần giới hạn theo hành động và tài nguyên.

## 5. Thiết kế máy trạng thái có điều kiện chuyển rõ ràng

Một luồng duyệt không nên chỉ có cờ nhị phân approved=true/false. Ít nhất phải phân biệt **yêu cầu đang chờ, đã bị từ chối, đã đủ phê duyệt, đã hết hạn, đã bị rút, đang thực thi, hoàn thành và thực thi lỗi**.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Gửi yêu cầu hợp lệ
    Pending --> Approved: Đủ số quyết định độc lập, đúng policy
    Pending --> Rejected: Bị từ chối theo quy tắc
    Pending --> Cancelled: Requester rút
    Pending --> Expired: Hết hạn
    Approved --> Executing: Executor nhận và kiểm tra lại
    Approved --> Cancelled: Thu hồi trước khi chạy
    Approved --> Expired: Hết hiệu lực trước khi chạy
    Executing --> Succeeded: Thao tác hoàn thành
    Executing --> Failed: Thất bại có ghi nhận
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Succeeded --> [*]
    Failed --> [*]
~~~

Trên thực tế có thể có trạng thái **PendingSecondApproval**, **PausedForRevalidation** hoặc **CompensationRequired**. Số trạng thái tùy nghiệp vụ; điều quan trọng là **mọi chuyển trạng thái có guard**, được kiểm soát bởi máy chủ và có lịch sử kiểm toán.

| Chuyển trạng thái | Điều kiện bắt buộc | Nếu không đạt |
| --- | --- | --- |
| Draft → Pending | Requester có quyền yêu cầu; nội dung hợp lệ, định danh tài nguyên đầy đủ | Từ chối tạo yêu cầu chờ |
| Pending → Approved | Đủ quorum; approver đủ quyền, độc lập và phê duyệt **đúng phiên bản** yêu cầu | Giữ Pending hoặc ghi quyết định bị từ chối hợp lệ |
| Pending → Rejected | Người từ chối có quyền; lý do được ghi nhận | Không thay trạng thái tùy tiện |
| Approved → Executing | Approval còn hiệu lực; nội dung không đổi; policy và quyền thực thi còn hợp lệ | Không thực hiện tác vụ |
| Approved → Expired/Cancelled | Hết hiệu lực hoặc người có quyền hủy theo quy tắc | Không được tái sử dụng approval |
| Executing → Succeeded/Failed | Bộ thực thi có chứng cứ kết quả; xử lý idempotent | Giữ trạng thái cần đối soát nếu chưa biết tác động |

**Nếu thay đổi payload sau duyệt, hãy phát hành một phiên bản yêu cầu mới và đánh giá lại các phê duyệt.** Không giữ lại dấu duyệt cho nội dung chưa từng được approver nhìn thấy, trừ khi chính sách định nghĩa rõ thay đổi vô hại nào không làm mất hiệu lực và được kiểm tra tự động.

## 6. Thiết kế dữ liệu: quyết định gắn với đúng nội dung đã duyệt

Một hệ thống duyệt cần lưu được thông tin mà các bên đã thực sự xem xét, đồng thời chống tráo đổi nội dung khi gửi đến executor.

| Trường trong yêu cầu | Mục đích |
| --- | --- |
| request_id, action | Định danh duy nhất và hành động nghiệp vụ |
| requester_principal_id | Danh tính đáng tin lấy từ phiên xác thực máy chủ |
| resource_id, tenant_id, environment | Phạm vi đích, ranh giới dữ liệu và môi trường |
| canonical_payload / immutable snapshot | Nội dung chính xác phải được thực thi |
| request_version, payload_digest | Phát hiện việc thay nội dung và ràng buộc quyết định với một phiên bản |
| policy_id, policy_version | Biết chính sách nào chi phối quyết định; cách xử lý policy drift |
| required_approver_roles, quorum, conflicts | Điều kiện độc lập và số người duyệt |
| created_at, expires_at, execution_window | Vòng đời và giới hạn thời gian |
| status, state_version | Chống cập nhật tranh chấp, hỗ trợ máy trạng thái |
| business_justification, impact, rollback_plan | Bối cảnh để người duyệt quyết định |
| audit_correlation_id | Liên kết yêu cầu, quyết định và thao tác thực hiện |

Mỗi quyết định phê duyệt nên có **approver_principal_id**, thời điểm, hành động Approve/Reject, phiên bản yêu cầu, digest payload, kết quả kiểm tra thẩm quyền, trạng thái xác thực tăng cường nếu áp dụng và lý do phù hợp. Dữ liệu kiểm toán phải được bảo vệ chống sửa/xóa trái phép; không cần nhúng token hoặc bí mật vào bản ghi.

**Digest (hash) chỉ có ích khi được tính trên biểu diễn chuẩn hóa xác định và nội dung gốc được bảo vệ.** Nếu cho phép sửa bản ghi gốc hoặc metadata trước khi hash mà không có kiểm tra quyền, digest không tự tạo tính toàn vẹn. Với tham chiếu tới tài nguyên có thể thay đổi, hãy lưu snapshot cần duyệt hoặc phiên bản tài nguyên và kiểm tra lại trước lúc thực thi.

Ví dụ yêu cầu xuất dữ liệu dưới dạng JSON để minh họa:

~~~json
{
  "request_id": "req-7342",
  "action": "customers.export",
  "requester_principal_id": "employee-24",
  "tenant_id": "tenant-a",
  "resource_scope": "assigned-cases",
  "fields": ["customer_id", "order_status"],
  "recipient": "internal-controlled-storage",
  "reason": "Doi soat khieu nai",
  "request_version": 3,
  "policy_version": "sec-approval-v5",
  "expires_at": "2027-01-15T10:00:00Z"
}
~~~

Các giá trị trên chỉ là dữ liệu minh họa. Danh tính requester cần được đặt từ kết quả xác thực phía máy chủ; mọi trường người gọi có thể nhập phải được kiểm tra và người duyệt cần thấy rõ phạm vi, trường dữ liệu, đích nhận và hậu quả.

### Một approval hợp lệ cần đủ những gì?

Không nên kiểm tra đơn giản số dòng approver đã bấm Approve. Cần xác minh:

- Mỗi quyết định đến từ danh tính đã xác thực và có quyền duyệt **tại thời điểm cần thiết**.
- Người phê duyệt thỏa **quy tắc độc lập** so với requester, các approver khác và executor khi có yêu cầu.
- Quyết định áp dụng đúng request_id, phiên bản và nội dung cần thực thi.
- Không có yêu cầu từ chối, rút, hết hạn, thay đổi chính sách hoặc trạng thái làm approval không còn hợp lệ.
- Các yêu cầu bổ sung như quorum, nhóm chức năng khác nhau, xác thực lại, giới hạn thời gian đều đã được đáp ứng.

Nếu chính sách thay đổi giữa lúc xin duyệt và lúc thực thi, cần định nghĩa rõ **chính sách hiện hành có được ưu tiên**, approval cũ phải đánh giá lại khi nào và thay đổi mức nhạy cảm có yêu cầu phê duyệt lại không. Không âm thầm dùng phiên bản policy cũ để mở rộng quyền.

## 7. Thực thi quy tắc độc lập ở backend

**Frontend chỉ hỗ trợ hiển thị quy trình**, không phải nơi quyết định ai được phê duyệt. Một người có thể sửa request, gọi endpoint trực tiếp hoặc bỏ qua màn hình xác nhận. API tiếp nhận quyết định phải tự kiểm tra danh tính, quyền, trạng thái và quan hệ với yêu cầu.

Một chính sách ví dụ: yêu cầu xuất dữ liệu nhạy cảm cần **một chủ dữ liệu** và **một đại diện bảo mật**, là **hai người khác nhau** và **đều khác requester**. Người có nhiều vai trò không được tính thành hai approver. Với hành động thay đổi policy, có thể bổ sung điều kiện executor khác requester hoặc khác approver, tùy mức rủi ro đã xác định.

~~~python
# Giả mã minh họa kiểm soát quy trình. Các hàm phụ và giao dịch
# cần được triển khai phù hợp hệ thống thực tế.

REQUIRED_GROUPS = {"data_owner", "security_reviewer"}


def approve_request(authenticated_actor, request_id, expected_version):
    # Thực thi nguyên tử: khóa/kiểm tra version để tránh race condition.
    with transaction() as tx:
        req = tx.load_request_for_update(request_id)
        if req is None or req.state != "Pending":
            return denied("request_not_pending")
        if req.state_version != expected_version:
            return conflict("request_changed")
        if now() >= req.expires_at:
            tx.mark_expired(req)
            return denied("request_expired")

        # Identity luôn lấy từ phiên đáng tin; không nhận actor_id
        # từ request body do client tự đặt.
        if not authenticated_actor or not authenticated_actor.authenticated:
            return denied("unauthenticated")
        if same_human(authenticated_actor.id, req.requester_id):
            return denied("self_approval")

        # Kiểm tra quyền duyệt cho đúng tài nguyên/tenant và hành động.
        group = eligible_approval_group(
            authenticated_actor, req.action, req.tenant_id, req.resource_id
        )
        if group not in REQUIRED_GROUPS:
            return denied("approver_not_eligible")

        decisions = tx.load_decisions(req.id, req.request_version)
        if any(same_human(authenticated_actor.id, d.approver_id)
               for d in decisions):
            return denied("same_person_already_approved")
        if not check_conflicts_of_interest(authenticated_actor, req):
            return denied("conflict_of_interest")

        tx.add_decision(
            request_id=req.id,
            request_version=req.request_version,
            payload_digest=req.payload_digest,
            actor_id=authenticated_actor.id,
            approval_group=group,
            decision="Approve",
        )

        # Tính quorum từ các quyết định hợp lệ, mỗi người chỉ được
        # đếm một lần và mỗi nhóm chuyên môn phải có đại diện.
        decisions = tx.load_decisions(req.id, req.request_version)
        if has_distinct_eligible_approvers(decisions, REQUIRED_GROUPS, req):
            tx.transition(req, from_state="Pending", to_state="Approved")

    return accepted("decision_recorded")
~~~

**Lưu ý quan trọng về giả mã:** kiểm tra quyền và quan hệ độc lập cần dùng dữ liệu đáng tin, có thể phải truy vấn dịch vụ IAM hoặc policy engine. Nếu dịch vụ đó không khả dụng, **không ghi một approval được coi là hợp lệ**. Để tránh khoảng trống giữa kiểm tra và ghi, hệ thống cần chiến lược nhất quán: giao dịch ở kho trạng thái, khóa phiên bản, sự kiện chính sách có hiệu lực, cùng quy tắc đánh giá lại trước lúc thực thi. Mã trên mô tả guard nghiệp vụ, không thể tự đảm bảo giao dịch phân tán giữa nhiều hệ thống.

### Kiểm tra theo con người thực, không chỉ theo tên tài khoản

Chính sách “requester_id khác approver_id” có thể bị lách nếu một người sở hữu hai tài khoản, dùng chức năng impersonation hoặc duyệt qua một tài khoản dịch vụ. Khi yêu cầu tính độc lập cao, tổ chức cần:

- Ánh xạ các tài khoản được phép về **danh tính cá nhân ổn định** và có quy tắc đối với tài khoản được chia sẻ hoặc alias.
- Không cho tài khoản máy hoặc tài khoản dùng chung làm approver là người, trừ trường hợp chính sách xác định rõ một bước **kiểm soát tự động** riêng biệt.
- Kiểm soát tính năng “login as”, ủy quyền hoặc hành động thay mặt; ghi cả **người thực hiện** và **người được đại diện**.
- Với approval nhạy cảm, cân nhắc **xác thực lại/step-up authentication** có hiệu lực ngắn trước khi ghi quyết định.
- Dùng quyền duyệt theo tài nguyên, tenant và hành động; một role approver chung không mặc nhiên có quyền duyệt tất cả.

Việc xác thực mạnh hoặc hai tài khoản khác nhau không thay thế quy tắc **xung đột lợi ích**. Một người có thể không phải requester nhưng vẫn hưởng lợi trực tiếp từ thay đổi; điều này cần xử lý trong policy của nghiệp vụ.

## 8. Thực thi sau phê duyệt: chống tráo nội dung và chạy lặp

Trong kiến trúc có hàng đợi, bước duyệt và bước thực thi thường cách nhau theo thời gian. Một khi trạng thái chuyển thành Approved, executor **không** được chỉ tin vào thông điệp “request đã được duyệt” đến từ queue. Trước khi thực thi cần lấy bản yêu cầu chuẩn từ kho đáng tin và kiểm tra lại:

1. Request còn Approved và chưa bị hủy, từ chối hoặc hết hạn.
2. Đúng request ID, phiên bản, digest và snapshot nội dung đã được phê duyệt.
3. Quorum, danh tính approver và quy tắc SoD thỏa điều kiện hiện hành; không có quyết định nào bị vô hiệu.
4. Thông tin tài nguyên, tenant, môi trường và trạng thái nghiệp vụ vẫn nằm trong phạm vi được duyệt.
5. Executor có quyền thực thi riêng, không dùng đặc quyền của người duyệt để thực hiện mọi thao tác.
6. Thao tác chưa được thực thi thành công trước đó, trừ khi yêu cầu nêu rõ hành động có thể lặp.

~~~python
def execute_approved_change(executor, request_id, execution_id):
    with transaction() as tx:
        req = tx.load_request_for_update(request_id)

        if req is None or req.state != "Approved":
            return denied("not_approved")
        if now() >= req.expires_at:
            tx.mark_expired(req)
            return denied("expired")
        if not permitted_executor(executor, req):
            return denied("executor_not_authorized")
        if not valid_quorum_and_separation(req, tx.load_decisions(req.id)):
            return denied("invalid_approval")
        if digest(req.canonical_payload) != req.payload_digest:
            return denied("payload_mismatch")
        if not resource_still_matches_approved_scope(req):
            return denied("scope_changed")
        if not policy_allows_execution_now(req, executor):
            return denied("current_policy_rejects")

        # Chỉ một execution_id/request được chuyển sang Executing.
        # Unique constraint/CAS tại DB bảo vệ trước thực thi đồng thời.
        if tx.execution_already_recorded(request_id, execution_id):
            return existing_execution_result(request_id, execution_id)
        tx.reserve_execution(request_id, execution_id)
        tx.transition(req, from_state="Approved", to_state="Executing")
        tx.add_outbox_event("ApprovedChangeReserved", req.id, execution_id)

    # Worker xử lý event sau commit, bằng danh tính workload giới hạn.
    # Đích thực thi vẫn kiểm tra idempotency và ràng buộc nghiệp vụ.
    return accepted("queued_for_execution")
~~~

**Vì sao nên dùng transactional outbox?** Nếu ứng dụng vừa đổi trạng thái database vừa gửi thông điệp queue mà hai thao tác không có một giao dịch chung, có thể xảy ra trạng thái đã Approved/Executing nhưng không có job, hoặc job đã gửi nhưng trạng thái không được ghi. Outbox cho phép ghi sự kiện cùng giao dịch với việc đổi trạng thái, rồi phát đi có retry. Dù vậy, **delivery có thể lặp**; executor và hệ thống đích vẫn cần kiểm soát idempotency.

### Tránh hiệu ứng TOCTOU

**Time-of-check/time-of-use** là khoảng cách giữa lúc kiểm tra và lúc sử dụng kết quả. Một approval có thể hợp lệ lúc 10:00 nhưng tài nguyên bị chuyển tenant hoặc quyền approver bị thu hồi lúc 10:05. Quy trình phải định nghĩa:

- **Cái gì bị đóng băng:** payload, tập trường dữ liệu, đối tượng đích, giới hạn tiền, người nhận, môi trường.
- **Cái gì phải kiểm tra lại:** quyền hiện hành, trạng thái tài nguyên, điều kiện nghiệp vụ, hiệu lực quyết định, chính sách mới nếu bắt buộc.
- **Khi nào yêu cầu bị vô hiệu:** payload khác digest, vượt ngưỡng được duyệt, tài nguyên đổi chủ sở hữu hoặc policy yêu cầu duyệt lại.
- **Cách bảo vệ cạnh tranh:** giao dịch, khóa hàng, compare-and-swap trên state_version, ràng buộc ở DB hoặc kiểm tra version ở hệ thống đích.

Ví dụ với khoản hoàn tiền, nếu approver duyệt tối đa 5.000.000 đồng cho giao dịch A, executor phải bị chặn khi request bị đổi thành 50.000.000 đồng hoặc chuyển sang giao dịch B. Một approval không cấp quyền cho mọi giá trị cùng loại hành động.

## 9. Ủy quyền, thay thế người duyệt và xung đột lợi ích

Trong đời thực, approver có thể nghỉ phép, rời tổ chức hoặc thiếu thẩm quyền cho một yêu cầu. **Ủy quyền duyệt (delegation)** cần được thiết kế như một chính sách cấp quyền có phạm vi và hạn, không phải đường tắt cho requester tự chọn người thay.

Một bản ghi ủy quyền nên gồm:

| Trường | Mục đích |
| --- | --- |
| delegator, delegate | Người có quyền và người được ủy quyền |
| permitted_actions, resource_scope | Loại yêu cầu và tài nguyên được phép duyệt thay |
| valid_from, valid_until | Thời gian hiệu lực |
| issuer/approver_of_delegation | Người có thẩm quyền thiết lập ủy quyền |
| conflict_constraints | Không cấp quyền tự duyệt hoặc vượt yêu cầu độc lập |
| audit_reason, revocation | Lý do, cách thu hồi và theo dõi |

**Ví dụ xung đột:** A tạo yêu cầu, B là người duyệt được phân công, B ủy quyền cho A trong lúc nghỉ phép. Nếu hệ thống chỉ kiểm tra “A có delegation từ B” mà không xét A chính là requester, A đã vượt qua phân tách nhiệm vụ. Phải đánh giá quy tắc xung đột **sau khi giải quyết ủy quyền**, theo danh tính thực của người bấm duyệt.

Khi cần hai phê duyệt từ hai phòng ban, hai người khác nhau nhưng đều dùng cùng một chuỗi quyền thay mặt không nhất thiết thỏa điều kiện độc lập. Chính sách phải chỉ rõ yêu cầu **phân tách cá nhân**, **phân tách chức năng**, hoặc cả hai.

Với người duyệt không còn đủ quyền giữa chừng, hệ thống cần định nghĩa: quyết định đã ghi có giữ nguyên trong thời hạn được duyệt hay phải đánh giá lại ngay? Quyền nhạy cảm cao hoặc thay đổi policy có thể yêu cầu đánh giá lại. Trong mọi trường hợp, **quyết định hết hạn hoặc bị thu hồi rõ ràng không được tự động dùng tiếp**.

### Không đủ người duyệt thì làm gì?

Nếu policy yêu cầu hai người độc lập nhưng hiện chỉ có một người đủ điều kiện, trạng thái phải là **Pending / chờ phương án thay thế hợp lệ**, hoặc Expired khi hết hạn. Không tự giảm quorum xuống một, không dùng tài khoản máy để “đủ số”, không để requester tự duyệt. Đội vận hành cần cơ chế thay thế được thiết kế sẵn hoặc quy trình khẩn cấp riêng với phạm vi và giám sát tương xứng.

## 10. Lỗi và trạng thái bất thường phải fail secure

Lỗi workflow có thể xuất hiện tại nhiều điểm: IAM không phản hồi, người duyệt không nhận thông báo, database tranh chấp trạng thái, queue phát thông điệp lặp hoặc thời gian phê duyệt hết hạn.

| Sự cố | Hành vi nguy hiểm | Thiết kế an toàn |
| --- | --- | --- |
| PDP/IAM không xác minh được vai trò approver | Coi đã đăng nhập là đủ để duyệt | Không ghi approval hợp lệ; thông báo lỗi dịch vụ |
| Policy số người duyệt bị thiếu | Tạm giảm quorum | Dùng policy an toàn còn hiệu lực theo điều kiện, nếu không thì không thực thi |
| Request hết hạn khi đang chờ | Tự chuyển Approved để tránh tắc việc | Hết hiệu lực; tạo yêu cầu mới nếu cần |
| Người duyệt từ chối | Chỉ đếm các nút Approve và bỏ qua Reject | Xử lý theo quy tắc từ chối đã định nghĩa trước |
| Approver ấn đồng thời trên hai thiết bị | Đếm thành hai phê duyệt | Dedupe theo danh tính thực và request_version |
| Payload bị chỉnh sau một approval | Giữ dấu duyệt cũ | Vô hiệu/phê duyệt lại theo phiên bản mới |
| Execution service không kết nối được DB | Tin queue là Approved | Không thực thi nếu không xác minh được trạng thái và payload |
| Job phát hai lần | Thực thi cùng yêu cầu hai lần | Reservation duy nhất, idempotency, kiểm tra trạng thái đích |
| Một approval bị thu hồi trước khi chạy | Dùng approval cũ trong cache | Kiểm tra lại hiệu lực tại executor; chặn |
| Đồng hồ lệch giữa service | Dùng approval đã hết hạn | Nguồn thời gian đáng tin, giới hạn clock skew, xử lý hết hạn bảo thủ |
| Phát thông báo thất bại | Bỏ qua bước duyệt vì không liên hệ được | Vẫn Pending; cảnh báo và có đường chuyển việc hợp lệ |
| Lỗi ghi audit | Coi thao tác nhạy cảm đã được phê duyệt/đã chạy mà không có dấu vết | Định nghĩa nghĩa vụ audit bắt buộc và xử lý không thực thi khi không thể ghi bằng chứng cần thiết |

**Fail secure không đồng nghĩa mọi lỗi trả HTTP 403.** Thiếu quyền hợp lệ có thể trả 403; mất dịch vụ xét quyền/ghi trạng thái có thể trả 503; xung đột state_version có thể trả 409. Điều quan trọng là **không có hành động được bảo vệ xảy ra khi thiếu đủ điều kiện**. Mã lỗi và thông điệp cho người dùng nên phù hợp nhưng không tiết lộ chi tiết nội bộ hoặc bí mật.

### Quy trình khẩn cấp và break-glass

Một số thao tác an toàn không thể chờ đủ hai phê duyệt thông thường, ví dụ cô lập khóa đã bị lộ hoặc ngừng một tài khoản bị chiếm quyền. Cần **kịch bản khẩn cấp được phê duyệt trước**: xác định hành động có thể làm, người được kích hoạt, thời hạn, xác thực mạnh, giám sát, cảnh báo, kiểm toán và rà soát sau sự kiện.

Không dùng một cờ toàn cục kiểu “approval_disabled=true” để biến mọi thao tác thành tự duyệt. Có thể xây một luồng khẩn cấp **riêng biệt, quyền hẹp, thời hạn ngắn và được ghi nhận**, với các kiểm soát bù phù hợp. Việc khẩn cấp không làm hợp pháp hóa một request vượt phạm vi.

## 11. Giao diện phê duyệt phải giúp người duyệt hiểu quyết định

Người duyệt thường thiếu thời gian; nếu giao diện chỉ có nút **Approve** và nhãn “thay đổi cấu hình”, dễ xuất hiện **rubber stamping** (duyệt theo thói quen). Thiết kế trải nghiệm phê duyệt cũng là một phần của kiểm soát bảo mật.

Một trang duyệt tốt cần trình bày:

- **Ai đề xuất**, vai trò và đơn vị liên quan; có dấu hiệu xung đột lợi ích không.
- **Thay đổi gì** ở tài nguyên, tenant, môi trường nào; phạm vi dữ liệu hoặc số tiền.
- **Khác biệt trước/sau** với thay đổi cấu hình, danh sách quyền hoặc hạ tầng; định dạng dễ kiểm tra.
- **Lý do và tác động**, mức rủi ro, ảnh hưởng dự kiến và kế hoạch rollback.
- **Phiên bản và thời hạn** yêu cầu; dấu hiệu nội dung thay đổi sau lần xem gần nhất.
- **Ai khác đã duyệt**, họ duyệt ở vai trò nào, bước còn thiếu và quyết định Reject nếu có.
- **Hành động rõ ràng:** Approve, Reject, Request changes; yêu cầu lý do khi cần theo policy.

Thông báo email hoặc chat có thể dùng để nhắc người duyệt, nhưng **bấm một liên kết chưa được xác thực không nên tự tạo quyết định phê duyệt**. Người duyệt cần vào kênh đã xác thực, nhìn đúng nội dung đã khóa và xác nhận. Với yêu cầu nhạy cảm, thực hiện bước xác thực tăng cường và bảo vệ chống thao tác nhầm.

**Ví dụ:** với yêu cầu đổi quyền từ “read” thành “admin” trên một kho dữ liệu, giao diện cần làm nổi bật quyền tăng lên, môi trường production, tenant bị ảnh hưởng và lý do. Dòng chữ “Cập nhật nhóm” không đủ để người duyệt đưa ra quyết định có trách nhiệm.

## 12. Audit và quan sát: chứng minh được ai đã duyệt điều gì

Khi xảy ra sự cố, đội điều tra cần trả lời: yêu cầu gốc là gì, ai tạo, ai duyệt, dựa trên quyền nào, nội dung nào đã được duyệt, ai thực thi, kết quả gì, có thay đổi giữa các bước hay không?

| Sự kiện cần ghi | Dữ liệu tối thiểu |
| --- | --- |
| RequestCreated / Submitted | request_id, actor, action, resource scope, version, digest, thời điểm |
| ApprovalRecorded / Rejected | approver thực, vai trò duyệt, phiên bản, digest, quyết định, thời điểm |
| RequestAmended / Cancelled / Expired | ai thao tác, phiên bản trước/sau, nguyên nhân và trạng thái |
| Approved | bằng chứng quorum và phiên bản policy |
| ExecutionReserved / Started | executor, execution_id, request_id, phiên bản, điều kiện kiểm tra |
| ExecutionSucceeded / Failed | tác động thực tế, kết quả, mã lỗi, thông tin đối soát |
| DelegationChanged / AccessRevoked | người ủy quyền/được ủy quyền, phạm vi, thời hạn, lý do |
| EmergencyInvoked | chủ thể, phạm vi, thời gian, kiểm soát thay thế và kết quả rà soát |

Nhật ký cần có **correlation ID** liên kết nhiều dịch vụ, đồng hồ đồng bộ trong phạm vi cần thiết và quyền đọc/sửa giới hạn. Có thể dùng kho audit append-only hoặc biện pháp bảo vệ tính toàn vẹn phù hợp mức rủi ro. Không ghi access token, mật khẩu, secret hoặc dữ liệu cá nhân không cần thiết vào bản ghi audit.

Các chỉ số quan sát có ích gồm: số yêu cầu chờ theo mức rủi ro, tuổi yêu cầu, tỷ lệ bị từ chối/hết hạn, lỗi kiểm tra quyền, xung đột phiên bản, số lần chặn tự duyệt, lỗi thực thi, số thao tác khẩn cấp và tỷ lệ request cần phê duyệt lại do payload thay đổi. Đừng coi thời gian duyệt nhanh là mục tiêu duy nhất: tỷ lệ duyệt quá cao hoặc mọi yêu cầu đều được duyệt tức thì cũng có thể báo hiệu quy trình hình thức.

**Phân tách trách nhiệm khi vận hành audit:** một người có quyền thực thi thao tác nhạy cảm không nên có khả năng tự xóa/sửa toàn bộ dấu vết của chính thao tác đó. Kiểm soát này hỗ trợ điều tra và giảm hậu quả khi một danh tính bị chiếm quyền.

## 13. Kiểm thử hành vi SoD, không chỉ số lượng phê duyệt

Kiểm thử của một approval workflow cần xác minh **tài sản thực sự được bảo vệ**: không có lệnh triển khai trái quyền, không xuất dữ liệu khi thiếu quorum, không thực hiện thay đổi vượt payload đã duyệt. Một API trả mã lỗi có thể vẫn nguy hiểm nếu đã ghi dữ liệu hoặc đẩy lệnh vào queue trước khi kiểm tra.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| A01 | Requester tạo yêu cầu hợp lệ | Chuyển Draft → Pending, payload/version được khóa |
| A02 | Người duyệt đủ quyền, khác requester, đúng nhóm | Ghi được quyết định trên đúng phiên bản |
| A03 | Requester tự bấm Approve bằng tài khoản yêu cầu | Bị từ chối; không tính quorum |
| A04 | Cùng người dùng tài khoản thứ hai để duyệt | Không được tính là người độc lập khi chính sách yêu cầu khác cá nhân |
| A05 | Một người có cả vai trò data owner và security reviewer | Không được tính thành hai phê duyệt |
| A06 | Hai người nhưng cùng nhóm, policy yêu cầu hai nhóm chức năng | Không chuyển Approved |
| A07 | Approver không thuộc tenant/phạm vi tài nguyên | Không được duyệt |
| A08 | Approver bị thu hồi quyền hoặc delegation hết hạn | Không tạo quyết định có hiệu lực |
| A09 | A ủy quyền cho requester duyệt thay | Vẫn chặn tự duyệt |
| A10 | Đủ hai phê duyệt hợp lệ, khác cá nhân/nhóm | Chuyển Approved đúng một lần |
| A11 | Request đã có một duyệt rồi payload đổi trường dữ liệu/recipient | Phê duyệt cũ không tự áp dụng cho bản mới |
| A12 | Request Approved nhưng hết hạn trước khi executor chạy | Không thực thi; trạng thái và audit phản ánh hết hạn |
| A13 | Request Approved bị hủy trước khi chạy | Không thể thực thi từ event queue cũ |
| A14 | Request có quyết định Reject theo policy | Không thể vượt qua Reject bằng cách cộng thêm Approve |
| A15 | Hai approver bấm đồng thời trên cùng request_version | Không đếm trùng; khóa/version duy trì trạng thái nhất quán |
| A16 | Queue gửi event thực thi trùng hoặc retry | Tác động nghiệp vụ xảy ra tối đa theo quy tắc idempotency |
| A17 | Executor thay action, tenant hoặc số tiền so với bản duyệt | Chặn do mismatch scope/digest |
| A18 | Gọi thẳng endpoint thực thi, bỏ qua UI/workflow | Bị chặn nếu thiếu bằng chứng approval |
| A19 | IAM/PDP hoặc kho request timeout | Không tự chuyển sang Approved hoặc thực thi |
| A20 | Policy thay đổi theo hướng nghiêm ngặt hơn trước thực thi | Áp dụng quy tắc đánh giá lại đã duyệt; không dùng approval cũ để vượt policy mới |
| A21 | Request đã thực thi một lần được gửi lại cùng execution_id | Không có tác động trùng; trả trạng thái đã ghi nhận |
| A22 | Chức năng khẩn cấp được kích hoạt | Chỉ cho phép hành động trong danh mục, thời gian và phạm vi đã phê duyệt trước; audit đầy đủ |
| A23 | Không ghi được bằng chứng audit bắt buộc | Không thực hiện thao tác nhạy cảm nếu thiếu nghĩa vụ bắt buộc |
| A24 | Hai tài khoản có quyền nhưng người duyệt đang impersonate requester | Quy tắc danh tính thực và xung đột lợi ích được kiểm tra |

### Kiểm thử bất biến bằng trạng thái dữ liệu

Với thao tác xuất dữ liệu, sau mỗi tình huống từ chối phải kiểm tra:

1. Không có file export mới chứa dữ liệu nhạy cảm.
2. Không có liên kết tải hoặc thông báo phát hành dữ liệu được tạo.
3. Không có job xuất dữ liệu đang chờ hoặc đã thực thi trái quyền.
4. Yêu cầu, quyết định, phiên bản, lý do bị từ chối và dấu vết đều nhất quán.
5. Sau khi xử lý một trường hợp lỗi, yêu cầu hợp lệ độc lập vẫn thực hiện được theo đúng chính sách.

Với thay đổi cấu hình production, kiểm tra trạng thái cấu hình **trước và sau**, phiên bản deploy, sự kiện triển khai và kết quả rollback nếu phát sinh lỗi. Một ca kiểm thử chỉ so sánh HTTP 403/409/503 là chưa đủ để khẳng định không có tác động.

Đối với kiểm thử đồng thời, nên chủ động tạo **đụng độ cập nhật state_version** và **gửi trùng queue event**, sau đó xác minh các ràng buộc duy nhất tại kho lưu trữ. Với hệ thống phân tán, cần thử cả lỗi giữa lúc commit và phát sự kiện, mất kết nối tới policy service và trạng thái chưa chắc chắn của lệnh gửi ra ngoài.

## 14. Bài thực hành tổng hợp: workflow duyệt xuất dữ liệu khách hàng

### Bối cảnh

Một nền tảng quản lý đơn hàng cho nhiều công ty cho phép nhóm hỗ trợ xuất báo cáo khách hàng. Dữ liệu gồm thông tin liên hệ, lịch sử giao dịch và trạng thái khiếu nại. Nhóm muốn bổ sung workflow để không một nhân viên nào có thể tự yêu cầu rồi tự xuất dữ liệu nhạy cảm ra khỏi hệ thống.

Chính sách dự kiến:

- Requester thuộc nhóm hỗ trợ và chỉ được đề nghị xuất các hồ sơ được giao.
- **Data owner** duyệt tính cần thiết và phạm vi dữ liệu.
- **Security reviewer** duyệt mức nhạy cảm, nơi nhận và thời hạn; phải là người khác Data owner và Requester.
- Một executor workload được cấp quyền tối thiểu mới tạo báo cáo sau khi quorum hợp lệ.
- Yêu cầu hết hiệu lực sau khoảng thời gian được cấu hình. Dữ liệu xuất chỉ được đặt tại kho nội bộ được kiểm soát.
- Việc thay đổi danh sách trường, phạm vi, tenant hoặc người nhận sau duyệt yêu cầu phê duyệt lại.

Hệ thống hiện có các lỗi: frontend ẩn nút xuất nhưng API gọi trực tiếp vẫn hoạt động; requester có thể cập nhật payload sau khi data owner duyệt; service xử lý hàng đợi chỉ kiểm tra cờ approved; cả hai vai trò duyệt có thể được gán cho cùng một cá nhân.

### Nhiệm vụ của người học

1. **Lập mô hình quyền:** liệt kê requester, data owner, security reviewer, executor và chủ tài nguyên; chỉ rõ action và scope của từng vai trò.
2. **Vẽ sơ đồ ranh giới tin cậy:** client → workflow API → IAM/PDP → kho yêu cầu → queue → executor → kho dữ liệu/kho export; đánh dấu nơi bắt buộc kiểm tra lại.
3. **Viết chính sách SoD:** requester khác mọi approver; hai approver khác nhau về danh tính thực; mỗi nhóm chức năng cần một người có thẩm quyền; không cho tự duyệt qua delegation.
4. **Thiết kế máy trạng thái:** Draft, Pending, Approved, Rejected, Cancelled, Expired, Executing, Succeeded, Failed; nêu guard cho các bước quan trọng.
5. **Thiết kế dữ liệu bất biến:** lưu nội dung canonical, digest, request_version, policy_version, tenant, tập trường, người nhận và thời hạn; quy định khi nào sửa đổi làm phê duyệt cũ vô hiệu.
6. **Thiết kế API:** đề xuất endpoint tạo yêu cầu, ghi quyết định, xem trạng thái, hủy và thực thi; mô tả dữ liệu được lấy từ phiên xác thực và những tham số phải kiểm chứng.
7. **Ngăn chạy lặp và TOCTOU:** dùng state_version, reservation, idempotency, outbox và kiểm tra quyền/tài nguyên tại executor; nêu điều kiện chuyển sang Executing.
8. **Xử lý failure mode:** thiếu approver, IAM timeout, queue trùng, yêu cầu hết hạn, policy đổi, approver bị thu hồi quyền, không ghi được audit.
9. **Lập bảng kiểm thử:** ít nhất tám tình huống gồm hai ca hợp lệ, tự duyệt, cùng người hai role, đổi payload, hết hạn, gọi API trực tiếp và timeout.
10. **Viết ADR:** nêu rủi ro, lựa chọn, đánh đổi, giới hạn còn lại, bằng chứng kiểm thử và người chịu trách nhiệm.

### Ví dụ đầu ra cần có

| Hành động | Chủ thể | Điều kiện để được phép | Bằng chứng sau thực thi |
| --- | --- | --- | --- |
| Tạo đề nghị xuất | Support requester | Đã xác thực, đúng tenant và hồ sơ được giao | Request Pending, payload/version chuẩn hóa |
| Duyệt phạm vi dữ liệu | Data owner | Đúng tenant, khác requester và khác approver còn lại | Decision chứa danh tính, nhóm, digest |
| Duyệt kiểm soát bảo mật | Security reviewer | Đủ quyền, khác hai chủ thể trên, không có xung đột | Quorum hợp lệ và trạng thái Approved |
| Chạy xuất | Executor workload | Approved còn hạn, payload không đổi, quyền và scope hiện hành hợp lệ | Tối đa một export đúng phạm vi, audit liên kết request |
| Hủy trước khi chạy | Chủ thể được policy cho phép | Chưa chuyển sang thao tác không thể hủy | Không có export xảy ra sau thời điểm hủy có hiệu lực |

### Câu hỏi phản biện cho buổi review

Nếu một người có cả hai vai trò duyệt, liệu hệ thống có nhận hai bản ghi Approve từ họ như hai người không? Nếu requester đổi nơi nhận từ kho nội bộ sang email bên ngoài sau khi duyệt, executor có phát hiện không? Nếu sự kiện Approved đến queue hai lần và lệnh xuất đã thực hiện nhưng worker mất phản hồi, có thể tạo hai bản xuất dữ liệu không? Nếu IAM gián đoạn, nhóm vận hành có thể tự chuyển trạng thái hay phải chờ phương án được phê duyệt?

**Tiêu chí đạt:** đề xuất phải chứng minh không thể tự duyệt, không thể thay đổi phạm vi sau duyệt, không thực thi khi thiếu điều kiện, không chạy lặp trái quy tắc; đồng thời **một yêu cầu hợp lệ vẫn có đường thực thi rõ ràng**.

## 15. Mẫu bản ghi quyết định kiến trúc (ADR)

~~~text
ADR-SEC-APPROVAL-01 — Phân tách người đề xuất và người phê duyệt xuất dữ liệu

Bối cảnh:
  Xuất dữ liệu nhạy cảm qua API cần kiểm soát độc lập với requester.
Tài sản:
  Thông tin khách hàng, phạm vi tenant, liên kết và nơi lưu export.
Ranh giới tin cậy:
  Client -> Workflow API -> IAM/PDP -> Request store -> Executor -> Data.
Đe dọa:
  Tự duyệt, sửa payload sau duyệt, chạy lặp, token cũ, gọi bypass API.
Quyết định:
  Hai nhóm duyệt bắt buộc: data owner và security reviewer;
  hai người khác nhau và đều khác requester.
  Approval gắn với request_version và digest nội dung bất biến.
  Executor xác minh trạng thái/quorum/policy/scope trước khi chạy.
  Áp dụng transaction, unique constraint, outbox và idempotency.
  Nếu thiếu policy hoặc lỗi IAM: chặn thao tác nhạy cảm.
Đánh đổi:
  Tăng số bước và độ trễ xử lý, thêm chi phí lưu trạng thái và kiểm toán.
Rủi ro còn lại:
  Thông đồng giữa approver; sai ánh xạ danh tính thực;
  quyền có thể đổi khi đang thực thi; dữ liệu xuất đã tải không thu hồi được.
Biện pháp bổ sung:
  Review định kỳ quyền approver, MFA/step-up, hạn export,
  giám sát bất thường và quy trình thu hồi/ứng phó sự cố.
Bằng chứng:
  Test A01-A24 và kiểm tra file export, trạng thái DB, queue,
  bản ghi audit, quyền hiệu lực trước/sau.
Người chịu trách nhiệm:
  Chủ dữ liệu, chủ ứng dụng, IAM/Security và vận hành hệ thống.
Điều kiện phát hành:
  Các bất biến SoD đạt; không có đường bypass qua API hoặc queue.
~~~

**ADR không thay thế kiểm thử.** Người phê duyệt kiến trúc cần thấy những điều kiện có thể quan sát: giao dịch nào được chặn, bản ghi nào tồn tại, kết quả nào được phép xảy ra và rủi ro nào còn phải chấp nhận.

## 16. Checklist rà soát trước khi triển khai

- [ ] Phạm vi thao tác cần approval được phân loại theo tài sản và mức rủi ro, có owner và chính sách rõ ràng.
- [ ] Requester, approver và executor có quyền tối thiểu; các vai trò xung đột được ràng buộc cả ở mức tĩnh và động khi cần.
- [ ] Không thể tự duyệt qua tài khoản phụ, group lồng nhau, impersonation hoặc delegation theo chính sách danh tính thực.
- [ ] Quorum kiểm tra cả **số người khác nhau** và **nhóm chức năng đủ điều kiện**, không chỉ đếm số lần bấm.
- [ ] Thẩm quyền approver áp dụng cho đúng action, resource, tenant, môi trường và thời điểm.
- [ ] Chỉ nội dung đã duyệt được thực thi; request có snapshot/digest/version và quy tắc vô hiệu khi thay đổi.
- [ ] Máy trạng thái có guard và kiểm tra state_version, ngăn chuyển trạng thái bằng endpoint không được cấp quyền.
- [ ] Executor kiểm tra lại trạng thái/quorum/policy/expiry, không chỉ tin cờ approved hoặc thông điệp queue.
- [ ] Có kiểm soát concurrency, idempotency và đối soát khi không rõ thao tác ngoài đã thành công chưa.
- [ ] Request bị từ chối, hủy, hết hạn hoặc bị thu hồi không thể thực thi bằng event cũ.
- [ ] Khi IAM/PDP, policy, audit bắt buộc hoặc kho trạng thái không khả dụng, thao tác nhạy cảm không được tự cấp phép.
- [ ] Phương án duyệt thay, vắng mặt và khẩn cấp được xác định trước; không có bypass approval rộng.
- [ ] Giao diện hiển thị thay đổi trước/sau, tài nguyên, phạm vi, người nhận, rủi ro và hiệu lực đủ để approver quyết định.
- [ ] Mọi sự kiện yêu cầu/duyệt/thực thi có audit liên kết, được bảo vệ khỏi sửa/xóa trái phép và không ghi bí mật.
- [ ] Đã kiểm thử tự duyệt, xung đột, thiếu quorum, đổi payload, hết hạn, lỗi phụ thuộc, chạy lặp và API trực tiếp.
- [ ] ADR có đánh đổi, rủi ro tồn dư, người chịu trách nhiệm, bằng chứng và điều kiện chấp thuận.

## 17. Câu hỏi tự kiểm tra

1. Vì sao việc kiểm tra “người dùng có vai trò Approver” chưa đủ để đáp ứng separation of duties trong một yêu cầu cụ thể?
2. Sự khác nhau giữa SoD tĩnh, SoD động và một quy trình phê duyệt hai người là gì?
3. Một người có hai vai trò Data owner và Security reviewer. Tại sao hai bản ghi Approve của người đó chưa chắc đáp ứng yêu cầu hai người độc lập?
4. Nếu requester thay tenant hoặc phạm vi dữ liệu sau khi approver bấm duyệt, executor phải phát hiện bằng cơ chế nào?
5. Một thông điệp queue ghi “Approved” có đủ để executor chạy lệnh production không? Cần kiểm tra thêm gì?
6. Đối với yêu cầu hoàn tiền, làm sao ngăn thao tác xảy ra hai lần khi worker retry sau một lỗi mạng chưa rõ kết quả?
7. Nếu chỉ có một approver đủ quyền trong khi policy cần hai người, cách xử lý fail secure là gì?
8. Làm sao thiết kế delegation mà requester vẫn không thể tự phê duyệt bằng tư cách người được ủy quyền?
9. Nếu IAM timeout trong lúc người dùng bấm Approve, nên phân biệt lỗi kỹ thuật với quyết định Deny trong audit và phản hồi như thế nào?
10. Các thông tin nào cần được ghi lại để chứng minh người duyệt đã xem và chấp thuận đúng nội dung cuối cùng được thực thi?
11. Việc triển khai break-glass cần những biện pháp nào để không trở thành một nút tắt toàn bộ chính sách phân tách nhiệm vụ?
12. Sau khi mọi bài kiểm thử API trả HTTP đúng, bạn còn cần kiểm tra những tác động nghiệp vụ nào để kết luận workflow an toàn?

**Ghi nhớ:** approval workflow an toàn là một **chính sách phân quyền theo quy trình và theo giao dịch**, không chỉ là nút Approve. Một thao tác nhạy cảm phải gắn với nội dung bất biến, các chủ thể thực sự độc lập, điều kiện còn hiệu lực và một điểm thực thi kiểm tra lại mọi bằng chứng. Khi chưa xác minh được quyền hay trạng thái, hệ thống giữ **mặc định từ chối**, có dấu vết và phương án phục hồi được thiết kế trước.
