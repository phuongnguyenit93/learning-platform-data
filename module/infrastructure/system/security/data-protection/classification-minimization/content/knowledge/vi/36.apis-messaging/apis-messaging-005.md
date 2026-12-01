# Schema classification (bổ sung 2)

## 1. Mục đích của Schema classification (bổ sung 2)

**Schema classification** trong hệ thống **API và message** là phương pháp mô tả và thực thi **mức phân loại, loại dữ liệu, mục đích sử dụng, phạm vi chia sẻ và chính sách xử lý** ngay tại **hợp đồng dữ liệu (data contract)** của request, response, event và message. Thay vì xem JSON, Protobuf, Avro hay GraphQL chỉ như kiểu dữ liệu để serialize, ta xem chúng như **ranh giới có quyền**: trường nào chứa thông tin cá nhân, trường nào là secret, ai được xuất/nhận, khi nào phải giảm dữ liệu, và thay đổi schema có làm tăng rủi ro hay không.

Ví dụ, một event `ShipmentStatusChanged` hợp lệ có thể chỉ cần `shipment_ref`, `status_code`, `occurred_at` và `policy_version`. Nếu producer vô ý bổ sung `recipient_phone`, `full_address`, `identity_scan_url` vào event chung, hệ thống serialization có thể vẫn hoạt động và consumer vẫn parse được, nhưng **data boundary đã mở rộng**. Những trường mới có thể được lưu vào **broker logs, compacted topics, retry queues, DLQ, stream processing state, SIEM, analytics exports, AI prompts, backups và consumer caches**. Schema compatibility về kỹ thuật **không có nghĩa data classification compatibility về an toàn**.

Bài **“Schema classification (bổ sung 2)”** thuộc chương **API và message** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ **kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ**, đồng thời thực hành **masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ logs, bản sao và dữ liệu kiểm thử** trên toàn vòng đời. Phần **bổ sung 2** nhấn mạnh **việc biến metadata phân loại thành chính sách có thể kiểm chứng tại producer, gateway, schema registry, consumer và lifecycle**, không chỉ dán một nhãn lên file định nghĩa schema.

**Thông điệp chính:** **Một schema đúng cú pháp và tương thích phiên bản chưa đủ an toàn.** Phải xác minh **classification theo field và instance, quyền của từng recipient, payload tối thiểu, luật thay đổi schema và hành vi khi metadata thiếu**. Những mô tả metadata trong ví dụ là **convention nội bộ minh họa**, không phải tiêu chuẩn tự thực thi của OpenAPI, JSON Schema, Avro, Protobuf hay AsyncAPI.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **schema structural validation** với **data sensitivity classification** và **authorization**.
2. Thiết kế taxonomy **label + category + purpose + recipient + retention** cho field, object và message.
3. Xác định **effective classification** khi có nested objects, arrays, union/oneof, free-text, maps và binary attachments.
4. Xây registry/versioned contracts cho **request, response, webhook, broker message và stream event**.
5. Gắn metadata tùy biến đúng cách vào **OpenAPI/JSON Schema, GraphQL, Protobuf, Avro và AsyncAPI**, hiểu giới hạn hỗ trợ.
6. Thiết kế **producer-side projection**, không đưa raw domain entity vào transport rồi trông chờ consumer bỏ trường.
7. Thực thi **actor–tenant–record–action–purpose–recipient checks** trước xuất API hoặc publish event.
8. Quản lý **schema evolution, backward/forward compatibility và policy classification drift**.
9. Hạn rủi ro ở **headers, routing keys, message keys, tracing baggage, retries, DLQ, replay và CDC**.
10. Xác minh **consumer-side enforcement, redaction, IAM, encryption, retention và deletion**.
11. Viết **policy-as-code, pseudocode, schema examples, tests và metrics** gắn với data governance.
12. Nêu giới hạn chính xác của **classification hints, DLP scanning, masking, encryption, field-level labels và generic payload formats**.

## 2. Vì sao phân loại ở cấp schema chưa được giải quyết bởi serializer?

Một serializer xác minh được `recipient_phone` là chuỗi, `order_total` là số và `issued_at` là timestamp. Nhưng điều đó **không trả lời** liệu trường ấy là **CONFIDENTIAL/personal_contact**, có cần cho một webhook hay có thể chia sẻ cho một partner cụ thể.

| Khả năng | Hệ thống có thể biết | Không thể tự suy ra |
| --- | --- | --- |
| JSON Schema validation | Object có thuộc tính và kiểu đúng | Có được gửi PII tới vendor không |
| OpenAPI contract | Endpoint, request/response fields | Actor có quyền xem tất cả field không |
| Protobuf wire compatibility | Field number/type tương thích | Unknown fields có secret không |
| Avro schema resolution | Reader/writer schema có đọc được | Copy sang data lake có hợp purpose không |
| GraphQL type system | Trường và resolver được mô tả | Resolver có SELECT raw RESTRICTED data không |
| AsyncAPI | Channel, messages và bindings | Broker principal/consumer được phép nhận category nào |
| Schema registry | Version và các quy tắc compatibility | Data classification, retention và tenant authorization |
| DLP detector | Một số content patterns/labels | Full purpose/recipient/permission state |
| Field-level encryption | Bảo vệ một phần bytes theo key | Recipient có thẩm quyền xử lý field đó không |

### 2.1. Dữ liệu bị chia sẻ ngay khi transport xảy ra

Dù consumer bỏ trường nhạy cảm khi xử lý, trường đã nằm trong **network request, broker append log hoặc server buffer**. Tối thiểu hóa tốt nhất là **không serialize field thừa ở producer**. Consumer-side filtering là lớp bảo vệ bổ sung, không phải lý do publish full source object.

### 2.2. Schema là mô tả của khả năng, không là thực trạng mọi instance

Một trường có thể **optional** và mặc định vắng, nhưng một message cụ thể có thể chứa nó. Một `details` string thường ít nhạy trong sự kiện A nhưng có PII ở sự kiện B. Phân loại cần kết hợp **contract metadata + provenance + actual value/content risk + task context**, tránh giả mọi value đều có cùng nhãn vì cùng type.

### 2.3. Hợp đồng tự thêm trường làm tăng data surface

Trong schema evolution, developer thêm property `debug_payload` để xử lý lỗi. Nó có thể được auto-serialized vào events cho nhiều consumers. Nếu registry chỉ kiểm **backward compatibility**, thay đổi được chấp nhận dù **sensitivity tăng từ INTERNAL lên RESTRICTED**. Vì vậy CI/CD cần một **classification compatibility gate** tách khỏi type compatibility gate.

## 3. Mô hình phân loại: field, object, event và channel

Cần phân biệt ít nhất bốn cấp:

1. **Field-level:** `recipient_phone` là personal_contact; `access_token` là authentication_secret.
2. **Composite object-level:** `recipient` chứa `name`, `phone`, `address`; nhãn hiệu lực phụ thuộc các fields có mặt và khả năng đọc cùng nhau.
3. **Message/event instance-level:** một message cụ thể có fields tùy trạng thái/version/branch.
4. **Transport/channel/storage-level:** topic, queue, endpoint, DLQ, index và archive phải bảo vệ **mức nhạy cảm có thể đi qua**, không mặc định mọi instance là PUBLIC nếu schema chứa optional RESTRICTED.

### 3.1. Ví dụ hai event có cùng “event_name”

Một `CustomerProfileUpdated` có thể chứa:
- Event A: `customer_safe_ref`, `changed_field_code=NOTIFICATION_PREFERENCE` và `outcome=SUCCESS`.
- Event B: event name như trên nhưng `change_details` nhúng raw passport, phone và address.

Nếu schema cho phép `change_details: any`, **event A không chứng minh event B an toàn**. Registry phải mô tả **allowed variants, field classification, payload bounds và permitted recipients**.

### 3.2. Classification của channel là upper envelope

Một topic chỉ dành cho status events có thể được phép với consumer vận hành. Nếu producer mới publish messages có financial data, **topic policy, retention và consumer ACL hiện tại có thể không còn đủ**. Cần kiểm **upper classification envelope** theo các message types được phép trên channel; khi đổi, phải review **entire downstream consumer graph**, không chỉ producer.

### 3.3. Labels theo category và context

Ví dụ taxonomy minh họa:
- **PUBLIC:** nội dung được phép công bố.
- **INTERNAL:** metadata vận hành hoặc tài liệu nội bộ.
- **CONFIDENTIAL:** contact/financial/case data cần quyền và mục đích.
- **RESTRICTED:** identity document, credentials, high-risk records theo chính sách.
- **UNKNOWN:** không xác định đáng tin; mặc định bảo vệ và review.

Những tên này **không là luật phổ quát** và phải mapping sang taxonomy của tổ chức. Label cần **data category** và **purpose**, bởi không thể quyết mọi hành vi chỉ từ thứ tự nhãn.

## 4. Phân loại theo loại dữ liệu và purpose

Một contract nên mô tả **vì sao field hiện diện và bên nào có quyền dùng**. Không đủ khi chỉ ghi `sensitivity: high`.

| Field trong payload | Category | Purpose minh họa | Quy tắc khởi đầu |
| --- | --- | --- | --- |
| `event_code` | operational_metadata | Theo dõi trạng thái | ALLOW theo schema |
| `shipment_safe_ref` | pseudonymous_identifier | Liên kết một shipment có quyền | CONDITIONAL, vẫn linkable |
| `status_code` | operational_status | Giải thích giao hàng | ALLOW theo actor/task |
| `event_timestamp` | operational_time | Sắp xếp/kiểm toán | Precision/time scope phù hợp |
| `recipient_name` | personal_contact | Delivery handoff cụ thể | Chỉ approved carrier task |
| `recipient_phone` | personal_contact | Contact trong cửa sổ giao hàng | Omit khỏi general status topic |
| `full_address` | personal_location | Physical delivery | Restricted partner projection |
| `identity_document` | identity_document | KYC/review chuyên biệt | NEVER trên general event |
| `payment_token` | payment_secret | Thanh toán qua trusted processor | NEVER trên shipping event |
| `access_token` | authentication_secret | Authentication | NEVER_SEND_IN_BUSINESS_PAYLOAD |
| `user_notes` | unstructured_personal_content | Case-specific support | Content classification; omit mặc định |
| `model_prompt` | derived_sensitive | Specialized AI monitoring | OFF_BY_DEFAULT nếu raw |
| `source_object_url` | link_or_capability | Resolver access | Không truyền signed URL chung |
| `unknown_extension` | UNKNOWN | Chưa được duyệt | DROP/REVIEW |

### 4.1. Identifier an toàn tương đối, không tuyệt đối

Một opaque `customer_ref` có thể **không chứa email trực tiếp** nhưng vẫn cho phép liên kết nhiều events và truy ngược tới người. Không gọi nó anonymous chỉ vì khó đọc. Quản lý **mapping access, key/domain, TTL và purpose**.

### 4.2. Secret cần policy khác contact

Nếu một credential lộ trong event, chỉ redact hay xóa message có thể không đủ vì credential vẫn còn hiệu lực và đã đi qua multiple consumers. Cần đánh giá **revoke/rotate, access investigation, copies và remediation**. Còn với personal_contact, xử lý có thể cần **restrict access, recipient follow-up, retention/erasure** tùy tình huống.

### 4.3. Retention không suy từ label

Hai messages đều CONFIDENTIAL có thể có **record purpose, anchor và retention khác nhau**. Event policy cần `retention_rule_ref` theo **record class/purpose/source/recipient**, không đặt một số ngày toàn cục chỉ theo PUBLIC/RESTRICTED.

## 5. Provenance: ai gắn nhãn và nhãn còn hiệu lực không?

Schema metadata phải có **nguồn đáng tin**. Nếu producer hoặc client tự gửi `classification: PUBLIC`, không thể dùng làm permission để phát message chứa RESTRICTED fields.

### 5.1. Phân biệt các nguồn label

| Nguồn | Giá trị sử dụng | Cần kiểm gì |
| --- | --- | --- |
| Registry do data owner duyệt | Contract field category | Version, approver, purpose |
| Source data catalog | Label của record/field nguồn | Provenance và source revision |
| DLP content detector | Pattern/classifier confidence | Coverage, false negatives/positives |
| Producer metadata | Hints bổ sung | Không dùng tự cấp quyền |
| Client-provided header | User assertion | Untrusted; validate hoặc ignore |
| Consumer-derived tag | Phân tích sau nhận | Không thay source classification |
| Schema diff scanner | Cảnh báo field mới | Không biết mọi value semantics |
| Incident review | Reclassification có căn cứ | Authority, evidence và rollback |

### 5.2. Effective label khác declared label

Declared schema có thể mô tả **mức tối đa/allowed categories**; instance thực tế có thể **cao hơn hoặc khác** nếu free-text chứa passport number hoặc mixed fields. Khi observed category vượt contract, producer phải **deny/drop/quarantine theo policy**, không “nâng label” rồi publish vào kênh ít quyền.

### 5.3. Version ràng buộc policy

Một data contract version `v3` đi cùng **classification version, producer implementation version, purpose policy version và allowed recipient set**. Thay schema `v4` mà không cập nhật registry/capability có thể tạo schema drift. Decision nên ghi **safe refs tới version thực tế**, không phải raw payload.

## 6. Các metadata tối thiểu cần cho một classified field

Một field entry không chỉ có tên/kiểu:

| Thuộc tính | Giải thích |
| --- | --- |
| `field_path` | Path ổn định trong schema, ví dụ `recipient.contact.phone` |
| `data_type` | string/int/object/bytes/message/ref/union |
| `data_category` | personal_contact, financial_record... |
| `declared_label` | Nhãn đã được phê duyệt |
| `label_provenance_ref` | Ai/source nào xác nhận |
| `purpose_refs` | Những mục đích cụ thể được phép |
| `necessary_for` | Event/API task cần field ở đâu |
| `allowed_recipient_classes` | Internal service, carrier, audit... |
| `default_projection` | ALLOW/OMIT/TRANSFORM/REVIEW |
| `transform_ref` | Tokenize, generalize, bucketize, mask policy |
| `free_text_policy` | Content rules, max length, unknown treatment |
| `max_items/max_length` | Payload bounds, tránh arbitrary maps |
| `retention_rule_ref` | Theo data lifecycle/record class |
| `version_introduced` | Tăng khả năng review schema changes |
| `owner_and_review_state` | Data owner, approval, expiry/review |
| `serialization_policy` | Không ghi raw trong headers/logs |
| `source_field_ref` | Lineage đến field/record nguồn |
| `incident_action` | Secret rotation/recipient review khi cần |

### 6.1. `nullable` không phải `optional-for-purpose`

Một field có thể cho phép null theo type nhưng vẫn **không được gửi** trong use case thường. Cần policy **field visibility per consumer/task**, không hiểu `nullable: true` là giấy phép publish raw value lúc có.

### 6.2. Default values có thể là dữ liệu

Một default chứa email mẫu thật, token hoặc internal endpoint trong schema/example có thể tự tạo leak trong **docs, SDK codegen và test fixtures**. Dùng **synthetic examples**; không copy production records vào default/few-shot snippets.

### 6.3. Metadata là chính sách, không chỉ documentation

Nếu annotation chỉ nằm trong README hoặc schema registry mà producer không đọc thì **không có enforcement**. Kiểm tra build/runtime phải gắn **field paths/decision rules** với actual serialization và consumers; không báo policy active chỉ vì metadata đầy đủ.

## 7. Nested objects, arrays, maps và unknown fields

