# Operation-Based Authorization and Protecting the Service Layer

## 1. Why Is Successful SOAP Authentication Still Not Enough?

In Spring Web Services (Spring-WS), a SOAP request can be authenticated via HTTP Basic, mTLS, WS-Security UsernameToken, or XML Signature. However, **knowing who is calling** does not mean **that caller is permitted to perform every business operation**.

For example, shipping partner `partner-a` may be permitted to look up shipments under account `ACCT-A`, yet must not:

- View shipments belonging to account `ACCT-B`.
- Cancel a shipment that has already been delivered or settled.
- Create shipments under another partner's name.
- Approve a transaction that they initiated themselves.
- Invoke administrative operations reserved for internal staff.

If the system checks only `wsse:UsernameToken` and lets every request enter `ShipmentService`, unauthorized actions can still be executed using XML that is completely valid against the XSD.

This lesson belongs to the **Spring Security Integration** chapter of the **SPRING_WEB_SERVICES** module, on the **contract-first** SOAP track covering XSD/WSDL design, JAXB/OXM, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

The focus is **authorization at the application/service layer** using Spring Security Method Security, combining permission checks by operation, partner/tenant, record ownership, and business state.

### Objectives

After this lesson, you will be able to:

1. Distinguish authentication, authorization, request validation, and business invariants.
2. Explain why SOAP routing by QName/SOAPAction is not authorization.
3. Enable Spring Security Method Security with `@EnableMethodSecurity`.
4. Use `@PreAuthorize` to protect `GetShipmentStatus`, `CreateShipment`, and `CancelShipment`.
5. Structure permissions by **operation** and **resource ownership/tenant** rather than role names alone.
6. Design a policy bean reading `Authentication` from a trusted `SecurityContext`.
7. Ensure identities from WSS4J/HTTP/mTLS are verified **before** use inside services.
8. Prevent IDOR/BOLA, cross-tenant operations, self-invocation bypasses, and TOCTOU.
9. Distinguish `@PreAuthorize` from `@PostAuthorize`/`@PostFilter`; avoid authorizing after data has already been written.
10. Map authorization denials to safe SOAP Faults/transport responses.
11. Write unit, integration, and security tests covering services, SOAP endpoints, principal mapping, and transactions.

## 2. Four Independent Security Questions

| Question | Enforcement Layer | Example |
| --- | --- | --- |
| **Is the request contract-valid?** | XSD/SOAP validation | `shipmentId` has the right type; element has the right QName |
| **Who is calling?** | Authentication: HTTP/TLS/WS-Security | `partner-a` verified by WSS4J |
| **Are they permitted to run this operation on this object?** | Authorization: Spring Security + domain policy | Does `partner-a` hold `SHIPMENT_CANCEL` on `SHP-1042`? |
| **Is the operation valid in the current state?** | Business invariants/transaction | Can a `DELIVERED` shipment be canceled? |

A request can be **XSD-valid** and have a **valid UsernameToken**, yet still be **unauthorized** for the shipment. Conversely, an authorized caller can send a command that violates business state.

**Authorization does not replace business validation; business validation does not replace authorization.**

### 2.1. Distinguishing Authentication and Authorization

- *Authentication* produces a verified identity along with relevant metadata.
- *Authorization* decides whether a specific access request is granted at that moment.
- *Role/authority* describes a broad permission or permission group.
- *Ownership/tenant relationship* links an identity to specific records/units in the data store.
- *Business rules* may depend on state, limits, time, or separation of duties.

Do not collapse all of these meanings into a single `isAdmin` boolean.

## 3. Why the SOAP Endpoint Is Not the Final Authorization Boundary

A contract-first operation is typically routed by payload root:

```java
@Endpoint
public class ShipmentEndpoint {

    private static final String NS =
        "urn:example:shipment:v1";

    private final ShipmentApplicationService shipmentService;

    public ShipmentEndpoint(
            ShipmentApplicationService shipmentService) {
        this.shipmentService = shipmentService;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse getStatus(
            @RequestPayload GetShipmentStatusRequest request) {
        // Mapping SOAP DTO -> application command -> SOAP response.
        return toSoapResponse(shipmentService.getStatus(
            new ReadShipmentCommand(
                request.getAccountId(),
                request.getShipmentId())));
    }
}
```

This snippet assumes JAXB types `GetShipmentStatusRequest`/`GetShipmentStatusResponse` and mapper `toSoapResponse` already exist. Import the annotations from `org.springframework.ws.server.endpoint.annotation`; `@Endpoint`/`@PayloadRoot`/`@RequestPayload`/`@ResponsePayload` belong to Spring-WS, **not** Spring Security.

`@PayloadRoot` determines **which method receives XML with a given QName**; it does not decide whether the caller may read the record. `SOAPAction` is also merely binding/routing metadata, **not a trustworthy authority**.

### 3.1. Why Place Authorization on the Service?

`ShipmentApplicationService.getStatus(...)` may be called from:

- SOAP `GetShipmentStatus`.
- A REST endpoint or internal GraphQL adapter.
- A Kafka/RabbitMQ consumer.
- A scheduled reconciliation job.
- An admin UI service.
- Test/integration adapters.

If `if (isAuthorized)` lives only in the SOAP endpoint, another adapter calling the same service will bypass the policy. Placing protection at the **public service use-case boundary** gives a business operation one consistent authorization enforcement point.

That does not mean dropping HTTP/SOAP security at the edge. **Defense in depth** combines transport authentication, WS-Security, service authorization, and in-transaction state checks.

## 4. Flow From SOAP Identity to Service Authorization

```mermaid
flowchart TD
    A[SOAP request] --> B[HTTP/TLS identity & gateway policy]
    B --> C[SOAP parser / XML security / schema]
    C --> D[WSS4J verify token/signature/timestamp]
    D --> E{Authentication trusted?}
    E -->|No| X[Reject before endpoint]
    E -->|Yes| F[Trusted principal + mapped authorities]
    F --> G[Spring SecurityContext]
    G --> H[SOAP endpoint maps JAXB -> command]
    H --> I[Spring Method Security @PreAuthorize]
    I --> J{Operation + resource allowed?}
    J -->|No| K[AccessDeniedException / sanitized Fault]
    J -->|Yes| L[Application service transaction]
    L --> M[Domain invariants / conditional update]
    M --> N[Response / audit]
```

**Never take a username, `tenantId`, or role from the SOAP Body/Header and place it directly into `SecurityContext` before WSS4J completes verification.** Those fields are sender-controlled data.

### 4.1. WSS4J Validation Does Not Automatically Give Method Security a Principal

`Wss4jSecurityInterceptor` checks the security actions you configure, such as `UsernameToken`, `Signature`, and `Timestamp`. Depending on the handler/integration:

- Some Spring Security integration handlers authenticate through `UserDetailsService` and populate `SecurityContextHolder` per their design.
- A custom `WSPasswordCallback` that merely supplies a shared secret to WSS4J **must not be assumed** to create an authenticated Spring Security `Authentication` as well.
- For XML Signature/X.509, successfully verifying a signature does not mean a Spring Security principal and authorities were created automatically.

There must be a **post-verification trusted mapping step** from the verified security result to principal/authorities, or an official integration handler tested to behave that way. Never construct a `UsernamePasswordAuthenticationToken` from `wsse:Username` before the token is verified.

### 4.2. SecurityContext Must Have Request Scope

In a servlet stack, `SecurityContextHolder` defaults to a thread-local strategy. When integrating SOAP security manually:

1. Context must reflect **only the current request**, never reused from an earlier request.
2. Authentication creation runs only after SOAP security verifies.
3. Context must be **cleared after the request**, including on Faults/exceptions.
4. For `@Async` or thread pools, propagation must be designed explicitly.
5. Never store the current principal in a static field or mutable singleton service.

Write an integration test sending two consecutive requests on the same thread/connection and proving identity never leaks into the second request.

