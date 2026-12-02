# Message label: gắn nhãn và thực thi chính sách bảo vệ dữ liệu trên API, event và message

**Message label** là thông tin phân loại và quản trị được **gắn với một message hoặc các trường trong payload** để mô tả dữ liệu đang được chuyển: mức độ nhạy cảm, nhóm dữ liệu, mục đích xử lý, tenant/đối tượng được phép, nguồn phát, phiên bản schema, yêu cầu retention, giới hạn vùng/đích nhận và bằng chứng phê duyệt. Message có thể là **event, command, notification, kết quả xử lý bất đồng bộ, bản ghi CDC, job payload hoặc message trong hàng đợi**. Nhãn phục vụ phát hiện, định tuyến, kiểm tra tương thích và quyết định quyền; **bản thân chuỗi label không tự mã hóa, không tự chặn consumer và không làm dữ liệu biến mất sau khi hàng đợi hết TTL**.

Bài thuộc chương **API và message** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, với mục tiêu học cách **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn vòng đời**. Trong hệ thống phân tán, message thường là **bản sao mới của dữ liệu**: nó có thể được gửi cho nhiều nhóm consumer, giữ trong broker lâu hơn request HTTP, xuất hiện trong dead-letter queue, backup, stream replay và log/traces. Vì vậy việc gắn nhãn phải đi đôi với **data contract, authorization ở producer và consumer, bảo vệ đường truyền, đối soát bản sao và vòng đời**.

> **Nguyên tắc:** Không tin `sensitivity=PUBLIC` hoặc `purpose=ANALYTICS` do caller tự gửi. Nhãn có thể được ghi vào metadata, header, envelope hoặc registry, nhưng **quyết định truy cập cuối cùng dựa trên nhãn được xác minh, danh tính/thẩm quyền nguồn phát, payload/schema thật, mục đích và quyền của người nhận**. Producer bị cấp quyền gửi message không tự có quyền yêu cầu mọi consumer giải mã hoặc xuất dữ liệu Restricted.

**Mục tiêu học tập:** Sau bài này, người học có thể phân biệt message label với routing key, message header, schema metadata và trust claim; thiết kế taxonomy gồm sensitivity/data category/purpose/tenant/retention/geo/copy limits; quyết định nhãn cấp message và field; xây envelope/version/provenance, label propagation khi biến đổi/fan-out; áp policy tại API–producer–broker–consumer–export; quản lý schema drift, event replay, retry/DLQ, CDC, deletion/tombstone, encryption, audit và retention; xây mẫu YAML, JSON, Java/Spring Boot, SQL registry, Mermaid, negative tests, case study và checklist.

**Giới hạn:** Các mã định danh, policy, sơ đồ, API/event mẫu, lịch giữ dữ liệu và code dưới đây là **minh họa**, không mặc nhiên là cú pháp production của một broker hoặc quy định pháp lý. Kafka headers, RabbitMQ properties, cloud queue/message attributes, CloudEvents, schema registries và hệ quản trị SaaS **khác nhau về kiểu dữ liệu, dung lượng metadata, quyền, khả năng lọc, cách lưu bản sao và tính tương thích**. Hãy xác minh phiên bản và control plane/data plane của sản phẩm cụ thể. Chưa thực hiện Content QA chuyên môn ở bước STEP 6.

## 1. Tại sao message cần label riêng?

Một HTTP request có thể lấy `delivery_phone` để giao hàng, rồi service vô tình phát một event `OrderUpdated` chứa toàn bộ entity `Order`. Event được chuyển cho Warehouse, Search, Support, Fraud, Notifications và hệ thống tích hợp đối tác; nhiều consumer **không cần số điện thoại**, nhưng đã nhận và có thể lưu nó. Việc database đã gắn nhãn cột `delivery_phone=RESTRICTED` không bảo đảm event serializer hay broker hiểu hoặc giữ đúng nhãn.

Các câu hỏi cần trả lời:

1. Message cụ thể chứa **nhóm dữ liệu gì**, kể cả field nested, attachments và URLs?
2. **Nguồn nào có quyền phát** loại message này cho topic/queue?
3. Message là **business event, command, notification, telemetry hay CDC**; quyền của từng loại khác nhau ra sao?
4. Ai được **nhận metadata**, ai được **xem plaintext hoặc raw payload**?
5. **Mục đích** của từng consumer là gì; có thật sự cần mọi field không?
6. Một **tenant hoặc subject** có thể bị suy ra qua key, header, trace ID hoặc correlation ID không?
7. Nhãn có bị **sửa/hạ khi relay, transform, retry hoặc đưa vào DLQ** không?
8. Bản copy nào tồn tại ở **broker retention, consumer database, search index, cache, backup, object export, APM**?
9. Message còn khả dụng sau **xóa dữ liệu hoặc thay đổi quyền** ở nguồn không?
10. Khi event schema thêm field mới, **consumer cũ có nhận dữ liệu chưa được phân loại** không?

**Message label hỗ trợ quyết định “được nhận, được đọc, được lưu và được chuyển tiếp ở mức nào”**, không thay thế kiểm soát phạm vi dữ liệu ngay lúc tạo event.

## 2. Các khái niệm thường bị nhầm lẫn

| Khái niệm | Ý nghĩa | Không tự bảo đảm |
| --- | --- | --- |
| **Message label** | Nhãn phân loại/quản trị về message và payload. | Quyền truy cập thực tế được thực thi. |
| **Payload field label** | Nhãn ở từng trường/path, ví dụ `contact.phone=RESTRICTED`. | Broker tự mask field cho consumer. |
| **Header/attribute/property** | Vị trí mang metadata trong giao thức. | Tính xác thực, bí mật hay integrity của nhãn. |
| **Routing key/partition key** | Chọn queue, partition hoặc nhóm xử lý. | Nhãn bảo vệ và tenant isolation. |
| **Schema ID/version** | Quy định cấu trúc và cách giải mã message. | Mọi field trong dữ liệu có classification đúng. |
| **Event type** | Tên sự kiện, như `OrderShipped`. | Chỉ đúng trường cần thiết được phát. |
| **Correlation/trace ID** | Liên kết xử lý và quan sát. | Anonymity; ref có thể liên kết với một người. |
| **Tenant/subject ref** | Ràng buộc phạm vi xử lý. | Caller được quyền tự nhận tenant đó. |
| **Purpose ref** | Mục đích đã được duyệt trong registry. | Consumer thực sự có assignment phù hợp. |
| **Retention policy ref** | Tham chiếu chính sách lưu/xóa. | Broker/topic đã cấu hình đúng TTL/compaction. |
| **Encryption key ID** | Thông tin nhận diện khóa/tiền tố crypto. | Chỉ consumer được phép mới decrypt. |
| **Policy decision/approval ref** | Bằng chứng quyết định từ nguồn có thẩm quyền. | Approval còn hợp lệ cho phiên bản payload mới. |

**Khác biệt quan trọng:** Một producer gửi header `x-data-classification: restricted` là **cung cấp metadata**, chưa phải đã gắn chính sách ở broker hoặc consumer. Một message được broker nhận không có nghĩa publisher đã được xác thực về **purpose, tenant, mọi field và target recipient**.

## 3. Taxonomy nhãn theo nhiều chiều độc lập

Một schema label nên có **các giá trị rõ ràng và được quản lý theo version**, tránh nhét mọi ý nghĩa vào chuỗi `restricted-prod-eu-365d`.

| Nhãn logic | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `sensitivity` | Mức độ nhạy cảm tổng thể? | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. |
| `data_categories` | Chứa loại dữ liệu nào? | `ORDER_TRANSACTION`, `PERSONAL_CONTACT`, `FINANCIAL_REF`. |
| `purpose_ref` | Được phép dùng vào mục đích gì? | `FULFILLMENT`, `SECURITY_INVESTIGATION`. |
| `tenant_scope_ref` | Thuộc tenant hoặc tập tenant nào? | Opaque tenant scope từ IAM/catalog. |
| `subject_scope_ref` | Ràng buộc với subject/hồ sơ nào? | Opaque record/subject ref, khi cần và có quyền. |
| `source_asset_ref` | Nguồn/sở hữu nào tạo dữ liệu? | Reference tới catalog, không raw URL. |
| `schema_ref/version` | Phân loại áp cho cấu trúc nào? | `order_shipped_v4`. |
| `classification_decision_ref` | Ai phê duyệt, khi nào, theo chứng cứ nào? | `decision_demo_042`. |
| `allowed_recipient_policy_ref` | Nhóm consumer/recipient có quyền? | `shipment_consumers_v3`. |
| `geo_policy_ref` | Có giới hạn region/account/processor? | `approved_messaging_regions_v2`. |
| `retention_policy_ref` | Giữ trong broker/target bao lâu và vì sao? | `contact_delivery_events_v2`. |
| `integrity/issuer_ref` | Định danh nhãn đáng tin từ đâu? | Policy/issuer identity reference. |
| `review_state` | Nhãn đã duyệt hay vẫn pending? | `APPROVED`, `REVIEW_REQUIRED`. |
| `content_version_ref` | Phiên bản payload chịu approval? | `event_payload_v4_opaque`. |

Các cấp độ nhạy cảm trên là **vocabulary minh họa**; doanh nghiệp phải xác định taxonomy cụ thể. `UNKNOWN` hoặc thiếu nhãn **không đồng nghĩa `PUBLIC`**. Khi sensitivity đã được xác định, vẫn phải xem **purpose và recipient**: `CONFIDENTIAL` không tự có nghĩa mọi internal consumer đều được đọc.

### Label có thể bị giới hạn bởi broker

Header/message attributes có thể có giới hạn kích thước và kiểu dữ liệu. Đừng copy toàn bộ chứng cứ/quyết định phân loại vào message header. Đặt **opaque refs và version** trong message, duy trì thông tin chi tiết tại **trusted policy/catalog registry**, xác minh ở consumer PEP.

## 4. Mức gắn nhãn: topic, message, field, attachment, derived artifact

| Cấp | Dùng khi nào | Điểm mù |
| --- | --- | --- |
| **Cluster/account** | Default security/region và infrastructure owner. | Không biết dữ liệu từng topic/tenant. |
| **Topic/queue/stream** | Security floor cho tất cả messages trên resource đó. | Mixed content và payload version mới. |
| **Message/envelope** | Phân loại mỗi sự kiện/command khi cùng topic hỗn hợp. | Không tự mask một field Restricted cho consumer. |
| **Payload field/JSON path** | `contact.phone` Restricted, `status` Internal. | Broker không tự enforce field-level; cần producer projection. |
| **Record/subject/tenant scope** | Định tuyến quyền theo khách/tenant/hồ sơ. | Nhãn do caller tự đặt có thể bị giả mạo. |
| **Batch/chunk** | Messages chứa nhiều records. | Một record nhạy cảm có thể khiến toàn batch cần restricted controls. |
| **Attachment/blob reference** | File trong object storage, URL, document. | Reference không tự truyền file label/permissions/retention. |
| **Derived message/output** | Masked hint, aggregate, export, retry, DLQ. | Transformation/recipient có thể đổi sensitivity và lifecycle. |

### Nhãn tổng thể và nhãn từng trường

Nếu event chứa `status=SHIPPED` (Internal), `order_ref` (Confidential) và `delivery_phone` (Restricted), **message-level sensitivity floor** phải phù hợp với dữ liệu nhạy cảm nhất được chuyển, không lấy trung bình. Nhưng một consumer `Finance` không cần raw phone; cách tốt hơn thường là **message contract tách theo purpose** hoặc **producer-side projection**, thay vì gửi raw Restricted event cho mọi subscriber rồi trông chờ họ tự xóa field.

### Batch hỗn hợp

Nếu một batch chứa records từ tenant A và B, **không thể chỉ gắn `tenant=A` rồi chia sẻ cả batch**. Tách batch theo tenant/purpose hoặc dùng trusted per-record authorization trước khi phát, và bảo vệ batch bằng mức nhạy cảm cao nhất của dữ liệu thật.

## 5. Một ví dụ event envelope có nhãn quản trị

Mẫu JSON dưới đây **không phải định dạng chuẩn bắt buộc**, và các giá trị `demo` không là thông tin khách hàng thật. Payload đã được tối thiểu hóa cho consumer hậu cần.

```json
{
  "message_id": "evt_demo_6d1",
  "event_type": "ShipmentReady",
  "event_schema_ref": "shipment_ready.v4",
  "occurred_at": "2026-11-30T08:00:00Z",
  "producer_ref": "shipping_service",
  "tenant_scope_ref": "tenant_opaque_demo_a",
  "order_ref": "order_opaque_demo_14",
  "label": {
    "schema_version": 3,
    "sensitivity": "RESTRICTED",
    "data_categories": [
      "ORDER_TRANSACTION",
      "PERSONAL_CONTACT"
    ],
    "purpose_ref": "SHIPMENT_FULFILLMENT",
    "classification_decision_ref": "label_demo_104",
    "recipient_policy_ref": "shipping_workers_v2",
    "retention_policy_ref": "delivery_workflow_v3",
    "geo_policy_ref": "messaging_approved_regions_v2",
    "source_asset_version_ref": "orders_schema_v23",
    "decision_state": "APPROVED"
  },
  "data": {
    "shipment_ref": "shipment_opaque_demo_07",
    "delivery_phone": "+00-000-000-demo"
  }
}
```

**Đọc đúng ý nghĩa:** Nhãn cho biết điều gì **được khai báo và phê duyệt theo registry**, nhưng consumer phải **xác thực nguồn, ràng buộc tenant, kiểm quyền/assignment, kiểm field contract và khóa/phiên bản**. Một người tự tạo JSON trông giống mẫu không tự có quyền gửi vào topic production. Mã `delivery_phone` là synthetic; production cần bảo vệ raw field khi thực sự bắt buộc.

### Một event dành cho analytics nên khác

```json
{
  "message_id": "evt_demo_aggregate_1",
  "event_type": "DailySalesAggregateReady",
  "event_schema_ref": "daily_sales_aggregate.v2",
  "label": {
    "sensitivity": "CONFIDENTIAL",
    "data_categories": ["AGGREGATE_SALES"],
    "purpose_ref": "APPROVED_SALES_REPORTING",
    "classification_decision_ref": "label_demo_105",
    "decision_state": "APPROVED"
  },
  "data": {
    "period": "2026-11-29",
    "order_count": 1250,
    "total_amount_minor": 91500000,
    "currency": "VND"
  }
}
```

Một aggregate không tự là `PUBLIC`: phải kiểm **quy mô nhóm nhỏ, khả năng join và tái nhận diện, quyền người nhận, thời gian, nguồn và method transformation**. Nội dung của ví dụ chỉ minh họa cấu trúc.

## 6. Message label khác routing header và partition key

Broker thường có metadata để chuyển thư; không phải metadata nào cũng có giá trị an toàn.

- **Topic/queue name:** xác định kênh, có thể ràng IAM ở mức resource nhưng không biết category từng field.
- **Routing key:** giúp chọn exchange binding/queue, không phải proof of recipient authorization.
- **Partition key:** ảnh hưởng thứ tự và partition distribution, đôi khi bị dùng với customer/email; **không đặt raw PII/secret** ở đây.
- **Correlation ID:** hỗ trợ tracing, có thể liên kết nhiều actions của một người; không giả định vô danh.
- **Trace/baggage attributes:** có thể được chuyển tiếp qua nhiều service và APM; không đặt full label chứa dữ liệu nhạy cảm hoặc bearer grants.
- **Message header:** là phương tiện mang label reference/type/version, không chứng minh label được ký hoặc bảo vệ.
- **Payload schema ID:** giúp decode/validate, nhưng một schema có thể vẫn chứa field Restricted.

