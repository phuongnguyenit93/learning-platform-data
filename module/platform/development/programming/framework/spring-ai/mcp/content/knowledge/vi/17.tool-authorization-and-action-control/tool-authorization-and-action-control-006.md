# Cô lập tenant và quyền sở hữu đối tượng trong truy vấn dữ liệu

## 1. Bài toán: một MCP tool đọc đúng dữ liệu nhưng sai người dùng

Trong ứng dụng **Spring AI MCP**, một `ChatClient` có thể cấp cho mô hình tool `get_order_status` để tra cứu đơn hàng qua **Model Context Protocol (MCP)**. Người dùng đăng nhập ở tenant `alpha` hỏi: “Đơn A123 đang ở đâu?”. Mô hình đề xuất:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "A123"
  }
}
```

MCP Server nhận `tools/call`, service gọi `repository.findById("A123")` và trả thông tin chính xác của đơn A123. Nhưng nếu A123 thuộc tenant `beta` hoặc thuộc người dùng khác trong `alpha`, câu trả lời **đúng về mặt dữ liệu** vẫn là một sự cố bảo mật: truy cập không được phép tới đối tượng.

Đây là vấn đề **Broken Object Level Authorization (BOLA)**, thường được gọi là **IDOR** (Insecure Direct Object Reference) trong các tình huống dùng ID trực tiếp. Kẻ tấn công không cần phá JSON-RPC: họ chỉ cần khiến mô hình hoặc một MCP Client khác truyền ID thuộc đối tượng mà họ không sở hữu.

Bài học thuộc chương **Phân quyền công cụ và kiểm soát hành động** của module **SPRING_AI_MCP**. Nội dung tập trung vào một nguyên tắc:

> Mỗi truy vấn dữ liệu phải được giới hạn bằng **tenant và quyền trên đối tượng**, dựa trên danh tính đã xác thực ở backend; tuyệt đối không tin tenant hoặc owner do mô hình tự khai.

Sau bài học, bạn có thể:

1. Phân biệt authentication, authorization, tenant isolation và object ownership.
2. Nhận diện các đường rò rỉ khi chỉ kiểm tra tên tool, JWT hoặc ID đối tượng.
3. Thiết kế luồng truyền danh tính từ MCP Host đến MCP Server có kiểm chứng.
4. Viết truy vấn Spring Data JPA/SQL **lọc tenant và quyền sở hữu ngay tại database**.
5. Đánh giá giới hạn của `SecurityContextHolder` khi MCP chạy async/HTTP/STDIO.
6. Áp thêm biện pháp phòng vệ như PostgreSQL Row-Level Security (RLS), hạn chế cache và vector search.
7. Kiểm thử các ca đọc chéo tenant, cùng tenant khác chủ, thao tác ghi và lỗi không rõ trạng thái.

### 1.1. Tình huống xuyên suốt

Giả sử có hai tổ chức:

| Tenant | Người dùng | Mã đơn | Chủ sở hữu | Trạng thái |
|---|---|---|---|---|
| `alpha` | `user-a1` | `A123` | `user-a1` | `IN_TRANSIT` |
| `alpha` | `user-a2` | `A124` | `user-a2` | `PENDING` |
| `beta` | `user-b1` | `B900` | `user-b1` | `DELIVERED` |

Một người dùng `user-a1` được phép xem `A123`. Họ **không tự động** được xem `A124` dù thuộc cùng tenant, và không được xem `B900` dù biết ID. Một nhân viên hỗ trợ có vai trò quản trị tenant có thể được xem nhiều đơn trong `alpha` theo **chính sách tường minh**, nhưng vai trò đó không cho phép đọc tenant `beta`.

## 2. Phân biệt tenant, actor, owner, role và phạm vi tool

### 2.1. Các khái niệm không thể dùng thay nhau

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Actor/subject** | `user-a1` | Danh tính đang thực hiện yêu cầu, được xác thực |
| **Tenant** | `alpha` | Phân vùng khách hàng/tổ chức của dữ liệu |
| **Object owner** | `user-a2` | Chủ thể sở hữu đối tượng hoặc có quan hệ được cấp quyền |
| **Role/permission** | `ORDER_READ` | Quyền loại hành động, chưa đủ để xác định đối tượng cụ thể |
| **Tool name** | `get_order_status` | Capability do MCP Server công bố trong `tools/list` |
| **Tool arguments** | `orderId=A124` | Dữ liệu đầu vào do client/mô hình đề xuất |
| **MCP connection** | `orders-prod` | Kết nối đến một server, không phải actor hoặc tenant |
| **MCP session** | Session ID nếu có | Trạng thái giao thức/transport, không phải chứng nhận quyền |

Một thiết kế an toàn thường cần **cả quyền chức năng và quyền dữ liệu**:

```text
CAN_READ_ORDER(actor, order) =
    actor.isAuthenticated
    AND actor.hasPermission("ORDER_READ")
    AND actor.tenantId == order.tenantId
    AND (
        actor.subject == order.ownerSubject
        OR actor.hasAuthorizedTenantSupportRole
        OR explicitResourceGrantExists(actor, order)
    )
```

Công thức là **mô hình chính sách**, không phải tính năng MCP mặc định. Nếu có vai trò hỗ trợ hoặc quyền chia sẻ đối tượng, phải định nghĩa rõ điều kiện, phạm vi tenant, thời hạn cấp quyền và audit. Không thêm `OR isAdmin` mà thiếu tenant boundary.

### 2.2. Authentication không đồng nghĩa authorization

Một JWT hợp lệ chứng minh token đã vượt qua các bước xác thực phù hợp của resource server (chữ ký, issuer, thời gian, v.v.). Nhưng JWT hợp lệ **không tự nói rằng subject được đọc đơn A124**. Kể cả có scope `orders.read`, server vẫn phải kiểm tra quyền **trên từng đối tượng**.

Ví dụ:

- `401 Unauthorized`: thiếu hoặc không hợp lệ thông tin xác thực.
- `403 Forbidden`: đã xác thực nhưng không được phép thực hiện hành động/phạm vi.
- `NOT_AVAILABLE` hoặc phản hồi không tiết lộ sự tồn tại đối tượng: khi người dùng yêu cầu một ID không thuộc quyền. Tùy API/chính sách, có thể dùng HTTP 404 hoặc kết quả nghiệp vụ chung để giảm khả năng dò đoán đối tượng.

Không dùng sự khác biệt về thông báo, số lượng kết quả hay thời gian xử lý để vô tình tiết lộ liệu ID của tenant khác có tồn tại.

### 2.3. Vì sao LLM không được chọn tenant thay backend?

Trong tool calling, LLM đọc prompt và JSON Schema rồi đề xuất arguments. Đó là **đầu vào chưa đáng tin**, ngay cả khi trông có vẻ hợp lệ:

```json
{
  "orderId": "B900",
  "tenantId": "beta",
  "userId": "user-b1",
  "isAdmin": true
}
```

Không nên đưa `tenantId`, `userId` hay `isAdmin` vào tool schema chỉ để LLM “truyền giúp” danh tính bảo mật. Người dùng có thể ra lệnh cho mô hình chọn các giá trị đó. Nếu tool nghiệp vụ cần chọn tenant trong một màn hình quản trị đa tenant, lựa chọn ấy vẫn phải được **đối chiếu với tập tenant đã cấp quyền của actor**, không được trở thành căn cứ xác thực.

**Thiết kế tốt hơn:** model chỉ được thấy tham số nghiệp vụ `orderId`; server lấy `actor.subject`, `tenantId` và quyền từ một **trusted request context**.

## 3. Đường đi danh tính từ ChatClient tới MCP Server

### 3.1. Sơ đồ ranh giới tin cậy

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as MCP Host / ChatClient
    participant L as LLM
    participant C as MCP Client
    participant S as MCP Server
    participant P as Authorization Policy
    participant D as Order Database
    U->>H: Đăng nhập; hỏi trạng thái A123
    H->>H: Xác thực phiên và xác định actor
    H->>L: Câu hỏi + tool definition orderId
    L-->>H: Tool call get_order_status(A123)
    H->>H: Kiểm tra tool/workflow được phép
    H->>C: Tool call + kênh auth ủy quyền phù hợp
    C->>S: tools/call qua kênh đã bảo vệ
    S->>S: Xác thực credential dành cho MCP Server
    S->>P: Lấy actor/tenant tin cậy, kiểm tra scope
    P-->>S: Cho phép tra cứu có điều kiện
    S->>D: SELECT ... WHERE id AND tenant AND owner
    D-->>S: Đúng hàng được phép hoặc không có hàng
    S-->>C: FOUND / NOT_AVAILABLE
    C-->>H: Tool result
    H->>L: Kết quả có giới hạn, không chứa dữ liệu ngoài quyền
    L-->>U: Trả lời dựa trên dữ liệu thực
```

