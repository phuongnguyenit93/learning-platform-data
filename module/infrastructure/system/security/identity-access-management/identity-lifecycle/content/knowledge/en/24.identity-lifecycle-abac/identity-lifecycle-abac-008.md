# Attribute Freshness in ABAC: Attribute Currency and Access Decisions

> **Chapter:** ABAC  
> **Lesson:** Attribute freshness  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management in IAM following **Joiner–Mover–Leaver (JML)**, from verification and provisioning to role changes, reviews, and revocation; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing** to curb residual access.

## 1. Why Does Attribute Freshness Matter?

Employee An belongs to Accounting in Hanoi and is permitted to read financial reports for that branch. At 09:00, HR confirms An has **transferred to Operations in Da Nang**. However, at 09:10 the API still lets An view Hanoi reports because the authorization service uses attributes `department=finance`, `region=HN` cached at 08:30.

This scenario is not necessarily an authentication failure: An is still a valid employee and the SSO session may be completely legitimate. It is a failure of **effective timing and freshness of authorization data**.

**Attribute freshness** is the degree to which an attribute value used for a decision **reflects the authoritative source state closely enough to decision time**, per the resource's risk and policy requirements. In ABAC, freshness must be evaluated for:

- **Subject attributes:** employee status, department, role-related attributes, groups, partner status, service principal state.
- **Resource attributes:** owner, tenant, classification, sensitivity, invoice state, ACL/labels.
- **Environment/context attributes:** device posture, session, risk, location/context, time.
- **Policy and entitlement data:** rule versions, grants, exceptions, SoD, access review outcomes.

A value can be **accurate when recorded** yet **too stale when access is granted**.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Explain how freshness differs from token validity, value correctness, provenance, and data completeness.
2. Distinguish `effectiveAt`, `sourceChangedAt`, `observedAt`, `lastVerifiedAt`, `cachedAt`, and `decisionAt`.
3. Design freshness policies based on **action/resource risk**, rather than one TTL for all permission types.
4. Detect stale attributes across **PEP–PDP–PIP** architectures, IdP, SSO, SCIM, caches, and access tokens.
5. Integrate Joiner–Mover–Leaver, reconciliation, and revocation to shorten old-permission retention windows.
6. Handle failing attribute sources, missing data, or out-of-order arrivals safely.
7. Measure, test, and audit evidence of authorization decision freshness.

## 2. Where Does Attribute Freshness Sit in ABAC?

**ABAC (Attribute-Based Access Control)** makes decisions based on subject, resource, action, and environment attributes combined with policies. Example:

~~~text
PERMIT when:
    subject.employmentStatus == ACTIVE
    AND subject.department == resource.owningDepartment
    AND subject.tenantId == resource.tenantId
    AND action == "document.read"
    AND resource.classification IN subject.allowedClassifications
~~~

This rule is incomplete if `subject.department` refreshes once daily while staff transfer departments mid-day. ABAC must additionally answer:

**“When was this value verified, and does it still meet the freshness required for this request?”**

A conceptual representation:

~~~text
Decision = Evaluate(
    TrustedSubjectAttributes,
    TrustedResourceAttributes,
    Action,
    TrustedEnvironmentAttributes,
    Policy,
    FreshnessRequirements
)
~~~

### 2.1. Freshness Is a Property of Evidence, Not Just Data

Two records both hold `department=finance`:

- Record A was confirmed by HRIS today, after the latest Mover event.
- Record B was copied into a JWT last week, with no fresher state evidence.

The two values match in **content**, yet differ in trustworthiness at decision time.

Alongside the value, an attribute record should carry **authoritative source, observation timestamp/version, and provenance** sufficient for verification. Adding an `updatedAt` field alone does not guarantee sufficiently fresh data.

### 2.2. Freshness Differs from Correctness

- **Fresh but wrong:** newly synced data, yet the source is wrong or users may edit `department` themselves.
- **Old but still correct:** department unchanged for a year; the old value may still be true, yet recent confirmation evidence is needed if policy demands it.
- **Fresh and verified:** authoritative source recently reconfirmed the value within limits.
- **Unknown freshness:** unclear when data was last verified; must be handled per policy.

Freshness must go hand-in-hand with **provenance, integrity, correctness, completeness, and authority**. Constantly refreshing an untrusted source does not make ABAC safer.

## 3. Crucial Timestamps

Do not rely on a single ambiguous `timestamp` field across the entire lifecycle.

| Field | Meaning | Risk When Misinterpreted |
|---|---|---|
| `effectiveAt` | When the business change **must take effect** | Confusing data-entry time with access-cutoff time |
| `sourceChangedAt` | When the authoritative source recorded the change | Does not automatically reflect when change must be enforced |
| `eventPublishedAt` | When the event was published downstream | Does not prove targets updated |
| `eventReceivedAt` | When a connector received the event | Late arrival does not mean latest event |
| `observedAt` | When the system read a value from source or target | Could merely be reading from another cache |
| `lastVerifiedAt` | When a valid verification step confirmed the value/state | Meaningful only when knowing **which source was verified against** |
| `cachedAt` | When the value entered local cache | Cache may hold data that was already stale |
| `tokenIssuedAt` / `iat` | When token was issued per contract | Does not prove all claims came from fresh sources |
| `decisionAt` | When PDP/PEP evaluated the request | Reference point for calculating input age at decision |
| `sourceVersion` | Authoritative version/sequence of source state | Prevents out-of-order events |

### 3.1. Why Not Use `updatedAt` for Every Case?

Suppose an employee has not changed departments for two years. HRIS is queried and **confirms today they remain in Accounting**. The record's `updatedAt` may still be two years ago, while **`lastVerifiedAt` is today**.

Conversely, a cache updated at 09:05 from a replica holding 08:00 data has `cachedAt=09:05`, which does not mean the attribute is five minutes fresh relative to the source of truth.

Clarify whether **verification evidence comes from an authoritative source or a snapshot with strong enough consistency guarantees**, not merely recording the read time.

### 3.2. Effective Time and Deployment Lag

A Leaver event is entered in HRIS at 16:50 with `effectiveAt=17:00`. Before 17:00, policy may allow normal work; starting at 17:00, permissions must be revoked per organizational requirements.

