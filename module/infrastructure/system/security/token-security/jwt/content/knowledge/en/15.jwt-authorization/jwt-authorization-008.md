# Coordinating Token Claims with Live Authorization Data

## 1. Why Combine Tokens with Live Authorization Data?

JSON Web Tokens (JWT) typically carry assertions confirmed by an issuer at issuance time, such as subject, audience, scope, roles, permissions, or tenant context. Resource servers can verify the signature and read claims to decide without calling back to the issuer on every request.

However, application authorization state can change after a token is issued:

- A user was just removed from a tenant.
- An approval role was just revoked.
- A document was just shared with another user, or an existing share was revoked.
- An invoice just transitioned from PENDING to APPROVED.
- A user account was just locked or a login session terminated.
- Transaction limits or risk policies just changed.

The old JWT still holds the previously signed claims. If an API relies solely on the token, it acts on a stale snapshot that no longer reflects current state. Conversely, if an API reads only live authorization data while ignoring the limits granted in the token, a token originally issued with a narrow scope might be expanded beyond its intended grant.

Therefore, systems must define how to **coordinate verified token claims with live authorization data**. The question is not just "which roles are in the token?" but also:

1. Which claims serve as evidence of identity or privilege ceilings?
2. Which data sources serve as the live source of truth?
3. When token claims and live data diverge, which rule takes precedence?
4. How quickly does authorization data propagate, and how stale can caches be?
5. At what moment is the decision evaluated relative to the resource mutation?

Core principle:

> **The token provides signed evidence bounded by its issuance scope and time; live authorization sources provide dynamic state. The API must combine them under an explicit contract with clear rules for missing, stale, or conflicting data.**

This article falls under general Security for JSON Web Tokens (JWT), applying to APIs, resource servers, and distributed authorization systems. The content is independent of any specific programming language or framework.

## 2. Distinguishing JWT Claims from Live Authorization Data

These two data sources have different lifecycles and trust characteristics.

| Source | Example | Characteristics |
| --- | --- | --- |
| **Claims in verified JWT** | iss, sub, aud, exp, scope, roles, permissions, tenant_id | Signed by issuer; reflects issuance-time info; does not auto-update when external state changes. |
| **Live identity data** | Account status, session status, principal type | Can change after token issuance; typically queried from an identity/session store or authoritative service. |
| **Membership data** | Tenant members, groups, departments, membership status | Can be added, removed, suspended, or modified over time. |
| **Live privilege data** | Role assignments, permission grants, delegations, ACLs, policy versions | Reflects currently effective privileges per the privilege management source. |
| **Resource data** | Owner, tenant, invoice state, document classification | Owned by the resource service; must be fetched from an authoritative data source. |
| **Request context** | Action, time, device, authentication level, risk signal | Varies per request; can influence policy decisions. |

### 2.1. Token Claims Are Not Live Records

Example access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "iat": 1900000000,
  "exp": 1900003600,
  "scope": "invoice:read invoice:approve",
  "tenant_id": "company-a",
  "roles": ["invoice_approver"],
  "permissions": ["invoice.read", "invoice.approve"],
  "authz_version": 12
}
~~~

This is an illustrative decoded payload, not a complete JWT with a real signature. The claims roles, permissions, tenant_id, and authz_version follow the example application contract.

The token shows that at issuance time, the issuer granted those scopes, roles, and permissions within company-a. It does not by itself prove that:

- User-514 is still a member of company-a.
- The invoice_approver role has not been revoked.
- The invoice.approve permission remains active.
- The invoice is in an approvable state.
- The session or account has not been disabled.

These facts must be checked against live sources if policy requires.

### 2.2. Live Data Does Not Replace JWT Verification

An API must never skip verifying the JWT and merely look up a user from a client-supplied header or ID. Live data must always be tied to the verified principal.

Example:

~~~text
Verified principal = (iss, sub)
    -> resolve internal account
    -> load current membership and permissions
    -> evaluate requested action on actual resource
~~~

Never load permissions for user-999 when the verified JWT represents user-514. The issuer and subject pair anchors principal resolution; all other attributes must come from authoritative sources.

## 3. Defining Each Source's Role Before Combining Them

