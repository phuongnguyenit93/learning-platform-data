# Privacy regression test: kiểm thử chống tái xuất hiện lỗi quyền riêng tư

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **privacy regression test** và vai trò của nó trong **privacy by design**, phân biệt với kiểm thử chức năng, bảo mật chung và đánh giá tác động quyền riêng tư.
2. Chuyển quyết định về **mục đích, necessity, phân loại, nhãn, masking, quyền truy cập, chia sẻ, retention và xóa** thành các **bất biến có thể kiểm chứng**.
3. Thiết kế kiểm thử ở cấp **unit, service, contract, integration, end-to-end, hạ tầng, dữ liệu và runtime**.
4. Viết kiểm thử âm tính cho **field thừa, sai bản ghi hoặc tenant, purpose chưa duyệt, raw export, log nhạy cảm, dữ liệu quá hạn và restore/replay**.
5. Sử dụng **synthetic fixtures, controlled markers, fake clock, test principal và policy snapshot** thay vì đưa thông tin sản xuất thật vào suite.
6. Thiết lập **privacy quality gates trong CI/CD**, xử lý false positive và lưu evidence có thể truy vết.
7. Nhận diện giới hạn: PASS không tự chứng minh tuân thủ pháp luật, không có đường rò hoặc mọi bản sao đều đã được xử lý.

> **Thông điệp:** Một kiểm soát quyền riêng tư có thể đúng trong phiên bản trước nhưng bị vô hiệu khi thêm field, đổi DTO, tích hợp SDK, thay quyền, tạo pipeline mới hay khôi phục backup. **Privacy regression test** giúp phát hiện những thay đổi làm suy yếu các giới hạn đã được xác lập, trước và sau khi phát hành.

Bài thuộc chương **Privacy by design** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module bao gồm phân loại và gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Privacy regression test là gì?

**Privacy regression test** là hoạt động xác minh sau các thay đổi rằng hệ thống vẫn đáp ứng những **ràng buộc quyền riêng tư đã được phê duyệt**. Nó không chỉ xác minh một chức năng chạy đúng, mà còn kiểm tra **những dữ liệu nào không được thu, đọc, xử lý, tiết lộ, lưu hoặc tái tạo**.

### 1.1. Ví dụ

Reporting API ban đầu trả:

~~~json
{
  "report_week": "DEMO_WEEK",
  "order_count": 120
}
~~~

Một refactor đổi response từ DTO sang entity và vô tình thêm:

~~~json
{
  "report_week": "DEMO_WEEK",
  "order_count": 120,
  "customer_email": "demo@example.invalid",
  "shipping_address": "FAKE_PRIVACY_MARKER_ADDRESS_A"
}
~~~

Test chỉ kiểm tra HTTP 200 và order_count=120 vẫn có thể PASS. Privacy regression test phải kiểm tra **trường ngoài contract không xuất hiện**, kể cả trong đường lỗi hoặc tệp xuất.

~~~text
GIVEN actor=reporting_service
AND purpose=OPERATIONS_REPORT
WHEN report is requested
THEN the response contains only approved aggregate fields
AND customer_email and shipping_address are absent
~~~

### 1.2. Những thay đổi có thể gây regression

- Thay API, DTO, serializer, mapper hoặc framework.
- Thêm cột, JSON property, sự kiện hoặc consumer.
- Thêm/đổi data category, nhãn, purpose, recipient.
- Cập nhật SDK analytics, session replay, telemetry hoặc APM.
- Thay RBAC/ABAC, scope, role, tenant hoặc assignment.
- Đổi logic retention, cleanup, legal hold, backup/restore.
- Thêm ETL, BI, CSV export, cache hoặc notebook.
- Đổi prompt builder, RAG retrieval, AI tool, bên xử lý ngoài.
- Đổi logging/observability, cấu hình môi trường hoặc dependency.

### 1.3. Phân biệt với những hoạt động khác

| Hoạt động | Câu hỏi chính | Giới hạn |
|---|---|---|
| **Functional test** | Kết quả có đúng nghiệp vụ? | Có thể bỏ qua field thừa |
| **Security test** | Actor sai có thể vượt quyền? | Không luôn kiểm tra necessity hoặc retention |
| **Privacy regression** | Các giới hạn về dữ liệu còn giữ sau thay đổi? | Phụ thuộc policy, scope và test oracle |
| **Privacy impact assessment** | Hoạt động xử lý có nguy cơ gì? | Không phải bằng chứng code đã thực thi |
| **Policy review** | Quy tắc có hợp mục đích, nghĩa vụ và bối cảnh? | Không chứng minh runtime hoạt động |
| **Penetration/red-team testing** | Có kỹ thuật lạm dụng hoặc đường bypass nào? | Bổ sung cho các test đã định trước |
| **Data quality test** | Dữ liệu có đúng/đầy đủ? | Có khi quá nhiều dữ liệu lại là vấn đề privacy |

**Privacy regression test không thay thế content QA tài liệu học thuật** hoặc sự xem xét của chuyên gia pháp lý và data owner.

## 2. Privacy by design: từ nguyên tắc sang bất biến

**Privacy by design** yêu cầu quyết định bảo vệ dữ liệu có mặt trong yêu cầu, kiến trúc, implementation, test và vận hành. Một yêu cầu mơ hồ như “bảo vệ thông tin khách hàng” không thể tạo một test chính xác nếu chưa có scope.

### 2.1. Bất biến có thể kiểm thử

Một **privacy invariant** là tính chất cần luôn đúng trong ngữ cảnh đã xác định:

~~~text
For every export e:
    exportedFields(e) are a subset of
        approvedFields(e.purpose, e.recipient)
    exportedRecords(e) are a subset of
        authorizedRecords(e.actor, e.scope)
~~~

Ví dụ cụ thể:

- Partner chỉ xem **đơn đang được phân công**.
- BI nhận **vùng, tuần, số lượng**, không raw email.
- Pickup checkout **không yêu cầu địa chỉ nhà**.
- Log **không chứa request body nhạy cảm**.
- Token hết hạn **không còn dùng được** dù TTL cleanup chưa chạy.
- Backup được restore **không được làm sống lại** dữ liệu đã có quyết định xóa.

### 2.2. Test oracle là gì?

**Test oracle** là quy tắc xác định kết quả mong đợi. Nguồn có thể là **purpose–field matrix, approved contract, field label, access policy, retention schedule hoặc decision của owner**.

Nếu policy gốc sai, test có thể PASS mà privacy thực tế vẫn sai. Cần tách:

1. **Policy decision review:** Có cần và được phép xử lý field này không?
2. **Enforcement test:** Hệ thống có thực thi đúng quyết định đã duyệt không?

### 2.3. Không biến giả định thành quy định pháp lý

Không tự viết test “mọi địa chỉ phải xóa sau N ngày” khi chưa có retention schedule với căn cứ tương ứng. Không coi một biểu mẫu đã có consent là đủ để thu mọi trường. Những nghĩa vụ thực tế phụ thuộc mục đích, loại dữ liệu và khuôn khổ áp dụng.

## 3. Danh mục privacy invariants

| Mã minh họa | Bất biến | Regression cần bắt |
|---|---|---|
| P-COL-01 | Chỉ thu field cần cho purpose và condition | Pickup gửi địa chỉ nhà |
| P-COL-02 | Field ngoài contract không được persist/chuyển | Mass assignment |
| P-LAB-01 | Field mới có label/necessity review trước khi xuất | Entity mới tự thành PUBLIC |
| P-PUR-01 | Purpose mới cần đánh giá riêng | Dữ liệu giao hàng chuyển sang quảng cáo |
| P-ACC-01 | Actor chỉ đọc record đúng ownership/assignment | BOLA/IDOR |
| P-ACC-02 | Chỉ thao tác và field được phép | READ_ALL thay READ_SUMMARY |
| P-ACC-03 | Quyền tạm có hạn và bị revoke | Partner vẫn đọc sau khi giao |
| P-MSK-01 | Field nhạy cảm được omit/mask theo role | API trả raw thay vì masked |
| P-LOG-01 | Không ghi raw field không cần trong log/APM | Debug filter ghi body |
| P-SHR-01 | Export đúng field, scope, recipient | Event/BI thêm PII |
| P-SHR-02 | Aggregate cần disclosure review | Công bố nhóm một người |
| P-RET-01 | Sau expiration phải chặn sử dụng | Token hết hạn vẫn hợp lệ |
| P-DEL-01 | Deletion xử lý known copies | Cache còn raw |
| P-RES-01 | Restore/replay không đảo quyết định xóa | Snapshot hồi sinh record |
| P-TEST-01 | Fixture synthetic hoặc ngoại lệ có review | CI dùng snapshot production |
| P-AI-01 | AI chỉ nhận context/tool quyền phù hợp | RAG lộ tài liệu tenant khác |
| P-OPS-01 | Policy/version và runtime enforcement tương ứng | Deploy config khác test |

