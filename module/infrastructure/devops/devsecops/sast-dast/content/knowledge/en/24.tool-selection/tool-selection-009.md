# Evaluating Update, Support, and Sustainability Requirements for Tools

A DevSecOps team trials three tools: **Semgrep** for fast source-code rule checks, **CodeQL** for interprocedural dataflow analysis, and **OWASP ZAP** for assessing running applications. In the demo, all three yield useful results. Six months later, the team upgrades the Java framework, adds new OpenAPIs, updates CI runners, and moves part of the system behind SSO login. Some rules suddenly emit false alerts, CodeQL fails to extract code when builds change, and ZAP inspects only the login page. Even though the tool names still sit in the pipeline, **effective detection capability has degraded**.

The issue is not necessarily initial tool quality. Security tool selection is an **operational lifecycle decision**, not a one-time scan contest. A tool must update safely, stay compatible with evolving stacks, have clear ownership, have reliable support paths, produce trustworthy test evidence, and offer a migration path when it no longer fits.

In the **DEVSECOPS_SAST_DAST** module, learners must distinguish SAST from DAST, select methods to detect weaknesses in both **source code** and **running applications**, read and verify alerts, handle false positives, and integrate **Semgrep, CodeQL, and ZAP** into CI/CD. Accordingly, this lesson in the **Tool Selection** chapter focuses on the question: *Can a tool that passes today's trial sustain its quality, safety, and supportability across future upgrades?*

> **Principle:** evaluate **engine + rules/query packs + add-ons/integrations + operational processes + human support**, not a standalone product name. “A newer release exists” does not mean “upgrade blindly without testing”; “version pinned” equally does not mean keeping an obsolete version forever.

Commands, example versions, metrics, and paths in this lesson are **illustrative for authorized labs or staging**. Actual support lifetimes, lifecycles, licenses, and commercial features can change; when making purchase or deployment decisions, verify official documentation and terms for **the exact version, edition, and evaluation date**. Never treat sample data as a vendor guarantee.

## 1. Learning objectives

After this lesson, you can:

1. Separate **point-in-time detection capability** from **long-term operational effectiveness** for SAST/DAST tools.
2. Inventory every layer requiring updates: **CLI/engine, rules/query packs, add-ons, CI actions/containers, runtimes, parsers/extractors, APIs, reports, and auth configs**.
3. Assess release lifecycles, security advisories, support windows, compatibility, and maintenance schedules without **guessing EOL from version strings**.
4. Distinguish **community support, commercial support, SLAs/contracts, documentation, and internal expertise**, choosing a model aligned with risk.
5. Design an update workflow: **pin → verify source → shadow/compatibility tests → canary → rollout → monitor → rollback**.
6. Verify post-update effectiveness using **positive/negative controls, source-to-sink fixtures, CodeQL extraction checks, ZAP authentication/coverage, and alert quality**.
7. Estimate **total cost of ownership (TCO)** covering licenses, runners, infrastructure, integrations, rule tuning, triage, training, data, and operations.
8. Build an evaluation rubric with **mandatory knockout criteria, weighted scores, evidence, confidence levels, and residual risks**.
9. Plan governance, contingencies, migration, and replacement when support ends or architectures shift.
10. Write a selection proposal with explicit limitations and decision owners instead of claiming “best tool” from a single alert count.

## 2. SAST/DAST and their differing operational requirements

### 2.1. Why “updates” carry different risks across tools

| Aspect | SAST — Semgrep/CodeQL | DAST — OWASP ZAP |
| --- | --- | --- |
| Target | Repository/commit, build, source code, dataflows | Live test deployment, HTTP/browser/API state |
| Primary dependencies | Languages, frameworks, parsers/extractors, rule/query semantics | Protocols, proxies, auth, sessions, API schemas, crawlers, add-ons |
| Common degradation | Rules miss new frameworks; modules skipped; stale CodeQL DB | Login flow changes; SPA routes uncrawled; 429/403/404 before sinks |
| Misleading “0 findings” causes | Wrong commit scanned, missing query pack, extraction failed | Scanner sees only login/homepage or lacks roles/fixtures |
| CI impact | Higher CPU/RAM/build times, annotation noise, job failures | Longer staging runs, app load, side effects, env flakiness |
| Safety boundaries | Source snippets/secret leaks, runner/build rights | Host/route scope, test credentials/data, active rate and stop policy |
| Post-update regressions needed | Positive/negative rule fixtures, extraction/build, report parser | Auth canary, API/browser journeys, scan completeness, safety postflight |

You do not have to pick **only one** of SAST or DAST. An optimal stack often pairs both, adds specialized tests where needed, and explicitly notes **where each tool does not fit**. For instance, a batch worker with no HTTP ingress should not be forced to run ZAP as proof of 100% coverage.

### 2.2. Tools never operate independently of context

Evaluation makes sense only when you know:

- Languages and runtime versions: Java/Kotlin, JavaScript/TypeScript, Python, Go, or other stacks.
- Frameworks, ORMs, templating, build systems, and internal wrappers.
- Service types: monolith, microservice, frontend, API, GraphQL, event-driven jobs.
- CI platforms, runner OS/architectures, network rights, build times, and memory limits.
- Ability to stand up isolated staging, test identities, tenants/roles, and API fixtures.
- Data constraints: proprietary source, PII, tokens, storage regions, retention periods.
- Risk tiers and release gates per service group.

A tool well-documented for stack A that fails to analyze critical paths in stack B **cannot be ranked high merely for having many rules**.

### 2.3. Four distinct outcome types

```text
Execution status: command finished / failed / timed out
Analysis validity: correct source/target, coverage, rules, auth?
Security findings: alerts and human-validated hypotheses
Policy decision: PASS / WARN / BLOCK / INCOMPLETE / EXCEPTION
```

If an update makes a scanner **run faster by skipping code/routes**, “0 alerts” may simply reflect **lost visibility**. Treat scan validity as a **tool qualification check**, not a raw performance metric.

## 3. Understanding “sustainability” as a capability chain

### 3.1. Eight dimensions of sustainability

| Dimension | Core question | Evidence to require |
| --- | --- | --- |
| **Technical** | Can it still analyze code and runtime journeys as the stack evolves? | Compatibility matrix, fixtures on real stack |
| **Supply-chain security** | Do scanners and integrations have reliable patch paths and provenance? | Versions, changelogs, advisories, image provenance |
| **Operational** | Can it run stably and recover when tools/runners fail? | CI failure drills, runbooks, rollback tests |
| **Detection quality** | Do rules/queries and DAST checks sustain precision/coverage? | Gold fixtures, alert/false-positive trends |
| **Data and auditability** | Do outputs, statuses, and evidence remain traceable across upgrades? | SARIF/JSON schema contracts, provenance manifests |
| **People and support** | Can anyone diagnose and fix build/rule/auth failures? | Owners/RACI, knowledge transfer, support routes |
| **Financial** | How do projected costs scale as repos, users, and scans grow? | Scenario-based TCO, license/compute/triage |
| **Exitability** | Can data be exported and tools swapped without losing workflow state? | Exit plan, adapter contracts, migration pilot |

All eight apply equally to open source and commercial tools. Never assume **open source = zero cost** or **paid license = guaranteed security quality**. Vendor support, community vitality, product architecture, and internal skills must all be checked separately.

### 3.2. Chains leading to degradation

```mermaid
flowchart TD
    A["Code/framework/CI/app change"] --> B{"Scanner/integration still compatible?"}
    B -->|Yes| C["Run preflight + regression fixtures"]
    B -->|No| D["Parse/extract/auth/route failures"]
    D --> E["Coverage drops or run incomplete"]
    C --> F{"Detection behavior and cost stable?"}
    F -->|Yes| G["Maintain tool with update governance"]
    F -->|No| H["Rule tuning / support / rollback / add tool"]
    E --> H
    H --> I["Revalidate and log evidenced decision"]
```

Never judge a tool update solely by **before/after alert counts**: a rulepack change may raise counts by catching more risky paths, or drop counts by losing coverage. Both shifts require **explanation via controls and metadata**.

## 4. Inventorying every version layer to track

### 4.1. “Tool version” is a bundle of values

A SAST/DAST pipeline typically spans:

```text
Source revision / build system
    ↓
Scanner engine or CLI version
    + rules/query packs/add-ons and their versions
    + runtime / JDK / Node / Python / OS / architecture
    + CI action/plugin/container image digest
    + scanner config, exceptions and policies
    ↓
Raw report format + execution status + coverage
    ↓
Normalizer/SARIF/JSON parser + dedup + policy evaluator
    ↓
CI gate + evidence storage + reviewer workflow
```

A change at **any layer** can cause breakage. For instance, a query-pack update shifts finding structure; the adapter computes a new fingerprint, making an old finding appear brand new and blocking PRs needlessly. Or a ZAP add-on update alters auth automation, logging out test accounts mid-scan.

### 4.2. Component inventory to manage

| Component | Recommended pin/identifier | What to test on update |
| --- | --- | --- |
| Semgrep CLI/engine | Exact version or immutable image digest | Rule execution, parsers, JSON schema, runtime |
| Semgrep ruleset | Repo commit, immutable digest, or exact version | True/false positive fixtures, scan scope |
| CodeQL CLI/Action | Version/pinned action/image per policy | Database create, build/extraction, analyze |
| CodeQL query packs | Pack lock/version and download source | Query results, rule IDs, SARIF/code flows |
| ZAP core | Exact version/image digest | Proxy, APIs, auth integration, reports |
| ZAP add-ons/automation jobs | Version inventory and plan/profile | Job configs, crawler/active/passive behavior |
| CI actions/plugins | Pinned commit/digest where appropriate | Permissions, workflow semantics, artifact handling |
| Runtime/OS/build | Runner image/JDK/Node/architecture | Dependencies, memory, cache, TLS/network |
| Report adapter | Adapter commit/schema version | Parsing, normalization, fingerprints/dedup |
| Policy evaluator | Policy version & approved changes | PASS/WARN/BLOCK/INCOMPLETE/exceptions |
| Authentication fixtures | Test-user setup, workflow version | Session refresh, role/tenant canaries |

