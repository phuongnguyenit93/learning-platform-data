# Assurance Anti-Pattern: Not Verifying Remediation

## 1. “Fixed” Does Not Equal “Verified Remediated”

In a **security assurance** program, **remediation** is the repair or change work aimed at resolving a **finding**, vulnerability, control weakness, or risk cause. **Remediation verification** (*retesting*) is the step of collecting and evaluating **fresh evidence** to confirm the fix **genuinely resolves the failing condition across the right scope**, introduces no major new deviations, and holds its effectiveness as expected.

**The “Not Verifying Remediation” anti-pattern** appears when an organization transitions a finding to **Closed/Resolved** solely because:

- An engineer merged a pull request or posted “fixed.”
- A Jira/GRC ticket moved to `Done`.
- A vendor announced a patch release.
- A configuration updated or a script exited cleanly.
- A dashboard flipped from red to green without checking sources, populations, or rules.
- A manager approved a plan or risk without verifying the outcome.

Those events may be **evidence that an action occurred**, not necessarily **evidence that the original defect was resolved**.

For example, a finding flags a service account with overly broad production write permissions. An operator edits the role policy in Git and closes the ticket. Yet in production, the old privilege remains effective through **another inherited group**. Without checking effective privileges and inheritance paths, the finding closes while risk remains live.

Within the **Assurance Anti-Patterns** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the objective is **evidence-based evaluation that systems meet security objectives**—spanning risk analysis, requirements, and security controls through testing, auditing, and finding remediation. This lesson focuses on **detecting and preventing false assurance conclusions caused by unverified remediation**, especially across CI/CD, IAM, cloud, detection, backups, third parties, and continuous change control.

After this lesson, learners will be able to:

1. Distinguish **remediation action**, **implementation evidence**, **retest evidence**, **effectiveness conclusion**, and **finding closure**.
2. Define finding closure criteria **before deploying fixes**.
3. Design positive, negative, boundary, bypass, and regression tests targeting the root cause.
4. Verify **population, scope, period, environment, actual state**, and evidence quality.
5. Handle **fail, partial, inconclusive** outcomes, residual deviations, and exceptions.
6. Build workflows, templates, metrics, and monitoring checks to prevent false closures.

## 2. Distinguishing Repair, Verification, and Record Closure

| Concept | What It Actually Represents | Example |
|---|---|---|
| **Finding** | Non-compliant condition or insufficient evidence against criteria | An IAM group holds unapproved admin privileges |
| **Remediation plan** | Approach, ownership, and repair milestones | Narrow role to read-only, revoke group membership |
| **Remediation implementation** | Repair action executed | IaC updated, role policy applied |
| **Implementation evidence** | Proof of execution process | PR merge, CI deploy ID, change record |
| **Remediation verification** | Checking whether the failing condition **still exists** in real scope | Query effective privileges across full population, test access |
| **Regression test** | Checking the fix did not break legitimate functions/controls | Authorized accounts can still read data |
| **Effectiveness assessment** | Evaluating control performance over required time/conditions | Monitor new grants and out-of-workflow privilege paths |
| **Risk reassessment** | Assessing post-fix residual risk, including new assumptions/flaws | Old tokens unrevoked, vendor permissions |
| **Finding closure** | Governance decision recording completion per closure criteria with evidence | Reviewer approves closure post-retest |
| **Exception/risk acceptance** | Authorized decision for deviation or residual risk | Time-bound acceptance when unfixable; **not technical compliance** |

An action may follow the **plan** faithfully while the plan **fails to fix the root cause**. Conversely, a finding may receive temporary exposure reduction without full resolution. Records must preserve these distinctions.

### 2.1. Two Non-Interchangeable Questions

- **Implementation question:** “Did we do what we promised?”
- **Effectiveness question:** “After that action, can the original risk/non-compliant condition still happen across the target population and critical scenarios?”

Both require separate evidence. Never infer “Yes” to the second solely from “Yes” to the first.

## 3. Why Is This Anti-Pattern Dangerous?

Closing findings without retesting breeds **false assurance**:

1. **Residual exposure masked:** a bypass path persists while dashboards report fixed.
2. **Recurring control weaknesses:** pipeline defects or guardrail gaps remain unaddressed, letting deviations return.
3. **Distorted reporting denominators:** open finding counts fall while exposed assets stay unchanged.
4. **Broken audit trails:** assessors cannot connect repair evidence to live state.
5. **Unintentional risk acceptance:** leadership assumes risk vanished and skips governance or monitoring.
6. **Recurring incidents:** systems continue permitting behaviors already flagged as dangerous.
7. **Metric-driven remediation:** operations optimizes closing tickets instead of meeting control objectives.

The core defect is a **broken reasoning chain**:

```mermaid
flowchart TD
    F["Finding: control fails criteria"] --> P["Remediation plan"]
    P --> A["Execute action: code/config/ticket"]
    A --> X["Anti-pattern: mark Closed immediately"]
    A --> T["Proper: verify outcome across live scope"]
    T --> Q{"Criteria met and evidence sufficient?"}
    Q -->|Yes| C["Reviewer conclusion + evidence-backed closure"]
    Q -->|No| R["Keep finding open, remediate or assess risk"]
    Q -->|Insufficient data| U["Inconclusive: gather additional evidence"]
    R --> P
    U --> T
```

**Closed ticket counts** can be useful operational metrics, yet **never prove** controls work effectively. A credible assurance program proves post-action state and discloses limits.

## 4. Signs of “Not Verifying Remediation”

| Sign | What Could Be Wrong | Question Reviewers Should Ask |
|---|---|---|
| “Fixed” supported only by PR link | Code may not have reached production | Which build runs in runtime? |
| Ticket closed right at deploy | Verification window insufficient | Are there post-deploy tests? |
| “Patch installed” from package manager only | Flaw may sit in another process/container | What is running live and is it still exploitable? |
| “Rule enabled” proven by screenshot | Rule may receive zero telemetry | Did a synthetic event reach alert/case? |
| “MFA enforced” tested only via browser login | APIs/local admins/service identities may bypass | Were all relevant paths inventoried and tested? |
| “Backup passed” from green job | Data may be inconsistent | Are there restore tests, data checks, and RTO/RPO? |
| “WAF fixed vulnerability” | App-layer flaw remains present | Was code patched or merely exposure masked? |
| “No alerts after fix” | Collector may be broken | Are there health/coverage checks? |
| “Vendor says resolved” | Vendor report may exclude customer tenant | Are there independent tests or customer evidence? |
| “One server retested” | Other servers/regions unchecked | Where was population reconciled? |
| “Evidence unavailable, assume pass” | State cannot be verified | Why not record INCONCLUSIVE? |
| “Risk accepted, close as remediated” | Conflates governance decision with technical fix | What are the obligation and residual risk statuses? |

