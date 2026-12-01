# Identity data

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **identity data (dữ liệu định danh)** và phân biệt định danh trực tiếp, gián tiếp, định danh tài khoản, dữ liệu xác minh danh tính, dữ liệu xác thực và dữ liệu sinh trắc học.
- Nhận ra rủi ro **liên kết nhiều thuộc tính để xác định một người**, kể cả khi từng thuộc tính riêng lẻ có vẻ không nhạy cảm.
- Phân loại identity data theo **loại dữ liệu, ngữ cảnh, mục đích, khả năng liên kết, mức độ tác động** và chính sách áp dụng.
- Thiết kế luồng kiểm kê, thu thập tối thiểu, kiểm soát truy cập, masking, redaction, tokenization/pseudonymization, retention và xóa.
- Phát hiện dữ liệu định danh bị nhân bản vào log, bản sao, dữ liệu kiểm thử, báo cáo, bộ máy tìm kiếm và hệ thống AI/RAG.
- Kiểm tra chính sách bằng các ca được phép/bị từ chối, xử lý dữ liệu chưa được phân loại và đánh giá rủi ro tái định danh.

Bài thuộc chương **Nhóm dữ liệu** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ, rồi bảo vệ toàn bộ vòng đời.

## 1. Identity data là gì?

**Identity data** là tập thông tin có thể dùng để **nhận biết, phân biệt, xác minh, liên hệ hoặc liên kết** một cá nhân với hồ sơ, tài khoản, giao dịch hay hoạt động. Dữ liệu có thể định danh trực tiếp một người, hoặc chỉ có ý nghĩa định danh khi kết hợp với thông tin khác.

Ví dụ:

- Họ tên đầy đủ kèm một số định danh, giấy tờ hoặc địa chỉ có thể cho phép xác định một người cụ thể.
- Mã người dùng (`user_id`), cookie đăng nhập hoặc mã thiết bị có thể liên kết một loạt hành vi đến một tài khoản, dù không chứa tên hiển thị.
- Địa chỉ IP, vị trí, thời điểm truy cập hoặc đặc điểm thiết bị có thể trở thành dữ liệu liên quan đến cá nhân khi kết hợp với nhật ký và bảng liên kết.
- Ảnh giấy tờ tùy thân có thể chứa đồng thời tên, ảnh chân dung, số giấy tờ, ngày sinh, địa chỉ và metadata.
- Mẫu sinh trắc học được dùng để nhận dạng hoặc xác thực có thể có rủi ro riêng vì khó thay đổi đặc điểm cơ thể nếu bị lộ.

**Dữ liệu cá nhân**, **identity data** và **dữ liệu nhạy cảm** là những khái niệm có liên hệ nhưng không hoàn toàn đồng nghĩa. Một dữ liệu định danh có thể là dữ liệu cá nhân; mức bảo vệ và điều kiện xử lý cụ thể còn phụ thuộc ngữ cảnh, mục đích, khả năng liên kết, nguy cơ gây hại và quy định pháp luật áp dụng. Không tự coi toàn bộ identity data thuộc cùng một nhãn, cũng không hạ thấp rủi ro chỉ vì một giá trị không có tên người.

### Ba câu hỏi nền tảng

1. Dữ liệu có thể **nhận ra ai** khi đứng một mình hoặc kết hợp với nguồn thông tin hợp lý có sẵn?
2. Dữ liệu giúp **xác minh/chiếm quyền** danh tính hay chỉ là khóa tham chiếu? Có hậu quả gì nếu bị lộ hoặc sửa?
3. Nghiệp vụ có **thực sự cần thu thập, giữ và chia sẻ** toàn bộ dữ liệu này cho mục đích đã phê duyệt không?

Trả lời ba câu hỏi giúp chọn biện pháp bảo vệ và phạm vi xử lý phù hợp, thay vì phân loại theo tên cột hoặc đuôi file.

## 2. Các nhóm identity data thường gặp

| Nhóm | Ví dụ | Vai trò và rủi ro điển hình |
| --- | --- | --- |
| **Định danh trực tiếp** | Họ tên kết hợp ngữ cảnh, số giấy tờ định danh, số hộ chiếu, mã định danh có gắn một người | Có thể nhận ra hoặc tra cứu cá nhân trực tiếp; bị lộ có thể dẫn đến giả mạo hoặc xâm phạm riêng tư |
| **Thông tin liên hệ** | Email cá nhân, số điện thoại, địa chỉ giao nhận, tài khoản liên hệ | Cho phép liên lạc/nhắm mục tiêu và liên kết với tài khoản, giao dịch |
| **Định danh tài khoản** | `account_id`, `user_id`, mã khách hàng, số hồ sơ | Có thể là định danh gián tiếp nếu tổ chức có bảng ánh xạ tới cá nhân |
| **Định danh trực tuyến** | Cookie ID, advertising ID, device ID, địa chỉ IP, session ID | Có thể liên kết hoạt động trong hoặc giữa các dịch vụ; session ID có thể là bí mật xác thực |
| **Dữ liệu xác minh danh tính** | Ảnh chụp giấy tờ, kết quả đối chiếu, selfie dùng cho kiểm tra | Chứa nhiều thuộc tính; có thể bị sao chép hoặc dùng sai mục đích |
| **Sinh trắc học** | Mẫu khuôn mặt, vân tay, giọng nói dùng để nhận dạng/xác thực | Rủi ro nếu bị lộ/tái sử dụng; mức bảo vệ phụ thuộc cách xử lý và pháp luật |
| **Dữ liệu xác thực và khôi phục** | Mật khẩu, hash mật khẩu, token, khóa đăng nhập, mã OTP, recovery code | Có thể cho phép truy cập hoặc chiếm quyền tài khoản; cần quản trị như credential/secret |
| **Thuộc tính bổ trợ nhận dạng** | Ngày sinh, giới tính khi được ghi nhận, vị trí, nghề nghiệp, lịch sử giao dịch | Có thể làm tăng khả năng tái định danh khi kết hợp với dữ liệu khác |
| **Dữ liệu quan hệ** | Mã hộ gia đình, người đại diện, quan hệ nhân sự, nhóm sử dụng chung | Có thể tiết lộ hoặc suy ra danh tính của nhiều người |
| **Bản dẫn xuất** | OCR giấy tờ, bản tóm tắt hồ sơ, kết quả matching, embedding, search index | Vẫn có thể tiết lộ thông tin hoặc liên kết về nguồn, dù định dạng thay đổi |

Tên nhóm ở đây phục vụ **kiểm kê kỹ thuật và học tập**; một dữ liệu có thể thuộc nhiều nhóm. Ví dụ số điện thoại là thông tin liên hệ, nhưng trong một số hệ thống đồng thời là định danh đăng nhập và đầu vào khôi phục tài khoản.

### Đừng nhầm định danh với bí mật xác thực

`user_id` thường chỉ là khóa tham chiếu; bản thân nó không nhất thiết cho phép đăng nhập. Ngược lại `session_token` hoặc `api_key` có thể đóng vai trò **thông tin chứng thực**: nếu bị lộ, người khác có thể sử dụng quyền của chủ tài khoản hoặc dịch vụ trong một số điều kiện.