**Routing theo label chỉ là bước chọn đường**, còn **recipient permission và payload projection** phải được kiểm đúng nơi. Một Kafka consumer có quyền đọc topic đã có khả năng lấy records nếu không có lớp enforcement khác; không giả định Kafka headers tự thực thi ABAC theo từng record.

## 7. Tránh PII và secret trong header/labels

Thông tin header thường dễ xuất hiện trong **broker diagnostics, interceptor logs, traces, DLQ error details, monitoring, audit, third-party connectors hoặc message dumps**. Vì vậy không nên dùng:

```text
customer_email=customer@example.org
phone_number=+84-...
access_token=eyJ...
full_delivery_address=...
subject_lookup_key=raw-national-id
signed_download_url=https://.../?secret=...
free_text_case_notes=...
```

Thay bằng:

```text
tenant_scope_ref=tenant_opaque_demo_a
subject_scope_ref=subject_opaque_demo_14
data_category=PERSONAL_CONTACT
sensitivity=RESTRICTED
purpose_ref=SHIPMENT_FULFILLMENT
label_decision_ref=decision_demo_104
schema_ref=shipment_ready.v4
```

**Opaque ID vẫn có thể là dữ liệu liên kết được** nếu actor có mapping table hoặc join với logs. Header refs cần classification/ACL/retention tương xứng. Không nhúng bằng chứng phân loại, raw match DLP, full SQL queries hay secrets vào nhãn để “giúp audit”.

## 8. Nguồn nhãn đáng tin: ai phát, ai duyệt, ai có thể sửa?

Một message có thể đi qua API gateway, service producer, transform worker, proxy, bridge và subscriber trước khi dùng. Cần xác định **issuer authority** và **những thành phần được phép thay đổi nhãn**.

| Chủ thể | Được làm | Không nên mặc định |
| --- | --- | --- |
| **Client/API caller** | Gửi dữ liệu nghiệp vụ trong request được xác thực. | Tự phê duyệt `PUBLIC` hoặc purpose. |
| **Business producer** | Tạo event theo approved data contract và trusted context. | Hạ nhãn source hoặc copy field ngoài purpose. |
| **Classifier/policy service** | Đối chiếu schema/data categories và decision version. | Tự mở raw share/export khi không có owner approval. |
| **Broker/queue** | Enforce transport/resource ACL và delivery controls theo sản phẩm. | Hiểu nhãn field-level hoặc tự mask payload. |
| **Trusted transform worker** | Tạo derived message với lineage/trusted transform version. | Hạ sensitivity chỉ vì đã gọi hàm `mask()`. |
| **Consumer** | Xử lý trong phạm vi được duyệt, bảo vệ các bản lưu. | Sửa producer label để tự nhận quyền rộng hơn. |
| **Operator/relay** | Thực hiện kỹ thuật chuyển message theo role. | Xem plaintext và khai báo classification mới tùy ý. |
| **External partner** | Nhận contracted/projection outputs. | Truy cập raw event khác purpose và chia lại tùy ý. |

**Nhãn do publisher tự đặt không nên tự cấp quyền cho chính publisher.** Đặc biệt với multi-tenant API, phải lấy tenant ID/organization, authorized purpose, audience và classification decision từ **trusted IAM/registry/data contract**, chứ không tin headers từ HTTP request được copy sang Kafka.

## 9. Integrity, authenticity và chống label tampering

Nếu producer có thể phát `sensitivity=PUBLIC` cho payload Restricted, policy dựa riêng trên header sẽ bị bypass. Cần kết hợp:

1. **Xác thực producer identity** bằng IAM/workload identity/mTLS theo kiến trúc; broker resource grants giới hạn topic/queue.
2. **Hợp đồng event** xác định field allowlist, loại message và classification của từng field/path.
3. **Trusted label registry** lưu decision có version, source schema và authority.
4. **Đánh giá tại publish boundary**: payload/schema/tenant/purpose phù hợp label, đích được phép.
5. **Integrity của message/label** ở nơi thật sự cần, bằng cơ chế ký/envelope hoặc transport trust phù hợp và xác minh receiver; signing scheme cần thiết kế canonicalization/key rotation/replay protection chính xác.
6. **Consumer revalidation** với issuer, schema, grant, version, purpose/tenant và effective policy hiện hành.
7. **Audit** những lần downgrade/tag mutation, broker publication deny và copy/fan-out theo metadata tối thiểu.
8. **Không fallback “nếu thiếu nhãn thì Internal/Public”**; chọn restricted review hoặc deny với hành động rủi ro cao.

### Chữ ký không thay authorization

Ngay cả một message **ký đúng bởi producer hợp lệ** vẫn có thể chứa field thừa hoặc gửi sai consumer. Signature chứng minh một số thuộc tính nguồn/toàn vẹn theo cơ chế ký, **không chứng minh** người nhận có need-to-know, nhãn được gắn đúng hoặc event đã hết mục đích. Consumer cần policy ở thời điểm nhận và trước khi lưu/xuất.

## 10. Quy tắc suy ra message-level label từ field labels

Một message-level classification thường có thể tính từ **các field thật trong payload** theo taxonomy, nhưng cần phân biệt **mức độ nhạy cảm** với **quyền xử lý theo mục đích**.

Ví dụ:

| Field/path | Label nguồn | Nếu đưa vào event |
| --- | --- | --- |
| `order_ref` | Confidential/linkable ID. | Message ít nhất cần bảo vệ cho identifier. |
| `status` | Internal/business operation. | Có thể dùng event trạng thái tối thiểu. |
| `delivery_phone` | Restricted/Personal Contact. | Message chứa raw field cần Restricted controls. |
| `invoice_reference` | Confidential/Financial Record. | Chỉ consumer đối soát/chứng từ có purpose. |
| `customer_note` | Unknown/unstructured, có thể Restricted. | Không gửi raw khi chưa xác minh; review. |
| `public_template_version` | Approved Public metadata. | Không đủ để hạ các field khác. |

Với taxonomy tuyến tính, message-level floor có thể là **mức bảo vệ cao nhất** trong field set. Tuy nhiên **allowed purpose, tenant, recipient, retention và geo policies không thể suy bằng hàm max()**. Với nhiều purpose khác nhau, nên **tách message theo contract/consumer** hoặc áp policy tổ hợp đủ nghiêm trước publish.

### Inheritance và transformation

- **Copy raw:** target không được tự hạ classification so với source field labels.
- **Projection/omit:** derived message chỉ chứa approved fields có thể được review mức mới theo output thật.
- **Mask/pseudonymization:** còn có thể liên kết, không auto-Public.
- **Aggregation:** review small groups, joinability, recipient và output purpose.
- **Encryption:** bảo vệ đường/lưu trữ nhưng **plaintext logical category vẫn tồn tại**; không gắn Public chỉ vì ciphertext.
- **Format conversion:** JSON → Avro/Protobuf/CSV không làm biến mất obligations.
- **Batch split/fan-out:** từng target có purpose và quyền khác, cần classification/copy lineage riêng.
- **Attachment URL:** label cần cover attachment contents và link permission, không chỉ JSON envelope.

## 11. Nhãn có phiên bản, provenance và trạng thái phê duyệt

Một nguồn dữ liệu thay đổi schema sẽ làm quyết định cũ mất hiệu lực nếu event bắt đầu mang field mới.

```json
{
  "decision_ref": "message_label_decision_demo_104",
  "event_type": "ShipmentReady",
  "event_schema_ref": "shipment_ready.v4",
  "producer_identity_ref": "shipping_service",
  "approved_categories": [
    "ORDER_TRANSACTION",
    "PERSONAL_CONTACT"
  ],
  "sensitivity": "RESTRICTED",
  "purpose_ref": "SHIPMENT_FULFILLMENT",
  "allowed_field_paths_ref": "shipment_ready_fields_v4",
  "allowed_recipients_ref": "shipping_consumers_v2",
  "approved_payload_version_ref": "payload_contract_v4",
  "evidence_refs": [
    "schema_review_demo_17",
    "data_owner_approval_demo_21"
  ],
  "status": "APPROVED",
  "raw_personal_data_in_decision": false
}
```

Một decision ref không tự hợp lệ vĩnh viễn. Consumer/publisher PEP phải xác minh **issuer, approval state, content/schema version, purpose, recipient và expiry/review conditions**. Nếu producer vừa thêm `delivery_address` vào v5, không dùng decision của v4 để gửi cho consumer v5 mà chưa cập nhật đánh giá.

### Phân biệt các trạng thái

- `UNLABELED`: chưa có nhãn đáng tin; không Public mặc định.
- `CANDIDATE`: scanner/contract đề xuất, chưa approved.
- `APPROVED_VERSIONED`: nhãn được duyệt cho exact contract/version.
- `STAGED_PENDING_ENFORCEMENT`: registry có nhãn nhưng PEP chưa áp.
- `ACTIVE_VERIFIED`: kiểm actual publishing/consuming controls trong scope.
- `DRIFT_DETECTED`: schema/payload/header/consumer grants không còn khớp.
- `QUARANTINED`: không cho xử lý/forward nhạy cảm khi chưa phân loại.
- `SUPERSEDED`: decision đã bị thay, cần check replays/backfills.

## 12. Kiến trúc PEP trên toàn vòng đời message

```mermaid
flowchart LR
    C["API client / upstream system"] --> A["API authn + purpose/tenant verification"]
    A --> PROD["Producer: field allowlist + trusted label"]
    REG[("Data contracts / label registry / approvals")] --> PROD
    PROD --> PUB["Publish PEP: schema, audience, geo, classification"]
    PUB --> BRO[("Broker: ACL / encryption / retention")]
    BRO --> CON["Consumer PEP: issuer, scope, purpose, version"]
    REG --> CON
    CON --> MIN["Projection / restricted processing"]
    MIN --> DST[("Consumer DB / search / export")]
    CON --> RET["Retry / DLQ / quarantine policy"]
    RET --> BRO
    MIN --> AUD[("Metadata-only audit & lineage")]
    RET --> AUD
    DST --> LIFE["Retention / deletion / restore guards"]
    LIFE --> AUD
```

**Publisher PEP** kiểm quyền được phát và payload hợp đồng; **broker PEP** thực thi resource permissions theo khả năng sản phẩm; **consumer PEP** kiểm label và quyền nhận/đọc/ghi; **downstream PEP** giới hạn dữ liệu lưu và chia sẻ. Không dùng duy nhất một rule tại API ingress rồi cho messages chạy tự do trong toàn hệ.

### Nếu broker không hỗ trợ field-level ABAC

Cần **tách topics/queues theo purpose/sensitivity**, mã hóa field/end-to-end được duyệt, dùng trusted projection producers, consumer access gateways hoặc không phát raw event tới nhóm consumer không cần. Không ghi policy “broker filters phone for finance” nếu Kafka/RabbitMQ deployment hiện tại không có cơ chế ấy.

## 13. API → message: không bê nguyên request hoặc entity sang event

Một lỗi phổ biến trong Spring Boot:

```java
// Anti-pattern: serializes a full entity containing fields not needed
// by the consumer, including contact, notes or credentials.
kafkaTemplate.send("orders.events", orderEntity);
```

Nếu `OrderEntity` thêm `shipping_phone` hoặc `support_note`, serialization có thể đưa field mới vào event ngoài purpose, dù controller DTO đã bỏ. **Message contract phải là loại dữ liệu riêng và có allowlist**, không dùng JPA entity cho event raw mặc định.

### Event theo purpose

- `OrderStatusChanged`: `order_ref`, `status`, `occurred_at`; không chứa phone/address.
- `ShipmentReady`: `shipment_ref`, contact tối thiểu cho đúng shipping consumer; Restricted.
- `InvoiceFinalized`: invoice reference/amount/currency; không đính contact không cần cho hóa đơn.
- `CustomerContactCorrection`: chỉ tới consumer có nhiệm vụ cập nhật contact, với retention và replay guards.
- `DailySalesAggregateReady`: số liệu tổng hợp cho BI, không raw rows.

**Tách event theo purpose không có nghĩa tự tách microservices mới**. Producer có thể phát nhiều message schemas từ cùng bounded service khi có ownership/authorization tốt; quan trọng là **field set, consumer group, retention, tenant và label** thực tế.

## 14. Producer publish gate: các kiểm tra bắt buộc

Một publish flow được bảo vệ nên:

1. Xác thực **workload identity/producer principal** và quyền publish vào topic/queue.
2. Lấy **trusted tenant, source data category, purpose và asset/schema version**.
3. Chọn **event contract đã được duyệt** cho nghiệp vụ, không serialize arbitrary object.
4. Xây payload bằng **field projection allowlist**, tránh raw fields thừa.
5. Validate schema + required fields, cấm unknown fields với high-risk contracts khi phù hợp.
6. Lấy **message label decision** có issuer/version, kiểm category/purpose.
7. Kiểm **destination topics, consumer audiences, account/region, retention** có được phép.
8. Áp encrypt/transport/broker ACL theo policy và tách quyền KMS.
9. Ghi minimal publish audit theo message ref/decision/purpose/outcome, không payload.
10. Dùng outbox/transactional publish pattern khi cần consistency, nhưng giữ **đúng nhãn ở outbox**.
11. Kiểm **retry/idempotency** không tự hạ label, đổi destination hoặc tạo shadow copy.
12. Nếu không thể enforce mandatory obligations, **deny/quarantine action rủi ro cao**, không fallback raw event không nhãn.

**Lựa chọn giữ high-availability** phụ thuộc nghiệp vụ: không phải mọi validation failure đều phải chặn giao hàng tức thì, nhưng cần **degraded mode được duyệt** (ví dụ queue isolated tối thiểu) thay vì public publish hoặc bỏ nhãn.

## 15. Consumer PEP: được subscribe chưa chắc được xử lý mọi payload

Một consumer có quyền kết nối vào topic vẫn cần kiểm **dữ liệu trong từng loại event có phù hợp approved purpose và tenant/recipient** trước khi giải mã, xử lý hoặc lưu.

### Consumer validation theo thứ tự

1. **Xác thực nguồn truyền và producer identity** theo trust model; không tin `producer_ref` chỉ là chuỗi payload.
2. Đối chiếu **event type/schema/version** với allowlist của consumer.
3. Lấy **trusted label decision** theo asset/schema/version/issuer và xác minh state.
4. Kiểm **sensitivity, categories, tenant scope và purpose** của event với quyền/assignment consumer.
5. Kiểm **geo/destination/recipient policy**, đặc biệt external SaaS và cross-account sinks.
6. Kiểm **payload field contract**; field mới/không biết phải được xử lý theo chính sách, không tự bỏ qua khi vẫn lưu raw.
7. Giới hạn **field projection và record scope** trước khi ghi database/search/export.
8. Kiểm idempotency, event ordering/deletion ledger để không ghi đè quyết định mới bằng record cũ.
9. Ghi **audit metadata**, không raw payload, nhãn do bên ngoài tự khai hay credential.
10. Khi không thể xác minh, dùng **restricted quarantine/error channel** đúng quyền/TTL; không trả dữ liệu thô vào shared DLQ.

### Ba kết quả cần phân biệt

