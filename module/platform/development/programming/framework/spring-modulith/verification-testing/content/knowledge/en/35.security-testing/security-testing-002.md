# Verifying Authorization When Calling Public Module APIs

## 1. Principle: public module APIs are access control points, not default permissions

In Spring Modulith, a Java type located in an application module's root package is generally considered an **API that other modules can depend on**. However, **being architecturally public does not mean the caller is authorized to perform every business operation**.

For example, the `orders` module exposes `OrderCommands.cancel(orderId)`. The `support` module may reference this interface while still respecting dependency boundaries. That **does not** allow any arbitrary user or employee to cancel someone else's order.

The lesson **"Verifying Authorization When Calling Public Module APIs"** belongs to the **Security testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The goal is to verify architectural boundaries with `ApplicationModules.verify()` and dependency rules, combined with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates. This lesson specifically focuses on how to **prove** authorization rules at **the Java API boundary between modules**, not just proving that HTTP endpoints are locked down.

After this lesson, learners should be able to:

- Distinguish **Spring Modulith public APIs**, **public HTTP endpoints**, and **authorization policies**.
- Test `@PreAuthorize`/method security **through a real Spring proxy** using `@ApplicationModuleTest`.
- Write an **allow/deny** matrix for authorities, owners, nonexistent resources, and anonymous callers.
- Prevent **IDOR/BOLA**: a valid user accessing an `orderId` they do not own.
- Identify bypasses caused by **self-invocation**, direct class instantiation, event listeners, or async workers.
- Ensure business mutations are protected **within a transaction** under concurrency.
- Distinguish `@WithMockUser` from HTTP-level JWT validation and claim mapping tests.
- Combine authorization tests with architecture gates and CI required checks.

**Core invariant:** a public API call only causes an order cancellation side effect when **identity, authority, and relationship to the exact target object** are all permitted. Tests must also prove that denied calls **produce zero side effects**.

## 2. Three boundaries that must not be conflated

| Boundary | Question | Mechanism | Passing it does **not prove** |
| --- | --- | --- | --- |
| **Architecture** | Can another module import this type? | Public package/named interface, `ApplicationModules.verify()` | Caller has permission |
| **HTTP** | Does the request have an allowed token/route/role? | Spring Security filter chain, route rules | Internal Java calls cannot bypass it |
| **Java method/API** | Is the current principal allowed to perform this action on **this exact object**? | `@EnableMethodSecurity`, `@PreAuthorize`, domain policy | Token signature, network security, or atomic DB mutation |

Do not rely solely on `ApplicationModules.verify()` to conclude "the API is protected." It detects structural violations, not `SecurityContext` or SpEL authorization enforcement.

Do not protect only `POST /orders/{id}/cancel` at the controller and assume all paths are safe. Another module can call `OrderCommands.cancel(id)` directly via dependency injection without passing through the HTTP filter chain. If critical policy lives only on the controller, **internal callers can bypass it**.

### Reading the word "public" correctly

In the example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderCommands.java             ← public module API
│   └── internal
│       ├── OrderCommandService.java   ← implementation
│       ├── OrderPermission.java       ← policy
│       └── OrderStore.java            ← persistence port
└── support
    └── internal
        └── SupportWorkflow.java
```

`support` depending on `orders.OrderCommands` is valid if dependency rules permit it. It must not import `orders.internal.OrderCommandService` or internal repositories just to evade a method authorization check.

## 3. Pinpoint the exact authorization requirements to test

Suppose `cancel(orderId)` is valid only when:

1. The caller has an authenticated identity.
2. The caller has the **`orders:cancel`** authority.
3. The caller is the **owner** of the order being cancelled.
4. The order is in a cancellable state.
5. When the mutation occurs, the database record still satisfies the checked ownership and state.

This is a **concrete policy for this example**, not a Spring Modulith default policy.

```mermaid
flowchart TD
    CALL["Caller → orders.OrderCommands.cancel(orderId)"]
    CALL --> AUTH{"Authenticated?"}
    AUTH -->|"No"| DENY["Deny / AccessDeniedException"]
    AUTH -->|"Yes"| SCOPE{"Has orders:cancel?"}
    SCOPE -->|"No"| DENY
    SCOPE -->|"Yes"| OWN{"Correct owner and status?"}
    OWN -->|"No"| DENY
    OWN -->|"Yes"| DB{"Conditional mutation valid?"}
    DB -->|"No"| DENY
    DB -->|"Yes"| OK["Commit a single valid cancellation"]
```

What needs protection is not just "the right role" but also **object-level authorization**. A user with `orders:cancel` who owns order A **must not** cancel order B.

For multi-tenant applications, `ownerId` alone may not be enough; both `tenantId` and principal scope must be enforced. Policies must be concretized with test data per tenant.

## 4. Define a minimal public module API

Interface in the `orders` root package:

```java
// src/main/java/com/example/shop/orders/OrderCommands.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {

    void cancel(UUID orderId);
}
```

Another module should reference only this contract:

```java
// src/main/java/com/example/shop/support/internal/
// SupportWorkflow.java
package com.example.shop.support.internal;

import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class SupportWorkflow {

    private final OrderCommands orders;

    SupportWorkflow(OrderCommands orders) {
        this.orders = orders;
    }

    void requestCancellation(UUID orderId) {
        orders.cancel(orderId);
    }
}
```

**Note:** `SupportWorkflow` receives `OrderCommands` from the Spring container; it **is not automatically authorized** merely because it is a trusted Java bean. There must be an appropriate `Authentication` in the current context, or a clearly designed machine/service identity mechanism.

If the method is invoked from Alice's HTTP request, the example can read Alice's identity from the Spring Security context. If a background worker calls it when **there is no user request**, a dedicated authorization policy for automation is required; do not auto-enable "ADMIN" or strip authorization to avoid exceptions.

## 5. Separate permissions and mutations from the public interface

Persistence port/repository inside the module implementation:

```java
// src/main/java/com/example/shop/orders/internal/OrderStore.java
package com.example.shop.orders.internal;

