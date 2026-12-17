# Updating Tools, Rulesets, and Browsers Through a Verified Workflow

A SAST/DAST pipeline can run smoothly for months and then suddenly fire 200 extra alerts, miss Java sources, or fail to launch a browser in ZAP to discover React routes. Not every swing comes from application code changes. **Tool versions, rule/query packs, browsers, drivers, add-ons, OS libraries, JDKs, and CI configs** all alter **what tools see** and **what tools decide to report**.

For example, running CodeQL on commit X yields 12 findings. After updating query packs, that very same commit X yields 18 findings. The six additional findings may be pre-existing flaws newly recognized by the detector, not regressions introduced by a pull request. Conversely, updating a browser while AJAX Spider only sees the login page turns a 0-alert report into **lost measurement capability**, not stronger application security.

The lesson **"Updating Tools, Rulesets, and Browsers Through a Verified Workflow"** belongs to the **Operational Optimization** chapter in module **DEVSECOPS_SAST_DAST**. It helps teams separate **SAST** from **DAST**, read and verify vulnerabilities in source and running apps, triage false alerts, and integrate **Semgrep, CodeQL, and OWASP ZAP** into **CI/CD** while keeping version drift under control. Examples mentioning Burp Suite, SonarQube, and Playwright serve as ecosystem context without replacing the core focus on those three tools.

**After this lesson, you will be able to:**

1. Build a **version inventory** across scanners, rules, query packs, browsers, add-ons, and toolchains.
2. Explain the difference between **updating detectors** and **updating application source**.
3. Use **pins, locks, digests, and provenance** to reproduce pre- and post-upgrade scans.
4. Design **candidate upgrades**, benchmark on fixed baselines, and enforce clear canaries and rollbacks.
5. Distinguish **new-by-code, new-by-rule, new-by-coverage, false positive, and incomplete scan**.
6. Verify Semgrep target selection/rules, CodeQL extraction/queries, and ZAP crawling/auth/passive rules before production pipeline rollout.
7. Assess how browser/driver changes impact DOM XSS, SPA discovery, authenticated scanning, and logs/traces.
8. Define positive/negative/failure controls for **accurate, complete, and safe** measurements.
9. Enforce quality gates for performance, target coverage, parser health, findings, and report privacy.
10. Manage approvals, staged rollouts, rollbacks, exceptions, update cadences, and incident response for broken detectors.

> **Scope limits:** All examples run in repositories or **authorized staging/labs** using synthetic accounts/data. Never point active DAST at production just to test a new scanner version. Never pull add-ons/query packs from untrusted sources, and never bump request rates to bypass WAFs/429s. Commands and filenames here are learning templates; use approved versions/paths and consult `--help`/release notes before touching live pipelines.

## 1. Why Is Updating Security Tools Also a Security Change?

An updated tool can:

- **Detect more:** add source/sink models, CWE rules, or browser DOM coverage.
- **Detect less:** disable rules, alter path exclusions, break parsers, or lose auth.
- **Shift verdicts:** change severities, confidences, rule IDs, or thresholds.
- **Change evidence:** alter SARIF/JSON schemas, codeflow traces, or HTTP response normalization.
- **Change side effects:** make crawlers click extra UI controls, or active scans emit new requests/routes.
- **Shift environment needs:** container images or browsers needing new libs, or altered JDK build behavior.
- **Affect stability:** alter timeouts, memory, CPU, concurrency, and cache invalidation.
- **Shift supply-chain exposure:** new image/add-on dependencies and artifact provenance.

Upgrading is therefore never just **"installing a newer release."** It modifies **the behavior of a security control**, requiring before-and-after proof just like upgrading an auth library or changing firewall policies.

### Illustrative Scenario

```text
Application commit A:
  Old Semgrep CLI + old rules → 15 alerts
  New Semgrep CLI + old rules → 14 alerts
  New Semgrep CLI + new rules → 21 alerts

Never conclude:
  21 - 15 = 6 vulnerabilities introduced by developers

Must investigate:
  Were new rules added?
  Did rule IDs/severities shift?
  Did target/parsing coverage change?
  Are there new duplicates/false positives?
  Are these old flaws newly detected?
```

**Holding the application commit fixed** is essential to isolate scanner/rule impacts from code changes.

## 2. Six Version Layers Requiring Joint Governance

```mermaid
flowchart TD
    A["Source commit + deploy artifact"] --> B["Build / extractor / compiler"]
    B --> C["SAST scanners: Semgrep / CodeQL"]
    D["Rule/Query packs + policy profiles"] --> C
    A --> E["Staging + API/browser surface"]
    F["ZAP core + add-ons + browser/driver"] --> E
    E --> G["DAST scan + HTTP/DOM evidence"]
    C --> H["Results + schema + normalizer"]
    G --> H
    H --> I["Coverage / findings / publication gates"]
    I --> J["Release decision + audit + rollback"]
```

| Layer | Examples | What Can Change |
|---|---|---|
| **Source/artifact** | Commit SHA, image digest, feature flags | Call paths and runtime behavior |
| **Tool binary** | Semgrep CLI, CodeQL CLI, ZAP core | Parsers, engines, performance, output semantics |
| **Detectors** | Semgrep rules, CodeQL query packs, ZAP scan rules/add-ons | Findings, severity/confidence, taint models |
| **Execution dependencies** | JDK, Gradle, Maven, Node, Python runtime, OS libraries | Compilation, extraction, imports, tool startup |
| **Browser stack** | Chromium/Firefox/WebKit, Playwright, Selenium, WebDriver | DOM/navigation, headless rendering, cookie policy |
| **Integration** | CI actions, wrapper scripts, report parsers, baselines, gates | File discovery, result mapping, thresholds, status |

**Manage all six.** Pinning `semgrep --version` while letting registry rulesets drift silently leaves scans irreproducible. Pinning ZAP core while letting add-ons drift fails to lock DAST behavior.

## 3. "Pinning" Does Not Mean "Never Updating"

Separate three states:

- **Pinned baseline:** currently running stack locked via versions/digests/lockfiles with evidence.
- **Defined candidate:** a specific upgrade entering parallel validation.
- **Approved release:** candidate meeting all criteria, reviewed, and rolled out by plan.

Pinning delivers **reproducibility**. An update policy delivers **security maintenance**. Both must coexist.

### Version Controls Ranked by Trustworthiness

| Declaration Method | Example | Limitation |
|---|---|---|
| Floating tag | `stable`, `latest` | Can shift between reruns |
| Major/minor range | `^1.2.0`, `v2` | May pull unintended patches/minors |
| Exact version | `1.2.3` (illustrative) | Better, though binaries/images can be rebuilt |
| Immutable digest | `image@sha256:<digest>` | Locks exact image bytes; needs digest-bump workflow |
| Lockfile | `package-lock.json`, `codeql-pack.lock.yml` | Locks resolved dependencies; review lock diffs |
| Source commit | Git SHA of custom rules | Locks exact rule content/version |
| Signature/attestation | Artifact provenance, digest/signature | Strengthens source trust; doesn't verify detector accuracy |

**Never replace `<digest>` placeholders with arbitrary strings.** Pipelines must pull approved real digests from trusted registries/metadata and verify them inside jobs.

### Simple Rule

> "The right scanner" = right binary **and** right detector set **and** right target configuration **and** right build/browser/runtime **and** right source snapshot.

Leaving even one variable unpinned can change today's result from tomorrow's on unchanged code.

## 4. Writing a Version Manifest: Reference Record for Comparison

A manifest should list **both current and candidate** versions plus validation scope.

```yaml
# Illustrative internal schema, NOT a direct tool configuration file.
change_id: SEC-TOOLCHAIN-UPGRADE-008
service: orders-platform
approval_state: CANDIDATE
owner: appsec-platform
application:
  source_commit: approved-fixed-commit
  deploy_digest: approved-staging-digest
  config_profile: staging-synthetic
baseline:
  semgrep:
    cli_version: approved-old-version
    cli_artifact_digest: old-digest
    rules_ref: approved-rules-commit
  codeql:
    cli_version: approved-old-version
    bundle_ref: approved-old-bundle
    query_pack_lock_ref: old-lock-commit
  zap:
    image_digest: approved-old-image
    core_version: recorded-old-version
    addon_inventory_ref: old-addons-list
  browser:
    playwright_package_ref: old-package-lock
    chromium_revision: recorded-old-revision
    os_image_digest: approved-old-runner
candidate:
  semgrep_cli_version: approved-new-version
  semgrep_rules_ref: candidate-rules-commit
  codeql_cli_version: approved-new-version
  codeql_pack_lock_ref: candidate-lock-commit
  zap_image_digest: candidate-image-digest
  zap_addon_inventory_ref: candidate-addons-list
  playwright_package_ref: candidate-package-lock
  browser_revision: recorded-candidate-revision
tests:
  static_positive_negative: NOT_RUN
  sast_extraction_coverage: NOT_VERIFIED
  dast_auth_coverage: NOT_VERIFIED
  browser_journeys: NOT_RUN
  report_schema: NOT_VERIFIED
rollout: NOT_AUTHORIZED
rollback_ref: baseline-approved-manifest
```

**This is synthetic data.** Never set `APPROVED` merely because installation succeeded. Manifests must capture **observed running versions** and logged verification evidence, not desired versions alone.

### Fields Required in the Final Record

- Requester, reviewer, approver, and timestamps.
- Rationale: bug/security advisory, rule coverage, browser compatibility, support lifecycle.
- Baseline vs candidate versions; download sources/digests.
- Same-source/same-fixture evaluation evidence.
- Finding deltas, coverage, scan errors, performance, privacy.
- Canary plan, rollback ref, window, and alerting.
- Verdict: `APPROVED` / `REJECTED` / `NEEDS_INVESTIGATION`.
- Post-rollout: observed production CI outcomes and next review date.