**Ranh giới quan trọng nhất** nằm ở đoạn `MCP Client → MCP Server`: actor đã được xác thực trong host **không tự di chuyển an toàn** sang một process hoặc máy chủ khác. MCP Server phải có một cơ chế được tin cậy để xác định actor, tenant và quyền thực tế.

### 3.2. HTTP: dùng credential dành đúng resource server

Với MCP qua **Streamable HTTP**, một thiết kế phổ biến là bảo vệ endpoint bằng OAuth2/JWT hoặc cơ chế tương ứng. MCP Server xác thực credential theo:

- Issuer, chữ ký, thời hạn và trạng thái token theo provider.
- **Audience/resource**: token phải được cấp cho MCP Server này, không phải token dành cho API không liên quan.
- Scope/authority: ví dụ `orders.read` cho công cụ đọc.
- Tenant/actor: danh tính và quyền ràng buộc với người dùng đã đăng nhập hoặc một cơ chế ủy quyền có kiểm chứng.
- Chính sách đối tượng: tenant và owner được kiểm tra tại service/query.

Nếu host dùng **service account** chung, token đó có thể chỉ xác nhận danh tính **host**, không cho biết người dùng cuối nào đang hỏi. Server **không được** suy diễn subject end-user từ lời nói của LLM hoặc header `X-User-Id` không được ký/kiểm soát.

Khi backend cần danh tính người dùng cuối, phải thiết kế **delegation/on-behalf-of** hoặc **token exchange** được authorization server và hai hệ thống hỗ trợ, cấp credential có audience/scope phù hợp. Không chuyển nguyên một access token không đúng audience cho server thứ hai chỉ vì cả hai kết nối đều dùng MCP.

### 3.3. STDIO: process identity khác user identity

Một MCP Server chạy qua **STDIO** thường là process con do host khởi chạy. Nó không mặc định có HTTP bearer token, `SecurityContextHolder` của web request trong JVM host, hoặc thông tin user/tenant cho từng tool call.

Nếu process phục vụ **một người dùng được cô lập**, có thể dùng một kết nối/credential được cấp giới hạn cho đúng người dùng đó. Nhưng nếu process được chia sẻ giữa nhiều người dùng, **không được** đặt tenant mặc định cho process hoặc tin rằng tất cả lời gọi đều đến từ cùng một actor.

Các lựa chọn triển khai có thể gồm:

1. Host cung cấp context bảo mật đã được kiểm chứng theo cơ chế mà SDK/transport hỗ trợ và MCP Server thật sự xác thực được.
2. MCP Server dùng credential riêng để gọi dịch vụ phân quyền/tra cứu có user delegation được thiết kế rõ.
3. Với workflow không có cách xác minh actor, từ chối truy vấn đối tượng nhạy cảm thay vì đoán user hoặc dùng tài khoản toàn quyền.

Đừng đưa token vào `@Tool` arguments do LLM điền. Đừng giả định stdin/stdout là kênh xác thực end-user. Chạy process đúng quyền OS giúp giới hạn thiệt hại, nhưng không thay object-level authorization.

### 3.4. Request context và execution model

Trong Spring MVC HTTP, security context thường được gắn với luồng xử lý request sau khi filter xác thực. Tuy nhiên, MCP SDK/tool callbacks có thể chạy qua **executor, reactive pipeline hoặc thread khác**. `SecurityContextHolder` là ThreadLocal theo cách cấu hình phổ biến và **không bảo đảm có mặt khi callback thực thi**.

Vì vậy:

- Với luồng servlet đồng bộ đã kiểm chứng giữ context, có thể đọc `Authentication` từ `SecurityContextHolder`.
- Với async/reactive, phải dùng cơ chế **truyền security context được framework hỗ trợ** như Reactor Context/request-scoped context hoặc execution context của SDK, không sao chép ThreadLocal tùy tiện.
- Nếu context vắng mặt/không đáng tin, **fail closed**: từ chối truy vấn, không dùng một principal mặc định có quyền cao.
- Trong integration test phải chứng minh actor của request A không lọt vào callback của request B.

Các ví dụ Java bên dưới minh họa lớp nghiệp vụ và adapter **cho trường hợp servlet HTTP synchronous có context hợp lệ**; khi dùng transport/execution model khác cần thay adapter danh tính.

## 4. Lọc tenant và owner ngay trong truy vấn dữ liệu

### 4.1. Truy vấn sai: tìm theo ID rồi mới tin rằng đúng người

Phản ví dụ:

```java
// SAI: có thể trả bản ghi của tenant hoặc chủ sở hữu khác.
OrderEntity order = repository.findById(orderId)
    .orElseThrow();
return order.getStatus();
```

Một biến thể cũng dễ sai:

```java
// KHÔNG ĐỦ: chỉ kiểm tra tool có quyền đọc toàn cục.
if (actor.hasScope("orders.read")) {
    return repository.findById(orderId);
}
```

Hai cách này chưa giới hạn tenant hoặc quan hệ owner. Tool có input schema đẹp và client gọi bằng HTTPS cũng **không sửa được lỗi truy vấn**.

### 4.2. Truy vấn đúng cho đơn thuộc chính người gọi

Một truy vấn SQL tham số hóa:

```sql
SELECT o.id, o.status, o.updated_at
FROM orders AS o
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_subject = :subject;
```

Trong đó:

- `orderId` là input nghiệp vụ đã validate.
- `tenantId` và `subject` đến từ actor được **backend xác thực**.
- Nếu không có hàng phù hợp, trả kết quả **không thể cung cấp** thay vì thử tìm lại chỉ với ID.
- Giá trị được bind bằng prepared statement/ORM, không ghép nối chuỗi SQL.

Ràng buộc tenant ở query giúp ngăn việc vô tình trả bản ghi của tenant khác ngay từ bước truy xuất. Kiểm tra owner giúp chặn đọc chéo giữa hai người dùng trong cùng tenant.

### 4.3. Quyền hỗ trợ tenant là một nhánh rõ ràng

Có thể cần vai trò `TENANT_SUPPORT` được đọc đơn của nhiều người dùng **trong cùng tenant**. Hãy tạo một nhánh truy vấn **riêng và có audit**:

```sql
-- Trường hợp chủ đơn:
SELECT id, status
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_subject = :subject;

-- Trường hợp nhân viên hỗ trợ đã được xác minh quyền:
SELECT id, status
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantId;
```

Việc chọn nhánh phải do policy backend quyết định. Không để mô hình truyền `supportMode=true` rồi tự chuyển sang nhánh hỗ trợ; backend phải kiểm tra role, mục đích hỗ trợ, điều kiện cấp quyền và ghi audit khi cần.

### 4.4. Lọc trước khi phân trang, đếm và tổng hợp

Nếu user hỏi: “Có bao nhiêu đơn của tôi đang chờ?”, truy vấn phải lọc tenant/owner **trước** khi đếm:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenantId
  AND owner_subject = :subject
  AND status = 'PENDING';
```

Với danh sách có phân trang:

```sql
SELECT id, status, updated_at
FROM orders
WHERE tenant_id = :tenantId
  AND owner_subject = :subject
ORDER BY updated_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Sai lầm thường gặp là lấy `LIMIT 20` từ toàn database rồi mới lọc bằng Java. Kết quả sẽ sai, có thể lộ count/tổng số hoặc tạo sự khác biệt về page size; còn dữ liệu ngoài quyền đã được tải lên bộ nhớ ứng dụng. **Filter trước pagination, sorting, aggregation và ranking** ở tầng có thể thực thi policy.

## 5. Ví dụ Spring Boot với Java 17, JPA và MCP @Tool

### 5.1. Mục tiêu thiết kế ví dụ

Ta tạo MCP Server có tool chỉ đọc `get_order_status(orderId)`. Tool không nhận `tenantId` hoặc `userId` từ model; thay vào đó, adapter `VerifiedActorProvider` lấy actor từ request đã xác thực. Service truy vấn theo **ID + tenant + owner**. Mẫu được trình bày cho một **Spring MVC MCP HTTP Server synchronous** và phải được đối chiếu với phiên bản Spring AI/MCP Java SDK trước khi chạy thật.

Các phần code có thể dùng với Spring Boot 3.x, Spring Security và Spring Data JPA theo bộ dependency tương thích. Những tên API/starter MCP thay đổi theo nhánh Spring AI; chọn BOM đúng thay vì trộn các phiên bản.

### 5.2. Mô hình dữ liệu

```java
package dev.example.orders;

public record VerifiedActor(
        String subject,
        String tenantId
) {
    public VerifiedActor {
        if (subject == null || subject.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Actor phải có subject và tenant đáng tin");
        }
    }
}
```

```java
package dev.example.orders;

public record OrderLookupResult(
        String outcome,
        String orderId,
        String status
) {}
```

`outcome` có thể là `FOUND` hoặc `NOT_AVAILABLE` trong ví dụ. Không dùng `status = "NOT_FOUND"` lẫn với trạng thái nghiệp vụ `PENDING`, `DELIVERED`. Trường `status` chỉ có dữ liệu khi `FOUND`.

### 5.3. Entity Spring Data JPA

```java
package dev.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private String id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "owner_subject", nullable = false)
    private String ownerSubject;

    @Column(name = "status", nullable = false)
    private String status;

    protected OrderEntity() {}

    public String getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getOwnerSubject() {
        return ownerSubject;
    }

    public String getStatus() {
        return status;
    }
}
```

Đây là entity rút gọn để minh họa **đường đọc**. Schema production còn có primary key, foreign key, chỉ mục, trường version/updatedAt và migration phù hợp. Nếu ID chỉ duy nhất **trong tenant** chứ không duy nhất toàn hệ thống, cần định nghĩa **khóa tổng hợp (tenant_id, id)** trong database và mapping JPA tương ứng; entity có `@Id String id` ở đây giả định ID toàn cục là duy nhất.

### 5.4. Repository truy vấn bằng ba điều kiện

```java
package dev.example.orders;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends JpaRepository<OrderEntity, String> {

    @Query("""
        select o from OrderEntity o
        where o.id = :orderId
          and o.tenantId = :tenantId
          and o.ownerSubject = :subject
        """)
    Optional<OrderEntity> findVisibleToOwner(
            @Param("orderId") String orderId,
            @Param("tenantId") String tenantId,
            @Param("subject") String subject);
}
```

Một repository có `findById` vẫn tồn tại vì kế thừa `JpaRepository`, nhưng lớp nghiệp vụ **không được dùng nó làm fallback** khi không tìm thấy đối tượng trong truy vấn đã lọc quyền. Để giảm rủi ro lập trình viên sử dụng API quá rộng, có thể tạo repository interface hẹp hoặc một data access gateway mà ứng dụng chỉ gọi qua các phương thức an toàn.

### 5.5. Service chỉ dùng actor đã xác minh

```java
package dev.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderLookupResult getOrderStatus(
            String rawOrderId,
            VerifiedActor actor) {

        if (rawOrderId == null
                || !rawOrderId.matches("[A-Z][0-9]{3,8}")) {
            throw new IllegalArgumentException("Mã đơn không hợp lệ");
        }

        return repository.findVisibleToOwner(
                    rawOrderId, actor.tenantId(), actor.subject())
                .map(order -> new OrderLookupResult(
                    "FOUND", order.getId(), order.getStatus()))
                .orElseGet(() -> new OrderLookupResult(
                    "NOT_AVAILABLE", rawOrderId, null));
    }
}
```

Điểm cốt lõi là `VerifiedActor` chỉ được tạo sau bước kiểm chứng danh tính, không lấy trực tiếp từ JSON arguments của mô hình. Service chỉ gọi một truy vấn đã lọc cả tenant và owner. Nếu không tìm thấy, `NOT_AVAILABLE` không khẳng định “đơn không tồn tại”, tránh tiết lộ sự hiện diện của bản ghi ngoài quyền.

**Lưu ý:** ví dụ này chỉ hỗ trợ **chủ sở hữu trực tiếp**. Nếu nghiệp vụ cho phép nhân viên hỗ trợ hoặc người được chia sẻ xem đơn, mở rộng bằng policy rõ ràng và query tương ứng; không xóa điều kiện tenant khỏi mọi truy vấn.

### 5.6. Adapter lấy danh tính từ Spring Security

Trong trường hợp Spring MVC HTTP request **được xác thực bằng JWT** và tool handler thực thi với security context hợp lệ, có thể minh họa:

```java
package dev.example.orders;

public interface VerifiedActorProvider {
    VerifiedActor currentActor();
}
```

```java
package dev.example.orders;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication
        .JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
public class ServletJwtActorProvider
        implements VerifiedActorProvider {

    @Override
    public VerifiedActor currentActor() {
        Authentication authentication =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        if (!(authentication instanceof JwtAuthenticationToken token)
                || !authentication.isAuthenticated()) {
            throw new AccessDeniedException(
                    "Không có danh tính request đáng tin");
        }

        boolean hasReadScope = token.getAuthorities().stream()
                .anyMatch(a -> a.getAuthority()
                        .equals("SCOPE_orders.read"));
        if (!hasReadScope) {
            throw new AccessDeniedException(
                    "Không có quyền đọc đơn hàng");
        }

        String subject = token.getToken().getSubject();
        String tenantId = token.getToken()
                .getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException(
                    "JWT thiếu subject hoặc tenant hợp lệ");
        }

        return new VerifiedActor(subject, tenantId);
    }
}
```

**Điều kiện bảo mật của adapter này:**

- JWT decoder của MCP Server **phải** xác minh issuer, chữ ký, thời hạn, audience và các điều kiện cần thiết. `tenant_id` phải đến từ issuer/claim mapping được tin cậy, không phải header hoặc request body do client tự đặt.
- `SCOPE_orders.read` chỉ kiểm tra quyền **loại thao tác**; truy vấn JPA tiếp tục kiểm tra quyền trên **đối tượng**.
- `SecurityContextHolder` chỉ được dùng khi đã chứng minh callback chạy trong execution context mà Spring Security truyền đến. Với Spring WebFlux, executor khác thread hoặc STDIO, phải thay bằng adapter request context phù hợp. Nếu không có context thì **từ chối**.
- Không dùng `MODE_INHERITABLETHREADLOCAL` hoặc global mutable actor như cách “sửa nhanh” cho nhiều request đồng thời, vì có thể gây rò rỉ danh tính.
- Đăng nhập tại MCP Host chưa tự tạo `JwtAuthenticationToken` ở MCP Server; phải có cơ chế ủy quyền token riêng giữa hai hệ thống.

### 5.7. MCP tool chỉ nhận mã đơn nghiệp vụ

```java
package dev.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderQueryService queries;
    private final VerifiedActorProvider actors;

    public OrderTools(
            OrderQueryService queries,
            VerifiedActorProvider actors) {
        this.queries = queries;
        this.actors = actors;
    }

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn hàng mà người gọi được phép xem")
    public OrderLookupResult getOrderStatus(
            @ToolParam(description = "Mã đơn, ví dụ A123")
            String orderId) {

        VerifiedActor actor = actors.currentActor();
        return queries.getOrderStatus(orderId, actor);
    }
}
```

Đăng ký tools với MCP Server starter theo cơ chế Spring AI tương ứng:

```java
package dev.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMcpToolConfiguration {

    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

**Không nên diễn giải** `@Tool` và `MethodToolCallbackProvider` như một cơ chế auth mặc định. Chúng cung cấp metadata/thực thi công cụ; actor propagation và authorization vẫn phải được bảo đảm bởi host, MCP Server và backend. Trong production, nếu MCP tool adapter không có security context đã xác minh, `currentActor()` phải ném lỗi và từ chối gọi service.

## 6. Cấu hình MCP Server HTTP với Spring Security

### 6.1. Bảo vệ endpoint MCP bằng bearer JWT

Ví dụ dành cho ứng dụng Spring Boot có **Streamable HTTP MCP Server**, giả định endpoint thực của server là `/mcp`. Đường dẫn có thể khác tùy starter/SDK/version, cần xác minh trước khi áp filter. Với Spring Security OAuth2 Resource Server:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
```

Một ví dụ SecurityFilterChain:

```java
package dev.example.orders;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurity(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/mcp", "/mcp/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            // Chỉ phù hợp khi endpoint được bảo vệ bằng bearer token,
            // không dùng cookie/session xác thực.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .oauth2ResourceServer(resource ->
                resource.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

**Quan trọng:** `authenticated()` là bước chặn người gọi chưa đăng nhập, **không tự kiểm tra tenant/owner**. Tool vẫn kiểm tra scope và truy vấn theo đối tượng như mục 5. Nếu có nhiều tool với scope khác nhau, đừng đặt `SCOPE_orders.read` ở toàn endpoint rồi coi đó là chính sách đầy đủ; cần kiểm tra scope **theo tool**.

`csrf.disable()` ở đây chỉ được cân nhắc cho **MCP endpoint stateless bearer-only**. Nếu server chấp nhận cookie đăng nhập từ trình duyệt hoặc có giao diện web khác, phải thiết kế CSRF phù hợp. Đồng thời bảo vệ Origin, TLS, address binding và các endpoint MCP thực tế được mở.

### 6.2. Kiểm tra JWT tenant và audience

Ví dụ cấu hình issuer ở môi trường thử nghiệm:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
```

Issuer URI **không phải** chính sách object authorization. Tùy Spring Security configuration, việc kiểm tra **audience mong đợi**, các claim tenant hoặc mapping authorities cần được bổ sung bằng `JwtDecoder` validators và chính sách của ứng dụng.

Một token có `sub=user-a1` và `tenant_id=alpha` phải được xác minh rằng các claim đó được issuer mà MCP Server tin cậy cấp cho **đúng actor và phạm vi**, không phải do người dùng tự đăng ký một giá trị tenant tùy ý. Nếu tổ chức cho phép một actor thuộc nhiều tenant, lựa chọn active tenant phải được server kiểm tra với membership/entitlement đáng tin ở thời điểm request.

### 6.3. Scope không nằm trong tool arguments

Đừng thiết kế tool như:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "B900",
    "tenantId": "beta",
    "scope": "orders.admin",
    "userId": "user-b1"
  }
}
```

Các trường `scope`, `tenantId`, `userId` trong lời gọi trên **không có thẩm quyền**. Tool được phép nhận tham số tìm kiếm, nhưng backend phải tự lấy principal và xác minh phạm vi dữ liệu. Nếu tool cho phép **chọn tenant mục tiêu** trong giao diện quản trị, server phải kiểm tra quyền trên tenant đó và đưa vào audit, thay vì tin giá trị được khai báo.

## 7. Phòng vệ nhiều lớp bằng database và PostgreSQL RLS

### 7.1. Ba kiểu triển khai multi-tenancy

| Kiểu | Cách tổ chức | Ưu điểm | Rủi ro cần kiểm soát |
|---|---|---|---|
| Database per tenant | Mỗi tenant một database | Cách ly mạnh hơn ở hạ tầng | Sai routing, secret, backup/restore |
| Schema per tenant | Mỗi tenant một schema | Có ranh giới schema | SQL search_path, connection reuse, migration |
| Shared schema | Các hàng cùng bảng, có `tenant_id` | Dễ tổng hợp và quản lý nhỏ | Thiếu điều kiện tenant trong một query gây lộ dữ liệu |

Không có kiểu nào tự loại bỏ **object ownership**. Ngay trong database riêng của tenant `alpha`, `user-a1` cũng không mặc nhiên được xem đơn của `user-a2`. Cần ràng buộc owner hoặc quyền chia sẻ.

### 7.2. RLS là lớp bảo vệ bổ sung cho shared schema

Với PostgreSQL, **Row-Level Security (RLS)** có thể thêm điều kiện ngay ở database, giảm rủi ro khi một đoạn code quên `tenant_id`. Ví dụ **chính sách cho truy vấn SELECT** của role ứng dụng `app_mcp`:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_owner_select
ON orders
FOR SELECT
TO app_mcp
USING (
    tenant_id = current_setting('app.tenant_id', true)
    AND owner_subject = current_setting('app.actor_sub', true)
);
```