import java.util.Optional;
import java.util.UUID;

interface OrderStore {

    Optional<String> ownerOf(UUID orderId);

    int cancelOwnedBy(UUID orderId, String ownerId);
}
```

Contract assumptions:

- `ownerOf(orderId)` returns the user ID owning the order, or `Optional.empty()` when not found.
- `cancelOwnedBy(orderId, ownerId)` performs a **conditional mutation** and returns the number of updated rows.
- A real JDBC/JPA implementation must check **owner, cancellable status** (and tenant if applicable) in the same transactionally/concurrency-controlled operation.

**Do not run `SELECT owner` in the policy and then `UPDATE orders WHERE id=?` without owner/status in the update predicate.** Concurrent changes can occur between the check and the write, causing a **time-of-check/time-of-use (TOCTOU)** vulnerability.

A corresponding JDBC adapter might use:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :order_id
  AND owner_id = :authenticated_owner
  AND status = 'CONFIRMED';
```

This SQL is illustrative; parameters must be bound via JDBC/JPA with transaction management. If multi-tenant, add `tenant_id=:authenticated_tenant`. **Never** concatenate user input directly into SQL strings.

Why two layers? `@PreAuthorize` rejects early and expresses the policy at the API; conditional update protects the invariant **at the point of write**, even under race conditions.

## 6. Policy component handling object-level permission

An internal policy bean:

```java
// src/main/java/com/example/shop/orders/internal/OrderPermission.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.security.authentication
        .AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderPermission")
public final class OrderPermission {

    private final OrderStore store;

    OrderPermission(OrderStore store) {
        this.store = store;
    }

    public boolean canCancel(
            Authentication authentication,
            UUID orderId) {

        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken
                || orderId == null) {
            return false;
        }

        String actor = authentication.getName();

        return store.ownerOf(orderId)
                .filter(actor::equals)
                .isPresent();
    }
}
```

`@Component("orderPermission")` gives SpEL an explicit bean name. A `public` class in `orders.internal` still **does not become a public module API** under Spring Modulith's default conventions; this lets SpEL invoke the policy method without exposing the implementation in the root package. This is a basic ownership policy, not the complete business decision. In a real implementation, you should add:

- Status checks such as `CONFIRMED` / not yet shipped.
- Tenant boundary derived from **trusted authentication claims/context**, never an arbitrary `tenantId` passed by the caller.
- Special support-staff privilege checks per explicit policy (if business rules allow).
- Rules that avoid disclosing the existence of unauthorized objects.
- Policy caching (if any) with proper invalidation, never using stale cache for sensitive mutations.

**Ownership tests must use at least two distinct objects**: one belonging to Alice and one belonging to Bob. A test using only Alice's `orderId` cannot detect IDOR bugs.

## 7. Enable method security and protect the real public method

Method security **is not automatically enabled just by having the Spring Security dependency**. The application needs `@EnableMethodSecurity` or the equivalent configuration for the version in use:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderMethodSecurityConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method
        .configuration.EnableMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class OrderMethodSecurityConfiguration {
}
```

Service implementing the public API:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderCommandService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService implements OrderCommands {

    private final OrderStore store;

    OrderCommandService(OrderStore store) {
        this.store = store;
    }

    @Override
    @Transactional
    @PreAuthorize(
        "hasAuthority('orders:cancel') and "
        + "@orderPermission.canCancel(authentication, #orderId)"
    )
    public void cancel(@P("orderId") UUID orderId) {
        String actor = SecurityContextHolder.getContext()
                .getAuthentication().getName();

        int updated = store.cancelOwnedBy(orderId, actor);

        if (updated != 1) {
            throw new AccessDeniedException(
                    "Cancellation not permitted"
            );
        }
    }
}
```

**Why is this code meaningful for testing?**

- `@PreAuthorize` checks permissions **before the method body is invoked** on the Spring proxy.
- `hasAuthority('orders:cancel')` requires the exact authority.
- `@orderPermission.canCancel(authentication, #orderId)` checks permission on **the exact orderId**.
- `@P("orderId")` explicitly names the parameter for SpEL, avoiding reliance on Java compiler parameter name retention.
- `@Transactional` manages the transaction for the mutation.
- `cancelOwnedBy(...)` guards against database races. If no valid row is updated, the service rejects instead of returning a false success.

**Limitation:** the source snippet does not provide a full `OrderStore` implementation and SQL schema. In a real application, a JPA/JDBC adapter must implement the contract, be registered as a Spring bean, and be verified by DB integration tests. The module tests below mock the port to isolate authorization.

### Why must policies fail-closed?

If there is no suitable `Authentication`, authority is missing, the object is not found, or the owner does not match, the API must not proceed with the mutation. Never write a policy like:

```java
return owner == null || owner.equals(authentication.getName());
```

Because that accidentally **grants access** when an owner cannot be determined. For sensitive operations, lookup failures or missing context must deny, not assume the user is authorized.

## 8. Test the right target: the Spring bean proxy, not `new OrderCommandService`

Two calls look similar but have very different meanings:

```java
// RIGHT for method security integration:
@Autowired OrderCommands api;  // Spring bean/proxy
api.cancel(orderId);
```

```java
// NOT a test of @PreAuthorize:
var service = new OrderCommandService(store);
service.cancel(orderId);
```

Using `new` creates a plain Java object with no method-security interceptor or transaction proxy. If a test instantiates the service and calls it directly, `@PreAuthorize` **is not enforced by Spring**. It may execute the body without sufficient authority, or fail for an unrelated reason; **do not conclude authorization works** from such a test.

`@ApplicationModuleTest` lets you use real Spring beans within the module scope while isolating data ports with mocks. It is the best layer to prove that method-level policy on a public module API is wired properly.

