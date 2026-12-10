# Biểu diễn actor, quyền và tenant bằng dữ liệu ứng dụng cần biết

## 1. Đưa danh tính và phạm vi truy cập qua ranh giới ứng dụng

Một hệ thống SaaS quản lý đơn hàng có nhiều tổ chức dùng chung một ứng dụng. Mỗi request cần biết:

- **Actor:** ai đang thực hiện hành động (người dùng hoặc service account).
- **Tenant:** dữ liệu thuộc tổ chức/phạm vi nào.
- **Permission:** actor được phép thực hiện hành động gì.

Nếu controller tự đọc role, use case tự lấy `SecurityContextHolder`, repository tự suy ra tenant từ một biến toàn cục, các lớp phụ thuộc vào framework và context ẩn. Điều đó làm khó kiểm thử, dễ quên kiểm tra quyền ở một kênh mới và có thể gây rò rỉ dữ liệu giữa tenant.

Trong Clean Architecture, inbound adapter xác thực request và chuyển identity đáng tin cậy thành **dữ liệu ứng dụng cần biết**. Input port nhận context tường minh; use case áp dụng authorization; output port nhận tenant scope rõ ràng để truy vấn đúng dữ liệu. Domain chỉ giữ những khái niệm actor/tenant thực sự liên quan đến quy tắc nghiệp vụ.

Bài thuộc chương **Bảo mật** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo Dependency Rule, thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể mô hình hóa actor, permission và tenant bằng kiểu rõ ràng; ánh xạ danh tính từ authentication đã được xác minh; kiểm tra quyền ở use case; bảo vệ tenant scope ở persistence adapter; và kiểm thử cả truy cập hợp lệ lẫn truy cập bị từ chối.

## 2. Phân biệt authentication, authorization và tenant isolation

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang gọi? | Token hợp lệ đại diện cho actor `U-17` |
| **Authorization** | Actor được làm gì? | Có quyền `ORDER_READ` |
| **Resource ownership** | Actor có quyền với bản ghi cụ thể không? | Đơn `O-42` thuộc actor `U-17` |
| **Tenant isolation** | Request đang hoạt động trong phạm vi dữ liệu nào? | Chỉ truy cập đơn thuộc tenant `T-9` |
| **Audit attribution** | Ai đã thực hiện hành động? | Ghi actor, tenant và operation vào audit event |

Một actor đã đăng nhập **không đồng nghĩa** được phép đọc mọi đơn. Có permission `ORDER_READ` cũng không đồng nghĩa được đọc mọi tenant. Tenant ID có trong request cũng không chứng minh actor là thành viên tenant đó.

Luồng tin cậy nên là:

```mermaid
flowchart TB
    CLIENT["Client / API request"]
    AUTH["Security adapter<br/>verify token/session"]
    MAP["Identity mapper<br/>ActorContext"]
    PORT["Application input port"]
    UC["Use case<br/>permission + resource rule"]
    READER["Tenant-scoped output port"]
    DB["Persistence adapter<br/>WHERE tenant_id = ?"]
    CLIENT --> AUTH --> MAP --> PORT --> UC --> READER --> DB
```

**Client cung cấp credential; security adapter xác minh credential và tạo context.** Client không được tự quyết định `actorId`, danh sách quyền hay tenant đang hoạt động chỉ bằng cách gửi các trường đó trong JSON/header.

## 3. Chọn dữ liệu ứng dụng cần biết

Không nên đưa toàn bộ đối tượng framework vào application. Ví dụ, `Authentication`, `Jwt`, `HttpServletRequest`, `SecurityContext` và `GrantedAuthority` là kiểu thuộc Spring Security. Use case thường chỉ cần một phần dữ liệu đã được xác minh.

Một context nhỏ có thể gồm:

| Trường | Ý nghĩa | Có cần trong mọi use case? |
| --- | --- | --- |
| `actorId` | Định danh actor nội bộ | Khi cần attribution, ownership hoặc authorization |
| `tenantId` | Phạm vi dữ liệu đang thao tác | Với use case tenant-scoped |
| `permissions` | Các capability đã được xác minh/ánh xạ | Khi use case cần quyết định theo quyền |
| `actorType` | User, service account hoặc system actor | Khi chính sách phân biệt loại actor |
| `correlationId` | Liên kết log/trace/request | Hữu ích cho vận hành; không phải quyền |

**Chỉ truyền dữ liệu use case cần.** Không đưa access token, refresh token, password, toàn bộ JWT claims hay toàn bộ role của identity provider vào domain/application.

### 3.1. Phân biệt role bên ngoài với permission trong application

Identity provider có thể cấp role như `ROLE_ORDER_READER` hoặc group như `finance-ops`. Đây là cách tổ chức quyền của nhà cung cấp. Application nên sử dụng capability theo ngôn ngữ của use case, chẳng hạn `ORDER_READ` hoặc `ORDER_READ_ANY`.

Adapter ánh xạ role/group đã được xác minh thành permission application. Khi đổi identity provider hoặc cách đặt role, application không cần đổi theo nếu ý nghĩa quyền không đổi.

Role không phải lúc nào cũng ánh xạ một-một sang permission. Một role có thể tạo nhiều capability; một capability có thể đến từ nhiều role. Việc ánh xạ cần có cấu hình và test rõ ràng.

## 4. Mô hình hóa actor, tenant và permission bằng kiểu tường minh

Ví dụ Java 17:

```java
// example/domain/ActorId.java
package example.domain;

public record ActorId(String value) {
    public ActorId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Actor ID không hợp lệ");
        }
    }
}
```

```java
// example/domain/TenantId.java
package example.domain;

public record TenantId(String value) {
    public TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tenant ID không hợp lệ");
        }
    }
}
```

```java
// example/application/Permission.java
package example.application;

public enum Permission {
    ORDER_READ,
    ORDER_READ_ANY,
    ORDER_UPDATE
}
```

`ActorId` và `TenantId` là value type dùng trong domain/application vì ownership và tenant là một phần mô hình dữ liệu của đơn hàng. `Permission` là vocabulary của application authorization; không cần đưa tên role cụ thể của Keycloak, Auth0 hoặc một identity provider vào enum này.

### 4.1. ActorContext bất biến

```java
// example/application/ActorContext.java
package example.application;

import example.domain.ActorId;
import example.domain.TenantId;
import java.util.Objects;
import java.util.Set;

public record ActorContext(
        ActorId actorId,
        TenantId tenantId,
        Set<Permission> permissions) {

    public ActorContext {
        Objects.requireNonNull(actorId, "actorId");
        Objects.requireNonNull(tenantId, "tenantId");
        permissions = Set.copyOf(
                Objects.requireNonNull(permissions, "permissions"));
    }

    public boolean has(Permission permission) {
        return permissions.contains(permission);
    }
}
```

`Set.copyOf` tạo snapshot không thể sửa từ bên ngoài, tránh một adapter thay đổi quyền sau khi context đã được tạo. Context không có method `withRole()` hoặc API cho phép request tự bổ sung permission.

Không phải mọi use case đều cần cả ba trường. Nếu một use case chỉ cần actor để ghi audit, có thể nhận một `ActorId` riêng; nếu cần tenant nhưng không cần permission, có thể nhận một context nhỏ hơn. Mục tiêu là **phụ thuộc tường minh, tối thiểu**, không phải truyền một security object khổng lồ vào mọi method.

