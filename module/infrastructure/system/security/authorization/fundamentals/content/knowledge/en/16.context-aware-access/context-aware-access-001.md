# Access Time in Context-aware Authorization

## 1. How can time change an authorization decision?

In **context-aware access**, the system does not only ask “what role does the user have?”; it also asks **“when is the request occurring and what time conditions are currently in effect?”**. A user with the `report_exporter` role may be allowed to export reports during working hours, but not allowed to export the same report outside that window; an account granted temporary access may be permitted today, yet no longer permitted after expiration.

Example in a multi-tenant SaaS:

> A user with an active `report_exporter` role in the report's tenant may export a `published` `internal` report only from **Monday to Friday, from 09:00 (inclusive) to before 18:00** in the tenant's configured time zone, excluding business holidays; the session must have MFA verified sufficiently close to execution time.

Here, **access time** is part of the **context**, combined with:

- **Subject:** who is making the request, and are their membership and role still active?
- **Action:** `report:read` or `report:export`?
- **Resource:** which tenant does the report belong to, and what are its status and data classification?
- **Context:** trusted timestamp, time zone, work schedule, MFA session age, and other constraints.

A single successful authentication does not automatically grant permanent access; an unexpired token also does not mean a temporary grant is still valid. Conversely, being within working hours does not replace checks on role, tenant, ACL, or object-level permissions.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, designing access time helps practice **RBAC combined with ABAC**, distinguishing authentication from authorization, server-side tenant/object control, policy management, auditing, and testing vulnerabilities such as BOLA/IDOR.

### Learning Objectives

After this lesson, learners can:

1. Distinguish between **access time window**, **grant validity duration**, **token validity time**, and **MFA age**.
2. Precisely specify a time policy with time zone, days of the week, start/end boundaries, and calendar exceptions.
3. Obtain timestamps from a trusted source without letting clients self-report the time to bypass permissions.
4. Combine time conditions with role, tenant, object, ABAC, and **default deny/fail-closed** at the PEP.
5. Handle time changing between check and execution, background jobs, caching, daylight saving time changes, and boundary timestamp testing.

## 2. Common Types of Time Conditions

Not every requirement mentioning “time” means the same thing. It is necessary to distinguish them before writing policies:

| Condition Type | Question | Example |
| --- | --- | --- |
| **Time-of-day window** | Is now within the allowed hours? | 09:00–18:00 on each working day of the tenant |
| **Day of the week** | Is today within the allowed days? | Monday–Friday |
| **Business calendar and holidays** | Are there exceptions on holidays or maintenance days? | No exports on holidays configured by the tenant |
| **Absolute validity interval** | Has the grant started and not yet expired? | `validFromUtc <= now < validUntilUtc` |
| **Authentication age / step-up MFA** | Is the most recent strong authentication still fresh enough? | MFA within 15 minutes |
| **Session/token expiry** | Is the authentication credential still valid? | An access token past `exp` fails authentication |
| **Temporary privilege grant** | Until when is a sensitive role granted? | `support_admin@T1` expires at the end of the shift |
| **Workflow-stage condition** | Does permission depend on a business deadline or cutoff? | Do not approve invoices after the period-closing deadline |
| **Job execution time** | Is the permission still valid when the worker begins the operation? | A report export job runs late, after allowed hours |

A system often needs to **combine multiple types of conditions**. For example, a grant starting on the 10th and expiring on the 20th is only a necessary condition; within that range, the user must still export data during valid hours and satisfy MFA.

### Distinguishing Authentication from Authorization

| Check | Which step does it usually belong to? | Must not infer |
| --- | --- | --- |
| Token is not expired and signature is valid | Authentication/session validation | Definitely has export permission |
| MFA is recent enough per policy | Session/context attribute for authorization | Has permission on all resources |
| Role binding is not expired | Entitlement/authorization | That permission can be used in another tenant |
| Request is within allowed hours | Context-aware authorization | Caller holds a valid role |
| Resource belongs to the right tenant and is exportable | Object-level authorization | Can skip time or MFA checks |

**The decision must be based on all mandatory conditions**, not solely on a “within hours” check.

## 3. From Vague Business Requirements to Testable Policies

The requirement “only allow employees to access during business hours” lacks many parameters:

1. Business hours of **which tenant** and in which time zone?
2. Does the 09:00–18:00 window allow exactly 18:00?
3. How are Saturdays, Sundays, public holidays, maintenance windows, and night shifts handled?
4. Is the timestamp read **when the request arrives, when the PDP makes a decision, or when the data is exported**?
5. If an operation starts at 17:59 but finishes after 18:00, may the result be released?
6. If the holiday calendar or time zone configuration cannot be loaded, how should it be handled?
7. Are there emergency support cases or controlled temporary privilege grants?

A clearer specification:

```text
Policy ID: report-export-business-hours
Action: report:export
Subject: membership.active=true, role=report_exporter
Scope: membership.tenantId = resource.tenantId = verifiedActiveTenantId
Resource: classification=internal, status=published
Time source: trusted server infrastructure clock
Time zone: IANA timeZone configured for the tenant, not accepted from the request body
Schedule: Mon–Fri, 09:00 <= local time < 18:00
Holidays: disallowed on days marked as holidays in the approved calendar
MFA: valid step-up present, MFA age <= 15 minutes
Grant: validFromUtc <= now < validUntilUtc
Default: do not execute when there is no valid final PERMIT
Errors: unable to verify required attributes => do not execute
```

This is an **illustrative specification** for report export operations, not a universal working-hours rule for every product. If a tenant has night shifts, different holidays, or long-running exports, the policy must be adjusted explicitly.

## 4. Modeling Time: Instant, Local Time, and Time Zone

### Instant: Absolute Point in Time

An **Instant** is a point on the global timeline, usually stored as a timestamp with a UTC offset or normalized UTC, for example:

```text
2026-11-28T08:15:00Z
```

Use an instant to compare **grant start/expiration, MFA age, decision timestamp, and audit timestamps**. Do not compare date-time strings lacking time zone information as if they were absolute points in time.

### Local Time: Time on the Tenant's Calendar

`09:00` is a **local time**, which is insufficient to determine an instant without a date and time zone. A tenant in Hanoi may use `Asia/Ho_Chi_Minh`; a tenant in New York may use `America/New_York`. The same UTC instant may fall within working hours for one tenant while falling outside working hours for another.

| Data Type | Example | Used For |
| --- | --- | --- |
| UTC instant | `2026-11-28T08:15:00Z` | Comparing grant expiry, session, audit |
| Local time | `09:00` | Defining working-hours windows |
| Time zone identifier | `Asia/Ho_Chi_Minh` | Converting an instant to local date/time |
| Local date | `2026-12-01` | Looking up holidays applicable to the tenant |
| Weekly schedule | `Mon–Fri` | Local day-of-week rules |

You should use an **IANA time zone ID** and not hardcode a fixed UTC offset for regions that observe daylight saving time. For example, `America/New_York` changes its offset seasonally; a fixed `UTC-05:00` configuration does not accurately describe every day of the year.

### Time Interval Boundaries: Half-Open Convention

Valid intervals should be represented as:

```text
start <= time < end
```

For the 09:00–18:00 window:

| Local Time | Time Evaluation Result |
| --- | --- |
| `08:59:59` | Outside window |
| `09:00:00` | Inside window |
| `12:00:00` | Inside window |
| `17:59:59` | Inside window |
| `18:00:00` | Outside window |

Similarly, a grant `[validFromUtc, validUntilUtc)` is no longer valid **at** `validUntilUtc`. The half-open convention reduces ambiguity when chaining two shifts or two grant versions.

## 5. Error-Prone Time Edge Cases

### 5.1. Daylight Saving Time (DST)

A region with DST can have a local time that **does not occur** when clocks spring forward, or **occurs twice** when clocks fall back. If a policy only evaluates an already-known instant, a time zone library can convert that instant into the corresponding local date/time; however, if the business workflow **schedules ahead at an ambiguous local time**, there must be a rule to resolve nonexistent or repeated times.

Do not use manual arithmetic like `UTC + 7h` for all tenants. Do not record a schedule as “09:00 local time” and convert it to UTC using a year-round fixed offset.

### 5.2. Windows Crossing Midnight

A 22:00–06:00 shift spans **two local calendar days**. The condition `start <= now < end` is only suitable for windows **not crossing midnight**. If a policy supports night shifts, you must define whether the “shift's working day” is the **start day** or the current day.

For example, a shift starting Friday at 22:00 and ending Saturday at 06:00: if only shifts starting Monday–Friday are allowed, the post-midnight Saturday portion may still be permitted under that policy. This must be documented explicitly, rather than inferred from a simple `weekday` comparison.

### 5.3. Holidays and Work Calendars

Holidays can vary by country, tenant, office, or user group. For sensitive actions, specify clearly:

- Calendar ID, version, and owning unit.
- Time zone used to determine the **local date**.
- Rules for observed/substitute holidays, ad-hoc holidays, and maintenance windows.
- Handling when the calendar service is unavailable or its data is stale.

A “Monday–Friday” rule **is not synonymous with** “every business day” if a holiday calendar is missing.

### 5.4. Skewed or Untrusted Clocks

Server clocks can drift from the IdP, database, or PDP in another region. For sensitive policies, synchronize clocks, monitor drift according to infrastructure capabilities, and define an acceptable skew threshold. Never let the client supply `requestTime` or send a “current time” header as authorization evidence.

If a reliable timestamp cannot be determined when a policy **strictly depends on time**, the system must **not execute the action** and must log an evaluation error. Tolerating clock skew is a configured security/business decision, not a reason to allow by default.

## 6. RBAC + ABAC Example: Exporting Reports During Business Hours

Suppose the system has tenants `T1` (time zone `Asia/Ho_Chi_Minh`) and `T2` (time zone `America/New_York`), and roles `viewer`, `analyst`, `report_exporter`. A report has `tenantId`, `ownerId`, `status`, `classification`, `version`.

