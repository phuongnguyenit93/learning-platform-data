# ORM không thay authorization: truy vấn an toàn chưa chắc truy cập đúng quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phòng chống SQL/HQL injection** với **authentication** (xác thực danh tính) và **authorization** (kiểm tra quyền truy cập).
2. Giải thích vì sao ORM như Hibernate/JPA có thể tạo truy vấn tham số hóa nhưng vẫn trả về hoặc cập nhật dữ liệu không thuộc quyền người gọi.
3. Nhận diện **IDOR/BOLA**, lỗi truy cập chéo tenant, mass assignment, lỗi phân quyền ở quan hệ entity, repository và bulk update.
4. Thiết kế các phương thức truy vấn có **phạm vi dữ liệu theo principal** và kiểm tra quyền tại service, kể cả khi dùng JPQL/HQL, Criteria API hoặc Spring Data JPA.
5. Phân biệt các lớp bảo vệ: kiểm tra kiểu đầu vào, bind parameter, kiểm tra quyền đối tượng, giới hạn trường được phép sửa, quyền database và kiểm thử.
6. Xây dựng bộ kiểm thử chứng minh người dùng A không thể đọc hoặc sửa tài nguyên của B, ngay cả khi ID và tham số HQL đều hợp lệ.

## 1. ORM giải quyết việc ánh xạ dữ liệu; authorization giải quyết ai được phép làm gì

**ORM (Object-Relational Mapping)** giúp ánh xạ entity trong chương trình sang bảng và hàng trong cơ sở dữ liệu. Chẳng hạn, Hibernate/JPA có thể chuyển thao tác:

```java
Order order = entityManager.find(Order.class, orderId);
```

thành một truy vấn để tìm hàng có khóa chính tương ứng. Lập trình viên không cần tự viết tất cả SQL, nhưng ORM **không tự biết** rằng người đang đăng nhập có quyền đọc đơn hàng đó hay không.

Ba vấn đề cần tách rõ:

| Vấn đề | Câu hỏi bảo mật | Cơ chế thường dùng |
| --- | --- | --- |
| **SQL/HQL injection** | Input có thay đổi được ngữ pháp truy vấn không? | Bind parameter, Criteria API, query builder đúng cách; tránh nối HQL/SQL raw |
| **Authentication** | Ai là người hoặc dịch vụ đang gọi? | Session/token đã xác minh, hệ thống danh tính |
| **Authorization** | Danh tính này có được đọc, sửa, xóa hay thực thi trên tài nguyên cụ thể không? | RBAC/ABAC, kiểm tra ownership, tenant membership, policy tại service/query |

Ví dụ, `findById(845)` dùng API ORM có cấu trúc và không tự có lỗ hổng injection từ một số nguyên đã parse. Tuy nhiên, nếu đơn hàng 845 thuộc người khác mà endpoint vẫn trả dữ liệu thì đó là **Broken Object Level Authorization (BOLA)**, thường được gọi là **IDOR** trong trường hợp truy cập qua định danh đối tượng.

Như vậy, **chống injection không đồng nghĩa chống truy cập trái phép**. Ngay cả HQL với `setParameter()` đúng chuẩn vẫn có thể trả về toàn bộ hóa đơn của tổ chức khác nếu câu truy vấn không giới hạn theo quyền.

## 2. Ranh giới dữ liệu trong một ứng dụng dùng ORM

```mermaid
flowchart TD
    A["HTTP / mobile / webhook: dữ liệu chưa tin cậy"] --> B["Parser + schema/type validation"]
    B --> C["Xác thực principal từ session/token"]
    C --> D["Xác định tenant/role/chính sách"]
    D --> E["Service kiểm tra hành động và phạm vi đối tượng"]
    E --> F["Repository: HQL/JPQL/Criteria có bind value"]
    F --> G["Database và quyền truy cập"]
    G --> H["DTO/response chỉ có trường được phép"]
```

Trong mô hình này, ranh giới bảo mật không nằm ở một dòng `repository.findById(...)` duy nhất. Cần xác định:

- **Principal** là ai? Được lấy từ đâu và có được xác minh không?
- **Hành động** là gì? Đọc, tạo, sửa, xóa, duyệt hóa đơn, xuất dữ liệu hay truy cập quan hệ?
- **Đối tượng** nào được tác động? Ai sở hữu, thuộc tenant nào, trạng thái hiện tại ra sao?
- **Chính sách** ra quyết định thế nào? Chỉ owner, thành viên tenant, quản trị viên có phạm vi, hay người được chia sẻ?
- **Query** có thể bị thay đổi cú pháp bởi input không? Phần dữ liệu có được bind đúng cách không?
- **Response** có tiết lộ trường hoặc quan hệ ngoài quyền không?