## 9. `@ApplicationModuleTest` skeleton with `@MockitoBean`

Place the test in the internal package so it can mock the package-private `OrderStore`, while **the API invoked remains the public interface `OrderCommands`**:

```java
// src/test/java/com/example/shop/orders/internal/
// OrderCommandsAuthorizationTests.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@Import(OrderMethodSecurityConfiguration.class)
class OrderCommandsAuthorizationTests {

    @Autowired
    OrderCommands api;

    @MockitoBean
    OrderStore store;

    // @Test methods for the allow/deny matrix follow in the next sections.
}
```

**Execution assumptions:**

- The application has `@SpringBootApplication` in `com.example.shop` and the `orders` module is recognized by Spring Modulith.
- The module contains `OrderCommandService` and `OrderPermission` beans; `@Import` ensures method security configuration is present in the test context, especially if global config resides outside the module's scope.
- `@MockitoBean` from Spring Framework 6.2+ replaces or creates the mock repository port in tests. For older Spring Boot versions, use the corresponding mock bean mechanism.
- In production, `OrderStore` must have a Spring-provided adapter; omitting the implementation in this instructional snippet is intentional to focus on authorization.
- Tests execute with JUnit Jupiter/Spring Test and `spring-security-test`.
- No real users, passwords, or JWT tokens are used to construct `SecurityContext`.

**Do not merely assert that the context starts.** A context without `@EnableMethodSecurity` can still start successfully while silently ignoring `@PreAuthorize`. The *deny* tests are the crucial proof.

## 10. Positive test: valid authority and valid owner

Test triggering the policy through the Spring bean proxy:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import java.util.Optional;
import java.util.UUID;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
    username = "alice",
    authorities = "orders:cancel"
)
void ownerWithPermissionCanCancelOwnOrder() {
    UUID orderId = UUID.randomUUID();

    when(store.ownerOf(orderId))
            .thenReturn(Optional.of("alice"));
    when(store.cancelOwnedBy(orderId, "alice"))
            .thenReturn(1);

    api.cancel(orderId);

    verify(store).ownerOf(orderId);
    verify(store).cancelOwnedBy(orderId, "alice");
}
```

This test verifies simultaneously:

1. `@WithMockUser` creates an `Authentication` with name `alice` and authority `orders:cancel`.
2. `OrderCommands` is injected by Spring, so the security interceptor handles `@PreAuthorize`.
3. The policy checks **the exact orderId** of the test.
4. The service performs the mutation via the port using the **actor identity**, not an arbitrary owner from a request body.
5. The port returns one updated row and the service completes.

**Limitation:** `OrderStore` is mocked, so the test **does not prove the SQL transaction or database row actually updates properly**. DB integration tests will verify conditional updates under concurrent execution.

## 11. Deny test: has action authority but **does not own the object**

This is the core IDOR/BOLA test case:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.springframework.security.access.AccessDeniedException;

@Test
@WithMockUser(
    username = "bob",
    authorities = "orders:cancel"
)
void userCannotCancelAnotherUsersOrder() {
    UUID aliceOrderId = UUID.randomUUID();

    when(store.ownerOf(aliceOrderId))
            .thenReturn(Optional.of("alice"));

    assertThrows(
            AccessDeniedException.class,
            () -> api.cancel(aliceOrderId)
    );

    verify(store).ownerOf(aliceOrderId);
    verify(store, never()).cancelOwnedBy(
            any(UUID.class), any(String.class)
    );
}
```

**Invariant to observe:** Bob is authenticated and has `orders:cancel`, but is not the owner; the Spring method-security proxy denies the call before mutation.

A buggy implementation that checks only `hasAuthority('orders:cancel')` will **make this test fail** (or enter the body and trigger mutation); this check can catch real bugs.

**Do not rely on HTTP 403 at this layer.** This is a **Java module API test**: the direct outcome is `AccessDeniedException`. Mapping exceptions to HTTP status codes belongs to controller/security filter chain tests.

## 12. Deny test: valid owner but **missing authority**

Owning an order does not automatically grant permission to perform the cancel action:

```java
import static org.mockito.Mockito.verifyNoInteractions;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
    username = "alice",
    authorities = "orders:read"
)
void ownerWithoutCancelAuthorityIsRejected() {
    UUID orderId = UUID.randomUUID();

    assertThrows(
            AccessDeniedException.class,
            () -> api.cancel(orderId)
    );

    verifyNoInteractions(store);
}
```

Here the expression `hasAuthority('orders:cancel') and ...` fails on its left-hand condition, so the owner-lookup policy does not even run. If the expression order is changed in production, the `verifyNoInteractions` assertion might need review, but **no mutation occurring** remains the core invariant.

### How does `hasRole` differ from `hasAuthority`?

- `hasAuthority('orders:cancel')` compares **the exact authority string**.
- `hasRole('ADMIN')` with the default prefix checks `ROLE_ADMIN`.
- `@WithMockUser(roles = "ADMIN")` creates authority `ROLE_ADMIN`, **not** `orders:cancel`.

A valuable role-mismatch test:

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void adminRoleAloneDoesNotImplicitlyGrantCancelAuthority() {
    UUID orderId = UUID.randomUUID();

    assertThrows(
            AccessDeniedException.class,
            () -> api.cancel(orderId)
    );

    verifyNoInteractions(store);
}
```

If business rules **require** ADMIN to be able to cancel any order, state that policy explicitly, add a controlled policy branch, and test it separately. Never grant access accidentally just because a role is named "ADMIN".

## 13. Deny test: anonymous or missing suitable principal

A test using an explicit anonymous identity:

```java
import org.springframework.security.test.context.support.WithAnonymousUser;

