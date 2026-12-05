# Reconciling Permissions

When migrating from JWT access tokens or a legacy authorization mechanism to **OAuth 2.0 opaque access tokens**, the main challenge is not merely swapping the token verifier. The migration team must prove that **principals, clients, tenants, and resources receive the exact right permissions before and after the change**.

Old tokens may contain roles, groups, permissions, scopes, audiences, tenants, and custom claims. New opaque tokens receive a subset of metadata from AS introspection; authority mappings may change; permissions may shift from static claims to policy lookups; revocation may carry latency due to cache/event propagation. Comparing two token strings or two claim lists is not enough to conclude permissions are equivalent.

The lesson **"Reconciling Permissions"** belongs to the **Migration** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. This lesson guides inventorying existing permissions, identifying sources of truth, building a canonical authorization model, comparing old/new decisions, detecting overgrants/undergrants, running shadow evaluations, measuring mismatches, rolling out canaries/cutovers, and executing controlled rollbacks.

**Migration goal:** the same principal, tenant, action, resource, object state, and policy version must produce clearly explainable decisions. If the new system grants broader permissions than the old system without approval, that is a **security mismatch** that must block rollout. If the new system denies valid permissions, that is an availability/product mismatch requiring investigation; never widen permissions merely to make success rates look good.

> **Principle:** Reconcile by **authorization decisions on the exact same request context**, not merely by comparing token claims. The shadow path only observes and never grants permissions. Without a trustworthy opaque token verification result, do not create a principal and do not allow the request.

## 1. Scope and Concepts

### 1.1. What can a migration change?

- Token format: JWT access token to opaque access token.
- Verification: local signature/claim validation to AS introspection per RFC 7662.
- Identity mapping: subject, client, authorized party, and tenant identifiers.
- Authority mapping: legacy roles/permissions to scopes or a permission registry.
- Audience/resource model: legacy audience to resource indicators or AS-specific metadata.
- Authorization point: logic inside the RS to a policy service/PDP or vice versa.
- Revocation: expiry-only/local denylist to AS revocation + introspection/cache/events.
- Caching: cached JWT-derived principal to cached introspection metadata.
- Error handling: invalid signature, expired token, AS unavailable, caller authentication failure.
- Operational ownership: application, IAM/AS, platform, and security teams.

If multiple factors change simultaneously without isolating causes, when a permission mismatch appears it will be hard to tell whether the bug is in issuance, introspection, claim mapping, the policy engine, caching, or business ACLs.

### 1.2. Authentication differs from authorization

| Concept | Question | Example |
|---|---|---|
| Authentication | Was the credential verified and which principal does it represent? | Opaque token active, subject mapped |
| Token validation | Does the token have valid issuer, audience, expiry, token kind, and holder binding? | Audience is Orders API |
| OAuth authorization | Which scopes were granted to the token for the resource? | orders.read |
| Domain authorization | Does the principal have permission for the specific object/tenant? | User can read orders in tenant Alpha |
| Business policy | Is the action valid under business state? | Only an approver can approve |
| Operational availability | Can trusted token state/policy results be obtained? | AS introspection timeout |

An active token does not mean the user can access every endpoint. A token with orders.read also does not automatically grant access to read every order across every tenant.

### 1.3. Reconciliation is not byte-for-byte comparison

For example, the legacy system produces ROLE_ORDER_READER and ROLE_ORDER_EXPORTER. The target system produces SCOPE_orders.read and SCOPE_orders.export. The two lists have different names yet can be equivalent on certain routes.

Conversely, two systems both having ROLE_ADMIN where one enforces tenant ACLs and the other does not are **not equivalent**. Compare **effective permissions** on a normalized context and check object-level rules.

## 2. Identifying Sources of Truth

### 2.1. Listing permission sources

| Source | Data it may contain | Questions to answer |
|---|---|---|
| Legacy JWT claims | roles, groups, permissions, scope | Who issued the claim? Can the claim be stale? |
| Authorization Server | Client grants, scopes, token active state | Is the AS the source of truth for grants? |
| Identity Provider | User groups, account status | Does group membership sync immediately? |
| Permission database | User/client/tenant grants | Who can write? Is there auditing/versioning? |
| Policy Decision Point | ABAC/ReBAC rules | What are policy version and resource attributes? |
| Application database | Owner, tenant, object status | Do ACLs have cache or replica lag? |
| Gateway | Route scopes, client allowlists | Are there rules duplicating/conflicting with the RS? |
| Local config | Role hierarchy, route mappings | Is there drift across services/environments? |

Do not assume every claim in a legacy JWT is an authoritative permission source. Some claims are issuance-time snapshots; some are identity attributes; some are merely UI/application hints.

### 2.2. Separating identity, grants, and policy

**Identity attributes** describe the principal: subject, client, organization, tenant membership, and authentication context.

**Token grants** describe what the AS issued to the token: scope, audience/resource, expiry, token type, authorized party/client.

**Authorization policy** describes access conditions: role hierarchy, tenant isolation, ownership, object state, separation of duties.

Do not lump all three groups into a single authorities list and treat that as the complete verdict.

### 2.3. Source of truth by attribute

| Attribute | Source of truth to confirm | Consumer | Owner |
|---|---|---|---|
| Principal subject | Trusted IdP/AS subject mapping | RS/PDP | Identity/IAM |
| Client identity | AS client registration | RS/AS | IAM |
| Access token active | AS token state via introspection | RS | AS |
| Scope grant | AS authorization grant/token metadata | RS | IAM/product |
| Audience/resource | AS issuance/resource policy | RS | API/IAM |
| Token expiration | AS token metadata | RS/cache | AS |
| Tenant membership | Tenant/identity registry | RS/PDP | Tenant owner |
| Object ownership | Business database | Application/PDP | Domain owner |
| Revocation state | AS authoritative state + trusted deny channel | RS | AS/security |
| Route requirement | API authorization policy | RS/gateway | API owner |
| Role hierarchy | Approved policy registry | PDP/RS | Security/product |

This is a template. The organization must confirm its actual sources of truth rather than copying suggestions as fact.

### 2.4. Never treat legacy claims as the new source without verification

If an old JWT contains isAdmin=true, ask:

- Was the claim issued by the AS or added by an application?
- Was the claim signed by a trusted issuer with the right audience?
- Does the claim reflect a role or just a UI hint?
- When admin role is revoked, does the old claim survive until exp or is there a deny mechanism?
- Does the new opaque token carry the same semantics?
- Is the role tenant/resource-scoped or global?

Never map isAdmin=true to a broad scope simply because the claim name looks high-privilege.

## 3. Inventorying Existing Permissions

### 3.1. Start from routes and business actions

| Service | Route template | Action | Legacy permission | Target permission |
|---|---|---|---|---|
| Orders | GET /orders/{id} | Read order | ROLE_ORDER_READER | orders.read |
| Orders | POST /orders | Create order | ROLE_ORDER_EDITOR | orders.write |
| Orders | POST /orders/{id}/export | Export | ROLE_ORDER_EXPORTER | orders.export |
| Billing | GET /invoices/{id} | Read invoice | ROLE_BILLING_VIEWER | billing.read |
| Billing | POST /refunds | Refund | ROLE_BILLING_ADMIN | billing.refund |
| Admin | POST /users/{id}/disable | Disable user | ROLE_ADMIN | identity.user.disable |