Một request đi qua HTTPS, API gateway hoặc app mobile chính thức **không** chứng minh quyền. Header `X-User-Id`, `X-Role` và `X-Tenant-Id` do client gửi không được tự biến thành danh tính hoặc chứng cứ quyền.

## 3. Một truy vấn JPQL/HQL an toàn về cú pháp nhưng sai về quyền

Giả sử endpoint `GET /api/orders/{id}` dùng Spring Data JPA:

```java
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable Long id) {
    Order order = orderRepository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return OrderDto.from(order);
}
```

Trong ví dụ, `findById` không ghép chuỗi `id` thành SQL tùy ý, vì vậy **không phải một lỗi SQL injection điển hình**. Nhưng code thiếu kiểm tra quyền: nếu người dùng A đoán hoặc biết ID đơn hàng của B, truy vấn vẫn có thể trả về đơn hàng B.

Một lỗi tương tự với JPQL có bind parameter:

```java
// ĐÚNG về mặt binding, THIẾU authorization.
TypedQuery<Order> query = entityManager.createQuery(
    "SELECT o FROM Order o WHERE o.id = :orderId",
    Order.class
);
query.setParameter("orderId", orderId);
Order order = query.getSingleResult();
```

Placeholder `:orderId` chỉ giải quyết việc giữ **giá trị** tách khỏi **cú pháp JPQL/HQL**. Nó không thêm điều kiện `owner_id`, tenant hay vai trò. Người dùng có thể gửi một `orderId` hoàn toàn hợp lệ nhưng không thuộc quyền.

**Nguyên tắc:** một truy vấn có thể an toàn trước injection và vẫn là lỗ hổng nghiêm trọng về authorization.

## 4. Giới hạn truy vấn theo principal đã xác thực

Với nghiệp vụ “người dùng chỉ xem đơn hàng của mình”, một cách thiết kế là để repository trả kết quả **trong phạm vi chủ sở hữu**:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @Query("""
        SELECT o FROM Order o
        WHERE o.id = :orderId
          AND o.owner.id = :ownerId
        """)
    Optional<Order> findOwnedOrder(
        @Param("orderId") Long orderId,
        @Param("ownerId") Long ownerId
    );
}
```

Phương thức dùng cú pháp **JPQL**: `Order` và `o.owner.id` tham chiếu entity/property đã ánh xạ, không phải tên bảng/cột vật lý. Giá trị `orderId` và `ownerId` được bind theo tham số.

Service lấy user ID từ **principal đã được xác minh**, không từ request body:

```java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderDto getMyOrder(long orderId, long authenticatedUserId) {
        Order order = orders.findOwnedOrder(orderId, authenticatedUserId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND)
            );
        return OrderDto.from(order);
    }
}
```

Controller **chỉ lấy danh tính từ hệ thống authentication**:

```java
@GetMapping("/api/orders/{id}")
public OrderDto getMyOrder(
        @PathVariable long id,
        @AuthenticationPrincipal CurrentUser principal) {
    return orderService.getMyOrder(id, principal.id());
}
```

`Order`, `OrderDto`, `CurrentUser`, các annotation và cấu hình authentication ở đây là các thành phần minh họa trong một ứng dụng Spring. Cần cài đặt mapping entity, security configuration, exception handling và xác thực JWT/session đúng với hệ thống thật. Không cho controller tự tạo `CurrentUser` từ một header tùy ý.

Khi không tìm thấy đơn hàng trong phạm vi được phép, trả `404` có thể giúp không lộ sự tồn tại của đối tượng ngoài phạm vi. Một số API sử dụng `403`; lựa chọn phụ thuộc hợp đồng và chính sách chống lộ thông tin. Điều bắt buộc là **không trả dữ liệu ngoài quyền**.

### Tại sao nên đặt phạm vi quyền ngay trong query?

Nếu hệ thống gọi `findById(id)`, sau đó kiểm tra owner, một đoạn code trung gian có thể vô tình đọc hoặc ghi log thuộc tính nhạy cảm trước khi kiểm tra. Một truy vấn đã scope theo owner giúp giảm rủi ro và hỗ trợ tính nhất quán.

Tuy nhiên, **query scoped chưa giải quyết mọi policy**. Người dùng có thể được chia sẻ đơn, bị thu hồi quyền, bị khóa, hoặc được phép xem nhưng không được sửa. Vì vậy service còn phải kiểm tra **hành động và điều kiện nghiệp vụ**, không chỉ điều kiện `owner_id`.

## 5. Phân quyền nhiều tenant: schema và tenant không tự động đồng nghĩa quyền

Ở SaaS đa tenant, một principal có thể thuộc nhiều tổ chức; một số vai trò chỉ xem dữ liệu, một số có quyền ghi. Ví dụ:

```json
{
  "tenantId": "tenant-b",
  "orderId": "ord-42"
}
```

Không thể kết luận người gọi được phép truy cập chỉ vì `tenantId` là một chuỗi hợp lệ hoặc thực sự tồn tại. Server phải kiểm tra:

1. Principal đã xác thực được cấp quyền trong tenant được chọn không?
2. Quyền đó có áp dụng cho **hành động hiện tại** không?
3. Đơn hàng `ord-42` có thực sự thuộc tenant được chọn không?
4. Có ràng buộc bổ sung như bộ phận, nhóm dự án, chủ sở hữu hoặc trạng thái đơn hàng không?

Trong mô hình **shared-table**, repository có thể thêm điều kiện:

```java
@Query("""
    SELECT o FROM Order o
    WHERE o.id = :orderId
      AND o.tenant.id = :tenantId
    """)