### 4.2. Domain model lưu tenant và owner

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(
        String id,
        TenantId tenantId,
        ActorId ownerId,
        long totalVnd) {

    public Order {
        if (id == null || id.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(ownerId, "ownerId");
    }

    public boolean isOwnedBy(ActorId actorId) {
        return ownerId.equals(actorId);
    }
}
```

Domain biểu diễn owner và tenant vì chúng xác định phạm vi của đơn. Nó không biết JWT, HTTP header, Spring Security hay role từ identity provider.

## 5. Xác minh danh tính ở inbound security adapter

Adapter có thể nhận một principal đã được framework xác thực, sau đó ánh xạ sang `ActorContext`. Ví dụ dùng Spring Security Resource Server với JWT:

```java
// example/adapter/security/JwtActorContextMapper.java
package example.adapter.security;

import example.application.ActorContext;
import example.application.Permission;
import example.domain.ActorId;
import example.domain.TenantId;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

public final class JwtActorContextMapper {
    private static final Map<String, Set<Permission>> ROLE_MAP = Map.of(
            "ROLE_ORDER_READER", Set.of(Permission.ORDER_READ),
            "ROLE_ORDER_AUDITOR", Set.of(
                    Permission.ORDER_READ, Permission.ORDER_READ_ANY),
            "ROLE_ORDER_EDITOR", Set.of(Permission.ORDER_UPDATE));

    public ActorContext from(JwtAuthenticationToken authentication) {
        if (authentication == null || !authentication.isAuthenticated()) {
            throw new AuthenticationCredentialsNotFoundException(
                    "Yêu cầu chưa được xác thực");
        }

        var jwt = authentication.getToken();
        String subject = jwt.getSubject();
        String tenantClaim = jwt.getClaimAsString("tenant_id");
        if (subject == null || subject.isBlank()
                || tenantClaim == null || tenantClaim.isBlank()) {
            throw new BadCredentialsException(
                    "Credential thiếu actor hoặc tenant");
        }

        Set<Permission> permissions =
                authentication.getAuthorities().stream()
                        .flatMap(authority -> ROLE_MAP.getOrDefault(
                                authority.getAuthority(), Set.of()).stream())
                        .collect(Collectors.toUnmodifiableSet());

        return new ActorContext(
                new ActorId(subject),
                new TenantId(tenantClaim),
                permissions);
    }
}
```

Đây là adapter minh họa. Nó giả định cấu hình Spring Security đã xác minh chữ ký, issuer, audience, thời hạn và các điều kiện token cần thiết trước khi tạo `JwtAuthenticationToken`. **Không tự parse JWT rồi tin claim mà chưa xác minh chữ ký và issuer.**

`sub` chỉ có thể dùng trực tiếp làm `ActorId` nếu hệ thống bảo đảm nó ánh xạ ổn định tới actor nội bộ. Nếu identity provider dùng subject riêng, adapter cần tra identity directory để đổi sang actor ID nội bộ. `tenant_id` cũng phải được phát hành bởi issuer đáng tin cậy và đại diện cho tenant mà actor đang được phép chọn; nếu membership có thể bị thu hồi ngay lập tức, cần kiểm tra membership hiện hành thay vì tin một claim còn hiệu lực dài.

Role được map từ authorities đã được Spring chuyển đổi sau khi xác thực. Role không được đọc từ body hoặc query parameter. Role không nằm trong `ROLE_MAP` bị bỏ qua; nếu hệ thống cần từ chối token có role không biết, hãy định nghĩa chính sách đó rõ ràng và kiểm thử.

Spring Resource Server mặc định thường chuyển OAuth scope thành authority dạng `SCOPE_xxx`; nó không tự động biến mọi claim role thành `ROLE_xxx`. Nếu dùng role claim, cấu hình `JwtAuthenticationConverter`/`JwtGrantedAuthoritiesConverter` để ánh xạ claim đáng tin sang authority mà mapper này mong đợi, hoặc đổi `ROLE_MAP` cho đúng authority đã cấu hình.

## 6. Đưa ActorContext qua input port và kiểm tra trong use case

Input port nhận query nghiệp vụ cùng actor context:

```java
// example/application/GetOrderDetailsQuery.java
package example.application;

public record GetOrderDetailsQuery(String orderId) {
    public GetOrderDetailsQuery {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
        orderId = orderId.strip();
    }
}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import example.domain.TenantId;
import java.util.Optional;

public interface OrderReader {
    // Chỉ trả Order có tenantId khớp tenantId đầu vào.
    Optional<Order> findByIdInTenant(String orderId, TenantId tenantId);
}
```

```java
// example/application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound() {
        super("Không tìm thấy đơn hàng");
    }
}
```

```java
// example/application/TenantIsolationViolation.java
package example.application;