Scope names are examples only. Scopes should be designed around API/resource ownership and least privilege.

### 3.2. Do not miss authorization outside annotations

Check all of these:

- Spring hasRole, hasAuthority, PreAuthorize, and custom authorization managers.
- Gateway route policies.
- Controller/service checks.
- Repository filters by tenant/owner.
- Feature flags and environment-specific grants.
- Batch/export/background job permission checks.
- Admin/support/break-glass paths.
- WebSocket, message consumer, and scheduled job entry points.

Inventorying annotations alone misses domain ACLs and side effects in the service layer.

### 3.3. Inventory needs owners and evidence

Every rule needs a stable rule ID, service/route/action, old/new rule expressions and versions, required scopes, issuer/resource/tenant assumptions, object-level checks, deny behavior/status, owner/approver, tests, and mismatch severity. Never put raw user/token IDs into the inventory; use synthetic identities and stable rule aliases.

### 3.4. Build a controlled baseline

Aggregate metrics and authorized audit data can help establish decision distributions. Never log full principals/claims/raw tokens. When sampling requests, use safe request IDs and data access controls; sanitize PII/credentials.

Baselines must separate user traffic, automation, admin, support, batch, service-to-service, public endpoints, and invalid-token noise.

## 4. Building a Canonical Authorization Model

### 4.1. Normalizing the request context

A decision input can be modeled as:

~~~json
{
  "principal": {
    "kind": "user",
    "subject_ref": "synthetic-user-42",
    "client_ref": "orders-web",
    "tenant_ref": "tenant-alpha"
  },
  "credential": {
    "issuer_alias": "as-primary",
    "resource_alias": "orders-api",
    "active": true,
    "scopes": ["orders.read"],
    "expires_at": "2030-01-01T10:00:00Z",
    "sender_binding": "bearer"
  },
  "request": {
    "action": "orders.read",
    "resource_type": "order",
    "resource_ref": "synthetic-order-17",
    "http_method": "GET",
    "route_template": "/orders/{id}"
  },
  "policy": {
    "version": "orders-policy-v12",
    "tenant_isolation": true
  }
}
~~~

This is an application/PDP-defined canonical model, not an RFC 7662 response. Never treat tenant_ref as trusted if it came solely from a client header.

### 4.2. Decision output

~~~json
{
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "orders-policy-v12",
  "obligations": [],
  "evaluated_at": "2030-01-01T10:00:01Z"
}
~~~

Reason codes should be stable enums containing no raw tokens, PII, or exception messages. ALLOW must depend on all required checks, not scope alone.

### 4.3. Prerequisites before authorization

1. Bearer credential is extracted cleanly.
2. Opaque token is introspected or uses a still-fresh verified cache per policy.
3. active must be Boolean true.
4. Issuer/AS must be a trusted source.
5. Audience/resource must match the RS.
6. Token is not expired per exp/AS contract.
7. Token kind/access-token usage is right.
8. Sender binding DPoP/mTLS is verified if the token is constrained.
9. Principal/tenant context is mapped from trusted sources.
10. Scope/action, domain ACL, and business policy are checked.

If any mandatory prerequisite cannot be verified, the outcome is **deny/fail closed**, never default allow.

### 4.4. Canonical permissions describe action/resource/condition

~~~text
subject class: user
action: orders.refund
resource: invoice
condition: tenant matches AND refund approval policy passes
scope prerequisite: billing.refund
~~~

Roles may be an input to policy, while the effective decision still depends on the resource and conditions.

## 5. Mapping Legacy Claims to Opaque Metadata

| Legacy JWT field | Meaning to confirm | Target source | What must NOT be assumed |
|---|---|---|---|
| sub | Subject identifier | AS introspection sub/identity mapping | IDs always match across issuers |
| client_id | OAuth client | AS introspection/client registry | Client equals user |
| scope | OAuth grants | Introspection scope | Scope grants object access by itself |
| roles | App roles or global roles | Role/policy registry | Every role becomes a scope |
| groups | Directory membership | IdP/group service | Group snapshot is always fresh |
| aud | Intended recipient | Introspection audience/resource | Audience is a role |
| exp | Token expiry | Introspection expiry | Missing exp means infinite |
| tenant_id | Tenant context | Trusted tenant registry/AS contract | Client header can override |
| azp | Authorized party | AS/client registration | Always present in opaque responses |
| jti | Token identifier | AS-managed reference if provided | Raw token is token ID |
| acr/amr | Authentication context/method | AS/IdP metadata contract | Can replace scope |
| custom permissions | App-specific grants | Permission/PDP registry | Automatically equals scope |

Not every JWT field must appear in the introspection response. RFC 7662 defines metadata as optional; RS and AS need an explicit contract for attributes that authorization depends on.

### 5.1. Subject mapping and principal stability

A legacy token with sub=user-123 and an opaque introspection returning sub=as-sub-884 are not necessarily two different users; the AS may use a new subject namespace. Yet never guess equivalence from email/display name.

| Legacy issuer | Legacy subject | Canonical principal ref | Target issuer | Target subject |
|---|---|---|---|---|
| legacy-idp | user-123 | principal-7 | as-primary | as-sub-884 |

Mapping requires uniqueness, lifecycle, merge/deprovision policies, auditing, and access controls. Email can change and should not serve as an immutable primary key unless the identity system guarantees it.

### 5.2. Client credentials differ from user delegation

A client-credentials token may have a subject or client identity depending on the AS. Never map it to a human user role. Canonical principals must distinguish user, client, workload, delegated actor, and token exchange relationships where applicable.

### 5.3. Scopes do not map one-to-one with roles

~~~text
Legacy:
  ROLE_ORDER_MANAGER
  ROLE_ORDER_READER

Target:
  orders.read
  orders.write
  orders.approve
~~~

Do not map ROLE_ORDER_MANAGER to all three scopes if the old role was allowed to approve only in specific tenants or required maker-checker policy. Target roles can still live in the PDP; scopes are only coarse-grained token grants.

### 5.4. Audience is not a permission

A token with audience=orders-api specifies the intended resource recipient per AS contract. It does not indicate whether the token can read, modify, export, or refund. A token with Orders audience and only orders.read scope must not be allowed to POST writes.

### 5.5. Expiration and revocation have new semantics

Legacy JWTs may be accepted until exp if signature/claims are valid; new opaque tokens can be revoked before exp, and the RS sees it via introspection/deny channels/cache policies. Permission parity must account for the **time dimension**: permission valid at T0 may no longer be valid at T1 after revocation/role removal.

## 6. Mapping Matrix and Rule Specification

