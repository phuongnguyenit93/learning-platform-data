# Continuous Verification in Zero Trust

## 1. Why verify continuously?

An employee successfully logs in to a learning platform at 8:00 AM. By 10:00 AM, the account's session cookie may have been stolen; the device may just have been flagged for malware; or the user may have switched to an unusual network and access location. If the system treats the initial login outcome as an assurance covering the entire work session, an attacker can keep using granted privileges until the session expires.

**Continuous verification** in a **Zero Trust** architecture is the practice of re-evaluating identity, permissions, and access context throughout the lifecycle of interaction with resources. The system makes decisions based on current information, necessary permission scope, and defined policies; decisions can be adjusted or revoked when risk signals change.

Zero Trust is often phrased as *never trust, always verify*—never granting implicit trust simply because a user, device, or service is on an internal network or previously authenticated. However, continuous verification does not mean forcing users to enter passwords on every action or rerunning full authentication for every packet. What matters is that **every resource access is governed by appropriate policy**, while existing sessions and permissions are re-examined when new events or signals arise.

In the **SECURITY_SECURITY_ASSURANCE** module, continuous verification turns the claim "the system applies Zero Trust" into verifiable assertions: identities are verified, permissions are constrained, device and environmental signals are considered, decisions are consistently enforced, and access can be revoked promptly when conditions change.

### Learning Objectives

After this lesson, you can:

1. Explain continuous verification and its connection to Zero Trust principles.
2. Distinguish identity authentication, authorization, context evaluation, and session re-evaluation.
3. Describe policy decision and enforcement components in a Zero Trust architecture.
4. Design the verification lifecycle from login, resource access, and context shifts to access revocation.
5. Identify evidence and test cases to prove continuous verification is effective.
6. Recognize limitations, operational risks, and metrics to track during deployment.

## 2. Related Zero Trust principles

Zero Trust is an architectural and operational approach, not a single product. Core principles directly tied to continuous verification include:

- **Protect resources, not based on network location:** resources may be APIs, data, applications, servers, or services. Connections from LAN, VPN, or cloud networks do not automatically grant access.
- **Verify explicitly:** examine user or workload identity, permissions, device state, target resource, and request context.
- **Least privilege:** grant only the right permissions, resources, actions, and duration required.
- **Assume breach:** design to limit blast radius, detect anomalous activity, and revoke privileges when needed.
- **Evaluate based on policy and signals:** access decisions must reflect current state; stale or missing data must follow defined rules.
- **Monitor and improve continuously:** record relevant events, test control effectiveness, and refine policies based on evidence.

"Never trust" should not be misunderstood as treating every user as suspicious or denying everything. Zero Trust demands **no implicit trust**; legitimate access is still granted when evidence and policy meet requirements.

## 3. What does continuous verification involve?

An access decision typically examines multiple signal groups:

| Signal group | Question to answer | Examples |
|---|---|---|
| **Identity** | Who is the subject and to what level has identity been verified? | User ID, workload identity, MFA, authentication method strength |
| **Authorization** | Which actions may the subject perform on which resources? | Role, scope, object relationship, tenant, admin rights |
| **Device posture** | Does the device meet security requirements? | Disk encryption, patches, endpoint protection, management status |
| **Workload/service identity** | Does the calling service hold the right identity and come from an allowed environment? | Workload certificate, service account, mTLS, attestation |
| **Resource sensitivity** | How sensitive is the resource? | Personal records, exam results, payment data, admin functions |
| **Context** | Under what conditions does the request occur? | Time, access origin, device, location at proper granularity, behavior |
| **Threat signals** | Are there new threat indicators or events? | Exposed token, malicious IP, anomalous behavior, EDR alerts |
| **Session state** | Is the session still valid and meeting current conditions? | Expiry, last authentication timestamp, permission changes, revocation status |

Not every application needs to collect every signal. Select based on risk level and data source reliability. Location signals may be inaccurate; risk scores may yield false positives; device status may arrive late. Policies must define sources, freshness, reliability, and handling for missing or conflicting signals.

## 4. Authentication, authorization, and continuous verification

Three concepts are often conflated:

| Activity | Question | Example |
|---|---|---|
| **Authentication** | Has the subject proven its identity? | Password plus MFA, workload certificate |
| **Authorization** | What may this identity do on which resources? | Instructor views only results for assigned classes |
| **Continuous verification** | Do conditions for continued access still hold? | Device flagged unsafe leads to restricting or revoking sensitive-data sessions |

