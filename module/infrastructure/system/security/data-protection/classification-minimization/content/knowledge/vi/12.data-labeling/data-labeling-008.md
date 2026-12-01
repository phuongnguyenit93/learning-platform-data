# Label trên message

## 1. Vì sao cần gắn label trên message?

Một tổ chức có thể phân loại cơ sở dữ liệu khách hàng là **Mật**, nhưng khi một bản ghi được chuyển thành message gửi qua API, hàng đợi, hệ thống sự kiện hoặc công cụ chat, nhãn của database **không tự động đi theo**. Consumer có thể ghi payload vào log, sao chép sang kho phân tích, chuyển tiếp cho một đối tác hoặc giữ message lỗi trong dead-letter queue (DLQ). Nếu không biết message chứa loại dữ liệu nào và được phép phục vụ mục đích gì, các điểm nhận rất dễ xử lý quá phạm vi.

**Label trên message** là thông tin phân loại được gắn cho một đơn vị dữ liệu truyền/trao đổi, nhằm cho phép các hệ thống và con người **nhận biết mức bảo vệ và áp dụng chính sách phù hợp trong suốt hành trình của message**. Message có thể là tin nhắn hỗ trợ, email, webhook, sự kiện nghiệp vụ, lệnh xử lý bất đồng bộ, bản ghi từ stream hoặc gói trao đổi giữa microservice.

Bài học thuộc chương **Label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích, phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Message labeling là mắt xích nối **nhãn trên tài sản dữ liệu** với **quyền xử lý ở từng bước truyền, lưu và tiêu thụ**.

Sau bài học, người học có thể:

1. Phân biệt nhãn message, nhãn của trường dữ liệu, category tag, metadata vận chuyển và chính sách truy cập.
2. Thiết kế message envelope mang đủ thông tin phân loại mà **không làm lộ thêm dữ liệu nhạy cảm qua header**.
3. Quy định cách gắn nhãn tại producer, xác minh ở consumer và kế thừa/điều chỉnh nhãn khi biến đổi, chia tách hoặc tổng hợp.
4. Giảm dữ liệu trong chat, API/event payload, log, queue, DLQ, bản sao phân tích và dữ liệu kiểm thử.
5. Liên kết label với purpose, owner, bên nhận, retention, xóa và kiểm soát truy cập, đồng thời tránh coi nhãn là “giấy phép” xử lý.
6. Kiểm thử các tình huống thiếu nhãn, nhãn giả, schema mới, retry, replay, chuyển đối tác và xử lý sự cố.

## 2. Phân biệt label với những thuộc tính khác của message

Một message thường có **payload**, **metadata kỹ thuật** và **metadata quản trị**. Label là một dạng metadata quản trị, nhưng không phải tất cả metadata đều là label.

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Payload** | Message chứa thông tin hay sự kiện gì? | Trạng thái đơn giao, nội dung hỗ trợ, địa chỉ người nhận |
| **Envelope/header** | Ai gửi, loại sự kiện, phiên bản schema, thời điểm, correlation ID? | event_type, schema_version, request_ref |
| **Classification label** | Nếu message bị lộ/sửa/mất hoặc dùng sai, cần mức bảo vệ nào? | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED |
| **Category tag** | Message có loại dữ liệu cần lưu ý nào? | personal_contact, payment_reference, health_context |
| **Purpose tag** | Message được xử lý để hoàn thành mục đích nào? | fulfill_delivery, resolve_support_ticket |
| **Phạm vi dữ liệu/người nhận** | Những bản ghi, vai trò, hệ thống nào được phép nhận? | assigned_shipments_only, delivery-service |
| **Retention profile** | Message và bản sao được giữ trong điều kiện nào? | delivery-event-retention-v1 |
| **Policy decision** | Truy cập cụ thể có được cho phép sau khi đánh giá toàn bộ điều kiện? | allow/deny/quarantine do hệ thống kiểm soát quyết định |

Nhãn **không phải** token xác thực, không tự chứng minh nguồn gửi đáng tin và **không thay thế** việc kiểm tra quyền. Một người dùng không có quyền không được đọc dữ liệu chỉ vì message mang nhãn INTERNAL. Ngược lại, một message CONFIDENTIAL có thể được xử lý hợp lệ khi người nhận được xác thực, có mục đích đúng và phạm vi truy cập phù hợp.

### 2.1. Label theo thông tin thực tế, không theo tên kênh

Topic tên public-events vẫn có thể chứa số điện thoại nếu producer lỡ đưa sai trường vào payload. Ngược lại, topic nội bộ chưa chắc luôn chứa dữ liệu mật. **Tên queue, broker, endpoint hay folder chỉ là tín hiệu về môi trường**, không chứng minh nội dung message.

Message có thể chứa nhiều tài sản dữ liệu khác nhau. Ví dụ một lệnh giao hàng có **mã đơn, địa chỉ, số điện thoại và hướng dẫn giao**; một thông báo vận hành có thể chỉ có mã tham chiếu và trạng thái. Cần đánh giá theo **những trường thực sự nằm trong thông điệp** và khả năng liên kết với nguồn khác.

### 2.2. Label nội bộ khác nhóm dữ liệu theo pháp luật

CONFIDENTIAL hoặc RESTRICTED là nhãn do tổ chức định nghĩa. Những tag như personal_data, sensitive_personal_data hoặc health_context mô tả nhóm dữ liệu/các tín hiệu cần rà soát theo chính sách và quy định áp dụng. Không nên dùng nhãn nội bộ để suy luận tự động rằng đã đáp ứng điều kiện xử lý pháp lý. Cũng không mặc định một message không thuộc nhóm dữ liệu pháp lý đặc biệt thì có thể công khai.

## 3. Các loại message cần được xem xét

