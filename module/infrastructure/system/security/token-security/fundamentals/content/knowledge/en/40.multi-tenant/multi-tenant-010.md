# Admin Tokens and Tenant Isolation

## 1. What Is an Admin Token in a Multi-Tenant System?

A **multi-tenant** platform serves multiple organizations or customers on the same system. Each tenant has its own users, data, configurations, and policies. For example, a sales management platform has tenants `acme` and `northwind`; Acme's administrator can manage Acme's users and orders, but must not read Northwind's data.

**Admin token** is an application-level term for an access token carrying administrative privileges. OAuth 2.0 does not define a dedicated grant or token type called an "admin token". Technically, it remains an access token issued by the AS after authenticating the client/subject and applying issuance policies. The token may carry scopes, roles, or custom claims to express administrative privileges.

Critically, administrative privileges must be bound to a **specific tenant scope**. A token holding the `TENANT_ADMIN` role without a tenant binding or without tenant enforcement during request handling can cause *cross-tenant access* vulnerabilities.

Tenant isolation is the set of controls ensuring a tenant can access only the data and resources it is permitted to use. These controls must be enforced end-to-end:

- At the API: validate the token, verify the tenant, and verify the actor's permissions on the target tenant.
- At the business layer: verify the operation is valid for objects belonging to that tenant.
- At the data layer: every query, update, and delete is constrained by tenant.
- In caches, files, search indexes, message queues, and background jobs: data must retain the right tenant context.
- In auditing and operations: record who performed the administrative action, on which tenant, and why.

**A valid token does not automatically grant access to every tenant.** A signature proves the token was issued by an issuer with a trusted key and was not altered; scopes/roles express granted permissions; tenant policy determines where those permissions apply.

## 2. Distinguishing Types of Administrative Identities

Never collapse all administrators into a single global role. A platform typically has multiple actor categories:

| Actor | Scope | Example Permissions |
|---|---|---|
| Tenant administrator | One assigned tenant | Manage users, settings, and resources of that tenant |
| Tenant operator | One tenant, limited privileges | View status, perform permitted operational tasks |
| Platform administrator | Platform or explicitly authorized tenants | Manage platform settings, handle controlled incident response |
| Support operator | Specific tenant granted support access for a bounded time | View metadata or assist with a specific function |
| Service administrator | Workload/service account | Execute authorized automated tasks; does not inherit user rights by default |

A support agent should not use a platform administrator token to handle routine customer requests. Grant support permissions scoped by tenant, purpose, operation type, and duration. For platform administrators, separate platform operational permissions from reading customer data contents.

### Role, Scope, and Tenant Are Three Separate Dimensions

| Component | Question Answered | Example |
|---|---|---|
| Role | Which responsibility group does the actor belong to? | `TENANT_ADMIN` |
| Scope | Which API operations are permitted? | `users.manage`, `settings.update` |
| Tenant context | Which tenant do the permissions apply to? | `tenant_id=acme` |
| Resource/object policy | May the actor operate on the specific object? | Target user belongs to tenant Acme |
| Audience | Which API is the token intended for? | `urn:service:tenant-admin-api` |

The `TENANT_ADMIN` role has no complete meaning without knowing which tenant. Nor does the `users.manage` scope determine whether the target user belongs to the tenant managed by the actor.

## 3. Common Claims in Admin Access Tokens

