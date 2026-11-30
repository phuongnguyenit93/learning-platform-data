# Tích hợp dịch vụ gửi email

## 1. Mục tiêu học tập và bối cảnh

Sau bài học, người học có thể:

- Phân tích luồng email từ lúc sản phẩm tạo yêu cầu gửi đến khi provider chuyển thư, nhận webhook và xử lý trạng thái.
- Phân biệt email giao dịch, email dịch vụ, tiếp thị và khảo sát theo mục đích thực tế.
- Xác định vai trò của tổ chức vận hành, nhà cung cấp email, bên nhận và bên xử lý tiếp theo.
- Thiết kế payload tối thiểu, template an toàn, cơ chế suppression và kiểm tra lựa chọn trước khi gửi.
- Bảo vệ địa chỉ, nội dung thư, danh sách người nhận, metadata, tracking pixel, link, log và webhook.
- Xây dựng retention, deletion, quy trình thực hiện quyền của chủ thể dữ liệu và quản lý nhà cung cấp.
- Thiết kế kiểm thử, giám sát và playbook ứng phó sự cố cho tích hợp email.

Trong module SECURITY_DATA_PROTECTION_PRIVACY, quyền riêng tư cần được bảo vệ xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động. Tích hợp dịch vụ gửi email là ví dụ điển hình: email là định danh, nội dung thư có thể nhạy cảm, tracking có thể tạo hồ sơ hành vi, còn webhook và log có thể lưu bản sao lâu hơn dự kiến.

**Tình huống:** nền tảng đặt lịch muốn gửi xác nhận, nhắc lịch và bản tin bằng dịch vụ email bên ngoài. Nhóm kỹ thuật đề xuất dùng chung một API key, gửi toàn bộ hồ sơ khách hàng để template tự chọn trường, bật tracking mặc định và lưu webhook vô thời hạn. Thiết kế này thuận tiện nhưng làm tăng phạm vi dữ liệu được chia sẻ, khó thực hiện lựa chọn và khó xử lý yêu cầu xóa.

> **Nguyên tắc:** trước mỗi lần gửi, hệ thống phải xác định mục đích, người nhận, dữ liệu tối thiểu và điều kiện cho phép. Sau khi gửi, tổ chức vẫn phải quản lý bản sao, metadata, tracking, webhook và yêu cầu quyền liên quan.

## 2. Xác định loại email và mục đích

Không nên gom mọi email vào một nhóm “email notification”. Loại thư và mục đích quyết định dữ liệu cần dùng, điều kiện gửi, nội dung, quyền từ chối và cách quản lý trạng thái.

| Loại thư | Mục đích ví dụ | Dữ liệu tối thiểu có thể cần | Điểm cần đánh giá |
| --- | --- | --- | --- |
| Xác nhận giao dịch | Xác nhận đặt lịch, đơn hàng, thay đổi tài khoản | Địa chỉ nhận, mã tham chiếu, trạng thái | Điều kiện xử lý giao dịch; tránh thêm quảng cáo không liên quan. |
| Thông báo dịch vụ | Cảnh báo bảo mật, thay đổi dịch vụ, nhắc sự kiện | Địa chỉ nhận, loại sự kiện, thông tin cần hành động | Mức cần thiết, tính khẩn cấp, nội dung tối thiểu. |
| Tiếp thị | Bản tin, ưu đãi, giới thiệu tính năng | Địa chỉ nhận, trạng thái lựa chọn, phân khúc được phép | Điều kiện tiếp thị, opt-in/opt-out và luật chống thư rác. |
| Khảo sát | Thu phản hồi trải nghiệm | Địa chỉ hoặc mã mời, loại khảo sát | Có cần định danh không, có thể khảo sát ẩn danh không. |
| Hỗ trợ | Trả lời yêu cầu người dùng | Địa chỉ, mã ticket, phần nội dung cần thiết | Tránh gửi hồ sơ nhạy cảm không cần thiết. |
| Xác minh | Xác minh email, đặt lại mật khẩu | Địa chỉ, token ngắn hạn, metadata an toàn | Token không được ghi log; liên kết phải có thời hạn và đúng mục đích. |

### 2.1. Email giao dịch không tự động cho phép tiếp thị

Một người cung cấp email để nhận xác nhận đặt lịch không đồng nghĩa họ đã lựa chọn nhận bản tin quảng cáo. Hệ thống cần phân biệt mục đích giao dịch, thông báo dịch vụ, tiếp thị và khảo sát. Không thêm nội dung khuyến mại vào email giao dịch chỉ vì template có chỗ trống. Nếu muốn kết hợp nội dung, cần đánh giá mục đích, điều kiện xử lý, minh bạch và quy định chống thư rác áp dụng.

### 2.2. Viết purpose statement

Ví dụ:

> Sử dụng địa chỉ email đã xác nhận và mã lịch hẹn để gửi email xác nhận cùng thông báo thay đổi liên quan đến lịch đó. Không đưa chẩn đoán, ghi chú tư vấn hoặc dữ liệu tiếp thị vào luồng gửi giao dịch.

Một purpose statement rõ giúp quyết định field nào được gửi, template nào được dùng, ai có quyền gọi API và dữ liệu nào được giữ ở provider.

## 3. Xác định các bên và vai trò

Tổ chức vận hành thường quyết định mục đích gửi thư. Nhà cung cấp email có thể xử lý dữ liệu thay mặt theo chỉ dẫn, nhưng vai trò thực tế phải được đánh giá theo từng hoạt động. Nhà cung cấp có thể xử lý một số dữ liệu theo chỉ dẫn và có hoạt động độc lập được điều chỉnh bởi điều khoản riêng.

| Bên | Vai trò cần xem xét | Điểm kiểm soát |
| --- | --- | --- |
| Người nhận | PII principal/recipient tùy dữ liệu và quan hệ | Được cung cấp thông tin và thực hiện quyền phù hợp. |
| Tổ chức vận hành | Có thể là controller | Xác định mục đích, điều kiện xử lý, template, người nhận và retention. |
| Email provider | Có thể là processor | Xử lý theo chỉ dẫn, bảo mật, giới hạn truy cập, retention và hỗ trợ sự cố. |
| Cloud/queue provider | Có thể là processor hoặc bên xử lý tiếp theo | Bảo vệ message, queue, log và backup. |
| Analytics/tracking vendor | Vai trò phụ thuộc hoạt động | Kiểm soát pixel, click tracking, định danh và sử dụng tiếp. |

