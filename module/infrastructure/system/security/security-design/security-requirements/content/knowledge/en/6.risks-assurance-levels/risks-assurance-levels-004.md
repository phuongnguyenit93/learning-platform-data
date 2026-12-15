# Risk Appetite

## 1. What Is Risk Appetite?

**Risk appetite** is the orientation regarding the types and levels of risk an organization is willing to pursue or retain when pursuing its objectives. In information security, this orientation helps answer: to achieve business or operational objectives, which uncertainties is the organization willing to face, at what levels, and under what conditions?

For example, a collaboration platform might accept the risk of delayed statistical report updates to cut operational costs, yet have a very low appetite for one tenant's documents being read by another tenant. Both functions belong to the same product but require different operational limits, controls, and evidence levels.

Risk appetite is not an incident quota that teams are permitted to cause. Nor is it a blanket approval to bypass controls. It is the basis for setting limits, choosing risk treatments, and identifying cases requiring escalation.

In the security requirements module, the role of risk appetite is to link organization-level objectives with concrete decisions on authentication, authorization, data protection, logging, and recovery. Saying "we have a low appetite for data leaks" only becomes useful when translated into protection scopes, release conditions, and verification criteria.

## 2. Distinguishing Related Concepts

Organizations may use terminology differently. When writing requirements, align internal definitions and mappings across levels. This lesson uses the following distinctions:

| Concept | Working Meaning | Typical Question |
|---|---|---|
| **Risk capacity** | The level of impact or exposure an organization can bear before severely threatening viability or critical objectives | If the risk materializes, can the organization still continue operating? |
| **Risk appetite** | Types and levels of risk the organization is willing to retain in pursuing objectives, within permitted boundaries | Which types of risk are we proactively willing to face? |
| **Risk tolerance** | Specific margin or limit for an objective, risk type, or outcome | How much deviation triggers intervention or escalation? |
| **Operational limit** | Rules or thresholds applied operationally to keep exposure within approved bounds | When to block actions, narrow scope, or alert? |
| **Risk acceptance** | Authorized decision for a specific risk, within defined scope and duration | Who accepts this residual risk and based on what evidence? |

Having capacity does not mean the organization wants to exhaust that capacity. A business may have enough resources to recover from a major incident yet still choose a very low appetite for incident types that destroy customer trust.

Conversely, stating a high appetite does not increase actual capacity to absorb loss. Decisions must simultaneously weigh resources, applicable obligations, risk concentration, and hard-to-recover consequences.

### 2.1. Example Moving from Orientation to Limits

- **Objective:** enable customers to access project documents reliably and with proper permissions.
- **Appetite:** very low for cross-tenant document disclosure; willing to retain a small, assessed risk of brief disruption to balance costs.
- **Tolerance:** defines maximum outage impact for core functions and conditions requiring escalation when unmet.
- **Operational limits:** deny requests where permissions cannot be determined; block release when confirmed cross-tenant access paths remain; alert when recovery tests miss targets.
- **Specific acceptance:** an authorized party reviews a temporary workaround with documented scope, compensating controls, expiration date, and residual risk.

Mandatory obligations and non-waivable conditions must be recorded separately. A project manager cannot invoke an appetite statement to exceed authority or ignore applicable obligations.

## 3. Define Risk Before Saying High or Low

### 3.1. Describing via Scenarios

A statement like "API risk is high" is too broad for decision-making. Describe at least:

> Due to condition or weakness X, actor or event Y could cause action Z on asset A, leading to consequence B for objective C.

Example:

> Because the file download flow does not verify tenant membership at access time, a user from tenant A could change the file ID to download B's documents, disclosing project contents and undermining trust in data isolation.

This description identifies asset, attack path, and impact. Only from there can we determine where the risk falls under approved appetite and which controls are required.

### 3.2. Multi-Dimensional Impact Assessment