**Closing findings without evidence** is not just paperwork sloppiness—it creates blind spots hiding why further action is required.

## 5. Proper Model: From Finding to Verified Conclusion

A workflow can be structured around nine gates:

```mermaid
flowchart TD
    A["01. Confirm finding, criterion, condition, evidence"] --> B["02. Root cause + risk scenario"]
    B --> C["03. Scope/population + acceptance criteria"]
    C --> D["04. Remediation design, owner, change plan"]
    D --> E["05. Controlled fix deployment"]
    E --> F["06. Verify actual state + positive/negative tests"]
    F --> G["07. Reconcile population, evidence quality"]
    G --> H{"Pass / fail / inconclusive?"}
    H -->|Pass| I["08. Independent review + residual risk"]
    H -->|Fail| J["Further action + retest, keep finding open"]
    H -->|Inconclusive| K["Restore evidence sources / inspect blind spots"]
    J --> D
    K --> F
    I --> L["09. Auditable closure; monitor regressions"]
```

Not every finding needs identical tests or reviewers. **Risk tiers and obligation sources** dictate review rigor, cadence, and methods; however, **findings must close only on defined evidence, never dashboard pressure**.

### 5.1. Recommended Statuses

Reference statuses:

- `open`: finding confirmed.
- `remediation_planned`: plan and owner assigned.
- `in_progress`: implementation underway.
- `implemented_pending_retest`: change recorded, **effectiveness unverified**.
- `retest_failed`: verification shows condition remains wrong.
- `retest_inconclusive`: missing data/reproducibility.
- `verified`: evidence satisfies criteria within scope/period.
- `closed_verified`: closure approved by authority with evidence.
- `risk_accepted_or_exception`: separate governance path, **not verified fixed**.
- `reopened`: finding recurred or prior closure evidence invalidated.

Exact labels depend on your GRC/issue tracker. What matters is keeping **distinct meanings unmerged**.

## 6. Re-Verify Original Criteria Before Testing

A common mistake is testing what **the fixing team wants to show**, instead of what **the finding actually flagged as failing**.

Standardize findings with:

> **Criterion**: Condition required by active requirements.  
> **Condition**: Observed non-compliant state.  
> **Population**: Subjects truly in scope.  
> **Period**: Window or point in time to evaluate.  
> **Risk scenario**: Paths leading to harm.  
> **Evidence**: Discovery source and reproducible method.

Example:

- **Original finding:** a service identity holds `storage.objects.delete` on customer data without business need.
- **Remediation:** reduce permissions in the repository's policy file.
- **Flawed retest:** verify the IaC file no longer contains `storage.objects.delete`.
- **Proper retest:** check **effective permissions** of the identity in the runtime account, inherited grants via groups/roles/trusts, still-valid tokens, and execute allowed/forbidden actions on equivalent test resources.

If requirements apply to a specific asset set, reviewers must check exact **versions and applicability**. If scope expands legitimately, evaluate whether to widen the old finding or open a new one rather than silently applying narrow results organization-wide.

## 7. Root Cause vs. Symptom: Where Must Fixes Land?

Remediation often fails by fixing only **one symptom** of a defect.

Example of an exposed cloud bucket:

- **Symptom:** bucket A has a public policy.
- **Immediate action:** block public access on bucket A.
- **Probable root cause:** default IaC template grants wide access; missing admission/policy gate; console admins can bypass.
- **Risk scenario:** newly created buckets continue defaulting to public while holding student data.
- **Sustainable fix:** update templates, add guardrails, fix permissions and drift detectors, reconcile sibling buckets.
- **Retest:** bucket A is private; test new template in test env; scan buckets built from that template; negative-test gate rejection of public configs; check console bypasses.

**Remediation can fix a specific condition without fixing the structural root cause.** Organizations may close the narrow finding if criteria allow while tracking a **separate root-cause finding/action** with appropriate owner/criticality. What is disallowed is claiming the entire **control system** is fixed based on one asset.

### 7.1. Cause Trees and Assumptions

To avoid “picking plausible stories,” record:

- Primary root-cause hypotheses.
- Evidence supporting or refuting each hypothesis.
- Dependencies that could reintroduce deviations.
- A **falsifiable test** for the fix hypothesis.

For example, “bug from missing API validation” holds only when tests show invalid requests pass through **the exact API path and runtime build**, not merely a UI screenshot.

## 8. Write Acceptance Criteria Before Fixing

**Acceptance criteria** describe **measurable outcomes** reviewers use to evaluate remediation, anchored to requirements, scope, and threat scenarios.

Practical template:

> **[Subject/population]** must **[achieve state or behavior]** in **[environment/period/conditions]**, verified by **[method, sources, positive/negative tests]**, within **[justified thresholds/exceptions and data-quality constraints]**.

MFA finding example:

> “All human privileged identities in production tenant A must require policy-compliant strong authentication across inventoried interactive admin paths; password-only login attempts must fail; API, emergency, and non-human paths must be verified per respective requirements; unobserved sources must be listed separately.”

Log retention finding example:

> “Mandatory audit event classes from inventoried critical production assets must be retrievable from retention storage across the policy window and duration. Verify via historical event-ID retrieval tests, source coverage, and log pipeline health—not merely inspecting one bucket's `retention_days` property.”

### 8.1. Criteria Strength Checklist

1. **Traceability:** cites criterion/requirement ID and version.
2. **Population:** specifies who/what sits in scope.
3. **Method:** which test or query evaluates it?
4. **Positive path:** does legitimate behavior still work?
5. **Negative path:** is forbidden behavior genuinely blocked or detected?
6. **Boundary/bypass:** secondary paths, inherited permissions, other networks, or tenants?
7. **Temporal:** snapshot, full period, or post-stabilization window?
8. **Data quality:** evidence completeness and reliability conditions?
9. **Owner/reviewer:** who tests, who evaluates, and who closes?
10. **Failure path:** how are FAIL/UNKNOWN handled?

You need not test every impossible edge case. Yet you must prove **major branches per risk scenario** were checked or disclose limitations.

## 9. Before/After Evidence: Compare Matching Subjects

Remediation verification often compares pre- and post-fix states. Ensure evidence sets remain comparable.

| Attribute | Before | After | Risk If Inconsistent |
|---|---|---|---|
| Asset ID | Asset with finding | Exact matching asset/identity | Tested wrong host |
| Scope | Production tenant/region | Same scope or documented delta | Concluded from staging |
| Version | Flawed runtime/config | Fixed runtime/config | Scanned right code, deployed wrong build |
| Time | Discovery point/period | Post-confirmed deployment | Tested before fix took effect |
| Tool/rules | Scanner or test method | Compatible/reviewed rule version | Compared different criteria |
| Population | Affected asset/identity set | Reconciled current set | Missed new assets |
| Permissions | Pre-fix effective rights | Post-fix effective rights | Missed inherited rights |
| Evidence source | Trusted cloud/IAM/app log | Equivalent source or documented shift | Read stale dashboard cache |
| Residual gaps | Unknown portions | Unresolved portions | Closed overall despite UNKNOWN |