**Pinning** enables reproducibility yet must never become a policy of “never update.” Pair pinning with a **schedule to review advisories and upgrade**, test compatibility, and roll out cleanly.

### 4.3. Distinguishing versions, digests, and configuration fingerprints

- **Version** strings state what the publisher named a release; they do not guarantee identical bytes if registries/tags are mutated.
- **Digest** identifies the exact bytes of an image or file; use when proving which artifact ran.
- **Configuration fingerprint** captures rules, exclusions, profiles, and flags; two runs with identical engine versions can differ if configs changed.
- **Commit SHA** identifies a source revision, yet does not prove a DAST deployment runs an artifact built from that commit.
- **Query pack lock** aids reproducing dependency/query combinations; log exactly how the workflow resolves packs.

Values like `scanner: latest` or `version: stable` are inadequate for audits or false-positive comparisons. Capture **actual runtime-observed values**.

### 4.4. Example scan configuration manifest

```yaml
# Illustrative internal schema — not captured from a live run.
run_id: "tool-life-demo-014"
source_commit: "<full-source-commit>"
ci_runner_image_digest: "<immutable-runner-image>"
engines:
  semgrep:
    version: "<captured-version>"
    image_digest: "<verified-if-containerized>"
    ruleset_ref: "<approved-ruleset-commit>"
    config_digest: "<sha256-of-real-config>"
  codeql:
    cli_version: "<captured-version>"
    query_pack_ref: "<resolved-query-pack-version>"
    database_source_commit: "<verified-source-commit>"
    extraction_status: "VALID_OR_PARTIAL_OR_FAILED"
  zap:
    core_version: "<captured-version>"
    addons_ref: "<captured-addon-inventory>"
    automation_plan_digest: "<sha256-of-real-plan>"
    target_image_digest: "<verified-test-deployment>"
integration:
  report_adapter_version: "<adapter-commit>"
  gate_policy_version: "<approved-policy-version>"
  evidence_schema_version: "tool-lifecycle-v1"
```

Never copy placeholders into audit logs as proof. If a value went uncaptured, record `NOT_CAPTURED` with an action owner rather than guessing versions from the current environment post-scan.

### 4.5. Hash actual artifacts rather than guessing from tags

When receiving an approved ruleset archive or scanner binary, compute **SHA-256** over exact bytes before and after staging into internal storage:

```bash
# Example on a lab system with sha256sum on a readable file.
sha256sum -- ./approved-scanner-bundle.tar.gz
```

On Windows PowerShell:

```powershell
Get-FileHash -LiteralPath '.\approved-scanner-bundle.tar.gz' -Algorithm SHA256
```

A digest verifies **file bytes match a reference value**; it does not prove publisher authenticity if an attacker could swap both the file and the hash list. When publisher authentication is needed, verify **signatures, trust roots, or controlled distribution channels**, recording exact versions, timestamps, and configurations. An archive's digest does not match an extracted binary's digest; each artifact carries its own hash.

## 5. Support lifecycles, updates, and patching accountability

### 5.1. Questions to verify per exact version/edition

Before selecting or keeping a tool, confirm:

1. Does the active version sit in a **supported release channel**?
2. Are **maintenance, security patching, and EOL/EOS policies** published for core, add-ons, actions, and APIs?
3. Who publishes advisories? Is there a feed, alert channel, or CVE/security notice workflow?
4. If the scanner itself has a vulnerability, **who triages, approves patches, updates, and verifies**?
5. Do release notes document parser changes, query semantics, dependencies, output schemas, and config migrations?
6. Is there a rollback path if a new version breaks scans or causes false blocks?
7. For SaaS, what are the notice windows and version-pinning options when APIs/rules/defaults change?
8. If a plugin/add-on goes unmaintained, what alternatives exist?

**Never invent EOL dates from guesses.** Support windows and tool policies change; log **verification source, check date, version/edition, and accountable owner** in the selection record.

### 5.2. Update types carry distinct checks

| Update | Typical benefit | Risks to control |
| --- | --- | --- |
| Scanner security patch | Fixes flaws in the tool or dependencies | CLI/config compatibility, signature/source trust |
| Engine major/minor | Parsers, speed, new language support | Scan failures, shifted reports, higher resource draw |
| Semgrep ruleset | Additional patterns/frameworks | False positives, fingerprint drift |
| CodeQL query pack | Improved dataflow models and queries | Query IDs/severities/costs, DB compatibility |
| ZAP core/add-on | Protocols, crawling, active/passive checks | Auth, scope, rates, side effects, report schema |
| CI plugin/action | Runner compatibility and API updates | Permissions/secret exposure, workflow behavior |
| Build/runtime dependency | Java/Node/OS updates | Extractors, tool boot, TLS, container support |
| Normalizer/policy | Dedup, decision quality | False blocks or lost evidence |

Avoid bundling all upgrades simultaneously when you need to isolate why outputs changed. Roll out in **verifiable change layers**, unless an emergency security patch requires expedited action with compensating controls.

### 5.3. Regular and emergency update tracks

A practical policy maintains **two tracks**:

**Normal track:** periodically review advisories/changelogs, triage risk, pick candidate versions, run compatibility and detection regressions, canary on a few repos/staging, roll out, monitor, and update records.

**Emergency track:** when a high-impact flaw hits a scanner/runner/integration, assess asset exposure, restrict permissions or temporarily disable risky features per approval, verify the patch, and deploy under control—logging skipped checks for follow-up verification. Never skip scope/secret reviews purely for speed.

Schedules like “weekly” or “quarterly” are **example cadences**, not universal mandates. Teams set frequency based on risk, exposure, and ops capacity.

## 6. Evaluating support capacity: community, vendor, and internal teams

### 6.1. “Has documentation” does not equal incident resolution

Tools may be supported via **docs, issue trackers, forums, communities, commercial contracts, internal platform teams, or integrators**. These are distinct channels—never treat a public issue tracker as a binding SLA.

For example, when a CodeQL update breaks database creation in a complex Java build, responders need deep **build/extraction** expertise. When ZAP drops sessions, responders must understand **Context, Authentication, Session Management, proxies, SSO, and test fixtures**. When Semgrep misfires on an internal sanitizer wrapper, responders need **rule syntax, taint models, and source→sink** skills rather than just saying “add an ignore.”

### 6.2. Seven support evaluation criteria

| Criterion | Questions to ask | Valuable evidence |
| --- | --- | --- |
| **Support scope** | Which editions, platforms, integrations, and add-ons are covered? | Contract/docs for exact version |
| **Intake process** | Who may open tickets? Which languages, channels, and hours? | Support and escalation procedures |
| **Responsiveness** | When scanners break or false-block CI, how are issues handled? | SLA/SLO or explicit bounded expectations |
| **Technical depth** | Does support cover query/rule tuning, parsers, CI, auth, protocols? | Trial support scenarios |
| **Product changes** | How are API/schema changes and deprecations communicated? | Changelogs, migration guides, notices |
| **Security & data** | Are product vulnerability reporting and debug-data privacy defined? | Security policies, data-processing terms |
| **Self-reliance** | If the vendor is unreachable, can internal staff recover pipelines? | Runbooks, trained owners, rollbacks |

If a contract promises **response times** without promising **resolution times**, separate them explicitly. Never claim bugs will be patched within X hours if terms cover only ticket acknowledgment.

### 6.3. Impact taxonomy for requesting support

An internal taxonomy might classify:

| Incident | Impact | Recommended resolution path |
| --- | --- | --- |
| Compromised scanner or leaked credentials | Direct security incident | Incident response, isolate rights, advisory/patch, urgent escalation |
| CodeQL fails to extract critical module | Lost SAST coverage | Halt “complete” claims; build/extractor specialist |
| Semgrep update causes mass false blockers | CI disruption | Canary-rollback rules, triage, rule-author support |
| ZAP loses authenticated session | Invalid DAST outputs | Inspect auth/SSO/Context/fixtures; pause active scans |
| Report parser fails on new SARIF/JSON | No evidence/gate output | Revert adapter or update schema mapping |
| Low-priority feature request | Non-blocking | Product/extension roadmap backlog |

**Tool incident severity** differs from **application finding severity**. A scanner outage may block a release without proving the app is vulnerable; the proper state is **`ANALYSIS_INCOMPLETE`/`OPERATIONAL_INCIDENT`**.

### 6.4. Proof-of-concept support trials

Do not just ask “is support included?” Submit three **bounded lab problems** through authorized support channels:

1. A reproducible SAST rule false positive with synthetic code and exact framework version.
2. A CodeQL extraction/compile failure with secrets scrubbed from build logs.
3. A staging ZAP authentication failure using synthetic accounts—never real cookies/tokens.

Evaluate responses: **did they grasp the root cause, explain why, suggest verification steps, state responsibility boundaries, and provide clear escalation?** Never spam volunteer community trackers or hold them to paid contractual obligations.

### 6.5. The internal team is part of “support”

Even with a commercial vendor, assign at least:

- **Tool owner:** versions, pinning, runbooks, policies.
- **Security rule owner:** tuning rules/query packs and triaging FPs.
- **Platform/CI owner:** runners, secrets, caching, artifact storage, permissions.
- **Application owner:** builds, test fixtures, auth, routes, remediation.
- **Risk/release approver:** exceptions, blocking levels, residual risk.

