# Device Posture Policy Conditions

## 1. Device Posture Is an Input to Authorization Decisions

Device posture is the set of information about a device's state at a point in time, used to evaluate whether the device meets security conditions for a task. In Privileged Access Management (PAM), these conditions may apply at login, JIT privilege activation, credential retrieval, or opening administrative sessions.

For example, an organization may permit restarting a production service only from a managed device that meets a security baseline, has sufficiently fresh evidence, and carries no prohibited risk state.

Device posture does not replace user authentication or resource-level access decisions. A compliant host does not make every person using that host an administrator. Conversely, someone who completed MFA may still be using an unsuitable device for a sensitive operation.

NIST SP 800-207 states that no implicit trust is granted based solely on network location or asset ownership. This reminds PAM designers that "corporate laptop" and "on VPN" are insufficient to represent full device requirements. [NIST on Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final).

After this lesson, learners can select suitable posture signals, identify trusted sources, author conditions aligned with task sensitivity, and test handling of non-compliant, unknown, or stale states.

## 2. Scenario: Registered Device Not Yet Eligible

An uses an issued laptop to request `payment-worker` restart privileges on a production host. The device exists in the management inventory, yet its protection agent stopped reporting before the shift. An older report still records a healthy state.

If PAM checks only `managed = true`, the request may be permitted even though the organization does not know current protection state. If it takes only the latest healthy record without checking freshness, the condition "agent active" is also unverified.

A sound design must distinguish: managed, evaluated, what the evaluation result is, which exact device the result belongs to, and whether it remains fresh enough for the task.

Once the device is remediated and has fresh evidence, PAM can re-evaluate the request. There is no need to mark the device permanently untrusted due to one disconnection, nor should access be granted while mandatory evidence is missing.

## 3. Distinguishing Commonly Conflated Attributes

| Attribute | What It May Indicate | What Cannot Be Inferred |
|---|---|---|
| Registered | Device has an identity in the registration system | Still actively managed or meets baseline |
| Managed | Device falls within a defined management scope | Every configuration meets requirements |
| Compliant | Device meets the evaluation source's policy | That policy is strict enough for all PAM tasks |
| Risk state | Detection source assessed a risk level | Zero detections guarantees zero compromise |
| Fresh evidence | Evidence is within freshness bounds | Every underlying signal was just re-measured |
| Device-bound proof | Client proves use of a bound key | Device is malware-free or user has resource rights |

In Microsoft Intune, compliance is evaluated against rules and conditions configured by the organization; results can integrate with Microsoft Entra Conditional Access. Therefore, a `compliant` flag must be understood alongside the source's policy and evaluation scope, not as an absolute safety certification. [Device Compliance Documentation](https://learn.microsoft.com/en-us/intune/device-security/compliance/overview).

For PAM, it is necessary to know which baseline produced the compliant status. A baseline for reading internal documents may fall short of requirements for production administration hosts.

## 4. Selecting Signals by Risk and Observability

Not all device information needs to be collected. Choose signals relevant to the task's risk and reliably measurable on the platform in use.

| Signal Group | Example Condition | Points to Clarify |
|---|---|---|
| Asset management | Belongs to allowed admin workstation group | Management source, allowed subjects, and revocation state |
| Operating system | Organizationally supported version, meets patch baseline | How versions compare and meaning of passing state |
| Storage protection | Disk encryption per requirement | Verification source and platform support |
| Boot protection | Meets secure boot requirement if applicable | Appropriate observation or attestation mechanism |
| Endpoint protection | Agent active and risk state within bounds | Fresh reporting exists, how agent errors are represented |
| Platform integrity | No prohibited states like root/jailbreak per policy | Actual detection capability per platform |
| Freshness | Required results have not expired | Measurement time, aggregation time, and reuse limits |

Do not compare OS version numbers as arbitrary text strings. Normalize by platform and baseline rules. Also do not substitute "antivirus installed" for requirements that the agent be active, updated, and reported from a trusted source when the job demands them.

An unsupported check must have an explicit state. Do not turn `not supported` into passing just so all platforms emit a green flag. Separate profiles or task restrictions can be designed for that platform.

## 5. Data Sources and Binding to the Exact Device

Posture sources can be MDM, EDR, a device assessment service, or an attestation component. Each source needs clear responsibility and trust boundaries.

Do not accept `device_compliant: true` from a client-sent form or header as a verified result. PAM must receive information via protected integrations or queries to authoritative sources, then verify exact context.

