# Cumulative Risk in Information Security Assessment and Assurance

## Learning Objectives

After this lesson, you will be able to:

- Explain what **cumulative risk** (*accumulated / cumulative risk*) is, and why multiple small risks, prolonged exceptions, or shared dependencies can combine into substantial exposure.
- Distinguish **accumulation over time**, **portfolio/aggregate risk**, **correlated risk**, **concentration risk**, and **cascading risk**; recognize when these mechanisms occur simultaneously.
- Construct scenarios from assets, data flows, trust boundaries, weaknesses, and dependencies; evaluate control effectiveness at the **system-wide** level, not merely per component.
- Recognize limits of adding ordinal risk scores; apply conditional probability formulas where assumptions hold.
- Collect **evidence** to verify exposure, dependency relationships, detection capability, remediation, and residual risk levels.
- Build a plan for monitoring, mitigating, and reassessing cumulative risk across development, deployment, and operations.

## 1. What is cumulative risk?

**Cumulative risk** is the condition where risk exposure or consequences **grow, overlap, or transform** when multiple risk sources coexist, affect the same objective/asset, persist over multiple periods, or rely on shared components and controls. In practice, the term does not mean a fixed arithmetic addition; clearly state **what is accumulating and through which mechanism**.

Example: a payment service has three separate issues:

1. Workload IAM permissions exceed operational need.
2. One data-export endpoint enforces authorization inconsistently.
3. Unusual data-access alerts fail because logs are dropped.

Each issue might be triaged individually. Together, they enable **broad access, bulk data exfiltration, and delayed detection**. Actual harm can exceed what assessing three independent tickets would suggest.

In the **SECURITY_SECURITY_ASSURANCE** module, risk assessment does not stop at one score. Organizations must construct an **evidenced argument** that security objectives hold: from risk analysis, requirements, and security controls to testing, auditing, finding tracking, and remediation. Cumulative risk matters deeply because **passing an individual control** does not guarantee **the system-wide objective is satisfied**.

### Distinguishing related concepts

| Concept | Core question | Example |
| --- | --- | --- |
| **Individual risk** | What is the specific harmful scenario? | Endpoint A lets users read another tenant's documents. |
| **Time-accumulated risk** | How does exposure change as a gap persists or repeats? | Temporary privileges remain for months across multiple deploys. |
| **Aggregate / portfolio risk** | Which multiple scenarios impact the same objective/asset? | Read, export, and backup paths can all expose one dataset. |
| **Correlated risk** | Which scenarios rise/fall together from one root cause? | One overly broad IAM role reused across many services. |
| **Concentration risk** | How many systems fail if one shared component breaks? | One identity provider or secret manager serves all services. |
| **Cascading risk** | Does one incident trigger subsequent incidents? | Compromised CI → altered artifact → malicious code deployed to many workloads. |
| **Residual risk** | After controls are deployed and verified, what risk remains? | Risk of legitimate-account privilege abuse persists. |

**Never equate cumulative risk with "vulnerability count."** One severe concentration risk can outweigh hundreds of minor alerts; multiple alerts may stem from one cause or consequence and must not be double-counted.

## 2. Mechanisms that cause risk to accumulate

### 2.1. Rising exposure over time

An unremediated security gap persists across operational cycles. Over that span, additional assets, accounts, customers, access paths, or new threats can emerge.

Example: an admin account receives "temporary" permissions during an incident and never gets revoked. Months later, that account lingers in configuration backups, scripts, and multiple team workflows. The initial flaw does not necessarily grow exponentially easier to exploit, yet the **exposure window** and dependent footprint expand.

Document **discovery date, exposure start date if known, assessment date, target remediation date, and changes while open**. Never deduce exact cumulative probability solely from open-ticket age without event-frequency data.

### 2.2. Multiple attack paths to the same consequence

An objective can fail via multiple avenues: public APIs, internal APIs, exports, backups, data replicas, leaked tokens, administrators, or third parties.

~~~mermaid
flowchart LR
    A["Read API missing authorization"] --> X["Customer data exposure"]
    B["Export endpoint missing tenant cap"] --> X
    C["Misconfigured storage bucket"] --> X
    D["Unprotected backup containing data"] --> X
