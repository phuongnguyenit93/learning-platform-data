# Minimize response fields – Chỉ trả dữ liệu cần thiết qua API và message

**Minimize response fields** là thực hành thiết kế API response, message payload, webhook và các bản trả dữ liệu sao cho **chỉ chứa những trường cần thiết cho mục đích đã được phê duyệt và người nhận đã được cấp quyền**, thay vì trả toàn bộ entity rồi che bớt trên giao diện. Giảm số trường làm giảm nguy cơ lộ dữ liệu cá nhân, bí mật kinh doanh và credential; giảm khả năng ghép nối nhận diện; thu hẹp dữ liệu đi vào cache, log, analytics, SaaS và thiết bị người dùng; đồng thời đơn giản hóa chính sách retention và xử lý yêu cầu xóa.

Ví dụ, màn hình liệt kê đơn hàng chỉ cần **orderRef, status, totalDisplay, updatedAt**. Nếu endpoint trả cả **contactPhone, deliveryAddress, identityDocumentRef, paymentToken, internalSupportNote** rồi frontend không render, dữ liệu vẫn đã rời backend và có thể xuất hiện trong DevTools, cache, mobile offline storage, lỗi JavaScript, telemetry hoặc công cụ phân tích. Không có cơ sở nói dữ liệu đã được tối thiểu hóa chỉ vì người dùng không nhìn thấy một trường.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **API và message**, bài này gắn việc chọn response fields với **kiểm kê dữ liệu, phân loại nhạy cảm, mục đích sử dụng, giới hạn thu thập/xử lý/chia sẻ, masking, retention, deletion, bảo vệ log và bản sao, cũng như dữ liệu kiểm thử**. Trọng tâm là một **hợp đồng đầu ra an toàn theo consumer, action và phiên bản**, có bằng chứng kỹ thuật để kiểm tra dữ liệu nào thực sự được phát ra.

> **Nguyên tắc trung tâm:** response là một **lần công bố dữ liệu** đến principal và các hệ thống trên đường truyền, không chỉ là một JSON object. Hãy **xác thực quyền đối với tài nguyên trước**, chọn **tập field tối thiểu theo mục đích**, kiểm tra **field-level permission và ngữ cảnh**, tạo output qua **allowlist rõ ràng**, rồi xác minh payload thực tại mọi nhánh thành công, lỗi, cache, export và message. Không dùng việc frontend không hiển thị như một biện pháp bảo vệ.

## 1. Minimize response fields giải quyết vấn đề nào?

Một API dùng chung thường phát triển từ response đơn giản thành object ngày càng lớn. Các nhóm phát triển có xu hướng tận dụng entity, thêm field mới để tiện mở rộng giao diện hoặc sử dụng một DTO cho cả admin, khách hàng, đối tác và analytics. Theo thời gian, chính response trở thành một **nguồn sao chép dữ liệu** ra ngoài phạm vi cần thiết.

| Vấn đề | Ví dụ | Tác động |
| --- | --- | --- |
| **Overfetching** | Trang danh sách trả full CustomerProfile | PII đến browser/app dù không dùng. |
| **Excessive data exposure** | API khách hàng trả internalRiskScore | Lộ thuộc tính nội bộ/suy luận, dù UI ẩn. |
| **Field privilege mismatch** | User xem đơn được đọc identityDocumentRef | Có quyền trên object không đồng nghĩa được đọc mọi field. |
| **Mass export qua pagination** | Endpoint liệt kê trả mọi field cho hàng nghìn records | Bulk disclosure vượt nhu cầu từng màn hình. |
| **Serialization drift** | Thêm secretKey vào entity rồi tự xuất JSON | Field mới tự xuất hiện trong response. |
| **Cross-tenant leakage** | Query lấy record B rồi mapper chỉ ẩn phone | Dữ liệu tenant khác có thể lộ ở các trường còn lại. |
| **Cache contamination** | Cache response của admin dùng lại cho customer | Trường đặc quyền bị lộ qua CDN/app cache. |
| **Event fan-out** | Publish full Order object lên topic nhiều subscribers | Consumer không liên quan nhận PII. |
| **Log/error copy** | Serializer exception ghi response body hoặc entity | Dữ liệu đi sang observability. |
| **Retention gap** | Bản response được export xuống SaaS và lưu dài hạn | Xóa tại source không tự xử lý bản đã gửi. |

Mục tiêu là giảm **số lượng và độ nhạy của trường được truyền**, không chỉ giảm kích thước mạng. Một field nhỏ như **paymentToken** hoặc **document download URL** có thể rủi ro hơn nhiều trường vận hành lớn.

## 2. Tập trường trả về phụ thuộc ai, để làm gì, trên tài nguyên nào

Không có một tập trường “tối thiểu cho mọi consumer”. Response đủ cho màn hình người mua có thể thiếu thông tin mà dịch vụ giao hàng cần; response đủ cho dịch vụ giao hàng lại có dữ liệu không được chia sẻ với analytics hoặc bên quảng cáo.

| Consumer/use case | Trường hợp lý cần cân nhắc | Những trường nên loại khỏi contract này |
| --- | --- | --- |
| **Danh sách đơn của khách** | orderRef, status, totalDisplay, updatedAt | Full address, contactPhone, identityDocumentRef, internal notes. |
| **Chi tiết đơn của chủ sở hữu** | Order lines, shipping status, destination summary phù hợp | Raw payment token, access credentials, internal risk signals. |
| **Đối tác giao hàng** | ShipmentRef, địa chỉ nhận và contact relay nếu thực sự cần | Lịch sử tài khoản, thanh toán, giấy tờ định danh không liên quan. |
| **CSKH được phân công** | ticketRef, category, status, message được phép xem | Tất cả ticket khác, secrets, private fraud notes. |
| **Admin vận hành trạng thái** | orderRef, status, dependency, retry state | Contact/address nếu không phục vụ công việc. |
| **BI theo vùng** | Region bucket, orders count, aggregate metrics | Row-level identifiers, full addresses, raw free text. |
| **Fraud review theo case** | Case-specific risk evidence đã duyệt | Unlimited bulk export các hồ sơ khác. |
| **AI order-status tool** | orderRef, status, ETA, allowed summary | Full CustomerEntity, payment/identity records. |
| **Webhook trạng thái cho merchant** | merchantOrderRef, eventType, status, eventId | Customer PII không phục vụ notification. |

**Cùng field có thể có quyết định khác nhau theo context.** Một địa chỉ giao hàng có thể cần cho carrier xử lý một shipment, nhưng không cần cho dashboard tổng hợp. Việc thấy **customerRef** là một chuỗi opaque không có nghĩa nó vô danh: nếu có API tra ngược, đây là định danh có thể liên kết.

## 3. Classification và các chiều quyết định response

Một trường có thể đồng thời thuộc nhiều **data categories**, một mức **confidentiality**, một số **purpose restrictions** và **tenant/subject ownership conditions**. Không thể suy mọi quyết định chỉ từ tên trường.

| Field ví dụ | Category | Mức minh họa | Điều kiện khi trả |
| --- | --- | --- | --- |
| order.status | OPERATIONAL | INTERNAL | Chỉ object/tenant được phép và workflow tương ứng. |
| order.orderRef | LINKABLE_IDENTIFIER | INTERNAL/CONFIDENTIAL tùy context | Không để enumerate; không dùng như credential. |
| customer.contactPhone | CONTACT | CONFIDENTIAL | Chỉ khi cần, đúng recipient và purpose. |
| order.deliveryAddress | LOCATION/CONTACT | CONFIDENTIAL | Field projection theo shipping/customer support. |
| identity.documentRef | IDENTITY_DOCUMENT_LINK | RESTRICTED | Tránh xuất locator có thể dereference nếu không có quyền. |
| customer.internalRiskScore | INFERRED_PROFILE | CONFIDENTIAL/RESTRICTED theo policy | Chỉ workflow quyết định có thẩm quyền. |
| payment.secretToken | AUTH_SECRET/PAYMENT | RESTRICTED/SECRET_POLICY | Không trả raw trong response thông thường. |
| support.message | FREE_TEXT/UNKNOWN | Phụ thuộc content | Quét/owner review, hạn field/attachment theo scope. |
| traceId | TECHNICAL_CORRELATION | INTERNAL/linkable theo context | Opaque, không nhúng email hoặc session secret. |

Các nhãn PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED chỉ là **taxonomy minh họa**. Data owner, privacy/security team phải xác định chính sách thật. Ngoài mức nhạy cảm, vẫn cần **record class, residency, consent/authorization constraints, retention và legal hold** nếu có.

### Mô hình quyết định đa chiều

~~~text
responseFieldDecision = f(
  authenticatedPrincipal,
  requestedAction,
  trustedResourceOwnerAndTenant,
  approvedProcessingPurpose,
  consumerTypeAndRecipient,
  fieldCategoryAndClassification,
  fieldSpecificRestrictions,
  responseContractVersion,
  currentPolicyAndDataLifecycleState
)
~~~

**Role admin không tự thay mục đích**, và được READ một object không có nghĩa có quyền export mọi trường. Mỗi field nên được xem qua **resource authorization + field authorization + purpose necessity + contract allowlist**.

## 4. Tối thiểu hóa có sáu chiều, không chỉ giảm số key JSON

| Chiều | Câu hỏi | Cách làm |
| --- | --- | --- |
| **Trường (field)** | Field nào thật sự cần? | Explicit DTO/selection allowlist, bỏ raw metadata. |
| **Độ chi tiết (precision)** | Cần toàn bộ địa chỉ hay region? | Region bucket, trạng thái, existence boolean nếu phù hợp. |
| **Tập record (population)** | Cần một đơn, một tenant hay toàn DB? | Object-level authorization, scoped filter, bounded pagination. |
| **Số lần/lượng trả (volume)** | Cần 20 records hay 20.000? | Limits, quotas, no unrestricted bulk export. |
| **Thời điểm/thời hạn (time)** | Cần history hay current status? | Không trả lịch sử/old PII nếu không có purpose. |
| **Đích/người nhận (recipient)** | Response sẽ đến ai và có được cache/forward không? | Audience-specific contract, cache controls, vendor governance. |

**Có ít field không có nghĩa đã tối thiểu nếu vẫn trả quá nhiều rows**. Ví dụ một response chứa chỉ email nhưng trả một triệu email vẫn có rủi ro lớn. Ngược lại giảm xuống một boolean đôi khi vẫn tiết lộ một thuộc tính nhạy cảm; cần xét **semantic và inference**, không chỉ byte count.

## 5. Response contract khác persistence entity và domain model

Một persistence entity mô tả cách ứng dụng lưu trữ và quan hệ dữ liệu; API DTO mô tả **một giao ước công bố dữ liệu**. Hai lớp có thể cùng tên field nhưng **không nên được đồng nhất**.

### Anti-pattern

~~~java
// KHÔNG ÁP DỤNG: trả entity ra bên ngoài với schema tiếp tục mở rộng.
@GetMapping("/orders/{orderRef}")
public OrderEntity getOrder(@PathVariable String orderRef) {
    return orderRepository.findByOrderRef(orderRef).orElseThrow();
}
~~~

OrderEntity có thể chứa customer relation, fraud flags, address, credentials hoặc lazy-loaded associations; serializer có thể phát thêm trường khi entity được chỉnh sửa. Annotation che một vài field không tạo ra **field-level access policy có owner, purpose và version**.

### Mô hình phù hợp hơn

~~~text
Persistence model:
  OrderEntity, CustomerEntity, PaymentRecord, IdentityVerification

Domain logic:
  OrderAuthorization, ShipmentPolicy, DataClassificationRegistry

Consumer response contracts:
  OrderListItemResponse
  OrderDetailResponse
  CarrierShipmentInstructionResponse
  SupportTicketSummaryResponse
  OrderStatusToolResponse

Serialization:
  explicit allowlisted DTO fields per approved use case
~~~

**Không cần clone một DTO cho mỗi lần render**, nhưng phải phân biệt hợp đồng khi trường, mục đích hoặc quyền khác nhau. Một DTO vừa cho public catalog, vừa cho internal admin và carrier thường tăng nguy cơ **field leakage**.

## 6. Data flow: từ truy vấn nguồn tới output cuối

~~~mermaid
flowchart TD
  A["Request / subscriber / webhook trigger"] --> B["Authentication and trusted recipient identity"]
  B --> C["Object/tenant/action authorization"]
  C --> D["Approved consumer + purpose + contract version"]
  D --> E["Field/category policy decision"]
  E --> F["Narrow source query and approved projection"]
  F --> G["Explicit DTO/event mapper"]
  G --> H["Response schema validation and disclosure gate"]
  H --> I["Serialize / encode"]
  I --> J["REST / GraphQL / gRPC / message / webhook"]
  J --> K["Browser, client, SaaS, cache, logs, offline copy"]
  L["Trusted classification registry"] --> E
  M["Data map, lifecycle and copy registry"] --> D
  M --> K
  N["Authorization audit metadata only"] --> H
~~~

### Điểm không được đảo thứ tự

**Kiểm tra quyền với resource trước khi lấy dữ liệu** hoặc ít nhất trước khi đưa dữ liệu sang phần có thể phát ra. **Chọn tập field trước serialization và càng gần query càng tốt** để không cần fetch raw secret rồi mới mask trong controller. Nếu một field bị loại ở API nhưng đã được log ở ORM hoặc gửi sang tracing SDK, tối thiểu hóa theo đường đi toàn hệ thống vẫn chưa đạt.

### Các nhánh phải có cùng chính sách

GET thành công, 4xx/5xx errors, response streaming, retry, partial response, batch endpoint, internal service call, webhook replay, cache hit và export job đều có thể **phát bản response mới**. Không chỉ test nhánh 200 OK trong controller.

## 7. Projection, omission, masking và redaction khác nhau ra sao?

| Cách | Output | Khi dùng | Giới hạn |
| --- | --- | --- | --- |
| **Omit** | Không có key/field | Consumer không cần dữ liệu | Ưu tiên đầu tiên; loại tại source projection khi có thể. |
| **Project** | Chỉ một tập field xác định | Màn hình/operation có contract riêng | Cần test join/serializer không thêm field. |
| **Aggregate** | Count, sum, category, bucket | Dashboard theo mục đích | Nhóm nhỏ/repeated queries có thể suy luận cá nhân. |
| **Mask** | Giá trị đã che | Consumer cần một phần tín hiệu | Partial masking vẫn có thể tái nhận diện. |
| **Tokenize** | Tham chiếu thay raw value | Workflow relay/lookup được quản lý | Mapping/token vault và linkability vẫn nhạy cảm. |
| **Redact** | Loại đoạn hoặc file section nhạy cảm | Free text/document nếu được phép | Hidden metadata/attachments có thể còn. |
| **Encrypt** | Ciphertext | Bảo vệ truyền/lưu và recipient được phép decrypt | Không giảm category/necessity; ciphertext vẫn có thể linkable. |
| **Client-side hide** | Browser không hiển thị | Chỉ là UI convenience | Giá trị đã được trả về, không phải data minimization. |

