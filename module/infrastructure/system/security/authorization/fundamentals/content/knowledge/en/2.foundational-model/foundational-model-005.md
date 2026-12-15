# Environment in Authorization Models

**Environment** (environmental context) is the set of conditions at the moment an access request is evaluated: **when** the request occurs, what assurance level the login session currently has, whether the request traverses a trusted network channel, whether the system is currently in an operation-restricted period, and so on. These conditions can cause two requests from **the same person**, with **the same permission** and **the same resource**, to receive different authorization decisions.

This is a component of the **foundational model** in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. When learning authorization via **subject – action – resource – context**, Environment helps answer the question “**under what circumstances** is the action allowed?”. It is particularly useful in **ABAC** (Attribute-Based Access Control), often combined with **RBAC**, object-level permissions, and tenant boundaries. This lesson also connects the decision to server-side enforcement, policy governance, auditing, and access testing.

> **Terminology note:** Environment in this lesson is **not** operating system environment variables, `.env` files, `dev/staging/prod` environments, or deployment configurations. It refers to **contextual attributes used when making an authorization decision**. Deployment configuration may be the source of a policy, but it is not synonymous with per-request Environment data.

## 1. Learning Objectives

After this lesson, you can:

1. Define Environment and place it accurately within the `subject – action – resource – environment` model.
2. Distinguish **subject/resource** attributes from **environmental conditions**; identify trusted data sources and the validity window of each condition.
3. Read, write, and explain ABAC policies containing conditions on time, step-up authentication, network assurance, and operational state.
4. Enforce environment checks **server-side**, handle missing data fail-closed, write audit logs, and test boundary conditions.

## 2. Where Does Environment Fit in an Authorization Decision?

One way to model a decision is:

```text
decision = evaluate(subject, action, resource, environment, policy)
decision ∈ {ALLOW, DENY}
```

| Component | Question | Example for Invoice Approval |
| --- | --- | --- |
| **Subject** | Who is acting? | Lan, active account, an approver of tenant `T1` |
| **Action** | What do they want to do? | `invoice:approve` |
| **Resource** | Which object are they acting on? | Invoice `INV-17`, belongs to `T1`, status `pending`, created by Minh |
| **Environment** | Which conditions are true **at request time**? | 10:30 Vietnam time, on a business day, session recently verified with MFA, connection verified as a managed network, system not in approval freeze |
| **Policy** | Which rules decide allow/deny? | Matching tenant, holds approve permission, no self-approval, invoice pending; request must satisfy environmental conditions |

A permission such as `invoice:approve` is typically granted through the `approver` role. However, a permission only states **an assigned capability to act**. Whether an approval can actually proceed also depends on **the target object** and **current conditions**.

```mermaid
flowchart TD
    A[Client sends request] --> B[Server authenticates subject]
    B --> C[Collect subject, action, resource]
    C --> D[Collect trusted Environment]
    D --> E[Evaluate policy]
    E --> F{Decision}
    F -->|ALLOW| G[Server executes operation]
    F -->|DENY| H[Server denies]
    E --> I[Record decision details for audit]
```

**Authentication** answers “who is it?”, **permission** describes a granted capability, and **authorization** evaluates **the entire request** and returns a decision. Environment is **one category of inputs** to authorization, not an independent authentication mechanism.

### Boundary Between Environment and Other Attribute Groups

Not every piece of data appearing in an `if` condition should be called Environment:

| Data | Common Classification | Reason |
| --- | --- | --- |
| `subject.role = approver` | **Subject** attribute | Describes the subject's role |
| `subject.tenantId = T1` | **Subject** attribute | Describes the tenant the subject is verified as a member of |
| `invoice.tenantId = T1` | **Resource** attribute | Describes the tenant owning the invoice |
| `invoice.status = pending` | **Resource** attribute | State of the invoice itself |
| `environment.currentTime` | **Environment** | Time of evaluation |
| `environment.networkAssurance` | **Environment** | Trust level of the current access channel |
| `environment.sessionMfaVerifiedAt` | **Environment / session context** | Timestamp when the current session completed step-up authentication |
| `environment.approvalFreeze` | **Environment / operational state** | Temporary rule governing whether the action can proceed |

