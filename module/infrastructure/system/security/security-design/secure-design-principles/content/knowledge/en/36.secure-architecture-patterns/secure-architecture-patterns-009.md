# Compensating control

## Learning objectives

After this lesson, learners can:

1. Explain **compensating controls**, distinguishing them from primary controls, supplemental controls, root-cause remediation, and mere risk acceptance.
2. Accurately define the protection objective, threats, attack paths, and **security invariants** that a compensating measure must help preserve.
3. Select a well-grounded combination of risk-reducing controls when a primary measure cannot yet be deployed; recognize the limits of WAFs, segmentation, monitoring, encryption, and manual approvals.
4. Design compensating controls at the right trust boundaries using **least privilege, secure defaults, defense in depth, attack-surface reduction**, and fail-secure error handling.
5. Build evidence of effectiveness, measure residual risk, monitor operations, and govern exceptions with explicit owners and expiration dates.
6. Test missed paths, bypasses, dependency outages, and rollback decisions before deploying controls into production.

## 1. What is a compensating control?

A financial application uses a document-processing library with a publicly disclosed vulnerability. A patch is not yet compatible with a critical business flow, yet continuing to accept documents from the Internet unchanged leaves the system heavily exposed. Engineering temporarily moves processing into an isolated worker, restricts file types and sizes, strips unnecessary network permissions, drops process privileges, blocks risky entry paths, and monitors anomalous events. Meanwhile, the team plans a library replacement and patch verification.

These measures qualify as **compensating controls** if they narrow or block attack paths tied to the vulnerability while root remediation is pending. They **do not automatically make the library safe**, nor do they mean the vulnerability is fixed.

A **compensating control** is an alternative control or combination of controls applied when a required or expected primary control **cannot yet be deployed, is not functioning sufficiently, or must be temporarily deferred**, aiming to reduce risk to an evaluated and acceptable level within a defined scope. Its value is measured by how effectively it cuts attack paths or impact **relative to the original protection goal**, not by how many tools are installed.

In the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this is a **secure architecture pattern** enabling controlled evolution—yet it can accumulate **security debt** if compensating controls become permanent exceptions nobody verifies.

### 1.1. Distinguishing closely related concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Primary control** | Direct control fulfilling the protection objective | Enforcing authorization on every resource-access API |
| **Compensating control** | Alternative control reducing risk while primary control cannot yet be met | Isolating a legacy app, narrowing entry paths, and enforcing controlled gateway authorization |
| **Defense in depth** | Multiple protective layers designed concurrently, even when the primary layer works well | mTLS, resource authorization, audits, and narrowed service privileges |
| **Mitigation / workaround** | Measure reducing risk or impact; qualifies as a compensating control if scoped and evidenced properly | Temporarily disabling a vulnerable feature |
| **Remediation** | Fixing the root cause and eliminating the vulnerable condition | Upgrading to a patched version; fixing authorization logic |
| **Risk acceptance** | Authoritative decision accepting residual risk | Risk owner approves a time-bounded exception backed by evidence |

A new firewall rule may simply be **supplemental defense** when primary requirements are already satisfied. It is a **compensating control** when designed to offset a specific primary-control gap and governed as a temporary or conditional decision.

### 1.2. What compensating controls can and cannot promise

Compensating controls can:

- Reduce the paths feeding untrusted data into a vulnerable component.
- Shrink privileges and cap consequences if a component is compromised.
- Improve detection, containment, and incident response.
- Provide an independent barrier when the primary control is unavailable.
- Sustain service continuity during transitions with explicitly evaluated risk.

Compensating controls **do not automatically**:

- Fix the underlying vulnerability or prove it is no longer exploitable.
- Deliver identical assurance to the primary control.
- Substitute for legal, contractual, or policy obligations without proper assessment and approval.
- Justify skipping authentication or authorization because "monitoring is enabled."
- Eliminate the need for testing, periodic reviews, and exception expiration dates.

For example, **logging unauthorized access** is not equivalent to **authorization preventing unauthorized access**: logs aid post-breach investigation after data has already been read.

## 2. Start from the protection objective rather than tools

Before selecting controls, write down **what must remain true** and what is currently missing.

### 2.1. Define the security invariant

A **security invariant** is a security property that must hold regardless of which technologies an implementation uses. Example:

> Only authenticated and authorized users may read invoices belonging to their own tenant across every production access path.

Another invariant:

> Externally submitted document data must never allow the processing runtime to read production secrets or connect to unrelated administrative systems.

