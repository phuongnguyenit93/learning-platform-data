# Documenting Assumptions, Exclusions, and Untested Risks

## Lesson Objectives

In security testing, the vital question is not only **“which vulnerabilities were found?”** but also **“within what scope and conditions does that conclusion hold?”**. A report stating “no critical vulnerabilities detected” can be misread as “the application is secure,” when the team actually scanned only one code branch, a few public APIs, or a staging environment lacking the latest features.

Within the **DEVSECOPS_SAST_DAST** module, learners need to distinguish static security testing (**SAST**) from dynamic testing (**DAST**), interpret and verify results from **Semgrep**, **CodeQL**, and **ZAP**, and apply these findings in **CI/CD**. For results to genuinely support release decisions, every test cycle must document **assumptions**, **exclusions**, and **untested risks**.

After this lesson, you will be able to:

1. Distinguish a condition assumed to be true, an item placed out of scope, and an unverified risk.
2. Document SAST/DAST scope by version, environment, functionality, identity, tool, timestamp, and limits.
3. Point out what is missing from a “zero findings” report without inferring the system is secure.
4. Turn testing gaps into a **risk register** with owners, priorities, and remediation plans.
5. Maintain scope records when integrating Semgrep, CodeQL, ZAP, and manual tests into CI/CD.

## 1. Three Concepts to Distinguish

| Concept | Question to Answer | Example in SAST/DAST | Action Required |
| --- | --- | --- | --- |
| **Assumption** | What is treated as true to plan tests or interpret results? | “Staging build uses the exact commit tested by SAST.” | Record verification source, owner, validity conditions, and fallback if false |
| **Exclusion** | Which assets, flows, roles, or check types are deliberately kept out of scope? | “Do not run ZAP active scan on bulk-email endpoints.” | Record reason, boundary, approver, review date, and assess residual risk |
| **Untested risk** | Which threats or security properties lack sufficient verification evidence? | “Cross-tenant BOLA on invoice API not yet tested.” | Describe potential impact, temporary priority, needed check, and owner |

An **assumption** is a precondition for a conclusion to remain valid. An **exclusion** is a work-boundary decision. An **untested risk** is an open issue needing management—whether caused by exclusions, technical limits, missing data, or time constraints. The three relate closely, yet cannot be used interchangeably.

For example: the team **assumes** the test account holds only “customer” privileges; the team **excludes** real payment actions from ZAP active scanning; consequently, an **untested risk** could be refund state tampering via the API. A brief note saying “payment feature out of scope” is insufficient to convey impact, ownership, and follow-up test timing.

### 1.1. Four Conclusion States That Must Be Written Differently

| State | Exact Meaning | Phrasing to Use in Reports |
| --- | --- | --- |
| **Tested, no findings** | A defined check ran on a defined scope and found nothing within tool capabilities and test data | “ZAP baseline scan recorded zero High alerts on spider-reachable public URLs, under the config and timestamp documented in the report.” |
| **Tested, with findings** | Evidence exists requiring verification or confirmed | “Semgrep generated finding X at commit Y; verifying exploitability and impact.” |
| **Untested / insufficient coverage** | No adequate test evidence exists for a security objective | “Cross-tenant authorization check with two accounts has not yet been performed.” |
| **Not applicable** | Requirement does not fit actual architecture or functionality, with justification | “CORS check on batch service exposing no HTTP endpoint: not applicable per verified design.” |

“Untested” is **not** “tested with zero bugs”; “not applicable” also requires architectural or behavioral proof. “False positive” may be concluded only after verifying a specific finding. “Risk acceptance” is a deliberate decision on a real risk with proper authority and expiration; it never happens automatically just because work was excluded.

## 2. Defining Reproducible Testing Boundaries

A vague description like “scanned the e-commerce system on staging” is too broad. Readers must know **which system**, **which version**, **which surface**, **which roles**, **which tools**, and **what actually happened**.

