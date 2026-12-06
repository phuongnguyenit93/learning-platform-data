# Testing Tool Accessibility When Primary Systems Are Disrupted

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario:** At 02:05, users cannot log into the e-commerce platform. Simultaneously, the staff single sign-on (SSO) system fails, blocking on-call engineers from opening dashboards, the incident management tool, runbook pages, and cloud consoles. Pagers still send alerts, yet links inside every alert point to an SSO login screen. Responders know the recovery procedure, but cannot pull facts or reach an approved control path. The team faces a **dual outage**: the product is disrupted and the tools needed to fix it are also unavailable.

Therefore, during **response preparation**, asking "do we have dashboards and runbooks?" is not enough. You must prove: **when primary systems or dependencies fail, can on-call responders still communicate, view trustworthy evidence, obtain valid permissions, execute safe mitigations, and record their actions?**

This lesson belongs to **DEVOPS_INCIDENT_MANAGEMENT**: this testing ensures timely detection and triage, Incident Command organization, investigation, mitigation, recovery verification, emergency communication, and evidence for blameless postmortems. The focus here is **testing tool accessibility and usability under degraded conditions**, not just provisioning an emergency account or buying another backup tool.

**Learning outcomes:** After this lesson, learners will be able to:

1. Distinguish tools that are **openable**, **authenticable**, **authorized**, **displaying trustworthy data**, and **able to complete response tasks**.
2. Map dependencies of the operational toolset, identifying **common-mode failure points** shared with the product needing recovery.
3. Define minimum tasks that must remain possible when losing SSO, DNS, VPN, a region, chat, telemetry, IAM/PAM, or the control plane.
4. Design test cases with entry preconditions, verification steps, pass/fail criteria, evidence, and safe stop conditions.
5. Drill failing over to backup channels/tools while maintaining Incident Command, timelines, and access controls.
6. Verify recovery of both tools and user journeys, confirm special privilege revocation, and reconcile post-incident records.
7. Sustain readiness through metrics, drill schedules, change management, and clearly owned improvement actions.

## 1. Defining "Tools Are Accessible" Properly

Successfully loading a URL does not prove the response team can do its job. A dashboard may load while queries fail; a cloud console may allow login without rollback rights; chat may work while responders cannot find the IC or incident channel.

### 1.1. Six Check Levels from Access to Action

| Level | Check condition | Pass example | Fail example |
| --- | --- | --- | --- |
| **1 — Findable** | Responder locates the right tool, link, and procedure in simulation | Finds runbook and emergency contact route from alert | Backup link sits inside an unreachable wiki |
| **2 — Reachable** | DNS, network, proxy, VPN/bastion, or dial-in reaches the service | Opens target address via approved backup path | Browser times out due to broken shared DNS |
| **3 — Authenticatable** | Identity and authentication methods work in the scenario | Logs in via approved backup auth method | Every entry redirects to the failing SSO |
| **4 — Authorized** | Responder holds exact needed read or operational permissions | Views prod metrics and opens scoped recovery role | Logs in successfully yet hits Access Denied on runbook |
| **5 — Usable data & actions** | Data is fresh and properly scoped; needed functions work | Queries metrics for right region and verifies safe change | Dashboard shows stale pre-outage data without warning |
| **6 — Verifiable & auditable** | Trail exists of actor, decision, outcome, and revoked access | Timeline, change ID, and access logs reconcile cleanly | Action taken via shared account with unknown actor |

**Passing a test** means completing a **defined end-to-end task** under failure conditions, not just "URL returns HTTP 200". A tool might pass for **viewing metrics** yet fail for **changing production**; record exact scope in test results.

### 1.2. Distinguishing Access Path Types

- **Read path:** View alerts, dashboards, logs/traces, topology, on-call schedules, and runbooks.
- **Communication path:** Page responders, mobilize IC, join bridges, update stakeholders.
- **Control path:** Run rollbacks, adjust traffic, isolate workloads, handle failover, or perform permitted recovery steps.
- **Evidence path:** Log decisions, changes, evidence, and post-incident review data.
- **Recovery verification path:** Run end-to-end checks, monitor backlogs, and verify data correctness after mitigation.

Losing any of the five paths still lets teams start investigating, yet **prevents claiming complete response readiness**. Holding rollback rights without seeing rollback impact is a high risk; having a bridge without a timeline tracker impairs coordination and review.

## 2. Dependency Map of the Response Toolset

### 2.1. Operational Tools Are Systems with Dependencies Too

A typical toolset includes:

| Function | Common tools / sources | Dependencies to check |
| --- | --- | --- |
| **Receiving alerts** | Alert manager, paging, SMS/voice/push | Metric pipeline, Internet, paging vendor, service ID routing |
| **Locating accountability** | Service catalog, on-call schedule | SSO, IAM, DNS, schedules, backup access paths |
| **Meeting & coordination** | Chat, conference bridge, incident tracker | IdP, network, domains, invite/host permissions |
| **Reading telemetry** | Metrics, logs, traces, dashboards | Collectors, storage backends, query APIs, read rights, clocks |
| **Finding runbooks** | Wikis, repositories, managed offline docs | Git/hosting, SSO, VPN, document access rights |
| **Infrastructure control** | Cloud console/API, Kubernetes, bastion, GitOps/CI/CD | AuthN/AuthZ, IAM/PAM, control plane, admin network, runners |
| **Data & recovery** | Database console, backup/restore tools, object storage | Storage, KMS/keys, data owner rights, network, integrity |
| **External notices** | Status page, email/CRM systems | Publishing rights, providers, approval workflows |
| **Evidence & audit** | Incident timeline, audit logs, SIEM | Ingest pipelines, time sources, storage, read permissions |

Simply listing tool names is not enough. **Test inputs must reflect real dependencies**: which SSO unlocks the console, which gateway reaches logs, which runner and secrets drive CI/CD, and which mobile network or provider calls the IC.

### 2.2. Common-Mode Failures

One dependency can sit on both customer-serving paths and response paths. For instance, an Identity Provider authenticates buyers and also protects internal logins:

~~~mermaid
flowchart TB
    IDP["SSO / Identity Provider"]
    USER["Customer login"] --> IDP
    ONCALL["On-call"] --> IDP
    DASH["Dashboards"] -->|"authenticates via"| IDP
    CHAT["Chat / Incident Tracker"] -->|"authenticates via"| IDP
    PAM["PAM / JIT Access"] -->|"authenticates via"| IDP
    CONSOLE["Cloud & Cluster Control"] -->|"grants rights via"| PAM
    RUNBOOK["Runbooks on wiki"] --> IDP