| Rule ID | Legacy requirement | Target requirement | Conditions | Owner |
|---|---|---|---|---|
| ORD-READ-01 | ROLE_ORDER_READER | orders.read | Tenant match + object ACL | Orders |
| ORD-WRITE-02 | ROLE_ORDER_EDITOR | orders.write | Draft state + tenant match | Orders |
| ORD-EXP-03 | ROLE_ORDER_EXPORTER | orders.export | Export quota + tenant match | Orders |
| BILL-REF-04 | ROLE_BILLING_ADMIN | billing.refund | Approval + separation of duties | Billing |
| IAM-DIS-05 | ROLE_ADMIN | identity.user.disable | Privileged workflow + audit | IAM |

Mappings do not have to be 1:1. One legacy role may expand into multiple granular permissions, or multiple legacy roles may equate to one action once domain conditions apply. Every many-to-many mapping needs a rationale and an approver.

### 6.1. Proposed rule schema

~~~yaml
rule_id: ORD-READ-01
resource_alias: orders-api
route:
  method: GET
  template: /orders/{id}
action: orders.read
required_scopes:
  - orders.read
principal_kinds:
  - user
conditions:
  - token.active == true
  - token.audience contains orders-api
  - token.not_expired == true
  - principal.tenant == resource.tenant
  - principal.can_read(resource)
deny:
  default: true
  reason_codes:
    - INVALID_TOKEN
    - WRONG_AUDIENCE
    - INSUFFICIENT_SCOPE
    - TENANT_MISMATCH
owner: orders-security
version: 12
~~~

This is an illustrative schema for a policy registry, not a standard Spring Security configuration. You must define how contains, tenant comparison, null/missing values, and policy version semantics are evaluated.

### 6.2. Deny-by-default and missing attributes

If target introspection does not return audience while route policy requires audience validation, never drop the check. Update the AS–RS contract or establish another trusted way for the RS to bind resources. Missing tenant/subject/expiry metadata must never default to wildcard.

### 6.3. Permission hierarchy

If role hierarchies exist, convert the hierarchy into an explicit policy graph and check for cycles/overbroad inheritance. orders.manager may include orders.read and orders.write without necessarily including orders.refund. Never automatically inherit every action just from a role name.

### 6.4. Route-level and object-level rules

A route gate like hasAuthority with SCOPE_orders.read only checks coarse scopes. Services/repositories still need to query by trusted tenant and object ACLs. Reconciliation must cover both route-level decisions and data-level filtering to prevent BOLA/IDOR.

## 7. Classifying Mismatches Between Old and New Systems

| Legacy decision | Target decision | Interpretation | Action |
|---|---|---|---|
| ALLOW | ALLOW | Decision parity | Check reason/obligations if needed |
| DENY | DENY | Decision parity | Check whether reason matches |
| ALLOW | DENY | Possible undergrant | Investigate mapping/freshness/source |
| DENY | ALLOW | Possible overgrant | **Security-critical; block rollout** |

### 7.1. Overgrant

Target ALLOW when legacy is DENY can cause privilege escalation:

- Target unions scopes from two tokens.
- Role hierarchy mapping is too broad.
- Target drops a tenant condition.
- Wrong audience is still accepted.
- Revoked token stays in positive cache.
- Custom converter grants ROLE_ADMIN when an attribute is missing.
- Client token is mapped as a user principal.
- PDP falls back to ALLOW on timeout.

A confirmed overgrant on a sensitive route/resource must block rollout and trigger investigation.

### 7.2. Undergrant

Legacy ALLOW yet target DENY can happen because a scope grant was not issued, role mapping is missing, subject mapping is wrong, audience/resource contract is misconfigured, tenant membership has not synced, the new policy version is stricter, a dependency is unavailable, or revocation/account disablement actually occurred.

Undergrants hurt availability/product, yet should never be resolved by granting broad permissions. Determine whether the mismatch is intentional policy tightening or a bug.

### 7.3. Same decision but different obligations

Both engines may return ALLOW while one requires field masking, auditing, step-up authentication, or approval. Decision parity is insufficient if obligations differ. Compare decisions, reason codes, obligations, resource filters, field masks, tenant/row predicates, policy versions, and freshness.

### 7.4. Incomparable (UNKNOWN)

If an evaluator cannot run due to AS timeout, missing policy, missing resource snapshot, or unresolved identity mapping, record UNKNOWN/NOT_EVALUATED—never record a fake DENY or ALLOW. Unknown is not parity. On live requests, the target auth path still fails closed if token state cannot be verified.

### 7.5. Mismatch taxonomy

| Reason code | Example | Severity |
|---|---|---|
| TARGET_OVERGRANT | Target allow, legacy deny | Critical |
| TARGET_UNDERGRANT | Target deny, legacy allow | High/medium by action |
| IDENTITY_MAPPING | Subject/client mapping diverges | High |
| SCOPE_MAPPING | Missing/extra scope | High |
| AUDIENCE_MISMATCH | Resource binding differs | Critical |
| TENANT_ISOLATION | Tenant condition differs | Critical |
| REVOCATION_FRESHNESS | Target uses stale active | Critical |
| POLICY_VERSION_DRIFT | Both evaluators run different policy versions | Medium/high |
| OBLIGATION_MISMATCH | Mask/audit/approval differs | High |
| DEPENDENCY_UNKNOWN | AS/PDP unavailable | Operational |
| DATA_SNAPSHOT_DRIFT | Object state captured at different timestamps | Investigate |
| EXPECTED_POLICY_CHANGE | Approved tightening/loosening | Documented |

Reason codes are organization-defined enums. Never put token/user/object IDs into labels.

## 8. Safe Shadow Evaluation

### 8.1. Use the same immutable request snapshot

Both evaluators need the same canonical principal identity, principal kind, tenant context, action/method/route, resource/object snapshot or version, authentication context, policy versions, and evaluation timestamp/time window within consistency bounds.

If the legacy engine reads DB snapshot T0 while target reads object state T1 after an owner change, the mismatch may be data drift rather than a mapping bug.

### 8.2. Separate token validation parity from policy parity

**Token/identity parity:** Do the legacy JWT principal and target introspection metadata map to the same canonical subject/client/tenant/resource context?

**Authorization parity:** Given that canonical context, do the legacy policy and target policy return the same effective decision/obligations?

Conflating both steps causes subject mapping bugs to be mistaken for scope policy bugs.

### 8.3. Shadow mode observes only

~~~mermaid
flowchart TD
    R["Inbound request"] --> L["Current production auth path"]
    L --> LIVE["Live decision controls request"]
    L --> SNAP["Sanitized immutable decision snapshot"]
    SNAP --> OLD["Legacy evaluator (read-only)"]
    SNAP --> NEW["Target evaluator (read-only)"]
    OLD --> CMP["Decision comparator"]
    NEW --> CMP
    CMP --> MET["Bounded metrics / protected audit"]
    CMP --> AL["Mismatch alert"]
    LIVE --> API["Business operation only if live path allows"]
~~~

The shadow evaluator does not return a principal to the live request, does not mutate the permission DB, executes zero business side effects, calls no admin APIs, and never slows the critical path past budget. It has its own timeouts/circuits/bulkheads. If shadow fails, record NOT_EVALUATED; never affect the live decision. Never capture raw tokens/full claims.

