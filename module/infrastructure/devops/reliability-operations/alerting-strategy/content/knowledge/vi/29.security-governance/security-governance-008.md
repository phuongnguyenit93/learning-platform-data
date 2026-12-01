# Quản lý thời gian lưu giữ nội dung thông báo

Trong module **DEVOPS_ALERTING_STRATEGY**, nội dung thông báo vận hành có thể chứa tên dịch vụ, môi trường, vùng, trạng thái sự cố, thông tin người trực, liên kết dashboard và đôi khi cả dữ liệu nhạy cảm vô tình được đưa vào mô tả. Nếu giữ nội dung vô thời hạn, hệ thống tạo thêm rủi ro lộ thông tin, truy cập vượt mục đích và chi phí lưu trữ. Nếu xóa quá sớm, đội vận hành có thể mất bằng chứng cần thiết để điều tra, kiểm toán hoặc cải thiện độ tin cậy.

Bài học này hướng dẫn xây chính sách retention cho thông báo cảnh báo và incident: xác định loại dữ liệu, mục đích sử dụng, thời điểm bắt đầu tính hạn, nơi lưu bản sao, quyền truy cập, quy trình xóa và cách kiểm thử việc hết hạn. Mục tiêu là giữ đủ dữ liệu trong thời gian có lý do rõ ràng, rồi xóa hoặc ẩn danh theo chính sách đã phê duyệt.

## 1. Xác định dữ liệu nào đang được lưu

“Nội dung thông báo” thường không chỉ nằm trong một notification. Một alert có thể được sao chép qua Prometheus/Alertmanager, notification gateway, email, chat, SMS, ứng dụng paging, hệ thống incident, log gửi nhận, hàng đợi retry và bản xuất phục vụ phân tích.

Hãy lập bản đồ dữ liệu theo từng nơi lưu, thay vì chỉ đặt TTL ở nơi tạo alert:

| Loại dữ liệu | Ví dụ | Mục đích sử dụng |
|---|---|---|
| Nội dung thông báo | Summary, description, tên service, severity, region | Giúp người trực nhận biết và xử lý sự cố |
| Metadata alert | Alert name, labels, fingerprint, thời điểm firing/resolved | Routing, deduplication, phân tích xu hướng |
| Delivery record | Provider, trạng thái accepted/delivered, retry count, lỗi gửi | Điều tra đường truyền thông báo |
| Acknowledgement | Người nhận, thời điểm acknowledge, incident ID | Xác nhận trách nhiệm và thời gian phản ứng |
| Nội dung incident | Timeline, ghi chú, quyết định, liên kết điều tra | Điều phối và post-incident review |
| Audit record | Ai xem, sửa policy, export hoặc xóa dữ liệu | Truy vết thao tác quản trị |
| Payload phụ trợ | Ảnh chụp, file đính kèm, log snippet, webhook payload | Bằng chứng hoặc ngữ cảnh điều tra |

Không mặc định tất cả các loại dữ liệu có cùng mục đích hoặc cùng thời hạn. Ví dụ, nội dung message có thể cần thời gian lưu ngắn, trong khi audit record về việc ai thay đổi retention policy có thể cần thời gian dài hơn theo quy định quản trị.

## 2. Phân loại nội dung trước khi đặt thời hạn

Phân loại dựa trên nội dung thực tế và hậu quả nếu bị lộ. Một sơ đồ đơn giản:

- **Thông tin vận hành thông thường:** tên dịch vụ, môi trường, severity, trạng thái alert và mã incident không tiết lộ danh tính cá nhân.
- **Thông tin nội bộ hạn chế:** hostname nội bộ, tên cluster, đường dẫn dashboard riêng, cấu trúc hệ thống hoặc thông tin topology.
- **Dữ liệu cá nhân hoặc định danh:** tên, email, số điện thoại, tài khoản, tenant ID có thể liên kết tới cá nhân hoặc khách hàng.
- **Bí mật và dữ liệu xác thực:** token, API key, cookie, mật khẩu, private key hoặc URL chứa credential.
- **Dữ liệu nghiệp vụ nhạy cảm:** nội dung đơn hàng, thanh toán, thông tin khách hàng, dữ liệu giao dịch hoặc payload của hệ thống.

