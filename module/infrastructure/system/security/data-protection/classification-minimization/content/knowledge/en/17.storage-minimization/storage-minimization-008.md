# Giảm message payload

## 1. Giảm message payload là gì?

**Giảm message payload (message payload minimization)** là thiết kế để mỗi thông điệp chỉ mang **những dữ liệu thật sự cần cho một mục đích và nhóm người nhận xác định**, ở độ chi tiết và thời gian tồn tại phù hợp. Message có thể là business event, command bất đồng bộ, bản tin trong queue, stream, webhook, thông báo giữa microservice hoặc bản ghi thay đổi từ database. Payload là phần nội dung thông điệp; nhưng **key, header, routing metadata, log và các bản sao do hệ thống truyền tin tạo ra cũng có thể chứa hoặc làm lộ dữ liệu**.

Ví dụ, khi một đơn hàng được giao cho đơn vị vận chuyển, hệ thống không nên mặc định phát toàn bộ hồ sơ khách hàng — tên, địa chỉ, lịch sử mua, thông tin thanh toán, ghi chú, file đính kèm và các trường marketing — tới mọi consumer. Một event chỉ cần **mã giao hàng, trạng thái, thời điểm và tham chiếu được kiểm soát**, hoặc một DTO tối thiểu cho đúng đối tác, có thể đáp ứng nghiệp vụ mà giảm đáng kể lượng dữ liệu tồn tại trên broker, DLQ, log và backup.

Bài **“Giảm message payload”** thuộc chương **Minimization lưu trữ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử xuyên suốt vòng đời. Bài này tập trung vào câu hỏi **“Phần nào của dữ liệu cần được đưa lên message và phần nào không nên có mặt trong hệ thống truyền tin ngay từ đầu?”**

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tối thiểu hóa thông tin**, **giảm kích thước byte**, **nén**, **mã hóa** và **masking**.
2. Xác định trường cần thiết từ mục đích của event/command, trách nhiệm consumer và data inventory.
3. So sánh **thin event**, **tham chiếu tra cứu có quyền**, **snapshot tối thiểu** và event mang đầy đủ trạng thái.
4. Xây dựng message contract có schema, nhãn dữ liệu, policy reference, version, owner và retention phù hợp.
5. Giảm bản sao nhạy cảm ở broker, stream, queue/DLQ, retry, replay, cache, log, BI, AI, test và backup.
6. Thiết kế kiểm soát xóa, đổi mục đích, thay schema và quyền người nhận xuyên suốt luồng bất đồng bộ.
7. Kiểm chứng hiệu quả bằng contract test, negative test, đo phạm vi trường, kích thước, độ trễ và tính đúng nghiệp vụ.

## 2. Payload nhỏ hơn không đồng nghĩa dữ liệu đã được tối thiểu hóa

Hai thông điệp có cùng 500 byte nhưng mức rủi ro có thể rất khác. Một message chỉ chứa **mã đơn và trạng thái** khác với message chứa **token truy cập hoặc thông tin liên hệ cá nhân**. Ngược lại, một file nén còn 100 byte vẫn có thể chứa toàn bộ nội dung nhạy cảm có thể giải nén.

| Kỹ thuật | Thay đổi điều gì? | Có loại dữ liệu không cần thiết không? | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Field minimization** | Loại trường không phục vụ mục đích | **Có** | Nên ưu tiên trước khi chuyển dữ liệu |
| **Record minimization** | Giới hạn người, tenant, đơn, khoảng thời gian hoặc sự kiện | **Có** | Cần kiểm tra phạm vi tại nguồn |
| **Purpose-specific DTO** | Tạo cấu trúc cho một tác vụ/consumer đã duyệt | **Có thể có** | Tránh dùng chung DTO quá rộng |
| **Opaque reference** | Gửi ID/handle để tra cứu đúng quyền thay cho giá trị thô | **Có thể giảm bản sao** | ID vẫn có thể liên kết cá nhân; phát sinh phụ thuộc tra cứu |
| **Aggregation** | Chuyển bản ghi chi tiết thành chỉ số thích hợp | **Có thể có** | Xét nhóm nhỏ, khả năng suy luận hoặc tái nhận dạng |
| **Redaction** | Loại phần nhạy cảm khỏi bản phát hành khi thực hiện đúng | **Có** cho bản dẫn xuất | Kiểm tra nội dung còn lại và metadata |
| **Masking** | Che giá trị khi hiển thị hoặc xuất | **Tùy triển khai** | Nếu chỉ che ở UI, payload gốc vẫn tồn tại |
| **Compression** | Mã hóa biểu diễn để giảm byte | **Không** | Nội dung giải nén vẫn đầy đủ; hiệu quả tùy dữ liệu |
| **Serialization nhị phân** | Biểu diễn trường ngắn và có schema hơn | **Không tự động** | Dữ liệu nhạy cảm vẫn còn nếu schema giữ nguyên |
| **Encryption** | Giảm khả năng đọc nếu không có khóa | **Không** | Bên có quyền giải mã vẫn nhận đủ dữ liệu |
| **Tokenization/pseudonymization** | Thay định danh bằng mã liên kết | **Có thể giảm phơi lộ** | Không mặc nhiên ẩn danh; bảo vệ nguồn ánh xạ |

**Nguyên tắc ưu tiên:** giảm **nội dung cần truyền** trước, giảm **phạm vi đối tượng và người nhận** tiếp theo; sau đó mới tối ưu serialization, compression và phương án vận chuyển. Compression và encryption vẫn rất quan trọng, nhưng không thay thế quyết định **không thu, không gửi và không giữ thông tin không cần thiết**.

### 2.1. Vì sao phải xét cả header và key?

Một event có payload tối thiểu nhưng topic key là email, correlation ID chứa số điện thoại, hoặc header chứa địa chỉ/secret vẫn có thể làm lộ dữ liệu. Với một số broker, key còn ảnh hưởng partition, indexing, log hoặc chính sách lưu. Vì vậy, minimization phải kiểm tra **body, key, headers, topic name, routing key, trace baggage, error detail và dữ liệu phát sinh khi serialize/deserialize**.

Ví dụ, thay `customer@example.com` bằng một mã tham chiếu không mang nội dung có thể giảm lộ trực tiếp, nhưng mã đó **vẫn có thể là dữ liệu cá nhân** nếu người nhận hoặc hệ thống liên kết được với hồ sơ thật. Không gọi nó là “anonymous” nếu chưa đánh giá khả năng tái nhận dạng.

## 3. Tác động của payload thừa lên lưu trữ và bảo mật

Message thường được sao chép nhiều hơn một lần. Nó có thể được lưu trên broker, replicated giữa các node, chuyển vào retry queue, DLQ, log ứng dụng, dữ liệu test, kho phân tích, file xuất hoặc backup. Fan-out đến nhiều consumer có thể làm tăng số bản sao nhạy cảm vượt xa dự kiến lúc thiết kế producer.

| Chiều tác động | Khi payload quá rộng | Khi giảm đúng phạm vi |
| --- | --- | --- |
| **Confidentiality** | Nhiều consumer và công cụ debug có dữ liệu cá nhân/secret không cần | Giới hạn điểm phơi lộ và số người cần quyền |
| **Integrity** | Consumer có thể ghi lại hoặc quyết định dựa trên trường không thuộc nghiệp vụ | Hợp đồng rõ trường nào là nguồn đáng tin |
| **Availability** | Message lớn làm tăng chi phí truyền, xử lý, lưu và backlog | Giảm tải, nhưng phải kiểm tra phụ thuộc tra cứu nếu dùng reference |
| **Retention/deletion** | Nhiều bản sao, khó định danh và xóa hết | Ít nội dung thô hơn, đường xóa rõ hơn |
| **Incident response** | Phải điều tra nhiều hệ thống có thể chứa payload | Dễ khoanh vùng consumer và nguồn dữ liệu |
| **Performance/cost** | Network, storage, replication, deserialize và replay tốn tài nguyên | Giảm byte và khối lượng xử lý có thể quan sát được |
| **Audit/compliance** | Khó chứng minh dữ liệu nào được chia sẻ cho ai và vì sao | Event contract và purpose rõ, ít trường ngoài phạm vi |

**Ví dụ định lượng mang tính minh họa:** giả sử một hệ thống tạo một triệu event/ngày; một thiết kế cũ có payload 30 KB/event và thiết kế mới có 1 KB/event. Chênh lệch dữ liệu logic là khoảng **29 GB/ngày** nếu tính KB, GB theo hệ thập phân, chưa xét broker header, nén, replication, thời gian giữ và bản sao ở consumer. Đây **không phải ước lượng dung lượng ổ đĩa production**, nhưng cho thấy vì sao quyết định “mỗi event gửi cả object” có thể khuếch đại chi phí lưu.

