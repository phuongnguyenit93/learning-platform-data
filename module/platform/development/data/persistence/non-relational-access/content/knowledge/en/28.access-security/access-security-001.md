# Cấp quyền theo vai trò ứng dụng và phạm vi dữ liệu cần dùng

## 1. Vấn đề cần giải quyết

Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra hoặc Neo4j, **đăng nhập thành công không đồng nghĩa với được phép đọc mọi bản ghi mà ứng dụng kết nối tới**. Một kết nối cơ sở dữ liệu của backend thường có thể truy cập dữ liệu thuộc nhiều tài khoản, nhóm hoặc tổ chức. Vì vậy, nếu API chỉ kiểm tra người dùng đã đăng nhập rồi gọi `findById(id)`, người dùng có thể thay ID để truy cập dữ liệu không thuộc quyền của mình. Đây là dạng lỗi **Broken Object Level Authorization (BOLA/IDOR)**.

Ví dụ, hệ thống quản lý đơn hàng phục vụ nhiều doanh nghiệp (tenant):

- Nhân viên bán hàng được xem đơn hàng do mình phụ trách trong tenant đang làm việc.
- Trưởng nhóm được xem đơn hàng thuộc nhóm mình quản lý, nhưng không mặc nhiên thấy mọi tenant.
- Nhân viên kiểm toán chỉ được đọc những trường dữ liệu cần thiết trong khoảng thời gian hoặc phạm vi được giao.
- Dịch vụ nền có thể cập nhật trạng thái giao hàng mà không cần quyền đọc thông tin cá nhân của khách.

Mục tiêu của bài là thiết kế **quyền thao tác theo vai trò ứng dụng** cùng **phạm vi dữ liệu được phép sử dụng**, rồi thực thi chúng ở tầng Java và truy vấn NoSQL. Các quyết định phải dựa trên danh tính và thuộc tính đã xác thực, tuân thủ nguyên tắc **quyền tối thiểu (least privilege)** và **mặc định từ chối (deny by default)**.

## 2. Phân biệt xác thực, quyền thao tác và phạm vi dữ liệu

| Câu hỏi | Khái niệm | Ví dụ |
| --- | --- | --- |
| Ai đang gọi? | Authentication (xác thực) | Người gọi là `user-42`, token hợp lệ và chưa hết hạn. |
| Có được thực hiện hành động này? | Authorization theo quyền/role | Người gọi có quyền `orders.read` hoặc `orders.updateStatus`. |
| Được tác động lên dữ liệu nào? | Data scope / resource authorization | Chỉ đơn hàng có `tenantId = tenant-A` và `ownerId = user-42`. |
| Được thấy hoặc sửa trường nào? | Field-level authorization và tối thiểu hóa dữ liệu | Xem `status`, `amount` nhưng không đọc `internalRiskNote`. |

Điều kiện cho phép một thao tác có thể biểu diễn như sau:

```text
ALLOW(subject, action, resource, context)
  = identity_valid(subject)
  AND has_permission(subject, action)
  AND in_authorized_scope(subject, resource, context)
  AND satisfies_constraints(subject, action, resource, context)

Mọi trường hợp còn lại: DENY.
```

Trong đó:

- **Subject:** người dùng hoặc service account; định danh lấy từ phiên/token đã được xác thực.
- **Action:** `orders.read`, `orders.updateStatus`, `customer.export`... Quyền diễn tả hành động cụ thể, không dùng một quyền `admin` mơ hồ cho mọi thao tác.
- **Resource:** đơn hàng, khách hàng, nút/quan hệ đồ thị, khóa cache hoặc tập bản ghi cần truy cập.
- **Context:** tenant đang hoạt động, nhóm phụ trách, mục đích sử dụng, thời điểm, điều kiện phê duyệt.

Role quyết định **người dùng có thể làm loại việc gì**; phạm vi dữ liệu quyết định **được làm việc đó trên đối tượng nào**. Cần kiểm tra cả hai. Ví dụ, có `orders.read` nhưng yêu cầu một đơn hàng ngoài tenant vẫn phải bị từ chối.

## 3. Thiết kế quyền: RBAC kết hợp điều kiện trên dữ liệu

**Role-Based Access Control (RBAC)** gắn người dùng với vai trò và vai trò với tập quyền. Mô hình này thuận tiện để quản trị các quyền nghiệp vụ ổn định. Tuy nhiên, role đơn thuần không đủ để phân biệt đơn hàng của người A và người B. Những ràng buộc theo tenant, chủ sở hữu, nhóm, trạng thái hoặc khoảng thời gian thường cần **Attribute-Based Access Control (ABAC)** hoặc kiểm tra quan hệ giữa subject và resource.