### Omit khác null

Nếu user không được phép xem contactPhone, trả **contactPhone: null** có thể làm lộ **field existence hoặc trạng thái** trong một số bối cảnh, và dễ gây nhầm với “người này chưa có số”. Có thể **loại key hoàn toàn** hoặc dùng response schema được thiết kế riêng. Cần nhất quán giữa **missing do không áp dụng**, **redacted theo quyền** và **null vì dữ liệu chưa có**, nhưng không giải thích chi tiết kiểm soát cho principal không được phép nếu chính nó là thông tin nhạy cảm.

## 8. Cách xác định bộ field tối thiểu cho một use case

Trước khi code, cần có một **field necessity assessment** gắn với một hành động và người nhận cụ thể.

1. **Xác định task chính xác:** “xem tình trạng vận chuyển của đơn A” thay vì “xem Order”.
2. **Xác định principal/consumer:** khách, nhân viên hỗ trợ, service, vendor hoặc AI tool.
3. **Liệt kê candidate fields từ data contract/schema**, gồm nested fields và metadata.
4. **Chứng minh vai trò của từng field** trong task; nếu không dùng, bỏ khỏi contract.
5. **Xác định data classification, purpose, tenant/record owner** và allowed recipient của từng field.
6. **Tối thiểu hóa precision/rows/time window**, chẳng hạn region thay địa chỉ đầy đủ.
7. **Chọn query projection và explicit output DTO**, không map entity tự động.
8. **Review cache, logs, search indexes, vendor và mobile retention**.
9. **Kiểm thử negative cases**: field không thuộc contract hoặc principal không có quyền.
10. **Lưu contract version, owner, decision và evidence** để migration/review về sau.

### Ma trận necessity minh họa

| Field | Order list | Order detail của owner | Carrier instruction | BI tổng hợp |
| --- | --- | --- | --- | --- |
| orderRef | Có | Có | Dùng shipmentRef khi có thể | Không cần raw |
| status | Có | Có | Chỉ state liên quan | Aggregate |
| totalDisplay | Có theo UI | Có | Không | Aggregate |
| deliveryAddress | Không | Chỉ scope được duyệt | Có khi thực sự giao | Region bucket |
| contactPhone | Không | Có khi cần liên hệ | Contact relay thay raw nếu khả thi | Không |
| identityDocumentRef | Không | Không mặc định | Không | Không |
| fraudScore | Không | Không | Không | Chỉ risk team, riêng purpose |
| supportNote | Không | Theo owner/field review nếu áp dụng | Không | Không |
| paymentToken | Không | Không | Không | Không |

“Không” ở đây là **không đưa vào response** của use case đã nêu; không phải tuyên bố dữ liệu không tồn tại tại source hoặc không có purpose khác hợp lệ.

## 9. Khả năng liên kết và phép suy luận từ fields tưởng ít nhạy cảm

Response chỉ gồm orderRef, timestamp, coarse location và purchase category vẫn có thể nhận diện cá nhân khi kết hợp với dữ liệu ngoài. Một boolean **isHighRisk**, **hasMedicalOrder** hoặc **isAccountUnderInvestigation** có thể tiết lộ thông tin nhạy cảm dù kích thước vài bytes.

### Các câu hỏi trước khi cấp trường dẫn xuất

- Đây có phải **direct identifier** hoặc khóa cho phép lookup sang một dataset khác không?
- Consumer có **auxiliary data** để join, ví dụ merchant database, email campaign list?
- Một field dạng flag có thể làm lộ thuộc tính mà subject không mong muốn người nhận biết?
- Response hỗ trợ **repeated queries** để suy ra hidden fields hoặc sự hiện diện của một subject không?
- Endpoint có thể enumerate object IDs hoặc phân biệt unauthorized/not found làm lộ tồn tại record không?
- Một output aggregate có **nhóm nhỏ hoặc độ chi tiết quá cao** không?

**Field-level minimization cần semantic review**, không chỉ công cụ lọc chuỗi theo regex hoặc đếm số trường.

## 10. API contract phải nói rõ field có và không có

Một response contract tốt xác định **audience, operation, schema version, allowed fields, phân loại của từng field và điều kiện trả**, kể cả các nested object có thể mở rộng theo thời gian.

### Ví dụ hợp đồng GET order list

~~~yaml
responseContract:
  contractRef: ORDER_LIST_ITEM@3
  endpointRef: GET_CUSTOMER_ORDERS
  audience: AUTHENTICATED_ORDER_OWNER
  purposeRef: CUSTOMER_ORDER_OVERVIEW
  ownerRef: order-platform-data-owner
  responseType: OrderListItemResponse
  allowlistedFields:
    orderRef:
      category: LINKABLE_IDENTIFIER
      required: true
    status:
      category: OPERATIONAL
      required: true
    totalDisplay:
      category: ORDER_SUMMARY
      required: true
    updatedAt:
      category: TECHNICAL_TIMESTAMP
      required: true
  prohibitedFields:
    - customerProfile
    - contactPhone
    - deliveryAddress
    - identityDocumentRef
    - paymentToken
    - internalSupportNote
    - rawRiskScore
  pageLimitRef: CUSTOMER_ORDER_PAGE_LIMIT
  dataPolicyRef: API_FIELD_MINIMIZATION@3
  cachePolicyRef: PRIVATE_USER_SCOPED_CACHE
~~~

Đây là **policy-as-data minh họa**, không phải cấu hình có sẵn trong Spring Boot. Những giá trị như prohibitedFields không tự chặn serialization nếu mã nguồn vẫn trả entity; cần kiểm tra Java DTO, response serializer, API gateway và các bản cached responses.

### Contract không phải “danh sách những field hiện có”

Contract cần nói **field nào được phép đi qua boundary**, không phải tự lấy tất cả properties của class rồi publish tài liệu. Khi thêm trường mới vào source schema, mặc định **không được xuất trong response** cho tới khi đã có decision, implementation và test.

## 11. Spring Boot: response DTO allowlist rõ ràng

Trong Java, dùng **record hoặc immutable DTO** để mô tả những trường có thể được serialize. Không đưa persistence entity thẳng ra controller.

~~~java
package com.example.orders.api;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItemResponse(
    String orderRef,
    String status,
    BigDecimal totalDisplay,
    Instant updatedAt
) {}
~~~

Để response có cấu trúc phân trang rõ ràng, dùng một wrapper đã giới hạn trường:

~~~java
package com.example.orders.api;

import java.util.List;

public record OrderListPageResponse(
    List<OrderListItemResponse> items,
    String nextCursor
) {}
~~~

Controller nên gọi một use-case service đã **xác thực principal, xác minh tenant/ownership và purpose**, không tự dùng OrderEntity như contract đầu ra:

~~~java
package com.example.orders.api;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/orders")
public class OrderOverviewController {
    private final OrderOverviewService service;

    public OrderOverviewController(OrderOverviewService service) {
        this.service = service;
    }

    @GetMapping
    public OrderListPageResponse listOwnOrders(Authentication identity) {
        // Trusted identity đã được authentication middleware xác thực.
        // Service phải resolve tenant/subject từ server-side authorization.
        return service.listAuthorizedOrderSummaries(identity);
    }
}
~~~

**OrderOverviewService** phải thực thi phân quyền và projection; tên method không tự chứng minh an toàn. Ví dụ dùng **page wrapper**, nhưng service vẫn phải thực thi **bounded pagination, rate limits và cursor gắn với quyền hiện hành**. Không cho phép client gửi ownerRef/tenantRef tùy ý rồi tin chúng khi query.

### Explicit mapping giảm nguy cơ schema drift

~~~java
static OrderListItemResponse mapApprovedRow(OrderSummaryRow row) {
    return new OrderListItemResponse(
        row.orderRef(),
        row.status(),
        row.totalDisplay(),
        row.updatedAt()
    );
}
~~~

Nếu OrderEntity được thêm internalRiskScore, mapper vẫn không có đường tự thêm field đó. Ngược lại những mapper tự động theo tên thuộc tính cần được thiết lập **explicit allowlist và test cấu trúc serialized response**, tránh source/target tự nhận thêm properties do tool configuration.

## 12. Query projection: đừng lấy dữ liệu không định trả

DTO allowlist ngăn field ra ngoài response, nhưng ORM vẫn có thể **fetch toàn entity**, load quan hệ nhạy cảm, cache và log raw values. Tối thiểu hóa tốt hơn khi **truy vấn ngay từ database chỉ những cột được duyệt**.

### SQL minh họa

~~~sql
-- Mục đích: danh sách đơn của chủ thể và tenant đã xác thực.
SELECT
    o.order_ref,
    o.status,
    o.total_display,
    o.updated_at
FROM orders AS o
WHERE o.tenant_ref = :trusted_tenant_ref
  AND o.customer_ref = :trusted_customer_ref
ORDER BY o.updated_at DESC, o.order_ref DESC
LIMIT :bounded_limit;
~~~

**:trusted_tenant_ref** và **:trusted_customer_ref** phải đến từ trusted authorization context sau xác thực, không lấy trực tiếp từ query param. Chỉ projection không thay object-level authorization; một query chọn ít cột nhưng không lọc tenant vẫn có thể lộ dữ liệu nhiều người.

### Spring Data JPA constructor projection

~~~java
package com.example.orders.data;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummaryRow(
    String orderRef,
    String status,
    BigDecimal totalDisplay,
    Instant updatedAt
) {}
~~~

~~~java
package com.example.orders.data;

import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface OrderSummaryRepository extends Repository<OrderEntity, Long> {

    @Query("""
        select new com.example.orders.data.OrderSummaryRow(
            o.orderRef, o.status, o.totalDisplay, o.updatedAt
        )
        from OrderEntity o
        where o.tenantRef = :tenantRef
          and o.customerRef = :customerRef
        order by o.updatedAt desc, o.orderRef desc
        """)
    List<OrderSummaryRow> findAuthorizedSummaries(
        @Param("tenantRef") String trustedTenantRef,
        @Param("customerRef") String trustedCustomerRef
    );
}
~~~

Đây là **ví dụ về một dạng JPA DTO projection**, không phải hệ thống hoàn chỉnh; cần thêm **page/limit, tie-breaker, indexes, transaction boundary và permission checks** trong triển khai thực. Constructor projection, tên entity/field và query semantics phụ thuộc code thật.

### Ba lợi ích của query nhỏ

1. Giảm dữ liệu nhạy cảm đi qua **ORM memory, service context và serialization**.
2. Giảm cơ hội vô tình ghi dữ liệu qua **toString, exception, log, profiling**.
3. Làm rõ data contract và giúp phát hiện **field mới không có mục đích**.

Tuy nhiên query nhỏ không tự giảm sensitivity của **source table, read replica, snapshot hoặc backup**. Phân loại nguồn và kiểm soát quyền database vẫn cần thiết.

## 13. Java/Jackson: các bẫy của serialization

Jackson và framework serialization khác có thể đưa ra những properties mà lập trình viên không nhận thấy khi phát response.

| Bẫy | Vì sao nguy hiểm | Kiểm soát |
| --- | --- | --- |
| Trả JPA entity trực tiếp | Field mới/relationship tự lộ | Dedicated output DTO. |
| Dùng DTO tổng quát có mọi field | Caller nào cũng thấy field nhạy cảm | Audience-specific contracts. |
| Map auto-by-name không giới hạn | Source schema thêm field, mapper chuyển tiếp | Explicit mapping + contract tests. |
| Jackson getters hoặc computed property | Serializer phát property ngoài constructor fields | Serialized key allowlist tests. |
| Nested object/collections | Relationship có PII, recursion hoặc lazy-load | Nested DTO tường minh, depth/cardinality caps. |
| Mixins/JsonView mặc định sai | Một view nhạy cảm được áp cho request thường | Negative tests theo endpoint/audience. |
| Ignore annotation trên entity | Không bảo vệ exports, logs hoặc serializers khác | Không dùng annotation làm boundary chính. |
| Dynamic Map<String,Object> | Các key mới đi qua không review | Validate against approved output schema. |
| Reflection-based generic response | Copy mọi field trừ blacklist | Whitelist + schema validation. |
| Custom serializer | Có thể thêm metadata hoặc raw content | Review/contract test toàn pipeline. |

### @JsonIgnore chỉ là lớp bổ trợ

~~~java
// Không xem đây là chiến lược phân quyền.
class CustomerEntity {
    public String email;

    @com.fasterxml.jackson.annotation.JsonIgnore
    public String internalNote;
}
~~~

Nếu endpoint khác trả DTO copy internalNote, raw log, GraphQL resolver hoặc CSV exporter, annotation trên CustomerEntity không chặn được. Hơn nữa nếu entity thay đổi và một field mới không có @JsonIgnore, field đó có thể được phát ra ngoài. **Hợp đồng đầu ra allowlist** là ranh giới đáng tin hơn.

### Runtime object graph

Lazy relationships có thể bị truy vấn khi serializer truy cập getter, tùy ORM/config. Đừng dựa vào lazy loading như privacy control. Một object được giữ trong session và xuất JSON có thể kéo theo **sub-objects, identifiers, internal audit fields** không phục vụ response.

## 14. Nested response và collection: tối thiểu ở từng cấp

Nhiều API không lộ field ở root nhưng vẫn truyền dữ liệu nhạy cảm trong **customer, shipping, payment, metadata, attachments hoặc history**.

### Ví dụ response chưa tối thiểu

~~~json
{
  "orderRef": "order-opaque-42",
  "status": "IN_TRANSIT",
  "customer": {
    "displayName": "Synthetic Customer",
    "contactEmail": "example-synthetic@invalid.test",
    "identityDocumentRef": "identity-doc-opaque-7"
  },
  "shipping": {
    "eta": "2026-12-02T08:00:00Z",
    "fullAddress": "Synthetic Address Example",
    "carrierInternalComment": "Restricted operational detail"
  },
  "payment": {
    "paymentToken": "SYNTHETIC_DO_NOT_USE_TOKEN"
  }
}
~~~

### Response phù hợp với màn hình theo dõi

~~~json
{
  "orderRef": "order-opaque-42",
  "status": "IN_TRANSIT",
  "shipping": {
    "eta": "2026-12-02T08:00:00Z"
  }
}
~~~

**Ví dụ dùng dữ liệu synthetic**, không chứa token hoặc hồ sơ thật. Nếu một view cần hiển thị destination region, có thể thêm **regionCode sau khi được review**. Không trả fullAddress theo mặc định chỉ vì bảng shipping có cột đó.

### Chặn cả các thành phần ngoài body