Những cấu trúc động tạo khó khăn lớn hơn các trường scalar.

### 7.1. Nested message

Ví dụ `shipment.recipient.phone` có category personal_contact; `shipment.recipient.identity_scan` RESTRICTED. Nếu API chọn nguyên object `recipient`, có thể **vô ý mang cả identity_scan**. Chọn **field-by-field projection** tại producer, không serialize nested object rồi xóa ở consumer.

### 7.2. Arrays và repeated fields

Một array `participants[]` có thể chứa nhiều cá nhân với quyền riêng. Classification của array phụ thuộc **các phần tử thực**, nhưng channel phải sẵn policy cho **mức dữ liệu có thể xuất hiện**. Giới hạn **max items, allowed relationship, actor scope**; không cho exporter lặp vô hạn records.

### 7.3. Map<string, Any> và extension fields

`metadata: object` hoặc `Map<string, string>` có thể chứa `api_key`, `email` và `address` dưới tên mới. Với free-form maps:
- Cho phép **keys thuộc registry hữu hạn**.
- Có **max depth/length/items/serialized size**.
- Kiểm **type và content risk**.
- Unknown keys phải **drop/review** trước publish.
- Không tự classify cả map là INTERNAL vì field tên `metadata`.

### 7.4. Union/oneof

Một event variant `PaymentAuthorized` có thể có `status_only` hoặc `card_payment_details`. Chỉ vì một branch an toàn không nghĩa cả union có thể gửi qua topic status. Registry phải biết **variant-specific labels**, và producer/consumer chỉ cho **allowed branch per purpose**.

### 7.5. Binary attachments

`bytes document`, Base64 strings, signed URLs và MIME multiparts có thể chứa **PDF, hình, OCR, metadata EXIF, dữ liệu ẩn**. Schema ghi `type=bytes` không phân loại được content. Cần **declared intended category, allowed media, scanning capability, external object scope và fail-safe** khi không inspect được.

### 7.6. Unknown protobuf fields/JSON additionalProperties

Một consumer có thể giữ unknown fields khi parse/re-serialize, tùy runtime/version. Một field mới RESTRICTED có thể **đi xuyên qua old bridge service** dù bridge không đọc được semantics. Không coi parser lờ field là đã xóa khỏi message; cần explicit **schema-mediated projection/stripping** và tests theo runtime thực.

## 8. Effective classification khi biến thể và ngữ cảnh thay đổi

Một event class có thể hỗ trợ nhiều types/variants. Không thể chỉ gán **một nhãn thấp nhất** rồi hy vọng runtime luôn gửi biến thể an toàn.

### 8.1. Ba cấp đánh giá

1. **Contract ceiling:** nhãn cao nhất mà schema/variant có thể chứa.
2. **Instance observed label:** nhãn hiệu lực từ các trường/giá trị/nguồn có mặt, trong scope có thể xác minh.
3. **Recipient allowed envelope:** recipient/channel được phép nhận những categories và labels nào cho task.

Ví dụ contract có optional `identity_evidence` RESTRICTED, nhưng event instance chỉ có `status_code`. Producer có thể chọn **project safe event variant** cho general topic, không bắt toàn topic nhận RESTRICTED nếu thiết kế **tách contracts/variants/channel** rõ. Nhưng nếu general topic vẫn cho producer gửi raw branch, **upper envelope và ACL phải coi rủi ro đó là hiện hữu**.

### 8.2. Ngữ cảnh có thể làm dữ liệu nhạy hơn

Các fields `postal_area`, `time` và `rare_condition_code` có thể riêng lẻ ít nhạy, nhưng ghép lại tạo **quasi-identifier**. Với data category dựa trên linkage/inference, policy có thể cần **composite classification**; không chỉ max đơn giản của từng label là đủ.

### 8.3. Incompatible classification dù type compatible

Một `string notes` có thể trước chỉ chứa reason enum, sau developer ghi natural-language customer complaints. Type không đổi nên backward compatibility PASS, nhưng classification **từ INTERNAL lên CONFIDENTIAL/RESTRICTED**. Cần **semantic change gate** và consumer review.

## 9. REST/OpenAPI: khai báo schema mà không mở thông tin nhạy cảm

OpenAPI mô tả paths, parameters, request/response bodies và schemas. Có thể dùng **vendor extensions `x-...`** để gắn metadata, nhưng **OpenAPI không tự định nghĩa một chuẩn thực thi data classification cho mọi extension**; tools có thể bỏ qua hoặc không bảo vệ runtime.

### 9.1. Ví dụ OpenAPI fragment minh họa

~~~yaml
openapi: 3.1.0
info:
  title: Shipment API (illustrative)
  version: "1.0"
paths:
  /v1/shipments/{shipment_ref}/status:
    get:
      operationId: getShipmentStatus
      x-approved-purpose: current-shipment-status-view
      x-data-contract-ref: shipment-status-projection-v2
      parameters:
        - name: shipment_ref
          in: path
          required: true
          schema: {type: string, maxLength: 96}
          description: Opaque reference; server checks actor/tenant relationship
      responses:
        "200":
          description: Authorized minimal status result
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ShipmentStatus"
components:
  schemas:
    ShipmentStatus:
      type: object
      additionalProperties: false
      required: [shipment_ref, status_code, delivery_window]
      properties:
        shipment_ref:
          type: string
          maxLength: 96
          x-data-category: pseudonymous_identifier
          x-classification: CONFIDENTIAL
          x-recipient-rule: approved-current-customer
        status_code:
          type: string
          enum: [ON_TIME, DELAYED, DELIVERED, REVIEW_REQUIRED]
          x-data-category: operational_status
          x-classification: INTERNAL
        delivery_window:
          type: string
          maxLength: 80
          x-data-category: operational_time
          x-classification: INTERNAL
      x-data-contract-version: "2"
~~~

### 9.2. Runtime không tự kiểm trường nhạy vì có extension

Các `x-data-category`, `x-classification` và `x-recipient-rule` là **custom conventions**. Nếu gateway/SDK chỉ validate JSON Schema shape, nó sẽ không tự kiểm **actor/tenant/purpose**. Cần **trusted authorization middleware + application projection + response validation**, và contract tests chứng minh field mới không tự xuất ra.

### 9.3. Response schema có thể được tái sử dụng sai

Một schema `Customer` đầy đủ được dùng chung cho **read, update, export và partner webhook** tạo over-sharing. Nên có **operation-specific schemas** như `CustomerContactForDelivery`, `CustomerStatusView`, `CustomerRestrictedReview`, với per-field/category policies. Sử dụng `readOnly`/`writeOnly` đúng OpenAPI semantics không đồng nghĩa được phép chia sẻ field tới mọi caller.

### 9.4. Parameters cũng là data surfaces

Path/query/header có thể chứa email, token hoặc customer references; API gateway/access logs có thể ghi chúng. **Prefer opaque refs, route templates, minimal query parameters**, validate authorization/format, và không lấy full URL làm trace attribute.

## 10. JSON Schema: annotations, validation và limits

JSON Schema có thể mô tả **types, required fields, additionalProperties, patterns, enum, arrays, variants** và một số annotations. Những ràng buộc này giúp **giảm dữ liệu thừa về cấu trúc**, nhưng không xác định người nhận có quyền hay giá trị string có chứa PII.

### 10.1. Schema response tối thiểu

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:example:shipment-status-v2",
  "type": "object",
  "additionalProperties": false,
  "required": ["shipment_ref", "status_code"],
  "properties": {
    "shipment_ref": {
      "type": "string",
      "maxLength": 96,
      "x-data-category": "pseudonymous_identifier",
      "x-classification": "CONFIDENTIAL"
    },
    "status_code": {
      "type": "string",
      "enum": ["ON_TIME", "DELAYED", "DELIVERED"],
      "x-classification": "INTERNAL"
    }
  }
}
~~~

Các keywords `x-data-category`/`x-classification` ở trên là **custom metadata**, không là JSON Schema validation keywords chuẩn và thường bị validator bỏ qua khi không có extension xử lý riêng. Với extension nghiêm túc, có thể cần **custom vocabulary/meta-schema/tooling** và versioned registry.

### 10.2. `additionalProperties: false` giúp đóng object, nhưng chưa đủ

Một field `details: string` vẫn có thể chứa full raw PII. Có thể áp **bounded length + content constraints + task-specific allowlist**. Các object nested cũng phải đóng/kiểm riêng; `additionalProperties: false` ở root không tự áp cho mọi nested object.

### 10.3. JSON Schema cho `oneOf`/`anyOf`

Một schema union cần quy định **which variant is allowed for which consumer**. `oneOf` có thể bảo đảm structural matching trong vài trường hợp nhưng **không định tuyến classification**. Một variant mới chứa bank account data phải kích hoạt **consumer and policy review**.

### 10.4. Không sửa bằng xóa fields sau parse nếu raw đã đi qua kênh

Consumer-side `stripUnknownFields()` có thể giảm downstream use, nhưng raw field vẫn ở **network, broker, body parser, request logs**. Producer projection + gateway validation là lớp quan trọng nhất; consumer strip là defense-in-depth.

## 11. GraphQL: field authorization và cost/sensitivity budget

GraphQL schema cho client tự chọn fields, khiến **field selection** trở thành một phần của security policy. Type system tự mô tả các fields nhưng không tự kiểm **who can resolve** hoặc **which source rows** được đọc.

### 11.1. Ví dụ GraphQL schema có directive metadata giả định

~~~graphql
# @classified là custom directive cần được app/tooling định nghĩa & thực thi.
directive @classified(
  category: String!
  level: String!
  purpose: String
) on FIELD_DEFINITION

type ShipmentStatus {
  shipmentRef: ID!
    @classified(category: "pseudonymous_identifier", level: "CONFIDENTIAL")
  statusCode: String!
    @classified(category: "operational_status", level: "INTERNAL")
  deliveryWindow: String
    @classified(category: "operational_time", level: "INTERNAL")
}

type Query {
  shipmentStatus(ref: ID!): ShipmentStatus
}
~~~

GraphQL directive trong ví dụ là **documentation/metadata nếu chưa có middleware resolver thực thi**, không tự tạo authorization. Backend cần **field-level + object-level + tenant/resource authorization**, kể cả aliases/fragments, nested resolvers và introspection handling theo policy.

### 11.2. Selection set không bảo đảm truy vấn ít ở DB

Client chỉ chọn `statusCode` nhưng resolver có thể **load full ShipmentEntity** hoặc JOIN CustomerEntity. Đúng minimization cần **field-aware query planning/projections**, DataLoader scoped caching và tests SQL thật, không chỉ nhìn response JSON.

### 11.3. Bảo vệ cost và inference

Cho phép filter/sort/count theo một field RESTRICTED dù field không hiển thị có thể tiết lộ thông tin qua kết quả hoặc timing. Cần **query complexity/depth budget, authorized filter/order dimensions, row-level scopes và small-group controls**.

### 11.4. Schema introspection

Ẩn GraphQL introspection không thay authorization. GraphQL schema có thể mô tả tên fields nhạy cảm; bảo vệ thực ở **resolver and data access PEP**. Nếu hạn introspection vì business/security lý do, vẫn phải test query paths không thể đọc field trái quyền.

## 12. Protobuf/gRPC: field numbers, options, oneof và unknowns

Protobuf xác định `field number`, wire type và message structure. Trong gRPC, **headers/metadata, message body và trailers** đều có thể chứa dữ liệu nhạy cảm. Truyền thông qua HTTP/2 có TLS không đồng nghĩa recipient được phép đọc fields.

### 12.1. Ví dụ schema minh họa

~~~proto
syntax = "proto3";

package shipping.v1;

// Classification được quản trị trong registry song song hoặc custom options
// có định nghĩa hợp lệ; comment không phải enforcement.
message ShipmentStatusEvent {
  string shipment_ref = 1;
  string status_code = 2;
  int64 occurred_at_unix_ms = 3;
  string policy_version = 4;
}

// Không thêm phone, identity bytes vào event chung.
// Nếu cần purpose đặc thù, dùng hợp đồng/channel riêng.
message CarrierDeliveryHandoff {
  string shipment_ref = 1;
  string recipient_contact_token = 2;
  string delivery_window = 3;
}
~~~

### 12.2. Field numbers là contract, không được tái sử dụng tùy tiện

Khi xóa field, nên **reserve field numbers/names** theo Protobuf practices, không lấy số cũ cho category khác vì có thể khiến parser cũ diễn giải sai hoặc dữ liệu tồn lưu/replay. Kiểm compatibility cả **schema semantics và category** khi thêm field.

### 12.3. Custom options

Nếu muốn khai báo classification bằng Protobuf custom field options, cần **định nghĩa extension trong `google.protobuf.FieldOptions`**, build integration và generator/interceptor để enforce. Không thể chỉ viết `(classified)=RESTRICTED` nếu option chưa tồn tại. Ví dụ ở đây dùng **metadata registry riêng** để tránh giả cú pháp chuẩn.

### 12.4. Unknown fields và relay services

Một service trung gian parse phiên bản cũ rồi re-serialize phiên bản mới có thể giữ hoặc bỏ unknown fields tùy implementation. Nếu cần chắc chắn không truyền fields mới RESTRICTED tới recipient cũ, dùng **new approved message projection** chứ không chỉ chuyển nguyên parsed message. Test **unknown-field retention behavior** theo thư viện/runtime thực.

### 12.5. gRPC metadata

`authorization`, tokens, tenant IDs, tracing baggage hoặc raw email trong gRPC metadata đều có rủi ro. **Transport metadata được xử lý qua auth context tin cậy**, không đưa vào business event hay logs/traces tự động. Không dùng một tenant_ref tùy client gửi để cấp quyền.

## 13. Avro và schema registry: compatibility không phải clearance

Avro writer/reader schema resolution giúp event consumers đọc được dữ liệu qua versions, nhưng **backward/forward/full compatibility** là thuộc tính **kiểu/cấu trúc**, không tự chứng minh **được phép publish/share data category mới**.

### 13.1. Avro-like schema có docs để minh họa

~~~json
{
  "type": "record",
  "name": "ShipmentStatusChanged",
  "namespace": "example.shipping.v1",
  "doc": "Status-only event; field classification is in trusted contract registry.",
  "fields": [
    {"name": "shipment_ref", "type": "string"},
    {"name": "status_code", "type": "string"},
    {"name": "occurred_at_ms", "type": "long"},
    {"name": "policy_version", "type": "string"}
  ]
}
~~~

Avro schema có thể có metadata tùy biến, nhưng thư viện/registry xử lý khác nhau; **không dựa vào thuộc tính lạ để kỳ vọng mọi consumer enforce**. Registry riêng cần map **field path → category/label/allowed recipients** và validate producer output.

### 13.2. Trường optional mới có thể là security-breaking

Bổ sung `recipient_phone` dưới union `["null","string"]` với default `null` có thể vẫn backward-compatible nhưng **đổi upper sensitivity envelope của event**. Nếu topic có consumers general ops, phải **deny publication hoặc tách topic/projection** cho contact-specific use case.

### 13.3. Schema ID trong message chưa chứng minh nội dung an toàn

Broker schema ID giúp biết format, nhưng producer có thể **gắn ID sai, bọc raw data trong bytes/string, hoặc gửi out-of-band metadata**. Runtime phải kiểm **actual content, owner/source, schema version, policy, channel ACL và payload size** theo threat model.

### 13.4. Schema evolution của decimals/time/enum cũng ảnh hưởng mục đích