| Loại message | Ví dụ | Nguy cơ dễ bỏ sót |
| --- | --- | --- |
| **Chat/tin nhắn hỗ trợ** | Mô tả lỗi, ảnh chụp, nội dung hội thoại | Khách hàng dán secret, số định danh hoặc thông tin người thứ ba |
| **Email/thông báo** | Subject, body, người gửi, danh sách nhận, file đính kèm | Header và subject cũng có thể tiết lộ nội dung nhạy cảm |
| **API request/response** | Tạo đơn, trả hồ sơ, webhook | Trả toàn bộ entity thay vì các trường consumer cần |
| **Business event** | OrderCreated, ShipmentAssigned, PaymentSettled | Bản sao dữ liệu cá nhân phát tán tới nhiều subscriber |
| **Command bất đồng bộ** | ProcessRefund, SendDeliveryNotification | Dữ liệu cần cho tác vụ bị lưu lâu trong queue/DLQ |
| **Stream/change event** | CDC từ database, luồng cập nhật liên tục | Nhãn nguồn bị mất khi chuyển trường thành payload |
| **Thông báo công cụ nội bộ** | Alert, ticket, audit event | Dữ liệu nhạy cảm bị chèn vào mô tả lỗi hoặc tracing |
| **Đầu vào/đầu ra hệ thống AI** | Prompt, kết quả trích xuất, bản tóm tắt | Mô hình/chuỗi xử lý tạo dữ liệu dẫn xuất nhạy cảm mới |

Không phải message nào cũng phải mang toàn bộ metadata chính sách ngay trong payload. Có thể dùng **tham chiếu chính sách trong registry** và thực thi tại gateway/consumer, miễn là liên kết đáng tin cậy, có phiên bản và khả năng kiểm chứng. Độ chi tiết cần phù hợp mức rủi ro và đặc điểm hạ tầng.

## 4. Mô hình nhãn tham khảo

Một chính sách mẫu có thể dùng:

| Nhãn | Diễn giải | Hướng xử lý điển hình |
| --- | --- | --- |
| **PUBLIC** | Nội dung đã được phép công bố, tác động tiết lộ thấp | Vẫn xác minh tính toàn vẹn và quyền phát hành |
| **INTERNAL** | Chỉ phục vụ hoạt động nội bộ, không phải công khai | Xác thực người nhận, giới hạn kênh chia sẻ |
| **CONFIDENTIAL** | Có thông tin cá nhân, thương mại hoặc nghiệp vụ nhạy cảm | Quyền theo nhiệm vụ, hạn chế export, bảo vệ lưu/truyền |
| **RESTRICTED** | Lộ hoặc sửa sai có thể gây hậu quả rất nghiêm trọng | Giới hạn mạnh bên nhận, kiểm soát đặc biệt và rà soát |
| **REVIEW_REQUIRED** | Chưa đủ bằng chứng để quyết định nhãn hoặc có mâu thuẫn | Chặn chuyển tiếp ngoài phạm vi an toàn, yêu cầu rà soát |

Đây là **thang minh họa của tổ chức**, không phải mức do bất kỳ quy định nào bắt buộc đặt tên. Một số hệ thống tách nhãn bảo mật, nhãn dữ liệu cá nhân và nhãn phân vùng xử lý. Cần định nghĩa rõ thang so sánh để các dịch vụ xử lý nhất quán.

### 4.1. Gắn nhãn toàn message hay theo trường?

| Lựa chọn | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Nhãn toàn message** | Dễ áp chính sách ở broker/gateway, dễ giám sát | Có thể bảo vệ quá rộng hoặc thiếu khả năng giảm trường |
| **Nhãn theo trường** | Hỗ trợ tạo bản riêng cho consumer và masking chính xác | Cần schema, lineage và kiểm thử chặt; khó với nội dung tự do |
| **Kết hợp cả hai** | Envelope có nhãn bao quát, schema có tag theo trường | Phải thống nhất quy tắc kế thừa và cập nhật khi schema đổi |

Với một message chứa nhiều loại dữ liệu, nhãn toàn message **không được yếu hơn mức bảo vệ cần thiết cho phần dữ liệu nhạy cảm nhất** nếu toàn payload không được tách theo quyền đáng tin cậy. Consumer không được tự hạ nhãn chỉ vì không dùng vài trường; hãy **tạo message dẫn xuất đã loại trường**, xác minh nội dung còn lại và duyệt nhãn của bản đó khi cần.

### 4.2. Nhãn không nên làm lộ bí mật qua header

Một envelope có thể được ghi vào tracing, log broker hoặc công cụ vận hành. Vì vậy:

- Không đặt **số điện thoại, email, chẩn đoán, token hoặc địa chỉ** trong tên topic, routing key, tag hay correlation ID.
- Category tag có thể nhạy cảm trong ngữ cảnh cụ thể: nhãn health_context liên kết với mã cá nhân cũng có thể tiết lộ thông tin.
- Dùng mã tài sản, mã policy và ID ngẫu nhiên/không mang nội dung nếu phù hợp; bảo vệ quyền xem metadata.
- Kiểm tra broker và tầng quan sát có mã hóa/bảo vệ **header** và bản sao như payload hay không; không mặc định chỉ vì body được mã hóa.

## 5. Cấu trúc message envelope minh họa

Ví dụ một event giao hàng. Schema dưới đây **do bài học định nghĩa**, không phải tiêu chuẩn bắt buộc của Kafka, AMQP hay CloudEvents:

~~~json
{
  "message_id": "evt-8e4d",
  "event_type": "DeliveryContactRequested",
  "schema_version": "2",
  "producer": "order-service",
  "occurred_at": "2026-11-30T08:00:00Z",
  "classification": {
    "label": "CONFIDENTIAL",
    "policy_id": "message-data-policy-v3",
    "decision_source": "trusted-order-policy",
    "asset_ids": ["order.delivery_contact"],
    "category_tags": ["personal_contact"],
    "purpose_id": "fulfill_delivery",
    "retention_profile_ref": "delivery-message-retention"
  },
  "routing": {
    "consumer_scope": ["approved-delivery-service"],
    "record_scope": "assigned_active_shipments_only"
  },
  "payload": {
    "order_ref": "ORD-204",
    "delivery_contact_ref": "CONTACT-opaque-ref",
    "requested_action": "contact_recipient"
  }
}
~~~