Vì vậy, phải quản lý **cả hai** lớp rủi ro: liên kết tới cá nhân và khả năng chiếm quyền. Một token không chứa tên cá nhân vẫn phải được bảo vệ như secret; một user ID không phải secret vẫn có thể là dữ liệu liên quan đến cá nhân khi liên kết với hành vi hoặc hồ sơ.

## 3. Định danh trực tiếp, gián tiếp và khả năng tái định danh

Một thuộc tính không trực tiếp tiết lộ tên người vẫn có thể cho phép xác định hoặc phân biệt người đó nếu có khả năng **liên kết với bảng tham chiếu, nhiều sự kiện hoặc dữ liệu bên ngoài**.

Ví dụ hệ thống ghi:

```text
visitor_id: V-EXAMPLE-8F42
visited_at: 2026-11-30T09:05:00+07:00
city: Example City
page: /support/identity-verification
```

`visitor_id` không phải họ tên; tuy nhiên nếu bảng account mapping liên kết nó tới một khách hàng, hoặc nhiều sự kiện được gom lại thành một hồ sơ hành vi, dữ liệu có thể trở thành thông tin liên quan đến cá nhân. Bỏ cột `name` khỏi bảng không đủ bảo đảm ẩn danh.

### Ba mức nhận diện thực tế

- **Định danh trực tiếp:** một giá trị hoặc tổ hợp nhỏ thông tin cho phép nhận ra một người với nguồn đối chiếu sẵn có.
- **Định danh gián tiếp/liên kết:** mã giả, cookie, thiết bị hoặc đặc điểm có thể nối các sự kiện thành hồ sơ; bảng ánh xạ hoặc thông tin phụ trợ có thể tìm ra người.
- **Thông tin đã được tổng hợp/ẩn danh hóa phù hợp:** kết quả được thiết kế nhằm không còn khả năng nhận dạng cá nhân theo ngữ cảnh và các phương tiện hợp lý có thể sử dụng; vẫn cần đánh giá nguy cơ nhóm nhỏ, suy luận và liên kết ngược.

**Pseudonymization (giả danh hóa)** thay định danh bằng mã, nhưng **không tự động tạo dữ liệu ẩn danh**. Nếu khóa ánh xạ còn tồn tại, dữ liệu vẫn có khả năng liên kết. Cần bảo vệ khóa ánh xạ tách biệt, hạn chế truy cập, giới hạn mục đích và retention.

### Rủi ro qua tổ hợp thuộc tính

Giả sử một báo cáo chia sẻ dữ liệu không có tên hay số điện thoại nhưng giữ **ngày sinh, mã bưu chính, thời điểm giao dịch chính xác và cửa hàng**. Những thuộc tính có vẻ không trực tiếp định danh có thể trở nên hiếm khi kết hợp. Nếu bên nhận có thông tin giao dịch bổ sung, một cá nhân có thể bị xác định.

Không thể kết luận “đã ẩn danh” chỉ dựa vào việc loại bỏ ba cột cố định. Cần đánh giá:

1. Những nguồn đối chiếu có thể tiếp cận, bao gồm bảng ánh xạ nội bộ và dữ liệu có thể được bên nhận nắm giữ.
2. Tính hiếm của tổ hợp thuộc tính, kích thước nhóm và độ chi tiết không gian/thời gian.
3. Quyền/khả năng kết hợp dữ liệu qua các hệ thống, đối tác hoặc thời điểm.
4. Khả năng suy luận lại người hoặc thông tin nhạy cảm từ kết quả tổng hợp.
5. Khả năng trạng thái ẩn danh suy yếu khi có dữ liệu mới trong tương lai.

Không có phương pháp khử định danh duy nhất phù hợp mọi trường hợp. Đánh giá phải gắn với mục đích, tập dữ liệu, đối tượng nhận và mức rủi ro được chấp nhận.

## 4. Nhận diện identity data trong dữ liệu có cấu trúc và phi cấu trúc

Identity data không chỉ nằm trong bảng `customers`. Nó thường xuất hiện ở những nơi hệ thống không gắn nhãn sẵn.

| Nguồn | Ví dụ dữ liệu định danh ẩn | Cách kiểm kê/phát hiện |
| --- | --- | --- |
| Bảng quan hệ, NoSQL | `full_name`, `phone`, `identity_number`, khóa tham chiếu | Data dictionary, schema, lineage, sample giả/được phép kiểm tra |
| Form và API | Request body, query string, header, response JSON | Xem schema, field allowlist, contract tests |
| Email/chat/ticket | Thân thư, chữ ký, tin nhắn trích dẫn, file đính kèm | Parser, phát hiện entity, nhận diện attachment |
| PDF/DOCX/spreadsheet | Văn bản, bảng, comment, metadata, file nhúng | Trích xuất nhiều lớp; kiểm tra các trang scan |
| Ảnh và bản scan | Họ tên, ảnh, giấy tờ, mã QR, metadata ảnh | OCR, kiểm tra metadata và rà soát độ tin cậy |
| Audio/video | Lời nói, phụ đề, thông tin nhận dạng trong khung hình | ASR, kiểm tra transcript/video với quyền hợp lệ |
| Log/trace/error report | URL, token, cookie, payload, exception message | Kiểm tra template log, pipeline sanitizer và bản sao |
| Analytics/telemetry | User ID, device ID, IP, event properties | Audit SDK và data flow tới nhà cung cấp |
| AI/RAG | Prompt, OCR output, chunk, embedding, summary, cache | Liên kết nguồn, nhãn, quyền và nơi lưu dẫn xuất |
| Backup/test/archive | Bản sao của những nguồn trên | Kiểm tra nơi lưu, quyền, thời hạn và quy trình phục hồi/xóa |

### Bộ phát hiện chỉ là một nguồn tín hiệu

Có thể kết hợp regex, bộ kiểm tra định dạng, từ điển thuật ngữ, NER, nhận diện bí mật, OCR và phân loại ngữ cảnh. Nhưng:

- Một dãy số phù hợp định dạng giấy tờ có thể là dữ liệu giả hoặc mã không liên quan.
- Dữ liệu thật có thể có dấu cách, ký tự OCR sai, cách viết rút gọn hoặc thiếu cấu trúc.
- Họ tên phổ biến không tự đủ để xác định một cá nhân; kết hợp với địa chỉ, thời điểm, số hồ sơ có thể thay đổi đánh giá.
- Một ảnh scan không OCR được **không có nghĩa** không chứa identity data.
- Dữ liệu định danh trong log có thể xuất hiện ở một trường mới sau khi nâng cấp SDK hoặc đổi cấu trúc API.

Khi phân loại tự động có độ tin cậy thấp, đưa vào trạng thái `REVIEW_REQUIRED` và giới hạn việc xuất/chia sẻ theo chính sách. Không tự gắn nhãn `PUBLIC` chỉ vì bộ quét không phát hiện kết quả.

## 5. Phân loại mức bảo vệ cho identity data

**Nhóm dữ liệu** và **nhãn bảo mật** là hai trục khác nhau. “Identity data” mô tả **nội dung/khả năng nhận dạng**; nhãn `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` chỉ là ví dụ mức bảo vệ do tổ chức định nghĩa.