**General conditions**:

1. The subject has an **active** membership in the current server-verified tenant.
2. Their role in that tenant is `report_exporter`; roles from other tenants cannot be used.
3. The resource actually belongs to that same tenant, with `status=published` and `classification=internal`.
4. The `report:export` permission is still within its absolute grant validity interval.
5. Execution time falls within **09:00–18:00, Monday–Friday**, in the tenant's time zone.
6. The local date is not in the approved holiday calendar.
7. The most recent MFA session is valid, no more than 15 minutes before the decision timestamp.
8. The PEP allows export only when there is a valid final `PERMIT` decision; there is no default permission when policy or facts are missing.

### Decision Matrix

| Request | Role/scope and resource | Time context | Result |
| --- | --- | --- | --- |
| Valid export | `report_exporter@T1`, published internal report in T1 | Monday 10:00, non-holiday, fresh MFA | `PERMIT` |
| Arrives before window | Role/resource are valid | Monday 08:59:59 | `DENY` |
| Exact start of window | Role/resource are valid | Monday 09:00:00 | `PERMIT` |
| Exact end of window | Role/resource are valid | Monday 18:00:00 | `DENY` |
| Weekend | Role/resource are valid | Sunday 11:00 | `DENY` |
| Holiday | Role/resource are valid | Day marked as holiday by calendar | `DENY` |
| Expired grant | Role was previously valid | `now == grant.validUntilUtc` | `DENY` |
| Stale MFA | Role/resource/time are still valid | MFA 16 minutes old | `DENY` |
| Different tenant | User has role in T1, report belongs to T2 | Valid hours of T1 | `DENY` |
| Calendar timeout | Permissions and remaining time appear valid | Unknown whether today is a holiday | Do not execute; evaluation error |
| Client sends fake time | User is outside allowed hours | Payload self-reports `localTime=10:00` | Do not use that value to grant access |

**Key takeaway:** time is only an additional condition. Even during valid hours, a `viewer` does not become a `report_exporter`, and `report_exporter@T1` cannot export a report belonging to `T2`.

## 7. Specifying Time-Aware Policies Using Versioned Data

A manageable policy can separate **the schedule** from **the business conditions**:

```yaml
# Illustrative pseudocode, not a standard format for a specific engine.
policyId: report-export-business-hours
version: 3
action: report:export
defaultEffect: DENY

requiredSubject:
  membershipActive: true
  role: report_exporter
  scope: verified-active-tenant

requiredResource:
  tenantMatchesActive: true
  status: published
  classification: internal

timeConstraint:
  source: trusted-server-clock
  timeZone: tenant-approved-iana-zone
  weekdays: [Mon, Tue, Wed, Thu, Fri]
  startLocalTime: "09:00"
  endLocalTimeExclusive: "18:00"
  holidayCalendar: tenant-approved-calendar
  grantInterval: "[validFromUtc, validUntilUtc)"
  maxMfaAgeMinutes: 15

onMissingRequiredAttribute: DO_NOT_PERMIT
onEvaluationError: DO_NOT_PERMIT
```

These fields serve to **express the requirement**, not replace accurate translation into the policy engine's language. Some engines support ABAC time conditions directly; others require the PIP to normalize schedules and timestamps before PDP evaluation.

### Who May Modify Configuration?

The **PAP (Policy Administration Point)** or equivalent policy management process needs to control:

- Which tenant owns the time zone and calendar, and who is authorized to change them?
- Who is allowed to extend export hours from 18:00 to 22:00?
- Does editing a schedule affect all role bindings currently using that policy?
- Which policy version is loaded by the PDP, and from what time is it effective?
- Are DST transitions, holidays, and boundary points tested before publishing?

A schedule change can produce many **`DENY → PERMIT`** transitions at once. It must be treated as a permission change, with diffs, reviews, audits, and a rollback plan.

## 8. PEP, PDP, PIP, and the Time Collection Flow

```mermaid
sequenceDiagram
    actor User as User
    participant PEP as API / PEP
    participant PIP as PIP / attributes
    participant PDP as PDP
    participant PAP as Published policy store
    User->>PEP: POST /reports/R8/export
    PEP->>PEP: Authenticate session and tenant
    PEP->>PIP: Fetch membership, report, MFA, calendar
    PIP-->>PEP: Attributes with scope and trusted source
    PEP->>PEP: Read timestamp from trusted server clock
    PEP->>PDP: Evaluate subject/action/resource/context
    PAP-->>PDP: Currently effective policy version
    PDP-->>PEP: PERMIT / DENY / evaluation error
    alt Valid final PERMIT
        PEP->>PEP: Check execution conditions, safely release export
    else Non-PERMIT or exception
        PEP->>PEP: Do not export; record appropriate audit/metric
    end
```

The diagram is an illustrative architecture. The PDP may query the PIP directly, and the PAP does not need to participate in every request. The core requirement is that **time source, time zone, calendar, and policy version have clear provenance**.

### Attributes Must Be Classified

