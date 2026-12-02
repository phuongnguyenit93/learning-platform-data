# Khả năng truy vết từ yêu cầu đến xử lý

> **Chương:** Minh bạch và giải thích  
> **Phạm vi:** Thiết kế khả năng truy vết dữ liệu cá nhân từ yêu cầu của người dùng, sự kiện nghiệp vụ hoặc yêu cầu thực hiện quyền đến các quyết định xử lý, dịch vụ nhận dữ liệu, bản sao, kết quả và phản hồi. Nội dung gắn truy vết kỹ thuật với mục đích, tối thiểu hóa, thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ/xóa và Privacy by Design.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **technical tracing**, **data lineage**, **audit trail**, **hồ sơ hoạt động xử lý** và **truy vết yêu cầu quyền dữ liệu**, đồng thời kết nối chúng thành một mô hình có thể giải thích.
2. Trả lời được một câu hỏi cụ thể: “Từ một yêu cầu hoặc thao tác, **dữ liệu cá nhân nào đã được xử lý, cho mục đích gì, bởi service/bên nhận nào, tại thời điểm nào, kết quả ra sao?**”.
3. Thiết kế hệ thống định danh và tương quan như `request_id`, `trace_id`, `operation_id`, `event_id` và `subject_ref` mà không sao chép định danh cá nhân vào mọi log.
4. Truy vết luồng bất đồng bộ qua broker, consumer, batch job, retry, dead-letter queue, kho phân tích, nhà cung cấp và backup; phân biệt **bằng chứng dự định xử lý** với **bằng chứng thực sự đã xử lý**.
5. Tổ chức quy trình theo dõi yêu cầu truy cập, sửa, xóa, rút lại đồng ý hoặc phản đối từ khi tiếp nhận đến khi hoàn tất tại các hệ thống liên quan.
6. Xây dựng **bản ghi quyết định, bản đồ dữ liệu và bằng chứng vận hành** vừa đủ để giải thích, đối soát và phát hiện sai lệch; đồng thời hạn chế thu thập và lưu trữ log quá mức.
7. Thiết kế bài kiểm thử và chỉ số đo mức bao phủ truy vết, độ chính xác của phản hồi, thời hạn lưu và rủi ro liên quan đến dữ liệu cá nhân.

## 1. Bài toán: một cú nhấp có thể tạo ra bao nhiêu hoạt động xử lý?

Một người học trên nền tảng trực tuyến nhấn nút **“Hoàn thành bài học”**. Trên giao diện, người đó chỉ thấy trạng thái “Đã hoàn thành”. Ở phía sau, ứng dụng có thể:

1. Gửi yêu cầu tới API Gateway.
2. Xác thực và kiểm tra người học có quyền cập nhật bài này hay không.
3. Ghi trạng thái tiến độ trong Learning Database.
4. Phát sự kiện `lesson.completed` lên message broker.
5. Cập nhật bảng thành tích hoặc hệ thống chứng nhận.
6. Chuyển tín hiệu sang hệ thống analytics.
7. Tạo gợi ý bài học tiếp theo nếu mục đích và điều kiện xử lý cho phép.
8. Kích hoạt email thông báo nếu đáp ứng điều kiện gửi.
9. Ghi log, trace, metric và tạo bản sao trong kho lưu trữ/backup.

Nếu người học hỏi: **“Vì sao tôi nhận được email này và hệ thống đã chia sẻ thông tin gì khi tôi hoàn thành bài?”**, một sơ đồ kiến trúc chỉ có các hộp service sẽ chưa đủ để trả lời.

Ngược lại, nếu chỉ có một `trace_id` từ gateway, hệ thống cũng có thể chưa biết:

- Dữ liệu nào trong payload là **dữ liệu cá nhân**?
- Consumer nào **thực sự** nhận và ghi dữ liệu?
- Vì mục đích gì mỗi consumer được xử lý?
- Sự kiện có bị retry, replay, đưa vào dead-letter queue hoặc gửi nhà cung cấp ngoài không?
- Quy tắc lựa chọn, consent hoặc hạn chế xử lý nào có hiệu lực tại thời điểm quyết định?
- Dữ liệu được giữ ở đâu, theo thời hạn nào và sẽ được xử lý thế nào khi có yêu cầu xóa?

> **Truy vết có ý nghĩa về privacy không chỉ là “request đi qua máy chủ nào”, mà còn là “mục đích, dữ liệu, quyết định, bên nhận và kết quả của từng bước xử lý có thể được xác minh và giải thích hay không”.**

## 2. Hai loại yêu cầu cần truy vết, cùng một nguyên tắc

Trong sản phẩm phần mềm, từ “yêu cầu” có ít nhất hai cách hiểu quan trọng.

### 2.1. Yêu cầu nghiệp vụ hoặc tương tác sản phẩm

Ví dụ người học cập nhật email, hoàn thành bài, tải chứng chỉ, bật gợi ý hoặc gửi biểu mẫu hỗ trợ. Các yêu cầu này dẫn tới chuỗi xử lý dữ liệu cá nhân trong ứng dụng và hệ thống phụ trợ.

Truy vết cần trả lời:

- **Yêu cầu bắt đầu từ đâu?** Ai hoặc tác nhân nào khởi tạo?
- **Hệ thống quyết định thế nào?** Có kiểm tra quyền, mục đích và trạng thái lựa chọn không?
- **Dữ liệu đi đâu?** Các service, topic, kho và bên xử lý liên quan.
- **Kết quả có đúng không?** Một service ghi thành công chưa đồng nghĩa toàn bộ luồng đã hoàn tất.

### 2.2. Yêu cầu thực hiện quyền của chủ thể dữ liệu

Ví dụ người học yêu cầu được cung cấp thông tin, truy cập, sửa, xóa, phản đối hoặc rút lại sự đồng ý khi áp dụng. Đây là quy trình **điều phối thay đổi đối với việc xử lý dữ liệu**.

Truy vết cần trả lời:

- Khi nào đã tiếp nhận và xác minh người yêu cầu?
- Quyền, căn cứ xử lý và ngoại lệ nào được xem xét?
- Những nơi lưu dữ liệu nào thuộc phạm vi?
- Mỗi service, nhà xử lý đã phản hồi và thực hiện gì?
- Phần nào hoàn tất, phần nào chưa hoàn tất hoặc được giữ vì lý do phù hợp?
- Nội dung phản hồi cho người yêu cầu có khớp bằng chứng thực tế không?

Hai loại yêu cầu có thể dùng chung cách xác định **ID, event, data map, trạng thái tác vụ và bằng chứng**, nhưng mục đích, phạm vi truy cập và thời hạn giữ thông tin không mặc nhiên giống nhau.

## 3. Phân biệt các loại khả năng truy vết

| Khái niệm | Câu hỏi chính | Ví dụ | Giới hạn nếu chỉ dùng riêng |
| --- | --- | --- | --- |
| **Distributed tracing** | Request đi qua những service/span nào, mất bao lâu? | Gateway → Learning → Broker → Notification | Không tự biết trường dữ liệu, mục đích hợp lệ, bản sao lâu dài hoặc vendor dùng dữ liệu để làm gì. |
| **Application audit trail** | Hành động/đổi trạng thái nào đã được ghi nhận, ai hoặc service nào thực hiện? | Tài khoản cập nhật tiến độ lúc 09:00, bởi service được xác thực | Có thể không ghi phạm vi dữ liệu gửi đi hoặc hoạt động sau đó ở bên thứ ba. |
| **Data lineage** | Tập dữ liệu/giá trị được biến đổi từ nguồn nào và tới sản phẩm dữ liệu nào? | Event tiến độ → bảng thống kê tháng → dashboard | Không nhất thiết ghi căn cứ/mục đích, quyền hoặc kết quả xử lý yêu cầu của cá nhân. |
| **Data flow map** | Dữ liệu cá nhân di chuyển qua những ranh giới và nơi nhận nào? | Learning → Analytics → Warehouse → BI | Sơ đồ thiết kế không chứng minh từng lần truyền đã diễn ra. |
| **Processing record** | Hoạt động xử lý có mục đích, căn cứ, chủ sở hữu, bên nhận, thời hạn nào? | “Cập nhật tiến độ học tập” và các tập trường tối thiểu | Hồ sơ chính sách không chứng minh từng tác vụ đã chạy đúng. |
| **Rights request tracking** | Yêu cầu dữ liệu của người dùng được nhận, quyết định và thực hiện ra sao? | Ticket xóa → task các service → xác nhận/ngoại lệ | Không thể đầy đủ nếu thiếu bản đồ nơi lưu và bằng chứng service. |
| **Privacy decision record** | Tại thời điểm xử lý, điều kiện nào được đánh giá và quyết định gì? | Kiểm tra consent cho `marketing_email` → DENY | Nếu không ghi version/context, khó giải thích vì sao quyết định lúc đó khác hiện tại. |