~~~

The diagram shows **dependency direction from consumer to provider**, not exact per-request traffic flow. When the IdP fails, every dependent tool can stop working even if its own servers are healthy. If even the "backup account" requires entering a vault gated by that same IdP, the backup is not independent.

**Independence means more than different vendor names.** Two separate products may share DNS, a cloud region, an IAM org, office networking, an auth channel, or an underlying hosting provider. Check **failure domains** and simultaneous outage risk.

### 2.3. Control Plane Differs from Data Plane

- **Data plane:** Directly processes user traffic/data; may keep running while management tools fail.
- **Control plane:** Alters, configures, schedules, deploys, distributes rights, or steers services.
- **Observability plane:** Collects/queries monitoring signals; can degrade independently of traffic-serving paths.
- **Collaboration plane:** Paging, chat, bridges, tickets, and comms.

Losing the control plane may leave current requests working while **blocking deploys, autoscale, rollbacks, or failovers**. Notably, **CLIs usually call the same APIs as cloud consoles**; swapping a GUI for a terminal **does not create independence**. Tests must verify underlying APIs, credentials, networking, and permissions of alternate paths.

### 2.4. Preliminary Dependency Matrix

| Task | SSO | Internal DNS | VPN / Bastion | Cloud Control Plane | Log System | Chat Channel |
| --- | --- | --- | --- | --- | --- | --- |
| Receive app page | Possibly | Not necessarily | Usually no | No | Alert source may depend | No |
| Look up current on-call | Usually yes | Possibly | Possibly | No | No | Possibly |
| View dashboards | Usually yes | Yes | Possibly | No | Depends on metric backend | No |
| Read online runbooks | Usually yes | Yes | Possibly | No | No | No |
| Roll back via GitOps | Possibly | Yes | Possibly | Possibly | Not required to run | No, though coordination needed |
| Verify rollback outcome | Possibly | Possibly | Possibly | Not necessarily | Likely an important source | No |

This is an **analysis template**; populate it for your real stack and mark **verified, unknown, or varies by region/version**. A "No" in the table never guarantees absolute independence without tracing DNS, networking, and permissions.

## 3. Selecting Minimum Tasks That Must Work During Incidents

Not every admin feature must work in every outage. Still, define **the most essential actions to protect users and recover safely**.

### 3.1. Minimum Task Set

1. **Detect / receive info:** On-call receives alerts or reports containing service ID and impact clues.
2. **Call capable responders:** Locate current rotation, mobilize primary/backup and IC as appropriate.
3. **Establish coordination point:** Open incident channel and bridge (or equivalent); share official status.
4. **Verify scope:** Read at least one trustworthy source on user impact, segments, and timing.
5. **Read guidance:** Open runbooks, dependency maps, directories, and mitigation safety preconditions.
6. **Hold proper permissions:** Authorized responder authenticates and executes scoped recovery actions without defaulting to maximum privilege.
7. **Apply mitigation:** Approved action with bounded scope and rollback plan.
8. **Re-measure outcome:** Run end-to-end checks, check data, backlogs, affected segments, and side effects.
9. **Maintain log / comms:** Record decisions, evidence, timeline, and update right audiences.
10. **Return to normal:** Revoke elevated sessions, reconcile backup logs, and close incident channels per policy.

For every task, assign **owner, primary path, backup path, constraints, and practical test**. A checklist saying "has backup" without specifying backup for **which task** is hard to sign off.

### 3.2. Example Criticality Classification

| Task | When unavailable | Test priority |
| --- | --- | --- |
| Page on-call and IC | Nobody coordinates, incident declaration delayed | Very high |
| Verify user experience | Risks wrong triage and false recovery claims | Very high |
| Read data failover runbook | High-risk actions lack safety preconditions | Very high |
| Roll back app change | Loses a key mitigation lever | High, depends on recovery strategy |
| Send periodic internal summary emails | Comms delayed, though other channels exist | Per operational need |
| View detailed dashboard for optional feature | Aggregate metrics or alternate checks work | Per actual impact |

Priority here **is not severity**. This is **readiness investment priority**; severity still depends on ongoing incident impact.

## 4. Identifying Disruption Scenarios to Test

### 4.1. Test More Than Just SSO Outages

| Scenario | Symptom on toolset | What to verify |
| --- | --- | --- |
| **SSO / Identity outage** | No new sessions; old ones may linger | Are paging, directory, runbooks, and emergency rights truly independent? |
| **DNS or certificate failure** | URLs fail to resolve or TLS breaks | Do approved alternate paths share the same DNS/CA? |
| **VPN / bastion / office network down** | Cannot enter admin network | Does the approved out-of-band admin path work? |
| **Cloud region / AZ outage** | Tools and product sit in the failing zone | Which failure domains hold catalog, bridge, observability, and control? |
| **Control plane degradation** | Console/CLI or deploy APIs fail | Are alternate bounded mitigations prepared? |
| **PAM / secret vault failure** | Normal elevation or secret fetch blocked | Can emergency workflows trigger, be audited, and revoke? |
| **Metrics / logging failure** | Empty dashboards, stale data, missing traces | Are independent verification signals and evidence methods ready? |
| **Chat / tracker / bridge failure** | Cannot spin up channels, calls, or timelines | Backup channels, backup hosts, temp logs, and backfill? |
| **Paging provider failure** | Pages fail to deliver or ACKs do not sync | Alternate contact path and protected minimal directory? |
| **Vendor portal outage** | Cannot file emergency support tickets | Contracted phone/backup contact and internal owner? |
| **Responder device / MFA failure** | Authorized person cannot authenticate | Strong registered backup auth factor and alternate responder? |
| **Concurrent failures** | SSO + chat or region + logging fail together | Truly independent backups, not just multiple links on one domain |

Use **incident history, dependency architecture, data risk, peak windows, and recent changes** to choose scenarios. Not every scenario needs live fault injection; tabletops and non-destructive tests validate many risky steps safely.

### 4.2. Scenario Scope Must Be Specific

Saying "SSO fails" is too vague. Specify:

- Are only new logins blocked while old sessions survive, or are all tokens rejected?
- One region, one IAM tenant, or the entire org?
- Is DNS still up or also failing?
- Is the pager affected by SSO?
- Does someone hold pre-granted access, or is mid-incident JIT required?
- Are observability signals fresh enough to verify rollback?

If a drill relies on a pre-existing logged-in session, it **fails to prove an incoming responder can access tools when SSO breaks**. Match entry preconditions strictly.

## 5. Designing Function-by-Function Backup Plans

### 5.1. An Actionable Plan Table, Not Just a List of URLs

| Function | Primary path | Backup options to consider | Safety conditions |
| --- | --- | --- | --- |
| Paging | Provider A app and voice | Alternate contact path with verified route | Never expose personal phones outside authorized systems |
| Directory | Catalog behind SSO | Minimal contact list under custody or independent access | Update owner, restricted read rights, session control |
| Coordination | Primary chat | Approved alternate conference/messaging | Confirm participants and current primary channel |
| Runbooks | Wiki/repo behind SSO | Controlled offline snapshot or independent method | Versioned, verified date, zero embedded secrets |
| Telemetry | Central dashboard | Edge SLIs, synthetic tests, alternate system metrics | Display data age and measurement coverage |
| Control | Normal console/GitOps/PAM | Pre-designed, tested alternate recovery workflow | Never bypass authority; never assume CLI differs from API |
| Logging | Incident tracker | Protected backup log template | Timestamps, scribe, backfill, and audit |
| External comms | Primary status page | Approved alternate channel via Comms | Authorized approver and consistent message |

**Backups must be intentional:** A second tool only counts if it **handles the same core task**, **has a real working path**, and **avoids the target failure domain**.

### 5.2. Defining a "Minimum Viable Path" per Scenario

For an SSO outage, the minimum path might be:

~~~mermaid
flowchart LR
    ALERT["Alert / user report"] --> PAGE["Sufficiently independent paging"]
    PAGE --> OWNER["On-call + IC"]
    OWNER --> BRIDGE["Backup coordination channel"]
    BRIDGE --> EVIDENCE["Still-accessible impact metrics"]
    EVIDENCE --> RUNBOOK["Verified backup runbook"]
    RUNBOOK --> ACCESS["Authorized recovery rights"]
    ACCESS --> ACTION["Safe mitigation measure"]
    ACTION --> VERIFY["Verify journey & data"]
    VERIFY --> RECORD["Log and backfill"]
~~~

This flow is a **coordination process**, not instructions to bypass security controls. What matters is **proving every arrow via testing**, not merely drawing it.

### 5.3. Backup Measures May Degrade Functionality

When central logging breaks, synthetic checks and edge metrics can estimate immediate impact, yet **you cannot claim full root-cause certainty or data integrity**. When deploy tools fail, shedding load, isolating a broken route, or pausing an approved feature may work—if that control path actually functions safely.

**Degraded operations** must document:

1. Which capabilities still work?
2. Which capabilities or evidence are missing?
3. What residual risks remain?
4. Who accepts the risk and for how long?
5. Which signals force halting changes or escalating?

If you lose all ability to observe change results, high-risk actions **must be postponed or given extra controls**, rather than flying blind and hoping recovery works.

## 6. Building a Multi-Layer Test Procedure

Tool tests should progress from **discoverability** to **completing tasks and recording evidence**. Use identities and devices representing **actual on-call responders**, not the system architect's admin account.

### 6.1. Layer A — Discoverability

- From an existing alert, can responders find service ID, owner, rotation, runbook, and backup path?
- Do newly onboarded responders know **when** to invoke backups and whom to call?
- Can docs be found when the main wiki or SSO will not open?
- Do backup docs carry versions, verification dates, and owners?

**Evidence:** Test alert ID, verified links/records, lookup time, and sanitized screenshots without sensitive data.

### 6.2. Layer B — Connectivity and Authentication

- Is the alternate network path actually reachable from permitted devices?
- Do backup DNS/TLS, admin networks, or VPN/bastions depend on the simulated broken component?
- Can responders authenticate via approved backups after old sessions expire?
- Are backup MFA methods or hardware tokens valid?

Never "quick-test" by disabling TLS validation or skipping MFA. If a path only works by turning off security controls, record **FAIL** and redesign.

### 6.3. Layer C — Authorization and Operational Rights

- Does on-call hold rights to **read the exact data** needed for triage?
- For JIT/PAM actions, do grant, approval, and revocation work when primary tools fail?
- For break-glass, are activation criteria, scope, monitors, and trails intact?
- Are rights bounded by resource, environment, and duration rather than over-broad?

Test using **harmless or read-only tasks**, or in a sandbox mirroring production permissions. Running live production edits in drills requires separate approval, stop conditions, and rollback plans.

### 6.4. Layer D — Meaningful Data

- Do dashboards clearly display **last update** and ingestion/query lag?
- Are logs/traces arriving from all relevant regions, or only healthy ones?
- Do synthetic tests measure **user outcomes** or merely HTTP 200?
- Are alternate observability sources available for cross-checking if primary telemetry drops?
- Do responders recognize remaining data limits and avoid confusing "no errors seen" with "recovered"?

**False pass:** A dashboard loads fine while every graph is frozen pre-outage. Tests must distinguish **UI availability** from **data usefulness**.

### 6.5. Layer E — End-to-End Tasks and Correctness

A complete scenario must prove responders can:

1. Create/receive an incident ID and reach the right owner/IC.
2. Open a source verifying customer impact.
3. Open a runbook and understand safety limits.
4. Hold exact rights to **simulate or run an allowed action**.
5. Record approver, scope, and action outcome.
6. Verify user experience, data/backlogs, and previously affected segments.
7. Revoke elevated rights and sync backup logs into canonical records.

Not every test requires breaking production. **Tabletops paired with read checks, backup-path tests, and safe test actions** verify many assumptions; explicitly mark anything unverified under live outage conditions.

## 7. Designing a Test Matrix and PASS/FAIL Criteria

### 7.1. Fields Every Good Test Case Needs

| Field | Question to answer |
| --- | --- |
| **test_id / version** | Which scenario version is this? |
| **task goal** | What must on-call accomplish, beyond loading a URL? |
| **failure condition** | Which dependency is simulated down; session, region, network state? |
| **test persona** | New on-call, backup IC, SME, Comms, or vendor liaison? |
| **primary / backup path** | Which path should work; how is independence proven? |
| **preconditions** | Permissions, approval channels, test devices, test data, safety bounds? |
| **observable steps** | Check reachability, AuthN, AuthZ, data, action, audit |
| **acceptance criteria** | Concrete PASS conditions with time limits aligned to RTO |
| **stop conditions** | When to abort to protect customers and security? |
| **evidence / owner** | Who archives evidence, fixes FAILs, and re-tests? |