| Fact | Authoritative Source | If Missing / Unverifiable |
| --- | --- | --- |
| `subject.id` | Server-authenticated session/token | Do not proceed; authentication fails |
| `membership.role`, `active`, `tenantId` | IAM or membership store | Do not grant; distinguish `absent` from load error |
| `resource.status`, `classification`, `tenantId` | Database owning the report | Do not grant access on an unverifiable resource |
| `nowUtc` | Managed and monitored server clock | Do not evaluate time rules in a permissive direction |
| `tenantTimeZone` | Approved tenant configuration | Do not use a self-reported time zone from header/body |
| `holidayCalendar` | Calendar source with valid owner/version | Do not treat a calendar timeout as “not a holiday” |
| `grant.validFromUtc`, `validUntilUtc` | Entitlement/grant store | Do not synthesize an unbounded interval |
| `lastMfaAtUtc` | Verified session/IdP | Do not use a self-reported timestamp or stale session |
| `policyVersion` | Effective published release | Do not use a draft policy to grant access |

## 9. TypeScript: Evaluating a Time Window in the Tenant's Time Zone

The following example focuses on **windows not crossing midnight**. It uses `Intl.DateTimeFormat` with a **verified IANA time zone** to convert an absolute instant into local weekday and minute-of-day. Never add offsets manually.

```ts
type Weekday = "Mon" | "Tue" | "Wed" | "Thu" | "Fri" | "Sat" | "Sun";

type BusinessSchedule = {
  id: string;
  version: number;
  timeZone: string;          // From approved tenant configuration.
  weekdays: readonly Weekday[];
  startMinute: number;      // 09:00 = 9 * 60 = 540.
  endMinuteExclusive: number; // 18:00 = 18 * 60 = 1080.
};

function readLocalClock(now: Date, timeZone: string) {
  if (!(now instanceof Date) || !Number.isFinite(now.getTime())) {
    throw new Error("invalid-trusted-clock");
  }
  if (typeof timeZone !== "string" || timeZone.length === 0) {
    throw new Error("missing-time-zone");
  }

  // Unknown IANA time zones throw RangeError: PEP must fail closed.
  const formatter = new Intl.DateTimeFormat("en-US", {
    timeZone,
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const parts = formatter.formatToParts(now);
  const part = (kind: string): string | undefined =>
    parts.find(p => p.type === kind)?.value;

  const weekday = part("weekday");
  const hour = Number(part("hour"));
  const minute = Number(part("minute"));
  const validDays: Weekday[] = [
    "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun",
  ];
  if (
    !weekday || !validDays.includes(weekday as Weekday) ||
    !Number.isInteger(hour) || hour < 0 || hour > 23 ||
    !Number.isInteger(minute) || minute < 0 || minute > 59
  ) {
    throw new Error("invalid-local-clock-components");
  }
  return { weekday: weekday as Weekday, minuteOfDay: hour * 60 + minute };
}

function isWithinBusinessHours(
  trustedNow: Date,
  schedule: BusinessSchedule,
): boolean {
  if (
    !Number.isSafeInteger(schedule.version) ||
    schedule.version < 1 ||
    !Number.isInteger(schedule.startMinute) ||
    !Number.isInteger(schedule.endMinuteExclusive) ||
    schedule.startMinute < 0 ||
    schedule.endMinuteExclusive > 1440 ||
    schedule.startMinute >= schedule.endMinuteExclusive ||
    !Array.isArray(schedule.weekdays) ||
    schedule.weekdays.length === 0
  ) throw new Error("invalid-schedule");

  const local = readLocalClock(trustedNow, schedule.timeZone);
  return (
    schedule.weekdays.includes(local.weekday) &&
    local.minuteOfDay >= schedule.startMinute &&
    local.minuteOfDay < schedule.endMinuteExclusive
  );
}

const scheduleT1: BusinessSchedule = {
  id: "export-hours-T1",
  version: 3,
  timeZone: "Asia/Ho_Chi_Minh",
  weekdays: ["Mon", "Tue", "Wed", "Thu", "Fri"],
  startMinute: 9 * 60,
  endMinuteExclusive: 18 * 60,
};
```

**Limitations of this example:** the function handles same-day windows and **does not yet handle overnight shifts or holiday calendars**. Those two conditions require dedicated logic matching the business specification. The adapter loading the schedule must validate all fields, including the IANA ID, valid weekdays, and data source; it must never assign an arbitrary default time zone when tenant data is missing.

**Minute-level** precision fits the 09:00–18:00 rule: every instant in minute 08:59 is blocked, and every instant starting at minute 18:00 is blocked. If a policy requires boundaries down to the second or millisecond, the schedule representation must also increase its precision accordingly.

## 10. TypeScript: Combining Time, Role, Grant, MFA, and Resource

This is a **pure policy model** operating on facts that the server has already collected and verified. Required fields failing schema validation must result in an **evaluation error**, rather than producing a value favorable to `PERMIT`.