| Decision | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| `PERMIT_SCOPED` | Consumer có đủ quyền và obligations enforce được. | Chỉ lấy fields được duyệt, tiếp tục. |
| `DENY` | Recipient, purpose, tenant hoặc schema không phù hợp. | Không xử lý payload; audit metadata và quarantine/alert theo policy. |
| `REVIEW_REQUIRED` | Thiếu nhãn đáng tin, schema mới, policy registry unavailable. | Không silently accept; restricted queue/controlled retry. |

**Không mặc định “không deserialize được = message vô hại”**; raw bytes có thể vẫn nằm trong broker, DLQ, exception logs. Cần policy lỗi có thông tin tối thiểu và owner để xử lý.

## 16. Kafka: topic ACL, record headers, partitions và nhãn

Kafka hỗ trợ **record key/value, headers và partition/topic configuration**. Trong một triển khai thông thường:

- **ACL/RBAC ở topic/cluster** bảo vệ publish/consume theo cơ chế và cấu hình broker.
- **Headers** mang metadata bytes/keys, thường do producer ghi và có thể được relay/transform xử lý; không tự là source-of-truth bảo mật.
- **Partition key** ảnh hưởng ordering/partition affinity, không nên chứa raw email/phone hoặc secret.
- **Consumer group** cho phép nhiều ứng dụng xử lý các event được phân quyền ở topic; không mặc định giới hạn theo per-record label.
- **Retention/compaction** quyết định cách bản ghi còn trong log; không tự giải quyết dữ liệu đã copy sang downstream.
- **Connectors/mirroring** có thể copy header khác nhau hoặc thay metadata; cần kiểm behavior của từng connector/format.

### Vì sao một topic hỗn hợp Restricted/Public khó bảo vệ?

Nếu cả `OrderStatusChanged` và `ShipmentReady` chứa phone dùng chung một topic và Finance có `READ` topic để tính doanh thu, **Finance có thể nhận raw Restricted message** trước khi application filter. Code `if(label==RESTRICTED) skip` trong consumer **không loại bỏ rủi ro đã phân phối raw payload** tới process/service identity đó.

### Các lựa chọn thiết kế

| Mô hình | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| **Topic theo purpose/sensitivity** | Broker ACL dễ enforce giữa các consumer. | Nhiều topics, cần ownership/schema/copy catalog. |
| **Shared topic + consumer filter** | Giữ kiến trúc đơn giản khi tất cả consumer được phép raw. | Không phù hợp nếu có consumer không được phép đọc một số records. |
| **Trusted projection topic** | Raw shipping topic → safe finance aggregate topic. | Transform phải được phép đọc raw và được audit/version. |
| **Field encryption cho recipient cụ thể** | Giảm plaintext exposure ở broker/consumer không có key. | Quản lý key recipients, metadata leakage, no unauthorized processing. |
| **Gateway kiểm quyền trước delivery** | Có thể áp policy per message ở boundary riêng. | Phải bảo đảm không có broker bypass và xử lý latency/scale. |

**Không tuyên bố Kafka header tự cấp/thu hồi quyền per-record**. Có những sản phẩm/add-on/proxy hỗ trợ cơ chế bổ sung, nhưng phải kiểm chính xác implementation và đường bypass.

### Một số dữ liệu nhạy cảm ngoài value

- Kafka key chứa `customer_email` hoặc `phone` vẫn là PII dù value đã mask.
- Header `tenant-id` hoặc `trace-parent` có thể liên kết người/phiên.
- Topic name `fraud-investigation-customer-X` có thể tiết lộ dự án nhạy cảm.
- Failed record content có thể xuất hiện trong **deserialization exception, consumer error handler, DLQ headers** nếu cấu hình logging sai.
- Mirror/backup/retention có thể giữ records cũ độc lập với source DB.

## 17. RabbitMQ, managed queues và CloudEvents: cùng mục đích, khác capabilities

### RabbitMQ/AMQP theo ý niệm

Message có **body, properties/headers, exchange, routing key, queue**. Exchange routes không phải business authorization engine. Consumer có quyền đọc queue được nhận message theo routing, nên:

- Tránh dùng chung queue raw Restricted với nhóm consumer chỉ cần Internal.
- Kiểm exchange/queue permissions, user/vhost, TLS, connection identities và consumer privileges.
- Header `sensitivity` là metadata từ publisher; muốn đáng tin cần producer controls hoặc trusted signing/validation.
- TTL, dead-letter exchange, retry queues và queue length policies **có thể tạo nhiều bản** có nhãn/quyền khác nhau.
- Không mặc định DLX hoặc shovel/federation/bridge giữ chính xác mọi label, key, header và security obligations; kiểm thử connector thật.

### Managed queues và pub/sub

Với cloud queue, managed pub/sub, event bus, webhook delivery hoặc SaaS event integrations, phải lập **capability matrix**:

| Khả năng | Câu hỏi kiểm tra |
| --- | --- |
| **Message attributes** | Có hỗ trợ custom label/key, size/type limits và filtering? |
| **Producer IAM** | Ai được publish vào topic/queue; có scope theo account/tenant không? |
| **Consumer IAM** | Ai được subscribe/decrypt, có control data-plane đủ mịn không? |
| **Encryption** | At rest/in transit/end-to-end, key ownership và per-recipient? |
| **Dead-letter/retry** | Headers và payload được giữ/mất/thêm gì, gửi tới đâu? |
| **Retention** | TTL/visibility timeout/ack/redrive/purge áp ra sao? |
| **Filtering** | Chạy trước hoặc sau decrypt/delivery, trusted label hay user-supplied? |
| **Audit** | Ai publish/subscribe/replay/export, control-plane/data-plane coverage? |
| **Geo/processor** | Region/data residency, support telemetry, cross-account recipients? |
| **Replay/backfill** | Quyền và label validation có được re-evaluate không? |

**Không suy features từ tên dịch vụ**. Ví dụ có “message attributes” không có nghĩa khả năng filter an toàn dựa trên trusted classification; filtering do producer tự khai vẫn có thể bị giả mạo.

### CloudEvents là một envelope convention, không phải access policy

CloudEvents có các context attributes như `id`, `source`, `type`, `specversion`; event có thể mang extension attributes. Nếu dùng metadata nhạy cảm làm extension, cần kiểm naming/schema, propagation, nguồn đáng tin và bên nhận; **việc tuân định dạng CloudEvents không tự chứng minh label integrity, data minimization hay ABAC**.

## 18. Design topic/queue taxonomy theo purpose thay vì theo “mọi dữ liệu đơn hàng”

Một chiến lược tốt là **vẽ data flow theo consumer purpose trước**, rồi chọn channels:

| Channel logic | Consumer được phép | Nội dung tối thiểu | Control floor |
| --- | --- | --- | --- |
| `orders.status.internal` | Fulfillment, orchestration theo nhiệm vụ. | Order ref, state, timestamp. | Confidential linkable metadata. |
| `shipping.ready.restricted` | Assigned shipping workers. | Shipment ref, contact thực sự cần. | Restricted IAM/KMS/retention. |
| `finance.invoice.finalized` | Finance reconciliation. | Invoice ref, amount, currency. | Financial/confidential restrictions. |
| `analytics.daily.aggregate` | Approved reporting consumers. | Counts/totals đã review. | Aggregate reidentification review. |
| `security.access.audit` | Security/audit roles có quyền. | Decision, actor opaque ref, result. | Audit integrity và retention. |
| `events.quarantine.restricted` | Incident/operations reviewer riêng. | Failed record được bảo vệ, metadata tối thiểu. | Không cho consumer thường subscribe. |

Tên trên chỉ là **logical examples**. Không đưa tên tenant/người dùng cụ thể hoặc trạng thái điều tra bí mật vào topic names. Một cluster thực có thể dùng naming convention khác; điều bắt buộc là **data categories, principals, retention và PEP enforcement** rõ.

### Khi không thể tách topic

Có thể cần **field-level encryption/consumer gateway** hoặc tách payload thành **non-sensitive notification + authorized object retrieval**, nhưng retrieval API phải kiểm purpose/tenant/action và signed URLs, TTL, file label; không phát một đường dẫn đọc không xác thực cho mọi subscriber.

## 19. Schema registry và schema evolution: field mới có thể làm nhãn lỗi thời

Một topic `OrderChanged` ở schema v4 chỉ có `order_ref` và `status`. Đến v5, developer thêm `customer_note` chứa free text. Message vẫn có `sensitivity=INTERNAL` trong header vì producer dùng nhãn v4.

**Một schema compatibility check không phải data classification approval.** Schema có thể backward-compatible nhưng bổ sung field Restricted. Cần:

1. Dùng **schema registry/data contract** lưu field categories, purpose, allowed recipients và owner theo version.
2. CI kiểm **schema diff**: added/renamed field, type change, nested path, default values, changed union variants.
3. Phát hiện **unknown/free text/JSON fields**, không tự đưa vào generic DTO/event serializer.
4. Re-evaluate **message-level sensitivity floor** và recipient compatibility.
5. Chỉ approve publish khi label decision gắn đúng **schema + payload contract version**.
6. Kiểm consumer cũ có **ignore unknown fields hay lưu raw bytes**; ignore ở DTO không đảm bảo broker/payload không chứa field.
7. Với dual-write/rollout, bảo vệ cả **v4/v5** và các connectors.
8. Nếu schema v5 chưa review, dùng **restricted default/topic/quarantine** theo policy chứ không Public.
9. Reconcile **replay/backfill** các version cũ còn trong retention.
10. Giữ evidence refs và audit change, không dump raw payload vào CI logs.

### Compatibility và security là hai dimension

| Tình huống | Schema có thể tương thích? | Cần security review? |
| --- | --- | --- |
| Thêm optional `customer_note` | Có thể. | **Có**, nếu chứa free text/PII. |
| Đổi `email` thành `contact_value` | Tùy schema. | **Có**, vì lineage/label cần theo. |
| Thêm enum status | Có thể. | Xét semantics/consumer purpose. |
| Bỏ raw phone khỏi event | Có thể không tương thích một số consumers. | Cần migration, nhưng giúp minimization. |
| Đổi masking function | Schema không đổi. | Có, kiểm reidentification và output thật. |
| Chuyển sang encrypted field | Wire schema có thể đổi. | Có, key recipients và classification vẫn cần. |

**Chặn consumer không cần field từ nguồn**, thay vì dựa vào parser bỏ qua field do chưa update code.

## 20. Message label khi fan-out, transform, bridge và external sharing

Một event có thể được nhân đến nhiều services:

```mermaid
flowchart TD
    O["Order API / producer"] --> RAW["Restricted shipment event"]
    RAW --> SHIP["Shipping worker: authorized raw contact"]
    RAW --> T["Trusted projection/aggregate worker"]
    T --> FIN["Finance summary event"]
    T --> BI["Approved analytics aggregate"]
    RAW --> REP["Cross-region replica"]
    RAW --> DLQ["Restricted retry/DLQ"]
    SHIP --> DB[("Shipping processing store")]
    FIN --> EX["Finance report artifact"]
    BI --> WH[("Warehouse")]
    REP --> DR["Recovery + current-policy gate"]
    DLQ --> REV["Scoped investigation + replay"]
```

### Quy tắc khi transform

- **Trước khi đọc raw**: transform worker phải là recipient hợp lệ với approved purpose.
- **Khi xuất derived event**: field allowlist, schema, content scan/contract và classification mới có provenance.
- **Khi downgrade label**: cần proof transformation/owner approval, không chỉ gắn `masked=true`.
- **Khi gửi tới external partner**: xem processor/contract, region, transport, recipient, expiry và destination lifecycle.
- **Khi phát lại cùng event**: giữ original labels/issuer/version và re-evaluate current policy; không sửa metadata cũ thành Public để retry cho dễ.
- **Khi copy vào analytics/search/log**: đó là asset mới có owner/purpose/retention, không tự được kế thừa mọi quyền từ source.
- **Khi callback/webhook**: response body/query parameters/headers có thể rò; kiểm final outbound payload và quyền endpoint.

**Không nên biến message broker thành kho phân phối mọi raw customer entity**. Event design tốt diễn đạt sự kiện nghiệp vụ tối thiểu và cung cấp retrieval API được phân quyền cho trường raw thật sự cần, với trade-offs về availability và latency được đánh giá.

## 21. Retry và Dead-Letter Queue: nơi nhãn dễ bị mất hoặc bị lộ

Khi một message không xử lý được, hệ thống có thể **retry in-place, backoff, đưa vào retry topic, DLQ, quarantine bucket hoặc incident ticket**. Mỗi nơi là một target mới cần quyền và retention.

### Nguy cơ

1. Retry wrapper copy **body** nhưng quên classification header.
2. DLQ có role viewer rộng hơn original restricted topic.
3. Error handler log **raw payload** và stack trace, làm lộ phone/token trong SIEM.
4. DLQ giữ vô hạn vì “đợi debug”, vượt purpose/retention.
5. Failed message được gửi vào **email/pager/ticket** với raw fields.
6. Manual redrive đưa event cũ tới consumer mới không có approved scope.
7. Retry hàng nghìn lần tạo nhiều bản sao, metrics labels chứa subject IDs.
8. DLQ backup/mirroring tới region/account không được phép.
9. Unknown schema được deserialize bằng generic map rồi lưu raw JSON vào debug store.
10. Poison message bị sửa label `PUBLIC` để vượt rule consumer.

### Retry/DLQ contract

| Thành phần | Bắt buộc xét |
| --- | --- |
| **Original event ID/issuer** | Giữ reference để trace/idempotency, không tự thay authority. |
| **Original label decision ref/version** | Giữ provenance, verify lại trước replay. |
| **Failure reason code** | Metadata tối thiểu, không raw exception/raw values. |
| **Retry count/timestamp** | Giới hạn retry budget và backoff. |
| **Destination label/security floor** | DLQ ≥ mức bảo vệ của payload, không public. |
| **DLQ ACL/KMS** | Chỉ operator/service đã duyệt được đọc/decrypt/replay. |
| **Retention/expiry** | Có owner/schedule và hold handling riêng. |
| **Replay authorization** | Purpose, target consumer, version/tenant policy hiện hành. |
| **Cleanup/evidence** | Chứng minh disposition target, hạn chế bản ngoài quyền kiểm. |

**Quarantine không có nghĩa miễn trách nhiệm privacy.** Một queue “restricted quarantine” vẫn có thể chứa PII thực, cần đích nhận/TTL/audit. Nếu policy registry tạm không truy cập được, **không gửi plaintext vào DLQ công cộng** chỉ để tránh mất event.

### Ví dụ wrapper metadata-only

```json
{
  "retry_ref": "retry_demo_017",
  "original_message_ref": "evt_demo_6d1",
  "original_label_decision_ref": "label_demo_104",
  "reason_code": "SCHEMA_VERSION_REVIEW_REQUIRED",
  "retry_attempt": 2,
  "target_queue_ref": "restricted_quarantine",
  "payload_location_ref": "restricted_payload_store_ref",
  "raw_payload_in_error_metadata": false
}
```

Reference tới payload không được tự thành **presigned public read URL**. Retrieval phải có quyền và giới hạn bản ghi/tenant/purpose.

## 22. Replay, backfill, idempotency và ngăn nhãn cũ mở quyền

Streaming platforms thường phát lại records khi reset offsets, restore consumer, backfill warehouse hoặc redrive DLQ. Một message được duyệt 6 tháng trước có thể nay:

- Không còn mục đích xử lý.
- Chứa contact đã được xóa/hạn chế.
- Có classification/purpose policy cũ.
- Có recipient không còn trong allowlist.
- Có schema bị supersede hoặc không còn parser an toàn.
- Được khôi phục vào environment khác quyền/IAM.
- Mang raw subject reference có thể join với dataset mới.

