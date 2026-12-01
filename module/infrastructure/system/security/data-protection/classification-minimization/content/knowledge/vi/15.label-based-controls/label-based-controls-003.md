# DLP policy theo label: từ nhãn phân loại đến kiểm soát thất thoát dữ liệu

## 1. DLP policy theo label giải quyết vấn đề gì?

**Data Loss Prevention (DLP)** là tập hợp chính sách, quy trình và cơ chế kỹ thuật nhằm **phát hiện, giám sát, hạn chế hoặc ngăn việc dữ liệu đi tới người, ứng dụng, thiết bị và điểm nhận không được phép**. Khi thiết kế **DLP policy theo label**, hệ thống sử dụng **nhãn phân loại đã được quản trị** của tài sản như một tín hiệu quan trọng để quyết định hành động nào được phép, cần cảnh báo hay phải chặn.

Ví dụ: một nhân viên cần chia sẻ hướng dẫn làm việc thông thường cho đồng nghiệp. File được phân loại **Internal**, người nhận có quyền trong công ty và mục đích trao đổi phù hợp, nên có thể được cho phép theo chính sách. Cũng nhân viên đó thử đính kèm bảng **Confidential** chứa tên, số điện thoại, địa chỉ khách hàng vào email cá nhân. Một chính sách DLP thích hợp có thể **chặn kênh gửi này**, thông báo lý do và cung cấp đường yêu cầu chia sẻ được phê duyệt. Việc chặn không chỉ dựa trên chữ “Confidential” xuất hiện trong nội dung file mà dựa trên **nhãn có hiệu lực, người gửi, bên nhận, hành động, mục đích và các điều kiện liên quan**.

Trong chương **Kiểm soát theo label**, bài này cụ thể hóa mối liên hệ giữa nhãn và hành động bảo vệ. Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, DLP là một control bổ trợ cho **kiểm kê, phân loại, giới hạn thu thập và chia sẻ, masking, minimization, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử**. Nó không thay thế các biện pháp đó.

> **Thông điệp chính:** Nhãn cho biết một tài sản cần được bảo vệ như thế nào; DLP policy quyết định **được làm gì với tài sản đó, ở kênh nào, trong điều kiện gì và khi vi phạm thì xử lý ra sao**. Nhãn không tự động ngăn rò rỉ nếu hệ thống lưu trữ, ứng dụng hoặc kênh chia sẻ không thực thi policy.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt phân loại dữ liệu, nhãn, DLP detection, authorization và kiểm soát theo mục đích.
2. Viết quy tắc DLP dựa trên **label + actor + action + destination + purpose + data scope + context**.
3. Thiết kế quyết định **allow, warn, require justification, encrypt/protect, quarantine, block hoặc escalate** theo mức rủi ro.
4. Xử lý dữ liệu thiếu nhãn, nhãn cũ, nhãn xung đột, file đính kèm và tài sản dẫn xuất.
5. Liên kết các điểm thực thi ở email, cộng tác cloud, endpoint, trình duyệt, API và tác vụ export.
6. Xây audit, exception, phép kiểm thử và quy trình vận hành mà không ghi thêm dữ liệu nhạy cảm không cần thiết.

## 2. Những khái niệm cần tách bạch

| Khái niệm | Câu hỏi trả lời | Vai trò trong DLP |
| --- | --- | --- |
| **Data classification** | Tài sản có mức nhạy cảm và tác động thế nào? | Cung cấp cơ sở chọn lớp bảo vệ. |
| **Classification label** | Tài sản/phiên bản được gắn nhãn gì theo chính sách? | Metadata hoặc tín hiệu áp vào quy tắc DLP. |
| **DLP detection** | Dữ liệu đang được gửi/copy có chứa thông tin hoặc mẫu cần kiểm soát không? | Bổ trợ phát hiện khi nhãn thiếu, sai hoặc nội dung thay đổi. |
| **DLP enforcement** | Với thao tác cụ thể, nên cho phép, cảnh báo, hạn chế hay chặn? | Thực thi quyết định trên một kênh thực tế. |
| **Authorization** | Danh tính này được phép đọc/sửa/xuất/chia sẻ đối tượng không? | Điều kiện độc lập; DLP không cấp quyền vượt authorization. |
| **Processing purpose** | Dữ liệu được dùng cho hoạt động nào và có thật sự cần không? | Giới hạn mục đích và phạm vi dữ liệu được gửi. |
| **Legal basis / processing condition** | Hoạt động xử lý được cho phép trên cơ sở nào trong bối cảnh áp dụng? | Phải được đánh giá riêng; nhãn hoặc DLP allow không tự tạo căn cứ. |
| **Data minimization** | Có thể bỏ trường, giảm bản ghi, giảm độ chi tiết, người nhận, bản sao hoặc thời gian giữ không? | Giảm lượng dữ liệu có thể bị lộ, kể cả khi thao tác được cho phép. |

Một nhân viên được **authorization** để đọc hồ sơ hỗ trợ không đương nhiên được gửi hồ sơ đó sang địa chỉ email cá nhân. Ngược lại, một file thuộc nhãn Public đã được phê duyệt công bố không có nghĩa mọi người được phép **chỉnh sửa bản gốc**, vì quyền sửa liên quan tới tính toàn vẹn.

Phân loại mức độ như **Public, Internal, Confidential, Restricted** trong bài là **thang ví dụ**. Tổ chức có thể dùng tên hoặc thứ tự khác. Không có một phép ánh xạ chung mang tính pháp lý từ mọi nhãn sang mọi hành động DLP.

## 3. Mô hình quyết định: label phải đi cùng ngữ cảnh

Quyết định DLP nên được mô tả như một hàm có nhiều yếu tố:

~~~text
Decision = evaluate(
    classification_and_version,
    actor_and_authorization,
    requested_action,
    destination_and_recipient,
    declared_purpose,
    fields_rows_and_volume,
    channel_and_environment,
    approvals_and_time,
    additional_detection_signals,
    policy_version
)
~~~

Đây là **mô hình tư duy**, không phải công thức tính điểm hoặc API của một sản phẩm. Hai file cùng nhãn Confidential có thể có kết quả khác nhau nếu một file được gửi theo luồng nghiệp vụ đã phê duyệt cho đối tác cần thiết, còn file kia được tải lên tài khoản lưu trữ cá nhân.

### Các chiều cần kiểm tra

| Chiều | Ví dụ câu hỏi | Sai lầm nếu bỏ qua |
| --- | --- | --- |
| **Label và trạng thái** | Nhãn đã duyệt? Thuộc đúng phiên bản? Có đang review không? | Tin nhãn thấp do client tự gửi hoặc đã lỗi thời. |
| **Actor** | Ai thao tác? Vai trò, tenant, tình trạng tài khoản, nhóm quyền? | Tưởng mọi thành viên công ty có quyền xuất mọi dữ liệu Internal. |
| **Action** | Đọc, chia sẻ link, đính kèm, copy clipboard, in, tải xuống, export API? | Chỉ chặn nút Share nhưng bỏ lọt kênh khác. |
| **Destination/recipient** | Địa chỉ công ty, domain đối tác được duyệt, dịch vụ cloud, thiết bị ngoài hay email cá nhân? | Cho phép gửi nhầm chỉ vì người gửi là nhân viên. |
| **Purpose** | Giao hàng, hỗ trợ khách, phân tích hay mục đích khác? | Dùng dữ liệu đúng nhãn nhưng vượt mục đích. |
| **Data scope** | Trường, bản ghi, kích thước, số người, độ chi tiết nào? | Đối tác cần một số đơn nhưng nhận toàn bộ cơ sở dữ liệu. |
| **Environment** | Kết nối nội bộ, thiết bị quản lý, môi trường test hoặc SaaS không được duyệt? | Chia sẻ sang môi trường bảo vệ yếu hơn. |
| **Approval/exception** | Phê duyệt nào? Ai duyệt, còn hiệu lực, có đúng người nhận và phạm vi? | Một ngoại lệ cũ trở thành quyền vượt policy vô thời hạn. |

**Tầng quyết định tin cậy** phải dùng metadata và quyền từ nguồn được quản lý. Không nên chỉ dựa trên label, purpose hoặc approval do trình duyệt gửi trong request mà không xác minh.

## 4. Xác định hành động và kênh có thể thất thoát dữ liệu

Không tồn tại một công cụ DLP có thể mặc định quan sát và chặn mọi đường rò rỉ. Phạm vi thực thi phụ thuộc nền tảng, hệ điều hành, phương thức tích hợp, loại file và thiết kế kiến trúc.