Trong ví dụ này, producer truyền **tham chiếu liên hệ** thay cho số điện thoại hoặc địa chỉ thật. Consumer có quyền sẽ tra cứu dữ liệu gốc trong một dịch vụ kiểm tra quyền và mục đích. Thiết kế này có thể giảm số bản sao trên broker, nhưng cần đánh giá **tính sẵn sàng, độ trễ, thời gian sống của tham chiếu và quyền ở dịch vụ tra cứu**. Khi nghiệp vụ đòi hỏi một bản snapshot để xử lý bất đồng bộ, có thể phải chuyển một tập trường tối thiểu thay vì tham chiếu; cần giải thích vì sao.

Một số thông tin về classification có thể được lưu riêng dưới dạng **broker header**, hoặc chỉ lưu ID trỏ tới chính sách nội bộ. Nếu dùng header, cần xác minh producer đáng tin và xử lý được trường hợp header bị loại bỏ, sửa hoặc không được hệ thống trung gian chuyển tiếp.

### 5.1. Bản ghi policy registry

Thông tin nằm trong message nên gọn, nhưng registry có thể giữ:

~~~yaml
policy_id: message-data-policy-v3
owner: order-data-owner
classification_taxonomy_version: 3
purpose_id: fulfill_delivery
asset_id: order.delivery_contact
default_label: CONFIDENTIAL
allowed_producers:
  - order-service
allowed_consumers:
  - approved-delivery-service
allowed_operations:
  - transmit_reference
  - resolve_contact_for_assigned_order
prohibited_fields_in_transport:
  - customer_payment_details
  - order_history
  - authentication_token
record_scope: assigned_active_shipments_only
required_controls:
  - authenticated_service_identity
  - server_side_record_authorization
  - no_raw_contact_in_logs
  - approved_transport_protection
retention_rule_ref: delivery-message-retention
owner_approval_ref: approved-purpose-record
review_triggers:
  - new_field
  - new_consumer
  - new_purpose
  - changed_retention
~~~

Các mã tham chiếu và trạng thái trong YAML là **giả định minh họa**. Trong triển khai, policy phải có nguồn kiểm soát quyền thay đổi, phiên bản, người phê duyệt và bằng chứng hiệu lực; string owner_approval_ref không tự chứng minh hoạt động đã được cho phép.

## 6. Nhãn được gắn ở đâu trong đường đi?

Nên xem label là một phần của **hợp đồng dữ liệu và chính sách thực thi** giữa các thành phần, không phải chữ trang trí trong giao diện.

~~~mermaid
flowchart TD
    SRC[Data asset có owner và classification] --> PROD[Producer chọn trường theo purpose]
    REG[Policy registry đã duyệt] --> PROD
    PROD --> LABEL[Gắn label và policy reference]
    LABEL --> CHECK[Kiểm tra schema, nhãn và nguồn]
    CHECK -->|Hợp lệ| BROKER[(Broker / queue / stream)]
    CHECK -->|Thiếu hoặc mâu thuẫn| QUAR[Chặn hoặc quarantine có kiểm soát]
    BROKER --> CONS[Consumer xác thực và kiểm tra quyền]
    CONS -->|Đúng purpose/scope| PROCESS[Xử lý hoặc tạo message dẫn xuất]
    CONS -->|Sai phạm vi| DENY[Từ chối, ghi sự kiện tối thiểu]
    PROCESS --> DST[(Điểm lưu được duyệt)]
    PROCESS --> OUT[Message mới: đánh giá và kế thừa nhãn]
    BROKER --> DLQ[(DLQ: nhãn và retention phù hợp)]
    BROKER --> AUDIT[(Audit tối thiểu, không payload nhạy cảm)]
~~~

### Bước 1 – Data owner xác định phạm vi

Từ data inventory, xác định nguồn dữ liệu, nhãn, mục đích, trường được phép, quy tắc retention, bên nhận và điều kiện xử lý liên quan. **Producer không tự ý thay đổi mục đích** khi thấy có thể tận dụng một trường cho dịch vụ khác. Với message tích hợp đối tác, phải đánh giá ranh giới chia sẻ và điều kiện áp dụng trước khi gửi.

### Bước 2 – Producer tối thiểu hóa và gắn nhãn

Producer là nơi thuận lợi để tạo DTO chỉ có trường cần thiết. Trước khi publish, nó xác định classification từ **schema và policy nguồn đáng tin**, kiểm tra dữ liệu thực tế theo khả năng hệ thống, đồng thời gắn schema_version và policy_id để consumer diễn giải đúng.

### Bước 3 – Tầng truyền kiểm tra cấu trúc và đường đi

Broker/gateway có thể kiểm tra danh tính producer, topic được phép, schema và một số header, nhưng không được mặc định broker hiểu mọi mục đích nghiệp vụ hoặc giải mã được mọi payload. Các kiểm tra về quyền theo **bản ghi/tenant** thường cần được thực hiện tại ứng dụng hoặc dịch vụ chính sách chuyên trách.

### Bước 4 – Consumer quyết định xử lý

Consumer xác thực danh tính của chính mình, kiểm tra purpose, quyền trên tài sản, loại event, record scope và nhãn/metadata. Hệ thống không được coi label do producer gửi là bằng chứng duy nhất rằng consumer có quyền nhận. Nếu policy hết hạn hoặc consumer mới chưa được duyệt, **chặn hoặc xử lý theo cơ chế an toàn đã quy định**.

### Bước 5 – Theo dõi bản sao và sự kiện thay đổi

Khi message được chuyển vào database, cache, index, BI, log, DLQ, backup hoặc SaaS, điểm nhận phải biết **nguồn, nhãn và retention**. Nếu một nhãn bị nâng mức hoặc một luồng bị thu hồi, hệ thống cần có cách xác định những downstream storage nào có thể còn bản sao.

## 7. Kế thừa label khi message được biến đổi

Vấn đề khó không chỉ là gắn nhãn ban đầu mà là **duy trì nghĩa của nhãn sau mỗi phép biến đổi**.