Không gán vai trò chỉ từ tên sản phẩm hoặc tiêu đề hợp đồng. Hãy xem ai quyết định mục đích, ai quyết định phương tiện quan trọng, ai chỉ làm theo chỉ dẫn và nhà cung cấp có dùng dữ liệu cho mục đích riêng không.

### 3.1. Kiểm tra hợp đồng và hoạt động thực tế

Trước khi tích hợp, cần xem xét:
- Phạm vi dịch vụ và loại dữ liệu nhà cung cấp nhận.
- Hướng dẫn xử lý và quyền truy cập của nhân viên nhà cung cấp.
- Subprocessor, vị trí xử lý và chuyển dữ liệu.
- Cấu hình lưu nội dung, metadata, suppression list và event logs.
- Thời hạn lưu, xóa/trả dữ liệu và quy trình kết thúc dịch vụ.
- Thông báo, hợp tác khi xảy ra sự cố và hỗ trợ quyền của chủ thể.
- Việc sử dụng dữ liệu cho analytics, benchmarking, quảng cáo hoặc huấn luyện mô hình nếu có.

Điều khoản hợp đồng cần khớp cấu hình và thực tế vận hành. Một câu cam kết “bảo mật dữ liệu” không thay cho việc kiểm tra tracking, retention và quyền truy cập.

## 4. Data flow của tích hợp email

~~~mermaid
flowchart TD
    A["Người dùng thực hiện hành động"] --> B["Ứng dụng / API nghiệp vụ"]
    B --> C["Kiểm tra mục đích và trạng thái lựa chọn"]
    C --> D["Tạo payload tối thiểu"]
    D --> E["Email queue"]
    E --> F["Email worker"]
    F --> G["Email provider API"]
    G --> H["Mailbox người nhận"]
    G --> I["Provider events / webhook"]
    I --> J["Webhook gateway"]
    J --> K["Event processor"]
    K --> L["Suppression / delivery status"]
    K --> M["Audit metadata"]
    B --> N["Data inventory / rights workflow"]
    N --> O["Retention và deletion jobs"]
~~~

Sơ đồ là mô hình tham khảo. Hệ thống thật có thể cần bổ sung cache, dead-letter queue, dashboard provider, export, backup và tracking vendor.

| Điểm | Dữ liệu có thể tồn tại | Rủi ro |
| --- | --- | --- |
| Database ứng dụng | Email, preference, nội dung giao dịch, mã tham chiếu | Dùng vượt mục đích hoặc truy cập quá rộng. |
| Queue | Người nhận, template, biến nội dung, retry metadata | Message tồn đọng sau khi rút lựa chọn hoặc xóa. |
| Worker | Payload, API key, lỗi provider | Raw payload xuất hiện trong log/tracing. |
| Provider | Recipient, nội dung, IP/metadata, delivery status | Bên nhận/xử lý tiếp có bản sao và retention riêng. |
| Mailbox | Email thực tế, attachment, link | Người nhận chuyển tiếp hoặc lưu trữ. |
| Tracking | Open pixel, click, device/browser signal | Theo dõi hành vi và liên kết với hồ sơ. |
| Webhook | Event ID, loại sự kiện, URL, timestamp | Replay, giả mạo, duplicate hoặc lưu payload quá lâu. |
| Analytics | Số liệu gửi, mở, click, bounce | Xây dựng hồ sơ hành vi vượt mục đích. |

## 5. Thiết kế data minimization cho payload

Không gửi nguyên hồ sơ người dùng cho email provider. Tạo payload riêng cho từng loại thư, chỉ gồm field cần thiết.

### 5.1. Payload tối thiểu

Ví dụ email xác nhận lịch:

~~~json
{
  "message_ref": "msg_demo_7f2a",
  "template_id": "appointment-confirmation-v2",
  "recipient": {
    "email": "test.person@example.invalid"
  },
  "variables": {
    "appointment_reference": "apt_demo_104",
    "scheduled_at": "2026-12-10T09:00:00+07:00",
    "service_name": "Tư vấn trực tuyến"
  },
  "purpose_code": "appointment_confirmation"
}
~~~

Dữ liệu trên là giả. Ngay cả mã lịch và tên dịch vụ cũng cần đánh giá xem có làm lộ loại dịch vụ nhạy cảm không. Có thể dùng link đăng nhập để xem chi tiết thay vì đưa thông tin nhạy cảm vào subject hoặc body.

Không gửi các trường sau nếu không thật sự cần:
- Họ tên đầy đủ khi lời chào chung là đủ.
- Ngày sinh, địa chỉ nhà, số giấy tờ.
- Chẩn đoán, ghi chú khám, thông tin sức khỏe.
- Lịch sử mua hàng hoặc hành vi duyệt web.
- Toàn bộ hồ sơ khách hàng.
- Token phiên, mật khẩu, API key hoặc secret.
- Thuộc tính nội bộ phục vụ phân tích/chấm điểm.

### 5.2. Projection và allowlist tại producer

Không serialize toàn bộ entity hoặc dùng object spread. Tạo object mới chỉ gồm trường được phép.

~~~typescript
type AppointmentEmailPayload = {
  messageRef: string;
  templateId: "appointment-confirmation-v2";
  recipientEmail: string;
  appointmentReference: string;
  scheduledAt: string;
  purposeCode: "appointment_confirmation";
};

function toAppointmentEmailPayload(record: {
  id: string;
  email: string;
  scheduledAt: string;
  diagnosis?: string;
  privateNotes?: string;
  marketingSegment?: string;
}): AppointmentEmailPayload {
  return {
    messageRef: createOpaqueMessageReference(),
    templateId: "appointment-confirmation-v2",
    recipientEmail: record.email,
    appointmentReference: record.id,
    scheduledAt: record.scheduledAt,
    purposeCode: "appointment_confirmation"
  };
}
~~~