### 3.1. Không hy sinh tính đúng nghiệp vụ chỉ để giảm byte

Một event dùng để đối soát có thể cần số tiền, mã giao dịch, phiên bản và thời điểm **ở đúng thời điểm phát sinh**. Nếu chỉ gửi ID rồi truy vấn “trạng thái hiện tại”, dữ liệu có thể đã thay đổi, khiến replay hoặc audit không tái tạo đúng quyết định quá khứ. Do đó **snapshot tối thiểu có căn cứ** đôi khi phù hợp hơn thin event; mục tiêu không phải xóa tất cả trường mà là **giữ đúng sự thật nghiệp vụ cần bất biến**.

## 4. Xác định message đang phục vụ mục đích gì

Trước khi tối ưu payload, hãy phân loại **kiểu thông điệp và đầu ra cần đạt**:

| Loại message | Đặc điểm | Cần dữ liệu gì? |
| --- | --- | --- |
| **Event thông báo sự kiện** | Một sự việc đã xảy ra, consumer có thể tự xử lý | Định danh sự kiện/tài nguyên, loại sự kiện, mốc thời gian, phiên bản và thuộc tính thiết yếu |
| **Command** | Yêu cầu một consumer thực hiện công việc cụ thể | Tác vụ, tài nguyên, tham số tối thiểu, idempotency key và quyền xử lý |
| **State update** | Phản ánh trạng thái cần đồng bộ | Các trường trạng thái thực sự cần, version/ordering và nguồn đúng |
| **CDC/change stream** | Chuyển thay đổi database gần nguồn | Phải kiểm tra schema nguồn, các cột nhạy cảm và consumer; không mặc định phát toàn row |
| **Webhook đối tác** | Chia sẻ sự kiện qua ranh giới tổ chức | Trường tối thiểu theo mục đích được duyệt, tính xác thực và kênh bảo vệ |
| **Audit event** | Ghi nhận ai làm gì để điều tra hoặc chứng minh | Mã sự kiện, subject/resource reference, thời gian, kết quả; không log nguyên nội dung |
| **Analytics event** | Tính chỉ số hành vi hoặc vận hành | Thuộc tính tổng hợp/đã giảm độ chi tiết phục vụ chỉ số xác định |
| **Notification event** | Kích hoạt gửi email/SMS/thông báo | Tham chiếu template, đối tượng nhận, trạng thái và dữ liệu render tối thiểu |

### 4.1. Event là sự thật, không phải “bản sao entity”

Một event `OrderPaid` nên diễn tả **việc thanh toán đơn đã được xác nhận**, không nhất thiết mang toàn bộ đối tượng `Customer`, `Order`, `PaymentCard`, `Shipment` và `MarketingProfile`. Nếu consumer chỉ cần biết đơn đủ điều kiện đóng gói, mã đơn và trạng thái có thể đủ. Nếu consumer phụ trách sổ cái, nó có thể cần số tiền, loại tiền, transaction reference và thời điểm bất biến.

**Cùng một nguồn dữ liệu có thể tạo hai contract khác nhau** cho hai mục đích, thay vì cố tạo một event “đa năng” chứa tất cả trường để mọi nhóm tự chọn.

### 4.2. Phân biệt dữ liệu hiện tại và bằng chứng tại thời điểm sự kiện

| Nhu cầu | Thiết kế phù hợp để cân nhắc |
| --- | --- |
| Consumer chỉ cần biết đơn đã đổi trạng thái | Thin event với mã đơn, loại sự kiện, version |
| Consumer cần thông tin liên hệ **hiện hành** của đơn được phân công | Opaque reference và API tra cứu theo quyền, nếu đáp ứng availability |
| Consumer cần chứng minh khoản thanh toán tại thời điểm chốt | Snapshot tối thiểu của các trường bất biến cần đối soát |
| Consumer offline nhiều giờ, không luôn gọi được nguồn | Snapshot nghiệp vụ tối thiểu với hạn dùng và chính sách sao chép |
| Consumer cần thống kê theo tháng | Aggregate hoặc event thống kê riêng, tránh chuyển raw PII nếu không cần |

Không chọn thin event chỉ vì payload nhỏ. Phải đánh giá **độ trễ, coupling, khả năng khôi phục, phiên bản, quyền tra cứu và điều kiện lưu giữ**.

## 5. Data inventory và data map của một luồng message

Để giảm payload đúng chỗ, bắt đầu từ các tài sản hiện có và đường đi thực tế:

~~~mermaid
flowchart TD
    SRC[(Order DB: nguồn dữ liệu và nhãn)] --> PROD[Producer: chọn trường theo purpose]
    CATALOG[Inventory, owner, field labels và policy] --> PROD
    PROD --> CONTRACT[Message contract + schema version]
    CONTRACT --> BROKER[(Broker / stream / queue)]
    BROKER --> FUL[Consumer giao nhận được duyệt]
    BROKER --> PAY[Consumer đối soát được duyệt]
    BROKER --> DLQ[(Retry/DLQ có TTL)]
    FUL --> PARTNER[Đối tác giao đúng đơn được giao]
    PAY --> LEDGER[(Kho đối soát nghiệp vụ)]
    BROKER --> OBS[(Audit metadata tối thiểu)]
    PROD --> BACKUP[(Bản sao cần cho phục hồi)]
    DLQ --> CLEAN[Lifecycle và xử lý xóa]
    BROKER --> CLEAN
    LEDGER --> CLEAN
~~~

**Sơ đồ là mô hình mục tiêu minh họa.** Trên hệ thống thật cần kiểm tra connector, stream processor, observability agent, CDC gateway, export job, BI, SaaS và bản sao backup thực tế. Một pipeline có thể **không có** một số thành phần vẽ ở đây hoặc có các bản lưu khác chưa được kiểm kê.

### 5.1. Bảng inventory tối thiểu

| Trường | Tại sao cần |
| --- | --- |
| `message_type`, `schema_version` | Định nghĩa loại event và cấu trúc có thể kiểm tra |
| `producer`, `data_owner`, `technical_owner` | Xác định trách nhiệm tạo/đổi trường |
| `source_assets`, `field_lineage` | Truy ngược nhãn và nguồn giá trị |
| `purpose_id`, `business_outcome` | Chứng minh sự cần thiết của từng trường |
| `approved_consumers`, `recipient_scope` | Giới hạn hệ thống và bản ghi được nhận |
| `classification`, `category_tags` | Chọn mức bảo vệ và kiểm soát đặc thù |
| `transport_channels`, `storage_locations` | Xác định nơi có thể lưu hoặc sao chép |
| `retention_rule_ref`, `deletion_workflow_ref` | Kiểm soát thời gian tồn tại và xóa |
| `replay_policy`, `idempotency_strategy` | Giữ tính đúng khi retry, phát lại, khôi phục |
| `approval_refs`, `evidence_refs` | Kiểm tra quyết định theo phiên bản |

**Không để inventory trở thành kho dữ liệu nhạy cảm thứ hai.** Nó nên chứa field name, label, purpose, reference và kết quả kiểm chứng; không copy raw payload, token hoặc dữ liệu cá nhân của người dùng vào mô tả policy.

## 6. Field-purpose matrix: quyết định bỏ trường nào

Giả sử `OrderService` phát một sự kiện để yêu cầu giao hàng. Bảng sau tách dữ liệu cần cho **phân công giao**, **liên hệ khi giao** và **đối soát**:

| Trường từ nguồn | Phân công giao hàng | Liên hệ người nhận | Đối soát thanh toán | Quyết định đưa lên message |
| --- | --- | --- | --- | --- |
| Mã đơn/mã giao | Cần | Có thể cần | Cần mã tham chiếu | Giữ mã opaque thích hợp |
| Trạng thái giao hàng | Cần | Có thể cần | Thường không cần | Giữ trên event giao nhận |
| Thời điểm phát sinh + version | Cần cho xử lý/replay | Có thể cần | Cần cho timeline | Giữ theo contract |
| Tên người nhận | Không phải lúc nào cần | Có thể cần | Không | Chỉ gửi nơi thật sự cần hoặc tra cứu theo quyền |
| Địa chỉ chi tiết | Không cần cho mọi consumer | Cần khi thực hiện giao tận nơi | Không | DTO riêng hoặc lookup giới hạn |
| Số liên hệ | Không cần cho routing nội bộ | Có thể cần | Không | Không phát lên topic chung; xét tham chiếu |
| Tổng tiền | Thường không | Không | Có thể cần | Chỉ gửi qua luồng đối soát phù hợp |
| Chi tiết thẻ/credential | Không | Không | Không gửi trên event thông thường | Loại khỏi message |
| Toàn bộ lịch sử mua | Không | Không | Không | Loại |
| Ghi chú tự do | Chỉ trường hợp phục vụ giao nhận | Có thể chứa PII/secret ngoài dự kiến | Không | Đánh giá riêng, giới hạn nội dung và recipient |
| Mã chiến dịch marketing | Không | Không | Không | Loại khỏi luồng giao nhận |

