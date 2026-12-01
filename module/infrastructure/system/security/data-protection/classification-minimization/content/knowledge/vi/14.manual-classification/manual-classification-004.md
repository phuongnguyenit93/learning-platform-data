# Mandatory label: bắt buộc gắn nhãn khi phân loại dữ liệu thủ công

## 1. Mandatory label là gì và dùng để giải quyết vấn đề nào?

Trong chương **Phân loại thủ công**, **mandatory label** là yêu cầu một tài sản dữ liệu phải có **nhãn phân loại được xác định hợp lệ** tại những thời điểm hoặc trước những thao tác mà chính sách tổ chức quy định. Thay vì cho phép người dùng tạo, xuất, chia sẻ hoặc chuyển giao thông tin không rõ mức bảo vệ, hệ thống đặt **điểm kiểm tra bắt buộc**: nhãn đã được xác định chưa, còn phù hợp với nội dung và mục đích không, người đặt hoặc duyệt nhãn có đủ thẩm quyền không?

Ví dụ, trước khi một nhân viên chia sẻ tài liệu dự án cho nhà cung cấp, cổng tài liệu yêu cầu chọn một nhãn trong danh mục đã phê duyệt. Nếu chưa có quyết định phân loại, hệ thống không được suy từ việc file chưa có nhãn rằng file là Public. Tài liệu có thể được lưu trong vùng chờ với mức bảo vệ tạm phù hợp, sau đó người chịu trách nhiệm đánh giá nội dung, chọn nhãn và mới xem xét yêu cầu chia sẻ.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mandatory label kết nối việc **kiểm kê tài sản, gắn nhãn nhạy cảm, đánh giá mục đích xử lý, phạm vi chia sẻ, masking, minimization, retention, xóa và bảo vệ log, backup, bản sao, dữ liệu kiểm thử**. Đây là một điều kiện quản trị quan trọng, nhưng **gắn nhãn không tự tạo ra quyền truy cập, không thay thế căn cứ/điều kiện xử lý và không tự bảo vệ mọi bản sao**.

> **Phạm vi thuật ngữ:** “Mandatory label” trong bài này là **yêu cầu phải có nhãn phân loại tại những điểm kiểm soát xác định**. Không có nghĩa mọi tài liệu phải mang cùng một nhãn cố định, hoặc mọi thao tác lưu nháp đều phải bị chặn tuyệt đối. Tên mức nhãn, phạm vi bắt buộc và cách xử lý ngoại lệ do chính sách tổ chức xác định.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt nhãn bắt buộc, nhãn mặc định, nhãn tự động đề xuất và nhãn đã được xác nhận.
2. Xác định những điểm trong vòng đời cần kiểm tra nhãn: tạo, chỉnh sửa, phê duyệt, chia sẻ, xuất, tích hợp và xóa.
3. Thiết kế UX, API và policy để người có trách nhiệm chọn nhãn chính xác, không chỉ tích cho đủ thủ tục.
4. Xử lý file chưa có nhãn, nhãn không hợp lệ, thay đổi nội dung, hạ nhãn, ngoại lệ và các bản sao.
5. Kết nối nhãn với quyền truy cập, DLP, mục đích xử lý, tối thiểu hóa, log, retention và kiểm toán.
6. Kiểm chứng điểm chặn bằng dữ liệu thử, ca tấn công và các chỉ số vận hành.

## 2. Mandatory label không đồng nghĩa với default label

Ba cơ chế thường bị nhầm:

| Cơ chế | Ý nghĩa | Rủi ro khi dùng sai |
| --- | --- | --- |
| **Mandatory label** | Tại điểm được chính sách chỉ định, tài sản phải có nhãn hợp lệ và quyết định phân loại đáp ứng điều kiện tương ứng. | Người dùng có thể chọn qua loa nếu không có hướng dẫn và kiểm chứng. |
| **Default label** | Hệ thống đặt một nhãn ban đầu theo nguồn, workspace, loại tài sản hoặc policy để bảo vệ tạm. | Nhãn mặc định có thể sai nội dung và bị xem như đã được owner duyệt. |
| **Suggested/automated label** | Công cụ dò từ khóa, mẫu dữ liệu, OCR hoặc mô hình đưa ra nhãn gợi ý. | False negative khiến file nhạy cảm bị đề xuất mức quá thấp; false positive gây cản trở. |
| **Approved/effective label** | Nhãn đã được đánh giá theo quy trình và được hệ thống sử dụng để chọn control. | Metadata có thể không được đồng bộ thành quyền/chia sẻ ở hệ thống đích. |

**Một nhãn có giá trị không rỗng chưa đủ chứng minh yêu cầu bắt buộc đã hoàn thành.** Chẳng hạn, file có trường label = Internal do một script tự điền nhưng người chịu trách nhiệm chưa xác nhận và một phụ lục chứa secret chưa được rà soát. Nếu policy quy định cần owner review trước khi xuất ra ngoài, chỉ kiểm tra nhãn khác null sẽ bỏ qua điều kiện quan trọng.

Ngược lại, không nhất thiết bắt người dùng chọn ngay trước khi lưu bản nháp: tùy use case, hệ thống có thể sử dụng **trạng thái chưa phân loại + bảo vệ tạm + chặn những hành động rủi ro** cho tới khi có quyết định hợp lệ. Cách này vừa giảm mất dữ liệu khi đang làm việc, vừa tránh việc một tài liệu chưa được phân loại bị phát tán.

### Bốn câu hỏi trước khi áp dụng

- **Bắt buộc ở đâu?** Mọi tài sản, chỉ nguồn nhạy cảm hay các hành động như chia sẻ ngoài và export?
- **Ai phải phân loại?** Người tạo file, data owner, người được ủy quyền hay nhóm review?
- **Nhãn nào hợp lệ?** Bộ nhãn, điều kiện nội dung và chính sách đã được phê duyệt.
- **Điều gì xảy ra nếu thiếu nhãn?** Cho lưu nháp, cô lập, hạn chế đọc, ngăn export, tạo nhiệm vụ review hay chuyển cấp?

## 3. Ranh giới của một nhãn phân loại

Giả sử tổ chức sử dụng **Public → Internal → Confidential → Restricted** như một thang minh họa tăng yêu cầu bảo vệ tính bí mật. Đây không phải một thang toàn cầu hoặc định nghĩa pháp lý bắt buộc.

| Mức minh họa | Đặc điểm | Ví dụ cần đánh giá theo nội dung thực |
| --- | --- | --- |
| **Public** | Nội dung đã được phép công bố rộng rãi theo đúng phiên bản và phạm vi. | Hướng dẫn sản phẩm đã được phê duyệt phát hành. |
| **Internal** | Nội dung phục vụ hoạt động nội bộ, chưa được phê duyệt công bố. | Quy trình phối hợp thông thường không chứa thông tin nhạy cảm hơn. |
| **Confidential** | Nội dung có hậu quả đáng kể nếu bị lộ; quyền theo nhu cầu công việc cụ thể. | File dữ liệu khách hàng có liên hệ, địa chỉ và lịch sử giao dịch. |
| **Restricted** | Nội dung cần phạm vi truy cập đặc biệt hẹp do hậu quả có thể nghiêm trọng. | Secret đặc quyền còn hiệu lực hoặc tài sản có tác động đặc biệt cao. |