| Impact Dimension | Questions to Ask |
|---|---|
| Confidentiality and privacy | Who could learn which data; how broad is the affected group or customer scope? |
| Integrity | Who could alter data, configuration, permissions, or evidence; which business decisions could go wrong? |
| Availability | Which functions stop, for how long, and what recovery paths or workarounds exist? |
| Financial and operational | What are direct costs, staff time, process disruption, and recovery resources? |
| Trust and customer relations | What are the consequences for product commitments and ongoing collaboration? |
| Applicable obligations | Are there mandatory conditions that cannot be overridden by ordinary internal decisions? |
| Concentration | Could one bug affect a single object or many tenants and services simultaneously? |

Do not average scores to erase an out-of-bounds impact. A risk with low estimated probability yet consequences that halt operations still requires separate review.

### 3.3. Assessment Scope Must Be Clear

Appetite may apply at organization, product, feature, or risk-category level. A project should not set a broader acceptance level than higher-level guidance unless delegated.

Document environment, data, user groups, timeframe, and assumptions. A test using only synthetic data in an isolated environment may warrant a different decision than a feature serving live customer data. When scope changes, prior conclusions must be revisited.

## 4. Writing Usable Appetite Statements

### 4.1. Minimum Components

A useful statement should include:

1. **Supported objective:** increasing serviceability, shortening time to market, or protecting a critical commitment.
2. **Risk category:** data disclosure, unauthorized modification, disruption, loss of investigative capability, or supplier dependency.
3. **Acceptance orientation:** very low, low, bounded, or willing to experiment within which bounds.
4. **Boundaries:** data, customers, features, and environments in scope.
5. **Limits and escalation conditions:** when remediation, scope reduction, or halting related activity is required.
6. **Owner, authority, and review timing:** who decides, who monitors, and when updates are mandatory.

"Low appetite" can be a starting point for discussion, yet is insufficient as an acceptance criterion. It must be translated consistently into tolerances, limits, and requirements.

### 4.2. Example Statements by Risk Category

| Risk Category | Illustrative Statement | Decisions to Derive |
|---|---|---|
| Cross-tenant document disclosure | Very low appetite because data isolation is a core product commitment | All read and export paths must check scope; confirmed cross-tenant bug is a release blocker |
| Administrative privilege takeover | Very low appetite for admin actions not tied to identity and proper verification evidence | Step-up authentication, permission limits, logging, and recovery path testing |
| Aggregate reporting disruption | Willing to accept bounded delayed-update risk if transactions are unaffected and clearly indicated | Isolate reporting from core flows; set delay thresholds, alerts, and handling procedures |
| Loss of audit evidence | Low appetite for gaps making permission changes or data exports uninvestigable | Reliable event storage, collection-loss detection, and controls on evidence-write failure |
| New feature experimentation | Willing to test in isolated scope with bounded exposure and rollback capability | Limit audience, data, duration; set stop criteria and re-evaluate before expansion |

Accepting uncertainty in experiments does not mean using real data outside approved scope. Distinguish the benefits of experimentation from consequences the organization is willing to bear if assumptions fail.

### 4.3. Separating Mandatory Conditions from Improvement Targets

An organization may set a mandatory condition that all document access must be authorized server-side. Simultaneously, it has a target to increase test coverage or shorten bug detection time. Unmet improvement targets do not automatically permit waiving mandatory conditions.

Likewise, very low appetite is not a promise that incidents will never occur. In practice, it means stricter control and evidence requirements, tighter exposure limits, and clear authority when uncertainty or discrepancies arise.

## 5. Assessing Risk to Compare Against Appetite

### 5.1. Inherent, Current, and Target Risk

**Inherent risk** describes risk prior to the control set under consideration. Explicitly state which controls were assumed absent, because assessing "no controls whatsoever" rarely reflects a viable architecture.

**Current residual risk** is risk after implemented controls, evaluated by current evidence of their effectiveness. **Target residual risk** is the expected level after incomplete treatment plans.