| Kênh / điểm xử lý | Hành động cần xem | Giới hạn kỹ thuật quan trọng |
| --- | --- | --- |
| **Email** | Gửi file đính kèm, nội dung email, chuyển tiếp tới domain ngoài. | Phân tích attachment, file nén/mã hóa và người nhận thực tế có thể bị giới hạn; nội dung đã gửi khó thu hồi. |
| **Nền tảng cộng tác/cloud storage** | Tạo link public, cấp khách mời, chuyển owner, đồng bộ thư mục. | Nhãn phải đồng bộ với quyền/link tại hệ thống lưu; chia sẻ cũ có thể còn tồn tại. |
| **Endpoint** | Copy clipboard, in, copy USB, đồng bộ cá nhân, upload từ trình duyệt. | Khả năng quan sát phụ thuộc agent, ứng dụng, thiết bị và chế độ offline. |
| **Web/SaaS** | Upload file vào công cụ web hoặc tài khoản bên ngoài. | HTTPS mã hóa; không mặc định một proxy có thể đọc nội dung nếu không có điểm tích hợp phù hợp. |
| **API/service-to-service** | Export dữ liệu, gọi webhook, chuyển dữ liệu cho đối tác. | Cần policy ở backend và adapter; DLP email/endpoint không thấy mọi API nội bộ. |
| **Data pipeline / analytics** | Xuất CSV, đồng bộ bảng, join, tạo báo cáo. | Tài sản dẫn xuất cần đánh giá nhãn và phạm vi riêng. |
| **Log, tracing, queue** | Ghi payload, retry, dead-letter hoặc xuất dữ liệu chẩn đoán. | Dữ liệu có thể nhân bản ngoài đường chia sẻ chính mà DLP UI không kiểm tra. |
| **Backup và môi trường test** | Sao chép dữ liệu sản xuất, khôi phục bản cũ. | Không phải mọi tác vụ nội bộ được DLP realtime bao phủ; cần policy riêng. |

Chính sách phải thể hiện rõ **enforcement point** có khả năng quyết định hay chỉ có thể giám sát. Không ghi “block USB” trong tài liệu nếu thiết bị thực tế không có agent hoặc control đủ để chặn.

## 5. Chọn phản ứng DLP phù hợp

DLP không chỉ có hai trạng thái allow và block. Một chính sách trưởng thành cần xác định **mức độ rủi ro, tác vụ nghiệp vụ hợp lệ và phương án xử lý khi phát hiện**.

| Phản ứng | Ý nghĩa | Khi có thể phù hợp |
| --- | --- | --- |
| **Allow** | Cho hành động tiếp tục sau khi đủ điều kiện. | Dữ liệu đúng mục đích, quyền, người nhận và phạm vi. |
| **Audit/monitor** | Cho tiếp tục và ghi dấu tối thiểu để đánh giá. | Giai đoạn quan sát trước triển khai hoặc luồng đã được duyệt cần giám sát. |
| **Warn/educate** | Cảnh báo và hướng dẫn người thao tác. | Hành vi có rủi ro nhưng policy vẫn cho phép tiếp tục theo điều kiện. |
| **Require justification** | Yêu cầu lý do được kiểm soát hoặc liên kết yêu cầu phê duyệt. | Hành động cần giải trình; **không** được xem như quyền vượt lệnh chặn cứng. |
| **Protect/transform** | Mã hóa theo chính sách, giới hạn người nhận, masking hoặc tạo bản xuất tối thiểu. | Có thể thực hiện mục đích với dữ liệu ít hơn hoặc kênh bảo vệ hơn. |
| **Quarantine/hold** | Tạm giữ thao tác/tài sản để review trước khi chuyển tiếp. | Nhãn thiếu, scan lỗi, xung đột hoặc bên nhận chưa được xác nhận. |
| **Block/deny** | Không cho thao tác hoàn tất qua điểm thực thi đó. | Gửi secret ra ngoài, dữ liệu nhạy cảm tới đích không được phép hoặc hoạt động trái chính sách. |
| **Escalate** | Chuyển security/privacy/owner điều tra và xử lý. | Nghi lộ secret, hành vi hàng loạt bất thường hoặc yêu cầu đặc biệt. |

Một quyết định có thể kết hợp nhiều phản ứng, chẳng hạn **block + audit + hướng dẫn dùng kênh được duyệt**. Nhưng “warn + allow” là một lựa chọn có chủ đích; không được dùng chung cho dữ liệu đặc biệt nhạy cảm nếu policy yêu cầu chặn.

### Tại sao không chặn tất cả?

Chặn mọi dữ liệu Internal hoặc Confidential ra khỏi công ty có thể phá vỡ hoạt động giao vận, hỗ trợ và các luồng chia sẻ hợp pháp theo điều kiện. Thay vì chỉ dựa trên tên nhãn, hãy xác định **đối tác được duyệt, mục đích, trường dữ liệu tối thiểu, kênh, quyền và retention**. Những trường hợp chưa được phép có thể bị chặn hoặc chuyển phê duyệt.

### Tại sao không chỉ cảnh báo?

Nếu người dùng có thể nhấn “Continue anyway” cho mọi thao tác, policy dễ trở thành thông báo hình thức. Cần tách **cảnh báo có thể tiếp tục** với **quy tắc không được phép vượt**, đồng thời kiểm thử việc chặn thật ở hệ thống đích.

## 6. Ma trận chính sách mẫu theo nhãn

Ma trận sau sử dụng bốn nhãn **minh họa** và giả định đã có danh sách người nhận/kênh được duyệt. Đây là điểm khởi đầu để thảo luận, **không phải quy định áp dụng sẵn cho mọi tổ chức**.

| Label | Sử dụng nội bộ đúng quyền | Chia sẻ đối tác được duyệt | Email cá nhân / cloud không được duyệt | Công bố rộng rãi |
| --- | --- | --- | --- | --- |
| **Public** | Allow theo quyền và toàn vẹn. | Allow nếu nội dung/phiên bản đúng phạm vi công bố. | Vẫn xét chính sách thiết bị, sở hữu và mục đích; không mặc định cho mọi thao tác. | Chỉ bản được phê duyệt phát hành, không phải mọi file gắn chữ Public. |
| **Internal** | Allow cho người/nhóm cần nhiệm vụ. | Hold hoặc cho phép có phê duyệt phù hợp và phạm vi giới hạn. | Thường block hoặc yêu cầu kênh thay thế đã duyệt. | Deny nếu chưa có quyết định hạ nhãn/công bố hợp lệ. |
| **Confidential** | Allow theo nhu cầu cụ thể, có thể có biện pháp bổ sung. | Chỉ cho phép sau kiểm tra mục đích, quyền, người nhận, trường/bản ghi và điều kiện bảo vệ. | Block và ghi dấu tối thiểu. | Block trừ khi có phiên bản đầu ra khác được phân loại/công bố hợp lệ. |
| **Restricted** | Quyền đặc biệt hẹp theo chính sách và use case. | Mặc định hạn chế nghiêm ngặt; chỉ quy trình riêng được phê duyệt có thể cho phép nếu được phép. | Block, có thể escalate. | Block đối với nội dung hiện tại. |

Nếu tài sản **thiếu nhãn, chỉ có nhãn mặc định chưa duyệt hoặc nhãn không khớp phiên bản**, quy tắc không nên tự coi là Public. Với hành động nhạy cảm như gửi bên ngoài, thường cần **giữ ở vùng bảo vệ tạm hoặc từ chối cho đến khi giải quyết**, theo chính sách đã duyệt.

Ma trận không có nghĩa mọi hoạt động đọc Public đều được cho phép nếu actor không có quyền sửa, hoặc mọi dữ liệu Restricted đều không bao giờ được dùng. Tổ chức phải xác định các use case cụ thể và điều kiện kiểm soát tương xứng.

## 7. Quy tắc ưu tiên và giải quyết xung đột

Trong thực tế, một hành động có thể khớp nhiều quy tắc:

- Rule tổng quát cho phép chia sẻ tài liệu Internal trong một nhóm dự án.
- Rule đặc thù chặn gửi file chứa dữ liệu cá nhân của khách hàng ra email cá nhân.
- Rule ngoại lệ cho một đối tác giao vận với **phạm vi dữ liệu tối thiểu**.
- Rule phát hiện nghi secret trong file vốn đang gắn nhãn Internal.