**Không phải cột nào được đánh dấu “Có thể cần” cũng tự động được phép gửi.** Cần kiểm tra tính cần thiết của từng bước, loại dịch vụ giao, mục đích đã được duyệt và điều kiện xử lý của dữ liệu cá nhân. Nếu một sự kiện được phát cho nhiều consumer, quyết định nên theo **mức dữ liệu ít nhất có thể chia sẻ an toàn cho nhóm nhận đó**; phần dữ liệu khác chuyển qua kênh riêng.

### 6.1. Câu hỏi necessity cho mỗi trường

1. **Consumer dùng trường này để đưa ra quyết định hoặc thực hiện hành động nào?**
2. **Có thể thay bằng kết quả, mã trạng thái hoặc tham chiếu** mà vẫn bảo đảm nghiệp vụ?
3. Consumer cần **giá trị hiện tại** hay **giá trị tại thời điểm phát sinh**?
4. Nếu thiếu trường, có thể tra cứu đúng quyền, xử lý lại hoặc fallback không?
5. Trường có **nhãn, category hoặc nghĩa vụ đặc thù** nào không?
6. **Những consumer nào thật sự nhận** event/topic đó, kể cả replay và người xem DLQ?
7. Dữ liệu sẽ **tồn tại bao lâu** ở từng điểm và có thể xử lý xóa được không?
8. Có trường hợp lỗi hoặc schema mới làm xuất hiện **nested field thừa** không?

Mỗi câu trả lời nên được ghi trong contract hoặc policy review để quyết định “giảm trường” có cơ sở, không phụ thuộc trí nhớ của người viết code.

## 7. Các chiến lược giảm payload

### 7.1. Dùng DTO riêng theo mục đích

Thay vì serialize toàn bộ ORM entity, producer tạo DTO chỉ gồm các thuộc tính đã duyệt cho một event. Có thể tách `ShipmentAssigned`, `PaymentReconciled` và `OrderStatusChanged` theo nhu cầu thay vì ép một `OrderUpdated` chứa mọi trường.

**Ưu điểm:** schema rõ, dễ kiểm thử, hạn chế rò rỉ trường mới; consumer ít phụ thuộc cấu trúc domain nội bộ. **Đánh đổi:** thêm contract, versioning và mapping; phải bảo đảm các event không mâu thuẫn về nguồn sự thật.

### 7.2. Gửi tham chiếu thay dữ liệu thô

Message chứa `shipment_ref` hoặc `contact_ref`, consumer được phép gọi API có kiểm tra **service identity, tenant, assignment, purpose và thời hạn**. Cách này giúp broker và DLQ không giữ số điện thoại/địa chỉ thô.

**Nhưng:** tham chiếu vẫn có thể liên kết tới cá nhân, API tra cứu có thể lỗi hoặc chậm, consumer offline không truy cập được, và replay một event cũ có thể nhận trạng thái khác thời điểm phát sinh. Cần định nghĩa **TTL, version, tính nhất quán, fallback và hạn quyền truy cập**. Không đưa token có quyền đọc không giới hạn vào payload thay cho giá trị thô.

### 7.3. Snapshot tối thiểu cho bằng chứng bất biến

Với dữ liệu cần để tái tạo quyết định tại thời điểm giao dịch, có thể gửi những trường bất biến thực sự cần: transaction reference, amount, currency, occurred_at, source_version. **Không kéo theo thông tin liên hệ hoặc hồ sơ khách hàng chỉ để consumer tự tiện đối chiếu.**

Hãy xác định bản snapshot đó có **thời hạn giữ và người nhận** khác với message vận hành ngắn hạn hay không. Tính bất biến không đồng nghĩa giữ mọi bản sao vô hạn.

### 7.4. Tổng hợp hoặc giảm độ chi tiết tại nguồn

Thay vì phát một triệu event chứa danh tính tới BI, cân nhắc tính chỉ số tổng hợp theo kỳ, mức độ phù hợp. Kiểm tra **nhóm nhỏ, khả năng kết hợp bảng và khả năng suy luận/tái nhận dạng** trước khi hạ nhãn dữ liệu dẫn xuất.

### 7.5. Tách nội dung lớn khỏi luồng event

Không nhúng PDF, ảnh, transcript, payload base64 hoặc toàn bộ conversation vào event chỉ để báo “đã có file”. Có thể lưu tệp trong kho riêng có quyền, gửi `attachment_ref`, loại MIME và trạng thái xử lý tối thiểu. Khi consumer cần tải, thực thi quyền ở endpoint tải, giới hạn hiệu lực của link, kiểm tra kích thước/file và áp retention riêng.

### 7.6. Dùng event metadata an toàn và giới hạn

Giữ các thuộc tính cần cho xử lý như **message_id, event_type, schema_version, occurred_at, correlation_ref, classification/policy_ref**. Không đưa email, chẩn đoán, tên khách hàng, access token hoặc đoạn văn bản nguyên gốc vào key/header để routing hoặc debug.

### 7.7. Compression và serialization là lớp bổ sung

Avro, Protobuf, CBOR hoặc cấu trúc nhị phân có thể giúp tiết kiệm byte và kiểm soát schema, trong khi nén theo batch hoặc trên đường truyền có thể cải thiện chi phí. Nhưng **trường không cần vẫn là trường không cần**. Đánh giá hiệu quả bằng số liệu thật, xét CPU, tương thích schema, độ trễ và hỗ trợ công cụ; không thay quy trình classification bằng một lựa chọn codec.

## 8. Ví dụ trước và sau khi giảm payload

Giả sử event ban đầu chứa toàn bộ đơn và hồ sơ khách hàng:

~~~json
{
  "event_type": "ShipmentAssigned",
  "order_id": "ORD-204",
  "customer": {
    "name": "Khach hang vi du",
    "phone": "0900000000",
    "email": "demo@example.invalid",
    "address": "Dia chi gia dinh",
    "purchase_history": ["ORD-101", "ORD-122"],
    "marketing_profile": {"segment": "frequent"}
  },
  "payment": {
    "amount": 125000,
    "currency": "VND",
    "payment_method_details": "not-needed"
  },
  "shipment": {
    "shipment_ref": "SHP-204",
    "status": "ASSIGNED"
  },
  "attachment_base64": "placeholder-for-large-file"
}
~~~

Đây là dữ liệu **giả định** nhằm minh họa lỗi thiết kế, không phải mẫu được phép dùng ở production. Dù nội dung được mã hóa lúc truyền, broker và các consumer có thể nhận bản đầy đủ và lưu thành nhiều bản sao.

### 8.1. Thin event cho consumer điều phối

~~~json
{
  "message_id": "evt-204-01",
  "event_type": "ShipmentAssigned",
  "schema_version": 2,
  "occurred_at": "2026-11-30T08:00:00Z",
  "classification": {
    "label": "CONFIDENTIAL",
    "policy_ref": "shipment-events-v2",
    "purpose_id": "coordinate_assigned_shipment"
  },
  "payload": {
    "shipment_ref": "SHP-204",
    "order_ref": "ORD-204",
    "shipment_status": "ASSIGNED",
    "source_version": 17
  }
}
~~~

Consumer điều phối nhận mã và trạng thái để bắt đầu công việc. Nó **không cần** lịch sử mua, email marketing, payment details hoặc tệp đính kèm. Một `source_version` giúp xử lý dữ liệu đến lệch thứ tự; vẫn cần quy tắc ordering/idempotency tại consumer.

### 8.2. Truy cập liên hệ qua kênh riêng

Khi nhân viên giao nhận được phân công cần liên hệ người nhận, một API có quyền có thể trả DTO:

~~~json
{
  "shipment_ref": "SHP-204",
  "recipient_name": "Nguoi nhan vi du",
  "delivery_address": "Dia chi giao gia dinh",
  "contact_method": "approved-contact-channel",
  "expires_with_assignment": true
}
~~~

