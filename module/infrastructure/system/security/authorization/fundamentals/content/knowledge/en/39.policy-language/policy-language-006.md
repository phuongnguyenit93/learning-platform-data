# Context Matcher — Matching Contextual Conditions in a Policy Language

> **Chapter:** Policy language  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — authorization foundations based on **subject, action, resource, and context**; distinguishing authentication from authorization decisions; practicing RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy governance, auditing, and testing for access vulnerabilities.

A user holds the `analyst` role and is allowed to view reports in their tenant. However, a report is labeled `restricted`, requiring recent multi-factor authentication and a pre-approved purpose before export. The system must evaluate **the context of the specific request taking place**, alongside the role and permissions on the report. The component that determines whether those contextual conditions are satisfied is called the **context matcher**.

For example: Alice has `reports:export`, belongs to `tenant_A`, and is assigned to the South region. When Alice exports `report_57` at 09:00 from a session with MFA verified 2 minutes ago, the policy may allow it. If the same user resends the request after MFA has expired or without valid approval, the system must deny it. In both cases, identity and role are identical; **a change in context produces a different authorization decision**.

This lesson focuses on how to **model, implement, test, and govern context matchers** in a policy language so conditions are enforced consistently on the server and cannot be forged by clients.

## 1. Learning Objectives

After this lesson, learners can:

1. Define a context matcher and distinguish it from identity authentication, scope/role checks, object-level permissions, and the final allow/deny decision.
2. Construct a normalized context from trusted sources: authentication session, server time, resource metadata, approval state, and infrastructure.
3. Use context-matching operators such as equality, set membership, time intervals, authentication assurance levels, purpose conditions, and network conditions.
4. Design **fail-closed** behavior when attributes are missing, mistyped, expired, or from unverifiable sources.
5. Combine conditions with controlled AND/OR logic, ensuring **tenant, ACL, and action permissions** remain mandatory boundaries.
6. Test forged context, boundary conditions, TOCTOU, caching, and discrepancies across policy enforcement points.

## 2. What Is a Context Matcher?

In an authorization model, a request is typically described as:

```text
(subject, action, resource, context) -> authorization decision
```

- **Subject:** authenticated user or service principal, including ID, tenant, roles, groups, and trusted attributes.
- **Action:** requested operation, e.g., `reports:read`, `reports:export`, `roles:assign`.
- **Resource:** target object or dataset, including ID, owning tenant, owner, ACL, and classification label.
- **Context:** additional runtime information needed to evaluate the request at the moment it occurs, such as whether MFA is fresh, access time, approved purpose state, risk level, or session type.

A **context matcher** is an expression or function that evaluates one or more conditions over context, possibly combined with subject and resource attributes. Basic outcomes are `match` or `no match`; a policy engine may also use an `indeterminate` state for errors or unknown attributes.

```text
matchContext(
  context.mfaAgeSeconds <= 300
  AND context.purposeApproved == true
  AND context.requestTime within allowed window
)
```

In a simple model, **a matching matcher only means contextual conditions are satisfied**, not that access to the resource is automatically granted. The final decision must evaluate subject, action, resource, context, and allow/deny combining rules.

| Mechanism | Question Answered | Example |
|---|---|---|
| Authentication | Who is calling, and by what method? | `user_42` is authenticated |
| Scope/token check | Which actions was the token issued to call? | Holds `reports:export` |
| RBAC/ABAC | Does the subject have business rights and matching attributes? | Role `analyst`, region `VN-SOUTH` |
| Object/tenant check | May the subject act on this exact object? | Report belongs to tenant A, ACL permits |
| **Context matcher** | Does the current request satisfy environment/business conditions? | Fresh MFA, unexpired approval |
| Policy decision | Aggregates conditions into allow/deny | Denies when any mandatory condition is missing |

### 2.1. How Context Differs from Static Attributes

Some long-lived attributes may still be placed into context depending on the specific engine model. Clearly distinguish **provenance, validity period, and usage**:

| Attribute | Common Source | Volatility |
|---|---|---|
| `subject.roles` | Entitlement management system | Changes when roles are granted/revoked |
| `resource.classification` | Resource metadata | Changes upon reclassification |
| `context.requestTime` | Trusted server clock | Changes continuously |
| `context.mfaAuthenticatedAt` | Authenticated session / identity provider | Expires per policy |
| `context.purposeApproval` | Verified approval record | Can expire or be revoked |
| `context.networkZone` | Gateway / trusted network-detection layer | Changes per connection |
| `context.riskLevel` | Risk evaluation service | Can update per request |
| `context.tenantActive` | System tenant status | Can be suspended at any time |

There is no mandatory rule that all dynamic information must live inside `context`. What matters in policy language design is that **each field's semantics are explicitly defined and reviewers know where it comes from**.

## 3. Context Must Come from Trusted Sources

A common mistake is letting the client send attributes directly and trusting them as grounds to permit:

```json
{
  "reportId": "report_57",
  "tenantId": "tenant_A",
  "mfaPassed": true,
  "purposeApproved": true,
  "networkZone": "corporate"
}
```

The `mfaPassed`, `purposeApproved`, and `networkZone` fields in the body are **mere client assertions**. An attacker can modify them to `true` or `corporate`. Likewise, `tenantId` must not be taken as proof that the subject belongs to that tenant.

A secure system builds a *trusted context* on the server:

1. **Verify identity/token:** check issuer, audience, signature or introspection, expiration, and session state per the system model.
2. **Derive subject and tenant:** from the verified identity plus current entitlement sources; never take trusted roles or tenants from self-asserted parameters.
3. **Load actual resource:** read metadata, owning tenant, ACL, classification, and relevant attributes.
4. **Establish decision timestamp:** use the server clock or chosen consistent time source; never trust a client-sent timestamp as current time.
5. **Verify MFA:** fetch authentication timestamp/method from the trusted session or identity provider; compute MFA age on the server.
6. **Verify approval/purpose:** look up the approval record, bound to the right subject, action, resource, tenant, and expiry.
7. **Determine network/risk conditions:** trust only data verified and securely transmitted by a gateway or trusted service.
8. **Normalize data types:** time units, enums, IP formats, IDs, and empty values before passing to the policy engine.

```mermaid
flowchart TD
    A[Client sends request] --> B[Server verifies token and session]
    B --> C[Load subject, tenant, and resource from trusted sources]
    C --> D[Collect time, MFA, approval, network/risk]
    D --> E[Normalize and validate context]
    E --> F{Missing required data or source failure?}
    F -->|Yes| G[Deny safely, audit]
    F -->|No| H[PDP checks scope, RBAC/ABAC, ACL, context matcher]
    H --> I{Allow?}
    I -->|No| G
    I -->|Yes| J[PEP enforces scope and returns data/executes action]
```

### 3.1. Caution with Headers, IPs, and Proxies

The source IP on a socket may be the reverse proxy's IP. Headers such as `X-Forwarded-For` can be spoofed by clients if ingress does not strip/overwrite untrusted headers. To enforce "corporate network only," explicitly configure **trusted proxies** and extract the client IP according to the actual topology.

Do not check IPs via `startsWith("10.")` or string-matching CIDR notation. Use a vetted IPv4/IPv6 and CIDR library, normalize addresses, handle proxy chains, and trust network attributes only within designed limits. Network location also never replaces MFA or ACLs.

### 3.2. Time and Time Zones

