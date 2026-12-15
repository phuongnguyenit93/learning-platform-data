# Closing Findings: Verifying Remediation, Managing Residual Risk, and Preserving Evidence

## 1. Why Finding Closure Is a Security Assurance Decision, Not a Ticket Status Toggle

A Java/Spring Boot learning platform discovered a **Broken Object Level Authorization (BOLA)** flaw: an instructor from school A could request exporting grade reports belonging to school B. Engineering patched one controller, merged the pull request, got a green pipeline, and moved the ticket from `OPEN` to `DONE`.

Two weeks later, the same incident recurred. Root cause: production still ran an old image in the report-export CronJob; the synchronous endpoint returned `403`, yet an unauthorized event was still written to the queue before the authorization check ran. The ticket handler verified the code change, **not the security property across all related execution paths**.

A finding should only be closed with appropriate rationale, authority, and evidence:

- Was the original risk or deviation resolved **within verified scope**, or merely temporarily reduced?
- Were the root cause and affected paths identified and addressed to the required extent?
- Is the fix genuinely deployed across affected environments, versions, identities, and resources?
- Did tests verify both legitimate behavior and forbidden behavior, along with side effects?
- Have residual risk and unverified portions been evaluated and decided by the right person?
- Who holds authority to approve closure, and are they independent from the self-implementer?
- Can the conclusion be reproduced from records, logs, test reports, artifact IDs, and actual timestamps?

**Finding closure** is the activity of evaluating, deciding, and recording that a finding has met **the defined termination conditions for a specific disposition**, backed by matching verification evidence, approval authority, and governance of residual risk. Closing a finding does not automatically mean "completely patched," "zero vulnerabilities," or "the system is absolutely safe."

In the **Remediation** chapter of the **SECURITY_SECURITY_ASSURANCE** module, finding closure must serve the goal of **evidence-based assessment**: from risks, requirements, and security controls to testing, auditing, remediation, and continuous revalidation.

### Learning Objectives

After this lesson, you can:

1. Distinguish **fixed, mitigated, risk accepted, false positive, duplicate, not applicable, deferred, verified, closed, and reopened**.
2. Turn a finding into verifiable **security invariants and acceptance criteria**.
3. Understand the difference between **remediation completed**, **retest passed**, **risk decision**, and **closure approval**.
4. Design a lifecycle with ownership, segregation of duties, immutable history, and clear statuses.
5. Prepare an evidence pack covering source/version, runtime, configuration, tests, population, side effects, and residual risk.
6. Select verification methods matching findings from SAST/SCA, DAST, pentests, audits, IAM, logging, cloud, privacy, vendors, and DR.
7. Execute valid retesting using synthetic data and safe procedures on multi-tenant Java/Spring Boot systems.
8. Control asynchronous paths such as queues/CronJobs/workers, cloud IAM, storage, and legacy APIs.
9. Handle false positives, duplicates, exceptions, and scope limitations **without "deleting" the original finding**.
10. Design metrics for closure quality, reopened findings, residual exposure, and overdue risk.

## 2. Vocabulary to Use Precisely

| Term | Accurate Meaning | Common Misconception |
|---|---|---|
| **Finding** | Discovery of risk, control deviation, or evidence gap with scope | "Code bug needing a one-line fix" |
| **Remediation** | Fixing the cause/condition generating the risk | Just merging a PR |
| **Mitigation** | Reducing risk likelihood/impact via measures, possibly temporary | Guaranteed elimination of the flaw |
| **Containment** | Limiting ongoing impact/exposure | Root cause is fixed |
| **Risk acceptance** | Authorized decision on residual risk under conditions | Moving ticket to Done yourself |
| **Compensating control** | Alternative/supplemental control reducing risk when original unmet | Any workaround suffices |
| **Validation** | Checking data/design/conditions of one step | End-to-end full verification |
| **Verification/retest** | Checking live fix/mitigation meets acceptance criteria | Developer says "fixed" |
| **Residual risk** | Risk remaining post-treatment within scope | Zero if tests pass |
| **Closure** | Terminal status per rationale/criteria/approval/evidence | A single "Fixed" outcome |
| **Reopen** | Reopening due to regression, bad evidence, or shifted assumptions | Proves prior team acted in bad faith |
| **False positive** | Initial signal does not reflect stated flaw, with refuting evidence | Hard-to-fix finding skipped |
| **Duplicate** | Two records describing the exact same issue/risk path already managed | Same title or CVE means duplicate |
| **Not applicable** | Requirement/vulnerability inapplicable to scope, with rationale | Don't want to do it so N/A |
| **Evidence gap** | Missing data needed for a conclusion | No flaw exists |
| **Exception/waiver** | Deviation reviewed under authority and conditions | Automatic waiver making compliance pass |

### 2.1. Closure Reason Differs from Lifecycle Status

A ticket may carry `status: CLOSED` while `closure_reason: VERIFIED_FIXED`, `closure_reason: ACCEPTED_RISK`, or `closure_reason: FALSE_POSITIVE`. These are **not equivalent security outcomes**; reporting must separate them. If the tracking tool lacks multi-reason support, add controlled fields or linked risk decisions—do not collapse into one "Done" word.

### 2.2. "Resolved" May Be Only the Fixer's Claim

Application engineering says "resolved" after merge; SRE verifies image deployment; AppSec runs retests; the risk owner approves residual risk; auditors inspect evidence. These steps produce **different kinds of confirmation**. Enterprises must define who makes the final decision for each finding.

### 2.3. Fix vs. Suppression

Disabling a SAST rule, suppressing a CVE, or deleting an alert alters **the measurement signal**, not necessarily **the risk condition**. If suppressing on valid false-positive grounds, document method/evidence; if merely hiding a defect, never record `VERIFIED_FIXED`.

## 3. A Good Finding Needs Enough Context Before Closure

If a finding is too vague, retesting lacks clear criteria. Never write just "API insecure" and ask a reviewer to prove it is "safe."

### 3.1. Minimum Finding Record

| Field | Question |
|---|---|
| **Finding ID** | Stable identifier across tools and reports? |
| **Source** | From which audit, pentest, SAST/SCA, detection, incident, or assessment? |
| **Criteria/control** | Which security requirement/policy must be met? |
| **Risk scenario** | Concrete threat, asset, business/data impact? |
| **Affected scope** | Application/service, tenant, environment, region, API version, artifact? |
| **Original evidence** | Sourced request/response, logs, configs, samples, and timestamps? |
| **Reproduction conditions** | Which identity, fixture, preconditions, and authorized test method are required? |
| **Severity/priority** | Who rated it, based on what exposure/impact/exploitability? |
| **Owner** | Who fixes, who verifies, who decides risk? |
| **Due date/SLA** | Under which risk tier and policy? |
| **Acceptance criteria** | Which outcome must pass to treat/close? |
| **Related changes** | PRs, IaC, patches, releases, incidents, exceptions? |
| **Status/history** | When did it change and who authorized it? |

### 3.2. Impact Scope Extends Beyond the Proof-of-Concept

If a tester proves teacher A read result B on API v1, the finding may touch the entire authorization class across services/workers. Determine the affected population before picking **closure scope**. If fixing only one route, explain why other routes are unaffected or track them under separate findings.

### 3.3. Never Confuse Severity with Closure Conditions

A Low finding still needs an evidence-backed disposition; a Critical finding may demand deeper independent retesting and escalation before continuing operations. Yet **every closure reason must be honest**—never "downgrade severity to close quickly."

## 4. Standard Lifecycle: From Discovery to Closure and Ongoing Monitoring

```mermaid
flowchart TD
    F["Finding created + evidence + scope"] --> T["Triage severity, owner, affectedness"]
    T --> V{"Finding valid/applicable?"}
    V -->|Not enough evidence| E["Investigate evidence gap"]
    E --> V
    V -->|False / duplicate / N/A verified| X["Document rationale + peer review"]
    X --> G["Closure gate"]
    V -->|Valid| P["Treatment plan + acceptance criteria"]
    P --> C["Contain / mitigate where needed"]
    C --> R["Fix root cause and affected instances"]
    R --> D["Deploy/apply + validate inventory"]
    D --> RT["Independent or authorized retest"]
    RT --> Z{"Evidence meets criteria?"}
    Z -->|No or inconclusive| R
    Z -->|Yes in scope| G
    P --> A["Time-bound residual risk decision"]
    A --> G
    G --> Q{"Appropriate approval and evidence?"}
    Q -->|No| E
    Q -->|Yes| CL["Closed with explicit reason + evidence"]
    CL --> M["Monitor for regression, expiry and changes"]
    M -->|Regression/change| T
```

### 4.1. Key Milestones

1. **Intake:** log raw record, source, and scope intact.
2. **Triage:** verify true finding, risk, owner, and deadline.
3. **Treatment selection:** fix, mitigate, transfer/avoid, conditional acceptance, or non-applicable disposition.
4. **Execution:** fix code/config/process across all affected instances.
5. **Verification:** retest matching threat scenario and live deployment.
6. **Closure review:** reviewer inspects acceptance, completeness, and exceptions.
7. **Closure record:** reason, approver, evidence, residual risk, timestamp.
8. **Post-closure:** monitoring, regression triggers, reopen workflow.

### 4.2. Roles

| Role | Primary Responsibility |
|---|---|
| **Finding owner** | Track to final decision, update ticket, and follow up |
| **Engineering/control owner** | Fix root cause, run technical tests, supply changes |
| **Security/AppSec/assurance reviewer** | Confirm criteria, evidence, and proper retesting |
| **SRE/Cloud owner** | Verify live running configs/images/permissions |
| **Business/data owner** | Assess workflow/data impact and acceptance conditions |
| **Risk owner** | Approve residual risk/exceptions per authority |
| **Incident response** | Handle real exposure, containment, and forensics when needed |
| **External assessor/auditor** | Evaluate conclusions per engagement scope and authority |

**The fix author should not hold sole authority to declare a security finding verified**, especially when critical or compliance-related. Reviewer independence scales with risk and policy; not every low-risk ticket requires an external auditor.

## 5. Lifecycle States to Distinguish

| Proposed Status | Meaning and Next Step |
|---|---|
| `NEW` | Untriaged |
| `TRIAGE_PENDING` | Affectedness/risk/owner not yet determined |
| `VALIDATED_OPEN` | Finding confirmed |
| `IN_REMEDIATION` | Fixing root cause/control |
| `MITIGATED_PENDING_FIX` | Temporary reduction active; root cause remains |
| `FIX_CLAIMED` | Fixer reports change made; effectiveness unverified |
| `DEPLOYMENT_PENDING` | Fix not yet rolled out to full runtime scope |
| `RETEST_PENDING` | Applied, awaiting verification |
| `RETEST_FAILED` | Retest shows deviation persists |
| `INCONCLUSIVE` | Test results insufficient or tool/source failed |
| `CLOSURE_REVIEW` | Evidence ready, awaiting reviewer/approval |
| `CLOSED_VERIFIED_FIXED` | Remediation verified within defined scope |
| `CLOSED_FALSE_POSITIVE` | Evidence refutes original finding |
| `CLOSED_DUPLICATE` | Linked to canonical finding |
| `CLOSED_NOT_APPLICABLE` | Requirement inapplicable, with rationale |
| `CLOSED_ACCEPTED_RISK` | Risk acceptance decision per policy; not fixed |
| `CLOSED_NO_LONGER_EXPOSED` | Exposure ended with verification; risk lifecycle handled |
| `REOPENED` | Conditions/assumptions changed or regression occurred |

State names are **one implementation model**, not a mandatory standard. Using `status=CLOSED` plus `reason=...` works if reporting separates types and preserves audit trails.

### 5.1. Do Not Report One Total "Closed" Number as Patch Progress

If 100 Closed findings include 20 risk accepted, 10 false positives, 5 duplicates, and 65 verified fixed, reporting "100 vulnerabilities fixed" is **wrong**. Reports must separate dispositions, risk outcomes, and closure evidence.

### 5.2. Can a Finding Close While Risk Remains Unremoved?

**Administrative closure via risk acceptance** is possible where organizational rules/contracts permit under proper authority, yet the risk remains in the register monitored through expiry. For regulatory/contractual nonconformities, internal waivers **do not automatically make mandatory requirements compliant**.