public final class TenantIsolationViolation extends RuntimeException {
    public TenantIsolationViolation() {
        super("Persistence adapter vi phạm tenant scope");
    }
}
```

```java
// example/application/AccessDenied.java
package example.application;

public final class AccessDenied extends RuntimeException {
    public AccessDenied() {
        super("Không có quyền thực hiện hành động");
    }
}
```

```java
// example/application/OrderDetails.java
package example.application;

public record OrderDetails(
        String orderId, long totalVnd) {}
```

```java
// example/application/GetOrderDetailsInputPort.java
package example.application;

public interface GetOrderDetailsInputPort {
    OrderDetails execute(
            GetOrderDetailsQuery query, ActorContext actor);
}
```

Interactor kiểm tra capability trước khi đọc dữ liệu, rồi giới hạn truy vấn theo tenant:

```java
// example/application/GetOrderDetailsInteractor.java
package example.application;

import java.util.Objects;

public final class GetOrderDetailsInteractor
        implements GetOrderDetailsInputPort {
    private final OrderReader orders;

    public GetOrderDetailsInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public OrderDetails execute(
            GetOrderDetailsQuery query, ActorContext actor) {
        Objects.requireNonNull(query, "query");
        Objects.requireNonNull(actor, "actor");

        if (!actor.has(Permission.ORDER_READ)) {
            throw new AccessDenied();
        }

        var order = orders.findByIdInTenant(
                        query.orderId(), actor.tenantId())
                .orElseThrow(OrderNotFound::new);

        if (!order.tenantId().equals(actor.tenantId())) {
            // Fail closed nếu adapter trả dữ liệu ngoài tenant đã yêu cầu.
            throw new TenantIsolationViolation();
        }

        if (!order.isOwnedBy(actor.actorId())
                && !actor.has(Permission.ORDER_READ_ANY)) {
            // Che giấu việc đơn tồn tại ngoài phạm vi actor được xem.
            throw new OrderNotFound();
        }

        return new OrderDetails(
                order.id(), order.totalVnd());
    }
}
```

Ở ví dụ này:

- `ORDER_READ` cho phép dùng chức năng đọc đơn.
- `ORDER_READ_ANY` cho phép đọc đơn của người khác **trong cùng tenant**.
- `findByIdInTenant` bắt buộc truy vấn theo tenant của actor.
- Đơn không tồn tại và đơn thuộc người khác trả cùng `OrderNotFound` để hạn chế dò tìm tài nguyên.

`ORDER_READ_ANY` **không bỏ qua tenant filter**. Quyền hỗ trợ toàn tenant và quyền quản trị xuyên tenant là hai phạm vi khác nhau. Nếu có thao tác quản trị toàn hệ thống, hãy thiết kế use case đặc quyền riêng, yêu cầu lý do/ủy quyền rõ ràng, audit đầy đủ và một cơ chế chọn tenant đã được xác minh.

`TenantIsolationViolation` biểu thị adapter đã vi phạm hợp đồng bảo mật; hãy xử lý như lỗi nội bộ, phát cảnh báo và không trả chi tiết tenant/resource ra client.

## 7. Tenant isolation phải được thực thi ở persistence boundary

Chỉ kiểm tra tenant trong controller là chưa đủ: một adapter khác hoặc một use case mới có thể quên lọc. Output port làm tenant scope trở thành một phần bắt buộc của hợp đồng:

```sql
SELECT id, tenant_id, owner_id, total_vnd
FROM orders
WHERE id = ?
  AND tenant_id = ?;
