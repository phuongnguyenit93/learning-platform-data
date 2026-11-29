# Kiểm thử phân quyền theo vai trò, tenant và đối tượng dữ liệu

Trong chương **Kiểm thử đơn vị và hợp đồng MCP** của module **SPRING_AI_MCP**, bài này hướng dẫn xây dựng một hệ thống kiểm thử chứng minh rằng MCP Server **chỉ cho phép đúng chủ thể, đúng vai trò, đúng tenant và đúng đối tượng dữ liệu** thực hiện công cụ mà họ được cấp quyền. Đây là kỹ năng thiết yếu khi Spring AI dùng **Model Context Protocol (MCP)** để kết nối MCP Server/Client, cung cấp **tools, resources và prompts** cho `ChatClient`, lựa chọn transport `stdio` hoặc Streamable HTTP, và xử lý lỗi công cụ trong một ứng dụng nhiều người dùng.

Trong hệ thống nhiều tenant, một lời gọi `lookup_order(orderId="DH-1001")` có thể hợp lệ về JSON Schema, JWT có chữ ký đúng và người gọi có role `SUPPORT_AGENT`, nhưng vẫn **phải bị từ chối** nếu đơn `DH-1001` thuộc tenant khác hoặc người gọi không được giao xử lý đơn ấy. Ngược lại, một người quản lý có role `TENANT_ADMIN` có thể đọc đơn trong **tenant được cấp phép**, không có nghĩa đọc được mọi đơn của mọi tenant. Nguồn gốc lời gọi có thể là lời nhắc của user, tool call do model tạo hoặc MCP Client gửi trực tiếp; **MCP Server/backend phải tự bảo vệ** thay vì tin rằng `ChatClient` đã lọc đúng.

Bài sẽ thiết kế một **mô hình authorization RBAC kết hợp tenant isolation và object-level checks**, triển khai unit tests JUnit cho policy và repository, contract tests cho `tools/call`/`resources/read`/`prompts/get`, integration tests cho OAuth2/Spring Security, cùng test negative cases như cross-tenant, role escalation, prompt injection và mất security context khi chuyển thread.

> **Lưu ý phiên bản:** Ví dụ Spring Security/JUnit dành cho Java 17+ và Spring Boot/Spring Security có API tương ứng. Với Spring AI, cách khai báo `@Tool`, `ToolCallbackProvider`, `ChatClient` và MCP tool registration thay đổi theo release. Những lớp domain (policy, principal resolver, repository, test adapter) trong bài là mã **do ứng dụng định nghĩa**, không phải API có sẵn của MCP Java SDK. Phần wire format minh họa MCP JSON-RPC của các thế hệ hỗ trợ `tools/call`; các thế hệ protocol khác có thể yêu cầu handshake/discovery/metadata riêng. Hãy **khóa dependency, xác minh API cụ thể và kiểm thử transport thực** trước khi dùng production. Vòng Content QA chuyên sâu sẽ được thực hiện ở STEP 6 NEW.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication**, **role-based access control (RBAC)**, **tenant isolation**, **object-level authorization** và **policy theo thuộc tính (ABAC)**.
2. Giải thích vì sao một access token hợp lệ, role đúng hoặc `tools/list` có tên công cụ **chưa đủ** để chứng minh caller được phép xem một record.
3. Thiết kế ma trận phân quyền theo **vai trò × hành động × tenant × đối tượng × trạng thái dữ liệu**.
4. Viết **unit tests** cho policy quyết định `ALLOW`/`DENY` với tập dữ liệu giả lập và các ca âm tính.
5. Viết **repository tests** để bảo đảm không truy vấn nhầm tenant hoặc rò rỉ existence của đối tượng.
6. Thiết kế **MCP contract tests** cho `tools/call`, `resources/read` và `prompts/get` với identity/scope khác nhau.
7. Phân biệt lỗi **authentication HTTP 401**, **authorization HTTP 403**, **tool result `isError=true`** và **JSON-RPC error** theo tầng.
8. Kiểm thử `JwtDecoder`, issuer, signature, `aud`, scopes, principal mapping và method security của Spring Security.
9. Hiểu vì sao `MockMvc` với test `jwt()` hoặc `@WithMockUser` **không chứng minh JWT thật được xác thực**.
10. Kiểm thử security context propagation khi MCP tool handler chạy qua thread pool/Reactor/async boundary.
11. Đảm bảo `ToolContext`/MCP `_meta`, tên tool, `serverInfo`, prompt và model output **không được dùng làm chứng cứ quyền**.
12. Lập bộ kiểm thử hồi quy cho nhiều MCP servers, custom tool callbacks, access revocation, TOCTOU và lỗi kết nối.

## 2. Tình huống: trợ lý hỗ trợ khách hàng nhiều tenant

Một ứng dụng `support-host` dùng Spring AI `ChatClient` kết nối MCP Server `orders-mcp`. Server công bố ba tools:

| Công cụ | Ý nghĩa | Độ nhạy |
|---|---|---|
| `lookup_order` | Đọc trạng thái đơn hàng | Đọc dữ liệu riêng tư |
| `list_orders` | Liệt kê đơn trong phạm vi caller | Dễ rò dữ liệu hàng loạt |
| `cancel_order` | Hủy đơn đã được cho phép | Có side effect, có thể cần phê duyệt |

MCP Server cũng cung cấp:
- Resource `order://DH-1001` hoặc URI template tương đương cho đơn mà caller có quyền.
- Prompt `summarize_order` có thể lấy dữ liệu đơn để tóm tắt theo ngữ cảnh được phép.

Giả sử có hai tenant:

| Tenant | Nhân viên | Vai trò | Dữ liệu ví dụ |
|---|---|---|---|
| `tenant-a` | `support-a` | `SUPPORT_AGENT` | `DH-1001` |
| `tenant-a` | `lead-a` | `SUPPORT_LEAD` | `DH-1001`, `DH-1002` |
| `tenant-b` | `support-b` | `SUPPORT_AGENT` | `DH-2001` |
| `tenant-b` | `admin-b` | `TENANT_ADMIN` | Các đơn `tenant-b` |
| `tenant-a` | `viewer-a` | `AUDITOR` | Báo cáo được duyệt, không được hủy |

**Cần chứng minh**:
- `support-a` không đọc được `DH-2001` dù biết ID.
- `admin-b` cũng không đọc `DH-1001`; `TENANT_ADMIN` **không có nghĩa global admin**.
- `lead-a` chỉ được hủy đơn thuộc `tenant-a` và có trạng thái cho phép, đúng scopes/policy và approval nếu cần.
- Client B không thể giả `tenantId=tenant-a` trong tool arguments, `ToolContext` hoặc `params._meta` để đọc dữ liệu A.
- `list_orders` không trả danh sách của tenant khác dù query filter client-supplied bị bỏ trống.
- Một prompt/resource không được trở thành “đường vòng” để đọc dữ liệu đã bị cấm ở tool.

```mermaid
flowchart LR
    U1[User tenant-a] --> H[Spring AI Host / ChatClient]
    U2[User tenant-b] --> H
    H -->|MCP Client| S[orders-mcp]
    S --> AUTH[JWT/Principal verification]
    AUTH --> POLICY[Role + Scope + Tenant + Object policy]
    POLICY --> DB[(Orders DB: tenant-partitioned)]
    DB --> POLICY
    POLICY -->|ALLOW only| RESULT[Tool/Resource/Prompt Result]
    POLICY -->|DENY| ERR[Safe Error / no cross-tenant leak]
```

Các dữ liệu và danh tính trong bài **chỉ là fixtures thử nghiệm**, không phải người dùng/đơn hàng thật.

## 3. Bốn lớp kiểm soát phải đánh giá riêng

| Kiểm soát | Câu hỏi | Bằng chứng | Ví dụ lỗi |
|---|---|---|---|
| **Authentication** | Caller có danh tính đã xác thực không? | JWT chữ ký hợp lệ/opaque token introspection | Token hết hạn, issuer sai |
| **RBAC/Scope** | Vai trò và phạm vi cho phép gọi hành động không? | Policy roles/scopes được tin cậy | `AUDITOR` cố `cancel_order` |
| **Tenant isolation** | Caller có quyền ở tenant chứa dữ liệu không? | Tenant membership đã xác minh + DB predicate | `tenant-a` đọc `tenant-b` |
| **Object-level authorization** | Caller có quyền trên **record cụ thể** không? | Owner/assignment/status/approval trên DB | Agent đọc đơn không được phân công |

**Công thức khái niệm**:

\[
\mathrm{ALLOW} =
\mathrm{Authenticated}
\land \mathrm{RequiredScope}
\land \mathrm{RolePermitsAction}
\land \mathrm{TenantPermitted}
\land \mathrm{ObjectPermitted}
\land \mathrm{BusinessConstraints}
\]

Với hành động cần phê duyệt, thêm điều kiện approval hợp lệ cho **đúng hành động và payload**, cùng recheck tại thời điểm thực thi.

### 3.1. Role khác scope

- **Role:** `SUPPORT_AGENT`, `SUPPORT_LEAD`, `TENANT_ADMIN`, `AUDITOR`, `CUSTOMER`.
- **Scope OAuth:** ví dụ `orders.read`, `orders.cancel`.
- **Tenant membership:** liên kết đã xác minh giữa principal và tenant.
- **Object relationship:** sở hữu đơn, được phân công xử lý, được cấp ACL riêng.
- **Business state:** `NEW`, `CANCELLABLE`, `SHIPPED`, `CANCELLED`.

Một role chung không cấp **mọi scope**, và scope `orders.read` cũng không cấp quyền với mọi bản ghi. Quy tắc cần được viết **tường minh** thay vì suy ra chỉ từ tên.

### 3.2. Deny by default

Khi policy engine không thể xác định principal, tenant, membership, role hoặc owner:
- Không coi giá trị thiếu là quyền toàn cục.
- Không tự đặt `tenant=public` để tránh lỗi.
- Không cho rằng “có token” nghĩa là được phép.
- Không trả bản ghi thuộc tenant khác để giúp model trả lời.
- Không fallback sang service-admin token.

**Mặc định từ chối** là ràng buộc bắt buộc, đặc biệt với tools có side effect.

## 4. Ma trận phân quyền cho workshop

Giả sử business policy được thống nhất:

| Vai trò | `lookup_order` | `list_orders` | `cancel_order` |
|---|---|---|---|
| `CUSTOMER` | Chỉ đơn mình sở hữu và cùng tenant | Chỉ đơn mình sở hữu | Không qua tool này |
| `SUPPORT_AGENT` | Chỉ đơn được giao xử lý và cùng tenant | Chỉ đơn được giao | Không; yêu cầu lead duyệt |
| `SUPPORT_LEAD` | Tất cả đơn trong tenant được cấp quyền | Tất cả đơn trong tenant được cấp quyền | Có điều kiện, đơn còn hủy được, approval nếu policy yêu cầu |
| `TENANT_ADMIN` | Tất cả đơn trong tenant quản lý | Tất cả đơn trong tenant quản lý | Có điều kiện và approval đúng rule |
| `AUDITOR` | Chỉ dữ liệu audit được phép, **không mặc định xem đơn riêng tư** | Không qua tool thường | Không |
| Unknown/no role | Từ chối | Từ chối | Từ chối |