Đây là ví dụ minh họa. Hàm xác thực địa chỉ, kiểm tra mục đích, trạng thái người nhận và quyền gọi provider phải được thực hiện trong service có thẩm quyền. Hàm tạo message reference là giả định, không phải API tiêu chuẩn.

## 6. Quản lý địa chỉ email và trạng thái xác minh

Địa chỉ email thường là dữ liệu cá nhân và có thể là định danh đăng nhập. Cần kiểm soát tính chính xác và cách sử dụng.

- Chuẩn hóa định dạng theo chính sách mà không tự thay đổi ý nghĩa địa chỉ.
- Xác minh quyền kiểm soát địa chỉ trước các thao tác nhạy cảm phù hợp.
- Tránh hiển thị email đầy đủ trong dashboard, ticket hoặc log nếu không cần.
- Giới hạn ai có thể xem, thay đổi hoặc export địa chỉ.
- Ghi nguồn và thời điểm xác minh khi cần.
- Xử lý bounce, địa chỉ lỗi và thay đổi địa chỉ.
- Không coi việc một người từng nhận email là bằng chứng họ đã đồng ý mọi mục đích.

Một địa chỉ có thể được chia sẻ trong gia đình, nhóm hoặc tổ chức. Email gửi tới địa chỉ đó có nguy cơ được người khác đọc; cần cân nhắc nội dung, nhất là dữ liệu sức khỏe, tài chính, pháp lý hoặc trẻ em.

## 7. Preference, consent và suppression

**Preference** mô tả lựa chọn hoặc trạng thái nhận thông tin theo mục đích/kênh. **Suppression list** là cơ chế ngăn gửi đến địa chỉ/đối tượng theo lý do xác định, ví dụ unsubscribe, complaint hoặc địa chỉ không hợp lệ.

| Trạng thái | Ý nghĩa |
| --- | --- |
| Transactional eligibility | Điều kiện gửi email giao dịch cụ thể theo mục đích và quy định áp dụng. |
| Marketing preference | Trạng thái lựa chọn tiếp thị theo kênh và mục đích. |
| Unsubscribe | Người nhận từ chối một hoặc nhiều loại tiếp thị theo phạm vi đã xác định. |
| Complaint suppression | Provider ghi nhận người nhận báo thư rác; cần ngăn gửi tiếp theo chính sách. |
| Hard bounce | Địa chỉ không nhận được thư; không retry vô hạn. |
| Invalid/unknown | Chưa xác minh hoặc trạng thái chưa rõ; không suy diễn thành cho phép. |
| Legal/operational restriction | Hạn chế theo chính sách hoặc nghĩa vụ được xác định. |

Không dùng một boolean subscribed cho mọi email. Không coi unsubscribe tiếp thị tự động là từ chối mọi thông báo thiết yếu; ngược lại, không dùng nhãn transactional để lách lựa chọn tiếp thị. Mỗi loại gửi phải có quy tắc riêng và được privacy/legal review khi cần.

### 7.1. Kiểm tra trạng thái ngay trước khi gửi

Trạng thái có thể thay đổi sau khi message vào queue. Vì vậy:
1. Khi tạo message, lưu mã purpose và tham chiếu phiên bản preference.
2. Trước provider call, kiểm tra trạng thái gửi và suppression mới nhất.
3. Nếu đã rút lựa chọn cho mục đích liên quan, hủy message chưa gửi.
4. Dùng idempotency key để retry không tạo thư trùng.
5. Khi provider báo complaint hoặc unsubscribe, cập nhật trạng thái ở hệ thống nguồn.
6. Xác định cách xử lý message retry, scheduled hoặc đã được provider chấp nhận.

~~~mermaid
flowchart TD
    A["Yêu cầu gửi email"] --> B["Xác định purpose và loại thư"]
    B --> C["Kiểm tra người nhận và địa chỉ"]
    C --> D{"Có điều kiện gửi?"}
    D -->|"Không / chưa rõ"| E["Không gửi, ghi lý do tối thiểu"]
    D -->|"Có"| F["Kiểm suppression và preference"]
    F --> G{"Được phép theo policy?"}
    G -->|"Không"| E
    G -->|"Có"| H["Tạo payload allowlist"]
    H --> I["Gửi qua provider"]
    I --> J["Xử lý status/webhook"]
~~~

Việc kiểm tra phải được thực thi phía server, không dựa vào UI hoặc checkbox do client gửi mà không xác minh.

## 8. Template, subject và nội dung email

Email có thể xuất hiện trên màn hình khóa, thiết bị dùng chung, bản xem trước hoặc được chuyển tiếp. Subject và preview text cũng có thể làm lộ dữ liệu.

Ưu tiên:
- Subject trung tính, không tiết lộ chẩn đoán, dịch vụ nhạy cảm hoặc nội dung yêu cầu.
- Chỉ đưa thông tin cần để người nhận nhận biết sự kiện.
- Dùng liên kết bảo mật để xem chi tiết sau xác thực khi phù hợp.
- Không đưa token dài hạn hoặc dữ liệu nhạy cảm vào query string.
- Giới hạn thời hạn link xác minh/đặt lại mật khẩu và đúng mục đích.
- Hạn chế attachment chứa hồ sơ; khi cần có kênh bảo vệ và kiểm soát người nhận.
- Kiểm thử template với dữ liệu thiếu, ký tự đặc biệt và hộp thư dùng chung.

Ví dụ nội dung an toàn hơn:

**Subject:** Có cập nhật về lịch hẹn của bạn

**Body:**

> Chúng tôi đã cập nhật thông tin lịch hẹn theo yêu cầu. Đăng nhập vào tài khoản qua ứng dụng hoặc trang web chính thức để xem chi tiết. Nếu bạn không thực hiện thay đổi này, hãy liên hệ bộ phận hỗ trợ qua kênh chính thức.

Nội dung thật cần có đầu mối hỗ trợ phù hợp. Thông điệp chung không được che giấu cảnh báo an toàn quan trọng.

### 8.1. Template injection và dữ liệu không tin cậy

