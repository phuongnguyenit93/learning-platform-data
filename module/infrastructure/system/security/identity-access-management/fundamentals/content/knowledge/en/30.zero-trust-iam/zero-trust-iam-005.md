# Device context

## 1. What role does device context play in Zero Trust?

**Device context** is the set of information about a device and its state associated with an access request. In Zero Trust-oriented IAM, systems can combine this information with identity, permissions, resources, and environmental conditions to decide whether to permit an action.

For example, the same employee with permission to read financial reports:

- On an organization-managed computer with appropriate protection state and fresh evidence, the employee may be allowed to download the report.
- On a device of undetermined state, the system may only allow viewing partial content inside a controlled environment.
- On a device with a critical risk alert, the system may block report access even if the user entered the right password and completed MFA.

The outcomes above are illustrative organization policies, not fixed rules for every system.

Device context adds the question **"which device does this request originate from and what state is that device in?"** to existing IAM questions:

```text
Who is requesting?
Do they have permission to perform this action?
On which resource and tenant?
Using which session or credential?
Do the device and current context satisfy policy?
```

A compliant device does not automatically grant the user additional business permissions. Conversely, a user with business permissions is not automatically allowed to use any arbitrary device for sensitive actions.

## 2. Distinguishing device identity, management, and posture

A flawed decision often starts by collapsing multiple distinct concepts into a single `trusted_device=true` flag.

| Concept | Question | Example | Limitation |
| --- | --- | --- | --- |
| Device identifier | Which device is the system referencing? | Device ID in an internal registry | A self-declared ID string does not prove request origin |
| Device registration | Under what process was the device enrolled? | Registering a device key with the organization | Registration does not prove the device is always safe |
| Device management | Is the device within management scope? | Device belongs to an endpoint management system | Having a management record does not prove current state |
| Device posture | Does device state meet specific conditions? | Disk encryption, screen lock, patches per policy | Signals can be stale, missing, or inaccurate |
| Device risk | Are there indicators raising the risk level? | Alert from an endpoint protection solution | No alerts does not guarantee the device is uncompromised |
| Binding to session or request | Does the device evidence truly belong to this request? | Proof of possession of a key bound to the device | Must be verified via a supported mechanism |

A managed device can fail policy due to missing patches. A device passing checks in the morning can trigger an alert in the afternoon. A "remember this device" cookie can smooth login UX, yet it does not prove OS protection posture.

In web applications, User-Agent or browser fingerprints are typically only secondary signals. They can change, be spoofed, or collide across devices. Do not rely on them as sole evidence to establish that a device is managed and eligible for access.

## 3. Commonly used signals

### 3.1. Signal groups

| Group | Example attributes | Questions when using |
| --- | --- | --- |
| Identification and registration | Device ID, registered key or certificate | Who issues it and who verifies ownership? |
| Management | Managing unit, registration status, ownership classification | Is the record still valid and in the right tenant? |
| Operating system | OS family, version, last update time | Does it meet the organization's baseline? |
| Data protection | Storage encryption state, screen lock | Is the reporting source trustworthy enough? |
| Endpoint protection | Agent status, risk alerts | Is the agent active and is data still fresh? |
| Integrity | Inspection results or attestation if available | What does the evidence actually assert and where are its limits? |
| Relationship to request | Key binding, session, authentication method | Does it prevent attaching another device's state to the request? |

Not every platform can supply every attribute. In particular, an ordinary browser cannot fully prove disk encryption status or endpoint protection software solely through webpage JavaScript.

When collection capability is missing, policy must handle the unknown state explicitly. Do not turn `UNKNOWN` into `COMPLIANT` just to avoid UI errors.

### 3.2. Attributes need provenance and timestamps

A conceptual record:

```json
{
  "device_id": "device_7d2",
  "tenant_id": "tenant_a",
  "management_state": "MANAGED",
  "posture_state": "COMPLIANT",
  "risk_state": "LOW",
  "source": "endpoint-management",
  "observed_at": "2026-01-15T08:00:00Z",
  "valid_until": "2026-01-15T08:05:00Z",
  "evidence_id": "evidence_92f"
}
```

This is an illustrative schema, not a mandatory standard format. The five-minute window merely illustrates validity duration; systems must determine bounds appropriate to each signal and action.

Aggregated states such as `COMPLIANT` must trace back to the baseline or policy version used for evaluation. If policy changes while a result still rests on an old baseline, the system should not treat those two results as automatically equivalent.

