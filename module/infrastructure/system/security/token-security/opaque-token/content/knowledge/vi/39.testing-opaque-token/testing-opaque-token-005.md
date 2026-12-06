# Kiểm thử audience cho opaque access token: chứng minh token chỉ được chấp nhận tại Resource Server đích

Trong OAuth 2.0, một **access token** không chỉ cần còn hiệu lực mà còn cần **được cấp để sử dụng tại đúng tài nguyên đích**. Thuộc tính **audience (aud)** trả lời câu hỏi: *“Token này dành cho Resource Server nào?”* Một token dành cho `billing-api` có thể đang `active:true`, chứa scope `orders.read` và thuộc người dùng hợp lệ, nhưng **Orders API vẫn phải từ chối** nếu token không được cấp cho `orders-api`.

Với **opaque access token**, Resource Server (RS) không tự đọc và kiểm chữ ký payload như JWT. RS thường hỏi **Authorization Server (AS)** qua **RFC 7662 Token Introspection**; response có thể bao gồm `active`, `aud`, `scope`, `client_id`, `sub`, `exp` và `cnf` tùy AS profile. **Kiểm thử audience** phải chứng minh cả hai lớp: **AS xác minh token** và **RS áp đúng audience policy của chính mình**, kể cả lúc AS trả `active:true` cho token sai audience hoặc nhiều RS dùng chung AS/cache.

Bài thuộc chương **Testing opaque token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: học cơ chế opaque token trong OAuth 2.0, khác biệt JWT, xác minh hiệu lực qua introspection, scope, audience, expiration, revocation, caching và resilience. Nội dung tập trung sâu vào **kiểm thử audience** từ unit đến HTTP integration, cross-resource, gateway, token exchange và fault injection; không có SPECIAL_NOTE bổ sung. Ví dụ được viết cho **Java/Spring Security Servlet + Spring Boot/JUnit 5/WireMock**; cần đối chiếu API phiên bản sử dụng trước khi build trong bước QA.

> **Bất biến trọng tâm:** RS chỉ tạo authentication có thể sử dụng khi token được **AS tin cậy xác minh**, còn hợp lệ và có **audience đúng với RS theo contract**. `active:true`, `scope` đúng, `sub` khớp hoặc token có vẻ “opaque thật” **không thay được kiểm audience**. Nếu không có bằng chứng audience theo profile đang bắt buộc, **fail closed**, không tự suy từ `Host` hoặc `X-Audience` do client gửi.

## 1. Mục tiêu của bài và tiêu chí thành công

Sau bài này, người học có thể:

1. Phân biệt `aud`, `scope`, `issuer`, `client_id`, `sub`, tenant và object ownership.
2. Hiểu `aud` từ introspection là metadata do AS cấp, còn **expected audience** là policy đáng tin của RS.
3. Thiết kế fixtures token đúng audience, sai audience, đa audience, thiếu/malformed `aud` và token inactive.
4. Viết `OpaqueTokenIntrospector` decorator kiểm **exact match** cho `aud` dạng chuỗi hoặc danh sách.
5. Unit test audience guard và xác minh exception invalid token **không bị nhầm** với AS outage.
6. Chạy MockMvc qua **BearerTokenAuthenticationFilter** với token HTTP thật để bắt lỗi wiring.
7. Dùng WireMock/AS stub trả `active:true + aud sai` để chứng minh **RS chứ không chỉ AS** từ chối.
8. Thực hiện ma trận test chéo giữa Orders, Billing, Inventory và multi-resource token.
9. Test gateway, service-to-service token forwarding, Resource Indicators RFC 8707, Token Exchange RFC 8693.
10. Kiểm cache partition theo issuer/RS caller/resource, token revocation/expiration, DPoP/mTLS và fail-closed.

**Một test đạt không chỉ dựa vào HTTP status.** Đối với một negative audience case, cần kiểm:

- AS stub thực sự trả **`active:true` với `aud` khác** để cô lập kiểm audience.
- RS trả response từ chối theo contract (thường 401 Bearer `invalid_token`), không phải lỗi 404 route hoặc AS connection.
- Controller/domain service không chạy, không có database side effect.
- Không chia sẻ cached principal sai RS/caller; không log raw token hoặc introspection secret.

## 2. Audience là gì và khác scope như thế nào?

| Thuộc tính | Câu hỏi | Ví dụ | Ai xác minh? |
| --- | --- | --- | --- |
| **Audience `aud`** | Token dành cho Resource Server nào? | `orders-api` | RS so với expected resource ID đáng tin |
| **Scope `scope`** | Trong tài nguyên phù hợp, được làm gì? | `orders.read` | RS kiểm per-operation authority |
| **Issuer / AS trust** | AS nào có thẩm quyền công nhận token? | `issuer-orders` | RS routing/trust configuration |
| **Subject `sub`** | Token đại diện cho ai, nếu có? | `user-42` | RS áp principal semantics |
| **OAuth `client_id`** | Client nào được cấp token? | `sales-portal` | RS/AS theo policy client |
| **RS introspection caller** | Dịch vụ nào được AS cho phép introspect? | `orders-rs-introspection` | AS xác thực RS caller |
| **Tenant / owner** | Ai được đọc một order cụ thể? | `tenant-a` | Service/domain database |
| **Sender constraint `cnf`** | Token ràng buộc với khóa/chứng chỉ nào? | `cnf.jkt` | RS kiểm DPoP/mTLS proof mỗi request |

**Audience không phải scope.** Token có `scope=orders.read` nhưng `aud=billing-api` vẫn **không phải credential hợp lệ cho Orders**. Tương tự, token có `aud=orders-api` nhưng không có `orders.write` không thể POST cập nhật đơn hàng.

**Audience cũng không phải `Host`/hostname luôn bằng nhau.** Một AS có thể map `resource=https://api.example.test/orders` thành audience logical identifier `orders-api`. Test phải dùng **mapping AS–RS đã thống nhất**, không đoán literal bằng URL hoặc hostname.

## 3. Vì sao kiểm audience vẫn cần với opaque token?

Opaque token thường chỉ là một chuỗi khó đoán. Không thể xác minh audience theo cách:

```java
// SAI: opaque token không bắt buộc là JWT có payload JSON.
String[] parts = rawToken.split("\\.");
String aud = decodeBase64(parts[1]).get("aud");
```

Luồng đúng:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Authorization Bearer T
    RS->>AS: POST /introspect T + RS client credential
    AS-->>RS: 200 active=true, aud=billing-api, scope=orders.read
    RS->>RS: Expected audience orders-api?
    RS-->>C: 401 invalid_token (wrong resource)
    Note over RS: Không chạy Orders business handler
```

**RFC 7662** định nghĩa `active` là Boolean bắt buộc và `aud` là metadata tùy chọn của response. Nếu AS profile của RS **không trả `aud`**, test không được tự tạo giá trị và cho qua. Có hai con đường hợp lệ theo contract:

- Thỏa thuận AS luôn cung cấp audience cần thiết cho RS; khi thiếu phải từ chối theo policy.
- Có **bằng chứng tương đương từ AS có thẩm quyền**, ví dụ introspection endpoint/caller policy chỉ có thể trả active cho token dành cho resource đó; phải **kiểm contract** và chứng minh nó không bị bypass, chứ không tùy tiện bỏ kiểm.

**Đừng suy rằng mọi AS tự từ chối token sai audience tại introspection.** AS có thể trả `active:false` cho caller không được phép xem token hoặc `active:true` cùng `aud` rồi để RS thực thi chính sách.

## 4. Mô hình ba Resource Server dùng chung Authorization Server

Ví dụ hệ thương mại điện tử:

```mermaid
flowchart LR
    CLIENT["OAuth Client: sales-portal"] --> GW["API Gateway"]
    GW --> ORD["Orders RS aud=orders-api"]
    GW --> BILL["Billing RS aud=billing-api"]
    GW --> INV["Inventory RS aud=inventory-api"]
    ORD -->|"orders-rs introspection credential"| AS["Trusted Authorization Server"]
    BILL -->|"billing-rs introspection credential"| AS
    INV -->|"inventory-rs introspection credential"| AS
    ORD --> C[("L2 cache: partitioned")]
    BILL --> C
    INV --> C
    AS --> DB[("AS authoritative token/grant state")]