- Escape HTML và URL theo ngữ cảnh.
- Không cho phép người dùng chèn raw HTML hoặc script.
- Không dùng input tự do làm header, subject hoặc địa chỉ nhận nếu thiếu validation.
- Chặn CRLF/header injection.
- Không để template truy xuất tùy ý toàn bộ hồ sơ.
- Version hóa template và review thay đổi trước phát hành.

## 9. Tracking pixel, open tracking và click tracking

Dịch vụ email có thể cung cấp tracking mở thư, click link, thiết bị hoặc vị trí gần đúng. Đây có thể là hoạt động xử lý dữ liệu cá nhân và tạo hồ sơ hành vi.

Rủi ro gồm pixel ghi thời điểm mở, IP hoặc user agent; link redirect có mã người nhận; click liên kết với tài khoản; tín hiệu kết hợp suy ra thời gian hoạt động; analytics được lưu lâu hơn dữ liệu giao dịch.

Trước khi bật tracking, hãy hỏi:
1. Có thực sự cần để đạt mục tiêu đã xác định không?
2. Có thể dùng số đếm tổng hợp không gắn định danh không?
3. Tracking có cần cho email giao dịch không?
4. Điều kiện xử lý, notice và lựa chọn áp dụng là gì?
5. Có thể tắt theo loại thư hoặc nhóm người nhận không?
6. Identifier tồn tại bao lâu và ai truy cập?
7. Provider có dùng dữ liệu cho mục đích khác không?

Không bật open/click tracking mặc định chỉ vì SDK có sẵn. Có thể chỉ đo delivery/bounce ở mức kỹ thuật hoặc aggregate theo chiến dịch nếu đủ cho mục đích.

## 10. Bảo mật API key và quyền gọi provider

API key có thể cho phép gửi thư, đọc trạng thái, quản lý danh sách, thay đổi template hoặc export dữ liệu. Không xem mọi key có cùng mức rủi ro.

- Dùng secret manager hoặc cơ chế quản lý secret được phê duyệt.
- Không commit key vào source, file cấu hình chia sẻ hoặc log.
- Tách key theo môi trường và chức năng; dùng quyền tối thiểu.
- Hạn chế quyền đọc danh sách người nhận, nội dung và export.
- Xoay và thu hồi key theo quy trình; xác minh key cũ mất hiệu lực.
- Kiểm soát dashboard provider và MFA nếu có.
- Theo dõi thay đổi template, sender domain, suppression và webhook endpoint.
- Không dùng chung key production trong môi trường local/test.

Ví dụ cấu hình placeholder:

~~~text
EMAIL_PROVIDER_API_KEY=<secret-from-secret-manager>
EMAIL_PROVIDER_ENDPOINT=<approved-provider-endpoint>
EMAIL_TEMPLATE_VERSION=appointment-confirmation-v2
EMAIL_WEBHOOK_SECRET=<secret-from-secret-manager>
~~~

Các placeholder trên không phải secret thật. Hệ thống phải tải secret qua runtime secret manager, không ghi giá trị vào repository, command history hoặc log.

## 11. Webhook: xác thực, chống replay và xử lý idempotent

Provider có thể gửi webhook cho delivered, bounced, deferred, complained, unsubscribed hoặc opened/clicked nếu bật tracking.

### 11.1. Kiểm tra webhook

- Xác minh chữ ký theo cơ chế chính thức của provider.
- Kiểm timestamp và cửa sổ chấp nhận để giảm replay.
- Dùng event ID hoặc idempotency key để chống xử lý trùng.
- Kiểm tra event type và schema; từ chối field không hợp lệ.
- Không tin email hoặc trạng thái trong payload nếu chưa xác minh nguồn.
- Không để webhook tạo quyền gửi lại hoặc thay đổi mục đích.
- Giới hạn tốc độ, kích thước và loại nội dung.
- Không ghi raw payload chứa PII vào access log hoặc error tracking.

### 11.2. Ví dụ xử lý giả lập

~~~typescript
type ProviderEvent = {
  eventId: string;
  type: "delivered" | "hard_bounce" | "complaint" | "unsubscribe";
  messageRef: string;
  occurredAt: string;
};

async function handleProviderEvent(
  request: SignedWebhookRequest
): Promise<void> {
  verifyProviderSignature(request);
  verifyTimestampWindow(request);

  const event = parseAndValidateMinimalEvent(request.body);

  if (await eventStore.hasProcessed(event.eventId)) {
    return;
  }

  await eventStore.markProcessing(event.eventId);

  switch (event.type) {
    case "hard_bounce":
    case "complaint":
    case "unsubscribe":
      await suppressionService.applyProviderSignal(event);
      break;
    case "delivered":
      await deliveryStatusService.record(event.messageRef);
      break;
  }

  await eventStore.markProcessed(event.eventId);
}
~~~

Đây là mã giả. Việc ghi processing/processed cần transaction hoặc cơ chế tương đương. Nếu worker dừng giữa chừng, phải có retry an toàn và cách phát hiện trạng thái chưa hoàn tất.

## 12. Queue, retry và idempotency

Email queue thường chứa địa chỉ nhận, template, biến nội dung và metadata. Nếu giữ message quá lâu hoặc retry sai, hệ thống có thể gửi sau khi người dùng thay đổi lựa chọn.

Kiểm soát cần thiết:
- Gắn purpose code và message reference cho mỗi message.
- Không đặt raw PII vào tên queue, metric label hoặc trace baggage.
- TTL cho message chờ xử lý.
- Re-check preference/suppression trước provider call.
- Idempotency key ổn định trong phạm vi một message logic.
- Retry có backoff, giới hạn số lần và xử lý dead-letter.
- Khi hủy message, xác minh queue, worker và provider schedule không tiếp tục gửi.
- Có quy trình dọn message hết hạn hoặc message gắn với tài khoản đã đóng khi phù hợp.

### 12.1. Race condition giữa unsubscribe và queue

Giả sử người dùng rút lựa chọn lúc 10:00, còn message tiếp thị vào queue lúc 09:58. Nếu worker chỉ kiểm tra khi enqueue, thư vẫn có thể gửi lúc 10:05.

