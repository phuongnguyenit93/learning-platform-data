# Function-level access — Controlling permission to invoke functions

## 1. Which functions is an identity allowed to execute?

In IAM, authentication identifies the user or workload sending a request. Function-level access controls the next step: whether that identity is permitted to execute the requested business function.

A user may log in successfully and list members, yet not be allowed to disable someone else’s account. A workload may sync employee profiles, yet not grant administrative privileges. Both hold valid identities; their allowed function sets differ.

“Function” here refers to a business capability, such as:

- `member.list`: list members within granted scope.
- `member.disable`: disable a member.
- `access.grant`: grant access permissions.
- `audit.export`: export audit data.
- `session.revoke`: revoke a session.
- `federation.configure`: modify identity federation settings.

A function can be invoked via REST, GraphQL, an admin console, CLI, or background jobs. A Java method name or a specific URL is merely an implementation vehicle for that function.

After this lesson, learners should be able to identify functional permission units, place checks server-side, combine functional rights with data scopes, and spot call paths that could bypass checks.

## 2. Where does function-level access sit in access control models?

Function-level access is a control level, not a model replacing RBAC, ABAC, or ReBAC. Those models can work together to decide permission to invoke a function:

| Policy representation | Example applied to a function |
|---|---|
| RBAC | The member-admin role includes `member.disable` |
| ABAC | Allow disabling accounts only when the actor holds an active support assignment in the matching tenant |
| ReBAC | Organization administrators manage members belonging to that organization |
| Combined policy | Holds functional permission, matching tenant, sufficient auth level, and valid management relation |

For example, RBAC may supply the functional permission, while tenant checks use attributes and management checks use relational data. Real systems commonly combine several representations.

To analyze a decision, use the conceptual expression:

```text
ALLOW =
    valid_identity
    AND permitted_to_execute_function
    AND valid_resource_scope
    AND context_conditions_satisfied
```

Specific conditions depend on the business domain. Public functions may allow unauthenticated users under explicit policy. Administrative functions require tighter identity, permission, and scope checks.

For instance, “allowed to grant access to members” does not mean the actor can grant every permission:

```text
access.grant
    + matching tenant
    + within administrative scope
    + target permissions lie within delegable set
    + satisfies approval or step-up authentication requirements
```

The permissions an actor may grant to others can differ from the permissions the actor uses directly. Never assume users may grant only what they hold, or that they may grant everything they hold; that must be an explicit delegation rule.

## 3. Distinguishing function, object, and property access

An API may need checks at several levels simultaneously:

| Control level | Question | Violation example |
|---|---|---|
| Authentication | Is the requesting identity valid? | Accepting a forged token or disabled session |
| Function | May the actor invoke this operation? | Ordinary member calls the account-disable function |
| Object | May the actor operate on this record? | Tenant A admin disables a user in tenant B |
| Property | Which fields may the actor read or modify? | Profile-edit API accepts `privileged=true` |
| Business flow | Is the operation valid at the current step and conditions? | One person both requests and self-approves a privilege grant |

An actor holding `member.disable` solely in tenant A must still be blocked when the target belongs to tenant B. Conversely, a profile belonging to the same tenant does not grant permission to disable it.

Not every function targets a single object ID. Exporting audit logs, creating members, or changing SSO settings all require functional permissions even without a `memberId` parameter.

OWASP defines Broken Function Level Authorization (BFLA) as an API permitting access to functions outside the caller’s authority. Changing HTTP methods or calling admin endpoints with regular accounts are classic test vectors; URL paths alone do not reveal an API’s privilege level. See [OWASP API5:2023](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/).

## 4. Designing a function catalog and permission matrix

### 4.1. Start from business actions

Consider a multi-organization member management system with these operations:

| Illustrative entry point | Business function | Required permission | Additional scope |
|---|---|---|---|
| `GET /api/members` | List members | `member.list` | Permitted tenant |
| `POST /api/members` | Create member | `member.create` | Tenant and account type |
| `POST /api/members/{id}/disable` | Disable member | `member.disable` | Tenant and managed target |
| `POST /api/members/{id}/access-grants` | Grant access | `access.grant` | Delegation scope and target permissions |
| `POST /api/audit-exports` | Request audit export | `audit.export` | Tenant, time window, viewable data |
| `POST /api/federation-configurations` | Change federation settings | `federation.configure` | Tenant and step-up auth conditions |

These URLs belong to a hypothetical application. Changing URLs should never implicitly alter permission semantics.

A function with multiple entry points still needs one consistent business policy. If `POST /api/admin/disable-member` and a GraphQL mutation both disable members, both must pass through `member.disable` enforcement.

The reverse is equally critical: one endpoint can dispatch multiple functions. On `POST /api/member-actions`, `action=read`, `action=disable`, and `action=grantAccess` must never share a single “logged-in” check.

### 4.2. Bind roles to permissions instead of scattering role names

An illustrative matrix:

| Functional permission | Member | Account support | Member admin | Auditor |
|---|---|---|---|---|
| `member.list` | No | Yes | Yes | No |
| `member.create` | No | No | Yes | No |
| `member.disable` | No | Yes | Yes | No |
| `access.grant` | No | No | Per delegation policy | No |
| `audit.export` | No | No | No | Yes |

Every “Yes” cell remains bounded by tenant, object, and context. This table defines no omnipotent role.

Keeping permission names stable lets business code check “what may be done”. When the organization renames roles or adds staff groups, changes concentrate primarily in role-to-permission mappings.

There is no single optimal permission granularity for every system. Having only `admin` is overly broad and hinders separation of duties. Turning every internal helper into a permission makes catalogs unmanageable. Split permissions when actions differ in risk, authorized actors, delegation scope, or audit needs.

For instance, `member.read` and `member.disable` clearly warrant splitting. Two internal helper methods executing steps of one calculation do not automatically need two separate permissions.

## 5. Building trustworthy context for decisions

A permission means something only when tied to a trustworthy subject and scope.

```text
subjectId       = verified identity
tenantId        = active tenant with verified membership
permissions     = effective permissions within this tenant
principalType   = user or workload
authentication  = authentication status and assurance level when required
policyVersion   = policy version for tracing or caching
```

Clients may specify a desired tenant, yet the server must verify the actor may operate in that tenant. An `X-Tenant-Id` header never authenticates tenant membership on its own.

Likewise, `isAdmin`, `roles`, `permissions`, or `actorId` fields sent by the caller in JSON must never serve as evidence of the caller’s own authority. When the function modifies a target member’s rights, target permissions in the request are the payload of the operation and must be governed separately.

For access tokens, the backend must verify the token per system configuration and map claims to permissions per defined contract. A validly signed token may still target a different audience, carry too narrow a scope, or contain stale permission claims.

OAuth scopes and business permissions are not always identical sets. For example, `directory.write` may be required to invoke the directory API, while `member.disable` and tenant scope are evaluated in the business layer.

SSO signs users in across federated identities; it does not grant every application function automatically. Workload identities likewise need specific functional grants rather than inheriting all rights of the hosting service.

## 6. Placing checks at enforcement boundaries

An execution flow can be organized as:

```mermaid
flowchart TD
    A["REST, GraphQL, CLI, or background task"] --> B["Verify identity and call context"]
    B --> C["Map request to business function"]
    C --> D{"Holds function permission?"}
    D -- No --> E["Deny, produce no side effects"]
    D -- Yes --> F{"Valid scope and conditions?"}
    F -- No --> E
    F -- Yes --> G["Execute business logic"]
    G --> H["Record outcome and audit event"]
```

Three responsibilities can be distinguished:

- Policy Enforcement Point (PEP) allows or blocks the call.
- Policy Decision Point (PDP) evaluates permissions and conditions.
- Attribute source supplies memberships, account status, management relations, or resource metadata.

All three can reside in the same process. You do not need a standalone policy microservice just to apply these concepts.

The HTTP layer can reject unauthorized requests early. The application or service layer must guard business operations so alternate call paths cannot bypass checks. When multiple layers perform checks, they should share permission definitions and policies rather than maintaining diverging copies.