| Phép biến đổi | Rủi ro | Quy tắc tham khảo |
| --- | --- | --- |
| **Forward nguyên payload** | Header nhãn bị mất hoặc đổi | Giữ nhãn và policy reference; xác minh đường truyền |
| **Đổi định dạng JSON → Avro/Protobuf** | Schema mới bỏ tag hoặc chuyển nhầm trường | Ánh xạ nhãn theo schema version, kiểm thử hợp đồng |
| **Tách một message thành nhiều message** | Message con chứa ít trường hơn nhưng nhãn bị hạ tùy tiện | Gắn nhãn theo trường thực còn lại, có bằng chứng biến đổi |
| **Gộp nhiều nguồn** | Thông tin kết hợp tạo suy luận nhạy cảm mới | Đánh giá mức tác động nghiêm trọng nhất, đồng thời xem rủi ro phát sinh |
| **Tổng hợp/thống kê** | Nhóm nhỏ hoặc lọc chồng lấn có thể tái nhận dạng | Kiểm tra ngưỡng nhóm, khả năng kết hợp trước khi gán nhãn mới |
| **Masking/pseudonymization** | Bản gốc vẫn ở nguồn hoặc khóa ánh xạ còn tồn tại | Không tự coi là ẩn danh hoặc hạ nhãn |
| **Tóm tắt bằng AI** | Đầu ra có thể tiết lộ hoặc suy luận nội dung nhạy cảm | Xếp nhãn riêng đầu ra; kiểm soát quyền và retention |
| **Retry/replay** | Bản cũ có chính sách hoặc quyền đã thay | Tái đánh giá thời hạn, chính sách và khả năng xử lý hợp lệ |

### 7.1. Quy tắc hạ nhãn phải có bằng chứng

Khi một event CONFIDENTIAL tạo ra một event chỉ có tổng số đơn mỗi tháng, **có thể** xem xét nhãn thấp hơn, nhưng không phải chỉ vì xóa các trường tên và số điện thoại. Nếu số liệu chỉ có một khách hàng trong một nhóm, hoặc người nhận có khả năng ghép với nguồn khác, kết quả vẫn có thể tiết lộ cá nhân.

Quy trình hợp lý gồm: mô tả phép biến đổi, xác định người nhận và mục đích, kiểm tra nội dung dẫn xuất, xét tái nhận dạng, phê duyệt bởi vai trò có thẩm quyền khi chính sách yêu cầu, gắn nhãn mới và giữ lineage từ nguồn.

### 7.2. Label từ client là dữ liệu không đáng tin

Một user có thể gửi message với header label=PUBLIC dù body chứa số định danh. **Không cho người dùng tự chọn PUBLIC để vượt DLP**, không dùng header như quyền truy cập và không coi kết quả quét tự động không phát hiện nhạy cảm là chứng cứ chắc chắn rằng message an toàn.

Khi nguồn hoặc nhãn có mâu thuẫn, có thể gắn REVIEW_REQUIRED, chặn gửi ra ngoài hoặc đưa vào queue cách ly chỉ dành cho người có quyền rà soát. Nếu chỉ cần hiển thị lỗi cho người gửi, phản hồi nên cung cấp **mã lý do an toàn**, không đưa nội dung nhạy cảm vào thông báo lỗi hoặc log.

## 8. Label trên chat, email và message do con người viết

Với hệ thống chat, người dùng có thể nhập nội dung tự do và đính kèm ảnh/tệp. Vì vậy **không thể chỉ dựa vào schema** để biết message có gì. Một cuộc hội thoại hỗ trợ tài khoản có thể bất ngờ chứa mật khẩu, giấy tờ định danh, dữ liệu sức khỏe hoặc thông tin của người thứ ba.

### 8.1. Đề xuất cách gắn nhãn nhiều lớp

- **Nhãn của conversation/channel:** quy tắc mặc định cho nơi trao đổi, ví dụ phòng nội bộ hoặc ticket hỗ trợ.
- **Nhãn của từng message:** dựa trên nội dung thực và mục đích; có thể nghiêm ngặt hơn nhãn của channel.
- **Nhãn của từng attachment:** PDF, ảnh, bản ghi âm hoặc file xuất có thể nhạy cảm hơn body.
- **Nhãn của bản dẫn xuất:** transcript, bản dịch, tóm tắt, trích xuất OCR và kết quả tìm kiếm.
- **Quyền và bên nhận:** người trong room, nhóm được phân công, người nhận email và các tích hợp bot.

Một channel được xem là INTERNAL **không tự động cho phép** chia sẻ một attachment RESTRICTED cho tất cả thành viên. Quy tắc nên bảo vệ message và attachment ở mức phù hợp, đồng thời xử lý trường hợp người nhận không có quyền bằng cách từ chối tải hoặc yêu cầu dùng kênh được phép.

### 8.2. Gắn nhãn nội dung tự do không đồng nghĩa thu thêm nội dung

Có thể dùng hệ thống phát hiện category (ví dụ có secret, liên hệ cá nhân, dữ liệu sức khỏe) để **đề xuất** nhãn. Tuy nhiên:

1. Tránh lưu nguyên đoạn nhạy cảm vào dashboard DLP hoặc ticket rà soát nếu chỉ cần mã quy tắc.
2. Nếu bắt buộc kiểm tra nội dung, giới hạn người và hệ thống được tiếp cận, thời gian giữ và mục đích kiểm tra.
3. Với mức nhạy cảm cao hoặc dự đoán không chắc chắn, dùng cơ chế rà soát theo chính sách; không mặc định cho chia sẻ công khai.
4. Cẩn trọng với nhãn hiển thị trên màn hình, tiêu đề email hoặc notification: bản thân nhãn/tag kèm định danh có thể làm lộ bối cảnh.

### 8.3. Ví dụ tin nhắn hỗ trợ

Một khách hàng viết: “Đơn ORD-204 chưa giao; số liên hệ mới là ...”. Đội hỗ trợ cần dữ liệu để xử lý đúng đơn. Nhưng hệ thống giám sát có thể chỉ cần:

~~~json
{
  "event_type": "SupportMessageReceived",
  "message_ref": "msg-8f21",
  "ticket_ref": "ticket-204",
  "content_classification": "CONFIDENTIAL",
  "content_categories": ["personal_contact"],
  "logging_policy": "metadata_only"
}
~~~

Không cần chuyển nguyên văn tin nhắn vào log ứng dụng hoặc công cụ phân tích vận hành. Event tham chiếu tới nội dung đã lưu ở nguồn có kiểm soát và consumer có quyền mới được tra cứu theo đúng nhiệm vụ.

## 9. Thiết kế kiểm soát kỹ thuật gắn với label