One person may wear multiple hats in small teams, yet sensitive actions—like **raising gate thresholds to ignore alerts** or **accepting risks**—need proper approval controls. Unowned tools quickly become “still installed, never maintained.”

## 7. Controlled update workflow: from advisory to rollout

### 7.1. Seven mini-gates of an upgrade

```mermaid
flowchart TD
    A["Advisory / release note / stack change"] --> B["Inventory exposure and owners"]
    B --> C["Choose pinned candidate + verify source"]
    C --> D["Compatibility lab / regression corpus"]
    D --> E{"Valid source, target, alerts and evidence?"}
    E -->|No| F["Fix config/rules or defer; record risk"]
    E -->|Yes| G["Shadow on representative repos / staging"]
    G --> H["Canary on limited CI lanes"]
    H --> I{"Safety, signal and performance acceptable?"}
    I -->|No| J["Rollback and investigate, preserve findings"]
    I -->|Yes| K["Controlled rollout + monitor + document"]
    J --> D
```

Emergency patches may compress phases, yet **never bypass data protection, target scope, or artifact verification**. Record any skipped checks and schedule follow-up verification.

### 7.2. Step 1: understand why you are updating

Common triggers:

- Security vulnerabilities in scanners, runtimes, or CI dependencies.
- Support for newer Java/framework/GraphQL/OpenAPI versions.
- Fixes for crashes, memory leaks, timeouts, or false-positive patterns.
- New queries/rules targeting priority vulnerability classes.
- API/schema updates needed by central dashboards.
- Approaching end-of-support on an older version **per verified sources**.
- Approved compliance or data residency mandates.
- New services adopting languages/architectures unsupported by current versions.

Rank **urgency, risk of staying on the old version, and risk of upgrading**. Temporary mitigations may bridge incompatible upgrades—for example, setting a noisy rule to `WARN` with an owner and expiry while preserving findings, rather than quietly disabling checks.

### 7.3. Step 2: verify artifact provenance

A scanner is privileged software reading **source code, workspaces, and sometimes test secrets/networks**. Enforce:

1. Use organization-approved repositories or registries.
2. Record exact versions, immutable digests where available, and checksums/signatures per trusted mechanisms.
3. Control CI actions/plugins and dependency chains; never execute unverified dynamic download scripts on runners holding secrets.
4. Apply least-privilege network/identity access; separate untrusted PRs from privileged publishers.
5. Inspect changelogs, release notes, and dependency advisories.
6. Archive metadata needed to revert cleanly if the upgrade fails.

**Checksums hosted on the same untrusted channel** only confirm consistency within that channel; publisher authentication requires trust roots, signatures, or controlled distribution repos.

### 7.4. Step 3: use a “golden corpus” to catch regressions

A **golden corpus** is a small, representative set of code/API fixtures with reviewer-verified expected results:

- SAST positives: truly risky source→sinks matching hypotheses.
- SAST negatives: properly mitigated code, e.g., SQL binding or output encoding.
- SAST framework-specific: internal wrappers, interprocedural paths, generated code.
- CodeQL extraction: Java modules build cleanly and are genuinely analyzed.
- DAST positive baselines: valid user/tenant, existing resource, contract-valid JSON responses.
- DAST security negatives: cross-role object reads denied; invalid CSRF tokens do not mutate state.
- DAST guardrails: out-of-scope requests rejected, stop policies trigger.
- Output contracts: JSON/SARIF parsers, code-flow refs, finding fingerprint matching.

Keep the corpus **fixed and versioned**, rather than testing solely against fast-changing live apps. When a new scanner emits extra findings in the corpus, triage them: they may be real improvements, false positives, or semantic shifts.

### 7.5. Step 4: shadow/canary before blocking

On the exact same revision and scope, run **current and candidate versions** independently:

```text
Candidate version A (current):
  source = commit C
  ruleset = R_A
  tool version = V_A

Candidate version B (proposed):
  source = commit C
  ruleset = R_B
  tool version = V_B

Compare:
  scan health / extraction / auth validity
  planned target coverage
  confirmed true-positive & false-positive fixtures
  alerts changed and why
  resources / runtime / cost
  raw report schema / annotation / policy behavior
```

To isolate **engine updates**, hold the ruleset constant where feasible. To evaluate an **entire upgrade bundle**, update both engine and rulepack while explicitly noting alert deltas cannot be pinned to one variable. Shadow runs must never act as enforced gates before policy approval.

### 7.6. Step 5: go/no-go rollout criteria

Sample checklist:

| Check group | Pre-rollout requirement | If failed |
| --- | --- | --- |
| Integrity & provenance | Candidate binary/image has verified origin/version | Do not deploy |
| Semgrep config/parse | Rules load, planned files/languages analyzed | Classify `INVALID`/`PARTIAL` |
| CodeQL extraction | New DB matches exact commit, modules/build valid | Never treat “clean” SARIF as proof |
| ZAP auth & routes | Canary verifies identity; targets match build/role | Halt session-dependent active scans |
| Positive/negative fixtures | Essential checks retain detection | Investigate models/rules/config |
| False-positive impact | Noise fits approved triage capacity | Tune or revert rule to WARN |
| CI resource budget | Runner RAM/CPU/duration fit policy | Optimize lanes/runners first |
| Report/gate compatibility | Raw parse, normalize, dedup, and policy work cleanly | Block production upgrade |
| Security/data handling | No source/token leaks or out-of-scope network calls | BLOCK update, run incident process if needed |
| Rollback readiness | Old version and matching config remain cleanly retrievable | Complete recovery plan first |

Never demand “the candidate must emit the exact same alert count as the old version”: upgrades can catch **real new vulnerabilities**. What matters is **explaining every delta** without unacceptable drops in reliability or coverage.

### 7.7. Steps 6–7: rollout, monitoring, and rollback

Post-canary:

- Roll out incrementally across selected repos, CI lanes, or staging envs.
- Record timestamps, policy versions, and before/after scanner/rulepack inventories.
- Monitor pipeline failures, execution times, false blocks, auth validity, and missing evidence.
- Keep ability to revert **engine, rulepack, add-ons, adapters, and configs** coherently.
- Log an incident/rollback record with owner and reason without deleting raw findings.
- Schedule re-checks whenever upgrades are deferred or noisy rules sit in WARN.

**Rolling back a scanner does not roll back remediations.** Verified code fixes stay intact while tooling temporarily reverts. Conversely, rolling back an application deployment to an older vulnerable build invalidates prior “verified fixed in prod” statuses independently of scanner versions.

## 8. Post-update compatibility and detection regression suite

### 8.1. SAST matrix for Semgrep and CodeQL

| Test case | Positive control | Negative/control | What to record |
| --- | --- | --- | --- |
| Java SQL injection | Input concatenated into SQL text reaching driver sink | JDBC values passed via proper bind API | Rule IDs, source/sink, codeflows, false alerts |
| Frontend XSS | Untrusted input reaching dangerous DOM/HTML sink | Context-appropriate text API/output encoding | Parser support, DOM/framework models |
| File/path traversal | Untrusted path reaching unconstrained file access | Server-side mapping/root containment | Dataflow and path API models |
| Command execution | Input concatenated into shell command | Safe `argv` API, allowlist where needed | Rule/path reachability, framework barriers |
| Authorization/API | Missing object policy in service per test pattern | Verifiable owner/tenant check at boundary | Rule fit; DAST/integration to confirm |
| Multi-module extraction | Source A calls sink in module B | Simulated build with proper deps | CodeQL extraction and cross-module resolution |
| Existing reviewed FPs | Valid sanitizer/bind wrapper | No broad suppressions needed | Precision regression |

Positive sets hold **synthetic lab-only flawed code**, never deployed to production and not necessarily requiring full exploitation. Reviewers assign each sample an **expected hypothesis**; if a tool omits that construct by design, record **`OUTSIDE_TOOL_CAPABILITY`** instead of penalizing arbitrarily.

### 8.2. CodeQL requires checking databases before reading findings

A frequent mistake:

```text
Before update:
  Database created from commit C
  Java extraction: 5/5 planned modules
  Query suite: security pack P

After update:
  Database created from commit C
  Java extraction: 2/5 modules due build change
  SARIF results: 0
```

The right conclusion is **`ANALYSIS_INCOMPLETE`**, not “new CodeQL has fewer false positives.” Fix build/extraction, verify the source revision, and rerun. Syntactically valid SARIF **does not guarantee completeness**.

### 8.3. DAST requires checking sessions and route reachability

For ZAP, build a staging test profile:

```text
Target host: orders.staging.example.test
Expected deployed image digest: D_test
Test identities: alice-test (tenant A), bob-test (tenant B)
Approved routes: GET /api/orders/{id}, POST /api/orders/{id}/cancel
Auth canary: GET /api/me → accurate subject/tenant + JSON
Positive baseline: Alice GET ORDER-A → 200 JSON owner=A
Negative authorization: Bob GET ORDER-A → no A data
Stop: 429 burst, 5xx health degradation, unexpected side effects
```

After updating core/add-ons or auth integrations, inspect **ZAP History, cookie/session refresh, final URLs, `Content-Type`, and route evidence**—not just alert totals. If every protected request returns `302 /login → 200 HTML`, the scanner may emit 0 alerts while **protected coverage is zero**.

### 8.4. One corpus is insufficient without out-of-sample checks

Golden corpora catch known regressions, yet tools can **overfit** fixed samples. Supplement with:

- Samples matching actual framework versions in production use.
- Representative projects/routes outside the golden corpus.
- Cross-module/async/config paths unsimulated in the corpus.
- Independent code reviews and runtime tests where warranted.
- Expert triage of new findings during canary runs rather than dismissing them to force parity.

