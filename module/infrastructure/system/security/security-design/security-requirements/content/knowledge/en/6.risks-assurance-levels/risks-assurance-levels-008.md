# Selecting Control Levels by Risk

## 1. Goal of Risk-Based Control Selection

**Selecting control levels by risk** means determining protection mechanisms, application scope, strictness of enforcement conditions, and required evidence levels to bring risk within acceptable bounds. Decisions must stem from specific assets, actions, threats, and impacts.

A public product catalog page must allow convenient reading while preventing unauthorized content tampering and resource abuse. A bulk order export feature must control who may export, which tenant's data is included, exposure volume, and how results are downloaded. An admin privilege-granting feature must protect both operator verification and the scope of granted permissions.

You cannot apply the exact same set of conditions to every action and assume risk is balanced. Nor should you just count security tools: three controls that do not affect the attack path may be less effective than one control enforced at the right boundary.

In this lesson, the required output is an implementable, verifiable decision:

> For the identified asset and risk scenario, which controls must the system enforce, where, under what conditions, how must failures be handled, and what evidence is needed to accept residual risk?

This bridges threat modeling to specifications for authentication, authorization, data protection, logging, and recovery across the development lifecycle.

## 2. Concepts to Distinguish

| Concept | Meaning in Control Selection Decisions |
|---|---|
| Assets and protection objectives | Data, functions, permissions, or evidence needing confidentiality, integrity, or availability |
| Threat | Actor or event capable of causing undesired behavior on assets |
| Vulnerability | Condition enabling the threat to materialize, e.g., missing permission check on direct download |
| Risk | Combination of likelihood and consequences for objectives, plus assessment uncertainty |
| Control | Technical or organizational mechanism altering likelihood, impact, or event-handling capability |
| Residual risk | Risk after accounting for controls actually in effect |
| Assurance level | Substantiated confidence that requirements and controls work within the assessed scope |

**Control level** and **assurance level** are related but distinct. Control level answers what the system must do; assurance level answers what basis supports believing the system actually does it.

For example, requiring tenant permission checks on all download paths is a control requirement. Inventorying access paths, running cross-tenant tests, reviewing design, and verifying deployment configs are activities producing evidence of that control's effectiveness.

A documented yet unimplemented mechanism only changes target risk. It must not be used to lower current residual risk ratings.

## 3. Preparing Inputs Before Selecting Levels

### 3.1. Identifying Assets, Actions, and Boundaries

Assess by the tuple **asset – action – subject – context**, rather than labeling an "entire application high risk." One system can contain multiple actions with differing requirements.

| Input | Questions to Answer |
|---|---|
| Assets and data classification | Which content is sensitive, which permissions have high impact, which evidence must be kept? |
| Subjects and identities | Do users, admins, services, or partners perform the action? |
| Action | Read one object, edit, approve, bulk export, grant permissions, or recover? |
| Scope and scale | Can one record, one tenant, or multiple tenants be affected? |
| Trust boundaries | Does data traverse browsers, APIs, background jobs, file stores, and recipients? |
| Exposure | Who can reach the processing path and what conditions are required to exploit? |
| Current controls | Which mechanisms exist, where, and is effectiveness proven? |
| Limits and obligations | What are mandatory conditions, risk appetite, tolerance, and decision authority? |

Risk appetite is the orientation on types and levels of risk an organization is willing to retain in pursuing goals. Specific tolerances and limits determine when remediation or escalation is required. Mandatory conditions must remain separate; teams cannot drop them solely due to a low risk score.

### 3.2. Writing Scenarios Instead of Listing Vulnerabilities

A scenario can follow the structure:

> Due to weakness X, subject Y could perform action Z on asset A, leading to consequence B within scope C.

Example:

> Because the export job takes tenant from a caller-supplied field, an employee of tenant A can generate a file containing B's orders, causing bulk data disclosure via the result download path.

This scenario shows controls do not belong solely in the intake API. Examine job creation, worker identity, data queries, result storage, and download paths.

### 3.3. Assessing Impact, Likelihood, and Uncertainty

For impact, consider loss of confidentiality, unauthorized modification, disruption, and loss of investigative capability. For likelihood, examine reachability, exploit conditions, initial privileges, and existing control effectiveness.

