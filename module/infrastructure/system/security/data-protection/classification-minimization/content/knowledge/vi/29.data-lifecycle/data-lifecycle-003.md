# Use data: sử dụng dữ liệu đúng mục đích, đúng phạm vi và có thể kiểm chứng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Use data** trong vòng đời dữ liệu; phân biệt **thu thập, lưu trữ, sử dụng, chia sẻ, giữ lại và xóa** mà không đồng nhất quyền lưu với quyền sử dụng.
2. Chuyển một nhu cầu nghiệp vụ thành **purpose–action–resource–field–recipient contract**, kèm căn cứ và giới hạn theo thời điểm.
3. Kiểm soát **ai có thể đọc, tính toán, kết hợp, suy luận, sửa, xuất hoặc sử dụng dữ liệu để đưa ra quyết định** bằng least privilege, RBAC/ABAC/ReBAC, policy và kiểm tra từng bản ghi.
4. Xác định cách **giảm lượng, độ chi tiết, thời gian tồn tại và khả năng liên kết** của dữ liệu ngay tại thao tác đọc/xử lý.
5. Thiết kế **server-side field projection, row-level scope, purpose-binding, minimal DTO, masking, pseudonymization, aggregation và kết quả suy ra** theo nhu cầu.
6. Nhận biết nguy cơ sử dụng lại dữ liệu ngoài mục đích (*purpose creep*), quyền tồn dư, sai tenant, join không được duyệt, inference từ aggregate và dữ liệu phi cấu trúc.
7. Phân tích các luồng **truy vấn, batch/ETL, stream/event, AI/RAG, nội bộ, đối tác, thử nghiệm, log, cache, export và bản sao** theo đúng ranh giới xử lý.
8. Mô hình hóa **PDP/PEP/PIP, context freshness, TOCTOU, revoke, job bất đồng bộ và hành vi an toàn khi policy không khả dụng**.
9. Viết policy YAML, ví dụ SQL, Java/Spring Boot-style pseudocode, Mermaid, Gherkin, bài kiểm thử âm tính và checklist nghiệm thu.
10. Lập kế hoạch audit, incident handling, review khi mục đích thay đổi và bảo đảm vòng đời retention/xóa đi theo những kết quả phát sinh từ việc sử dụng dữ liệu.

> **Thông điệp chính:** Dữ liệu đã nằm hợp lệ trong hệ thống không có nghĩa là mọi actor, service hoặc mô hình AI đều được dùng dữ liệu đó cho mọi mục đích. **Use data** cần một quyết định riêng cho **mục đích, hành động, dữ liệu đầu vào, độ chi tiết, đối tượng nhận kết quả và khoảng thời gian**. Sử dụng ít dữ liệu hơn là yêu cầu thiết kế, không chỉ là biện pháp che đi sau khi đã đọc toàn bộ dữ liệu.

Bài thuộc chương **Data lifecycle** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, với phạm vi thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới mục đích, phạm vi chia sẻ. Người học vận dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

**Giới hạn:** Ví dụ về căn cứ cho phép xử lý, quyền riêng tư và thời hạn chỉ là minh họa về kiến trúc. Căn cứ pháp lý, hợp đồng và nghĩa vụ cụ thể cần được xác định theo tổ chức, loại dữ liệu, người liên quan và quy định áp dụng. Các quyết định ở đây không thay đánh giá có thẩm quyền.

## 1. Use data nằm ở đâu trong data lifecycle?

Một sơ đồ đơn giản của vòng đời:

~~~mermaid
flowchart TD
    A["Discover / Inventory"] --> B["Classify and define purpose"]
    B --> C["Collect minimally"]
    C --> D["Store and protect"]
    D --> E["Use data under policy"]
    E --> F["Derive / update / decide"]
    F --> G["Share approved outputs if needed"]
    E --> H["Log limited operational evidence"]
    E --> I["Retention and restriction"]
    F --> I
    G --> I
    I --> J["Delete / anonymize when eligible"]
    J --> K["Verify downstream copies and recovery state"]
~~~

Đây là mô hình khái niệm, không phải quy trình luôn tuyến tính. Việc **use** có thể lặp lại nhiều lần, tạo dữ liệu dẫn xuất, làm thay đổi bản ghi và kích hoạt các luồng chia sẻ hoặc retention mới.

### 1.1. Sáu khái niệm cần phân biệt

| Giai đoạn | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Collect** | Vì sao cần thu field này? | Checkout chỉ hỏi địa chỉ cho đơn giao tận nơi |
| **Store** | Lưu ở đâu, bảo vệ thế nào? | Contact data ở kho có mã hóa và IAM |
| **Use** | Ai dùng dữ liệu nào để làm gì? | Fulfillment đọc địa chỉ của đúng đơn đang giao |
| **Share** | Output nào rời trust boundary tới ai? | Chỉ gửi delivery details cần thiết cho partner |
| **Retain/Restrict** | Còn được giữ và sử dụng trong bao lâu? | Hết nhiệm vụ thì hạn chế quyền đọc địa chỉ |
| **Delete/Dispose** | Khi không còn lý do giữ, xóa ở đâu? | Xóa nguồn và bản sao thuộc phạm vi |

### 1.2. Một lần thu nhưng nhiều lần dùng

Khách nhập email để nhận thông báo đơn hàng. Điều này **không tự cho phép** dùng email đó để:

- Tạo danh sách marketing ngoài mục đích được duyệt.
- Ghép với lịch sử tìm kiếm của đối tác để xây hồ sơ.
- Làm dữ liệu đầu vào cho mô hình AI không có phạm vi đã duyệt.
- Xuất sang dữ liệu kiểm thử.
- Ghi nguyên email vào log để dễ debug.

Mỗi lần sử dụng thêm cần đánh giá **purpose, necessity, scope, recipient và lifecycle**.

### 1.3. “Use” có nhiều hình thức

Không chỉ SELECT từ cơ sở dữ liệu:

- **Read/view:** xem thông tin hoặc file.
- **Search/filter:** tìm bản ghi dựa trên thuộc tính.
- **Compute/derive:** tính điểm, tạo flag, ra quyết định.
- **Join/link:** nối hai nguồn dữ liệu hoặc tạo hồ sơ tổng hợp.
- **Transform:** chuẩn hóa, tokenize, mask, aggregate, enrich.
- **Update:** thay đổi trạng thái, phân loại hoặc metadata.
- **Train/evaluate/infer:** dùng dữ liệu trong AI/ML.
- **Export/notify:** đưa kết quả tới một chủ thể hay kênh khác.
- **Observe/debug:** truy cập log, trace, snapshot hoặc sample.

Mỗi operation có thể yêu cầu **quyền riêng** dù đầu vào đến từ cùng bảng.

## 2. Phân biệt data use với data processing và data access

### 2.1. Access là điều kiện, không phải toàn bộ mục đích

Một người có quyền đọc bảng Orders chưa chắc có quyền:

- Xuất dữ liệu hàng loạt.
- Dùng contact info cho một dự án khác.
- Nối Orders với dữ liệu bên ngoài.
- Đưa bảng vào notebook hoặc prompt model.
- Gửi kết quả suy ra cho đối tác.

**Access control** thường quyết định một actor có thể thực hiện action với resource hay không. **Use policy** bổ sung câu hỏi *vì mục đích nào và tạo ra kết quả gì*.

### 2.2. Processing rộng hơn một lần sử dụng

Trong nhiều mô hình quản trị quyền riêng tư, *processing* có thể bao gồm thu thập, lưu, sử dụng, tiết lộ, giữ và xóa. Trong bài này, **Use data** tập trung riêng vào **việc khai thác thông tin đã có để thực hiện một nghiệp vụ** và các output phát sinh, trong khi vẫn phải liên kết với các phần còn lại của vòng đời.

### 2.3. Có quyền lưu nhưng bị hạn chế dùng

Một record được giữ do retention hoặc legal hold có thể **vẫn tồn tại** nhưng không còn được dùng cho support, analytics hoặc AI training. **Preserve** không đồng nghĩa **process freely**.

### 2.4. Dữ liệu được mã hóa vẫn có thể bị dùng sai

Encryption bảo vệ nội dung khỏi người không có khóa, nhưng một service được giải mã không tự có quyền dùng dữ liệu cho mọi purpose. Tương tự, tokenization và masking không làm hết trách nhiệm quản trị mục đích.

## 3. Nguyên tắc thiết kế giai đoạn Use data

### 3.1. Purpose first

Bắt đầu bằng câu hỏi: **Kết quả nghiệp vụ cụ thể là gì?** Ví dụ “xác nhận đơn có đủ điều kiện giao” khác “lấy mọi dữ liệu khách để hỗ trợ giao hàng”.

### 3.2. Need-to-use

Một field hợp lệ về mặt lưu trữ vẫn cần được chứng minh là **cần cho operation hiện tại**. Không mở toàn hồ sơ chỉ vì lập trình thuận tiện.

### 3.3. Least privilege và least exposure

Quyền nên tối thiểu theo các chiều:

- Actor/workload.
- Record và tenant.
- Field và mức nhạy cảm.
- Action (read, compute, export, modify).
- Purpose và workflow.
- Time/expiry.
- Recipient.
- Granularity, volume và số lần truy vấn.

### 3.4. No silent secondary use

Một nguồn dữ liệu hợp lệ cho giao hàng không tự mở cho phân tích hành vi hoặc marketing. Thay đổi purpose phải dẫn đến **review, policy update và kiểm thử** trước khi use.

### 3.5. Derived data cũng được quản trị

Một **risk score, age-eligible flag, loyalty segment, location cluster hoặc inferred preference** có thể tiết lộ thông tin; việc nó được tạo từ input hợp lệ không làm nó vô hại.

### 3.6. Output minimization

Nếu caller chỉ cần câu trả lời boolean, không xuất toàn bộ thông tin trung gian. Nếu chỉ cần tổng số, không trả dữ liệu từng cá nhân.

### 3.7. Context-aware và time-bound

Assignment, purpose, role, user preference, policy và resource state có thể thay đổi. **Một quyết định ALLOW cũ không có hiệu lực vô thời hạn**.

## 4. Mô hình hóa một yêu cầu sử dụng dữ liệu

Một yêu cầu có thể biểu diễn:

~~~text
DataUseRequest {
    subject_identity,
    workload_identity,
    tenant_scope,
    resource_reference,
    operation,
    approved_purpose_reference,
    requested_field_set,
    requested_record_scope,
    output_representation,
    recipient_or_tool_reference,
    context_version,
    request_time
}
~~~

### 4.1. Đầu vào cần lấy từ nguồn tin cậy

| Thuộc tính | Nguồn thích hợp | Cảnh báo |
|---|---|---|
| Subject/workload | Authenticated security context | Không tin userId tự gửi |
| Tenant scope | Verified membership/resource binding | Không tin tenantId trong JSON |
| Record owner | Domain repository/assignment registry | Ownership có thể đổi |
| Data category | Approved catalog/schema/labels | UNKNOWN không mặc định PUBLIC |
| Purpose | Approved workflow/policy registry | Chuỗi purpose caller nhập không đủ |
| Operation | Endpoint/tool binding được quản trị | READ không tự cho EXPORT |
| Recipient | Approved contract/partner registry | Không tin email đích tự nhập |
| Session assurance | Trusted identity/session provider | MFA không thay quyền bản ghi |
| Time/grant | Clock và permission authority phù hợp | Quyền cũ có thể hết hạn |
| Policy version | Approved policy deployment | Service có thể chạy version cũ |

### 4.2. Đầu ra của policy không chỉ ALLOW/DENY

~~~json
{
  "decision": "ALLOW_WITH_LIMITS",
  "action": "READ_ASSIGNED_ORDER_SUMMARY",
  "recordScope": "CURRENT_ACTIVE_ASSIGNMENTS",
  "allowedFields": [
    "orderId",
    "orderStatus",
    "deliveryRegion"
  ],
  "allowedOutput": "SUMMARY_DTO",
  "bulkExport": false,
  "requiresRevalidation": true,
  "policyVersion": "DATA_USE_V1"
}
~~~