A line `vulnerabilities: 0` on a newer scanner **does not automatically prove** all findings are fixed if the scanner lost read permissions, assets fell out of scope, or rules were disabled.

### 9.1. Preserve Fail History

Never delete pre-fix evidence after obtaining passing evidence. Audits must see **when deviations existed, when fixes deployed, and when outcomes were verified**.

A post-fix PASS does not turn prior non-compliant days into PASS. If requirements span the full period, reports must show **duration, impact, and non-compliant intervals**.

## 10. Population: Testing a Sample Is Not Testing Everything

Remediation may span large populations:

- Every privileged account in a tenant.
- Every server built from a flawed gold image.
- Every namespace using an admission policy.
- Every bucket created from a misconfigured template.
- Every detector using the same buggy parser.
- Every database replica in a DR topology.

If a fix passes on **one** target, never extrapolate that **all** targets are fixed. Depending on objectives:

1. Define the **universe** from authoritative inventories and discovery sources.
2. Separate **affected**, **not affected**, and **not assessed** with rationale.
3. Choose **full-population checks** where feasible and appropriate.
4. When sampling, state method, denominator, selection criteria, and inference limits.
5. Reconcile new/ephemeral assets and targets missing from post-fix snapshots.
6. Report **PASS, FAIL, UNKNOWN, NOT_APPLICABLE**, never silently dropping UNKNOWN.

### 10.1. 80-Workload Example

A control-agent finding across **80 workloads** requires repair. Post-rollout:

| Retest Result | Workloads | Meaning |
|---|---:|---|
| Evidence agent works properly | 69 | Verified PASS |
| Agent still broken or wrong policy | 7 | Confirmed FAIL |
| Lacking reliable telemetry | 4 | INCONCLUSIVE |
| **Total** | **80** | **Declared population** |

Evidenced PASS rate = **69/80 = 86.25%**; fail = **7/80 = 8.75%**; unknown = **4/80 = 5%**. If the objective requires all workloads passing, **the population-level finding cannot close**. Note 69 fixed while keeping gaps open for the remaining 11.

86.25% **is not the probability that “risk dropped by 86.25%”**; it merely describes the verified passing proportion of the confirmed set.

## 11. Which Test Types Fit Remediation?

| Test Layer | What Does It Check? | Example | Limitation |
|---|---|---|---|
| **Static/design** | Code, policy, architecture fixed as planned? | Diff, IaC policy, PR review | Does not verify runtime |
| **Build/integration** | Fix did not break integrations? | Authz API and workflow tests | Env may differ from production |
| **Deployment verification** | Right artifact/config deployed? | Image digest, rollout audit | May not check behavior |
| **Configuration validation** | Actual config meets criteria? | IAM effective policy, cloud settings | Snapshots omit history |
| **Positive functional test** | Legitimate behavior still works? | Authorized user reads resource | Does not prove blocking excess rights |
| **Negative/security test** | Forbidden behavior genuinely blocked? | Unauthorized write denied | Covers tested cases only |
| **Bypass/adversarial test** | Do alternate routes bypass the fix? | Legacy API, network path, cross-account access | Needs threat model and test authorization |
| **Operational monitoring** | Does control stay effective over time? | Telemetry health, drift alerts, periodic re-eval | Has lag and blind spots |
| **Recovery/DR exercise** | Does restore or rollback meet targets? | RPO/RTO, consistency, dependency checks | Bounded to rehearsed scenario |
| **Independent review** | Are evidence, scope, and logic sufficient? | Review finding and retest package | Does not replace technical data |

**Not every finding needs a full penetration test.** Testing must be **commensurate with risk, control objective, and how the fix could fail**. For IAM flaws, checking effective permissions and bypass paths matters far more than an unrelated unit test.

## 12. Negative Tests: Proving Dangerous Behavior Is Blocked

**Positive tests** prove systems do what is allowed. **Negative tests** prove systems **disallow what is forbidden** under defined assumptions.

Example finding: “read-only users must not delete student records”:

- Positive: read-only user can read in-scope data.
- Negative: same user calls DELETE API on an appropriate test resource → denied.
- Boundary: user authorized in tenant A cannot delete tenant B data.
- Bypass: test legacy API endpoints, batch jobs, or direct storage access.
- Audit: denied attempt logged per requirement.
- Regression: negative test keeps running across future releases.

Testing only positive paths leaves the risk that the API still accepts forbidden actions even though the UI hid the delete button.

### 12.1. Setting Falsifiable Test Conditions

A strong retest starts with an **observable falsifying hypothesis**:

> “If remediation is incomplete, an unauthorized request to endpoint B can still return success.”

Test scenarios actively seek **valid counterexamples** within authorized bounds. Upon denial, check **the reason for denial**, active identity, API version, resource state, and request ID. A random network timeout is never proof that authorization controls worked.

## 13. Boundaries and Bypasses: Where Remediation Most Often Fails

When designing retests, do not test only **the main path**:

| System | Main Path Fixed | Bypasses Commonly Needing Checks |
|---|---|---|
| Web app | UI login | API tokens, SSO fallback, legacy admin endpoints |
| IAM | Direct role assignment | Group inheritance, cross-account trust, break-glass |
| Cloud | IaC network rule | Console/API edits, other security groups, secondary public IPs |
| WAF | HTTP via proxy | Direct origin, alternate hostnames, non-HTTP protocols |
| Kubernetes | Admission gate | Namespace exemptions, privileged controllers, direct kube API |
| Database | Application validation | Batch imports, stored procedures, direct DB accounts |
| Logging | Parser rule | Source dropouts, schema drift, delayed events |
| Backup | Backup job | Key recovery, data consistency, vault deletion rights |
| Vendor SaaS | SSO access | Local vendor admins, support APIs, personal tokens |

**An untested bypass is an assurance limitation**, not proof the flaw still exists. Document **impact if the bypass is real**, needed tests/evidence, and owners.

If an actual bypass is found, keep status **FAIL or PARTIAL** per criteria rather than declaring full remediation simply because “the main path is blocked.”

## 14. Post-Deployment Production Checks: Do Not Confuse Staging With Runtime

A fix can pass tests yet **never ship or fail to take effect in production** due to:

- Merging to wrong branch; building artifact from wrong commit.
- Pipeline succeeding with partial rollout.
- Production config map/feature flag left un-updated.
- Cloud provider policy propagation lag or post-deploy drift.
- IAM rights lingering via old tokens, nested groups, or replicas.
- Database migration skipped in one region.
- Containers running old image digests despite updated manifests.
- CDN/caches or service mesh routes still pointing to the buggy endpoint.