### 8.4. Shadow evaluation does not mean calling two ASs on every request

You can canonicalize principal/context from the live verified path and run policy engines independently. When comparing token semantics, use controlled synthetic fixtures or authorized parallel issuance/test flows. Never send a token to an AS that is not its issuer or fan out raw tokens across multiple ASs to see which accepts it.

### 8.5. Bounded asynchronous evaluation

If every inbound request called both policy engines synchronously, migration could increase latency/AS load. Use bounded asynchronous evaluation, intentional sampling, replay from sanitized audit events, or offline fixtures. If a snapshot lacks sufficient data to evaluate object ACLs, mark unknown instead of guessing.

### 8.6. Sampling must cover risk groups

Stratify samples by route/action sensitivity, principal kind, issuer/resource alias, tenant tier/region, admin/support/break-glass flows, read/write/export/refund/disable actions, token lifecycle states, and cache hit/miss paths. Never sample only read-only routes and assume parity for privileged operations.

## 9. Decision Comparator

### 9.1. Canonical decision types

~~~java
public enum Decision {
    ALLOW,
    DENY,
    UNKNOWN
}

public record AuthorizationDecision(
    Decision decision,
    String reasonCode,
    String policyVersion,
    java.util.Set<String> obligations
) {}

public record ComparisonResult(
    String ruleId,
    String mismatchClass,
    Decision legacyDecision,
    Decision targetDecision,
    boolean securityCritical
) {}
~~~

This is an illustrative application-defined model. Never store raw tokens, principal PII, or object IDs in metric tags.

### 9.2. Simple comparator

~~~java
public final class DecisionComparator {

    public ComparisonResult compare(
            String ruleId,
            AuthorizationDecision legacy,
            AuthorizationDecision target) {

        String mismatch;
        boolean critical = false;

        if (legacy.decision() == Decision.UNKNOWN
                || target.decision() == Decision.UNKNOWN) {
            mismatch = "NOT_COMPARABLE";
        } else if (legacy.decision() == Decision.DENY
                && target.decision() == Decision.ALLOW) {
            mismatch = "TARGET_OVERGRANT";
            critical = true;
        } else if (legacy.decision() == Decision.ALLOW
                && target.decision() == Decision.DENY) {
            mismatch = "TARGET_UNDERGRANT";
        } else if (!legacy.obligations().equals(target.obligations())) {
            mismatch = "OBLIGATION_MISMATCH";
            critical = true;
        } else {
            mismatch = "DECISION_PARITY";
        }

        return new ComparisonResult(
            ruleId, mismatch, legacy.decision(),
            target.decision(), critical
        );
    }
}
~~~

This code illustrates decision diffing only. Production comparators must normalize obligations, policy versions, missing values, resource filters, and data snapshot versions. If both ALLOW with different obligations, do not count it as parity solely because the top-level decision matches.

### 9.3. Do not let the comparator become an authorization engine

The comparator only classifies outputs. It never chooses the "more permissive" output, unions scopes/roles, overrides DENY with ALLOW, turns UNKNOWN into ALLOW, constructs principals, or triggers business side effects. Live requests use only the single designated path for the current migration phase.

### 9.4. Recording mismatch events safely

~~~json
{
  "event": "authorization_migration_mismatch",
  "rule_alias": "ORD-READ-01",
  "resource_alias": "orders-api",
  "issuer_alias": "as-primary",
  "legacy_decision": "ALLOW",
  "target_decision": "DENY",
  "mismatch_class": "TARGET_UNDERGRANT",
  "legacy_policy_version": "legacy-v8",
  "target_policy_version": "orders-v12",
  "snapshot_consistent": true,
  "trace_id": "synthetic-trace-17"
}
~~~

This is a synthetic event. Use bounded aliases and reason codes. If drill-down to specific subjects/objects is needed, store in a protected audit store with access controls, retention, and privacy review; never put identifiers into Prometheus labels.

## 10. Out-of-Sync Data and Time-Dependent Permissions

### 10.1. Identity group sync lag

If the IdP removes a user from a group while the permission DB/legacy JWT claims have not yet updated, legacy may still ALLOW while target DENYs. Record source timestamps/versions and distinguish approved tightening, sync lag, stale token claims, and identity mapping bugs. Never "fix parity" by keeping stale permissions indefinitely.

### 10.2. Token expiry and cache freshness

Legacy JWTs may stay valid until exp; opaque tokens can be revoked earlier. Target positive caches need TTLs bounded by expiry and revocation policy. Never compare legacy snapshot T0 against target state T1 while ignoring timestamps.

### 10.3. Revocation during shadow evaluation

If a token is revoked between live authentication and asynchronous shadow evaluation, the comparator must record evaluation time and state version. A later shadow active:false must not cancel a business request already allowed by the live path, unless live policy explicitly rechecks state before side effects. Shadow has no control over live requests.

### 10.4. Object ownership changes

If an order changes tenant/owner while shadow evaluation runs, use snapshots/versions or transactional reads. Do not treat differences as token permission drift when the two engines observed two different object states.

### 10.5. Clock skew

exp and cache TTL depend on clocks. Synchronize clocks, enforce an approved skew allowance, and record timestamp sources. Never widen skew windows arbitrarily just to reduce expired-token rejections.

## 11. Handling Mismatches by Severity

### 11.1. Critical: target overgrant

Examples: legacy DENY/target ALLOW; wrong audience accepted; tenant Alpha reads Beta's object; revoked token still cached active; client credential mapped to admin user; missing policy attribute defaults ALLOW; target scope mapping broader than AS grant.

Actions:

1. Halt canary/cutover for the affected rule/service.
2. Keep the current safe live path.
3. Preserve sanitized evidence and policy versions.
4. Identify root cause in identity, token metadata, mapper, PDP, cache, or domain ACL.
5. Add regression tests for the negative case.
6. Re-run shadow/controlled tests before resuming.

### 11.2. High: privileged undergrant

Legacy ALLOW, target DENY for admin/support/refund/disable/export can cause business outages. Investigate source of truth, identity mapping, and approval workflows. Never grant wildcard scopes to bypass it.

### 11.3. Medium: ordinary undergrant

May stem from unissued scopes, missing route mappings, or stricter migration policy. Assign an owner/action to fix, without changing live grants before approval.

### 11.4. Expected mismatch

Approved policy tightening (e.g., dropping global roles, requiring tenant match) needs a change/approval reference, expected mismatch classification, effective date, affected routes/principals, communication, and separate metrics. Never mix expected mismatches with accidental regressions.

### 11.5. Unknown/not evaluated

If AS/PDP times out or a snapshot is missing, record UNKNOWN. Never count it as parity, and never exclude unknowns from reports without disclosing them. High unknown rates render shadow results untrustworthy for cutover decisions.

## 12. Metrics for Permission Reconciliation

### 12.1. Core counters