### 5.3. Exception States Require Expiration

Risk acceptance must never live indefinitely: include effective date, expiry/reassessment triggers, compensating controls, affected assets, risk owner, and monitoring. Upon expiration, never stay green simply because the technical ticket closed.

## 6. Closure Criteria: Which Conditions Must Pass?

A finding closure gate must check both **fix validity** and **conclusion validity**.

### 6.1. Foundational Criteria Set

1. **Original condition understood:** criteria, trigger, affectedness, and root cause identified appropriately.
2. **Treatment documented:** fix/mitigation/exception/not-applicable has reason, owner, and changes.
3. **Affected scope addressed:** every asset/version/role/region in the closure claim is treated or excluded with rationale.
4. **Technical/business acceptance defined:** not just "tests green," but testing the security invariant.
5. **Evidence trustworthy:** source, timestamps, provenance, method, coverage, and integrity.
6. **Effective operation verified:** live runtime/config satisfies in-scope tests.
7. **Residual risk documented:** untested parts, dependencies, temporary controls, and exceptions if any.
8. **Approval authorized:** decider holds proper authority and independence.
9. **Reporting consistent:** statuses/reasons/metrics/audits agree.
10. **Future triggers defined:** changes/expiries/incidents/regressions capable of reopening or revalidating.

### 6.2. Never Turn Checklists into Empty Rituals

An expired-certificate finding does not require the exact same evidence as BOLA. Yet it demands **evidence that the certificate/trust chain updated across all in-scope endpoints and client TLS validation works**. An access-review finding demands control operating records over the assessment period; one HTTP test cannot replace period evidence.

### 6.3. Engineering "Done" Is Necessary, Not Always Sufficient

Merged PRs, approved change tickets, and built images are helpful milestones. **Closing a security finding** checks that the fix deployed, behavior meets criteria, and out-of-scope paths are not silently declared safe.

## 7. Closure Decisions by Treatment Disposition

| Disposition | Mandatory Condition Before Closure | Residual Risk / Reporting |
|---|---|---|
| **Verified fixed** | Root cause or affected condition resolved; in-scope retest passes; deployment/config verified | State remaining limitations/monitoring |
| **Mitigated, root cause outstanding** | Compensating control has design/operation evidence and governance | Often keep remediation finding open or close per policy with linked risk |
| **Accepted risk** | Authorized risk owner, impact evidence, conditions, expiry, no breach of mandatory obligations | Record accepted exposure explicitly; never call fixed |
| **False positive** | Reproduction/analysis proves initial signal wrong in scope | Preserve source, tests, and rationale |
| **Duplicate** | Root cause/affected population sufficiently maps to canonical record | Canonical finding stays tracked |
| **Not applicable** | Requirement/component genuinely absent/inapplicable in scope | State applicability proof and change trigger |
| **No longer exposed** | Asset/service/version/permission removed/disabled in scope with matching negative tests | Check residual copies, old jobs, and access |
| **Partially fixed** | Only a subset of affected paths addressed | Do not close whole finding as Fixed |
| **Vendor claimed fixed** | Vendor claims fixed, lacking independent/customer verification if required | Insufficient for Verified fixed |
| **Evidence insufficient** | Missing tests or broken sources | Inconclusive; cannot close Fixed |

### 7.1. Is Root Cause Analysis Needed for Every Finding?

Depth scales with severity, recurrence, and impact. For a one-off config mistake, inspect IaC drift or change process. For multi-tenant authorization spanning multiple paths, usually uncover the **class-level root cause** and design controls protecting every entry point, not patching a single line.

### 7.2. Records May Overlap Yet Differ in Scope

Two scanners flagging the same CVE in two services are not necessarily duplicates if each service needs separate deployment/retesting. You can link a parent finding to child affected instances; never close both just for sharing a CVE ID while one instance stays exposed.

### 7.3. False Positives Require Refuting Evidence

Suppose a scanner flags bad TLS on a hostname outside service scope; asset owner, DNS, endpoints, and live TLS behavior are checked in scope; assessor confirms wrong asset attribution. **Closing as false positive requires clear documentation**, not a one-line comment "no impact."

## 8. Defining Remediation Scope and Finding Closure Scope

**Affected scope** is the set of affected assets, environments, and execution paths. **Verified closure scope** is the portion holding treatment/outcome evidence. Compare both sets directly—never silently assume they match.

### 8.1. Dimensions to Check

| Dimension | Closure Question |
|---|---|
| **Service/API** | Do REST v1/v2, GraphQL, admin, internal APIs share the defect? |
| **Data/tenant** | Are all tenants, object classes, sensitive data protected? |
| **Identity/role** | Learner, teacher, tenant admin, system admin, workloads, vendor support? |
| **Environment** | Production, staging, DR, sandbox, temporary test deployments? |
| **Region/account** | Primary/secondary, cloud accounts, namespaces, and network paths? |
| **Runtime version** | Live running image digest, library/JDK version, IaC revision? |
| **Async processing** | Queues, workers, CronJobs, retries/DLQ, delayed callbacks? |
| **Storage/cache** | DB, object storage, caches, signed URLs, search indexes, replication? |
| **Time window** | When did exposure start; when did fix take effect? |
| **Dependencies** | Third-party APIs, IdP, KMS, proxies, service mesh? |
| **Business behavior** | Do positive workflows still work without bypassing security? |

### 8.2. Affected Population Requires Authoritative Evidence

If a scanner spots a vulnerable package in container images across three workloads, do not read only Maven files in one repo. Trace artifact digests through registries, deployed images, replicas, CronJobs, failed rollouts, and DR clusters in scope; verify **every running/potentially runnable instance** covered by the closure claim.

### 8.3. Partial Remediation

For example, controller v2 fixed BOLA while API v1 stays live; accurate status is **partially remediated** with the open path listed—unless v1 is disabled/decommissioned and evidence verifies zero traffic/identity paths remain. Splitting findings per service can clarify ownership, yet keep links and never report "overall fixed" while exposure remains.

### 8.4. Never Extrapolate Staging to Production

Passing staging tests proves fix design and behavior under one setup, while production differs in gateways, IdPs, secrets, caches, storage IAM, or releases. Closure must pair staging negative tests with **runtime/config identity evidence**, plus controlled production verification where risk/method permits and requires.

### 8.5. Never Extrapolate Point-in-Time to the Whole Period

An audit finding that admin access lacked review last quarter can be fixed going forward via a new review and process. Today's fix **does not erase the historical deviation**; past-period compliance assessments under the audit methodology may still report the finding.

## 9. Defining Acceptance Criteria Before Executing Remediation

Acceptance criteria must describe an **observable security outcome**, not the name of an engineering task.

### 9.1. Weak vs. Strong Examples

| Weak | Stronger, Testable |
|---|---|
| "Add permission check" | Unauthorized actor is denied prior to DB/queue/storage side effects across in-scope routes |
| "Upgrade JDK" | Workloads run approved runtime build; vulnerable versions/old jobs resolved and re-checked for affectedness |
| "Enable MFA" | Eligible privileged human login paths require MFA per policy; invalid/fallback attempts denied |
| "Fix logs" | Synthetic critical event travels source→collector→rule→on-call with timestamps and audit trail |
| "Fix backups" | Isolated restore meets workflow/data integrity/RPO per BIA and test method |
| "Rotate secrets" | Leaked credential revoked/rotated, old-credential tests denied, consumers use new secret |
| "Close audit finding" | Corrective action, period/method operating evidence, and appropriate assessor/risk-reviewer decision exist |

### 9.2. Elements of a Testable Criterion

- **Precondition:** version, environment, test actor, data, and state.
- **Input/attack or failure condition:** wrong-tenant request, revoked token, synthetic event, outdated image, collector failure...
- **Expected behavior:** deny, validate, alert, restore, or quarantine.
- **Side-effect invariant:** zero unauthorized DB rows, queue messages, objects, or grants created.
- **Success guardrail:** valid requests/business workflows continue per policy.
- **Evidence source:** test reports, runtime configs, audit events, population, timestamps.
- **Scope limitation:** untested paths/regions/configs.
- **Retest trigger:** release, role, vendor, pipeline, data-flow, or infra changes.

### 9.3. Note on Percentage Metrics

Closing a specific finding usually rests on **explicit control/risk conditions**, not "overall coverage rose from 95% to 98%." One failed critical invariant still needs urgent attention despite a high test pass rate.

## 10. Retest Methods: Re-Check Exact Defect Conditions, Not Just Re-Run Scanners

### 10.1. A Credible Retest Has Multiple Layers

1. **Source/design review:** does the fix address root cause rather than one symptom?
2. **Build/artifact mapping:** was the fixed version built, signed/identified, and deployed?
3. **Configuration check:** are policies, feature flags, environment variables, and IAM accurate?
4. **Reproduction retest:** original discovery scenario no longer reproduces.
5. **Related abuse cases:** similar variants tested?
6. **Negative assertions:** unauthorized actions blocked before side effects.
7. **Positive regression:** legitimate business flows unbroken.
8. **Monitoring verification:** audit/detection remains active or gains coverage.
9. **Scope completeness:** affected services/instances reconciled.
10. **Independent review:** authorized reviewer confirms outcomes and limitations.

### 10.2. Retesting Can Combine Multiple Tools

| Finding Source | Suitable Retest |
|---|---|
| SAST code finding | Code-path review + focused tests + active artifact verification |
| SCA/CVE | Affectedness + dependency/image runtime scan + patch/mitigation validation |
| DAST/API finding | Reproduce authorized requests + negative/positive regression |
| Penetration-test finding | Re-test exploit conditions per rules of engagement; verify class-level fix |
| IAM/config finding | Inspect effective permissions + allow/deny tests |
| Logging/detection finding | End-to-end synthetic events + collector health |
| Privacy/data-flow finding | Approved data payload/retention/deletion verification |
| Vendor finding | Vendor evidence + customer integration/control verification |
| Compliance audit finding | Corrective evidence + design/operating assessment per engagement |
| Backup/DR finding | Restore, business transactions/RTO/RPO, and data reconciliation |

### 10.3. Retest Tools Can Fail

A scanner reporting zero vulnerabilities may occur because:

- Resources are unscannable or scan tokens expired.
- Endpoints were accidentally excluded from scope.
- API paths changed so tests missed affected behavior.
- Signatures/payloads do not match the exploit variant.
- Detection rules or report queries were disabled.
- Fix was tested in staging while production stays undeployed.

In such cases, outcome is **INCONCLUSIVE**, never automatically turned into PASS.

### 10.4. False Negatives and Bypasses

If testing only the old PoC post-fix, the defect may survive via alternate paths. Consider **threat models, trust boundaries, and defect families**. For IDOR, test read/update/export, roles, tenants, nested resource IDs, async workers, and download links; you needn't fuzz the entire Internet, yet cover enough to back the stated claim.

### 10.5. Never Run Unauthorized Testing

Retesting requires authorization, rate/data safety, scope, time windows, and stop conditions. Use synthetic tenants, mock callbacks, isolated restores, or approved production probes; never exploit real customer data or launch unauthorized attacks on third parties to prove closure.

## 11. Verifying the Fix Reached the Exact Runtime

### 11.1. Change-to-Runtime Chain

```text
Finding F-123
  -> approved remediation plan
  -> source change PR-456 / commit SHA
  -> build/test run ID
  -> artifact identity (image SHA-256 digest)
  -> deployment approval/change ID
  -> actual running workload/image/config version
  -> security retest in affected environment
  -> approved closure record
```

Missing the link from tested artifact to **live running runtime** leaves the "fix deployed" claim weak.

### 11.2. Why Tags Are Insufficient

Container tags can be overwritten depending on registry/policy. Match using immutable image digests or artifact identities. Yet a digest proves only the artifact identity, not the absence of logic flaws; behavioral tests remain necessary.

### 11.3. Commonly Forgotten Workloads

- Legacy deployments or inactive replicas that can scale back up.
- Kubernetes CronJob controllers spawning Pods from old templates/images.
- DR clusters or standby regions left un-updated.
- Workers consuming dedicated queues.
- Lambda/serverless functions pointing to old versions.
- Old container instances undrained or failed rollouts.
- Cached/config secrets driving old behavior despite new artifacts.

