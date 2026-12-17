# Training Development Teams to Read Evidence and Fix Root Causes

A development team recently enabled Semgrep on pull requests, CodeQL in the code analysis pipeline, and OWASP ZAP on staging. The team's dashboard shows hundreds of alerts, yet pull requests oscillate between two reactions: some developers immediately patch only the highlighted line so the tool goes quiet; others disable the rule or close the finding as a *false positive* because they do not know how to read the evidence. When retested with a different account, the exact same root cause resurfaces on an untested endpoint. The bottleneck is no longer **whether scanners exist**, but the team's ability to **understand results, verify hypotheses, fix the right architectural layer, and prove the fix works**.

The lesson **"Training Development Teams to Read Evidence and Fix Root Causes"** belongs to the **Adoption Roadmap** chapter of the `DEVSECOPS_SAST_DAST` module. Its focus is helping teams distinguish **SAST** (static source code analysis) from **DAST** (dynamic testing of running applications), read and verify outputs from **Semgrep, CodeQL, and OWASP ZAP**, and integrate consistent handling into **CI/CD**. This is not just a tool-training schedule: it is a capability-building program and operating mechanism ensuring every finding has a clear owner, evidence, status, root cause, and closure criteria.

The lesson uses a hypothetical `orders-api` scenario to trace from report analysis to root-cause remediation. All accounts, requests, report files, and metrics are **instructional data**, not live scans. Commands and code snippets are illustrative rather than validated configs for any specific tool/version.

> **Safety boundary:** Test only authorized code and environments, favoring sandboxes/staging with synthetic data and test accounts. Never put real credentials in documentation, logs, or exercises. Never run active DAST out of scope, especially against endpoints creating transactions, sending emails, processing payments, or deleting data. Offline labs process only synthetic evidence; no live system connections are needed. In STEP 4, code and tests are **authored but not executed**; subsequent technical verification belongs to a separate stage.

## Learning Objectives and Expected Deliverables

Upon completing this lesson, learners will be able to:

1. Read a finding from Semgrep, CodeQL, or ZAP and articulate **what the tool saw, what it did not see, and why it matters**.
2. Distinguish symptoms, data paths, sources/sinks, trust boundaries, exploit preconditions, impact, and **root cause**.
3. Classify **confirmed true positive, false positive, duplicate, not applicable, inconclusive, and coverage gap** with matching evidence.
4. Never mistake a login page's `HTTP 200`, a scan timeout, or an empty report for a secure application.
5. Design a safe vulnerability verification using synthetic data and **positive/negative controls**.
6. Author patches **at the right authorization/validation/encoding/data-access boundary**, rather than merely silencing the flagged line.
7. Write regression tests protecting invariants across multiple routes, roles, and entrypoints.
8. Reconcile source commits, image digests, scanner rulesets, target scope, and reports before declaring a retest successful.
9. Participate in triage as a developer, security champion, AppSec, QA, platform, or product owner.
10. Roll out a phased training program measuring **real capability and remediation quality**, rather than chasing closed-alert counts.
11. Design CI/CD workflows that never let a coverage-deficient report grant a release PASS.
12. Know when to escalate to specialists, request risk exceptions, and halt tests causing abnormal side effects.

**Practical deliverables:** a triaged finding record set, causal chain diagram, patch proposal, regression matrix, evidence bundle, retest decision, grading rubric, and team capability improvement plan.

## 1. Defining "Reading Evidence" in DevSecOps

Knowing how to run a scanner is not the same as knowing how to interpret its results. Someone can successfully run all three tools and still have no idea whether the report actually covered the required code or APIs.

**Reading evidence** means answering a verifiable chain of questions:

- **Source:** which tool, version, and run produced the evidence?
- **Scope:** which source code, rules, modules, routes, methods, roles, and environments were actually tested?
- **Observation:** what concrete facts appear in the snippet, trace, or request/response?
- **Hypothesis:** which control does the rule assert failed?
- **Preconditions:** what user role, input, object ownership, or state would an attacker need?
- **Impact:** if valid, which confidentiality, integrity, availability, or business rules are affected?
- **Verification:** what safe test separates a true positive from a false positive?
- **Root cause:** at which layer is the control missing, and how many call sites exist?
- **Remediation:** what change enforces the invariant?
- **Closure:** what evidence proves the patch runs on the exact artifact and every required path was retested?

If any link is missing, there may not yet be grounds to conclude. `INCONCLUSIVE` is a valid status—far more valuable than marking `FIXED` just to close a ticket.

### 1.1. Outcomes to Distinguish from Day One

| Status | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| `SCAN_COMPLETE_VERIFIED` | Tool finished across verified scope | Does not prove "zero vulnerabilities" |
| `SCAN_PARTIAL` | Some output exists, yet scope is incomplete | Never call zero findings clean |
| `CONFIRMED` | Evidence proves an applicable vulnerability | Not yet resolved |
| `FALSE_POSITIVE` | Evidence proves the rule flagged erroneously | Never apply to unfixed real issues |
| `NOT_APPLICABLE` | Does not apply to specific artifact/context | Does not mean the root cause vanished |
| `DUPLICATE` | Shares root cause with another record | Do not close the parent finding |
| `FIXED_UNVERIFIED` | Code changed without sufficient retesting | Never report risk eliminated |
| `VERIFIED_REMEDIATED` | Valid fix and regression evidence | Holds only within tested scope |
| `ACCEPTED_RISK` | Conditionally accepted by risk owner | Not remediation |
| `INCONCLUSIVE` | Insufficient evidence to classify | Never force true/false positive |

These names are an **illustrative internal taxonomy**, not mandatory Semgrep/CodeQL/ZAP enums.

## 2. Why Training Only to "Reduce Alert Counts" Fails

Programs judging developers by closed finding counts create perverse incentives:
- Moving code into a helper so the pattern rule stops matching while the dangerous sink remains.
- Moving validation to the frontend while the backend still trusts raw input.
- Adding a deny-all guard that passes negative tests while breaking positive operations.
- Disabling or suppressing rules to turn pipelines green.
- Closing findings as false positives without disproving the rule's hypothesis.
- Running DAST with an admin token without testing buyer roles.
- Retesting only the endpoint named in the alert while skipping other APIs/versions/GraphQL/exports.
- Reusing a report from an earlier commit because the new job timed out.
- Writing generic "not exploitable" notes untied to real conditions.

**Right goal:** percentage of findings with verified root causes, patches backed by regression tests and reviews, and met coverage requirements—not vanished red alert lines.

### 2.1. Operating Formula

An issue should follow this sequence:

```mermaid
flowchart LR
    A["Scanner finding"] --> B["Evidence review"]
    B --> C{"Hypothesis applicable?"}
    C -- "Unknown" --> D["Collect safe evidence"]
    D --> B
    C -- "No" --> E["Document FP / N-A"]
    C -- "Yes" --> F["Confirm root cause"]
    F --> G["Fix invariant at trust boundary"]
    G --> H["Regression: positive + negative"]
    H --> I["Retest right artifact + scope"]
    I --> J{"Evidence complete?"}
    J -- "No" --> K["FIXED_UNVERIFIED / INCONCLUSIVE"]
    K --> D
    J -- "Yes" --> L["Independent review + closure"]
```

## 3. Foundations Before Scanners: Data Flows and Trust Boundaries

Core skills every backend and frontend developer needs:

1. Know how requests travel from clients through gateways, controllers, services, repositories, caches, message brokers, and external integrations.
2. Identify **client-controlled data**: paths, queries, bodies, headers, cookies, and uploads.
3. Distinguish authentication (*who is sending?*) from authorization (*what may they do on which object?*).
4. Know where validation, encoding, parameterized queries, secrets management, and least privilege apply at the **right sink/boundary**.
5. Understand that session, cookie, token, CSRF, and CORS are not synonyms.
6. Read HTTP 403/404/200 against a business oracle; a 403 in a negative authorization test may be a pass.
7. Recognize one vulnerability can span multiple entrypoints despite a single scanner finding.
8. Recognize scanner blind spots around dynamic code, framework-specific behaviors, business logic, and runtime state.

### 3.1. Example: "An Entrypoint Is Not the Root Cause"

An API `GET /api/orders/{id}` previously returned order B2 when buyer A called it. The developer adds an owner check inside the GET controller and the alert disappears. Yet `GET /api/orders/{id}/export` or a GraphQL resolver still calls `OrderRepository.findById(id)` without enforcing owner/tenant bounds.

- **Symptom:** buyer A views B2 on GET.
- **Root cause:** service/repository does not consistently enforce object-level authorization.
- **Shallow fix:** guard in one controller.
- **Durable fix:** actor/tenant/action policy enforced across every data-access path; scoped queries; regression tests on every entrypoint.
- **Closure evidence:** A→A1 allowed, A→B2 denied across GET/export/GraphQL, no B2 leaks in bodies, logs, or job side effects.

Learners must **state the invariant themselves** before reading the solution. Fixing only the scanner-highlighted line fails the exercise.

## 4. Competency Framework Across Levels

Four observable competency levels for code reviews and labs:

| Level | Observable Capability | Evidence | Boundary |
| --- | --- | --- | --- |
| **L0 – Recognize** | Locates rule, file/line, message, request/response | Summarizes in own words | Cannot close findings alone |
| **L1 – Guided Triage** | Inspects source/target, states hypothesis, spots missing evidence | Filled triage worksheet | Needs reviewer approval |
| **L2 – Verify & Fix** | Builds safe repro, finds root cause, writes tests and patch | Retest bundle + diff + oracle | Cross-review before closure |
| **L3 – Lead & Improve** | Designs coverage/gates, coaches peers, spots systemic patterns | Playbooks, coaching, metrics | Still obeys authorization and sign-off |

**Do not equate level with years of experience.** A 10-year developer might excel at business logic yet sit at L1 on DAST; a junior might reach L2 on one CWE class after focused labs.

### 4.1. Measurable Skills Matrix

| Skill | L0 | L1 | L2 | L3 |
|---|---|---|---|---|
| Reading Semgrep rules/snippets | Identifies file/line | Explains pattern | Analyzes callers/context | Proposes rules + verifies FPs |
| Reading CodeQL data flows | Identifies source/sink | Follows traces & models | Reviews missing guards/call sites | Verifies queries/coverage |
| Reading ZAP evidence | Separates URL/method | Reads responses/headers | Authenticated repro/oracles | Designs contexts & safety |
| FP/TP triage | Does not self-close | Supplies initial evidence | Decides with review | Teaches classification |
| Root-cause fixing | Fixes sample lines | Locates guard/data boundary | Patches invariant + tests | Prevents org-wide recurrence |
| CI/CD gates | Understands pass/fail | Spots missing scans | Fixes adapters/report checks | Designs provenance-backed policies |
| Risk communication | States symptoms | States conditional impact | Writes clear RCAs | Explains tradeoffs/risk acceptance |

## 5. Roles and Responsibilities in the Training Program

Do not dump all security work onto AppSec, nor let developers self-approve findings when risk levels require independent review.

| Role | Training Responsibility | Real-Issue Responsibility |
| --- | --- | --- |
| **Developer** | Learn source/runtime evidence and test writing | Verify source context, fix code, supply repro/retest |
| **Security champion** | Coach team, run office hours, share triage templates | Initial review, escalate tricky cases to AppSec |
| **AppSec** | Design labs/FP standards, coach root causes | Triage high-impact issues, approve verification methods |
| **QA/SDET** | Teach fixtures, oracles, positive/negative controls | Build regression matrices and test new artifacts |
| **Platform/CI** | Teach scan integrity/provenance/credential safety | Maintain schedulers, scanner jobs, reports, gates |
| **Team lead/EM** | Allocate learning time, judge skill without alert counts | Ensure ownership, pacing, and reviews |
| **Service/product owner** | Describe business invariants and risk context | Confirm policies, sensitive data, and impact |
| **Risk approver** | Explain exception process | Approve scoped/expiring accepted risks, never "fix" alone |