These invariants are far more concrete than "must have a WAF" or "must put services behind a VPN." WAFs and VPNs are only candidate mechanisms; they do not replace proving the invariant.

To design compensating controls, document:

1. **Assets and value to protect**: customer data, payment capabilities, signing keys, account creation flows.
2. **Threats**: privilege escalation, identity spoofing, unintended code execution, data leaks, unauthorized state changes.
3. **Missing primary control**: exact gap, where it ought to be enforced, and dependencies on it.
4. **Exposure scope**: which callers, endpoints, environments, data classes, and paths are exposed.
5. **Existing barriers**: remaining active layers and verification evidence.
6. **Residual risk**: attack paths the compensating measure does not fully block.
7. **Exit criteria**: when the compensating control may be retired, primary control restored, or legacy system decommissioned.

### 2.2. Attack-path mapping example

```mermaid
flowchart LR
    U["External client"] --> G["Gateway"]
    G --> A["Legacy API"]
    A --> D[("Customer DB")]
    A --> W["File processing worker"]
    W --> S[("Object storage")]
    W -. "Excess privileges / network paths" .-> I["Internal systems"]

    G -. "Rate limit / identity / validation" .-> A
    A -. "Resource authorization" .-> D
    W -. "Sandbox / egress control" .-> I
```

If the file-processing worker is vulnerable, compensating measures must target **file ingestion paths**, **worker execution privileges**, **outbound networking**, **data access**, and **escape detection**. Adding alerts solely at the gateway misses files enqueued by an internal service.

### 2.3. Inspect all trust boundaries

| Boundary | Question to answer | Risk if missed |
| --- | --- | --- |
| Internet -> gateway | Who can call, are they authenticated, and do bypass channels exist? | Admin or direct-origin endpoints stay open |
| Gateway -> application | Is caller identity verified and safely bound to the request? | Trusting client-supplied `X-User-Id` headers |
| Application -> data | Is authorization enforced per resource/tenant? | One user reads another tenant's data |
| Application -> worker | Can messages be tampered with, replayed, or injected via side paths? | Skipping HTTP validation layers |
| Worker -> internal network | Can a compromised process reach sensitive internal systems? | Lateral movement and secret theft |
| Control -> telemetry | How does the system react if logs or policy audits drop? | Silence mistaken for safety |
| Control -> management | Who can edit/disable rules, and where is change evidence kept? | The compensating control itself is bypassed via control plane |

A control placed well on **one path** accomplishes little if another path reaches the same resource without crossing it.

## 3. When are compensating controls appropriate?

Never start by asking "which tool is easiest to toggle on?" There must be **real constraints** making immediate primary-control deployment infeasible.

Typical valid scenarios:

- A third-party component lacks a patch or safe replacement immediately.
- Legacy systems cannot immediately support required security capabilities like MFA or fine-grained authorization policies.
- Multi-service architectural migrations spanning clients or partners require a transition period where two controls coexist.
- A control layer suffers a temporary outage, requiring a pre-designed degraded-operation state.
- Device, protocol, or compatibility constraints necessitate phased deployment of a new control.

**Unacceptable justifications** include "authorization is too complex so turn it off," "let everyone in to hit the deadline," or "we have a SOC, so no need to patch." Such proposals require re-evaluating architecture and feature scope rather than labeling shortcuts as compensating controls.

### 3.1. Preliminary criteria before adoption

| Criterion | Question |
| --- | --- |
| **Identified risk** | Is the exact gap requiring compensation clearly defined? |
| **Protection objective** | Are invariants and violation impacts specified? |
| **Effectiveness** | Which concrete attack paths does the compensating control actually cut or narrow? |
| **Coverage** | Does it cover all entry points, environments, and clients in scope? |
| **Independence** | If the primary control fails, does the compensating control share the same failure point or admin plane? |
| **Verifiability** | Do tests, audits, and metrics prove it is actively working? |
| **New risks** | Does it introduce new privileges, bottlenecks, sensitive data copies, or dependencies? |
| **Time limit** | Does it have an owner, review date, remediation plan, and exit criteria? |

If effectiveness or coverage cannot be proven, mark it as an **unverified proposal**—never mark it "mitigated" just because a config deployed cleanly.

## 4. Categories of compensating controls and their limits

### 4.1. Preventive, detective, containment, recovery, and governance

