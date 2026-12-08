# Authorization Must Run Server-Side After Authentication

Authentication verifies who the caller is. Function authorization determines whether the caller is permitted to perform a specific operation—such as viewing reports, creating invoices, issuing refunds, managing users, or changing security configurations.

These two steps must be executed on the server in the proper order: first verify identity and credentials; then use the verified principal together with system policy to decide whether the requested function is allowed. Logging in successfully, holding a valid access token, or seeing a button in the UI does not automatically grant permission to invoke every endpoint.

In API Security, each endpoint represents a business capability provided by the service. If the server checks authentication without checking function permissions, regular users can directly call endpoints meant for administrators or operations staff. This is *Broken Function Level Authorization* (BFLA), which commonly appears in administrative APIs, endpoints rarely used by the UI, sensitive operations, and secondary access paths.

## 1. Authentication and function authorization solve two different questions

| Step | Question | Example |
|---|---|---|
| Authentication | Who is the caller and are the credentials valid? | Access token has a valid signature, matches issuer/audience, and is unexpired; principal is `user-123` |
| Function authorization | May the principal call this function? | Does `user-123` have the `reports:export` permission to export reports? |
| Object authorization | Which objects may the principal operate on? | Can the user export reports belonging to Tenant A or only their own reports? |
| Business rule | Does the current state allow the action? | A locked report or closed accounting period cannot be modified |

A request can pass authentication yet still be denied at subsequent authorization steps. For example:

- Alice holds a valid access token but lacks the `users:delete` permission.
- Bob holds the `invoices:read` permission but may only read invoices within an assigned tenant.
- A support agent has permission to view support tickets but has no permission to issue refunds.
- An admin has permission to manage accounts yet still cannot bypass workflow transaction approval conditions.

Therefore, do not collapse all decisions into a single “logged in” check. Model function permissions, object permissions, and business conditions separately.

## 2. Server-side request processing sequence

A typical API flow consists of these steps:

```mermaid
flowchart TD
    A[Client sends request and access token] --> B[Authentication filter / token decoder]
    B --> C{Valid credentials?}
    C -->|No| D[401 Unauthorized]
    C -->|Yes| E[Build security context / principal]
    E --> F[Function authorization policy]
    F --> G{Allowed to call function?}
    G -->|No| H[403 Forbidden or response per policy]
    G -->|Yes| I[Object authorization and business rules]
    I --> J{Allowed to operate on object?}
    J -->|No| K[Deny before side effects]
    J -->|Yes| L[Execute business logic]
    L --> M[Audit and response]
```

Authentication must complete before policies evaluate the principal. Authorization must be decided before the service reads/returns sensitive data or performs side effects. For write operations, check permissions before updating the database, emitting events, sending emails, creating payments, or calling external services.

Do not let clients supply fields like `isAdmin: true` and use them to make authorization decisions. Principals and authorities must be built from verified credentials or trusted workload identity mechanisms.

## 3. Why are UI checks insufficient?

UIs commonly hide buttons or menus that users are not allowed to use. This improves user experience, not security boundaries. Users can alter JavaScript or call APIs via `curl`, Postman, scripts, or browser developer tools.

For example, the UI displays the delete-account button only for admins:

```javascript
// UI control only, not authorization.
if (currentUser.role === "ADMIN") {
  showDeleteUserButton();
}
```

An attacker can still send the request directly:

```http
DELETE /api/admin/users/user-456
Authorization: Bearer <valid-user-token>
```

If the endpoint requires only a valid token, the server may delete the account even though the UI hid the button. Controls must reside on the server:

```java
@DeleteMapping("/api/admin/users/{userId}")
@PreAuthorize("hasAuthority('SCOPE_users:delete')")
void deleteUser(@PathVariable UUID userId) {
    userService.delete(userId);
}
```

This example checks function permission. The service must still verify whether the caller has permission on the specific user and whether the operation is valid under business workflows.

## 4. Define permissions by function, not by screen name

Permissions should describe specific business actions. Do not base policies on whether a user can visit a page or menu group.

For example, an invoicing system might define:

| Permission | Granted function |
|---|---|
| `invoices:read` | Read invoice information (still requires per-invoice permission checks) |
| `invoices:create` | Create invoices |
| `invoices:update` | Update permitted fields of an invoice |
| `invoices:cancel` | Cancel an invoice when state permits |
| `invoices:export` | Export invoice data within granted scope |
| `payments:refund` | Initiate refunds per policy and approval workflow |
| `users:manage` | Manage user accounts within administrative scope |

A permission should not be broader than the function requires. For instance, `invoices:read` does not automatically include export; `payments:read` does not imply refund rights; `users:manage` should be broken down if locking accounts, resetting authentication factors, or granting admin privileges carry different impact levels.

Inventory endpoints and actual actions. An HTTP method does not always map one-to-one to a single permission: `POST` may create a record, issue a refund, send an invitation, or perform an admin operation. Evaluate the route's business meaning.

## 5. Deny by default and least privilege

A secure policy should start from denial. Grant access only when an explicit rule allows the caller to perform the action.

Core principles:

- **Deny by default:** new endpoints or actions lacking policies must be denied until explicitly permitted.
- **Least privilege:** callers receive only the permissions needed for their work; do not grant `ADMIN` to satisfy a need for `reports:read`.
- **Explicit policy:** each endpoint/action has documented and reviewed permission requirements.
- **Separation of duties:** critical operations may require different creators and approvers.
- **Fail closed:** when policies, principals, or decision inputs cannot be read, do not default to allow.
- **Revalidation:** permissions can change; do not retain stale decisions indefinitely if roles, tenants, or account statuses are revoked.

Do not use logic such as “allow if not guest” for sensitive endpoints. That approach can inadvertently grant permissions to every new role added in the future.

## 6. Roles, permissions, and scopes

These concepts are related but distinct:

- **Role:** a responsibility group or position in the system, such as `SUPPORT`, `FINANCE`, `ADMIN`.
- **Permission:** a specific action a principal is allowed to perform, such as `payments:refund`.
- **OAuth scope:** the privilege range granted by an authorization server to a client/token, such as `invoices:read`.

A role can map to multiple permissions. Example:

```text
Role FINANCE
  -> invoices:read
  -> invoices:export
  -> payments:refund:request

Role SUPPORT
  -> tickets:read
  -> tickets:update
  -> invoices:read:limited
```

Scopes in an access token usually constrain which APIs a client may call. The application must still decide whether the principal holds the corresponding business permissions, especially when access depends on tenant, object, account state, or delegated grants.

Do not treat role or scope strings sent by clients in headers/bodies as trusted permission sources. With JWTs, read claims only after verifying signature, issuer, audience, expiration, and required constraints. If permissions change frequently, consider checking live policy or session status instead of relying on long-lived stale claims.

## 7. Function authorization checks in Spring Security

Spring Security supports request-level and method-level permission checks. Both layers can work together to protect endpoints and services.

### Enabling method security

```java
@Configuration
@EnableMethodSecurity
class SecurityConfiguration {
}
```

