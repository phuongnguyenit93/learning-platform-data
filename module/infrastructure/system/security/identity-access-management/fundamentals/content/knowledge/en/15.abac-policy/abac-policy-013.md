# ABAC and Context

## 1. Why Must Access Permissions Be Tied to Context?

An accountant allowed to approve invoices is not necessarily allowed to approve every invoice at every moment. Decisions can also depend on the company owning the invoice, assigned approval limits, who created the voucher, device posture, and the most recent strong authentication.

Consider a financial application serving multiple enterprises. Lan holds `invoice.approve` permission for enterprise A. At 10:00, Lan uses a corporate machine meeting security requirements and just completed MFA. One hour later, the account is still Lan, yet the session has been revoked. The system must distinguish these two requests. Pre-assigned permissions are only one input to the decision.

In ABAC, context is the data describing the request and circumstances used by the system when evaluating policies. Trustworthy context answers the question: **is this subject permitted to perform this action on this resource under current conditions?**

NIST describes ABAC as deciding access based on attributes of the subject, object, operation, and possibly environmental conditions, evaluated against policies. Context is how an application assembles the facts needed for a specific evaluation. See [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

After this lesson, learners can:

- Distinguish a request's context from environment attributes and login data.
- Determine sources, trust boundaries, and lifetimes of authorization data.
- Express a policy combining baseline permissions with contextual conditions.
- Handle missing, expired, conflicting, or mid-operation-changed data.
- Design tests and decision traces to detect improper authorization.

## 2. Context Is Broader Than One Environment Attribute Group

### 2.1. Four Common Input Groups

An authorization request can gather data into four groups:

| Group | Question | Example in invoice approval |
| --- | --- | --- |
| Subject | Who is requesting? | Employee ID, account status, tenant relationship, approval limit |
| Resource | What is being acted upon? | Invoice ID, owning tenant, creator, amount, version |
| Action | Which operation is desired? | `invoice.read`, `invoice.approve`, `invoice.export` |
| Environment | Under what conditions does the request occur? | Server timestamp, network zone, device posture, risk signals |

In this lesson, **request context** is the normalized dataset for one evaluation, spanning the groups above plus needed session info. **Environment context** is the portion describing environmental circumstances. Do not use these two terms as if they were always synonymous.

Whether session or device info sits under subject, environment, or a separate group depends on the system's data model. What must stay consistent is the name, meaning, and source of each attribute. A policy must not treat `tenantId` as the user's tenant in one place and the resource's tenant in another.

XACML also has a context concept representing inputs and outputs of the decision point, with common attribute categories being subject, resource, action, and environment. Applications can build strongly typed context without being forced to deploy XACML. See [XACML 3.0, Section 3.2](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

### 2.2. Slowly Changing Attributes vs. Per-Request Attributes

Department may remain stable for days; network address may change between two API calls. Even so, slowly changing attributes can become wrong after an employee transfers departments. Never equate "infrequently changing" with "trusted forever."

Conversely, not every fast-changing piece of data carries authorization value. A random parameter sent by a client is dynamic data, yet proves nothing about access permission.

Each attribute must be evaluated across at least four independent dimensions:

1. What does the value mean in business terms?
2. Which source has authority to attest that value?
3. When was the value attested and until when does it remain usable?
4. Is the value genuinely bound to the subject, session, device, or resource under evaluation?

For instance, `device.compliant = true` for device D1 cannot be used for a request coming from device D2, even if generated seconds earlier.

## 3. Context Does Not Generate Permissions by Itself

A favorable environmental condition usually only constrains how established permissions are used. Being on the corporate network does not make a user an invoice approver; successful MFA does not create relationships with every tenant.

An invoice-approval policy can be envisioned as:

```text
Permit if all conditions are true:
  account and session are active
  AND subject holds an active relationship with selected tenant
  AND selected tenant matches invoice's tenant
  AND subject holds invoice.approve permission in that exact tenant
  AND amount does not exceed assigned limit
  AND subject is not the invoice creator
  AND invoice is pending approval
  AND request timestamp falls within permitted window
  AND device evidence is valid, fresh, and compliant
  AND an accepted MFA event exists within the specified timeframe
```

This is an illustrative design for a financial application, not a mandatory condition set for all IAM systems. Each condition must stem from business rules and the operation's sensitivity.

Pay special attention to `AND`. The expression below completely alters policy meaning:

```text
has invoice.approve permission OR is on corporate network
```

With this expression, someone lacking permission could still approve invoices just because the network condition holds. Before adding context, clarify whether it is a mandatory condition, a separate grant branch, or merely a risk-scoring signal.

## 4. Building Context from Authoritative Sources

### 4.1. Client-Sent Data vs. System-Verified Data

Suppose the client sends a request:

```http
POST /invoices/INV-204/approve
Authorization: Bearer <access-token>
X-Tenant-Id: tenant-a
X-Device-Compliant: true
X-MFA-Completed: true
```

`INV-204` and `tenant-a` help locate targets, yet those strings alone prove no permissions. The remaining two headers also do not become security evidence simply because they have clear names.

The backend must construct inputs from authenticated and verified data. For instance:

| Attribute | Possible authoritative source in this design | Checks needed |
| --- | --- | --- |
| Subject identity | Service authentication middleware | Valid token or session intended for this exact service |
| Selected tenant | Request combined with server-side membership data | Subject truly retains active permission in that tenant |
| Invoice tenant | Business data store | Exact invoice being processed |
| Permissions and limits | Per-tenant entitlement store | Exact subject, tenant, and current validity |
| Evaluation action | Server-side route and business operation | Approve endpoint must check `invoice.approve` |
| Evaluation time | Managed server clock | Do not take decision time from client devices |
| MFA status | Authentication event data accepted by system | Exact subject, session, assurance level, and timestamp |
| Device posture | Device management or attestation service | Valid source, exact request device, unexpired evidence |

If a trusted gateway forwards context via headers, the architecture must authenticate the gateway, block bypass paths, and sanitize externally injected headers. Headers are just a transport medium; trustworthiness comes from verification chains and deployment boundaries.

### 4.2. IP Address Does Not Mean Exact Identity or Physical Location

Network addresses can be useful signals, yet users may traverse VPNs, proxies, or shared networks. Do not infer that every request from an IP range comes from a valid employee or compliant device.

Behind a reverse proxy, IP values used by policies must be extracted per trusted proxy configuration. Arbitrarily reading an element of `X-Forwarded-For` can let callers pick the network zone seen by policies.

Similarly, country estimated from IP is not conclusive proof of physical location. When geographic restrictions are needed, define accuracy, data sources, and handling when location cannot be determined.

### 4.3. Verified Tokens Can Still Hold Stale Information

Checking token signatures and validity confirms data was issued by a trusted issuer within service-accepted scope. It does not prove department, membership, or device posture remained unchanged since issuance.

An access token may remain valid after an employee's permissions are removed. Designs must define which attributes are usable from tokens until expiration, which require re-checking, and what revocation latency is acceptable.

Do not equate a new token's `iat` with the time the user just performed MFA. Refresh flows can mint new tokens without a new interactive authentication event. Policies must rely on meaningful authentication data committed by the identity system, rather than inferring from token age.

## 5. Freshness, Expiration, and Binding of Evidence

### 5.1. One Boolean Value Is Usually Not Enough

For dynamic signals, manage accompanying metadata too. The example below is an illustrative structure, not a standard attestation format:

```json
{
  "value": "compliant",
  "source": "device-management",
  "subjectId": "employee-42",
  "sessionId": "session-731",
  "deviceId": "device-18",
  "observedAt": "2026-11-26T03:00:00Z",
  "validUntil": "2026-11-26T03:02:00Z",
  "evidenceVersion": "snapshot-812"
}
```

Suppose the application policy requires device observations no older than 60 seconds. Even though `validUntil` allows usage until 03:02, at 03:01:30 the data is already too stale for this policy. Source-provided expiration and consumer freshness requirements are two separate conditions.

A check can be described by:

```text
observedAt <= evaluatedAt
AND evaluatedAt < validUntil
AND evaluatedAt - observedAt <= maxAge
AND evidence verified from acceptable source
AND evidence bound to exact targets of the request
```

Thresholds like 60 seconds or two minutes are for illustration only. No single TTL fits every operation.

### 5.2. Fresh Signals Can Still Be Invalidated

Unexpired evidence can be revoked due to a lost device, hijacked session, or compromised signing key. If a service checks only timestamps, it can still accept invalidated evidence.

Therefore, attribute usage contracts must specify revocation mechanisms: direct checks, invalidation events, state versions, short-lived tokens, or combinations. Each option carries latency; understand that latency before relying on outcomes for high-impact actions.

### 5.3. Time Must Have Consistent Interpretation

A policy "allow during business hours" is not clear enough. Define business time zone, weekdays, holidays if any, and interpretation of start and end points.

For example, enterprise A defines 08:00 to before 18:00 Monday through Friday in `Asia/Ho_Chi_Minh`. Under that convention, 08:00 is allowed while 18:00 is denied. Storing instants in UTC and converting to the configured time zone during evaluation avoids depending on the host machine's default time zone.

Within a single evaluation, capture `evaluatedAt` once so all conditions see the same instant. If the system allows clock skew, specify the tolerance bound explicitly; never accept arbitrary future timestamps.

## 6. Flow for Collection, Evaluation, and Enforcement

A design can separate the attribute collector, policy decision point, and enforcement point. These components may reside inside one service; deploying across multiple networked systems is not mandatory.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Enforcement point
    participant S as Attribute sources
    participant P as Policy decision point
    participant D as Business store
    C->>E: Request to approve an invoice
    E->>E: Authenticate and map action
    E->>S: Fetch membership, permissions, session, and evidence
    S-->>E: Attributes with validity info
    E->>D: Read invoice and version
    D-->>E: Status, tenant, amount, creator
    E->>P: Normalized context and policy version
    P-->>E: Decision, reason, execution constraints
    E->>E: Block if permit conditions unmet
    E->>D: If permitted, conditional update by version
    D-->>E: Success or conflict
    E-->>C: Appropriate business outcome
```

The collector must validate data types and consistency before passing to policies. For example, monetary amounts need defined units; do not compare a value in VND against a limit in cents. Tenant codes must be normalized under the same contract.

The decision point needs to know the running policy version. The enforcement point must execute the outcome accurately, including supplementary requirements if any. If a policy requires masking fields or mandatory auditing yet the endpoint skips it, actual behavior remains wrong even when the decision point returned right results.

Permission checks must cover every relevant request; do not check only on UI screens while letting operation endpoints go unprotected. This is also a recommendation of the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

## 7. Context and Policy Example for Invoice Approval

### 7.1. Normalized Data

The example below is internal context constructed by the backend after verifying sources. It is not JSON that clients are permitted to send to request authorization:

```json
{
  "subject": {
    "id": "employee-42",
    "active": true,
    "selectedTenantId": "tenant-a",
    "membershipActive": true,
    "permissions": ["invoice.approve"],
    "approvalLimitVnd": 50000000
  },
  "resource": {
    "id": "INV-204",
    "tenantId": "tenant-a",
    "createdBy": "employee-15",
    "amountVnd": 12000000,
    "state": "PENDING_APPROVAL",
    "version": 7
  },
  "action": "invoice.approve",
  "session": {
    "id": "session-731",
    "active": true,
    "acceptedMfaAt": "2026-11-26T02:58:00Z"
  },
  "environment": {
    "evaluatedAt": "2026-11-26T03:00:30Z",
    "businessZone": "Asia/Ho_Chi_Minh",
    "deviceEvidenceRef": "snapshot-812"
  }
}
```

`permissions` here includes only permissions active in the selected tenant. Approval permissions from tenant B must not be mixed in when processing tenant A's invoices. `acceptedMfaAt` represents an event satisfying the application's MFA requirement; a client-asserted timestamp alone is insufficient.

At the example timestamp, local time is 10:00:30. The device evidence from the previous section is 30 seconds old, MFA is two minutes 30 seconds prior to evaluation, and the invoice falls within the approval limit. Provided source checks, session binding, and revocation states all pass, these conditions can satisfy the stated policy.

### 7.2. Pseudocode Combining Conditions

```text
evaluateApprove(context, policy):
    if required attributes are missing or wrong type:
        return unable to evaluate validly

    if account or session is inactive:
        deny

    if membership is no longer active:
        deny

    if selected tenant differs from resource tenant:
        deny

    if invoice.approve is missing in selected tenant:
        deny

    if amount is invalid or exceeds limit:
        deny

    if requester is also invoice creator:
        deny

    if state differs from PENDING_APPROVAL:
        deny

    if time, device, or MFA context check fails:
        do not permit operation yet

    return permit, bound to resource.version and policy.version
```

Systems must specify multi-policy combining separately. For example, a limit policy permitting approval must not accidentally bypass a policy forbidding self-approval. Never infer that having a permit outcome anywhere accepts the entire request.

## 8. Java Example: Checking Dynamic Context

The code below illustrates part of the policy: business hours, MFA freshness, and device evidence. Thresholds of 5 minutes and 60 seconds are hypothetical example configurations. The code does not replace identity, tenant, permission, limit, and invoice-state checks.

`Signals` must be constructed solely from backend-verified sources. The collector owns verifying that evidence belongs to the exact person, session, device, and current request, as well as checking revocation status. Naming data types does not create that trustworthiness on its own.

```java
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class DynamicContextPolicy {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");
    private static final Duration MFA_MAX_AGE = Duration.ofMinutes(5);
    private static final Duration DEVICE_MAX_AGE = Duration.ofSeconds(60);

    public enum Result {
        SATISFIED, DENIED, INDETERMINATE
    }

    public record Signals(
            Instant acceptedMfaAt,
            boolean deviceCompliant,
            Instant deviceObservedAt,
            Instant deviceValidUntil) {
    }

    public static Result evaluate(Instant evaluatedAt, Signals signals) {
        if (evaluatedAt == null || signals == null
                || signals.acceptedMfaAt() == null
                || signals.deviceObservedAt() == null
                || signals.deviceValidUntil() == null) {
            return Result.INDETERMINATE;
        }

        if (signals.acceptedMfaAt().isAfter(evaluatedAt)
                || signals.deviceObservedAt().isAfter(evaluatedAt)
                || !signals.deviceValidUntil()
                           .isAfter(signals.deviceObservedAt())) {
            return Result.INDETERMINATE;
        }

        ZonedDateTime businessNow = evaluatedAt.atZone(BUSINESS_ZONE);
        DayOfWeek day = businessNow.getDayOfWeek();
        LocalTime time = businessNow.toLocalTime();

        boolean workingDay = day != DayOfWeek.SATURDAY
                && day != DayOfWeek.SUNDAY;
        boolean workingTime = !time.isBefore(LocalTime.of(8, 0))
                && time.isBefore(LocalTime.of(18, 0));
        boolean recentMfa = Duration.between(
                signals.acceptedMfaAt(), evaluatedAt)
                .compareTo(MFA_MAX_AGE) <= 0;
        boolean freshDevice = Duration.between(
                signals.deviceObservedAt(), evaluatedAt)
                .compareTo(DEVICE_MAX_AGE) <= 0;
        boolean deviceEvidenceValid = evaluatedAt
                .isBefore(signals.deviceValidUntil());

        if (!workingDay || !workingTime || !recentMfa
                || !signals.deviceCompliant()
                || !freshDevice || !deviceEvidenceValid) {
            return Result.DENIED;
        }

        return Result.SATISFIED;
    }
}
```

`SATISFIED` means only that the dynamic condition portion passed. Enforcement points must still require the full invoice-approval policy to permit. `INDETERMINATE` indicates inability to evaluate validly; never treat it as a permit outcome.

In this code, MFA exactly five minutes old and device observation exactly 60 seconds old still pass freshness checks. Conversely, `deviceValidUntil` is an exclusive upper bound: at exact expiration time, evidence is no longer usable. This distinction is explicit so boundary points can be tested.

The time window considers only weekdays and not holidays. A system needing holiday calendars must add an authoritative business-calendar source. Also avoid using this fixed time zone for every tenant if each enterprise has its own working schedule.

## 9. Missing Data, Errors, and Step-Up Authentication Requirements

Failing to obtain device posture differs from knowing for certain the device is non-compliant. Both can block sensitive actions, yet root causes and remediation differ.

| Input state | Meaning | Handling in example |
| --- | --- | --- |
| Device compliant, valid evidence | Sufficient usable data | Continue evaluating other conditions |
| Device non-compliant | Policy condition unsatisfied | Deny approval |
| Evidence too stale | Fails freshness requirement | Obtain fresh evidence and re-evaluate |
| Attribute-provisioning service times out | Condition undetermined | Block action requiring that attribute; record dependency error |
| Timestamp wrong type or inconsistent | Invalid context | Do not grant permission from this data |
| MFA too stale, baseline conditions pass | Needs additional authentication evidence | Can trigger step-up auth per application flow |

Not every context error should return the same HTTP status code. Applications may separate permission denials from dependency outages, while external responses must not leak sensitive data such as existence of resources in another tenant.

XACML distinguishes outcomes such as `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. This illustrates avoiding forcing every scenario into Booleans. Mapping outcomes to endpoint behavior must be explicitly specified. See [XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

Requiring additional authentication, commonly called step-up authentication, is an application flow. Once the user completes it, the backend must gather fresh context and re-evaluate all relevant conditions. Do not use fresh MFA completion to bypass a revoked membership or an invoice whose state changed while waiting.

An operation not requiring device signals can proceed under its own policy if designed that way. That differs from dropping a condition of an applicable policy simply because a data source errored.

## 10. Context Changing Between Check and Use

### 10.1. A Snapshot Does Not Equal Current State Forever

Suppose at 10:00:00 the system reads invoice version 7, amount 12 million, and state pending approval. While the decision point evaluates, another operation changes amount to 120 million and increments version to 8.

If the backend uses the permit outcome from version 7 to update version 8, the decision no longer binds to the data actually mutated. This is a case of data changing between check and use, commonly called TOCTOU.

Operations can be bound to the evaluated version:

```sql
UPDATE invoice
SET state = 'APPROVED',
    approved_by = :subject_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND state = 'PENDING_APPROVAL'
  AND version = :authorized_resource_version;
```

If updated row count equals 0, do not report approval succeeded. The backend must handle conflict, re-read, and re-evaluate where appropriate. Version clauses work only if all relevant updates obey version increments.

Checking invoice version does not automatically resolve membership, session, or policy changes in other systems. Those states need separate consistency mechanisms, such as re-checking near commit time, revocation-latency contracts, or locking/versioning within the same data domain when feasible.

### 10.2. Long Sessions, Streaming, and Asynchronous Tasks

A decision when opening a WebSocket does not automatically allow every subsequent message sent. Subsequent actions need appropriate evaluation points; connections must also react to expiration or revocation events per design.

For background export tasks, consider two points: request submission time and execution or delivery time. If permissions are revoked while the job sits in queue, background workers should not blindly rely on an old `allowed=true` flag.

Permissions can be re-checked at run time, or a short-lived delegation tightly scoped by subject, tenant, resource, and action can be used. When using such delegation, define explicitly its validity if original permissions are revoked. Do not pass full user session tokens through queues just to avoid designing delegation flows.

Re-checking also cannot claw back data the user already downloaded earlier. Context controls accesses and operations still within system reach; it cannot erase information already known to recipients.

## 11. Caching and Performance While Preserving Exact Meaning

Attribute caching and decision caching are two separate concerns. Attribute caches hold facts like membership or device posture; decision caches hold conclusions for a specific input set and policy.

A decision cache using only key `(subjectId, resourceId)` is insufficient if permissions also depend on action, tenant, session, or time. Reading an invoice cannot be reused for approving that same invoice.

Keys and reuse conditions must reflect data affecting outcomes, for example:

```text
subject + tenant + action + resourceVersion
+ entitlementVersion + sessionStateVersion
+ deviceEvidenceVersion + policyVersion
```

This is a design hint, not a mandatory key format. Putting every field into keys also does not automatically solve time-based expiration or revocations that have not reached caches.

For a permit decision, re-evaluation time should be no later than the earliest expiration condition the decision relies on. For example:

```text
recheckBefore = min(
    device evidence expiration,
    device observation time + maxAge,
    MFA timestamp + maxAge,
    time window end,
    expiration of other attributes,
    maximum TTL allowed by application
)
```

For simplicity, caches can expire right at this milestone even if the policy allows boundary equality. Expiring earlier increases re-evaluations yet avoids over-extending permissions.

An entitlement can be revoked before all timestamps above. Combine with invalidation or appropriate status checks. When revocation latency bounds cannot be guaranteed for sensitive operations, not caching permit results for those operations can be the sensible choice.

Deny caches also need expirations and update capability, otherwise users may stay blocked right after receiving valid permissions. Data-source errors should be separated from business denials so brief outages do not become prolonged blocks.

## 12. Auditing and Protecting Context Data Itself

A useful record should explain why a decision was made without dumping sensitive data indiscriminately. Depending on needs, store:

- Request ID and decision ID to correlate across services.
- Subject, tenant, resource, and action using internal identifiers.
- Outcome, reason code, and policy version.
- Evaluation time, resource version, and evidence references.
- Attribute sources, data ages, and dependency errors if any.
- Post-decision enforcement outcome: success, conflict, or blocked by another condition.

Minimal example record for the illustrative application:

```json
{
  "requestId": "req-4091",
  "subjectId": "employee-42",
  "tenantId": "tenant-a",
  "resourceId": "INV-204",
  "resourceVersion": 7,
  "action": "invoice.approve",
  "decision": "DENY",
  "reasonCode": "DEVICE_EVIDENCE_STALE",
  "policyVersion": "invoice-approval-v4",
  "evaluatedAt": "2026-11-26T03:01:30Z",
  "deviceEvidenceRef": "snapshot-812"
}
```

Do not put access tokens, session secrets, or full authentication evidence into logs. Attributes like location, activity history, and device state can also be sensitive; restrict viewers, retention periods, and usage purposes.

If only an evidence reference is stored while all attribute history is deleted immediately, explaining past decisions later becomes infeasible. Define the minimal dataset or versions needed for traceability, rather than storing full context for every request by default.

Policy administration points and attribute sources are also targets needing access control. If someone can raise their own approval limit or edit membership sources, syntactically valid policies still make wrong decisions.

## 13. Common Design Mistakes

| Mistake | Why it easily grants wrong permissions | Fix |
| --- | --- | --- |
| Trusting client-sent `isMfa=true` | Callers can self-assert conditions | Fetch authentication events from accepted sources |
| Using client time | Callers can pick favorable windows | Use server time for decisions |
| Treating internal network as approval right | Environmental signals replace entitlements | Combine tenant relationship, baseline permissions, and conditions properly |
| Using one tenant's permission for another tenant | Permissions lose scope | Bind memberships and entitlements to exact tenants |
| Caching only by user and resource | Ignores actions and changing conditions | Design keys, expirations, and invalidations per policy |
| Skipping condition when attribute is missing | Data source errors become grant paths | Define indeterminate handling explicitly and block when needed |
| Fresh MFA means immediate approval | Other conditions may no longer hold | Re-collect and re-evaluate fully after step-up |
| Checking one version while updating another | Decision does not bind to actual operation | Bind versions or use appropriate transactions |
| Denying in UI while API still runs | Callers can bypass the UI | Place enforcement points in backend for protected actions |
| Logging entire context | Creates unnecessary sensitive data stores | Store purposeful info only and restrict read permissions |

Another trap is attaching too many signals to one policy without knowing which signals are truly needed. That increases latency and dependencies while making denial reasons hard to understand. Every attribute should have a clear business role and explicit data contract.

## 14. Verification Scenarios and Practice

### 14.1. Minimum Verification Matrix for the Example

Take a request satisfying all conditions as the baseline case, then vary one factor at a time:

| Scenario | Expected outcome |
| --- | --- |
| Right tenant, permission, limit, session, and context | Can permit after completing all checks |
| Permission exists only in tenant B, invoice belongs to tenant A | Do not permit |
| Compliant evidence belonging to a different device | Do not use that evidence to permit |
| Missing device evidence required by action | Do not permit that action |
| Device observation 60 seconds old in example policy | Passes freshness condition; still check separate expiration |
| Device observation older than 60 seconds | Fails freshness condition |
| Exact `validUntil` timestamp | Evidence expired |
| Observation timestamp in the future with no configured skew tolerance | Invalid context |
| MFA older than five minutes despite refreshed access token | Require fresh MFA if business flow allows |
| Exact 08:00 on a workday | Satisfies example window condition |
| Exact 18:00 on a workday | Fails window condition |
| MFA completed while membership was just revoked | Do not permit |
| Invoice changes version before update | Do not apply old decision to new version |
| Attribute source times out | Do not drop mandatory condition to permit |
| Policy changes after permit result cached | Do not use cache contrary to defined validity mechanisms |

Testing must not call policy functions solely with ideal data. Test context construction flows too: spoofed headers, client-selected tenants, tokens missing required claims, failing data sources, and directly invoked endpoints.

For time, use controlled timestamps in tests rather than relying on real wall clocks. This allows testing boundary points, weekends, and expiration moments without waiting.

### 14.2. Design Exercise

Design a policy for downloading a payroll report. Users may download reports only for tenants where they hold `payroll.export`. Sensitive reports require a compliant device and recent MFA. Report generation may run in the background for several minutes.

Identify the source of each attribute, how device evidence is bound, context usage lifetimes, and re-check timing. Then answer:

1. If a user's permissions are removed after submitting the request yet before the report finishes, how does the system handle it?
2. If a download URL was already issued, do the URL's lifetime and revocation capability match the policy?
3. If the device management service stops responding, which features are blocked and which still have independent policies to operate?
4. What log record helps explain decisions without storing tokens or full payroll data?

A consistent approach checks at request receipt, re-checks before protected background execution, and controls access upon releasing or using outputs. If using time-limited delegation instead, document its scope and revocation rules explicitly.

ABAC shines when input data is meaningful and verified. To evaluate a contextual condition, know where values originate, which request they belong to, how long they remain usable, and which resource state they will enforce upon.
