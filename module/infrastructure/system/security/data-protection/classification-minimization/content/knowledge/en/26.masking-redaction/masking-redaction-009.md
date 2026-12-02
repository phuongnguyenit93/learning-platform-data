# Reveal có phê duyệt: mở hiển thị dữ liệu bị masking đúng quyền và đúng mục đích

## 1. Reveal có phê duyệt là gì?

**Reveal có phê duyệt** (approved reveal) là quy trình cho phép **một người hoặc workload được xác thực** xem hoặc sử dụng **giá trị đầy đủ** của một trường dữ liệu vốn được **che mặc định**, nhưng **chỉ sau khi thỏa các điều kiện cấp quyền, mục đích, phạm vi và — khi chính sách yêu cầu — một quyết định phê duyệt độc lập**. Quyền này phải có **thời hạn, dấu vết và khả năng thu hồi**, thay vì một nút “Hiện tất cả” cấp quyền vĩnh viễn.

Ví dụ, ứng dụng chăm sóc khách hàng hiển thị:

~~~text
Mã đơn: ORD-DEMO-042
Số liên hệ: ******1234
Địa điểm giao: [ĐÃ CHE]
Trạng thái: Đang giao
~~~

Nhân viên hỗ trợ đang giải quyết một ticket được phân công có thể cần xem **đúng một số điện thoại** để xác minh thông tin giao. Hệ thống có thể cho gửi yêu cầu reveal với **ticket_ref, order_ref, field_id, purpose, justification**; người có thẩm quyền xem xét nếu cần; backend đánh giá quyền hiện hành trước khi mở dữ liệu. Quyền được cấp chỉ có hiệu lực với **record/field/actor/action** được phê duyệt, trong một khoảng thời gian ngắn. Hết phiên hoặc hết nhiệm vụ, giao diện trở về dạng che.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, reveal có phê duyệt là một **control bổ trợ** cho kiểm kê, phân loại/gắn nhãn, mục đích sử dụng, masking, redaction, phân quyền, giới hạn thu thập/chia sẻ, retention và xóa. Nó **không hợp thức hóa** việc thu thập dữ liệu thừa hoặc cho phép dữ liệu đã bị xóa quay trở lại.

> **Nguyên tắc:** **Mặc định chỉ hiển thị lượng dữ liệu tối thiểu.** Muốn xem thêm phải có nhu cầu được chứng minh, quyền nghiệp vụ hợp lệ và điều kiện phê duyệt/kiểm soát tương ứng. **Approval không thay thế authorization**; **reveal một lần không mặc nhiên cho quyền export, download hay chia sẻ tiếp**.

### Mục tiêu học tập

Người học có thể:

1. Phân biệt **masking, redaction, pseudonymization, encryption/decryption, reveal, unmask và export**.
2. Xác định trường hợp **không cần reveal** nhờ dùng flag, mã tham chiếu hoặc giá trị đã giảm độ chi tiết.
3. Thiết kế quyền reveal dựa trên **actor, tenant, object, field, purpose, ticket, mức nhạy cảm, người nhận và thời hạn**.
4. Phân biệt **request, approval, grant, enforcement, use, audit và revocation**.
5. Áp dụng **separation of duties, dual control, step-up authentication, just-in-time access** và ngoại lệ khẩn cấp khi phù hợp.
6. Phòng ngừa **IDOR/BOLA, confused deputy, stale approval, over-reveal, mass enumeration và leakage qua UI/log/cache/API**.
7. Xây flow chính sách, ví dụ Java/Spring Boot, SQL và test cho reveal có phê duyệt.
8. Kết nối reveal với **decrypt permission, retention/deletion, bên nhận, backup, data map và dữ liệu kiểm thử**.

## 2. Masking, redaction và reveal: cần phân biệt trước khi thiết kế

| Cơ chế | Ý nghĩa | Có thể reveal bản gốc không? | Ví dụ |
| --- | --- | --- | --- |
| **Presentation masking** | Che giá trị ở giao diện/response, bản gốc vẫn ở nguồn được bảo vệ. | **Có điều kiện**, nếu nguồn vẫn giữ và actor được phép. | Phone hiển thị ******1234, backend có phone trong kho được quản trị. |
| **Dynamic data masking** | Hệ thống trả bản đã che tùy role/context, có thể thực hiện ở DB/API. | Chỉ khi policy và nguồn cho phép truy cập bản đầy đủ; không tự vì có nút reveal. | Viewer xem email dạng m***@example.test. |
| **Static masking** | Biến đổi dữ liệu thành một tập dữ liệu đã che, thường phục vụ môi trường thấp hơn. | Không chắc; tập masked có thể không có bản gốc. | Dataset test chứa email giả. |
| **Redaction đúng nghĩa** | Loại bỏ nội dung khỏi bản phát hành/tài liệu/đầu ra, lý tưởng là **không thể phục hồi từ bản đã phát hành**. | **Không từ chính bản đã redacted** nếu redaction đã loại bỏ nội dung thật; chỉ có thể xin quyền xem **một nguồn gốc khác còn hợp lệ**. | PDF được loại hẳn text nhạy cảm và các lớp ẩn. |
| **Encryption** | Bảo vệ dữ liệu bằng khóa; ciphertext có thể được giải mã khi có khóa và quyền. | Có thể decrypt khi key và quyền còn hợp lệ, nhưng **decrypt ≠ reveal approval**. | Field AEAD với DEK do KMS quản trị. |
| **Pseudonymization/tokenization** | Thay định danh bằng mã hoặc ánh xạ. | Có thể đảo ngược nếu tồn tại mapping/key có quyền. | customer_ref thay cho số điện thoại. |
| **Anonymization thực sự** | Loại khả năng nhận diện theo đánh giá áp dụng. | Không có “reveal danh tính” từ bản đã ẩn danh đúng nghĩa. | Tổng hợp đủ mức không còn khả năng nhận diện trong bối cảnh. |
| **Export/download** | Tạo bản sao có thể rời vùng kiểm soát. | Là **hành động riêng** phải được duyệt theo recipient/purpose/fields. | CSV chứa phone đã mở hoàn toàn. |

### Một điểm thường bị nhầm

Khi PDF được **redaction an toàn** để công bố, một nhân viên không được phép “bấm nút unredact” bản đã phát hành để lấy text. Nếu doanh nghiệp còn **tài liệu gốc** trong kho pháp lý có quyền và retention riêng, một nhu cầu hợp lệ phải được xử lý như **truy cập nguồn gốc có kiểm soát**, không phải khôi phục dữ liệu từ bản redacted.

Ngược lại, với **presentation masking**, bản gốc có thể đang tồn tại hợp lệ. Reveal thực chất là một **hoạt động đọc giá trị gốc có nâng quyền**, nên phải kiểm soát giống một truy cập dữ liệu nhạy cảm khác.

### Không coi che một phần là “an toàn tuyệt đối”

Ngay cả ****1234**, 4 số cuối, ký tự đầu email, mã bưu chính hoặc địa chỉ rút gọn vẫn có thể hỗ trợ liên kết danh tính khi kết hợp nguồn khác. Mức che phù hợp phụ thuộc **mục đích, số lượng record, đối tượng xem, khả năng suy luận**. Không mặc định một mẫu mask chung cho mọi loại dữ liệu.

## 3. Reveal có phê duyệt giải quyết vấn đề nào?

Một chính sách dữ liệu thực dụng cần cân bằng:

- **Hạn chế phơi lộ:** phần lớn tác vụ chỉ cần trạng thái, cờ tồn tại liên hệ, mã tỉnh hoặc vài ký tự để xác nhận.
- **Nhiệm vụ chính đáng:** một số tác vụ điều phối, hỗ trợ, khắc phục sự cố hoặc xử lý yêu cầu có thể cần giá trị đầy đủ.
- **Khả năng chịu trách nhiệm:** biết ai yêu cầu, ai duyệt, xem trường nào, trong ngữ cảnh nào, có chuyển tiếp hay không.
- **Tính hữu hạn:** quyền phải tự kết thúc khi ticket hoàn tất, assignment thay đổi, purpose hết hiệu lực hoặc thời gian cấp quyền kết thúc.

**Thiết kế sai thường gặp** là cấp role **FULL_CUSTOMER_VIEW** vĩnh viễn cho cả bộ phận chỉ vì đôi khi có một ticket cần xem phone. Một nút reveal có phê duyệt, nếu triển khai ở backend và được giới hạn đúng scope, có thể giảm rủi ro truy cập đại trà.

Tuy vậy, reveal **không phải mặc định bắt buộc mọi lúc**. Với luồng có nhu cầu sử dụng thường xuyên, được kiểm soát bằng quan hệ nghiệp vụ và quyền hẹp, chính sách có thể cho phép **just-in-time reveal không cần con người duyệt từng request**, nhưng vẫn phải có authorization, MFA/step-up khi cần, audit, scope và thời hạn. Mức kiểm soát do **risk assessment** quyết định, không do một danh sách vai trò cố định.

## 4. Xác định ranh giới: nhu cầu xem, xử lý và chia sẻ

| Hành động | Người dùng có thể cần gì? | Quyền/phê duyệt tương ứng |
| --- | --- | --- |
| **View masked** | Xem số đã che hoặc cờ có liên hệ. | Quyền xem thông tin tối thiểu của record. |
| **Reveal one field** | Xem full phone của đúng một shipment. | Quyền field/record/purpose và approval nếu policy yêu cầu. |
| **Reveal multiple fields** | Xem phone và địa điểm của case đặc biệt. | Grant chỉ định từng field; rủi ro cao hơn một field. |
| **Perform action without reveal** | Gọi người nhận qua gateway hoặc gửi nhắc lịch. | Service được phép xử lý plaintext nội bộ; actor có thể chỉ nhận trạng thái thao tác. |
| **Copy to clipboard** | Sao chép giá trị đầy đủ. | Hành động egress riêng; nên hạn chế và audit khi phù hợp. |
| **Print/screenshot/export** | Tạo bản sao khó thu hồi. | Quyền và kiểm soát riêng; UI không thể ngăn tuyệt đối ảnh chụp bằng thiết bị khác. |
| **Bulk reveal** | Xem hàng trăm/hàng nghìn record. | Quyền riêng với review tác động và giới hạn số lượng/recipient. |
| **Decrypt at KMS** | Workload dùng key để xử lý field. | Quyền mật mã của service; **không tự cấp quyền xem cho actor**. |
| **Access original redacted source** | Xin nguồn gốc chưa redaction. | Quyền truy cập tài sản gốc, mục đích, retention và approval riêng. |

**Không nhập nhằng “reveal to operator” và “send to partner”.** Carrier có thể được phép nhận địa chỉ giao của những đơn được phân công qua một contract; điều đó không tự cho mọi nhân viên xem địa chỉ trên UI hoặc tải tất cả địa chỉ thành CSV.

### Ví dụ giảm nhu cầu reveal

Nếu Support cần biết **khách đã có email chưa**, thay vì xin reveal full email, server có thể trả **contact_email_present=true** từ dữ liệu đã kiểm soát. Nếu cần xác minh một phần, giá trị mask phù hợp có thể đủ. Quyền reveal full chỉ có ý nghĩa khi **thật sự cần nội dung đầy đủ**, không phải để tiện tay kiểm tra.

## 5. Đánh giá dữ liệu và mức nhạy cảm trước khi cho reveal

Đối với một taxonomy minh họa gồm **Public, Internal, Confidential, Restricted**, quy trình có thể phân tầng:

| Nhãn | Reveal khi nào? | Kiểm soát cần xem |
| --- | --- | --- |
| **Public** | Dữ liệu đã được công bố theo phiên bản được duyệt thường không cần reveal riêng. | Phải xác minh đây là **bản công khai đã duyệt**, không phải record nội bộ chưa phân loại. |
| **Internal** | Khi actor cần xem thêm nội dung nội bộ theo công việc. | Quyền object/role, purpose và kênh phù hợp; có thể không cần human approval cho mọi field. |
| **Confidential** | Với field như phone, địa chỉ, nội dung case được phép và nhu cầu cụ thể. | Default masking, scope nhỏ, approval/JIT theo rủi ro, step-up, audit và hạn thời gian. |
| **Restricted** | Chỉ trong workflow rất hẹp nếu chính sách cho phép; nhiều loại secret không nên được reveal tới người dùng. | Deny mặc định, phê duyệt tăng cường, tách chức năng/khóa, không export, review và incident controls khi cần. |
| **Unknown / unlabeled** | Chưa đủ căn cứ để tự mở full value. | Giữ bảo vệ tạm, phân loại/owner review; không dùng unlabeled như Public. |

**Nhãn không tự cấp quyền.** Hai record cùng nhãn Confidential có thể có owner, mục đích và người nhận khác nhau. Một approval cho **case A** không cho phép reveal **case B** chỉ vì cùng mức nhãn.

### Tác động cộng gộp

Xem một phone có thể ít rủi ro hơn xuất 50.000 phone, dù tất cả đều có nhãn Confidential. Policy cần xem **số record, tần suất reveal, khả năng join dữ liệu, nhóm người bị ảnh hưởng và hậu quả lộ thông tin**. Giới hạn theo request đơn lẻ có thể bị vượt bằng nhiều request nhỏ; cần giám sát **cộng dồn theo actor/workflow/tenant**.

## 6. Định nghĩa một yêu cầu reveal có thể thẩm định

Một yêu cầu nên xác định **đủ ngữ cảnh để quyết định**, nhưng không thu thêm nội dung nhạy cảm vào trường justification hoặc ticket nếu không cần.