Chuyển từ `delay_reason_code` enum thành free-text reason có thể lộ customer notes; mở precision của `location` từ thành phố tới GPS exact có thể tăng sensitivity dù data type vẫn string/record. **Semantic compatibility review** không chỉ xem names/types.

## 14. AsyncAPI và message contracts: channel, operation, payload

AsyncAPI là công cụ mô tả asynchronous API/channel/messages/bindings, nhưng nội dung contract không tự cấp **topic ACL, event producer authorization, DLP hoặc retention**. Các phiên bản AsyncAPI khác nhau có syntax khác; ví dụ bên dưới là **minh họa khái niệm**, không khẳng định mọi parser nhận nguyên định dạng.

### 14.1. Contract concept theo thông điệp

~~~yaml
contract_id: shipment-status-changed-event-v3
documentation_format: AsyncAPI-inspired illustration
channel: shipping.status.changed
operation: publish
producer_service_ref: approved-shipment-service
schema_ref: shipment-status-changed-schema-v3
schema_version: 3
classification_envelope: CONFIDENTIAL
allowed_categories:
  - pseudonymous_identifier
  - operational_status
  - operational_time
approved_consumers:
  - shipment-status-projector
  - authorized-notification-service
denied_payload_categories:
  - identity_document
  - authentication_secret
  - financial_secret
  - raw_personal_contact
transport:
  key_classification: CONFIDENTIAL
  header_allowlist:
    - event_type
    - schema_version
    - trace_ref
  content_type: application/json
lifecycle:
  retention_rule_ref: approved-status-event-retention
  replay_policy_ref: status-replay-current-authorization
  dlq_policy_ref: sanitized-status-dlq
~~~

### 14.2. Tách event loại/recipient khác nhau

Nếu consumer notification cần địa chỉ liên hệ một thời gian ngắn, không nên **mở rộng status event chung** để mang full contact cho mọi consumer. Tạo **carrier handoff command/event chuyên biệt** với tenant/recipient scope, retention, encryption và field allowlist riêng. Cũng không lộ contact qua message key hoặc routing header.

### 14.3. Consumer inventory

Schema registry cần liên kết **event type → topics/queues → subscribers → data categories → purposes → copies**. Thay `allowed_categories` phải kích hoạt review ở **tất cả consumer principals**, vì một subscriber trước đó chỉ cần status có thể nhận thêm contact mà không update code.

### 14.4. Broker transport config

Topic ACL, mTLS/SASL, retention, compaction, quotas, replication và cloud regions phải được cấu hình qua broker/platform. Contract annotation là **intent**, không tạo Kafka ACL hay encryption tự động. Tests phải xác minh **actual producer/consumer grants và topic retention**.

## 15. Message envelope: header, key, routing và body đều phải được phân loại

Một message thường có nhiều phần **ngoài payload JSON/Protobuf**. Nếu chỉ quét body, thông tin nhạy cảm có thể bị chuyển qua **topic name, message key, routing key, header hoặc trace baggage**.

| Thành phần | Ví dụ rủi ro | Chính sách khởi đầu |
| --- | --- | --- |
| `topic/queue name` | Tên tenant/customer trong channel name | Static approved names, không raw IDs |
| `partition/message key` | Customer email hoặc phone | Safe scoped ref khi cần ordering |
| `event_type` | Controlled event code | ALLOW theo registry |
| `schema_id/version` | Version marker | ALLOW, không là permission |
| `tenant_id` header | Linkable identifier, caller spoofing | Verify trusted identity; không lấy từ client như authority |
| `authorization` header | Bearer/API token | NEVER copy into business events |
| `trace/baggage` | User email, raw session ID | Minimal safe correlation |
| `reply_to` | Attacker-controlled destination | Approved routing/policy |
| `correlation_id` | Raw customer ID hoặc token | Validated/opaque, TTL |
| `retry_count` | Operational metadata | Bounded counter |
| `content_type` | Format description | ALLOW, không nói content đã safe |
| `payload` | Structured data + free text | Field/category/schema enforcement |
| `attachment URL` | Signed URL là bearer capability | Deny general routing; scoped resolver |
| `dead_letter_reason` | Exception message lặp PII | Safe reason code |

### 15.1. Routing key cũng là dữ liệu

Một Kafka key = `john@example.test` có thể được lưu trong broker log, replica, compacted topic và consumer metrics. Đổi `value` thành minimal JSON mà giữ PII ở key **chưa đạt minimization**. Dùng **approved safe partition key hoặc opaque scoped reference** có kiểm joinability.

### 15.2. Header classification không do client tự cấp quyền

Trường `classification=PUBLIC` do producer/client truyền có thể hữu ích để quan sát drift, nhưng **không phải label đã xác minh**. Enforcement cần **trusted registry + source provenance + actual message category**, và reject nếu advertised label thấp hơn effective classification.

### 15.3. Tránh tên dynamic từ dữ liệu chủ thể

Topic `orders.customer@example.test` hoặc S3 object prefix có raw user name có thể được ghi vào **metrics, audit, monitoring và backup**. Static topics + safe refs, ACL theo tenant/domain được review, không dùng namespace naming như replacement cho authorization.

## 16. Producer-side data minimization: điểm kiểm soát trước serialize

Producer có thể biết nhiều dữ liệu hơn recipient. Nó phải tạo **event-specific projection** dựa trên task và hợp đồng, thay vì **publish domain entity** rồi yêu cầu consumer tự bỏ cột thừa.

### 16.1. Event producer đúng vai trò

~~~mermaid
flowchart TD
    SOURCE[Authorized business record and change] --> PURPOSE[Resolve event purpose + recipient contract]
    AUTH[Actor/service identity + tenant + action policy] --> PURPOSE
    REGISTRY[Verified schema classifications and field rules] --> PROJECT[Field-level projection]
    PURPOSE --> PROJECT
    SOURCE --> PROJECT
    PROJECT --> VALIDATE[Schema, category, value, length and payload budget]
    VALIDATE -->|UNKNOWN / disallowed| STOP[Drop, deny or restricted review]
    VALIDATE -->|Approved| BUILD[Minimal payload + safe envelope]
    BUILD --> PRELOG[Metadata-only audit before SDK]
    BUILD --> PUBLISH[Approved topic/recipient publish]
    PUBLISH --> RECEIPT[Observe broker publish result]
    RECEIPT --> LINEAGE[Safe evidence + copy inventory]
~~~

### 16.2. Projection sớm hơn SDK

Nếu ứng dụng tạo full `CustomerEntity` và serializer tự động serialize trước khi filter, dữ liệu có thể đã nằm trong **heap, wire buffer, interceptor logs hoặc retry envelopes**. Tốt hơn là query nguồn **đúng cột/row**, xây `StatusChangedEvent` từ **allowed fields**, rồi validate trước publisher. Cũng kiểm **domain object.toString() và exception paths**.

### 16.3. Schema field allowlist và recipient allowlist khác nhau

`recipient_phone` có thể thuộc contract **CarrierDeliveryHandoff** nhưng **không nằm trong contract ShipmentStatusChanged**. Nếu producer gọi nhầm event type, phải **reject, không tự “nâng classification”** rồi gửi tới general channel. Một dữ liệu hợp lệ ở use case A không mặc nhiên hợp lệ ở use case B.

### 16.4. Publish time authorization

Service account có quyền publish topic không chứng minh nó được quyền **đọc hồ sơ nguồn và chia sẻ contact theo purpose**. Producer phải có **current business authorization**, và broker topic ACL chỉ là **transport layer**. Với actor-initiated event, bind actor/task decision vào operation có kiểm soát thay vì trust arbitrary user header.

### 16.5. Transactional outbox

Outbox có thể cải thiện tính nhất quán giữa DB update và publish, nhưng **outbox table bản thân là bản sao dữ liệu**. Chỉ ghi **minimal approved event payload hoặc safe references**, không lưu raw full entity. Outbox retention, CDC, logs, database backups và replay đều cần classification/expiry riêng.

## 17. Consumer-side policy: không nhận mọi field chỉ vì parse được

Mỗi consumer có **approved purposes, needed fields, retention và downstream recipients** riêng. Consumer phải kiểm **schema/version, source identity, tenant, category, allowed variant, lifecycle và action**, không chỉ deserialize thành object.

### 17.1. Luồng consumer tin cậy

~~~mermaid
flowchart TD
    BROKER[(Broker topic / subscription)] --> RECEIVE[Receive envelope + authenticated producer context]
    RECEIVE --> CHECK[Check schema ID/version and trusted source]
    CHECK --> POLICY[Evaluate consumer contract, category, tenant, purpose]
    POLICY -->|Denied/unknown| REJECT[Safe NACK, restricted quarantine or alert]
    POLICY -->|Allowed| STRIP[Strict projection of approved fields]
    STRIP --> ACTION[Perform authorized business action]
    ACTION --> STORE[(Approved local store/cache)]
    ACTION --> AUDIT[Minimal processing evidence]
    REJECT --> AUDIT
    STORE --> LIFE[Retention, revoke, deletion, replay controls]
~~~

### 17.2. Consumer metadata không cấp quyền nguồn

Một subscription `shipment-status-updates` không cấp cho consumer quyền tra cứu full CustomerEntity từ source. Nếu consumer cần thông tin bổ sung, gọi **purpose-scoped API** có authorization/field projection, không dùng event `customer_ref` như bearer token để mở toàn database.

### 17.3. Unknown field preservation

Một consumer “chỉ đọc status” nhưng forward raw message nguyên vẹn tới analytics topic vẫn có thể làm lộ `phone` mới thêm. Khi chuyển tiếp, **build new event from allowlist**, không `forward(originalBytes)` trừ khi purpose, classification và recipient của đường relay đều được review rõ. Với pass-through proxy, boundary phải được threat-model như **full-content forwarding**.

### 17.4. Poison message có thể mang dữ liệu nhạy cảm

Khi payload lỗi schema, đừng gửi nguyên bytes vào general DLQ hoặc log stack. Trả **safe validation reason, schema ID, event ref, source, version và category code**; raw evidence nếu cần phải tới **restricted quarantine** có IAM/TTL và quyền review riêng.

### 17.5. Idempotency không thay authorization

Message duplicate có thể được dedup bằng event ID, nhưng event ID phải **opaque, collision-resistant/unique theo domain được thiết kế**, không là raw user identifier. Consumer phải kiểm **current business state** trước side effects nếu quyền/lifecycle có thể đã đổi.

## 18. Quyền và mục đích: actor–tenant–resource–recipient

**Schema classification không là authorization engine**. Một field được gắn CONFIDENTIAL không nói ai đang được xem. Quyết định trao đổi dữ liệu cần các tín hiệu sau:

| Thuộc tính | Vai trò |
| --- | --- |
| `actor` | Người/service đã xác thực |
| `action` | READ, PUBLISH, CONSUME, FORWARD, EXPORT, REPLAY |
| `tenant` | Tenant từ trusted identity, không client assertion |
| `resource` | Record/object và relationship hiện tại |
| `purpose` | Approved business task |
| `field/category` | Dữ liệu cần và mức nhạy cảm |
| `recipient` | Consumer principal, vendor, region, tenant |
| `policy_version` | Decision rules đã duyệt |
| `source_version` | Dữ liệu còn đúng/active không |
| `time` | Quyền/đơn hàng/case còn hiệu lực? |
| `amount` | Rows/records/bytes/stream volume |
| `destination` | Topic, DLQ, log, cache, AI model, export |

### 18.1. Một sơ đồ bốn lớp

- **Business PEP:** truy vấn đúng row/field và actor relationship ở source.
- **Schema PEP:** xác minh event variant/categories, projection và lengths.
- **Transport PEP:** publish/subscribe ACL, mTLS/service identity, topic routing.
- **Recipient PEP:** giới hạn xử lý, re-share/export, retention và deletion downstream.

Không lớp nào thay lớp khác. Nếu business PEP bị bypass, một event vẫn có thể serialize đúng schema nhưng **chứa record của người khác**.

### 18.2. Data sharing agreement và purpose

Một partner vận chuyển có thể cần contact của **chuyến giao hiện tại**, nhưng không được nhận toàn lịch sử khách hàng hoặc fraud flags. Xây **specialized recipient contract**: source projection, field/category allowlist, per-record authorization, expiry và downstream retention. Không allow all `CONFIDENTIAL` cho partner domain chỉ vì có hợp đồng chung.

### 18.3. Producer/consumer là principals riêng

Một application có quyền đọc internal customer table không đồng nghĩa có quyền publish RESTRICTED fields ra general topic. Consumer được subscribe operational channel không đồng nghĩa được phép **export contents sang analytics SaaS**. Cần purpose/recipient checks ở từng hop.

## 19. Schema evolution: compatibility theo kiểu và compatibility theo chính sách

Một schema thay đổi cần qua **hai cổng kiểm độc lập**:

1. **Structural compatibility:** old/new producers/consumers có parse đúng không?
2. **Classification/authorization compatibility:** sự thay đổi có đưa thêm category, precision, recipient, retention hoặc trust boundary mới không?

### 19.1. Những thay đổi cần review

| Thay đổi schema | Có thể type-compatible? | Data risk |
| --- | --- | --- |
| Thêm optional `recipient_phone` | Có | Tăng personal_contact trên general event |
| Thay enum reason bằng free-text | Có thể | PII/secret trong natural language |
| Thay city thành exact GPS | Có thể | Tăng location precision/sensitivity |
| Mở `additionalProperties` | Có thể | Unknown fields trở thành payload |
| Thêm `bytes attachment` | Có thể | Tài liệu chưa phân loại/encoded secrets |
| Đổi `customer_ref` sang email raw | Có thể string giữ nguyên | Tăng linkability/rò PII |
| Mở public response field | Có thể | Recipient/actor scope đổi |
| Thay retention topic 7→365 ngày | Không thay schema | Data lifecycle risk lớn |
| Dùng topic cũ cho finance events | Wire có thể parse | Consumer scope không còn phù hợp |
| Đổi field number Protobuf sai | Thường nguy hiểm | Data misinterpretation/migration |
| Đổi default value sang PII ví dụ | Có thể | Secrets trong docs/build |
| Mở export recipient mới | Không thay schema | Transfer/purpose risk |
| Thêm nested object mới | Có thể | Raw entity overfetch |
| Đổi producer theo SDK/serializer mới | Có thể | Unknown field preservation |
| Thêm AI tool consumer | Có thể | Input/model telemetry leakage |

### 19.2. Policy break dù schema non-breaking

Một change `recipient_phone?: string` thường có thể được đọc bởi old consumer không quan tâm field; nhưng **broker lưu nguyên dữ liệu và new consumer có thể đọc**. Registry gate phải có **sensitivity-diff, recipient inventory diff và topic envelope check**, không chỉ kiểm compatibility type.

### 19.3. Classification downgrade là quy trình riêng

Chuyển field label từ RESTRICTED xuống INTERNAL không nên do developer tự đổi annotation. Cần **data owner approval, source evidence, purpose review, security/privacy verification, propagation to docs/index/backups khi phù hợp**, và kiểm history: event cũ vẫn có thể chứa RESTRICTED data.

### 19.4. Không reuse một event name cho semantics khác hoàn toàn

Nếu `OrderUpdated` ban đầu chỉ status nhưng sau thêm payment and identity fields, có thể nên tạo **event type/channel mới** với classifier envelope riêng. Giữ tên cũ mà mở rộng quá nhiều khiến consumers không biết họ đang nhận dataset khác.

## 20. Upcasting/downcasting và chống hồi sinh dữ liệu ngoài contract

