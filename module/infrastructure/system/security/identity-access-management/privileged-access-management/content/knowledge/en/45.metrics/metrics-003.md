# JIT adoption: measuring the adoption of Just-in-Time privileged access

## 1. What question does JIT adoption answer?

In Privileged Access Management (PAM), Just-in-Time (JIT) is a way of granting privileges to serve a specific need within a limited time window. An operator or workload is elevated only when policy requirements are met; temporary privileges are revoked upon expiration or task completion. JIT can be implemented via temporary group membership, time-bound role assignments, short-lived credentials, or a broker mediating access sessions.

**JIT adoption** indicates the extent to which privileged access needs within the measurement scope have actually transitioned to a JIT mechanism. It is a metric of control usage, not self-sufficient proof that the organization has achieved least privilege or eliminated all access paths outside PAM.

A team may submit many JIT requests while continuing to use standing administrative accounts. A system may also issue short-lived credentials while the target role remains broader than job needs. Therefore, reports must distinguish three questions:

1. Which entities have been brought into scope where JIT can be used?
2. Among eligible privileged accesses, how many actually went through JIT?
3. Has using JIT reduced standing privileges and privilege duration?

This lesson focuses on defining, calculating, and interpreting JIT adoption in the PAM Metrics chapter. The numbers, system names, and thresholds in examples are illustrative data, not mandatory standards for every organization.

## 2. Distinguishing JIT from easily confused concepts

| Concept | Meaning | Relationship to JIT adoption |
|---|---|---|
| JIT | Granting privileges on demand and with time limits | The mechanism whose usage must be demonstrated |
| Just Enough Administration — JEA | Restricting administrative actions or capabilities to fit the task | Must be measured separately; time-bound privileges can still be overly broad |
| Credential rotation | Changing credentials on a schedule or event | Rotation does not by itself eliminate an account's standing privilege |
| Vault checkout | Allowing retrieval or use of credentials via a vault | Counted as JIT only if it meets the agreed JIT contract |
| Session recording | Capturing activity during a privileged session | Provides usage evidence, does not by itself create temporary privileges |
| Standing privilege | Privileged access existing continuously without on-demand activation | The access path to evaluate when assessing transition effectiveness |
| Break-glass | Emergency access under separate policy | Must be shown explicitly when included in or excluded from the denominator |

For example, suppose an admin account password is changed daily and every checkout is logged. If users can still log in via another path or the account always retains privileges without usage time limits, every checkout cannot automatically be treated as a successful JIT access.

Conversely, a target account may permanently retain administrative rights while users can reach it only through a broker during approved windows. Organizations may recognize this implementation as access-layer JIT if the broker genuinely controls and terminates reachability. However, reports must explicitly separate **access-layer JIT** from **temporary privileges on the target resource itself**. Do not use the former label to conclude that standing privileges on the target account have disappeared.

## 3. Defining scope and unit of measurement before choosing formulas

### 3.1. Measurement scope

An auditable definition must specify:

- Environments: production, staging, development, or all systems.
- Principal types: internal staff, vendors, service accounts, workloads, or automation.
- Resource types: servers, databases, network devices, cloud platforms, or control planes.
- Privileged action categories: configuration management, service operations, deployment, or incident response.
- Reporting period and time zone.
- Exclusions, approvers, and exception expiration dates.

Do not directly compare a month measuring only production Linux servers against the following month that adds cloud and vendors without explaining the scope change.

### 3.2. Unit of measurement

The metric can be calculated per user, account, resource, activation, or duration. Each unit answers a different question.

| Unit | Question answered | Limitations to note |
|---|---|---|
| Active users | How many people with privileged needs used JIT? | A single trial use can cause the person to be counted |
| Resources | How many in-scope resources had at least one JIT access? | Does not reflect access frequency or remaining non-JIT paths |
| Privileged access events | How many access needs were fulfilled via JIT? | Must normalize counting across long sessions, APIs, and retries |
| Privilege grants | How many temporary grants were activated? | A granted privilege may never actually be used |
| Privilege duration | How much privileged exposure time is tied to JIT? | Requires handling overlapping windows and standing privileges |