Before writing authorization logic, classify claims and dynamic data by role.

### 3.1. Token as Proof of Identity and API Ceiling

A design might keep in the token:

- Issuer and subject.
- Audience and token purpose.
- Expiration bounds.
- Client or actor if required by profile.
- API-granted scopes.
- Tenant context or permission snapshot if required by contract.
- Contract version or authorization version.

The token informs the resource server that the request comes from an issuer-verified principal and specifies the maximum capabilities granted to that access token.

### 3.2. Live Sources as Truth for Mutable State

The following data should normally be read from live sources when rapid updates matter:

- Whether the account is active or disabled.
- Whether tenant membership is active or revoked.
- Latest role and permission assignments.
- Whether delegations or shares expired or were revoked.
- Resource owner, tenant, and business state.
- Policy version or current risk state.

### 3.3. There Is No Single Fixed Rule for Every Claim

Some systems use JWTs solely for authentication, computing business permissions entirely from live sources. Others embed permissions in the token and use live data to narrow them. Either approach can be valid if the contract states it clearly.

What is unsafe is letting individual APIs guess:

- API A treats token roles as truth.
- API B treats the latest database roles as the sole source.
- API C takes the union of both sets.
- API D ignores permission claims when the privilege service errors.

Conflicting interpretations produce inconsistent authorization results across services.

## 4. Coordination Model: Token as Ceiling, Live Data Narrows Further

When a JWT carries granted scopes or permissions, a conservative model treats them as the **token's privilege ceiling**. Live data can narrow those privileges further, but cannot expand them beyond what the token was granted.

Example:

~~~text
Token permissions:
    invoice.read
    invoice.approve

Current permissions:
    invoice.read

Effective permissions:
    invoice.read
~~~

The invoice.approve permission was revoked in the live store, so approval requests must be denied even though the stale claim remains in the JWT.

Expressed mathematically:

\[
P_{\text{effective}} =
P_{\text{token}} \cap P_{\text{current}}
\]

This model fits when both the token and live store act as mandatory privilege bounds. Not every architecture must use intersection; if the token carries only identity and no permissions, live state can decide permissions. What matters is choosing one clear model in the contract.

### 4.1. Decision Table for the Ceiling Model

| Token Snapshot | Live Permissions | Example Decision |
| --- | --- | --- |
| Has invoice.read | Has invoice.read | Proceed to resource policy evaluation. |
| Has invoice.approve | No longer has invoice.approve | DENY. |
| Lacks invoice.export | Currently has invoice.export | DENY or require a new token per contract. |
| Lacks invoice.delete | Has invoice.delete | Do not expand the old token automatically. |
| Has invoice.update | Account is disabled | DENY. |
| Has invoice.approve | Live permission active, yet invoice is PAID | DENY per resource policy. |

### 4.2. Why Not Take the Union of Privileges?

Suppose:

~~~text
Token permissions:   [invoice.read]
Current permissions: [invoice.read, invoice.delete]
~~~

If an API takes the union of both sets, the old token automatically gains invoice.delete even though it was never granted that privilege. That turns live data into an implicit privilege-escalation path without a fresh token issuance or explicit delegation decision.

Union-like behavior only makes sense if the design intentionally defines the token as carrying zero business permissions—authenticating identity only—with live data acting as the sole source of permissions. That choice must be stated explicitly in the contract rather than accidentally uniting two sources with different semantics.

### 4.3. Scope, Role, and Permission Can Play Distinct Roles

For example:

- Scope limits which API actions the access token may request.
- Live role describes the user's current responsibility in the tenant.
- Live permission is computed from roles, ACLs, or policy.
- Resource policy checks owner, state, and object attributes.

A decision may require all conditions:

~~~text
ALLOW when:
    token has scope invoice:approve
    AND token permission snapshot has invoice.approve
    AND current membership is active
    AND current permissions include invoice.approve
    AND resource belongs to allowed tenant
    AND resource state = PENDING
    AND business policy allows principal to approve
~~~

## 5. When the Token Carries Identity Only, Computed Entirely from Live Sources

Not every JWT needs to contain roles or permissions. Another pattern uses access tokens carrying only:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "exp": 1900003600
}
~~~