| Loại/hoàn cảnh | Phân tích rủi ro | Biện pháp thường cần xem xét |
| --- | --- | --- |
| Tên người liên hệ đã được công bố hợp lệ trong danh bạ công khai | Có thể được dùng công khai trong đúng phạm vi đã phê duyệt; không vì vậy có quyền tái sử dụng vô hạn | Quản lý mục đích, nguồn công bố và tính cập nhật |
| Email/số điện thoại khách hàng trong ticket | Có thể định danh/liên hệ cá nhân và liên kết hồ sơ | Giới hạn theo nhiệm vụ, không gửi vượt mục đích, masking khi hiển thị |
| Mã tài khoản trong log cùng nhiều sự kiện | Có thể liên kết hành vi dù không có tên | Giới hạn truy cập log, thời gian giữ và khả năng tra ngược |
| Ảnh giấy tờ định danh có số giấy tờ, chân dung và địa chỉ | Có nguy cơ cao nếu lộ và bị sử dụng sai | Quyền theo hồ sơ, masking/redaction, giới hạn download/export |
| Sinh trắc học dùng nhận dạng/xác thực | Có rủi ro độc đáo do mẫu nhận dạng liên quan đặc điểm cơ thể | Đánh giá mục đích và nghĩa vụ riêng, bảo vệ mẫu/template, hạn chế tái sử dụng |
| Token phiên và recovery code | Có thể cho phép truy cập tài khoản hoặc khôi phục quyền | Bảo vệ secret, không ghi log, vòng đời/ngắt hiệu lực phù hợp |
| Dữ liệu được tổng hợp từ hàng nghìn hồ sơ | Có thể giảm khả năng nhận dạng nếu thiết kế đúng; nhóm nhỏ vẫn gây suy luận | Kiểm tra re-identification, hạn chế mức chi tiết và quyền xuất |

Nhãn cuối cùng phải dựa trên **chính sách tổ chức và đánh giá tình huống**, không lấy bảng này làm quy tắc pháp lý. Khi một tài liệu có nhiều phần, nếu xuất nguyên file thì kiểm soát theo phần nhạy cảm nhất mà bên nhận có thể tiếp cận; khi tạo **bản redaction an toàn**, có thể đánh giá và cấp nhãn riêng cho bản dẫn xuất sau kiểm tra.

### Nền tảng bảo mật: tính bí mật, toàn vẹn, sẵn sàng

Identity data cần quan tâm:

- **Confidentiality:** rò rỉ dẫn tới xâm phạm riêng tư, quấy rối, giả mạo hoặc chiếm quyền tài khoản.
- **Integrity:** gán nhầm một giấy tờ cho tài khoản khác, sửa tên/thuộc tính, hoặc mapping sai có thể khiến xử lý yêu cầu sai người.
- **Availability:** khi không thể xác minh danh tính, quy trình hỗ trợ/giao dịch có thể bị đình trệ; mức quan trọng phụ thuộc nghiệp vụ.

Không nên chỉ tập trung mã hóa dữ liệu mà bỏ qua **ghép sai danh tính** và quy trình sửa/đối soát. Dữ liệu định danh chính xác nhưng được gửi sai người vẫn là vấn đề chia sẻ; dữ liệu được giữ bí mật nhưng **sai chủ thể** cũng có thể gây thiệt hại.

## 6. Data inventory cho identity data

Để áp dụng phân loại và tối thiểu hóa, trước tiên phải biết **dữ liệu định danh nào tồn tại và được xử lý ở đâu**. Mỗi tài sản nên có owner, mục đích và các liên kết đến activity, hệ thống, bên nhận và vòng đời.

| Nhóm metadata | Trường gợi ý | Ý nghĩa |
| --- | --- | --- |
| Định danh tài sản | `asset_id`, `asset_type`, `owner_team` | Truy vết dữ liệu qua hệ thống |
| Hoạt động/mục đích | `activity_id`, `allowed_purposes`, `prohibited_reuses` | Ngăn sử dụng sai mục đích |
| Chủ thể dữ liệu | `data_subject_categories` | Khách hàng, nhân viên, đối tác, người liên quan |
| Danh mục | `identity_categories`, `required_fields`, `optional_fields` | Xác định trường cần và trường dư |
| Nhãn | `classification`, `classification_status`, `risk_reason` | Áp kiểm soát phù hợp mức rủi ro |
| Nguồn và bản sao | `source_system`, `source_of_truth`, `derived_assets` | Tìm cả OCR, cache, log, chỉ mục và bản test |
| Truy cập/chia sẻ | `roles`, `tenant_scope`, `recipient_categories`, `processors` | Kiểm soát người nhận và quyền theo hồ sơ |
| Biến đổi | `masking_rules`, `tokenization_ref`, `redaction_ref` | Xác định bản nào còn dữ liệu gốc |
| Vòng đời | `retention_policy_ref`, `deletion_trigger`, `deletion_targets` | Thực hiện hạn chế lưu và xóa |
| Kiểm chứng | `evidence_ref`, `last_reviewed`, `policy_version` | Rà soát khi thay đổi hệ thống |

**Không đưa số giấy tờ, token hoặc mật khẩu thật vào metadata inventory.** Inventory cần mô tả **loại trường** và liên kết tới nguồn được phân quyền. Có thể sử dụng dữ liệu giả trong ví dụ và kiểm thử.

### Mẫu bản ghi YAML giả lập

Ví dụ quản trị sau không phải cấu hình chuẩn của một sản phẩm DLP/IAM; các giá trị và tên hệ thống được dựng để minh họa:

```yaml
asset_id: IDENTITY-SUPPORT-ATTACHMENT-01
asset_name: support-identity-verification-document
owner_team: customer-support-platform
activity_id: ACT-VERIFY-CASE-IDENTITY
source_system: customer-support-portal

data_subject_categories: [customers]
identity_categories:
  - identity_document_image
  - direct_identifier
  - portrait_image
  - extracted_identity_text
required_for_purpose:
  - fields_needed_for_verification
  - case_reference
prohibited_reuses:
  - advertising
  - general_model_training
  - unrelated_staff_monitoring

classification:
  level: RESTRICTED
  status: REVIEW_REQUIRED
  reason: "document_with_multiple_direct_identifiers"

processing:
  purpose: verify_case_request
  permitted_actions: [ingest, verify, masked_view, approved_delete]
  external_processor: "OCR-VENDOR-REVIEW-PENDING"
  subprocessor_review: required
  allowed_regions_ref: "REGION-POLICY-REVIEW-PENDING"

access:
  tenant_isolation: true
  assigned_case_required: true
  roles_for_original: [authorized_identity_reviewer]
  default_view: masked
  original_export: separate_approval_required
  audit_payload: forbidden

derived_assets:
  - ocr_text
  - preview_image
  - search_index_if_approved
  - cache
  - backups_per_policy

retention:
  policy_ref: "SUPPORT-IDENTITY-RETENTION"
  end_trigger: "case_resolution_subject_to_policy"
  deletion_targets:
    - original_attachment
    - extracted_text
    - preview
    - cache
    - index
    - processor_copies_per_agreement

review:
  owner_role: privacy-and-data-governance
  status: PENDING
  evidence_ref: null
```