Do not use a single technical vulnerability score as the entire business risk assessment. A low-privilege flaw allowing whole-tenant export may need different priority than a similar flaw affecting only public aggregate data.

If using a low–medium–high matrix, align definitions and timeframe. Ordinal scores support decisions; they are not probabilities or monetary losses. Preserve scenarios and rationale rather than saving only final scores.

Uncertainty is also an input. Incomplete inventory of download paths or unverified worker permissions does not mean those paths are safe. Gathering more evidence or narrowing scope may be needed before deciding appropriate control levels.

## 4. Selecting Controls by Effect on the Scenario

### 4.1. Four Complementary Effect Groups

| Group | Primary Effect | Example | Caveat to Remember |
|---|---|---|---|
| Preventive | Blocks unauthorized actions or lowers likelihood | Object-level authz, proper auth, state and input constraints | May miss enforcement paths or suffer misconfiguration |
| Detective | Recognizes actions, discrepancies, or lost control effectiveness | Audit events, anomalous access alerts, config reconciliation | Detection does not recall already disclosed content |
| Responsive and containment | Reduces scope and duration of impact post-detection | Session revocation, job termination, permission disablement, path isolation | Requires authorized humans or automation and tested processes |
| Corrective / Recovery | Restores functions and data to right state post-incident | Restoring data, permissions, keys, and configs from trusted sources | Copies may fail or resurrect revoked permissions |

Combining groups addresses different stages of the same scenario. However, do not portray one group as completely replacing another without analyzing impact.

For instance, adding bulk-download alerts does not fix a bug allowing reading another tenant's file. Storage encryption does not stop an app from decrypting and returning data to the wrong user. For this scenario, permission checks at proper boundaries remain critical.

### 4.2. Enforcement Location Matters More Than Mechanism Name

Saying "has authorization" does not specify where permissions are checked. If the UI hides a button while the API accepts direct requests, the control fails to cover the attack path.

For background jobs, the API checking permissions at enqueue time is insufficient to assume everything afterward remains permitted. Define permission validity at execution, output generation, and download. If permissions change while queued, design must specify policy behavior.

For state-changing actions, examine both pre-action conditions and write-time state. Concurrent requests can bypass checks done only in isolation. Controls must tie to transaction boundaries or appropriate consistency mechanisms.

### 4.3. Avoid Common Dependencies Defeating Multiple Layers

A system with multiple check steps that all trust one caller-supplied tenant field can fail the exact same way. Likewise, sharing one over-privileged account across app, worker, and backups expands blast radius on compromise.

When increasing control levels, consider separating identities, narrowing privileges, limiting data, and building checks with independent bases. "Adding another layer" only helps if it addresses a failure or attack path inadequately controlled by others.

## 5. Using Internal Levels to Structure Decisions

A project may define internal level names for consistent discussion. The table below is an **illustrative lesson model**, not tiers of any external standard or certification.

| Selection Dimension | M1 — Foundational | M2 — Enhanced | M3 — Stringent for Critical Actions |
|---|---|---|---|
| Applicability | All relevant minimum requirements apply, even for low-risk features | Raised requirements as sensitive data, exposure, or impact grows | Focused on broad-scope, high-privilege, or hard-to-recover actions |
| Authentication | Matches public vs. subject-identification needs | Raises verification level for sensitive actions or contexts | Specifies freshness and verification strength, covering credential re-issuance paths |
| Authorization | Checks action and resource at trust boundaries | Adds tenant, purpose, state constraints, and scope limits | Restricts privileges; may require independent approval and single-use controls |
| Data | Processes only approved fields and scope | Minimizes exported data, separates stores or key usage rights with rationale | Strictly limits bulk scope and copies; tightly controls export rights |
| Logging and response | Essential events present, secrets protected, investigable | Scenario-based alerts, defined detection and revocation time limits | Guarantees evidence for critical actions; tests collection loss and containment |
| Recovery | Plan matches function and data | Measurable recovery targets, key dependencies tested | Drills permissions, keys, revocations, and wide-impact failures |
| Evidence | Verifies requirements, configs, and basic relevant cases | Negative testing, multi-boundary, and dependency failures | Deep review, adversarial testing, and independence commensurate with decision |

M2 and M3 layer relevant requirements atop mandatory baselines. They do not mean applying every cell in the table to every endpoint. Public reads do not need step-up login, yet the edit path for that content may require strong protection.