Do not treat target risk as if it were the existing state. A roadmap line saying "will add tenant checks" does not prove the current API prevents unauthorized access.

Assessment records should separate:

| Element | Question to Answer |
|---|---|
| Scenario and assets | Who can cause what event, affecting which data and objectives? |
| Existing controls | Which mechanisms are actually running and in what scope? |
| Evidence and gaps | What test results, runtime configs, and observations exist; what remains unknown? |
| Current residual risk | After proven controls, how are likelihood and impact assessed? |
| Treatment plan | What gets fixed, what gets narrowed, who does it, and when does it finish? |
| Target risk | Expected post-treatment level, under what assumptions? |
| Comparison with limits | Within delegated bounds, requires escalation, or violates mandatory conditions? |

### 5.2. Preserving Scale Meaning

If using low, medium, and high levels, define them with examples and impact criteria. If using a likelihood–impact matrix, align on timeframe and ranking rules.

Ordinal labels carry no inherent arithmetic meaning. Multiplying 4 by 5 may be an organizational prioritization convention, yet the product 20 is neither loss value nor incident probability. Nor should you sum scores across risks and treat the sum as expected loss.

A single matrix threshold can miss differences across risk types. Data disclosure risk and delayed reporting risk might share a "medium" label yet sit in two different appetite zones.

### 5.3. Quantitative Estimates Do Not Replace Large-Impact Assessment

A simple model might use:

```text
Annual expected loss
    = Estimated annual event frequency
      × Estimated average loss per event
```

Purely hypothetical example:

| Scenario | Assumed Frequency | Assumed Loss per Event | Model Expected Loss |
|---|---|---|---|
| Many minor outage incidents | 0.5 events/year | 200 million VND | 100 million VND/year |
| Rare high-impact incident | 0.01 events/year | 10 billion VND | 100 million VND/year |

Equal expected values do not make the two scenarios equivalent. The second incident might exceed risk capacity or category limits. Event frequency must also not be arbitrarily interpreted as the probability of at least one event without an appropriate model.

Numbers in examples are not empirical statistics. When using real data, document sources, uncertainty intervals, assumptions, and confidence. Do not pick an ostensibly precise number to mask a lack of data.

### 5.4. Examining Cumulative Risk and Dependencies

Multiple minor exceptions may all rely on one identity provider, one key management system, or one admin account. When a shared dependency is compromised, total impact can far exceed individual assessments.

Holistic reviews must search for common dependencies and avoid double-counting the same scenario. A vulnerability in a library used by ten services does not automatically mean ten independent events. Conversely, each team locally accepting a piece of risk can obscure product-wide exposure.

Seeing no incidents does not prove low risk. The system might not have been attacked yet, visibility might be insufficient, or behavior might have gone undetected. Control and detection evidence must be reviewed alongside incident counts.

## 6. Example Translating Appetite into Product Limits

Suppose a platform stores and shares documents by tenant. Reading, updating, and exporting documents are core; usage statistics dashboards are supporting. All values below are illustrative project decisions.

| Risk Category and Appetite | Tolerance or Decision Condition | Derived Operational Limits |
|---|---|---|
| Very low for cross-tenant disclosure | Do not approve feature release while confirmed unresolved cross-tenant read paths remain | Test authorization across reads, downloads, exports, background jobs; on live systems, contain affected paths immediately upon finding |
| Very low for admin privilege takeover | Privileged actions must tie to identity, permissions, and defined verification levels | Enforce step-up auth, action-level permissions, and credential re-issuance checks |
| Low for loss of export audit evidence | Do not begin export unless the request event is durably recorded in designated storage | Block before returning content if logging fails; monitor and reconcile export outcomes |
| Bounded for core function outage | 60-minute recovery target and max 15-minute data loss per approved scenario | Backups, dependency protection, and drills; missing targets requires remediation or authorized decision |
| Broader for statistics dashboard delay | Up to 24-hour data lag acceptable if unused for authorization or transactions | Display data timestamp, early alerting, and isolate statistics flow from core path |