```

| RS | Expected audience | Route mẫu | Scope cho phép | Domain authorization |
| --- | --- | --- | --- | --- |
| **Orders** | `orders-api` | `GET /api/orders/42` | `orders.read` | Owner/tenant order |
| **Billing** | `billing-api` | `GET /api/invoices/55` | `billing.read` | Payer/invoice tenant |
| **Inventory** | `inventory-api` | `GET /api/stock/sku-100` | `inventory.read` | Warehouse/region |

**Cần test cả hướng “đúng” và “sai”:** `T_ORDER_READ` ở Orders có thể được phép; cùng token đó ở Billing **phải từ chối**, dù cả hai cùng sử dụng một AS. Nếu Billing nhận được AS active:true cho token đó, **Billing guard** phải chặn.

## 5. Ranh giới tin cậy và threat model audience confusion

| Tài sản cần bảo vệ | Attacker có thể làm gì? | Kiểm thử chặn |
| --- | --- | --- |
| Opaque bearer T_ORDERS | Sao chép token sang Billing | Wrong audience reject |
| Introspection RS credential | Dùng nhầm credential Orders cho Billing | Caller isolation |
| API gateway route | Đổi path/Host/Header để gửi token sang backend khác | Backend audience policy |
| Shared Redis introspection cache | Cache positive của Orders bị Billing dùng lại | Context key/payload isolation |
| Multi-AS routing | Gửi `X-Issuer` giả, ép RS hỏi AS lạ | Trusted issuer registry |
| Service-to-service forwarding | Orders chuyển Bearer vào Inventory | Inventory audience check/token exchange |
| Multi-audience token | Token rò từ RS A được dùng tại RS B nằm trong `aud` | AS/RS multi-resource policy, least privilege |
| Custom claims/authorities | `scope` hoặc `sub` làm lớp bảo vệ giả | Audience check trước authorization |
| AS timeout/Redis outage | Fallback không kiểm audience | Fail-closed |
| Sender-bound access token | Proof của host này dùng host khác | DPoP `htu`/mTLS certificate proof |

**Mất Bearer token không được “chữa” chỉ bằng opaque format.** Người giữ token có thể thử dùng tại RS khác; audience restriction làm giảm phạm vi reuse, nhưng **không thay được sender constraints, token confidentiality và quyền object**.

## 6. Thiết kế bộ fixture audience: có cả negative và positive

| Synthetic token | `active` | `aud` từ AS | `scope` | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `T_ORDERS_READ` | true | `orders-api` | `orders.read` | Positive tại Orders |
| `T_BILLING_READ` | true | `billing-api` | `billing.read` | Positive tại Billing, negative Orders |
| `T_INVENTORY_READ` | true | `inventory-api` | `inventory.read` | Positive Inventory |
| `T_ORDERS_WRONG_SCOPE` | true | `orders-api` | `billing.read` | Audience đúng, scope sai |
| `T_ORDERS_WRONG_AUD` | true | `billing-api` | `orders.read` | Scope “đúng tên” nhưng sai audience |
| `T_MULTI_AUD` | true | [`orders-api`, `billing-api`] | `orders.read billing.read` | Multi-audience theo policy |
| `T_AUD_MISSING` | true | không có `aud` | `orders.read` | Missing claim |
| `T_AUD_EMPTY` | true | `""` hoặc [] | `orders.read` | Empty audience |
| `T_AUD_SUBSTRING` | true | `orders-api-v2` | `orders.read` | Không match một phần |
| `T_AUD_MALFORMED` | true | số/object/mixed list | `orders.read` | Strict schema |
| `T_UNKNOWN` | false | không cần | không cần | Không để audience check nhận token inactive |
| `T_REVOKED` | false | không cần | không cần | Revoke |
| `T_EXPIRED` | false hoặc true với `exp` quá khứ theo profile | Orders hoặc khác | `orders.read` | Expiry |
| `T_CLIENT_CREDENTIALS` | true | `orders-api` | `orders.sync` | Service client không giả user |
| `T_DPOP_ORDERS` | true | `orders-api` | `orders.read` | Cần DPoP proof độc lập |

**Sử dụng token synthetic duy nhất và metadata từ AS stub**, không nhúng audience vào token string để application tự parse. Tên `T_ORDERS_READ` chỉ để test runner nhận biết mục đích; RS không được “đọc” tên này như metadata đáng tin.

**Nếu AS dùng caller-specific introspection:** cùng một token có thể cho `active:false` tại Billing và `active:true` tại Orders. Test này **khác** case cần AS trả `active:true + aud sai` để kiểm guard trong RS.

## 7. Bảng kiểm cross-resource: một token thử ở tất cả RS

Giả định AS policy chính thức cho `T_MULTI_AUD` tại hai resources; endpoints có fixture object tương thích.

| Token / endpoint | Orders GET | Orders POST | Billing GET | Billing PAY | Inventory GET |
| --- | --- | --- | --- | --- | --- |
| **T_ORDERS_READ** | **ALLOW** | 403 thiếu `orders.write` | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_BILLING_READ** | REJECT wrong aud | REJECT wrong aud | **ALLOW** | 403 thiếu `billing.pay` | REJECT wrong aud |
| **T_INVENTORY_READ** | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | **ALLOW** nếu domain policy đạt |
| **T_ORDERS_WRONG_SCOPE** | 403 thiếu read | 403 thiếu write | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_ORDERS_WRONG_AUD** | REJECT wrong aud | REJECT wrong aud | 403 thiếu Billing scope | 403 thiếu pay | REJECT wrong aud |
| **T_MULTI_AUD** | **ALLOW** | 403 thiếu write | **ALLOW** | 403 thiếu pay | REJECT wrong aud |
| **T_AUD_MISSING / T_AUD_EMPTY** | REJECT | REJECT | REJECT | REJECT | REJECT |
| **T_UNKNOWN / T_REVOKED** | 401 inactive | 401 inactive | 401 inactive | 401 inactive | 401 inactive |

**“REJECT wrong aud” không nhất thiết luôn quan sát thấy cùng AS payload.** Khi AS trả `active:false` cho wrong caller, RS reject trước khi đọc `aud`; khi AS trả `active:true` với `aud` sai, RS guard phải reject. Công khai thường dùng **401 Bearer `invalid_token`**, còn **403** thường dành token đã accepted for resource nhưng thiếu operation scope.

**Bài test audience phải khẳng định nguyên nhân:** muốn kiểm guard thì AS stub phải trả **active=true** với **wrong aud**; nếu AS trả inactive ngay từ đầu, test chỉ chứng minh inactive handling.

## 8. `aud` có thể là chuỗi hoặc danh sách — không dùng substring

Các dạng metadata:

```json
{"active": true, "aud": "orders-api", "scope": "orders.read"}
```

```json
{"active": true, "aud": ["orders-api", "billing-api"], "scope": "orders.read billing.read"}
```

Một số trường hợp **cần từ chối theo schema**:

```json
{"active": true, "aud": "orders-api-v2", "scope": "orders.read"}
```

```json
{"active": true, "aud": ["orders-api", 123], "scope": "orders.read"}
```

**Quy tắc đề xuất:**

1. Nếu `aud` là String: so **`expectedAudience.equals(actualAudience)`**.
2. Nếu là Collection<String>: validate **mọi phần tử đúng kiểu**, rồi kiểm chứa **đúng phần tử**; không cast list vô điều kiện.
3. Không dùng `String.contains`, regex bắt từ khóa hoặc split ngẫu nhiên theo dấu cách cho audience identifier.
4. Không case-fold/normalize tùy tiện; identifier audience phải được so theo **AS–RS contract**.
5. Nếu thiếu, rỗng, số, map, null hoặc list mixed types: **fail closed** khi audience bắt buộc.
6. Nếu AS profile sử dụng **URI làm audience**, so URI theo chính sách canonicalization được quy định rõ, **không tự bỏ path/port hoặc wildcard host**.

Ví dụ:

```text
expected = orders-api
actual   = orders-api-v2
=> REJECT

expected = orders-api
actual   = ["orders-api", "billing-api"]
=> MATCH về mặt audience, nhưng vẫn phải kiểm multi-audience policy

expected = orders-api
actual   = ["orders-api", 123]
=> REJECT malformed metadata
```

**“Match một phần tử” không đồng nghĩa cho phép mọi token multi-audience.** Có thể cần một policy riêng cấm nhiều recipients cho operations nhạy cảm. Test **cả membership và recipient-set policy**.

## 9. RFC 7662: introspection metadata có thể phụ thuộc RS caller

AS introspection endpoint có thể **giới hạn response theo Resource Server caller**. Cùng một token T, AS có thể trả:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-test-credential>
Content-Type: application/x-www-form-urlencoded

token=T_ORDERS_READ

HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"aud":"orders-api","scope":"orders.read","sub":"user-42"}
```

Khi **Billing** introspect cùng token bằng caller của chính mình:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Đây là **một policy hợp lệ của AS** nếu Billing không được quyền biết token đó. **RFC 7662** cho phép `active:false` khi introspection caller không được phép xem token, và không yêu cầu AS tiết lộ thêm chi tiết. Không suy “token đã revoke toàn cục” từ một RS caller nhận `active:false`.

**Test cần xác minh:**

- Orders dùng đúng credential `orders-rs-introspection`; Billing dùng `billing-rs-introspection`.
- Nếu Billing caller credential sai và AS trả **HTTP 401**, đó là **lỗi RS caller authentication** — khác `HTTP 200 active:false`.
- Billing không được “retry credential Orders” để lấy dữ liệu token.
- Cache record của Orders **không tái dùng** cho Billing; introspection metadata có thể khác nhau theo caller/RS policy.
- Positive test Order AS active:true **và** negative test Billing AS active:true nhưng aud sai đều cần tồn tại để kiểm hai lớp.

## 10. RFC 8707 Resource Indicators: kiểm audience từ lúc cấp token

**Resource Indicators for OAuth 2.0 (RFC 8707)** định nghĩa tham số `resource` cho biết protected resource đích khi xin token.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <test-oauth-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.test%2Forders
```

AS có thể map URI `https://api.example.test/orders` thành `aud=orders-api`. **Không phải AS nào cũng dùng literal resource URI làm `aud`**, và không phải AS nào cũng hỗ trợ RFC 8707. Test issuance contract cần xác định mapping và authorization policy.

| Token request | Expected AS behavior | Expected RS behavior |
| --- | --- | --- |
| `resource=.../orders` + `orders.read` | Cấp token đúng Orders nếu client có quyền | Orders tiếp tục scope/object; Billing deny |
| `resource=.../billing` + `billing.read` | Cấp token đúng Billing | Billing tiếp tục; Orders deny |
| `resource=.../unknown` | Reject `invalid_target` nếu target không được AS chấp nhận | Không có token “all resources” |
| `resource=.../orders` + `billing.pay` | Reject combination nếu không hợp policy | Không tự chấp nhận vì scope string có tên |
| Hai `resource` parameters | AS áp multi-resource issuance policy | RS áp exact recipients policy |
| Client không được phép xin Billing | AS deny resource/grant | Không lộ token có Billing audience |

**Đừng chỉ test AS phát một chuỗi access token**. Với opaque token phải introspect token được cấp, kiểm AS metadata đúng target rồi gọi đúng/sai Resource Server.

## 11. Phân biệt token “đúng audience” với token “được phép thao tác”

Ví dụ token:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42",
  "client_id": "sales-portal"
}
```

**Một chuỗi kiểm tra có thứ tự logic:**

```mermaid
flowchart TD
    REQ["Bearer token request"] --> INT{"AS verified active?"}
    INT -- "Không" --> I401["401 invalid_token"]
    INT -- "Không thể xác minh" --> AVAIL["No Authentication; dependency failure"]
    INT -- "Có" --> AUD{"aud matches trusted expected resource?"}
    AUD -- "Không" --> I401
    AUD -- "Có" --> EXP{"exp/nbf/issuer/binding policy passed?"}
    EXP -- "Không" --> I401
    EXP -- "Có" --> SCOPE{"Scope phù hợp endpoint?"}
    SCOPE -- "Không" --> A403["403 insufficient_scope"]
    SCOPE -- "Có" --> TEN{"Đúng tenant/object owner?"}
    TEN -- "Không" --> D403["403/404 domain policy"]
    TEN -- "Có" --> OK["Execute business handler"]