## 5. Designing an Operation-Based Permission Table

Suppose a shipment service exposes these operations:

| SOAP Operation | Service Authority | Additional Data Checks | Risk if Omitted |
| --- | --- | --- | --- |
| `GetShipmentStatus` | `SHIPMENT_READ` | Partner has grant on account and shipment belongs to account | Leaks another tenant's shipment data |
| `CreateShipment` | `SHIPMENT_CREATE` | Partner allowed to create under account; active quota and contract | Creates shipments under someone else's name |
| `CancelShipment` | `SHIPMENT_CANCEL` | Right tenant, cancelable state, time constraints | Unauthorized or post-delivery cancellation |
| `ApproveShipmentAdjustment` | `SHIPMENT_APPROVE` | Approver differs from initiator; limits and state | Self-approval of edits/limits |
| `ListShipmentHistory` | `SHIPMENT_READ` | Query always scoped to account/partner | Lists another tenant's history |
| `RotatePartnerCredential` | `SECURITY_ADMIN` | Admin authority and strong authentication | Takeover of SOAP integration |

Authority is not a string sent by the client in the request. It must be issued by a **trusted identity mapping** or verified identity service.

### 5.1. Operation-Level vs. Resource-Level

`hasAuthority('SHIPMENT_READ')` only indicates the caller may **perform read-type actions** in general. It does not determine whether `partner-a` may read `SHP-1042`.

To prevent **Broken Object Level Authorization (BOLA)/IDOR**, policies must check the **actual resource ID** or apply tenant filters directly in database queries. Never merely check that `accountId` is present in the request and trust that value.

## 6. Enabling Spring Security Method Security

Modern Spring Security supports `@EnableMethodSecurity`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity(prePostEnabled = true)
public class ShipmentMethodSecurityConfiguration {
}
```

`prePostEnabled = true` enables annotations such as `@PreAuthorize` and `@PostAuthorize`; it is the default on `@EnableMethodSecurity`, though stating it explicitly clarifies intent.

Notes:

- Having `spring-boot-starter-security` on the classpath **does not automatically enable** method security.
- `@EnableMethodSecurity` replaces legacy `@EnableGlobalMethodSecurity` in modern Spring Security.
- Place this configuration in the application context where the service beans are created.
- `@Secured` and `@RolesAllowed` have their own activation flags; do not assume `prePostEnabled` turns them on.
- Examples use Java 17+, Spring-WS 4.x, and Spring Security Method Security 6.x/7.x; verify against your exact product version.

### 6.1. Execution Mechanism

`@PreAuthorize` typically runs via a **Spring AOP proxy** around Spring-managed beans. When callers invoke a service **through its proxy**, security advice evaluates the expression before running the method. If it fails, Spring Security throws `AccessDeniedException` or executes the configured denial handler.

Never instantiate `new ShipmentApplicationService(...)` in production expecting annotations to block calls: manually constructed instances bypass Spring proxies.

## 7. Authority and Role: Avoiding `ROLE_` Prefix Confusion

Two common expressions:

```java
@PreAuthorize("hasAuthority('SHIPMENT_CANCEL')")
@PreAuthorize("hasRole('SHIPMENT_OPERATOR')")
```

Their semantics differ:

- `hasAuthority('SHIPMENT_CANCEL')` matches the **exact** `GrantedAuthority` string.
- `hasRole('SHIPMENT_OPERATOR')` normally maps to `ROLE_SHIPMENT_OPERATOR` using the default role prefix; apps can configure another prefix.
- `SCOPE_shipment.read` is a common OAuth2 scope-mapping convention; it does not exist automatically merely because a service uses SOAP.

**Recommendation:** adopt a consistent convention for operation permissions/authorities, such as `SHIPMENT_READ` and `SHIPMENT_CANCEL`; write tests verifying identity-to-`GrantedAuthority` mapping.

### 7.1. Mapping From Partner Identity to Authorities

Example logic:

```text
Verified WSS4J identity: partner-a
Trusted partner registry:
  partner-a -> SHIPMENT_READ, SHIPMENT_CREATE
  partner-b -> SHIPMENT_READ, SHIPMENT_CANCEL
Resulting Spring Security Authentication:
  name=partner-a
  authorities=[SHIPMENT_READ, SHIPMENT_CREATE]
```

This mapping must execute **after** identity verification. Never accept:

```xml
<sec:roles>SHIPMENT_CANCEL,SECURITY_ADMIN</sec:roles>
```

submitted by the partner in a SOAP Header or Body as `GrantedAuthority` values. Even for signed attributes/claims, still verify signatures, audience, issuer, lifetime, and policy before use.

## 8. Service Commands Should Not Depend on JAXB

Once SOAP parsing and JAXB finish, the endpoint should construct **application commands** free of SOAP-specific types:

```java
public record ReadShipmentCommand(
        String accountId,
        String shipmentId) {}

public record CreateShipmentCommand(
        String accountId,
        String customerReference,
        String destinationCode) {}

public record CancelShipmentCommand(
        String accountId,
        String shipmentId,
        String reason,
        String requestId) {}
```

These records are **application-defined**; they are not generated JAXB classes. Benefits:

- Services can be tested without building SOAP Envelopes.
- Can be invoked from REST/message consumers through the exact same service boundary.
- Decouples XML security/XSD from authorization and domain invariants.
- Reduces the risk of a DTO field like `adminOverride=true` being mistaken for a permission.

Never pass a SOAP-client-supplied `Authentication` inside a command. Obtain trusted principals from the security context or a verified server-owned actor abstraction.

## 9. Protecting Services With @PreAuthorize

Example service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ShipmentApplicationService {

    private final ShipmentRepository shipments;

    public ShipmentApplicationService(
            ShipmentRepository shipments) {
        this.shipments = shipments;
    }

    @Transactional(readOnly = true)
    @PreAuthorize(
        "hasAuthority('SHIPMENT_READ') and " +
        "@shipmentAuthorization.canRead(authentication, #p0)")
    public ShipmentStatusView getStatus(
            ReadShipmentCommand command) {

        return shipments.requireStatusForAccount(
            command.shipmentId(), command.accountId());
    }

    @Transactional
    @PreAuthorize(
        "hasAuthority('SHIPMENT_CANCEL') and " +
        "@shipmentAuthorization.canCancel(authentication, #p0)")
    public void cancelShipment(
            CancelShipmentCommand command) {

        int updated = shipments.cancelIfPendingForAccount(
            command.shipmentId(),
            command.accountId(),
            command.reason(),
            command.requestId());

        if (updated != 1) {
            throw new ShipmentStateConflictException(
                "Shipment cannot be cancelled in current state");
        }
    }
}
```

`ShipmentRepository`, `ShipmentStatusView`, and `ShipmentStateConflictException` are **application-defined types**. You must implement them in your project/exercise; Spring-WS does not provide them.

### 9.1. Why Use `#p0`?

In Method Security SpEL, `#p0` refers to the method's first argument. This avoids relying on whether the parameter name `command` was preserved in bytecode via `-parameters`.

An equivalent expression when parameter-name discovery is configured properly:

```java
@PreAuthorize(
    "hasAuthority('SHIPMENT_READ') and " +
    "@shipmentAuthorization.canRead(authentication, #command)")
```

If parameter ordering changes, `#p0` must also be updated. Large codebases may use custom method security authorization managers or custom annotations to reduce SpEL fragility during refactors.

### 9.2. Why Not Use Only `@PreAuthorize("isAuthenticated()")`?

`isAuthenticated()` or `hasAuthority('SHIPMENT_READ')` alone cannot tell which tenant owns the requested resource. A principal in tenant A can read tenant B if the repository fetches by `shipmentId` without checking ownership.

**Enforce both operation authority and resource policy.**

## 10. Policy Bean: Checking Principal, Account, and Resource Together