A JWT access token for a Tenant Admin API might have an illustrative payload:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "admin-user-204",
  "aud": ["urn:service:tenant-admin-api"],
  "client_id": "admin-console",
  "scope": "users.manage settings.update",
  "roles": ["TENANT_ADMIN"],
  "tenant_id": "acme",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "admin-token-91",
  "amr": ["pwd", "mfa"]
}
```

This is an illustrative example. `roles`, `tenant_id`, and `amr` are not always mandatory claims in every OAuth access token; claim names and meanings must be agreed upon between the AS and Resource Server. For JWT access tokens following RFC 9068, adhere to the corresponding profile and validate the token type.

| Claim | Meaning | Where Checked? |
|---|---|---|
| `iss` | Issuer that issued the token | Match against configured trusted issuer |
| `sub` | Subject represented by the token | Map to account/admin identity |
| `aud` | Receiving Resource Server | Must include the current Admin API's audience |
| `client_id` | OAuth client that requested the token | Restrict clients allowed to use the admin API |
| `scope` / `scp` | Granted API permissions | Checked at endpoint/action |
| `roles` | Role set per application contract | Enforce role and scope policies |
| `tenant_id` | Tenant the token is bound to | Match against target tenant |
| `exp`, `nbf` | Time-validity bounds | Checked on every validation |
| `jti` | Token identifier | Supports auditing/denylists if implemented |
| `amr` / `acr` | Authentication method or level info (if provided by profile) | Used for step-up policies when required |

**Never trust claims before validating the token.** For JWTs, verify the signature with trusted keys, issuer, audience, expiration, token type, and profile requirements before using `tenant_id` or `roles`. For opaque tokens, the Resource Server must introspect or use an equivalent verification mechanism.

### Token Tenant Differs from Request Target Tenant

A common confusion is that `tenant_id` in the token and `targetTenantId` in the URL may be two distinct values.

- For a **tenant admin**, the token is usually bound to one tenant. The API must require `targetTenantId` to match the verified tenant in the token.
- For a **platform/support operator**, the token may not carry a single tenant. However, selecting a target tenant must be checked against a server-side grant/assignment specifying allowed actions, reason, duration, and approvals if policy requires them.
- Never treat client-sent `X-Tenant-Id` or `tenantId` in the request body as proof that the actor has permissions on that tenant.

If an actor has permissions across multiple tenants, use server-side assignment lists or token exchange to issue a new token scoped to one tenant and one set of scopes. Avoid cramming lists of thousands of tenants into an access token; tokens grow large, per-tenant revocation becomes hard, and claims quickly drift when memberships change.

## 4. Issuance and Usage Flow for Admin Tokens

A human administrator login flow typically uses OpenID Connect Authorization Code Flow with PKCE. After authenticating and completing MFA/step-up per policy, the AS issues an access token for the Admin API. The ID token informs the client about the login event; **never use an ID token in place of an access token to call an API**.

```mermaid
sequenceDiagram
    actor A as Admin
    participant C as Admin Console
    participant AS as Authorization Server
    participant API as Tenant Admin API
    participant DB as Tenant Data

    A->>C: Login + MFA per policy
    C->>AS: Authorization Code + PKCE
    AS->>AS: Verify admin, tenant assignment, and permissions
    AS-->>C: Access token for Tenant Admin API
    C->>API: PATCH /tenants/acme/settings + Bearer token
    API->>API: Verify issuer, signature, audience, exp
    API->>API: Check scope, role, and tenant=acme
    API->>DB: Update data with tenant predicate
    DB-->>API: Result within tenant acme
    API-->>C: 200 OK or 403 Forbidden
```

For service-to-service administration, workloads can use Client Credentials or an appropriate workload identity. Service tokens hold only granted automated-task permissions; never grant global `TENANT_ADMIN` merely because a workload runs inside an internal network.

### Least-Privilege Token Issuance

- Issue admin tokens only after authenticating the actor and verifying assignments/approvals.
- Restrict the audience strictly to the right Admin API.
- Grant only the scopes needed for the task, e.g., `users.read` instead of `users.manage` for read-only work.
- Bind the tenant in the token or in a server-verified grant.
- Give administrative access tokens short TTLs suited to sensitivity; protect and rotate refresh tokens if used per policy.
- For sensitive actions, require stronger authentication or step-up authentication; never rely solely on the token being unexpired.
- Separate clients for the admin console, automation, and backend services; never share credentials.

## 5. Checking Tenant Isolation in the API

Suppose a user management endpoint is:

```http
PATCH /tenants/acme/users/user-901
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{ "enabled": false }
```

The API must verify sequentially:

1. Authenticate the access token: issuer, signature or introspection, audience, token type, and expiration.
2. Identify the authenticated actor and client.
3. Verify the scope matches the action, e.g., `users.manage`.
4. Verify role/assignment: is the actor authorized to manage tenant `acme`?
5. Load the target object with a tenant condition: user `user-901` must belong to `acme`.
6. Execute the change within the same tenant context and log an audit event.
7. Return an appropriate error if tenant, object, or permissions do not match.

For a tenant admin, the basic condition is typically:

```text
validated_token.tenant_id == requested_tenant_id
AND has_role(validated_token, "TENANT_ADMIN")
AND has_scope(validated_token, "users.manage")
AND user.tenant_id == requested_tenant_id
```

This is an illustrative model. Real permissions may use a policy engine or authorization service; the mandatory rule is that every tenant/resource element is verified from trusted data.

### Never Take the Tenant from an Untrusted Header

Dangerous example:

```java
String tenantId = request.getHeader("X-Tenant-Id");
return userRepository.findById(userId);
```

This lets the client pick a tenant via header and queries the user solely by ID. If IDs are guessable or leaked, the request can read/modify another tenant's data.

A proper design establishes the tenant context after authentication and authorization:

```java
String targetTenant = pathVariableTenantId;
tenantAccessPolicy.requireCanManage(authentication, targetTenant);