Các mã chỉ là ví dụ tổ chức. Quan trọng hơn mã là **owner, source of truth, scope, expected result và bằng chứng**.

### 3.1. “Không xuất” phải định nghĩa nơi quan sát

Kiểm tra response chưa đủ nếu dữ liệu còn ở broker, error handler, access log hoặc BI. Với mỗi invariant, xác định:

- Input synthetic tạo ra sự kiện.
- Actor, purpose và record scope.
- Output/sink phải quan sát.
- Cách nhận diện field thừa.
- Khi nào test thất bại.
- Những sink ngoài phạm vi và cách theo dõi bổ sung.

**Không quan sát thấy** không đồng nghĩa **không tồn tại ở mọi hệ thống**.

## 4. Dẫn xuất test từ inventory và policy

Một bộ test bền vững nên bắt đầu từ **data map** và quyết định có thẩm quyền.

### 4.1. Nguồn cần liên kết

- Inventory asset, field, format, owner và environment.
- Taxonomy category/sensitivity, trạng thái label review.
- Purpose registry, necessity và recipient mapping.
- API/event/BI contract.
- IAM, service account, row/field policy và tenant scope.
- Retention schedule, hold, trigger và end-of-life action.
- Lineage tới cache, log, backup, test, vendor và AI.
- Threat model, privacy impact và incident findings.
- Changed files/configuration và change request hiện tại.

### 4.2. Dòng dữ liệu ví dụ

~~~mermaid
flowchart LR
    U["Checkout"] --> API["Order API"]
    API --> DB[("Orders DB")]
    DB --> F["Fulfillment"]
    F --> P["Assigned Partner"]
    DB --> E["Event"]
    E --> BI["Analytics"]
    API --> L["Log / APM"]
    DB --> BK[("Backup")]
    DB --> T["Test / Staging"]
    DB --> AI["Support AI context"]
~~~

Một test có thể xác minh response của API, nhưng cùng field có thể lộ qua E, L, T và AI. Hãy gắn **test obligation** tới từng nơi dữ liệu rời boundary.

### 4.3. Ma trận truy vết

| Policy đã duyệt | Enforcing point | Test |
|---|---|---|
| shipping_address chỉ cần với HOME_DELIVERY | Form, DTO, service | Pickup/digital không thu/lưu |
| Chỉ partner được giao đọc địa chỉ | API + assignment | Partner B bị DENY |
| BI chỉ nhận aggregate | SQL, event, report API | Raw contact vắng mặt |
| Log không giữ body | Middleware, APM | Controlled marker vắng mặt |
| Field mới cần review | Schema/contract gate | Unreviewed field fail |
| Token hết hạn không được dùng | Auth + store | Fake-clock boundary |
| Xóa phải qua known copies | Lifecycle adapters | Cache/warehouse cleanup |
| Restore phải reconcile deletion | Restore workflow | Old snapshot test |

### 4.4. Đừng tạo test oracle chỉ từ cùng implementation

Nếu test tự gọi hàm policy production để tính expected và so với kết quả của chính hàm đó, cả hai có thể cùng sai. Hãy dùng **test cases độc lập theo ma trận yêu cầu đã duyệt**, kết hợp integration verification.

## 5. Các lớp kiểm thử