### 11.4. Illustrative Read-Only Inventory

```bash
# Illustrative OBSERVATION commands in an authorized Kubernetes context.
# Do not cause outages, restarts, or resource deletions.
kubectl -n learning get deployments,statefulsets,cronjobs,jobs -o wide
kubectl -n learning get pods -o wide
kubectl -n learning get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

These commands **do not by themselves prove** tenant authorization, release provenance, security policies, or complete cluster/region checks; cross-reference with defined inventories and tests.

### 11.5. IaC Drift

Updated Terraform/Kubernetes manifests do not guarantee effective IAM or network states match. Inspect apply/change results, runtime policies, resource trust, associated roles, and permission tests. If manual overrides exist, check change governance as a root cause.

## 12. Case A: Closing a BOLA Finding for a Multi-Tenant REST API

### 12.1. Original Finding

In a grade-reporting system, an API returned synthetic data of tenant B to a principal in tenant A.

| Field | Illustrative Content |
|---|---|
| Finding | `F-RESULT-042` |
| Requirement | Every result access must verify role + tenant + object ownership |
| Endpoint | `GET /api/v1/results/{id}` |
| Test actor | Synthetic teacher tenant A |
| Target | Synthetic result tenant B |
| Original observation | HTTP 200 with unauthorized data |
| Root-cause hypothesis | Controller queried by ID, omitting object authorization |
| Affected class | Read/update/export/download paths needing investigation |
| Risk | Confidentiality/integrity of learner grade data |

### 12.2. Designing a Fix Independent of Client-Supplied Tenant

One solution enforces **server-side verified actor → tenant membership → resource ownership policy** prior to returning data or producing side effects.

```java
// Illustrative Spring Boot code; interfaces and types are abstractions.
@Service
public class ResultAccessService {
    private final ResultRepository results;
    private final ResultAuthorizationPolicy policy;

    public ResultAccessService(ResultRepository results,
                               ResultAuthorizationPolicy policy) {
        this.results = results;
        this.policy = policy;
    }

    @Transactional(readOnly = true)
    public ResultDto read(VerifiedActor actor, UUID resultId) {
        var result = results.findById(resultId)
            .orElseThrow(ResultNotFoundException::new);

        // Enforce object-level authorization at the trusted server boundary.
        // Never use client-supplied X-Tenant-ID as authorization.
        policy.requireCanRead(actor, result);
        return ResultDto.fromAuthorized(result);
    }
}
```

This snippet is **not production-ready**: `VerifiedActor` and `ResultAuthorizationPolicy` are hypothetical, and you must evaluate caching, permission updates, owner mapping, privacy logs, and alternate entry points. Query mechanics may also differ if data shouldn't even enter memory before authorization; real designs must protect other paths and access efficiency.

### 12.3. Retesting Must Include Both Positive and Negative Cases

```java
// Pseudocode Spring Boot integration test.
// SyntheticFixtureFactory, TestTokenIssuer, SideEffectProbe are system-defined.
@SpringBootTest
@AutoConfigureMockMvc
class ResultAuthorizationClosureIT {
    @Autowired MockMvc mvc;
    @Autowired SyntheticFixtureFactory fixture;
    @Autowired TestTokenIssuer tokenIssuer;
    @Autowired SideEffectProbe effects;

    @Test
    void sameTenantValidReadStillWorks() throws Exception {
        var teacherA = fixture.teacherIn("tenant-A");
        var resultA = fixture.resultIn("tenant-A");

        mvc.perform(get("/api/v1/results/{id}", resultA.id())
              .header("Authorization",
                      "Bearer " + tokenIssuer.forActor(teacherA)))
           .andExpect(status().isOk());
    }

    @Test
    void otherTenantReadDeniedWithoutSideEffects() throws Exception {
        var teacherA = fixture.teacherIn("tenant-A");
        var resultB = fixture.resultIn("tenant-B");
        var before = effects.snapshot(resultB.id());

        mvc.perform(get("/api/v1/results/{id}", resultB.id())
              .header("Authorization",
                      "Bearer " + tokenIssuer.forActor(teacherA)))
           .andExpect(status().isForbidden());

        assertThat(effects.snapshot(resultB.id()))
              .isEqualTo(before);
    }
}
```

This is **pseudocode**, not immediately compilable without implementing helpers. `MockMvc` can bypass gateways, IdPs, and production networks; closure claims must state limitations and add end-to-end evidence as needed.

### 12.4. Case Matrix to Verify

| Case | Expected |
|---|---|
| Teacher A reads authorized result A | Allowed |
| Teacher A reads result B | Deny, zero payload leaked |
| Student A edits grade A without permission | Deny |
| Teacher A creates export job for class B | Deny prior to DB/queue |
| Worker receives job with spoofed tenant | Refuse/quarantine |
| Download URL points to unauthorized report B | Deny/expire per policy |
| Token has wrong issuer/audience/expiry | Deny |
| Tenant role revoked | Deny per designed session/token semantics |
| API v1/v2 and internal routes | Zero bypasses in scope |
| Stale Redis/cache results | Does not break enforcement |

### 12.5. Closure Evidence

- Original PoC/test case and expected invariant.
- Source fix/PR/commit review, API/worker code coverage.
- Release image digest and observed deployment across affected scope.
- Synthetic negative/positive test reports, fixtures, timestamps.
- Before/after DB/queue/storage checks or event reconciliation.
- Runtime authorization/audit verification.
- Explicit limitations and residual-risk assessment.
- Verification reviewer and closure approval.

### 12.6. When Can It Not Yet Close?

If v1 passes yet v2 or workers remain untested, you cannot close the finding broadly when the affected class includes those paths. If HTTP `403` returns after creating an unauthorized job, retesting must **FAIL**. If broken fixtures or app downtime make all requests return `403`, retesting is **INCONCLUSIVE**, not security PASS.

## 13. Case B: Queues, Workers, and Side Effects After an HTTP 403

### 13.1. Time-of-Check/Time-of-Use Flaws

A system may accept a request, create an export job, enqueue an event, and only then check authorization and return denied. The worker subsequently runs based on message metadata. Result: **HTTP 403 yet unauthorized data processing still executes**.

### 13.2. Invariant to Preserve

"No unauthorized resources are created/read/written after an unauthorized request; event replays create no unauthorized effects; every worker validates trusted job ownership/state before processing."

### 13.3. Test Strategy

1. Prepare test tenants A/B with synthetic data holding stable IDs.
2. Snapshot DB export jobs, queue event IDs, and relevant object storage keys.
3. Send unauthorized export request as user A for result B.
4. Confirm HTTP denial and **zero unauthorized rows/events/files**.
5. Wait a bounded window matching async architecture; check delayed effects.
6. Inject a forged/duplicate event into an **authorized test queue**; verify worker rejects/quarantines.
7. Retry/replay an already processed event; check idempotency.
8. Run tenant A's positive export to confirm valid business workflow.
9. Record job IDs, trace IDs, artifact digests, test fixtures, evidence hashes.

### 13.4. How Far Can a Worker Trust Messages?

An internal queue message does not guarantee valid tenant/actor claims. Producers may be bypassed, events replayed, or data emitted by old workers. Workers must validate **stored job state, trusted ownership, allowed transitions**, using a least-privilege service identity. Never treat "only internal services can publish to the queue" as object-level authorization.

### 13.5. Pseudocode Preventing Duplicate Effects

```java
// Pseudocode; does not fully solve DB/external storage atomicity.
@Transactional
public ProcessOutcome process(ExportEvent event) {
    ExportJob job = exportJobs.findByIdForUpdate(event.jobId())
        .orElseThrow(UnknownJobException::new);

    exportPolicy.requireWorkerCanProcess(job);

    if (job.isCompleted()) {
        return ProcessOutcome.alreadyCompleted(job.resultRef());
    }

    // External side effects need stable object keys, idempotency, and reconciliation.
    return exportCoordinator.processWithRecoveryChecks(job);
}
```

### 13.6. Why "Queue Depth 0" Is Insufficient

An empty queue may mean workers succeeded, ACKed and lost side effects, or dropped messages. Closure should rest on **business effect and data integrity reconciliation**, not merely queue metrics.

## 14. False Positive, Duplicate, and Not Applicable: Closing Without Erasing History

### 14.1. False Positive Is a Conclusion Requiring Proof

A SAST tool flags `Random` in security token generation, yet the code actually only picks background colors in a UI test and never enters an authentication path. You must:

- Inspect source, data flows, callers, and trust boundaries.
- Confirm version/code path and purpose.
- Check whether any other path uses the same value as a security token.
- Record evidence and rationale.
- Have a reviewer verify before marking `FALSE_POSITIVE` or `NOT_APPLICABLE` per definitions.

Never suppress an entire repository-wide rule for one benign instance; broad suppression hides future real findings.

### 14.2. Duplicate Linked to Canonical Finding

Two scanners flagging **the exact same root cause/instance** with sufficient investigative mapping may be deduplicated. The canonical finding must hold the union of affected assets, sources, priorities, and closure conditions. Duplicate records link `duplicate_of` without losing audit sources.

### 14.3. Not Applicable

A vulnerability affecting only an unbuilt, unloaded feature/module or unused service under defined conditions may be inapplicable if vendor advisories, build/runtime evidence, and affectedness analysis support it. Retain recheck triggers if the feature enables or releases change.

### 14.4. Decommissioning Also Needs Verification

Turning off API v1 at the gateway may leave internal URLs, CronJobs, background workers, or old object links alive. If closing as `NO_LONGER_EXPOSED`, verify inventory, effective deny/disable tests, and appropriate data/credential cleanup.

### 14.5. Never Turn a Hard Finding into "Duplicate"

If the same CVE appears on primary and DR workloads, each needs fix/removal evidence. If the canonical finding omits DR, closing the DR record as duplicate drops real risk.

## 15. Risk Acceptance and Compensating Controls Do Not Mean Fixed

### 15.1. Four Ways to Respond to Risk

Depending on governance frameworks, options are **reduce/mitigate, avoid, transfer/share, accept**. Shifting partial costs/contracts externally does not remove data/obligation accountability. For security findings, record **which treatment was chosen, why it fits risk criteria, and evidence of effectiveness**.

### 15.2. What Should an Exception Record Contain?

```yaml
risk_exception_id: "RISK-EX-DEMO-015"
finding_id: "F-VENDOR-SDK-026"
disposition: "ACCEPTED_WITH_CONDITIONS"
status: "ILLUSTRATIVE_NOT_APPROVED"
scope:
  vendor_component: "<exact-library-and-version>"
  services: ["<affected-service>"]
  environments: ["<affected-environment>"]
inherent_risk: "<approved-risk-assessment>"
residual_risk: "<assessment-after-compensating-controls>"
reason: "<documented-business-justification>"
compensating_controls:
  - control: "<scope-limited-technical-mitigation>"
    verification: "restricted://<valid-test-evidence>"
limitations:
  - "Root cause remains until vendor patch"
owner: "<control-owner>"
risk_owner: "<authorized-acceptor>"
decision_at: "<UTC-timestamp>"
valid_until: "<policy-based-expiry>"
reassessment_triggers:
  - "vendor-patch-available"
  - "new-known-exploitation"
  - "change-in-exposure-or-data"