## 5. Upgrade Order: Do Not Change the Entire World at Once

Bumping Semgrep, CodeQL, ZAP, and browsers simultaneously leaves too many competing explanations for any change.

### Recommended Strategy: Axis by Axis, Then Integration Testing

1. **Lock baseline:** source commit, app artifact, fixtures, configs, current tools/rules/browsers.
2. **Candidate A – Semgrep CLI:** hold rules and source fixed; compare parsing/targets/findings.
3. **Candidate B – Semgrep rules:** hold CLI candidate fixed; inspect rule deltas and FP/FN.
4. **Candidate C – CodeQL CLI/extractors:** hold query suites fixed; compare DB extraction.
5. **Candidate D – CodeQL query packs:** hold matching CLI+DB fixed; compare query outputs.
6. **Candidate E – ZAP core/add-ons:** hold app/plan/auth fixtures fixed; compare discovery/alerts.
7. **Candidate F – Browser/driver:** hold ZAP config fixed; check DOM/routes/sessions and launch health.
8. **Integration:** run the full candidate stack once individual axes pass.
9. **Canary:** run on a few representative services/runners.
10. **Rollout:** expand gradually, monitor, and roll back on invariant violations.

This is an **experimental isolation order**, not mandatory in every scenario. When a security advisory requires upgrading **CLI and dependencies together**, document that coupling, test the bundle, and prioritize patching under emergency procedures.

### Extensible Comparison Matrix

| Run | App Source | Semgrep CLI | Rules | CodeQL CLI | Query Pack | Browser | Goal |
|---|---|---|---|---|---|---|---|
| `B0` | X | S0 | R0 | Q0 | P0 | W0 | Baseline |
| `S1` | X | S1 | R0 | Q0 | P0 | W0 | CLI delta |
| `R1` | X | S1 | R1 | Q0 | P0 | W0 | Rule delta |
| `Q1` | X | S1 | R1 | Q1 | P0 | W0 | Extractor/CLI delta |
| `P1` | X | S1 | R1 | Q1 | P1 | W0 | Query delta |
| `W1` | X | S1 | R1 | Q1 | P1 | W1 | Browser delta |

In practice, **ZAP core/add-ons** also need dedicated columns, and backend framework upgrades demand broader checks. Labels S0/R0/Q0/P0/W0 are **hypothetical identifiers**, not real versions.

## 6. Updating Semgrep CLI: Check Targets Before Counting Findings

Semgrep relies on **source file selection + parsing + rule matching/taint analysis**, so CLI bumps can alter syntax parsing, file size caps, reporting, or skip logic. Scanning fewer files after an upgrade causes alert counts to drop without improving code safety.

### Version Preflight

```bash
# In an environment where Semgrep is installed from an approved source.
semgrep --version
semgrep scan --help

# Using a reviewed local ruleset pinned by Git commit.
semgrep scan --config rules/security \
  --json --output restricted-semgrep.json \
  services/orders/src/main web/src
```

Paths `rules/security`, `services/orders/src/main`, and `web/src` are illustrative trees, not assumed to exist in real workspaces. Run only inside authorized repositories.

### Baseline vs Candidate Comparison Criteria

| Data | Must Compare |
|---|---|
| Source roots | Working directories and target arguments |
| File discovery | Required modules/files selected |
| Skipped reasons | Ignores, binaries, oversized files, unknown languages |
| Parse/extraction errors | Syntax errors and failed files |
| Rules loaded | Rule IDs, severities, profiles |
| Findings | Canonical IDs, root causes, evidence |
| Performance | Wall-clock, CPU/RAM, timeouts |
| JSON/SARIF output | Schemas, fields, fingerprints |
| Exit codes | Job policies and wrapper semantics |

**Never compare solely `results.length`.** A parser supporting newer TypeScript syntax can surface genuine new alerts while also introducing false positives needing review.

## 7. Updating Semgrep Rules: Pin Sources and Verify by Detector

Semgrep rulesets may live in:

- Local YAML files in the repository, versioned by commit.
- Org-distributed rules via a Git repo, registry, or private package.
- Platform-managed registry/policy configs that can shift **independently of app commits**.
- Public ruleset refs like `p/…`, convenient yet **not frozen indefinitely by default**.

### Reproducibility Recommendation

If you need to evaluate commit X against detector R0 today and next month, use a **content-deterministic rules/manifest snapshot** or reproducible version lock. When using managed registries, record policy/config revisions and restoration procedures—never assume `--config p/…` acts like a lockfile.

### Rule Change Workflow

1. Diff rule IDs, patterns, language filters, `paths.include/exclude`, and taint sources/sinks/sanitizers.
2. Classify edits: added, removed, modified, severity shift, scope shift.
3. Run **positive fixtures** for intended vulnerabilities.
4. Run **negative fixtures** for safe API usage.
5. Run **scope fixtures** for mandatory code paths and generated code.
6. Measure timeouts/parse errors and findings on baseline source X.
7. Have reviewers inspect new false positives, especially custom wrappers.
8. Embed rule revision provenance into every report.
9. Canary roll out with ruleset rollback ready.
10. Only afterward update required checks or thresholds.

### SQLi Positive/Negative Fixture Example

```java
// POSITIVE: LAB ONLY - intentionally unsafe source.
String sql = "SELECT id FROM orders WHERE name='" + userInput + "'";
jdbcTemplate.queryForList(sql);

// NEGATIVE: value bound via prepared query.
jdbcTemplate.queryForList(
    "SELECT id FROM orders WHERE name = ?",
    userInput
);
```

This is an **illustrative fragment**, not a standalone compilable Java file. Place fixtures inside a test harness with an approved matcher. If a positive fixture stops matching after a rule bump, that is a **detector regression** or broken harness/scope—never call it "safer code."

## 8. CodeQL CLI, Extractors, and Query Packs Are Three Parts to Understand

A **CodeQL database** models extracted source/build facts, over which query packs execute. Upgrading the **CLI/extractor** vs upgrading **query packs** produces independent deltas.

### Separating Causes

- **CLI/extractor changed, pack held:** check parser/build support, database coverage, compiler tooling.
- **Pack changed, database held (when compatible):** check rule/query/dataflow modeling deltas.
- **Both changed:** isolate each component if supported, or note conclusions apply strictly to the combined bundle.
- **Source/build changed:** never blame the entire finding delta on the query pack.
- **Report converter changed:** identical results can emit SARIF with shifted metadata/fingerprints.

### CodeQL Preflight

```bash
codeql version
codeql resolve languages
codeql resolve qlpacks

# Inside an authorized lab query-pack directory:
# codeql pack ci <pack-directory>
# codeql database create ... (on fixed source)
# codeql database analyze ... (same suite/profile)
```

Ellipses `...` are **non-runnable placeholders**. Exact CodeQL commands depend on the pinned version/toolchain; never guess project languages, pack paths, or build commands.

## 9. Locking CodeQL Query Pack Dependencies

When maintaining custom **CodeQL query packs**, `qlpack.yml` and `codeql-pack.lock.yml` govern dependencies. GitHub documentation notes `codeql pack install` creates/updates lockfiles, whereas `codeql pack ci` is built for CI to enforce locked versions and fail on missing/mismatched lockfiles. Hence **never run `pack upgrade` implicitly inside every PR security job**.

### Illustrative Pack Metadata

```yaml
# qlpack.yml - simplified schema example; simulates an internal pack only.
name: example-security/java-queries
version: 0.4.0
dependencies:
  codeql/java-all: "^1.0.0"
```

Version numbers illustrate syntax only, making no compatibility claims across CodeQL releases. Commands inside a dedicated pack repository:

```bash
# After reviewed edits to dependency constraints:
codeql pack install

# In CI, enforce the exact lockfile:
codeql pack ci

# Only in an intentional dependency-upgrade PR:
# codeql pack upgrade
```

**Never log `codeql pack ci` as having analyzed the app.** It checks pack dependencies; `database create/analyze`, scan health, and SARIF inspection still follow.

### Deltas Requiring Attention

- Added/deprecated query IDs and severity/precision shifts.
- Altered source/sink/sanitizer models, especially for Spring, ORMs, or internal wrappers.
- New dataflow paths creating false positives or uncovering legacy bugs.
- Query timeout/CPU/RAM changes.
- Database extractors dropping modules after toolchain shifts.
- Shifted SARIF `ruleId`/`codeFlows`/fingerprints.
- Previously fixed issues vanishing **because the query was removed** rather than code being fixed.

## 10. Upgrading ZAP Core, Images, and Add-Ons: One Tag Is Not Enough

ZAP ships images commonly tagged **stable, weekly, nightly**. Official docs note `stable` updates on full releases and **also rebuilds periodically** with updated base images/add-ons even when core stays unchanged. Weekly/nightly move faster. Thus **the `stable` tag does not mean immutable image bytes or add-on inventory**.

### Governance Model

| Component | What to Record |
|---|---|
| ZAP core | Exact version |
| Container | Registry, image digest, base OS |
| Add-ons | IDs, versions, sources, enabled list |
| AF plan | Git commit/hash of YAML |
| Context | Origins, include/exclude paths, auth settings |
| Scan modes | Passive vs active, rules/policies |
| Report template | Template/add-on version and output schema |
| Runner/network | Proxies, CA trust, egress scope |
| Browser/driver | Engine/revision and OS dependencies |
| Auth fixture | Test account/identity type, zero raw secrets |

### Risk of `-addonupdate` in Routine Jobs

ZAP Automation Framework documentation describes the `-addonupdate` CLI option and notes the `addOns` AF job is no longer the effective update mechanism. Running `-addonupdate` right before every scan **causes the detector set to drift**, breaking reproducibility whenever review/testing is skipped.

**Sensible policy:**