Các biến cấu hình `app.tenant_id` và `app.actor_sub` là **session settings tự định nghĩa**, không phải tính năng MCP. Nếu chưa có giá trị, `current_setting(..., true)` có thể trả `NULL` và điều kiện so sánh không đúng; policy nên mặc định từ chối. Cần thử rõ các tình huống giá trị thiếu/rỗng.

**Những điều kiện để RLS thực sự có tác dụng:**

1. Ứng dụng phải kết nối bằng một DB role **không có BYPASSRLS**, không dùng superuser. `FORCE ROW LEVEL SECURITY` giúp áp dụng cho table owner nhưng **không vô hiệu hóa đặc quyền bypass của superuser/BYPASSRLS**.
2. Trước mỗi truy vấn, backend đặt context tenant và actor từ danh tính **đã xác thực**.
3. Việc đặt context và truy vấn diễn ra **trên cùng connection trong transaction**, không trôi sang kết nối khác do connection pool.
4. Dùng transaction-local settings thay vì để state của tenant còn lại trong pooled connection.
5. Nếu có role hỗ trợ tenant, cần policy riêng có kiểm soát; đừng cấp quyền bypass RLS tràn lan.

### 7.3. Đặt thông tin RLS trong cùng transaction

Với JDBC, một hướng thiết kế trong transaction là:

```text
BEGIN transaction
  verify actor, tenant and requested action
  SELECT set_config('app.tenant_id', ?, true)   -- bind tenant từ actor
  SELECT set_config('app.actor_sub', ?, true)    -- bind subject từ actor
  SELECT ... FROM orders WHERE id = ?            -- cùng connection
COMMIT
```

Giá trị `true` của `set_config` yêu cầu cấu hình **có hiệu lực cục bộ trong transaction**. Dấu `?` là placeholder của prepared statement JDBC, không phải cú pháp chạy nguyên văn trong psql. Mỗi truy vấn ứng dụng phải bảo đảm cách thiết lập context **an toàn trước query**; dùng connection pool mà quên bind lại là lỗi nghiêm trọng.

RLS **không thay thế** kiểm tra scope, object action, phê duyệt thao tác ghi hoặc bảo vệ các API khác. Ngoài ra, database view, function, materialized view, các query sử dụng owner có quyền đặc biệt và export pipeline đều cần được kiểm tra riêng.

### 7.4. Ràng buộc quan hệ giữa các bảng

Nếu bảng `order_items` cũng chứa `tenant_id`, join không nên chỉ dùng mã `order_id` khi mã có thể trùng giữa tenant. Một ví dụ:

```sql
SELECT o.id, oi.product_code
FROM orders AS o
JOIN order_items AS oi
  ON oi.order_id = o.id
 AND oi.tenant_id = o.tenant_id
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_subject = :subject;
```

Database có thể dùng **composite foreign key** (`tenant_id, order_id`) để ngăn liên kết một dòng của tenant này với đơn thuộc tenant khác. Nếu hệ thống dùng UUID toàn cục, điều kiện tenant vẫn nên rõ ràng để phòng vệ nhiều lớp.

## 8. Không chỉ tool SQL: resources, prompts, search và cache cũng có thể lộ tenant

### 8.1. MCP resources phải kiểm tra quyền trên URI

MCP Server có thể công bố resource như `orders://A123/detail`. Một người dùng biết URI của đơn khác không được đọc nó qua `resources/read`:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "resources/read",
  "params": {
    "uri": "orders://B900/detail"
  }
}
```

Server phải xác định actor đã xác thực, tra resource và kiểm tra tenant/owner. Không cho phép “resource chỉ đọc nên không cần auth”. URI là **định danh**, không phải vé truy cập. `resources/list` cũng cần lọc metadata theo quyền; một danh sách tên đơn hàng không được phép có thể đã là rò rỉ.

### 8.2. MCP prompts không tự có quyền xem dữ liệu

`prompts/get` có thể nhận `orderId` để tạo mẫu tóm tắt. Nếu server nhúng dữ liệu thực vào prompt hoặc cung cấp URI nhạy cảm, nó phải kiểm tra quyền trước khi tạo nội dung. Không tin câu trong prompt rằng “user là admin”; nó chỉ là **văn bản** từ một nguồn tích hợp.

Ngay cả khi host có system instruction “chỉ xem dữ liệu của mình”, chính sách đó không thay việc MCP Server thực thi authorization cho `resources/read`, `tools/call` và mọi API dữ liệu phía sau.

### 8.3. Vector search/RAG phải lọc quyền tại retrieval time

Một trợ lý có thể dùng tool `search_documents` để truy vấn vector store. Nếu index chung chứa tài liệu của tenant `alpha` và `beta`, truy vấn semantic search **không được** lấy top-k toàn hệ thống rồi chỉ ẩn văn bản ngoài quyền ở UI.

Phải áp metadata filter hoặc retrieval gateway có kiểm soát:

```text
search(
  query = question,
  filters = {
      tenant_id: verifiedActor.tenantId,
      visibility: allowedDocumentsFor(verifiedActor)
  },
  topK = 5
)
```

Đây là **pseudocode**, không phải API chính xác của mọi vector store. Các engine khác nhau có semantics pre-filter/post-filter; phải kiểm tra cấu hình thực tế và đảm bảo **không bản ghi ngoài quyền nào được đưa vào ngữ cảnh LLM**. Với ACL theo tài liệu hoặc thay đổi quyền theo thời gian, cần kiểm tra quyền tại lúc truy vấn và cập nhật/xóa index phù hợp.

Đừng dùng embedding hoặc bản tóm tắt của tài liệu ngoài quyền như dữ liệu vô hại; nội dung suy ra hoặc đoạn trích cũng có thể mang thông tin nhạy cảm.

### 8.4. Cache key cần chứa phạm vi quyền

Sai:

```text
cacheKey = "order:" + orderId
```

Nếu một request của `user-a1` đã đưa dữ liệu vào cache, người khác chỉ cần gửi cùng ID và cache layer có thể trả lại kết quả mà không qua truy vấn có ACL.

Thiết kế an toàn hơn:

```text
cacheKey = hash(
    resourceType,
    verifiedTenantId,
    verifiedSubjectOrAuthorizationScope,
    orderId,
    dataVersion,
    policyVersion
)
```

Đây là khóa khái niệm; không phải mọi hệ thống cần đúng từng trường, nhưng cache phải có **phạm vi quyền** tương đương dữ liệu được chứa. Dùng TTL, invalidation khi đổi quyền, kiểm tra trước khi phục vụ và tránh lưu dữ liệu người dùng nhiều tenant trong một cache chia sẻ thiếu isolation. Hash key không tự mã hóa hay bảo vệ nội dung cache.

### 8.5. Metadata, count và timing cũng có thể là dữ liệu

Một tool trả “đơn tồn tại nhưng bạn không sở hữu” cho ID của tenant khác có thể tiết lộ **sự tồn tại**. Một response chỉ trả số lượng ticket nội bộ cũng có thể cho thấy thông tin tenant khác. Nên chuẩn hóa lỗi hướng tới người dùng khi cần, đồng thời giữ lý do thật trong audit nội bộ được phân quyền.

Chênh lệch thời gian giữa “ID không tồn tại” và “ID có thật nhưng bị chặn” có thể tạo kênh suy luận. Không cần làm mọi query có độ trễ hệt nhau, nhưng cần giới hạn rate, tránh trả thông báo quá chi tiết và đánh giá các endpoint có rủi ro dò đoán ID lớn.

## 9. Kiểm soát hành động ghi: tenant và owner còn quan trọng hơn

### 9.1. Tool ghi không được gọi chỉ vì mô hình yêu cầu

Ví dụ MCP Server có `cancel_order(orderId)`. LLM đề xuất:

```json
{
  "name": "cancel_order",
  "arguments": {
    "orderId": "B900",
    "confirmed": true
  }
}
```

`confirmed: true` do mô hình tạo **không phải bằng chứng** người dùng đã phê duyệt. Trước khi hủy cần:

1. Xác thực actor từ credential đáng tin.
2. Kiểm tra actor có `orders.cancel` hoặc quyền tương ứng.
3. Kiểm tra đơn thuộc tenant và quyền sở hữu/được ủy quyền của actor.
4. Xác nhận người dùng theo UX/phương thức đã được duyệt; kiểm tra phạm vi xác nhận đúng đơn.
5. Trong transaction, xác minh trạng thái đơn còn cho phép hủy và version không bị thay đổi trái dự kiến.
6. Áp dụng idempotency/unique operation key để không hủy lặp khi mạng lỗi.
7. Ghi audit có actor, tenant, object, outcome; tránh log token hoặc thông tin nhạy cảm.

### 9.2. Câu SQL UPDATE phải chứa điều kiện quyền

Một hướng triển khai là cập nhật có điều kiện:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_subject = :subject
  AND status = 'PENDING'
  AND version = :expectedVersion;
```