User user = userRepository
    .findByIdAndTenantId(userId, targetTenant)
    .orElseThrow(NotFoundException::new);
```

The tenant context must derive from a verified token/grant and server-side authorization decision. Path parameters may designate the target resource, yet they never grant permissions on their own. Avoid storing tenant state in a global variable or a `ThreadLocal` that is not cleared between requests in a thread pool.

## 6. Isolating Tenants at the Data Layer

API checks are necessary but insufficient. An endpoint can validate tokens properly and still query the wrong data if the SQL statement lacks a tenant predicate.

### Always Bind the Tenant in Queries

Safe query example:

```sql
SELECT id, email, status
FROM users
WHERE tenant_id = :authorizedTenantId
  AND id = :userId;
```

The query searches for users strictly within the authorized tenant. Never fetch solely by `id` hoping the controller layer filtered properly.

Updates and deletes also need tenant predicates:

```sql
UPDATE users
SET enabled = FALSE
WHERE tenant_id = :authorizedTenantId
  AND id = :userId;
```

Check the affected row count. If zero, never report false success. Depending on ID-enumeration policy, the API may return 404 to conceal resources belonging to another tenant, or 403 when explicit permission errors are preferred.

### Storage Models

| Model | Isolation Mechanism | Considerations |
|---|---|---|
| Shared database, shared schema | Each row has `tenant_id` | All queries and unique constraints must include tenant where appropriate |
| Schema per tenant | Each tenant has a dedicated schema | Control schema routing, migrations, and connection pools |
| Database per tenant | Each tenant has a dedicated database | More complex connection setup, backups, restores, and operational permissions |
| Hybrid | Combines shared and dedicated storage | Tenant routing policies must stay consistent across services |

With shared schemas, consider database Row-Level Security (RLS) as an extra layer of protection. The application must set the tenant context safely for each transaction and reset context when returning connections to the pool. RLS does not replace token validation; if the app populates the tenant session variable from arbitrary client input, an attacker can still select another tenant.

Other key constraints:

- Unique constraints for emails/slugs may need to be `UNIQUE(tenant_id, value)` rather than globally unique.
- Foreign keys between tenant-scoped tables must guarantee both objects belong to the same tenant.
- Object storage keys and file access permissions must bind the tenant; never rely on client-sent filenames.
- Cache keys must include the tenant, e.g., `tenant:acme:user:user-901`.
- Search indexes/filters, analytics, exports, and reports must maintain tenant filters.
- Background jobs and message events must carry a verified tenant context and re-verify it when consumed.

## 7. Platform Admin, Cross-Tenant Access, and Break-Glass

Platform administrators may need to support multiple tenants, yet should not use a single global-privilege token where any request freely picks a tenant.

A secure support flow should include:

1. The actor logs in with a dedicated admin identity and MFA/step-up commensurate with sensitivity.
2. Selects the target tenant in the UI; the server checks whether the actor has an assignment or approval to support that tenant.
3. Selects the action and purpose; privileges are bounded by scope, resource, tenant, and duration.
4. If needed, the AS issues a new exchanged token with the Admin API audience and minimal permissions for that tenant.
5. Every data-modifying request re-verifies the grant and tenant; audits log actor, tenant, action, reason, ticket, timestamp, and outcome.
6. Upon expiration or end of the support session, the grant is revoked; the token cannot be reused for another tenant.

**Break-glass access** is emergency access used when standard workflows are insufficient to resolve an incident. It requires a mandatory reason, approval or post-incident review, a very short lifetime, alerts, and complete auditing. Never create a shared emergency admin account used by an entire team.

If impersonation (logging in or acting under another user's identity) is supported, clearly distinguish:

- **Acting as / delegation:** the admin remains the actor, while the user is the subject or represented party.
- **Impersonation:** the system emulates the user's identity; the original admin must still be recorded in audits and actions must be restricted.

Never simply replace `sub` with the target user while erasing the original admin. Tokens/assertions should express the actor chain per trust contract, e.g., the `act` claim if supported by the profile and AS. Never allow impersonation to become a way around tenant boundaries.

## 8. Spring Security Example

Spring Security Resource Server can validate JWTs, after which the application enforces tenant-specific policies. The example below omits imports and authority converter configuration; `roles` is a custom claim mapped to authorities by a trusted configuration.

```java
@Component("tenantAccessPolicy")
public class TenantAccessPolicy {