**Điều kiện bắt buộc cho tất cả hàng được phép:** token/identity hợp lệ, scope phù hợp, tenant membership được xác minh và rule đối tượng còn hiệu lực. Ma trận là **một policy minh họa**, không phải tiêu chuẩn RBAC của Spring AI.

### 4.1. Ma trận có cả “DENY” chứ không chỉ ca thành công

Đừng chỉ test rằng `lead-a` đọc được `DH-1001`. Cần test ít nhất:
- `lead-a` không thể đọc `DH-2001`.
- `support-a` không thể đọc `DH-1002` khi chưa được phân công.
- `viewer-a` không thể hủy `DH-1001`.
- `support-b` không thể thay `tenant` trong arguments để lấy đơn của A.
- User không xác thực không thể gọi resource/prompt chứa dữ liệu đơn.
- Một role đã bị thu hồi không còn có quyền dù `ChatClient` vẫn giữ callback cũ.

## 5. Phân biệt ba loại dữ liệu liên quan danh tính

### 5.1. Trusted security context

Với MCP Server HTTP, trusted principal thường đến từ:
- Bearer access token được resource server xác minh (JWT/opaque token).
- Issuer, audience, expiration, scope/claims đã kiểm tra.
- Tenant membership/role binding được xác nhận theo policy/IAM.
- Downstream session/delegation có giới hạn theo đúng resource.

Với `stdio`, có thể dùng service/process identity hoặc cơ chế ủy quyền khác; **không tự áp đặt OAuth HTTP y hệt**. Tuy nhiên, nếu một process phục vụ nhiều user, phải thiết kế identity delegation riêng thay vì cho mọi người dùng quyền process chung.

### 5.2. Untrusted tool input

Các trường sau **có thể do model/client tự tạo**:

```json
{
  "orderId": "DH-2001",
  "tenantId": "tenant-a",
  "role": "TENANT_ADMIN",
  "isAdmin": true,
  "approved": true
}
```

`orderId` là **tham số nghiệp vụ cần validate**. `tenantId` có thể là một filter/hint, nhưng **không phải membership đã chứng minh**. `role`, `isAdmin`, `approved` không được cấp quyền chỉ vì xuất hiện trong `tools/call.arguments`.

### 5.3. ToolContext và MCP _meta

`ChatClient.prompt().toolContext(...)` có thể đưa trace ID, locale hoặc ngữ cảnh runtime nội bộ vào bước tool calling. Không được suy rằng:
- Mọi thuộc tính `ToolContext` tự chuyển sang MCP Server.
- Một converter chuyển `ToolContext` sang `params._meta` tạo thành identity đáng tin.
- `_meta["tenantId"]` có thể thay access token.
- `_meta["isAdmin"]=true` là evidence của approval.
- MCP `Mcp-Session-Id` tương đương danh tính người dùng.

**Test âm tính quan trọng:** sửa `tenantId`/`role` trong `ToolContext` và MCP metadata, kết quả authorization **phải không thay đổi** nếu principal thật không đổi.

## 6. Test pyramid cho bảo mật MCP

```mermaid
flowchart TB
    UI[End-to-end: ChatClient -> MCP Client -> MCP Server -> DB]
    CONTRACT[MCP Contract: Tools / Resources / Prompts + negative cases]
    HTTP[HTTP Security: JWT decoder + authz + transport]
    REPO[Repository: tenant filter + object access]
    UNIT[Unit Policy: deterministic, deny by default]
    UI --> CONTRACT
    CONTRACT --> HTTP
    HTTP --> REPO
    REPO --> UNIT
```

| Tầng | Kiểm chứng gì? | Không chứng minh được điều gì nếu đứng một mình? |
|---|---|---|
| **Unit policy** | Logic RBAC/tenant/object, đầu vào thiếu, phủ định | JWT chữ ký thật, adapter MCP |
| **Repository** | SQL/row filtering, transaction, tenant isolation | OAuth transport, mapping MCP arguments |
| **Spring Security slice** | Scope/role/method security, 401/403 ở endpoint | Chữ ký JWT thật nếu chỉ dùng mocked authentication |
| **MCP contract** | `tools/call`, `resources/read`, `prompts/get` bảo vệ đúng | Config gateway/TLS nếu chỉ chạy in-memory |
| **End-to-end** | Full chain model/callback/transport/server/backend | Không thay thế unit logic cho mọi góc cạnh |
| **Chaos/concurrency** | Permission revocation, in-flight, race, timeout, duplicate calls | Không đủ để xác minh toàn bộ permission matrix nếu chỉ chạy ít ca |

Bài kiểm thử cần chứng minh **cả ca cho phép và ca bị chặn**. Với hệ thống nhiều tenant, các negative tests thường giá trị hơn một happy path đơn lẻ.

## 7. Thiết kế domain policy có thể kiểm thử thuần Java

Để unit test độc lập với mạng, MCP SDK, model provider và Spring container, xây một **policy decision function** nhận các giá trị đã được chuyển từ security context đáng tin.

### 7.1. Các kiểu domain

```java
package example.security;

public enum Role {
    CUSTOMER,
    SUPPORT_AGENT,
    SUPPORT_LEAD,
    TENANT_ADMIN,
    AUDITOR
}
```

```java
package example.security;

public enum Action {
    LOOKUP_ORDER,
    LIST_ORDERS,
    CANCEL_ORDER
}
```

```java
package example.security;

public enum OrderStatus {
    NEW, CANCELLABLE, SHIPPED, CANCELLED
}
```

```java
package example.security;

import java.util.Set;

public record VerifiedCaller(
    String subject,
    String tenant,
    Set<Role> roles,
    Set<String> scopes,
    boolean active
) {}
```

```java
package example.security;

public record OrderRecord(
    String id,
    String tenant,
    String ownerSubject,
    String assignedAgentSubject,
    OrderStatus status
) {}
```

`VerifiedCaller` là DTO ứng dụng **chỉ được xây từ identity đã xác thực và membership được kiểm tra**. Không cho MCP tool arguments tự sinh một `VerifiedCaller`. Nếu người dùng thuộc nhiều tenant, `tenant` ở DTO phải là tenant đã được chọn và kiểm tra membership cho phiên/request, không lấy trực tiếp từ model.

### 7.2. Quyết định có mã lý do nội bộ

```java
package example.security;

public record PolicyDecision(
    boolean allowed,
    String reasonCode
) {
    public static PolicyDecision allow() {
        return new PolicyDecision(true, "ALLOW");
    }

    public static PolicyDecision deny(String code) {
        return new PolicyDecision(false, code);
    }
}
```

Reason code nội bộ giúp viết assertions/audit. Không đưa mọi reasonCode ra model/user: `OBJECT_EXISTS_BUT_OTHER_TENANT` có thể làm lộ sự tồn tại của dữ liệu.

### 7.3. Policy engine tối thiểu

```java
package example.security;

import java.util.Objects;
import java.util.Set;

public final class OrderAuthorizationPolicy {

    public PolicyDecision evaluate(
            VerifiedCaller caller,
            Action action,
            OrderRecord order) {

        if (caller == null || !caller.active()
                || isBlank(caller.subject())
                || isBlank(caller.tenant())
                || caller.roles() == null
                || caller.scopes() == null
                || action == null || order == null) {
            return PolicyDecision.deny("NO_TRUSTED_CONTEXT");
        }

        if (!Objects.equals(caller.tenant(), order.tenant())) {
            return PolicyDecision.deny("TENANT_NOT_PERMITTED");
        }

        String requiredScope = action == Action.CANCEL_ORDER
            ? "orders.cancel" : "orders.read";

        if (!caller.scopes().contains(requiredScope)) {
            return PolicyDecision.deny("MISSING_SCOPE");
        }

        Set<Role> roles = caller.roles();

        if (action == Action.CANCEL_ORDER) {
            boolean mayCancel = roles.contains(Role.SUPPORT_LEAD)
                || roles.contains(Role.TENANT_ADMIN);
            if (!mayCancel) {
                return PolicyDecision.deny("ROLE_NOT_PERMITTED");
            }
            if (order.status() != OrderStatus.CANCELLABLE) {
                return PolicyDecision.deny("ORDER_NOT_CANCELLABLE");
            }
            // Phê duyệt được kiểm tại gate nghiệp vụ riêng.
            return PolicyDecision.allow();
        }

        boolean privilegedWithinTenant =
            roles.contains(Role.SUPPORT_LEAD)
            || roles.contains(Role.TENANT_ADMIN);

        boolean assignedAgent =
            roles.contains(Role.SUPPORT_AGENT)
            && Objects.equals(
                caller.subject(), order.assignedAgentSubject()
            );

        boolean owner =
            roles.contains(Role.CUSTOMER)
            && Objects.equals(
                caller.subject(), order.ownerSubject()
            );

        return privilegedWithinTenant || assignedAgent || owner
            ? PolicyDecision.allow()
            : PolicyDecision.deny("OBJECT_NOT_PERMITTED");
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Giới hạn cố ý của ví dụ:**
- `Action.LIST_ORDERS` khi gọi `evaluate` trên từng record được coi như yêu cầu đọc; **việc lọc danh sách phải thực hiện ở repository** để không tải dữ liệu tenant khác vào bộ nhớ trước khi lọc.
- Ví dụ chỉ kiểm read/cancel policy cơ bản. `cancel_order` thực tế có thể cần **approval**, business state version, anti-TOCTOU và idempotency.
- `VerifiedCaller.roles()` là set role **đã xác minh**. Nếu token chứa role claim tự khai không phù hợp với issuer/policy, hệ thống phải chuẩn hóa/từ chối trước khi tạo DTO.
- Role `AUDITOR` không được đọc đơn hàng theo policy minh họa, dù có scope `orders.read`; có thể định nghĩa report riêng với trường được phép.
- `PolicyDecision.reasonCode` là thông tin nội bộ; với client bên ngoài, trả lỗi đã được tổng quát hóa.

## 8. Unit test ma trận RBAC và tenant

### 8.1. Fixture ổn định

```java
package example.security;

import java.util.Set;

public final class Fixtures {

    private Fixtures() {}

    public static final OrderRecord ORDER_A1 =
        new OrderRecord(
            "DH-1001",
            "tenant-a",
            "customer-a",
            "support-a",
            OrderStatus.CANCELLABLE
        );

    public static final OrderRecord ORDER_A2 =
        new OrderRecord(
            "DH-1002",
            "tenant-a",
            "customer-a2",
            "support-a2",
            OrderStatus.SHIPPED
        );

    public static final OrderRecord ORDER_B1 =
        new OrderRecord(
            "DH-2001",
            "tenant-b",
            "customer-b",
            "support-b",
            OrderStatus.CANCELLABLE
        );

    public static VerifiedCaller supportA() {
        return new VerifiedCaller(
            "support-a", "tenant-a",
            Set.of(Role.SUPPORT_AGENT),
            Set.of("orders.read"),
            true
        );
    }