If a connector executes at 17:08, deployment lag is a control issue. Never rewrite `effectiveAt` to 17:08 to report “revoked on time.”

### 3.3. Clocks and Timezones

Timestamps should use explicit timezone-aware instants, standardized UTC conversion, clock-skew monitoring, and time synchronization. Never subtract two timezone-less local-time values or interpret termination dates in an arbitrary server timezone.

## 4. Classifying Attributes by Freshness Requirements

Not all attributes require the same maximum age threshold.

| Attribute Group | Examples | Why It Matters | Freshness Assessment |
|---|---|---|---|
| **Lifecycle state** | `employmentStatus`, `disabled`, `contractEnd` | Determines whether access remains allowed | May require very fast response for Leaver or suspension |
| **Entitlement/role** | Group, project membership, `adminRole` | Grants functions or privileges | Shorter when privilege/risk is high |
| **Partitioning attributes** | Tenant, region, department | Restricts viewable data | Depends on resource sensitivity and Mover |
| **Resource security state** | Classification, owner, ACL, sharing | Resource changes accountable party or sensitivity | Check sufficient freshness before critical actions |
| **Authentication context** | `auth_time`, assurance, step-up result | Freshness of identity proof | Dedicated auth freshness policy |
| **Device** | Managed, compliant, compromised | Can change rapidly upon device incident | Tied to posture/risk update capabilities |
| **Display info** | Display name, avatar, locale | Minimal impact on permission decisions | Can cache longer if unused for grants |
| **Workload trust** | Principal enabled, key status, environment | Blocks retired services or revoked trust | Based on API risk, credentials, and production rights |

**Freshness thresholds are policy choices based on risk and system capability**, not a universal figure like “every attribute under 5 minutes.”

### 4.1. Stable Values Still Need Confirmation Sources

Tenant IDs or resource types rarely change. Yet when used to isolate sensitive data, “seeing no change event” is valid only if the event pipeline works, loses no events, and has reconciliation.

### 4.2. Derived Attributes Often Have Multiple Sources

`canApprovePayment` may be computed from:

- HRIS employment status.
- Groups and roles in IdP/IGA.
- Approval limits from the finance system.
- SoD from transaction history.
- Authentication context from the current session.

A derived result **cannot be fresher than a critical stale input**, unless real fresh verification occurred. Never treat expression recomputation time as proof that all inputs were refreshed.

## 5. Data Flow Through PIP, PDP, and PEP

An ABAC system can include:

- **PIP (Policy Information Point):** supplies attributes with provenance and verification metadata.
- **PDP (Policy Decision Point):** evaluates policies with attributes and freshness requirements.
- **PEP (Policy Enforcement Point):** blocks/allows requests at APIs or services.
- **PAP (Policy Administration Point):** governs policies, versions, approvers.

~~~mermaid
flowchart LR
    HR[HRIS / authoritative identity] --> PIPE[Event / sync pipeline]
    PIPE --> STORE[Trusted attribute store / PIP]
    IDP[IdP groups and sessions] --> STORE
    RES[Resource DB: owner, tenant, ACL] --> STORE
    API[API / PEP] --> PDP[PDP: ABAC policy]
    STORE --> PDP
    PAP[PAP: freshness + access policies] --> PDP
    PDP -->|Permit / Deny / Indeterminate| API
    API --> DATA[(Protected resource)]
~~~

### 5.1. Trust the Source Before Computing Freshness

The PIP should indicate:

1. **Source:** which HRIS, IdP, SaaS, resource store, or policy service.
2. **Authority:** whether that source has authority for this attribute.
3. **Identity/resource key:** bound to the right subject and right tenant.
4. **Version/timestamps:** verification time, source version, and pipeline health.
5. **Completeness:** whether results are complete or partial.
6. **Quality:** whether sync errors, conflicts, or unclassified documents exist.

Fresh data that is user-self-asserted `isAdmin=true` is not valid input for the PDP.

### 5.2. PEP Must Still Enforce Every Request

Even when the IdP issues a token claiming `department=finance`, the API must check permissions on the **specific resource**. PEP/PDP can combine token claims with sufficiently fresh entitlement reads, ensuring no bypass exists via alternate URLs, batch APIs, or direct backend access.

## 6. TTL, Max Age, and Effective Lifetimes

A simple model:

~~~text
attributeAge = decisionAt - lastVerifiedAt

attributeFresh =
    trustedSource
    AND attributeAge <= policy.maxAllowedAge
    AND sourceVersion/epoch not invalidated
    AND no significant conflicting state
~~~

This is a **conceptual** model. In practice, account for how verification is proven, eventual consistency, effective times, data versions, and source unavailability.

### 6.1. Max Age Differs from Cache TTL

- **Cache TTL:** how long an entry is kept/evicted in cache.
- **Maximum acceptable attribute age:** maximum age policy permits for making decisions.
- **Token lifetime:** how long a token is accepted per `exp` and related conditions.
- **Entitlement validity window:** business timeframe during which a grant is effective.

These durations are **not identical**. A cache freshly populated from a stale record is still stale. An unexpired token does not guarantee the entitlement remains valid.

### 6.2. One Policy Can Choose Multiple Thresholds

Purely illustrative example:

| Action | Freshness Requirement |
|---|---|
| View company newsletter | User state sufficiently fresh per baseline policy |
| View customer file | Department/tenant and account status within customer-data age limit |
| Export all customers | Entitlement, tenant, data classification, and assurance fresher/additionally checked |
| Approve transaction | Role, approval limit, SoD, and resource evaluated close to action time |
| Edit production IAM policy | Account status, privileged role, approval, and step-up strictly checked |

For example, an organization may verify high-privilege permissions within minutes while caching display info for hours. Numbers must come from actual SLAs/SLOs and risk models, never copied blindly into production.

### 6.3. Decisions Have Expiration Too

A decision cached by the PDP is also an object with **freshness**. If `PERMIT` was issued at 09:00 and the role is revoked at 09:02, the application must not unconditionally reuse the stale result until 10:00 for sensitive actions.