    private final PlatformAdminGrantService platformAdminGrants;

    public TenantAccessPolicy(
            PlatformAdminGrantService platformAdminGrants) {
        this.platformAdminGrants = platformAdminGrants;
    }

    public boolean canManage(
            Authentication authentication,
            String targetTenantId) {

        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)
                || !authentication.isAuthenticated()
                || targetTenantId == null
                || targetTenantId.isBlank()) {
            return false;
        }

        Jwt jwt = jwtAuth.getToken();
        boolean hasManageScope = authentication.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("SCOPE_users.manage"));

        if (!hasManageScope) {
            return false;
        }

        boolean isTenantAdmin = authentication.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ROLE_TENANT_ADMIN"));

        if (isTenantAdmin) {
            String boundTenant = jwt.getClaimAsString("tenant_id");
            return targetTenantId.equals(boundTenant);
        }

        boolean isPlatformAdmin = authentication.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ROLE_PLATFORM_ADMIN"));

        return isPlatformAdmin
            && platformAdminGrants.isAllowed(
                jwt.getSubject(),
                targetTenantId,
                "users.manage"
            );
    }
}
```

The controller applies the policy before performing operations:

```java
@RestController
@RequestMapping("/tenants/{tenantId}/users")
public class TenantUserController {

    private final UserRepository users;

    public TenantUserController(UserRepository users) {
        this.users = users;
    }

