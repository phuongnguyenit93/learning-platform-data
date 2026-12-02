# Minimized field count

Trong chương **Metrics** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Minimized field count** là một chỉ số theo dõi **số trường dữ liệu được loại khỏi việc thu thập, đọc, xử lý, lưu hoặc chia sẻ ở một ranh giới xác định** nhờ chính sách tối thiểu hóa. Đây là cách biến mục tiêu “chỉ xử lý dữ liệu cần thiết” thành thay đổi có thể đếm và kiểm chứng; nhưng **số trường giảm không tự chứng minh đã tuân thủ chính sách**, đã xóa tất cả copies, hoặc giảm rủi ro tương ứng.

Ngữ cảnh của module: thiết kế chính sách phân loại dữ liệu từ **kiểm kê và gắn nhãn nhạy cảm đến mục đích và phạm vi chia sẻ**, áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ **log, bản sao, dữ liệu thử nghiệm** trong toàn vòng đời. Vì thế, phải đo field count **theo purpose, actor, action, recipient, source/target boundary và contract version**; so sánh cùng một population, giữ riêng dữ liệu Unknown/chưa quan sát, đồng thời xác minh rằng trường đã bị bỏ thực sự không rời khỏi ranh giới muốn bảo vệ.

Ví dụ một API xem trạng thái giao hàng chỉ cần orderRef, deliveryStatus và estimatedDeliveryAt. Bản cũ trả thêm recipientPhone, shippingAddress, supportNote, paymentCredentialRef và các trường khác; developer chuyển sang output DTO allowlist và query projection. Sau cải tiến, API có ít field hơn. Nhưng nếu vẫn ghi full request/response vào gateway hoặc gửi full entity qua Kafka thì chỉ số phải nói **giảm tại API response**, không nói “đã loại dữ liệu khỏi mọi hệ thống”.

> **Nguyên tắc:** Đếm đúng **field identities được loại bỏ vì không cần cho purpose đã duyệt**, kiểm chứng ở **data plane**, duy trì **necessary-field completeness** và đối chiếu **sensitive residual fields, downstream copies, retention/deletion**. Một API trả ít fields vì lỗi serializer, detector mất quyền hoặc feature bị hỏng **không** phải thành tích minimization.

Mọi số liệu và cấu hình ở đây là minh họa học thuật, không phải metric target hay quy định pháp lý phổ quát; chính sách và ngoại lệ thực tế phải do data/business owner cùng security/privacy/records và platform owners phê duyệt theo ngữ cảnh.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Định nghĩa Minimized field count và phân biệt nó với count của records, bytes, copies, labels, masked fields và removed values.
2. Chọn unit **schema field**, semantic field, field occurrence hoặc field–copy edge đúng mục đích đo.
3. Viết metric contract có **purpose, actor, action, boundary, baseline, current, necessary allowlist, versions, numerator/denominator, evidence và Unknown**.
4. Tính absolute minimized field count, reduction rate, excess current field count, required-field completeness và fields newly added.
5. Giải thích vì sao count đẹp không đủ: field nhạy cảm còn rò, source vẫn SELECT *, test path không quan sát hoặc data trong event/backup.
6. Theo dõi nested JSON paths, arrays, dynamic maps, aliases, optional fields, GraphQL/Proto variants và source-to-sink lineage.
7. Đo field minimization trong forms, API request/response, SQL, messages, logs/APM, SaaS exports, warehouse/analytics, AI/RAG và nonproduction.
8. Kết hợp classification C/I/A, purpose, recipient rights và necessity để phân biệt field thừa có rủi ro cao.
9. Tạo ví dụ SQL/PostgreSQL, Java/Spring Boot, YAML/JSON Schema, Prometheus/PromQL và Mermaid có thể kiểm toán.
10. Thiết kế positive/negative tests, CI schema gates, runtime canaries và drift monitoring.
11. Áp dụng remediation, audit, retention/hold/deletion/copy verification khi đã có field oversharing.
12. Trình bày kết quả đo có population size, limitations và trách nhiệm thay vì tuyên bố “tuân thủ 100%”.

## 2. Minimized field count là gì và không phải gì?

Giả sử một response schema baseline có 12 leaf fields. Sau redesign đúng mục đích, response còn 5 fields; 7 fields baseline được bỏ với business approval và runtime verification. **Minimized field count = 7** ở đúng endpoint/profile/version đó. Nếu chỉ bỏ field khỏi UI còn JSON giữ nguyên, **backend response minimization count = 0**.

| Thước đo | Trả lời | Không chứng minh |
|---|---|---|
| Baseline field count | Boundary trước thay đổi chứa bao nhiêu field identities? | Mọi trường đều cần |
| Current field count | Boundary hiện có bao nhiêu fields? | Fields đều được phê duyệt |
| Minimized field count | Có bao nhiêu baseline fields đã loại có chủ đích và được xác minh? | Copies cũ đã biến mất |
| Current excess field count | Hiện còn bao nhiêu fields ngoài approved allowlist? | Số lần trường đó bị phát ra |
| Required-field completeness | Trường bắt buộc còn đầy đủ? | Business correctness mọi trường hợp |
| Sensitive excess field count | Trường dư thuộc sensitive/unknown classes? | Risk amount được lượng hóa chính xác |
| Output-field reduction ratio | Tỷ lệ fields baseline đã loại hợp lệ | Bytes, tokens hay records giảm tương ứng |
| Field–copy exposure | Trường có mặt ở bao nhiêu recipient/copy paths? | Đã enumerated toàn bộ paths |
| Record disposition | Bản ghi/copies có được xử lý theo retention/deletion? | Đó là schema minimization |

### 2.1. Số trường giảm không phải lúc nào cũng là cải tiến

Nếu service trả HTTP 500 thay vì status object, các response thành công có ít field hơn do không trả dữ liệu. Nếu scanner bị lỗi và không thấy hidden fields, count giảm giả. Chỉ ghi Verified khi **luồng nghiệp vụ hợp lệ, quan sát đủ và đúng policy**.

### 2.2. “Field” khác “value”

Cột recipientPhone là một field dù có một triệu rows. Khi đo schema-level identity, bỏ cột khỏi response được tính một lần. Nếu đo field occurrences trong nhiều requests, đó là đơn vị khác, cần count và denominator riêng.

### 2.3. Đọc ít hơn khác chia sẻ ít hơn

SQL SELECT đúng ba columns giúp giảm read-level exposure; controller chỉ serialize ba fields nhưng repository SELECT * thì chỉ giảm output. Đừng cộng cùng một trường hai lần trong một metric không được định nghĩa đa-boundary.

## 3. Tại sao nên theo dõi chỉ số này?

Field count giúp đánh giá **nguyên tắc necessity** theo từng feature, phát hiện regressions khi SDK/API thêm fields, so sánh before–after tại cùng ranh giới và giúp developer đưa field allowlists vào code/test. Đồng thời, nó buộc team giải thích **mục đích** của trường dữ liệu, thay vì chỉ gắn nhãn hoặc mã hóa mọi thứ.

| Quyết định | Giá trị của metric | Check bổ sung |
|---|---|---|
| Bỏ dateOfBirth khỏi signup | Input count giảm | Server thật sự không nhận/lưu |
| Bỏ rawPhone khỏi order-status DTO | Output count giảm | Source query và logging không raw |
| Chuyển event full entity sang status-only | Event field count giảm | Consumers, DLQ, old events |
| Loại SQL SELECT * | DB projection count giảm | Actual query shape |
| Ngừng gửi prompt history cho external model | Tool payload fields giảm | Provider recipient/copies |
| Mask số điện thoại trên UI | Visible field representation đổi | Backend vẫn có thể gửi raw |
| Tokenize customer ID | Raw field representation đổi | Token reversibility/linkability |
| Xóa expired records | Record/copy count giảm | Không tự giảm schema field count |
| Thay production test dump bằng synthetic | Raw sensitive copies giảm | Test data governance |
| Tắt full request logging | Log attribute count giảm | Collector/APM/vendor sinks |

### 3.1. Không tối ưu chỉ số độc lập

Bỏ 20 trường cần thiết sẽ làm feature lỗi, tạo data quality/Integrity harm. Giữ business acceptance, authorization và correctness cùng metric.

### 3.2. Không dùng phần trăm như thước đo “an toàn”

Một trường credential còn lộ nghiêm trọng hơn nhiều trường Public được loại bỏ. Báo sensitivity/risk breakdown, số fields còn dư và exposure path thay vì dùng một phần trăm làm kết luận.

## 4. Chọn measurement boundary

**Boundary** là nơi data đi qua và được ghi nhận: client→API, API→service, service→DB, service→client, service→broker, broker→warehouse, app→logs/APM, source→exports, production→test, retriever→AI model, source→vendor.

Ví dụ một feature:

~~~mermaid
flowchart LR
  A["Client form"] --> B["API validation + purpose filter"]
  B --> C["Service with verified actor"]
  C --> D["SQL column projection"]
  D --> E["Source data"]
  C --> F["Minimal response DTO"]
  C --> G["Minimal event DTO"]
  C --> H["Metadata-only logs"]
  G --> I["Broker and consumers"]
  F --> J["Authorized client"]
  K["Trusted labels + purpose + policy"] -. "verify" .-> B
  K -. "verify" .-> F
  K -. "verify" .-> G
  L["Tests and runtime evidence"] -. "observe" .-> D
  L -. "observe" .-> F
  L -. "observe" .-> G
  L -. "observe" .-> H
~~~

### 4.1. Metric có ranh giới cụ thể

Khi API giảm raw fields, ghi MINIMIZED_FIELD_COUNT boundary=API_RESPONSE. Nếu broker vẫn phát full entity, count EVENT_PAYLOAD chưa thay đổi, phải mở remediation riêng.

### 4.2. Actor và purpose cần rõ

READ_MASKED cho support, READ_RAW của courier trên task được giao và VIEW_STATUS của khách có field sets khác nhau. Không trộn để đếm trung bình mơ hồ.

### 4.3. Environment, version và time

Baseline API v1 production không thể so trực tiếp với GraphQL query v2 staging nếu schemas/action khác. Có deploymentRef, schemaRef, environment, snapshotAt và metricPolicyVersion.

## 5. Đơn vị đếm và granularity

| Unit | Ý nghĩa | Khi dùng |
|---|---|---|
| Logical field | Một concept như recipientPhone | Governance/lineage |
| Contract leaf path | JSON schema/Proto/OpenAPI path | API contract CI |
| Runtime field key | Field được phát ra ở một payload | Observability/test |
| Field occurrence | Một field xuất hiện trong một row/event | Volume behavior |
| DB projection column | Cột/expression thực được đọc | Query minimization |
| Event field/version | Một payload field của eventType/version | Messaging |
| Log attribute | Field xuất hiện trong log/span | Log minimization |
| Field–recipient edge | Một field tới một consumer | Sharing scope |
| Field–copy edge | Field tồn tại trong một copy | Lifecycle/inventory |
| UI control | Input/display component | UX collection vs actual network |

### 5.1. Phải giữ unit nhất quán

Không chia “7 leaf fields removed” cho “1 triệu records”. Đó là hai đơn vị khác nhau. Không cộng fields từ schema A và bytes từ schema B thành một tỷ lệ.

### 5.2. Container vs leaf

Một JSON object customer chứa contact và phone: đếm parent và child có thể nhân đôi; đề xuất schema-level metric chỉ đếm **canonical leaf paths**, giữ containers riêng nếu cần.

### 5.3. Physical copy khác logical field

Một rawPhone nằm trong DB, Redis, Kafka, export và backup vẫn là một logical concept nhưng **năm vị trí exposure**. Tách field identity count với field–copy count.

## 6. Metric contract đủ để tái lập

Một ví dụ contract cho API trạng thái đơn:

| Thuộc tính | Giá trị minh họa |
|---|---|
| metric_id | MINIMIZED_FIELD_COUNT_V1 |
| metric_owner | Data owner + application owner |
| feature/purpose | Customer tracking / view delivery status |
| actor/action | Verified customer / GET_ORDER_STATUS |
| boundary | Service → authenticated client HTTP response |
| unit | Distinct canonical leaf field identity |
| baseline | Deployed v1 response/schema snapshot |
| current | Deployed v2 response/schema snapshot |
| required_allowlist | orderRef, status, estimatedDeliveryAt |
| numerator | Baseline fields verified absent due approved minimization |
| denominator | Eligible baseline fields within same profile |
| validation | Contract+runtime success/error paths, consumer and gateway scope |
| status | VERIFIED/PARTIAL/UNKNOWN with evidence |
| versions | Schema, deployed app, taxonomy, purpose, metric policy |
| time | Baseline time, verification time, snapshot watermark |
| exclusions | Documented, approved and reported separately |
| complement | Current excess, required completeness, sensitive residual |

### 6.1. Metric owner khác dashboard consumer

Business/data owner quyết field need-to-know; developer đo/thi hành, security/privacy xem risk và enforcement; dashboard admin không tự cho phép hạ nhãn hoặc field exclusion.

### 6.2. Contract thay đổi phải đánh dấu

Một field mới trở thành required do feature được phê duyệt làm current count tăng. Không coi là regression nếu approved functional scope thay; rebaseline theo policy và giữ like-for-like trend.

### 6.3. Null không tự chứng minh không có trường

Nếu JSON trả recipientPhone:null, field key vẫn tồn tại. Nếu SDK gửi phone ở request rồi server bỏ, server processing đã nhận data; phải đo tại collection boundary chứ không chỉ final storage.

## 7. Công thức: removed, excess, added, retained

Đặt:

- \(B\): tập baseline fields trong đúng boundary/profile.
- \(C\): tập current observed/declared fields tại boundary đó, sau khi đối chiếu dynamic paths và versions.
- \(N\): tập approved necessary fields.
- \(V\subseteq B\): tập fields được xác minh **không còn ở boundary** vì thay đổi minimization hợp lệ.
- \(U\): vùng chưa quan sát/không đủ evidence.

\[
M_{\mathrm{verified}}=|V|,\qquad
M_{\mathrm{candidate}}=|B\setminus C|.
\]