Các giá trị `REVIEW_REQUIRED`, `OCR-VENDOR-REVIEW-PENDING`, `PENDING` nhắc rằng hồ sơ **chưa đủ điều kiện phê duyệt**. Đừng hiểu `permitted_actions` hoặc `original_export` là hệ thống đã thực sự cưỡng chế quyền; phải liên kết với cấu hình, code, contract tests và quy trình xét duyệt. `retention.policy_ref` chỉ tham chiếu chính sách, không mặc định một số ngày.

## 7. Data map: từ thu thập tới bản dẫn xuất

Một trường identity data có thể đi qua nhiều luồng. Cần ghi **điểm nhập**, **điểm xuất**, **người nhận**, **mục đích**, **loại dữ liệu thực gửi** và những bản sao được tạo ra. Các luồng thường bị bỏ sót là log, email thông báo, backup, môi trường test và công cụ AI.

```mermaid
flowchart LR
  USER["Khách hàng"] -->|Biểu mẫu / file scan| PORTAL["Cổng tiếp nhận"]
  PORTAL -->|Tài liệu gốc| STORE["Kho attachment bảo vệ"]
  PORTAL -->|Thông tin ticket tối thiểu| CASE["Ticket service"]
  STORE -->|Chỉ khi được duyệt| OCR["Processor OCR"]
  OCR -->|Văn bản trích xuất| VERIFY["Dịch vụ xác minh"]
  VERIFY -->|Trạng thái| CASE
  CASE -->|Bản masked| AGENT["Nhân viên được phân công"]
  CASE -->|Kết quả tối thiểu| PARTNER["Bên nhận hợp lệ"]
  VERIFY -. "Audit metadata" .-> AUDIT["Audit / monitoring"]
  STORE -. "Backup" .-> BACKUP["Kho phục hồi"]
  CASE -->|Đúng retention| DELETE["Xóa / hạn chế theo chính sách"]
  STORE --> DELETE
  OCR --> DELETE
  AUDIT --> DELETE
  BACKUP --> DELETE
```

Trong sơ đồ, việc gửi scan tới OCR là **điểm xuất dữ liệu** sang bên nhận khác, cần xác minh vai trò processor, subprocessor, nơi xử lý, chính sách sử dụng dữ liệu và việc lưu/xóa. Kết quả OCR cũng có thể có mức nhạy cảm tương tự ảnh nguồn. Khi chỉ cần gửi “đã xác minh”, tránh xuất cả ảnh và văn bản định danh.

Một hệ thống có thể lưu cả `identity_document_image`, `ocr_text`, `portrait_crop`, `search_index` và `case_summary`. Những tài sản này cần **liên kết nguồn gốc và nhãn**, để yêu cầu thu hồi quyền, thay đổi chính sách hoặc xóa không chỉ tác động vào bản gốc.

## 8. Purpose limitation: xác định mục đích xử lý identity data

Trước khi thu thập hoặc dùng identity data, định nghĩa **mục đích đủ cụ thể** và quyền sử dụng tương ứng.

| Hoạt động | Identity data có thể cần | Dữ liệu nên tránh nếu không có lý do rõ |
| --- | --- | --- |
| Đăng ký tài khoản | Định danh tài khoản, kênh liên hệ cần cho dịch vụ | Bản scan giấy tờ chỉ để tạo một tài khoản cơ bản nếu không thực sự cần |
| Gửi thông báo trạng thái đơn | Địa chỉ gửi thông báo và mã/trạng thái cần hiển thị | Toàn bộ hồ sơ, số giấy tờ, lịch sử hỗ trợ |
| Xác minh yêu cầu nhạy cảm | Thông tin dùng để đối chiếu đúng chủ thể theo quy trình | Thu thập trọn bộ dữ liệu nếu chỉ cần một kết quả có xác minh |
| Hỗ trợ khách hàng | Mã ticket, thông tin liên hệ tối thiểu, trạng thái xử lý | Bản identity document gốc ở mọi bước hỗ trợ |
| Phân tích hiệu quả dịch vụ | Số lượng, tỷ lệ, chỉ số tổng hợp | Danh sách định danh đầy đủ không cần cho thống kê |
| Marketing | Dữ liệu liên hệ trong phạm vi được phép, đúng lựa chọn và điều kiện áp dụng | Mượn thông tin giấy tờ/hồ sơ xác minh hoặc log để nhắm mục tiêu |
| Phát hiện gian lận | Tín hiệu được đánh giá cần thiết theo chính sách/rủi ro | Thu thập vô hạn mọi thiết bị, vị trí, danh tính không có phạm vi |
| Kiểm thử phần mềm | Dữ liệu giả với cấu trúc và bất biến đủ kiểm tra | Sao chép production chứa định danh thật chỉ vì thuận tiện |

Một trường có thể cần thiết cho **activity A** nhưng không phù hợp với **activity B**. Việc người dùng đã cung cấp email để nhận xác nhận giao dịch không tự động cho phép dùng email đó cho hoạt động tiếp thị. Điều kiện cho phép xử lý cần được đánh giá theo quy định và ngữ cảnh thực tế.

**Không xem “purpose” do client tự gửi là bằng chứng quyền sử dụng.** Hệ thống cần gắn purpose với activity/workflow đã duyệt, vai trò, người được phân công và điều kiện thực thi; yêu cầu mục đích mới phải qua rà soát.

## 9. Data minimization: giảm đúng dữ liệu tại từng giai đoạn

Nguyên tắc tối thiểu hóa yêu cầu **chỉ thu thập, xử lý, sử dụng, chia sẻ và lưu giữ dữ liệu cần thiết cho mục đích hợp lệ đã xác định**. Quyền bảo vệ tốt không thể bù đắp hoàn toàn việc thu thập một file hoặc thuộc tính vốn không cần thiết.

### Thu thập

- Thiết kế biểu mẫu theo mục đích và nhóm người dùng; chỉ yêu cầu các trường thật sự cần.
- Khi có thể, **dùng kết quả xác minh** thay vì luôn lưu bản scan giấy tờ.
- Không yêu cầu ảnh giấy tờ, giọng nói hay thông tin sinh trắc học chỉ vì API hỗ trợ tải lên.
- Giới hạn kích thước, định dạng, số lượng file, vùng cần OCR và phạm vi trường được xử lý.
- Giải thích mục đích và việc chia sẻ với bên xử lý theo điều kiện áp dụng.

### Lưu trữ và xử lý

- Phân tách dữ liệu liên hệ, hồ sơ xác minh và dữ liệu nghiệp vụ khi điều đó giúp kiểm soát quyền.
- Ưu tiên **tham chiếu tới tài sản gốc** thay vì sao chép nguyên bản đến mỗi microservice.
- Bảo vệ khóa ánh xạ nếu dùng mã giả; không đặt khóa ánh xạ cùng quyền với bảng dữ liệu giả danh.
- Hạn chế quá trình tự tạo bản trích xuất, thumbnail, preview, cache không có vòng đời.
- Kiểm soát dữ liệu tạm của OCR/ASR, hệ thống tìm kiếm và hàng đợi lỗi.

### Hiển thị, xuất và chia sẻ

