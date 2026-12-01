# Processing activity

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

- Giải thích **processing activity (hoạt động xử lý dữ liệu)** và phân biệt nó với mục đích xử lý, thao tác kỹ thuật, nghiệp vụ, tập dữ liệu và hệ thống lưu trữ.
- Xác định ranh giới của một hoạt động xử lý từ khi thu thập đến sử dụng, chia sẻ, lưu giữ và xóa; nhận biết khi nào cần tách thành các hoạt động riêng.
- Tạo hồ sơ hoạt động xử lý có **chủ sở hữu, mục đích rõ ràng, loại dữ liệu, đối tượng liên quan, nguồn, bên nhận, quyền truy cập, thời hạn lưu và biện pháp bảo vệ**.
- Liên kết activity với phân loại dữ liệu, tối thiểu hóa, giới hạn mục đích, masking, log, backup, dữ liệu kiểm thử, dữ liệu dẫn xuất và luồng AI.
- Đánh giá thay đổi mục đích, kiểm thử hoạt động xử lý ngoài phạm vi cho phép và duy trì hồ sơ có bằng chứng.

Nội dung thuộc chương **Mục đích xử lý** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trọng tâm không chỉ là ghi tên quy trình: mỗi hoạt động xử lý phải đủ cụ thể để tổ chức có thể giải thích **vì sao dữ liệu cần thiết, ai được phép làm gì với dữ liệu và khi nào việc xử lý phải kết thúc**.

## 1. Processing activity là gì?

**Processing activity** là một hoạt động hoặc nhóm thao tác xử lý dữ liệu có **mục đích và phạm vi xác định**, được thực hiện bởi một hoặc nhiều chủ thể/hệ thống trong một quy trình. Các thao tác có thể gồm thu thập, ghi nhận, tổ chức, lưu trữ, chỉnh sửa, truy xuất, sử dụng, chia sẻ, kết hợp, hạn chế, xóa hoặc hủy dữ liệu.

Ví dụ, “xác minh yêu cầu thay đổi thông tin hợp đồng” là một activity. Để thực hiện activity này, hệ thống có thể nhận tài liệu, OCR ảnh, đối chiếu thông tin, lưu kết quả xác minh, cho người được phân công xem hồ sơ và xóa tài liệu theo chính sách. Những bước kỹ thuật khác nhau vẫn có thể thuộc **cùng một activity**, nếu chúng phục vụ cùng mục đích, có phạm vi kiểm soát được và vòng đời thống nhất.

**Purpose (mục đích)** trả lời *“Vì sao xử lý?”*; **processing activity** trả lời *“Những hoạt động xử lý cụ thể nào đang được thực hiện cho mục đích đó, với dữ liệu và các bên nào?”*

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Mục đích xử lý (purpose) | Tại sao cần xử lý? | Xác minh yêu cầu thay đổi hợp đồng |
| Hoạt động xử lý (processing activity) | Xử lý dữ liệu gì, bằng cách nào, ai tham gia, khi nào kết thúc? | Tiếp nhận và xác minh hồ sơ yêu cầu |
| Thao tác xử lý (operation) | Một bước kỹ thuật cụ thể là gì? | OCR trang scan, kiểm tra tên, lưu kết quả |
| Quy trình nghiệp vụ (business process) | Công việc tổng thể tạo giá trị gì? | Chăm sóc khách hàng sau bán |
| Tài sản dữ liệu (data asset) | Dữ liệu nằm ở đâu và thuộc loại nào? | File scan, bảng ticket, bản OCR |
| Điểm xuất dữ liệu (egress point) | Dữ liệu rời ranh giới kiểm soát tại đâu? | Request đến dịch vụ OCR; API export |
| Bên xử lý (processor) | Ai xử lý dữ liệu thay mặt bên quyết định mục đích, khi vai trò này áp dụng? | Nhà cung cấp SaaS vận hành ticket theo chỉ dẫn |

Một hệ thống không đồng nghĩa một activity: cùng nền tảng CRM có thể xử lý yêu cầu hỗ trợ, gửi thông báo giao dịch và thực hiện phân tích marketing. Ba hoạt động có **mục đích, dữ liệu cần thiết, người nhận và thời hạn lưu khác nhau**, vì vậy nên được đánh giá riêng dù dùng chung cơ sở dữ liệu.

Ngược lại, một activity có thể trải qua nhiều hệ thống: ứng dụng → queue → dịch vụ OCR → kho ticket → công cụ hỗ trợ. Vì thế, chỉ liệt kê database hoặc tên ứng dụng sẽ không đủ để quản trị phạm vi xử lý.

## 2. Vì sao activity là đơn vị quan trọng của quản trị dữ liệu?

Khi mô tả dữ liệu ở mức chung chung như “hồ sơ khách hàng”, tổ chức khó trả lời vì sao từng trường được thu thập, ai có quyền đọc, dữ liệu có thể chuyển tới đâu và giữ đến khi nào. Một activity cụ thể cho phép thiết lập các ràng buộc theo ngữ cảnh.

Ví dụ, cùng một địa chỉ email có thể được dùng trong các hoạt động khác nhau:

- **Gửi xác nhận đơn hàng:** cần email và thông tin giao dịch tối thiểu.
- **Xử lý yêu cầu hỗ trợ:** cần email để liên hệ theo ticket hoặc định danh tài khoản trong quy trình phù hợp.
- **Gửi quảng cáo:** là mục đích khác, cần được đánh giá độc lập về sự cho phép và các điều kiện áp dụng; không tự suy từ việc hệ thống đã có địa chỉ email.
- **Lưu chứng cứ giao dịch:** có thể cần một tập dữ liệu và thời hạn lưu khác với mục đích thông báo, dựa trên chính sách/nghĩa vụ được xác định.

Phân biệt activity giúp quản trị ba nguyên tắc liên quan:

1. **Purpose limitation (giới hạn mục đích):** dữ liệu được dùng trong phạm vi mục đích đã xác định và hoạt động được cho phép; thay đổi hoặc bổ sung mục đích cần đánh giá.
2. **Data minimization (tối thiểu hóa dữ liệu):** chỉ thu thập, chuyển và hiển thị dữ liệu cần thiết cho nhiệm vụ; không đồng nhất “hệ thống có dữ liệu” với “activity được phép dùng toàn bộ”.
3. **Storage limitation / retention (giới hạn lưu giữ):** giữ dữ liệu theo thời hạn/điều kiện được phê duyệt phù hợp mục đích và nghĩa vụ áp dụng; có cơ chế xử lý khi mục đích chấm dứt.

Việc một activity được ghi vào inventory **không tự chứng minh nó hợp lệ**. Cần kiểm tra căn cứ, thẩm quyền, thông báo và các yêu cầu cụ thể theo chính sách và pháp luật áp dụng. Trong một số khung pháp lý có khái niệm cơ sở pháp lý cho xử lý dữ liệu cá nhân; loại căn cứ, điều kiện và tài liệu chứng minh phải được đánh giá theo quy định tương ứng, không điền mặc định “consent” cho mọi hoạt động.

## 3. Cách xác định ranh giới của một activity

Nên mô tả một activity theo **mục đích nghiệp vụ có thể kiểm tra**, sau đó nhận diện đầu vào, thao tác chính, kết quả và điểm kết thúc.

### Bắt đầu từ kết quả nghiệp vụ

Tên activity tốt thường gồm **động từ + đối tượng + mục đích/ngữ cảnh**:

| Tên chưa rõ | Tên rõ hơn | Vì sao tốt hơn? |
| --- | --- | --- |
| “Dữ liệu khách hàng” | “Xác minh danh tính cho yêu cầu cập nhật hợp đồng” | Cho biết hành vi và mục đích |
| “Marketing database” | “Gửi thông tin sản phẩm tới nhóm người nhận đủ điều kiện” | Có thể kiểm tra người nhận, loại dữ liệu và điều kiện sử dụng |
| “Cloud storage” | “Lưu attachment hỗ trợ trong thời gian xử lý ticket” | Có điểm bắt đầu/kết thúc và tài sản cụ thể |
| “Analytics” | “Tổng hợp số lượng lỗi đăng nhập để cải thiện chất lượng dịch vụ” | Gợi ý mức độ dữ liệu tối thiểu cần dùng |
| “AI processing” | “Tóm tắt ticket để hỗ trợ nhân viên được phân công” | Cụ thể hóa mục đích và nhóm được tiếp cận |

Nên **tách** activity khi mục đích mới thực chất độc lập, người nhận khác, loại dữ liệu/độ nhạy cảm thay đổi đáng kể, cơ sở cho phép khác hoặc retention/điều kiện thực thi khác cần được quản trị riêng.

**Không nhất thiết tách** mỗi API call hoặc bước OCR thành một activity pháp lý độc lập nếu chúng chỉ là các bước hỗ trợ mục đích hiện có. Tuy nhiên, inventory kỹ thuật vẫn cần liên kết đầy đủ từng operation và data flow với activity gốc để không bỏ sót đường dữ liệu.

### Sáu ranh giới cần làm rõ

1. **Ranh giới mục đích:** mô tả việc gì được làm và việc gì bị loại trừ.
2. **Ranh giới chủ thể dữ liệu:** khách hàng, nhân viên, ứng viên, đối tác, người dùng thử...
3. **Ranh giới loại dữ liệu:** dữ liệu định danh, giao dịch, nội dung ticket, dữ liệu tài chính, bí mật truy cập...
4. **Ranh giới tổ chức và công nghệ:** đội/người vận hành, controller/processor nếu áp dụng, hệ thống và bên nhận.
5. **Ranh giới hành động:** xem, sửa, đối chiếu, chia sẻ, xuất, dùng cho AI, lưu log, xóa.
6. **Ranh giới thời gian:** điều kiện bắt đầu, sự kiện kết thúc, retention, ngoại lệ và xóa/trả dữ liệu.

Một mô tả ngắn gọn nhưng có thể kiểm tra được thường tốt hơn danh sách hàng trăm thao tác rời rạc mà không ai chịu trách nhiệm cho mục đích cuối cùng.

## 4. Vòng đời một processing activity

```mermaid
flowchart TD
    P["Mục đích và người chịu trách nhiệm"] --> A["Xác định dữ liệu tối thiểu và điều kiện cho phép"]
    A --> C["Thu thập hoặc nhận từ nguồn đã xác định"]
    C --> O["Xử lý: kiểm tra, biến đổi, đối chiếu, sử dụng"]
    O --> X["Trả kết quả / chia sẻ trong phạm vi duyệt"]
    O --> D["Dữ liệu dẫn xuất: log, cache, OCR, báo cáo"]
    X --> R["Lưu giữ theo chính sách và nhu cầu hợp lệ"]
    D --> R
    R --> E{"Mục đích hoàn tất hoặc đến hạn?"}
    E -- "Chưa" --> V["Rà soát quyền, mục đích và dữ liệu"]
    V --> O
    E -- "Có" --> Z["Xóa / ẩn danh hóa / lưu ngoại lệ hợp lệ"]
    Z --> Q["Ghi bằng chứng và cập nhật inventory"]
```

Ở mỗi bước, hai câu hỏi luôn phải được trả lời: **dữ liệu này có còn cần thiết cho mục đích đã duyệt không?** và **chủ thể/hệ thống hiện tại có quyền thực hiện hành động này không?**

Một activity có thể hoàn tất nghiệp vụ nhưng chưa được phép xóa một số dữ liệu vì nghĩa vụ lưu trữ khác đang áp dụng. Khi đó phải ghi rõ mục đích/nghĩa vụ còn hiệu lực, phân quyền sử dụng hạn chế và thời điểm xử lý tiếp theo. Không dùng lý do “có thể sẽ hữu ích” để lưu giữ vô thời hạn.

## 5. Các trường nên có trong hồ sơ processing activity

Hồ sơ có thể lưu trong danh mục dữ liệu, công cụ quản trị privacy hoặc hệ thống metadata. Nó cần liên kết được với data inventory, data map, quyền truy cập, hợp đồng bên xử lý và retention policy.

