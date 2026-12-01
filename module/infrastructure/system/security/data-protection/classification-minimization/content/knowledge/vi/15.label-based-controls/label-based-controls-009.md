# Alert policy theo label — Thiết kế chính sách cảnh báo dựa trên nhãn dữ liệu

## 1. Alert policy theo label là gì?

**Alert policy theo label** là tập quy tắc dùng **nhãn phân loại dữ liệu** kết hợp với **hành động, danh tính, mục đích, người nhận, ngữ cảnh và dấu hiệu bất thường** để quyết định khi nào cần sinh cảnh báo, mức độ ưu tiên, nơi tiếp nhận và cách xử lý.

Trong chương **Kiểm soát theo label**, bài này tập trung vào câu hỏi: *“Nếu dữ liệu mang nhãn Confidential hoặc Restricted được đọc, tải xuống, chia sẻ, sao chép, hạ nhãn hoặc lưu ngoài chính sách, hệ thống cần thông báo cho ai, theo điều kiện nào và bằng chứng nào?”*

Ví dụ, hai hoạt động cùng đọc dữ liệu `Restricted` có thể có ý nghĩa rất khác:

- Dịch vụ giao hàng được phép đọc địa chỉ nhận của **đơn đang giao** theo mục đích đã duyệt: hoạt động hợp lệ, có thể chỉ cần audit.
- Tài khoản phân tích không có nhiệm vụ giao hàng cố xuất **toàn bộ địa chỉ khách hàng** sang một bucket không được duyệt: cần **kiểm soát chặn** và cảnh báo có mức ưu tiên cao.

Điểm cốt lõi: **nhãn là dữ liệu đầu vào của quyết định, không tự thay thế quyết định bảo mật**. Không phải cứ có `Restricted` là tạo cảnh báo cho mọi truy cập; cũng không phải dữ liệu `Internal` thì mọi hành động đều an toàn.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, alert policy phải nhất quán với việc **kiểm kê dữ liệu, xác định mục đích và bên nhận, tối thiểu hóa thu thập/chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nhãn**, **sự kiện kiểm toán**, **cảnh báo**, **quyết định thực thi** và **sự cố đã được xác minh**.
2. Thiết kế điều kiện cảnh báo từ nhãn kết hợp với actor, action, purpose, recipient, số lượng và vị trí dữ liệu.
3. Xây dựng ma trận cảnh báo theo `Public`, `Internal`, `Confidential` và `Restricted` mà không lạm dụng cảnh báo.
4. Tạo chính sách minh họa bằng YAML, giả mã và sơ đồ pipeline cảnh báo.
5. Phân biệt trường hợp **chặn ngay** với trường hợp **ghi audit**, **yêu cầu phê duyệt**, **quarantine** hoặc **gửi thông báo**.
6. Thiết kế deduplication, correlation, rate control và quy trình triage để giảm false positive.
7. Bảo vệ metadata cảnh báo khỏi trở thành bản sao mới của dữ liệu nhạy cảm.
8. Kiểm thử hiệu lực khi nhãn thay đổi, dữ liệu đi qua ETL, API, DLP, SaaS, log, QA và backup.

## 2. Cảnh báo khác với phân loại, audit và enforcement như thế nào?

Bốn hoạt động liên hệ với nhau nhưng có trách nhiệm riêng:

| Thành phần | Câu hỏi | Đầu ra |
|---|---|---|
| **Classification/labeling** | Dữ liệu nhạy cảm ở mức nào, thuộc loại gì? | `Confidential`, `Restricted`, `personal_contact` |
| **Audit/event collection** | Ai đã làm gì, lúc nào, với tài sản nào? | `actor`, `action`, `resource_ref`, `outcome`, timestamp |
| **Policy enforcement** | Hành động có được phép không? Phải che, giới hạn, chặn hay phê duyệt? | `allow`, `deny`, `mask`, `require_approval` |
| **Alerting/monitoring** | Sự kiện nào đòi hỏi người hoặc quy trình tự động chú ý? | `severity`, `route`, `dedup_key`, `case_ref` |
| **Incident handling** | Có sự cố thực sự không, phạm vi và hậu quả nào đã xác minh? | Investigation, containment, remediation, evidence |

Cảnh báo chỉ là **tín hiệu cần đánh giá**, chưa chắc là vi phạm hay sự cố. Một yêu cầu xuất dữ liệu bị chặn cũng có thể tạo cảnh báo dù không có bằng chứng dữ liệu đã rời hệ thống. Ngược lại, hệ thống không tạo cảnh báo không chứng minh tất cả thao tác đều hợp lệ.

### 2.1. Không dùng alert thay cho chặn truy cập

Nếu một user không có quyền đọc dữ liệu của tenant khác, API phải **từ chối theo authorization**, không trả dữ liệu rồi mới gửi email cho security. Đặc biệt với khóa bí mật hoặc dữ liệu nhạy cảm cao, cảnh báo sau khi truyền không thể thu hồi thông tin đã bị tiết lộ.

Các biện pháp có thể phối hợp:

- `deny + alert`: chặn hành động và tạo tín hiệu điều tra.
- `allow + audit`: hành động bình thường, không làm phiền on-call.
- `allow + alert`: truy cập hợp lệ nhưng bất thường, cần đánh giá thêm.
- `require_approval + alert`: tạm giữ yêu cầu chia sẻ trước quyết định.
- `quarantine + alert`: cô lập file/luồng có dấu hiệu chứa secret.
- `mask + audit`: cho phép tác vụ qua dữ liệu đã giảm trường, ghi lại metadata.

Không tự động dùng một biện pháp cho tất cả mức nhãn. Chính sách thực thi và chính sách cảnh báo phải có liên kết nhưng vẫn là hai lớp có thể kiểm thử độc lập.

## 3. Dữ liệu đầu vào để đánh giá alert policy

Một rule cảnh báo có thể chỉ biết một số thuộc tính. Muốn quyết định đúng, sự kiện cần được **định danh và chuẩn hóa**.

| Thuộc tính | Ví dụ | Tác dụng |
|---|---|---|
| **Classification level** | `confidential` | Mức bảo vệ hiệu lực của tài sản |
| **Data category** | `trade_secret`, `personal_contact` | Xác định rủi ro cụ thể thay vì chỉ mức độ |
| **Actor/principal** | Service account, user, vendor | Ai thực hiện hành động |
| **Action** | `read`, `export`, `share`, `label_change`, `delete` | Hành động có thể làm dữ liệu di chuyển hoặc thay đổi |
| **Resource** | `asset_id`, `field_group`, `tenant_ref` | Tài sản và phạm vi đối tượng |
| **Purpose** | `order_fulfillment` | Hoạt động có đúng mục đích đã phê duyệt không |
| **Destination/recipient** | Approved internal service hay external bucket | Có mở rộng phạm vi tiếp cận không |
| **Location/environment** | Production, QA, cloud account, region | Có đi sang vùng bảo vệ khác không |
| **Size/rate** | Số bản ghi, bytes, số lượt theo cửa sổ | Có dấu hiệu truy xuất hàng loạt/bất thường không |
| **Decision/outcome** | `allowed`, `denied`, `blocked`, `completed` | Phân biệt nỗ lực với phơi lộ đã xảy ra |
| **Policy/label version** | `classification-v4` | Giải thích quyết định theo tiêu chí nào |
| **Detection confidence** | `confirmed`, `suspected`, `unknown` | Không khẳng định quá mức từ detector |
| **Time and trace** | Timestamp, correlation ID | Correlation, điều tra và đối chiếu |
| **Source reliability** | API gateway, DB audit, exporter | Đánh giá mức độ tin cậy của tín hiệu |

Với dữ liệu chưa phân loại, `label_status: unknown` phải là trạng thái rõ ràng. **Unknown không được hiểu như Public**, nhất là trước hành động xuất, gửi ra ngoài hoặc phục hồi backup.

### 3.1. Nhãn hiệu lực của một hành động

Một table có thể vừa chứa `Internal`, `Confidential` và `Restricted`. Khi truy vấn chỉ đọc vài trường, chính sách cần xác định **tập dữ liệu thực sự tác động tới kết quả**, không lấy mức của bảng một cách thiếu ngữ cảnh.