Biện pháp:
1. Cập nhật trạng thái ở nguồn dữ liệu chuẩn.
2. Phát tín hiệu hủy hoặc đánh dấu message chưa gửi là không hợp lệ.
3. Worker kiểm tra trạng thái mới nhất ngay trước provider call.
4. Dùng cơ chế đồng bộ phù hợp để xử lý thay đổi đồng thời.
5. Ghi bằng chứng message bị hủy mà không lưu nội dung thư.

Không thể thu hồi email đã được provider chấp nhận hoặc đã đến mailbox chỉ bằng cách xóa message khỏi queue.

## 13. Kiểm soát người nhận và lỗi gửi nhầm

Rủi ro lớn trong email là gửi thông tin cho sai người hoặc làm lộ địa chỉ của người khác.

- Không dùng To/CC cho danh sách người nhận độc lập; dùng gửi riêng hoặc cơ chế phù hợp với use case.
- Xác định recipient theo tài khoản/giao dịch đã xác minh, không tin email client tự gửi tại thời điểm gửi.
- Kiểm tra thay đổi địa chỉ và trạng thái xác minh.
- Tránh ghép danh sách recipient từ nhiều tenant hoặc môi trường.
- Kiểm tra attachment, template variables và link trước khi gửi.
- Dùng dữ liệu giả trong staging; chặn staging gửi tới người thật ngoài allowlist.
- Có phê duyệt bổ sung cho chiến dịch lớn hoặc nhóm nhạy cảm.
- Tránh đưa tên/email người nhận vào URL công khai hoặc file log.

Với chiến dịch hàng loạt, cần tách phân khúc được phép, danh sách suppression, bounce/complaint, người chưa xác minh và danh sách thử nghiệm. Trước khi gửi, kiểm tra số lượng, nguồn danh sách, mục đích, template và cách xử lý lỗi. Có pause/kill switch nếu phát hiện gửi nhầm.

## 14. Log, audit và observability

Không log raw email body, token, API key hoặc toàn bộ recipient list chỉ để debug.

Metadata tối thiểu có thể gồm:
- Message reference opaque.
- Purpose code và template version.
- Provider request/event ID.
- Trạng thái accepted, delivered, bounced hoặc suppressed.
- Thời điểm và mã lỗi chuẩn hóa.
- Service/tenant code nếu cần và được bảo vệ.
- Phiên bản policy/preference đã kiểm tra.
- Kết quả xác minh webhook.

Hạn chế email đầy đủ trong log chung, subject/body, attachment, reset token, tracking URL có identifier và raw provider response chứa PII.

Phân biệt audit với analytics. Audit phục vụ kiểm tra hành động, quyền và quyết định; analytics phục vụ phân tích theo mục đích riêng. Hai loại dữ liệu có quyền truy cập, retention và mức chi tiết khác nhau. Không sao chép toàn bộ audit sang analytics chỉ vì dashboard tiện.

## 15. Retention và deletion xuyên vòng đời email

| Tài sản | Câu hỏi retention/deletion |
| --- | --- |
| Địa chỉ email nguồn | Còn cần cho tài khoản/giao dịch? Cách sửa hoặc xóa? |
| Preference/suppression | Cần giữ thông tin tối thiểu nào để tôn trọng lựa chọn và ngăn gửi lại? |
| Payload queue | TTL và xử lý khi message hủy/hết hạn? |
| Provider content | Provider giữ body/recipient bao lâu? Có thể xóa hoặc giới hạn truy cập không? |
| Delivery event | Cần lưu chi tiết hay chỉ trạng thái tổng hợp? |
| Tracking | Mục đích, định danh và thời hạn? |
| Webhook raw body | Có thể chỉ giữ metadata chuẩn hóa không? |
| Log/tracing | Retention riêng và masking? |
| Export/report | Ai nhận, link hết hạn và bản sao? |
| Backup | Khi restore, dữ liệu đã xóa có được xử lý đúng không? |
| Mailbox người nhận | Tổ chức thường không kiểm soát được bản sao sau khi giao thư. |

### 15.1. Suppression list và yêu cầu xóa

Một tình huống cần cân nhắc: người dùng yêu cầu xóa địa chỉ email khỏi hệ thống, nhưng tổ chức vẫn cần dấu hiệu tối thiểu để không tiếp tục gửi tiếp thị trái lựa chọn đã rút.

Cần xác định mục đích và điều kiện giữ suppression; có thể giữ trạng thái hoặc token hóa thay email đầy đủ không; ai truy cập; thời hạn; căn cứ/ngoại lệ theo quy định; cách tách suppression khỏi hồ sơ marketing; bằng chứng dữ liệu không bị dùng để gửi hoặc lập hồ sơ tiếp thị.

Không xóa suppression rồi vô tình nhập lại địa chỉ từ nguồn cũ và gửi tiếp thư mà người dùng đã từ chối.

### 15.2. Giới hạn khả năng thu hồi

Tổ chức có thể quản lý database, queue và provider theo hợp đồng. Nhưng email đã chuyển tới mailbox có thể được người nhận lưu, chuyển tiếp hoặc tải xuống. Vì vậy:
- Xác định phần dữ liệu tổ chức kiểm soát.
- Xóa/giới hạn ở các hệ thống trong phạm vi.
- Yêu cầu nhà cung cấp xử lý bản sao theo điều kiện áp dụng.
- Không hứa xóa email khỏi mailbox người nhận nếu không có khả năng đó.
- Ghi rõ ngoại lệ hoặc phần chưa thể xác minh.

## 16. Xử lý quyền của chủ thể dữ liệu

Tích hợp email cần hỗ trợ yêu cầu truy cập, chỉnh sửa, xóa, phản đối hoặc rút lại lựa chọn khi áp dụng.

**Truy cập:** xác định email đã gửi, mục đích, field gửi cho provider, trạng thái delivery/tracking/complaint và nhà cung cấp liên quan. Phản hồi đúng phạm vi, không tiết lộ dữ liệu người khác hoặc bí mật không cần thiết.

**Chỉnh sửa:** khi người dùng cập nhật email, xác minh địa chỉ mới; không tự chuyển trạng thái tiếp thị sang opt-in; cập nhật nguồn và provider/suppression theo mục đích; xử lý queue cũ và các bản sao thuộc phạm vi.