~~~

Even after fixing one path, remaining paths can still cause the same consequence. When concluding "the security objective is met," evaluate **all critical paths within the claim's scope**, rather than verifying only the reported endpoint.

### 2.3. Compounding weaknesses

Sometimes one flaw alone causes limited harm, yet turns dangerous combined with others. Example:

- **A:** tokens are signed with a shared secret leaked into logs.
- **B:** a service accepts high-privilege claims without fully validating token issuer.
- **C:** service storage permissions exceed the dataset it needs to handle.

An attacker might chain A, B, and C to extract data. Fixing only one issue without re-checking the attack path can leave variants open. Conversely, a **verified independent blocking control** can break the chain even while a gap remains elsewhere.

### 2.4. Shared dependencies and common causes

When multiple services share controls or infrastructure, one flaw degrades multiple defenses simultaneously. Common shared points include:

- Identity providers, IAM roles, signing keys, or key/secret vaults.
- API gateways, WAFs, DNS systems, proxies, or service meshes.
- CI/CD runners, artifact registries, base images, shared libraries.
- Logging, alerting, backup, restore, and time-sync services.
- Cloud providers, deployment regions, network paths, or admin teams.

A dashboard showing **10 services all rated "Medium"** hides reality if every service relies on a single IAM credential. When that credential leaks, harm occurs **simultaneously**; these events are not independent.

### 2.5. Impact amplification and incident chains

An initial incident can compromise multiple goals: compromising a CI pipeline alters artifacts, malicious artifacts leak keys, leaked keys delete backups, lost backups magnify ransomware harm. Organizations must then evaluate the **cascading scenario** and final impact, rather than summing individual step impacts.

## 3. Describing risk scenarios to avoid double-counting

Strong cumulative assessment needs **clear scenarios** sharing a consistent assessment horizon and asset boundary.

Every risk scenario should answer:

1. **Asset/objective:** data, availability, finances, privacy, or safety.
2. **Actor or event:** who/what causes it, intentionally or accidentally.
3. **Conditions and weaknesses:** permissions, config, dependencies, access paths, missing checks.
4. **Event chain:** steps required or alternative paths leading to consequences.
5. **Scope and timeframe:** services, tenants, environments, versions, regions, assessment period.
6. **Consequences:** which data/capabilities suffer and links to other scenarios.
7. **Existing controls and evidence:** what blocks/reduces harm and proven effectiveness.
8. **Uncertainty and assumptions:** unknowns, data sources, assessment limits.

Example:

| ID | Scenario | Consequence | Relationship |
| --- | --- | --- | --- |
| R-01 | Export API lacks object-level authorization | Report exposure via export | Can share consequence with R-02 |
| R-02 | Object storage policy grants read to overly broad identity | Same reports exposed via bucket | Same data asset as R-01 |
| R-03 | Anomaly-download detection pipeline broken | Unnoticed/prolonged data exposure | **Amplifies** impact of R-01, R-02 |
| R-04 | CI secret shared across multiple services | If compromised, multiple services lose integrity | Shared dependency/common cause, broad blast radius |

Do not sum these four scores into a "total score." If R-01 and R-02 both expose **the exact same dataset**, summing full loss of both **double-counts the consequence**; if R-03 prolongs undetected exploitation, omitting it **underestimates** impact.

### Dependency diagram for review

~~~mermaid
flowchart TD
    ID["Identity provider / IAM"] --> S1["Service A"]
    ID --> S2["Service B"]
    CI["CI/CD and artifact registry"] --> S1
    CI --> S2
    S1 --> DB["Customer data"]
    S2 --> DB
    LOG["Shared log collector"] -. "Monitors" .-> S1
    LOG -. "Monitors" .-> S2
    DB --> OUT["Objective: protect confidentiality and integrity"]
~~~

When a shared node fails, assess the **blast radius** across services and objectives. Diagrams do not replace checking actual configuration and permissions; they are hypotheses needing confirmation via inventory and evidence.

## 4. How can risk scores be aggregated?

Organizations may use qualitative, semi-quantitative, or quantitative evaluations. **Publish the method and limits upfront**; never mix scores from different scales and interpret them as having identical units.