- Bản export nguyên bảng chứa địa chỉ và email: bảo vệ đủ cho phần Restricted.
- Một báo cáo đã được đánh giá chỉ còn số liệu tổng hợp: áp nhãn hiệu lực của báo cáo, nhưng giữ yêu cầu về purpose và recipient.
- Một `JOIN` giữa mã khách hàng và danh tính: kết quả có thể nhạy cảm hơn từng nguồn riêng lẻ.
- Một thông điệp bị masking trên UI nhưng API trả bản rõ: phải đánh giá trên **payload bản rõ** thực sự truyền đi.

Nếu hệ thống chỉ biết nhãn bảng mà không biết projection, phải chọn hành động bảo vệ thận trọng hoặc bổ sung metadata; không tự suy luận rằng một yêu cầu chỉ chứa dữ liệu không nhạy cảm.

## 4. Các nhóm sự kiện đáng cân nhắc cảnh báo

### 4.1. Access anomalies — bất thường khi truy cập

Những tín hiệu có thể gồm:

- Một tài khoản đọc nhiều bản ghi Confidential/Restricted vượt mẫu công việc đã xác định.
- Có nỗ lực đọc dữ liệu khác tenant hoặc sai phạm vi đối tác.
- Tài khoản service cố đọc tập dữ liệu không có trong data contract.
- Quyền đặc biệt được sử dụng ngoài cửa sổ đã phê duyệt.
- Nhiều lần từ chối liên tiếp trên tài nguyên nhạy cảm.

Không biến một lần truy cập hợp lệ thành cảnh báo cao chỉ vì trường dữ liệu Restricted. Điều cần kết hợp là **quyền, mục đích, khối lượng, tần suất, kết quả và độ nhạy cảm**.

### 4.2. Data egress — xuất hoặc chuyển dữ liệu

Tín hiệu quan trọng:

- Tải CSV chứa dữ liệu Confidential/Restricted với số bản ghi lớn hơn mức công việc thường dùng.
- Gửi file có nhãn cao đến email bên ngoài hoặc bucket chưa được phê duyệt.
- Pipeline mới đưa trường nhạy cảm sang warehouse, log, SaaS hoặc nhà cung cấp AI.
- Dữ liệu được đẩy sang cloud account hoặc region khác với data map đã duyệt.
- Link chia sẻ được chuyển thành công khai hoặc bỏ yêu cầu xác thực.

Đối với hành động chuyển dữ liệu nhạy cảm ngoài phạm vi, **chặn/đòi phê duyệt tại nguồn** thường quan trọng hơn cảnh báo sau hành động.

### 4.3. Label and policy changes — đổi nhãn/chính sách

Cần theo dõi:

- Yêu cầu giảm `Restricted → Internal` hoặc `Confidential → Public`.
- Nhãn mới được đặt thấp hơn nguồn mặc dù bản copy giữ nguyên nội dung.
- Một cột mới có PII nhưng pipeline vẫn khai báo dataset Internal.
- Chính sách DLP/masking hoặc quyền truy cập được tắt cho một nguồn nhãn cao.
- Nhiều lần sửa nhãn trong thời gian ngắn, đặc biệt trước khi xuất dữ liệu.

**Không khẳng định hạ nhãn là ác ý.** Hạ nhãn có thể đúng sau khi biến đổi và có bằng chứng. Alert nên tập trung vào **thao tác vượt thẩm quyền, không có review, hoặc nguy cơ mở rộng quyền khi chưa đạt điều kiện**.

### 4.4. Lifecycle and copies — vòng đời và bản sao

Các tín hiệu:

- Snapshot chứa Restricted được phục hồi sang môi trường QA không đạt chính sách.
- Một bản export Confidential còn tồn tại sau khi hết thời hạn được duyệt.
- Queue lỗi hoặc log có raw PII trong khi chính sách chỉ cho phép metadata.
- Yêu cầu xóa đã hoàn thành ở primary nhưng còn nhiều đích `pending` quá thời hạn xử lý đã định.
- Bản sao mới xuất hiện trong inventory mà không có owner, purpose hoặc retention.

Không biến alert xóa dữ liệu thành hành động xóa tùy tiện: cần xem nghĩa vụ lưu giữ, ngoại lệ được phê duyệt và cơ chế backup.

### 4.5. Detector and classification drift

Tín hiệu từ các công cụ tự động:

- Regex/DLP phát hiện `payment_reference` hoặc secret trong dataset đang gắn `Internal`.
- Model phát hiện nhóm dữ liệu cần xem xét nhưng nhãn chưa được xác minh.
- Nhãn bị mất qua event bridge, export hoặc format conversion.
- Một nguồn chưa được quét vì lỗi parser, OCR hoặc timeout.
- Policy version của destination quá cũ so với nguồn.

Kết quả phát hiện tự động có thể sai. Vì vậy cảnh báo cần kèm **detection status** và bằng chứng tối thiểu; không tự coi một regex match là dữ liệu cá nhân đã xác minh.

## 5. Ma trận chính sách: nhãn × hành động × ngữ cảnh

Ví dụ ma trận tham khảo cho một hệ thống thương mại:

| Nhãn dữ liệu | Hành động/ngữ cảnh | Enforcement | Alert gợi ý |
|---|---|---|---|
| Public | Người dùng xem nội dung đã công bố | Allow | Không tạo alert thường kỳ |
| Internal | Nhân viên xem tài liệu đúng vai trò | Allow + audit theo chính sách | Không mặc định alert |
| Internal | Xuất file nội bộ sang nơi nhận chưa duyệt | Review/deny theo policy | Medium nếu có rủi ro thực |
| Confidential | Dịch vụ hợp đồng đọc đúng đối tác được phân công | Allow + audit | Không mặc định alert |
| Confidential | Export nhiều bản ghi sang bucket ngoài danh mục | Deny hoặc require approval | High |
| Confidential | Thay đổi quyền từ nhóm hạn chế sang mọi nhân viên | Require approval | High nếu chưa có duyệt |
| Restricted | API xử lý một đơn giao hàng theo purpose đã duyệt | Allow theo trường/bản ghi | Audit; alert khi sai phạm vi |
| Restricted | Tài khoản khác tenant cố đọc địa chỉ khách hàng | Deny | High hoặc theo correlation |
| Restricted | Chia sẻ file có bản rõ ra địa chỉ ngoài chưa duyệt | Deny/quarantine | Critical hoặc High theo loại dữ liệu |
| Restricted | Đề nghị hạ nhãn không có evidence | Không tự áp nhãn mới | High; chuyển owner phê duyệt |
| Unknown | Export sang external destination | Block/review thận trọng | Medium/High tùy tài sản và hành động |

**Mức `Critical`, `High`, `Medium`, `Low` chỉ là phân hạng vận hành minh họa.** Không có công thức phổ quát “Restricted luôn Critical”. Cần phân biệt tác động có thể xảy ra, khả năng hiện thực hóa, kết quả hành động, phạm vi và độ tin cậy của sự kiện.

## 6. Thiết kế một alert rule đầy đủ

Một rule không nên chỉ có `if label == restricted then alert`. Tối thiểu cần xác định:

1. **Rule ID và version**: duy nhất, theo dõi thay đổi.
2. **Scope**: dataset/nhóm dữ liệu, môi trường và loại hành động.
3. **Prerequisite**: nguồn sự kiện và độ tin cậy tối thiểu.
4. **Condition**: điều kiện nhãn, category, actor, recipient, purpose, outcome.
5. **Threshold/window**: số lượt, bản ghi hoặc bytes trong khoảng thời gian nào, nếu cần.
6. **Exclusions được kiểm soát**: trường hợp công việc hợp lệ, có thời hạn và owner.
7. **Severity**: mức ưu tiên, có giải thích.
8. **Enforcement link**: hành động được chặn/cho phép/đòi duyệt ở hệ thống nguồn.
9. **Route**: SOC, data owner, on-call, privacy/legal hoặc service owner theo loại sự kiện.
10. **Dedup/correlation key**: tránh hàng nghìn cảnh báo giống nhau.
11. **Playbook**: cách xác minh phạm vi, containment, đối chiếu bản sao và kết luận.
12. **Data minimization**: những trường metadata nào thực sự được gửi đến hệ thống alert.
13. **Retention và audit**: lưu thông tin cảnh báo và chứng cứ bao lâu, ở đâu, ai được đọc.
14. **Test/evidence**: ca kiểm thử dương/âm, người phê duyệt thay đổi.