@Test
@WithAnonymousUser
void anonymousCallerCannotCancelOrder() {
    UUID orderId = UUID.randomUUID();

    assertThrows(
            AccessDeniedException.class,
            () -> api.cancel(orderId)
    );

    verifyNoInteractions(store);
}
```

In Spring Security Test, `@WithAnonymousUser` sets up an anonymous authentication with anonymous authority, without `orders:cancel`. This test avoids relying on a completely empty context, which can produce different exception types under different method-security configurations.

For cases where `SecurityContext` is completely absent, tests should define the expected contract without hardcoding every configuration to a single exception class. **The invariant remains: no mutation occurs** without a sufficiently trusted identity.

**Never write a bypass path** like:

```java
if (SecurityContextHolder.getContext().getAuthentication() == null) {
    store.cancel(orderId);  // Anti-pattern: missing auth ends up allowed.
}
```

A background job authorized to cancel orders needs a **dedicated service identity/use case with specific scope**, not treating `null` as a special privilege.

## 14. Deny test: nonexistent resource and avoiding information disclosure

When `orderId` does not exist, the policy should deny without letting callers infer excessive details about other objects.

```java
@Test
@WithMockUser(
    username = "alice",
    authorities = "orders:cancel"
)
void nonexistentOrderIsNotCancellable() {
    UUID absent = UUID.randomUUID();

    when(store.ownerOf(absent))
            .thenReturn(Optional.empty());

    assertThrows(
            AccessDeniedException.class,
            () -> api.cancel(absent)
    );

    verify(store, never()).cancelOwnedBy(
            any(UUID.class), any(String.class)
    );
}
```

In HTTP APIs, policies may choose 403 or 404 for unauthorized resources depending on anti-enumeration requirements. **Do not carelessly disclose** "order exists but belongs to Bob" in exceptions, response bodies, or client-visible logs.

At the Java API boundary, the test's meaning is:

- The caller cannot mutate an unauthorized object.
- The exception contains no unnecessary owner ID/PII.
- For invalid or nonexistent `orderId`, no write side effect occurs.

**A check that only asserts an exception and omits `verify(..., never())` can miss mutations executed before throwing.**

## 15. Why verify the proxy/wiring, not just annotations?

Spring method security is typically enforced by an AOP interceptor. Common pitfalls:

1. Missing `@EnableMethodSecurity` in the Spring context.
2. Tests calling `new OrderCommandService(...)`, bypassing the proxy.
3. Method security annotations placed on a code path **not invoked through the proxy**.
4. Test context missing security configuration due to module scoping.
5. Self-invocation `this.cancel(...)`, bypassing interceptors in proxy-based AOP.
6. Using private/final methods or incompatible class/proxy strategies.
7. Methods invoked from async/event processing after the security context has disappeared.

You can check whether the object is a Spring AOP proxy:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.aop.support.AopUtils;

@Test
void publicApiIsInjectedAsSpringProxy() {
    assertThat(AopUtils.isAopProxy(api)).isTrue();
}
```

**However:** a bean can be proxied for `@Transactional` or other advice, **not for `@PreAuthorize`**. Therefore, testing `AopUtils.isAopProxy` alone is **insufficient**. The *deny* test pair for missing authority and wrong owner proves the policy is actually enforced.

### Regression testing should deliberately break the policy

On an experimental branch, remove `@PreAuthorize` from the method or omit `@EnableMethodSecurity`. The deny tests must fail, rather than passing because a mock repository threw an exception on its own. Once confirmed, revert the change.

This catches cases where "the annotation is in the source, yet the test isn't actually verifying enforcement."

## 16. Self-invocation: a bypass point requiring explicit design

Example of a class with:

```java
@Service
class WrongOrderService {

    void runBatch(UUID orderId) {
        this.cancel(orderId); // Internal call, bypasses the Spring proxy.
    }

    @PreAuthorize("hasAuthority('orders:cancel')")
    public void cancel(UUID orderId) {
        // A mutation that needs protection.
    }
}
```

With standard Spring AOP proxies, `this.cancel(...)` is self-invocation, so it **does not pass through the Spring proxy interceptor**. Putting an annotation on `cancel` does not automatically protect internal calls.

Better approaches:

- Ensure sensitive operations are called **through a separate Spring bean/proxy**.
- Split `BatchOrderWorkflow` and `OrderCommands` into two beans; the workflow calls `OrderCommands` via injection, not `this`.
- If background automation has separate permissions, design a **dedicated use-case path** with a verified identity/policy rather than "skipping" annotations.
- Enforce sensitive invariants in DB mutation/persistence policy to limit impact if AOP is bypassed.
- Where deep-layer protection is truly needed, consider appropriate AOP weaving or domain authorization patterns, and test that mechanism explicitly.

**Testing:** write a case calling the workflow's public entrypoint (not directly calling a private helper) with an unauthorized principal and assert **no mutation**. If the workflow uses self-invocation and bypasses security, the test exposes that the design violates the invariant.

## 17. Object permissions must be re-checked at the point of write

`@PreAuthorize` may confirm Alice is the owner at time \(t_1\), yet ownership or status can change before `cancel` writes data at time \(t_2\).

```mermaid
sequenceDiagram
    participant A as Alice API call
    participant P as OrderPermission
    participant DB as Database
    participant B as Concurrent workflow
    A->>P: canCancel(orderId)
    P->>DB: SELECT owner = Alice
    DB-->>P: True
    B->>DB: Update owner/status
    A->>DB: UPDATE without owner predicate
    Note over A,DB: TOCTOU risk: wrong mutation if UPDATE lacks conditional predicate
```

Therefore `OrderStore.cancelOwnedBy(...)` must perform a conditional update or use appropriate locking/versioning. For multi-tenant business rules:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :order_id
  AND owner_id = :authenticated_user
  AND tenant_id = :trusted_tenant
  AND status = 'CONFIRMED';