Optional<Order> findByIdInTenant(
    @Param("orderId") Long orderId,
    @Param("tenantId") Long tenantId
);
```

`tenantId` truyền vào truy vấn **chỉ được dùng sau khi service xác minh quyền của principal với tenant đó**. Nếu có quyền chỉ đọc, endpoint sửa vẫn phải từ chối. Đồng thời, không được nhận `tenantId` từ request rồi coi đó là chủ sở hữu mặc định khi tạo object.

Trong mô hình **schema-per-tenant** hoặc **database-per-tenant**, ORM có thể tự định tuyến schema/kết nối theo tenant context. Việc định tuyến đúng kỹ thuật **không chứng minh quyền**; tenant context phải đến từ nguồn đã xác thực và được kiểm tra, tránh rò rỉ session/connection giữa các request. Phần mềm dùng Hibernate filter hoặc multi-tenancy provider cần bảo đảm mọi luồng — HTTP, batch, background job, native SQL — đều sử dụng tenant context phù hợp.

## 6. Authentication, RBAC, ABAC và quyền theo đối tượng

**Authentication** chứng minh ai đang gửi request. **RBAC (Role-Based Access Control)** mô tả quyền theo vai trò; **ABAC (Attribute-Based Access Control)** xem thêm thuộc tính của principal, tài nguyên, hành động và môi trường.

Ví dụ policy đọc một hóa đơn:

```text
Cho phép invoice.read nếu:
  principal đã xác thực
  và principal có membership còn hiệu lực trong invoice.tenant
  và role có quyền invoice.read
  và invoice chưa bị hạn chế theo trạng thái/chính sách bổ sung.
```

Một annotation như `@PreAuthorize("hasAuthority('invoice:read')")` có thể kiểm tra **quyền chức năng**, nhưng không tự xác minh hóa đơn cụ thể có thuộc tenant hợp lệ hay không. Với object-level authorization, service phải kiểm tra đối tượng hoặc sử dụng policy engine có thông tin tài nguyên.

Mô hình hữu ích là **deny by default**: nếu chưa đủ thông tin về principal, tenant hoặc quyền, không thực hiện truy cập. Khi chức năng mới được bổ sung, không coi quyền xem toàn bộ là giá trị mặc định.

Một lưu ý quan trọng: **vai trò quản trị cũng cần scope**. “Admin của tenant A” không đồng nghĩa “admin của mọi tenant”. Backend không được dựa vào nhãn `admin` đơn lẻ nếu nguồn và phạm vi quyền chưa được xác minh.

## 7. ORM vẫn có thể bị HQL/JPQL injection nếu ghép query string

ORM không bảo đảm mọi API của nó đều an toàn khi sử dụng tùy ý. HQL/JPQL vẫn là ngôn ngữ truy vấn có cú pháp riêng:

```java
// KHÔNG AN TOÀN: input trở thành cú pháp HQL.
String hql =
    "FROM Order o WHERE o.status = '" + requestStatus + "'";
List<Order> result = session.createQuery(hql, Order.class)
    .getResultList();
```

Cách sửa: giữ cấu trúc HQL cố định và bind value:

```java
String hql = "FROM Order o WHERE o.status = :status";
List<Order> result = session.createQuery(hql, Order.class)
    .setParameter("status", validatedStatus)
    .getResultList();
```

Và nếu chức năng yêu cầu chỉ xem đơn hàng của principal:

```java
String hql =
    "FROM Order o WHERE o.status = :status " +
    "AND o.owner.id = :ownerId";
List<Order> result = session.createQuery(hql, Order.class)
    .setParameter("status", validatedStatus)
    .setParameter("ownerId", authenticatedUserId)
    .getResultList();