| Nhóm metadata | Trường gợi ý | Ý nghĩa |
| --- | --- | --- |
| Nhận diện | `activity_id`, `name`, `status`, `description` | Xác định duy nhất hoạt động, tránh trùng lặp |
| Trách nhiệm | `business_owner`, `technical_owner`, `controller_role`, `processors` | Ai định mục đích, vận hành, phê duyệt và xử lý vấn đề |
| Mục đích | `purpose`, `expected_outcome`, `prohibited_reuses` | Điều được phép và giới hạn sử dụng |
| Điều kiện cho phép | `legal_basis_or_policy_ref`, `notice_ref`, `approval_ref` | Tham chiếu kết quả đánh giá theo chính sách/quy định áp dụng |
| Đối tượng | `data_subject_categories`, `source_population` | Các nhóm cá nhân/tổ chức liên quan |
| Dữ liệu | `data_categories`, `required_fields`, `classification` | Loại và lượng dữ liệu cần, nhãn rủi ro |
| Nguồn và hệ thống | `source_systems`, `operations`, `destinations` | Dữ liệu được đọc/ghi/xuất ở đâu |
| Chia sẻ | `recipient_categories`, `processors`, `subprocessors`, `locations` | Ai nhận dữ liệu, ở đâu và trong phạm vi nào |
| Kiểm soát | `access_policy_ref`, `masking_rules`, `security_controls` | Giới hạn quyền, trường và thao tác |
| Vòng đời | `retention_policy_ref`, `end_trigger`, `deletion_path` | Khi nào activity kết thúc; dữ liệu nào cần xử lý |
| Truy vết | `version`, `last_reviewed`, `evidence_refs`, `change_ticket` | Giải thích quyết định và quản lý thay đổi |

**`status` của activity** như `DRAFT`, `UNDER_REVIEW`, `ACTIVE`, `SUSPENDED`, `RETIRED` là trạng thái quản trị, không phải nhãn nhạy cảm. **`classification`** như `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` là phân loại dữ liệu theo một chính sách minh họa; không tự động thay cho kiểm tra mục đích và quyền.

Không đặt tài liệu gốc, số định danh, mật khẩu, API key hoặc thông tin cá nhân thật trong hồ sơ inventory. Chỉ lưu **loại dữ liệu, tham chiếu tài sản và bằng chứng đã phân quyền**.

### Phân biệt hồ sơ activity với bản ghi thao tác

Một hồ sơ mô tả “chúng ta có hoạt động xác minh hồ sơ” là **metadata quản trị**. Một dòng audit “user U đã xem case C lúc T” là **bản ghi thực thi**. Hai loại liên kết được qua `activity_id` và `policy_version` nhưng có quyền, mục đích và retention khác nhau. Đừng đưa payload nhạy cảm vào audit để chứng minh activity tồn tại.

## 6. Ví dụ YAML: hoạt động xác minh yêu cầu thay đổi hợp đồng

Ví dụ dưới đây dùng tên hệ thống và giá trị **giả lập**; nó không định nghĩa một chính sách có hiệu lực pháp lý và không chứa dữ liệu cá nhân thực:

```yaml
activity_id: ACT-IDENTITY-VERIFICATION-01
name: xac-minh-yeu-cau-thay-doi-hop-dong
status: UNDER_REVIEW

owner:
  business_team: customer-support
  technical_team: support-platform
  privacy_contact_role: data-governance

purpose:
  statement: "xac-minh-yeu-cau-cua-khach-hang"
  expected_result: "verification_status"
  prohibited_reuses:
    - advertising
    - general_model_training
    - unrelated_employee_monitoring

authorization:
  legal_or_policy_assessment_ref: "ASSESSMENT-TO-BE-CONFIRMED"
  privacy_notice_ref: "NOTICE-TO-BE-CONFIRMED"
  purpose_change_requires_review: true

data_subject_categories: [customers]
data:
  categories:
    - case_identifier
    - identity_document_image
    - extracted_identity_text
    - verification_status
  required_for_processing:
    - case_identifier
    - identity_document_fields_needed_for_verification
  classification: RESTRICTED

sources:
  - support-portal
systems:
  - ticket-service
  - encrypted-attachment-storage
  - ocr-service
  - classification-service
outputs:
  - verification_status
  - case_decision

recipients:
  internal_roles:
    - assigned_case_agent
    - authorized_identity_reviewer
  external_processors:
    - approved_ocr_processor
  external_subprocessors: "must_be_verified"
  processing_locations: "must_be_verified"

access:
  action_policy_ref: "support-case-access-policy"
  original_document_export: approval_required
  masked_view_default: true

retention:
  policy_ref: "identity-verification-retention"
  end_trigger: "case_resolution_subject_to_policy"
  deletion_scope:
    - attachment
    - ocr_text
    - intermediate_files
    - derived_index
    - cache
    - backup_per_policy

controls:
  log_document_payload: false
  use_synthetic_test_data: true
  keep_audit_metadata_only: true

review:
  owner: data-governance
  evidence_status: PENDING
```

**Ý nghĩa của `UNDER_REVIEW` và `PENDING`:** hoạt động chưa được xem là sẵn sàng triển khai chỉ vì đã điền đủ trường. Cần xác minh mục đích, điều kiện cho phép, bên nhận, dữ liệu thật sự cần, nơi xử lý và retention. `must_be_verified` không phải trạng thái phê duyệt, còn `policy_ref` chỉ là tham chiếu, không tạo ra thời hạn cụ thể.

Đặc biệt, `classification: RESTRICTED` gắn với **dữ liệu nhạy cảm nhất của activity**, nhưng các kết quả tổng hợp hoặc trạng thái đã giảm nội dung có thể có nhãn riêng sau khi được đánh giá. Không vì kết quả `verification_status` ít nhạy cảm hơn mà tự động hạ nhãn bản scan gốc.

## 7. Liên kết processing activity với data map

Một activity có nhiều luồng: nhập dữ liệu, xử lý nội bộ, xuất tới bên nhận, tạo dẫn xuất và kết thúc. Hãy liên kết mọi luồng với `activity_id` và một mục đích đã được kiểm tra.