In particular, posture must be bound to the device making the request. If a client can send the identifier of another machine meeting the baseline, policy will evaluate the right state for the wrong object.

Device identity, authentication evidence, and posture may come from different components. Design needs identifier mapping rules and handling for duplicates, hardware replacement, re-enrollment, or ownership transfer. Hostname, IP, and display name should only serve as supporting data when they cannot prove the required relationship.

If multiple sources exist, define which source is authoritative per attribute. Do not arbitrarily pick the most favorable record when MDM reports compliant while EDR reports high risk. Conflict-resolution policy and preservable rationale are required.

## 6. Evidence Contracts and Freshness

Each piece of evidence used for authorization should identify device, source, baseline, outcome, and relevant timestamps. The example below is an illustrative schema from a normalization service, not a concrete product payload:

```json
{
  "evidence_id": "posture-lab-918",
  "device_id": "managed-device-17",
  "provider_id": "endpoint-posture-lab",
  "source_policy_version": "admin-device-baseline-v8",
  "observed_at": "2026-12-01T07:20:00Z",
  "received_at": "2026-12-01T07:20:12Z",
  "valid_until": "2026-12-01T07:25:00Z",
  "normalized_state": "PASS",
  "checks": {
    "managed": "PASS",
    "supported_os": "PASS",
    "disk_encryption": "PASS",
    "endpoint_protection": "PASS",
    "risk_requirement": "PASS"
  },
  "provenance_reference": "verified-provider-record-918"
}
```

Timestamps are examples only. A five-minute limit is not a universal requirement for every source or task. Real sources may omit some fields above; in that case, define how normalized data is constructed and what assurance remains.

Distinguish state observation time from record receipt time. Receiving a record at 14:00 does not mean the internal state was measured at 14:00. A device checking in also does not prove every check was re-run.

If signals have different timestamps, conditions must examine freshness per mandatory signal or use a defined aggregation rule. Do not use a fresh timestamp from an unrelated field to refresh all of posture.

PAM uses server time and defined clock-skew rules. Records with anomalous timestamps, expired windows, or unverified provenance must be handled explicitly rather than extending validity by default.

## 7. Designing Profiles by PAM Task Type

A single posture condition for all work is often either too broad or too hard to meet. Profiles can be organized by sensitivity and access path.

| Illustrative Profile | Work | Control Intent |
|---|---|---|
| Lab diagnostics | Read restricted, non-sensitive diagnostic data | Sufficient device conditions for lab scope; no expansion to sensitive data |
| Production operations | Restart a service under change | Allowed admin workstation, corresponding baseline, and fresh evidence |
| PAM platform admin | Edit policies, vault config, or auth integrations | Specialized profile, authentication, and commensurate change controls |

The table is a risk-analysis example, not a universal formula that reads are always low risk. Reading credentials or sensitive data may demand very high assurance.

Profiles should specify mandatory attributes, freshness, accepted sources, handling of unknown states, and re-check points. Device conditions must combine with subject permissions, resource scope, MFA, and approval if work requires them.

Do not write conditions like "device meets posture **or** user is an administrator" when the intent is that administrators must also use compliant devices. Similarly, re-authenticating does not fix a device holding a prohibited state.

## 8. Representing PASS, FAIL, and UNKNOWN

A normalized model can use three states:

| State | Meaning | Impact When Mandatory Condition |
|---|---|---|
| `PASS` | Valid evidence satisfying specific requirement | May proceed to evaluate remaining conditions |
| `FAIL` | Evidence showing requirement is not met | Do not grant access under branch requiring that condition |
| `UNKNOWN` | Missing, expired, errored, or unverifiable | Wait for verification or handle via designed branch; do not grant access yet |

Source names and state counts may vary. Intentional mapping is needed, especially for remediating, unevaluated, not-applicable, or grace-period states.

A source may allow a grace period for ordinary work. That does not automatically mean PAM accepts the same grace period for all privileged operations. If allowed by the organization, document which tasks, scope, and durations apply.

Also check how the source system handles devices with no assigned policy. Do not infer that a `compliant` flag always means the exact administrative baseline PAM requires was run.

In this example's production profile, all mandatory checks must be `PASS` and sufficiently fresh. That is a choice of the lesson model; real systems must translate that choice into testable policies.

## 9. Pseudocode for Evaluating Device Conditions

The example below describes business logic only. It does not replace protocol verifiers, device attestation, or vendor SDKs:

```text
function evaluatePostureCondition(request, trustedContext, policy):
    device = resolveVerifiedRequestDevice(trustedContext)
    if device is UNKNOWN:
        return WAIT_OR_DENY("device-unresolved")

    if device.status != ACTIVE:
        return DENY("device-not-active")

    if not subjectMayUseDevice(trustedContext.subject, device):
        return DENY("subject-device-not-allowed")

    evidence = getEvidenceFromAllowedProvider(device, policy)
    if not validProvenanceAndSchema(evidence):
        return WAIT_OR_DENY("unverified-posture-evidence")

    if evidence.deviceId != device.id:
        return DENY("device-evidence-mismatch")

    if not sourceBaselineAccepted(evidence, policy):
        return WAIT_OR_DENY("baseline-not-accepted")

    if not allRequiredObservationsFresh(evidence, serverTime(), policy):
        return WAIT_OR_DENY("posture-stale-or-time-invalid")

    if anyRequiredCheckIsFAIL(evidence, policy):
        return DENY("posture-requirement-failed")

    if anyRequiredCheckIsUNKNOWN(evidence, policy):
        return WAIT_OR_DENY("posture-incomplete")

    return CONDITION_SATISFIED(
        deviceReference = device.id,
        evidenceReference = evidence.id,
        posturePolicyVersion = policy.version,
        decisionExpiry = boundedExpiry(evidence, policy)
    )
```

`CONDITION_SATISFIED` is not a full authorization decision for the entire PAM request. The system must still evaluate action, resource, duration, user permissions, authentication requirements, and related workflows.

`WAIT_OR_DENY` must map to concrete states per implementation policy. While waiting, privileges requiring that evidence must not activate. If an exception path is desired, use a branch with separate authority and conditions rather than turning `unknown` into `pass`.

Validate data types and value domains on inputs. The string `"false"`, blank values, or unknown states must not become boolean true via permissive type coercion.

## 10. Where Conditions Apply and Limits of Each Point

```mermaid
flowchart LR
    D[Device and posture sources] --> V[Verify and normalize evidence]
    V --> P[PAM policy evaluation]
    U[Identity and work request] --> P
    P --> G[Issue scoped grant or open session]
    G --> E[Enforcement point at API, proxy, or target]
    D --> R[Change events and re-checks]
    R --> E
```

Checkpoints may be the IdP, PAM gateway, activation API, or session proxy. Know accurately which work is protected by that point.

A product example is using Intune compliance in Microsoft Entra Conditional Access to require a compliant device when accessing policy-protected resources. This requires appropriate compliance policies and scope configuration; it does not automatically give every protocol or host outside that integration path equivalent checks. [Guide to Requiring Device Compliance](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-device-compliance).

Checking posture only at morning login does not prove the device still meets requirements when activating sensitive privileges hours later. Define when re-evaluation is required and how long old results may be reused.

If a vault hands out a password usable off-device, posture at checkout does not bind subsequent uses of that password. Design access paths, credential lifecycles, and enforcement points aligned with commitments.

## 11. Device State Changes After Granting Access

Endpoint posture can change after a decision: an agent stops running, the device is flagged risky, loses management, or is revoked. Policy must specify behavior for both new and ongoing activity.

Distinguish:

- Blocking new requests or grants.
- Blocking activation of an approved but unused decision.
- Stopping further operations on an open session.
- Revoking tokens, leases, or sessions per supported mechanisms.
- Handling already-running tasks on targets if corresponding requirements and capabilities exist.

Do not promise immediate termination of all activity if architecture evaluates only at token issuance. SSH sessions, application sessions, and background processes have different lifecycles; closing one layer does not prove other layers stopped.

Measure latency from when the observation source changes to when PAM receives, evaluates, and enforces. If periodic polling is used, choose intervals based on risk and source capability; do not call it zero-latency continuous monitoring.

A snapshot explains the basis at grant time, but does not freeze actual state. Conversely, new data must be reconciled to the exact device and grant to avoid erroneous revocations.

## 12. Caching, Source Outages, and Remediation

Caching may be needed for performance. Reuse limits must align with mandatory observations, baseline versions, revocation state, and task profiles. Do not keep a passing result indefinitely simply because fresh source lookups are failing.

When a source fails to respond, do not default to "healthy." One can wait, retry with bounds, surface remediation guidance, or route to a permitted exception branch. Distinguish integration errors from evidence that the device actually failed.

Design remediation paths so users can update, sync, or contact the right support team without being pre-granted production privileges. Guidance should state actionable reasons, such as expired evidence or unassigned baseline, while avoiding leakage of sensitive detection-system details.