Một giải pháp trưởng thành cần **kết nối các góc nhìn**. Không nên cố nhét toàn bộ nội dung cá nhân vào một hệ thống log tập trung vì điều đó lại tạo rủi ro theo dõi và lộ dữ liệu.

### Định nghĩa làm việc

**Truy vết từ yêu cầu đến xử lý** là khả năng liên kết một yêu cầu hoặc sự kiện khởi đầu với các hoạt động xử lý dữ liệu có liên quan, trạng thái, bằng chứng và trách nhiệm tương ứng, sao cho tổ chức có thể:

- **Giải thích** điều đã làm bằng ngôn ngữ dễ hiểu;
- **Kiểm chứng** nội dung giải thích bằng dữ liệu vận hành phù hợp;
- **Đối soát** các bước hoặc bên nhận chưa hoàn tất;
- **Phát hiện** việc xử lý vượt phạm vi mục đích hay thiếu kiểm soát;
- **Thực hiện quyền** của cá nhân trong điều kiện pháp luật áp dụng.

## 4. Một kiến trúc minh họa: từ yêu cầu đến nhiều nơi nhận

~~~mermaid
flowchart LR
    U["Người học<br/>Web / Mobile"] --> GW["API Gateway"]
    GW --> AUTH["Auth / Policy Check"]
    AUTH --> LEARN["Learning Service"]
    LEARN --> DB[("Learning DB")]
    LEARN --> OUT["Transactional Outbox"]
    OUT --> BROKER["Event Broker"]
    BROKER --> ANA["Analytics Consumer"]
    BROKER --> NOTI["Notification Consumer"]
    BROKER --> REC["Recommendation Consumer"]
    ANA --> WH[("Analytics Warehouse")]
    NOTI --> MAIL["Email Provider"]
    REC --> RDB[("Recommendation Store")]
    GW -.-> OBS[("Observability<br/>metadata tối thiểu")]
    LEARN -.-> OBS
    ANA -.-> OBS
    NOTI -.-> OBS
    LEARN --> BAK[("Backup / Snapshot")]
~~~

Một service map như trên tạo ra các **đường xử lý tiềm năng**. Để trả lời “đã xử lý gì trong yêu cầu cụ thể này?”, cần kết hợp:

1. **Danh mục luồng dữ liệu đã được duyệt**: node, edge, trường, mục đích, bên nhận, nơi lưu.
2. **Bằng chứng runtime**: yêu cầu, quyết định, event được phát, consumer nhận/xử lý và kết quả.
3. **Bằng chứng quyền/mục đích**: chính sách, lựa chọn hoặc căn cứ xử lý nào được đánh giá ở thời điểm đó.
4. **Bằng chứng vòng đời**: dữ liệu dẫn xuất, bản sao, thời hạn giữ và hoạt động xóa/hạn chế sau này.
5. **Phản hồi đã kiểm chứng**: trình bày cho đúng người nhận, với phạm vi phù hợp và không làm lộ bí mật của người khác.

Ví dụ, dòng log `publish_success=true` chỉ chứng minh **publisher đã gửi hoặc broker đã xác nhận** theo semantics hệ thống; nó không mặc nhiên chứng minh Analytics Consumer đã ghi vào warehouse, Notification Consumer đã gửi email hoặc nhà cung cấp đã xóa bản sao.

## 5. Các định danh cần có để ghép chuỗi xử lý

Một sai lầm phổ biến là dùng `user_id` hoặc email làm khóa duy nhất trong mọi log. Làm vậy tăng khả năng theo dõi cá nhân qua nhiều hệ thống mà vẫn không giải quyết được tình huống một yêu cầu có nhiều retry hoặc phát sinh nhiều event.

### 5.1. Các khóa và vai trò

| Định danh | Dùng để làm gì? | Quy tắc thiết kế |
| --- | --- | --- |
| `request_id` | Gắn một yêu cầu API/HTTP hoặc một lần tương tác với xử lý tương ứng | Tạo ở điểm tin cậy, tránh dùng email hoặc dữ liệu nhạy cảm trong ID. |
| `trace_id` | Ghép các span kỹ thuật trong một chuỗi gọi | Có thể thay đổi ranh giới khi qua async; không coi nó là hồ sơ privacy hoàn chỉnh. |
| `operation_id` | Theo dõi một nghiệp vụ logic có thể qua nhiều request và service | Tách khỏi ID request ngắn hạn; cần owner và giới hạn phạm vi. |
| `event_id` | Xác định một sự kiện được phát; chống xử lý trùng | Có giá trị ổn định khi retry cùng sự kiện. |
| `causation_id` | Chỉ ra sự kiện/hành động trực tiếp tạo ra sự kiện hiện tại | Giúp dựng quan hệ nguyên nhân, không chỉ trùng thời gian. |
| `correlation_id` | Ghép nhiều event/tác vụ thuộc cùng một quy trình | Có thể dùng operation ID nhưng phải có quy tắc rõ. |
| `subject_ref` | Liên hệ hoạt động xử lý tới chủ thể dữ liệu khi thật sự cần | Là dữ liệu có thể liên kết cá nhân; hạn quyền, hạn xuất và không mặc định đưa vào trace công khai. |
| `privacy_request_id` | Theo dõi một yêu cầu thực hiện quyền của chủ thể dữ liệu | Chỉ những service có nhiệm vụ mới truy cập được thông tin chủ thể. |
| `policy_version` / `purpose_id` | Gắn hoạt động với quyết định hoặc mục đích đã duyệt | Giúp giải thích theo bối cảnh lịch sử; không tin chuỗi mục đích do client tự khai. |

**Ví dụ:** một thao tác “Hoàn thành bài” có `operation_id` duy nhất, request HTTP đầu tiên có `request_id` riêng, khi phát `lesson.completed` sẽ tạo `event_id`, và một số consumer nhận cùng `event_id` nhưng có `processing_attempt_id` hoặc kết quả riêng.

### 5.2. Tách ID kỹ thuật và định danh cá nhân

Có thể lưu `operation_id` trong log kỹ thuật và giữ phép ánh xạ từ operation tới chủ thể trong một kho giới hạn quyền, với thời hạn hợp lý. Người xem dashboard độ trễ không cần nhìn thấy email hoặc tên người học.

Tuy nhiên, **mã giả danh không tự tạo vô danh hóa**: nếu vẫn có thể liên kết ID với tài khoản, dữ liệu liên quan có thể vẫn là dữ liệu cá nhân, cần bảo vệ theo quy định áp dụng.

### 5.3. Dòng thời gian minh họa

~~~text
09:00:00.010Z  request_id=REQ-123  operation_id=OP-731
               Gateway nhận yêu cầu hoàn thành bài
09:00:00.018Z  policy_decision=ALLOW  purpose=course_progress
               Kiểm tra quyền và phạm vi xử lý
09:00:00.045Z  operation_id=OP-731  data_write=COMMITTED
               Learning Service ghi tiến độ
09:00:00.052Z  event_id=EVT-88    causation_id=OP-731
               Outbox chuyển sự kiện cho broker
09:00:00.110Z  consumer=analytics   event_id=EVT-88  result=APPLIED
               Sự kiện được xử lý tại analytics
09:00:00.135Z  consumer=notification event_id=EVT-88 result=SKIPPED
               Không gửi email do điều kiện thông báo
09:00:00.160Z  consumer=recommendation event_id=EVT-88 result=APPLIED
               Tạo gợi ý theo chính sách và dữ liệu cần thiết
~~~

Các mốc và ID đều giả định. Điểm quan trọng: **kết quả SKIPPED cũng cần được hiểu đúng**; nó không phải lỗi gửi email và không phải bằng chứng rằng người dùng từng đồng ý nhận email.

## 6. Mỗi hoạt động xử lý cần metadata gì để giải thích được?

Không nên ghi toàn bộ payload cá nhân vào audit log. Thay vào đó, dùng metadata mô tả **hành động và quyết định**, kết hợp với schema/registry đã được quản lý.