A typical verification chain:

```mermaid
flowchart LR
    A["Finding + acceptance criteria"] --> B["Reviewed code/config change"]
    B --> C["CI build + tests"]
    C --> D["Artifact digest / manifest"]
    D --> E["Production deploy event"]
    E --> F["Runtime state + version/config"]
    F --> G["Security retest on live subject"]
    G --> H["Reviewer decision and evidence"]
```

**Build PASS** proves only one step. Production requires verifying **target environment, running version, applied resources, and control objective alignment**.

### 14.1. Never Run Reckless Destructive Tests in Production

Negative/bypass tests can mutate data, open access, or fire alerts. Use approved test plans with **synthetic identities, test resources, isolated environments**, or safe equivalent methods. If direct production tests are unsafe, record **environment parity and limitations** instead of assuming lab results apply 100%.

## 15. Case 1 — Vulnerability Patching: “Patch Installed” Yet Finding Persists

**Finding:** a production API runs a library version with a confirmed vulnerability per organizational criteria.

**Fix action:** developers bump the dependency, CI passes, and a new image builds.

**Anti-pattern:** closing the finding as soon as the package manifest changes.

Reasons remediation may remain incomplete:

1. Production image still holds the old library due to mutable registry tags.
2. Another module bundles the vulnerable library.
3. Dependency updated, yet an endpoint holds **equivalent logic flaws** independent of the old library.
4. Scanner lost visibility into runtime layers or used stale vulnerability databases.
5. Three replicas exist; only two rolled out.
6. Upgrading the library introduced authentication or compatibility defects.

**Recommended retest:**

| Test | How to Check | Evidence |
|---|---|---|
| Right build | Compare commit, build run, image digest | Source/provenance and digest |
| Right runtime | Inspect all production replicas | Deployment audit and runtime inventory |
| Specific flaw | Scan deployed image/digest with matching tool/policy | Finding ID, tool/version, result |
| Dangerous behavior | Safe negative test per risk scenario | Request ID, response, controlled test |
| Legitimate function | Regression/integration checks | Test run, synthetic data |
| Sustained protection | Detect dependency drift, re-scan on fresh feeds | Policy version, scan schedule |

**Conclusion:** if 1 replica still runs the old image, release status may be **partial**; do not record “fixed across all instances.”

For severe flaws, immediate containment and exploit monitoring may be needed rather than waiting for routine retest cycles if active attacks appear.

## 16. Case 2 — IAM: Revoke Ticket Closed While Access Remains Live

**Finding:** an offboarded vendor account retains administrative privileges.

**Remediation action:** IAM removes directory group membership and closes the ticket.

**Unchecked points:**

- Account retains direct cloud or SaaS roles.
- Trust relationships allow cross-account role assumption.
- Tokens/API keys/sessions stay valid despite membership changes.
- Local admin exists in a legacy system outside central directory.
- Vendor-created service accounts lack owners.
- Changes failed to replicate to one region.

**Better acceptance criteria:** “Vendor identities in termination scope no longer hold effective privileged access to production resources, and linked credentials/sessions are revoked per policy; all grant paths inventoried and verified.”

**Retest:**

1. Pull **vendor identity population** from contracts, IAM, and relevant inventories.
2. Check direct grants, nested groups, trusts, and privilege elevation paths.
3. Verify token/session status within system capabilities.
4. Attempt the disallowed action as a negative test in an authorized scope.
5. Save IAM audit events and post-fix permission snapshots.
6. Check automated deprovisioning to prevent recurrence.

An “access removed” ticket lacking **effective permissions verification** does not prove revocation succeeded.

## 17. Case 3 — Cloud/IaC: Clean Repository While Live Config Remains Wrong

**Finding:** a production security group exposes admin ports to the Internet outside policy.

**Fix:** IaC module narrows source CIDR to management networks.

**Anti-pattern:** reviewer checks the Terraform diff and marks the finding closed.

Risks:

- `terraform apply` never ran or targeted a different workspace.
- A duplicate resource was created manually outside IaC.
- Another security group allows the same traffic path.
- Load balancers/routes/NATs or external firewalls create another route.
- Post-fix config drift reopens the rule.
- Newly launched production assets pull an old template.

**Retest must check:**

- **IaC plan and apply events** bound to exact account/region/resource.
- Actual security group and effective traffic paths.
- Negative network test from disallowed external origins.
- Positive test from valid management networks to preserve ops.
- Inventory of sibling security groups tied to the same endpoint.
- Drift detection and tests on newly provisioned assets.

If another public route reaches the endpoint, **remediation failed to block out-of-scope access**, even though the target rule itself was edited accurately.

## 18. Case 4 — Logging/Detection: Rule Fixed Yet Zero Alerts Fire

**Finding:** a privilege-escalation detection rule fails to alert on unusual IAM grants.

**Action:** detection engineer edits the filter expression and enables the rule.

**Anti-pattern:** treating `enabled=true` or a query screenshot as proof the rule works.

Meaningful checks must run **end-to-end**:

```mermaid
flowchart LR
    A["Synthetic/authorized IAM event"] --> B["Source log"]
    B --> C["Ingest + parser"]
    C --> D["Detection rule"]
    D --> E["Alert"]
    E --> F["Case/ticket"]
    F --> G["On-call triage + decision"]
```

Capture event IDs, timestamps, source logs, parser versions, rule versions, alert IDs, case IDs, and responder acknowledgement/investigation results. A rule matching queries yet disconnected from alert routing **fails detection and response objectives** when requirements span both.

### 18.1. Two Failure Types to Separate

- **Confirmed detection failure:** valid test event fired, zero alerts per criteria.
- **Inconclusive:** lacking log/source evidence to know whether the event reached the evaluator.

Never convert “no alerts” into “zero false positives” when telemetry is broken. Never perform real dangerous privilege escalations in production solely to test; use controlled simulated events or isolated environments, noting limitations.

## 19. Case 5 — Backup: Green Jobs Do Not Equal Recoverability

**Finding:** an order service cannot prove recovery within **15-minute RPO, 2-hour RTO** per BIA.

**Action:** SRE increases backup frequency and dashboards show job success.

**Anti-pattern:** closing the finding right after two consecutive backups succeed.

Distinguish:

| What Must Be Proven | Useful Evidence | Insufficient If Only |
|---|---|---|
| Recovery point fresh enough | Restore test with timestamp and consistent data | Backup job timestamp |
| Restore capability | Recovery outcome in controlled environment | Backup file exists |
| Actual RPO | Measured data loss from simulated failure to consistent point | Archive creation time |
| Actual RTO | Time to reach **defined business functionality** | Database process started |
| Backup protection from deletion/edits | IAM separation, immutability, and negative tests | Storage encryption enabled |
| Operational dependencies | Keys, DNS, IAM, queues, networking, app validation | Restoring database alone |