```

**Không dùng kết quả 403 để chứng minh audience check đã chạy.** Nếu token sai audience **và** sai scope, RS có thể trả 403 do check scope trước, còn guard audience chưa được gọi. Để kiểm chính xác, tạo token sai aud nhưng scope “đúng” cho operation, AS active:true; khi đó **audience guard phải là nguyên nhân deny**.

**Hạn chế public diagnostics:** không nên trả “token này thuộc billing-api” trong error detail; trả Bearer `invalid_token` hoặc generic denial theo contract và audit nội bộ bằng category đã giảm dữ liệu.

## 12. Java: viết AudienceCheckingIntrospector fail-closed

Spring Security Servlet cung cấp interface `OpaqueTokenIntrospector`. Có thể bọc delegate AS introspector để áp audience policy:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Missing expected audience");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !matches(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Invalid token for resource");
        }
        return verified;
    }

    private boolean matches(Object rawAudience) {
        if (rawAudience instanceof String one) {
            return expectedAudience.equals(one);
        }
        if (rawAudience instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String str) || str.isBlank()) {
                    return false; // Không chấp nhận list sai kiểu.
                }
            }
            return values.contains(expectedAudience);
        }
        return false; // Missing/unknown/malformed => fail closed.
    }
}
```

**Giới hạn của mã trên:** đây là **membership guard**, không thực thi một policy cấm multi-audience hoặc map issuer/exp/DPoP/mTLS. Muốn **single-recipient only**, thêm validation `values.size() == 1` hoặc allowlist recipient set theo AS/operation profile; viết tests tương ứng.

**Quan trọng:** delegate đã xác minh `active` qua AS. Không dùng guard này với dữ liệu lấy từ request header hay cache record chưa kiểm provenance. `BadOpaqueTokenException` cho **wrong audience** là quyết định từ chối token ở tầng authentication/admission; không dùng exception này cho AS timeout/TLS/RS caller credential sai.

## 13. Unit tests: đúng audience, sai audience, substring, list, null

Ví dụ JUnit 5 dùng principal synthetic thay vì token JWT:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceCheckingIntrospectorTest {

    private OpaqueTokenIntrospector fromAudience(Object aud) {
        return token -> {
            Map<String, Object> attrs = new HashMap<>();
            attrs.put("sub", "user-42");
            if (aud != null) attrs.put("aud", aud);
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42", attrs, List.of());
        };
    }

    @Test
    void exactSingleAudienceAccepted() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience("orders-api"), "orders-api");
        assertEquals("user-42", guard.introspect("T_ORDER").getName());
    }

    @Test
    void wrongAudienceRejected() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience("billing-api"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_BILL"));
    }

    @Test
    void substringMustNotMatch() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience("orders-api-v2"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_SUBSTRING"));
    }

    @Test
    void arrayContainsExpectedAudience() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience(List.of("orders-api", "billing-api")),
            "orders-api");
        assertNotNull(guard.introspect("T_MULTI"));
    }

    @Test
    void malformedArrayWithIntegerRejected() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience(List.of("orders-api", 7)), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_BAD_SCHEMA"));
    }

    @Test
    void missingAudienceRejected() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience(null), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_NO_AUD"));
    }

    @Test
    void emptyExpectedAudienceRejectedAtConstruction() {
        assertThrows(IllegalArgumentException.class, () ->
            new AudienceCheckingIntrospector(
                fromAudience("orders-api"), ""));
    }
}
```

### Bổ sung những case không nên bỏ

- Empty string, whitespace-only, empty list, map, Boolean, number, nested list, list chứa null.
- `aud` URI với path hoặc port khác; không tự bỏ `/admin` hoặc port.
- Cùng prefix audience nhưng khác tenant/region/staging.
- Delegate ném `BadOpaqueTokenException`: guard **không** chuyển sang success.
- Delegate ném `OAuth2IntrospectionException` vì AS outage: guard **không** chuyển thành wrong-audience 401.
- `expectedAudience` cấu hình rỗng phải fail fast lúc startup.

**Đây là unit test logic guard**, chưa chứng minh Spring đã inject guard vào Bearer filter, cũng chưa kiểm HTTP AS. Hai việc đó thuộc component/integration tests.

## 14. Unit test ngoại lệ: token inactive và AS outage không được bị trộn

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceGuardExceptionTest {
    @Test
    void inactiveTokenPropagates() {
        OpaqueTokenIntrospector inactive = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var guard = new AudienceCheckingIntrospector(inactive, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_INACTIVE"));
    }

    @Test
    void asOutageIsNotWrongAudience() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS unavailable");
        };
        var guard = new AudienceCheckingIntrospector(unavailable, "orders-api");
        var error = assertThrows(OAuth2IntrospectionException.class,
            () -> guard.introspect("T_UNVERIFIED"));
        assertFalse(error instanceof BadOpaqueTokenException);
    }
}
```

**Lý do:** AS `HTTP 200 active:false` là kết luận token không được công nhận; AS HTTP 401 do **RS introspection credential** sai, timeout hoặc 5xx **không đưa ra verdict** về token. Resource Server phải **không cấp quyền**, nhưng không nên gắn nhãn user token expired/revoked nếu chưa có bằng chứng.

## 15. Spring Boot: cấu hình expected audience không lấy từ request

Ứng dụng Orders mẫu:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
app:
  security:
    expected-audience: orders-api
```

Billing có `expected-audience: billing-api` và caller credential riêng nếu AS policy cho phép. **Đừng sao chép YAML Orders sang Billing rồi chỉ đổi port**.

**Phân biệt ba danh tính**:

- OAuth client được cấp access token, ví dụ `sales-portal`.
- **RS introspection client** hỏi AS, ví dụ `orders-rs-introspection`.
- **Expected audience** của resource, ví dụ `orders-api`.

Chúng có thể là ba định danh khác nhau. `client_id` trong introspection metadata thường nói về **OAuth client**, không nhất thiết trùng credential RS dùng để introspect. Không so `aud` với `client-id` của RS một cách mặc định.

## 16. Bean wiring: SpringOpaqueTokenIntrospector + audience guard

Một cấu hình mẫu theo Spring Security bản hỗ trợ `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (6.5+; kiểm API theo BOM thực):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new AudienceCheckingIntrospector(
            asDelegate, expectedAudience);
    }
}
```

**Cảnh báo về wiring:** nếu có nhiều `OpaqueTokenIntrospector` beans hoặc `SecurityFilterChain` gọi `.introspector(other)`, Spring có thể sử dụng một implementation **không có audience guard**. Không coi code hiện diện trong source là bằng chứng đã chạy; **HTTP integration test phải chứng minh request thực sự qua guard**.

**Không log** `rsClientSecret` hay request body introspection chứa raw token. Nếu stack Spring WebFlux/reactive hoặc phiên bản cũ, API khác; giữ nguyên **bất biến security**, dùng cách wiring tương ứng.

## 17. SecurityFilterChain: scope authorization chạy sau token admission

Ví dụ Orders API:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityChain {
    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            // Chỉ dành Bearer-only stateless APIs, không áp cho cookie BFF.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Chỉ có `hasAuthority("SCOPE_orders.read")` không đảm bảo đúng audience.** Audience guard phải ở **introspection/token admission**; scope/tenant/object authorization phải được kiểm sau khi credential đã được RS công nhận. **CSRF** cần theo kiến trúc: Bearer-only stateless API có thể disable, nhưng cookie-authenticated endpoints cần bảo vệ CSRF.

## 18. HTTP semantics cần assert: 401 audience sai khác 403 thiếu scope

Một request sai audience:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer T_BILLING_READ

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Một request đúng audience nhưng thiếu scope:

```http
POST /api/orders/42/approve HTTP/1.1
Host: orders.example.test
Authorization: Bearer T_ORDERS_READ

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
```

**Đây là API contract minh họa**, không phải bảo đảm mọi Spring Security version tự thêm `realm`/`scope`/`Cache-Control` như ví dụ. Cần cấu hình entry point/denied handler nếu project muốn header cụ thể và test response thực.

| Failure | Tầng quyết định | Status thường dùng |
| --- | --- | --- |
| Không token | Authentication chưa có credential | 401 Bearer challenge, thường không `invalid_token` |
| AS `active:false` | Token inactive | 401 `invalid_token` |
| AS active=true, audience không khớp RS | Token không hợp lệ cho resource | Thường 401 `invalid_token` |
| Token đúng audience, thiếu operation scope | Authorization | 403 `insufficient_scope` |
| Token đúng audience/scope, sai owner/tenant | Business authorization | 403/404 theo policy |
| Duplicate/malformed Authorization | Invalid request transport | 400 `invalid_request` theo strict resolver |
| AS timeout/401 RS-caller/5xx và cache miss | Verification unavailable | Fail-closed, custom 5xx/503 |

**Đừng lấy HTTP status như một oracle cho nội dung nội bộ**: AS có thể trả active:false cho caller không được quyền xem token, trong khi RS chỉ hiển thị invalid token. Audit nên ghi **error category đã giảm dữ liệu**, không xuất token hoặc issuer nội bộ vào error_description.

## 19. MockMvc: test Bearer HTTP thật, không chỉ dựng sẵn principal

Spring Security Test cho phép:

```java
// Hữu ích để test controller authorization, nhưng không kiểm introspection!
mvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))));
```

`with(opaqueToken())` **chèn Authentication giả** vào test, bỏ qua quá trình token được resolve, introspect và audience guard. Một test xanh với cách này **không chứng minh API đã bảo vệ audience**.

Để test audience, gửi **HTTP Bearer header** qua filter chain:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Fragment: mvc thuộc @SpringBootTest + @AutoConfigureMockMvc;
// test context dùng custom AudienceCheckingIntrospector.
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer T_BILLING_READ"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "WWW-Authenticate", containsString("invalid_token")));
```

**Test này chưa độc lập đủ** nếu không chứng minh fake/AS stub thực sự trả `active:true, aud=billing-api`. Nếu ứng dụng trả 401 vì route không match, thiếu test bean hoặc AS client secret sai, audience guard **chưa chắc đã được kiểm**. Vì vậy, cần test component dưới đây với **verified stub behavior**.

## 20. Test Spring component với test-only introspector và filter chain

Ví dụ triển khai một test-only delegate theo token synthetic; cố ý cho một token có scope Orders nhưng audience Billing:

```java
package example.security;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(AudienceHttpComponentTest.TestAsDelegate.class)
class AudienceHttpComponentTest {
    @Autowired MockMvc mvc;
    @Autowired AtomicInteger asCalls;

    @TestConfiguration
    static class TestAsDelegate {
        @Bean AtomicInteger asCalls() {
            return new AtomicInteger();
        }

        @Bean @Primary
        OpaqueTokenIntrospector policyAwareIntrospector(AtomicInteger asCalls) {
            OpaqueTokenIntrospector fakeAs = token -> {
                asCalls.incrementAndGet();
                return switch (token) {
                    case "T_BILLING_READ" -> principal("billing-api", "orders.read");
                    case "T_ORDERS_READ" -> principal("orders-api", "orders.read");
                    default -> throw new BadOpaqueTokenException("Inactive");
                };
            };
            return new AudienceCheckingIntrospector(fakeAs, "orders-api");
        }

        private static DefaultOAuth2AuthenticatedPrincipal principal(
                String aud, String scope) {
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", aud, "scope", scope),
                List.of(new SimpleGrantedAuthority("SCOPE_" + scope)));
        }
    }

    @Test
    void wrongAudienceDeniedBeforeBusinessLogic() throws Exception {
        int before = asCalls.get();
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING_READ"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "WWW-Authenticate", containsString("invalid_token")));
        org.junit.jupiter.api.Assertions.assertEquals(
            before + 1, asCalls.get());
    }
}
```

**Đây là component example có điều kiện**, không thay thế kiểm integration production:

- Nếu application khai báo sẵn `OpaqueTokenIntrospector` bean và Spring Boot không cho override beans, test phải **thay wiring bằng test configuration rõ ràng** thay vì thêm trùng tùy tiện. `@Primary` không thể thay thế bean mà `SecurityFilterChain` gắn trực tiếp qua `.introspector(other)`.
- `asCalls` đếm delegate chỉ đúng khi không có cache/bulkhead can thiệp; dùng test context isolation hoặc reset state theo từng case.
- Route `/api/orders/42` thuộc đúng protected matcher; kiểm positive companion case với T_ORDERS_READ và fixture owner để tránh 401 do app startup/routing sai.
- Nếu handler controller chạy trước khi authentication thất bại thì test status chưa đủ; cần spy/DB state assertion.
- Khi `scope` được map từ AS theo thư viện, test production mapper riêng; fake principal ở đây tự gắn authority để cô lập kiểm audience.

## 21. AS-stub integration: chứng minh AS trả active=true nhưng `aud` sai