Choose levels per property and action. A public status page has low confidentiality needs yet potentially high integrity and availability needs. Averaging across the three properties could mistakenly weaken controls for a critical impact.

Measures like two-person approval also need rationale. They fit granting special privileges or high-consequence changes, yet should not become mandatory friction for routine tasks without addressing a matching risk.

## 6. Process for Selecting and Tailoring Controls

### Step 1: Preserve Mandatory Conditions

List foundational requirements, applicable obligations, and non-waivable boundaries—for example, never allowing tenant A users to read B's orders. Low exploitability ratings do not permit dropping this condition.

### Step 2: Select Scenarios to Address

Identify assets and actions with notable impact, then describe attack or failure paths. Prioritize by impact, likelihood, and uncertainty, considering blast radius and shared dependencies.

### Step 3: Formulate Options with Clear Effects

For each proposed control, state which part of the scenario it prevents or reduces. Note enforcement locations and uncovered paths.

Example for cross-tenant export:

| Option | Practical Effect | Selection Notes |
|---|---|---|
| Only hide export button for unauthorized users | Reduces accidental UI actions | Does not control direct API calls |
| Encrypt result storage | Protects some out-of-app reads per key design | Does not stop worker generating wrong-tenant file or app serving wrongly |
| Check permissions at API and bind authenticated tenant to job | Reduces unauthorized job creation | Still must check data sources and permissions in later steps |
| Scope worker and queries to authorized bounds; check downloads | Covers background processing and delivery paths | Matches scenario if permissions, states, and boundaries are verified |
| Add anomaly logs and alerts | Supports abuse detection and investigation | Supplements authorization controls; does not replace blocking bad access |

### Step 4: Compare Effectiveness and Side Effects

Consider implementation cost, latency, operational load, UX, and new dependencies. Controls that push operators to work around them are hard to sustain effectively.

Still, low cost does not make an option failing mandatory conditions acceptable. If a full solution is temporarily unfeasible, shrink export scale, restrict enabled user groups, use less sensitive data, or hold the feature.

### Step 5: Write Requirements and Acceptance Criteria

Translate options into mandatory behaviors: who, on which resource, under what conditions, within what limits, failure behavior, and verification method. Specify evidence requirements alongside functional requirements.

### Step 6: Assess Residual Risk and Decide

Once implementation evidence exists, reassess residual risk. If exceeding limits or lacking evidence, reduce scope, remediate further, or escalate per authority. If accepted, record owner, assumptions, validity conditions, and reassessment triggers.

## 7. Applying to an Order Management Platform

Suppose a multi-tenant system has a public catalog, internal orders, data export, and permission administration. The table illustrates per-action selection instead of applying one uniform level across the product.

| Action | Priority Impact | Selected Controls and Rationale | Key Evidence |
|---|---|---|---|
| Read published catalog | Content tampering and disruption; confidentiality of approved parts is low | Separate public output from internal fields, protect write paths, rate/resource limits | Drafts and internal fields absent; readers cannot modify |
| Read single order | Customer info leak or wrong-tenant access | Auth, object- and tenant-level authz, protect attachment downloads | Swap subjects, orders, tenants, and file links |
| Bulk export orders | Large-scale exposure across multiple stages | Dedicated export rights, scope limits, narrow worker rights, file controls, export evidence | Test create–run–download, mid-queue permission changes, legacy APIs, result store |
| Grant admin privileges | Privilege escalation or full-tenant takeover | Step-up verification, grant permission checks, cap grantable rights, independent approval if policy requires | Test self-grant, post-approval edits, replay, and recovery paths |
| System recovery | Data loss or resurrecting revoked rights | Restore data alongside permissions and keys; reapply revocations before serving | Timestamped drills, post-restore permission and state checks |

Export feature risk does not equal the sensitivity of a single record. Volume, copyability, and file lifetime expand blast radius—justifying volume caps, result expiration, and re-download checks.

Similarly, granting permissions can create indirect impact far exceeding the admin screen's own data. Evaluate what the newly granted privileges enable and which assets they reach.

## 8. Specifying Concrete Requirements for Chosen Levels