| Suggested metric | Type | Purpose |
|---|---|---|
| authz_migration_evaluations_total | Counter | Comparison attempts |
| authz_migration_parity_total | Counter | Same decision/obligations |
| authz_migration_mismatch_total | Counter | Mismatches by class |
| authz_migration_overgrant_total | Counter | Target ALLOW, legacy DENY |
| authz_migration_undergrant_total | Counter | Target DENY, legacy ALLOW |
| authz_migration_unknown_total | Counter | Incomparable |
| authz_migration_shadow_errors_total | Counter | Shadow evaluator failures |
| authz_migration_snapshot_drift_total | Counter | Incompatible input snapshots |
| authz_migration_obligation_mismatch_total | Counter | Differing obligations |
| authz_migration_target_dependency_unknown_total | Counter | AS/PDP unavailable |
| authz_migration_live_denials_total | Counter | Live path denials, separate |

This is a suggested metric schema, not built-in Spring Security metrics. Each metric needs an event definition, denominator, owner, and bounded labels.

### 12.2. Safe labels

Use service_alias, resource_alias, route_template, rule_alias, issuer_alias, region, mismatch_class, decision, and policy_version_alias if their value sets are bounded. Never use raw subjects, emails, tokens, token fingerprints, order IDs, raw tenant IDs, or exception messages.

### 12.3. Parity rate

\[
Parity =
\frac{N_{\mathrm{same\ decision\ and\ obligations}}}
{N_{\mathrm{comparable\ evaluations}}}.
\]

Comparable excludes evaluations with incompatible input snapshots/versions or one path UNKNOWN; however, report the unknown ratio separately so parity does not look artificially high.

### 12.4. Overgrant rate

\[
OvergrantRate =
\frac{N_{\mathrm{legacy\ DENY,\ target\ ALLOW}}}
{N_{\mathrm{comparable\ evaluations}}}.
\]

For high-risk rules, the target is **zero unexplained overgrants**; never treat a low rate as automatic acceptance.

### 12.5. Unknown rate

\[
UnknownRate =
\frac{N_{\mathrm{unknown\ evaluations}}}
{N_{\mathrm{all\ scheduled\ evaluations}}}.
\]

If the shadow evaluator times out 30% of the time while the remaining 70% shows 99% parity, the evidence is insufficient to conclude migration is safe.

### 12.6. Illustrative PromQL

~~~promql
sum by (resource_alias, mismatch_class) (
  rate(authz_migration_mismatch_total[15m])
)
~~~

~~~promql
sum by (resource_alias, rule_alias) (
  rate(authz_migration_overgrant_total[5m])
)
~~~

~~~promql
sum(rate(authz_migration_unknown_total[15m]))
/
clamp_min(sum(rate(authz_migration_evaluations_total[15m])), 1)
~~~

Queries assume metrics are instrumented and names/labels are exported accurately. Never put raw identifiers into labels.

### 12.7. Alerting

- **Critical:** any target overgrant on a high-risk rule.
- **High:** audience/tenant/revocation mismatches; unknown rate exceeding threshold in canary.
- **High:** shadow evaluator potentially impacting the live path or causing side effects.
- **Medium:** undergrants rising by route/scope.
- **Medium:** identity/policy version drift.
- **Info:** approved expected policy tightening.

Alert thresholds should account for traffic, severity, and false-positive tests. Never suppress overgrants due to low traffic.

## 13. Migration Phases and Cutover Criteria

### Phase 0 — Discovery
- Inventory routes, actions, roles, scopes, claims, tenant/object policies.
- Identify issuer/client/resource ownership.
- Lock down source of truth for each attribute.
- Record policy versions and owners.
- Identify high-risk routes.
- Build synthetic test fixtures.

**Exit:** zero protected routes lack an owner/permission specification.

### Phase 1 — Contract design
- Define the AS introspection metadata contract.
- Finalize subject/client/tenant mapping.
- Finalize scope names and audience/resource semantics.
- Finalize expiration, revocation, and cache freshness.
- Finalize error semantics and fail-closed mapping.
- Finalize Spring authorities conversion.
- Document the canonical decision schema.

**Exit:** IAM, API owner, security, and AS owner sign off on the contract.

### Phase 2 — Offline reconciliation

Use fixtures/sanitized audit snapshots to evaluate old/new policies. Cover allow/deny, role hierarchies, tenants, object ACLs, missing attributes, expiry/revocation, service clients, and privileged actions.

**Exit:** zero unexplained overgrants; undergrants/expected changes have owners; unknown rate is low enough and explained.

### Phase 3 — Shadow mode

Legacy path continues deciding live requests. Target opaque path introspects/evaluates read-only and logs mismatch events safely. Enforce timeouts/bulkheads so shadow cannot affect production.

**Exit:** parity per risk tier meets threshold; zero unexplained high-risk overgrants; revoke/tenant/audience probes pass; telemetry privacy passes.

### Phase 4 — Canary live

Shift one approved service/route/tenant tier or traffic percentage to the target path. Feature flags must have owners, audits, and rollback. Only the target decision governs live requests per explicit rule; never union allows across old/new.

**Exit:** latency, 401/403, dependency unknown, parity, revocation freshness, and business outcomes all meet SLO.

### Phase 5 — Progressive rollout

Increase gradually by risk tier, not solely by traffic percentage. Admin/refund/disable routes need stricter criteria. Keep synthetic probes and comparison metrics running throughout rollout.

**Exit:** all in-scope routes/clients have migrated; old path is no longer used for production decisions per inventory.

### Phase 6 — Retire legacy

- End legacy issuance/acceptance per plan.
- Wait for token overlap window/expiry or revoke per contract.
- Remove legacy code/config after approval.
- Retain audit evidence and rollback artifacts per retention.
- Update runbooks, ownership, and support.
- Verify no gateways/services/jobs still send legacy tokens.

**Exit:** zero legacy traffic outside approved exceptions; old signing keys/client secrets retired under separate procedures.

## 14. Dual-Run and Dual-Acceptance

### 14.1. Shadow evaluation is not dual authorization

Shadow only generates decision comparisons. It never replaces the live decision and never grants permissions.

### 14.2. Dual-acceptance during overlap

An RS may temporarily accept legacy JWTs and opaque tokens during the migration window. Require:

- Distinguish token types/issuers via trusted config and explicit validation paths.
- Never rely on prefix/length to decide trust.
- Each token passes through the right validator.
- Same canonical authorization policy after authentication.
- Time-bound dual-acceptance.
- Separate metrics for legacy vs opaque paths.
- Never union authorities if both credentials appear together.
- Reject ambiguous/multiple-credential cases per contract.
- Clear expiry/retirement plan.

### 14.3. Never use two tokens to form combined permissions

~~~text
legacy JWT: orders.read
opaque token: orders.write
combined authorities: orders.read + orders.write
~~~

A request should only be authorized from the **selected and verified credential** per protocol. Never sum permissions from two different tokens without an explicit token-exchange/delegation model.

### 14.4. Issuer routing

If a service temporarily supports multiple issuers, issuer→validator mapping must be trusted static/managed configuration. Never parse opaque tokens or fan out tokens to all issuers looking for an active result. One issuer returning inactive does not permit trying the token at another issuer.

### 14.5. Client migration