Nếu engine chỉ chọn “rule đầu tiên khớp” một cách tùy tiện, kết quả có thể không nhất quán và khó giải trình. Cần **thứ tự ưu tiên được định nghĩa**:

1. **Các điều kiện bắt buộc về quyền/căn cứ/mục đích** phải được xác minh độc lập. Không có quyền hoặc không được phép xử lý thì không cho phép chỉ vì rule DLP nói allow.
2. **Các quy tắc deny không được override** theo chính sách áp dụng trước quy tắc thuận tiện hoặc ngoại lệ thông thường.
3. **Nhãn thiếu, cũ hoặc xung đột** không được tự động hạ mức bảo vệ ở hành động rủi ro cao.
4. **Ngoại lệ có thẩm quyền và giới hạn rõ** chỉ được áp trong phạm vi rule cho phép ngoại lệ.
5. **Quy tắc mục đích, người nhận và minimization** tiếp tục được kiểm tra dù nhãn hợp lệ.
6. **Kết quả cuối và lý do** được ghi với policy version/rule ID, tránh việc nhiều engine trả quyết định đối lập mà không ai biết.

Không có một thứ tự “deny overrides tất cả” phù hợp mọi sản phẩm; có nơi một quy tắc bảo vệ đặc biệt cho phép biến đổi dữ liệu hoặc quy trình cấp phép riêng. Vấn đề là phải **đặc tả thứ tự và điều kiện override** rõ ràng, sau đó kiểm thử bằng ca xung đột.

### Nhãn nhiều lớp

Một tài sản có thể có cả **label mức độ**, **tag dữ liệu cá nhân**, **tag bí mật kỹ thuật**, **mục đích sử dụng** và **tenant**. DLP nên xét những chiều này theo policy, không nhét mọi ý nghĩa vào một chuỗi label duy nhất. Ví dụ, hai file cùng Confidential có thể cần control khác nhau nếu một file chứa secret còn hiệu lực và file kia là hợp đồng đối tác.

## 8. Kiến trúc tham chiếu: label đến điểm chặn

~~~mermaid
flowchart TD
    A["Nguồn: DB, file, email, SaaS"] --> B["Inventory + label có phiên bản"]
    B --> C["Policy decision: actor, action, purpose, destination"]
    D["Detector/DLP content signals"] --> C
    E["Authorization + approvals"] --> C
    C --> F{"Quyết định"}
    F -- "Allow / protect" --> G["Enforcement point: API, email, cloud, endpoint"]
    F -- "Warn / justify" --> H["Giải thích điều kiện cho người dùng"]
    H --> C
    F -- "Block / hold" --> I["Ngăn chuyển tiếp + review queue"]
    G --> J["Kênh đã được kiểm soát"]
    G -. "Event tối thiểu" .-> K[("Audit / monitoring")]
    I -. "Event tối thiểu" .-> K
    J --> L["Theo dõi bản sao, bên nhận, retention"]
    L --> M["Rà soát thay đổi nội dung/label/policy"]
    M --> B
~~~

Các thành phần khái niệm:

**Label registry / asset inventory:** lưu nhãn, trạng thái duyệt, owner và phiên bản tài sản. Nếu dữ liệu nhạy cảm theo cột hoặc file đính kèm, cần biết phạm vi nhãn thay vì một chuỗi áp cho toàn bộ.

**Policy decision point (PDP):** kết hợp label đáng tin, quyền, hành động, mục đích, bên nhận, dấu hiệu nội dung và ngoại lệ để trả quyết định.

**Policy enforcement point (PEP):** chặn hoặc điều chỉnh thao tác tại vị trí có quyền kiểm soát thật: gateway API, mail flow, nền tảng cộng tác, endpoint agent, export service hoặc adapter đối tác.

**Review/audit:** giải quyết trường hợp chưa chắc chắn, bảo vệ lịch sử quyết định, đo chất lượng và phát hiện kiểm soát không đồng bộ.

**Data map:** mô tả dữ liệu đi qua đâu và những nơi có bản sao; đặc biệt quan trọng khi nhãn của bản chính thay đổi nhưng bản xuất, cache hoặc tài liệu đã tải xuống chưa thể cập nhật.

### Ranh giới cần ghi rõ

PDP quyết định **nên làm gì**, nhưng chỉ PEP có khả năng mới thực sự ngăn hành động. Nếu endpoint ở chế độ offline hoặc một SaaS không hỗ trợ API policy, tổ chức không thể khẳng định mọi thao tác đều bị chặn tức thời. Phải mô tả các giới hạn và có biện pháp bù trừ.

## 9. Mô tả DLP policy dưới dạng cấu hình minh họa

Một bản mô tả policy nên thể hiện **phạm vi, điều kiện khớp, phản ứng, thứ tự ưu tiên, ngoại lệ, chủ sở hữu và kiểm toán**. Dưới đây là YAML dùng để giải thích thiết kế; nó **không phải cú pháp có thể áp dụng nguyên dạng cho một sản phẩm DLP cụ thể**.

~~~yaml
policy_id: dlp_label_based_external_sharing
policy_version: 3
owner: information_security_and_data_governance
mode: enforce
asset_scope:
  - managed_documents
  - approved_api_exports
  - managed_email_attachments
classification:
  accepted_labels:
    - public
    - internal
    - confidential
    - restricted
  require_current_approved_label_for_external_share: true
  missing_or_stale_label_action: hold_for_review
context:
  verify_actor_authorization: true
  verify_processing_purpose: true
  verify_destination_and_recipient: true
  verify_minimum_field_and_row_scope: true
  trust_client_supplied_approval: false
rule_order:
  - legal_or_mandatory_prohibition
  - active_secret_or_hard_denial
  - missing_label_or_unresolved_review
  - unauthorized_actor_or_destination
  - purpose_and_minimization
  - approved_narrow_exception
  - general_label_action
rules:
  - id: possible_active_secret
    condition:
      signal: suspected_high_impact_secret
      destination_group: any_unapproved
    decision: block_and_escalate
    override_allowed: false
  - id: confidential_to_personal_destination
    condition:
      label_at_least: confidential
      destination_group: personal_or_unapproved_cloud
    decision: block
    reason_code: destination_not_permitted
  - id: confidential_to_approved_partner
    condition:
      label: confidential
      destination_group: approved_business_partner
      purpose_ref: approved_business_purpose
      scope_ref: approved_minimum_dataset
      approval_ref: valid_time_bound_approval
    decision: allow_with_controls
    controls:
      - approved_secure_channel
      - restricted_recipient_list
      - traceable_export_reference
  - id: internal_unapproved_external_share
    condition:
      label: internal
      destination_group: unapproved_external
    decision: hold_for_owner_review
exceptions:
  require_authorized_approval: true
  scope_by_asset_version_purpose_recipient: true
  require_expiration: true
  exclude_hard_denial_rules: true
evidence:
  allowed_fields:
    - event_id
    - asset_ref
    - asset_version
    - label
    - actor_ref
    - action
    - destination_category
    - purpose_ref
    - rule_id
    - decision
    - reason_code
  exclude:
    - raw_secret
    - full_file_contents
    - full_request_or_response_body
retention_policy_ref: approved_dlp_audit_schedule
review_triggers:
  - new_label_taxonomy
  - new_destination
  - new_data_category
  - new_export_channel
  - policy_or_detector_change
~~~

Các giá trị “label_at_least” giả định **thứ tự nhãn đã được định nghĩa rõ trong engine**. Không dựa vào so sánh chữ cái của nhãn. Mỗi điều kiện phải kiểm chứng được từ nguồn tin cậy; tên “approved_business_partner” không có giá trị nếu danh sách đối tác chưa có owner, phiên bản và cơ chế cập nhật.

## 10. Thuật toán quyết định và xử lý lỗi

Pseudocode sau minh họa cách hệ thống dùng nhãn và ngữ cảnh để quyết định **yêu cầu xuất/chia sẻ dữ liệu**. Đây không phải thư viện chạy được ngay.