| Type | Example | Contribution | Limitation |
| --- | --- | --- | --- |
| **Preventive** | Gateway authorization, action allowlists, sandboxes, egress restriction policies | Blocks certain requests or consequences upfront | Bypassable if enforcement lacks complete coverage |
| **Detective** | Decision audits, anomaly alerts, integrity monitoring | Flags suspicious actions or states | Does not guarantee stopping data disclosure beforehand |
| **Containment** | Network segmentation, least privilege, workload isolation | Confines compromise blast radius | Does not fix vulnerabilities inside permitted boundaries |
| **Recovery** | Restore-tested backups, config recovery, safe rollbacks | Cuts impact and outage duration | Cannot recall data already read/exfiltrated |
| **Governance** | Exception approvals, privilege reviews, sunset dates | Keeps risks visible and owned | Approval paperwork stops no attacks by itself |

Strong solutions combine **multiple categories**. For instance, sandboxes contain file-processing exploits; gateway validation cuts risky inputs; audits/alerts spot anomalies; patching removes the root cause later.

### 4.2. "We have a WAF" does not prove a vulnerability is compensated

WAFs filter select patterns at the HTTP edge, yet often cannot see or understand:

- Encrypted payloads decrypted downstream of the gateway.
- Data flowing via brokers, batches, webhooks, or internal channels.
- Payloads using encoding variants or exploit paths unaddressed by rules.
- Authorization logic tied to principals, tenants, and database states.
- External side effects like calling payment APIs with valid credentials.

Thus a WAF rule offers bounded compensation only when evidence shows **the exact exploit path** traverses the WAF and the rule blocks relevant test conditions reliably. Where certainty falls short, add isolation, privilege reduction, feature disabling, or tighter access scopes.

### 4.3. "We have a VPN" does not automatically replace MFA or authorization

A VPN restricts **network reachability** to an app, yet users inside the VPN are not authorized for every resource. To shield a legacy app lacking MFA, place it behind an **identity-aware proxy** enforcing MFA, restrict eligible groups, close bypass routes, and heighten monitoring. Still verify:

- Do shared accounts or batch APIs bypass the proxy?
- Can legacy sessions be replayed directly from the permitted network?
- Does the proxy enforce resource permissions or login only?
- Does an identity-provider outage create a shared failure point?

**A network layer rarely substitutes completely for application-layer identity or access controls.**

### 4.4. "We have backups" does not compensate for every data risk

Backups restore lost or corrupted data; they cannot unsend customer records stolen by attackers. If the primary risk is **confidentiality**, backups fail the protection goal. For **availability or integrity**, backups help, provided backups themselves are protected and RPO/RTO plus real restore drills are verified.

## 5. Selecting controls along the threat path

### 5.1. From gap to matched control

Start by writing a simple chain:

```text
Asset
  <- Consequence to avoid
  <- Exploitation step the attacker must complete
  <- Access path / precondition
  <- Control gap
```

Then check where the compensating measure intervenes:

- **Block input:** shrink request sources or disable vulnerable features.
- **Block execution rights:** enforce policy across identity, action, and resource at a trusted enforcement point.
- **Contain spread:** minimize privileges, isolate processes, restrict networks and credentials.
- **Shrink dwell time:** detect and respond quickly; revoke leaked secrets.
- **Contain impact:** partition data, back up, and recover—without confusing these with stopping exfiltration.

If the attack path still encounters no effective barrier, the proposed measure **fails to compensate** for that gap.

### 5.2. Goal — measure — evidence mapping

| Gap | Protection objective | Candidate compensating controls | Evidence to verify |
| --- | --- | --- | --- |
| Unpatched parser library vulnerability | Untrusted inputs never yield broad system rights | Worker isolation, validation, egress deny, least privilege, disable risky branches if possible | Malformed input tests, FS/network rights, sandbox policies |
| Legacy admin app lacks MFA | Users lacking extra auth factor cannot reach admin paths | MFA-enforcing proxy + network restriction + no direct origin | Proxy-bypass tests, identity audits, session checks |
| Legacy API lacks rate limits | Curb abuse and resource degradation | Gateway & identity rate limits, backend quotas, circuit breakers | Multi-node, key-rotation, overload, and bypass tests |
| New audit mechanism not yet durable | Privileged actions retain non-bypassable required evidence | Independent audit gateway, durable queues, reconciliation, restrict features if audit fails | Sink-loss fault injection, completeness & dropped-event checks |
| Unpartitioned tenant workloads | Reduce cross-tenant access exposure | Resource authorization, low-privilege identities, DB row-level checks where appropriate | Cross-tenant and internal-path negative tests |
| Sensitive endpoint cannot be patched yet | Unexploitable over public paths | Disable endpoint or restrict solely to tiny authenticated group | Tests from Internet, internal net, admin paths, background jobs |