Nhãn chỉ hữu ích khi được ánh xạ sang **hành vi thực thi**. Những kiểm soát dưới đây cần được thiết kế theo chính sách và khả năng hệ thống, không coi mọi biện pháp là tự động có chỉ vì thêm trường label.

| Điểm kiểm soát | Quy tắc cần thể hiện | Bằng chứng |
| --- | --- | --- |
| **Producer/API** | Không publish trường ngoài purpose/schema; gắn nhãn từ nguồn đáng tin | Contract test, field mapping, policy version |
| **Gateway/broker** | Xác thực producer, hạn chế topic, bảo vệ message/header | IAM/ACL, cấu hình truyền/lưu, kiểm tra route |
| **Consumer** | Đúng service identity, purpose, tenant, vai trò, record scope | Kiểm thử allow/deny, audit tối thiểu |
| **Chuyển đổi/ETL** | Kế thừa hoặc đánh giá lại nhãn sau biến đổi | Lineage, bản đồ trường, test nhãn của output |
| **DLP và export** | Chặn luồng ra ngoài hoặc giảm trường khi chính sách không cho phép | Chính sách xuất, kết quả thử trường hợp phủ định |
| **Log/tracing** | Không ghi payload, secret và metadata nhạy cảm không cần thiết | Kiểm tra log đường thành công/lỗi |
| **Cache/queue/DLQ** | Có TTL/retention, quyền và nhãn tương ứng | Cấu hình runtime, thử hết hạn và redrive |
| **BI/search/AI** | Không dùng message cho mục đích mới khi chưa được xem xét | Contract đầu vào/đầu ra, kiểm soát truy vấn và dữ liệu dẫn xuất |
| **Backup/DR** | Bản sao tuân theo nhãn, quyền và chính sách giữ | Restore test, lifecycle, quyền khôi phục |
| **Test/staging** | Synthetic payload mặc định, không mang secret thật | Test fixture và kiểm tra nội dung môi trường |

### 9.1. Pseudocode kiểm tra trước khi xử lý

~~~python
def authorize_message(message, actor, policy_registry, trusted_identity):
    policy_id = message["classification"]["policy_id"]
    policy = policy_registry.lookup(policy_id)

    if policy is None or not policy.is_active:
        return False, "policy_not_active"
    if not trusted_identity.is_verified_producer(message["producer"]):
        return False, "untrusted_producer"
    if message["event_type"] not in policy.allowed_event_types:
        return False, "event_type_denied"
    if actor.service_id not in policy.allowed_consumers:
        return False, "consumer_denied"
    if message["classification"]["purpose_id"] != policy.purpose_id:
        return False, "purpose_mismatch"
    if not policy.validate_schema_and_field_scope(message):
        return False, "field_scope_denied"
    return True, "allowed_to_evaluate_record_scope"

def consume_message(message, actor, policy_registry, trusted_identity):
    allowed, reason = authorize_message(
        message, actor, policy_registry, trusted_identity
    )
    if not allowed:
        audit_event("message_denied", message["message_id"], reason)
        raise PermissionError("Message not authorized")

    # Kiểm tra phạm vi bản ghi/tenant tại nguồn đáng tin trước khi tác động.
    if not authorize_record_scope(actor, message):
        audit_event("message_denied", message["message_id"], "record_scope")
        raise PermissionError("Message not authorized")

    return process_minimal_payload(message["payload"])
~~~

Đây là **mã giả minh họa**: danh tính producer không thể được xác minh chỉ bằng một chuỗi trong payload; cần đối chiếu với kênh xác thực, broker identity hoặc bằng chứng có độ tin cậy phù hợp. Hàm authorize_record_scope phải kiểm tra nguồn phân quyền đáng tin, không tin mã tenant do client tùy ý gửi. Việc xử lý thiếu trường, lỗi parser hoặc policy bất khả dụng phải có **quy tắc an toàn đã xác định**; không tự chuyển sang allow.

### 9.2. Đảm bảo label không bị “rụng” trong chuyển đổi

Không giả định mọi framework, gateway hay broker chuyển tiếp tất cả header tùy chỉnh. Thiết lập kiểm thử:

- Producer → broker → consumer giữ đúng policy ID, schema version và classification label.
- Message qua retry, DLQ, redrive hoặc bridge sang giao thức khác vẫn được đánh giá bằng policy phù hợp.
- Consumer không xử lý message chưa gắn nhãn hoặc gắn nhãn không hợp lệ ở đường cần nhãn.
- Khi có version mới hoặc policy thu hồi, replay không tự sử dụng quyền cũ.
- Một processor tạo output mới phải cấp **ID và nhãn của output** phù hợp, giữ lineage thay vì copy nhãn một cách mù quáng.

## 10. Retention, xóa và bản sao của message

Một message được gửi “chỉ một lần” vẫn có thể tồn tại nhiều nơi: log producer, broker segment, replica, consumer offset, DLQ, cache, bảng kết quả, index tìm kiếm, snapshot, backup, tập tin export hoặc hệ thống bên nhận. Do đó việc gắn nhãn phải đi cùng **data map và lifecycle**.

### 10.1. Những trường hợp cần thiết kế riêng

| Nơi tồn tại | Câu hỏi retention | Hành động kiểm soát |
| --- | --- | --- |
| **Broker/stream** | Message được giữ bao lâu để consumer/replay hợp lệ? | Giới hạn retention, quyền topic và số bản sao cần thiết |
| **Queue đang chờ** | Message hết tác dụng khi công việc hoàn tất hay timeout? | TTL, kiểm soát retry và xử lý tác vụ cũ |
| **DLQ** | Ai được xem payload lỗi, giữ bao lâu, redrive có an toàn? | Quyền chặt, lịch dọn, masking/tránh secret và policy check khi redrive |
| **Log/trace/APM** | Cần event ID, mã lỗi hay toàn bộ payload? | Không log nội dung thô khi không cần, dọn log theo lịch |
| **Consumer database** | Dữ liệu đã chuyển thành bản ghi mới? | Kế thừa nhãn/owner/mục đích và quy tắc xóa |
| **Search/BI/AI** | Có bản dẫn xuất nào còn liên kết tới người? | Kiểm tra khả năng tái nhận dạng, quyền, thời hạn và xóa |
| **Backup/snapshot** | Bản sao cũ còn sau khi nguồn hết hạn không? | Lịch hết hạn, quyền restore và xử lý dữ liệu đã xóa sau khôi phục |
| **Đối tác/SaaS** | Payload được lưu và chia sẻ tiếp thế nào? | Phạm vi hợp đồng, nơi xử lý, thời hạn và cơ chế kết thúc |