**RTO — recovery time objective** defines the time allowed to restore functions under specified conditions. **RPO — recovery point objective** defines acceptable data loss expressed as a time window upon recovery. In the example, 60 minutes is RTO and 15 minutes is RPO for the stated scope.

RTO is not permission for every outage to drag on without action. RPO is not automatically met merely because backups run every 15 minutes. Copies must be verified usable, needed dependencies operational, and restored data meeting target timestamps.

A 24-hour statistics lag is an outcome limit, not yet a complete implementation requirement. Measurement points, time sources, data types, detection methods, and responders on breach must be specified.

## 7. Writing Security Requirements from Those Decisions

### 7.1. Traceability Chain

```mermaid
flowchart TD
    O[Organization and product objectives] --> A[Appetite by risk category]
    A --> T[Tolerances, mandatory conditions, and authority]
    S[Assets, threats, and impacts] --> R[Residual risk assessment]
    R --> D[Comparison and treatment decision]
    T --> D
    D --> Q[Security and evidence requirements]
    Q --> C[Control design and implementation]
    C --> E[Testing and operational evidence]
    E --> R
```

Risk assessment does not happen only once before development. When evidence shows controls fail, or architecture changes, residual risk and related decisions must be re-evaluated.

### 7.2. Illustrative Requirement Set

| ID | Requirement | Acceptance Evidence |
|---|---|---|
| RA-01 | Every document read, download, and export function must be in an inventoried access-path list with owners, assets, and cross-tenant risks prior to acceptance. | Reconcile APIs, direct download paths, background jobs, and admin tools against inventory; unassessed paths cannot bypass acceptance gates. |
| RA-02 | Every document access path must verify permissions and tenant scope server-side; tenant must not be determined solely from caller-supplied fields. | Test different roles, different tenants, swapped references, and direct download paths; no unauthorized content returned and no unauthorized side effects. |
| RA-03 | Listed administrative actions must require approved step-up authentication enforced at action time with no weaker alternate path outside approved process. | Test insufficient assurance sessions, expired verification, direct API calls, and recovery paths; all paths obey policy. |
| RA-04 | Document stores, copies, and transfer streams must apply approved data protection measures; key usage or plaintext read rights must be scoped by role and boundary. | Inspect runtime configs and permissions; ungranted roles cannot read plaintext or invoke corresponding decryption operations. |
| RA-05 | Before starting content export, the system must durably log an export-request event containing identity, tenant, scope, and correlation ID; completion outcomes must be logged or reconciled. | Inject failure into event sink before export; no content returned when logging fails. For started operations, outcomes are reconcilable or unknowns flagged. |
| RA-06 | Permission changes and export events must reach monitoring within 5 minutes; collection loss or excess latency must alert via approved operational flows. | Correlate test actions with arriving events, measure latency, and test collection disruption; alerts carry enough info without secrets or plaintext documents. |
| RA-07 | When document access permissions cannot be determined, the system must deny or defer the operation per error contract; do not fail open to preserve availability. | Disrupt authorization dependency, test replicas and caches; no default-allow path exists. |
| RA-08 | Under approved serving-store loss scenarios, the system must restore core functions within 60-minute RTO and meet 15-minute RPO, including data, permissions, keys, and required dependencies. | Drill from defined incident timestamp, verify data point and post-restore permissions; do not merely record when database restarts. |
| RA-09 | Statistics dashboard must display data timestamp; alert early at 12-hour lag and execute approved handling plan past 24 hours. | Inject lagged data across boundaries, measure from defined source timestamp; verify display, alert, and remediation action. |
| RA-10 | Risk acceptance or exception decisions must include scope, authorized approver, residual risk, compensating controls, owner, and expiration date; expired items must not auto-renew. | Test incomplete records, wrong authority, and expired items; decision gates or controlled processes reject them as valid approvals. |
| RA-11 | Before expanding into data types, tenants, or architectures that enlarge impact scope, re-assess risks and compare against relevant appetite. | Change records show impact, updated requirements, and decisions; do not reuse old approvals for new scope. |