**Rút lại lựa chọn:** cập nhật preference ở nguồn chuẩn; hủy message tiếp thị chưa gửi; đồng bộ suppression; chặn campaign và API gửi tiếp thị; kiểm tra retry, scheduled campaigns và danh sách export cũ.

Unsubscribe không chỉ là thao tác cập nhật giao diện.

## 17. Chuyển dữ liệu và nhà cung cấp ở khu vực khác

Email provider có thể lưu, phân tích hoặc chuyển dữ liệu qua nhiều khu vực và subprocessor. Tổ chức cần xác định quốc gia/vùng xử lý, nơi lưu, người có thể truy cập hỗ trợ, danh sách subprocessor, điều kiện chuyển dữ liệu xuyên biên giới, biện pháp hợp đồng/kỹ thuật và cách thực hiện quyền, retention, deletion cùng ứng phó sự cố.

Không mặc định TLS, mã hóa lưu trữ hoặc ký hợp đồng là đủ cho mọi yêu cầu chuyển dữ liệu. Cần đánh giá loại dữ liệu, vai trò, khu vực pháp lý và hoạt động thực tế.

## 18. Bảo vệ email nhạy cảm và nhóm dễ bị tổn thương

Email có thể bị lộ qua thiết bị dùng chung, bản xem trước và chuyển tiếp. Với dữ liệu sức khỏe, tài chính, trẻ em hoặc nội dung hỗ trợ nhạy cảm:
- Dùng subject trung tính, tránh ghi bệnh lý hoặc thông tin nhạy cảm.
- Chỉ đưa thông tin tối thiểu vào body.
- Ưu tiên link có xác thực và thời hạn phù hợp để xem chi tiết.
- Không gửi attachment nhạy cảm nếu có phương thức an toàn hơn.
- Kiểm tra người đại diện và người nhận được phép trong bối cảnh trẻ em.
- Không giả định email của phụ huynh luôn phù hợp để tiết lộ mọi thông tin của trẻ.
- Đánh giá nguy cơ khi email đến địa chỉ công ty hoặc hộp thư dùng chung.
- Cung cấp kênh hỗ trợ thay thế khi người dùng không thể truy cập email.

## 19. Kiểm thử quyền riêng tư cho tích hợp email

Kiểm thử việc provider trả 202 Accepted không đủ. Cần test mục đích, dữ liệu, quyền, người nhận, queue và vòng đời.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| E01 | Tạo email xác nhận giao dịch | Payload chỉ có field được duyệt cho mục đích giao dịch. |
| E02 | Người dùng không đủ điều kiện nhận tiếp thị | API/worker không gửi và ghi lý do tối thiểu. |
| E03 | Unsubscribe khi message đang queue | Worker hủy message tiếp thị trước provider call. |
| E04 | Provider trả hard bounce | Địa chỉ được xử lý theo chính sách; không retry vô hạn. |
| E05 | Webhook chữ ký sai | Từ chối, không cập nhật preference/status. |
| E06 | Webhook gửi lặp | Xử lý idempotent, không nhân đôi tác vụ. |
| E07 | Payload có trường health_note ngoài allowlist | Producer/collector từ chối hoặc loại theo policy; test phải phát hiện. |
| E08 | Template nhận input chứa HTML/script | Escape an toàn, không thực thi nội dung. |
| E09 | Thay đổi địa chỉ email | Queue cũ và trạng thái xác minh được xử lý đúng. |
| E10 | Yêu cầu xóa hợp lệ | Xử lý các hệ thống thuộc phạm vi và ghi bằng chứng. |
| E11 | API key bị thu hồi | Gửi bị dừng an toàn; secret không lộ trong log. |
| E12 | Staging gửi ngoài allowlist | Request bị chặn. |
| E13 | Gửi tới nhóm người nhận | Không lộ địa chỉ qua To/CC hoặc attachment. |
| E14 | Mở rộng template | Không xuất thêm field do entity thay đổi. |
| E15 | Retry sau lỗi tạm thời | Idempotency ngăn gửi trùng và kiểm tra preference mới nhất. |

### 19.1. Test bằng dữ liệu giả

Dùng địa chỉ miền .invalid, mã tham chiếu giả và marker như TEST_HEALTH_NOTE_DO_NOT_SEND. Sau khi chạy, kiểm request tới provider sandbox/mock, queue, dead-letter, app logs, tracing, error tracking, webhook và dashboard. Xác minh marker chỉ xuất hiện nơi được dự kiến hoặc không đến provider nếu bị cấm.

Không dùng dữ liệu sức khỏe thật để thử xem email có lộ không khi fixture tổng hợp có thể tái hiện lỗi.

### 19.2. Tiêu chí đạt

- Không gửi khi mục đích hoặc điều kiện chưa rõ.
- Không có field ngoài allowlist trong payload.
- Preference/suppression được kiểm tra trước gửi.
- Webhook xác thực và xử lý chống replay/duplicate.
- Secret không xuất hiện trong code hoặc log.
- Retention/deletion bao phủ queue, provider, event và bản sao.
- Có bằng chứng kiểm thử và owner cho ngoại lệ.

## 20. Tích hợp vào CI/CD và phát hành

~~~mermaid
flowchart TD
    A["Pull request email integration"] --> B["Review purpose và data-flow"]
    B --> C["Schema/payload allowlist tests"]
    C --> D["Preference/suppression tests"]
    D --> E["Webhook signature/idempotency tests"]
    E --> F["Template/XSS/header tests"]
    F --> G["Retention/deletion tests"]
    G --> H{"Các test trọng yếu đạt?"}
    H -->|"Không"| I["Block release và sửa"]
    H -->|"Có"| J["Deploy staging với provider sandbox"]
    J --> K["Canary và kiểm outbound payload"]
    K --> L{"Đạt tiêu chí?"}
    L -->|"Không"| M["Pause gửi, điều tra và remediation"]
    L -->|"Có"| N["Mở rollout có giám sát"]
~~~

Trước production:
- Xác minh sender domain và DNS theo yêu cầu provider.
- Kiểm API key và webhook secret theo môi trường.
- Chạy test với danh sách recipient nội bộ.
- Kiểm template version, subject và tracking flags.
- Kiểm suppression sync và unsubscribe propagation.
- Kiểm giới hạn gửi và kill switch.
- Ghi người phê duyệt, phiên bản triển khai và bằng chứng.