Clients need to know when they receive opaque tokens, which resource/audience is issued, which scopes to request, and refresh/re-auth behavior. Never send refresh tokens to the RS. On 401/403/503, clients must follow proper semantics, avoiding refresh storms or non-idempotent write retries.

## 15. Spring Security Target Resource Server

### 15.1. Servlet configuration sketch

~~~java
@Configuration
@EnableMethodSecurity
public class ResourceServerSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {}))
            .build();
    }
}
~~~

This is a configuration sketch. Introspection URI/client auth must be configured for your Spring Boot/Security version. Audience/issuer validation and tenant/object ACLs do not arise automatically from hasAuthority checks; they must be designed/tested separately. Disable CSRF only if the threat model is an appropriate stateless Bearer-header API; cookie/BFF flows require CSRF assessment.

### 15.2. Authority conversion

Spring typically maps scopes to SCOPE_... authorities depending on the introspector/config. If a custom converter is needed, build authorities only from verified metadata and approved contracts. Never synthesize ROLE_ADMIN when attributes are missing, never union scopes across credentials, and never interchange user/client principals.

### 15.3. Audience validator

If the AS introspection contract provides aud, validate the exact resource alias. Never assume the framework validates every audience against business policy by default. Test valid audience, wrong audience, missing audience when mandatory, and multi-audience allowlists.

### 15.4. Method security and domain ACLs

PreAuthorize/hasAuthority can gate scopes; services still need object/tenant checks. Never collapse all ACLs into one global scope.

### 15.5. WebFlux

The target reactive path uses ReactiveOpaqueTokenIntrospector; ensure proper cancellation, timeouts, cache freshness, and error mapping. Never block on the event loop. Shadow evaluation must be bounded and never block live authentication.

## 16. Cache/Revocation Parity

### 16.1. Cache policy is part of authorization behavior

Legacy JWT signature validation may not know a token was revoked before exp unless legacy has a denylist/introspection. Target opaque tokens can see revocations earlier, yet positive caching/event lag can create stale acceptance.

Compare token state sources, cache TTL/absolute expiry, last successful introspection, deny marker versions/generations, event consumer lag, revocation commit/probe timestamps, and per-region stable deny results.

### 16.2. Deny-wins

If the AS revokes a token while an active:true introspection is in flight, the late response must not overwrite the deny marker. Simple cache eviction may be insufficient; use conditional writes/generation fencing suited to the architecture.

### 16.3. Do not treat legacy ALLOW as something target must keep forever

If a legacy JWT held a stale role while target opaque introspection accurately reflects revocation/account disablement, target DENY can be an approved **security improvement**. Record expected tightening, effective date, and owner. Never force target ALLOW merely for 100% parity.

### 16.4. Do not treat target DENY as automatically safe

A broken mapper denying every token still fails closed, yet migration is incomplete on availability. Measure undergrants and client impact; fix the right source/mapping rather than loosening permissions globally.

## 17. Test Strategy

### 17.1. Test dimensions

- Principal kinds: user, client, workload, delegated actor.
- Token state: active, inactive, expired, revoked, unknown.
- Issuer: expected, untrusted, missing.
- Audience: valid, wrong, multiple, missing.
- Scope: exact, subset, missing, extra, malformed.
- Tenant: same, cross-tenant, absent, changed.
- Object ACL: owner, non-owner, shared, deleted, transferred.
- Policy: same version, drift, approved tightening.
- Cache: fresh, expired, stale, deny marker, unavailable.
- Dependencies: AS 401/403, 429, 5xx, timeout, malformed response.
- Sender binding: bearer, DPoP valid/replay, mTLS match/mismatch.
- Runtime: Servlet, WebFlux, gateway, async jobs.

### 17.2. Mandatory negative tests

- Wrong audience must never ALLOW.
- Missing scope must never ALLOW.
- Cross-tenant objects must never ALLOW.
- Revoked tokens must never ALLOW past the security bound.
- AS timeouts must never turn into principals.
- Unknown policy results must never default ALLOW.
- Missing exp must never create an infinite cache TTL.
- Client tokens must never map to admin users.
- Legacy and target authorities must never union.
- Shadow paths must never cause side effects.

### 17.3. Regression tests through the security filter chain

Use synthetic tokens and a real mock AS HTTP endpoint. Spring Security Test opaqueToken() can test authorization with a mock principal, yet does not prove RFC 7662 requests, RS client authentication, caching, timeouts, or revocation propagation.

## 18. Test Matrix — 100 Cases