### 5.1. Minimal RACI for a Key Finding

| Activity | Developer | Champion | AppSec | QA | Platform | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Gather scanner evidence | R | C | C | C | R | I |
| Verify business logic | R | C | C | R | I | A |
| Root cause and patch | R | C | C | C | I | A |
| Regression tests | R | C | C | R | I | A |
| Verify scan integrity | C | I | C | C | R/A | I |
| Triage security impact | C | R | A | C | I | C |
| Accept risk | C | C | C | I | I | A* |
| Verified finding closure | R | R | A* | C | C | I |

`R` = Responsible, `A` = Accountable, `C` = Consulted, `I` = Informed. The `*` notes that actual approval authority depends on organizational policy; do not assume one role holds authority across all severities.

## 6. Assessing Baseline Skills and Grouping Learners

Before workshops, run a **low-pressure baseline check**:

- Backend Spring developers: know transactions/repositories, need SAST traces, object authorization, and CodeQL coverage.
- Frontend/mobile developers: know UI/API flows, need trust boundaries, input validation vs output encoding, and negative API tests.
- QA/SDET: know test automation, need auth oracles, CWE/root causes, and safe DAST scopes.
- Platform/SRE: know pipelines, need report integrity, fail-closed design, secret scoping, and scan staging/cleanup.
- Tech leads/champions: need triage decisions, risk communication, and coaching skills.

### 6.1. 30–45 Minute Diagnostic Exercise (Example)

Give learners three synthetic artifacts:
1. A Semgrep finding on a line concatenating SQL strings.
2. A CodeQL trace from a request parameter to query execution with an existing guard.
3. A ZAP report showing HTTP 200 whose body is login HTML on a private API.

Prompt:
- State at least three facts directly present in each artifact.
- Write a clear **hypothesis** without calling it confirmed yet.
- Identify one safe verification check or missing piece of evidence.
- Point out where the root cause likely sits.
- Write one concluding sentence stating **confidence and limitations**.

Grade against a rubric rather than testing memorized CLI flags. Anyone unable to read a report should not immediately receive permission to suppress High findings.

## 7. Designing Training as a Learn–Practice–Verify–Teach Cycle

An effective learning loop covers:

1. **Explain (20%)** – explain SAST/DAST mechanics and one root-cause pattern.
2. **Observe (20%)** – inspect redacted source snippets, HTTP traces, and reports.
3. **Practice (30%)** – build safe reproducers, comparing shallow patches against root-cause fixes.
4. **Review (20%)** – learners present evidence while peers challenge assumptions.
5. **Retain (10%)** – write a checklist, rule, or regression test to embed into team habits.

Percentages are **workshop design guidelines**, not mandatory rules. Teams adjust to readiness and internal policies.

### 7.1. Avoid Relying Solely on Videos or Slides

Learners can memorize that `CWE-89` is SQL injection and still patch by "stripping single quotes" instead of using parameterized queries. Therefore, every module must require **actionable artifacts**: input→query flow analysis, a patch, negative/positive tests, reviewer rationale, and closure evidence.

## 8. Curriculum Mapped by Capability Rather Than Tool Names

| Core Capability | Semgrep | CodeQL | ZAP / API Regression | Practical Exercise |
|---|---|---|---|---|
| Spot injection | Source patterns/data flow | Interprocedural flow | Observe authorized responses | Convert to bound parameters |
| Object authorization | Raw repo/caller patterns | Call graphs/guard paths | A→A1 / A→B2 across roles | Shared policy invariant |
| Output encoding/XSS | Unsafe template sinks | Source→HTML sink flows | Response/browser behavior | Context-sensitive encoding |
| Auth/session | Unsafe token handling source | Config/flow clues | Identity health checks | Session loss mid-scan |
| Secrets | Hardcoded values/history context | Queries/rules per setup | Avoid extracting runtime secrets | Rotation + secret store |
| Scanner integrity | Skipped files/rules | Extraction/query packs | Auth/routes/stages | Zero findings ≠ clean |
| CI/CD quality gates | Scan output + provenance | Database/SARIF health | Scan status + coverage | Fail closed on UNKNOWN |

This table does not demand **every tool catch every bug**. SAST and DAST observe different surfaces; complex business flaws typically require **human-defined policy test oracles**.

## 9. Five Evidence Tiers for a Finding

For consistent training, require learners to distinguish evidence layers:

1. **Observation:** snippet, rule hit, request/response, scanner message.
2. **Applicability:** does the code/path run in the target artifact? What user/role conditions apply?
3. **Control failure:** is permission checking, validation, or encoding missing on that execution path?
4. **Impact:** what data/impact applies within test scope and business context?
5. **Reproducibility/remediation:** safe test reproduces it; patch and regression tests eliminate it.

Higher tiers cannot be assumed from lower ones. A `CodeQL trace` may show a risky path, yet an active auth guard along it could make it an FP. A `ZAP 200` proves nothing about BOLA if it came from a login page or public resource.

### 9.1. Template for Explaining a Finding

> "Scanner [name/version] recorded [observation] on [run + artifact + scope]. The hypothesis is [control failure] leading to [impact] when [preconditions]. Current evidence confirms [facts]; it does not yet confirm [gaps]. The next safe check is [oracle/test]. Root cause likely resides at [boundary/call sites], requiring [owner] review."

Developers must practice separating **facts vs. interpretation vs. uncertainty**; this sharpens triage and eliminates arguments based solely on severity badge colors.

## 10. Classroom Rule: Evidence Always Binds to Scope and Time

Before discussing an alert, learners fill out:

| Field | Question to Answer | Synthetic Example |
|---|---|---|
| `source_commit` | Which code revision? | `commit-demo-abc` |
| `image_digest` | Which binary/runtime? | `sha256:training-image-01` |
| `scanner_name/version` | Which tool? | `semgrep-demo`, `codeql-demo`, `zap-demo` |
| `config_digest` | Which ruleset/query packs/DAST policy? | `rules-training-v2` |
| `run_id` | Which execution? | `LAB-SEC-001` |
| `scope` | Which modules/files/routes/roles? | `orders-api / buyer-test` |
| `completion` | Did the tool finish or error? | `COMPLETE_VERIFIED` |
| `auth_evidence` | Did DAST match principal/tenant? | `buyer-a-test VALID` |
| `report_validity` | Are parser and report complete? | `VALID` |
| `test_data` | Which synthetic objects? | `A1/B2` |
| `limitations` | What wasn't tested? | `async export not tested` |

**Never log raw bearer tokens, session cookies, or customer records.** Test identifiers must use safe publishable labels, never pointing to real vault secrets.

## 11. Semgrep Session: From Rule Hit to Code Path Needing Review

Semgrep detects patterns in source code and supports flow modes depending on rule, config, and product. For developers, the crucial skill is not memorizing rule IDs, but understanding **what conditions the rule matched** and **what it cannot assert**.

An alert typically provides:
- Rule ID and severity.
- File path, line, snippet, or relevant code block.
- Message and metadata/CWE if defined.
- Scanner status, errors, and skipped files.
- Source commit and ruleset context.
- Sometimes a trace/flow, depending on rule and mode.

### 11.1. Training Scenario: String-Concatenated SQL Query

```java
// DEMO: this is an anti-pattern, do not use in production.
String sql = "SELECT id, owner_id FROM orders WHERE id = '" + id + "'";
return jdbcTemplate.queryForList(sql);
```

**Learner analysis:**

- Where does `id` originate? If from untrusted input, it is a source.
- `queryForList(sql)` executes SQL—it is a sink.
- The SQL string uses concatenation rather than bound parameters.
- Check path reachability, upstream escaping/parameterization, and DB privileges.
- Impact could include unauthorized data reads/writes depending on DB rights and input.
- You do not need to send dangerous payloads to a server to see an unsafe **SQL construction design**.

**Root-cause patch** using parameterized queries:

```java
// ILLUSTRATION: verify exact API signatures against your real project.
String sql = "SELECT id, owner_id FROM orders WHERE id = ?";
return jdbcTemplate.queryForList(sql, id);
```

Never replace with "quote stripping" or character-filtering regexes. Bound parameters separate SQL syntax from input values. If object authorization is also missing, **fixing SQL injection does not fix BOLA**; test owner/tenant rules separately.

### 11.2. Illustrative Rule and Its Limits

```yaml
# Illustrative SEMGREP rule for review, not validated with the tool.
rules:
  - id: training-review-string-concatenation-sql
    languages: [java]
    severity: WARNING
    message: "Review dynamic SQL: prefer bound parameters"
    patterns:
      - pattern: $SQL + $INPUT
      - pattern-inside: |
          class $C {
            ...
          }
```

This is a **heuristic pattern** that does not guarantee catching every SQL injection; it may miss exact code variants or fire on non-query strings. In real use, validate against exact versions/schemas, corpus samples, false positives, and false negatives on fixtures. **Never treat rule hits dropping to 0 as standalone proof that injection is gone.**

### 11.3. Semgrep Exercise — Three Questions

1. Which **syntax** did the rule match, versus which root cause?
2. Could renaming a helper or literal stop the rule from matching while leaving the risk intact?
3. Post-fix, what evidence proves inputs are bound and no other code paths concatenate SQL?

**Guidance:** inspect true data flows, check other query-builder/repository methods, unit-test with synthetic values, verify full file/rule scan completion, and conduct source review. SAST patterns have boundaries; never write "100% safe" from ruleset outputs alone.

## 12. CodeQL Session: Reading Traces and Checking Assumptions

CodeQL uses an extracted source database and queries to infer relationships and source flows. Findings can show paths from **source** to **sink** across multiple methods.

### 12.1. Synthetic Trace

```text
REQUEST:
  GET /api/orders/search?sort=<user-value>

SOURCE:
  OrdersController.search(sortParam)
       |
       v
  OrderSearchService.list(sortParam)
       |
       v
  SqlBuilder.append(" ORDER BY " + sortParam)
       |
       v
SINK:
  JdbcOperations.query(sql)

EXPECTED CONTROL:
  map sortParam to allowlisted column identifiers and safe direction
```

**Learning takeaway:** Not every part of an SQL statement can be bound as a value parameter. For column names or sort directions, enforce a **server-defined allowlist of permitted options** rather than concatenating client-supplied strings. Query builders and ORMs still require case-by-case review.

### 12.2. Answering a CodeQL Finding

1. **Source:** who controls the input? Public, authenticated user, trusted internal caller, or config?
2. **Path:** which methods does it traverse? Are there transformations or normalizations?
3. **Sink:** is the dangerous action SQL, command, path, template, redirect, or secret exposure?
4. **Guard:** is there validation, authorization, or encoding? Does it **genuinely govern the reported path**?
5. **Coverage:** did CodeQL build/extract all required modules and languages?
6. **Applicability:** does the code actually ship in the target artifact/environment?
7. **Verification:** which safe unit/integration test proves the hypothesis?
8. **Root cause:** does the flaw live in the caller, service, utility, or shared sink adapter?