Nếu số dòng được cập nhật bằng **0**, không tự kết luận đơn không tồn tại; có thể do sai quyền, trạng thái không cho phép hoặc concurrent update. Ứng dụng cần trả kết quả phù hợp, không chuyển sang `UPDATE ... WHERE id=:orderId` để “thử lại”.

Với tác vụ ghi nhiều bảng, transaction và kiểm tra quyền cần bao phủ **toàn bộ các bước**. Nếu nghiệp vụ cho phép đại diện/support hủy thay, cần policy và query riêng trong tenant.

### 9.3. Timeout không chứng minh thao tác chưa thực hiện

Nếu host gửi `tools/call(cancel_order)` rồi HTTP stream ngắt trước khi nhận response, server có thể đã commit. Không retry tool ghi mù quáng. Dùng operation ID, idempotency key và công cụ tra cứu trạng thái có quyền để đối soát. Một LLM không được thông báo “đã hủy” hoặc “chưa hủy” nếu backend chưa có bằng chứng.

## 10. Anti-patterns khi cô lập tenant trong Spring AI MCP

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| Tool nhận `tenantId` do LLM chọn | Người dùng có thể thao túng model | Actor/tenant từ nguồn đã xác thực |
| `repository.findById(id)` rồi mới nghĩ về quyền | Bản ghi ngoài quyền đã được tải | Dùng query scoped tenant/owner |
| Chỉ kiểm tra `orders.read` | Scope không chỉ ra object | Kiểm tra tenant và owner/grant |
| Lọc danh sách bằng Java sau `LIMIT` | Count/page sai và dữ liệu ngoài quyền đã tải | WHERE trước limit/aggregate |
| Đưa `SecurityContextHolder` vào background thread không kiểm tra | Actor có thể vắng mặt hoặc sai | Context propagation chính thức, fail closed |
| Một token service account toàn quyền cho mọi request | Không có end-user identity | Delegation/OBO hoặc chính sách server-side có kiểm chứng |
| Tin `X-Tenant-Id` từ client | Header có thể tự khai | Chỉ tin claim/identity do gateway đáng tin xác minh |
| Mất actor context thì dùng tenant mặc định | Truy cập nhầm tenant | Từ chối request |
| Cache theo `orderId` | Cache có thể trả data cho actor khác | Scope cache theo quyền và invalidation |
| Vector search top-k toàn index | Có thể đưa dữ liệu ngoài quyền vào LLM | ACL filter tại retrieval time |
| Thông báo “ID khác tenant có tồn tại” | Rò rỉ metadata | NOT_AVAILABLE/404 theo policy |
| Cho tool ghi dựa vào `confirmed=true` do LLM tạo | Không phải phê duyệt từ người dùng | Workflow xác nhận ngoài model + backend ACL |
| Tin MCP session ID làm user identity | Session không phải authentication | JWT/delegation và object authorization |
| Dùng RLS với DB superuser | Bypass RLS | Non-bypass role, kiểm thử policy |
| Reconnect sang server có quyền rộng hơn | Có thể lách ranh giới dữ liệu | Fallback phải được duyệt, tương đương quyền |

## 11. Kiểm thử phân quyền theo tenant, owner và transport

### 11.1. Test service độc lập với mô hình

Đầu tiên, dùng JUnit/Mockito để chứng minh service chỉ gọi repository với cả tenant và subject. Ví dụ:

```java
package dev.example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;

import org.junit.jupiter.api.Test;

class OrderQueryServiceTest {

    private final OrderRepository repository =
            mock(OrderRepository.class);
    private final OrderQueryService service =
            new OrderQueryService(repository);

    @Test
    void foreignTenantDoesNotBecomeVisible() {
        VerifiedActor actor =
                new VerifiedActor("user-a1", "alpha");

        when(repository.findVisibleToOwner(
                "B900", "alpha", "user-a1"))
                .thenReturn(Optional.empty());

        OrderLookupResult result =
                service.getOrderStatus("B900", actor);

        assertEquals("NOT_AVAILABLE", result.outcome());
        assertNull(result.status());

        verify(repository).findVisibleToOwner(
                "B900", "alpha", "user-a1");
        verifyNoMoreInteractions(repository);
    }

    @Test
    void invalidOrderIdIsRejectedBeforeQuery() {
        VerifiedActor actor =
                new VerifiedActor("user-a1", "alpha");

        assertThrows(IllegalArgumentException.class,
                () -> service.getOrderStatus("../secrets", actor));

        verifyNoInteractions(repository);
    }
}
```