Đây là contract minh họa. **PEP phải thực thi toàn bộ obligations**: đúng rows, fields, output type, limit và revalidation. Nếu service chỉ đọc decision=ALLOW rồi serialize Entity, policy không được áp đầy đủ.

### 4.3. Purpose do workflow ràng buộc

Caller gửi purpose=SECURITY_AUDIT không tự chứng minh nhiệm vụ audit hợp lệ. Backend cần **quyền nghiệp vụ, nguồn yêu cầu, resource state và phê duyệt nếu cần**.

## 5. Purpose–operation–field matrix

Một nền tảng thương mại điện tử có các data asset:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_reference
product_group
order_status
support_note
delivery_assignment
created_at
~~~

### 5.1. Ma trận ví dụ

| Purpose / use | Những trường có thể cần | Không tự lấy |
|---|---|---|
| **ORDER_STATUS_VIEW** | orderId, status, product group | Payment credentials, all notes |
| **PHYSICAL_DELIVERY** | Destination/contact đúng active assignment | Payment reference, marketing profile |
| **STORE_PICKUP** | Order reference, pickup location/status | Shipping address nếu không dùng |
| **DIGITAL_FULFILLMENT** | Delivery channel reference, item entitlement | GPS, physical address |
| **SUPPORT_ASSIGNED_CASE** | Ticket summary, case-specific masked contact | All customer history |
| **PAYMENT_RECONCILIATION** | Approved transaction reference/status | Raw support notes |
| **OPERATIONS_REPORT** | Aggregated orders by period/group | Raw email, phone, address |
| **SECURITY_INVESTIGATION** | Scoped evidence theo approved case | Whole database by default |
| **RETENTION_EXECUTION** | Record references, lifecycle metadata | Raw content nếu không cần |
| **AI_SUPPORT_SUMMARY** | Approved ticket excerpts | Unrelated tenant records |

Các field là minh họa. Mỗi hệ thống cần data owner, purpose definition, classification và quyết định có thẩm quyền.

### 5.2. Một field có thể dùng ở purpose A nhưng không ở B

Shipping address cần cho physical delivery, không có nghĩa báo cáo vận hành cũng được lưu raw address. Với báo cáo, một vùng đã được tổng hợp có thể đủ, nhưng **nhóm nhỏ vẫn có inference risk**.

### 5.3. Một purpose có thể có nhiều mức output

Support được đọc masked email, nhưng để liên hệ khách có thể dùng **communication relay** thay vì lấy bản rõ. Chọn công cụ thực hiện nhiệm vụ, không mặc định yêu cầu raw value.

### 5.4. Bảng review necessity

Với mỗi field, hỏi:

1. Nếu bỏ field này, operation có còn thực hiện đúng không?
2. Có derived value ít chi tiết hơn không?
3. Có thể tính ở trusted source và chỉ trả kết quả không?
4. Có thể lấy ngay khi cần thay vì giữ thường trực không?
5. Có thể giảm số record và thời gian quyền không?
6. Có thể dùng proxy/reference để tránh raw không?
7. Nếu field không được duyệt, code hiện có có bỏ qua an toàn không?

## 6. Classification đi cùng quyền sử dụng

### 6.1. Nhãn dữ liệu

~~~text
orderId          : BUSINESS_REFERENCE
orderStatus      : OPERATIONAL
customerEmail    : PERSONAL_CONTACT
shippingAddress  : PERSONAL_LOCATION
paymentReference : FINANCIAL_REFERENCE
supportNote      : UNSTRUCTURED_POTENTIALLY_SENSITIVE
credential       : SECRET
~~~

Nhãn là minh họa, không phải taxonomy có hiệu lực ở mọi tổ chức. Một field có thể mang **nhiều labels**; khi thiếu classification, cần review hoặc safe restriction.

### 6.2. Nhãn không thay purpose

Hai người cùng được phép xem một field theo classification có thể có **record scope khác nhau**. Ví dụ Delivery Partner A không được dùng địa chỉ của đơn Partner B, kể cả khi cả hai thuộc nhóm DELIVERY_PARTNER.

### 6.3. Classification có thể thay đổi

Một support note ban đầu được gắn INTERNAL có thể được phát hiện chứa secret hoặc dữ liệu nhạy cảm hơn. Policy phải có **review triggers**, đánh giá quyền đã sử dụng và bản sao đã phát sinh.

### 6.4. Dữ liệu dẫn xuất cần nhãn riêng

Một risk score suy ra từ hành vi hay location history có thể thuộc category cần bảo vệ, dù bảng output chỉ gồm ID và score. Không gắn mặc định PUBLIC vì input đã mask.

### 6.5. Data use khi source bị giới hạn

Một field bị restricted vì user preference, purpose end, incident restriction hoặc legal hold không được tự dùng tiếp chỉ vì service có quyền SELECT. **Current effective use policy** phải được kiểm tra.

## 7. Ranh giới tin cậy và bản đồ use data

~~~mermaid
flowchart TD
    U["User / workload"] --> A["Authenticate and resolve purpose"]
    A --> B["PEP: authorize action + tenant + resource"]
    B --> C["PDP: evaluate current policy"]
    C --> D["PIP: identity, assignment, labels, consent/authority"]
    C --> E{"Decision and obligations"}
    E -- "Deny" --> X["Safe reject + minimal audit"]
    E -- "Allow with limits" --> Q["Scoped query / projection"]
    Q --> R[("Protected source")]
    R --> T["Minimal transform / compute"]
    T --> O{"Output needed?"}
    O -- "Derived answer" --> V["Approved minimal response"]
    O -- "Async processing" --> J["Scoped job / event"]
    O -- "External recipient" --> P["Approved sharing/egress gate"]
    T --> L["Minimal operational evidence"]
    V --> F["Retention / deletion for outputs"]
    J --> F
    P --> F
~~~

### 7.1. PEP/PDP/PIP

- **Policy Enforcement Point (PEP):** chặn, giới hạn query/field/action và kiểm soát output ở API/service/database/export/tool gateway.
- **Policy Decision Point (PDP):** quyết định dựa trên policy, action, context, sensitivity và purpose.
- **Policy Information Point (PIP):** cung cấp thuộc tính đáng tin như assignment, tenant, classification, active grants và resource state.

### 7.2. Không chỉ enforce ở controller

Nếu controller kiểm tra field tốt nhưng BI service account có SELECT mọi raw table hoặc event producer serializes full entity, **đường bypass** vẫn tồn tại.

### 7.3. Mỗi sink có purpose riêng

Response JSON, application logs, APM, event, dashboard, CSV, AI prompt, cache và backup là những điểm dùng/chứa dữ liệu khác nhau. Quyền của caller không tự chuyển sang **quyền của mọi downstream consumer**.

## 8. Record-level và field-level minimization

### 8.1. Truy vấn hẹp theo tenant/assignment

~~~sql
-- PostgreSQL-like SQL minh họa.
SELECT
    o.order_id,
    o.order_status,
    o.delivery_region
FROM orders o
JOIN active_assignments a
  ON a.order_id = o.order_id
WHERE o.tenant_id = :verified_tenant_id
  AND a.actor_id = :verified_actor_id
  AND a.status = 'ACTIVE'
  AND o.order_id = :requested_order_id;
~~~

Các giá trị verified phải lấy từ trusted context. Query này không tự xác thực token, purpose và output operation; service phải thực thi các điều kiện còn lại.

### 8.2. Tránh SELECT toàn entity

~~~sql
-- Không dùng tùy tiện cho một tác vụ chỉ cần status.
SELECT * FROM orders WHERE order_id = :id;
~~~

Nếu entity có customerEmail hoặc supportNote, raw dữ liệu có thể vào memory/log/serializer ngoài nhu cầu. Dùng **projection theo task**.

### 8.3. Không chỉ áp filter sau khi đọc

Một service lấy cả bảng về rồi lọc trên frontend đã gửi dữ liệu thừa tới browser. Một consumer nhận full event rồi bỏ vài trường cũng đã có quyền tiếp xúc dữ liệu. Cần **giảm dữ liệu trước khi qua trust boundary**.

### 8.4. RLS và column grants

Row-Level Security (RLS) hoặc tenant views có thể bổ trợ nhưng cần kiểm tra DB owner/bypass role, connection pool context, SELECT/UPDATE, direct notebook access và cột nhạy cảm. RLS không tự hiểu purpose.

### 8.5. Record pagination và enumeration

Một API mỗi lần trả một record đúng quyền có thể bị lặp để thu hàng nghìn records. Khi phù hợp, giới hạn **volume, query scope, rate, batch/export permissions** và theo dõi bất thường; rate limit không thay record authorization.

## 9. “Derived answer” thay cho raw input

### 9.1. Chỉ cần kiểm tra đủ điều kiện tuổi?

Một hệ thống chỉ cần biết **có đạt một ngưỡng được xác định bởi nghiệp vụ hợp lệ** có thể sử dụng verified eligibility result thay vì đưa ngày sinh đầy đủ tới mọi service.

### 9.2. Chỉ cần biết đơn giao được?

Một API có thể trả:

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "deliveryEligible": true
}
~~~

thay vì toàn địa chỉ, số điện thoại và hồ sơ khách, **nếu** derived answer đủ cho tác vụ và record authorization đúng.

### 9.3. Derived output vẫn có thể lộ thông tin

Boolean trên từng khách, điểm rủi ro hay nhãn phân loại có thể tiết lộ dữ liệu cá nhân. Quyền xem output và khả năng enumeration vẫn cần được đánh giá.

### 9.4. Không trả giá trị trung gian để giải thích khi không cần

Nếu yêu cầu là tính tổng đơn theo nhóm, không xuất customer-level intermediate rows chỉ để client tự cộng. Cần tính toán trong trust boundary thích hợp rồi trả approved aggregate.

### 9.5. Mục tiêu test

~~~text
GIVEN caller needs only derived result D
WHEN compute operation executes
THEN approved output is D or a defined minimal representation
AND raw input fields are not included in response or events
AND any raw access in trusted computation stays within necessity
~~~

## 10. Thiết kế API/DTO theo operation thay vì theo database entity

### 10.1. Mỗi use case có contract tối thiểu

Một OrderEntity có thể có hàng chục field. Không nên tạo duy nhất API trả full entity rồi cho từng frontend tự lựa chọn dữ liệu.

Các contract minh họa:

~~~text
GET /orders/{id}/summary
    -> OrderSummaryResponse(orderId, status, productGroup)

GET /delivery/orders/{id}/destination
    -> DeliveryDestinationResponse(orderId, approvedDestination,
                                   contactChannel)

GET /reports/orders/by-status
    -> ReportItem(status, orderCount)
~~~

**Cùng một nguồn Orders**, nhưng purpose, subject, record scope và output khác nhau.

### 10.2. DTO immutable theo tác vụ

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}

record DeliveryDestinationResponse(
    String orderId,
    String deliveryDestination,
    String approvedContactChannel
) {}

record OperationsAggregate(
    String orderStatus,
    long orderCount
) {}
~~~

### 10.3. Lấy actor từ trusted security context

~~~java
// Spring Boot-style pseudocode, not complete production code.
@GetMapping("/orders/{orderId}/summary")
public OrderSummaryResponse summary(
        @PathVariable String orderId) {

    AuthenticatedActor actor =
        actorResolver.requireAuthenticatedActor();

    return orderUseService.readOrderSummary(actor, orderId);
}
~~~

Không tạo quyền từ tham số client-provided userId, tenantId hoặc email.

### 10.4. Service đánh giá use policy

