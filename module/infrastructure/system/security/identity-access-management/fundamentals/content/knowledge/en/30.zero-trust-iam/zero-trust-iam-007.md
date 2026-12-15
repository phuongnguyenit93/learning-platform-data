# Risk context

## 1. Risk context in access decisions

**Risk context** is the set of information related to the risk of an access request at evaluation time. It combines what the system knows about identity, session, device, application, action, resource, and environment to decide whether to continue allowing access or apply other measures.

An employee with report-reading permissions may access from a policy-compliant company machine in the morning. In the afternoon, the same account requests exporting all data from an unknown device while the system has just received a stolen-session alert. Identity and role name may be unchanged, yet the contexts of the two requests differ significantly.

In Zero Trust, sitting on the internal network or using a corporate-owned device does not by itself create default trust. NIST SP 800-207 focuses protection on users, assets, and resources rather than relying solely on network perimeters. [NIST SP 800-207: Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final).

Risk context helps bring changing information into IAM decisions. It is neither a license to skip baseline permission checks nor a mandate to prompt MFA on every API call.

## 2. Distinguishing permissions, authentication evidence, and risk

The following three questions are related yet do not replace one another:

| Question | Primary information | Example |
|---|---|---|
| How did the principal prove identity? | Authentication evidence and session | Valid token, authentication method, authentication timestamp |
| What is the principal allowed to do? | Roles, grants, scopes, tenant, and resource policy | Permitted to read reports of project A |
| Is there anything concerning about the current request? | Risk context | Non-compliant device, signs of token replay, anomalous behavior |

A low-risk account lacking project-deletion permission must still be denied deletion. An account holding export permission can still be blocked when the session has been revoked or evidence of compromise exists.

This relationship can be expressed conceptually:

```text
Usable permissions right now
  = permissions granted within resource scope
    subject to currently applicable authentication, state, and context conditions
```

Do not use risk scores to create extra entitlements. A "low risk" result does not turn a reader into an administrator, grant permissions in another tenant, or open unshared resources.

Conversely, "completed MFA" does not prove all risks are resolved. MFA is evidence of one authentication step; it does not remediate malware on a device, recover leaked tokens, or make a suspended account valid again.

## 3. Signal groups forming risk context

| Signal group | Example | Question to ask |
|---|---|---|
| Identity | Account suspended, credential leak indicators, recent recovery change | Is the principal or account recovery under unauthorized control? |
| Authentication and session | Authentication time, method used, revoked session, replay signs | Does the evidence still suit the current request? |
| Device | Compliance level, management state, patches, endpoint alerts | Does the device in use meet policy? |
| Network and location | IP, ASN, proxy, inferred location, network change | Is this familiar context or a signal needing further combination? |
| Behavior | Sharp volume spike, new action sequence, access outside normal patterns | Does activity align with expected behavior and business need? |
| Resource and action | Sensitive data, bulk export, editing IAM, creating credentials | If wrongly allowed, how severe could the impact be? |
| Application and workload | Client ID, workload runtime location, deployment version, rotated credential | Does the call come from an approved app and environment? |
| Intelligence and investigation | Attack indicators, confirmed account compromise, active incident | Is there basis to block immediately or investigate further? |

Not all signals carry equal weight. A new IP may result from a user switching to cellular data. A verified endpoint alert indicating device malware carries different meaning from an uncertain geolocation estimate.

An attribute can also play multiple roles. Access country may be a hard condition in a resource policy or merely a supplementary signal in anomaly detection. Define semantics clearly when using it rather than forcing every attribute into the same numeric score.

The action and resource sensitivity are vital parts of context. Reading a public announcement and creating administrative credentials should not be evaluated as the same operation just because they come from one user.

## 4. Distinguishing risk types and confidence levels

Risk context can include evaluations at multiple levels:

- **Sign-in risk:** suspicion level regarding a specific authentication event.
- **Account risk:** indicators that an identity may be compromised, aggregated across multiple events.
- **Device or workload risk:** indicators that the execution environment no longer meets safety conditions.
- **Session or request risk:** anomalies arising during usage after login completed.

One normal login does not automatically clear an account-compromise alert. A device compliant yesterday also does not prove today's session has not been stolen.