Successful login supplies only part of a decision's inputs. An authenticated identity does not imply every action is allowed. Similarly, an unexpired token does not prove the user still holds permission, the device remains compliant, or the session has not been revoked.

### 4.1. Decision at each access

When a subject requests a resource, the system should check:

1. Are identity and authentication proof valid?
2. Do permissions cover the right resource and action?
3. Do device, workload, and context conditions satisfy policy?
4. Are there threat signals, revocation states, or mandatory re-verification conditions?
5. If permitted, with what scope and duration is access granted?

For example: students can view their own grades; instructors can view results of assigned classes; support staff do not automatically receive permission to read all data solely by being on the internal network.

### 4.2. Re-evaluation when state changes

During a long session, the system must re-examine access upon triggers such as:

- User changes roles, is locked out, or has permissions revoked.
- Device transitions to non-compliant, becomes unmanaged, or triggers a security alert.
- Token, certificate, or session is revoked or nears expiry.
- Risk alert involves the account, device, source address, or workload.
- User escalates to a more sensitive operation, such as viewing data -> bulk export.
- Critical signals become stale or unverifiable.
- Policy or resource classification changes.

Organizations can combine event-driven, periodic, per-resource-request, and verification-expiry evaluations. No single frequency suits every application. Higher frequency reduces the lifetime of incorrect permissions, yet increases latency, system load, and risk of disrupting users.

## 5. Policy decision and enforcement architecture

NIST SP 800-207 describes Zero Trust architectures with logical components supporting access decisions and enforcement. Names may map to different services or functions depending on the system.

- **Policy Engine (PE):** evaluates requests and signals to decide whether to permit, deny, or adjust access per policy.
- **Policy Administrator (PA):** executes PE decisions by establishing, maintaining, or terminating access paths.
- **Policy Enforcement Point (PEP):** point enforcing policy—permitting, monitoring, and terminating connections or requests to resources.
- **Policy Decision Point (PDP):** general term for the decision function; in NIST's model, PE and PA coordinate to make and enact decisions.
- **Policy Information Points / signal sources:** systems supplying info such as identity management, PKI, threat intelligence, continuous diagnostics and mitigation (CDM), SIEM, and resource data.

```mermaid
flowchart LR
    S["Subject: user / device / workload"] --> PEP["Policy Enforcement Point"]
    PEP -->|Access request| PE["Policy Engine"]
    ID["Identity / MFA / PKI"] --> PE
    DEV["Device posture / CDM"] --> PE
    TH["Threat intelligence / SIEM"] --> PE
    RES["Resource metadata / sensitivity"] --> PE
    POL["Policy / risk rules"] --> PE
    PE -->|Decision| PA["Policy Administrator"]
    PA -->|Allow, restrict, or revoke| PEP
    PEP -->|Valid request| R["Protected resource"]
    PEP --> LOG["Telemetry / audit events"]
    LOG --> PE
```

In this diagram, PEP intercepts and enforces requests. PE uses policies and signals to decide; PA translates decisions into enforcement actions. Logs and telemetry supply data for monitoring, investigation, and subsequent evaluation. A system may merge some components or deploy them across layers, but decision and enforcement responsibilities must stay clear.

### 5.1. Information sources must have quality

The PE can make sound decisions only if input data is trustworthy. For instance:

- Identity providers must issue and verify tokens with accurate issuer, audience, signature, expiry, and conditions.
- Device management systems must track which entity owns a device, when status was last updated, and how lost connectivity is detected.
- Threat intelligence sources must provide update timestamps, provenance, and false-positive handling.
- Resource registries must reflect accurate sensitivity levels and resource owners.
- Logging systems need synchronized time and preserve links between requests, decisions, and enforcement actions.

If a signal source fails or expires, policy must specify whether to deny, demand stronger verification, restrict functionality, or allow conditionally. Handling must match sensitivity; do not default all cases to fail-open or fail-closed without impact analysis.

## 6. Continuous verification lifecycle

A general lifecycle can be divided into steps:

1. **Establish identity:** verify user, device, or workload identity via an appropriate method.
2. **Collect context:** retrieve permissions, posture, resource sensitivity, session status, and threat signals.
3. **Evaluate policy:** evaluate the request against policy, risk, and signal freshness.
4. **Enforce decision:** permit, deny, limit scope, request additional authentication, or create a time-bounded access session.
5. **Observe activity:** record relevant behaviors and events, detecting deviations.
6. **Re-evaluate:** re-evaluate on triggers, periodically, or before sensitive actions.
7. **Revoke or adapt:** downgrade permissions, request re-verification, end the session, or block requests when conditions fail.
8. **Preserve evidence:** retain decisions, policy versions, relevant inputs, and enforcement outcomes for verification.

```mermaid
flowchart TD
    A["Resource access request"] --> B["Verify identity and session"]
    B --> C["Collect permissions, device posture, context, threat signals"]
    C --> D["Policy Engine evaluates"]
    D --> E{"Decision"}
    E -->|Deny| F["Deny and log"]
    E -->|Step-up| G["Require additional auth / conditions"]
    G --> C
    E -->|Allow with scope| H["PEP enforces bounded access"]
    H --> I["Monitor and log telemetry"]
    I --> J{"Re-evaluation trigger?"}
    J -->|No| K["Continue within limits and lifetime"]
    K --> I
    J -->|Yes| C
    I --> L["Revoke / reduce access / end session"]
    L --> M["Update evidence and assess"]
```

In real deployments, re-evaluation may occur before a request, via events pushed from device management systems, or when policy detects state changes. Rerunning full collection from scratch for every packet is unnecessary; ensure enforcement points do not use expired decisions and have mechanisms to recognize revocation events.

## 7. Designing policies by risk and sensitivity

A policy should specify at minimum:

- Subject: user, group, device, or workload.
- Resource and action: read, update, export, administer, call API.
- Identity conditions: authentication method, assurance level, account status.
- Device/workload conditions: management, posture, certificate, environment.
- Context conditions: time, access source, anomaly signals.
- Sensitivity and impact of improper access.
- Decision: allow, deny, step-up, restrict, quarantine, or revoke.
- Duration: validity period of decisions, tokens, sessions, or caches.
- Handling when data is missing, sources fail, or signals conflict.
- Logs and decision reasons to retain.

Simple illustrative matrix:

| Resource/action | Minimum conditions | Decision when unmet |
|---|---|---|
| Student views own grades | Valid identity, proper record relationship, valid session | Deny and log |
| Instructor views assigned class grades | MFA per policy, valid role, active class relationship | Deny or require additional verification |
| Admin changes user permissions | Privileged account, strong MFA, compliant device, proper approval | Step-up or deny |
| Bulk data export | Dedicated export permission, allowed purpose, scope limits, and monitoring conditions | Block, require approval, or cap volume |
| Workload calls internal service | Valid workload identity, right audience, mTLS or channel protection, minimal scope | Deny and alert |

Do not treat a single signal like IP address or geographic location as absolute proof of identity. Such signals are only part of context and must combine with identity, permissions, posture, and request sensitivity.

### 7.1. Short-lived permissions and narrow scope

Continuous verification works better when permissions are constrained from the start:

- Tokens carry audiences and scopes specific to the service and purpose.
- Privileged access is granted temporarily (*just-in-time*) with an expiry.
- Sensitive sessions have authentication lifetimes aligned with risk.
- Workloads use dedicated identities with lifecycle-managed, rotatable credentials.
- Refresh tokens, session cookies, and policy caches have revocation or re-evaluation mechanisms.

Short-lived tokens shrink the abuse window if leaked, yet do not solve everything alone. If refresh tokens can be used indefinitely or gateways cache allow decisions too long, access can persist after an account is locked. Inspect the entire credential lifecycle and revocation propagation delay.

### 7.2. Re-authentication and step-up authentication

**Step-up authentication** requires extra authentication evidence when an action or context carries higher risk. For example, a user logged in with a passkey may need to re-verify before changing payment methods or exporting sensitive data.

Not every context shift needs to prompt the user again. The system can automatically shrink scope, block one action, drop the session to read-only mode, or end the session. Responses must balance risk, usability, and security requirements.

## 8. Example: continuous verification for a multi-tenant learning platform

Assume the platform uses a Java/Spring Boot backend serving multiple schools. Students, instructors, and administrators access data belonging to their own tenants. Services expose APIs to view results, export reports, and manage permissions.

### 8.1. Risk scenario

An instructor logs in from a managed device and is permitted to view their class's grades. Mid-session, EDR flags the device for malware. If the backend checks tokens only at login without receiving fresh posture signals, an attacker can keep using the session to read or export data.