~~~text
function evaluateDlp(request, actor, now):
    asset = assetRegistry.getCurrent(request.assetRef)
    if asset is missing:
        return DENY("unknown_asset")

    if not accessPolicy.allows(actor, request.action, asset):
        return DENY("actor_not_authorized")

    labelState = classificationRegistry.getForVersion(
        asset.ref, asset.currentVersion
    )
    if labelState is missing or not labelState.isApprovedAndCurrent:
        return HOLD("missing_or_stale_classification")

    purpose = purposeRegistry.getApproved(request.purposeRef)
    if purpose is missing or not purpose.permits(request.action, asset):
        return DENY("purpose_not_permitted")

    recipient = destinationRegistry.resolve(request.destinationRef)
    if recipient is unknown:
        return HOLD("destination_not_verified")

    if not dataMinimizationPolicy.permits(
        asset, request.fieldScope, request.rowScope, purpose, recipient
    ):
        return DENY("excessive_data_scope")

    signals = detectionService.getApplicableSignals(
        asset.ref, asset.currentVersion
    )
    if signals.indicateNonOverridableProhibition(request, recipient):
        return BLOCK_AND_ESCALATE("hard_policy_violation")

    rule = ruleRegistry.evaluateByDocumentedPrecedence(
        labelState, actor, request, recipient, purpose, signals, now
    )

    if rule.requiresException:
        exception = approvalRegistry.getApplicable(
            actor, asset, request.action, purpose, recipient, now
        )
        if exception is missing or not exception.isWithinScope:
            return HOLD("approved_exception_required")

    return rule.decisionWithControls
~~~

Trong thực thi:

- **Không để fail-open mặc định** cho những hành động phải kiểm tra nhãn/điểm nhận. Nếu registry lỗi, cần chính sách dự phòng dựa trên mức rủi ro: có thể hold/deny hành động nhạy cảm, dùng snapshot tin cậy còn hiệu lực trong trường hợp được thiết kế rõ, hoặc chuyển quy trình thủ công được phép.
- **Không tin vào body request của client** để quyết định nhãn cuối cùng, đối tác đã được duyệt hoặc ngoại lệ hợp lệ.
- **Không dùng kiểm tra ở một thời điểm cho mọi job dài**. Khi xuất dữ liệu bất đồng bộ, nội dung hoặc nhãn có thể thay đổi sau lúc yêu cầu; phải xác định phiên bản/snapshot và kiểm tra điều kiện tại thời điểm thích hợp.
- **Audit cả quyết định bị chặn** theo phạm vi cần thiết, nhưng không ghi nguyên payload hoặc secret để “chứng minh” quy tắc đã khớp.
- **Việc chặn phải có tác dụng trên điểm chuyển thật**, không chỉ phản hồi lỗi từ một màn hình trong khi email, webhook hoặc tệp xuất đã được chuyển đi.

## 11. Bốn tình huống DLP theo label

### 11.1. Email có đính kèm dữ liệu khách hàng

**Bối cảnh:** nhân viên hỗ trợ đính kèm file chứa tên, điện thoại và địa chỉ khách vào email tới hộp thư cá nhân. File mang nhãn Confidential.

**Kiểm tra:** nhãn hiện hành, người gửi, domain nhận, file đính kèm, mục đích, số bản ghi và chính sách chia sẻ.

**Quyết định minh họa:** **block** do điểm nhận không được duyệt; ghi reason_code và hướng dẫn dùng quy trình chia sẻ an toàn. Nếu khách hàng/đối tác hợp lệ cần một phần dữ liệu, tạo **bản xuất tối thiểu đúng mục đích**, xét phê duyệt, rồi gửi qua kênh được kiểm soát.

**Lưu ý:** không phải mọi email gửi ngoài tổ chức đều sai; trường hợp này sai vì kênh và người nhận không phù hợp. DLP cũng cần xử lý attachment, không chỉ nội dung email. Email đã gửi thành công trước khi policy được áp không thể giả định thu hồi được.

### 11.2. Tạo liên kết công khai cho tài liệu Internal

**Bối cảnh:** một file hướng dẫn quy trình thông thường được gắn Internal; người tạo bật “anyone with link”.

**Quyết định minh họa:** giữ quyền nội bộ, từ chối tạo link công khai hoặc yêu cầu quy trình đánh giá và phê duyệt xuất bản. Nếu owner tạo **phiên bản đã loại nội dung không được công bố**, nhãn và policy cho bản mới cần được xét riêng.

**Điểm kiểm tra:** không chỉ ẩn tùy chọn trong UI. API tạo link, tích hợp SaaS, tài khoản khách mời và link cũ phải nằm trong phạm vi kiểm soát/đối soát. Thay nhãn file không tự hủy mọi URL đã phát hành.

### 11.3. Đồng bộ file Restricted ra thiết bị cá nhân

**Bối cảnh:** một file chứa thông tin đặc biệt nhạy cảm được tải/copy sang thiết bị không được quản lý.

**Quyết định minh họa:** chặn ở endpoint hoặc storage có khả năng thực thi, tùy chính sách. Nếu agent không hiện diện hoặc thiết bị offline, cần ghi rõ **độ bao phủ và biện pháp bù trừ**, không tuyên bố DLP ngăn tuyệt đối. Tổ chức có thể lựa chọn quyền chỉ xem trực tuyến, giới hạn download và cơ chế bảo vệ file phù hợp.

**Điểm khó:** chụp ảnh màn hình, ghi chép bằng tay hoặc sao chép qua kênh không quan sát được có thể vượt khả năng một số giải pháp DLP. Cần phối hợp quy trình, đào tạo, phân quyền và giám sát phù hợp thay vì hứa chặn mọi hình thức rò rỉ.

### 11.4. API xuất dữ liệu cho đối tác giao vận

**Bối cảnh:** một dịch vụ cần gửi địa chỉ giao hàng của **các đơn được phân công** cho đối tác giao vận đã được duyệt. Nguồn dữ liệu ở mức Confidential.

**Quyết định minh họa:** có thể **allow with controls** nếu actor/service có quyền, đối tác và mục đích được duyệt, trường/bản ghi đủ tối thiểu, kênh và retention đáp ứng chính sách.

**Không nên:** chặn mọi dữ liệu Confidential vì nhãn, hoặc cho phép gửi toàn bộ khách hàng chỉ vì đối tác nằm trong allowlist. Label là một điều kiện, nhưng **minimization theo trường/bản ghi** và **authorization theo đơn** vẫn bắt buộc.

### Mẫu payload tối thiểu minh họa

~~~json
{
  "shipment_ref": "ship-0831",
  "recipient_name": "Nguoi Nhan Mau",
  "delivery_address": "Dia chi gia lap, Tinh A",
  "delivery_phone": "0000000000",
  "delivery_window": "2026-12-02"
}
~~~

Đây là **dữ liệu giả**. Các trường được liệt kê chỉ phù hợp nếu thực sự cần cho nghiệp vụ và đối tác theo bối cảnh; không có nghĩa hệ thống giao vận nào cũng phải thu thập số điện thoại hoặc tên đầy đủ. Không đính kèm lịch sử mua hàng hoặc ghi chú riêng tư khi không có nhu cầu đã được thẩm định.

## 12. Nhãn thiếu, nhãn sai và sự kiện thay đổi nội dung

### 12.1. Thiếu nhãn không đồng nghĩa Public

Một file được upload vào hệ thống mà chưa phân loại có thể chứa bất kỳ dữ liệu nào. Nếu policy yêu cầu nhãn trước khi gửi ngoài, hành động chia sẻ nên bị **hold hoặc deny theo quy tắc áp dụng**, đồng thời tạo nhiệm vụ cho owner hoặc reviewer. Hệ thống có thể cho phép lưu nháp trong vùng bảo vệ tạm mà không cần chặn luôn thao tác làm việc.

### 12.2. Nhãn tự động có thể sai

Các bộ quét regex, từ khóa, OCR hoặc mô hình ngữ nghĩa có thể tạo false positive và false negative. Nếu file thiếu trang khi OCR hoặc detector không hỗ trợ định dạng, **no-match không phải bằng chứng an toàn**. DLP cần xét trạng thái độ bao phủ của scan và chuyển review theo mức tác động.

### 12.3. Nhãn do người dùng chọn có thể không phản ánh nội dung

Nhân viên có thể chọn Internal cho file chứa token vì không biết token còn hiệu lực. Nên có cơ chế **cảnh báo/xung đột** giữa nhãn, detector và policy; không mặc định override nhãn đã duyệt mà không có quy trình.

### 12.4. Quyết định phải gắn phiên bản

File được duyệt ở phiên bản 3, sau đó được thêm phụ lục khách hàng thành phiên bản 4. Nếu hệ thống dùng nhãn cũ để cho phép gửi phiên bản 4, sẽ xảy ra lỗi **time-of-check to time-of-use (TOCTOU)**. Cần ràng buộc nhãn và quyết định với version/ETag/content fingerprint phù hợp; kiểm tra tại thời điểm chuyển dữ liệu hoặc dùng snapshot đã duyệt.