Table entries are **candidates to evaluate**, not claims of sufficiency for any system. For instance, network limits do not prove tenant authorization, and an audit gateway misses direct DB edits lacking matching observability.

### 5.3. Never shift a gap onto a weaker trust boundary

Moving validation from backend to frontend and calling it a "compensating control" is wrong: the frontend runs in a user-controlled domain and cannot be a trusted source for access decisions. Likewise, trusting an unprotected client-sent `X-Authenticated-User` header merely swaps one flaw for another.

A valid enforcement point requires:

- Caller identity verified from a trusted source.
- Channels/paths attackers cannot route around.
- Policy granular enough for target resources and state.
- Safe default behavior when information is missing.
- Governed audits and configuration privileges.

## 6. Designing verifiable compensating control architectures

### 6.1. Example: document processing awaiting a compatible patch

Suppose a service ingests user-uploaded files and routes them via a broker to a document conversion library. The library's patch breaks legacy formats temporarily, requiring risk reduction against parser exploits in the meantime.

```mermaid
flowchart LR
    U["User"] --> G["Gateway"]
    G --> V["Validate size / format / identity"]
    V --> Q[("Quarantine queue")]
    Q --> W["Isolated conversion worker"]
    W --> O[("Output storage")]
    W --> T["Telemetry / audit"]
    C["Control plane"] --> W
    W -. "Default-deny egress" .-> X["Internal services"]
    V -. "Never forward raw payloads to logs" .-> T
```

Compensating measures may include:

1. **Surface reduction:** accept only necessary file types and sizes; disable obsolete features or upload paths.
2. **Isolation:** run workers in hardened containers/sandboxes with restricted privileges, isolated networks/namespaces, and scoped volumes; mount zero unrelated secrets.
3. **Access scoping:** workers read only the job's input object and write only its output object; deny listing customer data.
4. **Outbound limits:** default-deny outbound networking, opening only essential dependencies; monitor blocked egress attempts.
5. **Resource caps:** bound CPU, memory, processing time, concurrency, retries, and quotas against DoS.
6. **Observability and reconciliation:** track crashes, conversion failures, denied network calls, job lag, and policy breaches.
7. **Remediation plan:** test the patch in staging, run regressions, and migrate workers by cohort before retiring the exception.

**Never claim "sandboxes block all RCE."** If kernel/runtime flaws or host permissions allow escapes, or if the worker can still read valuable secrets, risk reduction may fall short. Verify containment along real boundaries.

### 6.2. Architecture must preserve business invariants

Reducing attack surface can impact business flows. When rejecting risky formats, return clear errors and valid alternative workflows rather than silently routing failed jobs to an unmonitored legacy worker.

Similarly, when restricting egress, ensure workers access only verified-tenant objects. Placing a parser in its own sandbox while giving it **credentials to read every bucket** still enables massive leaks if exploited.

### 6.3. New dependencies also need threat modeling

When introducing a gateway, proxy, sandbox, or policy service, ask:

- Does the new control create a **single point of failure** or bypass path during outages?
- Which team owns policy edits, and are edits audited?
- Are configurations consistent across regions, replicas, and environments?
- When config caches fail, does it default to `deny`, hold safe prior policy, or `allow`?
- Does the control depend on the same identity service or network path as the broken primary control?
- Does the control's telemetry collect new personal data?

Crucially, a compensating control works only if traffic stays on **controlled paths** across normal operations, failovers, and incidents.

## 7. Analyzing effectiveness and residual risk

### 7.1. Define concrete threat scenarios

Avoid vague statements like "reduces risk from high to low." Specify testable scenarios:

| Threat scenario | Where compensating control acts | Uneliminated limits |
| --- | --- | --- |
| Attacker submits malicious file via public API | Format validation, quotas, authn, blocking risky formats | Valid-looking payload variants could still trigger parser flaws |
| Parser executes arbitrary code inside worker | Sandbox, no mounted secrets, least privilege, deny egress | Potential escape risk or disclosure of the current job's data |
| Request bypasses gateway | Network policy blocks direct-origin | Misconfigured admin/failover routes could open bypasses |
| Worker loses contact with policy service | Refuses operations outside verified scope | Risk of halting valid file processing during outages |
| Attacker attempts to disable audit/controls | RBAC, admin authentication, audits, and alerts | Compromised high-privilege accounts remain a monitored risk |