For business-hours conditions, specify which time zone applies (`Asia/Ho_Chi_Minh`, UTC, or the tenant's time zone), how holidays, daylight saving time where applicable, and overnight spans are handled. Free-form string timestamp comparisons are error-prone; use normalized timestamps and a proper timezone library.

```text
Business rule: exports allowed only from 09:00 to before 18:00,
on business days, in the policy-designated time zone.
```

A client-sent timestamp such as `2026-11-28T09:30:00+07:00` may be useful for recording desired metadata, but **should not be used as trusted current time** when evaluating access conditions.

## 4. Common Context Matcher Operators

Policy languages can support various operators. The table below describes intended semantics, not universal syntax across all engines.

| Condition Type | Example | Must Clarify |
|---|---|---|
| **Equal / Not equal** | `authLevel == "phishing-resistant"` | Enum matching, missing-value handling |
| **Membership** | `networkZone in ["corp", "vpn"]` | Zone verification source, allowlist |
| **Set contains / subset** | `requestedRegions ⊆ allowedRegions` | Check every element; avoid erroneous "at least one" checks |
| **Numeric range** | `riskScore <= 20` | Units, closed/open intervals, trustworthiness of risk score |
| **Time interval** | `now < approvalExpiresAt` | Server-side comparison, boundary equality |
| **Recency** | `0 <= now - mfaAt <= 300s` | Reject MFA timestamps in the future or too old |
| **CIDR match** | `clientIp ∈ trustedNetworks` | IPv4/IPv6, proxy chain, standard library |
| **String/enum match** | `purpose == "finance_review"` | Canonical values, never trust raw client text alone |
| **Presence/validity** | `approval != null AND approval.valid` | Missing data must yield a deterministic outcome |
| **Logical AND/OR/NOT** | `mfaFresh AND approvedPurpose` | Operator precedence and combining rules; avoid OR widening |

### 4.1. Distinguishing "Present" from "Valid Value"

A field being present does not mean it satisfies the condition:

```json
{
  "mfaAuthenticatedAt": "",
  "purposeApproval": {"status": "approved", "expiresAt": null}
}
```

If a matcher checks only `purposeApproval != null`, a request could pass even though the approval has no expiry or is not bound to the specific report. Verify actor, tenant, resource, action, status, expiration, and revocation.

For `null`, type mismatches, unknown enums, unparseable timestamps, or failing upstream services, the policy must produce a deterministic result. For mandatory conditions, the safe choice is **no match and deny**; never treat missing attributes as "not applicable" when they represent access constraints.

### 4.2. Sets and List Conditions

Suppose Alice may export data for two regions, `VN-SOUTH` and `VN-CENTRAL`. A request to export three regions, including `VN-NORTH`, must be blocked if policy requires *the entire requested set to be contained in the granted set*:

```text
allowedRegions   = {VN-SOUTH, VN-CENTRAL}
requestedRegions = {VN-SOUTH, VN-NORTH}

requestedRegions subsetOf allowedRegions = FALSE
requestedRegions intersects allowedRegions = TRUE
```

Using `intersects` instead of `subsetOf` unintentionally allows over-scoped requests. A system may choose to narrow the filter to the set intersection if the API contract explicitly defines that behavior, but it must report the actual scope, protect columns/rows, and never silently export out-of-scope data.

## 5. Combining Context Matchers with RBAC, ABAC, and Tenant

Scenario:

- Alice belongs to `tenant_A`, holds role `analyst`, and covers the South region.
- Report `report_57` belongs to `tenant_A` and is labeled `restricted`.
- Action `reports:export` is restricted to analysts holding `reports:export`.
- For `restricted`, MFA within the past 5 minutes and export approval for that exact report are required.
- Mismatched tenant or resource must always be denied.

A conceptual policy expression:

```text
ALLOW reports:export
IF subject.active
AND subject.hasPermission("reports:export")
AND resource.tenantId == subject.tenantId
AND resource.id is covered by subject's ACL
AND requestedRegions subsetOf subject.allowedRegions
AND (
    resource.classification != "restricted"
    OR (context.mfaFresh AND context.approvalValidForThisExport)
)
```

The `OR` branch serves only as an **exception to extra conditions for non-sensitive resources**; it must not bypass the outer tenant, ACL, permission, and scope boundaries.

**Wrong** example:

```text
ALLOW IF subject.role == "analyst"
      OR (resource.tenantId == subject.tenantId
          AND context.mfaFresh)
```

Whenever the subject holds the `analyst` role, the entire tenant and MFA checks on the right-hand branch are bypassed. This is the exact type of logic flaw to scrutinize when reviewing multi-operator matcher expressions.

### 5.1. Necessary vs. Sufficient Conditions

`context.mfaFresh == true` may be a **necessary condition** for exporting sensitive data, but it is not a sufficient condition. A user in another tenant with fresh MFA still cannot export the report. Similarly, having `reports:export` in an access token is insufficient if the user lacks object-level access.

Decisions can be expressed as mandatory "gates":

```text
allow =
    validIdentityAndToken
AND authorizedAction
AND authorizedObjectAndTenant
AND authorizedDataScope
AND requiredContextMatches
AND noDenyRuleApplies
```

When an engine supports multiple rules, explicitly configure the combining rule (deny overrides, first applicable, or other semantics). Never assume an engine automatically "prefers deny" without verifying that engine's documentation and configuration.

## 6. Representing Matchers in a Policy Language

A matcher can be written in a DSL, JSON/YAML, or policy engine code. Ensure rules are explicit enough for both implementers and reviewers to understand.

Illustrative **descriptive-language example**, not syntax directly runnable on OPA, Cedar, or any specific engine:

```yaml
policyId: restricted-report-export
version: 3
effect: allow
action: reports:export
resourceType: report
conditions:
  all:
    - field: subject.active
      operator: eq
      value: true
    - field: subject.tenantId
      operator: equalsField
      otherField: resource.tenantId
    - field: subject.permissions
      operator: contains
      value: reports:export
    - field: request.regions
      operator: subsetOfField
      otherField: subject.allowedRegions
    - field: resource.acl
      operator: grants
      subjectField: subject.id
    - any:
        - field: resource.classification
          operator: neq
          value: restricted
        - all:
            - field: context.mfaAgeSeconds
              operator: range
              min: 0
              max: 300
            - field: context.approvalValid
              operator: eq
              value: true
obligations:
  auditDecision: true
  maxExportRows: 100000
```

In a concrete system, at least the following must be defined:

1. **Schema and types:** `subject.permissions` is a set/string array; `context.mfaAgeSeconds` is a non-negative number; `approvalValid` is a server-verified boolean.
2. **Operators:** `subsetOfField` uses set semantics, `equalsField` compares two fields of compatible types, `range` defines whether bounds are inclusive.
3. **Missing/mistyped values:** policy denies and logs a safe reason; never coerces arbitrary strings to `true`.
4. **Attribute access bounds:** policies may read only permitted normalized attributes, never invoking untrusted sources arbitrarily.
5. **Combining rules:** `all` groups are AND, `any` groups are OR; denies and errors are handled uniformly.
6. **Enforcement obligations:** if an allow decision carries `maxExportRows`, the PEP/worker must enforce the cap; never read only the boolean decision.

Reviewable policy-as-code requires versioning, an owner, an explanation of the matcher's intent, positive/negative test tables, and change scenarios.

## 7. TypeScript Example: Typed Context Matcher Failing Safely

The snippet below is close to application code, separating **collecting trusted context** from the **pure matcher function**. It is not complete code for a specific framework or policy engine.

```ts
type Action = "reports:read" | "reports:export";
type Classification = "internal" | "restricted";

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: ReadonlySet<Action>;
  allowedRegions: ReadonlySet<string>;
};

type Report = {
  id: string;
  tenantId: string;
  regionId: string;
  classification: Classification;
  allowedSubjects: ReadonlySet<string>;
};

type Approval = {
  subjectId: string;
  tenantId: string;
  resourceId: string;
  action: Action;
  expiresAtMs: number;
  revoked: boolean;
};

type VerifiedContext = {
  observedAtMs: number;       // Server clock
  mfaAuthenticatedAtMs: number | null;
  approval: Approval | null;  // Loaded from trusted approval store
  networkZone: "corp" | "external" | "unknown";
};

type Decision =
  | { allow: false; reason: string }
  | {
      allow: true;
      scope: { tenantId: string; regionIds: readonly string[] };
      obligations: { audit: true; maxRows: number };
    };

function isMfaFresh(
  context: VerifiedContext,
  maxAgeMs: number
): boolean {
  const at = context.mfaAuthenticatedAtMs;
  if (at === null || !Number.isFinite(at)) return false;
  if (!Number.isFinite(context.observedAtMs)) return false;

  const age = context.observedAtMs - at;
  return age >= 0 && age <= maxAgeMs;
}

function approvalMatches(
  subject: Subject,
  report: Report,
  action: Action,
  context: VerifiedContext
): boolean {
  const approval = context.approval;
  if (!approval || approval.revoked) return false;

  return approval.subjectId === subject.id &&
    approval.tenantId === subject.tenantId &&
    approval.resourceId === report.id &&
    approval.action === action &&
    Number.isFinite(approval.expiresAtMs) &&
    context.observedAtMs < approval.expiresAtMs;
}

function evaluateReportPolicy(
  subject: Subject,
  action: Action,
  report: Report,
  context: VerifiedContext
): Decision {
  // Block invalid subjects/resources before evaluating allow branches.
  if (!subject.active) {
    return { allow: false, reason: "inactive_subject" };
  }
  if (subject.tenantId !== report.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (!subject.permissions.has(action)) {
    return { allow: false, reason: "missing_permission" };
  }
  if (!report.allowedSubjects.has(subject.id)) {
    return { allow: false, reason: "missing_object_grant" };
  }
  if (!subject.allowedRegions.has(report.regionId)) {
    return { allow: false, reason: "outside_region_scope" };
  }
  if (!Number.isFinite(context.observedAtMs)) {
    return { allow: false, reason: "invalid_context_time" };
  }

  // Illustrative rule: only exporting restricted data requires strong context.
  if (action === "reports:export" &&
      report.classification === "restricted") {
    if (!isMfaFresh(context, 5 * 60 * 1000)) {
      return { allow: false, reason: "mfa_not_fresh" };
    }
    if (!approvalMatches(subject, report, action, context)) {
      return { allow: false, reason: "approval_missing_or_expired" };
    }
    if (context.networkZone !== "corp") {
      return { allow: false, reason: "network_requirement" };
    }
  }

  return {
    allow: true,
    scope: {
      tenantId: subject.tenantId,
      regionIds: [report.regionId]
    },
    obligations: { audit: true, maxRows: action === "reports:export" ? 100000 : 100 }
  };
}
```

This is an example policy: in real products, corporate network requirements and limits are determined by data owners. `networkZone` is trustworthy only when produced by controlled network infrastructure; never extract it directly from JSON bodies or client-sent headers.

### 7.1. Why Must Matchers Have Boundary Checks?

`isMfaFresh` rejects `mfaAuthenticatedAtMs` when missing, mistyped, `NaN`, or in the future relative to decision time. It clearly distinguishes the boundary where `age = 300000ms` is permitted per the example (`<=`) while `age = 300001ms` is denied.

`approvalMatches` checks subject, tenant, resource, action, expiry, and revocation status together. Checking only `approval != null` would let an export approval for `report_1` be reused for `report_57` or another user.

Passing `observedAtMs` as an input enables deterministic testing. However, **only the server may supply this timestamp in production**; fake time injection is strictly for tests or a trusted internal clock mechanism.

### 7.2. Integrating the Matcher into a Server Endpoint

```ts
async function exportReport(authenticatedUserId: string, reportId: string) {
  const subject = await loadAuthenticatedSubject(authenticatedUserId);
  const report = await loadReportWithinTenant(subject.tenantId, reportId);
  if (!report) throw new HttpError(404, "Report not found");

  const context: VerifiedContext = await buildVerifiedContext({
    subject,
    report,
    action: "reports:export",
    nowMs: Date.now()
  });

  const decision = evaluateReportPolicy(
    subject, "reports:export", report, context
  );
  await auditDecision(subject, "reports:export", report, decision);

  if (!decision.allow) throw new HttpError(403, "Access denied");

  // Worker must enforce scope and obligations, re-evaluating when necessary.
  return enqueueExportJob({
    subjectId: subject.id,
    reportId: report.id,
    scope: decision.scope,
    maxRows: decision.obligations.maxRows
  });
}
```

`buildVerifiedContext` must load/verify MFA status, approvals, and network info from trusted sources; if a mandatory source fails, deny safely. For background jobs, a decision at request submission does not prove permissions still hold when the worker executes or the user downloads the file. Workers/download endpoints need corresponding re-evaluation policies.

For multi-resource lists, the context matcher only helps verify common conditions; the PEP must also ensure queries filter by tenant, row-level permissions, and column scope. Never run a tenant-wide query and rely on the client to hide unauthorized records.

## 8. Match, No Match, and Indeterminate States

A strict policy language must define how to handle unevaluable conditions:

| State | Example | Safe Handling for Mandatory Conditions |
|---|---|---|
| **Match** | MFA within 5 minutes, approval unexpired | Continue evaluating remaining conditions |
| **No match** | MFA expired or disallowed zone | Deny per active rule |
| **Missing attribute** | `mfaAuthenticatedAt` absent | Deny or require re-verification |
| **Type error** | `mfaAuthenticatedAt="yesterday"` | Deny; log configuration/context error |
| **Provider unavailable** | Approval service unreachable | Fail-closed; never turn "unknown" into "approved" |
| **Conflict** | Both allow and deny rules apply | Apply designed and tested combining algorithm |
| **Policy evaluation error** | Broken expression or nonexistent field reference | Never fall back to allow |

If the engine has an `indeterminate` state, define how the PEP translates it into a safe response. For sensitive data, an indeterminate result **must never default to allow**. Screens may display prompts to re-verify, but that is a UX flow; the authorization decision in the current request must still block.

## 9. Time Rules, Dynamic State, and TOCTOU

**Time-of-check/time-of-use (TOCTOU)** occurs when context changes after the check but before the actual operation occurs:

1. 09:00 — Alice has an export approval and the matcher returns `match`.
2. 09:01 — The approver revokes the approval; the export job is still in the queue.
3. 09:02 — The worker generates the file using the decision saved at 09:00.
4. 09:05 — Alice downloads the file if the download endpoint checks only `job.ready`.

Handling depends on policy, but for sensitive actions, it is usually necessary to **re-evaluate critical context conditions when the worker runs and at download time**. Approvals meant to persist across time must be modeled as grants with explicit scope, expiry, and revocation; never reuse a stale `approved` boolean indefinitely.

Never cache an `allow` decision longer than the shortest lifetime of the contextual conditions it depends on. For example, if MFA has 20 seconds left, a cached decision is valid for at most 20 seconds under that constraint; if the approval expires sooner, take the earlier bound. Even short TTLs do not guarantee immediate revocation when an approval is canceled mid-flight; versioning, invalidation, or fresh evaluation from trusted sources is needed per consistency requirements.

When risk, network, or resource classification can change rapidly, decide whether matcher caching should be allowed at all. A simple rule for high-risk cases is **fresh context evaluation on every sensitive action**, accepting the check cost to protect data.

## 10. Testing Context Matchers

Testing must cover pure logic, context providers, and server enforcement points.

### 10.1. Minimum Test Matrix

| Test Case | Context / Condition | Expected Result |
|---|---|---|
| Full permissions and valid context | User has ACL, right tenant, fresh MFA, matching approval, allowed network | Allow with exact scope |
| Missing MFA | `mfaAuthenticatedAtMs = null` | Deny restricted export |
| Stale MFA | Age 301s, threshold 300s | Deny |
| Exact MFA boundary | Age exactly 300s | Match per example's `<=` convention |
| Future MFA timestamp | MFA timestamp greater than `now` | Deny |
| Mistyped / non-finite timestamp | `NaN`, string instead of number | Deny, log appropriate error |
| Another user's approval | `approval.subjectId` mismatch | Deny |
| Approval for another resource | `approval.resourceId` mismatch | Deny |
| Approval for another action | Approval for `read`, request `export` | Deny |
| Expired approval | `now >= expiresAt` | Deny |
| Revoked approval | `approval.revoked = true` | Deny |
| Forged approval in body | Client sends `purposeApproved: true` | Has no granting effect |
| Forged network header | Client sends fake `X-Forwarded-For` | Does not yield trusted `networkZone=corp` |
| Sufficient token scope, wrong tenant | Report in tenant B, subject in A | Deny regardless of fresh MFA |
| Sufficient role, missing ACL | Tenant A analyst lacks object grant | Deny |
| Over-scoped region set requested | Includes a region outside allowed list | Deny over-scoped request |
| Approval service down | Unable to verify approval | Fail-closed |
| Stale context cache | Approval revoked after previous cache | Deny per revocation SLA |
| Delayed job execution | MFA/approval expires before worker runs | Worker re-evaluates, creates no unauthorized data |
| Policy change | New matcher version requires different conditions | PEP/PDP use right version, old cache does not bypass |
| Non-sensitive report | Rule requires no extra MFA for internal type | Allowed only when tenant, permission, and ACL suffice |

### 10.2. Unit Test Example with Fixed Time

```ts
const NOW = Date.parse("2026-11-28T09:00:00Z");

const subject: Subject = {
  id: "user_42",
  tenantId: "tenant_A",
  active: true,
  permissions: new Set(["reports:export"]),
  allowedRegions: new Set(["VN-SOUTH"])
};
const report: Report = {
  id: "report_57",
  tenantId: "tenant_A",
  regionId: "VN-SOUTH",
  classification: "restricted",
  allowedSubjects: new Set(["user_42"])
};
const validContext: VerifiedContext = {
  observedAtMs: NOW,
  mfaAuthenticatedAtMs: NOW - 120000,
  networkZone: "corp",
  approval: {
    subjectId: "user_42",
    tenantId: "tenant_A",
    resourceId: "report_57",
    action: "reports:export",
    expiresAtMs: NOW + 3600000,
    revoked: false
  }
};

describe("restricted report export context matcher", () => {
  it("allows when all conditions are valid", () => {
    expect(evaluateReportPolicy(subject, "reports:export", report, validContext).allow)
      .toBe(true);
  });

  it("denies when MFA is older than 5 minutes", () => {
    const context = { ...validContext, mfaAuthenticatedAtMs: NOW - 301000 };
    expect(evaluateReportPolicy(subject, "reports:export", report, context).allow)
      .toBe(false);
  });

  it("denies when approval is only for another report", () => {
    const context = {
      ...validContext,
      approval: { ...validContext.approval!, resourceId: "report_999" }
    };
    expect(evaluateReportPolicy(subject, "reports:export", report, context).allow)
      .toBe(false);
  });

  it("denies regardless of context if report is in another tenant", () => {
    const otherTenant = { ...report, tenantId: "tenant_B" };
    expect(evaluateReportPolicy(subject, "reports:export", otherTenant, validContext).allow)
      .toBe(false);
  });

  it("denies when zone is no longer verified", () => {
    const context = { ...validContext, networkZone: "unknown" as const };
    expect(evaluateReportPolicy(subject, "reports:export", report, context).allow)
      .toBe(false);
  });
});
```

These tests illustrate the exact function from Section 7. In real deployments, add integration tests proving `buildVerifiedContext` uses only server/issuer/gateway-verified data and that APIs **actually invoke the PEP**, since matcher unit tests cannot catch API paths that skip permission checks.

Concurrency tests should revoke approvals or ACLs right while a job is about to run, verifying that generated data and download paths remain protected per published policy.

## 11. Reviewing and Auditing Context Matcher Changes

A new matcher can widen or narrow permissions across many resources at once. Condition changes must therefore be governed as policy changes:

1. **Explain intent:** what risk does the new condition mitigate and who is impacted?
2. **Build a before–after matrix:** which requests flip from deny to allow or vice versa; are other tenants affected?
3. **Verify attribute provenance:** who owns producing the value, its format, validity window, and authenticity checks?
4. **Check expression semantics:** AND/OR, precedence, missing values, time boundaries, set membership, negation, and rule conflicts.
5. **Run positive/negative tests:** especially context forgery, missing info, expired, revoked, wrong tenant/ACL, and stale cache.
6. **Approve and version:** store diff, owner, approver, version, rollback criteria, and PEP/PDP rollout plan.
7. **Monitor post-deployment:** log deny reasons, decision-shift metrics, source error events, and out-of-scope access attempts.

Example audit event (containing no tokens or sensitive payloads):

```json
{
  "event": "authorization.decision",
  "subjectId": "user_42",
  "tenantId": "tenant_A",
  "action": "reports:export",
  "resourceId": "report_57",
  "decision": "deny",
  "reasonCode": "approval_missing_or_expired",
  "policyVersion": "restricted-report-export-v3",
  "correlationId": "req_3d7e",
  "evaluatedAt": "2026-11-28T09:00:00Z"
}
```

Log only metadata strictly needed for traceability. Never log access tokens, session cookies, sensitive approval contents, unnecessary personal data, or full report data. Audit log access must itself be authorized.

## 12. Hands-on Exercise: Writing a Context Matcher for Downloading Sensitive Reports

**Scenario:** a SaaS system has tenants `alpha` and `beta`; resources are financial reports with `tenantId`, `ownerId`, `classification`, and `regionId`. A user can hold the `analyst` role and token scope `reports:download`. Policy requirements:

- Allow downloading only reports in the assigned tenant and region, with an ACL grant on the report.
- For `restricted` reports, MFA must be within 5 minutes according to the server clock.
- An unexpired, unrevoked approval issued to the exact subject and report must exist.
- Network must be evaluated as `corp` from a trusted gateway for sensitive data downloads.
- Any missing or unverifiable mandatory information results in denial.

Perform the following:

1. Design schemas for subject, action, resource, and verified context, specifying the provenance of each attribute.
2. Write an `all/any` expression or matcher pseudocode meeting the requirements, using explicit parentheses to prevent OR bugs from bypassing tenant/ACL.
3. Design the server endpoint checking token, scope, tenant, object, calling the PDP, and auditing; download authorization must be verified when the file is actually served.
4. Build tests for exact MFA boundaries at 300s and 301s, revoked approval, wrong resource and tenant, forged `X-Forwarded-For`, and approval service failure.
5. Describe invalidation/versioning when policies or approvals change while a report-generation job is pending.
6. Briefly explain why having `mfaFresh=true` alone is insufficient to download another tenant's report.

**Completion criteria:** every allow path must simultaneously satisfy token/action, business permissions, tenant and object boundaries, data scope, and context conditions. Clients cannot elevate privileges by adding JSON fields, altering headers, changing client clocks, or replaying expired approvals.

## 13. Principles to Remember

1. **A context matcher checks request conditions at evaluation time**, without granting permissions across arbitrary resources by itself.
2. **Context must be built from trusted sources**, especially MFA, approval state, time, tenant, and network information.
3. **Subject–action–resource–tenant boundaries and ACLs must always be enforced**, even when all contextual conditions match.
4. **Operator semantics must be explicit:** set intersection/inclusion, time boundaries, AND/OR, data types, and missing-value handling.
5. **When mandatory info is missing or unverifiable, fail closed safely.**
6. **Context changes over time:** caches, background jobs, and download paths need re-evaluation per policy to prevent stale decisions from over-granting access.
7. **Review, negative testing, and auditing** uncover faulty context matcher logic before users can exploit it.