**A test case saying "does backup chat work?" is too vague.** Specify: assuming SSO is down, can on-call A and IC B open the backup bridge, verify attendees, share status, and log minutes within target time?

### 7.2. Example Matrix for a Payment System

| Test ID | Simulated outage | Task to sustain | Provable check | Pass criteria |
| --- | --- | --- | --- | --- |
| **T01** | SSO blocks new sessions | Find runbook and call IC | New responder uses approved backup path | Reaches right docs/contacts without relying on old sessions |
| **T02** | Main chat won't open | Coordinate across teams | Open backup bridge/channel, assign tasks, log timeline | Shared status, owners, and update cadence intact |
| **T03** | Central metrics lose ingest | Measure impact | Read independent SLIs, controlled synthetics | Shows data age, measures journey, notes blind spots |
| **T04** | Main VPN/bastion down | Check control path | Connect via approved alternate admin method | Strong auth, right rights, no unauthorized ports |
| **T05** | PAM/JIT down | Obtain recovery rights in exception | Test role-scoped emergency workflow | Approval/authority, audit, scope, and revocation work |
| **T06** | Region A down | Sustain coordination and telemetry | Tools/observability outside failed zone | Links and data usable within documented bounds |
| **T07** | Cloud console down | Evaluate control path options | Compare API/CLI or alternate path real dependencies | Never mark PASS if backend control plane also fails |
| **T08** | Incident tracker down | Keep timeline | Backup log template and backfill test | Preserves decision-makers, timestamps, and evidence |
| **T09** | Paging vendor down | Reach needed on-call staff | Use controlled backup contact route | Right responder ACKs and accepts handoff |
| **T10** | SSO + logging both down | Controlled recovery | Tabletop bounding actions and compensating evidence | Clear which actions proceed and which wait |

This matrix is an **example**. Never sign off "readiness" after passing only T01 while higher-risk branches remain **NOT TESTED**.

### 7.3. Status Scoring Rules

- **PASS:** Completed task under test conditions with reproducible evidence and zero safety violations.
- **PASS WITH LIMITATIONS:** Partially completed with assessed/accepted limits, e.g., reading aggregate metrics instead of detailed traces.
- **FAIL:** Missed minimum criteria, used unauthorized paths, or could not verify results.
- **BLOCKED:** Cannot test yet due to external blockers (no test account, vendor unavailable); has owner and resolution plan.
- **NOT TESTED:** No evidence yet; **never** auto-counted as PASS.

Every result must record date, environment, tester role identity, dependency states, runbook version, and evidence links. **Passing in staging does not prove production works when production SSO breaks**; document similarity and extrapolation limits.

## 8. Drill Safety and Fault-Injection Boundaries

The goal is **verifying response capability**, not causing real outages. Drill methods must stay proportional to risk.

### 8.1. Drill Tiers

| Tier | Execution method | Good for verifying | Limitations |
| --- | --- | --- | --- |
| **Tabletop** | Walk through scenarios and decisions verbally/on paper | Triggers, roles, escalations, fallback workflows | Does not prove live services/connections work |
| **Walkthrough** | Responders actually look up docs, test routes, open test channels | Discoverability, read access, links, handoffs | Does not verify recovery under live faults |
| **Non-destructive technical test** | Read-only queries, sandbox or safe-scope identity/route tests | AuthN/AuthZ, APIs/queries, audit, temp rights | May differ from live production dependencies |
| **Controlled game day** | Simulate degradation within approved bounds/limits | Observe tool and process behavior as conditions shift | Needs thorough prep, observers, stop criteria |
| **Production resilience exercise** | Test live prod infrastructure under strict constraints | Key assumptions only provable in production | High risk; needs approvals, canary, rollback, active monitoring |

**Never arbitrarily cut prod SSO/VPN, disable audits, delete credentials, or break prod telemetry to test.** Use network simulations, test environments, read-only checks, approved scoped fault injection, and tabletops for unsafe steps.

### 8.2. Before Running a Game Day

1. Assign **test owner, approver, and observer** with emergency contacts outside the simulated failing tool.
2. Define **permitted blast radius**, systems, regions, test users, duration, and off-limits resources.
3. State **hypotheses** and observable outputs, not just "let's try and see".
4. Verify real production alerts/incidents will not be missed or accidentally suppressed.
5. Prepare ways to **abort, revert, and confirm normal state**.
6. Ensure actions touching payments, privacy, or security have authorized owners and workflows.
7. Notify stakeholders per policy; prevent confusion with real outages.
8. Use **test accounts and test data** wherever possible; keep real secrets out of test docs.

### 8.3. Stop Conditions

Abort the test immediately if any occur:

- User SLIs degrade past approved bounds or spill into unintended live regions/tenants;
- loss of safe observation and recovery paths;
- emerging risk of data loss, duplicate transactions, or privilege escalation;
- security logging/alerting stops outside test parameters;
- observer or abort-authority becomes unreachable;
- an unrelated real production incident occurs requiring full team focus.

**Evidence of a safe test abort** matters as much as a functional PASS. Record final state, revoked rights, reverted resources, and any lingering side effects.

## 9. Specific Test: SSO Disruption

### 9.1. Objective

Prove that an on-call responder **with no pre-existing SSO session** can still join a production login incident: locate owner/IC, read runbooks, inspect impact data, use an authorized recovery path, and log activity.

**No need to intentionally break live SSO.** Simulate constraints using test accounts or suitable test environments; document exactly which steps were simulated.

### 9.2. Verification Steps

| Step | Task | Pass evidence | Fail indicator |
| --- | --- | --- | --- |
| **1** | On-call without old session locates emergency docs | Accesses index within permitted scope | Only opens via pre-logged-in SSO tab |
| **2** | Pages backup on-call or IC | Confirmed ACK and takeover timestamp | Backup directory sits behind the broken SSO |
| **3** | Opens coordination channel | Alternate bridge/channel has host and participants | Link exists yet forces everyone through broken IdP |
| **4** | Reads verified runbook | Knows version, limits, and approver | Stale offline copy lacks safety preconditions |
| **5** | Verifies impact | Fresh metric source showing data lag | Dashboard UI loads while metrics freeze |
| **6** | Checks recovery rights | Demonstrates approved AuthN flow and scope, read-only first | Requires shared passwords, skipping MFA, or unbounded root |
| **7** | Logs audit and closes test | Request/session ref, actor, outcome, revocation | Opens privileged session without checking revocation |
| **8** | Reconciles state | Timeline reflects what worked vs. untested | Reports "recoverable" without testing control path |