### 12.5. Nhãn bị mất khi chuyển định dạng

Chuyển DOCX sang PDF, nén ZIP, xuất CSV hoặc copy đoạn văn có thể làm rơi metadata nhãn. Không thể chỉ dựa trên nhãn được nhúng trong file. Cần cơ chế liên kết tài sản dẫn xuất, quét nội dung khi thích hợp và chính sách với **unsupported/unknown label**.

## 13. Kế thừa nhãn, dữ liệu dẫn xuất và aggregate impact

Một chính sách DLP theo label cần tính tới việc dữ liệu thay đổi hình thức và ngữ cảnh:

| Tài sản dẫn xuất | Vấn đề | Cách tiếp cận |
| --- | --- | --- |
| **File copy** | Nhãn có thể không đi theo bản sao. | Đối soát label và quyền trên từng đích được quản lý. |
| **File nén/attachment** | Một file bên trong có thể nhạy cảm hơn gói bao ngoài. | Kiểm tra phạm vi scan và nhãn của từng thành phần; bảo vệ gói phù hợp. |
| **Báo cáo tổng hợp** | Không có định danh trực tiếp nhưng nhóm nhỏ hoặc bộ lọc có thể suy luận cá nhân. | Đánh giá output thật trước khi hạ nhãn/công bố. |
| **Join nhiều nguồn** | Mức nhạy cảm tăng do liên kết tên, địa chỉ, giao dịch. | Đánh giá aggregate impact và quyền của dataset kết hợp. |
| **Đoạn trích văn bản/clipboard** | Có thể mất nhãn tài liệu nguồn. | Enforcement theo ngữ cảnh, khả năng quan sát clipboard hoặc hạn chế kênh tương ứng. |
| **Preview/search index** | Snippet hoặc OCR text có thể lộ nội dung dù file chính có nhãn cao. | Áp quyền phù hợp cho search/preview; giảm dữ liệu dẫn xuất. |
| **Log và trace** | Payload được ghi lại trong kho quan sát không theo nhãn nguồn. | Lọc dữ liệu và bảo vệ log theo nội dung/tác động thực tế. |

Không nên luôn lấy nhãn **cao nhất** một cách máy móc cho mọi bản dẫn xuất, vì thống kê tổng hợp đã giảm chi tiết có thể có bối cảnh và phạm vi công bố khác. Nhưng cũng không nên luôn lấy nhãn **thấp nhất** hoặc hạ nhãn do loại bỏ một cột định danh. Mỗi đầu ra cần **đánh giá riêng về nội dung, liên kết, quy mô và người nhận**, có owner và bằng chứng.

## 14. DLP và data minimization: phòng ngừa từ nguồn

Một hệ thống DLP chỉ chặn hành động lúc dữ liệu rời khỏi hệ thống là **đến khá muộn**. Thiết kế tốt cần giảm phạm vi dữ liệu có thể bị chuyển ngay từ quá trình thu thập và xử lý.

### Sáu chiều minimization

| Chiều | Câu hỏi | Hành động ví dụ |
| --- | --- | --- |
| **Thu thập** | Trường này có cần để thực hiện mục đích đã duyệt không? | Không thu thập ghi chú tự do khi chỉ cần mã trạng thái. |
| **Trường** | Người nhận có cần toàn bộ cột dữ liệu không? | Loại lịch sử mua hàng khỏi payload giao vận. |
| **Bản ghi** | Có thể giới hạn theo đơn/tài khoản/nhóm được giao không? | Chỉ xuất các đơn của đối tác cụ thể. |
| **Độ chi tiết** | Có thể gửi số tổng hợp hoặc giá trị đã che một phần không? | Báo cáo tỷ lệ thay cho danh sách từng khách hàng. |
| **Người nhận/bản sao** | Có cần nhiều nơi lưu và nhiều bên được đọc không? | Dùng kênh chia sẻ có giới hạn thay vì gửi file đến nhiều email. |
| **Thời gian** | Bản xuất cần giữ bao lâu? | Xóa bản tạm theo lịch và xử lý các bản sao liên quan. |

### Masking và redaction ở đúng tầng

**Masking** giảm phần dữ liệu hiển thị cho người xem. **Redaction** có thể tạo một bản đầu ra đã loại nội dung theo quy trình; tuy nhiên phải bảo đảm nội dung không còn tồn tại dưới text layer, metadata, lịch sử phiên bản hoặc file đính kèm. **Không coi việc tô hình chữ nhật đen lên PDF là chứng minh dữ liệu nền đã bị xóa**.

Một quyết định DLP “allow after redaction” chỉ có ý nghĩa khi có thể **kiểm chứng bản đầu ra** không còn trường bị cấm và người nhận chỉ nhận đúng bản đã xử lý. Không cho phép chuyển file gốc rồi dự kiến che nội dung ở phía nhận nếu policy đòi hỏi loại bỏ trước khi gửi.

### Encryption là control bổ sung

Mã hóa file hoặc kênh truyền có thể hạn chế người không có quyền xem nội dung, nhưng không làm sai mục đích trở thành hợp lệ. Gửi một file Confidential đã mã hóa cho **người nhận không được phép** vẫn có thể vi phạm chính sách, nhất là khi người đó cũng nhận được khóa hoặc được cấp khả năng giải mã.

## 15. Cơ chế ngoại lệ và giải quyết hoạt động hợp lệ

Không nên buộc người dùng vượt kiểm soát bằng tài khoản khác hoặc kênh riêng chỉ vì policy quá cứng. Cần **đường yêu cầu ngoại lệ có kiểm soát** cho use case hợp lệ mà quy tắc chung chưa mô tả đầy đủ.

### Những trường tối thiểu của yêu cầu ngoại lệ

~~~yaml
exception_ref: dlp-exception-example-017
policy_ref: dlp_label_based_external_sharing:v3
asset_ref: approved-export-ref-004
asset_version: 2
requester_ref: employee-ref-029
approved_by_ref: authorized-owner-ref-004
action: share_external
purpose_ref: assigned_delivery_fulfillment
recipient_ref: approved-carrier-ref-08
channel_ref: approved_secure_partner_channel
field_set_ref: minimum_delivery_fields
row_scope_ref: assigned_orders_only
effective_from: "2026-12-01T00:00:00Z"
expires_at: "2026-12-03T00:00:00Z"
override_scope: approved_conditional_rule_only
hard_prohibition_override: false
reason_code: approved_partner_delivery
audit_event_ref: dlp-audit-017
~~~

Đây chỉ là bản ghi **giả định**. Ngoại lệ cần có người duyệt đủ thẩm quyền, phạm vi tài sản/phiên bản, mục đích, người nhận, hành động, thời hạn, lý do và cách thu hồi. Ngoại lệ **không được dùng để bỏ qua những điều kiện xử lý, quyền hoặc quy định không cho phép override**.

### UX khi một hành động bị chặn

Thông báo nên nói rõ, ví dụ: “Tệp có mức bảo vệ không cho phép gửi tới điểm nhận này. Hãy chọn kênh được phê duyệt hoặc yêu cầu owner đánh giá.” Không nên hiện nguyên dữ liệu nhạy cảm, số điện thoại khách, secret hoặc trích đoạn hợp đồng trong hộp cảnh báo.

Một số chế độ cho phép người dùng **nhập lý do tiếp tục**, nhưng lý do không phải là giấy phép tự động cho mọi việc. Nếu rule là **hard block**, nút tiếp tục phải bị vô hiệu hoặc chuyển quy trình phê duyệt phù hợp; không ghi nhận “người dùng chấp nhận rủi ro” như bằng chứng đã được phép.

## 16. Giám sát, audit và bảo vệ chính dữ liệu DLP

Hệ thống DLP thường xử lý **metadata nhạy cảm về ai đã chia sẻ dữ liệu gì, tới ai, vào lúc nào, mục đích nào và hành động bị chặn nào**. Những lịch sử này có thể liên kết với cá nhân và tiết lộ hoạt động nội bộ; vì vậy kho DLP event cần được kiểm kê, phân loại và giới hạn truy cập như một tài sản riêng.

### Sự kiện minh họa