```

Database integration tests should verify:

- Alice updates exactly one valid row.
- Bob updates **0 rows** for Alice's order.
- Re-updating an already cancelled order updates **0 rows** or returns the contract's business result.
- Two competing transactions cannot cancel an invalid state.
- Concurrent ownership/tenant changes do not cause a query lacking predicates to update the wrong row.
- `@Transactional` on the service is applied by Spring via the bean/proxy and does not leave partial commits.

**A module test with `@MockitoBean OrderStore` cannot prove the SQL above is correct.** You need DB integration tests with the real adapter and production-like transaction semantics as needed.

## 18. Never trust actor/tenant inputs supplied by the caller

Anti-pattern:

```java
public void cancel(UUID orderId, String claimedOwnerId) {
    if (store.ownerOf(orderId).equals(claimedOwnerId)) {
        store.cancelOwnedBy(orderId, claimedOwnerId);
    }
}
```

Here the caller can **self-declare** `claimedOwnerId=alice` to cancel Alice's order. Similarly, a `tenantId` taken from a request body is not proof that the user is allowed to access that tenant.

In the `SecurityContextHolder` code from section 7, the actor comes from **system-verified authentication**. In multi-tenant architectures, the tenant ID must be bound to a trusted source (verified JWT claims, trusted session context, or policy lookup) and checked for membership/entitlements.

Minimum cases to test:

| Scenario | Principal | Deliberately sent input | Result |
| --- | --- | --- | --- |
| Valid owner | Alice | Alice's order | Allow if authority suffices |
| IDOR | Bob | Alice's order UUID | Deny |
| Spoofed owner | Bob | Header/body `ownerId=alice` | Deny |
| Cross-tenant | Alice in tenant X | Tenant Y order UUID | Deny |
| Missing tenant claim | User without trusted tenant | Tenant Y UUID | Deny or per defined policy |
| Support staff with special permission | Support principal | Order needing intervention | Allow only per explicit support policy |

**Testing takeaway:** server-side authorization cannot rely on "hard-to-guess" object IDs or trusting request fields. A UUID is not a permission.

## 19. Cross-module callers: valid dependency does not mean valid authorization

An integration test can verify `support.internal.SupportWorkflow` calling the public API `orders.OrderCommands`.

```mermaid
flowchart TD
    SUPPORT["support.SupportWorkflow"]
    SUPPORT --> API["orders.OrderCommands (public API)"]
    API --> AUTH["Method-security interceptor"]
    AUTH --> POLICY["OrderPermission"]
    POLICY --> STORE["OrderStore"]
    VERIFY["ApplicationModules.verify()"]
    VERIFY -.->|"Controls dependencies"| SUPPORT
    VERIFY -.->|"Does not check identity"| AUTH
```

Additional checks:

1. `ApplicationModules.verify()` confirms `support` depends only on `orders`'s API and does not call `orders.internal`.
2. API authorization tests confirm an unauthorized principal is blocked.
3. Cross-module integration tests (if needed) confirm the workflow calls the **Spring bean `OrderCommands`**, not a `new` implementation.
4. Business effect tests confirm no mutations occur on forbidden objects.
5. If support has a privileged mechanism, test its dedicated authority/scope rather than relying on package name or "internal module."

**There is no "trusted by default" just because the caller is in the same process.** Trust boundaries and authorization policies must be expressed at the API or domain layer and tested. A module may have architectural permission to call an interface yet lack business permission to modify a specific order.

## 20. `@WithMockUser` tests method policy, not JWT mapping

`@WithMockUser(username="alice", authorities="orders:cancel")` creates a test `SecurityContext`. This is useful for verifying **method authorization**, but it skips:

- JWT signature verification.
- Expiration, issuer, and audience validation.
- JWT claim → Spring `GrantedAuthority` mapping.
- HTTP filter chain, CSRF/CORS/session policies.
- Handling missing/invalid bearer tokens at endpoints.

For example, a real token has `scope="orders.cancel"` while the application's `JwtAuthenticationConverter` maps it to `SCOPE_orders.cancel`, not `orders:cancel`. `@WithMockUser` tests still pass, whereas real HTTP requests can get rejected.

At least two layers should be separated:

| Layer | Input | What it proves |
| --- | --- | --- |
| Method API test | `@WithMockUser`, Java method call | `@PreAuthorize` and resource policy work |
| HTTP security integration | MockMvc/WebTestClient request with security filter chain | Endpoint security, authority mapping, 401/403 status |
| JWT cryptography test | Token signed with test key, local decoder/JWKS | Signature/issuer/audience/expiry validation |
| Production identity integration | Appropriate IdP, authorized environment | Separate end-to-end authn, not part of regular module tests |

Do not load **production JWT signing keys** into module tests. Use `@WithMockUser` for policy or ephemeral keys/test JWKS when actually testing the decoder.

## 21. HTTP-level verification example does not replace method tests

Suppose the system has a controller `POST /api/orders/{id}/cancel` calling `OrderCommands.cancel`. A MockMvc test can simulate JWT authentication:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Inside a @SpringBootTest + @AutoConfigureMockMvc class
// with suitable controller/filter chain and repository fixtures:
mockMvc.perform(
        post("/api/orders/{id}/cancel", orderId)
                .with(jwt().jwt(token ->
                        token.subject("bob"))
                        .authorities(
                                new SimpleGrantedAuthority(
                                        "orders:cancel"
                                )
                        ))
                .with(csrf())
).andExpect(status().isForbidden());
```

**This is a test body snippet**, assuming the controller exists and policy is configured so Bob does not own the order. Include `csrf()` when the endpoint/filter chain requires CSRF; stateless bearer APIs may have a different policy.

Important:

- Spring Security Test's `jwt()` **skips real token signing and verification**; it injects a test authentication to verify HTTP/authorization wiring.
- Calling `authorities(...)` directly assigns authorities and **does not test real claim mapping** of `JwtAuthenticationConverter`. To test mapping, test the converter or integrate a decoder/test token.
- 403 is the expected result when a caller is authenticated but lacks permission, per configured exception translation. When authentication is missing, HTTP usually returns 401; the exact status depends on the filter chain and auth entry point.
- An HTTP test **does not prove the module API itself is protected against Java callers** if authorization lives only on the controller.