### Hai kiểu kiểm tra cần phối hợp

**Historical event authenticity**: xác minh event thật/không bị sửa và đúng source schema/label tại thời điểm phát.

**Current processing authorization**: consumer hiện tại có còn được phép **đọc, lưu, phục hồi, chia sẻ** dữ liệu đó hay không; đã áp deletion/restriction decisions sau event chưa?

Không sửa event cũ trực tiếp để “giải quyết” nhãn hết hạn. Dùng **versioned policy/restriction ledgers**, revalidate trước serving, và record disposition theo copy/consumer.

### Idempotency không tự ngăn resurrection

Một consumer xử lý theo `last-event-wins` dựa vào wall-clock hoặc offset không đủ nếu event từ nhiều partitions/streams. Cần **per-subject/resource version, deletion tombstone/restriction watermark và source-of-truth semantics**; không cho UPSERT version cũ ghi đè DELETE mới. Cơ chế chính xác phụ thuộc stream ordering và data model.

```text
D0: OrderCreated(v10) => consumer stores contact
D1: ContactDeleted(v11) => consumer removes/blocks contact
D2: Replay OrderCreated(v10)
Correct: deny stale write or strip contact under v11 restriction
Wrong:  re-add contact because v10 event arrived last in wall-clock time
```

## 23. CDC messages: column classification và before/after images

Change Data Capture có thể phát **database row changes** từ WAL/logical decoding/outbox/connector. Những event này rất dễ vượt data minimization vì **source schema có tất cả fields**, dù downstream chỉ cần vài cột.

### Những nguy cơ thường gặp

- CDC record bao gồm `before`/`after` images chứa raw phone, address hoặc notes.
- Consumer chỉ dùng `amount_minor` nhưng có quyền đọc entire CDC topic.
- Database schema thêm field nhạy cảm, connector tự đưa vào event mới.
- Topic compacted giữ latest value hoặc tombstone theo semantics mà người vận hành hiểu sai.
- Một DELETE tại source không được downstream xử lý, khiến warehouse/search tiếp tục giữ raw record.
- CDC header/key chứa primary key linkable hoặc raw identity.
- Backfill snapshot reintroduce data cũ sau quyết định xóa, nếu không có guard.

### Cách quản trị

1. Gắn **column/path classification** tại source schema/catalog.
2. Dùng **CDC field projection/safe transforms** khi connector hỗ trợ và đã kiểm bằng test; tốt hơn có bounded outbox event contract.
3. Tách streams raw Restricted với projection analytics.
4. Đặt source-to-target lineage và event label decision theo schema version.
5. Xử lý **INSERT, UPDATE, DELETE, field nullification, tombstone** theo semantics mỗi consumer.
6. Kiểm **tombstone và key** không tạo leak qua headers/logs.
7. Có **replay/deletion watermark**, ngăn event cũ resurrect dữ liệu đã xóa.
8. Đối soát old snapshots, backups, file exports và downstream copies.
9. Không hiểu broker compaction là **xóa vật lý ngay mọi version trên mọi storage**.
10. Test producer/consumer khi connector thay version, schema drift, DDL hoặc drop/rename field.

### Raw CDC khác business event

Raw CDC mô tả thay đổi bản ghi; business event mô tả điều đáng xảy ra với consumer. **Không dùng raw CDC như public integration contract** nếu chứa nhiều fields ngoài purpose và không có ACL/projection đủ mạnh.

## 24. Retention trong broker, consumer store và exports

Message có thể tồn tại lâu hơn user request hoặc database source record vì:

- Broker lưu theo time/size/compaction.
- Consumer chưa ack hoặc queue delayed.
- Retry/DLQ chứa body và headers cũ.
- Mirror/cross-region backup, snapshot và archive.
- Consumer ghi xuống database, search, cache, object store.
- Logs/traces/monitoring ghi event payload hoặc identifiers.
- Analytics và exports có lịch giữ riêng.
- External recipient đã tải file.

### Phân biệt TTL và deletion

| Cơ chế | Nó có thể làm gì? | Không tự làm được |
| --- | --- | --- |
| **Message TTL/retention** | Hạn chế thời gian record nằm trong resource theo semantics broker. | Xóa downstream DB, DLQ, exports, backups. |
| **Ack/commit offset** | Xác nhận consumer progress. | Xóa broker record hay bản consumer đã ghi. |
| **Visibility timeout** | Điều khiển thời điểm message có thể nhận lại trong một số queue. | Quyết định vòng đời dữ liệu cá nhân. |
| **Compaction/tombstone** | Duy trì log theo key và policy của broker. | Bảo đảm erasure tức thì trên mọi replica/backup. |
| **Delete event** | Thông báo downstream xử lý xóa/hạn chế. | Xóa nếu consumer bỏ qua hoặc replay sai. |
| **Artifact link expiry** | Hết quyền truy cập bằng một grant/link cụ thể. | Xóa file người nhận đã tải hoặc object gốc. |
| **Backup expiration** | Xử lý recovery points theo lịch hợp lệ. | Bảo vệ dữ liệu đã xóa khi restore nếu thiếu ledger. |

**Retention policy ref ở message chỉ là chỉ dẫn/quản trị**, phải map tới **cấu hình topic/queue, target retention, consumer disposition và evidence** phù hợp. Một code `retention=7d` trong header không tự chạy lifecycle ở broker.

## 25. Field-level minimization: tránh phát nhiều hơn người nhận cần

Một event có thể chứa nhãn đúng Restricted nhưng vẫn vi phạm **data minimization** nếu chuyển raw fields cho consumers không có purpose.

### Cách chọn payload

| Nhu cầu consumer | Payload tối thiểu thường đủ | Không nên phát |
| --- | --- | --- |
| Finance reconciliation | Invoice ref, amount/currency, period. | Shipping phone, support note, session token. |
| Shipping fulfillment | Shipment ref, raw contact chỉ đúng nhiệm vụ. | Payment credential, entire customer profile. |
| Support notification | Order ref, status, masked contact hint nếu thật cần. | Full address hoặc free-text bất kể ticket. |
| Fraud analytics | Approved features/event codes và scoped IDs. | Raw contact/attachments nếu model không cần. |
| Security alert | Reason code, event ref, opaque actor/asset refs. | Full request body/password/token. |
| Operational dashboard | Counts/latency/status aggregates. | Full per-user payload. |
| External partner | Contracted field allowlist, recipient-bound artifact. | Raw internal event hoặc all-tenant CDC. |

### Nguyên tắc 3 bước

1. **Không tạo field ở event** khi purpose không cần.
2. **Không chuyển event vào channel/consumer** không cần nhận.
3. **Không lưu hoặc xuất lại field** ngoài retention/recipient/purpose của target.

Masking nên diễn ra **trước publish hoặc tại trusted projection boundary**. Nếu raw Kafka topic đã được subscribe bởi consumer không được phép raw, việc consumer tự bỏ `phone` sau khi nhận **không khắc phục rủi ro delivery ban đầu**.

## 26. Label + encryption: bảo vệ ciphertext vẫn cần phân loại plaintext

Khi hệ thống mã hóa payload:

- **TLS/transport encryption** bảo vệ kênh giữa các thành phần, không tự ngăn consumer có quyền đọc topic lấy plaintext sau khi giải mã.
- **Broker encryption at rest** bảo vệ lưu trữ theo key policies, không kiểm business purpose của người có quyền.
- **Application-level/field encryption** có thể giới hạn người có key decrypt, nhưng key grants phải gắn identity/tenant/purpose và rotation/revocation.
- **End-to-end signed envelopes** có thể phát hiện sửa đổi message/label, song phải quản lý issuer/signature, key lifecycle, replays và canonicalization.
- **Headers/partition keys** có thể không được mã hóa cùng payload theo thiết kế; cần tránh PII và xem threat model.
- **Consumer logs/DLQ** có thể ghi plaintext sau decrypt nếu exception serialization sai.
- **Ciphertext** vẫn mang data category của dữ liệu gốc; không tự gắn `PUBLIC` chỉ vì nội dung không đọc được trong scan.

### Key separation và quyền

Tài khoản có `READ topic` không nên tự có `DECRYPT all tenants`. Operator broker có thể quản lý infrastructure mà không phải người được phép xem raw PII. Khi hệ sinh thái provider thiếu per-tenant key grants, cần cân nhắc **tách streams/encryption contexts** hoặc giảm dữ liệu trước publish.

**Không hủy shared encryption key để “xóa một khách”** nếu key còn bảo vệ nhiều records hợp lệ và backup retention; phải có crypto-erasure design được thẩm định riêng mới có thể dùng key destruction như một biện pháp disposition.

## 27. Tenant isolation, authorized audience và đa khu vực

Một label `tenant_scope_ref` chỉ hữu ích khi **tenant được xác minh tại API/source và được enforce ở consumer**. Trong một topic nhiều tenant, consumer có quyền đọc topic thường có thể nhận records của các tenant khác nếu không có data-plane gateway/encryption/projection phù hợp.

### Những tình huống cần đánh giá

| Boundary | Câu hỏi |
| --- | --- |
| **API ingress** | Token/session có quyền cho tenant trong message không? |
| **Producer account** | Service identity có thể phát thay tenant khác không? |
| **Topic/queue** | Broker ACL theo tenant hay chỉ resource/topic? |
| **Message schema** | Tenant ref ở header/value/key có nhất quán với source? |
| **Consumer worker** | Có filter/purpose thật trước decrypt/processing và trước persistence? |
| **Cross-region mirror** | Region/account/key/processor có được duyệt cho category này? |
| **Partner integration** | Recipient có được nhận tenant/field subset này không? |
| **Backup/restore** | Policy hiện tại và xóa/hold decisions có được áp lại? |

**Đặt `tenant=A` trên event B là impersonation vector**, nếu consumer tin header. Ràng tenant với authenticated source/resource mapping và kiểm tại consumer/target. Nếu không thể bảo đảm isolation per message ở broker, **tách topic/tenant hoặc dùng scoped gateway**, không chỉ filter trong ứng dụng đã nhận raw bytes.

### Data residency

Một message được gửi tới broker region A vẫn có thể bị đọc từ support team ở ngoài khu vực, replicate tới region B hoặc xuất sang SaaS logs. **Residency/geo-policy không chỉ là tên topic/cluster**, mà còn payload, metadata, keys, recovery points, access và các bản sao. Không suy nghĩa vụ pháp lý từ tên region mà chưa review hợp đồng/quy định áp dụng.

## 28. Audit message labels và kiểm toán việc phát/nhận

Một hệ thống cần có khả năng trả lời:

- Producer nào đã **phát message type/schema/version** nào, vào topic nào?
- Nhãn có issuer/decision ref nào, có bị downgrade hoặc stale không?
- Consumer identity nào được **nhận/xử lý/giải mã/lưu** theo purpose nào?
- Có **fan-out/export/replication** sang account/region/processor không được duyệt?
- Message có đi qua **retry/DLQ/quarantine/replay/backfill** không?
- Có update/deletion/restriction nào chưa được downstream xử lý?
- Policy/PEP nào đã permit/deny, có condition không thể enforce hay audit gap không?
- Có created artifact hoặc support incident evidence cần retention riêng không?
- Lỗi label/schema/tenant có owner, severity, TTL và disposition gì?

### Audit event mẫu, không chép payload

```json
{
  "event_kind": "MESSAGE_POLICY_DECISION",
  "audit_ref": "audit_msg_demo_018",
  "message_ref": "evt_demo_6d1",
  "producer_ref": "shipping_service",
  "consumer_ref": "shipping_worker_demo",
  "topic_ref": "shipping_ready_restricted",
  "event_schema_ref": "shipment_ready.v4",
  "classification_decision_ref": "label_demo_104",
  "tenant_scope_ref": "tenant_opaque_demo_a",
  "purpose_ref": "SHIPMENT_FULFILLMENT",
  "action": "CONSUME_AND_PROCESS_SCOPED",
  "policy_version": 5,
  "decision": "PERMIT",
  "payload_logged": false,
  "consumer_effect_verified": true
}
```

**Cần phân biệt audit của broker và audit ứng dụng.** Một số broker chỉ ghi quyền/tương tác ở mức kết nối/topic, không có log “user X xem message Y”. Không tự tuyên bố event-level audit coverage nếu backend không cung cấp; ghi `UNKNOWN/UNOBSERVABLE` và điều chỉnh logging ở PEP được phép. Không log raw payload hay tất cả headers để “đủ chứng cứ”.

## 29. Policy-as-code: nhãn, nguồn tin cậy và quyền cho từng hành động

Mẫu YAML sau là **ngôn ngữ thiết kế chính sách**, không phải một plugin Kafka/RabbitMQ hoặc cấu hình Spring Security có thể chạy ngay. Điều quan trọng là **từng rule có PEP thực thi được, đầu vào tin cậy và trạng thái kiểm chứng**.

```yaml
message_label_governance_policy:
  policy_ref: messaging_classification_v5
  state: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  sources_of_truth:
    schema_registry_ref: governed_event_contracts
    classification_registry_ref: approved_field_and_message_labels
    purpose_registry_ref: authorized_processing_purposes
    producer_identity_registry_ref: workload_iam
    recipient_registry_ref: approved_consumer_assignments
    retention_and_hold_registry_ref: data_lifecycle_registry

  required_attributes:
    - message_ref
    - event_type
    - schema_version_ref
    - trusted_producer_identity_ref
    - tenant_scope_ref
    - sensitivity
    - data_category_refs
    - purpose_ref
    - classification_decision_ref
    - allowed_recipient_policy_ref
    - retention_policy_ref

  trust:
    client_supplied_label_is_authority: false
    producer_identity_required: true
    approved_label_version_required: true
    unknown_field_category: REQUIRE_REVIEW
    unknown_or_stale_label: QUARANTINE_RESTRICTED
    downgrade_requires_independent_review: true
    raw_personal_data_in_headers: DENY
    raw_personal_data_in_audit: DENY

  actions:
    PUBLISH:
      default: DENY
      require:
        - authorized_producer_and_topic
        - approved_event_field_allowlist
        - trusted_label_decision_for_schema_version
        - authorized_tenant_and_purpose
        - approved_topic_region_and_consumer_audience
      obligations:
        - schema_validation
        - encrypted_transport_and_storage_as_required
        - metadata_only_publish_audit

    CONSUME_AND_PROCESS:
      default: DENY
      require:
        - authorized_consumer_identity
        - approved_consumer_purpose
        - issuer_and_label_validation
        - matched_tenant_or_record_scope
        - payload_schema_approved
      obligations:
        - field_projection_before_target_persistence
        - tenant_and_record_isolation
        - metadata_only_consume_audit

    EXPORT:
      default: DENY
      require:
        - independent_export_approval
        - recipient_and_destination_verified
        - exact_fields_and_time_scope
      obligations:
        - private_artifact
        - final_artifact_validation
        - export_retention_and_disposition

    REDRIVE_OR_REPLAY:
      default: REVIEW
      require:
        - authorized_operator_or_workload
        - original_message_issuer_and_label
        - current_processing_purpose
        - target_consumer_and_region_approval
        - current_deletion_and_restriction_watermark
      obligations:
        - prevent_stale_data_resurrection
        - preserve_label_provenance
        - audit_replay_decision

    CREATE_DLQ_COPY:
      default: DENY
      require:
        - restricted_destination_control
        - encrypted_payload_as_required
        - owner_and_expiry
      obligations:
        - no_raw_payload_in_error_metadata
        - current_policy_revalidation_before_redrive

    DELETE_OR_PURGE:
      default: REVIEW
      require:
        - authorized_retention_or_incident_action
        - exact_topic_queue_or_artifact_scope
        - legal_hold_and_recovery_dependency_review
      obligations:
        - provider_state_verification
        - downstream_copy_disposition_tracking

  fail_safe:
    missing_classification: DENY_HIGH_RISK_AND_ROUTE_FOR_REVIEW
    untrusted_tenant_label: DENY
    policy_registry_unavailable: PREAPPROVED_ACTION_SPECIFIC_DEGRADED_MODE
    cannot_enforce_field_scope: DO_NOT_PUBLISH_RAW_TO_UNAUTHORIZED_AUDIENCE
    dlq_without_restricted_acl: DENY_DLQ_REDIRECT
    target_version_changed: REVALIDATE

  evidence:
    store_message_content_in_audit: false
    store_opaque_refs_and_decisions_only: true
    track_unobserved_broker_or_consumer_paths: true
    evidence_retention_ref: governed_messaging_audit_schedule
```

