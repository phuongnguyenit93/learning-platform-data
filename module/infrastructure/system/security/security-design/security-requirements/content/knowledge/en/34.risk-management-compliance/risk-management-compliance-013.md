# Exceptions and compensating controls in security requirements specification

## 1. The problem to solve

A development team must keep a legacy system running for 45 days before replacement. The system does not yet support the authentication mechanism mandated by standard architecture. Shutting it down immediately could disrupt operations, yet operating on a promise to "fix later" leaves the organization blind to what risk it accepts.

Exceptions and compensating controls address this rigorously: identifying what remains unmet, bounding scope, designing substitute protection, verifying effectiveness, and routing decisions to proper authority.

In the Risk management and compliance chapter of the Security Requirements module, the focus is turning exceptions into **records with requirements, evidence, responsibilities, and exit conditions**. An approved ticket or added tool alone does not prove information security objectives are met.

After this lesson, learners can:

- Distinguish exceptions, risk acceptance, compensating controls, and non-applicable requirements.
- Write exception records with scope, duration, and verification criteria.
- Evaluate substitute measures against threat scenarios and required protection levels.
- Link decisions to architecture, testing, monitoring, and remediation plans.
- Track expiration, renewal, revocation, and evidence-based closure.

Identifiers, thresholds, and durations in this lesson are examples for a hypothetical organization. Real workflows must follow applicable policies, contracts, and obligations; never treat these examples as sufficient conditions for compliance certification.

## 2. Distinguishing concepts

### 2.1. Exception: controlled deviation

In this lesson, an exception is a decision allowing a defined scope to deviate from a standard requirement or implementation approach under explicitly documented conditions. The illustrative governance model requires exceptions to be time-bound and re-evaluated when conditions shift.

An exception must answer:

1. Which requirement or control remains unmet?
2. Which assets, users, data, and access paths fall in scope?
3. Why can the standard approach not be deployed yet?
4. What measures reduce risk during the exception period?
5. What is the residual risk and who holds authority to accept it?
6. When does the exception expire and what happens then?

An existing technical limitation is an input fact. It becomes an approved exception only after completing the authorized workflow.

### 2.2. Compensating control: substitute safeguard