| ID | Scenario | Expected result |
|---|---|---|
| 001 | Legacy reader role maps to orders.read | Decision parity if conditions match |
| 002 | Legacy manager role maps to granular scopes | Mapping approved/tested per action |
| 003 | isAdmin claim lacks source evidence | Do not auto-map admin |
| 004 | Legacy sub namespace differs from AS | Clear canonical identity mapping |
| 005 | Email changes while subject stays stable | Principal identity unchanged |
| 006 | Client credentials token | Principal kind is client/workload |
| 007 | User delegated token | Actor/subject semantics preserved |
| 008 | Token active with valid aud/scope | Token validation passes |
| 009 | Inactive token | Invalid token deny |
| 010 | AS timeout | UNKNOWN/fail closed, not inactive |
| 011 | AS caller HTTP 401 | Integration error, not user invalid |
| 012 | AS caller HTTP 403 | Caller permission error |
| 013 | AS HTTP 429 | Bounded retry/fail closed |
| 014 | AS HTTP 503 | Dependency unknown |
| 015 | Malformed introspection JSON | Protocol error, no principal |
| 016 | active is string true | Schema reject |
| 017 | Missing active | Schema reject |
| 018 | Missing exp when contract requires | Deny/no cache per policy |
| 019 | Expired exp | Deny |
| 020 | Clock skew within allowance | Clear boundary behavior |
| 021 | Clock skew beyond allowance | Deny |
| 022 | Valid audience | Pass audience check |
| 023 | Wrong audience | Deny |
| 024 | Missing audience when required | Deny |
| 025 | Multi-audience | Apply explicit allowlist |
| 026 | Exact scope match | Allow scope stage |
| 027 | Subset scope missing write | 403 insufficient_scope |
| 028 | Extra unrequested scope | Opens no extra route permissions |
| 029 | Malformed scope delimiter | Reject/normalize per contract |
| 030 | Scope string case variation | Explicit case policy |
| 031 | Role hierarchy cycle | Policy validation fails |
| 032 | Manager role lacks refund | Refund denied |
| 033 | Tenant Alpha views Alpha object | Allow if ACL passes |
| 034 | Tenant Alpha views Beta object | Deny |
| 035 | Client modifies X-Tenant-Id | Does not alter trusted tenant |
| 036 | Tenant membership removed | Target denies per source freshness |
| 037 | Object owner changed | Snapshot/version drift handled |
| 038 | Object deleted | Domain policy deny/not found |
| 039 | Object shared with user | ACL rule explicitly applies |
| 040 | Read scope calls export | Deny if export scope is separate |
| 041 | Export scope lacks quota | Business policy deny |
| 042 | Refund requires separation of duties | Enforce approval condition |
| 043 | Admin disables user | Privileged workflow + audit |
| 044 | Break-glass principal | Explicit bounded policy |
| 045 | Legacy ALLOW, target DENY due to approved tightening | Documented expected mismatch |
| 046 | Legacy DENY, target ALLOW | Critical overgrant |
| 047 | Both ALLOW, obligations differ | Obligation mismatch |
| 048 | Both DENY, reasons differ | Review reason semantics |
| 049 | One evaluator UNKNOWN | Not comparable |
| 050 | Shadow PDP timeout | Live path unchanged |
| 051 | Shadow evaluator attempts DB mutation | Side-effect test fails |
| 052 | Shadow path adds request latency | Async/bulkhead regression |
| 053 | Shadow path logs raw token | Privacy test fails |
| 054 | Shadow result overrides live DENY | Critical architecture test fails |
| 055 | Canonical snapshots use different policy versions | Mark drift/not comparable |
| 056 | Resource snapshot changes during comparison | Snapshot drift |
| 057 | Legacy and target principals map different users | Identity mismatch |
| 058 | Client token maps to ROLE_ADMIN | Critical overgrant |
| 059 | Two tokens' scopes are unioned | Critical overgrant |
| 060 | Issuer routing inferred from token prefix | Reject untrusted routing |
| 061 | Untrusted issuer token | Deny |
| 062 | Audience validation skipped post-migration | Critical regression |
| 063 | Revoked token remains cached active | Critical stale allow |
| 064 | Late active response after revoke | Deny-wins fence |
| 065 | Revocation event consumer lag | Cache degraded/fail closed |
| 066 | Redis deny lookup unavailable | No stale allow |
| 067 | Positive TTL exceeds exp | Security regression |
| 068 | Missing exp gets infinite TTL | Security regression |
| 069 | Cache hit refreshes absolute TTL | Sliding TTL regression |
| 070 | AS timeout negative-cached as inactive | Regression: no negative cache |
| 071 | Legacy JWT unexpired while target AS revoked | Approved tightening/deny |
| 072 | Token near expiry | TTL bounded and accurate |
| 073 | Valid DPoP proof | Holder binding passes |
| 074 | DPoP replay | Deny |
| 075 | mTLS cert matches token binding | Binding passes |
| 076 | mTLS cert mismatch | Deny |
| 077 | Servlet filter chain uses target opaque introspector | End-to-end integration passes |
| 078 | WebFlux reactive introspector timeout | Fail closed/cancel cleanly |
| 079 | Spring mock principal only | Not accepted as introspection integration evidence |
| 080 | Gateway still authorizes legacy role | Investigate gateway/RS policy parity |
| 081 | Batch export checks ACL per object | No BOLA |
| 082 | Background job uses expired user token | Explicit delegation/job policy |
| 083 | Dual-acceptance legacy and opaque | Explicit validator selection |
| 084 | Both legacy and opaque credentials present | Reject ambiguity/apply explicit contract |
| 085 | Authorities unioned from two tokens | Critical failure |
| 086 | Old token format past overlap window | Reject |
| 087 | Rollback code receives opaque-only token | Compatibility plan verified |
| 088 | Rollback uses stale JWT after revoke | No insecure rollback |
| 089 | Canary target undergrant spike | Pause/owner investigation |
| 090 | Canary overgrant detected | Stop immediately |
| 091 | Shadow sample excludes admin routes | Coverage gap reported |
| 092 | High shadow unknown rate | No cutover decision |
| 093 | Undocumented expected tightening | Governance failure |
| 094 | Policy version mismatch | Not comparable or explicit migration |
| 095 | Missing source-of-truth owner | Inventory blocker |
| 096 | sub mapping collision | Block rollout |
| 097 | Stale tenant registry | Dependency/identity freshness failure |
| 098 | AS metadata includes unexpected field | Ignore unless contract permits |
| 099 | Scope mapper grants wildcard on empty list | Critical failure |
| 100 | End-to-end cutover + revoke + rollback drill | No overgrant, no fail open, recovery proven |

## 19. Lab Exercise: Reconciling Permissions Before Cutover

1. Select Orders API in staging with legacy JWT policy and target opaque AS. Identify API owner, IAM/AS owner, and security approver.
2. Inventory route templates, methods, actions, legacy roles, target scopes, tenant/object ACLs, and owners.
3. Identify sources of truth for subject, client, scope, audience, tenant membership, object ownership, and revocation state.
4. Build canonical principal mappings with synthetic identities; check user/client/workload/delegated actors.
5. Write a mapping matrix; every many-to-many mapping needs a rationale and approver.
6. Define the canonical decision schema including principal kind, action, resource, tenant, scopes, audience, expiry, policy version, and obligations.
7. Build fixtures for read/write/export/refund, wrong audience, missing scope, cross-tenant, object ownership, and revoked tokens.
8. Run offline comparisons on identical canonical snapshots; classify parity/overgrant/undergrant/unknown/obligation mismatch.
9. Fix known overgrants before shadow; add regression fixtures.
10. Enable read-only shadow; legacy continues deciding live requests.
11. Measure mismatches by risk tier; separate admin/write/refund/disable from read-only.
12. Test revoking synthetic tokens, deny markers, late active responses, and stable denials across all regions.
13. Canary one approved route/tier; use only a single live authorization path.
14. Verify clients handle 401/403/503 semantics cleanly without refresh/retry loops; write retries use idempotency.
15. Rehearse rollback via feature flags without disabling validation or reusing stale credentials.
16. Retire legacy only when inventory, traffic, client coverage, revocation, audits, and owners confirm.
17. Archive mapping versions, policy approvals, test results, metrics, cutover/rollback IDs, and owner sign-offs; never store raw tokens.

## 20. Runbook When a Permission Mismatch Appears

### 20.1. Target ALLOW, legacy DENY

1. Pause rollout for the affected rule/service/tenant tier.
2. Confirm whether both evaluated identical request snapshots/policy versions.
3. Check issuer/audience/resource bindings.
4. Check scope/role unioning and principal kinds.
5. Check tenant/object ACLs and missing-attribute defaults.
6. Check cache/revocation freshness.
7. Check shadow/live path boundaries.
8. Add a negative regression test.
9. Resume only after security review and controlled replay.

### 20.2. Target DENY, legacy ALLOW

1. Determine whether the mismatch is expected tightening or accidental.
2. Check subject/client mapping.
3. Check AS grant/scope metadata and authority converters.
4. Check audience/tenant contracts.
5. Check group/permission sync lag.
6. Check route policy versions.
7. Check expiry/revocation state.
8. Assign an owner for each rule and expected correction.
9. Never add wildcard/admin scopes as a quick fix.

### 20.3. UNKNOWN or target dependency failure

- Check AS caller credentials, endpoints, DNS/TLS, pools, and timeouts.
- Check PDP/permission store/tenant registry availability.
- Never turn UNKNOWN into ALLOW.
- Never count UNKNOWN as parity.
- In the live target path, fail closed.
- Shadow failures must never affect the live legacy path.