**Retention của message không tự đồng nghĩa retention của bản ghi nghiệp vụ.** Một event giao hàng trong queue có thể cần tồn tại vài giờ hoặc ngày cho retry, trong khi thông tin giao dịch ở nguồn chính có thời hạn phù hợp với nghiệp vụ và nghĩa vụ giữ. Không dùng TTL ngắn làm mất khả năng xử lý hợp lệ; cũng không giữ DLQ vô hạn “để tiện debug”.

### 10.2. Giới hạn của việc xóa trong hệ thống bất biến/append-only

Một số stream hoặc audit log lưu bản ghi theo kiểu append-only và không hỗ trợ xóa từng message ngay. Khi có yêu cầu xóa hợp lệ, cần phân biệt:

1. **Ngừng xử lý và truy cập** dữ liệu không còn được phép sử dụng.
2. **Xóa, khử nhận dạng hoặc hủy tham chiếu** tại nguồn và những điểm hỗ trợ xóa theo chính sách.
3. **Quản lý thời hạn giữ của stream, replica và backup** cùng với kiểm soát quyền trong thời gian chờ hết hạn.
4. **Ghi lại yêu cầu xóa và kiểm soát replay** để dữ liệu đã xóa không bị tái tạo trái chính sách khi phục hồi hoặc phát lại event cũ.
5. **Theo dõi bên nhận** và những ngoại lệ lưu giữ hợp lệ có thời hạn, không tuyên bố “đã xóa ở mọi nơi” khi còn bản sao cần xử lý.

Ví dụ, hệ thống có thể giữ **mã tham chiếu opaque** trên message thay cho địa chỉ giao hàng thô. Khi dữ liệu gốc không còn được phép sử dụng, dịch vụ tra cứu có thể từ chối giải quyết tham chiếu đó. Cách này giảm nguy cơ dữ liệu cá nhân tồn tại dài hạn trên stream, nhưng vẫn phải đánh giá metadata, consumer đã tạo bản sao, nhu cầu phục hồi và các nghĩa vụ xử lý khác.

## 11. Phân loại và quản lý sự cố message

Các lỗi của hệ thống truyền message có thể tạo **điểm phơi lộ mới**:

- Producer phát nhầm sự kiện CONFIDENTIAL sang topic công khai.
- Header bị mất ở bridge, consumer mặc định hiểu message là PUBLIC.
- Log broker hoặc công cụ tracing ghi toàn bộ header chứa dữ liệu cá nhân.
- DLQ chứa payload có token sống trong thời gian dài.
- Nhãn bị hạ khi ETL chuyển message sang bảng BI.
- Event có trường mới nhưng consumer dùng schema cũ, không phát hiện dữ liệu nhạy cảm.
- Replay từ backup gửi lại bản ghi đã xóa hoặc chuyển message cho consumer không còn quyền.

Khi phát hiện, trước hết **chặn tiếp tục phát tán** trong phạm vi phù hợp, bảo toàn bằng chứng tối thiểu và xác định những nơi message đã đi qua. Nếu có secret còn hiệu lực, đánh giá và thu hồi/luân chuyển credential theo quy trình. Sau đó kiểm tra bản sao, nhãn, quyền, retention và khôi phục hoạt động hợp lệ. **Không đưa payload nhạy cảm vào ticket hoặc báo cáo sự cố một cách không cần thiết.**

### 11.1. Cảnh báo phải vừa hữu ích vừa an toàn

Một alert như “message_policy_violation; event_ref=evt-8e4d; consumer=unknown-consumer; reason=purpose_mismatch” thường hữu ích hơn việc đính nguyên payload chứa thông tin khách hàng. ID và metadata audit vẫn cần bảo vệ theo ngữ cảnh vì có thể liên kết ngược với dữ liệu hoặc lịch xử lý.

## 12. Kiểm thử end-to-end của message labeling

Hệ thống có nhãn trên giao diện nhưng không kiểm tra consumer hoặc bản sao vẫn có thể làm lộ dữ liệu. Cần thử cả **đường thành công và đường lỗi**.

| Kịch bản thử | Mong đợi |
| --- | --- |
| Event hợp lệ, đúng purpose và consumer | Chỉ các trường đã duyệt được xử lý, audit không có payload thô |
| Message thiếu label hoặc policy_id | Không tự mặc định PUBLIC; chặn/quarantine theo chính sách |
| Header label giả từ client | Bị đối chiếu nguồn chính sách đáng tin, không tự cấp quyền |
| Producer publish trường mới nhạy cảm | Contract/schema test báo vi phạm hoặc yêu cầu phân loại lại |
| Consumer khác tenant/không được duyệt | Không nhận hoặc không giải quyết dữ liệu nguồn |
| Message đi qua bridge/transformer | Label, policy reference và lineage không bị mất |
| Split/join/aggregate nhiều message | Output được phân loại theo nội dung và khả năng suy luận |
| Retry → DLQ → redrive | Quyền, retention và policy phiên bản hiện hành được kiểm tra |
| Log khi deserialize hoặc xử lý lỗi | Không lưu token, địa chỉ hoặc body thô không cần |
| Thu hồi quyền của consumer | Message cũ không được phát lại để vượt quyền mới |
| Xóa hồ sơ tại nguồn | Các consumer/bản dẫn xuất xử lý yêu cầu, replay không hồi sinh dữ liệu |
| Backup restore | Kiểm tra quyền, policy, trạng thái xóa và dữ liệu dẫn xuất sau phục hồi |
| Tập dữ liệu test | Không có thông tin sản xuất thật hoặc secret sống ngoài phạm vi ngoại lệ |

### 12.1. Chỉ số theo dõi