Do not look only at when a report was received. A newly resent report may carry stale observations. Distinguish observation time, ingestion time, and expiration time.

## 4. Trusted sources and binding to the request

### 4.1. Client self-assertions are insufficient to grant access

The following request does not prove the device meets policy:

```http
GET /tenants/tenant_a/financial-reports
Authorization: Bearer <access-token>
X-Device-ID: device_7d2
X-Device-Compliant: true
```

If clients can set headers freely, they can send another device's ID or assert arbitrary status.

The server must verify evidence via a designed mechanism, such as an authenticated endpoint management source, posture evaluation service, managed agent, or platform-appropriate attestation mechanism.

Even when a report comes from a valid source, it must still be verified to belong to the right device and the right session or request under evaluation.

```text
A valid report for device A
  does not by itself prove
the current request was sent from device A.
```

### 4.2. Proof of key possession and its limits

A device may be associated with a registered key. An authentication or credential mechanism can require proving possession of that key during access.

Even so, distinguish:

- Proof of key possession indicates the caller controls the key under the mechanism in use.
- Posture evidence indicates a source observed or evaluated certain device attributes.
- Policy decides how to combine those two forms of evidence.

mTLS or a sender-constrained token mechanism can help bind credentials to a key when implemented properly. They do not by themselves prove the machine is fully patched, malware-free, or compliant with all policies.

Similarly, a `device_id` claim inside a signed token can be trustworthy information from the issuer about context at issuance time, yet it does not guarantee the token is only used from that device. With bearer tokens, anyone possessing the token can use it unless additional binding is enforced by the resource server.

### 4.3. Attestation must be interpreted within its exact scope

When platforms support attestation, the verifier must check source, validity, freshness, and binding of the evidence to the device or session per the corresponding protocol.

Attestation is not a blanket claim that "the device cannot be compromised." It proves a set of attributes within a defined trust model. A point-in-time result also does not guarantee all future runtime states stay unchanged.

Only rely on attributes that the mechanism actually proves. Do not extrapolate additional protection state from evidence that only confirms origin or key possession.

## 5. Incorporating device context into IAM decisions

### 5.1. Authentication and business permissions remain baseline conditions

A policy for downloading sensitive reports might require:

```text
Principal is active
AND holds report.export permission in target tenant
AND resource is within permitted scope
AND appropriate authentication level
AND device evidence is verified and bound to the request
AND device is managed
AND posture meets current baseline
AND risk does not exceed threshold
AND mandatory signals are still fresh.
```

This is an illustrative policy. Whether an action mandates a managed device depends on the organization's needs and risk profile.

Do not use a good device score to compensate for lacking permission on the resource. Nor should you add multiple weak signals into a score high enough to override a mandatory condition like a disabled account.

### 5.2. Allow, restrict, step-up, and deny

| Illustrative scenario | Potentially appropriate policy decision | What must be enforced |
| --- | --- | --- |
| User has permission, device meets requirements, evidence is fresh | Allow | Preserve limits on action, resource, and duration |
| Sensitive action requires more recent authentication | Require additional authentication | Bind result to exact session and action |
| Device is unmanaged, yet product permits restricted viewing | Grant restricted mode | Backend genuinely blocks downloads or forbidden actions |
| Posture fails mandatory requirements | Block and guide remediation | Do not grant access simply because user completes MFA |
| Device has a critical risk alert | Deny or terminate session per policy | Propagate decision to enforcement points |
| Mandatory signal is stale or unverifiable | Do not grant access based on that signal | Apply failure rules and refresh evidence |

**Step-up authentication** increases confidence in user authentication. It does not directly fix an unencrypted disk, a disabled agent, or a device with malware alerts.

If policy requires both MFA and compliant posture, passing MFA satisfies only one condition.

Restricted mode must also be understood realistically. Hiding a download button in the UI does not stop users from calling the file download API directly. Allowing data viewing also cannot guarantee preventing manual screenshots or copying. Commitments must match enforcement mechanisms.

### 5.3. Do not treat internal network as substitute evidence

IP address or network location can be a contextual signal. However, connecting from an office network or VPN does not prove the device is managed and meets the baseline.

Similarly, a device outside the office network is not automatically invalid. Policy should rely on defined conditions rather than inferring trust purely from network location.

## 6. Collection, evaluation, and enforcement flow

A conceptual model:

```mermaid
flowchart TD
    A[Resource access request] --> B[Authenticate principal and tenant context]
    B --> C[Verify binding to device]
    C --> D[Fetch signals from trusted source]
    D --> E[Check freshness and baseline]
    E --> F[Evaluate permissions and contextual policy]
    F --> G[Enforce allow, restrict, or deny]
    G --> H[Log reasons and monitor changes]
    H --> F
```

The return arrow represents the capability to re-evaluate upon changes or periodically. It does not mean the system knows every device event instantaneously.

In a separation-of-responsibilities architecture:

- Signal sources supply attributes and evidence.
- The decision component evaluates policy.
- Enforcement points sit at the gateway, application, API, or wherever resources are protected.
- Session and event mechanisms support updates or revocation when conditions change.

If a decision requires "view-only," "no export," or "expires after time X," the enforcement point must support that condition. Returning a list of conditions with nothing enforcing them does not change effective access.

Do not leave shortcut paths bypassing enforcement points. An API behind a gateway still needs protection under the designed internal trust model.

### 6.1. Pseudocode example

```java
Decision authorizeExport(AccessRequest request) {
    Principal principal = authentication.requirePrincipal(request);
    Resource resource = resources.requireInAuthorizedScope(
        principal, request.tenantId(), request.resourceId()
    );

    permissions.require(principal, "report.export", resource);

    VerifiedDeviceBinding binding =
        deviceBinding.requireVerified(request, principal);

    DeviceEvidence evidence =
        postureProvider.requireEvidence(binding.deviceId());

    if (!evidence.belongsTo(binding, resource.tenantId())) {
        return Decision.deny("DEVICE_CONTEXT_MISMATCH");
    }

    if (!evidence.isFresh(clock.now(), policy.exportFreshness())) {
        return Decision.deny("DEVICE_EVIDENCE_STALE");
    }

    if (!evidence.isManaged()
            || !evidence.matchesBaseline(policy.deviceBaseline())
            || evidence.hasBlockingRisk()) {
        return Decision.deny("DEVICE_REQUIREMENTS_NOT_MET");
    }

    if (!authentication.satisfiesExportRequirement(principal)) {
        return Decision.requireStepUp("EXPORT_AUTHENTICATION_REQUIRED");
    }

    return Decision.allowUntil(
        policy.earliestRelevantExpiry(principal, evidence)
    );
}
```

This is architectural illustrative code, not a complete program. Objects and methods must be implemented according to the system's verification mechanisms.

`allowUntil` is meaningful only if the enforcement point actually enforces expiration. When risk changes, the system may need to re-evaluate before that timestamp.

The device check function must not merely compare a client-sent `device_id` with a healthy posture record. It must rely on verified binding.

## 7. Freshness, caches, and active sessions

### 7.1. Passing policy at login is not enough for the whole session

Example:

```text
08:00  Device has compliant evidence; user logs in.
08:20  Endpoint protection source raises a risk alert.
08:21  User requests downloading a sensitive report.
```

If the system simply stored `device_compliant=true` at 08:00 and never re-evaluated, the 08:21 decision could rely on outdated information.

Mechanisms that can be combined:

- Evidence lifetimes tailored to action sensitivity.
- Re-evaluation before sensitive operations.
- Periodic posture refreshes on an appropriate cadence.
- Ingesting state-change events from supported sources.
- Invalidating caches or flagging sessions for re-evaluation.
- Restricting or terminating access per policy when risk arises.

Calling it continuous evaluation does not guarantee zero latency. Collection, event propagation, cache, and decision-application times must be understood.

### 7.2. Self-contained tokens can hold stale state

Posture claims inside an access token typically reflect what the issuer knew at issuance time. A resource server checking only signature and expiration will not automatically know the device just changed state.

Short token lifetimes can bound part of the delay, yet they do not create instant revocation. If requirements demand faster response, there must be state checks or updates enforced by the resource server.

Refresh tokens must also not automatically keep re-issuing access based on stale posture. Refresh flows must satisfy current conditions per the system's contract.

### 7.3. Caches must keep proper scope

An access decision cache may simultaneously depend on:

```text
principal + session + device + tenant
+ action/resource class
+ posture/baseline version
+ policy version + validity window
```

Not every system needs this exact key set, yet cache keys must cover the attributes that genuinely influence the decision.

A compliant device result in tenant A should not automatically satisfy tenant B's different baseline. A decision for reading internal public documents does not automatically apply to exporting sensitive data.