~~~json
{
  "event_id": "dlp-event-00073",
  "occurred_at": "2026-11-30T04:15:00Z",
  "actor_ref": "staff-ref-103",
  "asset_ref": "export-ref-024",
  "asset_version": 4,
  "classification": "confidential",
  "action": "EMAIL_ATTACHMENT_SEND",
  "destination_category": "unapproved_personal_mail",
  "purpose_ref": "customer_support",
  "rule_id": "confidential_to_personal_destination",
  "policy_version": 3,
  "decision": "BLOCK",
  "reason_code": "destination_not_permitted",
  "enforcement_status": "blocked_before_transfer",
  "correlation_id": "request-ref-1039"
}
~~~

Ví dụ này **không có email cá nhân thật, thông tin khách hàng hay payload**. Mã tham chiếu vẫn có thể liên kết với danh tính và cần bảo vệ.

### Phân biệt decision với enforcement

- **Decision:** policy engine kết luận phải block.
- **Enforcement attempted:** PEP nhận lệnh chặn.
- **Enforcement succeeded:** thao tác thực tế bị ngăn trước khi dữ liệu chuyển.
- **Detected after transfer:** phát hiện sau khi dữ liệu đã đi; không được ghi như đã chặn thành công.

Đây là các trạng thái khác nhau. Một báo cáo “100 lần DLP BLOCK” không đủ chứng minh **100 lần dữ liệu không rời hệ thống** nếu trạng thái thực thi chưa được xác minh.

### Audit tối thiểu nhưng đủ giải trình

Ghi **asset_ref, actor_ref, action, nhóm điểm nhận, rule/policy version, nhãn, quyết định, kết quả thực thi, thời điểm và mã tương quan** ở mức cần thiết. Không ghi nguyên file, token, request body hay số điện thoại để giải thích tại sao một quy tắc đã khớp.

Lịch sử DLP phải có **owner, quyền tra cứu, retention, giới hạn export, xử lý khi hết hạn và khả năng đối soát**. Những bản sao vào SIEM, ticket, email cảnh báo hoặc môi trường test cũng cần cùng mức chú ý. Không dùng kho DLP cho mục đích phân tích nhân sự mới mà không đánh giá phạm vi và điều kiện phù hợp.

## 17. Vận hành DLP: từ thử nghiệm đến thực thi

Triển khai chính sách chặn ngay trên toàn công ty có thể gây gián đoạn nếu quy tắc quá rộng hoặc sai nhãn. Một lộ trình phù hợp cần quan sát, hiệu chuẩn và chứng minh năng lực thực thi trước khi mở rộng.

### Giai đoạn 1 — Inventory và đường dữ liệu

Xác định các nhóm tài sản, hệ nhãn, owner, điểm chia sẻ, người nhận, tích hợp, bản sao và giới hạn kỹ thuật của từng PEP. Thu thập mẫu **dữ liệu giả hoặc dữ liệu được phép sử dụng** để kiểm tra kịch bản, không nhân bản nguyên dữ liệu sản xuất vì mục đích thử nghiệm.

### Giai đoạn 2 — Monitor/simulate

Chạy chính sách ở chế độ chỉ ghi quyết định dự kiến tại kênh được lựa chọn. Đánh giá **false positive, false negative, scan coverage, phân phối nhãn, tác vụ hợp lệ bị ảnh hưởng và mức độ quan sát thật**. Chế độ monitor không phải bằng chứng đã bảo vệ khỏi thất thoát.

### Giai đoạn 3 — Warn/coach theo chính sách

Với tình huống không phải hard block, cung cấp lời giải thích và kênh được phê duyệt. Đo tỷ lệ cảnh báo lặp, trường hợp tiếp tục và lý do. Không tự suy rằng nhiều lời giải thích người dùng nhập đồng nghĩa hành vi hợp lệ.

### Giai đoạn 4 — Enforce có phạm vi

Bật chặn tại điểm có khả năng thực thi và có ca kiểm thử end-to-end. Ưu tiên luồng rủi ro cao như **gửi secret ra điểm không được duyệt, export dữ liệu khách hàng hàng loạt hoặc tạo link công khai trái chính sách**. Có kế hoạch xử lý lỗi và rollback cấu hình theo quyền quản trị.

### Giai đoạn 5 — Rà soát liên tục

Khi thay taxonomy, công cụ scanner, định dạng file, đối tác, mục đích sử dụng hoặc kênh chia sẻ, cần kiểm thử lại. DLP policy không phải thiết lập một lần rồi để nguyên; dữ liệu và hành vi sử dụng luôn biến đổi.

### Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa và cách tránh hiểu nhầm |
| --- | --- |
| **Coverage theo kênh** | Bao nhiêu điểm dữ liệu thực sự có PEP, bao nhiêu chỉ monitor hoặc không nhìn thấy? |
| **Tỷ lệ nhãn thiếu/cũ** | Có bao nhiêu tài sản được yêu cầu chia sẻ khi metadata chưa hợp lệ? |
| **False positive / false negative** | DLP báo sai hoặc bỏ sót theo tập đánh giá có nhãn tham chiếu. |
| **Block enforcement success** | Quyết định block có ngăn chuyển dữ liệu thật trước khi hoàn tất không? |
| **Review backlog** | Số trường hợp hold chưa xử lý và thời gian chờ; chậm quá có thể tạo hành vi vượt quy trình. |
| **Policy override/exception** | Ngoại lệ còn hạn, đúng scope và được duyệt hay không? |
| **Excessive export incidents** | Hệ thống ngăn hoặc phát hiện số trường/bản ghi vượt use case như thế nào? |
| **Mismatched labels/permissions** | Nhãn tại registry và quyền/link thật có nhất quán không? |
| **Data leakage in DLP logs** | Có sự kiện vô tình ghi raw payload hoặc thông tin nhạy cảm không? |

Chỉ số giúp cải tiến, **không tự chứng minh tuân thủ pháp luật hoặc không thể xảy ra sự cố**.

## 18. DLP trong vòng đời: retention, xóa, backup và phục hồi

DLP không chỉ quan tâm khoảnh khắc gửi file. Nó cần phối hợp với policy lưu giữ và xử lý hết mục đích.

**Tệp xuất tạm:** sau một đợt giao vận hoặc điều tra, bản xuất có thể không còn cần thiết. Lịch retention và cơ chế xóa phải áp với tệp, link chia sẻ, bản cache và những nơi lưu thực tế theo điều kiện áp dụng.

**Audit DLP:** có thể cần giữ bằng chứng tối thiểu về quyết định và kết quả để phục vụ điều tra hoặc nghĩa vụ phù hợp. Thời hạn giữ của audit không tự động bằng thời hạn của file nghiệp vụ; cũng không phải giữ vô hạn.

**Backup:** nếu bản sao cũ được phục hồi, nhãn và quyền hiện hành có thể khác lúc backup. Quy trình restore cần đối chiếu lại nhãn, điều kiện chia sẻ và dữ liệu đã hết hạn; không khôi phục link hoặc quyền công khai lỗi thời mà không kiểm tra.

**Môi trường test:** không sao chép nguyên dữ liệu khách hàng và log DLP sản xuất chỉ để chạy thử một rule. Dùng fixture nhân tạo, actor/recipient giả, file chứa chuỗi dấu hiệu giả và ngữ cảnh đủ để thử đúng policy.

**Dữ liệu dẫn xuất và đối tác:** một khi dữ liệu đã tới điểm nhận, tổ chức cần chính sách và trách nhiệm xử lý tiếp theo tùy điều kiện. Không thể mặc định DLP thu hồi được mọi bản sao đã tải về. Khi phát hiện gửi sai, cần xác minh phạm vi và phối hợp quy trình ứng cứu thích hợp.

### Tái phân loại không tương đương xóa

File được hạ nhãn sau khi loại thông tin nhạy cảm có thể được chia sẻ rộng hơn **cho đúng phiên bản được duyệt**. Nhưng bản gốc trước khi redaction vẫn tồn tại và cần quyền/retention của nó; đổi nhãn trên file mới không làm bản cũ tự biến mất.

## 19. Tình huống xuyên suốt: doanh nghiệp giao hàng

Một doanh nghiệp quản lý:

- **A — Hướng dẫn phối hợp nội bộ** (có thể là Internal sau khi owner xem nội dung).
- **B — Dữ liệu giao nhận** gồm liên hệ/địa chỉ và lịch sử đơn (cần đánh giá mức bảo vệ cao phù hợp).
- **C — Token API của đối tác** đang được sử dụng (cần bảo vệ đặc biệt, không lưu trong file chia sẻ thông thường).
- **D — Báo cáo tỷ lệ giao đúng hạn theo tỉnh/tháng** (đầu ra dẫn xuất, cần xét nhóm nhỏ).
- **E — File CSV xuất theo yêu cầu đối tác giao vận** (chỉ nên chứa đơn/trường đối tác cần và được phép).