| Thuộc tính | Vai trò | Nguồn/điều kiện tin cậy |
| --- | --- | --- |
| **request_ref** | Mã yêu cầu ổn định, chống tạo trùng. | Backend tạo. |
| **requester_ref** | Người yêu cầu. | Identity đã xác minh, không lấy từ body tự khai. |
| **tenant_ref** | Phạm vi tenant của dữ liệu. | Server xác định từ record và membership. |
| **asset_ref, record_ref** | Tài sản và object mục tiêu. | Asset registry, row authorization. |
| **field_ids** | Những field muốn reveal. | Tập field thuộc schema và contract được duyệt. |
| **purpose_ref** | Mục đích nghiệp vụ cụ thể. | Purpose/workflow registry, không chỉ chuỗi user tự nhập. |
| **case_ref / assignment_ref** | Quan hệ đang tồn tại với ticket/job. | Case/assignment system có quyền. |
| **action** | View full, perform action, export, v.v. | Action registry, không dùng một cờ allow_all. |
| **justification_code** | Lý do theo danh mục được duyệt. | Rule/approval workflow. |
| **requested_duration** | Khoảng thời gian muốn có quyền. | Bị giới hạn bởi policy; thời lượng cấp thực tế có thể ngắn hơn. |
| **recipient/channel** | Plaintext sẽ hiển thị/chuyển tới đâu. | Recipient registry và egress policy. |
| **risk/label snapshot** | Dữ liệu tại thời điểm yêu cầu để đánh giá. | Registry tin cậy; phải đối chiếu lại khi dùng. |
| **expiry** | Thời điểm grant tự hết hiệu lực. | Server cấp, không do client tự chọn quá hạn. |

### Request minh họa

~~~json
{
  "asset_ref": "delivery-contact",
  "record_ref": "shipment-demo-042",
  "field_ids": ["recipient_phone"],
  "purpose_ref": "resolve_assigned_delivery_ticket",
  "case_ref": "ticket-demo-017",
  "action": "VIEW_FULL_ON_SCREEN",
  "justification_code": "verify_delivery_contact",
  "requested_duration_seconds": 300
}
~~~

**Dữ liệu trên là giả.** Backend không được tin rằng vì request có **purpose_ref** hoặc **case_ref** thì người gọi thật sự được phân công. Nó phải tra nguồn đáng tin và xác minh quyền độc lập. Không chấp nhận field wildcard hoặc tự gán tenant từ body.

### Justification không nên là nơi chép raw dữ liệu

Thay vì “Tôi cần xem số 09... của khách ... vì địa chỉ ...”, có thể dùng **reason_code + ticket_ref + nội dung giải thích tối thiểu**. Nếu cần thông tin điều tra chi tiết, lưu ở **case system có quyền** theo retention của nó, không nhân bản vào bảng yêu cầu reveal.

## 7. Quyết định reveal phải ghép nhiều tầng quyền

Một hệ thống có thể dùng RBAC, ABAC, ReBAC và purpose-based constraints:

~~~text
ALLOW_REVEAL if and only if:
    requester_is_authenticated
    AND current_workload_is_trusted
    AND action_is_allowed_for_requester_and_channel
    AND subject_record_belongs_to_authorized_tenant
    AND requester_has_current_record_relation
    AND requested_fields_are_approved_for_purpose
    AND purpose_and_processing_conditions_are_current
    AND classification_and_risk_policy_allow_the_action
    AND approval_requirement_is_satisfied_for_exact_scope
    AND approval_is_active_not_revoked_not_consumed
    AND required_step_up_authentication_is_fresh
    AND underlying_data_is_still_valid_to_access
    AND key_decrypt_permission_is_valid_where_needed
    AND no_hard_prohibition_applies
OTHERWISE:
    DENY_OR_HOLD_WITHOUT_PLAINTEXT
~~~

**Approval và authorization phải giao nhau.** Một approver có thể duyệt nhu cầu của ticket nhưng không thể biến người yêu cầu không thuộc tenant thành người có quyền. Tương tự, support role có thể được quyền xử lý ticket nhưng policy vẫn yêu cầu phê duyệt riêng trước khi reveal **full address**.

### RBAC, ABAC và ReBAC

| Cơ chế | Ví dụ | Chưa giải quyết |
| --- | --- | --- |
| **RBAC** | SUPPORT_AGENT có thể tạo reveal request. | Không biết agent đang xử lý ticket nào. |
| **ABAC** | Field Confidential, actor ở tenant A, request trong giờ làm việc. | Không chứng minh quan hệ với record, approval hợp lệ. |
| **ReBAC** | Agent được phân công ticket và ticket liên quan đúng shipment. | Không tự cấp quyền mọi field của shipment. |
| **Approval policy** | Reviewer duyệt phone trong 5 phút cho ticket X. | Không thay KMS IAM, object policy hoặc quyền người nhận. |
| **KMS IAM** | Service được unwrap DEK của tenant A. | Không biết agent có quyền xem phone của shipment X. |

## 8. Vòng đời: request, approve, grant, reveal, revoke

Không nên thiết kế **approved=true** lưu trong hồ sơ khách, vì một cờ như vậy có thể vô tình mở toàn bộ dữ liệu lâu dài. Nên mô hình hóa **yêu cầu/approval/grant** là tài sản nghiệp vụ riêng có vòng đời, scope và retention.

~~~mermaid
stateDiagram-v2
    [*] --> NotRequested
    NotRequested --> Requested: requester_submits_scoped_need
    Requested --> Rejected: unauthorized_or_review_denied
    Requested --> PendingApproval: human_review_required
    Requested --> Approved: policy_allows_auto_approval
    PendingApproval --> Approved: independent_approval
    PendingApproval --> Rejected: declined_or_timed_out
    Approved --> ActiveGrant: scope_version_and_step_up_verified
    ActiveGrant --> Revealed: one_scoped_use_succeeds
    Revealed --> ActiveGrant: more_uses_allowed_within_limits
    ActiveGrant --> Consumed: single_use_limit_reached
    ActiveGrant --> Expired: time_limit_reached
    ActiveGrant --> Revoked: assignment_or_policy_changed
    ActiveGrant --> Suspended: incident_or_risk_change
    Suspended --> Revoked: not_reauthorized
    Suspended --> ActiveGrant: approved_revalidation
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
~~~

Đây là **mô hình logic**, không giả định mọi hệ phải lưu từng trạng thái thành một row. Điểm bắt buộc là **không có trạng thái nào cho phép bỏ qua kiểm tra điều kiện hiện hành**.

### Approval khác grant

- **Approval:** người/cơ chế có thẩm quyền xác nhận một nhu cầu/phạm vi có thể được phép.
- **Grant:** quyền thực thi có điều kiện, có ID, actor, field set, TTL, usage limit và trạng thái hiện hành.
- **Use/reveal event:** một lần quyền được dùng để hiển thị/tiếp nhận dữ liệu đã mở.
- **Revocation:** ngăn lần dùng mới và xử lý các phiên/cached content còn tồn tại trong phạm vi kiểm soát.

Nếu approval được cấp khi ticket còn mở nhưng lúc sử dụng ticket đã đóng, grant phải **không còn đủ điều kiện**. Không dựa chỉ vào thời gian hết hạn.

## 9. Khi nào cần phê duyệt con người, khi nào đủ phê duyệt theo policy?

Không phải mọi lượt nhìn dữ liệu cần một manager bấm Approve, nhưng cũng không nên tự động duyệt mọi trường hợp có role phù hợp. Hãy áp **risk-based approval**:

| Trường hợp | Hướng kiểm soát minh họa |
| --- | --- |
| Nhân viên xem masked phone của ticket được giao. | Có thể chỉ cần object authorization, không cần reveal. |
| Nhân viên reveal một phone để hoàn tất case giao bị lỗi. | Có thể áp policy-based approval/JIT + step-up, field/record hẹp và audit. |
| Reveal địa chỉ đầy đủ với dữ liệu nhạy cảm hoặc tình huống bất thường. | Human approval độc lập khi mức rủi ro yêu cầu. |
| Reveal nhiều field của nhiều người. | Review rủi ro/cấp quyền mạnh hơn, hạn mức, giám sát và có thể tách workflow bulk export. |
| Break-glass trong sự cố có thể ảnh hưởng người dùng. | Quy trình khẩn cấp được phê duyệt trước về nguyên tắc, cấp quyền ngắn hạn, giám sát và hậu kiểm. |
| Người xin reveal thông tin đã bị xóa đúng quy tắc. | **Không phê duyệt khôi phục chỉ để reveal**; đánh giá lifecycle và quyền theo nguồn còn hợp lệ. |

**Không có thời hạn 5 phút hoặc 15 phút áp dụng cho mọi tổ chức.** Ngưỡng phải dựa trên mức nhạy cảm, đặc tính workflow, hậu quả, khả năng thu hồi và khả năng người vận hành hoàn tất nhiệm vụ. Một hạn quá ngắn có thể khuyến khích nhân viên chụp ảnh/ghi ra ngoài; một hạn quá dài tăng exposure. Cần kiểm thử và điều chỉnh với owner.

## 10. Separation of duties và phê duyệt độc lập

**Segregation/Separation of Duties (SoD)** ngăn một người vừa tự yêu cầu vừa tự duyệt quyền reveal rủi ro cao nếu policy yêu cầu review độc lập.

### Điều kiện cho approver

1. Có **approval authority** cho đúng asset/field/risk tier; không phải ai có role manager cũng duyệt được mọi dữ liệu.
2. **Không phải requester** đối với nhóm yêu cầu cấm tự duyệt.
3. Không có xung đột lợi ích theo chính sách; có thể cần reviewer khác tenant/team cho loại dữ liệu đặc biệt.
4. Nhìn thấy **metadata đủ quyết định** nhưng không nhất thiết được xem plaintext trước khi phê duyệt.
5. Không thể tự tăng scope/duration/recipient so với yêu cầu nếu workflow không cho phép; thay đổi scope cần một quyết định mới.
6. Quyết định có **approver_ref, timestamp, policy_version, reason, expiry và grant scope**.
7. Có đường xử lý khi reviewer không sẵn sàng; không mở wildcard access để bỏ qua quy trình.

### Phê duyệt không đồng nghĩa được xem

Approver có thể cần duyệt một ticket dựa trên **record_ref, field_id và lý do**, chứ không cần decrypt trường đó. Đừng cho quyền reveal tự động chỉ vì một người là approver. Quyền **approve grants** và quyền **view plaintext** là hai quyền riêng.

### Dual control có giới hạn

Một số trường hợp mức tác động rất cao có thể yêu cầu **hai approver độc lập** hoặc một reviewer chuyên môn. Điều này không có nghĩa mọi số điện thoại cần hai chữ ký; áp khi **mức rủi ro và chính sách** thực sự yêu cầu. Kiểm tra tính độc lập bằng identity, không chỉ hai tài khoản có thể thuộc cùng một người.

## 11. Step-up authentication và quyền gắn với phiên

Một session đã đăng nhập từ nhiều giờ trước có thể đủ để xem status nhưng **chưa đủ để reveal Restricted field**. Step-up có thể yêu cầu xác thực lại hoặc yếu tố bổ sung theo mức rủi ro.

### Điều kiện cần cân nhắc

- **Freshness của xác thực**: sự kiện xác thực tăng cường còn trong cửa sổ được duyệt hay không.
- **Assurance level**: phương thức phù hợp, tránh coi một mã gửi qua kênh dễ chiếm quyền là mặc định đủ cho mọi rủi ro.
- **Device/session binding**: grant có bị sử dụng ở session khác hoặc thiết bị không tin cậy không?
- **Action binding**: step-up dành cho **record/field/action** cụ thể, không trở thành mở toàn tài khoản.
- **Expiry/revocation**: khi session logout, ticket đổi assignment hoặc grant hết hạn, phải từ chối tiếp.

### Không lưu thông tin xác thực trong approval

Approval record chỉ nên ghi **assurance evidence metadata** phù hợp như thời điểm step-up và loại bằng chứng đã được identity provider xác nhận, **không lưu mật khẩu, OTP hoặc token raw**. Nếu yêu cầu step-up mới, backend phải xác minh qua nguồn tin cậy, không tin cờ **mfa_passed=true** do client gửi.

## 12. JIT reveal và grant một lần sử dụng

**Just-in-time (JIT)** chỉ cấp quyền gần thời điểm cần và hủy khi hoàn tất. **Single-use reveal** có thể giới hạn grant dùng một lần, giảm nguy cơ refresh trang hoặc reuse token lâu dài.

### Các thuộc tính grant

~~~text
grant_ref: reveal-grant-demo-091
requester_ref: support-agent-demo-07
tenant_ref: tenant-demo-A
record_ref: shipment-demo-042
field_ids: [recipient_phone]
action: VIEW_FULL_ON_SCREEN
purpose_ref: resolve_assigned_delivery_ticket
case_ref: ticket-demo-017
approved_scope_version: 12
max_uses: 1
expires_at: short_server_defined_deadline
session_binding_ref: approved_current_session
status: ACTIVE
~~~

**Token/grant ref không nên chứa plaintext**. Nếu dùng signed token thay vì stateful grant, cần giải quyết **revocation, one-time consumption, race, expiry, actor/session binding, key rotation và replay**; chữ ký hợp lệ không chứng minh assignment hiện còn hiệu lực.

### Một lần sử dụng chưa đủ chống screenshot

