# Distributing Scans Across Pre-Commit, Pull Request, Build, and Post-Deploy Staging

## 1. Why Not Run Every Tool at Every Step?

A DevSecOps pipeline can use **Semgrep**, **CodeQL**, and **OWASP ZAP** to detect weaknesses in source code and in the behavior of a running application. However, the three tools require **different inputs, environments, and execution times**:

- **Semgrep** can scan source code quickly against appropriate rules, even before a deployable artifact exists; certain deep modes/analyses have additional requirements.
- **CodeQL** analyzes a source code database created by an extraction process, may require **a build or language-specific configuration**, and generally fits standardized CI environments.
- **OWASP ZAP** requires a **running and reachable application or API** within an authorized scope. Authenticated scanning also needs test accounts/sessions, synthetic data, and an impact-limiting plan.

If you run a time-consuming active DAST suite at **pre-commit**, developers will wait on an environment that may not even exist. If you run SAST only at **release**, easily fixed bugs are caught too late. If you treat ZAP **passive scan** as proof that every dangerous behavior was tested, the pipeline can turn “green” without ever reaching critical APIs. Therefore, checks must be distributed according to **feedback earliness, cost, reliability, scope, and available preconditions**.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The broader goal of the module is to distinguish **SAST** (static analysis) from **DAST** (dynamic testing), choose suitable techniques and tools, read/verify findings, handle false positives, and integrate results into software delivery workflows. This lesson focuses on the operational question: **What should be scanned, where, when, how deeply, and how should results gate delivery?**

### Learning Outcomes

After this lesson, the reader can:

1. Distinguish **pre-commit, pull request, build, and post-deploy staging** by available code/application artifacts.
2. Build an allocation matrix for **Semgrep, CodeQL, and ZAP** by trigger, scope, cost, and detection capability.
3. Design a two-tier model of **fast checks** and **deep checks**, without letting heavy checks block every commit.
4. Distinguish **diff scan, full scan, baseline, scheduled scan, and release-triggered scan**.
5. Apply security gates based on **verified findings, severity, policy, and scan health**, without confusing “0 alerts” with “secure”.
6. Configure **safe DAST scanning** principles: isolated staging, test identities, synthetic data, request caps, and no real emails or payments.
7. Protect **secrets, tokens, SARIF/JSON reports, logs, and evidence**, and scope job/runner permissions.
8. Define owners, completion criteria, regression strategies, and effectiveness metrics to improve the pipeline.

**Safety:** Examples and configurations use **authorized lab repositories/applications only**. Never actively run ZAP active scans against production, third-party systems, or endpoints that process payments, delete data, or send real emails. Pipeline snippets must be checked against specific tool versions and organizational policies before use.

## 2. Four Checkpoints and What Is Available at Each

~~~mermaid
flowchart LR
    A["Developer machine: pre-commit"] --> B["Pull request: change checks"]
    B --> C["CI build: compile, test, package"]
    C --> D["Deploy staging: running API"]
    D --> E["Triage / release decision"]
    A -. "Curated Semgrep rules" .-> A
    B -. "Semgrep + CodeQL per build model" .-> B
    C -. "CodeQL/full SAST + artifact tests" .-> C
    D -. "ZAP passive/active in scope" .-> D
~~~

### 2.1. Input Preconditions

| Checkpoint | Available Inputs | Checks to Prioritize | Do Not Assume |
|---|---|---|---|
| **Pre-commit** | Recently edited files, working tree, developer environment | Lightweight/curated SAST rules, security linting, secret checks if equipped by the organization | Presence of CI secrets, full database, staging app, or active DAST authorization |
| **Pull request (PR)** | Diff, commits, base branch, CI runner, dependencies depending on config | Fast SAST on changes, build-based analysis when infrastructure suffices, authz/unit tests, security review | That diff scan alone covers every path through legacy code |
| **At build** | Full source tree, dependency resolution, build logs, binaries/images | Full SAST/CodeQL extraction, unit/integration security tests, config/artifact verification | That a successful build means an API is reachable for DAST |
| **Post-deploy staging** | Running application artifact, API contract, test accounts and fixtures | ZAP baseline/passive, authenticated DAST, bounded active scan and manual verification | That all targets, roles, tenants, endpoints, or side effects were covered |

“At build” does not necessarily mean **after PR** chronologically: many teams build on PRs and rebuild before release. A CodeQL job can run **directly in a PR workflow** if the required compilation/extraction is available. Proper placement relies on **technical preconditions and feedback needs**, not a rigid sequence imposed on every organization.

### 2.2. Two Key Axes

- **Shift left:** detect issues visible from source/config early; make fixes cheaper and shorten feedback loops.
- **Runtime verification:** prove behavior in a real running environment with sessions, tenants, gateways, TLS, and business state.

“Farther left is always better” is not universally true. An API **BOLA** flaw depending on data and accounts A/B may only be reliably proven via integration tests or staging DAST; a **trust-all TLS client** configuration can be caught pre-commit without starting a server.

## 3. Goal-Based Scan Allocation Matrix

| Check Type | Pre-commit | Pull Request | CI Build | Post-Deploy Staging |
|---|---|---|---|---|
| Fast Semgrep rules on changed sources | **Prioritize** | **Mandatory per policy** | Can rerun | Analysis support only |
| Full-repository Semgrep / large rulesets | Avoid if heavy | Run per resources and baseline | **Prioritize** or nightly | Optional |
| CodeQL analysis/dataflow | Usually unsuitable if build is heavy | **Can run** when setup is reliable | **Well suited** | Never used instead of DAST |
| Unit tests checking inputs/guards | Selective | **Prioritize** | **Mandatory per plan** | App-dependent regression |
| Static config/secrets checks | Lightweight, very early | Sufficient scope | On artifact/deploy config | Runtime verification when needed |
| ZAP passive/baseline | Unsuitable without running app | Only with safe ephemeral preview | Unsuitable before app runs | **Prioritize** |
| ZAP active scan | **Do not run** | Only in isolated authorized preview sandbox | Never run against static build output | **Run selectively, controlled** |
| Authenticated API negative tests | No without data | Integration if test IdP exists | Integration sandbox | **Prioritize**, per account/role |
| Deep/manual business logic review | Local code review | Security review for sensitive changes | Integration support | Scenario-based DAST/manual test |
| Full scheduled security scan | No | May be branch policy | **Nightly/weekly** per policy | **Nightly/pre-release** in suitable environment |

This matrix is an **allocation guide**, not a mandatory rule of Semgrep/CodeQL/ZAP. Resource-intensive scans can run in parallel when runners and caching allow. Do not cram every check into one job merely to display a single “Security Passed” badge.

## 4. Principles for Deciding What to Scan Where

### 4.1. Six Design Questions

For each rule or check type, answer:

1. **Input:** does it need source, a compiled program, a dependency graph, a container image, or a runtime URL?
2. **Latency:** what is the target feedback time in local hooks, PRs, and releases?
3. **Scope:** changed lines, full module, monorepo, API operations, roles/tenants, or all assets?
4. **Evidence:** rule match, taint trace, response, browser execution, side effect, or policy verification?
5. **Impact:** is the check read-only or can it write/delete, call webhooks, rotate tokens, or create data?
6. **Decision:** which rule failures block PRs, trigger triage tasks, or merely report?

A low-cost rule requiring no running environment should move early. A test needing a seeded DB, a dedicated IdP, or a moderator account belongs in **integration/staging** with managed fixtures.

### 4.2. Do Not Confuse Breadth with Depth

| Strategy | Strength | Limitation |
|---|---|---|
| **Diff SAST** | Fast, focuses on newly introduced bugs | May miss legacy paths made reachable by new changes |
| **Full SAST** | Covers whole repository or selected modules | Time-consuming; may surface many legacy findings |
| **CodeQL path analysis** | Models source→sink paths | Depends on database extraction and modeled libraries/frameworks |
| **ZAP passive** | Minimal state mutation since it analyzes existing traffic | Cannot prove bugs requiring payloads, logins, or workflows |
| **ZAP active** | Sends requests probing runtime behavior | Risks side effects; needs scope, quotas, and cleanup |
| **Targeted manual test** | Verifies business logic and object/tenant boundaries clearly | Labor-intensive with limited repeatability |

Do not use **alert count** as the sole metric. A 20-second scan reporting 0 alerts on anonymous routes may be far less valuable than a 5-second integration test confirming **user B cannot read user A's order**.

## 5. Pre-Commit: Lightweight Checks, Immediate Feedback on the Developer Machine

**Pre-commit** runs before creating a commit locally or via a git hook. It fits catching dangerous code patterns early that are **deterministic, fast, and have acceptable noise**. The goal is helping developers fix bugs before opening a PR, not recreating a full security pipeline on every personal laptop.

### 5.1. What to Do

- Run **Semgrep** with approved rules for the project's languages, prioritizing high-signal patterns such as **hard-coded credentials, uncontrolled command execution, disabled TLS verification, and unsafe deserialization** when rules apply.
- Run lightweight linters/config checks and **selected unit tests** if response time stays acceptable.
- Keep **rule IDs, pinned versions, and ignore policies** consistent between developers and CI.
- Provide developer guidance explaining **rule message, affected code, and how to fix**, not just an exit code.
- Never make pre-commit depend on **staging IdP, a ZAP proxy, corporate intranet, or production tokens**.

### 5.2. What Not to Do

- Do not automatically launch **active DAST** against a shared host on every developer commit.
- Do not require **full CodeQL extraction** on every commit if the project build is huge and developer machines lack resources.
- Do not embed **staging/production credentials** into git hooks or developer configs.
- Do not turn every heuristic warning into a hard block without waivers/reviewers; developers will start **disabling hooks** to get work done.
- Do not treat the ability to **bypass local hooks** as a flaw in the workflow: **server-side CI must still enforce** mandatory policies.

### 5.3. Example Local Semgrep Command on Lab Code