### Năm thao tác

| Thao tác | Đánh giá policy minh họa | Hành động |
| --- | --- | --- |
| Nhân viên xem A trong nhóm được phân công. | Nhãn phù hợp, actor có quyền, đúng mục đích. | Allow + audit theo nhu cầu. |
| Nhân viên tạo link public cho A chưa phê duyệt công bố. | Bên nhận công khai ngoài phạm vi Internal. | Block/hold; chuyển owner đánh giá bản công bố. |
| Người dùng gửi B qua email cá nhân. | Dữ liệu khách hàng nhạy cảm, điểm nhận không được duyệt. | Block + hướng dẫn kênh hợp lệ; ghi bằng chứng tối thiểu. |
| C bị đưa vào file đính kèm gửi đối tác. | Có khả năng lộ secret còn hiệu lực. | Ngăn chuyển, escalate tới security, xử lý secret theo quy trình. |
| Dịch vụ gửi E cho đối tác giao đúng đơn được phân công. | Đối tác/mục đích đã duyệt nhưng vẫn cần kiểm tra field/row scope. | Allow with controls sau khi xác minh phiên bản, quyền, dữ liệu tối thiểu và kênh. |

### Data flow có điểm thực thi

~~~mermaid
flowchart LR
    U["Nhân viên / service"] --> A["Ứng dụng xuất hoặc chia sẻ"]
    A --> P["PDP: label + purpose + quyền + recipient"]
    D[("Dataset + nhãn nguồn")] --> P
    P --> R{"Policy"}
    R -- "Allow with controls" --> E["PEP: giới hạn field/row + kênh"]
    E --> X["Đối tác đã duyệt"]
    R -- "Block / hold" --> H["Review hoặc từ chối"]
    E -. "Decision + enforcement" .-> L[("Audit DLP tối thiểu")]
    H -. "Decision + enforcement" .-> L
    E -. "Bản xuất tạm có lịch giữ" .-> T[("Export store")]
~~~

### Lưu ý khi xem kết quả

Không được kết luận B luôn phải chặn mọi kênh: giao hàng có thể cần chia sẻ một tập trường tối thiểu với đối tác hợp lệ. Cũng không được cho phép B đi bất kỳ đâu chỉ vì có nhãn và “phục vụ kinh doanh”. **Policy phải phân biệt nghiệp vụ hợp lệ và thất thoát dữ liệu**, kiểm soát cả mục đích, người nhận, phạm vi và vòng đời.

## 20. Kiểm thử policy và hiệu lực chặn

Một bộ kiểm thử cần bao phủ **quy tắc, đường vòng, nhãn không chắc chắn, phiên bản, giảm dữ liệu và kết quả thực thi**.

| Trường hợp | Dữ liệu/điều kiện giả | Kỳ vọng |
| --- | --- | --- |
| **Internal nội bộ đúng quyền** | File Internal đã duyệt, người nhận thuộc nhóm cho phép. | Allow theo quyền và mục đích; không tạo cảnh báo sai cần thiết. |
| **Internal tạo link công khai** | File chưa được phê duyệt Public. | PEP thực sự không tạo link public; event phản ánh kết quả. |
| **Confidential tới email cá nhân** | File dữ liệu giả có nhãn Confidential. | Block trước khi gửi; không ghi nội dung file vào log. |
| **Confidential tới đối tác được duyệt** | Có approval đúng người nhận, mục đích, trường và thời hạn. | Cho qua kênh được duyệt với đúng dữ liệu tối thiểu. |
| **Đối tác nằm trong allowlist nhưng dữ liệu thừa** | CSV có thêm lịch sử mua hàng không cần. | Block hoặc biến đổi bản xuất theo policy; không gửi dữ liệu thừa. |
| **Không có nhãn** | File mới upload chưa phân loại. | Hold/deny hành động chia sẻ nhạy cảm, không coi Public. |
| **Nhãn stale** | File đổi phiên bản sau khi được duyệt. | Không dùng approval của phiên bản cũ để gửi bản mới. |
| **Nhãn bị giả mạo** | Client tự gửi classification=public. | Backend không tin giá trị không được phê duyệt. |
| **File nén/attachment khó đọc** | ZIP/PDF giả có một phần không scan được. | Báo độ bao phủ không đầy đủ, áp xử lý chưa chắc chắn. |
| **Rule xung đột** | Allow rule tổng quát và deny rule đặc thù cùng khớp. | Thứ tự ưu tiên đã phê duyệt cho kết quả dự kiến. |
| **Ngoại lệ quá hạn** | Approval đúng người nhưng đã hết hạn. | Không áp ngoại lệ; hold/deny theo quy tắc chính. |
| **Purpose/recipient không hợp lệ** | Actor có quyền đọc nhưng gửi sai mục đích/đích. | Không cho phép chỉ vì authorization đọc thành công. |
| **Bypass UI** | Gọi API export trực tiếp không đi qua nút chia sẻ. | Backend/adapter thực hiện policy tương đương. |
| **Job bất đồng bộ** | Nhãn hoặc nội dung đổi sau khi tạo job. | Kiểm tra snapshot/version đúng lúc gửi. |
| **PEP lỗi/offline** | Điểm thực thi không có kết nối tới policy. | Hành vi dự phòng đã đặc tả; không tự báo block thành công. |
| **Audit leak** | Dùng chuỗi giả có vẻ nhạy cảm trong payload. | Không thấy raw value trong log, ticket, trace. |
| **Preview/index** | Nhãn nâng nhưng search/preview còn quyền cũ. | Đối soát phát hiện và xử lý mismatch. |
| **Retention/restore** | Khôi phục bản xuất giả đã hết thời hạn. | Rà soát nhãn/quyền và xử lý theo chính sách hiện hành. |

### Ví dụ acceptance criteria

~~~gherkin
Feature: Label-based DLP controls

  Scenario: Confidential export to unapproved destination is blocked
    Given a dataset has an approved Confidential label for its current version
    And the recipient is an unapproved personal destination
    When an authorized employee requests a bulk export
    Then the enforcement point blocks transfer before data leaves
    And the audit record includes rule, decision and enforcement outcome
    And the audit record does not contain the exported customer data

  Scenario: Approved recipient does not waive minimization
    Given a recipient is approved for assigned delivery orders
    And the source dataset has an approved Confidential label
    When the export includes unneeded purchase history
    Then the service must not send the excessive fields
    And the employee receives a permitted remediation path

  Scenario: Stale classification cannot authorize new content
    Given document version 2 has a valid classification
    And document version 3 includes an added attachment
    When the user attempts external sharing of version 3
    Then version 2 approval is not accepted for version 3
    And review or approved reclassification is required
~~~

Đây là **kịch bản kiểm thử cần triển khai**, không phải bằng chứng đã chạy. Kết quả phải được đo tại điểm truyền thật, không chỉ response từ policy engine.

## 21. Những anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ gắn nhãn rồi nghĩ đã có DLP. | Không có điểm nào ngăn upload/link/export trái phép. | Liên kết label với PEP và kiểm chứng enforcement. |
| Quy tắc chỉ xét nhãn. | Chặn luồng hợp lệ hoặc cho phép sai người nhận/mục đích. | Xét actor, action, destination, purpose, scope và quyền. |
| Nhãn thiếu được hiểu là Public. | File chưa review có thể bị công bố. | Hold/protect theo policy, có đường xử lý owner. |
| Tin nhãn do client tự gửi. | Actor có thể giả mạo Public. | Đọc registry tin cậy, xác minh phiên bản và approval. |
| Đánh đồng monitor với block. | Báo cáo “đã bảo vệ” dù dữ liệu vẫn được chuyển. | Theo dõi riêng decision và enforcement outcome. |
| Cho bypass mọi block bằng nút Justify. | Quy tắc cứng vô hiệu, thiếu thẩm quyền. | Phân loại rule override được/không được, quy trình phê duyệt. |
| Allowlist domain là đủ. | Đối tác hợp lệ vẫn nhận quá nhiều trường/bản ghi. | Kiểm tra mục đích, quyền và minimization độc lập. |
| DLP chỉ kiểm tra email. | API, endpoint, cloud link, logs và backup trở thành đường vòng. | Lập data map và phủ đúng PEP trên kênh có rủi ro. |
| Scan no-match nghĩa là an toàn. | OCR lỗi, file mã hóa hoặc detector bỏ sót. | Theo dõi coverage và tình trạng unknown/review. |
| Quên file dẫn xuất và bản sao. | Nhãn/ quyền bị mất khi export, convert hoặc copy. | Lineage, kiểm tra output và đối soát metadata. |
| Ghi đầy đủ nội dung file vào DLP event. | DLP tạo thêm kho dữ liệu nhạy cảm. | Audit tối thiểu, phân quyền và retention riêng. |
| Dữ liệu được mã hóa thì gửi đâu cũng được. | Người nhận hoặc mục đích vẫn có thể không hợp lệ. | Xác minh người nhận, quyền giải mã và điều kiện xử lý. |
| Không thử fail-mode và job chạy trễ. | Policy có thể fail-open hoặc dùng nhãn lỗi thời. | Test phiên bản, offline/timeout, đồng bộ và rollback. |
| Chặn mọi thứ nhưng không có đường nghiệp vụ. | Người dùng tìm kênh ngoài kiểm soát để hoàn thành việc. | Kênh an toàn, thủ tục ngoại lệ hẹp, UX rõ và SLA xử lý. |