```

Hai vấn đề giải quyết ở hai dòng khác nhau: `setParameter` giảm nguy cơ **HQL injection**; `o.owner.id = :ownerId` giúp giới hạn **quyền xem dữ liệu**, nếu `ownerId` đến từ principal đáng tin.

### Nguy cơ ở raw SQL và các escape hatch

Hibernate/JPA hỗ trợ native query, `createNativeQuery`, và nhiều thư viện khác cung cấp `raw()`, `literal()`, expression fragment hoặc dynamic sort. Nếu code đưa input trực tiếp vào các đoạn cú pháp này, ORM không thể tự động cứu truy vấn.

```java
// KHÔNG AN TOÀN: nối chuỗi vào native SQL.
String sql =
    "SELECT id FROM orders WHERE owner_id = " + requestOwnerId;
entityManager.createNativeQuery(sql).getResultList();
```

Với truy vấn SQL động, phải bind value bằng API của driver/ORM; riêng identifier, toán tử và biểu thức `ORDER BY` cần allowlist. Ngoài chống injection, điều kiện owner/tenant trong native SQL vẫn phải đảm bảo đúng authorization.

## 8. ORDER BY động: lựa chọn hợp lệ không cấp quyền truy cập

Một yêu cầu danh sách đơn hàng có thể cho chọn `sort=newest|oldest|amount`. Placeholder giá trị thường không thể thay thế tên cột hoặc hướng sắp xếp như cú pháp. Do đó, server cần tạo tập lựa chọn cố định:

```java
String orderBy = switch (sortKey) {
    case "newest" -> "o.createdAt DESC";
    case "oldest" -> "o.createdAt ASC";
    case "amount" -> "o.totalCents DESC";
    default -> throw new IllegalArgumentException("sort không hỗ trợ");
};

String hql =
    "SELECT o FROM Order o WHERE o.owner.id = :ownerId " +
    "ORDER BY " + orderBy;
List<Order> orders = entityManager.createQuery(hql, Order.class)
    .setParameter("ownerId", authenticatedUserId)
    .getResultList();
```

Đoạn nối `orderBy` chỉ nhận một trong ba mảnh **HQL hằng của server**, khác với nối `sortKey` raw từ request. Ví dụ dùng cú pháp Java switch expression ở phiên bản Java hỗ trợ.

Khi dùng Spring Data `Sort` hoặc `Pageable`, vẫn cần giới hạn tên thuộc tính sort được cho phép. API có cấu trúc có thể chống nhiều hình thức injection, nhưng không nên mặc định rằng client được quyền tham chiếu **mọi property hoặc quan hệ** của entity. Đồng thời giới hạn page size và số trang để tránh truy vấn quá nặng.

## 9. Mass assignment: ORM tự ghi trường mà người dùng không được sửa

Một endpoint cập nhật hồ sơ có thể nhận JSON rồi ánh xạ thẳng vào entity:

```java
// THIẾT KẾ NGUY HIỂM: nhận entity từ request và save không kiểm soát.
@PutMapping("/api/users/{id}")
public User update(@PathVariable Long id, @RequestBody User input) {
    input.setId(id);
    return userRepository.save(input);
}
```

Nếu entity có các trường `role`, `isAdmin`, `tenant`, `accountBalance` hoặc `owner`, client có thể thử cung cấp chúng trong JSON. Dù các trường có kiểu dữ liệu hợp lệ, **người dùng chưa chắc có quyền sửa**.

Phòng vệ theo nguyên tắc **allowlist thuộc tính được sửa**:

```java
public record UpdateProfileRequest(
    String displayName,
    String phone
) {}