Chỉ khi scope đầy đủ, functionality vẫn hợp lệ, field identity mapping đúng và không có other-path leaks ở measurement boundary, mới có thể đặt \(V=B\setminus C\).

Nếu \(|B|>0\), tỷ lệ:

\[
R_{\mathrm{minimized}}=\frac{M_{\mathrm{verified}}}{|B|}\times100\%.
\]

Nếu \(|B|=0\), tỷ lệ là **N/A**, không phải 100%. Các tập bổ sung:

\[
E=C\setminus N,\quad
A=C\setminus B,\quad
K=C\cap N.
\]

- \(|E|\): current excess fields.
- \(|A|\): fields mới xuất hiện.
- \(|K|\): fields cần thiết còn hiện diện; \(|K|/|N|\) là **necessary-field completeness** khi \(|N|>0\).

### 7.1. Không để mất required fields thành “thành tích”

Một bug loại status khỏi response làm \(B\setminus C\) tăng nhưng violates purpose. Trước Verified cần test \(|K|=|N|\) trong applicable profile và positive business behavior.

### 7.2. Count rời rạc không nói volume

Bỏ field phone khỏi 1 API version là một field identity, dù API có 10 triệu requests. Thêm occurrence/traffic metric nếu muốn thấy exposure reduction theo volume.

### 7.3. Unknown không thành zero

Nếu sample runtime không thấy optional rawPhone nhưng còn đường đi chưa test, giữ PARTIAL/UNKNOWN và không cộng V. Định nghĩa coverage/evidence theo metric contract.

## 8. Ví dụ tính số trường với API giao hàng

Giả sử baseline có 11 fields:

| Field | Required cho status | Nhãn minh họa | v2 |
|---|---|---|---|
| orderRef | Có | Linkable/Internal | Giữ |
| status | Có | Internal | Giữ |
| estimatedDeliveryAt | Có | Internal | Giữ |
| recipientName | Không | Confidential | Bỏ |
| recipientPhone | Không | Confidential | Bỏ |
| shippingAddress | Không | Confidential | Bỏ |
| supportNote | Không | Unknown/Restricted review | Bỏ |
| paymentCredentialRef | Không | Restricted | Bỏ |
| customerEmail | Không | Confidential | Bỏ |
| internalRiskScore | Không | Derived/Restricted | Bỏ |
| rawPartnerMetadata | Không | Unknown | Bỏ |

Sau sửa, response vẫn hoạt động với ba trường cần. Nếu đã xác minh tại đúng boundary, **minimized field count = 8**, baseline=11, current=3, reduction≈72,73%, current excess=0, necessary completeness=3/3. Số này **không** khẳng định 8 fields đã bị xóa khỏi database hoặc backup.

### 8.1. Một sensitive residual thay đổi kết luận

Nếu JSON còn paymentCredentialRef, minimized count=7 và excess high-risk=1. Dù phần trăm giảm lớn, đây vẫn là finding cần triage.

### 8.2. Sửa response chưa sửa DB projection

Nếu repository vẫn SELECT *, output metric giảm nhưng DB_READ metric chưa giảm. Chỉ khi query cũng chọn ba fields mới có separate verified DB reduction.

### 8.3. Event v1 và client cũ

Nếu service vẫn phát full OrderEntity cho event consumer, event payload chưa minimized. Nếu old clients v1 còn phục vụ, báo các cohorts và population khác nhau.

## 9. Baseline phải có evidence và phiên bản

### 9.1. Lấy baseline từ đâu?

- Approved OpenAPI/AsyncAPI/Proto/JSON Schema contract.
- Production-like runtime response/payload samples với synthetic test inputs.
- Database query/projection snapshot (không raw bind values).
- Event schema versions và retained historical payload shapes.
- Log/APM attribute allowlist và observed metadata schema.
- Data catalog/lineage field identities.

### 9.2. Không lấy baseline từ screenshot

UI có thể ẩn nhưng JSON vẫn chứa field. Developer nhớ sai schema cũ, hoặc code generated có fields không chạy; cần source/readback.

### 9.3. Feature changes ảnh hưởng so sánh

Một requirement mới thêm deliveryWindow được duyệt làm current field count tăng. Ghi scope changed/approved additions và sử dụng like-for-like comparison, không ép count luôn giảm.

### 9.4. Không có baseline

Nếu chưa có, đo **current unnecessary fields** và tạo prospective baseline. Không tự chế số “20 removed” khi thiếu nguồn historical evidence.

### 9.5. Rollback làm hồi sinh field

Sau release, old serializer/route version có thể được rollback hoặc replay; kết quả verified phải được giám sát drift và time validity.

## 10. Denominator, exposure population và scope

Một field-reduction rate đo trên **eligible baseline leaf fields** của chính profile, không trên mọi fields trong database. Những sources không thấy được phải được báo ngoài tỷ lệ.

### 10.1. Những denominator khác nhau

- Reduction rate → \(|B|\).
- Excess proportion → \(|C|\) hoặc một approved population có ghi rõ.
- Necessary completeness → \(|N|\).
- Sensitive baseline reduction → baseline fields được trusted-label sensitive.
- Runtime field occurrences → số observed eligible responses/events.
- Source coverage → số planned sources/operations với scan capability.

### 10.2. Không exclude Unknown

Một cột chưa được phân loại vẫn là field thuộc baseline; nó không tự trở thành Public. Unknown sensitivity và unavailable source phải có counts riêng.

### 10.3. Healthy connector không có nghĩa full field coverage

Một API scanner có thể test một payload happy path nhưng không kiểm GraphQL nested fields, errors, optional variants. Báo scan mode, scope, watermarks và PARTIAL, không tự gọi 100%.

## 11. Canonical field identity và tránh đếm nhầm

Trong hệ thống phân tán, cùng một khái niệm có thể mang nhiều tên: recipientPhone, mobile, contactNumber hoặc contact.phone. Một diff chỉ so tên trường sẽ dễ báo **removed=1, added=1** dù raw data vẫn tồn tại.

### 11.1. Identity nên có những lớp nào?

- **Logical concept**: trường đại diện dữ liệu gì (phone của người nhận, địa chỉ, status).
- **Source origin**: table/column/schema-path/producer fieldRef.
- **Contract field**: output path, schema version, action, recipient.
- **Transformation**: raw, masked, derived, tokenized, aggregated, dropped.
- **Classification/purpose**: nguồn nhãn, owner, approved processing purpose.
- **Boundary**: nơi nhận và dùng field.

### 11.2. Ví dụ alias

Nếu SQL chọn recipient_phone AS mobile và API đổi recipientPhone thành mobile, số field names “đã bỏ” có thể là 1 nhưng **semantic raw phone removed=0**. Field-lineage evaluator phải phát hiện alias và so approved purpose.

### 11.3. Một field ở nhiều copies

Cùng recipientPhone ở primary DB, Redis, Kafka, warehouse, CSV và backup là một logical concept nhưng sáu **field–copy edges**. Field identities reduction tại API không tự thu hồi những edges khác.

### 11.4. Không để fieldRef chứa raw identity

Dùng opaque fieldRef/sourceRef/schemaPathRef được quản trị; tránh metric labels chứa customerPhone, email, full URI/object path có PII. Catalog mapping được kiểm quyền, còn monitoring chỉ publish aggregates.

## 12. Nested JSON, arrays, optional fields và dynamic schemas

Một JSON response có object recipient, mảng packages[] và các field tùy điều kiện. Nếu đếm parent cùng leaf, một logical input có thể bị tính hai lần.

~~~json
{
  "orderRef": "ORDER_FAKE_123",
  "recipient": {
    "name": "SYNTHETIC_NAME",
    "phone": "SYNTHETIC_PHONE"
  },
  "packages": [
    {
      "status": "IN_TRANSIT",
      "weightClass": "STANDARD"
    }
  ]
}
~~~

Theo **leaf schema paths**: orderRef, recipient.name, recipient.phone, packages[].status, packages[].weightClass = 5. Không cộng recipient/packages containers trừ khi định nghĩa một metric container-field count riêng.

### 12.1. Optional field không xuất hiện trong mẫu

Một rawPhone chỉ được đưa vào JSON khi taskActive=true; test một response taskInactive có thể không thấy rawPhone. Dùng schema allowlist, variant coverage và runtime tests của tất cả authorized/denied states.

### 12.2. Array rỗng

packages=[] không có occurrences của item fields trong payload, nhưng schema fields packages[].status và packages[].weightClass vẫn tồn tại. Phân biệt schema count với observed occurrence count.

### 12.3. Unbounded map

Một Map<String,Object>, JSONB dynamic key hoặc additionalProperties được phép có thể nhận fields mới mà registry chưa biết. Đánh UNKNOWN_DYNAMIC_KEYS, tạo field-naming constraints, allowlist và source observation; không báo “3 fields Verified” nếu có arbitrary payload extension.

### 12.4. GraphQL, Proto và aliasing

GraphQL nested resolver có thể trả raw fields theo selection set; Proto field number có semantics giữ nguyên sau rename; JSON union variants có field sets khác. Chọn canonical source field identity và versioned contract path để tránh mistaken removal.

### 12.5. Flatten/merge không hẳn giảm dữ liệu

Chuyển name/phone/address thành một chuỗi free-text contactSummary có thể giảm schema field count từ 3 xuống 1 nhưng **không giảm nội dung thông tin được chia sẻ**. Cần semantic/content checks, không thưởng ratio giảm giả.

## 13. Phân biệt bỏ field, null, masking, hashing, tokenization và encryption

Một số hành động thay biểu diễn nhưng không thật sự tối thiểu hóa raw data ở mọi ranh giới.

| Biến đổi | Có tính minimized field count? | Cần lưu ý |
|---|---|---|
| Omit field khỏi response tại đúng boundary | Có thể, nếu verified và approved | Old copies/other routes khác |
| Remove input field từ form *và server* | Có, tại collection boundary | SDK/background collector |
| Server reject unapproved request fields | Không thu trong accepted flow | Error logs có echo input không? |
| field: null | Thường **không tính field removed** theo schema | Key vẫn hiện diện; raw input upstream? |
| Empty string | Không | Field vẫn còn, semantics có thể khác |
| CSS blur/hide trên frontend | Không tính backend output removal | Network payload vẫn raw |
| Masked phone | Chuyển representation, không tự là field removed | Partial identifier/linkability |
| Redacted text/document | Có thể giảm content/exposure, không cùng field count | Hidden metadata/layers |
| Hash email/phone | Không mặc định removed/anonymous | Dictionary/linkability risks |
| Tokenized identifier | Raw representation thay đổi | Lookup table ACL/lifecycle |
| Encryption field value | Không phải minimization | Secrets/keys/access vẫn có |
| Aggregated derived count | Raw fields có thể không xuất downstream | Small-cohort inference |
| Pseudonymization | Không tự anonymous | Re-identification risk |
| Delete source column | Schema count thay | Backups/CDC/materializations có thể còn |

### 13.1. Hai loại metric nên báo song song

**Field count reduction** cho trường vật lý/logical bị bỏ khỏi boundary; **raw-sensitive representation reduction** cho trường đổi sang masked/derived/tokenized. Không cố nâng maskedCount thành fieldRemovedCount.

### 13.2. Một field vẫn được đọc trước khi bỏ

Nếu server SELECT * rồi map output DTO, response fields giảm nhưng database read và in-process exposure vẫn còn. Cần riêng DB_READ projection metric và app memory/log risk review.

### 13.3. Không hứa anonymity

Hash phone hoặc token customerId có thể vẫn liên kết tới người; đổi biểu diễn giảm exposure một chiều nhưng còn data rights, source lineage và retention.

## 14. Classification, purpose và actor-specific necessity

Một trường là “thừa” chỉ khi không cần theo **business purpose và approved action/recipient scope**, không đơn giản vì nó thuộc Confidential.

| Tác vụ/actor | Trường cần | Trường không cần | Ranh giới |
|---|---|---|---|
| Customer xem trạng thái | orderRef/status/ETA | recipientPhone, riskScore | Customer API response |
| Support xác minh case | caseRef/status/masked contact | full payment credential | Support UI/API |
| Courier đang giao | taskRef, contact trong task scope | internalRiskScore | Courier task API |
| BI thống kê giao trễ | grouped status/count | raw phone/address | Warehouse/report |
| Payment reconciliation | authorized transaction references | customer support note | Payment job |
| Security diagnostic | routeTemplate/status/duration/errorCategory | request body/token | Log/APM |
| RAG support bot | approved status/tool summary | unrestricted DB rows | Model context |
| Synthetic integration tests | fake identifiers/status | prod personal records | Nonprod |

### 14.1. Nhãn nhạy cảm không thay necessity

Một phone có thể cần cho courier task đang active nhưng dư với API status. Ngược lại, một Internal-only field có thể vẫn dư với task và nên bị bỏ.

### 14.2. C/I/A và Integrity

Loại bỏ dữ liệu paymentStatus khỏi update form có thể ngăn mass assignment (Integrity), ngoài confidentiality. Nhưng bỏ status khỏi response hợp lệ làm hỏng Availability/correctness. Đánh giá C/I/A và business impact.

### 14.3. Purpose and consent context không suy từ field name

Một email được dùng để gửi hóa đơn có thể có basis/context khác email cho marketing; số field bằng nhau nhưng purpose khác. Contract phải gắn purposeRef, authorized recipientRef và action.

### 14.4. Unknown policy là blocker

Nếu data owner chưa duyệt có thể bỏ supportNote hay không, developer không tự tạo allowlist tùy tiện. Ghi NEEDS_OWNER_REVIEW và conservative handling, không biến “not observed” thành compliant.

## 15. Đo trên toàn lifecycle nhưng không cộng mù quáng

Data lifecycle có các bước: collection → storage → processing → sharing → copies → retention/disposition. Cùng logical field đi qua nhiều ranh giới, nên cần báo **matrix**.