Thresholds below are **illustrative values of a hypothetical project**, requiring decisions based on actual impact and operational capacity. They are not universal defaults.

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| RC-01 | Public catalog API fetches only approved versions and returns permitted fields; anonymous readers hold no write or publish-state change rights. | Test drafts, new internal fields, write methods, and export paths; no out-of-scope content or unauthorized changes. |
| RC-02 | Every order read or file download must check identity, action, resource, and tenant server-side; do not trust caller-supplied IDs alone. | Test wrong roles, wrong tenants, and swapped file references across all inventoried paths. |
| RC-03 | Export jobs must retain server-established authorization scope; workers may only read/write assets needed for that scope and never accept expanded scope directly from unverified input. | Tamper with job messages, filter parameters, and tenant; worker rejects or enforces bounds without leaking out-of-scope data. |
| RC-04 | Where policy mandates independent approval for high-privilege grants, approval must bind to recipient, permission, tenant, and content version; content changes invalidate prior approval. | Test prohibited self-approval, changing recipient/rights post-approval, replaying approval, and concurrent submissions; no grants outside approved content. |
| RC-05 | Prior to high-privilege grant actions, the session must meet approved step-up verification performed within at most 5 minutes. | Insufficient sessions, expired verifications, cross-session evidence, and direct API calls fail to complete the action. |
| RC-06 | Export results may only be downloaded within 10 minutes of creation and must recheck current downloader rights per policy; knowing file ID alone does not suffice. | Test expiration, different account, different tenant, revoked rights, and old links; no unauthorized content returned. |
| RC-07 | Before serving export content, the system must durably log an event with subject, scope, request acceptance outcome, and correlation ID; final outcomes must be logged or reconciled. | Inject logging failure before download; content withheld. For started operations, final outcome is determinable or flagged for reconciliation. |
| RC-08 | Logs, traces, and error messages must not contain tokens, credentials, key material, or plaintext order contents; remaining references are protected for investigation purposes. | Send synthetic marker data through success and error paths; inspect operational outputs and log store access rights. |
| RC-09 | After admin privilege revocation, actions relying on that right must stop being accepted within 60 seconds across managed enforcement points and caches. | Test across sessions, APIs, workers, and service replicas; past deadline, revoked privileges fail. |
| RC-10 | Under approved serving-store loss scenarios, restore core functions within 60 minutes and achieve max 15-minute data loss, including permissions, keys, and needed dependencies. | Drill from defined incident timestamp; verify restored data, active permissions, and functional capability. |
| RC-11 | When permissions or approval status cannot be determined, the action must be denied or queued per error contract; never default to allow. | Disrupt dependency services, omit data, and test expiration errors; no privileges or content granted contrary to policy. |
| RC-12 | Exceptions to this control set must state scope, residual risk, compensating controls, authorized approver, and expiration date; no auto-expansion or auto-renewal. | Test incomplete records, wrong scope, and expired items; rejected as valid decisions at release or operational gates. |

The 60-minute target in RC-10 is **RTO**, time to restore function under specified scenarios. The max 15-minute loss window is **RPO**, recovery point objective. Having a backup schedule does not substitute for evidence of actually restoring to this mark.

RC-05 does not imply all extra verification forms are equal. Policy must define accepted mechanisms, threat resistance, session protection, and credential re-issuance workflows. Entering the same secret type twice does not constitute two independent factors.

RC-06 governs result download; it does not automatically purge files from all copies after 10 minutes. Access limits, file retention, and copy deletion deadlines must be specified separately. If data retention is needed for investigation, storage and access rules must also be defined.

RC-09 must specify how permissions in use by long-running jobs are handled. A revocation timeframe is meaningless if only the admin screen updates while workers continue using old privileges indefinitely.

## 9. Documenting Decisions to Avoid Gut-Feel Choices

A decision should retain both rationale for selection and unresolved elements so future teams know why a control exists and what invalidates the decision.

| Field | Content to Record |
|---|---|
| Asset and scenario ID | Tuple of asset, subject, action, attack path, and impact |
| Decision bounds | Mandatory conditions, relevant appetite, and delegated authority |
| Options considered | Viable measures, effects, and reasons insufficient options were rejected |
| Selected control set | Enforcement points, policies, limits, and failure behavior |
| Assurance requirements | Inspection scope, depth, assessor roles, and required evidence |
| Current vs. target | Proven controls, still-planned controls, and corresponding risk levels |
| Residual risk | Remaining attack or failure paths, assumptions, and uncertainty |
| Accountability and timeline | Risk owner, control owners, decision-maker, and review conditions |