### 20.4. Mismatch appears in only one region

Check deployment versions, policy versions, AS replica consistency, cache namespaces, event lag, clock skew, and tenant routing. Do not expand rollout to other regions until root cause is clear.

## 21. Rollback and Compatibility

### 21.1. Rollback conditions

- Overgrant security mismatch.
- Target AS/RS dependency fails availability SLO.
- Revocation propagation breaches security bounds.
- Identity/tenant mapping collision.
- Authority converter grants wrong permissions.
- Shadow instrumentation causes side effects or latency.
- Client incompatibility affects protected APIs.

### 21.2. Safe rollback

1. Stop increasing canary/traffic.
2. Re-select the live validator via approved feature flags/routes.
3. Preserve issuer/audience/scope validation on the legacy path.
4. Never accept opaque tokens with the legacy JWT decoder.
5. Never let the legacy JWT path skip existing revocation policies.
6. Assess tokens issued on the target path and the overlap window.
7. If needed, coordinate with AS to revoke tokens/grants per policy.
8. Keep audits/metrics running and check for zero stale allows.
9. Confirm business side effects did not duplicate due to client retries.
10. Plan migration retry after corrective actions.

### 21.3. Never roll back by accepting every token

~~~text
if introspection unavailable:
    accept token using unverified claims
~~~

~~~text
if old validator rejects opaque token:
    skip authentication for migration traffic
~~~

Correct: every route/token type must have a matching validator, and without a trusted validator, deny/fail closed.

### 21.4. Token overlap window

Legacy tokens may remain alive until exp; opaque tokens can be revoked sooner. Define issuance cutoff, acceptance cutoff, max legacy token lifetime, clock skew allowance, refresh behavior, revocation handling, client upgrade timeline, emergency revoke procedure, and rollback compatibility window.

Never extend legacy acceptance indefinitely merely because one client has not migrated.

## 22. Governance and Ownership

| Item | Accountable owner | Consulted |
|---|---|---|
| AS introspection contract | IAM/AS owner | Security, RS teams |
| Scope/resource taxonomy | API/product owner | IAM, security |
| Subject/client mapping | Identity owner | Application teams |
| Tenant membership | Tenant/platform owner | Security |
| Domain/object ACL | Business service owner | Security/product |
| Legacy-to-target mapping | Migration owner | All affected owners |
| Shadow evaluator | RS/platform owner | SRE/security |
| Overgrant sign-off | Security owner | Product/API owner |
| Cutover/rollback | Incident/change owner | SRE, IAM, application |
| Legacy retirement | Migration owner | Client owners, IAM |

Every mapping rule requires an accountable owner and test evidence. Never accept an inferred mapping if it alters privileged permissions.

## 23. Production Checklist

### Discovery and source of truth

- [ ] All protected routes/actions are inventoried.
- [ ] Controllers, services, gateways, repositories, jobs, and event consumers are checked.
- [ ] Every rule has an owner, version, and approver.
- [ ] Sources of truth for subject/client/scope/audience/tenant/object/revocation are clear.
- [ ] Legacy claims are classified into identity/grant/policy.
- [ ] No UI hints or untrusted claims are used as authority.
- [ ] Principal kinds user/client/workload/delegated are distinguished.

### Mapping and canonical model

- [ ] Legacy role/scope mappings have rationales.
- [ ] Audience is separated from permission.
- [ ] Scope does not replace object ACLs.
- [ ] Tenant isolation is explicitly defined.
- [ ] Missing attributes default to deny when required.
- [ ] Role hierarchies have no cycles/overbroad inheritance.
- [ ] Policy obligations/field masks/audits are compared.
- [ ] Subject mapping collisions are tested.
- [ ] Token expiration/revocation are factored into the decision model.
- [ ] DPoP/mTLS sender binding is preserved.

### Shadow evaluation and telemetry

- [ ] Same-input snapshots have versions/timestamps.
- [ ] Identity parity is separated from policy parity.
- [ ] Shadow path is read-only/side-effect-free.
- [ ] Shadow does not decide live requests.
- [ ] Async evaluation has timeouts/bulkheads.
- [ ] Unknowns are measured separately, never treated as parity.
- [ ] Overgrants/undergrants/obligation mismatches have reason codes.
- [ ] Labels are bounded, with zero tokens/PII/object IDs.
- [ ] Sampling covers privileged routes and tenants.
- [ ] Data snapshot drift is classified.

### Security and cutover

- [ ] Zero unexplained overgrants on high-risk rules.
- [ ] Audience/wrong issuer/cross-tenant negative tests pass.
- [ ] Revocation stable-deny probes pass.
- [ ] Cache TTL never exceeds exp and deny-wins works.
- [ ] AS timeouts/PDP unavailable fail closed.
- [ ] Canary proceeds by risk tier with a rollback owner.
- [ ] Dual-acceptance has explicit validator selection.
- [ ] Authorities are never unioned across tokens.
- [ ] Client status/retry behavior is tested.
- [ ] Legacy retirement has a cutoff/overlap plan.

### Recovery and governance

- [ ] Rollback never disables authentication.
- [ ] Target-only tokens have compatibility/revocation plans.
- [ ] Change/approval references are recorded.
- [ ] Incident runbooks and on-call owners are updated.
- [ ] Post-cutover metrics monitor overgrant/undergrant/unknown.
- [ ] Regression suite runs through real Spring filter chains.
- [ ] No raw tokens/secrets are stored in evidence.
- [ ] Security/API/IAM owners sign off before retiring legacy.

## 24. Conclusion

**Reconciling permissions** when migrating to opaque access tokens means proving that **authorization behavior** is preserved or altered intentionally. The AS returning active:true only verifies token state per introspection; the RS must still validate issuer, audience, expiry, scope, tenant, sender binding, and domain/object policies.

A trustworthy migration requires clear sources of truth, a complete permission inventory, a canonical decision model, same-input comparisons, read-only shadow evaluation, a mismatch taxonomy, bounded telemetry, synthetic revocation tests, and staged cutover/rollback. **Target ALLOW when legacy is DENY is an overgrant to block; target DENY when legacy is ALLOW must be classified as expected tightening or undergrant; UNKNOWN is not parity and must never default ALLOW.**

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** clients, access tokens, scopes, and grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer error semantics, invalid_token, insufficient_scope.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and optional token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated token issuance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay defense.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security hardening.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection, principals, and authorities.
- **Spring Security Reference — Method Security:** method authorization and authorization managers.
- **Spring Security Test Reference — MockMvc/WebTestClient and opaqueToken():** mock authentication vs real introspection integration.
- **Open Policy Agent Documentation — Policy Evaluation and Testing:** policy decision and test patterns.
- **OWASP API Security Top 10:** broken object-level authorization, broken authentication, and privilege escalation.
- **OWASP Authorization Cheat Sheet:** deny-by-default, least privilege, and authorization checks.
- **OWASP Logging Cheat Sheet:** protecting credentials and personal data in audit/telemetry.
- **OWASP Secrets Management Cheat Sheet:** securing AS client credentials and key rotation.