Trên hệ thống thật, API phải **kiểm tra quyền và mục đích tại thời điểm truy vấn**, chỉ trả trường cần cho tác vụ, giới hạn thời gian và log metadata tối thiểu. Trường `expires_with_assignment` trong ví dụ **không tự thực thi thu hồi quyền**; backend phải thực sự làm điều đó.

### 8.3. Consumer đối soát có contract khác

~~~json
{
  "message_id": "evt-payment-204",
  "event_type": "PaymentSettled",
  "schema_version": 1,
  "occurred_at": "2026-11-30T08:01:00Z",
  "classification": {
    "label": "CONFIDENTIAL",
    "policy_ref": "payment-settlement-v1",
    "purpose_id": "reconcile_payments"
  },
  "payload": {
    "order_ref": "ORD-204",
    "settlement_ref": "SETTLE-204",
    "amount_minor_units": 125000,
    "currency": "VND",
    "transaction_version": 3
  }
}
~~~

Không đưa tên, địa chỉ và lịch sử mua vào event đối soát khi không cần. Trong một số hệ thống, đơn vị tiền và cách biểu diễn số nguyên khác nhau; **contract phải quy định rõ** để tránh sai lệch nghiệp vụ. Mã giả định không đại diện cho chuẩn thanh toán cụ thể.

## 9. Thin event hay fat event: các đánh đổi cần xét

| Tiêu chí | Thin event / reference | Snapshot tối thiểu | Event mang entity đầy đủ |
| --- | --- | --- | --- |
| **Dữ liệu thô trên broker** | Thường ít nhất | Chỉ thuộc tính cần theo mục đích | Dễ vượt phạm vi |
| **Coupling thời gian chạy** | Có thể phụ thuộc API nguồn | Consumer có thể tự xử lý | Consumer tự xử lý nhưng phụ thuộc schema lớn |
| **Offline/replay** | Có thể thiếu dữ liệu khi nguồn thay đổi/xóa | Có thể giữ sự thật tại thời điểm phát sinh | Nhiều dữ liệu lịch sử không cần |
| **Bảo vệ dữ liệu cá nhân** | Giảm bản sao nếu API nguồn có quyền | Cần phân quyền và retention chặt | Diện tích phơi lộ lớn |
| **Tính nhất quán** | Cần version và chiến lược đọc đúng | Dựa vào snapshot có phiên bản | Nhiều trường có thể bị stale |
| **Khả năng mở rộng consumer** | Consumer mới phải được cấp quyền tra cứu | Contract rõ theo mục đích | Consumer mới dễ lạm dụng trường |
| **Chi phí lưu/truyền** | Thấp ở broker, tăng yêu cầu tới nguồn | Cân bằng | Có thể cao |

**Không có lựa chọn tối ưu tuyệt đối.** Nếu một hệ thống phải xử lý đơn offline, reference thuần có thể tạo lỗi availability. Nếu event cần tái dựng lịch sử giao dịch, chỉ giữ trạng thái hiện tại cũng không đủ. Data minimization không phủ nhận yêu cầu đúng và bền vững của nghiệp vụ; nó yêu cầu **chứng minh từng trường cần thiết**.

### 9.1. Đừng biến việc giảm payload thành tăng thu thập ở nơi khác

Chuyển raw contact khỏi broker nhưng cho mọi consumer gọi `GET /customers/{id}` trả hồ sơ đầy đủ **không phải minimization đúng nghĩa**. API tra cứu cần field scope, record scope, purpose, rate limit, audit và TTL; endpoint không được trở thành đường xuất dữ liệu lớn hơn trước.

## 10. Message contract, nhãn và schema evolution

Một event cần vừa **ít dữ liệu** vừa **rõ ngữ nghĩa**. Contract nên ghi:

| Thành phần contract | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Event type và version | `ShipmentAssigned` v2 | Phân biệt thay đổi và kiểm thử tương thích |
| Business outcome | Điều phối giao của đơn được phân công | Tránh thêm trường không liên quan |
| Field list/semantics | shipment_ref, status, occurred_at, version | Producer biết không được serialize cả entity |
| Required/optional | Mã giao cần, ghi chú không bắt buộc | Tránh tự thu trường không cần |
| Field/category labels | personal_contact, internal_order_ref | Điều chỉnh kiểm soát và chia sẻ |
| Producer identity | trusted-order-service | Xác minh nguồn sự kiện, không chỉ string header |
| Consumer scope | approved-fulfillment-consumers | Giới hạn fan-out và cấp quyền |
| Purpose and recipient | coordinate_assigned_shipment | Chặn tái sử dụng cho marketing |
| Retention and deletion | delivery-event-retention-v2 | Quản lý broker, DLQ và bản sao |
| Replay/idempotency | event ID, source version, consumer dedupe | Xử lý retry, sự kiện cũ, thứ tự |
| Data owner và approver | owner role, approval ref | Có người chịu trách nhiệm phê duyệt thay đổi |

### 10.1. Ví dụ policy YAML cho event tối thiểu

~~~yaml
message_contract_id: shipment-assigned-v2
event_type: ShipmentAssigned
schema_version: 2
data_owner: order-operations-owner
technical_owner: order-messaging-team
business_outcome: coordinate_assigned_shipment
approved_purpose: fulfill_assigned_shipment
source_assets:
  - order.shipment_state
classification:
  message_label: CONFIDENTIAL
  policy_ref: shipment-message-policy
  field_categories:
    shipment_ref: business_reference
    order_ref: business_reference
    shipment_status: operational_state
allowed_payload_fields:
  - shipment_ref
  - order_ref
  - shipment_status
  - source_version
required_envelope_fields:
  - message_id
  - event_type
  - schema_version
  - occurred_at
prohibited_payload_fields:
  - customer_phone
  - delivery_address
  - payment_card_data
  - purchase_history
  - customer_free_text
  - authentication_token
approved_producers:
  - trusted-order-service
approved_consumers:
  - authorized-fulfillment-consumer
recipient_scope: assigned_active_shipments_only
runtime_controls:
  - server_side_schema_allowlist
  - authenticated_producer_and_consumer
  - topic_and_record_scope_authorization
  - no_sensitive_payload_in_logs
  - dlq_access_and_retention_control
  - replay_policy_validation
retention_rule_ref: approved-shipment-event-retention
deletion_workflow_ref: shipment-event-lifecycle
approval_ref: reviewed-message-contract-v2
review_triggers:
  - new_field
  - new_consumer
  - purpose_change
  - classification_change
  - broker_or_retention_change
  - replay_policy_change
~~~

Các tham chiếu **approved-** hoặc **reviewed-** chỉ là tên giả định trong tài liệu học. Trong hệ thống thật cần **bản ghi có hiệu lực**; việc ghi một chuỗi không chứng minh đã được phê duyệt hoặc tuân thủ.

### 10.2. Trường mới không tự được publish

Nếu một domain entity có thêm `birth_date`, không được tự đưa nó vào event chỉ vì sử dụng serializer phản chiếu mọi thuộc tính. Nên dùng **allowlist field tại producer**, schema registry hoặc contract validation, đồng thời kiểm tra nested objects, extension fields và đường fallback.

Versioning phải xem **consumer đang chạy thực tế**, không chỉ schema mới có cấu trúc hợp lệ. Thay đổi breaking có thể cần dual publishing trong khoảng chuyển đổi, adapter hoặc migration; bản event cũ cần có retention và xử lý xóa riêng. Khi bỏ trường khỏi event mới, **các bản cũ trong stream/DLQ/backup vẫn có thể còn trường đó**.

### 10.3. Nhãn phải theo dữ liệu, không chỉ tên topic

Topic đặt tên `internal-events` không chứng minh mọi message bên trong chỉ ở mức INTERNAL. Nhãn nên được suy từ **tài sản nguồn, trường thực tế, category và policy được duyệt**. Với message trộn nhiều nhóm, mức bảo vệ toàn message không nên yếu hơn phần nhạy cảm nhất khi không có cơ chế tách quyền đáng tin.

Category như secret hoặc dữ liệu cá nhân nhạy cảm có thể kích hoạt **quy tắc riêng** dù nhãn tổng thể chưa được cập nhật. Nhãn không tự cấp quyền truy cập: danh tính, purpose, tenant và record scope vẫn phải được kiểm tra.

## 11. Producer và consumer: thực thi minimization ở cả hai đầu

### 11.1. Producer phải chọn dữ liệu trước khi serialize

