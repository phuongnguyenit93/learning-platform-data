# Label trên field: gắn nhãn và thực thi chính sách ở cấp trường dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **field-level data labeling** (gắn nhãn dữ liệu ở cấp trường) và phân biệt nhãn của **field**, **dataset/table**, **record** và **payload**.
2. Thiết kế bộ nhãn mô tả **loại dữ liệu, độ nhạy, mục đích, tính cần thiết, nguồn, chủ sở hữu, bên nhận và retention** mà không gộp mọi thông tin vào một nhãn mơ hồ.
3. Áp dụng nhãn cho cột database, thuộc tính DTO, đường dẫn JSON lồng nhau, event, file, biểu mẫu và các trường dữ liệu dẫn xuất.
4. Xây quy trình phát hiện, gắn nhãn, xác minh, phê duyệt, thay đổi và theo dõi **data lineage** từ nguồn tới đầu ra.
5. Chuyển nhãn thành kiểm soát kỹ thuật về **field projection, authorization, masking/redaction, API contract, chia sẻ, log, lưu giữ và xóa**.
6. Đánh giá các trường hợp nhãn không đủ để quyết định bảo vệ: giá trị nhạy cảm theo bản ghi, dữ liệu kết hợp, secret bị nhúng và schema thay đổi.
7. Viết kiểm thử bảo đảm dữ liệu nhạy cảm không xuất hiện ngoài mục đích hoặc phạm vi quyền được phê duyệt.

> **Nguyên tắc cốt lõi:** Nhãn đặt trên trường dữ liệu giúp trả lời **trường này là gì và cần được đối xử thế nào**. Nhưng nhãn **không tự bảo vệ dữ liệu**: phải có hệ thống sử dụng nhãn để **giới hạn thu thập, truy cập, hiển thị, truyền, lưu và xóa**.

Bài thuộc chương **Label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi học gắn phân loại và tối thiểu hóa dữ liệu với kiểm kê, mức nhạy cảm, mục đích xử lý, masking, giới hạn chia sẻ, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Gắn nhãn ở cấp field là gì?

**Field** là đơn vị dữ liệu có ý nghĩa trong một cấu trúc: cột bảng, thuộc tính của object, phần tử trong event, trường biểu mẫu, tham số API hoặc phần tử trong tài liệu có cấu trúc. Field-level labeling gán metadata vào **định danh trường** để mô tả và kiểm soát cách hệ thống có thể sử dụng giá trị nằm trong trường đó.

Ví dụ bảng đơn hàng chứa:

| Field | Loại dữ liệu | Mức nhạy cảm dự kiến | Mục đích thường liên quan |
|---|---|---|---|
| order_id | ORDER_REFERENCE | INTERNAL, tùy khả năng truy xuất | Đối chiếu đơn |
| product_category | PRODUCT_CATEGORY | INTERNAL hoặc mức khác theo dữ liệu | Xử lý đơn và báo cáo |
| customer_email | PERSONAL_CONTACT | CONFIDENTIAL theo chính sách minh họa | Xác nhận đơn/liên hệ được phép |
| shipping_address | PERSONAL_LOCATION | CONFIDENTIAL hoặc cao hơn theo ngữ cảnh | Giao đơn tận nơi |
| payment_reference | TRANSACTION_REFERENCE | Phụ thuộc khả năng truy vấn/gian lận | Đối chiếu thanh toán |
| access_token | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE trong taxonomy ví dụ | Không nên nằm ở bảng đơn nếu không cần |
| support_note | FREE_TEXT_POTENTIALLY_SENSITIVE | Cần đánh giá nội dung và mục đích | Xử lý yêu cầu hỗ trợ |

Nếu gắn duy nhất nhãn **CONFIDENTIAL** cho cả bảng, hệ thống khó phân biệt rằng **BI chỉ cần product_category và số đơn**, còn đối tác giao chỉ cần phần **shipping_address** của những đơn được phân công.

Ngược lại, nếu gắn nhãn chi tiết từng field mà ứng dụng vẫn trả **SELECT \*** hoặc serialize toàn bộ object thì lợi ích bảo vệ vẫn rất hạn chế.

### 1.1. Field label, schema và giá trị khác nhau

Một nhãn có thể mô tả:

- **Loại dự kiến của field**, ví dụ customer_email là thông tin liên hệ.
- **Độ nhạy mặc định**, ví dụ mặc định CONFIDENTIAL.
- **Chính sách xử lý**, ví dụ phải masking với vai trò hỗ trợ chung.
- **Mục đích được phép**, ví dụ giao dịch hoặc thông báo đơn.
- **Trạng thái xác minh**, ví dụ APPROVED hay NEEDS_REVIEW.

Nhưng **giá trị thực** đôi khi nhạy cảm hơn nhãn dự kiến của cột. Trường **support_note** có thể chứa địa chỉ, bí mật đăng nhập hoặc thông tin về hoàn cảnh cá nhân do người dùng tự nhập. Vì vậy cần kết hợp **field-level label**, kiểm tra nội dung và quy tắc an toàn theo bản ghi khi thích hợp.

### 1.2. Không phải nhãn nào cũng mang ý nghĩa giống nhau

| Thuộc tính | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **data_category** | Đây là kiểu thông tin gì? | PERSONAL_CONTACT |
| **sensitivity** | Nếu xử lý sai, cần mức bảo vệ nào? | CONFIDENTIAL |
| **purpose_id** | Trường này được sử dụng vì mục đích nào? | ORDER_NOTIFICATION |
| **necessity** | Trường có cần cho mục đích này không? | CONDITIONAL |
| **operation** | Có thể làm gì với trường? | READ_FOR_ASSIGNED_ORDER |
| **recipient_scope** | Hệ thống/người nhận nào được nhận? | APPROVED_DELIVERY_PARTNER |
| **retention_policy_id** | Dữ liệu giữ theo chính sách nào? | RET_ORDER_CONTACT_V1 |
| **lineage** | Trường xuất phát và biến đổi từ đâu? | sales.orders.customer_email |
| **review_state** | Nhãn đã được duyệt và còn hiệu lực? | APPROVED |

**Phân loại** và **gắn nhãn** không đồng nghĩa: phân loại là quá trình **quyết định mức bảo vệ dựa trên rủi ro**, còn gắn nhãn là **ghi/biểu diễn quyết định và các metadata liên quan** để người và hệ thống có thể sử dụng.

## 2. Khi nào cần nhãn ở cấp trường thay vì cấp bảng?

### 2.1. Nhiều mức nhạy cảm trong một bảng

Một bảng có thể chứa mã đơn, trạng thái công khai với khách, địa chỉ, số liên hệ và ghi chú nội bộ. Mỗi trường có tác động khác nhau khi hiển thị hoặc chuyển tiếp.

Nhãn cấp bảng giúp biết **nơi cần bảo vệ tổng thể**, nhưng nhãn cấp field giúp triển khai **least privilege** và **field-level minimization**.

### 2.2. Mục đích và người nhận khác nhau

Cùng dữ liệu đơn hàng có thể phục vụ:

- **Giao hàng:** mã đơn, địa điểm giao, kênh liên hệ khi cần.
- **Thanh toán:** mã tham chiếu và trạng thái thanh toán thích hợp.
- **Hỗ trợ:** phần thông tin liên quan tới ticket và đơn được phân công.
- **Báo cáo vận hành:** vùng, ngày và số lượng tổng hợp.
- **Debug:** mã lỗi, trace ID và metadata kỹ thuật cần thiết.

Không thể lấy **mọi field của bảng orders** rồi mặc định chia sẻ cho tất cả các mục đích chỉ vì chúng nằm trong cùng domain.

### 2.3. Quy định kiểm soát có tính điều kiện

Một trường có thể:

- **REQUIRED** cho một trường hợp nghiệp vụ.
- **CONDITIONAL** khi người dùng chọn chức năng cụ thể.
- **NOT_NECESSARY** cho báo cáo.
- **RESTRICTED** nếu một vai trò yêu cầu xem bản rõ.
- **REDACTED** khi chỉ hiển thị tóm tắt.

Do đó nhãn cần kết hợp được với **purpose, actor, operation, context** thay vì một cờ **sensitive=true** đơn giản.