- Dùng **field allowlist** ở backend; không trả toàn bộ hồ sơ rồi chỉ ẩn trường bằng frontend.
- Chỉ hiển thị phần cần cho nhiệm vụ: ví dụ trạng thái đã xác minh thay cho số giấy tờ.
- Phân biệt quyền `read_masked` với quyền `read_original`, `download` và `export_original`.
- Với đối tác, gửi đúng kết quả/trường mà hợp đồng và mục đích cho phép.
- Không gửi toàn bộ document/CSV sang BI khi chỉ cần số liệu tổng hợp.

### Kết thúc mục đích

- Xác định sự kiện đóng hồ sơ và chính sách lưu cho từng loại dữ liệu/bản sao.
- Xóa file tạm, trích xuất, cache, bản sao processor và bản dẫn xuất theo phạm vi/nghĩa vụ.
- Hạn chế dữ liệu còn phải giữ vì nghĩa vụ khác; không tiếp tục dùng cho mục đích đã hoàn tất.
- Lưu bằng chứng về thao tác xóa và ngoại lệ nhưng không chép nguyên identity data vào audit.

## 10. Masking, redaction, pseudonymization và tokenization

Những kỹ thuật này **khác nhau về tác động tới dữ liệu gốc**, vì vậy không thể dùng thay thế tùy ý.

| Kỹ thuật | Ý nghĩa thực tế | Ví dụ giả lập | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Masking** | Che một phần hoặc toàn bộ giá trị khi hiển thị | `***-***-1234` | Bản gốc có thể vẫn tồn tại ở backend, log, response khác |
| **Redaction** | Loại bỏ nội dung khỏi **bản được chia sẻ** | PDF xóa hẳn vùng số giấy tờ và text layer | Che bằng hình chữ nhật lên PDF không đủ nếu vẫn copy được chữ |
| **Pseudonymization** | Thay định danh bằng mã, giữ khả năng tái liên kết có kiểm soát | `customer_42` → `PSEUDO-8F42` | Còn bảng ánh xạ hoặc khả năng liên kết khác nên chưa chắc ẩn danh |
| **Tokenization** | Thay giá trị bằng token và lưu mapping trong dịch vụ/vault | Thay số định danh bằng token nghiệp vụ | Token và vault cần phân quyền, kiểm soát purpose, retention |
| **Hashing** | Chuyển dữ liệu thành giá trị băm một chiều nếu triển khai đúng | `HMAC(identity, secret_key)` | Hash dữ liệu ít entropy có thể bị dò đoán; hash không tự ẩn danh |
| **Aggregation** | Tổng hợp dữ liệu thành số liệu nhóm | Số ticket theo tuần | Nhóm quá nhỏ hoặc kết hợp nhiều thống kê vẫn có thể gây suy luận |

### Khi nào nên dùng kỹ thuật nào?

- **Nhân viên hỗ trợ xem hồ sơ:** thường chỉ cần masking hoặc một kết quả xác minh đã giảm dữ liệu; hệ thống nguồn vẫn cần bảo vệ bản gốc.
- **Gửi tài liệu cho bên nhận không cần số giấy tờ:** tạo bản **redaction thật**, kiểm tra lớp ẩn và chỉ chia sẻ bản xuất sau phê duyệt.
- **Phân tích xu hướng theo khách hàng mà hạn chế định danh trực tiếp:** cân nhắc mã giả và kiểm soát bảng mapping; đánh giá liệu việc liên kết dài hạn có thật cần.
- **Đối chiếu giá trị từ nhiều nguồn mà không muốn phát tán raw identifier:** tokenization hoặc phép đối chiếu bảo mật phù hợp có thể giảm phơi lộ nhưng vẫn phải phân tích nguy cơ liên kết và quyền dùng.
- **Test dữ liệu:** ưu tiên tạo dữ liệu giả hoàn toàn; việc masking một số trường không tự bảo đảm bản production đã trở thành synthetic hoặc anonymous.

Không nên dùng **mã hóa** thay cho minimization. Dữ liệu đã mã hóa vẫn được giải mã ở điểm sử dụng, và bên nhận có quyền giải mã vẫn có thể nhận dữ liệu vượt mục đích. Cần bảo vệ cả **đường đi dữ liệu** lẫn người nhận và vòng đời.

## 11. Access control theo tài sản, hành động và mục đích

Nhãn `RESTRICTED` hoặc tên nhóm “identity data” chỉ là thuộc tính đầu vào. Quyền truy cập phải kiểm tra **ai, tài sản nào, hành động gì, trong ngữ cảnh nào và cho mục đích nào**.

```text
Decision = Policy(
    subject, resource, classification,
    action, relationship, tenant,
    approved_purpose, context
)
```

Ví dụ đối với ảnh giấy tờ của ticket:

| Subject/action | Quyết định minh họa | Lý do |
| --- | --- | --- |
| Nhân viên được phân công xem trạng thái xác minh | `ALLOW` | Cần trạng thái phục vụ nghiệp vụ, đúng ticket/tenant |
| Nhân viên được phân công xem trường định danh đã che | `ALLOW_MASKED` nếu workflow cho phép | Chỉ hiện những phần cần thiết |
| Nhân viên cùng vai trò nhưng không phụ trách ticket đọc ảnh | `DENY` | Thiếu quan hệ nghiệp vụ |
| Người rà soát danh tính có quyền xem bản gốc | `ALLOW` có điều kiện | Có thể cần xác thực bổ sung và mục đích đúng quy trình |
| Người được phép xem masked tải file gốc từ object URL | `DENY` | Quyền xem bị che không đồng nghĩa quyền tải bản gốc |
| Job BI xuất bản scan sang báo cáo tổng hợp | `DENY` | Dữ liệu không cần cho mục đích thống kê |
| Service AI gửi ảnh ra ngoài theo tích hợp chưa duyệt | `DENY/REVIEW` | Chưa xác minh bên nhận, mục đích, kiểm soát và retention |

Đây là chính sách ví dụ; quyền và điều kiện cụ thể phải được định nghĩa bởi owner có thẩm quyền. **Phải kiểm tra tại backend, nơi phục vụ dữ liệu và tại điểm xuất**, không chỉ ẩn nút trên giao diện. Khi cấp URL tạm cho tài sản, cần giới hạn scope, thời hạn, người nhận và khả năng thu hồi theo chính sách.

### Pseudocode cho API xem identity data

```python
# Mã giả: mô tả thứ tự kiểm tra, không phải mã production.
def get_identity_view(subject, case_id, requested_view, purpose):
    case = cases.load_authoritative(case_id)
    if case is None or not subject.authenticated:
        return "DENY"

    if subject.tenant_id != case.tenant_id:
        return "DENY"

    if not purpose_registry.is_allowed(case.activity_id, purpose):
        return "DENY"

    if not case_assignments.has_valid_relationship(subject.id, case_id):
        return "DENY"

    asset = identity_assets.load_metadata(case.identity_asset_id)
    if asset is None or asset.classification_status != "CLASSIFIED":
        return "REVIEW_REQUIRED"

    if requested_view == "masked":
        if access_policy.allows(subject, asset, "read_masked", purpose):
            return identity_service.make_masked_view(asset)
        return "DENY"

    if requested_view == "original":
        if access_policy.allows(subject, asset, "read_original", purpose):
            return identity_service.fetch_authorized_original(asset)
        return "DENY"

    return "DENY"
```