### Protecting routes at the request level

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public/**").permitAll()
                    .requestMatchers(HttpMethod.GET, "/api/reports/**")
                        .hasAuthority("SCOPE_reports:read")
                    .requestMatchers(HttpMethod.POST, "/api/reports/export")
                        .hasAuthority("SCOPE_reports:export")
                    .requestMatchers("/api/admin/**")
                        .hasAuthority("SCOPE_admin:access")
                    .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
}
```

This configuration uses Spring Resource Server's default authority convention: scopes map to authorities prefixed with `SCOPE_`. Only explicitly declared public routes use `permitAll`; unmatched routes are denied by `denyAll()`. When adding endpoints, developers must add appropriate matchers and scopes/permissions before release. Ensure matcher ordering does not let a broad rule shadow a specific rule.

### Protecting methods/services

```java
@Service
@RequiredArgsConstructor
class ReportService {
    private final ReportRepository reportRepository;

    @PreAuthorize("hasAuthority('SCOPE_reports:read')")
    ReportResponse getReport(UUID reportId) {
        Report report = reportRepository.findById(reportId)
                .orElseThrow(ReportNotFoundException::new);
        return ReportResponse.from(report);
    }

    @PreAuthorize("hasAuthority('SCOPE_reports:export')")
    byte[] exportReport(ReportFilter filter) {
        return createExport(filter);
    }
}
```

Method security protects services when invoked from multiple controllers or entry points, provided calls pass through the Spring proxy with an appropriate security context. Do not rely on self-invocation within the same bean to trigger `@PreAuthorize`, as internal calls may bypass the proxy. For critical operations, design clear method/service boundaries and test real call patterns.

Not every application needs redundant checks at every layer. Choose enforcement points that cover all call paths; typically route security guards the API boundary and method security guards shared business capabilities.

## 8. Mapping permissions from verified JWTs

Resource servers must verify JWTs before building `Authentication`. Do not merely decode the payload and trust claims. Configure issuer, audience, signature, expiration, and algorithms according to the trust contract.

For example, an access token might contain:

```json
{
  "iss": "https://identity.example.test",
  "aud": ["security-api"],
  "sub": "user-123",
  "scope": "reports:read reports:export",
  "exp": 1900000000
}
```

Once the decoder verifies the token, the application can map scopes to authorities. Standardize naming conventions: Spring Resource Server adds the `SCOPE_` prefix for scopes by default, whereas roles may use `ROLE_` or custom authorities. Annotation expressions must match the mapping convention exactly:

```java
@PreAuthorize("hasAuthority('SCOPE_reports:export')")
byte[] exportReport(ReportFilter filter) {
    // ...
}
```

Or configure a converter to emit `reports:export` authorities and use that exact string. Do not mix conventions in the same system without clear reason and documentation.

If tokens contain role claims issued by an identity provider, trust claims only from verified issuers under an agreed contract. Never accept roles from query parameters, request bodies, or arbitrary headers. When users are downgraded, old tokens may retain permission claims until expiration; evaluate access token TTL, introspection, session versioning, or live status checks for sensitive operations.

## 9. Combining function authorization with object authorization

Function authorization answers whether the caller may invoke the function. Object authorization answers which specific resource the caller may operate on. Allow decisions usually require both.

For example, `invoices:read` does not mean a user can read every invoice:

```java
@PreAuthorize("hasAuthority('SCOPE_invoices:read')")
InvoiceResponse getInvoice(UUID invoiceId, UUID customerId) {
    Invoice invoice = repository
            .findByIdAndCustomerId(invoiceId, customerId)
            .orElseThrow(InvoiceNotFoundException::new);
    return mapper.toResponse(invoice);
}
```

`customerId` must come from the principal or a trusted identity mapping, never from client-supplied data. If shared access or delegated access exists, the service must verify the grant and corresponding action.

A policy can be expressed as:

```text
ALLOW when:
  authentication is valid
  AND principal has permission invoices:read
  AND invoice belongs to permitted tenant
  AND principal is owner or holds valid READ grant
  AND invoice is in a readable state
```

Separating these conditions avoids two opposite flaws: checking only a broad role and exposing all objects, or checking ownership while forgetting function permissions. For write operations, add checks for modifiable fields and business state before execution.

## 10. Protecting sensitive and high-privilege functions

Functions such as user management, role assignment, configuration changes, data export, refunds, MFA resets, and audit log viewing need distinct permissions. Do not bundle them all into a single `admin` permission if each action carries different risks.

Example permission matrix:

| Function | Suggested permission | Additional controls possibly needed |
|---|---|---|
| List users | `users:read` | Tenant and response field limits |
| Disable account | `users:disable` | Audit reason, state check, and authority over target user |
| Grant role | `users:grant-role` | Cannot grant higher privilege than grantor; may require approval |
| Reset MFA | `users:reset-mfa` | Re-authentication or verified support workflow |
| Export data | `reports:export` | Quota, audit, scope limits, and sensitive data limits |
| Refund payment | `payments:refund` | Object, limit, state checks, and dual approval where needed |
| Change security configuration | `security-config:update` | Re-authentication, audit, and change control workflow |

For high-impact actions, consider *step-up authentication* (requiring re-authentication or a stronger factor), intent confirmation, limits, two-person approval, and audit trails. These controls supplement permissions; they do not replace server-side permission checks.

## 11. Do not trust self-declared client headers and data

Some applications pass headers like `X-User-Role`, `X-Tenant-Id`, or `X-Internal-Request` to propagate context. If external clients can set those headers themselves and the server trusts them directly, attackers can forge permissions.

Principles:

- Never use `X-User-Role`, `isAdmin`, `ownerId`, or `tenantId` from the request as proof of permission.
- If a gateway injects identity headers, strip any client-supplied headers of the same name before adding verified values; backends must accept traffic only from trusted gateways under network/authentication policy.
- Service-to-service calls should authenticate workload identity or dedicated credentials; never trust `X-Internal-Request: true` alone.
- Do not let clients pick an actor by sending `userId` in the body for “on behalf of” operations unless a clear, verified delegation mechanism exists.
- Never treat requests arriving from internal IPs as automatically authorized to invoke privileged functions.

The security context must be created from verified sources and propagated across application layers via framework-controlled mechanisms.

## 12. Protecting secondary endpoints, HTTP methods, and other APIs

A function can be exposed across multiple routes. For instance, user management may have REST endpoints, GraphQL mutations, batch endpoints, legacy version routes, or internal tasks. Protecting only one route is insufficient if the same action has another path.

When reviewing function authorization, inspect:

- All HTTP methods on the same path (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`).
- Route aliases, legacy versions, admin endpoints, and debug/maintenance endpoints.
- GraphQL resolvers/mutations and fields capable of accessing sensitive data.
- Batch/import/export and multi-action endpoints in a single request.
- Webhooks/callbacks; verify sender origin and restrict allowed event types.
- Message consumers, scheduled jobs, and background workers; they require service identities and dedicated permissions.
- API gateways and downstream services; gateway policies do not replace service checks when services can be called directly or via other entry points.

Do not conclude a legacy route is unused merely because the frontend no longer calls it. Unused endpoints should be formally deprecated and removed, or maintain accurate policies until retired.

## 13. Check ordering and side effects

Function authorization must run before actions with side effects. For instance, a refund endpoint should execute in this sequence:

1. Authenticate caller and client.
2. Check the `payments:refund` permission.
3. Check permissions on the specific payment/order and tenant.
4. Check state, amount, limits, and approval rules.
5. Record appropriate decision/audit details.
6. Execute the refund or issue a controlled command.

Do not call the payment provider first and check caller permissions afterward. Do not create jobs or emit events before authorization finishes. For asynchronous flows, record the verified actor, scope, object, and decision in the command; workers must still authenticate service identity and execute only granted action types.

If an authorization decision depends on concurrently mutable data, consider performing checks and updates inside a transaction or appropriate concurrency control. For example, refund permission may depend on payment state and remaining refundable amount.

## 14. Handling 401, 403, and policy errors

Typically:

- `401 Unauthorized`: request lacks credentials or credentials are invalid; response may include `WWW-Authenticate` per the authentication scheme.
- `403 Forbidden`: caller is authenticated but lacks permission to invoke the function.

If returning `403` leaks sensitive information, some endpoints may return `404` per resource-hiding policies. However, distinguish function authorization decisions from object existence policies; do not arbitrarily turn every error into `404`.

Client responses should be consistent and avoid disclosing internal policies, privileged role lists, configurations, or service names. Internal logs may record the missing permission, policy ID, principal, endpoint, decision, and correlation ID, without logging access tokens or secrets.

When the policy engine or permission store fails, the system must fail closed for protected functions. Never switch to allow-all mode to preserve availability.

## 15. Testing function authorization

For each endpoint, test both authorized callers and rejected callers. A baseline test suite:

| Scenario | Outcome to verify |
|---|---|
| Missing token | Request rejected at authentication (`401` per contract) |
| Invalid signature, issuer, audience, or expired token | No valid principal built and business logic does not run |
| Valid token lacking function permission | Denied (`403` or defined policy response) |
| Caller holds matching permission | Function runs if object and business rules also permit |
| Caller with read-only permission calls delete endpoint | Denied with no side effects |
| Caller spoofs `role` or `X-User-Role` | Does not alter authorization decision |
| Alias endpoint or different HTTP method | Same appropriate policy enforced |
| Admin endpoint via GraphQL/bulk/legacy route | No bypass path skipping permissions |
| Revoked permission | Subsequent requests denied per policy/token validity window |
| Policy service unavailable | Sensitive functions fail closed |
| Denied request | No database updates, emitted events, created jobs, or downstream calls |

Example with MockMvc and Spring Security Test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportFunctionAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    ReportExportService exportService;

    @Test
    void userWithoutExportPermissionIsForbidden() throws Exception {
        mockMvc.perform(post("/api/reports/export")
                        .with(jwt().jwt(token -> token.subject("user-123"))
                                .authorities(new SimpleGrantedAuthority(
                                        "SCOPE_reports:read"))))
                .andExpect(status().isForbidden());

        verifyNoInteractions(exportService);
    }

    @Test
    void userWithExportPermissionCanCallExportFunction()
            throws Exception {
        mockMvc.perform(post("/api/reports/export")
                        .with(jwt().jwt(token -> token.subject("user-123"))
                                .authorities(new SimpleGrantedAuthority(
                                        "SCOPE_reports:export"))))
                .andExpect(status().isOk());

        verify(exportService).export(any());
    }
}
```

This is a structural example; adapt status codes, routes, services, and request types to your application. `jwt()` creates a simulated principal in MVC tests and does not verify real token signatures. Separate tests are therefore needed for decoder/issuer/audience/expiry validation and end-to-end tests against real authentication configuration in a test environment.

For method security, test service calls through the Spring proxy and verify direct calls from different entry points are also protected. Do not test only a standalone policy helper and assume every endpoint calls it.

## 16. Monitoring and auditing authorization decisions

For sensitive functions, record authorization decisions to support investigations and abuse detection. Audit events should contain:

- Verified principal or service identity.
- Requested action/permission.
- Endpoint, service, and API version.
- Object reference or tenant reference in appropriate form.
- `ALLOW`/`DENY` decision, policy ID, or internal reason.
- Timestamp, correlation ID, and side effect outcome.
- Approver or step-up context if required by the flow.

Do not log access tokens, refresh tokens, secrets, or full sensitive payloads. Protect logs from modification, restrict viewer access, and set retention per policy.

Watch for indicators:

- Repeated denied calls to admin or export functions.
- A principal probing multiple privileged permissions or endpoints in a short span.
- Unusual role/permission changes or out-of-process privilege grants.
- Spikes in `401`/`403` rates following a release.
- Service accounts calling functions outside their granted scope.
- A newly deployed endpoint being called without corresponding policies or tests.

Pair alerts with permission review and revocation workflows. Logs aid detection and investigation; they do not replace checking authorization before executing requests.

## 17. Function authorization design checklist

- [ ] Authentication verifies credentials before building the principal.
- [ ] Every endpoint/action has a specific permission and accountable owner.
- [ ] The server checks permissions; the UI controls user experience only.
- [ ] Deny-by-default and fail-closed policies apply to undeclared endpoints or policy failures.
- [ ] Roles map clearly to permissions; scopes/claims are trusted only after token verification.
- [ ] Client-supplied roles, tenants, or admin flags are never trusted.
- [ ] Function authorization is paired with object authorization and business rules.
- [ ] Permissions are checked before reading sensitive data or producing side effects.
- [ ] Route aliases, HTTP methods, GraphQL, bulk, legacy endpoints, and background workers all have policies.
- [ ] Privileged functions enforce additional controls such as re-authentication, approval, or audit where needed.
- [ ] Tests cover missing/invalid tokens, missing permissions, valid permissions, header spoofing, and zero side effects.
- [ ] Audit logs and alerts cover sensitive access decisions.
- [ ] When permissions change, token/cache/policy validity lifetimes are handled explicitly.

## Conclusion

Function authorization must run on the server after authentication has verified the caller. The server uses a trusted principal to check function permissions, then checks object and business conditions before executing actions. Deny-by-default, least privilege, pre-side-effect checks, and testing against real endpoints prevent logged-in users from calling functions outside their authority. UIs, hard-to-guess IDs, or client-sent headers can never replace server-side authorization decisions.