| Chỉ số | Cách tính tham khảo | Điều cần cảnh giác |
| --- | --- | --- |
| **Độ bao phủ label** | Message thuộc phạm vi có nhãn hợp lệ / message phát hiện | Mẫu số phải gồm cả luồng shadow và tích hợp ngoài quy trình |
| **Tỷ lệ policy match** | Message khớp schema, producer, purpose, consumer / số message được kiểm | Không đồng nghĩa mọi nội dung đã được quét chính xác |
| **Số message thiếu/khác nhãn** | Sự kiện thiếu label, label mâu thuẫn hoặc policy hết hạn | Cần phân biệt producer lỗi, bridge làm rơi header và thay đổi schema |
| **Tỷ lệ nhãn được lan truyền** | Message output giữ hoặc cập nhật nhãn đúng / bản chuyển đổi được kiểm | Chỉ xác nhận khi kiểm tra cả payload và nguồn |
| **Số DLQ chứa dữ liệu nhạy cảm quá hạn** | Bản ghi lỗi quá retention đã duyệt | Cần xử lý nguyên nhân và đường redrive |
| **Tỷ lệ kiểm thử negative access PASS** | Test bị từ chối đúng / tổng test quyền phủ định | Cần đủ trường hợp tenant, consumer, record scope |
| **Thời gian đồng bộ thay đổi policy** | Từ duyệt nhãn mới đến khi toàn tuyến áp dụng | Có thể tồn tại cửa sổ lộ dữ liệu khi chuyển đổi |

Đếm số message được gắn label không đủ để chứng minh hệ thống an toàn. **Chất lượng nhãn, nguồn tin cậy, quyền thực tế, nơi phát sinh bản sao và hiệu quả xóa** mới là những thứ cần đối chiếu với dữ liệu thật và các bài kiểm thử.

## 13. Phân công trách nhiệm

| Vai trò | Công việc chính |
| --- | --- |
| **Data owner** | Xác định nhãn, mục đích, phạm vi người nhận và phê duyệt thay đổi trong quyền hạn |
| **Data steward** | Duy trì data inventory, ánh xạ field/category, lineage, quy tắc kế thừa và chất lượng metadata |
| **Business/Product owner** | Giải thích message phục vụ thao tác gì và dữ liệu nào thực sự cần |
| **Security/Privacy/Legal** | Đánh giá rủi ro, yêu cầu bảo vệ, điều kiện xử lý và các trường hợp đặc biệt theo thẩm quyền |
| **Producer team** | Tạo DTO tối thiểu, áp dụng nhãn từ policy đáng tin, kiểm thử schema và luồng publish |
| **Broker/Platform team** | Thiết lập IAM, ACL, bảo vệ đường truyền/lưu trữ, retention, DLQ, log vận hành và giám sát |
| **Consumer team** | Xác minh purpose, quyền và record scope; kiểm soát bản sao/dữ liệu dẫn xuất |
| **Data receiver/đối tác** | Chỉ nhận, dùng và giữ dữ liệu theo phạm vi, thời hạn, chia sẻ tiếp được duyệt |

**Data owner approval không tự động là căn cứ pháp lý**, và nhãn không tự thay quyết định cho phép. Các điều kiện xử lý theo quy định áp dụng phải được bộ phận có thẩm quyền xác nhận trước khi mở luồng nhạy cảm cho mục đích hoặc người nhận mới.

### 13.1. Thay đổi nào cần rà soát?

- Message thêm trường, đổi schema, đổi nguồn hoặc định nghĩa event.
- Thêm consumer/subscriber, bên nhận, bridge, SaaS hoặc công cụ AI.
- Mục đích mới như quảng cáo, phân tích hành vi hoặc huấn luyện mô hình.
- Chuyển từ gửi tham chiếu sang gửi thông tin cá nhân thô.
- Thay retention của topic, DLQ, log, backup hoặc bản lưu ở consumer.
- Thay nhãn/category của tài sản nguồn, hoặc phát hiện dữ liệu nhạy cảm không được dự kiến.
- Thêm khả năng replay, snapshot, export, search hoặc xử lý lại dữ liệu cũ.
- Có sự cố rơi header, lộ nội dung qua log, truy cập sai tenant hoặc thất bại xóa.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Điều chỉnh |
| --- | --- | --- |
| Gắn label PUBLIC theo tên topic | Payload có thể chứa trường nhạy cảm | Kiểm tra schema, nguồn và nội dung thực |
| Tin header do client tự gửi | Người gửi có thể giả label để vượt policy | Kiểm tra bằng producer identity và policy registry |
| Coi label là quyền truy cập | Consumer có thể đọc quá tenant hoặc mục đích | Kết hợp xác thực, record scope và purpose |
| Chỉ gắn nhãn ở database | Event, queue và bản sao mất ngữ cảnh | Truyền policy reference, giữ lineage |
| Consumer cứ nhận toàn bộ bản ghi | Tạo nhiều bản sao nhạy cảm không cần | Chỉ đưa field cần thiết, hoặc tham chiếu có kiểm soát |
| Mọi message dẫn xuất giữ nhãn thấp nhất | Join/suy luận có thể làm tăng tác động | Đánh giá nội dung và rủi ro ghép nguồn |
| Tự hạ nhãn sau masking giao diện | Bản gốc vẫn có thể tồn tại trong payload/broker | Tạo output giảm dữ liệu thật và rà soát |
| DLQ không có retention | Payload lỗi sống vô hạn, quyền debug rộng | Giới hạn thời gian, quyền, redrive an toàn |
| Log toàn bộ request và header | Làm lộ secret và dữ liệu cá nhân | Log ID, trạng thái, mã lỗi tối thiểu |
| Chỉ xóa tại database nguồn | Message cũ, replay, index và backup còn bản | Theo dõi lineage, kiểm soát phát lại và vòng đời |
| Xem mã tham chiếu là ẩn danh | Có thể liên kết ngược hoặc suy ra người | Đánh giá pseudonymization, quyền và metadata |
| Coi message từ DLQ là đáng tin sau retry | Policy hoặc quyền có thể thay theo thời gian | Kiểm tra lại trước redrive/consume |

## 15. Tình huống thực hành: message giao nhận qua broker