| Trường | Ý nghĩa | Lưu ý riêng tư |
| --- | --- | --- |
| `activity_id` | Định danh một hoạt động xử lý cụ thể | Không mã hóa định danh cá nhân vào chuỗi ID. |
| `operation_id` / `event_id` | Nối từ yêu cầu gốc và các tác vụ phát sinh | Giới hạn nơi xuất các ID có khả năng liên kết rộng. |
| `processing_activity_id` | Liên kết tới hồ sơ hoạt động xử lý được duyệt | Bản ghi hồ sơ có version và owner. |
| `purpose_id` | Mục đích xử lý | Mục đích phải được xác định thực tế, không chỉ là nhãn do caller tự nhập. |
| `policy_decision` | ALLOW, DENY, SKIP hoặc REVIEW | Lưu phiên bản policy và lý do quyết định ở mức phù hợp. |
| `data_category` / `schema_version` | Loại dữ liệu và các trường được trao đổi theo hợp đồng | Ưu tiên metadata về schema, không lưu giá trị nhạy cảm. |
| `source` / `destination` | Service gửi, bên nhận, ranh giới dữ liệu | Phân biệt publish, receive, process và persist. |
| `action` / `result` | Đọc, ghi, chia sẻ, biến đổi, xóa; kết quả đã thực hiện | Tránh “SUCCESS” chung chung không rõ thành công ở bước nào. |
| `occurred_at` / `recorded_at` | Mốc xảy ra và mốc ghi tại hệ thống | Có thể có độ trễ; xác định nguồn tin cậy và múi giờ. |
| `retention_policy_ref` | Chính sách lưu giữ ở đích | Không lấy timestamp tạo dữ liệu làm thời hạn giữ. |
| `owner` / `evidence_ref` | Người/nhóm chịu trách nhiệm và nơi có bằng chứng | Bằng chứng riêng cần kiểm soát truy cập. |

Một ví dụ JSON cho **bằng chứng xử lý ở mức metadata**:

~~~json
{
  "activity_id": "ACT-9001",
  "operation_id": "OP-731",
  "causation_id": "EVT-88",
  "processing_activity_id": "progress_analytics",
  "purpose_id": "monthly_completion_reporting",
  "purpose_policy_version": "2026.11",
  "service": "analytics-consumer",
  "recipient": "learning-warehouse",
  "schema": "learning.completed.v2",
  "data_categories": [
    "pseudonymous_learner_reference",
    "course_reference",
    "completion_month"
  ],
  "action": "WRITE_DERIVED_RECORD",
  "result": "APPLIED",
  "recorded_at": "2026-11-30T02:00:00.110Z",
  "retention_policy_ref": "ANALYTICS_POLICY_APPROVED_VERSION",
  "evidence_ref": "audit/ACT-9001"
}
~~~

Dữ liệu trên minh họa, không đại diện một hệ thống thật. `retention_policy_ref` phải trỏ tới chính sách có hiệu lực; không chỉ là một tên dễ đọc. Nếu hệ thống dùng `learner_ref` trong bảng đích, vẫn cần có quyền và quy trình thực hiện quyền tương ứng.

## 7. Từ “đã được phép” đến “đã được xử lý”: ba lớp bằng chứng

Để giải thích trung thực, phân biệt rõ:

### 7.1. Bằng chứng thiết kế và phê duyệt

Mô tả *được phép dự kiến làm gì*: mục đích, loại dữ liệu, bên nhận, căn cứ xử lý, lựa chọn áp dụng, TTL, hợp đồng dịch vụ, vùng lưu. Nguồn có thể gồm data contract, processing record, architecture review và chính sách đã duyệt.

### 7.2. Bằng chứng quyết định tại thời điểm chạy

Mô tả *đã quyết định gì ngay trước khi thực hiện*: kiểm tra quyền truy cập, mục đích, tình trạng lựa chọn, giới hạn xử lý, phiên bản chính sách và kết quả.

Ví dụ một batch chỉ được chạy nếu mục đích `optional_marketing` có điều kiện hợp lệ. Một audit record `policy_decision=ALLOW` cần gắn đúng policy revision và thời điểm, không chỉ ghi `allowed=true`.

### 7.3. Bằng chứng thực thi và kết quả

Mô tả *đã thực sự làm gì*: đọc bản ghi, ghi bền dữ liệu dẫn xuất, tạo outbound request, vendor chấp nhận, gửi email, xóa index hoặc xác nhận ngoại lệ.

| Bằng chứng | Có thể khẳng định | Chưa thể tự khẳng định |
| --- | --- | --- |
| API trả HTTP 200 | Endpoint đã trả thành công theo giao ước | Mọi consumer async đã hoàn tất. |
| Producer publish thành công | Message được gửi/ghi theo semantics broker | Bên nhận đã xử lý dữ liệu hoặc không lưu bản sao. |
| Consumer nhận message | Consumer có quyền nhận và đã thấy message | Đã commit kết quả nghiệp vụ. |
| Consumer commit transaction | Tác vụ ghi/biến đổi đã hoàn tất ở kho cụ thể | Mọi nơi nhận khác đã hoàn tất. |
| Vendor API trả accepted | Vendor đã nhận/yêu cầu xử lý theo hợp đồng API | Họ đã hoàn thành/xóa dữ liệu nếu không có chứng cứ riêng. |
| Lệnh xóa DB thành công | Bản ghi phù hợp đã được xử lý tại DB nguồn | Cache, warehouse, log, backup và đối tác đã được xử lý. |
| Ticket chuyển trạng thái CLOSED | Quy trình nội bộ kết thúc | Kết quả thực tế đúng nếu không có đối soát. |

**Giải thích có trách nhiệm** không biến “dự kiến” thành “đã làm” hoặc “gửi yêu cầu” thành “đã hoàn thành”.

## 8. Truy vết xuyên service boundary, broker và xử lý bất đồng bộ

Một luồng bất đồng bộ không có quan hệ 1–1 giữa request và event. Một request có thể sinh nhiều event, một event có nhiều consumer, một consumer có thể retry nhiều lần, và một batch có thể xử lý hàng nghìn bản ghi.

### 8.1. Quan hệ nhân quả, không chỉ tương quan thời gian

Nếu hai service có cùng timestamp gần nhau, chưa chắc một service gây ra sự kiện ở service kia. Hãy ghi **causation link** có thể kiểm chứng:

- Request `REQ-123` tạo operation `OP-731`.
- Operation `OP-731` ghi tiến độ và tạo event `EVT-88`.
- Event `EVT-88` được Consumer A và B nhận.
- Consumer A tạo derived record `D-08`, Consumer B tạo tác vụ gửi `SEND-55`.

Điều này giúp phân biệt luồng nghiệp vụ thật với các sự kiện tình cờ xảy ra cùng lúc.

### 8.2. Các trạng thái cần ghi

Với mỗi consumer/đích, có thể dùng các trạng thái mang nghĩa rõ:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Có tác vụ nhưng chưa bắt đầu thực hiện. |
| `DISPATCHED` | Đã gửi tới hàng đợi/đầu nhận theo semantics cụ thể. |
| `RECEIVED` | Consumer đã nhận hoặc lấy được công việc. |
| `APPLIED` | Biến đổi/ghi dữ liệu đã commit theo định nghĩa của tác vụ. |
| `SKIPPED` | Đã chủ động bỏ qua với lý do phù hợp, ví dụ không đủ điều kiện mục đích. |
| `FAILED_RETRYABLE` | Lỗi có thể thử lại; chưa tuyên bố hoàn tất. |
| `FAILED_PERMANENT` | Không tự thử lại được; cần can thiệp. |
| `EXPIRED` | Tác vụ hết hiệu lực theo chính sách và đã được xử lý như định nghĩa. |
| `COMPENSATED` | Đã thực hiện tác vụ bù, nhưng cần kiểm tra điều gì đã được đảo ngược. |

Có thể đặt tên khác, nhưng trạng thái phải có định nghĩa rõ ở cấp nghiệp vụ. `SKIPPED` vì thiếu consent cần khác `FAILED` do hệ thống không thể kiểm tra consent.

### 8.3. Retry, idempotency và dead-letter queue

Khi consumer xử lý thất bại, message có thể được gửi lại. Để tránh ghi trùng tiến độ hoặc gửi email nhiều lần:

- Mỗi event có `event_id` ổn định cho các lần thử lại cùng sự kiện.
- Consumer dùng idempotency key phù hợp với tác vụ.
- Ghi kết quả thực thi theo consumer/đích, không coi ack broker là đủ.
- DLQ có owner, hạn lưu, quyền truy cập và đường xử lý lỗi.
- Khi replay, kiểm tra **trạng thái quyền/mục đích hiện hành** nếu hoạt động tương lai phụ thuộc vào điều kiện đó.

Ví dụ một email marketing đã nằm trong queue trước khi người dùng rút lại consent. Nếu gửi sau khi trạng thái rút lại có hiệu lực, worker cần kiểm tra lại điều kiện trước khi gửi, trong phạm vi áp dụng; không thể chỉ dựa vào snapshot consent tại lúc enqueue.

### 8.4. Batch job và truy vết theo tập dữ liệu

Không phải lúc nào cũng phù hợp để tạo một trace span chứa ID của từng người trong batch hàng triệu bản ghi. Một cách tiếp cận cân bằng:

- Dùng `batch_id`, `dataset_version`, `source_snapshot_ref` và `processing_policy_version` ở mức công việc.
- Lưu cơ chế tìm bản ghi thuộc batch trong kho nghiệp vụ được bảo vệ nếu thật sự cần.
- Ghi số bản ghi đọc/ghi/thất bại, phạm vi thời gian, phân loại dữ liệu và đích, thay vì xuất toàn bộ danh sách cá nhân vào log.
- Dùng data lineage cho phép nối từ dataset nguồn đến dataset dẫn xuất.