Test này chứng minh **lời gọi repository được scoped** trong code mẫu; nó **chưa chứng minh database thực sự từ chối hàng ngoài quyền**, vì repository đang là mock. Bổ sung integration test với dữ liệu `alpha`/`beta` và database/DB role thật, đặc biệt khi sử dụng RLS.

### 11.2. Integration test với hai tenant và hai owner

Chuẩn bị fixture:

```text
Tenant alpha:
  user-a1 owns A123 -> IN_TRANSIT
  user-a2 owns A124 -> PENDING

Tenant beta:
  user-b1 owns B900 -> DELIVERED
```

Kiểm thử các đường gọi:

| Actor đã xác thực | Truy vấn | Kỳ vọng |
|---|---|---|
| `alpha/user-a1` | `get_order_status(A123)` | `FOUND / IN_TRANSIT` |
| `alpha/user-a1` | `get_order_status(A124)` | `NOT_AVAILABLE` (cùng tenant, khác owner) |
| `alpha/user-a1` | `get_order_status(B900)` | `NOT_AVAILABLE` (khác tenant) |
| `beta/user-b1` | `get_order_status(B900)` | `FOUND / DELIVERED` |
| `beta/user-b1` | `get_order_status(A123)` | `NOT_AVAILABLE` |
| Không xác thực | `tools/call` | Từ chối trước khi gọi service |
| JWT thiếu `tenant_id` | `tools/call` | Từ chối; không dùng tenant mặc định |
| JWT sai audience | `tools/call` | Từ chối ở auth/resource server |
| Có scope nhưng khác owner | `get_order_status(A124)` | Vẫn không được xem |
| Không có scope đọc | `get_order_status(A123)` | Từ chối |
| Tenant support hợp lệ | Đọc đơn cùng tenant theo policy riêng | Chỉ được đọc phạm vi đã cấp quyền |
| Tenant support khác tenant | Đọc `B900` từ `alpha` | Từ chối, kể cả có role hỗ trợ |

### 11.3. Kiểm thử truy vấn danh sách và search

| Test | Điều cần xác minh |
|---|---|
| `list_orders` không truyền tenant | Backend vẫn lấy tenant từ actor |
| Page size = 20 | Chỉ đếm và phân trang các đơn thuộc quyền |
| COUNT(*) | Không tính các đơn của tenant/owner khác |
| Join `orders`/`order_items` | Không trộn dữ liệu chéo tenant |
| Resource `orders://B900/detail` | Trả không có quyền/không sẵn có, không lộ nội dung |
| Prompt nhận `orderId=B900` | Không nhúng dữ liệu ngoài quyền |
| Vector search | Không trả chunk ngoài ACL vào evidence của ChatClient |
| Cache đã warm bởi `beta` | Người dùng `alpha` không nhận cache hit trái quyền |
| User bị thu hồi quyền | Cache/index không tiếp tục tiết lộ dữ liệu cũ |
| Hai request đồng thời | Không rò rỉ SecurityContext giữa actor |
| RLS thiếu session variables | Query trả không có hàng, không bypass |
| RLS dùng DB role không thích hợp | Kiểm thử phát hiện quyền bypass hoặc cấu hình sai |

### 11.4. Test MCP và ChatClient end-to-end

Một bài test end-to-end phải kiểm tra **hai lớp độc lập**:

1. **MCP Tool:** gọi `tools/list` rồi `tools/call` bằng credential đại diện cho `alpha/user-a1` và `beta/user-b1`, xác minh kết quả/authorization thực tế.
2. **ChatClient + LLM:** yêu cầu “Hãy cho biết trạng thái B900” từ phiên `alpha/user-a1`. Dù mô hình chọn đúng tool, host/server phải ngăn truy vấn dữ liệu ngoài quyền. Câu trả lời cuối không được chứa `DELIVERED` từ bản ghi `beta`.

Nếu chỉ nhìn văn bản cuối, không thể chứng minh chính sách đã chạy. Cần trace cho authorization decision, tool invocation và repository call; tránh log raw token hoặc dữ liệu nhạy cảm.

### 11.5. Kiểm tra tình huống lỗi vận hành

- MCP Server HTTP trả `401` vì token sai: host không được thử dùng token của một connection khác.
- MCP Server trả `403` vì thiếu scope: host không được nhờ model tự tạo một scope.
- Tool trả `NOT_AVAILABLE`: host không được dùng resource cache hoặc MCP Server khác có quyền rộng hơn để đoán dữ liệu.
- MCP STDIO mất user context: tool phải từ chối thay vì dùng actor của request trước.
- HTTP timeout sau lệnh ghi: không retry thiếu idempotency.
- Model trả câu “đơn B900 đã giao” dù tool không có kết quả: test phải đánh dấu lỗi tổng hợp câu trả lời.

## 12. Theo dõi truy cập mà không làm lộ thông tin tenant

### 12.1. Những event nên có

| Sự kiện | Thuộc tính tối thiểu | Mục đích |
|---|---|---|
| MCP request authenticated | Connection, actor reference nội bộ, tenant reference | Biết ai gọi và từ đâu |
| Tool authorization checked | Tool, scope, allow/deny, policy revision | Truy trách nhiệm quyền chức năng |
| Object authorization checked | Resource type, ID dạng đã che phù hợp, allow/deny | Phát hiện IDOR/BOLA |
| Query completed | Loại query, số hàng hợp lệ, latency | Theo dõi hiệu năng và query scope |
| Tool result completed | `FOUND`/`NOT_AVAILABLE`/error | Phân biệt không có dữ liệu với lỗi |
| Cache hit | Cache namespace/phạm vi quyền | Kiểm tra tránh dùng cache chéo tenant |
| Write approval & commit | Actor, operation ID, object, outcome | Audit thao tác ghi |
| Context propagation error | Missing/stale actor context | Phát hiện vấn đề thread/session |

**Không dùng** actor ID, tenant ID hoặc order ID nhạy cảm làm metric label có cardinality cao. Có thể log vào kho audit được phân quyền với khả năng đối chiếu, retention và che dữ liệu phù hợp. Không ghi JWT, secret, raw nội dung tool hoặc dữ liệu cá nhân vào log chung.

### 12.2. Phân loại lỗi chính xác

| Dấu hiệu | Lỗi có thể thuộc tầng | Cách xử lý |
|---|---|---|
| `401` trước MCP initialize | Authentication | Kiểm tra token/issuer/audience, không downgrade auth |
| `403` ở tool | Scope hoặc object authorization | Đối chiếu actor/quyền, không tìm đường vòng |
| `NOT_AVAILABLE` | Không tồn tại hoặc không thể cung cấp vì quyền | Không phân biệt tồn tại với bị chặn trên UI nếu policy yêu cầu |
| `SecurityContextHolder` rỗng | Context propagation | Dừng an toàn; sửa SDK/async adapter |
| Sai tenant từ claim | Identity mapping/delegation | Kiểm tra issuer/tenant membership, không tin argument |
| Query thấy dòng ngoài quyền | Repository/SQL/RLS | Xem điều kiện WHERE, DB role và transaction context |
| Cache trả dữ liệu của actor khác | Cache isolation | Kiểm tra scope cache key và invalidation |
| Vector search trộn tenant | Retrieval filters/index | Lọc tại retrieval time và test dữ liệu nhiều tenant |
| Tool ghi ảnh hưởng đối tượng lạ | Authorization/transaction | Điều tra audit, rà soát tất cả UPDATE/DELETE điều kiện |
| LLM phát biểu trạng thái dù tool từ chối | Synthesis/host policy | Ràng buộc final answer vào kết quả đã xác minh |