Một ma trận chính sách mẫu:

| Vai trò nghiệp vụ | Quyền thao tác | Phạm vi đối tượng | Phạm vi trường |
| --- | --- | --- | --- |
| `SALES` | `orders.read`, `orders.create` | Đơn hàng của chính mình trong tenant đã xác thực | Thông tin phục vụ bán hàng |
| `TEAM_LEAD` | `orders.read`, `orders.assign` | Đơn hàng thuộc nhóm mình được giao quản lý trong tenant | Trường cần cho quản lý nhóm |
| `AUDITOR` | `orders.readAudit` | Hồ sơ trong phạm vi đợt kiểm toán được phê duyệt | Dữ liệu đã che thông tin không cần thiết |
| `DELIVERY_WORKER` | `orders.updateDeliveryStatus` | Đơn hàng được phân công giao | Mã đơn, địa chỉ giao tối thiểu, trạng thái |

Các role trên chỉ là ví dụ thiết kế. Ứng dụng phải định nghĩa chính sách thực tế cùng người sở hữu dữ liệu và kiểm tra lại mỗi khi nghiệp vụ thay đổi.

Áp dụng tuần tự các bước sau:

1. Liệt kê tài nguyên và thao tác nghiệp vụ. Tách quyền đọc, tạo, cập nhật một trường, xóa, xuất dữ liệu và tác vụ quản trị.
2. Xác định ai cần thao tác, trên tenant/nhóm/chủ sở hữu nào, với trường dữ liệu nào và trong điều kiện nào.
3. Gán quyền thao tác cho role; lưu quan hệ thành viên tenant, nhóm và phân công ở nguồn dữ liệu có thẩm quyền.
4. Viết chính sách kiểm tra được bằng máy: `permission + tenant + ownership/membership + constraints`.
5. Thực thi chính sách trước khi dữ liệu được trả về hoặc thay đổi; kiểm tra độc lập ở lớp dịch vụ và truy vấn dữ liệu phù hợp.
6. Kiểm thử trường hợp được phép, ngoài phạm vi, quyền bị thu hồi và dữ liệu không tồn tại.

**Không lấy role, `tenantId`, `ownerId`, `teamId` hay danh sách quyền từ JSON request hoặc query parameter rồi mặc nhiên tin chúng.** Với tenant có thể chuyển đổi, server phải kiểm tra người dùng là thành viên tenant được chọn; token/phiên phải đến từ thành phần xác thực đáng tin cậy. Dữ liệu quan hệ phân quyền như `teamMembership` cũng cần được xác minh từ nguồn có thẩm quyền, không chỉ từ thông tin do client tự khai.

## 4. Đặt điểm kiểm tra quyền tại đâu?

```mermaid
flowchart TD
    A[HTTP request / consumer event] --> B[Xác thực token hoặc danh tính dịch vụ]
    B --> C{Có quyền thao tác?}
    C -- Không --> D[403 Forbidden]
    C -- Có --> E[Lấy tenant và thuộc tính phạm vi tin cậy]
    E --> F[Đánh giá quan hệ sở hữu / thành viên / điều kiện]
    F --> G[Truy vấn NoSQL đã ràng buộc phạm vi]
    G --> H{Có tài nguyên phù hợp?}
    H -- Không --> I[404 hoặc phản hồi từ chối theo chính sách]
    H -- Có --> J[Chỉ trả về các trường được phép]
```

Hãy coi kiểm tra quyền là một phần của **luồng thực hiện thao tác**, không phải bước chỉ có ở giao diện:

- **API/controller:** xác thực, kiểm tra quyền sơ bộ, giới hạn và kiểm tra đầu vào; không coi việc ẩn nút trên frontend là kiểm soát bảo mật.
- **Service/use case:** quyết định nghiệp vụ dựa trên principal, vai trò, tenant và quan hệ với tài nguyên. Đây là điểm kiểm tra cần có cả khi thao tác được gọi từ API, job hoặc message handler.
- **Repository/truy vấn:** đưa điều kiện tenant, chủ sở hữu, nhóm hoặc tập ID được phép vào điều kiện đọc/ghi ngay tại kho dữ liệu. Tránh tải dữ liệu toàn hệ thống rồi lọc sau bằng Java.
- **Database/service account:** giới hạn quyền lệnh, bộ sưu tập, keyspace, label hoặc tập khóa theo khả năng sản phẩm; mỗi dịch vụ dùng credential riêng với mức quyền phù hợp. Quyền DB là hàng rào bổ sung, không thay chính sách nghiệp vụ.
- **Đầu ra:** trả về DTO/projection đã chọn trường; không serialize trực tiếp toàn bộ document chứa trường nhạy cảm.