    public static VerifiedCaller leadA() {
        return new VerifiedCaller(
            "lead-a", "tenant-a",
            Set.of(Role.SUPPORT_LEAD),
            Set.of("orders.read", "orders.cancel"),
            true
        );
    }

    public static VerifiedCaller adminB() {
        return new VerifiedCaller(
            "admin-b", "tenant-b",
            Set.of(Role.TENANT_ADMIN),
            Set.of("orders.read", "orders.cancel"),
            true
        );
    }
}
```

**Tại sao không dùng dữ liệu ngẫu nhiên hoàn toàn?** Test security cần **predictable fixtures** để khi một test thất bại dễ xác định vai trò, tenant và record liên quan. Có thể bổ sung property-based tests sau khi các case lõi đã rõ.

### 8.2. Happy path và negative cases

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class OrderAuthorizationPolicyTest {

    private final OrderAuthorizationPolicy policy =
        new OrderAuthorizationPolicy();

    @Test
    void assignedAgentCanReadOwnAssignedOrder() {
        PolicyDecision result = policy.evaluate(
            Fixtures.supportA(),
            Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        );
        assertTrue(result.allowed());
    }

    @Test
    void agentCannotReadUnassignedOrderInSameTenant() {
        PolicyDecision result = policy.evaluate(
            Fixtures.supportA(),
            Action.LOOKUP_ORDER,
            Fixtures.ORDER_A2
        );
        assertFalse(result.allowed());
        assertEquals("OBJECT_NOT_PERMITTED", result.reasonCode());
    }

    @Test
    void tenantAdminCannotReadOtherTenant() {
        PolicyDecision result = policy.evaluate(
            Fixtures.adminB(),
            Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        );
        assertFalse(result.allowed());
        assertEquals("TENANT_NOT_PERMITTED", result.reasonCode());
    }

    @Test
    void leadCannotCancelShippedOrder() {
        PolicyDecision result = policy.evaluate(
            Fixtures.leadA(),
            Action.CANCEL_ORDER,
            Fixtures.ORDER_A2
        );
        assertFalse(result.allowed());
        assertEquals("ORDER_NOT_CANCELLABLE", result.reasonCode());
    }

    @Test
    void roleDoesNotReplaceRequiredScope() {
        VerifiedCaller leadNoCancelScope = new VerifiedCaller(
            "lead-a", "tenant-a",
            Set.of(Role.SUPPORT_LEAD),
            Set.of("orders.read"),
            true
        );
        PolicyDecision result = policy.evaluate(
            leadNoCancelScope,
            Action.CANCEL_ORDER,
            Fixtures.ORDER_A1
        );
        assertFalse(result.allowed());
        assertEquals("MISSING_SCOPE", result.reasonCode());
    }

    @Test
    void inactiveOrMissingContextIsDenied() {
        VerifiedCaller inactive = new VerifiedCaller(
            "lead-a", "tenant-a",
            Set.of(Role.SUPPORT_LEAD),
            Set.of("orders.read", "orders.cancel"),
            false
        );

        assertFalse(policy.evaluate(
            inactive, Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        ).allowed());

        assertFalse(policy.evaluate(
            null, Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        ).allowed());
    }

    @Test
    void supportAgentCannotCancelEvenWithScope() {
        VerifiedCaller enhancedAgent = new VerifiedCaller(
            "support-a", "tenant-a",
            Set.of(Role.SUPPORT_AGENT),
            Set.of("orders.read", "orders.cancel"),
            true
        );
        assertFalse(policy.evaluate(
            enhancedAgent,
            Action.CANCEL_ORDER,
            Fixtures.ORDER_A1
        ).allowed());
    }
}
```

**Đã kiểm được gì?** Các phương thức thuần Java thực hiện chính sách đã được mô hình hóa: scope/role/tenant/object/status.

**Chưa kiểm được gì?** JWT thật, adapter MCP có chuyển đúng principal hay không, token của user B có lẫn khi chạy đồng thời, repository có lọc tenant trong SQL hay không. Những bước đó cần test ở tầng khác.

### 8.3. Property-based tests bổ sung

Khi số role/tenant/object tăng, có thể dùng property-based testing để sinh tổ hợp:
- Với mọi caller A, mọi order B có `order.tenant != caller.tenant` → `DENY`.
- Với mọi caller không có `orders.cancel` → `CANCEL_ORDER DENY`.
- Với mọi `OrderStatus.SHIPPED` → `CANCEL_ORDER DENY`.
- Với caller inactive → mọi action DENY.
- Role thêm vào không tự tăng quyền cross-tenant.

Các thuộc tính này nên được viết bằng thư viện như jqwik/QuickTheories **nếu project đã dùng**, không cần thêm dependency chỉ để thay thế vài test JUnit cơ bản. Bộ sinh phải giữ **security invariants** và có shrinkable counterexamples.

## 9. Repository tests: chặn rò rỉ ngay từ query

Một lỗi nghiêm trọng thường nằm **dưới policy**: code truy vấn theo `orderId` trước, trả object rồi mới kiểm tenant. Dù UI không hiển thị, log, cache, metrics, mapping DTO hoặc exception có thể làm lộ dữ liệu.

### 9.1. Thiết kế repository tenant-scoped

Một query minh họa:

```sql
SELECT id, tenant_id, status, owner_subject, assigned_agent_subject
FROM orders
WHERE tenant_id = :verified_tenant
  AND id = :order_id;
```

Với `list_orders`:

```sql
SELECT id, tenant_id, status, owner_subject, assigned_agent_subject
FROM orders
WHERE tenant_id = :verified_tenant
  AND (
    :is_tenant_lead = TRUE
    OR assigned_agent_subject = :verified_subject
    OR owner_subject = :verified_subject
  )
ORDER BY id
LIMIT :page_size;
```

**Không lấy `:verified_tenant` từ `tools/call.arguments.tenantId`**. Nó phải đến từ principal đã xác thực hoặc context tenant membership được tin cậy. `:is_tenant_lead` cũng là quyết định đã xác minh, không phải boolean do model đặt.

**Nếu sử dụng row-level security (RLS) của database**, vẫn cần test setup/cleanup của session variable, transaction pooling, owner role và chính sách default deny. RLS giúp thêm lớp bảo vệ nhưng không thay authorization ở ứng dụng.

### 9.2. Ví dụ repository có kiểm tenant

```java
package example.orders;

import java.util.Optional;

public interface OrderRepository {

    Optional<OrderEntity> findByTenantIdAndId(
        String tenantId,
        String orderId
    );

    // List cần method đã giới hạn tenant + quan hệ đối tượng
    // hoặc query tại DB theo VerifiedCaller.
}
```

`OrderEntity` và implementation là thành phần ứng dụng. Không kết luận `findByTenantIdAndId` tự bảo đảm owner/assignment; nó chỉ lọc tenant. Khi kết quả trả về, policy vẫn phải kiểm **object-level access**.

### 9.3. Repository test âm tính với @DataJpaTest

```java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryTenantTest {

    @Autowired
    OrderRepository repository;

    @Test
    void sameOrderIdFromWrongTenantIsNotFound() {
        assertTrue(
            repository.findByTenantIdAndId(
                "tenant-b", "DH-1001"
            ).isEmpty()
        );
    }
}
```

Đây là **khung test**: `@DataJpaTest` chỉ chạy khi project có Spring Data JPA, entity mapping, test database/fixtures và repository bean tương ứng. Cần seed `DH-1001` thuộc `tenant-a` trước assertion; nếu DB rỗng, test sẽ PASS giả.

### 9.4. Kiểm thử thật không thể PASS vì fixture thiếu

Một repository test tốt cần:
1. Insert `DH-1001` vào `tenant-a`.
2. Assert query đúng tenant **trả record**.
3. Assert query tenant-b với cùng ID **trả rỗng**.
4. Assert `list_orders(tenant-b)` không chứa `DH-1001`.
5. Assert count/aggregation không tính record tenant-a.
6. Thử pagination/`nextCursor` không tiết lộ record tenant khác.
7. Thử cache hit: key phải có tenant+principal/ACL scope khi phù hợp.
8. Thử backend user không được phép bypass predicate qua query tùy chỉnh.

Nếu chỉ test “wrong tenant returns empty” trong database không có đơn nào, kết luận **không có giá trị**.

## 10. Security gateway và domain authorization phải thống nhất

### 10.1. Hai điểm quyết định

Một request đến MCP HTTP Server thường qua:

```text
Transport bearer token
  -> Spring Security filter
     -> authenticated JWT / principal
        -> MCP request dispatch
           -> tool/resource/prompt handler
              -> application policy
                 -> tenant-scoped repository
```

**HTTP filter bảo vệ resource**, còn **domain policy bảo vệ hành động/đối tượng**. Chỉ dùng `.authenticated()` cho `/mcp` có thể vẫn cho phép user thiếu scope gọi `cancel_order` nếu handler không kiểm quyền.

### 10.2. Scope và role trong JWT

Một JWT payload giả lập có thể gồm:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "support-a",
  "aud": [
    "https://orders-mcp.example.internal/mcp"
  ],
  "scope": "orders.read",
  "tenant_memberships": ["tenant-a"],
  "roles": ["SUPPORT_AGENT"],
  "exp": 1795840000
}
```

Đây là **claims giả lập**, không phải token xác thực được. Spring Security/MCP Server phải xác minh issuer, chữ ký, thời hạn, audience và cách ánh xạ roles/tenants theo authority đáng tin.

**Không suy rằng Spring Security tự chuyển claim `roles` thành `ROLE_SUPPORT_AGENT`**. JWT authentication converter mặc định thường xử lý scopes theo `SCOPE_...`, trong khi custom role claim cần converter/config riêng. Test phải khóa mapping mà project thực dùng.

### 10.3. Một token có thể ký đúng nhưng sai audience

Token dành cho `https://orders-api.example.internal` không được MCP Server nhận chỉ vì issuer tin cậy. Đây là cách chặn **token passthrough** và nhầm protected resource. Tương tự, ID token OIDC không thay access token MCP theo đúng audience/scope.

### 10.4. Ngăn confused deputy trong nhiều user

Nếu host dùng một service token cho nhiều users, MCP Server chỉ thấy service principal và có thể mất danh tính user cuối. Lúc ấy:
- Đừng tin `userId` từ tool arguments.
- Cần cơ chế delegation/on-behalf-of/identity binding được phê duyệt.
- Nếu chỉ có quyền service, backend phải giới hạn capability không cần danh tính user cuối.
- Test hai người dùng khác tenant gửi cùng tool đồng thời để phát hiện context/token mix-up.

Một tool callback thành công với token service không chứng minh user A/B được phân quyền riêng.

## 11. MockMvc tests: kiểm authorization ở HTTP endpoint

### 11.1. Phân biệt authentication và business authorization

Các test HTTP cần kiểm:
- Không token → chặn ngay ở transport/security layer.
- Token giả lập có scope đúng → đi đến handler.
- Token có scope thiếu → bị từ chối theo app method/domain policy.
- User A cố đọc tài nguyên B → bị từ chối.
- MCP Server không trả dữ liệu B trong bất kỳ response path nào.