```

JDBC adapter nhận `TenantId` tường minh:

```java
// example/adapter/jdbc/JdbcOrderReader.java — phần truy vấn
String sql = """
        SELECT id, tenant_id, owner_id, total_vnd
        FROM orders
        WHERE id = ? AND tenant_id = ?
        """;
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(sql)) {
    statement.setString(1, orderId);
    statement.setString(2, tenantId.value());
    try (var rows = statement.executeQuery()) {
        if (!rows.next()) return Optional.empty();
        return Optional.of(mapOrder(rows));
    }
}
```

Không tạo SQL bằng nối chuỗi từ tenant ID hoặc order ID; dùng prepared statement. Cần kiểm tra mọi query path: tìm theo ID, danh sách, đếm, cập nhật, xóa, export, batch và cache key đều phải giữ tenant scope.

### 7.1. Cập nhật và xóa cũng cần tenant predicate

```sql
UPDATE orders
SET status = ?
WHERE id = ?
  AND tenant_id = ?;
```

Kiểm tra số row bị tác động. Nếu bằng 0, use case có thể trả kết quả không tìm thấy/không thuộc phạm vi theo hợp đồng; không thực hiện một lần `SELECT` không giới hạn tenant chỉ để phân biệt, nếu điều đó làm lộ sự tồn tại của tài nguyên.

### 7.2. Phòng vệ nhiều lớp

- **Application:** yêu cầu `TenantId` trong port, kiểm tra quyền và ownership.
- **Persistence adapter:** luôn thêm tenant predicate vào truy vấn.
- **Database:** nếu phù hợp, dùng row-level security (RLS), schema/database riêng hoặc policy khác làm lớp bảo vệ bổ sung.
- **Test:** thử truy cập chéo tenant cho read/update/delete và các đường truy vấn phụ.

RLS không thay thế authorization ở application; application vẫn phải bảo vệ hành động. Ngược lại, application filter không thay thế cấu hình RLS chính xác. Nếu dùng connection pool với session-level tenant setting, phải reset context an toàn trước khi trả connection về pool để tránh request sau thừa hưởng tenant trước.

## 8. Actor context cho background jobs và service accounts

Không phải request nào cũng có người dùng tương tác. Message consumer, scheduled job hoặc service-to-service call vẫn cần actor và tenant có ý nghĩa.

| Nguồn gọi | Actor | Tenant |
| --- | --- | --- |
| Người dùng qua REST | ID người dùng đã xác thực | Tenant đang được chọn và đã xác minh |
| GraphQL resolver | Cùng identity đã xác thực | Tenant trong security context đáng tin |
| CLI vận hành | Operator/service account | Tenant được cấp quyền rõ |
| Scheduled job | Service actor có danh tính riêng | Tenant của từng lần xử lý |
| Message consumer | Producer/initiator được xác minh hoặc service actor | Tenant nằm trong message đã xác thực/được đối chiếu |

Không đặt một `SYSTEM` actor có quyền vô hạn rồi dùng cho mọi job. Cấp capability tối thiểu cho service account; với job xử lý nhiều tenant, lặp theo danh sách tenant được cấp quyền và tạo context riêng cho từng lần xử lý.

```java
// example/bootstrap/BillingJobActorContexts.java
package example.bootstrap;

import example.application.ActorContext;
import example.application.Permission;
import example.domain.ActorId;
import example.domain.TenantId;
import java.util.Set;

public final class BillingJobActorContexts {
    private BillingJobActorContexts() {}

    public static ActorContext billingJob(TenantId tenantId) {
        return new ActorContext(
                new ActorId("service:billing-job"),
                tenantId,
                Set.of(Permission.ORDER_READ));
    }
}
```

Factory minh họa một context service có quyền đọc đơn trong **một tenant cụ thể**. Trong hệ thống thực, quyền tạo system context nên được giới hạn ở bootstrap/worker orchestration hoặc một module cấp quyền chuyên biệt; không để API công khai cho client chọn actor service.

### 8.1. Truyền context qua async boundary

`ThreadLocal` hoặc `SecurityContextHolder` có thể hữu ích trong adapter framework, nhưng không phải hợp đồng an toàn để truyền actor qua executor, message queue hoặc coroutine. Context có thể mất hoặc rò sang thread/request khác.

Với công việc bất đồng bộ:

1. Tạo một message/command có actor ID, tenant ID và correlation ID cần thiết.
2. Xác minh nguồn phát và tính toàn vẹn message; không tin tenant field chỉ vì nó nằm trong payload.
3. Tạo `ActorContext` mới theo quyền của consumer/service account và dữ liệu đã được xác minh.
4. Audit actor gốc và actor thực thi nếu hai bên khác nhau.

Không truyền access token gốc vào message/log nếu không có yêu cầu bảo mật được đánh giá riêng.

## 9. Audit và nguyên tắc tối thiểu quyền

Actor/tenant trong application context giúp ghi lại ai đã thực hiện thao tác:

```java
// example/application/AuditEntry.java
package example.application;