### 4.1. Avoiding adding ordinal risk scores

In a 5×5 matrix, a score is often computed as:

\[
\text{Score} = \text{Likelihood}_{1..5}\times\text{Impact}_{1..5}
\]

Example: R-01 has `L=4, I=4, score=16`; R-02 has `L=3, I=4, score=12`. **You cannot conclude "total risk = 28/25."** L/I tiers are ordinal ranks, not probabilities or absolute losses; two risks may share consequences, attack paths, or controls.

Transparent alternatives:

- Keep **per-scenario scores** and prioritize per policy.
- Group scenarios by **shared asset, objective, or root cause**; map dependencies/attack paths.
- Build a **composite scenario** (e.g., "multiple paths expose tenant data") and score its L/I **once** per rubric.
- Flag **concentration risks** and catastrophic scenarios requiring escalation outside matrix thresholds.
- Where data and models support it, apply quantitative modeling that handles dependencies and prevents double-counting.

Never treat `MAX(score)` as a universal "total risk"; the maximum works for **initial triage**, yet ignores multiple attack paths or combined effects.

### 4.2. Probability of multiple events: formulas valid only when assumptions hold

If events \(E_1,\ldots,E_n\) have probabilities \(p_1,\ldots,p_n\), are **independent**, and share one assessment period, the probability of **at least one event** occurring is:

\[
P(E_1\cup\cdots\cup E_n)=1-\prod_{i=1}^{n}(1-p_i)
\]

Illustration: suppose there are **10 independent failure paths**, each with a 2% annual probability of causing harm (an illustrative assumption, **not real telemetry**):

\[
P(\text{at least one event})=1-0.98^{10}\approx18.3\%
\]

Each individual event sits at 2%, yet multiple independent paths raise the probability of **at least one** occurring. However, if paths share an IAM role, dataset, or attacker, they are **not independent**. The formula above then yields wrong numbers; use correlation modeling, common-cause analysis, or data-grounded bounds.

For any two events:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

The overlap \(P(A\cap B)\) must be calculated or soundly estimated to avoid double-counting.

### 4.3. Accumulation over time

Suppose the same event class has probability \(p\) in **each non-overlapping cycle**, cycles are independent, and \(p\) stays constant. Probability of **at least one event across \(n\) cycles** is:

\[
P(\text{at least one in n cycles})=1-(1-p)^n
\]

*Mathematically illustrative example*: if an event's probability per change is 5%, across six independent changes \(1-0.95^6\approx26.5\%\).

This is **not** a formula to automatically turn "ticket open six months" into an exact percentage: real changes/attacks may correlate, probabilities shift, controls and scope evolve, and events can recur multiple times.

### 4.4. Expected loss and dependency challenges

For a well-defined loss variable \(L\) (e.g., annual financial damage), expected value \(E[L]\) works in suitable quantitative models. Linearity of expectation gives:

\[
E[L_1+\cdots+L_n]=E[L_1]+\cdots+E[L_n]
\]

**Even when variables depend on one another**, this holds mathematically *provided* \(L_i\) are **non-overlapping loss components** of the total under study. Yet extreme tail losses, threshold-exceedance probabilities, loss distributions, and concentration risks **depend heavily on correlation**. Never sum "total-loss estimates" of several scenarios that all destroy the same database and present the sum as real loss.

Sparse data, heavy-tailed distributions, and rare events make quantitative outputs uncertain; record assumptions, worst-case scenarios, and sensitivity instead of publishing a single number as fact.

## 5. How the risk register represents cumulative risk

A risk register listing only score, owner, and due date misses shared dependencies. Include fields enabling system- and portfolio-level review:

| Field | Content |
| --- | --- |
| Risk ID / scenario | Concrete scenario and harm source |
| Objective / asset | Affected objective, data, or capability |
| Scope / period | Service, environment, version, assessment period |
| Likelihood / impact | Rubric and rationale for ratings |
| Common dependency | Shared IAM, CI, logging, KMS, database, vendor |
| Related risk IDs | Alternative paths, combined conditions, shared consequences |
| Control IDs / status | Preventive, detective, responsive controls; tested effectiveness? |
| Evidence refs | Test results, live config, audits, incidents, changes, deployments |
| Exposure start / age | When deficiency began, duration open (if substantiated) |
| Residual risk / confidence | Remaining risk and confidence; assessment limits |
| Owner / treatment | Accountable owner, remediation plan, exceptions, and approver |
| Review triggers | Config, permission, dependency, incident, expiry, or audit changes |