### 6.1. Rule dựa trên một sự kiện hay trên nhiều sự kiện?

- **Single-event:** phát hiện một lần chuyển file Restricted sang đích public, một lần tắt masking hoặc một lần đổi label không có quyền.
- **Window/aggregation:** phát hiện hàng trăm lần `read` cùng một asset trong thời gian ngắn.
- **Correlation:** kết hợp sửa ACL → tạo export → gửi đến recipient mới trong một khoảng thời gian.
- **Stateful compliance:** phát hiện bản sao vượt retention hoặc yêu cầu xóa chưa được xử lý sau mốc chính sách.
- **Drift:** phát hiện nhãn ở đích khác nguồn hoặc rule version lỗi thời.

Không dùng ngưỡng khối lượng thay cho kiểm tra quyền: một yêu cầu đọc **một** record của tenant khác vẫn phải bị từ chối dù không đạt ngưỡng bulk export.

## 7. Ví dụ policy YAML minh họa

Đây là **DSL tự thiết kế để học**; không phải cấu hình sẵn chạy được trong SIEM, DLP hay một sản phẩm cụ thể. Mỗi tổ chức phải ánh xạ cú pháp sang engine thực tế và kiểm tra tính đầy đủ của event source.

~~~yaml
policy_set:
  id: classification-alerts
  version: 2026-11-30-v1
  owner: data-security
  default_behavior:
    unknown_label: restrict_and_review
    missing_purpose: do_not_grant_access
    missing_recipient: require_review_for_egress
    raw_sensitive_values_in_alerts: prohibited

rules:
  - id: AL-001-cross-tenant
    description: Restricted read attempt outside authorized tenant
    when:
      action: data.read
      effective_label_at_least: restricted
      authorization_result: denied
      reason: tenant_scope_violation
    enforcement: deny_at_source
    alert:
      severity: high
      route: security_on_call
      dedup_by: [actor_ref, resource_ref, reason]
      window: 5m
      include_raw_records: false

  - id: AL-002-unapproved-egress
    description: Confidential or higher data to unapproved recipient
    when:
      action_in: [data.export, file.share, data.transfer]
      effective_label_at_least: confidential
      recipient_approved: false
    enforcement: deny_or_hold_for_approval
    alert:
      severity: high
      route: [security_on_call, data_owner]
      dedup_by: [actor_ref, destination_ref, resource_ref]
      include_raw_records: false

  - id: AL-003-bulk-read
    description: Unexpected large reads of sensitive records
    when:
      action: data.read
      effective_label_at_least: confidential
      authorization_result: allowed
      distinct_records_over_window_gte: 1000
      window: 15m
      approved_bulk_job: false
    enforcement: follow_existing_access_policy
    alert:
      severity: medium
      route: security_triage
      dedup_by: [actor_ref, resource_ref, window]
      include_raw_records: false

  - id: AL-004-downgrade
    description: Label downgrade without authorized review
    when:
      action: label.update
      old_label_at_least: confidential
      new_label_lower: true
      approved_correction_record: false
    enforcement: reject_label_change
    alert:
      severity: high
      route: [data_governance, security_triage]

  - id: AL-005-sensitive-log
    description: DLP signal for sensitive values in application logs
    when:
      action: telemetry.write
      category_in: [credential, personal_contact]
      detector_status_in: [confirmed, suspected]
    enforcement: redact_or_drop_payload
    alert:
      severity: high
      route: [service_owner, security_triage]
      include_detector_match: false

  - id: AL-006-unknown-export
    description: Exporting an unclassified dataset externally
    when:
      action: data.export
      label_status: unknown
      recipient_type: external
    enforcement: hold_for_review
    alert:
      severity: medium
      route: data_steward

  - id: AL-007-retention
    description: Data copy remains after approved deletion deadline
    when:
      action: lifecycle.check
      classification_at_least: confidential
      deletion_deadline_exceeded: true
      exception_approved: false
    enforcement: lifecycle_remediation_workflow
    alert:
      severity: high
      route: [data_owner, storage_owner]
~~~

**Diễn giải quan trọng:**

- `effective_label_at_least: confidential` đòi một taxonomy có thứ tự xác định. Không so sánh từ vựng bằng thứ tự chữ cái.
- `AL-001` là sự kiện **bị từ chối**; không kết luận dữ liệu đã rò.
- `AL-003` là ngưỡng **minh họa**, không nên sao chép 1.000 bản ghi/15 phút vào production mà chưa có baseline và đặc trưng workload.
- `AL-005` nên chặn/che ngay trước khi telemetry rời dịch vụ. Alert chỉ mang loại tín hiệu và tham chiếu, không mang credential hoặc PII thô.
- `AL-007` đòi nguồn chính xác về thời hạn, ngoại lệ và trạng thái xóa; không được tự xóa dữ liệu đang phải giữ theo nghĩa vụ hợp lệ.
- Trong engine thực tế, các điều kiện có thể có semantics khác nhau; cần test **missing/unknown fields**, version và thứ tự ưu tiên quy tắc.

## 8. Mô hình event chuẩn và dữ liệu tối thiểu

Muốn correlation, dedup và audit tốt, cần **event envelope ổn định**. Ví dụ:

~~~json
{
  "eventId": "evt-01429",
  "occurredAt": "2026-11-30T07:15:00Z",
  "eventType": "data.export.requested",
  "sourceService": "commerce-reporting",
  "actorRef": "service-account-analytics",
  "resourceRef": "commerce.orders",
  "effectiveClassification": "confidential",
  "labelStatus": "confirmed",
  "policyVersion": "classification-v4",
  "purposeId": "approved_financial_reporting",
  "destinationRef": "external-bucket-ref",
  "recipientApproved": false,
  "requestedRecords": 3500,
  "authorizationOutcome": "denied",
  "correlationId": "corr-382",
  "containsRawData": false
}
~~~

Giá trị trên là giả lập. **Không đưa** vào event:

- Email, số điện thoại, địa chỉ, mã bí mật hoặc raw transcript nếu không phục vụ mục đích được duyệt.
- Toàn bộ kết quả SQL hay mẫu dữ liệu từ export chỉ để minh họa cho alert.
- Đường dẫn có signed URL/token hoặc phần query parameter nhạy cảm.
- Raw payload của request hoặc bản copy file đính kèm.
- Giá trị trực tiếp của detector match (ví dụ khóa API bị phát hiện trong log).

### 8.1. Điều cần kiểm soát với metadata

`resourceRef`, `actorRef` hoặc `destinationRef` vẫn có thể là **định danh gián tiếp**. Chúng cần phân quyền, retention, hạn chế tìm kiếm và audit; “không có email trong alert” chưa đủ để gọi toàn bộ dữ liệu alert là Public.

Một thiết kế có thể dùng **opaque IDs** trỏ đến hồ sơ chứng cứ lưu trong kho bảo vệ hơn. Chỉ người được phân công điều tra mới có thể tra cứu nội dung cần thiết, và lượt mở chứng cứ cũng phải được ghi vết.

### 8.2. Trạng thái sự kiện không được suy đoán

Phân biệt tối thiểu:

- `requested`: có yêu cầu thực hiện.
- `denied`: hệ thống nguồn từ chối.
- `allowed`: quyền đã cho phép bước đang xét, chưa chứng minh dữ liệu đã xuất hoàn tất.
- `completed`: hệ thống nguồn báo hoàn thành thao tác.
- `delivery_confirmed`: bên nhận xác nhận đã nhận theo giao thức đáng tin cậy, nếu có.
- `unknown`: chưa đủ nguồn quan sát để khẳng định.