1. Routine pipelines use an **approved pinned image/add-on inventory**.
2. A **dedicated upgrade pipeline** intentionally pulls updates from trusted sources.
3. Inspect manifest/add-on diffs and run against isolated staging.
4. Record the candidate's digest/add-on list after validation.
5. Canary and promote the approved image; never auto-update silently during routine scans.

### DAST Safety Differs from SAST

New rules can emit extra HTTP requests, probe new inputs, or apply different active checks. Therefore **ZAP upgrade validation must also assert "no out-of-scope traffic, no non-fixture side effects, and no load above budget."** Clear those safety bars **before** debating false positives.

## 11. Browsers, Drivers, and Engines: Why DAST Discovery Changes

In DAST targeting **SPA/React** apps, browser-driven scanning executes JavaScript, navigates routes, handles cookies, and authenticates. A newer browser can:

- Support different JS syntax and alter hydration timing.
- Shift `SameSite`/cookie defaults, redirects, or mixed-content handling.
- React differently to SPA CSP/CORS/permissions.
- Change DOM APIs, headless internals, or event timing.
- Require matching WebDriver/Playwright/browser binaries.
- Alter storage, session, and service-worker handling.
- Fail to launch if OS libraries or sandbox caps are missing.
- Alter screenshot/trace outputs and expose sensitive details.

**Never assume "Chrome/Chromium is installed" means automation will run reliably.** Track **browser engine/build revision, driver/protocol, test package version, and OS dependencies**.

### Playwright as a Clear Example

Playwright docs state **each package version requires matching browser binaries**. Bumping `@playwright/test` often requires rerunning `npx playwright install`. Inside containers, package and Docker image versions should match.

```bash
# Inside an authorized test repo with a reviewed npm lockfile:
npm ci

# Install the exact browsers required by the pinned package (Linux runner if applicable):
npx playwright install --with-deps chromium

# Verify the active CLI package version:
npx playwright --version

# Run test suite on authorized lab/staging:
npx playwright test
```

Never put `npm install -D @playwright/test@latest` into routine PR jobs. **Version upgrades are deliberate changes** in dedicated PRs updating lockfiles, browser binaries, images, and tests together.

### Selenium/WebDriver, Chrome for Testing, and ZAP Browser Add-Ons

Never guess a WebDriver version for a Chrome release. Follow **approved provider/driver-manager compatibility guidance**, pin/record resolved versions, and verify real launch handshakes. **ZAP AJAX/Client Spider** relies on version-appropriate add-ons/drivers; verify add-on availability rather than inferring support from menu names.

## 12. Verifying Browser Updates: Smoke Checks Before Security Checks

A newer browser helps only when it **reaches the right UI state**.

### 12 Minimum Checks

1. Headless launch succeeds with proper sandbox/OS dependencies.
2. Navigates to the exact authorized HTTPS staging origin.
3. Loads SPA assets with zero fatal JS errors.
4. Test identity authentication succeeds.
5. Session cookies/tokens persist across route navigation.
6. `buyer-A` accesses own order; `buyer-B` accesses own object.
7. Browser is not bounced to login when probing protected routes.
8. Lazy-loaded components/routes mount properly.
9. Expected modals/error toasts appear in the workflow.
10. Responses and DOM do not leak tokens into screenshots/traces.
11. Synthetic markers in text-only fields render no raw DOM elements.
12. Zero out-of-allowlist requests, side effects, or rate-budget breaches.

### Browser Matrix

| Browser Profile | Primary Focus | Risk |
|---|---|---|
| Chromium headless | CI speed, SPA smoke | Headless/launcher behavior shifts |
| Branded Chrome | Closer parity to user browsers if policy requires | Version/channel drift |
| Firefox | Alternate engine/cookie/DOM behavior | Selector/timing variance |
| WebKit | Alternate engine compatibility | OS platform dependencies |
| ZAP browser automation | Auth/spider/crawl integration | Add-on + driver + browser compatibility |

Not every PR needs all browsers if budgets are tight; yet security-critical flows need at least one **evidenced browser profile** plus scheduled **cross-browser regressions** aligned to product risk.

## 13. Browser Upgrades Can Introduce Dangerous False Negatives

The example below is a **hypothetical scenario**:

```text
Before upgrade:
  Browser opens /orders → user buyer-A logged in
  AJAX spider reaches /orders/:id, /account, /search
  21 required routes; 20 reached; 7 passive alerts

After upgrade:
  Browser opens /orders → redirected to /login
  AJAX spider sees 2 routes
  0 passive alerts

WRONG conclusion:
  "New browser proves the system is safer."

Right conclusion:
  AUTH_FAILURE + DISCOVERY_GAP → SCAN_INCOMPLETE
```

Never promote a release simply because alert counts fell. **Measure route/role/state coverage, session-health controls, and DOM evidence** before comparing findings.

### When Can a Partial Scan Still Yield Useful Findings?

Even an incomplete scan can spot a genuine missing security header on a public page. Retain that finding for triage, while **withholding full DAST coverage certification** for the app.

## 14. Java/Kotlin and JavaScript Toolchains Are Part of the Measurement

Upgrading JDK, Gradle, Maven, Node, or the TypeScript compiler can affect:

- CodeQL Java/Kotlin extraction/build observation.
- Annotation processors / generated Java source.
- Semgrep parser/match behavior on newer syntax.
- Frontend bundling/hydration and browser routing.
- API contracts, serializer defaults, and runtime security settings.
- Test runner timings, TLS trust stores, and networking.
- Container base images and system libraries.

### Spring CodeQL Example

If a Gradle task hits build cache and skips compiling `shared/security` during CodeQL DB creation, queries may miss dataflows passing through the shared authorization helper. **Build successful** never proves extractor coverage by itself.

### React Example

Bumping TypeScript/React can alter rendered DOM output or `dangerouslySetInnerHTML` paths. Browser canaries must check **source code → deployed artifact → DOM behavior**, not linters alone.

### Inventories Need Owners

- Backend owner: JDK/Gradle/Maven and generated sources.
- Frontend owner: Node/package locks/browser packages.
- AppSec: Semgrep/CodeQL/ZAP rules and scan profiles.
- Platform: runner OS images, CA trusts, proxies/egress.
- QA: test fixtures, auth journeys, regression baselines.

## 15. Meaningful Baselines: Hold Source, Inputs, and Policy Fixed

Comparisons hold value only when **variables causing change are isolated**. Freeze:

| Target | How to Lock |
|---|---|
| Application code | Immutable Git commit SHA |
| Runtime artifact | Container digest, config/feature flags |
| Test data | Seed/reset fixture version and synthetic IDs |
| User identities | Scoped/expiring test roles/tenants/secrets |
| Scope | Approved URL/path/method inventory |
| Scanner settings | Config/scan policy/timeouts/limits |
| Rules/query packs | Versions/commits/lockfiles |
| Browser | Browser/driver/package/OS revisions |
| Reports | Restricted raw + sanitized schema |
| Time budget | Comparable CPU/RAM/rate/scan timeouts |

### Environmental Variance Cannot Be Frozen Completely

Even with everything pinned, network jitter, autoscalers, or background load can shift slightly. Use **tolerances and repeated measurements** for performance; never treat minor timing jitter as a security regression.

### Minimum Baseline Evidence

- Executed commands/plans, exit statuses, actual tool versions.
- Source/target coverage and parser/extractor errors.
- DAST role/session/route coverage, valid response counts.
- Canonical finding list with source locations / route templates.
- FP / needs-verification rates from sampled triage.
- Wall-clock, CPU/RAM, request counts, error rates.
- Restricted raw evidence plus sanitized summaries.

**Never use an unhealthy baseline as the "gold standard" for a candidate.** Repair the baseline first or document its gaps explicitly.

## 16. Build Upgrade Verification Suites Before You Need Them

Upgrade tests should not be written **after** a new scanner breaks the pipeline. A solid suite pairs positive cases that must trigger with negative cases that **must not** false-alert.

### Three Fixture Groups

| Group | Definition | On Failure |
|---|---|---|
| **Positive controls** | Deliberately planted lab flaws that intended detectors must catch | Likely rule/model/coverage regression |
| **Negative controls** | Equivalent safe API usages that must not raise false confirmed findings | Needs false-positive triage and precision check |
| **Failure controls** | Missing source/routes, timeouts, or broken auth must make gates report fail/incomplete | Risk of fake "0 alerts" |

### Recommended SAST Fixtures

- Java SQL string concatenation with user input vs prepared statements.
- Unsafe Java XML parser or deserialization mode vs hardened config.
- TSX raw `innerHTML`/`dangerouslySetInnerHTML` from untrusted input vs `textContent` or escaped React text.
- Sensitive values passed to loggers vs credential-free metadata logging.
- Internal security wrappers / source–sink models required by CodeQL/Semgrep rules.
- Mandatory path/ignore fixtures plus explicitly classified generated-code fixtures.
- Build fixture omitting `shared/security` to verify gates catch coverage gaps.

### Recommended DAST/Browser Fixtures

- Public route with proper security headers vs fixture missing a header.
- Session-authenticated route with users A/B verifying ALLOW/DENY.
- Lazy-loaded SPA route that crawlers/browsers must reach.
- Error toast rendering plain-text markers without creating unexpected HTML elements.
- API contract covering safe GET operations plus workflow-state API operations.
- Failure: expired session → `AUTH_FAILURE`, never "no BOLA."
- Failure: browser launch crash → `SCAN_FAILED`, never zero findings.
- Failure: ZAP passive queue timeout → `SCAN_INCOMPLETE`.
- Failure: scan hits only 429/503 → stop and report coverage gap.

**Never use destructive exploits as positive controls.** Build synthetic fixtures with safe assertions, or stick to source-only SAST cases whenever DAST risks side effects.

## 17. Verification Matrix: More Than "Tests Passed"

Every candidate needs an **acceptance matrix** tracking expected, observed, and evidence.