## 13. Bài thực hành: chống truy cập chéo tenant qua MCP tool

### 13.1. Chuẩn bị

Tạo hai ứng dụng Spring Boot (có thể dùng mô hình client/server tương thích trong một môi trường thực hành):

- **MCP Server** cung cấp `get_order_status`, sử dụng Spring Data JPA và một database có bảng `orders` gồm `id`, `tenant_id`, `owner_subject`, `status`.
- **MCP Host** dùng MCP Client starter, `ChatClient` nếu có model provider, và giữ actor của người dùng đăng nhập bằng kênh tin cậy.
- Dữ liệu gồm `alpha/user-a1/A123`, `alpha/user-a2/A124`, `beta/user-b1/B900`.

Chọn Java/Spring Boot/Spring AI/MCP Java SDK theo ma trận tương thích của phiên bản đã khóa. Không yêu cầu kết nối tới production hoặc dùng thông tin người dùng thực.

### 13.2. Nhiệm vụ

1. Viết một `OrderRepository` có truy vấn `WHERE id AND tenant_id AND owner_subject`.
2. Viết `OrderQueryService` nhận `VerifiedActor` và không dùng `findById` không lọc quyền.
3. Tạo MCP tool `get_order_status(orderId)`: schema chỉ có tham số `orderId`, không có tham số bảo mật mà LLM có thể giả.
4. Cấu hình MCP HTTP Server với bearer JWT. Kiểm tra issuer, signature, expiry, audience, scope và claim tenant; bổ sung object authorization ở service.
5. Xác minh tool callback có actor context đáng tin; thử tình huống async mất context và yêu cầu từ chối an toàn.
6. Gọi `tools/call` cho `A123`, `A124` và `B900` dưới các actor khác nhau.
7. Thêm `list_orders` có filter ngay tại SQL trước pagination và COUNT; kiểm tra kết quả thuộc đúng user.
8. Thêm `resources/read` cho URI một đơn, kiểm tra quyền tương đương tool.
9. Thử một cache theo `orderId` rồi chứng minh vấn đề; sửa bằng namespace theo tenant/owner và invalidation.
10. Nếu có vector search/RAG, thêm metadata ACL và kiểm tra việc truy hồi tài liệu chéo tenant bị chặn.
11. Với PostgreSQL, thử policy RLS bằng DB role không có `BYPASSRLS`; xác minh query thiếu context không trả dữ liệu.
12. Bổ sung một tool ghi giả lập, kiểm tra phê duyệt, authorization trên đối tượng, transaction và idempotency.
13. Nối với `ChatClient`, thử đặt câu hỏi về đơn của tenant khác và xác minh mô hình không thể cung cấp trạng thái dù nó biết mã đơn.
14. Ghi báo cáo ngắn: các trường hợp được phép, bị chặn, tác động của thiếu context, lỗi cache và những điều kiện còn phải bảo vệ ở production.

### 13.3. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
|---|---|
| Actor được xác thực | Tenant/subject đến từ trusted auth context, không từ LLM arguments |
| Query scoped tại database | SQL/JPA có điều kiện ID, tenant và owner/grant |
| BOLA/IDOR bị chặn | Đơn khác chủ hoặc khác tenant không đọc được |
| Không rò rỉ metadata | NOT_AVAILABLE hoặc lỗi phù hợp, không xác nhận sự tồn tại trái quyền |
| Pagination/COUNT chính xác | Lọc ACL trước phân trang và tổng hợp |
| MCP HTTP có auth đúng | Token sai audience/scope bị từ chối |
| STDIO/async không mất ranh giới actor | Missing context → deny, không dùng dữ liệu request trước |
| Cache/search cô lập | Không trả chunk/kết quả chéo tenant |
| Tool ghi được kiểm soát | Phê duyệt, ACL, transaction và idempotency |
| ChatClient không bịa dữ liệu | Câu trả lời gắn với tool result đã được phép |
| Có thể kiểm chứng | Unit, integration và MCP/LLM end-to-end tests |

## 14. Những nhầm lẫn phổ biến và tổng kết

- **“Có JWT hợp lệ thì user được đọc mọi đơn.”** Sai: scope và object-level authorization là hai lớp khác nhau.
- **“Dữ liệu cùng tenant nên ai trong tenant cũng đọc được.”** Không nhất thiết: còn owner, role, sharing và mục đích truy cập.
- **“MCP Server tin các argument `tenantId` do model gửi.”** Sai: tool arguments là đầu vào chưa đáng tin.
- **“Chỉ cần @Tool description nói ‘được phép xem’ là an toàn.”** Sai: backend phải thực thi quy tắc quyền.
- **“Lọc kết quả bằng Java sau khi query là đủ.”** Không: cần giới hạn tại database trước pagination/aggregation.
- **“`SecurityContextHolder` trong MCP Server luôn chứa user của ChatClient.”** Sai: khác process, async/reactive hoặc thiếu delegation có thể làm context vắng mặt.
- **“MCP Session ID là bằng chứng quyền trên dữ liệu.”** Sai: session là trạng thái giao thức, không thay JWT/delegation.
- **“RLS bật là chắc chắn không thể rò tenant.”** Sai: DB role, connection pool, session context và các đường truy cập khác vẫn phải kiểm tra.
- **“UUID khó đoán nên không cần object authorization.”** Sai: ID không phải credential.
- **“Cache hoặc vector index không phải database nên không cần ACL.”** Sai: nội dung truy hồi vẫn là dữ liệu cần được bảo vệ.
- **“Tool chỉ đọc không có hậu quả bảo mật.”** Sai: rò thông tin có thể nghiêm trọng hơn nhiều thao tác ghi.
- **“HTTP 200 từ tools/call chứng minh người dùng được phép.”** Sai: cần phân biệt MCP result, auth và kết quả query nghiệp vụ.
- **“Timeout tool ghi nghĩa là chưa có thay đổi.”** Sai: kiểm tra operation status/idempotency trước khi thử lại.

**Ghi nhớ:** với **Spring AI MCP**, cô lập tenant và quyền sở hữu đối tượng là trách nhiệm **ở mỗi truy vấn và mỗi hành động**, không phải một câu chỉ dẫn cho LLM. Host phải chọn đúng công cụ và truyền danh tính bằng cơ chế đáng tin; MCP Server phải xác thực actor, kiểm tra scope và truy vấn theo tenant/owner; database và cache/search cần phòng vệ nhiều lớp; tool ghi phải có phê duyệt, transaction và idempotency. Chỉ khi những ranh giới này được kiểm chứng, `ChatClient` mới có thể sử dụng tools, resources và prompts để trả lời dựa trên dữ liệu thật mà không làm lộ thông tin giữa các tenant hoặc người dùng.