A report may use multiple units, but they must be named separately. Do not combine user percentages and session percentages onto the same "adoption" trend line.

### 3.3. "Access event" requires a stable definition

In this lesson's examples, **a privileged access event** is one confirmed logical activity tied to a principal, a resource, and a work context. Systems may represent it as a session or a utilized activation.

An API request retried five times is not automatically five access needs. Conversely, multiple independent tasks by different principals should not be merged into one "session" merely because they share a target account.

If the platform cannot yet normalize the same unit across all resource types, report by group and disclose aggregation limits.

## 4. What defines a valid JIT access?

An agreed data contract is needed across the PAM team, IAM team, resource owners, and analytics team. For target-privilege-layer JIT, an access event typically requires the following evidence:

1. The real principal is identified and linked to the account or workload exercising the privilege.
2. A valid policy decision exists for the requested resource scope and action. Decisions may be automated; human approval is not mandatory for every access.
3. Activation and finite expiration timestamps exist.
4. The granted privilege scope matches the decision.
5. Actual privileged activity occurred within the active grant window and correlates to the grant.
6. Evidence confirms the temporary privilege ended or was revoked per system mechanisms.
7. Remaining live sessions, tokens, or credentials after revocation are handled according to defined policy.

**Role revocation, session termination, and token invalidation are separate events.** A deleted role assignment does not guarantee every issued token immediately stops working. A closed session does not prove another API credential is no longer usable.

For timely reporting, separate two states:

- **Active JIT or awaiting termination evidence:** grant and timely usage confirmed, but lifecycle has not closed or termination logs have not arrived.
- **Lifecycle-confirmed JIT:** grant, usage, and termination evidence all reconciled per contract.

Official reports must state which status is used in the numerator. If publishing provisional figures based on usage events, a mechanism must update them when revocation errors appear. If using only closed lifecycles, a data finalization window is needed so valid end-of-period JIT accesses are not dropped.

## 5. Companion metrics that belong together

### 5.1. Adoption rate by eligible access events

Select set `D` of confirmed privileged accesses within scope belonging to the group eligible for JIT under policy. Select set `J` of elements in `D` satisfying the report's JIT contract.

~~~text
JIT adoption by access event (%)
  = valid JIT accesses in D
    / total privileged accesses in D
    × 100
~~~

The denominator must come from actual privileged activity across both JIT and non-JIT paths. Counting only logs from the PAM gateway omits direct accesses, artificially inflating the percentage.

If there are no accesses in `D`, the result is **N/A — no observations**, not 0% or 100%.

### 5.2. JIT share across full scope

A resource group may be excluded from the eligible set due to technical constraints. Exclusions reflect current work, but can also make the percentage look better when the hardest systems are set aside.

Therefore, also publish:

~~~text
Full-scope JIT share (%)
  = valid JIT accesses
    / all confirmed in-scope privileged accesses
    × 100
~~~

This metric name highlights the broader denominator. Accompany it with the number of excepted accesses, reasons, and remediation plans. The two ratios are not interchangeable.

### 5.3. Active-principal coverage

~~~text
Active-principal JIT adoption (%)
  = active principals with at least one valid JIT use
    / principals with eligible privileged access in the period
    × 100
~~~

This supports behavioral change tracking. It does not show how many times a person who used JIT still accessed systems outside JIT.

You can add the percentage of principals **using only JIT within the eligible set**, alongside the number of principals still holding standing privileges. Do not put all employees in the denominator if many have no privileged access needs.

### 5.4. Utilization rate after grant issuance

~~~text
JIT grant utilization (%)
  = utilized JIT grants
    / valid JIT grants in cohort
    × 100
~~~

A low rate may indicate users requesting privileges preemptively as backup, unsuitable TTLs, or slow approval workflows. This metric can also be affected by incomplete usage logs; verify data quality before drawing behavioral conclusions.