Attach a **risk cluster ID** to risks sharing an asset or cause—e.g., `CLUSTER-TENANT-ISOLATION`—to query and assess them together.

### Risk cluster record template

Values inside `<...>` below are placeholders, not real verified results:

~~~yaml
cluster_id: CLUSTER-CUSTOMER-DATA-01
objective: "Prevent unauthorized reads of customer data"
scope:
  services: ["report-service", "export-worker", "storage"]
  environment: production
  assessment_period: "<ASSESSMENT_PERIOD>"
shared_assets:
  - "customer-report-data"
shared_dependencies:
  - "workload-identity-role"
  - "central-log-collector"
related_risks:
  - R-01
  - R-02
  - R-03
scenarios:
  alternative_paths:
    - "Export API missing authorization"
    - "Storage policy grants overly broad permissions"
  impact_amplifier:
    - "Loss of ability to detect anomalous downloads"
aggregation_method: "scenario-based, reviewed; ordinal scores not summed"
control_refs:
  - CTRL-AUTHZ-01
  - CTRL-IAM-01
  - CTRL-LOG-01
evidence_refs:
  - "<NEGATIVE_AUTHZ_TEST>"
  - "<ACTUAL_IAM_POLICY_SNAPSHOT>"
  - "<LOG_END_TO_END_TEST>"
  - "<DEPLOYMENT_AND_BUILD_REFERENCES>"
residual_assessment: "<RATIONALE_AND_STATUS>"
confidence: "<HIGH_MEDIUM_LOW_WITH_REASON>"
owner: "<RISK_OWNER>"
reviewer: "<ASSESSOR>"
last_reviewed_at: "<ISO_8601_UTC>"
review_triggers:
  - "IAM permission or data flow changes"
  - "Log collector missing expected events"
  - "New incident or finding emerges"
limitations: "<UNTESTED_PATHS_OR_UNCERTAINTIES>"
~~~

There is no auto-computed `aggregate_score` because no reliable general derivation exists. If an organization publishes a portfolio metric, specify **units, weights, data sources, correlation handling, and decision meaning**.

## 6. Java system example: multiple gaps combining into data exposure

**Context:** an enterprise platform comprises:

- `report-api`: Spring Boot API reading and exporting per-tenant reports.
- `export-worker`: processes async export requests from a queue.
- `object-storage`: holds temporary CSV files.
- Shared identity provider and IAM role.
- Central logging for auditing and anomalous-download detection.

### Initial findings

| Finding | Issue | If evaluated in isolation |
| --- | --- | --- |
| **F-01** | `report-api` checks USER role without verifying report tenant on export path | Unauthorized download path via API |
| **F-02** | `export-worker` runs with a service account permitted to read buckets beyond scope | Expands retrievable data if workload is abused |
| **F-03** | Generated CSV uploads persist too long or download URLs lack proper access binding | Adds another exposure path for the same reports |
| **F-04** | Export log events fail to reach the central collector on some deployments | Blind spot and delayed detection |
| **F-05** | Previously granted emergency permissions remain unrevoked | Leaves an extra high-privilege access path open |

If each team receives only its service's ticket, nobody necessarily examines the **end-to-end data path and shared controls**.

### Event chain analysis

~~~mermaid
flowchart TD
    U["Cross-tenant user / abused credential"] --> A["Export API missing auth check"]
    A --> Q["CSV generation queue request"]
    Q --> W["Export worker with broad IAM"]
    W --> S["CSV in object storage"]
    S --> X["Out-of-scope download or sharing"]
    X --> LOSS["Customer report exposure"]
    LOG["Broken log pipeline"] -. "Reduces detection and containment" .-> LOSS
    IAM["Unrevoked emergency access"] -. "Creates alternate access path" .-> S
~~~

An investigation plan:

1. Identify **paths producing the same harm**: API, queue/job ID, storage URLs, direct bucket access, admin paths.
2. Inspect **shared dependencies**: worker IAM role, URL signing rights, token issuer, log collector, CI pipeline.
3. Check **combining conditions**: is swapping a report ID enough to generate a CSV, or are additional tokens/job ownership checks enforced?
4. Identify **verified compensating controls**: gateway policies, bucket bounds, URL TTLs, audit logs, automated detection.
5. Assess the **system-wide** data-leak scenario, including impact and exposure per verified state.
6. List **unverified areas** so residual risk never drops on hope alone.

### Designing the mitigation plan

| Control | Primary responsibility (illustrative) | Verification criteria |
| --- | --- | --- |
| Tenant and resource authorization in API and worker | Developer, Service Owner | Tenant A user cannot create or fetch Tenant B files, even with modified job IDs |
| Restrict workload permissions and separate buckets | Platform/Ops with Developer | Effective IAM policies allow only assigned resources; denied-access tests pass |
| Short-lived, recipient- and scope-bound download URLs | Developer with Platform | Invalid/expired/miscontextualized links fail as designed |
| Protect and purge temporary CSVs | Developer, Ops | Verify retention state, policy-driven deletion, auditable cleanup |
| Full logging and anomalous export detection | Security Operations, Ops, Developer | End-to-end test from simulated export event through rule, alert, and responder |
| Revoke emergency access, review changes | Ops / IAM | Permission snapshot, grant/revoke logs, access reviews |
| Confirm fixed build in production | Release/Platform with Developer | Commits/test results linked to image digest, deployment, and runtime config |

**Core insight:** testing that the API rejects wrong tenants is necessary yet insufficient if direct CSV URLs remain public or worker IAM permits cross-scope reads. Conversely, a working log rule fixes no leak path; it helps cut detection time and impact only if response workflows are verified too.

## 7. Evidence needed to assess cumulative risk

In security assurance, **evidence** supports a concrete **claim**. For cumulative risk, claims usually span **multiple controls and attack paths**, needing evidence for both **individual controls** and **their interaction**.

| Assessment goal | Suitable direct evidence | What that evidence alone does not prove |
| --- | --- | --- |
| All export paths enforce authorization | Integration/end-to-end tests across tenants, action types, job IDs, and download links | Untested routes or production version differences |
| IAM role carries no excess privileges | Live policy snapshot and allow/deny permission tests | Indirect privilege escalation via other roles or side services |
| Logs and alerts traverse the full path | Test event, collector event ID, rule firing, alert reaching on-call | Absence of other telemetry gaps or future config stability |
| Temporary artifacts do not linger exposed | TTL configuration, expiry tests, scoped/timed storage scans | Deletion of all copies replicated to other systems |
| Fixes reached production | Commit, build ID, image digest, deployment ID, runtime checks | Absence of regressions in unrelated flows |
| Finding remediation holds | Pre-fix reproduction test, post-fix passing test, review, and retest record | Elimination of all variants of the same bug class |

### "Single passing test" vs. "continuous assurance"

A weakness can vanish in one build and reappear due to a policy change, migration, or rollback. Collect **timestamped and versioned** evidence, define reassessment triggers, and assign accountable owners.

Evidence records can include these fields:

~~~yaml
evidence_id: EV-CUMULATIVE-001
claim_id: CLAIM-CUSTOMER-DATA-01
cluster_id: CLUSTER-CUSTOMER-DATA-01
risk_ids: [R-01, R-02, R-03]
control_ids: [CTRL-AUTHZ-01, CTRL-IAM-01, CTRL-LOG-01]
environment: production
service_versions: "<REVIEWED_VERSIONS_AND_DIGESTS>"
assessment_window: "<START_AND_END>"
method: "Cross-service authorization, IAM and logging verification"
artifact_refs:
  - "<CI_NEGATIVE_TEST_REPORT>"
  - "<RUNTIME_POLICY_SNAPSHOT>"
  - "<CONTROLLED_END_TO_END_EVENT_AND_ALERT>"
  - "<PRODUCTION_DEPLOYMENT_RECORD>"