Đối với yêu cầu đối tượng ngoài phạm vi, nhiều API sử dụng `404 Not Found` giống trường hợp ID không tồn tại để tránh tiết lộ sự tồn tại của dữ liệu. Nếu người dùng thiếu quyền thực hiện hành động ngay từ đầu, `403 Forbidden` thường phù hợp. Cần chọn một chính sách lỗi nhất quán; không suy diễn rằng `404` tự nó đã bảo vệ được dữ liệu.

## 5. Ví dụ Java: Spring Security và Spring Data MongoDB

Giả sử ứng dụng dùng Spring Boot 3, Spring Security 6 và Spring Data MongoDB. JWT do bên phát hành đáng tin cậy ký, đã kiểm tra chữ ký, issuer, audience, thời hạn và trạng thái áp dụng của quyền. Token có `sub = user-42`, claim `tenant_id = tenant-A` và OAuth2 scope `orders.read`.

Với cấu hình chuyển đổi scope mặc định của Spring Security Resource Server, `orders.read` thường được biểu diễn thành authority `SCOPE_orders.read`. Cần cấu hình `@EnableMethodSecurity`; nếu ứng dụng dùng cơ chế mapping role/authority khác, biểu thức kiểm tra quyền phải khớp chính xác với mapping đã cấu hình.

```java
// Ví dụ rút gọn phần import và cấu hình xác thực JWT.
@Document("orders")
record OrderDocument(
    @Id String id,
    String tenantId,
    String ownerId,
    String status,
    BigDecimal amount,
    String internalRiskNote
) {}

interface OrderRepository extends MongoRepository<OrderDocument, String> {
    Optional<OrderDocument> findByIdAndTenantIdAndOwnerId(
        String id, String tenantId, String ownerId
    );
}

record OrderView(String id, String status, BigDecimal amount) {}

@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView getMyOrder(String orderId, Jwt jwt) {
        String userId = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");

        if (userId == null || userId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing trusted identity context");
        }

        OrderDocument order = orders
            .findByIdAndTenantIdAndOwnerId(orderId, tenantId, userId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return new OrderView(order.id(), order.status(), order.amount());
    }
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    OrderView get(@PathVariable String orderId,
                  @AuthenticationPrincipal Jwt jwt) {
        return service.getMyOrder(orderId, jwt);
    }
}
```

Điểm cần chú ý trong ví dụ:

1. `@PreAuthorize` kiểm tra **quyền thao tác**, còn `findByIdAndTenantIdAndOwnerId` thực thi **phạm vi tài nguyên**. Chỉ dùng một trong hai sẽ để lại lỗ hổng.
2. `tenantId` và `userId` đến từ JWT đã xác thực, không được đọc tùy ý từ HTTP request. Bên phát hành token chỉ đưa tenant vào token sau khi xác minh quan hệ thành viên.
3. Repository dùng phép **AND** giữa ID, tenant và owner. Kết quả không khớp được xử lý giống như tài nguyên không tồn tại.
4. `OrderView` chỉ gồm những trường được phép trả về; `internalRiskNote` bị loại khỏi phản hồi. Với truy vấn lớn, dùng projection ở database để tránh đọc cả trường không cần thiết.
5. Đây là chính sách **nhân viên xem đơn hàng của mình**. Trưởng nhóm cần use case và truy vấn khác có kiểm tra thành viên nhóm; không nên thay bằng `findById` khi thấy role cao hơn.

> Lưu ý triển khai: cần bật method security và cấu hình Resource Server/JWT validation đúng chuẩn cho ứng dụng. Nếu principal lấy từ session hoặc auth provider khác, điều chỉnh cách lấy thuộc tính tương ứng. Quyền ở service cần được gọi qua Spring bean proxy để annotation có hiệu lực.

### Cập nhật: ràng buộc phạm vi ngay trong thao tác ghi