Trong triển khai thật cần kiểm tra khả năng thay đổi quyền trong lúc xử lý, giới hạn response, chống IDOR/BOLA, audit metadata, ngăn cache cross-user và bảo vệ việc trả lỗi. Trường `purpose` do client gửi phải được đối chiếu với **workflow thực tế**; không cho tự khai mục đích hợp lệ rồi bỏ qua chính sách.

## 12. Retention và xóa identity data theo vòng đời

Identity data không nên được lưu vĩnh viễn chỉ vì “sẽ có ích sau này”. Thời hạn giữ tùy **mục đích, nghĩa vụ hợp lệ, rủi ro và chính sách được phê duyệt**, không suy từ nhãn đơn lẻ.

Một bản ghi retention cần thể hiện:

1. **Activity/purpose:** vì sao thu thập và dùng dữ liệu?
2. **Sự kiện bắt đầu tính:** nhận yêu cầu, hoàn tất xác minh, đóng ticket hoặc mốc khác được quy định.
3. **Loại dữ liệu:** số định danh, file gốc, kết quả xác minh, OCR text, audit metadata, mapping token...
4. **Thời hạn/điều kiện:** tham chiếu chính sách và ngoại lệ được phép; tránh tự đặt số ngày.
5. **Đích và bản dẫn xuất:** API, SaaS, object storage, backup, cache, search index, log, bản xuất trên thiết bị.
6. **Trách nhiệm:** data owner, processor, subprocessor, người vận hành xóa và người xác minh.
7. **Bằng chứng:** tác vụ xử lý, kết quả, ngoại lệ, giới hạn kỹ thuật và lịch kiểm tra lại.

### Đồ thị xóa minh họa

```mermaid
flowchart TD
  A["Yêu cầu kết thúc/xóa dữ liệu theo chính sách"] --> B["Xác định asset và activity liên quan"]
  B --> C["Kiểm tra nghĩa vụ giữ/ngoại lệ hợp lệ"]
  C --> D["Xóa hoặc hạn chế bản gốc"]
  D --> E["OCR, preview, summary, cache, search index"]
  D --> F["Processor/subprocessor copies"]
  D --> G["Log và backup theo quy tắc riêng"]
  E --> H["Kiểm tra kết quả và truy vết"]
  F --> H
  G --> H
  H --> I["Đóng yêu cầu theo phạm vi đã xác minh"]
```

Nếu backup không hỗ trợ xóa ngay từng bản ghi, cần ghi chính xác **phạm vi xóa đã thực hiện, chính sách xóa theo chu kỳ, bảo vệ quyền truy cập và quy trình xử lý sau restore**. Không hứa “đã xóa mọi bản sao” khi còn dữ liệu tồn tại theo ngoại lệ hoặc giới hạn đã được phê duyệt.

Trường hợp **xóa nhầm mapping định danh** có thể làm hệ thống mất khả năng đối soát hợp lệ. Vì vậy, cần hiểu quan hệ giữa các khóa, giao dịch và nghĩa vụ còn hiệu lực trước khi thiết kế xóa; minimization là giảm dư thừa có căn cứ, không xóa ngẫu nhiên những trường ít được hiển thị.

## 13. Log, backup, test và bản sao: nơi identity data dễ bị bỏ sót

### Log và telemetry

Identity data có thể lọt vào:

- URL path/query, request body, response, header, cookie hoặc access token.
- Exception message, stack trace, HTTP client debug log.
- Analytics event, trace attribute, crash report hoặc session replay.
- Hàng đợi retry/dead-letter, bản dump lỗi, file tạm phục vụ chẩn đoán.

Ưu tiên ghi **mã tương quan, loại hành động, trạng thái, thời điểm, mã lỗi và quyết định policy**. Nếu cần định danh tương quan, cân nhắc mã giả có quản lý khóa/đường ánh xạ; không dùng raw số giấy tờ làm khóa log. Bộ lọc phải đặt **trước khi dữ liệu đi tới collector**, vì che dữ liệu trong UI monitoring không xóa được dữ liệu raw đã gửi.

### Backup và restore

Backup chứa bản gốc hoặc bảng ánh xạ cũng là tài sản cần phân loại. Quyền restore, export và chia sẻ backup phải được hạn chế theo nhiệm vụ, mã hóa và kiểm thử khôi phục phù hợp. Khi dữ liệu bị xóa, ngăn việc restore đưa lại bản đã bị xóa/hạn chế vào sản xuất mà không áp quy trình xử lý liên quan.

### Môi trường kiểm thử

Để kiểm tra chức năng định danh, nên tạo **danh tính giả, số định danh giả có định dạng được hệ thống hỗ trợ, tài liệu giả và ảnh minh họa không thuộc người thật**. Không lấy một tập sản xuất rồi chỉ thay tên hiển thị nếu email, địa chỉ, lịch sử giao dịch, metadata và bảng mapping vẫn có thể liên kết tới cá nhân.

Nếu một trường hợp đặc biệt cần dùng dữ liệu thật, phải đánh giá riêng mục đích, quyền, mức biến đổi, đối tượng nhận, thời gian tồn tại, log, backup và khả năng tái định danh; không tự coi môi trường staging là phạm vi nội bộ an toàn tương đương production.

### Processor và subprocessor

Dịch vụ OCR, nhận diện tài liệu, gửi email, analytics, monitoring và lưu trữ có thể nhận identity data trong những activity cụ thể. Cần ghi nhận **loại dữ liệu thực nhận, mục đích, địa điểm xử lý, quyền nhân viên hỗ trợ, subprocessors, retention, xóa/trả và các bằng chứng**. Nếu provider dùng dữ liệu cho mục đích riêng, vai trò và điều kiện cho hoạt động đó phải được đánh giá, không mặc định chỉ là processor.

## 14. Identity data trong AI, OCR và RAG

Tài liệu định danh có thể đi từ ảnh tới OCR text, từ text tới embedding, rồi tới chunk tìm kiếm hoặc summary. Những bản dẫn xuất này có thể vẫn tiết lộ danh tính. Việc dữ liệu đã được biến đổi thành vector hoặc tóm tắt **không đồng nghĩa được ẩn danh hóa**.

### Những điểm kiểm soát thiết yếu

1. **Trước khi gọi model/provider:** xác định activity và purpose được duyệt, quyền truy cập nguồn, nhãn và bên nhận; loại dữ liệu không cần hoặc bí mật truy cập.
2. **Trong request:** chỉ gửi trang/trường cần xử lý, dùng redaction phù hợp nếu tác vụ vẫn khả thi, không đưa toàn bộ kho danh tính vào ngữ cảnh.
3. **Tại provider:** xác minh điều kiện sử dụng đầu vào/đầu ra, retention, subprocessors, nơi xử lý và các tùy chọn training/logging.
4. **Khi tạo dẫn xuất:** giữ `source_asset_id`, `classification`, `tenant_id`, quyền, purpose và version/retention trên chunk/summary khi cần.
5. **Khi retrieval:** lọc quyền tài liệu trước khi lấy chunk vào prompt; không dựa vào lời nhắc “đừng tiết lộ”.
6. **Khi nguồn đổi hoặc xóa:** cập nhật/xóa những bản dẫn xuất và cache liên quan theo chính sách.

### Tình huống minh họa