Do not tell users to edit records themselves, disable agents, or alter device tags to bypass conditions. If mapping bugs or inaccurate evaluations occur, fix them at the responsible component and keep change evidence.

For running sessions during source outages, separate rules are needed. Policy may differ between a brief timeout and prolonged loss of observability, yet must be defined and tested rather than letting each node improvise.

## 13. Exceptions and Special Access Paths

Device posture exceptions must define subject, device or access-path type, task, resource, duration, authorizing party, and compensating controls. A `posture-excluded` group lacking a review date easily becomes a permanent bypass outside policy.

Do not treat every exception as permitting all tasks. A device awaiting updates might be allowed into a remediation channel without being allowed to retrieve sensitive administrative credentials.

Emergency accounts, workloads, and VDI need separate models matching their trust boundaries. A workload without a user laptop should not be forced to spoof human posture flags; instead, evaluate appropriate runtime identity and environment.

In VDI, clarify whether checks apply to the virtual desktop or the connecting local machine. If policy requires both, sources and enforcement points are needed for both. Do not infer that a healthy virtual desktop proves the user's physical machine also meets requirements.

Every exception usage must be recorded and reconciled afterward. When an exception expires, verify actual configuration and access closure rather than merely closing a work ticket.

## 14. Baseline Governance and Observing Policy Effectiveness

Posture baselines affect authorization, making permissions to edit baselines, policy-assignment groups, and state mappings sensitive. A change making an evaluation source easier to pass can widen access even though PAM rules stay unchanged.

Change processes should have owners, versions, test suites, impact assessment, and rollback plans. Rolling out to small cohorts helps uncover unsupported platforms or missing data before affecting all administrators.

Shadow or report-only evaluation can observe expected impact. Distinguish evaluation results from real enforcement; a rule in observe mode has not yet blocked non-compliant devices.

Decision events should store subject, device, operation, scope, profile, policy version, posture reference, timestamps, and reason codes. Then link to grants, sessions, and revocation outcomes. Storing full endpoint telemetry or unrelated sensitive details is unnecessary.

Track `fail`, `unknown`, `stale`, and source-error rates separately. Grouping everything under one "blocked" count makes it hard to know whether to remediate devices, fix integrations, or tune baselines. A rule suddenly blocking no one also warrants checking collection health and scope coverage.

## 15. Lab Acceptance Test Suite

Use only authorized lab devices, accounts, and data. Evidence from test sources can be simulated to test policies; do not disable production endpoint protection merely to create failure states.

| Scenario | Expected Outcome in This Lesson's Production Profile |
|---|---|
| Right device, baseline, and all observations fresh | Posture condition satisfied; proceed to other authorization checks |
| Client self-sends compliant flag | Not treated as verified evidence |
| Evidence belongs to another device | Denied due to object mismatch |
| Managed device lacking matching baseline | Do not infer posture satisfied |
| A mandatory check is FAIL | Do not grant access under profile requiring that check |
| A mandatory check is UNKNOWN | Wait or deny per policy, do not grant access yet |
| Record just received but observation expired | Do not use receipt time to refresh state |
| MDM and EDR sources return conflicting results | Handle per defined source and conflict rules |
| Attribute has wrong type or unknown value | Do not interpret as passing state |
| Device no longer active after decision approved | Re-check and handle before activation per policy |
| Posture degrades while session is open | Enforce committed behavior and latency |
| Posture source disrupted | Do not default healthy; reflect explicit degraded branch |
| CLI/API called outside UI | Conditions still enforced on protected paths |
| Exception expired | Do not continue using exception for new grants |
| Rule in observe-only mode | Report accurately as unenforced, do not treat simulation as blocked |

Test time boundaries too: just before, right at, and past freshness limits. Across multiple nodes, verify cached results and revocation events apply consistently within published limits.

Outputs should include source data, policy, decision, effective privileges, and session results. A green compliant badge on a dashboard does not substitute for proof that conditions were enforced on the exact access event.

## 16. Lab Exercise: Designing a Posture Profile

Choose a specific PAM task, such as restarting a lab service simulating production. Identify required device signals by risk, authoritative sources, and binding to the requesting device.

Write freshness contracts, `PASS`/`FAIL`/`UNKNOWN` mappings, source-failure behavior, and re-check conditions. Combine the profile with user identity, privilege scope, MFA, approvals, and JIT durations; do not let posture become an independent rule widening all privileges.

Then test a passing case, a stale case, a wrong-device case, and a state change during an active session. A complete design must explain why access was granted, which device was evaluated, how long evidence remained valid, and how the system responds when conditions cease to hold.