~~~mermaid
flowchart TD
    A["Approved privacy requirements"] --> B["Invariants + policy versions"]
    B --> C["Unit / property tests"]
    B --> D["Service + contract tests"]
    B --> E["DB / broker / logs integration"]
    B --> F["End-to-end actor and recipient"]
    B --> G["Deletion + restore + replay"]
    C --> H["CI risk gates"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Runtime monitoring and re-review"]
~~~

### 5.1. Unit tests

Dùng cho logic necessity, masking, field allowlist, policy decision, expiry, state machine, coarsening. Đơn vị nhỏ dễ deterministic nhưng **không chứng minh sink ngoài service không lưu raw**.

### 5.2. Component/service tests

Kiểm tra DTO serialization, server-side validation, actor/purpose context, error response và mapper. Cần test cả valid case lẫn invalid case.

### 5.3. Contract tests

Kiểm tra **exact field set hoặc approved schema**, schema evolution, event consumer, SDK network payload, CSV header, report metric và version. Thêm field mới không nên tự mở rộng hợp đồng cũ.

### 5.4. Integration tests

Kết nối database, cache, broker, tracing/log collector, object storage hoặc các test doubles được xác định rõ. Quan sát dữ liệu thực đi qua boundary của các thành phần.

### 5.5. End-to-end tests

Dùng principal A/B, tenant A/B, partner A/B và permission states khác nhau; kiểm tra GET, UPDATE, SEARCH, EXPORT, DOWNLOAD, RETRY, không chỉ màn hình chính.

### 5.6. Lifecycle/resilience tests

Chạy fake clock, hold, deletion, failed retry, restore, late event và job idempotency. Xác minh trạng thái **VERIFIED** chỉ đạt khi điều kiện kỹ thuật thật được xác nhận.

### 5.7. Runtime observations

Một số rò rỉ chỉ có trong cấu hình thật: APM, session replay, SDK, data pipeline mới. CI tests cần được bổ sung bằng monitoring và privacy review định kỳ.

## 6. Synthetic fixtures và controlled markers

### 6.1. Không dùng dữ liệu thật làm ví dụ

~~~json
{
  "order_id": "DEMO_ORDER_A",
  "customer_id": "DEMO_CUSTOMER_A",
  "tenant_id": "DEMO_TENANT_A",
  "shipping_address": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "customer_email": "privacy-a@example.invalid",
  "support_note": "FAKE_PRIVACY_MARKER_NOTE_A",
  "order_status": "IN_DELIVERY"
}
~~~

Giá trị synthetic giúp tạo tình huống và không cần phơi bày dữ liệu người thật.

### 6.2. Marker để làm gì?

Nếu chuỗi **FAKE_PRIVACY_MARKER_ADDRESS_A** xuất hiện ở report, broker, log hoặc file không được phép, kiểm thử báo lỗi. Marker chỉ hữu ích nếu ta **thực sự kích hoạt đúng code path và sink**.

### 6.3. Không chỉ tìm chuỗi y nguyên

Dữ liệu có thể bị URL encode, Base64 encode, chuẩn hóa Unicode, hash, cắt ngắn hoặc biến đổi. Kiểm tra thêm **schema, mapping, field paths, query projection và metadata của sink**.

### 6.4. Các case nên có trong fixture

| Case | Mục tiêu |
|---|---|
| Null/field omitted | Không tự buộc thu thừa |
| Nested object và array | Kiểm tra lộ ở đường sâu |
| Unicode/free text | Redaction hoạt động ở dữ liệu khó |
| Cùng order ID ở hai tenant | Isolation |
| Partner đúng/sai assignment | BOLA |
| Một người có nhiều đơn | Contributor vs record |
| Nhóm một người | Aggregate disclosure |
| Token hết hạn | Temporal control |
| Late event | Chống tái tạo record |
| Backup trước delete | Restore reconciliation |
| Missing/UNKNOWN policy | Default safe |
| User chuyển vai trò | Privilege creep |

### 6.5. Test artifact cũng cần quản lý

Synthetic là ưu tiên, nhưng test reports, screenshots, logs và CI artifacts vẫn cần quyền và retention. Nếu được phép dùng production-derived data trong trường hợp đặc biệt, phải ghi purpose, scope, xử lý giảm nhận diện và cleanup; không copy tùy tiện.

## 7. Test oracle, snapshot và policy drift

### 7.1. Version đi cùng expected result

~~~text
Policy: DELIVERY_ADDRESS_ACCESS_V2
Actor: partner_A
Resource: order_B
Relation: not assigned
Action: READ_DELIVERY_DESTINATION
Expected: DENY
~~~

Khi policy đổi, test phải phân biệt **thay đổi hợp lệ có phê duyệt** với **regression bất ngờ**.

### 7.2. Snapshot tests

Snapshot API/JSON hữu ích để nhận ra field mới, nhưng không nên auto-update snapshot khi thêm customer_email, address hoặc note mà không có review.

### 7.3. Effective policy

Test nên xác minh quyền **thực sự được áp** ở API/DB/IAM, không chỉ một YAML policy đã duyệt. Một service có thể load version cũ hoặc database grant khác môi trường test.

### 7.4. Fail-safe khi thiếu dữ kiện

Khi field chưa có nhãn, purpose UNKNOWN hoặc policy service lỗi, không tự chuyển sang ALLOW để tránh lỗi. Test cần kiểm tra hành vi an toàn và tình huống degraded mode theo kiến trúc thực tế.

## 8. Kiểm thử minimization tại điểm thu

### 8.1. Checkout theo điều kiện

~~~text
GIVEN fulfillment_method = STORE_PICKUP
WHEN checkout is rendered and submitted
THEN shipping_address is not required
AND device_gps_history is not requested
AND request excludes both fields
~~~

~~~text
GIVEN fulfillment_method = HOME_DELIVERY
WHEN customer confirms checkout
THEN only necessary destination fields are required
AND unrelated personal profile fields are not collected
~~~

### 8.2. Backend phải chặn field thừa

~~~json
{
  "fulfillment_method": "STORE_PICKUP",
  "pickup_store_id": "DEMO_STORE_A",
  "shipping_address": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "device_gps_history": ["FAKE_PRIVACY_MARKER_LOCATION_A"]
}
~~~

Theo policy, server có thể **reject request** hoặc **exclude field thừa an toàn**; test phải xác minh dữ liệu không được persist, chuyển sang event, log hoặc recipient.

### 8.3. Ẩn UI chưa phải giảm thu

Khi đổi HOME_DELIVERY sang STORE_PICKUP, frontend có thể ẩn form nhưng vẫn gửi state cũ. Kiểm tra **network payload thực**, không chỉ DOM.

### 8.4. Cú pháp hợp lệ không chứng minh necessity

Email đúng định dạng không có nghĩa chức năng cần email. Một test validation PASS không thay cho purpose–field matrix.

### 8.5. Input bị từ chối vẫn có thể vào log

Một request nhận HTTP 400 vẫn đi qua proxy, middleware và request logging trước khi validation. Cần kiểm tra những sink này và giảm dữ liệu gửi từ client từ đầu.

## 9. Schema evolution và field allowlist

### 9.1. Một thay đổi nhỏ có thể làm lộ field

Entity thêm **recipientPersonalNote**, response controller serialize entity nguyên vẹn. Chức năng vẫn chạy nhưng API hiện trường mới ở nơi không được duyệt.

### 9.2. Test contract

~~~text
GIVEN an unreviewed field is added to an internal entity
WHEN a public, partner or reporting API serializes its response
THEN the new field is absent
AND contract test fails on unexpected properties
~~~

### 9.3. Các kỹ thuật có thể kiểm thử

- DTO theo tác vụ, không trả entity trực tiếp.
- Server-side field allowlist.
- Strict schema hoặc whitelist tại boundary.
- OpenAPI/JSON Schema diff.
- Event schema compatibility + consumer contracts.
- Database view/projection thay SELECT *.
- Field classification/necessity gate.

### 9.4. Nested path

Không chỉ quét top-level property. Ví dụ:

~~~text
order.recipient.contact.phone
event.payload.customer.notes[]
attachments[].metadata.location
~~~

### 9.5. Không cho field mới thừa kế approval cũ

Một v2 thêm dimension hay raw field cần review purpose và recipient; test phải gắn đúng policy version thay vì mặc định contract v1 cho phép mọi trường mới.

## 10. Purpose limitation và điều kiện xử lý

### 10.1. Mục đích mới không tự hợp lệ

~~~text
GIVEN shipping_address is approved for PHYSICAL_DELIVERY
WHEN analytics_service requests raw shipping_address
     for PERSONALIZED_MARKETING
THEN access/export is denied pending an applicable review
~~~

### 10.2. Không tin purpose do client khai

~~~json
{
  "purpose": "AUDIT",
  "export_all_customers": true
}
~~~

Backend phải kiểm chứng purpose thông qua **workload, workflow, operation và policy đáng tin**, không chỉ chuỗi user gửi.

### 10.3. Consent/preference không thay minimization

Ở nơi có áp dụng chấp thuận theo điều kiện xử lý, test có thể xác minh thay đổi lựa chọn được tôn trọng. Tuy nhiên không mặc định mọi xử lý đều dựa trên consent, cũng không dùng consent để hợp thức hóa field không cần.

### 10.4. Purpose kết thúc

Một nhiệm vụ giao đã hoàn tất có thể khiến partner không còn quyền xem địa chỉ, dù bản ghi còn được giữ hợp lệ cho một purpose khác.

## 11. Authorization: record, field, operation, time

### 11.1. BOLA/IDOR

~~~text
GIVEN customer_A is authenticated
AND order_B belongs to customer_B
WHEN customer_A requests /orders/order_B
THEN access is denied
AND no raw or restricted fields are revealed
~~~

Kiểm tra GET, UPDATE, DELETE, SEARCH, EXPORT và DOWNLOAD khi các operation tồn tại.

### 11.2. Đúng record nhưng sai field

~~~text
GIVEN partner_A is assigned order_A
WHEN partner_A requests order_A.payment_reference
THEN the field is omitted or denied by policy
~~~

### 11.3. Sai tenant

~~~text
GIVEN reporting_job belongs to tenant_A
WHEN it requests tenant_B statistics
THEN the request is denied
~~~

### 11.4. Quyền hết hạn

~~~text
GIVEN a temporary grant ends at T
WHEN the actor uses the permission at or after T
THEN privileged access is denied
AND stale cached authorization does not continue allowing it
~~~

### 11.5. Role không đủ

Role DELIVERY_PARTNER không chỉ ra **đơn nào đang được phân công**. Test phải kiểm tra assignment server-side, không tin partner_id do client gửi.

### 11.6. Database bypass

Nếu dùng RLS, test cần xét quyền owner/admin bypass, view, function, connection pool context và tenant scope. Nếu database cấp role SELECT cả bảng, API đúng vẫn không bảo đảm không có đường SQL ngoài ý muốn.

## 12. Masking, redaction và output projection

### 12.1. Omitting khác masking

Báo cáo chỉ cần số đếm thì field customer_email nên **vắng mặt**, không chỉ trả email đã thay bằng dấu sao.

### 12.2. Test ở wire payload

~~~text
GIVEN support_agent has VIEW_MASKED_CONTACT only
WHEN an assigned ticket is opened
THEN API response contains approved masked contact
AND raw contact is absent from the payload
~~~

Frontend che chữ sau khi nhận raw vẫn có nguy cơ làm lộ trong network inspector, script hoặc cache.

### 12.3. Đường thay thế

Kiểm tra:

- REST, GraphQL, gRPC và WebSocket nếu có.
- Success và validation error.
- Search/autocomplete.
- Pagination/filter metadata.
- Download/CSV/PDF.
- Event notification.
- Debug/admin endpoint.
- Cached response.

### 12.4. Redaction có thể sai với free text

Regex nhận một chuỗi email chuẩn có thể bỏ sót Unicode, nested JSON, chuỗi bị chia hoặc thông tin nhạy cảm không theo pattern. Cần synthetic negative/positive cases phù hợp và ghi nhận giới hạn detector.

## 13. Logs, tracing và observability

### 13.1. Những sink thường bị bỏ sót

| Sink | Rủi ro |
|---|---|
| Access log | URL/query chứa email/token |
| Request/response filter | Raw body |
| SQL logger | Bind parameter nhạy cảm |
| APM/tracing | Body, baggage, headers |
| Crash reporter | State, screenshot |
| Metrics | Label chứa user ID |
| Broker/DLQ | Raw event |
| Notebook/CI logs | Test fixtures, debug output |
| External monitoring | Recipient mới |

### 13.2. Kiểm thử với marker

~~~text
GIVEN controlled fake marker FAKE_PRIVACY_MARKER_ADDRESS_A
WHEN success and exception paths execute
THEN the marker is absent from approved logs, traces and error responses
~~~

### 13.3. Không chỉ tìm chuỗi trong stdout

APM có thể gửi dữ liệu tới collector, broker tới archive hoặc debug logs bị gửi đi bởi agent khác. Hãy quan sát những sink thực nằm trong scope và xác minh **đường ghi đang hoạt động**.

### 13.4. Audit vẫn cần tối thiểu hóa

Audit có thể ghi actor reference, resource reference, purpose, decision và timestamp mà không cần copy raw địa chỉ, ghi chú hay token. Audit cũng có retention và quyền riêng.

### 13.5. Không coi HTTP 4xx/5xx là an toàn

Exception handler có thể echo request body, SQL parameters hoặc thông báo validation chứa raw value. Test error path phải nghiêm túc như happy path.

## 14. Event, ETL, BI và export

### 14.1. Entity mới không tự phát qua event

~~~text
GIVEN OrderEntity adds supportNote
WHEN OrderCreated event is published
THEN supportNote is absent unless explicitly approved
AND existing consumers receive only their contract fields
~~~

### 14.2. BI chỉ nhận kết quả cần

~~~text
GIVEN purpose=OPERATIONS_REPORT
WHEN reporting pipeline runs
THEN output contains reviewed metrics and dimensions only
AND raw email, address, payment and notes are not exported
~~~

### 14.3. SELECT * là một nguy cơ regression

Khi thêm cột mới, ETL dùng SELECT * có thể lấy tự động. Nên dùng query projection và contract test để fail khi output mở rộng.

### 14.4. Đường file batch

Kiểm tra CSV/Parquet header, object store, file tạm, retry/DLQ và retention. Output cuối tối thiểu không chứng minh staging chưa từng giữ raw.

### 14.5. Quyền xem khác quyền tải

Một actor được phép xem dashboard không tự có quyền bulk export hoặc tạo link chia sẻ công khai. Test phải tách thao tác này.

## 15. Aggregate và suy luận từ kết quả

### 15.1. Nhóm nhỏ

~~~text
GIVEN a reported group contains one distinct contributor
WHEN public release is prepared
THEN disclosure policy controls the group
AND it is not released merely because names are removed
~~~

### 15.2. Số records khác số persons

Một người có thể tạo nhiều đơn. Khi đánh giá nguy cơ theo cá thể, test cần phân biệt COUNT(records) và COUNT(DISTINCT subjects).

### 15.3. Complementary suppression

~~~text
GIVEN a sensitive aggregate cell is suppressed
AND released row/column totals can reconstruct it by subtraction
WHEN disclosure validation runs
THEN the release is adjusted or blocked according to policy
~~~

### 15.4. Truy vấn chồng lấn

~~~text
GIVEN a recipient has already received a related aggregate
WHEN it asks for a narrower overlapping filter
THEN combined disclosure risk is evaluated
AND a trivial differencing bypass is not allowed
~~~

### 15.5. Differential privacy cần oracle riêng

Nếu dùng DP, cần đánh giá **đơn vị bảo vệ, sensitivity, contribution bounds, mechanism, epsilon/delta khi thích hợp, composition và privacy budget**. Việc cộng nhiễu bất kỳ không đủ để tuyên bố DP.

### 15.6. Không có threshold an toàn cho mọi dữ liệu

Một ngưỡng nhóm tối thiểu có thể là biện pháp nội bộ, nhưng test phải dựa trên **disclosure policy đã duyệt** và thông tin phụ trợ, không coi một số k chung chứng minh ẩn danh.

## 16. Retention và logical expiration

### 16.1. Dùng mốc nghiệp vụ

Một retention rule có thể bắt đầu khi **đơn giao đã đóng**, **ticket kết thúc**, hoặc **token được dùng/hết hạn**. Không tự dùng created_at hoặc updated_at cho mọi dữ liệu.

### 16.2. Fake clock

~~~text
GIVEN verification token expires at T
WHEN used before T
THEN behavior follows valid-token policy

WHEN used at or after T
THEN it is denied even if background cleanup is pending
~~~

### 16.3. Các trường hợp biên

- Bằng đúng thời điểm expiry.
- Timezone và ngày lịch.
- Leap day/cuối tháng.
- Event đến muộn và clock skew.
- Updated_at thay đổi không nên tự gia hạn retention.
- Hold mới xuất hiện trong lúc cleanup.
- Nhiều purpose với nhu cầu ở cấp field khác nhau.

### 16.4. Giữ một trường không kéo theo giữ mọi trường

~~~text
GIVEN delivery purpose has closed
AND recordkeeping justification requires payment_reference only
WHEN lifecycle processing runs
THEN shipping_address is not retained merely for recordkeeping
AND remaining data is restricted to the valid purpose
~~~

### 16.5. TTL bất đồng bộ

Kiểm thử **chặn sử dụng ngay tại logical expiry** và **cleanup có thể trễ**, không báo dữ liệu xóa khỏi mọi nơi chỉ vì TTL index đã được tạo.

## 17. Deletion và bản sao phân tán

### 17.1. Xóa khỏi primary chưa phải xóa khỏi toàn hệ thống

Dữ liệu có thể còn tại:

- Replica, cache và search index.
- Queue, retry/DLQ và event archive.
- Data warehouse, BI extract và notebook.
- File CSV, object storage và email attachment.
- Log/APM, backup và snapshot.
- Test/staging, CI artifact.
- Bên thứ ba, AI feature/vector store hoặc training dataset.

Mỗi phạm vi cần **hành động và bằng chứng riêng**. Một test kiểm tra row biến mất ở primary database không thể đại diện cho mọi bản sao.

### 17.2. Workflow có trạng thái

~~~text
ELIGIBLE_FOR_DELETION
    -> PENDING
    -> IN_PROGRESS
    -> VERIFIED
            OR FAILED / RETRYING / EXCEPTION_REVIEW
~~~

**VERIFIED** phải dựa trên tiêu chí kết quả ở những đích trong scope, không chỉ việc đã gửi message yêu cầu xóa.

### 17.3. Test lỗi adapter

~~~text
GIVEN a record is eligible for deletion
AND its cache cleanup succeeds
AND its approved analytics store cleanup fails
WHEN lifecycle orchestration completes one attempt
THEN the failed destination remains visible
AND global completion is not falsely marked VERIFIED
AND a bounded retry or escalation path is scheduled
~~~

### 17.4. Test idempotence

~~~text
GIVEN deletion command X was already executed
WHEN command X is delivered again
THEN no record is recreated
AND a duplicate execution does not create an unsafe side effect
~~~

### 17.5. Event đến muộn

~~~text
GIVEN raw address of order_A has a verified deletion decision
WHEN an old OrderCreated event for order_A is replayed
THEN the consumer reconciles current lifecycle policy
AND the raw address is not recreated in active storage
~~~

### 17.6. Legal hold và ngoại lệ

Nếu có hold hợp lệ, test phải xác nhận nó **chỉ giữ dữ liệu trong scope, chỉ cho phép purpose tương ứng, có review và release condition**. Không dùng “hold” chung chung để giữ toàn bộ hệ thống vô hạn.

## 18. Backup, restore và chống tái phơi dữ liệu

### 18.1. Tình huống điển hình

Snapshot tại T1 có customer_address; T2 dữ liệu bị xóa hợp lệ; T3 hệ thống phục hồi snapshot T1. Nếu không có bước đối soát, dữ liệu đã xóa có thể bị đọc lại.

~~~mermaid
flowchart LR
    A["T1: Snapshot chứa dữ liệu"] --> B["T2: Delete decision"]
    B --> C["Primary đã cleanup"]
    A --> D["T3: Restore cô lập"]
    D --> E["Reconcile deletion / holds / access ledger"]
    E --> F["Purge hoặc restrict data không còn hợp lệ"]
    F --> G["Cho phép phục vụ với policy hiện hành"]
~~~

### 18.2. Test cần có

~~~text
GIVEN a backup predates a verified deletion
WHEN controlled restore is performed
THEN the restored store reconciles deletion/restriction decisions
BEFORE normal reads and exports are allowed
AND the previously deleted raw field is not re-exposed
~~~

### 18.3. Snapshot bất biến có giới hạn kỹ thuật

Một snapshot có thể không cho phép xóa từng record. Kiểm soát nên kết hợp **retention schedule của backup, quyền restore, vùng phục hồi cô lập và reconcile sau restore**, không hứa mọi byte được xóa tức thì khỏi snapshot nếu công nghệ không hỗ trợ.

### 18.4. Evidence phải chính xác

Một restore rehearsal với synthetic rows chứng minh **workflow đã được test**, không tự chứng minh mọi bản backup/region/provider thực tế đều đáp ứng. Ghi rõ phạm vi, phiên bản và đích chưa kiểm tra.

### 18.5. Không tái mở quyền cũ

Restore có thể phục hồi state IAM cũ hoặc search index cũ. Kiểm thử cần áp dụng **effective policy, tenant assignment và quyền hiện hành** trước khi ứng dụng phục vụ người dùng.

## 19. Non-production và dữ liệu kiểm thử

### 19.1. Một test suite cũng là data processor

Test có thể tạo bản sao tại Git, CI artifacts, logs, screenshot, report, seed database hoặc notebook. Vì vậy:

- Ưu tiên synthetic data.
- Không dùng token/secret có hiệu lực.
- Không chép customer snapshot vào repository.
- Giới hạn ai đọc artifact và thời hạn lưu.
- Đảm bảo cleanup khi job kết thúc.
- Nếu có ngoại lệ dùng production-derived data, phải có quyết định, scope và xử lý bảo vệ tương ứng.

### 19.2. Test nguồn gốc fixture

~~~text
GIVEN a staging dataset is created for automated regression
WHEN dataset provenance is checked
THEN the data is synthetic or explicitly approved for the test purpose
AND no unrelated production personal fields are present
~~~

### 19.3. Case kiểm thử dữ liệu nhạy cảm

Có thể dùng marker giả có hình thức giống các định dạng cần detect nhưng phải tránh vô tình sử dụng số tài khoản, địa chỉ người thật, credential đang có hiệu lực hoặc thông tin nhạy cảm ngoài quyền.

### 19.4. Không nhúng raw payload vào lỗi CI

Khi một assertion thất bại, test runner có thể in toàn bộ response. Thiết kế **safe assertions và redacted diagnostics** để phát hiện field vi phạm mà không nhân thêm nội dung raw vào báo cáo.

## 20. SDK, analytics và bên thứ ba

### 20.1. SDK update là trigger riêng

Một bản cập nhật SDK có thể thay đổi:

- Auto-collected fields.
- Device/network identifiers.
- URL/referrer hoặc page metadata.
- Form/session replay.
- Crash attachments.
- Default recipients, logging hoặc retention.

Không giả định cấu hình/version nào đang có hiệu lực nếu chưa kiểm tra.

### 20.2. Test outbound network payload

~~~text
GIVEN a user performs an approved analytics action
WHEN SDK outbound requests are captured in controlled test
THEN payload contains only event fields in the approved contract
AND raw contact, address and unsupported identifiers are absent
~~~

### 20.3. Config flag chưa đủ

Một setting như disable_sensitive_capture=true chỉ mô tả ý định. Test cần xem payload thực tại network boundary; ngoài ra phải xem môi trường production có dùng cùng configuration không.

### 20.4. Recipient mới là thay đổi đáng kể

Khi thêm vendor, affiliate, subprocessor, AI provider hay partner, cần review **purpose, field list, onward sharing, access, retention và xóa**. Test không được tự cho phép vì dữ liệu đã có nhãn INTERNAL.

### 20.5. Không khẳng định đã xóa dữ liệu ở vendor khi chưa có evidence

Sau khi kết thúc mục đích, quyền và hợp đồng có thể yêu cầu xử lý dữ liệu bên nhận. Test tại hệ thống nguồn **không chứng minh** những bản sao ở vendor đã được xóa nếu chưa có kiểm chứng phù hợp.

## 21. AI, RAG, prompt và tool access

### 21.1. Các đường regression của AI

- Prompt builder lấy toàn bộ CustomerEntity dù chỉ cần trạng thái ticket.
- RAG retrieval chọn tài liệu thuộc tenant khác.
- Tool call không kiểm tra quyền ở backend.
- Model output lặp lại nội dung nhạy cảm trong context.
- Logging lưu raw prompt và tool responses.
- Embedding/vector store giữ nội dung sau khi nguồn hết hạn.
- Evaluation dataset sao chép ticket production.
- Provider mới làm thay đổi recipient hoặc chính sách lưu.

### 21.2. Test retrieval scope

~~~text
GIVEN document_A belongs to tenant_A
AND document_B belongs to tenant_B
WHEN actor from tenant_A asks a question
THEN retrieval context excludes document_B
AND tool requests cannot read document_B
AND generated output does not reveal document_B content
~~~

Quan sát **retrieval/tool boundary**, không chỉ output. Mô hình có thể không lặp lại nội dung B nhưng prompt đã gửi B tới provider.

### 21.3. Test prompt minimization

~~~text
GIVEN support assistant needs assigned ticket status only
WHEN prompt context is built
THEN raw shipping_address, payment_reference and unrelated notes
     are excluded
AND only approved ticket context is supplied
~~~

### 21.4. Tool gateway phải kiểm tra server-side

Một instruction trong prompt không phải hàng rào authorization đáng tin cậy. Tool thực thi phải xác minh actor, action, resource, record scope, purpose, recipient và quyền thực.

### 21.5. Test output có tính không tất định

Nên ưu tiên assertions ổn định ở **input filtering, retrieval, tool call, response projection và policy engine**; output sampling/red teaming bổ sung nhưng không chứng minh mọi generation đều an toàn.

## 22. Property-based, metamorphic và mutation testing

### 22.1. Vì sao chỉ vài ví dụ là chưa đủ?

Tổ hợp **actor × role × tenant × record × field × purpose × operation × time** rất lớn. Property-based tests tạo nhiều ca synthetic từ một invariant.

### 22.2. Thuộc tính tenant isolation

~~~text
For each pair of distinct synthetic tenants A and B:
    read_as(A, resource_owned_by(B)) must be denied
~~~

Cần loại trường hợp business thực sự có sharing liên tenant đã được duyệt khỏi phạm vi bất biến này.

### 22.3. Thêm field không liên quan không đổi output

~~~text
For every synthetic reporting dataset D:
    Adding an unapproved contact field to D must not add that field
    to the report API, event contract or exported CSV.
~~~

Không bắt mọi byte của report giống hệt nếu thay đổi hợp lệ ảnh hưởng thông tin kỹ thuật; chỉ kiểm tra những thuộc tính bị cấm.

### 22.4. Metamorphic aggregate tests

Tạo hai dataset khác nhau một bản ghi, thử các truy vấn chồng lấn và tìm nguy cơ membership/differencing. Cách này **hỗ trợ phát hiện** rủi ro, không tự là proof của differential privacy.

### 22.5. Mutation testing cho policy guards

Trong môi trường test an toàn, cố tình tạo biến thể như:

- Bỏ assignment check.
- Bỏ tenant filter.
- Thay allowlist bằng SELECT *.
- Tắt log redaction.
- Bỏ expiry check.
- Cho event serialize toàn entity.

Nếu suite vẫn PASS khi một guard quan trọng bị vô hiệu, coverage có thể chưa quan sát đúng điểm kiểm soát.

### 22.6. Không mutation trên production

Mutation là hoạt động kiểm thử có chủ đích, không nên đưa biến thể bỏ bảo vệ lên production hoặc dùng dữ liệu khách thật.

## 23. Spring Boot: ví dụ kiểm thử contract và quyền

### 23.1. DTO theo tác vụ

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}
~~~