Requirements do not merely state whether a tool exists. For example, RA-05 mandates behavior when logging fails; RA-08 requires recovery evidence for both data and permissions; RA-10 governs decision validity. This turns risk orientation into observable outcomes.

### 7.3. Traceable Requirement Template

```text
ID: RA-02
Asset: project documents and tenant ownership relationships.
Scenario: user swaps reference to access another tenant's document.
Relevant appetite: very low for cross-tenant disclosure.
Mandatory behavior: verify identity, permissions, and scope at all access paths.
When permission evidence missing: deny or defer, return no content.
Evidence: cross-tenant tests, download path checks, and serving configs.
Acceptance condition: no unresolved confirmed cross-tenant read paths remain.
Residual risk confirmer: risk owner per decision delegation.
```

The acceptance condition above does not prove every possible bug has been found. It must accompany the inspection scope and chosen assurance level so conclusions do not exceed evidence.

## 8. How Does Risk Appetite Affect Assurance Levels?

**Assurance level** expresses substantiated confidence that requirements and controls meet objectives within a defined scope. A design with many controls may still lack high assurance without evidence of how they are implemented and operate.

When appetite is low, impact is high, or uncertainty is significant, evidence quality and depth generally must increase. This may include:

- Threat model and trust boundary reviews, including admin and recovery flows.
- Negative testing with authenticated yet under-privileged subjects, not merely anonymous requests.
- Inspecting deployment configurations, service permissions, and access paths outside the primary UI.
- Dependency failure and recovery tests to verify behavior when controls are unavailable.
- Review by competent personnel with independence commensurate to the risk decision.

Do not turn "lower risk" into an excuse to drop foundational controls. Deep specialized testing scope may scale with risk, yet mandatory system conditions must still be met.

### 8.1. Evidence Requirements Must Also Be Specific

Example for a high-impact document export path:

> Before enabling export for production data, complete a tenant-boundary review, unauthorized access testing across export and download paths, event-sink failure tests, and serving configuration verification. An authorized reviewer must document inspected scope, version, and remaining gaps.

Evidence must tie to relevant software version, configuration, and environment. Old version test results may no longer suffice after changing download paths or authorization mechanisms.

If evidence is insufficient to conclude risk lies within bounds, explicitly record the unknown. Independent work or narrow approved testing can proceed while withholding exposure needing missing evidence. Lack of information is not a basis for assuming zero risk.

### 8.2. Distinguishing Control Metrics from Risk Metrics

| Metric | What It Can Show | What Cannot Be Concluded from It Alone |
|---|---|---|
| % of functions with authz tests | Coverage of verification activities against current inventory | All access paths are inventoried or zero bugs remain |
| Exception count and age | Accumulation of deviations, timely remediation ability | All exceptions have equal impact or sum into probabilities |
| Audit event latency | Collection effectiveness at measurement point | Event content is complete, accurate, and immutable |
| RTO/RPO drill results | Recoverability under tested scenario and conditions | All incident scenarios recover identically |
| Detected incidents | Events observed and confirmed by the system | Zero undetected incidents or risk automatically decreased |
| Data scope change rate | Sign that exposure may have increased | New impact level without evaluating relationships and sensitivity |

High coverage percentages must not mask an unexamined high-impact path. Inspect the substance of gaps and risk categories rather than turning an aggregate percentage green.

## 9. Making Decisions Inside or Outside Boundaries

### 9.1. Treatment Options