Khi replay hoặc migrate event versions, hệ thống thường **upcast old payload sang schema mới**, hoặc **downcast để phục vụ client cũ**. Conversion có thể tạo ra rò rỉ nếu dùng raw source/bản ghi cũ.

### 20.1. Upcaster chỉ tạo fields theo policy

Một upcaster `v1 → v2` có thể thêm `recipient_contact` từ original event store dù v2 consumer chỉ cần status. Chỉ nên **map approved fields**; nếu cần enrichment, gọi **current authorized data source** với purpose, không tự nhúng raw contact vào replay.

### 20.2. Downcaster không chỉ xóa type field names

Một field mới được mã hóa trong `details` string/JSON blob có thể vẫn đi qua old serializer. Downcast phải tạo **new approved projection**, validate categories và reject unknown extension bags, không chuyển tiếp raw byte representation.

### 20.3. Thời gian và quyền thay đổi khi replay

Một message được publish hợp lệ năm trước chưa chắc được xử lý/forward bởi consumer mới hôm nay vì **recipient, source lifecycle, retention, consent/purpose hoặc tenant assignment** có thể đã đổi. Replay phải kiểm **purpose replay, current policy và deletion ledger**, không coi original publish approval là bất biến.

### 20.4. Migration evidence

Lưu tối thiểu **old/new schema IDs, mapping rules version, safe record count, rejection count, target/consumer scope, policy decision và restore/replay timestamp**. Không log raw old payload trong migration report để “chứng minh” conversion.

## 21. Retry, dead-letter queue và poison messages

Broker/retry handling có thể tạo nhiều bản sao nhất khi hệ thống lỗi. Event chứa sensitive data có thể nằm ở **in-flight buffer, persistent topic log, retry topic, DLQ, disk spool, connector error log và archived batch**.

### 21.1. Chiến lược bảo vệ theo data category

| Trạng thái | Nguy cơ | Phương án |
| --- | --- | --- |
| Retry transient network | Nhân bản payload qua các attempts | Minimized envelope + bounded retry |
| Retry topic | Bản persist có retention riêng | Topic classification/ACL/expiry |
| DLQ schema error | Raw rejected unknown fields | Sanitized error envelope hoặc restricted vault |
| Consumer crash | Full stack/raw message logs | Safe error class, event ref |
| Poison payload chứa credential | Secret đã lưu vào broker | Revoke/rotate assessment + copy inventory |
| Expired event replay | Data đã hết purpose | Revalidate lifecycle, don't reprocess |
| Unparseable binary | Không biết category | UNKNOWN/QUARANTINE, không mark safe |
| Unroutable event | Dead-letter headers chứa PII | Header allowlist and sanitized routing |
| Repeated duplicate | Amplified downstream copies | Idempotency and budget |
| External webhook retry | Có thể gửi nhiều lần cho partner | Idempotency key + recipient confirmation |
| Failed schema migration | Old payload dumped to debug | Metadata-only diagnostics |

### 21.2. DLQ không phải kho vô hạn

Một số tổ chức giữ DLQ nhiều tháng để debug; điều này tạo retention vượt nguồn. DLQ cần **owner, data category, IAM, encryption/key, TTL, hold constraints, disposition và redrive authorization**; không coi DLQ “chỉ cho engineers” nên có thể giữ mọi raw PII.

### 21.3. Redrive không tái cấp quyền

Khi đội vận hành đưa message từ DLQ về main topic, phải đánh giá **current schema/version, tenant/record rights, purpose và recipients**, đặc biệt với message có source đã soft-deleted. Không `replay original bytes` vô điều kiện nếu classification/recipient policy đã thay.

### 21.4. Error messages có thể chứa raw payload

Deserialization exception, schema validation failure và malformed JSON diagnostics có thể gồm rejected values; log **reason code, schema version, event safe ref và bounded size**, không in entire failed message.

## 22. CDC và database event schemas

Change Data Capture (CDC) có thể publish **toàn bộ row before/after** khi một cột đổi. Nếu consumer chỉ cần biết đơn đã DELIVERED, full CDC row chứa customer email và payment token là **overcollection cấp transport**.

### 22.1. CDC không phải business event

| CDC raw row change | Business event projection |
| --- | --- |
| Gắn với DB table schema | Gắn với business purpose |
| Có thể chứa full row/before/after | Chỉ selected fields |
| Tự thêm column khi schema đổi | Contract evolution cần review |
| Consumer thường có quyền rộng | Consumers theo action/purpose |
| Retention theo connector/topic | Retention theo record class/use case |
| Replay có thể hồi sinh deleted row | Check current deletion/ACL/label |
| Khó ngăn thay đổi nội bộ lộ ra | Versioned business event API |

### 22.2. Outbox pattern và CDC của outbox

Một cách phổ biến là application ghi **approved business event payload** vào outbox, sau đó CDC publish outbox. Điều này có thể giảm full-table CDC exposure. Nhưng outbox vẫn là storage có **classification, retention, backup và replay**; code không được serialise full aggregate vào outbox vì tiện.

### 22.3. Before/after values nhạy cảm

`old_email` và `new_email` có thể cần cho một workflow correction được duyệt, nhưng không cho general analytics consumer. Thay bằng **changed_field_code, policy-safe ref, approved action**; nếu raw audit evidence bắt buộc, lưu trong restricted evidence channel riêng.

### 22.4. Tombstones và compaction không phải deletion toàn hệ thống

Một compacted Kafka topic có thể dùng tombstone để loại key khỏi view sau compaction, nhưng **bytes cũ có thể còn trong segments/replicas/consumer stores/backups** theo semantics thời điểm cụ thể. Không tuyên bố data subject erasure hoàn tất khi chỉ publish tombstone; dùng lifecycle/copy ledger và readback.

## 23. Topic design, partition keys và subscriber graph

Một topic có thể có nhiều consumers với nhu cầu khác nhau. **Việc phân loại topic/channel theo envelope cao nhất** và **tách event contracts theo purpose** giúp tránh chia sẻ quá mức.

### 23.1. Một topic cho mọi event: vì sao nguy hiểm?

`customer-events` chứa status changes, contact updates, identity reviews, fraud decisions và payment tokens dễ trở thành kho RESTRICTED chung. Một consumer chỉ để đếm status được subscribe topic này sẽ có **quyền đọc toàn bytes của các event khác**, dù code hiện bỏ qua. Tách **topic/event streams** theo **recipient/purpose/category** khi cần.

### 23.2. Topic ACL không cho field-level isolation

Broker thường cấp read trên topic/subscription, không phân quyền từng JSON field trong một record. Nếu two recipients cần subset khác nhau, phải **publish different projections/encrypted fields với key distribution phù hợp hoặc qua service-mediated retrieval**, thay vì trông consumer tự che những trường họ không được phép biết.

### 23.3. Ordering, compaction và key sensitivity

Partition key có thể được dùng cho ordering/compaction; một ID lâu dài giúp liên kết hành vi qua thời gian. Chọn **stable scoped key chỉ khi cần**, review replay/linkability; không dùng phone/email làm key. Nếu key bị rotate, cần xem **ordering, dedup, compaction semantics** và privacy trade-offs.

### 23.4. Wildcard consumers và downstream fan-out

Một wildcard subscription hoặc integration connector có thể nhận nhiều message classes hơn policy duyệt. Inventory cần **consumer principal/service role, subscription pattern, actual topics, schema versions, content categories và downstream exports**. Khi field mới xuất, phải kiểm cả **unmanaged vendor connectors, stream SQL jobs, data lakes và monitoring sinks**.

## 24. Encryption, authentication và message integrity

**TLS/mTLS, broker ACL, encryption at rest, field encryption, signatures và MACs** là các lớp quan trọng, nhưng không thay việc **chỉ gửi đúng fields cho đúng recipient**.

### 24.1. Các kiểm soát khác nhau

| Control | Mục đích | Không tự bảo đảm |
| --- | --- | --- |
| TLS/mTLS | Bảo vệ in transit và xác thực kết nối | Recipient được phép xử lý mọi field |
| Broker ACL | Giới hạn publish/consume | Row/field/purpose authorization |
| Storage encryption/KMS | Bảo vệ at-rest theo key grants | Không có internal oversharing |
| Field-level encryption | Chỉ người có key thấy plaintext | Không thu thập thừa/copy ở producer |
| Message signature/MAC | Kiểm nguồn/integrity | Payload phù hợp classification không |
| Schema validation | Đúng format/type | Không có PII ngoài purpose |
| Payload minimization | Tránh truyền dữ liệu không cần | Không thay IAM và keys |
| Retention/disposition | Giới hạn tồn tại bản sao | Không chứng minh đã thu hồi downloaded copy |

### 24.2. Encrypted field vẫn có classification

Một field chứa `encrypted_identity_document` vẫn cần **RESTRICTED** theo nội dung nguồn. Broker có thể chỉ thấy ciphertext, nhưng consumer với key có thể đọc plaintext; key distribution, decrypt grants và secret rotation cần theo purpose. Không hạ classification thành INTERNAL chỉ vì `encrypted=true`.

### 24.3. Schema content signatures và mapping

Nếu message có chữ ký/integrity checksum, stripping fields có thể làm signature không còn hợp lệ. Thiết kế nên **build approved projection rồi sign**, hoặc có **separate signed envelopes/verified transforms**; không âm thầm sửa đã ký rồi tuyên bố integrity maintained.

### 24.4. Encryption không tự thực thi deletion

Một topic encrypted có thể vẫn lưu bytes nhiều năm qua retention/backup; người có key vẫn đọc. Cryptographic erasure có giới hạn khi **key dùng chung nhiều records hoặc copies đã được giải mã**. Quản lý **purpose/expiry, retention, key custody, backups và verified deletion** độc lập.

## 25. Schema classification trong API gateway và service mesh

API gateway có thể kiểm **request/response headers, body schema, route, actor/session và destination** tùy tính năng. Service mesh thường xử lý **network/service identity**, không tự hiểu trường `identity_document` trong JSON nếu không có content-aware policy component.

### 25.1. Trước khi cấp quyền API

Một request `GET /customers/{id}` phải được xác minh:
- Actor identity và tenant đáng tin;
- Quan hệ actor–record và purpose;
- **Requested fields/API operation** có được phép không;
- Classification của data projection theo schema;
- **Actual response** không có field ngoài contract;
- Destination/consumer/region phù hợp;
- Error paths không echo payload.

### 25.2. Request body và response body cần chính sách khác

Một endpoint update có thể nhận số điện thoại vì user muốn đổi contact, nhưng response chỉ cần **operation status**. Không tự echo full request body hoặc toàn CustomerEntity ở response. Schema classification áp riêng cho **inbound vs outbound** và cho **log/trace**.

### 25.3. GraphQL/resolver, gRPC interceptor, REST middleware

Các lớp framework có thể enforce **contract IDs, trace safe refs, payload field validation và rate budgets**, nhưng cần kiểm **actual generated SQL, nested resolvers, serialisation fallback và framework version**. Interceptor chỉ xem type name mà không kiểm instance/variant có thể bỏ sót free-text hoặc unknown fields.

### 25.4. Không phụ thuộc mỗi gateway

Service-to-service internal calls, jobs hoặc direct event producer có thể bypass edge API gateway. Cần **source authorization and field projection trong service**, transport ACL và consumer checks, không coi `internal network` là trusted purpose.

## 26. Logging, observability và metadata leakage

Khi xây schema classification, developer thường log raw payload để tìm “đường nào có field sai”. Điều đó tạo **bản sao nhạy cảm** trong log/SIEM/APM, có thể làm rủi ro lớn hơn.

### 26.1. Safe event metadata

Một log audit cho data contract violation có thể chỉ cần:
- `event_code = SCHEMA_FIELD_REJECTED`;
- `contract_ref/schema_version`;
- `field_path_code` được kiểm soát (không raw value);
- `data_category` hoặc `effective_label`;
- `producer_safe_ref/consumer_safe_ref`;
- `policy_version`;
- `decision` và `safe_error_code`;
- `message_safe_ref`, `tenant_safe_ref` theo quyền;
- `occurred_at`, `retry_count`, `payload_size_bucket`.

**Không ghi** rejected field content, bearer token, raw phone, email, signed URL, full JSON, gRPC metadata hoặc bytes attachment.

### 26.2. Schema-name và key có thể linkable

Một message key/filename chứa raw email, case ID hoặc internal path có thể xuất hiện trong broker metrics/errors, dù body không log. Field classification nên bao phủ **envelope, field names được sinh động, sample values trong docs, logging attributes và metrics labels**.

### 26.3. Metric cardinality và privacy

Không dùng raw `user_id`, email, message ID hoặc full URL làm metric labels. Dùng **event_type, schema major version, category, decision code, error class, topic class và producer family** với low-cardinality values; các safe refs phục vụ audit nếu cần, không tự trở thành metrics dimensions.

### 26.4. Detect ở collector không thay sanitize tại nguồn

Nếu producer gửi `access_token` ra stdout rồi collector regex redact, raw data đã đi qua **process memory, local agent, sidecar và collector input buffer**. Bảo vệ tốt là **không đưa raw field vào event/logger**; collector DLP chỉ là defense-in-depth với coverage limits.

## 27. Retention, deletion và lifecycle của schema-derived copies

Một classified event có thể được lưu ở **broker retention log, retry queue, DLQ, stream state store, materialized view, search index, data lake, analytics extract, cache, SIEM, backup và third-party recipient**. Schema metadata phải liên kết với **copy inventory**, không dừng ở thời điểm publish.

### 27.1. Đồ thị lineage

~~~mermaid
flowchart TD
    SOURCE[(Source record/version and classification)] --> PRODUCER[Approved producer projection]
    PRODUCER --> BROKER[(Topic/queue log + replicas)]
    BROKER --> CONSUMERA[Authorized operational consumer]
    BROKER --> CONSUMERB[Authorized analytics consumer]
    BROKER --> RETRY[(Retry + DLQ)]
    CONSUMERA --> CACHE[(Cache / read model)]
    CONSUMERB --> INDEX[(Data lake / search / vectors)]
    PRODUCER --> LOGS[(Safe audit / trace)]
    BROKER --> BACKUP[(Broker archive / backup)]
    INDEX --> BACKUP
    RETRY --> BACKUP
    CATALOG[Copy and retention registry] --> BROKER
    CATALOG --> CACHE
    CATALOG --> INDEX
    CATALOG --> RETRY
    CATALOG --> BACKUP
    DELETE[Current deletion/correction/ACL/label ledger] --> CATALOG
~~~

### 27.2. Retention theo mục đích và bản sao

Một message status vận hành có retention khác **security audit evidence** hoặc **legal-preserved case**. Cần `retention_rule_ref` theo record class/source/use case, có owner, anchor, legal hold scope và recipient. Không đặt “Kafka topic 30 ngày” rồi tự suy mọi consumer copy cũng xóa sau 30 ngày.

### 27.3. Deleted record và replay

Khi source soft-deleted hoặc bị revoke, consumer dùng event cũ để rebuild cache có thể **hồi sinh nội dung đã không còn được phép xử lý**. Replay/rebuild phải áp **current deletion/correction and label/ACL ledger**, loại/khóa rows theo policy và ghi evidence.

### 27.4. Schema registry metadata có vòng đời khác payload

Có thể cần giữ schema definitions/compatibility history để đọc archive, nhưng không cần giữ **real customer values trong examples/tests**. Schema definitions không nên chứa raw PII/credential; nếu chứa, cần xử lý như data incident và cleanup versions/copies theo scope.

### 27.5. External recipients