### 2.4. Cần theo dõi dữ liệu dẫn xuất

Field **shipping_address** có thể được biến đổi thành **delivery_zone**; sau đó nhóm thành **weekly_order_count**. Tập dẫn xuất có thể được đánh giá ở mức khác nguồn, nhưng cần giữ **lineage** để biết dữ liệu gốc được dùng ở đâu và nơi nào cần xem lại khi chính sách thay đổi.

## 3. Xác định đơn vị gắn nhãn: field, path, column hay element?

Một hệ thống có thể có nhiều cách biểu diễn cùng một loại dữ liệu.

| Dạng dữ liệu | Định danh gắn nhãn | Ví dụ |
|---|---|---|
| **SQL column** | database.schema.table.column | commerce.orders.shipping_address |
| **API request** | endpoint + request schema + field path | POST /orders → body.customer.email |
| **API response** | response schema + field path | OrderDetailResponse.customer.contact |
| **JSON lồng nhau** | JSON path/schema path | customer.address.street |
| **Array object** | path tới phần tử có cấu trúc | orders[].shipping.contact_phone |
| **Event** | topic/event type + schema version + field | OrderCreated.v2.customer_id |
| **File CSV** | dataset ID + column name | export.orders.csv.email |
| **Object/document** | asset ID + trường trích xuất | document.customer_address |
| **Tập dẫn xuất** | dataset.table.field + lineage | analytics.daily_order_stats.region_code |

### 3.1. Ưu tiên định danh ổn định hơn tên hiển thị

Tên **phone**, **mobile**, **contactNumber** có thể là cùng một category nhưng ở các hệ thống khác nhau. Một định danh nên đủ rõ để tránh hai trường cùng tên bị nhầm.

Ví dụ:

- **asset_id:** order_service.orders.shipping_phone
- **schema_version:** v3
- **field_path:** recipient.contact.phone
- **canonical_category:** PERSONAL_CONTACT

Tên đường dẫn thay đổi sau refactor không nhất thiết làm ý nghĩa nghiệp vụ đổi. Nên quản lý liên kết giữa **field ID logic** và **đường dẫn vật lý** để theo dõi việc đổi tên, tách trường hoặc chuyển database.

### 3.2. JSON lồng nhau và array

Ví dụ JSON giả:

~~~json
{
  "order_id": "DEMO_ORDER",
  "recipient": {
    "name": "Người nhận thử",
    "contact": {
      "phone": "DEMO_PHONE"
    },
    "address": {
      "street": "DEMO_STREET",
      "area": "DEMO_AREA"
    }
  },
  "items": [
    {
      "product_group": "DEMO_GROUP",
      "quantity": 2
    }
  ]
}
~~~

Nếu chỉ gắn nhãn **recipient=PERSONAL_DATA**, chưa chắc hệ thống biết **recipient.contact.phone** phải masking, còn **recipient.address.area** có thể dùng cho thống kê. Có thể gắn nhãn cho đường dẫn con và xác định **quy tắc kế thừa** từ object cha.

Với array, nhãn thường mô tả **schema của mỗi phần tử**, không gắn nhãn thủ công cho vị trí index 0, 1, 2. Khi dữ liệu thực tế có ngoại lệ theo phần tử, cần cơ chế bổ sung ở cấp bản ghi/nội dung.

### 3.3. Dữ liệu phi cấu trúc có “field” không?

Một ghi chú tự do, tệp PDF hoặc ảnh không luôn có schema rõ. Có thể:

- Gắn nhãn **toàn tài sản** theo nội dung và nguồn.
- Trích xuất các thành phần có cấu trúc đã được xác minh.
- Gắn nhãn cho trường trích xuất hoặc vùng/đoạn khi công cụ hỗ trợ.
- Duy trì liên kết tới **văn bản/tệp nguồn** và đánh giá rủi ro của phần còn lại.
- Không giả định nội dung chưa được trích xuất là dữ liệu không nhạy cảm.

Đối với trường tự do **support_note**, có thể phải dùng giới hạn dữ liệu đầu vào, redaction và kiểm tra nội dung thay vì chỉ tin một nhãn ở schema.

## 4. Thiết kế taxonomy nhãn cấp field

Một hệ thống nhãn tốt cần **ít loại có ý nghĩa rõ** và có quy tắc bổ sung, thay vì hàng trăm nhãn trùng ý.

### 4.1. Nhãn data category

Ví dụ taxonomy có thể bao gồm:

| Category | Ý nghĩa | Ví dụ field |
|---|---|---|
| **PERSONAL_IDENTITY** | Thông tin nhận diện cá nhân | full_name, identity_reference |
| **PERSONAL_CONTACT** | Kênh liên hệ | email, phone |
| **PERSONAL_LOCATION** | Địa điểm/vị trí có thể liên kết cá nhân | shipping_address, device_location |
| **FINANCIAL_TRANSACTION** | Giao dịch tài chính | payment_reference, transaction_status |
| **AUTHENTICATION_SECRET** | Credential hoặc bí mật xác thực | api_key, refresh_token |
| **HEALTH_INFORMATION** | Thông tin liên quan tới sức khỏe | medical_note nếu có |
| **BEHAVIORAL_EVENT** | Dấu hiệu tương tác/hành vi | device_event, browsing_event |
| **FREE_TEXT** | Văn bản có nội dung mở | support_note |
| **BUSINESS_OPERATIONAL** | Thông tin vận hành nghiệp vụ | order_status, shipment_state |
| **AGGREGATED_METRIC** | Chỉ số đã tổng hợp | order_count_by_week |

Một field có thể có **nhiều category**, ví dụ **support_note** có thể được gắn **FREE_TEXT** và cờ **POTENTIALLY_PERSONAL**. Tổ chức cần quy định quan hệ giữa các nhãn, các cấp và cách xử lý khi có nhiều category.

### 4.2. Nhãn sensitivity

Ví dụ bốn mức nội bộ:

| Mức | Mục tiêu bảo vệ minh họa |
|---|---|
| **PUBLIC** | Đã được phê duyệt công bố |
| **INTERNAL** | Chỉ phục vụ phạm vi nội bộ theo nhu cầu |
| **CONFIDENTIAL** | Truy cập hoặc sử dụng sai có thể gây tổn hại đáng kể |
| **HIGHLY_SENSITIVE** | Có nguy cơ gây tổn hại đặc biệt nghiêm trọng hoặc yêu cầu hạn chế cao |

Tên các mức này **không phải hệ phân loại pháp lý thống nhất**. Nếu pháp luật hoặc hợp đồng quy định loại dữ liệu và biện pháp bổ sung, cần quản lý các yêu cầu đó riêng hoặc ánh xạ có kiểm soát, không giả định chỉ nhãn HIGHLY_SENSITIVE đã đáp ứng mọi nghĩa vụ.

### 4.3. Nhãn mục đích và tính cần thiết

Một trường có thể có nhiều rule:

| Field | Purpose | Necessity | Reason |
|---|---|---|---|
| shipping_address | PHYSICAL_DELIVERY | CONDITIONAL | Cần khi giao tận địa chỉ |
| shipping_address | ORDER_ANALYTICS | NOT_NECESSARY_AT_OUTPUT | Báo cáo chỉ cần vùng dẫn xuất |
| customer_email | ORDER_NOTIFICATION | CONDITIONAL | Cần khi chọn thông báo qua email |
| customer_email | OPERATIONS_REPORT | NOT_NECESSARY | Không cần cho thống kê đơn |
| product_category | OPERATIONS_REPORT | REQUIRED | Dùng nhóm hàng để tổng hợp |
| support_note | INCIDENT_DIAGNOSTICS | NOT_NECESSARY | Log chỉ cần dấu vết kỹ thuật |

Necessity **không nên là cờ duy nhất gắn cho field ở mọi tình huống**. Nó phải được đánh giá theo **purpose, operation, recipient, condition và độ chi tiết đầu ra**.

### 4.4. Nhãn vòng đời và trách nhiệm

Metadata quan trọng khác:

- **data_owner**, **system_owner**, **steward**: ai phụ trách quyết định?
- **source_asset**, **lineage**: dữ liệu đến từ đâu?
- **retention_policy_id**: giữ/xóa theo quy định nào?
- **residency/transfer constraints** khi có yêu cầu áp dụng: kiểm soát vị trí xử lý/chia sẻ.
- **quality_state**: nhãn được suy luận, chờ review hay đã duyệt?
- **policy_version**, **effective_at**, **review_due**: quyết định có còn hiệu lực?
- **handling_policy_id**: hệ thống dùng rule nào để thực thi?

Không đưa email/địa chỉ thật hoặc giá trị secret vào tên nhãn, ticket hoặc metadata phê duyệt.

## 5. Quản lý quy tắc kế thừa và ghi đè nhãn

### 5.1. Từ dataset xuống field

Giả sử dataset **orders** được đánh giá có chứa dữ liệu CONFIDENTIAL. Hệ thống có thể áp **bảo vệ kho dữ liệu** tương ứng, trong khi từng field có nhãn riêng để quyết định projection.

Một field chưa được phân loại **không nên mặc nhiên được xem PUBLIC** chỉ vì nó thiếu nhãn. Có thể dùng trạng thái **UNCLASSIFIED/NEEDS_REVIEW** và policy mặc định an toàn.

### 5.2. Từ field tới payload

Một event chứa ba trường INTERNAL và một trường HIGHLY_SENSITIVE cần chính sách tương ứng với **nội dung nhạy cảm nhất có thể truy cập trong payload**, trừ khi đã có ranh giới tách biệt được kiểm chứng.

Nhãn của payload có thể được tính từ các trường; nhưng cần ghi cả **danh sách field** để biết trường nào phải loại bỏ khi bên nhận chỉ cần dữ liệu thấp hơn.

### 5.3. Hạ mức và biến đổi

Một số phép biến đổi giảm rủi ro, ví dụ:

- Tạo **vùng giao** từ địa chỉ chi tiết.
- Tạo **số đơn theo tuần** từ từng đơn.
- Thay credential bằng **tham chiếu secret**.
- Xóa email khỏi tập dữ liệu báo cáo.

Tuy nhiên, **masking, hashing, mã hóa hoặc aggregation không tự cho phép hạ nhãn**. Cần đánh giá khả năng tái nhận diện, dữ liệu bổ trợ, quyền giải mã và mục đích bên nhận.

### 5.4. Xung đột nhãn

Ví dụ:

- Catalog ghi **shipping_address=CONFIDENTIAL**.
- API schema ghi **shipping_address=PUBLIC**.
- DLP phát hiện nhiều bản ghi có địa chỉ cá nhân.
- Một pipeline đã export trường đó sang môi trường công khai.

Không nên chọn ngẫu nhiên nhãn “cuối cùng ghi đè”. Cần:

1. Đánh dấu **CONFLICT/NEEDS_REVIEW**.
2. Áp mức xử lý tạm thời an toàn theo chính sách.
3. Xác minh nguồn gốc nhãn, nội dung, mục đích và người duyệt.
4. Sửa metadata và đường thực thi.
5. Kiểm tra dữ liệu đã chia sẻ và bản sao nếu có khả năng xử lý sai.

## 6. Quy trình gắn nhãn field từ kiểm kê tới phê duyệt

~~~mermaid
flowchart TD
    A["Khám phá asset và schema"] --> B["Tạo field ID, path và owner"]
    B --> C["Phát hiện category và độ nhạy dự kiến"]
    C --> D["Liên kết purpose, necessity, recipient, lineage"]
    D --> E{"Đủ bằng chứng xác minh?"}
    E -- "Chưa" --> R["NEEDS_REVIEW: giới hạn xử lý an toàn"]
    R --> C
    E -- "Có" --> F["Data owner duyệt nhãn và rule"]
    F --> G["Lưu policy version và nguồn chứng cứ"]
    G --> H["Áp control ở API, DB, ETL, event, log"]
    H --> I["Kiểm thử allow/deny, masking, retention"]
    I --> J{"Schema, purpose hay recipient đổi?"}
    J -- "Có" --> B
    J -- "Không" --> K["Giám sát và rà soát định kỳ theo rủi ro"]
    K --> J
~~~

### Bước 1 — Kiểm kê nơi chứa field

Nguồn đầu vào có thể gồm:

- Schema database và data catalog.
- API contract, request/response DTO, OpenAPI.
- Event schema và data contract cho consumer.
- File CSV/JSON/Parquet và object storage.
- Log index, trace attributes và metric dimensions.
- Dữ liệu test, backup, warehouse và export.
- Các trường được tạo bởi job ETL/analytics hoặc AI.

Không chỉ xem database nghiệp vụ: cùng một field có thể được truyền sang **log, queue, BI hoặc đối tác**, nơi nhãn và chính sách có nguy cơ bị mất.

### Bước 2 — Phát hiện category và độ nhạy

Kết hợp:

- Tên trường và mô tả nghiệp vụ.
- Data dictionary, schema và hợp đồng API.
- Quét mẫu dữ liệu có kiểm soát.
- Quy tắc nhận diện cấu trúc như email, token hoặc ID.
- Phỏng vấn owner và kiểm tra cách field được sử dụng.
- Kết quả đánh giá bảo mật, quyền riêng tư và các nghĩa vụ áp dụng.

**Tên trường là tín hiệu, không phải kết luận.** Cột **id** có thể là mã nội bộ, định danh cá nhân hay khóa cho phép truy xuất hồ sơ. Trường **notes** có thể chứa dữ liệu nhạy cảm không dự đoán được từ schema.

### Bước 3 — Gắn mục đích và kiểm tra nhu cầu

Cần hỏi cho từng trường:

1. Trường phục vụ kết quả nghiệp vụ nào?
2. Mục đích xử lý đã được phê duyệt và còn hiệu lực chưa?
3. Nếu bỏ trường, phần nghiệp vụ nào thất bại?
4. Có thể dùng kết quả tổng hợp/mã tham chiếu thay bản rõ không?
5. Trường có chỉ cần trong một điều kiện nhất định không?
6. Hệ thống nào đọc, sửa, chuyển tiếp hoặc export?
7. Khi nào trường không còn cần lưu theo mục đích ấy?

Nếu một mục đích không cần trường, ghi **NOT_NECESSARY** và thiết kế không thu/truyền trường đó — **không chỉ gắn thêm nhãn CONFIDENTIAL**.

### Bước 4 — Data owner xác nhận

Owner phải biết nhãn dựa trên chứng cứ nào và rủi ro gì. Có thể phân biệt:

- **DISCOVERED:** phát hiện field.
- **INFERRED:** nhãn được hệ thống dự đoán.
- **NEEDS_REVIEW:** thiếu hoặc mâu thuẫn bằng chứng.
- **APPROVED:** đã phê duyệt theo policy.
- **RETIRED:** field không còn dùng; cần xử lý bản sao và lineage.

Nhãn tự động có thể được dùng để **đặt giới hạn tạm thời**, nhưng không nên mặc định giá trị INFERRED là quyết định pháp lý hoặc nghiệp vụ đã duyệt.

### Bước 5 — Thực thi và kiểm thử

Kiểm tra xem hệ thống có thực sự:

- Chặn bên nhận không được phép.
- Chỉ trả field cần cho request.
- Che field ở view dành cho vai trò hạn chế.
- Không đưa bản rõ vào log, error, event hoặc export.
- Cập nhật nhãn và policy cho dataset dẫn xuất.
- Thực hiện retention và xóa theo policy tương ứng.

## 7. Mẫu metadata ở cấp field

Ví dụ YAML **minh họa**, không phải chuẩn metadata bắt buộc:

~~~yaml
field_id: commerce.order.shipping_address
physical_locations:
  - system: order_service
    asset: orders
    field_path: recipient.address
data_category:
  - PERSONAL_LOCATION
sensitivity:
  level: CONFIDENTIAL
  decision_state: APPROVED
  reason_code: IDENTIFIABLE_DELIVERY_LOCATION
owner:
  data_owner: order_data_owner
  system_owner: order_platform_team