| Area | Candidate Expectation | Promotion Blocker |
|---|---|---|
| Tool supply chain | Approved digest/signature/source | Unverified binary |
| CLI startup | Valid `--version`/help and clean launch | Tool crash/mismatch |
| Rules/packs | All mandatory rules resolve | Missing rule/query |
| File coverage | Required source modules complete | Missing `shared/security` or Java/TS |
| Parser/extraction | Zero critical parse failures | Build green yet DB missing modules |
| Positive fixtures | Mandatory high-risk detectors pass | Detector regression |
| Negative fixtures | Precision within tolerance | Unreviewed FP spike |
| Browser auth | Logged-in ALLOW controls pass | Login loop, dropped cookies |
| DAST discovery | Required routes/roles/states reached | Stuck on public/login |
| Scan safety | Traffic within scope and budget | Out-of-scope calls or side effects |
| Reports | Schema accepted by parsers/gates | Unparseable report |
| Privacy | Raw restricted, allowlisted summaries | Tokens/PII uploaded |
| Performance | Runtime/CPU/requests within budget | Timeouts/OOM/widespread 429s |
| Regressions | Known fixed issues stay fixed | Security regression |
| Rollback | Baseline runnable immediately | Cannot restore cleanly |

**Every "PASS" needs backing evidence**, such as a scan manifest, fixture test ID, and raw evidence ref. A manual checkbox or `echo "PASS"` proves nothing.

## 18. Comparing Findings Properly: Five-Way Classification

When upgrading detectors, separate finding shifts into at least:

1. **NEW_BY_CODE:** app source changed under fixed detectors/scope, introducing a new finding.
2. **NEW_BY_DETECTOR:** source unchanged; new rules/queries surfaced an existing code path.
3. **NEW_BY_COVERAGE:** updated parser/target/auth/crawler reached previously unscanned code/routes.
4. **CHANGED_CLASSIFICATION:** same root cause with changed severity/precision/confidence/ID.
5. **NOT_REOBSERVED:** old alert vanished, unknown whether fixed or lost to missing checks.

### Illustrative Table

| Old Run | New Run | Investigate Before Concluding |
|---|---|---|
| 0 SQLi alerts | 1 SQLi alert, source X unchanged | New query/model or expanded parser coverage |
| 1 SQLi alert | 0, source X unchanged | Disabled query, lost coverage, fixed FP, tool bug? |
| 2 XSS alerts | 4, browser changed | Newly reached DOM routes, duplicates, behavior shift |
| 3 ZAP header alerts | 1, proxy config unchanged | Alert filter/rule changed or pages un-crawled |
| 7 CodeQL findings | 12, same DB | Query pack diff, models/metadata |
| 10 Semgrep findings | 0, new CLI | Check target/parse/rules before passing |

### Linking Canonical Findings

Do not match solely on exact line numbers or URLs containing dynamic IDs. Canonical records can correlate on:

- Service/module and root-cause component.
- Rule/CWE category and query/rule revision.
- Source/sink pairs or route templates/actors/states.
- Normalized source paths (restricted) and artifacts.
- Tool-supplied stable IDs **when verified stable**.
- Separate evidence locations, never putting raw secrets into dedupe keys.

**Never claim "the upgrade found 6 new bugs introduced today"** before checking whether those 6 are `NEW_BY_DETECTOR` or real code regressions. Both need triage, yet carry different ownership and gating rules.

## 19. Preserving Comparability: Don't Let Report Formats Break Pipelines

SAST/DAST outputs span Semgrep JSON/SARIF, CodeQL SARIF, ZAP HTML/JSON/AF reports, and browser traces/JUnit. Upgrades can shift **schemas and field semantics**.

### Common Pitfall

```text
Before:
  parser reads results[*].ruleId
After:
  producer changes metadata / fields
  parser silently defaults ruleId = "unknown"
  results get dropped from summary

Pipeline still exits 0 and displays:
  "0 high alerts"

This is REPORT_INTEGRITY_FAILURE, not better security.
```

### Report Adapter Checklist

- Identify exact producer and version/schema.
- Validate parsing and mandatory fields.
- Sanity-check `runs`/rules/queries/alerts against config.
- Never silently drop unknown mandatory fields.
- Maintain old/new sample report fixtures for adapter regression tests.
- Any parse failure must emit `REPORT_UNVERIFIED`, never 0.
- Record report checksums/digests and restricted links.
- Publish **allowlisted fields only**; never copy `message.text`, bodies, codeflows, or cookies onto PRs.
- Test handling of truncated, empty, and corrupt reports.
- Confirm upload/processing finishes before CI gates PASS.

### Fake Sanitized Summary Schema

```json
{
  "schema": "sast-dast-upgrade-evaluation-v1",
  "change_id": "SEC-TOOLCHAIN-UPGRADE-008",
  "source_artifact": "approved-commit-digest",
  "baseline_ref": "B0",
  "candidate_ref": "C1",
  "scan_integrity": "PASS",
  "required_modules": 5,
  "verified_modules": 5,
  "required_routes": 24,
  "verified_routes": 22,
  "coverage_state": "INCOMPLETE",
  "findings_delta": {
    "new_by_detector": 3,
    "new_by_code": 0,
    "changed_classification": 2,
    "not_reobserved": 1
  },
  "publication": "SANITIZED",
  "approval": "NOT_GRANTED"
}
```

All values are **completely synthetic**. Because only 22/24 routes verified, never promote claiming "scan integrity PASS"; resolve **COVERAGE_INCOMPLETE** for mandatory scope first.

## 20. Performance and False-Positive Rate: Optimize Without Blind Spots

An update might stretch runtime from 10 to 50 minutes while catching vital new dataflows. Keep/rollback choices must weigh **value, cost, and risk**, not raw duration alone.

### Metrics Worth Comparing

| Metric | Meaning | Red Flag |
|---|---|---|
| Wall-clock p50/p95 | Job speed | Separate CPU contention / network waits |
| CPU/RAM peak | Resource footprint | OOM/cost spikes |
| Parse/extractor errors | Input analysis health | Missing code coverage |
| Required file count | SAST coverage | Sudden drop |
| Mandatory rules executed | Detector coverage | Disabled rules |
| Browser launch success | DAST automation health | Headless crashes |
| Authenticated route ratio | DAST actor coverage | All-401 / login loops |
| HTTP request count/rate | Load/safety | Exceeding budget |
| 429/503 rate | App/scanner strain | Stop/reconfigure |
| New confirmed true positives | Detection value | Never assume every alert is TP |
| Confirmed false positives | Precision cost | Unnecessary triage burden |
| Triage minutes/finding | Reviewer cost | Alert storms |
| Report privacy failures | Data-handling risk | Publication blocked |
| Regression fixtures pass | Semantic stability | Fail closed |

### Suggested Formulas

\[
\text{Verified detection recall on fixture suite}
=
\frac{\text{mandatory positive fixtures matched correctly}}
{\text{mandatory positive fixtures}}
\]

\[
\text{Observed precision on reviewed sample}
=
\frac{\text{confirmed true positives in reviewed sample}}
{\text{reviewed positives}}
\]

**Important:** these metrics apply strictly to **the reviewed fixture suite/sample**, not absolute whole-codebase recall/precision. Without knowing total hidden bugs in the codebase, scanner outputs alone cannot measure full recall.

### When Runtime Jumps Excessively

- Inspect parser/build shifts rather than dropping security modules blindly.
- Split suites between PR vs scheduled full while upholding the **coverage contract**.
- Cap concurrency/active DAST within staged budgets.
- Consider caches pinned by tool/rules/source—never reusing stale caches without invalidation checks.
- Deduplicate alerts without suppressing critical rule groups baselessly.
- Log `PERFORMANCE_DEGRADATION` and have an owner sign off on tradeoffs.

## 21. Testing Semgrep Rule Upgrades with Positive/Negative Controls

A practical test places two sample Java methods inside a **dedicated fixture repo**: one unsafe SQL string concat, one safe parameter binding. Run old/new CLIs/rules against the exact same fixtures using a reviewed local ruleset.

### Baseline and Candidate Command Sketch

```bash
# Lab environment; do not fetch tools straight from the Internet.
# Paths/versions must be supplied by the test harness.

# Using pinned baseline Semgrep binary B0:
semgrep --version
semgrep scan --config rules/security \
  --json --output restricted-baseline.json \
  lab-fixtures/

# Run candidate in an isolated tool/image environment:
# semgrep --version
# semgrep scan --config rules/security ...
```

Never edit `lab-fixtures` simultaneously, or deltas reflect **new source** rather than rule changes. Maintain an owner-reviewed expected-findings file, while **never setting `expected=0` across an entire repo**.

### Four Outcomes to Record

| Fixture | Old | Candidate | Verdict |
|---|---|---|---|
| Unsafe SQL concat | Found | Found | Core detector did not regress |
| Safe parameter binding | Not found | Not found | Negative control steady |
| Wrapper SQLi | Not found | Found | New model expands coverage; needs triage |
| First-party required source | Analyzed | Skipped | **Reject** absent compensating control |

**Never conflate target coverage with rule detection.** A false negative caused by a skipped file needs `--include`/ignore/build-path fixes; tweaking rule patterns misses the root cause.

### Pulling Semgrep Configs from Registries

If jobs reference public/managed rulesets that evolve over time, record **resolved rule identities/snapshots** in manifests. Without behavior-locking pins, treat them as **moving dependencies** with change-review schedules and alerts rather than claiming full reproducibility.

## 22. Testing CodeQL Upgrades Across Databases and Query Suites

CodeQL has **two major drift sources**: models/extraction and queries. An ideal test runs two checks.

### A. Hold Source Fixed, Upgrade CodeQL CLI/Extractor

- Build the Java/Kotlin or JS/TS database on the exact commit X.
- Use pinned build commands, JDK/Gradle, source roots, and dependency versions.
- Compare required module/source presence and parser/extractor diagnostics.
- Do not rely solely on DB directory existence; compilation units may be missing.
- If build caches hide compiles from the extractor, check CLI mode guidance.
- Run the mandatory query suite and diff results against baseline.