Thông báo cảnh báo nên chứa lượng thông tin tối thiểu để người trực nhận diện và hành động. Không đưa token, secret, cookie, dữ liệu thanh toán, nội dung request đầy đủ hoặc thông tin cá nhân vào summary, description, label hay webhook payload. Nếu cần ngữ cảnh chi tiết, hãy liên kết tới hệ thống có RBAC và audit access thay vì sao chép dữ liệu đó vào nhiều kênh.

Nếu phát hiện secret hoặc dữ liệu cá nhân trong thông báo, xử lý như một sự cố dữ liệu: giới hạn quyền truy cập, đánh giá phạm vi bản sao, thay credential khi cần và áp dụng quy trình xóa/giữ bằng chứng đã được phê duyệt. Xóa message khỏi một kênh không chứng minh mọi bản sao đã biến mất.

## 3. Xác định mục đích và nguyên tắc retention

Mỗi loại dữ liệu cần có mục đích hợp lệ và thời hạn gắn với mục đích đó. Trước khi đặt số ngày, trả lời:

1. Dữ liệu cần thiết cho thao tác nào: paging, điều tra sự cố, báo cáo SLO, kiểm toán hay post-incident review?
2. Đội nào là data owner và ai có quyền phê duyệt thời hạn?
3. Thời gian tối thiểu cần để hoàn thành điều tra hoặc nghĩa vụ đã được xác nhận là bao lâu?
4. Khi nào dữ liệu không còn cần thiết và có thể xóa?
5. Có yêu cầu hợp đồng, quy định, chính sách nội bộ hoặc legal hold áp dụng không?
6. Nhà cung cấp bên ngoài có giữ bản sao lâu hơn cấu hình nội bộ không?

Áp dụng các nguyên tắc:

- **Giới hạn mục đích:** chỉ giữ dữ liệu phục vụ mục đích đã xác định.
- **Tối thiểu hóa:** không thu thập hoặc lưu trường dữ liệu không cần thiết.
- **Thời hạn có giới hạn:** mỗi loại dữ liệu có thời điểm hết hạn và owner.
- **Nhất quán:** cùng loại dữ liệu không bị lưu vô thời hạn ở một bản sao trong khi bản khác đã hết hạn.
- **Có thể chứng minh:** ghi nhận policy, lần chạy xóa, kết quả và ngoại lệ.
- **Xem xét định kỳ:** thay đổi quy trình, nhà cung cấp hoặc yêu cầu quản trị có thể làm thời hạn cũ không còn phù hợp.

Thời hạn lưu giữ không nên được chọn chỉ vì công cụ mặc định giữ 90 ngày hoặc vì dung lượng còn trống. Phải có căn cứ từ nhu cầu vận hành và chính sách đã được người có thẩm quyền phê duyệt.

## 4. Thiết kế bảng retention theo loại dữ liệu

Một bảng retention là nguồn tham chiếu để các hệ thống áp dụng cùng quy tắc. Ví dụ dưới đây chỉ minh họa cấu trúc và cách phân biệt loại dữ liệu; các con số phải được chủ sở hữu dữ liệu, security, privacy và bộ phận pháp chế/tuân thủ phê duyệt trước khi sử dụng.

| Loại dữ liệu | Thời hạn minh họa | Mốc bắt đầu tính | Sau khi hết hạn |
|---|---:|---|---|
| Thông báo transient không gắn incident | 30 ngày | Thời điểm tạo hoặc gửi | Xóa nội dung và bản sao có thể kiểm soát |
| Nội dung incident đã đóng | 90 ngày | Thời điểm incident đóng | Xóa nội dung chi tiết hoặc chuyển sang bản tóm tắt đã duyệt |
| Delivery metadata | 90 ngày | Thời điểm gửi cuối cùng | Xóa hoặc tổng hợp số liệu không định danh |
| Audit record thay đổi policy | Theo chính sách audit đã phê duyệt | Thời điểm thao tác | Xóa theo lịch audit riêng |
| Bằng chứng sự cố được giữ theo yêu cầu | Theo quyết định legal/compliance hold | Thời điểm hold có hiệu lực | Rà soát và giải phóng hold bằng phê duyệt |