source:
  collection_point: CHECKOUT
  supplied_by: CUSTOMER
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    allowed_operations:
      - READ_FOR_ASSIGNED_ORDER
      - UPDATE_BEFORE_DISPATCH
    allowed_recipients:
      - fulfillment_service
      - assigned_delivery_partner
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_ONLY
    allowed_operations:
      - DERIVE_DELIVERY_ZONE_IN_CONTROLLED_BOUNDARY
    allowed_recipients:
      - approved_aggregation_service
    disallowed_outputs:
      - RAW_SHIPPING_ADDRESS
handling_policy_id: ADDRESS_HANDLING_V1
retention_policy_id: ORDER_ADDRESS_RETENTION_V1
review:
  state: APPROVED
  policy_version: "1.0"
  evidence_reference: DATA_REVIEW_EXAMPLE_001
  triggers:
    - NEW_FIELD_USE
    - NEW_RECIPIENT
    - SCHEMA_CHANGE
    - PURPOSE_CHANGE
    - RETENTION_CHANGE
~~~

**Đây là ví dụ thiết kế**, không xác nhận một mục đích, điều kiện pháp lý, bên nhận hoặc chính sách lưu giữ đã được phê duyệt trong hệ thống thật. Các ID và state cần dẫn tới hồ sơ thực tế.

### 7.1. Vì sao tách category, sensitivity và purpose?

Giả sử email là **PERSONAL_CONTACT**, mức **CONFIDENTIAL**. Tổ chức có thể cho phép dùng email để gửi xác nhận đơn nhưng **không** cho phép xuất sang hệ thống phân tích tổng hợp. Nếu chỉ kiểm tra nhãn CONFIDENTIAL, hệ thống không biết **cách dùng nào hợp lệ**.

Nhãn dùng cho bảo vệ cần được đánh giá cùng:

**(field, purpose, operation, actor, recipient, record scope, environment, time)**.

### 7.2. Không đặt policy trực tiếp thành giá trị cá nhân

Metadata nên chứa **định danh field và rule**, ví dụ **contact_email** hoặc **PERSONAL_CONTACT**. Không ghi email của khách vào nhãn để “dễ quản lý”. Metadata cũng có thể được sao chép tới catalog, tài liệu và công cụ tìm kiếm nên bản thân nó phải được quản trị.

## 8. Gắn nhãn trong database và data catalog

Một số hệ thống hỗ trợ tag hoặc policy ở mức column, một số cần catalog bên ngoài, và có hệ thống chỉ cho phép comment hoặc metadata tùy biến. **Khả năng thực thi phụ thuộc công nghệ cụ thể**, không mặc định mọi database đều áp quyền động theo nhãn.

### 8.1. Mẫu bảng dữ liệu

~~~sql
-- Ví dụ schema, không chứa dữ liệu cá nhân thật.
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    product_group VARCHAR(80) NOT NULL,
    customer_email VARCHAR(254),
    shipping_address TEXT,
    order_status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

Trong catalog, có thể tạo mapping:

| Column | data_category | sensitivity | Purpose chính | Handling |
|---|---|---|---|---|
| orders.order_id | ORDER_REFERENCE | INTERNAL | ORDER_FULFILLMENT | Chỉ các đơn trong scope |
| orders.product_group | BUSINESS_OPERATIONAL | INTERNAL | ORDER_REPORTING | Có thể tổng hợp |
| orders.customer_email | PERSONAL_CONTACT | CONFIDENTIAL | ORDER_NOTIFICATION | Masking, hạn chế export |
| orders.shipping_address | PERSONAL_LOCATION | CONFIDENTIAL | PHYSICAL_DELIVERY | Chỉ bên giao được phân công |
| orders.order_status | BUSINESS_OPERATIONAL | INTERNAL | ORDER_FULFILLMENT | Truy cập theo nhiệm vụ |
| orders.created_at | EVENT_TIMESTAMP | Theo bối cảnh | ORDER_OPERATIONS | Không tự dùng để theo dõi hành vi |

Mức trên chỉ là **giả định để học**. Tình huống thực tế có thể dẫn tới phân loại khác.

### 8.2. Nhãn và quyền trong SQL khác nhau

**Tag/column comment** cho biết dữ liệu là gì; chúng **không phải** lệnh phân quyền. Để thực thi, hệ thống có thể dùng:

- View giới hạn field.
- Column-level privilege nếu DB hỗ trợ.
- Row-level security hoặc lọc bản ghi trong lớp truy cập.
- Data masking policy nếu nền tảng hỗ trợ và cấu hình đúng.
- Service layer tạo projection trước khi trả dữ liệu.
- Policy engine bên ngoài kết hợp catalog với IAM.

Cần kiểm tra **trực tiếp SQL, ORM, BI, export và service account** để không tồn tại đường truy cập bỏ qua masking UI.

### 8.3. Ví dụ view chỉ cho báo cáo

~~~sql
-- Minh họa. Quyền của role cần được cấu hình riêng.
CREATE VIEW order_reporting_view AS
SELECT
    product_group,
    CAST(created_at AS DATE) AS order_day,
    COUNT(*) AS order_count
FROM orders
GROUP BY product_group, CAST(created_at AS DATE);
~~~

View này không xuất **customer_email** và **shipping_address**, vì đầu ra chỉ cần số đơn theo nhóm/ngày. Nếu báo cáo cần phân tích theo khu vực, nên **suy ra vùng trong boundary có quyền** và đưa vùng đã đánh giá vào bước tổng hợp.

**Không suy luận rằng tạo view tự động ngăn người dùng truy cập bảng gốc.** Phải giới hạn quyền vào bảng, kiểm soát các job, quản lý quyền chủ sở hữu và kiểm thử người dùng báo cáo không thể truy vấn trực tiếp các cột nguồn.

## 9. Field label trong API, DTO và schema

Một API có thể có field trong database nhưng **không nên tự động trả tất cả** cho mọi client.

### 9.1. Tách DTO theo mục đích

Ví dụ lớp DTO giả định cho ứng dụng Java/Spring Boot:

~~~java
// Ví dụ minh họa: các DTO không chứa secret hay dữ liệu người thật.
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}

record AssignedDeliveryView(
    String orderId,
    String deliveryDestination,
    String necessaryContactChannel
) {}
~~~

**OrderSummaryResponse** không có địa chỉ hoặc email. **AssignedDeliveryView** chỉ dành cho tác vụ giao đơn có quyền. Đây là cách **loại trường ở hợp đồng đầu ra** thay vì serialize nguyên entity rồi hy vọng client không hiển thị phần nhạy cảm.

### 9.2. Ví dụ vendor extension trong OpenAPI

Một số hệ thống thêm metadata tự định nghĩa để link schema với catalog:

~~~yaml
components:
  schemas:
    OrderSummary:
      type: object
      properties:
        orderId:
          type: string
          x-data-category: ORDER_REFERENCE
          x-classification: INTERNAL
        status:
          type: string
          x-data-category: BUSINESS_OPERATIONAL
          x-classification: INTERNAL
    DeliveryView:
      type: object
      properties:
        deliveryDestination:
          type: string
          x-data-category: PERSONAL_LOCATION
          x-classification: CONFIDENTIAL
          x-purpose-id: PHYSICAL_DELIVERY
          x-handling-policy-id: ADDRESS_HANDLING_V1
~~~

Các khóa bắt đầu bằng **x-** là **vendor extension minh họa**, không phải cơ chế bảo mật có hiệu lực tự động. Cần công cụ sinh/kiểm tra contract và thực thi quyền ở server. Những trường không được phép phải **bị loại trước khi tạo response hoặc phát event**.

### 9.3. Không dựa duy nhất vào annotation

Một nhóm có thể tạo annotation trong Java để mô tả nhãn, chẳng hạn **@DataLabel(...)**. Nhưng:

- Annotation chỉ có tác dụng khi hệ thống quét và dùng đúng.
- Query SQL thuần, batch job, serialization khác có thể bỏ qua nó.
- Nhãn trên DTO có thể không đồng bộ với cột database.
- Giá trị nhạy cảm có thể nằm trong **Map**, **String** tự do hoặc object động.
- Không nên dùng reflection/annotation làm lý do bỏ qua kiểm thử quyền.

Phương án tốt là có **catalog/policy nguồn sự thật**, các adapter liên kết schema, và **contract test** phát hiện sự không nhất quán.