Người phân loại không nên chỉ nhìn tên folder hoặc định dạng. **Một PDF “hướng dẫn nội bộ” có thể chứa token**, một bảng “thống kê” có nhóm rất nhỏ đủ để suy ra thông tin về cá nhân, một email đơn giản có attachment chứa hợp đồng. Việc chọn nhãn phải dựa trên **toàn bộ phạm vi tài sản được chia sẻ**, mục đích và hậu quả hợp lý nếu thông tin đến tay bên không có quyền.

### Nhãn và metadata khác nhau

- **Data category:** loại dữ liệu, ví dụ liên hệ khách hàng, secret, audit data, tài liệu hợp đồng.
- **Classification label:** mức hoặc nhóm yêu cầu bảo vệ theo chính sách.
- **Processing purpose:** lý do hợp lệ và cụ thể để dùng dữ liệu.
- **Legal basis/processing condition:** căn cứ hoặc điều kiện cho phép hoạt động theo quy định áp dụng; phải được thẩm định riêng.
- **Authorization:** quyền của danh tính hoặc dịch vụ đối với tài sản và hành động.
- **Retention schedule:** thời hạn giữ/xử lý dữ liệu theo mục đích và nghĩa vụ, không mặc nhiên suy từ nhãn.

Một tài sản đã được gắn nhãn Confidential **không có nghĩa** được phép thu thập thêm dữ liệu cá nhân, chia sẻ cho mọi bên có NDA hoặc giữ thông tin vô thời hạn. Mandatory label chỉ là **một điều kiện đầu vào** của chính sách xử lý dữ liệu.

## 4. Khi nào phải yêu cầu nhãn?

Điểm kiểm tra nên gắn với **hành động và mức ảnh hưởng**, thay vì kiểm tra chung chung tại mọi màn hình.

| Điểm trong vòng đời | Yêu cầu xem xét | Hành vi khi chưa có nhãn hợp lệ |
| --- | --- | --- |
| **Tạo file/record** | Có thể yêu cầu nhãn ngay hoặc cấp bảo vệ tạm nếu đang là bản nháp. | Không tự mặc định Public; có thể lưu trong vùng chờ có giới hạn. |
| **Hoàn tất/phát hành nội bộ** | Nhãn phù hợp với nội dung và owner đã xác định. | Ngăn phát hành hoặc chuyển review theo quy trình. |
| **Thay đổi nội dung** | Thêm cột, phụ lục, attachment hoặc nguồn join có làm đổi tác động không? | Đánh dấu cần rà soát, giữ hoặc tăng bảo vệ tạm. |
| **Chuyển kho/đổi owner** | Nhãn và quyền có được chuyển đúng sang đích không? | Kiểm tra tương thích; không để bản sao mất nhãn rồi mở quyền. |
| **Chia sẻ ngoài tổ chức** | Nhãn, người nhận, mục đích, bên thứ ba, ngoại lệ và phê duyệt. | Chặn chia sẻ hoặc yêu cầu owner/nhóm liên quan xử lý. |
| **Xuất dữ liệu/download hàng loạt** | Phạm vi trường, bản ghi, nhãn, quyền export và thời gian tồn tại tệp. | Chặn hoặc hạn chế export cho tới khi đủ điều kiện. |
| **Tạo dashboard/index/dataset dẫn xuất** | Nội dung mới có thể tăng khả năng liên kết hay suy luận? | Đánh giá nhãn đầu ra; giới hạn việc mở quyền truy vấn. |
| **Tạo bản sao test/backup** | Bản sao có giữ nhãn, giới hạn quyền và retention? | Không cho phép bản sao kém bảo vệ hơn khi chưa được duyệt. |
| **Hết mục đích/retention** | Xác định chủ thể chịu trách nhiệm và cách xử lý dữ liệu hết hạn. | Nhãn không phải lý do giữ tài sản mãi mãi. |

**Đặt kiểm tra gần điểm có thể gây rủi ro.** Một file đã được gắn nhãn đúng tại lúc tạo nhưng sau đó bị thêm danh sách khách hàng cần được đánh giá lại trước khi chia sẻ. Một API export không nên chỉ dựa vào nhãn đã được gửi từ trình duyệt; nó phải đọc trạng thái đáng tin của tài sản và kiểm tra quyền ở backend.

## 5. Quy trình thủ công: ai chọn, ai duyệt, ai thực thi?

Một thiết kế mandatory label cần phân biệt **trách nhiệm ra quyết định phân loại** với **quyền vận hành công cụ**.

| Vai trò | Trách nhiệm điển hình | Ranh giới |
| --- | --- | --- |
| **Data owner/người sở hữu nghiệp vụ** | Xác định mục đích, nội dung, mức ảnh hưởng và quyết định phân loại trong thẩm quyền. | Không tự miễn mọi điều kiện pháp lý/bảo mật chỉ vì là owner. |
| **Người tạo tài sản** | Cung cấp thông tin và chọn nhãn theo hướng dẫn; báo nội dung không chắc chắn. | Không được tự hạ nhãn để gửi file cho nhanh. |
| **Reviewer/approver** | Xem trường hợp nhãn cao, hạ nhãn, xung đột, ngoại lệ hoặc chia sẻ ngoài khi chính sách yêu cầu. | Quyền duyệt giới hạn theo loại tài sản và phạm vi trách nhiệm. |
| **Security/privacy/legal** | Định nghĩa tiêu chí, đánh giá tình huống tác động cao, yêu cầu dữ liệu cá nhân và chia sẻ cần thẩm định. | Đưa ra hướng dẫn theo quy định/chính sách, không cần đọc mọi tài liệu thường ngày. |
| **Technical custodian/engineering** | Triển khai trạng thái, API, DLP, phân quyền, kiểm toán, đồng bộ và retention. | Không tự thay nội dung quyết định nghiệp vụ bằng default kỹ thuật. |
| **Internal audit/governance** | Kiểm tra chất lượng phân loại và thực thi chính sách. | Phân quyền tra cứu bằng chứng; không mặc nhiên có quyền toàn bộ nội dung thô. |

Việc phân công có thể khác nhau theo tổ chức. **Data owner là vai trò quản trị nội bộ**, không tự đồng nhất với chức danh pháp lý. Khi người có trách nhiệm chưa được xác định hoặc quyền duyệt không rõ, bản ghi nên thể hiện trạng thái cần xử lý thay vì tự điền một người duyệt giả.

### Các trường hợp chuyển cấp

- Người tạo không biết nội dung có chứa dữ liệu cá nhân đặc biệt nhạy cảm hoặc secret đang hoạt động không.
- Nhãn đề xuất thấp hơn nhãn hiện tại nhưng không có đủ bằng chứng về việc giảm nhạy cảm.
- Tài liệu sẽ được công bố công khai, chia sẻ xuyên tổ chức hoặc gửi cho bên mới.
- File chứa nhiều mức nhạy cảm hoặc tập dẫn xuất ghép dữ liệu từ nhiều nguồn.
- Có bất đồng giữa người phân loại, detector tự động và chủ sở hữu dữ liệu.