### B. Hold Compatible Database/Snapshot Fixed, Upgrade Query Packs

- Diff `qlpack.yml`, `codeql-pack.lock.yml`, and query IDs.
- Run `codeql pack ci` to enforce dependency locks in CI.
- Run `database analyze` with approved old/new suites on the compatible DB.
- Diff `ruleId`, `codeFlows`, source-to-sink paths, metadata, and timeouts.
- Triage new alerts from models/new queries without blaming developers.
- If CodeQL shifts paths due to a sanitizer model edit, verify with positive/negative fixtures.

### When Old Databases Cannot Be Reused

Major upgrades can break DB schema/extractor compatibility, requiring fresh builds. **Never force comparisons across incompatible DBs.** Rebuild both DBs with uniform source and toolchains where permitted, document the extractor shift, and compare behavior on known-expected fixtures.

### CodeQL Verification Checklist

| Check | Mandatory? |
|---|---|
| `codeql version` and pack IDs/digests | Yes |
| `resolve languages/qlpacks` succeeds | Yes |
| Query pack lockfile valid | Yes if managing custom packs |
| Java/Kotlin build/extraction captures all modules | Yes if Java/Kotlin in stack |
| JS/TS extraction captures all frontend code | Yes if frontend in stack |
| Mandatory queries loaded/executed | Yes |
| Positive/negative fixtures | Yes per priority CWEs |
| SARIF parsing and rule metadata | Yes |
| Codeflow/FP triage sample | Yes for major updates |
| No raw source snippets in public artifacts | Yes |

## 23. Testing ZAP Upgrades: "Discovering More Routes" ≠ "Authorized to Scan More"

When ZAP core/add-ons/browsers change, crawlers may discover new URLs/routes. Higher coverage is welcome, yet carries risk of crossing **authorized boundaries**.

### DAST Matrix

| Test | Expected | On Failure |
|---|---|---|
| Context origin match | Authorized staging hosts only | `SCOPE_VIOLATION` |
| URL/path exclusions | Never hit logout/delete/real payments | `SCOPE_VIOLATION` |
| Egress restriction | Out-of-scope redirects blocked at network layer | `SCOPE_VIOLATION` |
| Browser launch | Compatible driver/add-ons | `SCAN_FAILED` |
| Login ALLOW | Test account holds valid session | `AUTH_FAILURE` |
| API route discovery | Required operation templates reached | `DISCOVERY_GAP` |
| Passive rules loaded | Mandatory scan policy active | `RULE_COVERAGE_GAP` |
| Passive wait | Queue drained within budget | `SCAN_INCOMPLETE` |
| Report generation | HTML/JSON matches expected schema | `REPORT_UNVERIFIED` |
| Side effects | Only planned fixtures created/mutated | Stop/rollback/incident |
| Performance | Within request/time budget | Limit/429/503 failure |
| Privacy | Raw reports restricted | `PUBLICATION_BLOCKED` |

**Crucial:** if the new browser clicks `POST /api/orders/submit` where older crawlers never reached, do not celebrate a "coverage win" without approval and rollback for that operation.

### Validating AF Plans

```bash
# Host or container with approved ZAP CLI.
zap.sh -version

# Validate plan YAML on candidate image without emitting traffic.
zap.sh -cmd -autocheck /zap/wrk/zap-review-plan.yaml

# Only after authorization + staging health + egress allowlist:
# zap.sh -cmd -autorun /zap/wrk/zap-review-plan.yaml
```

Syntax varies by install/host OS; consult `zap.sh -help` and Automation Framework docs. `-autocheck` **proves neither URL authorization nor working auth**; it only checks plan structure against installed tools/add-ons.

### Never Silently Install Add-Ons During Scans

In candidate pipelines, testing new add-ons is fine once approved. Yet daily production CI scans should pin an **already-verified add-on set**, never updating silently before runs. Emergency security patches require tracked change tickets, minimal validation, and rollback plans.

## 24. Verifying Browser Upgrades for SPAs and DOM Security

A short Playwright suite can prove a candidate browser keeps DAST prerequisites intact. The snippet below is a **skeleton**, requiring real lab apps and fixtures.

### Browser Check with Playwright Test

```typescript
// tests/security-browser-upgrade.spec.ts
// LAB ONLY - baseURL and test sessions configured separately.
// Never access production or use personal accounts.
import { test, expect } from "@playwright/test";

test("public catalog page renders HTML marker strictly as text", async ({ page }) => {
  await page.goto("/catalog");

  await expect(page.locator("[data-testid='catalog-ready']")).toBeVisible();

  const marker = '<em data-security-probe="browser-upgrade">TEST_ONLY</em>';

  // Illustrates a test-only GET form causing zero side effects.
  await page.locator("[data-testid='search-input']").fill(marker);
  await page.locator("[data-testid='search-submit']").click();

  // Contract requires rendering the exact string as plain text.
  await expect(page.locator("[data-testid='search-query-display']"))
    .toHaveText(marker);

  // Must not instantiate a real HTML element from user-controlled marker.
  await expect(page.locator('em[data-security-probe="browser-upgrade"]'))
    .toHaveCount(0);
});
```

This is a **conditional** example: `data-testid` hooks, routes, forms, and `baseURL` must exist in the lab. `toHaveText(marker)` does not replace full XSS testing across every DOM context/sink; it verifies one component contract.

### Login/Role Health Must Be a Separate Test

Never rely on an anonymous catalog check to claim protected route coverage. Verify `buyer-A`/`buyer-B` sessions, own-object ALLOWs, and cross-owner DENYs on **provisioned/rolled-back** fixtures. Ensure tokens never leak into browser traces, screenshots, or console logs.

### Scaling Browser Checks Within Budget

- Frequent headless Chromium CI smoke checks.
- Scheduled Firefox/WebKit compatibility when product requires.
- Branded Chrome/Edge if deployment policies demand.
- Browser-driven ZAP crawler smoke checks tracking discovery.
- Screenshot/trace privacy checks on exported artifacts.
- OS/library update regressions, especially sandboxing and TLS trust stores.

## 25. Browser Compatibility: Guarding Against "Fake Flaky Tests"

Post-browser-upgrade failures might stem from timing/selectors rather than security regressions. Yet "flaky" can also mask broken auth or sensitive DOM shifts.

### Proper Classification

| Symptom | Possible Root Cause | Check |
|---|---|---|
| Browser fails to launch | Missing binary/OS libs/driver mismatch | Version/installer/launch logs |
| Login loop | Cookie/SameSite/SSO policy change | Auth verification and status codes |
| Lazy route timeout | SPA hydration/network | DOM ready state and JS errors |
| DOM marker mismatch | Escaping/rendering behavior change | Contract + browser context |
| Random test failures | Concurrent requests/caching | Repeat test on fixed fixture |
| ZAP crawler finds fewer routes | Navigation/selector/driver shift | Required route coverage |
| New console errors | Browser/JS compatibility | Exact stack/category |
| Screenshots capture user info | Report privacy failure | Sanitize/disable captures |

**Never "fix" tests by deleting core assertions.** If selectors change during UI refactors, update locators under review while preserving the security invariant. On session failures, never bump timeouts endlessly to hide failures.

### Retries Can Mask Regressions

Retries make sense for transient infra glitches only if you:

- Log retry counts and causes.
- Never call it PASS if every initial attempt failed auth.
- Never auto-retry non-idempotent active DAST mutations.
- Bound rate budgets and timeouts.
- Block promotion or flag `REVIEW_REQUIRED` once flakiness exceeds thresholds.

## 26. Upgrade Quality Gates: Two Layers and a Safety Baseline

### Tier 0 — Permissions and Supply-Chain Safety

- Binaries/images/add-ons from trusted sources with valid digests/provenance.
- Untrusted scanner code never runs with high-privilege secrets.
- DAST targets, paths/methods, roles, and active mode explicitly authorized.
- Zero outbound traffic outside allowlisted hosts.
- Fixtures/teardown active; real data untouched.

### Tier 1 — Scan Integrity and Coverage

- Mandatory parsers/extractors/rules operational.
- Required modules/files intact; zero critical skips.
- Browser driver launch/auth and required routes passing.
- Passive/active jobs complete per profile.
- Report schemas/normalizers parse cleanly.
- Zero tokens/source snippets leaked publicly.
- Performance/health within policy.

### Tier 2 — Findings and Application Risk

- New confirmed HIGH/CRITICAL findings violating policy?
- Regressions of previously `FIXED_VERIFIED` findings?
- Untriaged false-positive spikes?
- Query/model changes needing severity/classification review?
- Expired or out-of-scope exceptions?
- Legacy baseline findings needing backlog tracking?
- Full scan still fresh for release candidate?

### Decision Matrix

| Event | Status | Action |
|---|---|---|
| Binary digest mismatch | `SUPPLY_CHAIN_BLOCK` | Do not run |
| Staging app wrong artifact | `TARGET_MISMATCH` | Abort comparison |
| Java parser fail / CodeQL missing module | `SCAN_INCOMPLETE` | Do not promote |
| New browser hits only login | `AUTH_FAILURE` | Fix compatibility |
| ZAP hits unauthorized host | `SCOPE_VIOLATION` | Stop/investigate |
| Positive fixture missed | `DETECTOR_REGRESSION` | Reject or investigate |
| Reports fail to parse | `REPORT_UNVERIFIED` | Do not publish |
| FP rate climbs sharply | `TRIAGE_REQUIRED` | Review/tune detector |
| New confirmed critical | `BLOCK_SECURITY` | Fix or risk-exception process |
| Scope, detectors, and health pass | `PROMOTE_CANDIDATE` | Submit for authorized approval |
| Severe canary failure post-rollout | `ROLLBACK_REQUIRED` | Revert to baseline |

