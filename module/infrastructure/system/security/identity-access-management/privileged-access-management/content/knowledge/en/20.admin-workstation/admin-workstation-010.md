# Pre-Session Health Checks

## 1. Health checks serve the session-opening decision

A pre-session health check is the step that verifies whether an administrative workstation meets necessary conditions before opening a privileged access session. In Privileged Access Management (PAM), this step helps prevent introducing credentials or sensitive privileges onto an insufficiently verified device.

Results must bind to the exact device, user, session type, resource, and timestamp. Passing a check at the start of the day does not inherently authorize every subsequent session.

After this lesson, learners can:

- Organize a preflight workflow before an administrative session.
- Select endpoint evidence and distinguish health from network reachability.
- Recognize missing, stale, wrong-device data, or non-reporting sources.
- Bind check results to a specific session-opening attempt.
- Handle remediation, source failures, and status changes after a session has opened.

A health check is not an absolute proof that a machine is malware-free. It confirms observable conditions against a defined profile. Microsoft emphasizes in its privileged access devices guidance that the assurance of the source machine affects downstream account, intermediary, and resource layers. [Guidance on privileged access devices](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-devices).

## 2. Scenario: machine has network access yet is unsafe to administer

An needs to open an administrative session to `app-pay-01` to read service status. The workstation reaches the PAM portal and signs in successfully, yet the protection sensor stopped sending data. The compliance dashboard still shows results from an older assessment.

There are three separate questions:

1. Can the machine reach the necessary services?
2. Is there sufficient current evidence to assess security posture?
3. Does that evidence satisfy the profile for the requested session type?

The answer “the PAM portal opens” resolves only part of the first question. It does not prove the sensor is active or the machine meets the administrative baseline.

An appropriate workflow pauses opening the session, identifies the source lacking sufficient evidence, and guides remediation. Once trustworthy fresh results arrive, the system re-evaluates. Do not cure this situation by giving the user the target password upfront to continue working outside PAM.

## 3. What does preflight scope include?

Check groups should be separated to know where to fix failures.

| Group | What needs verification | Example evidence |
|---|---|---|
| Device identity | Exact requesting machine and still permitted for use | Device identity, key binding, or corresponding verification result |
| Security state | Meets the task's profile | Compliance, endpoint protection, baseline, and risk state |
| Freshness and origin | Evidence still valid and from trusted source | Observation timestamp, provider, baseline version |
| Execution environment | Client and tools within supported scope | Managed client version, access-path configuration |
| Authentication conditions | Subject and auth strength meet requirements | MFA evidence, freshness if required |
| Session-path readiness | Gateway and session evidence can function as required | Session-preparation outcome, audit/recording readiness if mandatory |
| Privileges and work | Exact scope, account, and duration | Request, approval, capability, grant, or lease |

Endpoint health is the focus of this lesson. The remaining groups are related conditions of the session-opening flow and should not all be collapsed into one “machine healthy” flag.

For example, a temporarily unavailable gateway does not prove endpoint compromise. Conversely, a failing endpoint cannot be waived merely because the gateway is running fine.

## 4. Check profile for a specific session

An illustrative profile for a production administrative session may require:

- Device belongs to the permitted admin workstation group and is not revoked.
- Operating system, protection configuration, and client meet the chosen baseline.
- Endpoint protection evaluated via a suitable source, with no prohibited state.
- Mandatory observations remain fresh enough.
- Ability to bind evidence to the exact requesting device.
- Ability to enforce scope, duration, and mandatory session evidence.

Do not apply every check to every platform without knowing how to measure it. An unsupported condition must have explicit handling, such as a separate profile or restricting session types, rather than auto-marking it as passing.

Profiles must also be proportional to the task. Reading non-sensitive lab data and opening a PAM-platform admin session may need different conditions. However, “read-only” does not automatically mean low risk if the data contains credentials or sensitive information.