**Security objective:** allow access only while identity, permissions, tenant, device state, and resource conditions meet active policy.

### 8.2. Policy and expected behavior

| Situation | Expected policy | Required evidence |
|---|---|---|
| Instructor accesses assigned class on compliant device | Permit read in right tenant and class | Decision log, passing integration test |
| Instructor alters ID to view another tenant's class | Denied at backend, no data returned | Negative test, deny log, and response check |
| EDR flags device non-compliant mid-session | Revoke or restrict session per policy; require device remediation | Posture event, receipt timestamp, revocation event, and stale-session test |
| Account locked after token issuance | Token/session stops granting access past permitted time | Account disable event, propagation time, access test using old token |
| User requests bulk export | Evaluate separate export permission, sensitivity, scope, and step-up/approval if needed | Policy trace, approval, audit log, and limit test |
| Reporting workload calls results API | Verify workload identity and service-specific scope | Certificate/identity evidence, mTLS test, authorization log |

### 8.3. Illustrative decision flow

1. User logs in via identity provider; MFA and account status are verified.
2. API gateway/PEP receives request and forwards required info to the policy decision service.
3. Policy engine checks role, tenant, class relationship, sensitivity, posture, and session state.
4. If permitted, PEP forwards request to the service; the service also verifies object permissions and tenant before querying.
5. The system logs decision ID, policy version, appropriate resource ID, outcome, and correlation ID.
6. When EDR emits an unsafe-device event, the posture source updates; the policy engine re-evaluates the session or next request.
7. PEP denies new requests, revokes the session, or restricts permissions; the event is logged for investigation.

If the PEP does not receive the revocation event, or the service continues accepting the old token without status checks, the claim "continuously verified" is unproven. Measure latency from signal generation until every enforcement point applies the new decision.

### 8.4. Decision pseudocode

The conceptual logic below illustrates conditions to evaluate. It is not a complete policy engine or production-ready code:

```text
function authorize(request, subject, resource, context):
    if not subject.identity_is_valid:
        return DENY("identity_invalid")

    if subject.account_is_disabled or subject.session_is_revoked:
        return DENY("subject_or_session_revoked")

    if not permission_allows(subject, resource, request.action):
        return DENY("permission_missing")

    if not tenant_scope_matches(subject, resource):
        return DENY("tenant_boundary_violation")

    if resource.is_sensitive and context.device_posture != COMPLIANT:
        return DENY_OR_STEP_UP("device_not_compliant")

    if context.signal_is_stale:
        return STEP_UP_OR_DENY("required_signal_stale")

    if context.risk_requires_stronger_authentication:
        return STEP_UP("stronger_authentication_required")

    return ALLOW(
        scope = least_privilege_scope(request, resource),
        expires_at = policy_defined_expiry()
    )
```

In a real system, each condition requires verified data sources, error handling, logging, testing, and state-update mechanisms. Denial or step-up branches must be specified in policy, not left ad hoc per service.

## 9. Control layers to sustain verification

Continuous verification usually requires multiple coordinated layers:

### 9.1. Identity and credentials

- Use unique identities for users and workloads.
- Verify token issuer, audience, signature, expiry, and state.
- Apply MFA or strong authentication per risk level.
- Manage account, privilege, certificate, and secret lifecycles.
- Support locking accounts, revoking sessions, and invalidating exposed credentials.

### 9.2. Device and workload posture

- Enroll devices and bind state to device identities.
- Check patch levels, encryption, endpoint protection, and critical configurations.
- Verify workload identities service-to-service.
- Detect revoked certificates or workload identities.
- Define maximum posture freshness; stale data must trigger policy handling.

### 9.3. Policy enforcement

- Place PEPs at appropriate boundaries: gateways, reverse proxies, service meshes, apps, or data layers.
- Enforce object permissions at the backend; never rely solely on UI or gateway.
- Propagate context and decisions securely; prevent clients from self-declaring roles or tenants.
- Maintain consistent policy updates, revocation, and privilege limits across enforcement points.
- Protect PEPs against bypass or unintended fail-open configurations.

### 9.4. Telemetry and response

- Record allow/deny/step-up/revoke decisions with sufficient investigative rationale.
- Detect anomalous logins, accesses, or behaviors.
- Correlate identity, device, network, application, and workload signals.
- Maintain playbooks for exposed tokens, compromised accounts, non-compliant devices, and policy modifications.
- Measure time from detection until permissions are revoked across enforcement points.