Passing `20/20` golden fixtures does not mean “detects 100% of vulnerability classes”; it proves **defined checks did not regress** within that scope.

### 8.5. Comparing across two axes: detection effectiveness and stability

Hypothetical numbers:

| Metric | Current version | Candidate | Interpretation needed |
| --- | ---: | ---: | --- |
| Confirmed fixture positives detected | 18/20 | 19/20 | Potentially stronger; inspect remaining miss |
| Clean fixture false positives | 2/20 | 5/20 | Higher noise; triage cost rises |
| Java modules extracted | 5/5 | 5/5 | Equivalent test coverage |
| Median CI scan time | 6 min | 8 min | Check budget/caching |
| Valid DAST protected targets | 9/10 | 7/10 | Auth/crawler regression needs investigation |
| Output parser/normalizer contract | PASS | FAIL | Not ready for rollout |

All numbers are **illustrative**, not real measurements of Semgrep, CodeQL, or ZAP. Never promote a candidate solely because `19/20 > 18/20` if it simultaneously **drops protected DAST coverage, breaks report parsers, or busts runner budgets**.

## 9. CI/CD operability and reproducibility

### 9.1. “Works on my machine” is insufficient

In CI, evaluate:

- OS/architecture/CPU/RAM fit; CodeQL DB extraction in particular can be resource-heavy.
- Execution durations across PR vs. full branch vs. staging DAST.
- Dependency downloads and caches with controllable versions/sources.
- Offline/restricted-egress capability if mandated by policy.
- Permissions for source/artifacts/registries and short-lived test secrets.
- Runner cancellation, timeouts, retries, cache invalidation, and cleanup.
- Raw report formats, status logs, and valid outcomes on non-zero exits.
- Self-hosting feasibility if mandated by data/architecture, with matching ops/security.
- Stability on chosen Linux/Windows/macOS or container architectures.
- Sandboxing active DAST and throttling rates/side effects.

A tool requiring manual setup on one engineer's machine brings high onboarding and recovery cost regardless of detection scores. Favor **versioned installs, declarative configs, and repeatable runbooks**.

### 9.2. Dedicated lanes reduce resource pressure

| Lane | Purpose | Technical examples |
| --- | --- | --- |
| Local/developer | Early feedback without slowing PRs | Fast Semgrep rule subset; security unit tests |
| Pull request | Block high-confidence new regressions | CI-fit Semgrep/CodeQL, changed-code policy |
| Protected branch/build | Full analysis of planned modules | Full SAST, build/extraction verification |
| Staging release candidate | Verify deployed artifact + auth/fixtures | ZAP passive + authorized targeted active checks |
| Scheduled deep scan | Broad periodic coverage | Extended query/rule suites, browser/API role matrices |
| Production promotion | Evidence-driven release gate | Digest verification, policy approvals, zero destructive active scans |

This is a tiered pattern, not a mandate to run every tool on every PR. **Intentionally omitted lanes** must be documented in policy; **expected runs that crash or skip** must report **`INCOMPLETE`**.

### 9.3. Capturing exit status differs from “swallowing errors”

Illustrative Bash capturing original exit status:

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p evidence/raw-restricted evidence/status

if semgrep scan --config .semgrep/security.yml \
    --json --output evidence/raw-restricted/semgrep.raw.json . \
    > evidence/raw-restricted/semgrep.stdout.log \
    2> evidence/raw-restricted/semgrep.stderr.log; then
  scanner_rc=0
else
  scanner_rc=$?
fi

printf '{"tool":"semgrep","exit_code":%d}\n' "$scanner_rc" \
  > evidence/status/semgrep-execution.json

# Collector/validator runs separately even if the scanner fails,
# while final security gate inspects both scan health and findings.
exit "$scanner_rc"
```

This only shows **preserving the raw exit code**, not classifying outcomes. Real pipelines need CI `always()`/`finally`/`post` hooks to collect raw/status/error logs on step failures, plus handling hard runner kills (never assuming cleanup always runs).

Non-zero exit codes can reflect **policy findings via fail-on-results flags**, config/parse errors, or system crashes. Never hardcode “exit 0 = 0 vulnerabilities.”

### 9.4. Preserving raw evidence across format changes

Semgrep JSON, CodeQL SARIF, and ZAP JSON/HTML schemas evolve across releases. When updating tools or adapters:

1. Keep **raw outputs intact** with run IDs, hashes/sizes, and versions.
2. Run parsers/normalizers against **contract tests** on both legacy and new fixtures.
3. Log dropped/renamed fields and mappings (tool-native IDs, severities, confidence, code flows).
4. Never delete raw results when reviewers mark false positives.
5. Never synthesize fake “0 findings” files when scanners emit no report.
6. If evidence upload fails, mark **`EVIDENCE_CAPTURE_FAILED`**; never declare audit-ready.

**A clean schema parse does not prove complete scanning.** Store execution, source/target provenance, and coverage alongside results.

### 9.5. Security boundary of CI tools

Scanners hold sensitive privileges: reading source, fetching dependencies, pulling registries, using ZAP test accounts. Before upgrading or adding plugins:

- Enforce supply-chain controls; pin tool containers/actions per policy.
- Isolate untrusted PR runners from signing keys and publish credentials.
- Avoid passing secrets via process CLI arguments or verbose logs.
- Restrict outbound networks and DAST target allowlists.
- Prevent PRs from swapping allowed hosts for external domains.
- Never publish ZAP HARs/sessions or cookie-bearing reports as public artifacts.
- Use synthetic fixtures; revoke test sessions and clean up per lifecycle.
- Enforce retention and ACLs on the security evidence store.

High detection accuracy never offsets the risk of a **scanner leaking source/tokens or probing out-of-scope targets**.

## 10. Scoring tools: mandatory conditions first, weighted scores second

### 10.1. Why picking the highest total score can backfire

A tool might score sky-high on rules, UI, and speed yet **violate policies against uploading source**, fail on a core build framework, omit auditable scan states, or lack maintenance once dependencies go unsupported. Fast runtime cannot **compensate for data-policy violations** or blind spots in critical business paths.

Apply **two tiers**: (1) PASS/FAIL hard gates on non-negotiable constraints, and (2) weighted scoring among candidates passing all hard gates. Document owners and rationale per requirement.

### 10.2. Knockout conditions (hard gates)

| Condition | Verification method | If failed |
| --- | --- | --- |
| Fits data/secrets policy | Dataflows, storage, exact edition terms, config tests | Reject that deployment mode |
| Runs on authorized architecture | CI runners, OS, registries, proxies, lab networks | Infeasible |
| Covers required languages/frameworks & critical paths | Golden corpus and representative source/route samples | Add compensating tech/tools or reject |
| Emits traceable raw/status/evidence | JSON/SARIF/reports, source/target/run provenance | Insufficient for audit gates |
| Updatable/patchable for security | Advisory feed, version/support ownership, rollback | Compensating control or reject by risk |
| DAST bounds scope/impact | Host allowlist, auth canary, rate, stop/cleanup | Active scanning disallowed |
| Approved licensing/legal terms | Legal/procurement sign-off for exact edition/deployment | Not approved for use |

Strict self-hosting can be a hard gate for sensitive workloads without being universal. Conversely, **never running unauthorized active DAST** is a non-negotiable safety boundary.

### 10.3. Illustrative weighted rubric

| Criterion | Weight | Example evidence |
| --- | ---: | --- |
| Stack fit and real coverage | 20% | Builds, parsers/extractors, role/route fixtures |
| Upgrades and recovery | 15% | Shadow updates and rollback drills |
| Support/operations | 15% | Support trials, owners, failure runbooks |
| Detection quality/noise | 15% | Reviewer-confirmed positives/false positives |
| CI/CD and evidence | 10% | Latency, report schemas, invalid-run handling |
| Data protection and supply chain | 10% | Privacy, runner rights, provenance |
| TCO and scalability | 10% | Workload/triage/license scenarios |
| Exit strategy/portability | 5% | Exports, adapters, migration pilots |
| **Total** | **100%** | |

Define 1–5 per criterion (1 = fails to meet, 3 = meets with limits, 5 = thoroughly verified). Keep **`NOT_TESTED`** separate and lower confidence rather than defaulting to 3. You may enforce **minimum floors** per criterion to prevent one weak dimension from hiding behind high totals.

### 10.4. Formula and calculation example

With percentage weights `w_i` and ratings `s_i` from 1–5:

\[
\text{Normalized score}=\sum_{i=1}^{n}w_i\frac{s_i}{5},
\qquad \sum_i w_i=100.
\]

Two anonymous options **A and B, completely hypothetical data**, both passing hard gates:

| Criterion (order matching table above) | A | B |
| --- | ---: | ---: |
| Compatibility (20%) | 4 | 5 |
| Upgrades (15%) | 4 | 3 |
| Support (15%) | 3 | 5 |
| Detection (15%) | 4 | 3 |
| CI/evidence (10%) | 4 | 4 |
| Data (10%) | 5 | 4 |
| TCO (10%) | 3 | 2 |
| Portability (5%) | 3 | 4 |
| **Score / 100** | **76** | **77** |

A 1-point margin does not prove B wins in practice. Examine **weight sensitivity, measurement error, sample size, unquantified risks, and confidence**. Never map A/B onto Semgrep/CodeQL/ZAP without real benchmarks and contract terms.

### 10.5. Metrics that must never be conflated arbitrarily

- **Alerts** ≠ confirmed vulnerabilities.
- **Severity** ≠ confidence; confidence ≠ business impact.
- **Coverage** requires module or route/method/role/fixture denominators, not HTTP request counts.
- **Support response time** ≠ incident resolution time.
- **Vendor feature demos** ≠ approved features in your licensed edition.
- **Low TCO** ≠ low security risk.

Scorecards clarify **trade-offs**, never replacing technical triage or compliance requirements.

## 11. Total cost of ownership: zero license fee still carries operational cost

### 11.1. TCO components

```text
Total cost of ownership (evaluation period):
  license / subscription / procurement
  + CI compute, RAM, runner minutes, network and storage
  + initial integration and migration engineering
  + rules/query packs and custom tests maintenance
  + false-positive triage, duplicate reconciliation
  + support/onboarding/training and rotation of owners
  + evidence storage, privacy, retention, access audit
  + upgrade/rollback drills and operational incidents
  + developer/release wait time due to flaky/blocking checks