If the organization uses compliance from a device management system, know which policy produces the result. Intune, for example, evaluates configurations per compliance policy and platform; evaluation cadence also relates to device check-in and update cycles. A compliant state should not be treated as an instantaneous re-measurement of every signal at session open. [Documentation on compliance policy](https://learn.microsoft.com/en-us/intune/device-security/compliance/overview).

## 5. Preflight workflow before receiving target privileges

The workflow can be organized into six steps:

1. **Identify the attempt:** user, device, target, session type, account/capability, and request revision.
2. **Collect evidence:** retrieve required data from authoritative sources.
3. **Check quality:** exact device, right schema, sufficient freshness, matching baseline, and verified origin.
4. **Evaluate profile:** classify as passing, failing, or unverified.
5. **Re-check at open:** ensure results remain valid and scope has not changed.
6. **Open session conditionally:** only after all mandatory conditions of the flow are satisfied.

```mermaid
flowchart TD
    A[Specific session-open request] --> B[Verify device and collect evidence]
    B --> C{Evidence sufficient and fresh?}
    C -->|No| D[Wait for verification or remediate source]
    C -->|Yes| E{Meets health profile?}
    E -->|No| F[Do not open session and guide remediation]
    E -->|Yes| G[Reconcile privileges, MFA, and session conditions]
    G --> H{Result still valid at open?}
    H -->|No| B
    H -->|Yes| I[Grant scoped privilege or credential and open session]
```

The flow does not require running every measurement from scratch each time. Evidence still valid per profile can be reused, yet reuse must be bounded and explainable.

Do not load target credentials or open privileged sessions before the corresponding gate completes. Logging into a portal to submit a request should not be treated as an already-authorized target administrative session.

## 6. Distinguishing endpoint protection health from installed software

An application icon appearing or a service existing is insufficient to prove all protection and observation capabilities are working.

Separate at least these questions: is the software installed, are required features enabled, is the sensor reporting, and does the central source have enough data to assess risk?

In Microsoft Defender for Endpoint, device health info reflects sensor data delivery and service communication. States may indicate the device is reporting, has configuration issues, or is no longer reporting. Thus, “no new alerts seen” does not automatically mean the device is clean if the sensor has lost observability. [Sensor health check documentation](https://learn.microsoft.com/en-us/defender-endpoint/check-sensor-status).

Do not apply default labels and thresholds from a dashboard as conditions for every sensitive session without evaluation. A PAM profile may require different freshness bounds or specific signals than how an overview screen classifies devices.

If management and protection sources return conflicting results, apply a defined source-resolution rule. Do not pick the most favorable result merely to pass preflight.

## 7. Local observation aids diagnostics, does not replace trusted evidence

Operators can run read-only checks in an authorized environment to understand why preflight failed. Commands and tools must match the platform and product in use.

Example on a Windows lab machine with the appropriate Defender module:

```powershell
Get-MpComputerStatus |
    Select-Object AMServiceEnabled,
                  AntivirusEnabled,
                  RealTimeProtectionEnabled,
                  AntivirusSignatureLastUpdated
```

`Get-MpComputerStatus` returns antimalware software status on the machine. The example selects only a few attributes to observe, changes no configuration, and forms no composite conclusion for the entire health profile. [Get-MpComputerStatus documentation](https://learn.microsoft.com/en-us/powershell/module/defender/get-mpcomputerstatus?view=windowsserver2025-ps).

Limitations of the output must be understood:

- These attributes do not automatically prove the EDR sensor is communicating normally.
- Antivirus status does not represent all checks such as OS baseline or device management.
- If the command does not exist or errors, one cannot infer the machine lacks protection; another product may be in use or the environment unsupported.
- A screenshot or output snippet sent by a user should not replace the entire verified evidence pipeline.

Do not run commands altering configuration, disabling protections, installing arbitrary tools, or granting broad local admin merely to turn check boxes green. Remediation must pass through appropriate device-management tools and authority.

## 8. Freshness: check close to session open

Three timestamps should be stored separately: when the source observed, when the system ingested data, and when PAM evaluated. A newly arrived record may contain a stale observation.

Simulated example:

| Time | Event | Meaning |
|---|---|---|
| T0 | Source observes compliant state | Establishes basis for a defined validity window |
| T0 + 1 min | PAM evaluates preflight passing | Does not yet mean session is opened |
| T0 + 12 min | User finally clicks open session | Must check whether the old result is still fresh enough |
| After open | Source reports new risk state | Must handle per running-session policy |

If the profile accepts evidence only within five minutes in the lab, the T0 result cannot be used indefinitely for an action at T0 + 12 minutes. This number illustrates how to test, not a universal standard.

Freshness of an aggregate record is also insufficient if a mandatory signal inside was measured long ago. Define how individual signals are checked or how the aggregator guarantees it.

When receiving events out of order, do not let a late-arriving stale record overwrite newer state uncontrollably. Abnormal future or unverifiable timestamps must also be classified rather than extending validity.

## 9. Preflight outcomes and handling paths

A usable model:

| Outcome | Meaning | Pre-session behavior |
|---|---|---|
| `READY` | Health conditions verified and satisfied | Proceed to check authorization and open session |
| `REMEDIATION_REQUIRED` | Evidence confirms a requirement failed | Do not open session; guide suitable remediation |
| `UNVERIFIED` | Insufficient trustworthy data or data expired | Wait, bounded retry, or follow permitted exception branch |
| `PRECHECK_ERROR` | Technical failure preventing check completion | Do not treat as passing; log error and coordinate support |

State names are a design convention. What matters is distinguishing failed from unknown, while never granting privileges merely because the system hit an error.

Messages should indicate what must be done: device missing baseline, evidence expired, sensor not reporting, or verification source failing. Do not ask users to enter a “checked” flag manually to override system results.

Work approval and preflight health are independent conditions. An approved request may wait for device remediation; approval by a service owner does not inherently grant authority to bypass all endpoint security requirements.

## 10. Binding results to the exact session-opening attempt

A generic health result is easily misapplied to another person, machine, or scope. The system must maintain linkage between precheck and session open.

Illustrative record model:

```json
{
  "precheck_id": "precheck-lab-2010",
  "request_id": "PAM-LAB-2010",
  "request_revision": 1,
  "subject_reference": "idp-lab:user-an",
  "device_reference": "admin-device-17",
  "session_type": "proxied-ssh",
  "target_resource": "asset-app-pay-01",
  "target_account_reference": "managed-account-pay-ops",
  "health_profile_version": "admin-session-health-v4",
  "evidence_references": ["mdm-evidence-18", "edr-evidence-42"],
  "result": "READY",
  "decision_expiry_reference": "server-managed-expiry-2010"
}
```

This is server-side verified data, not self-asserted JSON from a client to be trusted. How expiration and result integrity are represented must follow real integration.

Before opening the session, re-verify subject, device, request revision, target, account, and validity. Do not use a result meant for machine A to grant a session on machine B. If the user alters target or session type, evaluate conditions corresponding to the new scope.

If caching is used, cache keys and TTLs must reflect conditions affecting outcomes. Caching by username alone is insufficient when the same person has multiple devices or task types.

## 11. Pseudocode coordinating the session-open gate

The following describes flow responsibilities, not a complete program or cryptographic verifier:

```text
function openPrivilegedSession(request, authenticatedContext):
    require request is currentStoredRevision(request.id)
    require validAuthenticatedSubject(authenticatedContext)

    device = resolveVerifiedDevice(authenticatedContext)
    if device is UNKNOWN:
        return UNVERIFIED("request-device-unresolved")

    profile = resolveHealthProfile(request, device)
    evidence = collectAuthorizedEvidence(device, profile)

    if collectionFailedTechnically(evidence):
        return PRECHECK_ERROR("evidence-collection-error")

    if provenanceInvalidOrRequiredFactsMissingOrStale(evidence, profile):
        return UNVERIFIED("health-evidence-incomplete")

    if requiredConditionFailed(evidence, profile):
        return REMEDIATION_REQUIRED("health-condition-failed")

    healthDecision = recordBoundPrecheck(request, device, evidence, profile)

    if not exactScopeAuthorizationAndAuthenticationSatisfied(request):
        return ACCESS_NOT_GRANTED

    if not healthDecisionValidForCurrentSessionAttempt(healthDecision):
        return RECHECK_REQUIRED

    if not mandatorySessionControlsReady(request):
        return SESSION_NOT_OPENED

    return createScopedSessionAndRecordOutcome(request, healthDecision)
```

Recording results and opening sessions must be designed so an expired or out-of-scope decision cannot be used. If steps execute asynchronously, keep enough state to reconcile upon retry, avoiding creating unintended extra sessions.

If session creation times out, do not assume for certain no session was created. Reconcile outcome by managed identifier before retrying. A passing preflight does not eliminate consistency issues in the authorization flow.

Do not place credentials into error logs or debug outputs of the session-opening step. Account and lease references are generally more appropriate than secret values.

## 12. Remediation and retrying

A remediation flow can start by identifying root cause, routing to the right support team, making authorized changes, and waiting for fresh evidence. Do not mark passing merely because the user says they rebooted or clicked sync.

Distinguish task types:

- Updating or configuring the device via management tools.
- Fixing onboarding, identity mapping, or sensor communication.
- Handling compromise indicators per response procedure.
- Fixing policies or evaluation sources when a bug is confirmed.

If device compromise is suspected, do not continue using it to load privileged credentials merely to finish an urgent task. Pivot to another qualifying admin device or use a designed emergency procedure.

Remediation paths should work without first requiring the blocked production privileges. Otherwise, users can get trapped in a loop needing privileges to fix the condition to get privileges.

After remediation, re-run the gate and link the new result to the request. Preserve necessary failure history to explain events, rather than overwriting the old result to passing as if no problem ever occurred.

## 13. Status changes after a session has opened

Preflight is a pre-session check, not a promise that state remains unchanged for the entire session. A policy is needed for new signals arriving after privileges are granted.

The system may block new sessions, block additional activities, revoke leases, or close sessions via supported mechanisms. Choices must rest on risk and operational impact; do not let individual nodes guess.

Closing a session does not automatically guarantee stopping all background processes or invalidating all disclosed credentials. If the user received a password usable outside the proxy, assess continued usability and corresponding revocation or rotation mechanisms.

Measure latency from observation source to decision and enforcement. If the design checks only at session creation, state that limitation clearly rather than describing it as continuous control.

Also handle mere connectivity loss to the posture source. A brief timeout and confirmed high-risk evidence may lead to different actions, yet every branch needs accountable policy and evidence.

## 14. Exceptions and check-platform outages

The preflight service may fail while operations teams must handle another incident. Ways to sustain administration without turning check failures into default approval must be prepared.

An exception may permit only specific subjects and devices to perform narrow tasks for a defined duration, with compensating controls and an authorized party. Do not use blanket non-expiring exceptions for all administrators.

Break-glass accounts or paths must have dedicated procedures, including authentication, credential storage, scope, alerts, and post-use reconciliation. Emergency use does not mean erasing traces or turning an unknown-state device into passing the normal profile.

If caching is permitted during a source outage, clearly bound which evidence remains valid and when caching cannot be used. Do not apply a “take last known good” rule indefinitely.

Once services recover, reconcile opened sessions, remaining exceptions, and credentials needing handling. Closing the pipeline incident alone does not prove all temporary privileges were revoked.

## 15. Evidence, metrics, and operational accountability

A preflight record must explain who requested, which device was used, which profile was evaluated, based on which sources, when, and with what outcome. When a session exists, link to resource, target account, grant or lease, and termination result.

Do not store full endpoint data if unnecessary. Limit sensitive details, read permissions, and retention per purpose; private keys, passwords, or full tokens are never needed to prove health was checked.

One can track rates of `READY`, remediation required, unverified, and technical errors; time from request to result; per-source latency; sessions opened under exception; and sessions not linked to a precheck.

A high `READY` rate does not automatically prove strong control. It could rise because baselines were loosened or parsers skipped mandatory checks. Monitor profile changes, data sources, and access paths to understand outcomes.

Clearly divide responsibilities across endpoint management, PAM operations, work owners, and response teams. Business approvers do not necessarily hold authority to modify baselines or approve device-security exceptions.

## 16. Lab acceptance test suite

Prepare authorized test accounts, endpoints, and simulated targets. Use test evidence sets or sources to trigger failure branches; do not disable production protections merely to test the gate.

| Scenario | Expected result |
|---|---|
| Exact device, sufficient fresh evidence, meets profile | Proceeds to check privileges then opens exact session |
| PAM portal reachable yet sensor not reporting | Does not infer healthy from network connectivity |
| Newly received record contains stale observation | Handled per freshness of mandatory observations |
| Evidence belongs to a different device | Not used to open session from current device |
| A mandatory check fails | Remediation required, session not opened |
| Source times out or returns invalid schema | `UNVERIFIED` or technical error per design, not passing by default |
| Preflight passes yet session opened after expiration | Re-checked |
| Target or request revision modified after preflight | Old result does not open for new scope |
| MFA or approval missing despite passing health | Privileges not granted based on health alone |
| Mandatory audit/recording not ready | Session not opened missing mandatory condition |
| Retry after session-creation timeout | Reconciled to avoid creating unintended sessions |
| Source reports new risk while session open | Enforces committed behavior and latency |
| Exception expired | Cannot continue opening sessions via that exception |
| Calling open-session API outside UI | Still passes through corresponding gate |

Test both broker outcomes and actual target-side state. A “blocked” message is insufficient if a session or credential was already created before checks finished.

## 17. Practice completing a pre-session runbook

Pick a concrete lab session, such as SSH via proxy to a simulated production resource. Define the profile, data sources, freshness limits, and device-binding method.

Write a runbook covering request identification, collection, evaluation, handling failures, and re-checking right before open. Document local diagnostic observations separately from the evidence the system uses for enforcement.

Then prepare three cases: eligible, sensor losing reporting capability, and result expiring before clicking open. Reconcile session status, created privileges or credentials, and corresponding logs.

The runbook is satisfactory when it can prove the exact device was evaluated against the exact profile for that access attempt, missing conditions were not turned into passing, and only after completing the gate did the system open special privileges within permitted scope.