The example below is an illustrative record in proposed state, not an active approval:

```yaml
decision_id: CONTROL-SELECTION-ORDER-EXPORT
decision_status: proposed
asset: tenant_order_dataset
action: bulk_export
scenario: cross_tenant_disclosure_through_background_export
mandatory_boundary: no_cross_tenant_access
selected_requirements:
  - RC-02
  - RC-03
  - RC-06
  - RC-07
  - RC-08
enforcement_points:
  - export_request_api
  - job_authorization_and_worker
  - scoped_data_query
  - result_storage_and_download
required_evidence:
  - negative_authorization_tests_across_tenants
  - job_message_tampering_tests
  - permission_change_during_job_tests
  - audit_storage_failure_tests
  - deployed_service_permissions_review
residual_risk_review:
  includes_compromised_authorized_account: true
  includes_bulk_export_abuse: true
approval: required_before_production_activation
review_triggers:
  - new_export_channel
  - expanded_dataset
  - changed_worker_identity_or_permissions
```

Having a test checklist should not be mistaken for having passing results. Records must point to real evidence before moving from proposed to confirmed decision. References and IDs in the example serve only for explanation and do not require creating extra config files.

## 10. Selecting Matching Verification Depth

### 10.1. Verifying Behavior and Boundaries

For a control, consider these test groups:

| Verification Group | Purpose | Example |
|---|---|---|
| Positive | Authorized users still complete valid functions | Staff permitted to download orders of their own tenant |
| Negative | Subjects missing conditions cannot execute | Same user but different order, tenant, or action |
| State boundaries | Controls hold across changing deadlines, rights, or states | Expired verification, permission revoked while queued, post-approval edits |
| Alternate paths | No side paths bypass conditions | Legacy APIs, file URLs, background jobs, support pages, and admin tools |
| Dependency failures | Failures do not fail open | Permission service unresponsive, missing approval proof, event logging failure |
| Concurrency | Racing requests do not breach limits | Reusing same approval, updating rights mid-execution, download post-revocation |
| Operations and recovery | Real configs and post-incident states comply | Worker privileges, caches, restoring permissions and keys from copies |

For high-impact scenarios, verification may require assessors independent of implementation and threat-driven adversarial tests. Independence level and scope must be specified in decisions rather than merely writing "reviewed."

### 10.2. Defining Conditions Keeping Evidence Valid

Test results must tie to version, configuration, environment, and processing-path set. One passing test run does not cover subsequently added features.

Distinguish:

- Evidence that policy is written accurately.
- Evidence that code enforces policy accurately.
- Evidence that configs and rights in the serving environment match design.
- Evidence that mechanisms keep working under failures or state changes.

Assurance level must reflect what was actually inspected. If CSV export or operator accounts remain unexamined, do not conclude all data paths are protected solely from main API tests.

## 11. Weighing Costs and New Risks Created by Controls

Controls also carry dependencies and failure modes. Risk-based selection evaluates them so fixing one issue does not create a larger problem elsewhere.

| Choice | Expected Benefit | Additional Controls Needed |
|---|---|---|
| Step-up verification before sensitive actions | Reduces some session or credential abuse paths | Credential re-issuance, support for lost devices, failure handling of verification service |
| Independent approval | Reduces single-actor authority over major actions | Real independence, content binding, replay defense, operations when approver is absent |
| Export volume limits | Reduces single-operation scope and resource cost | Many small requests can exceed total limits; consider suitable windows and cumulative scopes |
| Separating service and key rights | Narrows blast radius when one identity is compromised | Provisioning, revocation, dependency tracking, and restoring required rights |
| Strict logging | Increases investigation and detection capability | Data leakage via logs, storage volume, collection loss, and evidence-tampering rights |
| Relying on centralized authorization | Consistent policies and easier management | Latency, availability, cache freshness, and behavior when unavailable |

For example, if evidence must be logged before export yet the central monitoring store might suffer outages, architecture may need durable local staging designed for forwarding and reconciliation. Specify capacity limits, latency, access rights, and stop points when guarantees break. Do not substitute unreliable temporary logging while claiming compliance.