Under NIST terminology, a compensating security control is a management, operational, or technical measure used in lieu of a recommended baseline control to provide equivalent or comparable protection. Applying this concept requires preserving the context of the baseline and requirement under review. [Source: NIST Glossary — Compensating Security Control](https://csrc.nist.gov/glossary/term/compensating_security_control).

The key phrase is **compensating for the missing protective capability**. Show which attack path the measure blocks, which harm it reduces, and how it is verified. "Enable extra logging" aids investigation, yet rarely substitutes automatically for blocking unauthorized access.

Compensating controls can be a combination of measures. They need not be short-term only: a long-term alternative can be adopted through proper baseline tailoring workflows. When tied to a temporary exception, however, validity conditions must be managed alongside the exception record.

### 2.3. Related concepts

| Concept | Question it answers | What must not be auto-inferred |
| --- | --- | --- |
| Exception | Is deviating from standard permitted in this scope and condition? | Protection objective was met |
| Risk acceptance | Who accepts remaining residual risk, and on what basis? | Original requirement was implemented |
| Compensating control | Which mechanism substitutes for the missing protection? | Naming a tool alone suffices |
| Alternative implementation | Does a different approach satisfy the requirement itself? | Exception always needed if requirement specifies outcome only |
| Not applicable | What rationale shows the requirement does not apply? | Hard to implement means not applicable |
| Remediation plan | What fixes the gap and when does it finish? | Future plans count as current protection evidence |

For instance, if a requirement states only "all admin access must authenticate via MFA," an access gateway meeting criteria may be a valid implementation. If the requirement mandates "app integrates directly with the IdP," putting MFA on a gateway does not literally satisfy that implementation clause. Record the deviation or revise the requirement via proper authority.

## 3. Starting from requirements and threat models

Before proposing substitutes, separate three layers:

- **Objective:** prevent someone with only a leaked password from performing admin actions.
- **Security requirement:** all in-scope interactive admin access must satisfy approved MFA policy and trace to an individual identity.
- **Standard implementation:** application integrates directly with the organizational identity provider.

Separating them reveals whether a proposal changes only implementation or lowers protection too. If the requirement locks auth method, enforcement point, or resistance to a specific attack, evaluations must uphold all those conditions.

Threat models must specify actors, capabilities, assets, access paths, and consequences. In the example above, evaluate at least leaked passwords, gateway bypasses, session hijacking, over-privileged backend accounts, and shared accounts destroying accountability.

Proposing "put it behind VPN" solves only part of reachability. It does not prove users hold right permissions, sessions revoke properly, or individual accountability holds on the target app.

## 4. When can exceptions be considered?

A reviewable request presents concrete reasons: verified technical constraints, current product limits, business availability conflicts, or required migration windows. Rationale needs evidence and weighed alternatives.

Deadlines or cost explain why the team requests an exception, yet never prove the substitute protects adequately. Compare delaying release, narrowing features, cutting data scope, or shutting down risky access paths too.

NIST SP 800-53B requires documenting why baseline controls cannot be implemented, how compensating controls satisfy requirements, and assessing related risk. Guidance notes multiple controls may be needed for equivalent or comparable protection. This serves as reference for package design, not a universal compliance waiver. [Source: NIST SP 800-53B, Selecting Compensating Controls](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53B.pdf).

Before permitting operation under an exception, confirm:

1. Does the governing mechanism permit adjusting this requirement?
2. Does the approver hold authority over the right risk scope?
3. Are compensating controls implemented and verified, or merely planned?
4. Is unaddressed residual risk fully presented?
5. Are owners assigned to operate, monitor, and execute the exit plan?

Internal decisions never waive mandatory obligations from laws, contracts, or external assessment frameworks. When an obligation sets conditions for substitutes, follow that mechanism and have the right accountable owner confirm grounds.

## 5. Evaluating compensating controls with verifiable arguments

### 5.1. Comparing by protective capability

A useful evaluation compares the baseline control and proposed option against the same threat scenario:

| Evaluation dimension | Question |
| --- | --- |
| Objective | Does it protect the same assets and security properties? |
| Scope | Does it cover every endpoint, account, and background flow in exception scope? |
| Timing | Does it prevent the action beforehand or merely detect afterward? |
| Strength | Does it meet required auth, privilege, and tamper-resistance traits? |
| Bypassability | Can network paths, APIs, stale sessions, or other accounts go around it? |
| Dependencies | What happens if IdP, network, logs, or on-call staff fail? |
| Independence | Can one misconfig or the same admin privilege disable every layer? |
| Operations | Who maintains, checks changes, and responds within committed bounds? |
| Evidence | Are repeatable checks and concrete pass criteria available? |
| New risk | Does the option introduce central failure points, data leaks, or new privileges? |

Not every criterion needs a numeric score. For mandatory conditions like "no direct backend access," a single unaddressed bypass path suffices to reject equivalent-protection claims.

### 5.2. Prevention, detection, and recovery serve different roles

Suppose an operation can export all data in 20 seconds while log review runs daily. Detection a day later barely compensates for lacking controls blocking unauthorized exports.

Detective measures can contribute when detection and response speeds fit attack timelines and damage-limiting mechanisms exist. Argue across the entire detect, confirm, respond, and recover chain; alert volume does not represent protection level.

Likewise, backups support restoring availability or integrity. They never recover confidentiality once data has been copied outside.

### 5.3. Argument template for a measure

~~~text
Gap:
  Legacy application does not yet integrate directly with the IdP per architecture standard.

Threat scenario:
  Someone holding an app password accesses admin functions bypassing MFA.

Proposed measure:
  Force access through an MFA-enforcing gateway; block direct paths;
  preserve individual identities; bound and revoke sessions per policy.

Required evidence:
  Bypass testing from relevant network zones;
  end-to-end tests of auth, permissions, revocation, and audit trails.

Conclusion limits:
  Applies only to defined app, endpoints, accounts, and config.
  Does not count as sufficient for other paths or unverified properties.

Residual risk:
  Depends on the access gateway, network policies, and identity integrity.
~~~

An approval signature never substitutes for these checks. If evidence falls short of proving equivalent protection, records must state accurately it is a partial mitigation alongside uncompensated risk.

## 6. Specifying exception records

Records must be clear enough for someone outside initial discussions to understand and re-evaluate.

| Field | Content to record |
| --- | --- |
| ID and version | Exception ID, revision, decision history |
| Original requirement | ID, version, text, and unmet criteria |
| Requirement source | Internal policy, business goal, contract, or related obligation |
| Scope | Assets, environments, endpoints, users, data; out-of-scope parts |
| Rationale | Evidenced constraints and alternatives weighed |
| Threat analysis | Attack paths, actors, consequences, assumptions |
| Compensating measures | Configs, procedures, components, per-measure owners |
| Protection argument | Replaced capability, validity conditions, remaining gaps |
| Verification | Test cases, results, timestamp, config version, assessor |
| Residual risk | Exposure, harm, uncertainty, acceptance rationale |
| Validity conditions | Pre-activation mandatory evidence, operating bounds, revocation triggers |
| Duration | Start date, expiration date, review cadence, renewal rules |
| Exit plan | Executors, migration milestones, closure criteria, fallback if delayed |
| Approvals | Risk owner, authorized official, related confirmations |
| Traceability | Links to requirements, architecture, tickets, evidence, decisions |

Never write just "applies to legacy system." Maintain a versioned list or reference. Adding one server, tenant org, or export feature can alter risk and demands re-review before expansion.

### Separating three states

Track separately:

- **Original requirement status:** met, unmet, or insufficient evidence.
- **Exception status:** proposed, approved, active, expired, or revoked.
- **Compensating control status:** unimplemented, verified, degraded, or insufficient evidence.

That way, "active exception" never gets misread as "original requirement fully satisfied." A conditionally approved option also must not activate before pre-operation tests pass.

## 7. Scenario: legacy app lacking centralized authentication

### 7.1. Context and gaps

An organization runs a legacy warehouse admin app. It has individual accounts and logs actors, yet cannot integrate with the central identity provider. The team plans replacing it in 45 days.

Related requirements:

| ID | Hypothetical text |
| --- | --- |
| SEC-AUTH-01 | Interactive admin sessions must pass MFA per organizational policy |
| SEC-AUTHZ-02 | Users execute actions only within granted permissions |
| SEC-AUDIT-03 | Admin actions must trace to individual identity |
| SEC-ARCH-04 | Admin apps integrate directly with the approved IdP |

Known gap: SEC-ARCH-04 is unimplemented. Current state also lacks enough evidence to conclude SEC-AUTH-01 is met. Records must not lump both into "app has a security exception."

Assume internal governance allows considering an exception for SEC-ARCH-04; changing integration cannot drop MFA, authorization, and individual traceability goals.

### 7.2. Proposed approach

- Place admin access behind a gateway enforcing approved MFA policy.
- Block direct app access from all unpermitted zones; review admin routes, APIs, and dependent ports.
- Keep individual app accounts mapped controllably to gateway users and maintain privilege limits.
- Bind session life cycles and revoke access per requirements; block legacy logins from creating unprotected usage paths.
- Collect end-to-end evidence, monitor config changes, and define responses when controls degrade.
- Maintain app replacement plan, owners, and exception exit criteria.

~~~mermaid
flowchart LR
    U["Administrator"] --> G["MFA-enforcing access gateway"]
    I["IdP and policy"] --> G
    G --> N["Controlled connection path"]
    N --> L["Legacy app with individual accounts"]
    X["Direct access path"] --> B["Blocked within defined scope"]
    G --> E["Session and identity evidence"]
    L --> E
~~~

The diagram expresses design intent. Config evidence and tests prove whether live paths match it.

If the gateway authenticates person A yet lets them use a shared admin account on the app, individual accountability and privilege-limiting goals degrade. Never call this full compensation merely because MFA appeared.

### 7.3. Pre-activation verification criteria

Criteria below are an illustrative verification contract requiring detailing to actual architecture.

| Test | Pass condition |
| --- | --- |
| Valid access | Right permissions and MFA-compliant session perform granted actions |
| Missing MFA condition | Cannot establish usable admin session on app |
| Direct access | Paths from relevant network zones cannot bypass gateway |
| Secondary endpoints/ports | No in-scope admin path sits uncovered by policy |
| Low privilege | Lower-privileged accounts cannot invoke higher admin functions |
| Identity mapping | App actions bind to right gateway person; no swapping or unauthorized sharing |
| Revocation | Post-revocation, gateway access and in-scope app sessions disable within required deadline |
| Dependency failure | IdP or gateway faults never open policy-bypass access |
| Evidence | Synthetic events correlate gateway sessions with app actions |
| Service recovery | Admin paths recover while keeping auth, permissions, and mandatory logging |

In the example, suppose organizational revocation limit is 5 minutes max. Tests must specify start marker, session types, observation duration, and post-revocation app state. Locking the IdP account fails if old app sessions stay usable.

If emergency access exists, specify and assess it separately: eligible users, when usable, auth conditions, privilege limits, monitoring, and termination. Never let a "break-glass" line defeat non-bypass arguments.

### 7.4. Forming conclusions

Post-verification, records may state:

- SEC-ARCH-04 remains unimplemented in standard form; exception EX-017 permits defined scope to use the alternate approach until approved expiration.
- SEC-AUTH-01, SEC-AUTHZ-02, and SEC-AUDIT-03 are assessed separately via evidence on the exact deployed version.
- Results hold only while gateway config, network paths, identity mapping, and revocation keep tested assumptions.
- Residual risks include central gateway dependency and config changes opening new paths; records specify monitoring and owners.
- If identity integrity or required session revocation fails, fix the approach, shrink features, or present exact unmet parts for authorized decisions.

Qualitative scales can compare pre/post risk, provided likelihood and impact rationales are recorded. Never assign "low" merely for stacking layers; never add or multiply ordinal numbers and treat outputs as exact probabilities.

## 8. Applying across five security requirement groups

| Group | Illustrative gap | Compensating direction to assess | Limits to clarify |
| --- | --- | --- | --- |
| Authentication | App lacks direct IdP integration | MFA-enforcing gateway, control all access paths, session life cycle | Any bypass path or unrevocable session leaves goal unassured |
| Authorization | No support for two-role split in one op | Split business steps, least privilege, independent approval prior to effect | Reviewing logs post-op does not equal blocking single-user completion |
| Data | Legacy component lacks standard encryption | Examine other protection layers plus access controls, keys, data locations | Disk encryption does not block privileged processes or users |
| Logging | Cannot log full admin actions | Correlate app logs with access-layer or data-layer evidence | Gateway logs do not prove internal actions lacking correlation |
| Recovery | No automated failover within switch window | Copies, standby environments, recovery runbooks, drills | Suitable only if proving required RTO, RPO, and integrity |

These rows are analysis starting points, not pre-approved patterns. Return to the property needing protection: confidentiality, integrity, availability, authenticity, or accountability.

For example, replacing permission separation with "two people share one admin password" hurts accountability. A "four-eyes" measure works only when executors cannot bypass independent approval and evidence shows it.

## 9. Review workflow and duty assignments

An illustrative workflow includes these steps:

1. **Proposal:** owning team states unmet requirement, reason, scope, and fix plan.
2. **Applicability check:** confirm requirement source and whether exceptions or alternative implementations are permitted.
3. **Technical evaluation:** inspect threat model, architecture, compensating plan, and test cases.
4. **Implement and verify:** collect evidence for mandatory pre-operation conditions.
5. **Decision:** authorized official approves, rejects, or requests more info; locks conditions and duration.
6. **Activation:** confirm all preconditions pass and communicate operational duties in scope.
7. **Monitor and close:** track effectiveness, review changes, handle expiration, close with evidence.

Organizations may grant pre-implementation conditional approval. That state must state clearly the system cannot operate under the exception until preconditions pass.

| Role | Primary responsibility |
| --- | --- |
| Proposer / development team | Supplies gaps, constraints, and remediation plan |
| Control owner | Implements, operates, and maintains measure effectiveness |
| Security assessor | Reviews arguments, evidence, and conclusion limits |
| Risk owner | Understands business consequences; accountable for managed risk |
| Authorizing approver | Decides within delegated limits and scope |
| Obligation owner | Reviews contract, legal, or assessment-framework conditions when relevant |
| Operations / on-call team | Monitors validity conditions, responds, and escalates |

Role names and duty splits vary by organization. Preserve the rule that proposers never auto-grant themselves authority to accept all harm; technical reviews never replace business decision authority or mandatory obligations.

Bind all evidence and decisions to record versions. If configs changed post-test, decide whether old results hold or demand re-verification.

## 10. Monitoring during an exception

For EX-017, monitoring plans track the exact conditions keeping the approach valid:

- Do direct access paths stay blocked?
- Does MFA policy apply across all in-scope accounts and sessions?
- Have shared accounts, expanded privileges, or new endpoints appeared?
- Do revocation and identity reconciliation still operate?
- Is evidence fresh and full-scope?
- Is the app-replacement milestone still viable?

Example operational rules:

~~~text
Exception: EX-017
Scope: list of apps, endpoints, and accounts in versioned appendix
Duration: 45 days maximum from activation per approval decision
Review: weekly and immediately upon changes affecting validity conditions

Action triggers:
  - Access path bypassing gateway detected
  - MFA policy or identity mapping stops holding
  - Revocation test fails
  - Monitoring evidence expires or key source drops data
  - Assets or features expand outside approved scope

Pre-decided rules:
  Who gets notified, who restricts features, business-continuity measures,
  exception revocation conditions, and who permits resuming operation.
~~~

Failed controls and lost observability are distinct situations. When a monitoring source stops reporting, evidence status is inconclusive; never assume measures still pass.

Rules for missing evidence must follow impact. You might restrict sensitive features, invoke prepared substitutes, or escalate within approved bounds. Never wait until an incident hits to decide operating conditions.

### When tools have alert-suppression features

When using scanner or pipeline suppressions/waivers, configs must reference exception ID, exact finding type, exact asset, expiration, and approver. Keep original observed results in records.

Disabling an entire rule across a repository or environment for one narrow exception hides fresh violations. Check suppression expiration mechanics too; document expiration does not guarantee tools re-enabled checks.

## 11. Expiration, renewal, and revocation

### Expiration

Expiration dates trigger executing a prepared decision, not just reminder emails. Before expiry, confirm whether remediation finished and what operating conditions follow.

Options include cutting over to the new system, disabling risky features, or executing another approved measure. If restricting operations heavily impacts availability, prepare and test transition steps beforehand.

### Renewal

Renewal is a fresh decision resting on current facts. Records must update:

- Why the old plan missed completion and what changed?
- Does scope still match the prior decision?
- Were compensating measures recently verified?
- Did threats, weaknesses, consequences, or applicable obligations shift?
- Is the new deadline grounded, with accountable owners and viable checkpoints?

Never auto-renew because approvers went silent or an earlier exception was approved. If the system ran past expiration, record that unapproved gap accurately; backdated sign-offs do not prove prior control.

### Early revocation

Consider revoking an exception when protective conditions fail, risk exceeds tolerance, missing/false info emerges, or changes invalidate old records.

If incident indicators appear, switch to incident response and coordinate exception decisions immediately. Do not wait for scheduled reviews.

## 12. Closing exceptions with evidence

Exceptions end in several ways: implementing the standard control, replacing or retiring the system, removing affected features, or folding alternatives into baselines via formal tailoring.

Closure criteria must match how it ends. For EX-017, if the new app integrates directly with the IdP, prove:

1. In-scope traffic and accounts migrated to the new app.
2. Auth, authorization, and traceability requirements pass on the new deployment.
3. Legacy app admin paths are removed or handled per retirement decisions.
4. Remaining accounts, permissions, secrets, and data are handled per requirements.
5. Inventories, architecture, test cases, suppressions, and risk records are updated.

A merged pull request or newly provisioned server does not prove these on its own.

If adopting a permanent alternative, establish matching approved requirements and baselines. Never close records by deleting original requirements without logging rationale and change decisions.

## 13. Traceability and exception-governance quality assessment

Traceability chains should preserve:

~~~text
Requirement and version
  -> gap
  -> threat scenario / risk
  -> exception and scope
  -> compensating measures
  -> test cases / evidence
  -> authorized decision
  -> monitoring, renewal, or revocation
  -> closure evidence and requirement updates
~~~

Useful metrics include active exceptions by risk level, overdue exceptions, exceptions lacking fresh evidence, renewal counts, impacted critical assets, and remediation plan health.

Never judge quality solely by falling exception counts. Counts drop from good fixes, overly broad merging, or failing to register gaps. Cross-check against test findings and architectural changes.

Likewise, multiple exceptions leaning on one access gateway concentrate risk. Approving each record individually does not prove the organization can withstand that gateway failing across the whole scope.

## 14. Specification practice exercise

For a system unable to deploy standard controls yet, draft an exception package containing:

1. One versioned original requirement, gap, and evidenced rationale.
2. Scope reconcilable to concrete assets and access paths.
3. One threat scenario with harm needing protection.
4. Compensating plan, limits, and dependencies per measure.
5. Tests for allowed, forbidden, bypass, and failure modes.
6. Residual risk, authorizing official, and pre-activation conditions.
7. Duration, re-assessment triggers, loss-of-validity handling, and exit plan.

Next, evaluate three changes: adding an endpoint, monitoring source outage, and a two-week fix delay. Strong records identify which change exceeds prior decisions, which evidence needs refreshing, and who decides next steps.

Exceptions add value when gaps stay visible and owned. Compensating controls add value when substitute protections are specified and verified. Combining both properly upholds security objectives under real deployment constraints while keeping residual risk and final resolution deadlines clear.