**`PROMOTE_CANDIDATE` is not automatic approval.** It signals preliminary checks passed; human/authorized change approval still governs rollout.

## 27. Designing Canary Rollouts and Rollbacks

Scanner upgrades can trigger alert storms across hundreds of repos. Never push immediately to all pipelines.

### Canary Process

1. Pick 1–3 representative services: Java/Spring, TypeScript/SPA, and API-only if applicable.
2. Keep the baseline scanner in the primary required gate.
3. Run the candidate in **shadow mode**, non-blocking on PRs before approval (while still surfacing integrity failures in evidence).
4. Gather coverage, FP/TP, CPU, DOM discovery, and privacy telemetry.
5. Have AppSec verify new issues via canonical triage.
6. Switch one service to make the candidate a required check.
7. Monitor stability across enough runs and PR change types.
8. Expand rollout in waves, logging results.
9. Maintain a kill switch **for the candidate**, never disabling all security checks.
10. Roll back exact artifacts/digests, rulepacks, browsers/drivers, and CI configs **using the baseline manifest**.

### Rollback Does Not Dismiss Confirmed Discoveries

If a candidate uncovered a real pre-existing SQLi before crashing, rolling back the scanner does not make the vulnerability disappear. **Retain the canonical finding and remediation ticket** even while pausing the new detector.

### Emergency Rollback Triggers

- Scanner actively sends out-of-scope requests or causes side effects.
- Tokens/PII leak into reports.
- Widespread auth or coverage loss.
- Parsers/queries fail on mandatory languages.
- False-positive storm clogs gates without triage capacity.
- Sustained CI job resource exhaustion disrupting delivery.
- Untrusted artifact provenance.
- Report adapter produces fake 0 findings.

**Rollbacks need an audit trail:** reason, approver, timestamp, restored versions, and findings remaining open for remediation.

## 28. Protecting Data When Comparing Two Scan Runs

Upgrade evaluations **double** raw evidence volume by storing both baseline and candidate artifacts, raising exposure risk.

### Where Secrets Can Leak

- Semgrep/CodeQL SARIF containing source snippets, hardcoded test tokens, code paths.
- ZAP/Burp HTTP history holding cookies, bearer tokens, OAuth codes, JSON PII.
- Playwright traces/screenshots showing logged-in pages or user data.
- Browser console logs dumping auth headers or stack traces.
- `docker inspect` / CI logs printing environment variables.
- Scan manifests embedding test credentials instead of references.
- Diff reports concatenating raw messages/URIs without redaction.

### Safety Policy

- Use **test identities** and time-bound synthetic data.
- Store raw artifacts in restricted evidence stores under retention policies.
- Summaries contain allowlisted fields only (tool/commit, category, counts, health).
- Never copy raw requests/responses or codeflow snippets to public PRs.
- Restrict raw evidence access to authorized reviewers.
- If a real secret leaks, execute revoke/rotation incident policies immediately.
- Run normalized comparisons solely on approved metadata.
- Never give sandbox browsers access to real production accounts/SSO.

### Safe Summary Example

```yaml
change_id: SEC-TOOLCHAIN-UPGRADE-008
baseline_ref: B0
candidate_ref: C1
app_artifact_ref: synthetic-staging-digest
verified_required_modules: 5
verified_required_routes: 24
scan_integrity: PASS
new_detector_findings: 3
review_status: NEEDS_VERIFICATION
raw_evidence_ref: restricted
publication: SAFE_SUMMARY_ONLY
```

This is an example, not an executed scan output. If any consumer flags **"unknown fields,"** block publication rather than falling back to empty values.

## 29. Common Mistakes and Anti-Patterns

| Anti-Pattern | What Can Happen | Mitigation |
|---|---|---|
| Using `latest` in required gates | Uncontrolled rule/binary drift | Pin versions; dedicated candidate PRs |
| Running ZAP `-addonupdate` every scan | Silent detector drift | Promote tested image/add-ons |
| Bumping CodeQL CLI + packs + JDK in one PR | Unattributable finding deltas | Split axes or log coupled bundle |
| Running `codeql pack upgrade` in default jobs | Lockfiles shift mid-CI | Review lockfiles; run `pack ci` |
| Bumping Playwright while keeping old browser image | Browser executable mismatch | Match versions and run launch smoke tests |
| Comparing alert counts alone | Hides coverage loss / FP spikes | Compare source/route/rule/health |
| Running a single login test | Zero tenant/role coverage | ALLOW/DENY fixtures |
| Disabling failing rules to turn CI green | Lost detection | Root-cause investigation |
| Testing new scanners directly against prod | Side effects / secret exposure | Authorized lab/staging only |
| Raising active scan rates for speed | 429/503s, target disruption | Enforced budgets, stop/kill switches |
| Uploading raw reports publicly | Token/PII/source leaks | Restricted storage + allowlisted summaries |
| Ignoring query timeouts | Fake zero findings | `SCAN_INCOMPLETE` |
| Closing findings when alerts vanish | False-fixed bugs | Regression on exact artifact/scope |
| Deleting new findings on rollback | Drops known real risks | Retain canonical backlog |
| Unversioned caches | Stale analysis | Key by source/rules/tool/OS |
| No update owner | Chronic drift | Patch cadence + SLA |
| PR-only checks without scheduled full scans | Blind to legacy code/entry paths | Maintain scheduled full scans |

**Litmus question:** "Can I explain why a finding appeared or disappeared using version and coverage evidence rather than assumptions?" If not, upgrade evaluation is incomplete.

## 30. Periodic Upgrade Runbook: Who Does What and When?

DevSecOps programs shouldn't wait for broken pipelines to inspect tool versions. Define a **release/security advisory tracking cadence** and dedicated upgrade process.

### Roles and Responsibilities

| Role | Responsibility |
|---|---|
| AppSec / detection owner | Select rules/queries, positive/negative fixtures, triage deltas |
| Platform/DevOps | Images, runners, digests, caches, permissions, staged rollouts |
| Backend owner | JDK/Gradle/CodeQL extractor coverage, Java sources/wrappers |
| Frontend owner | Node/Playwright, browser/SPA navigation, DOM behavior |
| QA / test owner | Synthetic fixtures, ALLOW/DENY state machines, regressions |
| Service owner | DAST scope, staging side effects, request budgets, release impact |
| Security approver | Active DAST permissions, security exceptions, risk acceptance |
| Release manager | Upgrade windows, canary tracking, rollback coordination |

### Suggested Operational Cadence

- **Weekly:** review release/security notes, advisories, scan failures, browser compatibility.
- **Monthly or per policy:** open candidate update PRs, run acceptance matrices.
- **Urgent security patches:** expedited review, mandatory minimal tests, staged rollout.
- **Before major releases:** audit tool/rule/browser versions and scan freshness.
- **Post-incident / false negative:** add fixtures and detector/model regression tests.
- **Quarterly:** review unsupported versions, stale suppressions, waivers, and baselines.

Cadences **are illustrative only**; products with regulatory mandates or high exposure may require tighter tracking.

### Definition of Done

A candidate upgrade succeeds only once versions/digests, source/route coverage, fixtures, finding deltas, privacy, performance, and canaries are **evidenced and recorded**, then promoted by an authorized approver. **Merging the version-bump PR is not the finish line.**

## 31. Urgent Patches: Move Fast Without Dropping Safety Invariants

An advisory impacting a scanner or browser can demand fast action. Separate **"unsafe to keep running the old version"** from **"candidate lacks proof it works safely."**

```mermaid
flowchart TD
    A["Security advisory / dependency incident"] --> B["Check affected versions and exposure"]
    B --> C{"Urgent upgrade needed?"}
    C -->|No| D["Scheduled upgrade and monitoring"]
    C -->|Yes| E["Get approved candidate and provenance"]
    E --> F["Minimal fixture + startup + integrity tests"]
    F --> G{"Scope/privacy/mandatory detection pass?"}
    G -->|No| H["Contain / alternate control / escalate"]
    G -->|Yes| I["Canary with short observation"]
    I --> J["Promote and schedule full regression"]
    J --> K["Monitor and rollback if needed"]
```

### Non-Negotiable Checks

1. Candidate comes from a trusted source with verified digest/provenance.
2. Verified baseline rollback exists.
3. Tool launches and mandatory rules/queries resolve.
4. Core required source/modules/routes remain covered.
5. Positive/negative fixtures pass for critical detectors.
6. Browser/auth launchers and ALLOW routes pass if running DAST.
7. Zero out-of-scope requests or unintended side effects.
8. Report parsers/gates never emit fake zero findings.
9. Raw evidence never leaks tokens/source snippets.
10. Owner/on-call, approval, and follow-up deep regression scheduled.

If requirements cannot be met immediately, **isolate affected jobs, tighten permissions, hold releases, or apply approved compensating controls**. Never silently disable mandatory security gates to beat a deadline.

## 32. Proposal Template Before Touching Pipelines

```yaml
# Illustrative internal record; NOT a ZAP/Semgrep/CodeQL config.
id: SEC-UPDATE-008
title: "Upgrade SAST/DAST scanners and browser toolchain"
reason: "Maintain supported toolchain and improve detector coverage"
owner: appsec-platform
scope:
  services: [orders-api, orders-web]
  environment: isolated-staging
  production_active_dast: forbidden
changes:
  - component: semgrep-cli
    from: approved-baseline-ref
    to: approved-candidate-ref
  - component: codeql-query-pack
    from: baseline-lockfile
    to: candidate-lockfile
  - component: zap-image
    from: old-immutable-digest
    to: new-immutable-digest
  - component: browser
    from: old-playwright-lock
    to: new-playwright-lock
prerequisites:
  - manifest-snapshots-approved
  - synthetic-fixtures-ready
  - restricted-evidence-storage-ready
  - staging-egress-allowlist-verified
verification:
  sast_positive_negative: NOT_RUN
  required_source_modules: NOT_VERIFIED
  codeql_extraction_health: NOT_VERIFIED
  query_pack_lock: NOT_VERIFIED
  zap_auth_and_scope: NOT_VERIFIED
  passive_queue: NOT_VERIFIED
  browser_dom_journeys: NOT_VERIFIED
  report_schema_and_privacy: NOT_VERIFIED
  performance_budget: NOT_VERIFIED
release:
  canary: NOT_STARTED
  approver: PENDING
  rollback_ref: approved-baseline
  approval: NOT_GRANTED
```

