# Verifying Licenses, Edition-Specific Features, and Operational Costs

## 1. The problem: “free” tools yet pipelines still fall short

A team responsible for 12 Java/Spring and TypeScript repositories is preparing a DevSecOps rollout. They want **Semgrep** for fast pull-request feedback, **CodeQL** for complex dataflows, and **OWASP ZAP** for testing running staging applications. A manager asks: “All three have public source or free editions, so can we use every feature for our commercial systems at zero cost?”

The answer is **you cannot infer that from “open source” or “free.”** You must separate:

- Licenses of the **engine, CLI, rule packs, add-ons, and managed services**; usage rights may differ across each.
- Features **actually available** in the exact version, service tier, CI environment, and account entitlements.
- Costs of **ownership and operations** beyond subscription fees: runners, build resources, storage, test environments, scanner authentication, false-positive triage, rule updates, and incident support.
- Application scope: scanning commercial source internally, selling scanning services to clients, embedding tools inside distributed products, or offering third-party SaaS are **distinct usage scenarios**.
- Value generated: a \$0-license tool can still consume massive triage hours, whereas a paid tier may lower operational cost if results are cleaner.

This lesson belongs to the **Tool Selection** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** from **DAST**, use **Semgrep, CodeQL, and ZAP** to find vulnerabilities, verify results, handle false positives, and integrate checks into CI/CD. This lesson focuses on **auditing licenses, verifying features on real versions, and estimating total cost of ownership**, rather than recommending a specific brand.

**Point-in-time scope:** this document references official sources verified at the time of writing on **2026-12-07**. Features, tier caps, terms, prices, SKU names, and add-on statuses can change. Before purchasing or deploying, re-verify effective legal texts and actual contracts. Dollar figures in the exercises are **educational assumptions**, not vendor quotes.

### Learning objectives

After this lesson, learners can:

1. Distinguish **license**, **entitlement**, **feature availability**, **runtime compatibility**, and **total cost of ownership (TCO)**.
2. Audit licenses by **component**: engine, rules/query packs, CLI, scanner image, plugins/add-ons, hosted platform, and support services.
3. Ask the right legal questions regarding internal use, closed-source scanning, redistributing tools/rules, and client-facing services.
4. Build a feature matrix across **tool/version/edition/plan/add-on/OS/language/build mode** and verify via PoC.
5. Estimate compute, license, runner, storage, finding-investigation, rule-governance, support, and downtime costs.
6. Design fair comparison tests for Semgrep/CodeQL/ZAP using shared scope, test fixtures, and coverage denominators.
7. Explain why “no alerts” or “scanner succeeded” does not equal meeting security objectives.
8. Compile a buy/adopt proposal with evidence, residual risks, owners, and re-evaluation triggers.

## 2. Five layers to audit separately

| Layer | Question to answer | Common misconception |
|---|---|---|
| **License** | Under what terms may the org use, modify, distribute, or offer as a service? | MIT-licensed query repo does not mean the CLI/engine is MIT. |
| **Entitlement / tier** | What rights are enabled for the tenant/org, and what seat/repo/scan caps apply? | “Has a Free tier” does not mean Pro features exist in the Community CLI. |
| **Version features** | Does the exact version/build/add-on support the feature, and is it stable/beta/deprecated? | Docs describe a newer ZAP add-on while CI images ship an older version. |
| **Operational fit** | Does the scanner run on our OS, languages, frameworks, network, and builds? | CodeQL bundle has queries yet the extractor/build fails to create a valid DB. |
| **Lifecycle cost** | What is license + infra + engineering hours + upgrades + storage + incidents? | A free tool needing days to fix scanner authentication is still expensive. |

A solid evaluation sheet records **five independent conclusions**, not a single “meets needs: yes/no” column.

### 2.1. Evidence carries different weight

Prioritize **official license texts/effective contracts**, vendor documentation for the exact version, and live PoC outputs in your environment. Blog posts, sales decks, community comparisons, and issue threads help raise questions, yet never replace legal terms or functional verification.

### 2.2. Engineering due diligence is not legal advice

Engineers must **gather the exact licenses, scope, and evidence** so legal/procurement can decide when commercial risks arise. Never assume “license allows commercial use” means **copying all rules, selling SaaS scanning, or dropping `NOTICE` files**.

## 3. Classifying software assets inside a security toolchain

A scanning suite contains multiple separately licensed items:

| Asset | Examples | What to record |
|---|---|---|
| **Core engine** | Semgrep Community Edition, ZAP core | Repo, revision, `LICENSE`, copyright/`NOTICE`. |
| **CLI/binary bundle** | CodeQL CLI, containerized executables | Exact terms and usage conditions, platform support. |
| **Rules/query packs** | Semgrep Registry rules, CodeQL query packs | Separate license, source, version, sharing/editing terms. |
| **Add-ons/extensions** | ZAP marketplace add-ons, authentication integrations | Add-on ID, version, status, license/third-party deps. |
| **Container image** | CI scanner image | Tag/digest, registry source, SBOM/third-party notices. |
| **Hosted platform** | Dashboard/managed scanning/AI triage | ToS, DPA, uploaded data, entitlements, pricing metrics. |
| **Integrations** | GitHub Actions, GitLab templates, IDE plugins | Action version, token scopes, separate terms, API rights. |
| **Support/services** | Vendor support, incident SLAs, onboarding | Contract, response times, environment/coverage limits. |

**A source repository's license does not automatically cover every artifact downloaded by a pipeline.** In particular, an OSS core tool may pair with rules, add-ons, dashboards, or commercial support under different terms.

## 4. Reading licenses by intended use case

Describe **what you plan to do**, not just your company name:

1. **Internal use:** running the tool on your organization's own source code.
2. **Closed-source analysis:** scanning private repositories.
3. **Modifying engines/rules:** maintaining forks, custom rules, or patches.
4. **Redistribution:** embedding binaries/rules/scanners inside products, appliances, or images shipped to clients.
5. **Client services:** a consultancy running scans or delivering scan results for external organizations.
6. **SaaS scanner:** offering an app where clients upload source and your backend scans it.
7. **Hosted analysis:** uploading source/snippets/metadata to a vendor for execution or triage.
8. **Contributing rules:** submitting custom rules to a registry under contributor agreements and licensing terms.

### 4.1. Minimum legal matrix

| Question | Required proof |
|---|---|
| Permitted for internal use on closed source? | License/ToS matching the exact edition and use case. |
| Subscription required for private repositories? | Docs, contracts, and organization entitlement status. |
| Permitted to modify and redistribute the engine? | License clauses, copyrights, and distribution obligations. |
| Permitted to copy/share rule packs with clients? | **Rule license**, not just the engine's. |
| Any service-bureau/SaaS/competitor restrictions? | Purpose-limitation clauses. |
| Do differing library/add-on licenses add obligations? | SBOM, `LICENSE`, `NOTICE`, third-party notices. |
| How is data stored and used? | Data processing terms, privacy, retention, regions, and contracts. |
| Do terms vary by release/contract? | Effective date, URL/version, and re-review schedule. |

**Archive links/snapshots of legal texts with review dates**, without pasting full licenses into every ticket. Where an enterprise contract differs from public web pages, **the signed contract** governs your organization.

## 5. Semgrep: separating Community engine, rules, and AppSec Platform

Semgrep clearly illustrates multi-layer licensing due diligence.

### 5.1. Semgrep Community Edition engine