If caching authorization decisions, define a **cache key** containing the exact principal, resource, action, tenant, policy version, and decision-affecting conditions; invalidate when roles/ACLs/policies change.

## 7. Mechanisms for Refreshing Attributes

There are multiple ways to propagate state from sources to PIP/PDP/PEP:

| Mechanism | Strengths | Limitations |
|---|---|---|
| **Request-time fetch** | Can obtain fresh data at decision time | Increases latency and source dependency |
| **TTL cache** | Cuts request count and source load | Stale window bound by TTL/source lag |
| **Event-driven invalidation** | Reacts rapidly to changes | Events can be lost, delayed, or out of order |
| **Polling/batch synchronization** | Simple and easy to operate | Latency between runs |
| **CDC / change stream** | Follows data changes ordered per source | Requires managing offsets, lag, replay |
| **SCIM provisioning** | Syncs Users/Groups to supporting apps | Does not automatically manage all roles, tokens, or sessions |
| **Token refresh** | Issues fresh claims per issuer contract | Does not prove claim source itself was fresh |
| **Periodic reconciliation** | Detects drift/missed events/orphaned accounts | Has lag, needs inventory and owners |

Typical strategies are **hybrids**: events for fast response, request-time verification for special privileges, TTL caches for performance, and reconciliation to catch drift.

### 7.1. Event-Driven Does Not Mean Instant Consistency

Example:

~~~text
09:00 HRIS finalizes Mover
09:00:02 Event published
09:00:04 Consumer receives event
09:00:05 IAM stores new value
09:00:08 PDP cache invalidated
09:00:15 SaaS SCIM updates group
09:00:20 SaaS API now uses new policy
~~~

These timestamps illustrate one pipeline; they are not a guarantee of SCIM or IdPs. At 09:06, internal groups changed yet SaaS may still use the old role. Measure **when permissions take effect at the target**, not only when the event was received.

### 7.2. On-Demand Cache Refresh

Some APIs can:

1. Receive a request.
2. Check cache age and source version.
3. If data is too stale, ask PIP to refresh from a trusted source.
4. Decide only after sufficiently fresh evidence exists, or handle staleness per policy.
5. Log decision reason/version.

Rate-limit refreshes and guard against cache stampedes and cascading timeouts under high request load.

## 8. JWT, SSO, and Stale Claims

An IdP may issue a JWT access token containing:

~~~json
{
  "iss": "https://idp.corp.example",
  "sub": "employee-1042",
  "aud": "crm-api",
  "iat": 1795400100,
  "exp": 1795403700,
  "department": "finance",
  "region": "HN",
  "roles": ["crm.support"]
}
~~~

Claims are **examples**, not guaranteed to exist in every access token. Resource Servers must validate signature, issuer, audience, expiration, and token type per contract.

### 8.1. Valid Signature Yet Changed Entitlements

When a user undergoes a Mover, an old token may still contain `region=HN` until expiration. An API trusting only the token without checking current state can preserve access against policy.

Do not confuse:

- **JWT signature validity:** issued by the issuer and unmodified in transit.
- **Token validity:** token still valid per issuer/RS conditions.
- **Attribute freshness:** do claims still reflect appropriate state at request time?
- **Authorization correctness:** does the user have permission on the specific resource/action?

These four are distinct.

### 8.2. `iat` Does Not Prove Fresh Claims

If the AS issues a token at 09:30 yet pulls `department` from an 08:00 directory cache, `iat=09:30` does not prove `department` is fresh. Know the **attribute retrieval lineage** and refresh limits at the source.

### 8.3. `auth_time` Is Not HR Attribute Freshness

In OIDC, `auth_time` reports when the user authenticated per protocol. It helps step-up policies check **authentication freshness**, yet does not prove `employmentStatus`, `manager`, `region`, or `approvalLimit` were recently verified.

**Prompting the user for MFA again does not automatically refresh a stale department.** The two problems require two separate checks.

### 8.4. Introspection and Revocation Help Yet Are Not Automatic Fixes

Token introspection lets an RS check token status with the AS where implemented. Yet `active=true` does not prove every entitlement or resource attribute is current; semantics depend on the issuer and how the AS updates its sources.

Offline JWT validation vs. introspection carries trade-offs across latency, revocation lag, caching, and availability. Choose per **resource risk** and AS/RS contract.

## 9. SCIM, IdP, and Freshness in Identity Lifecycle

A common pipeline:

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IdP
    participant SCIM as SCIM Connector
    participant SaaS as SaaS target
    participant API as Resource API / PDP
    HR->>IAM: Mover/Leaver with identity ID and effectiveAt
    IAM->>IAM: Update state and policy
    IAM->>SCIM: Request User/Group sync
    SCIM->>SaaS: PATCH User/Group per contract
    SaaS-->>SCIM: Technical response
    SCIM->>SaaS: GET/readback target state
    SaaS-->>SCIM: Observed User/Group state
    IAM->>API: Invalidate / update entitlements per architecture
    API->>API: Check freshness and actual permissions
~~~

SCIM supports User/Group and membership provisioning, yet **does not automatically ensure cancellation of sessions, tokens, API keys, local roles, or runtime authorization decisions**.

### 9.1. What Does `meta.lastModified` in SCIM Mean?

`meta.lastModified` (if supported and provided by the provider) describes resource update metadata at the provider per contract. It does not automatically mean:

- When HRIS verified employee status.
- When a local grant in SaaS was revoked.
- When the user lost their session.
- When the API applied the new policy.

To confirm effectiveness, compare against **desired state and actual permissions at the target**.

### 9.2. IdP Disable Does Not Prove SaaS Access Ended

On Leaver, the IdP can block new authentications; yet SaaS may keep old sessions or separate local passwords. Freshness of `active=false` at the IdP does not substitute for **readback** of accounts, sessions, and entitlements at SaaS.

## 10. Joiner: Verifying Sufficiently Fresh Data Before Granting Access

Joiner creates identities and provisions accounts/permissions from authoritative sources.

Freshness issues to consider:

1. Did HRIS confirm the new hire, contract type, and **effective start date**?
2. Are department, manager, cost center, and location from the official current record?
3. Is there a newer onboarding event waiting to be applied?
4. Were IdP/dynamic groups based on the right data version?
5. Has the SCIM target received the account and memberships?
6. Could a pre-provisioned account grant access **before `effectiveAt`**?
7. Do sensitive permissions have clear approval/owners and expirations?
8. Does target readback show accurate role/resource scope?

### 10.1. Early-Grant Example

HRIS schedules An to start 01/12, yet a connector creates and activates the account on 23/11. If the PDP checks only `employmentStatus=PRE_HIRE` or missing-date data still permits access, An can access prematurely.

Policy can require `now >= employmentStartAt` with appropriate timezone/source, plus approval and account-status conditions—never trusting “account exists” alone.

### 10.2. Recording Provenance for Each Provisioning Decision

A Joiner grant can record `sourceVersion`, `policyVersion`, verification timestamp, and approver. When HRIS updates details before start date, the workflow has the basis to recompute desired state.

## 11. Mover: Stale Attributes Are a Source of Residual Access

Mover covers changing roles, departments, projects, branches, managers, or privileged duties. This is the classic scenario for ABAC stale attributes.

Example:

| Attribute | Before Mover | After Mover | Risk If Stale |
|---|---|---|---|
| Employment status | ACTIVE | ACTIVE | Undetected if checking active state alone |
| Department | Finance | Operations | Continues reading Finance documents |
| Region | HN | DN | Accesses old branch data |
| Approver entitlement | Yes | No | Continues approving payments |
| Project membership | Project A | Project B | Keeps Project A repo/ticket rights |
| Assurance requirement | Baseline method | Phishing-resistant needed for new role | New rights used with insufficient auth |

### 11.1. Revoke Before or Simultaneously with New Grants

When a Mover involves sensitive permissions, avoid prolonging old rights while waiting for new systems:

1. Compute expected permissions from confirmed source data.
2. Set effective times and limit overlap if handover is needed.
3. Revoke grants no longer valid.
4. Grant approved new permissions.
5. Invalidate/refresh caches, authorization decisions, or tokens where capable.
6. Inspect direct grants, nested groups, local SaaS roles.
7. Read back **effective access** on critical resources.

Do not simply add the new group and treat the Mover as complete.

### 11.2. Stale Claims and Changing Resource Owners

Two sides can change:

- **Subject changed:** An changes departments.
- **Resource changed:** document changes owner/classification or project changes tenants.

If the PDP refreshes only subject attributes, it can still permit based on **stale resource attributes**. Both sides must be evaluated per policy.

### 11.3. Handover Windows

If the organization allows An to keep access to both units for one week for handover, that is an **intentional exception** needing an owner, approval, resource scope, `validUntil`, and automatic revocation. Never call it “fresh enough” data to mask unapproved residual access.

## 12. Leaver: Freshness Lag Can Keep Access Paths Open

An employee leaves at 17:00. If the PIP refreshes `employmentStatus` only every 60 minutes, the API can see the user as `ACTIVE` during that window.

Leaver must distinguish:

- **When rights must end:** `effectiveAt`.
- **When source recorded it:** `sourceChangedAt`.
- **When systems received the event:** `receivedAt`.
- **When policy and targets actually blocked access:** `effectiveRevocationAt`.
- **When verified:** `verifiedAt`.

Never use `receivedAt` or HTTP 200 timestamps as proof permissions disappeared.

### 12.1. Layers That Must Coordinate

1. HRIS/authoritative source confirms Leaver and effective date.
2. IdP blocks new authentications at effective time.
3. IAM/SCIM updates Users/Groups and entitlements at target apps.
4. API/PDP checks sufficiently fresh identity/role status, especially for high privileges.
5. Sessions, access/refresh tokens, local logins, and API keys are handled per each system's mechanism.
6. Reconciliation checks for residual access and missed updates.
7. Audits store per-target results: `VERIFIED`, `PARTIAL`, `ESCALATED`.

### 12.2. Token Lifetime Does Not Guarantee Leaver SLA

A JWT access token with a valid `exp` can still be accepted by APIs after a user Leavers unless APIs enforce appropriate status checks or revocation. If the organization requires blocking access faster than token expiration, the architecture must support it; never assume IdP disable immediately revokes all tokens.

### 12.3. Major Bug: Stale Event Re-Enables Access

An old Mover event arriving after a Leaver could set `active=true` or restore an old role. Connectors must check **lifecycle version, effectiveAt, and current source state**, never treating message arrival order as absolute truth order.

## 13. Designing Safe Freshness Policies

A policy can state requirements such as:

- Subject account must be active per an appropriate source.
- Department/region verified within allowed threshold.
- Resource tenant/classification read at a valid version.
- Privileged rights unexpired and approved.
- Authentication assurance/session freshness meets separate rules for sensitive actions.

**Illustrative configuration example, not a specific product's schema**:

~~~yaml
policyId: finance-document-access
policyVersion: "2026-11-v2"
action: document.read
requiredAttributes:
  subject.employmentStatus:
    source: hr-authoritative
    maxAgeSeconds: 120
  subject.department:
    source: hr-authoritative
    maxAgeSeconds: 600
  resource.tenantId:
    source: resource-database
    requireCurrentVersion: true
  resource.classification:
    source: classification-service
    maxAgeSeconds: 300
onUnknownFreshness: DENY
onMissingRequiredAttribute: DENY
onConflictingVersions: DENY_AND_ESCALATE
~~~

Values 120/600/300 **only illustrate that different thresholds can be used**, not production SLA guidance.

### 13.1. Essence of Fail-Safe

When a required permission-granting attribute is **missing, lacks a trusted source, is too stale, or conflicts**, the PDP should reflect inability to decide reliably. The PEP protecting the resource should not treat that case as `PERMIT`.

This does not require returning HTTP 403 in all cases: service errors may need appropriate status codes for system faults. What matters is **never returning data or performing actions without sufficient basis**.

### 13.2. Step-Up Does Not Fix Stale Attributes

If a user's department was not recently confirmed, demanding MFA again **does not make department fresher**. Use step-up only to resolve insufficient authentication assurance; for stale business attributes, fetch from an appropriate source or deny/wait for verification.