```

Not every line translates into exact dollars. Document **assumptions, estimate sources, variance ranges**, and separate one-time setup from recurring maintenance.

### 11.2. Quantitative runner and staffing example

Suppose **40 repositories**, each running **2 SAST scans/workday**, taking **7 runner-minutes** each across **20 workdays/month**:

\[
40\times 2\times7\times20=11\,200\text{ runner-minutes/month}.
\]

Suppose further **30 findings/week** need review, averaging **12 minutes/finding**; review labor alone is:

\[
30\times12=360\text{ minutes}=6\text{ hours/week}.
\]

These figures are purely synthetic, omitting concurrency, caching, CodeQL extraction, DAST staging, storage, edition pricing, and alert quality. Real estimates must draw from **CI telemetry, labor rates, and verified current quotes/terms**.

### 11.3. Model three scenarios

| Scenario | Key questions |
| --- | --- |
| Current, few repos | Are owners, CI budgets, data policies, and support processes in place? |
| Double repos/teams | How do license tiers, runner capacity, support SLAs, and reviewer load scale? |
| Complex stacks/SSO/multi-module | How much do build/extraction, custom rules, auth fixtures, and consulting rise? |

Never assume linear cost growth: check concurrency caps, pricing tiers, storage retention, cross-region fees, and migration effort. **A noisy tool with low true-positive yield** can cost more in review hours than a slower tool delivering clean signals.

### 11.4. Switching cost is part of sustainability

Replacing a tool may require migrating:

- Baselines, finding IDs, decision histories, suppressions.
- Semgrep custom rules or CodeQL queries into alternative paradigms.
- ZAP contexts, session scripts, crawlers, and API imports.
- CI integrations, report adapters, policy gates, access controls.
- Golden corpora and test fixtures.
- Triage/runbooks and staff training.
- Retained raw evidence under policy.

Without exportable data and normalized schemas, exit costs climb and **vendor lock-in** deepens. Assess exit strategies upfront, not when contracts or tech hit EOL.

## 12. Licensing, data rights, and supply-chain safety

### 12.1. Usage models must match editions and terms

Never lump together **core engines**, **rule packs**, **query packs**, **managed cloud services**, **CI actions**, **add-ons**, **enterprise features**, and **support contracts**. Even under one brand, each can carry different licenses, billing metrics, and support terms.

With legal/procurement, build a verification table:

| Item to verify | Question requiring written basis |
| --- | --- |
| Edition/tier | Are all desired features actually included in the chosen tier? |
| Usage scope | How do terms count CI, developers, repos, scans, code lines, and environments? |
| Customization | Permitted to write/retain/redistribute custom rules/queries/integrations? |
| Source/data processing | What leaves, where is it stored, and what are retention/deletion terms? |
| Support | Are channels, hours, scope, response SLAs, and escalation explicit? |
| Renewal & termination | Notice periods for price/term hikes, data export, transition windows? |
| Audit/export rights | Can raw findings, triage history, configs, and evidence be archived independently? |
| Third parties | Actions/plugins/subprocessors and associated liabilities? |

These are **questions to ask**, not assertions about current Semgrep, CodeQL, or ZAP terms. Proposals must log **edition, version, official docs/contracts, and verification date**—never relying on stale assumptions.

### 12.2. Inspecting data egress paths

```mermaid
flowchart LR
    A["Private repo / test traffic"] --> B["Scanner in CI"]
    B --> C{"Leaves internal environment?"}
    C -->|No| D["Restricted internal evidence store"]
    C -->|Yes, approved| E["Approved managed service"]
    E --> F["Retention / access / export / deletion requirements"]
    D --> G["Derived redacted findings"]
    F --> G
```

Never assume a CLI is **always 100% offline** or a cloud service **always uploads full source**. Real behavior depends on edition, telemetry, configs, APIs, and enabled features. Check **the exact deployment version**, logging data types, destinations, TTLs, access controls, and deletion steps.

### 12.3. Data zones ranked by risk

| Zone | Example contents | Controls to inspect |
| --- | --- | --- |
| Source checkout/build | Proprietary source, dependency configs | Runner isolation, token scopes, cache policy |
| DAST sessions/History/HAR | Cookies, JWTs, reset URLs, requests/responses | Staging synthetic fixtures, restricted raw store, TTL |
| Semgrep/CodeQL raw reports | Code paths/snippets, source/sink, stack traces | Repo-aligned ACLs, encrypted storage |
| Normalized findings | Rule IDs, sanitized locations, decision statuses | Least privilege, auditing, linked source |
| Tool policies & exceptions | Allowlists, suppressions, risk acceptances | Trusted review/approval, version history |
| Signing/attestation | Manifest hashes/signing keys | Isolated from untrusted PR runners |

Reports can **hold secrets leaked by the app itself**; tooling must never spread those secrets into PR comments, public chat channels, or broad-access downloads. Minimizing capture at the source, RBAC, tested redaction, and leak response are **tool/integration selection criteria**, not afterthoughts.

### 12.4. Updates swap a privileged dependency

Scanners read internal code, run parsers, invoke build tools, touch networks, and hold test credentials. Before promoting a new version:

1. Verify registry/distribution origins, digests, or signatures per policy.
2. Record artifact and dependency provenance, plus SBOMs where applicable.
3. Pin CI actions/plugins and containers to appropriate immutability levels.
4. Restrict filesystem, secret, and egress privileges.
5. Block untrusted PRs from editing policies, scanner targets, or publishing raw artifacts.
6. Monitor security advisories for scanners and their dependencies.
7. Test rollbacks to reproduce pipelines from previously approved versions.

A **self-computed checksum on an untrusted download** does not authenticate the author; publisher verification requires trust roots, signatures, or controlled distribution repos. SBOMs aid inventorying and CVE tracking without guaranteeing component safety alone.

### 12.5. Active DAST selection hinges on safe testing controls

For ZAP or similar DAST tools, check:

- Enforced allowlists for hosts, environments, routes, and methods.
- Configurable rate, concurrency, time caps, and stop conditions.
- Clean separation between **passive** and **active** modes.
- Synthetic fixtures, cleanup, TTLs, and isolated role/tenant accounts.
- Exclusions for real payments, external emails, webhooks, and non-rollbackable actions.
- Proper state transitions/halts when sessions expire or the app goes unhealthy.
- Support for `PARTIAL`/`NOT_TESTED` status and coverage evidence in reports.

Picking the “most aggressive” active scanner helps nothing if the team **cannot run it safely, lacks positive controls, and cannot tell when it fell back to the login screen**.

## 13. Governance: who updates, who reviews, and who owns risk?

### 13.1. Suggested operational RACI

| Activity | Tool owner | Security reviewer | Platform/CI owner | App owner | Release/risk approver |
| --- | --- | --- | --- | --- | --- |
| Inventory versions and advisories | **R** | C | C | I | I |
| Pick candidates, pin sources | **R** | C | **R** | C | I |
| Golden corpus and rule/query QA | C | **R** | C | **R** | I |
| CodeQL extraction/build compatibility | C | C | **R** | **R** | I |
| ZAP auth/route fixture validation | C | **R** | C | **R** | I |
| Triage false positives | C | **R** | I | **R** | I |
| CI security/secret data handling | C | C | **R** | I | A |
| Update rollout/rollback | **R** | C | **R** | C | A when needed |
| Risk acceptance/exceptions | I | C | I | R | **A** |

Legend: **R** Responsible, **A** Accountable/final approver, **C** Consulted, **I** Informed. This illustrative table must assign one **clear A per decision** per org size and policy. Individuals may hold multiple roles in lean teams, yet self-approving exceptions inside one's own PR must be restricted.

### 13.2. Scanner change record

Each upgrade can track:

```yaml
change_id: "tool-update-demo-042"
tool_scope: ["semgrep-cli", "rulepack"]
current_ref: "<verified-old-versions>"
candidate_ref: "<verified-new-versions>"
trigger: "compatibility-and-security-maintenance"
approval_ref: "<review-workflow-id>"
owners:
  tool: "security-platform-team"
  application: "orders-team"
test_evidence:
  golden_corpus: "<run-id>"
  shadow_comparison: "<run-id>"
  ci_contract: "<run-id>"
  secret_handling: "<validated-check>"