remediation_reference: "<linked-open-plan>"
evidence_refs: []
```

### 15.3. When Is Risk Acceptance Inappropriate?

If a law, standard, contract, or regulation mandates a control without a valid exception mechanism, an internal risk owner cannot "waive" it and claim compliance PASS. An exception may guide temporary operational decisions, yet **never erases nonconformity** in external assessments.

### 15.4. Is the Compensating Control Effective or Merely Present?

Suppose a third-party SDK with a known vulnerability cannot be patched yet; the organization restricts endpoints via network rules and reduces service rights. Verify **actual exposure/reachability, permission denials, and config drift monitoring**—not merely stating "firewalled."

### 15.5. Post-Closure Tracking

Exception expiry, risk shifts, vendor advisories, or new exploit triggers must trigger reviews/reopens. If ticketing tools lack automatic reopen, maintain a linked risk register and reminders so findings never vanish.

## 16. Closing SCA/CVE and Runtime Patch Findings

### 16.1. Affectedness Must Be Determined First

A CVE in a dependency graph may:

- Affect live running libraries/runtimes.
- Exist only in test scope or build-only tooling.
- Carry a vendor-backported patch leaving the version string unchanged.
- Require a feature/config the application leaves disabled.
- Have a reachable vulnerable code path or require special exploit preconditions.

Never claim **affected** or **unaffected** solely from a version string. Check vendor advisories, runtime/build evidence, affectedness, exploit preconditions, and scope.

### 16.2. Closure Acceptance

| Step | Evidence |
|---|---|
| **Affected instances** | Dependency/SBOM + services/containers/assets + versions/digests |
| **Treatment** | Patch/update/backport/mitigation rationale, changes |
| **Deployment** | Active runtime artifact/version across all affected instances |
| **Technical retest** | Scanner/applicability check and suitable behavioral tests |
| **Regression** | Application functional tests and security checks |
| **Residual exposure** | Remaining versions, DR/old images, constraints, exceptions |
| **Approval** | Security reviewer and risk decision if incomplete |

### 16.3. Maven Dependency Example

```xml
<!-- Illustrative version-management example; does NOT imply this artifact
     is vulnerable or fixes any specific CVE. -->
<dependency>
    <groupId>org.example</groupId>
    <artifactId>example-library</artifactId>
    <version>APPROVED_VERSION_PLACEHOLDER</version>
</dependency>
```

Updating the version is only partial. The pipeline must build the new image, verify its digest, deploy, confirm the JVM actually loads the dependency version inside the artifact, and test behavior. If an old jar lingers on the classpath, config changed while risk remains.

### 16.4. When Scanners Stop Reporting

Verify the scanner holds valid credentials, asset inventory, updated signatures/advisories, and healthy data feeds. "0 findings" after a failed scan is no proof of fix. If tooling cannot inspect runtime, use methodical alternative evidence and document limitations.

### 16.5. Old Images and Rollbacks

Old versions sitting in registries may not be actively exposed, yet if rollback policies or CronJob templates can redeploy them, govern reintroduction risk. Block deploying old artifacts, update templates, monitor drift, or handle per retention/incident recovery rules.

## 17. Closing IAM, MFA, and Credential Exposure Findings

### 17.1. Access Revocation Example

Security finds a vendor API key in commit history. Engineering removes the key from source and swaps the secret in Kubernetes. **The finding may not be resolved**, because the old key might still work at the vendor, logs may hold copies, old workers keep using it, and the new key's permissions might remain overly broad.

### 17.2. Closure Criteria for Leaked Credentials

1. Identify key type, scope, active services, and source exposure.
2. Investigate per incident policy if signs of unauthorized use exist.
3. Revoke/invalidate the old credential in the authoritative system.
4. Rotate to a scoped replacement protected in a secret manager.
5. Verify the old credential fails under token/session revocation semantics.
6. Update consumers and verify valid business workflows still work.
7. Search for copies in logs/artifacts/CI/caches where permitted; restrict permissions and retention.
8. Add preventive controls (secret scanning, restricted scopes, no secret logging).
9. Preserve effective tests, change history, and residual risk.

### 17.3. MFA Enrollment Differs from Effective Enforcement

A screenshot showing "MFA enabled" does not prove every privileged human login path goes through MFA. Check:

| Path | Verification |
|---|---|
| Primary IdP login | Users lacking MFA are denied per policy |
| Recovery console/fallback | Cannot bypass privileged requirements |
| Break-glass | Matching controls, auditing, and expiry exist |
| Privileged role assumption | Approval/MFA/context conditions per architecture |
| Active sessions | Revocation/session refresh semantics handled |
| Service accounts | Workload identity controls instead of fake user MFA |

### 17.4. Privilege Removal

Editing an IAM policy file is insufficient if resource policies, trust policies, group inheritance, session credentials, or cross-account roles still grant the action. Closing requires **effective allow/deny tests** for affected principals/resources and permission audit logs.

### 17.5. Do Not Break Production to Test Denials

Test using authorized test identities and synthetic resources; never revoke an active production admin service principal just to see "if the system crashes" without an approved runbook/authorization. Closure verification balances rigor with availability.

## 18. Closing Logging, Detection, and Security Monitoring Findings

### 18.1. Fixing Rule YAML Does Not Mean Detection Works

A SIEM rule may parse fine while the application stops emitting `tenant_id`, the collector breaks, or alerts route to the wrong on-call. A finding closes only when **the required monitoring path operates live in scope**.

### 18.2. End-to-End Evidence

```mermaid
flowchart LR
    X["Synthetic security event"] --> S["Source/application log"]
    S --> C["Collector / pipeline"]
    C --> P["Parser + normalized schema"]
    P --> R["Detection rule evaluation"]
    R --> A["Alert delivery"]
    A --> O["On-call acknowledgement"]
    O --> I["Triage / incident record"]
    C --> H["Source health and freshness"]
    H --> V["Closure verification"]
    I --> V
```

### 18.3. Required Tests

- Known synthetic malicious behavior generates an event with trace/test ID.
- Event contains actor, resource/tenant, action, outcome/timestamp per policy.
- Collector in affected region/account ingests the event within measured latency.
- Parser preserves critical fields; rule detects expected scenario.
- Alert reaches the right queue/on-call, and responder acknowledges and triages.
- Benign synthetic event does not create false incidents (per rule criteria).
- Collector/source failure triggers a health alert or missing-evidence state.
- Log retention, access control, and redaction remain accurate.

### 18.4. Why 0 Alerts Is a Dangerous Metric

Zero alerts can reflect zero malicious events, detector misses, down sources, disabled logging, or broken queries. **Never substitute 0 alerts for closure evidence** on a detection finding. Pair positive known-case tests with source coverage.

### 18.5. Historical Gaps Cannot Be Fixed Retroactively

If 6 hours of logs were lost last week with no backfill source, fixing the collector today **does not restore historical evidence**. The finding may carry a two-part outcome: current control restored, historical gap/impact assessed and residual limitations documented. Never rewrite old period reports as "no gap."

## 19. Closing Cloud Misconfiguration, TLS, Encryption, and Data-Handling Findings

### 19.1. Public Storage Exposure

If a bucket went public via bad cloud policy, closure takes more than flipping one toggle:

- Identify affected resources/objects/access paths and exposure window.
- Review logs for unauthorized access per observability; trigger IR/privacy as needed.
- Fix bucket/IAM/resource policies, public access blocks, cache/CDN links, and IaC.
- Verify effective anonymous/unauthorized requests are denied within authorized testing bounds.
- Confirm authorized service/user requests still succeed.
- Inspect storage replicas, signed URLs, or alternate hostnames.
- Record residual uncertainty, monitoring, and approval.

### 19.2. TLS/Certificate Findings

Renewing a certificate while the app still uses a `trust-all hostname verifier` does not secure TLS identity validation. Retesting requires clients to connect successfully to trusted servers matching hostnames and **reject wrong certificates/hostnames** per policy across affected endpoints and clients.

### 19.3. Encryption/Key Management

Enabling encryption at rest is vital yet does not replace authorization. A finding on overly broad KMS grants needs **effective permission tests**, avoiding leaking raw key material in evidence. Rotating/deleting keys must follow change/safety plans so backup restores or live data aren't broken.

### 19.4. Data Minimization and Deletion

A webhook leaking PII beyond approved purposes requires fixing outbound payloads, logs/queues/backups, and vendor retention where applicable. Closure must specify **which copies are controlled**, deletion evidence, contractual exceptions, and unobservable locations. Never say "all copies are gone" merely because new code stops sending the field.

### 19.5. Configuration as Code vs. Effective State

A policy/network rule in Git might be unapplied, overridden, or deployed to the wrong account. Closure requires live cloud audit/config evidence and tests, not merely IaC review.

## 20. Closing Backup, DR, and Business Continuity Findings

### 20.1. Backup Completed Is Not Recoverability

A finding "PostgreSQL backup cannot restore due to missing KMS grant in recovery region" cannot close simply because the next day's backup job succeeded. Verify **actual restore capability and business workflows** per requirements.

### 20.2. Retest Scenario

1. Approved exercise scope/environment using synthetic data and checkpoints.
2. Confirm backup/recovery points, key policies, and retention.
3. Restore into isolated recovery resources.
4. Record actual UTC start/end timestamps for real steps.
5. Verify app DB schemas, constraints, role/tenant ownership, and data reconciliation.
6. Verify acknowledged submissions and RPO per business requirements.
7. Test student login, exam submission, teacher result read/export per permissions.
8. Verify TLS/IAM/KMS/auditing were not relaxed to achieve availability.
9. Measure observed RTO through business-ready state, not just Pod Running.
10. Document limitations: staging/simulated vs. production, capacity, vendor outages.

### 20.3. RTO and RPO Measure Different Things

If primary drops at 10:00, infra recovers at 10:25, exam-submission app works at 10:47, and the recovery point is 09:55:

- **Observed business recovery duration:** 47 minutes per start/end definition from 10:00 to 10:47.
- **Recovery-point age:** 5 minutes before disruption.
- **ACK integrity review:** still requires reconciling acknowledged transactions.

Meeting RTO does not compensate for missing RPO or cross-tenant authorization regressions.

### 20.4. Failback and Split-Brain

If DR fixes test only failover while failing back lets both regions write concurrently and diverge, closure claims must note limitations/remaining risk. For findings citing lack of controlled failback, test write ownership/fencing and reconciliation per design—do not close on failover alone.

### 20.5. Exercise Evidence Levels

Tabletops verify decisions/processes; restore drills verify data components; functional/full technical exercises verify broader scope. **Never use a simulated-only exercise to claim technical recovery verified** for unexecuted steps.

## 21. Closing Third-Party Findings and External Assurance Reporting

### 21.1. Is Vendor Saying "Fixed" Sufficient?

Not necessarily. Distinguish:

- Vendor-operated controls: need evidence per contract/assurance scope, notices/reports, and sometimes independent assessment.
- Customer-operated controls: need customer-specific API config/credential/webhook tests.
- Shared controls: both sides hold obligations needing verification.

A vendor stating "SOC report renewed" evidences only controls/periods within that report—it does not fix customer webhook HMAC verification.

### 21.2. Vendor Webhook Example

Finding: callbacks from a PDF vendor lacked signature validation. Vendor publishes a new security guide; customer team adds HMAC code. Closure needs:

1. Verify implementation against **vendor's actual signature specification** (raw bytes, encoding, timestamp/signing input).
2. Proper key management, rotation, and replay windows.
3. Invalid/tampered/stale/replayed callbacks rejected.
4. Known job/tenant binding and zero unauthorized side effects.
5. Valid callbacks still succeed; duplicates are idempotent.
6. Runtime identity/clients/configs deployed; logs leak no secrets.

### 21.3. External Audit Findings

An auditor finds privileged access reviews missed an account during the period. Running an access review today is the right action, yet the **historical period deviation** may still require reporting. Corrective action can cover authoritative population reconciliation, owner training, and operating evidence in the next period. Who approves closure under an external audit scheme/contract follows engagement rules, not internal tickets alone.

### 21.4. Vendor Dependency and Concentration

If a third party suffers an outage lacking continuity alternatives, re-signing an SLA or opening a support ticket does not prove the control is fixed. You need BIA-driven fallbacks, contract scope, approved risk acceptance, or tested alternative workflows.

### 21.5. Subprocessor / Data Location

A vendor adds an unreviewed subprocessor: closure needs change notices, updated data flows, legal/privacy/contract assessments, policy decisions, and actual config controls where applicable. Never infer location solely from vendor headquarters address or out-of-scope statements.

## 22. Limits of Automated Closure

### 22.1. What Automation Does Well

- Linking finding ID ↔ PR/change ↔ build ↔ deployment ↔ test run.
- Checking evidence freshness/required fields.
- Detecting runtime image/config drift.
- Rerunning authorized tests post-release/change.
- Reopening findings when scanners or tests catch regressions.
- Queuing missing evidence or expired exceptions.
- Prompting reviewer evaluation without faking approval.

### 22.2. What Automation Must Never Auto-Infer

| Signal | Must Never Auto-Conclude |
|---|---|
| PR merged | Vulnerability fixed in production |
| Pipeline green | Security requirement passed across all affected assets |
| Scanner stopped alerting | Zero vulnerabilities |
| Ticket Closed | Verified risk reduction |
| Vendor status Operational | Customer integration healthy |
| IAM policy text updated | Effective permission revoked |
| Backup job succeeded | Business RTO/RPO satisfied |
| Invalid request returned 403 | Zero data/queue/storage side effects |
| Risk acceptance created | Compliant or risk-free |

### 22.3. Auto-Close Should Require Guardrails

For eligible low-risk, deterministic issues, an automated closure flow may fit if:

- Scope/criteria/rule version were reviewed.
- Source health and population are complete.
- Positive/negative automated retests pass.
- Deployment/applicability verified.
- Audit trail and reviewer policy permit it.
- Reopen mechanisms and human escalation exist.

**Never apply broad auto-close to critical security findings** based on a single tool signal lacking multi-source evidence and proper authority.

### 22.4. Risk of Tool Gaming

When teams are judged by closed ticket counts, they may suppress rules, alter severities, delete scanner targets, or mark duplicates arbitrarily. Measure **verified fixes, reopen rates, exposure age, critical residual risk, and evidence quality** instead.

## 23. Designing the Closure Evidence Pack

### 23.1. A Pack Adequate for Independent Reviewers

| File Group | Contents |
|---|---|
| **Original finding** | ID, source, criteria, scope, redacted PoC, severity, timestamps |
| **Affectedness** | Inventory/release/tenant/asset map, excluded paths with rationale |
| **Root cause** | Analysis and impact on sibling instances of the same class |
| **Treatment decision** | Fix, mitigation, acceptance, false positive, duplicate... |
| **Changes** | PRs, IaC, change approvals, code reviews, vendor notices |
| **Runtime identity** | Active images/configs/permissions, regions, and deployments |
| **Verification procedure** | Preconditions, test data, negative/positive/side-effect checks |
| **Results** | Test reports, raw observations, pass/fail/inconclusive, timestamps |
| **Data-quality check** | Scanner/source/collector health, completeness |
| **Residual risk** | Unknowns, coverage limits, time-bound exceptions |
| **Approval** | Reviewer identity, authority, date, decision |
| **Post-close monitoring** | Regression triggers, alerts, exception expiry, accountable owner |

### 23.2. JSON/YAML Evidence Packs Need Integrity

References may point to restricted artifact stores. Hashes detect file modifications relative to a digest, yet **do not prove the original source was right**. Redacted copies must show sufficient test results for review; raw evidence kept must follow access/retention/IR legal hold rules.

### 23.3. Sample Closure Record YAML

```yaml
closure_record_id: "CLOSE-EXAMPLE-023"
finding_id: "F-RESULT-042"
finding_source: "authorized-security-assessment"
control_id: "CTRL-OBJECT-AUTHORIZATION"
closure_status: "PENDING_REVIEW"
proposed_reason: "VERIFIED_FIXED"
assessed_scope:
  service: "result-and-report-api"
  environments: ["isolated-staging"]
  api_versions: ["v1", "v2"]
  tenant_fixtures: ["tenant-A", "tenant-B"]
  active_artifact: "sha256:<observed-digest>"
  assessed_at_utc: "<actual-time>"