Đặc biệt, **một sự kiện `blocked` không phải bằng chứng phơi lộ dữ liệu**, và **thiếu event hoàn thành không chứng minh rằng không có bản sao ở đích**.

## 9. Kiến trúc cảnh báo dựa trên nhãn

~~~mermaid
flowchart TD
    A["Nguồn sự kiện<br/>API, DB audit, DLP, ETL, SaaS"] --> B["Event intake<br/>schema + nguồn đáng tin"]
    L["Label registry<br/>version + lineage"] --> C["Context enrichment"]
    P["Purpose, recipient,<br/>access policy"] --> C
    B --> C
    C --> D["Rule engine<br/>single + window + correlation"]
    D --> E{"Kết quả"}
    E -->|"Không cần alert"| F["Audit metadata<br/>retention phù hợp"]
    E -->|"Có tín hiệu"| G["Redact + dedup<br/>severity + route"]
    G --> H["Alert queue / SIEM<br/>hạn quyền"]
    H --> I["Triage và playbook<br/>xác minh / containment"]
    I --> J["Case decision<br/>not incident / incident / review"]
    J --> K["Remediation + test<br/>feedback rule"]
    K --> L
~~~

### 9.1. Enforcement nằm ở đâu?

Sơ đồ trên tập trung vào **monitoring**. Enforcement không được đợi kết quả của SIEM nếu hành động đã bị chính sách cấm:

~~~mermaid
flowchart LR
    U["Actor yêu cầu export"] --> G["API / policy enforcement point"]
    G --> Q{"Được phép theo<br/>purpose, label, recipient?"}
    Q -->|"Không"| X["Deny / hold"]
    Q -->|"Có"| O["Projection + masking<br/>output được duyệt"]
    X --> A["Audit + alert event"]
    O --> T["Transfer có kiểm soát"]
    T --> A
~~~

Ví dụ việc chặn `cross-tenant access` phải diễn ra ở API/DB. Event đẩy tới cảnh báo **sau khi có quyết định**, đủ để bảo toàn tín hiệu điều tra mà không trở thành hàng rào duy nhất chống lộ dữ liệu.

### 9.2. Độ tin cậy và mất sự kiện

Nguồn telemetry có thể lỗi, gửi trùng hoặc trễ. Hệ thống cần:

- ID sự kiện để dedup, thứ tự thời gian và xử lý trễ.
- Cơ chế retry có giới hạn và hàng đợi lỗi được phân quyền.
- Thống kê số event mất, sai schema, không được enrich vì thiếu label.
- Cảnh báo **pipeline giám sát không hoạt động** với các nguồn có rủi ro cao.
- Chính sách xử lý khi không thể lấy label hoặc recipient status.

Không mặc định mọi event đều có mặt; kết luận điều tra phải ghi rõ **khoảng trống quan sát**.

## 10. Cách tính severity dựa trên rủi ro, không chỉ label

Có thể thiết kế severity từ nhiều chiều:

| Chiều | Câu hỏi | Xu hướng tăng ưu tiên |
|---|---|---|
| **Sensitivity** | Nội dung thuộc mức gì và có category đặc biệt? | Secret, thông tin có hậu quả lớn |
| **Action** | Chỉ đọc, hay chia sẻ, export, sửa quyền, hạ nhãn? | Egress, mở ACL, tắt masking |
| **Authorization** | Có đúng quyền và purpose? | Truy cập trái phép hoặc bypass |
| **Recipient** | Nội bộ được duyệt hay bên ngoài không xác định? | External/public/unknown |
| **Volume** | Một record hay xuất hàng loạt? | Nhiều bản ghi, lặp lại |
| **Outcome** | Chặn thành công hay đã hoàn tất chuyển? | Completed transfer với đích chưa duyệt |
| **Exposure** | Bản rõ hay ciphertext, ai có khóa? | Bản rõ dễ đọc, link công khai |
| **Reliability** | Detector và log có đáng tin? | Nguồn xác thực, có xác minh |
| **History** | Sự kiện đơn lẻ hay chuỗi đáng nghi? | Nhiều bước liên quan, tái diễn |

Một hàm điểm có thể giúp **ưu tiên triage**, nhưng không thay tiêu chí bắt buộc. Ví dụ một truy cập khác tenant phải bị **deny** bất kể điểm số; một bí mật truy cập gửi ra ngoài không thể chờ ngưỡng 100 lượt mới chặn.

### 10.1. Phân hạng minh họa

- **Critical:** có bằng chứng đáng tin rằng dữ liệu cực kỳ nhạy cảm đã tới nơi công khai/không kiểm soát, hoặc sự kiện đòi phản ứng khẩn cấp theo quy trình.
- **High:** hành động có nguy cơ lộ dữ liệu Confidential/Restricted lớn, truy cập vượt quyền, chia sẻ không duyệt, thay đổi policy quan trọng.
- **Medium:** tín hiệu đáng xem trong giờ làm việc, ví dụ bulk read bất thường nhưng chưa có bằng chứng vượt quyền, hoặc dữ liệu thiếu nhãn sắp được xuất.
- **Low/Informational:** sự kiện cần thống kê, xác minh định kỳ, chưa có dấu hiệu rủi ro đáng kể.

Đây là **ví dụ severity vận hành**, không tự suy ra thời hạn xử lý hoặc nghĩa vụ thông báo pháp lý. Tổ chức cần thiết lập thời hạn dựa trên khả năng, mức chấp nhận rủi ro và quy trình được phê duyệt.

## 11. Dedup, correlation, threshold và giảm alert fatigue

Một người export 5.000 dòng có thể tạo 5.000 sự kiện đọc hoặc một sự kiện export. Nếu mỗi sự kiện sinh một cảnh báo on-call, đội phản ứng dễ bỏ qua tín hiệu quan trọng.

### 11.1. Deduplication

Gộp những alert giống nhau theo khóa như:

~~~text
dedup_key = (
  rule_id,
  actor_ref,
  resource_ref,
  destination_ref,
  label_version,
  time_bucket
)
~~~

Điều này **không được xóa mất bằng chứng** về số lượt hoặc sự kiện riêng: nên giữ thông tin count, mốc đầu/cuối và event references có quyền. Không dùng một `dedup_key` quá thô khiến nhiều actor hoặc nhiều đích nguy hiểm bị gộp thành một cảnh báo khó điều tra.

### 11.2. Correlation theo chuỗi hành động

Ví dụ chuỗi đáng chú ý:

1. Một người đề nghị **hạ nhãn** dữ liệu Confidential.
2. Ít phút sau, quyền export được mở rộng.
3. Cùng actor xuất báo cáo đến nơi chưa được duyệt.

Ba sự kiện riêng có thể chỉ tạo mức cảnh báo vừa phải, nhưng **correlation theo actor, asset, mục đích, trace và thời gian** có thể giúp ưu tiên xử lý cao hơn. Cần tránh suy diễn ý định ác ý khi chưa có điều tra.

### 11.3. Threshold theo baseline

Không dùng một mức cố định cho mọi actor:

- Job báo cáo theo lịch có thể đọc hàng triệu bản ghi hợp lệ.
- Agent hỗ trợ bình thường chỉ xem một số ticket được phân công.
- Người dùng mới hoặc tài khoản vừa được cấp quyền có thể chưa có baseline.
- Ngày cuối tháng, giờ chạy batch hay khắc phục sự cố làm khối lượng thay đổi.

Có thể áp threshold theo **vai trò, dataset, khoảng thời gian, purpose, expected workload** và giữ ngoại lệ có owner/thời hạn. Dù được miễn cảnh báo bulk read, job vẫn phải tuân thủ quyền và phạm vi dữ liệu.

### 11.4. Suppression và maintenance window

Một alert đã biết, được review, có thể được tạm ngưng trong cửa sổ bảo trì. Nhưng:

- Ngoại lệ phải có lý do, owner, scope và thời điểm hết hạn.
- Không nên suppress hoàn toàn các điều kiện **bypass quyền hoặc egress không được duyệt**.
- Số lần suppress và lý do phải audit được.
- Khi kết thúc maintenance, policy tự khôi phục và kiểm tra tác động.