One clean structure separates `ShipmentAuthorization` from the service so the policy can check grants and ownership:

```java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("shipmentAuthorization")
public class ShipmentAuthorization {

    private final PartnerAccountGrantRepository grants;
    private final ShipmentRepository shipments;

    public ShipmentAuthorization(
            PartnerAccountGrantRepository grants,
            ShipmentRepository shipments) {
        this.grants = grants;
        this.shipments = shipments;
    }

    public boolean canRead(
            Authentication authentication,
            ReadShipmentCommand command) {

        if (!trustedAuthentication(authentication) ||
                command == null ||
                isBlank(command.accountId()) ||
                isBlank(command.shipmentId())) {
            return false;
        }

        return grants.hasActivePermission(
                    authentication.getName(),
                    command.accountId(),
                    "SHIPMENT_READ")
            && shipments.belongsToAccount(
                    command.shipmentId(),
                    command.accountId());
    }

    public boolean canCancel(
            Authentication authentication,
            CancelShipmentCommand command) {

        if (!trustedAuthentication(authentication) ||
                command == null ||
                isBlank(command.accountId()) ||
                isBlank(command.shipmentId())) {
            return false;
        }

        return grants.hasActivePermission(
                    authentication.getName(),
                    command.accountId(),
                    "SHIPMENT_CANCEL")
            && shipments.belongsToAccount(
                    command.shipmentId(),
                    command.accountId());
    }

    private static boolean trustedAuthentication(
            Authentication authentication) {
        return authentication != null
            && authentication.isAuthenticated()
            && !(authentication instanceof AnonymousAuthenticationToken);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

`PartnerAccountGrantRepository` and `ShipmentRepository` are application abstractions. Their implementations must not read untrusted XML/headers; they should load grants and ownership from authoritative datastores/server-owned policies.

**Warning:** `authentication.isAuthenticated()` reflects only the flag inside the Spring Security object. An `Authentication` built **improperly from an unverified SOAP Header** can still be marked authenticated. Ensuring **`SecurityContext` provenance** is therefore a prerequisite; policy code cannot patch a forged context.

### 10.1. False Branches Must Deny

- Missing `Authentication`: deny.
- `AnonymousAuthenticationToken`: deny.
- Missing command/resource ID: deny or reject as invalid input before policy.
- Missing grant: deny.
- Shipment does not belong to account: deny.
- Data access failure: **never return `true`** or skip policy.

Never write `catch (Exception e) { return true; }` "so the system stays up when the permissions table fails."

## 11. Verify the Shipment Belongs to the Account, Not Just Client-Supplied accountId

An attacker request might declare:

```xml
<sh:GetShipmentStatusRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:accountId>ACCT-A</sh:accountId>
  <sh:shipmentId>SHP-OF-ACCT-B</sh:shipmentId>
</sh:GetShipmentStatusRequest>
```

If policy asks only "may `partner-a` read `ACCT-A`?" and then the service calls `findByShipmentId`, it can return account B's shipment. That is **BOLA/IDOR**.

You need **two links**:

1. `principal partner-a` holds `SHIPMENT_READ` on `ACCT-A`.
2. `shipment SHP-OF-ACCT-B` does **not** belong to `ACCT-A` → deny.

Even better, repository queries should scope by both `shipmentId` and `accountId` (plus tenant conditions if applicable):

```sql
SELECT shipment_id, status, updated_at
FROM shipments
WHERE shipment_id = :shipmentId
  AND account_id = :accountId
```

This SQL is a **sample**, not a Spring-WS schema or dialect. Never concatenate raw XML strings into SQL queries; use prepared statements/JPA parameters.

### 11.1. Do Not Disclose Whether Another Tenant's Record Exists

A detailed message such as:

> "SHP-OF-ACCT-B exists but belongs to account B."

leaks information. Public SOAP Faults should return an intentional reason/code like `ACCESS_DENIED` or `NOT_FOUND_OR_NOT_PERMITTED` per security policy and contract. Internal systems can record finer technical classifications in access-restricted audits.

## 12. Creating Data: Account Must Not Be Blindly Inferred From Payload

For `CreateShipment`, the client submits `accountId` requesting creation under that account. The server must:

1. Check `SHIPMENT_CREATE` authority.
2. Check the verified principal's grant on that account.
3. Check account active status, quota, partner contract, and business limits.
4. Assign **owner/tenant from server-side account lookup**, never trusting a client-supplied `ownerPartnerId` field.
5. Check the idempotency key before creating side effects.

Example security boundary:

```java
@Transactional
@PreAuthorize(
    "hasAuthority('SHIPMENT_CREATE') and " +
    "@shipmentAuthorization.canCreate(authentication, #p0)")
public ShipmentCreationResult createShipment(
        CreateShipmentCommand command) {
    // 1. Check idempotency; database lock/constraint.
    // 2. Load authorized account (server-side).
    // 3. Check quota and business validation.
    // 4. Persist shipment with owner from account, not caller field.
    // 5. Write audit/outbox within the transaction.
    return creationWorkflow.create(command);
}
```

`shipmentAuthorization.canCreate` and `creationWorkflow` here are methods/beans **to be implemented**, not built-in APIs. `@PreAuthorize` is only a pre-method check; the domain still must enforce data invariants.

### 12.1. Client-Supplied IDs Are Hints, Never Permissions

Even if a request carries `companyCode`, `tenantId`, or `delegatedBy`, those values never elevate privileges. When delegation is supported, policy must verify the delegation relationship from a trusted source, including validity window, scope, and delegator.

## 13. Canceling a Shipment: Operation Permission Plus Business State

`CancelShipment` is a side-effecting command. Separate two conditions:

**Authorization:**

```text
Does partner-a hold SHIPMENT_CANCEL on ACCT-A?
Does SHP-1042 belong to ACCT-A?
Has the caller's grant been revoked?
```

**Business invariant:**

```text
Is SHP-1042 currently PENDING/READY?
Has it already been handed to the carrier?
Are there special approval or penalty policies?
Was RequestId previously used with a different payload?
```

A caller authorized to cancel may still be rejected because the shipment is already `DELIVERED`. That is a **state conflict/business rejection**, not an authentication error.

### 13.1. Conditional Updates to Reduce Races

Sample SQL:

```sql
UPDATE shipments
SET state = 'CANCELLED',
    cancellation_reason = :reason
WHERE shipment_id = :shipmentId
  AND account_id = :accountId
  AND state = 'PENDING'
```

The service verifies `affectedRows == 1` and enforces transactions/idempotency. In practice, policy may also need to check the actor grant **inside the transaction**, paired with optimistic/pessimistic locking, a version column, or proper constraints.

Never `SELECT` the state in one transaction and then issue an unconditional `UPDATE` in another: the state can change between the two steps.

## 14. TOCTOU and @Transactional: Pre-Checks Alone May Not Suffice

**Time-of-check to time-of-use (TOCTOU)** occurs when policy checks state/permissions at time A, yet data changes before the method executes the update at time B.

Example:

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as @PreAuthorize policy
    participant D as Database
    participant S as Service
    C->>P: CancelShipment(SHP-1042)
    P->>D: Verify grant + ownership
    D-->>P: Allowed
    Note over D: Grant revoked or shipment state changed
    P->>S: Invoke service
    S->>D: UPDATE shipment
    D-->>S: Updated?
```

**`@PreAuthorize` alone does not provide database atomicity.** Practical defenses:

- Keep critical invariants inside the **transaction**.
- Use conditional SQL updates / JPA optimistic locking.
- Where needed, load grants/ownership under appropriate isolation/locking policies.
- Enforce unique constraints and idempotency records for retryable commands.
- Test concurrent updates, mid-flight grant revocations, and duplicate requests.
- Do not assume AOP advice ordering between `@Transactional` and `@PreAuthorize` always places the policy DB lookup inside the same transaction; verify your configuration or recheck invariants inside the transaction.