## 22. Async, event listeners, and consumers: do not assume SecurityContext exists

A synchronous `@EventListener` running on the same thread may see the current security context. However, with `@Async`, schedulers, Kafka listeners, RabbitMQ consumers, or transaction callbacks, **the caller's HTTP context is not automatically guaranteed**.

`SecurityContextHolder` defaults to a ThreadLocal strategy. Therefore:

- Do not write business event handlers that silently depend on the prior HTTP request's identity when the consumer runs on another thread.
- Do not treat an unverified `actorId` field in a message as an "authenticated principal."
- If propagating security context across an in-process async task is required, consider the appropriate Spring Security `DelegatingSecurityContext...` mechanism and **test propagation**.
- Across a broker boundary, messages are processed under a **different trust model**: service identity, signatures/trusted envelopes, or explicit domain policies; never copy a user's bearer token into events arbitrarily.
- A public API requiring user permission may be **unsuitable for a background worker to call directly**. Design an automation command/use case with restricted permissions and auditing rather than disabling security across the module.

Illustrative contrast to avoid misunderstandings:

```text
Alice's HTTP request:
  Authentication = Alice on request thread
  OrderCommands.cancel(orderId) → method security checks Alice

Kafka listener:
  Separate worker thread, no Alice SecurityContext by default
  Calling OrderCommands.cancel(orderId) may be denied
  Needs a policy for message-processing identity / dedicated use case
```

**Never fix this by globally calling `SecurityContextHolder.setContext(adminContext)`** and forgetting to clear it, especially on thread pools; that can leak principals between tasks.

## 23. Testing negative side effects: "deny" must truly deny

An authorization test for a missing role that only asserts an exception **can pass falsely because a collaborator threw a different error** or the body executed a mutation before throwing. You must also check:

- The right exception type at the Java API: typically `AccessDeniedException`.
- No call to the mutation method when blocked by `@PreAuthorize`.
- No modified rows in the database in integration tests.
- No integration event published or broker message sent after denial.
- No sensitive data leaked in error responses or logs.

Example:

```java
assertThrows(
        AccessDeniedException.class,
        () -> api.cancel(forbiddenOrderId)
);

verify(store, never())
        .cancelOwnedBy(
                any(UUID.class), any(String.class)
        );
```

This assertion sits inside a test configured with the Spring context and Mockito imports. In DB integration tests, inspect the before/after state of the specific `orderId`, not just `repository.count()`.

**A security invariant requires negative proof**: "access is denied" and "no side effect occurred."

## 24. Exact test matrix for a public module API

| Case | Authentication | Authority | Object | Expected | Side effect |
| --- | --- | --- | --- | --- | --- |
| C1 – allow | Alice | `orders:cancel` | Alice's order | Call succeeds | One conditional update |
| C2 – missing scope | Alice | `orders:read` | Alice's order | Deny | No write |
| C3 – wrong owner/IDOR | Bob | `orders:cancel` | Alice's order | Deny | No write |
| C4 – anonymous | Anonymous | No cancel | Alice's order | Deny | No write |
| C5 – resource not found | Alice | `orders:cancel` | Unknown UUID | Deny | No write |
| C6 – admin role not granted by policy | Alice | `ROLE_ADMIN` | Alice's order | Deny | No write |
| C7 – cross-tenant | Alice tenant X | `orders:cancel` | Tenant Y order | Deny | No write |
| C8 – disallowed status | Alice | `orders:cancel` | Shipped/cancelled order | Deny | No write |
| C9 – race | Alice | `orders:cancel` | Ownership changes after precheck | Conditional update fails | No wrong write |
| C10 – cross-module caller | Support workflow | Actual identity | Public API | Same policy as any caller | Allowed/denied by permission |
| C11 – self-invocation | Internal workflow | Missing permission | Any order | Must not bypass | No write |
| C12 – HTTP JWT | Authenticated request | Claim mapping | Order per permission | 401/403/2xx per policy | Consistent with method API |

**Not every case needs live Kafka or a real DB**. Policy unit tests and module-level proxy tests cover many cases quickly; DB integration tests cover races and tenants; HTTP tests cover filters and claims; and architecture tests protect package references.

## 25. Database integration: stronger proof than mocks

To confirm the conditional update `cancelOwnedBy` works, use a DB test with the real implementation. Example scenario design:

```text
Fixture:
  Order A: owner=alice, tenant=X, status=CONFIRMED
  Order B: owner=bob,   tenant=X, status=CONFIRMED
  Order C: owner=alice, tenant=Y, status=CONFIRMED

Test with Alice tenant X:
  A → allowed, status becomes CANCELLED
  B → denied, status remains CONFIRMED
  C → denied, status remains CONFIRMED

Race test:
  Thread 1 policy checks A at time t1
  Thread 2 changes owner/status at time t2
  Thread 1 conditional UPDATE at time t3 affects 0 rows
  API must not return false success or update forbidden order
```

The actual test needs:

1. PostgreSQL Testcontainers or a DB with production-like transaction and concurrency behavior.
2. Per-test isolated schema, constraints, and fixtures.
3. Real service with `@Transactional` and real repository adapter.
4. Principal set up via Spring Security Test.
5. Concurrency controlled with latches/barriers/failpoints, not `Thread.sleep(...)` guessing timing.
6. Committed state read in an appropriate transaction; assert owner/tenant/status.
7. Data cleanup and executor shutdown.

**Do not treat a mocked `OrderStore.cancelOwnedBy(...)` returning 0 as proof that the SQL predicate is right.** A mock only tests how the service reacts when the store reports an update failure.

## 26. Authorization before event publishing and integration side effects