The resource server verifies the token, resolves the principal, and queries membership, roles, permissions, and resource policies from authoritative sources.

### 5.1. Advantages

- Reduces stale role/permission claim risks inside tokens.
- Privileges can change without re-issuing tokens just for a role change.
- Smaller tokens containing less authorization metadata.
- Authorization rules can be centralized in a policy service or shared privilege store.

### 5.2. Limitations

- Every request may need to query the authorization service or cache.
- APIs depend on the availability and latency of live data sources.
- Cross-service and cross-region consistency must be protected.
- Behavior when the privilege service is unavailable must be defined.

### 5.3. Do Not Render Scope Meaningless

Even when business permissions are computed dynamically, scope can still constrain API capabilities. If a token only carries scope invoice:read, live privileges containing invoice.approve do not allow the API to execute approval when the contract requires the matching scope.

Example:

~~~text
JWT:
    aud = Billing API
    scope = invoice:read

Current authorization store:
    invoice.read
    invoice.approve

Request:
    invoice.approve

Decision:
    DENY because the access token was not granted the required API scope.
~~~

If the design does not use scopes as constraints, explicitly document that tokens authenticate identity only and API privileges come purely from live sources. Never let services interpret this differently.

## 6. Source of Truth and Data Ownership

When combining multiple sources, define who owns each data category. A service should never invent or override data outside its authority.

| Data | Typical Authoritative Source | What Should the Resource Server Do? |
| --- | --- | --- |
| Subject and issuer identity | Identity Provider | Verify JWT and map principal. |
| Account status | Identity/account service | Check active/disabled if policy requires rapid revocation. |
| Tenant membership | Membership service or org management system | Read live membership and tenant context. |
| Role assignments | Authorization management system | Apply roles within exact tenant/domain and version. |
| Permissions/ACLs | Authorization store or policy service | Evaluate live privileges for the action. |
| Owner and resource state | Data-owning service | Load actual object and verify attributes. |
| Policy definitions | Authoritative policy admin/source control | Use deployed, supported policy version. |
| Risk/session state | Risk or session service | Apply per action requirements. |

### 6.1. One Claim Can Have Multiple Interpretations

A roles claim might mean:

- Roles granted at token issuance time.
- Global user roles.
- Roles within one tenant.
- Client/service roles.
- Roles meaningful only within one API.

If the contract leaves this ambiguous, an API might treat administrator as global while the issuer only meant it within company-a.

Define namespaces, scopes, and origins for roles/permissions. When multiple issuers issue tokens, never assume identical claim names carry identical semantics.

### 6.2. Never Treat Tokens as Source of Truth for Resource Data

A JWT can carry tenant_id or resource_id as context, yet current owner, state, classification, and relationships must be verified from the resource management service whenever they are mutable.

For instance, a token carrying tenant_id = company-a does not prove invoice INV-200 belongs to company-a. The API must load the invoice and verify its true tenant.

## 7. Coordination Architecture: Policy Enforcement, Decision, Information, and Administration

An authorization architecture can split responsibilities into logical components:

- **Policy Enforcement Point (PEP):** enforcement point that checks and applies decisions before allowing requests to proceed.
- **Policy Decision Point (PDP):** component evaluating policy and returning ALLOW/DENY or conditional decisions.
- **Policy Information Point (PIP):** provider of attributes and state such as membership, owner, risk, or resource state.
- **Policy Administration Point (PAP):** place where policies are authored, approved, and published.

These names are standard in policy-based access control such as ABAC architectures. They are logical roles; a system may deploy them inside one service or across multiple components.

~~~mermaid
flowchart LR
    R["API Request"] --> PEP["PEP: Enforcement"]
    PEP --> V["Verify JWT"]
    V --> PDP["PDP: Policy Decision"]
    PDP --> PIP["PIP: Current attributes"]
    PAP["PAP: Policy administration"] --> PDP
    PIP --> PDP
    PDP -->|ALLOW| PEP
    PDP -->|DENY| PEP
    PEP --> O["Execute or reject"]
~~~

### 7.1. Responsibilities of the PEP

The PEP sits on the request path and ensures:

- JWT is verified before claims are used.
- Principal and action are accurately identified.
- Requests cannot bypass authorization.
- DENY outcomes produce zero side effects.
- Decisions are enforced before returning data or committing mutations.

### 7.2. Responsibilities of the PDP

The PDP combines:

- Verified claims from the token.
- Live attributes from the PIP.
- Active policies from the PAP.
- Request action, resource, and context.

The PDP must return explicit decisions rather than leaving the PEP to guess when errors or missing data occur.

### 7.3. Responsibilities of the PIP

The PIP supplies live attributes, for example:

~~~json
{
  "principal": {
    "id": "user-514",
    "account_status": "ACTIVE"
  },
  "membership": {
    "tenant_id": "company-a",
    "status": "ACTIVE",
    "roles": ["invoice_approver"],
    "authorization_version": 13
  },
  "resource": {
    "id": "INV-100",
    "tenant_id": "company-a",
    "state": "PENDING",
    "created_by": "user-999"
  }
}
~~~

This is illustrative data fetched from live sources, not JWT claims. The PDP must know which source is authoritative for each attribute and when the data was read.

### 7.4. Responsibilities of the PAP

The PAP governs policies and versions:

- Who may modify policies?
- Which approvals are required for changes?
- Which PDPs receive published policies?
- How is a faulty policy rolled back?
- Which APIs support the current version?

Never let a client or runtime request supply its own policy and ask the PDP to treat it as authoritative.

## 8. Rules for Combining Claims and Live Data

An authorization contract should explicitly define ordering and conditions.

### 8.1. Verify the Token First

Before reading claims for authorization, the API must verify:

- Signature and allowed algorithms.
- Trusted issuer.
- Audience matching the current API.
- exp, nbf, and time constraints.
- Token type/profile.
- Required claim types and schema.

Decoding payloads without verifying signatures never yields a trusted principal.

### 8.2. Resolve Principal and Context

Map (iss, sub) to an internal principal. Identify client/actor if the request is service-to-service or delegated. Tenant context must follow the contract and cross-check against membership.

### 8.3. Fetch Necessary Live State

You do not need to query every data store on every request. Fetch only attributes required by policy, with clear data owners and freshness guarantees:

- Is the account active?
- Is membership active?
- Are roles or permissions still valid?
- Have delegations or shares been revoked?
- Does the resource match the tenant and valid state?

### 8.4. Evaluate by Action and Resource

Do not check only general principal privileges. PDP/PEP must evaluate the specific action on the actual object:

~~~text
Decision = Policy(
    verified_principal,
    token_constraints,
    current_authorization_state,
    action,
    resource,
    request_context
)
~~~

### 8.5. Enforce Results Consistently

If the decision is DENY, return no data and cause zero side effects. If the decision is ALLOW, execution must still respect state, version, and consistency rules at commit time.

## 9. Conflicts Between Token and Live Data

Conflicts are routine and must have predefined resolution rules.

| Token | Live Data | Safe Behavior Under Token-Ceiling Model |
| --- | --- | --- |
| Role invoice_approver | Role removed | DENY; do not trust stale role. |
| Permission invoice.approve | Absent in live permissions | DENY. |
| Lacks invoice.delete | Live store has invoice.delete | Do not widen old token; require new token if token permission is ceiling. |
| Tenant company-a | company-a membership revoked | DENY. |
| Account active at issuance | Account currently disabled | DENY. |
| Has scope invoice:read | Live permissions lack invoice.read | DENY. |
| Has permission invoice.approve | Resource is already PAID | DENY per resource policy. |
| authz_version = 12 | Current version = 13 | Reject token or require re-issuance per contract. |

### 9.1. Token Has More Privileges Than Current State

This is the case where stale privileges must be stopped. Live state narrows permissions or marks the token invalid.

### 9.2. Token Has Fewer Privileges Than Current State

If the token carries a permission snapshot as a ceiling, live data must not automatically expand the old token. The client must acquire a new token to receive newly granted privileges.

If the token carries identity only and live data governs all privileges, new privileges may take effect immediately per policy. However, the contract must explicitly state that the token is not a permission ceiling.

### 9.3. Live Data Sources Disagree With Each Other