### 13.3. Public Cases and Approved Exceptions

A genuinely public resource can have a policy not requiring subject attributes like sensitive data. Yet public must be a **predefined policy classified by an authoritative source**, never a fallback saying “if classification missing, treat as public.”

Temporary access exceptions need scope, owner, reason, expiration timestamp, and audit; never use indefinite exceptions to bypass freshness.

## 14. Pseudocode for ABAC Decisions with Freshness Checks

~~~text
function authorize(request):
    principal = verifyPrincipalAndToken(request)
    if principal is NONE:
        return DENY_UNAUTHENTICATED

    resource = loadResourceByTrustedId(request.resourceId)
    if resource is NONE:
        return NOT_FOUND

    policy = loadApplicablePolicyVersion(resource, request.action)
    requirements = policy.freshnessRequirements

    subjectFacts = PIP.getFacts(principal.identityId, requirements.subject)
    resourceFacts = PIP.getFacts(resource.id, requirements.resource)
    contextFacts = getTrustedContext(request)

    for each fact in requiredFacts(subjectFacts, resourceFacts, contextFacts):
        if fact is MISSING:
            return DENY_OR_INDETERMINATE
        if not fact.sourceIsAuthoritative:
            return DENY_OR_INDETERMINATE
        if not fact.provenanceVerified:
            return DENY_OR_INDETERMINATE
        if fact.isOlderThan(requirements.maxAgeFor(fact)):
            fact = PIP.refreshFromTrustedSource(fact)

        if fact is still STALE or fact.hasVersionConflict:
            return DENY_OR_INDETERMINATE

    if subjectFacts.employmentStatus != ACTIVE:
        return DENY

    if subjectFacts.tenantId != resourceFacts.tenantId:
        return DENY

    if not evaluateABAC(policy, principal, resource, request.action,
                        subjectFacts, resourceFacts, contextFacts):
        return DENY

    return PERMIT_WITH_DECISION_METADATA
~~~

This is **pseudocode**; it does not automatically solve distributed transactions, cache invalidation, retries, or latency. Real implementations must add TOCTOU protections, policy versioning, and action-appropriate resource state checks.

### 14.1. Never Allow PIP to Return Unsourced Data

An illustrative attribute record:

~~~json
{
  "attribute": "department",
  "subjectRef": "employee-1042",
  "value": "operations",
  "authority": "hr-master",
  "sourceVersion": "emp-1042-v83",
  "effectiveAt": "2026-11-23T09:00:00+07:00",
  "lastVerifiedAt": "2026-11-23T09:00:12+07:00",
  "observedAt": "2026-11-23T09:00:14+07:00",
  "cacheStoredAt": "2026-11-23T09:00:15+07:00",
  "verificationStatus": "CONFIRMED"
}
~~~

This sample is not a standard ABAC schema. Using `lastVerifiedAt` must tie to a **genuine verification process against an authoritative source**, never blindly resetting it to `now` whenever a record passes through a service.

### 14.2. Policy Test Examples

~~~text
Case 1: department recently verified, right tenant, valid role
    => PERMIT per policy

Case 2: department older than maxAge, refresh succeeds and access revoked
    => DENY

Case 3: department too stale, HRIS source unreachable
    => DENY/INDETERMINATE, PEP does not execute protected action

Case 4: newly issued token while group source has lag beyond threshold
    => Do not assume group claims are fresh enough

Case 5: resource classification just raised to restricted
    => Previous cached decision no longer reusable
~~~

## 15. Synchronization, Event Versioning, and Out-of-Order Handling

In distributed systems, **message arrival time does not determine the latest state**.

~~~mermaid
flowchart TD
    A[HRIS emits event version 101: Mover] --> Q[Message queue]
    B[HRIS emits event version 102: Leaver] --> Q
    Q --> C[Consumer receives version 102 first]
    C --> D[Updates status TERMINATED]
    Q --> E[Consumer receives version 101 late]
    E --> F{Event version newer than applied state?}
    F -- No --> G[Discard stale event and audit]
    F -- Yes --> H[Apply if policy passes]
    D --> I[PIP / PDP invalidation]
    G --> I
~~~

### 15.1. Lifecycle Versioning and Authoritative Source

Design:

- Event ID for deduplication.
- Stable subject/resource IDs and accurate tenant.
- Authoritative version/sequence or defined comparison logic.
- `effectiveAt` and current state.
- Conflict resolution rules across multiple sources.
- Retries that do not re-enable old permissions.
- Periodic reconciliation to fix drift.

Storing only `receivedAt` is insufficient for handling all replay cases.

### 15.2. Multi-Region Sync and Read-After-Write

An update may be committed to a primary while read replicas lag behind. If high-risk actions require fresh state, the PDP may need to **read from a source with sufficient consistency guarantees or use a version watermark**, rather than repeatedly querying stale replicas.

Distinguish PIP cache freshness from the replication lag of the **source the PIP reads from**.

### 15.3. Invalidation May Arrive Before Data Update

If a cache-invalidation event arrives before the database/policy source finishes updating, a premature refresh can reload the old value. Version checks, retries until source reaches expected version, or ordered synchronization mechanisms may be needed.

## 16. Freshness of Resource Attributes and TOCTOU Bugs

Document `DOC-200` is classified `internal` at 10:00, and at 10:01 the security team upgrades it to `restricted`. An export request at 10:02 can be wrongly allowed if the API uses a stale classification cache.

Resource attributes that frequently change:

- Owner/access owner.
- Tenant/project/workspace.
- Classification or retention flags.
- Approval workflow state.
- `locked`, `archived`, `deleted`.
- ACLs/share links and parent folders.
- Payment limits or invoice states.

### 16.1. TOCTOU: Check and Execution at Different Times

An API:

1. Reads an invoice in `DRAFT`.
2. Checks user has edit permission.
3. Another worker transitions the invoice to `APPROVED`.
4. The API proceeds to edit the invoice using the old check result.

That is a **time-of-check to time-of-use (TOCTOU)** issue. Checking `lastVerifiedAt` freshness alone is not enough; actions may need optimistic concurrency, transactional conditions, or write-time rechecks.