### 7.2. Qualitative risk assessment method

A transparent workflow:

1. **Before compensating controls:** record impact, exposure, exploitability, and confidence of evidence.
2. **After compensating controls:** claim reductions only for attack steps verified empirically.
3. **Residual risk:** list remaining bypasses, common failure points, conditions disabling controls, and irreducible risk.
4. **Acceptance level:** authorized risk owners decide whether to proceed, restrict scope, or halt the feature.
5. **Review triggers:** new advisories, config edits, network shifts, user-base changes, or fresh exploitation evidence.

Use an impact x likelihood matrix or an organization-approved risk methodology. **Never invent arbitrary percentages like "WAF reduces risk by 90%"** without solid measurement; false precision misleads decision-makers.

### 7.3. When measures are insufficient, change service scope

If the gap is **bypassed authorization on customer data** where the gateway lacks resource awareness and multiple entry paths exist, neither a WAF rule nor log monitoring compensates adequately. You may need to:

- Suspend the sensitive endpoint temporarily.
- Shift to manual approval workflows inside an isolated narrow-privilege zone if business allows.
- Constrain data/feature scope strictly to what active controls can verify.
- Prioritize fixing authorization logic directly before continuing.

**Service continuity never justifies permitting unauthorized data access** without formal evaluation and authorization.

## 8. Implementation lifecycle and exception governance

### 8.1. Lifecycle stages

```mermaid
stateDiagram-v2
    [*] --> GapIdentified
    GapIdentified --> Proposed: Objective and scope defined
    Proposed --> Designed: Threat model + owner
    Designed --> Tested: Primary, bypass, and fault tests passed
    Tested --> Active: Approved scoped deployment
    Active --> Reviewed: Monitoring and periodic evaluation
    Reviewed --> Active: Still needed, effective, validly renewed
    Reviewed --> Retired: Primary control restored and verified
    Active --> Paused: Failure detected / risk exceeds threshold
    Paused --> Designed: Fixed and re-tested
    Retired --> [*]
```

A compensating control reaches `Active` only after technical criteria pass and an authorized owner accepts residual risk. Merging a config change does not prove a control works in production.

### 8.2. Minimum exception record

| Field | Required content |
| --- | --- |
| `exception_id` | Tracking ID linked to change/ticket/ADR |
| `primary_control_gap` | Missing primary control; reason immediate fix is blocked |
| `security_objective` | Invariant, assets, and threats to protect |
| `scope` | Services, endpoints, environments, tenants, data, duration |
| `compensating_controls` | Enforcement points, configurations, and owners per layer |
| `verification_evidence` | Tests, review results, logs/metrics, deployment links |
| `residual_risk` | Remaining risks, assumptions, confidence level |
| `risk_owner` / `approver` | Accountable owner and approving authority |
| `expires_at` / `review_at` | Expiration date and review cadence |
| `remediation_plan` | Root-fix steps, milestones, retirement conditions |
| `rollback_and_incident_plan` | Response if compensating controls fail |

Keep scopes tight: an exception for one endpoint in one environment never extends system-wide. **Renewing exceptions** requires re-checking evidence and risk, never rubber-stamping dates automatically.

### 8.3. Separate engineering execution from risk acceptance

Service owners implement changes and prove controls operate; security reviewers evaluate risk reduction; authorized risk owners decide whether residual risk is acceptable. Exact governance varies by organization.

Toggling a feature flag does not grant **authority to accept risk on behalf of customers' data**. Never mistake technical code approval for formal risk-exception sign-off.

## 9. Fail-safe: designing for failures in compensating controls or dependencies

Compensating controls often become **load-bearing links in the security path**. If they stop functioning, the system can snap back to its exposed pre-control state.

### 9.1. Policies when controls lose decision ability

| Scenario | Reference handling | Avoid |
| --- | --- | --- |
| Policy gateway cannot read identity | Deny sensitive operations or use tested restricted mode | Setting `allow=true` "to protect uptime" |
| Sandbox/worker fails to launch under security profile | Hold jobs in queue, alert, and monitor | Running broad-privilege workers on hosts |
| Outbound network policy fails to apply | Block paths needing isolation until restored | Opening worker outbound Internet access |
| Mandatory telemetry/audit fails | Follow pre-designed audit/fail-safe policy and alert | Silently claiming audits are complete |
| WAF rule triggers massive false positives | Halt rollout and fall back to verified safe posture | Disabling all blocks and exposing risky endpoints |
| Patch status or threat landscape shifts | Re-assess mitigations and priority | Coasting to expiration date regardless of risk |