original_condition:
  security_invariant: "Reject cross-tenant access without side effects"
  evidence_ref: "restricted://<redacted-original-finding>"
root_cause:
  assessment_ref: "restricted://<root-cause-review>"
  affected_instance_inventory: "restricted://<scope-reconciliation>"
treatment:
  change_id: "<approved-change-record>"
  source_revision: "<reviewed-commit>"
  runtime_observed: false
verification:
  method: "authorized-positive-negative-regression-and-side-effect-check"
  test_run: "<actual-test-run-id>"
  positive_result: "NOT_ASSESSED"
  negative_result: "NOT_ASSESSED"
  async_side_effect_result: "NOT_ASSESSED"
  data_quality_status: "PENDING"
  evidence_refs:
    - "restricted://<test-results>"
    - "restricted://<deployment-observation>"
residual_risk:
  unknown_paths: ["<explicit-exclusions>"]
  risk_owner_decision: "PENDING"
closure_review:
  prepared_by: "<fix-owner>"
  verified_by: "<authorized-security-reviewer>"
  approved_by: "<closure-authority>"
  approved_at_utc: "<actual-time>"
reopen_triggers:
  - "authorization-policy-change"
  - "api-worker-or-release-change"
  - "regression-detection"
evidence_handling:
  classification: "restricted"
  retention_policy: "<approved-policy>"
```

**This template has no real results yet.** Never replace placeholders with PASS automatically; mark `CLOSED_VERIFIED_FIXED` only once evidence and approvals exist.

## 24. Quality and Protection of Closure Evidence

### 24.1. Evidence Must Support the Exact Claim

A screenshot saying "test passed" shows only that a program printed pass. To conclude a security defect was fixed, reviewers must know:

| Attribute | Question |
|---|---|
| **Relevance** | Does evidence test the exact risk scenario/original finding? |
| **Completeness** | Is the set of affected assets/entry points complete? |
| **Provenance** | Who/what were the source, tool, collector identity, reviewer? |
| **Integrity** | Are there logs, hashes, revisions, and edit controls? |
| **Freshness** | Generated on current release/config after the fix? |
| **Accuracy** | Do test outcomes match real behavior, not just UI status? |
| **Reproducibility** | Are preconditions, fixtures, and methods documented to rerun? |
| **Independence** | Does the reviewer have appropriate separation from the fix team? |
| **Confidentiality** | Is evidence holding PII/secrets protected/redacted? |
| **Limitations** | Which parts were untested or lacked sources? |

### 24.2. Chain of Custody

For incident/forensic/external audit findings, evidence may need strict preservation:

1. Preserve original artifacts and event IDs unmodified.
2. Record collector identity, source, and UTC timestamps.
3. Enforce access restrictions and retention per policy/legal hold.
4. Store hash/integrity metadata where helpful.
5. Document transforms/redactions via versioned methods.
6. Log who viewed/shared/edited metadata.
7. Never edit old logs/PoCs to manufacture a "clean history."
8. Grant reviewers read access appropriately without sending keys or raw student records.

**A hash only verifies bytes against a digest**; it does not prove authenticity, unspoofed sources, or complete population. Inspect provenance and trust.

### 24.3. Evidence Should Not Expose Sensitive Data

Cross-tenant read tests should use synthetic grade data. Never paste real student grades, emails, JWTs, active signed URLs, or secret keys into public tickets or group chats. Store restricted evidence securely and circulate redacted summaries.

### 24.4. Evidence Purged Due to Retention

If original findings or logs expired under retention, never fabricate historical data. Options:

- Reconstruct via verified alternative sources.
- Run a current controlled re-test while explicitly documenting historical evidence limits.
- Evaluate impact on compliance/IR obligations.
- Mark INCONCLUSIVE when conclusions are impossible.

Never equate "record not found" with "control never failed."

## 25. Review Process and Segregation of Duties at Closure

### 25.1. Four-Eyes Principle by Risk Level

Many organizations require at least two roles: the remediation implementer and the verifier/approver. Separation of duties should match severity, compliance, and conflict-of-interest risk. **Critical BOLA/PII exposure** merits deeper verification than a low-risk policy typo.

### 25.2. Illustrative Authorization Matrix

| Activity | Responsible | Accountable / Approver | Consulted |
|---|---|---|---|
| Triage finding | Security triage | Security/control owner per policy | Business/technical owner |
| Determine affected scope | Engineering/AppSec | Finding owner/reviewer | SRE, data owner |
| Fix code/config | Engineering/platform | Change authority | Security, QA |
| Retest | Independent test role or authorized security reviewer | Closure verifier per risk | Fix author |
| Accept residual risk | Risk owner | Proper authority tier | Security, legal/privacy |
| Classify false positive | Qualified analyst/reviewer | Security reviewer | Source/scanner owner |
| Close administrative record | Ticket owner per procedure | Closure approval authority | Compliance/audit |
| Reopen regression | Security/monitoring | Finding owner | App/SRE |

This is a **reference RACI**, not replacing an organization's formal governance/approval policy.

### 25.3. What Should a Closure Reviewer Ask?

1. Is the original finding record intact and traceable?
2. Were closure criteria defined upfront and commensurate with risk?
3. Is coverage of affected instances verified?
4. Is the fix actually deployed in runtime or still sitting in a PR?
5. Did negative/positive and side-effect tests use accurate preconditions?
6. Are data sources/test harnesses functioning properly?
7. Are legitimate users, performance, and business continuity unaffected?
8. Is control design/operation sound, or did it just block one specific PoC?
9. Are remaining unknowns or time-bound exceptions documented?
10. Does the approver hold proper authority with timestamp?
11. Which conditions would make this conclusion stale or trigger reopening?

### 25.4. When Reviewer and Developer Disagree

Engineering reports fixed while AppSec sees API v1 undeployed. Avoid personal debates: reconcile release IDs, runtime digests, and test outputs. If a finding spans multiple affected services, split/track child instances and mark **partially fixed** rather than closing the whole finding as verified fixed.

### 25.5. What Authority Do External Auditors/Pentesters Hold?

During an engagement, independent assessors may require retest/approval before declaring closure under contracts/schemes. An internal ticket moving to Closed **does not rewrite prior independent reports** or automatically generate new certifications.

## 26. SLAs, Exposure Time, and Closure Quality Metrics

### 26.1. Choosing Accurate Time Milestones

| Milestone | Meaning |
|---|---|
| `t_detected` | Finding first detected and recorded |
| `t_triaged` | Risk/affectedness/owner assigned |
| `t_contained` | Exposure-limiting measure applied and verified |
| `t_fix_started` | Remediation begins |
| `t_fix_merged` | PR/config change merged |
| `t_deployed` | Fix present across affected runtime scope |
| `t_retested` | Verification meets evidence in scope |
| `t_approved` | Closure decision approved |
| `t_closed` | Ticket transitions to closed |
| `t_regression` | Evidence of control regressing or assumptions shifting |

### 26.2. MTTR Has Multiple Definitions

"Mean Time To Remediate" may mean detection→deploy, detection→verified fix, or finding opened→ticket closed. These endpoints differ. A **metric contract** must specify numerator, denominator, exclusions, paused clocks, and time windows.

A more meaningful metric is **time to verified risk reduction**, while accounting for pre-fix mitigations, staggered multi-instance rollouts, and exception treatments.

### 26.3. Exposure Age Is Not Ticket Age

A CVE may exist before a scanner detects it, or a token leak before an incident is reported. `t_detected` is not necessarily when exposure began. Reports should note uncertainty around first-exposed time and risk assumptions rather than drawing historical certainty from one timestamp.

### 26.4. Metrics Worth Tracking

| Metric | Purpose | Pitfall |
|---|---|---|
| **Verified closure rate** | Findings holding proper closure evidence/approval | Must separate dispositions |
| **Time to verified fix** | Speed of real risk reduction across affected scope | Ticket close ≠ runtime fix |
| **Critical exposure aging** | How long major risks stay open | Severity/affectedness shifts |
| **Reopen/regression rate** | Fix quality and coverage | High reopens sometimes reflect better monitoring |
| **Unverified closure count** | Tickets closed without evidence | Not every disposition requires identical retesting |
| **Partial remediation count** | Scope only partly addressed | Do not lump into Fixed |
| **Overdue accepted risks** | Exceptions past expiry | Never let waivers become permanent |
| **Closure evidence freshness** | Does the record still match current runtime? | New releases can make evidence stale immediately |
| **Root-cause recurrence** | Same defect class returning | Sharing a CVE/name alone does not prove same cause |
| **Retest coverage** | Do critical assets/routes have criteria-based tests? | Tests may fail to mirror production |
| **Vendor pending verification** | Vendor claims "fixed" without evidence | Contracts and shared responsibility |
| **Finding distribution by disposition** | Fixed vs. accepted vs. false-positive/duplicate | Never claim "100% fixed" from 100% closed |

### 26.5. Computing Rates with the Right Denominator

Suppose in a month 100 findings move to `Closed`:

| Closure Reason | Count |
|---|---:|
| Verified fixed | 62 |
| Accepted risk | 12 |
| False positive | 14 |
| Duplicate | 8 |
| Not applicable | 4 |

**Workflow Closed rate = 100%**, yet **verified fixed is 62/100 = 62% of closed items**, which does not mean the other 38 were mishandled. Each disposition has its own outcome. For a meaningful fix rate, define **eligible valid-remediation findings** and the reporting population—never count false positives as things that "should have been patched."

### 26.6. Avoid Rewarding Ticket Churn

If KPIs count only closed tickets, teams may suppress scanners, downgrade severities, over-mark duplicates, purge old tickets, or close right at PR merge. Combine **critical exposure, verified remediation, repeat findings, risk acceptance expiry, and evidence quality** to prevent perverse incentives.

## 27. Illustrative SQL Reporting Closure Without Misgrouping Dispositions

Assume a finding management system has an audit snapshot containing `finding_id`, `closure_reason`, `verified_at`, `scope_status`, `risk_exception_expiry`, and active state. This SQL illustrates quality checks, not a specific vendor product schema.

```sql
-- PostgreSQL pseudocode; run only in authorized data warehouses.
-- Schema/column names are illustrative; adapt to real systems.
SELECT
    closure_reason,
    COUNT(*) AS closed_count,
    COUNT(*) FILTER (
      WHERE closure_reason = 'VERIFIED_FIXED'
        AND verified_at IS NOT NULL
        AND scope_status = 'COMPLETE'
    ) AS verified_fixed_with_scope_evidence,
    COUNT(*) FILTER (
      WHERE closure_reason = 'ACCEPTED_RISK'
        AND risk_exception_expiry < :as_of_utc
    ) AS expired_risk_acceptances,
    COUNT(*) FILTER (
      WHERE verification_status IN ('INCONCLUSIVE', 'NOT_TESTED')
        AND closure_reason = 'VERIFIED_FIXED'
    ) AS suspicious_fixed_closures