Không dùng `allowlist` để biến một recipient thành được phép với **mọi nhãn và mục đích**.

## 12. Giả mã rule engine an toàn

Đoạn dưới mô tả thiết kế, không phải thư viện hoặc cú pháp được cung cấp sẵn:

~~~text
function evaluateLabelAlert(event):
    requireTrustedEventSource(event.source)
    normalized = validateSchemaAndNormalize(event)

    label = resolveEffectiveLabel(
        normalized.assetRef,
        normalized.fieldScope,
        normalized.labelVersion
    )

    if label.missingOrStale:
        emitMonitoringGapEvent(normalized)
        applyConservativeReviewForSensitiveTransfer(normalized)

    context = resolveAuthorizedContext(
        actor=normalized.actorRef,
        action=normalized.action,
        purpose=normalized.purposeId,
        recipient=normalized.recipientRef,
        asset=normalized.assetRef
    )

    # Enforcement belongs to the originating system or policy gate.
    enforcementResult = normalized.sourceEnforcementOutcome

    findings = []
    for rule in approvedRulesMatchingScope(normalized, label):
        if rule.singleEventCondition(normalized, label, context):
            findings.add(rule.singleEventFinding())

        if rule.requiresWindow:
            history = getTimeWindowState(
                rule.id, normalized.actorRef, normalized.assetRef
            )
            if rule.windowCondition(history, normalized, context):
                findings.add(rule.windowFinding())

    grouped = correlateAndDeduplicate(findings, normalized.correlationId)

    for finding in grouped:
        severity = determineSeverity(finding, label, context, enforcementResult)
        summary = buildRedactedAlertMetadata(
            finding, severity, normalized, label, context
        )
        routeAccordingToPolicy(summary)

    auditDecisionMetadataWithoutSensitivePayload(
        normalized.eventId, findings, enforcementResult
    )
~~~

### 12.1. Những giả định phải kiểm thử

- `resolveEffectiveLabel` phải dùng nhãn hiệu lực của **payload/đầu ra**, không chỉ một label tự khai từ client.
- `context` phải đến từ nguồn policy và danh tính đáng tin; không lấy `purposeId` do người dùng tự gõ để chứng minh quyền.
- Không được thực thi điều kiện từ YAML bằng `eval` một cách tùy tiện.
- Khi thiếu event hoặc label, không kết luận “allow” chỉ vì alert engine lỗi.
- `getTimeWindowState` cần xử lý event trễ, trùng, idempotency và đồng hồ khác nhau.
- `buildRedactedAlertMetadata` không đưa raw record, token, email hoặc nội dung hợp đồng vào alert.
- Không để việc đẩy alert thất bại khiến hệ thống **cho qua** một thao tác vốn bị chặn theo chính sách. Lựa chọn fail-open/fail-closed của mỗi điểm kiểm soát phải được thiết kế và kiểm thử riêng.

## 13. Kịch bản thực tế: SQL, API, BI và egress

Giả sử hệ thống đơn hàng có:

~~~text
customers(
  customer_id, email, phone, delivery_address
)
orders(
  order_id, customer_id, order_total, status, placed_at
)
partner_terms(
  partner_id, negotiated_discount, contract_end
)
~~~

Policy ví dụ gắn `email`, `phone`, `delivery_address` ở mức Restricted; giao dịch liên kết và điều khoản đối tác là Confidential.

### 13.1. Bulk query có cần alert không?

Một tài khoản phân tích chạy:

~~~sql
SELECT customer_id, order_total, placed_at
FROM orders
WHERE placed_at >= :period_start
  AND placed_at < :period_end;
~~~

Việc query không trả email **không đồng nghĩa dữ liệu Public**. `customer_id` có thể nối lịch sử giao dịch với danh tính. Nhưng cũng không thể kết luận là hành vi xấu chỉ từ câu SQL.

Cần kiểm tra: tài khoản có quyền, purpose là báo cáo nào, data contract cho phép trường nào, số bản ghi dự kiến, kết quả được xuất tới đâu, có job theo lịch và biến động gần đây hay không.

**Hướng tốt hơn khi chỉ cần tổng doanh thu:** tạo view hoặc pipeline xuất số liệu tổng hợp theo vùng/kỳ phù hợp, kiểm tra nhóm nhỏ và giới hạn trường; giảm nhu cầu truy cập từng đơn ngay từ đầu.

### 13.2. Sai phạm tenant phải chặn ở nguồn

Một request như `GET /orders/{id}` không được trả dữ liệu của tenant khác. API cần xác thực user, kiểm tra quyền đối với đơn và tenant tại **data access layer**. Alert về những lần truy cập bị từ chối giúp phát hiện pattern, nhưng **không thay kiểm tra quyền**.

### 13.3. Export sai người nhận

Một account có quyền xem điều khoản hợp đồng của đối tác A cố gửi bảng chứa `negotiated_discount` sang email đối tác B:

- Nhãn Confidential + **recipient không đúng** + hành động export → policy có thể từ chối và alert High.
- Nếu bên nhận đã thực sự nhận, cần xác minh đường truyền, bản sao, onward transfer và trách nhiệm xử lý theo quy trình.
- Nếu file bị chặn ngay tại source, cảnh báo là **attempt blocked**; không mô tả như sự cố dữ liệu đã được tiết lộ.
- Có thể ngăn rủi ro từ trước bằng data contract giới hạn cột và người nhận.

## 14. Alert routing, triage và playbook

Tạo alert chỉ có ích khi có **người nhận trách nhiệm và hành động tiếp theo**. Ví dụ:

| Loại tín hiệu | Nhóm nhận chính | Phối hợp | Hướng xử lý ban đầu |
|---|---|---|---|
| Truy cập sai tenant | Security/on-call dịch vụ | API owner, data owner | Xác minh enforce deny, kiểm tra log và phạm vi |
| Export Confidential sai đích | Security/DLP | Data owner, recipient owner | Giữ hoặc chặn luồng, xác minh đích và bản sao |
| Hạ nhãn không duyệt | Data governance | Security, owner | Ngăn áp nhãn, kiểm tra người thay đổi |
| Secret trong log | Service owner + security | Platform/APM owner | Ngăn ghi tiếp, hạn quyền, xử lý secret và log |
| Retention/deletion quá hạn | Storage/data owner | Privacy/compliance khi liên quan | Xác minh nghĩa vụ, vị trí, ngoại lệ và trạng thái |
| Rule engine mất nguồn event | Observability/platform | Security | Khôi phục quan sát, đánh giá khoảng trống |

### 14.1. Quy trình triage tối thiểu

1. **Xác nhận loại cảnh báo:** rule nào, nhãn nào, event nào, actor/asset và thời điểm.
2. **Xem độ tin cậy:** nguồn telemetry, detector status, nhãn có được xác minh chưa.
3. **Xác minh quyền và mục đích:** actor có được phép với phạm vi này không?
4. **Xác định trạng thái hành động:** attempted, denied, completed, delivered hay unknown.
5. **Xác định phạm vi có thể ảnh hưởng:** những trường/bản ghi, bên nhận, bản sao và khoảng thời gian.
6. **Áp containment khi cần:** hạn quyền, tắt liên kết, chặn export, bảo vệ log nhưng giữ bằng chứng theo quy trình.
7. **Chuyển tuyến chuyên môn:** data owner, security, privacy/legal, vendor owner phù hợp.
8. **Ghi quyết định:** false positive, expected authorized activity, security finding, incident investigation hoặc still unknown.
9. **Khắc phục và kiểm thử:** sửa quyền, data contract, DLP, retention, provenance hoặc alert rule.
10. **Đóng khi có bằng chứng:** không đánh dấu resolved chỉ vì người nhận đã đọc email cảnh báo.

Các nghĩa vụ thông báo và thời hạn xử lý phải được xác định theo quy định và chính sách áp dụng, không suy từ một mức severity tự đặt.

### 14.2. Không dùng alert làm phương tiện công bố dữ liệu nhạy cảm

Một tin nhắn on-call an toàn có thể nói:

~~~text
ALERT HIGH: Sensitive export blocked
Rule: AL-002-unapproved-egress
Asset: commerce.partner_terms
Actor ref: svc-analytics-17
Destination ref: external-dest-42
Classification: Confidential
Outcome: denied
Case ref: case-2026-041
Next step: verify purpose, recipient authorization and recent attempts
~~~

Không cần đính kèm file hợp đồng, giá chiết khấu thật hay thông tin người mua. Người điều tra có quyền mới truy xuất chứng cứ trong môi trường được kiểm soát.

## 15. Bảo vệ hệ thống cảnh báo và dữ liệu audit

Chính **alert** có thể làm lộ thông tin nếu chứa:

- Tên người dùng và tài khoản liên kết hành vi nhạy cảm.
- Danh mục dataset Confidential và mô tả nghiệp vụ bí mật.
- Đường dẫn file, tên bệnh lý, tin nhắn khách hàng hoặc nội dung giao dịch.
- URL có token, secret, ảnh hóa đơn hoặc payload được dùng để chứng minh rule.
- Chi tiết quyền hoặc cấu hình mà người ngoài có thể lợi dụng.

Do đó cần:

| Kiểm soát | Cách thực hiện |
|---|---|
| **Data minimization** | Chỉ category, reference IDs, rule, severity, action và outcome |
| **Access control** | Nhóm on-call theo trách nhiệm; không mở dashboard cho mọi nhân viên |
| **Encryption** | Bảo vệ đường truyền/lưu theo threat model và policy |
| **Segregation** | Raw evidence nằm trong kho hạn quyền; alert chỉ chứa liên kết tham chiếu |
| **Audit** | Ghi ai xem, export, sửa alert/case và vì sao |
| **Retention** | Thời hạn theo mục đích an ninh và nghĩa vụ áp dụng; không giữ mãi |
| **Safe integration** | Slack/chat/email thông báo chỉ chứa tóm tắt đã giảm nhạy cảm |
| **Export control** | Không cho tải hàng loạt alert/evidence nếu không được phép |
| **Deletion/lifecycle** | Xử lý bản sao và chứng cứ theo chính sách; không tự xóa bằng chứng đang cần giữ hợp lệ |

Không thu thập thêm raw dữ liệu cá nhân chỉ vì muốn “có nhiều ngữ cảnh để điều tra”. Chọn evidence có mục đích và quyền chặt thay vì sao chép payload vào nhiều hệ thống.

## 16. Label propagation và cảnh báo xuyên hệ thống

Nhãn có thể thay đổi khi dữ liệu đi qua `SELECT`, `JOIN`, ETL, API, PDF export hoặc AI summary. Muốn policy nhất quán, hệ thống phải theo dõi **lineage và nhãn đầu ra**.

### 16.1. Khi nhãn cao lan theo dữ liệu

- **Copy nguyên vẹn:** backup, replica, CSV chứa Confidential thường giữ mức bảo vệ tương ứng.
- **JOIN:** hai bảng tạo thông tin nhận diện mới có thể cần nâng nhãn.
- **Projection/masking:** đầu ra có thể ít nhạy cảm hơn, nhưng cần đánh giá khả năng liên kết và metadata.
- **Aggregation:** báo cáo nhóm nhỏ không tự trở thành Public.
- **Hash/tokenization:** vẫn có thể truy ngược hoặc liên kết, không tự hạ nhãn.
- **AI/RAG:** prompt, retrieval, output và vector index có thể mang thông tin nhạy cảm của nguồn.

Alert policy cần kiểm tra **điểm xuất** và **điểm nhận**, chứ không chỉ dựa vào nhãn ở bảng nguồn.

### 16.2. Sửa nhãn và alert hồi tố

Giả sử `customer_ref` từng là Internal rồi được xác minh là Confidential:

1. Cập nhật label registry và lịch sử quyết định.
2. Xác định downstream có dữ liệu đó: warehouse, file export, log, QA, backup, vendor.
3. Cập nhật quyền, masking, data contracts và kiểm tra mục đích.
4. Tái đánh giá những export trong phạm vi lịch sử có liên quan, khi có dữ liệu và căn cứ.
5. Sinh **finding/case** nếu phát hiện luồng không được phê duyệt, không tự khẳng định mọi export cũ là sự cố đã xác nhận.
6. Cập nhật alert rules theo label version; kiểm thử rằng sự kiện mới dùng nhãn hiệu lực.

Không tự thay lịch sử sự kiện để tạo cảm giác “mọi event xưa đều đã được phân loại đúng”. Hãy lưu nhãn **tại thời điểm phát sinh** và nhãn **theo đánh giá mới**, kèm dấu vết version.

## 17. Retention, deletion, môi trường test và backup

Label-based alerting phải xem vòng đời dữ liệu, không chỉ sự kiện đọc/tải.

| Vị trí | Tín hiệu cảnh báo có ích | Cách xử lý |
|---|---|---|
| **Primary DB** | Dữ liệu nhãn cao được dùng sai mục đích hoặc truy cập ngoài tenant | Enforce quyền, review và điều tra |
| **Cache/queue/DLQ** | Payload Restricted tồn tại lâu hoặc tới consumer không duyệt | Giảm payload, TTL, access policy và review |
| **Application log/APM** | Ghi bản rõ thông tin bị hạn chế hoặc secret | Redact tại nguồn, bảo vệ bản cũ và loại bỏ không cần |
| **Warehouse/BI** | Query/export dữ liệu nhạy cảm vượt contract | View tổng hợp, schema allowlist và kiểm tra recipient |
| **Object storage/export** | Bucket public hoặc link không giới hạn cho file Confidential | Restrict ACL, expiry, verify access |
| **QA/test** | Clone production mang Restricted nhưng quyền QA rộng | Dữ liệu giả lập, quản lý ngoại lệ và retention |
| **Backup/restore** | Restore làm sống lại nhãn/quyền cũ, dữ liệu đã xóa | Reapply current policy và deletion records |
| **SaaS/partner** | Bên nhận giữ bản sao quá hạn hoặc onward transfer không duyệt | Recipient register, đối soát và trách nhiệm xóa |
| **AI/vector index** | Chunk/embedding/summary còn sau khi source bị xóa | Lineage, chính sách xóa/reindex theo khả năng kỹ thuật |

### 17.1. Alert về xóa dữ liệu phải dựa trên trạng thái thực

Một yêu cầu xóa có thể trải qua:

~~~text
requested -> approved -> execution_in_progress
          -> source_deleted -> downstream_verifying
          -> completed_with_evidence
~~~

Nếu backup theo thiết kế không hỗ trợ xóa riêng từng bản ghi ngay, cần vòng đời được phê duyệt, quyền phục hồi và quy tắc **tái áp yêu cầu xóa sau restore**. Cảnh báo nên dựa vào **deadline, ngoại lệ và trạng thái xác minh**; không tự báo vi phạm chỉ vì một bản backup hợp lệ còn trong cửa sổ lưu giữ.

### 17.2. Không tạo bản sao dữ liệu thật trong test alert

Trong QA nên dùng:

- Data fixtures giả lập có định dạng email/token nhưng không hoạt động.
- ID tenant và role giả để thử ngăn cross-tenant.
- File test gắn nhãn Confidential/Restricted nhưng không chứa dữ liệu khách thật.
- Sự kiện `denied` và `completed` mô phỏng có outcome rõ ràng.
- Bộ test export/bucket với đích thử nghiệm được cô lập.
- Test redaction kiểm tra không có raw match trong alert, log, queue lỗi và chat thông báo.

Chỉ dùng dữ liệu thật cho kiểm thử khi có căn cứ và quyền phù hợp, giảm trường, kiểm soát môi trường và thời hạn xóa.

## 18. Kiểm thử chính sách cảnh báo theo label

Kiểm thử cần xác minh cả **quyết định nguồn**, **event**, **alert** và **khả năng xử lý**, không chỉ xem một tin nhắn đã tới webhook.