```ts
type Membership = {
  tenantId: string;
  role: "viewer" | "analyst" | "report_exporter";
  active: boolean;
  validFromUtc: string;
  validUntilUtc: string;
};

type Report = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "archived";
  classification: "internal" | "restricted";
};

type ExportContext = {
  subjectId: string;
  action: "report:export";
  activeTenantId: string;
  membership: Membership | null;
  report: Report | null;
  trustedNow: Date;
  lastMfaAtUtc: string | null;
  isHoliday: boolean;     // From calendar PIP, NOT from client.
  schedule: BusinessSchedule;
};

type Decision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

function parseVerifiedUtc(value: string): number {
  if (
    typeof value !== "string" ||
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(value)
  ) throw new Error("invalid-utc-timestamp");
  const ms = Date.parse(value);
  if (
    !Number.isFinite(ms) ||
    new Date(ms).toISOString().slice(0, 19) !== value.slice(0, 19)
  ) throw new Error("invalid-utc-timestamp");
  return ms;
}

function evaluateExport(input: ExportContext): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const { membership: m, report: r } = input;
  if (!(input.trustedNow instanceof Date) ||
      !Number.isFinite(input.trustedNow.getTime())) {
    throw new Error("untrusted-clock");
  }
  if (typeof input.isHoliday !== "boolean") {
    throw new Error("calendar-data-unavailable");
  }
  if (!m || !r) return deny("membership-or-report-not-found");
  if (
    m.active !== true ||
    (m.role !== "viewer" && m.role !== "analyst" &&
     m.role !== "report_exporter") ||
    (r.status !== "draft" && r.status !== "published" &&
     r.status !== "archived") ||
    (r.classification !== "internal" &&
     r.classification !== "restricted")
  ) return deny("invalid-or-inactive-attributes");

  if (m.tenantId !== input.activeTenantId ||
      r.tenantId !== input.activeTenantId) {
    return deny("tenant-mismatch");
  }
  if (m.role !== "report_exporter" ||
      r.status !== "published" ||
      r.classification !== "internal") {
    return deny("role-or-resource-not-allowed");
  }

  const nowMs = input.trustedNow.getTime();
  const grantStart = parseVerifiedUtc(m.validFromUtc);
  const grantEnd = parseVerifiedUtc(m.validUntilUtc);
  if (grantStart >= grantEnd) throw new Error("invalid-grant-interval");
  if (nowMs < grantStart || nowMs >= grantEnd) {
    return deny("grant-outside-validity-period");
  }
  if (!isWithinBusinessHours(input.trustedNow, input.schedule)) {
    return deny("outside-business-hours");
  }
  if (input.isHoliday) return deny("holiday");

  // No verified MFA => export permission cannot be granted yet.
  if (input.lastMfaAtUtc === null) return deny("mfa-required");
  const lastMfaMs = parseVerifiedUtc(input.lastMfaAtUtc);
  const ageMs = nowMs - lastMfaMs;
  if (ageMs < 0 || ageMs > 15 * 60 * 1000) {
    return deny("mfa-too-old-or-in-future");
  }
  return { effect: "PERMIT", reason: "export-within-approved-window" };
}
```

The example uses **`DENY` for deterministic data that fails the policy** and **throws for required configuration/timestamp errors**, so the PEP layer reports an evaluation error. Another engine might return `INDETERMINATE`; in both designs, the PEP **must not execute without a valid final `PERMIT`**.

TypeScript types alone are not enough to protect at runtime. If incoming data has `membership.active="true"`, a non-UTC `grantEnd`, or `isHoliday` unavailable due to a PIP timeout, the adapter must classify the error accurately; code must never silently substitute “active” or “not a holiday”.

## 11. Server-Side PEP: Never Use Client Clock or Time Zone

The report export API must authenticate first, obtain the tenant from a **verified** selection, and then fetch membership, report, schedule, and holiday calendar from authoritative sources. Only normalized facts are passed to the PDP.

```ts
async function requestReportExport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);

  let decision: Decision;
  let report: Report | null;
  let evaluatedAt: Date;

  try {
    const data = await loadExportAuthorizationData({
      subjectId: session.userId,
      tenantId,
      reportId,
    });
    // Adapter must distinguish: missing facts vs source loading failure.
    // Schedule, holiday, and MFA are all verified on the server.
    evaluatedAt = readTrustedServerInstant();
    report = data.report;
    decision = evaluateExport({
      subjectId: session.userId,
      action: "report:export",
      activeTenantId: tenantId,
      membership: data.membership,
      report,
      trustedNow: evaluatedAt,
      lastMfaAtUtc: await readVerifiedMfaInstant(session),
      isHoliday: data.isHolidayAt(evaluatedAt),
      schedule: data.tenantSchedule,
    });
  } catch (error) {
    await reportAuthorizationErrorBestEffort({
      action: "report:export",
      reportId,
      reasonCode: "time-or-attribute-evaluation-failed",
    });
    throw new ServiceUnavailableError();
  }

  await auditAuthorizationDecision({
    subjectId: session.userId,
    tenantId,
    reportId,
    policyVersion: "report-export-business-hours-v3",
    decision: decision.effect,
    reasonCode: decision.reason,
    evaluatedAt,
  });
  if (decision.effect !== "PERMIT" || !report) {
    throw new ForbiddenError();
  }

  // Before releasing the file or signed URL, re-check all
  // conditions that may have changed per business requirements.
  return createAuthorizedExportWithFinalCheck({
    reportId: report.id,
    tenantId,
    actorId: session.userId,
    evaluatedAt,
  });
}
```