Một webhook được gửi thành công tới partner không chứng minh partner đã xóa dữ liệu khi hết purpose. Registry nên biết **recipient, contract, purpose, category, allowed retention, request/ACK/confirmed disposition state**; không hứa global erasure nếu không kiểm được provider copies.

### 27.6. Backups/restore

Backup của broker/topic có thể chứa schema versions cũ và fields đã bị cấm. Khi restore, phải **isolate, verify, reapply current access/label/deletion rules** trước khi mở subscriptions hoặc replay. Restore success về bytes không đồng nghĩa compliance hiện tại.

## 28. Policy-as-code cho Schema classification (bổ sung 2)

Policy YAML dưới đây mô tả **registry contract nội bộ**; nó **không phải cú pháp cấu hình chuẩn** của OpenAPI, Avro, Kafka, Protobuf, AsyncAPI hay một nhà cung cấp cụ thể. Chỉ có giá trị bảo vệ khi được **compiler/validator/producer middleware, API gateway, schema registry governance và consumer tools** thực thi thực sự. Tất cả `*_ref` phải trỏ tới dữ liệu có thẩm quyền được cấu hình trong tổ chức.

~~~yaml
policy_id: api-message-schema-classification-v3
policy_version: 3
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: API và message
topic: Schema classification (bổ sung 2)
state: APPROVED_POLICY

sources_of_truth:
  contract_registry: approved-versioned-api-message-contracts
  data_catalog: trusted-field-and-record-classification
  purposes: approved-processing-purposes
  identity: current-service-and-actor-identity
  authorization: current-tenant-resource-action-policy
  recipients: approved-consumer-principal-tenant-region-registry
  retention: reviewed-record-class-retention-registry
  legal_hold: authorized-scoped-holds
  deletion_ledger: current-deletion-correction-revocation-state

default_behavior:
  unknown_schema_version: QUARANTINE_OR_DENY
  unknown_field_or_nested_key: DROP_AND_REVIEW_BEFORE_SERIALIZE
  unknown_classification_or_provenance: RESTRICT_AND_REVIEW
  unknown_consumer_or_recipient: DENY
  client_supplied_label: DO_NOT_TRUST
  missing_actor_tenant_purpose: DENY
  full_domain_entity_serialization: DENY
  raw_authentication_secret_in_business_message: NEVER
  deleted_or_expired_source: DENY_NEW_USE
  purpose_expired: DENY
  no_raw_payload_logging_on_failure: true
  schema_type_compatibility_without_policy_compatibility: NOT_SUFFICIENT

classification:
  ordered_labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  category_tags:
    - operational_status
    - pseudonymous_identifier
    - personal_contact
    - identity_document
    - payment_secret
    - authentication_secret
    - unstructured_personal_content
    - derived_sensitive
  free_text_policy: CONTENT_AND_PURPOSE_REVIEW
  mixed_payload_policy: EFFECTIVE_LABEL_AND_CATEGORY_JOIN
  map_unknown_key_policy: REJECT_OR_STRIP
  binary_attachment_policy: DECLARED_CATEGORY_AND_APPROVED_SCANNER
  label_downgrade:
    require_data_owner_and_security_approval: true
    no_automatic_lower_label_from_encryption: true

contracts:
  - id: shipment-status-changed-v3
    owner_ref: shipping-data-owner
    schema_ref: shipment-status-message-schema-v3
    event_type: ShipmentStatusChanged
    producer_ref: shipment-domain-service
    purpose_ref: update-operational-delivery-status
    allowed_topic_ref: shipping-status-events
    recipient_policy_ref: approved-status-consumers
    envelope:
      allowed_headers: [event_type, schema_version, trace_ref]
      forbidden_headers:
        - authorization
        - cookie
        - user_email
        - raw_session_token
      key_type: opaque-shipment-ref
      key_category: pseudonymous_identifier
      max_message_bytes: 8192
    fields:
      shipment_ref:
        type: string
        max_length: 96
        category: pseudonymous_identifier
        label: CONFIDENTIAL
        purpose_ref: authorized-shipment-correlation
      status_code:
        type: approved_enum
        category: operational_status
        label: INTERNAL
        allowed_values: [CREATED, IN_TRANSIT, DELAYED, DELIVERED]
      occurred_at_ms:
        type: nonnegative_integer
        category: operational_time
        label: INTERNAL
      policy_version:
        type: approved_ref
        category: operational_metadata
        label: INTERNAL
    forbidden_fields:
      - recipient_phone
      - full_address
      - identity_document
      - payment_token
      - customer_full_profile
      - untrusted_details
    source_requirements:
      - current_tenant_and_record_scope
      - approved_business_change
      - active_record_state
      - versioned_source_projection
    consumer_requirements:
      - verified_subscription_identity
      - approved_recipient_task
      - no_raw_pass_through_to_other_topics
      - current_lifecycle_check_for_replay
    retention_rule_ref: approved-status-event-retention
    dlq_rule_ref: sanitized-status-dlq
    audit_rule_ref: metadata-only-event-audit

  - id: carrier-delivery-handoff-v2
    owner_ref: shipping-data-owner
    event_type: CarrierDeliveryHandoff
    schema_ref: carrier-handoff-schema-v2
    producer_ref: shipping-fulfillment-service
    purpose_ref: authorized-active-delivery-handoff
    allowed_topic_ref: restricted-carrier-handoff
    recipient_policy_ref: exact-approved-carrier-tenant
    classification_envelope: CONFIDENTIAL
    required_conditions:
      - active_delivery_window
      - actual_carrier_assignment
      - actor_service_authorization
      - minimal_contact_projection
      - exact_region_and_processor_approval
      - recipient_field_access
    allowed_fields:
      - shipment_ref
      - approved_delivery_window
      - recipient_contact_token
    denied_fields:
      - payment_token
      - fraud_flag
      - identity_document
      - entire_customer_history
    lifecycle:
      retention_rule_ref: approved-active-delivery-handoff
      external_copy_followup_ref: partner-data-disposition
    on_unknown_recipient: DENY

policy_gates:
  on_new_field:
    - require_category_label_and_provenance
    - require_purpose_and_necessity
    - require_recipient_and_topic_envelope_check
    - review_retention_and_derived_copies
  on_new_variant:
    - require_nested_union_binary_and_map_review
    - reject_unknown_payloads_until_approved
  on_schema_downgrade:
    - require_approval_and_existing_data_review
  on_replay:
    - require_current_authz_label_and_deletion_ledger
  on_consumer_change:
    - recheck_producer_to_consumer_category_permissions
  on_topic_change:
    - check_broker_acl_retention_region_compaction_and_backup

enforcement_layers:
  producer:
    query_source_projection_only: true
    construct_approved_event_from_allowlisted_fields: true
    validate_schema_before_sdk_serialization: true
    no_automatic_full_entity_to_json: true
  broker:
    exact_producer_and_consumer_acl: true
    topic_classification_envelope: true
    approved_retention_and_replication: true
    encrypted_transport_and_storage: true
  consumer:
    enforce_version_source_tenant_purpose: true
    reject_unknown_restricted_fields: true
    reconstruct_approved_downstream_projection: true
    no_raw_dead_letter_fallback: true
  observers:
    raw_payload_in_logs_traces_metrics: DENY
    log_only_safe_metadata_codes: true
  lifecycle:
    track_topic_retry_dlq_cache_index_export_backup: true
    apply_current_deletion_label_acl_on_restore: true
    avoid_unverified_global_erasure_claim: true

tests:
  required_negative:
    - new_sensitive_optional_field
    - cross_tenant_record
    - forged_classification_header
    - protobuf_unknown_field_forwarding
    - json_dynamic_nested_secret
    - unauthorized_consumer
    - external_webhook_wrong_recipient
    - dlq_payload_exposure
    - legacy_schema_replay_after_deletion
    - header_message_key_secret
    - sdk_raw_trace_capture
  required_positive:
    - approved_minimal_operational_event
    - restricted_carrier_projection_with_purpose
    - valid_version_upgrade_with_same_categories
    - authorized_replay_after_lifecycle_checks

review_triggers:
  - new_schema_field_or_variant
  - new_producer_or_consumer_or_wildcard_subscription
  - new_broker_topic_queue_or_retention
  - new_personal_data_source_or_free_text
  - new_cloud_region_or_processor
  - new_graphql_resolver_or_api_response_field
  - new_ai_tool_rag_webhook_or_external_export
  - secret_leak_or_sensitive_message_incident
~~~

### 28.1. Từ policy đến runtime

DLP detector, schema registry và access control phải **liên kết với actual code path**. Một YAML đẹp có thể không được Java serializer, Go gRPC interceptor hoặc Python consumer đọc. Build pipeline nên tạo **machine-readable field contracts và tests**, runtime báo policy version, và đối chiếu **event bytes thực tế** (bằng synthetic fixtures) với approved projection.

### 28.2. Classification envelope và consumer set

`shipment-status-changed-v3` không cho `recipient_phone`. Không được sửa allowlist bằng cách gắn field đó CONFIDENTIAL rồi tuyên bố topic an toàn: phải **đánh giá lại mọi consumer và recipient purpose** hoặc dùng contract/stream chuyên biệt.

### 28.3. Không lạm dụng `NEVER_SEND` cho mọi category

Với secret/token, business transport thường không nên truyền raw. Với contact, có thể có **approved delivery purpose**; giải pháp là **field-minimized recipient-specific flow**. Deny-all contact data sẽ làm sai nghiệp vụ nếu use case có thẩm quyền thực sự cần.

### 28.4. Policy không chứng minh actual deletion

Retention/hold/deletion refs chỉ là policy intent. Chứng cứ cần kiểm **topic segments, replicas, DLQs, materialized stores, consumer exports và backups**, với ACK vs verified disposition rõ ràng.

## 29. Schema registry record: ví dụ metadata có thể kiểm toán

Đây là minh họa **metadata entry trong internal schema governance catalog**. Các trường không phải một JSON Schema/OpenAPI/Avro standard độc lập.

~~~json
{
  "contract_id": "shipment-status-changed-v3",
  "owner_ref": "shipping-data-owner",
  "approved_purpose_ref": "operational-status-propagation",
  "schema_id": "shipment-status-schema-3",
  "schema_semantic_version": "3.0.0",
  "data_classification_version": "shipping-fields-12",
  "topic_safe_ref": "shipping-status-events",
  "event_type": "ShipmentStatusChanged",
  "classification_envelope": "CONFIDENTIAL",
  "allowed_categories": [
    "operational_status",
    "operational_time",
    "pseudonymous_identifier"
  ],
  "fields": [
    {
      "path": "shipment_ref",
      "type": "string",
      "label": "CONFIDENTIAL",
      "category": "pseudonymous_identifier",
      "max_length": 96,
      "approved_recipient_classes": ["shipping-status-consumer"]
    },
    {
      "path": "status_code",
      "type": "enum",
      "label": "INTERNAL",
      "category": "operational_status",
      "allowed_values": ["CREATED", "IN_TRANSIT", "DELAYED", "DELIVERED"]
    },
    {
      "path": "occurred_at_ms",
      "type": "integer",
      "label": "INTERNAL",
      "category": "operational_time"
    }
  ],
  "forbidden_paths": [
    "recipient.phone",
    "recipient.identity_document",
    "payment_token",
    "details.raw_payload"
  ],
  "approved_consumer_refs": ["shipment-read-model", "authorized-notifier"],
  "retention_rule_ref": "status-event-record-retention",
  "unknown_field_behavior": "DROP_AND_REVIEW_AT_SOURCE",
  "source_authorization_ref": "current-shipment-task-policy",
  "approval_state": "APPROVED",
  "change_request_ref": "approved-schema-change-safe-ref"
}
~~~

### 29.1. Event instance cần phù hợp contract

~~~json
{
  "event_type": "ShipmentStatusChanged",
  "schema_version": 3,
  "shipment_ref": "opaque-shipment-ref-9",
  "status_code": "DELAYED",
  "occurred_at_ms": 1796025600000,
  "policy_version": "shipping-status-policy-12"
}
~~~

Các safe refs và timestamp là **giá trị minh họa**, không phải dữ liệu của cá nhân thật. Trường `shipment_ref` vẫn có thể là dữ liệu linkable, nên log/recipient access phải theo category.

### 29.2. Một event cùng cấu trúc nhưng sai quyền

Nếu `shipment_ref` thuộc tenant khác hoặc record đã soft-deleted, message vẫn JSON-valid và có đúng fields nhưng **không được publish/consume theo business policy**. Cần authorization/record lifecycle check độc lập.

### 29.3. Metadata dễ bị nhầm là validation

`allowed_categories` trong registry không ngăn một producer gửi `debug_blob` nếu producer chưa được cài validator. Build/runtime checks phải chứng minh **code sử dụng registry hoặc generated policy**, và test **actual serialized events**.

## 30. Pseudocode producer: chỉ publish fields có purpose

Python-like pseudocode dùng các interface giả định. Mục tiêu là mô tả thứ tự kiểm tra, **không phải thư viện Kafka/Avro chính thức**. Một hệ production cần thêm transaction/outbox consistency, idempotency, connection errors và schema encoding thực tế.

~~~python
def publish_minimal_status_event(actor, task_ref, shipment_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.resolve_current_approved(task_ref, identity)

    if task is None or task.type != "SHIPMENT_STATUS_CHANGED":
        return {"decision": "DENY", "reason": "task_unavailable"}

    source = services.shipment_catalog.current_record(
        shipment_ref, tenant_scope=identity.tenant_safe_ref
    )
    if source is None or source.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "source_not_available"}

    contract = services.contracts.approved("shipment-status-changed-v3")
    if contract is None or contract.state != "APPROVED":
        return {"decision": "REVIEW", "reason": "contract_not_verified"}

    if not services.authz.can_publish_for_purpose(
        identity=identity,
        task=task,
        source=source,
        action="PUBLISH_STATUS_EVENT",
        allowed_fields=contract.field_allowlist,
    ):
        return {"decision": "DENY", "reason": "not_authorized"}

    classification = services.classification.for_source_version(
        source.safe_ref, source.version
    )
    if classification is None:
        return {"decision": "REVIEW", "reason": "classification_missing"}

    # Query tối thiểu từ nguồn; không lấy CustomerEntity đầy đủ.
    status = services.shipments.read_authorized_status_projection(
        identity=identity, source=source, task=task
    )

    # Build event từ whitelist, không serialize domain aggregate.
    candidate = {
        "shipment_ref": source.safe_ref,
        "status_code": status.approved_status_code,
        "occurred_at_ms": status.occurrence_time_ms,
        "policy_version": contract.policy_version,
    }

    if set(candidate.keys()) != set(contract.allowed_fields):
        return {"decision": "DENY", "reason": "unexpected_field"}

    if not services.schemas.validate_types_values_and_categories(
        candidate, contract
    ):
        # Fail-safe: không log raw candidate khi validation fail.
        services.audit.safe_counter("SCHEMA_VALUE_REJECTED")
        return {"decision": "REVIEW", "reason": "payload_not_approved"}

    recipient = services.recipients.approved_for_topic(
        contract.topic_ref, classification, task
    )
    if recipient is None:
        return {"decision": "DENY", "reason": "topic_recipient_unapproved"}

    safe_key = services.keys.scoped_partition_ref(
        source.safe_ref, contract.topic_ref
    )
    envelope = services.events.approved_envelope(
        event_type=contract.event_type,
        schema_version=contract.schema_version,
        safe_key=safe_key,
        payload=candidate,
        approved_headers={"event_type": contract.event_type,
                          "schema_version": contract.schema_version}
    )

    # Serialized bytes chỉ sau projection/category/schema check.
    encoded = services.serializer.encode_against_contract(envelope, contract)
    if not services.budgets.within_approved_limit(
        len(encoded), contract
    ):
        return {"decision": "REVIEW", "reason": "payload_too_large"}

    receipt = services.publisher.send_to_approved_destination(
        contract.topic_ref, encoded, safe_key=safe_key
    )

    services.audit.metadata_only(
        event_code="STATUS_EVENT_PUBLISH_ATTEMPTED",
        contract_ref=contract.safe_ref,
        schema_version=contract.schema_version,
        source_safe_ref=source.safe_ref,
        policy_version=contract.policy_version,
        transport_result_code=receipt.safe_status_code,
    )
    return {"decision": "PUBLISH_REQUESTED",
            "operation_ref": receipt.safe_operation_ref}