go_no_go: "PENDING_REVIEW"
rollback_ref: "<approved-previous-artifact-and-config>"
follow_up: "<owner-and-review-date>"
```

This is a synthetic record, **not a substitute for real approval signatures or test outputs**. Never trust a self-authored `approved: true` flag in a PR; approvals must come from identity- and permission-enforced workflows.

### 13.3. Tool health review cadence

Periodic health reports should track:

| Signal | Meaning |
| --- | --- |
| Engine/rulepack age & advisory status | Which items need update review, which feeds monitored |
| Valid scan rate | Fraction of runs hitting exact source/scope/targets |
| CodeQL extraction coverage | Planned modules vs. actually extracted |
| Semgrep parse/config failures | Dropped rules or files |
| ZAP auth/health/crawler validity | How well login-gated targets are reached |
| Noise by rule | Reviewed false positives/duplicates with denominators |
| PR/release latency | Developer friction and stability |
| Support incidents | Incident classes, evidenced response/recovery times |
| Security regressions caught | Real flaws caught pre-release |
| Exceptional suppressions & expiry | Unresolved backlog debt |
| Evidence completeness | Raw/status/manifest presence and access controls |

**Dropping alert counts do not prove improvement** if valid scan rates fell too. Never incentivize teams to silence rules or omit modules just to paint KPIs green; place **coverage and detection regressions** right beside noise metrics.

### 13.4. Documentation to own long-term

Adopted tools require living documentation:

- Purpose, scope, and flaw classes outside tool suitability.
- Version/pinning inventory for rules/add-ons/CI integrations.
- Installation/recovery/rollback runbooks.
- Auth/fixture/scan plans and stop policies.
- Report schemas/normalizers, provenance, and manifests.
- Triage workflows, FP appeals, and risk exceptions.
- Support/advisory contacts and update cadences.
- Golden corpora/test contracts and promotion rules.
- Backup/restore/export/exit plans.
- Owners/successors, onboarding, and access rights.

If knowledge lives solely in one engineer's head, the **bus factor** is low: when they leave, updates stall or scans run unread.

## 14. Short runbook for a scanner upgrade

### 14.1. Before the change

1. Snapshot **test targets**: commit, deployed build, CI runner, test env.
2. Snapshot **tool inventory**: CLI, query/rule packs, add-ons, actions/plugins, config digest.
3. Read release notes/advisories and state **expected changes**.
4. Pick a stack-matched golden corpus of positive and negative fixtures.
5. Define go/no-go criteria, stop conditions, budgets, and accountable owners.
6. Verify the old version/config remains cleanly restorable—never rely on a `latest` tag.

### 14.2. During shadow and canary

```text
PRE:
  tool provenance and policy permissions valid
  source/target consistent between old and candidate

SAST:
  parser and config load
  CodeQL extraction and modules verified
  positive/negative detection corpus
  raw reports valid and mapper compatible

DAST:
  deployed digest and health verified
  login/session/role/tenant canary valid
  route/method/fixture targets reached
  passive/active scope and stop limits enforced
  no unauthorized side effects

OPERATIONS:
  CPU, RAM, job duration, CI queue and artifact size
  support/escalation path works
  rollback can restore pipeline with evidence
```

If a core piece breaks, mark **`INCOMPLETE`/`NO-GO`** for rollout even if the new scanner emits some findings. If only one new rule causes false blocks, consider **temporarily setting it to `WARN`** with an expiry and owner while verified high-priority rules remain active—never disable the whole scanner broadly.

### 14.3. After the change

- Archive manifests/versions and shadow/canary outcomes by run ID.
- Monitor detections, false blocks, support incidents, and resource budgets.
- Confirm actions/policy engines check **original exit/health status**, preventing `continue-on-error` from turning failures into PASS.
- Update runbooks, training, and ownership lists.
- Conduct a post-change review recording keep/promote/rollback.
- Adjust baselines deliberately for rulepack updates.
- Log exceptions and unresolved gaps.

Rolling back may be right if CI adapters break, yet always retain **raw finding history** and schedule a retry once blockers clear—never treat reverting versions as “the risk disappeared.”

## 15. When must a tool be replaced? Exit strategy and continuity

### 15.1. Signals to revisit tool selection

Minor bugs do not warrant swapping scanners. Reopen selection when:

- Critical stacks outgrow parsers/extractors, leaving modules/routes **unable to be validly tested**.
- Support lifetimes or security maintenance no longer match risk, verified against official sources.
- Consecutive releases cause scanner crashes, false blocks, or missing evidence with no fix path.
- Vendor data-processing terms or source handling shift out of policy compliance.
- Breaking API/report schema changes make maintaining adapters prohibitively costly.
- License/compute/triage expenses breach approved budgets where better alternatives exist.
- DAST cannot run safely within organizational permissions.
- The tool loses owners, operators, runbooks, and alternative support.
- Unpatched supply-chain risks lack viable compensating controls.

**Verify real facts**, not rumors like “the project is dead” or “vendor is EOL soon.” A commercial policy shift does not strip analytical accuracy, and fewer commits do not prove abandonment. Check **sources, versions, dates, and exact impact on your use cases**.

### 15.2. Four options beyond just keep or drop

| Option | When appropriate | Limitations |
| --- | --- | --- |
| **Keep, increase monitoring** | No major risks; core requirements still met | Requires owner/advisory tracking |
| **Upgrade/tune** | Engine fits yet rules, integrations, or auth need updates | Regression/calibration effort |
| **Add complementary method/tool** | Scanner has blind spots yet stays valuable elsewhere | Increases TCO and dedup needs |
| **Migrate/replace** | Fails hard gates, support, or data policies | Risk of losing baselines/triage/evidence |

For example: Semgrep shines for fast checks on new code, CodeQL complements with deep taint paths, and ZAP observes runtime. An unmodeled CodeQL warning **does not automatically mean dropping Semgrep or ZAP**; it may simply need config tuning or paired tests.

### 15.3. What data and workflows must migrate?

An exit plan should list:

```text
Historical raw reports (Semgrep JSON, CodeQL SARIF, ZAP reports)
  → preserve as immutable references by original tool/version

Normalized logical findings
  → map native IDs, source/sink, location, severity and confidence

Triage/decision events
  → keep reviewer, reason, owner, approval and expiry

Baseline and suppression rules
  → revalidate, do not blindly bulk import ignores

CI policy and gates
  → recreate PASS/WARN/BLOCK/INCOMPLETE semantics

Test fixtures and scan plans
  → migrate source controls, auth/role and safe DAST coverage

Provenance/retention
  → carry audit links, hashes, data classification and deletion schedule
```

A normalized finding lacking an equivalent rule/sink in the new tool should transition to **`MANUAL_REVIEW`/`NOT_SUPPORTED`**, never “resolved.” Do not purge old raw evidence solely because a product was retired, unless governed by retention/privacy policy.

### 15.4. Dual-run before full cutover

When upgrading major versions or swapping SAST tools:

1. Pick representative repos/commits and the golden corpus.
2. Run both legacy and candidate tools on the **exact same source revision** within permissions and budgets.
3. Verify scanner validity, parsing, extraction, and actual scope.
4. Compare findings by hypothesis/source/sink, not just rule IDs and alert counts.
5. Triage unique candidate outputs: new capability, false positive, false negative, or unsupported?
6. Verify CI runtimes, raw/schema/normalizer paths, support routes, and data handling.
7. Run shadow policies, rehearse rollbacks, and simulate outages.
8. Cut over enforcement with policy approvals and clear owners.

For ZAP or other DAST tools, dual-run **never means firing two active scanners simultaneously at the same staging target** unrestricted; run sequentially against resettable fixtures or share passive traffic captures and approved targeted checks.

### 15.5. Architecture aiming to reduce lock-in

A tool-neutral logical interface might define:

```json
{
  "scan_run_id": "migration-lab-001",
  "tool": "example-scanner",
  "tool_version": "<verified>",
  "source_or_deploy_ref": "<commit-or-image>",
  "execution_status": "COMPLETED",
  "analysis_validity": "VALID",
  "scope_ref": "planned-scope-v1",
  "raw_report_ref": "restricted://example/raw-id",
  "normalized_findings_ref": "internal://example/findings-id",
  "coverage_ref": "internal://example/coverage-id",
  "policy_decision": "NEEDS_REVIEW"
}
```

This interface **is not a vendor-specific JSON standard**. It describes an integration-layer contract; still preserve tool-native fields and never invent `confidence`/`severity` where absent. Neutral adapters ease tool swaps, yet **cannot automatically make two engines detect identical issues**.

### 15.6. Contingency plan when a tool goes down

During a scanner outage:

- Record **`ANALYSIS_INCOMPLETE`/`TOOL_UNAVAILABLE`** whenever a required scan did not run.
- Keep other valid checks intact without claiming they replace full coverage.
- Check **approved alternatives**: security regression tests, manual reviews, other SAST/DAST tools.
- Apply policy-governed emergency exceptions with **scope, owner, approver, compensating controls, and expiry** when warranted.
- Backfill checks on the exact build/commit once tooling recovers.
- Never fabricate empty SARIF/JSON files to force green pipelines.

**Confirmed high-impact findings** are never waived merely because another scanner went down. Tool outages are operational issues; application risk decisions remain governed by policy and authorized owners.

## 16. End-to-end scenario: selecting and sustaining Semgrep–CodeQL–ZAP

### 16.1. Lab context

A hypothetical team owns:

| Component | Traits | Security needs |
| --- | --- | --- |
| `orders-api` | Java/Spring Boot, multi-module, role/tenant APIs | SQL injection, authorization, sensitive data |
| `admin-web` | JavaScript/TypeScript frontend | DOM XSS, CSRF/sessions, browser behavior |
| `report-worker` | Batch job without HTTP ingress | SQL, file/path, command execution |
| Staging gateway | Reverse proxy and test identity service | Headers, Host policy, auth, routing |

The team has least-privilege runners, staging test fixtures, and internal rule repos. The goal is choosing a testing stack for a **hypothetical 12-month horizon**, not predicting future commercial product releases.

### 16.2. First trial (synthetic observations)

| Item | Lab observation | Evaluation |
| --- | --- | --- |
| Semgrep | Fast on PRs; 3 FPs from unmodeled ORM wrappers | Tunable rule; keep in fast-feedback lane |
| CodeQL | Found cross-function path; extractor saw only 2/3 Java modules | **Failed validity**, fix build before comparing detection |
| ZAP | 0 alerts yet captured only login page for admin | **DAST `AUTH_FAILURE`**, not “web secure” |
| CI integration | Raw reports uploaded as broad-access artifacts | **Data-handling blocker**, re-scope storage |
| Support | New owner lacked runbooks/escalation paths | Sustainability gap |

Ranking solely off “Semgrep had fewer alerts than CodeQL; ZAP had 0 alerts” would fail badly due to **missing coverage and leaked data**. Fix hard gates and validity before weighing performance/precision.

### 16.3. Remediation actions

1. **SAST source validity:** capture full commits; fix CodeQL build/extraction to cover all three Java modules.
2. **Semgrep precision:** add golden fixtures for the ORM wrapper, review custom rules, and confirm zero lost TPs.
3. **ZAP auth:** configure Context, test users, auth canaries, and API journeys for admin/test tenants; active-scan only when valid.
4. **Evidence protection:** isolate raw SARIF/JSON/HAR in a restricted store; publish derived redacted views to PR dashboards.
5. **Version governance:** pin CLI/rules/queries/add-ons, keep change records, and schedule advisory checks.
6. **Support:** assign tool/CI/app/security owners and draft runbooks with escalation/rollback steps.
7. **Exit plan:** preserve tool-native exports, normalized contracts, and deduplication logic.

Once preflight passes, run shadow trials on candidate versions and measure **TP/FP corpora, extraction coverage, authenticated DAST target coverage, scan durations, and reviewer load**.

### 16.4. Task-based selection instead of “one winner”

A reasonable outcome:

```text
PR fast feedback:
  Semgrep pinned local rules + unit security checks