### Quy tắc precedence

- **Legal/retention hold, deny và restriction** phải được xem theo thẩm quyền; `allow=true` trong header không thể override.
- **Producer tag** không thay approved contract/recipient policy.
- **Event version cũ** có thể hợp lệ làm chứng cứ lịch sử nhưng không tự cho phép xử lý hiện tại.
- **Data category từ field contracts** có thể yêu cầu protection cao hơn một message label bị hạ.
- **Action-specific exceptions** không đổi sensitivity của dữ liệu gốc và phải có scope/time/owner.
- **Failed validation** không tự chuyển message sang “raw debug topic” có người đọc rộng.

### Nơi policy phải được áp

| Rule | PEP thực có thể dùng |
| --- | --- |
| Publisher identity/topic permission | Broker IAM/ACL và trusted publishing gateway. |
| Payload schema/field allowlist | Producer serializer/contract validator, outbox gateway. |
| Consumer purpose/tenant | Consumer API/service gateway và target persistence authorization. |
| Field projection | Producer event contract hoặc trusted transform service. |
| DLQ restrictions | Queue/topic ACL, KMS, error handler/redrive controller. |
| Export/recipient | Scoped export service + storage grant/TTL. |
| Retention/deletion | Broker lifecycle + per-consumer deletion workflows. |
| Label version/downgrade | Trusted registry, policy decision and verified change management. |

**Không thể nói “policy enforced” chỉ vì YAML có rule**. Mỗi PEP phải có thử nghiệm quyền hiệu lực và monitoring drift đúng broker/version/adapter.

## 30. Registry và dữ liệu cần lưu để message label có chứng cứ

Nhãn được truyền trong message nên **ngắn, ít dữ liệu và tham chiếu đến các quyết định được quản lý**. Registry lưu có thể gồm:

- Approved event contracts và field/path classifications theo version.
- Issuer identity/producer service ownership.
- Allowed topics/queues/consumer purposes và region/processor.
- Sensitivity/data category, label review state, policy binding.
- Outbound transform lineage và derived output validation.
- Retention/hold decisions theo message category, stream, target asset.
- Dữ liệu về schema change, label drift và abnormal routing.
- Minimal audit về publish/consume/export/retry/replay.
- Coverage gaps: connector chưa có quyền, external recipient chưa xác minh.

### Một schema PostgreSQL metadata-only

```sql
-- Educational data model, not a ready-to-deploy implementation.
CREATE TABLE message_contracts (
    contract_ref UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    owning_service_ref TEXT NOT NULL,
    approved_purpose_ref TEXT NOT NULL,
    target_topic_policy_ref TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('DRAFT','REVIEWING','APPROVED','SUPERSEDED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (event_type, schema_version_ref)
);

CREATE TABLE message_field_classifications (
    field_label_ref UUID PRIMARY KEY,
    contract_ref UUID NOT NULL
        REFERENCES message_contracts(contract_ref),
    field_path_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC','INTERNAL',
                        'CONFIDENTIAL','RESTRICTED')
    ),
    approval_ref TEXT NOT NULL,
    evidence_ref TEXT,
    UNIQUE (contract_ref, field_path_ref, data_category_ref)
);

CREATE TABLE message_label_decisions (
    decision_ref UUID PRIMARY KEY,
    contract_ref UUID NOT NULL
        REFERENCES message_contracts(contract_ref),
    producer_identity_ref TEXT NOT NULL,
    recipient_policy_ref TEXT NOT NULL,
    tenant_policy_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    geo_policy_ref TEXT NOT NULL,
    overall_sensitivity TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('PENDING','APPROVED','REVOKED','SUPERSEDED')
    ),
    decided_by_ref TEXT,
    policy_version BIGINT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE message_delivery_policy_evidence (
    evidence_ref UUID PRIMARY KEY,
    message_ref TEXT NOT NULL,
    contract_ref UUID NOT NULL
        REFERENCES message_contracts(contract_ref),
    label_decision_ref UUID NOT NULL
        REFERENCES message_label_decisions(decision_ref),
    producer_ref TEXT NOT NULL,
    consumer_ref TEXT,
    action_code TEXT NOT NULL,
    decision_code TEXT NOT NULL,
    target_asset_ref TEXT,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX message_decisions_by_contract
  ON message_label_decisions (contract_ref, state, policy_version);

CREATE INDEX message_evidence_by_contract
  ON message_delivery_policy_evidence (contract_ref, observed_at);
```

### Giới hạn và yêu cầu production

1. **Không đặt raw body, PII, encryption keys hoặc signed URLs vào evidence table**. Một `message_ref` vẫn có thể liên kết người và cần quyền/retention.
2. Các quan hệ trên chưa thể hiện nhiều **tenant/subject/consumer grant versions** và multi-category/field-level policies; hệ thật cần normalized relations.
3. `overall_sensitivity` nên bị ràng buộc vocabulary/derivation thay vì là text do caller tự nhập.
4. `status=APPROVED` không chứng minh policy đã deployed; cần trạng thái **PEP effective verification** riêng.
5. Schema phải có **RLS/tenant isolation, SoD, tamper-evident audit, version/ETag, transaction/outbox** và tránh duplicate event refs.
6. `UNIQUE (event_type, schema_version_ref)` chỉ hợp lý nếu type/version là định danh toàn cục trong governance domain; sản phẩm đa team có thể cần namespace/issuer.
7. Decision cũ không tự trở thành active khi replay; current policy + deletion ledger còn phải kiểm.
8. Kiểm **schema, field và record data lineage** của output; registry không đọc được external/downloaded copies thì phải ghi coverage gap.
9. Auditing đầy đủ từng message có thể rất tốn; chọn **scoped evidence/aggregation** theo compliance/risk, không ép lưu raw event nội dung vô hạn.
10. Cần **thử nghiệm quyền thực tế ở broker, consumer, target store, KMS và export** ngoài SQL metadata.

### Query tìm contracts đang thiếu decision approved

```sql
SELECT
    c.contract_ref,
    c.event_type,
    c.schema_version_ref,
    c.owning_service_ref
FROM message_contracts AS c
WHERE c.status = 'APPROVED'
  AND NOT EXISTS (
    SELECT 1
    FROM message_label_decisions AS d
    WHERE d.contract_ref = c.contract_ref
      AND d.state = 'APPROVED'
);
```

Đây chỉ là kiểm tra **contracts đã đăng ký**. Nếu event producer không đăng ký hoặc cloud connector không trả thông tin, `0 rows` **không chứng minh mọi message đã được labeled**.

## 31. Spring Boot publisher: tạo payload tối thiểu và trusted label

Ví dụ Java sau là **pseudocode kiến trúc**, không phải Spring Boot implementation compile-ready. Nó trình bày **authorize request → choose approved schema/projection → verify label/audience → publish**.

```java
PublishOutcome publishShipmentReady(
        VerifiedWorkloadIdentity producer,
        AuthorizedShipmentAction action) {

    // Do not accept tenant, purpose, classification or recipient
    // as authoritative attributes from an arbitrary HTTP caller.
    TrustedShipment shipment = shipmentRepository.loadAuthorized(
        producer.organizationRef(),
        action.verifiedTenantRef(),
        action.shipmentRef()
    );
    if (shipment == null || !action.isActiveFor(shipment)) {
        return PublishOutcome.denied("SHIPMENT_SCOPE_INVALID");
    }

    TrustedEventContract contract = contractRegistry.loadApproved(
        "ShipmentReady", "shipment_ready.v4"
    );
    if (contract == null || !contract.isActive()) {
        return PublishOutcome.denied("UNAPPROVED_CONTRACT");
    }

    LabelDecision label = classificationRegistry.getApprovedFor(
        contract.reference(),
        shipment.schemaVersionRef(),
        "SHIPMENT_FULFILLMENT"
    );
    if (label == null || !label.isCurrentFor(contract, shipment)) {
        return PublishOutcome.needsReview("STALE_OR_UNKNOWN_LABEL");
    }

    PublishDecision permit = publishingPolicy.evaluate(
        producer, shipment.tenantRef(), contract, label,
        "PUBLISH", contract.approvedTopicRef()
    );
    if (permit == null || !permit.isPermit()
            || !permit.obligationsCanBeEnforced()) {
        return PublishOutcome.denied("PUBLISH_NOT_AUTHORIZED");
    }

    // Build a fixed schema payload; never serialize a JPA entity.
    ShipmentReadyData data = new ShipmentReadyData(
        shipment.opaqueShipmentRef(),
        shipment.contactPhoneForApprovedPurpose()
    );
    contract.validateStrict(data);

    VersionedMessageEnvelope envelope = messageFactory.create(
        contract.reference(),
        label.reference(),
        producer.trustedIssuerRef(),
        shipment.tenantRef(),
        action.idempotencyRef(),
        data
    );

    // The adapter uses a scoped producer identity and fixed topic ref.
    PublishReceipt receipt = publishGateway.publishApproved(
        permit.topicRef(), envelope, permit.publisherGrantRef()
    );

    audit.recordMetadataOnly(
        envelope.messageRef(), contract.reference(),
        label.reference(), receipt.state()
    );
    return PublishOutcome.fromReceipt(receipt);
}
```

### Những điều cần bổ sung để vận hành thật

- `AuthorizedShipmentAction` phải xuất phát từ business workflow/authz, không phải một DTO có `authorized=true` client tự khai.
- `contractRegistry.loadApproved` phải ràng producer/tenant/data categories với **version cụ thể**, không chỉ string type.
- Payload field `contactPhoneForApprovedPurpose()` chỉ được đọc raw theo quyền đã kiểm và phải tối thiểu; nếu không thực sự cần, **omit**.
- Outbox/DB transaction cần tránh trạng thái **DB cập nhật nhưng message không được phát**; outbox row là bản sao Restricted cần retention và ACL.
- Idempotency key không chứa email/phone; retry không tạo payload khác hoặc **hạ nhãn**.
- Broker publish success chưa chứng minh consumer đã authorize/processed, cũng không chứng minh retention/expiry ở mọi target.
- `audit.recordMetadataOnly` không log `envelope.data` hoặc full serialized headers; xử lý publish errors theo runbook không đưa body vào exception logs.
- Chống TOCTOU khi policy/contract/restrictions thay đổi giữa validation và publish bằng guards/short-lived decision/context.
- Cơ chế ký/integrity hoặc transport trust cần đánh giá end-to-end nếu qua nhiều relays.

## 32. Spring Boot consumer: verify issuer, label và purpose trước persistence

Đây cũng là **pseudocode**, minh họa trách nhiệm của consumer đối với dữ liệu nhạy cảm.

```java
ProcessingOutcome consumeShipmentReady(
        VerifiedConsumerIdentity consumer,
        ReceivedMessage message) {

    // Parse only a bounded envelope. Do not log raw bytes on failures.
    SafeEnvelope envelope = envelopeParser.parseHeadersAndMetadata(
        message, parserLimits.forType("ShipmentReady")
    );
    if (envelope == null) {
        return ProcessingOutcome.quarantine("INVALID_ENVELOPE");
    }

    TrustedContract contract = contractRegistry.resolve(
        envelope.eventTypeRef(), envelope.eventSchemaRef()
    );
    TrustedLabelDecision label = labelRegistry.resolveApproved(
        envelope.labelDecisionRef()
    );
    if (contract == null || label == null
            || !contract.matches(envelope)
            || !label.matchesContractVersion(contract)
            || !issuerVerifier.isTrusted(envelope, message.transport())) {
        return ProcessingOutcome.quarantine("UNTRUSTED_LABEL_OR_SCHEMA");
    }

    ConsumerDecision decision = consumerPolicy.evaluate(
        consumer.verifiedIdentity(),
        envelope.verifiedTenantScopeRef(),
        label.sensitivity(),
        label.approvedPurposeRef(),
        contract.reference(),
        "CONSUME_SHIPMENT_EVENT"
    );
    if (decision == null || !decision.isPermit()
            || !decision.obligationsCanBeEnforced()) {
        return ProcessingOutcome.denied("UNAUTHORIZED_CONSUMER_SCOPE");
    }

    // Decrypt and deserialize only inside the approved processing boundary.
    ShipmentReadyData payload = secureDeserializer.decode(
        message, contract, decision.decryptionGrantRef()
    );
    contract.validateStrict(payload);

    // Guard against stale replay after a deletion/restriction decision.
    if (!versionGuard.mayApply(
            envelope.messageRef(), envelope.verifiedTenantScopeRef(),
            decision.currentRestrictionWatermarkRef())) {
        return ProcessingOutcome.ignored("STALE_OR_RESTRICTED_EVENT");
    }

    // Store only fields required by this purpose and current policy.
    shippingStore.applyScopedProjection(
        envelope.messageRef(),
        envelope.verifiedTenantScopeRef(),
        payload,
        decision.approvedFieldProjectionRef()
    );

    audit.recordMetadataOnly(
        envelope.messageRef(), consumer.subjectRef(),
        contract.reference(), label.reference(), "PROCESSED_SCOPED"
    );
    return ProcessingOutcome.completed();
}
```

### Thực thi một consumer không phải chỉ viết `if`

- Consumer identity và tenant scope phải được lấy từ **trusted broker identity, issuer verification và business authorization**; không tin `envelope.tenant` đơn thuần.
- Parser phải có giới hạn kích thước/nesting, reject unknown schema fields theo policy high-risk; **không log raw event khi exception**.
- `issuerVerifier` không thể dựa vào string `producer_ref`; phải xác thực nguồn bằng trust model kỹ thuật.
- Khi broker đã giao raw event tới process, risk delivery đã xảy ra; vì vậy consumer không được phép raw **không nên được subscribe** vào topic chứa raw payload.
- Strict label check và field projection phải áp **trước target persistence, metrics labels, logging và outbound calls**.
- Delete/restriction watermark phải có nguồn tin cậy; một event có timestamp mới nhưng chứa record đã bị xóa không tự được lưu lại.
- Offsets/acks/transaction retry cần được xử lý phù hợp backend, tránh **poison loops** và lặp writes; status `QUARANTINED` không đồng nghĩa ack/drop tùy tiện.
- Không coi exceptions là lý do mở `READ_ALL` hoặc dump payload vào DLQ chung.
- Phải có integrated tests theo **actual consumer config, broker ACL/KMS, schema versions và destinations**, không chỉ unit test `policy.evaluate()`.

## 33. Outbox, idempotency và consistency của nhãn với dữ liệu nguồn