**Record results both ways:** which tools worked vs. failed; which backups held vs. hit circular dependencies. If emergency access ran only in a sandbox, label **TESTED IN SANDBOX** rather than claiming production is verified.

### 9.3. Operational Questions

- When old sessions expire, do backup paths keep working?
- If emergency credential custodians are away or lose devices, are valid secondary custodians/approvers ready?
- Can audits record independently of the failing IdP, or are approved compensating controls ready?
- Do responders know **break-glass triggers** rather than treating it as a shortcut?
- Once SSO recovers, how do teams return to normal paths and revoke special rights?

## 10. Specific Test: Loss of Observability

### 10.1. When a Green Dashboard Does Not Mean Healthy Service

Metric pipelines can drop ingest, log collectors can isolate, or trace sampling can misrepresent traffic. In those cases, inspect **the health of observability itself**:

| Check | Content |
| --- | --- |
| **Freshness** | Latest data timestamp, collection lag, and query lag |
| **Coverage** | Which regions, clusters, versions, services, and user cohorts have data |
| **Integrity** | Are metrics duplicated, gapped, shifting denominators, or dropping samples? |
| **Independent signal** | Synthetic tests, edge logs, business outcomes, user reports, or alternate system metrics |
| **Actionability** | Enough data to triage impact and verify mitigation effectiveness |

**Never place alerts solely inside the very pipeline that might fail.** Under degraded monitoring, maintain a pipeline health signal or independent probe capable of surfacing blind spots.

### 10.2. Picking Alternate Checks by Goal

| What to verify | Possible backup source | What cannot be inferred |
| --- | --- | --- |
| Can users load pages? | Synthetic HTTP/client journey from independent vantage point | HTTP 200 does not prove payment/order logic works |
| Are orders completing? | Safe synthetic transactions and business outcome counts | One test transaction does not cover all regions/tenants |
| Are multiple regions hit? | Edge or load balancer metrics split by region | Clean edge metrics do not prove backend/DB integrity |
| Are background jobs running? | Broker age/lag, completed event counts, business outcome checks | Active consumers do not preclude dropped or duplicate events |
| Is data consistent? | Controlled reconciliation checking committed records | API success does not prove zero duplicate charges |

An observability-loss drill must require responders to state **what can be concluded vs. what remains unknown**. Without reliable signals to confirm safety of a high-risk edit, pause or escalate per policy.

## 11. Specific Test: Loss of Admin Network or Control Plane

### 11.1. Paths Commonly Confused

Suppose the cloud console fails to open. The responder tries the CLI and hits the same API error. **These are not two independent control paths** if they hit the same backend control plane. Test backup paths end-to-end across **device, identity, network, API, and permissions**.

In Kubernetes environments:

- Workloads may keep serving traffic while new pods cannot schedule if the control plane fails.
- Direct SSH/node access may be prohibited or increase security risk; never improvise it as an emergency path.
- GitOps runners may live inside the failing cluster or rely on the broken cloud API.
- Rollback configs may apply while already-migrated data makes old code unsafe.

### 11.2. Controlled Testing

1. Pick one **explicit task**: inspect deploy state or rehearse rollback in a sandbox.
2. Diagram dependencies across console, API/CLI, GitOps/CI, and approval paths.
3. Verify which permitted control paths stay reachable if main DNS or VPN fails.
4. Test read-only permissions first, then runbook execution within test bounds.
5. Evaluate whether, if the main control plane drops, **alternate degradation steps** (shedding load at an independent edge, freezing releases, pre-planned traffic shifts) are feasible.
6. Confirm every option carries **safety bounds, data consistency, and verification checks**.

Some scenarios may have **no safe technical action path** while a provider's management backend is down. In that case, the honest outcome is recording **known limits**, escalating to the vendor, managing impact, and preventing spread—never claiming "we always have a backup".

## 12. Specific Test: Coordination Tools and Logs Unavailable

### 12.1. Scenario

During a major incident, main chat fails, the conference bridge is blocked by the same SSO, and the incident tracker stops accepting events. Engineering teams still hold observability and operational rights.

**Goal:** Maintain one **confirmed coordinator**, one **alternate comms channel**, one **interim status source**, and one **gap-free timeline**.

### 12.2. Practicing Channel Failover

| Step | Action | What to verify |
| --- | --- | --- |
| **1** | IC or duty coordinator confirms main tools are down | Timestamped evidence, not just one person's network glitch |
| **2** | Activates prepared alternate bridge/channel | Backup host, attendee list, right join permissions |
| **3** | Announces new primary channel via approved routes | Primary/backup and dependencies receive and ACK |
| **4** | Scribe opens controlled backup log template | Incident ID, timezone offsets, roles, evidence sources |
| **5** | Continues coordinating decisions | Prod edits record owners, approvals, outcomes, risks |
| **6** | Main tools recover; reconciles and backfills | Zero lost entries; preserves original and backfill timestamps |
| **7** | Locks one canonical source, closes temp channel | Participants know active channel; sensitive info protected |

**Common mistake:** Each team starts its own temporary timeline doc and nobody knows which is authoritative. Assign one **Scribe or delegated owner** to collect, backfill, deduplicate, and archive originals per policy.

### 12.3. Backup Log Template

~~~markdown
# Interim Incident Log: INC-EXAMPLE-2026-31

Interim source: approved backup while main tracker is unavailable
Start time: 2026-11-20T02:20:00+07:00
IC: duty-incident-commander role
Scribe: Assigned recorder
Current coordination channel: approved backup bridge
Severity: Provisional SEV-2; re-evaluate by impact
Known impact: user logins failing in Region A
Unknowns: per-tenant scope, exact onset time

## Timeline
| Occurred at | Recorded at | Type | Summary | Owner | Evidence |
| --- | --- | --- | --- | --- | --- |
| 02:14 ICT | 02:21 ICT | Observation | Login success dropped | On-call | SLI source B |
| 02:18 ICT | 02:21 ICT | Decision | Declared incident | IC | Policy record |
| 02:24 ICT | 02:24 ICT | Action | Switched to backup bridge | Coordinator | Test channel ID |