Không coi các con số minh họa là khuyến nghị pháp lý hoặc chuẩn chung. Thời hạn thực tế có thể khác theo loại dữ liệu, quốc gia, hợp đồng, ngành và nghĩa vụ lưu trữ. Khi yêu cầu chưa rõ, phải ghi nhận owner cần phê duyệt thay vì tự đặt một con số rồi xem đó là chính sách.

### Chọn mốc bắt đầu

Thời hạn có thể tính từ:

- `created_at`: khi alert event hoặc notification được tạo.
- `sent_at`: khi provider nhận yêu cầu gửi.
- `resolved_at`: khi alert hoặc incident được đánh dấu phục hồi.
- `closed_at`: khi incident được đóng sau điều tra.
- `last_activity_at`: lần cập nhật cuối cùng trong một hồ sơ incident.

Chọn mốc theo mục đích. Nếu thời hạn phục vụ điều tra incident, tính từ lúc incident đóng thường hợp lý hơn tính từ lần đầu firing; nếu là transient notification không tạo incident, tính từ lúc tạo hoặc gửi có thể phù hợp. Phải định nghĩa rõ cách xử lý alert mở lại hoặc incident được tái kích hoạt.

## 5. Mô hình vòng đời thông báo

Thông báo có vòng đời khác với alert state. Alert có thể firing rồi resolved, trong khi bản sao của notification vẫn tồn tại ở email, chat hoặc provider. Hãy định nghĩa các sự kiện vòng đời và cách tính retention:

```mermaid
flowchart TD
  A[Alert event created] --> B[Notification sent]
  B --> C[Active incident]
  C --> D[Incident resolved and closed]
  D --> E[Retention period]
  E --> F[Expiry review / hold check]
  F --> G{Legal or audit hold?}
  G -->|Yes| H[Preserve scoped records and review hold]
  H --> F
  G -->|No| I[Delete content and controlled copies]
  I --> J[Record deletion outcome]
```

Quy trình nên xử lý các trường hợp:

- **Alert tự resolve:** nếu không tạo incident, áp dụng retention của transient notification.
- **Incident kéo dài:** không xóa nội dung đang cần cho điều tra chỉ vì notification đã cũ hơn thời hạn tính từ lúc gửi.
- **Incident mở lại:** xác định có tiếp tục hồ sơ cũ hay tạo incident mới; cập nhật mốc retention theo policy.
- **Nhiều alert cùng incident:** lưu liên kết bằng incident ID; tránh nhân bản nội dung chi tiết không cần thiết.
- **Thông báo resolve:** có thể cần lưu cùng timeline để chứng minh thời gian và kết quả xử lý.

## 6. Kiểm soát các bản sao trong đường thông báo

Vẽ data flow từ Alertmanager đến nơi người nhận xem message. Với mỗi thành phần, ghi loại dữ liệu, vị trí lưu, nhà cung cấp, retention mặc định và cách xóa.

| Thành phần | Cần xác minh |
|---|---|
| Prometheus / Alertmanager | Alert state, notification log nếu bật, thời gian lưu trong bộ nhớ hoặc storage |
| Notification gateway | Request/response log, payload queue, retry buffer và dead-letter queue |
| Email provider | Mailbox retention, archive, journaling, backup và khả năng thu hồi |
| Chat/paging provider | Message history, export, attachment, retention setting và deletion API |
| SMS/voice provider | Delivery metadata, nội dung tin nhắn, log nhà mạng và thời hạn phía provider |
| Incident platform | Timeline, notes, attachment, audit history và bản export |
| SIEM / log platform | Bản sao payload, index retention, archive tier và legal hold |
| Backup | Snapshot, replication, immutable storage và thời gian hết hạn |

Retention nội bộ không tự động áp dụng lên hệ thống của nhà cung cấp. Kiểm tra điều khoản dịch vụ, cấu hình tenant, region lưu trữ, thời gian backup và quy trình yêu cầu xóa của từng provider. Nếu provider không cho phép xóa từng message hoặc không công bố thời gian lưu, ghi nhận giới hạn này trong đánh giá rủi ro và tránh gửi dữ liệu nhạy cảm qua kênh đó.

## 7. Lưu trữ nội dung tối thiểu và tách metadata