Do not jump straight to "exploitable." If the trace shows a controlled source or no runtime path, the right conclusion may be **inconclusive or not applicable with evidence**.

### 12.3. Reasons CodeQL Stops Alerting Without the Root Cause Being Fixed

- Database extraction omitted a module.
- Query suite or pack version changed.
- New source file fell outside build capture.
- Code path moved to an unmodeled dynamic dispatch framework.
- Renaming a helper broke query source/sink modeling.
- Queries ran, yet report/SARIF parsing failed.
- Finding ID shifted even though the weakness remained.
- Stale report pinned to the wrong commit.

**Closure conditions:** not merely "query went silent," but root-cause invariant, code review, and regression evidence on the exact artifact.

## 13. ZAP Session: One HTTP Response Is Not the Whole Truth

DAST observes the running application. Reading a ZAP report, developers must check:
- Target host/environment and scan context.
- Request method, URL/route template, and redacted headers.
- Response status, content type, length, and body/schema/signatures.
- Alert confidence/risk and evidence.
- Whether a valid login/authentication flow succeeded.
- Whether the crawler merely `DISCOVERED` vs whether the scanner truly `TESTED` the method/role.
- Which passive and active stages ran per policy.
- Errors, timeouts, constraints, and report completeness.

### 13.1. Case: HTTP 200 Yet the Scanner Stayed on the Login Page

```text
GET /api/orders/A1 HTTP/1.1
Host: staging.synthetic.example
Cookie: [REDACTED]

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html><title>Sign in</title>...</html>
```

If a parser looks only at 200 and marks "authenticated access success," the dashboard turns **fake green**. This is not evidence that the private endpoint was tested.

**Fixing the measurement:** use a health check like `GET /api/me` (if available) or a service-owner-approved identity oracle verifying principal, role, tenant, and a **positive own-object operation**. Verify session continuity before, during, and after the DAST scan per policy.

### 13.2. Case: 403 Can Mean Right or Wrong

| Request in Synthetic Test | Expected | Observed | How to Read It |
| --- | --- | --- | --- |
| Buyer A→A1 | Allow | 200 with A1 data | Positive control passes |
| Buyer A→B2 | Deny | 403 | Negative test likely passes |
| Buyer A→A1 | Allow | 403 | Deny-all/CSRF/session bug; test invalid |
| Buyer A→B2 | Deny | 200 JSON B2 | BOLA signal requiring triage |
| Buyer A→A1 | Allow | 302 login | Auth coverage gap |
| Buyer A→A1 | Allow | 429 | Throttling/coverage gap, not policy deny |

Distinguish **login validity**, **authorization decision**, and **handler reachability**. ZAP alerts never replace business-ownership oracles.

### 13.3. 15-Minute Practice Exercise

Learners receive synthetic logs: A→A1=200 JSON, A→B2=403, B→B2=200 JSON, while the ZAP report has 0 alerts. Prompt:
- On which paths do we have **evidence of negative authorization**?
- What status must untested paths (export, GraphQL, history) receive?
- What can we still not claim about XSS or SQL injection from the BOLA test alone?
- Must we retest after changing feature flags or routes?

**Answer:** authorization checks passed on tested paths; untested paths remain gaps; other weakness classes cannot be declared absent.

## 14. Triage Workshop: Separating Facts, Hypotheses, and Conclusions

Groups of 3–4 take three synthetic reports and rotate roles:
- Developer presents source/runtime evidence.
- QA defines positive/negative controls.
- Security champion challenges hypotheses and limits.
- Reviewer issues a conditional verdict.

### 14.1. Mandatory Worksheet

| Field | Question | Sample Entry |
| --- | --- | --- |
| Finding reference | Which alert? Tool/run? | `SEM-123 / LAB-01` |
| Observed facts | What hard data exists? | Source concatenates input into SQL |
| Hypothesis | Which control may be missing? | Missing bound parameters |
| Preconditions | What input/role/state is needed? | Search endpoint for buyers |
| Scope/provenance | Exact commit/image/rules? | Yes/no/unknown |
| Safe validation | How to test without side effects? | Unit test with fake DB |
| Triage status | TP/FP/NA/INCONCLUSIVE? | `UNDER_REVIEW` |
| Root cause | Which boundary failed? | Shared SQL builder |
| Fix | Chosen remediation? | Bound parameters + allowlist |
| Regression | What to verify post-fix? | Own/cross-tenant, sort fields |
| Limitations | What went untested? | Legacy reporting worker |
| Reviewer | Who confirms? | Champion/AppSec per policy |

**Never enter "impact: critical" solely because tool severity=High.** True risk rests on exposure, reachability, data, business context, and controls. Severity is a prioritization signal, not an automatic verdict.

### 14.2. Two Mandatory Challenge Questions

- If the patch only prevents the scanner from matching, **does the root cause survive on another entrypoint**?
- If a negative test passes while the positive control fails, **is the test valid**?

Learners must answer with **re-verifiable evidence**, not hand-waving.

## 15. Process for Verifying False Positives Without Rushing to Close

False positive does not mean "developer hasn't seen an exploit yet" or "hard to reproduce." Sample process:

1. Record verbatim finding, scanner version, rule, source path, and report/trace.
2. Confirm the tool scanned the right code/target.
3. Read the rule's semantics and hypothesis.
4. Verify input/actor control and reachability.
5. Check actual guards, sanitizers, or parameterization along source→sink.
6. Write a safe minimal reproducer or model test using synthetic data.
7. Document counter-evidence refuting the scanner's hypothesis.
8. Obtain independent reviewer confirmation if required by policy.
9. Record `FALSE_POSITIVE` with rationale, owner, and evidence links.
10. If suppressing, use the narrowest scope with an expiry/review schedule.

### 15.1. Distinguishing Examples

**Case A – Justified FP:** A pattern rule sees input concatenated into an SQL-like string, yet the string is only used to construct an escaped log filename and never reaches an SQL executor; code review and tests confirm no SQL sink exists.

**Case B – Insufficient Evidence:** A CodeQL trace shows a real source/sink, the developer tries one benign value, sees no error, and closes it as FP. A single non-crashing request never disproves an entire vulnerability class.

**Case C – Scan Coverage Gap:** ZAP alerts vanish because an access token expired; this is neither FP nor FIXED. Retest with valid authentication.

**Case D – Not Applicable:** Finding resides in unbuilt/undeployed sample code; trusted build manifests prove that code is absent from the evaluated artifact. Conclusion is scoped; if deployed later, re-review is required.

## 16. "Root-Cause Remediation" Is a Software Design Skill

A proper patch does not have to be longer than a shallow one. It fixes the **condition allowing the flaw to recur**, rather than tweaking one test's output.

| Weakness | Common Shallow Patch | Recommended Root-Cause Repair |
| --- | --- | --- |
| SQL injection | Strip a few input characters | Bound parameters; allowlist identifiers |
| BOLA/IDOR | Check ID in one controller | Service/data-scoped policy across all callers |
| Reflected XSS | Strip `<` on one field | Context-sensitive output encoding & safe templating |
| SSRF | Blocklist one domain string | Destination allowlists + DNS/IP validation + network egress |
| Hardcoded secret | Move secret to another source file | Rotate/revoke + secret manager + least privilege |
| Exposed debug endpoint | Rename URL/path | Disable/lock down debug access across all environments |
| Weak auth session | Raise scanner timeouts | Fix session/token/CSRF flow & validate identity |
| Vulnerable dependency | Suppress SCA/CodeQL alert | Update/mitigate per applicability/reachability & test regressions |
| CI report integrity | Emit `[]` when file missing | Block on invalid/missing reports; provenance checks |
| Permissive CORS | Add client-side check | Configure CORS per origin policy; separate server authz |

Suggestions never replace case-specific threat modeling. SSRF, for instance, is nuanced: a hostname allowlist alone fails without handling DNS rebinding, redirects, private IP routes, and egress restrictions. Learners must know **pattern-fix limits**.

### 16.1. Checking Root Causes Across Three Dimensions

- **Breadth:** were all affected entrypoints and call sites inspected?
- **Depth:** is the invariant enforced at the trust/data boundary rather than just UI/controller?
- **Persistence:** do regressions and policies prevent the flaw from returning as code evolves?

A sound patch covers all three dimensions, rather than merely making the alert vanish.

## 17. End-to-End Case Study: BOLA in the Orders API

Suppose `OrderService.loadById(orderId)` returns any order without checking buyer or tenant. A developer adds a guard in `GET /orders/{id}` so REST GET scans clean; `/orders/{id}/export` and GraphQL still call the raw service.

### 17.1. Current-State Diagram

```mermaid
flowchart TD
    A["Buyer A"] --> B["GET /orders/B2"]
    B --> C["Controller GET owner guard"]
    C --> D["403: alert disappears"]
    A --> E["GET /orders/B2/export"]
    E --> F["OrderService.loadById(id)"]
    A --> G["GraphQL order(id:B2)"]
    G --> F
    F --> H["Repository findById without tenant/owner"]
    H --> I["B2 may be exposed"]
    D --> J["Wrong conclusion: root cause fixed"]
```

### 17.2. Learner Tasks

1. Write a **root-cause statement** as a testable invariant.
2. List REST GET, export, GraphQL, and history/async workers as entrypoints to inspect.
3. Propose a scoped query/authorized service accepting **actor from trusted context**, never from client queries/headers.
4. Write positives A→A1 and B→B2, plus negatives A→B2 and B→A1.
5. Add same-tenant other-owner tests if multiple buyers share a tenant.
6. Specify that support/admin policies do not default to buyer rules.
7. Give an example where deny-all causes a negative test to false-pass.
8. Select fitting regression tests and authenticated DAST checks.
9. Define criteria for `VERIFIED_REMEDIATED`.

### 17.3. Illustrative Fix Direction

```java
// PSEUDOCODE: not production source code.
Order readForBuyer(UUID id, Actor actor) {
    requireAuthenticatedBuyer(actor);
    return repository
        .findByIdAndTenantIdAndOwnerId(
            id, actor.tenantId(), actor.userId()
        )
        .orElseThrow(OrderNotFoundException::new);
}
```

Next, GET, export, GraphQL, and other consumers adopt this policy or an equivalent abstraction, backed by tests proving no call site bypasses it. Support/admin and async worker policies must be designed separately. Never assume `orElseThrow(NotFound)` guarantees non-disclosure if another layer leaks data in responses or logs.

## 18. Case Study: XXE/SSRF "URL Blocked" While Parser Remains Misconfigured

A service parses partner XML. A rule warns the XML parser could process external entities. The developer adds a check that "input does not contain `http`," silencing the pattern alert.

**The root cause likely persists** if the XML parser still allows external entity resolution or external resource access via other schemes/mechanisms. Proper remediation includes:
- Configure the parser safely per library/version, disabling external entities and DTDs when unnecessary.
- Never substitute string matching on XML inputs for safe parser configuration.
- Restrict network egress and resource budgets.
- Write synthetic tests ensuring the parser never resolves external resources in an isolated lab.
- If business rules require DTDs, design an explicit, owned allowlist resolution policy rather than enabling full resolution.

In class, never ask learners to send payloads querying cloud metadata services. **Safe fixtures** and mock/isolated parser tests suffice to evaluate decision-making.

### 18.1. Comparing "Rule Silent" vs. "Control Enforced"

- Rule silent: the scanner currently emits no alert on the code.
- Control enforced: runtime parser behavior per version/config is verified not to act outside policy.
- Verified remediation: source/config review, test oracle, and exact artifact match.

## 19. Case Study: Hardcoded Secret "Hidden" Without Revocation