**Mức truy vết cần tương xứng:** biết đủ để khắc phục lỗi và giải trình theo nghĩa vụ, nhưng không tạo một hệ thống quan sát tập trung có thể giám sát mọi hoạt động cá nhân.

## 9. Kết nối truy vết với mục đích xử lý và thông báo minh bạch

Truy vết runtime trả lời “đã làm gì”. Một thông báo quyền riêng tư phải giúp người dùng hiểu **vì sao và theo điều kiện nào**. Hai lớp này cần cùng một ngôn ngữ và cùng định danh mục đích.

### 9.1. Mapping một mục đích tới đường xử lý

| Mục đích đã xác định | Dữ liệu có thể cần | Luồng xử lý được xem xét | Khả năng giải thích |
| --- | --- | --- | --- |
| Duy trì tiến độ học | Mã người học, bài học, trạng thái | Client → Learning Service → Learning DB | “Tiến độ được lưu để bạn tiếp tục học.” |
| Thống kê hoàn thành khóa | Chỉ số hoặc dữ liệu tối thiểu cho phép tính số nhóm | Learning → Analytics → báo cáo | “Chúng tôi tạo số liệu tổng hợp về mức độ hoàn thành.” |
| Gợi ý tùy chọn | Tín hiệu học phù hợp khi điều kiện xử lý cho phép | Learning → Recommendation | “Chúng tôi dùng tiến độ của bạn để đề xuất bài tiếp theo khi điều kiện áp dụng được đáp ứng.” |
| Gửi thông báo khóa học | Địa chỉ nhận và nội dung tối thiểu | Notification → nhà cung cấp email | “Nhà cung cấp gửi thông báo thay mặt dịch vụ.” |
| Bảo vệ tài khoản | Sự kiện đăng nhập và tín hiệu bảo mật cần thiết | Gateway → Security Monitoring | “Chúng tôi xử lý tín hiệu để phát hiện hành vi truy cập bất thường.” |

Mỗi dòng cần có **hồ sơ hoạt động xử lý**, chủ sở hữu, căn cứ xử lý, nhóm dữ liệu, bên nhận, thời hạn và điều kiện áp dụng được đánh giá. Không suy từ tên service hoặc bảng dữ liệu rằng mọi mục đích đều hợp lệ.

### 9.2. Câu hỏi trước khi nói “chúng tôi chỉ dùng dữ liệu để…”

- Có SDK client gửi thêm dữ liệu tới nhà cung cấp phân tích không?
- Có request/response body, URL chứa ID hoặc tài liệu được ghi vào APM và support tool không?
- Một event đã được thêm consumer mới chưa được cập nhật vào data map không?
- Có luồng ETL tạo kho kết hợp mới cho mục đích khác không?
- Nhà xử lý có sử dụng payload cho hoạt động riêng theo hợp đồng/cấu hình không?
- Bản sao lưu hoặc vùng dự phòng có ở nơi khác địa điểm chính không?

**Tính minh bạch cần được đối chiếu với hiện thực hệ thống**, không chỉ với bản thiết kế ban đầu hoặc mô tả của một nhóm.

### 9.3. Khi thay đổi mục đích hoặc bên nhận

Nếu dữ liệu tiến độ từ mục đích phục vụ học tập được chuyển sang lập hồ sơ quảng cáo, đó có thể là **xử lý cho mục đích mới**. Truy vết phải gắn được phiên bản quyết định/privacy notice và hoạt động thực tế, đồng thời kích hoạt đánh giá căn cứ, tính tương thích, tối thiểu hóa, minh bạch và các quyền liên quan.

## 10. Yêu cầu quyền dữ liệu: từ một ticket đến kết quả xác minh được

Giả sử người học gửi yêu cầu xóa dữ liệu cá nhân khi đủ điều kiện. Hệ thống có thể ghi `PRIV-900` là mã yêu cầu, nhưng mã đó chỉ hữu ích nếu nối được tới các việc sau:

1. Tiếp nhận và phân loại đúng loại quyền.
2. Xác minh người yêu cầu hoặc tư cách đại diện khi cần.
3. Xác định luật, căn cứ, ngoại lệ và phạm vi dữ liệu được xử lý.
4. Lập danh sách hệ thống đang giữ dữ liệu tương ứng.
5. Phát tác vụ cho từng chủ sở hữu dữ liệu hoặc nhà xử lý.
6. Theo dõi trạng thái, lỗi, retry, ngoại lệ, bản sao phụ trợ và hậu quả khôi phục backup.
7. Đối soát và phê duyệt nội dung phản hồi phù hợp.
8. Gửi phản hồi đúng người, đúng kênh, theo thời hạn áp dụng.
9. Lưu bằng chứng tối thiểu của việc giải quyết và xử lý theo chính sách lưu giữ.

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant P as Privacy Intake
    participant R as Rights Coordinator
    participant A as Account Service
    participant L as Learning Service
    participant W as Analytics
    participant V as Vendor/Processor
    U->>P: Gửi yêu cầu quyền dữ liệu
    P->>P: Tạo request ID và ghi thời điểm nhận
    P->>R: Xác minh + xác định phạm vi quyền
    R->>R: Map nguồn/đích dữ liệu, ngoại lệ
    par Các tác vụ liên quan
      R->>A: Xử lý phần tài khoản đủ điều kiện
      R->>L: Xử lý phần tiến độ đủ điều kiện
      R->>W: Xử lý bản sao/derived data phù hợp
      R->>V: Phối hợp theo nghĩa vụ/hợp đồng
    end
    A-->>R: Kết quả + bằng chứng
    L-->>R: Kết quả + bằng chứng
    W-->>R: Kết quả/ngoại lệ
    V-->>R: Xác nhận/ngoại lệ
    R->>R: Đối soát, xử lý lỗi và ngoại lệ
    R-->>P: Kết quả tổng hợp có thể giải trình
    P-->>U: Phản hồi đúng phạm vi đã kiểm chứng
~~~

**Lưu ý:** không phải mọi yêu cầu đều dẫn tới xóa tất cả dữ liệu ngay. Quyền cụ thể, căn cứ giữ tiếp, ngoại lệ và thời hạn tùy luật áp dụng. Việc truy vết cần lưu **kết quả và lý do** cho từng đích mà không tạo thêm bản sao hồ sơ không cần thiết.

### 10.1. Bảng trạng thái theo đích

| Task | Kho/bên nhận | Tác vụ | Trạng thái | Bằng chứng/kết quả |
| --- | --- | --- | --- | --- |
| T01 | Account DB | Xử lý dữ liệu hồ sơ đủ điều kiện | APPLIED | `evidence_ref=E01` |
| T02 | Learning DB | Xử lý tiến độ liên quan | APPLIED | `evidence_ref=E02` |
| T03 | Search Index | Xóa chỉ mục liên quan | APPLIED | `evidence_ref=E03` |
| T04 | Warehouse | Đánh giá/loại phần dữ liệu còn liên kết cá nhân | IN_PROGRESS | Có owner và thời điểm review tiếp |
| T05 | Email Provider | Yêu cầu dừng sử dụng/xóa phù hợp | AWAITING_CONFIRMATION | `vendor_request_ref=V01` |
| T06 | Backup | Áp chính sách hết hạn và bảo vệ sau restore | CONTROLLED_BY_POLICY | Đã ghi quy tắc không tái đưa dữ liệu bị xóa hợp lệ vào xử lý |

Số liệu chỉ để minh họa. Quy trình không được kết luận “xóa hoàn tất mọi nơi” khi T04 hoặc T05 còn chờ. Trạng thái `CONTROLLED_BY_POLICY` không được dùng để che việc không có chính sách hoặc không thể xử lý nghĩa vụ; cần có nội dung, trách nhiệm và bằng chứng thực tế.

### 10.2. Thời gian và quyền của cá nhân

Hồ sơ nên phân biệt `received_at`, `verification_requested_at`, `verified_at`, `decision_at`, `completed_at` và `responded_at` khi cần. Thời hạn áp dụng phụ thuộc loại quyền, luật và trường hợp; **không tự tạo một mốc thống nhất cho mọi thị trường**.

Nếu người dùng phản đối xử lý cho tiếp thị trực tiếp trong khuôn khổ GDPR, hành động tiếp theo khác với yêu cầu truy cập hồ sơ. Nếu người dùng rút lại sự đồng ý, điều đó cần được quản lý theo **mục đích** và thời điểm có hiệu lực, không đồng nghĩa tự động xóa mọi dữ liệu còn được giữ hợp lệ cho mục đích khác.