## 6. Vòng đời một tài sản có mandatory label

Một thiết kế khả thi cần mô tả **trạng thái nhãn** và **các hành động được phép khi ở từng trạng thái**.

~~~mermaid
stateDiagram-v2
    [*] --> DraftUnclassified
    DraftUnclassified --> Proposed: user_selects_label
    DraftUnclassified --> ReviewRequired: material_requires_review
    Proposed --> Approved: policy_permits_confirmation
    Proposed --> ReviewRequired: approval_needed_or_conflict
    ReviewRequired --> Approved: reviewer_approves
    ReviewRequired --> ReviewRequired: more_evidence_needed
    Approved --> ReclassificationPending: content_or_context_changed
    ReclassificationPending --> Approved: new_review_completed
    Approved --> Archived: lifecycle_transition
    Archived --> Disposed: retention_completed
~~~

Các tên trạng thái là **mô hình ứng dụng minh họa**, không phải danh mục bắt buộc bởi luật hoặc nền tảng cụ thể. Một số tài sản có thể được tự động gắn nhãn nhưng vẫn đòi hỏi quyết định thủ công ở bước chia sẻ.

| Trạng thái | Ý nghĩa | Kiểm soát thông thường cần xét |
| --- | --- | --- |
| **DraftUnclassified** | Tài sản chưa được người có trách nhiệm phân loại. | Có thể lưu nháp trong vùng hạn chế; ngăn công bố/chia sẻ ngoài theo policy. |
| **Proposed** | Người tạo hoặc detector đã đề xuất nhãn. | Chưa mặc định đã được phê duyệt; kiểm tra thẩm quyền. |
| **ReviewRequired** | Cần thông tin hoặc người duyệt bổ sung. | Giữ bảo vệ tạm; chỉ cho reviewer phù hợp truy cập. |
| **Approved** | Nhãn được xác nhận theo đúng quy trình cho phiên bản và bối cảnh hiện tại. | Áp policy đọc/sửa/xuất/chia sẻ; vẫn kiểm tra authorization. |
| **ReclassificationPending** | Nội dung, nguồn, người nhận hoặc mục đích đã thay đổi. | Không dùng quyết định cũ để tự mở rộng quyền. |
| **Archived/Disposed** | Dữ liệu được lưu trữ theo lịch hoặc đã xử lý kết thúc vòng đời. | Tuân thủ retention, xóa và quyền truy cập bằng chứng còn cần thiết. |

**Nhãn và trạng thái review là hai thuộc tính khác nhau**: label = Confidential nhưng review_status = pending vẫn có thể yêu cầu bảo vệ tạm chặt hơn và không cho export. Khi file thay đổi, phải liên kết quyết định với phiên bản để không vô tình dùng lại nhãn đã duyệt cho nội dung mới.

## 7. Thiết kế UX để lựa chọn bắt buộc có chất lượng

Một giao diện chỉ hiển thị hộp chọn “Classification *” nhưng không hướng dẫn sẽ dẫn đến người dùng chọn đại nhãn dễ nhất. UX cần giúp họ **hiểu tiêu chí và hệ quả**.

### 7.1. Các yếu tố tối thiểu của giao diện

1. **Tên và mô tả dễ hiểu cho từng nhãn:** ngôn ngữ và ví dụ phù hợp với công việc người sử dụng.
2. **Câu hỏi dẫn dắt theo nội dung:** tài liệu có dữ liệu cá nhân, secret, thông tin chưa công bố, điều khoản bảo mật hay không?
3. **Bối cảnh sử dụng:** dự kiến dùng nội bộ, gửi đối tác hay công bố công khai?
4. **Lựa chọn “Tôi chưa chắc” hoặc “Yêu cầu review”:** không buộc người dùng chọn một nhãn sai khi thiếu hiểu biết.
5. **Thông báo trạng thái rõ:** phân biệt nhãn được gợi ý, nhãn đã chọn, nhãn đã được duyệt và mức bảo vệ đang có hiệu lực.
6. **Cảnh báo khi hạ nhãn:** giải thích thay đổi quyền, yêu cầu căn cứ/phê duyệt và chỉ cho phép vai trò phù hợp.
7. **Phản hồi kiểm tra tại điểm gửi/chia sẻ:** nêu lý do từ chối và bước khắc phục, không tiết lộ nội dung nhạy cảm trong lỗi.

### 7.2. Không dùng dark pattern để ép chọn nhanh

Nếu mặc định “Public” hoặc tự chọn nhãn thấp khi người dùng bỏ qua một popup, mandatory label sẽ trở thành thủ tục hình thức. Nếu tổ chức có **nhãn mặc định để bảo vệ tạm**, phải thể hiện rõ nó có phải quyết định được phê duyệt hay chưa. Một checkbox “Tôi đã đọc hướng dẫn” không thay việc xác định đúng nội dung và người có thẩm quyền.

### 7.3. Trường hợp không thể phân loại ngay

Một người vừa nhận file từ đối tác có thể không biết tài liệu thuộc mức nào. Giao diện nên cho lưu vào **vùng cách ly hoặc nháp có quyền hạn chế**, tạo nhiệm vụ cho owner, rồi ngăn các hành động có nguy cơ phơi lộ trước khi hoàn tất. Không nên tự hủy nội dung hoặc ép họ chọn Public chỉ để đóng biểu mẫu.

## 8. Chính sách mandatory label dưới dạng metadata

Để triển khai nhất quán, policy nên mô tả **áp dụng cho nhóm tài sản/hành động nào, điều kiện nhãn, người duyệt và hành vi khi thiếu hoặc xung đột**.

~~~yaml
# Ví dụ policy-as-data cho bài học; không tự chạy trên nền tảng cụ thể.
policy_id: mandatory_label_for_business_documents
policy_version: 1
owner: information_governance
supported_labels:
  - public
  - internal
  - confidential
  - restricted
protected_default_for_unclassified: pending_classification_area
scope:
  asset_types:
    - document
    - exported_dataset
    - email_attachment
required_at:
  - publish_internal
  - share_external
  - export_bulk
validation:
  must_have_approved_label: true
  label_must_match_asset_version: true
  require_owner_reference: true
  require_purpose_reference_for_sharing: true
  allow_client_supplied_label_as_final_decision: false
review:
  downgrade_requires_authorized_approval: true
  unresolved_conflict_action: hold_and_review
  unsupported_format_action: hold_and_review
  approval_scope: asset_version_and_declared_use
enforcement:
  missing_label_external_share: deny
  pending_review_external_share: deny
  approved_label: evaluate_access_and_sharing_policy
  classification_change: recheck_existing_shares
evidence:
  fields:
    - asset_ref
    - asset_version
    - actor_ref
    - previous_label
    - proposed_label
    - approved_label
    - decision_reason_code
    - policy_version
    - outcome
retention_policy_ref: approved_classification_decision_schedule
~~~

Đây là **cấu trúc minh họa**, không phải tiêu chuẩn chung hoặc file cấu hình của một hệ thống DLP có sẵn. Các trạng thái và quyết định phải được triển khai trong API, data store và hệ thống chia sẻ thật. Không nên tin giá trị “approved” chỉ do client gửi lên; backend phải xác minh bằng nguồn dữ liệu đáng tin và kiểm tra quyền.