Single-use ngăn backend phục vụ lại nhiều lần nếu được thực thi đúng, **không xóa kiến thức người đã nhìn thấy**. Sau lần reveal, browser có thể giữ plaintext trong DOM, accessibility tree, state, clipboard, extension hoặc ảnh chụp. UI phải hạn chế exposure và hướng dẫn người dùng, nhưng không tuyên bố có thể ngăn tuyệt đối việc chụp nội dung bằng thiết bị bên ngoài.

### Race khi hai tab dùng cùng grant

Nếu **max_uses=1**, hai request đồng thời có thể cùng qua kiểm tra nếu hệ thống chỉ đọc uses còn lại rồi cập nhật sau. Cần **atomic claim/consume** trong storage tin cậy và xử lý idempotency theo thiết kế; không dùng một biến frontend để quyết định grant đã được dùng hay chưa.

## 13. Phê duyệt có thể hết hiệu lực trước expiry: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi điều kiện phê duyệt đúng tại thời điểm request nhưng thay đổi trước lúc reveal.

### Kịch bản

~~~text
09:00 - Support agent A đang được phân công ticket X.
09:01 - Approver duyệt reveal recipient_phone cho ticket X.
09:02 - Ticket X được chuyển sang agent B.
09:03 - Agent A bấm Reveal khi grant chưa hết hạn.
~~~

**Không nên ALLOW chỉ vì approval chưa hết hạn.** Backend phải kiểm tra **assignment/case state hiện hành** trước khi đọc/decrypt trường dữ liệu. Nếu ticket đã chuyển, grant cần **revoked/invalidated** hoặc được đánh giá lại; approval cũ không tự chuyển quyền sang actor mới.

### Những thay đổi cần revalidate

| Thay đổi | Hành vi cần xem |
| --- | --- |
| Ticket đóng/chuyển assignee. | Ngừng grant liên quan hoặc reauthorize với quan hệ mới. |
| Record đổi tenant/owner hoặc phiên bản. | Không dùng scope của phiên bản cũ để mở bản mới. |
| Field được nâng nhãn nhạy cảm. | Áp policy mới; có thể cần approval cao hơn. |
| Purpose hết hiệu lực. | Dừng reveal cho purpose đã kết thúc. |
| KMS key/grant bị thu hồi. | Không bypass bằng key dự phòng hoặc cached DEK không được duyệt. |
| Tài liệu gốc bị xóa hoặc hết retention. | Không phục hồi từ bản sao cũ chỉ để đáp ứng grant. |
| Reviewer bị thu hồi quyền hoặc approval bị điều tra. | Re-evaluate theo chính sách; không tự dựa trên cờ approved lưu lâu. |
| Recipient/channel thay đổi. | Cần kiểm tra quyền egress mới; approval hiển thị trên màn hình không cho export. |

### Phạm vi một quyết định nên bất biến

Nên ràng buộc **requester, tenant, record_ref, field_ids, purpose, action, recipient/channel, max uses, expiry, asset/policy version** khi cấp grant. Muốn tăng từ phone sang cả address hoặc từ UI reveal sang CSV export phải có **yêu cầu/approval khác**, không tự sửa một grant đang active.

## 14. Kiến trúc end-to-end: request, PDP, approval, PEP và dữ liệu gốc

Thiết kế tốt phân biệt **Policy Decision Point (PDP)** và **Policy Enforcement Point (PEP)**:

- **PDP** tính quyền dựa trên actor, mục đích, field, ticket, trạng thái approval, classification, thời gian và rủi ro.
- **Approval workflow** thu nhận quyết định của người có thẩm quyền khi policy cần human approval; nó **không thay PDP**.
- **PEP** là nơi chặn/cho phép tại API hoặc nghiệp vụ trước khi **load/decrypt hoặc trả giá trị gốc**.
- **Data gateway** chỉ đọc **đúng trường được phê duyệt** của record thuộc quyền, có thể gọi KMS nếu lưu ciphertext.
- **Response/egress gate** chỉ trả full/masked value theo action, kiểm soát cache và quyền người nhận.
- **Audit** ghi quyết định/lần dùng với metadata tối thiểu; không lưu plaintext để chứng minh đã reveal.

~~~mermaid
flowchart TD
    U["Actor đã xác thực"] --> R["Request reveal: record, fields, purpose"]
    R --> P["PDP: tenant, relation, label, purpose, risk"]
    P --> D{"Cần approval độc lập?"}
    D -- "Không: policy-based JIT" --> G["Issue scoped grant"]
    D -- "Có" --> A["Approval task: metadata tối thiểu"]
    A --> V{"Approver hợp lệ & đồng ý?"}
    V -- "Không" --> X["Deny / no plaintext"]
    V -- "Có" --> G
    G --> S["Step-up/session + TTL + usage limit"]
    S --> E["PEP revalidate current scope"]
    E --> Q{"Quyền vẫn hợp lệ?"}
    Q -- "Không" --> X
    Q -- "Có" --> C["Atomic claim of grant"]
    C --> F["Field-limited source read"]
    F --> K["KMS/AEAD decrypt nếu cần"]
    K --> O["Minimal full-value response/action"]
    O --> Z["UI reveal có giới hạn & no-store"]
    X -. "Reason code" .-> L[("Audit events")]
    C -. "Use metadata" .-> L
    O -. "Action outcome" .-> L
~~~

**Sơ đồ là mô hình logic:** cần chọn thứ tự transaction và xử lý lỗi phù hợp với nền tảng. **Atomic claim** ngăn nhiều tab dùng một grant, nhưng nếu bước decrypt hoặc network lỗi sau claim thì phải có **trạng thái lỗi, idempotency và cơ chế xin/retry có quyền**, không tự tái cấp grant vô hạn. Nếu người dùng yêu cầu **thực hiện hành động** thay vì xem full value, nhánh đầu ra nên trả **operation receipt**, không raw field.

### Không cho frontend quyết định quyền

Nút Reveal có thể ẩn nếu UI biết policy, nhưng quyết định chính vẫn phải được thực thi tại **API, worker và data gateway**. Người dùng có thể sửa DOM, gọi API trực tiếp, thay request JSON hoặc dùng một client cũ. Client không được cung cấp một cờ **approved=true** để backend tin.

## 15. Thiết kế grant và approval trong database

Các bảng quản trị reveal có thể lưu metadata tối thiểu:

| Bảng/đối tượng | Thành phần cần thiết | Không nên lưu |
| --- | --- | --- |
| **reveal_requests** | request_ref, requester_ref, tenant/asset/record ref, field set, purpose/case, action, requested duration, policy version, state. | Phone/address gốc hoặc full customer profile. |
| **reveal_approvals** | request_ref, approver_ref, decision, approved scope/duration, approval time, reason code, review metadata. | Screenshot raw data trước approval. |
| **reveal_grants** | grant_ref, immutable scope hash/ref, actor/session binding, expiry, max uses, uses, status, version. | Raw plaintext, DEK/KEK, key access token. |
| **reveal_use_events** | grant_ref, field ID, record ref, actor/workload, decision/result, timestamp, correlation. | Full field value hoặc serialized response. |
| **field/asset registry** | Field policy, classification, purpose, key mapping, retention schedule ref. | Bí mật người dùng chỉ để lập policy. |

**Không nhất thiết phải tạo bảng riêng cho mọi mục** nếu kiến trúc khác phù hợp. Nhưng các sự kiện quyết định, phê duyệt, sử dụng và thu hồi phải **phân biệt được**, nhất là lúc đánh giá sự cố hoặc quyền đã được cấp nhưng chưa dùng.

### SQL minh họa: schema có scope và usage limit

~~~sql
-- Ví dụ gần PostgreSQL; cần điều chỉnh theo hệ quản trị và
-- phương án lưu danh sách field ở thiết kế thực.
CREATE TABLE reveal_grants (
    grant_ref VARCHAR(80) PRIMARY KEY,
    request_ref VARCHAR(80) NOT NULL,
    requester_ref VARCHAR(80) NOT NULL,
    tenant_ref VARCHAR(80) NOT NULL,
    asset_ref VARCHAR(80) NOT NULL,
    record_ref VARCHAR(80) NOT NULL,
    field_scope_hash VARCHAR(128) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    action_ref VARCHAR(80) NOT NULL,
    session_binding_ref VARCHAR(120) NOT NULL,
    asset_version BIGINT NOT NULL,
    policy_version INTEGER NOT NULL,
    max_uses INTEGER NOT NULL CHECK (max_uses > 0),
    uses INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0),
    expires_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    grant_version BIGINT NOT NULL DEFAULT 1,
    CHECK (uses <= max_uses),
    CHECK (status IN (
      'ACTIVE', 'CLAIMED', 'CONSUMED',
      'REVOKED', 'EXPIRED', 'SUSPENDED'
    ))
);
~~~

Trong thực tế, **field_scope_hash** phải tham chiếu tới một **immutable field allowlist** được lưu và kiểm tra có quyền; chỉ có hash không đủ để biết những field được cấp. **session_binding_ref** không nên là session token thực hay cookie. **TIMESTAMP** và timezone phải được định nghĩa rõ; có thể chọn TIMESTAMP WITH TIME ZONE hoặc mô hình UTC nhất quán theo DB.

### Atomic claim cho một grant một lần dùng

~~~sql
-- Ví dụ claim nguyên tử cho single-use reveal,
-- chỉ chạy SAU khi app đã reauthorize actor, record, purpose và field.
UPDATE reveal_grants
SET status = 'CLAIMED',
    uses = uses + 1,
    grant_version = grant_version + 1
WHERE grant_ref = :approved_grant_ref
  AND requester_ref = :verified_requester_ref
  AND tenant_ref = :authorized_tenant_ref
  AND record_ref = :authorized_record_ref
  AND session_binding_ref = :current_session_binding_ref
  AND asset_version = :current_asset_version
  AND action_ref = 'VIEW_FULL_ON_SCREEN'
  AND status = 'ACTIVE'
  AND uses = 0
  AND max_uses = 1
  AND expires_at > :trusted_now;
~~~

Nếu **affected rows = 1**, grant đã được claim tại DB. Nếu **0**, không được tự coi là “đã dùng thành công”: có thể hết hạn, bị thu hồi, sai actor, sai asset version hoặc có request đồng thời. Backend **không được trả plaintext** nếu claim thất bại. Một thiết kế mạnh cần ràng buộc thêm **current policy, field allowlist, case/assignment, approval status, recipient** tại PEP, và có kế hoạch xử lý nếu dữ liệu đổi sau claim.

### Consume và lỗi không thuộc một transaction chung

Claim DB và decrypt KMS thường không nằm trong một transaction phân tán. Sau claim:

- **Decrypt + response thành công**: ghi outcome tối thiểu, chuyển sang CONSUMED khi chính sách một lần dùng.
- **KMS/DB source lỗi**: ghi FAILED/CONSUMED_WITH_ERROR hoặc trạng thái tương đương; không cho phép replay tùy tiện.
- **Client mất kết nối sau khi server đã trả plaintext**: không thể chắc client đã đọc; không tự phát lại một raw value chỉ vì client retry.
- **Grant có nhiều lần dùng**: cần giới hạn uses bằng update nguyên tử và revalidate ở **mỗi lần**.

Không giữ transaction mở trong suốt quá trình chờ người duyệt hoặc gọi endpoint bên ngoài. Quyết định transaction, claim token và retry phải do kiến trúc thực tế thiết kế để tránh **double reveal** và mất dữ liệu audit.

## 16. Spring Boot: tách yêu cầu, phê duyệt và thực thi reveal

Một implementation Java/Spring cần tránh controller **nhận keyRef từ client rồi gọi decrypt**. Nên tổ chức theo:

~~~text
RevealRequestController
    -> RevealRequestService: identity, case, field, purpose checks
    -> RevealApprovalWorkflow: independent approval if required
    -> RevealGrantRegistry: short-lived scoped grant

RevealUseController
    -> RevealPolicyEngine: current actor/tenant/record/field/purpose
    -> RevealGrantRegistry: atomic claim
    -> ProtectedFieldRepository: field-limited encrypted projection
    -> AuthorizedDecryptGateway: KMS/AEAD under workload key policy
    -> RevealResponse: one approved field only, Cache-Control no-store
    -> SecurityAudit: metadata only
~~~

### 16.1. DTO tối thiểu

~~~java
package com.example.privacy.reveal;

import java.util.Set;

public record RevealRequestDto(
    String recordRef,
    Set<String> fieldIds,
    String purposeRef,
    String caseRef,
    String actionRef
) {}

public record RevealResultDto(
    String fieldId,
    String fullValue,
    String correlationRef
) {}
~~~

**RevealResultDto** cố ý chứa plaintext vì action mẫu là **VIEW_FULL_ON_SCREEN**; không dùng kiểu này cho log, queue, domain event, cache, export hoặc serialization ở endpoint khác. Trong một API thật phải **validation độ dài, allowlist field và mapping tenant/asset tin cậy**, tránh nhận String tùy ý rồi dùng trong SQL/lookup.

### 16.2. Service kiểm tra quyền trước decrypt

~~~java
package com.example.privacy.reveal;

import org.springframework.stereotype.Service;

@Service
public class ApprovedRevealService {

    private final RevealPolicyEngine policy;
    private final RevealGrantRegistry grants;
    private final ProtectedFieldRepository fields;
    private final AuthorizedDecryptGateway decryptGateway;
    private final RevealAudit audit;