Microsoft Entra distinguishes sign-in risk from user risk: the former relates to the authentication attempt, the latter to the likelihood of account compromise. These are product-specific terms; when integrating, preserve the exact scope of each evaluation result. [Microsoft Learn: Risk-based access policies](https://learn.microsoft.com/en-us/entra/id-protection/concept-identity-protection-policies).

Do not arbitrarily convert one provider's `medium` into a concrete probability or equate it with `medium` from another source. Scales, observed data, detection capabilities, and calibration can differ.

Distinguish at least three concepts:

| Concept | Meaning |
|---|---|
| Risk level | Assessment of the likelihood or severity of concern under the model in use |
| Assessment confidence | Strength of the evidence or conclusion, if supplied by the source |
| Action impact | Potential damage if wrongly allowed |

No alerts does not mean no risk. A data source that has not yet observed a new device may return unknown rather than having a basis to return low.

## 5. A signal needs provenance, timestamp, and entity binding

A `deviceCompliant=true` value is insufficient without knowing where it came from, when it was observed, and which device it describes.

Example of a normalized context snapshot:

```json
{
  "contextId": "ctx-713",
  "tenantId": "minh-an",
  "principalId": "principal-93",
  "sessionId": "session-208",
  "deviceId": "device-61",
  "action": "report:export",
  "resourceId": "report-41",
  "devicePosture": {
    "value": "COMPLIANT",
    "source": "managed-device-service",
    "observedAt": "2027-01-10T09:00:00Z",
    "validUntil": "2027-01-10T09:05:00Z",
    "assessmentId": "posture-618"
  },
  "sessionRisk": {
    "level": "UNKNOWN",
    "reason": "ASSESSMENT_UNAVAILABLE"
  },
  "policyVersion": "policy-19"
}
```

Schemas, state names, and the five-minute lifetime here only illustrate design, not universal standards or thresholds. Acceptable durations must fit the data source, action type, and operational goals.

A signal should only be used once the system verifies source, integrity, tenant scope, bound entity, and required freshness. A valid signal for device A must not be applied to device B simply because the same user logged in.

Clients may send information to aid evaluation, yet they must not decide trusted status on their own. An `X-Device-Compliant: true` header arbitrarily set by a user is not equivalent to a result from the device management service. If a gateway supplies attributes, protect the internal transport and eliminate external header spoofing.

Similarly, `X-Forwarded-For` is meaningful only when the application knows which proxies are trusted and how to determine the originating address. Pulling the wrong IP from headers can base all location and behavioral analysis on caller-chosen data.

For late-arriving events, distinguish event occurrence time, ingestion time, and evaluation time. An older event arriving late must not erase a suspension state or newer conclusion without clear versioning rules.

## 6. Turning context into access decisions

The processing flow can be organized as follows:

```mermaid
flowchart LR
    A[Request and verified identity] --> B[Check permissions and scope]
    B --> C[Collect and verify context]
    C --> D[Evaluate policy]
    D --> E[Decision enforcement point]
    E --> F[Conditional Permit]
    E --> G[Challenge or restrict]
    E --> H[Deny or terminate session]
    I[Risk change event] --> C
```

Layers can be optimized or reordered to reduce cost, yet mandatory conditions must never be lost. For instance, evaluating risk first to fail fast does not mean skipping authorization when risk is low.

An illustrative policy for an internal application:

| Condition | Expected action |
|---|---|
| Invalid token, suspended principal, or no permission on resource | Deny |
| Revoked session or mandatory blocking finding per policy | Deny and handle related session |
| Missing fresh device assessment when operation mandates compliant device | Do not execute operation yet; require remediation or re-evaluation |
| Has permission, yet authentication level fails requirement for sensitive operation | Request appropriate additional authentication |
| Context satisfies policy and permissions remain valid | Allow within defined scope and duration |
| Only restricted mode permitted under current context | Allow exact restricted mode if enforcement point supports it |

Outcomes can include Permit, Deny, Challenge, or Permit with obligations. Obligations such as "read-only," "no download," or "limit export volume" must have real enforcement mechanisms. If the API does not support the required obligation, do not return full data with just a warning label attached.

Additional MFA fits when missing authentication evidence can be supplemented by an appropriate method. If the issue is a non-compliant device or a blocked account, completing MFA does not make those conditions pass.

## 7. Backend evaluation example

The Java pseudocode below illustrates the reasoning order for a report export request. Types and methods are hypothetical application components, not runnable APIs.

```java
AccessDecision evaluateExport(
        VerifiedPrincipal principal,
        VerifiedRequest request,
        Instant now) {

    if (!accounts.isActive(principal.id())) {
        return AccessDecision.deny("ACCOUNT_INACTIVE");
    }

    Resource resource = resources.requireInTenant(
            request.tenantId(), request.resourceId());

    if (!authorization.hasPermission(
            principal, resource, "report:export")) {
        return AccessDecision.deny("NO_ENTITLEMENT");
    }

    RiskContext context = contextProvider.loadAndValidate(
            principal, request, resource, now);

    if (context.hasBlockingFinding() || sessions.isRevoked(request.sessionId())) {
        return AccessDecision.deny("BLOCKING_SECURITY_STATE");
    }

    if (!context.hasFreshRequiredDevicePosture(now)) {
        return AccessDecision.deny("REQUIRED_CONTEXT_UNAVAILABLE");
    }

    if (!authenticationPolicy.satisfiesExportRequirement(context)) {
        return AccessDecision.challenge("EXPORT_AUTHENTICATION_REQUIRED");
    }

    return policyEngine.decide(principal, resource, "report:export", context);
}
```

This example assumes export mandates a fresh device assessment. That is not a default requirement for every system. `loadAndValidate` must preserve missing or error states; do not turn connection errors into an empty context treated as safe.

The enforcement point executes export only when the final decision is Permit and all obligations can be satisfied. Challenge means execution is not yet permitted, not Allow accompanied by an optional dialog.

After the user completes the challenge, the system must verify the new evidence and re-evaluate the request. Outcomes must bind to the exact principal, session, tenant, action, and resource. Do not treat one MFA completion for operation A as unlimited approval for all subsequent operations B.

For background export jobs, establish policy on when to re-check permissions and context. A short-lived Permit decision at job creation time does not automatically remain valid after hours waiting in a queue.

## 8. Context changes after login

Evaluation at login is a snapshot. During usage, a device may receive an alert, an account may be suspended, membership may change, or a token may show signs of reuse elsewhere.

An illustrative timeline:

```text
09:00  Valid login, context meets report-reading policy.
09:10  Endpoint detects a critical indicator on the device.
09:11  Policy service receives and verifies the event.
09:12  Export requests are blocked under the new state.
Later  Related session or credentials are handled per incident process.
```

Timestamps are illustrative only; they do not describe guaranteed latency of a product. Actual effectiveness depends on detection speed, event propagation, invalidation, and enforcement points.

Re-evaluation can occur on sensitive requests, when switching resources or tenants, upon receiving events, or after a time interval. Calling every remote telemetry source on every request is not required; verified snapshots, bounded caches, and invalidation events can be used.

However, a self-contained access token does not automatically learn that an account was locked after issuance. If the backend only checks signature and expiration, the new state may not take effect immediately. The design must define acceptable windows and suitable mechanisms such as online state checks, short-lived tokens, or platform-supported re-evaluation mechanisms.

For WebSockets, streams, or long-lived connections, checking only at connection open is insufficient for many policies. Specify when to re-evaluate, how to stop sending data, and how to terminate sessions upon a mandatory blocking finding.

## 9. Handling unknown, data-source errors, and caches

Distinguish at least these states in the context contract:

| State | Meaning | Example |
|---|---|---|
| Fresh | Assessment remains fresh enough per policy | Posture verified within acceptable window |
| Stale | Data exists but passed usability limit | Device result from hours ago |
| Unknown | Insufficient basis for assessment | Device never observed before |
| Unavailable | Could not retrieve required assessment | Context service is failing |
| Invalid | Evidence failed verification | Wrong entity, invalid signature, or unaccepted source |

Unknown is not a kind of Low. Unavailable also does not mean High across all models; it is an operational state needing its own handling policy. If a condition is mandatory to allow an operation, failing to prove that condition means not allowing the operation yet.

An approved degraded mode can be designed for certain less sensitive business operations, such as preserving limited read functions with the most recent context still within permitted bounds. That mode must have scope, duration, monitoring, and a stop point; it must never silently turn into skipping all checks when the risk service fails.

Decision caches must stay bound to principal, relevant session or device, tenant, action, resource, policy version, and signals influencing the decision. A Permit on a corporate device must not be reused for an unrecognized device just because it shares the same account.

Permit lifetimes must not exceed the validity bounds of the conditions used to grant access. Upon a mandatory blocking event, existing caches must also be addressed; short TTLs help bound latency yet do not replace all emergency revocation mechanisms.

## 10. Limits when interpreting signals

**Location and network.** VPNs, NAT, cellular networks, and proxies can change location without the user moving. An "impossible travel" indicator should be viewed within an appropriate evidence set rather than treated automatically as a definitive conclusion in every system. Conversely, using an internal IP does not prove the principal is safe.

**Managed devices.** Being managed and being compliant are different attributes. An enrolled device may lack patches or carry alerts. A self-declared Device ID also does not prove the caller is using that exact device.

**Anomalous behavior.** At month-end, users may export large amounts of data for legitimate business reasons. Yet an authorized exporter can still have their account compromised. Distinguish anomalies, compromise evidence, and confirmed business needs.

**Composite scores.** Summing correlated signals can double-count the same event. For instance, a new IP, new location, and new ASN may all stem from one network switch. Do not use score averaging to dilute a hard-blocking condition like a suspended account.

**Exceptions.** When exceptions are granted for legitimate activity, scope them by person, resource, condition, and time. Never exclude an entire organization or all admin accounts from evaluation just to work around one false positive.

**Workload identities.** You cannot ask a background process to tap MFA like a human user. Context must fit workloads: approved runtime environment, issued identity, credentials, audience, actions, and usage patterns. Remediation may require blocking the workload, rotating credentials, or fixing configuration rather than sending interactive challenges.

## 11. Auditing and observable deployment

A decision based on risk context should be able to explain what it relied on. Logs may store:

```json
{
  "decisionId": "decision-902",
  "requestId": "req-614",
  "tenantId": "minh-an",
  "principalId": "principal-93",
  "action": "report:export",
  "resourceId": "report-41",
  "decision": "DENY",
  "reasonCodes": ["REQUIRED_DEVICE_CONTEXT_STALE"],
  "contextId": "ctx-713",
  "policyVersion": "policy-19"
}
```

It is unnecessary to copy full telemetry into every decision log. Access-controlled references to assessments can aid investigation while reducing data duplication. Do not log raw tokens, secrets, passwords, or device data beyond operational needs.

Track challenge rates, denial rates, failing context sources, stale data, event-to-enforcement latency, and false-positive feedback. Simply counting blocks does not reveal whether policy is protecting properly or disrupting legitimate users.

Before rolling out a new policy broadly, an observation or report-only mode can be used if supported, followed by rollout across a representative scope. Observation mode does not replace existing permission checks and must not report a request as blocked when it was actually only flagged in reports.

| Scenario to verify | Expected outcome |
|---|---|
| Low risk yet no entitlement | Deny |
| Has entitlement yet account is suspended | Deny; do not use low risk to reopen |
| Client sends compliant device header on its own | Not treated as verified evidence |
| Posture result from another device or another tenant | Not used for current request |
| Context source fails when that condition is mandatory | Apply unavailable policy; do not default to Allow |
| MFA completes yet device still fails requirements | Do not bypass device condition |
| Revocation event arrives after Permit cache was created | New decisions and related sessions update per designed mechanism |
| Challenge completed for another action | Not treated as approval for current request |
| Workload does not support interaction | Apply workload policy; do not open access because MFA is impossible |

## 12. Key takeaways

Risk context is scoped, time-bound evidence serving an access decision, not a permanent trust label attached to a user. A useful context must indicate which source supplied the signal, whom it applies to, how fresh it is, and what remains unknown.

Combining granted permissions with verified context helps IAM decide when to continue allowing access, when additional authentication or remediation is needed, and when to block. Zero Trust's value lies in enforcing those decisions properly at the resource and updating them when evidence changes.