import example.domain.ActorId;
import example.domain.TenantId;
import java.time.Instant;

public record AuditEntry(
        ActorId actorId,
        TenantId tenantId,
        String action,
        String resourceId,
        Instant occurredAt,
        String correlationId) {}
```

Audit port có thể được use case gọi sau một hành động quan trọng; adapter gửi event vào hệ thống audit. Audit record nên lưu actor, tenant, action, resource và thời điểm cần thiết, **không lưu bearer token, password hoặc toàn bộ claims**. Nếu audit là yêu cầu bắt buộc cùng transaction với business change, cần thiết kế outbox/transaction thay vì best-effort log.

Các nguyên tắc cần giữ:

- **Least privilege:** mỗi actor/service chỉ có quyền tối thiểu cho nhiệm vụ.
- **Deny by default:** thiếu context, tenant hoặc permission thì từ chối.
- **Explicit scope:** tenant luôn được truyền rõ cho thao tác tenant-scoped.
- **No confused deputy:** service có quyền rộng không được thực hiện hành động theo tenant do client tùy ý chỉ định.
- **Auditable elevation:** thao tác đặc quyền cần lý do, danh tính người phê duyệt và audit.

## 10. Kiểm thử actor, permission và tenant isolation

### 10.1. Test use case: owner, auditor và actor không có quyền

```java
// example/application/GetOrderDetailsInteractorTest.java — JUnit 5
package example.application;

import example.domain.ActorId;
import example.domain.Order;
import example.domain.TenantId;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderDetailsInteractorTest {
    private final TenantId tenant = new TenantId("T-9");
    private final ActorId owner = new ActorId("U-17");
    private final Order order = new Order(
            "O-42", tenant, owner, 250_000L);

    @Test
    void ownerCanReadOwnOrder() {
        OrderReader reader = (id, tenantId) ->
                tenant.equals(tenantId) ? Optional.of(order) : Optional.empty();
        var useCase = new GetOrderDetailsInteractor(reader);
        var actor = new ActorContext(
                owner, tenant, Set.of(Permission.ORDER_READ));

        var result = useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor);

        assertEquals("O-42", result.orderId());
        assertEquals(250_000L, result.totalVnd());
    }

    @Test
    void auditorCanReadAnotherOwnersOrderInSameTenant() {
        OrderReader reader = (id, tenantId) ->
                tenant.equals(tenantId) ? Optional.of(order) : Optional.empty();
        var useCase = new GetOrderDetailsInteractor(reader);
        var auditor = new ActorContext(
                new ActorId("U-20"), tenant,
                Set.of(Permission.ORDER_READ, Permission.ORDER_READ_ANY));

        assertEquals("O-42", useCase.execute(
                new GetOrderDetailsQuery("O-42"), auditor).orderId());
    }

    @Test
    void actorWithoutReadPermissionIsRejectedBeforeStorageAccess() {
        OrderReader reader = (id, tenantId) -> {
            throw new AssertionError("Không được truy vấn storage");
        };
        var useCase = new GetOrderDetailsInteractor(reader);
        var actor = new ActorContext(
                owner, tenant, Set.of(Permission.ORDER_UPDATE));

        assertThrows(AccessDenied.class, () -> useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor));
    }

    @Test
    void anotherTenantCannotReadTheOrder() {
        TenantId otherTenant = new TenantId("T-10");
        OrderReader reader = (id, tenantId) ->
                tenant.equals(tenantId) ? Optional.of(order) : Optional.empty();
        var useCase = new GetOrderDetailsInteractor(reader);
        var actor = new ActorContext(
                owner, otherTenant, Set.of(Permission.ORDER_READ));

        assertThrows(OrderNotFound.class, () -> useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor));
    }

    @Test
    void failsClosedIfAdapterReturnsOrderFromDifferentTenant() {
        TenantId otherTenant = new TenantId("T-10");
        OrderReader brokenReader = (id, tenantId) -> Optional.of(order);
        var useCase = new GetOrderDetailsInteractor(brokenReader);
        var actor = new ActorContext(
                owner, otherTenant, Set.of(Permission.ORDER_READ));

        assertThrows(TenantIsolationViolation.class, () -> useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor));
    }
}
```

Các test xác nhận permission được kiểm tra trước storage, owner đọc được đơn, auditor đọc được trong tenant, actor ở tenant khác không đọc được và use case fail-closed nếu adapter trả nhầm tenant. Test dùng fake reader để xác minh application policy; nó chưa chứng minh SQL production luôn có tenant predicate.

### 10.2. Test ActorContext bất biến

```java
// example/application/ActorContextTest.java — JUnit 5
package example.application;