Nhân viên hỗ trợ hỏi chatbot: “Hồ sơ `CASE-123` đã được xác minh chưa?”. Nếu nhân viên thuộc đúng tenant và được phân công, hệ thống có thể trả **trạng thái xác minh**. Không cần đưa tên đầy đủ, ảnh giấy tờ và OCR text vào prompt nếu các trường đó không phục vụ câu hỏi.

Nếu một nhân viên khác không có quyền truy cập `CASE-123` đặt cùng câu hỏi, chatbot phải từ chối hoặc không tiết lộ thông tin ngoài quyền, kể cả khi vector search khớp chính xác. Nếu chunk chứa thông tin định danh nhưng thiếu metadata quyền, phải hạn chế truy xuất và đưa vào review thay vì tự coi chunk được phép.

### Nguy cơ kết hợp dữ liệu trong mô hình phân tích

Việc kết hợp nhiều dấu hiệu như vị trí, thời gian, tần suất truy cập và device ID có thể tái tạo đường đi hay hành vi của một người. Một mô hình có thể tạo ra dự đoán về một cá nhân ngay cả khi input thiếu tên. Khi lập activity mới cho phân tích, phải xem lại **khả năng tái định danh hoặc suy luận**, phạm vi sử dụng, quyền đối tượng liên quan và yêu cầu đánh giá tác động khi phù hợp.

## 15. Quy trình phân loại và kiểm soát identity data

Một pipeline có thể tổ chức theo các bước sau:

```mermaid
flowchart TD
  A["Kiểm kê nguồn và mục đích"] --> B["Phát hiện loại identity data"]
  B --> C["Đánh giá khả năng liên kết, ngữ cảnh và tác động"]
  C --> D{"Đủ tin cậy để gắn nhãn?"}
  D -- "Không" --> E["REVIEW_REQUIRED, giới hạn truy cập"]
  D -- "Có" --> F["Ghi nhãn và provenance"]
  E --> F
  F --> G["Gắn policy theo purpose, action, tenant, role"]
  G --> H["Giảm dữ liệu, masking/redaction trước điểm xuất"]
  H --> I["Gắn retention, bản sao và đường xóa"]
  I --> J["Audit, test, rà soát khi thay đổi"]
```

**Lưu ý:** đường từ `REVIEW_REQUIRED` tới gắn nhãn cần đi qua đánh giá của người/cơ chế có thẩm quyền và đủ bằng chứng. Sơ đồ rút gọn không hàm ý hệ thống tự động phê duyệt một dữ liệu chưa được xác minh.

### Các trigger rà soát lại

- Thêm trường `phone`, `national_id`, ảnh selfie hoặc ID từ nhà cung cấp mới.
- Sử dụng email/ticket cho marketing hoặc purpose khác với khi thu thập.
- Bắt đầu cho phép export CSV, thêm consumer của event, triển khai analytics SDK hoặc AI.
- Thay đổi hệ thống xác minh, OCR provider, subprocessor hoặc vùng lưu/xử lý.
- Đổi cách tạo pseudonym/token, nơi lưu mapping hoặc quyền người dùng.
- Thay đổi retention, backup, môi trường test hoặc phát hiện identity data trong log.
- Một tập dữ liệu trước đây được coi đã ẩn danh nay có thể liên kết với nguồn mới.

Mỗi thay đổi cần đánh giá impact lên **nhãn, quyền, dữ liệu tối thiểu, bên nhận và vòng đời**. Không chờ tới kỳ kiểm toán mới điều chỉnh một đường dữ liệu đã vượt phạm vi.

## 16. Kiểm thử với dữ liệu định danh giả lập

Nên tạo tập test gồm thông tin giả, định dạng lỗi, dữ liệu cấu trúc/phi cấu trúc, tài liệu có nhiều mức nhạy cảm và các trường hợp liên kết gián tiếp.

| Tình huống | Kỳ vọng |
| --- | --- |
| Bảng khách hàng có tên, email, số liên hệ và mã hồ sơ | Nhận diện danh mục identity data, gắn owner, purpose, quyền và retention |
| Chỉ có `user_id` nhưng bảng mapping nội bộ còn tồn tại | Đánh giá tính liên kết, không tự tuyên bố dữ liệu ẩn danh |
| API trả full `customer` trong khi UI chỉ cần trạng thái | Backend field allowlist loại bỏ trường dư; contract test phát hiện sai lệch |
| Nhân viên được phân công xem bản masking | `ALLOW_MASKED` theo policy, không tiết lộ raw ở response khác |
| Cùng người cố tải ảnh giấy tờ gốc khi thiếu quyền export | `DENY`, kể cả qua object URL trực tiếp |
| Người đúng vai trò nhưng thuộc tenant khác | `DENY` theo tenant/quan hệ hồ sơ |
| PDF scan có text layer nhạy cảm bên dưới hình chữ nhật che | Redaction test phát hiện phần văn bản có thể khôi phục |
| OCR lỗi hoặc tài liệu chưa parse được | `REVIEW_REQUIRED`, không tự gắn nhãn thấp |
| Log chứa token và request body giả lập | Bộ lọc loại bỏ secret và dữ liệu định danh dư trước monitoring |
| Event chỉ cần trạng thái nhưng gửi thêm số giấy tờ | Payload/schema check chặn hoặc loại trường không cần |
| Bản test thay tên nhưng còn bảng mapping chính xác | Phát hiện rủi ro tái định danh; yêu cầu synthetic data/biện pháp phù hợp |
| RAG truy xuất chunk thuộc hồ sơ ngoài quyền | Chunk không được đưa vào prompt, câu trả lời hoặc citation |
| Đã xóa bản gốc nhưng OCR text còn ở cache/index | Test vòng đời phát hiện sai lệch và xử lý bản dẫn xuất |
| Processor mới nhận identity data khi chưa được duyệt | Luồng egress bị chặn/chờ review theo chính sách |
| Dùng định danh liên hệ cho mục đích mới | Cần đánh giá purpose và điều kiện xử lý riêng trước khi triển khai |

Bộ kiểm thử phải gồm **test dương** để bảo đảm nghiệp vụ hợp lệ vẫn hoạt động: gửi thông báo đúng người nhận với trường tối thiểu, xác minh hồ sơ cho người được ủy quyền, hoặc xuất số liệu tổng hợp không làm lộ cá nhân. Chỉ kiểm tra các đường bị từ chối không đủ để đánh giá chất lượng vận hành.

### Chỉ số chất lượng chính sách

- Tỷ lệ tài sản identity data có owner, loại dữ liệu, nhãn, purpose và retention.
- Tỷ lệ luồng export/API/log thực thi minimization và phân quyền theo resource/action.
- Số trường dư bị loại khỏi response, event và báo cáo sau rà soát.
- Tỷ lệ tài sản có liên kết tới bản OCR, index, backup, processor và đường xóa.
- Số lần phát hiện dữ liệu định danh/secret trong log hoặc môi trường test.
- Thời gian xử lý `REVIEW_REQUIRED` và cập nhật policy khi schema hoặc vendor thay đổi.
- Độ chính xác/độ bao phủ của bộ phát hiện theo nguồn và ngôn ngữ; theo dõi đặc biệt việc bỏ lọt các trường nhạy cảm.