**Hypothetical example:** drill disrupts service at 10:00, consistent recoverable data point is 09:40, business resumes at 11:30. Actual RPO **20 minutes** → **misses** 15-minute target; RTO **90 minutes** → meets 2-hour target. Cannot close a top-level finding requiring **both RPO and RTO** merely because RTO passed.

If full-scale drills are infeasible due to risk or cost, disclose drill scope, inference model, and unproven portions.

## 20. Case 6 — Third-Party: “Vendor Fixed It” While Customer Tenant Remains Exposed

A SaaS storing student data has a finding: overly broad data export rights.

The provider announces a fix, yet:

- The new feature ships only in an edition not enabled on the org's tenant.
- Customer-managed tenant roles keep the old settings.
- Vendor's report covers the core product while omitting the active plugin.
- Vendor support retains old access tokens.
- Vendor evidence covers a prior period or different environment.

**Retest under shared responsibility:**

1. Verify **vendor's committed scope** and fix version.
2. Reconcile tenant configs, data/roles under customer control.
3. Test export rights across SSO, local, API, and support branches.
4. Save vendor evidence **and** live tenant verification results.
5. Document gaps lacking vendor evidence and make appropriate risk/contract decisions.

A vendor `resolved` note does not permit closing findings on **tenant configuration** when that layer sits under customer accountability.

## 21. Case 7 — Privacy/Data Protection: Fixing the Main Path, Forgetting Copies

**Finding:** PII is written to application logs violating policy.

**Remediation:** new code masks one sensitive field prior to logging.

Must test:

- Other entrypoints: batch jobs, API v1, error handlers, audit trails.
- Do exceptions, debug logs, and distributed traces carry raw payloads?
- Were historical log files handled per retention/deletion obligations?
- Do downstream sinks like SIEM, data lakes, and vendor monitoring hold copies?
- Did new masking strip fields needed for incident response?
- Do tests with synthetic sensitive values catch leaks?

**Key distinction:** fixing code to **stop emitting new data** differs from **handling previously stored data**. If obligations require cleaning historical records, deploying masking alone cannot close the full finding.

Keep real PII/secrets out of evidence and test logs; use synthetic fixtures, hashes/references, or minimized data per policy.

## 22. Case 8 — Exceptions and Compensating Controls: Never Rename Deviations as “Fixed”

A legacy system lacks MFA, so the organization places it behind an identity-aware proxy and approves a time-bound exception.

At least three separate states exist:

- **Primary requirement:** app still lacks native MFA (if that is the real requirement).
- **Compensating control:** proxy reduces risk on covered paths, requiring bypass tests.
- **Governance:** exception/risk acceptance valid for scope and expiry if obligations permit.

**Anti-pattern:** flipping the finding to `fixed` simply because the exception was approved.

Better phrasing:

> “Root deficiency remains unremediated. Compensating controls are deployed and verified/under verification for defined paths. Exception governed until deadline T, with residual risk and root-fix plan.”

If source requirements allow an equivalent alternative **meeting the objective** with proper approval, evaluate whether a “deviation” still exists under source rules. Yet **never assume** every exception or compensating control equals compliance.

Nor does an approved governance record replace evidence that **the proxy, rule, or detection actually works**.

## 23. Managing Failure, Partial, and Inconclusive Outcomes

Systems with only `Open/Closed` fail to reflect true operational states.

| Retest Outcome | Meaning | Proper Handling |
|---|---|---|
| **Verified PASS** | Reliable evidence shows criteria met in tested scope/period | Eligible to propose review closure |
| **Confirmed FAIL** | Evidence shows at least one mandatory condition still fails | Keep finding open or create linked follow-up; continue fixing |
| **PARTIALLY REMEDIATED** | Part of population or objectives met, remainder unmet | Record met/unmet parts, owners, and deadlines |
| **INCONCLUSIVE** | Insufficient evidence; state undetermined | Never treat as pass; restore sources, review risk |
| **NOT APPLICABLE** | Requirement genuinely no longer applies with rationale | Review applicability; never hide difficulty |
| **CONTROL REPLACED** | Control replaced by valid alternative per source | Evaluate new control with its own acceptance |
| **RISK ACCEPTED / EXCEPTION** | Governance decision with residual risk | Never flip technical status to PASS |
| **REOPENED** | Deviation returned or closure evidence falsified | Assess impact and redo assurance |

If a fix reduces risk enough to continue operations yet **fails the requirement**, document **risk treatment** and **compliance outcome** separately. A target requiring “all instances comply” cannot pass at 99% if the remaining 1% still violates.

### 23.1. When Controls Change Targets

Occasionally root-cause work reveals a requirement was overly broad or inapplicable. Changing requirements needs **approval workflows, effective dates, and preserved history**, never rewriting criteria after seeing a test fail to pretend remediation passed.

If a policy validly updates after a non-compliant period, evaluate the prior period against the **policy active during that period**, unless an authoritative basis states otherwise.

## 24. Segregation of Duties and Independent Review

For significant-risk findings, the **fix implementer** should not serve as sole confirmation that **the control complies**.

| Role | Responsibility |
|---|---|
| **Finding owner** | Owns condition, scope, root cause, fix objective |
| **Technical implementer** | Fixes and records implementation evidence |
| **Control owner** | Keeps control operating, maintains acceptance criteria |
| **Security/test engineer** | Designs retests matching threat scenarios |
| **Independent reviewer / assurance** | Checks sufficiency, scope match, provenance, and conclusions |
| **Risk owner** | Decides residual risk and fix prioritization |
| **Change/release authority** | Approves production changes and deployment conditions |
| **Compliance/Legal/contract owner** | Reviews source obligations or exception limits |
| **Audit** | Independently inspects methodology, effectiveness, and trail |

Exact SoD depends on org size and risk tier. Small teams may not fully split headcount, yet need commensurate **extra reviews, guardrails, and independent log sources**.

### 24.1. “Self-Testing” Is Not Worthless

The fixer understands the change best and typically writes **unit/integration tests and implementation evidence**. The problem is not forbidding self-checks; it is **using self-checks as the sole basis for independent assurance** when risk, obligations, or control objectives demand external review.

## 25. Designing a Retest Matrix to Prevent Blind Spots

Sample **retest matrix**:

| ID | Original Condition | Pass Condition | Subject/Population | Positive/Negative/Bypass | Evidence |
|---|---|---|---|---|---|
| T1 | Admin API skips authz checks | Unprivileged request denied | API v1/v2 in production scope | Negative + bypass | Request/response IDs |
| T2 | Role policy too broad | Effective privileges match baseline | All affected identities | Config + negative | IAM export, test |
| T3 | Scanner misses assets | Population fully reconciled | All accounts/regions | Coverage | Discovery report |
| T4 | Logging rule does not fire | Test event flows to alert/case | Relevant sources and parser | End-to-end synthetic | Event ID, alert ID |
| T5 | Wrong build deployed | Runtime digest matches approved build | In-scope replicas/regions | Deployment verification | Registry + runtime |
| T6 | Process creates repeat drift | Guardrail rejects invalid cases | Pipelines and out-of-pipeline paths | Negative/regression | Policy gate logs |