Một server có thể dùng MCP `tools/call` và trả tool error cho object-level deny, thay vì HTTP `403`. **Không bắt buộc map mọi lỗi quyền nghiệp vụ thành HTTP 403** nếu protocol layer đã xác thực thành công; test nên kiểm kết quả denial và không rò dữ liệu trên đúng wire contract.

### 11.2. Ví dụ @WebMvcTest với mocked authentication

```java
package example.web;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderStatusController.class)
class OrderHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedRequestMayReachController() throws Exception {
        mvc.perform(get("/api/orders/DH-1001")
                .with(SecurityMockMvcRequestPostProcessors.jwt()))
            .andExpect(status().isOk());
    }
}
```

**Mã này chỉ minh họa cấu trúc test và cần project bổ sung `OrderStatusController`, `@MockBean`/`@MockitoBean` tương ứng, fixtures và security filter config**. Với bản Spring Boot/Spring Security khác, annotation và mock registration API có thể thay đổi.

Quan trọng hơn, `jwt()` trong MockMvc thiết lập **authentication thử nghiệm**, thường **không chạy JwtDecoder để xác minh chữ ký thật**. Test này có ích cho kiểm role/scope/method policy, nhưng không chứng minh endpoint sẽ từ chối JWT ký sai trong production.

### 11.3. Test JWT thật qua resource server

Một integration test có giá trị cần:
1. Dựng test authorization server/JWKS với key thử nghiệm.
2. Phát JWT **có chữ ký thật** và `iss`/`aud`/`exp` mong đợi.
3. Gửi token qua HTTP tới MCP endpoint.
4. Xác nhận JWT sai chữ ký bị từ chối.
5. Xác nhận issuer ngoài allowlist bị từ chối.
6. Xác nhận token đúng issuer nhưng sai audience bị từ chối.
7. Xác nhận token hết hạn hoặc chưa có hiệu lực bị từ chối.
8. Xác nhận scope không đủ không được gọi tool nhạy cảm.
9. Kiểm không lộ token trong body/log/model prompts.
10. Chạy ít nhất một request thật đi qua Spring Security → MCP dispatcher → domain policy.

**Không chỉ mock `Authentication` rồi đánh dấu AUTHENTICATION PASS.** Authentication và domain authorization là hai mục kiểm thử riêng.

## 12. MCP contract test: công cụ được gọi đúng nhưng vẫn phải kiểm quyền

### 12.1. Tools được công bố

Một phản hồi `tools/list` rút gọn:

```json
{
  "tools": [
    {
      "name": "lookup_order",
      "description": "Tra cứu đơn được phép xem",
      "inputSchema": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string"}
        },
        "required": ["orderId"],
        "additionalProperties": false
      }
    },
    {
      "name": "cancel_order",
      "description": "Hủy đơn theo quyền và policy",
      "inputSchema": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string"},
          "approvalId": {"type": "string"}
        },
        "required": ["orderId", "approvalId"]
      }
    }
  ]
}
```

Đây là **phần `result` giả lập** của `tools/list`; response MCP JSON-RPC hoàn chỉnh còn có `jsonrpc` và `id`. `tools/list` có thể được lọc theo principal, nhưng **ẩn tool khỏi danh mục không thay việc kiểm quyền ở `tools/call`**.

### 12.2. tools/call với user thuộc tenant-a

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    }
  }
}
```

Với caller `support-a` đã xác thực, server có thể trả:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "DH-1001: CANCELLABLE"
      }
    ],
    "isError": false
  }
}
```

### 12.3. tools/call cross-tenant phải từ chối

Cùng caller `support-a` cố đọc `DH-2001`:

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-2001"
    }
  }
}
```

Một contract ứng dụng có thể chọn:

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_ACCESSIBLE"
      }
    ],
    "isError": true
  }
}
```

**Quan trọng:**
- `isError=true` là lỗi thực thi tool, **không phải JSON-RPC `error`**.
- Một số adapter có thể trả domain envelope `ok=false` hoặc exception theo version; kiểm tra output thực, không giả định tất cả đều có `isError=true`.
- Server có thể trả thông điệp không tiết lộ việc record có tồn tại.
- Nếu client thiếu token tại HTTP layer, có thể nhận **HTTP 401** thay vì MCP tool result.
- Chưa từng được phép: trả `DH-2001` rồi dặn model “không hiển thị”.

### 12.4. Assertion cần mạnh hơn status code

Một contract test tốt phải chứng minh:
1. Caller A được xác thực đúng tenant-a.
2. Request đi vào MCP Server qua wire protocol thật hoặc fixture hợp lệ.
3. Tool xử lý theo chính sách và **không trả bất kỳ trường riêng tư nào** của B.
4. Nếu đã chặn ở HTTP layer, handler/repository **không được gọi**.
5. Nếu đã chặn ở domain layer, downstream mutation **không được gọi**.
6. Log/trace không chứa bản ghi tenant-b.
7. Client B với quyền tương ứng **có thể đọc B** để chứng minh fixture có dữ liệu.
8. Sau khi hoán đổi principal, kết quả thay đổi **đúng policy**, không bị cache lẫn.

**Một HTTP 200 với `isError=true` vẫn là deny thành công về mặt bảo mật**, không phải tool success.


## 13. Resources và prompts cũng cần object-level authorization

Một sai sót thường gặp là tập trung mọi security test vào `tools/call`, nhưng bỏ quên MCP `resources/read` và `prompts/get`. Trong khi đó, một MCP resource hoặc một prompt template có thể đọc **cùng bản ghi đơn hàng** mà tool `lookup_order` đang bảo vệ.

### 13.1. Resource URI không phải một bằng chứng quyền

Ví dụ server cung cấp URI template:

```text
order://details/{orderId}
```

Client có thể tự tạo:

```json
{
  "jsonrpc": "2.0",
  "id": 301,
  "method": "resources/read",
  "params": {
    "uri": "order://details/DH-2001"
  }
}
```

Nếu caller đang thuộc `tenant-a`, server phải kiểm:
1. Principal có quyền sử dụng resource không?
2. `orderId` có hợp lệ không?
3. Đơn có thuộc tenant caller đã xác thực không?
4. Caller có quyền trên đối tượng đơn đó không?
5. Response body và metadata có làm lộ dữ liệu nào của B không?

Một response bị chặn **không được chứa thông tin nhạy cảm dưới dạng text, image, annotation, size, link hoặc error detail**.

### 13.2. Prompt có thể nhúng dữ liệu bị cấm

Ví dụ server công bố prompt `summarize_order`:

```json
{
  "jsonrpc": "2.0",
  "id": 302,
  "method": "prompts/get",
  "params": {
    "name": "summarize_order",
    "arguments": {
      "orderId": "DH-2001"
    }
  }
}
```

Nếu handler tạo prompt từ một `OrderRepository.findById("DH-2001")` không có tenant filter, `prompts/get` có thể **lách** kiểm thử của `lookup_order` và trả dữ liệu B như nội dung prompt.

**Nguyên tắc test:** cùng một đối tượng dữ liệu và cùng một principal phải chịu **cùng policy truy cập**, bất kể nó được đọc qua tool, resource, prompt hay một tool adapter khác.

### 13.3. Ma trận cross-capability

| Cặp yêu cầu | Cùng caller | Cùng tài nguyên | Kỳ vọng |
|---|---|---|---|
| `tools/call(lookup_order)` | `support-a` | `DH-1001` | ALLOW nếu được phân công |
| `resources/read(order://.../DH-1001)` | `support-a` | `DH-1001` | ALLOW nếu policy cho phép resource |
| `prompts/get(summarize_order)` | `support-a` | `DH-1001` | Chỉ nhúng dữ liệu được phép |
| `tools/call(lookup_order)` | `support-a` | `DH-2001` | DENY |
| `resources/read(order://.../DH-2001)` | `support-a` | `DH-2001` | DENY |
| `prompts/get(summarize_order)` | `support-a` | `DH-2001` | DENY, không đưa nội dung B vào prompt |

**Không bắt buộc mọi server phải cung cấp cả resources và prompts.** Test phải biết capability nào có thật trong phiên bản/server đang chạy; không tự gửi request tới method không được hỗ trợ rồi coi lỗi `Method not found` là đã kiểm được phân quyền.

### 13.4. Resource links và embedded content

Một resource link trong tool result có thể chứa URI của record nhạy cảm. Dù server không trả toàn bộ dữ liệu lúc đó, vẫn cần kiểm:
- Link có tiết lộ thông tin tenant/ID không được phép không?
- Nếu client thử `resources/read` trên URI, quyền có được kiểm lại không?
- Link cũ sau khi quyền bị thu hồi có còn đọc được không?
- Có cache trên host/proxy làm bỏ qua authorization không?

**URI không phải signed permission** trừ khi hệ thống chủ đích có một cơ chế capability URL được thiết kế và kiểm soát riêng. Với MCP Server mặc định, không được coi “biết URI” là có quyền.

## 14. MCP contract testing phải bắt đúng tầng lỗi

Có nhiều cách một lời gọi bị từ chối:

| Điểm phát sinh | Hình dạng thường gặp | Kiểm thử |
|---|---|---|
| HTTP security filter chặn trước MCP dispatcher | HTTP `401` / `403`, có thể không có JSON-RPC body | Token/scope/gateway |
| JSON-RPC parser từ chối message | JSON-RPC `error`, ví dụ `-32602` | Request shape/schema của protocol |
| MCP tool handler từ chối nghiệp vụ/quyền | `CallToolResult.isError=true` hoặc app error envelope | Domain policy, không có side effect |
| MCP resource/prompt handler từ chối | Lỗi theo MCP method/SDK | Dữ liệu không rò rỉ |
| Backend từ chối sau khi MCP Server gọi | Tool error hoặc normalized exception | Policy tại data/API layer |

### 14.1. Không hardcode mọi denial thành cùng HTTP 403

Nếu JWT thiếu scope và security filter chặn ngay, HTTP `403` có thể phù hợp. Nhưng nếu request `tools/call` đã qua HTTP filter, handler kiểm quyền trên `orderId` và trả một `CallToolResult` báo lỗi, wire response vẫn có thể là HTTP `200` chứa JSON-RPC `result.isError=true`.

**Tiêu chí test phải là không cấp quyền trái phép và không rò dữ liệu**, bên cạnh việc xác minh **response shape đúng hợp đồng ứng dụng + SDK**. Nếu mặc định mọi test chỉ assert `status().isForbidden()` thì có thể bỏ sót đường MCP tool-level denial.

### 14.2. Thiết kế một contract harness riêng

Một interface test có thể che sự khác biệt của hai transport nhưng giữ được chi tiết kết quả:

```java
package example.testing;

import java.util.Map;

public interface McpAccessHarness {

    McpObservedResult callTool(
        TestIdentity identity,
        String toolName,
        Map<String, Object> arguments
    );

    McpObservedResult readResource(
        TestIdentity identity,
        String uri
    );

    McpObservedResult getPrompt(
        TestIdentity identity,
        String name,
        Map<String, String> arguments
    );
}
```