| Option | Meaning | Example |
|---|---|---|
| Reduce risk | Lower likelihood, impact, or both via controls and design changes | Add permission checks, limit export scope, and improve detection |
| Avoid risk | Do not perform or alter activity generating unsuitable risk | Hold bulk export feature until necessary controls exist |
| Share or partially transfer | Allocate some impact or execution duties appropriately | Use specialized service with requirements, monitoring, and dependency review |
| Accept residual risk | Retain risk within defined scope and authority | Allow temporary workaround with compensating controls, deadline, and tracking |

Hiring an external party to run a function does not eliminate product risk. It may lower one risk category while raising another, such as vendor dependency or data concentration. Residual parts and end-to-end evidence must be assessed.

### 9.2. State-Based Decision Rules

| Assessment State | Action to Define |
|---|---|
| Within bounds, mandatory conditions met, sufficient evidence | Delegated party confirms decision and continues monitoring |
| Near boundary or fragile assumptions | Add early alerts, restrict exposure, and prepare treatment plan |
| Exceeds current delegated authority | Escalate with reduction, avoidance, or higher-authority decision |
| Violates non-waivable conditions | Stop or narrow related activity until conditions are satisfied |
| Insufficient evidence to assess | Gather evidence, narrow test scope, or keep unverified features out of operation |

Risk sitting within appetite does not auto-approve every change. The right decision-maker and process for that scope are still required. Conversely, escalation does not guarantee acceptance; decision authority may require redesign or scope reduction.

Do not alter risk labels or loosen thresholds just to hit a release date. If organizational orientation genuinely shifts, record rationale, implications, and authority, then update dependent requirements.

## 10. Managing Risk Acceptance and Time-Bound Exceptions

### 10.1. What Should a Decision Contain?

Records must state the specific risk, exposure scope, existing controls, evidence, unknowns, rationale for chosen option, owner, and approver. Temporary arrangements require an end date, early stop conditions, and a long-term remediation plan.

The **risk owner** is accountable for decisions within assigned scope. The **control owner** is responsible for implementing or operating measures. Security teams supply analysis and assessment, yet do not implicitly hold authority to accept all consequences on behalf of business units.

An illustrative record in proposed state:

```yaml
risk_id: RISK-REPORTING-DELAY-01
decision_status: proposed
scope:
  function: usage_statistics_dashboard
  period: time_limited
  core_document_access: outside_this_proposal
scenario: delayed_detection_of_stale_reporting_data
appetite_reference: bounded_reporting_delay
current_controls:
  - dashboard_shows_data_timestamp
  - reporting_is_separate_from_core_access
proposed_compensating_controls:
  - manual_freshness_check_every_4_hours
  - assigned_operator_and_backup_operator
  - escalation_before_the_24_hour_delay_limit
required_evidence:
  - tested_freshness_measurement
  - operator_coverage_and_escalation_test
maximum_duration_days: 7
risk_owner: product_owner_with_delegated_authority
approval_reference: required_before_activation
expiry_action: stop_using_the_temporary_arrangement_and_follow_approved_plan
```

This is a proposal template, not a valid approval. Before use, assess whether manual checks and intervention capability actually keep risk within bounds. Without staffing, lag measurement, or pre-threshold handling, filling out every field does not make the option acceptable.

### 10.2. Compensating Controls and Deadlines Must Be Effective in Practice

Compensating controls must act on the same risk scenario or clearly explain which part is reduced. Increasing logging does not replace authorization checks preventing one user from downloading another's documents. Training does not replace a technical control when the attack path does not depend on employee behavior.

Upon expiration, know precisely which option remains permitted: primary controls exist, feature narrowed, or a new decision reviewed by proper authority. Do not auto-renew simply because no incident occurred.

Repeated exceptions require holistic review. Multiple temporary records for the same weakness can indicate design or resourcing is misaligned with stated appetite.

## 11. Decision-Making Under Release Pressure Example

A product team wants to launch document export over the weekend. Testing discovers user A can download tenant B's export file if they know the reference. The team proposes keeping links unguessable and adding access alerts because "no real incident has occurred."