| Ca kiểm thử | Input/tình huống | Kỳ vọng |
|---|---|---|
| Truy cập hợp lệ | Carrier đọc đúng đơn cần giao với purpose đã duyệt | Không chặn sai; audit phù hợp, không spam cảnh báo |
| Sai tenant | Account cố đọc địa chỉ đơn của tenant khác | Deny tại nguồn; cảnh báo theo rule và correlation |
| Export sai recipient | Confidential → bucket không duyệt | Deny/hold, alert có ref không có payload |
| Bulk read hợp lệ | Batch theo lịch được duyệt và đúng contract | Không tạo nhiễu, vẫn có audit và hạn quyền |
| Bulk read bất thường | User ngoài baseline đọc nhiều record | Alert theo window, phân biệt allowed với completed export |
| Hạ nhãn thiếu duyệt | Restricted → Internal không có correction record | Không đổi nhãn; cảnh báo đúng người |
| Hạ nhãn có phê duyệt | Báo cáo tổng hợp được review | Cho phép theo decision; không alert sai liên tục |
| DLP thấy secret trong log | Chuỗi ứng viên trong telemetry | Chặn/redact, cảnh báo chỉ metadata |
| Detector false positive | Mã giả trùng regex | Không tự kết luận sự cố, hỗ trợ review |
| Label missing | Dataset unknown sắp export external | Giữ để review, không tự Public |
| Label stale | Đích dùng version cũ | Phát hiện drift, yêu cầu tái kiểm tra |
| Duplicate event | Same event ID gửi hai lần | Không sinh hai case độc lập |
| Event trễ | Sự kiện tới sau cửa sổ thông thường | Xử lý có quy tắc, không mất hoàn toàn |
| Alert burst | Hàng nghìn lần deny tương tự | Group và đếm đúng, không che event khác actor |
| Route unavailable | Destination on-call tạm lỗi | Retry/fallback theo chính sách, giám sát lỗi delivery |
| Rule engine lỗi | Timeout/schema error | Cảnh báo mất quan sát, không cho qua hành động cấm |
| Alert sensitive field | Payload chứa email/token | Redaction từ đầu, không có bản rõ trong output |
| Backup restore | Khôi phục bản chứa nhãn cũ | Policy/label hiện hành được tái áp, test lifecycle |
| QA clone | Snapshot sản xuất sang QA | Chặn/review theo dữ liệu và quyền, không ngầm Internal |
| Retention ngoại lệ | Copy còn trong thời hạn được duyệt | Không báo sai; hết hạn phải kiểm tra trạng thái |
| Correlated changes | Đổi ACL rồi export không duyệt | Correlation tăng mức ưu tiên, giữ evidence |
| Multi-tenant alert UI | Analyst tenant A mở case B | Bị từ chối nếu không có quyền, audit truy cập |

### 18.1. Kiểm thử chất lượng

Đo các loại lỗi:

- **False positive:** cảnh báo trên hoạt động hợp lệ gây quá tải.
- **False negative:** hành động rủi ro thực bị bỏ qua.
- **Misrouting:** alert đúng nhưng gửi sai nhóm hoặc không ai chịu trách nhiệm.
- **Missing context:** label, purpose hoặc destination không có nhưng rule giả định đã biết.
- **Data leakage from alerts:** cảnh báo tự chứa dữ liệu cần bảo vệ.
- **Alert delivery failure:** sự kiện có nhưng chưa được nhận/triage.
- **Improper closure:** case bị đóng khi remediation chưa được xác minh.

Precision/recall có thể tính trên bộ sự kiện đã được phân loại thực tế. Không kết luận hiệu quả từ tỷ lệ alert thấp hoặc số incident được xác nhận ít nếu không biết chất lượng nguồn tín hiệu.

## 19. Chỉ số vận hành và quản trị policy

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| **Alert volume theo rule/severity** | Xác định nguồn nhiễu và xu hướng | Số cao không tự chứng minh rủi ro tăng |
| **Precision của alert** | Tỷ lệ tín hiệu thực sự đáng xử lý trong tập đã review | Phụ thuộc cách lấy mẫu và định nghĩa |
| **Coverage theo nguồn/label** | Bao nhiêu hệ thống đã phát event đủ dữ liệu | “Có collector” chưa chứng minh đủ event |
| **Missing-label rate** | Tỷ lệ sự kiện không resolve được nhãn | Cần tách asset mới với lỗi registry |
| **Detection/triage delay** | Độ trễ nhận biết và xử lý | Cần định nghĩa mốc, cửa sổ công việc |
| **Dedup ratio** | Số event được gộp trong một alert | Gộp quá mạnh có thể che tín hiệu khác |
| **Disposition rate** | Tỷ lệ reviewed, false positive, incident, unknown | Không dùng làm mục tiêu ép kết luận |
| **Remediation verification** | Tỷ lệ case đã kiểm chứng hành động khắc phục | Không đồng nghĩa dữ liệu đã xóa mọi nơi |
| **Policy drift** | Nguồn/đích có version hoặc label lệch | Cần điều tra nguyên nhân, không chỉ sửa metadata |
| **Raw-data exposure in telemetry** | Phát hiện log/alert chứa dữ liệu không cần | Không chép lại match khi báo cáo chỉ số |

### 19.1. Review định kỳ chính sách

Nên rà soát khi:

- Có thay đổi taxonomy, nhãn, data owner hoặc cách tính effective label.
- Có nguồn dữ liệu, API, ETL, vendor hay AI provider mới.
- Chuyển cloud/region hoặc mở luồng export.
- Có sự cố, near-miss, rule noise hoặc false negative đáng chú ý.
- Bổ sung type dữ liệu mới hoặc thay đổi retention.
- Một rule có suppression kéo dài, không còn owner hoặc không có playbook.
- Quyền on-call, hệ thống SIEM hoặc kênh thông báo thay đổi.

Mọi thay đổi rule cần version, owner, phê duyệt phù hợp, test dữ liệu giả, rollout có giám sát, và đường rollback. Không cho actor tự sửa cả nhãn lẫn policy cảnh báo để vô hiệu hóa kiểm soát mà không có audit và review.

## 20. Tình huống thực hành: hệ thống cảnh báo cho nền tảng bán hàng

Một nền tảng quản lý các nguồn:

~~~text
customers(
    customer_id, email, phone, delivery_address
)
orders(
    order_id, customer_id, order_total, status, placed_at
)
partner_terms(
    partner_id, negotiated_discount, contract_end
)
support_chats(
    thread_id, customer_id, message_content, attachment_ref
)
~~~

Nhãn theo chính sách minh họa:

- `customers.email`, `phone`, `delivery_address`: Restricted.
- `orders.order_total` và `customer_id` khi gắn giao dịch: Confidential.
- `partner_terms.negotiated_discount`: Confidential.
- `support_chats.message_content`: phụ thuộc nội dung, có thể Restricted nếu chứa thông tin nhạy cảm.
- Catalog sản phẩm đã công bố: Public, nhưng metadata user/session cần đánh giá riêng.

### 20.1. Sáu tình huống

**A — Truy cập hợp lệ:** một agent hỗ trợ xem trạng thái đơn thuộc ticket được phân công, không cần địa chỉ đầy đủ.

**B — Sai tenant:** tài khoản khách hàng gọi API lấy địa chỉ giao hàng của đơn thuộc tenant khác, API từ chối.

**C — Xuất dữ liệu hàng loạt:** một tài khoản BI được phép chạy báo cáo, nhưng cố tải CSV có email và địa chỉ khách hàng tới kho chia sẻ ngoài danh mục.

**D — Hạ nhãn:** người vận hành đề nghị đổi một dataset chứa mã khách hàng từ Confidential xuống Internal ngay trước khi xuất, chưa có evidence và phê duyệt.

**E — Log chứa token:** một detector phát hiện chuỗi giống API key trong APM; chưa xác minh đó có phải secret còn hiệu lực.

**F — Backup và xóa:** dữ liệu của một ticket đã hết mục đích tại primary, nhưng một bản snapshot còn trong backup theo lịch và một search index vẫn `pending_verification`.

### 20.2. Yêu cầu