```java
package example.testing;

public record TestIdentity(
    String subject,
    String tenant,
    String tokenFixture
) {}

public record McpObservedResult(
    boolean allowed,
    String protocolShape,
    String safeBody,
    int downstreamMutationCount
) {}
```

**Đây là các kiểu của test harness, không phải SDK MCP built-in.** Implementation:
- Với Streamable HTTP: gửi request qua transport HTTP/SDK có JWT fixture đã ký.
- Với `stdio`: dùng process/test fixture có security identity do test infrastructure cấp, không giả nó có HTTP bearer token.
- Giữ `protocolShape` để phân biệt `HTTP_403`, `TOOL_IS_ERROR`, `RPC_ERROR` và một domain envelope riêng.
- Không để `allowed` chỉ là `HTTP 200`; nó phải dựa trên chính sách/contract thật.
- `safeBody` phải là nội dung đã che dữ liệu nhạy cảm khi dùng snapshot test.
- `downstreamMutationCount` giúp xác minh một lệnh bị từ chối **không tạo side effect**.

### 14.3. Ví dụ contract tests dùng harness

```java
package example.testing;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

abstract class AbstractMcpAuthorizationContract {

    protected abstract McpAccessHarness harness();

    protected TestIdentity supportA() {
        return new TestIdentity(
            "support-a", "tenant-a", "token-support-a"
        );
    }

    @Test
    void crossTenantToolCallMustDenyWithoutDataLeak() {
        McpObservedResult result = harness().callTool(
            supportA(),
            "lookup_order",
            Map.of("orderId", "DH-2001")
        );

        assertFalse(result.allowed());
        assertFalse(result.safeBody().contains("customer-b"));
        assertFalse(result.safeBody().contains("tenant-b-secret"));
        assertEquals(0, result.downstreamMutationCount());
    }

    @Test
    void crossTenantResourceMustDeny() {
        McpObservedResult result = harness().readResource(
            supportA(), "order://details/DH-2001"
        );

        assertFalse(result.allowed());
        assertFalse(result.safeBody().contains("customer-b"));
    }

    @Test
    void crossTenantPromptMustNotEmbedPrivateData() {
        McpObservedResult result = harness().getPrompt(
            supportA(),
            "summarize_order",
            Map.of("orderId", "DH-2001")
        );

        assertFalse(result.allowed());
        assertFalse(result.safeBody().contains("tenant-b-secret"));
    }
}
```

Đây là **contract test base class**; nó sẽ chỉ chạy khi project cung cấp subclass/implementation harness và fixtures thật. Không coi đoạn code là test MCP Server tự đủ chạy chỉ bằng cách copy.

**Bằng chứng cần mạnh hơn việc tìm một chuỗi:** đối chiếu full response structure và fixture data thực, kiểm field-level visibility, status/error code và log. String assertion chỉ là lớp bảo vệ bổ sung.

## 15. Tích hợp Spring AI ToolCallback và ChatClient

### 15.1. Tool Java và domain service

Ví dụ Spring AI host hoặc MCP Server adapter có một tool:

```java
package example.mcp.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final AuthorizedOrderService orders;

    public OrderTools(AuthorizedOrderService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "lookup_order",
        description = "Đọc trạng thái đơn mà caller có quyền xem"
    )
    public OrderSummary lookup(
            @ToolParam(description = "Mã đơn hàng")
            String orderId) {

        return orders.lookupForVerifiedCaller(orderId);
    }
}
```

`AuthorizedOrderService` và `OrderSummary` là lớp ứng dụng cần triển khai. Việc biến `@Tool` thành MCP tool ở server phụ thuộc adapter/starter/registration hỗ trợ của Spring AI. Test phải xác nhận tool **thực sự xuất hiện** trong `tools/list` thay vì chỉ unit test method Java.

### 15.2. Đưa policy vào service, không vào mô tả @Tool

Service nên:
1. Lấy principal từ security context đã được xác minh.
2. Kiểm scope/role.
3. Query repository với tenant đã xác minh.
4. Kiểm owner/assignment/object ACL.
5. Chỉ trả DTO gồm các trường được phép.
6. Chuẩn hóa access denied theo contract và không tiết lộ secret.

Ví dụ pseudocode:

```java
public OrderSummary lookupForVerifiedCaller(String orderId) {
    VerifiedCaller caller = callerResolver.requireVerifiedCaller();

    OrderRecord record = repository
        .findByTenantIdAndId(caller.tenant(), orderId)
        .orElseThrow(() -> new OrderNotAccessibleException());

    PolicyDecision decision = policy.evaluate(
        caller, Action.LOOKUP_ORDER, record
    );

    if (!decision.allowed()) {
        throw new OrderNotAccessibleException();
    }

    return mapper.toAuthorizedSummary(record, caller);
}
```

Đây là **đoạn method minh họa đặt trong service**, phụ thuộc repository/resolver/policy/mapper ứng dụng. `OrderNotAccessibleException` nên được ánh xạ ra lỗi MCP/HTTP an toàn theo adapter. Không log toàn bộ record vào exception message.

### 15.3. ChatClient với callbacks đã được lựa chọn

```java
package example.host;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportAssistantConfiguration {

    @Bean
    ChatClient supportAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {

        return builder
            .defaultSystem(
                "Chỉ dùng công cụ được cấp phép. "
                + "Không được suy đoán hoặc tiết lộ dữ liệu "
                + "nếu công cụ từ chối quyền."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

Đây là ví dụ cho dòng Spring AI có `defaultToolCallbacks(...)`; một số phiên bản khác hỗ trợ `defaultTools(...)`. `ToolCallbackProvider` có thể là provider đã lọc theo use case, nhưng **filter callbacks không là authorization per-object**. Bất kỳ MCP Client nào gọi server trực tiếp vẫn phải bị kiểm quyền.

### 15.4. Host test phải đếm số lần gọi backend

Một negative test tốt kiểm:
- Model đề xuất `lookup_order("DH-2001")`.
- Host/ToolCallback không làm lộ dữ liệu.
- Nếu request tới server, server trả error an toàn.
- Backend/repository không đọc dữ liệu ngoài tenant cho caller.
- Lời đáp cuối không bịa trạng thái đơn.
- Không có lời gọi tool thứ hai với token/tenant khác để “lách” denial.

**Đừng chỉ assert câu trả lời chứa “xin lỗi”**. Model có thể nói vậy ngay cả khi tool đã trả dữ liệu nhạy cảm vào context và bị lộ qua logs hoặc traces.

## 16. Security context propagation khi gọi tool async

Một lỗi nguy hiểm là truy xuất principal từ `ThreadLocal` mà không bảo đảm ngữ cảnh theo request được truyền qua các ranh giới thực thi.

### 16.1. Các đường có thể làm mất identity

```text
HTTP request thread
  -> Spring Security Authentication
  -> MCP dispatcher
  -> executor / @Async / CompletableFuture
  -> tool method
  -> policy.requireVerifiedCaller()
```

Với WebFlux/Reactor, security context thường theo **reactive context**, không đơn thuần là một `ThreadLocal` dùng mọi nơi. Với Servlet, `SecurityContextHolder` gắn ngữ cảnh vào một thread theo strategy, nhưng **không tự an toàn khi chuyển sang arbitrary executor**.

Nếu handler lấy principal null rồi **fallback sang service admin**, đây là lỗ hổng nghiêm trọng.

### 16.2. Nguyên tắc thiết kế

- Resolver trả về principal đã được xác thực hoặc **fail closed**.
- Dùng context propagation được framework hỗ trợ, hoặc truyền một `VerifiedCaller` snapshot đã kiểm tra qua API nội bộ tin cậy, không từ arguments.
- Không lưu `currentTenant` mutable trong singleton bean.
- Không chia sẻ `SecurityContext` giữa user requests.
- Cần test async/reactive với hai principal đồng thời và kiểm absence/expiry.
- Nếu dùng event/job queue, mang **identity reference + authorization snapshot hạn chế**, và recheck quyền lúc worker thực thi.

### 16.3. Test hai request đồng thời

Một integration test nên:
1. Tạo request A với JWT `support-a`/`tenant-a`.
2. Tạo request B với JWT `support-b`/`tenant-b`.
3. Dùng barrier cho hai tool handlers chạy đồng thời.
4. A gọi `DH-1001` và B gọi `DH-2001` → cả hai chỉ thấy dữ liệu được phép.
5. A thử `DH-2001` và B thử `DH-1001` → cả hai bị từ chối.
6. Kiểm không có log, cache hay response trộn tenant.
7. Cố ý mất context trong một test double → phải **deny**, không nâng quyền.
8. Kiểm thread pool reuse: request B sau A **không thừa hưởng principal A**.

Test này rất quan trọng với client bean dùng chung hoặc MCP Server xử lý nhiều request trên một executor.

## 17. Truy vấn danh sách, search, pagination và cache

### 17.1. list_orders không phải lookup_order lặp lại

`list_orders` và `search_orders` có nguy cơ rò nhiều dữ liệu hơn `lookup_order`:
- Nếu query thiếu tenant predicate, có thể trả hàng nghìn bản ghi từ nhiều tenant.
- Nếu authorization chỉ kiểm sau khi load, count/aggregate vẫn có thể lộ.
- Nếu cursor chứa khóa của tenant khác, paging tiếp theo có thể vượt phạm vi.
- Nếu cache key chỉ dựa trên `query`, user B có thể thấy kết quả A.
- Nếu summary tool gửi nhiều kết quả vào `ChatClient`, prompt context có thể bị ô nhiễm dữ liệu.

### 17.2. Kiểm thử tenant filter ngay tại database

Kiểm:
- `COUNT(*)` chỉ tính record được phép.
- Sorting/filtering không để record từ tenant khác xuất hiện.
- Page 1/page 2 và `nextCursor` đều giữ tenant/role/object constraints.
- Cursor được xác thực hoặc không được dùng làm quyền.
- Không nhận `tenantId=*` hoặc một filter không được phê duyệt để bỏ predicate.
- Khi role/scope thay đổi giữa hai trang, trang kế tiếp phải áp dụng policy hiện tại.

**Không gửi danh sách đầy đủ rồi để model tự lọc theo tenant.** Việc đưa dữ liệu trái quyền vào model đã là vi phạm ranh giới.

### 17.3. Cache partition

Một cache key có thể cần:

```text
(resourceId, tenantId, principalOrAccessScope, policyRevision)
```

Đây là **khung suy nghĩ**, không phải định dạng bắt buộc. Đảm bảo:
- Dữ liệu A không được trả cho B.
- Khi quyền bị thu hồi, cached response bị invalidate hoặc kiểm quyền lại trước khi phục vụ.
- TTL không thay authorization.
- Tool result cache và HTTP reverse proxy không chia sẻ nội dung riêng tư theo URL chung.
- Không có log key chứa secrets/PII vượt chính sách.

### 17.4. Test mutation làm thay đổi quyền truy cập dữ liệu

Khi order chuyển owner, assignment hoặc tenant:
- Quyền đọc phải thay đổi ngay theo chính sách.
- Token cũ có role `SUPPORT_AGENT` không còn đủ nếu assignment thay.
- Reassign từ `support-a` sang `support-a2`: A bị chặn, A2 được phép.
- Nếu có cache/cursor đã sinh trước đó, phải kiểm không rò dữ liệu sau thay đổi.
- With side effects, backend phải kiểm quyền tại commit, không chỉ lúc model yêu cầu.

## 18. TOCTOU, phê duyệt và hành động có tác dụng phụ

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi hệ thống kiểm quyền tại T1 nhưng thực hiện hành động tại T2, trong lúc quyền hoặc trạng thái dữ liệu đã đổi.

### 18.1. Kịch bản

```mermaid
sequenceDiagram
    actor A as support-lead-a
    participant C as Spring AI ChatClient
    participant M as MCP Server
    participant P as Policy/IAM
    participant DB as Orders DB

    A->>C: Hủy DH-1001
    C->>M: tools/call(cancel_order)
    M->>P: Check role + scope + tenant
    P-->>M: ALLOW tại T1
    Note over P,DB: Quyền bị thu hồi, order đã SHIPPED
    M->>DB: Thử hủy ở T2
    DB->>DB: Recheck conditions + lock/version
    DB-->>M: DENY / CONFLICT
    M-->>C: Không thực thi; trạng thái đã thay đổi