An order-cancellation use case may publish `OrderCancelled` or externalize to Kafka after updating the database. For denied callers:

```mermaid
flowchart LR
    API["OrderCommands.cancel"] --> AUTH{"Policy"}
    AUTH -->|"Deny"| END["Throw, no mutation"]
    AUTH -->|"Allow"| DB["Conditional UPDATE"]
    DB --> EVT["OrderCancelled event"]
    EVT --> BROKER[("Optional broker")]
```

If an event is published **before** authorization or **before** a valid transaction, the system can leak unauthorized notifications to other modules even if the method ultimately throws an exception.

A test suite should confirm:

- Denied calls **never** publish `OrderCancelled`.
- Allowed calls publish events per contract only when the mutation actually succeeds.
- Transaction rollbacks leave no false publications; with externalization/outbox, verify publication and recovery policies.
- Events contain no tokens or user data not permitted for publication.

`@ApplicationModuleTest` and `Scenario` can verify intra-module events. Broker integration tests are only needed when contracts actually go through Kafka/RabbitMQ. **Security policy must still be tested on the Java API path**; pure event tests do not protect controllers or method security.

## 27. Architectural verification with `ApplicationModules.verify()` is a separate gate

Architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

It helps detect:

- The `support` module importing `orders.internal.OrderStore` or `OrderCommandService`.
- Dependency cycles between modules.
- Violations of declared named interfaces or `allowedDependencies`.

**It does not automatically verify:**

- Whether `@EnableMethodSecurity` is enabled.
- Whether `@PreAuthorize` checks the right permissions.
- Whether callers Alice, Bob, or anonymous are allowed or denied.
- Owner/tenant races in the database.
- Whether HTTP JWTs are verified or claims map to the right authorities.

A public module API can be **structurally valid yet completely unprotected**. Conversely, a properly secured method can still belong to a module importing internal implementation details across boundaries. Therefore, both architecture and security tests must run in CI.

## 28. Anti-patterns that commonly make security tests pass falsely

| Anti-pattern | Why it is wrong | Check / fix |
| --- | --- | --- |
| Calling `new OrderCommandService` to test `@PreAuthorize` | Bypasses the AOP proxy | Inject `OrderCommands` from the Spring context |
| Asserting only `AopUtils.isAopProxy` | Proxy may exist for transactions, not security | Deny cases must throw `AccessDeniedException` |
| Testing only allowed users | Misses omitted or disabled policies | Test missing authority, cross-owner, anonymous |
| Checking roles only | Does not prevent IDOR/BOLA | Resource ownership/tenant policy |
| Using `@WithMockUser(roles="ADMIN")` to test `hasAuthority('orders:cancel')` | Authority strings differ | Use exact authorities, test prefix mismatches |
| Protecting only the controller | Internal module callers bypass HTTP chain | Method security on the public module API |
| `this.cancel(...)` inside the same bean | Proxy-based advice is not intercepted | Separate entrypoint bean or deeper policy |
| Reading owner/tenant from request body | Caller can spoof identity | Trusted authentication + server-side lookup |
| DB `UPDATE ... WHERE id=?` after ownership check | TOCTOU race | Conditional update with owner/tenant/status |
| Deny tests asserting only the exception | Side effects may already have happened | Verify no mutation/event, DB unchanged |
| Using mock store to claim SQL atomicity | Mock does not execute DB queries | Testcontainers DB integration |
| Using `@WithMockUser` to claim real JWT safety | Does not verify signatures or converters | Separate security filter/JwtDecoder tests |
| Async listeners expecting HTTP user context | No context guaranteed | Design service identity/context propagation |
| Letting background tasks bypass when auth is null | Fail-open | Separate audited automation policy |
| Disabling method security to get module tests passing | Tests no longer enforce policy | Include `@EnableMethodSecurity` in tests |

A good test must fail when a reviewer **intentionally removes the annotation**, alters permissions, or drops the owner check. If every test still passes, they do not truly protect public API authorization.

## 29. CI quality gates targeting the right authorization layers

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check fails"]
    ARCH -->|"Pass"| POLICY["Policy unit tests"]
    POLICY -->|"Fail"| BLOCK
    POLICY -->|"Pass"| MODULE["@ApplicationModuleTest: allow/deny via Spring proxy"]
    MODULE -->|"Fail"| BLOCK
    MODULE -->|"Pass"| DB["DB ownership/tenant/concurrency tests"]
    DB -->|"Fail"| BLOCK
    DB -->|"Pass"| HTTP["HTTP/JWT integration when API has endpoints"]
    HTTP -->|"Fail"| BLOCK
    HTTP -->|"Pass"| DONE["Required checks pass"]
```

Common build commands:

```bash
./mvnw test
./mvnw verify

./gradlew test
./gradlew check
```

However, tests only help when the build runner **actually discovers and runs** them. If DB/HTTP tests use an `*IT` suffix, Maven may require Failsafe or a configured Gradle integrationTest task. Inspect JUnit reports and CI required checks.

Non-negotiable rules:

- Never put `@Disabled` on a deny test "because it's flaky."
- Never turn off `@EnableMethodSecurity` in module tests to make context startup easier.
- Never use `continue-on-error: true` on mandatory security checks.
- Do not measure line coverage alone; measure **policy branches and negative cases**.
- Never put production credentials or real user data into fixtures.
- Isolate DB/concurrency tests with clear observability and controlled timeouts.
- Configure required checks to block merges when authorization tests fail.

A way to verify gate effectiveness: on a test branch, remove `@orderPermission.canCancel(...)`; **the cross-owner test must fail**. Remove `hasAuthority(...)`; **the missing-authority test must fail**. Revert after verification.

## 30. Diagnosing when authorization tests do not reflect production

Suppose production allows Bob to cancel Alice's order even though `@ApplicationModuleTest` is green. Check in order:

1. Does the test actually call **Spring-injected `OrderCommands`** or instantiate the service with `new`?
2. Is `@EnableMethodSecurity` present in both **test context and production context**?
3. Is the injected bean the exact implementation/proxy used at runtime?
4. Is `@PreAuthorize` placed on the actual method being called?
5. Is there self-invocation or a call path bypassing the Spring proxy?
6. Does the principal from `SecurityContext` have the same semantics in tests and runtime?
7. Does `hasAuthority` match the exact string (and `ROLE_` prefix)?
8. Does SpEL `#orderId` bind the right parameter? Is `@P` needed?
9. Does the policy look up **the owner and tenant of the exact orderId**?
10. Can requests spoof `ownerId`/`tenantId` via body or headers?
11. Does the SQL update include owner/tenant/status predicates to prevent TOCTOU?
12. Is an async listener or scheduler calling the API with a missing or wrong identity?
13. Does the test assert zero mutations/events on denial?
14. Does the HTTP JWT converter produce the authorities assumed by `@WithMockUser` tests?
15. Does CI actually execute the deny tests and fail when annotations are removed?