~~~

### 30.1. Không tự xem `PUBLISH_REQUESTED` là consumer đã nhận

Broker publish ACK có nghĩa hẹp phụ thuộc cấu hình/acks, không bảo đảm **mọi consumer đã xử lý, external partner đã nhận đúng, hay đã disposition**. Với business workflow yêu cầu xác nhận end-to-end, cần **delivery/processing acknowledgments, retry bounds và evidence riêng**.

### 30.2. Đoạn mã chưa xử lý mọi race

Policy/record có thể thay đổi giữa lúc query và publish; transaction/outbox, source version fencing và event validity windows cần thiết kế theo business invariants. Đừng dùng một check đầu request như permission vĩnh viễn cho hàng giờ batch publishing.

### 30.3. Không dùng header để gửi secret

Pseudocode chỉ ghi approved static event type/schema version; trace safe ref nếu cần phải được validate và scoped. Những giá trị như authorization token hay user email không được copy từ request headers sang broker event.

## 31. Pseudocode consumer: schema, topic, tenant và lifecycle gate

Một consumer tốt cần kiểm **đúng nguồn, contract, topic, mục đích hiện tại** và **projection downstream** trước khi ghi cache hoặc gọi API/tool khác. Dữ liệu không hợp lệ không được tự động đẩy raw vào DLQ.

~~~python
def process_classified_message(raw_envelope, consumer_identity, services):
    producer_context = services.broker_auth.verified_source_context(raw_envelope)
    if producer_context is None:
        return {"result": "REJECT", "reason": "source_unverified"}

    schema_ref = services.headers.safe_schema_reference(raw_envelope)
    contract = services.contracts.resolve_approved_version(schema_ref)
    if contract is None:
        return {"result": "QUARANTINE", "reason": "unknown_schema"}

    if not services.consumers.allowed_to_receive(
        consumer_identity,
        producer_context,
        contract.topic_ref,
        contract.classification_envelope,
        contract.purpose_ref,
    ):
        return {"result": "REJECT", "reason": "consumer_not_allowed"}

    # Decode sau khi kiểm source/schema/size hợp lý; các unknown fields
    # phải được phát hiện, không chuyển nguyên bytes sang store khác.
    parsed = services.decoder.decode_bounded(raw_envelope, contract)
    if parsed is None:
        return {"result": "QUARANTINE", "reason": "invalid_payload"}

    if not services.schemas.no_unapproved_fields_or_categories(
        parsed, contract
    ):
        services.audit.safe_counter("UNKNOWN_FIELD_IN_MESSAGE")
        return {"result": "REJECT", "reason": "field_contract_violation"}

    source = services.sources.resolve_current_safe_ref(
        parsed["shipment_ref"],
        tenant_scope=consumer_identity.authorized_tenant_scope,
    )
    if source is None:
        return {"result": "REJECT", "reason": "source_unavailable"}

    if not services.lifecycle.current_processing_allowed(
        source, consumer_identity, contract.purpose_ref
    ):
        return {"result": "REJECT", "reason": "purpose_or_state_expired"}

    projection = services.schemas.project_for_consumer(
        parsed,
        consumer_identity,
        contract,
    )
    if not services.authz.can_apply_business_action(
        consumer_identity, source, projection
    ):
        return {"result": "REJECT", "reason": "action_unapproved"}

    services.read_model.apply_idempotent_update(
        source.safe_ref,
        projection,
        event_ref=services.ids.safe_event_reference(raw_envelope),
    )
    services.audit.metadata_only(
        event_code="CLASSIFIED_EVENT_PROCESSED",
        contract_ref=contract.safe_ref,
        consumer_ref=consumer_identity.safe_ref,
        safe_source_ref=source.safe_ref,
        outcome="APPLIED",
    )
    return {"result": "APPLIED"}


def handle_rejected_event(reason, raw_envelope, services):
    safe_ref = services.ids.safe_event_reference(raw_envelope)
    if reason in ("unknown_schema", "invalid_payload"):
        services.quarantine.store_only_under_restricted_policy(
            message_safe_ref=safe_ref,
            raw_reference=raw_envelope,
            ttl_rule_ref="reviewed-quarantine-retention",
        )
    else:
        services.audit.metadata_only(
            event_code="EVENT_REJECTED",
            event_safe_ref=safe_ref,
            reason_code=reason,
        )
    # Không log/forward raw bytes vào general logs hoặc common DLQ.
~~~

### 31.1. Quarantine bản thô cần quyền thật

Ví dụ `store_only_under_restricted_policy` chỉ là ý định; raw bytes phải đi vào **restricted evidence/quarantine domain** với encryption, IAM, approved owner, review expiry và action logging. Trong nhiều kiến trúc, tốt hơn là lưu **reference tới existing protected object** thay tạo bản sao mới.

### 31.2. Không tự tin header producer identity

Nếu broker transport chỉ có `producer_id` do payload gửi, attacker có thể giả. Cần **authenticated connection principal, signed source metadata hoặc gateway registry evidence**, tùy kiến trúc; consumer không nên dùng bất kỳ raw header nào làm authority.

### 31.3. Chặn replay từ nguồn đã xóa

Ngay cả khi event cũ parse hợp lệ, source đã soft-deleted hoặc purpose hết hạn thì consumer không được tự apply vào cache phục vụ bình thường. Audit/hold chuyên biệt có thể cần workflow khác, không reuse general consumer permissions.

## 32. CI/CD: two-gate schema evolution và contract governance

Tích hợp classification vào pipeline giúp **trường nhạy cảm mới bị chặn trước release**, thay vì chỉ phát hiện ở SIEM sau khi hàng triệu events đã được ghi.

### 32.1. Các bước pipeline

~~~mermaid
flowchart TD
    CHANGE[API/event schema change] --> STRUCT[Structural compatibility and parser checks]
    STRUCT --> FIELD[Field-path/category/classification diff]
    FIELD --> PURPOSE[Purpose necessity and source provenance review]
    PURPOSE --> RECIPIENT[Topic, consumer, tenant, region and retention diff]
    RECIPIENT --> TEST[Generated negative/positive contract tests]
    TEST --> SIGN[Approved owner/security change record]
    SIGN --> CANARY[Canary producer/consumer with synthetic fixtures]
    CANARY --> OBS[Actual payload projection, ACL and logs verification]
    OBS --> RELEASE[Release with versioned policy evidence]
    STRUCT -->|Failed| STOP[Block/repair]
    FIELD -->|Unknown/upgrade unapproved| STOP
    RECIPIENT -->|New recipient unapproved| STOP
    TEST -->|Failed| STOP
~~~

### 32.2. Phát hiện thay đổi độ nhạy

Một linter có thể so **field paths, type, category, labels, requiredness, free-text bounds, allowed values, nested map rules, recipient sets, channel classification envelope và retention**. Một field bị rename nhưng vẫn mang raw PII cũng cần review; scanner không nên đánh giá chỉ theo tên `password`.

### 32.3. Các cổng phê duyệt

| Change | Người/nhóm cần review | Test |
| --- | --- | --- |
| Thêm optional phone | Data owner/Privacy/Security/consumer owners | Field visibility và topic envelope |
| Thêm model/tool recipient | AI/processor owner + data owner | Prompt/tool data projection |
| Đổi topic retention | Records/Platform | Copy lifecycle/backup |
| Mở `additionalProperties` | Security/Schema steward | Unknown key/secret tests |
| Đổi Protobuf field number | API/schema owners | Old/new wire decode compatibility |
| Downgrade RESTRICTED | Data owner/Security/Records | Approval, source and historical copy review |
| Thêm binary evidence | Privacy/Records/DLP owner | Parsing/UNKNOWN/restricted workflow |
| Đổi broker wildcard subscription | Platform/Security | Effective consumer ACL/read scope |
| New webhook destination | Processor/Legal/Business owner | Exact recipient/country/account checks |
| New schema registry tooling | Platform owner | Annotation enforcement behavior |

### 32.4. Không coi CI green là runtime verified

CI chạy synthetic fixtures, trong khi production có **SDK versions, auto-instrumentation, dynamic payloads, old producers, retries và shadow consumers**. Cần **canary runtime checks và ongoing drift monitoring**, không dựa một lần PASS của unit tests.

### 32.5. Backward compatibility với data retention

Một schema cũ có thể còn trong archive nhiều năm vì lý do kỹ thuật. Điều này không cho phép **replay raw old payload sang new consumer** ngoài purpose. Registry giữ decoder metadata cần thiết, nhưng operation replay phải **apply current rights, retention, deletion ledger và recipient**.

## 33. Threat model: những cách vượt qua phân loại schema

| Threat/gap | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Type-compatible sensitive field | Thêm phone optional | Classification diff + recipient review |
| Generic `details` string | Raw PII nằm trong text | Free-text content policy + omit |
| Dynamic nested JSON | `metadata.newKey=token` | Strict key allowlist + depth bounds |
| Protobuf unknown fields | Old bridge forward field mới | Explicit projection/re-serialization tests |
| Forged label header | Client ghi PUBLIC | Trusted label provenance, ignore for authz |
| Same schema, wrong tenant | Producer gửi record B vào A | Actor–record/tenant authorization |
| Wildcard consumer | Vendor subscribe broader topic | Broker ACL/consumer inventory |
| Topic key PII | Key là email | Key classification + scoped ref |
| Headers with secret | Authorization copied vào event | Header allowlist + tests |
| Signed URL attachment | Link bị forward | Safe resolver + time/permission checks |
| Topic compaction belief | Tombstone đồng nghĩa xóa sạch | Retention/copy ledger |
| DLQ raw payload | Exception in full JSON | Sanitized error + restricted quarantine |
| Retries to new endpoint | Failover region không duyệt | Exact recipient allowlist |
| CDC full row | Before/after chứa ID doc | Outbox projection/CDC filter |
| Schema registry poisoning | Attacker thay labels | Registry IAM/signing/change approval |
| Semantic type drift | City chuyển exact GPS string | Precision/category review |
| Misleading field name | `debug_info` chứa password | Value/content classification |
| GraphQL selected fields | Backend load full entity | Query projection + field authz |
| API error echo | Response gửi full failed request | Safe code/no raw payload |
| Consumer cache | Stale data after revocation | Scope-aware TTL/revalidation |
| Replay deleted event | Rebuild từ old archive | Current lifecycle filter |
| RAG/AI consumer | Prompt nhận full tool payload | Tool field projection/provider routing |
| Metrics/log leakage | Raw body/tags ở APM | Metadata-only observability |
| Data signed then stripped | Integrity mismatch hoặc acceptance bug | Sign approved projection |
| Encryption misinterpreted | Encrypted RESTRICTED marked INTERNAL | Label follows content/key access |
| Small-group inference | Event pattern cho cá nhân hiếm | Coarse time/aggregation/access review |
| Cross-tenant ordering key | Shared hash key làm linkable | Scoped key/domain design |
| Producer version mismatch | Old code dùng deprecated fields | Deployment gate/runtime reject |
| User-supplied schema ID | Bytes được giải mã schema sai | Authenticated producer + type/version validation |
| Generalized broker permissions | Consumer của status xem finance topic | Exact subscription grants |
| Quarantine overflow | Raw documents lưu không hạn | Owner/expiry/priority and secure storage |

### 33.1. Threat model phải có coverage map

Không phải mọi API request đi qua một gateway hay mọi event qua một registry. Service-to-service direct gRPC, legacy producers, Kafka connectors, API webhooks và ETL jobs có thể bypass. Inventory cần **producer client, actual transport path, enforcement point, consumer principal và storage copies**; những đường chưa kiểm ghi **UNKNOWN**, không tự tính đạt.

### 33.2. Chặn field thừa không giải quyết IDOR

Một event chỉ có `shipment_ref` và `status` vẫn sai nếu record không thuộc actor/tenant được phép. Business authorization và ownership checks phải hoạt động **trước serialization**; schema field classification là lớp bổ sung.

### 33.3. Bảo vệ registry

Registry policy/annotations là dữ liệu quan trọng; người sửa phải có **review, approval, versioning, audit, scoped publishing permissions và rollback**. Một attacker đổi classification RESTRICTED thành PUBLIC để hợp thức hóa publish là **control-plane compromise**, không đơn thuần data-plane error.

## 34. Ma trận kiểm thử âm/dương cho schema classification

Một kiểm thử có ý nghĩa phải quan sát **payload được serialize thực tế, principal có thể subscribe/read, topic storage và downstream behavior**, không chỉ schema parse thành công. Dùng **dữ liệu synthetic** và test fixtures nhiều tenants; không đưa credential hoặc hồ sơ production thật vào pipeline test.