### Mandatory nghĩa là bắt buộc kiểm tra, không bắt buộc thu thập thêm dữ liệu

Nhiều hệ thống ghi thêm rất nhiều metadata “để phòng khi cần audit”: IP, vị trí chính xác, số điện thoại người duyệt, ảnh màn hình hoặc toàn bộ nội dung tài liệu. Điều đó có thể **tạo thêm dữ liệu nhạy cảm ngoài mục đích**. Trước khi thêm trường, hãy xác định câu hỏi kiểm toán và dữ liệu tối thiểu cần để trả lời.

## 9. Mô hình bản ghi nhãn và bằng chứng quyết định

Một bản ghi phân loại có thể gồm **nhãn hiệu lực hiện tại** và **lịch sử đề xuất/phê duyệt**. Tránh gom mọi thông tin vào một cột đơn lẻ không rõ nguồn gốc.

### 9.1. Mẫu JSON cho một quyết định

~~~json
{
  "decision_ref": "class-decision-0042",
  "asset_ref": "doc-support-process-019",
  "asset_version": 7,
  "proposed_label": "confidential",
  "approved_label": "confidential",
  "review_status": "approved",
  "business_owner_ref": "support-operations",
  "decision_actor_ref": "owner-ref-18",
  "decision_at": "2026-11-30T09:00:00Z",
  "reason_code": "contains_customer_contact_data",
  "policy_ref": "mandatory_label_for_business_documents:v1",
  "scope": {
    "content_version": 7,
    "intended_use": "internal_support_workflow"
  },
  "evidence_ref": "protected-classification-audit-903"
}
~~~

Đây là dữ liệu giả, không có nghĩa một reason_code hoặc lời tự khai từ client đủ chứng minh tài liệu chứa hay không chứa dữ liệu nhạy cảm. **Asset version** giúp tránh dùng quyết định cũ cho nội dung mới; **purpose/scope** giúp phân biệt việc duyệt nhãn với quyền chia sẻ cho một bên nhận cụ thể.

### 9.2. Nhãn hiệu lực và bằng chứng lịch sử

- **Asset record:** nhãn hiện tại, trạng thái review, owner, phiên bản nội dung, policy version.
- **Decision event:** ai đề xuất/duyệt, thay đổi gì, khi nào, lý do, kết quả, tham chiếu phê duyệt.
- **Access/export event:** ai đọc/xuất/chia sẻ, đối tượng nào, mục đích, kết quả kiểm tra quyền.
- **Enforcement status:** hệ thống lưu trữ/DLP/index đã áp dụng điều kiện tương ứng chưa; có điểm chưa đồng bộ không?

Bản ghi audit về thay đổi nhãn cần có **tính toàn vẹn và quyền riêng**. Audit event không nên chứa toàn bộ nội dung tài liệu, số điện thoại khách hàng hoặc secret chỉ vì muốn lưu bằng chứng. Các mã tham chiếu vẫn có thể liên kết với người hoặc tài sản nhạy cảm, vì vậy bản ghi audit cũng cần phân loại và retention.

## 10. Kiểm tra ở backend: không chỉ dựa vào dropdown

Một dropdown bắt buộc ở giao diện là bước hướng dẫn người dùng, **không phải hàng rào bảo mật duy nhất**. Người dùng hoặc một API client khác có thể bỏ qua giao diện, gửi giá trị không hợp lệ hoặc thử cập nhật nhãn trái thẩm quyền. Các điểm kiểm tra tin cậy phải nằm tại backend và hệ thống lưu/chia sẻ tương ứng.

### 10.1. Pseudocode kiểm tra yêu cầu chia sẻ

~~~text
function authorizeShare(request, actor, now):
    asset = assetRepository.loadCurrent(request.assetRef)
    if asset is missing:
        return DENY("asset_not_found")

    if not authorization.canAccess(actor, asset, "share"):
        return DENY("not_authorized")

    classification = classificationRegistry.getCurrent(asset.id)
    if classification is missing:
        return DENY("missing_classification")

    if classification.assetVersion != asset.currentVersion:
        return DENY("stale_classification")

    if classification.reviewStatus != APPROVED:
        return DENY("classification_review_pending")

    if not policy.isAllowedLabel(classification.approvedLabel):
        return DENY("invalid_classification_label")

    if not purposePolicy.permits(
        asset, request.purposeRef, request.recipientRef, request.fieldScope
    ):
        return DENY("purpose_or_scope_not_permitted")

    if not dataPolicy.permitsExport(
        asset, request.fieldScope, request.rowScope, request.recipientRef
    ):
        return DENY("excessive_data")

    if not sharingPolicy.permits(
        classification.approvedLabel, actor, request.recipientRef, now
    ):
        return DENY("sharing_policy_denied")

    return ALLOW_WITH_AUDIT
~~~

Pseudocode chỉ mô tả **quy tắc kiểm soát**, không phải thư viện đã tồn tại. Trạng thái label Approved là **điều kiện cần trong phạm vi policy minh họa**, không đủ để được chia sẻ: vẫn phải kiểm tra người thực hiện, mục đích, bên nhận và lượng dữ liệu.

### 10.2. Chặn TOCTOU và kiểm tra phiên bản

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi file được kiểm tra nhãn, rồi thay đổi nội dung hoặc quyền trước khi thao tác chia sẻ thực sự hoàn tất. Nếu service lấy nhãn lúc 09:00 nhưng file đổi lúc 09:01, quyết định cũ có thể không còn hợp lệ.

Giải pháp tùy kiến trúc: gắn nhãn với **version/ETag hoặc content fingerprint**, kiểm tra điều kiện tại thời điểm sử dụng thích hợp, ràng buộc thao tác với snapshot đã duyệt, hoặc dùng giao dịch/khóa đồng bộ phù hợp. Với job xuất chạy bất đồng bộ, cần xác minh nhãn và phạm vi trên **phiên bản thực tế** mà job sẽ đọc, không chỉ tại lúc người dùng bấm nút.

### 10.3. Trả lỗi có ích nhưng không tiết lộ dữ liệu

API có thể trả mã như **CLASSIFICATION_REQUIRED**, **CLASSIFICATION_STALE** hoặc **CLASSIFICATION_REVIEW_PENDING**. Không nên phản hồi “từ chối vì file chứa số điện thoại X và secret Y” cho một tài khoản không có quyền xem nội dung. UI có thể hiển thị hướng xử lý, trong khi bằng chứng chi tiết chỉ được xem tại kênh được phân quyền.

## 11. Kết nối manual label và detector tự động

Phân loại thủ công và tự động có thể hỗ trợ nhau, nhưng không nên âm thầm ghi đè quyết định có thẩm quyền.