Trường có thể nằm ở **HTTP headers, Set-Cookie, Location, Link pagination, Content-Disposition filename, error details, attachment metadata hoặc server-timing values**. Bỏ field ở JSON body nhưng để customer email trong filename hoặc query URL vẫn là phát dữ liệu.

## 15. Object-level và tenant-level authorization phải đi trước field mapping

Một số lỗi field minimization thực ra là **authorization thiếu**, chẳng hạn trả 4 field nhưng của tenant khác. Không thể sửa cross-tenant disclosure bằng cách chỉ giảm response xuống orderRef và status.

### Quy tắc hai cửa

~~~text
Gate A: Có quyền truy cập resource/record này không?
  - authenticated principal
  - tenant and object ownership / assignment
  - requested action and workflow purpose
  - current lifecycle restrictions

Gate B: Trong resource đã được phép, được nhận field nào?
  - recipient-specific approved response contract
  - field classification and restrictions
  - necessity for the current action
  - masking/precision constraints if approved
~~~

### Ví dụ sai

~~~java
// KHÔNG ÁP DỤNG: có thể trả thông tin đơn của tenant khác.
OrderEntity order = repo.findByOrderRef(untrustedOrderRef);
return new OrderStatusResponse(order.getOrderRef(), order.getStatus());
~~~

### Ví dụ đúng ở mức thiết kế

~~~text
trustedActor = authenticateRequest()
authorizedScope = resolveTenantAndOwnership(trustedActor)
order = loadOrderWithinAuthorizedScope(orderRef, authorizedScope)
assertActionAndPurposeAllowed(trustedActor, order, "READ_ORDER_STATUS")
return explicitOrderStatusProjection(order)
~~~

Không lấy tenantRef từ HTTP header do caller tự gửi làm chứng cứ; nếu database dùng session context cho RLS, session variable tự settable không phải nguồn xác thực. Cần trusted authorization service và kiểm tra **query, role, pooling và bypass paths**.

## 16. Field-level authorization và quan hệ giữa purpose, role, consent

Một người được phép mở màn hình đơn hàng không tự được phép xem địa chỉ, tài liệu định danh hoặc fraud score. Các quyết định có thể thay đổi khi **purpose, nhiệm vụ, chủ thể dữ liệu hoặc trạng thái tài khoản** thay đổi.

| Cấp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai gọi? | Principal từ identity provider, không phải self-asserted role. |
| **Resource authorization** | Có được xem record này? | Chủ đơn hàng, support agent được phân công. |
| **Purpose** | Dùng để làm gì? | Tra cứu trạng thái, hỗ trợ giao hàng, điều tra case. |
| **Field classification** | Field thuộc loại nào và hạn chế gì? | Address, secret, risk flag, documentRef. |
| **Recipient policy** | Có được truyền tới loại consumer này? | Public web, mobile, carrier API, SaaS. |
| **Lifecycle** | Data có còn được phép phục vụ không? | Correction/deletion/restriction hiện hành. |
| **Export volume** | Một request có biến thành bulk disclosure không? | 1 order vs 50.000 orders. |

**Consent không thay tất cả điều kiện khác.** Việc có một consent flag (nếu nghĩa vụ applicable) không có nghĩa một webhook có thể gửi tất cả fields hoặc mọi nhân viên được quyền đọc. Hệ thống cần thực thi **basis/purpose/recipient/necessity** theo policy đã được phê duyệt cho hoàn cảnh cụ thể, không giả định một quy tắc pháp lý chung.

### Không trả field chỉ để “phòng khi cần”

Nếu client có thể hiển thị thêm tính năng sau này, hãy tạo **một contract mới với purpose review**. Trả toàn bộ thông tin từ đầu rồi hy vọng client chỉ dùng một phần sẽ tạo dữ liệu tồn tại trong cache/telemetry và làm tăng surface attack.

## 17. Phân biệt sparse fieldsets hợp lệ với yêu cầu tùy ý từ client

Một API có thể hỗ trợ **fields=orderRef,status** hoặc **include=shippingEta** để giảm overfetching. Tuy nhiên **client-controlled field selectors không được trở thành cơ chế leo quyền**.

### Mô hình lọc hai lớp

~~~text
requested = clientRequestedFields
contract = trustedResponseContract(consumer, action, version)
authorized = fieldPolicy(actor, resource, purpose)

effective = requested ∩ contract.allowlist ∩ authorized

if requested contains prohibited or unknown field:
    reject or safely ignore according to a documented contract
return only effective fields
~~~

### Các điểm cần ràng buộc

- **Nested paths**: fields=customer.* không được mở mọi field con.
- **Aliases**: cùng field có nhiều tên không được bypass rule bằng tên cũ.
- **Duplicate keys/normalization**: cách parser xử lý duplicate fields cần xác định.
- **Case/Unicode/canonicalization**: không tạo hai policies do cách viết key khác nhau.
- **Default fields**: không default include nhiều field hơn explicit allowlist.
- **Computed fields**: field mới tính toán có thể suy ra thông tin nhạy cảm.
- **Max depth/width**: tránh query quá sâu, rò graph dữ liệu và DoS.
- **Server-supplied include logic**: không tôn trọng request của client vượt access decision.

**Sparse fieldsets là tiện ích hiệu năng**, không phải bằng chứng data minimization nếu server vẫn fetch nguyên entity hoặc logs raw rows. Cần kiểm thử cả output và query/access path.

## 18. Conditional fields và partial responses

Một response có thể chứa field có điều kiện: ví dụ shipping ETA chỉ khi đơn đã được giao cho carrier, hoặc contact relay chỉ khi support agent đang xử lý case.

| Trường hợp | Quyết định |
| --- | --- |
| Field không cần cho action | Omit luôn. |
| Field chỉ cần trong một state | Chỉ trả khi state và purpose phù hợp. |
| Field cần nhưng user không có quyền | Deny phần field hoặc deny operation theo contract; không trả raw. |
| Client yêu cầu field nhạy cảm không hợp lệ | Không trả field; response lỗi không tiết lộ giá trị. |
| Một batch gồm records với quyền khác nhau | Quyết định từng record/field, không lấy union quyền của cả batch. |
| Field UNKNOWN chưa được phân loại | Hạn chế/review theo policy, không tự publish. |

### Sự hiện diện field cũng có thể tiết lộ

Trả một object chỉ khi người dùng có hồ sơ xác minh có thể tiết lộ **đã hoặc chưa xác minh danh tính**. Tránh biến response shape, status codes hoặc timing thành oracle nếu sự tồn tại của thuộc tính cần bảo vệ. Cách xử lý phụ thuộc threat model và hợp đồng API; không phải lúc nào việc loại field cũng loại được inference.

## 19. GraphQL: selection set giảm overfetching nhưng không phải authorization

GraphQL cho client yêu cầu những fields cần trong selection set. Đây là tính năng hữu ích cho **response shaping**, song không tự chứng minh người dùng được phép đọc các field yêu cầu.

### Ví dụ query an toàn theo hợp đồng

~~~graphql
query MyOrderStatus($orderRef: ID!) {
  myOrder(orderRef: $orderRef) {
    orderRef
    status
    shipping {
      eta
    }
  }
}
~~~

Server vẫn cần **xác minh quyền đối với orderRef và từng field**, đồng thời chặn client thêm:

~~~graphql
query AttemptExcessiveFields($orderRef: ID!) {
  myOrder(orderRef: $orderRef) {
    orderRef
    status
    internalRiskScore
    customer {
      contactPhone
      identityDocumentRef
    }
  }
}
~~~

### Lớp kiểm soát cần có

| Lớp | Yêu cầu |
| --- | --- |
| **Schema exposure** | Không công khai field nhạy cảm cho API audience không có mục đích. |
| **Resolver authorization** | Kiểm tra principal, ownership/tenant và quyền từng object/field. |
| **Data loaders/query projection** | Không load toàn entity/graph khi chỉ cần status. |
| **Query depth/complexity** | Giới hạn nested traversal, aliases, fragments và số lượng records. |
| **Batching** | Không cho một field được phép mở rộng thành truy xuất toàn tenant. |
| **Introspection/error** | Metadata và error không làm lộ policy/hidden data không cần. |
| **Caching** | Field-sensitive cache không dùng nhầm response đã có quyền cao. |
| **Subscriptions** | Quyền và trường phải được kiểm soát cả lúc subscribe và khi phát event. |

### Alias, fragment và nested resolver

Một field có thể được gọi qua alias hoặc fragment; server không nên dựa chuỗi text query để tìm tên field nhạy cảm. Dựa vào **schema/field identity và authorization tại resolver hoặc policy layer**, có test cho nested objects và field aliases. Khi GraphQL schema public vẫn chứa field nhạy cảm để phục vụ internal roles, cần đặc biệt kiểm tra **authorization ở từng field** chứ không chỉ ở root resolver.

### GraphQL selection set không làm giảm fetch tự động

Nếu resolver luôn load full CustomerEntity rồi chỉ serialize những field client yêu cầu, dữ liệu thừa vẫn có thể đi qua memory/cache/traces. Có thể dùng **query projection/DataLoader** theo selection set được chấp nhận, nhưng luôn xét **authorization trước** và không cho selection set điều khiển SQL tùy ý.

## 20. gRPC/Protocol Buffers: contract rõ nhưng cần tối thiểu hóa

Protobuf định nghĩa fields theo message schema. Một RPC trả nguyên CustomerProfile với nhiều trường chưa cần thiết vẫn là excessive data exposure dù wire format nhỏ gọn.

### Thiết kế message theo purpose

~~~proto
syntax = "proto3";
package commerce.orders.v1;

message GetOrderStatusRequest {
  string order_ref = 1;
}

message OrderStatusResponse {
  string order_ref = 1;
  string status = 2;
  string eta_iso8601 = 3;
}

service OrderStatusService {
  rpc GetOrderStatus(GetOrderStatusRequest) returns (OrderStatusResponse);
}
~~~

**GetOrderStatus** cần xác thực caller và resolve resource/tenant scope từ metadata đáng tin, không chỉ dùng order_ref làm bằng chứng sở hữu. Không tự thêm contact_phone, internal_notes hoặc identity_document_ref vào message này khi có client mới cần dữ liệu khác; tạo **RPC/response contract được review riêng** nếu purpose thực sự khác.

### FieldMask và yêu cầu từ client

Protobuf có khái niệm **FieldMask** dùng mô tả tập field trong nhiều API patterns; nó không tự bảo đảm quyền. Nếu server hỗ trợ response field mask, phải tính **requested ∩ allowedContract ∩ fieldAuthorization**, xử lý nested paths, field renames và unknown paths, chứ không chuyển thẳng tên field từ request thành truy vấn lấy dữ liệu.

### Compatibility và xóa field

Khi loại một field nhạy cảm khỏi protobuf contract đã phát hành, cần đánh giá backward compatibility và tránh reuse field numbers sai quy tắc schema evolution. Nếu trường đã bị loại, có thể sử dụng **reserved field number/name** khi phù hợp, nhưng vẫn phải **đảm bảo producer không tiếp tục phát dữ liệu qua API phiên bản cũ**. Đánh dấu deprecated không tự giảm exposure.

## 21. Event-driven messaging: message cũng là một dạng response

Event, queue message và webhook đều phát thông tin cho consumer. **Không có HTTP response gửi trực tiếp tới trình duyệt không có nghĩa dữ liệu không được công bố**.

### Event theo sự kiện thay cho full entity