### 5.5. On-time termination confirmation rate

~~~text
JIT termination confirmation (%)
  = expired grants with policy-compliant termination evidence
    / total expired grants requiring confirmation
    × 100
~~~

The denominator here is due/expired grants, different from the access-event denominator. State the allowed operational buffer, how late-arriving events are handled, and target verification conditions.

### 5.6. Remaining standing privileges

Report remaining persistent privileged accounts or relationships, especially on sensitive resources. A "privileged relationship" can be identified by the tuple:

~~~text
(principal, resource or scope, role or entitlement)
~~~

Wait — let me ensure the exact fence here! In `metrics-003.md` lines 162-164 it is `~~~text`. Let me make sure not to include ```` ``` ```` inside! Let's keep writing cleanly.

Do not count only configured IAM groups because one group can grant access to many resources. Check direct permissions, inherited permissions, nested groups, and credentials capable of out-of-band access outside PAM.

## 6. Calculation example with complete data

An operations team measures production accesses over a month. The team agreed on the counting unit and reconciled PAM gateway logs against target resource logs.

| Observation type | Count | In eligible set? | Lifecycle-confirmed JIT? |
|---|---:|---|---|
| JIT with complete grant, use, and termination evidence | 720 | Yes | Yes |
| Access using standing privileges | 120 | Yes | No |
| Direct access bypassing JIT flow | 60 | Yes | No |
| Used JIT but termination not yet confirmed | 40 | Yes | Insufficient evidence |
| Legacy system with approved technical exception | 60 | No | No |
| Total | 1,000 | 940 eligible accesses | 720 confirmed |

The report uses the lifecycle-confirmed JIT definition:

~~~text
JIT adoption = 720 / 940 × 100 = 76.60%
Full-scope JIT share = 720 / 1,000 × 100 = 72.00%
~~~

If provisional reporting allows the 40 accesses awaiting termination evidence in the numerator, the provisional rate is:

~~~text
(720 + 40) / 940 × 100 = 80.85%
~~~

It must be labeled provisional and disclose the 40 incomplete lifecycles. Do not mix the provisional 80.85% with the official 76.60% on the same trend line without marking them.

In the same month, 50 principals had eligible accesses; 45 principals used JIT at least once:

~~~text
Active-principal JIT adoption = 45 / 50 × 100 = 90%
~~~

90% of principals having tried or used JIT does not mean 90% of all accesses went through JIT. The two results describe two different units.

Suppose additionally there were 30 valid JIT grants with no usage. They do not increase the numerator of the access-based adoption rate. They are analyzed in the grant utilization metric of the corresponding cohort.

Failed accesses before privileges were used also must not be mixed into the "confirmed accesses" denominator. Track them separately to understand the usability of the JIT flow.

## 7. Designing the data flow and evidence

### 7.1. Data sources

At minimum, reconcile these source groups:

- IAM or JIT system: requests, policy decisions, activations, expiration, and revocation.
- PAM or session broker: access sessions, target accounts, real-user linkage, and context.
- Target resources: logins, privilege usage, membership or role changes.
- Inventory: in-scope resources, owners, sensitivity, and platform types.
- Exception registry: justification, expiration, accountable owner, and approvals.
- Alternative access path telemetry: identifying accesses bypassing the PAM gateway.

Every platform does not need to emit identical logs; they must map to a common model with disclosed confidence levels.

### 7.2. Key fields

| Field | Purpose |
|---|---|
| access_id | Logical access identifier after normalization and deduplication |
| principal_id | Real principal identifier; avoid confusion with shared target accounts |
| principal_type | Distinguish humans, vendors, and workloads |
| target_id | Link resource to inventory |
| entitlement_scope | Describe effective role or privilege scope |
| grant_id | Link access to JIT grant; may be null for non-JIT accesses |
| request_id | Reconcile demand and decision, do not use as substitute for access_id |
| event_time | Time the actual action occurred |
| ingest_time | Time the analytics system received the event |
| activated_at, expires_at | Authorized validity window |
| termination_evidence_at | Time termination evidence occurred per defined mechanism |
| policy_version | Explain decision per policy active at that time |
| eligibility_class | Classify eligible, exception, or undetermined |
| classification_reason | Reason for placement in numerator, denominator, or queue |
| evidence_reference | Reference to access-controlled evidence |

Do not store passwords, private keys, or raw tokens in metric data. Operational tables do not need secrets to prove a privilege was granted and used.

### 7.3. Event correlation

A common flow can be represented as:

~~~text
Demand -> Decision -> Grant -> Use -> Termination
                      \-> Unused, auto-expired
~~~

Using `grant_id` or a platform-supported correlation ID is preferable to matching by time alone. If matching by principal, target, and validity window is necessary, identify overlapping grants. Do not arbitrarily assign an activity to the "nearest" grant and treat it as solid evidence.

One grant can serve multiple valid accesses. One access can require multiple entitlements. The data model must handle this relationship before aggregation; directly joining one-to-many tables can multiply counts.

## 8. Query example on normalized data

Suppose there is an analytics table `access_fact`, with one row per unique `access_id`. Boolean columns are already classified from evidence, not merely from application names:

~~~sql
SELECT
    COUNT(*) AS in_scope_accesses,
    SUM(CASE WHEN jit_eligible THEN 1 ELSE 0 END)
        AS eligible_accesses,
    SUM(CASE WHEN jit_eligible AND jit_lifecycle_confirmed
             THEN 1 ELSE 0 END)
        AS confirmed_jit_accesses,
    100.0
        * SUM(CASE WHEN jit_eligible AND jit_lifecycle_confirmed
                   THEN 1 ELSE 0 END)
        / NULLIF(
            SUM(CASE WHEN jit_eligible THEN 1 ELSE 0 END),
            0
          ) AS jit_adoption_pct,
    100.0
        * SUM(CASE WHEN jit_eligible AND jit_lifecycle_confirmed
                   THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS jit_share_all_scope_pct
FROM access_fact
WHERE in_scope = TRUE
  AND privileged_use_confirmed = TRUE
  AND eligibility_class IN ('ELIGIBLE', 'APPROVED_EXCEPTION')
  AND event_time >= :period_start
  AND event_time < :period_end;
~~~

In this illustrative model:

- `jit_eligible` is TRUE strictly when `eligibility_class` is `ELIGIBLE`.
- `jit_lifecycle_confirmed` is TRUE only when evidence satisfies the reporting definition.
- `APPROVED_EXCEPTION` belongs to full scope but not to the eligible set.
- Records with undetermined `eligibility_class` are held in a separate queue, and the queue's count and share must be reported.
- Time parameters are converted to the same time standard before execution.
- Half-open time intervals, from period start up to before the next period start, avoid double-counting at boundaries.

NULL results from a zero denominator must display N/A. Do not replace NULL with 100.

If a classification queue remains, the `in_scope_accesses` column in the result above only reflects classified observations, not the entire actual scope. Dashboards must label it appropriately, disclose the queue, and treat results as provisional when the unclassified portion is significant. Do not silently drop them to boost the rate.

The query only illustrates aggregation. Source verification, deduplication, grant correlation, and revocation confirmation must happen beforehand; those conditions cannot be inferred from a percentage formula.

## 9. Time, cohorts, and data quality

### 9.1. Choosing when an observation enters a period

Access start time can be used to assign the reporting period. If a session crosses midnight, the session is still counted once in its starting period. When measuring privileged duration, duration should be split across periods.

Distinguish between:

- Cohort by request time: suited for analyzing demand and approvals.
- Cohort by activation time: suited for analyzing grant lifecycle.
- Cohort by usage time: suited for access-based adoption rates.

Do not take grants created last month as the denominator for this month's grant utilization and compare against usage events created only this month if the two sets do not belong to the same cohort.

### 9.2. Late-arriving data and unclosed lifecycles

A JIT access at month-end may not yet have expired before the dashboard runs. This is not automatically a revocation failure.

Define cutoff timestamps, data wait windows, and report update rules. For instance, an organization can display daily operational dashboards labeled provisional, then finalize monthly reports after an agreed completion window. Wait windows must reflect actual source lag and grant durations, not be chosen to hide incidents.

Expired grants missing termination evidence require investigation. Do not equate "missing log" with "privilege still exists," nor assume "no error log" means revocation succeeded.

### 9.3. Data quality checks

Before interpreting trends, know:

- Are required sources sending logs completely and on time?
- Are `access_id` values duplicated due to replays, retries, or multiple collectors?
- Is there significant clock skew between grant sources and targets?
- How many activities fail to map to a principal or target?
- Does inventory cover sensitive resources completely?
- Do termination events confirm actual revocation or merely that a command was sent?
- Did schemas, connectors, or classification policies change during the period?

Data quality metrics such as percentage of resources with telemetry, event lag, and unclassified observations should sit alongside JIT adoption. You cannot claim accurate rates across the full scope while blind spots remain.

## 10. Cohort breakdown to avoid wrong conclusions

An aggregate rate can increase while the highest-risk group makes no progress. For example, workloads generating tens of thousands of short-lived JIT operations can drown out a few dozen direct administrative logins to payment systems.

Break down at minimum by:

- Resource sensitivity level.
- Production versus other environments.
- Humans, vendors, and workloads.
- Platform or JIT mechanism.
- Operations teams and resource owners.
- Work type: routine operations, deployment, emergency.
- Standing privileges, bypasses, exceptions, and undetermined data.

Overall access-based rates must be calculated as **total numerator divided by total denominator**, not the simple average of group rates.

For example, group A has 9/10 JIT accesses and group B has 10/100 JIT accesses. The combined rate is 19/110 = 17.27%, not the average of 90% and 10% equaling 50%.

If the organization wishes to prioritize risk, it can design an additional weighted score by resource group. The weight selection must be published and reported separately from the access-based rate; do not rename that score "percentage of JIT accesses."

## 11. Setting operationally grounded targets

No single adoption threshold suits every organization. Targets should derive from baselines, sensitivity, platform capabilities, and standing-privilege removal roadmaps.

An illustrative target agreement might include:

- Increase adoption quarterly on systems already supporting JIT.
- Maintain an owner and expiration date for every technical exception.
- Do not increase standing privileges on sensitive resource groups without review.
- Handle any overdue grant lacking termination confirmation via operational incident processes.
- Track wait times and task completion rates to ensure JIT meets operational needs.

Do not inflate adoption by forcing users to open unnecessary JIT sessions. Consolidating one task into fewer sensible sessions may lower the JIT session count while improving operations.

Targets must specify numerator, denominator, measurement period, data sources, metric owner, and cutoff conditions. When changing definitions, version them and explain the impact on comparability.

## 12. From low metrics to improvement actions

### 12.1. Many JIT users yet many non-JIT accesses

Examine teams that have used JIT at least once yet maintain standing administrative paths. Causes may include outdated runbooks, unintegrated tools, background tasks, or unrevoked inherited rights.

Appropriate action is identifying the access paths, owners, and work needs; completing the JIT workflow; and removing excess rights via change management. Training users alone will not eliminate remaining inherited privileges.

### 12.2. Many grants issued but unused

Compare approval times against when work needed to start. Check whether users request preemptively just in case, pick overly long TTLs, or cannot use the privilege after activation.

Do not interpret all unused grants as abuse. Tasks may have been canceled or systems may have self-recovered before intervention was needed.

### 12.3. High adoption but unconfirmed privilege termination

Prioritize investigating revocation mechanisms, connectors, sessions, and credential lifecycles. A revocation failure can turn a temporary privilege into one lasting far longer than intended. High adoption scores do not compensate for this defect.

After remediation, update affected classifications and reports if the metric contract requires termination evidence.

### 12.4. Adoption drops after expanding inventory

Separate the impact of adding resources into scope from behavioral changes on the existing group. Display side by side:

- Trend on the stable scope.
- Current full-scope rate.
- Count of newly added resources and transition backlog.

Discovering additional non-JIT accesses may worsen the ratio while improving risk visibility. Do not exclude new data merely to keep the trend line rising.

## 13. Measurement practices that produce misleading results

**Counting approved requests instead of usage activity.** An approved request may not be activated, may not work, or may never be used.

**Using only JIT gateway logs as the denominator.** Without observing other paths, the report describes only gateway traffic, not total privileged access.

**Narrowing the eligible set when encountering hard-to-migrate systems.** Exceptions must have justification, an owner, and an expiration; always show their impact in the full-scope rate.

**Treating short-lived credentials as sole proof.** Credentials may carry overly broad privileges, differ in actual lifetime from expectations, or allow sessions to outlive the credential.

**Ignoring standing privileges of the same principal.** A person may use JIT for most work yet retain standing admin rights. Adoption must accompany entitlement inventories.

**Mixing human and automation activity without segmentation.** High automation volume can make aggregate numbers obscure human and vendor issues.

**Treating a denied grant as an adoption failure.** Policy-compliant denials may be the desired outcome. Track decision accuracy and valid task completion separately.

**Changing counting units between periods.** Switching from counting sessions to counting commands can shift percentages while behavior stays unchanged.

## 14. Practice exercise

### Scenario

A scope has 600 confirmed privileged accesses during the week:

- 420 lifecycle-confirmed JIT accesses.
- 30 accesses used JIT without termination evidence yet.
- 90 accesses used standing privileges even though resources support JIT.
- 20 direct accesses bypassed JIT on eligible resources.
- 40 accesses occurred on systems with approved technical exceptions.

Additionally, 20 failed privileged logins generated no usage; 15 valid grants went unused. There were 24 principals with eligible accesses, and 18 principals used confirmed JIT.

### Questions

1. Calculate adoption rate by eligible access using the lifecycle-confirmed definition.
2. Calculate full-scope JIT share.
3. Calculate active-principal JIT adoption.
4. Explain how to handle the 30 accesses awaiting evidence, 20 failed logins, and 15 unused grants.
5. Choose two priority improvement actions and specify additional evidence to collect.

### Suggested solution

The eligible set has 600 − 40 = 560 accesses. The official numerator has 420 accesses.

~~~text
JIT adoption = 420 / 560 × 100 = 75.00%
Full-scope JIT share = 420 / 600 × 100 = 70.00%
Active-principal adoption = 18 / 24 × 100 = 75.00%
~~~

The 30 accesses awaiting evidence remain in the eligible-access denominator but do not yet enter the official numerator. Separate grants still within their window from overdue grants and late-arriving logs.

The 20 failed logins and 15 unused grants do not belong to the 600 confirmed usage accesses. They require separate analysis tables; do not use them to inflate the numerator or alter the access-based denominator.

Two sensible improvement priorities are investigating the 30 accesses missing termination evidence and analyzing the 110 standing or bypass accesses. Specific prioritization also depends on target sensitivity, current privilege states, and potential work disruption.

## 15. Checklist for an auditable JIT adoption report

- Scope, reporting period, time zone, and counting unit are defined.
- Access-layer JIT is distinguished from temporary privileges on target resources.
- Evidence definition for numerator inclusion is established.
- Non-JIT access paths are observed and telemetry blind spots are disclosed.
- Numerator and denominator share the same set, period, and unit.
- Exceptions, classification queues, and unclosed lifecycles are disclosed.
- Deduplication, one-to-many joins, overlapping windows, and late data are handled.
- Standing privileges and termination quality appear alongside adoption.
- Sensitive resources, humans, vendors, and workloads are segmented.
- Results link to owners, root causes, and concrete improvement actions.

JIT adoption is useful when it reflects privileged needs fulfilled through time-bound privileges, with a broad enough denominator and clear enough evidence. The metric's governance value lies in pinpointing remaining standing privileges, bypass paths, or operational gaps that need resolution.