The exact grouping may vary depending on policy engine design: some systems place session attributes under subject, or operational state under resource/policy. What matters is **defining attributes consistently, with clear provenance and trust levels**, rather than relying rigidly on field names.

## 3. Common Types of Environment Attributes

| Category | Example Policy Usage | Suitable Data Source | Things to Watch For |
| --- | --- | --- | --- |
| **Time** | Approve only during business hours; temporary grants not yet expired | Synchronized server clock, trusted calendar service | Time zones, daylight saving time, clock skew, boundary timestamps |
| **Network channel** | Sensitive actions only over a verified channel | Trusted reverse proxy/gateway configuration, connection check results | Client-sent `X-Forwarded-For` can be spoofed if the proxy is misconfigured; an internal IP alone does not prove the user is safe |
| **Session / step-up auth** | Require MFA verified within the last 10 minutes | Server-side session store or verified IdP claims | MFA enabled on the account is different from MFA **completed for this session**; check expiration and revocation |
| **Operational state** | Pause approvals during accounting period close or incident response | Authorized operational state/policy service | Distinguish “not frozen” from “unable to read freeze status” |
| **Risk level** | Unusual transactions require additional verification | Controlled risk engine, anti-fraud signals | Risk scores have latency and error margins; bound how much trust they carry |
| **Device and location** | Allow only from managed devices or require re-verification on anomalous location | Verified attestation/MDM; location signals with confidence scoring | Self-reported GPS/IP or geolocation guesses are error-prone and weak as sole evidence |

**Environment typically changes faster than permissions.** Lan may hold the `approver` role for months, whereas an MFA session is valid only for a short window; the access network or maintenance state can also change within a single session.

Therefore, a sound environment model must answer three questions for **each attribute**: **who provides it**, **when it is updated**, and **what to do if it is missing or no longer trusted**.

## 4. Practical Scenario: Same Permission, Different Outcomes

Suppose a company enforces an invoice approval policy:

1. The user must be active and hold the `invoice:approve` permission **in the invoice's tenant**.
2. The invoice must be in `pending` status, and the approver **must not be the creator** of the invoice.
3. Approvals are allowed only from **09:00 to before 18:00, Monday–Friday**, in the `Asia/Ho_Chi_Minh` time zone.
4. The current network channel must be determined by the server as `managed`.
5. The session must have completed step-up MFA verification **no more than 10 minutes before the approval time**.
6. Operational state must explicitly confirm that **no approval freeze is active**.

This is an **illustrative policy** showing how Environment participates in decisions. Business hours, network requirements, and MFA lifetimes should be tuned to the business rules and threat model of the real system.

| Lan's Request (all holding `invoice:approve`) | Varying Condition | Decision |
| --- | --- | --- |
| Tuesday 10:30, managed network, MFA 3 minutes ago, no freeze, `pending` invoice in same tenant created by Minh | All conditions satisfied | **ALLOW** |
| Tuesday 20:30, all other factors satisfied | Outside approval hours | **DENY** |
| Tuesday 10:30, using `external` network | Network assurance insufficient | **DENY** |
| 10:30, managed network, MFA 20 minutes ago | MFA expired | **DENY** |
| 10:30, freeze status cannot be determined | Missing required data | **DENY** |
| 10:30, all environmental conditions satisfied, but invoice belongs to `T2` | Tenant boundary mismatch (subject/resource attribute) | **DENY** |
| 10:30, all environmental conditions satisfied, but invoice was created by Lan herself | Separation of duties violation | **DENY** |

This example demonstrates the exact role of Environment: **the permission remains unchanged**, while the outcome changes with time, access channel, session state, and operational status. At the same time, Environment **does not replace** object-level and tenant-boundary checks.

## 5. Writing Policies Combining RBAC and ABAC

RBAC can assign the `invoice:approve` permission to the `approver` role within a tenant. ABAC adds conditions on resource and Environment:

```text
ALLOW invoice:approve WHEN
    subject.active = true
    AND subject.hasPermission(invoice:approve, resource.tenantId)
    AND subject.tenantId = resource.tenantId
    AND resource.status = pending
    AND resource.createdBy != subject.id
    AND environment.localBusinessDay = true
    AND 09:00 <= environment.localTime < 18:00
    AND environment.networkAssurance = managed
    AND environment.mfaAgeMinutes BETWEEN 0 AND 10
    AND environment.approvalFreeze = false

OTHERWISE DENY
```

In this policy, conditions are combined using **AND**: if any required condition fails, access is not granted. If an environment attribute is absent or unverified, its value must be treated as **UNKNOWN** and should normally result in **DENY** for sensitive operations, rather than defaulting to a safe state.

**Do not turn every condition into a new role.** Creating roles like `approver-office-hours`, `approver-mfa`, and `approver-vpn` causes role explosion and makes changes painful. Use roles/permissions to manage **granted capabilities**, and Environment to manage **conditions enforced at access time**.

## 6. Server-Side Enforcement in TypeScript

The following example shows an independently testable decision function. It assumes the server has already verified `subject` from the session, loaded `invoice` from the database, and constructed `environment` from **trusted sources**, rather than taking these attributes directly from arbitrary client request bodies or headers.

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: readonly string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "rejected";
};

type Environment = {
  nowUtc: Date; // Server reads from a trusted clock
  networkAssurance: "managed" | "external" | "unknown";
  mfaVerifiedAtUtc: Date | null; // Verified from session/IdP
  approvalFreeze: boolean | null; // null = unknown
};

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function withinApprovalHours(nowUtc: Date): boolean {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Ho_Chi_Minh",
    weekday: "short",
    hour: "2-digit",
    hourCycle: "h23",
  }).formatToParts(nowUtc);

  const weekday = parts.find(p => p.type === "weekday")?.value;
  const hour = Number(parts.find(p => p.type === "hour")?.value);

  return weekday !== "Sat" && weekday !== "Sun" &&
    weekday !== undefined && Number.isInteger(hour) &&
    hour >= 9 && hour < 18;
}

function authorizeInvoiceApproval(
  subject: Subject | null,
  invoice: Invoice,
  env: Environment,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!subject || !subject.active) return deny("INVALID_SUBJECT");
  if (!subject.permissions.includes("invoice:approve")) {
    return deny("MISSING_PERMISSION");
  }
  if (subject.tenantId !== invoice.tenantId) return deny("TENANT_MISMATCH");
  if (invoice.status !== "pending") return deny("INVALID_STATUS");
  if (invoice.createdBy === subject.id) return deny("SELF_APPROVAL");

  const now = env.nowUtc.getTime();
  if (!Number.isFinite(now)) return deny("INVALID_TIME");
  if (!withinApprovalHours(env.nowUtc)) return deny("OUTSIDE_APPROVAL_HOURS");
  if (env.networkAssurance !== "managed") return deny("UNTRUSTED_NETWORK");

  if (!env.mfaVerifiedAtUtc) return deny("MFA_REQUIRED");
  const mfaAgeMs = now - env.mfaVerifiedAtUtc.getTime();
  if (!Number.isFinite(mfaAgeMs) || mfaAgeMs < 0 || mfaAgeMs > 10 * 60_000) {
    return deny("MFA_EXPIRED_OR_INVALID");
  }

  if (env.approvalFreeze !== false) return deny("APPROVAL_FROZEN_OR_UNKNOWN");
  return { effect: "ALLOW" };
}
```

Usage example:

```ts
const lan: Subject = {
  id: "lan", tenantId: "T1", active: true,
  permissions: ["invoice:approve"],
};

const invoice: Invoice = {
  id: "INV-17", tenantId: "T1", createdBy: "minh", status: "pending",
};

const env: Environment = {
  nowUtc: new Date("2026-11-24T03:30:00Z"), // 10:30 in Vietnam, Tuesday
  networkAssurance: "managed",
  mfaVerifiedAtUtc: new Date("2026-11-24T03:27:00Z"),
  approvalFreeze: false,
};

authorizeInvoiceApproval(lan, invoice, env);
// { effect: "ALLOW" }

