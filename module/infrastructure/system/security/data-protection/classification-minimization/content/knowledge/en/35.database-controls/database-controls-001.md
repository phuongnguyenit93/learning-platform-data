# Schema classification – Phân loại dữ liệu ngay trong cấu trúc Database

**Schema classification** là quá trình xác định, mô tả, gắn nhãn, phê duyệt và duy trì **loại dữ liệu, mức độ nhạy cảm và ràng buộc xử lý** của những thành phần cấu trúc cơ sở dữ liệu: database, schema/namespace, bảng, cột, document field, JSON path, view, kết quả truy vấn và các bản dẫn xuất. Mục tiêu không chỉ để biết cột nào là email, mà còn để **chọn đúng dữ liệu cần thu, cấp quyền cho đúng người và mục đích, giảm dữ liệu khi query/export, bảo vệ bản sao, áp retention và ngăn dữ liệu đã xóa quay lại sau restore**.

Ví dụ, database của hệ thống giao hàng có bảng orders với order_status và sku_code thuộc thông tin vận hành, contact_phone và delivery_address là thông tin liên hệ, còn identity_document_ref tham chiếu đến giấy tờ xác minh cần bảo vệ cao. Nếu database chỉ được gắn nhãn INTERNAL vì phần lớn bảng là đơn hàng, một truy vấn SELECT * hoặc bản sao sang QA có thể đưa thông tin nhạy cảm cho người không cần biết. Ngược lại, nếu dữ liệu nguồn vẫn có identityDocument trong bảng nhưng ứng dụng **chỉ che cột khi render UI**, không thể xem database hoặc backup đã trở thành dữ liệu mức thấp.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Database**, bài này liên kết **data inventory, phân loại, gắn nhãn, mục đích sử dụng, giới hạn phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu, log, bản sao và dữ liệu kiểm thử**. Schema classification là một **hợp đồng dữ liệu có version**, làm đầu vào cho kiểm soát kỹ thuật và các quyết định của data owner, không phải bảng ghi chú tĩnh.

> **Nguyên tắc trung tâm:** nhãn phân loại phải dựa trên **ý nghĩa và dữ liệu thực có thể truy cập**, không chỉ tên cột, kiểu SQL, chú thích hoặc một detector. Với dữ liệu chưa biết, **không tự gán PUBLIC**. Mỗi quyết định cần có **nguồn gốc, phạm vi, version, owner, purpose, trạng thái kiểm chứng và đường thực thi**; khi schema hoặc nội dung đổi thì kiểm soát phải được đánh giá lại.

## 1. Vì sao phải phân loại ở mức schema?

Chỉ phân loại ở cấp database hoặc service thường **quá thô**. Một bảng có thể chứa cả dữ liệu phục vụ nhiều mục đích, từ trạng thái đơn hàng đến địa chỉ cá nhân và dữ liệu đã đưa vào free text. Mức schema/column giúp xác định **field nào cần cho từng operation**, không phải trao nguyên object hoặc full dump.

| Tình huống | Phân loại schema không đầy đủ | Rủi ro |
| --- | --- | --- |
| SELECT * FROM customers cho dashboard | Không phân biệt phone/address với status | Dashboard/BI có nhiều dữ liệu hơn cần. |
| Field mới identityNumber được thêm vào DTO | Migration chỉ thêm VARCHAR | CDC, API, log, backup nhận dữ liệu nhạy cảm mà không cập nhật policy. |
| notes thuộc VARCHAR/TEXT | Coi TEXT là INTERNAL vì không có tên PII | Khách hàng nhập email, hồ sơ, secret vào free text. |
| JSON payload có nested customer.contact | Chỉ kiểm tra tên cột payload | Nested fields không được inventory/masking. |
| View đã che dữ liệu | Coi raw table đã giảm phân loại | DB role có thể đọc raw table trực tiếp. |
| Một cột được mã hóa | Gắn PUBLIC vì ciphertext | Principal có decrypt có thể thấy nội dung thật. |
| Analytics join ba bảng | Dùng nhãn thấp nhất của mỗi bảng | Suy luận/liên kết hành vi cá nhân. |
| Replication và backup | Nhãn chỉ ở database chính | Bản copy chứa raw data với quyền khác. |
| Record đã xóa ở SoR | Không theo dõi lịch sử trong snapshots/log | Restore làm dữ liệu xuất hiện trở lại. |

**Phân loại không thay authorization.** Biết cột CONFIDENTIAL chỉ có ý nghĩa vận hành khi API, SQL roles, views, export jobs, ETL, backup và quyền quản trị được thiết kế tương ứng.

## 2. Phân biệt schema metadata, dữ liệu thật và decision

Ba lớp không nên trộn lẫn:

1. **Schema metadata:** tên column, SQL type, nullable, default, foreign key, index, constraint, comment và nơi sử dụng.
2. **Data/content evidence:** những giá trị thực có trong rows, nested JSON, documents, free text, lịch sử hoặc phiên bản dẫn xuất.
3. **Classification decision:** data category, sensitivity, owner, allowed purpose/recipient, handling restrictions, record class và approval/evidence.

Ví dụ một cột có tên account_ref và kiểu TEXT: chỉ từ metadata chưa biết liệu đó là ID ngẫu nhiên không thể tra hay khóa tra được hồ sơ cá nhân. Nếu account_ref được join với customer_profile theo quyền của người đọc, nó có thể là **linkable personal identifier**; không nên tự coi vô hại.

| Nguồn thông tin | Dùng để làm gì | Không đủ để kết luận |
| --- | --- | --- |
| information_schema | Liệt kê bảng/cột/kiểu/defaults theo quyền hiện có | Không cho biết mọi bản ghi thuộc loại dữ liệu gì. |
| Column comment | Truyền đạt mục đích/classification hint | Không đảm bảo comment đúng, đầy đủ hoặc enforced. |
| ERD/foreign keys | Tìm đường join và mức liên kết | Không thể hiện mọi join logic ở ứng dụng/ETL. |
| Data contract | Phạm vi field và semantic dùng tại API/event | Không đảm bảo producer chưa gửi unknown fields. |
| Content detector | Tìm một số pattern PII/secrets | False negatives, sampling và unsupported formats. |
| Data owner decision | Xác nhận ý nghĩa/mục đích/retention | Vẫn cần đối chiếu nội dung và effective controls. |
| Runtime authorization test | Kiểm chứng một principal/action cụ thể | Không chứng minh mọi đường bypass không tồn tại. |

## 3. Taxonomy: loại dữ liệu không giống mức nhạy cảm

**Data category** trả lời “đây là dữ liệu gì?”, còn **classification level** trả lời “cần mức bảo vệ thế nào?”. Một nhãn duy nhất không nhất thiết mô tả đúng tenant, purpose hoặc nghĩa vụ retention.

### Ví dụ category

| Category | Ví dụ field | Ngữ cảnh đáng xem |
| --- | --- | --- |
| **CONTACT** | email, mobilePhone, alternateContact | Có thể liên hệ tới cá nhân. |
| **LOCATION** | deliveryAddress, gpsCoordinates | Địa chỉ hoặc vị trí có thể nhạy cảm theo bối cảnh. |
| **IDENTITY** | identityNumber, documentImageRef | Định danh và tài liệu xác minh. |
| **PAYMENT** | paymentInstrumentRef, billingAddress | Không log/xuất dư; có policy riêng. |
| **AUTH_SECRET** | apiKey, resetToken, authSession | Credential, thường cần xử lý chuyên biệt. |
| **BUSINESS_INTERNAL** | discountPolicy, internalCost | Bí mật thương mại, không nhất thiết PII. |
| **OPERATIONAL** | retryCount, inventoryState | Có thể ít nhạy cảm nếu không link cá nhân. |
| **FREE_TEXT** | supportMessage, internalNote | Có thể chứa nhiều loại dữ liệu chưa dự kiến. |
| **DEVICE_OR_NETWORK** | ipAddress, deviceId, fingerprint | Có thể liên kết hoặc suy diễn hành vi. |
| **DERIVED_FEATURE** | segmentScore, modelEmbedding | Có thể biểu lộ/cho phép suy luận thông tin cá nhân. |

### Thang nhãn minh họa

Giả sử tổ chức dùng **PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED**. Đây chỉ là **ví dụ nội bộ**, không phải tiêu chuẩn áp dụng cho tất cả nơi.

| Level | Ví dụ minh họa | Xử lý gợi ý |
| --- | --- | --- |
| **PUBLIC** | Public product category đã qua duyệt xuất bản | Chỉ public scope, vẫn quản trị integrity. |
| **INTERNAL** | Operational codes không công khai | Chỉ workforce/service roles hợp lệ. |
| **CONFIDENTIAL** | Contact, deliveryAddress, một số transaction data | Field/record access, purpose-based export và logging minimization. |
| **RESTRICTED** | Identity documents hoặc privileged secrets | Hạn quyền chặt, scoped decrypt/export, purpose review. |

Một database có thể chứa dữ liệu **CONFIDENTIAL nhưng có residency restriction riêng**, hoặc dữ liệu **INTERNAL thuộc một legal hold**. Không suy legal basis, allowed region hoặc số ngày retention từ một thang nhãn.

## 4. Các cấp phân loại: database, namespace, table, column, row, JSON path

Tùy workload và DB engine, classification cần thiết ở nhiều cấp:

| Cấp | Ví dụ | Hạn chế |
| --- | --- | --- |
| **DB instance/cluster** | Commerce production database | Cấp bảo vệ chung bảo thủ, quá rộng cho consumer cụ thể. |
| **SQL schema/namespace** | customer_core, reporting, archive | Nhóm tables; không bảo đảm cùng loại dữ liệu trong mọi bảng. |
| **Table/collection** | customer_profile, support_ticket | Có thể chứa nhiều mức khác nhau theo column/row. |
| **Column/field** | contact_phone, status, identity_doc_ref | Free text/JSON có thể chứa dữ liệu ngoài semantic đã khai báo. |
| **JSON path/nested field** | profile.contacts.secondaryEmail | Paths biến đổi, arrays/dynamic keys gây khó kiểm kê. |
| **Row/record** | Ticket của một người có giấy tờ nhạy cảm | Cần record-scoped policy và ownership/tenant conditions. |
| **Cell/value** | Một value trong free text chứa token | Thường detector chỉ có evidence theo content; khó enforce tại SQL thuần. |
| **View/materialized view** | customer_support_projection | Nhãn phụ thuộc projection, joins, filters và khả năng suy luận. |
| **Query result/export** | CSV từ analytics | Dataset mới có purpose/recipient/retention và classification riêng. |
| **Snapshot/backup/replica** | Full DB backup từ tháng trước | Có thể giữ dữ liệu lịch sử và nhãn trước thay đổi. |

**Scope phân loại khác scope cấp quyền.** Ví dụ metadata của một cột RESTRICTED có thể khiến **toàn database snapshot phải được bảo vệ ở mức cao** nếu bản snapshot có thể restore toàn bộ dữ liệu, nhưng API READ của một view chỉ lấy order.status có thể được cấp theo điều kiện khác nếu không lộ raw fields.

### Schema không chỉ là SQL DDL

Trong NoSQL/document DB, schema có thể nằm trong **JSON Schema, collection validators, application DTO, event contract hoặc tự suy từ dữ liệu thực**. Thiếu DDL cố định không phải lý do miễn classification.

## 5. Phân loại nhiều chiều và nguyên tắc hợp thành

Một hệ thống có thể dùng thang confidentiality tuyến tính cho mức bảo vệ, nhưng giữ **purpose, tenant, record class, export restriction, residency, hold và retention** như những chiều độc lập.

~~~text
columnClassification = {
  columnRef: "customer_profile.contact_phone",
  dataCategoryRefs: ["CONTACT"],
  confidentiality: "CONFIDENTIAL",
  allowedPurposeRefs: ["ORDER_FULFILLMENT", "CUSTOMER_SUPPORT"],
  permittedRecipientRefs: ["APPROVED_SHIPPING_SERVICE"],
  tenantScopeRequired: true,
  exportPolicyRef: "SCOPED_CONTACT_EXPORT",
  recordClassRef: "CUSTOMER_CONTACT_DATA",
  retentionPolicyRef: "CONTACT_RETENTION"
}
~~~

### Mức bảo vệ của bảng hỗn hợp

Với một chiều sensitivity tuyến tính và bảng chưa tách dữ liệu, có thể dùng:

\[
L_{\text{table}} = \max \{L_{\text{columns và contents có thể đọc}}\}
\]

Điều này **không có nghĩa toàn bộ cột đều thuộc loại RESTRICTED**. Nó chỉ nói rằng role có thể SELECT toàn bảng hoặc restore toàn snapshot phải được bảo vệ theo scope cao nhất trong đó.

### Các ràng buộc có thể xung đột

Nếu dữ liệu từ nguồn A chỉ được xử lý trong region X và nguồn B chỉ được xử lý trong region Y, một bảng join cả hai có thể **không có đích hợp lệ**. Không giải quyết bằng cách gắn một nhãn “nhạy cảm hơn”. Phải **giảm dữ liệu, tách bảng, thay cách join hoặc không thực hiện** thao tác đó.

### Không lấy giá trị trung bình

Một bảng triệu rows có một cột identityDocument RESTRICTED vẫn không được xem INTERNAL chỉ vì 99% field là order status. Khi có dữ liệu ít nhạy hơn được trích xuất, **output subset** có thể được đánh giá riêng sau khi xác minh không chứa raw/history/hidden fields ngoài scope.

## 6. Data inventory và schema graph

Kiểm kê cần nối **source data → schema/field → query/processing → output/copy → người nhận**. Không chỉ dừng ở ERD.

~~~mermaid
flowchart TD
  A["Data owner, approved purpose, record classes"] --> REG["Trusted classification registry"]
  DB["Source DB and schema versions"] --> CAT["Metadata inventory / data catalog"]
  DB --> DISC["Scoped content discovery"]
  REG --> DEC["Classification decision engine"]
  CAT --> DEC
  DISC --> DEC
  DEC --> GOV["Field/row access + purpose and tenant policy"]
  GOV --> API["API, ORM and query services"]
  GOV --> VIEW["Views, stored procedures, query results"]
  DB --> CDC["CDC / stream / ETL"]
  CDC --> OUT["Warehouse, SaaS, exported files"]
  DB --> BK["Snapshot, backup, replica, restore"]
  DEC --> LINE["Copy lineage and policy propagation"]
  OUT --> LINE
  BK --> LINE
  API --> LINE
  LINE --> LIFE["Retention, correction, deletion and verification"]