### 16.2. Java/Spring: Optimistic Version Pattern Example

~~~java
@Entity
class Invoice {
    @Id
    UUID id;

    @Version
    long version;

    String tenantId;
    String status;
}
~~~

When modifying, the service must authorize against the current invoice and ensure appropriate transactions/concurrency. `@Version` can detect concurrent updates when properly managed by the ORM, yet **does not perform authorization on its own**, does not guarantee tenant isolation, and does not replace API permission checks.

### 16.3. Data Queries Must Enforce Scope

~~~sql
UPDATE invoices
SET status = 'APPROVED'
WHERE id = :invoiceId
  AND tenant_id = :trustedTenantId
  AND status = 'PENDING_APPROVAL'
  AND version = :expectedVersion;
~~~

This illustrates only certain data conditions, **not the full policy**: roles, limits, SoD, approvals, and business rules still must be checked before/within the transaction. Verify the exact updated row count.

## 17. Multi-Tenant and Federation: Freshness Must Bind to the Right Namespace

Two tenants may share `sub=123` or identically named internal accounts. An attribute verified for **issuer A** is not automatically valid for **issuer B**.

When caching ABAC entries, bind context such as:

~~~text
Cache key (conceptual):
  trustedIssuer
  subjectId
  tenantId
  resourceId
  attributeName
  policyVersion / sourceVersion (when needed)
~~~

Every cache need not include every field, yet designs must guarantee **no collisions across identity, tenant, resource, or policy context**. Prevent a tenant A cache entry from serving tenant B authorization.

### 17.1. Partner Attributes

In B2B federation, a partner may send `department` or `groups`. The receiving organization must decide which attributes are trusted for decisions on internal resources.

A claim `groups=["admin"]` **freshly** issued by a partner IdP must still never automatically map to internal admin permissions. **Freshness does not replace trust scope and approval.**

### 17.2. Resource Tenant Boundaries

A user with a valid `role=viewer` whose `tenantId` is stale or mis-mapped can access another customer's data. For sensitive data resources, verify tenant from trusted sources for both principal and resource at request time.

## 18. Service Accounts and Workload Attributes

ABAC applies to more than employees. Workloads can use attributes such as:

- Principal/service identity ID.
- `prod` or `staging` environment.
- Workload federation issuer/subject/audience.
- Active workload status.
- Project, namespace, technical/business owner.
- Certificate/key validity and trust status.
- API scopes, resource constraints, and approvals.

For instance, job `svc-reporting-prod` is allowed to read `report.aggregate.read` for tenant A. If the workload moves from staging to production while the PDP uses stale `environment=staging`, wrong grants or bypass paths can arise.

### 18.1. Credential Validity Differs from Workload Entitlement Freshness

An unexpired certificate or newly issued client-credentials token does not prove recently reviewed roles/workload trust are still valid. Control credentials/trust separately from resource permissions.

### 18.2. Joiner–Mover–Leaver for Workloads

- **Joiner:** create principal, owner, trust binding, scope, and resource policies.
- **Mover:** change environment, APIs, owner, roles; revoke old scopes, invalidate relevant caches.
- **Leaver:** revoke credentials, trust, API grants, roles, service accounts when the workload retires.
- **Personnel handover:** when a human owner leaves while the workload keeps running, transfer owner and admin permissions rather than deleting a valid workload.

SCIM may assist Users/Groups in certain apps yet **does not automatically manage all service principals, certificates, or cloud IAM roles**.

## 19. Data Source Failures and Operational Strategies

### 19.1. When HRIS/PIP Is Unavailable

If an action needs sufficiently fresh `employmentStatus` yet the source cannot verify it, the system should not grant sensitive permissions using overly stale values.

Operational steps:

1. Identify required attributes and last verified time.
2. Query trusted source within bounded timeouts/retries.
3. If unmeetable, PDP returns an insufficient-basis status or denies per policy.
4. PEP does not execute the protected action.
5. Log alert, owner, and business impact.
6. Upon source recovery, refresh and reconcile affected decisions/grants.

### 19.2. Never Fabricate “Last Verified”

Do not reload an entry from cache B into cache A and set `lastVerifiedAt=now` if cache B held old data. Update verification evidence only after an actual valid check with the source at the defined consistency level.

### 19.3. Operations and Performance

Common measures to consider:

- Risk-tiered TTLs.
- Event-based invalidation with retry/dedup.
- Periodic sync to detect lost events.
- Rate limiting/circuit breakers when sources are overloaded.
- Single-flight refresh or techniques to prevent cache stampedes.
- Monitoring replica lag, queue lag, cache age, and source health.
- Explicit fallback policies when verification is impossible.

Performance is not a reason to drop all freshness checks for sensitive permissions. Conversely, querying HRIS synchronously on **every** request may be impractical; design a balanced architecture proven to meet SLAs.

## 20. Case Study: Mover Then Leaver on a Payment System

### 20.1. Context

Employee Minh is `payment.approver` in Finance. The payment API uses ABAC:

~~~text
PERMIT payment.approve when:
  subject.status == ACTIVE
  AND subject.approverRole == true
  AND resource.tenantId == subject.tenantId
  AND resource.amount <= subject.approvalLimit
  AND not violatesSoD(subject, resource)
  AND authContext.meetsRequiredAssurance
~~~

The PIP caches roles for 30 minutes; web tokens live longer. Minh transfers to Operations and approver rights must end at 10:00. By 16:00, HRIS confirms Minh leaves at 17:00.

### 20.2. Illustrative Timeline

| Time | Event | Freshness Risk |
|---|---|---|
| 09:50 | HRIS logs Mover, `effectiveAt=10:00` | Old rights must expire at 10:00 |
| 10:00 | IAM updates entitlements | PIP/caches/tokens at API may remain stale |
| 10:02 | Minh calls `payment.approve` with pre-Mover token | Valid JWT yet approver rights have ended |
| 10:04 | PDP refreshes entitlements and denies | Effective permission at API verified |
| 16:50 | HRIS logs Leaver, `effectiveAt=17:00` | Prepare synchronized revocation |
| 17:00 | IdP blocks new login, IAM revokes grants | Issued sessions/tokens may persist |
| 17:03 | API checks fresh account status and blocks | Proves partial API revocation |
| 17:10 | Reconciliation confirms related targets | Basis to conclude status within scope |