If an option's cost is excessive, revisit objectives and scope: export fewer fields, restrict enabled groups, shorten result retention, or hold high-risk actions. Adjustments must alter real exposure rather than merely downgrading risk labels on paper.

## 12. Full Traceability Example Through Export Flow

A user authorized to export tenant A's orders submits a request. A job runs minutes later, generates a file in storage, and returns a download reference.

1. **At creation request:** system authenticates user, checks export permission, and sets tenant and dataset from trusted context. Request cannot self-expand to tenant B.
2. **At job message:** authorization scope has verified provenance and integrity protection. Do not trust every queue field merely because it is an internal system.
3. **At worker:** service identity holds only needed rights; data sources and queries stay scoped. System handles permission changes per specified policy rather than assuming creation-time rights last forever.
4. **At result file:** file binds to scope and job, excluding fields outside the approved set. Direct store access cannot bypass authorization checks.
5. **At result download:** verify subject, current permissions, scope, and expiration. Unguessable references do not replace these checks.
6. **At logging and response:** events correlate stages without logging plaintext. On signs of abuse, jobs can be stopped, downloads blocked, or permissions revoked per chosen authority and deadlines.
7. **At retention and recovery:** expired results follow policy; restored backups do not re-expose revoked files or permissions to serving paths improperly.

Even after this control set, risk may remain from compromised legitimate accounts or insider abuse. Residual assessment must examine export scale, cumulative limits, extra verification where apt, detection, and containment actions. Do not conclude "authorization exists so export data risk is zero."

The critical link is: each selected control addresses a concrete harm path, has an enforcement location, and produces corresponding evidence. Uncovered areas are recorded as residual risk for treatment or properly authorized decision.

## 13. Monitoring Effectiveness and Adjusting Levels

Initial decisions must be revisited when adding data types, opening new APIs, changing worker identities, increasing volume, or altering result delivery. Incidents, failed tests, and prolonged exceptions also trigger reassessment.

Helpful metrics include uninventoried access paths, testing gaps, revocation latency, missing events, recovery drill outcomes, and overdue exceptions. Interpret them alongside impact and scope—never sum into a single "safety score" that hides a critical failure.

Zero detected incidents do not prove controls are effective. Attack paths might simply remain untried or visibility insufficient. Combine operational metrics with proactive evidence of protection mechanisms.

When raising levels, specify which risk or gap demands it. When lowering levels, prove changes in exposure, impact, or evidence suffice to keep the decision within bounds. Mandatory conditions must still be met.

## 14. Common Mistakes

| Mistake | Why It Is Insufficient | How to Clarify |
|---|---|---|
| Every feature uses the same level | Ignores actions, scale, and properties needing protection | Select by asset, action, subject, and context |
| High risk means adding more tools | Tools may miss the actual harm path | Tie controls to concrete effects and enforcement points |
| Encryption alone protects data | App can still return plaintext to wrong user | Check identity, object, tenant, and export paths |
| Having logging replaces preventive controls | Evidence cannot recall disclosed data | Distinguish prevention, detection, containment, and recovery |
| Checking only at UI or first API | Workers, direct files, and legacy APIs may bypass | Inventory and verify entire relevant flow |
| Planned controls counted as active | Current risk gets underestimated | Separate implemented, evidenced, and target states |
| Having tests equals sufficient assurance | May miss real configs, error paths, and concurrency | Tie evidence to version, environment, and scope |
| Weakening controls to meet release dates | Exposure unchanged while limits bypassed | Narrow features or make proper authorized risk decisions |

## 15. Required Outputs After Selection

Security requirements authors must deliver:

1. **Risk scenarios:** assets, actions, actors, weaknesses, impacts, and blast radius.
2. **Selection rationale:** mandatory conditions, appetite, likelihood/impact assessments, and uncertainty.
3. **Control set:** effects, locations, permissions, contexts, limits, and failure behaviors.
4. **Verifiable requirements:** for authentication, authorization, data, logging, response, and recovery where relevant.
5. **Evidence plan:** positive, negative, state, alternate-path, dependency-failure cases, and needed independence.
6. **Residual risk decisions:** unresolved elements, owners, authority, deadlines, and reassessment triggers.

Selecting control levels by risk focuses resources on paths capable of causing real harm and conditions that must hold firm. When every choice links to requirements, architecture, and evidence, teams can explain why chosen protection fits and what must change when risks shift.