~~~json
{
  "eventId": "evt-opaque-204",
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "orderRef": "merchant-order-opaque-81",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

Nếu bên nhận chỉ cần biết đơn chuyển sang IN_TRANSIT, không gửi contactEmail, deliveryAddress, internalRiskScore hoặc full support history. Khi consumer cần dữ liệu bổ sung hợp lệ, có thể **gọi API theo quyền và purpose riêng**, thay vì “nhồi mọi field” vào event chung.

### Event fan-out làm tăng rủi ro

| Hành vi | Nguy cơ | Biện pháp |
| --- | --- | --- |
| Publish toàn OrderEntity | Mọi subscriber nhận field không cần | Event schema tối thiểu và consumer-specific projections. |
| Dùng event chung cho nội bộ và vendor | Vendor thấy raw fields của internal services | Tách topics/contracts/audiences theo boundary. |
| Header chứa customer email | PII đi vào broker metadata, log, DLQ | Opaque correlationRef, không dùng header như hồ sơ khách. |
| Consumer retry log nguyên message | Raw data vào log store | Metadata-only diagnostics. |
| DLQ chứa event nguyên bản | PII được giữ ngoài queue chính | Scope/TTL/owner/retention cho DLQ. |
| Replay từ event history cũ | Field từng có ở v1 tiếp tục được gửi | Version-aware filtering và reclassification/replay gate. |
| New subscriber tự subscribe broad topic | Dữ liệu lan tới purpose mới | Topic ACL, contract/subscriber approval. |

### Không đánh đồng schema của event với schema của database

Database phục vụ lưu trữ toàn trạng thái; **event contract chỉ cần sự kiện đã xảy ra**. Một event trạng thái nên chứa eventId, eventType, entityRef, status và timestamp phù hợp, không copy toàn bộ before/after images nếu consumer không có nhu cầu đã được duyệt.

## 22. Webhooks: chia sẻ với đối tác và kiểm soát retry

Webhook là egress tới recipient ngoài boundary. Nếu webhook phát contact data, đối tác có thể lưu lại trong logs, queue hoặc database mà hệ thống gửi không kiểm soát trực tiếp.

### Trường tối thiểu cho callback trạng thái

| Field | Có cần không? | Ghi chú |
| --- | --- | --- |
| eventId | Thường có | Idempotency/replay detection, không nhúng PII. |
| eventType/version | Có | Consumer giải mã contract chính xác. |
| merchantOrderRef | Nếu đối tác có mapping hợp lệ | Không thay bằng internal customerRef không cần. |
| status/occurredAt | Có | Mục đích notification. |
| customerEmail | Không mặc định | Chỉ trong contract khác nếu thực sự hợp lệ. |
| deliveryAddress | Không cho status-only webhook | Không gửi để “phòng khi cần”. |
| paymentToken | Không | Secret không thuộc mục đích. |
| identityDocumentRef | Không | Có thể mở đường truy xuất hồ sơ nhạy cảm. |

### Chú ý retry

Webhook retries, DLQ và dead-letter stores có thể chứa **bản lặp của cùng payload**. Vì vậy cần **field minimization trước lần gửi đầu, idempotency keys không chứa PII, TTL/copy lineage, destination allowlist và signature verification** phù hợp. Chữ ký chứng minh nguồn/độ toàn vẹn theo thiết kế, không thay field-level minimization hay recipient purpose check.

### Endpoint callback và lỗi

Không log nguyên webhook payload vào error tracker khi bên nhận trả 500. Log eventId, statusCode, retryAttempt, destinationRef đã được duyệt và reasonCode. Nếu cần replay, giữ **bản event tối thiểu có retention cụ thể**; không dùng full customer entity làm “evidence” mặc định.

## 23. Streaming APIs, SSE và WebSocket: response fields theo thời gian

Streaming có thể phát dữ liệu nhiều lần trên một kết nối. Quyền có thể thay đổi sau khi stream đã mở: user bị thu hồi assignment, tenant scope đổi hoặc subject request deletion/restriction.

### Rủi ro thường gặp

- **Subscription lúc mở được phép** nhưng authorization không được re-evaluate khi phát events sau đó.
- Payload streaming chứa **full object state** mỗi lần update, làm lặp contact/secret.
- Một WebSocket connection subscribe rộng vào cả tenant thay vì record/case cần thiết.
- Stream errors in raw request body, event state hoặc last message.
- Server giữ **buffer/replay history** lâu hơn mục đích và access policy.
- Client lưu history vào local storage hoặc logs ngoài retention dự kiến.

### Thiết kế

1. **Authenticate connection** và authorize từng topic/resource subscription theo tenant/action.
2. **Field-level contract riêng cho event type**; state delta thay full snapshot khi đủ.
3. **Revalidate on delivery** khi quyền/label có thể thay đổi, hoặc dùng authorization lease có giới hạn và revoke.
4. **No replay beyond approved history window** và kiểm soát offset/cursor.
5. **Bounded buffer/backpressure** để tránh giữ cả chuỗi raw state.
6. **Safe error channel** không nhúng sensitive attributes.

**Một stream chỉ trả 4 fields mỗi event vẫn có thể tiết lộ dữ liệu nếu gửi vô hạn events về nhiều subjects.** Cần giới hạn population, frequency và quyền trên từng event.

## 24. Pagination, filtering và sorting cũng có thể làm lộ dữ liệu

Pagination giúp giới hạn rows mỗi request nhưng không tự ngăn enumeration hoặc bulk disclosure.

### Những điểm cần xét

| Cơ chế | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| **pageSize/limit** | Caller xin số lượng rất lớn | Bounded max, quotas, action-specific permissions. |
| **Cursor** | Cursor chứa email/ID/SQL predicate rõ | Opaque signed/encrypted cursor khi phù hợp, không PII plaintext. |
| **Filtering** | Lọc theo field nhạy cảm không được hiển thị | Authorization cho filter dimensions, inference review. |
| **Sorting** | Thứ tự theo risk score tiết lộ relative ranks | Allowlist sort keys theo contract. |
| **TotalCount** | Có thể lộ tồn tại/nhóm nhỏ | Scope-limited counts hoặc suppress khi cần. |
| **Page links** | URL chứa query token, email, subjectRef | Không đưa secrets/PII vào links/logs. |
| **ETag/last-modified** | Có thể làm lộ thay đổi record trong bối cảnh đặc biệt | Scope và validator theo authorized representation. |

### Ví dụ cursor

Một cursor có thể được tạo từ state của truy vấn theo tenant/actor/permission và được bảo vệ chống sửa. **Không đặt raw contactEmail hoặc arbitrary SQL text trong cursor**. Khi authorization thay đổi, không dùng cursor cũ để tiếp tục đọc một collection ngoài quyền.

### Volume ceiling theo purpose

Màn hình danh sách không nên được dùng làm bulk export bằng cách gọi hàng nghìn trang nếu policy không cho phép. Có thể yêu cầu **export action có approval/trace/copy lifecycle riêng**, thay vì chỉ dựa pageSize.

## 25. Error responses: không lộ field khi thao tác thất bại

Lỗi validation, authorization, serialization, backend timeout và batch processing có thể khiến **request/record/cause chain** bị đưa vào error JSON hoặc stack trace.

### Anti-pattern

~~~json
{
  "error": "ORDER_VALIDATION_FAILED",
  "receivedCustomerObject": {
    "contactPhone": "synthetic-phone",
    "internalRiskScore": 98,
    "paymentToken": "synthetic-test-token"
  },
  "databaseError": "invalid value near a sensitive column"
}
~~~

### Error contract có kiểm soát

~~~json
{
  "errorCode": "ORDER_OPERATION_REJECTED",
  "message": "Không thể hoàn tất yêu cầu.",
  "correlationRef": "corr-opaque-78"
}
~~~

Nếu cần báo field không hợp lệ, chỉ trả **đường dẫn field đã cho phép tiết lộ** và reasonCode, không echo toàn giá trị input. Không phân biệt “record của tenant B tồn tại nhưng bạn không có quyền” với “record không tồn tại” theo cách tạo enumeration oracle, nếu threat model yêu cầu che sự tồn tại.

### HTTP status và response size

Trạng thái lỗi, thời gian phản hồi, số phần tử hay kích thước body cũng có thể tiết lộ thông tin theo ngữ cảnh. Không cần cố làm mọi response giống hệt nhau, nhưng nên đánh giá các trường hợp **account enumeration, resource existence và sensitive-condition inference**.

### Audit khác error body

Security audit có thể ghi **actorRef, action, resourceRef, reasonCode và policyDecisionRef** vào sink hạn quyền; caller nhận error tối thiểu. Không chuyển bản audit đầy đủ vào body chỉ để dễ debug.

## 26. Batch endpoints: quyền phải xét riêng từng item và từng field

Một request có thể chứa nhiều resourceRefs; nếu hệ thống authorize một lần cho batch rồi trả full items, một item không được phép có thể lộ dữ liệu.

### Quy tắc

~~~text
for each requestedRef:
    item = resolveWithinTrustedScope(requestedRef)
    if not resourceActionAllowed(actor, item):
        produce safe denial/absence according to API contract
        continue

    permittedFields = approvedFieldsFor(actor, item, purpose)
    output += projectExactly(item, permittedFields)

return boundedAuthorizedResults(output)
~~~

Không tạo **union tất cả field permissions** từ một item rồi áp cho cả batch. Nếu một field được phép ở record của A nhưng bị hạn ở record của B, response B phải theo quyết định riêng. Cần test batch gồm **đa tenant, mixed labels, partial failures và recent permission revocation**.

### Partial success không được lộ thông tin qua lỗi

Batch 207-like hoặc response với per-item status có thể vô tình tiết lộ item tồn tại, owner hoặc lý do chi tiết. Thiết kế error disclosure theo policy; có khi chỉ cần tổng số succeeded/rejected với opaque references được caller biết hợp lệ.

## 27. Internal APIs và Backend-for-Frontend cũng cần field minimization

Gọi “internal service” không có nghĩa được chuyển full CustomerProfile. Một BFF phục vụ mobile có thể cần subset khác BFF phục vụ web admin; service-to-service có scopes khác nhau và logs/caches riêng.

### Ví dụ

~~~text
WebOrderListBFF:
  allowed: orderRef, status, totalDisplay, updatedAt

ShippingService:
  allowed: shipmentRef, shipping address scope, contact relay

SupportCaseService:
  allowed: caseRef, assigned ticket fields, approved notes

AnalyticsAggregator:
  allowed: region bucket, counts, approved derived metrics

AIOrderStatusTool:
  allowed: order status, eta, high-level reason code
~~~

**Network position không thay purpose.** Một service có mTLS và token hợp lệ vẫn phải qua **action/field/tenant-specific authorization**. Không dùng “trust nội bộ” để loại mọi kiểm tra field trước khi gửi.

### BFF và mobile-specific response

BFF có thể tối ưu response cho màn hình, giảm fields và số round trips. Nhưng nếu BFF gọi một internal API trả raw full entity rồi log/cache response gốc, **đường nội bộ vẫn dư dữ liệu**. Khi hợp lý, thiết kế **narrow internal endpoint/query** hoặc field-scoped data access.

## 28. Cache, CDN và conditional requests: bản trả lời sống lâu hơn request

Response field minimization không kết thúc lúc server gửi bytes. Các lớp cache có thể **giữ hoặc phục vụ lại một representation** sau khi quyền, dữ liệu hoặc mục đích đã thay đổi.

| Cache layer | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| **Browser HTTP cache** | PII còn trên thiết bị dùng chung | Cache-Control theo sensitivity, TTL và device constraints. |
| **CDN/shared proxy** | Cache response user A rồi trả user B | Không cache shared các response personalized nếu không có thiết kế phân tách an toàn. |
| **API gateway cache** | Key thiếu auth/tenant/permission scope | Authorized representation-aware keys hoặc không cache dữ liệu nhạy cảm. |
| **Application cache** | DTO admin được tái dùng cho customer | Tách cache contract/audience/policy version. |
| **GraphQL/DataLoader cache** | Dữ liệu trộn giữa request/tenants | Request-scoped loaders hoặc key/scope được kiểm chứng. |
| **Mobile offline storage** | Profile/notes tồn tại sau logout | Chỉ lưu fields cần offline, giới hạn lifetime và device controls. |
| **Message replay store** | Event cũ có field đã bỏ | Version-aware filtering, retention và consumer policy. |

### Header định hướng

Một endpoint rất nhạy cảm có thể dùng **Cache-Control: no-store** nếu đúng với mục đích và khả năng client, nhưng không coi một header đơn lẻ bảo đảm không có bản sao trong app logs, mobile storage, CDN config sai hoặc bên thứ ba. Trong những use case cần cache private, phải thiết kế **scope, key, invalidation, TTL và entitlement changes**.

### Cache invalidation theo classification

Khi một người mất quyền xem internal notes, **cache entry chứa notes** phải không tiếp tục được phục vụ chỉ vì TTL chưa hết. Chính sách có thể yêu cầu **permission-aware validation, invalidation khi đổi quyền và contract version**, không chỉ cache theo orderRef. Nếu dữ liệu bị correction/deletion, bản cached response cũng cần lifecycle phù hợp.

## 29. Logging, tracing và observability: tránh ghi lại response thô

Một DTO response đã được giảm fields có thể vẫn chứa PII hợp lệ cho người nhận; không nên in nguyên response đó vào log có nhiều readers và retention khác. **Log response body** là một hoạt động công bố dữ liệu tới observability.

### Các bề mặt cần kiểm kê

- HTTP request/response logging ở **gateway, filter, interceptor, client SDK, service mesh**.
- Error reporting tự ghi **payload, breadcrumbs, local variables, screenshots hoặc session replay**.
- ORM debug in **SQL bound values** đã được truy vấn dù output DTO ít fields.
- APM/tracing ghi **GraphQL variables, gRPC metadata, URL params hoặc response attributes**.
- Test reports/CI snapshot tests giữ JSON response synthetic hoặc production-like.
- Message retries, DLQ và webhook delivery logs lưu lại event body.
- Support tickets/chat chứa đoạn response do người trực ca dán vào.

### Log event tốt hơn

~~~json
{
  "event": "api_response_completed",
  "routeTemplate": "/api/v1/orders",
  "responseContractRef": "ORDER_LIST_ITEM@3",
  "statusClass": "2XX",
  "recordCount": 20,
  "responseFieldCount": 4,
  "policyDecisionRef": "policy-decision-opaque-34",
  "elapsedMs": 38,
  "correlationRef": "corr-opaque-24"
}
~~~

**Không cần ghi full response body** để biết endpoint trả đúng field. Nếu điều tra một case cần nội dung cụ thể, đọc dữ liệu ở source hoặc evidence store có **quyền/truy vết riêng**, không tự bật DEBUG để nhân bản raw response.

### Privacy tests cho logging

Test với **synthetic contact/secret canaries** và kiểm tra app logs, gateway logs, collector spool, SIEM, vendor và error SDK theo khả năng. Không đánh đồng “dashboard đã che giá trị” với “agent/vendor chưa nhận raw bytes”.

## 30. Browser, mobile và SDK: client nhận được là đã có copy

Một field đã tới client có thể được lưu trong **browser memory, IndexedDB, localStorage, service-worker cache, mobile database, crash report, analytics SDK hoặc screenshot**. Do đó không dựa vào CSS, hidden input hay việc không render một component để bảo vệ dữ liệu.

### Những tiêu chí khi thiết kế output cho client

| Tình huống | Thiết kế |
| --- | --- |
| Trang danh sách | DTO summary nhỏ, không full entity. |
| Chi tiết cần field thêm | Endpoint được authorize riêng theo resource/purpose. |
| Mobile offline | Chỉ sync subset thật cần offline và có retention/access constraints. |
| Push notification | Không gửi identity/contact/secret qua notification preview nếu không cần. |
| Browser analytics | Event name, route template và counts; không gửi full response. |
| Crash/error SDK | Scrub trước ingest; không tự attach response body. |
| Session logout/revocation | Xem xét client-side cached sensitive representation và revalidation. |
| Screen sharing/screenshot | Không coi server-side masking thay toàn bộ UX/privacy controls. |

### “Mã hóa HTTPS” chưa đủ

TLS bảo vệ đường truyền; **người nhận vẫn có plaintext và có thể tạo bản sao**. Chọn đúng fields và recipient vẫn là kiểm soát cốt lõi.

## 31. Export endpoints, reports và file downloads là response riêng

Một API trả JSON 4 fields có thể có đường CSV export trả 40 fields từ cùng bảng. **Export là hành động khác với READ**, thường có volume/recipient/retention rủi ro cao hơn.

### Các lớp cần kiểm tra

| Export path | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **CSV/Excel export** | SELECT * hoặc dynamic column mapping | Approved export schema/field allowlist và volume cap. |
| **PDF report** | Hidden metadata, comments, attachments | Redact đúng và kiểm tra rendered + underlying content. |
| **Object download link** | Signed URL mở raw file | Action-specific authorization, short-scope link, recipient review. |
| **Database dump** | Có mọi bảng/cột/row và secrets | Không dùng như response thông thường; strict approval/backup controls. |
| **Async export job** | File nằm trong object store sau request | Owner, TTL, access/region, copy registry. |
| **SaaS bulk export** | Data classification metadata có thể mất | Recipient/contract/retention và evidence. |

### Mẫu export an toàn theo kiến trúc

~~~text
Export request
  -> Authenticate + authorize EXPORT action
  -> Resolve approved export contract and recipient
  -> Project allowed columns and rows at source
  -> Validate output schema, count and classification
  -> Write to private temporary storage with owner/TTL
  -> Issue scoped download authorization
  -> Audit metadata and register copy lineage
  -> Dispose file according to approved lifecycle
~~~

**Không cấp export chỉ vì người dùng có READ**. Kể cả khi export ít fields, khả năng tải hàng loạt có thể đòi hỏi review riêng. Đồng thời không đặt contactEmail/subject ID nhạy cảm trong filename, URL query hoặc content-disposition headers.

## 32. Search và analytics response: tránh inference qua filters/aggregations

Search API có thể không trả raw confidential fields nhưng vẫn để caller **lọc hoặc đếm** trên những field đó rồi suy ra thông tin.

### Ví dụ

Một search endpoint trả số người thuộc nhóm giao dịch nhất định. Nếu caller thay đổi filter và một số counts chỉ khác 1, họ có thể suy ra một cá nhân thuộc nhóm đó. Tương tự autocomplete trên customerEmail hoặc contactPhone có thể là **oracle xác nhận tài khoản tồn tại**.

### Thiết kế

- Phân loại cả **filter fields và sort keys**, không chỉ output fields.
- Kiểm soát **row population và query purpose** trước aggregation.
- Dùng **bucketization, suppression, limits, request budgets hoặc các kỹ thuật bảo vệ thống kê phù hợp** khi cần, không xem một threshold cố định là bảo đảm ẩn danh.
- Không trả **highlight snippets** chứa raw support notes nếu search chỉ cần title/status.
- Search index và embeddings là **bản dẫn xuất** cần classification/ACL/retention.
- Metadata **totalHits, facets, suggested values** cũng có thể mang thông tin nhạy cảm.

### Kết quả tìm kiếm và preview

Nếu search result chỉ phục vụ điều hướng, có thể trả **recordRef, title đã duyệt, category, status**. Không tự trả raw document content/highlights của mọi kết quả, đặc biệt khi list hiển thị nhiều người dùng hoặc vendor có quyền search.

## 33. AI tool responses và RAG: tối thiểu hóa dữ liệu trước model

Một AI assistant hoặc agent có thể gọi API để biết tình trạng đơn hàng, tóm tắt ticket hoặc tra cứu tài liệu. **Tool response cũng là một data-sharing boundary**: payload có thể tiếp tục đến model provider, tracing, vector store và memory của workflow.

### Ví dụ tool không tối thiểu

~~~json
{
  "toolName": "getOrder",
  "result": {
    "orderRef": "order-opaque-12",
    "status": "DELIVERING",
    "customerEmail": "synthetic@example.invalid",
    "identityDocumentRef": "identity-doc-opaque-9",
    "internalRiskScore": 83,
    "supportHistory": ["synthetic confidential text"]
  }
}
~~~

### Tool response đúng mục đích

~~~json
{
  "toolName": "getOrderStatus",
  "result": {
    "orderRef": "order-opaque-12",
    "status": "DELIVERING",
    "eta": "2026-12-02T08:00:00Z"
  }
}
~~~

### Các điểm phải thực thi

1. **Tool authorization** kiểm tra principal của end user và purpose, không chỉ service account của AI.
2. **Tool API riêng theo nghiệp vụ**, hạn field ngay source; tránh generic getFullCustomerProfile.
3. **RAG retrieval** lọc theo label/ACL trước khi chọn chunks; model không tự chịu trách nhiệm chọn đúng quyền.
4. **Tool arguments/results** được phân loại, không tự đưa raw text vào tracing/vendor.
5. **Structured output schema** giới hạn fields được model gửi lại cho client; cần kiểm chứng output và không tin model tự loại PII.
6. **Conversation context** không giữ raw data ngoài scope và retention đã được duyệt.
7. **Derived summaries** có thể lặp lại hoặc suy luận dữ liệu nhạy cảm, cần phân loại theo nội dung đầu ra.

### Field minimization khác prompt instructions

Yêu cầu model “đừng tiết lộ thông tin cá nhân” không thay việc **không truyền thông tin cá nhân không cần thiết vào model**. Nếu task chỉ cần status, source projection nên làm trước prompt construction; đây là cách giảm exposure chắc chắn hơn.

## 34. Schema evolution và backward compatibility phải bảo vệ response

Khi source schema thay đổi, **response contract không tự được nới rộng**. Vấn đề không chỉ là API version có còn tương thích hay không, mà là field mới có được phép xuất hay không.

### Thay đổi thường gặp

| Thay đổi | Rủi ro | Response rule |
| --- | --- | --- |
| DB thêm identityNumber | Mapper tự động thêm vào DTO chung | Giữ explicit allowlist; migration/review. |
| REST DTO thêm fraudScore | Old clients có thể nhận dữ liệu mới | Audience/field necessity approval trước phát hành. |
| GraphQL thêm nested customer field | Client có thể chọn data chưa được authorize | Resolver/schema policy + tests. |
| Protobuf thêm field number mới | Legacy consumer có thể thấy dữ liệu không cần | Output contract version và recipient scope. |
| Event schema đổi v1 → v2 | Subscribers nhận raw field mới | Consumer contract/version migration. |
| Rename field | Policy theo tên cũ không match | Stable field identity và alias mappings. |
| Field bị deprecated | Server vẫn tiếp tục phát nó | Removal plan với security/privacy validation. |
| New response format | CSV/gRPC không có cùng filter | Uniform contract enforcement per encoder. |

### Additive change không luôn “an toàn”

Theo góc độ API compatibility, thêm một optional field đôi khi được coi là thay đổi tương thích. Theo privacy, **bổ sung dữ liệu nhạy cảm vào response có thể tạo disclosure mới** dù client cũ bỏ qua. Cần đánh giá **purpose, recipient và field authorization** trước release, không chỉ schema validator báo compatible.

### Contract tests

Với mỗi endpoint/audience/version, giữ một **serialized field allowlist snapshot** bằng synthetic fixtures. Khi một field mới xuất hiện, CI yêu cầu người phụ trách xác nhận classification/necessity, không tự update golden file để test PASS.

## 35. Policy-as-data: chuẩn hóa quyết định tối thiểu hóa response

Ví dụ YAML sau là **mô hình quản trị và thực thi**, không phải cấu hình có sẵn cho Spring Boot, GraphQL, gRPC hay broker. Cần ánh xạ rule vào gateway, service authorization, DTO mapper, serializer và message publication với kiểm thử runtime.

~~~yaml
responseFieldMinimizationPolicy:
  policyId: API_MESSAGE_RESPONSE_MINIMIZATION
  version: "3.0"
  approvalState: APPROVED
  ownerRole: api_data_governance
  serviceOwnerRole: service_data_owner
  securityReviewerRole: application_security
  privacyReviewerRole: data_protection
  classificationRegistryRef: TRUSTED_FIELD_CLASSIFICATION
  purposeRegistryRef: APPROVED_PROCESSING_PURPOSES
  consumerRegistryRef: APPROVED_API_MESSAGE_CONSUMERS

  sourceOfTrust:
    requireAuthenticatedPrincipal: true
    requireTrustedTenantAndObjectBinding: true
    ignoreClientClaimedClassificationForDowngrade: true
    disallowClientClaimedPurposeWithoutValidation: true
    requireVersionedSourceAndOutputContracts: true

  outputRules:
    defaultUnknownFieldAction: DENY
    fieldDecisionMode: INTERSECT_CONTRACT_NECESSITY_AUTHORIZATION
    requireExplicitFieldAllowlist: true
    requireNestedPathAllowlist: true
    allowlistInsteadOfBlacklist: true
    prohibitSerializationOfPersistenceEntities: true
    prohibitUnreviewedMapOrObjectDump: true
    prohibitSecretsInNormalResponses: true
    requireActionAndPurposeForSensitiveFields: true
    requireRecordAndFieldLevelAuthorization: true
    requireDataPrecisionReview: true
    requireResponseContractSchemaValidation: true
    requireSourceQueryProjectionWhenFeasible: true

  interfaces:
    rest:
      requireAudienceSpecificDtos: true
      prohibitRawEntityResponse: true
      enforceAllowedFieldsets: true
    graphql:
      requireObjectAndFieldResolverAuthorization: true
      requireQueryDepthAndComplexityBudgets: true
      prohibitUnsafeNestedTraversal: true
    grpc:
      requireVersionedProtoResponseContracts: true
      validateRequestedFieldMaskAgainstRights: true
    events:
      prohibitUnreviewedFullEntityPublication: true
      requireConsumerSpecificFieldContracts: true
      registerReplayAndDlqCopies: true
    webhooks:
      requireApprovedRecipientAndPurpose: true
      requireMinimalExternalEventSchemas: true
      prohibitRawErrorPayloadForwarding: true
    aiTools:
      requireEndUserScopedToolAuthorization: true
      prohibitFullCustomerProfileByDefault: true
      prohibitRawToolPayloadInTelemetry: true

  volumeAndInference:
    requireBoundedPageSizeAndBatchSize: true
    reviewSensitiveFilterAndSortFields: true
    requireBulkExportAuthorizationSeparateFromRead: true
    reviewSmallGroupAggregationAndRepeatedQueries: true
    limitNestedGraphDepthAndCardinality: true

  copiesAndTelemetry:
    classifyResponseBodiesAndDerivedCopies: true
    prohibitRawResponseBodyLogsByDefault: true
    requireUserAndContractScopedCacheRules: true
    requireRecipientAndRegionReview: true
    registerExportAndWebhookCopyLineage: true
    applyRetentionAndDeletionReconciliation: true

  releaseGate:
    requireApprovalForNewExposedField: true
    requireContractVersionAndOwner: true
    requireSerializedOutputAllowlistTests: true
    requireCrossTenantAndDeniedFieldTests: true
    requireErrorAndPartialResponseTests: true
    verifyRuntimeMapperSerializerAndSinks: true

  reviewTriggers:
    - new_field_or_nested_json_path
    - new_consumer_or_vendor_recipient
    - changed_purpose_or_owner_permission
    - new_export_stream_or_graphql_resolver
    - new_jackson_or_serialization_behavior
    - new_ai_tool_or_agent_workflow
    - schema_or_classifier_version_change
    - unauthorized_data_exposure_finding
    - changed_retention_or_deletion_decision
~~~

### Hai điểm quan trọng khi triển khai

**defaultUnknownFieldAction: DENY** có thể được triển khai bằng serialization contract allowlist hoặc validation gate; không có nghĩa mọi request gây lỗi 500. Tùy API, hệ thống có thể **fail response safely, omit unapproved fields hoặc block deployment**, miễn hành vi được xác định trước và không phát raw data. **requireSourceQueryProjectionWhenFeasible** ghi nhận khả năng engine/API có giới hạn, không biến mapper bỏ field thành đủ cho mọi trường hợp.

### Chính sách chỉ có hiệu lực khi có enforcement

Một YAML nói “prohibitRawEntityResponse” chưa chặn controller trả OrderEntity. Cần **build-time lint/contract test, role/field decision, runtime serialization validation và kiểm thử log/copy**; nếu không, policy chỉ là ý định.

## 36. Manifest JSON: một response contract có chứng cứ theo field

Manifest nên lưu **schema/version, owner, purpose, audience, allowed fields, source mapping, label provenance và quyết định kiểm soát**. Không nên chứa raw customer data, bearer URL hoặc token.

~~~json
{
  "contractRef": "ORDER_LIST_ITEM@3",
  "surfaceRef": "REST_GET_CUSTOMER_ORDERS",
  "method": "GET",
  "routeTemplate": "/api/v1/orders",
  "ownerRef": "commerce-order-data-owner",
  "approvedPurposeRef": "CUSTOMER_ORDER_OVERVIEW",
  "audienceRef": "AUTHENTICATED_ORDER_OWNER",
  "classificationVocabularyRef": "DATA_LABELS@2",
  "sourceSchemaVersionRef": "commerce-orders-schema@18",
  "contractVersion": 3,
  "fields": [
    {
      "fieldRef": "order.summary.orderRef",
      "jsonPath": "$.items[*].orderRef",
      "sourceFieldRef": "orders.order_ref",
      "categoryRef": "LINKABLE_IDENTIFIER",
      "sensitivity": "CONFIDENTIAL_IN_CONTEXT",
      "necessityDecisionRef": "necessity-opaque-11",
      "authorizationRef": "OWNER_SCOPED_READ"
    },
    {
      "fieldRef": "order.summary.status",
      "jsonPath": "$.items[*].status",
      "sourceFieldRef": "orders.status",
      "categoryRef": "ORDER_STATUS",
      "sensitivity": "INTERNAL",
      "necessityDecisionRef": "necessity-opaque-12"
    },
    {
      "fieldRef": "order.summary.totalDisplay",
      "jsonPath": "$.items[*].totalDisplay",
      "sourceFieldRef": "orders.total_display",
      "categoryRef": "ORDER_TOTAL",
      "sensitivity": "CONFIDENTIAL_IN_CONTEXT",
      "necessityDecisionRef": "necessity-opaque-13"
    },
    {
      "fieldRef": "order.summary.updatedAt",
      "jsonPath": "$.items[*].updatedAt",
      "sourceFieldRef": "orders.updated_at",
      "categoryRef": "OPERATIONAL_TIMESTAMP",
      "sensitivity": "INTERNAL",
      "necessityDecisionRef": "necessity-opaque-14"
    }
  ],
  "excludedCategoryRefs": [
    "CONTACT",
    "ID_DOCUMENT",
    "AUTH_SECRET",
    "INTERNAL_SUPPORT_NOTE"
  ],
  "policy": {
    "decisionRef": "response-policy-opaque-31",
    "policyRef": "API_MESSAGE_RESPONSE_MINIMIZATION@3.0",
    "fieldsetState": "APPROVED",
    "requireTrustedTenantCheck": true,
    "separateBulkExportAction": true,
    "clientFieldRequestCanOnlyNarrow": true
  },
  "lifecycle": {
    "cachePolicyRef": "PRIVATE_USER_SCOPED_CACHE",
    "telemetryPolicyRef": "METADATA_ONLY_API_EVENTS",
    "retentionPolicyRef": "API_RESPONSE_COPY_LIFECYCLE",
    "reviewEventRef": "schema-or-permission-change"
  }
}
~~~

### Manifest không được coi là ảnh chụp dữ liệu thật

Nó mô tả **contract dự kiến**. Cần kiểm tra **serialized response thực tế**, bao gồm nested fields, error responses, GraphQL resolvers và async events. Một field có sourceFieldRef hợp lệ vẫn có thể **không cần thiết với recipient**; sự tồn tại trong registry chưa cho quyền xuất.

### Response classification khác source classification

Source table chứa RESTRICTED data không có nghĩa mọi API response phải chứa nó. Một output projection đã xác minh có thể có handling riêng, nhưng **nguồn, query plan có quyền đọc raw và backups vẫn giữ nhãn của chúng**. Không dùng nhãn của output nhỏ để hạ nhãn database.

## 37. SQL catalog: theo dõi field nào được phát cho consumer nào

Ví dụ PostgreSQL dưới đây là **catalog metadata**, không tự tạo permissions. Nó giúp phát hiện field mới có nguy cơ đi ra ngoài và tách quyền **READ_ORDER_SUMMARY** với **EXPORT_ORDER_DATA**.

~~~sql
CREATE SCHEMA IF NOT EXISTS api_governance;

CREATE TABLE api_governance.response_contract (
    contract_ref          text PRIMARY KEY,
    surface_ref           text NOT NULL,
    contract_version      text NOT NULL,
    audience_ref          text NOT NULL,
    action_ref            text NOT NULL,
    purpose_ref           text NOT NULL,
    owner_ref             text NOT NULL,
    policy_ref            text NOT NULL,
    source_schema_ref     text NOT NULL,
    approval_state        text NOT NULL,
    last_verified_at      timestamptz
);

CREATE TABLE api_governance.contract_output_field (
    contract_ref          text NOT NULL
        REFERENCES api_governance.response_contract(contract_ref),
    field_ref             text NOT NULL,
    output_path_ref       text NOT NULL,
    source_field_ref      text NOT NULL,
    data_category_ref     text NOT NULL,
    sensitivity_ref       text NOT NULL,
    necessity_decision_ref text NOT NULL,
    authorization_rule_ref text,
    field_state           text NOT NULL,
    PRIMARY KEY (contract_ref, field_ref)
);

CREATE TABLE api_governance.response_consumer (
    consumer_ref          text NOT NULL,
    contract_ref          text NOT NULL
        REFERENCES api_governance.response_contract(contract_ref),
    recipient_ref         text NOT NULL,
    approved_purpose_ref  text NOT NULL,
    access_policy_ref     text NOT NULL,
    enabled_at            timestamptz,
    PRIMARY KEY (consumer_ref, contract_ref)
);

CREATE TABLE api_governance.output_copy_registry (
    copy_ref              text PRIMARY KEY,
    contract_ref          text NOT NULL
        REFERENCES api_governance.response_contract(contract_ref),
    recipient_ref         text NOT NULL,
    destination_ref       text NOT NULL,
    copy_kind             text NOT NULL,
    effective_label_ref   text NOT NULL,
    retention_policy_ref  text NOT NULL,
    disposition_state     text NOT NULL,
    verified_at           timestamptz
);
~~~

### Truy vấn tìm response contracts có field chưa duyệt

~~~sql
SELECT
    c.contract_ref,
    c.surface_ref,
    c.audience_ref,
    f.field_ref,
    f.output_path_ref,
    f.field_state
FROM api_governance.response_contract AS c
JOIN api_governance.contract_output_field AS f
  ON f.contract_ref = c.contract_ref
WHERE f.field_state <> 'APPROVED'
   OR c.approval_state <> 'APPROVED'
ORDER BY c.contract_ref, f.output_path_ref;

-- Những bản export/response copy vẫn chưa có trạng thái được xác minh.
SELECT
    copy_ref,
    contract_ref,
    recipient_ref,
    destination_ref,
    disposition_state
FROM api_governance.output_copy_registry
WHERE verified_at IS NULL
   OR disposition_state IN ('UNKNOWN', 'REVIEW_REQUIRED', 'PARTIAL');
~~~

**Catalog không tự phát hiện field Java mới** nếu không có schema/serialization extractor hoặc CI test đối chiếu. Phải so sánh catalog allowlist với **OpenAPI/GraphQL schema/proto descriptors và payload đã serialize**, đồng thời thử runtime quyền thực. Không chỉ dựa việc query SQL không trả hàng để kết luận an toàn.

## 38. Mã giả: xây response từ giao của contract và quyền

~~~text
function produceMinimalOrderResponse(request, authenticatedPrincipal):
    actor = trustedIdentity.authenticate(authenticatedPrincipal)
    resourceScope = trustedAuthorization.resolveOwnerTenantScope(actor)
    purpose = trustedWorkflow.resolveApprovedPurpose(
        actor, request.action, request.route
    )
    if purpose is null:
        return SAFE_DENIAL("PURPOSE_NOT_AUTHORIZED")

    resource = trustedOrderRegistry.resolveWithinScope(
        request.orderRef, resourceScope
    )
    if resource is null:
        return SAFE_NOT_FOUND_OR_DENIAL()

    if not trustedAuthorization.canPerform(
        actor, request.action, resource, purpose
    ):
        return SAFE_DENIAL("RESOURCE_NOT_AUTHORIZED")

    contract = trustedResponseContractRegistry.resolve(
        request.route, request.action, actor.consumerType,
        version = request.negotiatedContractVersion
    )
    if contract is null or not contract.isApproved:
        return SAFE_FAILURE("OUTPUT_CONTRACT_UNAVAILABLE")

    requested = validatedClientFieldSelection(request.fields)
    fieldClassification = trustedClassificationRegistry.resolve(
        contract.sourceFieldRefs, contract.sourceSchemaVersion
    )
    if fieldClassification.incompleteOrStale:
        return SAFE_FAILURE_OR_RESTRICT("CLASSIFICATION_UNVERIFIED")

    necessary = trustedNecessityRegistry.allowedFor(
        contract, purpose, resource.currentLifecycleState
    )
    authorizedFields = trustedFieldPolicy.allowedFor(
        actor, resource, purpose, fieldClassification
    )

    effectiveFields = intersect(
        contract.allowedFields,
        necessary,
        authorizedFields,
        requested.ifPresentElseContractDefault()
    )
    if requested.hasUnknownOrForbiddenPaths:
        return SAFE_FIELD_SELECTION_ERROR_WITHOUT_RAW_VALUES()

    if not effectiveFields.satisfyMandatoryContractRequirements:
        return SAFE_DENIAL("REQUIRED_FIELDS_NOT_AUTHORIZED")

    rows = trustedQueryService.fetchMinimalProjection(
        resource, effectiveFields, tenantScope = resourceScope,
        volumeBudget = contract.recordLimit
    )
    output = trustedMapper.buildExactContractDto(rows, effectiveFields)
    if not trustedOutputValidator.onlyContainsAllowedPaths(output, effectiveFields):
        trustedAlerting.raiseMetadataOnly("OUTPUT_FIELD_CONTRACT_VIOLATION")
        return SAFE_FAILURE("OUTPUT_VALIDATION_FAILED")

    response = trustedSerializer.serialize(output)
    trustedAudit.recordDecisionMetadataOnly(
        actor, contract.ref, resource.opaqueRef,
        effectiveFields.ref, result = "SCOPED_RESPONSE"
    )
    return responseWithApprovedCachePolicy(response, contract)
~~~

### Quy tắc không thể bỏ

**No raw input values in errors/logs.** Nếu client yêu cầu field không được phép, không echo giá trị của field/record vào validation error. **No automatic permission union** giữa nhiều records/consumers. **No output after failed validation.** Nếu serialization xảy ra sau output validation và custom serializer có thể thêm trường, cần **validate serialized keys tại boundary cuối cùng** hoặc bảo đảm encoder bị giới hạn bởi schema được kiểm thử.

### Query projection dưới quyền và tiêu chí hiệu năng

Đừng xây SQL bằng cách nối trực tiếp chuỗi field từ client. Map **stable approved field IDs** sang query expressions có parameterization và engine-specific validation. Một query chỉ lấy few fields vẫn cần **object authorization, row limit, tenant ownership và result set sensitivity**.

## 39. Mã giả: phát message theo consumer và version riêng

~~~text
function publishOrderStatusChanged(sourceEvent):
    sourceRef = trustedEventSource.verifyOrigin(sourceEvent)
    consumers = trustedConsumerRegistry.approvedSubscribers("ORDER_STATUS_CHANGED")

    for consumer in consumers:
        contract = trustedEventContractRegistry.getApproved(
            eventType = "ORDER_STATUS_CHANGED",
            consumer = consumer,
            version = consumer.negotiatedContractVersion
        )
        if contract is null:
            markDeliveryRestricted(consumer, "CONTRACT_UNKNOWN")
            continue

        if not trustedPolicy.isPurposeAndRecipientAllowed(
            consumer, sourceRef, contract
        ):
            markDeliveryRestricted(consumer, "RECIPIENT_NOT_ALLOWED")
            continue

        eventProjection = trustedEventMapper.projectExactAllowedFields(
            sourceEvent,
            contract.fields,
            classification = trustedFieldRegistry.current()
        )
        if not trustedOutputValidator.valid(
            eventProjection, contract
        ):
            markDeliveryRestricted(consumer, "OUTPUT_SCHEMA_VIOLATION")
            continue

        trustedBrokerPublisher.publishToApprovedDestination(
            consumer.destinationRef,
            eventProjection,
            retention = contract.retentionRef
        )
        trustedCopyRegistry.registerOutboundEvent(
            consumer.ref, contract.ref, eventProjection.opaqueEventRef
        )
~~~

### Vì sao không chỉ một topic full entity?

Một broker topic có thể có nhiều consumers với **mục đích, regions, quyền và thời hạn khác nhau**. Khi cần chia sẻ PII thực sự với một consumer được duyệt, có thể chọn **audience-specific topic hoặc API retrieval theo quyền**, thay vì broadcast cùng payload cho mọi subscriber. Hãy lưu ý **retained messages/replay history**: xóa field khỏi schema v2 không tự xóa payload v1 đang nằm ở queue/DLQ hoặc provider backups.

## 40. Java unit test: kiểm tra chính xác tập field đã serialize

Test chỉ nhìn source code của DTO chưa đủ. Cần serialize qua đúng ObjectMapper/encoder đang dùng rồi **so khớp tập key với allowlist**. Với nested structures, cần kiểm tra **path tree** và tất cả phần tử collection, không chỉ root.

### JUnit 5 + Jackson cho OrderListItemResponse

~~~java
package com.example.orders.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class OrderListItemResponseTest {

    private final ObjectMapper mapper =
        new ObjectMapper().findAndRegisterModules();

    @Test
    void responseContainsOnlyApprovedFields() throws Exception {
        OrderListItemResponse response = new OrderListItemResponse(
            "order-opaque-42",
            "IN_TRANSIT",
            new BigDecimal("120.00"),
            Instant.parse("2026-11-30T09:00:00Z")
        );

        String serialized = mapper.writeValueAsString(response);
        JsonNode json = mapper.readTree(serialized);

        Set<String> actualFields = new HashSet<>();
        json.fieldNames().forEachRemaining(actualFields::add);

        assertEquals(
            Set.of("orderRef", "status", "totalDisplay", "updatedAt"),
            actualFields
        );

        assertFalse(json.has("contactPhone"));
        assertFalse(json.has("deliveryAddress"));
        assertFalse(json.has("identityDocumentRef"));
        assertFalse(json.has("paymentToken"));
        assertFalse(json.has("internalSupportNote"));
    }
}
~~~

**Giả định test:** class record ở mục 11 và dependency Jackson hỗ trợ Java Time module đang nằm trên classpath. Không khẳng định test này đã chạy trong project thực tế; cần cấu hình test environment và ObjectMapper giống runtime (modules, serializers, naming policies, mixins, filters). Một test root-level keyset PASS không thay **authorization, nested output, cache và transport tests**.

### Test cần thêm khi nhiều DTO/contract

- **Exact key allowlist** cho từng audience và API version.
- **Nested path allowlist** cho customer/shipping/attachments và arrays.
- **Unauthorized principal** không nhận field có nhãn cao hơn.
- **Negative tenant/ownership** không trả record bên ngoài phạm vi.
- **Error/partial success** không in raw input, entity hoặc credentials.
- **GraphQL aliases/fragments, gRPC field masks, event replay** không bypass.
- **Backward compatibility** không tự giữ field nhạy cảm đã được loại.
- **Mapper/schema drift** khi source thêm field mới không làm output thay đổi.

## 41. OpenAPI/JSON Schema: hợp đồng đầu ra đóng theo audience

Tài liệu API có thể mô tả response schemas và được dùng để sinh client/test fixtures. Ví dụ một phần OpenAPI 3.1:

~~~yaml
openapi: 3.1.0
info:
  title: Order Overview API
  version: 3.0.0
paths:
  /api/v1/orders:
    get:
      operationId: listMyOrders
      responses:
        "200":
          description: Authorized minimal order list
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [items]
                properties:
                  items:
                    type: array
                    maxItems: 100
                    items:
                      $ref: "#/components/schemas/OrderListItem"
                  nextCursor:
                    type: [string, "null"]
components:
  schemas:
    OrderListItem:
      type: object
      additionalProperties: false
      required: [orderRef, status, totalDisplay, updatedAt]
      properties:
        orderRef:
          type: string
        status:
          type: string
        totalDisplay:
          type: number
        updatedAt:
          type: string
          format: date-time
~~~

**additionalProperties: false** thể hiện ý định contract đóng, nhưng **OpenAPI document không tự ngăn serializer thực tế phát thêm trường**. Phải dùng validator/test phù hợp, không suy rằng có file specification nghĩa là enforcement đã xong. Ngoài ra **maxItems** trong schema response không thay server-side pagination limit hoặc authorization.

### Vấn đề backward compatibility

Nếu client v1 cần một field cũ, cần đánh giá liệu có thể **retire/migrate**. Giữ một endpoint legacy trả raw customer profile vô hạn là duy trì exposure. Có thể sử dụng **versioned contracts, expiry/deprecation plan và consumer inventory**; trường nhạy cảm không nên ở lại chỉ vì “client nào đó có thể đang dùng”.

### Contracts cho các bề mặt khác

- **GraphQL schema** cần field-level resolver policy và query complexity controls.
- **Protobuf descriptors** cần field identity, version/compatibility và output-mask enforcement.
- **AsyncAPI/event schemas** cần audience/topic/retention và consumer approval.
- **Webhook contracts** phải có recipient/purpose cụ thể và payload projection.
- **AI tool schema** cần hạn chế input/output fields, không chỉ mô tả tự nhiên cho model.

## 42. Ma trận kiểm thử end-to-end Minimize response fields

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| GET order list từ owner hợp lệ | Chỉ summary fields được duyệt, đúng tenant và giới hạn records. |
| GET order list từ user tenant khác | Không trả bất kỳ dữ liệu record ngoài quyền. |
| Entity thêm trường identityDocumentRef | DTO/order list serialized output không tự có trường mới. |
| DTO thêm field tự động không review | Contract test FAIL, release gate yêu cầu review. |
| Client xin fields=paymentToken | Field request bị deny/ignore an toàn, không lộ token. |
| Client xin nested fields=customer.* | Không trả child fields ngoài nested allowlist. |
| Client dùng alias/case variation | Normalization không vượt qua policy. |
| Endpoint dùng SELECT * nhưng DTO ít fields | Review nhận diện overfetching tại nguồn; tối ưu projection. |
| ORM lazy association chứa customer profile | Không tự serialize/load graph nhạy cảm do response path. |
| Unauthorized record nhưng field chỉ status | Vẫn deny do object/tenant authorization. |
| Batch chứa đơn A và B không cùng quyền | Quyền được xét per-item, không rò fields/metadata của B. |
| Employee role có quyền support ticket | Chỉ case được phân công, trường phù hợp purpose. |
| Employee không có quyền đọc riskScore | Field bị omit/deny dù user có quyền xem order. |
| Contact phone missing vs redacted | Không dùng null/shape để lộ trạng thái ngoài policy. |
| Order list pageSize=1.000.000 | Server giới hạn hoặc từ chối theo approved volume budget. |
| Enumerate các cursor liên tiếp | Không bypass owner/tenant hoặc bulk export policy. |
| Sort/search theo field restricted | Field filter/sort bị kiểm tra, không tạo inference oracle. |
| GraphQL request nested customer.identityDocumentRef | Field resolver/access policy deny. |
| GraphQL alias/fragments và query depth lớn | Không bypass auth hoặc query complexity budget. |
| GraphQL subscription sau revoke quyền | Không tiếp tục gửi protected events sau policy transition. |
| gRPC response FieldMask xin secret field | Requested mask không thể vượt contract/field auth. |
| Protobuf v2 thêm sensitive field | Legacy v1 recipient không tự nhận raw field. |
| Kafka event ORDER_STATUS_CHANGED | Payload chỉ chứa event metadata và approved status fields. |
| Broker subscriber mới chưa được phê duyệt | Không nhận topic/payload ngoài scope. |
| Webhook đối tác status-only | Không có email/address/payment/identity fields. |
| Webhook retry/DLQ | Không tạo raw full-entity copy, có TTL và lineage. |
| SSE/WebSocket phát change event | Event schema tối thiểu, kiểm tra subscription/permission. |
| Error 400 validation chứa raw request | Response chỉ gồm safe errorCode/correlationRef. |
| Error 500 upstream chứa response body | Raw payload không vào caller response/log vendor. |
| CDN cache chứa admin representation | Không trả cho customer do cache key/scope. |
| Principal mất quyền sau cache fill | Cache invalidation/re-evaluation không phục vụ field cũ. |
| Browser offline mode | Chỉ fields được duyệt, có thời hạn và controls. |
| Export CSV từ order list | Export contract riêng và không dùng SELECT * mặc định. |
| PDF report có hidden metadata | Không lộ fields ngoài contract trong underlying file. |
| AI order-status tool | Chỉ order status/ETA, không full customer profile. |
| RAG retrieval với document khác tenant | ACL/field policy chặn trước model input. |
| Source có support note PII trong free text | Không xuất raw note qua summary contract. |
| Metric/span attribute có email hoặc phone | Field bị loại trong telemetry, không thành log copy. |
| Schema đổi và contract registry stale | High-risk response không tự mở field mới. |
| Classification registry unavailable | Không fail-open cho field có rủi ro cao. |
| Purpose/recipient thay đổi | Re-authorize và chọn contract tương ứng. |
| Subject correction/deletion sau cache/event | Có lifecycle review, suppression/reconciliation khi phù hợp. |
| Raw event từ version cũ được replay | Consumer version/policy/replay gate không cho raw field đã bỏ. |
| External vendor xin bulk customer export | READ không mặc định cấp EXPORT, cần approval riêng. |
| Synthetic secret canary trong response logging | Không xuất trong gateway/collector/vendor sinks. |

### Ba lớp xác minh

**Unit:** mapper, field contract, classification lookup, auth predicates, missing/unknown field handling. **Integration:** JPA/SQL projection, Jackson, GraphQL resolvers, gRPC serializers, broker, webhook, cache và API gateway. **End-to-end:** synthetic data qua đường consumer thực, negative cross-tenant/field tests, kiểm tra payload và các bản copy có thể quan sát.

### Vì sao chỉ snapshot test body chưa đủ?

Một test trả đúng 4 JSON keys chưa chứng minh **người dùng được phép xem record, SQL không lấy raw secret, error body không rò, vendor logs không chứa response hoặc cache không bị chia sẻ**. Báo cáo phải nêu rõ **phạm vi đã kiểm chứng và các giới hạn**, không tự khẳng định toàn hệ thống an toàn vì một test PASS.

## 43. Metrics, monitoring và cảnh báo response overexposure

| Metric | Ý nghĩa | Hướng điều tra |
| --- | --- | --- |
| **Contract coverage** | Tỷ lệ API/event surfaces có owner, purpose và schema | Legacy endpoint chưa có contract. |
| **Field necessity coverage** | Field output có decision vì sao cần | Dư field hoặc unclear purpose. |
| **Unknown output field violations** | Serialized keys ngoài allowlist | DTO/mapper/serializer drift. |
| **Source vs output field ratio** | Query fetching more fields than returning | Overfetching và ORM graph load. |
| **Sensitive field exposures by purpose** | Trường nhạy cảm xuất cho audience/action nào | Overbroad recipient rights. |
| **Denied field request rate** | Client xin field không được phép | Misuse, deprecated clients hoặc probing. |
| **Cross-tenant negative test pass** | Policy không trả records tenant khác | Authorization regression. |
| **Export volume by category** | Scope row/field khi bulk export | Unusual disclosure và approval bypass. |
| **Webhook payload contract violations** | Field mới hoặc unexpected nested data | Serializer/version drift. |
| **Message subscriber scope drift** | Consumer mới/expanded topic access | Purpose/recipient review thiếu. |
| **Cache representation mismatch** | Serving field set cho sai principal | Shared cache contamination. |
| **Excessive response bytes/record count** | Dấu hiệu response quá lớn | Full entity or overly broad batch. |
| **Error response sensitive findings** | Validation/errors phát raw PII | Exception mapping hoặc gateway bypass. |
| **Response body telemetry leakage** | Logs/APM/vendored copies có raw payload | HTTP body logging/SDK settings. |
| **AI tool response excess fields** | Model nhận fields không cần | Generic tool API/overbroad retrieval. |
| **Stale contract and classification versions** | Producer mới nhưng policy cũ | Migration/release gate. |
| **Revoked-access cache hits** | Cached sensitive representation còn phục vụ | Invalidation/policy stale. |
| **Derived copy disposition backlog** | Exports/replays/offline copies hết mục đích | Retention/deletion workflow. |

### Đo nhưng không tạo dữ liệu nhạy cảm mới

Monitoring nên đếm theo **contractRef, serviceRef, eventType, dataCategory, action, decisionCode, error class, time window**; không gắn email, phone, customerRef làm metric labels. Để điều tra một record cụ thể, dùng **opaque evidenceRef** và quyền case-scoped, không lưu plaintext trong dashboard.

### KPI thiếu chiều sâu

“Response nhỏ hơn 50% bytes” chưa chứng minh field nhạy cảm bị loại: một secret dài 32 ký tự vẫn có thể bị phát. “100% endpoints documented” cũng không chứng minh runtime chỉ trả schema đã công bố. Phải đo **exact fieldsets, authorization correctness, real data paths và leak regression**.

## 44. Runbook khi API/message đã phát dữ liệu thừa

Khi phát hiện response chứa field ngoài scope, cần xử lý như **sự cố công bố dữ liệu**, không đơn giản chỉ xóa field ở DTO rồi đóng ticket.

### Quy trình

1. **Xác nhận:** endpoint/event/contract version, field/category, consumer, sample timestamp và mức tin cậy; không paste raw PII/secret vào ticket.
2. **Contain source:** tạm chặn field/endpoint/export hoặc subscriber theo phạm vi cần thiết; sửa mapper/serializer/query và ngăn cache tiếp tục phục vụ.
3. **Xác định thời điểm bắt đầu/kết thúc:** version deploy, migration, SDK/contract changes và số người nhận có khả năng bị ảnh hưởng.
4. **Discover copies:** browser/mobile caches, CDN, gateway, app logs, APM/vendor, Kafka/DLQ, webhook retry, exports/BI, SaaS và offline devices.
5. **Đánh giá actual exposure:** ai được quyền, access/download/replay logs có evidence gì, vùng/đối tác nào; phân biệt **potential exposure** và **confirmed read/export**.
6. **Secret response:** nếu token/credential có thể sử dụng đã lộ, phối hợp owner đánh giá revoke/rotate; sửa code thôi chưa vô hiệu hóa secret.
7. **Reclassify affected outputs:** bảo vệ copies theo data category thực, owner/purpose/retention và valid holds.
8. **Remediate:** invalidate cache, giới hạn exports, yêu cầu partner/vendor xử lý copy theo hợp đồng, xử lý logs/queue/backup khi phù hợp.
9. **Verify:** serialized output keys, cross-tenant/access tests, cache behavior, message replay, vendor routing và incident timeline.
10. **Prevent recurrence:** contract gate, API schema version review, field necessity evidence, CI tests, alerts và assigned owner/action items.

### Không khẳng định đã xóa mọi bản nếu chưa có bằng chứng

Revoke presigned link hoặc xóa một response cache **không làm mất bản mà vendor/client đã tải**. Trạng thái nên phân biệt **SOURCE_FIXED, CACHE_INVALIDATED, PARTNER_NOTIFIED, COPY_PENDING_DISPOSITION, PROVIDER_ATTESTED** và những scope chưa xác minh.

### Audit sự cố vẫn phải tối thiểu hóa

Để điều tra, audit có thể lưu **fieldRef, contractRef, policyDecisionRef, recipientRef, affected count/time window và evidence reference**, không nhân bản nguyên contact records. Nếu cần giữ bằng chứng theo valid hold, tách riêng evidence store có quyền hẹp/retention phù hợp khỏi debug logs thông thường.

## 45. Bài tập tình huống: response fields vượt quá nhu cầu ở một nền tảng giao hàng

Một nền tảng thương mại điện tử triển khai Spring Boot với REST API, GraphQL, gRPC nội bộ và Kafka/Webhook để giao tiếp với đối tác. Dữ liệu nằm trong PostgreSQL nhiều tenant.

### Kiến trúc và dữ liệu

~~~text
Database:
  orders:
    tenantRef, orderRef, customerRef, status, totalAmount,
    deliveryAddress, contactPhone, updatedAt, internalRiskScore,
    internalSupportNote, identityDocumentRef

  customer_profile:
    tenantRef, customerRef, contactEmail, contactPhone,
    savedAddress, preferences, identityVerificationStatus

  payment:
    orderRef, paymentState, paymentProviderRef,
    paymentToken, retrySecret

  support_ticket:
    ticketRef, orderRef, assignedAgentRef, message,
    attachmentRefs, internalNotes

Applications:
  web and mobile BFF: list order cards, view shipment status
  shipping-service: create shipment for approved carrier
  support portal: agent handles assigned tickets
  analytics pipeline: counts and delivery latency by region
  AI assistant: tool getOrder to answer "đơn đang ở đâu?"
  merchant webhook: notify order status changes

Existing implementation:
  Spring MVC returns OrderEntity from GET /orders/{orderRef}
  list endpoint returns List<OrderEntity> with nested customer
  JPA repository uses SELECT entire entity for all use cases
  GraphQL Order type exposes customer.contactEmail and internalRiskScore
  GraphQL resolver checks authentication at root only
  gRPC GetOrder returns an OrderFullResponse shared by all services
  Kafka publishes whole OrderEntity on ORDER_UPDATED
  webhook forwards the same Kafka payload to merchants
  AI tool getOrder receives full customer and payment objects

Permissions:
  tenantRef is accepted from a caller-supplied HTTP header
  one support role has broad orders table SELECT
  every authenticated user can query GraphQL order by orderRef
  merchant can receive events for its own orders only by contract
  mobile app stores last 100 API responses offline

Caching and logs:
  CDN cache key contains only URL path
  response body logging is enabled at API gateway
  collector forwards sampled errors to observability SaaS
  async export job stores CSV for 180 days by default
  Kafka event and webhook replay history are retained separately

Recent changes:
  orders.identityDocumentRef newly added to OrderEntity
  a new serializer auto-includes all non-null getters
  support notes sometimes contain sensitive free text
  one customer has approved contact-data correction/deletion
  a support agent loses access to a ticket during a live session
  merchant API client asks fields=* for convenience
  the team wants a single generic DTO for REST, GraphQL and Kafka

Observed:
  web list needs only orderRef, status, totalDisplay and updatedAt
  carrier requires address and contact relay for an active shipment
  BI only needs daily counts and delay rates by region bucket
  AI only needs orderRef, shipping state and ETA
  actual JSON response includes identityDocumentRef and internalRiskScore
  a user from tenant A can guess tenant B's orderRef and see status

Proposed quick fix:
  hide sensitive fields in the frontend
  add @JsonIgnore to paymentToken
  keep one response entity for all endpoints and brokers
  encrypt network traffic with TLS
  wait until mobile apps update before removing any fields
~~~

### Nhiệm vụ thực hành

1. **Data map:** liệt kê nguồn, data categories, field classifications, approved consumers, copies và recipients.
2. **Necessity matrix:** chọn đúng output fields cho web list, owner detail, carrier, support, BI, AI tool, merchant webhook.
3. **Root cause:** chỉ ra vì sao frontend hide và TLS không giải quyết excessive data exposure.
4. **Authorization:** sửa thiết kế tenant ownership, per-resource/action và field-level policy; xử lý caller-supplied tenantRef.
5. **REST:** thiết kế DTO allowlist, query projection và error contract tối thiểu.
6. **GraphQL:** kiểm tra resolver authorization, selection sets, aliases, nested fields và query depth.
7. **gRPC:** tách response contract và xem cách áp FieldMask nếu client yêu cầu.
8. **Kafka/webhook:** thiết kế status event payload, subscriber approval, replay và DLQ.
9. **Caching:** xử lý CDN cache key, user/tenant scope, permission changes và offline mobile copies.
10. **AI:** viết tool response chỉ có trường cần để trả lời trạng thái đơn, không gửi profile/payment.
11. **Exports:** phân biệt quyền READ với EXPORT, kiểm tra CSV fields/volume/retention.
12. **Schema drift:** xây release gate khi OrderEntity thêm identityDocumentRef/serializer đổi.
13. **Correction/deletion:** đánh giá dữ liệu đã phát qua cache, webhook, logs và các bản export.
14. **Tests/metrics:** chứng minh tenant B không lộ, forbidden fields không xuất và runtime không ghi raw response.
15. **Evidence:** phân biệt policy/configured với effective enforcement và những copies chưa thể xác minh.

## 46. Hướng giải tham khảo cho tình huống

### Bước 1 – Chọn contract theo purpose và recipient

| Consumer | Contract đề xuất | Field scope |
| --- | --- | --- |
| **Web order list** | ORDER_LIST_ITEM@3 | orderRef, status, totalDisplay, updatedAt. |
| **Owner order detail** | OWNER_ORDER_DETAIL@2 | Approved order items, total, shipment summary, limited address nếu cần. |
| **Carrier** | CARRIER_SHIPMENT_INSTRUCTION@4 | shipmentRef, address fields thực cần, contact relay và time window. |
| **Support assigned case** | SUPPORT_CASE_SUMMARY@3 | ticketRef, approved message excerpt, status, relevant orderRef; nội dung nhạy cảm theo case. |
| **BI** | DELIVERY_REGION_METRICS@2 | regionBucket, dayBucket, orderCount, delay metrics; đánh giá nhóm nhỏ. |
| **AI tool** | ORDER_STATUS_TOOL@2 | orderRef, status, ETA, high-level reasonCode. |
| **Merchant webhook** | MERCHANT_ORDER_STATUS_CHANGED@2 | eventId, merchantOrderRef, eventType, status, occurredAt. |

Các hợp đồng này có thể cùng đọc một nguồn, nhưng **không lấy union fields** của tất cả rồi cấp cho mọi consumer. Một đối tác nhận address để giao hàng cũng không tự được phép đọc paymentToken hoặc identityDocumentRef. Nếu contact relay đã đáp ứng nhu cầu, không gửi raw contactPhone.

### Bước 2 – Chặn lộ dữ liệu tenant khác trước

Chỉ dùng **trusted principal → authorized tenant/record scope**, không tin tenantRef từ header tự khai. API lấy resource trong scope, kiểm tra ownership/assignment và action, sau đó mới chọn fields. Với GraphQL, resolver cho order và nested customer phải enforce cùng nguyên tắc. Test user A đoán orderRef B phải **không nhận status**, dù status chỉ là một trường.

### Bước 3 – Thay entity response bằng DTO projection

Tách **OrderEntity** khỏi **OrderListItemResponse**, **OrderDetailResponse** và các contracts khác. Truy vấn chọn chính xác columns cần cho mỗi use case; không dùng SELECT * hoặc auto-serialization. Khi identityDocumentRef được thêm vào entity, **không có đường tự xuất** sang các DTO đã duyệt; CI exact-keyset test chặn schema drift.

### Bước 4 – Tách API nội bộ, GraphQL, gRPC và message

GraphQL field resolvers kiểm tra quyền theo field, nested object và resource; selection set do client chọn chỉ có thể **thu hẹp**, không mở quyền. gRPC định nghĩa **OrderStatusResponse** thay dùng chung OrderFullResponse; nếu hỗ trợ field masks, server intersect với allowlist. Kafka phát **ORDER_STATUS_CHANGED** với event fields tối thiểu, không full entity; merchant webhook chọn mapping theo merchant-scoped authorized event. DLQ/replay vẫn cần retention và version rules.

### Bước 5 – Bảo vệ cache và logging

Đổi hoặc loại shared CDN caching cho personalized responses theo sensitivity; áp **cache policy/key theo principal/tenant/contract**, revalidate khi quyền thay đổi. Tắt raw response-body logging tại gateway, SDK và APM; chỉ ghi contractRef, status, recordCount, fieldCount và correlationRef. Mobile offline chỉ giữ subset thật cần và có lifecycle/permissions phù hợp.

### Bước 6 – Giảm dữ liệu cho BI, export và AI

BI chỉ nhận **aggregate metrics theo region/day bucket** đã đánh giá inference; không nhận full customer/order join nếu không có purpose. Export CSV là **action riêng** với projection, row limits, recipient/retention và private temporary storage. AI tool getOrderStatus chỉ nhận status/ETA; retrieval/access checks cần chạy trước model, không dựa vào prompt “đừng tiết lộ PII”.

### Bước 7 – Xử lý dữ liệu đã lộ

Phát hiện actual JSON đã chứa identityDocumentRef và riskScore: siết endpoint/response contract, đánh giá thời gian phơi lộ và **copies tại CDN, mobile, gateway logs, vendor, CSV, Kafka replay, webhooks và QA artifacts**. Với correction/deletion, xử lý source đúng record class/purpose và **copy lifecycle**; không nói đã xóa mọi bản chỉ vì một field không còn trong API v3. Nếu đã phát secret thực sự, phối hợp credential owner đánh giá revoke/rotate khi cần.

### Bước 8 – Kiểm chứng kết quả

Tạo **synthetic test fixtures** chứa contactPhone, documentRef, paymentToken, internalRiskScore và supportNote; xác minh response fieldsets theo consumer và versions. Kiểm thử root/nested/batch auth, gRPC masks, GraphQL aliases, webhook payloads/replay, cache chéo tenant, exporter, AI tool và log sinks. Kiểm tra **serialized bytes thực** và DB source projection, không chỉ nhìn object DTO trên code review.

### Bước 9 – Bằng chứng có thể review

Lưu **contract manifest, field necessity decisions, classification refs, authorized query projections, OpenAPI/GraphQL/proto/event schemas, serialized keyset tests, runtime auth checks, copy lineage/retention và remediation status**. Không đánh dấu hoàn tất khi một vendor vẫn đang xử lý bản export cũ; ghi rõ scope chưa xác minh.

## 47. Anti-pattern và những hiểu lầm thường gặp

| Anti-pattern | Vì sao sai hoặc nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| “Frontend đã ẩn field” | Browser đã nhận và có thể cache/log field | Omit tại server. |
| Trả JPA entity thẳng từ controller | Field mới và nested graph tự xuất | Dedicated DTO + explicit projection. |
| Một generic DTO cho mọi audience | Union fields lớn hơn necessity của từng consumer | Purpose/recipient-specific contracts. |
| Dùng JSON serializer default mở | Unknown getters/fields có thể tự xuất | Exact field allowlist tests. |
| Chỉ dùng @JsonIgnore trên vài field | Không bao phủ DTO khác, serializers, exports | Contract allowlist và enforcement nhiều boundary. |
| Client fields=* là quyền đầy đủ | Field selection không phải authorization | Requested ∩ contract ∩ policy. |
| Query nhỏ nhưng không lọc tenant | Lộ record khác tenant | Object/tenant authorization trước field mapping. |
| Chỉ RBAC nhưng không field policy | Role được xem order không cần riskScore | Purpose/action/field-level decision. |
| Dựa tenant header do client tự gửi | Người dùng có thể giả mạo | Trusted authenticated tenant context. |
| GraphQL selection set tự bảo vệ PII | Client có thể yêu cầu fields nhạy cảm | Field resolver authorization. |
| Query GraphQL root đã authorize là đủ | Nested resolvers có scope khác | Object + nested field checks. |
| gRPC wire format nhỏ nên đã tối thiểu | Message vẫn có thể chứa full entity | Narrow response proto + field mask validation. |
| FieldMask trực tiếp biến thành SQL | Client chọn field không được phép | Approved stable field IDs và query mapping. |
| Kafka topic nội bộ nên phát full record | Subscribers có mục đích/quyền khác nhau | Minimal event contract per consumer boundary. |
| Replay event version cũ là an toàn | Raw field đã bỏ còn trong history | Version-aware replay gate và retention. |
| Webhook chỉ cần ký là được gửi mọi field | Chữ ký không thay recipient/purpose necessity | Approved payload, scoped recipient và TTL. |
| SSE gửi toàn entity mỗi lần state đổi | Tăng lặp dữ liệu và rủi ro | Delta/minimal event, revalidate subscription. |
| Error 500 in nguyên request/response | Payload/secret đến client/logs | Safe errorCode và metadata. |
| Dùng null thay field không được phép | Có thể lộ existence/state; mơ hồ semantic | Omit hoặc response contract an toàn theo threat model. |
| Bỏ phone nhưng để download URL không kiểm soát | Link có thể là capability để đọc dữ liệu | Field/access/expiry review cho locator. |
| Rút ngắn bytes là đủ | Field nhỏ có thể rất nhạy cảm | Semantic risk + category review. |
| Bounded page size là đủ chống export | Caller có thể paginate toàn dataset | Action/volume policies, quotas và approvals. |
| Filter theo field RESTRICTED là vô hại | Có thể suy ra tồn tại/sensitive categories | Query inference và allowed filter policy. |
| Cache chỉ theo URL | User/tenant/permission representations lẫn nhau | User/contract-scope caching hoặc no-store. |
| Chỉ bật HTTPS là data minimization | Recipient vẫn có plaintext | Field projection/recipient controls. |
| BFF giấu raw data sau internal API | Internal service/log vẫn nhận full entity | Narrow internal API/query contract. |
| CSV export dùng luôn SELECT * | Lộ field mới, bulk download | Dedicated export schema và action rights. |
| AI nhận profile rồi được dặn không nhắc PII | Data đã rời source và tới model | Tool response minimization trước prompt. |
| JSON body sạch nhưng header chứa PII | Dữ liệu còn trong URI, filename, metadata | Kiểm toàn response representation. |
| Chỉ test status 200 | Error, batch, cache, stream còn leak | E2E negative matrix. |
| API docs có schema nên runtime luôn đúng | Serializer/mapper drift | Serialized payload/schema gate. |
| Field mới tương thích API thì tự phát | Privacy disclosure mới dù backward compatible | Necessity/field review trước release. |
| Xóa field ở response tức xóa mọi copy | CDN, app, vendor, logs, DLQ vẫn còn | Copy lineage và disposition evidence. |
| Có quyền READ nên tự cấp EXPORT | Export có volume/recipient khác | Separate action + approval. |
| Incident fixed bằng cách chỉ sửa DTO | Bản đã phát có thể còn | Containment/copy discovery/IR workflow. |

## 48. Checklist tự đánh giá và kết quả học tập

- Tôi giải thích được **Minimize response fields** khác với che field ở frontend?
- Tôi xem response như **một lần chia sẻ dữ liệu** tới principal và các bản sao/cache?
- Tôi xác định được **consumer, action, purpose, resource, tenant và contract version** trước khi chọn field?
- Tôi có ma trận **field necessity theo use case/recipient** chứ không trả union fields?
- Tôi biết **category, sensitivity, linkability và field-specific restrictions** của từng trường?
- Tôi phân biệt **object-level authorization** với **field-level authorization**?
- Tôi không suy quyền xem mọi field từ một role được đọc record?
- Tôi không tin tenantRef, purpose hoặc classification do client tự khai?
- Tôi ưu tiên **omit/project** hơn fetch raw rồi ẩn ở browser/DTO nếu có thể?
- Tôi hiểu **masking, tokenization, aggregation và encryption** có giới hạn riêng?
- Tôi phân biệt **null, missing, redacted và unauthorized** theo contract và threat model?
- Tôi không dùng SELECT * trong API/ETL/export khi có thể gây schema drift?
- Tôi dùng **dedicated response DTO/record và explicit mapping**, không trả JPA entity thẳng?
- Tôi kiểm tra **nested objects, arrays, serializer getters, custom JSON encoders**?
- Tôi đã xét response data trong **headers, URLs, filename, attachments và errors**, không chỉ JSON body?
- Một field mới trong persistence model có bị **chặn mặc định khỏi output** cho đến review?
- Tôi có **OpenAPI/JSON Schema/protobuf/event schemas** tương ứng với actual output?
- GraphQL selection sets có được **authorize tới từng resolver/field**?
- GraphQL aliases, fragments, depth và nested traversal có negative tests?
- gRPC/Protobuf response có **message tối thiểu**, requested FieldMask không mở quyền?
- Event/Webhook có **schema chỉ chứa fields consumer cần**, không full entity?
- Topic subscribers và webhook recipients có **purpose/field/region scope**?
- Retry/DLQ/replay history có **label, retention, owner và version filtering**?
- Streaming SSE/WebSocket có **per-event field contract, current permission và replay limits**?
- Batch response có **resource/field checks riêng cho từng item**?
- Pagination có **row limit, cursor protection, export threshold và request budget**?
- Filter/sort/totalCount/highlights có được xem xét **inference**?
- Query result/aggregate có được đánh giá **linkability và small-group disclosure**?
- Cache/CDN keys có đúng **principal/tenant/contract/permission scope** hoặc đã no-store?
- Mobile/browser offline storage có **chỉ những fields cần và lifecycle**?
- Logs/metrics/APM/error trackers không tự ghi **raw response body hoặc secrets**?
- AI tool chỉ nhận **những fields cần cho tác vụ của end user**, không full profile?
- RAG retrieval/tool response giữ **ACL/field policy** trước khi đưa dữ liệu vào model?
- Bulk export là **action riêng với schema, volume, recipient, TTL và audit**?
- Schema/contract version thay đổi có kích hoạt **review field mới và CI tests**?
- Tôi kiểm tra **serialized payload thực**, không chỉ Java DTO source?
- Có tests với **unauthorized field request, cross-tenant, error, batch, cache, GraphQL, gRPC và message replay**?
- Tests dùng **synthetic PII/secret canaries**, không đưa dữ liệu production thật vào bộ kiểm thử?
- Metrics đo **fieldset violations, overfetching, sensitive disclosures, unauthorized exports, cache drift và copies**?
- Khi lỡ trả dữ liệu thừa, tôi biết **contain, discover copies, assess exposure, remediate và verify**?
- Tôi hiểu sửa API **không tự xóa CDN/vendor/DLQ/mobile copies** đã được phát trước đó?
- Tôi giữ **contract manifest, field necessity decisions, authorization rules và audit metadata** làm bằng chứng?
- Tôi có thể trình bày tại sao một field **được phép tồn tại ở database nhưng không được phép xuất qua response hiện tại**?
- Tôi có thể chứng minh từng API/message chỉ phát **đúng trường, đúng bản ghi, đúng người nhận, đúng mục đích, đúng thời điểm và đúng vòng đời**?

### Bộ hồ sơ triển khai tối thiểu

1. **Field classification và necessity matrix** theo consumer/action/purpose.
2. **Versioned response contracts và source query projections** cho REST, GraphQL, gRPC, event/webhook, export và AI tools.
3. **Runtime authorization và serializer tests** với forbidden-field/cross-tenant cases, cache/log checks.
4. **Lifecycle/copy inventory và incident runbook** cho cache, mobile, exports, DLQ, vendor và retention.

Nếu thiếu (1), khó biết field nào không cần. Nếu thiếu (2), DTO hoặc serializer dễ tự phát field mới. Nếu thiếu (3), policy đẹp trên tài liệu chưa chứng minh quyền hiệu lực. Nếu thiếu (4), dữ liệu có thể tồn tại và tiếp tục bị dùng sai sau khi endpoint đã được sửa.

**Kết quả học tập mong đợi:** người học có thể thiết kế **Minimize response fields** cho API và hệ thống message dựa trên phân loại dữ liệu, purpose và quyền thực theo record/field/tenant; xác định field necessity theo recipient, xây explicit DTO và narrow SQL/JPA projections, hạn response ở REST/GraphQL/gRPC, event, webhook, streaming và AI tool; kiểm soát error, filter, pagination, export, cache, log và schema evolution; đồng thời sử dụng **policy YAML, manifest JSON, SQL catalog, Java tests, OpenAPI, pseudocode, test matrix, metrics và case study** để chứng minh dữ liệu chỉ được trả **đúng trường, đúng bản ghi, đúng người nhận, đúng mục đích và đúng vòng đời có thể kiểm chứng**.