Apply **fail closed** proportionally. When the document-processor policy fails, pause **file conversion** rather than disabling unrelated account features.

### 9.2. Configuration is a security asset

An admin who can disable gateway rules, alter namespace policies, or re-enable bypass routes can neutralize every compensating control. Therefore:

- Enforce **least privilege** on control edits; separate read and write rights.
- Require reviews, versioning, audits, and recovery for config changes.
- Default configurations safely when missing or malformed.
- Detect **configuration drift** across regions, environments, and replicas.
- Prevent clients from passing headers/flags that disable controls.

## 10. Observability: proving compensating controls remain active

You cannot govern exceptions over weeks or months solely on initial sign-off docs. Emit signals proving **controls stay enforced and effective within approved scope**.

### 10.1. Operational metrics

| Indicator | Meaning | Proper interpretation |
| --- | --- | --- |
| `control_enforced_requests_total{decision}` | Allow/deny counts at enforcement point | Never put raw user IDs or tokens into metric labels |
| `bypass_probe_failures_total` | Synthetic bypass probes failing checks | Passing one probe does not prove every route is safe |
| `policy_config_revision` | Active policy version per environment | Catches config drift or incomplete rollouts |
| `sandbox_denied_operations_total` | Blocked filesystem/network attempts | Spikes indicate attacks or misconfigurations to investigate |
| `temporary_exception_age_days` | Approaching or overdue exceptions | Requires owners and review calendars |
| `security_audit_delivery_lag_seconds` | Delivery lag to audit store | Missing data must be treated as an investigation state |
| `denial_false_positive_rate` | Impact on valid users | Balance against risk of loosening policies too far |
| `primary_remediation_progress` | Progress toward root fix | Never let compensating controls replace remediation plans |

Telemetry introduces privacy risks too: never log credentials, sensitive payloads, or file contents "to prove the WAF blocked it." Store decision reason codes, canonicalized route templates, safe operation IDs, and minimal investigative metadata.

### 10.2. Owned, actionable alerts

Example:

> **Compensating control inactive on document-processing worker**  
> Select replicas lack the required revision of the outbound-deny policy. Pause new job intake on affected replicas, inspect enforcement status, and reconcile cluster config. Owner: Platform/Security per runbook.

Alerts should name **the control, scope, timestamp, impact, and first response step**. Never alert solely when attack volume spikes; detect silent loss of controls even at zero traffic.

## 11. Testing effectiveness, bypasses, and failure states

### 11.1. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Valid request traverses controlled gateway/worker | Required functionality works; policy enforced |
| Policy-blocked input | Rejected at intended point; zero side effects |
| Direct call to origin/internal port bypassing gateway | Sensitive resources unreachable without enforcement |
| Broker message carries forged metadata | Consumer distrusts self-declared identity or scope |
| Worker lacks required security profile | Refuses jobs under broad privilege state |
| Policy service timeout / DNS failure | Never flips arbitrarily to `allow` |
| Replica scaling or regional failover | New replicas/regions preserve identical invariants |
| Workload role/credential changes | Zero excess privileges or lingering obsolete secrets |
| Encoded/malformed/anomalous path variants | Filters do not rely solely on brittle literal strings |
| Cross-tenant access attempts | Zero reads/writes out of scope, including batch paths |
| Audit collector outage or full queue | Data-missing alert fires; fail-safe policy executes |
| Unauthorized feature flag disables compensating control | Denied, audited, and alerted |
| Cutover to primary patch | Regression tests PASS; primary control active before retiring exception |
| Retiring compensating controls afterward | Leaves zero reopened bypasses or leftover privileges |

### 11.2. Test both happy and failure paths

When testing worker isolation, do not check only "clean file converts fine." Test:

1. Worker crashes mid-job; retries never run unsandboxed.
2. Queues deliver duplicate messages; zero unintended business side effects occur.
3. A container misses namespace/network policies; drift detection flags it.
4. User switches tenant/role; worker never uses stale references to access unauthorized objects.
5. Oversized file arrives; rejected early without logging raw contents.
6. Emergency updates occur; rollbacks never silently drop protective layers.

Run **fault injection** strictly inside authorized environments with synthetic data, sparing real users.

### 11.3. What evidence qualifies a compensating control as "passing"?