```mermaid
flowchart LR
  CU["Khách hàng"] -->|Tạo ticket| API["Cổng hỗ trợ"]
  API -->|Ảnh / metadata tối thiểu| STORE["Kho attachment"]
  STORE -->|Có điều kiện| OCR["Processor OCR"]
  OCR -->|Văn bản| WORK["Dịch vụ xác minh"]
  WORK -->|Trạng thái| TICKET["Ticket xử lý"]
  TICKET -->|Bản masking| AGENT["Người được phân công"]
  WORK -->|Kết quả tối thiểu| OUT["Bên nhận hợp lệ"]
  API -. "Audit metadata" .-> LOG["Log đã giảm dữ liệu"]
  WORK -. "Audit metadata" .-> LOG
  STORE -. "Backup theo policy" .-> BACKUP["Kho sao lưu"]
  TICKET --> END["Retention và xóa theo chính sách"]
  STORE --> END
  OCR --> END
  LOG --> END
  BACKUP --> END
```

Trong sơ đồ, một activity duy nhất có nhiều điểm xử lý. Cần lưu tối thiểu:

- **Nguồn dữ liệu:** khách hàng tải file lên cho ticket nào, thu thập theo biểu mẫu nào?
- **Bên xử lý/nhận:** dịch vụ OCR nhận dữ liệu gì, có subprocessor nào, mục đích phụ nào không?
- **Dữ liệu dẫn xuất:** OCR text, thumbnail, summary, cache, log, backup được tạo ở đâu?
- **Điểm xuất:** bản masking tới nhân viên, trạng thái tới đối tác hoặc file gốc được tải xuống bằng quyền nào?
- **Kết thúc:** khi ticket đóng, dữ liệu nào bị xóa, dữ liệu nào còn phải giữ theo nghĩa vụ đã xác định và kiểm soát ra sao?

Với hoạt động có nhiều mục đích, tránh để một mũi tên “dữ liệu khách hàng → data lake” bao trùm mọi quy trình. Hãy ghi mục đích, nhóm trường và loại bên nhận **cho từng luồng** để kiểm tra tối thiểu hóa và kiểm soát xung đột.

## 8. Phân loại dữ liệu theo hoạt động xử lý

**Classification** trả lời dữ liệu cần bảo vệ ở mức nào; **processing activity** bổ sung tại sao và trong ngữ cảnh nào dữ liệu được dùng. Một file có nhãn `CONFIDENTIAL` không tự cho phép tất cả hoạt động có người dùng sở hữu clearance tương ứng đọc file.

Ví dụ chính sách nhãn minh họa:

| Nhãn | Ví dụ dữ liệu trong activity | Kiểm soát cần xem xét |
| --- | --- | --- |
| `PUBLIC` | Hướng dẫn đã được duyệt công bố | Phiên bản phát hành, tính toàn vẹn, quyền sửa |
| `INTERNAL` | Trạng thái xử lý ticket không chứa thông tin nhạy cảm cao | Quyền nội bộ, tenant/quan hệ với hồ sơ |
| `CONFIDENTIAL` | Điều khoản hợp đồng chưa công bố, trao đổi nội bộ nhạy cảm | Giới hạn người có nhiệm vụ, kênh xuất, log |
| `RESTRICTED` | File giấy tờ định danh, secret, hồ sơ có tác động cao | Điều kiện truy cập chặt, masking/redaction, giới hạn export |

Tùy chính sách tổ chức, một activity có thể xử lý nhiều nhãn và cần kiểm soát ở mức **field, document hoặc record**, thay vì gán mọi đầu ra cùng nhãn. Khi một gói chứa nội dung nhiều mức nhạy cảm và không chia tách được, phải bảo vệ gói theo nội dung nhạy cảm nhất mà người nhận có thể tiếp cận.

Một activity cũng cần ghi **chủ thể được phép thực hiện hành động**, chẳng hạn đọc trạng thái, xem bản masking, duyệt quyết định, xuất file, chia sẻ bên ngoài, xóa hoặc phục hồi. Chỉ có nhãn và tên người dùng chưa đủ: quyết định cần xét vai trò, tenant, quan hệ hồ sơ, mục đích, hành động và điều kiện phiên.

## 9. Purpose limitation: phát hiện và xử lý thay đổi mục đích

Giả sử file định danh được thu thập để xác minh thay đổi hợp đồng. Sau đó một nhóm muốn dùng ảnh và OCR text để **huấn luyện mô hình nhận dạng tài liệu chung**. Đây là một mục đích mới và có thể cần hoạt động xử lý riêng; không thể tự tuyên bố “vẫn là cùng tập dữ liệu” để bỏ qua đánh giá.

Các câu hỏi cần giải quyết trước khi cho phép một cách sử dụng mới:

1. Mục đích mới là gì, có liên quan ra sao đến mục đích ban đầu, và chính sách/pháp luật áp dụng có cho phép không?
2. Dữ liệu nào **thật sự cần thiết**? Có thể dùng dữ liệu tổng hợp hoặc dữ liệu giả thay cho ảnh thật không?
3. Ai quyết định mục đích mới, ai xử lý và ai nhận dữ liệu? Vai trò của các bên có thay đổi không?
4. Người có dữ liệu liên quan đã được thông tin như thế nào? Có yêu cầu nào về căn cứ cho phép, quyền lựa chọn hay ràng buộc bổ sung không?
5. Nhãn, quyền truy cập, retention, bản sao, log, model artifacts và cơ chế xóa sẽ thay đổi thế nào?
6. Ai có thẩm quyền phê duyệt và bằng chứng nào phải lưu trước khi triển khai?

Không xem mục đích ghi trong request client (`purpose: analytics`) là bằng chứng được phép. Mục đích nên được gắn với **workflow và hồ sơ phê duyệt** do hệ thống quản trị, có kiểm tra ở điểm thực thi.

### Ma trận chấp nhận theo mục đích (minh họa)