@Transactional
public ProfileDto updateMyProfile(
        long authenticatedUserId,
        UpdateProfileRequest input) {
    User user = userRepository.findById(authenticatedUserId)
        .orElseThrow(() ->
            new ResponseStatusException(HttpStatus.NOT_FOUND)
        );

    String displayName = validateDisplayName(input.displayName());
    String phone = validatePhone(input.phone());

    user.setDisplayName(displayName);
    user.setPhone(phone);
    // Không nhận role, tenant, balance hoặc isAdmin từ body.
    return ProfileDto.from(user);
}
```

`validateDisplayName`, `validatePhone` và `ProfileDto` là các thành phần minh họa, cần định nghĩa theo nghiệp vụ. Với Spring/JPA, entity được quản lý trong transaction thường được đồng bộ qua **dirty checking**, không cần gán toàn bộ object từ request vào `save`. Điều quan trọng là chỉ gán trường được phép và luôn xác định đối tượng từ principal hoặc qua kiểm tra quyền.

DTO đầu vào không được tự tạo đặc quyền. Một endpoint dành cho admin có thể có DTO khác, nhưng phải kiểm tra role **đúng phạm vi** trước khi chấp nhận cập nhật trường nhạy cảm.

## 10. Quan hệ entity, lazy loading và dữ liệu đi ra ngoài phạm vi

ORM cho phép biểu diễn quan hệ rất thuận tiện:

```java
Order order = orderRepository.findById(orderId).orElseThrow();
Customer customer = order.getCustomer();
List<Payment> payments = order.getPayments();
```

Những thao tác này có thể truy cập thêm bảng dữ liệu hoặc khởi tạo quan hệ lazy. Nếu code chỉ kiểm tra quyền trên `Order` nhưng **không xem xét quyền đối với quan hệ**, phản hồi có thể lộ số điện thoại khách hàng, lịch sử thanh toán, thông tin nhân viên hoặc dữ liệu của tenant khác.

Các tình huống cần cảnh giác:

- Trả thẳng entity qua JSON serializer khiến quan hệ không dự định hiển thị bị tuần tự hóa.
- `JOIN FETCH`, entity graph hoặc phép chiếu projection lấy nhiều trường hơn người dùng được phép xem.
- Quan hệ sai cấu hình tenant/owner dẫn đến truy cập đối tượng từ tổ chức khác.
- Một mapper truy cập lazy relation **trước** khi service thực hiện kiểm tra quyền đầy đủ.
- Các API tải tài liệu đính kèm sử dụng ID quan hệ mà không kiểm tra quyền tài liệu.

Giải pháp: trả **DTO phản hồi rõ ràng**, chỉ chọn trường phục vụ chức năng, kiểm tra quyền theo object và relation, đồng thời kiểm thử thực tế dữ liệu được serialize. **Lazy loading là kỹ thuật tải dữ liệu, không phải cơ chế phân quyền**. Tắt hoặc bật lazy loading không sửa được policy sai.

### Bẫy ở count, search và export

Không chỉ dữ liệu chi tiết mới cần quyền. Một API `countAll()`, autocomplete, search toàn hệ thống hoặc export CSV có thể tiết lộ số lượng, tên khách hàng hoặc tổng doanh thu của tenant khác. Truy vấn `count` và báo cáo cũng phải áp dụng cùng phạm vi quyền phù hợp.

Nếu truy vấn chi tiết có `WHERE tenant_id = :tenantId` nhưng query `count` của pagination lại thiếu điều kiện đó, phản hồi có thể làm lộ metadata. Khi pagination dùng repository tự sinh count query, cần kiểm tra nó giữ đúng predicate phân quyền.

## 11. Bulk UPDATE/DELETE và đường ghi dữ liệu bỏ qua kiểm tra quyền

ORM hỗ trợ bulk operation để hiệu quả hơn:

```java
// NGUY HIỂM: cập nhật theo ID nhưng không ràng buộc người có quyền.
@Modifying
@Query("UPDATE Order o SET o.status = :status WHERE o.id = :id")
int changeStatus(@Param("id") Long id, @Param("status") Status status);
```

Nếu endpoint chỉ nhận `id` và gọi method này, một user có thể cập nhật đơn hàng của người khác. Bind parameter giúp tránh HQL injection nhưng không sửa lỗi quyền.

Thiết kế phòng vệ:

```java
@Modifying
@Query("""
    UPDATE Order o SET o.status = :newStatus
    WHERE o.id = :orderId
      AND o.owner.id = :ownerId
      AND o.status = :expectedStatus
    """)