## 11. Truy vết các quyết định mà người dùng cần được giải thích

Bên cạnh “dữ liệu đã đi đâu”, còn có câu hỏi **“tại sao hệ thống đưa ra kết quả này?”**.

Ví dụ `Recommendation Service` gợi ý một khóa học. Để giải thích đúng mức, có thể cần biết:

- **Mục đích sử dụng**: gợi ý lộ trình học hay một hoạt động tiếp thị riêng?
- **Nhóm tín hiệu chính**: khóa đã hoàn thành, chủ đề người dùng chọn hay đặc trưng hành vi?
- **Phiên bản thuật toán/quy tắc** được sử dụng.
- **Quy tắc loại trừ/đủ điều kiện**: có loại các khóa đã học không, có giới hạn độ tuổi/khu vực được xác định hợp lệ không?
- **Mức độ ảnh hưởng đến cá nhân**: chỉ là gợi ý, hay là quyết định có hậu quả đáng kể?
- **Cơ chế sửa sai/kiểm soát**: người dùng có thể cập nhật sở thích hoặc yêu cầu xem xét khi áp dụng không?

### 11.1. Bằng chứng giải thích không nhất thiết phải là toàn bộ dữ liệu

Một cách làm phù hợp là lưu `decision_id`, `model_version`, `feature_set_version`, `purpose_id`, các **nhóm lý do chính** đã được đánh giá và outcome, thay vì sao chép toàn bộ vector đặc trưng hay văn bản cá nhân vào audit log.

Ví dụ:

~~~json
{
  "decision_id": "DEC-447",
  "operation_id": "OP-731",
  "decision_type": "suggest_next_course",
  "purpose_id": "learning_recommendations",
  "policy_version": "P-2026-11",
  "model_version": "rec-v5",
  "feature_categories": [
    "completed_topics",
    "selected_interests"
  ],
  "outcome": "SHOW_SUGGESTION",
  "reason_codes": [
    "related_to_completed_topic",
    "matches_selected_interest"
  ],
  "recorded_at": "2026-11-30T02:00:00.160Z"
}
~~~

Đây là ví dụ metadata, không chứng minh rằng một mô hình thực tế nhất thiết đã dùng các đặc trưng trên hoặc có độ giải thích tương ứng. Nếu sử dụng mô hình phức tạp, **reason codes phải dựa trên phương pháp kiểm tra phù hợp**, không bịa một lý do dễ nghe sau khi đã có kết quả.

### 11.2. Giới hạn của giải thích kỹ thuật

“Model v5 tạo score 0,78” không phải giải thích dễ hiểu cho người học. Ngược lại, “Hệ thống nghĩ bạn giỏi hơn người khác” có thể sai hoặc gây tác động bất lợi nếu không có bằng chứng.

Một lời giải thích phù hợp cần cân bằng **tính dễ hiểu, độ chính xác, mức ảnh hưởng và nghĩa vụ pháp lý**. Với những quyết định tự động có hậu quả pháp lý hoặc tương tự đáng kể, có thể phát sinh nghĩa vụ bổ sung theo quy định áp dụng; không thể chỉ gửi một đoạn reason code chung là đủ.

## 12. Privacy by Design: thiết kế truy vết mà không biến log thành kho giám sát

Truy vết tốt và tối thiểu hóa dữ liệu **không mâu thuẫn** nếu tách lớp bằng chứng, mục đích và quyền.

### 12.1. Bốn lớp lưu trữ có trách nhiệm

| Lớp | Nội dung | Quyền và retention |
| --- | --- | --- |
| **Telemetry vận hành** | `trace_id`, span, latency, lỗi, tên service | Giảm định danh cá nhân; hạn quyền kỹ thuật và giữ theo mục đích giám sát. |
| **Audit xử lý** | Loại hành động, mục đích, chính sách, đích và kết quả | Hạn quyền theo trách nhiệm giải trình, hạn lưu được duyệt. |
| **Kho nghiệp vụ** | Hồ sơ, tiến độ, dữ liệu cần phục vụ chức năng | Truy cập theo tài nguyên và mục đích, vòng đời riêng. |
| **Privacy evidence** | Kết quả xử lý quyền, bản tham chiếu tới bằng chứng, ngoại lệ | Hạn chế quyền, không lưu bản sao toàn bộ hồ sơ trừ khi cần thiết và hợp lệ. |

Từ một `trace_id` ở lớp telemetry, người không có quyền không nên suy ra danh tính và lịch sử học chi tiết chỉ bằng truy vấn log tập trung.

### 12.2. Trường nên hạn chế hoặc tránh trong log

- Mật khẩu, access/refresh token, OTP, cookie phiên và bí mật xác thực.
- Nội dung request/response chứa hồ sơ người dùng khi không cần để điều tra lỗi.
- Email, số điện thoại, địa chỉ, ngày sinh, số định danh cá nhân.
- Nội dung ticket hỗ trợ, phản hồi sức khỏe, dữ liệu trẻ em hoặc văn bản riêng tư.
- Tọa độ chính xác và hành trình thiết bị nếu không phải mục đích kiểm soát được đánh giá.
- URL query chứa thông tin cá nhân hoặc mã truy cập; stack trace vô tình in payload.
- Tham số/tín hiệu mô hình quá chi tiết có thể tiết lộ dữ liệu suy luận cá nhân.

Không có nghĩa cấm mọi log chứa dữ liệu cá nhân: một số hoạt động an ninh, kiểm toán hoặc điều tra có thể cần thông tin chi tiết ở mức phù hợp. Khi đó phải có **mục đích, căn cứ xử lý, giới hạn trường, bảo vệ truy cập và thời gian giữ rõ**.

### 12.3. Một bản mô tả audit metadata

~~~yaml
audit_event_type: personal_data_processing
processing_activity_id: progress_update
purpose_id: course_progress
operation_ref: OP-731
trace_ref: TRACE-31
source_service: learning_service
destination_service: learning_database
action: update_completion
result: committed
data_categories:
  - learning_progress
schema_version: "2.0"
policy_version: "2026.11"
timestamp_utc: "2026-11-30T02:00:00.045Z"
subject_linkage:
  stored_in_restricted_context: true
  exposed_in_operational_log: false
retention_policy: approved_audit_retention
review_owner: learning_privacy_owner
~~~

Đây là mẫu dữ liệu để minh họa. Trường `approved_audit_retention` phải được thay bằng chính sách thực tế đã được duyệt. Không mặc định đặt `subject_linkage.stored_in_restricted_context=true` có nghĩa dữ liệu trở thành vô danh: vẫn có khả năng nối với người dùng.

## 13. Tính toàn vẹn và độ tin cậy của bằng chứng

Một hệ thống truy vết có thể ghi nhiều event nhưng vẫn không đáng tin nếu người có quyền sửa được quá khứ, bỏ qua các thao tác hoặc thay đổi clock.

### 13.1. Ba thuộc tính phải được đánh giá

**Tính đầy đủ tương đối với mục đích:** biết những luồng nào cần ghi bằng chứng và cách phát hiện khi thiếu. Không cần ghi mọi CPU instruction, nhưng không được bỏ những bước quan trọng như chuyển dữ liệu cho vendor hoặc thực hiện yêu cầu xóa.

**Tính chính xác ngữ nghĩa:** tên event và trạng thái phải phản ánh thao tác thực sự. `DELETION_REQUESTED` không phải `DELETION_COMPLETED`. `HTTP_200` chưa chắc là `PROCESSING_APPLIED`.

**Tính toàn vẹn:** có quyền sửa/ghi, dấu vết thay đổi, cơ chế giám sát và biện pháp phát hiện can thiệp không hợp lệ phù hợp với mức độ rủi ro.

### 13.2. Kỹ thuật kiểm soát có thể dùng

- Phân quyền ghi/đọc audit riêng, tách nhiệm vụ vận hành và kiểm toán.
- Đồng hồ máy chủ được quản lý và ghi mốc UTC; phân biệt thời điểm nguồn và thời điểm ingest.
- Audit event có ID, schema version và trạng thái nhất quán.
- Transactional outbox hoặc cơ chế tương đương giúp đồng bộ thao tác nghiệp vụ và phát sự kiện.
- Bất biến có thời hạn hoặc phát hiện sửa đổi khi có nhu cầu chứng minh; vẫn phải hỗ trợ chính sách lưu giữ/xóa phù hợp.
- Định kỳ đối soát số tác vụ nguồn, event và kết quả ở consumer.
- Theo dõi thiếu log, lỗi ingest, lỗi đồng bộ và độ trễ vượt giới hạn.

**Băm hoặc chữ ký không chứng minh dữ liệu đầu vào là đúng sự thật**; chúng chỉ hỗ trợ chứng minh nội dung không bị thay đổi sau khi ghi theo cách cụ thể. Cũng không nên thiết kế một kho immutable vô thời hạn khiến nghĩa vụ xóa/giới hạn lưu trữ trở nên bất khả thi.