| Boundary | Baseline | Current | Removed verified | Residual risk |
|---|---:|---:|---:|---|
| Customer form request | 7 | 4 | 3 | Input validation/log review |
| Database read projection | 11 | 5 | 6 | Query variants/joins |
| Order status API output | 11 | 3 | 8 | Older versions |
| Delivery event schema | 10 | 5 | 5 | DLQ/history |
| App diagnostic log | 9 | 4 | 5 | Gateway/APM |
| Partner webhook | 8 | 6 | 2 | Contract/recipient review |
| BI report | 12 | 4 | 8 | Small-cell inference |
| Test dataset | 12 | 5 synthetic | Not directly comparable | Raw data elimination by copy |

Các con số **độc lập và minh họa**. Không cộng 3+6+8+5+5+2+8 để nói “37 unique fields” vì cùng field có thể bị bỏ ở nhiều boundaries. Có thể báo **verified field–boundary reductions** nếu định nghĩa unit là field×boundary.

### 15.1. Field count theo schema vs per request

Trong event stream, số fields/schema có thể giảm nhưng tần suất event tăng; total sensitive occurrences có thể không giảm. Đo volume/occurrence cần separate population.

### 15.2. Storage retention không là field reduction

Xóa 5 triệu rows đúng schedule không làm schema giảm 1 field. Dùng record/copy disposition metrics thay vì biến thành Minimized field count.

### 15.3. Copies và restorative data

Nếu source column deleted nhưng backup vẫn có, công bố “source schema field removed” và copy status VERIFIED/PENDING/HELD/UNKNOWN đúng thực tế.

## 16. Collection minimization: web forms, mobile SDK và API input

Data minimization bắt đầu trước khi dữ liệu đến server. Một form có thể bỏ birthDate nhưng mobile SDK/analytics vẫn thu value; hoặc HTML input ẩn vẫn gửi vào request.

### 16.1. Input field allowlist

Một endpoint tạo tracking subscription chỉ nhận:

~~~json
{
  "orderRef": "ORDER_FAKE_123",
  "notificationPreference": "PUSH"
}
~~~

Không nhận recipientPhone, address, payment credentials nếu purpose và identity đã đủ. Server không chỉ bỏ hiển thị field; phải reject/ignore unapproved properties theo approved contract, không lưu raw vào logs.

### 16.2. Server-side enforcement

- Dùng request DTO thay JPA entity binding.
- Không tin client gửi purpose=ALLOWED, tenantRef hoặc classification=PUBLIC.
- Validate max length, nested data, field types và unknown properties.
- Dùng verified principal context để xác định scope, không dùng request body làm authority.
- Không echo offending input trong HTTP errors.

### 16.3. Các tình huống dễ đếm sai

Nếu field bị bỏ khỏi UI nhưng server vẫn optional accept, input contract field chưa minimized đầy đủ. Nếu server parse raw body rồi drop trước DB, collection boundary vẫn đã nhận field. Nếu SDK gửi device identifiers ngoài purpose, form count không bao quát.

### 16.4. Positive acceptance

Một ticket giảm input fields phải kiểm business flow vẫn đáp ứng task; các trường còn cần không mất hoặc sai validation. Với PATCH, absent/null/empty có semantics khác, tránh bỏ field làm clear unintended data.

## 17. Java/Spring Boot: request DTO và strict input boundary

Đoạn minh họa dùng Spring Boot 3/Jakarta Validation. Cấu hình Jackson cần kiểm ở actual version/application; validation annotation không tự bảo đảm purpose policy, authentication hay authorization.

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public enum NotificationPreference {
    PUSH, EMAIL_DISABLED
}

@JsonIgnoreProperties(ignoreUnknown = false)
public record TrackingSubscriptionRequest(
    @NotBlank @Size(max = 80) String orderRef,
    @NotNull NotificationPreference notificationPreference
) {}
~~~

**Chú ý:** Annotation ignoreUnknown=false cho biết không cố ý bỏ qua unknown, **không đủ để bảo đảm Jackson sẽ fail trong mọi cấu hình**. Phải xác minh mapper bật chế độ FAIL_ON_UNKNOWN_PROPERTIES hoặc dùng schema validation tương đương, và test thực tế HTTP behavior.

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;

@Configuration
public class StrictJsonBindingConfig {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictUnknownProperties() {
        return builder -> builder.featuresToEnable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
    }
}
~~~

### 17.1. Strictness cần phù hợp từng endpoint

Một số read endpoints có backward-compatible optional fields; sensitive mutations thường cần strict DTO. Đừng bật global config mà không kiểm tương thích toàn hệ thống; ví dụ chủ yếu cho đội hiểu và kiểm actual application behavior.

### 17.2. Unknown property test

POST payload với paymentCredentialRef hoặc ownerRole phải bị từ chối theo contract, không cập nhật persistent entity và không để raw value xuất hiện trong application/gateway logs.

### 17.3. Không log body khi validation fail

Các exception handlers nên trả bounded code (INVALID_FIELD/SCHEMA_REJECTED) mà không echo full payload. Nếu log raw invalid body, bỏ field khỏi accepted DTO chưa giảm processing ở log boundary.

## 18. Output minimization: DTO và response profile

Một server chỉ cần status có thể trả:

~~~java
import java.time.OffsetDateTime;

public enum DeliveryStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