Một **WireMock** stub giúp đi qua HTTP introspection:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AudienceAsStubIntegrationTest {
    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void configureAs(DynamicPropertyRegistry p) {
        p.add("spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        p.add("spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        p.add("spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        p.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void resetAs() { AS.resetAll(); }

    @AfterAll
    static void stopAs() { AS.stop(); }

    @Test
    void activeTokenWithWrongAudienceGets401() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILLING_READ"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"billing-api\","
              + "\"scope\":\"orders.read\",\"sub\":\"user-42\","
              + "\"exp\":1999999999}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING_READ"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILLING_READ"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void inactiveTokenStillFailsWithoutAudienceMetadata() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Điểm cốt lõi:** trong test sai audience, **AS trả `active:true`** và scope `orders.read`. Nếu Orders từ chối vì **aud=billing-api**, test đang nhắm đúng ranh giới audience; không phải do AS trả inactive hoặc thiếu scope.

**Các caveats để test đáng tin:**

1. `SpringOpaqueTokenIntrospector`/custom bean phải thật sự đọc URI và credentials từ `@DynamicPropertySource`; một bean hardcode AS khác sẽ khiến stub không nhận request.
2. `contains("token=...")` là matcher minh họa; kiểm chính xác **form-url-encoded field** và token type ở contract test, tránh substring false positive.
3. `Basic .+` chỉ kiểm scheme; test riêng xác minh **RS caller credential test-only đúng**, không dump Basic secret vào artifacts.
4. Có thể có cache; dùng namespace và synthetic tokens mới để đảm bảo AS thực sự nhận request.
5. Cần companion positive test `T_ORDERS_READ` để chứng minh route/fixture hợp lệ, tránh false confidence khi tất cả đều trả 401.
6. Các assertions HTTP chi tiết `WWW-Authenticate`/`Cache-Control` cần dựa trên handler thực, không tự suy default framework.

## 22. Integration test dương: audience đúng nhưng vẫn phải qua scope và owner

Sau negative wrong-audience test, hãy tạo token active đúng audience:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42",
  "client_id": "sales-portal",
  "exp": 1999999999
}
```

Rồi kiểm ba cases:

| Request | Condition | Expected |
| --- | --- | --- |
| GET `/api/orders/42` | Order 42 thuộc user-42/tenant đúng | Có thể **200** |
| POST `/api/orders/42` | Token chỉ có `orders.read` | **403**, thiếu write |
| GET `/api/orders/99` | Order 99 thuộc user/tenant khác | **403/404** theo domain policy |

**Việc GET 42 trả 200 không đủ** nếu business handler không kiểm object owner. Audience là **lớp token admission**; scope và object authorization là các lớp khác, cần test riêng.

Ví dụ đối chiếu scope:

```java
// Fragment sau khi AS stub trả đúng aud=orders-api.
mvc.perform(post("/api/orders/42")
        .header("Authorization", "Bearer T_ORDERS_READ"))
    .andExpect(status().isForbidden());
```

**Không coi một status 403 vì object chưa tồn tại là bằng chứng scope guard đã chạy**. Với mỗi test, điều khiển fixtures để lỗi phát sinh **đúng lớp mong muốn**.

## 23. Kiểm thử business side effect khi token sai audience

Giả sử request POST update order bằng T_BILLING_READ. Test cần bảo đảm order **không bị thay đổi**:

```java
// Fragment minh họa: test database và repository được fixture trước.
@Test
void wrongAudienceMustNotUpdateOrder() throws Exception {
    var before = orderRepository.findSnapshot(42L);

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_BILLING_READ"))
        .andExpect(status().isUnauthorized());

    var after = orderRepository.findSnapshot(42L);
    assertEquals(before, after);
}
```

**Đây là fragment tích hợp với repository tùy hệ thống**; test runner cần đăng ký route `POST /api/orders/42/approve` với đúng policy, và `findSnapshot` là test helper do dự án định nghĩa.

Các assertions mạnh hơn:

- Controller method không được gọi (service spy/mock verification).
- DB row/version không đổi.
- Không có event `order.approved` xuất ra queue.
- Không tạo side effects gián tiếp như gửi email/payment.
- Nếu upstream gateway trả 401 nhưng backend vẫn xử lý, E2E test phải phát hiện qua side-effect record.

**Một “401 đẹp” không thể bù cho authorization bypass đã thực hiện business transaction.**

## 24. Cross-RS contract runner: không test mỗi service một mình

Chạy **ít nhất hai ứng dụng/contexts thật** với AS stub chung nhưng cấu hình khác:

```yaml
resources:
  orders:
    baseUrl: http://orders-test:8080
    expectedAudience: orders-api
    introspectionCaller: orders-rs-test
    readPath: /api/orders/42
  billing:
    baseUrl: http://billing-test:8080
    expectedAudience: billing-api
    introspectionCaller: billing-rs-test
    readPath: /api/invoices/55
testVectors:
  - token: T_ORDERS_READ
    target: orders
    expectHttp: 200
  - token: T_ORDERS_READ
    target: billing
    expectHttp: 401
  - token: T_BILLING_READ
    target: billing
    expectHttp: 200
  - token: T_BILLING_READ
    target: orders
    expectHttp: 401
```

**Đây là một manifest test runner tự định nghĩa**, không phải property Spring Boot tự hiểu. Runner phải biết token fixtures, route fixtures, AS caller credentials và assertions side effect.

Pseudocode để tránh ảo tưởng một test “trong Orders JVM” đã bao phủ Billing:

```text
for each testVector in crossResourceMatrix:
    targetRs = startedService(testVector.target)
    asStub.setResponse(token=testVector.token, caller=targetRs.asCaller)
    response = HTTP.request(targetRs.baseUrl + targetRs.readPath,
                            Authorization="Bearer " + testVector.token)
    assert response.status == testVector.expectHttp
    assert asStub.wasCalledBy(targetRs.asCaller)
    assert targetRs.authenticationAudit.isConsistentWithDecision()
    assert forbiddenBusinessSideEffects == 0
```

**AS stub có thể trả caller-specific metadata**, nên test matrix phải phân biệt:

- **Test issuer/AS caller filtering:** Billing caller nhận `active:false` và từ chối.
- **Test audience guard:** Billing caller nhận `active:true` nhưng `aud=orders-api` và từ chối.
- **Test đúng audience:** Billing caller nhận `active:true + aud=billing-api` và tiếp tục domain policy.

**Khi dùng cùng một AS stub cho nhiều services**, cô lập request journals/stubs theo caller/token để tránh test race hoặc cross-contamination khi chạy parallel.

## 25. Token multi-audience: không đồng nghĩa an toàn với mọi operation

Một token có:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read billing.read",
  "sub": "user-42"
}
```

**Theo RFC 8707**, multi-resource/multi-audience có thể tồn tại tùy AS policy, nhưng Bearer token được nhiều resources chấp nhận **mở rộng blast radius** nếu một RS hay token bị compromise. **Đừng viết một test mặc định tất cả multi-audience tokens đều hợp lệ**.

| Policy | Input | Expected |
| --- | --- | --- |
| RS cho phép multi-aud của một trusted AS | `aud=[orders-api,billing-api]` | Membership match ở Orders/Billing; vẫn kiểm scope |
| RS chỉ cho phép single-recipient token | `aud=[orders-api,billing-api]` | Reject theo audience recipient-set policy |
| Multi-aud nhưng thiếu `billing.read` | Billing GET | 403 nếu token được chấp nhận về aud |
| Multi-aud nhưng có `billing.pay` không được AS cấp chính đáng | AS issuance | AS deny hoặc giới hạn scopes |
| `aud=[orders-api,thirdparty-api]` có unknown recipient | High-risk policy cấm | Reject, dù Orders có trong list |
| Scope trùng tên `read` ở hai RS | Multi-aud `scope=read` | Không suy quyền trên cả hai nếu contract không rõ |
| Same token bị leak ở Orders | Trình lại Billing, Billing cũng là aud | Billing có thể nhận Bearer, nên kiểm AS trust/restriction và sender constraint |

**Một positive unit test `values.contains(expectedAudience)` chỉ chứng minh membership**, không chứng minh multi-audience issuance/trust policy. Tách test recipient-set policy và tài liệu hóa quyết định kiến trúc.

## 26. Token forwarding và RFC 8693 Token Exchange

Một sai lầm phổ biến:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant B as Billing API
    C->>O: Bearer T_ORDER (aud=orders-api)
    O->>O: Introspect and accept
    O->>B: Forward same Bearer T_ORDER
    B->>B: aud != billing-api
    B-->>O: 401 invalid_token
```

**Orders được phép nhận T_ORDER không có nghĩa Orders được chuyển token đó tới Billing**. Test cần phủ direct forwarding **phải bị từ chối**.

Nếu nghiệp vụ yêu cầu Orders gọi Billing thay mặt user, **RFC 8693 Token Exchange** cung cấp mô hình xin token mới:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-test-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=T_ORDERS_READ&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Fapi.example.test%2Fbilling&scope=billing.read
```

AS **chỉ** cấp `T_BILLING_DELEGATED` nếu client/service có quyền exchange, subject token hợp lệ và requested resource/scope được policy chấp nhận. Test:

1. AS trả token mới có `aud=billing-api`, scope tối thiểu và actor/subject semantics đúng.
2. Billing từ chối original `T_ORDERS_READ`.
3. Billing có thể chấp nhận exchanged token khi AS active và đủ domain authorization.
4. Orders không dùng được exchanged token nếu `aud` chỉ là Billing.
5. AS từ chối exchange khi Orders caller không có quyền hoặc yêu cầu scope vượt mức.
6. **Revoke original không mặc định tự revoke derived token theo RFC 8693**; test vòng đời theo AS contract.

**Không giả định AS đã hỗ trợ Token Exchange hoặc “fallback forwarding”** khi exchange endpoint trả lỗi.

## 27. Gateway, reverse proxy và đường tắt backend

```mermaid
flowchart LR
    CLIENT["Internet client"] --> EDGE["TLS/API Gateway"]
    EDGE --> ORD["Orders RS"]
    EDGE --> BILL["Billing RS"]
    CLIENT -. "attempt direct backend" .-> BILL
    EDGE -. "trusted assertion if configured" .-> BILL
```

**Hai mô hình hợp lệ cần kiểm khác nhau**:

- **Backend tự introspect Bearer:** mỗi RS nhận token và kiểm AS, audience, scope, object.
- **Gateway xác thực rồi truyền signed/trusted assertion:** backend **phải xác minh** nguồn tin cậy, audience của assertion, expiration và kênh bảo vệ, không chỉ tin `X-Authenticated-User` do client tự khai. Đây là authentication contract **khác**, không được dùng như lý do tự động bỏ audience.

Negative E2E tests:

| Tấn công/hỏng cấu hình | Kết quả cần chứng minh |
| --- | --- |
| Token Orders gọi Billing qua gateway | Billing không được cho phép |
| Token Orders gọi trực tiếp Billing backend | Không bypass authn/aud |
| Client thêm `X-Audience: billing-api` | Không đổi expected resource |
| Client thêm `X-Authenticated-User: admin` | Không tự có authenticated principal |
| Gateway đổi path prefix hoặc `Host` | RS vẫn dùng trusted audience config |
| Redirect từ Billing sang external host | Không tự forward Bearer token đến host ngoài |
| Duplicate `Authorization` fields | Reject ambiguous credential |
| Gateway gộp nhiều Bearer fields theo cách khác backend | Test phát hiện inconsistent parser |
| API gateway trả 401 nhưng backend đã ghi DB | Test fail qua side effect |

**Chỉ kiểm gateway 401 chưa đủ** nếu backend chạy thiếu guard. Kiểm **direct backend** (trong môi trường kiểm thử được phép) và cả đường trusted assertion khi dùng.

## 28. Multi-AS/issuer routing: opaque token không tự cho biết issuer

Giả sử hai AS:

```text
Issuer A: https://auth-a.example.test
Issuer B: https://auth-b.example.test
Orders RS tin Issuer A theo tenant/trust mapping đáng tin.
Billing RS tin Issuer B theo policy riêng.
```

**Opaque token không có header/payload issuer đáng tin có thể tự decode như JWT**, nên **không được** quyết định AS bằng:

- Header `X-Issuer`/`X-AS-URL` do client gửi.
- Token prefix `opq_a_` chưa được thiết kế và xác thực bởi AS contract.
- Thử cùng raw Bearer token tuần tự ở **tất cả AS** đến khi một AS trả active:true.
- Dựa trên `sub` hoặc client_id do client khai để chọn issuer.

| Test | Expected |
| --- | --- |
| Token issuer A vào RS chỉ tin issuer B | Không bypass trust dù token active tại A |
| Client gửi `X-Issuer: https://evil.example` | Không có SSRF/introspection credential exfiltration |
| AS A outage | Không gửi T sang AS B “thử tạm” |
| Hai AS có cùng token string synthetic | Cache phải tách trusted issuer |
| AS caller credential của A dùng tại B | Reject/config alert |
| AS A active:false | Không suy T revoked tại issuer B |
| Trusted routing quyết định AS A | Only AS A được gọi với token T |

**Nếu một hệ thống thực sự hỗ trợ multi-AS**, cần trusted server-side mapping/registry hoặc thiết kế token exchange để resolve issuer. Test cả chọn đúng và **không gửi token sai trust boundary**.

## 29. Cache introspection: test không reuse positive của RS khác

Nhiều pod/RS cùng dùng Redis có thể cache **verified introspection result**. Với audience, đây là một bề mặt rủi ro lớn: **metadata đã xác minh cho Orders không tự hợp lệ cho Billing**.

Một key namespace khuyến nghị:

```text
cacheKey = (
  trustedIssuerId,
  authenticatedIntrospectionCallerId,
  expectedResourceId,
  policyProjectionVersion,
  HMAC-SHA256(cacheKeySecret, rawOpaqueAccessToken)
)
```

**Vì sao phải có `expectedResourceId` ngay cả khi có RS caller?** Hai RS có thể vô tình dùng chung introspection credential. Caller ID giống nhau **không cho phép** tái sử dụng cached authorities giữa hai API. Payload cũng cần kiểm issuer, caller, resource/policy, absolute expiry và integrity trước khi dựng principal.

| Cache test | Expected |
| --- | --- |
| Orders warm T_ORDERS_READ positive | Redis lưu metadata đúng Orders context |
| Billing đọc cùng raw token | Không hit Orders projection/authorities |
| Orders/Billing dùng cùng caller ID do misconfiguration | Cache vẫn tách expectedResourceId |
| Cùng token khác AS issuer | Không cross-issuer hit |
| Policy version mới | Không đọc authorities projection cũ trái policy |
| T1/T2 cùng `sub` nhưng aud khác | Khóa khác token fingerprint |
| Cache value `aud=billing-api` được trả cho Orders | Audience guard vẫn reject |
| Cache value thiếu `aud` | Không tạo principal |
| Positive record hết TTL/`exp` | Miss → AS revalidate hoặc fail closed |
| Redis timeout/AS khỏe | Direct introspect nếu cache chỉ optimization |
| Redis + AS cùng outage | Không tự cấp quyền |

**Không dùng raw token làm Redis key**. HMAC token fingerprint giảm nguy cơ key lộ credential, nhưng không tự bảo vệ payload; Redis cần TLS/ACL, strict value schema và integrity safeguards phù hợp. Không dùng fingerprint làm public log/metrics labels.

**RFC 7662:** khi có `exp`, không cache result vượt `exp`. TTL còn phải nằm trong **revocation SLO**; không reset TTL trên mỗi cache hit.

## 30. Audience và thời gian: expiry, revocation, cache race

Một token được cấp audience đúng **không có nghĩa nó còn active mãi**. Test theo thời gian:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS
    participant CACHE as Distributed Cache
    participant AS as AS
    C->>RS: T_ORDERS_READ
    RS->>AS: Introspect
    AS-->>RS: active=true aud=orders-api exp=...
    RS->>CACHE: positive record + bounded TTL
    AS->>AS: Revoke T_ORDERS_READ
    C->>RS: Reuse token during TTL
    RS->>CACHE: Cache hit if still valid
    Note over RS: May allow only within approved revoke SLO
    C->>RS: Reuse token after TTL/invalidation
    RS->>AS: Introspect again
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Các tests cần tách:**

1. **Wrong audience** bị reject ngay cả khi positive cache active trong TTL (cache value aud mismatch).
2. **Correct audience, expired token** không được chấp nhận khi `exp` đã qua dù Redis key chưa hết hạn.
3. **Revoke** có thể tạo bounded stale window nếu positive cache chưa invalidate; đo đúng SLO.
4. **In-flight introspection** trả active trước revoke nhưng ghi cache sau invalidation có thể tạo **stale fill**. Nếu policy yêu cầu, test **generation/tombstone/CAS**.
5. **Cache key chính sách sai** có thể chuyển kết quả AS caller A sang RS B ngay cả khi event revoke hoạt động.
6. **AS unavailable sau cache expiry** không cho dùng stale positive hoặc coi token vẫn active.
7. **Negative cache `active:false`** phải có TTL/admission/rate limits; không cache AS timeout thành token inactive.

**Audience test đạt ở t=0 chưa đủ chứng minh revocation/expiry test đạt ở t>0**. Tách hai trục và test kết hợp để phát hiện lỗi sau thay code caching.

## 31. DPoP/mTLS: correct audience không thay sender proof

Opaque token có thể sender-constrained:

- **DPoP (RFC 9449):** introspection metadata thường mang `cnf.jkt`, ánh xạ token với public-key thumbprint. Client gửi `Authorization: DPoP <token>` và proof JWT riêng; RS kiểm `htm`, `htu`, `iat`, `jti`, `ath`, nonce nếu bắt buộc và ký bằng khóa tương ứng.
- **mTLS certificate-bound (RFC 8705):** metadata `cnf["x5t#S256"]`; RS so thumbprint token với **client TLS certificate đã được xác minh**.

**Ba lớp phải kiểm độc lập:**

```text
1. AS verified token active
2. Token aud matches this Resource Server
3. Sender proof valid for this particular HTTP request

If any step fails => deny; no fallback to plain Bearer.
```

| Token/proof | Audience | Expected |
| --- | --- | --- |
| DPoP token active, proof đúng | Orders | Có thể tiếp tục scope/object check |
| DPoP token active, proof thiếu | Orders | Reject; không downgrade |
| DPoP token active, proof `htu` trỏ Billing | Orders | Reject proof dù audience đúng |
| DPoP proof `ath` không khớp token | Orders | Reject proof |
| DPoP `jti` replay | Orders | Reject replay theo policy |
| DPoP token active, proof đúng Orders nhưng `aud=billing-api` | Orders | **Reject wrong audience** |
| mTLS token active, cert khớp nhưng `aud=billing-api` | Orders | Reject wrong audience |
| mTLS token active, aud đúng nhưng cert khác `cnf` | Orders | Reject binding |
| Token active, fake `X-Client-Cert` header | Orders | Không tin header từ Internet |
| Token inactive, proof valid | Orders | Reject token inactive |

**DPoP không tự có trong Bearer-only `opaqueToken()` config.** Không test bằng cách chỉ đặt `cnf.jkt` vào fake principal: cần filter/validator DPoP thật, proof signing key synthetic, replay store, external URL normalization qua proxy. RFC 9449 có error/challenge semantics riêng, nên đừng ép mọi proof error thành `invalid_token` nếu contract không quy định.

**mTLS sau TLS termination** cần trusted gateway assertion được bảo vệ, strip headers do client khai và verify binding tại đúng hop. Test cả đường đi trực tiếp backend, không chỉ gateway route.

## 32. AS outage, Redis outage, circuit breaker: “không kiểm được” khác “audience sai”

**Một Resource Server không có bằng chứng từ AS không được suy token audience đúng hay sai.** Tương tự, AS introspection trả HTTP 401 vì credential **của RS** sai không phải user token sai audience.

| AS/cache state | Có trusted `aud` không? | Behavior cần test |
| --- | --- | --- |
| AS 200 active=true, aud=Orders | Có | Áp scope/domain auth |
| AS 200 active=true, aud=Billing tại Orders | Có, sai | Reject wrong audience |
| AS 200 active=false | Token không được AS công nhận | Reject invalid token |
| AS HTTP 401 do RS client secret sai | **Không có verdict** | Không tạo principal; dependency error |
| AS 5xx/timeout/TLS error | **Không có verdict** | Fail-closed, custom 5xx/503 nếu cấu hình |
| Circuit breaker OPEN, cache miss | Không | Không tạo principal |
| Circuit OPEN, cache hit còn absolute TTL hợp lệ | Cache verified evidence trong policy | Vẫn kiểm audience/expiry/scope/object |
| Redis timeout, AS healthy | Có thể introspect trực tiếp | Dùng AS nếu Redis chỉ optimization |
| Redis timeout khi Redis là mandatory revoke ledger | Không đủ trusted evidence | **Không bypass ledger**, fail closed |
| Redis và AS đều down | Không | Không tạo principal |
| Positive cache hết TTL, AS down | Không có evidence còn hạn | Không stale-extend |

**Test nên assert cả exception category và user-visible response.** Có thể dùng `OAuth2IntrospectionException` cho dependency error, mapped thành `AuthenticationServiceException` trong provider theo version; muốn trả `503 verification_unavailable` phải custom handler và fault test. Đừng ném `BadOpaqueTokenException` cho AS timeout vì nó gây 401 invalid token giả.

**Retry/bulkhead**: khi nhiều RS đồng thời gặp AS outage, không retry vô hạn hoặc thử token tại AS khác. Audience guard không phải điểm đặt circuit breaker tùy tiện; dependency protection và policy admission phải có trách nhiệm phân biệt.

## 33. Kiểm malformed metadata và security hardening

Một AS stub có thể trả HTTP 200 nhưng dữ liệu sai kiểu hoặc thiếu field. `active:true` **không hợp thức hóa metadata không đạt contract**.

| Payload/sai lệch | Expected |
| --- | --- |
| `{"active":true,"aud":"orders-api"}` | Match audience; còn phải kiểm các field policy khác |
| `{"active":true}` | Reject nếu RS contract bắt buộc aud |
| `{"active":true,"aud":null}` | Reject |
| `{"active":true,"aud":[]}` | Reject |
| `{"active":true,"aud":42}` | Reject |
| `{"active":true,"aud":{"name":"orders-api"}}` | Reject |
| `{"active":true,"aud":["orders-api",null]}` | Reject malformed list |
| `{"active":"true","aud":"orders-api"}` | Reject malformed active |
| `{"active":false,"aud":"orders-api"}` | Reject inactive dù aud match |
| `{"active":true,"aud":"orders-api-v2"}` | Reject substring trap |
| `{"active":true,"aud":"ORDERS-API"}` | Reject nếu contract case-sensitive |
| `{"active":true,"aud":"https://api.example.test/other"}` | Reject wrong resource URI |
| `{"active":true,"aud":["orders-api","evil-api"]}` | Reject nếu strict recipient-set policy |
| AS trả body HTML/invalid JSON | Protocol failure, không tạo principal |
| AS trả token metadata issuer/caller khác trust config | Reject, không trộn |

**Chú ý:** `active` cần Boolean true/false; không normalize `"true"`/`1`/`yes` tùy tiện. Nếu decoder Jackson/Spring của bản hiện tại **coerce string thành Boolean** hoặc collection types không chặt, cần strict custom validation/codec cho security-sensitive schema; **test bằng AS HTTP thật**, đừng chỉ giả `OAuth2AuthenticatedPrincipal`.

**Không deserialize arbitrary class** từ introspection response/cache value bằng polymorphic default typing. Chỉ cho field đã thỏa thuận và không dùng response metadata làm Java class name/SQL query identifier.

## 34. Unit test có tham số và property-based: kiểm tính bất biến

Một `@ParameterizedTest` có thể test nhiều audience sai:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class AudienceFuzzRegressionTest {
    static Stream<Object> wrongAudiences() {
        return Stream.of(
            "billing-api",
            "orders-api-v2",
            "ORDERS-API",
            "",
            List.of(),
            List.of("billing-api"),
            List.of("orders-api", 123),
            42
        );
    }

    @ParameterizedTest
    @MethodSource("wrongAudiences")
    void wrongAudienceNeverCreatesPrincipal(Object aud) {
        var testDelegate = new AudienceCheckingIntrospectorTestHelper(aud);
        var guard = new AudienceCheckingIntrospector(
            testDelegate, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("synthetic-token"));
    }
}
```

**`AudienceCheckingIntrospectorTestHelper` là test utility cần tự định nghĩa** (implementation `OpaqueTokenIntrospector` trả principal có attribute `aud` bằng giá trị truyền vào), không phải class Spring Security. **Không copy đoạn này rồi giả nó compile độc lập**; cách đúng là dùng fake/delegate builder như mục 13. Test này cho thấy **phương pháp** parameterization.

### Property-based assertions

1. **Bất kỳ audience collection không chứa exact expected ID → deny**.
2. **Bất kỳ audience value sai kiểu → deny** dù một phần tử tình cờ đúng.
3. **Token active:false → deny** bất kể aud/scopes còn trong response.
4. **Token active:true đúng aud nhưng scope sai → không được thực hiện operation**.
5. **Token đúng aud nhưng gửi đến AS/RS không thuộc trust set → deny**.
6. **Cache payload thiếu verified context → deny** hoặc re-introspect, không tự tạo principal.
7. **Header client-controlled không được đổi trusted expected audience**.

**Mutation test** nên phát hiện ít nhất: bỏ guard, đổi `equals` thành `contains`, bỏ kiểm list type, đặt expected audience từ Host header, dùng cache key chỉ `sub`, thay wrong audience exception thành success, và downgrade DPoP-bound token.

## 35. Ma trận kiểm thử audience và security regression (70 ca)

| ID | Tình huống / vector | Kết quả cần bảo đảm |
| --- | --- | --- |
| **AUD-01** | AS active=true, aud=orders-api tại Orders | Accept token-level audience, còn phải qua scope/object |
| **AUD-02** | AS active=true, aud=billing-api tại Orders | Reject wrong audience |
| **AUD-03** | AS active=true, aud=inventory-api tại Orders | Reject wrong audience |
| **AUD-04** | Token Orders được gửi Billing | Reject |
| **AUD-05** | Token Billing được gửi Orders | Reject |
| **AUD-06** | Token Inventory được gửi Billing | Reject |
| **AUD-07** | Token Orders đúng aud nhưng thiếu `orders.read` | 403 scope, không coi wrong audience |
| **AUD-08** | Token Orders đúng aud/scope nhưng sai owner | 403/404 domain authorization |
| **AUD-09** | AS active=false với `aud=orders-api` | Reject token inactive |
| **AUD-10** | Token unknown/revoked `active:false` | Reject, không tự gán audience |
| **AUD-11** | `aud` missing | Fail closed theo RS contract |
| **AUD-12** | `aud=null` | Fail closed |
| **AUD-13** | `aud=""` | Fail closed |
| **AUD-14** | `aud=[]` | Fail closed |
| **AUD-15** | `aud=42` | Reject wrong schema |
| **AUD-16** | `aud={}` | Reject wrong schema |
| **AUD-17** | `aud=["orders-api",123]` | Reject mixed types |
| **AUD-18** | `aud=["orders-api",null]` | Reject malformed list |
| **AUD-19** | `aud="orders-api-v2"` | Không substring-match |
| **AUD-20** | `aud="ORDERS-API"` | Không case-fold ngoài contract |
| **AUD-21** | `aud="https://api.example.test/other"` | Reject URI wrong target |
| **AUD-22** | `aud=["orders-api","billing-api"]`, multi allowed | Membership matches; check trust policy |
| **AUD-23** | Cùng multi-aud token, single-recipient policy | Reject |
| **AUD-24** | `aud=["orders-api","evil-api"]`, strict allowlist | Reject theo recipient set policy |
| **AUD-25** | Multi-aud thiếu Billing scope | Billing 403 nếu audience policy chấp nhận |
| **AUD-26** | Scope string `orders.read` nhưng aud=billing-api | Orders reject, không dùng scope để bypass |
| **AUD-27** | OAuth `client_id=orders-client` nhưng aud sai | Không coi client_id là audience |
| **AUD-28** | `sub=user-42` đúng nhưng aud sai | Reject; user identity không chứng minh audience |
| **AUD-29** | Client Credentials token đúng aud nhưng route yêu cầu user | Reject theo principal/actor policy |
| **AUD-30** | Resource indicator Orders ở AS/token request | AS map aud đúng theo contract |
| **AUD-31** | Resource indicator unknown | AS reject nếu target không hợp policy |
| **AUD-32** | Resource Orders nhưng requested Billing scope | AS reject/limit theo grant policy |
| **AUD-33** | Hai `resource` targets được phép | Chỉ cấp multi-aud theo AS policy |
| **AUD-34** | Một `resource` không được phép | AS deny, không cấp token rộng |
| **AUD-35** | AS 200 active:true + wrong aud | RS guard, không chỉ AS, từ chối |
| **AUD-36** | AS 200 active:false cho wrong caller | RS từ chối và không tiết lộ token tồn tại |
| **AUD-37** | AS HTTP 401 do RS introspection secret sai | Không gắn nhãn wrong audience/user token revoked |
| **AUD-38** | Orders/Billing cùng token có response per-caller khác nhau | Không cross-caller cache reuse |
| **AUD-39** | Billing dùng introspection credential Orders | Cấu hình/caller policy test fail |
| **AUD-40** | Guard bean tồn tại nhưng SecurityFilterChain dùng bean khác | Real HTTP AS-stub test phát hiện |
| **AUD-41** | Test `with(opaqueToken())` xanh nhưng guard không chạy | Không chấp nhận làm evidence audience |
| **AUD-42** | MockMvc gửi raw Bearer wrong aud | HTTP 401 + appropriate challenge |
| **AUD-43** | Wrong aud POST nhưng DB đã đổi | Test fail: side effect không được xảy ra |
| **AUD-44** | Direct backend bypass gateway với wrong aud | Backend vẫn deny |
| **AUD-45** | Client tự khai `X-Audience: orders-api` | Không ảnh hưởng trusted expected audience |
| **AUD-46** | Client tự khai `X-Authenticated-User` | Không nâng quyền |
| **AUD-47** | Gateway đổi Host/path prefix | RS audience policy không đổi tùy input client |
| **AUD-48** | Redirect cross-host với Bearer token | Không tự forward raw token |
| **AUD-49** | Orders forward token aud=orders-api tới Billing | Billing reject |
| **AUD-50** | RFC8693 exchange token for Billing | Token mới đúng aud/scope, issuer policy |
| **AUD-51** | Service không có quyền token exchange | AS deny |
| **AUD-52** | Exchanged token Billing được dùng Orders | Orders reject |
| **AUD-53** | Revoke original token, derived token lifecycle | Test AS profile, không tự suy cascading revoke |
| **AUD-54** | AS A token ở RS chỉ tin AS B | Không introspect tùy tiện, không cho phép |
| **AUD-55** | Client gửi `X-Issuer` là URL attacker | Không SSRF/token exfiltration |
| **AUD-56** | AS A down, code thử AS B | Test fail: không quét issuers |
| **AUD-57** | Shared cache hit khác expectedResourceId | Không tái dùng principal |
| **AUD-58** | Shared cache hit khác RS caller/issuer | Không tái dùng metadata |
| **AUD-59** | Shared cache dùng `sub` thay token fingerprint | Test fail |
| **AUD-60** | Cache value `aud=billing-api` ở Orders | Audience guard reject |
| **AUD-61** | Cache positive hết TTL hoặc `exp` | Không cho phép stale token |
| **AUD-62** | Revoke rồi có stale positive trong TTL | Chỉ trong revoke SLO đã duyệt |
| **AUD-63** | Invalidate event đến trước late cache write | Generation/CAS chặn stale fill nếu có strict invalidation |
| **AUD-64** | AS timeout, cache miss | Không tạo authentication, không tự coi aud đúng |
| **AUD-65** | AS HTTP 503/429/circuit OPEN | Fail closed, dependency error |
| **AUD-66** | Redis down và AS down | Không chấp nhận cached principal quá hạn |
| **AUD-67** | DPoP token aud đúng, proof sai/missing/replayed | Reject proof |
| **AUD-68** | DPoP token proof đúng Orders nhưng aud Billing | Reject wrong aud |
| **AUD-69** | mTLS-bound token aud Orders nhưng cert không khớp `cnf` | Reject binding |
| **AUD-70** | Logs/metrics chứa raw token/subject/RS credentials | Security/privacy regression fail |

**Không phải mọi test trong bảng sẽ trả cùng một HTTP status.** Audience/token admission thường 401; scope authorization thường 403; domain authorization có thể 403/404; AS unavailable có thể trả 503 theo custom policy. Mỗi vector phải assert **đúng tầng, không business side effect, và AS/cache interactions phù hợp**.

## 36. Performance, concurrency và kiểm thử nhiều replica

Khi 10 Orders pods và 10 Billing pods cùng nhận các token giống nhau, các lỗi khó hơn unit test có thể xuất hiện:

1. **Cache stampede:** nhiều pod miss cùng token và đồng thời gọi AS. Test bounded concurrency/single-flight nhưng **không dùng stale positive**.
2. **Cross-RS cache sharing:** Orders warm `T_ORDERS_READ`, Billing cold miss phải không tạo principal từ record của Orders.
3. **AS caller credential rotation:** Orders lỗi trong rollout không làm Billing dùng nhầm credential.
4. **Revocation event lag:** Region A đã invalidate, Region B vẫn có positive. Đo stale window vào SLO.
5. **Redis failover:** old cached value có thể tái xuất hiện, nhưng absolute deadline/ledger phải chặn sử dụng ngoài policy.
6. **Concurrent policy deployment:** pod A dùng expected aud v1, pod B v2; schema/policy version trong cache ngăn đọc sai projection.
7. **Unexpected admin/test issuer:** test runner không kết nối AS production khi load test và không gửi raw token vào metrics.

Ví dụ một báo cáo thử tải có cả bảo mật:

```text
Scenario: 10 Orders pods + 10 Billing pods
Workload: 2000 HTTP requests / 30 seconds, mixed synthetic tokens
Security:
  cross_audience_accepted = 0
  unauthorized_business_side_effects = 0
  invalid_token_logged = 0
  fail_open_events = 0
Traffic:
  AS introspection calls bounded by policy
  cache hit/miss separated by resource context
  AS outage and Redis outage requests classified distinctly
Revocation:
  max observed stale acceptance <= approved SLO
```

**Số 2000 requests chỉ là một workload minh họa**, không phải tiêu chuẩn hiệu năng. Kỳ vọng hit rate/latency phải dựa trên AS throughput, Redis capacity, token churn và security risk đã duyệt.

## 37. Privacy, audit và metrics khi kiểm audience thất bại

Một access token sai audience vẫn là **bearer credential nhạy cảm**. Đừng log raw token chỉ để chứng minh request nào bị từ chối. Introspection responses có thể chứa `sub`, `client_id` hoặc metadata riêng theo AS caller; không xuất các field này sang hệ thống quan sát không được phép.

Một audit event tối thiểu:

```json
{
  "event": "oauth.resource_access_denied",
  "resource_server": "orders-api",
  "as_cluster": "auth-prod-a",
  "category": "wrong_audience",
  "route": "/api/orders/{id}",
  "correlation_id": "req-demo-517"
}
```

**Không đưa vào audit public**: raw access/refresh token, `Authorization` Basic của RS, AS request body, full introspection payload, user email, HMAC token fingerprint ổn định, private `cnf` material hoặc dữ liệu tenant nếu không thực sự cần.

| Metric | Câu hỏi trả lời | Cardinality cần giới hạn |
| --- | --- | --- |
| `oauth_wrong_audience_total{resource,issuer}` | Bao nhiêu request tới sai RS? | Resource/issuer từ config allowlist |
| `oauth_introspection_total{caller,outcome}` | AS trả active/inactive/failure cho RS nào? | Caller thuộc set service đã đăng ký |
| `oauth_invalid_token_total` | Có bao nhiêu invalid credentials? | Không dùng raw token |
| `oauth_insufficient_scope_total{resource,operation}` | Scope policy nào thường deny? | Operation enum, không full URL |
| `oauth_cache_hit_total{resource,kind}` | Cache hit có đúng RS context không? | Không token/subject hash |
| `oauth_verification_unavailable_total{as_cluster}` | AS/outage ảnh hưởng RS nào? | Tránh URL từ client |
| `oauth_revocation_lag_seconds{region}` | Vùng nào trễ deny sau revoke? | Region set cố định |
| `oauth_sender_proof_failure_total{kind}` | DPoP/mTLS proof lỗi? | Loại lỗi cố định |

**Không suy “nhiều wrong audience = chắc chắn attacker”**. Có thể là client xin token sai `resource`, service forwarding token nhầm hoặc gateway route sai. Phân loại bằng dữ liệu đã giảm nhạy cảm, correlation ID và cấu hình rollout.

### Alert nên có

- Sau deploy gateway, `wrong_audience_total` tăng tại một route group.
- Cross-RS cache hit xuất hiện ở namespace không phù hợp.
- AS RS caller HTTP 401 tăng sau credential rotation.
- Positive token có `aud` thiếu hoặc malformed nhiều hơn baseline.
- AS outage đồng thời một service cố fallback sang issuer khác.
- Negative tests phát hiện một backend chấp nhận `X-Audience`/`X-Authenticated-User` giả.
- Logs/traces bắt đầu chứa raw Bearer token/RS client credentials.

## 38. Chiến lược CI: chặn regression trước khi deploy

Một pipeline **theo lớp**:

```text
1. Fast unit gate
   - AudienceCheckingIntrospector exact match / wrong types
   - BadOpaqueTokenException vs AS outage
   - Multi-audience recipient-set policy

2. Spring component gate
   - Bearer header via real filter chain
   - AS fake active=true wrong aud
   - No domain controller side effects
   - Correct audience vs missing scope

3. AS-stub integration gate
   - HTTP POST form + authenticated RS caller
   - AS active=true wrong aud / active=false
   - Missing/malformed aud and AS response
   - AS HTTP 401 caller auth vs no verdict

4. Cross-resource contract gate
   - Orders token at Billing, Billing token at Orders
   - Separate caller-scoped introspection metadata
   - Multi-AS trusted routing

5. Release/E2E security gate
   - Gateway direct backend / spoofed headers / forwarding
   - Redis partition, expiry, revocation, event-race/failover
   - DPoP/mTLS sender constraints
   - Chaos/AS outage and credential rotation
   - Logging/privacy and policy-mutation tests
```

**Bắt buộc tái chạy khi có thay đổi:**

| Thay đổi code/config | Regression gate |
| --- | --- |
| `OpaqueTokenIntrospector` hoặc caching decorator | Wrong audience, inactive, malformed, AS outage |
| `SecurityFilterChain`/matchers | Real HTTP Bearer tests và direct backend |
| AS URI/RS caller secret | Caller isolation, AS HTTP 401, multi-AS routing |
| `app.security.expected-audience` | Exact-match và cross-resource matrix |
| Resource Indicators/token issuance scopes | RFC 8707 target mapping và multi-audience policy |
| Service-to-service calls | Forwarding denied và RFC 8693 exchanged token tests |
| Redis cluster/TTL/revocation events | Multi-RS cache partition và revoke SLO |
| DPoP/mTLS gateway/TLS changes | Sender proof validation + wrong audience |

**Không test bằng live production token**, kể cả chỉ muốn chứng minh sai audience. Dùng synthetic token, AS stub hoặc AS staging đã phê duyệt. Tách token/RS caller secret per test, reset WireMock journal, cô lập Redis namespace và áp deadline cho fault tests để tránh CI chạy vô hạn.

### Điều gì làm một test sai “xanh”?

- Stub AS luôn trả `active:false` → request sai audience bị 401 nhưng guard chưa chạy.
- Route `/api/orders/42` không tồn tại → kết quả 404 bị hiểu nhầm là deny.
- MockMvc `with(opaqueToken())` dựng sẵn Authentication → bỏ qua introspection.
- Token đúng audience nhưng không có scope/owner → 403 do tầng khác, không biết audience check có đúng.
- Test gửi header client sai nhưng gateway đã xóa token, RS trả 401 missing credential.
- Cache hit từ test trước khiến AS stub không được gọi.
- Tạo hai RS cùng expected audience do copy configuration mà không phát hiện.
- Chỉ assert HTTP 401, không xem controller side effect.

**Sửa bằng test có thiết kế phản chứng:** AS active:true + wrong aud + correct scope, companion AS active:true + correct aud + valid owner, AS stub verify đúng caller và network call, query trạng thái DB sau request.

## 39. Runbook: một token được chấp nhận tại sai Resource Server

### Bước 1 — Xác thực sự cố và ranh giới

Ghi **resource_server**, trusted issuer, expected audience config version, AS caller identity, route template và correlation ID. Không dán raw access token/RS credentials vào ticket. Dùng synthetic token trong environment có quyền để tái hiện.

### Bước 2 — Tách AS verdict khỏi RS admission

AS có trả `active:false`, `active:true + aud sai`, hay không trả vì timeout? Có phải test đã chạy đúng AS? Nếu AS HTTP 401 do RS secret sai, đó là lỗi dependency, không phải “audience mismatch đã được kiểm”.

### Bước 3 — Kiểm application wiring

`AudienceCheckingIntrospector`/audience validator có được chạy trong SecurityFilterChain thực không? Có custom `AuthenticationConverter` bỏ qua guard? Có nhiều filter chains hoặc `permitAll()` trùm path mới? Có service method thiếu object authorization?

### Bước 4 — Kiểm gateway, issuer và cache

Gateway có forward raw token sang sai backend không? Có trust header `X-Audience`/`X-Issuer` từ client không? Redis key có thiếu `expectedResourceId` hoặc RS caller context khiến cross-resource cache hit? Có AS token exchange bị fallback sang forwarding?

### Bước 5 — Khống chế và đánh giá tác động

Khôi phục audience denial, ngăn service-to-service forwarding sai, kiểm cache invalidation, object/tenant permissions. Với token có nguy cơ rò hoặc bị lạm dụng, revoke/grant rotation theo AS policy, xác minh mọi RS/region ngừng chấp nhận trong SLO. **Không mở rộng token audience để “chữa” lỗi 401/403**.

### Bước 6 — Đóng incident bằng regression

Thêm test **AS active=true + wrong aud** đúng bug, kiểm HTTP challenge và no side effect, cross-RS contract, gateway direct backend và cache key isolation. Ghi nguyên nhân, phạm vi dữ liệu bị truy cập, bảo đảm không xuất PII/bearer token vào báo cáo phổ thông.

## 40. Checklist trước production

- [ ] Đã định nghĩa **trusted expected audience** cho từng RS, không lấy từ request header/Host.
- [ ] Có contract `resource` → `aud` của AS theo RFC 8707 nếu triển khai.
- [ ] Có test token active **đúng aud + đúng scope + đúng owner** (positive control).
- [ ] Có test token active **sai aud + scope đúng** (isolate guard).
- [ ] Có ma trận **mỗi token tại đúng và sai RS**, không chỉ chạy một app context.
- [ ] `aud` dạng chuỗi/list được validate exact match, không substring/case-fold sai.
- [ ] Missing/null/empty/number/object/mixed-list audience bị reject theo contract.
- [ ] Nếu multi-audience được hỗ trợ, có recipient-set policy và tests độc lập.
- [ ] AS `active:false` và AS `active:true + wrong aud` được test riêng.
- [ ] AS HTTP 401 do RS caller secret sai không bị hiểu nhầm thành user token invalid.
- [ ] `BadOpaqueTokenException` và AS outage được phân loại đúng trong Spring provider.
- [ ] Custom introspector đã được wire vào **real `SecurityFilterChain`**, không chỉ hiện diện trong source.
- [ ] Test HTTP dùng `Authorization: Bearer ...`; `with(opaqueToken())` chỉ dùng khi mục tiêu là authorization sau authentication.
- [ ] Wrong audience trả denial/challenge phù hợp và không chạy business handler/ghi DB.
- [ ] Correct audience nhưng thiếu scope được test 403 độc lập.
- [ ] Correct audience/scope nhưng sai tenant/object được test độc lập.
- [ ] AS-stub integration kiểm form POST, AS caller credential test-only và response metadata.
- [ ] Gateway/direct backend/challenge forwarding/duplicate header/spoofed assertion được test.
- [ ] Service-to-service không chuyển token sai audience; token exchange được test nếu AS hỗ trợ.
- [ ] Không dò opaque token tuần tự qua nhiều AS; issuer routing từ trusted server mapping.
- [ ] Shared cache key tách issuer, RS caller, expected resource ID, policy và HMAC token fingerprint.
- [ ] Cache payload còn `aud`, `exp`, `cnf` cần thiết và có absolute TTL/integrity checks.
- [ ] Token expired/revoked không được chấp nhận ngoài revocation SLO; test stale fill khi có invalidation.
- [ ] AS/Redis outage/breaker OPEN **không tạo principal mặc định** hoặc bỏ audience check.
- [ ] DPoP/mTLS proof đúng mỗi request, không coi cached `cnf` là proof đã hợp lệ.
- [ ] Logs/metrics không chứa raw token/secret, token fingerprint hoặc PII không cần.
- [ ] Unit/component/AS-stub/cross-RS/gateway/chaos tests có chỗ trong CI.
- [ ] Có runbook và SLO cho sai audience, revoke, AS caller credential rotation.

## 41. Câu hỏi tự kiểm tra

1. Một token `active:true` có `scope=orders.read` nhưng `aud=billing-api` có được Orders nhận không? Vì sao?
2. Khác nhau giữa **audience**, **scope**, **issuer**, **OAuth client_id** và **RS introspection caller** là gì?
3. Vì sao một test AS trả `active:false` không chứng minh audience guard tại RS hoạt động?
4. RFC 7662 có bắt buộc AS trả `aud` ở mọi introspection response không?
5. Nếu AS không trả `aud` mà ứng dụng yêu cầu audience, RS cần xử lý thế nào?
6. Tại sao `"orders-api-v2".contains("orders-api")` không phải audience validation hợp lệ?
7. Nếu `aud=["orders-api","billing-api"]` thì token có luôn được chấp nhận tại Orders không?
8. Thế nào là **multi-audience trust policy** khác với kiểm list membership?
9. RFC 8707 `resource` có luôn bằng literal `aud` không? Test mapping ra sao?
10. Tại sao `with(opaqueToken())` của MockMvc không thể làm bằng chứng rằng `OpaqueTokenIntrospector` đang chạy?
11. AS-stub response cần chứa những gì để **cô lập riêng lỗi wrong audience**?
12. Vì sao cần positive control đúng audience/owner bên cạnh negative wrong-audience case?
13. Khi AS HTTP 401 do secret của RS sai, có được trả `invalid_token` để kết luận token user sai audience không?
14. Vì sao token có đúng audience nhưng thiếu scope nên trả 403 chứ không phải 401?
15. Audience kiểm đúng có loại bỏ nhu cầu authorization theo tenant/order owner không?
16. Shared Redis cache key thiếu `expectedResourceId` gây rủi ro gì khi nhiều RS dùng chung credential?
17. Nếu Orders forward token aud Orders sang Billing thì Billing phải làm gì?
18. Token Exchange RFC 8693 khác forward Bearer ở đâu, và lifecycle token derived có mặc định phụ thuộc original không?
19. Vì sao một opaque token không thể được route đến issuer bằng cách decode payload giống JWT?
20. Khi AS timeout, cached positive đã hết TTL có được dùng để giữ uptime không?
21. DPoP proof đúng method/URL có làm token sai audience trở nên hợp lệ không?
22. Nếu gateway trả 401 nhưng backend đã ghi database, test audience đã đạt yêu cầu an ninh chưa?
23. Có những negative test nào bắt lỗi schema `aud` array sai kiểu?
24. Vì sao mô hình nhiều vùng cần test revoke lag và Redis failover bên cạnh audience tests?
25. Cần đo những metrics nào để phân biệt gateway routing bug với credential stuffing/replay?
26. Test mutation nào phát hiện dev xóa audience guard nhưng vẫn giữ scope check?

**Ghi nhớ:** **Kiểm thử audience là kiểm chứng token chỉ được chấp nhận tại Resource Server được AS cấp phép**, chứ không chỉ kiểm token đang active hoặc có scope giống tên API. Với opaque token, cần **introspection đáng tin + kiểm exact `aud` trong RS**, tách expected resource/caller/issuer/cache context, và dùng **AS `active:true + wrong aud`** để test chính lớp guard. Kết hợp unit, MockMvc qua Bearer filter, WireMock introspection, cross-RS E2E, gateway, cache/revoke và DPoP/mTLS; luôn kiểm **không cấp quyền và không có business side effect** ở negative cases. Khi AS/Redis lỗi, **fail closed nhưng không đánh tráo outage thành token wrong audience**.

**Tiêu chuẩn, tài liệu Spring Security và công cụ kiểm thử:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, mục 3 về challenge/errors: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 2.2 về responses, mục 4 về caching và mục 5 về privacy: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*, HTTP 401 and `WWW-Authenticate`: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security API — *OpaqueTokenIntrospector*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security API — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- WireMock — *Java Stubbing*: https://wiremock.org/docs/stubbing/
- JUnit 5 — *Parameterized Tests*: https://docs.junit.org/current/user-guide/#writing-tests-parameterized-tests