Full Java analysis:
  CodeQL with verified database/extraction and query-pack lock

Staging runtime verification:
  ZAP approved passive + targeted active profile
  + browser/API positive/negative regression assertions

Non-HTTP report-worker:
  SAST and integration tests
  DAST HTTP: NOT_APPLICABLE with review

Central evidence and governance:
  raw reports + provenance + validity + reviewer decisions
  policy gate = PASS/WARN/BLOCK/INCOMPLETE
```

This is an **illustrative architecture**, not a universal prescription that this trio fits every organization. Differing data, licensing, support, or stack demands may favor other candidates or splits.

### 16.5. One quarter later: sustaining through real changes

Suppose the team upgrades the Java framework and alters the login flow:

- Older Semgrep rules start misfiring more on ORM wrappers → open a rule-tuning and corpus test ticket without blindly blocking all PRs.
- CodeQL extraction drops from 3/3 to 1/3 modules → mark **`ANALYSIS_INCOMPLETE`**, fix the build, never claim 0 findings means safe.
- ZAP `/api/me` returns login HTML → mark **`AUTH_FAILURE`**, pause active scans on protected endpoints, update the auth canary.
- Normalizer breaks on a shifted report schema → preserve raw outputs, revert adapter or update contract.
- Security advisory hits a CI component → assess exposure/patch priority, run canary rollout.

Sustainability is not “freezing versions because they worked once,” but **upgrading with verification, catching degradation early, owning recovery, and keeping honest evidence during outages**.

### 16.6. Proposal template for approvers

```markdown
# Tool Lifecycle Decision — <date and approved scope>