For example, the membership service reports ACTIVE while the authorization store reports membership revoked. The system must designate the authoritative source or newer version; never pick whichever source happens to allow access.

When true state cannot be determined, sensitive operations should be denied or paused until trustworthy evidence is available.

## 10. Versioning to Detect Stale Claims

One way to coordinate tokens and live data is embedding an authorization version in the JWT and comparing it against the current version.

Token:

~~~json
{
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "authz_version": 12,
  "exp": 1900003600
}
~~~

Live privilege source:

~~~json
{
  "principal": "user-514",
  "tenant_id": "company-a",
  "authz_version": 13
}
~~~

When the contract requires matching versions:

~~~text
token.authz_version != current.authz_version
    -> token snapshot is stale
    -> reject or require fresh token
~~~

### 10.1. Version Scopes

Versions can be tracked by:

- User authorization version.
- Tenant membership version.
- Client/grant version.
- Session version.
- Resource ACL version.
- Policy version.

Not every system needs all of these. Choose scopes matching which events must invalidate older tokens or cached decisions.

### 10.2. When to Increment Versions?

The contract must enumerate changes that bump versions, such as:

- Removing roles or permissions.
- Modifying tenant membership.
- Locking an account.
- Revoking a delegation.
- Revoking a client grant.
- Updating policies that alter derived privileges.

Omitting an event leaves versions equal even though real privileges changed.

### 10.3. Versions Do Not Replace Resource Policies

Matching authorization versions do not prove a user can access every object. APIs must still check owner, tenant, state, relationships, and specific actions.

## 11. Caching Live Authorization Data

Querying privilege stores on every request can be expensive. Caching cuts load, yet can also preserve revoked privileges.

### 11.1. Cacheable Data Types

- Membership per principal and tenant.
- Role/permission assignments.
- Authorization versions.
- Policy evaluation results.
- Resource relationships or ACLs.
- Introspection/session states.

Each cache type needs its own TTL, key structure, update source, and invalidation policy.

### 11.2. Cache Keys Must Include Decision-Changing Context

Example policy-result cache key:

~~~text
issuer
principal
tenant
action
resource_id
authorization_version
policy_version
relevant_context
~~~

Never cache ALLOW decisions keyed solely by user ID when permissions depend on tenant, action, or resource. A decision allowing user-514 to read INV-100 must never apply to deleting INV-100 or reading INV-200.

### 11.3. TTL and the Stale Authorization Window

If a permission cache uses a 60-second TTL, newly revoked privileges may remain accepted while cached entries stay live if invalidation has not arrived. Real latency also depends on replication, event delivery, and refresh behavior.

Therefore, set an SLO for authorization update latency:

~~~text
T0 = time revocation was committed
T1 = privilege store updates version
T2 = API receives event or reads new version
T3 = stale cache invalidated
T4 = next request rejected

Revocation latency = T4 - T0
~~~

Measure this SLO across actual APIs and deployment regions, not solely inside the authorization service.

### 11.4. Negative Caching and Positive Caching

- **Positive cache:** stores ALLOW results. If stale, may allow for too long.
- **Negative cache:** stores DENY results. If stale, may reject newly granted permissions.

Both affect correctness. TTLs may differ by risk and data type. Do not apply one blanket cache TTL to every decision.

### 11.5. Event-Driven Invalidation

When privileges change, the privilege management source can emit an event:

~~~json
{
  "event_id": "evt-authorization-901",
  "event_type": "authorization.changed",
  "principal": "user-514",
  "tenant_id": "company-a",
  "authorization_version": 13,
  "occurred_at": "2030-03-17T09:10:00Z"
}
~~~

This is an illustrative internal event, not a JWT claim or OAuth standard format.

Consumers must:

- Authenticate producers and verify event integrity.
- Handle duplicate deliveries idempotently.
- Never apply an older version after a newer version.
- Support replay/recovery after disconnects.
- Reconcile snapshots if events are missed.
- Measure event arrival and cache invalidation latency.

## 12. Freshness and Consistency of Authorization Data

Not all authorization attributes require identical consistency guarantees.