## 21. Giám sát trong production

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Accepted/delivered rate | Trạng thái kỹ thuật gửi thư | Không chứng minh người dùng đã đọc. |
| Bounce rate theo loại | Độ chính xác danh sách và khả năng gửi | Không lập hồ sơ không cần thiết. |
| Complaint rate | Dấu hiệu thư bị coi là không mong muốn | Cần suppression phù hợp. |
| Suppression enforcement failures | Cố gửi tới người đã bị chặn | Cần điều tra ưu tiên. |
| Payload schema violations | Field ngoài allowlist | Phân loại độ nhạy và đích nhận. |
| Webhook signature failures | Request giả mạo hoặc cấu hình lỗi | Cần điều tra trước khi kết luận. |
| Duplicate send rate | Lỗi idempotency/retry | Đánh giá ảnh hưởng người nhận. |
| Deletion propagation status | Yêu cầu còn pending ở đâu | Không gộp UNKNOWN thành PASS. |
| Provider access changes | Thay đổi quyền/API key | Audit và review định kỳ. |

Không dùng tỷ lệ mở thư làm thước đo chất lượng privacy. Nếu tracking không cần thiết, tắt đi. Nếu có mục đích đo lường phù hợp, cần xác định điều kiện, phạm vi và retention.

## 22. Ứng phó sự cố email

Các kịch bản thường gặp:
- Gửi nhầm email hoặc lộ danh sách recipient.
- Template mới đưa dữ liệu nhạy cảm vào subject/body.
- API key bị lộ và bị lợi dụng gửi thư hoặc export.
- Webhook giả làm sai trạng thái suppression.
- Provider/subprocessor bị xâm nhập.
- Queue không hủy message sau khi người dùng rút lựa chọn.
- Tracking pixel hoặc link bị cấu hình vượt mục đích.

### 22.1. Hành động ban đầu

1. Dừng campaign hoặc loại message gây tác động bằng kill switch phù hợp.
2. Thu hồi key/secret bị nghi lộ và xác minh quyền liên quan.
3. Tạm dừng webhook hoặc cô lập endpoint nếu nghi giả mạo.
4. Giữ bằng chứng cần thiết với quyền hạn chế; không sao chép toàn bộ thư vào ticket.
5. Xác định loại thư, người nhận, trường dữ liệu, thời gian và đích đã nhận.
6. Kiểm tra queue, provider, tracking, export và bản sao.
7. Đánh giá tác động tới cá nhân và nghĩa vụ thông báo theo quy định áp dụng.
8. Phối hợp provider để chặn, điều tra và xử lý trong phạm vi họ kiểm soát.

### 22.2. Ví dụ gửi nhầm người nhận

Một email xác nhận có tên dịch vụ nhạy cảm bị gửi tới địa chỉ cũ. Cần dừng các message tiếp theo tới địa chỉ đó; xác định email accepted/delivered/bounce; kiểm tra thư có thông tin của người khác hay attachment không; đánh giá tác động; xem provider có khả năng thu hồi không nhưng không hứa xóa khỏi mailbox; xác minh địa chỉ đúng trước khi gửi lại; ghi quyết định, mức chắc chắn và biện pháp phòng ngừa.

Delivered là trạng thái kỹ thuật của hệ thống gửi, không chứng minh đúng người đã đọc thư.

## 23. Ví dụ tích hợp: xác nhận lịch và bản tin

Nền tảng có hai loại email: xác nhận/nhắc lịch và bản tin sản phẩm. Có thể dùng chung provider nhưng phải giữ mục đích và trạng thái riêng.

Thiết kế:
- Tách template giao dịch và template tiếp thị.
- Tách purpose code và quyền gọi service.
- Dùng payload allowlist khác nhau.
- Kiểm tra địa chỉ và trạng thái gửi theo từng message.
- Chỉ bật tracking cho loại thư đã được đánh giá và có điều kiện phù hợp.
- Dùng suppression service làm nguồn chuẩn cho unsubscribe/complaint.
- Re-check suppression ngay trước gửi.
- Dùng webhook đã xác thực để cập nhật trạng thái tối thiểu.
- Đặt retention riêng cho queue, provider events, logs và suppression.
- Phân quyền dashboard provider theo nhiệm vụ.

### 23.1. Pseudocode kiểm tra gửi

~~~typescript
type EmailPurpose =
  | "appointment_confirmation"
  | "appointment_reminder"
  | "marketing_newsletter";

async function maySend(message: EmailMessage): Promise<boolean> {
  const purpose = message.purpose;
  const recipient = await recipientRepository.get(message.recipientRef);

  if (!recipient || !recipient.emailVerified) return false;

  const policy = await purposePolicy.get(purpose);
  if (!policy || !policy.isEnabled) return false;

  if (await suppressionService.blocks(recipient.ref, purpose)) {
    return false;
  }

  if (policy.requiresPreference) {
    const preference = await preferenceRepository.get(
      recipient.ref,
      purpose
    );
    if (!preference || preference.status !== "allowed") return false;
  }

  return true;
}
~~~

Đây là mã giả. Trạng thái xác minh, purpose policy và suppression service cần được định nghĩa theo chính sách thực tế. Với email giao dịch, không mặc định dùng quy tắc đồng ý giống tiếp thị; phải xác định điều kiện riêng và áp dụng pháp luật phù hợp.

### 23.2. Template không tự truy cập hồ sơ

Worker chỉ nhận template ID đã duyệt, purpose code, recipient reference/địa chỉ đã xác minh, biến tối thiểu theo schema, message reference và idempotency key. Template không được truy cập database tùy ý hoặc lấy toàn bộ đối tượng user. Nếu cần thêm trường, thay đổi phải qua review và test payload.

## 24. Checklist triển khai