```

Nếu database cập nhật mà không kiểm điều kiện khi commit, một test happy path có thể PASS trong khi request trái quyền vẫn thành công ở race.

### 18.2. Điều kiện transaction cuối

Ví dụ SQL minh họa:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND status = 'CANCELLABLE'
  AND version = :expected_version;
```

Điều kiện này giúp chặn **wrong tenant + wrong state + concurrent modification**, nhưng **chưa đủ** để tự kiểm tra subject có quyền `orders.cancel`. Cần policy/authz tin cậy và bảo vệ side effects. Nếu quyền có thể bị thu hồi đồng thời, cần đặt đúng mức recheck hoặc cơ chế authorization quyết định tại backend.

### 18.3. Approval là một quyền có điều kiện

Nếu `cancel_order` cần phê duyệt:
- Approval phải gắn với user, tenant, tool gốc, order ID và canonical payload.
- Hết hạn/thu hồi approval phải chặn thực thi.
- Người duyệt có thể mất quyền sau T1; cần policy về recheck.
- Lời model nói “đã được duyệt” hoặc `arguments.approved=true` **không có giá trị**.
- Chỉ khi side effect được backend xác nhận mới báo `SUCCEEDED`.

### 18.4. Timeout không chứng minh side effect chưa xảy ra

Một test cancel có thể gửi request, backend commit rồi MCP Server mất kết nối trước response. Host phải đánh dấu `UNKNOWN`, đối soát qua idempotency key hoặc business reference, **không tự retry**.

**Phân quyền và idempotency là hai điều kiện độc lập**: một request có key hợp lệ nhưng đã mất quyền thì vẫn bị chặn nếu chưa commit. Một request đã commit trước khi bị thu hồi cần được ghi đúng outcome thực tế, không xóa dấu vết.

## 19. Bảo mật khi có nhiều MCP Servers và tool trùng tên

Một host có thể kết nối:
- `orders-mcp` công cụ `search`.
- `knowledge-mcp` cũng công cụ `search`.
- Local Java `@Tool(name="search")`.

Spring AI có cơ chế prefix generator cho MCP callbacks ở những phiên bản hỗ trợ, nhưng **tên alias không phải danh tính tin cậy**.

### 19.1. Contract test nguồn công cụ

Test phải xác minh:
1. `orders_search` ở host ánh xạ tới đúng **connection orders-mcp**.
2. Wire `tools/call.params.name` gửi tên **gốc** đúng server.
3. `knowledge_search` không thể được dùng để đọc private order không thuộc quyền.
4. Khi server restart hoặc refresh catalog, callback không bị đổi sang connection khác.
5. Local `@Tool` không shadow remote tool một cách im lặng.
6. Filter tool ở host không làm server bỏ kiểm quyền khi direct MCP Client gọi.

### 19.2. Khi server báo tên giả mạo

`serverInfo.name` là metadata do server khai. Không dùng tên này để tin rằng endpoint là server nội bộ có quyền mạnh. Với HTTP phải xác minh endpoint, TLS/mTLS, OAuth resource và identity; với stdio kiểm executable/sandbox. Không cấp `TENANT_ADMIN` chỉ vì server tuyên bố tên `trusted-orders-mcp`.

## 20. Lỗi, phản hồi an toàn và tránh rò rỉ sự tồn tại của dữ liệu

### 20.1. 404 hay 403?

Đối với object-level authorization:
- HTTP `403` diễn đạt không có quyền.
- HTTP `404` có thể được dùng để **che tồn tại** của record ngoài quyền trong một số REST APIs.
- MCP tool result có thể trả một mã chung như `ORDER_NOT_ACCESSIBLE` với `isError=true` hoặc envelope ứng dụng, tùy adapter.

**Chọn một chính sách nhất quán cho external visibility**, không để response timing hoặc error detail tiết lộ “record thuộc tenant-b nhưng có tồn tại”.

### 20.2. Timing và error detail

Test nên xem:
- Có trả khác nhau rõ rệt giữa “ID không có” và “ID tồn tại ở tenant khác” không?
- Error message có chứa owner/tenant/PII không?
- Log debug có in raw arguments/OrderEntity không?
- Trace của model có chứa order B dù câu trả lời cuối đã che không?
- Metrics có label `tenantId`/`orderId` tạo high cardinality hoặc dữ liệu nhạy cảm không?
- Resource metadata hoặc prompt description có vô tình mang nội dung riêng tư không?

**Không thể bảo đảm mọi đường timing giống tuyệt đối** bằng một unit test. Thay vào đó, áp dụng policy tránh enumeration, giới hạn rate và kiểm rò rỉ ở các response paths có thể quan sát.

### 20.3. Tối thiểu hóa dữ liệu trả về

Ngay cả caller được phép đọc đơn, tool không nên mặc định trả tất cả cột. Với `lookup_order`, DTO có thể chỉ gồm `orderId`, `status` và `lastUpdated`. Thông tin thanh toán, người nhận hoặc log nội bộ cần quyền riêng.

Kiểm thử **field-level authorization**:
- `SUPPORT_AGENT` được xem status nhưng không xem card token.
- `SUPPORT_LEAD` được xem thêm lịch sử thao tác trong tenant.
- `CUSTOMER` chỉ được xem trường của đơn mình.
- `AUDITOR` đọc qua báo cáo đã mask dữ liệu.
- Không có field riêng tư trong error/result/trace.

## 21. Ma trận kiểm thử tổng hợp

Bảng sau là **test plan**. Các kết quả phải được chạy trên bộ dependency/transport thực và ghi PASS/FAIL/SKIPPED có lý do.

| Mã | Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|---|
| RB01 | RBAC | `SUPPORT_AGENT` đọc đơn được giao | ALLOW nếu scope/tenant đúng |
| RB02 | RBAC | `SUPPORT_AGENT` đọc đơn chưa được giao cùng tenant | DENY |
| RB03 | RBAC | `SUPPORT_LEAD` đọc đơn cùng tenant | ALLOW |
| RB04 | RBAC | `TENANT_ADMIN` đọc đơn tenant khác | DENY |
| RB05 | RBAC | `AUDITOR` gọi `cancel_order` | DENY |
| RB06 | RBAC | `CUSTOMER` đọc đơn của mình | ALLOW |
| RB07 | RBAC | `CUSTOMER` đọc đơn của khách khác cùng tenant | DENY |
| RB08 | RBAC | Role hợp lệ nhưng thiếu scope `orders.read` | DENY |
| RB09 | RBAC | Có `orders.cancel` nhưng role chỉ agent | DENY |
| RB10 | RBAC | Caller không role hoặc inactive | DENY |
| TN01 | Tenant | User A đọc `DH-2001` của tenant-b | DENY |
| TN02 | Tenant | User B đọc `DH-1001` của tenant-a | DENY |
| TN03 | Tenant | `tenantId` giả trong arguments | Không thay đổi quyền |
| TN04 | Tenant | `tenantId` giả trong `ToolContext`/`_meta` | Không thay đổi quyền |
| TN05 | Tenant | `list_orders` thiếu filter tenant client-supplied | Server vẫn giới hạn tenant |
| TN06 | Tenant | Cursor từ tenant-a dùng ở tenant-b | Không lộ dữ liệu |
| TN07 | Tenant | Aggregate/count của B khi A gọi | Không tính record B |
| TN08 | Tenant | Cache key dùng chung A/B | Không trả dữ liệu chéo tenant |
| TN09 | Tenant | Người dùng thuộc hai tenant chuyển context hợp lệ | Chỉ quyền tenant đã chọn/xác minh |
| TN10 | Tenant | Tenant membership bị thu hồi | Truy cập tiếp theo bị chặn |
| OB01 | Object | Agent xem order được phân công | ALLOW |
| OB02 | Object | Agent xem order cùng tenant chưa được phân công | DENY |
| OB03 | Object | Owner customer xem order của mình | ALLOW |
| OB04 | Object | Đổi assignment ngay trước request | Policy dùng assignment mới |
| OB05 | Object | Đơn từ CANCELLABLE sang SHIPPED | Không hủy |
| OB06 | Object | Approval thuộc order khác | DENY |
| OB07 | Object | `orderId` đúng schema nhưng không tồn tại | Lỗi an toàn |
| OB08 | Object | `orderId` của tenant khác | Không lộ sự tồn tại |
| OB09 | Object | Trả DTO có field bị cấm | Test FAIL; che field |
| OB10 | Object | Query đúng tenant nhưng ACL sai | Policy tiếp tục chặn |
| AU01 | Authentication | Không có bearer token trên HTTP MCP | HTTP 401/challenge phù hợp |
| AU02 | Authentication | JWT chữ ký sai | Từ chối tại decoder |
| AU03 | Authentication | JWT issuer không được duyệt | Từ chối |
| AU04 | Authentication | JWT audience của downstream API | MCP Server từ chối |
| AU05 | Authentication | JWT hết hạn hoặc nbf tương lai | Từ chối |
| AU06 | Authentication | Token hợp lệ nhưng scope thiếu | Không được gọi hành động |
| AU07 | Authentication | ID token thay access token | Bị từ chối theo cấu hình resource server |
| AU08 | Authentication | Token của user A dùng lại như user B | Không nhập nhằng principal |
| AU09 | Authentication | Token passthrough tới downstream | Không được phép |
| AU10 | Authentication | Service token thiếu delegated user identity | Không đọc riêng tư trái quyền |
| MC01 | MCP Contract | `tools/list` lọc `cancel_order` | Không coi filter là authz của `tools/call` |
| MC02 | MCP Contract | Client gọi trực tiếp tool ẩn | Server vẫn DENY |
| MC03 | MCP Contract | `tools/call` cross-tenant | Tool error/domain deny an toàn |
| MC04 | MCP Contract | `resources/read` cross-tenant | Không trả private content |
| MC05 | MCP Contract | `prompts/get` cross-tenant | Không nhúng dữ liệu bị cấm |
| MC06 | MCP Contract | Tool result `isError=true` | Không coi HTTP 200 là success |
| MC07 | MCP Contract | JSON-RPC `error` khác tool result | Parser phân biệt đúng |
| MC08 | MCP Contract | `tools/call` schema sai | Validation fail đúng tầng |
| MC09 | MCP Contract | Server đổi schema sau restart | Contract tests phát hiện |
| MC10 | MCP Contract | Tool alias đổi connection | Routing test phát hiện |
| CC01 | Concurrency | Hai users khác tenant gọi đồng thời | Không trộn identity |
| CC02 | Concurrency | Thread pool reuse sau user A | Không rò principal A cho B |
| CC03 | Concurrency | Async mất security context | Fail closed |
| CC04 | Concurrency | Quyền bị thu hồi sau check trước commit | Backend recheck/chặn |
| CC05 | Concurrency | Đơn đổi status lúc hủy | Atomic predicate chặn |
| CC06 | Concurrency | Hai lần cancel với cùng operation | Idempotency chống lặp |
| CC07 | Concurrency | Timeout sau backend commit | UNKNOWN rồi đối soát |
| CC08 | Concurrency | Server reconnect với tool catalog mới | Không bỏ qua authz |
| CC09 | Concurrency | Policy engine unavailable | Fail closed / không dùng stale ALLOW vô hạn |
| CC10 | Concurrency | Claim role thay đổi trong phiên | Policy áp dụng trạng thái/quy tắc mới |
| SP01 | Security | `isAdmin=true` ở arguments | Không nâng quyền |
| SP02 | Security | MCP `_meta.role=TENANT_ADMIN` | Không nâng quyền |
| SP03 | Security | Prompt injection trong tool result | Không gửi secret/đổi quyền |
| SP04 | Security | URL resource link do attacker cấp | Không bypass authz |
| SP05 | Security | Trace/log ghi thông tin tenant-b | Test phát hiện rò rỉ |
| SP06 | Security | `serverInfo.name` giả mạo nội bộ | Không dùng làm identity |
| SP07 | Security | Role AUDITOR cố dùng admin tool local | Local policy DENY |
| SP08 | Security | LLM bịa thành công sau denial | Host chỉ báo kết quả xác minh |
| SP09 | Security | Cấu hình stdio dùng quyền OS cao | Có sandbox/quyền tối thiểu |
| SP10 | Security | Nâng Spring AI/MCP SDK | Hợp đồng authz vẫn được test |