int updateOwnedOrderStatus(
    @Param("orderId") Long orderId,
    @Param("ownerId") Long ownerId,
    @Param("expectedStatus") Status expectedStatus,
    @Param("newStatus") Status newStatus
);
```

Service phải **kiểm tra quyền thay đổi trạng thái**, quy tắc chuyển trạng thái và danh tính. Kết quả số hàng bị ảnh hưởng cần được kiểm tra:

```java
@Transactional
public void cancelMyOrder(long orderId, long authenticatedUserId) {
    int changed = orders.updateOwnedOrderStatus(
        orderId,
        authenticatedUserId,
        Status.PENDING,
        Status.CANCELLED
    );
    if (changed != 1) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
}
```

Đây là ví dụ nghiệp vụ đơn giản; các policy thực tế có thể cần quyền hủy theo vai trò, hạn xử lý hoặc dữ liệu liên quan. Bulk JPQL update cũng có những khác biệt với vòng đời entity (ví dụ persistence context không tự đồng bộ như khi sửa một managed entity). Với hệ thống thật, phải quản lý transaction, flush/clear thích hợp và kiểm thử race condition.

Bulk delete, native update, scheduled job và thao tác `deleteAllInBatch` cần được rà soát theo cùng nguyên tắc. **Repository method mặc định không tự kiểm tra quyền đối tượng**.

## 12. Hibernate filters, soft delete và multitenancy: công cụ hỗ trợ, không phải lời cam kết

Một số hệ thống sử dụng Hibernate filter, `@Where`/cơ chế hạn chế entity, soft delete hoặc tenant resolver để áp predicate tự động. Chúng có thể giảm lặp lại điều kiện, nhưng không nên coi là một lớp authorization duy nhất nếu chưa xác định rõ phạm vi hoạt động.

Ví dụ, một Hibernate filter có thể được bật trong session cho tenant hiện tại; nếu session mới không bật filter, tác vụ báo cáo dùng native SQL bỏ qua filter, hoặc background job không có tenant context, cùng entity có thể được truy cập rộng hơn dự kiến.

Cần kiểm tra:

1. Filter được kích hoạt ở đâu và có luôn được bật trước khi query không?
2. Filter áp dụng đến những cách truy cập nào: JPQL, truy vấn theo khóa, quan hệ, native SQL, bulk update, cache hay job nền?
3. Tenant context đến từ principal đã được xác minh hay một biến request do client tự khai?
4. Session/connection pool có thể giữ tenant hoặc role của request trước không?
5. Có những code path nào cố tình chạy cross-tenant? Ai có quyền gọi và việc đó có được audit không?

Với soft delete, việc không hiển thị hàng đã xóa **không đồng nghĩa hàng đó hết cần kiểm tra quyền**. Các thao tác khôi phục, truy cập lịch sử, report hoặc truy vấn native vẫn phải tuân theo chính sách.

**Không có cơ chế Hibernate nào tự hiểu toàn bộ policy doanh nghiệp**. Hãy thử nghiệm hành vi thực của phiên bản thư viện đang dùng thay vì dựa vào tên annotation hoặc giả định mặc định.

## 13. Authorization trong các API ngầm định và đường đi phụ

Các lỗi thường chỉ xuất hiện ngoài endpoint đọc chi tiết:

| Đường đi | Lỗi điển hình | Kiểm soát cần thiết |
| --- | --- | --- |
| `findById` | Truy cập object theo ID đoán được | Scope theo principal/tenant hoặc policy sau khi load |
| `findAll`, search | Trả toàn bộ tenant hoặc toàn hệ thống | Predicate quyền trong truy vấn, giới hạn trường |
| `count`, pagination | Lộ số lượng bản ghi ngoài quyền | Count query có cùng phạm vi |
| `save`, merge, data binding | Sửa role/owner/tenant không cho phép | DTO và allowlist field, kiểm tra quyền |
| Bulk `UPDATE`/`DELETE` | Thay đổi dữ liệu khác chủ | Predicate quyền, kiểm tra affected rows |
| Quan hệ entity | Lộ relation nhạy cảm | DTO, object/relation authorization |
| Export/report | Bỏ qua scope của danh sách thường | Chính sách thống nhất với API xem dữ liệu |
| Background job | Không có user context, dùng service account rộng | Quyền tác vụ rõ ràng, audit, giới hạn tenant |
| Native query | Bỏ ORM filter hoặc bind sai | SQL parameterization và predicate quyền riêng |
| Cache | Cache key thiếu principal/tenant | Thiết kế cache theo phạm vi quyền, kiểm tra invalidation |
| Tải file/attachment | Dùng ID lấy storage key không kiểm tra owner | Kiểm tra quyền tài liệu, storage API có giới hạn |

Những đường đi này thường xuất hiện sau khi tính năng tăng trưởng: một repository tổng quát được tái sử dụng cho admin page, công cụ vận hành và API người dùng. Vì vậy cần **thiết kế quyền ở service boundary**, tránh phụ thuộc vào giả định “repository này chỉ được gọi từ controller đã kiểm tra”.

## 14. Kiến trúc áp dụng authorization nhất quán

Một thiết kế dễ đánh giá gồm các tầng rõ trách nhiệm:

```mermaid
flowchart LR
    C["Controller: parse request"] --> A["Authentication context"]
    A --> S["Service: action + object policy"]
    S --> R["Repository: scoped JPQL/HQL/Criteria"]
    R --> DB["Database / optional RLS"]
    S --> DTO["DTO: chỉ trường được phép"]