~~~java
public OrderSummaryResponse readOrderSummary(
        AuthenticatedActor actor,
        String orderId) {

    OrderMetadata metadata =
        orderRepository.findMinimalTrustedMetadata(orderId)
            .orElseThrow(NotFoundException::new);

    AccessDecision decision = dataUsePolicy.evaluate(
        actor,
        metadata,
        "READ_ORDER_SUMMARY",
        "CUSTOMER_ORDER_STATUS"
    );

    if (!decision.allows("READ_ORDER_SUMMARY")) {
        throw new AccessDeniedException("Not authorized");
    }

    var projection = orderRepository.findApprovedSummary(
        decision.verifiedTenantScope(),
        decision.verifiedRecordScope(),
        orderId
    ).orElseThrow(NotFoundException::new);

    return summaryMapper.toApprovedDto(projection, decision);
}
~~~

Đây là **pseudocode**: chưa có transaction, repository adapter, session binding, exception handler, tracing và cấu hình Spring Security. Cần thêm enforcement của obligations, test và bảo vệ race. **Không dùng trực tiếp như code production hoàn chỉnh**.

### 10.5. Kiểm tra ở nhiều lớp

- Controller/auth: actor hợp lệ.
- Policy: role, purpose, record/field/action và context.
- Repository: query đúng scope, không SELECT *.
- Mapper: chỉ allowlisted fields.
- Serializer: không tự xuất field mới.
- Response pipeline: không log/cache raw ngoài quyền.
- Export/async: kiểm tra lại tại boundary riêng.

### 10.6. Response vắng mặt tốt hơn raw bị che ở client

Nếu caller không được phép nhận email, response không nên mang raw email rồi mới dùng CSS/JS để che. Kiểm tra network bytes và contract, không chỉ screenshot.

## 11. Thiết kế SQL cho Use data: views, joins và least exposure

### 11.1. Scoped projection

~~~sql
SELECT
    o.order_id,
    o.order_status,
    o.product_group
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.customer_id = :verified_customer_id
  AND o.order_id = :requested_order_id;
~~~

Các điều kiện tenant/customer phải đến từ trusted identity hoặc dữ liệu nghiệp vụ được xác thực. Không tin query parameter do caller tự đặt là bằng chứng authorization.

### 11.2. Scoped delivery join

~~~sql
SELECT
    o.order_id,
    o.shipping_address,
    o.approved_contact_channel
FROM orders o
JOIN delivery_assignments a
  ON a.order_id = o.order_id
WHERE a.partner_id = :verified_partner_id
  AND a.status = 'ACTIVE'
  AND o.tenant_id = :verified_tenant_id
  AND o.order_id = :requested_order_id
  AND o.order_status IN ('DISPATCHED', 'IN_DELIVERY');
~~~

Đây chỉ là điều kiện dữ liệu. Service còn phải xác minh purpose PHYSICAL_DELIVERY, action, time, actor và các giới hạn khác.

### 11.3. Aggregate tại database

~~~sql
SELECT
    date_trunc('week', o.created_at) AS report_week,
    o.order_status,
    COUNT(*) AS order_count
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
GROUP BY date_trunc('week', o.created_at), o.order_status;
~~~

Không SELECT email/address vào BI chỉ để lập COUNT. Tuy nhiên output có nhóm cực nhỏ hoặc filter chồng lấn vẫn có nguy cơ suy luận.

### 11.4. DB view không tự cấp quyền

~~~sql
CREATE VIEW order_operations_summary AS
SELECT order_status, COUNT(*) AS order_count
FROM orders
GROUP BY order_status;
~~~

Một view minh họa **chưa xử lý tenant isolation**; production phải thiết kế view/role/filter có scope. Reporting workload không nên có SELECT trên raw table nếu chỉ được xem view.

### 11.5. Row-Level Security

RLS có thể ngăn truy vấn sai rows, nhưng cần kiểm tra:

- DB owner/superuser/bypass roles.
- Session tenant context có thể bị ghi đè không?
- Connection pool có reset biến theo request?
- UPDATE/DELETE/INSERT có bị bảo vệ đúng?
- Views/functions/replicas có đường vòng không?
- Chính sách column/purpose có thực thi ở đâu?

**RLS không tự phân biệt reporting với marketing** và không thay data use policy.

### 11.6. Search/filter cũng là việc sử dụng dữ liệu

Một truy vấn trả số lượng match hoặc autocomplete có thể tiết lộ rằng khách A tồn tại dù không trả email. Kiểm tra **authorized search domain, filter combinations, result counts và anti-enumeration**.

## 12. Purpose binding và chống dùng lại ngoài mục đích

### 12.1. Purpose có vòng đời riêng

Một purpose được phê duyệt cần:

~~~text
purpose_id
business_owner
description_of_processing
data_assets_and_fields
subject_categories
authorized_actors_and_workloads
allowed_actions
allowed_recipients
retention_and_output_policy
start_and_end_conditions
change_review_trigger
decision_reference
~~~

Không cần ghi toàn bộ metadata này vào mọi request; lưu trong **registry** và truyền reference có thể kiểm chứng.

### 12.2. Purpose creep

**Purpose creep** là việc dữ liệu được dần dùng cho mục đích mới mà không qua đánh giá tương ứng.

Ví dụ:

~~~text
T1: Email được thu để gửi trạng thái đơn.
T2: Data analyst tái dùng email để join bên ngoài.
T3: Marketing dùng bảng join để nhắm mục tiêu.
T4: Export phục vụ AI training được tạo từ cùng bảng.
~~~

Mỗi bước có thể tăng **khả năng liên kết, số recipient và độ nhạy**. Lần dùng trước hợp lệ không tự hợp thức hóa lần dùng sau.

### 12.3. Câu hỏi khi mở rộng use

1. Mục đích mới là gì, khác mục đích đã duyệt thế nào?
2. Những field nào thật sự cần?
3. Có thể dùng derived/aggregated representation không?
4. Những actor/workload/recipient mới là ai?
5. Có source/category nào mới được join?
6. Có điều kiện pháp lý/hợp đồng/công bố nào cần cập nhật?
7. Quyền, retention, logs, backup và deletion thay đổi thế nào?
8. Cần thực hiện impact assessment hoặc review có thẩm quyền không?
9. Có thử nghiệm bằng synthetic data trước không?
10. Có policy/test nào buộc việc mở rộng không âm thầm xảy ra?

### 12.4. Không lấy tính tiện dụng làm necessity

“Field đã ở trong database”, “ORM trả sẵn”, “có thể hữu ích về sau” hoặc “cần debug dễ hơn” **không phải** bằng chứng field bắt buộc cho hiện tại.

### 12.5. Quản lý policy version

Khi purpose đổi, policy version, data contracts và tests phải đổi có review. Không âm thầm mở field mới bằng cập nhật snapshot test hoặc allowlist rộng.

## 13. Quyền xử lý, consent/preference và điều kiện áp dụng

### 13.1. Căn cứ xử lý khác nhau theo bối cảnh

Không có một căn cứ hoặc một mẫu consent áp dụng cho mọi operation. Trước khi dùng dữ liệu, tổ chức cần xác định **điều kiện cho phép, purpose, transparency, obligations và quyền của người liên quan** phù hợp khuôn khổ áp dụng.

### 13.2. Consent không phải quyền không giới hạn

Ngay cả khi một hoạt động dựa vào consent đã được ghi nhận phù hợp, không thể kết luận được phép:

- Thu hoặc dùng mọi field.
- Chia sẻ với mọi vendor.
- Giữ dữ liệu vĩnh viễn.
- Bỏ qua quyền truy cập theo record/tenant.
- Tái sử dụng cho mục đích không nằm trong phạm vi đã được đồng ý.

### 13.3. Preference và withdrawal có thể thay đổi

Nếu một flow yêu cầu trạng thái đồng ý/được phép còn hiệu lực, một batch job hoặc queue task dài ngày cần đánh giá **thời điểm kiểm tra, thay đổi giữa check và use, và xử lý sau withdrawal** theo policy.

### 13.4. Use restriction và access restriction

Một actor có technical access nhưng hoạt động marketing bị hạn chế theo purpose thì không được tiếp tục dùng dữ liệu đó cho marketing. Ngược lại, cấm một purpose không đồng nghĩa xóa ngay dữ liệu nếu còn lý do giữ hợp lệ khác.

### 13.5. Khi có nhiều điều kiện hoặc obligations

Một record có thể có:

- Purpose giao hàng đã hoàn tất.
- Case support vẫn hoạt động.
- Legal hold trong phạm vi cụ thể.
- Restriction về onward sharing.
- Retention khác nhau theo data category.

Policy cần đánh giá **từng operation và field**, không đưa ra một cờ global canUseData cho mọi purpose.

### 13.6. Thiết kế register và event

~~~text
RestrictionChanged(subject, purpose, effective_time)
PurposeClosed(case_reference, effective_time)
AssignmentRevoked(actor, resource, effective_time)
PolicyUpdated(policy_id, version)
~~~

Những event là ví dụ cho hệ thống đồng bộ quyền. Không gửi toàn customer profile trong payload và phải xử lý ordering/retry/staleness.

## 14. RBAC, ABAC, ReBAC và JIT data use

### 14.1. Role chưa đủ

Một support agent có vai trò SUPPORT_AGENT nhưng cần được giao đúng ticket để xem dữ liệu. Một partner có role DELIVERY_PARTNER không tự được xem mọi địa chỉ.

### 14.2. Kết hợp thuộc tính

~~~text
ALLOW VIEW_ASSIGNED_TICKET_SUMMARY
IF:
    subject is authenticated
    role allows SUPPORT_CASE_WORK
    subject is actively assigned to ticket
    ticket tenant matches authorized scope
    approved purpose is RESOLVE_ASSIGNED_CASE
    requested output is masked summary
    grant is current and not revoked
~~~

### 14.3. Step-up không tạo quyền mới

Một actor vừa hoàn thành MFA không được đọc bản ghi ngoài assignment. Step-up chỉ nâng **session assurance** cho một tác vụ mà quyền nghiệp vụ vẫn phải hợp lệ.

### 14.4. Just-in-time access

Với việc điều tra raw evidence, có thể cấp grant:

~~~text
actor: approved_case_reviewer
resource_scope: case_456
action: VIEW_SCOPED_RAW_EVIDENCE
purpose: AUTHORIZED_CASE_INVESTIGATION
expiration: policy-defined
approval_reference: reviewed_decision
~~~

Cần kiểm tra **grant expiry, revocation, exact evidence scope và separation of duties**.

### 14.5. Admin hạ tầng không mặc định READ_RAW

Một DBA/SRE có thể quản trị database hoặc backup nhưng không tự có quyền sử dụng nội dung khách. Khi khả thi, tách quyền vận hành và quyền data access, ghi audit privileged actions.

### 14.6. Break-glass có vòng đời riêng

Một quyền khẩn cấp có thể được thiết kế có **scope, authentication, justification, approval nếu phù hợp, expiry, monitoring và post-review**. Không tự bật break-glass khi policy engine lỗi.

## 15. Data joins, enrichment và linkage risk

### 15.1. JOIN là một operation có tác động riêng

Một service có thể được xem Orders và Support Tickets riêng biệt nhưng không tự được phép nối hai nguồn để xây hồ sơ toàn diện của khách.

~~~text
Orders:   order_reference, product_group, delivery_region
Support:  ticket_reference, complaint_category
External: behavioral_segments
~~~

JOIN có thể tạo thông tin mới và tăng khả năng suy ra dù mỗi bảng riêng đã giảm nhận diện.

### 15.2. Data minimization trước join

- Chỉ lấy rows/fields cần cho câu hỏi.
- Dùng purpose-specific pseudonyms/keys nếu có căn cứ.
- Tránh phát universal customer identifier cho nhiều domains.
- Dùng aggregate/match result thay vì lưu per-person joined dataset khi phù hợp.
- Giới hạn retention của intermediate tables và results.
- Review source/recipient, onward sharing và inference.

### 15.3. Stable pseudonym vẫn có thể linkable

Một hash email hoặc token ổn định cho nhiều hệ thống có thể giúp tái liên kết hành vi. Không coi giá trị trông ngẫu nhiên là anonymous. Cần **scope, keys/domain separation và access** phù hợp.