When policies, posture sources, or device management relationships change, stale cached results must be handled appropriately.

## 8. Unknown states and signal-source outages

Device management sources can respond slowly or become temporarily unreachable. Devices can also go offline and fail to submit fresh reports.

Distinguish:

| State | Meaning |
| --- | --- |
| `COMPLIANT` | Evidence shows baseline met within defined scope and time |
| `NON_COMPLIANT` | Evidence shows one or more conditions not met |
| `UNKNOWN` | Insufficient information to conclude |
| `STALE` | Information exists but exceeded its usable time limit |
| `ERROR` | Collection or verification encountered an error |

`UNKNOWN` does not equate to a malware-infected device; neither does it prove the device is safe. Handling must match the action being protected.

For a condition mandatory to download sensitive data, failing to verify that condition must not automatically turn into allow. Policy may block the action, request fresh evidence, or allow a less sensitive feature that has its own policy.

If an organization accepts using the most recent evidence within a limited window during a service outage, it must define the action scope, maximum evidence age, and conditions invalidating the exception. That is a concrete risk choice, not a reason to skip checks indefinitely.

Emergency access procedures, if any, must be designed separately with identity, duration, least privilege, and auditing. Never create a client-sendable flag to bypass posture.

## 9. Device lifecycle and protecting collected data

### 9.1. Enrollment, changes, and revocation

Device context must follow the device lifecycle:

```text
Enrollment
  → establish management relationship and keys
  → collect state
  → evaluate on use
  → owner or configuration changes
  → lost, decommissioned, or revoked.
```

When a device is reported lost or removed from management, associated enrollments, keys, certificates, sessions, and grants must be handled per design. Simply deleting a display row in a management UI does not automatically invalidate old credentials.

Shared devices must also be distinguished from users. A policy-compliant machine does not give everyone logging onto it the same permissions. A machine reassigned to another employee should not let the former owner's session remain valid simply because the device ID did not change.

For personal devices, management capabilities and collection rights may differ from organization-owned devices. Policies and enrollment experiences must accurately reflect this scope.

### 9.2. Collect only what serves decisions

It may suffice to know whether a device meets the baseline or remains managed, rather than copying the full installed-software list and personal data into IAM.

Practical principles:

- Select attributes directly tied to policy.
- Control which people and services can view posture data.
- Limit retention duration and usage purpose.
- Protect linkages between device ID, user, and tenant.
- Avoid using opaque fingerprints as the sole factor to block users.
- Provide sufficiently clear reasons and remediation steps without leaking sensitive control details.

When auditing decisions, you can log:

```text
principal_id=user_41
tenant_id=tenant_a
device_ref=device_7d2
action=report.export
decision=DENY
reason=DEVICE_EVIDENCE_STALE
evidence_ref=evidence_92f
policy_version=device-export-v3
request_id=req_581
```

Do not log private keys, access tokens, or full sensitive evidence in ordinary logs. Log read permissions and retention periods must align with the sensitivity of device-linked data.

## 10. Test scenarios to include

| Scenario | Required outcome |
| --- | --- |
| Authorized user, policy-compliant device, fresh evidence | Permitted exact granted action and scope |
| Healthy device, yet user lacks resource permission | Access not granted solely on device state |
| Client self-asserts compliant device header | Not treated as verified evidence |
| Client sends ID of another device with healthy posture | Invalid binding must be detected |
| Evidence from valid source, but stale | Not reused beyond policy limits |
| Baseline changes while cache still holds old result | Decision updated per appropriate version and validity |
| Device raises alert after user logs in | Session and subsequent actions re-evaluated per latency target |
| User completes MFA on device failing mandatory requirement | MFA does not waive posture condition |
| Token containing device ID used from elsewhere | System does not assume claims prevent replay; checks binding per design |
| Posture service unresponsive | Explicit error policy applied; mandatory conditions not bypassed |
| Same device accesses two tenants with different baselines | Decision from one tenant does not auto-apply to the other |
| Device revoked yet old sessions or credentials exist | Handled per defined invalidation target |
| Restricted mode hides export button | Export API still enforces limits when called directly |

Device context is useful when each signal has a trusted source, a validity bound, and accurate binding to the request. In Zero Trust-oriented IAM, device state is one bounded input to access decisions; it must work alongside authentication, least privilege, tenant scope, and resource-side enforcement.