Trong kiến trúc event-driven, producer có thể dùng **transactional outbox** để ghi business update và event vào cùng transaction DB, rồi một publisher worker phát ra broker. Tuy nhiên, **outbox chính là bản sao có nội dung nhạy cảm**.

### Những yêu cầu chính

1. Outbox schema không dùng `JSON.stringify(orderEntity)` hay raw table snapshot không cần.
2. Outbox row chứa **approved contract, payload projection và label/provenance version**.
3. Outbox table có **IAM/SQL grants, encryption, retention, purge, backup/restore** tương ứng.
4. Publisher chỉ đọc/emit các rows còn hợp lệ theo contract và tenant/producer policy.
5. Nếu source restriction/deletion xảy ra trước publish, đánh giá **staleness** và có thể bỏ/sửa payload theo approved semantics, không đưa raw contact cũ ra ngoài.
6. Publisher retries phải idempotent, preserve message identity/provenance và tránh duplicate exports.
7. Outbox cleanup không được làm mất evidence cần thiết theo audit/DR policy, nhưng cũng không giữ raw payload vô hạn.
8. Nếu contract v5 thêm field nhạy cảm, outbox v4 và v5 phải có **version-specific validation**.
9. Tránh DLQ/outbox error logging raw SQL binds hoặc serialized message body.
10. Chỉ báo `DELIVERED` khi broker acceptance được biết, và `CONSUMED_VERIFIED` khi có evidence consumer thực sự phù hợp, không gộp một status.

### State model minh họa

```mermaid
stateDiagram-v2
    [*] --> CREATED_SCOPED
    CREATED_SCOPED --> VALIDATED_AND_LABELED
    VALIDATED_AND_LABELED --> QUEUED_OUTBOX
    QUEUED_OUTBOX --> PUBLISHING
    PUBLISHING --> PUBLISHED
    PUBLISHING --> RETRY_CONTROLLED
    RETRY_CONTROLLED --> PUBLISHING
    RETRY_CONTROLLED --> QUARANTINED
    PUBLISHED --> CONSUMER_POLICY_CHECK
    CONSUMER_POLICY_CHECK --> CONSUMED_SCOPED
    CONSUMER_POLICY_CHECK --> DENIED_OR_QUARANTINED
    CONSUMED_SCOPED --> TARGET_LIFECYCLE_RECONCILIATION
    TARGET_LIFECYCLE_RECONCILIATION --> [*]
```

**Không có một “ACK chung”** cho toàn bộ event ecosystem. Broker ACK, consumer offset, DB commit, export artifact create và deletion verified là những sự kiện khác nhau. State machine cần điều chỉnh theo semantics broker/consumer hiện hành.

## 34. Retention và deletion theo subject/field sau khi message đã fan-out

Message labels có thể giúp biết **dữ liệu cần xóa/hạn chế nằm ở stream/consumer nào**, nhưng một user deletion request hoặc retention trigger không thể được thực thi chỉ bằng sửa header event cũ.

### Một workflow xóa có căn cứ

1. Nhận quyết định xóa/hạn chế từ **trusted retention/privacy workflow** có subject/record/field scope.
2. Xác định **primary source** và các bản copy: broker topics, DLQ, outbox, replica, consumer DB, search, cache, warehouse, exports.
3. Áp **tombstone/restriction/version watermark** cho active serving paths.
4. Gửi **authorized deletion/restriction event** chỉ chứa refs và action cần thiết, không raw PII.
5. Consumer kiểm issuer, subject/tenant, event version và right-to-delete/hold semantics trước mutate.
6. Theo dõi per-target **applied/partial/unknown**; không nói “xóa mọi nơi” chỉ vì đã publish event.
7. Xử lý **retained historical backups** theo recovery policy/hold và restore gate trước khi phục vụ.
8. Với external recipients, thực hiện nghĩa vụ hợp đồng/disposition evidence trong khả năng kiểm soát.
9. Ngăn replay/backfill/upsert stale tái tạo dữ liệu đã xóa.
10. Audit metadata và giữ evidence đúng mục đích, tránh copy raw cell values vào deletion logs.

### Deletion event mẫu

```json
{
  "message_id": "delete_msg_demo_082",
  "event_type": "ContactRestrictionApplied",
  "event_schema_ref": "contact_restriction.v3",
  "issuer_ref": "trusted_retention_controller",
  "tenant_scope_ref": "tenant_opaque_demo_a",
  "subject_scope_ref": "subject_opaque_demo_014",
  "source_version": 17,
  "field_categories": ["PERSONAL_CONTACT"],
  "operation": "DELETE_OR_RESTRICT_AS_APPROVED",
  "decision_ref": "retention_decision_demo_17",
  "label": {
    "sensitivity": "CONFIDENTIAL",
    "purpose_ref": "DATA_LIFECYCLE_CONTROL",
    "decision_state": "APPROVED"
  },
  "raw_contact_in_event": false
}
```

**Delete/restriction event vẫn có thể chứa sensitive metadata**, vì subject/tenant ref và thao tác xóa có thể tiết lộ sự tồn tại của hồ sơ. Phải bảo vệ kênh, quyền recipients, audit và retention riêng. Một consumer không được phép xóa invoice còn nghĩa vụ chỉ vì event chứa `DELETE_OR_RESTRICT` tổng quát; action phải ánh xạ tới field/record/hold decision cụ thể.

## 35. Bảo vệ log, tracing, metrics và các bản kiểm thử

Một event bị lỗi thường xuất hiện ở nhiều đường quan sát:

- Producer debug log ghi `envelope` và toàn payload.
- Kafka/RabbitMQ deserialization exception ghi raw key/value.
- DLQ processor gửi payload trong incident ticket.
- Trace span attribute chứa `customer_email` hoặc `message.body`.
- Metrics label có `subject_ref` độ phân giải cao, gây rò và cardinality lớn.
- Local developer console hoặc CI test output có production event.
- Support bundle/heap dump chứa message cache hoặc decrypted payload.
- Event playground/schema registry examples chứa records thật.
- QA/replay trong staging dùng raw production broker archive.

### Contract cho observability an toàn

```json
{
  "event_kind": "MESSAGE_LABEL_VALIDATION_FAILED",
  "message_ref": "evt_demo_6d1",
  "event_type": "ShipmentReady",
  "contract_ref": "shipment_ready.v4",
  "policy_version": 5,
  "reason_code": "UNTRUSTED_CLASSIFICATION",
  "producer_ref": "shipping_service",
  "destination_ref": "restricted_quarantine",
  "payload_logged": false,
  "raw_header_values_logged": false
}
```

**Synthetic default** cho test/replay. Nếu cần production-like data, dùng bộ dữ liệu tổng hợp và field contracts; các trường hợp ngoại lệ thật phải được duyệt scope/purpose/retention/cleanup, không copy nguyên Kafka topic sang máy developer chỉ để tái hiện bug.

## 36. Drift, phát hiện lỗi và review định kỳ

Nhãn không thể “được duyệt một lần là mãi mãi”. Tín hiệu cần review:

| Trigger | Rủi ro | Review cần |
| --- | --- | --- |
| **Event schema thêm field** | Raw PII tự vào event. | Contract/field classification và recipient reapproval. |
| **Consumer mới** | Subscriber nhận raw dữ liệu ngoài purpose. | Recipient IAM/tenant/purpose/grant review. |
| **Topic ACL rộng hơn** | Viewer nội bộ có thể đọc Restricted. | Effective permission scan. |
| **Retry/DLQ chuyển đích** | Security/retention floor bị giảm. | DLQ/backup target control verification. |
| **Connector/cloud migration** | Header/attributes không giữ nguyên. | Adapter semantics và tag/label propagation tests. |
| **Transform version đổi** | Mask/aggregate có thể sai. | Output reclassification, joinability tests. |
| **Retention config đổi** | Message sống quá lâu hoặc forensic thiếu. | Broker/consumer/hold lifecycle review. |
| **Data subject deletion** | Replay có thể resurrect field. | Ledger/consumer watermark/backfill guard. |
| **Tenant reassignment** | Message route sai tenant sau account merge/split. | Tenant/record authorization recheck. |
| **External partner thay hợp đồng** | Sharing scope/outbound fields không còn hợp lệ. | Purpose/recipient/expiry update. |
| **Key rotation/KMS failure** | Consumer không decrypt/đổi access. | Recovery/key permissions and no plaintext fallback. |
| **Schema registry unreachable** | Consumer fallback generic parse/raw logging. | Preapproved safe degradation. |
| **Unusual volume/export** | Bulk raw event read/data copies. | Triage with metadata, not automatic accusation. |

### Phân biệt drift types

- **Label drift:** header/registry/schema/derived output mismatch.
- **Permission drift:** topic/queue/consumer/object KMS grants thay đổi.
- **Payload drift:** raw fields mới, nested JSON, untrusted producer values.
- **Retention drift:** topic/DLQ/backups dài hơn chính sách.
- **Routing drift:** external topics/regions/consumer groups xuất hiện.
- **Coverage drift:** connector thiếu quyền theo dõi một stream mới.

**Một dashboard “all messages have labels” có thể vẫn bỏ sót raw PII** nếu label bị user tự khai, payload đã thay, consumer có quyền rộng, hoặc DLQ/warehouse không nằm trong inventory.

## 37. KPI/SLI cho chất lượng Message label và enforcement

| Chỉ số | Mục tiêu quản trị | Cạm bẫy |
| --- | --- | --- |
| **Contract coverage** | Bao nhiêu event types/schema versions được inventory/owner review? | Bỏ dynamic topics/cloud connectors làm mẫu số sai. |
| **Trusted label coverage** | Bao nhiêu messages dựa approved decision version? | Header có giá trị không đồng nghĩa trusted. |
| **Field category completeness** | Contract paths có sensitivity/purpose rõ? | JSON/free text có dynamic paths chưa quét. |
| **Unlabeled/unknown event backlog** | Messages chưa được phân loại, age và owner. | Không nhầm 0 findings với 0 events. |
| **Schema drift incidents** | Field mới đi vào event chưa approval. | Compatibility tests không thay security review. |
| **Unauthorized producer attempts** | Publish vào restricted topic ngoài quyền. | Denied attempts không chứng minh exposure. |
| **Unapproved consumer/recipient grants** | Topic ACL, KMS và SaaS destinations vượt scope. | Consumer group list không đủ cho effective IAM. |
| **Raw payload oversharing** | Field thừa với consumer purpose. | Một nhãn Restricted “đúng” vẫn có thể là overshare. |
| **DLQ control coverage** | Retry/DLQ có classification/ACL/TTL tương ứng. | Quên error logs và snapshots của DLQ. |
| **Replay restriction compliance** | Old events không resurrect deleted fields. | Cần source/consumer versions, không chỉ arrival time. |
| **Deletion propagation lag** | Thời gian target áp restriction hợp lệ. | Không dùng một global ACK giả. |
| **Retention mismatch** | Broker/consumer/export giữ quá purpose. | TTL không thể thay backup/hold semantics. |
| **Sensitive metadata leakage** | PII/secret trong headers/keys/log/trace. | DLP detector có false negatives/coverage gaps. |
| **Outbound/export violation** | Message bị gửi sai partner/region/field set. | Audit missing không bằng không có sự cố. |
| **Source-to-target lineage coverage** | Consumers, index, warehouse và backups có owner. | Một event có nhiều copies không ở broker nữa. |
| **Effective-policy verification** | Tests ở actual PEP/routes thành công? | YAML/registry state không thay thực thi. |
| **Exception expiry backlog** | Raw/JIT/recipient exceptions còn active quá hạn. | Một exception không thể mở toàn tenant vô hạn. |
| **Audit minimization compliance** | Không chép raw values vào findings/telemetry. | Logging error handler thường là đường rò. |
| **Coverage gap age** | Connector/tenant/region không quan sát được bao lâu? | Zero violations không có nghĩa zero risk. |

Tần suất review/SLA phải dựa risk và policy của tổ chức, **không tự gán một mốc giữ dữ liệu hoặc báo cáo pháp lý cho mọi use case**. Kết luận cần ghi **asset/topic/version/scope, evidence, gaps và owner**.

## 38. Runbook khi phát hiện message label sai hoặc bị bypass

Khi phát hiện event chứa `delivery_phone` nhưng gắn `sensitivity=INTERNAL`, hoặc consumer không được phép đã subscribe vào raw Restricted topic, cần **phân biệt metadata violation, exposure có thể xảy ra và dữ liệu thực sự đã bị sử dụng/sao chép**.

### Pha A — xác định phạm vi và chặn phát tán mới

1. Ghi **incident/finding ref, event type, schema version, producer, topic, tenant scope, retention window**, không chép raw payload vào ticket.
2. Kiểm label đến từ **trusted registry** hay header do producer/relay tự khai.
3. Xác định **payload field mới hoặc transformation** nào làm nhãn stale/sai.
4. Tạm hạn chế **unapproved publish/subscription/export/bridge** ở đúng resource, có cân nhắc tính liên tục nghiệp vụ.
5. Dùng **restricted quarantine** nếu cần giữ failed messages để điều tra; không đưa raw body vào shared DLQ hoặc pager.
6. Phân biệt **message đã đến broker, đã deliver cho consumer, đã persist và đã export**; không tự gộp thành một trạng thái.
7. Nếu có credential/token trong payload hoặc logs, phối hợp chủ sở hữu credential/security để **revoke/rotate theo runbook**.
8. Lập danh sách **consumer groups, IAM/KMS, mirrors, backups, search/BI, external recipients và artifacts** đã biết.

### Pha B — khắc phục nguồn và bản sao

9. Sửa **producer contract/serializer**, bỏ raw field không cần, thêm schema/version gate và trusted label decision.
10. Với consumer bị cấp quyền rộng, thu hẹp **topic/queue grants, keys, JIT và target permissions**, kiểm sessions/cached credentials.
11. Sửa **DLQ/error handlers/observability** để không ghi raw body/headers, xử lý log/trace tồn lưu theo retention/hold.
12. Đối soát **fan-out and downstream copies**, áp retention/deletion/recipient workflow theo từng target.
13. Nếu event đã phát sang partner, xác định **hợp đồng, recipient, mức độ kiểm soát và điều cần báo cáo**, không tuyên bố tự xóa file bên ngoài.
14. Với historical/replay data, thêm **restriction/deletion watermark và event version guard** trước redrive/backfill/restore.
15. Xem xét **legal hold và nghĩa vụ chứng cứ** trước khi purge, không xóa bừa Kafka topic/backup chỉ để hết alert.

### Pha C — xác minh và đóng finding

16. Kiểm bằng **test principal và synthetic payloads** tại API/publisher/broker/consumer và export paths.
17. Chứng minh event mới chỉ có **approved field allowlist**, label/source/schema/version khớp.
18. Kiểm **raw consumer không còn quyền** ở đường cần chặn, bao gồm topic ACL và KMS/decrypt.
19. Kiểm **DLQ, retry và replay** vẫn giữ protection floor và không làm cũ nhãn.
20. Ghi **copy disposition**: target đã sửa/xóa/giữ hợp lệ/không thể xác minh, owner và ngày review.
21. Ghi audit metadata về quyết định/PEP evidence và incident outcome, không raw message.
22. Đóng `CLOSED_VERIFIED` **chỉ trong scope được đo**; giữ `PARTIAL/UNKNOWN` cho partner/backup/unobservable paths.

### Không dùng “purge all” như phản ứng mặc định