FROM finding_closure_snapshot
WHERE status = 'CLOSED'
  AND closed_at >= :period_start_utc
  AND closed_at < :period_end_utc
GROUP BY closure_reason
ORDER BY closure_reason;
```

### 27.1. Caveats on the Query

- `verified_at IS NOT NULL` is only a **metadata quality check**, not proof tests ran properly.
- `scope_status = COMPLETE` must derive from an authoritative affected-instance inventory.
- Accepted risk having an expiry is not enough; check proper approver authority, residual-risk assessment, and monitored triggers.
- Define **as-of snapshots** so retroactive status edits do not distort trends.
- `CLOSED_DUPLICATE` is valid only with a linked canonical finding retained in aggregates.
- Omitting open findings makes "closure quality" unable to describe total exposure risk.

### 27.2. Metrics Need Drill-Down

Each bucket should link to restricted finding IDs and evidence under access control. Leadership reports can share aggregates and material risks without exposing exploit details, student records, or credentials.

## 28. Java State Machine: Blocking Finding Closure When Evidence Is Missing

### 28.1. Distinguishing Closure Proposals from Approvals

A workflow can let engineering submit a **proposal** while security reviewers decide. Using a transition guard reduces the risk of automation closing tickets before retesting exists.

```java
// Illustrative lesson model, not a complete domain model.
public enum FindingState {
    OPEN,
    FIX_CLAIMED,
    RETEST_PENDING,
    CLOSURE_REVIEW,
    CLOSED,
    REOPENED
}

public enum ClosureReason {
    VERIFIED_FIXED,
    FALSE_POSITIVE,
    DUPLICATE,
    NOT_APPLICABLE,
    ACCEPTED_RISK
}

public record ClosureEvidence(
        boolean scopeVerified,
        boolean technicalRetestPassed,
        boolean reviewerAuthorized,
        boolean riskAcceptanceApproved,
        boolean reasonSpecificProofPresent) {}

public final class ClosureGate {
    public static boolean mayClose(ClosureReason reason, ClosureEvidence e) {
        if (reason == null || e == null || !e.reviewerAuthorized()) {
            return false;
        }
        return switch (reason) {
            case VERIFIED_FIXED ->
                e.scopeVerified() && e.technicalRetestPassed();
            case ACCEPTED_RISK ->
                e.riskAcceptanceApproved() && e.reasonSpecificProofPresent();
            case FALSE_POSITIVE, DUPLICATE, NOT_APPLICABLE ->
                e.reasonSpecificProofPresent();
        };
    }
}
```

### 28.2. Why This Code Is Only Illustrative

Booleans can be spoofed by users or services without authorization checks, verified evidence linkage, and durable audit trails. A **production implementation** also requires:

- Access controls on who can submit closure proposals vs. approvals.
- Validation of evidence type/period/version/source.
- Immutable status transitions or tamper-evident history.
- Reviewer independence/risk-tier policies.
- Transaction/concurrency constraints preventing closure after reopening.
- Reason-specific checks: `duplicate_of` ID, exception expiry, false-positive proof...
- Integration with change management, scanners, runtime/test results.
- Alerts/reopens when evidence goes stale or critical tests fail.

### 28.3. Never Auto-Close on `lastScanFound == false`

If a scan failed to run, `found == false` may just be an API error default. A sound closure gate requires explicit **scan completed + source healthy + scope complete + applicable test result**; never infer PASS from the absence of errors.

## 29. End-to-End Case Study: Closing a Finding "API Returns 403 Yet Still Leaks Reports"

### 29.1. Context

A multi-school learning platform:

- `identity-service`/IdP verifies identities.
- `exam-api` and `result-api` are Java/Spring Boot services.
- `report-api` receives PDF export requests.
- `report-worker` processes the queue; has a retry CronJob.
- PostgreSQL stores exam results and export jobs.
- Object storage holds reports and signed links.
- CI/CD builds container images, deploying to primary and DR clusters.
- Audit events flow from API/worker to collector/SIEM.

During an authorized penetration test with synthetic data, teacher A calls `POST /api/v1/reports/export` for class B. The API returns `403`, yet the test observer detects an export job row in PostgreSQL and sees the worker generate B's PDF.

### 29.2. Original Finding

```yaml
finding_id: "F-REPORT-EXAMPLE-029"
title: "Unauthorized cross-tenant report export side effect"
source: "authorized-security-test"
status: "VALIDATED_OPEN"
criteria: "Cross-tenant export must not create or expose data"
affected:
  service: "report-api"
  api_versions: ["v1"]
  worker_and_queue: "INVESTIGATE"
  environments: ["isolated-staging"]
  data: "synthetic-grade-records"
observed:
  http_status: 403
  unauthorized_export_job_created: true
  unauthorized_pdf_created: true
root_cause_status: "UNDER_INVESTIGATION"
remediation_owner: "report-service-team"
security_reviewer: "application-security"
risk_owner: "learning-platform-business-owner"
closure_acceptance:
  - "authorization before DB/queue side effects"
  - "worker validates job ownership and state"
  - "cross-tenant requests leave no unauthorized artifact"
  - "valid same-tenant exports still succeed"
  - "affected runtime versions verified"