Timestamps are **illustrative**; not standardized SLAs of ABAC, SCIM, or OAuth.

### 20.3. Failure Analysis

At 10:02, if the API checked only the JWT signature and cached role from 09:45, it could approve payments against policy. The root failure is **entitlement freshness missing the Mover cutoff**, even though authentication remained valid.

At 17:00, locking the IdP blocks new authentications yet does not prove all old sessions or tokens are dead. Combine API-level state checks with suitable deprovisioning/revocation controls.

### 20.4. Improved Design

1. Classify `payment.approve` as a high-risk action.
2. Use versioned/authoritative entitlement sources.
3. On Mover/Leaver effective time, invalidate relevant caches/permissions.
4. Check sufficiently fresh entitlements for sensitive actions, independent of `auth_time`.
5. Enforce SoD/limit/tenant on real resources within the same decision.
6. Post-event reconciliation to uncover local roles, direct grants, and out-of-scope tokens/sessions.
7. Report the delta between `effectiveAt` and `effectiveRevocationAt`, never masking delays.

## 21. Monitoring, SLOs, and Auditing Freshness

A system cannot prove freshness simply by claiming “cache invalidation is enabled.” Measurable metrics are needed.

| Metric | Purpose | Notes |
|---|---|---|
| Attribute age at decision | Real age of inputs used | Measured from meaningful verification |
| Source-to-PIP lag | Time from source change to PIP | Separate event publish/consume |
| PIP-to-PEP/PDP lag | Time until policies use new data | Consider cache and policy version |
| Revocation effectiveness lag | From `effectiveAt` until targets block access | Crucial for Mover/Leaver |
| Stale-decision rate | Decisions using over-age inputs or blocked as stale | Separate policy denies from system errors |
| Oldest event backlog | Detects stuck consumers | Track segmented by risk tier |
| Reconciliation drift | Cases where desired differs from observed/effective | Do not count API errors alone |
| Source freshness coverage | Percentage of attributes with provenance/verified timestamps | Self-generated timestamps do not count |
| Policy cache invalidation latency | Update time after grant/revoke | High privileges require separate assessment |
| Exceptions past due | Expired freshness exceptions | Requires owner, TTL, approval |

### 21.1. Illustrative Audit Event

~~~json
{
  "eventId": "abac-freshness-2026-008",
  "principalRef": "employee-1042",
  "resourceRef": "payment-2048",
  "action": "payment.approve",
  "policyVersion": "payment-abac-v7",
  "attributeEvidence": [
    {
      "name": "approverRole",
      "authority": "iam-entitlement-store",
      "sourceVersion": "emp-1042-v83",
      "lastVerifiedAt": "2026-11-23T10:00:15+07:00",
      "freshnessStatus": "FRESH"
    },
    {
      "name": "employmentStatus",
      "authority": "hr-master",
      "lastVerifiedAt": "2026-11-23T10:00:10+07:00",
      "freshnessStatus": "FRESH"
    }
  ],
  "decision": "DENY",
  "reasonCode": "APPROVER_ENTITLEMENT_REVOKED",
  "decisionAt": "2026-11-23T10:02:00+07:00",
  "correlationId": "IAM-MOVER-441"
}
~~~

This schema is **simulated**. Audits must not store access tokens, private keys, passwords, OTPs, or excessive personal information. If logging attribute values, minimize data, restrict log access, and enforce retention.

### 21.2. Events Requiring Alerts

- PIP misses Leaver events from source past monitoring thresholds.
- Terminated user still records `PERMIT` API requests past cutoff.
- Target admin role differs from authoritative IAM state.
- `lastVerifiedAt` continually updates while `sourceVersion` stalls amid pipeline errors.
- Expired cache entries still used by PDP for critical actions.
- SCIM target returns success yet readback still shows old groups.
- Workload trust revoked yet API keeps accepting unexpired credentials.

Absence of recent access **does not prove** permissions were revoked; it only means usage has not been observed.

## 22. Attribute Freshness Test Matrix

| Scenario | Outcome to Verify |
|---|---|
| Department newly confirmed by HRIS, right tenant | May proceed with authorization check |
| Department exceeds maxAge | Refresh or handle stale; never auto-grant |
| Fresh cache populated from stale replica | Do not treat `cachedAt` as true freshness |
| HRIS field unchanged long-term yet just verified | Can treat as fresh per verification contract |
| Newly issued JWT claim while group source is stale | Do not assume claims are fresh enough |
| Fresh MFA completed yet old role revoked | Disallow revoked action |
| IdP disabled post-Leaver while access token unexpired | Sensitive API blocks per real revocation SLA |
| Old Mover event arrives after Leaver | Does not re-enable user/grants |
| Lost CDC event | Reconciliation detects divergence |
| Invalidation event arrives before source update | Does not reload old value and claim fresh |
| PDP caches `PERMIT` then ACL deleted | Does not reuse faulty decision |
| Resource classification raised from internal to restricted | Enforces stricter requirement |
| Resource owner changes mid-request | Blocks stale-owner bypass |
| Tenant A/B share colliding subject ID | Never shares cache across issuer/tenant |
| PIP lacks `lastVerifiedAt` | Handles unknown freshness safely |
| HRIS/PIP source timeout | Does not fail-open on sensitive resources |
| Access token sent to wrong audience | Rejected before ABAC evaluation |
| Service account changes environment | Does not retain wrong-scope grants |
| Local SaaS role remains despite SCIM update | Reconciliation detects effective permission |
| Shared file link still valid post-Leaver | Treated as an access path needing revocation |
| Valid rights and sufficiently fresh inputs | PERMIT per policy, audit has metadata |
| Missing rights despite fresh attributes | DENY; freshness alone does not grant access |

### 22.1. Testing Pre- and Post-`effectiveAt` States

Especially for JML, test:

- A request **immediately before** effective time.
- A request **at or immediately after** effective time.
- A request using tokens/sessions issued **prior to** the change.
- A request after the event reached the PIP yet before the target updated.
- A request during source outage or lag.
- A request after reconciliation and permission verification.