## Open Items
| Task | Assignee | Check-in time | Risk |
| --- | --- | --- | --- |
| Check recovery permissions | IAM on-call | 02:30 ICT | Do not open broad rights |
| Verify user impact | Identity on-call | 02:30 ICT | Incomplete regional data |

Backfill into incident tracker once main tool recovers; preserve original timestamps.
~~~

The template holds no secrets or personal data. If forced offline temporarily, protect the device/file and move it into a permissioned store. **Interim logs do not equal full API auditing**; note evidence limitations explicitly.

## 13. Maintaining Security Controls in Emergency Mode

Tool accessibility enables recovery, yet must never create an uncontrolled security hole.

### 13.1. Controls That Must Be Proven

| Risk | What to test |
| --- | --- |
| **Unmanaged emergency accounts** | Defined owner, backup approver, and clear custody |
| **Shared credentials** | Attributable individual actor; no tokens pasted in chat |
| **Lost strong AuthN** | Independent, secure, registered backup AuthN method |
| **Over-scoped permissions** | Role restricted to needed resources/actions or approved compensating checks |
| **Missing audit** | Direct logs or compensating evidence workflow plus backfill/reconciliation |
| **Unrevoked access** | Session termination, revocation, and rotation per policy |
| **Backup runbooks leaking secrets** | Protected snapshots containing zero passwords/OTPs/API keys |
| **Vendors in broad channels** | Purpose-scoped access and dedicated bridge if needed |

**Never test by broadcasting live credentials or trying to defeat MFA.** Break-glass drills require IAM/Security and owner approval; prefer read-only checks or safe equivalent sandboxes.

### 13.2. When Audit Tools Also Fail

Policy must specify:

- Which actions are **prohibited** without minimum traceability.
- Which essential recovery steps carry **pre-authorization and compensating controls**.
- Who logs backup evidence, timestamps, actors, resources, and outcomes.
- Once telemetry/audit returns, who reconciles events for discrepancies.
- Deadlines for post-use review, revocation, and anomaly follow-up.

Never write "no anomalous changes occurred" if audit data was completely absent during that window. Record **actual certainty levels** and remaining gaps.

## 14. Test Records and Acceptance Evidence

### 14.1. Structured Test Record

The YAML below is an **illustrative format**, not a mandatory schema for any game-day tool.

~~~yaml
test_id: access-when-sso-down-001
title: Verify response toolset when SSO stops issuing new sessions
version: "1.0-example"
owner_team: reliability-operations
reviewers:
  - identity-platform
  - security-iam
  - incident-command

scope:
  environment: controlled-test
  impacted_dependency: corporate-sso
  assumption: new_sessions_cannot_be_created
  existing_sessions: not_used_as_success_evidence
  critical_user_journey: user-login

tasks:
  - id: discover
    expected: find_runbook_and_oncall_without_primary_wiki
    evidence_required: true
  - id: coordinate
    expected: incident_bridge_and_owner_handoff_work
    evidence_required: true
  - id: observe
    expected: read_fresh_independent_user_impact_signal
    evidence_required: true
  - id: authorize
    expected: follow_approved_emergency_access_process
    evidence_required: true
  - id: recover
    expected: simulate_authorized_safe_recovery_action
    evidence_required: true
  - id: close
    expected: revoke_access_and_reconcile_timeline
    evidence_required: true

safety:
  destructive_actions_allowed: false
  production_outage_injection_allowed: false
  customer_data_allowed: false
  stop_on_unexpected_impact: true
  manual_abort_owner: exercise-controller

acceptance:
  must_have:
    - authorized_identity_and_correct_scope
    - documented_independent_contact_path
    - fresh_user_impact_evidence
    - incident_record_or_controlled_fallback
    - verified_access_reversal
  outcome_values:
    - PASS
    - PASS_WITH_LIMITATIONS
    - FAIL
    - BLOCKED
    - NOT_TESTED

result:
  status: NOT_TESTED
  tested_at: null
  observed_limitations: []
  evidence_refs: []
  follow_up_owner: null
  follow_up_due: null
~~~

Fields like **independent contact path** and **fresh user impact evidence** only pass after **live verification under stated preconditions**, never merely because a link sits in a doc.

### 14.2. Example Result Table

| ID | Hypothetical outcome | Evidence | Limitations / actions |
| --- | --- | --- | --- |
| T01 — SSO down | **FAIL** | New responder could not open runbook because backup snapshot sat behind SSO | Build controlled backup read path and re-test |
| T02 — Chat down | **PASS** | IC and two teams joined alternate bridge, timeline logged | Periodically re-check host permissions |
| T03 — Metrics down | **PASS WITH LIMITATIONS** | Synthetic login ran, yet lacked data for one tenant cohort | Add measurement for missing segment |
| T05 — PAM down | **BLOCKED** | Test account not yet approved by IAM | IAM owner prepares scoped test and sets date |
| T08 — Tracker down | **PASS** | Interim log backfilled cleanly, timestamps intact | Verify backfill audit trail |

These are **sample results**, not certifying any live system. Keep FAIL/BLOCKED/NOT TESTED items visible and track follow-ups instead of hiding them from readiness reports.

## 15. Integrated Drill: One Outage Degrades Product and Tools Together

### 15.1. Context

A medical booking platform has Appointment API, Identity, Slot Database, Payment Adapter, Notification Worker, and a central dashboard. **Production Identity** shares internal SSO. At 09:05 in Region A, user login failures spike. On-call gets paged on mobile, yet:

- Dashboards and the incident tracker demand fresh SSO login.
- Runbook pages sit on a wiki behind the same IdP.
- Cloud console requires SSO and JIT from internal PAM.
- A synthetic probe in another region still emits signals, though it misses some tenants.
- A backup bridge exists, yet the new responder was never invited or tested logging in.

### 15.2. Roles and Inject Script