public record OrderStatusView(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 18.1. Không trả entity rồi ẩn frontend

Ngay cả khi CSS blur hoặc React không render phone, raw object vẫn có thể ở network panel, browser cache, Redux/dev tools và extensions.

### 18.2. Field-level authorization

READ_MASKED và EXPORT_RAW phải là actions khác. Một support agent có thể xem masked phone trong assigned case nhưng không được raw export; status DTO của customer không cần phone.

### 18.3. Projection và serialization

DTO giúp giới hạn output shape; data layer nên chỉ đọc necessary columns khi khả thi. Nếu object mapper dùng JsonAnyGetter hoặc dynamic properties, contract test cần bắt field mới.

### 18.4. HTTP error và pagination metadata

Success response có 3 fields nhưng errors trả full invalid input, page metadata chứa raw contact hoặc debug server stack traces cũng là field exposure paths. Contract và runtime tests bao gồm những variants đó.

## 19. SQL: filter sớm, chọn đúng fields

### 19.1. Query baseline chưa tối thiểu

~~~sql
-- Anti-pattern: reads all columns into service memory.
SELECT *
FROM order_status_read_model
WHERE order_ref = :order_ref;
~~~

### 19.2. Query sau tối thiểu hóa

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 19.3. Row scope không thay column projection

Một SELECT chỉ 3 cột nhưng không có tenant/record authorization có thể leak status của khách khác. Ngược lại tenant-scoped SELECT * vẫn đọc dư columns. Hai control bổ sung nhau.

### 19.4. Aggregate và derived queries

COUNT(*) không đồng nghĩa trả raw fields, nhưng kết quả small cohort có thể re-identify. Filter theo authorized tenant/record trước aggregate; bảo vệ query logs không ghi raw binds.

### 19.5. Field count ở SQL expression

Nếu SELECT CONCAT(name, ':', phone) AS contactLine, một projected column có thể chứa hai sensitive concepts. Metric column-count giảm từ 2 thành 1 không đồng nghĩa giảm thông tin; lineage semantic và detector review là bắt buộc.

## 20. Event/message minimization: producer đến consumer

Một event DeliveryStatusChanged thường chỉ cần eventRef, orderRef, status, occurredAt, schemaVersion; không phát full OrderEntity cho mọi subscribers.

~~~java
import java.time.Instant;

public record DeliveryStatusChanged(
    String eventRef,
    String orderRef,
    DeliveryStatus status,
    Instant occurredAt,
    String schemaVersion
) {}
~~~

### 20.1. Đếm body, key, headers riêng

Kafka message key có thể là phone/email; headers có thể mang contact, tenant token hoặc secrets. “Event body chỉ 5 fields” không chứng minh toàn message envelope an toàn.

### 20.2. Schema version và runtime payloads

Một topic có v1 full entity và v2 minimal DTO. Cần event type/version/path-specific metrics; old messages ở DLQ/retention vẫn là copies cần quản trị.

### 20.3. Consumer mapping và optional fields

Producer bỏ field nhưng consumer cần nó cho purpose hợp lệ có thể bị hỏng; phải phối hợp migration/versioning. Nếu một consumer vẫn giữ event archive v1, không tuyên bố all copies minimized.

### 20.4. Idempotency, ordering, replay

Replay old event sau deletion có thể tái tạo contact đã xóa nếu consumer không dùng current tombstones. Đây là lifecycle risk; field count giảm ở new producer không giải quyết historical replay.

## 21. Logs, metrics, traces và error paths

Logging là một **data recipient**. Request DTO có 3 fields nhưng interceptor có thể ghi body và Authorization header, biến observability thành bản sao nhạy cảm.

### 21.1. Baseline attribute inventory

Enumerate event-type names, structured fields, trace attributes/baggage, gateway access logs, ORM bound params, HTTP client wires, exception/error summaries và CI test reports. Không chỉ grep log.info trong source.

### 21.2. Minimize at producer

Diagnostic event thường chỉ cần routeTemplate, statusFamily, durationMs, bounded errorCategory và opaque requestRef. Không cần raw URL/query/body/headers, phone/email, tokens hoặc AI prompts.

~~~json
{
  "eventType": "ORDER_STATUS_LOOKUP",
  "routeTemplate": "/v1/orders/{orderRef}/status",
  "statusFamily": "2xx",
  "durationMs": 24,
  "errorCategory": null,
  "requestRef": "random-opaque-ref"
}
~~~

### 21.3. Sampling không loại sensitive fields

Giảm sample rate 100% xuống 1% là occurrence reduction, **không** phải field identity removed nếu sample vẫn chứa token. Loại raw fields trước sampling.

### 21.4. Audit bắt buộc không mất do minimization

Security audit có thể cần verifiedActorRef/action/resourceRef/decision/timestamp; không sample nó cùng diagnostic traces. Minimize values nhưng giữ completeness và Integrity theo approved audit obligations.

### 21.5. Metric labels tự tạo exposure

Một Prometheus series label customerPhone/orderRef/email làm high-cardinality index có thể liên kết người dùng; dùng bounded dimensions như source_type, environment, boundary, risk_tier và verification_state.

## 22. Cache, exports, backups và retained data copies

Một field đã bị bỏ khỏi response mới vẫn có thể ở browser cache, Redis, CSV export, warehouse, SaaS partner, Kafka DLQ hay backup. Vì vậy, **current field count ở một boundary** và **disposition outcomes cho copies** phải được báo riêng.

### 22.1. Copy ledger theo field

Với sensitive field bị bỏ, data owner cần sourceRef/fieldRef, copyRef/version, recipient, classification, purpose, retentionRuleRef, hold state và expected disposition. Dùng controlled refs, không sao raw values vào ticket.

### 22.2. Historical payloads

Producer v2 không phát rawPhone nhưng Kafka v1 event còn trong retention window. Schema diff pass không xóa old event. Cần policy-defined expiry, restricted access, DLQ handling và replay gates áp current deletion/correction tombstones.

### 22.3. Backup có thể giữ hợp lệ

Backup immutable theo approved recovery schedule hoặc legal hold có thể chưa xóa vật lý; không xóa bừa shared encryption key hoặc vault để cải thiện KPI. Ghi HELD/RETAINED_APPROVED, restore controls và next review.

### 22.4. Revoke link không thu hồi downloaded file

Một recipient đã tải CSV. Việc tắt signed link có thể ngăn tải tiếp nhưng không tự xóa bản bên ngoài. Partner disposition dùng VERIFIED/PENDING/HELD/UNKNOWN với scope/limitations; không cộng vào API field removal.

### 22.5. Không đếm unique field hai lần qua copies

Nếu rawPhone bị bỏ ở REST và Kafka, báo 2 **field–boundary reductions** nếu unit định nghĩa thế, nhưng chỉ 1 logical concept. Không tuyên bố 2 unique personal data fields globally erased.

## 23. Development, testing và synthetic data

Nonproduction không tự Public. Một production snapshot chuyển sang staging, CI, laptop hoặc remote workspace có thể tạo thêm copies của raw data.

### 23.1. Synthetic-by-default

Test dùng fake identifiers, phone/email markers và synthetic tenants. Chặn real email/SMS delivery và credentials production. Schema có thể vẫn có 11 fields nhưng values được tạo mới: **không gọi 11 fields đó đã bị bỏ**, vì unit là field identities chứ không phải real values.

### 23.2. Approved production-like subset

Nếu cần representative dataset, có owner/purpose approval, field minimization, re-identification review, IAM/region/expiry, copy inventory và deletion plan. Lấy 1% production records không tự anonymize.

### 23.3. CI và local artifacts

Browser screenshots, request dumps, test reports, IDE heap dumps, Git history, build caches và cloud-synced Downloads là possible copies. Một test mới không dùng raw body không có nghĩa bản cũ đã biến mất.

### 23.4. Verification

Test developer roles không đọc production, synthetic canaries không xuất vào CI logs, preview environments không dùng production secrets và old artifacts có actual disposition/hold evidence. Source scan bị 403 là Unknown, không là zero raw field exposure.

## 24. Analytics, BI và derived outputs

Một BI report chỉ cần count theo ngày nhưng ETL SELECT * trên customer orders. Có thể tạo aggregate ở source để tránh đưa raw phone/address vào staging và report.

### 24.1. Field identities vs information content

SQL CONCAT(name, phone) AS contactLine giảm hai cột thành một nhưng vẫn mang hai sensitive concepts. Đếm projection columns giảm không đủ: cần transformation lineage, derived sensitivity và content/inference review.

### 24.2. Small-cohort inference

Một count=1 theo vùng rất nhỏ có thể lộ cá nhân dù không còn direct IDs. Output aggregation không tự Public; áp release/suppression/access policy theo use case.

### 24.3. Warehouse và BI copies

Raw staging tables, materialized views, cached reports, CSV exports và shared dashboards có data copies riêng. Phân biệt removal tại BI output với raw data tồn tại trong pipeline.

### 24.4. Integrity của dữ liệu tổng hợp

Bỏ currencyCode, timezone hoặc taxCategory khi business calculation cần có thể làm kết quả sai. Necessary-field completeness và data-quality tests là điều kiện để công nhận minimization.

## 25. AI, RAG, prompts và tool boundaries

### 25.1. Tool outputs tối thiểu

Support bot hỏi trạng thái đơn chỉ cần scoped GetOrderStatus tool, không cần SQL_QUERY_ALL_TABLES. Enforce tenant/record/field authorization ở server tool gateway; prompt instruction không phải security boundary.

### 25.2. RAG context

Một retrieved document chunk chứa support note hoặc address dù yêu cầu chỉ hỏi ETA. Chọn source docs bằng current ACL, retrieve đúng passages, áp field/purpose filters trước model; theo dõi context field identity/recipient.

### 25.3. Index/prompt/provider copies

Embeddings, vector chunks, prompt logs, cached tool outputs và training snapshots là copies có label/retention riêng. Bỏ field khỏi prompt mới không xóa copies cũ hoặc “unlearn” model weights.

### 25.4. Token count khác field count

Giảm 10.000 tokens nhờ rút ngắn một đoạn text không đồng nghĩa bỏ một schema field. Bỏ một credential field chỉ giảm count 1 nhưng risk có thể lớn. Báo byte/token reduction riêng khi cần.

### 25.5. Training-purpose drift

Dataset được phép phục vụ vận hành chưa tự được phép train AI. Count không đổi nhưng purpose và recipient thay; cần governance review và scope riêng.

## 26. Evidence levels cho verified field reduction

Trước khi một field vào numerator verified, evaluator phải xác minh **thay đổi là có chủ đích, hợp mục đích, đúng identity và đã có hiệu lực ở boundary**.

| Level | Bằng chứng | Có thể kết luận |
|---|---|---|
| CLAIMED | Ticket yêu cầu bỏ field | Intent |
| SCHEMA_CHANGED | DTO/OpenAPI không còn property | Declared contract |
| CODE_MERGED | Pull request merged | Code changed |
| DEPLOYED | Release/config đã chạy | Deployment milestone |
| RUNTIME_OBSERVED | Actual response missing field | Tested path only |
| CONTRACT_VERIFIED | Schema allowlist + variants tested | Tested contract coverage |
| QUERY_VERIFIED | Actual DB projection inspected | DB-read boundary |
| SINK_VERIFIED | Gateway/APM/event/export checked | Tested destination |
| COPY_VERIFIED | Per-copy outcome evidence | Known-copy scope |
| PARTIAL/UNKNOWN | Missing path/connector/vendor | Not fully verified |

### 26.1. Positive/negative behavior

Phải kiểm field dư không còn, field bắt buộc vẫn đủ, authorized caller thực hiện được nghiệp vụ, unauthorized tenant/field/export bị deny, mandatory audit không bị drop.

### 26.2. Evidence freshness

Một HTTP success sample v2 hôm qua không chứng minh current rollback v1 hoặc optional error paths an toàn. Ghi deploymentRef, contractVersion, observedPaths, actorProfileRef, verifiedAt và scan coverage.

### 26.3. Missing path không là success

Nếu gateway scanner thiếu permission hoặc GraphQL variants không test, đánh PARTIAL; không cộng verified V nếu metric contract đòi full profile coverage.

### 26.4. Independent review

High-risk field reduction cần data owner/security reviewer khi policy quy định. Developer không tự hạ classification hoặc bỏ required field để count đẹp.

## 27. Monitoring pipeline tính Minimized field count

~~~mermaid
flowchart TD
    A["Trusted field catalog and lineage"] --> C["Baseline field set per boundary"]
    B["Approved purpose/recipient allowlist"] --> D["Required field set"]
    E["Deployed schema version"] --> F["Observed current field set"]
    G["Runtime API/event/log probes"] --> F
    C --> H["Canonical identity reconciliation"]
    D --> H
    F --> H
    H --> I{"Scope and evidence complete?"}
    I -->|No| J["Partial/Unknown finding + owner"]
    I -->|Yes| K["Verified removed, added, excess, retained"]
    K --> L["Versioned metric snapshot"]
    L --> M["Safe aggregate dashboard"]
    J --> M
    K --> N["Regression alerts + remediation"]
~~~

### 27.1. Source health tách khỏi field metric

Scanner lỗi/403 có thể làm current observed fields ít hơn. Giữ planned connectors, scan capability, lastHealthyAt và partial/unknown counts; đừng tính missing results như removed.

### 27.2. Snapshot consistency

Baseline, deployed schema và policy có thể đổi giữa hai reads. Định nghĩa snapshotRef/watermark/cohort, không so current v3 với purpose v1 rồi cộng field differences.

### 27.3. Idempotent ingest

Retry cùng event không tạo thêm facts. Khóa logic theo snapshotRef+boundaryRef+canonicalFieldRef; nếu field có nhiều recipients thì dùng field–boundary–recipient identity theo metric contract.

### 27.4. Evidence tối thiểu

Collector lưu fieldRef, label, presence status, scan state, evidenceRef và time, không copy raw field values để “chứng minh”.

## 28. PostgreSQL: schema cho snapshots, field facts và scan health

DDL minh họa dùng PostgreSQL; production cần tenant-aware keys/FKs, authorization/RLS, event-time logic, versioned policy, indexes, evidence retention và immutable audit.

~~~sql
CREATE TABLE field_minimization_snapshots (
    snapshot_ref           TEXT PRIMARY KEY,
    boundary_ref           TEXT NOT NULL,
    environment_ref        TEXT NOT NULL,
    actor_profile_ref      TEXT NOT NULL,
    purpose_ref            TEXT NOT NULL,
    action_ref             TEXT NOT NULL,
    recipient_ref          TEXT NOT NULL,
    baseline_contract_ref  TEXT NOT NULL,
    current_contract_ref   TEXT NOT NULL,
    metric_policy_ref      TEXT NOT NULL,
    taxonomy_version_ref   TEXT NOT NULL,
    snapshot_at            TIMESTAMPTZ NOT NULL,
    evidence_coverage      TEXT NOT NULL
);

CREATE TABLE field_minimization_facts (
    snapshot_ref           TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    baseline_present       BOOLEAN NOT NULL,
    current_present        BOOLEAN,
    necessary_approved     BOOLEAN,
    source_label_ref       TEXT,
    risk_tier              TEXT NOT NULL,
    change_class           TEXT NOT NULL,
    verification_state     TEXT NOT NULL,
    evidence_ref           TEXT,
    observed_at            TIMESTAMPTZ,
    PRIMARY KEY (snapshot_ref, canonical_field_ref),
    FOREIGN KEY (snapshot_ref)
      REFERENCES field_minimization_snapshots(snapshot_ref)
);

CREATE TABLE field_minimization_source_health (
    snapshot_ref           TEXT NOT NULL,
    source_ref             TEXT NOT NULL,
    expected_capability    TEXT NOT NULL,
    observed_capability    TEXT,
    connector_state        TEXT NOT NULL,
    last_success_at        TIMESTAMPTZ,
    gap_reason             TEXT,
    PRIMARY KEY (snapshot_ref, source_ref)
);

CREATE TABLE field_minimization_findings (
    finding_ref            TEXT PRIMARY KEY,
    snapshot_ref           TEXT NOT NULL,
    canonical_field_ref    TEXT,
    finding_category       TEXT NOT NULL,
    risk_tier              TEXT NOT NULL,
    owner_ref              TEXT,
    state                  TEXT NOT NULL,
    evidence_ref           TEXT,
    detected_at            TIMESTAMPTZ NOT NULL
);
~~~

### 28.1. Unknown được lưu khác false

current_present NULL nghĩa là chưa biết có field hay không; không được tính như field absent. necessary_approved NULL không là unused field.

### 28.2. Unique field per snapshot

Khóa chính ngăn scanner retry double count. Nếu field ở nhiều boundaries hoặc physical copies, phải có snapshots khác hoặc thêm dimension đúng metric unit.

### 28.3. Data from trusted evaluator

Một client không được POST verification_state=VERIFIED để tăng count. Việc chuẩn hóa field identity và evidence phải lấy từ trusted policies/contracts/runtime probes.

### 28.4. Sổ metric cũng có nhãn và retention

Evidence refs, schema paths, tenant compartments, source names có thể tiết lộ kiến trúc và data subjects; RBAC/ABAC, export permission và lifecycle cho fact tables.

## 29. SQL: tính số fields đã giảm có bằng chứng

Truy vấn sau giả định các facts được evaluator chuẩn hóa từ trusted contract/schema/runtime sources. Nó không tự chứng minh raw field đã bị loại, mà **chỉ tổng hợp trạng thái evidence**.

~~~sql
SELECT
    s.boundary_ref,
    s.environment_ref,
    s.purpose_ref,
    s.actor_profile_ref,
    COUNT(*) FILTER (
        WHERE f.baseline_present = TRUE
    ) AS baseline_fields,
    COUNT(*) FILTER (
        WHERE f.current_present = TRUE
    ) AS current_observed_fields,
    COUNT(*) FILTER (
        WHERE f.baseline_present = TRUE
          AND f.current_present = FALSE
          AND f.necessary_approved = FALSE
          AND f.change_class = 'REMOVED_BY_MINIMIZATION'
          AND f.verification_state = 'VERIFIED'
          AND f.evidence_ref IS NOT NULL
    ) AS minimized_fields_verified,
    COUNT(*) FILTER (
        WHERE f.current_present = TRUE
          AND f.necessary_approved = FALSE
    ) AS current_excess_fields,
    COUNT(*) FILTER (
        WHERE f.baseline_present = FALSE
          AND f.current_present = TRUE
    ) AS added_fields,
    COUNT(*) FILTER (
        WHERE f.current_present IS NULL
           OR f.necessary_approved IS NULL
           OR f.verification_state IN ('UNKNOWN','PARTIAL')
    ) AS unresolved_field_facts
FROM field_minimization_snapshots s
JOIN field_minimization_facts f
    ON f.snapshot_ref = s.snapshot_ref
WHERE s.snapshot_ref = :authorized_snapshot_ref
GROUP BY
    s.boundary_ref,
    s.environment_ref,
    s.purpose_ref,
    s.actor_profile_ref;
~~~

### 29.1. Null bảo vệ khỏi false positive

Nếu current_present=NULL vì scanner thiếu quyền, không đưa field đó vào removed numerator. SQL trả current_observed_count ít nhưng unresolved_count tăng, giúp dashboard hiện monitoring gap.

### 29.2. Verified state đến từ evidence

Một booleans/enum được chèn từ client không có authority không thể làm metric tin cậy. Contract checker, deployed schema, runtime probes và policy owner phải tạo state; evaluator giữ provenance và timestamps.

### 29.3. Tenant/data scope

authorized_snapshot_ref phải được service kiểm identity, tenant, actor/role và purpose. DDL minh họa chưa có tenant column; production cần tenant-scoped data model và RLS/ABAC, không coi param binding là quyền.

### 29.4. Unobserved field không tự vắng mặt

Một HTTP test chỉ gửi status path không loại bỏ optional rawPhone trong emergency path. Producer/consumer schema và test coverage phải được đối chiếu trước count verified.

## 30. SQL: tỷ lệ, required completeness và risk tier

Các facts phải được dựng từ **union của baseline, current và required fields**, nếu không necessary fields chưa từng xuất hiện sẽ mất khỏi mẫu số completeness.

~~~sql
WITH by_risk AS (
    SELECT
        risk_tier,
        COUNT(*) FILTER (
            WHERE baseline_present = TRUE
        ) AS baseline_count,
        COUNT(*) FILTER (
            WHERE baseline_present = TRUE
              AND current_present = FALSE
              AND necessary_approved = FALSE
              AND verification_state = 'VERIFIED'
              AND change_class = 'REMOVED_BY_MINIMIZATION'
              AND evidence_ref IS NOT NULL
        ) AS minimized_count,
        COUNT(*) FILTER (
            WHERE current_present = TRUE
              AND necessary_approved = FALSE
        ) AS excess_count,
        COUNT(*) FILTER (
            WHERE necessary_approved = TRUE
        ) AS required_count,
        COUNT(*) FILTER (
            WHERE necessary_approved = TRUE
              AND current_present = TRUE
        ) AS required_retained_count,
        COUNT(*) FILTER (
            WHERE current_present IS NULL
               OR necessary_approved IS NULL
        ) AS unknown_count
    FROM field_minimization_facts
    WHERE snapshot_ref = :authorized_snapshot_ref
    GROUP BY risk_tier
)
SELECT
    risk_tier,
    baseline_count,
    minimized_count,
    excess_count,
    required_count,
    required_retained_count,
    unknown_count,
    ROUND(
        100.0 * minimized_count
        / NULLIF(baseline_count, 0), 2
    ) AS verified_reduction_pct,
    ROUND(
        100.0 * required_retained_count
        / NULLIF(required_count, 0), 2
    ) AS necessary_completeness_pct
FROM by_risk
ORDER BY risk_tier;
~~~

### 30.1. Zero denominator

NULLIF trả SQL NULL khi baseline hoặc required count bằng 0. Dashboard phải hiện N/A và population=0; không dùng COALESCE(...,100) làm KPI xanh giả.

### 30.2. Risk tier Unknown phải được giữ

Một sensitive field chưa nhãn có thể là rủi ro cao. Giữ UNKNOWN risk bucket, owner và review, không tự mặc định LOW chỉ vì thiếu classification.

### 30.3. Necessary completeness là complementary control

Nếu developer bỏ 8 fields nhưng thiếu orderRef bắt buộc, reduction có thể cao nhưng completeness thấp. Phải test actual functional outputs, không chỉ dựa approved flag.

### 30.4. Đổi policy risk weights làm trend không so được

Nếu sau này dùng risk-weighted field score, phải ghi weighting policy/version và rebaseline lịch sử. Không dùng risk scoring làm xác suất thiệt hại hoặc chuẩn pháp lý.

## 31. JSON Schema: khóa field list ở response boundary

Một cách khiến Minimized field count đo được là định nghĩa output schema **đóng** và kiểm actual serialization. Ví dụ JSON Schema 2020-12 cho status view:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/order-status-v2",
  "title": "OrderStatusView",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderRef", "status"],
  "properties": {
    "orderRef": {
      "type": "string",
      "minLength": 8,
      "maxLength": 80
    },
    "status": {
      "type": "string",
      "enum": ["CREATED", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
    },
    "estimatedDeliveryAt": {
      "type": ["string", "null"],
      "format": "date-time"
    }
  }
}
~~~

### 31.1. Tại sao cần additionalProperties false?

Nếu serializer lỡ thêm recipientPhone hoặc internalRiskScore, schema validation phải fail, thay vì coi extra field là vô hại. Tuy nhiên validator/version phải thật sự enforce schema, không chỉ lưu file tài liệu.

### 31.2. Schema pass không chứng minh authorization

Một response có đúng ba fields vẫn có thể thuộc order của tenant khác. Record/tenant/action rights phải được kiểm tại backend; test negative cross-tenant/BOLA độc lập.

### 31.3. Các trạng thái lỗi và optional paths

Schema của success không kiểm 400/403/500 error bodies hoặc response variants. Test full API contract, controller advice, GraphQL/gRPC mapping và gateway instrumentation theo scope.

### 31.4. date-time format phụ thuộc validator

Một số JSON Schema tools coi format là annotation thay vì assertion. Đảm bảo actual tests kiểm time zone/precision và approved business semantics.

### 31.5. Bảo vệ contract registry

Schema field names, paths và risk labels có thể tiết lộ thông tin nội bộ. Truy cập/exports cần scope, retention và approved release process.

## 32. YAML: metric policy và verification contract

YAML bên dưới là **đặc tả minh họa**, không tự được Spring Boot, PostgreSQL, Prometheus hay policy engine thực thi. Cần parser, owner approvals, source adapters, CI gates và runtime evidence.

~~~yaml
metric_id: MINIMIZED_FIELD_COUNT_EXAMPLE
version: 3
approval_state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
lesson: Minimized field count

governance:
  business_purpose_registry_ref: APPROVED_PURPOSES
  classification_registry_ref: TRUSTED_DATA_LABELS
  source_inventory_ref: DATA_ASSET_AND_COPY_INVENTORY
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE
  accountable_data_owner_role: domain_data_owner
  implementation_owner_role: application_owner
  independent_verifier_role: data_security_when_high_risk

population:
  environment: production
  boundary_ref: DELIVERY_STATUS_API_RESPONSE
  action_ref: GET_ORDER_STATUS
  actor_profile_ref: VERIFIED_CUSTOMER
  recipient_ref: AUTHORIZED_CUSTOMER_CLIENT
  unit: canonical_leaf_field_identity
  count_nested_containers: false
  count_array_element_paths_once: true
  compare_exact_versions: true
  baseline_contract_ref: ORDER_STATUS_V1
  current_contract_ref: ORDER_STATUS_V2
  approved_necessary_field_set_ref: ORDER_STATUS_ALLOWED_FIELDS_V2
  identity_mapping_ref: APPROVED_FIELD_LINEAGE
  schema_dynamic_fields: unknown_until_reviewed

numerator:
  eligible: baseline_present
  verified_removed_conditions:
    - current_presence_confirmed_absent
    - approved_minimization_reason
    - unnecessary_for_current_purpose
    - actual_deployed_boundary_verified
    - required_business_fields_still_work
    - current_policy_and_source_label_resolved
  not_verified_when:
    - connector_unreachable
    - only_frontend_hidden
    - field_renamed_without_semantic_removal
    - field_masked_but_counted_as_removed
    - field_null_or_empty_only
    - required_field_broken_or_missing
    - runtime_variant_untested

denominator:
  population: eligible_baseline_field_identities
  zero_denominator: NA
  unknown_and_partial: report_separately
  no_silent_exclusion_on_scanner_failure: true

companion_metrics:
  - current_excess_field_count
  - required_field_completeness
  - newly_added_field_count
  - sensitive_excess_field_count
  - unverified_field_count
  - boundary_scan_health
  - downstream_field_copy_exposure
  - retention_disposition_outcome
  - functional_acceptance_rate

verification:
  schema_contract_tests: required
  runtime_positive_and_negative_tests: required
  tenant_and_record_authorization: required
  error_and_optional_paths: required
  message_header_key_and_dlq_paths: when_applicable
  log_apm_gateway_sources: when_applicable
  approved_copy_and_restore_review: when_applicable
  evidence_store: controlled_metadata_only
  policy_version_and_snapshot_timestamp: required

dashboard:
  aggregate_dimensions:
    - environment
    - boundary_type
    - actor_profile_category
    - sensitivity_tier
    - verification_state
  forbid_raw_field_values_in_metric_labels: true
  export_authorization: separate_from_read
  source_health_heartbeat: required
  incomplete_measurement_status: PARTIAL_OR_UNKNOWN

review_triggers:
  - new_contract_field
  - renamed_or_transformed_sensitive_field
  - runtime_serializer_or_query_changed
  - new_event_consumer_or_vendor
  - new_logging_or_apm_sdk
  - classification_or_purpose_changed
  - deletion_retention_hold_changed
  - restore_or_replay
  - detector_or_connector_unhealthy
~~~

### 32.1. Không lấy policy YAML làm actual measurement

Một field có lý do bỏ trong YAML nhưng output runtime vẫn raw là failure. Evidence nên tới từ deployed schema, content-safe probes và source/sink readback.

### 32.2. Định nghĩa metadata-only

Collector lưu field category, opaque refs, counts, versions, scope và proof; không giữ matched real value. Một opaque evidenceRef không phải bearer URL bỏ qua IAM.

### 32.3. Policy changes cần version/review

Nếu actor profile hoặc necessary field set đổi, số liệu phải được rebaseline hoặc phân loại scope change. Không cố so các % không cùng policy.

## 33. JSON: snapshot evidence để audit field reduction

~~~json
{
  "metricId": "MINIMIZED_FIELD_COUNT_V1",
  "snapshotRef": "snapshot-demo-2026-11-30",
  "boundaryRef": "DELIVERY_STATUS_API_RESPONSE",
  "environment": "production",
  "actorProfileRef": "VERIFIED_CUSTOMER",
  "purposeRef": "VIEW_DELIVERY_STATUS",
  "actionRef": "GET_ORDER_STATUS",
  "baselineContractRef": "ORDER_STATUS_V1",
  "currentContractRef": "ORDER_STATUS_V2",
  "policyVersionRef": "MINIMIZATION_POLICY_V3",
  "fieldIdentityMode": "CANONICAL_LEAF",
  "baselineFieldCount": 11,
  "currentFieldCount": 3,
  "verifiedRemovedFieldCount": 8,
  "currentExcessFieldCount": 0,
  "newlyAddedFieldCount": 0,
  "necessaryFieldCount": 3,
  "necessaryRetainedCount": 3,
  "unresolvedFieldCount": 0,
  "evidenceCoverage": "VERIFIED_FOR_LISTED_API_PATHS",
  "verifiedPaths": [
    "authorized_status_success",
    "unauthorized_status_denied",
    "error_response_schema"
  ],
  "excludedPaths": [],
  "downstreamCopyStatus": "NOT_INCLUDED_IN_THIS_METRIC",
  "snapshotAt": "2026-11-30T10:00:00Z",
  "evidenceRef": "controlled-evidence-opaque-42",
  "limitations": [
    "HISTORICAL_CLIENT_CACHE_NOT_ASSESSED",
    "OLD_EVENT_COPIES_REVIEWED_SEPARATELY"
  ]
}
~~~

### 33.1. Khác biệt giữa 0 excess và no data

0 current excess trong verified paths không đồng nghĩa chưa có raw fields trong old CDN cache, partner hoặc Kafka. Ghi explicit exclusion và copy monitoring links.

### 33.2. Không có raw field values

JSON evidence chỉ có aggregate counts và controlled refs. Không đưa phone, email, payment tokens, SQL bind values hoặc user identifiers vào ticket/metrics.

### 33.3. EvidenceRef có ACL riêng

Nếu cho mọi dashboard viewer truy cập trực tiếp raw evidence URL, monitoring tạo leak mới. Dùng evidence store authorization theo actor/purpose, audit và retention.

## 34. Java: bộ tính Minimized field count có kiểm tra trạng thái

Ví dụ Java 17+ sau nhận **facts được chuẩn hóa từ nguồn tin cậy**. Nó không tự xác minh application hoặc các vendors thực sự đã bỏ raw data; nó chỉ tính các field identities của **một boundary/profile/snapshot nhất quán**.

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

enum PresenceState {
    PRESENT, VERIFIED_ABSENT, UNKNOWN
}

enum VerificationState {
    VERIFIED, PARTIAL, UNVERIFIED
}

record FieldMinimizationFact(
    String canonicalFieldRef,
    boolean baselinePresent,
    PresenceState currentPresence,
    Boolean necessaryForPurpose,
    boolean approvedMinimizationReason,
    VerificationState verification,
    String evidenceRef
) {}

record MinimizedFieldSummary(
    long baselineFields,
    long currentObservedFields,
    long verifiedMinimizedFields,
    long currentExcessFields,
    long newlyAddedFields,
    long necessaryFields,
    long necessaryRetainedFields,
    long unresolvedFieldFacts,
    OptionalDouble verifiedReductionRatio,
    OptionalDouble necessaryCompletenessRatio
) {}

public final class MinimizedFieldCountCalculator {

    public MinimizedFieldSummary summarize(
        List<FieldMinimizationFact> facts
    ) {
        Objects.requireNonNull(facts, "facts");
        Set<String> uniqueRefs = new HashSet<>();

        long baseline = 0;
        long current = 0;
        long removed = 0;
        long excess = 0;
        long added = 0;
        long needed = 0;
        long retained = 0;
        long unresolved = 0;

        for (FieldMinimizationFact fact : facts) {
            if (fact == null
                || fact.canonicalFieldRef() == null
                || fact.canonicalFieldRef().isBlank()
                || fact.currentPresence() == null
                || fact.verification() == null) {
                throw new IllegalArgumentException("INVALID_FACT");
            }
            if (!uniqueRefs.add(fact.canonicalFieldRef())) {
                throw new IllegalArgumentException("DUPLICATE_FIELD");
            }

            boolean present =
                fact.currentPresence() == PresenceState.PRESENT;
            boolean absent =
                fact.currentPresence() == PresenceState.VERIFIED_ABSENT;
            boolean unnecessary =
                Boolean.FALSE.equals(fact.necessaryForPurpose());
            boolean necessary =
                Boolean.TRUE.equals(fact.necessaryForPurpose());

            if (fact.baselinePresent()) baseline++;
            if (present) current++;
            if (present && !fact.baselinePresent()) added++;
            if (present && unnecessary) excess++;

            if (necessary) {
                needed++;
                if (present) retained++;
            }

            if (fact.currentPresence() == PresenceState.UNKNOWN
                || fact.necessaryForPurpose() == null
                || fact.verification() != VerificationState.VERIFIED) {
                unresolved++;
            }

            if (fact.baselinePresent()
                && absent
                && unnecessary
                && fact.approvedMinimizationReason()
                && fact.verification() == VerificationState.VERIFIED
                && fact.evidenceRef() != null
                && !fact.evidenceRef().isBlank()) {
                removed++;
            }
        }

        return new MinimizedFieldSummary(
            baseline,
            current,
            removed,
            excess,
            added,
            needed,
            retained,
            unresolved,
            baseline == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of((double) removed / baseline),
            needed == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of((double) retained / needed)
        );
    }
}
~~~

### 34.1. Current presence và verification là hai quyết định

VERIFIED_ABSENT biểu thị đã xác minh vắng field **trong scope**, nhưng nếu verification overall còn PARTIAL thì không cộng vào minimized count. Không suy absent chỉ vì sample JSON thiếu optional field.

### 34.2. Không tin dữ liệu do client tự khai

Record với verification=VERIFIED phải được backend dựng từ approved policy, data owner, contract/deployment, runtime probes và evidence store, không nhận nguyên giá trị do HTTP caller POST.

### 34.3. Unresolved là vùng thiếu bằng chứng

Unknown presence, unapproved necessity hoặc partial verification không được tính removed. Báo reason breakdown; không kết luận tất cả unresolved đều excess.

### 34.4. Duplicate fieldRef phải cảnh báo

Ném lỗi DUPLICATE_FIELD để phát hiện scanner retry hoặc canonical mapping lỗi. Không im lặng đếm hai lần; repair identity scheme và ingest checkpoint.

### 34.5. Áp dụng theo cohort

Hàm chỉ tính một snapshot/boundary/actor/purpose. Muốn cộng nhiều boundaries, định nghĩa unit field–boundary và risk reporting; không gọi tổng là unique global fields.

## 35. JUnit: kiểm bất biến số đo và negative cases

Các tests dùng fieldRefs synthetic, không có production PII. Giả định enums/records ở mục 34 đã được khai trong test module Java tương ứng.

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class MinimizedFieldCountCalculatorTest {
    private final MinimizedFieldCountCalculator calculator =
        new MinimizedFieldCountCalculator();

    private FieldMinimizationFact f(
        String ref,
        boolean baseline,
        PresenceState presence,
        Boolean necessary,
        boolean approved,
        VerificationState verified,
        String evidence
    ) {
        return new FieldMinimizationFact(
            ref, baseline, presence, necessary,
            approved, verified, evidence
        );
    }

    @Test
    void countsOnlyApprovedVerifiedRemovedFields() {
        var facts = List.of(
            f("status", true, PresenceState.PRESENT,
              true, false, VerificationState.VERIFIED, "ev-1"),
            f("eta", true, PresenceState.PRESENT,
              true, false, VerificationState.VERIFIED, "ev-2"),
            f("rawPhone", true, PresenceState.VERIFIED_ABSENT,
              false, true, VerificationState.VERIFIED, "ev-3"),
            f("unknownPath", true, PresenceState.UNKNOWN,
              false, true, VerificationState.PARTIAL, null)
        );

        MinimizedFieldSummary result =
            calculator.summarize(facts);

        assertEquals(4, result.baselineFields());
        assertEquals(2, result.currentObservedFields());
        assertEquals(1, result.verifiedMinimizedFields());
        assertEquals(1, result.unresolvedFieldFacts());
        assertEquals(2, result.necessaryRetainedFields());
        assertEquals(0.25,
            result.verifiedReductionRatio().orElseThrow(), 1e-9);
    }

    @Test
    void losingRequiredStatusIsNotValidMinimization() {
        var result = calculator.summarize(List.of(
            f("status", true, PresenceState.VERIFIED_ABSENT,
              true, true, VerificationState.VERIFIED, "ev-4")
        ));
        assertEquals(0, result.verifiedMinimizedFields());
        assertEquals(0, result.necessaryRetainedFields());
        assertEquals(0.0,
            result.necessaryCompletenessRatio().orElseThrow(), 1e-9);
    }

    @Test
    void unknownDoesNotCountAsRemoved() {
        var result = calculator.summarize(List.of(
            f("maybePhone", true, PresenceState.UNKNOWN,
              null, true, VerificationState.PARTIAL, null)
        ));
        assertEquals(0, result.verifiedMinimizedFields());
        assertEquals(1, result.unresolvedFieldFacts());
    }

    @Test
    void zeroBaselineIsNA() {
        var result = calculator.summarize(List.of());
        assertTrue(result.verifiedReductionRatio().isEmpty());
        assertTrue(result.necessaryCompletenessRatio().isEmpty());
    }

    @Test
    void duplicateIdentityIsRejected() {
        var fact = f("status", true, PresenceState.PRESENT,
            true, false, VerificationState.VERIFIED, "ev-5");
        assertThrows(IllegalArgumentException.class,
            () -> calculator.summarize(List.of(fact, fact)));
    }
}
~~~

### 35.1. Unit tests không chứng minh deployment thực

Một calculator pass chưa có nghĩa field thật đã bị bỏ khỏi gateway/APM/event. Test fact producer, source schema version, runtime HTTP/SQL paths và sink capture riêng.

### 35.2. Bổ sung edge tests

Alias rename, nested field, array item path, dynamic map, optional variant, error response, new required field, 403 connector, duplicate snapshot và rolled-back serializer phải có tests riêng.

### 35.3. Không bỏ positive tests

Khi developer bỏ quá nhiều fields khiến authorized feature lỗi, verified reduction phải bị chặn bởi necessary-field completeness và end-to-end business tests.

## 36. Prometheus và PromQL: publish aggregate counts

Một exporter phát **snapshot gauges** đã tính từ cùng snapshotRef, **không** đưa fieldRef, customerRef, ticketRef, raw object path hay phone/email vào metric labels.

~~~text
minimization_baseline_fields{environment="production",boundary_type="api_response",risk_tier="all"} 11
minimization_current_fields{environment="production",boundary_type="api_response",risk_tier="all"} 3
minimization_verified_removed_fields{environment="production",boundary_type="api_response",risk_tier="all"} 8
minimization_current_excess_fields{environment="production",boundary_type="api_response",risk_tier="all"} 0
minimization_unresolved_fields{environment="production",boundary_type="api_response",risk_tier="all"} 0
minimization_snapshot_timestamp_seconds{environment="production",boundary_type="api_response"} 1796032800
minimization_source_health{environment="production",source_type="api_contract",state="complete"} 1
~~~

### 36.1. Verified reduction ratio

~~~promql
sum by (environment, boundary_type) (
  minimization_verified_removed_fields{risk_tier="all"}
)
/
sum by (environment, boundary_type) (
  minimization_baseline_fields{risk_tier="all"}
)
~~~

Kết quả là tỷ lệ 0..1, có thể nhân 100 trong dashboard. Không cộng series risk_tier=all với series per risk tier vì double count.

### 36.2. Excess fields theo boundary

~~~promql
sum by (environment, boundary_type) (
  minimization_current_excess_fields{risk_tier="all"}
)
~~~

### 36.3. Snapshot age để tránh false green

~~~promql
time()
-
minimization_snapshot_timestamp_seconds{
  environment="production",
  boundary_type="api_response"
}
~~~

Ngưỡng alert phụ thuộc approved monitoring freshness objective; không có 5 phút hoặc 24 giờ mặc định cho mọi source.

### 36.4. Gauge không phải monotonic counter

Verified removed có thể giảm khi schema rollback, field reintroduced hoặc policy population đổi. Không dùng increase() hoặc rate() như với counter để suy fields removed mỗi giây. Nếu muốn flow rate, thêm event counter idempotent theo verified remediation episodes và báo khác tên.

### 36.5. Zero/missing denominator

Baseline=0 tạo tỷ lệ undefined/N/A; source không có metrics do outage cũng không được gọi là 0 excess. Export heartbeat, planned source health và Unknown coverage song song.

### 36.6. Cardinality và privacy

Các dimension bounded: environment, boundary_type, risk_tier, verification_state. Không dùng field name, phone, orderRef, requestRef, tenant IDs ở high-cardinality timeseries. Authorized catalog drill-down có access/retention riêng.

## 37. Risk-weighted count và sensitive residual fields

Một field trong count cơ bản có trọng số 1, nhưng rủi ro không giống nhau. Có thể báo distribution theo classification tier hoặc chỉ số weighted **bổ sung**, không thay Minimized field count tuyệt đối.

### 37.1. Ví dụ một population khác

| Tier minh họa | Baseline fields | Verified removed | Current excess |
|---|---:|---:|---:|
| Public/Low | 8 | 6 | 1 |
| Internal | 5 | 3 | 0 |
| Confidential | 4 | 3 | 1 |
| Restricted | 2 | 1 | 1 |
| Unknown | 3 | 0 | 2 |
| **Tổng** | **22** | **13** | **5** |

Reduction=13/22≈59,09%, nhưng còn **1 Restricted và 2 Unknown excess fields** nên không thể kết luận rủi ro thấp.

### 37.2. Công thức trọng số có governance

Với \(w_f>0\) được phê duyệt theo taxonomy và risk context:

\[
R_{\mathrm{weighted}}=
\frac{\sum_{f\in V}w_f}{\sum_{f\in B}w_f}.
\]

Tỷ lệ này chỉ có nghĩa khi weights/tiers và snapshot cùng policy version, không loại Unknown âm thầm.

### 37.3. Không coi score là financial loss

Risk weight phục vụ ưu tiên nội bộ; không phải xác suất thiệt hại, nghĩa vụ pháp lý hay ngưỡng compliance. Báo raw counts, tier-specific findings, uncertain labels và effective access riêng.

### 37.4. High sensitivity không có nghĩa field luôn thừa

Một Restricted payment reference có thể cần cho reconciliation trong action được phê duyệt. Không xóa chỉ vì risk cao nếu tác vụ cần; dùng field-level authorization, masking/tokenization và scope.

## 38. SLI/SLO và cảnh báo vận hành

SLI là phép đo, SLO là mục tiêu do owner phê duyệt, alert là điều kiện tạo hành động. Một metric giảm fields phải đi cùng companion metrics để tránh phá functionality.

### 38.1. Bộ SLI đề xuất

- Verified minimized field count theo boundary, profile và schema version.
- Current excess field count, high-risk excess count.
- Newly added/unreviewed field count.
- Necessary-field completeness và business success rate.
- Unverified/Unknown/partial field facts.
- Contract-vs-runtime field drift.
- Detector/connector health và last snapshot age.
- API/event/log downstream copy coverage.
- Historical retained copies với pending/held/unknown outcomes.
- Remediation reopens, regression age và risk-tier time-to-fix.

### 38.2. Trigger theo rủi ro

| Alert | Tình huống | Hành động |
|---|---|---|
| HIGH_RISK_EXCESS | Restricted field ngoài allowlist | Triage/incident review |
| FIELD_REINTRODUCED | Field bị bỏ nay lại xuất hiện | Reopen, check rollback |
| UNREVIEWED_NEW_FIELD | Schema thêm field unknown purpose | Data owner review |
| REQUIRED_FIELD_MISSING | Completeness giảm | Stop rollout, fix functionality |
| CONTRACT_RUNTIME_DRIFT | Serializer trả extra field | Contract/endpoint investigation |
| CONNECTOR_UNREACHABLE | 403, timeout, partial scan | Unknown coverage owner |
| RAW_LOG_CAPTURE | Canary trong gateway/APM | Remediate log pipeline |
| NEW_RECIPIENT | Vendor/consumer mới | Sharing approval |
| COPY_DISPOSITION_PENDING | Old export/DLQ còn | Lifecycle follow-up |
| SNAPSHOT_STALE | Monitoring không cập nhật | Observability incident |

### 38.3. SLO không chỉ là “giảm 30% fields”

Một API vốn đã minimal có thể giảm 0 fields mà hoàn toàn đáp ứng purpose. Mục tiêu tốt hơn có thể là **0 unapproved Restricted fields trên verified paths**, full required fields retained, all new schema fields reviewed và no observability blind spots theo risk SLO.

### 38.4. Alert metadata-only

Không đưa raw token/PII hoặc full object path có khách hàng vào ticket/Slack. Dùng bounded category, boundaryRef, riskTier, ownerRoleRef và controlled evidenceRef.

### 38.5. Incident priority floor

Một field credential xuất hiện trong public endpoint là incident candidate dù overall reduction ratio 90%. Risk-based alert độc lập count.

## 39. Trend, attribution và so sánh công bằng

Một biểu đồ count theo tuần dễ hiểu sai khi feature đổi scope, detector nâng version hoặc API traffic mix thay.

### 39.1. Cohort identity

So cùng endpoint/action/actor/purpose, boundary, schema, environment và policy snapshot. Khi population khác, báo change of scope thay vì vẽ trực tiếp trên cùng đường.

### 39.2. Added vs removed

Một baseline 11 fields, current 7 nhưng v2 có 2 new approved fields: raw count chênh 4 **không** bằng số baseline fields removed. Đúng: removed may be 6, added=2, net=-4. Cần map sets B\C và C\B.

### 39.3. Rename không là removal

Nếu rawPhone đổi thành contactNumber, semantic field vẫn tồn tại; report renamed/transformed, không cộng verifiedRemoved. Nếu output đổi từ phone sang irreversible purpose-specific aggregate, cần transformation evidence.

### 39.4. Coverage expansion

Scanner mới phát hiện dynamic field previously unknown, current excess count tăng nhưng governance coverage tốt hơn. Trend hiển thị observed scope delta và sensitivity, không đổ lỗi đơn giản cho developer.

### 39.5. Shifting traffic mix

Nếu nhiều requests đi vào endpoint minimal hơn, average observed fields/response giảm ngay cả khi schema của từng endpoint không đổi. Phân biệt traffic-weighted occurrence metric với schema-level minimized field identities.

### 39.6. Reclassification drift

Một field từng Internal được xác minh Restricted sau incident làm risk tier metrics thay dù count giữ nguyên. Ghi taxonomy version và current label provenance, không so như cùng thang.

## 40. Sampling, detection accuracy và blind spots

Một evaluator thường không thể xem mọi production payload. Sampling có thể hữu ích nhưng phải nêu phạm vi và confidence.

### 40.1. Schema declaration khác actual runtime

OpenAPI không có recipientPhone nhưng serializer, exception handler hoặc GraphQL nested resolver còn trả rawPhone. Dùng contract tests + synthetic runtime probes theo variants, không dựa một nguồn.

### 40.2. Chỉ một sample không đủ

Optional fields, per-role data, errors, pagination, feature flags và canary deployment có thể tạo shapes khác. Nếu không kiểm, status PARTIAL và unresolved count phù hợp hơn VERIFIED_ABSENT.

### 40.3. False positives/false negatives

Detector thấy field name phone trong một empty debug property có thể đo nhầm, hoặc bỏ qua encoded free text chứa credentials. Đo precision/recall trên synthetic/approved gold set, kết hợp source lineage và owner review.

### 40.4. Confidentiality, Integrity và Availability

Minimization giảm exposure C nhưng không được làm sai I (ví dụ mất currencyCode khi tính money) hay A (xóa backups/chặn recovery). Testing cần xem đủ C/I/A và applicable obligations.

### 40.5. Provenance và data owner

Một ML suggestion confidence=0.98 không tự là classification đúng; manual label cũng có thể stale. Approved purpose và source field lineage là điều kiện kiểm necessity, không tin field label do client gửi.

### 40.6. Scanner health là điều kiện dùng count

HTTP 200 trả trang đầu nhưng pagination token bỏ, 403 từ SaaS, unsupported encrypted attachment và object version không quét phải được báo coverage gap, không “0 excess”.

## 41. Threat model và anti-gaming của metric

| Rủi ro | Cách nó tạo count đẹp giả | Control |
|---|---|---|
| Frontend-only hide | Visible field giảm, JSON raw vẫn còn | Backend DTO/network tests |
| Null replacement | Value rỗng nhưng key còn | Schema-level presence |
| Rename raw field | Diff báo removed+added | Canonical lineage |
| Concatenate fields | 2 columns → 1 string chứa cả hai | Semantic/content inspection |
| SELECT * then filter | Response minimal, DB reads dư | Per-boundary metrics |
| Unhealthy scanner | Current count thấp do data missing | Source health and Unknown |
| Broken endpoint | Response rỗng/error | Positive functionality tests |
| Incomplete actor coverage | Hidden raw only on selected role | Role/profile test matrix |
| Extra event header/key | Body clean, envelope leaks | Full envelope tests |
| Old event/DLQ | New schema clean, history còn | Copy inventory/retention |
| Tokenization as removal | Raw → reversible token | Separate representation metric |
| Hash as anonymous | Linkability còn | Reidentification risk review |
| New approved field | Net count tăng | Purpose rebaseline |
| Zero baseline | 0/0 thành 100% | N/A |
| Risk-tier Unknown dropped | High-risk residual bị giấu | Unknown bucket |
| False label Public | Sensitive field bị hạ để pass | Trusted owner/QA |
| Dynamic Map | Fields không enumerated | Strict schema/scan coverage |
| Cross-tenant API | Minimal fields nhưng sai record | BOLA/ABAC tests |
| CI fixture raw | Production status clean, test leak | Test-data copy checks |
| Raw metric labels | Monitoring tạo PII index | Low-cardinality allowlist |
| Snapshot scope change | Trends không comparable | Contract/version metadata |

### 41.1. Code review phải đánh necessity

Câu “bỏ 8 fields” phải được giải thích bởi approved purpose và required-field profile. Nếu chỉ để đạt tỷ lệ, team có thể loại field cần cho giao hàng và gây Integrity/Availability harms.

### 41.2. Kết hợp multiple metrics

Đo removal count, current excess, sensitive residual, required completeness, field-copy exposure, detector health và remediation evidence. Một số riêng lẻ không đủ để kết luận compliance.

## 42. Case study: cải tiến tính năng xem trạng thái giao hàng

### 42.1. Bối cảnh và mục đích

Một hệ thống giả lập có Order Service (Spring Boot), PostgreSQL, Redis, Kafka, warehouse, CRM đối tác, API gateway/APM, backup vault, CI và RAG support bot. Product chỉ muốn **khách xem tiến độ giao**, trong khi một luồng courier-task riêng cần contact theo nhiệm vụ và một payment workflow cần đối soát. Team phải tối thiểu hóa **khách hàng xem status**, không xóa toàn bộ contact phục vụ các purpose được phê duyệt khác.

### 42.2. Response v1 có 12 fields

| Field v1 | Status purpose cần? | Nhãn minh họa |
|---|---|---|
| orderRef | Có | Linkable/Internal |
| deliveryStatus | Có | Internal |
| estimatedDeliveryAt | Có | Internal |
| recipientName | Không | Confidential |
| recipientPhone | Không | Confidential |
| shippingAddress | Không | Confidential |
| customerEmail | Không | Confidential |
| customerRef | Không | Linkable/Internal |
| paymentCredentialRef | Không | Restricted |
| supportNote | Không | Unknown/free text |
| internalRiskScore | Không | Restricted/derived |
| rawPartnerMetadata | Không | Unknown |

**Baseline \(B\)** có 12 canonical leaf identities. Data owner chấp thuận **necessary fields \(N\)** cho v2 gồm orderRef, deliveryStatus, estimatedDeliveryAt và một trường mới deliveryWindow (dạng derived, được duyệt để phục vụ ETA UI).

### 42.3. Current v2 có 4 fields

~~~json
{
  "orderRef": "ORDER_FAKE_123456",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryAt": "2026-11-30T12:00:00Z",
  "deliveryWindow": "AFTERNOON"
}
~~~

Trong đúng API status boundary và actor profile đã test:

- **Baseline fields = 12.**
- **Current fields = 4.**
- **Verified baseline removed = 9** (tất cả field không cần trong v1).
- **New approved field = 1** (deliveryWindow).
- **Retained necessary old fields = 3.**
- **Current excess = 0**.
- **Necessary current completeness = 4/4**.
- **Reduction trên baseline = 9/12 = 75%.**
- **Net field-count difference = 12 − 4 = 8**, **khác verified removed count = 9** vì có một field mới.

Điểm phân biệt removed=9 so net decrease=8 là bài toán field identity quan trọng: nếu dashboard báo “8 fields eliminated” dựa thuần trên chênh tổng count, nó đánh mất thông tin một field mới được thêm hợp lệ.

### 42.4. Những boundary khác chưa chắc đạt

| Boundary | Phát hiện sau sửa DTO | Trạng thái |
|---|---|---|
| Customer API response | v2 trả 4 approved fields | VERIFIED trong tested paths |
| DB query | Repository vẫn SELECT * | NOT_MINIMIZED at DB read |
| Delivery event | Producer phát full entity v1 | NOT_MINIMIZED |
| API gateway | Traces còn raw URL query | PARTIAL/REMEDIATION |
| Redis | Old cached response có rawPhone | Copy disposition pending |
| Partner CRM | Đã tải CSV cũ | External copy unknown |
| Backup | Immutable version đang retention | HELD/RETAINED_APPROVED |
| RAG support | Old chunks chứa supportNote | Reindex/ACL review |
| CI fixtures | Synthetic v2 payload | TEST_DATA_CONTROL verified in scope |

Do đó câu chính xác là **9 baseline fields được loại khỏi customer v2 API response theo paths đã xác minh**, không phải 9 sensitive fields đã mất khỏi mọi storage.

### 42.5. Root cause và remediation tasks

1. Tạo output DTO allowlist thay vì serialize entity.
2. Dùng SQL projection 3 source fields + deliveryWindow calculation hợp lệ.
3. Kiểm server-side tenant/record/field rights ở status endpoint.
4. Tách minimal DeliveryStatusChanged event và cập nhật consumers.
5. Dừng raw query/body/header logging ở API gateway/APM/ORM.
6. Invalidate cached v1 entries theo scope, không xóa bừa cache tenant khác.
7. Tạo copy ledger cho old event/DLQ, warehouse, vendor export, backups và RAG.
8. Retention/hold/restore gates với actual per-copy outcomes.
9. Thêm schema diff, positive/negative tests và synthetic leak canaries vào CI.
10. Giám sát regression và report fields added/removed/excess/unobserved.

### 42.6. Một thay đổi nhỏ có thể làm metric rơi

Sau rollout, một SDK serialization mới vô tình trả recipientPhone trong support error object. Current excess=1 trên error profile; regression alert phải mở finding dù success status response vẫn còn 4 fields. Nếu chỉ đo happy paths, dashboard 75% có thể che leak.

### 42.7. Thông điệp dành cho lãnh đạo

“Status API v2 có 9/12 baseline fields được loại bằng policy-approved mapping, giữ đủ 4/4 fields cần theo feature hiện tại và không có excess fields trên các paths được kiểm. **Các boundary DB, event, logs và copies có backlog riêng**, trong đó provider copy còn Unknown và backup đang theo approved retention. Không có tuyên bố universal data deletion.”

## 43. Runbook: một field nhạy cảm xuất hiện trở lại

### 43.1. Dấu hiệu

Schema scanner hoặc synthetic canary phát hiện rawPhone xuất hiện trong API v3, một event key hoặc log field sau deployment, dù Minimized field count trước đó Verified.

### 43.2. Các bước xử lý

1. **Xác thực metric contract**: boundaryRef, action, purpose, actor, environment, baseline/current refs, detectionAt và policy version.
2. **Xem monitoring health**: source health, last scan, versions, optional/error path coverage; tránh kết luận sai khi scanner/parser lỗi.
3. **Kiểm classification và necessity**: fieldRef canonical, source label, approved purpose, new functionality hay unauthorized addition.
4. **Đánh giá exposure**: field có raw sensitive data, public link, external recipient hay active credential không? Escalate incident khi policy yêu cầu, không chờ dashboard review.
5. **Contain theo quyền**: block egress/rollback/disable unsafe exporter, apply scoped field authorization. Không xóa destructive dữ liệu/backup tùy tiện.
6. **Mở remediation finding**: sourceFieldRef, boundary, affected versions/consumers, severity, owner, expected outcome và evidenceRef an toàn.
7. **Truy nguyên root cause**: new serializer, DTO regression, SELECT *, event schema, GraphQL selection, APM SDK config hoặc policy label drift.
8. **Sửa đúng lớp**: projection/allowlist/server authorization/query/log schema; tránh CSS-only masking.
9. **Kiểm lịch sử copies**: cache, gateway, logs, event topics/DLQ, warehouse, SaaS, CI artifacts, backups; xác minh membership/hold trước action.
10. **Positive + negative tests**: approved fields đúng, denied actor không nhận raw, synthetic canaries vắng ở tested sinks, mandatory audit không mất.
11. **Deploy kiểm soát**: versioned change/rollback gates và runtime readback.
12. **Independent verify khi applicable**: evidence đạt end-state theo scope, không chỉ merge PR.
13. **Recalculate metric**: removed/current excess/added, report partial/unknown sources.
14. **Theo dõi tái phát**: new schema changes, SDK updates, copy replay, restore và external recipient drift.

### 43.3. Không gắn raw value vào ticket

Finding chỉ cần fieldCategory, sourceRef, observed path/method, version và controlledEvidenceRef. Không gửi real phone/secret/token trong Slack/Jira/dashboard hoặc mẫu log.

### 43.4. Containment khác root-cause remediation

Chặn public link có thể ngăn download mới, nhưng downloaded CSV vẫn có thể tồn tại ở recipient. Source fix dừng việc phát raw ở API mới, old logs/DLQ/caches cần xử lý khác. Từng action có outcome riêng.

### 43.5. Khả năng quan sát không phải tuyệt đối

Một scanner chỉ có metadata mode không thể xác nhận nội dung encrypted ZIP hoặc external vendor copy. Báo limitations và owner/nextAction, không suy không có dữ liệu từ “không thấy field”.

## 44. Ma trận kiểm thử Minimized field count

| Case | Kỳ vọng |
|---|---|
| Baseline 11, current 3, bỏ 8 hợp lệ | Verified count=8 |
| Baseline 12, current 4 có 1 new | Removed=9, added=1, net=-8 |
| No baseline | Current excess báo được; removal N/A |
| Empty baseline and current | Ratio N/A |
| Missing required status field | Không cộng thành valid minimization |
| Field absent do HTTP 500 | Positive business test fail |
| Optional field không xuất trong 1 sample | Không auto verified absent |
| Field có trong GraphQL alternate resolver | Current excess |
| Field trong HTTP error response | Exposure finding |
| CSS hide rawPhone | API removed=0 |
| JSON rawPhone:null | Field identity vẫn present |
| Empty string thay raw value | Không là field removal |
| RawPhone đổi tên mobile | Semantic removal=0 |
| SQL alias contact_number | Canonical field mapping |
| Two fields gộp contactSummary | Semantic data still present |
| Masked phone thay raw | Representation metric riêng |
| Hash email còn linkable | Không gọi anonymized |
| Token lookup công khai | Access/linkability finding |
| Only encrypted field | Không tự minimized |
| New field được business duyệt | New addition/rebaseline |
| New field không có purpose | Current excess hoặc review |
| Dynamic map arbitrary keys | Unknown paths, strict contract |
| JSON nested phone | Leaf path detection |
| packages[] rỗng | Schema field vẫn có |
| Protobuf rename cùng field number | Identity preserved |
| Role support READ_MASKED | Không raw export |
| Actor tenant A đọc order tenant B | Deny, dù DTO minimal |
| API response 3 nhưng DB SELECT * | Output verified, DB not |
| SQL projection thiếu tenant predicate | Access finding |
| SQL concat(name,phone) | Not semantic removal |
| Unit schema vs occurrences lẫn nhau | Metric contract violation |
| 1 field in 1M records | Identity count=1 |
| 1 field in 5 copies | Copy-edge count=5 |
| Event schema v2 minimal, v1 DLQ còn | Historical copy pending |
| Kafka header chứa phone | Message envelope excess |
| Kafka key chứa email | Key privacy finding |
| Cache key cross-tenant | Auth/cache isolation fail |
| Browser cache v1 raw | Historical copy scope |
| Export CSV raw đã tải bởi partner | Recipient disposition open |
| Backup old snapshot held | HELD/restore gate, not erased |
| Restore resurrects deleted raw | Lifecycle fail |
| API logs clean, APM raw body | Log boundary not minimized |
| Trace baggage chứa customer email | Forbidden attribute |
| Prometheus label chứa customerRef | Telemetry privacy fail |
| CI uses production dump | Test data governance finding |
| Synthetic test phone triggers real SMS | Egress safety failure |
| RAG chunk loses source ACL | Retrieval policy fail |
| Model prompt newly excludes phone | Provider copies separately tracked |
| Hashing test data only | Data transformation, not field removal |
| Classifier Unknown defaults Public | Governance fail |
| Scanner 403 current count drops | Unknown, no verified removal |
| Scanner returns first paginated page | Partial, not full |
| Runtime exporter missing series | No data/health alert |
| Zero denominator shown 100% | Wrong dashboard |
| Risk tier Unknown excluded | False improved percentage |
| Field identity duplicated by retries | Ingest/data-quality fail |
| Baseline and current different purpose | Noncomparable |
| Schema changed but policy not versioned | Review/rebaseline |
| Production rollback reintroduces field | Recurrence alert |
| Approved feature adds one field | Added count/rebaseline |
| Copy ledger has unknown external copies | No universal deletion claim |
| Deletion API accepted only | PENDING, not Verified |
| Active hold | No destructive disposition |
| Required audit field mistakenly removed | Integrity/audit failure |
| Source query minimized, logs still raw | Per-boundary distinction |
| Field removed in UI only | No backend minimization |
| Negative auth test 403 | Context-specific proof only |
| New vendor recipient | Sharing/purpose review |
| One Restricted excess while 95% reduction | Risk escalation independent of % |
| CI code test pass but deployed API differs | Runtime verification fails |
| EvidenceRef public bearer URL | Evidence access violation |
| High-risk verifier same executor when SoD required | Review gate fail |
| All sources scanned but accuracy untested | Quality uncertainty |
| New API schema variant never observed | Partial coverage |
| Log matched secret posted into ticket | Incident and evidence leak |
| External copy unknown after revoked link | Follow-up retained |

### 44.1. Không test một ranh giới rồi tuyên bố hệ thống

Ma trận chỉ áp dụng khi có actual source/recipient scope. Backend JSON test không thay broker/backup/vendor verification. Trên mỗi test, ghi environment, source version, actor/purpose và coverage limitation.

### 44.2. Test use-case hợp lệ

Nếu output không còn rawPhone cho khách nhưng courier đúng nhiệm vụ không thể liên lạc, team cần kiểm lại required profile theo task chứ không cấp raw cho status endpoint chung.

### 44.3. Test failure evidence phải an toàn

Không attach real request/response chứa PII vào CI report. Sử dụng synthetic canaries, bounded error category và controlled evidence links.

## 45. Developer và data owner: các câu hỏi review

### 45.1. Trước khi loại field

- Field phục vụ business purpose nào và có source/owner nào?
- Dữ liệu là raw, derived, masked hay tokenized?
- Field có bắt buộc cho actor/action/recipient cụ thể?
- Có thuộc Integrity/Availability critical path không?
- Source label, retention, legal hold và recipient obligations nào?
- Field có xuất trong DB query, API, event, log, export, AI context và test datasets?
- Baseline/current contract version có chính xác không?
- Có alias/flatten/dynamic map khiến field tưởng bị bỏ nhưng thực còn?

### 45.2. Sau khi sửa

- Actual deployed payload có đúng allowlist trên success/error/optional paths?
- Backend có query projection và server authorization?
- New fields được approval hay là excess?
- Required fields, legitimate user workflows và mandatory audit còn hoạt động?
- Source, gateway, broker, APM, warehouse, external vendor có data copies cần xử lý?
- Có backward-compatible old clients/events giữ raw fields?
- Fields bị bỏ có trusted evidence, reviewer và timestamp?
- Scanner/connector healthy, snapshot complete và no skipped pagination?
- Điều gì sẽ trigger re-verification khi schema/recipient/policy đổi?

### 45.3. Khi báo cáo

- Metric unit là schema field, occurrence hay field–copy edge?
- Count là verified removed hay net decrease?
- Denominator, baselineRef, currentRef và scope là gì?
- Sensitive residual/Unknown nằm ở đâu?
- Có copy outcomes Verified/Pending/Held/Unknown không?
- Zero denominator hoặc missing data có bị xử lý N/A?
- Business functionality/tenant authorization đã được test chưa?
- Dashboard có thể mở raw identity/credentials qua export không?

## 46. Bài tập tình huống có hướng giải

### A. Field count giảm khi API lỗi

**Đề:** Baseline có 10 fields; sau deploy response HTTP 500 chỉ có message và traceRef. Dashboard báo giảm 8 fields.

**Hướng giải:** Không công nhận Verified minimization do business functionality fail và response không cùng success profile. Tách error-path contract; kiểm positive success trước.

### B. Raw phone được đổi tên

**Đề:** recipientPhone biến mất, mobileContact xuất hiện, cả hai ánh xạ cùng raw source.

**Hướng giải:** Schema diff có 1 removed/1 added nhưng semantic field removed=0. Cập nhật canonical identity mapping, không thưởng ratio.

### C. Trường mới được duyệt

**Đề:** Baseline 12 fields; bỏ 9, giữ 3 và thêm 1 field deliveryWindow hợp lệ.

**Hướng giải:** Verified removed=9, current=4, net decrease=8, added=1, reduction=9/12=75%, completeness=4/4; report từng số.

### D. Status DTO đúng nhưng repository SELECT *

**Đề:** Endpoint trả 3 approved fields, query đọc 11 columns.

**Hướng giải:** API_RESPONSE giảm 8; DB_READ chưa có reduction tương ứng. Thêm SQL projection và kiểm actual query shape, tenant/record scope.

### E. Mask bằng frontend

**Đề:** React render *****123, network payload vẫn có phone.

**Hướng giải:** Visible presentation thay đổi; backend field removed=0. Enforce server-side field projection/masked response theo authorized profile.

### F. One Restricted excess

**Đề:** 100 baseline fields, 99 verified removed, 1 Restricted payment credential còn trong response.

**Hướng giải:** Count 99 không làm incident biến mất. Risk-based exposure alert, containment, recipient/copy review và remediation.

### G. Record deletion

**Đề:** Xóa 1 triệu expired rows khỏi database nhưng schema có 20 columns như cũ.

**Hướng giải:** Minimized schema field count=0; dùng row/copy disposition, retention/hold outcomes và restore verification metric riêng.

### H. Event v1 còn trong DLQ

**Đề:** Producer v2 chỉ gửi 5 fields thay 12 nhưng v1 old events vẫn stored.

**Hướng giải:** v2 EVENT_PAYLOAD reduction trong versioned scope; historical copy disposition/DLQ/replay là obligation riêng, không universal erase.

### I. Cloud scanner bị 403

**Đề:** Trước scan thấy 9 fields, sau lỗi permission chỉ thấy 0.

**Hướng giải:** UNKNOWN/PARTIAL, source health alert, không verifiedRemoved=9. Repair connector, re-run with pagination and capability checks.

### J. Tokenization và hashing

**Đề:** Đổi rawEmail thành hashedEmail và gọi dữ liệu anonymous.

**Hướng giải:** Chưa đủ. Hash có thể linkable/dictionary-guessable, tokenization có lookup mapping; báo representation transformation với reidentification review, không tự cộng raw field removed theo semantic scope.

### K. Form không hỏi số điện thoại nữa

**Đề:** UI bỏ phone, backend vẫn nhận và log nếu client tự gửi extra property.

**Hướng giải:** Collection boundary chưa đạt. Strict DTO/schema reject unknown sensitive properties, safe error logging, HTTP/request instrumentation test.

### L. Prompt ngắn lại

**Đề:** RAG giảm từ 8.000 xuống 4.000 tokens nhưng vẫn chứa supportNote raw.

**Hướng giải:** Token count giảm, sensitive field reduction có thể 0; current ACL/purpose/recipient and prompt field profiles cần kiểm.

### M. Tính completeness sai

**Đề:** Required set gồm orderRef, status, ETA; current chỉ có orderRef và ETA.

**Hướng giải:** 2/3 completeness, không đạt Verified minimization dù raw fields còn lại đã bỏ. Fix serializer/functionality.

### N. Nonproduction dùng synthetic values

**Đề:** Dataset test vẫn gồm 12 columns nhưng tất cả giá trị tạo giả mới.

**Hướng giải:** Không có schema field removal nếu columns giữ nguyên; công nhận theo test data provenance/de-identification/copy minimization metrics riêng.

### O. Metrics có unknown field tier

**Đề:** Field label Unknown không được tính sensitive, dashboard high-risk residual=0.

**Hướng giải:** Tránh Unknown→Low. Báo unknown category, owner review và source discovery capabilities.

### P. Field bị bỏ sau khi data đã gửi partner

**Đề:** Webhook v2 không còn address, nhưng partner có CSV v1.

**Hướng giải:** New egress boundary minimized, old recipient copy pending/unknown. Revoke/download restrictions không chứng minh partner đã xóa.

## 47. Lộ trình triển khai metric theo mức trưởng thành

### 47.1. Giai đoạn 0 — chưa có baseline đáng tin

Team chỉ có số lượng fields tự ghi trên spreadsheet hoặc screenshot. Việc đầu tiên là chọn **một feature/boundary high-risk**, có data owner, purpose profile, baseline schema và actual response test. Không lấy con số đẹp làm report khi source chưa có evidence.

### 47.2. Giai đoạn 1 — approved allowlist và baseline

Chọn field names + canonical identities, approved necessary set, response/input DTO, schema tests và versioned baseline. Đếm removed/excess/added/retained theo một cohort rõ ràng.

### 47.3. Giai đoạn 2 — runtime verification

Bổ sung actual deployed API responses, SQL projection, event contracts, logs/APM probes và negative authorization tests. Tách SCHEMA_CHANGED khỏi VERIFIED_AT_BOUNDARY, thêm source health và Unknown handling.

### 47.4. Giai đoạn 3 — cross-copy và risk prioritization

Mở rộng sang exports, warehouse, Kafka historical events, external partners, test/CI copies, backups và RAG. Báo risk-tier current excess, recipient/copy status và retention/deletion evidence. Không cộng mù fields từ mọi boundary.

### 47.5. Giai đoạn 4 — continuous detection và prevention

CI schema diffs và policy-as-code, event-driven alerts cho new fields, runtime synthetic canaries, deployment and rollback checks, provenance QA, auto-generate actionable findings và periodic source reconciliation. Định kỳ rebaseline khi purpose/policy thay.

### 47.6. Chọn target theo rủi ro

Không đòi “mỗi API phải giảm 50% fields”: API vốn minimal có thể không giảm gì. Tập trung **no unapproved high-risk fields, required completeness, evidence coverage và drift prevention**, với owner-defined risk targets.

## 48. Checklist thiết kế và vận hành Minimized field count

### 48.1. Metric contract

- [ ] metric_id và version duy nhất; owner biết và phê duyệt.
- [ ] Purpose, actor, action, recipient và system boundary rõ.
- [ ] Unit được định nghĩa: logical field, leaf path, occurrence hay field–copy edge.
- [ ] Baseline/current contract refs và deployment/environment/time rõ.
- [ ] Approved required set N và canonical identity mapping có nguồn tin cậy.
- [ ] Removed numerator chỉ gồm approved, verified, unnecessary baseline fields.
- [ ] Denominator là eligible baseline, không tự lấy tổng database fields.
- [ ] Zero denominator/N/A và Unknown/Partial có semantics.
- [ ] Changes of scope và new approved fields báo riêng.

### 48.2. Data semantics và quyền

- [ ] Source classification/owner/purpose có provenance.
- [ ] Không nhầm rename, flatten, null, CSS hide, masked hoặc encrypted là removal.
- [ ] Nested/array/dynamic paths được xử lý đúng granularity.
- [ ] Sensitive fields còn dư và Unknown risk có category riêng.
- [ ] Server-side tenant/record/field/action authorization được test.
- [ ] Necessary fields/positive business functionality vẫn đúng.
- [ ] C/I/A và retention/hold/recipient obligations không bị bỏ quên.
- [ ] Data owner approve declassification/necessity changes theo policy.

### 48.3. Kỹ thuật triển khai

- [ ] Input DTO allowlist và unknown fields handling.
- [ ] Output DTO không là ORM entity; actual serializer có strict schema.
- [ ] SQL projection lấy đúng cột, filter theo verified scope.
- [ ] Event bodies, headers và keys có approved schema.
- [ ] Gateway/WAF/APM/ORM/HTTP client không capture raw fields trái policy.
- [ ] Cache/export/BI/partner/RAG recipients và historical copies được kiểm.
- [ ] Test/CI fixtures synthetic-by-default, không copy production tùy ý.
- [ ] Restore/replay có current deletion/correction gates.
- [ ] Policy/spec examples đã chuyển thành tested enforcement thực sự.

### 48.4. Evidence và monitoring

- [ ] Runtime paths gồm success, errors, optional và feature-flag variants.
- [ ] EvidenceRef, policyVersion, scan capability, snapshotAt và verifier rõ.
- [ ] Detector 403/timeout/partial/pagination lỗi → UNKNOWN, không pass.
- [ ] Không tin user/client tự POST state VERIFIED.
- [ ] No raw sensitive matches/values trong monitoring tables, logs, alerts.
- [ ] Metrics publish aggregate bounded labels và source health.
- [ ] Dashboards có required completeness, new fields, current excess, Unknown.
- [ ] Critical high-risk field exposures alert độc lập percentage.
- [ ] Scope/version changes và rollback không làm trend so sai.
- [ ] Remediation có owner, deadline theo policy và actual readback.

### 48.5. Khi báo cáo

- [ ] Viết “tại boundary và profile đã xác minh” thay vì “mọi dữ liệu”.
- [ ] Nêu absolute fields removed, net change và newly added.
- [ ] Nêu denominator và necessary-field completeness.
- [ ] Nêu sensitive residual/excess và unknown coverage.
- [ ] Không gộp schema removal với historical data deletion.
- [ ] Phân biệt Verified, Pending, Held, Unknown của copies khi applicable.
- [ ] Giữ nguyên evidence/owner/policy versions và giới hạn kỹ thuật.
- [ ] Không gọi STEP 4 technical completion là professional Content QA hoặc production compliance approval.

## 49. Câu hỏi tự kiểm và tổng kết

### 49.1. Câu hỏi nhanh

1. Nếu 11 baseline fields đổi sang 3 current fields bằng cách bỏ 9 và thêm 1, **removed count** là bao nhiêu? → **9**, còn net decrease=8.
2. Nếu một raw field đổi tên, có được tính removed không? → Không, nếu semantics và exposure vẫn giữ.
3. Nếu JSON key tồn tại nhưng value=null, đã bỏ schema field chưa? → Chưa.
4. Nếu output DTO minimal nhưng database SELECT *, toàn pipeline đã minimal chưa? → Chưa, các boundaries có states khác nhau.
5. Nếu detector bị 403 và không thấy field, metric nên báo gì? → Unknown/Partial, không Verified.
6. Nếu Restricted field còn trong response dù 90% baseline được loại, ưu tiên gì? → Theo risk/incident, không chỉ ratio.
7. Nếu old Kafka event vẫn ở DLQ, schema v2 minimal có chứng minh data removed globally không? → Không.
8. Nếu required business field biến mất, giảm count được công nhận chứ? → Không nếu feature/evidence vi phạm acceptance.
9. Nếu một backup hợp lệ đang hold, có xóa để tăng KPI không? → Không; dùng hold-aware disposition/restore gates.
10. Nếu chatbot prompt ngắn hơn, token reduction có phải field reduction không? → Không nhất thiết.

### 49.2. Định nghĩa kết quả tốt

Một chương trình đo **Minimized field count** có chất lượng không nhất thiết liên tục giảm field counts. Nó chứng minh mỗi field được thu/đọc/chia sẻ có **purpose rõ, owner, classification, correct representation, access scope, lifecycle**, còn fields thừa được loại khỏi ranh giới có bằng chứng và **không phá hoạt động hợp lệ**.

### 49.3. Phạm vi còn Unknown

Chấp nhận và báo trung thực nguồn chưa quan sát, private vendor copies, unsupported file formats, historical events và scan modes hạn chế. Câu “đã kiểm hết” chỉ đúng với scope, versions và capabilities đã nêu.

---

**Điểm cần ghi nhớ:** **Minimized field count** là **số field identities được loại có chủ đích và xác minh được tại đúng purpose–actor–action–recipient–boundary**, không phải chênh số JSON keys một cách cơ học. Phải báo **baseline, current, verified removed, newly added, current excess, required-field completeness và evidence coverage**; một field đổi tên, null, masked, hashed, encrypted hoặc biến mất do lỗi **không tự là field removed**. Tách rõ cải tiến ở **API/SQL/event/log/AI/test boundary** với dữ liệu còn ở **cache, export, DLQ, warehouse, SaaS và backup**; retention, hold, deletion, correction và restore có bằng chứng riêng. Một con số cao không cho phép bỏ qua **Restricted/Unknown residual fields, tenant authorization, broken functionality hoặc scanner outage**. Chỉ tuyên bố kết quả trong phạm vi đã xác minh, với owner, policy version và next action rõ ràng.