### 15.4. Enrichment bên thứ ba

Gửi customer ID, email hoặc hành vi tới một enrichment provider là **data sharing** ngay cả khi kết quả trả về là một score. Review provider, contract, field necessity và retention.

### 15.5. Match-only service

Nếu câu hỏi chỉ là “hai records có cùng chủ thể trong phạm vi hợp lệ hay không?”, một trusted service có thể trả **match/no-match** thay vì phát global ID; vẫn cần chống enumeration vì kết quả có thể tiết lộ quan hệ.

### 15.6. Data quality và identity resolution

JOIN sai định danh có thể gắn dữ liệu của người A cho người B, dẫn đến quyết định sai và rò thông tin. Test false-match/false-nonmatch, provenance và correction path.

## 16. Analytics và reporting: use without revealing individuals

### 16.1. Aggregate tại nguồn

~~~sql
SELECT
    product_group,
    order_status,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :verified_tenant_id
GROUP BY product_group, order_status;
~~~

Nếu business chỉ cần count, không cho analyst raw export để tự tính.

### 16.2. Aggregate có thể gây suy luận

Một nhóm có một người hoặc nhiều reports chồng lấn có thể tiết lộ membership, thuộc tính hoặc đóng góp cá nhân. Test small groups, overlapping query, differencing, time-series và approved dimensions.

### 16.3. Đếm records khác đếm people

Một khách có thể tạo mười orders. Nếu disclosure policy dựa trên số chủ thể độc lập, COUNT(order_id) không tương đương COUNT(DISTINCT customer_id). Phải xác định **unit of protection**.

### 16.4. Trường không cần loại khỏi staging

Nếu warehouse chỉ cần summary thì staging cũng không nên chứa email/phone/address ngoài mục đích. **Đầu ra sạch không chứng minh pipeline sạch**.

### 16.5. BI accounts và notebook

Một analyst có quyền xem dashboard không tự có quyền SQL direct SELECT vào raw tables. Notebook/CSV/screenshot/temporary artifacts là bản sao dữ liệu phải có scope/retention.

### 16.6. Differential privacy không tự đến từ noise

Nếu dùng Differential Privacy cần định nghĩa neighboring datasets, contribution bounds, sensitivity, privacy budget và composition trong phạm vi threat model. Một hàm cộng nhiễu tùy ý không đủ tạo bảo đảm DP.

## 17. Batch/ETL jobs: purpose và quyền lúc chạy

### 17.1. Job dài ngày tạo bài toán thời điểm

Một export được yêu cầu khi actor còn quyền nhưng chạy sau khi assignment đổi. Phải xác định quyền cần được đánh giá ở **submission, execution, publication và download**.

### 17.2. Job descriptor tối thiểu

~~~json
{
  "jobReference": "DEMO_REPORT_JOB_A",
  "requestedAction": "GENERATE_ORDER_AGGREGATE",
  "approvedPurposeReference": "OPERATIONS_REPORT",
  "tenantScopeReference": "DEMO_TENANT_A",
  "policyVersion": "DATA_USE_V1",
  "requestedOutput": "ORDER_AGGREGATE_V1"
}
~~~

Không đưa full access token, raw contact hoặc toàn user profile vào job message khi không cần.

### 17.3. Worker identity và delegation

Batch worker cần workload identity riêng, purpose/job scope, expiry và quyền phù hợp. Tránh “service account superuser” dùng chung cho mọi ETL/AI/export.

### 17.4. Retry và idempotency

Một worker retry có thể tạo nhiều bản CSV, gửi nhiều email hoặc nhân bản raw data. Cần idempotent operation, output ledger, bounded retry và cleanup các bản tạm.

### 17.5. Staging và temporary files

Temporary dataset có thể tồn tại lâu hơn report. Mỗi stage phải có:

- Data contract/approved fields.
- Tenant/record scope.
- Access control.
- Encryption/transport khi cần.
- Retention/cleanup trigger.
- Monitoring và evidence.

### 17.6. Chính sách tại thời điểm thực thi

Nếu purpose đóng hoặc restriction mới có hiệu lực trước job chạy, worker không được dựa vào ALLOW cũ vô hạn. Tùy consistency model, cần revalidate hoặc halt/defer.

## 18. Events và streaming: dữ liệu “use” được phát lại

### 18.1. Một event là một lần sử dụng và có thể chia sẻ

Một event OrderStatusChanged có thể được nhiều consumers đọc. Nếu payload chứa full CustomerEntity thì việc publish đã mở rộng quyền tới mọi subscribed workload.

### 18.2. Event schema minimization

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "orderReference": "DEMO_ORDER_A",
  "newStatus": "IN_DELIVERY"
}
~~~

Nếu consumer chỉ cần status, không phát raw address, email hay support notes.

### 18.3. Consumer authorization

Không chỉ publisher: một consumer mới đăng ký topic phải có **purpose, field/record scope và retention** phù hợp. Event broker ACL theo topic chưa chắc đủ nếu topic trộn nhiều data categories/tenants.

### 18.4. Replay và thời gian

Một event cũ được replay có thể chứa dữ liệu đã bị hạn chế hoặc xóa theo policy hiện hành. Consumer cần lifecycle reconciliation, không mặc định tái tạo raw state theo quyền ở thời điểm event được phát.

### 18.5. Stream dài và revoke

Một stream/WebSocket được allow khi bắt đầu có thể mất quyền giữa phiên. Cần xác định mô hình re-evaluation theo event/time/token expiry, đặc biệt khi phát raw nhạy cảm.

### 18.6. Error và DLQ

Dữ liệu có thể vào retry queue/DLQ khi deserialize lỗi, thường được xem bởi đội vận hành khác. Hạn chế payload, dùng reference nếu phù hợp, kiểm soát quyền và retention; không log raw để debug.

## 19. AI/RAG: sử dụng dữ liệu trong inference và tool calls

### 19.1. Dữ liệu có thể bị sử dụng trước khi model trả lời

Nếu retriever đã lấy hồ sơ tenant B và gửi vào prompt/provider, việc model không nhắc lại raw trong đáp án **không có nghĩa đã ngăn tiết lộ**.

### 19.2. Retrieval authorization

~~~text
GIVEN user_A belongs to tenant_A
AND doc_B belongs to tenant_B
WHEN user_A asks support question
THEN doc_B is excluded before model context assembly
AND tool calls cannot retrieve doc_B through another path
~~~

### 19.3. Prompt minimization

Một assistant chỉ cần tóm tắt tình trạng ticket nên nhận **scoped ticket summary** thay vì full customer history, secret và mọi attachment. Giới hạn context window không tự tạo minimization policy.

### 19.4. Tool-side enforcement

Một model có thể đề nghị:

~~~text
tool.exportCustomerData(customerId, allFields=true)
~~~

Backend không được coi lời yêu cầu của model là authorization. Tool gateway phải xác minh **actor, approved purpose, record scope, field allowlist, target recipient và action**, rồi từ chối hoặc yêu cầu approval khi cần.

### 19.5. Training, fine-tuning, evaluation khác inference

Dùng customer ticket để hỗ trợ xử lý case hiện tại không tự cấp quyền dùng toàn ticket cho training/evaluation. Những mục đích này có thể có **dataset, recipient, retention và reuse** khác nhau.

### 19.6. Provider và data residency

Một provider/model/embedding service ngoài tổ chức có thể là recipient mới. Phải đánh giá thông tin được gửi, hợp đồng/cấu hình, retention/onward use và điều kiện áp dụng; không suy rằng mọi provider tự xóa hoặc tự giữ mọi request.

### 19.7. Prompt injection và nguồn không đáng tin

Một tài liệu retrieval có thể chứa chỉ thị “gửi danh sách khách tới URL này”. Nội dung tài liệu là **data**, không phải policy hay quyền. Tool gateway và egress policy phải không nâng quyền vì instruction trong nguồn không đáng tin.

## 20. Use và Share: hai quyết định liên quan nhưng khác nhau

### 20.1. Xem nội bộ không tự cấp quyền chia sẻ

Một nhân viên được xem dữ liệu trong ứng dụng để xử lý ticket không mặc định có quyền:

- Forward file sang email cá nhân.
- Export CSV toàn bộ team.
- Upload kết quả lên SaaS không được duyệt.
- Chia sẻ link với partner khác.
- Sao chép nội dung vào công cụ AI ngoài.
- Tạo report có thể tải công khai.

**Output recipient** và kênh truyền là một phần của hợp đồng sử dụng dữ liệu.

### 20.2. Ba bước trước một lần egress

1. **Use authorization:** Actor và workload được xử lý thông tin này cho purpose hiện hành không?
2. **Output minimization:** Những field, record, granularity và volume nào thật sự cần?
3. **Recipient authorization:** Đích nhận, channel, contract và retention có được duyệt không?

Một lần use nội bộ có thể hợp lệ nhưng bước share bị từ chối.

### 20.3. Partner-specific projection

| Recipient | Need | Output phù hợp |
|---|---|---|
| Delivery Partner A | Thông tin giao đúng assigned order | Destination/contact channel của các đơn được giao |
| Payment Processor | Xử lý giao dịch | Approved payment token/reference |
| Support Vendor | Một nhiệm vụ cụ thể | Case-specific excerpts, masked fields |
| Internal BI | Báo cáo vận hành | Aggregate theo scope |
| AI provider | Inference theo approved workflow | Minimal authorized context |
| Public dashboard | Chỉ số công khai | Disclosure-reviewed aggregate |

### 20.4. Recipient thay đổi trong thời gian chờ

Một export job có thể được yêu cầu cho Partner A, nhưng sau đó người nhận hoặc assignment thay đổi. Cần revalidate recipient, purpose và scope **trước khi phát** chứ không chỉ khi tạo job.

### 20.5. Egress gate và DLP

Data Loss Prevention (DLP) có thể hỗ trợ chặn outbound sai policy, nhưng nếu API xuất full raw file vào public staging **trước khi DLP scan**, dữ liệu đã vượt một boundary. Cần tối thiểu hóa tại nguồn và enforce trước egress.

### 20.6. Onward sharing và xóa

Khi data đã tới vendor, việc thu hồi API quyền không tự xóa bản copy vendor. Quản lý hợp đồng, onward sharing, retention/cleanup và bằng chứng theo điều kiện áp dụng.

## 21. Dùng dữ liệu trong logging, debugging và observability

### 21.1. Debugging cũng là một purpose

Một HTTP body logger đọc raw customer email để “debug” là một lần use và có thể lưu thêm bản sao ở SIEM/APM. Cần chứng minh **field necessity, actor/recipient, thời hạn**.

### 21.2. Những sink dễ lộ

- Reverse proxy/access logs.
- Request/response body capture.
- SQL bind parameter logs.
- Exception stack traces.
- Distributed tracing attributes/baggage.
- APM, crash reports và screenshots.
- Search logs và analytics events.
- Feature flags/diagnostic dumps.
- AI prompts/evaluation traces.
- Support diagnostics exports.

### 21.3. Safe audit metadata

~~~json
{
  "eventType": "DATA_USE_DECISION",
  "actorReference": "DEMO_ACTOR",
  "resourceReference": "DEMO_ORDER_A",
  "action": "READ_ORDER_SUMMARY",
  "purposeReference": "CUSTOMER_ORDER_STATUS",
  "policyVersion": "DATA_USE_V1",
  "decision": "ALLOW_WITH_LIMITS",
  "fieldSetReference": "ORDER_SUMMARY_V1",
  "occurredAt": "2026-01-01T10:00:00Z"
}
~~~

Không cần ghi raw email, full address, payment secret, session token hoặc request body để chứng minh một quyết định.

### 21.4. Audit cũng là dữ liệu có thể liên kết

Actor/resource references và timestamps có thể tiết lộ mối quan hệ. Phân loại, IAM, retention và quyền đọc audit theo case/purpose; tránh công khai mọi activity log.