## 14. Truy vết tới nhà cung cấp, kho phân tích, backup và dữ liệu dẫn xuất

Truy vết thường dừng ở nơi tổ chức **gửi request ra ngoài**, trong khi người dùng lại quan tâm điều xảy ra sau khi bên khác nhận dữ liệu.

### 14.1. Nhà cung cấp ngoài

Với một nhà cung cấp email, bằng chứng có thể có các mốc:

1. Notification Service tạo công việc gửi email cho mục đích cụ thể.
2. Kiểm tra lựa chọn và điều kiện xử lý trước khi gửi.
3. API phía nhà cung cấp trả kết quả tiếp nhận hoặc từ chối.
4. Nhà cung cấp gửi callback kết quả nếu dịch vụ có hỗ trợ.
5. Hợp đồng và hệ thống quản trị xác định thời hạn lưu, nhà thầu phụ và quy trình hỗ trợ quyền dữ liệu.
6. Khi có yêu cầu xóa hoặc dừng sử dụng phù hợp, tổ chức gửi yêu cầu và **theo dõi xác nhận**.

Không tuyên bố “nhà cung cấp đã xóa” chỉ dựa vào việc nội bộ xóa hàng đợi gửi. Cần biết semantics xác nhận và giới hạn của bằng chứng mà nhà cung cấp trả về.

### 14.2. Dữ liệu phân tích và mô hình dẫn xuất

Một bảng phân tích có thể gộp dữ liệu nhiều nguồn hoặc tạo ra điểm số. **Data lineage** giúp truy tìm dataset và phiên bản nguồn, các phép biến đổi, output và người dùng output.

Nếu kết quả vẫn có thể gắn với cá nhân, cần xem nó như dữ liệu cá nhân theo bối cảnh áp dụng; việc gọi `derived`, `hashed` hoặc `aggregated` không tự giải quyết khả năng nhận diện lại.

### 14.3. Backup và restore

Backup có thể chứa dữ liệu đã được xóa trên hệ thống hoạt động. Data map cần ghi rõ nơi có bản sao, hạn lưu, vùng lưu và kiểm soát restore. Khi phục hồi snapshot từ trước một yêu cầu xóa/rút lại có hiệu lực, quy trình cần **đối soát và tái áp dụng những thay đổi còn hiệu lực**, hoặc cơ chế tương đương, trước khi mở lại các luồng xử lý.

**Không hứa xóa ngay mọi byte trong mọi bản sao** nếu kiến trúc và luật áp dụng cho phép cơ chế backup khác. Nhưng phải giải thích đúng chính sách, hạn chế sử dụng backup ngoài mục đích phục hồi và có kiểm tra thực tế.

## 15. Một mẫu hồ sơ truy vết xuyên suốt

Giả sử người học yêu cầu được giải thích vì sao nhận email “Bạn đã hoàn thành khóa học Privacy”.

Hồ sơ có thể truy được chuỗi:

| Thành phần bằng chứng | Nội dung đã xác minh |
| --- | --- |
| **Yêu cầu nguồn** | `OP-731`: người học hoàn thành bài theo giao diện ứng dụng. |
| **Quyết định nghiệp vụ** | Learning Service chấp nhận thao tác, ghi tiến độ. |
| **Event** | `EVT-88`: phát `lesson.completed.v2` qua outbox/broker. |
| **Thông báo** | Notification Service nhận `EVT-88` và đánh giá có được phép gửi thông báo dịch vụ không. |
| **Dữ liệu gửi đi** | Email người nhận và biến mẫu cần thiết, theo data contract đã duyệt; không gửi toàn bộ lịch sử học. |
| **Nhà cung cấp** | Nhà cung cấp email nhận công việc `SEND-55`; trạng thái được xác minh theo callback/hợp đồng. |
| **Mục đích** | Thông báo về hoạt động hoàn thành khóa học, theo hồ sơ xử lý tương ứng. |
| **Thời hạn/bản sao** | Theo chính sách đã xác định cho log gửi và nhà xử lý. |
| **Giải thích cho người học** | “Sau khi bạn hoàn thành khóa học, hệ thống tạo thông báo theo điều kiện áp dụng và chuyển địa chỉ nhận cùng nội dung tối thiểu tới dịch vụ gửi email.” |

Nếu bằng chứng thực tế không cho thấy vendor đã phát email đến đích, câu giải thích cần phản ánh đúng mức chắc chắn: **đã yêu cầu gửi**, **đã được nhà cung cấp tiếp nhận**, hay **đã gửi thành công theo tín hiệu nhà cung cấp**. Không cần tiết lộ API key, cấu hình máy chủ hoặc dữ liệu người khác để giải thích.

### 15.1. Mô hình bằng chứng có thể kiểm toán

~~~json
{
  "privacy_explanation_case": "CASE-EXAMPLE-11",
  "source_operation": "OP-731",
  "requested_question": "why_was_notification_sent",
  "processing_chain": [
    {
      "step": "course_completion",
      "service": "learning",
      "result": "COMMITTED",
      "evidence_ref": "E-01"
    },
    {
      "step": "event_publication",
      "service": "event_outbox",
      "result": "PUBLISHED",
      "evidence_ref": "E-02"
    },
    {
      "step": "notification_policy",
      "service": "notification",
      "result": "ALLOWED",
      "policy_version": "2026.11",
      "evidence_ref": "E-03"
    },
    {
      "step": "provider_handoff",
      "service": "email_provider",
      "result": "ACCEPTED",
      "evidence_ref": "E-04"
    }
  ],
  "response_review": "REQUIRED",
  "response_status": "DRAFT"
}
~~~

Đây là **hồ sơ minh họa**, không có email hoặc payload riêng tư. Các `evidence_ref` phải trỏ được tới nguồn có phân quyền phù hợp. Trạng thái `ACCEPTED` được giữ đúng nghĩa, không bị đổi thành `DELIVERED` khi chưa có chứng cứ.

## 16. Phát hiện khoảng trống và sai lệch bằng kiểm thử

Bản đồ xử lý, log và hồ sơ quyết định có thể khác với hành vi triển khai. Vì vậy cần kiểm thử cả **đường đúng**, **đường lỗi** và **đường không được phép**.

| Tình huống | Cần xác minh | Lỗi thường gặp |
| --- | --- | --- |
| Người học hoàn thành bài | Có operation, commit, event, consumer outcome đúng | Chỉ thấy API 200, không biết event bị mất ở broker. |
| Marketing không có điều kiện xử lý phù hợp | Event bị chặn, ghi quyết định SKIP/DENY | Consumer gửi dữ liệu rồi mới kiểm tra quyền. |
| Rút lại sự đồng ý | Những job sau mốc hiệu lực không tiếp tục xử lý theo consent đã rút | Queue/cache cũ vẫn tiếp tục chạy. |
| Truy cập trái phép bị chặn | Lý do từ chối ở mức thích hợp, không lộ dữ liệu của người khác | Log lỗi ghi toàn bộ hồ sơ người dùng. |
| Retry cùng event | Không nhân đôi tác vụ, vẫn lưu thông tin các lần thử | Gửi thông báo trùng hoặc ghi thêm bản ghi. |
| Consumer mất kết nối lâu | Có trạng thái chờ, retry/DLQ và cảnh báo | Ticket đóng dù consumer chưa xử lý. |
| Vendor API nhận nhưng không xác nhận kết quả | Trạng thái không bị suy thành hoàn tất | Báo “đã gửi/xóa” chỉ vì vendor trả accepted. |
| Yêu cầu xóa được chấp nhận | Mọi đích thuộc phạm vi có kết quả/ngoại lệ, bằng chứng | Xóa DB chính nhưng bỏ search và warehouse. |
| Restore backup cũ | Không tái kích hoạt xử lý đã bị hạn chế hoặc dữ liệu đã xóa hợp lệ | Consent bị quay về GRANTED cũ. |
| Thay đổi API schema | Bản đồ luồng, mục đích và metadata được cập nhật | Thêm dữ liệu nhạy cảm vào payload mà audit không biết. |
| Thay đổi policy hoặc phiên bản notice | Quyết định có thể giải thích theo phiên bản có hiệu lực lúc đó | Dùng policy hiện tại để suy ngược quyết định cũ. |
| Điều tra truy vết | Người không có quyền không tra được subject identity từ telemetry | Bảng log tập trung trở thành công cụ theo dõi. |

### 16.1. Kiểm thử tính toàn vẹn của đường truy vết

Một bộ test tự động có thể xác minh các **bất biến**:

- Tác vụ xử lý dữ liệu nhạy cảm cần có `processing_activity_id` và `purpose_id` đã được duyệt.
- Event outbound thuộc diện theo dõi phải có đích và owner.
- Mỗi thao tác async thuộc luồng quyền dữ liệu phải có trạng thái cuối hoặc một vấn đề còn mở có trách nhiệm.
- Không đưa email/secret vào trường metadata log bị cấm theo policy.
- Lệnh xóa không được đánh dấu toàn quy trình `COMPLETED` khi còn task bắt buộc `FAILED_RETRYABLE` hoặc `AWAITING_CONFIRMATION`.
- Một thay đổi mục đích, schema, vendor hoặc thời hạn lưu phải kích hoạt review trước khi sử dụng.

Bất biến giúp phát hiện lỗi kỹ thuật; đánh giá tính hợp pháp của mục đích, tương xứng hoặc quyền của cá nhân vẫn cần bối cảnh và quyết định của người có trách nhiệm.

## 17. Chỉ số theo dõi chất lượng truy vết

Đo **mức có thể giải trình** thay vì chỉ đếm số dòng log.

| Chỉ số | Diễn giải | Cẩn trọng |
| --- | --- | --- |
| Tỷ lệ luồng dữ liệu có owner, purpose và bên nhận rõ | Mức bao phủ metadata quản trị | Không đồng nghĩa từng hoạt động là hợp lệ. |
| Tỷ lệ giao dịch nghiệp vụ quan trọng có operation và kết quả đầy đủ | Khả năng tìm từ yêu cầu đến thao tác | Không cần ghép ID người dùng vào mọi metric. |
| Tỷ lệ consumer có kết quả thực thi đối với event cần theo dõi | Phát hiện khoảng trống async | Phân biệt loại kết quả và semantics. |
| Số task quyền dữ liệu đang chờ, lỗi hoặc quá hạn | Khả năng xử lý xuyên service | Thời hạn theo luật áp dụng/loại yêu cầu. |
| Tỷ lệ kết quả phản hồi có bằng chứng tương ứng | Chống báo cáo sai “đã hoàn tất” | Kiểm tra chất lượng bằng chứng, không chỉ có đường dẫn. |
| Số luồng outbound/vendor chưa được cập nhật vào data map | Rủi ro chia sẻ ngoài dự kiến | Cần owner và kế hoạch sửa, không chỉ báo số. |
| Số phát hiện dữ liệu nhạy cảm xuất hiện trong log | Hiệu quả tối thiểu hóa telemetry | Phải xử lý sự cố và hạn xuất nội dung mẫu. |
| Tỷ lệ restore test giữ đúng trạng thái xóa/hạn chế | Khả năng bảo vệ quyền sau phục hồi | Thực hành kiểm chứng, không suy từ cấu hình backup. |
| Thời gian điều tra một hoạt động xử lý cụ thể | Năng lực truy tìm và giải thích | Không mở rộng quyền truy cập chỉ để giảm thời gian. |

Không tạo dashboard rộng cho phép quản lý tùy ý tìm “mọi hành vi của người học X”. Nếu cần tra cứu gắn với cá nhân để thực hiện quyền, hãy dùng **đường truy cập chuyên trách có xác minh, phân quyền và dấu vết**.

## 18. Đánh giá tác động quyền riêng tư khi tăng khả năng truy vết

Một dự án tăng quan sát thường đề xuất “thu mọi log, mọi event, mọi định danh vào một kho”. Điều này có thể cải thiện khả năng debug nhưng đồng thời **tăng khả năng theo dõi và kết hợp dữ liệu cá nhân**.

Nên xem xét Privacy Impact Assessment (PIA) hoặc Data Protection Impact Assessment (DPIA) khi phù hợp, nhất là nếu:

- Tạo ID dùng chung để nối mọi hoạt động của một cá nhân xuyên nhiều sản phẩm.
- Thu thêm clickstream, vị trí, địa chỉ IP, nội dung yêu cầu hoặc dữ liệu nhạy cảm để làm bằng chứng.
- Chuyển trace/log ra nhà cung cấp quan sát ngoài tổ chức hoặc khu vực xử lý mới.
- Dùng log an ninh/hỗ trợ cho một mục đích phân tích hành vi mới.
- Tăng thời gian giữ audit hoặc triển khai kho bất biến khó xóa.
- Dùng dữ liệu truy vết để chấm điểm người học, nhân viên hoặc đưa ra quyết định đáng kể.
- Kết hợp nhiều nguồn vốn được thu thập cho các mục đích khác nhau.
- Mở rộng quyền tìm kiếm dữ liệu cá nhân trong dashboard vận hành.

### Ví dụ bảng rủi ro

| Nguy cơ | Hệ quả đối với cá nhân | Biện pháp cần cân nhắc |
| --- | --- | --- |
| Trace trung tâm gắn email người học | Cho phép theo dõi hành vi xuyên service | ID kỹ thuật, kho liên kết riêng, quyền truy cập theo nhiệm vụ. |
| Log request/response nguyên văn | Lộ dữ liệu tài khoản, token, nội dung nhạy cảm | Che/loại trường, schema log cho phép, kiểm thử dữ liệu mẫu. |
| Bằng chứng xử lý vendor thiếu | Thông báo sai về phạm vi chia sẻ hoặc xóa | Contract/callback, kết quả có semantics rõ, đối soát. |
| Audit bất biến vô thời hạn | Không đáp ứng giới hạn lưu giữ và quyền khi áp dụng | Retention được duyệt, phân vùng, kỳ bất biến phù hợp. |
| Batch được phép chạy dù trạng thái quyền đã đổi | Tiếp tục xử lý sau rút lại/hạn chế | Policy check tại điểm xử lý, version/revision, dừng/reconcile. |
| Một tập trace bị dùng cho phân loại năng lực cá nhân | Mục đích mới, giám sát không mong đợi | Purpose limitation, đánh giá căn cứ/PIA, từ chối hoặc thu hẹp luồng. |
| Kết quả giải thích dựa trên log thiếu | Người dùng bị thông tin sai | Kiểm tra chéo nguồn chứng cứ, nêu giới hạn thay vì đoán. |

Việc DPIA có bắt buộc hay không và ngưỡng thực hiện phụ thuộc luật và hoạt động cụ thể. Bài tập kỹ thuật không tự kết luận pháp lý; hãy ghi tác động, người chịu trách nhiệm, biện pháp, rủi ro còn lại và điều kiện kiểm tra lại.

## 19. Tình huống thực hành: “Tôi đã tắt gợi ý, vì sao dữ liệu vẫn được xử lý?”

### 19.1. Bối cảnh

Người học A vào Cài đặt và tắt tính năng gợi ý cá nhân hóa lúc 09:00. Consent/Preference Service ghi sự kiện thay đổi lựa chọn. Lúc 09:05, ứng dụng vẫn hiển thị một gợi ý có vẻ được cá nhân hóa, nên A liên hệ Privacy hỏi vì sao.

Ở backend có các hệ thống: Learning Service, Recommendation Service, Event Broker, Cache, Analytics, Marketing Vendor và Data Subject Request Coordinator.

Đội kỹ thuật chỉ có log “Recommendation API responded 200”. Câu trả lời “hệ thống không sử dụng dữ liệu của bạn nữa” sẽ **chưa có đủ bằng chứng** nếu không hiểu gợi ý được tạo từ đâu và khi nào.

### 19.2. Phân tích theo chuỗi

1. **Xác định thời điểm có hiệu lực của lựa chọn:** A tắt gì, `purpose_id` nào, server ghi revision nào và từ lúc nào yêu cầu dừng xử lý áp dụng?
2. **Tìm operation tạo gợi ý:** gợi ý được tính sau 09:00 hay lấy từ cache được tạo trước đó? Có xử lý mới sau khi lựa chọn đổi không?
3. **Kiểm tra policy tại điểm xử lý:** Recommendation Consumer có kiểm tra trạng thái ở thời điểm chạy hoặc replay không?
4. **Kiểm tra event:** có event cũ trong broker hoặc DLQ được xử lý lại sau withdrawal không?
5. **Kiểm tra cache và dữ liệu dẫn xuất:** kết quả cũ có tiếp tục được hiển thị dù không còn được sử dụng cho mục đích đó không? Yêu cầu và luật áp dụng đòi xử lý thế nào?
6. **Kiểm tra bên nhận:** có vendor nào vẫn nhận thông tin theo mục đích đã bị dừng không?
7. **Phân biệt mục đích:** gợi ý cơ bản dựa trên nội dung khóa học chung có thể khác gợi ý cá nhân hóa dựa trên lịch sử của A. Cần chứng minh sự khác biệt, không suy từ giao diện.
8. **Đối soát và xử lý lỗi:** cập nhật chính sách, invalidation cache, điều kiện trước xử lý, retry/replay.
9. **Phản hồi A:** nêu điều đã xác minh, giới hạn còn chưa rõ, cách khắc phục và kết quả thực hiện quyền phù hợp; không phỏng đoán nguyên nhân.