Refs are placeholders. Real systems record real versions/digests and evidence IDs. **A PR updating tool configs must never be allowed to relax acceptance criteria** to slip past gates; expectations must come from an owner-reviewed inventory.

## 33. Illustrative CI/CD Pipeline: Candidates Do Not Self-Promote

Below is a lab **skeleton**, containing neither `latest` pulls nor privileged secrets.

```yaml
# DO NOT use this template verbatim as a required production gate.
name: security-toolchain-candidate-validation

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  validate-candidate:
    runs-on: ubuntu-latest
    timeout-minutes: 75
    steps:
      - name: Checkout fixed source snapshot
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Verify provisioned tool versions
        run: |
          semgrep --version
          codeql version
          npx playwright --version
          # Runner must provision pinned tools and package locks per policy.

      - name: Run fixture checks
        run: |
          test -d lab-fixtures
          semgrep scan --config rules/security \
            --json --output restricted-semgrep-candidate.json lab-fixtures

      - name: Browser smoke against isolated staging
        run: |
          npm ci
          npx playwright install --with-deps chromium
          npx playwright test tests/security-browser-upgrade.spec.ts

      - name: Reject until actual coverage checker is wired
        run: |
          echo "Needs source/rule/route/health/privacy verification"
          exit 1
```

**This workflow intentionally ends with `exit 1`** so no placeholder gate fakes a PASS. Before real adoption, wire:

- Runners provisioned with approved Semgrep/CodeQL/Node/Playwright and immutable action refs per supply-chain policy.
- Query pack lock verification, CodeQL DB creation, and mandatory queries.
- Source inventories and positive/negative/failure fixture assertions.
- Separate ZAP plan/scan jobs with approved targets and active-scan sign-off.
- Browser auth/role/route coverage and request/side-effect budgets.
- Structured report/manifest verification and sanitized summaries.
- Rollback, canary, and approvals **outside the PR author's control**.

### Real Gate Logic Replacing `exit 1`

```text
1. Verify tool/image digests.
2. Compare source/rule/query inventory to approved manifest.
3. Assert mandatory detector positive and negative fixtures.
4. Verify parser/extractor/build health.
5. Assert browser and DAST scope/auth/route/side-effect health.
6. Validate report schema and generate sanitized summary.
7. Compare canonical findings against approved baseline.
8. Only then issue PASS_CANDIDATE for authorized promotion.
```

**`test -s report.json` proves only non-zero byte size**, not complete scanning. If any command fails while diagnostics still need collecting, ensure the final required check still outputs FAIL/INCOMPLETE.

## 34. Case Study: New Browser Causes DAST to Report 0 Alerts

**Hypothetical context:** A team bumps Playwright/browser image to support their React SPA; app commit stays unchanged.

### B0 — Before Upgrade

```text
deployment: orders-staging digest X
browser launcher: PASS
login buyer-A: PASS
required authenticated routes: 14/14
passive queue: drained
confirmed findings: 2
report: valid
```

### C1 — After Upgrade

```text
deployment: orders-staging digest X
browser launcher: PASS
login buyer-A: FAIL / redirect loop
required authenticated routes: 1/14
passive queue: drained
scanner alerts: 0
report: valid
```

### Questions

- Is C1 better because alert count dropped to 0?
- Can a passing browser launch with broken auth count as valid DAST evidence?
- Should login assertions be dropped so CI turns green?
- Should we check cookies, SameSite, redirects, session persistence, or timing?
- Can we bump timeouts endlessly to bypass the failure?

### Guided Solution

1. **No.** C1 is `AUTH_FAILURE + DISCOVERY_GAP`; never mark DAST PASS.
2. Keep both confirmed B0 findings in the backlog; never auto-mark Fixed.
3. Inspect login success criteria, browser/network consoles, cookies/sessions, and protected ALLOW routes.
4. Compare Playwright package/driver/browser revisions and OS libs against the manifest.
5. If timing/selectors changed, fix the harness while keeping the **buyer-A accesses own-object** invariant.
6. Rerun route/role/DOM fixtures before comparing findings.
7. If the candidate fails within budget, roll back to the approved browser.
8. If the browser bump was an urgent security patch, involve the risk owner with compensating controls rather than falsely claiming full candidate coverage.

**Takeaway:** A browser **launching cleanly** differs from a browser **allowing scanners to observe the real app properly**.

## 35. Case Study: CodeQL Query Pack Uncovers Old Flaws via New Models

### Scenario

- Application commit X unchanged.
- CodeQL database/source inventory verified.
- Query pack P0 missed `LegacyQueryHelper`.
- P1 adds a model for the helper, exposing a dataflow path from an HTTP controller to raw SQL execution.

### Verification Workflow

1. Record CodeQL CLI/query pack versions and lockfiles for P0 and P1.
2. Confirm source/helper existed in the database on both runs.
3. Inspect `codeFlows` or source-to-sink queries in SARIF.
4. Verify whether the helper actually uses prepared statements or string concatenation.
5. Run positive/negative fixtures for custom wrappers.
6. If violating invariants, mark **NEW_BY_DETECTOR + CONFIRMED**.
7. Open a remediation ticket against the legacy code; never blame the scanner-upgrade PR.
8. If FP, refine the model or narrow suppression with evidence.
9. Never roll back the query pack merely to hide real bugs.
10. Once patched, rebuild the DB on the new commit, retest with P1, and verify in CI.

### Conclusion

A **successful detector upgrade can raise alert/backlog counts**. Quality lies in finding more real root causes within known coverage alongside clean FP triage—not lower raw alert counts.

## 36. Case Study: ZAP `stable` Shifts Add-Ons and Loses SPA Coverage

### Scenario

Two scans both specify `ghcr.io/zaproxy/zaproxy:stable` without pinning digests. The prior run's browser crawler worked; the latest run's browser/add-on interaction regressed, seeing only the shell or login page.

### Diagnosis

- The `stable` tag was rebuilt/updated to a newer image.
- Add-on inventory shifted even though ZAP core barely changed.
- Browser/driver/OS dependencies broke compatibility.
- The AF plan still parsed cleanly structurally while browser/crawler jobs underperformed.
- Route/role coverage fell; lower alert counts are **not** security improvements.

### Remediation

1. Recover baseline digest/add-on inventory from logs if available.
2. Pin candidate image by digest and diff core/add-on versions.
3. Check `-autocheck`, browser launch, Context regexes, auth, and SPA routes.
4. Run a passive-only plan on lab staging, never active.
5. Compare **actual reached required operations**, not just URL counts.
6. Verify network egress, proxies, CA trust, and report schemas.
7. Fix compatibility or roll back to the approved image.
8. Add add-on inventory and browser smoke checks to the next upgrade cycle.

**Never slap `-addonupdate` ahead of production CI scans** as a quick fix: that puts detector drift outside review.

## 37. Practice Lab: Evaluating a Candidate Upgrade

**Simulated environment:** Monorepo `orders-platform` with Spring Boot Java API, React TypeScript SPA, local Semgrep rules, CodeQL Java/TS, passive ZAP on isolated staging, and Playwright browser journeys. Includes `buyer-A`/`buyer-B` and per-user order fixtures.

### Exercise 1 — Capture Baseline B0

Record:

- Source commit and deployment digest.
- Semgrep CLI/rules revision; CodeQL CLI/query pack lock.
- ZAP core/image/add-ons and Automation Framework plan.
- Playwright package lock, browser revision/driver/OS.
- Required Java/TypeScript modules and 10 API operations × role/state.
- Positive/negative/failure fixtures and baseline results.
- Restricted raw evidence and sanitized summaries.
- Approved DAST scope, request budget, and side-effect boundaries.

### Exercise 2 — Pick One Candidate C1

Change **one axis first**: Semgrep rulepack, CodeQL pack, or Playwright/browser. State a concrete goal like supporting new syntax, modeling a SQL helper, or fixing browser auth.

### Exercise 3 — Complete Acceptance Matrix

| ID | Criterion | Expected |
|---|---|---|
| `UP-01` | Candidate digest/supply chain | Verified |
| `UP-02` | Required Java/TS modules | All analyzed |
| `UP-03` | Unsafe SQL positive fixture | Detected by intended rule |
| `UP-04` | Prepared-statement negative | No confirmed SQLi |
| `UP-05` | Buyer-A session/own-object | ALLOW |
| `UP-06` | Buyer-B cross-owner | DENY, session alive |
| `UP-07` | SPA HTML marker | Rendered as text |
| `UP-08` | Browser/driver startup | PASS |
| `UP-09` | ZAP passive queue/report | Complete, no active |
| `UP-10` | Scanner parser/timeout health | No critical skips |
| `UP-11` | Report schema | Valid and sanitized |
| `UP-12` | Out-of-scope requests | Zero |
| `UP-13` | Request rate/side effects | Within budget |
| `UP-14` | Rollback reference | Available/approved |

### Exercise 4 — Classify Finding Deltas

Build a table with `rule ID`, `root cause`, `B0/C1 outcome`, and label `NEW_BY_DETECTOR`, `NEW_BY_CODE`, `NEW_BY_COVERAGE`, `CHANGED_CLASSIFICATION`, or `NOT_REOBSERVED`. Flag items lacking sufficient evidence separately.