- [ ] Đã phân biệt email giao dịch, dịch vụ, tiếp thị và khảo sát theo mục đích.
- [ ] Có purpose statement và owner cho từng loại gửi.
- [ ] Đã xác định vai trò tổ chức, provider, recipient và subprocessor theo hoạt động.
- [ ] Đã đánh giá hợp đồng, vùng xử lý, truy cập hỗ trợ và retention provider.
- [ ] Payload chỉ có field tối thiểu và được kiểm bằng allowlist.
- [ ] Subject/body/link không đưa dữ liệu nhạy cảm không cần thiết.
- [ ] Template escape input, chống header injection và được version hóa.
- [ ] Preference/suppression được tách theo mục đích.
- [ ] Worker kiểm tra trạng thái mới nhất trước gửi.
- [ ] Queue có TTL, retry giới hạn và idempotency.
- [ ] API key/webhook secret được quản lý an toàn, tách môi trường.
- [ ] Webhook xác minh chữ ký, timestamp, schema và chống duplicate/replay.
- [ ] Recipient, attachment và header không làm lộ người khác.
- [ ] Tracking được đánh giá mục đích, điều kiện, minh bạch và retention.
- [ ] Log/audit chỉ giữ metadata cần thiết, không chứa body, token hoặc secret.
- [ ] Có workflow truy cập/chỉnh sửa/xóa và xử lý suppression phù hợp.
- [ ] Retention/deletion bao phủ queue, provider, webhook, logs, reports và backup.
- [ ] Có test dữ liệu giả, negative tests, staging allowlist và canary.
- [ ] Có kill switch, playbook gửi nhầm/lộ key và kênh phối hợp provider.
- [ ] Có metrics, owner, evidence và trigger đánh giá lại.

## 25. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Người dùng nhập email để nhận xác nhận lịch. Vì sao không thể tự động thêm họ vào danh sách bản tin?

*Gợi ý:* mục đích khác nhau, điều kiện xử lý và lựa chọn phải được đánh giá riêng.

**Câu hỏi 2.** Message tiếp thị đã nằm trong queue trước khi người dùng unsubscribe. Kiểm tra lúc enqueue có đủ không?

*Gợi ý:* worker cần re-check trạng thái trước provider call và xử lý retry/scheduled jobs.

**Câu hỏi 3.** Vì sao không gửi toàn bộ customer entity cho provider rồi để template chọn trường?

*Gợi ý:* payload dư, quyền rộng, log, retention và thay đổi schema ngoài dự kiến.

**Câu hỏi 4.** Provider webhook báo unsubscribe nhưng chữ ký không hợp lệ. Hệ thống nên làm gì?

*Gợi ý:* xác minh nguồn trước khi cập nhật; ghi lỗi ở mức metadata và điều tra.

**Câu hỏi 5.** Người dùng yêu cầu xóa địa chỉ email. Vì sao cần đánh giá suppression record riêng?

*Gợi ý:* tránh gửi lại trái lựa chọn; xác định mục đích, phạm vi tối thiểu, retention và điều kiện giữ hợp lệ.

**Câu hỏi 6.** Provider báo delivered. Có thể kết luận đúng người đã đọc thư không?

*Gợi ý:* delivered là trạng thái kỹ thuật; mailbox có thể dùng chung hoặc chuyển tiếp.

## 26. Bài tập tình huống: tích hợp provider cho nền tảng sức khỏe

Một nền tảng tư vấn sức khỏe có đặt lịch, xác nhận, nhắc tái khám và bản tin. Hệ thống lưu email, số điện thoại, mã lịch, ghi chú sức khỏe và trạng thái tiếp thị. Nhóm phát triển đề xuất:
- API nhận toàn bộ đối tượng user và appointment.
- Open/click tracking bật mặc định.
- Mọi webhook được lưu nguyên payload trong log.
- Message retry vô hạn khi provider tạm lỗi.
- Unsubscribe chỉ cập nhật trong frontend.
- Provider giữ event logs theo cấu hình mặc định chưa được review.

Hãy thực hiện:

1. Vẽ data flow từ ứng dụng tới queue, worker, provider, mailbox, webhook, analytics và backup.
2. Phân loại PII và nêu dữ liệu nhạy cảm không cần đưa vào payload.
3. Viết purpose statement riêng cho xác nhận, nhắc tái khám và bản tin.
4. Phân tích vai trò controller/processor/recipient và subprocessor cần xác minh.
5. Thiết kế payload allowlist cho từng loại thư.
6. Viết state model cho preference, unsubscribe, complaint, bounce và địa chỉ chưa xác minh.
7. Mô tả race condition khi unsubscribe và cách ngăn gửi tiếp.
8. Xây webhook verification, idempotency và retry strategy.
9. Đề xuất retention/deletion cho database, queue, provider events, suppression, logs, tracking và backup.
10. Viết tối thiểu 12 test case trước phát hành, gồm gửi nhầm và lộ dữ liệu trong subject.
11. Đề xuất metrics production và cảnh báo có owner.
12. Xây playbook cho tình huống email chứa ghi chú sức khỏe được gửi tới nhầm người.
13. Xác định nội dung cần privacy/legal review trước khi bật tracking hoặc chuyển dữ liệu sang khu vực khác.

**Tiêu chí hoàn thành:** giải pháp phải thể hiện mục đích rõ, dữ liệu tối thiểu, lựa chọn được thực thi, bên nhận được quản lý, bản sao có vòng đời và bằng chứng kiểm thử đủ để xác minh tích hợp không mở rộng rủi ro quyền riêng tư.

## 27. Kết luận

Tích hợp dịch vụ gửi email là một luồng xử lý dữ liệu cá nhân gồm nhiều điểm: tạo yêu cầu, kiểm tra mục đích, dựng payload, queue, worker, provider, mailbox, tracking, webhook, log và bản sao. Mỗi điểm có thể làm lộ địa chỉ, nội dung, quan hệ hoặc hành vi của cá nhân nếu không được thiết kế phù hợp.

Một tích hợp có trách nhiệm cần **tách mục đích, tối thiểu hóa payload, thực thi preference/suppression, bảo vệ template và secret, xác thực webhook, kiểm soát retry, quản lý provider, retention và deletion, hỗ trợ quyền chủ thể, kiểm thử và ứng phó sự cố**. Email đã gửi có thể nằm ngoài khả năng thu hồi của tổ chức; vì vậy giảm dữ liệu trước khi gửi và xác định đúng người nhận là những quyết định quan trọng ngay từ thiết kế.