- **Deployment evidence:** config revisions, artifact digests, enforcement points, production scope.
- **Policy tests:** allow/deny, tenant isolation, direct-origin, and async path tests.
- **Failure tests:** policy outages, worker crashes, network partitions, and failovers.
- **Observability:** effectiveness metrics/audits, drift/missing-data alerts, restricted query access.
- **Operational evidence:** owners, runbooks, review schedules, alert response drills.
- **Risk evidence:** unblocked residual paths and rationale for temporary acceptance.

A "100% healthy" dashboard screenshot never replaces negative tests and config proof along live execution paths.

## 12. Practical scenario: legacy admin portal unable to enable MFA yet

### 12.1. Context

A legacy admin portal lets operations staff update promotional policies. The app supports only username/password and cannot add MFA this quarter. The team proposes putting it behind a VPN, keeping legacy sessions, and marking "MFA required" as satisfied.

Preliminary review: admin accounts can edit product data; the portal was previously reachable on a public domain; several cron jobs and vendors call admin APIs. No complete inventory exists for direct origins, sessions, and credentials.

### 12.2. Tasks

1. Write a security invariant for administrative access.
2. Identify at least three paths that could bypass the VPN.
3. Propose a bounded combination of compensating controls with clear objectives.
4. Define fail-safe scenarios, metrics, and negative tests.
5. Draft exit criteria for migrating systems or enabling full MFA.

### 12.3. Reference solution approach

**Invariant:** only humans or workloads strongly authenticated per policy with matching privileges may perform administrative actions; all production entry paths are mediated, state changes are audited, and access is revocable.

**Bypass paths:** legacy domain/direct origin; cron/partner API calls bypassing the proxy; debug ports; VPN access using stolen legacy sessions; failover configurations exposing secondary listeners.

**Candidate compensating controls:** MFA/step-up identity-aware reverse proxy for human interactive flows; network block on direct origins; tight per-action policies; separate service accounts from human accounts; IP/network restrictions on legacy backend; tight session TTLs; policy-change audits and anomalous-access alerts. For crons and partners, implement dedicated workload identities and scoped APIs or pause unguarded paths.

**Limits:** proxy-level MFA neither fixes weak backend session authorization nor stops all account takeovers nor guards bypass routes. If direct origins cannot be closed or privileged actions cannot be accurately authenticated, evaluate pausing features or restricting operations.

**Tests:** calling from outside VPN and against direct origin; forging identity headers; reusing old sessions bypassing the proxy; unauthorized operations; IdP outages; failovers; congested audit pipelines; revoking an account with an active session.

**Exit criteria:** primary MFA/authorization deployed and verified across all human paths; service identities separated; direct origins closed; exception retired; surplus compatibility roles/secrets/routes revoked and re-tested post-removal.

### 12.4. Self-practice question

Suppose during a week of testing, logs show zero unauthorized access and the WAF blocked several suspicious requests. The team asks to lower residual risk to "low" and extend the exception for one year. What evidence must you demand?

**Hint:** verify log coverage, direct origins, enforcement fidelity, failure states, backend privileges, batch paths, and untested vectors. "Zero observed attacks" does not prove zero attack paths; renewal windows depend on current risk and remediation progress, not zero alert counts.

## 13. Architecture Decision Record (ADR) template and retirement conditions

### 13.1. Sample record

```text
Title: Temporary compensating controls for legacy document parser
Owner: Document Platform
Primary gap: Unable to deploy patched parser safely in current release.
Security objective: Untrusted inputs must never reach secrets or internal networks.
Scope: Document conversion worker, production, listed file formats only.
Controls:
  - Isolated worker identity with per-job object read/write permissions
  - Default-deny network egress, opening only required dependencies
  - Format, size, job-count, and processing-time limits
  - Alerts on sandbox policy drift and anomalous behavior
Verification: Negative tests, failover, egress tests, telemetry checks.
Residual risk: Parser remains buggy; escape risk not fully eliminated.
Risk owner / approver: Per organizational risk-approval authority.
Review date / expiry: Concrete date per approved plan.
Remediation: Upgrade library, run business regressions, cut over to fix.
Stop condition: Loss of sandbox/egress policy or active unmitigated exploit.
Retirement: Patch live in production; regression and security tests pass;
            exception revoked and temporary configs cleaned up.
```

This template illustrates structure only. Real projects must fill in **exact dates, versions, scopes, approvers, and evidence**—never leave slogans.