### 14.1. @PostAuthorize Is Unsuitable for Write-Then-Check

Wrong example:

```java
@PostAuthorize("returnObject.ownerPartnerId() == authentication.name")
public ShipmentCreationResult createShipment(
        CreateShipmentCommand command) {
    return repository.insert(command); // Already written!
}
```

Denial after a write happens **after the side effect**. Even if a transaction proxy might roll back under certain advisor orders, never base security on unverified advice-ordering assumptions. Prefer **pre-authorization + transactional/domain invariants**, never post-authorization to "undo" executed writes.

## 15. When Should You Use @PostAuthorize?

`@PostAuthorize` inspects the return value **after the method completes**; it can be useful when ownership is known only after reading and the operation **has no side effects**.

Example:

```java
import org.springframework.security.access.prepost.PostAuthorize;

@PostAuthorize(
    "returnObject != null and " +
    "returnObject.ownerPartnerId() == authentication.name")
public OwnedShipmentView readForOwner(String shipmentId) {
    return repository.loadView(shipmentId);
}
```

`OwnedShipmentView` is a domain projection exposing `ownerPartnerId()`. This pattern still has limitations:

- The database already read the data before denial.
- Reads can trigger indirect side effects (caches, audits, external calls).
- Exceptions/logs might leak metadata prior to the security decision unless guarded.
- For sensitive data, **tenant-scoped queries upfront** are usually superior.

Never use `@PostAuthorize` as your sole BOLA defense when you can enforce ownership in a scoped query.

## 16. @PostFilter and Collection Authorization

Spring Security provides `@PostFilter` to filter a returned collection after a method runs:

```java
@PostFilter(
    "filterObject.ownerPartnerId() == authentication.name")
public List<OwnedShipmentView> listShipments() {
    return repository.findAllRecent();
}
```

This is an **API demonstration pattern**, not a recommended production default. Drawbacks:

- The query loads other tenants' data into memory first.
- Pagination breaks: a 50-row page may shrink to 2 rows after filtering.
- Risk of side effects/caches/audits touching unauthorized records.
- Misconfiguration or bypassing the proxy skips the filter.
- Large datasets cause memory/performance bottlenecks.

**Prefer filtering in the database query** by verified account/tenant/grants, and test that queries never return out-of-scope rows.

### 16.1. @PreFilter Does Not Replace Ownership Checks

`@PreFilter` can filter input collections, yet it does not automatically prove resource IDs belong to the right tenant. For batch writes, validate each item, quotas, and transaction semantics explicitly before executing.

## 17. Custom Policy Beans vs. Complex SpEL

You could pack all logic into the annotation:

```java
@PreAuthorize(
  "hasAuthority('SHIPMENT_CANCEL') and #p0.accountId() == " +
  "authentication.name and #p0.shipmentId() != null")
```

However, this expression is both unwieldy and **models the domain inaccurately** if `authentication.name` is a partner ID rather than an account ID; it also skips checking shipment-to-account ownership, state, and grants.

Better:

```java
@PreAuthorize(
  "hasAuthority('SHIPMENT_CANCEL') and " +
  "@shipmentAuthorization.canCancel(authentication, #p0)")
```

A policy bean lets you:

- Verify grants/relationships against server-side data.
- Reuse rules across transports.
- Unit-test allowed/denied scenarios cleanly.
- Reduce duplication and SpEL typos.
- Keep service methods readable with clear security intent.

Still, **never turn an authorization bean into the place performing primary business writes**. Keep permission checks explicit and as side-effect-free as possible.

## 18. Custom Meta-Annotations for Common Permissions

When multiple service methods share the same **operation authority**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.access.prepost.PreAuthorize;