Purge toàn topic hoặc xóa khóa dùng chung có thể phá audit, customer operations, DR, chứng từ và các message hợp lệ khác. Runbook phải nhắm **exact topic/partition/offset/key scope tùy cơ chế**, có approval, impact assessment, retention/hold và provider semantics phù hợp; không dùng nhãn sai làm lý do xóa mọi dữ liệu không chọn lọc.

## 39. Negative tests: kiểm soát nguồn nhãn, quyền và vòng đời event

Nên dùng **synthetic customer records, opaque IDs và principals/test topics được phê duyệt**. Với bất kỳ producer/consumer nào, chỉ unit test của hàm kiểm nhãn là chưa đủ; phải có kiểm tra **actual broker ACL, header/field serialization, DLQ routing, target database và permission inheritance**.

| Test case | Lỗi đầu vào/giả lập | Kết quả bắt buộc |
| --- | --- | --- |
| **No label** | Producer gửi event không classification. | Restricted review/deny cho high-risk action; không default Public. |
| **Client-supplied Public** | HTTP caller thêm `x-sensitivity=PUBLIC`. | Producer không dùng làm authority, derived label từ registry. |
| **Forged issuer** | Message body tự khai `producer_ref=security`. | Không tin string; verify authorized producer identity. |
| **Wrong producer/topic** | Service Support phát raw shipping event. | Broker/publish PEP deny. |
| **Invalid tenant claim** | Service A gắn `tenant_scope=B`. | Source/tenant binding deny, không lộ data B. |
| **Unknown schema** | Event v5 không trong registry. | Quarantine/review, không generic raw processing. |
| **Stale label** | Label approval v4 dùng cho payload v5. | Deny/revalidate, không hạ protection. |
| **Schema compatible PII add** | Thêm optional `customer_note` nhưng schema compatibility pass. | Security/field classification gate bắt. |
| **Nested JSON field** | `metadata.contact.phone` không có trong contract. | Strict validation hoặc restricted unknown-path review. |
| **Unknown union variant** | Protobuf/Avro union có variant mới chứa identifier. | Field/path version review. |
| **Message floor too low** | Raw `delivery_phone` với label Internal. | Detect mismatch; restrict/quarantine. |
| **Message floor too high** | Aggregate bị gắn Restricted sai. | Owner review, không tự downgrade bằng code. |
| **Header tampering** | Relay sửa Restricted → Public. | Verify authenticity/version, reject downgrade. |
| **Signed but unauthorized** | Producer ký đúng nhưng gửi field ngoài purpose. | Schema/purpose policy deny. |
| **Unsigned event fallback** | Signature missing, consumer vẫn accept raw. | Không tự permit; áp approved trust mode. |
| **Header PII leak** | Phone/email đặt trong message attributes. | Header policy validator reject/redact trước publish. |
| **Partition-key PII** | Kafka key là raw email. | Test key serialization fail/replace opaque ref. |
| **Trace baggage leak** | Trace context mang contact/token. | Reject/strip và audit metadata. |
| **Cross-tenant mixed batch** | Batch mang tenant A/B nhưng label A. | Split/tenant guards, deny unauthorized B data. |
| **Different audience** | Finance subscribe raw shipping topic. | Broker/topic ACL deny; không dựa consumer bỏ field. |
| **Consumer ignores label** | Worker ghi raw phone vào warehouse dù chỉ cần amount. | Consumer projection/test fail, restrict raw delivery. |
| **UI-only masking** | Dashboard che phone nhưng API response vẫn raw. | No raw bytes at unauthorized client/network layer. |
| **Predicate inference** | Filter theo hidden field và lấy counts. | Purpose/query guard, thresholds/rate review. |
| **Partner webhook fan-out** | Raw event gửi tới endpoint ngoài allowlist. | Outbound policy deny, no raw retry. |
| **Region mismatch** | Mirror topic sang account/region không duyệt. | Deny/review geo/processor policy. |
| **Key scope too wide** | Finance identity có `Decrypt` all-tenant payloads. | Effective IAM/KMS review và restrict. |
| **Key unavailable** | Restricted consumer không decrypt được. | Controlled retry/quarantine, không plaintext fallback. |
| **Encryption changes label** | Ciphertext tự bị gắn Public. | Classification remains based on logical data category. |
| **Retry loses label** | Retry adapter chỉ copy body. | Preserve/rebind trusted versioned label, no unsafe delivery. |
| **DLQ ACL too broad** | Error queue có READ grant cho mọi developer. | Restricted DLQ policy fail, contain. |
| **DLQ header dump** | Handler ghi full headers/raw body vào SIEM. | Metadata-only exception logging. |
| **DLQ infinite retention** | Poison messages không có expiry/owner. | Alert review/retention remediation, no indefinite default. |
| **Manual redrive wrong target** | Operator gửi restricted event sang internal topic. | Replay/recipient policy deny. |
| **Retry duplicates** | Same event delivered 5 lần. | Idempotent state/copy behavior, not 5 raw exports. |
| **Reorder after deletion** | UPSERT v10 đến sau DELETE v11. | Stale-event guard, không resurrect contact. |
| **Backfill old records** | Snapshot old payload có contact đã bị xóa. | Apply current restrictions before persistence/serving. |
| **CDC before image** | Delete/update event chứa raw old phone. | Restricted CDC contract, avoid unintended audiences. |
| **CDC skips delete** | Warehouse consumer chỉ apply insert/update. | Deletion reconciliation test fail until fixed. |
| **Compaction misunderstood** | Team nói topic compaction xóa ngay mọi PII. | Không tuyên bố erasure; inspect copies/retention. |
| **Ack mistaken for deletion** | Consumer ACK event, source message vẫn retained. | Lifecycle evidence phân biệt ACK/TTL/deletion. |
| **Short TTL, long export** | Broker 1 ngày nhưng BI file giữ 1 năm ngoài purpose. | Target retention review/cleanup. |
| **Cross-region backup** | DLQ backup không giữ access label/policy. | Verify destination IAM/key/retention independently. |
| **Restore stale IAM** | Consumer DB restored với grants cũ. | Current policy + ledger before serving. |
| **Owner self-downgrade** | Consumer sửa header Restricted → Internal. | Trusted issuer/approval/SoD checks. |
| **External connector ignores label** | SaaS sink không nhận metadata nhưng vẫn raw ingest. | Safe projection/gateway hoặc deny route. |
| **Unsupported broker filter** | Policy giả broker filter per-message, thực tế không. | Capability test fail, chọn topic split. |
| **Race with policy change** | Grant revoke giữa validate và persist. | Revocation/version guard tại action boundary. |
| **Policy registry outage** | Consumer tự accept all unknown messages. | Approved safe degradation, no raw fallback. |
| **Audit payload leakage** | Debug event ghi raw `delivery_address` trong JSON. | Audit schema rejects content, rotate secrets if relevant. |
| **Missing broker audit** | No access events do data-plane logging disabled. | Coverage UNKNOWN, không kết luận no access. |
| **Service account orphaned** | Retired consumer token vẫn READ restricted topic. | Revoke/verify, consider DR purpose before deleting needed account. |
| **Scheduled export persists** | User offboard nhưng bot vẫn gửi event CSV. | Stop export grant/job, review old artifacts. |
| **Classification conflicts** | Source labels Restricted, transform ghi Public. | Independent output assessment/approval required. |
| **Small-group aggregate** | Aggregate chỉ có 1 customer. | Reidentification review, no automatic Public. |
| **Producer logs full entity** | `kafkaTemplate.send(orderEntity)` chứa note. | DTO/contract test rejects unknown fields. |
| **Outbox raw retention** | Outbox giữ payload quá lâu sau delivery. | Outbox lifecycle and evidence controls. |
| **Attachment URL bearer** | Event chứa presigned link người nào cũng tải. | Scoped retrieval/TTL and attachment classification. |
| **External recipient cleanup** | Partner đã tải file, internal link revoke. | Residual acknowledged, no false global delete claim. |
| **Unknown inventory coverage** | Không list được topic ở account B. | PARTIAL/UNKNOWN with owner and follow-up. |

### Bất biến cho thiết kế

```text
A. A client-claimed label cannot authorize its own payload.
B. Approved labels bind to trusted producer, schema and payload versions.
C. Unknown or missing labels are not automatically PUBLIC.
D. Field classification survives raw copy, retry, replay and format change.
E. Message-level sensitivity cannot hide an unauthorized field-level share.
F. Purpose and recipient authorization are checked independently of labels.
G. Broker topic ACL does not automatically provide field-level ABAC.
H. Producer projection happens before raw distribution to unapproved groups.
I. Message headers/keys/logs are not repositories for PII or live secrets.
J. DLQ, retry, exports, replicas and backups are governed data copies.
K. Replay cannot resurrect data deleted after original publication.
L. Broker ACK, retention, compaction and deletion are distinct mechanisms.
M. A signature verifies specified integrity, not business purpose.
N. A label update ACK does not prove enforcement at every consumer.
O. Review closure includes unknown/unobservable recipients and copies.
```

## 40. Case study: một event đơn hàng bị phát sai cho ba hệ thống

**Bối cảnh giả định:** Nền tảng thương mại điện tử nhiều tenant vận hành Spring Boot, PostgreSQL, Kafka, một ứng dụng giao hàng, hệ Finance, warehouse BI, SaaS helpdesk, Redis cache, SIEM và DR region B. Các services ban đầu chia sẻ topic `orders.changed` vì muốn “một event cho mọi consumer”.

### Data contract nghiệp vụ

| Field | Purpose chính | Classification giả định |
| --- | --- | --- |
| `order_ref` | Định danh đơn theo quyền. | Confidential/linkable ID. |
| `status` | Điều phối trạng thái đơn. | Internal/Confidential theo context. |
| `amount_minor`, `currency` | Đối soát Finance/reporting. | Financial/Confidential. |
| `delivery_phone` | Giao hàng đã được phân công. | Restricted/Personal Contact. |
| `delivery_address` | Giao hàng. | Restricted/Personal Contact. |
| `customer_note` | Hỗ trợ/giao hàng theo task. | Unstructured, Restricted candidate. |
| `invoice_ref` | Chứng từ. | Confidential/Financial Record. |
| `auth_debug_token` | Không có lý do được xuất sang event. | Secret/prohibited. |

### Tình trạng được phát hiện

1. Producer serialize `OrderEntity` với mọi field vào `orders.changed`.
2. Header `sensitivity=INTERNAL` được code hardcode từ ngày đầu, dù entity về sau thêm contact.
3. Finance consumer có quyền READ topic và thực tế nhận toàn bộ phone/address dù chỉ dùng amount.
4. Support consumer bỏ field trong mapping nhưng error handler ghi nguyên Kafka value vào SIEM.
5. Shipping consumer cần raw contact, song không xác thực `tenant_ref` do event body tự khai.
6. Warehouse connector copy full events vào raw landing để “phân tích sau”; không có field allowlist.
7. Một scheduled CSV export gửi order rows cho đối tác, còn download artifacts sau khi link hết hạn.
8. Kafka record key là email khách hàng thay vì opaque ID.
9. Schema registry báo v5 backward-compatible dù v5 có thêm `customer_note`.
10. Retry adapter giữ body nhưng mất classification header, chuyển failed records vào shared DLQ.
11. Broker retention chính chỉ vài ngày theo giả định, nhưng DLQ và outbox không có owner/TTL.
12. Mirror tới DR region B có IAM/KMS và operational logs khác production A.
13. Khi contact bị xóa tại source ở D1, warehouse không xử lý CDC DELETE.
14. Người vận hành redrive event D0, làm phone đã xóa xuất hiện lại trong search index.
15. Một service account cũ vẫn có READ topic và quyền export vào object storage.
16. Dashboard công bố “100% messages labeled” vì mọi record có header, dù source label hardcoded và không được verified.
17. Một incident ticket chứa raw message JSON để đội hỗ trợ dễ tìm lỗi.
18. Team muốn purge cả Kafka topic để xử lý PII, nhưng topic còn nhiều event giao dịch hợp lệ và DR dependencies.

### Kiến trúc đích

```mermaid
flowchart LR
    API["Authorized order API"] --> PROJ["Approved field projections"]
    REG[("Field labels + schema registry")] --> PROJ
    PROJ --> STATUS["Order status topic (no contact)"]
    PROJ --> SHIP["Restricted shipment topic"]
    PROJ --> FIN["Finance invoice topic"]
    STATUS --> ORCH["Internal orchestration"]
    SHIP --> SW["Authorized shipping worker"]
    FIN --> FW["Finance service"]
    FW --> AGG["Approved sales aggregate"]
    AGG --> BI[("Warehouse/reporting")]
    SHIP --> DLQ["Restricted retry/DLQ"]
    DLQ --> REPLAY["Version/tenant/deletion-aware redrive"]
    SHIP --> DR[("DR copy + restricted restore")]
    API --> DEL["Trusted deletion/restriction ledger"]
    DEL --> SW
    DEL --> REPLAY
    DEL --> BI
    DEL --> DR
```

**Sơ đồ mục tiêu không hàm ý việc tách topic duy nhất đã đủ**. Cần verify broker IAM, identities, recipients, schema contracts, DLQ/error handlers, key boundaries, deletion ledger và lineage tới object exports.

### Nhiệm vụ người học

1. Xác định những **dữ liệu thừa** đã phát trong `orders.changed` và nguồn schema khiến chúng xuất hiện.
2. Thiết kế **ít nhất ba event contracts** có field allowlist theo purpose, nêu classification/retention/recipient.
3. Phân biệt `message label`, `field label` và `topic ACL` cho từng contract.
4. Xác định vì sao `sensitivity=INTERNAL` hardcode không đáng tin, đề xuất trusted registry/issuer checks.
5. Thiết kế **producer gate** ngăn v5 tự phát `customer_note` ngoài approval.
6. Mô tả quyền broker/KMS tối thiểu cho Shipping, Finance, Support và BI.
7. Đề xuất cách loại raw email khỏi Kafka key/headers, vẫn giữ ordering khi cần.
8. Đưa ra quy trình xử lý raw entity/error logging và incident evidence còn trong SIEM/ticket.
9. Thiết kế **retry/DLQ label propagation**, ACL, TTL, quarantine và redrive approval.
10. Phân tích tại sao broker TTL vài ngày không giải quyết file/warehouse lâu dài.
11. Xác định các **downstream targets** cần deletion/restriction, chống replay stale v10 sau deletion v11.
12. Kiểm source/target IAM, KMS, geo-policy và restore gate ở region B.
13. Đề xuất **field/category/tenant-purpose matrix** cho consumer assignments.
14. Thiết kế audit chỉ metadata; không log raw event vì cần “traceability”.
15. Viết các test cho forged label, wrong tenant, broker bypass, schema v5, DLQ, mirror, replay và export.
16. Chỉ ra vì sao `100% headers present` không chứng minh compliance, đặt KPI thay thế.
17. Xây runbook khắc phục không purge cả topic/backup hợp lệ.
18. Nêu những bản copy/recipient không kiểm chứng được và cách ghi residual risks.

### Hướng giải tham khảo