    public ApprovedRevealService(
        RevealPolicyEngine policy,
        RevealGrantRegistry grants,
        ProtectedFieldRepository fields,
        AuthorizedDecryptGateway decryptGateway,
        RevealAudit audit
    ) {
        this.policy = policy;
        this.grants = grants;
        this.fields = fields;
        this.decryptGateway = decryptGateway;
        this.audit = audit;
    }

    public RevealResultDto revealSingleField(
        TrustedActor actor,
        String grantRef
    ) {
        // Đọc scope đã cấp, không cho caller đặt tenant/field/key tùy ý.
        ScopedRevealGrant grant = grants.load(grantRef)
            .orElseThrow(RevealNotAvailableException::new);

        // Current actor + session + object + purpose + field + approval.
        ApprovedRevealScope scope = policy.requireCurrentPermission(
            actor, grant, "VIEW_FULL_ON_SCREEN"
        );

        // Claim chỉ thành công một lần, kiểm tra expiry/version ở storage.
        if (!grants.claimAtomically(scope)) {
            throw new RevealNotAvailableException();
        }

        try {
            ProtectedFieldEnvelope field = fields.findApprovedEnvelope(
                scope.tenantRef(),
                scope.recordRef(),
                scope.assetVersion(),
                scope.singleFieldId()
            ).orElseThrow(RevealNotAvailableException::new);

            // Revalidate at sensitive use boundary if required by policy.
            policy.requireStillCurrent(scope);

            // Gateway selects trusted key mapping and verifies AEAD context.
            String plaintext = decryptGateway.decryptApprovedField(
                scope, field
            );

            audit.recordSafeOutcome(scope, "REVEAL_SUCCEEDED");
            return new RevealResultDto(
                scope.singleFieldId(),
                plaintext,
                scope.correlationRef()
            );
        } catch (RuntimeException failure) {
            audit.recordSafeOutcome(scope, "REVEAL_FAILED");
            throw failure;
        } finally {
            grants.finalizeClaimForSingleUse(scope);
        }
    }
}
~~~

**Đây là code mô tả kiến trúc, không biên dịch độc lập**: **TrustedActor, ScopedRevealGrant, ApprovedRevealScope, RevealPolicyEngine, RevealGrantRegistry, ProtectedFieldRepository, ProtectedFieldEnvelope, AuthorizedDecryptGateway, RevealAudit, RevealNotAvailableException** là abstraction giả định. Cần triển khai rõ transaction/atomic claim, quyền từng field, allowed key scope, idempotency, error handling và không đưa plaintext vào exception. Trong hệ thực, **catch** nên xử lý cả các lỗi kiểm soát khác bằng cơ chế được phê duyệt, nhưng không log raw value hoặc bao một lỗi mất quyền thành cho phép tiếp tục.

**Giới hạn kỹ thuật:** Revalidate giữa khi đọc và decrypt giúp giảm cửa sổ TOCTOU nhưng **không bảo đảm atomicity giữa KMS, database và client**; cần version, event invalidation và policy nhất quán. **finally** có thể đánh dấu claim đã kết thúc ngay cả khi network/client lỗi; đó là hành vi bảo thủ của single-use, không phải framework tự có. Cần định nghĩa cách cấp lại grant hợp lệ khi tác vụ lỗi.

### 16.3. Controller trả response không được cache