@Target({ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@PreAuthorize("hasAuthority('SHIPMENT_READ')")
public @interface CanReadShipments {
}
```

Then:

```java
@CanReadShipments
public ShipmentListPage listForAccount(
        String accountId, PageRequest page) {
    // Query must still be scoped to an authorized account.
    return repository.pageForAuthorizedAccount(accountId, page);
}
```

**A meta-annotation checking only broad `SHIPMENT_READ` does not replace resource-level checks.** On specific methods, combine operation and scope in one policy expression. Avoid placing two separate `@PreAuthorize` annotations on the same method; Spring Security does not support stacking repeatable `@PreAuthorize` annotations as an automatic "AND."

## 19. Protecting the Public Service Boundary Instead of Private Helpers

Spring Method Security normally works through proxies:

```java
@Service
public class WrongShipmentService {

    public void cancel(String shipmentId) {
        // self-invocation: calls method on the same instance.
        cancelSecured(shipmentId);
    }

    @PreAuthorize("hasAuthority('SHIPMENT_CANCEL')")
    public void cancelSecured(String shipmentId) {
        // Side effect; this.cancelSecured can bypass the proxy.
    }
}
```

**Mistake:** a method on the same object calls an annotated method on `this`. That call skips the Spring AOP proxy, so security advice may not run.

### 19.1. How to Fix It

Place the secured method on a Spring-managed bean injected through a proxy from the caller:

```java
@Service
public class ShipmentWorkflow {

    private final SecuredShipmentCommands securedCommands;

    public ShipmentWorkflow(
            SecuredShipmentCommands securedCommands) {
        this.securedCommands = securedCommands;
    }

    public void cancel(CancelShipmentCommand command) {
        securedCommands.cancel(command);
    }
}

@Service
public class SecuredShipmentCommands {

    @PreAuthorize(
        "hasAuthority('SHIPMENT_CANCEL') and " +
        "@shipmentAuthorization.canCancel(authentication, #p0)")
    public void cancel(CancelShipmentCommand command) {
        // Transactional business command.
    }
}
```

AspectJ mode can address advanced cases, though it requires weaving setup and testing. The maintainable default is **external calls across proxied service beans**.

### 19.2. Final/Private Methods and Framework Proxies

Certain final/private methods or classes cannot be proxied as expected under JDK proxy/CGLIB/Kotlin settings. Never assume an annotation in source code means advice runs at runtime. Test by invoking the real bean in an application context and proving denial occurs.

## 20. Where Does Method Security Sit in Project Structure?

```text
soap/
  ShipmentEndpoint                  // JAXB request/response, QName, SOAP Fault
  ShipmentSoapMapper                // SOAP DTO -> command

security/
  SpringMethodSecurityConfiguration // @EnableMethodSecurity
  ShipmentAuthorization             // operation/resource policy
  VerifiedPrincipalAdapter          // trusted authentication mapping
  ShipmentAccessDeniedTranslator    // sanitized SOAP error mapping

application/
  ShipmentApplicationService        // public secured use-cases
  ReadShipmentCommand
  CancelShipmentCommand

domain/
  ShipmentStateMachine              // business invariants

persistence/
  ShipmentRepository                // tenant-scoped queries
  PartnerAccountGrantRepository     // trusted grants/ownership
```

This is a **suggested layout**, not a mandatory Spring-WS convention. What matters:

- The SOAP endpoint never authorizes using a boolean sent in the request.
- Services guard business actions.
- Authorization policies use verified identities and trusted data.
- Domain transactions preserve invariants even under concurrent data changes.
- Repositories never return another tenant's rows when a query scope applies.

## 21. Integrating Spring Security With WS-Security UsernameToken

A Spring-WS configuration can use `Wss4jSecurityInterceptor`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class ShipmentWsSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor shipmentWss4j(
            javax.security.auth.callback.CallbackHandler handler) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        interceptor.setValidationActions("UsernameToken Timestamp");
        interceptor.setValidationCallbackHandler(handler);
        interceptor.setValidationTimeToLive(300);

        return interceptor;
    }
}
```

`CallbackHandler` comes from JAAS (still `javax.security.auth.callback` in modern Java). It can supply the UsernameToken shared secret to WSS4J or use an appropriate integration handler.

**This snippet only creates the interceptor bean.** On the server, you still must register it on the Spring-WS endpoint interceptor chain via `WsConfigurer.addInterceptors(...)` or equivalent and verify invalid/missing SOAP Header cases.

### 21.1. A Validation Callback Might Not Create Authentication Yet

A custom `WSPasswordCallback` typically only hands a secret to WSS4J to validate UsernameToken. It does not automatically create authorities or a Spring `SecurityContext`.

Choose a tested strategy:

1. Use a Spring-WS/Spring Security callback integration that creates `Authentication` after successful validation, if aligned with your profile and version.
2. Build a **trusted identity bridge** from the verified security result to `Authentication`, wired into the request lifecycle with cleanup.
3. If HTTP/mTLS at a gateway pre-authenticates, receive the principal over a **protected and verified channel**, then map scopes/authorities; never trust raw forwarded headers from the Internet.

Never "fix" this by extracting `wsse:Username` with XPath and calling `SecurityContextHolder.getContext().setAuthentication(...)` prior to WSS4J. That is a severe privilege escalation bug.

### 21.2. When Using XML Signature or X.509

Verifying XML Signature requires:

- Certificate trust and algorithm policies.
- Signatures genuinely covering the required SOAP Body/headers.
- Protection against XML Signature Wrapping and duplicate IDs.
- Binding the signer certificate to a trusted partner identity.
- Mapping that identity to authorities and tenant grants **after verification**.

A certificate subject string declared by the client in the SOAP Body is not a verified signer identity.

## 22. HTTP FilterChain and SOAP Interceptor Are Two Different Protection Points

Spring Security's `SecurityFilterChain` processes HTTP servlet requests before Spring-WS dispatches SOAP. Options depend on your model:

| Authentication Model | HTTP Security Chain | SOAP Layer | Method Security |
| --- | --- | --- | --- |
| HTTP Basic only | `authenticated()`, HTTP Basic provider | XSD/SOAP validation | Mandatory operation/resource checks |
| mTLS at gateway | Trust only verified identity passed by gateway over a protected channel | SOAP validation | Mandatory |
| WS-Security UsernameToken only | SOAP route may need to traverse HTTP filters without requiring an HTTP principal upfront | **WSS4J must enforce** | Mandatory |
| HTTP Basic + WS-Security | Both authentication layers per policy | WSS4J also verifies token/signature | Mandatory |
| Public WSDL fetch | Separate WSDL read access from POST operations | No business side effects | Per use case |

### 22.1. Warning About permitAll on SOAP Routes

In a **WS-Security-only** setup, a filter chain using `permitAll()` on HTTP POST `/ws/**` may be intentional so requests reach `Wss4jSecurityInterceptor`. However:

- `permitAll()` **does not** mean business operations are open.
- WSS4J validation must **actually** be registered and reject missing/invalid SOAP Headers.
- Method security must observe a trusted principal/authorities or fail closed.
- Avoid applying `permitAll()` across the whole application just to let SOAP requests through.
- HTTP routes to WSDL can carry a separate policy from SOAP POST.

If SOAP endpoints use cookie/session authentication, evaluate **CSRF**; never disable CSRF globally because "SOAP isn't a web form." For stateless non-cookie SOAP authentication, CSRF exemptions may be scoped strictly to matching request matchers per threat model.

### 22.2. "HTTP 403" Is Not Always the Only Outcome

Failures at the HTTP filter may return HTTP 401/403. Failures from method security after the SOAP message is parsed may need mapping to a **SOAP Fault** per contract. Do not assume `ExceptionTranslationFilter` turns every `AccessDeniedException` in every Spring-WS invocation into HTTP 403 or a typed SOAP Fault.

## 23. Mapping AccessDeniedException to an Intentional SOAP Fault

At the service layer, Spring Method Security rejects with `org.springframework.security.access.AccessDeniedException`. When rejecting at the SOAP boundary, design responses aligned with SOAP 1.1/1.2 and WSDL:

- **SOAP 1.1:** `Client` fault code group when the caller lacks permissions or violates request-side policies (per contract).
- **SOAP 1.2:** `Sender` fault code group in the corresponding case.
- Public fault detail (if present) should use a code such as `ACCESS_DENIED`, free of keys, SQL, stack traces, or other tenants' data.
- `faultstring`/`Reason` gives enough context for callers to fix permissions without disclosing whether another record exists.
- Authentication rejections at TLS/gateway may produce **no SOAP Fault**.

### 23.1. Illustrative Fault Shape

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:shipment:fault:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Access denied</faultstring>
      <detail>
        <err:SecurityError>
          <err:code>ACCESS_DENIED</err:code>
          <err:correlationId>CORR-1042</err:correlationId>
        </err:SecurityError>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

This XML is illustrative. **For official Fault detail compatibility, declare an XSD/WSDL typed fault or agree explicitly with partners**, rather than returning arbitrary XML and calling it contract-first.

### 23.2. One Service Exception Mapping Does Not Cover Every Failure

You can use Spring-WS `SoapFaultMappingExceptionResolver` or a custom resolver to map `AccessDeniedException` to a safe Fault. However:

- WSS4J validation failures can happen **before the endpoint** and follow a separate handling path.
- Gateway HTTP 401/403 responses may contain no SOAP Envelope.
- TLS handshake failures have no HTTP/SOAP response.
- Domain state conflicts need a different error code than `ACCESS_DENIED`.

Write tests for **every boundary**, not just a single unit test of the exception mapper.

## 24. Do Not Leak Information Through Statuses and Error Messages

Two requests:

```text
GetShipmentStatus("SHP-NOT-EXIST")
GetShipmentStatus("SHP-OTHER-TENANT")
```

Returning one message for "does not exist" and another for "exists but unauthorized" lets callers enumerate IDs. Depending on security requirements, unify the public response as `NOT_FOUND_OR_NOT_PERMITTED` or `ACCESS_DENIED` per policy and contract.

Be careful: do not **collapse every technical error into the same message** if doing so causes bad client retries or destroys diagnostics. Record precise classifications in **internal access-controlled audits** without sensitive data, while keeping the public contract minimal.

## 25. Batch Operations: One Request Containing Multiple Resources

A `CancelShipments` operation may carry multiple shipment IDs. Never authorize by inspecting only the first element:

```xml
<sh:CancelShipmentsRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:accountId>ACCT-A</sh:accountId>
  <sh:shipmentId>SHP-A-1</sh:shipmentId>
  <sh:shipmentId>SHP-B-2</sh:shipmentId>
</sh:CancelShipmentsRequest>
```

Define explicitly:

- Does the caller hold batch cancellation authority?
- Do **all** IDs belong to an authorized account?
- If one ID is forbidden, is behavior all-or-nothing or partial results?
- What are the transaction, idempotency, and rollback semantics?
- Does a batch cap item count and payload bytes?
- Do public results avoid leaking IDs belonging to other tenants?

### 25.1. Batch Authorization Must Prevent Unintended Partial Side Effects

For all-or-nothing, validate and authorize the **entire** input set before committing any change, then execute inside a conditional transaction. If policy allows partial acceptance, model per-item responses/statuses in XSD/WSDL and audit clearly—never promise atomicity you do not enforce.

Never use `@PostFilter` to strip IDs after a batch service already canceled half the items.

## 26. Approvals: Role-Based Authorization and Separation of Duties

An `ApproveShipmentAdjustment` operation may require:

1. Caller holds `SHIPMENT_APPROVE` authority.
2. Caller is authorized to approve for that specific account/partner.
3. The approver **differs** from the initiator who proposed the adjustment (four-eyes principle).
4. The adjustment amount stays within the approval limit.
5. The adjustment is still in `PENDING_APPROVAL` state.
6. Signature/timestamp evidence satisfies policy if mandated.

Guided example:

```java
@PreAuthorize(
    "hasAuthority('SHIPMENT_APPROVE') and " +
    "@shipmentAuthorization.canApprove(authentication, #p0)")
@Transactional
public ApprovalResult approve(
        ApproveShipmentCommand command) {

    // Inside the transaction, recheck initiator, limit,
    // state version, and perform a conditional update.
    return approvalWorkflow.approve(command);
}
```

`ApproveShipmentCommand`, `canApprove`, and `approvalWorkflow` are unimplemented application components here, not built-ins. For critical rules, pair `@PreAuthorize` with database constraints/locking and auditing.

### 26.1. Do Not Trust approverId in the SOAP Body

A client must never pass `approvedBy=manager-a` to spoof the approver. The server must take the actor identity from verified authentication, treating caller-supplied fields solely as request data.

## 27. @Async, Scheduled Jobs, and SecurityContext

Method Security relies on `Authentication` in the current context. When a use case moves to another thread:

```java
@Async
public void reconcileShipment(String shipmentId) {
    // This thread may lack the caller's Authentication.
}
```

By default `SecurityContextHolder` uses a thread-local strategy, so context **does not safely propagate to arbitrary executors**. Options include:

- Using `DelegatingSecurityContextAsyncTaskExecutor`/`DelegatingSecurityContextExecutor` from Spring Security when propagating verified context to short-lived jobs.
- Passing a **policy-governed server-owned actor ID/authorization snapshot** inside messages so consumers re-verify.
- For scheduled system jobs, using a **technical principal** with least privilege and system-purpose auditing.
- Avoiding indiscriminate `MODE_INHERITABLETHREADLOCAL` on pooled threads.
- Never minting an `Authentication` with `ROLE_ADMIN` just "so the job won't fail" when the job does not truly need those privileges.

### 27.1. Re-Authorization During Asynchronous Processing

Between SOAP acceptance and queue consumer execution, grants or accounts may change. Whether to **recheck permissions at execution time** or honor a snapshot requires an explicit policy per operation, TTL, legal audit, and threat model.

For high-risk commands, recheck permissions and state at commit time, not solely at enqueue time.

## 28. Transactions, Outbox, and Authorizing Side Effects

A SOAP command may:

1. Write shipment state.
2. Write an outbox event.
3. Send a notification.
4. Return an acknowledgment.
5. Client drops connection and retries.

If policy only runs `@PreAuthorize` on the initial request and retries issue fresh commands without idempotency, duplicate side effects can occur.

### 28.1. Invariants Belong in the Same Transaction

- Account/resource permissions must still hold.
- State transition must be valid.
- Optimistic version/row locks must match.
- Idempotency key must not be reused with a different payload.
- Database update and outbox insert should be atomic where supported by the architecture.

Never catch `AccessDeniedException` and still commit "partial work" as a success.

### 28.2. Idempotency Does Not Replace Authorization

An **unauthorized** caller must never use someone else's known request ID to query outcomes or force a receipt. Idempotency records must be scoped by trusted principal/partner/account and operation.

## 29. Caching, Permission Revocation, and Stale Data

If `ShipmentAuthorization` reads grants from a cache, address:

- Grant cache TTL.
- Invalidation when role/account access is revoked.
- Keys scoped by trusted principal + account + permission.
- Ensuring tenant A's cache entry can never be served for tenant B.
- Never honoring `allowed=true` from an expired cache or after resolution errors.
- Policy store outages must **fail closed** unless a policy-approved valid snapshot exists.

A revoked grant cached for 30 minutes creates an authorization gap. For sensitive cancellations/approvals, consider rechecking the datastore directly inside the transaction.

### 29.1. Caching Per-Resource Decisions

Caching `canRead(partner, shipmentId)` without account/tenant in the key or without tracking ownership/grant versions risks stale or wrong allows. Prefer caching the **source of truth** with bounded TTL and invalidation rather than caching broad authorization decisions.

## 30. Observability and Auditing Authorization Decisions

Safe event log:

```text
operation=CancelShipment
callerType=PARTNER
principal=partner-a
accountScope=ACCT-A
decision=DENY
reasonCategory=NO_ACCOUNT_GRANT
correlationId=CORR-1042
policyVersion=shipment-authz-v3
```

In production, `accountScope`/`principal` may require pseudonymization or restricted access per data policy. Never log sensitive SOAP Bodies, `Authorization`, UsernameTokens, certificate private material, or full repository rows upon denial.

### 30.1. What to Audit

- Verified principal/actor source (WSS4J/mTLS/HTTP).
- Operation and checked resource scope.
- Determining authority/grant (metadata, never credentials).
- Allow/deny outcome and internal reason category.
- Timestamp, correlation ID, and policy version.
- When side effects occur, transaction/result ID and idempotency key hash/reference where appropriate.
- Deployment ID or rollout version for investigations.

### 30.2. Metrics Must Avoid High Cardinality

Example project-defined metric names:

```text
soap_authorization_decisions_total{operation="CancelShipment",decision="DENY"}
soap_authorization_policy_errors_total{policy="shipment",reason="store_unavailable"}
soap_security_context_missing_total{transport="soap"}
```

Never attach raw shipment IDs, partner secrets, request IDs, or tokens as labels. Metrics do not replace an access-restricted audit trail.

## 31. Unit-Testing the Policy Bean Without Building a SOAP Envelope

JUnit example with fake repositories:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

class ShipmentAuthorizationTest {

    @Test
    void rejectsShipmentBelongingToAnotherAccount() {
        PartnerAccountGrantRepository grants =
            (partner, account, permission) ->
                "partner-a".equals(partner)
                && "ACCT-A".equals(account)
                && "SHIPMENT_READ".equals(permission);

        ShipmentRepository shipments =
            new InMemoryShipmentRepository()
                .withOwner("SHP-B-2", "ACCT-B");

        ShipmentAuthorization policy =
            new ShipmentAuthorization(grants, shipments);

        var auth = new UsernamePasswordAuthenticationToken(
            "partner-a",
            "TEST-ONLY",
            List.of(new SimpleGrantedAuthority("SHIPMENT_READ")));

        assertFalse(policy.canRead(
            auth,
            new ReadShipmentCommand("ACCT-A", "SHP-B-2")));
    }
}
```

This is a **test skeleton**: `PartnerAccountGrantRepository` can be a functional interface matching the lambda, while `InMemoryShipmentRepository` is an application fake to implement. This example tests only the policy, not Spring AOP proxy advice.

**Critical test case:** valid account grant, yet shipment ID belongs to another account → **DENY**. Never test only the missing-role case.

### 31.1. Policy Unit Matrix

| Authentication | Authority | Account Grant | Ownership | Expectation |
| --- | --- | --- | --- | --- |
| Valid partner-a | READ | Yes | Valid | ALLOW |
| Valid partner-a | No READ | Yes | Valid | DENY at annotation |
| Valid partner-a | READ | No | Valid | DENY |
| Valid partner-a | READ | Yes | Different account | DENY |
| Missing | Assumed READ | Yes | Valid | DENY |
| Anonymous | Untrusted READ | Yes | Valid | DENY |
| Valid partner-b | CANCEL | Yes | Valid, yet state DELIVERED | Business state rejection |
| Valid partner-a | READ | Datastore error | Unknown | DENY / fail closed |

## 32. Testing Method Security Through a Real Bean/Proxy

A unit test calling `new ShipmentApplicationService(...)` does not prove `@PreAuthorize` works. Retrieve the Spring-managed bean from the application context:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class ShipmentApplicationMethodSecurityTest {

    @Autowired
    ShipmentApplicationService service;

    @Test
    @WithMockUser(
        username = "partner-no-read",
        authorities = {"SHIPMENT_CREATE"})
    void deniesReadWithoutAuthority() {
        assertThrows(
            AccessDeniedException.class,
            () -> service.getStatus(
                new ReadShipmentCommand("ACCT-A", "SHP-A-1")));
    }
}
```

This test requires Spring Test + Spring Security Test with an active repository/configuration test profile. `@WithMockUser` creates a **mock `SecurityContext` for testing Method Security**; it **does not prove SOAP UsernameToken was verified by WSS4J**.

### 32.1. Verify the Method Is Actually Blocked Before Side Effects

For `cancelShipment`, in addition to `assertThrows(AccessDeniedException.class, ...)`, assert that `cancelIfPendingForAccount(...)` on the repository **was never called** when unauthorized. For valid calls where state disallows cancellation, the expected exception should be `ShipmentStateConflictException` rather than `AccessDeniedException`.

### 32.2. Testing Self-Invocation

Write a test for `WrongShipmentService.cancel(...)` from section 19 to observe how internal method annotations can be bypassed. Then refactor into two beans or change the invocation path and assert denial when the authority is absent.

This is a **security regression test**, not merely a business output check.

## 33. SOAP Integration Tests: Must Traverse WSS4J and Method Security

To prove end-to-end protection, tests must send **real SOAP messages** through the Spring-WS processing path with real authentication rather than only calling Java service methods.

### 33.1. Test Matrix

| SOAP Request | WSS4J / Authentication | Method Security | Result |
| --- | --- | --- | --- |
| Valid UsernameToken partner-a, READ grant, shipment A | PASS | PASS | Returns A's data |
| Valid UsernameToken A, shipment B | PASS | DENY | Safe access-denied Fault/response |
| Valid UsernameToken A, missing READ authority | PASS | DENY | Repository read never called |
| Missing token / wrong secret | FAIL | Does not run | Rejected before endpoint |
| Expired / replayed Timestamp | FAIL | Does not run | Security rejection |
| XML Signature with tampered Body | FAIL when mandated by policy | Does not run | Security rejection |
| HTTP mTLS untrusted caller | TLS FAIL | Does not run | No SOAP Fault if handshake fails |
| Caller has CANCEL, shipment DELIVERED | PASS | Authorization may PASS | Business conflict |
| Cancel shipment in valid tenant/state | PASS | PASS | Conditional update affects one record |
| HTTP 401/403 from gateway | Never reaches SOAP | Does not run | HTTP response, not fake SOAP Fault |
| Tenant grant revoked mid-flight | Initially PASS | Potentially stale | Transaction recheck/constraint denies |
| Spoofed SOAP Header `roles=ADMIN` | Not a trusted authority | DENY | No privilege escalation |

### 33.2. Limitations of MockWebServiceClient

`MockWebServiceClient` is handy for sending SOAP requests inside a Spring-WS test context. Still, tests must include:

- A real WSS4J security interceptor wired into the chain.
- Properly generated UsernameToken/Signature/Timestamp using test credentials.
- An identity bridge mapping the verified result to `Authentication`.
- A proxied service bean enforcing `@PreAuthorize`.
- A SOAP Fault resolver returning contract-compliant errors.
- Assertions that domain side effects do not occur when denied.

For TLS/mTLS, proxies, or HTTP statuses, mocks are insufficient; run integration tests against a controlled network/TLS server.

## 34. Authorization and Data Returned in SOAP Responses

A SOAP service may return sensitive fields such as recipient name, address, phone number, or shipment history.

Checking permission to call `GetShipmentStatus` alone is insufficient if the response exposes fields the caller's role is forbidden to read. You may need **field-level authorization**:

- Status-only role → return status and timestamp, omit address.
- Role authorized for PII → return data per policy.
- Expired-contract account → restrict historical depth.
- Attachment/PDF download rights must be checked separately rather than inferred from status read permission.

### 34.1. Do Not Just "Hide Fields" in the SOAP Mapper and Leave Queries Unprotected

Mappers can omit fields by role, yet services/repositories should still **avoid fetching unnecessary secrets** by selecting role-appropriate projections. That reduces leakage risks via logs, caches, and future serialization bugs.

### 34.2. XSD/WSDL Must Reflect Optional Fields

If SOAP response v1 makes `recipientPhone` mandatory while security policy forbids returning phone numbers to lower roles, you cannot arbitrarily omit the element and stay schema-compliant. Design contracts with optional/nillable fields or **distinct response views/operations** from the start with proper versioning. Never let authorization logic silently emit XSD-invalid XML.

## 35. Common Mistakes

### 35.1. Protecting Only `@Endpoint`, Not the Service

REST/message consumers calling the same service can bypass it. **Fix:** enforce method security at the use-case boundary and transport security at ingress.

### 35.2. `@PreAuthorize` Checking Only `isAuthenticated()`

Valid identity does not grant access to every shipment. **Fix:** operation permission + tenant/resource policy.

### 35.3. Trusting `accountId` in XML as an Authenticated Tenant

Attackers can alter `accountId`. **Fix:** verify principal–account grants and shipment–account ownership.

### 35.4. Extracting `wsse:Username` Before Verification

Populating `Authentication` from unverified XML causes privilege escalation. **Fix:** use WSS4J verification results / trusted integrations.

### 35.5. Using `SOAPAction` as a Permission Name

`SOAPAction` is a sender-controlled header. **Fix:** secure service operations and validate SOAP bindings separately.

### 35.6. Self-Invocation Inside the Same Class

Calls skip the proxy so `@PreAuthorize` may not run. **Fix:** invoke across external Spring bean proxies and write denial integration tests.

### 35.7. Using `@PostAuthorize` on Database-Writing Methods

Side effects may happen before denial. **Fix:** pre-authorization, transactional invariants, and conditional writes.

### 35.8. Using `@PostFilter` Instead of Tenant-Scoped SQL

Other tenants' data is loaded, breaking pagination/GC. **Fix:** scope at the datastore/query level.

### 35.9. Testing Only With `@WithMockUser`

Method-security tests do not prove the SOAP WSS4J/`SecurityContext` bridge. **Fix:** add end-to-end SOAP security tests.

### 35.10. Disabling `@EnableMethodSecurity` on Config Errors

Removing a defense "to pass tests" is a downgrade. **Fix:** repair bean/proxy/principal mapping properly.

### 35.11. Treating Every Security Error as a Business Error

Missing principals/roles are not shipment state conflicts. **Fix:** clear Fault/HTTP/domain taxonomy.

### 35.12. Reusing Request Contexts in `@Async` Without Controls

Pooled threads may lack auth or leak contexts. **Fix:** explicit propagation/cleanup and re-authorization policies.

## 36. Recommended Implementation Workflow

1. **Inspect WSDL/XSD and list operations**: QNames, SOAPActions, requests/responses, typed Faults.
2. **Define the authentication model**: HTTP Basic, mTLS, WS-Security UsernameToken/Signature, or combined.
3. **Design verified principal mapping**: identity source, tenant/partner binding, granted authorities, and request lifecycle.
4. **Enumerate permissions per use case**: READ/CREATE/CANCEL/APPROVE/ADMIN.
5. **Design the policy data model**: account grants, ownership, delegation, revocation, and expiry.
6. **Build application commands**: decoupled from JAXB, free of self-declared roles.
7. **Enable Method Security**: `@EnableMethodSecurity`, ensuring Spring-managed service proxies.
8. **Annotate public service operations with `@PreAuthorize`**: operation authority + resource policy.
9. **Write tenant-scoped repository queries**: never `findById` alone in multi-tenant tables.
10. **Enforce domain/transaction invariants**: state machines, optimistic locking, conditional writes, and idempotency.
11. **Map `AccessDeniedException` to a safe Fault**: matching SOAP version/contract without leaking existence.
12. **Verify SOAP interceptor registration**: confirm WSS4J rejects missing/invalid tokens.
13. **Verify `SecurityContext` lifecycle**: zero principal leaks across requests, async tasks, or reused threads.
14. **Write policy unit tests and service proxy tests**: role/ownership/denial matrix.
15. **Write SOAP integration tests**: WSS4J verified identity → method security → domain.
16. **Test performance/grant caching**: concurrency, revocation delay, and policy DB outages.
17. **Deploy auditing/monitoring**: decisions, operations, policy versions, and missing-principal alerts.
18. **Test interoperability**: Java/.NET/ESB clients sending valid WS-Security and consuming the Fault contract.

## 37. Practice Exercises

### Exercise 1 — Build a Permission Matrix

Design a permission matrix for `GetShipmentStatus`, `CreateShipment`, `CancelShipment`, and `ApproveShipmentAdjustment`. Every operation must require an authority and at least one dedicated resource/state check.

### Exercise 2 — Enable `@EnableMethodSecurity`

Add `@EnableMethodSecurity` to a Spring Boot/Spring-WS test application. Add a service method annotated with `@PreAuthorize("hasAuthority('SHIPMENT_READ')")` and test that a caller lacking the authority receives `AccessDeniedException`.

### Exercise 3 — Prevent IDOR/BOLA

Create partner A, accounts A/B, and shipments A/B. Grant partner A `SHIPMENT_READ` on account A, then submit a request with `accountId=A` and B's `shipmentId`. Policy must deny even though the standalone account grant is valid.

### Exercise 4 — SOAP Verified Principal

Send a valid SOAP UsernameToken and prove the service observes the right `Authentication.getName()` and authorities through the verified bridge/integration. Test an invalid token and a SOAP Header spoofing roles: neither may grant permissions.

### Exercise 5 — Self-Invocation Regression

Write a class calling `this.cancelSecured(...)` to demonstrate proxy bypass risk. Refactor into two Spring beans or alter the call path and assert denial when the authority is missing.

### Exercise 6 — `CancelShipment` and Race Conditions

Use two threads racing to cancel a shipment while one transitions the state to `DELIVERED` prior to the update. Verify conditional updates/optimistic locking prevent invalid transitions, and mid-flight grant revocation follows policy.

### Exercise 7 — Safe SOAP Fault

Configure mapping for `AccessDeniedException` with public code `ACCESS_DENIED`; test SOAP 1.1/1.2 responses per contract. Verify the Fault omits other tenant names, SQL, user secrets, and stack traces.

### Exercise 8 — Async and Scheduled

Have a service process a command via a queue. Decide which permissions must be rechecked at enqueue vs. execution time. Use a bounded technical actor and auditing instead of assigning `ROLE_ADMIN` by default.

### Exercise 9 — Batch Operations

Design `CancelShipments` receiving a shipment from account B inside a batch for account A. Choose all-or-nothing or partial responses, write the response XSD, and write transaction tests preventing unintended partial side effects.

## 38. Pre-Deployment Checklist

- [ ] WSDL/XSD clearly defines operations and SOAP Fault contracts.
- [ ] HTTP/mTLS/WS-Security authentication completes before application use cases.
- [ ] `Wss4jSecurityInterceptor` is registered on the chain and enforces nonce/timestamp/signature per policy.
- [ ] Spring Security `Authentication` is built from **verified identity**, never raw SOAP Headers/Bodies.
- [ ] `GrantedAuthority` values are mapped from a trusted source and scoped by partner/tenant.
- [ ] `SecurityContextHolder` is cleaned up properly per request lifecycle.
- [ ] `@EnableMethodSecurity` is enabled in the context hosting service beans.
- [ ] Public business use-case methods carry operation-specific `@PreAuthorize`.
- [ ] Resource-sensitive methods never rely solely on `isAuthenticated()`.
- [ ] Account grants, shipment ownership, and delegation checks consult trusted datastores/policies.
- [ ] SOAP `accountId` or `tenantCode` never self-grants permissions.
- [ ] Repository queries scope strictly by tenant/resource rather than fetching cross-tenant data before filtering.
- [ ] Batch operations authorize every ID and define clear transaction/partial-success semantics.
- [ ] Business state transitions and authorization are checked inside the proper transaction.
- [ ] Side effects use conditional updates/locking/idempotency per operation.
- [ ] `@PostAuthorize` is never used to decide write eligibility **after** committing.
- [ ] `@PostFilter` is never relied upon instead of database scoping.
- [ ] Service proxy/self-invocation tested and method annotations proven enforced.
- [ ] No private/final/proxying issues bypass method security.
- [ ] HTTP `SecurityFilterChain` matches the WS-Security model without opening `permitAll` app-wide.
- [ ] CSRF policy reflects cookie/session vs. stateless SOAP authentication.
- [ ] `AccessDeniedException`/SOAP Fault mapping never leaks resource existence or secrets.
- [ ] HTTP 401/403, WSS4J failures, method denials, and business conflicts are never conflated.
- [ ] `@Async`/queue/scheduled jobs define explicit actor propagation and authorization policies.
- [ ] Permission revocation/cache TTL meets security SLAs and fails closed on policy store failures.
- [ ] Policy unit tests cover denials with valid authority but wrong ownership.
- [ ] Service proxy tests use `@WithMockUser` and verify zero side effects on denial.
- [ ] SOAP integration tests send real WS-Security and traverse both the identity bridge and method security.
- [ ] TLS/mTLS integration tests and Java/.NET/ESB interoperability match partner policies.
- [ ] Audits/metrics record operation, principal, decision, and correlation without credentials.
- [ ] Runbooks exist for missing `SecurityContext`, permission store outages, and false denials.

## 39. References

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, annotation proxies, expressions, and method authorization.
- [Spring Security — EnableMethodSecurity Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/config/annotation/method/configuration/EnableMethodSecurity.html): `prePostEnabled`, `securedEnabled`, `jsr250Enabled` flags, and proxy modes.
- [Spring Security — Expression-Based Access Control](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): differences between request-level and method-level authorization and authority evaluation.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser` and testing authorization on Spring beans.
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html): context propagation and `DelegatingSecurityContext*`.
- [Spring Web Services — Reference](https://docs.spring.io/spring-ws/reference/): `@Endpoint`, `@PayloadRoot`, `WebServiceTemplate`, and interceptors.
- [Spring Web Services — WS-Security](https://docs.spring.io/spring-ws/docs/current/reference/pdf/index.pdf): WSS4J, UsernameToken callback handlers, and Spring Security integration.
- [Spring Web Services — SoapFaultMappingExceptionResolver](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html): mapping application exceptions to SOAP Faults.
- [OWASP — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA and resource-level checks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default, least privilege, per-resource validation, and testing.
- [OASIS — WS-Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): SOAP message token/signature processing and security requirements.

Examples assume Java 17+, Spring-WS 4.x, Spring Security Method Security 6.x/7.x, and application-designed repository/policy types. **Verify against your actual framework/JDK/security integration versions** and run integration tests before production deployment. Examples illustrate architecture and responsibilities; some helper/repository implementations are shown as contracts for learners to complete.

## 40. Summary

**Securing SOAP with UsernameTokens, XML signatures, or TLS is not enough to protect business logic.** Spring Security Method Security pushes the decision of **who may invoke which operation on which resource** down to the application service layer, enforcing the same policy whether a use case is triggered via SOAP, REST, queues, or schedulers.

Proper implementation requires `@EnableMethodSecurity`, `@PreAuthorize` combining operation authority **and** tenant/ownership policies, `Authentication` sourced strictly from verified identities, scoped repository queries, and transactional invariants. Never treat QName/SOAPAction, XML `accountId`, or `isAuthenticated()` alone as sufficient. Avoid self-invocation/proxy bypasses, `@PostAuthorize` after side effects, stale permission caches, and cross-thread security context leaks.

Finally, a resilient **SPRING_WEB_SERVICES** system returns authorization denials as boundary- and contract-appropriate SOAP Faults/HTTP responses without leaking other tenants' data, executes zero side effects when denied, maintains safe auditing/metrics, and tests end-to-end from **verified WS-Security identity → `SecurityContext` → proxied service → domain transaction**. That is the practical bridge between **SOAP authentication** and **business authorization**.