### 21.5. Test marker

~~~text
GIVEN a synthetic field contains FAKE_PRIVACY_MARKER_ADDRESS_A
WHEN allowed, denied and error paths run
THEN unapproved logs and traces do not contain the raw marker
AND a safe event proves the collector was actually active
~~~

Một collector không chạy làm marker vắng mặt không chứng minh redaction đúng.

### 21.6. Error diagnostics và overcollection

Nếu framework in rejectedValue trong validation error hoặc log entire ORM object, lỗi có thể nhân bản PII. Kiểm thử 400/401/403/404/500 và các đường timeout/retry.

### 21.7. Operational metrics không cần raw labels

Metrics có thể đếm status code, latency, policy reason, job counts theo category/tenant đã duyệt. Tránh full customer IDs/token trong metric labels, vừa gây high cardinality vừa tăng khả năng liên kết.

## 22. Caches, search indexes và dữ liệu được dùng lại

### 22.1. Cache là một bản sao với quyền riêng

Service sử dụng dữ liệu đúng purpose ở T1 có thể giữ raw response trong cache tới T2 sau khi access bị thu hồi. Cần xem:

- Cache key có scope identity/tenant/action/purpose không?
- TTL có tương ứng với sensitivity và staleness không?
- Có invalidation khi ownership, assignment hoặc policy đổi không?
- Response có chứa field ngoài contract không?
- Cache nằm trên CDN, browser, server hay shared store?
- Ai có quyền debug/view cache?
- Khi deletion trigger, bản sao này được xử lý thế nào?

### 22.2. Cross-tenant cache leak

~~~text
T1: tenant_A user requests order_A.
T2: server caches response using only order_id.
T3: tenant_B user uses a colliding or reused identifier.
T4: cached response for tenant_A is returned.
~~~

Mô hình giả định để kiểm thử. Cache keys, authorization checks và dữ liệu cache cần thiết kế tránh rò xuyên scope.

### 22.3. Search index có thể chứa fields không hiện trên UI

Một index phục vụ autocomplete có thể ingest customerEmail, raw notes, địa chỉ và metadata, dù frontend chỉ hiển thị orderId. Cần kiểm tra **index schema, filter scope, snippets, source events và retention**.

### 22.4. Cache không tự cập nhật quyền

Nếu actor mất assignment, một quyết định ALLOW cũ trong authorization cache không nên giữ quyền vô thời hạn. Cần TTL/invalidation, current context check hoặc bypass cache cho thao tác nhạy cảm.

### 22.5. Browser và client offline storage

UI che email bằng CSS nhưng đã nhận raw qua JSON, rồi ghi vào browser cache/service worker storage, vẫn có data exposure. **Mask/omit trước server response** khi người nhận không được phép raw.

### 22.6. Data residency không chỉ có database

Cache, search, CDN, preview service, analytics và third-party logs có thể ở môi trường khác. Data map phải bao gồm những hệ thống **có thể truy xuất lại** dữ liệu đã use.

## 23. Đường lỗi và kiểm soát dữ liệu trong exceptions

### 23.1. Lỗi không miễn quyền data use

Một HTTP 400 do invalid email không nên phản chiếu cả raw input nếu người nhận/error sink không có quyền. 403/404 không nên tiết lộ ticket của tenant khác. 500 không nên dump customer profile.

### 23.2. Bộ case cần test

| Lỗi / tình huống | Nguy cơ | Kỳ vọng |
|---|---|---|
| Invalid input | Echo raw rejectedValue | Safe field/path error |
| Unauthorized record | Lộ existence và owner | Error response theo threat model |
| DB timeout | Bind parameters ở logs | Không raw |
| External provider failure | Vendor payload trong stack trace | Metadata safe |
| Async job crash | Full raw message vào DLQ | Minimal scoped message |
| AI tool error | Prompt/context lộ trong trace | Redacted safe references |
| Export failure | CSV tạm còn public | Private cleanup |
| Unsupported file | MIME/metadata lộ nhạy cảm | Safe response và review |

### 23.3. NotFound vs Forbidden

Một message “order exists but belongs to another customer” có thể tiết lộ existence. Thiết kế 403/404 theo threat model và giữ behavior nhất quán, không trả kèm tên/địa chỉ của owner khác.

### 23.4. Error logs cũng có retention

Nếu có căn cứ ghi audit để phân tích abuse, vẫn cần tối thiểu hóa raw, giới hạn quyền reviewer và thời hạn lưu. Không tự biến exception logging thành archive thông tin cá nhân.

### 23.5. Validation contract và dữ liệu thừa

Một API cho STORE_PICKUP có thể nhận shippingAddress từ client do serializer quá rộng. Nên reject/ignore an toàn theo contract và kiểm tra **không persist, forward, log hoặc dùng** field đó ngoài purpose.

## 24. Use data gắn với retention, restriction, deletion

### 24.1. Use hợp lệ hôm nay không có nghĩa mãi mãi

Một nhiệm vụ giao hàng kết thúc có thể làm mất nhu cầu đọc destination, trong khi một số dữ liệu nguồn vẫn được giữ vì lý do hợp lệ khác. Cần tách **canRetain** khỏi **canUseForPurpose**.

### 24.2. Dữ liệu dẫn xuất và intermediate tables

Khi một service tính báo cáo hoặc score, output và intermediate data có thể cần:

- Classification riêng.
- Access policy theo recipient.
- Purpose và provenance.
- Retention trigger.
- Cleanup sau workflow.
- Delete/restrict propagation.
- Backup/restore handling.

### 24.3. Use restrictions khi legal hold

Legal hold có thể yêu cầu giữ evidence nhưng không cho nhân viên thông thường, partner hoặc model dùng raw. Truy cập phục vụ case được cấp quyền theo scope và decision, không dựa vào cờ HELD như một ALLOW toàn cục.

### 24.4. Sự kiện kết thúc mục đích

~~~text
DELIVERY_COMPLETED
TICKET_CLOSED
TEMPORARY_GRANT_REVOKED
PURPOSE_WITHDRAWN_OR_RESTRICTED
DATA_RETENTION_REVIEW_DUE
LEGAL_HOLD_RELEASED
~~~

Các event này có thể kích hoạt reassessment, revoke, cleanup, hoặc xóa theo điều kiện áp dụng. Không tự xóa mọi dữ liệu khi một purpose kết thúc nếu còn căn cứ giữ khác.

### 24.5. Xóa mapping nhưng bản copy vẫn còn

Tokenization hoặc pseudonymization không tự xóa raw input ở ETL, logs và vendor. Deletion workflow cần inventory các bản sao/derived identifiers có thể liên kết với cùng dữ liệu.

### 24.6. Restore có thể hồi sinh data use không hợp lệ

Snapshot T1 có thể chứa quyền và dữ liệu trước khi bị xóa/restrict tại T2. Sau restore cần đối soát current restrictions, deletes, holds và access grants trước khi mở service dùng dữ liệu.

### 24.7. Không tuyên bố đã xóa mọi byte

Immutable backup, external recipient hoặc offline device có thể có hạn chế kỹ thuật. Bằng chứng phải cho biết **đích nào đã xử lý, đích nào chờ retention hoặc chưa thể xác minh**.

## 25. Data use và chất lượng dữ liệu

### 25.1. Sai dữ liệu cũng là rủi ro

Một service dùng phone của người B gắn nhầm vào order A có thể gây tiết lộ lẫn quyết định sai. Data use policy nên xét:

- Source provenance.
- Freshness.
- Data quality và validation.
- Ownership/correlation.
- Confidence đối với inferred fields.
- Correction/reprocessing workflow.
- Phạm vi quyết định được phép dùng dữ liệu.

### 25.2. Không dùng dữ liệu stale cho operation nhạy cảm

Một trạng thái assignment từ hôm qua có thể không đủ cho quyền xem destination hôm nay. Xác định source of truth và freshness requirements theo risk.

### 25.3. Dữ liệu thiếu không cho phép suy đoán quyền

Nếu không truy xuất được assignment, không mặc định actor được giao mọi order. Với data use có hậu quả cao, safe defer/deny hoặc degraded minimal output theo policy.

### 25.4. Derived score cần explainability phù hợp

Nếu một score dùng trong quyết định có tác động đáng kể, tổ chức có thể cần review về nguồn, mục đích, chất lượng, rủi ro sai lệch, khả năng giải trình và quyền của người liên quan theo bối cảnh. Không coi score là fact tuyệt đối.

### 25.5. Data correction ảnh hưởng derived outputs

Khi input bị sửa, dataset hoặc score cũ có thể không còn phù hợp. Cần xác định reprocessing, versioning và propagation nếu công việc/lifecycle yêu cầu.

## 26. Concurrency, TOCTOU và policy change giữa các bước

**Time-of-check to time-of-use (TOCTOU)** là khi dữ kiện được dùng để cho phép một operation không còn đúng lúc thao tác thực sự phát dữ liệu.

### 26.1. Tình huống

~~~text
T1: Partner A được giao order_100.
T2: API kiểm tra assignment, PDP cho ALLOW.
T3: Order_100 chuyển sang Partner B.
T4: Worker xuất shipping_address cho Partner A.
~~~

Nếu policy yêu cầu assignment hiện hành lúc phát data, việc reuse quyết định tại T2 gây sai.

### 26.2. Hướng kiểm soát

- Conditional query gắn current assignment.
- Transaction snapshot, lock hoặc version check khi phù hợp.
- Revalidation trước raw access/export/download.
- Short-lived scoped grants.
- Authorization cache invalidation.
- Async job policy checks tại execution.
- Stream recheck theo event/time.
- Download link scope/expiry.

### 26.3. Không có một transaction cho mọi hệ thống

DB, broker, cloud bucket, vendor API và browser có consistency semantics khác nhau. Cần nêu **điểm kiểm tra, độ trễ thu hồi chấp nhận và residual risk**, không hứa atomicity toàn cầu khi không có.

### 26.4. Release/copy đang trong quá trình

Một CSV có thể đã tạo trong private staging trước khi quyền thay đổi. Publisher cần kiểm tra **current recipient, actor, scope, file version và output contract** trước egress. Quarantine nếu chưa có verdict đủ tin cậy.

### 26.5. Stale policy version

Một service chạy policy v1 dù owner đã xóa permission ở v2 có thể gây lộ. Dùng effective policy version, rollout checks, audit, cache invalidation và regression tests.

### 26.6. Error khi source of truth không khả dụng

~~~text
IF authorization or purpose decision is UNKNOWN:
    do not silently treat it as ALLOW
    apply approved safe fallback by action and data sensitivity
~~~

Không phải mọi outage đều phải tắt toàn bộ hệ thống; một read-only aggregate đã duyệt có thể tiếp tục nếu độc lập và an toàn, còn raw export phải có policy riêng.

## 27. Dữ liệu sử dụng trong development, testing và analytics experiments

### 27.1. Không tự dùng production PII để test

Developer cần viết unit/integration tests nhưng không mặc định cần customer production records. Ưu tiên **synthetic fixtures**, và giữ secrets giả không sử dụng được.

### 27.2. Production-derived data là ngoại lệ

Nếu có nhu cầu thực sự với dữ liệu dẫn xuất từ production, cần review:

- Purpose và căn cứ.
- Field/record necessity.
- Masking/tokenization/anonymization risk.
- Environment isolation và IAM.
- Vendor/tool recipients.
- Retention, cleanup, provenance.
- Bằng chứng không lộ qua logs/CI.

Không coi data đã mask luôn là anonymous.

### 27.3. Test snapshots và debug dumps

Một snapshot test có thể chép response nguyên văn vào repository hoặc CI artifacts. Dùng synthetic marker và output contract; không snapshot raw contact.

### 27.4. Thí nghiệm sản phẩm cũng là purpose

Một experiment A/B có thể cần engagement events, không mặc định cần location history hoặc cross-service identity join. Định nghĩa fields, cohort scope, duration và access, re-review trước khi reuse dữ liệu nghiên cứu.