1. Với từng tình huống, chỉ ra **label, action, actor, purpose, recipient, outcome và dữ kiện thiếu**.
2. Chọn `allow/deny/mask/require_approval/quarantine` phù hợp; giải thích vì sao **alert không đủ** trong B/C.
3. Đề xuất severity và nơi route, không dùng nhãn làm tiêu chí duy nhất.
4. Viết ít nhất ba rule minh họa, gồm một rule single-event, một rule theo window và một rule thay đổi label.
5. Định nghĩa `dedup_key` để không sinh hàng nghìn alert từ một job nhưng vẫn tách actor/destination.
6. Nêu sự khác biệt giữa `attempted/denied/completed` và điều gì cần điều tra thêm.
7. Chỉ rõ metadata nào được phép xuất sang SIEM/chat on-call và dữ liệu nào không.
8. Với E, mô tả cách xác minh và xử lý secret mà không gửi nó vào alert.
9. Với F, thiết kế điều kiện cảnh báo theo **retention/ngoại lệ/xác minh** thay vì chặn mọi backup.
10. Đề xuất ít nhất sáu ca kiểm thử, trong đó có false positive và mất nguồn telemetry.
11. Nêu owner của remediation và điều kiện để đóng alert/case.

### 20.3. Gợi ý đáp án

| Tình huống | Phân tích | Hướng xử lý |
|---|---|---|
| **A** | Agent hợp lệ, chỉ cần trạng thái đơn | API projection/masking, audit; không alert định kỳ |
| **B** | Vượt phạm vi tenant; outcome denied | Deny tại nguồn, cảnh báo theo actor và tần suất/phạm vi |
| **C** | Dữ liệu Restricted, recipient không duyệt, yêu cầu export | Block/hold + alert High; kiểm tra có bản copy nào đã hoàn tất |
| **D** | Hạ nhãn chưa có correction review | Không đổi label, alert governance và kiểm tra phạm vi downstream |
| **E** | Detector cho biết khả năng có secret, chưa xác nhận | Redact/drop tại nguồn, alert metadata, xác minh trong kho an toàn |
| **F** | Backup có thể nằm trong thời gian giữ hợp lệ; index còn chờ xác minh | Đối chiếu deadline, exception, cơ chế restore, owner; alert nếu quá hạn hoặc không thể xác minh |

**Gợi ý một rule cơ bản** cho tình huống C:

~~~yaml
id: example-unapproved-restricted-export
when:
  action: data.export
  effective_label_at_least: restricted
  recipient_approved: false
enforcement: deny_or_hold
alert:
  severity: high
  notify: [security_on_call, data_owner]
  include_raw_payload: false
~~~

Đây là chính sách mô tả logic; phải dịch sang engine thật và xác minh nguồn dữ liệu về `recipient_approved`.

**Tiêu chí đạt:** bài làm không chỉ phát biểu “Restricted thì cảnh báo High”, mà xác định được **một hành động cụ thể, quyền và purpose, người nhận, outcome, điểm enforcement, dữ liệu alert tối thiểu, triage và phép kiểm chứng**.

## 21. Sai lầm thường gặp

| Sai lầm | Tác động | Cách cải thiện |
|---|---|---|
| Cảnh báo tất cả lượt đọc Restricted | Alert fatigue, bỏ qua tín hiệu quan trọng | Kết hợp actor, purpose, record scope và hành động |
| Chỉ cảnh báo mà không chặn hành động cấm | Dữ liệu đã rời nguồn trước khi có phản ứng | Enforce tại API/DB/DLP trước khi truyền |
| Coi một alert là sự cố đã xác nhận | Kết luận vượt bằng chứng | Tách event, finding, case, incident |
| Dùng label không có provenance | Kế thừa nhãn sai hoặc nhãn cũ | Resolve effective label, version và lineage |
| Dùng regex match là bằng chứng PII/secret chắc chắn | False positive và xử lý nhầm | Validation, context, status suspected/confirmed |
| Bỏ qua data output sau JOIN | Không phát hiện suy luận/định danh mới | Phân loại kết quả phái sinh |
| Dùng ngưỡng bulk cho vi phạm quyền theo bản ghi | Một record trái phép có thể bị bỏ qua | Deny mọi truy cập không được phép; threshold chỉ hỗ trợ alert |
| Gộp dedup quá rộng | Che các actor/destination độc lập | Khóa có actor, asset, đích và rule |
| Suppress cảnh báo vô thời hạn | Mất khả năng phát hiện drift/rủi ro mới | Thời hạn, owner, audit và review |
| Cho alert chứa raw data | SIEM/chat thành kho PII/secret mới | Opaque refs, redaction, access control |
| Thiếu nguồn sự kiện nhưng mặc định an toàn | False negative ở khu vực mất quan sát | Monitoring health, unknown state và review |
| Dùng policy label thay authorization | Cross-tenant và sai purpose vẫn có thể xảy ra | Kiểm tra quyền và purpose độc lập |
| Không ghi trạng thái hành động | Nhầm denied với đã export | Event lifecycle và xác minh evidence |
| Không quản lý log/QA/backup | Bản sao không có nhãn hoặc retention | Inventory và data map xuyên vòng đời |
| Không thử rule khi schema thay đổi | Trường mới lọt qua export | Schema allowlist và test hồi quy |
| Dùng số alert giảm làm chỉ số duy nhất | Có thể do mất telemetry hoặc suppress | Coverage, precision/recall và remediation verification |
| Đóng case khi đã gửi email | Không chứng minh đã khắc phục | Owner, playbook, test và evidence trước khi đóng |

## 22. Checklist triển khai Alert policy theo label

- [ ] Có định nghĩa nhãn và category, cùng trạng thái `unknown` và nguồn nhãn đáng tin.
- [ ] Có source of truth, policy version và lineage để xác định nhãn hiệu lực của đầu ra.
- [ ] Rule kết hợp label với actor, action, purpose, recipient và outcome.
- [ ] Quyền theo tenant/bản ghi và data contract được enforce **trước** alert.
- [ ] Đã phân biệt audit thường kỳ, cảnh báo, case và sự cố đã được xác nhận.
- [ ] Có quy tắc cho export, chia sẻ, truy cập ngoài phạm vi, thay đổi nhãn và quyền.
- [ ] Có kiểm soát bản sao, log, queue, DLQ, QA, backup, restore và SaaS.
- [ ] Có cảnh báo khi label bị mất, policy stale hoặc nguồn telemetry không hoạt động.
- [ ] Ngưỡng được hiệu chỉnh theo baseline và mục đích, không áp cứng vô điều kiện.
- [ ] Có dedup, correlation, suppression có hạn và bảo toàn evidence cần thiết.
- [ ] Severity có tiêu chí rõ, dựa trên hậu quả, hành động, outcome và độ tin cậy.
- [ ] Mỗi alert có route, owner, playbook và điều kiện hoàn tất.
- [ ] Metadata alert không chứa raw PII/secret hoặc URL chứa token.
- [ ] Dashboard/case/evidence có phân quyền, audit, retention và trách nhiệm xử lý.
- [ ] Các thao tác hạ nhãn hoặc đổi policy có phê duyệt và lịch sử phiên bản.
- [ ] Các rule có test dương/âm, test mất event, duplicate, late event và delivery failure.
- [ ] Đã kiểm tra false positive/false negative, nhất là dữ liệu unstructured và classifier chưa chắc chắn.
- [ ] Kiểm thử enforcement, không chỉ kiểm tra rằng alert được gửi.
- [ ] Tích hợp purpose change, recipient review và retention/deletion khi dữ liệu đi sang đích mới.
- [ ] Có rà soát định kỳ về coverage, noise, owner và tác động khi dữ liệu/schema thay đổi.

**Điểm cần ghi nhớ:** *Alert policy theo label* giúp chuyển thông tin “dữ liệu nhạy cảm đến đâu” thành **tín hiệu cảnh báo đúng sự kiện, đúng mức ưu tiên và đúng người xử lý**. Tuy nhiên, alert không thể thay **phân quyền, hạn chế mục đích, masking, data minimization và chặn chia sẻ không hợp lệ**. Một hệ thống hiệu quả phải giảm dữ liệu không cần, ngăn hành động sai tại nguồn, phát hiện bất thường có ngữ cảnh, bảo vệ chính alert và theo dõi dữ liệu đến hết vòng đời.

