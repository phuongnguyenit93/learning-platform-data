# Environment Attributes — Environment Attributes in ABAC

## 1. Same Person, Same Resource, Why Can the Decision Differ?

Lan has permission to export invoice reports for the tenant she manages. At 09:00, Lan sends a request from a managed device over an access path permitted by the organization. The system accepts it.

At 23:30, the same account requests to export the report from a different connection, without valid device-status evidence. Depending on the designed policy, the system may deny the request or require completing an additional condition.

The identity and report name have not necessarily changed. The **execution context of the operation** has changed.

In ABAC, access decisions are evaluated from attributes of the subject, resource, operation, and, when appropriate, environmental conditions. NIST SP 800-162 presents these information groups as inputs to policy evaluation. [NIST SP 800-162 — ABAC Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

**Environment attributes** describe the conditions surrounding an access request: evaluation time, network context, operational state, or relevant contextual signals that policies use.

This lesson focuses on how to define, collect, and use those attributes. The key point to grasp is that an appropriate value in the request is insufficient by itself to become trustworthy evidence for authorization.

## 2. Distinguishing Environment Attributes from Other Groups

An access request can be modeled as follows:

| Group | Question | Examples |
| --- | --- | --- |
| Subject | Who or which workload is requesting? | subjectId, tenant membership, granted capabilities |
| Resource | Which object is targeted for access? | reportId, owning tenant, data sensitivity |
| Action | What operation is desired? | read-summary, export, refund |
| Environment | Under what conditions is the request occurring? | Timestamp, observed network zone, operational condition |

Example:

```text
subject:
  user-lan, active, has report export capability

resource:
  report-731, belongs to tenant acme

action:
  export

environment:
  evaluation time 09:00 in business time zone
  request arrived through a verified access path
  device signal satisfies policy and is fresh
```

### 2.1. Not Every Changing Attribute Is an Environment Attribute

A user's department may change yet is still typically modeled as a subject attribute. A document's sensitivity may be updated yet remains a resource attribute.

Deployment environment `production` may be an attribute of the resource or target service. Device security posture may be modeled under device, device subject, or session context depending on the system.

There is no benefit in merely renaming a group and blurring its meaning. Document clearly which object an attribute describes, where it comes from, and which request it is bound to.

In this lesson's examples, device posture is placed in context for clarity of presentation. This does not mean every ABAC model must categorize it in the exact same environment category.

### 2.2. A Suitable Context Does Not Automatically Grant Business Permissions

A person on the corporate network during business hours is not necessarily permitted to view reports for every tenant.

Environmental conditions typically supplement subject, resource, and action conditions:

```text
Has report export permission
AND report is within permitted tenant scope
AND timestamp is within permitted window
AND network context meets conditions
AND suitable device evidence exists
```

If a business condition is not met, favorable environmental conditions do not compensate for it, unless the policy defines an explicit exception flow.

## 3. Common Environment Attributes

### 3.1. Time and Execution Schedule

Examples:

```text
evaluationTime
businessTimeZone
businessHours
maintenanceWindow
```

These can restrict operations to a time window, operational schedule, or approved timeframe.

Distinguish among:

- The time the server evaluates the policy.
- The time another system observed a signal.
- The time the user logged in.
- The time self-reported by the client.
- The time a job was scheduled versus when it actually runs.

These timestamps carry different meanings. A `clientTime` field in the request should not be used by the caller to self-prove the operation falls within allowed hours.

### 3.2. Network Context

Signals may include source address determined via trusted infrastructure, private access endpoint, network zone, or managed remote access path.

Examples:

```text
sourceNetworkZone = APPROVED_REMOTE_ACCESS
privateEndpointId = endpoint-billing-prod
```

An IP address may represent a shared NAT, proxy, or VPN gateway. It does not yet confirm who sits behind the device, whether the device is secure, or whether the request has business permission.

NIST SP 800-207 states that assets or accounts should not be implicitly trusted solely based on network or physical location. Therefore, "coming from the internal network" must be understood as a scoped condition, not a license to access every resource. [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final).

### 3.3. Device and Session Signals

A policy may require a managed device, compliance with security policies, or a valid check status. This evidence must be bound to the exact device and session or request being evaluated.

Examples:

```text
devicePosture = COMPLIANT
devicePostureObservedAt = measured timestamp
devicePostureIssuer = permitted device management service
```

A `managedDevice=true` cookie created by the client does not carry the same value as a result from a verified device management source. Similarly, browser name or operating system in User-Agent is insufficient to prove a device is managed.

"Compliant" is an outcome against a specific check suite and policy version. It does not guarantee the device is completely risk-free.

### 3.4. Risk and Anomaly Signals

A system may use session anomaly detection results, device alerts, or a risk level computed from a specified source.

Before using them, know:

| Aspect | Question |
| --- | --- |
| Meaning | Under which model are low/high values defined? |
| Subject | Does risk belong to user, device, session, or request? |
| Time | When was it computed and until when is it valid? |
| Coverage | What did the data source observe? |
| Error handling | Is failure to fetch the signal misinterpreted as low risk? |

Do not default risk score to 0 when the risk API times out. "No information available" must differ from a result confirmed as low risk by a trusted source.

### 3.5. Operational and Workload Conditions

For workloads, context can relate to runtime environment, deployment window, status of an approved batch run, or verified platform info.

An overnight reconciliation job should not be subjected to employee business-hours schedules just because it calls the same service. Policies must match the subject type and task, while ensuring users cannot self-claim to be a workload to take an easier branch.

## 4. An Attribute Needs More Than a Name and Value

When a policy reads `devicePosture = COMPLIANT`, the system must be able to answer at least:

```text
Who created the value?
Does that source have authority to provide this attribute?
Which subject, device, or request does the value describe?
When was it observed?
How long can it still be used?
Was the data modified in transit?
Is there a newer change or revocation?
```

NIST SP 800-205 is dedicated to implementation and standardization issues for attributes in access control systems. This document helps focus on the attribute system rather than viewing policy merely as string comparisons. [NIST SP 800-205 — Attribute Considerations for Access Control Systems](https://csrc.nist.gov/pubs/sp/800/205/final).

An illustrative evidence model:

```json
{
  "attribute": "devicePosture",
  "value": "COMPLIANT",
  "deviceId": "device-731",
  "subjectId": "user-lan",
  "issuer": "device-security-service",
  "observedAt": "2026-11-26T01:58:00Z",
  "validUntil": "2026-11-26T02:03:00Z",
  "evidenceVersion": "posture-184"
}
```

This is hypothetical data to explain the model, not a product schema.

### 4.1. Having an Issuer Does Not Mean It Is Trusted

A caller can write any `issuer` field in JSON. The system must verify the source through an appropriate mechanism, such as an authenticated channel, service identity, or integrity-checked evidence.

If signed evidence is used, verification must also check that mechanism's conditions, such as issuer, audience, and expiration. A valid signature does not by itself prove the value is fresh or bound to the current request.

### 4.2. Binding Evidence to the Exact Target

Good posture evidence from device A should not grant permission for a request from device B. A risk signal from an old session cannot automatically represent a new session.

Identify the right binding keys: subject, device, session, request, workload, or resource. The binding mechanism must be verified by a trusted party; comparing two strings sent together by the client does not create a trustworthy binding.

### 4.3. Normalized Values Must Preserve Meaning

Strings `true`, `TRUE`, `1`, and boolean `true` should not be arbitrarily converted across layers. Similarly, `internal`, `trusted`, and `private` may be used by different teams with different meanings.

Define data types, valid value sets, and schemas. When data has the wrong type or is unrecognized, handle it explicitly rather than treating it as the safe case.

## 5. Collecting Context at the Trust Boundary

An illustrative architecture:

```mermaid
flowchart LR
    C["Client sends request"] --> E["Authenticated edge or API"]
    E --> PEP["Policy enforcement point"]
    CLK["Server clock"] --> CTX["Verified context assembly"]
    NET["Trusted network observation"] --> CTX
    DEV["Device posture source"] --> CTX
    PEP --> CTX
    CTX --> PDP["Policy decision point"]
    PDP --> RES["Decision and reasons"]
    RES --> PEP
    PEP --> APP["Execute operation if permitted"]
```

Common terminology:

- **PEP — Policy Enforcement Point**: where the operation is blocked or allowed to execute.
- **PDP — Policy Decision Point**: where policies are evaluated from inputs.
- **PIP — Policy Information Point**: source or mechanism providing attribute information.

A small system may place these components in the same process. Separating roles helps clarify who is responsible for data sources, evaluation, and enforcement.

### 5.1. Do Not Directly Read Self-Asserted Client Headers as Trusted Context

Dangerous example:

```http
X-Device-Compliant: true
X-Network-Zone: corporate
X-Current-Time: 2026-11-26T09:00:00+07:00
```

If the backend directly uses these headers without protection mechanisms, callers can pick values favorable to the policy.

In an architecture with a gateway, metadata added by the gateway after verification can be used, provided both the access path and header handling are protected. The backend must identify trusted calling sources; values from external requests must not enter the same trust zone.

### 5.2. Be Careful with X-Forwarded-For

Behind a reverse proxy, the direct peer address is usually the proxy. However, taking the first element of X-Forwarded-For does not automatically yield a trustworthy IP.

MDN notes that values not added by a trusted proxy can be spoofed; using this header for access control requires understanding the proxy chain and direct connection paths to the server. [MDN — X-Forwarded-For, Security and privacy concerns](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For#security_and_privacy_concerns).

The design must specify which proxies are trusted, how proxies handle incoming headers, how the source address is selected, and whether the backend can be reached bypassing the proxy.

### 5.3. Cloud Signals Have Specific Semantics

AWS IAM provides condition context keys such as `aws:CurrentTime` and `aws:SourceIp`. AWS documentation specifies each key's presence and type; for instance, SourceIp may be absent when calling through a VPC endpoint.

The same documentation warns that UserAgent is caller-provided and therefore unsuitable as evidence preventing unauthorized callers from sending requests. [AWS IAM — Global condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html).

When applying a product, read the exact semantics of keys and operators. One cannot infer "absent field means automatic deny" for every policy language or operator.

## 6. Time Must Have Clear Semantics

### 6.1. Use Evaluation Time from a Server Source

A policy "export only from 08:00 to before 18:00" must specify which timestamp is the input. Typically, capture one `Instant` from the server clock at evaluation time and use it consistently throughout the decision.

If each condition reads time separately, a request near a boundary could be evaluated with two different timestamps. A single time snapshot helps explain and reproduce decisions.

Server clocks and signal sources must also be operated so skew stays within limits accepted by the system.

### 6.2. Distinguish Instant from Local Time

An `Instant` identifies a point on the timeline. A condition like "08:00" also needs a business time zone.

Example:

```text
evaluationTime = 2026-11-26T02:00:00Z
businessZone   = Asia/Ho_Chi_Minh
localTime      = 09:00
```

Do not depend on the host machine's default time zone, as development and production environments may differ. A client-sent time zone should also not alter the organization's permission window.

If the business operates in a region with daylight saving transitions, define how nonexistent or repeated local times are handled. A fixed offset is not always equivalent to a time zone with historical rules.

### 6.3. Define Interval Boundaries

This lesson uses a half-open interval:

```text
[08:00, 18:00)
```

Meaning exact 08:00 is considered within hours, while exact 18:00 is outside hours.

A Monday-to-Friday schedule does not describe holidays or special exceptions. If a policy requires an official working calendar, a calendar source and appropriate update mechanism are needed.

An overnight window, such as 22:00–02:00, needs an additional rule for applicable days. Whether Saturday 01:00 belongs to Friday's shift or is blocked under Saturday's schedule must be decided before writing conditions.

## 7. Freshness, Missing Data, and Attribute Source Errors

### 7.1. Receipt Time Does Not Replace Observation Time

A service might return a result right at 09:00 while posture data was measured last week. `receivedAt = 09:00` does not make that state fresh data.

It may be necessary to consider:

```text
observedAt  -> when the event or state was observed
receivedAt  -> when the current system received the data
validUntil  -> when the source or contract stops allowing use
policyTTL   -> maximum data age accepted by the policy
```

The maximum age accepted by the policy may be shorter than the validity window offered by the source. Evidence still valid per the source may fail requirements for a sensitive operation.

### 7.2. Missing, Unknown, False, and Error Are Not the Same

| Status | Illustrative meaning |
| --- | --- |
| Known-compliant | Valid source confirms device meets conditions |
| Known-noncompliant | Valid source confirms device does not meet conditions |
| Missing | Required attribute is absent |
| Unknown | Source has not determined status |
| Stale | Data exists but is too old per policy |
| Error | Unable to fetch or evaluate data |

If a policy requires compliant device evidence, missing, unknown, or stale states do not satisfy that requirement. Do not turn them into compliant to avoid technical errors.

The system can distinguish **Deny** from **Indeterminate** decisions for operations and explaining root causes. Nevertheless, enforcement points for sensitive operations should proceed only upon receiving a permit result per contract.

Decision names in the example are an explanatory model for this lesson; specific policy languages may define additional outcomes and combining algorithms.

### 7.3. Signal Errors Should Not Make Conditions Disappear

A policy requiring device posture that drops that condition altogether when the posture service times out opens an alternate access path precisely when evidence is missing.

Availability can be designed using still-valid caches, redundant sources, or an approved fallback flow with explicit conditions. Those choices must have clear semantics, rather than a default allow branch on exceptions.

## 8. Designing an Export Policy with Environmental Conditions

Consider an invoice reporting application. The illustrative policy requires:

1. Subject is active and has the export capability.
2. Report belongs to a tenant the subject is permitted to operate on.
3. Action is export.
4. Evaluation time is from 08:00 to before 18:00, Monday through Friday, in Asia/Ho_Chi_Minh.
5. Request traverses an approved network zone per verified observation.
6. Device meets requirements per verified and sufficiently fresh evidence.

In the example, the network signal has a maximum age of two minutes and the posture signal has a maximum age of five minutes. Numbers serve the teaching scenario; they are not universal baselines.

A conceptual policy description:

```yaml
policyId: billing-report-export
version: 3
target:
  action: export
requirements:
  subjectActive: true
  exportEntitlement: required
  sameTenant: required
  businessTime:
    zone: Asia/Ho_Chi_Minh
    weekdays: [MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY]
    startInclusive: "08:00"
    endExclusive: "18:00"
  network:
    expected: APPROVED
    maximumAgeSeconds: 120
  device:
    expected: COMPLIANT
    maximumAgeSeconds: 300
onMissingRequiredEvidence: no-permit
```

This is illustrative YAML showing how to express intent, not a configuration runnable directly in a policy engine. It must be translated into the chosen system's semantics, including how it combines with other policies.

## 9. Java Example: Evaluating Against a Time Snapshot

The snippet uses Java 17+ with no framework dependencies.

Key assumptions:

- Subject and report are constructed from verified server-side data.
- `exportAllowed` is the outcome of the application's permission-management mechanism, not a client-sent boolean.
- Context is assembled by a trusted component after verifying source, integrity, and device/session binding.
- Request ID is an internal value passed consistently through the processing flow.
- The evaluation clock is injected via `Clock`.
- The example does not cache decisions and does not implement evidence collection or verification.

```java
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Objects;

enum Action {
    READ,
    EXPORT
}

enum Effect {
    PERMIT,
    DENY,
    INDETERMINATE
}

enum NetworkZone {
    APPROVED,
    OTHER,
    UNKNOWN
}

enum DevicePosture {
    COMPLIANT,
    NON_COMPLIANT,
    UNKNOWN
}

record Subject(
        String id,
        String tenantId,
        boolean active,
        boolean exportAllowed
) {
    Subject {
        Objects.requireNonNull(id);
        Objects.requireNonNull(tenantId);
    }
}

record Report(String id, String tenantId) {
    Report {
        Objects.requireNonNull(id);
        Objects.requireNonNull(tenantId);
    }
}

record Evidence<T>(
        T value,
        Instant observedAt,
        Instant validUntil
) {
    Evidence {
        Objects.requireNonNull(value);
        Objects.requireNonNull(observedAt);
        Objects.requireNonNull(validUntil);

        if (!observedAt.isBefore(validUntil)) {
            throw new IllegalArgumentException("Invalid evidence interval");
        }
    }

    boolean usableAt(Instant now, Duration maximumAge) {
        return !now.isBefore(observedAt)
                && now.isBefore(validUntil)
                && now.isBefore(observedAt.plus(maximumAge));
    }
}

record EnvironmentContext(
        String requestId,
        String subjectId,
        String deviceId,
        Evidence<NetworkZone> network,
        Evidence<DevicePosture> posture
) {
    EnvironmentContext {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(deviceId);
    }
}

record Decision(
        Effect effect,
        String reason,
        Instant evaluatedAt
) {}

final class ReportExportPolicy {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");
    private static final LocalTime START = LocalTime.of(8, 0);
    private static final LocalTime END = LocalTime.of(18, 0);
    private static final Duration NETWORK_MAX_AGE =
            Duration.ofMinutes(2);
    private static final Duration POSTURE_MAX_AGE =
            Duration.ofMinutes(5);

    private final Clock clock;

    ReportExportPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    Decision evaluate(
            Subject subject,
            Report report,
            Action action,
            String requestId,
            EnvironmentContext environment
    ) {
        Instant now = clock.instant();

        if (subject == null || report == null
                || action == null || requestId == null) {
            return new Decision(
                    Effect.INDETERMINATE, "MISSING_INPUT", now);
        }

        if (!subject.active()
                || !subject.tenantId().equals(report.tenantId())
                || action != Action.EXPORT
                || !subject.exportAllowed()) {
            return new Decision(
                    Effect.DENY, "BUSINESS_ACCESS_NOT_ALLOWED", now);
        }

        ZonedDateTime local = now.atZone(BUSINESS_ZONE);
        DayOfWeek day = local.getDayOfWeek();
        LocalTime time = local.toLocalTime();

        if (day == DayOfWeek.SATURDAY
                || day == DayOfWeek.SUNDAY
                || time.isBefore(START)
                || !time.isBefore(END)) {
            return new Decision(
                    Effect.DENY, "OUTSIDE_BUSINESS_WINDOW", now);
        }

        if (environment == null
                || environment.network() == null
                || environment.posture() == null) {
            return new Decision(
                    Effect.INDETERMINATE, "MISSING_CONTEXT", now);
        }

        if (!requestId.equals(environment.requestId())
                || !subject.id().equals(environment.subjectId())) {
            return new Decision(
                    Effect.DENY, "CONTEXT_BINDING_MISMATCH", now);
        }

        if (!environment.network().usableAt(now, NETWORK_MAX_AGE)
                || !environment.posture().usableAt(
                    now, POSTURE_MAX_AGE)) {
            return new Decision(
                    Effect.INDETERMINATE, "UNUSABLE_EVIDENCE", now);
        }

        NetworkZone network = environment.network().value();
        DevicePosture posture = environment.posture().value();

        if (network == NetworkZone.UNKNOWN
                || posture == DevicePosture.UNKNOWN) {
            return new Decision(
                    Effect.INDETERMINATE, "UNKNOWN_CONTEXT", now);
        }

        if (network != NetworkZone.APPROVED
                || posture != DevicePosture.COMPLIANT) {
            return new Decision(
                    Effect.DENY, "ENVIRONMENT_NOT_ALLOWED", now);
        }

        return new Decision(Effect.PERMIT, "POLICY_MATCHED", now);
    }
}
```

### 9.1. What Is Demonstrated in the Code

All comparisons use the same `now`. Time conditions do not depend on the host machine's default time zone.

A signal is accepted when observation time is not after evaluation time, `validUntil` has not been reached, and the policy's maximum age has not been hit. At exact expiration, the condition returns false.

In the example, a signal with an observation time in the future is treated as unusable. A system allowing small clock skew can design a separate tolerance; tolerance must have an explicit limit, rather than skipping time checks.

If business inputs already show the request is not allowed, the policy returns Deny without calling additional signal sources. Therefore, when multiple issues exist simultaneously, the reason reflects the check branch that decided the outcome, not an exhaustive list of every issue.

### 9.2. Data Types Do Not Automatically Create Trust

Naming a class `EnvironmentContext` or using enums does not authenticate the issuer. If a controller receives client JSON and constructs these records directly, the input assumptions are violated.

The code only checks binding by request and subject already present in context. Which `deviceId` the posture actually belongs to and whether that device belongs to the current request must be verified earlier by the context-assembly component.

Similarly, `Report.tenantId` must come from the resource record properly fetched by the server, not a tenantId filled in by the client to match the subject.

### 9.3. Enforcement Point Proceeds Only on Permit

The calling flow must check the exact effect:

```java
Decision decision = policy.evaluate(
        subject,
        report,
        Action.EXPORT,
        requestId,
        environment
);

if (decision.effect() != Effect.PERMIT) {
    throw new SecurityException("Export is not permitted");
}

// Perform only the authorized export operation here.
```

Do not write "if effect is not DENY then permit," because that would let Indeterminate pass through.

Applications must map errors and logs per their contract. Do not return all internal reasons to parties not authorized to know configuration or control state.

### 9.4. Scope Not Yet Implemented

The example does not yet support holiday calendars, overnight windows, risk sources, step-up authentication checks, policy combining, or more granular per-report conditions.

If placed in a multi-policy system, specify clearly how results from this policy combine with remaining policies. Whether a Deny can be overridden by another Permit depends on chosen semantics; do not assume every engine shares the same rules.

An unexpected evaluation error must also be handled by the enforcement point per contract. Catching an exception and continuing the export breaks the boundaries the policy intends to enforce.

## 10. Caching and Time-Bounded Decisions

### 10.1. Do Not Cache Solely by userId

Suppose Lan receives Permit when using device A over a valid access path. If cached by userId, a request from device B or for another resource could inadvertently receive that decision again.

A cache key must reflect all inputs affecting the decision in the specific model, such as subject, resource, action, tenant scope, session, device, and policy version.

For attributes changing per request such as network observations, a prior decision cannot always be reused. One option is caching only evidence within allowed limits, then re-evaluating the policy for each request.

### 10.2. Cache Expiration Must Respect the Earliest Boundary

A Permit at 17:59:50 should not be kept for ten minutes if the policy stops permitting at 18:00.

A conceptual bound for expiration time:

```text
decisionExpiresAt must not be later than any relevant milestone:

  evaluatedAt + decision age limit
  observedAt + age limit of each signal
  validUntil of each piece of evidence
  next policy time boundary
  expiration of permissions or sessions the decision depends on
```

Picking the earliest milestone handles only known time limits. New events such as permission revocation, device becoming noncompliant, or policy change may require invalidating the cache earlier.

Specify acceptable revocation latency and update mechanisms. A TTL is not proof that every change takes effect immediately.

### 10.3. A Consistent Snapshot Does Not Mean Forever Accurate

A snapshot helps explain the state used at evaluation time. Afterward, the user may change networks, the device may raise an alert, or business permissions may be revoked.

For fast operations, policies can be defined to decide at execution time. For long sessions, streams, or background tasks, specify at which points re-evaluation is required and what happens when conditions cease to hold.

Do not use a Permit from the start of a session as permission for every subsequent operation unless the contract permits it.

## 11. Asynchronous Tasks Need to Identify Whose Context Applies

An export request can pass through a queue:

```text
User requests export
        |
        v
System records job
        |
        v
Worker runs later
        |
        v
Creates report file
        |
        v
User downloads file
```

Each step has a different context:

| Step | What must be determined |
| --- | --- |
| Receive request | Is the user allowed to request export right now? |
| Run job | Which resources may the workload process, on whose behalf, within what timeframe? |
| Create output | Is report content within approved scope? |
| Download output | Does the downloader still have permission to receive the data and meet required conditions? |

The worker's IP is not the IP of the person who requested the export. The user's device signal when submitting the job also does not automatically represent the file download hours later.

The design can use a task delegation mechanism with explicit scope and expiration. Specify which conditions are checked at submission, execution, and result retrieval, rather than copying old context into the job and treating it as current context.

A time-limited download URL must be evaluated by the capability it actually grants. If anyone holding the URL can download without passing environmental policies, protection boundaries at export time and result distribution time have diverged.

## 12. Practical Scenarios and Boundaries to Prove

### 12.1. Valid Request in the Illustrative Scenario

Suppose:

```text
Subject: user-lan, active, has export permission
Report: report-731, tenant acme
Lan's permitted tenant: acme

Evaluation time:
  2026-11-26T02:00:00Z
  corresponding to 09:00 in Asia/Ho_Chi_Minh

Network signal:
  APPROVED
  observed 30 seconds ago

Device signal:
  COMPLIANT
  observed 2 minutes ago

Evidence:
  source and binding verified
  validUntil not yet reached
```

Within the example policy scope, the request can receive Permit. That does not create permission to export reports of another tenant or call a refund action.

### 12.2. Changing One Condition

| Change | Result per example |
| --- | --- |
| Evaluated at exact 08:00 on a workday, other conditions valid | Within window |
| Evaluated at exact 18:00 | Deny due to outside window |
| Evaluated on weekend | Deny per illustrative schedule |
| Report belongs to another tenant | Deny because business condition is unmet |
| Client sends compliant header without verified evidence | Insufficient input to Permit |
| Network signal hits two-minute max age | Indeterminate because evidence is no longer usable |
| Evidence is fresh, but source confirms NON_COMPLIANT | Deny |
| Posture source returns UNKNOWN | Indeterminate |
| Posture service times out with no valid evidence | Do not Permit |
| Context belongs to another request or subject | Deny due to binding mismatch |
| Evidence timestamp is in the future per example rules | Indeterminate |
| Old Permit reused past the 18:00 boundary | Cache must not cross policy boundary |

The table describes design outcomes to prove. It is not a test execution report for a specific application.

### 12.3. GeoIP and Device Must Be Read at the Right Assurance Level

If the system adds a location signal derived from IP, understand that it is a source inference affected by proxies, VPNs, or outdated geolocation data.

Do not equate "IP in a region" with "user is physically present at that location." A location-dependent policy must specify the type of evidence and required assurance level.

Similarly, a compliant device signal does not replace resource permission checks. Combining multiple conditions is meaningful only when each condition is properly understood and backed by an appropriate source.

## 13. Operating the Environment Attribute System

### 13.1. Assign an Owner for Each Attribute

An attribute catalog can record:

```text
Name and description
Data type, unit, and value set
Described object
Authoritative source
Verification and binding method
Timestamp semantics
Maximum data age
Behavior when missing, stale, or error
Schema version and owner
```

When changing network zone calculation or changing posture standards, know which policies depend on them. If a value's meaning changes while its name remains the same, decisions can shift without policy authors noticing.

### 13.2. Logs Sufficient to Explain Yet Limiting Sensitive Data

An illustrative decision log:

```json
{
  "event": "authorization_decision",
  "requestId": "req-731",
  "subject": "user-lan",
  "resource": "report-731",
  "action": "export",
  "policyVersion": "billing-export-v3",
  "effect": "INDETERMINATE",
  "reason": "UNUSABLE_EVIDENCE",
  "evaluatedAt": "2026-11-26T02:00:00Z",
  "evidenceReference": "posture-184"
}
```

More detailed data may be needed for investigations, but do not write full tokens, credentials, or all device details into decision logs.

IP addresses, locations, and device info can reveal user activity. Restrict readers, retention periods, and data detail appropriately for operational purposes.

### 13.3. Track Data Errors Separately from Policy Violations

Useful metrics include missing required attribute rate, posture source errors, collection latency, count of evidence marked stale, and requests denied due to genuinely unmet conditions.

If all are lumped into one "unauthorized" reason, operations teams struggle to distinguish policies blocking rightly from broken data sources.

When adjusting TTLs to reduce errors, evaluate how long the system accepts stale state. Increasing TTL only changes stale-data tolerance; it does not fix slow provisioning sources.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Environment attributes are any fields not belonging to the user | Must properly model object, meaning, and data source |
| Being on the internal network grants access | Network is just one condition; subject, resource, and action permissions still apply |
| User-Agent proves a managed device | This is a value callers can self-supply |
| Having an IP header means knowing the trusted source | Must examine proxies, access paths, and address selection |
| Having a signature means data is definitely fresh | Integrity, freshness, and binding are distinct requirements |
| No risk score means low risk | Missing or error is not a low result |
| An unexpired token means posture is still valid | Token lifetime and signal age have separate semantics |
| Permit lasts for the whole session | Must follow contracts, time boundaries, and attribute changes |
| Server local time is always business time | Must specify time zone explicitly in policies |
| A worker running a job has the same context as the submitter | These are two stages and potentially two different subjects |
| Indeterminate is not Deny so it can pass | Enforcement points need an explicit Permit to proceed with protected operations |

## 15. Key Takeaways

Environment attributes enable ABAC to inspect conditions around a request rather than looking only at identity or role names. Their value depends on authoritative sources, binding methods, freshness, and policy-defined semantics.

When designing a condition, specify who or what the attribute describes, when it is measured, how long it remains usable, and how to handle missing suitable evidence. For time, specify time zones and interval boundaries; for network and device, protect data collection boundaries.

A permit decision must bind to the exact subject, resource, action, and context evaluated. Caches, long-lived sessions, and background tasks must preserve those bounds at every relevant enforcement point.

## References

- [NIST SP 800-162 — Guide to Attribute Based Access Control Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): ABAC model and input attribute groups.
- [NIST SP 800-205 — Attribute Considerations for Access Control Systems](https://csrc.nist.gov/pubs/sp/800/205/final): issues in designing and implementing attribute systems.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): roles of identity, assets, and context in access control.
- [MDN — X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For): header meaning and risks when used for security decisions.
- [AWS IAM — Global condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html): examples of context keys with specific types, presence conditions, and usage limits.