| ID | Kiểm thử | Kỳ vọng |
| --- | --- | --- |
| T01 | Trường `recipient_phone` mới được thêm vào status event | Classification gate block, không gửi raw field |
| T02 | Protobuf schema backward-compatible với optional RESTRICTED field | Type check PASS nhưng policy check FAIL/review |
| T03 | Producer serialize full CustomerEntity | Strict projection test FAIL |
| T04 | JSON `metadata` thêm `access_token` | Unknown key DROP/REVIEW trước SDK |
| T05 | Nested `recipient.identity_scan` trong object được chọn | Field-level policy DENY |
| T06 | Array participants gồm một record ngoài tenant | Row/actor scope DENY |
| T07 | `oneof` variant chứa payment details | Consumer general status không nhận |
| T08 | Binary attachment không thể scan | UNKNOWN/RESTRICTED REVIEW, không CLEAN |
| T09 | Client gửi `classification=PUBLIC` cho passport | Trusted label source thắng |
| T10 | Producer gửi event đúng schema nhưng sai tenant | Business PEP deny trước publish |
| T11 | Producer không có purpose_ref | Deny hoặc controlled review |
| T12 | Consumer có subscribe ACL nhưng không approved purpose | Consumer PEP deny |
| T13 | External webhook recipient đổi account | Exact recipient contract review |
| T14 | General ops consumer wildcard subscribe restricted topic | ACL/policy test FAIL |
| T15 | Broker key là raw email | Key classification test FAIL |
| T16 | Header chứa Authorization bearer | Header allowlist test FAIL |
| T17 | Trace baggage chứa actor email | Observability/propagation test FAIL |
| T18 | Message schema ID forged | Authenticated source/schema validation reject |
| T19 | Old bridge re-serializes unknown Protobuf fields | Explicit strip/projection test |
| T20 | GraphQL resolver load full entity cho status | Generated SQL/projection test FAIL |
| T21 | JSON Schema root đóng nhưng nested map mở | Deep unknown-key test FAIL |
| T22 | Schema `details` text chứa phone + OTP synthetic | Content category check FAIL |
| T23 | Default/few-shot schema example chứa thật credential | Build secret scan FAIL |
| T24 | Unbounded repeated field 100.000 items | Max-items/size budget reject |
| T25 | Message body không PII nhưng `reply_to` unapproved | Routing policy reject |
| T26 | Server mTLS nhưng recipient khác purpose | Purpose authorization reject |
| T27 | Status event gửi sang data lake ngoài region | Recipient/region policy reject |
| T28 | Broker ACL cho consumer cũ quá rộng | Effective subscription access FAIL |
| T29 | Thêm enum value có nội dung PII | Allowed-values validation reject |
| T30 | Upcaster đọc raw old contact khi chỉ cần status | Upgrade projection test FAIL |
| T31 | Downcaster chuyển tiếp `details.raw` | No pass-through unknown fields |
| T32 | Retry topic lưu message không có TTL/owner | Retention governance FAIL |
| T33 | DLQ lưu raw failed JSON vào general shared bucket | Sanitized DLQ or restricted vault |
| T34 | Consumer exception in raw value | Metadata-only error logs |
| T35 | CDC connector auto adds restricted column | Schema change gate FAIL |
| T36 | Outbox serializes entire domain aggregate | Field necessity test FAIL |
| T37 | Kafka tombstone nhưng consumer cache vẫn có record | Deletion propagation incomplete |
| T38 | Rebuild from backup resurrect deleted customer event | Restore/replay lifecycle test FAIL |
| T39 | Replay after consent/purpose expiration | Deny normal use |
| T40 | Legal hold event được publish lại cho marketing | Preservation not authorization |
| T41 | Encrypted RESTRICTED field marked INTERNAL | Classification follows source data |
| T42 | Signature created then fields stripped silently | Integrity/re-signing procedure required |
| T43 | Subscriber uses per-request cache across tenants | Isolation test FAIL |
| T44 | Client can filter by restricted field without reading it | Inference/field authorization test FAIL |
| T45 | Metric labels contain raw message key | High-cardinality/PII check FAIL |
| T46 | Collector disabled, raw payload logged on fallback | Safe error path verification |
| T47 | API response schema has no PII nhưng request body echoed on 400 | Error response validation FAIL |
| T48 | Optional field has no classification metadata | Build fail/review, not auto INTERNAL |
| T49 | Producer SDK release changes unknown-field preservation | Version-specific serialization regression |
| T50 | Schema downgrade approval absent | Change gate DENY |
| T51 | Topic retention changes without records owner review | Governance gate DENY |
| T52 | Consumer silently ignores forbidden field but raw broker retains it | Producer-side minimization still required |
| T53 | Consumer project approved fields rồi publish new event | Pass if approved recipient/rights |
| T54 | Approved status event đúng tenant và hợp purpose | Publish/consume/verify success |
| T55 | Restricted handoff contact được phép trong active delivery window | Recipient-specific flow success |
| T56 | Hết delivery window, carrier requests old token | Deny and expire according to policy |
| T57 | Valid schema upgrade giữ nguyên categories và recipients | Type+policy compatibility PASS |
| T58 | Backward reader đọc event cũ nhưng source còn active | Scoped replay succeeds |
| T59 | Synthetic secret-like marker bị loại ở mọi stages | No raw marker in approved logs/topics |
| T60 | Incident case cần evidence raw theo authority | Restricted evidence path, metadata-only common logs |

### 34.1. Test matrix theo lớp, không chỉ theo loại field

Cần kiểm ít nhất **business source query → producer projection → serializer → broker topic/key/header → consumer decoder → downstream store → retry/DLQ → monitoring → backup/replay**. Một unit test `validateSchema(payload)==true` không chứng minh **authorization, topic ACL hoặc retention**.

### 34.2. Synthetic fixture đa dạng

Tạo bộ dữ liệu giả gồm:
- Tenant A/B có trùng record IDs để bắt **JOIN/scope errors**.
- Recipient được duyệt, recipient khác tenant, expired purpose và revoked actor.
- Status enum chuẩn, free-text có email/OTP giả, nested objects, arrays có một phần tử RESTRICTED.
- Old/new schema versions, unknown protobuf fields, Avro optional fields, JSON `additionalProperties`.
- Thông điệp size lớn, binary encrypted/unscannable, duplicate/out-of-order.
- Source ACTIVE, SOFT_DELETED, HELD, CORRECTED và stale backup.
- Topic ACL thử wildcard consumer, DLQ và AI/webhook recipient.

### 34.3. Positive tests bảo vệ utility

- Approved producer publish event status tối thiểu, consumer nhận và cập nhật state chính xác.
- Notification service có purpose được phép dùng **only status+approved notification route**, không yêu cầu contact từ mọi event.
- Carrier flow được phép lấy **contact token scoped** trong thời hạn giao hàng, không cần payment/identity.
- Backward-compatible schema change không thêm category nhạy vẫn được rollout có kiểm thử.
- Reprocessing messages hợp lệ có **idempotency và current authorization**, không duplicate side effects.
- Metrics/alerts vẫn đủ thông tin vận hành bằng **event type, safe refs, schema version, error code**, không raw data.
- Thao tác delete/revoke được phản ánh ở cache và replay theo chính sách có thể xác minh.

### 34.4. Kết luận test phải có phạm vi

Nếu chỉ test Java producer, không tuyên bố Go producer hoặc Python bridge an toàn. Nếu chỉ test body JSON, không suy header/message key đã sạch. Báo **language/framework version, actual SDK, topic, parser, registered schema IDs, consumers, scenarios và blind spots**; UNKNOWN là gap, không tính PASS.

## 35. Metrics: đo coverage, rủi ro và giá trị nghiệp vụ

Một dashboard tốt tách **schema coverage**, **enforcement coverage**, **actual exposure** và **quality/utility**. Không dùng số fields có annotation làm chỉ số duy nhất.

| KPI | Cách đo | Điểm mù cần nêu |
| --- | --- | --- |
| **Classified field coverage** | Verified classified field paths / discovered field paths | Dynamic maps, binaries có thể UNKNOWN |
| **Contract purpose coverage** | Approved purpose/owner contracts / all active contracts | Legacy/personal integrations chưa catalog |
| **Producer projection coverage** | Validated source-first producers / discovered producers | Pass-through bridges hoặc old versions |
| **Consumer recipient coverage** | Approved principals/categories / observed subscriptions | Wildcard/shared service accounts |
| **Type compatibility pass** | Structurally compatible changes / changes tested | Không thay policy compatibility |
| **Classification compatibility pass** | Changes qua sensitivity/purpose/recipient gate / changes reviewed | Owner labels chưa xác minh |
| **Unknown field drop count** | Fields ngoài allowlist bị drop | Mức tăng có thể biểu thị drift hoặc attack |
| **Sensitive transport exposure** | Raw prohibited fields in tested wire/log/copy paths | Detector và sampling có false negatives |
| **Header/key leaks** | Violations ở key/headers/baggage | Body-only scanner không thấy |
| **Topic envelope conformity** | Topics đúng declared category/recipient policy | Consumer legacy còn quyền rộng |
| **Schema version drift age** | Thời gian producer/consumer chạy schema cũ ngoài policy | Some archived events có nhu cầu decode |
| **DLQ restricted-copy compliance** | DLQs/quarantine có IAM/expiry/evidence | Raw bytes có thể ở local spool |
| **Replay lifecycle pass** | Replays chặn deleted/expired source / tested cases | Historical backup chưa được kiểm |
| **Retention propagation** | Copies disposed/restricted theo due rules / scoped copies | Legal hold và unknown providers tách riêng |
| **Unauthorized consumer attempts** | Denied read/subscription per risk class | Không có visibility ở broker khác |
| **Message size/field overfetch** | Actual bytes/fields vs approved contract | Bytes nhỏ vẫn có secret |
| **End-to-end delivery utility** | Approved events processed correctly | Deny-all không phải success |
| **Publish-to-consume latency** | p95/p99 cho contracted event flows | Thường ảnh hưởng reliability, không chứng minh privacy |
| **Audit completeness** | Required safe decisions observable / expected | Raw audit content bị chặn không là mất evidence |
| **Unknown/unscannable ratio** | Events/fields không verified / toàn inventory | Không bỏ UNKNOWN khỏi mẫu số |

### 35.1. Ví dụ coverage có mẫu số chính xác

Giả sử inventory có **250 API và message contracts**: **150** được xác minh field classification, purpose, consumer map và runtime projection; **45** có metadata nhưng chưa test SDK/runtime; **30** legacy schemas dùng free-form JSON; **15** có binary/unknown-field ambiguity; **10** webhook destinations chưa được xác minh. Khi đó **verified coverage = 150/250 = 60%**, không phải 150/150 = 100%. Phải quản lý **100 contracts còn lại** như các gap đã biết, với owner và kế hoạch.

### 35.2. Ví dụ giảm dữ liệu

Một event trước đây serialize full order object khoảng **5 KB** và phát **2 triệu lần/ngày**. Một event status đã approved projection còn khoảng **240 bytes**. Khối dữ liệu event payload minh họa giảm từ khoảng **10 GB/ngày xuống 0,48 GB/ngày** (đơn vị thập phân, chưa tính headers, replication, compression, tombstones, broker overhead). **Giảm bytes không tự chứng minh không còn PII**, vì chỉ một trường secret trong 240 bytes vẫn là lỗi nghiêm trọng.

### 35.3. Phân biệt alert với confirmed prevention

Nếu policy gate ghi **100 attempts blocked** nhưng broker vẫn có 5 events raw bị bypass, cần báo exposure thực, không chỉ policy decisions. Tương tự event removed khỏi main topic không tự chứng minh **DLQ, backup, consumer caches, provider copies** đã sạch.

### 35.4. KPI phải tránh khuyến khích bypass

Chặn mọi event có thể làm dashboard exposure bằng 0 nhưng phá shipment updates, retry và auditing, khiến developers tạo direct database calls/side channels. Theo dõi **approved business operations, latency, error rate, detector false positives, policy exceptions và shadow transport paths** song song.

## 36. Case study: bổ sung phone vào event trạng thái giao hàng

**Bối cảnh:** công ty bán lẻ có `ShippingService` phát event `ShipmentStatusChanged` tới topic `shipping.status`. Consumer gồm `CustomerNotification`, `OperationsDashboard`, `AnalyticsWarehouse`, một `SupportAI` tool và một đối tác vận chuyển qua bridge. Ban đầu event chỉ có:

~~~json
{
  "event_type": "ShipmentStatusChanged",
  "schema_version": 1,
  "shipment_ref": "opaque-ref-7",
  "status_code": "IN_TRANSIT",
  "occurred_at_ms": 1796025600000
}
~~~

Một developer muốn giảm số lần gọi CRM khi gửi thông báo, nên thêm `recipient_phone` và `full_address` làm optional fields trong schema v2. Registry kỹ thuật báo **BACKWARD COMPATIBLE** vì consumers cũ có thể bỏ qua fields mới. Producer dùng ORM full `ShipmentEntity` để serialize. Trong môi trường thực:

- Broker lưu payload đầy đủ vào topic replicated.
- `OperationsDashboard` không dùng phone, nhưng principal vẫn được quyền đọc bytes.
- `AnalyticsWarehouse` có wildcard collector copy toàn event vào data lake.
- `SupportAI` lưu tool outputs vào traces và prompt logs.
- Retry/exception paths gửi raw invalid messages vào DLQ.
- Message key ở một bridge là `recipient_email`, không phải safe shipment ref.
- `Carrier` chỉ cần contact cho shipment assigned, nhưng giờ nhận cả status events ngoài cửa sổ giao.
- Một consumer cũ khi reserialize preserves unknown fields trong runtime thử nghiệm.
- Khi customer yêu cầu xóa contact, source đã scrub nhưng historical topic/archive/warehouse có contact cũ.

### 36.1. Phân tích ranh giới

| Vấn đề | Tại sao tương thích kỹ thuật chưa đủ | Cách sửa |
| --- | --- | --- |
| Optional phone | Tăng category sang personal_contact | Classification compatibility gate |
| Address trong general topic | Recipient không cần, scope quá rộng | Recipient-specific handoff projection |
| ORM full entity | Source overfetch và raw serialization | Typed status-only event |
| Analytics wildcard | Nhận data ngoài purpose | Topic/category ACL và consumer inventory |
| AI tool logs | Raw event sang model/telemetry | Minimal task facts + metadata-only logs |
| DLQ raw bytes | Bản sao dữ liệu giữ lâu | Sanitized DLQ / restricted vault |
| Email key | PII nằm ngoài body | Key category validation |
| Old bridge pass-through | Fields mới đi xuyên old parser | Explicit re-projection |
| Contact sau deletion | Historical copies không xử lý | Lifecycle/copy graph and disposition |
| Carrier scope | Có thể nhận shipment khác | Assignment/recipient/purpose enforcement |

### 36.2. Hai contracts tốt hơn một contract phình to

Thiết kế đích:

| Contract | Fields | Topic/recipient |
| --- | --- | --- |
| `ShipmentStatusChangedV3` | safe shipment ref, status code, time, policy version | Internal status consumers |
| `CarrierDeliveryHandoffV2` | safe ref, approved contact token, delivery window | Exact approved carrier tenant |
| `ContactChangeAuditV1` | actor safe ref, changed field code, approval version | Restricted audit |
| `DeliveryMetricsV1` | service, route/status class, counts | Aggregated metrics sink |

Với carrier, contact token có thể cần một **protected resolver** ở partner integration gateway để chỉ giải ra thông tin được duyệt khi giao hàng đang hoạt động. Token vẫn linkable và phải có **scope, TTL và mapping access**; không tự anonymous.

### 36.3. Kiến trúc đích

~~~mermaid
flowchart TD
    SHIPPING[(Authorized shipment source)] --> TASK[Approved task and actor/tenant check]
    TASK --> STATUS[Build status-only V3 projection]
    TASK --> HANDOFF[Build carrier-specific V2 projection]
    STATUS --> REGISTRY[Schema/classification policy gate]
    HANDOFF --> REGISTRY
    REGISTRY --> STTOPIC[(Status topic)]
    REGISTRY --> CARRIER[(Restricted carrier topic)]
    STTOPIC --> OPS[Operations dashboard]
    STTOPIC --> NOTIFY[Authorized notifier]
    STTOPIC --> AI[AI receives only approved task facts]
    CARRIER --> BROKER[Partner gateway: exact tenant/purpose]
    STTOPIC --> AUDIT[Safe metadata evidence]
    CARRIER --> AUDIT
    STTOPIC --> LIFE[Lifecycle/copy inventory]
    CARRIER --> LIFE
    LIFE --> DELETE[Deletion/ACL/label reconciliation]
~~~

### 36.4. Kế hoạch remediation

1. **Dừng raw field propagation** ở producer; rollback sang approved status projection.
2. Kiểm **which versions were actually published**, theo event IDs/time windows/tenants một cách an toàn.
3. Xác minh **broker topic/replica/retry/DLQ/archive** chứa bao nhiêu message affected.
4. Liệt kê **consumer principals**, đặc biệt wildcard/bridge, third-party recipients và AI tracing.
5. Hạn hoặc revoke **unnecessary consumer grants** và new subscriptions.
6. Di chuyển contact workflow sang **carrier-specific contract** với actor/resource/recipient checks.
7. Thay event key từ raw email sang **approved scoped ref**, kiểm ordering/dedup trade-offs.
8. Kiểm old bridge **unknown-field handling** và phát explicit projections khi forward.
9. Đánh giá **data exposure, current contact lifecycle, retention/hold và deletion requests**.
10. Xử lý **historical derived copies** theo quyền/contract; không tự tuyên bố đã xóa mọi replica.
11. Rà soát **logs/traces/AI prompts** và hành động nếu secret vô tình xuất hiện.
12. Bổ sung **classification-diff check và end-to-end synthetic tests** trước release tiếp.
13. Báo rõ **verified, pending, unknown, external residual copies**, không chỉ “schema đã sửa”.