Not all data belongs in logs. Minimize personal data, avoid logging passwords, raw tokens, or secrets; control log access, retention periods, and usage purposes.

## 10. Verifying continuous verification: claims, tests, and evidence

A claim like "all access is continuously verified" is too broad without defining scope. Break it into testable subclaims.

| Claim | Verification criterion | Evidence |
|---|---|---|
| CLM-01: All requests to in-scope resources traverse the designated PEP | Inventory access paths; attempt direct calls to origin/service; inspect routing config | Resource/API inventory, network/config review, negative bypass tests |
| CLM-02: Decisions rely on current identity and permissions | Token validation accurate; role, scope, tenant, and object permissions checked | Invalid/expired/revoked token tests; authorization tests; code/config reviews |
| CLM-03: Posture signals influence decisions | Compliant/non-compliant and stale states behave per policy | Posture-change tests, event traces, decision logs |
| CLM-04: Sessions can be revoked when risk changes | Revocation propagation time sits within approved thresholds | Revocation tests, source and PEP timestamps, logs of rejected old sessions |
| CLM-05: Permissions are scoped by resource and duration | Scope, audience, TTL, and privileged access are appropriate | Token inspections, policy tests, privileged access reviews |
| CLM-06: Sensitive actions are evaluated under strengthened conditions | Step-up/approval/deny matches policy | Export tests, admin actions, policy traces, and approval records |
| CLM-07: Decisions are traceable and investigable | Logs link request, subject, resource, policy version, and decision | Sample audit trails, log integrity/access reviews |

### 10.1. Core test suite

| Test case | Action | Expected result |
|---|---|---|
| Expired token | Send request with expired token | Rejected; old cache does not permit |
| Wrong audience/issuer token | Use validly signed token intended for another service | Rejected |
| Session revocation | Lock account or revoke session, then reuse old cookie/token | Rejected within committed propagation window |
| Permission change | Remove role or class relationship mid-session | New permissions take effect per SLA; invalid actions rejected |
| Device loses posture | Switch posture to non-compliant | Sensitive sessions/resources restricted per policy |
| Stale signal | Stop posture updates past TTL | Stale data not treated as currently compliant |
| Tenant mismatch | Swap tenant/object ID in request | Backend rejects; no data leaked |
| PEP bypass | Attempt direct call to internal address or origin | Cannot access outside protected enforcement point |
| Credential replay | Replay stolen token or credential in test conditions | Constrained by audience, TTL, sender constraints, or extra controls per design |
| Policy update | Modify policy to revoke a granted privilege | New decision takes effect within defined validity time |
| PEP/PE failure | Simulate decision service unavailability | Fail-open/fail-closed matches policy per sensitivity |
| Step-up | Invoke admin action from low-assurance session | Requires additional verification or rejects |

Tests must confirm both responses and real side effects. An API returning HTTP 403 after writing or exporting data in a background task is still a bug. Similarly, testing revocation solely by confirming the logout endpoint returns success does not prove old tokens are invalidated at every PEP.

### 10.2. Evidence quality

Evidence should tie to:

- Claim, policy, and control tested.
- Application, policy, gateway/PEP versions, and related configs.
- Environment, timestamp, signal sources, and data freshness.
- Test identities, roles, devices, and sample resources (with sensitive data minimized).
- Requests, decision IDs, enforcement outcomes, and matching logs.
- Coverage scope, untested cases, errors, and exceptions.
- Executor or system, reviewer, and conclusion.

A single "Access denied" screenshot is generally insufficient. Prove the request traversed the enforcement point, which policy applied, what data was used, and that no alternate path bypassed controls.

## 11. Latency, caching, and revocability

A major challenge of continuous verification is that decisions can rest on no-longer-fresh data. For example, an account is locked at 10:00 while its token remains valid until 11:00; the gateway caches allow for 15 minutes; the service skips revocation checks. During that window, invalid permissions remain usable.

### 11.1. Sources of latency

- Time to detect and emit events from IdP, EDR, or device management systems.
- Time to transmit events to the policy engine.
- Time for the policy engine to recompute decisions.
- Time to update or invalidate caches at PEPs.
- Time for services to receive new states.
- Token/session lifetimes and refresh capabilities.

Set revocation time targets per sensitivity level. The key metric is the duration from **the event invalidating access conditions** until **the last moment the system can still honor the old permission**.

### 11.2. Controlled policy caching