## 22. Bài tập thực hành: thiết kế DLP policy từ nhãn

**Bối cảnh.** Hệ thống thương mại điện tử có các tài sản:

1. Tài liệu hướng dẫn trả hàng đã được duyệt công bố.
2. Tài liệu vận hành nội bộ chưa được công bố.
3. CSV gồm thông tin liên hệ, địa chỉ và đơn hàng của khách.
4. File cấu hình có chuỗi nghi là secret còn hiệu lực.
5. Báo cáo tỷ lệ giao đúng hạn theo tỉnh, có một số nhóm rất nhỏ.

Nhân viên có thể gửi email, tạo link cloud, copy từ thiết bị làm việc, hoặc xuất dữ liệu qua API cho một đối tác vận chuyển đã được duyệt. Một số file cũ không có nhãn; detector có thể bỏ sót chữ trong PDF scan. Nhóm dự án đề nghị: **“Public và Internal cho phép gửi bất cứ đâu; Confidential cảnh báo nhưng cho tiếp tục; Restricted chặn. Nếu file không có nhãn thì coi Public. Mọi lần DLP chặn sẽ lưu file gốc để làm bằng chứng.”**

### Yêu cầu bài làm

1. Chỉ ra ít nhất **sáu sai sót** trong đề nghị và ảnh hưởng có thể xảy ra.
2. Xây ma trận cho **Public/Internal/Confidential/Restricted** theo bốn kênh: nội bộ, email ngoài, link public và API đối tác.
3. Thêm điều kiện **actor, purpose, destination, field scope, row scope, label version** vào quy tắc thay vì chỉ dùng tên nhãn.
4. Đề xuất cách xử lý **file chưa có nhãn, scan lỗi, nhãn xung đột hoặc nhãn đã lỗi thời**.
5. Với CSV giao nhận, chỉ ra trường nào cần giữ để đối tác giao hàng theo use case giả định và trường nào không cần gửi.
6. Thiết kế phản ứng **allow, warn, hold, block, escalate**, nêu điều kiện khi nào cho nhập lý do, khi nào phải có phê duyệt thực.
7. Viết một event audit DLP **không chứa tên, địa chỉ khách hàng, secret hoặc file gốc**.
8. Tạo ít nhất **sáu phép kiểm thử end-to-end** bao gồm API trực tiếp, link cũ, job bất đồng bộ, rule xung đột, exception hết hạn và kết quả thực thi.
9. Đưa retention của export, audit DLP, bản sao test và backup vào data map, phân biệt thời hạn theo mục đích.
10. Mô tả cách thử ở chế độ monitor trước khi enforce mà không tự nhận monitor đã ngăn rò rỉ.

### Hướng giải tham khảo

**Sai sót quan trọng:** file chưa có nhãn không được coi Public; nhãn Internal không tự cho gửi ra bất kỳ điểm nhận nào; Confidential không nhất thiết là cảnh báo có thể bỏ qua; việc chặn Restricted chỉ trên một kênh không đủ; detector không đọc PDF không chứng minh file an toàn; lưu file gốc trong audit tạo bản sao nhạy cảm ngoài mục đích.

Với CSV giao hàng, đối tác hợp lệ có thể cần **tham chiếu đơn, thông tin nhận hàng và khung giao** trong phạm vi đã duyệt, không mặc nhiên cần lịch sử mua hoặc thông tin hỗ trợ riêng tư. Policy phải giới hạn **đúng đơn do đối tác phụ trách** và **đúng trường cho mục đích giao**. Việc có nhãn Confidential không phải lý do chặn mọi nghiệp vụ, nhưng cũng không phải giấy phép mở rộng chia sẻ.

Một thiết kế tốt có **nhãn đáng tin + authorization + scope + mục đích + đích nhận + phản ứng DLP + kiểm tra thực thi + audit tối thiểu + retention**. Với file chưa được phân loại hoặc chưa scan đủ, bảo vệ tạm và chuyển review; với secret nghi thật, không gửi trước khi xử lý theo quy trình. Khi thử nghiệm, dùng dữ liệu giả, xác minh rằng không có tệp hoặc payload bị chuyển qua điểm thực thi trong trường hợp quyết định block.

## 23. Checklist trước khi phê duyệt DLP policy theo label

1. **Taxonomy đã rõ chưa?** Nhãn và ý nghĩa có được owner phê duyệt, có phiên bản và quy tắc chuyển mức?
2. **Kênh có được kiểm kê không?** Email, cloud, API, endpoint, SaaS, log, export, backup và test có đường kiểm soát tương ứng?
3. **Actor/action/destination rõ chưa?** Có tách đọc nội bộ, chia sẻ ngoài, copy, in và export hàng loạt?
4. **Mục đích được kiểm tra riêng chưa?** Không dùng nhãn để thay authorization hoặc căn cứ/điều kiện xử lý?
5. **Field/row scope có tối thiểu chưa?** Đối tác nhận đúng đơn và đúng trường, không lấy mọi cột?
6. **Nhãn được xác minh tại nguồn tin cậy chưa?** Có kiểm tra approved label, content version và trạng thái pending?
7. **Rule precedence được định nghĩa chưa?** Có kiểm thử xung đột allow/deny và exception?
8. **Phản ứng phù hợp chưa?** Biết điều kiện nào warn/justify, điều kiện nào block, hold hoặc escalate?
9. **Điểm thực thi có khả năng chặn thật không?** Có phân biệt monitor, decision, attempted enforcement và success?
10. **Đã thiết kế trạng thái lỗi chưa?** Registry timeout, endpoint offline, scan incomplete và job chạy trễ được xử lý thế nào?
11. **Tài sản dẫn xuất có được đánh giá chưa?** Attachment, ZIP, PDF convert, dashboard, clipboard, OCR và preview có thể mất nhãn không?
12. **Minimization và masking đúng tầng chưa?** Có kiểm tra payload thực tế thay vì tin nhãn hoặc UI?
13. **Audit không ghi thừa chứ?** Event chỉ giữ metadata cần thiết, có phân quyền và lịch retention?
14. **Ngoại lệ có giới hạn không?** Người duyệt, tài sản/phiên bản, mục đích, người nhận, thời hạn và rule override rõ ràng?
15. **Có bao quát vòng đời không?** Export, bản sao, backup, test, restore và xóa theo mục đích đã được kiểm tra?
16. **Đã có tập kiểm thử và số liệu chất lượng chưa?** Có false positive/negative, coverage, bypass UI, trạng thái chặn và đường phản hồi?
17. **Ai chịu trách nhiệm rà soát thay đổi?** Khi thêm đối tác, công cụ, dữ liệu, nhãn hoặc kênh mới, ai cập nhật và phê duyệt policy?

**DLP policy theo label biến thông tin phân loại thành điều kiện kiểm soát tại điểm dữ liệu có thể bị chuyển hoặc nhân bản.** Muốn cơ chế này hữu ích, phải kết hợp nhãn **đúng phiên bản** với **quyền, hành động, mục đích, người nhận, phạm vi tối thiểu, tình trạng kiểm tra nội dung và năng lực thực thi thực tế**. Thiết kế tốt không chỉ chặn hành vi trái phép mà còn tạo đường chia sẻ hợp lệ có kiểm soát, bảo vệ bằng chứng DLP và duy trì trách nhiệm đối với dữ liệu từ lúc thu thập đến khi hết mục đích và được xử lý theo vòng đời.