**This is pseudocode with hypothetical adapters**, not a specific framework's API. `loadExportAuthorizationData` must verify the report ID/tenant and `data.isHolidayAt` must use the calendar for the tenant's correct local date. If the calendar service fails, it must not return `false` as though it were certainly not a holiday.

Checks before delivering the file must reflect the actual execution time. If export generation takes a long time, do not rely solely on a stale `evaluatedAt`. It must be explicitly designed **whether an action started on time may continue or must be re-checked at result creation/release time**.

## 12. Time Between Decision and Execution: TOCTOU

**TOCTOU (time-of-check to time-of-use)** occurs when the system determines permission at one moment, but the resource, role, or time condition changes before the action executes.

Suppose a request is permitted by the PDP at **17:59:58**, but the export task starts at **18:00:03**. There are at least two ways to define the business semantics:

1. **Authorize-at-request:** the action is accepted if conditions hold at intake; the remainder is allowed to complete under an issued capability/job with bounded lifetime and scope.
2. **Authorize-at-use:** permissions must still hold at the moment data is actually read/exported or the result is released; past 18:00 it must stop or be denied.

There is no single right answer for every product. **Requirements must decide upfront**, especially when an action can exfiltrate data or create hard-to-revoke effects. The examples and exercises in this lesson prioritize **authorize-at-use** for sensitive data exports.

### Constraints at Write or Export Time

For an action updating a time-bound attribute, database update conditions can help limit races:

```sql
-- PostgreSQL-style example; :verified_tenant_id is server-verified.
-- DB clock must be synchronized / satisfy the approved time model.
UPDATE temporary_grants
SET last_used_at = CURRENT_TIMESTAMP
WHERE id = :grant_id
  AND tenant_id = :verified_tenant_id
  AND valid_from_utc <= CURRENT_TIMESTAMP
  AND CURRENT_TIMESTAMP < valid_until_utc
  AND active = TRUE
RETURNING id, tenant_id;
```

This SQL statement only illustrates the **grant interval constraint at write time**; it **does not check role, MFA, resource, or local business hours**. Those conditions must be enforced in the appropriate place and kept consistent with commit time. If multiple clocks are used (PDP, API, database), there must be a synchronization strategy and an approved skew tolerance.

For exports, signed URLs, email attachments, or disseminated data, you cannot “roll back” content a recipient has already downloaded. Therefore, **a final check right before publishing data** is just as important as the check when creating the request.

## 13. Background Jobs, Shifts, and Temporary Privileges

An asynchronous job's execution time can differ widely from when the user clicked the button:

```mermaid
sequenceDiagram
    actor User as User
    participant API as API / PEP
    participant Queue as Queue
    participant Worker as Worker / PEP
    participant PDP as PDP / PIP
    participant Store as Resource
    User->>API: Request export at 17:58
    API->>PDP: Check job creation permission
    PDP-->>API: PERMIT
    API->>Queue: Store job, actor, tenant, resource, action
    Queue->>Worker: Run job at 18:05
    Worker->>PDP: Re-check time context and grant
    alt Authorize-at-use and no longer PERMIT
        Worker->>Worker: Do not publish data; log reason
    else PERMIT still valid
        Worker->>Store: Read/export within exact scope
    end
```

**Merely carrying `authorized=true` in the job payload is insufficient** if permission must be verified at runtime. Clients and job producers can have bugs, and grants may have been revoked. A signed *delegated capability* with appropriate scope, expiry, and revocation mechanism can be used if the business intentionally permits completion after hours; in that case its bounds must be accurately modeled rather than treating an arbitrary boolean as proof.

### Overnight Shifts

For on-call support staff working 22:00–06:00, you must clearly define which shifts may start on which days, who approves exceptions, and whether the holiday calendar applies to the start day or each local day. For instance, allowing shifts starting Friday and ending Saturday morning **cannot** be written as `weekday in Mon..Fri && hour >= 22 || hour < 6` without proper parentheses/scoping: that expression could allow 00:00–06:00 on unintended days.

When this type of rule is needed, model **a shift as an object with approved `startInstant`/`endInstant`**, and check the subject's relationship to that shift, instead of combining ambiguous hour and weekday conditions.

## 14. Caching, Clocks, and Time-Dependent Failures

Caching can improve latency, but **time conditions expire on their own even without any permission-change event**. A `PERMIT` at 17:59 is no longer trustworthy at 18:01 simply because its technical cache TTL has not elapsed.