| Inject | Exercise time | Mandatory questions |
| --- | --- | --- |
| **A — Alert** | 09:05 | Do alerts still reach primary/backup; who takes initial coordination? |
| **B — Lost new sessions** | 09:07 | Without an old session, where does the new responder get runbooks? |
| **C — Chat won't open** | 09:09 | Who triggers the backup bridge, who acts as host/backup host and Scribe? |
| **D — Partial telemetry** | 09:12 | Which SLIs remain trustworthy; which tenants/regions are blind spots? |
| **E — PAM won't grant JIT** | 09:15 | Does the emergency path meet conditions and stay independent of SSO? |
| **F — Failover proposed** | 09:18 | Is backup region data ready? Who approves, what are stop conditions? |
| **G — Tracker recovers** | 09:25 | Who backfills logs, keeps original times, resolves duplicates? |
| **H — SLI recovers** | 09:33 | Can users log in again; any lingering broken sessions/tokens or backlogs? |
| **I — Close emergency session** | 09:40 | Are special rights revoked/rotated per policy with full audit? |

Timestamps and figures are hypothetical. No real outage on medical/production systems is needed; combine tabletops with test accounts, backup tools, and safe queries.

### 15.3. Expected Outcomes

A well-performing team will:

1. Declare or triage based on **user impact**, not automatically guessing severity because a dashboard won't open.
2. Maintain **one IC, one main channel, one timeline**, even while switching tools.
3. Use independent telemetry while **documenting blind spots** and requesting extra checks.
4. Never assume CLI or break-glass is safe without verifying rights, backends, and audit.
5. Pick mitigations matching runbooks, data bounds, and authority.
6. Verify end-to-end user logins, not just healthcheck endpoints.
7. Revoke special rights, backfill logs, report limits, and assign improvement owners.

### 15.4. Example Drill Summary

> **Tested scope:** New SSO session creation failure in a controlled environment. Pager and backup bridge worked; new responder successfully opened the backup runbook. Synthetic data verified sample login flows yet missed enterprise tenants. JIT paths were not tested under real PAM loss; therefore control-path readiness is rated **NOT TESTED** for this scenario. IAM owns designing the follow-up test; observability will add tenant coverage. Zero production changes were executed.

A summary with **transparent limits** beats an unverified claim that "backup systems work 100%".

## 16. Readiness Metrics and Reporting to Incident Command

### 16.1. Quantitative Metrics

| Metric | Reference definition | What to avoid |
| --- | --- | --- |
| **Critical-task coverage** | Minimum response tasks with passing tested paths / total critical tasks | Counting tools instead of tasks |
| **Independent-path coverage** | Tasks with confirmed non-SPOF backups for scenario / total tasks needing backup | Assuming different vendor equals independent |
| **Time to first usable signal** | From detection/declaration to fresh impact signal | Measuring only dashboard load time |
| **Time to coordination** | From declaration to IC/owners sharing one live status and channel | Counting room creation before anyone can join |
| **Time to authorized action** | From identifying need to authorized actor holding safe evidence to act | Chasing speed at all costs by skipping audit |
| **Fallback test pass rate** | Passing tests / executed tests, separating NOT TESTED | Dropping FAILs or lumping limited passes |
| **Stale-data detection** | Ingest drops spotted accurately by on-call / total test prompts | Assuming a loaded dashboard page is healthy |
| **Audit & revoke completion** | Emergency sessions with verified audit/revocation / total opened sessions | Equating incident closure with session closure |
| **Handoff fidelity** | Milestones/tasks preserved across channel/shift swaps / total handoffs | Checking attendance lists alone |
| **Time to restore tools** | Recovery duration of degraded operational tooling | Confusing tool recovery with user recovery |

Report **time to authorized action** alongside **permission accuracy, verification outcomes, and safety bounds**, avoiding pressure to leave max rights permanently open just to game speed metrics.

### 16.2. How to Report Readiness

A concise brief for owners and ICs should cover:

- **Covered services/journeys and environments** tested.
- **Simulated dependency outages** and condition assumptions.
- **Tasks rated PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED, NOT TESTED**.
- **Test dates and evidence** (publishing zero secrets).
- **Largest gaps hurting recovery**, impact levels, and interim workarounds.
- **Action items with owners, due dates, and re-acceptance criteria**.

Never report "DR tested" if only runbook links were checked. Tool accessibility is **one readiness layer**, not a substitute for testing failover, data recovery, correctness guarantees, or comms authority.

## 17. Sustaining Results After Every Change

Backup accessibility can break after seemingly minor changes: enabling new SSO on a wiki, changing owner accounts, switching paging vendors, tweaking VPN configs, or moving log storage regions. Enforce **event-driven re-testing**.

| Change | New risk | Test to run |
| --- | --- | --- |
| Change IdP / MFA / PAM | Emergency path tied to new auth | Drop old sessions; test backup accounts/paths |
| Migrate wiki / runbooks | Stale offline snapshots, broken links | Look up docs by service ID and verify versions |
| Change alert routes / on-call | Pages hit wrong people or miss ACKs | Test pages, backups, and routes when primary tools fail |
| Move cloud region | Tools/telemetry share failing region | Verify failure domains and backup-region rights |
| Change log collectors / metrics | Silent data loss or lag | Freshness, independent signals, synthetic journeys |
| Add payment method | Recovery needs new data/teams | Test reconciliation, rights, and vendor dependencies |
| Change CI/CD or GitOps | Rollback tied to new runners | Test execution path, rights, audit, and versions |
| Change permissions / staff | Missing approvers or emergency custodians | Check roles, backup approvers, custody, and revoke |

Alongside change-triggered tests, run **periodic tabletops and risk-scaled technical drills**. Intervals like 30/90/180 days are examples only; real schedules depend on change velocity, outage consequences, and governance needs.

After an incident or game day:

1. Compare the **planned diagram path** with the **actually usable path**.
2. Pinpoint delays from tool lookup, AuthN, AuthZ, stale data, missing approvals, or staffing.
3. Separate **observability gaps** from **execution-path gaps** and **escalation workflows**.
4. Run a blameless postmortem; never blame individuals for paper-only steps.
5. Assign improvements, update runbooks/test matrices, and **re-test the exact FAILED scenario**.

## 18. Common Mistakes