| Dữ liệu nguồn | Activity nhận | Đánh giá ban đầu | Hành động |
| --- | --- | --- | --- |
| Địa chỉ email cho xác nhận đơn | Gửi thông báo giao dịch | Có thể phù hợp mục đích được xác định | Kiểm tra người nhận, nội dung, retention |
| Địa chỉ email ở quy trình đơn hàng | Gửi quảng cáo | Mục đích khác | Yêu cầu đánh giá điều kiện cho phép riêng |
| Ảnh định danh xác minh | Lưu trạng thái xác minh đã giảm dữ liệu | Có thể cần cho quy trình gốc | Chỉ giữ trường/trạng thái cần thiết |
| Ảnh định danh xác minh | Huấn luyện AI tổng quát | Mục đích mới, dữ liệu rủi ro cao | Không triển khai cho tới khi được đánh giá/phê duyệt đầy đủ |
| Log lỗi ứng dụng | Phân tích độ ổn định | Có thể có mục đích vận hành hợp lệ | Loại token/payload dư, hạn chế truy cập |
| Log chứa dữ liệu khách hàng | Xuất sang công cụ thử nghiệm không được duyệt | Vượt phạm vi đã kiểm tra | Chặn luồng và xử lý dữ liệu đã gửi nếu có |

Kết luận phụ thuộc vào thực tế và quy định áp dụng; bảng không phải tuyên bố một căn cứ pháp lý cụ thể tự động có hiệu lực.

## 10. Data minimization ở từng bước của activity

Tối thiểu hóa không chỉ diễn ra lúc khách hàng điền form. Mỗi operation phải tránh mang dữ liệu dư sang bước sau:

| Bước | Câu hỏi tối thiểu hóa | Biện pháp minh họa |
| --- | --- | --- |
| Thu thập | Có cần tất cả trường trong biểu mẫu không? | Giảm input, tách trường tùy chọn, không yêu cầu file không cần |
| Lưu trữ | Có cần bản gốc và bản dẫn xuất cùng tồn tại không? | Giảm bản sao/tệp tạm, phân loại và giới hạn quyền |
| Xử lý/OCR | Có phải gửi toàn bộ tài liệu tới processor? | Cắt vùng cần xử lý khi khả thi, giới hạn hành động và mục đích |
| Hiển thị | Người dùng cần xem phần nào? | Field allowlist, masking theo vai trò, không trả raw rồi che bằng frontend |
| Chia sẻ/export | Bên nhận cần danh sách chi tiết hay chỉ kết quả? | Chỉ gửi trạng thái hoặc dữ liệu tổng hợp, redaction bản xuất |
| Monitoring | Có cần ghi request body hay secret không? | Audit metadata, log sanitizer, lọc tại nguồn |
| Phân tích/AI | Cần dữ liệu thật hay có thể tổng hợp? | Synthetic/anonymized phù hợp, kiểm tra nguy cơ tái định danh |
| Kiểm thử | Production data có thực sự cần không? | Ưu tiên dữ liệu giả/tổng hợp, quyền tách biệt |
| Kết thúc | Những bản nào phải xóa hoặc hạn chế? | Liên kết nguồn, cache, index, backup, vendor/subprocessor |

**Masking** thường che dữ liệu lúc hiển thị, còn nội dung gốc có thể vẫn được lưu; **redaction** loại bỏ nội dung khỏi bản được chia sẻ khi thực hiện đúng kỹ thuật. **Pseudonymization** thay định danh trực tiếp bằng mã giả nhưng chưa tự động khiến dữ liệu vô danh. **Anonymization** chỉ nên tuyên bố khi đã đánh giá đầy đủ nguy cơ tái định danh theo bối cảnh áp dụng.

Một activity chỉ nên chuyển dữ liệu gốc tới processor khi điều đó **thật sự cần thiết** cho thao tác đã được duyệt. Ví dụ OCR không thể đọc ảnh đã xóa hoàn toàn nội dung cần nhận dạng, nhưng vẫn có thể giới hạn trang/vùng, mục đích, nơi xử lý và thời gian lưu.

## 11. Retention và xóa dữ liệu theo activity

Một activity phải có **sự kiện kết thúc** rõ ràng. Ví dụ, kết thúc xác minh là khi yêu cầu đã được giải quyết hoặc đóng theo quy trình. Tuy nhiên, thời điểm xóa có thể còn phụ thuộc yêu cầu lưu trữ, khiếu nại, kiểm toán hoặc ngoại lệ hợp lệ. Những căn cứ này phải được ghi riêng, thay vì tự động giữ tất cả dữ liệu vì “đề phòng”.

Một retention record nên thể hiện:

- **Mốc kích hoạt:** đóng ticket, hoàn tất giao dịch, hết thời hạn hợp đồng hoặc một mốc được quy định rõ.
- **Định nghĩa dữ liệu:** file gốc, bản OCR, kết quả xử lý, audit, log, snapshot, cache, chỉ mục và backup.
- **Thời hạn/điều kiện:** tham chiếu chính sách đã phê duyệt; không suy ra một số ngày chung từ nhãn.
- **Người chịu trách nhiệm:** ai vận hành xóa/trả dữ liệu, ai xác nhận kết quả, ai xử lý ngoại lệ?
- **Đường dữ liệu:** bên nhận và processor/subprocessor nào cần được phối hợp khi xóa.
- **Bằng chứng:** log thao tác đã loại payload, trạng thái tác vụ, xác nhận từ bên nhận và ghi nhận giới hạn backup nếu có.

### Xóa theo đồ thị dữ liệu

```text
ACT-IDENTITY-VERIFICATION-01
  ├── attachment gốc
  ├── OCR text / file tạm
  ├── thumbnail / preview
  ├── search index / chunk / embedding
  ├── cache / transcript / summary
  ├── log / queue / dead-letter
  └── backup / bản sao của processor

Kết thúc mục đích -> áp retention và yêu cầu xử lý
-> xác minh dữ liệu/bản sao theo phạm vi, ngoại lệ và nghĩa vụ áp dụng
```

Không đánh dấu “đã xóa toàn bộ” chỉ vì dòng dữ liệu không còn xuất hiện ở UI. Nếu backup được xử lý theo chu kỳ riêng, ghi chính xác phạm vi xóa đã hoàn tất và cơ chế xử lý dữ liệu còn lưu hợp lệ.

## 12. Activity liên quan bên xử lý và công cụ AI

Một activity có thể có controller, processor, subprocessor hoặc các chủ thể nhận dữ liệu độc lập, tùy quyền quyết định mục đích của từng bên. Inventory cần ghi vai trò **theo từng hoạt động**, không gán một nhãn cố định cho toàn bộ nhà cung cấp.