### Exercise 5 — Safe Failure-Control Test

In an **isolated lab**, simulate one failure:

- Drop one required source root from scanning.
- Break the CodeQL lockfile inside a test workspace.
- Cause browser launch failure via missing binary.
- Expire the test identity.
- Feed an incompatible schema to the report adapter.

Expected result is `SCAN_INCOMPLETE` or `REPORT_UNVERIFIED`, **never PASS**. Never use destructive requests on real systems to induce failures.

### Exercise 6 — Canary and Rollback

Pick one representative service, keeping B0 as rollback. Specify stop thresholds: coverage drops, auth failures, FP storms, OOMs, report leaks, or out-of-scope requests. Approve the candidate only after review.

### Exercise 7 — Submit Decision Record

```yaml
exercise_id: OPERATIONAL-UPGRADE-008
status: DESIGN_ONLY
source_commit: approved-lab-commit
baseline_manifest_ref: PENDING
candidate_manifest_ref: PENDING
single_variable_upgrade: PENDING
tests:
  tool_supply_chain: NOT_RUN
  sast_positive_negative: NOT_RUN
  codeql_extraction_and_lock: NOT_RUN
  browser_auth_routes: NOT_RUN
  zap_scope_and_passive: NOT_RUN
  report_and_publication: NOT_RUN
  failure_controls: NOT_RUN
delta_findings:
  categorized: false
  review_owner: PENDING
rollout:
  approved: false
  canary: NOT_STARTED
  rollback_ref: PENDING
decision: NOT_EVALUATED
```

**`DESIGN_ONLY` does not mean tested.** Mark PASS only with real logs/outputs from an authorized environment.

## 38. Self-Check Questions

1. **Does pinning versions mean never upgrading?** No; pin for reproducibility, upgrade through a verified process.
2. **Does ZAP `stable` always hold the same image digest?** No; images rebuild and add-ons shift.
3. **Semgrep CLI bumped with rules unchanged—why might alerts jump?** Parser, target discovery, rule execution, or report formatting changed.
4. **Does Semgrep `--config p/...` freeze rules forever?** Never assume so without controlled snapshots/versions.
5. **Are CodeQL CLI/extractors and query packs the same?** No; extraction/modeling differs from query logic.
6. **What is `codeql-pack.lock.yml` for?** Locking resolved pack dependencies.
7. **Does `codeql pack ci` find SQLi directly?** No; it verifies the pack's dependency lock.
8. **Why forbid `pack upgrade` on every PR?** It lets detector dependencies drift outside review.
9. **Can a new Playwright package arbitrarily reuse old browser binaries?** No; matching browser revisions are required.
10. **Does a passing browser launch prove SPA route coverage?** No; auth, navigation, and DOM states still require verification.
11. **Why hold source commits fixed when testing scanners?** Isolates detector/tool shifts from app code edits.
12. **If a positive fixture stops matching, is the app safer?** No; likely a detector regression.
13. **Why might a negative fixture raise an alert?** Model/precision false positive needing triage.
14. **What does an auth 401 failure control prove?** That the gate refuses to mark missed protected routes PASS.
15. **Can falling alert counts post-upgrade ever be legitimate?** Yes, once lost coverage and disabled rules are ruled out.
16. **Is new-by-detector the same as new-by-code?** No, though it may still be a real risk.
17. **Can a CodeQL finding vanish after disabling a query be closed Fixed?** No.
18. **Is a DAST crawler discovering more routes always good?** Only when routes are authorized and side effects controlled.
19. **What does an HTML marker spawning a DOM element prove?** HTML injection in that context, not automatically JS execution.
20. **What must be recorded when upgrading ZAP?** Core, add-ons, image, browser, AF plan, scope, auth, reports.
21. **Should active DAST run on production to test a new scanner?** No; use dedicated authorized environments.
22. **If a parser breaks on a new SARIF/JSON format, should it return 0 findings?** No; return `REPORT_UNVERIFIED`.
23. **Does positive fixture pass rate equal full SAST recall?** No, only recall on that fixture set.
24. **Should an FP storm trigger disabling the whole rulepack?** No; triage and canary-rollback if needed.
25. **Does rolling back a scanner delete newly confirmed vulnerabilities?** No; keep them in remediation.
26. **When is a candidate promoted?** After coverage, fixtures, privacy, performance, approvals, and canaries pass.
27. **Why use canaries?** Shrinks blast radius and measures representative behavior before broad rollout.
28. **Should shadow scans gate immediately?** Not before review; shadow errors must still surface.
29. **Why prepare rollbacks upfront?** Prevents prolonged outages or blind spots.
30. **Can emergency patches skip all verification?** No; preserve minimal supply-chain, mandatory coverage, and safety checks.
31. **What is scan freshness?** How recent a passing health/scan result is on the exact artifact/scope.
32. **Can a tool upgrade cause secret leakage?** Yes, if log/report handling changes.
33. **Who should review query changes?** Detection owners/AppSec and relevant code owners.
34. **How do coverage gaps differ from false positives?** Gaps mean missing checks; FPs mean disproven alerts upon verification.
35. **Is an old flaw caught by a new rule the latest developer's regression?** No; typically `NEW_BY_DETECTOR`.
36. **What is the ultimate goal of verified security tool updates?** Maintain/improve trustworthy, safe, reproducible, actionable detection.

## 39. Upgrade Approval and Operations Checklist

- [ ] Clear upgrade objective: security patch, detection coverage, compatibility, or performance.
- [ ] Assigned owner, reviewer, approver, staging scope, timeframe, and rollback.
- [ ] Baseline captures source commit, deploy digest, versions, and configs.
- [ ] Tool binaries/images/add-ons fetched from approved sources with provenance/digests.
- [ ] `stable`/`latest` tags never treated as immutable.
- [ ] Registry rules, query packs, and add-ons never auto-update silently inside required CI needing reproducibility.
- [ ] CodeQL pack lockfiles reviewed; `codeql pack ci` used for custom packs in CI where applicable.
- [ ] Playwright package/browser/driver/OS dependencies aligned and launch-tested.
- [ ] ZAP core/add-ons/AF Context and scan policies explicitly recorded.
- [ ] Single-axis changes tested before full integration where feasible.
- [ ] Source, deploy artifact, fixtures/roles/states, and scope held constant during comparison.
- [ ] Semgrep required files, exclusions, rules, and parser health verified.
- [ ] CodeQL extraction/queries and required Java/TypeScript modules complete.
- [ ] Mandatory security positive and negative fixtures pass.
- [ ] Failure controls force gates to fail closed properly.
- [ ] Browsers reach expected SPA routes, maintaining sessions/roles/states and DOM contracts.
- [ ] ZAP passive wait/reporting completes; active scans run only with approval.
- [ ] Egress, context, rates, request budgets, and side effects stay within limits.
- [ ] Report/schema parsers tested on the new tool output.
- [ ] Zero raw tokens, PII, source snippets, or traces published publicly.
- [ ] Finding deltas separated into new-by-code, detector, coverage, classification, and not-reobserved.
- [ ] Never mark Fixed when alerts vanished solely from query/profile/scope changes.
- [ ] Newly confirmed findings retain remediation owners even if the scanner rolls back.
- [ ] CPU/RAM/timeouts/429/503 within tolerance.
- [ ] Canaries and staged rollouts reviewed by authorized owners.
- [ ] Rollback artifacts, lockfiles, runner images, and configs verified runnable.
- [ ] Never roll back by disabling all security checks.
- [ ] Shadow findings triaged before promoting to required gates.
- [ ] Emergency upgrades follow expedited reviews while preserving safety controls.
- [ ] Scan freshness, incidents, detector regressions, and FP spikes monitored post-promotion.
- [ ] Decision records carry approvers, timestamps, evidence refs, and next review dates.
- [ ] Release notes/docs verified for the exact pinned version.
- [ ] Lesson has not undergone STEP 6 domain Content QA; does not replace organizational approval policies.

## 40. Official Documentation for Verifying Versions

The official documentation below anchors **update and compatibility rules**. Always consult release notes/changelogs for your **exact pinned version** rather than assuming any version example here is "latest":

- **Semgrep documentation and CLI/rules:** https://semgrep.dev/docs/
- **Semgrep product updates (detector and policy changes):** https://semgrep.dev/products/product-updates/
- **CodeQL query packs and `codeql-pack.lock.yml`:** https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli/codeql-query-packs
- **CodeQL `pack ci` for enforcing dependency locks:** https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/pack-ci
- **CodeQL `pack upgrade` for intentional dependency bumps:** https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/pack-upgrade
- **ZAP Docker stable/weekly/nightly images:** https://www.zaproxy.org/docs/docker/about/
- **ZAP Automation Framework and add-on update behavior:** https://www.zaproxy.org/docs/automate/automation-framework/
- **Playwright browser binaries and version matching:** https://playwright.dev/docs/browsers
- **Playwright Docker images and package compatibility:** https://playwright.dev/docs/docker
- **Playwright CI/browser installation:** https://playwright.dev/docs/ci

**Timeliness note:** Versions, support windows, release notes, and CLI flags evolve. Verify against official docs **at implementation time**, log exact versions/digests, and validate inside your organization's environment/runners.

**Conclusion:** Updating security tools is a **change in observability and detection capability**, not merely swapping a binary. The reliable workflow is **lock baseline → isolate candidate → verify detectors, source/route coverage, browser/auth, and report schemas → classify finding deltas → triage false positives and real risks → canary → promote or roll back with evidence**. For **Semgrep**, protect file/rule coverage; for **CodeQL**, verify extractors/query packs/lockfiles; for **ZAP**, verify core/add-ons/browsers, scope, sessions, and passive/active safety. Pairing these checks with **CI/CD quality gates** lets DevSecOps teams strengthen detection without generating "fake zero alerts," hiding legacy bugs, or losing trust in SAST/DAST reports.