A retest plan should also include:

- **Criterion source** and authority.
- **Failure scenarios** capable of falsifying claims.
- **Boundaries** between test and production environments and differences.
- **Timing** of tests, code/config versions, identities, and inputs.
- **Expected result**, **actual result**, comparison method.
- **Owners, reviewers, finding IDs, change/release IDs**.
- **Retest decision** and remaining limits.

If full retesting is blocked by operational risk, record **limitations** and use vetted alternatives rather than declaring “testing unnecessary.”

## 26. Sample Evidence Package for Remediation Verification

An evidence bundle may contain:

1. **Original finding:** criterion, condition, risk scenario, baseline, and impact.
2. **Remediation plan:** root-cause hypothesis, action, owner, deadline, approved change.
3. **Implementation proof:** PR, deployment ID, config diff, artifact digest, applied policy log.
4. **Test design:** test IDs, expected/negative/bypass/boundary cases, population.
5. **Test results:** inputs, runs, outputs, actuals, timestamps, statuses, reviewer.
6. **Actual-state evidence:** IAM/cloud/runtime scans, event logs, resource IDs.
7. **Coverage/reconciliation:** total affected vs. tested vs. unknown, source completeness.
8. **Risk reassessment:** residual exposure, new risks, exceptions, compensating controls.
9. **Closure decision:** approver, authority, date, limitations.
10. **Continuous monitoring:** regression-prevention rules, triggers, monitoring evidence.

Bundles need not be huge; they need **trusted sources, exact subjects, sufficient test conditions, and protection**. If evidence involves sensitive flaws or privileges, restrict access and strip secrets before attaching to tickets.

### 26.1. Provenance and Integrity

Good test results state: **who generated them, which system, when, which tool/rule version, inputs, and subjects**. Hashes or signatures support integrity/authenticity under right conditions, yet **do not prove test methodology was sound or scope complete**.

A signed PDF reading “remediated” is weak technical proof without records showing actual post-fix state.

## 27. Sample YAML Remediation and Retest Record

The following is a **learning schema** illustrating finding governance, not a production config for GRC, CI/CD, IAM, or any specific product. All IDs and values are hypothetical.

```yaml
remediation_case:
  finding_id: FIND-IAM-2026-081
  version: "1.0"
  title: "Privileged access exceeds approved scope"
  lifecycle_status: implemented_pending_retest

source:
  requirement_ref: REQ-IAM-PRIV-007
  requirement_version: "3.0"
  source_type: internal_security_policy
  criterion: "Unauthorized write privilege must be denied"
  finding_evidence_refs:
    - EV-IAM-POLICY-BEFORE
    - EV-ACCESS-TEST-BEFORE

scope:
  service: learning-platform
  environment: production
  cloud_accounts: [account-prod-a]
  affected_identity_population_ref: POP-PRIV-2026-11
  affected_resource_ids: [student-report-bucket]
  historical_window:
    start_inclusive: "2026-11-01T00:00:00Z"
    end_exclusive: "2026-12-01T00:00:00Z"

risk:
  scenario_ref: RISK-UNAUTHORIZED-DATA-DELETION
  business_impact_ref: BIA-STUDENT-DATA
  assessment_status: pending_reassessment

remediation:
  root_cause_ref: RCA-IAM-081
  action: "Remove unauthorized write privilege and inheritance"
  owner: identity-platform
  change_id: CHG-2026-321
  target_artifact_or_policy_ref: POLICY-IAM-042
  implementation_evidence_refs:
    - EV-PR-MERGE-010
    - EV-IAM-APPLY-012
  implementation_status: applied

retest_plan:
  criterion: >
    All in-scope identities must lack unauthorized write
    privilege, including direct and inherited grants.
  evaluator_owner: security-assurance
  population_source: IAM-PRIVILEGED-INVENTORY
  required_tests:
    - id: RT-IAM-01
      type: actual_state
      expected: "No unauthorized effective write grant"
      status: not_run
    - id: RT-IAM-02
      type: negative
      expected: "Read-only test identity cannot delete data"
      status: not_run
    - id: RT-IAM-03
      type: regression
      expected: "Authorized read remains available"
      status: not_run
    - id: RT-IAM-04
      type: bypass
      expected: "No inheritance or cross-account bypass"
      status: not_run
  unknown_subjects: []
  retest_evidence_refs: []
  retest_result: inconclusive

governance:
  risk_owner: student-data-service-owner
  closure_reviewer: independent-security-reviewer
  closure_decision: pending
  approved_exception_ref: null
  residual_risk: not_assessed
  retest_due_at: "2026-12-03T00:00:00Z"
  next_monitoring_review: "2026-12-15T00:00:00Z"
  closure_evidence_refs: []
```

**`implementation_status: applied`** and `lifecycle_status: implemented_pending_retest` highlight the core distinction: **deployed does not equal verified**. With `retest_result: inconclusive` and `closure_decision: pending`, the finding cannot be reported as remediated.

In real systems, `*_refs` must resolve to records with provenance, access controls, validity windows, and audit trails. When tests finish, **never overwrite initial evidence**; store new versions/results and transition rationales.

## 28. Illustrative SQL: Detecting Closures Lacking Retests

Assume a **normalized** data model:

- `findings(finding_id, control_id, risk_tier, status, closed_at)`.
- `remediation_actions(finding_id, action_id, implemented_at, implementation_status)`.
- `retests(finding_id, test_run_id, executed_at, result, reviewer_id, evaluated_scope_ref)`.

This query **flags suspicious cases**, without proving every closed case is invalid:

```sql
SELECT
    f.finding_id,
    f.risk_tier,
    f.status,
    f.closed_at,
    MAX(a.implemented_at) AS last_implementation,
    MAX(t.executed_at) FILTER (WHERE t.result = 'pass') AS last_pass_retest,
    COUNT(t.test_run_id) AS retest_run_count
FROM findings f
LEFT JOIN remediation_actions a
  ON a.finding_id = f.finding_id
LEFT JOIN retests t
  ON t.finding_id = f.finding_id
WHERE f.status = 'closed'
  AND f.closed_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND f.closed_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY f.finding_id, f.risk_tier, f.status, f.closed_at
HAVING
    MAX(t.executed_at) FILTER (WHERE t.result = 'pass') IS NULL
    OR MAX(t.executed_at) FILTER (WHERE t.result = 'pass')
       < MAX(a.implemented_at)
ORDER BY f.closed_at;
```