Không tối ưu một con số tổng duy nhất. Ví dụ bộ phát hiện đạt accuracy cao trên tập nhiều tài liệu công khai vẫn có thể bỏ lọt một tỷ lệ đáng lo ngại trong ảnh giấy tờ scan.

## 17. Những sai lầm thường gặp

1. **Chỉ tìm tên hoặc số giấy tờ trong một bảng:** bỏ qua user ID, cookie, device ID, bảng mapping, OCR, log và dữ liệu dẫn xuất.
2. **Gọi mọi giá trị đã thay tên là anonymous:** mã giả có thể tái liên kết hoặc kết hợp với nguồn ngoài.
3. **Đồng nhất identifier với credential:** để lộ session token vì nghĩ đó chỉ là ID, hoặc gán mọi user ID là secret mà không xét chức năng.
4. **Phân loại theo tên cột mà không xem ngữ cảnh:** một chuỗi số giống số định danh có thể là mã giả; dữ liệu thực lại có thể nằm trong câu tự do.
5. **Thu thập giấy tờ chỉ vì có khả năng:** không chứng minh vì sao cần bản scan, dù chỉ cần trạng thái xác minh.
6. **Masking ở frontend:** API, log, cache hoặc endpoint download vẫn trả dữ liệu gốc.
7. **Redaction bằng hình chữ nhật:** text layer, comment, metadata hoặc ảnh nhúng vẫn chứa thông tin cần loại bỏ.
8. **Sao chép production sang test:** thay tên hiển thị nhưng giữ email, địa chỉ và bảng mapping có thể xác định người.
9. **Dùng dữ liệu định danh cho mục đích mới mà không review:** quyền đọc cho hỗ trợ không tự cho phép marketing hoặc training.
10. **Không tính bản sao:** bản scan bị xóa nhưng OCR text, thumbnail, chunk, log hoặc backup vẫn lưu.
11. **Tin rằng mã hóa giải quyết toàn bộ:** dữ liệu được gửi đúng TLS nhưng sai bên nhận hoặc vượt mục đích vẫn là vấn đề.
12. **Tự đặt retention từ nhãn:** dữ liệu nhạy cảm phải được bảo vệ mạnh, nhưng thời hạn lưu cần theo mục đích/nghĩa vụ.
13. **Để người dùng tự khai nhãn/tenant/purpose:** attacker có thể gửi metadata giả nếu server không kiểm chứng.
14. **Không kiểm tra cập nhật và xóa mapping:** khóa định danh và mã giả có thể tồn tại lâu hơn mục đích, tạo khả năng tái liên kết ngoài dự kiến.

## 18. Bài thực hành tổng hợp

Một công ty vận hành cổng hỗ trợ với những tài sản sau:

- **A — `account_id` và email khách hàng:** dùng để xác thực tài khoản và liên lạc khi xử lý ticket.
- **B — Ảnh giấy tờ định danh:** chỉ nhận khi cần đối chiếu trong một số yêu cầu nhạy cảm.
- **C — Bản OCR:** được tạo bởi dịch vụ bên ngoài, chứa tên và số giấy tờ trong văn bản.
- **D — Event analytics:** lưu `user_id`, device ID, thời gian, trang được xem và hành động.
- **E — Dashboard hỗ trợ:** quản lý chỉ cần số lượng ticket được giải quyết.
- **F — Log lỗi và bản sao staging:** hiện chứa request body, token và một phần dữ liệu khách hàng.
- **G — RAG index:** lưu chunk tóm tắt ticket nhưng chưa có nhãn hoặc metadata tenant.

**Yêu cầu:**

1. Phân loại từng tài sản theo nhóm identity data và rủi ro liên kết/chiếm quyền; giải thích vì sao những trường không có tên người vẫn cần đánh giá.
2. Xác định activity, purpose, data owner, điểm nhập/xuất và các bên nhận liên quan; nêu trường nào không cần chuyển sang dashboard E.
3. Đề xuất nơi đặt masking/redaction, phân quyền đọc gốc, quyền export, kiểm soát log và chính sách dữ liệu test.
4. Thiết kế luồng xử lý khi B hết nhu cầu: loại dữ liệu, processor, OCR text, preview, cache, RAG, backup và bằng chứng.
5. Xây dựng hai test được phép và bốn test phải từ chối/phát hiện lỗi.

### Gợi ý đáp án

| Tài sản | Đánh giá | Biện pháp ưu tiên |
| --- | --- | --- |
| **A** | Email là thông tin liên hệ; `account_id` có thể liên kết tới một cá nhân | Chỉ dùng trong workflow đã duyệt, phân quyền theo tenant và quan hệ |
| **B** | Giấy tờ định danh nhiều trường nhạy cảm, có rủi ro giả mạo | Chỉ thu khi cần; giới hạn bản gốc, masking cho người hỗ trợ, retention rõ |
| **C** | OCR có thể giữ độ nhạy cảm tương tự B | Quản lý processor/subprocessor, quyền, nơi lưu, log và xóa output |
| **D** | ID và thời gian có thể liên kết hành vi; tăng rủi ro khi ghép với bảng account | Giới hạn event field, mục đích analytics, retention và khả năng tái định danh |
| **E** | Dashboard cần số lượng, không cần raw hồ sơ | Xuất số liệu tổng hợp, tránh chia sẻ định danh chi tiết |
| **F** | Token có thể gây chiếm quyền, body chứa identity data; staging rộng quyền | Ngăn raw payload vào log, xử lý dữ liệu đã có, ưu tiên dữ liệu giả cho test |
| **G** | Chunk/tóm tắt vẫn có thể chứa identity data hoặc suy ra người | Gắn source, nhãn, tenant, quyền và cơ chế xóa/reindex |

**Test dương:** nhân viên được phân công xem trạng thái và bản masking đúng ticket; hệ thống BI nhận chỉ số tổng hợp đã loại bỏ định danh theo policy. **Test âm:** nhân viên khác tenant truy cập B; người chỉ có quyền masked tải B gốc; log nhận token/raw request; RAG trả chunk từ ticket ngoài quyền. Có thể thêm test redaction PDF có text layer và test xóa C/G sau khi xóa B.

Khi xử lý xóa B, không được tự cho rằng mọi bản sao biến mất ngay lập tức. Cần áp chính sách cho file gốc, OCR, log, cache, index, backup và processor trong phạm vi có thể và nghĩa vụ hợp lệ, ghi tình trạng thực hiện cùng giới hạn kỹ thuật.

## Ghi nhớ

**Identity data là nhóm thông tin có thể trực tiếp hoặc gián tiếp nhận dạng, liên hệ, xác minh hoặc liên kết một người với tài khoản/hồ sơ/hành vi.** Cần xem cả khả năng tái định danh, nguy cơ chiếm quyền với credential và dữ liệu dẫn xuất, thay vì chỉ tìm họ tên hay số giấy tờ. Một chính sách hiệu quả luôn kết hợp **mục đích rõ ràng, dữ liệu tối thiểu, phân loại theo ngữ cảnh, quyền theo hành động, masking/redaction phù hợp, kiểm soát người nhận, retention và xóa bản sao**. Inventory và data map phải bao quát nguồn, OCR, log, backup, test, processor và AI/RAG để bảo vệ identity data trong toàn bộ vòng đời.