Đọc một đơn hàng rồi kiểm tra quyền, sau đó cập nhật chỉ bằng `_id`, có thể khiến điều kiện dữ liệu thay đổi giữa hai thao tác. Hãy gắn scope vào chính điều kiện cập nhật:

```java
Query query = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(trustedTenantId)
        .and("ownerId").is(authenticatedUserId)
);

Update update = new Update().set("status", "CONFIRMED");
UpdateResult result = mongoTemplate.updateFirst(
    query, update, OrderDocument.class
);

if (result.getMatchedCount() == 0) {
    throw new ResponseStatusException(HttpStatus.NOT_FOUND);
}
```

Đoạn mã này chỉ minh họa **phần điều kiện dữ liệu**. Trước khi gọi, service vẫn phải kiểm tra quyền `orders.updateStatus`, trạng thái chuyển tiếp hợp lệ và các yêu cầu nghiệp vụ. Trường cần cập nhật được chọn cố định từ logic server, không chấp nhận toàn bộ document/field từ client để tránh **mass assignment**. Với ghi đồng thời, cân nhắc thêm điều kiện phiên bản (`@Version`/optimistic locking) và xử lý xung đột đúng cách.

Trong MongoDB, hãy cân nhắc chỉ mục hỗ trợ các trường lọc thường xuyên, chẳng hạn `tenantId`, `ownerId`, `id` hoặc trường lọc nghiệp vụ thích hợp. Đo đạc theo truy vấn thực tế: chỉ mục là tối ưu hiệu năng, không phải cơ chế thay thế kiểm tra quyền.

## 6. Áp dụng phạm vi dữ liệu cho các mô hình NoSQL

| Kho dữ liệu | Cách gắn điều kiện phạm vi vào truy cập | Điểm dễ sai |
| --- | --- | --- |
| **MongoDB (document)** | Điều kiện truy vấn/ghi chứa `_id`, `tenantId`, `ownerId` hoặc thuộc tính phân công; dùng projection. | Gọi `findById()` rồi quên kiểm tra owner; lọc sau khi đã đọc toàn bộ; update/delete không gắn scope. |
| **Redis (key-value)** | Xây khóa qua hàm chuẩn hóa từ tenant đã xác thực, ví dụ `tenant:tenant-A:order:123`; kiểm tra quyền trước GET/SET/DEL; cấu hình Redis ACL phù hợp với credential dịch vụ. | Cho client gửi khóa Redis trực tiếp; suy ra quyền chỉ từ tiền tố khóa; dùng tài khoản Redis toàn quyền. |
| **Cassandra (wide-column)** | Thiết kế khóa phân vùng chứa tenant và định danh phạm vi; bind mọi thành phần khóa trong CQL; giới hạn credential ở keyspace/table cần dùng. | Truy vấn hay ghi theo ID toàn cục mà thiếu tenant; coi quyền bảng trong Cassandra là quyền theo từng hàng. |
| **Neo4j (graph)** | Ràng buộc tenant và quan hệ được phép trong `MATCH`; dùng tham số; cân nhắc quyền database ở mức phù hợp. | Duyệt graph tự do từ node biết ID; trả về cả đường đi hoặc các thuộc tính vượt phạm vi. |

### Redis: khóa có namespace không tự tạo ra quyền truy cập

```java
String tenantId = trustedTenantContext();
requirePermission("orders.read");
requireOrderAccess(tenantId, authenticatedUserId(), orderId);

String key = "tenant:" + validatedKeyPart(tenantId)
           + ":order:" + validatedKeyPart(orderId);
String cachedValue = redisTemplate.opsForValue().get(key);
```

`validatedKeyPart(...)` là hàm giả định để chặn ký tự/dạng giá trị không hợp lệ khi xây khóa. `requireOrderAccess(...)` là bước kiểm tra quyền nghiệp vụ có thẩm quyền; không coi tên khóa là bằng chứng về quyền của người gọi. Nếu cache chứa dữ liệu theo user hoặc role, khóa cache cũng cần gắn ngữ cảnh tương ứng hoặc tái kiểm tra quyền mỗi lần đọc. Đặt TTL và chiến lược vô hiệu hóa khi quyền thành viên thay đổi. Redis ACL giúp giảm thiệt hại nếu credential bị lộ nhưng một credential dùng cho nhiều tenant không tự phân quyền chi tiết theo từng request.

### Cassandra: partition key hỗ trợ phạm vi nhưng không thay thế chính sách

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);