| Data | Example Freshness Requirement | Reason |
| --- | --- | --- |
| Account lock state | Very fresh for sensitive ops | Locked users should not keep executing critical actions. |
| Tenant membership | Fresh per revocation SLO | Departed users should not keep accessing tenant data. |
| Transaction approval permission | Near execution time | Revocation directly impacts financial integrity. |
| Document sharing relationships | Proportional to data sensitivity | Revoked shares should not linger in caches. |
| Document classification labels | Per data update workflow | Policies may change when resources are reclassified. |
| Low-sensitivity roles for public content | Longer caching acceptable | Lower consequence of stale state. |

Consistency levels may include:

- **Strong/linearizable reads:** reads the latest committed state per data-store guarantees.
- **Read-after-write:** after a mutation commits, subsequent reads by that writer observe it.
- **Eventual consistency:** replicas converge after a delay.
- **Bounded staleness:** system tolerates stale reads within a measured bound.

Choose consistency based on the impact of a false ALLOW decision. Never use unbounded eventual consistency for permissions requiring near-immediate revocation.

## 13. Fail-Closed, Fail-Open, and Unavailable Authorization Data

When live sources are unreachable, APIs must know whether sufficient evidence exists to allow access.

### 13.1. Fail-Closed

Do not execute the action when mandatory conditions cannot be verified.

Appropriate for:

- Transaction approvals.
- Transfers or refunds.
- Administrative privilege changes.
- Sensitive data access.
- Operations depending on recently revocable memberships.

The advantage is minimizing stale-privilege decisions; the trade-off is reduced availability if privilege services fail.

### 13.2. Fail-Open

Continue using cached data or token snapshots when live sources are unavailable.

Consider only when:

- The action is low-risk.
- Caches enforce explicit age limits.
- Tokens and policies remain provably within acceptable bounds.
- Monitoring and recovery mechanisms exist.
- Business owners accept the residual risk.

Never let timeouts turn into implicit ALLOW by default.

### 13.3. Distinguishing DENY from INDETERMINATE

A PDP can return three outcomes:

- **PERMIT/ALLOW:** sufficient evidence and policy permits.
- **DENY:** policy determines the request is forbidden.
- **INDETERMINATE:** cannot evaluate due to missing data, timeout, source error, or unavailable policy.

The PEP must define explicit handling for INDETERMINATE. For sensitive operations, deny or return a temporary failure. Never silently convert INDETERMINATE into ALLOW.

## 14. Checking Permissions at Execution Time and Preventing TOCTOU

Even when an API reads live permissions at the start of a request, privileges or resource state can still change before mutation commits.

Example:

1. 09:10:00.000: PDP confirms user still holds invoice.approve.
2. 09:10:00.050: administrator revokes the permission.
3. 09:10:00.100: API marks invoice APPROVED based on the stale check.

This is a **time-of-check to time-of-use (TOCTOU)** flaw.

For sensitive operations:

- Check permissions close to write time.
- Use transactions or proper synchronization boundaries.
- Check resource version and authorization state version if available.
- Use conditional updates so writes succeed only while state remains valid.
- For multi-step operations, define when permissions must be re-evaluated.
- Audit both execution outcomes and decision inputs.

Example conditional write:

~~~sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :principal_id,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'PENDING'
  AND version = :expected_resource_version;
~~~

This query illustrates verifying tenant, state, and resource version at write time. It does not replace verifying principal permissions; the system must bind authorization decisions to writes under its chosen consistency model.

## 15. Pseudocode: Coordinating JWT, Live Permissions, and Resource Policy

The following example uses the token-ceiling model: scopes and permissions in the JWT bound maximum token capabilities, while live membership, live permissions, and resource policies can narrow further.