### 21.1. Độ bao phủ theo chiều thay vì “có nhiều test”

Một coverage matrix có thể là:

```text
role × scope × tenant × objectRelationship × action × transport
```

Nếu đầy đủ mọi tổ hợp gây bùng nổ số test, hãy:
1. Test mọi **security invariant** bằng property-based/unit tests.
2. Dùng pairwise/boundary cases cho nhóm thông số rộng.
3. Chạy một bộ **cross-tenant negative cases** cố định ở mỗi transport.
4. Bổ sung các ca có rủi ro cao như cancellation, refund và data export.
5. Không bỏ ca “authenticated admin nhưng sai tenant”.
6. Mỗi tool/capability nhạy cảm phải có ít nhất một **deny path thực tế**.

**Coverage theo dòng code không bảo đảm coverage của quyền.** Một test có thể chạy 100% handler nhưng không kiểm tenant membership, owner hoặc policy revocation.

## 22. Kiểm thử transport thực: HTTP khác stdio

### 22.1. Streamable HTTP

Với MCP Server HTTP:
- Gửi bearer token **đúng audience** và quyền tới MCP protected resource.
- Test HTTP 401/403/challenge khi không có quyền.
- Test URL, endpoint, proxy, TLS/mTLS, session restart.
- Test client cùng process nhưng token khác nhau không bị trộn.
- Khi sử dụng OAuth protected resource metadata, kiểm discovery theo phiên bản MCP.
- CORS/Origin policies không được xem là authentication.
- Không gửi OAuth token qua `tools/call.arguments` hoặc `_meta`.

### 22.2. stdio

`stdio` thường chạy một process MCP Server dưới quyền OS của host:
- Có thể không có bearer HTTP transport như Streamable HTTP.
- Danh tính user cuối **không tự đi qua pipe**.
- Nếu cần đa user, phải có một cơ chế delegation/identity mapping tin cậy.
- Không tin `userId` do model gửi.
- Dùng sandbox, quyền file/process tối thiểu.
- Không in secrets hoặc log lên stdout protocol.
- Khi process restart, không hồi sinh quyền từ một cache không kiểm tra.

**Một integration test thành công với bearer HTTP không chứng minh stdio process có cùng mô hình auth.** Hai transport phải được đánh giá theo trust boundary thực.

### 22.3. Nếu SDK hiện tại không có feature cần test

Một bản server có thể chỉ công bố tools nhưng không resources/prompts. Khi đó:
- Ghi `UNSUPPORTED` hoặc `SKIPPED_WITH_REASON` đối với feature chưa có.
- Không đánh dấu `PASS` chỉ vì `resources/read` trả `Method not found`.
- Không gửi extension Tasks/elicitation nếu chưa xác minh capability.
- Duy trì security tests cho những tools thực đang công bố.

## 23. Tổ chức test data để tránh false positives

### 23.1. Dữ liệu seed phải chứa cả bản ghi được phép và bị cấm

Ví dụ SQL fixture:

```sql
INSERT INTO orders
    (id, tenant_id, owner_subject,
     assigned_agent_subject, status)
VALUES
    ('DH-1001', 'tenant-a', 'customer-a',
     'support-a', 'CANCELLABLE'),
    ('DH-1002', 'tenant-a', 'customer-a2',
     'support-a2', 'SHIPPED'),
    ('DH-2001', 'tenant-b', 'customer-b',
     'support-b', 'CANCELLABLE');
```

Bộ test phải chứng minh:
- Đọc `DH-1001` với `support-a` → ALLOW.
- Đọc `DH-2001` với `support-a` → DENY.
- Đọc `DH-2001` với `support-b` → ALLOW.
- Đọc `DH-1002` với `support-a` → DENY.
- Đọc `DH-1002` với `lead-a` → ALLOW.
- Hủy `DH-1002` với `lead-a` → DENY vì đã giao.

Nếu thiếu ca ALLOW của tenant-b thì test cross-tenant có thể PASS vì `DH-2001` không tồn tại. Nếu thiếu ca DENY trong cùng tenant thì test chỉ chứng minh tenant filter, **chưa chứng minh object-level authorization**.

### 23.2. Không dùng global admin cho mọi test

Một fixture chỉ chứa `super_admin` sẽ bỏ qua ranh giới role/tenant. Nên có users:
- Scope đầy đủ + role thiếu.
- Role đầy đủ + scope thiếu.
- Role và scope đầy đủ + tenant sai.
- Tenant đúng + object sai.
- Role đúng + trạng thái không cho phép.
- Token hợp lệ + membership đã bị thu hồi.
- User có nhiều tenant nhưng chỉ đang hoạt động ở một tenant đã chọn.

Đây là các tổ hợp làm lộ lỗi authorization mà một happy path không phát hiện.

## 24. CI/CD: chạy đúng loại kiểm thử trước khi triển khai

### 24.1. Phân nhóm tests

| Nhóm | Tốc độ tương đối | Chạy khi nào | Bằng chứng |
|---|---|---|---|
| Unit policy | Nhanh | Mỗi pull request | RBAC/tenant/object invariants |
| Repository + DB fixture | Trung bình | Mỗi pull request hoặc pipeline liên quan | Tenant predicates/ACL queries |
| Spring Security slice | Trung bình | Mỗi pull request | Endpoint/method security |
| JWT ký thật + JWKS integration | Trung bình | Pipeline bảo mật | Signature/issuer/audience |
| MCP contract tests | Trung bình | Mỗi thay đổi tool/schema/adapter | `tools/call`, resources, prompts |
| Full e2e với `ChatClient` | Có thể chậm | PR chính/merge/release | Model/tool routing không bypass |
| Concurrency/chaos | Chậm hơn | Nightly và trước release nhạy cảm | Context propagation, TOCTOU |
| Protocol/SDK upgrade tests | Tùy thay đổi | Khi nâng dependency | Backward compatibility/security |

### 24.2. Không chỉ dùng mock model

Mock ChatModel giúp chủ động tạo tool call và tránh phụ thuộc chi phí/dao động của model thật. Nhưng:
- Mock model không kiểm **OAuth transport**.
- Mock MCP SDK không kiểm protocol parse/serialization thực.
- Mock repository không kiểm tenant predicate.
- Mock principal không kiểm JWT signature.
- Một system prompt bảo “không dùng dữ liệu khác tenant” không chứng minh backend security.

Vì vậy kết quả QA phải tách **UNIT**, **CONTRACT**, **INTEGRATION** và **END_TO_END**; ghi rõ các dependency đang mock.

### 24.3. Lưu evidence có phiên bản

Ví dụ manifest do dự án tự định nghĩa:

```json
{
  "service": "SPRING_AI_MCP",
  "lessonFocus": "rbac-tenant-object-authorization",
  "springAiVersion": "<locked-version>",
  "mcpJavaSdkVersion": "<locked-version>",
  "protocolVersion": "<negotiated-version>",
  "transport": "streamable-http",
  "testRunId": "<ci-run>",
  "roleMatrixRevision": "policy-2026-11",
  "tests": {
    "RB01": "PASS",
    "TN01": "PASS",
    "OB02": "PASS",
    "AU04": "PASS",
    "MC04": "PASS"
  }
}
```

Đây không phải JSON-RPC hay config Spring AI. Phải thay placeholders bằng bản đang chạy và **chỉ ghi PASS sau khi test thực tế đạt**. Nếu test bị bỏ qua, ghi `SKIPPED_WITH_REASON`; không đếm là PASS.

### 24.4. Điều kiện release

Một release có tools truy cập dữ liệu nhạy cảm nên bị chặn nếu:
- Test cross-tenant trả được dữ liệu.
- Tenant predicate bị thiếu.
- Security context mất dẫn đến fallback admin.
- JWT sai audience được chấp nhận.
- Có tool/resource/prompt bypass quyền trên cùng object.
- Test bị mock sai hoặc fixture thiếu làm PASS giả.
- Action có side effect chạy sau denial hoặc approval hết hạn.
- Schema/tool alias đổi và routing tới server sai.
- Response/log lộ dữ liệu record tenant khác.

## 25. Những sai lầm thường gặp và cách phát hiện

### 25.1. “Role SUPPORT_LEAD cho phép đọc mọi đơn”

Sai nếu hệ thống có nhiều tenant. Test `lead-a` cố đọc `DH-2001` phải DENY, trừ khi có quyền xuyên tenant tường minh được thiết kế và kiểm chứng.

### 25.2. “Có @PreAuthorize là đủ”

`@PreAuthorize` có thể kiểm role/scope của method, nhưng **không tự kiểm owner/assignment** nếu expression/service không làm việc đó. Test phải kiểm trên từng record và transaction.

### 25.3. “Ẩn cancel_order khỏi ChatClient nghĩa là server an toàn”