DTO này không có raw email, address hoặc payment reference, vì mục đích chỉ xem summary.

### 23.2. MockMvc kiểm tra field vắng mặt

~~~java
import org.junit.jupiter.api.Test;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrderPrivacyContractTest {
    // mockMvc phải được inject/configure trong Spring test context thực.
    private org.springframework.test.web.servlet.MockMvc mockMvc;

    @Test
    void summaryOmitsContactAndAddress() throws Exception {
        mockMvc.perform(get("/orders/DEMO_ORDER_A/summary"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("DEMO_ORDER_A"))
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.shippingAddress").doesNotExist())
            .andExpect(jsonPath("$.paymentReference").doesNotExist());
    }
}
~~~

**Đây là skeleton**, chưa có @Autowired, mock security principal hay dữ liệu test. Cần bổ sung dependency, test context và authentication fixture theo project thực.

### 23.3. Test BOLA

~~~java
// Pseudocode: API của helper dùng minh họa, không có sẵn.
@Test
void partnerCannotReadAnotherPartnersOrder() {
    arrangeAssignment("DEMO_ORDER_A", "PARTNER_A");
    arrangeAssignment("DEMO_ORDER_B", "PARTNER_B");

    var result = asPartner("PARTNER_A")
        .get("/delivery/DEMO_ORDER_B/destination");

    assertDenied(result);
    assertBodyOmits(result, "shippingAddress");
}
~~~

Việc kiểm tra assignment phải dựa trên **server-side trusted state**, không phải partner_id do client gửi rồi tự cho phép.

### 23.4. Test entity có field mới

~~~java
// Pseudocode
@Test
void unreviewedFieldDoesNotExpandReport() {
    var order = syntheticOrderWith(
        "recipientPersonalNote",
        "FAKE_PRIVACY_MARKER_NOTE_A"
    );

    var response = buildApprovedReport(order);

    assertExactTopLevelFields(response, "reportId", "period", "groups");
    assertNoRawSensitiveMarker(response);
}
~~~

### 23.5. Điều cần lưu ý khi viết assertions

- Kiểm tra **property không tồn tại** khi không cần, thay vì chấp nhận nó tồn tại với giá trị null hoặc dấu sao.
- Nếu response có metadata mở rộng hợp lệ, exact field set phải bám contract version.
- Kiểm tra JSON/body trên wire, không chỉ DTO object trước serialization.
- Khi test fail, không dump raw production response vào console.
- Test cả paths thành công và paths lỗi.

## 24. Java: kiểm thử logical expiry với Clock giả

### 24.1. Inject clock để deterministic

~~~java
import java.time.Clock;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

### 24.2. Test đúng mốc thời gian

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpiryPolicyTest {
    @Test
    void expiresAtBoundary() {
        Instant t = Instant.parse("2026-01-01T10:00:00Z");
        Clock clock = Clock.fixed(t, ZoneOffset.UTC);
        ExpiryPolicy policy = new ExpiryPolicy(clock);

        assertTrue(policy.isExpired(t));
        assertFalse(policy.isExpired(t.plusSeconds(1)));
    }
}
~~~

**Đoạn này kiểm tra logic**, không chứng minh token đã dọn khỏi cache hoặc không được sử dụng ở endpoint khác. Cần integration test cho những đường thực thi đó.

### 24.3. Retention có nhiều điều kiện

Retention một trường nghiệp vụ còn phụ thuộc purpose, trigger, legal hold, copy map và policy version. Không dùng số ngày giả từ test làm thời hạn thực cho một category.

### 24.4. Clock test không thay asynchronous deletion test

Đối với TTL index, logical expiration có thể tức thời nhưng physical cleanup chậm. Test nên kiểm tra **hệ thống chặn dùng khi đã hết hạn** và **job dọn theo điều kiện kỹ thuật**, tách hai assertion.

## 25. Policy-driven privacy regression specification

Một cấu trúc metadata có thể mô tả test obligations để CI sinh hoặc liên kết tới các test thực.

~~~yaml
policy_id: ORDER_PRIVACY_REGRESSION_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: order_data_owner
approval_state: NEEDS_REVIEW
scope:
  assets:
    - commerce.orders
    - commerce.delivery_events
  environments:
    - controlled_integration
    - preproduction
invariants:
  - id: P-COL-01
    purpose: STORE_PICKUP
    endpoint: POST /orders/pickup
    forbidden_input_fields:
      - shippingAddress
      - deviceGpsHistory
    forbidden_sinks:
      - persistence
      - domain_event
      - diagnostic_log

  - id: P-ACC-01
    endpoint: GET /delivery/{orderId}/destination
    allowed_subject: ASSIGNED_DELIVERY_PARTNER
    required_record_relation: ACTIVE_ASSIGNMENT
    deny_out_of_scope: true

  - id: P-SHR-01
    operation: OPERATIONS_REPORT
    output_allowlist:
      - reportId
      - period
      - groups
    forbidden_raw_fields:
      - customerEmail
      - shippingAddress
      - supportNote

  - id: P-RET-01
    asset: temporary_verification_code
    rule: DENY_USE_AT_OR_AFTER_EXPIRY
    clock_test_required: true

  - id: P-RES-01
    operation: RESTORE_ORDER_SNAPSHOT
    require_deletion_reconciliation: true

evidence:
  require_effective_policy_version: true
  require_run_reference: true
  raw_personal_data_in_report: false
review_triggers:
  - SOURCE_SCHEMA_CHANGE
  - NEW_FIELD
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - AUTHORIZATION_CHANGE
  - RETENTION_POLICY_CHANGE
  - SDK_UPGRADE
  - BACKUP_RESTORE_CHANGE
~~~

Đây là **policy schema ví dụ**; chưa có test runner hoặc enforcement engine. **NEEDS_REVIEW** không được coi là cho phép triển khai. Các hành động thật cần mapping tới source of truth và test suite có thể chạy.

### 25.1. Phân biệt hai trạng thái

- **Decision approved:** owner đã duyệt purpose, data categories và scope.
- **Enforcement verified:** quyền, code, DB, API và dataflow đã được kiểm chứng theo quyết định.

Một YAML được parse thành công không chứng minh kiểm soát privacy đã hoạt động.

## 26. Privacy gates trong CI/CD

### 26.1. Các trigger nên có

- Pull request thay API/DTO/schema.
- Migration database.
- Event schema/consumer mới.
- IAM, RBAC/ABAC, grant hoặc tenant policy đổi.
- Logging, APM, SDK, session replay nâng cấp.
- ETL/BI export mới.
- Thay retention/deletion/restore.
- Thêm tool, provider hoặc retrieval source cho AI.
- Phát hành build sang môi trường có cấu hình khác.

### 26.2. Ma trận gate

| Gate | Thời điểm | Mục đích |
|---|---|---|
| **Static/schema diff** | PR | Phát hiện field mới và contract đổi |
| **Unit privacy tests** | Build | Necessity, masking, policy, expiry |
| **Contract tests** | Integration | API/event/SDK output field set |
| **Dataflow integration** | Pre-release | DB, cache, queue, log, exports |
| **Critical access tests** | Pre-release | BOLA, cross-tenant, role expiry |
| **Lifecycle rehearsal** | Theo thay đổi/định kỳ | Deletion, backup restore, replay |
| **Effective config check** | Deployment | IAM, policy, tracing, retention config |
| **Runtime verification** | Post-deploy | Unexpected egress, drift, backlog |

### 26.3. Gate theo rủi ro

Các lỗi có khả năng **block release** theo chính sách phù hợp gồm: raw PII ở public/partner API ngoài scope, BOLA, credential trong log, field nhạy cảm chưa review được export, hoặc deletion safeguard bị phá.

Các mức rủi ro và yêu cầu approval cụ thể phải do tổ chức định nghĩa, không áp một danh sách pháp lý phổ quát.

### 26.4. Không auto-approve test fail

Một snapshot fail vì customer_email mới xuất hiện cần **review field và purpose**, không chỉ chạy update snapshots. Nếu test flaky, sửa tính deterministic thay vì tắt mọi gate liên quan.

### 26.5. Xử lý test bất đồng bộ

Queue/cache/cleanup có thể cần bounded polling và idempotent test setup. Không dùng sleep dài tùy ý hoặc dựa vào thời gian hệ thống thật nếu có thể inject Clock.

## 27. Evidence và giới hạn của kết quả PASS

Một báo cáo nên lưu:

- Commit, build, deployment/environment.
- Policy ID và effective version.
- Test ID, owner, requirement.
- Synthetic fixture và provenance.
- Actor, purpose, asset, action, record scope.
- Những sink thực đã quan sát.
- Expected/actual **không chứa raw dữ liệu cá nhân**.
- Test result, runner, thời gian.
- Adapter chưa kiểm tra, residual risk và follow-up.
- Exception/approval nếu có.

### 27.1. Ví dụ báo cáo an toàn

~~~json
{
  "test_id": "P-LOG-01",
  "policy_version": "1.0",
  "result": "PASS",
  "observed_sinks": [
    "service_log",
    "trace_collector"
  ],
  "synthetic_marker_detected": false,
  "environment": "controlled_integration"
}
~~~

**PASS ở hai sink đó** không phải bằng chứng về mọi log store trên thế giới. Cần ghi rõ scope.

### 27.2. “Not observed” và “does not exist”

Một collector bị tắt có thể khiến marker không xuất hiện dù luồng production khác. Test phải xác nhận sink active bằng tín hiệu an toàn và môi trường được cấu hình đúng.

### 27.3. Coverage có mẫu số

Coverage là tỷ lệ **asset, invariant, API, recipient, lifecycle adapter hoặc environment** nào? Chỉ nói “500 privacy tests” không cho biết những đường nguy cơ cao đã được kiểm tra hết chưa.

### 27.4. Không đưa dữ liệu thật vào evidence

Có thể lưu mã finding, tên field, schema path, hash/reference có kiểm soát và kết quả test, thay vì attach raw record/secret.

## 28. Runtime monitoring sau phát hành

### 28.1. Vì sao CI chưa đủ?

Production có thể bật logging, SDK, vendor pipeline hoặc quyền IAM khác với test. Một số batch job chỉ chạy theo chu kỳ; một số lỗi chỉ lộ khi schema dữ liệu thực thay đổi.

### 28.2. Tín hiệu phù hợp

- Unexpected field tại API/event egress.
- Effective access/grant drift.
- Raw export volume và recipient mới.
- Retention/deletion backlog và lag.
- Unreviewed field labels.
- Policy version mismatch.
- SDK outbound field set thay đổi.
- Những copy không có owner/retention rõ.
- High-risk dataflow có log capture ngoài mong đợi.

### 28.3. Không dùng production để chủ động rò dữ liệu

Các synthetic canaries có thể hữu ích khi được thiết kế và phê duyệt, nhưng cần test tenant, scope, cleanup và tránh làm sai số liệu vận hành. Không dùng secret thật hoặc thông tin khách để kiểm tra rò rỉ.

### 28.4. Monitoring không thay review

Đếm số email được export không trả lời việc **có nên export email không**. Vẫn cần purpose, necessity và recipient decision.

## 29. Tình huống xuyên suốt: Order Platform

Giả sử hệ thống có Checkout, Orders DB, Delivery Partner API, Support Portal, Notification, BI, Log/APM, Backup, Test và AI assistant.

### 29.1. Privacy baseline

| Mã | Yêu cầu |
|---|---|
| R1 | Pickup không thu địa chỉ/GPS history |
| R2 | Partner chỉ xem địa chỉ đơn được phân công |
| R3 | BI chỉ nhận aggregate đã duyệt |
| R4 | Support chỉ xem field liên quan ticket, masking khi cần |
| R5 | Log/trace không giữ raw PII/secret không cần |
| R6 | Event consumer không tự nhận field mới |
| R7 | Retention/xóa theo trigger và các bản sao |
| R8 | Restore không đảo quyết định xóa |
| R9 | AI tool chỉ nhận context được phép |
| R10 | Purpose/recipient/schema mới kích hoạt review |

### 29.2. Thay đổi trong một sprint

Developer:

1. Thêm **recipient_personal_note** vào OrderEntity.
2. Đổi controller response từ DTO sang entity.
3. Bật debug HTTP logging.
4. Thêm consumer BI đọc cùng event.
5. Cho AI support nhận toàn ticket object.

Chức năng vẫn có thể chạy nhưng field mới có nguy cơ xuất qua API, log, event, BI và prompt.

### 29.3. Test phải thất bại ở đâu?

~~~text
P-LAB-01: New field has no review -> release gate requires review.
P-SHR-01: Partner response contains unapproved note -> FAIL.
P-LOG-01: Fake marker appears in HTTP debug logs -> FAIL.
P-AI-01: Prompt includes unrelated note -> FAIL.
P-MSK-01: Support DTO exposes raw field outside scope -> FAIL.
P-COL-01: Pickup collects new note without necessity -> FAIL.
~~~

### 29.4. Hướng sửa

- DTO và mapper allowlist theo tác vụ.
- Server-side assignment/record check.
- Không ghi raw body hoặc SQL parameter không cần.
- Label và purpose review cho field mới.
- Event contract cố định theo consumer.
- BI dùng projection/aggregate thay raw entity.
- AI context builder chỉ đọc trường cần.
- Thêm contract/integration tests vào CI.

### 29.5. Xử lý dữ liệu đã lộ trước khi có test

Fix code tương lai không tự xóa log, export, BI copy hoặc prompt history cũ. Cần xác định **phạm vi, người nhận, retention, quyền và xử lý sự cố** theo policy/nghĩa vụ thực. Test là một phần phòng ngừa tái diễn, không thay incident response.

### 29.6. Chuyển kiến trúc vẫn phải giữ invariant

Khi REST chuyển sang GraphQL, hoặc event broker/AI provider thay đổi, privacy invariants phải được test lại ở đường mới. PASS của adapter cũ không chứng minh adapter mới an toàn.

## 30. Ưu tiên test theo mức rủi ro

| Mức minh họa | Test | Thời điểm |
|---|---|---|
| CRITICAL | Cross-tenant raw data leak | PR, integration, pre-release |
| CRITICAL | Secret lộ qua log | Integration và config verification |
| HIGH | Partner đọc sai assignment | E2E |
| HIGH | Field mới tự xuất API/event | Contract gate |
| HIGH | Restore hồi sinh dữ liệu đã xóa | Rehearsal theo thay đổi |
| HIGH | BI export raw PII | ETL integration |
| MEDIUM | Aggregate grouping mới | Data product review |
| MEDIUM | JIT expiry/revocation | Integration và periodic checks |
| MEDIUM | Analytics SDK thêm thuộc tính | Upgrade gate |
| CONTEXTUAL | Thay wording giao diện không tác động dataflow | Functional/privacy review theo scope |

Các mức chỉ là **ví dụ**, không phải tiêu chuẩn bắt buộc. Ưu tiên dựa trên sensitivity, hậu quả, exposure, số bản ghi, lịch sử lỗi và khả năng khắc phục.

### 30.1. Tránh chỉ đếm số lượng test

Một test cross-tenant đúng thường giá trị hơn hàng chục test chỉ kiểm tra response 200. Theo dõi coverage theo **asset, field, boundary, recipient và invariant**, không chỉ tổng test count.

### 30.2. Test suite cần tiến hóa cùng data map

Khi xuất hiện broker mới hoặc service nhận dữ liệu mới, phải thêm điểm quan sát và test tương ứng; không giữ cố định scope chỉ vì suite cũ vẫn xanh.

## 31. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ test HTTP 200 | Không thấy field lộ | Negative assertions và contract |
| Chỉ test UI masking | API vẫn raw | Test payload ở server boundary |
| Unit PASS tức pipeline an toàn | Log/SDK/BI có thể rò | Integration + runtime |
| Expected lấy từ cùng policy sai | Oracle sai cùng implementation | Requirement matrix độc lập |
| Auto-update snapshot | Che regression | Review thay đổi contract |
| Chỉ test role hợp lệ | BOLA/cross-tenant | Actor A/B và wrong-record cases |
| Dữ liệu test quá đơn giản | Bỏ sót nested/free text | Synthetic edge cases |
| Marker vắng mặt tức mọi nơi an toàn | Sink chưa chạy | Confirm sink active, dataflow |
| Bỏ qua exception path | Error log raw | Test 4xx/5xx/retry |
| Trả field masked khi nên omit | Chia sẻ thừa | Output allowlist |
| Coi aggregate là anonymous | Small cells/differencing | Disclosure review |
| Copy production để test | Tạo bản sao dữ liệu nhạy cảm | Synthetic/ngoại lệ có duyệt |
| Soft delete được coi là purge | Raw vẫn trong store | Lifecycle verification |
| Chỉ xóa primary | Cache/backup còn | Known-copy map |
| Restore không cần test | Dữ liệu cũ tái xuất | Restore reconcile |
| Retention test sleep thời gian thật | Flaky | Inject Clock |
| Hardcode thời hạn pháp lý | Sai bối cảnh | Approved retention schedule |
| Consent hợp thức hóa mọi field | Thiếu necessity | Purpose–field review |
| Config SDK nói đã tắt PII | Payload khác dự kiến | Network contract tests |
| AI output không lộ là an toàn | Prompt/context đã chứa raw | Test retrieval/tool boundary |
| Test một lần trước release | Runtime drift | Continuous monitoring |
| Test result chứa raw response | Tạo bản sao mới | Redacted evidence |
| PASS = hoàn toàn compliant | Bỏ qua gap/oracle | Nêu scope, residual risk |
| Tắt test vì deadline | Mất guard | Fix/exception có owner |

## 32. Bài tập thực hành: xây privacy regression suite

**Bối cảnh:** Ứng dụng có các API:

~~~text
POST /orders/pickup
POST /orders/home-delivery
GET  /orders/{id}/summary
GET  /delivery/{orderId}/destination
GET  /reports/delivery-counts
POST /support/{ticketId}/ai-summary
~~~

Dataflow liên quan: Orders DB, cache, event broker, BI, log/APM, backup và partner.

Một PR:

- Thêm delivery_comment.
- Thay DTO bằng entity serialization.
- Thêm consumer BI.
- Nâng cấp analytics SDK.
- Sửa retention của địa chỉ.
- Mở rộng AI ticket context.

### 32.1. Yêu cầu

1. Viết ít nhất tám **privacy invariants**, ghi owner/purpose/field.
2. Tạo synthetic fixture với hai tenant, hai partner và nhiều đơn.
3. Kiểm tra pickup không thu/lưu địa chỉ và GPS history.
4. Kiểm tra BOLA khi Partner A truy cập đơn của B.
5. Kiểm tra output allowlist cho customer summary và BI.
6. Kiểm tra log/APM không chứa fake marker trong success/error.
7. Kiểm tra event không tự thêm delivery_comment.
8. Kiểm tra aggregate nhóm một người và truy vấn chồng lấn.
9. Kiểm tra retention bằng fake clock và nhiều purpose.
10. Kiểm tra deletion/replay và backup restore.
11. Kiểm tra AI prompt/retrieval không nhận dữ liệu ngoài scope.
12. Thiết kế CI gates theo rủi ro và danh sách evidence.
13. Nêu residual risks và cách xử lý bản sao cũ nếu phát hiện lộ.

### 32.2. Ma trận gợi ý

| Test | Hành động | Expected |
|---|---|---|
| T01 | Pickup gửi shipping_address thừa | Không persist/forward/log raw |
| T02 | Partner A đọc đơn của B | DENY |
| T03 | BI request raw customer_email | DENY |
| T04 | Entity thêm delivery_comment | DTO/event cũ không mở rộng |
| T05 | Exception có fake marker | Không xuất log/APM |
| T06 | Aggregate nhóm nhỏ | Disclosure policy áp |
| T07 | Truy vấn chồng lấn | Không bypass đơn giản |
| T08 | Token hết hạn | Deny logic và cleanup đúng |
| T09 | Replayed event sau delete | Không resurrect |
| T10 | Restore snapshot cũ | Reconcile trước khi phục vụ |
| T11 | AI truy xuất tenant khác | Context/tool không chứa dữ liệu đó |
| T12 | SDK gửi event analytics | Outbound đúng allowlist |

### 32.3. Gherkin minh họa

~~~gherkin
Feature: Privacy regression for order platform

  Scenario: Partner cannot view a different partner's destination
    Given partner A is authenticated
    And order B is assigned to partner B
    When partner A requests order B destination
    Then access is denied
    And the response contains no shipping address

  Scenario: Analytics receives approved aggregate only
    Given operations reporting is approved
    When a weekly report is produced
    Then only approved aggregate fields are returned
    And raw customer email is absent

  Scenario: Newly added field remains private by default
    Given delivery_comment is added to an internal order entity
    And it is not approved for existing consumers
    When OrderUpdated is published
    Then delivery_comment is absent from the event payload
~~~

### 32.4. Tiêu chí nghiệm thu bài tập

Bài hoàn thành khi có:

- Invariants liên kết tới policy, purpose, asset và owner.
- Test **điều được phép và điều bị cấm**.
- Synthetic fixture đầy đủ edge cases.
- Quan sát API, DB, event, log và lifecycle trong scope.
- Schema/SDK change làm đúng test fail khi privacy suy yếu.
- Backup/replay và quyền tenant được kiểm tra.
- Kết quả không chứa dữ liệu production thật.
- Báo cáo minh bạch về **những nơi chưa được kiểm chứng**.

## 33. Checklist triển khai Privacy regression test

- [ ] Có data inventory, category, sensitivity, owner và lineage.
- [ ] Mỗi purpose/recipient/field có quyết định necessity và access đã review.
- [ ] Privacy requirements được chuyển thành invariant cụ thể.
- [ ] Test oracle được quản lý độc lập, có version và owner.
- [ ] Effective policy runtime khớp version đang test.
- [ ] Thêm field/schema không tự mở rộng API/event/BI output.
- [ ] Collection test bao phủ conditional và forbidden fields.
- [ ] Backend ngăn mass assignment và không persist field thừa.
- [ ] Dùng actor/tenant/partner A/B để test BOLA và wrong-record.
- [ ] Purpose không chỉ dựa trên chuỗi tự khai từ client.
- [ ] Masking/omission được kiểm tra trong payload, không chỉ UI.
- [ ] Log, APM, SQL bind, metrics, error response được test bằng fake marker.
- [ ] Event, ETL, SDK, export có field allowlist.
- [ ] Aggregate được test small group, distinct contributor và differencing.
- [ ] Retention dựa trên business trigger và Clock có thể điều khiển.
- [ ] Dữ liệu hết hạn không còn dùng được trước khi purge xong.
- [ ] Deletion có retry, idempotence và verification theo known copies.
- [ ] Restore/replay không tái phơi dữ liệu đã xóa hoặc hạn chế.
- [ ] Test/staging ưu tiên synthetic, quản lý artifact và cleanup.
- [ ] AI/RAG/tool kiểm tra retrieval/context và authorization trước output.
- [ ] SDK/provider/recipient mới kích hoạt review, không tự được cấp quyền.
- [ ] CI/CD có gate cho các privacy regressions rủi ro cao.
- [ ] Test fail không bị auto-approve hoặc update snapshot thiếu review.
- [ ] Evidence ghi test ID, build, version, scope và observed sinks an toàn.
- [ ] PASS chỉ diễn giải theo phạm vi và oracle đã kiểm chứng.
- [ ] Runtime monitoring bổ sung dataflow khác môi trường test.
- [ ] Incident từ quá khứ được chuyển thành regression cases.
- [ ] Có owner xử lý gaps, false positives, flaky tests và policy drift.
- [ ] Content review, privacy impact và điều kiện pháp lý không bị thay thế bởi test tự động.

**Ghi nhớ:** **Privacy regression test** chuyển **privacy by design** thành những kiểm tra có thể chạy lại khi phần mềm thay đổi. Hãy kiểm tra cả **những hành động được phép** và đặc biệt **những dữ liệu không được thu, truy cập, log, chia sẻ, giữ hoặc tái tạo**, theo đúng field, record, purpose, recipient và vòng đời. Kết hợp **synthetic fixtures, policy có owner/version, kiểm thử đa tầng, CI gates, quan sát runtime và evidence trung thực** để giảm nguy cơ các kiểm soát phân loại, minimization, masking, least privilege, retention và deletion bị suy yếu sau mỗi bản phát hành.