**Bối cảnh.** Một nền tảng thương mại điện tử phát event DeliveryAssigned tới broker. Payload hiện gồm order ID, tên, địa chỉ, số điện thoại người nhận, tổng tiền, phương thức thanh toán, ghi chú đơn và toàn bộ lịch sử mua hàng. Delivery Service cần tên, địa chỉ và cách liên lạc của **đúng đơn được phân công**. Marketing Service cũng subscribe topic để phân tích chuyển đổi; log consumer ghi nguyên payload khi lỗi; message thất bại được giữ trong DLQ vô hạn; staging dùng bản sao event production để thử luồng. Producer đặt label=INTERNAL theo topic.

### 15.1. Nhiệm vụ

1. Xác định những trường trong payload **thực sự cần** cho mục đích giao nhận. Trường nào không nên publish trên event này?
2. Đề xuất nhãn message và category tags hợp lý; giải thích vì sao không thể chỉ dựa vào tên topic.
3. Thiết kế phương án truyền **tham chiếu hoặc DTO tối thiểu**, có tính đến tính sẵn sàng của consumer.
4. Xác định chính sách với Marketing Service và điều kiện xử lý một mục đích phân tích khác.
5. Mô tả kiểm soát cần có ở producer, broker, consumer, log, DLQ, staging và backup.
6. Khi người dùng có yêu cầu xóa hợp lệ, giải thích cách quản lý dữ liệu ở nguồn và các bản sao/replay.
7. Đề xuất những bài kiểm thử âm tính chứng minh một consumer không được phép không thể sử dụng dữ liệu.

### 15.2. Đáp án định hướng

**Giảm trường:** event phục vụ giao nhận không cần lịch sử mua hàng, phương thức thanh toán hoặc tổng tiền nếu chúng không hỗ trợ chức năng được nêu. Có thể giữ mã đơn và tham chiếu liên hệ; nếu bắt buộc truyền dữ liệu snapshot, chỉ truyền tên, địa chỉ và phương thức liên hệ cần thiết của đơn đang giao tới consumer được duyệt.

**Nhãn:** dữ liệu liên hệ có tính cá nhân, nên áp dụng nhãn bảo vệ tương ứng theo chính sách nội bộ minh họa, ví dụ CONFIDENTIAL, kèm tag personal_contact và purpose fulfill_delivery. Label=INTERNAL dựa vào tên topic là không đủ khi message chứa thông tin liên hệ thực tế.

**Chia sẻ:** Marketing Service không có quyền kế thừa từ việc cùng subscribe một broker. Nếu cần báo cáo chuyển đổi, cân nhắc dữ liệu **tổng hợp ở nguồn** và đánh giá mục đích/căn cứ xử lý riêng; không cấp toàn bộ payload giao nhận để phân tích thuận tiện.

**Kiểm soát:** producer tạo DTO tối thiểu và label đáng tin, broker chỉ cho producer/consumer đúng ACL, consumer kiểm tra phân công/tenant, log không ghi payload thô, DLQ có retention và quyền hạn chế, staging dùng synthetic event, backup có lịch và quyền restore phù hợp. Thay đổi schema phải được kiểm thử lan truyền nhãn.

**Xóa và replay:** xác định tài sản và luồng bản sao, xử lý tại nguồn, cache/index/consumer store, DLQ và bên nhận theo chính sách; với broker/backup bất biến, kiểm soát thời hạn và quyền, ngăn message cũ hồi sinh bản ghi đã xóa khi replay hoặc restore. Giữ bằng chứng phù hợp, không tuyên bố xóa hoàn tất ở mọi nơi nếu còn bản sao hợp lệ chưa hết hạn.

**Kiểm thử:** thử Marketing Service đọc topic, consumer sai tenant giải quyết contact ref, payload có trường payment_details, message thiếu label, header label giả, DLQ redrive sau policy revocation, log deserialize lỗi và restore backup cũ. Đường không đáp ứng policy phải bị từ chối hoặc xử lý an toàn đã quy định.

## 16. Checklist triển khai label trên message

- [ ] Có danh mục **loại message, producer, consumer, schema và data owner**.
- [ ] Nhãn phản ánh nội dung/khả năng suy luận, không chỉ tên topic hay kênh.
- [ ] Đã tách **label bảo vệ, category tag, purpose và policy/authorization**.
- [ ] Có quy tắc nhãn toàn message, nhãn theo trường và cách xử lý nội dung hỗn hợp.
- [ ] Producer chỉ truyền field/record cần thiết; cân nhắc tham chiếu thay payload thô.
- [ ] Nguồn label tin cậy và có phiên bản, không tin giá trị client tự khai.
- [ ] Consumer kiểm tra service identity, purpose, tenant và record scope.
- [ ] Nhãn và lineage được giữ/đánh giá lại khi transform, split, merge, aggregate, retry và replay.
- [ ] Metadata/header không chứa thông tin nhạy cảm hoặc secret không cần thiết.
- [ ] Log, trace và alert không lưu payload thô không cần cho vận hành.
- [ ] Topic, cache, queue, DLQ, index, consumer store, backup và đối tác có retention riêng.
- [ ] Có quy trình xóa hoặc khử nhận dạng, xử lý bản sao và ngăn replay dữ liệu đã xóa.
- [ ] Staging/test dùng dữ liệu giả, không chứa credential production thật.
- [ ] Thay đổi nhãn, mục đích, consumer, schema hoặc retention kích hoạt rà soát.
- [ ] Đã kiểm thử trường hợp thiếu/giả nhãn, khác quyền, thêm trường và DLQ redrive.
- [ ] Có bằng chứng phê duyệt, cấu hình policy, test, người phụ trách và thời điểm xác minh.

**Ghi nhớ:** label trên message chỉ thực sự bảo vệ dữ liệu khi nó **đi cùng nội dung, được gắn từ nguồn đáng tin, được kiểm tra ở mỗi ranh giới xử lý và liên kết với mục đích, quyền, retention**. Việc gắn chuỗi CONFIDENTIAL vào header chưa đủ: hệ thống phải giảm trường không cần thiết, giới hạn consumer, bảo vệ message và metadata trong queue/log/backup, đồng thời quản lý bản sao và yêu cầu xóa khi message đã được xử lý hoặc phát lại.