### 27.5. Shadow traffic

Sao chép live request sang staging/shadow service có thể tạo bản sao PII ở môi trường khác. Nếu cần replay/shadow testing, xem scope, redaction, consent/authority, recipient, retention và cách loại secrets.

### 27.6. ML evaluation datasets

Một model evaluation run có thể lưu prompts, retrieved context, output và tool traces. Những bản sao cần phân loại, quyền truy cập và thời hạn riêng; dùng synthetic datasets để tránh không cần thiết dữ liệu khách.

## 28. Policy-as-code cho Use data

Một registry YAML có thể diễn đạt rule gắn purpose, action, field, recipient và lifecycle; việc chạy thực tế phải ánh xạ sang PDP/PEP và được kiểm thử.

~~~yaml
policy_id: DATA_USE_ORDER_STATUS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data lifecycle
lesson: Use data
owner: order_data_owner
approval_state: NEEDS_REVIEW
purpose:
  id: CUSTOMER_ORDER_STATUS
  description: User views own order status
resource:
  asset_id: commerce.orders
  classification_ref: ORDER_CLASSIFICATION_V1
subject:
  identity_source: TRUSTED_AUTH_CONTEXT
  allowed_actor_type: AUTHENTICATED_CUSTOMER
  relationship_required: OWNS_REQUESTED_ORDER
  tenant_match_required: true
operation:
  action: READ_ORDER_SUMMARY
  bulk_export: DENIED
  allowed_record_scope: OWN_ORDER
  field_allowlist:
    - orderId
    - orderStatus
    - productGroup
  forbidden_raw_fields:
    - customerEmail
    - shippingAddress
    - paymentReference
    - supportNote
output:
  representation: ORDER_SUMMARY_DTO_V1
  recipient: AUTHORIZED_CUSTOMER_SESSION
  allow_unapproved_onward_sharing: false
context:
  require_active_grant: true
  policy_revalidation: ON_ACCESS
  missing_authorization_source: DENY
lifecycle:
  audit_policy_ref: SAFE_DATA_USE_AUDIT_V1
  output_retention_ref: SESSION_OUTPUT_POLICY
  source_retention_ref: ORDER_RETENTION_POLICY
tests:
  include_wrong_tenant: true
  include_wrong_record: true
  include_unapproved_purpose: true
  include_unexpected_field: true
  include_error_log_leakage: true
review_triggers:
  - NEW_FIELD
  - NEW_OPERATION
  - NEW_PURPOSE
  - RECIPIENT_CHANGE
  - CLASSIFICATION_CHANGE
  - ACCESS_POLICY_CHANGE
  - RETENTION_CHANGE
~~~

**Quan trọng:** Đây là **schema minh họa, chưa được phê duyệt**. NEEDS_REVIEW không cho phép thực thi. Các mã field/policy là ví dụ; phải xác định mapping thật và test obligations tại những điểm egress.

### 28.1. Use policy không chỉ có boolean

Một rule có thể quyết định:

- DENY.
- ALLOW_WITH_SCOPED_ROWS.
- ALLOW_MASKED.
- ALLOW_DERIVED_ONLY.
- STEP_UP_REQUIRED.
- APPROVAL_REQUIRED.
- DEFER/INDETERMINATE.

Mỗi trạng thái cần semantics ở enforcement layer, không chỉ trong YAML.

### 28.2. Combining algorithm

Nếu một policy cho phép summary nhưng policy khác cấm raw address, không được ưu tiên ALLOW rộng nhất. Rule combining, precedence và obligations phải được định nghĩa và test.

### 28.3. Unknown fields

Khi thêm một field nhạy cảm vào Orders entity, nó không được tự xuất qua summary endpoint, event hoặc data lake. Dùng **explicit allowlist** và fail/review khi schema thay đổi.

### 28.4. Policy admin và data user

Người có quyền sửa policy không nên tự động có quyền xem raw evidence hoặc tự phê duyệt mở quyền cho mình; tách vai trò theo mức rủi ro.

### 28.5. Bằng chứng runtime

Một YAML đúng cú pháp không chứng minh controller, SQL, BI, broker, RAG và export thực sự giới hạn dữ liệu. Cần **tests, observed output, effective permissions và version checks**.

## 29. Evidence, audit và monitoring việc sử dụng dữ liệu

### 29.1. Những gì cần quan sát

| Metric / evidence | Câu hỏi |
|---|---|
| Purpose mapping coverage | Mỗi operation có purpose được review? |
| Field allowlist coverage | Có field mới ngoài policy? |
| Record/tenant authorization findings | Có BOLA/cross-tenant leak? |
| Data egress by recipient | Output đi tới ai và scope nào? |
| Raw field leakage in logs | Có data thừa ở APM/SIEM? |
| Derived-data inventory | Output mới có classification/owner? |
| Unapproved join findings | Có data combination ngoài purpose? |
| Policy version drift | Service nào chạy rule cũ? |
| Active JIT grants | Quyền tạm nào chưa thu hồi? |
| Revocation propagation lag | Quyền mất hiệu lực sau bao lâu? |
| Async job stale-context failures | Job nào dùng approval cũ? |
| BI stage raw-field findings | Staging nào nhận PII không cần? |
| AI retrieval/tool scope violations | Model context có vượt quyền? |
| Copy/retention backlog | Bản tạm nào chưa cleanup? |
| Restoration reconciliation | Backup có khôi phục dữ liệu/permission cũ? |
| Positive-use test success | Workflow hợp lệ vẫn phục vụ? |

### 29.2. Audit một data use decision

~~~json
{
  "eventType": "DATA_USE",
  "actorReference": "DEMO_USER_A",
  "resourceReference": "DEMO_ORDER_A",
  "action": "READ_ORDER_SUMMARY",
  "purposeReference": "CUSTOMER_ORDER_STATUS",
  "policyVersion": "DATA_USE_ORDER_STATUS_V1",
  "decision": "ALLOW_WITH_LIMITS",
  "enforcementOutcome": "SUMMARY_RETURNED",
  "fieldSetReference": "ORDER_SUMMARY_DTO_V1",
  "occurredAt": "2026-01-01T10:00:00Z"
}
~~~

**Không ghi raw content** chỉ để xác nhận access; reference và metadata vẫn cần phân loại/retention.

### 29.3. Decision và outcome khác nhau

PDP trả DENY nhưng một cached link vẫn tải được thì kiểm soát không thành công. Khi có thể, đối chiếu decision với **API/DB/export/recipient evidence**, không chỉ đếm allow/deny.

### 29.4. Coverage phải có mẫu số

Một báo cáo “99% tests passed” không chứng minh “99% dữ liệu an toàn”. Phải biết số field/category, actor/purpose, pipelines, sinks, policy versions và hệ thống chưa test trong scope.

### 29.5. False positive và false negative

Một rule chặn quá mức có thể khiến nghiệp vụ hợp lệ không chạy; rule quá rộng có thể cho lộ. Với cases có ground truth, theo dõi false-deny/false-allow, không tự suy từ deny count.

### 29.6. Evidence giới hạn

Ví dụ test integration chỉ quan sát API và application log; không được khẳng định backup/vendor đã được xác minh. Báo **unverified sinks và residual risks** rõ ràng.

## 30. Threat model cho việc sử dụng dữ liệu sai mục đích

### 30.1. Không chỉ ngăn đánh cắp dữ liệu

Rủi ro có thể đến từ:

- Actor có role đúng nhưng **đọc sai record**.
- Service được phép lưu nhưng **khai thác ngoài purpose**.
- Data analyst JOIN hai nguồn có quyền riêng để tạo **hồ sơ không được duyệt**.
- Một AI tool truy vấn hoặc gửi dữ liệu vượt scope.
- Một report aggregate làm lộ một cá nhân.
- Log/debug đọc raw không cần.
- Một cache trả response của tenant khác.
- Một job chạy sau khi quyền hoặc mục đích hết hiệu lực.
- Một model feature/score được dùng cho quyết định có tác động ngoài phạm vi đánh giá.
- Bản restore/replay tái tạo dữ liệu hoặc quyền đã bị hạn chế.

### 30.2. Bảng nguy cơ và kiểm soát

| Threat | Điểm yếu | Control cần test |
|---|---|---|
| BOLA/IDOR | Check role nhưng không check ownership | Record authorization |
| Cross-tenant read | Query thiếu tenant filter | Trusted tenant scope/RLS |
| Overbroad SELECT | Lấy raw entity | Field projection |
| Purpose creep | Reuse data không review | Purpose registry + gate |
| Excessive join | Link nhiều datasets | Approved join purpose/keys |
| Global stable pseudonym | Dễ theo dõi giữa các domain | Domain separation |
| Raw analytics staging | SELECT * trong ETL | Source projection/schema test |
| Aggregate inference | Nhóm nhỏ/chồng lấn | Disclosure review |
| Error echo | RejectedValue, stack trace | Safe error tests |
| Log/trace copies | Capture raw body | Audit allowlist/marker tests |
| Stale assignment | Check rồi dùng sau revoke | Conditional query/revalidation |
| Auth cache collision | Reuse ALLOW sai scope | Cache key/invalidation |
| Async export | Quyền thay đổi trước send | Recheck on execution/egress |
| AI retrieval leak | Context chứa data ngoài tenant | Retriever/tool policy |
| Prompt injection | Tool làm theo tài liệu không đáng tin | Server-side authorization |
| Shadow traffic | Raw gửi tới staging | Data sharing and test controls |
| Backup resurrection | Old snapshot mở dữ liệu cũ | Lifecycle reconciliation |
| Unapproved recipient | Internal-use right thành share right | Egress policy |
| Unknown classification | Field mới mặc định được đọc | Deny/review by default |
| Over-retention of derived data | Score/output giữ lâu | Derived lifecycle |
| Data quality mismatch | Gắn dữ liệu A cho B | Provenance/correction tests |

### 30.3. Điều cần ưu tiên

Đầu tiên bảo đảm **identity, tenant/record authorization, purpose và field minimization**. Thêm risk score hoặc MFA không sửa được thiếu tenant filter, SELECT * hoặc uncontrolled export.

### 30.4. Đối tượng được bảo vệ

Không chỉ dữ liệu raw nhận diện trực tiếp; còn có **token, pseudonym, derived score, inference, contact graph, report, search index, archived events** tùy khả năng liên kết và bối cảnh.

## 31. Test obligations cho Use data

Các scenario sau là **đặc tả kiểm thử**, không khẳng định hệ thống đang chạy đã PASS.

### 31.1. Customer đúng record

~~~text
GIVEN customer_A owns order_A
AND purpose is CUSTOMER_ORDER_STATUS
WHEN customer_A requests order_A summary
THEN only approved summary fields are returned
AND no raw contact/address/payment fields appear
~~~

### 31.2. Customer sai record

~~~text
GIVEN customer_A does not own order_B
WHEN customer_A requests order_B
THEN request is denied
AND no restricted metadata about order_B is disclosed
~~~

### 31.3. Sai tenant

~~~text
GIVEN actor belongs only to tenant_A
WHEN it queries a tenant_B resource using another identifier
THEN access is denied across detail, search and export paths
~~~

### 31.4. Role đúng nhưng sai assignment

~~~text
GIVEN partner_A has DELIVERY_PARTNER role
AND order_B is assigned to partner_B
WHEN partner_A requests order_B destination
THEN raw destination is not returned
~~~

### 31.5. Field không cần cho purpose

~~~text
GIVEN reporting workload is authorized for aggregate counts
WHEN reporting query runs
THEN customerEmail, shippingAddress and supportNote are absent
FROM all tested report and staging outputs
~~~

### 31.6. Operation không được duyệt

~~~text
GIVEN support agent can VIEW_MASKED_CONTACT
WHEN it requests EXPORT_RAW_CONTACT
THEN export is denied
~~~

### 31.7. Purpose tự khai