import example.domain.ActorId;
import example.domain.TenantId;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ActorContextTest {
    @Test
    void copiesPermissionSetAtConstruction() {
        Set<Permission> mutable =
                new HashSet<>(Set.of(Permission.ORDER_READ));
        var context = new ActorContext(
                new ActorId("U-1"),
                new TenantId("T-1"),
                mutable);

        mutable.add(Permission.ORDER_READ_ANY);

        assertFalse(context.has(Permission.ORDER_READ_ANY));
        assertThrows(UnsupportedOperationException.class,
                () -> context.permissions().add(Permission.ORDER_UPDATE));
    }
}
```

### 10.3. Test identity mapper

Test mapper cần xác nhận:

- Authentication null/chưa xác thực bị từ chối.
- Thiếu `sub` hoặc tenant claim không tạo context hợp lệ.
- Role không được ánh xạ không tự sinh permission.
- Role được phép ánh xạ thành đúng capability.
- Mapper không lấy actor/tenant từ request body hoặc query parameter.

Ngoài unit test mapper, cần integration test xác nhận token validation thật: signature, issuer, audience, expiry, key rotation và authority conversion. Một test chỉ tạo `JwtAuthenticationToken` thủ công **không chứng minh** resource server đã xác minh token ngoài đời.

### 10.4. Integration test tenant isolation

Với persistence adapter, hãy tạo ít nhất hai tenant có dữ liệu trùng mã resource nếu schema cho phép hoặc dữ liệu tương đương:

1. Ghi đơn `O-42` cho tenant `T-9`.
2. Gọi `findByIdInTenant("O-42", T-10)` và xác nhận không trả đơn của `T-9`.
3. Thử update/delete với tenant sai và xác nhận không có row nào bị tác động.
4. Nếu dùng RLS, chạy test qua connection pool/transaction thật và xác nhận session tenant được reset giữa hai request.

Unit test application và integration test persistence bảo vệ hai lớp khác nhau; cần cả hai cho hệ thống đa tenant nhạy cảm.

## 11. Lỗi thiết kế thường gặp

| Phản mẫu | Rủi ro | Cách sửa |
| --- | --- | --- |
| Lấy tenant từ header client rồi tin trực tiếp | User tự chuyển sang tenant khác | Xác minh membership và tạo context từ identity đáng tin |
| Đưa `Authentication`/`Jwt` vào use case | Application phụ thuộc framework/token format | Map sang `ActorContext` ở inbound adapter |
| Chỉ kiểm tra role ở controller | Kênh khác bỏ sót authorization | Use case kiểm tra permission và resource policy |
| Query theo ID nhưng quên tenant | ID đoán được có thể đọc chéo tenant | Bắt buộc tenant trong output port và mọi SQL |
| Dùng role identity provider khắp domain | Domain bị khóa vào nhà cung cấp | Map role thành permission theo ngôn ngữ application |
| Dùng `ThreadLocal` làm context duy nhất | Mất hoặc rò context qua async/thread pool | Truyền context tường minh qua command/message |
| `ADMIN` bỏ qua mọi tenant filter | Quyền quá rộng, khó audit | Use case đặc quyền riêng, scope được xác minh và audit |
| Cho client gửi `actorId`/`permissions` | Giả mạo danh tính/quyền | Lấy từ authentication đã xác minh |
| Dùng cache key chỉ có resource ID | Có thể trả dữ liệu tenant khác | Bao gồm tenant và các chiều authorization liên quan trong cache key |

## 12. Checklist trước khi phát hành

1. Actor ID đến từ identity đã xác thực và được ánh xạ đúng actor nội bộ?
2. Tenant ID được chọn/ủy quyền hợp lệ cho actor, không chỉ lấy từ client?
3. Context chỉ chứa dữ liệu application thực sự cần và không chứa secret/token?
4. Role bên ngoài đã được chuyển thành permission có ngữ nghĩa ổn định?
5. Use case kiểm tra capability và ownership/resource policy?
6. Mọi port truy cập dữ liệu tenant-scoped đều nhận tenant tường minh?
7. Read, list, update, delete, export, cache và background jobs đều giữ tenant scope?
8. Quyền cross-tenant có use case đặc quyền và audit riêng?
9. Async message xác minh actor/tenant và không dựa vào ThreadLocal?
10. Test cover permission thiếu, owner khác, tenant khác, mapper và database isolation?

## 13. Bài tập tự đánh giá

**Bài tập A — Mô hình hóa context.** Một user có thể thuộc ba tenant nhưng mỗi request chỉ thao tác trong một tenant. Hãy thiết kế `ActorContext` và chỉ ra nơi xác minh tenant được chọn.

*Gợi ý:* Context mang actor ID và tenant đang hoạt động; adapter xác minh membership/tenant selection từ credential hoặc directory đáng tin. Không cho request body tự cấp quyền.

**Bài tập B — Role hay permission?** Identity provider có role `finance-admin`. Use case cần biết actor được xem đơn trong tenant hay được xem mọi đơn.

*Gợi ý:* Map role thành capability rõ như `ORDER_READ` và `ORDER_READ_ANY`; giữ giới hạn tenant riêng.

**Bài tập C — Job chạy nhiều tenant.** Scheduled job đối soát hóa đơn cho 200 tenant.

*Gợi ý:* Dùng service actor quyền tối thiểu, tạo context riêng từng tenant, query có tenant predicate, audit từng phạm vi và không dùng một context tenant rỗng có quyền toàn cục.

**Bài tập D — Ngăn truy cập chéo tenant.** Viết test cho truy vấn đọc và update với tenant sai.

*Gợi ý:* Kiểm tra application truyền đúng `TenantId`; integration test xác nhận SQL `WHERE id = ? AND tenant_id = ?` và số row update bằng 0.

## 14. Ghi nhớ

**Actor, permission và tenant là dữ liệu ứng dụng cần biết khi chúng ảnh hưởng đến hành động hoặc phạm vi tài nguyên.** Security adapter xác minh credential và ánh xạ identity provider thành context bất biến; use case kiểm tra permission và ownership; output port buộc tenant scope xuất hiện trong hợp đồng truy cập dữ liệu.

Không để token, framework security type, role bên ngoài hay tenant do client tự khai báo đi thẳng vào domain. Truyền context tường minh qua cả synchronous và asynchronous boundary, áp dụng least privilege, audit hành động đặc quyền và kiểm thử tenant isolation ở cả application lẫn database adapter. Như vậy, bảo mật được thực thi tại các ranh giới có trách nhiệm rõ ràng mà không làm lõi phụ thuộc framework xác thực.