| Cached Data Type | Risk | Design Measure |
| --- | --- | --- |
| Role/membership | Revoked permissions stay effective | TTL and invalidation scoped by tenant/subject |
| Time-limited grant | Cache persists past `validUntilUtc` | Cache lifetime must not exceed grant expiry |
| `PERMIT` decision | Old decision used outside time window | TTL must not cross the next time boundary; recompute with fresh context |
| Holiday calendar | Ad-hoc holiday not yet updated | Calendar version, freshness, and refresh mechanism |
| Tenant time zone | Tenant changes setting or TZDB version updates | Config versioning, invalidation, testing on change |
| MFA/session age | MFA was fresh enough on previous request but now expired | Bind cache to session, MFA timestamp, and max age |
| Policy version | PDP uses stale schedule version | Version pinning and atomic rollout, rollout monitoring |

For time-sensitive decisions, maximum TTL should be bounded by the **earliest expiration point** across grant, time window, MFA, and other mutable conditions. For example, if only 8 seconds remain before 18:00, caching `PERMIT` for 5 minutes is unacceptable.

### When Dependencies Fail

| Failure | Meaning | Behavior |
| --- | --- | --- |
| Insufficient role or verified expired grant | Condition not satisfied | `DENY` |
| Calendar provider timeout | Unknown whether today is a holiday | Do not execute; evaluation error or `INDETERMINATE` |
| Invalid time zone configuration | Cannot reliably convert time | Do not execute; configuration alert |
| Server clock error or drift beyond threshold | Trusted time is unknown | Do not execute time-dependent actions |
| Valid JWT but MFA timestamp has wrong type | Cannot evaluate MFA age | Do not grant; data error |
| PDP cannot load policy version | No valid rule set available | Do not execute; do not use draft |
| `NOT_APPLICABLE` on one rule | That rule does not apply | Check other rules; if no final `PERMIT`, block |

**Fail-closed does not always mean returning HTTP `403`.** Deterministically insufficient permission can return `403` or `404` per API design. When unable to evaluate due to a system error, it may return `500`/`503`; in all cases **do not execute the action without a valid final `PERMIT`**.

## 15. Auditing Time-Dependent Decisions

When investigating why a request was blocked or allowed, logging only “outside-hours” is insufficient without knowing **the policy, time zone, and timestamp used**.

An internal audit event can include:

```json
{
  "event": "authorization.decision",
  "subjectId": "u17",
  "action": "report:export",
  "resourceId": "R8",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "outside-business-hours",
  "evaluatedAtUtc": "2026-11-28T11:00:00Z",
  "timeZone": "Asia/Ho_Chi_Minh",
  "scheduleId": "export-hours-T1",
  "scheduleVersion": 3,
  "policyId": "report-export-business-hours",
  "policyVersion": 3
}
```

In this example, 11:00 UTC corresponds to 18:00 in `Asia/Ho_Chi_Minh`, so it lies **outside** `[09:00,18:00)`; that date might also be a non-working day. Auditing must record reasons **matching the actual check order and application convention**, rather than guessing the cause solely from the result.

Do not log raw tokens, MFA secrets, report contents, or full personal data in audits. For time policies, you may store decision time, execution time, calendar version, and request correlation ID to verify discrepancies caused by TOCTOU. Protect logs by role and tenant.

## 16. Access Time Testing Matrix

Tests must verify **time boundaries, data sources, scope, and side effects**, not just a single mid-day request. Use a controlled fake clock (*fake clock*) in unit tests instead of relying on the test runner's real system clock.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Monday 08:59:59 in tenant time zone | `DENY` for outside hours |
| T02 | Monday 09:00:00 | Time valid; still must satisfy role/resource/MFA |
| T03 | Monday 17:59:59 | Time valid |
| T04 | Monday 18:00:00 | `DENY` at exclusive end boundary |
| T05 | Saturday 10:00 | `DENY` per working-days schedule |
| T06 | Tenant holiday, mid-day | `DENY` |
| T07 | Calendar PIP timeout | Do not execute; evaluation error |
| T08 | Invalid configured time zone | Do not execute; configuration error |
| T09 | Client sends valid-looking fake `requestTime` | Does not alter server's trusted time |
| T10 | Same UTC instant, tenants in two different time zones | Results follow each tenant's local schedule |
| T11 | DST transition day: nonexistent local time | Does not generate wrong instant from ambiguous local time |
| T12 | DST end day: repeated local time | Policy handles each instant per rules |
| T13 | Grant `now == validFromUtc` | Proceeds because start is inclusive |
| T14 | Grant `now == validUntilUtc` | `DENY` because end is exclusive |
| T15 | MFA exactly at 15-minute threshold | Proceeds if policy uses `<= 15 minutes` |
| T16 | MFA older than 15 minutes | `DENY` |
| T17 | MFA timestamp in the future or wrong type | Does not produce `PERMIT`; error/deny with accurate reason |
| T18 | `viewer@T1` requests export during hours | `DENY`: lacks role |
| T19 | `report_exporter@T1` requests T2 report | `DENY`: cross-tenant |
| T20 | `restricted` report, valid role and time | `DENY` per internal-export policy |
| T21 | Request accepted at 17:59, job runs at 18:05 | Re-checked under **authorize-at-use**, no export |
| T22 | Cached `PERMIT` crosses 18:00 | Expired decision must not be used |
| T23 | Policy changes window 18:00 → 22:00 | Test `DENY → PERMIT` permission diff, review, and versioning |
| T24 | PDP/PIP failure or missing required attribute | Do not execute, audit failure |

