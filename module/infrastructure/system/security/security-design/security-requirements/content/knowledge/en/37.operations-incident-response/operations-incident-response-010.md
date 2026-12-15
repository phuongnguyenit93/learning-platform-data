# Security patch SLA: specifying security patching deadlines and verifying completion

## 1. What problem must a Patch SLA solve?

A vulnerability notice received without an owner, deadline, or closure criteria can linger for weeks under "in progress." Conversely, a ticket reporting a patch installed can be closed while processes still run old versions or a group of nodes remains unpatched.

A Security patch SLA defines commitments for handling security patches within an agreed scope: which targets must be handled, when the clock starts, how deadlines are calculated, what counts as complete, and how to respond when missed.

In the Operations and Incident chapter of the Security Requirements module, the focus is translating exposure-reduction goals into measurable requirements with owners and evidence on real systems.

NIST SP 800-40 Rev. 4 describes enterprise patch management as including identifying, prioritizing, acquiring, installing, and verifying installation of patches, updates, and upgrades. Therefore, time commitments must span the entire process through verification, not merely start of deployment. [Source: NIST SP 800-40 Rev. 4](https://csrc.nist.gov/pubs/sp/800/40/r4/final).

After this lesson, learners can:

- Specify scope, time milestones, and completion conditions of a patch SLA.
- Combine severity, exploitation indicators, reachability, and asset impact.
- Separate deadlines for assessment, exposure reduction, and verified patching.
- Handle missing patches, vendor dependencies, change freezes, or rollbacks.
- Measure results without hiding overdue items, missing observability, or exceptions.

All thresholds, priority levels, identifiers, and scenarios in this lesson are examples for a hypothetical organization. They are not universal mandatory deadlines from NIST, FIRST, or any regulatory authority.

## 2. Distinguishing SLAs, internal targets, and handling forms

In practice, the term "patch SLA" is often used even for internal commitments. Clearly state the document's nature instead of inferring a binding contract solely from the name.

| Concept | Role | Example |
| --- | --- | --- |
| SLA | Agreement on service levels, scope, responsibilities, and evaluation criteria | Handling commitment between organization and vendor or agreeing parties |
| SLO | Service level objective used to operate and measure | Complete verified patching within the priority tier's deadline |
| Internal coordination commitment | Split responsibilities and time across teams | Platform team delivers base images within a fraction of the deadline |
| Patch | Software change aimed at fixing an identified issue | Applying an update per vendor advisory |
| Mitigation | Reduce exploitability or consequences | Disabling affected path or restricting connectivity |
| Remediation | Address gap via accepted method | Patch, upgrade, replace, or retire component with verification |
| Risk acceptance | Authorized decision accepting residual risk | Permitting restricted operation for a defined duration |

Exposure reduction may need execution before patching, yet does not prove the software is fixed. An approved exception also does not turn an undeployed patch into a completed patch.

If an agreement permits multiple handling forms, clearly state closure criteria for each form. Do not lump "patched," "function disabled," and "waiting on vendor" into one completion status.

## 3. Scope and tracking unit

One CVE can affect multiple services, versions, servers, or images. One asset can also have multiple vulnerabilities. Therefore, define the unit being measured.

Example work unit:

~~~text
Vulnerability or security advisory
  + affected component and version
  + managed asset or deployment group
  + environment
  + relevant exposure path
~~~

A CVE ID is not the sole condition to start the process. A credible vendor security advisory may require handling before full IDs or scores exist.

Inventories need to cover relevant objects:

- Operating systems, appliances, runtimes, and middleware.
- Direct and indirect libraries, and components bundled with applications.
- Container images, VMs, and sources creating new instances.
- Identity systems, permission engines, encryption, audits, and backups.
- Managed services or SaaS per agreed responsibility splits.

Do not count only assets returning scanner results. Assets lacking observability still require reconciliation against inventories, deployment sources, and owners.

### Assets appearing after an advisory

If spinning up new instances from an old image, do not treat that as resetting the clock for a known issue policy already requires blocking before deployment.

Specify how findings inherit, how deployment sources are checked, and how new assets are handled. When an already-existing asset is discovered late, record the observability gap clearly; never rewrite history to make the issue look newly appeared.

## 4. Prioritizing by risk, not just one score

Factors to combine:

| Factor | Meaning during assessment |
| --- | --- |
| Technical severity | Likelihood and consequences described under vulnerability conditions |
| Exploitation signs | Evidence of active exploitation, targeting, or indicators in environment |
| Reachability | Is component Internet-exposed, called from untrusted zones, or via dependency chains? |
| Asset impact | Role of asset regarding data, permissions, business, and dependencies |
| Exploitation conditions | Do required configs, features, permissions, or interactions exist? |
| Current controls | Which measures are active and what evidence proves their effect? |
| Handling feasibility | Patch available, major upgrade needed, reboot required, or dependencies exist? |

CVSS supplies severity info; using scores must retain exact version and context. Do not use a base score as the sole asset risk decision. [Source: FIRST — CVSS v4.0 User Guide](https://www.first.org/cvss/v4.0/user-guide).

EPSS estimates likelihood a CVE is exploited in the wild over the next 30 days. It is not the probability a specific organizational asset will definitely be compromised; combine with context and impact. [Source: FIRST — EPSS FAQ](https://www.first.org/epss/faq).

A component with a high severity score lacking an exploit path in current config still needs grounds and tracking. Conversely, evidence of active exploitation may demand urgent response even before scores are fully updated.

If incident signs already exist in the environment, launch the corresponding response flow in parallel with patching. Installing a patch does not investigate or remove what occurred earlier.

## 5. SLA clocks: start, end, and no automatic resets

### 5.1. Record milestones separately

| Milestone | Meaning |
| --- | --- |
| t_signal | Earliest time a designated organizational channel receives a credible signal tied to an in-use component |
| t_vendor | Time vendor releases a fix or supported version fitting scope |
| t_triage | Time impact assessment, priority, and owner assignment complete |
| t_mitigated | Time exposure-reduction measure is verified |
| t_installed | Time deployment or installation operation completes |
| t_verified | Time evidence shows runtime and scope satisfy closure criteria |
| t_closed | Time record is closed per process |

Milestones do not substitute for one another. Creating a ticket at 14:00 does not allow ignoring an alert received at 08:00. Installing at 10:00 does not prove t_verified is also 10:00.

In the illustrative policy:

- Triage and exposure-reduction deadlines count from t_signal.
- Verified-patching deadline counts from t_patch_start = later of t_signal and t_vendor.
- If a patch existed before the organization received the signal, t_patch_start is t_signal.
- If no patch exists yet, keep tracking exposure age and exposure-reduction deadlines from t_signal.

This is one clock-design choice. Organizations may specify differently, yet must state it clearly; never re-pick a favorable milestone after seeing results.

### 5.2. "Patch available" must be defined

t_vendor is not when the deployment team finishes downloading, finds test time, or gets a maintenance window. Those belong to organizational handling time.

Define relevant versions, product branches, and release sources. If a vendor provides no fix for an end-of-support branch, have an upgrade, replacement, or retirement plan; never let "no patch yet" linger indefinitely without decisions.

### 5.3. Time windows that get skipped

Policy must specify calendar hours vs. business hours, timezones, weekends, holidays, maintenance windows, and tracking system outages.

In the example, deadlines use continuous calendar hours. Change freezes, waiting for vendor replies, or awaiting internal approvals do not automatically stop started clocks.

If an agreement genuinely permits pausing under defined conditions, record conditions, authority, duration, and history; reports must display actual elapsed time alongside contract-calculated time.

## 6. Illustrative deadline matrix

Example selects the highest priority tier matching confirmed conditions:

| Tier | Illustrative condition | Complete triage from t_signal | Verified patch from t_patch_start |
| --- | --- | --- | --- |
| P0 | Relevant exploitation evidence and impact path likely causing severe consequences; or intrusion signs in environment | 1 hour | 24 hours |
| P1 | Untrusted reachability, high impact, and exploitation conditions present in config | 4 hours | 72 hours |
| P2 | Component affected, significant impact yet current reachability or conditions more constrained | 24 hours | 14 calendar days |
| P3 | Lower residual risk per grounded assessment | 3 calendar days | 30 calendar days |

In the example, P0 also carries a verified exposure-reduction deadline of 4 hours from t_signal; P1 is 24 hours. When no patch exists yet, those deadlines remain active.

The matrix describes a hypothetical policy only. Deployment capability, asset classes, disruption impact, and real obligations must be assessed before choosing commitments.

### Undetermined impactability

Insufficient data does not mean assets are unaffected. Within the triage deadline, clarify or assign an undetermined status alongside an owner and appropriate exposure reduction.

A scanner not seeing a package does not prove the component is absent. Consider bundled libraries, indirect copies, images, or other runtimes per architecture.

### Priority changes

When signals raise risk, policy must specify how deadlines shorten. Example:

~~~text
new_deadline = earlier of:
  existing deadline
  time escalation signal received + new tier's duration
~~~

Suppose at D0 08:00, a P1 finding has an available patch so its deadline is D3 08:00. At D0 12:00, new evidence makes the finding P0:

~~~text
Old deadline: D3 08:00
Deadline from escalation signal: D1 12:00
New deadline: D1 12:00
~~~

Do not reset to a full fresh window merely by renaming a ticket. If a finding is already overdue, escalating does not erase overdue history.

Downgrading or changing basis requires corresponding evidence and decision mechanisms. Do not extend deadlines solely because handlers changed labels.

## 7. Specifying a patch SLA requirement

Example:

**PATCH-REQ-01:** for objects in managed inventories, the organization must assess security signals within the triage deadline, deploy exposure-reduction measures when policy requires, and complete verified fixes per priority tier, with complete milestone timestamps and scope history.

A work record should contain:

| Field | Content |
| --- | --- |
| Issue identifier | CVE or credible advisory/finding ID |
| Scope | Component, version, assets, environments, and exposure paths |
| Owner | Accountable person or team, coordinating teams, and escalation path |
| Impact basis | Advisory, inventory, configurations, runtime evidence |
| Priority basis | Exploitation indicators, reachability, impact, controls, and uncertainty |
| Timestamps | t_signal, t_vendor, triage, mitigation, installation, verification |
| Deadlines | Concrete values, policy version, calculation rules |
| Approach | Patch, upgrade, replacement, retirement, or temporary mitigation |
| Deployment | Artifacts, patch sources, canary groups, required reboots or restarts |
| Verification | Completion criteria and evidence per asset group |
| Exceptions | Scope, residual risk, approver, and expiration |
| Outcome | On time, overdue, undetermined, or appropriate closure type |

### Minimum acceptance criteria

1. t_signal is not replaced by ticket opening time or scanner re-run time.
2. Priority and deadlines have basis, versions, and change history.
3. All in-scope assets are mapped, including those lacking observation results.
4. Mitigations have separate verification outcomes, never recorded as patch complete.
5. t_verified is recorded only after runtime and scope criteria pass.
6. Unmet items escalate per defined deadlines.

If an external deadline truly applies, store its source, scope, and coordination with internal deadlines. Never infer every organization shares the exact same deadline from an external catalog or sample policy.

## 8. From patch available to patch effective

A deployment process may include:

1. Determine scope and handling direction per credible advisory.
2. Acquire fix from accepted source; verify authenticity and integrity appropriately.
3. Assess compatibility, dependencies, restarts or reboots, and recovery plans.
4. Execute checks tied to changed parts and risks.
5. Deploy in groups or canaries when appropriate.
6. Verify versions, configurations, and runtime state across scope.
7. Update deployment sources, evidence, outcomes, and findings.

Steps may overlap or be automated, yet mandatory conditions must not be skipped merely to hit a dashboard number.

### Allocate time for verification

An SLA ending at t_verified must include time to obtain permissions, prepare changes, deploy, and collect evidence. If teams budget time only up to t_installed, the remainder may breach the deadline.

Internal coordination agreements should leave room for downstream steps. Do not grant every team a full window equal to the entire SLA so their sum exceeds the commitment.

### Patches must not break other security conditions

Checks should align with affected components:

| Patched component | Items to watch |
| --- | --- |
| IdP, gateway, or auth library | Valid flows, auth conditions, sessions, and revocation |
| Policy engine or permission middleware | Allowed behaviors, denied behaviors, and data boundaries |
| Database or crypto library | Consistency, access permissions, protection mechanisms, and keys |
| Audit collector or agent | Events, identities, latency, and completeness |
| Backup tools or recovery infrastructure | Ability to read sources, restore, and permissions in recovery env |

Never disable MFA, permission checks, or audits to make an update "run smoothly" and then conclude security goals are met.

If exploitation indicators exist, patch deployment must coordinate with incident handling. A fix may block an exploit path without revoking exposed secrets or repairing tampered data.

## 9. Closure conditions: verifying runtime and full scope

### 9.1. Evidence required to prove completion

Completion criteria may require:

- Fix or replacement version satisfies advisory for exact product and branch.
- Artifacts, packages, or configs applied to in-scope objects.
- Serving processes, kernels, or components actively run the fixed state.
- Mandatory restarts, reboots, or activation steps completed.
- Appropriate checks no longer confirm vulnerable conditions in scope.
- Relevant functional and security property checks pass.
- Sources creating new instances no longer reintroduce the known flawed state.
- Unverified, unobservable, or excluded portions clearly stated.

Not every finding requires running live exploits. Version checks, config checks, vendor validation tools, or qualified professional assessment can be used. Methods must sufficiently support conclusions without exceeding authorized scope.

### 9.2. Cases commonly closed by mistake

| Case | Why insufficient |
| --- | --- |
| Package updated yet process not restarted | Serving instance may still have old component loaded |
| New kernel installed yet not rebooted when needed | Effective kernel may remain unchanged |
| Source library upgraded yet not built and deployed | Running artifact unchanged |
| One dependency upgraded yet another copy bundled | Does not cover all copies within the app |
| New image built yet nodes not replaced | Runtime still uses old image |
| Current nodes fixed yet template remains old | Autoscaling or recovery may recreate flawed objects |
| Canary passed | Does not prove remaining groups are handled |
| Scanner stopped reporting on one node | May lack scan rights, miss data, or have narrow scope |

For backported fixes, upstream versions may not change as simple scanners expect. Reconcile packages, builds, and vendor advisories rather than comparing one version string. If concluding a scanner false positive, save concrete grounds; do not ignore all alerts with the same name.

### 9.3. Clusters, offline nodes, and deployment sources

Offline assets lacking patch evidence must not vanish from scope. Determine if they still exist, can return, and pre-rejoin verification criteria.

If retirement is an accepted remediation form, prove it no longer serves traffic, holds no related permissions, and cannot be recreated by automation. Deleting a row from inventory is insufficient.

A service with 9/10 nodes patched must report exact completed parts and the remaining node. A high percentage does not prove the service met a full-coverage criterion.

### 9.4. Multiple closure forms must have distinct names

Outcomes such as these can be used:

- PATCHED_VERIFIED: fix is effective and verified.
- UPGRADED_VERIFIED: replacement version resolves issue and is verified.
- RETIRED_VERIFIED: scope retired under accepted conditions.
- NOT_AFFECTED: grounded basis exists that target is outside affected conditions.

MITIGATED, WAITING_VENDOR, or EXCEPTION_APPROVED must be tracked separately if software remains unpatched. Never use those labels to inflate patched asset counts.

Not-affected assessments must match exact product, configuration, and time. If a later change introduces exploitation conditions, re-evaluate old grounds.

## 10. Missing patches, EOL, and vendor dependencies

### No suitable fix yet

Under the example policy, no t_vendor yet means the patch clock has not started, yet exposure age and exposure-reduction deadlines still count from t_signal.

Records need:

- Exposure-reduction measures and verification outcomes.
- Residual risk and accountable owner.
- Re-evaluation milestones, vendor source tracking, and escalation triggers.
- Alternate approaches or disabling functions if risk cannot stay within permitted limits.
- How t_vendor will be determined when a fix appears.

Do not close findings merely because no patch exists. "No fix available" is a technical state; "permitted to continue" is a conditional governance decision.

### End-of-support components

If no supported fix branch exists, a migration deadline with an owner and separate criteria is required. Do not let EOL become an excuse to keep WAITING_VENDOR indefinitely.

Temporary measures must be monitored throughout transition. Adding an access restriction layer does not automatically prove every exploit path is addressed.

### External services

For SaaS or managed services, distinguish vendor-patched parts from customer-executed parts. Vendor evidence must map to exact products, tenants or scopes, timestamps, and handling type.

Do not treat a generic "updated" notice as proof every scope is complete. Configurations, agents, connectors, or integration versions managed by the organization still require review.

## 11. Change freezes, rollbacks, and exceptions

### Change freezes

A change freeze schedule does not automatically stop SLAs. Emergency handling mechanisms or authorized decisions are needed alongside exposure reduction and operational limits.

Waiting for maintenance windows must appear in work age and reports. If an agreement allows changing deadlines, keep both basis and history; never silently alter initial timestamps.

### Rollbacks

If a rollback returns runtime to an affected state, the finding is no longer considered fixed in current reality. Reopen or link a recurrence record per policy, keeping history and never granting a fresh window solely because a deployment changed.

In the example, rolling back an active rollout does not reset the original deadline. Verify protective measures, business impact, and next steps.

Exact times met or missed must be preserved. Do not delete prior verification runs, yet do not use them to prove post-rollback state.

### Exceptions

Exception records need scope, reason, residual risk, compensating controls, risk owner, approver, end date, and revocation triggers.

Separate technical outcomes from governance outcomes: unpatched software remains unpatched; exceptions explain conditions for continuing operations. Whether an external obligation permits that option must be determined from genuinely applicable grounds.

## 12. Scenario: shortened deadline and one node completing late

### 12.1. Context

An invoicing service gateway has four nodes in scope. Hypothetical advisory ADV-DEMO-01 affects the running version; a suitable fix was released before the organization received the notice.

Applying the illustrative policy above:

| Milestone | Event | Result |
| --- | --- | --- |
| D0 08:00 | Designated channel receives advisory, patch already exists | t_signal and t_patch_start are D0 08:00 |
| D0 08:45 | Triage confirms impact, rates P1 | Meets P1 triage limit; patch deadline is D3 08:00 |
| D0 12:00 | New evidence escalates risk to P0 | Deadline recalculated per shortening rule |
| D0 12:30 | Re-assessment complete and urgent responsibility assigned | Basis, scope, and handler exist |
| D0 13:30 | Exposure-reduction measure verified | Tracked separately from patching |
| D1 12:20 | Final node completes runtime verification | Full scope fixed, yet after deadline |

New patch deadline is the earlier of D3 08:00 and D1 12:00, which is D1 12:00.

Applying the separate shortening rule for the exposure-reduction clock: old P1 limit was D1 08:00; limit from P0 signal is D0 16:00. The measure verified at D0 13:30, so it met the exposure-reduction limit.

### 12.2. Per-node outcomes

| Node | t_installed | t_verified | Against D1 12:00 deadline |
| --- | --- | --- | --- |
| N1 | D1 08:30 | D1 09:00 | On time |
| N2 | D1 09:15 | D1 09:45 | On time |
| N3 | D1 10:00 | D1 10:40 | On time |
| N4 | D1 11:50 | D1 12:20 | 20 minutes late |

If using installation time alone, reports might state all four nodes were on time. Yet policy requires verified runtime, so N4 missed the deadline.

At the deadline, verified coverage was 3/4. After D1 12:20, technical state may be 4/4 fixed, while SLA results still record one item completed late.

### 12.3. Conclusions to keep separate

- Initial assessment completed within P1 limit.
- Risk escalated and deadline shortened with history.
- Exposure-reduction measure met its separate deadline.
- Full scope was patched and verified after D1 12:20.
- On-time completion commitment missed for N4.
- Causes of delay need analysis and conversion into concrete improvements.

Do not change the deadline to D1 12:20 to turn reports green. Nor drop the finding from overdue reports solely because it was resolved shortly afterward.

## 13. Evidence for patch SLAs

A verification record should contain:

1. Advisory source, receipt time, and impact basis.
2. Asset set, versions, owners, and scope-mapping history.
3. Policy, priority tier, deadlines, and grounded changes.
4. Fix availability per vendor source.
5. Exposure-reduction measures with verification checks and validity periods.
6. Patch source, deployed artifacts, or packages.
7. Runtime versions and states, restarts or reboots as needed.
8. Relevant technical, functional, and security check outcomes.
9. Unobserved parts, incomplete nodes, and exceptions.
10. Closure timestamp, closure form, and on-time or overdue result.

Example internal record:

~~~text
Work item: PATCH-RUN-042-N4
Advisory: ADV-DEMO-01
Asset: N4, invoicing service gateway
Affected state: recorded version and configuration
Priority history: P1 -> P0, with basis and timestamps

Signal received: D0 08:00
Vendor fix available: prior to D0 08:00
Effective patch deadline: D1 12:00
Installed: D1 11:50
Verified: D1 12:20

Technical result: PATCHED_VERIFIED
SLA result: LATE, 20 minutes
Mitigation: reference separate verification outcome
Evidence: advisory, artifact, runtime, check results
~~~

Values are illustrative, not results executed on a real system.

Evidence must tie to exact deployments. An old scan report or canary result does not substitute for N4's result. When using vendor or tool evidence, state scope and limits clearly.

Do not put credentials, server access tokens, or deployment secrets into shared reports. Reference protected sources safely when details are needed.

## 14. Metrics and avoiding misleading reporting

### On-time compliance rate

A cohort can include work units with deadlines in the period and confirmed in-scope:

~~~text
On-time completion rate
  = count of units with t_verified <= deadline
    / total applicable units with deadlines in period
~~~

If allowing alternate remediation forms, define clearly which types belong to the metric. Never call all of them "patched rate" when some targets were merely retired.

Example with 100 units due:

- 90 completed on time.
- 5 completed yet late.
- 3 still overdue.
- 2 lacking sufficient verification evidence and past deadline.

On-time rate is 90/100 = 90%. Verified completion rate is 95/100 = 95%, yet does not replace on-time results. Two units lacking evidence must not be dropped from the denominator solely to raise the rate.

### Supplemental metrics

- Overdue target counts by priority, service, and owner.
- Exposure age from t_signal, including time without a patch.
- Time waiting on vendor patch and handling time post-patch availability.
- Inventory coverage and freshness of runtime evidence.
- Exception counts, lifetimes, and compensating control effectiveness.
- Recurring findings from rollbacks, old images, or new deployments.
- Completion by critical assets, not just total counts.

Mean duration computed solely over closed items can mask very old open items. Retain incomplete groups and distributions by risk tier.

A CVE affecting 100 nodes and a CVE affecting 1 node are not the same measurement unit if counting only CVE IDs. Metrics must state whether they measure findings, vulnerability-asset pairs, services, or deployment groups.

### Technical status and commitment status

Currently fixed, completed on time, granted exception, and insufficient evidence are distinct facts. Dashboards should display them separately.

An exception may allow operating under restricted conditions, yet must not silently disappear from exposure or overdue reports. Contractual calculation and technical reality must stay clear.

## 15. Responsibility assignment and process verification

| Role | Illustrative responsibility |
| --- | --- |
| Vulnerability management team | Intake, scope reconciliation, priority coordination, and time tracking |
| Service / asset owner | Accountable for handling in scope, dependencies, and business impact |
| Development team | Upgrade libraries, rebuild artifacts, and verify application changes |
| Platform / operations team | Deploy, reboot, replace nodes, and update asset-creation sources |
| Security team | Assess exploitation indicators, mitigation, verification, and incident coordination |
| Risk owner / authorized party | Decide exceptions, limits, and continuation options |
| Vendor liaison | Track fixes, service scope, and external evidence |

Transferring a ticket to another team must not lose ownership or reset clocks. When accountability shifts, record the new owner and remaining work.

The SLA tracking system itself can be verified with scenarios:

- Repeated alerts do not reset t_signal.
- Opening tickets late preserves initial receipt milestone.
- Patches available prior to alert do not start counting from download time.
- Priority escalation shortens deadlines per rules.
- Passing canary does not close the entire cluster.
- Nodes lacking observability stay unverified.
- Rollback during handling does not grant a new window automatically.
- Expired exceptions trigger handling per policy.
- Deploying from old images links and handles findings accurately.

These scenarios confirm measurement and coordination capabilities. They do not replace verifying patches on real in-scope assets.

## 16. Common mistakes and fixes

| Mistake | Consequence | What must change |
| --- | --- | --- |
| Using CVSS alone for all deadlines | Ignores exploitation, reachability, and real impact | Combine context and save basis |
| Using ticket-open time as default start | Hides slow detection or assignment | Use receipt milestone per policy |
| Waiting for maintenance to start counting | Makes commitments meaningless | Clear calendar counting and urgent paths |
| Closing finding because no patch exists | Loses exposure-age tracking | Track mitigation, re-reviews, and alternate options |
| Closing upon install | Runtime may still run flawed version | Check activation and serving state |
| Patching only current nodes | Images or templates recreate flawed assets | Control deployment sources and new assets |
| One clean scan suffices | May lack rights or miss scope | Reconcile evidence sources and inventory |
| Rolling back then opening a new ticket | History and deadlines reset | Link findings and preserve timing rules |
| Recording mitigation as patched | Misreports risk reduction nature | Separate statuses and closure criteria |
| Reporting only closed counts | Hides long-backlogged and overdue items | Report due cohort, open age, and risk tiers |

## 17. Patch SLA specification practice

For a hypothetical invoicing service, build a policy with asset scope, signal sources, timestamps, priorities, deadlines, owners, and closure conditions.

Apply to three scenarios: patch already available when alert arrives; no patch yet while affected path exposes to untrusted zone; patch must roll back after canary. For each scenario, list clocks, exposure-reduction measures, unmet items, and evidence to collect.

Add a node created from an old image after the patching wave finishes. Define how to detect, link scope, and handle without hiding known-issue history.

A Security patch SLA has value when time is counted consistently, scope is not missed, and completion is proven on serving state. That commitment must yield real exposure reduction while keeping unpatched items, overdue items, and managed risks clear.