Do not check only the UI or “event ran”; verify **actual API behavior** with authorized test accounts/resources.

## 23. Common Misconceptions

**“Data with a recent `updatedAt` is fresh.”** Not necessarily: timestamps may be generated by forwarding caches rather than reflecting the authoritative source.

**“An attribute unchanged for a year must be stale and wrong.”** Not necessarily; the value may remain accurate, so distinguish last **modification** from last **re-verification**.

**“A validly signed JWT proves the role is still active.”** Not by default; tokens can hold pre-Mover/Leaver rights.

**“A new token `iat` proves all claims are fresh.”** False if the AS pulls claims from stale sources/caches.

**“Fresh MFA refreshes every attribute.”** No; MFA proves authentication freshness, not department/entitlement currency.

**“SCIM 200 OK means all APIs have blocked access.”** Uncertain; targets may be async, hold local grants, or retain old sessions.

**“Event-driven guarantees zero staleness.”** False; events can lag, drop, or reorder, and consumers can fail.

**“All attributes need the same TTL.”** No; thresholds must align with resource, action, and risk.

**“If PDP fails, allow temporarily to avoid disruption.”** Dangerous for protected resources; apply policy-defined fail-safe behavior.

**“Refreshing subject attributes is enough.”** Not if resource owner/classification or policy version may also have changed.

**“When a user leaves, delete every workload they ever managed.”** No; handle workload owners and lifecycles independently.

## 24. Practice Scenarios

### Scenario A: Fresh Cache, Stale Source

An API refreshes its role cache at 10:05 from a replica that missed the 10:00 Mover event. The PDP sees `cachedAt=10:05` and permits old access.

**Analysis:** Freshness must bind to confirmed source data, not solely cache write time. Require source versions, replica-lag awareness, or source verification before sensitive actions.

### Scenario B: Unchanged Department

An employee record's `sourceChangedAt` is two years old, yet HRIS verified today it has not changed. Policy requires verification within the last 24 hours.

**Analysis:** If `lastVerifiedAt` is trusted evidence under an accepted process, the value still meets freshness. Do not treat `sourceChangedAt` as a substitute for `lastVerifiedAt`.

### Scenario C: Leaver with Unexpired JWT

A user departed at 17:00 while their JWT remains valid until 17:30. The API checks only signature and `exp`.

**Analysis:** The token may still be accepted until 17:30; if SLA requires faster blocking, add state/revocation checks or tighten token lifetimes, then verify enforcement.

### Scenario D: Right Role, Changed Resource Owner

An employee holds the editor role and could edit a document at 09:59. At 10:00 the document moves to another tenant. An edit request at 10:01 uses an earlier owner/tenant cache.

**Analysis:** Refresh resource attributes and prevent TOCTOU, rather than refreshing only user roles.

### Scenario E: Bot Moves Environments

A workload moves from staging to production; cache still holds `environment=staging` and old scope.

**Analysis:** Update principal/trust and resource permissions for the environment, invalidate caches, revoke old grants, and test production APIs; never treat unexpired certificates as proof permissions remain valid.

### Scenario F: Temporary HRIS Outage

The PDP needs sufficiently fresh `employmentStatus` for `payment.approve`, yet HRIS is timing out and cached data exceeded its limit.

**Analysis:** Do not allow operations based on unverifiable values. Maintain insufficient-basis state, return a safe response, alert, and fix the source; upon recovery, perform readback and reconciliation.

## 25. Attribute Freshness Design Checklist in IAM

1. **Data sources:** does every attribute have a clear source of truth and steward?
2. **Provenance:** are values verified via trusted channels, bound to the right identity/resource/tenant?
3. **Timestamps:** are effective, changed, observed, verified, cached, and decision times distinguished?
4. **Versioning:** is there a source sequence or mechanism preventing stale events from overwriting newer ones?
5. **Derived facts:** for multi-source derivations, is freshness computed from each essential input?
6. **Risk tiers:** do max ages fit resource/action sensitivity and privilege levels?
7. **Cache semantics:** are TTL, stale age, and decision cache validity clearly separated?
8. **IdP/OIDC:** is department freshness not inferred from `iat` or `auth_time`?
9. **SCIM:** are technical responses separated from read-back target state?
10. **PEP/PDP/PIP:** is it clear where data is collected, evaluated, enforced, and audited?
11. **Fail-safe:** are missing/stale/conflicting data handled safely?
12. **Source health:** are lag, backlog, replication delay, and cache invalidation monitored?
13. **Joiner:** are effective dates and initial rights evaluated with fresh data?
14. **Mover:** are old rights revoked even when new roles are granted successfully?
15. **Leaver:** is there proof real access paths were blocked within required deadlines?
16. **Tokens/sessions:** are stale claims and issued session permissions addressed?
17. **Resource attributes:** are owner, tenant, classification, and ACLs refreshed when needed?
18. **TOCTOU:** do mutations guarantee state remains valid at write time?
19. **Multi-tenant:** do caches and correlations accurately namespace issuer, tenant, and resource?
20. **Workloads:** are principals, trust, credentials, and resource grants managed via separate lifecycles?
21. **Reconciliation:** are desired/observed/effective access checked when events drop or connectors fail?
22. **Exceptions:** do temporary rights have owners, approvals, scopes, and `validUntil`?
23. **Auditing:** do logs capture decision, source, source version, verified timestamp, policy version, and correlation?
24. **Metrics:** are freshness age, revocation lag, and stale decisions tracked?
25. **Tests:** are there positive/negative/boundary tests at `effectiveAt`, during outages, lag, and with old tokens?

---

**Key Takeaways:** **Attribute freshness in ABAC is not merely recently cached data.** It is evidence that attributes driving **Subject + Resource + Action + Environment** are sufficiently fresh, from the right source, and at the right version relative to request risk. Under **Joiner–Mover–Leaver**, changes in role, department, employment status, or resource owner must propagate and be verified across IdP, SCIM, PIP/PDP, and target systems. Controlling freshness, handling staleness safely, and **reconciling effective permissions** form the foundation for curbing **residual access**.