| Tình huống | Cách xử lý minh họa |
| --- | --- |
| Người tạo chọn Internal, scanner nghi có secret. | Đánh dấu xung đột, áp mức bảo vệ tạm thích hợp, chuyển review; không tự cho chia sẻ. |
| Người tạo chọn Confidential, scanner không thấy match. | Giữ nhãn đã duyệt; no-match không đủ lý do hạ mức. |
| Scanner đề xuất Confidential, owner xác định chuỗi là dữ liệu mẫu. | Có thể thay đổi theo quy trình; ghi lý do, bằng chứng tối thiểu và phạm vi quyết định. |
| File chưa được OCR hết và scanner trả no-match ở phần đã quét. | Ghi incomplete coverage, không coi đó là đề xuất Public. |
| Chủ sở hữu muốn công bố một phiên bản đã được loại thông tin nhạy cảm. | Đánh giá lại phiên bản đầu ra, người nhận, khả năng suy luận, quyền và quy trình duyệt công bố. |
| Tài liệu được ghép từ nhiều nguồn với nhãn khác nhau. | Đánh giá tác động của tập kết hợp; không dùng phép cộng điểm hoặc nhãn thấp nhất. |

**Nguyên tắc quản trị:** hệ thống tự động có thể **cảnh báo, bảo vệ tạm, tạo nhiệm vụ review**, còn quyết định cuối cùng và điều kiện hạ nhãn phụ thuộc policy. Không phải mọi cảnh báo tự động đều phải chờ con người nếu tổ chức cho phép xử lý theo quy tắc đã hiệu chuẩn, nhưng trường hợp có hậu quả cao hoặc xung đột phải có đường chuyển cấp rõ ràng.

## 12. Nội dung nhiều thành phần: attachment, dataset dẫn xuất và bản sao

### 12.1. Email và attachment

Một email có nội dung thường ngày nhưng đính kèm hồ sơ chứa thông tin cá nhân. Nếu giao diện chỉ yêu cầu chọn nhãn cho email body, yêu cầu mandatory label chưa bao phủ **gói nội dung được gửi**. Cần xác định nhãn và quyền cho từng attachment hoặc áp chính sách bảo vệ tương ứng với toàn bộ gói.

### 12.2. PDF, file scan và nội dung ẩn

Người tạo có thể không thấy comment, file nhúng, metadata, revision history, worksheet ẩn hoặc một trang PDF scan chứa dữ liệu nhạy cảm. Nhãn thủ công phải kèm hướng dẫn review **nội dung mà người nhận có thể tiếp cận**, kết hợp công cụ hỗ trợ và tình trạng thiếu bao phủ. Không tuyên bố đã kiểm tra hết khi parser/OCR thất bại.

### 12.3. Tập dữ liệu dẫn xuất

Khi join bảng khách hàng, địa chỉ và lịch sử giao dịch, output có thể nhạy cảm hơn một số nguồn. Ngược lại, báo cáo tổng hợp được thiết kế phù hợp có thể cần ít dữ liệu nhận diện hơn. **Output cần nhãn và đánh giá riêng** theo nội dung, mục đích và khả năng liên kết, không chỉ sao chép nhãn của một bảng đầu vào.

### 12.4. Backup, preview, search index và tệp xuất

Sau khi file được phân loại lại, bản chính có thể đã cập nhật nhưng **link chia sẻ cũ, tệp tải xuống, thumbnail, search index, cache, queue, snapshot hoặc backup** vẫn còn dữ liệu với quyền cũ. Không được tuyên bố “nhãn đã thực thi trên toàn hệ thống” nếu mới cập nhật metadata của file gốc.

Hệ thống cần có **data map** và quy trình đồng bộ/đối soát; một số bản sao có đặc tính không thể đổi từng phần ngay, khi đó phải áp biện pháp phù hợp về quyền, thời gian giữ và xử lý khi phục hồi.

## 13. Mandatory label và data minimization

**Phân loại không thay thế tối thiểu hóa.** File được gắn nhãn cao vẫn có thể chứa dữ liệu thừa; giảm dữ liệu trước khi lưu/chia sẻ có thể làm giảm tác động khi có sự cố.

| Chiều minimization | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Trường** | Có cần họ tên, số điện thoại, địa chỉ đầy đủ cho use case này? | Báo cáo số đơn giao đúng hạn chỉ cần tỉnh, thời gian, trạng thái. |
| **Bản ghi** | Cần toàn bộ khách hàng hay chỉ đơn thuộc nhiệm vụ? | File xuất cho một đối tác chỉ chứa các đơn được giao cho họ. |
| **Độ chi tiết** | Có thể dùng số liệu tổng hợp hoặc che một phần không? | Dashboard dùng tổng số theo nhóm, nhưng đánh giá nhóm quá nhỏ. |
| **Người nhận** | Ai thật sự được phép dùng? | Chia sẻ đúng nhóm đã duyệt thay vì cả tổ chức. |
| **Bản sao** | Có cần đính kèm file hoặc nhân bản sang công cụ khác không? | Dùng liên kết có giới hạn khi phù hợp thay cho gửi nhiều bản CSV. |
| **Thời gian** | Bao lâu cần giữ tài sản/bản sao? | Dữ liệu xuất tạm được xử lý theo lịch và mục đích đã duyệt. |

Nếu file Confidential chỉ cần một vài cột cho nhà cung cấp, không thể viện lý do “đã gắn nhãn Confidential” để gửi nguyên bảng. **Nhãn xác định yêu cầu bảo vệ; minimization xác định phạm vi dữ liệu thực sự cần.**

### Masking là kiểm soát theo điểm sử dụng

Masking số điện thoại trên UI có thể giảm thông tin người xem nhìn thấy nhưng database, API, file export hoặc log vẫn có thể giữ số đầy đủ. Phải xác định đúng nơi xử lý và liệu người nhận có nhu cầu dữ liệu đầy đủ hay không. Một nhãn nhạy cảm không tự bật masking ở mọi thành phần.

## 14. Mandatory label và retention, xóa, audit

Nhãn giúp owner hiểu dữ liệu cần bảo vệ, nhưng **không quyết định thời hạn giữ theo một con số mặc định**. Lịch retention phải theo mục đích, nghĩa vụ hợp lệ và chính sách được phê duyệt. Cần xét riêng dữ liệu gốc, bản sao, tài sản dẫn xuất, log và bằng chứng phân loại.

### 14.1. Bằng chứng nên giữ gì?

- Mã tài sản, phiên bản nội dung và loại hành động.
- Nhãn cũ, nhãn được đề xuất và nhãn đã duyệt.
- Người thực hiện, người duyệt nếu cần và thời gian.
- Mã lý do/phiên bản chính sách/phạm vi được phê duyệt.
- Kết quả kiểm tra và trạng thái đồng bộ enforcement.

Thông thường **không cần lưu nguyên tài liệu hoặc toàn bộ dữ liệu cá nhân trong audit event**. Nếu một quy trình đặc biệt yêu cầu bằng chứng nội dung, phải quản lý kho chứng cứ riêng, quyền và lịch giữ thích hợp. Audit cũng có thể chứa thông tin cá nhân liên kết với người dùng, nên phải được phân loại và tối thiểu hóa.

### 14.2. Khi dữ liệu hết hạn

Một file đã được gắn Restricted không có nghĩa phải giữ vĩnh viễn. Khi hết mục đích, phải xử lý theo lịch retention/xóa hoặc ngoại lệ hợp lệ đã được thẩm định. Bản ghi bằng chứng về việc xóa có thể cần giữ trong phạm vi riêng, nhưng không nên tái lưu nguyên file đã xóa vào audit để chứng minh thao tác.