Với vendor/processor, cần xác minh dữ liệu nhận, hành động và mục đích được phép, vị trí xử lý, subprocessors, quyền nhân sự hỗ trợ, thời hạn lưu, bảo vệ log, quyền export và trách nhiệm trả/xóa. Việc có hợp đồng tổng thể không chứng minh một mục đích mới hoặc một loại dữ liệu nhạy cảm mới đã được chấp thuận.

### Hoạt động xử lý với AI

Ví dụ “tóm tắt ticket để nhân viên hỗ trợ có thể đọc nhanh” có thể gồm các bước: lấy ticket đã được phân quyền → chọn trường phù hợp → che secret → gửi prompt → nhận summary → lưu hoặc không lưu summary → ghi audit đã giảm dữ liệu. Đó là một activity cần nêu rõ.

Một luồng liên quan AI/RAG cần trả lời:

- Dữ liệu nào được đưa vào prompt, context, tài liệu retrieval hoặc tool call? Có đúng purpose không?
- Có gửi tới provider bên ngoài, subprocessor hoặc vùng xử lý khác không?
- Nhà cung cấp có xử lý để huấn luyện/cải tiến dịch vụ hoặc mục đích riêng nào không?
- Prompt/response có bị lưu log, cache, tracing hoặc chuyển tới đội hỗ trợ không?
- Chunk, embedding, tóm tắt và kết quả sinh có tiếp tục chứa thông tin nhạy cảm không?
- Khi nguồn bị xóa hoặc quyền bị thu hồi, chỉ mục, cache và bản dẫn xuất được cập nhật/xóa thế nào?

**Không** đưa toàn bộ tài liệu vào prompt rồi yêu cầu mô hình “chỉ nói thông tin được phép”; kiểm tra quyền và giảm dữ liệu phải diễn ra **trước khi** nội dung được đưa cho mô hình. Mô hình không thay thế quyết định cho phép xử lý.

## 13. Thực thi giới hạn activity trong hệ thống

Một hồ sơ xử lý chỉ có ích khi các dịch vụ có thể dùng nó để ra quyết định. Kiến trúc gợi ý:

```mermaid
flowchart TD
    REQ["Request / job / event"] --> AUTH["Xác thực danh tính và workflow"]
    AUTH --> META["Xác định activity, purpose, asset, classification"]
    META --> RULE{"Policy: role, relation, action, purpose, destination?"}
    RULE -- "Deny / thiếu dữ liệu" --> NO["Chặn, log mã lý do đã bảo vệ"]
    RULE -- "Allow" --> MIN["Chọn dữ liệu tối thiểu"]
    MIN --> OUT["Áp masking/redaction theo hành động"]
    OUT --> DEST["Thực hiện thao tác / gửi đúng nơi nhận"]
    DEST --> AUD["Ghi audit metadata, version và kết quả"]
    DEST --> LIFE["Áp retention, xóa và quản trị dẫn xuất"]
```

Có thể dùng **Policy Decision Point (PDP)** để đánh giá điều kiện và **Policy Enforcement Point (PEP)** tại API, event publisher, export job, search service hoặc nơi lưu trữ để thực thi. Quyền xem bản masking không mặc định cấp quyền tải bản gốc.

### Pseudocode kiểm tra purpose và activity

```python
# Ví dụ logic; cần triển khai theo nền tảng và policy thực tế.
def authorize_processing(subject, resource, action, activity_id, context):
    activity = activity_catalog.get_approved(activity_id)
    if activity is None:
        return "DENY"  # Activity chưa có hiệu lực

    if not subject.authenticated:
        return "DENY"

    if resource.classification_status != "CLASSIFIED":
        return "REVIEW_REQUIRED"

    if resource.tenant_id != subject.tenant_id:
        return "DENY"

    if resource.category not in activity.allowed_data_categories:
        return "DENY"

    if action not in activity.allowed_actions:
        return "DENY"

    if not workflow.is_authorized_for_activity(subject, activity, resource):
        return "DENY"

    if not access_policy.permits(
        subject=subject,
        resource=resource,
        action=action,
        purpose=activity.purpose,
        context=context,
    ):
        return "DENY"

    return "ALLOW"
```

Chỉ nhận `activity_id` từ workflow có kiểm soát hoặc xác minh rằng client thực sự đang thực hiện workflow tương ứng. Không cho phép người dùng tự điền activity để vượt kiểm tra, hoặc tự khai `approved=true` hay `classification=PUBLIC`. Các thuộc tính quan trọng phải đến từ nguồn quản trị đáng tin cậy.

Ở hệ thống thực tế còn phải xem xét quyền theo quan hệ, tenant, ngữ cảnh nhạy cảm, thay đổi policy giữa lúc kiểm tra và lúc thực hiện, xử lý khi PDP lỗi, quản trị version và tránh lộ dữ liệu trong response lỗi.

## 14. Kiểm tra mục đích của log, backup và dữ liệu thử nghiệm

Đây thường là nơi activity bị mở rộng vô thức.

**Log/observability** có mục đích chẩn đoán và vận hành riêng: cần ghi request ID, mã lỗi, thời điểm, outcome và thông tin đủ để xử lý sự cố; không mặc nhiên cần body chứa dữ liệu cá nhân hay secret. Nên liên kết log với activity nguồn, nhưng áp chính sách quyền và thời hạn lưu phù hợp cho dữ liệu log.

**Backup/DR** phục vụ khả năng khôi phục trong phạm vi được phê duyệt; không biến bản sao thành nguồn dữ liệu cho test hoặc phân tích tùy ý. Khi restore, phải tôn trọng nhãn, quyền, mục đích và trạng thái xóa/retention của dữ liệu được phục hồi.

**Test/staging** là ngữ cảnh xử lý khác production. Nếu chuyển dữ liệu thật sang test, phải đánh giá mục đích, rủi ro và kiểm soát riêng. Ưu tiên synthetic data; nếu sử dụng dữ liệu đã masking/pseudonymized, vẫn phải kiểm tra khả năng liên kết và rò rỉ.

**Search/RAG index** là dữ liệu dẫn xuất; các chunk và bản tóm tắt có thể kế thừa giới hạn mục đích/quyền từ tài liệu nguồn. Search service phải lọc quyền **trước khi** trả nội dung hoặc đưa vào prompt.