result: "<PASS_FAIL_INCONCLUSIVE>"
evidence_owner: "<OWNER>"
independent_reviewer: "<REVIEWER>"
limitations: "<KNOWN_GAPS>"
reassessment_trigger: "<CONDITION_OR_DATE>"
~~~

**Never treat sample YAML or dashboard screenshots as sufficient evidence.** During audits, assessors inspect raw artifacts, generation sources, versions, scope, timestamps, outcomes, limits, and review trails. Evidence containing sensitive data must have access controls, retention, and masking.

## 8. Assessing risk scores when risks are interrelated

### Step 1: Assess individual scenarios separately

Pick a consistent scoring method (e.g., 1–5 likelihood and 1–5 impact) and record **rationale**. A 5×5 score is a semi-quantitative tool; level 4 does not equal 80% probability, and 20 does not mean double the damage of 10.

### Step 2: Identify relationships

| Relationship | Question |
| --- | --- |
| **Alternative paths (OR)** | Is just one of several paths sufficient to cause the harm? |
| **Combined conditions (AND)** | Which conditions must hold simultaneously to cause harm? |
| **Common cause** | Do scenarios share keys, permissions, logging, libraries, vendors, or ops teams? |
| **Impact amplification** | Can failed detection/recovery controls widen impact duration and scope? |
| **Temporal sequence** | Does one incident enable the next or weaken recovery? |

### Step 3: Assess the composite scenario

For instance, after checking API, storage, and IAM paths, the assessor writes one composite scenario: "An unauthorized user or workload can obtain customer data through at least one path in the export chain; activity can persist undetected due to broken logging." Rate likelihood/impact for the **entire composite scenario** using supporting evidence and unknowns, rather than adding five scores.

### Step 4: Reasonably assess residual risk

Suppose authorization, IAM, URLs, TTLs, and logging are fixed and verified on the target deployment. You may **consider** lowering likelihood or impact if live controls genuinely alter the scenario; justify every reduction. If a PR merged without deployment and retesting, record it as **expected post-treatment**, not proven residual risk.

### Step 5: Decide per risk appetite and authority

If aggregate risk remains high or carries catastrophic impact, escalate per policy; set treatments, owners, due dates, and review conditions. An approved exception is solely a **risk-acceptance decision**—it never turns a failing control into a passing one.

## 9. Java 17 example: illustrating conditional probability math

The snippet below demonstrates the **mathematics** behind the "multiple opportunities" effect. **It does not automatically derive real risk from endpoint counts, CVE counts, or ticket counts.** Apply formulas only when inputs are grounded probability estimates and independence/homogeneity assumptions hold.

~~~java
import java.util.List;

public final class CumulativeProbabilityExample {
    // At least one event among independent events.
    static double anyIndependentEvent(List<Double> probabilities) {
        double probabilityNone = 1.0;
        for (double p : probabilities) {
            if (!Double.isFinite(p) || p < 0.0 || p > 1.0) {
                throw new IllegalArgumentException("p must be in [0, 1]");
            }
            probabilityNone *= (1.0 - p);
        }
        return 1.0 - probabilityNone;
    }

    // Repeated over n independent periods with identical p and event definition.
    static double repeatedIndependentPeriods(double p, int periods) {
        if (!Double.isFinite(p) || p < 0.0 || p > 1.0 || periods < 0) {
            throw new IllegalArgumentException("Invalid input data");
        }
        return 1.0 - Math.pow(1.0 - p, periods);
    }

    public static void main(String[] args) {
        double tenPaths = anyIndependentEvent(
                List.of(0.02, 0.02, 0.02, 0.02, 0.02,
                        0.02, 0.02, 0.02, 0.02, 0.02));
        double sixPeriods = repeatedIndependentPeriods(0.05, 6);

        System.out.printf("Ten independent paths: %.1f%%%n", 100.0 * tenPaths);
        System.out.printf("Six independent periods: %.1f%%%n", 100.0 * sixPeriods);
        // Roughly 18.3% and 26.5% (illustrative assumptions).
    }
}
~~~

Extending this to a real model requires **calibrated data, event-set definitions, conditional probabilities, inter-scenario dependencies, confidence intervals, and sensitivity analysis**. Without those prerequisites, a well-documented qualitative assessment is usually more trustworthy than a "two-decimal-place" figure built on false assumptions.