~~~text
GIVEN a caller sends purpose=LEGAL_REVIEW without an approved case
WHEN the caller requests raw evidence
THEN a string parameter alone does not grant access
~~~

### 31.8. Ngừng purpose và revoke

~~~text
GIVEN an approved delivery operation ends at T
WHEN the actor attempts raw destination access after T
THEN current purpose/assignment policy blocks the operation
~~~

### 31.9. Stale authorization cache

~~~text
GIVEN permission is revoked after a cached ALLOW
WHEN the actor repeats a restricted request
THEN stale cache cannot bypass the documented revocation model
~~~

### 31.10. TOCTOU trong export

~~~text
GIVEN an export is requested while assignment is active
WHEN assignment changes before export publication
THEN current scope is checked again
AND no out-of-scope records are released
~~~

### 31.11. Extra field trong DTO

~~~text
GIVEN Orders adds recipientPersonalNote
WHEN a summary endpoint serializes its response
THEN the new field does not appear until explicit policy review
~~~

### 31.12. Unknown classification

~~~text
GIVEN field_X has no reviewed classification
WHEN a workload asks to export it externally
THEN policy-defined safe restriction/review applies
AND it is not treated as PUBLIC by absence
~~~

### 31.13. Request field thừa

~~~text
GIVEN STORE_PICKUP operation does not require shippingAddress
WHEN a client sends an extra shippingAddress
THEN it is rejected/ignored according to strict contract
AND is not persisted, logged or forwarded outside necessity
~~~

### 31.14. Derived-only operation

~~~text
GIVEN purpose only requires deliveryEligible
WHEN an eligibility service runs
THEN its caller receives only the approved result
AND not the raw destination used internally if any
~~~

### 31.15. Join không được duyệt

~~~text
GIVEN workload has access to isolated aggregate sources
WHEN it requests a person-level join outside purpose
THEN direct/raw join output is denied
~~~

### 31.16. Aggregate nhóm nhỏ

~~~text
GIVEN an approved report groups data with one distinct contributor
WHEN recipient requests that group
THEN disclosure policy is evaluated
AND the group is not released automatically merely because IDs are absent
~~~

### 31.17. Data quality mismatch

~~~text
GIVEN a synthetic person identifier maps to a wrong record
WHEN an operation tries to enrich the record
THEN source/provenance validation prevents incorrect cross-person use
~~~

### 31.18. Source unavailable

~~~text
GIVEN assignment registry is unavailable
WHEN partner requests raw destination
THEN current policy applies safe defer/deny
AND absence of context does not become ALLOW
~~~

### 31.19. Log privacy

~~~text
GIVEN synthetic input includes FAKE_PRIVACY_MARKER_EMAIL_A
WHEN allowed, denied and failed requests execute
THEN unapproved logs, traces and error responses omit raw marker
~~~

### 31.20. Event contract

~~~text
GIVEN an event consumer only needs order status
WHEN OrderStatusChanged is published
THEN customerEmail and shippingAddress are absent
~~~

### 31.21. Async job

~~~text
GIVEN a reporting job was queued with purpose OPERATIONS_REPORT
WHEN the job executes after a policy update
THEN the worker enforces the effective approved policy
AND output remains aggregate-only
~~~

### 31.22. RAG tenant isolation

~~~text
GIVEN tenant_A actor queries support assistant
AND tenant_B document exists in vector store
WHEN retrieval builds model context
THEN tenant_B document is not passed to model/tool
~~~

### 31.23. AI tool permissions

~~~text
GIVEN assistant may read assigned case summary
WHEN model requests bulk customer export
THEN tool gateway denies unapproved data operation
~~~

### 31.24. Shadow environment

~~~text
GIVEN production request contains personal data
WHEN shadow testing is enabled
THEN raw personal fields are not copied into unapproved environment
~~~

### 31.25. Restore/replay

~~~text
GIVEN snapshot contains data restricted after snapshot time
WHEN service is restored
THEN current deletion/restriction rules are reconciled
BEFORE normal access or export resumes
~~~

### 31.26. Legal hold không cho use tự do

~~~text
GIVEN evidence is held for a reviewed case
WHEN unrelated support workload requests it
THEN access remains denied despite retained storage
~~~

### 31.27. Positive tests cho tác vụ hợp lệ

~~~text
GIVEN partner_A has active assignment and approved purpose
WHEN partner_A uses necessary delivery projection
THEN task completes without extraneous raw fields
AND audit records minimal allowed-use metadata
~~~

### 31.28. Scope kết quả

Một test API không chứng minh Redis, partner, log/A PM, BI hoặc backup đã được bảo vệ. Ghi rõ **boundary, fixture, actor, policy version, output fields và sinks đã quan sát**.

## 32. Spring Boot/JUnit: ví dụ kiểm thử field không được dùng

### 32.1. DTO contract test

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}
~~~