Không serialize nguyên object rồi xóa vài khóa bằng blacklisting nếu schema thay đổi thường xuyên. Một field mới không có trong blacklist sẽ bị gửi ngoài ý muốn. Cách tốt hơn là tạo DTO theo **allowlist rõ ràng**, kiểm tra loại và kích thước, bảo vệ các trường header và chặn payload không hợp lệ **trước khi publish**.

### 11.2. Consumer không được tin payload chỉ vì đến từ broker nội bộ

Consumer phải xác minh publisher/route theo cơ chế đáng tin, schema version, category/label, quyền theo scope và sự cần thiết của dữ liệu. Không chấp nhận request chứa một trường `tenant_id` tùy ý rồi coi đó là bằng chứng phạm vi. Consumer cũng không được log toàn payload hoặc lưu các trường thừa vào database “để sau này tiện dùng”.

### 11.3. Pseudocode producer tối thiểu

~~~python
APPROVED_FIELDS = {
    "shipment_ref",
    "order_ref",
    "shipment_status",
    "source_version",
}

def build_shipment_event(order, assignment, policy, trusted_context):
    if not policy.active_for("fulfill_assigned_shipment"):
        raise PermissionError("Message policy not active")
    if not trusted_context.is_authorized_source(order):
        raise PermissionError("Source not authorized")

    # Explicit projection: không serialize toàn domain entity.
    candidate = {
        "shipment_ref": assignment.public_reference,
        "order_ref": order.public_reference,
        "shipment_status": assignment.status,
        "source_version": assignment.version,
    }

    if set(candidate.keys()) != APPROVED_FIELDS:
        raise ValueError("Unexpected message fields")
    if not policy.validate_values(candidate):
        raise ValueError("Invalid field values")

    return {
        "message_id": trusted_context.new_event_id(),
        "event_type": "ShipmentAssigned",
        "schema_version": 2,
        "occurred_at": trusted_context.event_time(),
        "classification": {
            "label": policy.effective_label,
            "policy_ref": policy.id,
            "purpose_id": "fulfill_assigned_shipment",
        },
        "payload": candidate,
    }

def publish_shipment_event(event, broker, trusted_context):
    trusted_context.validate_whole_envelope(event)
    trusted_context.assert_no_sensitive_header_values(event)
    # Audit chỉ ghi mã sự kiện, loại, quyết định và policy, không raw payload.
    trusted_context.audit_metadata_only("publish_attempt", event["message_id"])
    broker.publish_to_approved_topic(event)
~~~

Đây là **mã giả** để minh họa pattern, không phải thư viện hoặc implementation an toàn hoàn chỉnh. Trong production cần xử lý lỗi một phần, giao dịch, idempotency, quyền broker, giới hạn kích thước, timeouts, serialization, schema migration, kiểm tra race condition và bảo đảm audit không tự chứa dữ liệu cá nhân thừa.

### 11.4. Consumer và schema policy

~~~python
def consume_shipment_event(event, actor, policy_registry, trusted_services):
    policy = policy_registry.find(event["classification"]["policy_ref"])
    if policy is None or not policy.active:
        return "DENY_POLICY"
    if not trusted_services.producer_authenticated_for(event):
        return "DENY_SOURCE"
    if actor.service_id not in policy.approved_consumers:
        return "DENY_CONSUMER"
    if event["event_type"] != "ShipmentAssigned":
        return "DENY_EVENT"
    if event["schema_version"] not in policy.accepted_schema_versions:
        return "REVIEW_SCHEMA"

    payload = event["payload"]
    if not policy.payload_fields_allowed(payload):
        return "DENY_EXTRA_FIELDS"
    if not trusted_services.record_and_purpose_allowed(actor, payload, policy):
        return "DENY_SCOPE"
    if trusted_services.was_already_processed(actor, event["message_id"]):
        return "ALREADY_PROCESSED"

    trusted_services.apply_idempotent_shipment_update(actor, payload)
    return "ACCEPTED"
~~~

**Cảnh báo:** identity của producer không thể xác minh chỉ bằng tên được ghi trong body; phải dựa vào broker identity, chữ ký hoặc đường tin cậy phù hợp. Việc kiểm tra record/purpose có thể phải liên hệ hệ thống nguồn, đặc biệt khi một đơn được chuyển từ đối tác A sang B. Khi policy không tìm thấy, không tự rơi về allow.

## 12. Outbox, retry và replay: làm thế nào vừa nhỏ vừa đúng?

### 12.1. Transactional outbox không có nghĩa lưu cả entity

Khi cập nhật database và phát event, hệ thống có thể dùng **transactional outbox** để giảm rủi ro ghi DB thành công nhưng không gửi message. Tuy nhiên bản ghi outbox cũng là **một nơi lưu payload**, cần schema tối thiểu, nhãn, quyền và retention. Không dùng outbox như lý do để lưu raw JSON nguyên entity vô hạn.

### 12.2. Retry cần idempotency và giới hạn tuổi

Message có thể được gửi lại vì timeout hoặc consumer lỗi; **at-least-once delivery** là đặc tính phổ biến của nhiều thiết kế. Consumer phải ngăn tác vụ bị thực hiện hai lần, ví dụ dùng event ID, nghiệp vụ idempotency key hoặc phiên bản. Nếu message có thời hạn nghiệp vụ (giao hàng đã hủy, liên hệ đã hết quyền), cần xác định **sự kiện cũ còn được phép xử lý không** trước khi retry.

### 12.3. Replay không phải quyền tái sử dụng vô thời hạn

Replay từ stream hoặc backup có thể đưa message cũ sang consumer mới, mục đích mới hoặc policy đã thay. Kiểm tra version, recipient, quyền, trạng thái xóa và ranh giới nghiệp vụ; không dùng quyền lịch sử để vượt quyền hiện hành. Nếu replay là yêu cầu kiểm toán có thẩm quyền khác, phải định nghĩa **mục đích và điều kiện riêng**.

### 12.4. Compaction, tombstone và retention cần hiểu đúng

Với hệ thống log/stream hỗ trợ **log compaction**, việc giữ bản ghi cuối theo key không đồng nghĩa xóa tức thì mọi phiên bản cũ trong segment hoặc bản sao. Một **tombstone** thường là tín hiệu xóa logic trong một số cơ chế; thời điểm dữ liệu cũ thực sự không còn phụ thuộc cấu hình và hành vi broker, replica, consumer, archive và backup. Không cam kết việc xóa dữ liệu cá nhân chỉ bằng thao tác gửi message có payload null; phải xác minh toàn bộ hệ thống liên quan.

## 13. Broker, DLQ, log và backup: nơi payload dễ bị nhân bản

| Điểm lưu/luồng | Nguy cơ khi message chứa dữ liệu thừa | Kiểm soát |
| --- | --- | --- |
| **Broker/replica** | Dữ liệu lưu lâu hoặc nhân bản qua node/region | Schema tối thiểu, ACL, encryption, retention theo mục đích |
| **Retry queue** | Nhiều lần phát lại raw payload | Giới hạn retry/TTL, quyền, không tăng trường debug |
| **Dead-letter queue** | Payload lỗi chứa PII/secret và tồn tại lâu | Quyền nghiêm, lịch hết hạn, dashboard chỉ metadata, kiểm soát redrive |
| **Producer log** | Serialize object để debug khi publish lỗi | Log event ID, schema, mã lỗi, không raw body |
| **Consumer log/APM** | Trace baggage hoặc exception đính kèm header/body | Lọc tại nguồn, kiểm thử đường thành công và lỗi |
| **Stream processor/ETL** | Tạo state store, checkpoint hoặc join nội dung | Giảm trường, nhãn dẫn xuất, retention và access control |
| **Search/BI/AI** | Fan-out tới chỉ mục, prompt hoặc báo cáo | Purpose riêng, giới hạn dữ liệu/consumer, xóa downstream |
| **CDC connector** | Toàn bộ row hoặc before/after image đi xa hơn mục đích | Cấu hình chọn bảng/cột, schema review và bảo vệ log connector |
| **Backup/DR** | Khôi phục bản cũ chứa trường đã bỏ hoặc dữ liệu đã xóa | Lifecycle, quyền restore, kiểm tra sự kiện xóa/nhãn sau khôi phục |
| **Staging/test** | Replay event production có dữ liệu thật | Synthetic message mặc định, ngoại lệ có giới hạn và phê duyệt |
| **Tệp export/debug** | Dump queue thành file CSV/JSON ngoài kho | Hạn chế export, TTL, kiểm soát người nhận và cleanup |