    @PreAuthorize("@tenantAccessPolicy.canManage(authentication, #tenantId)")
    @PatchMapping("/{userId}/enabled")
    ResponseEntity<Void> setEnabled(
            @PathVariable String tenantId,
            @PathVariable String userId,
            @RequestBody SetEnabledRequest request) {

        User user = users.findByIdAndTenantId(userId, tenantId)
            .orElseThrow(NotFoundException::new);

        user.setEnabled(request.enabled());
        users.save(user);
        return ResponseEntity.noContent().build();
    }
}
```

This illustrates the architecture. In production, configure issuer/JWKS, audience validators, token type checks, scope/role mapping, platform admin grant controls, transactions, and auditing. Never invoke services directly with `tenantId` before authorization completes. In async or reactive stacks, propagate security/tenant contexts using the framework's context propagation mechanisms to prevent tenant leakage across requests.

## 9. Auditing, Monitoring, and Incident Response

Admin APIs can alter permissions and data, so they require dedicated auditing. A useful administrative audit event typically contains:

| Field | Purpose |
|---|---|
| Actor subject/client | Which person or workload acted |
| Actor type/role | Tenant admin, platform admin, support, or service |
| Target tenant | Affected tenant |
| Target resource | Specific user, setting, invoice, or object |
| Action/scope | Action performed |
| Reason/ticket | Justification or support ticket ID |
| Correlation/request ID | Links logs across services |
| Timestamp/result | When it occurred and outcome |
| Authentication context | Auth method/MFA level if policy permits logging metadata |

Never write raw access tokens, refresh tokens, secrets, or unnecessary personal data into audits. You may log `jti` or a token fingerprint to correlate events, while controlling log access permissions and retention.

When cross-tenant access is detected:

1. Block the access path or revoke the relevant grants/credentials.
2. Identify the actor, token issuer/audience, source tenant, and target tenant via safe metadata.
3. Inspect read/modified/deleted data, caches, files, search indexes, and downstream jobs.
4. Revoke tokens/assignments as possible; remember that rotating a client secret does not automatically invalidate unexpired JWTs if Resource Servers verify offline.
5. Fix gaps at the API and data layers, add regression tests, and resume monitoring.

## 10. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Having an admin role without tenant binding | Tenant A's admin can operate on Tenant B | Bind tenant claims/grants and check on every request |
| Trusting client-sent `X-Tenant-Id` | Client selects another tenant freely | Derive tenant from verified token/grant; path is only the target |
| Querying by object ID without tenant predicate | IDOR/cross-tenant data access | Query by both tenant and object ID |
| Platform admin having global access at all times | Increases blast radius if token leaks | JIT grants, step-up, narrow scopes, short TTLs, and auditing |
| Checking only scope while skipping tenant | Right scope on wrong tenant's data | Check scope + tenant + object policy |
| Cache lacking tenant in key | Returns another tenant's data | Tenant-aware cache keys and invalidation |
| RLS taking tenant session variable from unverified input | Attacker swaps tenant context | Set from verified security context inside transaction |
| Background job missing tenant context | Job processes wrong tenant's data | Attach trusted-origin tenant ID and verify upon consumption |
| Using ID token for Admin API | Wrong token purpose/audience | Accept only access tokens meant for the Admin API |
| Impersonation dropping original actor | Cannot trace the actual human operator | Preserve actor chain and audit both admin and subject |
| Assuming rotating client secret invalidates old tokens | Offline JWTs may remain usable until exp | Revocation/introspection/denylists or short TTLs |

## 11. Tenant Isolation Testing Matrix

Assume `admin-user-204` is Tenant Admin of `acme`, holding `users.manage` and a token for `urn:service:tenant-admin-api`.

| Scenario | Expected Result | Reason |
|---|---|---|
| Valid token, right audience, Acme tenant, scope, and Acme object | Allow if business rules pass | Valid identity, tenant, and permissions |
| Acme token calls `/tenants/northwind/users/...` | 403 | Target tenant differs from bound tenant |
| Token missing `tenant_id` in tenant-admin flow | Deny | Cannot determine permitted tenant |
| Token has another API's audience | 401 | Token not intended for Admin API |
| Expired token or unknown issuer | 401 | Token fails authentication |
| Right scope, object belongs to another tenant | 403/404 per policy | Must isolate objects by tenant |
| Client sends `X-Tenant-Id: northwind` with Acme token | Deny Northwind access | Header has no authority to override tenant binding |
| Platform admin with active Acme support grant | Allow within grant scope | Explicit assignment exists |
| Platform admin without grant for Northwind | 403 | Platform role does not automatically authorize all data operations |
| Expired support grant | 403 | Stale privilege must not remain usable |
| Cache holding Acme data accessed from Northwind | Must not return Acme data | Cache keys must include tenant |
| Background event missing or invalid tenant context | Stop processing/send to dead-letter per policy | Never guess tenant from arbitrary payload |

Test APIs, repositories, caches, exports, file downloads, message consumers, and background jobs. Testing only controllers does not prove the entire system isolates tenants.

## 12. Implementation Checklist

- Define admin tokens as access tokens carrying administrative rights under application policy; never confuse with ID tokens.
- Give tenant admins, platform admins, support operators, and service identities distinct roles/clients.
- Validate issuer, signature/introspection, audience, token type, and expiration on every token.
- Bind tenant admins to specific tenants; require tenant- and purpose-scoped grants for platform/support admins.
- Enforce scope, role, tenant context, and object-level authorization independently.
- Never trust tenant IDs or roles from client-sent headers/bodies.
- Design all data queries, updates/deletes, and unique constraints with a tenant boundary.
- Preserve tenant context across caches, files, search, events, reports, and background jobs.
- Require temporary privileges, step-up, approvals/break-glass, and auditing for platform admins.
- Preserve both the original actor and represented subject during impersonation.
- Test cross-tenant access, IDOR, wrong audience, missing scopes, expired grants, and cache leakage.
- Never write tokens/credentials to logs; maintain revocation and incident response procedures.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes, clients, and authorization servers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and Resource Server validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification and preventing token misuse.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation, subject/actor tokens, and target resource tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security recommendations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, user authentication, and OIDC flows.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): permission-checking and deny-by-default principles.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring JWT validation in Resource Server.

**Takeaway:** An admin token tells you the actor was granted administrative rights; tenant policy determines which tenant those rights apply to. Every operation must check the token, scope/role, tenant, and object permissions, then maintain the tenant boundary across databases, caches, and background flows.