## 10. Từ nhãn tới policy: xác thực, phân quyền và projection

**Data label** là đầu vào cho quyết định truy cập, không phải toàn bộ quyết định.

Một quy tắc có thể xem xét:

- Field và mức nhạy cảm.
- Purpose và trạng thái phê duyệt.
- Danh tính người/workload.
- Operation: READ, UPDATE, EXPORT, SHARE, DERIVE.
- Bản ghi được phân công và quan hệ với người có dữ liệu.
- Environment: production, analytics, staging, external.
- Độ chi tiết/đầu ra cần thiết.
- Ngày hiệu lực và policy version.

### 10.1. Pseudocode enforcement

~~~text
function authorizeFieldUse(actor, asset, field, purpose, operation, context):
    label = fieldCatalog.resolve(asset, field, context.schemaVersion)
    purposeDecision = purposeRegistry.lookup(purpose)

    if label is missing or label.reviewState != APPROVED:
        return DENY_AND_REVIEW

    if purposeDecision is missing or purposeDecision.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.hasPermission(operation, asset, context.recordScope):
        return DENY

    rule = label.purposeRules.findApplicable(purpose, operation, context)
    if rule is missing or not rule.isEffective(context.time):
        return DENY

    if not rule.permitsRecipient(context.recipient):
        return DENY

    if rule.necessity == NOT_NECESSARY:
        return DENY

    return rule.allowedRepresentation  // OMIT, REDACT, MASK, DERIVED, RAW
~~~

Đây là giả mã **để diễn đạt quy tắc**, không phải thư viện thực tế. Các giá trị **purpose, actor, assignment** phải được xác minh từ nguồn đáng tin cậy, không chấp nhận request tự khai một chuỗi **ADMIN** hoặc **DELIVERY** rồi cấp quyền.

### 10.2. Quyết định theo từng field

| Actor/đích | customer_email | shipping_address | product_group |
|---|---|---|---|
| Order confirmation service được duyệt | Có điều kiện để gửi thông báo | Không cần nếu chỉ gửi xác nhận | Có thể cần mô tả đơn |
| Đối tác giao đúng đơn | Chỉ khi là kênh liên hệ cần thiết | Được xem địa chỉ của đơn được giao | Không mặc định cần |
| Bộ phận báo cáo | Không xuất bản rõ | Chỉ dùng vùng dẫn xuất nếu cần | Được tổng hợp |
| Log diagnostics | Không cần bản rõ | Không cần bản rõ | Chỉ metadata kỹ thuật nếu cần |
| Người dùng đang xem đơn của mình | Theo chức năng và xác thực | Theo chức năng và xác thực | Theo chức năng |
| Tác nhân không được cấp quyền | Từ chối | Từ chối | Từ chối nếu ngoài scope |

Một field có thể được phép cho một actor, nhưng **không phải mọi bản ghi**. Vì vậy field-level labeling phải phối hợp với **row-level/access scope**, không thay thế nó.

### 10.3. Không phân quyền chỉ dựa vào sensitivity

Ví dụ hai trường đều CONFIDENTIAL:

- **customer_email** phục vụ thông báo đơn.
- **payment_reference** phục vụ đối chiếu thanh toán.

Một service được phép đọc email **không mặc nhiên** được đọc payment_reference. **Loại dữ liệu + purpose + operation** mới xác định phạm vi phù hợp.

## 11. Masking, redaction và biểu diễn đầu ra

### 11.1. Lựa chọn theo nhu cầu

| Cách biểu diễn | Ví dụ kết quả | Khi nào phù hợp |
|---|---|---|
| **OMIT** | Không có field trong response | Bên nhận hoàn toàn không cần |
| **REDACT** | Giá trị được thay bằng dấu che | Cần báo rằng field tồn tại nhưng không được lộ nội dung |
| **PARTIAL_MASK** | Một phần kênh liên hệ được che | Xác nhận thông tin mà không cần bản rõ |
| **DERIVED** | delivery_zone thay địa chỉ | Báo cáo chỉ cần mức vùng |
| **TOKEN_REFERENCE** | Mã tham chiếu tới kho dữ liệu hạn chế | Bên nhận không cần dữ liệu gốc |
| **RAW_ALLOWED** | Bản rõ theo tác vụ | Chỉ khi đã xác định nhu cầu và quyền phù hợp |

**Ưu tiên OMIT khi dữ liệu không cần.** Masking một field rồi đưa qua nhiều hệ thống vẫn có thể tạo bản sao và phụ thuộc không cần thiết.

### 11.2. Mẫu phản hồi khác nhau

Bản ghi nguồn giả:

~~~json
{
  "order_id": "DEMO_ORDER",
  "customer_email": "test-user@example.invalid",
  "shipping_address": "DEMO_PRIVATE_ADDRESS",
  "product_group": "BOOKS"
}
~~~

Phản hồi cho báo cáo:

~~~json
{
  "product_group": "BOOKS",
  "order_count": 24
}
~~~

Phản hồi cho đối tác giao có quyền:

~~~json
{
  "order_reference": "DEMO_ORDER",
  "delivery_destination": "DEMO_PRIVATE_ADDRESS"
}
~~~

Ví dụ chỉ minh họa schema và giá trị giả, không chứng minh các recipient thực tế đã được phê duyệt. Đối tác chỉ được nhận **đơn được phân công**, trong thời gian thực hiện nhiệm vụ và theo hợp đồng/chính sách áp dụng.

### 11.3. Masking không tự làm dữ liệu vô danh

- Email che một phần có thể vẫn đủ để suy ra người khi kết hợp thông tin khác.
- Mã token có thể liên kết với bảng ánh xạ.
- Hashing dữ liệu dễ đoán có thể bị đối chiếu.
- Aggregation nhóm nhỏ có thể tái nhận diện.
- Mã hóa cho phép người có khóa đọc bản rõ.

Mức phân loại của bản dẫn xuất phải được **đánh giá lại**, không tự động chuyển thành PUBLIC chỉ vì áp một phép biến đổi.

## 12. Field label trong event, queue và pipeline ETL

Event bus và data pipeline thường làm dữ liệu bị nhân ra ngoài ý định ban đầu.

### 12.1. Event không nên chứa cả entity

Anti-pattern:

~~~json
{
  "event": "OrderCreated",
  "customer": {
    "email": "test-user@example.invalid",
    "shipping_address": "DEMO_ADDRESS",
    "support_notes": "DEMO_PRIVATE_NOTE"
  },
  "order_id": "DEMO_ORDER"
}
~~~

Nếu consumer chỉ cần biết **order_id** và **order_status**, payload chứa toàn bộ customer object là quá mức, dù event đã được mã hóa trên đường truyền.

Bản tối thiểu hơn:

~~~json
{
  "event": "OrderCreated",
  "schema_version": 2,
  "order_id": "DEMO_ORDER",
  "order_status": "CREATED"
}
~~~

Consumer cần thông tin giao sẽ dùng một contract riêng và được xác thực theo nhiệm vụ, thay vì tất cả consumer nhận sẵn thông tin người mua.

### 12.2. Nhãn phải theo dữ liệu qua pipeline

Ví dụ:

~~~mermaid
flowchart LR
    S["Checkout fields"] --> O["Order Service"]
    O --> DB[("Orders DB + field labels")]
    DB --> ETL["ETL: derive delivery_zone"]
    ETL --> DW[("Analytics dataset + reviewed labels")]
    O --> EV["Minimal event schema"]
    EV --> F["Fulfillment consumer"]
    O --> LG["Redacted logs"]
    DB --> BK[("Backup: source-level controls")]
~~~

Những câu hỏi cần kiểm tra:

1. Field nguồn có ID nào và nhãn gì?
2. Pipeline có **copy raw**, **rename**, **join**, **hash**, **aggregate** hay **delete** field?
3. Field đầu ra được phân loại theo rủi ro thực tế chưa?
4. Data owner nào duyệt việc chia sẻ tới đích?
5. Bên nhận có được phép dùng dữ liệu cho purpose mới không?
6. Khi nguồn phải xóa/hạn chế, những tập dẫn xuất nào cần tra soát?