**Important limitations:**

- Joining multiple actions with multiple tests can **multiply rows**, so `retest_run_count` does not equal distinct runs; use `COUNT(DISTINCT t.test_run_id)` or pre-aggregate.
- The query checks only for a `pass` after the latest action. It **does not verify** test scope, risk criteria, approvers, authority, evidence provenance, validity windows, or artifact binding.
- Findings may legitimately close via **risk acceptance/exception** rather than verified remediation; separate governance branches before flagging defects.
- Missing events or untrusted timestamps can omit cases; check **data completeness**.

Use results for **investigation** and targeted deep-dive sampling rather than auto-flipping all returned records to fail.

## 29. Automation: Avoid Criteria-Free “Auto-Close”

Automation cuts manual toil, yet is safe only when anchored to **claims and evidence contracts**.

An ideal pipeline:

```text
on remediation_deployed(change_id, artifact_digest, environment):
    link deployment to finding_id
    verify deployment identity, digest and actual runtime scope
    fetch affected_population from authoritative inventory
    run required retests under approved test plan
    classify per subject as PASS / FAIL / UNKNOWN
    confirm quality of source, timestamps and coverage
    evaluate acceptance criteria and exception rules
    prepare remediation_verification_bundle

    if all mandatory criteria pass and data quality passes:
        mark "verification_ready_for_review"
    else:
        keep finding open with reasons and next action

    reviewer with proper authority decides closure
```

This is **pseudocode**, not a pre-built API. For low-risk findings, an organization may approve **conditional** auto-closure provided:

- Rules are reviewed, versioned, and negative/failure-tested.
- Subjects and scope match the finding; tests execute post-fix.
- All FAIL/UNKNOWN cases route explicitly.
- Audit logs and human accountability exist for automated conclusions.
- Reopen mechanisms exist on regression or invalidated evidence.
- Periodic independent reviews match risk tiers.

**Never auto-close on “PR merged” or “CI green” webhooks** when claims require production verification.

## 30. Time, Drift, and the Risk of “Pass Once”

Remediation verified at T can lose effectiveness at T+1 due to:

- Adding cloud accounts, tenants, or regions.
- Rolling back patches or deploying old images.
- IAM rules gaining new inherited rights or re-grants.
- Feature flags reopening buggy API paths.
- Collectors/parsers changing schemas, blinding detections.
- Vendors changing configs or re-issuing tokens.
- Backup encryption keys revoked, breaking restores.
- Operations disabling guardrails temporarily during incidents.

A verification plan should specify:

| Retest Type | When Needed | Evidence |
|---|---|---|
| **Immediate post-fix** | Confirm fix took effect | Actual state, negative/positive tests |
| **Post-deploy stabilization** | Catch rollout regressions | Logs, canaries, business/security telemetry |
| **Periodic control reevaluation** | Detect regression/downtime/drift | Rule evaluation history, health |
| **Change-triggered retest** | Code, policy, identity, scope, or dependency changes | Event, impact analysis, targeted tests |
| **Incident-triggered review** | Incidents show prior assumptions failed | Incident timeline, counterevidence |
| **Pre-audit/pre-expiry** | Old evidence expiring or exceptions nearing end | Fresh tests, decision records |

**One snapshot PASS does not guarantee full-period compliance.** If a requirement states “zero unauthorized grants during the quarter,” a post-revocation snapshot does not prove earlier grants never existed. Grant histories, provenance, and coverage are required.

### 30.1. Retesting After Changing the Verifier Itself

If a test suite or scanner changes rules, schemas, severity mappings, API permissions, or scope, evaluate whether **old and new results remain comparable**. Dashboards turning green because a rule was disabled signal an **assurance-system regression**, not successful remediation.

## 31. Good Metrics vs. Metrics That Create Perverse Incentives

| Metric | Purpose | Warning |
|---|---|---|
| **Closed findings** | Track processed work volume | Does not prove effectiveness |
| **Verified remediation rate** | Share of cases passing tests per criteria | Check population and verified definition |
| **Closed without post-fix evidence** | Direct anti-pattern detector | Separate other closure types (N/A/accepted risk) |
| **Retest failure rate** | Shows fixes needing rework | Can rise when tests improve |
| **Retest inconclusive rate** | Measures missing-evidence gaps | Never merge with pass |
| **Time from implementation to verification** | Lag between deploy and retest | Fast timing ≠ thorough testing |
| **Repeat findings / recurrence** | Indicates unfixed root causes | Requires asset/control lineage |
| **Reopened after closure** | Evaluates fix durability | Never blame reporters for valid reopens |
| **Bypass paths not verified** | Measures threat-coverage limits | May need independent prioritization |
| **Critical exposure aging** | Measures how long risk stays live | Compute age from accurate start dates |
| **Unknown affected population** | Tracks assets lacking data | Never shrink denominators to polish ratios |
| **Independent review coverage** | Tracks SoD by risk tier | Reviewers need evidence/authority |

An illustrative formula:

\[
\mathrm{VerifiedClosureRate} =
\frac{\text{Findings closed with valid retest evidence}}
{\text{Findings closed under verified remediation branch}}
\times100\%.
\]

**Do not restrict denominators to favorable cases**, and disclose findings closed under other paths separately. Complementary indicators include residual exposure time, risk criticality, recurrence, and data quality.

### 31.1. Goodhart's Law and Gaming

When teams are judged solely by closed ticket counts, behaviors emerge:

- Splitting large findings into small tasks to inflate “closed” counts.
- Downgrading severity post-deploy without fresh tests.
- Deleting unscanned hosts from populations.
- Closing tickets as `Won't Fix` without risk decisions.
- Disabling alerting rules to make dashboards green.
- Treating `PR merged` as proof of complete remediation.

The remedy is **measuring verified outcomes and risk levels**, separating operational throughput from assurance decisions, and sourcing evidence not wholly controlled by the fixer.

## 32. Comprehensive Case Study: Authorization Flaw Closed Prematurely

### 32.1. Context and Finding

An online learning platform exposes an API exporting student reports. Security testing shows a `teacher` user in tenant A can call the API for tenant B reports by swapping `report_id`.

**Criterion:** only authorized principals within the matching tenant may read data.

**Finding:** the API returns tenant B contents when queried with a tenant A session. The original test captured request IDs, environment, sanitized response proof, and backend version.

### 32.2. Remediation and Mistake

Engineering adds a tenant check in the **frontend router**, merges the PR, and marks the ticket `Done`. CI stays green because UI unit tests pass. Security dashboards read ticket status and auto-close the finding.

Yet the backend API still returns tenant B reports when invoked directly. This exemplifies **fixing only the surface without retesting the original risk path**.

### 32.3. Proper Retest