### 19.3. Bảng giả định kết quả điều tra

| Bằng chứng | Phát hiện |
| --- | --- |
| `preference_event=WITHDRAW`, revision 18 | A đã tắt gợi ý cá nhân hóa, trạng thái có hiệu lực từ 09:00. |
| `recommendation_operation=OP-500`, 08:58 | Một kết quả cá nhân hóa đã được tính trước lúc tắt. |
| `cache_read=HIT`, 09:05 | API đọc kết quả cũ trong cache. |
| Không có policy check trước cache read | Hệ thống có thể tiếp tục hiển thị dữ liệu theo mục đích đã bị dừng; cần đánh giá và sửa. |
| Không có outbound mới tới vendor sau 09:00 | Đó là bằng chứng giới hạn trong phạm vi đã kiểm tra, không phải bảo đảm tuyệt đối mọi vendor không nhận dữ liệu. |

Đây là dữ liệu giả định để rèn tư duy điều tra. Nhờ chuỗi `operation_id`, `revision`, `cache_event` và `purpose_id`, đội có thể giải thích tình huống và phát hiện lỗi thiết kế.

### 19.4. Phương án sửa

- Gắn `purpose_id` và trạng thái hiệu lực vào điểm quyết định hiển thị/xử lý kết quả cá nhân hóa.
- Invalidate cache liên quan khi nhận sự kiện đổi lựa chọn hoặc kiểm tra policy khi đọc.
- Giới hạn TTL cache theo mục đích đã duyệt.
- Bảo đảm consumer không xử lý lại message cũ trái với trạng thái quyền còn hiệu lực.
- Ghi metadata kết quả và task khắc phục để có thể xác minh.
- Cập nhật kiểm thử rút lại lựa chọn và data map để không tái diễn.

## 20. Bài tập tự kiểm tra

**Bài toán:** một người học yêu cầu truy cập dữ liệu tài khoản và bản ghi tiến độ. Privacy Intake ghi `request_id=PRIV-100`, sau đó gửi tác vụ tới Account, Learning và Analytics. Account trả `DONE`, Learning trả `DONE`, Analytics trả `QUEUED`. Nhân viên support trả lời người học: “Chúng tôi đã cung cấp tất cả dữ liệu đang được lưu”.

Hãy trả lời:

1. Tại sao phản hồi này chưa có căn cứ đầy đủ?
2. Những loại bằng chứng nào giúp xác định “DONE” là dữ liệu đã được truy xuất hay chỉ đã nhận tác vụ?
3. Những metadata nào cần ghi để nối `PRIV-100` tới từng task mà không đưa toàn bộ dữ liệu người học vào audit log?
4. Nếu Analytics có warehouse, bảng dẫn xuất và dashboard export, điều gì phải được xem xét trong phạm vi yêu cầu?
5. Nếu một vendor giữ bản sao, có thể nói “đã xử lý xong” chỉ vì API vendor trả HTTP 202 không?
6. Người dùng yêu cầu chỉ dữ liệu về mình; làm sao tránh gửi bản ghi của người khác trong tập dữ liệu chung?
7. Nếu cần báo trạng thái một phần trong khi chờ Analytics, phản hồi nào phản ánh đúng sự thật?
8. Những tài liệu phải cập nhật khi thêm một consumer mới cho event tiến độ?

### Gợi ý đáp án

- **(1)** `QUEUED` chưa phải kết quả hoàn tất; hỗ trợ phải đối soát phạm vi trước khi khẳng định toàn bộ.
- **(2)** Tách `TASK_ACCEPTED`, `DATA_EXTRACTED`, `DATA_REVIEWED`, `DELIVERED` và kết quả từng nguồn theo hợp đồng tác vụ.
- **(3)** Dùng `privacy_request_id`, `task_id`, `service`, `purpose`, `status`, `timestamp` và `evidence_ref`; giữ liên kết chủ thể trong kho hạn quyền.
- **(4)** Kiểm tra dữ liệu gốc, dẫn xuất còn liên kết cá nhân, bản sao và ngoại lệ theo quyền/luật áp dụng.
- **(5)** HTTP 202 là tiếp nhận yêu cầu, không tự chứng minh vendor đã hoàn tất.
- **(6)** Áp dụng kiểm tra tư cách, lọc đúng chủ thể, kiểm tra kết quả và bảo mật kênh phản hồi.
- **(7)** Có thể xác nhận đã xử lý phần nào, còn phần nào đang chờ, kế hoạch tiếp theo trong phạm vi nghĩa vụ; không tuyên bố hoàn tất khi còn mở.
- **(8)** Cập nhật data map, processing record, data contract, mục đích, bên nhận, retention, yêu cầu quyền và tiêu chí kiểm thử.

## 21. Checklist thiết kế khả năng truy vết từ yêu cầu đến xử lý

### Nhận diện và liên kết

- [ ] Có cách phân biệt request kỹ thuật, operation nghiệp vụ, event, tác vụ và privacy request.
- [ ] Các luồng async có `event_id`, quan hệ nhân quả và owner phù hợp.
- [ ] Định danh cá nhân không mặc định xuất hiện trong mọi trace hoặc dashboard.
- [ ] Có khả năng kết nối tới chủ thể dữ liệu qua đường truy cập chuyên trách khi cần giải quyết yêu cầu hợp lệ.

### Mục đích và dữ liệu

- [ ] Mỗi hoạt động xử lý quan trọng có `processing_activity_id`, `purpose_id` và phiên bản chính sách.
- [ ] Có data map ghi trường dữ liệu, nơi nhận, bản sao, thời hạn và các ranh giới service/vendor.
- [ ] Các thay đổi mục đích, trường, nơi nhận hoặc retention đều được đánh giá trước khi mở luồng.
- [ ] Bằng chứng audit ghi metadata vừa đủ, không sao chép toàn bộ payload cá nhân khi không cần.

### Kết quả và giải thích

- [ ] Định nghĩa rõ `ACCEPTED`, `DISPATCHED`, `APPLIED`, `SKIPPED`, `FAILED` và các trạng thái quan trọng khác.
- [ ] Không coi API 200, broker ack hoặc ticket CLOSED là bằng chứng hoàn tất toàn bộ.
- [ ] Có cách kiểm tra bằng chứng từ consumer, batch, vendor và data store thuộc phạm vi.
- [ ] Có cơ chế giải thích cho người dùng phản ánh đúng mục đích, đầu ra và độ chắc chắn thực tế.
- [ ] Những quyết định tự động hoặc gợi ý cá nhân hóa có đủ thông tin để đánh giá và giải thích phù hợp, không bịa reason code.

### Quyền và vòng đời dữ liệu

- [ ] Yêu cầu truy cập, sửa, xóa, rút lại đồng ý hoặc phản đối có task tracking xuyên service khi áp dụng.
- [ ] Có cách đối soát tác vụ chưa xong, lỗi retry và ngoại lệ giữ dữ liệu.
- [ ] Backup/restore không làm mất trạng thái quyền đã có hiệu lực.
- [ ] Đã xác định mục đích và hạn lưu riêng cho telemetry, audit, privacy evidence và dữ liệu gốc.
- [ ] Có kiểm soát truy cập vào hệ thống bằng chứng, kiểm tra sửa đổi và xóa sau khi hết điều kiện giữ.

### Quản trị và cải tiến

- [ ] Kiểm thử đường bình thường, đường lỗi, xử lý trùng và thứ tự đảo ngược.
- [ ] Có chỉ số phát hiện luồng chưa ghi nhận hoặc báo cáo kết quả sai.
- [ ] Đã xem xét PIA/DPIA khi mở rộng theo dõi hoặc liên kết dữ liệu cá nhân.
- [ ] Quy trình review chính sách và bản đồ dữ liệu được kích hoạt khi có tính năng, vendor hoặc consumer mới.
- [ ] Người chịu trách nhiệm phê duyệt và giải trình kết quả đã được xác định rõ.

## Ghi nhớ

**Khả năng truy vết từ yêu cầu đến xử lý là khả năng giải thích có chứng cứ, không phải lưu càng nhiều log càng tốt.** Mỗi thao tác hoặc yêu cầu quyền dữ liệu cần được nối tới **mục đích, quyết định, hành động thực thi, dữ liệu và bên nhận liên quan, trạng thái thực tế, bản sao và kết quả phản hồi**. Cần kết hợp distributed tracing, data lineage, data map, audit trail và workflow thực hiện quyền, đồng thời phân biệt rõ **đã dự kiến, đã cho phép, đã gửi, đã nhận và đã hoàn tất**. Privacy by Design biến những yêu cầu này thành ID và schema có kiểm soát, bằng chứng tối thiểu, phân quyền theo nhiệm vụ, retention/xóa phù hợp và cơ chế đối soát đủ tin cậy để người dùng được giải thích đúng sự thật.