### 14.3. Khôi phục dữ liệu

Khi backup được restore, nhãn và điều kiện truy cập hiện hành có thể khác thời điểm tạo bản sao. Cần thiết kế đối soát để **không khôi phục quyền công khai lỗi thời** và để dữ liệu đã hết hạn tiếp tục được xử lý theo chính sách. Quy trình cụ thể phụ thuộc hệ thống backup và nghĩa vụ lưu trữ.

## 15. Kiến trúc thực thi: nhãn bắt buộc từ UI đến nơi lưu

~~~mermaid
flowchart TD
    A["Người tạo tài sản / nguồn nhập"] --> B["UI hoặc API nhận nội dung"]
    B --> C["Kho phiên bản + inventory"]
    C --> D["Phân loại thủ công hoặc nhãn gợi ý"]
    D --> E{"Đủ nhãn, owner và quyền duyệt?"}
    E -- "Chưa" --> F["Vùng chờ / bảo vệ tạm + review"]
    F --> E
    E -- "Đủ" --> G["Lưu quyết định, phiên bản, lý do"]
    G --> H["Policy engine kiểm tra mục đích và hành động"]
    H --> I{"Cho phép chia sẻ / export?"}
    I -- "Không" --> J["Từ chối + audit tối thiểu"]
    I -- "Có" --> K["Áp quyền, DLP, scope và điều kiện lưu"]
    K --> L["Document store / API / đối tác"]
    L --> M["Đối soát index, bản sao, retention"]
    M --> N["Theo dõi thay đổi và rà soát"]
    N --> C
~~~

Điểm lưu ý khi hiện thực:

1. **Backend là nguồn quyết định:** nhãn hiển thị ở UI không đủ; kiểm tra nhãn/version/approval ở hệ thống tin cậy.
2. **Điểm thực thi nhất quán:** không chỉ chặn nút Share trên web; endpoint trực tiếp, batch job, API tích hợp và công cụ export cũng phải tuân policy.
3. **Truyền nhãn có kiểm chứng:** khi chuyển sang hệ thống khác, ghi lại ánh xạ nhãn và trạng thái đồng bộ; không mặc định bên nhận hiểu cùng taxonomy.
4. **Không mở quyền khi có lỗi:** nếu service phân loại không khả dụng, xác định chế độ dự phòng theo policy; với hành động nhạy cảm, thường cần giữ giới hạn hoặc chuyển hàng đợi.
5. **Không để task chờ vô thời hạn:** có owner, SLA nội bộ, thông báo và đường xử lý hợp lệ để tránh người dùng tìm cách vượt kiểm soát.
6. **Bảo vệ log và dữ liệu trung gian:** metadata classification và decision audit cũng phải có quyền, retention, không nhân bản nội dung thô.

## 16. Ngoại lệ, hạ nhãn và xung đột

Mandatory label không có nghĩa là **mọi yêu cầu ngoại lệ đều bị cấm**. Trong thực tế có thể có tài liệu chưa đủ ngữ cảnh, nhu cầu khẩn cấp hoặc hệ thống cũ chưa hỗ trợ nhãn. Tuy nhiên, ngoại lệ phải có **phạm vi và người chịu trách nhiệm**, không biến thành cửa bỏ qua chính sách lâu dài.

### Mẫu quyết định ngoại lệ

~~~yaml
# Mẫu minh họa; một ngoại lệ không tự cấp quyền xử lý dữ liệu.
exception_ref: class-exception-002
asset_ref: project-document-018
asset_version: 4
requested_action: limited_internal_access
reason_code: urgent_business_continuity_review
requested_by_ref: staff-ref-204
approved_by_ref: authorized-owner-ref-016
scope:
  recipients:
    - approved-incident-response-group
  purpose_ref: incident_response
  allowed_fields: minimum_required
expires_at: "2026-12-02T00:00:00Z"
temporary_protection_ref: confidential_pending_review
audit_ref: class-audit-exception-117
review_required_after: true
~~~

Giá trị trên hoàn toàn giả định. Có thể **không được cho phép ngoại lệ** đối với một số trường hợp theo chính sách hoặc quy định áp dụng; không dùng YAML này để vượt nghĩa vụ. Ngoại lệ phải kiểm tra **thẩm quyền, thời hạn, người nhận, mục đích và phạm vi dữ liệu**, có audit và cơ chế hết hạn.

### Hạ nhãn cần đánh giá gì?

1. Nội dung ở phiên bản mới có thực sự đã được loại thông tin cần bảo vệ cao hơn không?
2. Có thông tin suy ra từ metadata, bản scan, attachment hoặc việc ghép nguồn không?
3. Bên nhận dự kiến là ai? Nhãn thấp hơn có kéo theo mở quyền hay công bố không?
4. Bản sao cũ có chứa nội dung nhạy cảm chưa được loại và vẫn chia sẻ không?
5. Ai được phép duyệt downgrade và bằng chứng quyết định được giữ ra sao?

**Không tự động hạ nhãn chỉ vì detector không phát hiện match**, hoặc vì người dùng sửa tên file thành “public”. Mọi hành động mở rộng quyền phải được đánh giá theo điều kiện thật của nội dung và mục đích.

## 17. Kiểm thử và tiêu chí nghiệm thu

Một yêu cầu Mandatory label tốt phải có **ca kiểm thử ở cả UI, API, job bất đồng bộ, kênh chia sẻ và bản sao**, không chỉ một màn hình form validation.

| Ca kiểm thử | Dữ liệu/điều kiện giả | Kỳ vọng |
| --- | --- | --- |
| **Thiếu nhãn ở UI** | Người dùng bấm Share khi file chưa phân loại. | Không chia sẻ; hiển thị yêu cầu phân loại/review rõ ràng. |
| **Bỏ qua UI** | Gọi API export trực tiếp không có classification hợp lệ. | Backend từ chối với mã lỗi phù hợp. |
| **Nhãn giả mạo** | Client gửi approved_label = public không có sự kiện phê duyệt. | Không được chấp nhận như quyết định có thẩm quyền. |
| **Nhãn stale** | Nội dung file đổi sau khi được duyệt. | Chặn hành động rủi ro hoặc kiểm tra lại theo policy. |
| **Đổi nhãn trái quyền** | Tài khoản không phải owner/reviewer yêu cầu hạ Confidential xuống Public. | Bị từ chối; không thay enforcement. |
| **Nội dung nhạy cảm hơn nhãn** | Scanner tìm thấy secret giả trong file Internal. | Kích hoạt review/bảo vệ tạm; không tự công bố. |
| **Attachment khác mức** | Email thường ngày đính kèm file Restricted giả. | Kiểm tra cả attachment và toàn gói chia sẻ. |
| **Export thừa dữ liệu** | File Confidential có thêm trường ngoài mục đích đối tác. | Từ chối/giảm trường và bản ghi; nhãn không thay minimization. |
| **Job chạy trễ** | Thay nội dung giữa lúc yêu cầu export và lúc job đọc file. | Kiểm tra phiên bản nội dung/nhãn tại điểm phù hợp, không dùng stale approval. |
| **Policy engine lỗi** | Registry không khả dụng trong lúc gửi ra ngoài. | Không tự coi Public; áp hành vi dự phòng theo policy. |
| **Search/index/copy không đồng bộ** | Nhãn được nâng nhưng preview hoặc link cũ vẫn công khai. | Phát hiện mismatch và kiểm soát đường truy cập thật. |
| **Audit leak** | File thử có chuỗi đánh dấu nhạy cảm. | Log/ticket không chứa nguyên dữ liệu ngoài phạm vi được phép. |
| **Retention/restore** | Phục hồi bản backup cũ có quyền chia sẻ rộng. | Rà soát quyền/nhãn và lịch xử lý theo chính sách hiện hành. |
| **Ngoại lệ hết hạn** | Quyền tạm đã đến hạn. | Không còn được dùng để chia sẻ; có bằng chứng đóng ngoại lệ. |