```

This is a **simulated record** to practice accurate finding descriptions. No real learner data or out-of-sandbox exploitation exists.

### 29.3. Hypothetical Timeline

| Milestone | Event | Assessment |
|---|---|---|
| Day 1 | Test confirms API 403 yet cross-tenant PDF generated | Valid finding; risk/incident impact needs triage |
| Day 1 | SRE temporarily pauses export endpoint v1 within authorized scope | Containment, not root fix |
| Day 2 | Dev updates controller adding object-level check | Fix claimed; async untested |
| Day 3 | PR merged and unit tests pass | Source partially verified |
| Day 4 | Staging integration test denies request, DB row count unchanged | Evidence improved within scope |
| Day 5 | Old queued event retries; worker still exports file | Retest FAILS; finding stays OPEN |
| Day 6 | Dev fixes worker policy and job state machine | Remediation expanded |
| Day 7 | Negative queue replay/cross-tenant tests pass | Async behavioral evidence |
| Day 8 | Primary deploys new image; DR CronJob still runs old image | Deployment incomplete; cannot close full scope |
| Day 9 | DR CronJob template updated and live images verified | Runtime inventory reconciled |
| Day 10 | Authorized end-to-end tests pass across staged/approved scopes | Awaiting coverage and limitation review |
| Day 11 | AppSec reviews source, artifacts, tests, residual risks | Closure review |
| Day 12 | Decision per scope and policy, approved closeout logged | Can close verified fixed within proven scope |

**All dates, outcomes, and day counts are examples**, not an organizational SLA or evidence from a real system.

### 29.4. Why Day 3 Could Not Close

The merged PR proved source changes, yet the original finding concerned **unauthorized export job/PDF side effects**. Without worker/retry tests, live runtime observations, or checking all affected paths, acceptance criteria remained unmet.

### 29.5. Why Day 5 Kept the Finding Open

Negative HTTP tests passed on the request path, yet old queued events still produced files. This is a **retest failure**, not an "unrelated new finding," because it shares the same threat/root-cause class. Update root-cause assessment, affected scope, and remediation plan.

### 29.6. Why Day 8 Could Not Close Globally

Primary was patched yet the DR CronJob kept the old version; if triggered, the risk returns. Never report "fixed globally" while an affected instance stays unfixed. You may close a primary child instance if using granular tracking, while keeping the canonical finding active for DR.

### 29.7. Writing the Closure Statement After Day 12

An appropriate conclusion:

> "Across the reviewed inventory of routes/workers/configs and environments checked at release digests D1/D2, negative/positive tests using synthetic tenants A/B confirm unauthorized export requests are denied prior to DB/queue/storage side effects, including retry/replay cases in the test suite. Primary and DR deployments in scope were reconciled. Untested APIs/features, production data, or threat variants are explicitly noted in limitations; future changes to these will trigger regression testing."

**Inappropriate:** "Zero BOLA left; system is completely safe."

### 29.8. Assurance Claims per Subject

| Claim | Evidence Needed | Valid Conclusion |
|---|---|---|
| Source fix accurate | Code review, commits | Design implementation reviewed |
| New version deployed | Runtime digest mapping | Applied on observed workloads |
| Request denied | Negative/positive tests | Verified behavior on tested routes |
| Zero unauthorized export effects | DB/queue/object state, bounded async tests | Side-effect invariant tested |
| Worker replay safe | Known job/tenant/replay tests | Replay behavior tested |
| Monitoring logs attempts | Synthetic event source→sink | Detection/audit chain in tested scope |
| All environments fixed | Primary/DR/CronJob inventory | Only if full affected population verified |

### 29.9. Remaining Limitations

If testing ran only in staging while configs differ from production, explicitly note the limitation and approved plan for corresponding production verification. Never conclude "production fully verified" solely from staging tests, even after merging into main.

### 29.10. Post-Closure Actions

- Regression suite runs whenever API/worker/auth policies change.
- Kubernetes/registry admission guards block redeploying old image digests per policy.
- SIEM monitors cross-tenant denials and unexpected export job lifecycles.
- Risk owner reviews if third-party data flows/storage scopes change.
- Reopen if behavior regresses or new evidence refutes the conclusion.

## 30. Practice Reviewing Closure Files with Adversarial Scenarios

Reviewers should practice distinguishing **real fixes**, **temporary mitigations**, **non-applicability**, and **missing evidence**, never defaulting to one label for every ticket.

### 30.1. Scenario Matrix

| Scenario | Reasonable Initial Closure Decision | What Remains Missing |
|---|---|---|
| PR fixes SQL injection, undeployed | RETEST/DEPLOYMENT_PENDING | Live release + exploit-case negative test |
| Critical CVE vanishes after scanner credential failure | INCONCLUSIVE | Source health and runtime affectedness |
| Public bucket fixed, yet old signed links still accessible | NOT_FIXED/PARTIAL | Effective deny + link/ACL review |
| Vendor reports resolved, customer webhook untested | FIX_CLAIMED | Customer-specific tests and vendor evidence |
| MFA enrollment 100%, fallback login omits MFA | FAILED | Enforcement fix + negative tests |
| Duplicate scanner records on exact same instance | CLOSED_DUPLICATE if mapping sufficient | Canonical linkage and affectedness |
| Vulnerability absent from deployed artifact, full evidence | NOT_APPLICABLE/false positive per criteria | Report scope and change triggers |
| SOC report renewed, customer CUECs undone | CUEC finding stays open | Customer implementation/operating evidence |
| Backup job passes, restore test fails | OPEN | KMS/restore/business integrity retest |
| SIEM rule fixed, collector down 1 hour | PARTIAL/INCONCLUSIVE | Source coverage, backfill/impact |
| Fix on primary, DR runs old image | PARTIAL | DR rollout/retest |
| Deprecated API turned off at gateway, internal port open | NOT_FIXED | All access paths blocked/decommissioned |
| Ticket accepted risk lacking expiry | NOT_VALID_ACCEPTANCE | Risk authority, conditions, expiry |
| Unauthorized response became 403, yet DB still mutated | FAILED | Zero unauthorized side effects |
| Current control fixed, past audit period deviated | CURRENT_FIXED; historical deviation retained | Assessment/management response |

### 30.2. Never Apply One Template Retest to Everything

Policy-review findings need process/operation evidence over time; BOLA findings need behavioral tests; data-retention findings need verification across copies/processors; DR findings need restore/application integrity checks. Pick methods by **control objective and failure mode**, not whichever tool is handiest.

### 30.3. Reviewers Should Avoid Both Extremes

Not every finding must stay open forever if the cause sits outside the organization with lawful/policy-compliant risk acceptance; nor should every "fix claimed" close immediately. **Transparency of disposition and residual risk** is the core goal.

## 31. Reopening Findings: When and on What Evidence?

### 31.1. Common Triggers

- Regression tests fail after a release, rollback, or feature-flag change.
- Old vulnerable artifacts redeploy via CronJobs/DR.
- New vendor advisory alters affectedness.
- Previously overlooked privileges/endpoints/assets discovered.
- Exception expires or compensating controls fail.
- Broken source/collector renders initial closure evidence untrustworthy.
- Threat intel reveals new exploit path tied to the same root cause.
- Real incident shows the fix failed to block the original condition.
- Data flow/tenant model/IdP/KMS changes invalidate closure assumptions.

### 31.2. Reopening Must Not Overwrite History

Preserve the original finding, original closeout evidence, closure reason/date, and reviewer. Create a **reopen event** with timestamp, trigger, fresh evidence, scope, and affected versions. Never erase old passing tests or rewrite historical status to look pretty.

### 31.3. Same Vulnerability or New Finding?

Link both in these cases:

- Same root cause and fixed component regressed → **reopen or regression child** per workflow.
- New attack path inside an **unresolved class-level gap** → expand/reopen canonical finding.
- Independent root cause causing a similar security property failure → new finding, linked as related-risk.

Define rules upfront to avoid double counting or hiding recurrence.

### 31.4. Change-Driven Revalidation

A policy tested on Spring Boot release R can turn stale upon upgrading the auth framework, adding a proxy, changing issuer/audience, splitting tenant DBs, or adding workers. Closure remains **valid historical truth for that scope/period**, yet claims about the present require updating/revalidating.

### 31.5. Lifecycle Example

```text
2026-10-03  Finding F-REPORT-EXAMPLE-029 observed in staging R1
2026-10-07  Fix applied in R2, test suite passed within documented scope
2026-10-09  Closure approved, reason VERIFIED_FIXED, evidence E1..E7
2026-11-01  R1 image reintroduced to DR CronJob unexpectedly
2026-11-01  Regression alert linked to original finding, status REOPENED
2026-11-02  Authorized containment and new remediation plan initiated
```

Dates above are an **illustrative scenario**, not reflecting a real incident or organizational schedule.

### 31.6. Governance Principle

A high **reopen rate** may indicate poor fixes, weak scope checks, or stronger detection programs. Never punish catching regressions; reward early disclosure, root-cause fixes, and honest evidence.

## 32. Common Mistakes When Closing Findings

| Mistake | Why Wrong | Proper Practice |
|---|---|---|
| Ticket Done = security finding Fixed | Workflow status is not runtime evidence | Explicit closure reason, retest, approval |
| PR merged = patched | Unbuilt/undeployed and may miss instances | Map commit→artifact→active runtime |
| HTTP 403 test = no unauthorized access | Side effects may happen prior to deny | DB/queue/storage negative assertions |
| Staging test pass = production pass | IAM/gateway/runtime/config differ | Explicit scope and production applicability |
| Scanner stops alerting = fixed | Tool may fail or miss assets | Source health + affectedness + retest |
| Scanning only one cluster | DR, CronJobs, or serverless missed | Authoritative affected-instance inventory |
| Fixing only old PoC | Alternate paths sharing root cause remain | Class-level threat model and test matrix |
| Fixing SIEM rule = detection works | Source/parser/routing may be broken | End-to-end synthetic source→analyst check |
| 0 alerts = zero incidents | Telemetry blind spots | Heartbeats, coverage, and known-case tests |
| MFA enabled UI = all admins enforced | Fallback/role/session paths bypass | Effective privileged-path tests |
| Changing key in config = revoked | Old keys/tokens may stay active | Old credential denied + consumer review |
| Dropping CVE from build file suffices | Old runtime image still deployed | Live image/version + policy guards |
| Renaming endpoint = decommissioned | Internal routes/old clients persist | All access paths disabled/verified |
| Disabling security feature unreviewed | Workaround bypass | Scoped approved mitigation + retest |
| Vendor saying "resolved" suffices | Customer integration may still fail | In-scope customer verification |
| Backup job success = DR finding closed | Restore/app integrity untested | Observed business restore/RTO/RPO |
| New SOC report closes all compliance gaps | CUECs/customer controls missing | Shared responsibility mapping |
| Missing evidence marked false positive | Unknown does not prove no flaw | INCONCLUSIVE or evidence gap |
| Duplicate just for matching CVE | Affected instances do not match | Canonical linkage and union scope |
| Closing Not Applicable because no exploit seen | Missing exploit ≠ non-applicable | Affectedness/preconditions evidence |
| Risk accepted = risk removed | Exposure remains | Risk register, owner, expiry, monitoring |
| Internal waiver = mandatory compliance met | Does not alter law/contract/cert criteria | Record residual nonconformity honestly |
| Reviewer is sole fix author | Self-review/conflict on high risk | Policy-driven review independence |
| Report hash proves report accurate | Hash only protects bytes vs. digest | Provenance/accuracy/completeness |
| Editing historical audit records | Breaks chain of custody | Immutable originals + linked corrections |
| Marking tool timeout as PASS | Unconcluded test | INCONCLUSIVE and repair harness |
| Storing PII/tokens in tickets | Creates new exposure | Synthetic data and restricted evidence |
| Closing findings to hit period-end KPIs | Hides risk, creates bad incentives | Verified remediation, critical exposure age |
| Zero post-closure tracking | Regressions/expiries missed | Change-driven revalidation and reopening |
| Splitting findings small to lower severity | Loses systemic root cause | Linked parent/child risks and reviews |
| Omitting positive workflow tests | Deny-all fix breaks availability | Positive and negative regression tests |
| Measuring only Closed count | Accepted/false positive are not fixed | Report by disposition + verified state |

### 32.1. A "Closed" Finding May Still Need Follow-Up

Even once remediation is verified, monitoring, post-incident legal duties, data-subject notices, or access-log reviews may remain. **Technical closure**, **incident closure**, **audit closure**, and **regulatory closure** can be separate workflows; never use one system's state to declare every obligation finished.

### 32.2. Never Overstate Security Assurance

Retesting on a few synthetic accounts does not guarantee every actor, input, environment, and future change. Sound reports state **what was checked, what was not checked, and conditions under which the conclusion breaks**.

## 33. Pre-Closure Checklist Before Moving a Finding to Closed

### 33.1. Scope and Criteria

- [ ] Finding ID, source, original evidence, and criteria complete?
- [ ] Risk/business/data impact and criticality triaged?
- [ ] Affected services/versions/regions/identities/tenants identified?
- [ ] Legacy APIs, queues, workers, CronJobs, DR, storage paths checked as applicable?
- [ ] Root-cause class understood to a depth matching severity?
- [ ] Closure reason chosen explicitly without lumping accepted/false-positive into fixed?
- [ ] Acceptance criteria define testable security outcomes, not mere work items?

### 33.2. Fix and Effective Implementation

- [ ] Code/config/patch/IaC changes have approvals and source/versions?
- [ ] Tested artifact digest/commit mapped to live runtime?
- [ ] Verified rollout across all affected instances?
- [ ] Old images/deployment templates/DR environments handled?
- [ ] Effective IAM/network/TLS/secret policies meet requirements?
- [ ] No bypass features or weakened controls introduced to finish fast?
- [ ] Fix preserves legitimate positive business workflows?

### 33.3. Verification and Evidence

- [ ] Original reproduction condition retested under clear conditions?
- [ ] Related in-scope attack paths/threat variants tested?
- [ ] Negative tests confirm zero unauthorized side effects?
- [ ] Positive tests confirm legitimate flows keep working?
- [ ] Async states observed long enough / per consistency model?
- [ ] Tool/source/collector health and test fixtures valid?
- [ ] Logs/test results include provenance, timestamps, query/test versions?
- [ ] Evidence states scope/limitations and has access controls?
- [ ] Independent verification commensurate with severity/engagement?
- [ ] Test failures/inconclusive runs never flipped to PASS?

### 33.4. Closure Decision

- [ ] Residual risk and unverified paths documented?
- [ ] Temporary mitigations/exceptions have owners, expiries, and retest triggers?
- [ ] Risk owner/closure approver holds proper authority?
- [ ] External audit/contractual obligations preserved where applicable?
- [ ] False positive/N/A/duplicate have rationale and linking evidence?
- [ ] Reports/metrics accurately show closure reason without overstating fixed?
- [ ] Approver/timestamp logged alongside actual evidence refs?
- [ ] Monitoring configured to detect regressions or reintroduced versions?
- [ ] Reopen conditions set when controls/architecture change?

### 33.5. When a Question Cannot Yet Be Answered

Never assume "probably fixed." Record **unknown or inconclusive** with rationale, owner, deadline, and scope. If risk is high, evaluate containment, risk escalation, or incident response per policy before continuing operations.

## 34. Practical Exercise: Evidence-Based Finding Closure

### 34.1. Comprehensive Scenario

A learning platform uses Java 21/Spring Boot, Kubernetes, PostgreSQL, SaaS IdP, and a PDF processing vendor. All events below are **hypothetical**, taking place in an exercise environment unless stated otherwise.

1. Finding `F-A`: report API returns HTTP 403 when teacher A reads tenant B, yet the DB export job still gets created.
2. Dev fixes the controller and merges PR; worker still trusts tenant from queue message.
3. HTTP tests pass; job replay still creates cross-tenant PDFs.
4. Staging deployed the new image, yet one production replica runs the old digest.
5. DR CronJob template uses the old image and could run after failover.
6. Finding `F-B`: scanner flags CVE in a Java library; dependency updated in Maven, yet old containers still run.
7. Scanner token expired so it reports "0 critical vulnerabilities" while skipping 30% of workloads.
8. Finding `F-C`: vendor support account has broad cloud admin scope with no expiry.
9. IAM policy file was fixed, yet trust policy still permits cross-account assume role.
10. Finding `F-D`: SIEM misses alerts when unauthorized jobs export PDFs.
11. Rule in Git fixed, yet DR region collector gets 401.
12. Finding `F-E`: leaked vendor API key removed from source; old key still calls the API.
13. Finding `F-F`: backup job 100% success, staging restore fails due to KMS grant.
14. Finding `F-G`: vendor announces HMAC webhook fixed; customer callback endpoint still accepts invalid signatures.
15. Finding `F-H`: SAST flags `Random` in UI animation unrelated to security tokens; reviewer holds data-flow proof of benign path.
16. Finding `F-I`: two scanners report the same public endpoint config issue, yet one ticket adds a DR resource absent from canonical scope.
17. Finding `F-J`: leadership accepts temporary risk on a vulnerability for 30 days with proper approval authority, lacking a recheck trigger for new exploits.
18. An external audit report concluded prior-period access reviews had a nonconformity; management ran a full review in the new period.
19. SRE proposes closing all tickets at sprint end for a "100% remediated" dashboard.
20. A security engineer proposes negative retests, full runtime inventory, and reason-specific closure packages.

### 34.2. Tasks

1. Identify the original security objective and affected scope for `F-A`.
2. Explain why `403` is insufficient proof of denial if the DB job was created.
3. Write a test matrix for API v1/v2, worker replay, storage, and positive/negative actor cases.
4. Design effective runtime verification across production replicas and DR CronJobs.
5. Build the sequence `PR → build digest → deployed image → retest → closure` for `F-A`.
6. Determine `F-A`'s status after merge, staging pass, and old DR image discovery.
7. Analyze `F-B`'s affectedness, including SBOM, build artifacts, and runtime jars.
8. Explain why a scanner reporting zero due to an expired token is `INCONCLUSIVE`.
9. Write acceptance criteria for `F-C` covering effective IAM grants/trust policies.
10. Design an end-to-end synthetic event to retest `F-D` from API to on-call.
11. List revocation/rotation steps and effective denial tests for `F-E`.
12. Outline a restore drill checking RTO/RPO/data integrity for `F-F`.
13. Design positive/negative webhook tests (signature, timestamp, replay, job binding) for `F-G`.
14. Write a defensible false-positive closure rationale for `F-H`.
15. Assess whether `F-I` can close entirely as duplicate or must expand canonical scope.
16. Add required fields for risk acceptance `F-J`, especially new-exploit triggers.
17. Explain why today's access review does not erase the prior-period audit deviation.
18. Classify all 10 findings into Verified Fixed, Partial, Mitigated, False Positive, Duplicate, Accepted, or Inconclusive per current evidence.
19. Design a closure evidence YAML record for at least one technical finding.
20. Write an approval workflow with segregation of duties and authority for a critical finding.
21. Calculate and explain why `100% closed` differs from `% verified fixed` when false positives and accepted risks exist.
22. Propose three signals capable of automatically reopening a finding post-closure.
23. Identify which case demands security incident escalation instead of waiting for sprint review.
24. Write a 150–200 word executive summary for leadership **without overstating** remediation progress.
25. Propose a dashboard showing critical open risks, unverified scopes, expiring exceptions, and verified closures.
26. Build a follow-up plan if a vendor supplies no further evidence within the period.
27. Distinguish historical audit closure, technical closure, and residual-risk acceptance in the exercise.
28. Explain why modifying tests to drop failing cases violates assurance integrity.

### 34.3. Grading Guidance

Strong submissions will:

- Keep `F-A` open until **worker/DR/runtime and DB/queue/storage side effects** are verified, rather than treating 403 or PR merges as fixed.
- Not close `F-B` merely on Maven dependency updates; inspect live running images and scanner data quality.
- Reconcile trust/resource/identity policies in `F-C`, not just one IAM text file.
- Assess `F-D` along synthetic event → collector → rule → on-call plus source health.
- For `F-E`, require true invalidation of the old key and exposure/incident assessment.
- For `F-F`, never substitute 100% backup success for actual restores.
- For `F-G`, verify customer webhook runtime despite vendor claims.
- For `F-H`, preserve data-flow evidence to close as false positive.
- For `F-I`, avoid dropping the DR resource in duplicate mapping.
- For `F-J`, maintain linked residual risk with expiry, triggers, and decisions.
- Never erase historical nonconformity via a new period's action.

## 35. Self-Review Questions

1. How does closing a finding differ from finishing a development task?
2. Which closure dispositions exist, and why can't all collapse into "fixed"?
3. What data must a finding record contain for valid retesting?
4. What is the difference between affected scope and verified closure scope?
5. Why must root cause analysis examine paths sharing the same defect class?
6. When does mitigation permit reducing exposure without closing verified fixed?
7. What owner, authority, expiry, and evidence does a valid risk acceptance need?
8. Does risk acceptance automatically erase regulatory/audit nonconformity?
9. Under which evaluation conditions do false positive and not applicable differ?
10. Why are two findings sharing a CVE not always duplicates?
11. What is needed to prove a decommissioned API is no longer exposed?
12. Why does a merged PR not prove a runtime fix?
13. How do image tags and image digests differ in closure evidence?
14. Which workloads are commonly missed when patching dependencies?
15. Why does a passing staging test not guarantee production is protected?
16. What purpose do positive tests serve alongside negative tests?
17. Why is HTTP 403 insufficient if queues/DBs/storage still mutate?
18. How do async event replay/idempotency relate to closure?
19. What can be concluded if a scanner reports zero after an authentication error?
20. What evidence is needed when patching a Java library with a CVE?
21. Why does updating a credential in config not guarantee the old key was revoked?
22. How do you verify effective IAM permissions instead of just policy text?
23. How does MFA enrolled differ from MFA enforced across privileged logins?
24. Does enabling a SIEM rule prove an event is properly detected?
25. How do lost historical logs affect closure and assessment periods?
26. Does a passing restore job prove RPO/RTO/data integrity?
27. Are vendor reports or "resolved" statements enough to close customer integration findings?
28. Which attributes must an evidence pack have to be auditable?
29. What can an artifact hash prove and what can it not prove?
30. Why shouldn't the sole fix author self-approve a critical finding?
31. What should a reviewer do when a retest returns inconclusive?
32. When is auto-close acceptable for a security finding?
33. How does MTTR-to-ticket-Closed differ from time-to-verified-remediation?
34. Why must verified closure rates separate closure reasons?
35. Can a historical audit finding be remediated retroactively?
36. When must a closed finding be reopened?
37. How do you preserve historical evidence when reopening due to regression?
38. How should dashboards represent residual risk after accepted closures?
39. Which failure mode do positive service regression tests prevent?
40. When must incident response be triggered during retesting?
41. Why is evidence provenance needed even when tooling shows PASS?
42. Why must closures include revalidation triggers when architecture changes?

## 36. Summary, Quick Decision Matrix, and References

### 36.1. One-Minute Finding Closure Rule

When a reviewer receives a request to transition a finding to Closed, check these questions in order:

1. **Right finding?** Are ID/source/criteria/original risk and affected instances clear?
2. **Right closure reason?** Fixed, mitigated/accepted, false positive, duplicate, or not applicable?
3. **Right scope?** Are API versions, workers, regions, roles, data, and deployments/tenants covered?
4. **Right runtime?** Was the source fix applied to actual running artifacts/configs?
5. **Right behavior?** Were original failure and sibling cases retested with positive/negative/side-effect invariants passing?
6. **Right evidence?** Are sources healthy, with preconditions, timestamps, provenance, and limitations?
7. **Right authority?** Do verifier and risk owner/closure approver hold proper authority and independence?
8. **Right remainder?** Do open risks/exceptions/unknowns have owners and follow-ups?
9. **Right history?** Were original findings, test failures, and audit records left unedited?
10. **Right future?** Are regressions, vendor notices, patch rollbacks, expiries, and change triggers monitored?

If evidence is lacking to answer a critical question, **never declare verified fixed just to make a dashboard green**.

### 36.2. Quick Decision Matrix

| Question | If Yes | If No / Unknown |
|---|---|---|
| Real finding applicable in scope? | Remediation/treatment workflow | False positive/N/A needs evidence; unknown requires investigation |
| Fix/root cause addressed across affected instances? | Retest | Partial/open |
| Live runtime/config applies the change? | Behavioral testing | Deploy/verify |
| Relevant positive/negative tests and side effects pass? | Reviewer evaluation | Failed/inconclusive; do not close fixed |
| Residual risk governed? | Closure gate | Risk review/exception |
| Approvals/evidence sufficient? | Close with explicit reason | Pending closure review |
| Post-closure changes/regressions occur? | Revalidate/reopen | Continue monitored status |

### 36.3. Key Takeaways

- **Finding closure is an evidence-backed assurance decision**, not merely moving a ticket to Done.
- **Fix claimed, deployed, verified, and approved** are distinct milestones; never collapse them into one status to inflate numbers.
- **Every closure reason means something different:** verified fixed, accepted risk, false positive, duplicate, not applicable... Reports must never count all of them as "vulnerabilities fixed."
- **Closure scope must match affected scope.** Inspect APIs, tenants, roles, workers, queue replays, storage, regions, CronJobs, and runtime versions where applicable.
- **Negative tests must check side effects** alongside positive tests preserving business operations; HTTP 403 alone is insufficient.
- **Never turn missing data into PASS:** broken scanners/collectors, incomplete inventories, or faulty test harnesses yield INCONCLUSIVE.
- **Technical retesting must inspect live running implementations**, not merely source/CI configs or vendor claims.
- **Risk acceptance needs authority, conditions, expiry, and tracking**—never turning mandatory requirements compliant.
- **External audits and historical deviations may need separate management** from current remediation; never erase history with today's actions.
- **Evidence needs provenance, freshness, completeness, integrity, and confidentiality**, paired with reviewer and limitations.
- **Post-closure is part of continuous assurance:** build regression triggers, monitoring, revalidation, and reopen paths from the start.

### 36.4. Guiding References

- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** control families for assessment/authorization, audit, configuration, incident response, system integrity, and related requirements.
- **NIST SP 800-53A — Assessing Security and Privacy Controls:** examine, interview, and test procedures useful when designing verification evidence.
- **NIST SP 800-37 — Risk Management Framework:** risk decisions, control assessments, and ongoing authorization/monitoring.
- **NIST SP 800-137 — Information Security Continuous Monitoring:** tracking post-remediation control state and revalidation triggers.
- **NIST SP 800-40 — Guide to Enterprise Patch Management Planning:** patching strategy and operational assurance where suitable.
- **NIST SP 800-61 — Incident Response Guidance:** incident handling, containment, recovery, and lessons learned per the organization's adopted revision.
- **NIST SP 800-34 — Contingency Planning Guide:** backup, restore, recovery planning, and testing.
- **NIST Cybersecurity Framework (CSF) 2.0:** risk governance across Govern, Identify, Protect, Detect, Respond, and Recover.
- **ISO/IEC 27001 and ISO/IEC 27002:** ISMS, control management, and findings/corrective actions within applicable scope.
- **ISO 19011 — Guidelines for auditing management systems:** evaluating evidence, findings, and follow-up audits.
- **OWASP Application Security Verification Standard (ASVS):** application security requirements and verification criteria.
- **OWASP API Security Top 10:** BOLA, broken authentication/authorization, and API attack surfaces.
- **OWASP Cheat Sheet Series — Authorization, Logging, Vulnerability Disclosure, and Secrets Management:** topic-based control design/check guidance.
- **CISA Known Exploited Vulnerabilities Catalog, NVD/CVE, and vendor security advisories:** inputs for vulnerability affectedness and risk triage; do not automatically prove a specific system is affected or fixed.
- **Kubernetes Documentation — Workloads, CronJobs, RBAC, and NetworkPolicy:** checking runtime/deployment scope and configuration.
- **PostgreSQL Documentation — Backup/Restore and Transaction Management:** verifying data integrity, recovery, and transaction semantics per deployed version.
- **Cloud provider IAM/Shared Responsibility/Backup/Security Monitoring documentation:** checking customer-operated permissions and controls.
- **Organization-approved contracts, policies, remediation SLAs, risk acceptance standards, and external assessment rules of engagement:** official basis for deadlines, approvals, and closure evidence.

Cross-check all documents above against current versions and legal/contractual contexts. No universal standard requires every finding to close in a fixed day count or via a single test type.

**Conclusion:** A finding is "well closed" when a reviewer can answer with evidence **what was wrong, why, what changed, which build is running, how it was tested, what risk remains, who approved it, and what could invalidate the conclusion**. That is the foundation enabling remediation programs to genuinely reduce risk and keep security assurance trustworthy across development, operations, and audits.