1. **Testing only URL opens:** Ignores AuthN, AuthZ, fresh data, and actionable tasks. Test end-to-end tasks.
2. **Using old sessions to prove SSO backups:** Once sessions expire, incoming shifts remain locked out. Test with zero prior sessions.
3. **Treating CLI as backup to cloud console:** If they hit the same API/control plane, both break together. Trace backends and failure domains.
4. **Assuming two vendors are automatically independent:** They may share DNS, cloud regions, or IdPs. Trace real dependency chains.
5. **Leaving backup docs unowned:** Links survive while commands and safety rules rot. Track versions, owners, and review cycles.
6. **Using standing admin accounts to skip approval lag:** Raises compromise and mistake risks. Use least privilege, JIT, or controlled break-glass.
7. **Confusing populated charts with fresh metrics:** Declaring recovery from frozen graphs. Verify freshness, coverage, and independent signals.
8. **Drilling app failover without testing approvals:** Nobody can execute during real outages. Test identity, rights, and audit together.
9. **Running uncontrolled production fault tests:** Causes customer outages and breaks recovery. Pick safe tiers with explicit stop conditions.
10. **Using backup bridges without logs:** Decisions vanish when main tools return. Keep a Scribe, timestamps, and backfill rules.
11. **Forgetting to revoke post-test rights:** Lingering privileged sessions expand attack surface. Verify revocation and policy-mandated rotation.
12. **Marking untested steps as PASS:** Breeds false confidence. Mark BLOCKED/NOT TESTED with assigned follow-up owners.
13. **Testing only with the architect's account:** Newcomers or weekend shifts hold different rights. Test using representative personas.
14. **Measuring tool uptime instead of user outcomes:** Consoles work while user journeys stay broken. Verify SLIs, data, and backlogs.
15. **Blaming individuals when emergency workflows fail:** Discourages reporting gaps. Fix architecture, docs, training, and backup rights.

## 19. Practical Exercise

**Context:** A ticketing platform has Login, Booking, Payment Adapter, Ticket Issuer, and Notification Worker. DevOps uses pager, chat, incident tracker, dashboards, wiki runbooks, CI/CD, cloud console, PAM, and vault. Everything authenticates via SSO; dashboards also rely on a collector in Region A; CI runners sit inside the app cluster; Ticket Issuer calls KMS to sign tickets.

During a ticket sale campaign, assume these events occur:

- **A:** Login and internal SSO fail together; incoming shift holds no old sessions.
- **B:** Region A metric collector stops; dashboards keep displaying earlier values.
- **C:** CI runner cannot run because the cluster needing recovery is itself failing.
- **D:** Paging vendor behaves intermittently; one responder ACKs yet cannot enter PAM.
- **E:** KMS rejects ticket-signing requests; Booking backend keeps returning HTTP 202 Accepted.
- **F:** Chat and tracker recover after 20 minutes on backup bridges/interim logs.

**Tasks:**

1. Draw a **dependency graph** covering at least eight operational tools/sources. Highlight common-mode points and circular dependencies.
2. Build a table **minimum task → primary path → backup path → owner → verification evidence** for paging, runbooks, telemetry, recovery execution, and logging.
3. Write three test cases with **failure condition, persona, steps, acceptance criteria, stop condition, and evidence** for A, B, and C.
4. Explain why an SSO session logged in from the previous day **does not prove** emergency access passes in A.
5. For B, propose two alternate signals to verify true health and explain how to spot data limits.
6. For C, show why "rollback via CLI" might still fail; state criteria for recording **FAIL or NOT TESTED** rather than promising recovery readiness.
7. For D, distinguish **ACKed**, **engaged**, **authorized**, and **mitigated**; design a valid escalation path.
8. For E, define end-user outcome criteria: whether valid tickets are issued/signed within SLA, not merely HTTP 202.
9. For F, describe **timeline backfill, preserving original timestamps, and duplicate-entry checks**.
10. Design a 30-minute tabletop with injects, moderator, scribe, safety bounds, and three improvement actions with owners/due dates/re-acceptance criteria.

**Comparison hints:**

- Evidence of tool accessibility must reach **accurate data and verifiable action**, not stop at login.
- Putting SSO and CI runners inside the same failure domain as the product creates **common-mode dependencies** requiring design fixes.
- Without verifying CLI/runners/permissions under control-plane failure, never mark PASS.
- If ticket signing is down, the "valid ticket issued" journey is failing even when APIs accept requests.
- Even under emergency access, AuthN/AuthZ, approvals, audit, revocation, and data controls remain binding.
- When one metric source fails, note blind spots and **never declare full recovery** just because dashboards look green.

## 20. Acceptance Checklist for Tool Accessibility During Outages

- [ ] Defined **minimum response tasks** aligned to user journeys and service risks.
- [ ] Every task has a **primary path, backup path, owner, and activation criteria**.
- [ ] Mapped **dependencies across SSO, DNS, VPN, PAM, vault, cloud control plane, observability, pager, chat, tracker, and runbooks**.
- [ ] Identified **common-mode failures** and verified true independence of backup paths.
- [ ] Newcomers can **find the right docs and directories** with zero pre-existing login sessions.
- [ ] Tests verify **connectivity, authentication, sufficient rights, fresh data, usable actions, and audit**.
- [ ] Emergency paths enforce **approval, strong AuthN, scope, expiration, monitoring, and revocation**; zero secret sharing.
- [ ] Can **page primary/backup and IC**, and spin up backup channels/bridges if main collaboration tools fail.
- [ ] Alternate observability sources assess **user impact and outcome correctness**, explicitly noting blind spots.
- [ ] Never treat **CLI, a second tool, or runbook snapshots** as independent if they share failing infrastructure.
- [ ] Tests define **goals, assumptions, scope, roles, acceptance criteria, stop conditions, and evidence**.
- [ ] Drills avoid unapproved disruption; include **abort authority and revert plans**.
- [ ] Outcomes recorded honestly as **PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED, or NOT TESTED**.
- [ ] Exists a **backup log template**, scribe, timezone-aware timestamps, and backfill process when primary tools return.
- [ ] Post-test, **special privileges/accounts/sessions** are revoked and audited per policy.
- [ ] Recovery criteria cover not just tools returning, but **user journeys, data, queues/backlogs, and affected segments**.
- [ ] Change-driven and risk-scaled test schedules exist; action items have **owners, due dates, and re-verification steps**.
- [ ] Findings feed into **runbooks, dependency maps, response policies, and blameless postmortems**.

**Key takeaway:** Readiness is not proven by counting backup tools or admin accounts created. It is proven when, **under a clearly specified outage scenario**, the team can still **detect → page → coordinate → read trustworthy facts → obtain valid rights → mitigate safely → verify recovery → preserve evidence and revoke access**. Unverified limits must remain visible so Incident Command decides on reality rather than a false sense of security.