### 12.3. Quy tắc lan truyền nhãn không đơn giản là sao chép

| Biến đổi | Hướng xử lý nhãn |
|---|---|
| Đổi tên field | Giữ ý nghĩa/lineage và ánh xạ nhãn cũ tới field mới |
| Copy raw sang dataset khác | Bảo vệ tương xứng nguồn, kiểm tra purpose và recipient |
| JOIN với bảng khác | Đánh giá kết quả kết hợp, khả năng nhận diện tăng |
| Masking một phần | Không tự hạ mức; đánh giá dữ liệu còn lộ |
| Tổng hợp theo nhóm | Đánh giá nhóm nhỏ, liên kết ngoài và mục đích báo cáo |
| Hash/tokenization | Xem khóa ánh xạ, khả năng đối chiếu và rủi ro còn lại |
| Loại hoàn toàn field | Xem có dữ liệu suy ra tương đương trong output không |
| Sinh embedding/AI feature | Kiểm tra suy luận/tái nhận diện và mục đích xử lý mới |

**Tính toàn vẹn lineage** là điều kiện quan trọng để kiểm chứng quy tắc retention và xóa ở các bản sao/dữ liệu dẫn xuất.

## 13. Gắn nhãn trong log, trace và telemetry

Log thường dùng key/value tương tự field nhưng **không nhất thiết tuân thủ schema nghiệp vụ**. Giá trị nhạy cảm có thể bị đưa vào:

- Request/response body trong middleware.
- Query parameter và URL.
- Exception message hoặc stack trace kèm payload.
- Header chứa token/cookie.
- Log của thư viện phụ thuộc.
- Trace attribute, baggage, event log.
- Build/test log hoặc thông báo lỗi.
- Dead-letter queue và payload retry.

### 13.1. Thiết kế log schema

Thay vì serialize toàn bộ request, định nghĩa **log field allowlist**:

| Log field | Mục đích | Yêu cầu |
|---|---|---|
| trace_id | Đối chiếu luồng yêu cầu | Tránh biến thành định danh cá nhân lưu quá hạn |
| route_template | Tìm endpoint lỗi | Dùng route chuẩn hóa, không lưu path chứa địa chỉ/ID tùy tiện |
| response_status | Phân tích lỗi | Không chứa payload |
| error_code | Phân nhóm sự cố | Không nhúng dữ liệu khách |
| operation_duration | Hiệu năng | Độ chi tiết phù hợp |
| safe_actor_reference | Audit khi cần | Quyền xem và retention riêng |
| raw_request_body | Thường không cần | Không ghi mặc định |
| authentication_token | Không cần | Cấm ghi bản rõ |

Một field được gắn nhãn **AUTHENTICATION_SECRET** phải kích hoạt quy tắc **không log** hoặc ngăn dữ liệu truyền vào logger. Nếu logger nhận một chuỗi đã được ghép sẵn, việc quét key name có thể không nhận ra secret; cần kiểm thử đường lỗi và thư viện.

### 13.2. Phân loại log theo nội dung

Một index có metadata kỹ thuật có thể ít nhạy cảm hơn dữ liệu khách, nhưng nếu chứa PII hoặc token thì phải xử lý theo **nội dung thực tế**. Không coi “log kỹ thuật” là miễn trừ phân loại hoặc retention.

## 14. Field label, retention và xóa dữ liệu

Retention không chỉ gắn cho bảng; có thể có nhiều **mục đích và quy tắc lưu giữ** trong cùng một hệ thống.

### 14.1. Một bảng có nhiều vòng đời

Ví dụ:

- **one_time_code**: cần rất ngắn cho bước xác minh.
- **shipping_address**: cần giao hàng và có thể còn nghĩa vụ liên quan tới giao dịch.
- **order_status**: có thể cần để đối chiếu hoặc báo cáo.
- **derived_zone_aggregate**: có thể có thời hạn riêng sau khi tổng hợp.

Không thể suy ra mọi field có cùng hạn lưu vì cùng một row. Tuy nhiên, triển khai xóa theo field có thể phức tạp; thiết kế dữ liệu cần cân nhắc **tách bảng, tách dịch vụ, nullification, retention tier hoặc mô hình khác** tùy yêu cầu và khả năng công nghệ.

### 14.2. Nhãn retention cần trỏ tới chính sách thực thi

Ví dụ:

~~~yaml
field_id: auth.temporary_code
data_category: AUTHENTICATION_SECRET
sensitivity: HIGHLY_SENSITIVE
purpose_id: ONE_TIME_VERIFICATION
retention_policy_id: RET_EPHEMERAL_CODE
deletion_action: INVALIDATE_AND_REMOVE_WHEN_NO_LONGER_NEEDED
review_state: APPROVED
~~~

Không tự đặt một số giây/ngày cụ thể khi chưa có yêu cầu nghiệp vụ và chính sách. Nhãn **RET_EPHEMERAL_CODE** chỉ có giá trị nếu hệ thống thực thi hết hiệu lực, dọn dữ liệu và có kiểm tra kết quả.

### 14.3. Các bản sao cần được đưa vào vòng đời

Một field có thể hiện diện ở:

- Primary database và bản replica.
- Cache, queue, DLQ và event archive.
- Log, APM và trace store.
- Object storage, export CSV, BI, ETL.
- Notebook, test fixture, staging.
- Backup, snapshot, archive.
- Nhà cung cấp hoặc đối tác đã nhận.
- Prompt, embedding, dataset AI khi có xử lý phù hợp.

Khi cần xóa hoặc hạn chế theo mục đích, phải xem cả **lineage và những nơi thực sự còn dữ liệu**, không kết luận xóa một cột ở database nguồn là đã xóa mọi bản sao.

### 14.4. Backup và restore

Backup thường bảo vệ theo **dataset/hệ thống nguồn** chứ không thể dựa vào một nhãn cấp field để xóa tức thì từng giá trị trong mọi snapshot. Cần:

1. Chính sách giữ backup và giới hạn quyền truy cập/restore.
2. Mã hóa và kiểm soát khóa phù hợp.
3. Danh sách nguồn và phiên bản backup.
4. Quy trình áp lại quyết định xóa/hạn chế khi restore.
5. Bằng chứng kiểm chứng các trường không được tái sử dụng ngoài căn cứ còn hiệu lực.

Không hứa xóa tức thì mọi byte của mọi bản backup nếu kiến trúc chưa hỗ trợ và chưa được xác minh.

## 15. Trường mới, schema evolution và kiểm soát mặc định

Một trong các lỗi nguy hiểm nhất là **field mới xuất hiện nhưng policy chưa biết nó tồn tại**.

### 15.1. Ví dụ thay đổi API

Phiên bản v1:

~~~json
{
  "order_id": "DEMO_ORDER",
  "status": "CREATED"
}
~~~

Phiên bản v2:

~~~json
{
  "order_id": "DEMO_ORDER",
  "status": "CREATED",
  "recipient_phone": "DEMO_PHONE"
}
~~~

Nếu event consumer, serializer hoặc logger **tự động chấp nhận mọi field**, recipient_phone có thể bị chuyển sang hệ thống chưa được phê duyệt. Do vậy, khi schema thêm field:

- Tạo field ID và nhãn dự kiến.
- Xác định mục đích/necessity và consumer nào cần.
- Review classification/recipient và policy.
- Cập nhật contract và migration.
- Kiểm tra log, export, event và dữ liệu dẫn xuất.
- **Không tự xuất field mới** chỉ vì backward compatible về schema.

### 15.2. Fail-safe cho nhãn thiếu

Một quy tắc khả thi:

- **Không rõ field/category:** đánh dấu NEEDS_REVIEW.
- **Không có purpose rule được duyệt:** không cho export/sử dụng mới.
- **Nhãn xung đột:** áp giới hạn tạm thời, chuyển owner review.
- **Không có lineage ở pipeline quan trọng:** không khẳng định dữ liệu đã được giảm nhạy cảm.
- **Không có retention mapping:** chuyển review để quyết định nơi lưu và hành động phù hợp.

Cách default thực tế cần cân bằng an toàn và tính sẵn sàng dịch vụ, nhưng **không được mặc định PUBLIC** chỉ vì thiếu metadata.