SELECT order_id, status
FROM orders_by_customer
WHERE tenant_id = ? AND customer_id = ?;
```

Giá trị `tenant_id` phải lấy từ ngữ cảnh đáng tin cậy; `customer_id` phải là khách hàng mà subject có quyền truy cập, được quyết định bởi chính sách/quan hệ nghiệp vụ. Truy vấn chuẩn bị sẵn (`PreparedStatement`) và binding tham số giúp tránh nối CQL tùy ý; điều đó **không thay cho việc kiểm tra authorization**. Thiết kế partition key phải đáp ứng cả truy vấn và quy mô dữ liệu thực tế; không giả định Cassandra tự cung cấp row-level authorization chỉ vì bảng chứa `tenant_id`.

### Neo4j: kiểm tra quan hệ được phép ngay trong truy vấn

```cypher
MATCH (actor:User {id: $actorId, tenantId: $tenantId})
      -[:CAN_VIEW]->
      (order:Order {id: $orderId, tenantId: $tenantId})
RETURN order.id AS id, order.status AS status
```

Tham số `$actorId`, `$tenantId` phải gắn với principal và tenant đã xác thực. Quan hệ `CAN_VIEW` phải được tạo/thu hồi bởi luồng nghiệp vụ có kiểm soát; nếu người dùng có thể tự tạo quan hệ này, chính sách sẽ bị vô hiệu. Nếu quyền được xác định gián tiếp qua nhóm hoặc dự án, truy vấn phải kiểm tra đúng đường quan hệ có hiệu lực và giới hạn phạm vi traversal. Tránh trả nguyên node hay toàn bộ path khi chỉ cần vài thuộc tính.

## 7. Quyền ứng dụng và quyền database khác nhau thế nào?

Một tài khoản MongoDB có thể được cấp quyền đọc collection `orders`; một tài khoản Cassandra có thể được cấp quyền `SELECT` trên bảng; Redis ACL có thể cho phép nhóm lệnh với mẫu khóa; Neo4j có cơ chế quyền theo tài nguyên mà phiên bản triển khai hỗ trợ. Tuy nhiên, ứng dụng thường sử dụng **một credential kết nối chung** cho nhiều người dùng cuối. Database vì thế không tự biết người đang gọi API là ai hay đang thuộc nhóm dự án nào.

Nên thiết lập hai lớp quyền:

**Lớp ứng dụng:** principal → permission → đối tượng và trường dữ liệu được phép. Đây là nơi hiểu role, tenant, chủ sở hữu, phân công và quy trình phê duyệt.

**Lớp hạ tầng:** service identity → thao tác và vùng dữ liệu tối thiểu cần dùng. Chẳng hạn dịch vụ tra cứu có credential chỉ đọc; tác vụ cập nhật trạng thái không cần quyền xóa dữ liệu; tác vụ quản trị/di chuyển schema dùng credential riêng và chỉ bật khi cần.

Không sử dụng tài khoản superuser/database admin cho các request thông thường. Lưu secret trong cơ chế quản lý bí mật, xoay vòng khi cần, dùng TLS và phân tách môi trường. Nếu bắt buộc dùng credential chung, mọi đường đọc/ghi trong ứng dụng vẫn phải tự áp dụng chính sách theo từng người gọi.

## 8. Các lỗi thực tế cần phòng tránh

1. **Chỉ kiểm tra role:** `@PreAuthorize("hasRole('SALES')")` rồi `findById(id)` vẫn cho xem đơn hàng người khác nếu role giống nhau.
2. **Tin tham số tenant/owner từ client:** `GET /orders/123?tenantId=other-tenant` không được phép chuyển scope chỉ vì caller gửi ID mới.
3. **Kiểm tra chỉ trên giao diện hoặc controller:** đường gọi khác từ job/message handler có thể bỏ qua kiểm tra. Đặt chính sách trong use case/service dùng chung.
4. **Thao tác ghi không điều kiện:** đã kiểm tra quyền ở bước đọc nhưng `updateOne({_id: id}, ...)` hoặc `deleteById(id)` có thể cập nhật/xóa ngoài phạm vi khi code thay đổi.
5. **Phân quyền ở mức bản ghi nhưng quên trường:** DTO trả cả ghi chú nội bộ, PII hoặc dữ liệu định danh dù caller chỉ cần trạng thái.
6. **Cache chứa kết quả của người khác:** khóa cache không gắn scope hoặc cache dùng chung kết quả đã lọc theo role khiến user khác đọc nhầm.
7. **Quyền đã thu hồi vẫn còn hiệu lực:** JWT dài hạn, claim nhóm cũ, cache quyền hoặc session không bị vô hiệu hóa đúng chính sách.
8. **Quá tin quyền quản trị:** role quản lý một nhóm không mặc nhiên được truy cập mọi tenant, mọi dữ liệu nhạy cảm hay mọi trường hợp xuất hàng loạt.

Với chức năng liệt kê, phân trang, tìm kiếm và xuất dữ liệu, **điều kiện scope phải áp dụng trước khi tính tổng, sắp xếp, phân trang hoặc xuất**. Nếu dữ liệu toàn cục bị đếm trước rồi mới lọc, ngay cả thông tin số lượng cũng có thể làm lộ dữ liệu ngoài phạm vi.

## 9. Kiểm thử phân quyền và quan sát vận hành

Dùng ít nhất hai người dùng và hai tenant, tạo dữ liệu có cùng dạng ID/định danh tương tự nhau, rồi kiểm tra cả API lẫn ảnh hưởng trong database.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `user-42` có `orders.read`, xem đơn của mình trong `tenant-A` | Cho phép, chỉ trả trường cần thiết. |
| `user-42` có `orders.read`, xem đơn của `user-99` cùng tenant | Từ chối theo chính sách; không lộ nội dung. |
| `user-42` có `orders.read`, thử ID của `tenant-B` | Từ chối, kể cả khi ID đoán đúng. |
| Người dùng thuộc tenant đúng nhưng thiếu `orders.read` | `403`, không thực hiện truy vấn nghiệp vụ không cần thiết. |
| Người dùng tự sửa `tenantId` hoặc `ownerId` trong request | Phạm vi vẫn lấy từ ngữ cảnh đáng tin cậy; không mở rộng quyền. |
| Người dùng chỉ được đọc, gửi lệnh cập nhật/xóa | Từ chối; kiểm tra DB xác nhận dữ liệu chưa đổi. |
| Truy vấn danh sách, count, cache và export | Chỉ bao gồm bản ghi thuộc scope và trường được phép. |
| Thu hồi role/thành viên nhóm/tenant | Quyền hết hiệu lực theo thời hạn và cơ chế thu hồi đã thiết kế. |
| Hai request ghi đồng thời hoặc quyền thay đổi trước khi ghi | Điều kiện ghi và cơ chế xử lý xung đột ngăn cập nhật ngoài phạm vi. |

Ghi nhật ký quyết định truy cập với thời gian, định danh principal/service, hành động, tenant, ID tài nguyên (có thể băm/rút gọn), kết quả và correlation ID. Hạn chế log token, secret, tài liệu nguyên bản hoặc dữ liệu cá nhân không cần thiết. Theo dõi số lần từ chối đột biến, hành vi dò ID, truy cập xuyên tenant và các lần dùng quyền nhạy cảm. Log giúp điều tra; việc cho phép/từ chối phải dựa vào chính sách đang có hiệu lực, không dựa vào log.

## 10. Bài tập áp dụng

Hãy thiết kế API `GET /customers/{id}/orders` và `PATCH /orders/{id}/status` cho hệ thống Java có MongoDB là nguồn dữ liệu chính, Redis là cache:

1. Định nghĩa role, permission và phạm vi cho nhân viên bán hàng, trưởng nhóm và nhân viên giao hàng. Chỉ ra dữ liệu nguồn xác định người dùng thuộc tenant/nhóm nào.
2. Viết truy vấn repository để liệt kê và cập nhật đúng đơn hàng được phép. Cập nhật phải gắn phạm vi vào điều kiện ghi, không dựa vào kết quả đọc trước đó.
3. Xác định DTO cho từng thao tác và cách dựng khóa Redis để không dùng nhầm kết quả giữa người dùng/tenant.
4. Viết tối thiểu sáu kiểm thử, trong đó bắt buộc có truy cập chéo tenant, ID của người khác, thiếu quyền thao tác, cache sau khi thu hồi quyền và cập nhật đồng thời.

**Tiêu chí hoàn thành:** Mọi đường đọc/ghi đều xác định người gọi bằng thông tin đáng tin cậy, kiểm tra được quyền thao tác lẫn phạm vi bản ghi, chỉ sử dụng trường dữ liệu cần thiết, và có kiểm thử chứng minh yêu cầu ngoài phạm vi không làm lộ hoặc thay đổi dữ liệu.