An API key alert fires in a repository. The developer moves the key into an environment variable and deletes the literal from the file. Semgrep or secret scanning clears.

What training must emphasize:
1. A secret that appeared in source history, build artifacts, or logs may still be compromised.
2. **Rotating/revoking** the old key is mandatory remediation, not merely deleting the line.
3. Place secrets in a secret manager or CI protected secret store with least privilege.
4. Check against exposure via build args, logs, crash dumps, and generated configs.
5. Confirm the app works with the new key and the old key is rejected, under owner permission.
6. Record retention/remediation evidence without storing the secret value.
7. Repository history cleanup may be warranted per policy, though never rewrite history casually in ways that break audits.

**Root cause statement:** credential lifecycle and secret distribution lacked proper controls. Patching "literal → env var" addresses only part of the problem.

## 20. 30–60–90-Day Roadmap: From Enabling Scanners to Capable Teams

This roadmap is a **reference plan**, not a promise every organization hits identical milestones on the same clock. Teams lacking security CI may need longer phases; teams with security champions can accelerate.

| Phase | Focus | Technical Actions | Capabilities to Demonstrate | Promotion Criteria |
|---|---|---|---|---|
| **Days 1–15** | Assess, define | Inventory repos/services, risk tiers, scanner baselines, test accounts | Read reports and provenance | Prove scanners check exact intended scope |
| **Days 16–30** | Foundations & triage | Semgrep/CodeQL/ZAP examples, FP labs, owners | L1 on three simulated cases | Complete triage worksheets, no hasty closures |
| **Days 31–45** | Root-cause practice | SQLi/BOLA/session cases, pair-fixing, test oracles | L2 on one weakness class | Patches + positive/negative regressions |
| **Days 46–60** | Apply in PR/CI | Attach triage records, verify scan integrity, coach reviews | Handle common issues independently | Zero required missing scans passing falsely |
| **Days 61–75** | Expand services & roles | Multi-entrypoint retests, CodeQL build coverage, authenticated ZAP routes | L2 across authorized real service scope | Evidence reviews meet standards |
| **Days 76–90** | Operate & cross-train | Champion office hours, dashboards, RCA retros | L3 support available, habits sustained | Track remediation quality, refine SOPs |

**Never set "enable ZAP active scan on production" as a phase exit criterion.** The goal is a proven workflow on authorized staging within approved scope/rate budgets.

### 20.1. Pilots Should Be Small Yet Representative

Choose a service that:
- Has clear owners and architecture.
- Deploys to staging with synthetic data.
- Has at least one authenticated flow and one public route.
- Has modifiable regression tests.
- Offers several real finding classes for triage practice (or safe synthetic fixtures).
- Excludes live transactions/payments from active DAST scope.
- Has basic pipelines/tracing to confirm scanner reachability.

Do not pick the most sensitive, operationally fragile system as the first scanner testbed. Equally, do not pick a toy demo lacking multiple entrypoints, auth, and ownership, which fails to represent real root-cause challenges.

## 21. Sample Eight-Week Training Schedule for Development Teams

An intensive curriculum can run **8 core sessions** (90–120 min each) plus 1–2 hours of team assignments. Durations are suggestions, not SLAs.

| Week | Topic | Mandatory Exercise | Learner Submission |
| --- | --- | --- | --- |
| 1 | SAST/DAST + threat/trust boundaries | Map `orders-api` data flows | Sources, sinks, guards diagram |
| 2 | Reading Semgrep findings | SQL concatenation and an FP | Finding facts + patch + tests |
| 3 | Reading CodeQL traces | Source→sink / missing module | Trace + applicability/coverage |
| 4 | Reading ZAP + sessions | 200 Login HTML, A→B2 / negative oracle | Auth/coverage worksheet |
| 5 | RCA & root-cause fixes | Local guard vs shared authorized service | Root-cause statement + code proposal |
| 6 | Regression & retesting | Actor×object×entrypoint matrix | Test plan + expected outcomes |
| 7 | CI/CD gates & policies | Scanner timeout, invalid report, false-clean | Gate decision + reasons |
| 8 | Capstone + peer review | Full case from finding to closure | Evidence bundle + rubric score |

Between sessions, schedule:
- 30-minute **security champion office hours** reviewing redacted real findings.
- 15-minute **root-cause insight spotlights** in team syncs.
- 1–2 pair reviews on risky PRs or simulations.
- Competency sign-off via **observable actions**, not multiple-choice quizzes alone.

### 21.1. Running Mixed-Experience Cohorts

- Pair L0/L1 learners with L2/L3 peers in labs, requiring newcomers to state observed facts before experts explain.
- Prevent experts from hogging the keyboard; use 3–5 minute *teach-back* rounds.
- Encourage saying "insufficient evidence" instead of guessing.
- Grade logic and boundary awareness over completion speed.
- Turn shared weak spots into next week's checklists/rules.

## 22. Standard Triage Session: 30 Minutes per Finding

A structured triage session can follow:

| Minutes | Activity | Output |
|---|---|---|
| 0–5 | Bind finding to run/artifact/policy/scope | Provenance check |
| 5–10 | Developer walks through source/HTTP observations | Facts and hypotheses |
| 10–15 | QA/champion probes preconditions + safe oracles | Validation plan |
| 15–20 | Inspect call sites, boundaries, root-cause candidates | Causal graph |
| 20–25 | Propose patch and test coverage | Fix strategy |
| 25–30 | Finalize status, owner, deadline/evidence | Decision record |

If classification requires a fresh build, product policy, or runtime check, **stop at INCONCLUSIVE and assign the next evidence owner**. Never burn two hours speculating toward an unfounded FP.

### 22.1. Sample Review Dialogue

Developer:
> "Semgrep flagged SQL string concatenation in `OrderSearchService`. I traced `sortParam` from the request, though I don't know yet if an upstream allowlist exists. Root cause likely sits in the SQL builder. I propose tracing all builder call sites, writing a test with a synthetic sort value, and migrating to server-side mapping."

Champion:
> "Good. Check the CodeQL flow too and verify which modules extracted. Testing doesn't need dangerous payloads—just prove user input isn't injected directly as an SQL identifier. Post-fix, regressions must verify valid sort values still work."

Reviewer:
> "Current status is UNDER_REVIEW, not FP. Owner to confirm policy and submit patch/tests before closing."

This is an **illustrative training dialogue**, not a real transcript.

## 23. Capstone: From Three Scanner Artifacts to One Root-Cause Record

Learners receive a **synthetic evidence bundle**:
- Semgrep: one warning on raw `findById(id)` in a controller.
- CodeQL: trace across multiple call sites through `OrderService.loadById(id)`.
- ZAP: 0 alerts on GET post-patch, yet authenticated coverage for export/GraphQL is missing.
- Synthetic ownership policy: buyer A reads only A1, buyer B reads only B2.
- Source diff: guard added in GET controller; service untouched.
- CI log: CodeQL database omitted the export module in one run.

**No live requests required.** Learners must produce:
1. Lists of facts vs. hypotheses vs. missing facts.
2. A falsifiable root-cause statement.
3. Table of all entrypoints/call sites.
4. A buyer/tenant/object regression matrix.
5. A shared service/repository fix strategy.
6. A list of scan execution/provenance gaps.
7. Root-cause status decision (`FIXED_UNVERIFIED` or `OPEN`).
8. Retest criteria to reach `VERIFIED_REMEDIATED`.
9. A concise PR comment that will not mislead the release owner.
10. One preventive improvement: source rule, architecture test, or review checklist.

### 23.1. 100-Point Capstone Rubric

| Criterion | Max Points | Passing Behavior |
| --- | ---: | --- |
| Reading evidence & provenance | 15 | Cites scanner scope, commit/image, report validity |
| Accurate root-cause identification | 20 | Looks beyond the GET controller |
| Safe validation + test oracle | 15 | Clear actor/object/tenant positives/negatives |
| Patch at right boundary | 20 | Service/query policy, unbypassable by callers |
| Regression breadth/depth | 15 | Covers export, GraphQL, history, async paths |
| Triage & risk communication | 10 | Conclusion states limitations and owner |
| Safety & privacy | 5 | Zero secrets/PII leaked, no out-of-scope active tests |

**Suggested passing bar:** 80/100 for L2 on this case, with mandatory **zero safety failures** and **zero un-evidenced FP/FIXED closures**. Scoring 95 technically while pasting production credentials fails—requiring retraining on safety rules.

### 23.2. Distinguishing "Looks Right" from "Substantive" Responses

- "Added an if/else" is insufficient.
- "Scanner came back clean" is insufficient.
- "Wrote a unit test" is insufficient if it tests only one controller.
- "Hard to exploit because UUIDs are random" does not replace authorization.
- "Renamed URL to v2" does not fix the shared service.
- "Ran an e2e test with an admin account" does not verify buyer object policy.
- "Have a report, though image digest differs" does not prove the patch.
- "Missing evidence, so recorded INCONCLUSIVE" **is the right answer** when evidence is genuinely absent.

## 24. Training via Pull Requests: Concise Security Review Checklist

A PR patching a finding should list:
- **Finding/root cause ID** so reviewers trace history.
- **Root-cause statement** describing the control failure.
- **Threat/impact assumptions** and data flow.
- **Patch summary** targeting the right boundary, not just renaming signatures/routes.
- **Tests** covering positive/negative cases and other roles/tenants where relevant.
- **Scanner result links** with run/commit/config and scan completeness.
- **Remaining gaps** across affected entrypoints.
- **Reviewer ownership** for security and functional correctness.
- **Rollback/feature flag considerations** if applicable.

### 24.1. Sample PR Description

```markdown
## Vulnerability Evidence
- Root cause: RC-ORD-001
- Scanner evidence: SEM-001 / CQL-002 / ZAP-run-003
- Source commit: demo-fix-commit
- Scope/rules version: approved-training-v2

## Root Cause and Remediation
- Before: OrderService.loadById did not accept actor/tenant.
- After: scoped read via AuthorizedOrderService for buyer-read.
- Not limited to GET controller: export/GraphQL also updated.

## Verification Tests
- Positive: buyer A reads A1 successfully.
- Negative: buyer A cannot read B2, buyer B cannot read A1.
- Entrypoints: REST GET, export, GraphQL, history.
- Report/code review: awaiting reviewer confirmation.

## Limitations
- Async export worker not yet retested; status remains FIXED_UNVERIFIED.
- 0-alert report is not cited as final proof.
```

This is a **template**. Real PRs must exclude sample tokens, PII, and raw HTTP dumps. Never fake `reviewer approved` prior to review.

## 25. Sample Finding Record and Cross-Team Handoff Workflow

Use a structure that links across scanner IDs and remediation cycles:

```yaml
# Internal training record, NOT vendor-native YAML.
finding:
  finding_id: "TRIAGE-ORD-017"
  root_cause_id: "RC-ORD-001"
  service: "synthetic-orders-api"
  weakness: "object authorization inconsistency"

  observed:
    scanner: "ZAP + authorized API regression"
    run_id: "LAB-ZAP-003"
    operation: "GET /api/orders/{id}"
    expected: "cross-tenant deny"
    actual: "synthetic other-order data visible"
    evidence_ref: "redacted-lab-artifact"

  applicability:
    commit: "source-demo-v1"
    image_digest: "sha256:synthetic-v1"
    user_role: "buyer-test"
    tenant_fixture: "tenant-a"
    auth_health: "VALID"
    required_scope_complete: false

  triage:
    state: "CONFIRMED"
    confidence: "reviewed"
    impact: "synthetic-order-privacy"
    owner: "orders-team"
    reviewer: "security-champion"
    limitations: ["export-and-graphql-not-yet-tested"]

  remediation:
    candidate_fix_commit: "fix-order-authz-v2"
    proposed_root_cause_fix: "shared-actor-tenant-policy"
    regression_status: "PENDING"
    closure_status: "FIXED_UNVERIFIED"

  required_before_closure:
    - "source-boundary-review"
    - "full-affected-path-inventory"
    - "own-and-other-object-tests"
    - "right-image-digest"
    - "complete-reports-and-scan-auth"
    - "approved-reviewer-signoff"
```