authorizeInvoiceApproval(lan, invoice, {
  ...env,
  mfaVerifiedAtUtc: new Date("2026-11-24T03:00:00Z"),
});
// { effect: "DENY", reason: "MFA_EXPIRED_OR_INVALID" }
```

This example intentionally uses the IANA time zone `Asia/Ho_Chi_Minh` instead of assuming all users are in UTC. Evaluating against **the policy's local time** still starts from a server UTC timestamp; if the system serves multiple regions, the time zone must be selected according to an officially governed policy. When minute/second precision, public holidays, or custom schedules are needed, use a calendar service or a proper date-time library; the function above only implements the illustrative whole-hour policy.

### Building Environment in the Right Place

During API handling, Environment data can be assembled in a flow like this:

```text
1. Authenticate request -> principal from verified token/session.
2. Load resource by ID scoped to the principal's tenant.
3. Read current time from the server.
4. Read network assurance from a trusted gateway/proxy configuration.
5. Read latest MFA timestamp from verified session/IdP.
6. Read freeze state from the operational policy source.
7. Call authorizeInvoiceApproval(...).
8. If ALLOW, execute the operation with appropriate transaction protection;
   if DENY, reject and write an audit entry.
```

A client may send requests and certain signed/verified evidence, but **must never self-assert** `networkAssurance = managed`, `approvalFreeze = false`, or `mfaVerifiedAtUtc = now`. Likewise, do not trust client-asserted `tenantId` or `role` in the request. If critical data cannot be retrieved, the enforcement point should return **DENY** or an error blocking execution depending on the protocol; never infer `false`, `trusted`, or “MFA satisfied”.

**Concurrency note:** an `ALLOW` decision can become stale if the invoice is approved by another flow, the account's permissions are revoked, or the freeze policy changes before the write commits. For write operations, use transactions, conditional updates (`status = pending`), version checks, and re-evaluate required conditions at the appropriate execution boundary. Extracting the policy function from the handler makes testing easier, but **does not by itself solve** race conditions.

## 7. Trustworthiness, Freshness, and Failures of Environment Attributes

An Environment value is only useful when we know **it is accurate, still valid, and attested by whom**.

### 7.1. Do Not Trust Client-Asserted Data

Unsafe example:

```ts
// UNSAFE: client self-asserts authorization conditions.
const trusted = req.body.networkAssurance === "managed";
const inWorkingHours = req.body.localHour >= 9 && req.body.localHour < 18;
if (trusted && inWorkingHours) approveInvoice();
```

An API caller can tamper with the body, spoof IP headers, or send arbitrary time headers. Decisions must rely on **server-trusted and verified sources**. With reverse proxies, read forwarded headers only when traffic arrives through a trusted proxy configured to strip client-injected spoofed headers. **An IP address or geolocation alone does not authenticate identity or device** and should not serve as the sole basis for critical permissions.

### 7.2. Define Validity Windows and Handle UNKNOWN

Key principles:

- **Time:** synchronize server clocks, store timestamps in UTC, evaluate in the policy's time zone; test exact boundaries such as `09:00`, `18:00`, and day rollovers.
- **MFA:** distinguish MFA configured on an account from MFA actually completed in the current session; reject future timestamps or timestamps outside the validity window, and handle session revocation.
- **Network/device signals:** bind assurance levels to their verification source; include an `unknown` state and never turn missing information into “trusted”.
- **Freeze/emergency state:** if the status service does not respond, do not treat “no notification received” as “no freeze active”.
- **Caching:** policy must define TTL, invalidation, and actions requiring point-in-time re-evaluation. A cached authorization decision does not automatically apply to subsequent requests.

**Fail closed / deny by default** is appropriate for mandatory security checks. In larger systems, missing data may also return an internal **INDETERMINATE/ERROR** outcome to distinguish evaluation failures from policy violations; the critical requirement is **never executing the action** without a valid allow decision.

### 7.3. Flexible Policies Still Need Governance

Time windows, MFA lifetimes, and network assurance levels should be expressed as versioned policies with clear ownership and a change-review process. Avoid duplicating varying conditions across multiple endpoints, which causes inconsistent authorization. For emergency access (**break-glass**), if genuinely required by business operations, build a **dedicated policy** with narrow scope, short lifetime, strong authentication, and auditing/alerting; never bypass Environment checks by fabricating input values to make them pass.

## 8. Auditing Decisions Involving Environment

When recording decisions, store **enough context to explain** why a request was allowed or denied, while avoiding session secrets, tokens, and unnecessary personal data. Example:

```json
{
  "subjectId": "lan",
  "tenantId": "T1",
  "action": "invoice:approve",
  "resourceId": "INV-17",
  "decision": "DENY",
  "reason": "MFA_EXPIRED_OR_INVALID",
  "evaluatedAtUtc": "2026-11-24T03:30:00Z",
  "environmentSignals": {
    "networkAssurance": "managed",
    "mfaFresh": false,
    "approvalFreeze": false
  },
  "policyVersion": "invoice-approval-v2"
}
```

In production, audit events should be generated from **server-verified inputs**, with access controls and retention policies. Not every denial needs to log full sensitive details; logs should support investigation, anomaly detection, and compliance with data protection policies.

## 9. Testing Environment-Aware Decisions

To test, fix the subject `lan`, invoice `INV-17` in `pending` status, same tenant `T1`, created by someone else, with permission `invoice:approve`. Vary **one condition** at a time, then test combinations of conditions:

| Test Case | Changed Condition | Expected Outcome |
| --- | --- | --- |
| Allowed path | Tuesday 10:30, `managed`, MFA 3 minutes ago, no freeze | `ALLOW` |
| Before opening hour | Tuesday 08:59 | `DENY` |
| Exact opening hour | Tuesday 09:00 | `ALLOW` if other conditions pass |
| Exact closing hour | Tuesday 18:00 | `DENY` |
| Weekend | Sunday 10:30 | `DENY` |
| Outside verified network | `external` | `DENY` |
| Unknown network state | `unknown` | `DENY` |
| MFA not completed | `mfaVerifiedAtUtc = null` | `DENY` |
| MFA at exact limit | MFA exactly 10 minutes ago | `ALLOW` if other conditions pass |
| MFA expired | MFA 10 minutes 1 second ago | `DENY` |
| Invalid MFA timestamp | MFA timestamp in the future relative to server | `DENY` |
| Freeze active | `approvalFreeze = true` | `DENY` |
| Freeze status unavailable | `approvalFreeze = null` | `DENY` |
| Permission revoked | No longer holds `invoice:approve` | `DENY` even if Environment passes |
| Wrong tenant or self-approval | Resource in another tenant or `createdBy = lan` | `DENY` even if Environment passes |

Beyond policy unit tests, **integration tests** must hit real endpoints to verify that every entry point constructs Environment from trusted sources. Attempt spoofing the `X-Forwarded-For` header, sending `networkAssurance: "managed"` in the request body, modifying the MFA timestamp from the client, or calling the API directly when the UI hides the button. The server must still deny whenever verified conditions are not genuinely satisfied.

### Applied Exercise

Lan holds the `approver` role in `T1`. At 10:00 Tuesday, Lan has a valid MFA session and is on a managed network, but the system has an approval freeze active. At 10:10, the freeze is lifted, but Lan's most recent MFA is now 13 minutes old. At 10:11, Lan completes a fresh MFA and re-submits the request for a pending invoice created by Minh. Under the policy in Section 4, what should the system return for each attempt?

**Answer:** 10:00 attempt **DENY** due to approval freeze; 10:10 attempt **DENY** due to expired MFA; 10:11 attempt **ALLOW** provided other conditions still hold. The `invoice:approve` permission did not change across all three attempts, yet **Environment changed over time**.

## 10. Key Takeaways

- **Environment** consists of **request-time** conditions such as time, session state, connection channel, risk, and operational status.
- **Subject, action, resource, environment** together drive authorization decisions under a policy. Environment does not replace permissions, object-level checks, or tenant boundaries.
- **RBAC** grants baseline capabilities; **ABAC** can apply Environment conditions to constrain when those capabilities may be exercised.
- Environment data used to grant access must be **server-verified**, with explicit provenance, trust level, and validity windows.
- For mandatory security conditions, **UNKNOWN must never be treated as safe**. Enforce decisions server-side, test time boundaries and spoofed signals, audit appropriately, and version your policies.
