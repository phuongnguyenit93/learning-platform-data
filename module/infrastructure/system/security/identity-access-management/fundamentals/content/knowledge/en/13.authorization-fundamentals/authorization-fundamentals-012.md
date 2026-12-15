# Every Request Authorization — Checking Permissions on Every Request

## 1. Why is successful login still not enough?

An employee logged into an expense management system does not thereby gain access to read every expense report, edit any amount, or approve their own claim. Login helps the system establish identity. Authorization must answer a more specific question: is this subject permitted to perform this action on this resource, in the current context?

Every request authorization is the principle that each request accessing protected resources must go through an appropriate permission decision before data is returned or business effects occur. OWASP recommends validating permissions on every request and using a consistently applied mechanism across the entire application to reduce the risk of missed checks. Source: [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

Consider an interaction sequence in an expense application:

| Request | Distinct authorization question |
| --- | --- |
| Open expense list | Which set of claims in which organization may the user see? |
| Read claim `expense-204` | Does the user have permission to read this exact claim? |
| Edit amount | Does the user have edit rights and is the claim still in an editable state? |
| Approve claim | Has approve permission, right scope, and satisfies approver != creator rule? |
| Export report | Has export permission and which records go into the output? |
| Download generated report file | Does the downloader have permission to receive this exact export? |

The decision for the first row does not replace decisions for subsequent rows. A loaded UI, visible menu, or previously allowed request is never sufficient proof for the current request.

Within IAM fundamentals, this principle turns identities, sessions, roles, permissions, resource attributes, and entitlement lifecycles into live enforcement behavior in the application. RBAC or ABAC has value only when its decisions genuinely govern data read and write paths.

## 2. Understanding “every request” accurately

### 2.1. Do not force users to re-enter passwords on every call

A valid login session can be reused across many requests. For APIs, clients can send access tokens per the chosen mechanism. The backend must still establish a trusted identity context for each request and evaluate permissions for the requested operation.

Whether re-authentication, additional MFA, or a fresher authentication level is needed is a policy condition for the specific operation. For example, viewing a draft claim and changing payout bank accounts can have different requirements.

### 2.2. Do not require calling an IAM server over the network on every request

Enforcement points can evaluate policies using local data, synchronized replicas, or a decision service. Architecture must define data sources, acceptable freshness, and handling when proof is insufficient. OPA documentation describes multiple ways to bring data into evaluation along with their freshness trade-offs. Source: [Open Policy Agent — External Data](https://www.openpolicyagent.org/docs/external-data).

For example, an expense service can check verified permissions, tenant membership, and claim state right inside the service. What must be proven is that the request is evaluated with current policy and data meeting system requirements.

### 2.3. Every request does not mean every endpoint requires an account

A public help page can allow anonymous reads. That is an explicit allow policy for a public resource.

Conversely, an unconfigured endpoint must never become public automatically. Distinguish three cases: intentionally public, protected by specific conditions, and lacking matching rules so denied.

Do not infer from `GET /public/help` being public that every method or every path starting with `/public` is safe to open.

## 3. Data of an authorization decision

A decision can be modeled as:

```text
decision = authorize(subject, action, resource, context)
```

| Component | Example in expense system | Source requirement |
| --- | --- | --- |
| Subject | Employee, approver, report-export workload | Obtained from verified authentication or trusted identity propagation |
| Action | expense:read, expense:edit, expense:approve | Derived from the defined backend operation |
| Resource | Expense claim, search result set, export file | Metadata from authoritative storage |
| Context | Active tenant, timestamp, claim state, auth level | Each attribute needs its own source and verification rules |
| Policy | Rules allowing read, edit, approve | Managed and deployed policy version |

Clients can pass claim IDs, target tenants, or operation names in a protocol. Those values are inputs to verify. They do not prove permissions on their own.

The following request does not turn the caller into an approver:

```http
POST /api/expenses/expense-204/approve
X-User-Role: FINANCE_APPROVER
Content-Type: application/json

{
  "tenantId": "tenant-b",
  "approvedBy": "director-01"
}
```

The backend must know who actually called, whether they may act in the target tenant, and which tenant the claim actually belongs to. A client-sent `approvedBy` field must not replace the authenticated actor.

When using federated identities from multiple issuers, map subjects to stable internal identifiers under trusted namespaces. Never assume `sub` strings or usernames from two different systems always refer to the same person.

### 3.1. Functional permissions and object-level permissions

Permission to use the claim-approval feature does not prove permission to approve an arbitrary claim. Someone may only approve claims in an assigned department or tenant.

OWASP API1 requires checking object-level permissions at endpoints operating on that object. Switching IDs to UUIDs does not replace this check. Source: [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

### 3.2. Object-level read and field-level permissions

Someone allowed to view claim status might not be allowed to view payout bank details. Likewise, being allowed to edit the description does not mean editing `tenantId`, `createdBy`, or `approvalStatus`.

Both returned data and updatable properties must be controlled. Source: [OWASP API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

In this example, the description-edit API should accept a DTO containing only the description field. Approval is a separate operation with its own permission and draws the approver from trusted context. Splitting like this keeps data contracts aligned with permitted actions.

## 4. Execution flow before every protected operation

A conceptual flow can be organized as follows:

```mermaid
flowchart TD
    A["Receive request"] --> B["Identify route, method, and operation"]
    B --> C["Establish identity context per policy"]
    C --> D["Check functional permission"]
    D --> E["Fetch authoritative resource and tenant metadata"]
    E --> F["Evaluate object, field, and state permissions"]
    F --> G{"Conditions satisfied?"}
    G -->|No| H["Halt processing, return appropriate error"]
    G -->|Yes| I["Execute within designed consistency boundary"]
    I --> J["Return permitted data and record required trace"]
```

The diagram illustrates responsibilities; it does not force every application to have the exact same layers or query order. A tenant- and permission-scoped query can combine fetching the resource with determining scope.

In authorization architecture, the Policy Enforcement Point (PEP) is where operations are blocked or allowed to proceed. The Policy Decision Point (PDP) evaluates policies. Both roles can live inside the application. Context and inputs must still be verified regardless of where evaluation occurs. Source: [OWASP Authorization Patterns](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html).

For expense claims, the PEP can be the business service before the update command. The PDP can be a policy class called directly in-process. An HTTP filter checking endpoint access is an additional enforcement point, yet lacks sufficient context to resolve all claim conditions itself.

### 4.1. Check before the protected effect

The following code checks too late:

```text
expense = loadExpense(id)
sendExpenseToExternalProcessor(expense)
if not canApprove(currentActor, expense):
    return forbidden
```

Data has already been sent externally before knowing whether the caller was permitted. Returning an error afterward cannot undo effects that already happened.

A better ordering for this example:

```text
actor = requireTrustedActor()
expense = loadExpenseWithinAllowedTenant(actor, id)
requireAllowed(actor, APPROVE, expense)
applyApprovalWithConcurrencyControl(expense, actor)
publishApprovedEventAfterSuccessfulCommit()
```

Reading internal metadata to evaluate permissions may be necessary. What must be prevented is letting data or effects cross the protected boundary before a matching allow decision exists.

## 5. Java example: evaluating permissions per expense claim

### 5.1. Illustrative policy

Suppose the product specifies:

- `expense:read` permits reading claims created by the user themselves.
- `expense:read:tenant` permits reading claims within the authorized active tenant.
- `expense:edit` permits the creator to edit claims still in draft state.
- `expense:approve` permits approving submitted claims in that tenant, provided the approver is not the creator.

This is a policy chosen for the example. A real product might add monetary limits, departments, delegates, and approval tiers.

The Java snippet below illustrates only the decision function. It does not configure login, JWT verification, HTTP exception mapping, or transactions:

```java
import java.util.Set;

public final class ExpensePolicy {

    public enum Action {
        READ, EDIT, APPROVE
    }

    public enum State {
        DRAFT, SUBMITTED, APPROVED
    }

    // Built from authenticated context and verified membership.
    public record Actor(
            String subjectId,
            String authorizedTenantId,
            boolean active,
            Set<String> authorities) {
    }

    // Read from authoritative resource data store.
    public record Expense(
            String id,
            String tenantId,
            String createdBy,
            State state,
            long version) {
    }

    public boolean allows(Actor actor, Action action, Expense expense) {
        if (actor == null || action == null || expense == null) {
            return false;
        }

        if (!actor.active()
                || actor.subjectId() == null
                || actor.authorizedTenantId() == null
                || actor.authorities() == null) {
            return false;
        }

        if (!actor.authorizedTenantId().equals(expense.tenantId())) {
            return false;
        }

        boolean creator = actor.subjectId().equals(expense.createdBy());

        return switch (action) {
            case READ ->
                    actor.authorities().contains("expense:read:tenant")
                    || (creator
                        && actor.authorities().contains("expense:read"));

            case EDIT ->
                    creator
                    && expense.state() == State.DRAFT
                    && actor.authorities().contains("expense:edit");

            case APPROVE ->
                    !creator
                    && expense.createdBy() != null
                    && expense.state() == State.SUBMITTED
                    && actor.authorities().contains("expense:approve");
        };
    }
}
```

The records and switch expressions in the example work with Java 17. Loaded data must satisfy application invariants; the `authorities` collection must be controlled and not mutated by other parties during evaluation. Constructing `Actor` must never bind directly from request JSON.

Some outcomes matching the example policy:

| Actor and claim | Action | Expected outcome |
| --- | --- | --- |
| Lan has expense:read, claim created by Lan in allowed tenant | READ | Allow |
| Minh has only expense:read, claim created by Lan | READ | Deny |
| Minh has expense:read:tenant, Lan's claim in same tenant | READ | Allow |
| Lan has expense:edit, Lan's claim already SUBMITTED | EDIT | Deny |
| Minh has expense:approve, Lan's SUBMITTED claim in same tenant | APPROVE | Allow |
| Lan has expense:approve, SUBMITTED claim created by Lan | APPROVE | Deny |
| Minh has expense:approve, claim in another tenant | APPROVE | Deny |

There is no session-wide “Minh is already approved” outcome. Every call to the function must bind to the action and metadata of the exact claim.

### 5.2. Calling policy at the shared business boundary

Suppose the same approval operation can be called from a REST controller, an admin tool, and a message adapter. Place appropriate controls at the shared business boundary so adapters cannot accidentally bypass them.

```text
approveExpense(expenseId, expectedVersion):
    actor = trustedContext.requireActorWithAuthorizedTenant()

    within appropriate transaction:
        expense = repository.loadForDecision(actor.tenantId, expenseId)
        require(policy.allows(actor, APPROVE, expense))

        updated = repository.approveIfUnchanged(
            expenseId,
            actor.tenantId,
            expectedVersion,
            requiredState = SUBMITTED,
            approver = actor.subjectId
        )

        if updated != 1:
            end with conflict error or error matching API contract

        record business event in same transaction if using outbox
```

This is pseudocode. A standard transaction does not automatically guarantee that every permission attribute outside the database is fresh. Design must specify which conditions are checked via transactional data and which depend on external sources.

`expectedVersion` from the client is a version precondition, not proof of permission. The version must increment on relevant changes. When writing, the repository must uphold tenant, state, and concurrency conditions required by the design.

If membership is revoked in another system, the claim's version does not detect that change. Checks for membership, permission versions, or separate revocation mechanisms may be needed per effectiveness requirements.

### 5.3. Adding HTTP-level policies

With Spring Security, the authorization configuration below illustrates method-and-path matchers in a security chain already configured with appropriate authentication:

```java
http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers(HttpMethod.GET, "/public/help").permitAll()
        .requestMatchers(HttpMethod.GET, "/api/expenses/**")
            .hasAnyAuthority("expense:read", "expense:read:tenant")
        .requestMatchers(HttpMethod.PATCH, "/api/expenses/*")
            .hasAuthority("expense:edit")
        .requestMatchers(HttpMethod.POST, "/api/expenses/*/approve")
            .hasAuthority("expense:approve")
        .anyRequest().denyAll()
);
```

`HttpMethod` is from `org.springframework.http`. This is a rules fragment to integrate into application configuration, not a complete security configuration. Matchers are evaluated in order; verify actual paths, filter chains, and dispatchers used by the application. Spring docs describe authorization across both requests and dispatches. Source: [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).

These rules control endpoint entry. The Java example above is still needed at the service to check the exact claim. If an export endpoint is added later, declare its export permission and data scope; never assume `expense:read` covers all forms of export.

## 6. Covering easily overlooked access paths

### 6.1. Different entry points, same resource

In the illustrative product, a claim can appear through multiple paths:

| Access path | Condition to define |
| --- | --- |
| GET claim by ID | Allowed to read that exact claim |
| GET list, search, count | Set of records and metadata allowed to be seen |
| PATCH description | Allowed to edit claim and exact permitted fields |
| POST approve | Has approve permission and claim meets business conditions |
| Download attached receipt | Allowed to access file in relation to the claim |
| CSV export | Has export permission and properly scoped dataset |
| Admin API | Specific admin rights, tenant, and operation trace |
| Legacy API version | Still enforces current policy applying to that path |

Do not protect only the path the current UI calls. An older mobile app or custom client can still send requests to deployed routes.

The HTTP method is also part of the operation. Being allowed to GET a resource does not imply permission to DELETE that resource. The REST Security Cheat Sheet advises restricting methods and checking business sequences on the backend. Source: [OWASP REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#restrict-http-methods).

In the expense example, calling the approve endpoint directly while the claim is still DRAFT must be blocked even if the caller holds approve permission. The frontend hiding the button is insufficient to enforce state rules.

### 6.2. Lists, pagination, and batches

Suppose Lan may read only claims she created. If the backend fetches all claims, paginates, computes totals, and only then removes claims Lan cannot view, page counts and totals can leak information or produce confusing results.

In this simple model, queries can filter by tenant and creator before counting, sorting, and paginating. For more complex policies, use a corresponding mechanism finding the permitted result set; never drop conditions just to make queries faster.

For bulk approve accepting 20 IDs, checking the first ID does not protect the remaining 19 IDs. The API must choose clear behavior:

- Either the entire batch succeeds only when every item is valid.
- Or process per item and return individual results per the permitted disclosure contract.

In both cases, an ID in another tenant must be handled properly. Optimizing with a set-based query is fine, provided the full policy is still enforced for every affected resource.

### 6.3. GraphQL and long-lived connections

One GraphQL request can ask for many objects and fields. Permitting calls to the GraphQL endpoint does not permit every resolver. In the example product, a resolver returning payout bank account details needs corresponding controls even if the resolver returning claim status was permitted.

WebSockets also need per-action authorization on messages sent after the handshake. An open connection is not a blank pass for every message. Source: [OWASP WebSocket Security — Message-Level Authorization](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html#message-level-authorization).

For instance, a connection receiving expense notifications does not automatically gain permission to send claim-approval messages. When membership changes, the system must handle both command-sending rights and the scope of data pushed down under current effective policy.

## 7. Sessions, access tokens, and services behind gateways

### 7.1. Valid tokens are an input to decisions

If an API uses JWT access tokens per RFC 9068, the resource server must verify the applicable profile, including token type, issuer, audience, signature, and expiration. Authorization claims combine with context to decide whether the call is allowed. Source: [RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

A token intended for the reporting service must not be accepted implicitly at the admin service. A scope permitting expense reading does not mean the user can read claims in any tenant. Do not put an ID Token in place of an access token merely because both use JWT format.

With server-side sessions, session-stored roles can also become stale data. Switching from JWT to sessions does not solve the permission lifecycle on its own; applications still need to know when permission data is refreshed or invalidated.

### 7.2. Gateways and services share matching responsibilities

Gateways can reject requests lacking identity or coarse scopes. Data-holding services usually hold the context to decide permissions on claims, tenants, and business states. Internal calls must also be protected. Source: [OWASP Microservices Security](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html#service-level-authorization).

For example, the gateway knows Minh can use the expense API; the service knows which tenant `expense-204` belongs to and whether Minh created it. The service must receive identity through a verified mechanism and distinguish the calling workload identity from the user that workload represents.

A header like `X-User-Id` can be trusted only in architectures that control sender origin, integrity, and access paths for context propagation. Putting a header from an Internet request into the principal without a trust boundary invalidates downstream permission checks.

Services need not repeat identical computations at every hop. However, the hop performing the protected operation must have sufficiently trustworthy proof for its decision, never relying merely on “the request came over the internal network.”

## 8. Permissions changing while sessions remain valid

### 8.1. A permission-revocation scenario

Suppose Minh has a token valid until 10:15:

```text
09:58  Minh logs in; token contains authority expense:approve.
10:00  Administrator revokes Minh's approve permission.
10:01  Minh sends a request to approve expense-204.
10:15  Token expires per exp.
```

If the service relies solely on authorities embedded in the token and has not received revocation updates, re-checking the same claim at 10:01 can still return allow. “Running the authorize function on every request” does not prove permission data reflects the 10:00 change.

The product must decide effectiveness requirements. For instance, if approval rights must disappear within a committed maximum latency, provide data delivery mechanisms and measure that latency. Options include authoritative lookups, syncing permission changes, permission-version checks, short-lived tokens, or appropriate combinations.

Short-lived tokens only bound part of the window stale claims can be used; they do not promise instant revocation. For especially sensitive rights, stronger pre-execution checks may be required.

### 8.2. Decision caches need sufficient scope

In the example, caching only by `expense-204` risks reusing Lan's decision for Minh. Keying only by user and claim ID can still confuse READ with APPROVE.

A conceptual key can reflect:

```text
subject identity
+ authorized tenant
+ action
+ resource identity
+ relevant policy/data revision
+ relevant contextual conditions
```

Not every system concatenates every attribute into the key. Invalidation, versioning, or skipping caches for sensitive decisions can be used, provided the design proves results are never reused outside permitted conditions.

Also distinguish decision caches from HTTP data caches. An expense-claim response authorized for Lan must not be shared with Minh solely because of a matching URL. Cache configuration must account for privacy and the authorization semantics of the representation.

### 8.3. Cache expiration and permission-source failures

Chosen TTLs must fit data-freshness requirements. Never extend stale entries indefinitely when the permission source fails. If the system holds a snapshot still meeting policy conditions, using that snapshot may be valid; if mandatory conditions cannot be met, affected operations must halt.

OWASP notes that freshness must be defined, distribution lag monitored, and outages handled properly; having local data available does not prove that data is fresh. Source: [Authorization Policy and Data Distribution — Freshness and Outages](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Policy_And_Data_Distribution_Cheat_Sheet.html#freshness-and-outages).

This is a concrete design requirement, not a promise that “permissions are always freshest” simply because a service was called over the network. Replicas and caches on the lookup path can also lag.

## 9. Background tasks, retries, and pre-granted permissions

### 9.1. Job-creation requests do not cover all future actions

Lan requests a report export while in department A. The job runs after Lan transfers to department B. Define whether the job runs under current permissions, an intentionally issued grant, or an approved business snapshot.

These are distinct models. For a job representing a user and requiring current permissions, the worker must re-check appropriate conditions at execution time. For task-specific grants, define that grant's scope, lifetime, and revocation behavior.

Workload identity proves which worker is running. It does not permit the worker to take arbitrary IDs from the payload to export data. Export outputs must also be protected during storage, listing, and download.

### 9.2. Retries and idempotency

A request with an idempotency key must still carry proper identity and permissions. A key is neither a credential nor proof of owning the result.

Suppose a claim-approval outcome was saved to return on client retries. The backend must ensure the caller is permitted to receive that representation and the key is bound to the exact principal, tenant, and operation scope. Never return the old response to anyone who happens to know the key.

For already-completed side effects, retry policies may return the processed status instead of re-executing. Define clearly what happens if permissions change between the first attempt and the retry; never use idempotency to drop all access controls.

### 9.3. Signed download links

A signed download link is an example of pre-granted permission proof with a defined scope. At download time, storage systems can verify signature, expiration, target object, and bound conditions rather than calling back to the IAM application.

Thus, the per-access checking principle can still be enforced via a clearly designed capability mechanism. Yet changing roles or invalidating sessions in the application does not automatically invalidate all issued links.

In the expense system, if download access must stop immediately when an employee leaves, choose revocation mechanisms or download paths with checks meeting that requirement. Never infer that property merely from the URL being signed.

## 10. Denying properly and preserving data boundaries

### 10.1. Do not turn evaluation errors into allow

If the policy function errors or cannot retrieve mandatory attributes, code must not fall into an allow branch merely to keep requests moving. Indeterminate outcomes must be handled per defined error policy.

Inappropriate example:

```text
try:
    return policy.canApprove(actor, expense)
catch:
    return true
```

In the illustrative system, if the required tenant or claim state cannot be determined, do not execute approval. Infrastructure errors may warrant temporary error responses and operational alerts; never pretend they are fully evaluated missing-permission denials.

### 10.2. HTTP responses

| Situation | Common representation |
| --- | --- |
| Lacking valid credentials for auth-required resource | 401, with appropriate WWW-Authenticate |
| Request understood but denied | 403 |
| Need to hide existence of forbidden resource | May use 404 per policy |
| Required decision source temporarily unavailable | Appropriate infra error, e.g., 503 if semantically right |
| Claim changed causing write precondition failure | Concurrency error code per contract, e.g., 409 or 412 where fitting |

RFC 9110 defines 401, 403, and using 404 to conceal forbidden resources. Source: [RFC 9110, Sections 15.5.2–15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

Not every 403 implies valid credentials; denial can also have other causes. APIs should accurately reflect the mechanism in use.

If 404 is used to conceal resources, external error messages must not then say “this claim belongs to tenant-b.” Internal logs can preserve reason codes for investigation, with appropriate log-read permissions.

### 10.3. Supporting mechanisms do not replace permissions

CORS controls part of browser cross-origin interactions, not proof that callers may edit claims. CSRF protection addresses forced-request risks in auto-credential contexts; it grants no business permissions either.

TLS, rate limits, and input validation each serve distinct roles. An encrypted request with valid JSON below rate limits can still be denied for accessing out-of-scope claims.

## 11. Auditing and verifying implementation

### 11.1. Decision trail

An internal event might include:

```text
event_type: AUTHORIZATION_DECISION
request_id: request-opaque-reference
actor_id: internal-subject-reference
caller_service: expense-api-client
tenant_id: tenant-a
action: expense:approve
resource_type: expense
resource_reference: expense-204
decision: DENY
reason_code: SELF_APPROVAL_NOT_ALLOWED
policy_revision: expense-policy-v3
```

This is an illustrative schema, not a payload sent to clients. When investigating, distinguish an ALLOW decision from a successful claim update; an allowed request can still fail due to conflicts or write errors.

Do not log access tokens, session cookies, or payout bank account contents solely to prove permissions were checked. Audit data requires read permissions, retention windows, and links to appropriate business events.

### 11.2. Example verification matrix

The table below lists scenarios designed to verify an implementation. It is not a test execution report for an application:

| Scenario | Outcome to prove |
| --- | --- |
| Lan reads her own claim with valid read permission | Receives exact permitted fields |
| Minh swaps ID to Lan's claim with only personal read right | Denied per policy |
| Approver has permission but claim is in another tenant | Cannot cross tenant boundary |
| Lan self-approves claim created by Lan | Blocked per example rule |
| Approver calls approve while claim is still DRAFT | Cannot bypass submitted state |
| User adds approvedBy or tenantId in description-edit payload | Cannot alter identity or permission relationships illicitly |
| Client calls endpoint directly while button is hidden | Backend still enforces permissions |
| Client tries another HTTP method or legacy API | Cannot bypass enforcement points |
| Batch contains both allowed and forbidden claims | Enforces published whole-batch or per-item policy |
| Two approvers concurrently target the same version | Cannot create two effects violating consistency rules |
| Admin revokes permission while session remains active | Denial takes effect within defined latency bound |
| Cache holds allow for READ then receives APPROVE | Decision not misapplied |
| Authorization decision service errors | Produces no out-of-policy allows |
| Worker runs export after requester's scope changed | Applies chosen grant or current-permission model |
| Another user reuses idempotency key or report URL | Receives no out-of-scope data |
| WebSocket connection persists across membership change | Send and receive rights handled per effective policy |

Include unit tests on policy functions to verify rules and integration tests through real access paths to catch missed wiring. Testing only `allows` does not prove controllers or message handlers actually invoke it.

Also test allowed cases. A system rejecting every request avoids data leaks yet fails legitimate business operations.

## 12. Design exercise and guidance

An application currently exhibits three traits:

1. At login, the backend saves `canApprove=true` in the session.
2. The UI uses this value to display the approve button.
3. The approve API checks only that a session exists and updates the claim by ID.

Explain why this design fails to enforce every request authorization, then propose a proper approval flow for a multi-tenant system.

A solid solution should clarify:

- An existing session provides only authentication context; approval requests still require checking active approval permissions per policy.
- The backend determines the permitted tenant, loads metadata for the exact claim, and evaluates the APPROVE action on that claim.
- The approver must satisfy the non-creator rule and the claim must be in SUBMITTED state per lesson assumptions.
- Write operations must handle concurrency and produce business effects only after all conditions hold.
- Upon permission revocation, sessions, tokens, caches, or permission copies must reflect changes within committed effectiveness bounds.
- Relevant REST, admin, message, and result-download paths must enforce proper controls, independent of button visibility.

Then extend the scenario: the approver was permitted to create an export job, yet left the organization before the job ran. Determine whether the job uses current permissions or a separate grant, who may download results, and how revocation is ensured. Answers must tie to concrete enforcement mechanisms rather than merely saying “checked at login.”