### Kịch bản Gherkin minh họa

~~~gherkin
Feature: Mandatory classification before external sharing

  Scenario: Deny external sharing of an unclassified draft
    Given a document exists in protected draft state
    And the document has no approved classification for its current version
    When an authenticated user requests external sharing
    Then the service denies the sharing request
    And no external recipient receives the document
    And an audit event records the reason code without document contents

  Scenario: Content changes after classification approval
    Given document version 5 has an approved label
    And the document is updated to version 6
    When an export job attempts to read version 6
    Then the job must not reuse version 5 approval as valid for version 6
    And it requests reclassification or follows approved version policy

  Scenario: Approved label is not sufficient without purpose
    Given a document has an approved Confidential label
    And the recipient is not permitted for the declared purpose
    When the user requests a bulk export
    Then the service denies the export
~~~

Đây là **acceptance criteria**, không phải bằng chứng kiểm thử đã chạy. Việc đồng bộ trạng thái ở storage, DLP và bên nhận thật phải được kiểm tra bằng công cụ thích hợp trong giai đoạn triển khai.

## 18. Tình huống thực hành: phân loại thủ công cho bộ tài liệu hỗ trợ

**Bối cảnh.** Một nhóm hỗ trợ khách hàng đang chuẩn bị gửi tài liệu cho đối tác giao vận. Trong một thư mục có:

- **A – Quy trình phối hợp thông thường:** mô tả các bước và tên vai trò, chưa được phê duyệt công bố.
- **B – CSV giao nhận:** mã đơn, tên người nhận, điện thoại, địa chỉ và tình trạng giao.
- **C – Hướng dẫn tích hợp:** có chuỗi giống API key, chưa xác định là ví dụ hay khóa còn hiệu lực.
- **D – Báo cáo tỷ lệ giao đúng hạn:** tổng hợp theo tỉnh/tháng; một nhóm có rất ít bản ghi.
- **E – Email giới thiệu gói tài liệu:** nội dung thường ngày, dự kiến đính kèm A–D.

Ứng dụng lưu trữ cho phép nhân viên chọn Public/Internal/Confidential/Restricted trước khi gửi. Người gửi muốn chọn **Internal cho cả thư mục** để thao tác nhanh. Một detector chỉ đọc file text và trả “không thấy match” với C vì file chứa đoạn cấu hình đã được nhúng trong hình; D không có tên khách hàng nên được gợi ý Public.

### Yêu cầu

1. Vì sao chọn một nhãn Internal cho cả thư mục có thể **không đáp ứng** chính sách phân loại?
2. Phân tích nhãn/trạng thái review tạm cho từng tài sản; chỉ ra trường hợp chưa đủ căn cứ để kết luận.
3. Đề xuất các **điểm mandatory** từ lúc file được tạo cho tới khi gửi email và xuất CSV, bao gồm kiểm tra ở backend.
4. Xác định cách phân quyền: người tạo file, owner, reviewer, security và custodian phải chịu trách nhiệm gì?
5. Với B, đề xuất giảm trường/bản ghi trước khi gửi cho đối tác; giải thích vì sao gắn nhãn Confidential vẫn chưa đủ.
6. Với C, thiết kế đường xử lý tín hiệu secret khả nghi mà không ghi raw key vào ticket.
7. Với D, làm rõ vì sao không có định danh trực tiếp chưa đủ để tự gắn Public.
8. Xác định dữ liệu audit tối thiểu cho quyết định nâng/hạ nhãn, export và yêu cầu chia sẻ.
9. Nêu **năm ca kiểm thử** cần thực hiện, bao gồm phiên bản, attachment, API bỏ qua UI, log và backup.

### Hướng giải tham khảo

| Tài sản | Đánh giá sơ bộ | Hành động phù hợp |
| --- | --- | --- |
| **A** | Có thể phù hợp Internal nếu không chứa thông tin nhạy cảm cao hơn. | Owner xác nhận nhãn và xem phiên bản chia sẻ cho đối tác có cần phê duyệt riêng không. |
| **B** | Có thông tin liên hệ và địa chỉ của nhiều người, khả năng tác động cao hơn. | Đánh giá nhãn bảo vệ phù hợp; chỉ gửi đơn/trường đối tác thật sự cần và giới hạn bên nhận. |
| **C** | Có khả năng chứa secret, scan chưa bao phủ hình nhúng. | Giữ bảo vệ tạm, chuyển security/reviewer xác minh; xử lý secret nếu cần, không mở quyền chia sẻ. |
| **D** | Báo cáo tổng hợp có thể ít nhạy cảm hơn dữ liệu gốc nhưng nhóm nhỏ có nguy cơ suy luận. | Xem mức chi tiết, bộ lọc và quyền công bố trước khi quyết định nhãn. |
| **E** | Nội dung email riêng chưa chắc nhạy cảm, nhưng gói gửi bao gồm A–D. | Chính sách chia sẻ phải xét attachment, người nhận và quyết định cho toàn bộ gói. |

Quy trình nên cho người dùng lưu nháp trong vùng có quyền giới hạn, nhưng **không phát tán tài sản chưa phân loại/duyệt đầy đủ**. Trước khi xuất B, API phải kiểm tra quyền, nhãn hợp lệ cho phiên bản, mục đích, người nhận, trường và bản ghi. Với C, kết quả “no match” khi hình nhúng không được quét **không phải lý do hạ mức bảo vệ**.

### Gợi ý thiết kế bài nộp

Người học có thể lập bảng gồm: **asset_id, owner, current_version, proposed_label, approved_label, review_status, allowed_purpose, sharing_recipients, minimization_fields, controls, retention_ref, review_reason**. Với mỗi tài sản, ghi rõ dữ liệu nào còn thiếu để ra quyết định. Tránh đưa tên/địa chỉ khách hàng thật vào bài tập hoặc audit.

## 19. Chỉ số vận hành và dấu hiệu chính sách bị vô hiệu hóa

Một hệ thống mandatory label có thể đạt **100% file có trường label không rỗng** nhưng vẫn kém hiệu quả nếu mọi người chọn mức thấp nhất hoặc policy không chặn export. Vì vậy nên đo cả **chất lượng quyết định và hiệu quả thực thi**.