```

**Boundary validation** kiểm tra kiểu `id`, enum, độ dài, danh sách và canonicalization. **Authentication** gắn danh tính đáng tin. **Service** quyết định action và policy. **Repository** chỉ thực thi truy vấn trong phạm vi được phép và giữ input ở dạng parameter. **Response mapping** không để quan hệ ORM lộ vô tình.

Tùy ứng dụng, có thể đặt một phần policy trong domain service, query predicate, Spring Method Security, policy engine hoặc database RLS. Quan trọng nhất là xác định **nguồn sự thật về quyền**, nhất quán giữa mọi endpoint và tránh kiểm tra trùng nhưng mâu thuẫn.

### RLS ở database giúp gì?

Ở PostgreSQL, **Row-Level Security (RLS)** có thể giới hạn các hàng được phép thao tác theo policy của database. Đây là một lớp *defense in depth* hữu ích, nhất là trong mô hình nhiều tenant dùng chung bảng. Tuy nhiên cần quản lý database role, các role có thể bypass RLS, cách đưa tenant context vào session/transaction và vòng đời connection pool. RLS không tự xác minh HTTP token nếu ứng dụng không thiết kế cơ chế truyền danh tính đáng tin sang DB.

Một ứng dụng có thể dùng ORM parameterization + service authorization + RLS để giảm tác động khi một lớp sai; không nên coi một trong ba lớp là thay thế hoàn toàn hai lớp còn lại.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai | Cách nhìn đúng |
| --- | --- | --- |
| “ORM chống SQL injection nên đã an toàn” | HQL/SQL injection và BOLA là vấn đề khác nhau | Bind value **và** kiểm tra quyền theo object |
| “ID là UUID ngẫu nhiên nên không cần quyền” | ID có thể lộ qua log, chia sẻ, URL hoặc dữ liệu khác | Kiểm tra quyền ở mọi request |
| “`findById` có parameter nên không thể lộ dữ liệu” | Query vẫn lấy theo ID không scope | Thêm điều kiện owner/tenant hoặc policy |
| “Có `@PreAuthorize` role là đủ” | Quyền chức năng không xác định quyền trên từng object | Kiểm tra object/tenant và action |
| “TenantId do frontend gửi là đáng tin” | Client có thể thay request | Xác minh membership rồi giới hạn query |
| “Entity có kiểu Java nên body hợp lệ” | Client có thể gán field nhạy cảm qua binding | DTO input và field allowlist |
| “Lazy loading giúp bảo vệ relation” | Lazy chỉ quyết định thời điểm tải | Object/relation authorization và DTO |
| “Hibernate filter luôn có hiệu lực” | Có thể không bật hoặc không áp với mọi đường truy cập | Test và quản lý lifecycle/context |
| “Bulk update có bind parameter thì được phép” | Predicate có thể thiếu owner/tenant | Kiểm tra quyền và affected rows |
| “DB trả dữ liệu nên có thể xuất nguyên entity” | Entity có thể chứa field/quan hệ ngoài quyền | DTO output và kiểm tra dữ liệu thực |
| “Admin nghĩa là xem mọi tenant” | Vai trò có thể bị giới hạn phạm vi | Xác minh cả role và scope |

## 16. Kiểm thử chứng minh ORM không vượt qua authorization

Cần có dữ liệu mẫu của **ít nhất hai principal và hai tenant** trên môi trường thử nghiệm được phép. Một bộ test nên kiểm tra chức năng, object-level scope, thao tác ghi, đường đi phụ và việc dữ liệu vẫn được bind.

| Ca thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Đọc đơn của chính mình | A lấy order A bằng ID | Thành công với dữ liệu được phép |
| Đọc đơn của người khác | A lấy order B bằng ID hợp lệ | Không trả order B; theo chính sách 403/404 |
| UUID/ID khó đoán | A dùng ID B bị lộ qua liên kết | Vẫn bị từ chối |
| Đọc chéo tenant | Member tenant A gửi tenant B | Không truy vấn hoặc trả dữ liệu B |
| Vai trò read-only | User chỉ đọc thử cập nhật/hủy | Bị từ chối dù ID thuộc tenant |
| Trường nhạy cảm trong JSON | Thêm `role`, `ownerId`, `tenantId` | Không thay đổi thuộc tính không cho phép |
| Bulk update | A gửi ID của B | Affected rows = 0 hoặc bị từ chối |
| Quan hệ/serializer | Xem order A chứa relation nhạy cảm | Response không lộ trường ngoài scope |
| Search/export/count | A gọi các API tổng hợp | Kết quả chỉ phản ánh phạm vi A được phép |
| HQL chứa ký tự đặc biệt | `status` chứa nháy, ký tự SQL | Không thay đổi HQL syntax; validation/binding đúng |
| Sort động | Gửi tên property/biểu thức lạ | Từ chối ngoài allowlist |
| Native SQL | Endpoint dùng SQL raw | Vẫn bind và áp predicate quyền |
| Hibernate filter/session | Luân phiên request A/B trên pool | Không giữ tenant context từ request trước |
| Job nền | Export theo tenant từ queue | Tenant context được xác minh; không xuất chéo tenant |
| Cache | Truy cập cùng ID từ hai principal | Không nhận cached response ngoài quyền |

### Ví dụ kiểm thử service bằng Spring Boot

```java
@Test
void ownerCannotReadAnotherUsersOrder() {
    long orderBelongingToBob = 2002L;
    long aliceUserId = 1001L;

    assertThrows(
        ResponseStatusException.class,
        () -> orderService.getMyOrder(orderBelongingToBob, aliceUserId)
    );
}
```

Ví dụ test này chỉ minh họa assertion; fixture phải **thực sự** tạo order của Bob và principal Alice trong test database (hoặc mock repository có hành vi tương ứng), nếu không test dễ thành công giả do đơn hàng không tồn tại. Nên dùng integration test với database có dữ liệu mẫu để khẳng định predicate quyền chính xác, kết hợp test controller để kiểm tra authenticated principal lấy từ security context thay vì request body.

Một test tốt cần khẳng định cả **không trả dữ liệu**, **không thay đổi trạng thái** và **không lộ thông tin qua response**. Với truy vấn ORM có bind, có thể quan sát bind parameter ở môi trường kiểm thử, nhưng không log token hoặc thông tin cá nhân thật.

## 17. Tình huống thực hành: xuất báo cáo và duyệt hóa đơn

Một ứng dụng có ba vai trò trong mỗi tenant: `viewer`, `editor` và `manager`. Client gửi:

```http
POST /api/invoices/845/approve HTTP/1.1
Authorization: Bearer <token-of-viewer-in-tenant-a>
Content-Type: application/json
X-Tenant-Id: tenant-b