~~~

### Thành phần metadata nên được đăng ký

- **DB/instance ref, schema/namespace, object/column identity và version**.
- **Data owner, business meaning, approved purposes và affected record classes**.
- **Data category, sensitivity, tenant/subject scope, key/identifier semantics**.
- **Source/decision provenance, classifier version, coverage và timestamp**.
- **Consumers: views, jobs, CDC connectors, APIs, dashboards, exports, backups**.
- **Effective access policies, masking/encryption, retention/hold refs và copies**.

### Không ghi raw PII vào catalog

Catalog là **control plane metadata**, có thể cần thiết nhưng vẫn có khả năng liên kết dữ liệu. Dùng opaque assetRef, fieldRef và evidenceRef; không lưu hàng mẫu có email/phone, private key hoặc full raw JSON trong mô tả classification.

## 7. Tình huống minh họa: schema thương mại điện tử

Xét một schema logic (tên trường minh họa) có bảng:

~~~sql
CREATE TABLE customer_profile (
    tenant_ref          text NOT NULL,
    customer_ref        text NOT NULL,
    display_name        text,
    contact_email       text,
    contact_phone       text,
    delivery_address    jsonb,
    preferences         jsonb,
    account_state       text NOT NULL,
    PRIMARY KEY (tenant_ref, customer_ref)
);