Service groups: <repos/deployments>
Required security test coverage: <SAST/DAST/other>
Candidates and exact editions/versions: <references>
Hard gates passed/failed: <evidence>
Compatibility and golden corpus: <run IDs>
False positive/false negative findings: <reviewed details>
Upgrade, support and advisories: <verified source/date>
CI costs, resources and growth scenarios: <assumptions>
Data processing/license/legal decision: <approval>
Support ownership and escalation: <RACI>
Migration/export/rollback plan: <reference>
Residual gaps, N/A, incomplete targets: <list>
Recommendation and rationale: <decision>
Approval, effective date and review trigger: <record>
```

Populate with **sourced, dated evidence**, never claims like “vendor surely supports forever” or “0 alerts = zero bugs.” Credible proposals **state unknowns explicitly** alongside plans to verify them.

## 17. Scenario exercises with reference answers

Every exercise uses **lab environments, synthetic accounts, and non-sensitive data**, never unauthorized systems. For each case, state: **available evidence, gaps, right decision, and re-verification criteria**.

### Exercise 1 — Is the tool with fewest alerts the best?

Two scanners run on the same repository. Tool A emits 80 alerts, B emits 12. The team wants B for “fewer false positives.” Nobody reviewed the alerts, and modules/rules used are unknown.

**Answer:** Insufficient evidence. Compare **source revisions, rule scope, parsing/extraction, coverage**, then review samples for true/false positives, duplicates, and missed known fixtures. B might be cleaner, or it might **have scanned far less**. Never treat raw alert counts as the sole quality metric.

### Exercise 2 — Upgraded CodeQL emits empty SARIF

After upgrading CodeQL CLI, SARIF reports `results: []`. Build logs show the extractor analyzed 1 of 4 Java modules, down from 4/4 before the update.

**Answer:** Mark **`ANALYSIS_INCOMPLETE`**; never claim vulnerabilities dropped. Inspect database creation, build modes, compiler/dependency shifts, and runner resources, then re-run on the exact revision. This is a **compatibility regression** far more urgent than alert totals.

### Exercise 3 — ZAP emits 0 alerts after SSO rollout

After enabling SSO, ZAP returns 0 alerts. History shows only `302 /login` and HTML pages even though 15 protected routes are in scope.

**Answer:** **`AUTH_FAILURE`/`COVERAGE_INCOMPLETE`**. Update Context, auth methods, session handling, and role-matched test accounts; verify with a `/api/me` canary and positive resource baselines. Enable scoped active checks only once preflight passes; never cite zero as safety proof.

### Exercise 4 — Is pinning a stable engine for three years sustainable?

A team freezes Semgrep CLI because “the old version never crashes,” ignores security advisories, and keeps a multi-year-old frozen rulepack.

**Answer:** Pinning aids reproducibility yet **does not ensure active maintenance or coverage of newer frameworks/vulnerabilities**. Verify version support status, check advisory exposure, test newer candidates on your corpus, review rule coverage, and build an update/rollback cadence. Never guess “three years” equals EOL—verify official sources.

### Exercise 5 — Vendor meets response SLA while outages drag on

A support contract guarantees ticket acknowledgment within X time; the team interprets this as “every extractor bug gets fixed within X time.”

**Answer:** Distinguish **response/acknowledgment SLA** from **resolution/fix SLA**. Clarify contractual scope, escalation paths, workarounds, and recovery duties. Build internal build/config/rollback capability rather than relying on uncontracted promises.

### Exercise 6 — Rulepack upgrade raises both true positives and false positives

A newer ruleset catches a real new SQL sink yet flags many internal bind-API wrappers. Developers propose rolling back everything and deleting the new alerts.

**Answer:** Keep **real findings** and evidence; tune wrapper models, retain effective rule subsets, and temporarily set noisy rules to WARN with an owner and expiry. If rolling back, log the decision without wiping raw outputs or pretending the risk vanished. Measure before/after corpus deltas.

### Exercise 7 — New JSON report breaks the adapter

After an engine upgrade, raw Semgrep JSON adds fields and alters a fingerprint field. The CI scanner succeeds, yet the normalizer crashes, causing the gate to report PASS for lack of parsed findings.

**Answer:** **`EVIDENCE`/`ADAPTER_VALIDATION_FAILED`**, never PASS. Preserve raw outputs/versions, fix contract tests, mappings, and dedup; revert adapters if needed. Gates must decouple **scanner execution** from **policy/report validity**, never converting parser errors into zero bugs.

### Exercise 8 — Tool scores 90/100 yet uploads source against policy

Option X scores 90/100 on the rubric, yet testing reveals it transmits restricted source to an unapproved endpoint.

**Answer:** **Data-processing hard gate FAIL.** Never let high points override mandatory constraints. Check whether another configuration/edition/deployment complies with legal/owner sign-off; if not, disqualify that option.

### Exercise 9 — Batch job penalized for lacking ZAP HTTP scans

A scheduled queue-reading worker has no HTTP ingress. The scorecard penalizes it because “DAST coverage = 0.”

**Answer:** Mark HTTP DAST **`NOT_APPLICABLE` with rationale** for this worker; substitute SAST and integration tests covering file/path, SQL, commands, queue authorization, and state. Never equate N/A with “full security pass”; document compensating techniques and scope.

### Exercise 10 — ZAP add-on update triples active scan duration

A new add-on slows staging scans down, occasionally hitting 429 rate limits and queue lag. The team suggests cranking up concurrency to finish faster.

**Answer:** Prioritize **stop policies and target health**, never raise load on a degrading target. Inspect profiles/requests, tune rate/scan windows, or revert to the approved add-on version; measure coverage/alerts on resettable fixtures. Log the performance regression and owner rather than letting time targets break safety limits.

### Exercise 11 — Simultaneous upgrade of engine, rulepack, and CI plugin

After upgrading everything at once, false positives double; nobody knows whether parsers, rule semantics, or adapter mappings caused it.

**Answer:** Isolate **changes layer by layer** in a shadow lab or run controlled version matrices. If unable to split immediately, document that results reflect the **upgrade bundle**, never blaming the engine alone. Enforce smaller incremental updates, version/digest pins, and changelog reviews next time.

### Exercise 12 — Over-privileged PR runners

A new scanner CLI must run on untrusted pull requests. The workflow currently gives every PR signing keys and long-lived staging login secrets.

**Answer:** Supply-chain/secret-exposure risk. Separate **untrusted scan/build** from **trusted publisher/attestor**, tighten rights/egress, and restrict short-lived test identities to approved lanes. Never expose sensitive secrets merely to try a new feature before securing boundaries.

### Exercise 13 — TCO ignores review time

A tool marketed as “zero license cost” emits 200 alerts/week; reviewers burn hours on duplicates and FPs, delaying releases.

**Answer:** TCO models must include **triage labor, deduplication, lost developer time, CI compute, storage, support, and custom-rule upkeep**. Measure across representative samples; do not condemn a tool solely on alert counts if true-positive yield is high. Weigh noise alongside **TP yield**.

### Exercise 14 — Query pack update shifts baseline fingerprints

A CodeQL query-pack update emits different fingerprints for the same root cause, breaking a “no new findings” gate on unrelated PRs.

**Answer:** Manage **query/ruleset drift** by keeping tool-native outputs, using version-aware matching, and having reviewers inspect codeflows/sources/sinks. Recalibrate baselines deliberately for detector changes instead of auto-suppressing all new alerts. Add contract tests for normalizers/policies.

### Exercise 15 — Dropping support over unverified rumor

A teammate hears “the scanner goes EOL next month” and urges buying a replacement immediately, without knowing whether core or a plugin, which edition, or which announcement date.

**Answer:** Insufficient data. Verify **official policies and notices** for the exact component, edition, version, support channel, and date; assess exposure and upgrade/migration options. Never delay patching known vulnerabilities, yet avoid hasty purchases off vague hearsay.

### Exercise 16 — Raw artifacts expire before audit

Per approved policy, raw ZAP sessions purge after a short TTL, yet the dashboard still shows “download raw” links from last quarter.

**Answer:** Align snapshot metadata with **retention state**; retain permitted digests, derived sanitized evidence, and triage histories while noting re-verification limits. Never retain raw session tokens indefinitely out of audit anxiety; design retention to fit real needs upfront.

### Exercise 17 — Gap between vendor support and internal skills

A team buys a support plan yet nobody knows how to fix CodeQL Java extraction errors or update ZAP plans when SSO changes.

**Answer:** Assign **owners, runbooks, training, backup owners, and practice lab incidents**. Contracts never replace on-the-ground ops capability; RACI must designate internal triagers for build/auth issues prior to escalation.

### Exercise 18 — Tool migration drops triage history

A team swaps scanners, deletes all old raw reports, and imports only 10 “open findings” into the new dashboard, losing reviewer logs, accepted-risk expiries, and fix proof.

**Answer:** Migration **fails audit readiness**. Preserve raw data under retention policies and export/import logical finding IDs, status transitions, approvals, evidence refs, and source/tool versions; mark unmapped items **`NEEDS_REVIEW`/`NOT_MAPPED`**, never resolved.

### Exercise 19 — “High” finding lacks sink reachability

A new rule flags High inside an un-packaged module, while ZAP sees no matching route. The team calls the new scanner poor for “false positives.”

**Answer:** Verify **build inclusion and route/source reachability**. It may be non-applicable to that artifact or a rule FP, yet ZAP missing the route alone proves nothing. Record the security hypothesis, tool-native evidence, excluded module/build, and reviewer verdict; classify SAST coverage gaps separately if relevant.

### Exercise 20 — Building a sustainability evaluation plan for a lab service

Pick a repository or staging API you own and complete:

```text
Service owner, technologies, critical code paths:
SAST/DAST suitability and known blind spots:
Current engines, versions, rules/query packs/add-ons:
CI runner, artifact digest and deployment provenance:
Release channel, advisory sources, support terms verified at:
Golden corpus: positive/negative, frameworks, roles, fixtures:
Scanner validity and coverage acceptance criteria:
CI latency/memory and reviewer workload:
Data flow, raw/derived reports, secrets and retention:
Hard gates and weighted criteria:
TCO assumptions in current/growth scenarios:
Candidate source verification and supply-chain safeguards:
Shadow old/new comparison, canary and rollback:
Support escalation and internal RACI:
Policy version, exception/approval boundaries:
Migration/export test and exit conditions:
Residual unknowns, owner, next review trigger:
```

**Passing standard:** from this plan, an independent reviewer can explain **why the tool fits, which version/scope evidence exists, when to update, where to find support, which costs/limits were accepted, and how to migrate away**.

## 18. Checklist for selecting sustainable tools

### Stack and detection capability

- [ ] Categorized source code, runtime, APIs, browsers, background jobs, and security boundaries to test?
- [ ] Separated where SAST vs. DAST applies and where specialized tests are needed?
- [ ] Do Semgrep/CodeQL have rules/queries fit for your languages and frameworks?
- [ ] Tested parsers, file exclusions, and CodeQL DB extraction on **exact source/builds**?
- [ ] Does ZAP reach the right staging build, Context, routes, roles, tenants, and workflow states?
- [ ] Established a golden corpus with true positives, negatives, and reviewed false positives?
- [ ] Retained source-to-sink/HTTP evidence instead of raw alert totals?
- [ ] Clear alerts when tools lack coverage rather than equating 0 findings with safety?

### Versions and upgrades

- [ ] Inventoried engines, CLIs, rules/query packs, add-ons, CI actions, runtimes, and adapters?
- [ ] Tools/images/actions pinned/identified per policy for reproducibility?
- [ ] Channels set up to track security advisories and release notes?
- [ ] EOL/support statuses verified by exact version/edition and date, never guessed?
- [ ] Owners, regular update review cadences, and emergency patch tracks defined?
- [ ] Candidates verified through controlled sources/digests/signatures?
- [ ] Shadow comparisons run on identical commits/scopes with rule-drift reporting?
- [ ] Post-update checks cover Semgrep rules, CodeQL extraction, and ZAP auth?
- [ ] Canary rollouts, rollbacks, and post-change reviews practiced?
- [ ] Contract regression tests cover report parsers, fingerprints/dedup, and gates?

### Support and staffing

- [ ] Distinguished community support, commercial plans, and internal capability?
- [ ] Clarified supported product/add-on scopes and escalation paths?
- [ ] Kept response SLAs distinct from resolution commitments?
- [ ] Assigned tool owners, rule owners, CI owners, app owners, and security/risk approvers?
- [ ] Written runbooks for scanner recovery, auth contexts, extraction, and incident handling?
- [ ] Named backup owners/onboarding docs to avoid single-person dependency?
- [ ] Tested at least one lab incident through internal or vendor support paths?

### CI/CD and operations

- [ ] Verified tools run on actual CI OS/architectures/networks/runner permissions?
- [ ] Measured CPU/RAM/latency/storage across scaling repo/scan scenarios?
- [ ] Separated execution, analysis validity, findings, and final decisions in commands and gates?
- [ ] Collected diagnostics on job failures without letting `continue-on-error` report PASS?
- [ ] Handled cancellations/timeouts/runner crashes without assuming cleanup always finishes?
- [ ] Enforced allowlists, rate/concurrency/time/stop policies, and synthetic fixtures for active ZAP?
- [ ] Verified postflight health checks and test data/credential cleanup?
- [ ] Provided `NOT_APPLICABLE` statuses for unfit methods rather than fake PASSes?

### Data, licensing, and supply chain

- [ ] Verified editions/features/licensing against current official documents?
- [ ] Controlled data residency, data processing, telemetry, and export/deletion?
- [ ] Properly classified source code, ZAP History/HARs, tokens, and CodeQL DBs?
- [ ] Enforced restricted raw stores, derived redacted reports, RBAC, and access audits?
- [ ] Prevented tools/updates from exposing secrets or signing keys to untrusted PR runners?
- [ ] Verified dependency/source provenance and advisory responses?
- [ ] Aligned retention, legal holds/exceptions, and backup/copy deletion with policy?
- [ ] Prohibited detection scores from offsetting data/license hard-gate failures?

### Decision-making, finance, and exit options

- [ ] Established hard gates and approvers per criterion?
- [ ] Weighted scores backed by definitions, evidence, denominators, and sensitivity checks?
- [ ] TCO covers licenses, CI compute, rule tuning, triage, support, evidence, delays?
- [ ] Cost models cover both current baseline and repository/stack growth?
- [ ] False positives/duplicates measured by rule group and reviewer evidence?
- [ ] Triage/accepted-risk decisions carry owners, approvals, scopes, and expiries?
- [ ] Defined criteria for when to **keep, upgrade, supplement, or replace** tools?
- [ ] Tested export/migration of raw findings, triage, suppressions, evidence, and policies?
- [ ] Rollback procedures preserve finding histories?
- [ ] Final proposal records **unknowns, verification sources, check dates, and review triggers**?

## 19. Conclusion

**Evaluating update, support, and sustainability requirements** assesses an **enduring operational capability system**, not how many alerts a scanner found during a demo. For Semgrep, watch engines/parsers, rulepacks, framework-specific models, and incremental effectiveness. For CodeQL, verify databases/extraction, query packs, and source-to-sink evidence. For ZAP, govern core/add-ons, authentication, deployment parity, coverage, and active-scan safety. Incomplete test runs must never turn into “no vulnerabilities.”

Sustainable choices pass **hard gates on technology, data, and authorization** before weighing **detection quality, noise, updatability, support, TCO, CI/CD fit, and exitability**. Upgrades should follow **version pinning, source verification, golden corpora, shadow comparisons, canaries, monitoring, and rollback**; every keep/block/exception decision carries clear ownership and evidence.

When a tool stops fitting, teams can **tune, upgrade, complement, or migrate** while retaining results, decision histories, and stated limits. The true value of SAST/DAST tool selection lies in **sustaining accurate, verifiable, safe, and accountable detection across change**—not feature counts or a single green “PASS” pipeline today.