## 10. Risk portfolio governance: avoiding gaps and duplication

Aggregate assessment demands **cross-system accountability**:

| Reference role | Core responsibility |
| --- | --- |
| **Risk owner** | Accountable for treatment/acceptance decisions within authority; reviews service- or portfolio-level risk |
| **Service Owner / Tech Lead** | Describes assets, data flows, dependencies, and cross-service impacts |
| **Developer** | Fixes app controls, writes negative/regression tests, supplies commit and test evidence |
| **Ops / SRE / Platform** | Checks runtime permissions/configs, IAM, deployments, logging, backups, drift, and ops artifacts |
| **Security / AppSec / SOC** | Guides methodology, analyzes attack paths, reviews controls, handles detection/response |
| **Assessor / Audit** | Verifies evidence and conclusions within authority, independently when required |
| **Leadership / business owner** | Sets risk tolerance, prioritizes resources, decides risks exceeding technical teams' authority |

Risks sharing an asset or control need a **cross-cutting coordinator**; never assume a ticket owned by one team "fixed every consequence." Your organization's RACI matrix must state who is **A** (accountable) for the cluster, who is **R** (responsible), who is consulted, and who is informed.

### Remediating according to root relationships

Suppose three services share one leaked secret. Opening three password-rotation tickets may be necessary, yet you must also:

1. Locate everywhere the secret is used or copied (code, CI, deployments, logs, backups).
2. Revoke the old credential and mint new ones via proper key management.
3. Audit permissions derived from the credential and check abuse traces across the exposure window.
4. Eliminate mechanisms re-exposing secrets to logs or images; split per-service identities where appropriate.
5. Verify every service runs on new credentials and the old credential is rejected.
6. Reassess the risk cluster across full scope; log remaining findings and unmitigated risks.

Changing a secret string in one repository does not prove concentration risk is gone.

## 11. Tracking cumulative risk in development and operations

A continuous security assurance program requires **reassessment triggers**.

| When | What to reassess | Key evidence |
| --- | --- | --- |
| New features or endpoints | Shared access paths, data flows, object-level permissions | Threat models, tests, reviews |
| Growth in users, data, tenants | Blast radius and impact scope | Inventory, data classification, permission checks |
| Sharing IAM roles/secrets across services | Concentration risk, dependencies, lateral propagation | Effective IAM policies, secret inventory, permission tests |
| Changing CI, base images, registries | Systemic supply-chain exposure | Build provenance, artifact digests, pipeline reviews |
| Broken log pipeline | Detection coverage and unobserved exposure duration | Ingestion health, event tests, incident timelines |
| Overdue open findings | Exposure window, environmental shifts, exception limits | Finding age, change records, scans, and reviews |
| Deployed patch or control | Remaining bypass paths; actual exposure reduction | Retests, runtime config, deployment IDs |
| New incidents or threat intelligence | Likelihood, impact, combined conditions, residual risk | Incident evidence, threat models, risk register |
| Upcoming audit or expiring exception | Evidence completeness, validity, and history | Decision reviews, audit trails, evidence register |

### Metric suites that belong together

Track **count of risk clusters with shared dependencies**, open findings by **age** and risk tier, share of assets with owners, share of key controls with valid end-to-end tests, expired exceptions, unreviewed trust-boundary-shifting deploys, log coverage across critical sources, and mean time to detect/remediate.

These metrics are **governance signals**, not an automated "total risk" calculation. Finding counts may climb simply because detection improved; closed tickets may climb while a shared attack path remains open. Always interpret trends alongside **exposure, evidence quality, and control changes**.

## 12. Hands-on exercise: spotting common causes in CI/CD

**Scenario:** an organization runs four Spring Boot services in separate namespaces. All four build on one shared CI runner authorized to push artifacts and deploy to production. A registry access token sits in a shared environment variable with write access to every image repository. The team just found the token printed in one job's logs; each service received its own Medium ticket. No unauthorized token use has been observed.

Tasks:

1. Describe **one composite risk scenario** and contrast it with four separate tickets.
2. Identify **shared dependencies and common causes**, plus paths leading to tampered artifacts or unintended deployments.
3. What claims hold given incomplete token-usage logs? Why is "no exploitation observed" insufficient?
4. Propose controls reducing **concentration** risk, not merely rotating the token.
5. List evidence and verification criteria to confirm residual risk dropped.
6. Assign accountability across all four services and define reassessment triggers.

### Guided solution

| Aspect | Analysis |
| --- | --- |
| **Risk scenario** | If the leaked CI credential is abused, an attacker can alter or deploy artifacts across multiple services, causing integrity loss and cascading production impact. |
| **Common cause** | Shared runner/credential/pipeline and registry permissions; determine whether the runner can deploy to every namespace and what approvals actually enforce checks. |
| **Evidence limits** | Incomplete logs prove neither presence nor absence of abuse; investigate the exposure window and document unobservable gaps. |
| **Mitigation** | Revoke old token, scrub secrets from logs, issue short-lived credentials or proper workload identities, scope permissions per repo/service, separate push and deploy privileges, enforce artifact provenance and critical approvals. |
| **Verification** | Confirm old token fails, secrets stay out of logs, new identities access only assigned repos, builds/deploys follow policy, all services run verified artifacts. |
| **Coordination** | Platform/CI and Security coordinate cluster assessment with Service Owners; authorized risk owner decides plans/exceptions; assessor checks evidence. |

Never assert "the whole system is breached" just because a token hit logs; equally, never conclude "zero risk" when alerts are silent. Sound assessment separates **exposure feasibility, exploitability, actual event evidence, and investigation confidence**.

## 13. Common mistakes

| Misconception | Issue | Better practice |
| --- | --- | --- |
| "Summing all service risk scores gives total risk." | 1–5 scores are ordinal; consequences and dependencies may overlap | Assess by risk cluster, scenario, and explicit methodology |
| "Five Medium risks definitely equal Critical." | Count alone ignores relationships, exposure, and impact | Analyze alternative paths, common causes, system-wide harm |
| "All risks are independent, so use \(1-\prod(1-p)\)." | Shared credentials, IAM, and infra break independence | Check dependencies and choose grounded models/estimates |
| "WAF is enabled, so aggregate risk drops automatically." | WAF may miss internal traffic, valid tokens, or direct storage | End-to-end tests across harmful paths, verify runtime |
| "Fixing one endpoint removes data exposure risk." | Export, backup, direct storage, and side paths remain | Scope all related paths; retest entire control group |
| "Zero alerts means nothing happened." | Logs may drop or detection lacks coverage | Inspect telemetry coverage, outage windows, and alternate sources |
| "Accepting an exception once lasts forever." | Exposure window, assets, risks, and controls evolve | Enforce expiry, owner, reassessment triggers, and acceptance terms |
| "Lower average score guarantees better safety." | Averages can mask severe concentration risks or bias | Combine scores, dependencies, evidence, and high-impact scenarios |

## 14. Key takeaways and self-check question

- **Cumulative risk** emerges when gaps persist, multiple harmful paths exist, multiple controls weaken together, or components share a dependency; always name the **accumulation mechanism**.
- **Never mechanically sum 5×5 risk scores.** Scores are prioritization tools within a defined model, not probabilities or currency units.
- Multi-event probability formulas hold only once **independence, horizon, and event definitions** are established; correlated risks need separate analysis.
- **Passing one control check does not prove system-wide objectives hold**; inspect alternative paths, combined conditions, and shared points.
- **Security assurance evidence** must tie to the right claim, control, version, environment, source, timestamp, method, outcome, and limits.
- Risk registers should capture **dependencies, related risks, risk clusters, confidence, owners, open age, and review triggers**; every residual risk reduction demands control efficacy evidence.
- Assessment is a **continuous process across development and operations**, tying finding fixes to regression tests, deployment verification, and re-verifying security objectives.

**Self-check question:** If two APIs read the same database and share an IAM role, and both pass security integration tests, what additional evidence is needed to conclude data-leakage risk is controlled in production?

**Hint:** verify effective permissions of the shared role; storage, export, batch, and backup access paths; running build/deployment; target-environment permission checks; end-to-end logging and detection; and unassessed gaps. Every conclusion must stay bounded to the scope of collected evidence.