### 13.1. Đừng chuyển thông tin nhạy cảm sang header để “payload sạch”

Nếu body chỉ có ID nhưng trace header chứa **số điện thoại, email, access token hoặc ghi chú khách hàng**, tổng lượng dữ liệu nhạy cảm được vận chuyển vẫn không giảm. Hệ thống observability có thể thu header mà không thu body, tạo kênh rò rỉ khác. Cần kiểm tra toàn envelope và các tuyến log phụ.

### 13.2. DLQ là kho dữ liệu thực, không chỉ cơ chế lỗi

DLQ cần data owner hoặc trách nhiệm quản trị, phân quyền debug, retention cụ thể, giới hạn số bản, cơ chế redrive và phương pháp xóa. Nếu một message cũ chứa thông tin đã bị thu hồi quyền, không được **cứ phát lại** mà bỏ qua policy hoặc business state hiện hành. Với sự cố liên quan secret, phải xử lý secret lộ theo quy trình bảo mật; chỉ xóa DLQ không đủ nếu token đã bị truy cập.

## 14. Label-based controls khi giảm payload

Giảm trường có thể tạo ra **message dẫn xuất** với nội dung khác bản gốc. Cần giữ nguồn/lineage và phân loại message còn lại:

| Trường hợp | Quyết định phân loại cần xem |
| --- | --- |
| Copy nguyên event CONFIDENTIAL sang broker khác | Không tự hạ nhãn do đổi kênh |
| Chỉ giữ ID opaque từ tài sản CONFIDENTIAL | Đánh giá khả năng liên kết, người nhận và metadata; không tự gọi ẩn danh |
| Tạo aggregate từ dữ liệu cá nhân | Xem nhóm nhỏ và ghép nguồn trước khi giảm mức bảo vệ |
| Redaction các trường PII khỏi bản export | Kiểm tra bản phát hành thực tế, field phụ, metadata và log |
| Ghép hai thin event thành hồ sơ người dùng | Có thể tạo thông tin nhạy cảm mới; đánh giá nhãn của output |
| Model AI tóm tắt chuỗi chat | Output vẫn có thể tiết lộ thông tin nguồn và có retention riêng |

Nhãn **không phải authorization**. Một event INTERNAL vẫn phải được kiểm tra producer/consumer, purpose, tenant và bản ghi. Category tag như **secret** có thể yêu cầu **không bao giờ phát raw token vào broker này** dù nhãn message chưa được cập nhật.

## 15. Retention, deletion và quyền của chủ thể dữ liệu

Message minimization giảm phạm vi dữ liệu nhạy cảm xuất hiện trên broker nhưng **không tự bảo đảm xóa đúng**. Phải biết bản nào tồn tại, giữ vì mục đích gì, và điều gì xảy ra khi hồ sơ nguồn được sửa/xóa hoặc quyền truy cập bị thu hồi.

### 15.1. Retention có nhiều lớp

| Lớp | Mục tiêu retention | Câu hỏi |
| --- | --- | --- |
| **Message chờ xử lý** | Đủ cho retry hợp lệ | Sau bao lâu nhiệm vụ không còn có ý nghĩa? |
| **Broker log/stream** | Đủ cho consumer, replay hoặc nhu cầu đã duyệt | Replay cần dữ liệu lịch sử nào và bao lâu? |
| **DLQ** | Đủ điều tra lỗi và sửa tình trạng bất thường | Ai có quyền đọc và có cách dọn không? |
| **Outbox** | Đủ bảo đảm publish và theo dõi trạng thái | Bản outbox đã gửi còn cần giữ không? |
| **Consumer state** | Theo vòng đời kết quả nghiệp vụ | Trường nào đã được lưu thành bản riêng? |
| **Log/audit** | Đủ phục vụ vận hành/bằng chứng cần thiết | Có thể chỉ giữ ID, decision, timestamp thay payload? |
| **Backup/DR** | Theo mục tiêu phục hồi và lịch giữ đã duyệt | Có kiểm soát restore và dữ liệu đã xóa không? |

**Không suy thời hạn từ nhãn một cách máy móc.** Một event RESTRICTED có thể chỉ cần tồn tại rất ngắn trên queue, trong khi một giao dịch CONFIDENTIAL có thể cần lưu bản ghi nghiệp vụ lâu hơn theo nghĩa vụ hợp lệ. Nhãn quyết định mức bảo vệ trong thời gian tồn tại; retention dựa trên mục đích và các nghĩa vụ áp dụng.

### 15.2. Kịch bản xóa khi đã có event trong stream

1. Xác định **mục đích, điều kiện và phạm vi** yêu cầu xóa/thu hồi hợp lệ; ghi asset/ref theo cách hạn chế dữ liệu.
2. Ngừng các luồng publish mới không còn được phép; kiểm tra consumer và bản ghi trong broker, queue, DLQ, state store, index và đối tác.
3. Xử lý dữ liệu ở nguồn và các bản dẫn xuất phù hợp với chính sách và khả năng hệ thống; tránh sinh bản mới ngoài phạm vi.
4. Với stream append-only, áp retention và biện pháp hạn quyền; nếu có cơ chế xóa/chỉnh lý, phải hiểu **giới hạn và độ trễ** của nó.
5. Kiểm soát replay để message cũ không **tái tạo dữ liệu hoặc quyền đã xóa/thu hồi**; dùng trạng thái xóa, denylist hoặc cơ chế đồng bộ phù hợp và bảo vệ chính metadata xóa.
6. Với backup còn trong thời hạn hợp lệ, giới hạn quyền restore và áp lại các yêu cầu xóa/thu hồi khi phục hồi.
7. Ghi kết quả, ngoại lệ được phép, điểm còn chờ và bằng chứng từng hệ thống. Không tuyên bố “đã xóa mọi nơi” nếu không có cơ sở.

### 15.3. Opaque reference không tự bảo đảm “quên được” mọi dữ liệu

Nếu event chỉ có `customer_ref`, việc xóa mapping ở nguồn có thể làm consumer không còn truy cập hồ sơ; nhưng **ID, lịch sử thời điểm sự kiện, quan hệ và bản sao consumer trước đó** vẫn có thể cho phép suy luận hoặc nhận dạng. Phải đánh giá theo bối cảnh và quản lý lineage/retention của các bản này.

## 16. Khả năng quan sát mà không thu thập payload thô

Một hệ thống message vẫn cần phát hiện lỗi, đo throughput, delay và khả năng phát lại. Có thể quan sát bằng **metadata vận hành tối thiểu** thay vì dump nội dung:

| Cần biết | Dữ liệu nên ghi ở mức tối thiểu | Không cần mặc định |
| --- | --- | --- |
| Event được publish thành công? | Event ID, type, schema version, thời điểm, outcome | Tên/địa chỉ khách, toàn JSON |
| Consumer nào bị lỗi? | Consumer ID, error code, retry count, offset/ref | Payload và token |
| Message có vượt ngưỡng? | Size bucket, field count, schema check result | Nội dung từng trường |
| Mức dữ liệu nào đang đi qua? | Label/category theo policy với quyền xem phù hợp | Trích nguyên PII làm ví dụ |
| Event bị chặn vì sao? | Mã chính sách và lý do phủ định | Giá trị raw vi phạm |
| Retry/replay đã xử lý chưa? | Message ID, idempotency outcome, source version | Toàn bộ hồ sơ nguồn |

**Kể cả mã tham chiếu, category và mốc thời gian có thể nhạy cảm** nếu liên kết được với một cá nhân. Audit cần phân quyền, retention và mục đích rõ; không nên coi mọi metadata là công khai.

### 16.1. Không để lỗi serializer làm rò dữ liệu

Exception và tracing middleware đôi khi tự in object khi serialize thất bại. Cần test cả **validation error, consumer timeout, broker disconnect, DLQ redrive, poison message và parser lỗi**, không chỉ đường thành công. Nếu dùng công cụ quan sát bên thứ ba, kiểm kê nơi dữ liệu event đi tới và cấu hình chặn body/header thô phù hợp.

## 17. Đo lường hiệu quả giảm payload

Đánh giá thành công phải kết hợp **lượng dữ liệu giảm**, **bảo vệ thông tin** và **chất lượng nghiệp vụ**:

| Chỉ số | Cách đo | Cần tránh |
| --- | --- | --- |
| **Payload p50/p95/max** | Kích thước byte theo event type, version, môi trường | Chỉ nhìn trung bình che payload lớn bất thường |
| **Sensitive field exposure** | Số trường thuộc nhóm nhạy cảm xuất hiện trên contract/luồng | Đếm trường không phản ánh toàn bộ tác động nếu một trường chứa JSON tự do |
| **Purpose coverage** | Field có justification được duyệt / field thực sự phát | Hợp đồng được duyệt nhưng serializer vẫn phát trường khác |
| **Consumer fan-out** | Số người nhận thật theo event type và mục đích | Chỉ đếm nhóm dự kiến, bỏ qua subscriber shadow |
| **Storage footprint** | Broker bytes, DLQ, outbox, state store, backup theo kỳ | Không cộng nhầm byte logic với byte vật lý đã nén/replicate |
| **DLQ aging** | Số message lỗi quá hạn được duyệt | Giữ message vô hạn vì tiện debug |
| **Unexpected-field incidents** | Sự kiện schema thêm trường ngoài allowlist | Không log giá trị nhạy cảm để đếm lỗi |
| **Negative test pass rate** | Trường cấm, consumer sai quyền, replay cũ bị chặn đúng | Chỉ test schema mà không test authorization |
| **Consumer correctness** | Giao/đối soát đúng, retry idempotent, không mất giao dịch | Giảm byte nhưng làm nghiệp vụ sai |
| **Dependency latency** | Độ trễ API lookup/fallback khi dùng reference | Chuyển gánh nặng sang nguồn rồi gây outage |
| **Deletion propagation** | Số downstream có bằng chứng xử lý / số nơi phải xử lý | Kết luận xóa toàn bộ khi backup còn hợp lệ |

### 17.1. Đọc đúng số liệu

Giảm p95 payload từ 20 KB xuống 2 KB là một cải thiện kỹ thuật, nhưng nếu vẫn gửi **một access token ở header** thì rủi ro nghiêm trọng vẫn tồn tại. Ngược lại, chuyển thông tin liên hệ khỏi stream sang API riêng có thể tăng request rate và latency; phải đo end-to-end, không chỉ nhìn byte/message.

### 17.2. Budget và guardrail

Có thể đặt **budget kích thước tối đa**, **danh sách trường được phép**, **cảnh báo khi tăng field**, và **yêu cầu review khi thêm consumer hoặc category nhạy cảm**. Size limit chỉ là lớp bổ sung: một token dài 40 ký tự vẫn có thể nguy hiểm hơn một payload 10 KB chỉ chứa dữ liệu công khai. Các ngưỡng p95/max và giới hạn bản ghi phải do nhóm hệ thống xác định từ tải thật và yêu cầu nghiệp vụ.

## 18. Kiểm thử trước khi triển khai

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Producer cố serialize nguyên `OrderEntity` | Schema/allowlist test chặn trường không được duyệt |
| Thêm trường `customer_phone` vào domain model | Event điều phối không tự xuất trường mới |
| Topic key chứa email hoặc số liên hệ | Kiểm tra envelope phát hiện/chặn đường lộ theo policy |
| Header chứa access token trong exception | Không gửi/log token; kích hoạt xử lý sự cố nếu đã lộ |
| Consumer sai tenant hoặc chưa được duyệt | Không nhận/không giải quyết reference ngoài scope |
| Marketing subscribe topic giao hàng | ACL và purpose policy không cho nhận dữ liệu không cần |
| Event thiếu label/policy ref ở luồng bắt buộc | Không mặc định INTERNAL hoặc PUBLIC để cho qua |
| Event trùng sau retry | Consumer không tạo giao dịch hoặc thông báo trùng |
| Event đến sai thứ tự | Version hoặc quy tắc nghiệp vụ ngăn ghi đè trạng thái mới |
| Reference đã hết hạn hoặc đơn đã chuyển đối tác | API tra cứu từ chối khi không còn assignment |
| API lookup gián đoạn | Fallback theo RTO/RPO và chính sách đã duyệt; không tự gọi endpoint rộng |
| Payload có nested object lạ | Validation chặn hoặc cách ly, không lưu phần dư |
| Parser không đọc được file/attachment | Không xem dữ liệu “đã sạch”; xử lý an toàn theo policy |
| Message bị chuyển vào DLQ | Retention/quyền chặt, dashboard không hiển thị raw payload |
| Redrive sau khi policy thay đổi | Kiểm tra quyền và điều kiện hiện hành |
| Replay từ backup trước lệnh xóa | Không tái tạo dữ liệu đã xóa trái phạm vi |
| Event cũ còn trường đã bỏ | Có kế hoạch migration/retention; không giả định schema mới đã xóa bản cũ |
| Staging replay event production | Chỉ dùng dữ liệu giả hoặc ngoại lệ được duyệt, kiểm tra không có secret |
| Log khi publish/deserialize lỗi | Chỉ metadata an toàn, không body/PII/secret |
| Bản aggregate BI nhóm quá nhỏ | Không tự gắn PUBLIC; đánh giá khả năng suy luận |

### 18.1. Kiểm thử khả năng vận hành

Bên cạnh test bảo mật, cần kiểm tra **tốc độ consumer, timeout lookup, throughput cao điểm, idempotency, outbox relay, replay, phân vùng, thứ tự message và độ trễ khi backend nguồn bị gián đoạn**. Một thiết kế làm nhỏ payload nhưng khiến consumer không thể giao hàng đúng thời gian cần được điều chỉnh, không coi là hoàn tất.

## 19. Governance: ai chịu trách nhiệm với payload?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Xác định kết quả và trường thực sự cần cho chức năng |
| **Data owner** | Chịu trách nhiệm nhãn, mục đích và phạm vi chia sẻ trong thẩm quyền |
| **Data steward** | Duy trì inventory, field-purpose map, lineage, category và schema change history |
| **Producer team** | DTO tối thiểu, mapping có kiểm soát, event semantics và validation |
| **Consumer team** | Xác minh purpose/record scope, không lưu thêm trường, quản lý bản dẫn xuất |
| **Platform/Messaging** | Broker ACL, schema enforcement, retention, DLQ, observability và backup |
| **Security** | Đánh giá phơi lộ, nhãn, secret, quyền, incident và test phủ định |
| **Privacy/Legal** | Xem xét điều kiện xử lý/chia sẻ và nghĩa vụ liên quan theo bối cảnh |
| **SRE/Operations** | Đo throughput, backlog, RTO/RPO, thử restore, replay và phương án lỗi |
| **Đối tác/nhà cung cấp** | Chỉ xử lý đúng mục đích, phạm vi, thời hạn và quy tắc chia sẻ tiếp |

### 19.1. Review triggers

- Thêm field vào event, nested object, attachment hoặc header.
- Thêm consumer/partner, tăng fan-out, chuyển topic hoặc bridge sang hệ thống khác.
- Từ reference chuyển sang snapshot hoặc ngược lại, thay TTL hay cách tra cứu.
- Dùng message cho mục đích marketing, analytics, AI hoặc huấn luyện mô hình mới.
- Thay nhãn/category của dữ liệu nguồn, policy chia sẻ hoặc tenant boundary.
- Thay retention broker, DLQ, outbox, backup hoặc kế hoạch replay.
- Phát hiện payload vào log, mất nhãn khi transform, lộ token hoặc truy cập ngoài scope.
- Thay schema serializer, CDC connector, xử lý file lớn hoặc nền tảng observability.

Không chờ một đợt đánh giá cuối năm. **Schema review và change management** nên gắn trực tiếp với pull request, migration và việc cấp quyền subscriber mới.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Payload nén nhỏ nên đã minimization” | Toàn bộ PII vẫn có thể giải nén | Loại field/record ngoài nhu cầu trước khi nén |
| “Mã hóa nghĩa là được gửi mọi dữ liệu” | Consumer giải mã được và tạo bản sao | Purpose, field scope và recipient authorization |
| Serialize toàn ORM entity | Thêm trường mới tự chảy vào stream | Purpose-specific DTO và allowlist |
| Gửi nguyên customer object “để consumer tự chọn” | Fan-out PII và mục đích thứ cấp | Tách event/kênh theo nhu cầu |
| Dùng email làm message key | Key/log/partition có thể làm lộ định danh | Reference phù hợp, xem lại quyền metadata |
| Dùng reference nhưng API trả toàn hồ sơ | Chỉ chuyển phơi lộ sang endpoint khác | Field/record/purpose checks tại nguồn |
| Dùng thin event cho bằng chứng giao dịch bắt buộc | Replay có thể lấy trạng thái sai | Snapshot tối thiểu bất biến khi thật sự cần |
| Bỏ version và idempotency để giảm byte | Retry gây cập nhật trùng hoặc sai thứ tự | Giữ metadata kỹ thuật thiết yếu |
| Chỉ giảm payload producer mới | Bản event cũ vẫn còn trong DLQ/backup | Migration và lifecycle cho bản cũ |
| Coi compaction là xóa tức thời | Vẫn còn replica, segment, archive hoặc consumer store | Xác minh retention và deletion end-to-end |
| Bỏ mọi log vì sợ lộ dữ liệu | Khó điều tra, phát hiện và khôi phục | Audit metadata tối thiểu, phân quyền và TTL |
| Dùng event production để test mặc định | Tạo bản sao nhạy cảm ở staging | Synthetic fixtures và ngoại lệ có kiểm soát |
| Gắn nhãn thấp vì không có tên người | Mã liên kết/aggregate vẫn có thể nhạy cảm | Đánh giá lineage và khả năng suy luận |
| Xóa message nguồn rồi coi xong | Consumer, index, export và backup vẫn còn | Data map và bằng chứng xử lý từng điểm |