The decision chain should be analyzed as follows:

1. **Match against scenario:** this is a confirmed cross-tenant disclosure path, falling under very low appetite and violating release criteria in the example.
2. **Examine proposed controls:** unguessable references do not replace authorization checks; alerts only support detection and do not prevent downloading content once the reference is known.
3. **Separate current from target:** a plan to fix after the weekend does not reduce current risk of an open feature.
4. **Choose option:** fix and verify before opening, or withhold the export feature; independent qualifying product parts may proceed.
5. **Verify post-treatment:** test cross-tenant across creation, download, link reuse, legacy APIs, and background jobs; reconcile runtime configuration.
6. **Record decision:** save residual risk, evidence scope, confirmer, and reassessment conditions.

In another situation, a statistics dashboard updates slower than optimal yet stays within approved tolerance without affecting access rights or transactions. An authorized party can accept a temporary arrangement with adequate evidence, tracking controls, and time limits. Decisions differ because risk type, consequences, and boundaries differ—not merely due to sharing the same release deadline.

## 12. Reviewing Appetite Across the Development Lifecycle

Appetite must feed into specifications and be reviewed when material conditions change. Typical triggers include:

- Adding more sensitive data or new administrative and export functions.
- Increasing tenant count, data volume, or potential blast radius of a single bug.
- Changing isolation architecture, identity providers, key storage, or recovery plans.
- Finding controls failing assumptions, experiencing incidents, or failing drills.
- Accumulating exceptions, shifts in operational capacity, or changing applicable obligations.

During design, teams align on scenarios and limits. During development, requirements link to controls and tests. Before release, authorized parties inspect evidence of the actual state. In operations, metrics and events update risk assessments; major changes loop back to specification.

Do not close a record just because a requirement was written. Know where controls are deployed, which evidence remains valid, and who tracks the relevant limits.

## 13. Common Mistakes

| Mistake | Consequence | Handling |
|---|---|---|
| One "low appetite" label for all risk types | Fails to distinguish strict vs. flexible decisions | Split by impact type, objective, and scope |
| Equating loss capacity with willingness to accept | Exhausts safety margins unintentionally | Define capacity, appetite, and tolerance separately |
| Treating matrix scores as money or probability | Creates false precision and misprioritizes | State scale meaning and calculation limits clearly |
| Assessing using planned controls | Current risk portrayed lower than reality | Separate current, target, and implementation evidence |
| No incidents so risk is deemed acceptable | Ignores undetected or unexploited possibilities | Review control evidence, visibility, and uncertainty |
| Adding alerts to replace all preventive controls | Fails to reduce harm path as claimed | Match compensating controls to scenario and impact |
| Teams self-accepting without seeing shared dependencies | Cumulative risk exceeds delegated scope | Holistic review of concentration and correlation |
| Exceptions lacking expiration or auto-renewing | Temporary arrangement becomes unreviewed permanent state | Attach owner, stop criteria, duration, and re-evaluation mechanism |

## 14. Required Outputs to Operationalize Risk Appetite

Security requirements authors must produce:

1. **Statements by risk category:** objectives, scope, orientation, and decision authorities.
2. **Enforceable limits:** tolerances, mandatory conditions, early warnings, and threshold actions.
3. **Assessment records:** scenarios, impacts, assumptions, uncertainty, existing controls, and residual risk.
4. **Verifiable requirements:** authentication, authorization, data, logging, and recovery matched to risk type.
5. **Assurance requirements:** review scope, evidence quality, version, and confirmation roles.
6. **Valid decisions:** proper authority acceptance, duration, compensating controls, and reassessment triggers.

Risk appetite delivers value when it helps teams make consistent decisions on concrete trade-offs. Once connected to assets, threat models, requirements, and evidence, it becomes the basis for defining development, release, and operational conditions aligned with organizational goals.