## 15. Quy trình vận hành activity registry

Một quy trình thay đổi hữu ích có thể gồm:

1. **Đề xuất:** business owner mô tả mục đích, kết quả cần có, đối tượng và dữ liệu tối thiểu.
2. **Đánh giá:** người phụ trách dữ liệu/privacy/security xác định điều kiện cho phép, nhãn, các bên tham gia, vùng xử lý, rủi ro và nhu cầu đánh giá bổ sung.
3. **Thiết kế kiểm soát:** kỹ thuật xác định data map, role/action, schema output, masking, quyền, retention và cách xóa bản dẫn xuất.
4. **Xác minh trước khi vận hành:** dùng dữ liệu giả để thử đường xử lý hợp lệ và không hợp lệ; xác nhận vendor và môi trường nhận.
5. **Phê duyệt và phiên bản:** ghi owner, bằng chứng, policy version và thời điểm bắt đầu; chuyển `UNDER_REVIEW` sang `ACTIVE` khi đủ điều kiện.
6. **Giám sát thay đổi:** mỗi tích hợp mới, thay payload, bổ sung purpose, processor, subprocessor hoặc công cụ AI đều kích hoạt rà soát tương ứng.
7. **Kết thúc:** ngừng đường xử lý, thu hồi quyền, thực thi retention/trả/xóa, ghi ngoại lệ hợp lệ và chuyển `RETIRED` sau khi xử lý yêu cầu.

Một activity có thể bị tạm dừng (`SUSPENDED`) nếu phát hiện xử lý vượt phạm vi, mất bằng chứng quan trọng, xuất dữ liệu sai người hoặc có rủi ro cần khắc phục. Trạng thái đó phải được nối với thực thi kỹ thuật tại API/job, thay vì chỉ đổi tên trong bảng inventory.

### Kiểm soát thay đổi theo sự kiện

| Sự kiện | Cần kiểm tra lại |
| --- | --- |
| Thêm trường mới vào form hoặc API response | Mục đích, mức cần thiết, nhãn, quyền và bên nhận |
| Kết nối processor/subprocessor mới | Vai trò, loại dữ liệu, hợp đồng, vùng xử lý, retention và xóa |
| Dùng dữ liệu cũ cho marketing/AI | Mục đích mới, điều kiện cho phép, thông báo/đánh giá, quyền từ chối nếu áp dụng |
| Thêm job xuất CSV/warehouse | Dữ liệu tối thiểu, quyền job, người nhận, mục đích và bản sao |
| Chuyển log sang vendor monitoring | Payload có secret/PII không, retention, quyền hỗ trợ vendor |
| Đổi chính sách retention | Hoạt động nào bị ảnh hưởng, nguồn/bản sao nào cần thay đổi |
| Kết thúc dịch vụ/hợp đồng | Thu hồi quyền, trả/xóa dữ liệu, bằng chứng, backup/subprocessor |
| Thu hồi quyền của người dùng | Token, link tải, cache, hoạt động tìm kiếm và hồ sơ được phân công |

## 16. Đo lường và kiểm thử chất lượng activity

Không chỉ đếm số activity. Cần đo được **độ phủ và khả năng thực thi của mục đích**:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ activity có owner và mục đích cụ thể | Tránh các hoạt động “dữ liệu khác” không ai chịu trách nhiệm |
| Tỷ lệ activity có loại dữ liệu và nhãn rõ ràng | Dẫn dắt bảo vệ phù hợp độ nhạy cảm |
| Tỷ lệ luồng có nguồn, đích và processor được ghi | Phát hiện chia sẻ ngầm hoặc dữ liệu ở nhà cung cấp |
| Tỷ lệ activity có retention policy và điểm kết thúc | Tăng khả năng thực thi xóa/lưu có điều kiện |
| Tỷ lệ API/job gắn kiểm tra purpose/action | Biến hồ sơ inventory thành kiểm soát kỹ thuật |
| Số trường bị loại vì không cần thiết | Đo kết quả cải tiến data minimization |
| Số lần xử lý vượt mục đích/đích chưa duyệt | Dấu hiệu lỗ hổng quản trị và kỹ thuật |
| Thời gian cập nhật registry khi luồng thay đổi | Đo mức độ theo kịp hệ thống thực tế |

Các chỉ số có thể sai nếu tự đánh dấu “đã kiểm tra” mà không có bằng chứng. Nên liên kết với trường hợp kiểm thử, cấu hình, review và metadata vận hành đã làm sạch.

### Bộ kiểm thử tiêu biểu

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Nhân viên được phân công xem trạng thái hồ sơ để hỗ trợ khách hàng | Cho phép đúng phạm vi và chỉ trả dữ liệu cần thiết |
| Cùng nhân viên dùng dữ liệu hồ sơ để xuất danh sách marketing chưa được phê duyệt | Từ chối/chuyển đánh giá mục đích mới |
| Job phân tích lỗi gửi kèm access token trong log | Bộ lọc ngăn secret rời hệ thống |
| API trả thừa số định danh dù UI không hiển thị | Contract/payload test phát hiện lỗi, không trả trường dư |
| Tài liệu chưa có nhãn hoặc file không đọc được | Chuyển rà soát/hạn chế theo chính sách, không tự phân loại thấp |
| Một tài khoản cùng vai trò nhưng khác tenant đọc ticket | Từ chối theo tenant/quan hệ |
| Processor thay subprocessor hoặc vùng xử lý | Kích hoạt rà soát thông tin và luồng đã phê duyệt |
| Hết retention của hoạt động xử lý | Tác vụ xử lý dữ liệu gốc và bản dẫn xuất theo chính sách, ghi bằng chứng |
| Tài liệu bị xóa nhưng chunk RAG vẫn còn | Kiểm thử phát hiện sai lệch, xử lý chỉ mục/cache liên quan |
| Bản backup production được dùng để dựng test | Chặn nếu không có mục đích/quyền và kiểm soát tương ứng |

## 17. Những lỗi thường gặp