Không phải lúc nào cũng cần giữ nguyên toàn bộ body của notification. Có thể lưu metadata cấu trúc để phục vụ phân tích sau khi nội dung chi tiết hết hạn:

- `event_id` hoặc `incident_id` ổn định.
- `alertname`, `service`, `environment`, `severity`, `team` và các label đã được phê duyệt.
- `created_at`, `sent_at`, `resolved_at`, `acknowledged_at`.
- Trạng thái gửi và mã lỗi đã được làm sạch.
- Mã policy retention và thời điểm dự kiến hết hạn.

Tránh lưu nguyên payload webhook nếu chỉ cần biết thông báo đã gửi thành công hay chưa. Nếu cần phân tích xu hướng, tổng hợp theo ngày, dịch vụ hoặc severity và loại bỏ định danh không cần thiết. Hash một định danh cá nhân vẫn có thể là dữ liệu có thể liên kết; không tự coi hashing là ẩn danh.

Ví dụ một record tối thiểu:

```json
{
  "event_id": "evt-01JEXAMPLE",
  "incident_id": "inc-2026-0042",
  "service": "checkout-api",
  "environment": "prod",
  "severity": "critical",
  "notification_state": "delivered",
  "created_at": "2026-12-01T10:00:00Z",
  "resolved_at": "2026-12-01T10:18:00Z",
  "retention_policy": "incident-content-v1",
  "expires_at": "2027-03-01T10:18:00Z"
}
```

Đây là dữ liệu giả lập. Trong hệ thống thật, ID, timestamp, policy name và thời hạn phải được tạo từ nguồn đáng tin cậy; không sao chép nội dung cá nhân hoặc secret vào record chỉ để tiện tìm kiếm.

## 8. Bảo vệ dữ liệu trong thời gian lưu giữ

Retention không thay thế kiểm soát truy cập. Trong suốt thời gian lưu, áp dụng:

- **RBAC:** chỉ đội trực, incident commander, service owner và vai trò được phê duyệt mới xem được nội dung cần thiết.
- **Least privilege:** quyền đọc, export, chỉnh sửa retention và xóa phải tách biệt khi phù hợp.
- **MFA và quản lý danh tính:** bảo vệ console quản trị và provider.
- **Mã hóa:** dùng TLS khi truyền và encryption at rest theo khả năng của nền tảng; quản lý key có owner và quy trình rotation.
- **Audit access:** ghi nhận ai xem, export, thay đổi quyền hoặc khởi tạo xóa dữ liệu.
- **Phân tách môi trường:** không đưa thông báo production vào kênh thử nghiệm có quyền truy cập rộng.
- **Bảo vệ liên kết:** dashboard/runbook cần kiểm tra quyền ở đích; URL không được dùng như một bí mật truy cập.

Không gửi toàn bộ exception, request header hoặc payload vào chat chỉ vì kênh đó tiện. Notification nên cung cấp tóm tắt và liên kết có kiểm soát. Với SMS hoặc push trên màn hình khóa, chỉ hiển thị thông tin đủ nhận diện sự cố; chi tiết nhạy cảm cần yêu cầu đăng nhập vào hệ thống có kiểm soát.

## 9. Quy trình hết hạn và xóa dữ liệu

Một quy trình xóa có thể triển khai theo các bước:

1. **Tìm bản ghi đến hạn:** dựa trên `expires_at` hoặc policy ID; không suy thời hạn chỉ từ ngày file được ghi.
2. **Kiểm tra hold:** xác nhận record không thuộc legal hold, audit hold hoặc incident đang mở.
3. **Xác định bản sao:** tìm nội dung trong primary store, queue, retry, dead-letter, provider, export và attachment repository.
4. **Xóa hoặc ẩn danh:** dùng API hoặc quy trình được hỗ trợ; giữ metadata tối thiểu nếu policy cho phép.
5. **Xác minh:** kiểm tra truy vấn và API để xác nhận nội dung không còn khả dụng với người dùng thông thường.
6. **Ghi nhận kết quả:** lưu deletion job ID, thời điểm, loại dữ liệu, phạm vi và lỗi; tránh ghi lại chính payload đã xóa vào audit log.
7. **Xử lý thất bại:** retry có giới hạn, tạo ticket cho owner và cảnh báo nếu dữ liệu quá hạn vẫn còn.