~~~java
package com.example.privacy.reveal;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RevealUseControllerExample {

    private final ApprovedRevealFacade facade;

    public RevealUseControllerExample(ApprovedRevealFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/api/reveal-grants/{grantRef}/use")
    public ResponseEntity<RevealResultDto> use(
        @PathVariable String grantRef
    ) {
        RevealResultDto result =
            facade.revealWithAuthenticatedCurrentActor(grantRef);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .header(HttpHeaders.PRAGMA, "no-cache")
            .body(result);
    }
}
~~~

**ApprovedRevealFacade** là abstraction giả định phải lấy actor/session từ nguồn xác thực, không từ request body; route, controller và service cần có **authentication, CSRF protections phù hợp với cơ chế session, method authorization và throttling**. **Cache-Control: no-store** giúp yêu cầu các cache tuân thủ không lưu response; nó **không xóa bản sao đã nằm trong browser extension, screenshot, debugger hoặc máy người xem**, và không thay việc tắt body logging ở proxy/APM.

### 16.4. Không dùng lỗi reveal để “debug dữ liệu”

~~~java
// KHÔNG NÊN:
// log.error("Could not reveal phone {}", plaintext);
// throw new RuntimeException("Invalid address " + fullAddress);

// ĐÚNG HƯỚNG:
// audit.record(reasonCode, grantRef, recordRef, fieldId, outcome);
// response.status = "REVEAL_NOT_AVAILABLE";
~~~

**Log của exception, SQL tracing và HTTP body capture** cũng cần kiểm tra. Không chỉ tự tin vì controller không gọi logger mà bỏ qua framework/proxy ở những lớp khác.

## 17. SQL projection: không load toàn hồ sơ rồi mới che

Một anti-pattern là **SELECT *** toàn bộ customer record, decrypt tất cả, rồi chỉ gửi một trường được phê duyệt. Nó mở rộng plaintext trong memory, query result, ORM snapshot và đôi khi cache. Với reveal một field, query nên chỉ đọc **encrypted envelope của đúng field**.

### Query hạn chế theo tenant/record/case

~~~sql
-- Bảng minh họa, tên cột/kiểu dữ liệu tùy hệ thống thực.
-- Identity và tenant từ server, không từ client tự khai.
SELECT
    s.tenant_ref,
    s.shipment_ref,
    s.asset_version,
    c.phone_ciphertext,
    c.phone_nonce,
    c.phone_tag,
    c.phone_key_ref,
    c.phone_wrapped_dek_ref,
    c.phone_format_version
FROM shipments AS s
JOIN delivery_contacts_encrypted AS c
  ON c.tenant_ref = s.tenant_ref
 AND c.shipment_ref = s.shipment_ref
JOIN support_cases AS t
  ON t.tenant_ref = s.tenant_ref
 AND t.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :approved_shipment
  AND s.asset_version = :approved_asset_version
  AND t.case_ref = :approved_case
  AND t.current_assignee_ref = :authenticated_actor
  AND t.status = 'OPEN';
~~~

SQL này **không đủ tự thân**: phải kiểm tra grant còn hiệu lực, field allowlist, policy purpose, step-up, KMS IAM và egress. Nó minh họa rằng dữ liệu source có thể được lấy **chỉ sau khi giới hạn quan hệ hiện hành và tenant**, thay vì trả cả bảng cho code Java.

### Kiểm tra field scope

Không build tên cột từ request không tin cậy như **"SELECT " + requestedField**. Dùng **allowlist mapping** từ field ID được policy duyệt sang query/DTO cụ thể, parameter hóa điều kiện dữ liệu và cấm identifier injection. Một grant cho **recipient_phone** không cho phép gọi một query **support_note_ciphertext** chỉ vì cả hai cùng ở bảng.

### Khi chỉ cần xem masked

Đường **view masked** có thể dùng **masked projection do server tạo theo policy**, nhưng đừng để API public trả cả **phone_ciphertext + wrapped DEK** chỉ vì không phải plaintext. Ciphertext và metadata vẫn có thể nhạy cảm và bị dùng để khai thác đường giải mã nếu có lỗ hổng khác.

## 18. Decrypt permission và reveal approval là hai lớp độc lập

Một hệ thống có thể mã hóa field bằng **AES-GCM** và dùng **envelope encryption**: DEK mã hóa dữ liệu, KEK được quản lý trong KMS. Tại reveal, backend thường cần **quyền KMS Decrypt/Unwrap** để sử dụng key, cộng với **business reveal grant**.

### So sánh quyền

| Câu hỏi | Ai quyết định? |
| --- | --- |
| Service có thể gọi KMS Decrypt trên key X? | KMS/IAM/key policy. |
| Requester được phép xem field Y của record Z? | Application policy / PDP. |
| Có cần reviewer phê duyệt reveal? | Approval workflow theo risk policy. |
| Grant còn thời hạn, số lần dùng, assignment? | Grant registry + nguồn nghiệp vụ hiện hành. |
| Ciphertext đúng tenant/field/version? | Key registry và AEAD/AAD authentication. |
| Response được chuyển tới browser/recipient nào? | Output/egress policy và PEP. |
| Được sao chép/export kết quả không? | Quyền riêng cho clipboard, export hoặc sharing. |

### AAD không phải approval

**Additional Authenticated Data (AAD)** có thể ràng buộc ciphertext với **tenant_ref, record_ref, field_id, format_version**. Nếu decrypt với context khác, tag AEAD phải fail. Nhưng **AAD không chứng minh actor có quyền**. Tương tự, KMS encryption context do caller cung cấp không tự chứng minh caller thuộc tenant đó; phải dùng nguồn tin cậy.

### Không tạo “decrypt oracle”

**Nguy hiểm:** API nhận **ciphertext, key_ref, approved=true** từ client rồi dùng quyền KMS của backend để trả plaintext. Đây là **confused deputy**: service có quyền cao bị caller ít quyền sai khiến. **Hướng đúng:** API nhận business request **record_ref + approved action**, backend tự resolve tenant/field/key theo registry, check quyền rồi thực hiện duy nhất hành động được phép.

### Khi không cần trả plaintext

Ví dụ nhân viên cần **xác nhận người nhận đã được liên hệ**, service có thể giải mã phone nội bộ để gọi kênh được phép rồi trả **CONTACT_ATTEMPTED**, chứ không cấp reveal full number. Đây là lựa chọn **tối thiểu hóa** đáng ưu tiên trước khi tạo thêm quyền.

## 19. UI/UX an toàn khi reveal trên màn hình

Reveal có phê duyệt không chỉ là policy ở backend. Giao diện cần tránh tạo cảm giác **đã thu hồi được dữ liệu** trong khi plaintext vẫn tồn tại ở nhiều nơi.

### Trước khi reveal

- Hiển thị **masked value hoặc field label**, không gửi raw value vào HTML rồi ẩn bằng CSS.
- Giải thích **mục đích, trường, phạm vi và thời hạn** mà người dùng đang xin.
- Nếu cần step-up, kiểm tra qua identity flow tin cậy, không tin một toggle tại client.
- Với human approval, chỉ hiển thị trạng thái Pending/Approved/Rejected mà **không preload plaintext**.

### Trong phiên reveal

- Chỉ hiển thị **trường thực sự đã được cấp**, không hiển thị toàn customer card.
- Đặt **giới hạn phiên hiển thị** và chủ động đóng khi navigation/timeout/assignment change.
- Cân nhắc **watermark có nội dung metadata** như user/session trên màn hình rủi ro cao; watermark răn đe/truy vết nhưng **không ngăn chụp ảnh**.
- Hạn chế **copy/print/export** theo quyền độc lập; không tuyên bố có thể ngăn tuyệt đối clipboard hoặc ảnh chụp.
- Không đưa plaintext vào **URL, title, browser history, analytics events, error messages, localStorage/sessionStorage, service worker cache**.
- Với screen sharing hoặc hỗ trợ từ xa, xem xét nguy cơ người thứ ba nhìn được màn hình; có quy trình che trước khi chia sẻ nếu phù hợp.

### Sau khi reveal

- Thay giá trị full bằng masked, xóa state/DOM trong **phạm vi app kiểm soát** và không giữ dữ liệu trong state manager dài hạn.
- Không coi **xóa DOM** là xóa mọi copy khỏi memory, ảnh chụp, clipboard hoặc thiết bị.
- Hết grant phải **không cấp response full mới**, kể cả refresh trang hay gọi API trực tiếp.
- Ghi outcome của lần dùng và có khả năng phát hiện truy cập bất thường.

### Không dùng CSS để mask giá trị gốc

~~~html
<!-- KHÔNG AN TOÀN: raw value vẫn nằm trong DOM -->
<span class="masked">0900000000</span>

<!-- HƯỚNG TỐT: server chỉ trả giá trị đã che ở endpoint mặc định -->
<span>******0000</span>
~~~

Ví dụ HTML là **minh họa anti-pattern**, không có nghĩa masked suffix này an toàn với mọi dataset. Người dùng có thể inspect DOM, accessibility tree, network response hoặc browser extension; che bằng visual CSS thuần không bảo vệ raw value đã được gửi xuống client.

## 20. Audit, observability và giới hạn dữ liệu bằng chứng

**Một lần reveal** có thể là sự kiện nhạy cảm. Nếu audit không có gì, khó điều tra overuse; nếu audit lưu full value, nó tạo **kho dữ liệu gốc thứ hai** mà việc masking ban đầu muốn tránh.

### Event metadata đề xuất

~~~json
{
  "event_ref": "reveal-use-demo-102",
  "occurred_at": "2026-11-30T10:10:00Z",
  "request_ref": "reveal-request-demo-011",
  "grant_ref": "reveal-grant-demo-091",
  "actor_ref": "support-agent-demo-07",
  "workload_ref": "support-api-prod",
  "approver_ref": "support-supervisor-demo-03",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_ref": "delivery-contact",
  "record_ref": "shipment-demo-042",
  "field_ids": ["recipient_phone"],
  "purpose_ref": "resolve_assigned_delivery_ticket",
  "action": "VIEW_FULL_ON_SCREEN",
  "policy_ref": "reveal_approval_policy:v3",
  "approval_decision": "APPROVED",
  "grant_status_at_use": "ACTIVE",
  "step_up_status": "SATISFIED",
  "operation_outcome": "REVEAL_SUCCEEDED",
  "correlation_ref": "support-flow-demo-102"
}
~~~

**Dữ liệu hoàn toàn giả.** Metadata vẫn có thể liên kết với cá nhân và tài sản, nên audit phải có **classification, quyền đọc, retention, hạn export và bảo vệ tính toàn vẹn**. Không ghi full phone/address, raw token, DEK, plaintext, request body hoặc screenshot đầy đủ để chứng minh một lần reveal.

### Ba loại event

| Sự kiện | Nội dung chính | Không được suy ra |
| --- | --- | --- |
| **REQUEST_SUBMITTED** | Có nhu cầu xin xem; scope và lý do. | Dữ liệu đã được xem. |
| **APPROVED/REJECTED** | Có quyết định của workflow; reviewer, policy version. | Approval chắc chắn đã được dùng. |
| **GRANT_USED / REVEAL_SUCCEEDED** | Backend đã thực hiện một use theo scope; kết quả. | Người dùng đã đọc/không chụp ảnh, hoặc mọi bản sao đã biến mất sau timeout. |

### KMS audit không thay ứng dụng audit

Một KMS có thể chỉ ghi **service account đã unwrap DEK**, không ghi **nhân viên, ticket hay từng field** dùng từ DEK đó. Vì vậy cần liên kết **key operation metadata** với **business use events** mà không đưa plaintext vào log. Nếu cache DEK cho nhiều lần dùng, audit KMS **không bằng** số lần reveal thực tế.

### Chỉ số vận hành đáng theo dõi

**Approval rate, rejection rate, request-to-approval latency, grants expired unused, single-use consumption, failed revalidation, step-up failures, reveal count theo actor/workload/field, high-risk bulk attempts, external recipient attempts, break-glass use và audit coverage**. Không đưa giá trị gốc vào metric label hay log để tăng khả năng quan sát.

## 21. Reveal và tài liệu đã redaction: một ranh giới đặc biệt

Với tài liệu PDF, ảnh, hồ sơ đính kèm hoặc bản xuất văn bản, **redaction** thường có mục tiêu **loại dữ liệu khỏi bản công bố**, không chỉ che bằng hình chữ nhật. Nếu dữ liệu đã được redaction đúng cách, người xem không nên có khả năng khôi phục nó từ bản công bố.

### Redaction an toàn phải xét các lớp

| Thành phần | Sai lầm | Kiểm tra thích hợp |
| --- | --- | --- |
| **Text layer** | Vẽ một hình chữ nhật đen lên chữ, text vẫn copy được. | Xóa thật nội dung thuộc vùng redacted khỏi object/text stream. |
| **OCR layer** | Chỉ che ảnh scan, OCR text phía dưới vẫn chứa dữ liệu. | Kiểm tra và loại nội dung OCR tương ứng. |
| **Annotations/comments** | Comment chứa tên, email hoặc giá trị gốc. | Rà annotation và phần đính kèm liên quan. |
| **Metadata/XMP** | Tiêu đề/tác giả/keyword chứa thông tin không nên công bố. | Loại metadata không cần thiết theo contract. |
| **Embedded files/attachments** | Tệp nhúng vẫn chứa bản chưa redacted. | Kiểm kê và xử lý file nhúng. |
| **Layers/hidden elements** | Layer ẩn hoặc object bị phủ vẫn tồn tại. | Kiểm tra cấu trúc và xuất bản đã sanitize. |
| **Revision/history** | Bản lưu trước hoặc phiên bản cloud còn dữ liệu gốc. | Quản trị quyền/version và lịch retention nguồn gốc. |
| **Thumbnail/preview/search** | Preview hoặc index còn đoạn văn gốc. | Làm sạch hoặc tái tạo từ bản đã redacted. |

**Một nút “Reveal vùng đã che” trên bản PDF công khai không nên được thiết kế nếu redaction thực sự đã loại dữ liệu.** Nếu cần cho người được phép xem nội dung gốc, hãy cấp quyền đối với **tài liệu nguyên bản trong kho Restricted/Confidential còn hợp lệ**, có workflow riêng và không thay đổi bản đã công bố.

### Khi tài liệu chỉ dùng presentation mask

Nếu tài liệu chỉ hiển thị overlay che nhưng giữ raw text trong tệp, đó **không phải bản redacted an toàn**. Việc cho phép reveal bằng cách tắt overlay là thao tác giao diện, không bảo vệ trước người tải file, copy text hoặc công cụ trích xuất. Đừng dùng cơ chế này cho tài liệu phát hành ra ngoài với yêu cầu redaction.

### Kiểm thử bản đã redaction

Với **fixture dữ liệu giả**, kiểm tra cả **render, copy/paste text, text extraction, PDF structure, OCR, annotation, metadata, embedded file và search index** trước khi công bố. Kiểm thử cần phù hợp định dạng; không dựa chỉ vào ảnh chụp “vùng đã đen” để tuyên bố nội dung không thể truy xuất.

## 22. Copy, download, print, screenshot và sharing là hành động riêng

Sau khi value được reveal trên UI, nguy cơ lớn nhất có thể chuyển từ **đọc không đúng quyền** sang **phát tán không kiểm soát**. Quyền **VIEW_FULL_ON_SCREEN** không mặc nhiên là:

- **COPY_FULL_VALUE** vào clipboard.
- **PRINT_FULL_VIEW** hoặc xuất qua browser print.
- **EXPORT_CSV/PDF** chứa một hay nhiều trường đầy đủ.
- **BULK_DOWNLOAD** hoặc chạy API truy xuất hàng loạt.
- **SHARE_WITH_EXTERNAL_RECIPIENT**.
- **WRITE_FULL_VALUE_TO_TICKET** hoặc ghi lại trong case note.

### Policy theo action

| Action | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **View masked** | Ẩn các ký tự nhạy cảm. | Default, không cần reveal grant. |
| **Reveal one field** | Full phone của một shipment. | Scoped approval/JIT, bước xác thực, TTL và audit. |
| **Copy** | Dán phone vào công cụ điều phối được duyệt. | Có thể yêu cầu action riêng hoặc cấm nếu có đường tích hợp trực tiếp. |
| **Print** | In phiếu giao có trường cần thiết. | Print template/recipient, nhãn, kiểm soát bản giấy, retention. |
| **Export** | Tạo CSV cho carrier. | Field/row allowlist, tenant/assignment, expiry, storage và recipient. |
| **Share** | Gửi dữ liệu cho đối tác khác. | Sharing grant riêng, purpose và hợp đồng/điều kiện xử lý. |

### Screenshot không thể được ngăn tuyệt đối

Frontend có thể ẩn nút copy, đặt timeout, không cho in hoặc dùng watermark, nhưng người dùng có thể **chụp ảnh màn hình bằng thiết bị khác**. Vì thế phải giảm **số lượt reveal, số field và thời gian hiển thị**, kết hợp kiểm soát tổ chức, giám sát và trách nhiệm sử dụng. **Không quảng cáo tính năng “chống chụp màn hình tuyệt đối”**.

### Không gửi raw data qua email để xin approval

Một workflow sai là gửi email: “Bạn có đồng ý để nhân viên xem số 09... và địa chỉ ... không?”. Chính email approval đã **tiết lộ giá trị gốc trước khi phê duyệt**. Task gửi approver nên chứa **metadata/thông tin đã mask đủ quyết định**, link tới case đúng quyền và không dùng token approve không có xác thực.

## 23. Bản sao, cache và nguy cơ lộ dữ liệu sau reveal

Một lần backend trả raw value có thể tạo ra các bản sao mới. Cần nhìn theo **data map**, không chỉ theo màn hình.

~~~mermaid
flowchart LR
    S[("Protected source / encrypted field")] --> A["Authorized reveal service"]
    A --> UI["Browser memory / DOM"]
    A -. "Nguy cơ body capture" .-> L[("Proxy / APM / logs")]
    UI -. "Nguy cơ" .-> B[("Clipboard / screenshot / downloads")]
    UI -. "Nguy cơ" .-> C[("Cache / local storage / extensions")]
    A -. "Nếu sai workflow" .-> Q[("Queue / retry / DLQ")]
    A --> E["Policy-controlled action/recipient"]
    E --> R[("Recipient storage / backup")]
    A --> M[("Audit metadata only")]
    R --> T["Retention / contract / deletion"]
    B --> T
    C --> T
    Q --> T
    L --> T
~~~

### Rủi ro theo từng tầng

| Nơi | Rủi ro | Biện pháp phù hợp |
| --- | --- | --- |
| **HTTP reverse proxy/CDN** | Cache raw response; log body/query string. | HTTPS, no-store, tắt body capture, hạn chế logs và cache theo policy. |
| **Browser DOM/state** | Raw field tồn tại dù hiển thị lại masked. | Chỉ đưa raw khi reveal, xóa state sau thời gian dùng; không lưu localStorage. |
| **Clipboard** | Người dùng dán sang hệ không được duyệt. | Action riêng/hướng dẫn, ưu tiên thao tác qua backend; không tin có thể thu hồi clipboard mọi thiết bị. |
| **Application cache** | Giá trị có thể phục vụ lại sau grant hết hạn. | Không cache full reveal; nếu cache nào cần, bắt buộc gắn scope và revalidate. |
| **Redis** | Raw payload tồn tại trong persistence/replica. | Tránh lưu raw; quản lý TLS/IAM/TTL/lifecycle và bản sao. |
| **Queue/retry** | Job chứa phone/address vẫn chạy sau revoke. | Queue tham chiếu + purpose + version; reauthorize ở lúc thực thi. |
| **Log/APM/tracing** | Framework tự ghi request/response body. | Redaction filter, loại raw payload, kiểm thử bằng marker giả. |
| **PDF/CSV export** | Tạo bản không còn được UI kiểm soát. | Separate export approval, recipient validation, expiry và deletion rule. |
| **Search index** | Đoạn raw xuất hiện khi full value đã được index. | Không index raw field nếu không có nhu cầu; query/retention controls. |
| **Backup** | Snapshot chứa data/source đã có thể hết hạn. | Retention và restore reconciliation; không hồi sinh grant đã thu hồi. |

**Hết thời gian reveal chỉ ngăn các lần đọc mới nếu PEP thực thi đúng.** Nó **không đồng nghĩa đã xóa mọi plaintext được hiển thị trước đó**. Cần phân biệt **session exposure** với **managed data lifecycle**.

## 24. Retention, deletion và legal hold liên quan reveal thế nào?

Reveal chỉ được phép trên dữ liệu **đang tồn tại và được xử lý hợp lệ**. Một approval cũ không cho phép lấy dữ liệu đã xóa, một **legal hold** không tự cấp quyền sử dụng dữ liệu giữ lại cho mọi mục đích.

### Các tình huống

| Tình huống | Quyết định phù hợp |
| --- | --- |
| Record còn hợp lệ cho workflow, approval còn hiệu lực. | Có thể reveal sau khi kiểm tra tất cả quyền hiện hành. |
| Purpose ban đầu đã kết thúc, dữ liệu vẫn giữ vì nghĩa vụ khác. | **Không tự reveal cho purpose cũ**; phải xem quyền phục vụ nghĩa vụ còn hiệu lực. |
| Dữ liệu bị giữ bởi hold trong một case. | Hold có thể hạn chế xóa, **không phải grant** cho nhân viên bất kỳ. |
| Trường đã được xóa theo deletion rule. | Không khôi phục từ backup chỉ để đáp ứng một grant cũ. |
| Record bị gắn trạng thái DELETE_PENDING. | Theo policy, có thể ngừng reveal mới trước khi thao tác xóa vật lý hoàn tất. |
| Backup chứa dữ liệu cũ. | Reconcile retention và current permissions trước khi phục vụ lại. |
| Reveal audit hết hạn. | Xử lý theo **lịch lưu audit riêng**, không giữ metadata vô hạn. |
| Dữ liệu gốc đã thật sự anonymized. | Không có cơ chế “reveal danh tính” chỉ từ bản đã ẩn danh phù hợp. |

### Phân biệt thời hạn

- **Retention của dữ liệu nguồn:** do mục đích/loại dữ liệu và lịch đã phê duyệt.
- **Expiry của reveal grant:** thường ngắn, gắn use case và mức rủi ro.
- **Thời gian hiển thị UI:** có thể ngắn hơn grant; kết thúc sau thao tác hoặc navigation.
- **Retention của approval/audit evidence:** có thể khác nguồn và phải có lý do riêng.
- **Retention của export/temporary file:** phụ thuộc recipient, contract và vòng đời của bản sao.

**Không lấy thời hạn grant làm retention của bản gốc**, hoặc ngược lại. Một phone có thể phải giữ trong workflow giao dịch lâu hơn vài phút, nhưng không có nghĩa agent được reveal phone trong suốt thời gian lưu đó.

### Crypto-erasure và key permission

Nếu field được mã hóa, revoke Decrypt permission không phải xóa ciphertext. Hủy key chỉ có thể hỗ trợ crypto-erasure khi key scope và các bản plaintext/backup đáp ứng điều kiện chặt; không hủy key dùng chung với dữ liệu đang có nghĩa vụ giữ chỉ để giải quyết một reveal request bị thu hồi.

## 25. Break-glass: mở dữ liệu khẩn cấp dưới kiểm soát

Một số sự cố hoặc nhiệm vụ nguy cấp có thể yêu cầu **reveal ngoài quy trình thông thường**, nhưng **break-glass không phải superuser bypass tất cả**. Quy trình phải được tổ chức phê duyệt trước về nguyên tắc và có các giới hạn rõ.

### Thành phần tối thiểu

1. **Incident/case ref** có thể kiểm tra, không là “urgent” tự khai.
2. **Requester** được xác thực mạnh; lý do được mã hóa dưới dạng reason code hoặc nội dung tối thiểu.
3. **Scope** rõ tenant, record, field, action, recipient và thời lượng.
4. **Approval/dual control** nếu policy và tình huống cho phép; trong trường hợp cần hành động ngay, có thể áp cơ chế emergency authorization được thiết kế trước cùng **hậu kiểm độc lập**.
5. **Không vượt hard prohibition** hoặc mục đích xử lý bị cấm theo điều kiện áp dụng.
6. **Theo dõi gần thời gian thực** nếu mức rủi ro yêu cầu.
7. **Hết hạn/revoke tự động**, không để quyền đặc biệt trở thành permanent role.
8. **Báo cáo hậu kiểm** và xử lý bản sao nếu có plaintext đã được chuyển ra ngoài.

### Ví dụ chính sách ngoại lệ

~~~yaml
exception_ref: reveal-breakglass-demo-022
incident_ref: delivery-incident-demo-101
requester_ref: authorized-oncall-demo-02
tenant_ref: tenant-demo-A
record_scope:
  - shipment-demo-042
field_ids:
  - recipient_phone
action: VIEW_FULL_ON_SCREEN
purpose_ref: resolve_approved_service_incident
approval_mode: emergency_workflow_with_independent_review
effective_at: "2026-12-01T09:00:00Z"
expires_at: "2026-12-01T09:15:00Z"
max_uses: 1
non_overridable_policy_checks: required
post_use_review_ref: incident-review-demo-022
audit_ref: reveal-breakglass-audit-demo-022
~~~

Đây là **dữ liệu giả và policy minh họa**, không phải mẫu pháp lý chung. Nếu một nhóm thường xuyên dùng break-glass để xử lý công việc hàng ngày, phải xem lại **workflow chính, thiếu quyền nghiệp vụ hợp lệ hoặc xu hướng lạm quyền**, không chỉ tăng hạn mức exception.

## 26. Vận hành approval khi hệ thống phụ thuộc bị lỗi

Hệ thống reveal có thể phụ thuộc **IdP/step-up, case service, approval workflow, policy registry, KMS, database, cache và network**. Cần phân biệt lỗi quyền với lỗi khả dụng.

| Lỗi | Phản ứng đúng hướng |
| --- | --- |
| **Approval service không phản hồi** | Không tự tạo approval giả; giữ Pending hoặc áp emergency workflow đã định nghĩa nếu hợp lệ. |
| **Policy registry thiếu rule** | Deny/hold cho đến khi được xác minh; không coi missing policy là allow. |
| **Case/assignment source lỗi** | Không đoán actor còn được phân công; chọn fail-safe behavior đã duyệt. |
| **Step-up không xác minh được** | Không tin cờ frontend; yêu cầu lại hoặc từ chối. |
| **KMS/Decrypt unavailable** | Không dùng static fallback key; thông báo an toàn và retry có giới hạn. |
| **Grant đã dùng/hết hạn** | Không trả plaintext thêm; hướng dẫn xin lại nếu nhu cầu còn hợp lệ. |
| **Record version đổi** | Re-evaluate scope/approval; không lấy grant cũ mở object mới. |
| **Audit sink tạm lỗi** | Hành vi theo risk policy: có thể hold high-risk reveal hoặc dùng cơ chế buffer bảo vệ đã duyệt, không bỏ audit âm thầm. |
| **UI không gửi được response** | Không mặc định cấp lại raw value; xử lý idempotency và xác minh lại. |

### Fail closed không đồng nghĩa đóng toàn bộ nghiệp vụ

Khi không thể reveal full address, hệ thống có thể vẫn cho xem **masked phone, status hoặc reference code** nếu những hành động này độc lập và đã được cấp quyền. Đây là **graceful degradation**: không mở thêm dữ liệu nhạy cảm để chữa lỗi, nhưng không cần làm ngừng mọi chức năng không cần plaintext.

### Thông báo lỗi không nên tiết lộ metadata

Phản hồi cho caller không đủ quyền có thể dùng **REVEAL_NOT_AVAILABLE** hoặc thông điệp phù hợp, tránh tiết lộ “số điện thoại thuộc tenant B đã tồn tại nhưng bạn thiếu KMS grant”. Audit nội bộ có quyền có thể phân biệt **wrong tenant, grant expired, approval missing, record version mismatch** để xử lý.

## 27. Đo hiệu lực: từ approval tới hành động reveal thực tế

Một dashboard chỉ đếm **số request được Approve** chưa chứng minh PEP đã chặn những lượt reveal trái quyền. Cần đo cả **policy, enforcement, audit và exposure**.

### Metric và rủi ro diễn giải

| Chỉ số | Mục tiêu | Không nên suy ra |
| --- | --- | --- |
| **Requests by field/action/risk tier** | Biết nhu cầu reveal tăng ở đâu, có thể thay bằng masked/flag không. | Nhiều request luôn là dấu hiệu lạm dụng. |
| **Approval/rejection rate** | Theo dõi quyết định reviewer và thay đổi hành vi. | Approval cao nghĩa là chính sách tốt. |
| **Unauthorized attempts blocked** | Ghi nhận deny tại PEP trước plaintext. | Mọi đường API/worker đã được kiểm soát nếu thiếu coverage. |
| **Grant-to-use ratio** | Có bao nhiêu grant được dùng so với được cấp. | Grant unused không có rủi ro nếu vẫn còn active quá lâu. |
| **Expired/revoked grants** | Kiểm tra expiry và khả năng thu hồi. | Mọi cached plaintext đã bị xóa. |
| **Single-use duplicate attempts** | Phát hiện replay/race/multiple tabs. | Mọi duplicate là tấn công; có thể là retry do lỗi mạng. |
| **Step-up assurance coverage** | Tỷ lệ high-risk reveal có xác thực tăng cường hợp lệ. | MFA đã kiểm tra đúng object/field/purpose. |
| **SoD compliance** | Reviewer độc lập khi policy yêu cầu. | Hai account chắc chắn là hai người nếu identity không được quản lý. |
| **Bulk/suspicious access** | Xác định nhiều field/record bị mở trong một khoảng thời gian. | Một lượt reveal nhỏ luôn an toàn. |
| **Downstream copy leakage** | Test raw value có xuất hiện ở log, cache hoặc export không. | Không tìm thấy trong một log nghĩa là mọi kho sạch. |
| **Audit correlation coverage** | Kết nối request, approval, grant, business use và KMS event. | KMS event luôn tương đương một lần reveal. |
| **Exception aging** | Break-glass, pending review và quyền tạm chưa kết thúc. | Mọi exception lâu là hợp pháp. |

### Ví dụ định nghĩa cohort

~~~text
eligible_reveal_attempts =
    những request đến đúng PEP của các endpoints trong phạm vi giám sát
evaluated_attempts =
    những attempt có quyết định policy ghi nhận đầy đủ
verified_denials =
    số attempt bị chặn trước plaintext khi policy deny
verified_allowed_uses =
    số lần PEP cho phép một scoped use và ghi outcome

policy_evaluation_coverage =
    evaluated_attempts / eligible_reveal_attempts
    (nếu mẫu số > 0)

grant_use_ratio =
    số scoped grants được sử dụng / số scoped grants được cấp
    (chỉ khi cohort và khoảng thời gian nhất quán)
~~~

**Không tự gán 100% khi denominator bằng 0**; dùng **NO_DATA/NOT_APPLICABLE** theo định nghĩa. Quan trọng hơn, **eligible_reveal_attempts** chỉ có ý nghĩa nếu biết tất cả đường plaintext: API, job, export, admin console, debug endpoint và decrypt broker. Nếu thiếu coverage, phải báo rõ **UNKNOWN/PARTIAL**, không công bố một KPI bảo vệ tuyệt đối.

### Phát hiện over-reveal

Một người có thể reveal **mỗi lần một record** nhưng thực hiện hàng nghìn lần, vượt mục đích ban đầu. Cần giám sát **tổng lượt reveal, độ đa dạng record, field, tenant, case và khối lượng theo cửa sổ**, với ngưỡng được owner phê duyệt, không tự đặt con số “10 lần/ngày” áp mọi nhóm.

## 28. Ma trận kiểm thử: từ preflight tới chống lộ bản sao

Kiểm thử nên dùng **dữ liệu giả** và bao quát cả policy logic, race, lỗi dịch vụ, UI, egress, audit, retention và các luồng không đi qua controller thông thường.

| Nhóm | Fixture/kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| **Masked default** | Người có quyền xem trạng thái nhưng không có reveal grant. | API chỉ trả field đã mask/giảm độ chi tiết; raw value không có trong DOM/network. |
| **Happy path** | Requester đúng tenant/ticket; approval và step-up đầy đủ. | Chỉ một field được reveal trong thời hạn/số lần được cấp. |
| **No valid purpose** | Role support xin full contact “để tham khảo”. | Deny hoặc không cấp approval vì không có use case hợp lệ. |
| **No relation** | Agent không được phân công case. | Deny trước đọc/decrypt dữ liệu gốc. |
| **Cross-tenant** | Tenant A dùng record_ref tương tự tenant B. | Không reveal B; không lộ sự tồn tại nếu response policy yêu cầu. |
| **Wrong field** | Grant phone nhưng request address. | Deny; grant không mở rộng field. |
| **Action mismatch** | Grant VIEW_FULL_ON_SCREEN dùng cho CSV export. | Deny export; cần action approval riêng. |
| **Missing approval** | Policy yêu cầu human review nhưng request mới ở Pending. | Không cấp grant hoặc plaintext. |
| **Approver outside scope** | Reviewer không có quyền với asset/risk tier. | Không thể Approve hợp lệ. |
| **Self-approval** | Requester tự duyệt yêu cầu thuộc nhóm bắt buộc độc lập. | Deny approval, log reason code. |
| **Two-person integrity** | Policy cần hai người duyệt nhưng hai account do cùng người kiểm soát. | Workflow kiểm soát danh tính thực theo thiết kế, không chỉ count accounts. |
| **Approval tampering** | Client gửi approved=true/approver_ref giả. | Server bỏ qua claim tự khai, kiểm tra approval registry. |
| **Expired grant** | Dùng sau expires_at. | Backend từ chối trước decrypt. |
| **Single-use replay** | Cùng grant gọi hai lần. | Một lần sử dụng hợp lệ; lần sau deny theo policy. |
| **Concurrent tabs** | Hai request đồng thời cùng grant một lần. | Atomic claim chỉ cho một request vượt, không double reveal. |
| **Session change** | Grant từ session A được dùng ở session B. | Deny nếu session binding là điều kiện. |
| **Step-up stale** | MFA được thực hiện quá cửa sổ theo policy. | Require new step-up, chưa reveal. |
| **Assignment changed** | Ticket chuyển agent sau approval. | Revalidate và deny agent cũ. |
| **Asset version changed** | Record được chuyển tenant/sửa version sau grant. | Không dùng grant cũ để reveal phiên bản mới. |
| **Classification changed** | Field nâng từ Confidential lên Restricted. | Re-evaluate theo policy hiện hành. |
| **KMS granted, business denied** | Workload có key nhưng requester không có record permission. | Deny trước KMS; không trộn key capability với application grant. |
| **Wrong AAD/tag** | Ciphertext context sai hoặc bị sửa. | Authenticated decrypt fail; không trả plaintext một phần. |
| **Unknown key scope** | Client gửi arbitrary keyRef. | Không dùng; key do server trusted registry resolve. |
| **Policy service unavailable** | Không tải được rule hiện hành. | Không fail-open; deny/hold theo policy. |
| **Approval service unavailable** | Human reviewer không phản hồi. | Pending, không trả raw; emergency workflow riêng nếu được duyệt. |
| **KMS unavailable** | Key service timeout. | Bounded retry/hold, không hardcode fallback key. |
| **Audit sink failure** | Không ghi được event high-risk reveal. | Xử lý theo fail-safe policy, không im lặng bỏ audit. |
| **No-store response** | Reveal qua API/proxy. | Response có cache directives, không bị cache trong managed layer. |
| **Frontend CSS-only mask** | Raw phone có mặt trong response mặc định. | Test fail; cần masked backend projection. |
| **Browser navigation** | Reveal xong điều hướng sang màn khác. | UI xóa raw state trong phạm vi kiểm soát; không tái phục vụ từ cache. |
| **Copy/export** | User có reveal grant nhưng thiếu copy/export grant. | Không mở endpoint export; không coi ẩn nút là enforcement duy nhất. |
| **Logging/APM** | Fixture có chuỗi nhận diện giả. | Không có chuỗi raw trong log, trace, exception, support ticket ngoài scope. |
| **Async replay** | Job cũ mang approval hết hạn. | Không dùng grant cũ; reauthorize tại thời điểm sử dụng. |
| **Mass enumeration** | Nhiều request record nhỏ liên tiếp. | Row policy + aggregate risk/rate monitoring hoạt động. |
| **Irreversible redaction** | Bản PDF đã redaction an toàn với dữ liệu giả. | Không extract được raw content từ bản công bố/lớp ẩn/metadata. |
| **Redaction source access** | Cần xem bản PDF gốc còn hợp lệ. | Qua workflow truy cập original source riêng, không “unredact” bản công bố. |
| **Deletion complete** | Field đã được xóa theo rule. | Approval cũ không kích hoạt restore từ backup. |
| **Legal hold** | Dữ liệu giữ vì case có hold. | Hold không tự cấp quyền reveal cho một actor khác. |
| **Backup restore** | Khôi phục bản chứa grant hoặc data cũ. | Current permission/lifecycle được reconcile trước khi phục vụ. |
| **New field** | Thêm free_text_note vào customer entity. | Không tự kế thừa quyền reveal/serializer từ phone. |

### Kiểm thử phải quan sát cả side effects

Nếu chỉ assert **HTTP 403**, test có thể bỏ qua việc backend **đã gọi KMS và ghi raw field vào log** trước khi từ chối. Với các ca deny quan trọng, cần kiểm tra **KMS adapter not called, DB projection không lấy trường cấm, event không chứa raw, audit reason hợp lệ**. Với ca allow, phải xác nhận **chỉ field được cấp xuất hiện**, không có dữ liệu dư từ serializer.

### Tài liệu redaction cần test ngoài UI

Không chỉ xem hình render. Với fixture đã gắn chuỗi đánh dấu giả, có thể kiểm tra **text extraction, OCR/hidden text, metadata, comments, embedded files, search indexing**; công cụ kiểm tra/độ bao phủ phải được ghi rõ. Không dùng một kết quả kiểm tra ảnh để khẳng định tệp đã được redacted an toàn hoàn toàn.

## 29. Gherkin: tiêu chí nghiệm thu cho approved reveal

~~~gherkin
Feature: Approved reveal of protected fields

  Scenario: Masked values are the default
    Given a support agent may view a shipment status
    And the shipment has a confidential recipient phone
    When the agent opens the shipment page without a reveal grant
    Then the response contains only the approved masked representation
    And the raw phone is absent from the default API payload

  Scenario: A scoped approved reveal can be used once
    Given an agent is assigned to an open support case
    And an authorized independent reviewer approved one phone field
    And step-up authentication is valid for the current session
    When the agent uses the scoped single-use reveal grant
    Then only that phone field is returned for the approved action
    And the response is marked not to be cached
    And the business use is audited without the raw phone
    When the agent tries to reuse the same grant
    Then the service refuses a second reveal

  Scenario: An approval cannot grant access outside the tenant
    Given a reviewer accidentally approves a request for another tenant
    And the requesting actor has no authorized record relation
    When the actor tries to use the approved grant
    Then the policy enforcement point denies before decryption
    And no protected value is returned

  Scenario: Approval cannot be forged by the caller
    Given the request body contains an approval flag and reviewer identity
    But the trusted approval registry has no valid approval
    When the requester calls the reveal endpoint
    Then the server rejects the reveal request
    And caller supplied approval claims are ignored

  Scenario: Assignment change invalidates the existing grant
    Given agent A has an approved reveal for ticket X
    And the ticket has since been reassigned to agent B
    When agent A uses the still unexpired grant
    Then the current assignment is revalidated
    And the reveal is denied without returning plaintext

  Scenario: Viewing is not permission to export
    Given an agent has a valid grant to view one phone on screen
    When the agent tries to export all customer contacts
    Then the export is denied without a separate approved workflow
    And the one-field reveal grant is not treated as bulk access

  Scenario: A source redacted document is not reconstructed from release
    Given a published PDF was properly redacted
    And the unredacted source is stored separately with restricted access
    When an operator requests the original content
    Then the published file is not unredacted
    And access to the source is evaluated as a separate protected asset

  Scenario: Deleted data is not restored for an old reveal grant
    Given a field was removed under an approved deletion rule
    And a prior reveal grant still appears in a backup
    When a restored system evaluates the old grant
    Then it reconciles current access and deletion decisions
    And the deleted field is not silently returned to active use

  Scenario: Emergency reveal remains auditable and bounded
    Given an approved incident qualifies for emergency access
    When the authorized operator starts a break-glass reveal
    Then field, record, purpose, recipient and expiry are restricted
    And an independent post-use review is recorded as required
    And no non-overridable prohibition is bypassed
~~~

Các scenario là **tiêu chí thiết kế**, chưa phải kết quả đã chạy. Trong test thực, phải định nghĩa observable signals tương ứng với kiến trúc, sử dụng fixture giả và key test riêng; không yêu cầu operator reveal dữ liệu thật để xác minh logic.

## 30. Tình huống xuyên suốt: Reveal liên hệ giao hàng theo ticket

### 30.1. Bối cảnh

Một nền tảng thương mại điện tử đa tenant gồm:

- **Order Service:** mã đơn, trạng thái và thông tin giao nhận cần thiết.
- **Shipment Service:** carrier assignment, thời điểm giao, tenant và trạng thái.
- **Support System:** ticket, người được phân công, lý do hỗ trợ và approval workflow.
- **Contact Vault:** bản mã hóa của recipient_phone và delivery_address.
- **KMS:** quản lý DEK/KEK hoặc key operations theo policy.
- **Partner Gateway:** gửi dữ liệu cần thiết cho carrier được duyệt.
- **Audit/Monitoring:** metadata của request, approval, reveal use và chuyển dữ liệu.
- **Redis/backup/object exports:** các bản sao cần data map, quyền và retention riêng.

Một UI hỗ trợ đang hiển thị:

~~~text
Ticket: T-DEMO-017
Shipment: S-DEMO-042
Tenant: A
Phone: ******1234
Address: [MASKED]
Delivery status: FAILED_ATTEMPT

Actions:
  [Request approved phone reveal]
  [Contact recipient through approved gateway]
~~~

**Tất cả mã, giá trị và trạng thái đều giả.** UI mặc định không nên chứa raw phone/address trong HTML hoặc một state object chỉ bị ẩn bằng CSS.

### 30.2. Luồng được phép

1. Nhân viên A đã xác thực mở **ticket T-DEMO-017** đang được giao cho họ.
2. Họ muốn xác minh phone để giải quyết một lần giao thất bại; trước hết hệ thống đề xuất **Contact via Gateway** không cần reveal full nếu phù hợp.
3. Nếu use case thật sự cần xem, A yêu cầu **recipient_phone của S-DEMO-042**, action **VIEW_FULL_ON_SCREEN**, reason **verify_delivery_contact**.
4. PDP kiểm tra **tenant, case, current assignment, purpose, label, field và quyền requester**.
5. Rule xác định **human approval** cần thiết; reviewer B có thẩm quyền nhìn metadata và duyệt **một field, một shipment, một phiên**.
6. A hoàn thành **step-up** theo mức assurance của policy.
7. Backend tạo grant **short-lived, max_uses=1**, gắn actor/session/case/record/field/action/policy version.
8. Khi A bấm Reveal, PEP **revalidate case và record**, atomic claim grant, đọc **chỉ phone envelope** và sử dụng key được duyệt.
9. UI nhận full phone chỉ ở endpoint reveal, response **no-store**, không được cache/log.
10. Sau lần dùng, grant chuyển **CONSUMED**; hệ thống ghi metadata và không cho refresh lấy full value lần nữa bằng grant cũ.

### 30.3. Sơ đồ sequence

~~~mermaid
sequenceDiagram
    actor A as Support agent
    participant UI as Support UI
    participant PDP as Policy/Case service
    participant RV as Independent reviewer
    participant GR as Grant registry
    participant DB as Contact vault
    participant KEY as Approved decrypt gateway
    participant AUD as Safe audit
    A->>UI: Request one-field reveal for assigned ticket
    UI->>PDP: Scope + verified actor + purpose
    PDP->>PDP: Check tenant, case, label, field and action
    PDP->>RV: Approval task (metadata, not plaintext)
    RV-->>PDP: Approve scope or deny
    PDP-->>UI: Step-up required if approved
    A->>UI: Complete trusted step-up
    UI->>GR: Issue short-lived scoped grant
    GR-->>UI: Opaque grant reference
    A->>UI: Use grant
    UI->>PDP: Revalidate current actor and record scope
    PDP-->>UI: Scoped allow
    UI->>GR: Atomic single-use claim
    GR-->>UI: Claim accepted
    UI->>DB: Select one approved encrypted field
    DB-->>UI: Envelope and trusted metadata
    UI->>KEY: Authorized decrypt with AEAD context
    KEY-->>UI: Verified plaintext for approved field
    UI-->>A: No-store response, one revealed field
    UI->>AUD: Record outcome without plaintext
    UI->>GR: Finalize single-use claim
~~~

**Sơ đồ logic** không hàm ý UI/browser thực sự giữ khóa hoặc tự gọi DB: các mũi tên từ UI trong luồng giải mã tượng trưng cho **backend API xử lý request xuất phát từ UI**. Trong triển khai thật, **DB, KMS và grant registry nằm phía server**. Quyền không được quyết định bởi browser và grant không được đưa raw key ra client.

### 30.4. Các tình huống biên

| Tình huống | Phản ứng đúng hướng |
| --- | --- |
| Reviewer B đã duyệt, A bị chuyển khỏi ticket. | Deny khi use; revoke/revalidate grant. |
| A muốn reveal cả delivery_address. | Yêu cầu field/scope riêng; không chỉnh grant phone cũ. |
| A bấm Copy sau reveal. | Áp quyền COPY hoặc chính sách cấm riêng; không coi VIEW là EXPORT. |
| Carrier được đổi giữa request và use. | Kiểm tra lại assignment/recipient trước khi chuyển bất kỳ plaintext. |
| Approval service timeout. | Pending; không cho phép mặc định. |
| Contact Vault trả record version mới. | Không dùng approval cũ cho version khác nếu policy yêu cầu reapproval. |
| KMS decrypt thành công nhưng UI/network lỗi. | Grant use outcome không tự hoàn tác; không replay raw value không có kiểm tra. |
| Audit event không gửi được. | Safe fallback đã duyệt; không ghi raw phone vào logger dự phòng. |
| Phone đã bị xóa hợp lệ. | Không khôi phục từ backup để “sửa lỗi reveal”. |
| Cần xuất danh sách giao cho carrier. | Quy trình export theo field/row/recipient/retention riêng. |

### 30.5. Vì sao không chỉ cho xem mọi phone trong 10 phút?

Một quyền **all contact fields for all records in tenant A** trong 10 phút có blast radius lớn, dù TTL ngắn. Giới hạn **một record + một field + một case + một action** thường giảm rủi ro hơn. Nếu workflow yêu cầu nhiều record, cần **bulk access policy có owner, mục đích, hạn số lượng, giám sát và người nhận riêng**, không lặp vô hạn quyền một-record để đi vòng kiểm soát.

## 31. Bài tập thực hành: hệ thống đặt lịch có Masked view và Approved reveal

### 31.1. Đề bài

Một nền tảng đặt lịch đa tenant có các trường:

~~~text
appointment_ref, tenant_ref, customer_ref,
appointment_status, service_type, location_code,
contact_email, contact_phone, free_text_note,
payment_reference, assigned_support_case_ref,
asset_version, created_at, completed_at
~~~

Các use case:

1. **Booking Status:** người dùng xem trạng thái lịch của mình.
2. **Notification:** service nhắc qua **email hoặc SMS** theo kênh và điều kiện xử lý được duyệt.
3. **Support:** agent xử lý ticket được phân công; chỉ một số case cần full contact.
4. **Analytics:** báo cáo số lịch theo cơ sở/tuần.
5. **Export:** cơ sở được duyệt nhận lịch phục vụ buổi làm việc.
6. **Document release:** tạo một bản PDF công bố đã redaction thông tin không cần công khai.

Kiến trúc có **PostgreSQL, KMS, Redis, message broker, object storage, audit service và backup**, cùng một bảng approval/grant đang được phát triển. Đội kỹ thuật hiện đề xuất:

~~~text
1. React nhận toàn bộ appointment JSON và dùng CSS che phone.
2. Bất kỳ support agent nào có role SUPPORT có nút Reveal.
3. Khi bấm nút, React gửi approved=true, tenant_ref và key_ref.
4. Backend gọi KMS decrypt trước, rồi kiểm tra ticket ownership.
5. Approval được lưu thành boolean trong appointment row.
6. Human reviewer được xem phone gốc ngay trên email approval.
7. Mọi lần reveal đều cho Copy, Print và Export.
8. Grant có TTL dài và không có giới hạn số lần dùng.
9. Một job queued từ trước vẫn được phép gửi contact dù ticket đổi assignee.
10. Log ghi full phone để chứng minh đã reveal.
11. PDF dùng hình chữ nhật đen che chữ rồi cho phép tải xuống.
12. Khi record đã bị xóa, hệ thống restore backup để đáp ứng grant cũ.
~~~

### 31.2. Yêu cầu bài làm

1. Nêu **ít nhất mười hai** sai lầm về masking, redaction, authorization, KMS, lifecycle và dữ liệu ngoài mục đích.
2. Vẽ **purpose-to-field mapping** cho từng use case, đánh dấu **Required, Conditional, Derived, Not Needed**.
3. Thiết kế **default masked API** cho Booking Status chỉ trả dữ liệu được phép, không load full contact.
4. Viết **reveal request contract** gồm record, field set, purpose, case và action; chỉ định những thuộc tính bắt buộc server tự suy từ identity.
5. Định nghĩa điều kiện **RBAC/ABAC/ReBAC**: tenant, active ticket assignment, label, field, time và purpose.
6. Chọn trường hợp cần **human approval** và trường hợp có thể **JIT policy approval**, giải thích bằng risk assessment.
7. Thiết kế **SoD**: requester không tự duyệt yêu cầu rủi ro cao; approver xem metadata, không cần phone.
8. Xây **state machine** cho request, approval, grant, use, expiry và revoke; nêu điểm atomic claim.
9. Mô tả **step-up authentication** và cách ràng buộc grant với actor/session/record/version.
10. Viết **SQL projection** hạn chế theo tenant và ticket; không dùng SELECT * rồi che ở frontend.
11. Thiết kế **KMS/decrypt gateway** không nhận arbitrary key_ref từ caller, có AAD và field policy.
12. Phân biệt quyền **VIEW_FULL**, **COPY**, **EXPORT** và **CONTACT_THROUGH_GATEWAY**.
13. Tạo **audit event chỉ có metadata** và retention của riêng nó; không chép full phone/address.
14. Nêu cách xử lý khi **Redis/APM, queue, browser state, PDF export và backup** có khả năng chứa dữ liệu gốc.
15. Phân biệt **presentation masking của UI** với **redaction thực sự trên PDF**, có cách kiểm thử hidden text/OCR/metadata.
16. Thiết kế **break-glass** cho case khẩn cấp có approval hoặc hậu kiểm được phê duyệt, không cho bypass hard prohibition.
17. Liên kết **retention/deletion**: nếu appointment hoặc trường đã hết purpose và được xóa, grant cũ phải không làm sống lại dữ liệu.
18. Viết **ít nhất mười hai integration/security tests**, gồm cross-tenant, role-only bypass, self-approval, single-use concurrent tabs, stale assignment, tampered grant, KMS denial, no-store, log leak và PDF hidden text.
19. Định nghĩa metrics theo **eligible/evaluated requests, valid approvals, actual uses, blocked attempts và log/egress leakage coverage**.
20. Giải thích cách giảm số lần reveal bằng **notification adapter, masked contact confirmation và data projection**, không ép mọi agent xin quyền khi không cần full value.

### 31.3. Ma trận gợi ý

| Use case | Dữ liệu tối thiểu | Có cần reveal full? |
| --- | --- | --- |
| **Booking Status** | appointment_ref, status, time. | Không; chỉ object authorization. |
| **Email Reminder** | Email theo điều kiện và appointment cần nhắc. | Service có thể cần plaintext nội bộ, UI không cần reveal. |
| **SMS Reminder** | Phone theo điều kiện và appointment cần nhắc. | Service có thể cần plaintext nội bộ, UI không cần reveal. |
| **Support Ticket** | Case ref, trạng thái, masked contact. | Có thể cần reveal một field khi purpose/approval hợp lệ. |
| **Analytics** | location_code, kỳ và chỉ số. | Không; dùng aggregate/projection. |
| **Approved Export** | Những field/row cần cho recipient cụ thể. | Là **export permission**, không kế thừa grant xem trên màn hình. |
| **Public Redacted PDF** | Phần được duyệt công bố. | Không thể recover nội dung đã redaction từ file phát hành; nguồn gốc có quyền riêng. |

### 31.4. Đầu ra được mong đợi

Người học có thể nộp:

- **Một policy YAML** theo field/purpose/action với deny mặc định.
- **Một sơ đồ luồng reveal** từ identity/PDP → approval → grant → PEP → source/KMS → response/audit.
- **Pseudocode/SQL** kiểm tra quyền theo tenant/ticket và atomic single-use.
- **Ma trận test** gồm deny/allow, race, failure, API/DOM, retention và file redaction.
- **Runbook xử lý sự cố** khi phát hiện nhiều raw phone trong log hoặc một grant bị sử dụng ngoài phạm vi.

Kết quả tốt không chỉ là “nút Reveal có popup Approve”. Người học phải chứng minh **backend không trả raw field khi thiếu quyền**, reviewer không được xem dữ liệu trước approval, và một lần reveal hợp lệ **không lan sang export, logs, queue hoặc quyền sử dụng lâu dài**.

## 32. Anti-pattern và cách sửa

| Anti-pattern | Hệ quả | Hướng khắc phục |
| --- | --- | --- |
| Che raw value bằng CSS nhưng trả full JSON. | Người xem có thể inspect/network và lấy dữ liệu. | Backend trả masked projection theo mặc định. |
| Reveal chỉ dựa trên role SUPPORT. | Có thể xem record ngoài case/tenant. | RBAC + ReBAC + field/purpose/tenant authorization. |
| Approval là boolean trên customer row. | Mở dữ liệu lâu dài, không biết scope/lần dùng. | Request/approval/grant riêng có actor, TTL, version, uses. |
| Client gửi approved=true để được mở. | Approval giả, bypass workflow. | Trust server-side registry và identity. |
| Cho requester tự phê duyệt high-risk request. | Không có SoD, lạm quyền. | Independent reviewer theo policy. |
| Approver thấy raw value trước khi duyệt. | Chính approval workflow đã rò dữ liệu. | Review metadata/masked evidence đủ quyết định. |
| Reviewer có thể duyệt mọi tenant. | Vượt phạm vi trách nhiệm. | Approval authority theo asset/tenant/risk. |
| Mọi reveal đều cần manager dù low-risk. | Tạo tắc nghẽn và hành vi lách quy trình. | Risk-based JIT/step-up/human approval phù hợp. |
| Decrypt trước rồi mới kiểm tra permission. | Plaintext có thể vào memory/log dù bị deny. | Reauthorize trước source read và KMS, trước egress. |
| KMS Decrypt là bằng chứng user được xem. | Confused deputy/decrypt oracle. | Tách key IAM và business reveal grant. |
| Caller tự chọn keyRef/ciphertext. | Có thể giải mã dữ liệu ngoài scope. | Server resolve từ asset/key registry. |
| Dùng AAD như role permission. | AAD chỉ xác thực ciphertext/context. | Authorization độc lập theo actor/record. |
| Grant cho phone được dùng để xem address. | Field scope bị nới ngầm. | Immutable field allowlist + action binding. |
| Grant view tự có export/download. | Plaintext bị sao chép ra ngoài. | Egress approval và recipient policy riêng. |
| Single-use chỉ đếm trên frontend. | Hai tab hoặc API trực tiếp có thể replay. | Atomic claim ở backend. |
| TTL còn hiệu lực nên bỏ qua ticket state. | Quyền cũ được dùng sau reassignment. | Revalidate current relationship và asset version. |
| Step-up chỉ là toggle client. | Caller tự tuyên bố đã xác thực mạnh. | IdP/session evidence từ nguồn tin cậy. |
| Lưu plaintext trong queue rồi retry. | Job chạy sau thu hồi quyền vẫn phát tán. | Queue reference; reauthorize khi sử dụng. |
| “No-store” là ngăn được screenshot. | Hứa quá khả năng browser. | Giảm exposure, watermark khi phù hợp, controls tổ chức. |
| Audit log chép raw phone để chứng minh reveal. | Tạo kho PII thứ hai. | Metadata/reason/field ID, retention riêng. |
| KMS audit thay toàn bộ business audit. | Không thấy actor, ticket hoặc local DEK uses. | Correlate key operations và business events. |
| Log/trace mặc định ghi body reveal response. | Rò raw value qua observability. | Disable capture và test bằng marker giả. |
| PDF vẽ hình chữ nhật đen lên text. | Text/annotation/OCR có thể trích xuất. | Redaction công cụ/phương pháp đúng, verify hidden content. |
| “Unredact” bản đã công bố an toàn. | Nhầm khả năng phục hồi và quản lý source. | Truy cập original source qua workflow riêng khi hợp lệ. |
| Legal hold tự tạo quyền xem. | Dữ liệu giữ cho case bị dùng ngoài mục đích. | Hold và access permission là hai cơ chế khác nhau. |
| Grant cũ làm restore dữ liệu đã xóa. | Resurrection sau retention. | Lifecycle check và restore reconciliation. |
| Break-glass cấp quyền vĩnh viễn. | Backdoor và mất kiểm soát. | Incident scope/expiry/review độc lập. |
| Dùng global limit thấp thay ngữ cảnh. | Cản workflow hợp lệ, khuyến khích workaround. | Risk-based thresholds + aggregate anomaly detection. |
| Không rà khi thêm field hoặc endpoint mới. | New data tự lộ qua serializer/role cũ. | Default deny, schema contract tests và policy review. |

## 33. Checklist phê duyệt tính năng Reveal

1. **Dữ liệu đã được phân loại đúng chưa?** Có xử lý unknown/unlabeled theo bảo vệ tạm?
2. **Đang nói đến masking hay redaction?** Nếu redaction thật, có nguồn gốc riêng còn hợp lệ không?
3. **Có thể tránh reveal bằng data minimization không?** Dùng masked, flag, token, mã vùng hoặc backend action?
4. **Purpose cụ thể chưa?** Không cho reason mơ hồ thay bằng chứng nhu cầu.
5. **Scope asset/tenant/record/field có rõ chưa?** Không wildcard, không tự mở toàn bộ bảng.
6. **Action có tách View, Copy, Export, Share không?** Không cho egress tự kế thừa.
7. **Requester được xác thực chưa?** Không tin actor/tenant/role tự gửi từ body.
8. **Có row/field authorization hiện hành không?** Kiểm tra ticket/assignment/owner và purpose.
9. **Approval policy theo mức rủi ro chưa?** Tự động JIT hay human approval có căn cứ?
10. **Reviewer có đúng thẩm quyền không?** Không cho requester tự duyệt high-risk case.
11. **Approver chỉ xem metadata cần chưa?** Không lộ raw value trong email/phê duyệt.
12. **Step-up có do IdP xác nhận không?** Không dựa vào client toggle.
13. **Grant gắn actor/session/version/purpose/field/action chưa?** Có TTL và max uses?
14. **Single-use có atomic claim không?** Không bị dùng đồng thời qua hai tab.
15. **Có revalidate trước khi dùng không?** Assignment, label, lifecycle và recipient có thể đổi.
16. **Có deny mặc định khi thiếu policy/approval không?** Không fail-open vì timeout.
17. **Backend có kiểm tra trước decrypt không?** Không gửi raw data trước quyết định.
18. **KMS/DEK scope có hẹp không?** KMS grant không thay quyền nghiệp vụ.
19. **KeyRef/encryption context từ nguồn tin cậy chưa?** Không arbitrary decrypt oracle.
20. **SQL/DTO có chỉ lấy field cần không?** Không SELECT * rồi che ở React.
21. **Endpoint reveal có no-store không?** Proxy/APM/browser cache được kiểm thử?
22. **Frontend không chứa raw value trước reveal chứ?** Không CSS mask hoặc hidden input chứa plaintext.
23. **Plaintext không nằm trong URL/localStorage/analytics chứ?** Có kiểm tra network/log/debug?
24. **Copy/print/screenshot có giới hạn phù hợp không?** Không hứa ngăn tuyệt đối thiết bị bên ngoài.
25. **Approval/use audit đủ nhưng tối thiểu không?** Có requester, reviewer, scope, policy, outcome, correlation?
26. **Audit và grant có retention riêng chưa?** Không lưu metadata hoặc quyền vô hạn.
27. **Bulk reveal có workflow riêng chưa?** Có giới hạn lượng record/field và recipient?
28. **Async queue/retry có kiểm tra quyền hiện hành không?** Không gửi từ stale approval.
29. **Break-glass có owner/expiry/hậu kiểm chưa?** Không vượt hard prohibition.
30. **Legal hold không bị nhầm là access grant chứ?** Purpose đang còn áp dụng?
31. **Deletion/restore đã được xét chưa?** Grant cũ không làm dữ liệu sống lại.
32. **Tài liệu PDF/ảnh redaction được kiểm thử đúng chưa?** Text/OCR/metadata/attachment không còn nội dung cấm?
33. **Có test deny và side effects không?** KMS không bị gọi khi policy deny, không có plaintext trong logs/events.
34. **Có review khi thêm schema, tenant, người nhận, kênh hoặc mức nhạy cảm không?** Không tự mở rộng policy.
35. **Kết luận an toàn có đúng giới hạn kỹ thuật không?** “Không trả response mới” khác “đã thu hồi mọi bản sao từng hiển thị”.

## 34. Tổng kết

**Reveal có phê duyệt** là cơ chế **giảm quyền đọc giá trị đầy đủ xuống đúng trường hợp cần thiết**, thay vì mở toàn bộ dữ liệu đã được che cho một vai trò rộng. Nó đòi hỏi **default masking ở backend, authorization theo actor/tenant/record/field/purpose, approval theo mức rủi ro, step-up nếu cần, scoped JIT/single-use grant và revalidation khi dùng**. Với dữ liệu được mã hóa, quyền KMS/DEK chỉ là khả năng mật mã; **phê duyệt nghiệp vụ và quyền giải mã phải cùng hợp lệ**, không thay thế lẫn nhau.

Một bản **redaction đã loại bỏ nội dung** không nên được “unredact” từ bản công bố; trường hợp cần bản gốc phải được xét như một **tài sản riêng với quyền và retention riêng**. Ngược lại, presentation masking có thể được reveal có kiểm soát, nhưng thời gian hiển thị ngắn **không chứng minh các bản copy/screenshot/log đã biến mất**.

Trong toàn bộ vòng đời dữ liệu, thiết kế tốt không chỉ ghi **“Approved”**: nó có **PEP thực thi, scope bất biến, audit tối thiểu, kiểm soát egress, bảo vệ bản sao, quyền khẩn cấp có hạn, retention/deletion và bộ kiểm thử chống vượt quyền**. Thành công là **chỉ đúng người, tại đúng thời điểm, với đúng mục đích và đúng giá trị tối thiểu mới được xem hoặc sử dụng dữ liệu đã che**, và hệ thống **không tiếp tục cấp quyền khi điều kiện đó không còn**.