Caching lowers latency and policy engine load, yet needs bounds:

- TTL aligned with resource sensitivity and risk.
- Invalidation when roles, accounts, posture, or policies change.
- Never serve cached allows after receiving a revoke event.
- Attach policy versions or decision versions to spot stale decisions.
- Monitor cache hit rates, stale decisions, and invalidation times.

High-impact resources may require live evaluation or very short caches. For low-sensitivity operations, time-bounded caching can be reasonable if risk is accepted and verified.

### 11.3. Fail-open and fail-closed

When the PE or signal sources are unavailable, systems must have pre-designed behavior:

- **Fail-closed:** deny when mandatory conditions cannot be verified; boosts protection though may impact availability.
- **Fail-open:** continue access under certain conditions; preserves availability though can open security gaps.
- **Degraded mode:** permit only low-sensitivity actions, use valid credentials/decisions within tight bounds, or require extra verification.

No single option suits all resources. For example, a public-notice service may have a different degraded mode than an API exporting personal records or altering admin rights. Decisions must follow impact, risk appetite, availability needs, and formal approval.

## 12. Operational and assurance metrics

Measurements should show what the system checks, how fast it detects, and how effectively permissions are revoked.

| Metric | Meaning | Interpretation |
|---|---|---|
| PEP coverage | Ratio of in-scope resources/access paths protected by verified PEPs | Requires complete inventory; do not count gateways alone |
| Policy decision coverage | Ratio of requests with traceable, appropriate decisions | Distinguish requests actually checked by policy from missing logs |
| Revocation latency | Time from revoke event until old permissions stop working | Track median and high percentiles, per PEP type |
| Stale signal rate | Ratio of decisions using signals past TTL or of unknown freshness | Indicates data source quality |
| Step-up success/failure | Ratio of additional-verification prompts succeeded/failed | Combine with false rejections and abandonment behavior |
| Unauthorized access attempts | Volume and trend of invalid requests | Classify by cause, resource, and severity |
| Policy bypass findings | Number of access paths bypassing PEPs or controls | Critical findings requiring priority handling |
| False positive/negative | Rates of false alerts and false permits found via testing/investigation | Define sample and method; false negatives are especially critical |
| Evidence freshness | Ratio of key claims with evidence matching current version | Avoid reusing old tests for new releases |
| Control remediation time | Time to fix policy, PEP, identity, or posture flaws | Combine severity and retest results |

Do not set a goal like "100% of requests must call a remote policy engine" if the architecture uses verified caches or local policy enforcement. The right goal is that every decision has a valid basis, enforcement points cannot be bypassed, and permissions can be revoked within approved time limits.

## 13. Risks and limitations of continuous verification

### 13.1. Wrong or manipulated signal sources

If devices report false compliant states, identity providers are breached, or policy engines receive bad data, decisions fail even when workflows run properly. Protect signal sources, verify provenance, check integrity, monitor anomalies, and plan for when a source loses trust.

### 13.2. Over-concentrating power in the policy engine

The PE or central policy system has huge blast radius. If compromised or misconfigured, many resources can be exposed or locked out. Separate administrative duties, review policies, enforce version control, require approvals for major changes, test pre-deploy, maintain backups, and prepare recovery plans.

### 13.3. Overlooking access paths

A gateway protecting the main API does not mean all paths to resources are protected. Batch jobs, exports, admin endpoints, database connections, debug paths, and service-to-service calls can skip PEPs. Inventory paths, inspect network routes, review service accounts, and test bypasses.

### 13.4. False positives and workflow disruption

Anomalous signals can repeatedly lock out legitimate users or trigger re-verifications. Overly strict policies reduce productivity and encourage workarounds. Evaluate signal quality, measure false positives, design degraded modes, and provide controlled support workflows.

### 13.5. Privacy and excessive monitoring

Collecting location, behavior, and device states impacts privacy. Collect only signals needed for defined purposes, limit viewer access, retention, and usage; review legal obligations and provide appropriate notices.

### 13.6. Operational complexity

Numerous policies, PEPs, and signal sources introduce misconfiguration, latency, and troubleshooting difficulty. Standardize policies, classify resources, govern changes, maintain end-to-end observability, and automate tests. Incremental rollout across risk-defined scopes is easier to assess.

## 14. Integrating into SDLC and operations

Continuous verification must be designed early and sustained post-release:

| Phase | Tasks | Evidence |
|---|---|---|
| Requirements | Identify subjects, resources, actions, sensitivity, and access conditions | Access matrix, data classification, risk scenarios |
| Design | Select PEPs, PE/PA, identity/posture sources, triggers, and TTLs | Architecture diagrams, threat models, policy designs |
| Development | Enforce backend authorization, validate tokens, propagate context securely | Code reviews, unit/integration tests, policy tests |
| CI/CD | Check policies, configs, secrets, dependencies, and bypass tests | Pipeline reports tied to commits and policy versions |
| Pre-release | Verify revocation, stale signals, fail modes, and alternate paths | Release evidence, test reports, risk acceptances if any |
| Operations | Monitor decisions, posture, tokens, latency, drift, and anomalies | Dashboards, logs, alerts, control health |
| Changes/incidents | Re-evaluate affected policies, sessions, credentials, and resources | Incident records, updated risks, retests, corrective actions |

Any change to roles, APIs, data flows, identity providers, gateways, service meshes, or session storage can invalidate claims. Pipelines should trigger corresponding tests; significant changes require extra reviews and evidence.

## 15. Checklist for evaluating a continuous verification implementation

- [ ] Are protected resources, subjects, actions, and scope defined?
- [ ] Is there an access-path inventory including batch, export, admin, and service-to-service?
- [ ] Are user/device/workload identities verified via trusted sources?
- [ ] Is authentication separated from authorization and policy evaluation?
- [ ] Are permissions restricted by object, tenant, action, scope, and duration?
- [ ] Does device/workload posture have a source, owner, freshness, and stale-state detection?
- [ ] Do policies have re-evaluation triggers and handling for missing/conflicting signals?
- [ ] Are PEPs non-bypassable; do services still enforce permissions at proper layers?
- [ ] Do tokens, sessions, caches, and refresh credentials have verified revocation mechanisms?
- [ ] Does revocation latency have sensitivity-based thresholds measured in reality?
- [ ] Are fail-open/fail-closed/degraded modes defined and approved?
- [ ] Are logs traceable without storing secrets or excessive personal data?
- [ ] Are there tests for expired tokens, permission changes, lost posture, stale signals, bypasses, and PE/PEP failures?
- [ ] Is evidence tied to policy version, build, environment, timestamp, and scope?
- [ ] Are owners, finding remediation processes, and reassessment schedules established?

Checklists are an initial review step. Assurance conclusions must rest on configurations, testing, logs, and inspection of real access paths.

## 16. Self-review questions

1. Why does successful authentication at login not prove a user remains permitted to access resources later?
2. How does continuous verification differ from requiring MFA on every request?
3. How do PE, PA, and PEP responsibilities differ?
4. If an account is locked while an old token is still accepted by the gateway cache, which claim fails and what evidence is needed?
5. Why must API gateways, backends, batch jobs, and service-to-service calls all be checked when assessing PEP coverage?
6. When the policy engine loses connectivity, should fail-open, fail-closed, or degraded mode be chosen for an API exporting personal data? What factors govern the choice?
7. Propose how to measure permission revocation time from when a device is flagged non-compliant until every enforcement point rejects the old session.

## 17. Key takeaways

- **Continuous verification** re-evaluates identity, permissions, and context throughout the access lifecycle.
- Zero Trust grants no implicit trust based on network location or past logins; every resource access must be controlled per policy.
- Authentication, authorization, and session re-evaluation are related yet distinct activities.
- PE evaluates policy, PA translates decisions into actions, and PEP enforces and monitors access.
- Least privilege, bounded tokens/sessions, fresh signals, fast revocation, and telemetry are critical elements.
- Verify PEP coverage, signal quality, revocation latency, caches, fail modes, and potential bypass paths.
- Assurance must prove real behavior through tests and evidence bound to specific versions, policies, environments, and scopes.

### Guiding references

- **NIST SP 800-207 — Zero Trust Architecture:** Zero Trust architecture and logical components.
- **NIST SP 800-207A — A Zero Trust Architecture Model for Access Control in Cloud-Native Applications in Multi-Location Environments:** reference for access control in cloud-native applications and multi-location environments.
- **NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations:** control families related to access control, identification/authentication, auditing, and system integrity.
- **NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management:** reference for digital authentication and authenticator management.

The documents above provide foundational references. Deployment models, evaluation frequencies, revocation thresholds, and error handling must be determined according to architecture, resource sensitivity, risk appetite, and organizational obligations.