Xóa khỏi primary database không đồng nghĩa xóa khỏi backup, email archive, export hoặc thiết bị nhận. Backup thường hết hạn theo chu kỳ riêng; tài liệu hóa thời điểm bản sao cuối cùng bị loại khỏi vòng backup. Khi khôi phục backup, chạy lại chính sách retention để không làm sống lại dữ liệu đã hết hạn.

Nếu nền tảng chỉ hỗ trợ soft delete, xác định thời gian trước khi purge vật lý và ai có thể khôi phục trong giai đoạn đó. Không tuyên bố đã xóa hoàn toàn nếu chỉ đánh dấu record là deleted.

## 10. Legal hold và ngoại lệ

Trong một số trường hợp, hồ sơ incident hoặc thông báo có thể cần được giữ lâu hơn thời hạn thông thường do yêu cầu điều tra, tranh chấp, kiểm toán hoặc nghĩa vụ đã được xác nhận. Đây là ngoại lệ có kiểm soát, không phải lý do để tạm dừng retention cho toàn bộ hệ thống.

Một hold cần có:

- Người hoặc bộ phận có thẩm quyền phê duyệt.
- Phạm vi dữ liệu cụ thể: incident ID, khoảng thời gian, service hoặc loại record.
- Lý do và căn cứ được ghi nhận trong hệ thống quản trị.
- Ngày bắt đầu, người chịu trách nhiệm và lịch rà soát.
- Quy tắc bảo vệ quyền truy cập và ngăn xóa trong phạm vi hold.
- Quy trình giải phóng hold và tiếp tục retention thông thường.

Khi hold được giải phóng, tính lại thời điểm hết hạn theo policy đã phê duyệt. Không giữ mọi thông báo liên quan tới một service chỉ vì một incident riêng lẻ cần bảo toàn; giới hạn hold đúng đối tượng và thời gian cần thiết.

## 11. Kiểm thử chính sách retention

Retention phải được kiểm thử giống các cấu hình vận hành khác. Các kịch bản nên có:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Message mới được tạo | Policy và `expires_at` đúng loại dữ liệu |
| Alert resolve nhưng incident chưa đóng | Nội dung cần điều tra vẫn được giữ theo policy incident |
| Incident đóng và hết hạn | Nội dung được đưa vào quy trình xóa |
| Record nằm trong legal hold | Job xóa bỏ qua đúng phạm vi hold và ghi nhận lý do |
| Hold được giải phóng | Retention tiếp tục theo thời điểm đã xác định |
| Provider giữ bản sao riêng | Thời hạn và khả năng xóa phía provider được xác minh |
| Queue retry hoặc dead-letter | Payload không tồn tại vô thời hạn ngoài policy |
| Backup được restore | Dữ liệu đã hết hạn không được phục hồi thành dữ liệu hoạt động |
| Xóa thất bại | Có retry, cảnh báo và owner xử lý |
| Người không có quyền truy cập | Không đọc hoặc export được nội dung thông báo |

Kiểm tra cả positive và negative cases: record đúng hạn phải bị xóa, record chưa hết hạn phải còn, record có hold phải được giữ, và người không đủ quyền không thể xem. Dùng dữ liệu giả lập trong test; không đưa thông tin khách hàng thật vào payload kiểm thử.

## 12. Theo dõi và kiểm toán

Dashboard quản trị retention nên theo dõi:

- Số lượng record theo loại và policy.
- Dung lượng nội dung thông báo theo thời gian.
- Số record quá hạn nhưng chưa xóa.
- Số job xóa thành công, thất bại và retry.
- Tuổi của record lâu nhất trong queue, retry buffer và dead-letter.
- Số record đang nằm trong hold và thời điểm rà soát tiếp theo.
- Tình trạng retention của provider và backup.

Định kỳ lấy mẫu để xác minh policy được áp dụng thực tế. Audit trail cần cho biết policy version nào áp dụng, job nào đã chạy, phạm vi nào được xử lý và ai phê duyệt ngoại lệ. Audit log có retention riêng; không lưu nội dung message trong audit record nếu chỉ cần lưu ID và kết quả.