| Chỉ số | Cách diễn giải |
| --- | --- |
| Tỷ lệ tài sản không có nhãn hợp lệ theo điểm kiểm soát. | Cho biết còn bao nhiêu tài sản cần phân loại trước hành động quy định. |
| Tỷ lệ nhãn chỉ là default chưa được xác nhận. | Phát hiện việc dùng mặc định thay cho quyết định có trách nhiệm. |
| Tỷ lệ reviewer thay đổi nhãn của người tạo. | Gợi ý vấn đề hướng dẫn hoặc tiêu chí phân loại; cần xem nguyên nhân. |
| Số lần cố chia sẻ/export bị chặn vì thiếu hoặc stale label. | Đo enforcement, nhưng không đồng nghĩa mọi lỗi nhãn đã được phát hiện. |
| Tỷ lệ giảm nhãn có phê duyệt và bằng chứng hợp lệ. | Theo dõi rủi ro mở rộng quyền không phù hợp. |
| Số trường hợp nhãn trong catalog lệch quyền/DLP thực tế. | Đo lỗ hổng đồng bộ giữa metadata và control. |
| Thời gian chờ review và số yêu cầu bị kẹt. | Phát hiện điểm nghẽn có thể khiến người dùng tìm đường vượt quy trình. |
| Tỷ lệ tài sản có owner, mục đích và retention ref. | Đánh giá độ hoàn chỉnh của hồ sơ quản trị. |
| Số bản sao/export mất nhãn hoặc thiếu lịch xử lý. | Phát hiện nơi policy chưa theo tài sản qua vòng đời. |

**Không dùng KPI đơn lẻ để kết luận tuân thủ pháp luật hay an toàn.** Cần kiểm tra mẫu thực tế, đường dữ liệu, ngoại lệ và hiệu quả control, nhất là tài sản nhạy cảm hoặc thường xuyên được chia sẻ.

## 20. Những lỗi phổ biến và cách sửa

| Sai lầm | Tác động | Cách cải thiện |
| --- | --- | --- |
| Nhãn không rỗng = đã phân loại xong. | Default hoặc nhãn giả mạo được chấp nhận không qua review. | Xác minh trạng thái, thẩm quyền, phiên bản và policy. |
| Bắt buộc chọn Public/Internal để lưu mọi bản nháp. | Người dùng chọn bừa để qua cửa kiểm tra. | Cho trạng thái chưa phân loại có bảo vệ tạm và điểm chặn rõ. |
| Kiểm tra chỉ ở UI. | API trực tiếp, batch export hoặc tích hợp khác bỏ qua. | Thực thi backend và kiểm tra từng kênh xử lý. |
| Đặt nhãn một lần rồi không đánh giá lại. | Nội dung mới/attachment làm mức nhạy cảm thay đổi. | Gắn quyết định với version và trigger reclassification. |
| Tự hạ nhãn khi detector không thấy match. | False negative hoặc scan thiếu dẫn đến mở quyền. | Kiểm soát downgrade và giữ bảo vệ tạm. |
| Xem nhãn là quyền chia sẻ. | Người không đúng nhiệm vụ vẫn có thể truy cập. | Kết hợp authentication, authorization, purpose và scope. |
| Nhãn cao cho phép giữ nhiều dữ liệu. | Dữ liệu thừa tăng tác động nếu bị lộ. | Minimization cho trường, bản ghi, người nhận và retention. |
| Chỉ gắn nhãn file gốc. | Export, preview, backup và search có thể mất kiểm soát. | Data map và đối soát policy trên bản sao. |
| Ghi toàn bộ tài liệu vào audit để chứng minh nhãn. | Tạo thêm kho dữ liệu nhạy cảm. | Ghi bằng chứng tối thiểu và bảo vệ riêng audit. |
| Không có đường xử lý “chưa biết”. | Người tạo bị ép đoán nhãn. | Cho trạng thái review rõ, owner và SLA giải quyết. |
| Ngoại lệ không có hạn hoặc người duyệt. | Đường vượt kiểm soát tồn tại lâu dài. | Phạm vi, thời hạn, thẩm quyền, audit và rà soát. |
| Xem nhãn Restricted là được giữ mãi. | Trái nguyên tắc giới hạn mục đích và lưu giữ. | Retention/xóa theo nghĩa vụ và mục đích riêng. |

## 21. Checklist trước khi triển khai mandatory label

1. **Phạm vi đã rõ chưa?** Tài sản nào và hành động nào bắt buộc có nhãn?
2. **Taxonomy và tiêu chí có được phê duyệt chưa?** Public/Internal/Confidential/Restricted có định nghĩa và ví dụ phù hợp không?
3. **Có phân biệt default, đề xuất và approved không?** Trạng thái chưa phân loại có bảo vệ tạm không?
4. **Ai quyết định?** Người tạo, owner, reviewer, security/privacy và custodian có thẩm quyền rõ không?
5. **UX có hướng dẫn thực chất không?** Có ví dụ, trường hợp “không chắc” và phản hồi khi bị chặn không?
6. **Backend có kiểm tra độc lập không?** Không tin nhãn và approval do client tự đưa vào?
7. **Version và TOCTOU có được xử lý không?** File thay đổi có kích hoạt review và kiểm tra lại ở điểm xuất/chia sẻ không?
8. **Attachment và dữ liệu dẫn xuất có được bao quát không?** Có đánh giá nhãn theo đúng nội dung và aggregate impact không?
9. **Nhãn đã gắn với control chưa?** Quyền đọc/sửa, DLP, export, người nhận, masking và chia sẻ có thực thi đúng không?
10. **Mục đích và minimization có được kiểm tra riêng không?** Không dựa vào nhãn để gửi dữ liệu thừa hoặc mở rộng sử dụng?
11. **Log, cache, backup và test đã được bảo vệ chưa?** Các bản sao có nhãn, quyền và retention phù hợp không?
12. **Hạ nhãn và ngoại lệ có kiểm soát không?** Có người duyệt, lý do, phạm vi, hạn và dấu vết không?
13. **Có kiểm thử đường vòng không?** API, batch job, link cũ, phiên bản mới và lỗi service phân loại đã được thử chưa?
14. **Có đo chất lượng không?** Ngoài tỷ lệ label không rỗng, đã theo dõi mismatch, override, thời gian review và export bị chặn?
15. **Vòng đời đã rõ chưa?** Khi dữ liệu hết mục đích, có xử lý bản gốc, dẫn xuất, audit và backup theo lịch được duyệt không?

**Mandatory label chỉ hiệu quả khi tổ chức yêu cầu một quyết định phân loại có căn cứ tại đúng thời điểm và thực thi được hậu quả của quyết định đó.** Một nhãn hợp lệ phải gắn với **tài sản và phiên bản cụ thể, chủ thể chịu trách nhiệm, mục đích sử dụng, phạm vi chia sẻ và kiểm soát trên các hệ thống liên quan**. Khi có bảo vệ tạm cho tài sản chưa rõ mức, quy trình review minh bạch, validation ở backend, dữ liệu tối thiểu và retention/xóa phù hợp, phân loại thủ công mới trở thành một phần đáng tin của quản trị và bảo vệ dữ liệu xuyên suốt vòng đời.