If an unauthorized user passes without `AccessDeniedException`, **do not add an ad-hoc check only in the controller to make the test pass**. Find the boundary a Java caller can bypass and enforce protection there.

## 31. Self-check exercises

**Question 1.** `ApplicationModules.verify()` passes when `support` imports `orders.OrderCommands`. Is Bob automatically allowed to cancel Alice's order?

**Answer:** No. Architecture permits the type dependency but does not decide principal/object authorization.

**Question 2.** `@PreAuthorize` is on the method, yet the test uses `new OrderCommandService(store)`. Does that verify method security?

**Answer:** No. You must invoke the Spring bean/proxy via injection so advice runs.

**Question 3.** Does `@WithMockUser(roles="ADMIN")` always satisfy `hasAuthority('orders:cancel')`?

**Answer:** No. Roles generate authorities with a `ROLE_` prefix by default and do not grant `orders:cancel`.

**Question 4.** Alice has authority `orders:cancel` but tries to cancel Bob's order. What vulnerability occurs if the policy checks only the authority?

**Answer:** IDOR/BOLA: permission to perform the operation type without permission on the specific object. Ownership/tenant checks are required.

**Question 5.** An API takes `ownerId` from the request body to decide whether cancellation is allowed. Is that safe?

**Answer:** No. Callers can spoof it; derive trusted identity from authentication and verify against server-side data.

**Question 6.** A deny test asserts `AccessDeniedException`, yet the service updates the row before throwing. What is missing?

**Answer:** Assertions for zero side effects: `verify(..., never())` or unchanged DB state, plus checking no events were published.

**Question 7.** After `OrderPermission` reads owner=Alice, another transaction changes owner to Bob; the API still updates by orderId. What is the fix?

**Answer:** Conditional DB mutation including owner/tenant/status and appropriate transactions/locking, not just a precheck.

**Question 8.** `@WithMockUser` tests pass, yet real JWTs lack the mapped authority. What test needs to be added?

**Answer:** HTTP filter/`JwtAuthenticationConverter` or decoder integration tests, because `@WithMockUser` does not verify real tokens or claim mapping.

**Question 9.** An `@Async` listener calls `OrderCommands.cancel(...)` with no `SecurityContext`. Should you set a global ADMIN context?

**Answer:** No. Design a restricted automation identity/use case policy, or propagate context across an explicit trust boundary and test it separately.

**Question 10.** In Spring AOP, does `this.cancel(...)` reliably run `@PreAuthorize`?

**Answer:** No, not with standard proxy-based self-invocation. Call through a proxy or enforce protection at an appropriate deeper boundary.

**Question 11.** Why is `AopUtils.isAopProxy(api) == true` not enough?

**Answer:** The bean may be proxied for transactions or other advice. Deny tests are needed to prove authorization is actually enforced.

**Question 12.** A suite only tests authorized principals. What change could strip all security while keeping the suite green?

**Answer:** Removing `@EnableMethodSecurity` or `@PreAuthorize`. Negative tests and mutation checks verify regression detection.

## 32. Pre-merge checklist

- **Public API:** other modules inject only the public interface `OrderCommands`, never importing `orders.internal`.
- **Policy:** identity, authority, owner, tenant, and resource state are clearly defined.
- **Method security:** `@EnableMethodSecurity` is active in tests and production; `@PreAuthorize` is on the invoked method.
- **Spring proxy:** tests invoke the injected bean, never `new`, when verifying annotation enforcement.
- **Positive case:** valid owner/authority updates the intended object.
- **Negative cases:** missing scope, IDOR, anonymous, missing resource, and tenant mismatch are all denied.
- **No side effects:** denied calls write nothing to the DB and publish no events or broker messages.
- **Trusted identity:** owner/tenant use verified authentication, never trusting request payloads.
- **DB guard:** mutations enforce owner/tenant/status conditions, and concurrency is tested separately.
- **No bypass:** self-invocation, helpers, schedulers, and async paths cannot evade the policy.
- **HTTP/JWT:** authn/claim mapping are tested separately; `@WithMockUser` is not mistaken for signature verification.
- **Architecture:** `ApplicationModules.verify()` protects package/API boundaries and `allowedDependencies`.
- **CI:** deny tests, module tests, DB/HTTP integration, and required checks actually run.
- **Regression:** removing annotations or owner predicates in an experimental branch causes the expected tests to fail.

**Key takeaway:** Public APIs in Spring Modulith define **which modules may depend on which Java types**, not which callers have business permission. Verify authorization by invoking **public module APIs through Spring-managed proxies**, using explicit test principals and an allow/deny matrix, and verifying **zero side effects** upon denial. Combine method security with **conditional database mutations**, and test JWT/HTTP and async boundaries separately. `ApplicationModules.verify()`, `@ApplicationModuleTest`, and CI quality gates must coexist because each layer protects a different kind of boundary.