1. **Đặt tên activity theo hệ thống:** “CRM” không nói được dữ liệu dùng cho hỗ trợ, giao dịch hay marketing.
2. **Coi mọi operation là activity độc lập:** tạo registry quá chi tiết nhưng mất liên kết với mục đích; cần phân cấp activity → operation → data flow.
3. **Dùng mục đích mơ hồ:** “phục vụ kinh doanh” không đủ để chứng minh vì sao cần số định danh hoặc ảnh hồ sơ.
4. **Gộp mục đích không liên quan:** xử lý đơn hàng và quảng cáo bị trộn lẫn, khiến quyền và retention không rõ.
5. **Cho phép dữ liệu đi xa hơn purpose:** export đầy đủ `customer` khi bên nhận chỉ cần `status`.
6. **Ghi danh sách vendor nhưng thiếu luồng dữ liệu:** không biết processor nhận loại dữ liệu nào, có subprocessor và bản sao nào.
7. **Chỉ giới hạn dữ liệu trong database chính:** OCR output, log, cache, search index, embedding, backup và môi trường test còn dữ liệu.
8. **Dùng consent/policy như nhãn trang trí:** không xác định quy định, điều kiện và bằng chứng thực sự phù hợp.
9. **Hạ nhãn theo mục đích:** file chứa dữ liệu nhạy cảm vẫn cần phân loại theo nội dung/rủi ro, kể cả khi mục đích xử lý được cho phép.
10. **Không thu hồi quyền khi activity kết thúc:** link export, tài khoản dịch vụ và quyền hỗ trợ tiếp tục tồn tại sau khi hết nhu cầu.
11. **Lưu trữ vô thời hạn vì chưa có retention:** thiếu thời hạn phải chuyển rà soát, không tự coi là ngoại lệ hợp lệ.
12. **Tin khai báo mục đích do client gửi:** kẻ gọi API có thể giả danh workflow nếu máy chủ không xác minh.

## 18. Bài thực hành tổng hợp

Một doanh nghiệp cung cấp ứng dụng bán hàng và hỗ trợ khách hàng, có ba nhu cầu:

- **A.** Gửi xác nhận trạng thái giao hàng qua email.
- **B.** Xác minh danh tính khi khách hàng yêu cầu đổi thông tin hợp đồng, đôi khi cần ảnh giấy tờ.
- **C.** Phân tích chất lượng hỗ trợ bằng thống kê số ticket đã giải quyết mỗi tuần.

Nền tảng hỗ trợ đang dự kiến gửi **toàn bộ nội dung ticket, file đính kèm và log** tới hệ thống BI để phục vụ C. Đồng thời một nhà cung cấp AI đề xuất dùng dữ liệu lịch sử của B để huấn luyện bộ nhận diện tài liệu. Môi trường test hiện có bản sao production.

**Yêu cầu:**

1. Định nghĩa activity A/B/C dưới dạng câu “động từ + đối tượng + mục đích” và chọn dữ liệu tối thiểu cho từng hoạt động.
2. Nêu trường hợp nào có mục đích mới hoặc bên nhận mới phải được đánh giá trước khi dùng.
3. Chỉ ra những loại dữ liệu và bản sao cần xuất hiện trong data map, kể cả OCR text, log, BI, test và AI.
4. Thiết kế hai kiểm thử được phép và ba kiểm thử phải bị từ chối/chuyển rà soát.
5. Mô tả thời điểm kết thúc và đường retention/xóa cho B; giải thích vì sao không thể quyết định thời hạn chỉ từ nhãn dữ liệu.

### Đáp án tham khảo

| Activity | Mục đích | Dữ liệu tối thiểu và giới hạn |
| --- | --- | --- |
| A — Gửi thông báo trạng thái giao hàng | Thông báo tình trạng đơn đã có cho người nhận hợp lệ | Email, mã đơn/thông tin cần hiển thị và trạng thái; tránh gửi toàn bộ hồ sơ |
| B — Xác minh yêu cầu cập nhật hợp đồng | Xác minh người gửi yêu cầu có quyền thực hiện thay đổi | Mã ticket, dữ liệu cần đối chiếu, bản scan khi thật sự cần; quyền hạn chế, masking, retention được duyệt |
| C — Tổng hợp hiệu quả hỗ trợ hàng tuần | Báo cáo số ticket theo trạng thái và giai đoạn | Số liệu tổng hợp; không cần file định danh, toàn bộ ticket hay raw log trong luồng bình thường |

Luồng dùng dữ liệu B để **huấn luyện mô hình** là mục đích mới, cần đánh giá riêng; không được tự động cho phép chỉ vì cùng là “AI xử lý tài liệu”. Việc đưa toàn bộ ticket/file vào BI là vượt nhu cầu thống kê của C. Bản production trong test cần được xem xét riêng: ưu tiên dữ liệu giả hoặc tổng hợp thay cho dữ liệu thật.

**Hai kiểm thử được phép:** gửi email xác nhận với trường tối thiểu cho người nhận hợp lệ; nhân viên đúng tenant và được phân công xem bản trạng thái/masking của B theo policy. **Ba kiểm thử từ chối/rà soát:** người không phụ trách tải bản gốc B; job BI truy xuất file định danh; dịch vụ AI dùng tài liệu B để huấn luyện khi chưa được phê duyệt mục đích và điều kiện.

Khi B kết thúc, cần kiểm tra quy tắc lưu theo chính sách/nghĩa vụ áp dụng, xử lý file gốc, OCR text, index, cache, log có chứa dữ liệu, bản của processor và backup theo quy trình. Nhãn `RESTRICTED` quyết định mức bảo vệ chứ **không tự quyết định retention**.

## Ghi nhớ

**Processing activity** là cầu nối giữa **mục đích sử dụng dữ liệu** và những thao tác kỹ thuật thực tế. Mỗi activity cần có người chịu trách nhiệm, mục đích cụ thể, điều kiện cho phép, dữ liệu tối thiểu, nhãn nhạy cảm, nguồn/đích, processor, quyền, kiểm soát và vòng đời. Khi liên kết activity với data inventory và data map, tổ chức mới có thể kiểm tra việc dùng đúng mục đích, hạn chế chia sẻ, bảo vệ log/bản sao/dữ liệu kiểm thử, áp retention và xóa dữ liệu dẫn xuất trong toàn bộ hệ thống.