Suppose the team maintains an **approved local rule set** in a project configuration directory, such as **security-rules/**. Illustrative command:

~~~bash
semgrep scan --config security-rules/ .
~~~

This is a **generic syntax example**, not a claim that `security-rules/` exists in any real module or works across every version. Verify the Semgrep version, languages, ignore rules, and config connectivity requirements before putting it in a hook. A wrapper script can scan only staged/changed files per tool and repo mechanisms, provided it handles **renames, deletions, spaces in paths, and staged vs working tree**.

### 5.4. Check Staged Content or Working Tree?

A **Git pre-commit hook** fires before the commit is recorded, yet a scanner reading the **working tree** sees content **not yet added with `git add`**, differing from the staged snapshot about to be committed. This can cause:

- Reporting findings in content that is not part of the commit.
- Missing findings in the staged version when the working tree file differs.
- Non-reproducible results between developer machines and CI.

If a check depends on **the exact committed content**, use hook/scanner mechanisms that inspect staged files or construct a temporary index checkout in a trusted flow. **Never silently overwrite, auto-stash, or reset user changes.** CI must still run on the actual commit.

### 5.5. A Qualitative Rule Pattern for Pre-Commit

| Finding | Suggested Local Handling | Note |
|---|---|---|
| Secret-shaped key/token added to source | Warn/block per policy, verify, and rotate if it is a real secret | Secret scanning is an auxiliary layer, not a SAST replacement |
| `verify=False` enabled in production HTTPS client | Block or require reviewer | Account for test-only cases and custom trust bundles |
| Low-confidence Semgrep rule on custom SQL sink | Warn and flag for PR triage | Do not force devs to immediately fix unverified hypotheses |
| Test or parser fails to run due to missing environment | Surface setup failure; never assert clean | Onboarding documentation and CI backstop |

### 5.6. Good Pre-Commit Output

A message should answer:

~~~text
Rule: training.tls-client-verify-disabled
File: src/main/java/lab/ApiClient.java
Location: method createClient()
Why: TLS hostname/certificate verification may be bypassed.
Suggested action: use approved trust manager and hostname verifier.
Status: review required; not proof of exploit.
Docs: internal rule guidance
~~~

**Pre-commit is a feedback point, not the final trust boundary.** After commit, CI must enforce mandatory rules on the source recorded in version control.

## 6. Pull Request: Prioritize New Changes and Change-Induced Risks

PRs are the right place to **comment on findings, run unit/integration tests, and block merges per policy**. They are also where code reviewers understand **why logic changed**, unlike full-scan reports lacking diff context.

### 6.1. Checklist for PR Security Scans

| Item | Goal |
|---|---|
| Commit SHA and base ref | Identify the exact diff under test |
| Language/module inventory | Do not drop new files or modules |
| Version-pinned Semgrep ruleset | Stable, auditable results |
| CodeQL analysis when needed | Supplement with dataflow/semantic analysis |
| Unit tests for validation/authorization | Prove new guards are not broken |
| Policy baseline | Distinguish pre-existing issues from PR-introduced ones |
| Changed paths and dependent modules | Avoid missing legacy paths affected indirectly |
| Scanner exit/diagnostics | Never turn “green” when a tool errors |
| Owned review/suppressions | Do not ignore findings simply because alerts are numerous |

### 6.2. Distinguish Changed-Lines Scan from Changed-Behavior Scan

Example PR code change:

~~~java
// Before change: API did not pass external input to this function.
String value = internalConstant;
queryService.search(value);

// After change: request input enters the legacy function.
String value = request.getParameter("q");
queryService.search(value);
~~~

The **weak SQL sink** may sit in an unchanged file while the PR adds only a **new source in the controller**. A finding filter limited **strictly to newly added lines** may stay silent on the old sink, even though the PR just made a new source→sink path reachable. Therefore:

1. Scan the diff for fast feedback.
2. Run appropriate **dataflow/full analysis** for affected modules.
3. Review **dependency paths and new public entry points**, not only modified lines.
4. If a PR modifies a shared library, check every critical consumer from the inventory.

### 6.3. Baselines Help Manage Debt but Must Not Hide New Bugs

A project may have 100 historical findings. An immediate “block any High before merge” rule can be impractical before triage. One approach:

- Maintain an **owned, timestamped baseline** recording old findings and their status/exceptions.
- Focus the PR gate on **new or escalated findings**, with specific rules for high-risk surfaces.
- Keep a **remediation backlog for legacy findings** and scheduled full scans so they do not linger forever.
- When rule engines change and emit more alerts, separate **coverage/rule changes** from code regressions.
- A baseline grants no immunity when **asset exposure changes** or an old issue becomes reachable.

**Never assume “pre-existing” means safe.** A PR exposing an API to the Internet can raise the impact of an old bug even when the buggy line never changed.

## 7. Pull Request: Coordinating Semgrep and CodeQL to Complement Each Other

### 7.1. Semgrep on PRs

A PR SAST job should:

1. Verify **checkout of the exact PR commit and branch/base**.
2. Load a **reviewed ruleset** with version pinning and an upgrade policy.
3. Scan changed files or modules depending on size; maintain a **periodic full-scan policy**.
4. Collect **rule ID, file, line, message, severity, and scan status**.
5. Compare against baseline by fingerprint/semantic location where supported.
6. Route **significant new findings** to triage without auto-marking them confirmed.
7. Store artifacts with **controlled permissions**; avoid leaking source/secrets broadly.

Example command on lab CI source:

~~~bash
semgrep scan --config security-rules/ --json --output semgrep-results.json .
~~~

This is an **illustrative command assuming a local ruleset exists**. It does not inherently scan diffs or wire up PR comments; identifying **new findings** may require Semgrep platform or custom CI logic. The workflow must inspect **exit codes, diagnostics, skipped files**, and parseability rather than merely counting JSON elements.

### 7.2. CodeQL on PRs or Builds

**CodeQL** can have different database/extraction requirements across languages:

- Some languages can be analyzed on a path **without requiring a manual build** under supported conditions.
- For **Java/Kotlin, C/C++, and compiled projects**, extraction/build must match language, mode, and tool versions; missing dependencies or broken builds cause poor coverage.
- In a **monorepo**, a CodeQL database/job may cover only part of the project if the build command is incomplete.
- **Dataflow** queries can expose paths from new sources to old sinks, complementing diff Semgrep signals.

There is no universal rule that “CodeQL may run only after build completion” for all languages. The core requirement is that **analysis receives complete inputs and proper build/extraction**. If runners and timing allow, run it directly on PRs; if heavy, place it in CI build/nightly and clearly define **which gates block merge vs release**.

### 7.3. Decision Diagram for Running Deep Analysis in PRs

~~~mermaid
flowchart TD
    A["PR opened/updated"] --> B["Fast Semgrep + unit security tests"]
    B --> C{"PR touches authn/authz/input parser/query/crypto?"}
    C -->|Yes| D["Prioritize dataflow/full module analysis"]
    C -->|No| E["Policy scan + nightly full scan"]
    D --> F{"CodeQL extraction complete and runner available?"}
    F -->|Yes| G["CodeQL analysis in PR"]
    F -->|No| H["Analysis in CI build + policy hold if mandatory"]
    E --> I["Triage new findings and scan health"]
    G --> I
    H --> I
~~~

**This is a design diagram**, not guaranteed automated classification. If a PR modifies **dependencies, IAM policies, gateway routing, or shared libraries**, risk can propagate across modules even without “auth” in filenames.

### 7.4. Never Auto-Convert Confidence into Verification Status

| Field | Purpose | Must Not Infer |
|---|---|---|
| Semgrep rule severity | Rule level / reporting label | Vulnerability was exploited |
| CodeQL precision | Expected query accuracy | Path is reachable at runtime |
| ZAP Risk/Confidence | Alert rule level and plugin confidence | Automatic business severity / TP |
| Internal verification status | How far review/reproduction progressed | Fix is deployed |
| CI gate outcome | Policy decision at that build | Guarantee that the whole app is bug-free |

A **High severity, Low confidence** alert may merit **early triage** in sensitive areas; never report it as a **confirmed exploit**. Even a finding confirmed in source needs **deployed artifact and regression checks** before closing.

## 8. PR Security Tests: Testing Security Functions Near Source

Not every vulnerability is best found by a scanner. **Unit/integration security tests** can run in CI directly on PRs when proper fixtures exist.

### 8.1. What Should Be Tested at PR?

| Control | Corresponding Test | Why Run Early? |
|---|---|---|
| Input validation | Accepted/rejected values per schema | Fast, few dependencies |
| Output encoding | HTML/JSON/URL context unit tests | Catches regressions before the browser |
| Authorization guard | User lacking scope/role is denied | Easy to drive with mock principals |
| Object-level policy | A reads A, B cannot read A | Needs test DB fixture yet relatively cheap |
| Token validation | Wrong issuer/audience/exp/nbf fixtures | Works well with a dedicated test issuer/cert |
| Secure HTTP client | Wrong CA/hostname cert is rejected | Lab TLS server requires no production |
| Query parameterization | Input bound as data, not concatenated into SQL syntax | Provable in repository tests |
| Headers/cookie config | Enforce header contracts per profile | Complements staging DAST |

### 8.2. Do Not Push Tests Creating Real Side Effects into PRs

Testing **POST /payments** or **DELETE /users** must use **mock services/test doubles, isolated databases, fake event sinks**, or official owner-approved sandboxes. Never configure external contributors' PRs to hit live billing/email services. Enforce **cleanup, idempotency, quotas, and test-account scoping**.

### 8.3. Example BOLA Policy Integration Test

~~~python
# Illustrative pytest pseudocode: run only against lab API and synthetic data.
def test_user_b_cannot_read_user_a_order(api_lab, token_a, token_b):
    order_a = api_lab.create_synthetic_order(owner="user-a-lab")
    try:
        own = api_lab.get_order(order_a.id, token=token_a)
        assert own.status_code == 200
        assert own.json()["id"] == order_a.id

        other = api_lab.get_order(order_a.id, token=token_b)
        assert other.status_code in (403, 404)
        assert "synthetic-private-field-a" not in other.text
    finally:
        api_lab.delete_synthetic_fixture(order_a.id)
~~~

Objects **api_lab, token_a/token_b** are provided by the test harness/lab IdP; this snippet **does not run standalone**. Asserting **403/404** depends on the API contract; what matters is **no private data leak and no unauthorized side effect**. Tests must confirm token B is valid and the fixture exists—otherwise a 401 from an expired token proves nothing about object authorization.

## 9. CI Build: Where Dependency Graph, Compiled Code, and Artifacts Exist

At the build step, the runner can **check out the approved commit, resolve dependencies, compile/test, and produce JARs/images**. Having more context than pre-commit, this step suits **full/static/dataflow analysis** and artifact-bound security regression checks.

### 9.1. Tasks That Belong Here

- **Full Semgrep** or high-priority rules across the defined module scope.
- **CodeQL database creation/extraction + analysis** where required by project/language.
- **Unit/integration security tests** against locked dependency environments.
- **Dependency and SBOM analysis** if the software governance pipeline has suitable tools; this complements rather than replaces SAST/DAST.
- **Build/deploy configuration checks** such as debug profiles, feature flags, HTTP/TLS verification, and secrets exposure.
- **Store provenance:** commit SHA, artifact/image digest, tool/rule/query versions, dependency manifests.
- **Separate product artifacts** from scanner/report artifacts; never bake test secrets into release images.

### 9.2. A “Green” Build Is Insufficient to Claim Full SAST

A CodeQL job can exit 0 yet miss modules if:

- A Java project builds only one submodule, missing the API service.
- A monorepo has source in an unincluded directory.
- The build uses a profile different from production.
- Database extraction warns of missing files or compiled units.
- Language and query-pack versions are incompatible.
- CI skips jobs due to misconfigured cache or hook conditions.

Therefore, scan health must check **which files, modules, and languages were actually analyzed**, not just **final command success**.

### 9.3. Distinguish Build Artifacts from Deployments

A Docker image containing application code **does not automatically serve HTTP requests** until started with env vars, networking, secrets, and backing services. Distinguish:

~~~text
Source commit
   ↓
SAST / CodeQL / tests
   ↓
Build artifact (jar / image)
   ↓
Sign/registry/provenance if required by workflow
   ↓
Deploy ephemeral/staging
   ↓
Runtime API/DAST with real tested config
~~~

Environment variables such as **issuer/audience, auth modes, CSP, gateway routes, and database permissions** can change behavior post-deploy even with identical source. Staging DAST must bind to a specific **image digest and deployment configuration**.

### 9.4. Comparison of CodeQL Scheduling Options

| Option | Strength | Watch Out For |
|---|---|---|
| Run on every PR | Early feedback, fits merge gate | Builds can be slow; requires standardized runners |
| Run in post-merge build | Analyzes integrated artifact | Issues found post-merge; requires a release gate |
| Run nightly/weekly | Deeper query packs with clear quota | Late findings; requires SLAs and owners |
| Run on release candidates | Matches exact pre-release build | Does not replace earlier continuous checks |

The usual solution is **two tiers**: fast enough checks on PRs combined with deep/full analysis at build and on schedule. No single schedule fits every language and repository size.

## 10. Binding Scan Results to Immutable Artifacts

If Semgrep runs on **commit A**, CodeQL on **commit B**, and ZAP against an image built from **commit C**, triage can mislink evidence:

~~~text
SAST source commit:          a1b2c3
CodeQL source commit:        d4e5f6
Staging image source commit: g7h8i9
~~~

When versions differ, explicitly document which revision each piece of evidence covers. Ideal flow:

1. Embed **source commit SHA** into the build artifact.
2. Record **image digest** (unlike mutable tags that can be repointed).
3. Record **dependency lockfile/build profile** and security configuration version.
4. Deploy the built artifact rather than silently rebuilding from different source.
5. Use **deployment ID** so ZAP tests the exact revision.
6. Attach **scan ID, timestamp, target, and role** to reports.
7. Triage findings with **source paths, runtime routes, and assets** from the same or explicitly linked builds.

A rule disappearing from a new source-commit scan **does not prove staging is fixed** if the running image is still an older version.

## 11. Post-Deploy Staging: Preconditions for Meaningful DAST

**DAST** observes a **running** application over HTTP/API/browser or related protocols. For **ZAP**, staging steps should start only when:

- The lab/staging app is reachable at an **authorized host/path/port**.
- Backing services, database fixtures, test IdP, DNS/TLS, and gateway are ready.
- Test accounts cover required **roles, scopes, and tenants** for selected operations.
- No real user data or live side-effecting systems sit in test scope.
- An **API specification/route inventory** exists distinguishing read-only vs write endpoints.
- **Rate limits, concurrency caps, timeouts, stop conditions, and cleanup** are configured.
- An **egress allowlist** prevents following redirects or URLs outside authority.
- **SCAN_FAILURE/PARTIAL** reporting triggers if authentication or fixtures fail.

### 11.1. Three Dynamic Testing Levels

| Level | Method | Purpose | Constraint |
|---|---|---|---|
| **D0 — Health/API discovery** | Verify build, routes, identity, and read-only fixtures | Confirm scanner can see functionality | Never mark security pass from health status |
| **D1 — Passive/baseline ZAP** | Proxy/API import, inspect requests and passive alerts | Headers, cookies, indicators/misconfigurations | Does not prove injection or full object auth |
| **D2 — Targeted active/logic tests** | Approved ZAP active rules and API test client with fixtures | Test injection, auth/authorization behavior | Needs sandbox, quota, side-effect protection, cleanup |

Labels **D0–D2 are illustrative lesson conventions**, not an official ZAP scale. A team can run ZAP baseline on a PR preview if an isolated environment is provisioned; it need not wait for long-lived staging.

### 11.2. Why Preflight Authentication Before ZAP?

Suppose ZAP imports 120 OpenAPI operations yet the test token expired. The scanner sends 500 requests and gets mostly **401s**. Having zero SQLi/XSS alerts does not mean the API is safe: protected routes **never reached business logic**.

Therefore, run a **positive baseline**:

~~~text
Environment: isolated-staging
Deployment ID: release-candidate-lab-17
Identity: support-user-lab
Token scope: reports:read
Operation: GET /lab/reports/fixture-1
Expected: response contains exact authorized synthetic report
Observed: matching subject/tenant and fixture
Authentication preflight: PASS
~~~

Only afterward run negative tests with other roles/tokens. If preflight fails, status must be **AUTH_SETUP_FAIL** or **BLOCKED**, never “0 vulnerabilities”.

### 11.3. Seeding Test Data and Cleanup

A test plan should include:

~~~text
scan_id: sast-dast-staging-lab-2026-12
environment: isolated-staging
owned_test_accounts: user-a-lab, user-b-lab, admin-lab
synthetic_records: order-a-1, order-b-1, comment-1
allowed_hosts: api.staging.lab.example.test
allow_write_endpoints: only /lab/fixtures with fake dependencies
blocked_actions: payment, real email, deletion of shared data
request_budget: defined by environment owner
cleanup: revoke lab sessions, remove fixtures, verify queue/index/cache
report: redacted logs and test outcomes
~~~

This is a **hypothetical plan**, not a tool configuration. Perform cleanup via approved fixture APIs rather than deleting real data or bypassing permissions to clean up.

## 12. ZAP Baseline, Passive, and Active: Implementing Them Properly

### 12.1. Passive/Baseline Is a Starting Point, Not a Final Verdict

The **ZAP passive scanner** inspects HTTP messages already generated; it can spot cookie attributes, missing security headers, or sensitive data in responses per plugins. If the proxy/browser never visits an endpoint or fails to log in, **passive scanning never sees that traffic**.

A baseline-style automation run can:

1. Load the API contract or crawl read-only routes within scope.
2. Send requests via ZAP/proxy using granted test identities.
3. Collect passive alerts with **rule/plugin ID, risk, confidence, and evidence**.
4. Compare responses/HTTP statuses against expected behavior to verify **coverage**.
5. Store reports with secrets handled safely.

**Do not treat every passive warning as a confirmed vulnerability.** A cookie lacking `Secure` might not be a session cookie; a missing header might be injected at another edge, so inspect the exact response.

### 12.2. Active Scan Only Approved Endpoints

**Active scanning** sends mutated requests and can cause side effects, even over HTTP GET in poorly designed APIs. Before enabling:

- Maintain a **URL/operation allowlist**, not just a wildcard domain.
- Define an **approved plugin/rule policy**, blocking high-impact test groups.
- Ensure **test fixtures**, isolated accounts, and state restoration exist.
- Use **fake mail/payment/webhook/event sinks** with zero external impact.
- Cap **request rate, concurrency, max duration, and error thresholds**.
- Never auto-follow redirects out to external IdPs/partners.
- Assign an owner and **stop conditions** if 5xx/latency spikes or unexpected data appears.

An active scan blocked by **403 from a WAF** or a lost session does not prove the API resists payloads; triage **WAF/identity/role/coverage**.

### 12.3. Distinguish ZAP from Business-Logic Scripts

ZAP handles many HTTP rules well, yet does not inherently know:

- Whether **order-1** belongs to user A or user B.
- Which OAuth scope authorizes a write action.
- Business workflow state such as “only approve uncancelled orders”.
- Which emails/webhooks are permitted in the lab.
- Which GraphQL fields require higher privileges on the same `POST /graphql` endpoint.
- Which WebSocket subscriptions are private.

Combine **API integration/negative tests** using A/B fixtures, roles, and approved data alongside ZAP. Never let ZAP alert count represent complete business-logic coverage.

## 13. Distinguishing Triggers: Commit, PR, Merge, Schedule, and Release

Security jobs should not rely solely on one “every push” trigger when costs and constraints differ.

| Trigger | Suitable Work | Caution |
|---|---|---|
| **Local pre-commit** | Fast Semgrep, lint, selective tests | Hooks can be bypassed; keep sensitive secrets out of local machines |
| **PR opened/updated** | Diff/full SAST per policy, CodeQL if feasible, unit integration tests | Fork PRs have a separate trust boundary |
| **PR merged/main branch** | Full scan/baseline tracking, build artifact, update finding backlog | Do not deploy critical bugs past release gates |
| **Release candidate/build artifact** | CodeQL/full static/config checks with provenance, artifact tests | Distinguish newly changed source from the image under test |
| **Deploy preview/staging** | ZAP baseline/passive, API auth/role tests, targeted active scan | Requires allowlists and isolated test environments |
| **Nightly/weekly** | Deeper full scans, expand coverage, analyze new rules and remediation regressions | Separate findings caused by code, rules, or environment drift |
| **Manual security review** | Business logic, sensitive routes, auth design, hard triage | Constrain scope/impact; record evidence and owners |

### 13.1. Situations Requiring Escalated Scanning

Not every PR needs identical cost. Increase coverage when modifying:

- **Authn/authz**, token issuer/audience, sessions, or key/trust stores.
- **Input parsers**, serializers, file uploads, SQL/ORM/NoSQL query builders.
- **Routing, GraphQL resolvers, WebSocket handlers, API gateways**.
- **Admin functions, tenant boundaries, object ownership, billing/email workflows**.
- **Shared libraries**, dependency policies, or base images.
- **Framework versions, rule packs, security configuration, ingress/TLS**.
- Areas with **recent incidents, newly confirmed findings, or regressions**.

Note: “no sensitive files were modified” does not prove low risk. A small route-config edit can open access to an old sink. Escalation triggers must be documented and tested.

### 13.2. Nightly Full Scans Must Not Excuse Skipping PR Gates

Nightly scans enable deeper checks yet introduce delay. If the organization requires **not merging code with known blocking flaws**, PRs still need a baseline check set. Conversely, PR-only scans miss legacy debt, threat-model shifts, new parsers, and diff-unrelated routes; nightly/full is a complementary layer.

## 14. Parallelizing Pipelines to Cut Feedback Time

Pipelines need not run every task sequentially. Many steps can run in parallel on the same commit:

~~~mermaid
flowchart TD
    A["PR commit SHA"] --> B["Fast Semgrep + lint"]
    A --> C["Unit & authorization tests"]
    A --> D["CodeQL/extraction when runners suffice"]
    A --> E["Build artifact"]
    E --> F["Authorized ephemeral test deployment"]
    F --> G["Authenticated DAST preflight"]
    G --> H["ZAP passive + targeted active policy"]
    B --> I["Aggregate security result"]
    C --> I
    D --> I
    H --> I
    I --> J["Triage, coverage and gate decision"]
~~~

### 14.1. Critical-Path Estimation Example

Suppose (illustrative only):

| Job | Illustrative Duration | Dependency |
|---|---:|---|
| Fast Semgrep | 1 min | Checkout |
| Unit tests | 3 min | Checkout |
| CodeQL analysis | 12 min | Build/extraction |
| Build artifact | 6 min | Checkout |
| Deploy preview + test data | 4 min | Artifact |
| DAST baseline | 5 min | Preview |
| DAST targeted active | 10 min | Preview, safety preflight |

Running sequentially creates a long feedback loop. Instead:

- Run Semgrep + unit tests + CodeQL in parallel where runners permit.
- Start preview deployment immediately after artifact build completes.
- Restrict deep active DAST to **release candidates/scheduled runs** rather than every minor PR.
- Place **gates at appropriate decision points** without dropping mandatory jobs merely for speed.

Durations illustrate tradeoffs only and **are not benchmarks** for the three tools. Actual timings depend on repository size, rule counts, caching, API size, test data, and infrastructure.

### 14.2. Avoiding Bad Caching

Caching dependencies, CodeQL artifacts, or scan results saves time but must bind to:

- Relevant **commit or input content**.
- **Tool and query/rule versions**.
- **Build commands, compiler, language mode, dependencies**.
- **Configuration and project/module set**.
- **Platform/runner** when results depend on environment.

Never use an old scan report to gate **new source** simply because the branch name matches. Never cache **tokens/secrets/active sessions** in artifacts readable by other jobs.

### 14.3. Eliminating Flakiness Instead of Disabling Tests

Common flakiness causes: expired tokens, shared staging environments, colliding data fixtures, rate limits, network proxies, backend cold starts, or time-based policies. Fixes:

1. Assign a unique **scan_id** and isolated fixture namespace.
2. Run readiness/authentication preflight.
3. Use an isolated **test issuer/client identity** per run when needed.
4. Limit concurrency and define retries for **infrastructure errors**, never infinite retries to mask findings.
5. Collect redacted diagnostics and classify errors.
6. Clean up fixtures after both successful and failed runs.
7. Record **flaky/setup failures** separately from security failures.

## 15. Security Gate Maturity Model

Not every team can block every alert on day one. A practical progression:

| Level | Model | What to Avoid |
|---|---|---|
| **Observe** | Run scanners, collect baselines, measure coverage and FP | Reporting scanner green when failing or unexecuted |
| **Triage-first** | New High/Critical alerts get owners and verification deadlines | Letting alerts pile up indefinitely |
| **Block confirmed** | Block verified issues exceeding policy | Ignoring unverified alerts in critical areas |
| **Risk-aware release** | Factor priority, exposure, assets, approved exceptions, regressions | Using one default severity number for every decision |
| **Adaptive coverage** | Tune depth by changed paths/risk plus periodic full scans | Inflating reported scan scope |

### 15.1. At Least Two Independent Gate Types Are Required

**Gate A — Scan health:**

- Tools ran with expected versions/configs and **completed**.
- SAST read all mandatory sources/modules.
- DAST authenticated with expected accounts/roles and **exercised mandatory operations**.
- Artifacts/reports parse cleanly, not missing or unuploaded.
- Side-effecting tests completed cleanup per policy.

**Gate B — Security finding policy:**

- Any unfixed **confirmed issue** exceeding policy without an approved exception?
- Any **new high-impact alert** requiring urgent triage per policy?
- Does any **false positive** have supporting evidence and review?
- Does any **risk acceptance** have a valid owner, scope, and expiration?
- Has the fix passed regression on the exact build/asset?

A pipeline with **0 security findings and scan-health FAIL** must not PASS. A pipeline with **1 confirmed High** may block even when every tool job succeeded.

### 15.2. Proposed Status Set

| Status | Situation | Action |
|---|---|---|
| **PASS** | Required checks/coverage met; findings comply with policy | Allow proceeding within tested scope |
| **SECURITY_FAIL** | Verified violation without remediation or valid exception | Block per policy; create/prioritize remediation |
| **NEEDS_TRIAGE** | New alert needs verification; may carry a policy hold | Assign reviewer and due date |
| **SCAN_FAILURE** | Tool job error / extraction failed / corrupt report | Fix job; never report safe |
| **AUTH_SETUP_FAIL** | DAST failed to reach protected routes | Fix identity/role/session and rerun |
| **PARTIAL_COVERAGE** | Missing required endpoints/files/modules/roles | Do not pass if mandatory scope missing; record gap |
| **CLEANUP_FAIL** | DAST fixtures/test credentials persist past policy | Halt/contain lab; assign cleanup owner |
| **RISK_ACCEPTED** | Real finding with unexpired authorized owner exception | Track exception; do not relabel FP |
| **FIX_PENDING_VERIFY** | Patch merged yet not deployed/verified | Keep issue open until regression passes |

These are **illustrative internal conventions**, not native statuses across every CI vendor. Pipelines should map them consistently to **job conclusions, ticket dispositions, and release approvals**.

### 15.3. Separate Severity, Confidence, and Verification

~~~text
Finding:
  rule_severity: High
  tool_confidence: Medium
  verification_status: NEEDS_VERIFICATION
  remediation_status: NOT_STARTED

Pipeline:
  scan_health: PASS
  coverage: PASS
  release_decision: NEEDS_TRIAGE / HOLD according to policy
~~~

Never interpret **High severity = confirmed exploit** or **tool confidence high = fixed**. Triage and release are separate evidence-based decisions.

## 16. Handling Fork PRs and Untrusted Code

**PRs from contributors or forks** can contain untrusted workflow files or build scripts. If CI executes that code with **deployment tokens, vault secrets, registry credentials, or elevated cloud roles**, attackers can exfiltrate credentials or alter environments even during a “security scan”.

### 16.1. Trust Boundary Rules

- **Never grant production/staging secrets by default** to workflows directly executing untrusted PR code.
- Use **read-only checkouts and minimal-privilege tokens** for PR SAST jobs where possible.
- Never use **high-privilege workflow events** to check out and run unreviewed PR code with secret access.
- Allow **DAST preview deployments** from PRs only with proper isolation, per-PR credentials, network egress limits, and ephemeral data.
- Separate jobs that **read scan artifacts** from jobs that **deploy or comment with write tokens**.
- Never let a PR-modified file alter **security gate policy, trusted rulesets, or allowlists** and then be accepted by a privileged job.
- Control **third-party actions/tools**, pin versions/digests per policy, and restrict permissions.

### 16.2. Example Permission Separation Model

~~~text
Untrusted PR job:
  repository read
  run approved SAST / tests in isolation
  write restricted scan artifact
  no staging/cloud secrets
  no production credentials

Trusted post-review job:
  reads approved artifact and commit identity
  may comment PR with limited token
  may deploy ephemeral preview with scoped credentials
  audit approval and permission boundary
~~~

This is a **logical pattern**, not the default permission model of any CI vendor. Never assume “runs in CI” equals trusted code. Especially avoid publishing scan reports containing **secrets or tokens** back to external PR authors.

## 17. Per-PR Preview Environments: Opportunities and Risks

A dedicated preview environment per PR allows running **DAST earlier** than shared long-lived staging. However:

| Advantage | Constraint |
|---|---|
| Same build as the PR | Requires clear artifact provenance and deploy status |
| Catches runtime bugs pre-merge | Requires isolated IdP/test accounts and network isolation |
| Easy per-PR cleanup | Must revoke/delete DBs, queues, caches, tokens, and preview URLs |
| Can run read-only ZAP for UI/API | Must not follow redirects or call out-of-scope partners |
| Tests multiple roles/tenants | Fixtures must be per-PR, never shared sensitive data |

### 17.1. Criteria for Enabling Preview DAST on a PR

Not every PR needs a preview. Policies can trigger previews when modifying:

- **Public API routes, authentication, admin/tenant access**.
- **Form rendering, uploads, output encoding, or headers**.
- **Gateway configs, TLS, cookies, OAuth flows**.
- PRs carrying a **manual security label** after review.
- **Release candidates** needing behavior verification.

If previews are unavailable or disallowed for untrusted PRs, run DAST in **post-merge staging** and enforce a release gate blocking launch until required evidence arrives.

### 17.2. Preview Cleanup Handling

Teardown must go beyond deleting a URL: clean up **test sessions, account tokens, DB records, queues, fake mail sinks, search indexes, object storage, temporary secrets, and artifacts** per policy. If cleanup cannot be confirmed, report **CLEANUP_FAIL/PARTIAL** and alert the owner rather than assuming the preview vanished.

## 18. CI Workflow Design Example: Concrete Enough to Implement, Without Pretending to Be Executed

**GitHub Actions, GitLab CI/CD, Jenkins, and Azure Pipelines** differ in syntax, permissions, and secrets mechanisms. Do not learn SAST/DAST by copying a YAML file and assuming it automatically guarantees permissions, target scope, and clean environments. Start from the **dependency graph** and **each job's security contract**.

### 18.1. Platform-Neutral Blueprint

~~~yaml
# PSEUDOCODE - NOT a directly runnable workflow.
pipeline: security-validation
on:
  - pull_request
  - merge_to_main
  - nightly
  - staging_deployed

jobs:
  fast_sast:
    input: exact_commit
    tools: [semgrep-curated-rules]
    scope: changed_modules_plus_security_sensitive_dependencies
    output: semgrep_report_and_scan_health

  security_unit_tests:
    input: exact_commit
    tests: [input_validation, authorization, output_encoding]
    output: results_and_fixture_cleanup

  build_and_codeql:
    input: exact_commit
    requires: [compiler, locked_dependencies]
    tools: [codeql, full_semgrep_if_required]
    output: [artifact_digest, codeql_sarif, extraction_coverage]

  deploy_isolated_staging:
    requires: [build_and_codeql]
    environment: restricted_staging
    output: [deployment_id, approved_base_url]

  authenticated_dast:
    requires: [deploy_isolated_staging]
    tools: [zap_passive, approved_targeted_active_tests]
    auth: lab_only_short_lived_identity
    tests: [positive_auth_baseline, role_and_object_negative_cases]
    safety: [endpoint_allowlist, rate_cap, no_real_side_effects]
    output: [zap_report, test_assertions, route_coverage, cleanup_status]

  security_gate:
    requires: [fast_sast, security_unit_tests, build_and_codeql, authenticated_dast]
    policy: [scan_health, coverage, confirmed_findings, pending_triage, approvals]
    output: release_decision_with_reason
~~~

This is **conceptual YAML**, not executable GitHub Actions syntax or a ZAP automation file. It does not provision runners, network allowlists, test IdPs, or secrets managers. When implementing, translate into exact platform syntax, pin tool/action versions, configure permissions, and add error/artifact-integrity checks.

### 18.2. Trigger-Branching Example

~~~text
Local pre-commit:
  semgrep-curated + local quick tests
  feedback: developer
  authority: advisory/local; CI backstop required

Pull request:
  fast Semgrep + CodeQL when feasible + security unit tests
  feedback: PR checks + review comments
  gate: new/unaccepted policy violations + scan health

Main/release build:
  full SAST/query suites + reproducible artifact tests
  feedback: issue tracker + release team
  gate: artifact identity + scan completeness + finding policy

After isolated staging deployment:
  DAST preflight -> ZAP passive -> targeted active -> cleanup
  feedback: evidence, route/role/asset coverage
  gate: runtime policy + cleanup + staging build identity

Nightly/scheduled:
  deeper full scans + rule updates + regression
  feedback: backlog and risk owners
  gate: scheduled result policy and escalation
~~~

Governance must clearly distinguish **PR merge gates** from **release gates**: a PR might be allowed to merge a low-impact finding awaiting triage, yet **not be allowed to release** if that finding is a release blocker. That is a policy decision with an owner and deadline, not a tool default.

## 19. Minimal GitHub Actions Example for the Fast SAST Tier

The workflow below illustrates only the **fast Semgrep tier** in a hypothetical lab repository that already holds rules in **security-rules/**. It **does not replace CodeQL and DAST jobs**. Action/permission syntax depends on the platform version in use, so checkout is expressed via **an organization-pinned execution step** rather than asserting a specific latest action tag.

~~~yaml
# STRUCTURAL TEMPLATE - requires adding pinned checkout action and
# Semgrep installation before running. DO NOT run as-is.
name: fast-sast-lab
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout trusted source revision
        run: echo "Replace with organization-approved pinned checkout step"
      - name: Setup pinned Semgrep runtime
        run: echo "Replace with approved container/tool installation"
      - name: Scan curated rules
        run: semgrep scan --config security-rules/ --json --output semgrep-results.json .
      - name: Validate scan and route result to report/gate
        run: echo "Implement scanner exit, parsed report, coverage and policy checks"
~~~

**Do not deploy as-is:** checkout/setup are placeholders to avoid mismatched action versions or unpinned code execution. A real version must:

- Check out the exact **PR merge commit or head SHA** per policy.
- Use minimal permissions and **never inject production secrets** into untrusted PRs.
- Install/pin Semgrep; verify the ruleset exists and the engine supports target languages.
- Preserve **exit status** and diagnostics even when no report is emitted; never let a job pass because a stale output file exists.
- Parse and store reports securely; route findings to triage/policy gates rather than **echo**.
- Enforce timeouts and a **distinct failure state** for heavy scans instead of silently skipping.

### 19.1. Do Not Hide Signals with `continue-on-error`

Some CI systems let a job stay “successful” when a command fails. That can be a temporary **observe-only** policy, yet must be **recorded explicitly**:

~~~text
Scanner execution: FAILED
Finding evaluation: NOT_AVAILABLE
Release gate: BLOCKED / policy exception required
CI transport job: may continue to collect diagnostics
~~~

If continuing execution to upload logs, **the aggregate gate must know the scan failed**. Never convert “scanner exited with error” into “no High findings found”.

### 19.2. Never Fetch Unreviewed Rulesets from Untrusted URLs

A PR can edit **security-rules/** or CI workflows to disable rules. Where mandatory policy applies, rulesets need a **pinned source/owner review**; every rule or suppression change must be reviewed like code affecting security gates.

## 20. CodeQL CLI Example at Build: Flow and Limitations

A hypothetical Java lab project with a standard build command can structure CodeQL as:

~~~bash
# Example for Java lab build; does not guarantee universal applicability.
codeql database create codeql-db --language=java --command="mvn -B -DskipTests package"

# <suite-or-query-pack> is a placeholder chosen per policy/project.
codeql database analyze codeql-db <suite-or-query-pack> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

This is a **conceptual workflow example** requiring a valid CodeQL CLI install, ready Java/Maven/project dependencies, and an organization-approved query suite. Syntax and flags vary by CodeQL version and build mode; **verify against the deployed version's documentation**. Do not run this command blindly against unrelated repositories.

### 20.1. What Must Be Measured in the CodeQL Step

| Check | Why It Matters |
|---|---|
| Database created for the right language | Avoid analyzing the wrong project |
| Build/extraction completed | Do not miss compiled units |
| Diagnostics captured for skipped files | Avoid false full coverage claims |
| Query pack and model versions pinned | Reproducible results |
| SARIF parses cleanly | Report not corrupted |
| Query errors handled | Do not merge scanner failures with zero findings |
| Build SHA recorded | Link source to staging artifacts |
| Custom frameworks modeled/reviewed | Do not assume queries understand all wrappers |

**SARIF** is a static analysis results interchange format, not proof of an exploited vulnerability. Fields like **result level, precision, and security severity** carry specific meanings; internal verification and priority must be tracked separately.

### 20.2. Why Not Run CodeQL at Pre-Commit for Every Developer?

CodeQL can run locally in certain workflows, yet for **multi-module builds** needing dependencies, compilers, and query processing, it is hard to keep as fast and consistent as curated Semgrep rules. Teams with smaller projects and beefy laptops can automate local analysis **optionally**, but CI must never rely on results produced on inconsistent developer laptops.

## 21. Post-Deploy ZAP Automation Example: Separating Scope and Responsibilities

A staging deployment job structure should specify:

~~~yaml
# PSEUDOCODE describing a DAST job, not an official ZAP Automation Framework
# config and not runnable as-is.
dast_job:
  trigger: isolated-staging-ready
  deployment_id: staging-image-digest-from-ci
  target:
    base_url: https://api.staging.lab.example.test
    allowed_operations:
      - GET /lab/health/ready
      - GET /lab/orders/{id}
    excluded_operations:
      - POST /real-payments
      - DELETE /shared-users
      - POST /send-real-email
  authentication:
    identity_source: lab-idp
    roles: [user-a-lab, user-b-lab]
    token_source: short-lived-scoped-secret
    preflight: verify_subject_role_and_owned_fixture
  zap:
    phase_1: import-approved-api-contract
    phase_2: run-request-sequence-and-passive-scan
    phase_3: targeted-active-rules-if-approved
  safety:
    destination_egress_allowlist: strict
    scan_budget: provided-by-env-owner
    fake_external_integrations: required
  after:
    - validate_http_and_auth_coverage
    - triage_alerts_with_evidence
    - revoke_test_credentials
    - cleanup_and_verify_synthetic_records
    - redact_reports
  gate:
    require_scan_health: true
    require_cleanup_success: true
    require_required_coverage: true
    evaluate_confirmed_findings_per_policy: true
~~~

This snippet **is not a ZAP Automation Framework schema**. To execute it, translate it into version-specific jobs/scripts/ZAP contexts. Never treat sample lists as automatic authorization to scan hosts outside your lab environment.

### 21.1. Properly Ordered DAST Sequence

~~~mermaid
flowchart TD
    A["Staging deployed from known artifact"] --> B["Validate URL/allowlist, TLS and identity"]
    B --> C{"Auth + fixture positive baseline PASS?"}
    C -->|No| X["AUTH_SETUP_FAIL / stop"]
    C -->|Yes| D["Import/crawl approved read-only operations"]
    D --> E["ZAP passive + runtime observations"]
    E --> F{"Active scan approved for target?"}
    F -->|No| G["Mark active coverage excluded"]
    F -->|Yes| H["Targeted active scan with budget"]
    G --> I["API logic tests A/B, roles, tenants"]
    H --> I
    I --> J["Check state/side effects and reports"]
    J --> K["Cleanup, revoke, verify"]
    K --> L["Gate security findings + scan health"]
~~~

**Never call an excluded step PASS.** If active scanning is disallowed due to live-data risks, report **excluded by safety policy** rather than creating the impression active injections were tested.

### 21.2. Controlling Redirects and API Contract Scope

An API contract/OpenAPI file may list endpoints belonging to another service or out-of-scope callback URLs. Spec importers **do not guarantee every operation is in scope**. Validate **base URLs, server fields, route allowlists, allowed methods, and egress** before running. If a response returns a `Location` header to an unknown host, stop or mark excluded rather than auto-following to “verify”.

### 21.3. Token Lifetime in Long Scans

In authenticated DAST, tokens can expire mid-scan. A test IdP may need to issue **short-lived tokens** with an approved refresh/reauth mechanism. If the scanner loses the expected role, results from that point onward must be flagged **partial/auth failure**. Never place long-lived real refresh tokens in CI merely to avoid login errors.

## 22. Protecting Secrets, Runner Permissions, and Scanner Artifacts

Security scanning is itself **sensitive data processing**. CodeQL can output traces into proprietary code; Semgrep can log literal secret matches; ZAP can capture **Authorization headers, cookies, response payloads, and user data**. Uploading raw reports publicly turns security tooling into a new leak vector.

### 22.1. Rules for Secrets

- Issue **short-lived, minimal-privilege test tokens** scoped to exact hosts/methods/roles under test.
- Store secrets in a **CI secrets manager, workload identity, or approved vault**; never commit them in YAML/scripts.
- Never print **refresh tokens, private keys, or client certificate keystores** to debug logs, CLI echo, or artifacts.
- When CI needs multiple privilege levels, **separate jobs/identities** instead of using one admin token for everything.
- Enforce **egress allowlists** and redirect controls so tokens are never sent to unauthorized hostnames.
- Revoke test sessions/tokens after runs where supported; avoid long-lived shared scanner sessions.
- Protect **artifact upload steps** and runner caches so untrusted PRs cannot read secrets from other runs.

### 22.2. Data to Store vs Exclude

| Item | Safe to Store | Do Not Store in Broadly Shared Reports |
|---|---|---|
| SAST finding | Rule ID, code location, sanitized source/sink, tool version | Source containing real secrets, full build env vars |
| CodeQL SARIF | Query ID, trace refs, commit, severity/precision | Private annotations unauthorized for broad sharing |
| ZAP alert | Plugin ID, redacted request/response, route, test actor | Authorization headers, session cookies, PII, payment data |
| DAST fixture | Scan ID, synthetic object ID, cleanup status | Real accounts, real data, out-of-scope private endpoint inventories |
| CI diagnostics | Exit code, redacted stderr, timings, coverage | Secret env dumps, signing keys, vault tokens |
| Risk acceptance | Owner, scope, rationale, expiry, approval | Secrets unnecessary for the decision |

**Redaction must happen before publish/upload**; once secret-bearing logs land in broad-access artifacts, masking dashboards later cannot purge copies. Enforce retention policies and accidental-exposure incident procedures.

### 22.3. Separate Control Plane and Test Target

A runner orchestrating scans may hold access to **CI APIs, secrets, and registries**, while the scanned staging app handles risky payloads or untrusted code. Never give both broad shared privileges by default.

~~~text
Security CI controller:
  - Read approved source / scan reports
  - Store limited secrets, issue scoped test token
  - Decide policy gate

DAST runner (isolated):
  - Connect only to approved staging target
  - Use short-lived lab identities
  - Restricted network egress, storage and CPU budget

Application preview/staging:
  - Synthetic data and fake integrations
  - No production billing/email credentials
  - Resettable environment
~~~

Never assume staging is harmless simply because it is non-production; miswired staging can still reach real email, queues, or databases. Verify **dependency wiring and data isolation** before active DAST.

## 23. Correlating Findings Across Stages

A single bug may surface at multiple checkpoints:

1. **Pre-commit:** Semgrep flags a dangerous pattern.
2. **PR:** CodeQL shows the source→sink path.
3. **Build:** Full SAST discovers additional legacy callers of the shared function.
4. **Staging:** ZAP or an API test demonstrates behavior on the endpoint.

These may be **one root cause with multiple pieces of evidence**, not four separate bugs. However, **never merge solely by shared CWE or severity**.

### 23.1. A Finding Record Should Separate Three Layers

~~~yaml
# Conceptual internal template; not an official tool schema.
canonical_issue:
  id: SEC-LAB-88
  root_cause: input_may_be_inserted_into_sql_syntax
  coordinating_owner: orders-team
  remediation_status: FIX_IN_PROGRESS
  observations:
    - tool: Semgrep
      phase: precommit
      rule_id: training.sql-query-review
      commit: lab-a1b2c3
      verification: NEEDS_VERIFICATION
    - tool: CodeQL
      phase: pull_request
      query_id: java/example-query
      commit: lab-a1b2c3
      verification: NEEDS_VERIFICATION
    - tool: ZAP
      phase: staging
      plugin_id: example-sql-observation
      deployment: lab-image-digest
      verification: NEEDS_VERIFICATION
  occurrences:
    - path: OrdersController_to_QueryBuilder
      asset: synthetic_orders_tenant_a
      test_id: REG-ORDER-01
    - path: ReportsController_to_QueryBuilder
      asset: synthetic_reports
      test_id: REG-REPORT-02
  decision:
    technical_severity: HIGH_PROVISIONAL
    rationale: requires_final_safe_verification
~~~

**A ZAP alert returning HTTP 500 does not prove SQL injection by itself**; in this example every observation still needs verification. Once one path is verified, **remaining paths still require separate checks**. Preserve raw tool metadata and each affected asset so fixes are not signed off prematurely.

### 23.2. Fingerprints Must Carry Enough Context

| SAST Fingerprint | DAST Fingerprint |
|---|---|
| Repo, rule/query ID, symbol, source/sink, path | Service, protocol, method, route, parameter, role, tenant |
| Commit versions the observation | Deployment ID versions the runtime |
| File/line can shift on refactor | Dynamic URL IDs can shift per fixture |
| Tool precision/severity is not identity | ZAP risk/confidence is not identity |

Fingerprints support **correlation**, not automatic root-cause merging. If one source feeds multiple sinks or one route has different object ownership, keep separate **occurrences and regression test IDs**.

### 23.3. Never Equate Reduced Alert Counts with Fix Rates

For instance, six raw alerts may map to two canonical issues yet **four affected paths**. Deduplicating does not remove runtime vulnerabilities. Reports must separate:

~~~text
raw_alerts: 6
canonical_issues: 2
affected_paths: 4
confirmed_paths: 1
needs_verification_paths: 3
remediation_verified_paths: 0
~~~

Figures are illustrative only. Never cite “6 down to 2” as **having fixed 67% of risk**.

## 24. Handling False Positives and Controlled CI/CD Exceptions

### 24.1. False Positive Is Not “Not Reproducible”

| Conclusion | Meaning | Action |
|---|---|---|
| **True/confirmed positive** | Evidence proves violation of a security property | Fix/mitigate/risk acceptance |
| **False positive** | Evidence disproves the rule's hypothesis in this specific context | Record rationale and reviewer; tune rule if needed |
| **Not reproducible** | Not yet reproduced due to insufficient conditions/tests or absent bug | Record build and limitations; never auto-mark FP |
| **Duplicate** | Same underlying issue as another finding | Link root cause; retain occurrence |
| **Needs verification** | Insufficient evidence so far | Assign reviewer and due date |
| **Scan/setup failure** | Tool could not evaluate properly | Fix job/fixtures; never treat as pass |

### 24.2. Suppressions Should Be Narrow and Time-Reviewed

A valid suppression should record:

~~~text
Finding: SEC-LAB-135
Rule: training.tls-verify-disabled
Scope: test-only fixture, exact file/symbol
Reason: code not packaged into any deployable artifact
Evidence: build source-set analysis + integration test
Reviewer: appsec-lab
Approval: according to internal policy
Expiry/review: next ruleset update or before new deployment
Reopen condition: function used by production HTTP client
~~~

Never use a **global ignore** because one callsite is a false positive. For test code that could be imported into production, verify **build paths/dependencies** rather than relying on folder names. Suppression is not **accepted risk**, and accepted risk is not **fixed**.

### 24.3. Release Decision Table

| Scenario | Illustrative Security Decision |
|---|---|
| New Semgrep High in auth module, untriaged, Internet-facing product | Provisional hold / urgent review per policy |
| CodeQL High verified as unreachable and undeployed code path | FP/out-of-scope with evidence and reviewer |
| ZAP Medium verified as cross-tenant BOLA in staging | `SECURITY_FAIL` per impact assessment, even if plugin risk is not High |
| ZAP scanned only the login page | `AUTH_SETUP_FAIL/PARTIAL`; block release if DAST is mandatory |
| Bug fixed in PR yet staging still runs old image | `FIX_PENDING_DEPLOY`, not yet verified |
| Confirmed issue with valid, unexpired risk-owner waiver | Record accepted risk, enforce exception policy |
| Active DAST excluded due to live payment impact | Record exclusion gap, substitute sandbox test, never claim active tested |
| Scanner failed from rate limit/timeout | `SCAN_FAILURE`; tune quota and rerun safely |

Decisions are **illustrative**: actual release policies depend on assets, environments, SLAs, organizational standards, and authorized approvers.

## 25. Measuring Coverage: “Scanned” Needs an Explicit Denominator

A pipeline may report **Semgrep 0 findings** or **ZAP 0 alerts**, yet its value depends on **what was actually exercised**. Maintain an inventory:

| Scope | Denominator | Numerator | Note |
|---|---|---|---|
| SAST file coverage | Files in required languages/rulesets | Files actually parsed/analyzed | Excluded/generated/test code needs policy |
| CodeQL module coverage | Modules/build targets needing extraction | Modules with valid extraction | Build exit 0 does not guarantee full source |
| PR change coverage | Modules/code paths impacted via dependencies | Modules checked by SAST/tests | Diff does not mean changed lines only |
| DAST operation coverage | Operations in approved API contract | Operations executed under valid auth | HTTP 401/403 alone does not prove business logic test |
| DAST role coverage | Roles/principals requiring tests | Roles authenticated and exercised on workflows | Expired token is a setup failure |
| Object/tenant coverage | Actor-object-tenant tuples to verify | Positive/negative pairs with assertions | One route has multiple contexts |
| Remediation coverage | Confirmed affected paths/assets | Paths/assets deployed + regressed | Patch merge is not runtime fixed |

### 25.1. Ratio Formulas and Limits

Example:

~~~text
Required API operations: 80
Operations exercised with correct test identity: 52
Excluded by approved safety policy: 10
Not reached due to fixture/auth setup: 18
~~~

Report **52/80 operations exercised**, alongside **10 excluded** and **18 incomplete**; never convert **52/70** into “100% scanned” without explaining the denominator definition. Calling an operation once does not mean all its inputs, roles, and tenants were tested.

### 25.2. What a Scan Health Dashboard Needs

- **Tool versions/query packs/rulesets** and last update times.
- **Job exit codes, parser errors, skipped files, and error budgets**.
- **SAST analyzed paths vs expected paths**.
- **DAST identity/session health** per phase.
- **API operations/roles/tenants/fixtures** exercised.
- **Finding counts separated by severity, confidence, and verification**.
- **New vs existing vs suppressed** plus owners and risk acceptances.
- **Cleanup status** after active scans.
- **Artifact commit/image digest** and deployment timestamps.

A good dashboard lets operators distinguish **improved tool coverage** from **more vulnerabilities in the app** when alert counts rise.

### 25.3. Speed and Reliability Metrics

| Metric | Purpose | How to Avoid Being Misled |
|---|---|---|
| Pre-commit latency | Keep feedback fast | Do not drop critical rules arbitrarily |
| PR security feedback time | Time to reviewable results | Separate queue time from scan time |
| Time to triage | From alert to owner evaluation | Do not treat auto-severity as triage |
| Time to verified fix | From confirmed to post-deploy regression | PR merged does not equal fixed |
| False positive rate (triaged) | Assess rule quality | Compute only over concluded items |
| New issue rate | Track risk in new code | Rule upgrades and coverage shifts alter counts |
| Scan failure rate | Security infrastructure stability | Do not mix with finding counts |
| Coverage gap age | How long routes/modules go untested | Assign owners and SLAs |

**Never optimize KPIs by skipping scans or applying broad suppressions.** Faster pipelines only help when preserving meaningful assurance and surfacing gaps transparently.

## 26. Case Study: Moving a Java Spring API Through Four Stages

### 26.1. Context

A team owns **orders-api-lab**, written in Java/Spring and backed by a test database and dedicated authorization server. Hypothetical APIs:

~~~text
GET  /lab/orders/{id}        - returns synthetic order to its owner
GET  /lab/orders/search?q   - searches test data
POST /lab/orders             - creates fake order in fake database
GET  /lab/admin/audit        - lab admin reads fake logs
POST /lab/comments           - stores synthetic comment
GET  /lab/moderation         - lab moderator renders comments
~~~

Accounts:

~~~text
user-a-lab: tenant A, orders:read
user-b-lab: tenant A, orders:read
admin-lab: tenant A, admin scope per contract
moderator-lab: views lab comments only
service-client-lab: client credentials per policy
~~~

**No real email, payment, webhook, or database exists.** Test infrastructure provides a fake mail sink, quotas, and fixture reset. Staging deployments carry an **image digest** linking scan results to exact commits.

### 26.2. Stage 1 — Pre-commit

A developer edits **SearchRepository.java** to add a filter. The local hook runs a curated Semgrep ruleset and warns:

~~~text
Rule: training.java.query-concatenation-review
File: SearchRepository.java
Severity: WARNING (rule metadata)
Observation: input variable may be used to construct SQL
Status: Needs review, not yet confirmed
~~~

The developer reads the finding, switches from string concatenation to **parameter binding**, and runs unit tests. Feedback is fast with no API startup needed. If the hook is bypassed, the PR job still runs on the pushed commit.

**Lesson:** source-level issues can be fixed early, though a warning is not an already-proven exploit.

### 26.3. Stage 2 — Pull Request

A PR adds endpoint **GET /lab/orders/{id}**. CodeQL path analysis flags that code fetches an order by ID without an ownership guard on one path:

~~~text
Source: request path parameter id
Propagation: OrderController -> OrderService
Sensitive operation: repository.findById(id)
Potential weakness: missing object authorization review
~~~

CI integration tests create an order for A and query it with B's token. If B sees A's private data against policy, that is **confirmed BOLA in the lab**. If B's token expired and returned 401, the test did not verify object authorization; fix the fixture rather than marking TP/FP.

The PR gate **blocks per policy** on confirmed violation evidence, requiring a service-layer fix plus A/B and tenant A/B regressions. A rule missing a custom authorizer can emit false positives, so reviewers check both implementation and runtime behavior.

**Lesson:** code analysis plus unit/integration tests validate authorization logic earlier than staging, provided principals and object fixtures are accurate.

### 26.4. Stage 3 — Build

CI on the approved commit runs:

~~~text
Build commit: abc123-lab
Full Semgrep: curated full repository rules
CodeQL: database extraction for all required Java modules
Security tests: input/authorization/token/encoding
Artifact: orders-api-lab image with digest ...
~~~

Records must retain **ruleset/query versions, extraction coverage, skipped files, and artifact digest**. If a submodule was skipped due to a compile error, record **SCAN_FAILURE/PARTIAL_COVERAGE** rather than judging purely from main-module Maven packaging success.

**Lesson:** full scans must bind to the actual artifact and deployed dependencies/modules.

### 26.5. Stage 4 — Staging Deploy and DAST

Deploy image **abc123-lab** to the approved staging URL. The DAST job:

1. Confirms matching **health/ready** and **build ID**.
2. Confirms tokens A/B are valid and `/me` returns the right principals.
3. Imports OpenAPI for approved routes.
4. Runs **ZAP passive** over read-only traffic and collects header/cookie findings.
5. Runs **targeted active** on safe fixture endpoints with quotas, if owner-approved.
6. Runs **negative API auth tests**: token B cannot read A's order; regular user cannot read admin audit.
7. Checks XSS rendering in moderation using a **harmless marker** and lab browser per plan; stores no impactful payloads in shared systems.
8. Verifies **no unauthorized side effects**, resets database/index/queue, and revokes test sessions.
9. Records **coverage**; routes skipped by policy are reported as excluded.

If ZAP raises **High Risk, Medium Confidence** on a SQL error response, the triager cross-checks source and tests safely against the lab DB. Never mark **confirmed SQLi** purely because the tool labeled it High. If staging returns 401 due to expired tokens, **never turn the report into 0 findings = PASS**.

### 26.6. Acceptance Matrix by Stage

| Stage | Required Evidence | Gate/Preconditions |
|---|---|---|
| Pre-commit | Ruleset and local outcome or skip reason | Assists developer; CI acts as backstop |
| PR | Diff/full findings, security tests, triage owner | Block confirmed blockers from merging |
| Build | Full analysis, CodeQL extraction, artifact digest | Block releasing artifacts missing mandatory scans |
| Staging | ZAP report, auth coverage, A/B tests, cleanup | Block release if runtime gates fail |
| Release approval | Summary of findings, exceptions, limitations | Authorized approver per policy |

### 26.7. Missed Detection Scenario

Suppose diff Semgrep scans only the new controller while the dangerous SQL sink sits in a **legacy helper**. Without CodeQL or a full-module scan, the PR can pass even though the new source makes the old sink reachable. This shows why **diff scans do not replace dataflow analysis and periodic full scans**.

Conversely, if full CodeQL flags a helper no longer packaged into the production artifact, it is not automatically a runtime vulnerability; check **build reachability** and assign a clear disposition.

## 27. Monorepos and Microservices: Defining the Scan and Deploy Unit

In a monorepo, a single commit can modify a shared library used by multiple services. Full scanning on every PR can be expensive; scanning only the changed folder easily misses consumers.

### 27.1. Impact Graph

~~~mermaid
flowchart TD
    S["Shared auth/validation library"] --> A["Orders service"]
    S --> B["Reports service"]
    S --> C["Admin portal"]
    A --> DA["Orders API staging"]
    B --> DB["Reports API staging"]
    C --> DC["Admin portal staging"]
~~~

When the **shared auth library** changes, the impact graph may require:

- Semgrep/CodeQL on the shared module.
- Security unit tests for **Orders, Reports, and Admin**, even if consumer sources did not change.
- Building and scanning artifacts of services that will be deployed.
- Targeted staging DAST on critical operations affected by the auth change.

Do not treat **changed file paths** as the complete list of affected assets. Dependency graphs must reflect **dependency versions, runtime linking, configuration, and deployment rollouts**.

### 27.2. Monorepo Allocation Matrix

| Change | Fast PR | Build/Full | Staging |
|---|---|---|---|
| Isolated UI component | Semgrep JS/TS + encoding tests | Frontend build + appropriate static analysis | Browser/XSS/CSP checks on affected routes |
| Shared JWT verifier | SAST auth rules + negative token tests | Build/test all consumers | Token audience/issuer/expiry on relevant APIs |
| Shared SQL helper | Taint/dataflow + parameterization tests | Full scan of consumers | Targeted input/DB fixture tests |
| Ingress/TLS config | Config lint + review | Validate packaged config | Direct TLS/HTTPS/HSTS checks within scope |
| API role policy | Policy/unit tests | Service build + guard review | A/B/tenant/role DAST |
| Dependency update | Dependency/SAST checks | Rebuild impacted services | Smoke/critical security regressions |

### 27.3. Never Let One Service's Pass Cover the Whole System

One canonical finding may sit in shared code affecting **Orders and Reports**. After merging a patch, Orders deploys the new build while Reports still runs the old version. **Never close overall remediation** while Reports remains affected under policy.

Track **finding → occurrences → services/assets → deployed versions → regression test IDs**. This also shows which endpoints need re-scanning after a shared library upgrade.

## 28. Runbook When a Security Job Fails

### 28.1. Classify Errors Before Rerunning

| Symptom | Initial Classification | Safe Action |
|---|---|---|
| Semgrep parser error or missing ruleset | **SCAN_FAILURE** | Fix config/tool; do not treat as 0 findings |
| CodeQL extraction skipped a module | **PARTIAL_COVERAGE** | Fix build command/language extraction |
| ZAP auth indicator failed | **AUTH_SETUP_FAIL** | Check test tokens/roles and rerun preflight |
| Staging API returns widespread 5xx during active scan | **RUNTIME/SAFETY_STOP** | Halt scan, check app health and side effects |
| Confirmed BOLA in lab tenant | **SECURITY_FAIL** | Block per policy, fix guard, add regression |
| High finding with ambiguous evidence | **NEEDS_TRIAGE** | Assign owner, verify with controls |
| Report contains unredacted credential | **ARTIFACT_SECURITY_INCIDENT** | Restrict access, revoke token, follow incident process |
| Test data still present in search index | **CLEANUP_FAIL** | Isolate lab, clean up, and verify |
| SAST and DAST ran on different builds | **PROVENANCE_MISMATCH** | Reconcile commit/image and rerun on exact artifact |

### 28.2. Minimal Runbook When ZAP Reports a Suspicious Alert

1. **Stop scope creep:** touch only authorized URLs/operations.
2. **Preserve metadata:** scan ID, plugin ID, risk, confidence, role, build, redacted request/response.
3. **Check positive baseline:** verify valid test user/fixture traverses the normal business path.
4. **Form a clear hypothesis:** which security property may be violated?
5. **Run controlled negative tests** on synthetic data, changing one variable at a time.
6. **Cross-reference source:** Semgrep/CodeQL paths, guards, middleware, configuration.
7. **Assign disposition:** confirmed/FP/needs verification/scan failure with evidence.
8. **Assess impact and priority** by asset, not plugin risk alone.
9. **Propose fix and regression**, assign to an engineering owner.
10. **Clean up and report coverage**, even if the finding cannot be confirmed.

### 28.3. How to Rerun Without Hiding Bugs

Reruns are appropriate for **broken tools, expired auth, unready targets, missing fixtures, or outage noise**. However, if a test request exposes unauthorized data in a confirmed case, never “retry until green” and discard the earlier failure. Retain **first failing evidence** along with the fix and rerun context for investigation.

Similarly, a **flaky test** can be flagged and investigated, but never auto-moved to **ignored** without an owner and review date.

## 29. Practical Exercise: Designing a SAST/DAST Pipeline with Fast Feedback and Release Gates

### 29.1. Context

Suppose you own the **DEVSECOPS_SAST_DAST** module across frontend, Java backend, and Platform teams. A **support-portal-lab** app consists of:

~~~text
frontend:
  React UI displaying lab account profiles and comments

backend:
  Java Spring API
  GET /lab/me
  GET /lab/orders/{id}
  POST /lab/comments
  GET /lab/admin/audit

infrastructure:
  Ingress TLS, staging namespace, test IdP,
  synthetic database, fake email sink

security tools:
  Approved Semgrep ruleset
  CodeQL query suite for relevant languages
  OWASP ZAP inside authorized staging network
~~~

Use only **test accounts, short-lived tokens, synthetic data**, and fake integrations. All scanning permissions must be explicitly scoped by host, method, environment, and operations. Assume the team supports per-PR previews, yet **must never grant production cloud secrets** to fork PRs.

### 29.2. Requirement 1 — Build the Job Matrix

Design a table:

| Stage | Trigger | Tool/Test | Depth and Coverage | Outcome/Gate |
|---|---|---|---|---|
| Pre-commit | ... | ... | ... | ... |
| PR | ... | ... | ... | ... |
| Build | ... | ... | ... | ... |
| Staging | ... | ... | ... | ... |
| Nightly | ... | ... | ... | ... |

Explain why **lightweight Semgrep** sits at pre-commit, **CodeQL** sits at PR/build per extraction needs, and **ZAP** runs only once the app is deployed in an authorized environment.

### 29.3. Requirement 2 — Handle Three Different Changes

**PR-A: modifies CSS and static copy.**

- Which fast checks run?
- Is full active DAST mandatory, or are policy/scheduled full scans sufficient?
- If the UI renders user-supplied data in a new component, how should triggers change?

**PR-B: modifies authorization for `GET /lab/orders/{id}`.**

- Which guards/routes must Semgrep/CodeQL review?
- Write positive/negative tests with users A/B and tenants A/B.
- Which staging scans are needed, with which identities and fixtures?
- When ZAP gets HTTP 200 for B reading A yet the body is only an error object, what should the conclusion be?

**PR-C: upgrades shared HTTP client and modifies trust store.**

- How does SAST detect **`verify=False`/`NoopHostnameVerifier`**?
- How do you build TLS client tests with valid and invalid CAs/hostnames in the lab?
- Are direct TLS checks needed on staging?
- If modifying a shared library, which consumers must be checked?

### 29.4. Requirement 3 — Handle a Failing Run

A release candidate reports:

~~~text
Fast Semgrep: PASS, 0 new alerts
Security unit tests: PASS
CodeQL: exit 0, but extraction skipped admin module
Build: PASS, image digest recorded
ZAP: ran 400 requests, 390 returned 401
DAST role/object tests: NOT_RUN
Cleanup: PASS for created fixtures
~~~

Fill in statuses:

| Item | Correct Status | Why |
|---|---|---|
| Semgrep | PASS within scanned scope | Does not assert the whole project is safe |
| CodeQL | ... | ... |
| Build | ... | ... |
| ZAP scan health | ... | ... |
| API authorization coverage | ... | ... |
| Overall release gate | ... | ... |

**Hint:** never report **release PASS** if admin-module analysis and authorization checks are mandatory. 400 requests do not prove 400 business paths were scanned.

### 29.5. Requirement 4 — Make Triage Decisions

Suppose the pipeline also reports:

~~~text
F-01:
  Semgrep rule severity=WARNING, SQL concatenation in test helper
  Verification=NEEDS_VERIFICATION

F-02:
  CodeQL query precision=HIGH, missing authz guard in service
  Verification=CONFIRMED by lab A/B test

F-03:
  ZAP Risk=HIGH, Confidence=LOW, HTTP 500 on search endpoint
  Verification=NEEDS_VERIFICATION
~~~

Tasks:

1. Do not collapse **rule severity, confidence, and verification** into one label.
2. Evaluate F-01 using **build reachability/test-only scope**.
3. Assign priority remediation for F-02 by asset impact.
4. Put F-03 into controlled triage rather than assuming SQLi.
5. Specify when a **false positive suppression** is acceptable.
6. Propose a **release candidate gate** while F-02 remains confirmed unfixed.

### 29.6. Requirement 5 — Design Safe DAST

Write a DAST safety plan containing:

- Approved hostnames/paths/methods and an **explicit exclusions** list.
- Synthetic accounts A/B and test moderator/admin roles.
- Separation of **read-only passive**, targeted active, and API logic tests.
- **Request budgets**, duration, concurrency caps, and stop conditions.
- **Fake mail/payment/webhooks** or how external side effects are excluded.
- Authentication preflight against an endpoint returning the active principal.
- Methods to detect **expired tokens or role mismatches**.
- **Cleanup manifest** for DB, cache, index, queue, and tokens/sessions.
- Mechanisms to redact `Authorization`/cookies/PII before artifact upload.
- Rule **never to follow out-of-scope redirects**.

### 29.7. Requirement 6 — Coverage and Gate Report

Build a scorecard:

~~~text
source_commit: ...
image_digest: ...
semgrep_scan_version: ...
codeql_query_pack: ...
analyzed_modules: ... / expected_modules
staging_deployment_id: ...
approved_api_operations: ...
authenticated_operations_exercised: ...
roles_and_tenants_tested: ...
new_findings: ...
confirmed_findings: ...
needs_verification: ...
scanner_failures: ...
excluded_by_safety_policy: ...
cleanup_status: ...
release_gate_decision: ...
owner_and_review_timestamp: ...
~~~

**Never write “0” instead of “NOT_RUN” or “UNKNOWN”.** Not measuring a metric differs from measuring a value of zero.

### 29.8. Acceptance Rubric

| Criterion | Passing Standard |
|---|---|
| Tool placement matches checkpoint | Fast pre-commit, PR review, deep build, runtime staging |
| Clear scope | Source/module/operation/role/tenant have denominators |
| Artifact identity | Commit, image digest, and deployment reconciled |
| Fast feedback | Full active DAST is not forced on every commit |
| Combined SAST/DAST | No single tool expected to prove every property |
| Auth/fixtures | Positive baseline before negative tests |
| Safety | Zero real side effects; fake dependencies and cleanup present |
| Findings triage | Severity/confidence/verification stored separately |
| Scan failures | Tool/partial failures never turned into PASS |
| CI policy | Blocks confirmed blockers; governs pending alerts/exceptions |
| Monorepo impact | Shared changes trigger impacted consumers |
| Data protection | Tokens/headers/secrets never leak via artifacts |

## 30. Self-Assessment Questions

**Q1.** Why are lightweight Semgrep rules generally more suitable at pre-commit than ZAP active scanning?

**Q2.** Does bypassing local pre-commit hooks break CI security gates? What condition must hold?

**Q3.** What discrepancies can occur when scanning the working tree instead of staged content?

**Q4.** Why can a PR editing only a controller make an old SQL sink dangerous?

**Q5.** Must CodeQL always run after artifacts are packaged?

**Q6.** Can a CodeQL job that exited 0 while skipping extraction of a critical module count as a full pass?

**Q7.** Why record both commit SHA and image digest when correlating SAST and DAST?

**Q8.** Is building a JAR successfully sufficient to start DAST?

**Q9.** What does ZAP passive scan prove, and what can it not prove by itself?

**Q10.** What minimum preconditions must hold before enabling targeted active DAST?

**Q11.** Why are all ZAP requests returning 401 a scan-health issue rather than proof of a secure API?

**Q12.** Token B receives 403 when reading A's order, yet token B had expired. Has object authorization been proven?

**Q13.** A payment API connects to a live provider. How should DAST test write operations?

**Q14.** Does a ZAP alert with High Risk and Low Confidence automatically mean confirmed High business impact?

**Q15.** Can “New findings = 0” and “scanner failed” occur together? How should the gate handle it?

**Q16.** Why should staging/admin secrets not be granted to untrusted fork PRs?

**Q17.** When is it safe to shift DAST from staging to per-PR preview environments?

**Q18.** What does a nightly full scan add that PR diff scans typically miss?

**Q19.** What governance fields must an FP finding suppression record?

**Q20.** A patch merged, yet staging runtime still serves the old image. Can it be marked `FIX_VERIFIED`?

**Q21.** Why might Semgrep, CodeQL, and ZAP report the same root cause while still requiring tracking each source→sink path/asset?

**Q22.** SAST catches a hard-coded secret in a PR. Is deleting the literal from the PR always enough?

**Q23.** If an API contract defines 80 operations yet the scanner executes only 52 with valid auth, how should coverage be reported?

**Q24.** What can happen if CI caches a security report from an old commit and reuses it on a new commit?

**Q25.** When an active scan causes widespread 5xx errors, what is the first step?

**Q26.** If ZAP tests clean up the DB yet payloads remain in the search index, what is the cleanup status?

**Q27.** A Semgrep rule is disabled in the very PR meant to be gated by it. What is the governance risk?

**Q28.** Why can a release decision not be computed mechanically as `severity × confidence`?

### Suggested Answers

1. Semgrep analyzes code quickly without needing a running app; active DAST needs targets, auth, quotas, and carries side-effect risks.
2. No, provided **server-side CI** scans/checks the actual commit and enforces policy; local hooks are early feedback only.
3. The working tree may hold unstaged edits or differ from staged content, yielding findings mismatched with the commit.
4. A new source can route user data to an old sink; diff-only checks on new lines can miss the source→sink flow.
5. No. CodeQL can run on PRs when extraction/builds fit; placement depends on languages and infrastructure.
6. No. Report **PARTIAL_COVERAGE/SCAN_FAILURE** per policy and fix extraction.
7. To confirm analyzed source matches the running binary/image, avoiding verifying fixes on the wrong version.
8. No. The app must be deployed with configuration, networking, DB/IdP, test accounts/fixtures, and authorized scope.
9. It observes traffic/headers/cookies and passive indicators; it cannot prove resistance to injections, BOLA, workflows, or unvisited routes.
10. Target/operation allowlists, test data/identities, fake integrations, request budgets, stop conditions, cleanup, and owner approval.
11. Auth never reached business paths; 0 alerts on 401 responses reveal nothing about internal controls.
12. No. 403/401 may trigger before object checks; a valid token B and verified fixture are required.
13. Use approved sandboxes/mocks/fake payment sinks or exclude from active scan; never trigger real payments.
14. No. ZAP Risk/Confidence are plugin metadata; reproduction and asset impact assessment are required.
15. Yes. Report **SCAN_FAILURE** and fail the gate because valid detection data is missing.
16. PR code can attempt to read/exfiltrate secrets when executed; trust boundaries and permissions must stay separate.
17. When previews are isolated, have test IdP/data, egress/secret policies, authorized provisioning, and verifiable teardown.
18. Full scans cover unchanged code/modules, updated rulesets, indirect data paths, and historical debt.
19. Rationale, exact scope, reviewer, owner, expiration, evidence, reopen conditions, and approver.
20. No. Deploy the exact artifact and run runtime regression per asset/path.
21. One root cause can span multiple callers, routes, roles, tenants, and assets; fixing one path does not prove others are fixed.
22. If a real secret was exposed, **revocation/rotation** and cleaning history/artifacts/logs per policy are normally required, not just deleting the line.
23. Report **52/80 exercised**, alongside excluded/blocked counts and reasons; never claim 80/80 or 0 vulnerabilities.
24. It can yield a false PASS for unscanned code; cache keys must bind to source and config/rule/tool versions.
25. Halt/throttle the scan per stop policy, inspect app health and side effects, and save redacted diagnostics.
26. **CLEANUP_PARTIAL/FAIL**; clean the index and prove zero residual impact per policy.
27. Gates can be bypassed by unreviewed changes; rulesets/policies must be pinned and review-protected.
28. Severity is potential impact and confidence is evidence quality; decisions require verification, exposure, asset value, scan health, and policy.

## 31. Implementation Checklist and Summary

A rollout lead can use this checklist before promoting a pipeline into a release gate:

| Question | Acceptable When |
|---|---|
| **Pre-commit** fast and actionable? | Curated rules, clear feedback, no secrets/runtime DAST required |
| **PR** scans right commit and impacted modules? | Diff + deep analysis when needed, security unit tests |
| **CodeQL** extraction sufficient? | Database/language/module coverage verified |
| **Build** creates identifiable artifacts? | Commit + image digest + dependency/config versions |
| **Staging** authorized? | Explicit hosts/routes/methods, owners, and test accounts |
| **ZAP** has positive auth baseline? | Roles/tenants/fixtures verified before negative tests |
| **Active scan** approved? | Budgets, allowlists, fake dependencies, stop/cleanup |
| **Scan health** an independent gate? | Tool/partial errors never report PASS |
| **Severity/confidence/verification** stored separately? | Evidence, reviewer, and risk owner recorded |
| **Reports/secrets** protected? | Redaction, ACLs, retention, scoped credentials |
| **Coverage** has denominators? | Tested and untested files/modules/operations/roles tracked |
| **Post-fix** verified on actual deployment? | Regression passed for every required path and affected asset |
| **Nightly/periodic scans** have owners? | Compensates for diff/PR blind spots and tracks legacy debt |

### Four Questions to Place Any Check

1. **Does it require a running application?** If not, consider placing it early at pre-commit/PR/build.
2. **Does it require a full build/extraction?** If yes, run at PR CI/build with standard runners and dependencies.
3. **Does it require live sessions, roles, data, or networking?** If yes, use an integration sandbox or authorized staging/preview.
4. **What does a failure mean?** Always distinguish **vulnerabilities, false positives, missing data, tool errors, and incomplete coverage**.

**Key takeaway:** **Pre-commit** prioritizes fast, low-dependency checks so developers fix issues early. **Pull requests** check changes and impacted data/authorization paths using Semgrep, CodeQL, and security unit tests as preconditions allow. **Build** analyzes full source/modules and binds evidence to immutable artifacts. **Post-deploy staging** uses ZAP and API tests against the running application with **controlled scope, identities, data, side effects, and cleanup**. Always keep the **scan-health gate independent of the finding gate**, measure true coverage, and consider a fix complete only after **every critical path is verified on the deployed build**.