Foundational principles are least privilege, default deny, and consistent per-request checks. New functions require explicit authorization decisions; one unguarded path can undermine remaining checks. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Checks must occur before protected side effects. Sending a disable email, mutating state, or emitting events before returning an authorization error is still a failure, even if the HTTP response shows an error.

When an operation must read data to evaluate a decision, scope that read appropriately. Never load full sensitive tables into an untrusted layer before filtering or deciding eligibility.

## 7. Java example: separating functional permission from tenant scope

The example below focuses on two functions: listing and disabling members. Code uses Java 17+ with no framework dependencies. Data lives in memory to highlight check ordering.

`Actor` is a context snapshot created by a trusted auth/authz layer. In real applications, never deserialize `Actor` or permission sets directly from user requests.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class FunctionLevelAccessDemo {

    enum Permission {
        MEMBER_LIST,
        MEMBER_DISABLE
    }

    record Actor(
            String subjectId,
            String tenantId,
            boolean active,
            Set<Permission> permissions) {

        Actor {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
            permissions = Set.copyOf(permissions);
        }
    }

    record Member(String id, String tenantId, boolean enabled) {
    }

    record MemberKey(String tenantId, String memberId) {
    }

    static final class Forbidden extends RuntimeException {
        Forbidden(String reason) {
            super(reason);
        }
    }

    static final class NotFound extends RuntimeException {
    }

    static final class FunctionPolicy {
        void require(Actor actor, Permission permission) {
            Objects.requireNonNull(permission);

            if (actor == null || !actor.active()
                    || !actor.permissions().contains(permission)) {
                throw new Forbidden("FUNCTION_DENIED");
            }
        }
    }

    static final class MemberRepository {
        private final Map<MemberKey, Member> members = new HashMap<>();

        void seed(Member member) {
            members.put(
                    new MemberKey(member.tenantId(), member.id()),
                    member);
        }

        List<Member> listInTenant(String tenantId) {
            return members.values().stream()
                    .filter(member -> tenantId.equals(member.tenantId()))
                    .toList();
        }

        Member requireInTenant(String tenantId, String memberId) {
            Member member = members.get(new MemberKey(tenantId, memberId));
            if (member == null) {
                throw new NotFound();
            }
            return member;
        }

        void disableInTenant(String tenantId, String memberId) {
            Member current = requireInTenant(tenantId, memberId);
            members.put(
                    new MemberKey(tenantId, memberId),
                    new Member(current.id(), current.tenantId(), false));
        }
    }

    static final class MemberService {
        private final FunctionPolicy policy;
        private final MemberRepository repository;

        MemberService(
                FunctionPolicy policy,
                MemberRepository repository) {
            this.policy = policy;
            this.repository = repository;
        }

        List<Member> list(Actor actor) {
            policy.require(actor, Permission.MEMBER_LIST);
            return repository.listInTenant(actor.tenantId());
        }

        void disable(Actor actor, String memberId) {
            policy.require(actor, Permission.MEMBER_DISABLE);
            repository.disableInTenant(actor.tenantId(), memberId);
        }
    }

    public static void main(String[] args) {
        var repository = new MemberRepository();
        repository.seed(new Member("member-a", "tenant-a", true));
        repository.seed(new Member("member-b", "tenant-b", true));

        var service = new MemberService(
                new FunctionPolicy(), repository);

        var reader = new Actor(
                "reader-1", "tenant-a", true,
                Set.of(Permission.MEMBER_LIST));

        System.out.println(service.list(reader).size());

        try {
            service.disable(reader, "member-a");
        } catch (Forbidden denied) {
            System.out.println(denied.getMessage());
        }

        var operator = new Actor(
                "operator-1", "tenant-a", true,
                Set.of(Permission.MEMBER_DISABLE));

        service.disable(operator, "member-a");
        System.out.println(
                repository.requireInTenant("tenant-a", "member-a")
                        .enabled());

        try {
            service.disable(operator, "member-b");
        } catch (NotFound outsideScope) {
            System.out.println("NOT_FOUND_IN_SCOPE");
        }

        System.out.println(
                repository.requireInTenant("tenant-b", "member-b")
                        .enabled());
    }
}
```

Expected output:

```text
1
FUNCTION_DENIED
false
NOT_FOUND_IN_SCOPE
true
```

Four observations stand out:

1. Reader holds list permission yet lacks disable permission, even within the right tenant.
2. Operator holds disable permission in tenant A; that grants no authority over members in tenant B.
3. The repository keys lookups by both tenant and ID rather than querying globally and assuming an ID proves scope.
4. Denied calls do not mutate out-of-scope member state.

The code omits authentication, session revocation, auditing, approvals, and administrative hierarchies. `active` is illustrative input only, not a mechanism detecting recently locked accounts.

In real databases, updates must keep scope constraints inside the update condition itself. If policy relies on concurrently mutable state, design transactions, version checks, or conditional updates appropriately. Checking once and then updating a different record is a bug independent of functional permissions.

The example also treats anyone holding `MEMBER_DISABLE` as able to manage any member in that tenant. Where hierarchies or protected accounts exist, add object-level conditions prior to mutation.

## 8. Applying with Spring Security

In Spring applications, function-level checks can be expressed on service methods:

```java
@PreAuthorize("hasAuthority('member.disable')")
public void disableMember(String memberId) {
    memberApplicationService.disableInCurrentTenant(memberId);
}
```

This is an illustrative snippet; it assumes the method resides on a Spring-managed bean and `memberApplicationService` enforces tenant scope.

Method security must be enabled, for example via `@EnableMethodSecurity`. `hasAuthority` compares against mapped authority strings. A method without protection annotations is not protected merely because another method carries an annotation. See [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

Pay attention to proxy invocation paths. In proxy-based AOP, self-invocation from one method to another on the same bean can bypass the interceptor. Move protected operations to dedicated beans or invoke explicit checks at business boundaries.

Functional annotations do not replace tenant, object, or delegable-permission logic. When layering request security and method security, test real invocation paths to prove both layers behave as intended.

## 9. Common implementation pitfalls

### 9.1. Only hiding UI buttons

The frontend hides “Disable account” for regular members. If the backend checks only login state, users can invoke the endpoint directly.

UIs should reflect rights to avoid presenting unavailable actions; the backend must re-decide authorization on every request. Permission flags cached by the frontend can be stale or altered client-side.

### 9.2. Guarding one URL prefix as “all admin functions”

Blocking `/admin/**` does not protect `/api/members/{id}/disable`. Another team may mount an admin route under a normal prefix.

Your catalog should map from business functions to every entry point, including legacy APIs, compatibility endpoints, GraphQL mutations, and bulk actions.

### 9.3. Ignoring HTTP methods or action dispatchers

Same path with `GET` vs. `DELETE` means different actions. If the app supports method-override headers or parameters, authorization and routing must agree on the final executed operation.

If request bodies carry an `action` field, map it strictly onto an allowlist of functions and verify each corresponding permission. Unknown values must fail closed rather than falling into a privileged default branch.

### 9.4. Treating “write” as blanket authority

Permission to edit contact details should not imply permission to disable accounts, grant permissions, or alter federation settings. These actions differ sharply in impact and authorization requirements.

Splitting permissions enables proper responsibility boundaries and selective revocation of high-risk functions when duties change.

### 9.5. Trusting client-supplied privilege flags

The following conceptual code is wrong:

```text
if request.isAdmin == true:
    execute_admin_operation()
```

`isAdmin` is caller-declared input. The backend must resolve the actor from verified authentication context and evaluate server-side policies.

The same applies to forged headers, group names in request bodies, or unprotected cookies carrying permissions.

### 9.6. Enforcing at controllers while leaving shared services unguarded

A REST endpoint checks properly, yet an import job invokes the underlying service directly without checks and runs under a privileged account.

If the job is allowed to invoke that function, grant and scope that permission explicitly to the workload. If the job acts for a user, preserve initiator identity and check corresponding delegation rules.

### 9.7. Acting before checking

A handler disables the account, commits to the database, and only then checks whether the actor was authorized. Returning `403` does not undo committed side effects.

Checks must precede execution. For privileged changes needing approval, split request creation and approval into separate functions with distinct permissions and conditions.

## 10. Functions spanning services or background tasks

### 10.1. Gateways and business services

Gateways can verify tokens and API-level rights. Business services usually hold additional context to evaluate tenant, target object, delegation scope, and current state.

If a service trusts identity headers from a gateway, ensure transport and header provenance stay inside the trust boundary while stripping external client attempts to spoof internal values.

An internal service unreachable from the public Internet can still receive requests from over-privileged workloads or flawed internal flows. Internal IP addresses never establish business function authority.

### 10.2. Direct caller vs. represented user

Suppose an admin-assistant service calls the IAM service to revoke a session:

```text
User: support-42
Workload: support-console
Function: session.revoke
Target: member-7 in tenant-a
```

The IAM service needs to know both the authorized actor and, when delegated, on whose behalf the workload acts. Never collapse both identities into one shared system account that gives every support agent universal authority.

Systems can use downstream-scoped tokens, delegation exchanges, or server-side policy lookups. Implementations must preserve audience, function, and scope boundaries.

### 10.3. Asynchronous jobs

For audit exports, the initial request enqueues a job; the file is generated minutes later. At least three points require decisions:

| Moment | What to determine |
|---|---|
| Job creation | Which scopes the caller is allowed to request for export |
| Job execution | Which functions the workload may run and under what policy the requester’s authority remains valid |
| Result download | Whether the current identity may retrieve this specific artifact |

You can re-check rights at execution time or issue a scoped, time-limited job delegation. That is an explicit business choice, not an automatic side effect of queues.

Queue messages need trustworthy provenance and protected authorization metadata. Consumers must never treat `approved=true` in a raw message payload as sufficient proof.

For batches, permission to invoke a batch function does not automatically permit every item. Specify all-or-nothing vs. partial outcomes, verify each object’s scope, and test that denied items create no side effects.

## 11. Permission lifecycle, caching, and step-up authentication

### 11.1. Permissions change after login

An employee moving from support to audit may lose `member.disable` and gain `audit.export`. An active login session does not mean legacy rights persist indefinitely.

When permissions sit inside self-contained tokens, updating roles in a database does not alter already-issued tokens. Choose suitable controls: short token lifetimes, live state checks, permission versions, or revocation mechanisms.

Never say “JWT is signed so permissions are always fresh”. Signatures prove integrity and issuer per verification rules; permission freshness is a distinct operational property.

### 11.2. Decision caching

Caching solely by `subjectId` risks reusing outcomes across different functions or tenants. Cache keys must capture every input affecting decisions:

```text
subjectId
+ tenantId
+ function
+ resource_scope_if_applicable
+ policyVersion
+ relevant_context_attributes
```

No single cache formula fits all policies. If decisions depend on ownership or object state, caches must track those changes or avoid caching at that level.

Cache lifetimes must match permission revocation SLAs. When policies cannot be evaluated or required context is missing, sensitive functions must halt before side effects. Infrastructure outages can return service errors; not every indeterminate failure needs to collapse into `403`.

### 11.3. MFA and privileged actions

MFA raises assurance regarding authentication. An actor who completed MFA still needs permission for the invoked function.

For `access.grant`, applications may additionally require recent MFA, time-boxed privilege activation, and independent approval. These supplement functional permissions.

Temporarily activated privileges must expire on time. Never copy temporary permissions into a long-lived session and lose track of the original elevation window.

## 12. Denial responses and auditing

At the HTTP layer, distinguish:

| Situation | Typical response |
|---|---|
| No valid identity for protected resource | `401 Unauthorized` per authentication scheme |
| Valid identity lacking functional permission | `403 Forbidden` |
| No matching object within permitted scope | May return `404 Not Found` under existence-hiding policy |
| Unable to evaluate due to infrastructure failure | Appropriate service-error response while blocking execution |

Using `404` must stay consistent with API contracts; it never replaces scope checks. Never leak real tenants, internal role names, or sensitive permission lists in error messages to unauthorized callers.

An audit event for a critical operation might include:

```json
{
  "actorId": "support-42",
  "actorType": "USER",
  "tenantId": "tenant-a",
  "function": "member.disable",
  "targetId": "member-7",
  "decision": "DENY",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "policyVersion": "iam-policy-17",
  "correlationId": "request-8f32"
}
```

This is an illustrative schema. Choose fields based on investigative requirements and log-protection policies.

Record authorization decisions separately from business execution outcomes. `ALLOW` shows the call passed authorization, not that the update succeeded; concurrency conflicts or system errors can still follow.

Never log full tokens, passwords, workload secrets, or unnecessary personal data. Audit logs must themselves be access-controlled; viewing audit trails can be as sensitive as the business actions recorded.

A burst of `DENY` events from a normal account hitting administrative functions can aid anomaly detection. Combine with context to distinguish UI bugs, recently revoked rights, and function-probing behavior.

## 13. Testing permissions through observable behavior

A denied HTTP response alone is insufficient. Tests must verify database state and side effects.

This matrix uses the `member.disable` function from the example:

| Test case | Expected outcome |
|---|---|
| No valid identity | Stops before business logic |
| Valid actor lacking `member.disable` | Denied; target member state unchanged |
| Actor holds only `member.list` | Cannot infer disable permission |
| Holds permission, right tenant, valid management scope | Operation succeeds |
| Holds permission in tenant A, target in tenant B | Cannot mutate out-of-scope target |
| Client appends `isAdmin=true` | Decision unaffected |
| Client swaps tenant header to another tenant | Blocked by membership and scope checks |
| Same function invoked via GraphQL or legacy API | Subject to equivalent policy |
| Different HTTP method reaches same business logic | Final executed function still checked |
| Permission expired or revoked | Handled per published revocation mechanism and SLA |
| Missing mandatory context or policy cannot evaluate | Produces no side effects |
| Job spans objects across multiple tenants | Never touches objects outside granted scope |

Assertions should verify records remain unchanged, business events are not emitted, and no unexpected emails or downstream calls occur.

At unit level, test the policy evaluator across permission sets and contexts. At integration level, verify tokens map accurately to authorities, real routes hit enforcement boundaries, and query scoping stays intact.

For method security, tests instantiating services manually with `new` do not verify Spring interceptors run. Run tests through Spring-managed beans and real security wiring as used in production.

Include negative test cases whenever adding new functions. Testing solely with administrative accounts misses cases where ordinary accounts can invoke the function too.

## 14. Implementing and evolving a function catalog

A practical process follows these steps:

1. Inventory business actions and every entry point invoking them.
2. Define permissions, tenant scopes, object bounds, and special preconditions.
3. Design role or group mappings aligned with job responsibilities.
4. Place enforcement at server boundaries covering all call paths.
5. Test allow and deny cases before granting broad roles.
6. Monitor denials, review effective rights, and adjust when duties change.

When splitting a broad permission like `member.manage`, document which functions it previously covered. Blindly substituting all new split permissions can preserve excessive privileges.

During migrations, evaluate new policies in observation mode to compare against current decisions. Observation measures gaps only; it does not protect functions until unauthorized calls are actually blocked.

Also distinguish enabled product features from granted permissions. A feature flag enabling a capability for a tenant does not mean every member of that tenant is permitted to invoke it.

## 15. Takeaways for IAM design

Function-level access answers “which functions may this identity execute”. That decision must be enforced server-side and applied consistently across entry points.

Functional permission is one piece of the full authorization decision. Systems must still verify tenant, target object, modifiable properties, delegation limits, and conditions like step-up auth or approvals.

Strong designs allow tracing a clear chain: verified identity, effective permissions, invoked function, permitted scope, and execution evidence. That chain keeps granting, privilege revocation, and auditing manageable across the entire identity lifecycle.