### Invariants to Verify

```text
No valid final PERMIT
  => Protected action is not executed.

Valid role but wrong tenant/resource
  => Must not PERMIT merely because timestamp is valid.

Local time before window or at endExclusive
  => Must not execute time-window-dependent action.

Expired grant, stale MFA, or mandatory calendar failed to load
  => Must not synthesize PERMIT via fallback.

After permission expires under policy
  => Caches and jobs must not extend permissions beyond rules.
```

There should be integration tests across the API, export/file gateway, and job worker verifying **no report/file is returned or released** when a decision is denied. For write actions, re-read the database to confirm no mutations occurred. For asynchronous operations, test both enqueue time and execute time.

## 17. Applied Exercise: Case File Access During Shifts

An enterprise support system has tenants `A` and `B`. Users have roles `support_agent`, `support_lead`, `auditor`. Case files contain `id`, `tenantId`, `assignedTo`, `classification`, `status`, `version`. Business rules:

1. `support_agent` may view `internal` case files assigned to them during an **approved shift**.
2. `support_lead` may view `restricted` case files of their tenant if their MFA session is valid within 10 minutes.
3. Regular shifts are 09:00–18:00 Monday–Friday in the tenant's time zone; night shifts are 22:00–06:00 per a separately approved schedule.
4. Emergency support grants expire at a UTC instant and require post-use audit.
5. List APIs, attachment downloads, and export jobs must all obey tenant/object/time conditions.

**Practice tasks:**

1. Write the policy by subject/action/resource/context. Distinguish tenant roles and actual resources.
2. Choose how to store shifts as grants with `startInstant`/`endInstant`, avoiding start-day bugs across midnight.
3. Identify trusted sources for clock, time zone, MFA, holiday calendar, membership, and assignment data.
4. Write `[start,end)` boundary conventions for shifts, temporary grants, and MFA age.
5. Describe how PDP/PEP handle calendar/MFA PIP timeouts.
6. Design handling when a job starts after the user's permission has expired.
7. Design at least ten tests covering DST, night shifts, cross-tenant, wrong role, wrong owner/assignee, stale MFA, grant expiration, and stale `PERMIT` cache.
8. State what audit information must be retained to explain decisions and support schedule-change reviews.

**Self-check hints:** a 22:00–06:00 shift needs to check **which day the shift started**, not just the current day. Role `support_lead@A` grants no access in B. `restricted` case files require the right MFA condition; valid hours do not replace object checks. If work is queued during hours but runs outside hours, handling must follow the defined validity model rather than granting permission through an `authorized=true` flag in the payload.

## 18. Time-Based Policy Design Checklist

- [ ] Clearly describe which actions are subject to time restrictions and why.
- [ ] Distinguish session/token lifetime, MFA, entitlement, and access time windows.
- [ ] Evaluation clock comes from a trusted server/infrastructure source with drift monitoring.
- [ ] Time zone configuration is a verified IANA ID; never trust self-reported headers/bodies.
- [ ] Weekdays, time windows, and inclusive/exclusive boundaries are written unambiguously.
- [ ] Rules exist for overnight shifts, DST, and holiday calendars if required by the business.
- [ ] Grants have UTC start/end timestamps; never default to unbounded validity.
- [ ] MFA and session age are checked against verified timestamps, not spoofable flags.
- [ ] RBAC, tenant, owner/ACL, and resource status are checked alongside time conditions.
- [ ] Mechanisms exist to handle `DENY`, missing attributes, `INDETERMINATE`, and exceptions without granting access.
- [ ] Decisions are enforced only at the server-side PEP, not in the frontend or via client timestamps.
- [ ] Explicitly decided between **authorize-at-request** and **authorize-at-use**, including for jobs and exports.
- [ ] Cached `PERMIT` entries cannot outlive time-window or grant expiration bounds.
- [ ] Schedule/time-zone/calendar changes are reviewed, versioned, tested, and audited.
- [ ] Tests cover boundaries, weekends, holidays, cross-tenant, attribute errors, DST, TOCTOU, and late-running jobs.

## 19. Key Takeaways

**Access time is a contextual ABAC condition**, supplementing roles, object permissions, and tenant scope; it **does not replace** those checks. To design it properly, distinguish UTC instants from local time, use IANA time zones, and precisely define `[start,end)` boundaries, holidays, shifts, and MFA age. PEP/PDP/PIP must rely on trusted clocks and attributes, handle errors so that **without a valid `PERMIT`, nothing executes**, and control TOCTOU, caching, and asynchronous jobs. A good time policy is **explainable, auditable, version-controlled, and tested at boundary timestamps**.