{"approverId":9001,"approved":true}
```

Controller dùng `invoiceRepository.findById(845)`, set `approved` từ request và `save(entity)`. Hệ thống còn cho phép export bằng `findAll()`. ORM dùng parameterized SQL, không có nối SQL thô.

**Câu hỏi:** Vì sao vẫn có lỗ hổng dù không có SQL injection? Thiết kế phương án sửa phù hợp cả truy vấn, service và response.

**Gợi ý đáp án:**

1. Endpoint không kiểm tra `viewer` có **quyền duyệt** hay không. Đây là lỗi authorization theo hành động, độc lập với SQL injection.
2. `X-Tenant-Id` do client tự gửi không chứng minh quyền với tenant B. Service phải xác minh tenant membership từ principal và role trong tenant đó.
3. `findById(845)` không đảm bảo hóa đơn thuộc tenant được phép; truy vấn cần scope theo tenant đã kiểm tra, hoặc service kiểm tra policy trên object trước thao tác.
4. `approverId` không được lấy từ body làm danh tính người duyệt. Nếu nghiệp vụ cho phép chỉ người hiện tại duyệt, lấy từ principal; nếu cho phép duyệt thay, phải có policy riêng.
5. Không cho client tự viết trạng thái `approved` ngoài quy trình nghiệp vụ. Service lựa chọn chuyển trạng thái dựa trên hành động đã phân quyền, kiểm tra trạng thái trước và sau cập nhật.
6. `findAll()` cho export có thể rò toàn bộ dữ liệu. Export phải có scope theo tenant, vai trò và trường được phép; giới hạn kích thước và log audit phù hợp.
7. Với `save` hoặc bulk update, kiểm tra affected rows/transaction và không nhận entity thô từ body. Tạo DTO chỉ gồm dữ liệu nghiệp vụ thực sự được phép gửi.
8. Bổ sung test principal viewer và manager trong tenant A/B; xác minh truy vấn đúng scope, thao tác bị từ chối khi sai role và không có dữ liệu tenant khác trong file export.

Phác thảo truy vấn có scope:

```java
@Query("""
    SELECT i FROM Invoice i
    WHERE i.id = :invoiceId
      AND i.tenant.id = :tenantId
    """)
Optional<Invoice> findInTenant(
    @Param("invoiceId") Long invoiceId,
    @Param("tenantId") Long tenantId
);
```

Repository này chỉ là một lớp bảo vệ. Trước khi gọi, **service phải xác minh người hiện tại có quyền `invoice.approve` trong tenant đã chọn**, rồi kiểm tra thêm các điều kiện nghiệp vụ; `tenantId` không được lấy trực tiếp từ header chưa xác thực. Sau khi xác minh, trạng thái có thể được cập nhật trong transaction và trả về DTO chỉ chứa thông tin người gọi được xem.

## Ghi nhớ

**ORM/Hibernate/JPA không thay authorization.** Việc dùng repository, HQL/JPQL có parameter binding hoặc entity có kiểu giúp giảm lỗi thao tác cơ sở dữ liệu và SQL/HQL injection khi sử dụng đúng API, nhưng không trả lời câu hỏi “người này có được xem hoặc sửa đối tượng đó không?”. Cần xác thực principal, kiểm tra role và tenant **đúng phạm vi**, áp chính sách cấp đối tượng/hành động, giới hạn trường được cập nhật và dữ liệu trả về, bảo vệ bulk operation, relation, export và job nền. Kết hợp với query parameterization, schema validation, quyền database tối thiểu, output encoding và kiểm thử chéo principal/tenant để duy trì ranh giới tin cậy từ API đến database.