## 21. Bài tập tình huống: cải tiến pipeline giao hàng

**Bối cảnh.** Một nền tảng thương mại điện tử dùng message broker. `OrderService` phát `OrderUpdated` với toàn bộ object đơn hàng cho sáu consumer gồm kho, giao nhận, thanh toán, CSKH, báo cáo và marketing. Payload chứa tên, địa chỉ, số điện thoại, tổng tiền, lịch sử mua, ảnh chứng từ và ghi chú tự do. Event được giữ 30 ngày, DLQ không giới hạn thời gian, consumer ghi raw payload vào log lỗi. Marketing dùng event để xây phân khúc; staging replay dữ liệu production. Đội phát triển đề xuất chỉ **nén payload** để giải quyết chi phí lưu trữ.

### 21.1. Câu hỏi

1. Vì sao nén không giải quyết đầy đủ vấn đề? Nêu rủi ro bảo mật, lưu trữ và quyền riêng tư.
2. Thiết kế các message type/DTO riêng cho **kho, giao nhận và đối soát thanh toán** với trường tối thiểu.
3. Khi nào nên dùng **opaque reference**, khi nào cần **snapshot tại thời điểm sự kiện**?
4. Đối với marketing và BI, cần xem xét mục đích, điều kiện và thiết kế dữ liệu dẫn xuất thế nào?
5. Đề xuất biện pháp cho **header, key, broker ACL, retry, DLQ, log, backup và staging**.
6. Cách xử lý thế nào nếu message cũ vẫn chứa số điện thoại đã được yêu cầu xóa hợp lệ?
7. Đặt chỉ số theo dõi và những negative tests trước khi triển khai.
8. Những ai phải phê duyệt schema, phạm vi consumer, retention và hoạt động xử lý mới?

### 21.2. Đáp án định hướng

**Câu 1:** compression giảm byte nhưng không loại trường nhạy cảm, phạm vi người nhận hoặc thời hạn tồn tại. Cả consumer, DLQ, log và backup vẫn có thể giải nén và lưu toàn bộ hồ sơ. Cần đánh giá bản sao và purpose, không chỉ throughput.

**Câu 2:** tạo `ShipmentAssigned` với shipment_ref, order_ref, status, occurred_at, source_version; kho có thể nhận event chuẩn bị hàng gồm mã đơn, SKU/số lượng tối thiểu theo đơn được phân công; `PaymentSettled` có transaction/settlement ref, amount, currency và thời điểm phù hợp. **Không** đưa lịch sử mua hay credential vào các event này nếu không có chức năng đã duyệt cần chúng.

**Câu 3:** tham chiếu hợp lý khi consumer cần thông tin hiện hành, có quyền tra cứu và hệ thống nguồn đủ sẵn sàng; snapshot tối thiểu phù hợp khi cần bằng chứng giao dịch bất biến hoặc khả năng xử lý offline. Phải định nghĩa version, expiry, idempotency và yêu cầu khôi phục.

**Câu 4:** marketing không tự được nhận raw event chỉ vì subscribe broker. Nếu có mục đích phân tích hợp lệ, bộ phận có thẩm quyền phải xem xét scope và điều kiện xử lý, ưu tiên chỉ số tổng hợp phù hợp, không mang PII nếu không cần; phải kiểm tra nhóm nhỏ và nguy cơ liên kết.

**Câu 5:** không đặt email/token trong key/header; broker giới hạn ACL producer/consumer; schema allowlist và field labels; DLQ có owner, quyền và TTL; log chỉ metadata; backup/restore theo lịch giữ; staging dùng synthetic data và kiểm tra các bản cũ còn nhạy cảm.

**Câu 6:** tra data map để xác định nguồn, broker, DLQ, consumer store, index, export và bên nhận; xử lý các nơi có thể xóa, kiểm soát luồng mới và replay, quản lý retention của stream/backup còn hợp lệ, ghi ngoại lệ cùng bằng chứng, tránh hồi sinh dữ liệu sau restore.

**Câu 7:** đo p50/p95 bytes, số trường nhạy cảm, fan-out, DLQ aging, unauthorized consumer, schema violation, độ trễ lookup và tỷ lệ idempotency. Test thêm trường `phone` vào entity, header chứa token, consumer sai tenant, event trùng, out-of-order, stale reference, replay sau xóa, log lỗi, restore và staging.

**Câu 8:** business owner xác nhận nhu cầu và hậu quả vận hành; data owner/steward quản lý loại dữ liệu và mục đích; security/privacy/legal xem rủi ro và điều kiện; producer/consumer, messaging platform và SRE thực hiện contract, kiểm soát, retention và khả năng phục hồi. Thay purpose hoặc bên nhận cần phê duyệt riêng theo thẩm quyền.

## 22. Checklist giảm message payload

- [ ] Có inventory cho **event/command, owner, producer, consumer, source và purpose**.
- [ ] Từng trường có **business necessity** và consumer cụ thể, không serialize nguyên entity.
- [ ] Có **field/record allowlist**, kiểm tra nested object, file đính kèm và các trường mới.
- [ ] Đã xét **thin event, reference, snapshot tối thiểu, aggregate và redaction** theo yêu cầu nghiệp vụ.
- [ ] Phân biệt **giảm thông tin** với compression, mã hóa và serialization.
- [ ] Body, key, header, topic, trace baggage và error log không chứa dữ liệu nhạy cảm thừa.
- [ ] Có nhãn/category, policy reference, schema version và lineage đáng tin.
- [ ] Producer và consumer thực thi identity, purpose, tenant, record scope và field scope.
- [ ] Thêm consumer, đổi schema hoặc mục đích bắt buộc đánh giá lại phạm vi chia sẻ.
- [ ] Event giữ metadata kỹ thuật thiết yếu để xử lý đúng, idempotency và ordering.
- [ ] Reference API có quyền, TTL, khả năng phục hồi và kiểm tra tại thời điểm dùng.
- [ ] Bằng chứng giao dịch cần snapshot bất biến đã được phân biệt với dữ liệu hiện hành.
- [ ] Broker, outbox, retry, DLQ, consumer state, index và BI có retention/quyền tương ứng.
- [ ] Log/audit chỉ lưu metadata cần thiết; test đường thành công và lỗi.
- [ ] Staging/test dùng dữ liệu giả; không replay production mặc định.
- [ ] Không giả định compaction/tombstone hoặc đổi schema đã xóa mọi bản ghi cũ.
- [ ] Có quy trình xóa/thu hồi quyền và chống hồi sinh dữ liệu khi replay/restore.
- [ ] Đo cả **payload size, sensitive field exposure, fan-out, correctness và latency**.
- [ ] Đã có negative tests cho extra field, sai tenant, policy thiếu, header lộ token, DLQ và replay.
- [ ] Có owner, review triggers, bằng chứng phê duyệt và lịch rà soát định kỳ.

**Ghi nhớ:** giảm message payload không đơn giản là **làm cho JSON nhỏ hơn**. Đó là giới hạn **những sự thật và thuộc tính thật sự cần trao đổi**, cho đúng consumer, đúng mục đích và đúng thời điểm; sau đó bảo vệ mọi nơi message có thể được lưu hoặc nhân bản. Thiết kế đúng kết hợp DTO tối thiểu, schema/label, phân quyền theo phạm vi, tham chiếu hoặc snapshot có căn cứ, retry/replay an toàn, log/DLQ/backup có vòng đời và kiểm thử end-to-end. Mục tiêu cuối cùng là **ít dữ liệu nhạy cảm tồn tại hơn mà vẫn giữ tính đúng và khả năng phục hồi của nghiệp vụ**.