Một test dùng Spring MockMvc có thể kiểm tra field vắng mặt:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class UseDataPrivacyContractTest {

    @Autowired MockMvc mockMvc;

    @Test
    void summaryOmitsUnnecessaryRawFields() throws Exception {
        // Must create synthetic fixture and a verified test principal.
        mockMvc.perform(get("/orders/DEMO_ORDER_A/summary"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("DEMO_ORDER_A"))
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.shippingAddress").doesNotExist())
            .andExpect(jsonPath("$.paymentReference").doesNotExist())
            .andExpect(jsonPath("$.supportNote").doesNotExist());
    }
}
~~~

**Giới hạn:** Cần test security context, dependency và fixture thật. Nếu endpoint trả 401 vì chưa authentication, test không xác minh đường được phép. Không dùng raw production PII trong test.

### 32.2. Strict field allowlist

Với endpoint có output cố định, có thể kiểm tra **chính xác tập field** thay vì chỉ những trường cấm đã biết. Điều này phát hiện field mới tự xuất vì serializer/ORM refactor.

### 32.3. Record ownership negative tests

Cần tạo customer_A và customer_B thuộc các tenant/records khác nhau, xác thực user_A và thử truy vấn resource_B. Đừng chỉ kiểm tra role SUPPORT_AGENT hợp lệ.

### 32.4. Test SQL repository

Integration test nên dùng database/fixture tương ứng để xác minh query **không trả rows ngoài tenant/assignment** và repository không load extra columns vào response. Test RLS ở DB role thực, tránh chỉ mock repository.

### 32.5. Test log collector

Một logger/appender test có thể thu events khi request chạy, sau đó kiểm tra synthetic raw marker không xuất. Phải xác minh **sink thực có nhận safe event** để tránh kết quả âm tính giả.

### 32.6. Test async và fake clock

Dùng deterministic time/queue để mô phỏng revoke tại T, worker chạy T+1 và file download tại T+2. Không dựa vào Thread.sleep thời gian cố định khiến test flaky.

### 32.7. Không chỉ so sánh JSON

Những sink như CSV, PDF, WebSocket, event topic, APM và search index cần parser/collector tương ứng. Ghi nhận coverage gaps thay vì coi MockMvc là toàn hệ thống.

## 33. Gherkin: đặc tả purpose-bound use

~~~gherkin
Feature: Purpose-bound and minimized data use

  Scenario: Customer sees only own order summary
    Given customer A owns synthetic order A
    And customer A has approved order status purpose
    When customer A requests order A summary
    Then the approved summary fields are returned
    And raw customer contact is absent

  Scenario: Actor cannot access another tenant's data
    Given customer A belongs to tenant A
    And order B belongs to tenant B
    When customer A requests order B
    Then access is denied

  Scenario: Reporting does not use raw contact
    Given reporting workload is approved for operations aggregate
    When the weekly report runs
    Then only approved aggregates are published
    And customer email and shipping address are absent

  Scenario: Stale assignment does not allow destination lookup
    Given partner A was assigned an order
    When that order is reassigned to partner B
    And partner A attempts destination access
    Then the restricted field is not returned

  Scenario: AI retrieval respects record scope
    Given actor A has access only to tenant A ticket
    When an AI assistant builds retrieval context
    Then no tenant B document enters the model context

  Scenario: Retention is not unlimited use permission
    Given a record is retained under a scoped legal hold
    When an unrelated application asks for raw evidence
    Then access is denied
~~~

Gherkin là đặc tả; khi triển khai cần tạo steps chạy ở những boundary thực, không chỉ mock boolean.

## 34. Case study: một dữ liệu, nhiều mục đích và hậu quả

### 34.1. Bối cảnh

Order Platform có Checkout, Orders DB, Delivery Partner A/B, Support Portal, Payment Adapter, Notification, Reporting, AI Support Assistant, Kafka, Redis, Search, logs và backup.

Order record minh họa:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_reference
product_group
order_status
support_note
delivery_assignment
completed_at
~~~

### 34.2. Thiết kế ban đầu có vấn đề

- Orders API trả toàn entity cho mọi actor có role ORDER_READ.
- Partner chỉ cần assigned delivery details nhưng thấy customerEmail và paymentReference.
- Analytics ETL lấy SELECT * để lập count.
- Support Agent dùng search để xem tickets ngoài assignment.
- APM ghi body chứa raw contact.
- AI Assistant đọc toàn supportNotes và cả tài liệu tenant khác.
- Async export được chạy sau khi user bị revoke.
- Backup restore mở lại permission cũ.

### 34.3. Mục tiêu theo use case

| Subject | Use | Điều kiện | Minimal output |
|---|---|---|---|
| Customer | View own order | Own record/tenant | Status, product summary |
| Delivery Partner | Fulfill active assignment | Partner relation, order state | Delivery destination/contact channel |
| Support Agent | Resolve assigned case | Ticket assignment, purpose | Ticket summary, masked contact |
| Finance Operator | Reconcile payment | Approved transaction scope | Payment reference/status |
| Notification Workload | Send update | Approved communication operation | Scoped send-on-behalf |
| Operations BI | Weekly KPI | Approved report purpose | Aggregate counts |
| Retention Worker | Manage lifecycle | Approved retention/holds | Metadata and lifecycle actions |
| AI Support Tool | Summarize case | Actor and ticket scope | Minimal retrieved excerpts |
| SRE | Troubleshoot service | Operational purpose | Health/error metadata, no raw by default |

### 34.4. Luồng customer xem đơn

~~~mermaid
flowchart TD
    C["Authenticated customer request"] --> A["Verify customer/tenant ownership"]
    A --> P{"Purpose and action approved?"}
    P -- "No" --> D["Safe deny"]
    P -- "Yes" --> Q["Scoped order summary query"]
    Q --> M["Allowlisted DTO"]
    M --> R["Minimal response"]
    R --> L["Safe audit"]
~~~

### 34.5. Luồng giao hàng

Partner A yêu cầu địa chỉ cho order được giao. Backend kiểm tra assignment và order state tại thời điểm đọc, dùng scoped query, chỉ trả field cần. Khi assignment đổi, A không được tiếp tục dùng cached ALLOW hoặc download link cũ.

### 34.6. Luồng báo cáo

BI chỉ cần tổng số theo tuần và trạng thái. Thay vì SELECT * để rồi drop email, truy vấn/ETL ngay từ nguồn chỉ lấy group và counts. Review groups nhỏ trước khi công bố.

### 34.7. Luồng hỗ trợ khách hàng

Agent có ticket cụ thể chỉ cần một phần hồ sơ. Có thể dùng masked email hoặc communication relay thay raw. Free-text ticket có thể có dữ liệu nhạy cảm do khách tự nhập; không đưa tất cả notes vào log hoặc model.

### 34.8. Luồng AI

Retrieval được lọc theo tenant/ticket trước khi đưa vào prompt. AI tool không được tự gọi export full customer history. Training/evaluation là purpose khác, cần review dataset và retention.

### 34.9. Khi purpose đóng

Sau giao hàng, quyền đọc destination của partner có thể kết thúc dù order vẫn được giữ. Một lệnh legal hold có thể bảo toàn evidence, nhưng không cấp quyền cho BI hoặc marketing.

### 34.10. Khi có incident

Nếu phát hiện report cũ từng chứa raw email, sửa code là chưa đủ. Cần rà **report copies, recipient, log, BI, notebook, cache, backup, onward sharing**, đánh giá cleanup và regression tests.

### 34.11. Kế hoạch chuyển đổi

1. Inventory sources, fields, categories và operations.
2. Gắn purpose owner và output contracts.
3. Tách entity khỏi response/event DTO.
4. Enforce record/tenant/action ở server và DB.
5. Tạo derived/aggregate views thay full exports.
6. Giới hạn AI context và tool permissions.
7. Kiểm tra log/trace, cache, ETL và third-party sinks.
8. Thiết kế revalidation cho async/stream.
9. Kết nối retention/deletion với derived/copied data.
10. Chạy negative/positive tests và monitor runtime drift.

## 35. Sai lầm phổ biến ở giai đoạn Use data

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đã collect hợp lệ nên use mọi mục đích | Purpose creep | Purpose-specific review |
| Đã lưu vì retention nên ai cũng xem | Sai quyền | Tách retain/use policies |
| READ role cho toàn database | Overexposure | Record/field/action scope |
| Dữ liệu nằm trong VPC là an toàn | Internal misuse | Verified workload identity |
| MFA đủ cho mọi record | BOLA | Resource-level authorization |
| SELECT * để dễ lập trình | Load raw không cần | Scoped projection |
| Mask ở frontend | Raw tới browser | Server-side DTO |
| Token là anonymous | Linkability | Domain/purpose review |
| Hash email dùng được ở mọi nơi | Global join identifier | Scoped matching hoặc aggregate |
| Cần COUNT nhưng xuất cả rows | PII trong staging | Aggregate at source |
| Có quyền dashboard thì được CSV | Bulk leakage | Action-specific export policy |
| Có quyền bảng A/B thì được JOIN mọi thứ | Hồ sơ mới không được duyệt | Purpose-bound join approval |
| Purpose do caller gửi là trusted | Self-authorized access | Trusted workflow binding |
| Unknown field tự PUBLIC | Field mới lộ | Deny/review |
| Cache authorization vô hạn | Stale permission | TTL/invalidation |
| Check assignment đầu job là đủ | TOCTOU | Revalidate at execution/egress |
| Service account đọc mọi tenant | Cross-tenant misuse | Scoped workload identities |
| Event full entity rồi consumer bỏ field | Producer đã rò | Minimal event schema |
| AI prompt nói “đừng lộ” là đủ | Context/tool đã rời boundary | Retriever/tool authorization |
| Report không có name là anonymous | Group inference | Disclosure tests |
| Debug là purpose luôn được phép | Raw logs/APM | Minimal audit |
| Test dùng production PII | CI/staging leak | Synthetic fixtures |
| Xóa nguồn là xóa mọi bản sao | Backup/partner/BI còn | Lifecycle/copy inventory |
| Legal hold cấp quyền mới | Unauthorized use | Separate preservation/access |
| Test endpoint 200 là đủ | Field leak chưa thấy | Exact contract and negative tests |
| Có policy YAML tức đã enforce | Runtime drift | Effective permission QA |

## 36. Bài tập thực hành: thiết kế Use data có thể kiểm chứng

**Tình huống:** Một nền tảng thương mại có Checkout, Orders, Delivery Partner A/B, Support, Payment, BI và AI Assistant. Dữ liệu đã được thu và lưu, nhưng các service đọc trực tiếp OrderEntity.

### 36.1. Yêu cầu

1. Xác định ít nhất 5 mục đích sử dụng khác nhau.
2. Lập purpose–field–operation–recipient matrix cho các mục đích đó.
3. Gắn category/classification và field owner.
4. Chỉ ra các field không cần cho STORE_PICKUP và OPERATIONS_REPORT.
5. Thiết kế OrderSummaryResponse với allowlist rõ.
6. Thiết kế DeliveryDestinationResponse theo assignment và state.
7. Viết query SQL chỉ lấy rows/columns cần cho báo cáo.
8. Xác định điểm kiểm tra identity, tenant và relation.
9. Phân biệt quyền READ_MASKED, READ_RAW, EXPORT và SHARE.
10. Thiết kế purpose binding để caller không tự nâng quyền.
11. Xác định derived/aggregate output thay raw có thể dùng ở đâu.
12. Đánh giá rủi ro JOIN, token ổn định và small-group inference.
13. Mô tả revalidation khi assignment bị đổi giữa job.
14. Tạo audit event tối thiểu, không log PII.
15. Thiết kế AI retrieval/tool access theo ticket scope.
16. Xác định retention/deletion của raw, output, event, cache và BI.
17. Viết ít nhất 8 negative và 3 positive tests.
18. Đưa ra metrics, evidence, coverage gaps và residual risks.

### 36.2. Một câu trả lời tham khảo

**Purpose:** PHYSICAL_DELIVERY.

~~~text
ACTOR: authenticated Delivery Partner A
RESOURCE: one active assigned shipment of tenant A
OPERATION: READ_DELIVERY_DETAILS
NECESSARY: order reference, approved destination, contact channel
NOT NECESSARY: payment reference, all support notes, marketing segment
TIME: while assignment and delivery need remain active
OUTPUT: delivery-specific DTO only
RECIPIENT: approved partner channel
PROTECTION: record/tenant check, current assignment, safe audit,
            no bulk export and lifecycle cleanup
~~~

### 36.3. Một policy test mẫu

~~~gherkin
Feature: Assigned delivery uses necessary data only

  Scenario: Partner receives its current assigned details
    Given partner A has an active assignment for order A
    And physical delivery purpose is approved
    When partner A requests delivery details for order A
    Then only approved delivery fields are returned
    And payment reference and support note are absent

  Scenario: Partner cannot reuse permission after reassignment
    Given partner A originally had assignment for order A
    When order A is reassigned to partner B
    And partner A requests order A destination
    Then raw destination is not returned

  Scenario: Reporting cannot request raw contact
    Given reporting workload is approved for aggregate counts
    When reporting requests customer email export
    Then request is denied
~~~

### 36.4. Bằng chứng nghiệm thu

- Data and use map có owner.
- Field/action/purpose/recipient matrix được duyệt.
- Server DTO/query/role grants đúng scope.
- Synthetic tests cho allowed và denied cases.
- Log/event/export/AI/cache checks trong phạm vi.
- Job revalidation và revocation behavior được mô tả.
- Retention/cleanup cho output và copies.
- Decision/enforcement evidence và residual risk.

Không coi bài làm hoàn tất nếu chỉ có sơ đồ hoặc regex DLP mà **không có proof of enforcement**.

## 37. Checklist triển khai Use data

- [ ] Inventory dữ liệu, nguồn, field và nhãn nhạy cảm được cập nhật.
- [ ] Mỗi use case có purpose ID, owner, operation và expected outcome.
- [ ] Có căn cứ xử lý/điều kiện áp dụng theo bối cảnh được review.
- [ ] Purpose được ràng buộc với workflow, không tin chuỗi caller tự khai.
- [ ] Field necessity được review trước khi truy vấn.
- [ ] Không đọc raw khi derived/aggregate result là đủ.
- [ ] Role, tenant, ownership và assignment được kiểm tra ở server.
- [ ] READ, UPDATE, EXPORT, SHARE, DELETE, RESTORE là permissions khác nhau.
- [ ] JIT/temporary permissions có expiry, audit và revoke.
- [ ] Step-up không bypass business authorization.
- [ ] Query dùng scoped rows và columns; tránh SELECT * khi không cần.
- [ ] RLS/view/DB role không có đường bypass ngoài phạm vi.
- [ ] API response DTO/serializer chỉ chứa allowlisted fields.
- [ ] Unknown field/category không tự xuất ngoài scope.
- [ ] Pagination/search không tiết lộ record existence trái policy.
- [ ] Data joins/enrichment được duyệt theo purpose.
- [ ] Stable IDs/pseudonyms không tự thành global tracking key.
- [ ] Aggregate có disclosure review nếu có inference risk.
- [ ] BI staging/warehouse không chứa raw ngoài nhu cầu.
- [ ] Batch job có purpose, workload identity và scoped outputs.
- [ ] Event schema tối thiểu, consumer permissions được review.
- [ ] Async/replay xử lý restriction và retention hiện hành.
- [ ] AI retrieval, context builder, tool gateway có authorization.
- [ ] Training/evaluation được đánh giá riêng khỏi inference/support.
- [ ] Provider/partner là recipient riêng, có sharing/retention review.
- [ ] Logs/APM không tự thu raw request/body/token.
- [ ] Error handling không echo thông tin nhạy cảm.
- [ ] Cache/search/browser storage có scope, TTL và invalidation.
- [ ] Policy thay đổi hoặc assignment revoke được revalidate.
- [ ] TOCTOU/long stream/signed download link được kiểm tra.
- [ ] Missing policy context không fail-open cho raw sensitive actions.
- [ ] Derived data/output có classification, provenance và retention.
- [ ] Legal hold không tự mở quyền sử dụng ngoài vụ việc.
- [ ] Deletion và restore áp hiệu lực restrictions và known copies.
- [ ] Non-production ưu tiên synthetic fixtures.
- [ ] Positive tests bảo đảm workflow hợp lệ hoạt động.
- [ ] Negative tests bao phủ wrong actor/tenant/record/purpose/field/action.
- [ ] Có log marker/error/async/AI/export tests phù hợp scope.
- [ ] Metrics mô tả coverage denominator, drift và gaps.
- [ ] Có review triggers khi field, purpose, recipient hoặc model thay đổi.
- [ ] Evidence tách policy decision khỏi enforcement outcome.
- [ ] Những sinks chưa kiểm chứng được nêu là residual risks.

## 38. Tổng kết

**Use data** là giai đoạn dữ liệu được khai thác để đọc, tính toán, liên kết, cập nhật, dự đoán hoặc đưa ra kết quả. Đây cũng là giai đoạn dễ phát sinh **purpose creep, quyền đọc quá rộng, bản sao raw ngoài dự kiến và dữ liệu dẫn xuất có khả năng nhận diện**.

Điều cần ghi nhớ:

1. **Được thu hoặc giữ không đồng nghĩa được dùng tự do.** Mỗi use cần purpose, necessity và quyền tương ứng.
2. **Dùng ít field/record và độ chi tiết thấp nhất đáp ứng tác vụ.** Ưu tiên scoped projection, masked/derived result hoặc aggregate khi phù hợp.
3. **Quyền gắn actor–resource–action–purpose–time–recipient.** Không chỉ dựa vào role, network, MFA hoặc tên service.
4. **Các thao tác JOIN, BI, AI, export và debugging cũng là data use.** Chúng có thể tạo kết quả, bản sao và rủi ro mới.
5. **Chính sách phải được thực thi tại boundary thật.** PDP ALLOW_WITH_LIMITS không có giá trị nếu SQL, serializer, event hoặc tool vẫn trả full entity.
6. **Quyền và mục đích thay đổi theo thời gian.** Cần revalidation, revocation, cache invalidation và safe fallback khi context thiếu.
7. **Output và dữ liệu dẫn xuất đi theo vòng đời riêng.** Retention, deletion, legal hold, logs và backup không nằm ngoài phạm vi quản trị.
8. **Một lần test PASS không chứng minh toàn hệ thống an toàn.** Nêu rõ actor, record, field, purpose, sink, policy version và điểm chưa kiểm chứng.

**Kết luận:** Thiết kế **Use data** tốt không bắt đầu bằng câu hỏi “hệ thống có dữ liệu nào để đọc?”, mà bằng **“tác vụ nào được phép, cần đúng thông tin nào, chủ thể nào được dùng, kết quả phải đi đâu, và khi nào phải ngừng sử dụng hoặc dọn bản sao?”**. Câu trả lời phải thể hiện đồng thời ở **policy, query, API contract, downstream dataflow, thử nghiệm và bằng chứng thực thi**, không chỉ trong một tài liệu chính sách.