~~~text
function authorizeInvoice(request, action):
    verified = validateAccessToken(
        extractBearerToken(request.headers),
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/billing",
        allowedAlgorithms = ["RS256"]
    )
    if verified.failed:
        return UNAUTHENTICATED

    claims = verified.claims
    if not matchesBillingTokenSchema(claims):
        return DENY_INVALID_TOKEN

    principal = resolvePrincipal(claims.iss, claims.sub)
    if principal is null:
        return DENY

    requiredScope = scopeFor(action)
    requiredPermission = permissionFor(action)
    if requiredScope not in parseExactScopes(claims.scope):
        return DENY
    if requiredPermission not in claims.permissions:
        return DENY

    current = authorizationStore.load(
        principal = principal,
        tenant = claims.tenant_id
    )
    if current.unavailable:
        return INDETERMINATE
    if not current.accountActive or not current.membershipActive:
        return DENY
    if claims.authz_version != current.authorizationVersion:
        return REQUIRE_NEW_TOKEN
    if requiredPermission not in current.permissions:
        return DENY

    invoice = invoiceStore.load(
        invoiceId = request.invoiceId,
        tenantId = claims.tenant_id
    )
    if invoice is null:
        return NOT_FOUND

    decision = policy.evaluate(
        principal = principal,
        action = action,
        resource = invoice,
        context = current
    )
    if decision != ALLOW:
        return DENY

    return ALLOW
~~~

This is illustrative pseudocode, not a complete library or implementation protocol. The contract must define which error version mismatch maps to, how long live data may be cached, how policy service errors are handled, and whether writes re-evaluate permissions inside a transaction.

If a system uses JWTs solely for authentication, drop the permission snapshot check and let live sources decide privileges. In that case, never pretend the token enforces a permission ceiling that does not exist in the contract.

## 16. Auditing: Which Data Produced the Decision?

When coordinating multiple sources, audits should explain why a request resulted in ALLOW or DENY.

Illustrative decision record:

~~~json
{
  "decision_id": "dec-5501",
  "issuer": "https://identity.example.test",
  "subject": "user-514",
  "tenant_id": "company-a",
  "audience": "https://api.example.test/billing",
  "action": "invoice.approve",
  "resource_id": "INV-100",
  "token_authorization_version": 12,
  "current_authorization_version": 13,
  "policy_version": "billing-policy-7",
  "decision": "DENY",
  "reason": "AUTHORIZATION_VERSION_MISMATCH"
}
~~~

This is illustrative audit data, not a JWT. Never log raw bearer tokens or refresh tokens. Record only necessary claims and identifiers per data-protection policy.

### 16.1. Fields to Consider

- Verified issuer and subject.
- Client or actor if delegated.
- Audience and token type.
- Tenant context.
- Action and resource ID.
- Token version and current version.
- Policy version.
- Freshness data or source version where needed.
- Decision and reason code.
- Timestamp and service/region making the decision.

### 16.2. Avoid Over-Logging

Audit logs should not become a repository for tokens or unnecessary personal data. Use controlled identifiers, redact sensitive fields, and restrict log access.

## 17. Common Mistakes

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Treating JWT roles as permanently valid | Old tokens keep granting access after roles are removed. | Check live privileges or bound snapshot age. |
| Ignoring token permissions when live data grants more | Privileges exceed the token's original grant. | Define a token-ceiling or identity-only contract. |
| Taking the union of token and live permissions | One source unintentionally expands the other. | Use intersection when both are limits; if dynamic state is sole truth, document it. |
| Using live data without verifying the principal | Another user's privileges get applied mistakenly. | Resolve from verified issuer and subject. |
| Not defining sources of truth | Different APIs return conflicting ALLOW/DENY outcomes. | Assign data owners and semantics for every claim/attribute. |
| Caching ALLOW decisions too long | Revoked permissions stay allowed in APIs. | Define explicit TTLs, invalidation, versions, and SLOs. |
| Caching by user without tenant/action/resource | Decisions from one context bleed into another. | Key caches on all decision-changing attributes. |
| Conflating DENY and INDETERMINATE | Timeouts or missing data get turned into allows. | Define PDP outcomes and PEP error handling. |
| Incomplete version increments | Some permission changes fail to invalidate old tokens. | Enumerate every event that bumps versions. |
| Reading live permissions without checking the resource | Users with general permissions access out-of-scope objects. | Combine resource policies with object-level authorization. |
| Checking permissions too early before writing | TOCTOU allows actions after privileges or states change. | Check close to execution and use conditional writes. |
| Not auditing data/policy versions | Hard to explain why a request was allowed. | Log relevant versions and reason codes. |