| Field to Record | SAST: Semgrep / CodeQL | DAST: ZAP |
| --- | --- | --- |
| **Target** | Repository, directories, modules, languages, analyzed/un-analyzed components | Host, application, base path, endpoints/APIs, environment, and authorized surface |
| **Version** | Commit SHA, branch/tag, tool version, and rules/query packs | Build/deployment ID, commit if traceable, scan timestamp, ZAP/add-on versions |
| **Coverage** | Files, languages, enabled rules, build/extraction success, exclusion scope | URLs/methods actually accessed, contexts, users, auth, spider/API imports, scan mode |
| **Identity** | Usually independent of runtime accounts; still needs repo read access and analysis config | Test users, roles, tenants, sessions, and login mechanism |
| **Environment conditions** | Dependencies, generated code, build configs, repo access permissions | Database/test data, feature flags, reverse proxies, rate limits, WAF, backing services |
| **Limitations** | Missing third-party code; unsupported rule patterns; build/extraction errors; skipped paths | Uncrawlable endpoints, unauthenticated areas, missing data, rate caps, excluded sensitive actions |
| **Evidence** | SARIF/JSON artifacts, scanner logs, commit, and counts of analyzed files/rules | Reports, ZAP configs, list of accessed URLs, secret-sanitized HTTP evidence |

**Defining a single test run** should attach at least this tuple:

~~~text
(service, version/build, environment, time,
 technique/tool/config, assets/paths, identities,
 tests actually executed, exclusions, evidence)
~~~

If any critical field is missing, conclusions may fail to transfer to another release. For instance, a clean scan on build `B-101` does not prove build `B-102` is secure if the new build adds endpoints or changes rule sets.

### 2.1. Planned Scope Differs from Observed Coverage

**Planned scope** describes what the team intended to test. **Observed coverage** describes what tools and tests actually touched. These two sets can diverge even when the pipeline reports success.

Illustrative example:

~~~text
Planned DAST scope: /api/v1/orders/**, /api/v1/refunds/**
Observed by ZAP:   /api/v1/orders GET, /api/v1/orders/{id} GET
Not observed:      POST /api/v1/refunds, GET /api/v1/refunds/{id}
Reason:            authenticated context expired during scan
Result:            scan completed, but refund authorization is UNTESTED
~~~

Here “scan completed” merely states the job finished; you cannot write “all orders and refunds APIs were tested.” You must restore login sessions, add targeted role-account tests, or log the risk for tracking.

The same applies to SAST: CodeQL finishes cleanly on a repository, yet selected languages were wrong, database creation omitted a critical module, or query packs were restricted. Reports must reflect **the code scope actually analyzed**, never assuming the whole repository was inspected.

## 3. Writing Clear, Falsifiable, Verifiable Assumptions

Assumptions allow testing to move forward while some facts remain unproven, but good assumptions must be **specific and verifiable**.

An assumption record should include:

- **ID and statement:** a proposition that can be true or false; avoid vague phrasing.
- **Rationale and source:** architecture docs, pipeline, configs, attributed confirmation, or technical artifact.
- **Owner:** who re-verifies when conditions shift?
- **Verification method:** deployment logs, checksum/build SHA, account privileges, auth tests, config check outputs.
- **Expiration or review trigger:** changes in environment, release, credentials, framework, API contract, or feature flags.
- **Consequence if false:** which test conclusions lose validity and what follow-up checks are required?

Example assumption table for a *hypothetical* test cycle:

| ID | Assumption | How to Verify | If False |
| --- | --- | --- | --- |
| A-01 | Staging runs the exact commit `abc1234` scanned by SAST | Reconcile build metadata with deployment ID | Do not treat SAST and DAST findings as the same version; re-scan correct build |
| A-02 | Account `buyer-test` holds only buyer permissions | Check permission matrix, log in, and test role | Access-control conclusions are no longer trustworthy |
| A-03 | Staging database contains only synthetic, restorable data | Confirm with environment owner and reset procedure | Halt state-mutating checks; re-evaluate scope |
| A-04 | Staging API host sends no notifications to real customers | Check mail/webhook config and test against controlled sink | Exclude send/trigger actions; mitigate external impact risk |

Commits, accounts, and conditions in the table are illustrative. Never put secrets, tokens, or real customer data into scope documents.

**Weak phrasing:** “Test environment resembles production.”

**Stronger phrasing:** “Staging uses the same backend version and access-control configs from build `B-101`; payment gateway uses a mock and WAF is disabled. Reconciled against deployment manifest on 2026-12-07. Conclusions about real-provider payment handling and production WAF rules are out of scope.”

The second statement states **verified similarities**, **specific differences**, and **limits on conclusions**.

## 4. Documenting Exclusions: Boundaries and Consequences

Exclusions may be justified by operational safety, granted permissions, available data, time, or tool limits. However, **every exclusion requires a reason and a plan for the remaining risk**.

### 4.1. Common Exclusion Categories

| Category | Example | Risk or Follow-Up Verification Needed |
| --- | --- | --- |
| **Assets outside ownership / scope** | External payment provider infrastructure | Integration interfaces, callbacks, and signature checks in our app still need assessment |
| **High-impact operations** | ZAP active scan on refund, email, or deletion APIs | Lack of vulnerability evidence on state-mutating operations; needs synthetic data and controlled tests |
| **Privileged surfaces** | Admin APIs requiring admin role when tests received only user accounts | Missing admin authorization check risks remain open |
| **Environment differences** | Staging mocks payments and lacks real mobile push | Do not extrapolate staging results to live provider integrations |
| **Static analysis limits** | Dynamically generated modules or closed dependencies unanalyzed by scanner | Those logic branches lack SAST evidence; consider supplemental checks |
| **Time / tool limits** | ZAP cannot traverse a multi-step login flow | Authenticated endpoints remain untested; need auth configuration or manual tests |

Example structured exclusion record:

~~~yaml
# Illustration for testing scope record, not a ZAP configuration file
id: EX-03
target: "POST /api/v1/refunds"
technique: "DAST active scan"
decision: "excluded"
reason: "Endpoint creates impactful transactions; staging lacks resettable synthetic refund data"
owner: "Security test lead"
approved_by: "Application owner"
valid_until: "2026-12-21"
compensating_action: "Create synthetic data, test authorization and amount logic with two roles"
linked_risk: "R-02"
~~~

**Never lump distinct reasons under one “out of scope” label.** If a third-party API is unauthorized, that is an **authority boundary**; if an in-scope API couldn't be crawled because a login session expired, that is a **coverage gap needing remediation**. Remedies and risk tracking differ.

### 4.2. Exclusions Must Not Hide Inside Tool Configs

A scan config can ignore files/directories, endpoints, queries, or alert types. Keeping exclusions solely inside config files hides from report readers why items were skipped.

With **Semgrep**, watch directory scopes, include/exclude patterns, and enabled/disabled rules. With **CodeQL**, watch languages, build/extraction steps, and query suites used. With **ZAP**, watch contexts, exclude regexes, authentication, skipped URLs, passive/baseline vs. active scan modes, and spider/API import behavior. **“No alerts seen” on skipped portions is not a negative finding.**

Every impactful exclusion must be reconciled with effective configs, versioned, and surfaced in reports alongside its approver and review deadline. If suppressing only a single verified false-positive finding, record a specific finding suppression decision; do not blindly exclude entire endpoints or rule packs.

## 5. Turning Gaps into Untested Risks

A **coverage gap** is the difference between what should be tested and what has evidence. An **untested risk** expresses the potential harm arising from that gap.

Example:

- **Gap:** “Invoice-reading API has not been tested with an account from another tenant.”
- **Risk:** “If the API fails to enforce user–tenant relationships per invoice, users could read another tenant's invoices; no evidence currently verifies this authorization condition.”

Do not declare BOLA/IDOR exists before testing, yet never delete the risk simply because zero findings appeared.

### 5.1. Minimum Fields of a Risk Register

| Field | What to Express |
| --- | --- |
| **ID, open date, source** | Traces whether the risk came from an exclusion, unverified assumption, test failure, or coverage review |
| **Asset, version, environment** | Identifies applicable scope; avoid one generic risk across all releases |
| **Risk scenario** | “If condition X is false or control Y is missing, impact Z may occur” |
| **Assessment basis** | Data classification, business value, exposure, existing safeguards, current evidence, and unknowns |
| **Provisional priority** | Combines impact and likelihood on org scale; note uncertainty |
| **Action plan** | Compensating tests, environment changes, design analysis, manual checks, temporary mitigations, or awaiting resources |
| **Owner and due date** | Who must test/decide by when; escalation channel when overdue |
| **Status and closure evidence** | Open, scheduled, tested, mitigated, accepted per workflow; links to test/result/retest |

The priority of an **untested risk is an estimate**, not proof of an exploitable vulnerability. Criteria such as data sensitivity, money/refund operations, Internet exposure, authorization complexity, recent changes, and existing safeguards help schedule follow-up testing.

### 5.2. Example Risk Register After a SAST/DAST Cycle

All entries below are **hypothetical illustrations**:

| Risk ID | Untested Portion | Assumed Impact | Provisional Priority | Owner and Next Step |
| --- | --- | --- | --- | --- |
| R-01 | Cross-tenant invoice API authorization (missing two test accounts) | Exposure of invoices and customer info | High | Backend owner: provision tenant test pair, verify BOLA |
| R-02 | Refund path excluded from ZAP active scan | Unauthorized refund state mutation | High | QA/Security: build synthetic sandbox data, test roles and amounts |
| R-03 | Dynamically generated code module unanalyzed by SAST | Missed dangerous data flows | Medium, needs verification | App owner: manual review and instrumented integration tests if appropriate |
| R-04 | Staging lacks production-like WAF config | DAST results do not cover production WAF policy | Threat-model dependent | Operations: compare configs and run authorized checks |

To avoid double counting, when compensating tests reveal a real bug, link the risk record to a **confirmed finding/issue** with re-evaluated severity. Keep “coverage gap” and “vulnerability finding” linked, yet maintain distinct statuses.

## 6. End-to-End Example: Testing an Ordering System

Suppose a team tests an e-commerce app targeting SQL injection, order authorization, and API security on hypothetical release `B-101`.

**Initial Plan**

| Surface | Technique | Conditions |
| --- | --- | --- |
| Backend repository | Semgrep + CodeQL | Commit `abc1234`, defined rule/query suites |
| Order read API | ZAP passive/baseline + API tests | Staging, test buyer A |
| Refund API | Manual testing and potentially bounded DAST | Only on resettable synthetic data |
| Cross-tenant A/B access | Manual dual-identity testing | Requires provisioning tenant B test account |

**Observed Reality After Execution**

1. Semgrep and CodeQL completed on supported backend code; rule configs, logs, and commit were saved as evidence. One auto-generated package went unreviewed.
2. ZAP reached GET order-reading routes, but the auth session expired before crawling write routes.
3. The refund API was **actively excluded** from active scanning due to missing synthetic transaction data.
4. No tenant B account existed, so cross-tenant authorization testing **did not happen**.

**Wrong Way to Report:**

> “Both SAST and DAST passed. No significant security risks; ready to release.”

**More Accurate Report:**

> “Semgrep and CodeQL completed on backend components recorded in artifacts for commit abc1234; ZAP scanned observable order-reading GET endpoints on staging build B-101. No evidence covers cross-tenant permissions, the refund API, uncrawled write routes, or the auto-generated package. Gaps are tracked under R-01 through R-03 and require owner disposition prior to release.”

This does not imply every release with gaps must always be delayed. **Release decisions depend on organizational risk governance policy**, impact levels, missing data, follow-up testing windows, and authorized decision-makers. What is mandatory is basing decisions on transparent records, not a “green” pipeline badge.

### 6.1. Planned vs. Executed Test Matrix

A coverage table can look like:

| Asset / Function | Test Objective | Technique | Planned | Executed | Conclusion |
| --- | --- | --- | --- | --- | --- |
| Backend source code | SQL injection patterns | SAST | Yes | Yes, saved rule scope | Findings/no-findings reported per artifact |
| `GET /orders/{id}` | Input validation | DAST | Yes | Yes with role A | Results bounded to executed requests |
| `GET /orders/{id}` | Tenant ownership | Manual | Yes | No | Untested, R-01 |
| `POST /refunds` | Authorization, amount tampering | DAST/manual | Yes | No | Active scan exclusion EX-03, R-02 |
| Generated package | Data flows to dangerous sinks | SAST | Yes | No | Uncovered, R-03 |

In the “Executed” column, draw from logs, test reports, or actual request lists. Never mark “Yes” merely because an endpoint appears in an OpenAPI spec or because the scanner started successfully.

## 7. Scope Record Template Stored Alongside Artifacts

Teams can use Markdown, YAML, or test management records. The template below is an **illustrative document structure**, not a config file automatically parsed by Semgrep/CodeQL/ZAP:

~~~yaml
test_scope:
  service: "order-api"
  release: "B-101"
  source_commit: "abc1234"
  environment: "staging"
  started_at: "2026-12-07T09:00:00+07:00"
  completed_at: "2026-12-07T11:00:00+07:00"
  owner: "AppSec lead"

  techniques:
    - name: "SAST"
      tools: ["Semgrep", "CodeQL"]
      targets: ["backend/"]
      rule_config_artifact: "artifacts/sast-config-summary.txt"
      result_artifact: "artifacts/sast-summary.json"
      observed_gaps: ["generated package excluded"]
    - name: "DAST"
      tools: ["ZAP"]
      target: "https://staging.example.test/api/v1/"
      mode: "passive/baseline"
      identity: "buyer-test-A"
      evidence_artifact: "artifacts/zap-report.html"
      observed_gaps: ["refund endpoints not exercised", "auth session expired"]

  assumptions:
    - id: "A-01"
      statement: "Deployment matches source_commit"
      evidence: "release manifest"
      owner: "Release engineer"
      verify_on: "every deployment"

  exclusions:
    - id: "EX-03"
      target: "POST /api/v1/refunds"
      reason: "State-changing action; resettable test data unavailable"
      approved_by: "Application owner"
      review_by: "2026-12-21"
      linked_risks: ["R-02"]

  untested_risks:
    - id: "R-01"
      scenario: "Cross-tenant order read authorization is unverified"
      priority: "high (provisional)"
      owner: "Backend owner"
      action: "Test with two isolated tenant accounts"
      due: "2026-12-10"
      status: "open"
    - id: "R-02"
      scenario: "Refund authorization and amount integrity unverified"
      priority: "high (provisional)"
      owner: "QA/Security"
      action: "Prepare resettable fake data and run scoped tests"
      due: "2026-12-12"
      status: "open"

  release_decision:
    status: "pending risk review"
    decision_owner: "Release authority"
    rationale: "Review R-01/R-02 before approval"
~~~

Treat artifact paths as **logical references** to replace with real paths/report IDs after each run. For example, `example.test` is an illustrative name, not a live server to scan. Timestamps, versions, and owners in actual records must reflect real system outputs—never fabricate them.

### 7.1. Short Summary Template in Result Reports

At the end of a test cycle, each section should answer at least five points:

~~~markdown
### Scope and Limitations
- Tested: <assets, version, environment, roles, techniques>
- Execution evidence: <log/report/test ID, timestamp>
- Valid assumptions: <ID + verification method>
- Approved exclusions: <ID + reason + review milestone>
- Untested risks: <risk ID + owner + next step>

### Conditional Conclusion
Results apply solely to <version, environment, configuration, coverage>.
Unverified portions: <explicit list>.
Decision to accept / remediate risks: <authorized person, date, evidence>.
~~~

Separating “findings,” “testing gaps,” and “acceptance decisions” prevents reports from turning missing evidence into safety claims.

## 8. Integrating Scope Documentation into CI/CD

In DevSecOps, scope records should update **with each test run** so they can be inspected during pull request or release reviews. Not everything needs to be a single build-blocking rule; ensure gaps are surfaced and routed properly.

~~~mermaid
flowchart TD
    A["Code change or release request"] --> B["Identify assets, build, roles, and targets"]
    B --> C["Record assumptions + boundaries + planned exclusions"]
    C --> D["Run SAST / DAST / manual tests per scope"]
    D --> E["Collect results + observed coverage + config/login errors"]
    E --> F{"Gaps or false assumptions?"}
    F -->|Yes| G["Create/update risk register and compensating tests"]
    F -->|No| H["Report results within verified scope"]
    G --> I["Owner evaluates and decides disposition"]
    H --> I
    I --> J["Release decision per policy"]
    J --> K["Store artifacts and revisit when conditions change"]
~~~

### 8.1. Checkpoints Across Stages

| Stage | Items to Record or Verify |
| --- | --- |
| **Planning / pull request** | Changed assets, new API code paths, priority risks, SAST rule scope, expected DAST targets |
| **SAST execution** | Commit, tool, version/rule set, analyzed components, error logs, skipped files, finding paths |
| **Staging deployment** | Actually deployed build ID and commit, feature flags, dependencies, accounts/roles, differences from production |
| **DAST execution** | Accessed URLs, contexts, auth success/failure, scan type, impact limits, timestamp, artifacts |
| **Result review** | Verified findings, evidenced false positives, new gaps, exclusions, and linked risk IDs |
| **Release gate** | Untested risks exceeding threshold have owner assessment, follow-up plan, traceable approval or rejection |
| **Post-release** | Update when endpoints, tenants, roles, dependencies, or deployment methods change; close risks after supplemental tests |

Helpful automated checks:

1. Confirm reports were generated for the **exact commit/build** rather than reusing stale reports.
2. Verify scanners **actually analyzed/reached** intended targets; otherwise report “coverage incomplete” separately from “no vulnerability finding.”
3. Surface exclusions and key unobserved endpoints in artifacts for reviewer visibility.
4. Link risk IDs and owners in tickets, checking overdue review milestones.
5. Block or require approval for risks meeting organization-defined release-gate conditions; log exception rationales.

Example CI-agnostic pseudocode for scope evaluation:

~~~text
read expected_scope_for_release
read scanner_run_metadata_and_observed_coverage

if scanned_commit != deployed_commit:
    mark "SCOPE_MISMATCH"

for each required_coverage_item:
    if not supported_by_execution_evidence:
        record "UNTESTED" with owner, reason and next_action

for each exclusion:
    require reason, owner, approval_reference, review_date

publish:
    scanner_findings
    actual_vs_planned_coverage
    assumptions_and_exclusions
    unresolved_untested_risks

apply_release_policy_and_request_authorized_decision()
~~~

The goal is **preventing green pipelines from hiding coverage problems**. CI can finish cleanly in technical terms while omitting a vital check. In particular, running ZAP baseline/passive scans does not adequately test scenarios needing active scans or multi-role business workflows.

### 8.2. When Must Scope Be Re-Evaluated?

Assumptions, exclusions, and the risk register must be revisited whenever:

- Endpoints, API methods, workflows, uploads, payments, or sensitive resources are added.
- Roles, authorization models, tenant boundaries, or authentication mechanisms change.
- Languages, frameworks, dependencies, generated code, or Semgrep/CodeQL configs change.
- ZAP login flows, test tokens, contexts, data, or environments change.
- Tests move partially from staging to production, or WAF/RASP/feature flags change.
- An exclusion expires, a new finding appears, or evidence invalidates an old assumption.

Once compensating tests finish, update the risk record's **evidence, status, and impact**. If a genuine vulnerability is found, create or link a finding; if thorough tests reveal no bug, record execution conditions to close or lower priority on the risk. Never delete historical exclusions, as they explain the bounds of earlier reports.

## 9. Common Mistakes When Documenting Scope

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing “full scan complete” just because the pipeline finished | Readers assume all branches, endpoints, and roles were checked | Report planned scope and observed coverage separately |
| Writing “out of scope” without giving reasons | Unclear if legal, technical, or operational safety caused it | Record asset/endpoint, reason, owner, approval, and review date |
| Treating exclusions as risk acceptance | Bypasses authorized decision-making | Separate exclusion records from risk acceptance |
| Treating zero findings as zero risk | Misses gaps from rules, access rights, test data, or execution paths | Bound conclusions to evidenced scope |
| Writing “staging mirrors production” without comparing | Results get extrapolated to differently configured environments | Document each verified similarity/difference and evidence |
| Automatically rating every gap as “High vulnerability” | Inaccurate because no flaw evidence exists | Record *untested risk*, uncertainty, and provisional test priority |
| Failing to update exclusions after architecture shifts | Old alerts stay ignored even as the surface changed | Establish review triggers and expiration dates |
| Storing session cookies/tokens in logs or scope files | Increases secret leakage risk via CI artifacts | Store only role/test IDs, strip/mask secrets, restrict access and retention |

## 10. Applied Exercises

### Scenario A — Distinguishing the Three Concepts

A team runs ZAP on staging. They believe staging runs the same build as production without verifying it; they skip the account-deletion API because it deletes data; they lack an admin account so admin-console permissions go untested.

**Task:** identify the assumption, exclusion, and untested risk; draft one risk register row.

**Hint:**

- Assumption: staging matches the production build; reconcile build/commit IDs.
- Exclusion: account-deletion API excluded from data-mutating active scanning, with reason and alternative sandbox testing.
- Untested risk: admin permissions may be mis-enforced because neither admin nor non-admin identities tested them; assign owner to provision accounts and set test date.

### Scenario B — Interpreting Pipeline Status

Semgrep reports 0 findings in a package. Logs show the `generated/` directory was skipped; inside it lives code building SQL queries for a new API.

**Task:** can you declare the new API free of SQL injection?

**Hint:** no. Zero-finding conclusions apply only to analyzed code. Record an exclusion or coverage gap for `generated/`, evaluate the cause, adjust scan scope if feasible, or add manual review / dynamic tests. There is no proof yet that the code is vulnerable, yet a risk record is needed if the untested portion carries significant impact.

### Scenario C — Triaging DAST Results

ZAP exits with a success code, yet request logs show only `/login` and a few static assets. The reporter writes “no vulnerabilities found in user APIs.”

**Task:** correct the conclusion and propose next steps.

**Hint:** results apply solely to content the scan reached; post-login APIs are currently **untested**. Inspect the auth context/session, use test accounts with proper roles, provide OpenAPI/endpoints within authorized scope, and re-run. Save actual coverage reports to prevent repeating the mistake.

### Scenario D — Release Gate Review

A release has two untested risks: cross-tenant invoice read access (risking customer data exposure) and an experimental UI holding no sensitive data (not yet exposed to external users). Only one manual testing session remains.

**Task:** propose testing priority without claiming vulnerabilities exist before evidence.

**Hint:** prioritize invoice access control due to impact and sensitive-data surface; specify environment conditions, two tenant accounts, and authorization expectations. The experimental UI still needs an owner, deadline, user-exposure conditions, and re-evaluation mechanism. If releasing before follow-up tests, escalate the risk to authorized approvers per policy.

## 11. Pre-Report Publication Checklist

- [ ] Assets, repositories/URLs, commits or builds, and environments are uniquely identified.
- [ ] Techniques, tools, versions/configs, scan types, and test objectives are listed.
- [ ] Planned scope is distinguished from scope **actually** analyzed or reached.
- [ ] Key assumptions have verification evidence, owners, and review dates.
- [ ] Exclusions specify exact boundaries, reasons, approvers, and expiration dates.
- [ ] Impactful gaps are converted into untested risks with next steps and owners.
- [ ] “0 findings,” “scanner pass,” or “not applicable” are never interpreted as “absolute security.”
- [ ] Findings, false positives, coverage gaps, and accepted risks are kept distinct.
- [ ] Documents and artifacts omit unnecessary passwords, tokens, cookies, or real data.
- [ ] Release conclusions state validity conditions and the authorized decision-maker.

## Key Takeaways

A SAST/DAST result is trustworthy only when readers know **what was tested, how, under what conditions, and where evidence is missing**. Document assumptions to verify the conditions behind conclusions; document exclusions to clarify boundaries; document untested risks so potential impacts are never forgotten. When these records connect to Semgrep, CodeQL, ZAP, manual testing, and CI/CD, teams can make security decisions that are **transparent, accountable, and auditable**.