### 15.3. Contract test cho schema evolution

~~~text
GIVEN event_schema_v2 adds recipient_phone
WHEN  policy validation executes
THEN  recipient_phone must have a reviewed field label
AND   each consumer must have an approved necessity decision
AND   no unapproved consumer receives the new field
~~~

Không chỉ kiểm tra field có nằm trong schema; phải kiểm tra **field có đúng người nhận và mục đích**.

## 16. Kiểm thử chính sách field label

### 16.1. Kiểm thử API theo purpose

~~~text
GIVEN purpose = OPERATIONS_REPORTING
AND   actor = approved_reporting_service
WHEN  actor queries order data
THEN  result excludes customer_email and raw_shipping_address
AND   only approved aggregates are returned
~~~

### 16.2. Kiểm thử truy cập theo bản ghi

~~~text
GIVEN purpose = PHYSICAL_DELIVERY
AND   delivery_partner is assigned to order_A
WHEN  partner requests shipping_address of order_B
THEN  access is denied
AND   a safe audit event is recorded
~~~

**Nhãn field không thay thế record-level authorization**: địa chỉ được phép cho giao hàng nhưng chỉ với đơn thuộc phạm vi bên nhận.

### 16.3. Kiểm thử masking và đường vòng

~~~text
GIVEN user_role = GENERAL_SUPPORT
WHEN  order details are displayed
THEN  restricted fields are masked or omitted according to policy

GIVEN the same user attempts direct export or raw API access
WHEN  authorization is evaluated
THEN  the underlying restricted fields remain protected
~~~

Kiểm thử cả SQL, BI và file export nếu các đường này tồn tại. Không chấp nhận kết quả **UI đã che** như bằng chứng toàn bộ hệ thống an toàn.

### 16.4. Kiểm thử log và dữ liệu thử

~~~text
GIVEN a test request contains controlled fake PII and secret markers
WHEN  normal and error paths run
THEN  markers do not appear in allowed log sinks and traces

GIVEN a non-production fixture is prepared
WHEN  test data provenance is checked
THEN  no unapproved production personal-data values are included
~~~

Dùng marker giả trong môi trường kiểm soát. Không đưa token hoặc dữ liệu khách production thật vào bài test.

### 16.5. Kiểm thử thay đổi purpose hoặc retention

~~~text
GIVEN a field is needed for ORDER_NOTIFICATION
AND   marketing_purpose.state = NEEDS_REVIEW
WHEN  marketing_job requests customer_email
THEN  the request is denied pending approval

GIVEN a field's approved retention purpose has ended
WHEN  lifecycle processing executes
THEN  cleanup follows the effective policy
AND   copy/restore handling is checked against the deletion decision
~~~

### 16.6. Kiểm thử nhãn chưa được duyệt

~~~text
GIVEN new field risk_indicator has review_state = INFERRED
WHEN  an external integration attempts to export it
THEN  policy denies export or requires the approved review path
AND   the exception is traceable
~~~

Những ví dụ là yêu cầu kiểm thử, **không có nghĩa hệ thống thực đã triển khai** nếu chưa có kết quả chạy và evidence tương ứng.

## 17. Ví dụ xuyên suốt: gắn nhãn trong Order Service

Giả sử ứng dụng có các hệ thống:

- Checkout API thu thông tin đơn.
- Order Service lưu và xử lý.
- Payment Adapter đối chiếu giao dịch.
- Delivery Integration gửi địa điểm giao tới đối tác.
- Analytics tổng hợp doanh thu và số đơn theo vùng.
- Logging/Monitoring ghi sự kiện kỹ thuật.
- Backup và Test Environment có các yêu cầu riêng.

### 17.1. Ma trận field, mục đích và người nhận

| Field | Category | Sensitivity dự kiến | Purpose cần | Người nhận/biểu diễn |
|---|---|---|---|---|
| order_id | ORDER_REFERENCE | INTERNAL, tùy bối cảnh | ORDER_FULFILLMENT | Chỉ đơn trong scope |
| customer_email | PERSONAL_CONTACT | CONFIDENTIAL | ORDER_NOTIFICATION | Dịch vụ thông báo, kênh cần thiết |
| shipping_address | PERSONAL_LOCATION | CONFIDENTIAL hoặc cao hơn | PHYSICAL_DELIVERY | Đối tác được giao, bản rõ khi cần |
| product_group | BUSINESS_OPERATIONAL | INTERNAL | REPORTING | Có thể tổng hợp |
| payment_reference | FINANCIAL_TRANSACTION | Theo tác động | PAYMENT_CONFIRMATION | Payment workload được duyệt |
| support_note | FREE_TEXT | NEEDS_REVIEW | SUPPORT_CASE | Chỉ người xử lý ticket |
| device_token | AUTHENTICATION_SECRET nếu là credential | HIGHLY_SENSITIVE theo rủi ro | AUTHENTICATION | Không vào report hoặc log |
| delivery_zone | DERIVED_LOCATION | Theo khả năng liên kết | OPERATIONS_REPORT | Có thể tổng hợp sau review |

Bảng là **tình huống giả định**, không phải một bảng mức nhạy cảm bắt buộc. Đặc biệt **device_token** cần phân loại theo chức năng thực sự: không phải mọi token cùng quyền hoặc rủi ro.

### 17.2. Luồng không nên xảy ra

Một lập trình viên dùng object **OrderEntity** để:

1. Lưu database.
2. Trả response API.
3. Phát event OrderCreated.
4. Ghi request/response vào log.
5. Tạo báo cáo.

Điều này dẫn tới nhiều đích nhận các field **không cần**. Field labels không cứu được kiến trúc nếu mỗi đường đều serializes mọi thuộc tính.

### 17.3. Thiết kế cải thiện

- **Order persistence:** lưu những field có mục đích cụ thể và hạn giữ xác định.
- **Order summary:** DTO chỉ có mã đơn, trạng thái và trường cần hiển thị.
- **Delivery view:** DTO tách riêng, quyền theo đơn được giao và field allowlist.
- **Event:** schema tối thiểu cho từng consumer.
- **Analytics:** pipeline dẫn xuất vùng/tổng hợp trong ranh giới có quyền; không cấp BI quyền đọc bản rõ không cần.
- **Log:** schema kỹ thuật được phép, redaction, TTL và quyền.
- **Test:** synthetic data, không dùng snapshot production mặc định.
- **Backup:** bảo vệ tương xứng nguồn, kiểm soát restore và các quyết định xóa.

### 17.4. Câu hỏi review thiết kế

1. Có field nào thiếu data category hoặc sensitivity?
2. Có field nào được thu nhưng không có purpose hiện hành?
3. Có trường nào không cần cho một consumer vẫn nằm trong payload?
4. Có cách nào khiến BI/SQL đọc được trường ngoài quyền?
5. Có field nào ghi ở log hoặc đưa sang test?
6. Nhãn của trường dẫn xuất có được đánh giá?
7. Retention có áp theo loại dữ liệu và mục đích thực tế?
8. Nếu thêm field mới, quy trình release có chặn export ngoài review?
9. Khi một chủ thể yêu cầu xử lý dữ liệu theo chính sách, có truy được lineage và nơi lưu?
10. Có bằng chứng kiểm thử **mỗi quy tắc quan trọng** chưa?