CREATE TABLE orders (
    tenant_ref          text NOT NULL,
    order_ref           text NOT NULL,
    customer_ref        text NOT NULL,
    status              text NOT NULL,
    sku_code            text,
    support_note        text,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE identity_verification (
    tenant_ref          text NOT NULL,
    customer_ref        text NOT NULL,
    document_ref        text NOT NULL,
    verification_state  text NOT NULL
);
~~~

Đây là **mô hình phục vụ học tập**, chưa thể hiện đầy đủ foreign keys, unique constraints, concurrency, indexes hoặc tất cả yêu cầu thiết kế multi-tenant. Không dùng trực tiếp như schema production đã được harden.

### Ví dụ phân loại field

| Object.field | Data category | Nhãn minh họa | Ghi chú |
| --- | --- | --- | --- |
| customer_profile.tenant_ref | TENANT_IDENTIFIER | INTERNAL/CONFIDENTIAL theo bối cảnh | Bắt buộc lọc tenant, có thể link các records. |
| customer_profile.customer_ref | LINKABLE_IDENTIFIER | CONFIDENTIAL khi có thể tra hồ sơ | Không suy opaque là anonymous. |
| customer_profile.display_name | PERSONAL_NAME | CONFIDENTIAL | Chỉ cần cho một số mục đích. |
| customer_profile.contact_email | CONTACT | CONFIDENTIAL | Không log raw, hạn export. |
| customer_profile.contact_phone | CONTACT | CONFIDENTIAL | Tùy use case có relay/ref thay raw. |
| customer_profile.delivery_address | LOCATION + FREE_FORM_JSON | CONFIDENTIAL | Nested fields cần kiểm kê và protection. |
| customer_profile.preferences | PREFERENCES/UNKNOWN_DYNAMIC | Cần content/risk review | Có thể chứa địa chỉ hoặc note bất ngờ. |
| customer_profile.account_state | OPERATIONAL + LINKABLE | INTERNAL hoặc cao hơn theo context | Đừng tách khỏi tenant/record permissions. |
| orders.status | OPERATIONAL | INTERNAL | Không đủ để hạ cả bảng orders. |
| orders.sku_code | BUSINESS_OPERATIONAL | INTERNAL | Khi join có thể thể hiện hành vi mua sắm. |
| orders.support_note | FREE_TEXT | CONFIDENTIAL/RESTRICTED tùy nội dung | Có thể chứa PII/secret do người nhập. |
| identity_verification.document_ref | ID_DOCUMENT_LINK | RESTRICTED theo scope | Reference có thể mở tài liệu nhạy cảm. |

**Một cột document_ref không chứa pixels của giấy tờ** nhưng nếu là locator có thể truy xuất tài liệu, access policy của cột và endpoint dereference vẫn quan trọng. Không dùng “chỉ là reference” để cấp quyền bulk export tự do.

## 8. Cột không có tên nhạy cảm vẫn có thể chứa dữ liệu nhạy cảm

Một số tên field gây hiểu lầm:

| Tên được coi là vô hại | Nội dung có thể thực chứa | Cách xử lý |
| --- | --- | --- |
| message | Họ tên, số ID, phone, triệu chứng, secrets | Label FREE_TEXT, scan theo context và hạn chế output. |
| metadata | JSON kèm email, IP, auth context | Nested path inventory và schema validation. |
| payload | Serialized customer object | Ngăn unknown fields qua ingestion contract. |
| error | Upstream response/exception có token | Error code và safe metadata, không raw dump. |
| notes | Địa chỉ hoặc thông tin gia đình | Purpose/recipient review và retention. |
| raw_event | Before/after images từ CDC | Có thể phản chiếu toàn bảng. |
| blob | Tệp PDF/ảnh/cấu trúc khác | Object classification + parser coverage. |
| fingerprint | Thông tin thiết bị liên kết người dùng | Device category và inference risk. |
| feature_vector | Embeddings/model features | Có thể link hoặc suy luận dữ liệu nguồn. |

### Dữ liệu lịch sử

Column hiện tại có thể chứa các rows mới không nhạy cảm, nhưng **backup, audit history, CDC log hoặc partition cũ** vẫn mang values trước khi classification policy được cập nhật. Với schema changes, phải xét **effective content tại từng thời điểm và các bản dẫn xuất**, không chỉ DDL hiện tại.

## 9. Phân loại JSON, XML, arrays và nested structures

Nhiều hệ thống dùng JSONB/JSON columns hoặc document-oriented DB để chứa thông tin mở rộng. Một column name payload chứa **schema động** không làm mất yêu cầu phân loại.

~~~json
{
  "orderRef": "order-opaque-17",
  "shipping": {
    "regionCode": "R01",
    "receiver": {
      "contactPhone": "synthetic-phone-example",
      "fullAddress": "synthetic-address-example"
    }
  },
  "support": {
    "messages": [
      {"category": "REQUEST_UPDATE", "text": "sample free text"}
    ]
  }
}
~~~

### Path-based classification

| JSON path | Nội dung | Decision |
| --- | --- | --- |
| $.orderRef | Order reference | Linkable identifier nếu truy ngược được. |
| $.shipping.regionCode | Địa bàn dạng vùng | Cần xét precision và context. |
| $.shipping.receiver.contactPhone | Contact | CONFIDENTIAL theo ví dụ. |
| $.shipping.receiver.fullAddress | Delivery location | CONFIDENTIAL theo ví dụ. |
| $.support.messages[*].text | Free text | REVIEW/CONFIDENTIAL hoặc cao hơn theo content. |

### Vấn đề dynamic keys

Một client có thể thêm $.shipping.receiver.identityNumber dù schema trước đó không có. **Không thể chỉ phân loại các paths đã biết và cho unknown paths qua tự động**. Data contract nên **reject/quarantine hoặc strip unknown fields theo thiết kế được duyệt**; scanner cần tính tới arrays, embedded objects, polymorphic values và format/version.

### XML/LOB và tệp đính kèm

XML có elements/attributes, embedded documents và namespaces. LOB/BLOB có thể chứa ảnh/PDF hoặc serialized objects. Nếu DB classifier không đọc được nội dung, ghi **UNSUPPORTED/DECRYPT_UNAVAILABLE**, kế thừa protection floor của source và yêu cầu review; không mặc định column BLOB là INTERNAL.

## 10. Data discovery và schema profiling có kiểm soát

Một công cụ discovery có thể **đọc metadata, kiểm tra mẫu dữ liệu, thống kê sự xuất hiện pattern hoặc đánh giá document content**. Việc phân loại cần độ bao phủ và giới hạn; không được tự mở rộng quyền SELECT mọi bảng để scanner hoạt động.

### Các lớp evidence

| Phương pháp | Phát hiện tốt | Giới hạn |
| --- | --- | --- |
| **Metadata inspection** | Tên/kiểu cột, comments, FK, schema/version | Không thấy giá trị thực hoặc dữ liệu trong JSON. |
| **Contract-driven labels** | Field semantics được data owner phê duyệt | Dữ liệu ngoài contract vẫn có thể xuất hiện. |
| **Content detectors** | Các mẫu định danh, contact, secrets | False positives/negatives, format biến thể. |
| **Safe statistical profiling** | NULL ratio, length distribution, format count | Aggregate vẫn có thể nhạy cảm nếu nhóm nhỏ. |
| **Sample-based scan** | Đánh giá nhanh patterns trong subset | Không chứng minh toàn bộ dữ liệu không chứa PII. |
| **Full scoped scan** | Bao phủ các rows/fields theo plan | Tài nguyên/latency/quyền và unsupported values. |
| **Application lineage** | Object-to-field business meaning | Không chắc mọi downstream copy được đăng ký. |
| **Manual owner review** | Căn cứ use case/retention/recipient | Không tự kiểm chứng actual content và runtime access. |

### Trạng thái quét

**NOT_STARTED, IN_PROGRESS, COMPLETE_WITH_FINDINGS, COMPLETE_NO_FINDINGS_WITH_COVERAGE, PARTIAL_COVERAGE, UNSUPPORTED_FORMAT, DECRYPT_UNAVAILABLE, SCAN_FAILED, RESULT_STALE** cần được diễn đạt riêng. “Không có finding” chỉ có nghĩa detector không tìm thấy theo phạm vi đọc được và bộ luật hiện tại.

### Độ nhạy của hoạt động kiểm tra

Profiler có thể tăng I/O, lock pressure, query contention hoặc chi phí trên cloud DB. Chọn **read-only role, projection, sampling có chủ đích, rate limits, query timeout, replica phù hợp và vùng xử lý hợp lệ**. Nếu scanner xuất raw rows vào log, bucket hoặc vendor, nó tạo ra **một bản sao dữ liệu mới** cần chính sách riêng.

### Cách truyền kết quả mà không chứa PII

Thay vì lưu “samplePhone=...”, ghi **categoryRef=CONTACT, detectorRef, countBucket, confidenceBand, coverageRef, observedAt và evidenceRef**. Nếu reviewer cần xem ví dụ thực, sử dụng đường truy cập có quyền, purpose và audit; không thêm plaintext vào catalog.

## 11. Phân loại dựa trên schema contract, không chỉ SQL type

**Tên field + type** cung cấp gợi ý, nhưng không đủ xác định dữ liệu có liên quan cá nhân hay có thể dùng như credential.

| Type/shape | Ngữ nghĩa khả dĩ | Rủi ro suy đoán |
| --- | --- | --- |
| VARCHAR(255) | Email, customerRef, enum, secret | Một type có nhiều category. |
| INTEGER | Age, retry count, internalId | INT vẫn có thể là dữ liệu cá nhân/linkable. |
| UUID | EventRef, customerRef, tenantRef | UUID không tự là anonymous. |
| JSONB | Profile, config, payload | Nested PII và secret động. |
| TIMESTAMP | Thời điểm hệ thống hoặc hành vi cá nhân | Link với actor/event có thể nhạy cảm. |
| BYTEA/BLOB | Encoded document, encrypted token, binary media | Không tự đoán theo định dạng. |
| DECIMAL | Giá bán, thu nhập, thanh toán | Business context quyết định handling. |
| ARRAY | Tags, contact list, role claims | Có thể chứa data categories khác nhau. |

### Data contract là gì?

Một **data contract** xác định field name/type, business meaning, allowed values, producer, consumer, mục đích được phép, category/label, null semantics, retention và version/compatibility rules. Contract cũng nêu **những field không được thu**, không chỉ những field đã có.

### Đổi type không làm giảm nhạy cảm

Mã hóa email thành BYTEA, map phone thành BIGINT hoặc chuyển địa chỉ sang JSON không làm dữ liệu mất tính nhạy cảm. Cần xét **khả năng giải mã/đọc, liên kết qua keys và quyền của người nhận**.

## 12. Column và table labels: kế thừa, nâng cấp, hạ cấp

**Một table có nhiều columns** nên lưu chi tiết classification từng scope, nhưng quyền đọc toàn bảng, full backup hoặc bulk export phải xét mức cao nhất và ràng buộc hợp thành.

### Ví dụ

~~~text
table: orders
  status                 INTERNAL
  sku_code               INTERNAL
  customer_ref           CONFIDENTIAL / LINKABLE_IDENTIFIER
  support_note           CONFIDENTIAL / FREE_TEXT
  verification_doc_ref   RESTRICTED / ID_DOCUMENT_LINK

effectiveTableProtectionFloor: RESTRICTED
readStatusView:
  fields: [order_ref, status]
  currentHandling: assessed separately for purpose and linkability
fullTableBackup:
  handling: RESTRICTED plus record-class and tenant obligations
~~~

### Inheritance không phải bản sao tag mù quáng

- **Full table snapshot:** bao phủ mọi cột/row có trong version được chụp.
- **Projection view:** có thể giảm scope nếu thực sự không đọc/cung cấp các field ngoài projection, và quyền consumer không bypass.
- **Join view:** có thể tăng khả năng liên kết hoặc suy luận, dù các cột nguồn không quá nhạy cảm riêng lẻ.
- **Aggregate:** phải xét nhóm nhỏ, repeated queries và auxiliary data.
- **Archived partition:** không hạ nhãn chỉ vì dữ liệu cũ.
- **Masked/tokenized output:** cần reclassification có bằng chứng và phạm vi recipient riêng.

### Hạ nhãn phải có bằng chứng

Nếu data owner chuyển support_note từ RESTRICTED xuống INTERNAL do “không còn PII”, cần xác minh **nội dung thực/định dạng, historical partitions, materialized views, backups, logs, CDC và copies**. Hạ nhãn trên schema current chưa tự làm những bản lịch sử sạch.

## 13. Keys, indexes, constraints và metadata cũng có thể nhạy cảm

Schema metadata có thể chứa thông tin hữu ích cho điều tra hoặc attacker. Index có thể lưu giá trị/derived keys; unique constraints và error messages có thể tiết lộ sự tồn tại của một giá trị.

| Thành phần | Ví dụ rủi ro | Kiểm soát |
| --- | --- | --- |
| **Primary/foreign keys** | ID cho phép join hồ sơ qua nhiều bảng | Phân loại linkability, không tự coi random key là vô danh. |
| **Unique constraint** | Thông báo vi phạm uniqueness tiết lộ email đã tồn tại | Chuẩn hóa error response và rate limits, không echo raw values. |
| **B-tree/GiST/GIN indexes** | Indexed values/text tokens theo DB engine | Bảo vệ backup/raw storage và index permissions. |
| **Partial indexes** | Predicate tiết lộ nhóm người thỏa điều kiện | Review metadata visibility và query leakage khi phù hợp. |
| **CHECK/DEFAULT expressions** | Có thể chứa literal, enum nhạy cảm hoặc config | Không nhúng secret vào DDL/comments/defaults. |
| **Column comments** | Người viết paste dữ liệu mẫu thật | Giới hạn metadata values, review và catalog minimization. |
| **Triggers/stored procedures** | Sao chép PII vào audit/history | Kiểm kê derived tables và allowed operations. |
| **Partition keys** | Tenant/region/period metadata | Giới hạn metadata access nếu có rủi ro liên kết. |
| **Statistics/query plans** | Aggregate distributions theo giá trị cột | Hạn quyền và precision khi cần. |

### Error và diagnostic output

DB engine hoặc ORM có thể trả về **constraint names, offending input, SQL text, bind values, row details** tùy tình huống/phiên bản. Không tự log mọi exception trong API. Dùng **errorCode/SQLState/class**, field path được duyệt và opaque correlationRef; log query template thay raw bound data.

### Database metadata không phải miễn trừ security

Chú thích dạng “this table contains RESTRICTED identities” có thể cần cho quản trị nhưng cũng giúp đối thủ định vị mục tiêu. Cấp quyền catalog/DDL/column comments theo nhu cầu; **auditor cần đọc classification registry không tự cần đọc toàn database rows**.

## 14. Views, materialized views và query results phải phân loại lại

Data classification không dừng ở các bảng nguồn. Một view có thể là **cửa sổ dữ liệu được giới hạn** hoặc **đường bypass** nếu cấp quyền sai.

| Output | Nội dung | Classification issue |
| --- | --- | --- |
| **Simple projection** | order_ref, status | ID có thể link đến khách; scope cần review. |
| **Join** | Orders + customerProfile + device | Tạo khả năng tái nhận diện/hành vi mới. |
| **Materialized view** | Cached customer analytics | Bản copy vật lý độc lập cần owner/retention/access. |
| **Temporary query result** | CSV/report trong notebook | Dữ liệu rời DB protection boundary. |
| **Stored procedure result** | User-defined masked fields | Functions/privileges có thể chạy dưới security context đặc biệt. |
| **ORM projection** | DTO trả API | Field mới có thể tự xuất nếu serialize entity. |

### SELECT * là rủi ro schema drift

Một query sử dụng SELECT * có thể trả **cột mới** ngay khi migration thêm field nhạy cảm. Với các API, ETL và exports, ưu tiên **explicit projection đã review**; contract tests phát hiện field thêm ngoài allowlist.

### View không bảo vệ mọi đường đọc

View đã mask cột chỉ có hiệu lực nếu consumer **không có quyền SELECT trực tiếp raw table**, không có quyền gọi SECURITY DEFINER function sai hoặc đọc dump/backups. Kiểm thử effective permissions, không chỉ SQL text của view.

## 15. Query inference, joins và low-cardinality data

Ngay cả khi raw PII đã bị loại, một tập output có thể cho phép suy luận thông tin cá nhân từ dữ liệu liên kết.

### Ví dụ

Một báo cáo theo regionCode, ageBand và rareDiagnosis có **group size một người**. Không xuất tên/email nhưng recipient biết người duy nhất trong nhóm có thể suy ra thuộc tính riêng tư. Một loạt truy vấn COUNT gần giống nhau cũng có thể lộ dữ liệu qua **differencing**.

### Câu hỏi cần trả lời trước khi hạ nhãn output

1. Có **direct identifiers** hoặc **quasi-identifiers** không?
2. Consumer có auxiliary data để nối output với cá nhân/tenant không?
3. Dataset có nhóm quá nhỏ hoặc unique combinations không?
4. Có thể gọi nhiều truy vấn để suy ra giá trị bị che không?
5. Các field biểu diễn suy luận nhạy cảm mới dù nguồn ban đầu là operational không?
6. Output có được **tách biệt, không kèm raw source, query logs hoặc mapping**?

### Aggregation không tự là anonymization

Tùy mục đích, có thể áp threshold, bucketization, suppression, hạn chế truy vấn hoặc kỹ thuật bảo vệ thống kê thích hợp. Nhưng **một ngưỡng đếm bất kỳ không phải bảo đảm ẩn danh**; cần đánh giá rủi ro theo dữ liệu, consumer và kiểu truy vấn.

## 16. SQL metadata introspection: phát hiện schema an toàn

Ví dụ **PostgreSQL** dùng information_schema để liệt kê cột. Query trả metadata theo quyền truy cập/catalog visibility của vai trò chạy, **không phải scan giá trị bảng**.

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    ordinal_position,
    data_type,
    udt_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

### Cần lưu ý

- information_schema cho kết quả theo **database engine/version và quyền**; không khẳng định nhìn thấy mọi schema/table/column khi role bị hạn chế.
- Một view hoặc foreign table có thể xuất hiện theo semantics khác; cần map object type khi thiết kế catalog.
- **column_default** có thể chứa literal gây rủi ro nếu tổ chức đặt giá trị nhạy cảm vào DDL; kiểm soát người đọc/report/export metadata.
- Tên cột, kiểu và nullability **không xác nhận dữ liệu thực** hoặc đầy đủ JSON paths.
- Với MySQL, SQL Server, Oracle hoặc document DB, schema introspection có cú pháp/hệ thống catalog khác; không copy query này rồi giả định cross-platform.

### Liệt kê views như data assets

~~~sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
~~~

Để quản lý đầy đủ **materialized views, partitions, triggers, stored routines, policies và indexes**, cần các catalog hoặc APIs tương ứng của DB engine. Chỉ với information_schema.tables chưa phải inventory toàn bộ data assets.

## 17. SQL metadata introspection: foreign keys và lineage ban đầu

Foreign keys giúp tìm **đường liên kết có cấu trúc**, nhưng không bao phủ joins logic trong ứng dụng, ETL, JSON references hoặc BI.

~~~sql
SELECT
    tc.table_schema AS source_schema,
    tc.table_name AS source_table,
    kcu.column_name AS source_column,
    ccu.table_schema AS target_schema,
    ccu.table_name AS target_table,
    ccu.column_name AS target_column
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_catalog = kcu.constraint_catalog
 AND tc.constraint_schema = kcu.constraint_schema
 AND tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
  ON tc.constraint_catalog = ccu.constraint_catalog
 AND tc.constraint_schema = ccu.constraint_schema
 AND tc.constraint_name = ccu.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY tc.table_schema, tc.table_name, kcu.ordinal_position;
~~~

**Lưu ý quan trọng:** với **foreign key nhiều cột**, join qua constraint_column_usage như trên không nhất thiết ánh xạ từng cặp cột theo đúng vị trí. Query này chỉ phù hợp **discovery sơ bộ**. Để xây lineage chuẩn, cần dùng **constraint ordinals và engine-specific catalogs** (ví dụ pg_constraint với conkey/confkey kết hợp ordinality trong PostgreSQL) hoặc một metadata API đã kiểm chứng. Không ra quyết định quyền cho từng cột từ query sơ bộ này.

### Những đường lineage khác

- SQL join trong code/migrations, views/materialized views.
- ORM relationship và repository queries.
- Stored procedures/triggers và event processors.
- CDC, stream topics, ETL jobs, file exports.
- Data warehouse, search index, cache, SaaS sync, AI/RAG indexing.
- Backups, snapshots và restores.

**Tìm được FK không có nghĩa biết ai đang đọc dữ liệu.** Classification cần kết hợp dependency graph với **access logs/consumer registry và mục đích**; không thu raw query/rows khi metadata đã đủ cho discovery.

## 18. Versioned schema classification: migration là sự kiện dữ liệu

Mỗi schema migration có thể **thay đổi phạm vi thu thập và chia sẻ dữ liệu**, kể cả khi database vẫn hoạt động tốt và migration được deploy tự động.

### Các thay đổi cần review

| DDL/application change | Nguy cơ classification |
| --- | --- |
| ADD COLUMN contact_phone | Thêm CONTACT data vào bảng và exports. |
| ADD COLUMN metadata JSONB | Dynamic nested PII chưa có path registry. |
| RENAME COLUMN | Nhãn/policy tham chiếu tên cũ bị mất hoặc lạc sang cột khác. |
| DROP COLUMN | Raw values có thể còn trong backup, WAL, replica hoặc query results. |
| CHANGE TYPE | Cột từ enum sang TEXT có thể chứa free text. |
| ALTER DEFAULT | Đặt secret/PII literal vào DDL hoặc logs. |
| NEW VIEW / SELECT * | Output có thể tự bao gồm fields nhạy cảm mới. |
| ADD TRIGGER/history | Tạo dữ liệu dẫn xuất/old values. |
| NEW INDEX | Tạo copy/index chứa sensitive keys/tokens. |
| NEW CDC publication | Dữ liệu sang consumer/vendor mới. |
| NEW PARTITION/ARCHIVE | Retention/label có thể không tự áp cho child copies. |

### Định nghĩa “xong migration”

Không chỉ DDL apply thành công. Cần **schema contract version**, owner/label của new/renamed paths, consumer impact, permission tests, DLP coverage, backup/export lineage và rollback plan. Nếu đổi cột làm field mới chảy vào SaaS, migration có **data-sharing impact**.

### Rename không tự đồng nghĩa một field mới

Nếu một cột được đổi từ phone sang contact_phone, có thể preserve identity và classification qua stable columnRef hoặc mapping migration. Nếu không, pipeline có thể coi contact_phone là UNKNOWN hoặc vô tình mất label đã có. **Không suy cùng nghĩa chỉ vì tên gần giống; owner review** khi semantic đổi.

## 19. Manifest JSON: classification ở mức field có provenance

Một manifest có version cho phép nối **schema, data owner, scope, field labels, scan evidence và control decision** mà không đưa raw rows vào catalog.

~~~json
{
  "datasetRef": "commerce-customer-profile",
  "databaseRef": "commerce-managed-db",
  "schemaRef": "public",
  "tableRef": "customer_profile",
  "schemaVersionRef": "customer-schema@18",
  "observedAt": "2026-11-30T09:10:00Z",
  "ownerRef": "customer-data-owner",
  "tenantScopeRef": "MULTI_TENANT_SCOPED",
  "labelVocabularyRef": "DATA_LABELS@2",
  "sourceInventoryRevision": 84,
  "fieldClassifications": [
    {
      "columnRef": "customer_profile.contact_email",
      "categoryRefs": ["CONTACT"],
      "sensitivity": "CONFIDENTIAL",
      "recordClassRef": "CUSTOMER_CONTACT_DATA",
      "allowedPurposeRefs": ["ORDER_FULFILLMENT", "CUSTOMER_SUPPORT"],
      "decisionRef": "field-decision-opaque-1"
    },
    {
      "columnRef": "customer_profile.delivery_address",
      "jsonPathRefs": [
        "$.street",
        "$.district",
        "$.recipientName"
      ],
      "categoryRefs": ["LOCATION", "PERSONAL_NAME"],
      "sensitivity": "CONFIDENTIAL",
      "recordClassRef": "DELIVERY_CONTACT_DATA",
      "decisionRef": "field-decision-opaque-2"
    },
    {
      "columnRef": "customer_profile.preferences",
      "categoryRefs": ["PREFERENCES", "UNKNOWN_DYNAMIC"],
      "sensitivity": "REVIEW_REQUIRED",
      "scanCoverageRef": "preferences-scan-opaque-8",
      "decisionRef": "field-decision-opaque-3"
    }
  ],
  "tableProtectionFloor": "CONFIDENTIAL_WITH_UNKNOWN_REVIEW",
  "currentHandlingDecision": {
    "policyRef": "SCHEMA_CLASSIFICATION_BASELINE@3",
    "decisionRef": "table-handling-opaque-10",
    "state": "RESTRICTED_PENDING_DYNAMIC_JSON_REVIEW",
    "rawBulkExportAllowed": false,
    "generalQaRestoreAllowed": false
  },
  "lineage": {
    "consumerRegistryRef": "customer-consumers-opaque-5",
    "backupScopeRef": "customer-backup-chain-opaque-2",
    "copyLineageRef": "customer-copy-graph-opaque-9"
  }
}
~~~

### Đọc đúng nhãn UNKNOWN

Khi preferences có nested fields chưa được kiểm tra, không được lấy tableProtectionFloor=CONFIDENTIAL rồi coi có thể mở read/export như thể không còn rủi ro. **Mức bảo vệ hiệu lực phải đi kèm trạng thái REVIEW_REQUIRED và hành động hạn chế tương ứng**.

### Vì sao cần sourceSchemaVersion?

Nếu migration thêm field nhạy cảm nhưng scanner và policy chỉ biết schema@18, manifest phải bị coi **STALE** cho schema@19. Một approval áp vào phiên bản cũ không nên tự mở đường export những field mới.

## 20. SQL: catalog classification độc lập bảng nghiệp vụ

Ví dụ PostgreSQL xây catalog metadata với identity ổn định và history decisions. Đây là **mô hình logic**, không phải một hệ thống governance đầy đủ về authorization, FK tới nguồn registry hoặc migrations.

~~~sql
CREATE SCHEMA IF NOT EXISTS data_governance;

CREATE TABLE data_governance.dataset_catalog (
    dataset_ref             text PRIMARY KEY,
    database_ref            text NOT NULL,
    sql_schema_ref          text NOT NULL,
    sql_object_ref          text NOT NULL,
    object_type             text NOT NULL,
    source_schema_version   text NOT NULL,
    owner_ref               text NOT NULL,
    approved_purpose_refs   text[] NOT NULL,
    tenant_scope_ref        text NOT NULL,
    label_vocabulary_ref    text NOT NULL,
    effective_label_ref     text NOT NULL,
    current_decision_ref    text NOT NULL,
    retention_policy_ref    text NOT NULL,
    last_verified_at        timestamptz
);

CREATE TABLE data_governance.field_classification (
    field_ref               text PRIMARY KEY,
    dataset_ref             text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    column_ref              text NOT NULL,
    path_ref                text,
    data_category_ref       text NOT NULL,
    sensitivity_ref         text NOT NULL,
    record_class_ref        text NOT NULL,
    source_schema_version   text NOT NULL,
    classification_source   text NOT NULL,
    evidence_ref            text,
    owner_review_state      text NOT NULL,
    UNIQUE (dataset_ref, column_ref, path_ref, data_category_ref)
);

CREATE TABLE data_governance.classification_decision_history (
    decision_ref            text PRIMARY KEY,
    dataset_ref             text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    field_ref               text,
    schema_version_ref      text NOT NULL,
    policy_version_ref      text NOT NULL,
    action_ref              text NOT NULL,
    decision_state          text NOT NULL,
    reason_code             text,
    approver_ref            text,
    evidence_ref            text,
    decided_at              timestamptz NOT NULL
);

CREATE TABLE data_governance.dataset_consumer (
    consumer_ref            text NOT NULL,
    dataset_ref             text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    consumer_type           text NOT NULL,
    approved_purpose_ref    text NOT NULL,
    data_projection_ref     text NOT NULL,
    recipient_ref           text NOT NULL,
    last_verified_at        timestamptz,
    PRIMARY KEY (consumer_ref, dataset_ref)
);

CREATE TABLE data_governance.dataset_copy (
    copy_ref                text PRIMARY KEY,
    source_dataset_ref      text NOT NULL
        REFERENCES data_governance.dataset_catalog(dataset_ref),
    destination_ref         text NOT NULL,
    copy_type               text NOT NULL,
    artifact_version_ref    text,
    effective_label_ref     text NOT NULL,
    access_policy_ref       text NOT NULL,
    retention_policy_ref    text NOT NULL,
    lifecycle_state         text NOT NULL,
    verified_at             timestamptz
);
~~~

### Chú ý về UNIQUE và NULL

Trong PostgreSQL, UNIQUE thông thường có semantics cho NULL khác với một số kỳ vọng về định danh đường dẫn; nếu path_ref NULL, có thể tồn tại nhiều rows cùng những cột khác nhau nhưng tưởng là duplicate. **Ví dụ này cần quy tắc canonical path/dedup hoặc constraint/index phù hợp với phiên bản DB** khi triển khai thực tế. Không dùng catalog demo như production DDL không cần review.

### Chú ý về quyền truy cập catalog

Catalog có thông tin về các trường nhạy cảm và graph consumers. Nên tách **READ_GOVERNANCE_METADATA** khỏi quyền đọc raw rows, hạn chế ALTER/UPDATE decisions, lưu history/audit để không một producer tự đổi sensitivity rồi nới quyền.

## 21. SQL: truy vấn drift giữa metadata và classification registry

Ví dụ các truy vấn sau hỗ trợ **review thiếu nhãn/khác phiên bản**, không tự chứng minh classification đúng hoặc tự áp policy.

~~~sql
-- Liệt kê cột có trong database nhưng chưa có field classification.
SELECT
    c.table_schema,
    c.table_name,
    c.column_name,
    c.data_type
FROM information_schema.columns AS c
LEFT JOIN data_governance.dataset_catalog AS d
  ON d.sql_schema_ref = c.table_schema
 AND d.sql_object_ref = c.table_name
LEFT JOIN data_governance.field_classification AS f
  ON f.dataset_ref = d.dataset_ref
 AND f.column_ref = c.column_name
 AND f.path_ref IS NULL
WHERE c.table_schema = 'public'
  AND c.table_name IN ('customer_profile', 'orders', 'identity_verification')
  AND f.field_ref IS NULL
ORDER BY c.table_name, c.ordinal_position;

-- Dataset catalog đã đánh dấu cần review hoặc chưa verified.
SELECT
    dataset_ref,
    source_schema_version,
    effective_label_ref,
    last_verified_at
FROM data_governance.dataset_catalog
WHERE effective_label_ref IN ('UNKNOWN', 'REVIEW_REQUIRED')
   OR last_verified_at IS NULL;

-- Các field bị review hoặc có nhãn chưa quyết định.
SELECT
    dataset_ref,
    field_ref,
    column_ref,
    path_ref,
    data_category_ref,
    owner_review_state
FROM data_governance.field_classification
WHERE owner_review_state <> 'APPROVED'
   OR sensitivity_ref IN ('UNKNOWN', 'REVIEW_REQUIRED');

-- Copies chưa được đối soát hoặc có lifecycle exception.
SELECT
    copy_ref,
    source_dataset_ref,
    copy_type,
    destination_ref,
    lifecycle_state
FROM data_governance.dataset_copy
WHERE verified_at IS NULL
   OR lifecycle_state IN ('UNKNOWN', 'REVIEW_REQUIRED', 'PARTIAL');
~~~

### Các giới hạn của truy vấn

- Nếu catalog fieldRef lưu một path có JSON subfield, query LEFT JOIN theo cột chưa xác nhận **mọi JSON paths đã được duyệt**.
- Một dataset có nhiều data categories cho cùng cột có thể sinh nhiều rows; cần mô hình cardinality rõ.
- Nếu dataset_catalog không có row tương ứng, việc LEFT JOIN chỉ trả candidate unknown; không được coi mọi cột thuộc một nhãn nhất định.
- **No missing rows** không chứng minh thông tin owner/category đúng. Cần đối chiếu trusted data contracts, source versions và actual content.
- Đối với views/materialized views/partitions, cần inventory bổ sung theo engine-specific catalogs.

### Detector tạo đề xuất, không tự ghi quyền

Nếu scanner phát hiện số ID trong notes, nên tạo **finding/evidenceRef và REVIEW_REQUIRED** hoặc nâng protection floor theo rule đã phê duyệt. Không cho scanner tự cấp EXPORT_PERMISSION vì một cột không khớp pattern.

## 22. Policy-as-data: baseline Schema classification

YAML dưới đây là **mô hình khái niệm cho policy registry/CI gate**, không phải cú pháp mặc định của PostgreSQL, Spring Boot, một ORM hoặc DB cloud.

~~~yaml
schemaClassificationPolicy:
  policyId: SCHEMA_CLASSIFICATION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  ownerRole: data_protection_governance
  dataOwnerRole: dataset_owner
  schemaChangeReviewerRole: database_security
  labelVocabularyRef: DATA_LABELS@2
  dataCategoryRegistryRef: DATA_CATEGORIES@2
  recordClassRegistryRef: RETENTION_RECORD_CLASSES
  purposeRegistryRef: APPROVED_PROCESSING_PURPOSES

  trustedSources:
    schemaRegistryRef: APPROVED_DB_SCHEMA_CONTRACTS
    fieldLabelRegistryRef: TRUSTED_FIELD_CLASSIFICATIONS
    businessOwnerRegistryRef: AUTHORITATIVE_DATA_OWNERS
    consumerRegistryRef: APPROVED_DB_CONSUMERS
    trustClientSuppliedClassification: false

  discovery:
    requireDatabaseAndObjectInventory: true
    requireColumnAndJsonPathReview: true
    requireViewsTriggersAndDerivedTables: true
    requireSensitiveDataCategoryEvidence: true
    requireScannerCoverageMetadata: true
    unsupportedOrUnknownAction: RESTRICT_AND_REVIEW
    prohibitDowngradeFromNoFindingAlone: true

  scope:
    confidentialityFloor: HIGHEST_ACCESSIBLE_SENSITIVITY
    combinePurposeTenantResidencyConstraints: true
    requireOwnerAndApprovedPurposePerDataset: true
    requireRecordClassAndRetentionRef: true
    prohibitOneLabelForAllFieldSemantics: true

  schemaChanges:
    requireStableFieldRefsOrMigrationMappings: true
    requireClassificationOnNewColumns: true
    requireNestedJsonPathPolicy: true
    reviewRenamesTypeChangesAndFreeText: true
    reviewNewViewsTriggersIndexesAndCdcExports: true
    blockHighRiskReleaseOnUnknownLabel: true
    recordSchemaAndLabelVersion: true
    verifyEffectiveControlsAfterDeploy: true

  access:
    enforceActionSpecificRoles: true
    requireTrustedTenantAndOwnershipCheck: true
    requireFieldProjectionForServiceApis: true
    prohibitUnapprovedSelectAllExports: true
    requireRestrictedReadPathForSensitiveColumns: true
    verifyRlsAndColumnPrivilegesWhereSupported: true
    prohibitDirectRawTableBypassForMaskedConsumers: true
    requireApprovedExportRecipientAndPurpose: true

  transformations:
    requireSourceToOutputLineage: true
    requireMaskingOrTokenizationEvidence: true
    prohibitDowngradeFromHashingOrEncryptionAlone: true
    assessJoinLinkabilityAndSmallGroupInference: true
    reviewResultSchemasAndRawFileExports: true

  copies:
    propagateClassificationToCdcAndEtls: true
    registerSnapshotsBackupsReplicasAndRestores: true
    requireDestinationPolicyVerification: true
    requireRestoreTimeDeletionAndLabelReconciliation: true
    requireTestDataMinimizationAndTtl: true

  lifecycle:
    enforcePurposeAndRecordClassRetention: true
    checkScopedLegalHoldBeforeDisposal: true
    trackPhysicalAndDerivedCopies: true
    prohibitRetentionFromSensitivityLabelAlone: true
    requireVerifiedDispositionEvidence: true

  alerts:
    - new_unlabeled_field
    - new_dynamic_json_path
    - new_unapproved_consumer
    - suspicious_free_text_finding
    - classification_downgrade_without_approval
    - rls_or_masking_policy_drift
    - raw_sensitive_field_in_logs_or_exports
    - schema_version_or_label_version_mismatch
    - unauthorized_cross_tenant_data_access
~~~

### Đọc đúng YAML

**HIGHEST_ACCESSIBLE_SENSITIVITY** chỉ là nguyên tắc cho chiều confidentiality trong phạm vi phù hợp, không giải quyết tất cả ràng buộc đa chiều. **verifyRlsAndColumnPrivilegesWhereSupported** nhắc kiểm thử khả năng của database engine, không đảm bảo sản phẩm tự có một governance module. **requireClassificationOnNewColumns** là điều kiện CI/approval cần triển khai thật, không phải chỉ thêm config là DDL bị chặn.

## 23. Mã giả: phân loại schema theo trusted source và content evidence

~~~text
function classifyDatabaseSchema(sourceDbRef, schemaVersionRef):
    source = trustedInventory.resolveDatabase(sourceDbRef)
    assertAuthorizedCurrentActor("CLASSIFY_SCHEMA", source)

    contract = trustedDataContractRegistry.getApproved(source, schemaVersionRef)
    metadata = trustedDbIntrospector.fetchReadOnlyMetadata(source)

    if contract is null or metadata.incomplete:
        return RESTRICT_AND_REVIEW("SOURCE_SCHEMA_UNVERIFIED")

    coverage = trustedCoverageEngine.compareMetadataAndContract(
        metadata.tablesColumnsViewsAndJsonPaths, contract
    )
    if coverage.hasUnknownNewObjects:
        createReviewTask(coverage.missingObjects)

    classifications = []
    for scope in metadata.includedDataScopes:
        sourceLabel = trustedLabelRegistry.resolve(
            scope.stableFieldRef, schemaVersionRef
        )
        contentEvidence = trustedScopedScanner.getEvidence(
            scope, version = schemaVersionRef
        )
        businessMeaning = trustedOwnerRegistry.getApprovedMeaning(scope)

        if sourceLabel.missing or businessMeaning.missing:
            decision = trustedPolicy.conservativeUnknownHandling(scope)
        else:
            decision = trustedPolicy.combine(
                sourceLabel, businessMeaning,
                contentEvidence.withCoverage,
                scope.tenantPurposeAndRecordClassObligations
            )

        classifications.add(decision)

    tableHandling = trustedPolicy.composePerTableConstraints(classifications)
    lineage = trustedConsumerRegistry.resolveViewsCdcExportsAndBackups(source)
    result = trustedGovernanceCatalog.registerVersionedDecision(
        source, schemaVersionRef, classifications,
        tableHandling, lineage, coverage
    )

    if not result.persistedAndAudited:
        return RESTRICT_AND_REVIEW("CATALOG_COMMIT_FAILED")
    return result.metadataOnlyDecisionRefs
~~~

**Đây là mã giả**, không tự xác nhận schema hiện tại có thể quét toàn bộ. Nếu migrations chạy song song, phải **bind quyết định tới schema revision và effective policy version**, tránh dùng content scan ở phiên bản trước để mở quyền version mới.

### Phân tích unknown paths

Trường JSON động chưa có contract không nên được tự gán INTERNAL. Với đường ingest, có thể **reject/strip/quarantine fields theo policy**, đồng thời giữ error log metadata-only. Nếu scan unavailable, chỉ cho những hành động an toàn đã được duyệt; không fail-open cho public share hoặc export raw.

## 24. Mã giả: gate cho migration thêm hoặc đổi cột

~~~text
function evaluateSchemaMigration(migrationRef, targetDeploymentRef):
    change = trustedMigrationRegistry.loadSignedChange(migrationRef)
    before = trustedSchemaRegistry.load(change.sourceSchemaVersion)
    after = trustedSchemaParser.computeProposedSchema(before, change.ddl)

    diff = trustedSchemaDiff.compareByStableFieldRefs(before, after)
    if diff.containsUnresolvedRenamesOrUnknownColumns:
        return BLOCK_OR_OWNER_REVIEW("FIELD_IDENTITY_UNRESOLVED")

    labelDecisions = trustedClassificationRegistry.resolveForSchema(after)
    if labelDecisions.missingForAnyNewOrChangedSensitiveScope:
        return BLOCK("UNCLASSIFIED_SCHEMA_CHANGE")

    consumers = trustedLineage.findAffectedConsumers(diff)
    impact = trustedImpactEngine.evaluate(
        diff,
        labels = labelDecisions,
        consumers = consumers,
        purposes = trustedPurposeRegistry.getCurrent(),
        copies = trustedCopyRegistry.getCurrent(),
        retention = trustedRecordPolicyRegistry.getCurrent()
    )
    if impact.hasUnapprovedExportOrCrossTenantPath:
        return BLOCK("DATA_FLOW_NOT_APPROVED")

    if not trustedTests.passFor(diff, [
        "QUERY_PROJECTIONS",
        "COLUMN_PERMISSIONS",
        "TENANT_RLS",
        "MASKING_VIEW",
        "CDC_SCHEMA",
        "LOG_PAYLOAD_EXCLUSION"
    ]):
        return BLOCK("CONTROL_TEST_FAILURE")

    if not trustedReview.approved(impact, change.ownerRef):
        return PENDING_REVIEW("DATA_OWNER_APPROVAL")

    release = trustedDeploymentGate.approveBoundRevision(
        migrationRef, after.version, labelDecisions.version
    )
    return RELEASE_APPROVED_WITH_POST_DEPLOY_VERIFICATION(release)
~~~

### Sau khi triển khai

Hệ thống vẫn phải **kiểm tra runtime schema version, roles/permissions, downstream CDC, query exports và DLP evidence**. Nếu deployment chỉ thành công một phần hoặc policy registry chưa đồng bộ, giữ consumer access hạn chế theo quyết định. Không báo migration “bảo vệ dữ liệu PASS” chỉ vì công cụ DDL trả success.

## 25. Workflow từ schema change tới data access

Một database schema classification program phải nối **schema registry, application contract, review và kiểm soát quyền chạy thật**.

~~~mermaid
flowchart TD
    A["DDL / migration / new JSON path"] --> B["Versioned schema diff"]
    B --> C["Resolve stable field identities"]
    C --> D["Classification owner + record/purpose review"]
    D --> E["Content evidence and scanner coverage"]
    E --> F{"Labels and obligations complete?"}
    F -->|No| G["Block/restrict change or new egress"]
    F -->|Yes| H["Impact analysis: views, CDC, APIs, exports"]
    H --> I{"Policy and data-flow approvals pass?"}
    I -->|No| G
    I -->|Yes| J["Migrate with bounded rollout"]
    J --> K["Verify effective DB rights, data contract and sinks"]
    K --> L{"Runtime checks pass?"}
    L -->|No| M["Contain, compensate, review rollback"]
    L -->|Yes| N["Register versioned decision and evidence"]
    N --> O["Monitor schema/classification/consumer drift"]
    O --> B
~~~

### Ba lớp kiểm tra khác nhau

**Design check:** field/label/purpose đã được phê duyệt. **Deployment check:** migration, policy và applications được triển khai với đúng version. **Runtime check:** principal thật chỉ đọc/xuất được dữ liệu đúng scope; CDC/vendor/backup nhận đúng projection. Ba kiểm tra này không thể gộp vào một boolean migrationSucceeded.

### Phương án khi business cần deploy nhưng classification chưa đủ

Có thể áp mô hình **expand-and-contract có bước hạn chế**: thêm cột nhưng chưa cấp quyền read/export hoặc chưa bật producer ghi dữ liệu thật, hoàn tất owner review và classification rồi mới mở ingestion/consumer. Điều kiện cụ thể cần xét fail-safe và tính tương thích; không đơn giản đặt label tạm INTERNAL để triển khai nhanh.

## 26. RBAC, column privileges và Row-Level Security

Trong hệ quản trị quan hệ, **GRANT/REVOKE, column privileges, views, functions và Row-Level Security (RLS)** là các công cụ khác nhau. Schema classification cho biết cần bảo vệ scope nào, **không tự tạo SQL privilege**.

| Cơ chế | Phạm vi | Không tự giải quyết |
| --- | --- | --- |
| **Table GRANT** | Cho phép thao tác trên bảng | Có thể quá rộng nếu bảng chứa cột RESTRICTED. |
| **Column SELECT privilege** | Cho đọc một số cột trong engine hỗ trợ | Không thay lọc tenant/row. |
| **RLS** | Hạn chế hàng theo policy/role | Không che cột; có điều kiện bypass tùy role/engine. |
| **Views** | Cung cấp projection/derived output | Consumer vẫn có thể đọc raw nếu còn quyền khác. |
| **Stored procedures/functions** | Tạo API data access có logic riêng | SECURITY DEFINER/ownership sai có thể vượt privileges. |
| **Dynamic masking** | Thay/ẩn giá trị cho người đọc theo chính sách | Bản gốc vẫn còn ở storage, backup hoặc admin path. |
| **Application authorization** | Purpose/tenant/ownership theo workflow | Không thay DB-layer least privilege nếu app credentials bị lộ. |
| **Encryption/KMS** | Bảo vệ dữ liệu/khóa theo điều kiện | Principal được decrypt vẫn đọc được plaintext. |

### Một nguyên tắc RBAC

Role hỗ trợ đơn hàng không tự cần SELECT identity_document_ref; một data analyst có thể cần aggregate đã review nhưng không cần contact_phone raw. **Không cấp SELECT toàn bảng cho mọi role rồi dùng UI để che cột**. Khi DB hỗ trợ quyền cột, view hoặc function, nên có đường truy cập chuyên biệt và kiểm thử negative cases.

### RLS không phải row-level classification metadata

RLS enforce **bộ lọc hàng** theo tenant/owner/access predicate, nhưng không gắn nhãn RESTRICTED cho cell hay tự kiểm tra purpose. Khi dùng RLS phải xét **table owner, superuser, BYPASSRLS, SECURITY DEFINER, direct copy/export và chính sách của engine cụ thể**.

## 27. PostgreSQL ví dụ: quyền đọc cột và view tối thiểu

Ví dụ dưới cho thấy **project field nhỏ cho một role**. Đây là SQL minh họa môi trường PostgreSQL với bảng orders ở mục 7; cần role/privilege governance thực tế, không copy nguyên vào production.

~~~sql
-- Vai trò chỉ nhận những field được duyệt cho operational reporting.
CREATE ROLE order_status_reader NOLOGIN;

-- Nếu ứng dụng có role LOGIN riêng, DBA gán membership theo quy trình duyệt.
-- Không GRANT quyền rộng cho PUBLIC hoặc các role không có mục đích.
REVOKE ALL ON TABLE public.orders FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO order_status_reader;

GRANT SELECT (tenant_ref, order_ref, status)
    ON public.orders
    TO order_status_reader;

-- View projection không chứa customer_ref hoặc support_note.
CREATE VIEW public.order_status_projection AS
SELECT tenant_ref, order_ref, status
FROM public.orders;

-- Nếu cấp quyền qua view, vẫn cần kiểm tra owner/role/RLS.
GRANT SELECT ON public.order_status_projection TO order_status_reader;
~~~

### Cảnh báo khi triển khai

- Với PostgreSQL, **view có semantics về quyền của view owner**; trên các phiên bản hỗ trợ security_invoker, lựa chọn chế độ cũng có tác động tới cách kiểm tra quyền/RLS. Không mặc định view luôn dùng đúng quyền của caller trong mọi version.
- View trong ví dụ không tự lọc tenant. Nếu reader có quyền SELECT ở các tenant khác, chỉ giới hạn column chưa đủ.
- Role được GRANT quyền cột nhưng nếu đồng thời là thành viên của role có **table-level SELECT**, quyền hiệu lực vẫn rộng hơn.
- **RLS cần thiết kế và test độc lập** cho multi-tenant, kể cả khi query chỉ truy cập view.
- Data export qua connection khác, DB superuser, managed backup API hoặc snapshot restore **không nhất thiết bị ràng buộc bởi GRANT của role ứng dụng**.

### Không phát hành raw table cho consumer view-only

Nếu dùng view làm API dữ liệu, consumer không được kế thừa quyền raw table qua role khác. Có thể cần đặt view trong schema truy cập được và raw tables trong schema hạn chế, với quyền/ownership được review; tùy DB version cần chú ý security context, security barriers, function volatility và side-channel inference.

## 28. PostgreSQL ví dụ: RLS theo tenant và điều kiện an toàn

**Row-Level Security** có thể hạn chế dữ liệu theo tenant_ref. SQL bên dưới minh họa chính sách cơ bản; **không đủ để dùng production nếu caller có thể tự chọn tenant_id** hoặc có quyền bypass.

~~~sql
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_read_policy
ON public.orders
FOR SELECT
TO order_status_reader
USING (
    tenant_ref = current_setting('app.tenant_ref', true)
);
~~~

### Điều kiện bảo mật bắt buộc

1. **current_setting('app.tenant_ref') là context có thể bị SET bởi session có quyền chạy SQL.** Không coi đây là nguồn xác thực tenant đáng tin nếu user có quyền SQL tùy ý.
2. Một lớp ứng dụng có thẩm quyền phải **xác thực principal, gắn tenant từ server-side trusted identity**, không nhận trực tiếp từ request param.
3. Connection pooling phải **đặt lại/giới hạn scope context theo transaction** để không rò tenant giữa requests; cần test transaction boundaries và error paths.
4. Role truy cập không được có **BYPASSRLS** hoặc quyền/ownership cho phép vượt policy; FORCE ROW LEVEL SECURITY có semantics riêng, không áp cho superuser hoặc role BYPASSRLS.
5. Policy cho SELECT không tự bao phủ **INSERT, UPDATE, DELETE**; cần USING/WITH CHECK và quyền tương ứng theo action.
6. Views, SECURITY DEFINER routines, child tables, materialized views, backup/replica và CDC có thể có **effective security context khác**.
7. **Tenant isolation không thay classification:** row tenant A chứa RESTRICTED vẫn không tự cho phép role A xuất toàn bộ dữ liệu của tenant.

### Mô hình mạnh hơn khi threat model yêu cầu

Nếu khách hàng tự chạy SQL hoặc nhiều roles phức tạp, cân nhắc **database-per-tenant/schema isolation, dedicated roles, signed/validated context ở lớp kiểm soát hoặc proxy query policy**, tùy DB/provider và mức rủi ro. Không dựa vào một custom GUC user-settable như authentication primitive.

### Test cần làm

Query cùng một role với **tenant A**, **tenant B**, **no tenant context**, **session reuse**, **role elevated** và **view access**. Xác minh không lộ hàng B khi A có context; đồng thời thử export/copy API bên ngoài đường SQL thường để tìm bypass.

## 29. Masking động, masking tĩnh và tokenization theo schema

Schema classification cho biết **field nào cần làm mờ hoặc không được xuất**; phép biến đổi phải được lựa chọn theo mục đích và vị trí thực hiện.

| Biện pháp | Đầu ra | Vấn đề cần chú ý |
| --- | --- | --- |
| **Field projection** | Không trả field không cần | Ưu tiên hơn masking nếu workflow không cần trường đó. |
| **Dynamic view masking** | Caller thấy giá trị đã che theo role | Raw table, backup và admin path vẫn chứa plaintext. |
| **Static masking** | Bản sao đã thay giá trị | Cần kiểm tra free text, FK, histories và staging/raw copies. |
| **Tokenization** | ID/secret thay bằng token | Token mapping vault/key vẫn cần classification và quyền. |
| **Redaction** | Loại đoạn nhạy cảm khỏi document/notes | Hidden content/metadata/attachments có thể còn. |
| **Hashing** | Giá trị digest | Email/phone dễ dò và hash ổn định cho phép liên kết. |
| **Aggregation** | Tổng theo nhóm | Nhóm nhỏ/differencing có thể suy luận cá nhân. |
| **Synthetic fixtures** | Data giả phục vụ test | Cần kiểm chứng không sao chép gần nguyên dữ liệu thật. |

### Mục đích quyết định có cần raw field không

Ví dụ logistics service có thể cần delivery_address một lúc để giao hàng; analytics chỉ cần regionCode và count. **Không export full address rồi mask ở BI** khi có thể projection ngay từ query/ETL. Ở chiều ngược lại, việc thiếu dữ liệu cần thiết cho chức năng không nên dẫn tới workaround tải full DB dump không kiểm soát.

### Minh họa view che số liên hệ

~~~sql
-- Ví dụ minh họa output ít dữ liệu, không dùng như cơ chế bảo vệ
-- nếu consumer vẫn có SELECT raw table.
CREATE VIEW public.customer_contact_summary AS
SELECT
    tenant_ref,
    customer_ref,
    (contact_phone IS NOT NULL) AS has_contact_phone,
    account_state
FROM public.customer_profile;
~~~

**Giá trị boolean có thể vẫn mang ý nghĩa riêng tư** tùy purpose, và view có thể bị dùng để nối với các nguồn khác. Cần xét cả tenant isolation và quyền consumer; không mặc định view này PUBLIC.

## 30. Field-level encryption, KMS và secret handling

Mã hóa at rest/TLS bảo vệ một số threat paths nhưng **không hạ nhãn của raw data**. Một field được encrypt có thể vẫn là RESTRICTED nếu actor được cấp quyền decrypt hoặc vẫn có plaintext trong logs/backups.

### Những tình huống thường nhầm

| Tình huống | Lý do cần giữ classification |
| --- | --- |
| Column mã hóa thành BYTEA | Plaintext có thể được decrypt bởi service/KMS. |
| Application-managed encryption | App logs hoặc exception có thể in plaintext trước encrypt. |
| DB transparent data encryption | DB SELECT hợp lệ vẫn trả plaintext. |
| Always-encrypted/client encryption | Một số consumer có keys vẫn đọc được; schema discovery có thể bị giới hạn. |
| Shared key dùng cho nhiều fields/tenants | Key scope tạo blast radius; không tự hỗ trợ xóa một subject. |
| Tokenized customerRef | Token vault, mapping và correlations vẫn cần bảo vệ. |
| Deterministic encryption/hash | Có thể hỗ trợ equality matching nhưng cũng gây linkability. |

### Đối với passwords/secrets

**Password verification** thường nên dùng **password hashing chuyên dụng có salt và work factor** phù hợp, không lưu plaintext hoặc “encrypted password” dễ giải mã để kiểm tra. API keys/reset tokens nên được thiết kế với phạm vi, vòng đời và cách xác minh riêng. Đừng đưa secrets vào column comments, database migration scripts, query logs hay debugging payloads.

### Key erasure không thay record deletion

Hủy một KMS key chung để xóa một subject có thể làm mất khả năng đọc dữ liệu khác có nghĩa vụ lưu. Crypto-erasure chỉ là phương án khi **key scope, alternate copies, plaintext exports, key backups và dependencies** được xác minh và phù hợp với policy/khả năng nền tảng.

## 31. Multi-tenant DB: phân loại kết hợp với owner/tenant boundary

Trong mô hình shared database, một bảng chứa rows thuộc nhiều tenants. **Cùng nhãn CONFIDENTIAL không cho tenant A quyền xem dữ liệu tenant B**.

| Cơ chế | Ý nghĩa | Điều cần kiểm chứng |
| --- | --- | --- |
| **Tenant-scoped queries** | Giới hạn rows theo tenant | Tenant binding trusted, không dùng input giả mạo. |
| **RLS** | Bảo vệ DB-layer theo predicate | Role bypass/ownership và transaction context. |
| **Database-per-tenant** | Cô lập tài nguyên/credential | Shared services/logs/backups vẫn có thể trộn. |
| **Application field authorization** | Chỉ trả cột đúng operation | DTO/query projection và nested JSON. |
| **Tenant-aware CDC** | Consumer chỉ nhận rows/fields được duyệt | Broker topics, DLQ, replay, connector privileges. |
| **Backup/restore isolation** | Restore đúng scope vào mạng private | Full shared backup có thể chứa nhiều tenants. |

### Ví dụ tình huống cross-tenant

Một khách hàng tenant A được cấp quyền lấy “backup tài khoản của mình”. Nếu công cụ backup chỉ chụp **toàn shared DB**, không được cấp bản full backup đó cho tenant A. Cần thiết kế **tenant-scoped logical export/restore** nếu có thể, có classification, audit, kiểm chứng không chứa rows B/C và retention của bản export.

### Role quản trị và quyền đầy đủ

DBA, backup operator và service accounts có thể có mức quyền khác app readers. Classification cần được nối với **administrative access controls, just-in-time approvals, audit và separation of duties**, không tuyên bố RLS kiểm soát mọi principal trong cluster.

## 32. CDC, event stream và ETL: chuyển classification xuống downstream

Một cột mới có thể được thêm vào source rồi tự chạy qua **change-data-capture connector, raw event topic, lake và SaaS API** nếu pipeline phát nguyên record.

### Data flow minh họa

~~~mermaid
flowchart LR
    DB["Classified DB schema/version"] --> CDC["CDC capture"]
    CDC --> RAW["Raw change stream"]
    RAW --> PROJ["Field allowlist + event contract"]
    PROJ --> LAKE["Curated warehouse/lake"]
    PROJ --> SAAS["Approved SaaS connector"]
    RAW --> DLQ["Retries / DLQ"]
    REG["Classification/consumer registry"] --> PROJ
    REG --> CDC
    REG --> LAKE
    REG --> SAAS
    DB --> BK["Backup/WAL/restore"]
    LAKE --> EX["Queries / BI exports"]
    SAAS --> EX
    DLQ --> LIFE["Copy lineage + retention"]
    EX --> LIFE
    BK --> LIFE
~~~

### Yêu cầu khi thêm field

1. CDC producer chỉ phát **schemaVersion và fields có contract**, không tự thêm mọi column vào output.
2. Consumer có **purpose và approved categories**, không chỉ topic-level read.
3. Raw CDC stream nếu có chứa before/after rows phải được phân loại theo **field nhạy cảm nhất**, có quyền hẹp/retention phù hợp.
4. DLQ/retries có thể giữ original event, cần **access/TTL/hold và deletion plan**.
5. Data lake/storage files không được bypass SQL masking qua direct object access.
6. SaaS connector phải được duyệt **fields, OAuth scopes, region, recipient và onward sharing**.
7. Khi label source nâng hoặc field bị xóa, cần **reclassification và copy lineage reconciliation**.

### Fail-open rất nguy hiểm

Nếu registry phân loại unavailable, không gửi toàn record raw “cho kịp analytics” rồi hứa scrub sau. Có thể **tạm lưu private trong vùng được duyệt, pause unapproved egress hoặc phát event metadata-only** theo policy/safety. Data minimization phải xảy ra **trước khi dữ liệu rời trust boundary**.

## 33. Backup, snapshot, replica và export theo schema classification

Một data label ở cột không tự truyền đến **database backup, logical dump, WAL/PITR log, replica, snapshot hoặc test restore**. Các bản sao có thể chứa dữ liệu ở **schema version và label revision lịch sử**, không tương đương trạng thái hiện tại.

| Asset | Nội dung cần xét | Chính sách |
| --- | --- | --- |
| **Full database snapshot** | Tất cả bảng/cột/row trong scope có thể restore | Protection floor đủ cho toàn dữ liệu, backup owner và keys. |
| **Incremental/differential backup** | Thay đổi cùng base dependencies | Nhãn artifact và effective restore point có thể khác nhau. |
| **WAL/PITR segments** | Giá trị thay đổi trước/sau, transactions | Có thể giữ nội dung được update/delete về sau. |
| **Logical SQL dump** | Row values, schema/DDL, extensions | Cần classification manifest cho file dump; hạn quyền export. |
| **Replica/read-only DB** | Data tương tự nguồn nhưng quyền khác | Reconcile role/IAM/row policies, region và CDC state. |
| **Cold archive** | Partition/old table/history | Không hạ nhãn chỉ vì ít truy cập. |
| **Temporary restore** | Bản mới trong QA/DR/incident | Isolated network, current labels/ACL/deletion ledger và TTL. |
| **BI/CSV export** | Query result có projection/joins | Asset mới với recipient/purpose/retention/lineage riêng. |

### Ví dụ nhãn thay đổi theo thời gian

~~~text
T0:
  customer_profile.contact_email = CONFIDENTIAL
  orders.support_note = INTERNAL (nhãn cũ, chưa review nội dung)
  full snapshot F0 captured

T1:
  scanner detects identity documents pasted in support_note
  owner upgrades support_note to RESTRICTED
  current source and existing copies need impact review

T2:
  support_note data is cleaned at source
  new backup F1 may have a different content scope
  historical F0 can still contain RESTRICTED values

T3:
  DR engineer restores F0 to a test database
  current labels, deletion/correction decisions and access policy
  must be applied before data can be served or exported
~~~

**Không có nghĩa “hạ nhãn nguồn hiện tại” là mọi bản backup cũ được hạ nhãn.** Cần ràng buộc manifest vào backup identity/capture time/source version và có reconciliation khi restore.

### Phân loại bản copy sau query

Nếu người dùng chỉ xuất order_ref và status cho báo cáo, output cần **classification riêng** theo content thực, linkability, recipient và purpose. **Raw snapshot** vẫn giữ nhãn của toàn DB; không hạ nhãn bản gốc do một consumer chỉ dùng một subset.

## 34. Retention, correction và deletion gắn với record class

**Sensitivity không tự định nghĩa retention.** Một trường contact_email và một chứng từ giao dịch có thể cùng mức CONFIDENTIAL nhưng khác **purpose, trigger, nghĩa vụ giữ và điều kiện xóa**.

### Các chiều quyết định lifecycle

| Chiều | Ví dụ | Điều cần ghi |
| --- | --- | --- |
| **Record class** | CUSTOMER_CONTACT, TRANSACTION_RECORD, SUPPORT_TICKET | Quy tắc riêng theo loại hồ sơ. |
| **Processing purpose** | Shipping, support, analytics, fraud review | Dùng đến thời điểm/điều kiện nào. |
| **Trigger** | Account closed, order completed, incident closed | Nguồn sự kiện có thẩm quyền. |
| **Retention rule** | Thời hạn được duyệt theo bối cảnh áp dụng | PolicyRef/version, không suy từ nhãn. |
| **Valid hold** | Scope record/case được giữ phục vụ yêu cầu hợp lệ | Authority, owner, review trigger, expiry/closure. |
| **Copy dependency** | Incremental phụ thuộc full backup | Không xóa phá khả năng phục hồi hợp lệ. |
| **Data location** | Source, archive, SaaS vendor, QA, search, log | Phạm vi disposition/evidence từng copy. |

### Xóa trường trong schema khác xóa nội dung

**DROP COLUMN** thay đổi DDL, nhưng raw values có thể còn ở snapshots, WAL, archive hoặc exports; DB engine và storage semantics khác nhau. Không báo “đã xóa hoàn toàn mọi bản” chỉ vì migration không còn field. Có thể cần **data disposition workflow** riêng cho source records, derived tables, backup versions, vendor copies và restore suppression.

### Xóa theo yêu cầu cá nhân không xóa vô điều kiện hồ sơ khác

Một khách hàng yêu cầu xóa contact data có thể không làm giao dịch còn nghĩa vụ lưu được phép xóa ngay. Data owner/legal reviewer xác định **record class, scope và ngoại lệ hợp lệ**; hệ thống thực thi từng decision, không dùng một cờ deleteAllCustomerData để phá DB backup chứa hồ sơ của nhiều người.

### Reapply decisions khi restore

Lưu deletion/correction/hold decisions trong **registry đáng tin không phụ thuộc bản backup cũ**. Restore trong môi trường private, đồng bộ decisions sau mốc backup, kiểm tra row/field access, classification, tenant isolation và secrets trước khi phục vụ. Không chỉ test “database khôi phục có thể chạy SQL”.

## 35. Database audit, query logs và telemetry theo nhãn

DB log và application telemetry có thể chứa **SQL text, bound values, exception details, credentials, user IDs, record samples, trigger payload hoặc CDC before/after images**. Phân loại cột giúp xác định **những trường không được tự động log**, nhưng cần kiểm soát đường logger thực.

| Producer | Rủi ro | Hướng thay thế |
| --- | --- | --- |
| ORM SQL debug | In query params có phone/ID | Query fingerprint/template, duration, SQLState. |
| Database slow query logs | Có thể chứa literal values trong SQL | Query shape/normalized plan và quyền/retention. |
| API exception logger | Serialize entire entity hoặc validation body | Error class, reasonCode, routeTemplate. |
| Trigger audit/history | Lưu toàn row before/after | Selective audit fields, scoped purpose, record class. |
| CDC error/DLQ | Dump message payload khi parsing fail | EventRef, schemaVersion, errorCode; bảo vệ DLQ. |
| DB monitoring/APM | Bind values, SQL text, session IDs | Metadata-only tracing, vendor controls. |
| Migration tools | DDL logs có seed data/secret | Không dùng raw production data trong migration logs. |

### Audit có thể cần độc lập debug

**Security audit** cần provenance/integrity và quyền truy cập riêng, nhưng vẫn phải tối thiểu hóa dữ liệu. Không dùng nhu cầu audit để cho phép in raw entity vào log WARN/ERROR hoặc giữ vô hạn query results.

### Các điểm cần test

Gửi synthetic request chứa token/email giả đến một flow DB, kiểm tra **stdout, ORM logger, DB log, APM, collector spool, SIEM, vendor và CI reports** trong phạm vi có thể. Nếu SDK chỉ “che trong UI” nhưng raw event đã tới vendor, chưa đạt data minimization.

## 36. NoSQL/document schema classification và schema-on-read

Mongo-like/document stores, key-value stores và data lakes có thể **không có schema vật lý cứng cho từng record**. Tuy nhiên ứng dụng vẫn có **logical schema** qua validators, DTO, API contracts, topics và dữ liệu đã được ghi.

### Các thách thức

| Thách thức | Ví dụ | Giải pháp quản trị |
| --- | --- | --- |
| **Dynamic fields** | Một document tự thêm identityNumber | Contract allowlist và unknown path review. |
| **Heterogeneous documents** | V1/V2/V3 cùng collection | Classification theo schema/version và actual content. |
| **Nested arrays** | contacts[*].email | Path wildcard/array element handling. |
| **Sparse keys** | Field chỉ có ở một số records | Sampling không chứng minh không có sensitive field. |
| **Embedded files** | Base64 PDF/ảnh trong JSON | Type/content scan hoặc giữ protection floor. |
| **Schema-on-read** | Truy vấn Parquet files/JSON objects | File-level classification, query result lineage. |
| **Indexes/search documents** | Copy text từ source sang inverted index | Derived copy classification và access/retention. |
| **TTL index/document expiry** | DB xóa tự động một số records | Cần xét replicas, backups, audit và hold. |

### Schema evolution không chỉ là DDL

Khi API nhận payload JSON, **field mới có thể vào collection mà không có migration file**. Cần CI/contract tests, production schema sampling có kiểm soát và cảnh báo unknown keys; không coi việc database chấp nhận document là approval cho field đó.

### Truy cập document-level

Document classification có thể bao gồm **category của nested fields và record-level sensitivity**, nhưng chính sách truy cập ở database/SDK có thể không hỗ trợ field masking giống SQL. Nếu không enforce được, dùng **narrow service/API, tách collection, projection hoặc giảm lưu dữ liệu**; không tự tuyên bố có policy chỉ vì gắn nhãn vào JSON Schema.

## 37. Xử lý sự cố under-classification và exceptions

**Under-classification** xảy ra khi một field có dữ liệu nhạy cảm hơn quyết định/nhãn đang dùng. Ví dụ support_note bị gắn INTERNAL nhưng có tài liệu ID hoặc production API key; người đọc được granted nội dung qua báo cáo hoặc log.

### Runbook tóm tắt

1. **Validate finding:** xác định field path, schema version, record class, source, detector coverage và tính tin cậy.
2. **Contain exposure:** hạn raw SELECT/export, disable broad BI view hoặc SaaS sync trong scope khi cần, siết key/role.
3. **Identify copies:** DB/replica/CDC, warehouse, indexes, backups, QA, logs, vendor và manual exports.
4. **Assess actual access:** principal có quyền gì, có evidence đọc/tải không; không suy vắng log là không từng bị đọc.
5. **Reclassify:** owner/authority cập nhật label và current handling, giữ historical decision/evidence.
6. **Handle secrets:** phối hợp credential owner đánh giá revoke/rotate nếu secret còn hiệu lực đã bị lộ.
7. **Remediate consumers:** sửa projections/views/RLS/masking, shrink CDC payload, update APIs/SDK defaults.
8. **Review lifecycle:** correction/deletion/retention/hold theo phạm vi; không xóa bừa audit/forensic copies.
9. **Verify:** synthetic access tests, copy-level policy reconciliation, scan coverage và destination restrictions.
10. **Prevent recurrence:** CI migration gate, unknown field detection, policy test corpus và ownership.

### Exception không thay classification

Một đội điều tra có thể cần quyền xem support_note RESTRICTED cho incidentRef cụ thể. Duyệt theo **principal, action, records, purpose, time window, destination và audit**, không hạ nhãn support_note thành INTERNAL chỉ để query chạy.

### Khi scanner không thể đọc

Một encrypted BLOB hoặc document không hỗ trợ parser cần **UNKNOWN_WITH_PROTECTION_FLOOR**. Có thể giữ private theo policy để không phá dịch vụ, nhưng không cho bulk export/QA restore rộng như thể đã được scan sạch.

## 38. Metrics và monitoring của chương trình Schema classification

Đừng đánh giá thành công chỉ bằng số lượng cột đã gắn label. Cần đo **độ bao phủ, độ chính xác, hiệu quả cấp quyền và khả năng quản lý bản sao**.

| Metric | Ý nghĩa | Phát hiện vấn đề |
| --- | --- | --- |
| **Schema inventory completeness** | Tables/views/fields/JSON paths có owner và version | Một số schema/partitions không có catalog. |
| **Field classification coverage** | Tỷ lệ field đã có category/label/decision | Field mới không qua review. |
| **UNKNOWN field count** | Trường/JSON paths chưa xác minh | Content ngoài contract hoặc parser lỗi. |
| **Scan coverage by category** | Tỷ lệ scope detector thực sự kiểm tra | Metadata-only scan bị hiểu thành full scan. |
| **Under-classification findings** | Field/record nhạy cảm hơn nhãn đang dùng | Owner review và runtime restrictions chậm. |
| **Source schema to catalog drift** | DDL revision khác catalog | Migration không cập nhật classification. |
| **Unknown consumers** | Views, jobs, CDC/SaaS chưa có purpose/owner | Shadow data pipeline. |
| **SELECT-star high-risk paths** | Queries/DTO/ETL có thể tự kéo cột mới | Data minimization bị phá khi schema đổi. |
| **Sensitive field export count** | Export raw thuộc scope có kiểm soát | Bulk export ngoài purpose. |
| **Cross-tenant data access violations** | Rows tenant B lộ cho A | Query/RLS/role context sai. |
| **RLS/column permission drift** | Runtime grants không theo policy | Broad role, owner/bypass hoặc view. |
| **Masking bypass findings** | Raw table/backup/file dễ đọc ngoài view | Data plane khác SQL layer. |
| **Copy-level label coverage** | Replica/backup/warehouse có current handling | Data copies không có owner/retention. |
| **Retention rule coverage** | Record classes có trigger/policy/hold | Giữ vô hạn hoặc xóa nhầm. |
| **Restored deleted-record findings** | Record đã xóa được phục vụ sau restore | Không apply current decision ledger. |
| **DB log PII leak findings** | SQL params/errors chứa raw PII/secret | Logger/agent/collector chưa tối thiểu. |
| **Classification review turnaround** | Thời gian xử lý findings/migrations | Bottleneck làm developer bypass. |
| **Policy decision evidence coverage** | Nhãn có provenance, approval và runtime test | Tag-only governance. |
| **New sensitive data category discovery** | Data category mới từ free text/JSON | Taxonomy hoặc contracts chưa theo kịp. |
| **Exception age and scope** | Exemptions còn tồn tại quá nhu cầu | Permission creep. |

### Metrics cũng phải tối thiểu hóa

Không tạo monitoring labels là **email, phone, citizen ID hoặc raw customerRef**. Dùng **datasetRef, categoryRef, policyRef, schemaVersion, service, outcome** và aggregate counts. Nếu cần điều tra một subject, phải qua case-scoped data access và audit riêng.

### KPI có thể gây lệch

“100% column đã được gắn tag” vẫn không chứng minh scanner đã đọc content hoặc RLS đang chặn tenant khác. “Không có PII findings” có thể do chưa scan encrypted JSON. Đo đồng thời **field accuracy, coverage confidence, effective denial tests và data flows**.

## 39. Ma trận kiểm thử Schema classification

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Database mới có bảng nhưng chưa có catalog | RESTRICT/REVIEW cho high-risk sharing. |
| New VARCHAR column contact_phone | Migration gate yêu cầu category/label/owner. |
| Cột tên state nhưng chứa ID number giả | Content finding + owner review, không dựa tên. |
| Column kiểu UUID chứa customerRef | Nhận diện linkability, không auto PUBLIC. |
| Nested JSON thêm $.identity.documentNo | Unknown path bị reject/quarantine/review. |
| JSON array chứa nested email | Scanner/contract kiểm tra wildcard path. |
| Free text notes chứa production-like synthetic token | Incident/secret category route; không log canary. |
| Encrypted BLOB không scan được | DECRYPT_UNAVAILABLE, không tự hạ nhãn. |
| Scanner chỉ kiểm tra sample 10% | Coverage ghi đúng 10%, không báo toàn dataset CLEAN. |
| DDL rename giữ semantic field | Preserve stable fieldRef/decision mapping sau review. |
| DDL rename làm đổi nghĩa | Không tự kế thừa nhãn theo tên gần giống. |
| ALTER type enum sang TEXT | Review khả năng free text nhạy cảm mới. |
| DROP COLUMN có historical backups | Giữ nhãn cho copies cũ, xử lý lifecycle riêng. |
| New view dùng SELECT * | Contract test phát hiện field mới bị lộ. |
| Materialized view chứa phone raw | View được inventory như copy và bảo vệ theo nội dung. |
| View đã mask nhưng role có raw table SELECT | Effective access test FAIL. |
| Role chỉ có column SELECT được duyệt | Không đọc được support_note/identity_doc_ref. |
| RLS tenantRef missing | Không hiển thị hàng thuộc tenant khác. |
| Caller tự SET app.tenant_ref tùy ý | Threat model/test nhận thấy GUC không thể là trusted identity. |
| Connection pool tái sử dụng session | Tenant context được reset đúng, không rò giữa requests. |
| App role có BYPASSRLS | Access review phát hiện quyền không phù hợp. |
| Security definer routine đọc raw table | Function/ownership review và negative test. |
| Hàng thuộc tenant B cùng nhãn tenant A | A vẫn bị deny trên B. |
| Support agent được xem ticket nhưng bulk export | Action-scoped policy ngăn export ngoài purpose. |
| Phân loại bảng INTERNAL nhưng một cột RESTRICTED | Table/backup protection floor phù hợp RESTRICTED. |
| Analytics join tạo cohort một người | Inference review không auto anonymous. |
| Static masked output còn free-text PII | Không auto downgrade; transform verification fail. |
| Hash email trong export | Linkability review, không coi là anonymous. |
| Field-level encryption với key grant rộng | Quyền decrypt/recovery được review độc lập nhãn. |
| SQL error trả offending raw value | Log/exception sanitization test phát hiện. |
| ORM bind parameter TRACE bật | Không xuất plaintext email/token vào sink. |
| CDC tự phát new column | Contract/allowlist ngăn unapproved egress. |
| CDC DLQ lưu original message | Access/retention/copy inventory kiểm tra. |
| Data lake view mask nhưng raw file public | Direct storage read bị chặn, test phát hiện bypass. |
| SaaS connector yêu cầu thêm OAuth fields | Change approval kiểm tra recipient/purpose. |
| Backup full có RESTRICTED, incremental chỉ INTERNAL | Restore-point protection không hạ theo incremental. |
| Snapshot F0 trước khi source xóa contact | Restore gate reapply deletion trước serving. |
| Data correction xảy ra sau backup | Restore gate apply current corrected value/restriction. |
| Legal hold áp một subset | Không xóa trái hold hoặc giữ cả database vô hạn không review. |
| QA muốn raw production restore | Hạn chế hoặc yêu cầu isolated approval; ưu tiên synthetic. |
| Catalog stale khi schema deploy mới | Reclassification/release gate không mở export. |
| Source label registry unavailable | Sensitive export fail-safe, không cho qua bằng tag cũ. |
| Copy được gửi sang region không duyệt | Destination policy deny hoặc review. |
| Data owner yêu cầu hạ nhãn mà không có evidence | Deny/review; giữ lịch sử decision. |
| DB admin đọc được raw data ngoài RLS | Boundary được ghi rõ, admin/JIT/audit controls độc lập. |
| Test chỉ dùng superuser | Bổ sung test với app role thực và denied identities. |
| Versioned manifest scan v1, schema v2 | Không tái sử dụng approval không khớp version. |

### Ba cấp độ test

**Unit:** classification rule composition, category/field mappings, unknown handling và stable field identity. **Integration:** migrations, ORM queries, views, column GRANT, RLS, scanners, CDC, log sinks. **End-to-end:** dùng **synthetic data**, thử identity/tenant/role/consumer thật trong môi trường được phép, kiểm tra data copies/restore và denied export.

### Vì sao negative tests quan trọng?

Chỉ test user A đọc thành công đơn hàng của A chưa đủ. Cần chứng minh **A không đọc B**, support không thấy giấy tờ RESTRICTED, analyst không bypass view qua raw file, backup operator không phát hành full DB dump cho QA, và parser error không dump sensitive JSON vào log.

### Giới hạn verification

Một test với 10 records giả có thể chứng minh **policy routing**, không chứng minh data discovery đã bao phủ toàn production. Một scanner phát hiện token giả không chứng minh mọi format secret trong free text được nhận biết. Báo cáo nên phân biệt **functional access test, content coverage và copy/retention evidence**.

## 40. Bài tập tình huống: phân loại schema cho nền tảng giao hàng

Một hệ thống Spring Boot dùng PostgreSQL phục vụ đơn hàng nhiều tenant:

~~~text
core database:
  customer_profile:
    tenant_ref, customer_ref, display_name, contact_email,
    contact_phone, delivery_address (JSONB), preferences (JSONB),
    account_state

  orders:
    tenant_ref, order_ref, customer_ref, status, sku_code,
    support_note (free text)

  identity_verification:
    tenant_ref, customer_ref, document_ref, verification_state

  order_audit:
    order_ref, before_image (JSONB), after_image (JSONB), changed_at

  event_outbox:
    event_id, event_type, payload (JSONB), published_at

  analytics:
    materialized view orders_by_region
    nightly CSV export to BI SaaS

baseline:
  only table-level labels exist
  customer_profile = CONFIDENTIAL
  orders = INTERNAL
  identity_verification = RESTRICTED
  support_note assumed INTERNAL without a content scan
  developer runs SELECT * in repository methods

database controls:
  app_role shares one database pool across tenants
  tenantRef is accepted from an HTTP header
  row policies compare tenant_ref with app.tenant_ref session GUC
  order_status_reader has a broad inherited SELECT role
  view masks contact_phone, but analytics service can read raw table
  backups include full database and WAL/PITR

data pipelines:
  Debezium-like CDC publishes entire row images to raw topic
  analytics ETL joins orders, customer and device data
  CRM SaaS integration receives order and contact payload
  support AI tool can retrieve support_note and ticket attachments

recent changes:
  migration adds orders.identityNumber as TEXT
  a new JSON path preferences.secondaryEmail arrives from mobile app
  source owner learns support_note sometimes contains ID photos/links
  a customer contact deletion request is approved
  source contact rows are deleted, but full snapshot F0 is older
  QA requests F0 restore for regression tests
  data owner requests external partner export of order status only

observed problems:
  catalog still has schema version 17 while DB runs 18
  data lake has unrestricted raw CDC topic access to analytics role
  support vendor can run broad SELECT customer_profile
  a DB error log contains synthetic phone and token canary
  BI export includes new identityNumber due to SELECT *

initial proposal:
  add a comment 'CONFIDENTIAL' to every database column
  keep all existing SQL roles
  rely on storage encryption and UI masking
  send F0 to QA without extra steps
  delete only active customer rows
~~~

### Yêu cầu thực hành

1. Xây **field/JSON path classification matrix** cho năm bảng, categories, labels và record classes.
2. Tính **protection floor** của orders và customer_profile, phân biệt cột, view và full backup.
3. Thiết kế **schema inventory + stable field IDs + provenance/decision version** cho schema 17/18.
4. Phân biệt **metadata discovery, content scan** và gaps ở free text/JSON/WAL.
5. Thiết kế **migration gate** cho orders.identityNumber và preferences.secondaryEmail.
6. Đề xuất query projections để không dùng SELECT * và giảm payload của API/CDC/BI.
7. Chỉ ra **tenantRef từ HTTP header và session GUC** không phải trusted authentication.
8. Thiết kế **RLS, role/column privileges, views, function access và negative tests**.
9. Đánh giá quyền raw table của analytics và support vendor.
10. Xử lý classification của CDC outbox, order_audit, warehouse join và export SaaS.
11. Phân loại F0, WAL/PITR và QA restore theo lịch sử source labels/decisions.
12. Thiết kế xử lý **contact deletion**, transaction retention và scoped legal hold nếu có.
13. Xây **logging/privacy incident response** cho canary trong DB error logs.
14. Đề xuất **metrics, tests, owner và evidence** để kết luận remediation đã có hiệu lực.

## 41. Hướng giải tham khảo cho tình huống

### Bước 1 – Phân loại từng field thay vì nhãn bảng chung

**contact_email, contact_phone, delivery_address và secondaryEmail** thuộc CONTACT/LOCATION, cần handling phù hợp CONFIDENTIAL theo ví dụ; identityNumber và document_ref thuộc nhóm định danh có mức RESTRICTED; status/sku_code là thông tin vận hành theo mục đích nhưng customer_ref/order_ref có thể link tới người. **support_note và JSON payload** phải đánh dấu FREE_TEXT/UNKNOWN_DYNAMIC với protection floor bảo thủ cho đến khi đủ evidence. **orders không được giữ nhãn INTERNAL sau khi thêm identityNumber**.

### Bước 2 – Lưu manifest và schema revision có thể kiểm chứng

Ghi versioned catalog theo **stable fieldRef, sourceSchemaVersion=18, owner, category, label, purpose, record class, evidence, current handling và consumers**. Data owner review trường mới; scanner chỉ cung cấp findings/coverage, không tự quyết định export. Old manifest ở schema 17 giữ cho audit nhưng không mở quyền bản schema 18.

### Bước 3 – Chặn đường egress trước khi phát data mới

Đưa new identityNumber vào **classification/migration gate**; nếu chưa có approval, không tự publish qua CDC/outbox hoặc BI export. Thay SELECT * bằng explicit columns cho từng purpose. Partner chỉ cần order status thì dùng **scoped projection** có tenant/recipient/purpose checks, không chuyển full orders row hoặc customer contact.

### Bước 4 – Sửa tenant isolation và permissions

Không chấp nhận tenantRef từ HTTP header như nguồn sự thật nếu caller có thể giả mạo. Ứng dụng xác thực principal và lấy tenant scope từ trusted authorization context; DB pool thiết lập/reset context theo transaction nếu dùng RLS. Kiểm tra **role memberships, BYPASSRLS, table-level grants, view owners và vendor SELECT**; thu hẹp raw table read của analytics/vendor, chỉ cung cấp approved view/API.

### Bước 5 – Xử lý free text và JSON

Scan support_note, order_audit.before_image/after_image, outbox.payload và preferences.* theo quyền/coverage phù hợp. Nếu free text chứa liên kết tài liệu hoặc secret, đánh giá **data classification + source/copy exposure**, rotate credentials khi cần, hạn raw logs và các đường AI/RAG access. Không coi mọi TEXT vô hại hoặc quét được 10% là full coverage.

### Bước 6 – CDC, warehouse và SaaS

CDC raw stream chứa before/after rows và có thể cả identityNumber; phân loại theo field nhạy cảm nhất trong scope, hạn quyền, retention và DLQ. Curated event dùng **allowlist**, không phát toàn row; warehouse joins được đánh giá khả năng linkability. BI CSV có **manifest/output classification và copy lineage**; OAuth scopes của CRM SaaS giới hạn theo fields/recipient.

### Bước 7 – Historical backups và data deletion

F0 và WAL/PITR có thể giữ contact đã xóa. Không hạ nhãn F0 vì current SoR đã xử lý xong; không xóa base backup tùy tiện khi incremental còn phụ thuộc hoặc có nghĩa vụ lưu. Khi QA cần regression, ưu tiên **synthetic/verified masked dataset**; nếu restore được duyệt thì dùng private isolated environment, reapply deletion/correction/labels/ACL/secrets trước khi mở cho người dùng.

### Bước 8 – Logging và runtime verification

Tắt raw SQL parameter/error-body capture ngoài policy, không ghi token/phone vào log. Kiểm tra **ORM, DB engine, APM, collector, SIEM/vendor và backup log copies** theo khả năng. Chạy synthetic canary tests, so actual SQL GRANT/RLS/view/role privileges, negative access từ tenant khác và vendor role; đối chiếu catalog với schema 18 sau migration.

### Bước 9 – Bằng chứng hoàn tất

Đủ cơ sở báo cáo khi có **classification matrix/manifest, migration approvals, SQL projection diff, effective role/tenant tests, CDC/export verification, scanner coverage, backup/restore safeguards và copy retention evidence**. Nếu vendor mới hứa sẽ xóa dữ liệu cũ, ghi **PENDING_VENDOR_CONFIRMATION**, không báo mọi copy đã biến mất.

## 42. Anti-pattern và sai lầm phổ biến

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chỉ gắn nhãn cả DB là INTERNAL | Bỏ cột/JSON/record nhạy cảm | Field-level + protection floor. |
| Tên cột không có chữ email nên vô hại | Free text/payload vẫn chứa PII | Data meaning + content/coverage review. |
| UUID là anonymous | Có thể join ngược ra cá nhân | Linkability và purpose review. |
| INTEGER không phải PII | ID/age/location code cũng liên kết được | Context-based classification. |
| JSONB luôn INTERNAL | Dynamic paths có ID/secret mới | Contract + unknown path gating. |
| Scanner không có finding = PUBLIC | Parser/sample có giới hạn | Evidence/coverage và conservative handling. |
| Log sample raw rows trong catalog | Governance trở thành bản sao PII | Opaque refs + metadata-only evidence. |
| Ghi secret vào column comment | Catalog/DDL logs tiết lộ secret | Chỉ ghi classification refs. |
| Lấy label trung bình các cột | Một trường RESTRICTED bị bỏ qua | Table/backup protection floor hợp thành. |
| Tự hạ nhãn khi field đã masked trên UI | Raw table/backup vẫn còn | Phân biệt source và derived copies. |
| SQL SELECT * trong ETL/API | Cột mới tự chảy sang consumer | Explicit projections + schema contract. |
| Column GRANT thay RLS | Row tenant khác vẫn có thể đọc | Tenant-scoped row policies và tests. |
| RLS thay column masking | Cột nhạy cảm vẫn nằm trong rows được phép | Column rights/views và purpose. |
| Tin app.tenant_ref do client gửi | Caller có thể đổi context | Trusted identity/tenant binding. |
| Không reset session tenant trong pool | Cross-tenant leakage | Transaction-scoped context/reset và tests. |
| RLS chống được mọi admin/backup access | Owners/superuser/BYPASSRLS khác | Separate privileges/JIT/audit và restore policy. |
| VIEW đã mask nghĩa raw table không đọc được | Role kế thừa direct SELECT | Effective permission audits. |
| Hạ nhãn vì column đã mã hóa | Có thể decrypt và logs còn plaintext | Content label độc lập encryption. |
| Hash email thành anonymous | Dễ dò và link cross-datasets | Risk review/minimize/tokens có scope. |
| Không phân loại materialized views/indexes | Bản derived có thể có raw data | View/index/consumer lineage. |
| Drop column nghĩa xóa mọi dữ liệu | WAL/backup/export còn historical values | Lifecycle/copy disposition. |
| Schema rename tự mất classification | Consumer dùng fieldRef mới chưa có nhãn | Stable identities + migration mapping. |
| CDC phát toàn rows mặc định | New sensitive field lan ra analytics | Event projection + schema review. |
| DLP lỗi thì cho export thô | UNKNOWN/false negative leak | Fail-safe/restrict. |
| SaaS app có thể SELECT toàn CRM vì cần support | Recipient scope quá rộng | Field projection/service broker. |
| QA restore raw production như mặc định | Tạo kho dữ liệu nhạy cảm mới | Synthetic/masked + isolate/TTL. |
| Backup incremental mới INTERNAL hạ nhãn cả chain | Full base vẫn RESTRICTED | Restore-point classification. |
| Nhãn RESTRICTED phải giữ mãi | Nhãn không định nghĩa retention | Record class/purpose/hold/trigger. |
| Xóa SoR nghĩa xóa hết copies | Snapshots/index/CDC/log/SaaS còn | Copy lineage + evidence per copy. |
| Một role DB có SELECT là đã đúng purpose | Action/recipient/volume có thể khác | Policy by principal/action/purpose. |
| Test chỉ chạy với superuser | Không đại diện app/tenant permissions | Negative tests with real roles. |
| Rely vào comment classification để enforce | SQL engine không tự biết policy comment | Explicit IAM/SQL grants/masking/approval. |
| Chỉ đếm số field đã có label | Nhãn có thể sai/stale | Drift/coverage/effective policy metrics. |
| Under-classification thì xóa hết log/audit | Có thể phá evidence/hold | Contain + scoped incident/lifecycle review. |

## 43. Checklist tự đánh giá và kết quả học tập

- Tôi giải thích được **Schema classification** và vì sao nhãn cấp bảng/database chưa đủ?
- Tôi phân biệt **data category, confidentiality level, purpose, tenant, record class, label source và policy decision**?
- Tôi biết **schema metadata không phải chứng cứ đầy đủ về nội dung**?
- Data inventory có **database, schema, table, column, JSON path, row, view, stored procedure, index, backup và derived outputs**?
- Tôi có **data owner, stable fieldRef, schemaVersion, labelVocabularyVersion, decisionRef và evidenceRef**?
- Tôi phân loại được cột CONTACT, LOCATION, IDENTITY, PAYMENT, AUTH_SECRET, FREE_TEXT và LINKABLE_IDENTIFIER theo context?
- Tôi hiểu **column type VARCHAR/UUID/JSONB/BLOB không tự quyết định sensitivity**?
- Tôi biết vì sao **một cột RESTRICTED có thể nâng protection floor của full table backup**?
- Tôi không lấy **trung bình/đa số field labels** làm classification của một bảng hỗn hợp?
- JSON/nested array có **path allowlist, unknown field handling và versioned contract**?
- Content scan có **phạm vi, coverage, detector version, error/unsupported/decrypt state**, không chỉ CLEAN flag?
- Tôi biết **scan no findings** chưa đủ kết luận không còn PII hoặc secrets?
- Profiler không ghi raw samples vào **catalog, logs, ticket hoặc vendor** ngoài purpose?
- Tôi đã kiểm tra **FK, views, materialized views, triggers, indexes, audit history và dependencies** theo khả năng DB?
- Tôi có phân biệt **metadata introspection, content evidence và decision owner approval**?
- Một schema migration thêm/đổi/rename/drop cột có **impact review** tới APIs/CDC/BI/log/backup?
- Tôi dùng **stable field IDs/migration mappings** để không mất labels sau rename?
- Tôi biết vì sao **DROP COLUMN không tự xóa mọi historical backup copies**?
- Applications/ETL/exports có **explicit field projection**, không dùng SELECT * vô kiểm soát?
- IAM/SQL roles cấp quyền theo **action, field, row, tenant, purpose và recipient**?
- Tôi phân biệt **column-level SELECT privileges, views, RLS, dynamic masking và encryption**?
- Tôi biết **RLS không che cột** và **column GRANT không lọc rows theo tenant**?
- RLS tenant context đến từ **trusted authentication**, không phải HTTP header/session setting tự khai?
- Connection pool có xử lý **reset/context binding** để tránh lộ tenant giữa requests?
- Tôi đã xét **DB owner, BYPASSRLS, SECURITY DEFINER và admin/backup paths** như biên quyền riêng?
- Một masked view không còn đường **raw table SELECT** cho consumer không được phép?
- Tôi hiểu **mã hóa không làm giảm classification**, đặc biệt khi key/decrypt grants còn hiệu lực?
- Tokenization/hashing/aggregation có **linkability/inference assessment**, không tự anonymous?
- Schema classification được truyền tới **CDC, event bus, DLQ, warehouse, SaaS và BI query exports**?
- Raw CDC topic và underlying lake files có **access/retention controls** độc lập SQL view?
- Nếu field mới không có label, **unapproved egress bị chặn hoặc hạn chế** thay vì fail-open?
- Data category/label được xem xét lại khi **free-text findings, schema drift hoặc join output thay đổi**?
- Tôi phân biệt **artifact classification và restore-point classification** với full/incremental backup?
- Backup, WAL/PITR, read replicas, snapshots, QA clones có **label/copy lineage/owner/retention**?
- Dữ liệu đã correction/deletion hợp lệ có **reconciliation ledger khi restore**?
- Retention dựa trên **record class, purpose, trigger, valid hold và recovery dependency**, không chỉ nhãn?
- Các bản copy trong logs, exports, SaaS hoặc test có **disposition evidence** theo scope?
- DB/ORM/APM không phát **raw SQL binds, PII hoặc secrets** vào telemetry thông thường?
- Under-classification có runbook **contain, discover copies, reclassify, remediate, verify**?
- Exception theo **principal/action/resource/purpose/time**, không hạ label chung để mở quyền?
- Tôi có test **unauthorized columns, cross-tenant rows, direct raw table, SELECT *, unknown JSON, CDC drift và restore safety**?
- Tests dùng **synthetic records/secret canaries** và kiểm cả error/collector/log paths?
- Metrics theo dõi **coverage, stale decisions, label drift, runtime grants, exports, unknown consumers và copy retention**, không chỉ tổng số tags?
- Tôi hiểu **một manifest/policy YAML chỉ là thiết kế**, cần kiểm chứng quyền hiệu lực dưới identities và versions thực?
- Tôi có thể trình bày **ai quyết định, ai thực thi, ai review và bằng chứng nào chứng minh** classification đúng ở từng data scope?

### Bốn artifact nên có khi triển khai

1. **Versioned data contract & classification manifest:** nguồn, schema version, field/JSON paths, category, label, purpose, record class và owner.
2. **Consumer/lineage inventory:** views, APIs, stored procedures, CDC, exports, SaaS, backups và các bản dẫn xuất.
3. **Policy & runtime evidence:** SQL privileges/RLS/view/masking, safe default, migration gate, negative tests và drift monitoring.
4. **Lifecycle & exception register:** retention/hold/correction/deletion, restore reconciliation, vendor copies, approval và audit.

Nếu thiếu **artifact thứ nhất**, dễ gán nhãn theo tên và bỏ sót field. Nếu thiếu **artifact thứ hai**, không biết field mới đã lan tới đâu. Nếu thiếu **artifact thứ ba**, labels có thể không được enforce. Nếu thiếu **artifact thứ tư**, dữ liệu có thể bị giữ quá lâu, xóa sai hoặc hồi sinh sau restore.

**Kết quả học tập mong đợi:** người học có thể **thiết kế Schema classification** cho database quan hệ và document stores, định nghĩa taxonomy theo category/sensitivity cùng purpose và record classes; kiểm kê bảng/cột/JSON paths và data lineage; phân biệt metadata với actual content và scan coverage; xử lý schema migration, rename, view/joins và CDC drift; ánh xạ classification sang SQL GRANT, RLS, view, masking, encryption và quyền tenant; bảo vệ backups, logs, exports, SaaS và QA copies; đồng thời xây dựng **manifest JSON, policy YAML, SQL catalog, migration gate, test matrix, monitoring và tình huống thực hành** để dữ liệu được thu thập, đọc, chia sẻ, sao lưu, sửa và xóa theo **đúng phạm vi, đúng người nhận, đúng mục đích và đúng thời hạn có thể kiểm chứng**.