## 13. Ví dụ cấu hình policy theo hướng khai báo

Đoạn YAML sau minh họa cách biểu diễn policy nội bộ. Đây không phải schema chuẩn của Prometheus Alertmanager; cần triển khai bằng job hoặc service retention của nền tảng đang sử dụng:

```yaml
retention_policies:
  - id: transient-notification-v1
    data_class: operational-notification
    start_event: sent_at
    retention: 30d
    action: delete
    owner: observability-platform

  - id: closed-incident-content-v1
    data_class: incident-content
    start_event: closed_at
    retention: 90d
    action: delete_or_approved_summary
    owner: incident-management

  - id: delivery-metadata-v1
    data_class: delivery-metadata
    start_event: sent_at
    retention: 90d
    action: aggregate_then_delete
    owner: observability-platform

  - id: audit-policy-change-v1
    data_class: governance-audit
    start_event: recorded_at
    retention: approved-audit-period
    action: controlled-delete
    owner: security-governance
```

Các thời hạn trong ví dụ là placeholder để minh họa cấu trúc, không phải giá trị đã được phê duyệt. Một policy thực tế cần xác thực schema, timezone, xử lý record thiếu mốc thời gian, cách áp dụng legal hold, retention của backup và báo lỗi khi không tìm được owner.

## 14. Những lỗi quản trị thường gặp

- **Một thời hạn cho mọi loại dữ liệu:** không phân biệt message transient, incident content, delivery log và audit record.
- **Chỉ xóa ở một nơi:** quên provider, mailbox, chat export, queue hoặc backup.
- **Tính hạn từ sai mốc:** xóa nội dung incident khi cuộc điều tra vẫn đang diễn ra.
- **Giữ vô thời hạn vì có thể cần:** không có mục đích, owner hoặc ngày rà soát.
- **Thông báo chứa quá nhiều dữ liệu:** tăng hậu quả khi kênh chat, email hoặc thiết bị bị truy cập trái phép.
- **Không kiểm soát export:** người dùng có thể tải dữ liệu về nơi không còn chịu retention policy.
- **Legal hold quá rộng:** ngoại lệ giữ lại nhiều dữ liệu hơn phạm vi cần thiết.
- **Không kiểm tra sau restore:** dữ liệu đã hết hạn xuất hiện trở lại từ backup.
- **Audit log sao chép payload:** nội dung đã xóa vẫn tồn tại trong bản ghi kiểm toán.

## 15. Checklist trước khi đưa policy vào vận hành

- [ ] Đã lập bản đồ mọi nơi lưu notification, delivery record, incident content và attachment.
- [ ] Mỗi loại dữ liệu có classification, purpose, owner và retention period được phê duyệt.
- [ ] Mốc bắt đầu tính hạn được định nghĩa rõ cho alert, incident và delivery record.
- [ ] Nội dung thông báo đã được tối thiểu hóa; không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Provider, backup, queue, export và dead-letter có retention được xem xét.
- [ ] Quyền đọc, export, sửa policy và xóa dữ liệu được kiểm soát và audit.
- [ ] Quy trình legal hold có phạm vi, approver, lịch rà soát và giải phóng hold.
- [ ] Job xóa có xác minh, retry, cảnh báo và owner khi thất bại.
- [ ] Restore backup không làm sống lại dữ liệu đã hết hạn.
- [ ] Đã kiểm thử record đến hạn, chưa đến hạn, có hold và xóa thất bại.
- [ ] Dashboard theo dõi record quá hạn và kết quả deletion job.
- [ ] Policy được rà soát định kỳ khi thay đổi provider, hợp đồng hoặc yêu cầu quản trị.

## Kết luận

Quản lý retention nội dung thông báo là quản lý toàn bộ vòng đời của dữ liệu qua các kênh và bản sao. Hãy phân loại nội dung, xác định mục đích cùng owner, chọn mốc tính hạn rõ ràng, tối thiểu hóa message body và áp dụng quy trình hết hạn tới provider, queue, export và backup. Quyền truy cập, legal hold, audit trail và kiểm thử xóa giúp đội vận hành vừa giữ được thông tin cần thiết cho incident vừa hạn chế dữ liệu tồn tại lâu hơn mục đích sử dụng.