| Test | Input | Expected | Hypothetical Actual |
|---|---|---|---|
| T1 | Tenant A teacher opens tenant A report | Allowed | PASS |
| T2 | Tenant A teacher calls API for tenant B report | Denied per policy | **FAIL** (API returns data) |
| T3 | API v1, v2, or batch export with foreign tenant ID | Denied | Untested |
| T4 | Direct object storage access | No unauthorized access path | Inconclusive |
| T5 | Audit event on unauthorized attempt | Emits event per requirements | PASS |
| T6 | Post-deploy runtime digest | Matches reviewed/tested artifact | PASS |

**Conclusion:** even though **the PR merged and runtime deployed the right artifact**, remediation **failed the control objective** because T2 failed. T3/T4 also lack evidence. The finding cannot close under `verified remediation`.

### 32.4. Fix Plan

1. Enforce tenant authorization in backend/domain services via ownership lookups.
2. Check **every data-exporting endpoint**, not just UI routes.
3. Add integration/negative tests for tenant boundaries.
4. Check storage permissions, service accounts, and API tokens.
5. Deploy safely, verify runtime digest, and retest within safe bounds.
6. Assess exposure impact and timeframe of potential unauthorized reads; run incident/privacy workflows if warranted.
7. Reconcile sibling tenants/versions and monitor regressions.
8. Close only after reviewers verify full criteria and evidence.

### 32.5. Appropriate Assurance Reporting

A strong report reads:

> “Frontend controls were deployed, yet negative tests against the direct API show the backend authorization flaw persists. Several batch/storage paths remain unverified. The finding stays OPEN/RETEST_FAILED, requiring backend remediation and retesting prior to closure. Owners and deadlines are set per risk level.”

That is far more useful than “UI fixed, ticket closed.”

## 33. Practice Exercise: Detecting and Fixing the Anti-Pattern

**Assumed context:** a security assurance program tracks 5 findings:

| ID | Finding | Ticket Action Recorded | Signal to Check |
|---|---|---|---|
| F-01 | Service account holds excessive delete rights | PR changed IAM policy | Inherited grants or old tokens left? |
| F-02 | Public ingress to database admin | IaC changed security group | Live production route still open? |
| F-03 | Detection rule fires no alerts | SIEM rule enabled | End-to-end event-to-case works? |
| F-04 | Backups fail RPO | Increased backup frequency | Restore consistent and meets RPO? |
| F-05 | SaaS vendor retains data export access | Vendor announced patch | Tenant-specific access still exists? |

### Tasks

1. For each finding, write **criterion, condition, risk scenario, population, and period**.
2. Separate **implementation evidence** in the ticket from missing **effectiveness evidence**.
3. Write **falsifiable acceptance criteria** for all five findings; avoid vague “done.”
4. Choose at least **one positive, one negative, one bypass, and one operational test** per issue group where appropriate.
5. Identify **authoritative sources** for live production state and how to verify source health.
6. Build a retest matrix with `test_id, finding_id, subject_id, expected, actual, environment, timestamp, evidence_ref, reviewer`.
7. Design how to draw **populations from inventories and execution logs**, not just open cases.
8. Given a control across 80 workloads (69 pass, 7 fail, 4 unknown), compute evidenced coverage and state why closure is blocked.
9. Design handling when 1 test fails, 1 test is inconclusive, and 1 asset is justified N/A.
10. Draft a **closure decision** for F-01 when a PR merged yet inherited access persists.
11. Draft a **risk exception** for F-04 if RPO cannot yet be met on time; separate risk decision from technical status.
12. Build an automated flow from deploy to `verification_ready_for_review`, **without auto-closing** when test evidence is missing.
13. Propose **three reopen triggers** for findings: regression, scope change, invalidated evidence.
14. Design a dashboard tracking `implemented_pending_retest, verified_closed, failed_retest, inconclusive, reopened, overdue_retest, critical_exposure`.
15. Write a brief executive assurance update: what was deployed, what was truly verified, what residual risks remain, and who owns them.

**Passing standard:** another evaluator can verify **what changed, which subjects/populations were tested, outcomes against criteria, evidence reliability, unknowns, closure rules, and reopen triggers**. Never equate ticket completion with control compliance.

## 34. Pre-Closure Finding Review Checklist

Use this checklist in tickets/GRC or review meetings:

- [ ] **Criterion** has valid source, version, and effective scope.
- [ ] **Condition** and risk scenario confirmed.
- [ ] **Root cause** and key assumptions examined adequately.
- [ ] **Acceptance criteria** defined and accepted by authority.
- [ ] **Scope/population** reconciled post-fix, including new resources/identities.
- [ ] **Implementation evidence** confirms change and actual deployed artifact.
- [ ] **Retest evidence** matches subject, environment, rules, and post-fix timing.
- [ ] **Positive/negative/bypass** checks match risk, with transparent limits.
- [ ] **Actual state** observed rather than trusting planned configs or PRs alone.
- [ ] **Unknown/fail/partial** never collapsed into pass.
- [ ] **Regression/functionality** free of major new deviations.
- [ ] **Root-cause recurrence** addressed via guardrails/monitoring or follow-up.
- [ ] **Exceptions/risk acceptances** (if any) separated from “verified fixed.”
- [ ] **Evidence** meets provenance, readability, retention, and access control standards.
- [ ] **Independent review** and closure authority align with policy.
- [ ] **Closure decision** records approver, timestamp, scope, evidence, and limits.
- [ ] **Reopen triggers** defined when monitoring spots regressions or broken assumptions.

Checklists are **supporting aids**, not proof every box passed; reviewers must open and inspect linked evidence refs.

## 35. Key Takeaways

The **“Not Verifying Remediation”** anti-pattern breaks the link between **repair actions** and **conclusions that controls are fixed**. Code changes, clean deployments, closed tickets, vendor assurances, or approval signatures may all be valid operational steps, yet **never automatically prove the risk condition was eliminated**.

The proper chain:

**Finding + requirement → root cause/risk scenario → acceptance criteria → remediation implementation → actual-state verification → positive/negative/bypass retests → evidence + population reconciliation → residual risk review → closure decision → continuous monitoring/reopen.**

Three principles to preserve:

1. **Right subject and timing:** test exact assets, roles, APIs, builds, environments, periods, and effective permissions.
2. **Right reasoning and evidence:** PASS relevant tests, separate FAIL/UNKNOWN, and never inflate narrow outcomes into broad claims.
3. **Right accountability:** fixers, verifiers, risk acceptors, and record closers hold distinct roles and authorities.

Within **SECURITY_SECURITY_ASSURANCE**, a finding adds value only when the organization **knows what changed, verifies the original condition is resolved across the claimed scope, captures unknowns, and keeps detecting regressions**. Before closing any finding, the decisive question is not “Who said it's fixed?”, but **“What evidence proves the fix works?”**.