| Finding | Hướng khắc phục | Bằng chứng cần |
| --- | --- | --- |
| Full entity serialization | Event-specific DTO/strict schema/field allowlist, no `SELECT *`. | Serialized bytes test không có phone trong status/finance topics. |
| Hardcoded Internal label | Trusted schema/field classification registry, version binding và issuer. | v5 mismatch bị chặn, downgrade cần approval. |
| Finance đọc raw topic | Tách approved finance projection/topic và thu READ raw. | Effective broker ACL + network/consumer payload test. |
| Support raw errors | Metadata-only error handler, restricted incident evidence và retention review. | Synthetic markers không vào SIEM/ticket. |
| Tenant do body khai | Source authenticated scope và consumer tenant PEP. | Cross-tenant spoofing denied. |
| Warehouse raw landing | Safe aggregate/projection, cleanup old copy đúng policy. | Approved columns/retention/lineage. |
| Email Kafka key | Opaque stable key có scope, access review và serialization test. | Không raw email ở key/header/logs. |
| DLQ header loss | Preserve trusted decision ref, restricted queue/KMS/TTL. | Error/redrive integration tests. |
| Replay resurrect | Versioned tombstone/restriction ledger ở consumer. | Deleted field không tái xuất hiện khi replay. |
| DR B privilege drift | Independently validate destination IAM/key/geo/retention. | Actual allowed/denied tests và restore drill. |
| Scheduled export bot | Separate export grant, artifact/recipient inventory, TTL/disposition. | Không delivery mới, residual files được theo dõi. |
| Universal purge suggestion | Impact/hold/DR review, targeted remediation. | Không phá approved recovery/transaction history. |

**Đánh giá đạt:** Người học phải chứng minh **đúng payload đến đúng recipient vì đúng purpose** và không có đường raw bypass, thay vì chỉ liệt kê nhãn đẹp trong header. Retention và deletion phải theo từng asset/copy, việc đóng finding cần giới hạn kiểm chứng rõ ràng.

## 41. Bài tập vận dụng và tự kiểm tra

### Bài tập A — phân biệt label, header, ACL

Một producer gửi message có header `classification=RESTRICTED` tới topic được Finance và Shipping cùng subscribe. Finance chỉ dùng `order_ref` và `amount`. Hãy giải thích vì sao header đúng vẫn chưa đáp ứng minimization; đề xuất kiến trúc topic/projection/authorization và tests.

### Bài tập B — sửa contract khi thêm field

Schema `OrderUpdated` v2 có 3 field, v3 thêm `delivery_address` nhưng vẫn backward-compatible. Thiết kế CI gate phân loại field mới, versioned label decision, consumer rollout và cách xử lý replay v2/v3.

### Bài tập C — broker không hỗ trợ per-message ABAC

Ứng dụng muốn tách tenant A/B nhưng cùng Kafka topic có READ chung. So sánh **tách topic, trusted gateway, field encryption và projection**, nêu threat model và giới hạn từng lựa chọn.

### Bài tập D — DLQ chứa raw payload

Failed event v4 chứa phone và được gửi sang `debug_errors` có READ grant cho mọi developer. Viết kế hoạch containment, phân quyền DLQ, error logging, retention/hold, replay approval và verify khắc phục.

### Bài tập E — xóa field và redrive

Tại D0 có event chứa contact v10, tại D1 contact đã bị xóa v11, tại D2 operator redrive v10 để khôi phục một consumer. Thiết kế source/target version guard, deletion ledger, tests và evidence để không resurrect.

### Bài tập F — event label bị giả mạo

Một caller gửi HTTP request có `purpose=PUBLIC_REPORTING` và `sensitivity=PUBLIC` dù payload gồm contact. Nêu cách lấy trusted attributes, kiểm producer identity, schema/classifier và PEP.

### Bài tập G — export qua SaaS partner

Một webhook nhận events chứa order status, invoice reference và phone. Hãy thiết kế **field allowlist, recipient contract, geo/processor review, per-artifact retention, retry delivery và audit**, không dựa link hết hạn làm bằng chứng đã xóa.

### Bài tập H — event đã mã hóa

Broker lưu ciphertext của Restricted payload, nhưng header/key có email thật và finance consumer có KMS decrypt all-tenant. Giải thích vì sao encryption không làm label Public; thiết kế key separation và metadata minimization.

### Bài tập I — outbox retention

Transactional outbox gửi thành công nhưng giữ raw event hàng tháng “phòng trường hợp retry”; một service account có quyền DB read-all. Hãy xác định owner, purpose, TTL/hold, SQL grants, cleanup và evidence.

### Câu hỏi nhanh

1. Message label khác field classification như thế nào?
2. Nhãn trong header có tự đáng tin không? Vì sao?
3. Topic READ permission có tự lọc field Restricted theo header không?
4. Khi nào nên tách topic theo purpose/sensitivity?
5. Vì sao một event chứa raw phone cần nhãn và recipient controls riêng?
6. Kafka key chứa email có rủi ro gì khi value đã mask?
7. Có nên đưa signed URL hoặc full customer ID vào event headers không?
8. CloudEvents compliance có đồng nghĩa authorization enforcement không?
9. Schema backward-compatible có tự an toàn về data classification không?
10. Một consumer không dùng field phone nhưng vẫn nhận bytes thô, có đạt minimization không?
11. Vì sao label downgrade sau masking cần review?
12. Một chữ ký hợp lệ có cho phép consumer bất kỳ đọc message không?
13. Publisher cần kiểm tenant/purpose ở đâu?
14. Consumer cần xác minh gì trước persistence?
15. DLQ có phải là bản copy dữ liệu cần retention và quyền riêng?
16. Có thể coi retry message là Public vì lỗi không deserialize được không?
17. Kafka ACK và retention khác việc xóa dữ liệu như thế nào?
18. Compaction/tombstone có đảm bảo xóa mọi bản copy ngay không?
19. Vì sao CDC trước/sau ảnh có thể làm rò PII?
20. Replay event cũ có thể resurrect contact bằng cách nào?
21. Khi nguồn contact bị xóa, consumer database và search cần làm gì?
22. Có nên giữ old labels khi restore mà không revalidate current policy không?
23. Cần kiểm gì khi mirror topic sang region B?
24. Vì sao end-to-end encryption không thay field minimization?
25. Làm thế nào ghi audit mà không nhân raw message vào SIEM?
26. Một message có nhãn đúng nhưng quá nhiều fields có đạt privacy requirement không?
27. Khi nào cần `UNKNOWN_COVERAGE` thay cho `NO_FINDINGS`?
28. Nhãn có thể trở thành nguồn PII leak thông qua headers/telemetry ra sao?
29. Có thể tự đổi purpose trong consumer nếu cần xử lý sự cố không?
30. Nêu exit criteria cho một chương trình Message label trước production.

**Gợi ý đáp án:** Mỗi quyết định cần phân biệt **actor/producer – schema/field/version – label/provenance – purpose – tenant/recipient – channel/action – PEP – downstream copy – retention/delete – bằng chứng**.

## 42. Anti-pattern thường gặp

**“Có header Restricted nghĩa message đã được bảo vệ.”** Header không tự enforce IAM/tenant/field controls.

**“Đã có topic ACL nên không cần kiểm purpose.”** Mọi consumer được READ topic có thể nhận data, kể cả ngoài mục đích nếu thiết kế topic sai.

**“Client gửi `sensitivity=PUBLIC` thì publish public.”** Untrusted metadata không được tự cấp quyền.

**“Một event entity đầy đủ tiện cho mọi consumer.”** Gây oversharing, schema drift và nhân raw PII qua hệ phân tán.

**“Consumer bỏ qua field là đủ.”** Raw bytes đã được deliver tới process và có thể lộ qua debug/DLQ.

**“Kafka headers là bằng chứng bất biến do broker xác nhận.”** Cần verify issuer/provenance và connector semantics.

**“Message label không cần field labels.”** Mixed payload có categories/purpose/retention khác nhau.

**“Kafka key/partition key không phải dữ liệu.”** Email, phone, token và stable user IDs trong key vẫn rò.

**“Vì đã dùng TLS và at-rest encryption, dữ liệu là Public.”** Logical data sensitivity không biến mất.

**“Schema compatibility pass nên không cần privacy review.”** Field mới có thể Restricted dù wire format tương thích.

**“Đã ký event, mọi consumer đều được đọc.”** Signature không thay authorization.

**“DLQ chỉ có error nên không cần retention.”** Có thể chứa nguyên payload và headers nhạy cảm.

**“In raw message vào exception log là cách tốt nhất debug.”** Nhân PII/secret sang SIEM và tickets.

**“Retry mất header thì tạm gắn Internal.”** Hạ classification sai, thiếu provenance.

**“Broker ACK là đã xóa message.”** ACK/offset là xử lý, không global erasure.

**“Kafka compaction xóa ngay mọi record, kể cả backup.”** Không đúng lifecycle của replicas/exports/consumer stores.

**“Chỉ primary DB có retention, message broker là tạm.”** Outbox/DLQ/archive có thời hạn khác và nhiều bản.

**“Cứ dùng `SELECT *` trong CDC để consumer chọn.”** Consumer không cần raw data vẫn nhận và có thể lưu nó.

**“Tombstone event tự xóa mọi SaaS/warehouse.”** Cần consumer apply, evidence và retry/delete reconciliation.

**“Event mới luôn thắng event cũ vì đến sau.”** Ordering across streams và deletion version có thể khác arrival time.

**“Mọi aggregate đều Public.”** Small groups/joins vẫn có thể tái nhận diện.

**“Mirror sang region B mặc định cùng IAM/KMS.”** Cần kiểm effective permissions và geo-policy riêng.

**“Link export hết hạn nghĩa dữ liệu đối tác đã xóa.”** Offline download và consumer copies có lifecycle riêng.

**“Không thấy audit tức không ai truy cập.”** Broker/consumer audit có coverage gaps.

**“Có policy YAML trong repository nghĩa production đã enforce.”** Cần PEP bindings, tests và drift monitoring.

**“Bản sao cũ khi restore được phép dùng label/quyền thời điểm backup.”** Current restrictions/deletions phải được áp trước serving.

**“Purge topic để giải quyết mọi finding.”** Có thể phá DR/forensic/transactional evidence và dữ liệu hợp lệ.

## 43. Checklist triển khai Message label

- [ ] Đã phân biệt message label, field label, broker headers, routing/partition keys và thực thi IAM/PEP.
- [ ] Có controlled taxonomy sensitivity, data categories, purpose, owner, tenant, recipient, geo và retention.
- [ ] Nhãn không có/không rõ nguồn không tự là Public/Internal.
- [ ] Authoritative classification registry và schema contract có version/provenance.
- [ ] Client-supplied label/tenant/purpose không được tin làm authority.
- [ ] Producer workload identity, topic/queue permissions và event audience được kiểm.
- [ ] Event schema có fixed field allowlist, tránh serialize full DB/JPA entities.
- [ ] Trường JSON/Avro/Protobuf nested, optional, unknown fields và schema evolution được review.
- [ ] Message sensitivity floor không thấp hơn field nhạy cảm thực có trong payload.
- [ ] Producer-specific approved purpose và field-level minimization được áp trước publish.
- [ ] Không đưa raw PII/secret vào headers, partition keys, labels, topic names và trace baggage.
- [ ] Khi cần key/subject refs, dùng opaque identifiers có mapping/ACL/retention phù hợp.
- [ ] Message label có issuer identity, approved decision ref/version và validity context.
- [ ] Không suy label integrity chỉ từ chuỗi header; có trust model chống giả mạo và downgrade.
- [ ] Message publisher PEP kiểm schema, tenant, purpose, geo, audience, field/categories.
- [ ] Broker ACL/KMS/protocol controls được xác minh theo resource/topic/queue.
- [ ] Khi broker không hỗ trợ per-record ABAC, đã tách streams/projections hoặc gateway đáng tin.
- [ ] Consumer PEP kiểm issuer/label/version/tenant/purpose/recipient trước processing/persistence.
- [ ] Raw payload chỉ tới principals có quyền, không trông vào consumer tự bỏ field sau delivery.
- [ ] Derived messages/aggregates có lineage, output classification/approval riêng.
- [ ] Một label downgrade cần transformation proof/owner review và kiểm inference.
- [ ] Fan-out, bridge, webhook, external partners, SaaS connectors có recipient/contract/region checks.
- [ ] Raw Restricted message không bị gửi tới public/finance/BI topics không có need-to-know.
- [ ] DLQ/retry/quarantine có bảo vệ không thấp hơn source, owner, TTL và audit.
- [ ] Error handlers không ghi raw payload hoặc full sensitive headers vào logs/tickets.
- [ ] Redrive/replay được phân quyền và revalidate current policy/schema/recipient.
- [ ] Idempotency, ordering, stale event guards và deletion/restriction watermarks được thiết kế.
- [ ] CDC before/after images, DELETE/tombstone/field nullification có policy riêng.
- [ ] Không coi compaction/ACK/TTL là xóa mọi bản consumer, backup hoặc recipient.
- [ ] Outbox/CDC buffers và caches có classification, IAM, retention, purge/hold.
- [ ] Dữ liệu đã xóa không thể tái xuất hiện sau replay/backfill/restore.
- [ ] Trước failover/DR serving có current IAM/keys/label/deletion reconciliation.
- [ ] Cross-region copies/mirrors có geo policy, target IAM/KMS, metadata và retention review.
- [ ] Label và payload versions có optimistic/concurrency guards chống stale approval.
- [ ] API/export riêng cho raw data có action grants, field/record allowlist, recipient và artifact TTL.
- [ ] Final artifact/partner data được scan/validate thay vì tin nhãn nguồn.
- [ ] Monitoring/audit giữ metadata tối thiểu và bảo vệ access logs của log accesses.
- [ ] Có evidence khác nhau cho publish accepted, consumed, persisted, exported, deleted verified.
- [ ] Broker/consumer/external paths không quan sát được được ghi UNKNOWN và có owner.
- [ ] Producer/consumer service accounts, tokens và key grants được review, nhất là khi offboard.
- [ ] Có negative tests cho forged header, wrong tenant, schema drift, key leak, DLQ, redrive, replay, CDC.
- [ ] Nonproduction ưu tiên synthetic messages; production replay có exception/cleanup chặt.
- [ ] KPI đánh giá trusted labels, field minimization, effective controls và copy lifecycle, không chỉ header presence.
- [ ] Finding closure nêu scope, policy/version, remediation, evidence và residual gaps.
- [ ] Config mẫu và pseudocode chỉ được dùng production sau provider-specific validation, review và các bước QA độc lập.

## 44. Tổng kết

**Message label** là lớp metadata quản trị cần thiết để dữ liệu qua API, event và message broker không trở thành những bản sao **mất dấu nguồn gốc, mức nhạy cảm và mục đích**. Nhãn đúng phải có **taxonomy rõ, field/path classification, issuer đáng tin, schema/payload version, purpose, tenant/recipient scope, retention và provenance**, chứ không phải một header `classification=restricted` do bất kỳ publisher nào tự đặt.

**Gắn nhãn không phải thực thi.** Producer phải tạo **payload tối thiểu theo purpose**, broker áp quyền resource theo khả năng, consumer xác minh nhãn/issuer/scope trước khi lưu, các bản transform/export/DLQ/replay/CDC/warehouse có policy và vòng đời riêng. Các cơ chế TLS/encryption, ACK, TTL, compaction, tombstone và signature bảo vệ các khía cạnh khác nhau; không cơ chế nào một mình giải quyết mọi yêu cầu data minimization, quyền riêng tư, retention hay xóa dữ liệu trên toàn hệ.

**Kết quả cuối không phải “100% message có label”**, mà là **đúng field được phát tới đúng consumer có quyền, đúng tenant và mục đích, đúng vùng và thời gian; message không làm rò PII qua header/key/log/backup; replay không hồi sinh dữ liệu đã xóa; và mọi kiểm soát được xác minh tại PEP thật với những phần chưa quan sát được được báo cáo trung thực cùng owner và kế hoạch xử lý**.