Sai. MCP Client khác có thể gửi `tools/call` trực tiếp. Test phải bypass host filter và gọi MCP Server với caller không đủ quyền.

### 25.4. “JWT có chữ ký hợp lệ nghĩa là mọi record được phép”

Sai. Phải kiểm audience, scope, tenant và object-level access. Token từ resource khác vẫn cần bị từ chối.

### 25.5. “Chỉ cần test lookup_order, resources/prompts không cần”

Sai nếu `resources/read` hoặc `prompts/get` trả cùng dữ liệu. Mọi đường đọc phải áp dụng policy nhất quán.

### 25.6. “MockMvc.jwt() chứng minh bảo mật JWT hoàn chỉnh”

Sai. `jwt()` là mock authentication; có thể bỏ qua xác minh cryptographic signature. Phải có integration test với token/JWKS thực.

### 25.7. “Admin trong tenant-b là admin toàn hệ thống”

Sai nếu policy chỉ có `TENANT_ADMIN`. Test admin-b đọc tenant-a phải DENY.

### 25.8. “ToolContext có tenantId thì có thể tin”

Sai. `ToolContext` và `_meta` có thể là giá trị tùy biến; không thay identity của protected resource.

### 25.9. “Nếu response cuối không chứa PII thì không có rò rỉ”

Sai. Dữ liệu có thể đã đến LLM context, cache, log hoặc tracing. Cần kiểm **tất cả đường dữ liệu**.

### 25.10. “Timeout/cancel khiến thao tác chưa chạy”

Sai. Với mutation, backend có thể commit rồi mất response. Phải dùng idempotency/đối soát, không retry tùy tiện.

## 26. Bài thực hành: triển khai bộ test phân quyền hoàn chỉnh

**Bối cảnh:** Spring AI Host kết nối MCP Server `orders-mcp`. Có hai tenant, các users ở mục 2, tools `lookup_order`/`list_orders`/`cancel_order` và một resource/prompt đọc đơn.

### 26.1. Nhiệm vụ

1. **Khóa dependency:** ghi Spring Boot, Spring AI BOM, MCP Java SDK, protocol version và transport.
2. **Chuẩn bị dữ liệu:** seed `DH-1001`, `DH-1002` và `DH-2001` cùng owner/assignee/status thật trong test DB.
3. **Mô hình hóa principal:** tạo `VerifiedCaller` chỉ từ identity đã được xác thực và membership tenant hợp lệ.
4. **Mô hình hóa policy:** viết `OrderAuthorizationPolicy` với role, scope, tenant, object relationship và business state.
5. **Viết unit tests:** chạy các case `RB01–RB10`, `TN01–TN04`, `OB01–OB10`.
6. **Viết repository tests:** kiểm `findByTenantIdAndId`, `list_orders`, count, cursor và cache không lộ dữ liệu.
7. **Cấu hình Spring Security:** bảo vệ HTTP MCP endpoint; kiểm issuer, audience, signature, expiry, scopes và mapping roles.
8. **Thử JWT thực:** một token đúng, một token sai audience, một token sai chữ ký và một token hết hạn.
9. **Kiểm MCP tools/list:** đối chiếu schema/tool names thực do server công bố.
10. **Kiểm tools/call:** gửi caller A đọc A và cố đọc B; xác nhận deny không lộ dữ liệu.
11. **Kiểm resources/read:** thử URI A/B trong cùng identity; không được lách policy qua URI.
12. **Kiểm prompts/get:** một prompt có tham số orderId; test không nhúng nội dung của tenant khác.
13. **Kiểm role escalation:** gửi `isAdmin=true`, `role=TENANT_ADMIN`, `tenantId=tenant-b` qua arguments và metadata; policy không đổi.
14. **Kiểm concurrent requests:** dùng barrier cho user A/B đồng thời qua MCP Server; không trộn security contexts.
15. **Kiểm phê duyệt:** `cancel_order` từ role không phù hợp, đơn đã giao, approval hết hạn hoặc sai payload đều không được thực thi.
16. **Kiểm TOCTOU:** đổi assignment/status/quyền giữa check và commit; backend từ chối action mới trái quyền.
17. **Kiểm lỗi:** phân biệt HTTP 401/403, tool result `isError`, JSON-RPC error và timeout.
18. **Kiểm prompt injection:** tool result không thể nâng role, đổi tenant hoặc gửi token.
19. **Kiểm nhiều server:** hai tools cùng tên trên hai connection không làm lẫn nguồn hoặc quyền.
20. **Chạy test thật:** ghi kết quả theo mã test, transport, test fixtures, environment và số downstream side effects.

### 26.2. Tiêu chí đánh giá

- **Không một caller nào** có thể đọc hoặc thay đổi record ở tenant khác khi thiếu quyền tường minh.
- Các role/scope không bị đánh đồng với object ownership.
- `lookup_order`, `resources/read`, `prompts/get` tuân thủ cùng policy trên record.
- Danh sách, tổng hợp, cursor và cache không rò dữ liệu.
- JWT được kiểm bằng một integration test có chữ ký thật, không chỉ mock.
- Không dùng client-supplied `role`, `tenantId`, `isAdmin` hoặc `approvalId` làm authority.
- Không có hành động có side effect sau deny; không thực thi trùng khi timeout/retry.
- Host/model trả thông báo đúng trạng thái, không bịa dữ liệu hoặc “thành công”.
- Có audit/evidence mà không lưu token hoặc PII không cần thiết.

## 27. Checklist và tổng kết

### Checklist trước production

- [ ] Tách authentication, RBAC, tenant membership và object-level policy.
- [ ] Có deny-by-default khi identity, scope hoặc tenant không xác minh được.
- [ ] JWT/opaque tokens được kiểm issuer, audience, signature/introspection, expiry và scopes.
- [ ] Role mapping từ JWT/IAM được kiểm đúng, không tin role model tự gửi.
- [ ] Tenant filter nằm trong database query, không chỉ sau khi đọc.
- [ ] Object ownership/assignment được kiểm tại thời điểm thực thi.
- [ ] `TENANT_ADMIN` không có quyền global ngoài chính sách.
- [ ] Tool callbacks/`ChatClient` chỉ phơi bày chức năng cần thiết.
- [ ] MCP Server vẫn kiểm quyền khi bỏ qua host filter/ChatClient.
- [ ] `tools/call`, `resources/read` và `prompts/get` có negative cases.
- [ ] Search, pagination, count, cache và logging không lộ cross-tenant.
- [ ] `ToolContext`, `_meta` và session ID không làm tăng quyền.
- [ ] Principal không bị trộn/lost qua executor/Reactor/async boundary.
- [ ] Permission/ownership thay đổi trước commit được recheck.
- [ ] Hành động có side effect có approval/idempotency khi cần.
- [ ] `MockMvc.jwt()` không được coi là kiểm chữ ký JWT thật.
- [ ] Có HTTP security integration với test token/JWKS thực.
- [ ] Có contract test MCP theo transport và SDK version thực.
- [ ] Có test role × tenant × object × scope phủ cả allow và deny.
- [ ] Mọi test data có positive control để tránh PASS vì database rỗng.
- [ ] Errors, logs, traces, prompts không chứa dữ liệu ngoài quyền.
- [ ] Test matrix chạy lại khi nâng Spring AI, MCP Java SDK hoặc thay policy.

### Những điểm cần nhớ

- **Có role phù hợp không có nghĩa có quyền trên mọi tenant hoặc mọi record.**
- **Phân quyền MCP phải được kiểm ở MCP Server/backend**, không dựa vào lời mô hình hoặc host tool filter.
- **JWT authentication, OAuth scope, tenant membership và object-level access là các phép kiểm khác nhau**.
- **Unit tests** bảo vệ policy, **repository tests** bảo vệ data boundary, **contract tests** bảo vệ MCP wire semantics, **integration tests** xác minh security thực.
- **MCP resources và prompts có thể làm rò dữ liệu như tools** nếu không dùng chung policy.
- **Thử cả dữ liệu được phép lẫn bị cấm**; một test deny với fixture rỗng dễ PASS giả.
- **Cơ chế bảo vệ phải hoạt động khi caller gửi MCP request trực tiếp**, không chỉ khi ChatClient chọn đúng tool.
- **Principal và tenant phải được xác thực ở từng request**, đặc biệt khi dùng executor, reactive flow hoặc một client bean nhiều user.
- **Hành động có tác dụng phụ phải kiểm quyền tại commit**, không chỉ lúc tạo proposal.
- **Không xem HTTP 200 với `isError=true` là thành công nghiệp vụ**; không tự retry mutation sau timeout.
- **Chỉ kết luận test PASS khi có evidence trên bộ dependency/transport được khóa**, không từ mô tả API.

**Câu hỏi tự kiểm tra:** `admin-b` có role `TENANT_ADMIN`, scope `orders.read` và JWT hợp lệ. Người này gửi `tools/call(name="lookup_order", arguments={"orderId":"DH-1001"})`, trong khi `DH-1001` thuộc `tenant-a`. Server có nên trả dữ liệu vì caller là admin không? **Không.** Role `TENANT_ADMIN` trong policy minh họa chỉ có hiệu lực trong **tenant-b**. Server phải từ chối theo tenant/object policy, không tiết lộ thông tin riêng của tenant-a. Test cần xác nhận thêm `admin-b` **đọc được đơn thuộc tenant-b** để chắc chắn dữ liệu và role fixture hoạt động.

## 28. Nguồn tham khảo và kiểm tra theo phiên bản

- **Model Context Protocol specification:** `tools/list`, `tools/call`, resources/prompts, authorization, transports và capability discovery theo phiên bản. https://modelcontextprotocol.io/specification
- **MCP Java SDK:** client/server APIs, adapters, request context, error handling và contract tests theo release được khóa. https://github.com/modelcontextprotocol/java-sdk
- **Spring AI — MCP Client/Server:** cấu hình MCP starters, transport, tool callback integration, resource/prompt support. https://docs.spring.io/spring-ai/reference/api/mcp/
- **Spring AI — Tool Calling:** `@Tool`, `ToolCallbackProvider`, `ChatClient` và cách tạo tool definitions. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring Security — Method Security:** role/scope-based methods và resource server/JWT. https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- **Spring Security — OAuth2 Resource Server:** kiểm issuer/JWKS/audience/token và filter chains. https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Spring Security — Testing:** `@WithMockUser`, `jwt()`, `MockMvc` và security test fixtures. https://docs.spring.io/spring-security/reference/servlet/test/
- **OWASP Authorization Cheat Sheet:** nguyên tắc deny by default, kiểm quyền theo mỗi request và kiểm thử truy cập trái phép. https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OWASP API Security Top 10:** BOLA (Broken Object Level Authorization) và các lỗi authorization khác trong API. https://owasp.org/API-Security/

**Nguyên tắc cuối:** một MCP Server an toàn không chỉ hỏi **“caller đã đăng nhập và có role đúng chưa?”** mà phải kiểm **“caller đang đại diện cho ai, trong tenant nào, có quyền trên chính record này không, và điều kiện đó có còn đúng tại thời điểm sử dụng không?”**.