## 18. Lỗi phổ biến khi gắn nhãn trên field

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ gắn nhãn bảng | Không biết field nào cần che hoặc loại khỏi từng mục đích | Gắn nhãn cấp field bên cạnh bảo vệ dataset |
| Chỉ phân loại theo tên cột | Bỏ sót nội dung tự do, token hoặc định danh gián tiếp | Kết hợp schema, dữ liệu mẫu, owner và ngữ cảnh |
| Dùng cờ **is_sensitive** cho mọi thứ | Không mô tả category, purpose, recipient và retention | Taxonomy đa chiều, rule theo tác vụ |
| Gắn PUBLIC cho field không có nhãn | Có thể xuất dữ liệu mới chưa được review | Mặc định an toàn, trạng thái NEEDS_REVIEW |
| Gán necessity giống nhau ở mọi purpose | Báo cáo nhận địa chỉ/email dù không cần | Rule theo purpose, operation, recipient |
| Copy nhãn nguồn sang kết quả mà không review | Bỏ sót thay đổi rủi ro khi JOIN hoặc tổng hợp | Đánh giá derived dataset và lineage |
| Hạ nhãn khi dữ liệu được mã hóa | Bản rõ vẫn có thể được giải mã | Classification theo nội dung và bối cảnh |
| Masking UI nhưng API trả raw | Bỏ qua kiểm soát qua SQL/export/BI | Enforcement tại server và tầng dữ liệu |
| Metadata không nối policy | Nhãn đẹp nhưng không bảo vệ | Kiểm thử quyết định từ catalog/policy engine |
| Tin annotation mà không kiểm tra serializer | Trường nhạy cảm có thể xuất qua đường khác | Contract tests, kiểm soát schema và raw query |
| Không gắn nhãn JSON nested/array | Bỏ sót trường bên trong object | Dùng schema path, inheritance và review |
| Không xem trường FREE_TEXT | PII hoặc secret có thể xuất hiện bất ngờ | DLP phù hợp, hạn chế thu và redaction |
| Không quản lý thay đổi nhãn | Có thể hạ mức trái phép | Phê duyệt, version, audit và trigger |
| Không kiểm kê log/queue/test | Dữ liệu nhạy cảm vẫn được nhân ra ngoài | Data map vòng đời và chính sách theo đích |
| Cho rằng nhãn retention tự xóa | Dữ liệu quá hạn vẫn tồn tại | Job, cảnh báo lỗi, bằng chứng và restore policy |
| Ghi giá trị khách vào metadata | Tạo một bản sao dữ liệu mới | Ghi asset ID và policy reference, không ghi bản rõ |

## 19. Bài tập thực hành: gắn nhãn và kiểm soát field

Một dịch vụ đặt hàng có schema:

~~~text
orders(
  order_id,
  customer_email,
  customer_phone,
  shipping_address,
  payment_reference,
  product_group,
  order_status,
  created_at,
  support_note
)
~~~

Có bốn consumer:

- **Delivery Partner:** giao đơn được phân công.
- **Reporting Service:** báo cáo số đơn theo sản phẩm/kỳ.
- **Support Agent:** xử lý ticket thuộc phạm vi được giao.
- **Logging Service:** nhận sự kiện chẩn đoán.

Nhóm phát triển định gửi **toàn bộ OrderEntity** vào mọi response/event để giảm công viết DTO.

### 19.1. Yêu cầu

1. Tạo field inventory và nhãn **data_category, sensitivity, owner, purpose, necessity** cho ít nhất tám trường.
2. Xác định trường nào mỗi consumer cần theo từng tác vụ; ghi **REQUIRED / CONDITIONAL / NOT_NECESSARY**.
3. Thiết kế nhãn/kiểm soát cho **support_note**, vì đây là trường nội dung tự do.
4. Mô tả hai trường hợp mức bảo vệ cần phụ thuộc **record scope** hoặc **nội dung giá trị**.
5. Viết metadata YAML cho **shipping_address** hoặc **customer_email**.
6. Tạo hai DTO đầu ra hoặc event contract khác nhau.
7. Nêu cách ngăn **direct SQL và export** vượt qua masking ở API.
8. Thiết kế ba test: purpose-based projection, đối tác đọc sai đơn và log chứa dữ liệu nhạy cảm.
9. Mô tả cách đánh giá lại nhãn khi thêm field **device_location_history**.
10. Nêu nơi nào có bản sao cần xem khi xóa dữ liệu theo chính sách.

### 19.2. Hướng giải tham khảo

| Consumer | Field có thể cần | Field không nên chuyển theo nhiệm vụ đã nêu |
|---|---|---|
| Delivery Partner | order_id, shipping_address, kênh liên hệ có điều kiện | payment_reference, support_note, lịch sử đơn |
| Reporting Service | product_group, kỳ, order_count hoặc các trường tổng hợp cần thiết | customer_email, customer_phone, shipping_address raw |
| Support Agent | order_id, status, phần thông tin liên quan ticket và quyền | Dữ liệu giao dịch/nhạy cảm không liên quan |
| Logging Service | route, mã lỗi, thời điểm, trace ID phù hợp | Email, điện thoại, địa chỉ, raw body, token |

**support_note:** gắn **FREE_TEXT/POTENTIALLY_SENSITIVE**, hạn chế người nhập và người đọc, có thể cần redaction/DLP và quy trình xử lý nội dung ngoài dự kiến. Không tự coi chuỗi không được scanner phát hiện là không có dữ liệu cá nhân.

**Bản ghi:** một đối tác có thể đọc **shipping_address** của đơn A được giao, nhưng phải bị từ chối với đơn B. **Nội dung:** một support_note có thể chỉ là “giao trước 18h” hoặc chứa thông tin nhạy cảm vượt thiết kế; cần kiểm soát phù hợp trường hợp.

**Thêm device_location_history:** đây là thay đổi có thể tăng tác động riêng tư và khả năng suy luận hành vi; phải đánh giá mục đích, necessity, phân loại, thời hạn và người nhận trước khi triển khai. Không mặc định thêm vào event/report.

**Xóa:** kiểm tra database, cache, queue, event, log, BI, export, staging, backup và đối tác có bản sao theo data map.

### 19.3. Kiểm thử mẫu

~~~text
GIVEN purpose = OPERATIONS_REPORTING
WHEN  report is generated
THEN  output contains aggregates
AND   excludes raw customer contact and shipping address

GIVEN delivery_partner is assigned to order_A
WHEN  delivery_partner reads order_B.shipping_address
THEN  access is denied

GIVEN a test order contains controlled fake contact markers
WHEN  normal and exception logging runs
THEN  markers do not appear in allowed log sinks
~~~

Bài tập hoàn thành khi học viên chỉ ra **đường thực thi** và **bằng chứng kiểm thử** cho từng nhãn, không chỉ điền một bảng category.

## 20. Checklist triển khai field-level labeling

- [ ] Có danh sách field với ID ổn định, schema path, owner và nguồn.
- [ ] Phân biệt data category, sensitivity, purpose, necessity và retention.
- [ ] Có chính sách cho field nested, array, content tự do và dữ liệu dẫn xuất.
- [ ] Nhãn tự động có trạng thái/chứng cứ; thiếu hoặc xung đột nhãn được xử lý an toàn.
- [ ] Có review theo dữ liệu thực tế và tác động, không dựa duy nhất vào tên cột.
- [ ] Từng field có rule theo purpose, actor, operation, record scope, recipient và điều kiện.
- [ ] Data minimization ưu tiên **không thu/không xuất** field không cần.
- [ ] Masking, redaction và derived representation được lựa chọn theo nhu cầu thực tế.
- [ ] API, DTO, event schema và BI có projection/allowlist, không serialize entity toàn phần.
- [ ] SQL, batch, export và tài khoản dịch vụ không được bỏ qua policy.
- [ ] Log, trace, error response và queue không giữ dữ liệu nhạy cảm ngoài mục đích.
- [ ] Các bản sao, backup, test và dữ liệu AI được đưa vào data map/lineage.
- [ ] Nhãn retention dẫn tới chính sách và cơ chế xóa có kiểm chứng.
- [ ] Có policy version, lịch sử thay đổi và phê duyệt khi hạ nhãn/mở rộng chia sẻ.
- [ ] Schema evolution kích hoạt review trước khi field mới được xuất.
- [ ] Có kiểm thử allow/deny, masking, dữ liệu thừa, sai phạm vi bản ghi và đường vòng.
- [ ] Có bằng chứng triển khai và người chịu trách nhiệm đối với mỗi rule quan trọng.

**Ghi nhớ:** **Label trên field** giúp mô tả chính xác **thành phần dữ liệu nào cần bảo vệ, vì sao, với mục đích và người nhận nào**. Hiệu quả thật đến từ việc kết hợp nhãn với **classification, minimization, authorization, masking, data contract, retention, xóa và lineage** xuyên suốt các luồng dữ liệu. Một nhãn không ngăn dữ liệu bị lộ nếu hệ thống vẫn thu, serialize, log hoặc export trường đó ngoài phạm vi đã được phê duyệt.