## 18. Test Scenarios for Coordinating Tokens and Live Data

Tests must cover consistent, conflicting, failing, and stale states across tokens and live sources.

### 18.1. Token-Ceiling Tests

~~~text
Token has invoice.read
Live store has invoice.read
    -> proceed to resource policy evaluation

Token has invoice.approve
Live store revoked invoice.approve
    -> DENY

Token lacks invoice.delete
Live store newly granted invoice.delete
    -> do not widen old token; require fresh token

Token has invoice.read
Live store has invoice.read and invoice.delete
    -> only invoice.read falls within token ceiling
~~~

### 18.2. Identity-Only Token Tests

~~~text
JWT authenticates identity only
Live permissions include invoice.read
    -> ALLOW if resource policy also permits

JWT authenticates identity only
Live permissions lack invoice.approve
    -> DENY

Valid JWT, yet account currently disabled
    -> DENY per live status policy
~~~

### 18.3. Version and Cache Tests

- Token version equals current version.
- Token version is lower than current version.
- Version events arrive out of order.
- Cache still holds old version after event emission.
- A region disconnects and misses events.
- Positive and negative caches have distinct TTLs.
- Resource ACL changes while policy result cache has not invalidated.

### 18.4. Missing Data and Failure Tests

- Membership service times out.
- Authorization store returns incomplete data.
- Policy version is unsupported by the API.
- Required claims are mistyped or missing.
- Two data sources report conflicting states.
- PDP returns INDETERMINATE.

Verify the API never defaults missing-evidence scenarios to ALLOW.

### 18.5. TOCTOU and Audit Tests

- Permission revoked between check and write.
- Resource transitions state prior to update.
- Owner or tenant changes while request is in flight.
- Audit logs record exact token version, current version, and policy version.
- DENY requests produce zero side effects.

## 19. Design Checklist

Before coordinating JWTs with live authorization data, answer:

1. **Token semantics:** does the token only authenticate identity or also carry scopes/permissions as ceilings?
2. **Claim contract:** do roles, permissions, tenant, and versions have explicit types, scope, and issuers?
3. **Source of truth:** who is authoritative for account, membership, role, permission, resource, and policy?
4. **Combination rule:** do token and live data use intersection, identity-only lookup, or another rule?
5. **Conflicts:** how are tokens broader or narrower than current state handled?
6. **Freshness:** which data must be read live; which data may be cached and how stale can it get?
7. **Versioning:** which events bump authorization/session/tenant/policy versions?
8. **Architecture:** where do PEP, PDP, PIP, and PAP live; which component owns decisions?
9. **Failures:** how are DENY and INDETERMINATE handled when privilege services error?
10. **Resource policy:** are owner, tenant, relationships, and object state checked?
11. **Consistency:** are authorization decisions consistent with write execution time?
12. **Audit:** can decisions be reconstructed from versions and reason codes without logging tokens?
13. **Testing:** have you tested stale claims, new privileges, revoked privileges, caching, event ordering, source errors, and TOCTOU?

## 20. Key Takeaways

- Claims in a JWT are data signed at issuance time; they do not update automatically with live authorization state.
- Live data sources must be tied to the principal from a verified token, never looked up using client-supplied IDs.
- If a token carries permissions as bounds, a conservative pattern takes the intersection of token and live privileges; live data does not expand old tokens.
- If a token carries identity only, live sources can decide privileges, provided the contract states so explicitly.
- Designate sources of truth for account, membership, role, permission, resource, and policy.
- Versions, caches, and event invalidation detect stale state, yet require freshness SLOs and recovery paths.
- When data is insufficient to decide, distinguish DENY from INDETERMINATE; never allow by default.
- Authorization checks must bind to action and resource while remaining sufficiently consistent with execution time.
- Audit logs should record sources, versions, and decision reasons without storing bearer tokens.

**Technical references:** RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); NIST SP 800-162 (Guide to Attribute Based Access Control); NIST SP 800-207 (Zero Trust Architecture); NIST SP 800-53 (Security and Privacy Controls, access control and audit families). These references provide foundations on tokens, attributes, and access control architectures; rules combining claims and live privilege sources must still be defined per application as a testable contract.