Per the official Community Edition page and repository, the **Semgrep Community Edition (CE) engine is open source under LGPL-2.1**. This governs the **engine**; LGPL carries specific obligations when using, modifying, or redistributing depending on context. Do not infer from “LGPL-2.1” that every rule, managed service, and commercial component shares that same license.

Sources: [Semgrep Community Edition](https://semgrep.dev/products/community-edition/) and [repository semgrep/semgrep](https://github.com/semgrep/semgrep).

### 5.2. Semgrep-maintained Community rules

Official rules in the `semgrep-rules` repository are provided under the **Semgrep Rules License v1.0**, not automatically under the engine's LGPL. The published license allows **internal business use**, while restricting **redistributing rules or offering them to others as a service**. Before bundling vendor rules into a commercial scanner product, hosted scanning service, or distributed image, review the applicable agreement.

Sources: [Semgrep Rules License v1.0](https://semgrep.dev/legal/rules-license/) and [repository semgrep-rules](https://github.com/semgrep/semgrep-rules).

### 5.3. Semgrep AppSec Platform and Free/Teams/Enterprise tiers

Semgrep offers **service plans/entitlements** with varying finding management, deep-analysis engines/rules, and usage caps. Note: a **hosted Free Edition** may include certain Pro capabilities within tier limits; it is **not identical** to running the standalone CE engine locally. Cross-file/interprocedural analysis, supply-chain, secrets, dashboards, RBAC, APIs, SSO, and vendor support must be checked against the **current tier feature matrix**, as inclusions and quotas evolve.

Sources: [Semgrep Pricing & Plans](https://semgrep.dev/pricing/) and [Semgrep Pro Engine](https://semgrep.dev/products/pro-engine/).

### 5.4. Component distinction table for procurement records

| Component | Initial due-diligence finding | Follow-up evidence |
|---|---|---|
| CE engine | LGPL-2.1 per official repository. | Version, source/license notice, usage/distribution scenario. |
| Semgrep-maintained rules | Semgrep Rules License v1.0, distinct terms. | Ruleset ID, origin, any copying/redistribution/service? |
| Organization-authored custom rules | Rights governed by author/internal employment terms. | Repository license, provenance, rule dependencies. |
| Managed Platform | Governed by ToS/subscription. | Tier, quotas, uploaded data, features, and contract. |
| Pro Engine / Pro rules | Dependent on current entitlement/plan. | PoC using exact account, languages, CLI mode, and project. |
| Additional Cloud/SCA/Secrets features | Cannot be inferred from CE CLI presence. | Edition, repo cap, contributors, API, and scan mode. |

### 5.5. Wrong vs. accurate statements

Wrong: “Semgrep is LGPL, so our company can bundle every registry rule into a SaaS we sell to clients.”

More accurate: “The CE engine is LGPL-2.1; vendor-maintained rules carry separate terms; SaaS/client-facing use requires legal review and potentially a separate agreement. Actual features must be verified on the purchased plan.”

## 6. CodeQL: MIT-licensed queries do not make the CLI/engine MIT

### 6.1. Two artifacts with different licenses

The [github/codeql](https://github.com/github/codeql) repository holds **queries and libraries**, published under the **MIT License**. However, the **CodeQL CLI and engine** are distributed/governed under **separate terms**. Never inspect `github/codeql`'s `LICENSE` file and conclude you may run the `codeql` binary for unrestricted commercial purposes.

GitHub Docs on [CodeQL CLI](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-cli) detail eligibility by repository type and product/licensing. Official documentation distinguishes use on **public repositories** from use on **private repositories owned by organizations holding GitHub Code Security entitlements** under current terms. Running the CLI on closed-source code in other scenarios requires checking applicable terms/contracts; never assume a free license applies automatically.

### 6.2. Questions for procurement

- Is the project public or private? Hosted on GitHub, Azure DevOps, on-prem, or elsewhere?
- Does the organization hold a GitHub Code Security license/SKU or custom terms?
- Does the CLI run locally, in internal CI, in SaaS, or inside a customer-distributed product?
- Are findings uploaded to GitHub code scanning, and is that entitlement included?
- How many repositories/active committers/billing meters exist under the current contract?
- Are there language, repository size, or governance limits tied to the SKU?
- Must CodeQL scan non-GitHub products or client-owned repositories?
- What are the exact current CLI/bundle terms and version, and did they change upon renewal?

**Never rely on an outdated pricing sheet as proof of current entitlements.** Check inside the authenticated organization or obtain a vendor quote at decision time.

### 6.3. Technical verification commands are not license checks

```bash
# Run after installing the CodeQL CLI bundle in an authorized environment.
codeql version
codeql resolve languages
codeql resolve packs

# The command below only displays help; it does not run a scan.
codeql database create --help
```

A command that executes cleanly **does not prove organizational entitlement for a specific use case**. Conversely, holding a valid contract does not guarantee the CLI supports your CI image, libc/OS, or target language.

### 6.4. Environment configuration differs from query capability

A CodeQL query may exist and the engine may run, yet building a **proper database** for Java/Spring, Kotlin, or TypeScript depends on build commands, compilers, dependency extraction, generated code, and language modes. Test against real repositories and verify **covered source roots**, rather than checking only whether SARIF shows a few findings.

Additional reference: [Setting up the CodeQL CLI](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/set-up-codeql-cli).

## 7. OWASP ZAP: Apache-2.0 core and add-on lifecycles

### 7.1. ZAP core license

ZAP core is released under the **Apache License 2.0**. When repackaging or redistributing, review license/`NOTICE` obligations and bundled third-party libraries rather than relying solely on “free.”

Sources: [zaproxy/zaproxy](https://github.com/zaproxy/zaproxy) and [ZAP Legal Notice](https://github.com/zaproxy/zaproxy/blob/main/LEGALNOTICE.md).

### 7.2. Do not assume all add-ons share the same status or license

The [ZAP Marketplace](https://www.zaproxy.org/addons/) lists add-ons by **ID, version, release status, author, and update date**. Add-ons come from the core team or community contributors; active scanning, API import, browser automation, authentication, and reporting depend on the exact add-ons installed in your image/job. **Review each add-on's license and dependencies separately** when packaging or deploying.

A screenshot of the latest ZAP Desktop **does not prove** your CI container image carries the same add-ons or release statuses.

### 7.3. Add-on maturity levels

| Status / source | Questions to ask |
|---|---|
| **Release** | Actively maintained, regression-tested, compatible with core version? |
| **Beta** | Which features are unstable; could output/schema or auth flows change? |
| **Alpha** | Suitable for release-blocking gates or strictly pilots? |
| **Community add-on** | Who maintains it; what are its license, issue responsiveness, and update cadence? |
| **Add-on bundled in CI image** | Are exact IDs/versions pinned and audited after image updates? |
| **Add-on downloaded at job runtime** | What are the source, signature/checksum, rate limits, and unexpected changes? |

Never describe “ZAP supports OpenAPI import/GraphQL/gRPC/authentication” as uniform across all distributions and versions. Build a **test matrix with plugin IDs and real operations**.

### 7.4. Zero ZAP license fee does not mean zero cost

Apache-2.0 ZAP core avoids typical core license fees, yet still incurs:

- Runner compute, memory, proxies, and browser drivers.
- Add-on updates, image provenance, and dependency upkeep.
- Building authentication contexts, test accounts, and session renewal.
- Staging/fixture environments, sandboxes, and rate-limit safeguards.
- Triaging HTTP messages, false positives, scanner timeouts, and verifications.
- Securing HAR/ZAP sessions/reports holding cookies and sensitive data.
- Investigating and fixing regressions triggered by active scans or unstable envs.

A \$0-license tool can still demand a substantial engineering budget to **run authenticated, high-value scans**.

## 8. Initial comparison table: do not turn into absolute claims

| Criterion | Semgrep CE / Platform | CodeQL CLI / GitHub Code Security | ZAP core + add-ons |
|---|---|---|---|
| **Primary test type** | SAST on source; Platform adds features per tier. | SAST analyzing code/databases and queries. | DAST observing and sending HTTP to running apps. |
| **Inputs** | Source + rules + config. | Source/build database + query packs. | Target/HTTP/OpenAPI/context/auth/test fixtures. |
| **Licensing** | CE engine LGPL-2.1; vendor rules separate license; Platform separate terms. | Query repo MIT; CLI/engine separate terms. | Core Apache-2.0; add-ons/third-party need review. |
| **“Free” scope** | CE differs from hosted Free Edition/Pro entitlements. | Public vs. private repo use depends on CodeQL terms/plans. | OSS core is free, yet infra and ops labor are not. |
| **Version-sensitive features** | Languages, rules, cross-file, taint, platform integrations. | CLI bundle, extractors, query packs, language modes, upload. | Core, add-on versions/statuses, browser/automation/auth. |
| **Strengths to test** | Fast PR feedback, custom rules, policy-as-code. | Query/model-driven dataflow/code context, security analysis. | Runtime, HTTP headers, auth state, deployment behavior. |
| **Blind spots** | Runtime config, routes/WAF, auth workflows. | Runtime reachability, gateways, sessions, browser state. | Unreachable code branches, hard-to-observe source-to-sink. |
| **Major cost drivers** | Tiers/contributors, CI, rule upkeep, FP triage. | Entitlements, DB builds, CI compute, triage, uploads. | Scanner resources, test envs, auth automation, traffic/triage. |

**This is an orientation table**, not a substitute for feature acceptance tests. An effective choice is usually **complementary SAST + DAST**, never forcing a single tool exclusively.

## 9. Versioned feature matrix: recording to separate “named” from “usable”

A feature counts as **`AVAILABLE_AND_VERIFIED`** only when every condition holds:

```text
License/permitted use
  ∧ Entitlement/plan enabled
  ∧ Tool/CLI version compatible
  ∧ Rules/add-on/query pack present
  ∧ OS/runtime/language supported
  ∧ Configuration + credentials correct
  ∧ Test case observed expected behavior
```

If any factor is missing, record an explicit status: `LICENSE_UNVERIFIED`, `PLAN_NOT_ENABLED`, `VERSION_UNSUPPORTED`, `MISSING_ADDON`, `CONFIG_NOT_READY`, `NOT_TESTED`, or `VERIFIED`.

### 9.1. Sample feature matrix

| Feature | Tool/edition | Exact version | Dependency | Plan/license | Test | Result |
|---|---|---|---|---|---|---|
| Java SQLi pattern | Semgrep CE | `semgrep --version` | Pinned ruleset | CE + valid rule license | Vulnerable/safe fixture | Not run |
| Cross-file taint | Semgrep Pro per tier | Version/tenant | Pro engine + rules | Confirmed entitlement | Source and sink in separate files | Not run |
| Java dataflow | CodeQL CLI | `codeql version` | Java extractor + query pack | Authorized use case | Database + query test | Not run |
| SARIF upload | CodeQL/GitHub | CLI/Action SHA | Repo permissions/API | Plan + token permissions | Test SARIF upload | Not run |
| API import | ZAP | Core + add-on IDs | OpenAPI definition | Add-on/license review | Import 6 endpoints | Not run |
| Authenticated crawl | ZAP | Core + auth add-ons | BFF/session test users | Approved staging only | JSON matches principal | Not run |
| Active scan | ZAP | Release scanner rules | Scope/limits/cleanup | Written authorization | Safe staging fixtures | Not run |

**Never mark `VERIFIED` from a brochure.** The result column must cite a PoC job ID or report.

## 10. Version lifecycle: at least six things to pin

A pipeline involves far more than a single `version` field.

1. **CLI/runtime version:** Semgrep CLI, CodeQL CLI bundle, ZAP core.
2. **Rule/query version:** Semgrep ruleset commit, CodeQL query pack version.
3. **Extension/add-on version:** ZAP OpenAPI/active-rule/auth add-ons.
4. **Image/toolchain:** container image digest, JDK/Node/OS/libc, browser/driver.
5. **App-under-test build:** commit/image digest of the staging API.
6. **CI integration version:** GitHub Action SHA, GitLab template/tag, reporter schema, upload API.

### 10.1. Reproducible evaluation record

```yaml
# PoC recording template, NOT official vendor config.
evaluation:
  id: TOOL-EVAL-006
  date_utc: "2026-12-07"
  repository: "orders-demo"
  app_build: "orders-demo-17"
  scanner:
    name: "semgrep"
    edition: "community"
    cli_version: "<capture-from-run>"
    rules_source: "<repository-and-commit>"
    rules_license_review: "pending"
  ci:
    os_image_digest: "<sha256-approved>"
    runner_profile: "security-sandbox"
    upload_permissions: "read-only unless specifically required"
  result:
    completion: "NOT_RUN"
    license: "PENDING_REVIEW"
    features: "NOT_TESTED"
```

### 10.2. Upgrades need more than “does it boot” tests

When updating scanners/rules/add-ons:

- Diff added/removed rules, severity mappings, output schemas, and new fingerprints.
- Check parser/language/extractor changes and counts of scanned files/rules.
- Run a corpus of **known positives + known negatives** to catch drift.
- Verify SARIF/JSON compatibility with dashboards.
- Re-evaluate licenses/terms if components or sources changed.
- Ensure CI image versions match the PoC environment.
- Prepare rollback steps in case false positives spike or auth scans break.

Never auto-pull “latest” for all add-ons right before a critical gate without controlled updates and smoke tests.

## 11. Semgrep PoC: checking engine, rules, and true coverage

### 11.1. Illustrative check commands

```bash
# Run in a PoC environment with Semgrep installed and authorized access.
semgrep --version

# Team-controlled rules with reviewed license/provenance.
semgrep scan --config ./rules/security.yml --json \
  --output semgrep-eval.json ./src
```

Note `./rules/security.yml` is an **illustrative path only**; this lesson creates no rule files. Flags and setup vary by CLI version; verify `semgrep scan --help` for your pinned release.

### 11.2. Required feature test set

| Case | Target | Expected | Misinterpretation to avoid |
|---|---|---|---|
| S01 | SQL concatenation in Java controller | Rule matches appropriate pattern/source. | “No alert” even though file was excluded. |
| S02 | Parameterized query | No corresponding alert per rule. | Assuming zero alerts means zero injection anywhere. |
| S03 | Logger writing token | Finds source secret leak per provided rule. | Assuming engine knows runtime tokens automatically. |
| S04 | Source in one file, sink in service | Tests true cross-file capability per engine/tier. | Running local CE yet scoring from Pro brochures. |
| S05 | Generated/vendor sources | Scan scope excludes sensibly with explicit coverage. | Accidentally excluding application source. |
| S06 | Parser error/unsupported syntax | Job reports partial scan, not 0 findings. | Suppressing tool errors with shell exit code 0. |

### 11.3. Metrics to capture

- Time-to-first-result on PRs, p50/p95 duration.
- Files/directories analyzed, skipped files, and parser errors.
- Precision/recall **on a labeled corpus**, never inferred from raw alert totals.
- False positives vs. valid findings and triage duration.
- Custom rule authoring effort and version-upgrade upkeep.
- Incremental findings added by Pro rules/engine over CE baseline **within identical test scope**.

## 12. CodeQL PoC: checking bundle, database, and query packs

### 12.1. Minimum steps

1. Confirm CLI license eligibility for the organization's use case.
2. Pin a **CodeQL bundle** matching an appropriate release, including CLI and compatible queries/libraries.
3. Record `codeql version`; inspect `codeql resolve languages` and `codeql resolve packs`.
4. Build a database from a sample repository using the appropriate build mode.
5. Capture command/build logs, extracted source counts, and warnings.
6. Run the exact security query suite; export SARIF.
7. If needed, test SARIF upload with least-privilege CI rights and verified entitlements.
8. Verify custom query/pack dependencies and language coverage.
9. Run on the same positive/negative corpus used when comparing other SAST tools.
10. Measure resource consumption: CPU, RAM, disk, duration, and caches.

### 12.2. Data never to ignore

A CodeQL database that builds cleanly yet **omits target code paths** or suffers build/partial extraction errors cannot pass as a clean scan. A valid SARIF file rejected on upload is a **`REPORTING_ERROR`**, separate from analysis success.

### 12.3. OS and build compatibility

Official documentation at the time of verification notes CodeQL CLI incompatibility with certain **non-glibc** Linux distributions such as Alpine/musl. Never choose container images solely by smallest size and assume every scanner runs identically. Verify **OS/libc/JDK/Node/build tools**, especially when database creation executes build scripts inside isolated runners.

## 13. ZAP PoC: core, add-ons, and authentication state

### 13.1. Mandatory add-on snapshot

Use ZAP Marketplace/docs and the actual installed-addons inventory to record:

```yaml
# Illustrative inventory, not ZAP's native format.
zap:
  core_version: "<from-container>"
  image_digest: "<approved-sha256>"
  addons:
    - id: "openapi"
      version: "<installed-version>"
      status: "<release-beta-alpha-per-marketplace>"
      license_review: "<approved-pending>"
    - id: "ascanrules"
      version: "<installed-version>"
      status: "<verified-status>"
      license_review: "<approved-pending>"
  browser_driver: "<if-used>"
  authentication_context: "<test-context-id>"
```

IDs/versions illustrate the inventory process and **do not assert** their presence or status in your specific ZAP build.

### 13.2. Testing through a safe flow

| Step | Action | Evidence |
|---|---|---|
| 1 | Import approved staging OpenAPI. | Accurate operation counts and method/route templates. |
| 2 | Call public API with fixture. | Real JSON API response, not SPA/login fallback. |
| 3 | Log in as test user A. | Valid session/token, JSON matches principal A. |
| 4 | Call `GET` object A. | 200 with own fixture, backend reached. |
| 5 | Call `GET` object A as user B. | Denied per policy; no owner-A data leaked. |
| 6 | Passive scan observed traffic. | Alerts with HTTP messages/contexts. |
| 7 | Active scan **only if approved**. | Scope, rate limits, timeouts, cleanup. |
| 8 | Export redacted report. | Rule/add-on versions, coverage, skipped paths. |

If Step 3 fails and every operation returns `401`, no protected API coverage exists; status must be **`AUTH_NOT_READY` / `NOT_COVERED`**, regardless of a favorable ZAP exit code.

### 13.3. Browser automation cost considerations

OIDC, SPA, MFA, WebSocket, and browser-crawling flows add browser driver, CPU/RAM, session handling, and artifact redaction overhead. These are often major **engineering cost** drivers absent from license sticker prices.

## 14. Feature claims must pass observational testing

Website bullets like “supports Java,” “supports API scanning,” or “supports CI/CD” are not enough. Ask:

- **Which version?** Which core, add-on, query pack, and SaaS tier?
- **What depth?** Syntax parsing, semantic analysis, dataflow, cross-file, source-sink, autofix, or pattern only?
- **Default or optional?** Requires a license token, registry login, feature flag, or extra plugin?
- **How mature?** Stable/release, beta, alpha, deprecated?
- **What usage caps?** Scan cap, repo cap, seats/contributors, API rates, compute, or data retention?
- **Which deployments?** SaaS, self-hosted, air-gapped/on-prem, public/private repos?
- **Which data permitted?** Source, secrets, customer data, or synthetic only?
- **What proof?** Test case/job ID, CLI flags, exact config, and observed vs. expected output?

### 14.1. Sample feature acceptance criteria

```text
Feature: Authenticated DAST on JSON Orders API
Tool: ZAP core + pinned addons
Environment: staging
Inputs: test user A/B and 2 cross-tenant fixture orders
Must:
  - login A succeeds
  - GET A as A returns owner A's JSON
  - GET A as B leaks no A data
  - scanner reports session expiry
  - targets stay strictly on allowlist
  - report contains redacted request evidence
Must not:
  - send credentials to out-of-scope production/IdP hosts
  - treat 401/302 login redirects as PASS authorization tests
Evidence: run ID, build ID, add-on inventory, auth context
```

Mark a feature **passed** only when key assertions run on the actual build/config, never from demo screenshots.

## 15. Setting “hard gates” before scoring tools

Never let a weighted score legitimize a choice that **violates licenses or data policies**. Set mandatory gates:

1. **Legal:** intended use case is permitted across engine/rules/CLI/add-ons.
2. **Data governance:** source/PII/secrets handled compliantly; storage locations approved.
3. **Security:** scanner/runner requires no cloud admin rights or production credentials.
4. **Compatibility:** supports languages/frameworks/OS with reproducible build/scan paths.
5. **Evidence:** exports findings and scan health/coverage for triage.
6. **Scope safety:** for DAST, written authorization plus target/side-effect limits.
7. **Lifecycle:** clear path for upgrades, patches, support, or internal maintenance.
8. **Contract:** stays within quotas and distribution obligations of the business model.

Failing any hard gate yields **`NOT_APPROVED_FOR_THIS_USE_CASE`**, regardless of low price or GitHub star counts.

## 16. After hard gates, apply a weighted matrix

For example, an organization might apply internal weights (summing to 100%):

| Criterion | Hypothetical weight | How measured |
|---|---:|---|
| Valuable detection scope | 25% | Known positive/negative corpus, scope, critical flaw classes. |
| Reliability/operability | 20% | Scan health, p95 runtime, auth stability, retries. |
| CI/CD integration and reporting | 15% | SARIF/JSON, PR feedback, dashboards, permissions. |
| Triage and remediation effort | 15% | Hours per true positive, FP rate, evidence, dev feedback. |
| Three-year TCO | 15% | Licenses + infra + labor + support + migration. |
| Support, maintenance, vendor risk | 10% | Advisory cadence, SLAs, training, and exit plan. |

**Score 1–5 only after PoC runs normalized to the same workload.** Weighted totals facilitate stakeholder alignment—they are neither legal proof nor a guarantee of the single best tool.

### 16.1. Formula

\[
\text{WeightedScore}=\sum_i w_i\cdot s_i
\]

with weights \(w_i\) summing to \(1\) and scores \(s_i\) from \(1\) to \(5\). If any hard gate fails, reject the option or resolve the condition **before** comparing `WeightedScore`.

## 17. Do not treat “more detections” as inherently better

A rule pack generating 300 alerts where 250 are false positives drives up costs and causes developers to ignore real bugs. Compare using:

- **Verified true positives** across the corpus and reviews.
- **False positives / hours-to-triage** on the exact same test set.
- **Known false negatives** on vulnerable fixtures.
- **Scope coverage:** files/paths/operations/roles actually tested.
- **Duplicate findings** across tools; one root cause must not be counted thrice.
- **Remediation clarity:** traces, requests/responses, source-sink paths, and fix guidance.
- **Pipeline availability:** job completion rates and error handling.
- **Time-to-feedback:** 5-minute PR checks vs. 60-minute nightly runs impact workflows differently.

### 17.1. Fair statistics example

```text
Corpus: 40 known issues + 40 known-safe cases.
Tool A: 32 valid detections, 8 misses, 18 false positives.
Tool B: 28 valid detections, 12 misses, 5 false positives.

Do not decide from 50 vs 33 alerts alone.
Inspect issue types, severity, coverage, review time, and impact.
```

**Precision/recall cannot be computed accurately** if known-safe/known-vulnerable cases cover only narrow patterns, or if the scanner lacked authentication. Report rates strictly **on the known corpus** and state sample limitations.

## 18. Designing a 2–4 week PoC with clear acceptance criteria

The PoC goal is not “we got all three tools installed,” but deciding **usage scope, costs, risks, and replaceability**.

### 18.1. Preparation

- 2–3 representative repositories: Java/Spring, TypeScript, and a worker or legacy component.
- 10–20 synthetic test cases spanning in-scope flaw classes, with positive/negative controls.
- A dedicated staging environment with two accounts and fixture objects with known ownership.
- A CI config separating PR SAST from trusted staging DAST.
- Commit/PR volumes and concurrency mirroring real workloads.
- Licenses/ToS/entitlements reviewed by legal/procurement.
- TCO formula and engineering-hour measurement agreed upfront.
- Stop/rollback plan if scanners overload systems or corrupt test state.

### 18.2. Trial workflow

```mermaid
flowchart TD
    A["Define use cases + hard gates"] --> B["License/plan review"]
    B --> C["Pin versions + corpus"]
    C --> D["Run Semgrep/CodeQL on same source"]
    C --> E["Run ZAP on staging with fixtures/auth"]
    D --> F["Normalize findings + coverage"]
    E --> F
    F --> G["Measure compute, triage, maintenance"]
    G --> H["TCO + risk + scorecard"]
    H --> I{"Passed hard gates and acceptance?"}
    I -- "Yes" --> J["Approve usage scope"]
    I -- "No" --> K["Adjust scope/tier or pick another solution"]
```

### 18.3. One number cannot cover both SAST and DAST

SAST inspects **code** while DAST tests **deployed applications**; they complement one another without sharing a denominator. Never compare “Semgrep found 20 issues, ZAP found 10” to crown a winner. Compare within **each tool's mission**, then evaluate the combined value.

## 19. Operational investment outweighs license sticker price

Common cost items:

| Category | Cost components |
|---|---|
| **License/subscription** | Seats, contributors, repos, scan units, services, modules, support. |
| **CI compute** | Runner minutes, CPU/RAM, queue wait times, cache rebuilds. |
| **Storage/artifacts** | SARIF/JSON, HTML reports, CodeQL databases, traces, retention. |
| **Staging infrastructure** | API servers, DBs, test accounts, secrets, sandbox dependencies. |
| **Network/egress** | Proxies, traffic, egress gateways, browser downloads, private connectivity. |
| **Triage** | TP/FP reviews, justified suppressions, retests, owner reporting. |
| **Rule/query maintenance** | Custom rules, version migrations, language support, regression corpora. |
| **Security engineering** | Token refresh, ZAP contexts, auth smoke tests, BOLA fixtures. |
| **Platform engineering** | Runner hardening, IAM, OIDC federation, secret rotation, auditing. |
| **Support** | Vendor SLAs, internal on-call, compliance/legal/procurement. |
| **Onboarding** | Training, docs, CI templates, developer education. |
| **Incidents/regressions** | Coverage loss on updates, FP spikes, downtime, and rollbacks. |
| **Exit/switching cost** | Migrating rules, history, dashboards, fingerprints, API integrations. |

Costs may be **fixed**, **per-developer/repo**, **usage-based**, or **event-driven**. Avoid double-counting compute if a subscription already bundles hosted runners.

## 20. Auditable TCO formula

For a single month:

\[
TCO_{month}=L+C+S+E+T+M+O+R
\]

Where:

- \(L\): licenses, SaaS subscriptions, paid support.
- \(C\): runner compute, analysis caches/builds/storage.
- \(S\): staging infra, browsers/DBs/test fixture services.
- \(E\): egress/network/artifact retention.
- \(T\): triage, false positives, verifying true positives.
- \(M\): maintaining rules/queries/scan configs and version upgrades.
- \(O\): onboarding/operations/observability/secret management.
- \(R\): contingency/incident or regression cost estimated per policy.

Over \(N\) months with one-time setup \(I\):

\[
TCO_N=I+\sum_{m=1}^{N}TCO_m
\]

Keep **currency, loaded labor rates, taxes, exchange rates, discounts**, and time units consistent. In technical-only estimates, mark unquoted items **`PENDING`** rather than assuming \$0.

## 21. Illustrative one-month calculation: not a vendor quote

Assume **all figures in this table are synthetic**, using USD for calculation practice:

| Line item | Assumption | Monthly cost |
|---|---|---:|
| Semgrep CI compute | 400 runs × 5 min × \$0.04/min | \$80.00 |
| CodeQL CI compute | 120 runs × 16 min × \$0.04/min | \$76.80 |
| ZAP isolated runner | 30 runs × 40 min × \$0.05/min | \$60.00 |
| Illustrative tool/tier license | Hypothetical combined subscription | \$350.00 |
| Finding triage | 40 findings × 25 min × \$30/hr | \$500.00 |
| Rules/auth/proxy maintenance | 16 hours × \$40/hr | \$640.00 |
| Test infra and observability | Hypothetical fixed cost | \$150.00 |
| Reports and storage | Hypothetical fixed cost | \$45.00 |
| **Hypothetical total** | Excludes setup/tax/contingency | **\$1,901.80** |

### 21.1. Arithmetic check

```text
Semgrep: 400 * 5 * 0.04 = 80.00
CodeQL: 120 * 16 * 0.04 = 76.80
ZAP:      30 * 40 * 0.05 = 60.00
Triage:   40 * (25/60) * 30 = 500.00
Maint.:   16 * 40 = 640.00
Fixed:    350 + 150 + 45 = 545.00

Monthly total = 80 + 76.8 + 60 + 500 + 640 + 545
              = $1,901.80
Annual run rate (12 months) = $22,821.60
```

**This exercise assumes per-minute runner billing without free tiers/quotas/commitments**, whereas real CI/SaaS policies may bundle usage or differ in pricing. The \$350 line is an **educational assumption** and does not represent actual prices of Semgrep, GitHub Code Security, or ZAP.

### 21.2. What does the cost breakdown reveal?

Total compute is just **\$216.80/month**, while triage and maintenance total **\$1,140/month**. A tool cutting false positives and maintenance hours can pay for itself over shaving a few runner minutes—provided those savings are **proven in a PoC**.

## 22. Three-year and sensitivity analysis

Assume:

- One-time setup cost \(I=\$2{,}500\).
- Constant monthly operating cost of \(\$1{,}901.80\).
- Excluding taxes, inflation, headcount growth, discounts, or exit costs.

\[
TCO_{36}=2{,}500+36\times1{,}901.80=\$70{,}964.80
\]

### 22.1. When scan volume rises 50%

If all compute costs rise 50% while labor and licenses remain fixed:

- Old compute: \$216.80.
- New compute: \$325.20.
- Increase: \$108.40/month.
- New monthly total: **\$2,010.20**.

If findings requiring triage simultaneously rise from 40 to 60, at 25 minutes each and \$30/hour:

- New triage: \(60\times25/60\times30=\$750\).
- Triage increase: **\$250/month**.
- New total: **\$2,260.20/month**.

**This is strictly a linear model**; caching, p95 runtimes, parallelism, pricing tiers, quotas, and false-positive rates can create non-linear scaling.

### 22.2. When a paid feature reduces triage hours

Suppose adding a plan at a **hypothetical price** of \$300/month saves 15 hours of triage/maintenance at \$40/hour loaded cost:

```text
Added subscription = +$300 / month
Saved labor        = -15 * $40 = -$600 / month
Net change         = -$300 / month
```

This math **alone is insufficient to approve a purchase**: verify the 15 saved hours are real, confirm the team can reallocate that time, check whether data moves to SaaS, and factor in onboarding/integration costs.

## 23. Cost of false positives and duplicate findings

### 23.1. Breaking down review hours

```text
Total triage hours =
  intake / normalization
+ reproduce / read evidence
+ code or HTTP verification
+ developer discussion
+ FP documentation / suppress lifecycle
+ regression / retest
```

A false positive costs more than one click to dismiss. If it recurs on every PR or turns quality gates red, the cost spreads to developer wait time, on-call interruptions, and policy churn.

### 23.2. Do not count one bug three times

If Semgrep, CodeQL, and ZAP all flag a BOLA flaw caused by a repository lookup missing owner binding:

- Keep **all three pieces of evidence** (source path, dataflow, runtime response).
- Group by **root cause and affected operation**.
- Fix cost is usually paid once, though triage/correlation spans multiple inputs.
- Never treat “3 findings” as three independent vulnerabilities when sharing a root cause.
- Cross-tool fingerprinting helps, provided reviews prevent merging distinct issues.

### 23.3. Comparing FP rates with the right denominator

Across a reviewed set:

\[
FP\ Rate=\frac{FP\ findings}{TP\ findings+FP\ findings}
\]

Never include `UNREVIEWED` or `NOT_COVERED` in the denominator as if verified. If measuring **false discovery rate** on a reviewed sample, state the exact name and formula; never claim that ratio holds uniformly across every language and asset.

## 24. DAST carries extra scope and session costs

For ZAP and API tests, much of the budget lies in **business sequences**, not raw RPS:

- Provisioning test users/tenants/orders and cleaning fixtures.
- Building authentication contexts and detecting expired sessions.
- Isolating A/B browser cookie jars for BOLA tests.
- Mocking authorized payment/email/SSO/third-party services.
- Handling tokens/refresh/redirects through a BFF.
- Correlating requests/responses with gateway/WAF/service logs.
- Enforcing active scan caps, concurrency, and kill switches.
- Securing HAR/traces and redacting tokens/PII.
- Verifying async jobs/queues/side effects.
- Retesting after fixes and after scanner/add-on updates.

A DAST tool may ship dozens of rules yet **fail to model auth and workflows**, yielding low effective coverage. Conversely, a lean API test suite with solid positive/negative assertions can deliver high value.

## 25. SAST has different costs: builds, extractors, and rule maintenance

| Task | Semgrep/CodeQL considerations |
|---|---|
| **Source roots** | Could main source, generated files, or vendor code be mis-excluded? |
| **Build** | Does CodeQL DB creation require exact dependencies/JDK/Node/compilers? |
| **Custom rules** | Who writes, reviews, FP-checks, and updates them across framework upgrades? |
| **Rule upgrades** | Introduce new findings, changed IDs, and stale suppressions. |
| **Language coverage** | Syntax parsing only, or semantic/taint/cross-file support? |
| **Caching** | Cuts CI p95 yet may affect reproducibility? |
| **PR gating** | Need fast-fail diff scans vs. scheduled full scans? |
| **Security policies** | How are exceptions/waivers managed with TTLs and approvals? |
| **License compliance** | Are custom/third-party rules licensed for internal use or sharing? |
| **Source privacy** | Local analysis or snippets/metadata sent to a managed platform? |

An organization might run **fast Semgrep on PRs**, **deep CodeQL on nightly/main**, and **ZAP on staging** to balance coverage and feedback speed. That is an example strategy, not a universal default for every project.

## 26. SaaS, self-hosted, managed, and air-gapped: accurate cost comparisons

| Model | Potential advantages | Risks/costs to weigh |
|---|---|---|
| **CLI self-managed** | Data mostly stays inside org infra; runner control. | Self-managing upgrades, support, compute, rule updates, and dashboards. |
| **Hosted SaaS platform** | Dashboards, triage/collaboration, managed CI, plan-based support. | Entitlements, source/metadata transfer, DPA, region, exit path, recurring fees. |
| **Hybrid** | Local source scanning, metadata/reports sent to portal or managed jobs. | Dataflows require classification; snippets/secrets can appear in reports. |
| **Dedicated managed** | Stronger contractual environment controls. | Provisioning, operational/commitment fees, integration limits. |
| **Air-gapped/on-prem** | Fits network-isolated infra when vendor supports it. | Offline update bundles, license activation, package provenance, support, patch cadence. |

**Never assume “local CLI” equals zero network calls.** Rule fetches, telemetry, update checks, license checks, or finding uploads may make outbound calls depending on flags. During the PoC, inspect **outbound traffic**, settings, and actual payloads transmitted.

### 26.1. Data governance checklist

- Does source contain PII/secrets or sensitive intellectual property?
- Does the vendor retain snippets, prompts, embeddings, training/AI data, or usage telemetry?
- Are the DPA, data residency, retention, deletion, and subprocessor list acceptable?
- Do dashboard viewers have proper RBAC/SSO/auditing?
- Are encryption in transit/at rest, tenant isolation, and incident notifications enforced?
- Is data export/deletion feasible upon contract termination?
- Do downloaded reports redact tokens, cookies, and response bodies?
- If rules/queries are uploaded to the service, what reuse rights does the vendor claim?

## 27. SLAs, support, and incident costs

A strong detector that breaks right before a release with nobody available to help creates heavy cost. When assessing support:

1. What are the committed response and resolution times? Separate `response SLA` from `resolution target`.
2. Does support cover core scanners, rules, add-ons, and custom integrations?
3. Are security patches and disclosure processes clearly defined?
4. Is support offered for your exact platform OS, language versions, and self-hosted setup?
5. Who assists with upgrades from older releases, breaking changes, or corrupted DBs?
6. Can community issue trackers substitute for a paid SLA on this workload?
7. Does the internal team have skills to fix rules, scanner builds, or auth contexts?
8. What level of downtime or failed-pipeline duration is acceptable?
9. What is the fallback when a vendor SaaS is unreachable?
10. When tools hit end-of-support or licenses change, what are the exit plan and replacement timeline?

Never treat “open source with lots of stars” as an SLA. Conversely, test paid support **escalation workflows** during the PoC too.

## 28. Operating license compliance as a dedicated gate

A license/compliance workflow clarifies governance:

```mermaid
flowchart TD
    A["Tool inventory / versions / components"] --> B["Collect LICENSE + terms + addon licenses"]
    B --> C["Map use case: internal/private/SaaS/redistribution"]
    C --> D{"Legal and procurement approved?"}
    D -- "No" --> E["HOLD use-case, negotiate or replace component"]
    D -- "Yes" --> F["Entitlement and quotas verified"]
    F --> G["Feature/OS/CI PoC"]
    G --> H{"Operational acceptance passed?"}
    H -- "No" --> I["Fix integration / select alternate"]
    H -- "Yes" --> J["Approve scoped rollout + TCO budget"]
```

### 28.1. Re-evaluation triggers

- Upgrading a major tool version or switching container image sources.
- Expanding from internal scanning to scanning client source / scan-as-a-service.
- Redistributing scanner binaries/rules inside another product.
- Moving from CE to hosted Free/Teams/Enterprise or vice versa.
- Changing seat/contributor/repository/scan-credit limits.
- Vendor updating Rules License, CLI terms, or DPA.
- Enabling AI assistants or transmitting source/metadata to SaaS.
- Adding community add-ons or third-party query packs.
- Changing data storage regions or deploying air-gapped.
- Updates causing major shifts in CI compute or triage workload.

## 29. Approval workflow by accountability

| Role | What they sign off on |
|---|---|
| **AppSec lead** | Threat model, detection coverage, triage model, and quality gates. |
| **Platform/DevOps** | Runner costs, image pinning, IAM, secrets, CI reliability. |
| **Tech lead** | Language/framework compatibility, developer workflow, test corpus. |
| **Legal/procurement** | Engine/rule/CLI licenses, distribution, ToS, entitlements, contracts. |
| **Privacy/compliance** | Data residency, source/PII transfers, retention, and DPA. |
| **Finance** | TCO budget/forecast, unit economics, and renewal caps. |
| **Service owner** | Fixing findings, regressions, post-rollout operations. |

A “best tool” proposal is incomplete without **an owner for rule updates and a budget for triage**.

### 29.1. Sample decision record

```yaml
# Internal decision record template, not a purchase order.
decision:
  id: DEVSECOPS-TOOL-006
  date_utc: "2026-12-07"
  service: DEVSECOPS_SAST_DAST
  use_cases:
    - "PR SAST source scanning"
    - "nightly dataflow analysis"
    - "authenticated staging DAST"
  legal:
    semgrep_ce_engine: "reviewed LGPL-2.1"
    semgrep_vendor_rules: "review terms for intended use"
    codeql_cli: "confirm entitlement for private repos"
    zap_core: "reviewed Apache-2.0"
    zap_addons: "review installed add-ons separately"
  feature_matrix: "<approved evidence link>"
  poc: "<job IDs and fixture corpus>"
  tco:
    currency: USD
    period: 36_months
    scenario: illustrative
    budget_owner: platform-finance
  constraints:
    - "No production active scanning"
    - "No raw token in reports"
    - "No tool version auto-upgrade without regression"
  review_trigger:
    - "license or plan changes"
    - "new languages or business use"
    - "monthly cost exceeds approved band"
```

Distinguish a `reviewed` text field in YAML from **formal approval by authorized signers**. Without legal sign-off, mark `PENDING` and never interpret legal terms on their behalf.

## 30. Three reference deployment models

### 30.1. Small team, few repositories, fast feedback needed

A potential setup:

- Semgrep Community Edition with license-audited custom/community rules.
- CI source scans on PRs with no application credentials.
- Passive ZAP and fixture-backed API tests on a small staging env.
- CodeQL only once license/use-case eligibility is clarified.
- Basic SARIF/JSON reports with owned manual triage.
- Budget focused on people maintaining rules, auth scripts, and fix regressions.

**Risk:** limited cross-file coverage or rich reporting workflows if using CE alone; mitigate with transparent test scopes and periodic reviews of platform/tier needs.

### 30.2. Many repositories and languages, governance required

Consider:

- Managed AppSec platform if plan/terms and data policies align.
- CodeQL for deep analysis under official entitlements.
- ZAP with add-on inventories, automated auth smoke checks, and API coverage matrices.
- Centralized triage, deduplication, TTL-bound exceptions, and ownership.
- Scheduled full scans, incremental PR checks, and risk-based release gates.
- Cost tracking per contributor/repo/API operation and triage hours.

**Risk:** billing grows with scale and integration upkeep rises; track unit economics, data egress, and quota policies.

### 30.3. Air-gapped or highly sensitive systems

Prioritize:

- Scanner CLIs/engines licensed for offline execution.
- Mirrored rules/query packs governed by provenance/license checks.
- ZAP inside isolated staging with no external active scanning.
- Internal runners/registries, short artifact retention, zero raw PII.
- Offline update/pin/rollback processes and security advisory tracking.
- Offline support and entitlement verification if offered by the vendor.

**Risk:** not every plan or feature supports air-gapped operation; confirm contractually before signing off on architecture.

## 31. Exercise A: classifying licenses

### 31.1. Facts

A company wants to:

- Run Semgrep CE locally on internal Java source.
- Copy hundreds of rules from the official repository into a scanner image sold to clients.
- Use the MIT CodeQL query repo and CodeQL CLI to scan client private repositories.
- Redistribute ZAP core with several add-ons and a wrapper script.
- Upload findings containing snippets/source metadata to a hosted dashboard.

### 31.2. Questions

1. Which case requires reading the Semgrep CE engine license?
2. Which case requires reading the **Semgrep Rules License** separately?
3. Why is the CodeQL query repo's MIT License insufficient to justify scanning closed-source code with the CLI?
4. Does ZAP core's Apache-2.0 mean all add-ons/dependencies share the same license?
5. What additional contracts and data governance must a hosted dashboard pass?
6. Which activities count as **redistribution** vs. **internal use**?
7. If legal has not signed off on selling scanning services, what should procurement status be?

### 31.3. Guided answers

| Scenario | Right initial decision |
|---|---|
| CE engine used internally | Review LGPL-2.1 and applicable obligations. |
| Vendor rules bundled into client-sold image | Read Semgrep Rules License; **never infer from LGPL**; legal review. |
| CodeQL MIT queries + CLI scanning private client code | Review CLI terms/commercial licensing and contracts; never infer from query MIT. |
| ZAP core + add-ons | Review core Apache-2.0 and add-on/dependency licenses/`NOTICE`s. |
| Hosted dashboard | ToS, DPA, rights over source/snippets, data residency, retention. |
| Insufficient evidence | `LICENSE_REVIEW_PENDING` and **never deploy unapproved use cases**. |

## 32. Exercise B: version and feature matrix

### 32.1. Context

A team claims:

> “CodeQL is already in CI, so every Kotlin file gets deep analysis. Semgrep lists Pro rules on its website, so our local CE runs them too. ZAP imported OpenAPI, so the entire API is tested with login.”

Identify **at least six false or unproven assumptions**.

### 32.2. Analysis hints

1. CodeQL CLI may be installed yet **database extraction** failed; check warnings and source counts.
2. Seeing a language on a support list does not prove **all frameworks/generated files** were analyzed.
3. Query packs and the CLI bundle must be **compatible**, and the query suite must actually run.
4. CE engine, hosted Free Edition, and Pro plans do not share identical entitlements.
5. ZAP OpenAPI import yields only a **contract list of operations/parameters**; it does not prove backends were reached.
6. ZAP authentication may be misconfigured, expired, or using the wrong role.
7. Active scanner rules/add-ons may be missing or differ in version from documentation.
8. Run success does not prove absence of `SKIPPED`/`ERROR`/`NOT_COVERED`.
9. Without account B/owner fixtures, BOLA coverage cannot be concluded.
10. Newer features may depend on OS/container/browser drivers/CI permissions.

**Deliverable:** a table of `feature_id → version/plan/dependency → test_case → evidence → verdict` instead of blanket assertions.

## 33. Exercise C: cost calculation and selection decision

### 33.1. Facts

Using the model in Section 21, suppose:

- 400 Semgrep runs × 5 min × \$0.04/min.
- 120 CodeQL runs × 16 min × \$0.04/min.
- 30 ZAP runs × 40 min × \$0.05/min.
- Hypothetical license \$350/month.
- 40 findings × 25 min × \$30/hr.
- 16 maintenance hours × \$40/hr.
- Infra \$150 and storage \$45/month.
- Initial setup cost \$2,500.

**Questions:**

1. What is the monthly TCO under these inputs?
2. What are the annual run rate and three-year total assuming constant costs?
3. If compute and finding volume rise 50%, what is the new monthly total?
4. If a tier adds \$300/month while saving 15 hours of \$40/hr labor, what is the net change?
5. Why can these arithmetic results not be treated as vendor quotes?
6. If CodeQL requires a plan the org has not bought, can a high score “authorize a production pilot”?
7. If a 40-minute ZAP run sees 100% of APIs return 401, how should its security value be scored?
8. Where should the organization invest first if triage cost far exceeds runner cost?

### 33.2. Calculation answers

```text
Compute/month = 80 + 76.8 + 60 = $216.80
Triage/month  = 40 * 25/60 * 30 = $500.00
Maint./month  = 16 * 40 = $640.00
Other/month   = 350 + 150 + 45 = $545.00
Monthly TCO   = $1,901.80
Annual run rate = $22,821.60
36-month TCO  = $2,500 + 36 * $1,901.80
              = $70,964.80

Compute +50%       = +$108.40/month
Triage 40 -> 60    = +$250.00/month
Adjusted monthly   = $2,260.20

Example paid plan  = +$300 - 15 * $40
                   = -$300/month net if labor savings are real
```

**Right conclusion:** TCO informs decisions only after licenses, data rights, coverage, and safety pass hard gates; never use hypothetical savings to bypass license terms or accept worthless scans.

## 34. Checklist before selecting or renewing a tool

| Group | Verification question |
|---|---|
| **Use case** | Internal, closed-source, redistribution, or scan-as-a-service? |
| **Engine license** | Official `LICENSE` and version archived? |
| **Rules/query license** | Separate terms or restrictions on redistribution/services? |
| **CLI/product terms** | Different license/ToS from the source repository? |
| **Plan entitlement** | Org enabled for the right SKU, caps, and needed features? |
| **Data governance** | Do source/snippets/PII/metadata go to the vendor; DPA/region/retention clear? |
| **Core versions** | CLI/core/image digests and pinning dates recorded? |
| **Rules/add-ons** | Exact IDs, versions, statuses, dependencies, and licenses tracked? |
| **Language/build** | Actual extractor/parser coverage tested on representative repos? |
| **Feature matrix** | Pro/CE, open source/hosted, release/alpha distinguished? |
| **CI permissions** | Jobs read-only when sufficient, uploaders least-privilege, secrets scoped? |
| **Runtime safety** | ZAP scope, auth state, throttling, cleanup, and no-production active scans? |
| **Evidence** | Positive/negative corpora, scan logs, and skipped/failed paths recorded? |
| **False positives** | Review time, triage owners, and deduplication measured? |
| **TCO** | Licenses, compute, triage, maintenance, infra, support, and exit costs? |
| **Sensitivity** | How do costs scale with contributors/repos/scans/features? |
| **Support/SLA** | Coverage for incidents, upgrades, and exact OS/languages? |
| **Vendor risk** | Dependency on registries/APIs/hosted services and exit strategy? |
| **Approvals** | Legal/procurement, AppSec, platform, privacy, finance signed off on scope? |
| **Review triggers** | Re-audit triggers set for license/tier/version/use-case/data-transfer changes? |

## 35. Official sources to monitor

Sources and scope to verify when applying to real projects:

| Source | Used to verify |
|---|---|
| [Semgrep Community Edition](https://semgrep.dev/products/community-edition/) | CE engine and published license. |
| [Semgrep repository](https://github.com/semgrep/semgrep) | `LICENSE`, releases, source, versions. |
| [Semgrep Rules License](https://semgrep.dev/legal/rules-license/) | Terms of use for Semgrep-maintained rules. |
| [Semgrep rules repository](https://github.com/semgrep/semgrep-rules) | Rule provenance and license. |
| [Semgrep Pricing/Plans](https://semgrep.dev/pricing/) | Editions, feature matrices, quotas, and published pricing. |
| [GitHub CodeQL query repo](https://github.com/github/codeql) | MIT license for queries/libraries and separate CLI license notes. |
| [GitHub Docs: CodeQL CLI](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-cli) | CLI terms, usage eligibility, and capabilities. |
| [GitHub Docs: Set up CodeQL CLI](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/set-up-codeql-cli) | Bundles, language/query packs, OS constraints. |
| [ZAP core repository](https://github.com/zaproxy/zaproxy) | Core license, releases, project code. |
| [ZAP Legal Notice](https://github.com/zaproxy/zaproxy/blob/main/LEGALNOTICE.md) | Apache-2.0 and third-party legal notices. |
| [ZAP Marketplace](https://www.zaproxy.org/addons/) | Add-on IDs, versions, statuses, authors, update dates. |

**Do not treat this list as a contract.** Before every purchase, redistribution, or client-source scan, verify effective terms and your organization's contracts at that time.

## 36. Summary

**Selecting Semgrep, CodeQL, and ZAP requires three separate audits:** (1) **authorized to use** under the exact licenses of engines, CLIs, rules, and add-ons for your use case; (2) **genuinely has the feature** in the exact version, plan, query pack, add-on, OS, and CI environment; (3) **operates cost-effectively** across total cost including licenses, runners, test environments, triage, maintenance, support, and exit costs.

Key examples: **Semgrep CE engine's LGPL-2.1** does not grant redistribution rights for Semgrep-maintained rules; **CodeQL query repository's MIT** does not make the CodeQL CLI/engine MIT; **ZAP core's Apache-2.0** does not guarantee every add-on shares the same status or license. Vendor feature matrices are hypotheses to verify on real tool versions, accounts, and targets. License investigations require legal/procurement review whenever commercial or distribution conditions apply.

In the **DEVSECOPS_SAST_DAST** module, **SAST** delivers evidence from source and dataflows, while **DAST** observes HTTP/runtime/authorization behavior. A strong toolset is one that is **properly licensed, covers sufficient scope, protects secrets, produces verifiable results, and has a sustainable long-term maintenance budget**. Final decisions should rest on hard gates, positive/negative-control PoCs, versioned feature matrices, explicit-assumption TCOs, and re-evaluation triggers whenever licenses, features, or costs change.