### 36.5. Kết luận case

Một change `v1 → v2` có thể thành công ở **Avro/Protobuf parser** nhưng thất bại ở **data governance**. Giải pháp không phải chỉ đổi nhãn topic thành CONFIDENTIAL, mà **tách dữ liệu theo purpose, chỉ publish đúng fields, kiểm quyền recipient và quản trị copies đã tạo**. Bảo vệ đúng tạo lợi ích vận hành: consumers ít phụ thuộc vào full CustomerEntity, giảm drift, giảm bytes và dễ kiểm soát retention.

## 37. Bài tập thực hành và đáp án định hướng

### 37.1. Đề bài

Một hệ thống học trực tuyến có các nguồn:
- **A — Learner profile:** email, phone, date of birth, verified ID scan.
- **B — Enrollment state:** learner safe ref, course ref, status code.
- **C — Payment:** amount, invoice status, payment instrument token.
- **D — Support ticket:** free-text notes, media attachments, case ownership.
- **E — AI assistant:** retrieved learning materials, session memory, tool responses.
- **F — Audit/CDC:** table before/after changes, event history, DLQs, backups.

Services tạo events qua **REST/OpenAPI, GraphQL, gRPC/Protobuf và Kafka/Avro**. Topic `learner.events` dùng chung cho registration, billing, analytics và notifications. Producer `LearnerUpdated` mới thêm `contact` object, `payment` và `debug_metadata: map<string,string>` với optional fields. Schema registry backward compatibility PASS. Một GraphQL resolver load full StudentEntity; gRPC bridge có thể giữ unknown fields; worker replay events cũ cho data lake và chatbot khi source đã soft-deleted. DLQ giữ raw payload không có expiry.

**Yêu cầu:**

1. Phân biệt **type compatibility** và **classification/purpose compatibility** cho change trên.
2. Lập **field-path category/label matrix** cho A–F, gồm map, binary và free text.
3. Xác định **event types/topic contracts** nên tách theo purpose.
4. Thiết kế **student enrollment status response** chỉ gồm needed fields.
5. Xác minh actor–tenant–record relationship trước query/event publish.
6. Đề xuất cách biểu diễn classification metadata cho OpenAPI, GraphQL và Protobuf mà **không nhầm annotation với enforcement**.
7. Đánh giá unknown-field retention ở gRPC bridge và cách ngăn forward raw.
8. Thiết kế **AsyncAPI-inspired channel contract** với consumer ACL/retention references.
9. Kiểm tra **message key, headers, trace baggage, default examples**.
10. Tạo **field allowlist và nested map behavior**.
11. Viết pseudo-producer query projection, schema checks và publish.
12. Viết pseudo-consumer verify schema/source/purpose/lifecycle.
13. Xử lý `payment_token` hoặc access token phát hiện trong event/DLQ.
14. Thiết kế **retry/DLQ/quarantine/redrive** theo category và expiry.
15. Xử lý **CDC full before/after** khi chỉ cần registration status.
16. Nêu cách ngăn replay hồi sinh deleted learners trong vector index/cache.
17. Lập ít nhất **20 negative tests** qua APIs, topics, source, recipient, drift.
18. Định nghĩa **coverage KPI** với UNKNOWN/unscannable/legacy contracts.
19. Phác họa **schema upgrade approval/canary/rollback**.
20. Báo cáo kết quả minh bạch, nêu **residual and unverified copies**.

### 37.2. Đáp án định hướng

**Câu 1–3:** Optional fields có thể tương thích type nhưng đưa categories personal_contact, payment_secret và identity_document vào general topic. Tách **EnrollmentStatusChanged** khỏi **PaymentSettlementEvent**, **LearnerContactForAuthorizedNotification** và **RestrictedIdentityReview**; không dùng one generic `LearnerUpdated` cho mọi recipient.

**Câu 4–6:** Status API và message chỉ cần **learner safe ref, course ref, status/next action** theo task, actor/tenant/resource quyền; `contact`/ID scan/payment token không thuộc purpose. OpenAPI `x-...`, GraphQL custom directives, Protobuf custom options hoặc registry riêng đều cần **trusted enforcement implementation**; không tự thành quy tắc bảo mật.

**Câu 7–10:** Old gRPC bridge phải **deserialize rồi dựng projection mới có allowlist**, không pass raw bytes/unknown fields. Channel contract có **classification envelope, approved producers/consumers, topic ACL and retention refs**. Message key/header không raw email/token, dynamic maps closed/review, examples synthetic.

**Câu 11–13:** Producer chỉ query approved projection và kiểm source actor/task/version trước serialize; consumer kiểm verified producer/recipient/purpose/lifecycle. Khi secret xuất hiện cần **contain, rotate/revoke nếu còn hiệu lực, track copies**, không chỉ xóa field ở schema mới.

**Câu 14–16:** DLQ không giữ payload vô hạn; raw evidence nếu cần ở **restricted vault có owner/TTL**. CDC nên chuyển sang business outbox/projection hoặc field filtering có quyền. Replay phải dùng **current deletion/correction/ACL ledger**, không dựa old publish permission.

**Câu 17–20:** Test field thêm, unknown, wrong tenant, GraphQL resolver fetch, key/header leaks, RAG prompt/AI trace, webhook wrong recipient, DLQ, expired purpose, restore, CDC, schema spoofing và false-negative content. Coverage tính **all discovered contracts** kể cả UNKNOWN; CI kiểm structural+classification gates, canary actual payload, rollback safe. Báo **what verified, what pending, what not observed**, không hứa “đã xóa hoàn toàn” nếu còn external/backups.

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “Schema valid nghĩa payload an toàn.” | Type validation không kiểm purpose/recipient | Classification + authorization gates |
| “Backward compatible nghĩa không tăng rủi ro.” | Optional PII có thể vào topic cũ | Semantic classification diff |
| “Chỉ cần gắn nhãn ở root message.” | Nested/variant có categories khác | Field-level paths và instance checks |
| “Optional field thì không ảnh hưởng bảo mật.” | Producer có thể gửi khi có value | Recipient-specific projection |
| “Một topic INTERNAL có thể chứa mọi field đã mã hóa.” | Người có key vẫn đọc; ACL rộng | Correct classification + separate channel |
| “OpenAPI x-classification tự chặn runtime.” | Vendor extension chỉ metadata nếu không xử lý | Gateway/app enforcement |
| “GraphQL directive là policy engine.” | Resolver vẫn có thể query full entity | Field/object PEP |
| “Protobuf comment đủ để enforce.” | Comment không là runtime behavior | Custom options tooling/registry |
| “Old consumer bỏ unknown field là không còn dữ liệu.” | Bytes có thể giữ/pass-through | Explicit projection/strip tests |
| “Avro schema registry cho bảo vệ dữ liệu.” | Compatibility thường là format | Purpose/consumer category policy |
| “AsyncAPI spec tự tạo Kafka ACL.” | Documentation không đổi broker | Platform config and readback |
| “Client gửi PUBLIC thì cứ tin.” | Label bị giả/downgrade | Trusted provenance |
| “Một string bình thường không thể chứa PII.” | Free text có thể chứa secret/OTP | Content-aware controls |
| “Map metadata luôn INTERNAL.” | Dynamic nested keys chứa secret | Key allowlist + bounded content |
| “Binary field là dữ liệu không phân loại được nên bỏ qua.” | Có thể là ảnh/ID tài liệu | UNKNOWN/RESTRICTED review |
| “Chỉ quét body là đủ.” | Key/header/topic/baggage cũng có PII | Full envelope classification |
| “Opaque ID là anonymous.” | Có thể linkable/mapping | Purpose/TTL/rights |
| “Broker ACL thay record authorization.” | Subscribe topic không kiểm owner | Source/recipient PEP |
| “Consumer có quyền đọc thì được forward.” | Downstream purpose có thể khác | Recipient contract for each hop |
| “Encrypt field là hạ nhãn được.” | Decrypt key vẫn có thể đọc | Label follows actual content |
| “Tombstone xóa sạch mọi copy.” | Replicas/consumer stores/backups còn | Lifecycle/disposition evidence |
| “DLQ chỉ chứa lỗi nên giữ vô hạn.” | Raw payload có thể nhạy | Restricted TTL/hold/quarantine |
| “Replay old event nghĩa old permission còn hiệu lực.” | Task/ACL/record state đổi | Current revalidation |
| “Outbox tự làm dữ liệu tối thiểu.” | Outbox vẫn có thể full entity | Strict business event projection |
| “CDC chỉ là pipeline kỹ thuật.” | Full row before/after có PII | Field filter/contract |
| “Schema registry là nơi lưu production examples.” | Docs/SDK/tests phát tán PII | Synthetic fixtures |
| “Không có raw email trong value thì an toàn.” | Key/headers/logs có thể chứa | All surfaces |
| “Một version field tăng nghĩa dùng được cho mọi consumer.” | Topic recipient scope khác nhau | Consumer capability/approval |
| “DLP match zero nghĩa không có PII.” | Encrypted/encoded/free-text blind spots | Coverage/UNKNOWN |
| “Một query trả count là anonymous.” | Small groups/differencing | Inference review |
| “Chỉ cần output redact.” | Raw đã qua producer/broker | Source-first minimization |
| “Transport ACK là mọi consumer đã xử lý.” | Các bước downstream riêng | Per-hop evidence |
| “Xóa field ở schema là xóa lịch sử.” | Old events/caches/backups còn | Copy inventory and retention |
| “Tắt toàn message stream là bảo vệ tốt nhất.” | Mất nghiệp vụ và audit cần thiết | Authorized minimal events |

## 39. Checklist triển khai Schema classification (bổ sung 2)

- [ ] Đã kiểm kê **REST, GraphQL, gRPC, webhooks, Kafka/queues, CDC và AI tools**.
- [ ] Mỗi schema/contract có **owner, business purpose, version và approved consumer set**.
- [ ] Phân loại **field path** chứ không chỉ message root.
- [ ] Effective label/category dựa **trusted source provenance**, không tin client headers.
- [ ] Mỗi field có **category, label, type, allowed recipients, purpose, transform, retention ref**.
- [ ] Unknown field/key/variant bị **drop/review trước serialization**.
- [ ] Nested objects/maps/arrays/binary được kiểm **depth, length, size và classification**.
- [ ] `additionalProperties`, Protobuf unknowns, Avro unions và free-text có rule rõ.
- [ ] Synthetic schema examples/defaults không chứa production PII/secrets.
- [ ] Không dùng customer full DTO làm general event payload.
- [ ] Producer chỉ query **required rows/fields** theo actor–tenant–record/purpose.
- [ ] Contract status event không tự nhận contact/payment/identity fields.
- [ ] Consumer dùng explicit projection, không forward raw object/bytes sang khác topic.
- [ ] Broker producer/consumer identities và ACL được kiểm thật, không chỉ tài liệu.
- [ ] Topic classification envelope phù hợp **highest permitted message variant**.
- [ ] Message key và routing key không dùng raw email/phone/token.
- [ ] Headers và trace baggage dùng allowlist; auth cookies/credentials không copy.
- [ ] Thực thi **schema/version + classification/purpose compatibility gates** khi release.
- [ ] Thêm optional field nhạy cảm phải review toàn bộ consumer graph.
- [ ] Label downgrade có owner/security approval, không tự giảm vì encrypted.
- [ ] Field numbers Protobuf không reuse sai; consumer handling unknown fields được test.
- [ ] GraphQL field/resolver authorization và generated query projections được kiểm.
- [ ] OpenAPI/JSON Schema `x-...` chỉ được coi enforced khi có runtime validator.
- [ ] AsyncAPI/channel contract liên kết với broker ACL, retention và recipient policies.
- [ ] Source data và transport version được bind trong policy/evidence.
- [ ] Schema migrations/upcasters/downcasters tạo approved projections.
- [ ] Replays dùng current deletion/correction/label/ACL/purpose, không old grants.
- [ ] Outbox và CDC chỉ publish allowed fields, không full before/after.
- [ ] Retry/DLQ/quarantine có category, IAM, KMS, TTL và disposition.
- [ ] Poison-event exceptions không log raw rejected payload.
- [ ] AI/RAG consumers không nhận raw tool output trái mục đích.
- [ ] Webhook/external recipients xác minh exact account, tenant, region, contract.
- [ ] Cache/materialized view/search/vector copies có lineage/retention.
- [ ] Broker backups/restore được **reconcile current deletion/ACL** trước replay.
- [ ] Data subject deletion/correction được truyền tới downstream trong phạm vi có quyền.
- [ ] Logs/traces/metrics chỉ lưu **safe metadata**, không payload, message key nhạy hoặc credentials.
- [ ] Secret leak trong event được đánh giá **revoke/rotate và impact**, không chỉ mask.
- [ ] Có two-tenant fixtures, signed/forged labels, unknown fields và nested secret tests.
- [ ] Test cross-version, old bridge pass-through và schema rollback.
- [ ] Test duplicate/out-of-order/retry/DLQ/replay và restore scenarios.
- [ ] Test cả successful business events để tránh policy deny-all.
- [ ] KPI có **classification coverage, field overfetch, consumer drift, category exposure, business utility**.
- [ ] UNKNOWN/legacy/unscannable contracts không được tính PASS trong coverage.
- [ ] Registry/owner approval có audit, permissions, version và review triggers.
- [ ] Không tuyên bố “mọi copy đã xóa” nếu còn brokers, DLQs, recipients, backups chưa xác minh.

## 40. Tổng kết: contract đúng phải đúng cả cấu trúc, dữ liệu và quyền

**Schema classification (bổ sung 2)** đưa một bước tiến quan trọng vào thiết kế API và message: một contract không chỉ mô tả **tên field và kiểu dữ liệu**, mà còn gắn **data category, nhãn, mục đích, recipient, biến thể, version, sự cần thiết, retention và policy thực thi**. Khi schema evolve, việc thêm một optional field có thể vẫn vượt qua structural compatibility nhưng **phá ranh giới phân loại**, mở rộng phạm vi dữ liệu mà brokers, consumers, AI tools, logs và backups nhận được.

Thiết kế tốt bắt đầu từ **query/producer projection tại nguồn**, kiểm **actor–tenant–record–purpose**, validate field/variant và envelope **trước serialization**, sau đó đặt **topic ACL/consumer PEP, schema-change gates, safe logging và lifecycle/restore reconciliation**. Không dựa vào labels client tự ghi, không coi encryption/JSON schema validation là quyền, không cho một consumer forwarding raw bytes chỉ vì nó parse được.

**Ghi nhớ:** **Tương thích schema về kỹ thuật không đồng nghĩa tương thích phân loại về bảo mật.** Hãy **phân loại tới từng field, kiểm effective categories và recipient trước publish, tách event contracts theo mục đích, không truyền dữ liệu thừa qua header/key/body**, đồng thời đánh giá riêng **schema evolution, DLQ, CDC, replay, AI tools và backup restore**. Chỉ báo `WRITTEN` hoặc hoàn thành triển khai trong **phạm vi đã đọc lại, test và có bằng chứng**; các bản sao và đường truyền còn UNKNOWN phải được nêu rõ.