### 13.2. When can it be retired?

Once the primary control is restored or formally replaced:

1. Prove the fix or replacement is live across **all in-scope artifacts and workloads**.
2. Test invariants across both valid flows and previously identified attack paths.
3. Observe a sufficient operational window covering batches, failovers, and edge branches.
4. Confirm no remaining exceptions or clients still depend on unowned compensating paths.
5. Decide which layers to **retain as defense in depth** and which temporary layers to remove to shrink attack surface.
6. Revoke temporary rules, credentials, routes, admin rights, or compatibility flags, and re-test post-change.
7. Close the exception record with evidence and hand ownership to standard security policy.

Do not strip every defense after patching: useful independent segmentation can stay. Equally, never leave **temporary broad rules or emergency credentials** lying around unowned.

## 14. Common mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Labeling any safeguard a "compensating control" | Obscures which gap it offsets | Document primary gap, threat path, and invariant |
| Using a WAF to claim authorization flaws are fixed | WAFs lack resource/tenant state awareness | Fix authorization at authoritative points; narrow scope meanwhile |
| Adding only logs and alerts | Detects post-breach without blocking side effects | Pair preventive/containment layers with incident response |
| Reducing privileges only on paper | Processes retain broad secrets and network paths | Test effective permissions and egress |
| Deploying a gateway while leaving direct origin open | Attackers skip enforcement completely | Close bypass routes and test from multiple origins |
| Testing only valid requests | Leaves unauthorized paths unproven | Add negative tests, fault injection, and cross-tenant checks |
| Failing to `allow all` when controls break | Re-opens the original vulnerability under stress | Design scoped fail-safe and safe degraded modes |
| Failing to govern configs as security assets | Feature flags/policies get altered or drift | Enforce least privilege, audits, versioning, drift detection |
| Omitting expiration dates | Compensating controls calcify into permanent security debt | Enforce owners, review dates, expirations, remediation plans |
| Closing tickets on config deploy alone | Fails to prove runtime enforcement | Tie evidence to revisions/digests and negative tests |
| Using backups to compensate for exfiltration | Backups cannot delete stolen copies | Enforce confidentiality along actual data paths |
| Lowering risk rating simply due to zero alerts | Telemetry may be blind or probes absent | Check coverage, audit freshness, and threat models |
| Removing all protective layers post-patch | Loses valuable defense in depth | Review layers individually; revoke temporary grants, keep useful ones |

## 15. Compensating control design and operations checklist

- [ ] **Primary control gap**, reason immediate remediation is blocked, and accountable owner are documented.
- [ ] Security invariants and target attack paths for risk reduction are modeled.
- [ ] Exception scope is strictly bounded by service, resource, client, environment, data, and duration.
- [ ] Controls are selected to interrupt specific threat paths, not merely because they are easy to enable.
- [ ] Preventive, detective, containment, and recovery controls are distinguished without conflating them.
- [ ] Coverage verified across all entry points, async boundaries, direct origins, failovers, and admin paths.
- [ ] Client headers, feature flags, and external data are never trusted for authn/authz.
- [ ] Least privilege applied across workloads, proxies, secrets, storage, and control-editing staff.
- [ ] Safe defaults defined when policies, configs, sandboxes, or audits fail.
- [ ] Positive, negative, cross-tenant, bypass, race, and fault-injection tests implemented.
- [ ] Telemetry protected from recording secrets or sensitive payloads in logs/alerts.
- [ ] Effectiveness metrics, drift detection, stop conditions, and incident runbooks exist.
- [ ] **Residual risk**, assumptions, evidence, and uncovered threats are explicitly recorded.
- [ ] Owner, risk approver, review date, expiration date, and renewal criteria are assigned.
- [ ] Root remediation plan includes milestones and verification criteria.
- [ ] Retirement plan specifies which layers remain as defense in depth vs. temporary layers to strip.
- [ ] Post-change/post-retirement tests verify removal and revocation of surplus privileges/credentials.

## Conclusion

A **compensating control** is neither permission to ignore security requirements nor another name for a proper fix. It is a bounded architectural decision: **knowing what is missing, where risk travels, which attack paths the measure interrupts, what risk remains, who owns it, and when the exception ends**. When placed at proper trust boundaries, enforced with least privilege, defaulted safely, backed by defense in depth, and tested under failure conditions, compensating controls preserve protection during transitions. Their true value rests on empirical risk reduction and root remediation plans—never on the sheer count of enabled rules or tools.