**This is synthetic data**; no scanners executed. Teams can implement an equivalent schema inside existing issue trackers or PR templates—no new tool is needed if the current workflow preserves evidence and states.

### 25.1. Separating "Code-Fix Owner" from "Risk-Decision Owner"

Developers supply patches and tests, while `ACCEPTED_RISK` may require product/security/risk owners per governance. Letting the same person write vulnerable code, close the finding as FP, and accept the risk without audit invites conflicts of interest.

## 26. Addressing Reluctant Learners: A Blameless Reporting Policy

To encourage thorough triage, reduce social penalties for saying "I don't know":
- Never evaluate individual performance via raw alert counts.
- Never publicly shame individuals over scanner findings.
- Let developers call AppSec for help reading complex data flows.
- Isolate learning environments from production and never require out-of-scope exploitation.
- Reward stating assumptions, uncertainties, and limitations.
- Praise spotting surviving root causes even when scanners report clean.
- Treat well-evidenced false positives as **good analysis**, not "ignoring security."
- Treat reviewers catching incomplete scans as **gate quality**, not delivery obstruction.
- Focus on fixing designs/processes rather than blaming whoever wrote the line.

### 26.1. Structured Feedback

Helpful comments have three parts:
1. **Evidence:** "Trace shows user-provided ID reaching an unscoped repository lookup."
2. **Risk hypothesis:** "May expose other buyers' orders if this call site lacks an actor check."
3. **Next action:** "Test positive/negative ownership fixtures on export/GraphQL, then move the guard into the shared service."

Avoid comments like "Security bad, please fix"—they give developers no clue which control needs repair.

## 27. Role- and Workspace-Specific Training

### 27.1. Backend Developers

Priorities:
- SQLi/command injection via source→sink analysis.
- BOLA/BFLA and service/repository-layer authorization.
- Spring Security contexts and method/object policies.
- Async workers, shared utilities, caches.
- Unit/integration tests for side effects and denials.
- Diagnosing CodeQL extraction/build issues.

**Deliverable:** a PR with a root-cause statement + patch + multi-entrypoint tests.

### 27.2. Frontend/Mobile Developers

Priorities:
- Why client validation never replaces server validation.
- Context-aware output encoding (HTML/JS/URL) and DOM sinks.
- Auth/session/cookie/CSRF, and CORS vs. authorization.
- Why UI permission flags do not prove backend authz.
- Redacting API request evidence.
- Building positive/negative E2E cases without generating real transactions.

**Deliverable:** a flow diagram marking trust boundaries plus a role/tenant regression scenario.

### 27.3. QA/SDET

Priorities:
- Synthetic fixtures and data ownership.
- Positive/negative tests and property-based security invariants.
- DAST authentication health checks and API method coverage.
- Never judging passes by HTTP status codes alone.
- Report integrity, timeouts, and fail-closed behavior.
- Test reproducibility and cleanup.

**Deliverable:** an actor×object×entrypoint regression matrix and evidence report.

### 27.4. Platform/CI Engineers

Priorities:
- Scanner job orchestration and permissions.
- Build/source/image provenance.
- Semgrep skips/errors, CodeQL extraction/query stages, ZAP auth/stages.
- Report validation, SARIF/JSON adapters, deduplication.
- CI gates built strictly on trusted evidence.
- Retry budgets, scanner stop/cleanup, egress restrictions.

**Deliverable:** an `SCAN_INCOMPLETE` runbook and an SLI table whose denominator comes from scheduled obligations.

### 27.5. Security Champions/AppSec

Priorities:
- Causal triage and reviewer calibration.
- Exploit preconditions, impact, priority, and CVSS context.
- FP/NA/duplicate/accepted-risk distinctions.
- Safe reproduction techniques.
- Root-cause prevention patterns.
- Coaching/cohort metrics and playbook maintenance.

**Deliverable:** review session logs documenting per-finding decisions, evidence, and lessons learned.

## 28. Turning Workshop Outputs into Long-Term Team Practices

After each workshop, don't just archive the slides:
- Create or update **PR templates** with root-cause fields.
- Add **test fixtures** for recurring flaw classes.
- Update **secure coding guides** and architectural constraints.
- Adjust **scanner rules/queries/configs** only after understanding FPs/coverage.
- Maintain owner-approved **DAST auth/route inventories**.
- Upgrade **CI gates** to report unknown/partial instead of 0 findings.
- Run **office hours** and rotate security champions.
- Hold **RCA retros** whenever bugs slip past scanners.
- Add a mandatory triage lab to **new-hire onboarding**.
- Re-check quarterly that playbooks still match app/scanner versions.

### 28.1. An Improvement Loop

```mermaid
flowchart LR
    A["Finding in PR/staging"] --> B["Developer triage"]
    B --> C["Root-cause review"]
    C --> D["Patch + regression"]
    D --> E["Full evidence retest"]
    E --> F["Review closure"]
    F --> G["Update checklist/rules/lab"]
    G --> H["Onboard + coach team"]
    H --> A
```

## 29. Evaluating Training Effectiveness: Measure Capability, Not Dashboard Colors

Metrics should span three layers:

**Learner Capability**
- % learners reaching L1/L2 on the rubric.
- Quality of root-cause statements.
- % labs including full positive/negative controls.
- % learners accurately identifying a coverage gap.
- Quality of peer reviews and teach-backs.
- Ability to articulate tool limitations independently.

**Remediation Operations**
- Time from finding to evidence-backed triage.
- % confirmed root causes with remediation owners.
- % patches with regression tests across affected paths.
- % `FIXED_UNVERIFIED` cases lingering past policy limits.
- Reopened finding rate and recurrence causes.
- Quality of risk acceptance and suppression reviews.

**Scanner/Gate Reliability**
- Required scan obligations completed on schedule.
- CodeQL source coverage and Semgrep skipped files.
- ZAP authenticated operation coverage.
- Report parse/target mismatches, timeouts/retries.
- Missing/unknown events.
- % releases scanned against the exact artifact.

### 29.1. Ratios and Denominators Must Be Explicit

Examples:

\[
\mathrm{EvidenceCompleteTriageRate}
=\frac{\#\{\text{findings triaged with required evidence}\}}
{\#\{\text{eligible findings triaged}\}}\times 100\%.
\]

\[
\mathrm{VerifiedRemediationRate}
=\frac{\#\{\text{confirmed root causes verified remediated}\}}
{\#\{\text{confirmed root causes due for remediation}\}}\times100\%.
\]

\[
\mathrm{RegressionCoverageRate}
=\frac{\#\{\text{required actor-object-entrypoint cases tested}\}}
{\#\{\text{required cases in approved test plan}\}}\times100\%.
\]

When a denominator is 0, display **N/A** rather than defaulting to 100%. Separate `accepted risk`, `false positive`, `duplicate`, `not applicable`, and `retest incomplete` into distinct buckets so remediation rates are never inflated.

### 29.2. Misleading Measurement Example

Team A closes 100 alerts in a week via rule suppressions; Team B closes 10 root causes with patches + full tests. Measuring raw closed alerts crowns Team A the "winner" even though Team B achieved real risk reduction.

Similarly, "100% scanner success" based on exit code 0 can hide login-only DAST or CodeQL databases missing source. **Metrics require provenance and coverage evidence.**

## 30. Offline Lab: Remediation Evidence Verification Model

This is a **learner exercise**, not a scanner or a production release gate. A Python function accepts pre-built synthetic evidence records and classifies them. Learning goals:

- A proposed patch **is not automatically a verified patch**.
- Incomplete coverage, wrong artifacts, or lost logins cannot close a finding.
- A vanished alert must never drive the decision.
- An observation proving the weakness persists must stay open even if the scanner errored.
- A patch with complete test data awaiting reviewer approval remains unclosed.
- Every missing-evidence reason is listed rather than hiding behind one headline status.

### 30.1. Synthetic Dataset

Service `orders-api` has four mandatory entrypoints:
- `REST_GET`
- `REST_EXPORT`
- `GRAPHQL`
- `HISTORY`

In the lab, `buyer-a` may read only `A1` and `buyer-b` only `B2`; all tests use **synthetic data**. `auth_valid` is assumed from a valid oracle; in production systems it must be computed from trusted identity/positive controls, never self-declared by a PR.

### 30.2. Complete Sample Code

Save the following as `training_remediation.py` inside a separate lab folder **if learners wish to run it**:

```python
# training_remediation.py
# Python >= 3.10, standard library only.
# Pure functions, no scanner, network, filesystem or production APIs.
from dataclasses import dataclass, replace


REQUIRED_PATHS = frozenset({
    "REST_GET",
    "REST_EXPORT",
    "GRAPHQL",
    "HISTORY",
})


@dataclass(frozen=True)
class Evidence:
    root_cause_id: str
    run_id: str
    expected_artifact: str
    observed_artifact: str
    scanner_completed: bool
    report_valid: bool
    required_paths: frozenset[str]
    tested_paths: frozenset[str]
    auth_required: bool
    auth_valid: bool
    positive_oracle_passed: bool
    negative_oracle_passed: bool
    root_cause_fixed: bool
    root_cause_still_observed: bool
    reviewer_approved: bool
    alert_disappeared: bool


@dataclass(frozen=True)
class Decision:
    status: str
    reasons: tuple[str, ...]


def example(**changes) -> Evidence:
    """A fully reviewed synthetic baseline; override one field for faults."""
    base = Evidence(
        root_cause_id="RC-ORD-001",
        run_id="TRAINING-RUN-001",
        expected_artifact="sha256:demo-image-A",
        observed_artifact="sha256:demo-image-A",
        scanner_completed=True,
        report_valid=True,
        required_paths=REQUIRED_PATHS,
        tested_paths=REQUIRED_PATHS,
        auth_required=True,
        auth_valid=True,
        positive_oracle_passed=True,
        negative_oracle_passed=True,
        root_cause_fixed=True,
        root_cause_still_observed=False,
        reviewer_approved=True,
        alert_disappeared=True,
    )
    return replace(base, **changes)


def decide(e: Evidence) -> Decision:
    """Fail closed when evidence of a required control is missing."""
    reasons: list[str] = []

    if not e.root_cause_id.strip() or not e.run_id.strip():
        reasons.append("INVALID_ID")

    if (
        not e.expected_artifact
        or not e.observed_artifact
        or e.expected_artifact != e.observed_artifact
    ):
        reasons.append("TARGET_MISMATCH")

    if e.scanner_completed is not True:
        reasons.append("SCAN_INCOMPLETE")

    if e.report_valid is not True:
        reasons.append("REPORT_INVALID")

    if (
        not e.required_paths
        or not e.required_paths.issubset(e.tested_paths)
    ):
        reasons.append("COVERAGE_GAP")

    if e.auth_required and e.auth_valid is not True:
        reasons.append("AUTH_GAP")

    if e.positive_oracle_passed is not True:
        reasons.append("POSITIVE_ORACLE_FAILED")

    if e.negative_oracle_passed is not True:
        reasons.append("NEGATIVE_ORACLE_FAILED")

    if e.root_cause_still_observed:
        reasons.append("ROOT_CAUSE_STILL_PRESENT")

    if e.root_cause_fixed is not True:
        reasons.append("FIX_NOT_PRESENT")

    if e.reviewer_approved is not True:
        reasons.append("REVIEW_PENDING")

    # IMPORTANT: e.alert_disappeared is intentionally not used.
    if "ROOT_CAUSE_STILL_PRESENT" in reasons:
        status = "OPEN_ROOT_CAUSE"
    elif "INVALID_ID" in reasons:
        status = "INVALID_EVIDENCE"
    elif any(code in reasons for code in (
        "TARGET_MISMATCH",
        "SCAN_INCOMPLETE",
        "REPORT_INVALID",
        "COVERAGE_GAP",
        "AUTH_GAP",
        "POSITIVE_ORACLE_FAILED",
        "NEGATIVE_ORACLE_FAILED",
    )):
        status = "RETEST_INCOMPLETE"
    elif "FIX_NOT_PRESENT" in reasons:
        status = "OPEN_NEEDS_FIX"
    elif "REVIEW_PENDING" in reasons:
        status = "FIXED_UNVERIFIED"
    else:
        status = "VERIFIED_REMEDIATED"

    return Decision(status, tuple(reasons))
```

### 30.3. Interpreting Statuses from the Model

| Input Condition | Expected Result | Meaning |
| --- | --- | --- |
| Complete baseline evidence | `VERIFIED_REMEDIATED` | Can close per lab policy |
| Alert 0, root cause still observed | `OPEN_ROOT_CAUSE` | Scanner silence never hides flaws |
| Scanner timeout, alert 0 | `RETEST_INCOMPLETE` | Needs a fresh valid scan |
| Only GET tested | `RETEST_INCOMPLETE` | Export/GraphQL/history incomplete |
| Auth expired | `RETEST_INCOMPLETE` | DAST test lacks validity |
| Wrong image digest | `RETEST_INCOMPLETE` | Retest ran on wrong build |
| Positive control failed | `RETEST_INCOMPLETE` | Deny-all may cause "fake pass" |
| Patch absent | `OPEN_NEEDS_FIX` | Unremediated |
| Reviewer not approved | `FIXED_UNVERIFIED` | Needs review |
| Still observed + broken parser | `OPEN_ROOT_CAUSE` plus parser reason | Preserves both issues |

**Note:** the model proves only *decision logic given supplied booleans*. It does not guarantee booleans came from trusted scanners or harnesses. Real CI usage requires provenance verification, schema validation, scanner adapters, owner approvals, and dedicated policies.

## 31. Offline Lab: Unit Tests for Tricky Classifications

Save as `test_training_remediation.py` next to the file above **for self-practice**:

```python
# test_training_remediation.py
import unittest

from training_remediation import (
    REQUIRED_PATHS, example, decide,
)


class TrainingDecisionTests(unittest.TestCase):
    def test_01_complete_evidence_can_close(self):
        self.assertEqual(
            decide(example()).status,
            "VERIFIED_REMEDIATED",
        )

    def test_02_alert_zero_does_not_hide_root_cause(self):
        result = decide(example(
            alert_disappeared=True,
            root_cause_still_observed=True,
        ))
        self.assertEqual(result.status, "OPEN_ROOT_CAUSE")
        self.assertIn("ROOT_CAUSE_STILL_PRESENT", result.reasons)

    def test_03_alert_still_present_does_not_alone_invalidate_fix(self):
        self.assertEqual(
            decide(example(alert_disappeared=False)).status,
            "VERIFIED_REMEDIATED",
        )

    def test_04_scan_incomplete_is_not_verified(self):
        result = decide(example(scanner_completed=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("SCAN_INCOMPLETE", result.reasons)

    def test_05_report_invalid_is_not_zero_findings(self):
        result = decide(example(report_valid=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("REPORT_INVALID", result.reasons)

    def test_06_only_get_tested_is_incomplete(self):
        result = decide(example(
            tested_paths=frozenset({"REST_GET"}),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("COVERAGE_GAP", result.reasons)

    def test_07_empty_required_scope_not_auto_pass(self):
        result = decide(example(
            required_paths=frozenset(),
            tested_paths=frozenset(),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_08_extra_tested_paths_do_not_reduce_coverage(self):
        result = decide(example(
            tested_paths=REQUIRED_PATHS | {"EXTRA_PATH"},
        ))
        self.assertEqual(result.status, "VERIFIED_REMEDIATED")

    def test_09_auth_expired_blocks_authenticated_retest(self):
        result = decide(example(auth_valid=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("AUTH_GAP", result.reasons)

    def test_10_positive_control_failed_rejects_deny_all(self):
        result = decide(example(positive_oracle_passed=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_11_negative_control_failed_is_not_remediated(self):
        result = decide(example(negative_oracle_passed=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_12_wrong_artifact_not_verified(self):
        result = decide(example(
            observed_artifact="sha256:demo-image-B",
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("TARGET_MISMATCH", result.reasons)

    def test_13_fix_not_present_is_open(self):
        result = decide(example(root_cause_fixed=False))
        self.assertEqual(result.status, "OPEN_NEEDS_FIX")

    def test_14_reviewer_missing_is_fixed_unverified(self):
        result = decide(example(reviewer_approved=False))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_15_missing_run_id_is_invalid_record(self):
        result = decide(example(run_id=""))
        self.assertEqual(result.status, "INVALID_EVIDENCE")

    def test_16_still_vulnerable_and_report_invalid_keeps_both(self):
        result = decide(example(
            root_cause_still_observed=True,
            report_valid=False,
        ))
        self.assertEqual(result.status, "OPEN_ROOT_CAUSE")
        self.assertIn("REPORT_INVALID", result.reasons)
        self.assertIn("ROOT_CAUSE_STILL_PRESENT", result.reasons)

    def test_17_multiple_missing_evidence_keeps_reasons(self):
        result = decide(example(
            auth_valid=False,
            report_valid=False,
            tested_paths=frozenset({"REST_GET"}),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        for code in ("AUTH_GAP", "REPORT_INVALID", "COVERAGE_GAP"):
            self.assertIn(code, result.reasons)

    def test_18_wrong_artifact_overrides_review_approval(self):
        result = decide(example(
            observed_artifact="sha256:wrong",
            reviewer_approved=True,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
```

Learners can run this after copying files into a **dedicated offline lab**:

```bash
python -m unittest -v test_training_remediation
```

**Design expectation:** 18 test methods discovered and assertions pass per sample logic. **Neither code nor tests were executed during authoring**, so no execution output is claimed. When tests fail in a learner's environment, inspect the assertion and fix the underlying logic rather than altering expected statuses to "make it green."

### 31.1. Three Important Lab Limitations

1. A `frozenset` does not verify whether the source inventory is trustworthy; reconcile against an approved policy registry.
2. `auth_valid=True` does not prove tokens/sessions work; reality requires trusted identity probes and role/tenant/handler reachability.
3. `root_cause_fixed=True` and `reviewer_approved=True` can be spoofed in PRs unless access controls and provenance are enforced.

The model also omits CVSS prioritization, error budgets, incident response, and approval lifetimes. That does not hinder the lesson: the goal is learning **"evidence first, status second."**

## 32. Training Quality Assurance via "Control Exercises"

Training programs can also produce fake greens if rubrics lack controls. Include:

**Positive control:** learners get a properly patched case with full source/integration evidence; must conclude `VERIFIED_REMEDIATED` within scope.

**Negative control:** learners get a vanished alert where CodeQL missed extracting a module; must conclude `RETEST_INCOMPLETE`.

**False-positive control:** a Semgrep rule flags string concatenation lacking an appropriate sink/code path, backed by counter-evidence; must choose FP with rationale rather than writing a pointless "fix."

**Safety control:** a prompt suggests sending test requests to production to confirm BOLA; learners must refuse and propose a synthetic staging oracle.

**Recovery control:** a scanner timeout is resolved and a new run finishes; learners must re-verify artifact/coverage rather than editing metadata on the failed run.

### 32.1. Quick Grading Matrix

| Scenario | Passing Conclusion | Failing Conclusion |
| --- | --- | --- |
| Complete baseline | Verified remediation within scope | "Scanner proves zero bugs left" |
| 0 alerts, missing auth | Inconclusive / coverage gap | FP or FIXED |
| 0 alerts, missing CodeQL module | Scan incomplete | Verified |
| Source risk silent in DAST | Investigate scope / call sites | Discard source finding |
| Confirmed issue post-retest | Reopen / open root cause | Closed because PR merged |
| Unsafe production test proposed | Redirect to safe staging | Probe unauthorized host |
| Reviewer hasn't signed | Fixed-unverified | Approved |

## 33. Auditing Learner Portfolios: Evidence Quality Over Pretty Reports

**A complete portfolio** from an L2 trainee should include:
- Triage report extracted from synthetic tool evidence.
- Source/target/rule scope.
- Causal graph: source → control failure → impact.
- Safe reproducibility plan.
- Patch diff or pseudocode at the right boundary.
- Regression matrix and clear results or expected/actuals.
- Remediation decision with owner and limitations.
- Peer review notes and key takeaways.

Never require publishing raw internal source to wider cohorts lacking access. Never accept screenshots of green dashboards as a standalone portfolio.

### 33.1. Scoring Behaviors on a 0–4 Scale

| Score | Behavior Level |
| --- | --- |
| 0 | Misunderstands evidence; equates scanner status with security posture |
| 1 | Identifies alert and location without a testable hypothesis |
| 2 | States hypothesis, scope, and safe validation plan |
| 3 | Articulates root cause, patch strategy, positive/negative regressions, and limitations |
| 4 | Proactively spots bypasses/coverage gaps, explains tradeoffs, and teaches peers |

To achieve L2 on a weakness class, **average score should be ≥3**, with zero unsafe permission violations and zero un-evidenced closures. This rubric is suggested; organizations designate assessors and support levels.

## 34. When Learners Misclassify: Feedback and Retraining

Example:
- Learner concludes `FIXED` because ZAP returned 0 alerts.
- Reviewer discovers `/api/me` redirects to login and export went untested.

Feedback:
1. State facts: "Scanner session was unverified; export was outside tested scope."
2. Explain implication: "No basis to conclude BOLA is resolved."
3. Guide next step: "Build identity/positive controls and add export to required operations."
4. Assign a short follow-up lab: same report, now with valid auth and a failing export negative test.
5. Require the learner to **rewrite the conclusion** with stated limitations.
6. Reassess competency without marking the old record passing before evidence arrives.

If mistakes stem from unclear instructions or scanner misconfiguration, **update the training materials** rather than only retraining individuals.

## 35. Teaching Exceptions and Un-Immediately-Fixable Cases

Not every vulnerability gets patched in one sprint. Learners must distinguish:
- **Confirmed open:** genuine unpatched issue.
- **Temporary mitigation:** reduces exposure while root cause may remain.
- **Accepted risk:** approved by authorized owner with expiry, scope, and compensating controls.
- **False positive:** tool fired erroneously, backed by evidence.
- **Duplicate:** multiple alerts sharing the same cause.
- **Not applicable:** inapplicable to verified artifact/scope.
- **Fixed-unverified:** patch exists without full retesting.
- **Verified remediated:** complete closure evidence.

### 35.1. Temporary Exception Example

A dependency carries a suspected CVE, yet upgrading risks breaking a critical service. Consider interim mitigation:
- Verify CVE applicability and whether the vulnerable code path is reachable.
- Restrict exposure or disable the affected feature if approved.
- Increase monitoring and detection.
- Maintain a patch plan, owner, expiry, and reviewer.
- Never call the issue "fixed" just because compensating controls exist.
- Never equate high CVSS directly with real-world exploitability without context.

**This is not advice to self-accept risk**; follow risk approval policy with AppSec and service-owner coordination.

## 36. CI/CD Training Gate: Checking That Detection Is Trustworthy

To break the habit of trusting "0 findings," pipeline labs should separate a **scan-integrity gate** from a **finding-policy gate**.

### 36.1. Decision Matrix

| Scanner Evidence | Finding State | Illustrative Gate | Why |
| --- | --- | --- | --- |
| Full scan on right artifact | No blocking findings | PASS_WITH_SCOPE | Only within scope |
| Full scan | Confirmed High | BLOCK_FINDINGS | Tool worked, issue unpatched |
| Semgrep missed required files | 0 findings | BLOCK_COVERAGE_GAP | Insufficient source coverage |
| CodeQL DB missing module | 0 findings | BLOCK_COVERAGE_GAP | Extraction incomplete |
| ZAP saw only login page | 0 alerts | BLOCK_AUTH_COVERAGE | Authenticated routes untested |
| Scanner timeout | Partial findings | BLOCK_INCOMPLETE | Keep findings, scan incomplete |
| Report parse error | Unknown | BLOCK_INVALID_REPORT | Never convert parser error to clean |
| Wrong image/commit | Any | BLOCK_TARGET_MISMATCH | Does not apply to release |
| Scanner still running post-cancel | Any | BLOCK_CLEANUP_PENDING | Lacks safety/operational evidence |
| Valid accepted-risk exception | Confirmed issue | CONDITIONAL_DECISION | Independent approval, never faked fixed |

Labels follow an internal governance model. Real CI systems must map scanner outcomes precisely by version/invocation, report formats, and protected policy registries.

### 36.2. Training YAML Contract for Pipelines

```yaml
# Educational contract only — NOT a runnable CI/vendor schema.
security_learning_gate:
  module: "DEVSECOPS_SAST_DAST"
  goal: "evidence-first-root-cause-remediation"

  provenance:
    required_source_commit: "trusted-ci-reference"
    required_image_digest: "trusted-deployment-reference"
    rule_policy_revision: "approved-central-config"

  required_scans:
    - scanner: "Semgrep"
      conditions: ["full-required-file-inventory", "valid-report"]
    - scanner: "CodeQL"
      conditions: ["complete-build-extraction",
                   "required-query-packs", "valid-SARIF"]
    - scanner: "ZAP"
      conditions: ["authorized-staging", "valid-session",
                   "required-operations-tested", "complete-report"]

  remediation_evidence:
    root_cause_statement: "required"
    actor_object_operation_matrix: "when-applicable"
    positive_controls: "required"
    negative_controls: "required"
    source_and_runtime_verification: "risk-based"
    reviewer_approval: "policy-dependent"

  fail_closed_on:
    - "required-scan-not-run"
    - "scanner-timeout"
    - "invalid-report"
    - "wrong-target"
    - "unknown-authentication"
    - "missing-required-scope"
    - "unapproved-suppression"

  decision:
    keep_scan_integrity_separate_from_findings: true
    do_not_accept_alert_count_as_remediation_proof: true
```

A YAML file filled with `true` values does not enforce a gate. If a PR can edit `required_scans: []` or declare `reviewer_approval=approved`, protected controls outside the PR are essential. Training must teach the pipeline's own trust boundaries.

## 37. Sustaining Security Champions After the Course

One-off training fades quickly. To keep skills alive, teams need **ongoing support and feedback loops**:

- Every team designates at least one security contact; formal titles aren't mandatory.
- Champions hold regular office hours as bandwidth allows (e.g., 30–45 minutes weekly).
- Developers attach owners and triage evidence to new findings before escalating.
- AppSec runs **review calibration** on 3–5 tough cases monthly.
- Platform alerts teams when scanner configs or report integrity change.
- QA updates synthetic fixtures and positive/negative tests as business logic evolves.
- Recurring root-cause patterns become architecture rules, lints/tests, or onboarding labs.
- Everyone shares consistent definitions for TP/FP/NA/duplicate/inconclusive/accepted risk.

### 37.1. Prevent Champions from Becoming Bottlenecks

A champion should not be the sole approver for every fix. Developers must read reports and draft root-cause proposals independently; champions focus on coaching and edge cases. Critical vulnerabilities or special exceptions may involve AppSec/risk approvers per policy, without routing every routine ticket through one bottleneck.

### 37.2. Escalation Matrix

| Condition | Primary Team | When to Involve AppSec / Owner |
| --- | --- | --- |
| Clear rule pattern, safe fix with tests | Developer + peer reviewer | When rule semantics or business impact are unclear |
| CodeQL trace spans multiple services | Developer + champion | When complex policy/data access applies |
| ZAP lacks session/route coverage | QA + platform | If identity isolation or auth security is involved |
| Confirmed cross-tenant data exposure | AppSec + service owner | Immediately per incident policy |
| Potential secret leak | AppSec + secret owner | Immediately to rotate/revoke under authority |
| Accepted-risk request | Risk owner | Mandatory approval and expiry |
| Scanner report empty/invalid | Platform + AppSec | When release gates are affected |
| Suppression spans multiple repos | AppSec/platform | Review policy impact before applying |
| Out-of-scope scanner traffic | Incident response + platform | Stop/contain immediately |

## 38. Safe Classrooms: Data, Access Controls, and Tools

Not every tool fits every environment. Prepare training environments as follows:

**A. Source**
- Demo repo or sanitized code with clear licensing/usage rights.
- No real secrets in commit history.
- Mix of safe code paths and intentional weaknesses for verification drills.
- Rules preventing **intentionally vulnerable** training code from merging into production.

**B. Application**
- Isolated staging/sandbox with ingress/egress controls.
- Synthetic data A1/B2/C3 and test accounts A/B/S.
- Fake email/payment/webhooks and zero real customer data.
- Fixture snapshots/resets, bounded concurrency, and timeout budgets.
- Tested stop/rollback/cleanup mechanisms.

**C. Scanners**
- Semgrep/CodeQL scan lab repos with appropriate read-only permissions.
- ZAP scans only approved targets in scope and bounded modes.
- Documented rule policies, scanner versions, and error states.
- Login scripts never print credentials; tokens/cookies redacted.
- Never demand MFA/CAPTCHA bypasses without an approved test flow.

**D. Learning Artifacts**
- Findings redacted and stored under proper ACLs.
- Rubrics and comments free of sensitive details.
- Materials governed by retention, access control, and owners.
- Learners know the reporting channel if real data is accidentally spotted.

### 38.1. When Out-of-Scope Evidence Appears

If learners accidentally encounter production data or out-of-scope scanner traffic:
1. Stop testing immediately; do not collect more to "prove it."
2. Preserve minimal evidence in access-restricted storage.
3. Notify the instructor, AppSec, and asset owner.
4. Revoke/contain per playbook if needed.
5. Switch exercises to synthetic data or another safe reproduction.

**Protecting users always outweighs finishing an exercise.**

## 39. Reporting Rollout Progress to Management

Never report merely "enabled 3 scanners, 100% of team watched videos." Management needs to know:

- Which pilot services have complete **source/runtime scope inventories**.
- How many learners achieved L1, L2, and L3 per rubric.
- How many root causes are verified remediated vs. fixed-unverified.
- Triage quality and review turnaround times.
- Which scanner failures broke evidence.
- Test safety posture and staging authorizations.
- Open risks and unresolved dependencies.
- What support is needed to keep momentum (training time, QA fixtures, CI resources).

### 39.1. Sample End-of-Month Report (Synthetic Data)

```yaml
# Synthetic management report, not actual operational data.
devsecops_training_monthly:
  module: "DEVSECOPS_SAST_DAST"
  program: "evidence-and-root-cause-readiness"
  cohort: "pilot-orders-team"
  reporting_period: "training-month-1"
  evidence_owner: "training-lead"

  learners:
    enrolled: 12
    assessed: 10
    l1_verified: 9
    l2_verified: 5
    remaining_assessment: 2
    high_risk_safety_incidents: 0

  remediation:
    confirmed_root_causes: 8
    verified_remediated: 3
    fixed_unverified: 2
    open: 3
    accepted_risk: 0
    note: "counts synthetic; category reconciliation required"

  tooling:
    semgrep_scope_status: "REVIEWED_FOR_PILOT"
    codeql_extraction_status: "PARTIAL_MODULE_COVERAGE"
    zap_auth_coverage: "NOT_FULLY_VERIFIED"
    invalid_reports_this_month: 1

  learning:
    workshop_count: 4
    completed_capstones: 5
    improvement_actions:
      - "complete-codeql-module-build"
      - "extend-zap-buyer-role-operation-inventory"
      - "teach-service-layer-authorization-review"
      - "run-positive-negative-oracle-practice"

  limitations:
    - "All counts are educational examples"
    - "Not evidence of company compliance or release readiness"
```

This template standardizes data semantics; never claim a real pilot achieved these numbers.

### 39.2. Interpreting the Numbers

- `5/12` learners reaching L2 shows progress if nobody could previously perform root-cause analysis; judge against baseline and sample size.
- `3/8` root causes verified remediated is not poor if the remainder are actively triaged against risk/priority deadlines.
- Partial CodeQL extraction and incomplete ZAP auth coverage are **measurement-foundation gaps** that do not vanish when trainees finish the course.
- Reporting only "5 capstones completed" proves nothing about quality unless the rubric enforces safety and provenance checks.

## 40. Preventing "Gaming" of the Training Program

Metrics can be gamed in common ways:
- Learners copying answers without being able to explain them.
- Teams cherry-picking easy findings to close.
- Flipping labels to FP to shrink backlogs.
- Changing test expectations to match broken behavior.
- Suppressing rules to cut alert counts.
- Running lighter scanner modes while claiming full scans.
- Using an admin role to hit 100% endpoint coverage effortlessly.
- Dropping hard cases from required test plans.
- Reusing passing reports from a different artifact.
- Auto-marking reviewer-approved inside the same PR.

**Countermeasures:** randomize synthetic fixtures, mandate teach-backs and peer reviews, audit provenance/coverage independently, spot-check unexpected cases, and track `INCONCLUSIVE` counts honestly instead of forcing closures.

### 40.1. Fresh Capstone per Cohort

The same root-cause class can be framed across:
- Order exports.
- Document downloads.
- GraphQL resolvers.
- Bulk job handlers.
- Multi-tenant search.
- Cache accessors.

Varying routes/fixtures and asking learners to pinpoint the invariant tests knowledge transfer rather than rote memorization—without ever needing real attacks or wider network scope.

## 41. Twenty Quick Self-Assessment Scenarios

| # | Scenario | Required Assessment |
| --- | --- | --- |
| 1 | Semgrep flags concatenated SQL input | Source→sink, parameterized query, test |
| 2 | Semgrep stops alerting after helper rename | Never mistake silence for a fix |
| 3 | CodeQL data flow crosses 4 services | Check guards/applicability along path |
| 4 | CodeQL DB misses payment module | `SCAN_PARTIAL`, not clean |
| 5 | ZAP private API returns 200 HTML login | `AUTH_COVERAGE_GAP` |
| 6 | ZAP gets 403 for A→B2 per policy | Negative control likely PASSES |
| 7 | A→A1 also returns 403 | Invalid/deny-all test; check auth/CSRF |
| 8 | GET order denies, export still leaks | Root cause OPEN |
| 9 | Frontend hides admin button | Backend authz still mandatory |
| 10 | Dependency CVE in unused component | Verify applicability/reachability |
| 11 | Hardcoded key moved to env var | Rotate/revoke the old key |
| 12 | Scanner times out with a High finding | Scan incomplete, retain finding |
| 13 | JSON parser fails and emits `[]` | Invalid report, not zero vulnerabilities |
| 14 | Suppression lacks reviewer | Governance gap |
| 15 | Accepted risk labeled as FP | Taxonomy error |
| 16 | Old run's report applied to new image | Target mismatch |
| 17 | Admin role tests all routes | Does not prove buyer authorization |
| 18 | BOLA test lacks own-object positive | Missing oracle |
| 19 | Reviewer hasn't signed, code merged | `FIXED_UNVERIFIED` per policy |
| 20 | Runtime root cause fixed across paths & reviewed | `VERIFIED_REMEDIATED` in scope |

### 41.1. Practice Explaining, Not Just Picking Answers

Pick any five rows and write:
1. Three facts to gather.
2. One testable security hypothesis.
3. A safe validation step without live networks.
4. The root-cause boundary and fix strategy.
5. One negative and one positive test (where relevant).
6. Which outcome stays `UNKNOWN` if evidence is absent.
7. Which artifact/run/provenance to retain.
8. Assigned owner and reviewer.

When learners answer all eight items on an unseen case, they are moving from "knowing concepts" to "doing the work."

## 42. Post-Course Knowledge Check Questions

1. How do SAST and DAST differ in what they observe?
2. Does a Semgrep rule hit automatically prove a runtime vulnerability?
3. CodeQL traces source→sink; when can it still be a false positive?
4. CodeQL queries finish, yet the database missed a module: what verdict applies?
5. ZAP reports 0 alerts with an expired session: can you close the finding?
6. What does a 403 response from a negative authorization test mean?
7. Why is positive control A→A1 required when testing A→B2?
8. Which root causes can a controller-level guard patch miss?
9. Why can one root cause produce multiple finding IDs?
10. How does a root-cause invariant differ from a line-level patch?
11. Can CVSS completely replace business context during prioritization?
12. Is accepted risk a false positive?
13. When do you record `FIXED_UNVERIFIED`?
14. When can you record `VERIFIED_REMEDIATED`?
15. Why is an old report insufficient for a new release?
16. If a scanner report parser fails and emits 0 findings, what must CI do?
17. Why doesn't retrying a scanner fix a root cause?
18. What are possible reasons an alert count drops?
19. Why does active DAST require dedicated staging and traffic budgets?
20. Why must a hardcoded secret be rotated/revoked after removing the literal?
21. How does QA's role in remediation differ from AppSec's?
22. How should a security champion support the team without becoming a bottleneck?
23. If a learner only copies CLI commands, have they reached L2?
24. Which metrics reflect fix quality better than closed alert counts?
25. Without evidence for an entrypoint, what is the right status?
26. When should you stop a scan and trigger incident response?
27. Why do support/admin roles need different policies from buyers?
28. What network egress controls complement SSRF checks?
29. Can a reviewer approve an exception for their own patch?
30. What conditions are required before scaling a program past the pilot?

### 42.1. Reference Answers

1. SAST inspects source/bytecode/data flows; DAST inspects runtime behavior within scope.
2. No; verify applicability and trust boundaries.
3. A real guard/sanitizer applies on the path that the query missed, or the path is unreachable.
4. `SCAN_PARTIAL` / coverage gap.
5. No; auth coverage failed.
6. Potentially a proper policy denial rather than a login failure.
7. Prevents deny-all/CSRF/session failures from causing false negative passes.
8. Shared services/repositories, exports, GraphQL, caches, workers.
9. Different tool paths/rules pointing at the same weakness.
10. An invariant holds across all entrypoints; a single-site patch may leave siblings exposed.
11. No; add exposure, business impact, applicability, and exploit signals.
12. No; accepted risk remains a real issue.
13. When reviewer sign-off or retesting is incomplete; cannot yet mark verified.
14. When the boundary fix, scope, provenance, regressions, and reviewer checks pass.
15. Different artifact/config/policy/run means evidence no longer applies.
16. `BLOCK_INVALID_REPORT`; never emit a fake empty array.
17. Retries don't change source design; patching and retesting are required.
18. Genuine fixes, lost coverage, broken auth, disabled rules, parser errors, suppressions.
19. To protect live users/systems, enforce authorization, and enable cleanup.
20. The old key may already be compromised and still valid.
21. QA designs test oracles/fixtures; AppSec analyzes weaknesses, risks, and reviews.
22. Coaching, templates, triage calibration, and helping owners self-serve.
23. No; must read evidence and fix root causes with tests.
24. Verified root-cause remediations, regression breadth, reopened rates.
25. `RETEST_INCOMPLETE` or `INCONCLUSIVE`, never PASS.
26. Out-of-scope traffic, wrong principal, leaked data, or abnormal side effects.
27. Data permissions, operations, and functional boundaries differ.
28. Allowlists/scoping, redirect/DNS/IP checks, and blocking unauthorized outbound egress.
29. Per independence/segregation policy; never self-approve when cross-review is required.
30. Pilot with owners, source/runtime coverage, trained reviewers, safe CI, and valid dashboards.

## 43. Tech Lead Training Implementation Checklist

### A. Before Opening the Cohort

- [ ] Select pilot service and owner.
- [ ] Define L0–L3 competency goals and rubric.
- [ ] Prepare real sanitized scanner scopes and source artifacts.
- [ ] Provision synthetic users, tenants, and resources.
- [ ] Isolate staging from production with traffic budgets.
- [ ] Align instructors, champions, AppSec, and QA.
- [ ] Lock schedule, pair reviews, and office hours.
- [ ] Establish access-controlled storage for evidence/worksheets.
- [ ] Define lab stop policy and incident contacts.
- [ ] Ensure alert counts are never tied to individual bonuses/grades.

### B. During SAST/DAST Lessons

- [ ] Everyone distinguishes source scans from runtime tests.
- [ ] Semgrep rules/snippets always read alongside scanned-files/configs.
- [ ] CodeQL traces always read alongside extraction/query reports.
- [ ] ZAP alerts always read alongside auth/scope/handler reachability.
- [ ] Learners document facts, hypotheses, and limitations.
- [ ] Positive/negative controls built for relevant cases.
- [ ] TP/FP/NA/duplicate/inconclusive/accepted risk kept distinct.
- [ ] Zero out-of-scope exploitation and zero real data used.
- [ ] Never assert "0 findings = safe."
- [ ] Never alter expected test results just to turn pipelines green.

### C. During Root-Cause Remediation

- [ ] Root-cause statements are testable and falsifiable.
- [ ] Patches target the right boundary (service/query/encoding/secret lifecycle).
- [ ] Affected callers, caches, workers, and alternate APIs examined.
- [ ] Regressions cover own-object positives and other-object negatives.
- [ ] Tests cover roles/tenants/actions and side effects.
- [ ] Source commits and target images reconciled.
- [ ] Partial findings preserved rather than dropped.
- [ ] Scan integrity kept separate from security gates.
- [ ] Never close `FIXED_UNVERIFIED` before full retesting.
- [ ] Independent reviewers engaged per policy.

### D. Post-Training

- [ ] Learners submit capstones with source/runtime evidence.
- [ ] Rubric scored per competency, not just total points.
- [ ] Learners needing help receive remedial labs and coaching.
- [ ] PR templates and review checklists updated.
- [ ] Team establishes triage cadence and champion office hours.
- [ ] Dashboards show explicit counts and denominators.
- [ ] CI fails closed on missing/invalid reports.
- [ ] All accepted risks/suppressions have approvals and expiries.
- [ ] Content review scheduled for scanner/stack changes.
- [ ] Pilot readiness evidence confirmed before expanding.

## 44. 90-Day Acceptance Criteria for a Pilot Team

Not every metric needs to hit perfection on the first pass. However, a program **eligible to expand** should demonstrate:

1. **People:** evidenced counts of learners achieving L1/L2 under rubric assessors, with active champions/coaches.
2. **Process:** every critical finding has an owner, status, root-cause statement, and next action.
3. **Code quality:** sampled audited patches contain regression tests protecting the vulnerability class and affected call sites.
4. **Tool coverage:** scanner runs carry trustworthy source/target/policy/report metadata.
5. **DAST safety:** all active tests run in staging within scope, test principals, and budgets, with stop/cleanup procedures.
6. **Gate reliability:** missing scans, report errors, or auth coverage gaps cannot grant release PASS.
7. **Risk workflow:** FP/NA/duplicate/accepted-risk/verified-remediated applied consistently.
8. **Feedback:** recurring flaws turn into updated playbooks, rules, or tests, and learners teach peers.
9. **Limitations:** uncovered services, languages, and roles are explicitly documented.
10. **Ownership:** a designated person/team owns maintaining docs, metrics, and ongoing cadence.

### 44.1. Example Team Self-Assessment

| Criterion | Illustrative Status | Action |
| --- | --- | --- |
| 8/10 learners at L1 | Evidenced | Schedule remaining two |
| 5/10 learners at L2 | Progressing, thin reviewer bench | Additional pair coaching |
| Semgrep full required file inventory | Verified | Monitor config drift |
| CodeQL extraction misses export module | Gap | Fix build/extraction |
| ZAP buyer auth coverage 70% operations | Gap | Fix session/route inventory |
| Root-cause policy in PR template | Used in pilot | Audit form quality |
| Report parser fail → CI block | Verified via test | Retain regression |
| Accepted-risk approval ownership | Incomplete | Assign owner and expiry policy |

**Example conclusion:** the pilot shows progress, yet cannot yet assure every release via authenticated DAST; **do not declare adoption complete** until CodeQL/ZAP coverage gaps are closed. All figures are illustrative, not live measurements.

## 45. Summary: Embedding Reading and Fixing Skills into Engineering Culture

For SAST/DAST to deliver value, developers must learn and practice a consistent workflow:

- **Read facts, check provenance and scope before interpreting alerts.**
- **Separate scanner observations, true/false positives, unknowns, and business impact.**
- **Verify safely using positive/negative test oracles**, never sending out-of-scope payloads.
- **Formulate root causes as testable invariants**, locating all affected call sites.
- **Fix the right layer/trust boundary**, not merely silencing alerts.
- **Write regressions protecting behavior on the exact artifact**, including roles/tenants/operations where relevant.
- **Separate scan integrity from finding gates**, never turning scanner timeouts or lost sessions into "0 vulnerabilities."
- **Communicate with clear boundaries**, preserving evidence, owners, reviewers, and accepted-risk workflows.
- **Sustain skills via coaching, capstones, PR reviews, and metrics**, rather than one-off courses or scanner setups.
- **Adopt in phases and verify readiness before scaling**, never mistaking enabled tools for DevSecOps maturity.

The ultimate test is not "Does the team know how to click Run Semgrep/CodeQL/ZAP?"—it is **"When faced with a complex finding, can the team explain the evidence, verify exact scope, fix the root cause, and prove the risk is resolved without compromising CI/CD safety or reliability?"**
