# Preparing Reports and Automated Integration Pipelines Based on Tool Capabilities

An AppSec team tests a Spring Boot application with **Burp Suite**. After a manual session, an engineer sends an HTML file containing 25 issues to the development team. The next day, another team wants to drop a "Burp scan" command into GitHub Actions and automatically block pull requests on any High issue. They immediately hit three questions: **is that HTML file standardized enough for CI gating**, **does their current Burp edition support automated scanning via API**, and **among the 25 issues, how many are verified real bugs vs. duplicates or out-of-release items**?

Simply answering "Burp generated a report, just parse it and block the build" creates broken quality gates: the report might come from an old build; the scanner may have missed authenticated APIs; readers confuse *confidence* with *severity*; some findings remain unverified suspicions; or the running Burp edition **lacks the automation capabilities the team assumed**.

The lesson **"Preparing reports and automated integration pipelines based on tool capabilities"** belongs to the **DAST with Burp Suite** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** from **DAST**, read/verify vulnerabilities, and integrate **Semgrep, CodeQL, and OWASP ZAP** with **CI/CD**. Burp Suite adds interactive proxy-based web/API testing plus scanning/reporting capabilities governed by **product, edition, version, and license**.

This lesson focuses on **producing trustworthy reports** and **turning manual or automated testing into an auditable workflow**, rather than teaching mass scanning or exploit payloads. Example commands, APIs, and schemas here are **illustrative or simulated**, unless stated otherwise; always verify product docs, licensing, and endpoints for your actual Burp release before operating. All numbers are **synthetic training data**, not real scan results.

> **Principle:** "Having Burp Suite" does not mean "having headless/API/CI scanning"; "having a report" does not mean "scanning finished cleanly within scope"; "having an issue" does not mean "confirmed vulnerability." Every release decision requires **the right evidence source, right build, right scope, right authority, and matching tool capability**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Burp Suite Community Edition**, **Burp Suite Professional**, and the **Burp Suite DAST** product line (names/deployments evolve over product generations) across purpose, reporting, and automation.
2. Select the right workflow: **manual testing with structured reporting**, **analyst-supervised scanning**, or **DAST orchestration with API/CI integration**.
3. Structure reports covering executive summary, scope, methodology, coverage, findings, evidence, limitations, remediation, and retesting.
4. Normalize **severity, confidence, CWE, evidence, affected assets, remediation, and status** without misapplying tool severity scales.
5. Separate raw issues, duplicate alerts, false positives, true positives, inconclusive items, and not-applicable items.
6. Design redaction, retention, access controls, encryption, and auditing for reports holding requests/responses, cookies, tokens, and sensitive data.
7. Verify **scan completion, target version, auth state, API scope, and report integrity** before running a gate.
8. Design CI/CD workflows **aligned with edition capabilities**, avoiding fabricated headless commands or unlicensed APIs.
9. Handle asynchronous scan execution: job IDs, polling, retries, timeouts, cancellations, report exports, and cleanup.
10. Build policy-driven quality gates honoring approved exceptions/accepted risks rather than gating on raw issue counts.
11. Link Burp results with **ZAP, Semgrep, and CodeQL** by root cause and asset without double-counting findings.
12. Practice offline labs with simulated JSON/YAML and exercises building reports and CI decision records.

## 1. What Role Does Burp Suite Play in a DAST Ecosystem?

Burp Suite is widely used to:
- Intercept/observe HTTP(S) via **Proxy** within legal boundaries.
- Explore application surfaces and inspect request/response state.
- Use **Repeater** to replay controlled requests to verify behavior.
- Test inputs, sessions, roles, and workflows with tester involvement.
- Analyze scanner-flagged issues **when the product/license includes Burp Scanner**.
- Produce artifacts for reporting and developer collaboration.
- In team-oriented DAST solutions, orchestrate scans, manage targets, users, and schedules, and integrate automation **according to licensed capabilities**.

Burp Suite **does not replace** SAST, SCA, or API business-logic regressions. DAST observes a running application and typically tests only requests/operations discovered or fed under valid auth.

### 1.1. Components Used in Reporting

| Component / Capability | Role in Evidence | Notes |
|---|---|---|
| Proxy / HTTP history | Captures real requests/responses | Easily holds tokens, cookies, PII |
| Repeater | Replays one request under control | Can send mutations; requires permission |
| Site map / target scope | Describes observed surface | Discovered does not equal tested |
| Scanner issues (if edition supports) | Candidate issues from automated checks | Needs triage by confidence and scope |
| Manual observations | Proof of business/auth logic | Not automated-scanner coverage |
| Report/export | Presents findings to stakeholders | Formats may omit scan-integrity metadata |
| Project/session data | Context from the test session | Sensitive; needs ACLs and retention |
| Scan orchestration/API (if supported) | Starts scans, checks status, downloads results | Must verify live product/edition/API |

### 1.2. Core Distinction: One Request vs. One Conclusion

A `GET /api/orders/B2` request under buyer A's session might return HTTP 200. That **does not prove BOLA** if the body holds no tenant B data, or if the API intentionally permits public access. Reviewers must verify:
- Identity A and tenant A.
- Object B2 genuinely belongs to B.
- Expected authorization policy.
- Positive controls: A reads A1, B reads B2.
- Response bodies, cache headers, and staging backend logs.
- Whether real unauthorized disclosure or side effects occurred.

Burp **captures and probes HTTP**, while **business oracles** come from the test design. Never label a manual verification as "Burp Scanner auto-detected" without an actual scanner alert.

## 2. Identify Exact Products and Capabilities Before Designing Automation

The Burp ecosystem spans products/editions with **different operating models**. Product names, pricing, CI/API features, scalability, export formats, and license terms evolve over time. Real decisions must rest on **the exact deployed version**, never guesswork from another edition's tutorial.

### 2.1. Principle-Level Distinction Matrix

| Aspect | Community Edition | Professional | Burp Suite DAST / Enterprise Solutions |
|---|---|---|---|
| Focus | Manual testing / core toolkit | Deep manual testing + licensed scanner | Managing DAST scanning across many assets/teams |
| Intercept/HTTP review | Core proxy tools | Yes | Per product model |
| Automated vulnerability scanner | **Do not assume included** | Scanner capability per edition/version | Automated DAST per config/license |
| Reports | Manual compilation or tool exports per actual support | Issue reporting workflows per version | Centralized reporting/issue management per deployment |
| Headless CI/scan API | **Absent by default** | **No remote DAST scheduling API merely from having a GUI scanner** | Product tier where real API/CI scheduling features live |
| Central asset/scan management | Not its primary goal | Typically local / analyst-centric | Built for team / DAST orchestration |
| Deployment path | Manual security reviews | Analyst-led testing and report exports | Automated pipelines when APIs, licenses, and permissions align |

**Naming note:** Older docs may refer to *Burp Suite Enterprise Edition*; newer product lines and names can differ. Verify the exact **product name in your contract, license, and version docs**. Never assume legacy and modern APIs are 1:1 equivalent.

### 2.2. Capability Verification Questionnaire

Before writing any workflow, answer with evidence:
1. Exact product name, edition, version/build, and platform?
2. Is the license active; how many concurrent scans/agents/targets are permitted?
3. Does it include automated scanning or only proxy/manual testing?
4. Are there official APIs for **start scan**, **get status**, **list issues**, and **export report**?
5. What are the API authorization and role models?
6. Is there vendor-supported CLI/CI/CD integration for this exact version?
7. Do agents/workers/on-prem deployments or cloud endpoints require network access?
8. Do scans require manual setup of contexts, auth, or login sequences?
9. Is there metadata linking scans to **commit/image/build IDs**?
10. Which report export formats exist, and how stable are schemas across versions?
11. Can you **cancel scans** and clearly observe terminal completion/failure states?
12. Can scan scope, exclusions, and scan settings match approved policy?
13. What are the API quotas, rate limits, and retention policies?
14. Are BChecks/custom checks, extensions, or other integrations actually licensed?
15. Does the team hold approval to run DAST against the specific staging/target?

If the answer to "API to start scans" is **no/unknown**, **never invent an imaginary API URL** claiming Burp runs autonomously in CI. Pick a manual/assisted workflow or a supported product.

### 2.3. Choosing Workflows by Verified Capability

```mermaid
flowchart TD
    A["Identify Burp product/version/license"] --> B{"Official API/CI scan orchestration available?"}
    B -- "Yes and authorized" --> C["Pilot automated DAST with trusted runner"]
    B -- "No / unclear" --> D{"Burp Scanner available with analyst supervision?"}
    D -- "Yes" --> E["Manual/assisted scan + reviewed export"]
    D -- "No" --> F["Manual proxy/repeater evidence + report"]
    C --> G["Integrity, scope, auth, risk policy, cleanup"]
    E --> G
    F --> G
    G --> H["Normalized findings + decision record"]
```

**The free edition is far from useless**: with manual verification and clear scoping, analysts still produce high-value evidence. Just never present it as non-existent CI automation.

## 3. Difference Between Exporting Reports and Integrating Pipelines

**Exporting a report** saves a point-in-time snapshot of findings/evidence. **CI integration** automatically assesses a build or deployment, binds results to versions, verifies completion, and emits an auditable decision.

| Criterion | Manual Reporting | CI/CD Scan Automation |
|---|---|---|
| Trigger | Scheduled analyst/tester | Pipeline event, schedule, deployment gate |
| Evidence source | HTTP history, manual notes, scanner issues if any | Scan job IDs, reports, execution metadata |
| Scope | Analyst defines and logs manually | Trusted scan config + versioned target inventory |
| Authentication | Analyst manages sessions or test users | Managed secrets + healthchecks + rotation |
| Completion | Reviewer records when done | Polls task/job status; handles timeouts/errors |
| Report | Human-readable | Human + machine-readable if API/schema supports |
| Triage | Human verifies | Auto-ingests then human-verifies per policy |
| Gate | AppSec/service owner sign-off | Trusted evaluator using verified data |
| Limitations | Doesn't auto-rerun per commit | Must manage runners, quotas, auth, cleanup |
| Failure mode | Missing evidence, wrong build | False-green gate on incomplete API/parse runs |

A clean `report.html` file **does not prove** the scanner finished, hit the right revision, maintained auth roles, or tested every operation.

### 3.1. Three Maturity Levels

**Level 1 — Manual evidence:** Analyst uses Burp to observe/test within scope and writes evidenced, reviewed findings. Results link to tickets/releases without promising automation.

**Level 2 — Assisted reporting:** A scanner/analyst exports issues in a supported format; scripts **normalize results under control** to generate reports/tickets. Automation covers **post-export reporting**, never claiming automated scan starts without an API.

**Level 3 — Orchestrated DAST:** Product/license supports scheduling/APIs; pipelines create/target scans, wait for completion, download reports, enforce risk policies, and clean up.

Never equate "having an XML parser script" with "Community Edition delivers full Burp DAST automation."

## 4. Questions Every DAST Report Must Answer

A report should serve at least four audiences:
- **Engineers:** locate root causes, safe reproduction steps, fixes, and regressions.
- **AppSec reviewers:** verify evidence, true/false positives, severity, and scope.
- **Product/risk owners:** understand business impact and decide remediate vs. accept.
- **CI/platform owners:** verify whether the scan/report matches the target build and gate rules.

At minimum, a report must state:
1. Which application and build were tested?
2. Who authorized it and who executed it?
3. When and in which environment did it run?
4. Which hosts, roles, routes, and methods were actually checked?
5. Which Burp product/edition/version and scan policy ran?
6. Which parts were manual, passive, or active?
7. What issues appeared, with what confidence and risk?
8. Which findings were reviewed/confirmed?
9. Which issues remain unverified?
10. What limitations arose from auth, side effects, networking, version, or edition?
11. How was sensitive data redacted in evidence?
12. What needs fixing, who owns it, by when, and how will it be retested?

### 4.1. Reports Lacking Coverage Details Mislead Stakeholders

A report boasting 0 findings while testing only `/login` creates dangerous false security over `/orders/**`. Place **Scope & Coverage** right beside the Executive Summary rather than hiding it in an appendix.

### 4.2. Never Shape Reports Around Raw Alert Counts Alone

One scanner may emit 30 raw issues sharing a single root cause, while an analyst discovers 2 business-logic flaws no scanner sees. Reports need:
- **Raw counts** to size review effort.
- **Unique verified root causes** to reflect real problems.
- **Affected endpoints/roles** to map blast radius.
- **Not tested / inconclusive** to expose blind spots.
- **Remediation status** to track remaining work.

## 5. Recommended Report Structure

### 5.1. Summary Page

- Service name, environment, and **artifact/commit identity**.
- Dates and authorized testing scope.
- Burp product/edition/version and manual vs. automated workflow type.
- Coverage across hosts, operations, auth, and roles.
- Totals: raw findings, unique confirmed issues, FPs, duplicates, pending.
- Actionable issues grouped by reviewed risk priority.
- Major limitations (e.g., payments skipped, scan auth failed).
- Recommended decision and accountable owner.

### 5.2. Methodology and Data

- Target allowlists and exclusions.
- Seeded traffic/crawling and scan modes.
- Test accounts, roles, and tenants used.
- Active rules/checks and verified coverage level.
- Timeouts, rate budgets, and scan completion status.
- TP/FP verification methodology and business oracles.
- Root-cause grouping strategy.
- Manual checks kept distinct from automated checks.
- Complementary tools (ZAP/Semgrep/CodeQL/API tests) if used.

### 5.3. Individual Finding Details

Each finding should include:
- Stable finding ID and root-cause ID.
- Title and category/CWE where substantiated.
- Asset, method, path, parameter, or component.
- Role/tenant context and application state.
- Tool-reported severity/confidence alongside **reviewed risk priority**.
- **Redacted** request/response evidence.
- Safe verification steps and expected vs. actual behavior.
- Root cause and targeted remediation guidance.
- Verification status, reviewer, and timestamp.
- Ticket/commit/retest links.
- Exceptions/accepted risks (if approved, with expiration).

### 5.4. Closing Sections and Appendices

- Untested operations and why.
- Known scanner/edition/auth/crawl gaps.
- Evidence-driven gate decision (not alert counts).
- Remediation and retest plan.
- Securely stored raw report reference, checksum, and version.
- Retention window, access ACLs, author, and approver.

## 6. Separating Risk, Confidence, and Priority in Burp Reports

In Burp workflows/reports, issues carry **severity** and **confidence** metadata. Check exact field names/values for your version rather than translating scales across products blindly.

- **Tool Severity/Risk:** rule's assumed impact level.
- **Tool Confidence:** certainty of the detection signal.
- **CVSS (if used):** scored separately with version, vector, and context—never guessed from a severity label.
- **Business priority:** organizational rating based on exposure, data class, exploitability, compensating controls, and SLAs.
- **Triage status:** confirmed, false positive, not applicable, duplicate, or inconclusive.

### 6.1. Why Tool High ≠ Policy Critical Automatically

Burp may rate an HTTP configuration alert High by rule defaults, yet real risk depends on:
- Public vs. internal exposure?
- Sensitivity of impacted data?
- Authentication and authorization guards?
- Proxy/network compensating controls?
- Exploitable path in actual deployment?
- Corroboration from independent tests?

**Never arbitrarily downgrade severity to clear a gate**, yet do not treat raw scanner severity as absolute truth either.

### 6.2. Why Low Confidence Does Not Mean "Ignore"

Low confidence can represent a **real suspicion needing investigation**, especially on sensitive assets. Without disproving evidence, mark `INCONCLUSIVE` with an owner and deadline—never flip it to `FALSE_POSITIVE` merely because one reviewer couldn't quickly reproduce it.

## 7. Well-Evidenced Finding Template

Suppose a learning app exposes a staging-only endpoint:

```yaml
# Internal data template, NOT a Burp-native report schema.
finding:
  id: "DAST-TRAINING-001"
  source: "burp-manual-or-scanner-recorded-explicitly"
  run_id: "run-2026-training-001"
  root_cause_id: "RC-ORDER-OWNER-001"

  target:
    service: "orders-api"
    environment: "isolated-staging"
    image_digest: "record-actual-image-digest"
    operation: "GET /api/orders/{id}"
    role: "buyer-a-test"
    tenant: "synthetic-tenant-a"

  weakness:
    category: "Broken object-level authorization"
    cwe: "CWE-639"
    tool_severity: "record-if-provided"
    tool_confidence: "record-if-provided"
    reviewed_priority: "P1"
    priority_reason: "other-tenant-order-data"

  verification:
    state: "CONFIRMED"
    oracle: "buyer A must not read B order"
    positive_control: "buyer A may read A1"
    negative_control: "buyer A must not read B2"
    observed_behavior: "synthetic B2 data appeared in A response"
    reviewer: "appsec-reviewer"
    evidence_ref: "restricted-redacted-evidence-location"

  remediation:
    approach: "enforce object ownership in service/query layer"
    owner: "orders-service-team"
    retest: "A1 allowed, B2 denied, list/export covered"
    ticket: "TRAINING-ISSUE-001"
```

Marking `CONFIRMED` is valid only after a **reviewer actually verified live evidence**. Above, reviewer names, run IDs, and results are **synthetic training data**, not proof any real test ran.

### 7.1. Minimal Request/Response Evidence

You don't need raw bearer tokens or real customer data. An evidence snippet needs:
- HTTP method + normalized path/synthetic asset ID.
- Test principal/tenant (never credentials).
- Expected authorization outcome.
- Actual status and **masked response excerpt** showing the violation.
- Correlation request ID (if secret-free).
- Target image/branch and timestamp.
- Link to restricted raw evidence storage if deeper inspection is needed.

**Never include real payloads or customer data just to make a report look dramatic.**

## 8. Reports Must Accurately Express Negative and Untested States

Distinguish clearly among:
- **`NO_FINDING_IN_TESTED_SCOPE`:** right scope tested; zero issues surfaced by executed checks.
- **`AUTH_COVERAGE_GAP`:** scanner saw only login redirects.
- **`NOT_TESTED_SAFETY_CONSTRAINT`:** skipped payments or DELETEs due to side-effect risks.
- **`SCANNER_UNAVAILABLE`:** edition or license lacks automated scanning.
- **`ANALYSIS_INCOMPLETE`:** timeouts, cancellations, query errors, or report errors occurred.
- **`TRIAGE_PENDING`:** surfaced findings await verification.
- **`CLEANUP_INCOMPLETE`:** leftover test accounts/resources remain post-scan.
- **`UNSUPPORTED_CHECK`:** scanner/rules cannot test this vulnerability class.

None of these states may be collapsed into an unexplained **"0 vulnerabilities."**

### 8.1. A Strong Conclusion Statement

> "During the authorized test session, we checked buyer A's GET operations on staging image X. Cross-tenant reads were tested using A/B fixtures; payment and export operations were excluded from active scanning. Two root causes were confirmed and three suspicions await review. No conclusions are made regarding out-of-scope routes."

### 8.2. An Unacceptable Conclusion Statement

> "Burp finished scanning the app; zero vulnerabilities remain."

This omits scope, methodology, auth, scan health, limits, and evidence. Above all, **zero reported issues never proves an app is secure**.

## 9. Reporting When Using Community Edition or Pure Manual Testing

In editions **without licensed automated scanning**, the goal is **structured manual evidence**. Never report "automated DAST complete" merely because an analyst used Proxy and Repeater.

### 9.1. Auditable Manual Workflow

1. Confirm **authorization/scope**, environment, and accounts.
2. Record exact product/edition/version, timestamps, and analyst identity.
3. Record source commit and staging image digest if known.
4. Build the operations list from the API spec/route inventory.
5. Sign in with test accounts and seed synthetic fixtures.
6. Observe traffic through Burp Proxy inside approved bounds.
7. Verify suspicions via **Repeater in a sandbox** with positive/negative controls.
8. Log expected vs. actual behavior; avoid replaying POST/DELETE without permission.
9. Normalize findings into internal report templates with redacted HTTP evidence.
10. Review with service owner and AppSec reviewer.
11. Open remediation tickets and retest cases, preserving history and scope limits.
12. Revoke temporary test credentials and clean up fixtures.

### 9.2. Why Never Dump Full HTTP History into Reports?

HTTP history holds unrelated traffic that may expose:
- Cookies, `Authorization` headers, and CSRF tokens.
- Emails, addresses, user IDs, and payment metadata.
- Responses from out-of-scope hosts/tenants.
- Internal headers, API keys, and backend stack details.
- Oversized payloads and attachments.
- Analyst accounts or expired-yet-sensitive sessions.

Reports must include **curated, redacted evidence**—never dump raw proxy history into tickets.

### 9.3. Defining Manual Coverage Honestly

Record precisely:
- Methods/paths invoked.
- Accounts/roles used.
- Assertions verified.
- Sample requests/responses.
- Unobserved routes.
- Checks skipped for side effects or lack of authorization.
- Timestamps and versions.

Manual verification catches BOLA and business-logic bugs generic scanners miss; however, it **does not produce automated scan-completion telemetry** tied to a scanner job ID if no scanner job existed.

## 10. Reporting from Professional: Capabilities and Boundaries

**Burp Suite Professional** empowers analyst testing and typically includes **Burp Scanner** per product/license. Professional versions generally export issue reports in formats like **HTML/XML** depending on release. However:
- UI, templates, evidence fields, and export formats shift across releases.
- Never assume every installation offers identical export types.
- Never assume Professional XML shares the same schema as Burp Suite DAST API results.
- Never assume every exported Burp issue was analyst-verified.
- Never assume a finished report export proves full scan coverage.
- Never assume Professional GUI exposes remote scan-orchestration REST APIs like DAST enterprise platforms.

### 10.1. Supervised Reporting Workflow

1. Select the **exact project/session and target scope**.
2. Verify scan/crawl completion and auth context.
3. Export only issues belonging to the target run/release.
4. Triage issues to remove evidenced duplicates or N/A items.
5. Preserve original tool severity/confidence labels.
6. Choose an export format supported by your version.
7. Preview exports to ensure no secrets or out-of-scope hostnames leak.
8. Save exports into an access-controlled location.
9. Attach **missing metadata** (commit, image, coverage, approvals, limitations).
10. Draft the summary/risk decision and obtain approvals.
11. Push verified issues to trackers via authorized workflows.
12. Retest and verify root-cause fixes rather than just line edits.

### 10.2. HTML Is for Humans; Machine Ingestion Needs Schema Contracts

HTML reads nicely for stakeholders yet breaks parsers easily because:
- CSS, layout, and templates change.
- Headings and labels vary.
- One issue spans multiple locations.
- Evidence is HTML-escaped.
- Severity/confidence strings aren't standardized.
- Job metadata may be absent.

When your edition provides XML or another machine-readable export, **retain raw exports** and build **adapters backed by versioned schema tests**. Even then, trust parsed data only when sourced from **the exact run's export** after verifying scan integrity.

### 10.3. Never Fake "Headless" Professional via Brittle GUI Macros

Automating desktop GUIs with unsupported macros risks:
- Selecting the wrong target scope.
- Exporting reports from another tab.
- Missing whether scanner jobs are still running.
- Exposing API sessions/tokens.
- Hanging on modal dialogs or UI updates.
- Depending on an unlocked desktop session.
- Lacking API idempotency or audit trails.

For scalable automated DAST, adopt **a product tier built for orchestration**, or use a tool with a native automation interface like **ZAP** per policy. Never pretend GUI macros equal Burp Suite DAST APIs.

## 11. Burp Suite DAST: Automation When Product and Permissions Align

Organizations running **Burp Suite DAST** (or an enterprise DAST platform with matching APIs/entitlements) can orchestrate:
- Approved assets, sites, and targets.
- Scan configurations and schedules per product capabilities.
- Authentication and scope rules.
- Scheduled or CI-triggered scans if supported by APIs.
- Polling job IDs, progress states, and results.
- Console- or API-driven issue triage and exports.
- Forwarding findings into issue trackers, SIEMs, or dashboards.
- Enforcing organizational quality-gate policies.

**No single hardcoded endpoint fits every release.** Obtain exact API endpoints, auth schemes, resource models, and examples from **official docs matching your exact version/tenant** and verify inside a sandbox.

### 11.1. Capabilities to Assess Before Purchasing or Designing CI

| Capability | Why It Matters |
|---|---|
| Create/update target | Target staging hosts cleanly without touching production |
| Create/start scan | Let CI trigger scans when release candidates deploy |
| Get scan status | Reliably detect queued/running/failed/completed |
| Fetch issues/exports | Produce machine-readable findings and human reports |
| Attach build metadata | Tie scans to commits, images, and branches |
| Cancel scan | Halt runs breaching SLAs or side-effect budgets |
| Credential management | Keep tokens/passwords out of config files |
| API permissions | Restrict CI runners to least-privilege actions |
| Rate/concurrency quotas | Prevent concurrent scans from overloading staging |
| Site/scan configuration | Use approved, versioned scan policies |
| Webhooks/callbacks (if any) | Reduce polling and improve event handling |
| Retention/audit | Track who viewed, edited, or acknowledged findings |
| API pagination/versioning | Avoid silently dropping findings on page 2+ |
| Error/status semantics | Separate failed, partial, and zero-finding runs |

If any capability is absent, design an **explicit fallback** rather than pretending the product supports it.

### 11.2. Do Not Equate "Scheduled Scan" with "Release Gate"

Nightly scheduled scans aid trending, yet this morning's release build differs from last night's image. When gating releases:
- Bind results to **immutable deployment/image identities**.
- Enforce tight freshness windows.
- Never reuse results once the target or image changes.
- Enforce scan-completeness rules.
- Define whether nightly results may inform PRs.
- Trigger rescans whenever configs or auth change.

A report tagged "latest" can be **stale for the release candidate** if deployments roll continuously.

## 12. Matching Workflows to "Tool Capabilities" Rather Than Brand Names

Suggested decision matrix:

| Reality | Feasible Workflow | Automation Claim Allowed |
|---|---|---|
| Community (manual Proxy/Repeater only) | Analyst evidence + standardized report | Reporting/triage only; **no automated scanner** |
| Professional with scanner yet no orchestration API | Analyst-led scan, issue export, signed report | Partial reporting automation |
| Burp Suite DAST with start/status/export APIs | Trusted pipeline orchestration | Automated DAST when config/scan complete cleanly |
| DAST API lacks target tagging | Orchestrator tracks out-of-band `run_id` ↔ immutable digest | Limited automation; extra provenance needed |
| Tool exports HTML only | Human review + schema-tested adapter if needed | Avoid fragile reliance on HTML scraping |
| API lacks scan cancellation | Enforce leases/timeouts at network/gateway + runbook | Independent safety kill switches required |
| Scanner lacks business oracles | Manual / API integration tests | Complementary coverage |
| Lacks permission to scan target | **Do not scan** | Zero valid results |

### 12.1. An Architecture That Scales Gracefully

```mermaid
flowchart LR
    A["Source & image build"] --> B["Deploy isolated staging"]
    B --> C["Trusted run manifest & auth"]
    C --> D{"Burp edition/API capability"}
    D -- "Manual/Pro assisted" --> E["Analyst scan & reviewed export"]
    D -- "DAST API supported" --> F["CI starts authorized scan"]
    F --> G["Poll completed status + download reports"]
    E --> H["Normalize and redact"]
    G --> H
    H --> I["Validate provenance, coverage, integrity"]
    I --> J["Triage + deduplicate root causes"]
    J --> K["Trusted policy evaluator"]
    K --> L["Human-readable report + release decision"]
    M["Semgrep / CodeQL / ZAP / API tests"] --> J
```

Automation might begin solely at **report ingestion** for lower tiers. Never emit `scanner_complete=true` for workflows lacking an actual scanner job.

## 13. Standardizing Reports: Raw Evidence vs. Normalized Records

Never discard source provenance during format conversion. Maintain two layers:

1. **Raw source artifact**: native HTML/XML/JSON or Burp export kept restricted with source, version, and digest metadata.
2. **Normalized finding model**: controlled internal schema combining multi-tool outputs for ticketing and gating.

### 13.1. Why Maintain Two Layers?

When an adapter breaks, keeping the raw artifact lets you:
- Verify the true raw issue count.
- Check original severity/confidence labels.
- Debug parser regressions across versions.
- Prove evidence wasn't tampered with.
- Re-run normalization after review.
- Prevent parsers from dropping unknown fields and falsely reporting 0 findings.

**Never retain raw HTTP dumps indefinitely.** Raw reports still require data protection and finite retention.

### 13.2. Normalized Schema with Provenance

```json
{
  "schema_version": "training-normalized-v1",
  "run": {
    "run_id": "dast-lab-29",
    "tool": "Burp Suite",
    "product_edition": "record-real-edition",
    "tool_version": "record-real-version",
    "run_mode": "manual-or-automated",
    "source_revision": "record-commit",
    "target_image_digest": "record-image",
    "scope_revision": "approved-scope-v1",
    "scan_completed": false
  },
  "finding": {
    "source_finding_id": "record-native-id-if-available",
    "normalized_id": "DAST-29-001",
    "root_cause_id": "RC-29-001",
    "title": "Example security finding",
    "category": "record-if-supported",
    "cwe": null,
    "severity_raw": "record-original-label",
    "confidence_raw": "record-original-label",
    "business_priority": null,
    "verification_status": "INCONCLUSIVE",
    "asset": "GET /api/example",
    "role": "synthetic-user-a",
    "evidence_ref": "restricted-redacted-location",
    "reviewer": null,
    "remediation_owner": null
  }
}
```

This is a **lesson-proposed schema**, not Burp Suite API JSON or SARIF. `scan_completed=false` and `INCONCLUSIVE` highlight that this example hasn't been executed or verified.

### 13.3. Adapters Must Never Turn Missing Fields into "Safe"

If a raw export omits severity, scan status, or source revision:
- Never default to `severity=Low`.
- Never default to `scan_completed=true`.
- Never fabricate timestamps or target builds.
- Never drop a finding merely because CWE mapping failed.
- Emit `UNKNOWN/UNMAPPED` and route to human review or an integrity blocker.
- Preserve source IDs and schema versions.
- Log counts of dropped/unmapped records.

An adapter that **"returns `[]` on parse error"** is a critical security failure inside an automated quality gate.

## 14. XML, HTML, and Machine-Readable Exports: Choose by Purpose

Supported exports depend on edition and version. Suppose Professional exports HTML and XML for issues:

| Format | Best For | Risks |
|---|---|---|
| HTML | Stakeholder reading, remediation notes | Easily leaks embedded evidence; brittle to parse |
| XML | Custom parsers/schemas | Tag/encoding/schema drift; XXE if parser is unsafe |
| API JSON (if supported) | Automation ingestion and job states | Pagination, auth, and version drift |
| CSV (if workflow uses it) | Summary tracking | Loses nested evidence; CSV formula injection in spreadsheets |
| Converted PDF | Signed/archival human reports | Unsuitable as scoring source data |
| SARIF via adapter | Unified code-scanning views | **Do not assume native Burp SARIF**; careless mapping loses runtime context |

### 14.1. XML Parsing Must Be Hardened

CI parsers must never resolve external XML entities over files or networks just to read reports. Accept reports solely from trusted sources, enforce size caps, disable entity resolution, and verify encoding, schemas, and issue counts.

**Never code against an imagined XML layout.** Inspect the actual schema emitted by your Burp version, build sanitized golden fixtures, and test the adapter against them.

### 14.2. CSV Formula Injection in Reports

If a finding title, URL, or path begins with `=`, `+`, `-`, or `@`, spreadsheet apps can evaluate it as a formula. When exporting CSV for spreadsheet users:
- Neutralize formula-like leading characters per policy.
- Keep unescaped raw strings in restricted artifacts if needed.
- Validate encoding and control characters.
- Never let attacker-controlled responses execute as spreadsheet formulas.

Even without generating spreadsheets in this lesson, this matters whenever **exporting DAST outputs** containing untrusted URLs or inputs.

## 15. Normalizing Severity Must Never Equate Tool Labels with CVSS

A pipeline running Burp, ZAP, Semgrep, and CodeQL must never assert:

> Burp "High" = ZAP "High" = Semgrep "ERROR" = CodeQL "security severity 9.0".

Those use different metadata models and rule assumptions. You can build an **internal policy mapping**, provided it factors in:
- Rule classification and detection source.
- Business asset exposure.
- Impacted data classification.
- Exploitability and verification evidence.
- Existing compensating controls.
- Exact CVSS version/vector when actually scored.
- Reviewer identity and policy version.
- Explicit handling for unknown/unsupported labels.

### 15.1. Sample Triage Matrix

| Source | Raw Field | Normalized Field | Notes |
|---|---|---|---|
| Burp issue | Severity / confidence (if present) | Raw + priority pending review | Does not prove exploitability alone |
| ZAP | Risk / confidence | Raw + priority pending review | Distinct scales and contexts |
| Semgrep | Rule severity/metadata | Raw + source applicability | Source patterns differ from runtime |
| CodeQL | Query metadata/SARIF | Raw + code-path review | Dataflow doesn't prove runtime reachability |
| Manual API test | Expected/actual policy | Confirmed business weakness if full oracle met | Distinct from automated scanner outputs |

### 15.2. How Poor Normalization Breaks Gates

If an adapter maps `"unknown"` to Low while the gate blocks only High/Critical, brand-new unmapped bug classes **slip straight through**. Mapping everything to Critical buries teams in noise. Enforce:
- Explicit mapping per source and version.
- Unit tests for unknown values.
- Default **REVIEW/INCOMPLETE** on unsupported types.
- Monitoring raw vs. normalized severity distributions.
- Blocking PRs from lowering priority via repo-local config edits.

## 16. Asynchronous DAST Scans: Submission Is Not Completion

In API-driven scanners, a successful job-creation call typically means **the scan was accepted/queued**, not that the target finished scanning.

Proper orchestration tracks distinct lifecycle states:
- **SUBMITTED:** scan creation request accepted.
- **QUEUED:** waiting for workers/capacity.
- **RUNNING:** scanner actively probing/generating traffic.
- **COMPLETED:** scan finished per API semantics.
- **FAILED:** tool/backend failed; outputs incomplete.
- **CANCELLED:** job halted; needs cleanup and coverage check.
- **TIMED_OUT:** missed completion within SLA.
- **PARTIAL:** partial evidence captured while missing stages/scope.
- **UNKNOWN:** unrecognized status; never treat as complete.

Exact API status names vary. These serve as an **internal state machine**, **not an official Burp DAST API enum**.

### 16.1. State Machine

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> QUEUED
    SUBMITTED --> RUNNING
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    QUEUED --> CANCELLED
    RUNNING --> TIMED_OUT
    COMPLETED --> REPORT_VALIDATION
    REPORT_VALIDATION --> TRIAGE
    REPORT_VALIDATION --> INVALID_REPORT
    TRIAGE --> GATE_DECISION
    FAILED --> INVESTIGATION
    CANCELLED --> CLEANUP
    TIMED_OUT --> STOP_AND_CLEANUP
```

**Verify exact terminal behavior against your API version**, especially when a scan transitions to completed while report post-processing lags, or when a finished scan carries partial errors/coverage gaps.

### 16.2. Rule Against False "Green Gates"

Never write logic like:

```python
# Anti-pattern: NEVER use in CI.
response = submit_scan()
if response.get("ok"):
    print("Security scan passed!")
```

HTTP 200/201/202 on submission confirms only **submission succeeded**. Wait for terminal completion, download valid reports, and evaluate coverage and risk policies.

### 16.3. Never Poll Infinitely

When polling status APIs:
- Enforce an overall deadline and retry budget.
- Use poll intervals/backoff respecting API rate limits.
- Handle 429s, 5xx, and network errors explicitly.
- Separate HTTP request timeouts from total scan timeouts.
- Never fire a new `start_scan` simply because a status poll failed.
- Tie every poll to the run's **scan ID**.
- Never log bearer tokens or API keys.
- On timeout, request cancellation where supported and **cut traffic independently** if needed.
- Return `ANALYSIS_INCOMPLETE` to the gate—never zero findings.

## 17. Idempotency and Race Conditions in CI-Driven DAST

Pipelines restart jobs, redeliver webhooks, and rerun workflows. If every retry spawns a new scan:
- Concurrent scans hit the target unexpectedly.
- Shared sessions/fixtures collide.
- Load and costs multiply.
- Run A's report attaches to build B.
- An old completed scan gets read as the new scan.
- Cleanup from an earlier run wipes fixtures for the active run.

### 17.1. Run Identity

An `evaluation_run_id` should bind:
- Repository, branch/PR, and commit SHA.
- Build artifact/image digest.
- Deployment namespace.
- Approved target/site ID.
- Trusted scan policy revision.
- Burp product/version and API integration adapter version.
- Role/identity fixture set.
- Scanner job/scan ID from API (if applicable).
- Start and end timestamps.
- CI workflow/run attempt.
- Cleanup lease ID.

### 17.2. Idempotent Starts Outside the API When Needed

If the API offers idempotency keys, use them per official docs. Otherwise, the orchestrator should:
1. Keep a **trusted durable store** mapping `run_id → scan_id`.
2. Acquire a target + policy lock/lease.
3. Check for an existing active job before launching a new one.
4. Start the scan at most once inside the lease.
5. Persist the scan ID atomically or reconcile cleanly.
6. After network failures, query existing jobs before retrying submission.
7. Upon completion/cancellation, verify cleanup and release the lease.

Never store `run_id` mappings in a PR-editable file as authority. **Never assume the Burp DAST API exposes an idempotency-key lookup endpoint** without verifying docs.

### 17.3. Race Conditions Between Deploys and Scans

If staging redeploys mid-scan:
- The scan probes two different versions.
- Reports lack a single reliable artifact identity.
- Risk gates can confuse fixed vs. unfixed findings.
- Auth/sessions can break.
- Coverage splits unpredictably.

Mitigations:
- Provision an ephemeral staging namespace / immutable image per run.
- Or hold a deployment lock across the scan window.
- Verify image digest at both start and finish.
- If target drift occurs, emit `TARGET_CHANGED_DURING_SCAN`—never PASS.

## 18. Edition-Specific CI Patterns Never to Mix

### 18.1. Manual / Professional Workflow

A pipeline can:
- Build and deploy staging automatically.
- Run SAST and automated API regressions.
- Open a **security review request** for an analyst using Burp.
- Wait for **human sign-off** backed by a reviewed report and run metadata.
- Never claim per-PR automated Burp scanning.
- Release only once human approvals/conditions are met.
- Store reports restricted rather than as public CI artifacts.

Approvals belong in CI environments, issue trackers, or release management systems. **Never let a PR-editable text file spoof an AppSec sign-off.**

### 18.2. Burp Suite DAST API Workflow (Once Capability Is Verified)

A trusted runner can:
1. Deploy a staging image with an immutable digest.
2. Fetch approvals and scan policies from a trusted registry.
3. Verify target, scope, auth, and egress limits.
4. Call the official Burp Suite DAST API to create/start the scan.
5. Record scan ID and metadata without logging tokens.
6. Poll or receive webhooks until terminal status.
7. Verify scan stages, auth health, reachable operations, and completion.
8. Download reports in a supported API format.
9. Validate response schemas, pagination, and issue counts.
10. Redact, normalize, and archive raw artifacts under restricted ACLs.
11. Triage findings against risk policies.
12. Clean up test assets/tokens and revoke gateway leases.
13. Output a verdict with scope/limits—returning FAIL/REVIEW whenever evidence is missing.

**Never hardcode a guessed endpoint like `/api/v1/scans` claiming it is Burp's API.** Exact endpoints, auth schemes, and JSON schemas come strictly from documentation for **your exact product/version**.

### 18.3. No Orchestration API? Integrate at the Reporting Layer

If Professional exports XML manually, you can still build a workflow that:
- Accepts reports into a restricted upload bucket/store.
- Requires the analyst to supply source revision and scope metadata.
- Checks file size, XML schema, cryptographic hash, and AV scan.
- Generates tickets/summaries from normalized fields.
- Gates releases on manual approval.
- Schedules periodic retests.

This adds real value as **reporting automation**, yet must never be mislabeled "unattended Burp Scanner CI integration."

## 19. API Adapter Pseudocode: Intentionally Free of Vendor Endpoints

The snippet below defines an **adapter interface contract**. Methods `start_scan`, `get_status`, and `download_report` are **team-defined abstractions**, not real Burp API names.

```python
# Illustrative blueprint: does not run, make network calls, or wrap a Burp SDK.
from dataclasses import dataclass
from typing import Protocol, Mapping, Any


@dataclass(frozen=True)
class ScanRequest:
    run_id: str
    target_id: str
    expected_image_digest: str
    trusted_policy_revision: str


class AuthorizedBurpAdapter(Protocol):
    def start_scan(self, request: ScanRequest) -> str:
        """Return a vendor scan ID after authorized submission."""
        ...

    def get_status(self, scan_id: str) -> Mapping[str, Any]:
        """Return a source-specific status payload."""
        ...

    def download_report(self, scan_id: str) -> bytes:
        """Download source report with the vendor's supported format."""
        ...

    def cancel_scan(self, scan_id: str) -> None:
        """Cancel if the product/API supports it."""
        ...


def orchestrate(
    adapter: AuthorizedBurpAdapter,
    request: ScanRequest,
    trusted_registry,
    scan_monitor,
):
    # Pseudocode only. Real code needs polling, backoff, deadline,
    # auth refresh, telemetry, report parser and cleanup.
    if not trusted_registry.approved(request):
        return "BLOCK_UNAUTHORIZED"

    scan_id = adapter.start_scan(request)
    trusted_registry.record_scan_id(request.run_id, scan_id)

    # The fact that a scan ID exists does NOT prove completion.
    return "SCAN_SUBMITTED_NOT_YET_EVALUATED"
```

### 19.1. Invariants for Real Adapter Implementations

- Never start a scan without verified scope approval.
- Never return PASS right after submission.
- Never log secrets in stdout or exceptions.
- Never scan arbitrary URLs passed from a PR.
- Never default missing status fields to `COMPLETED`.
- Never ignore unknown terminal statuses.
- Never lose issues to missed pagination or partial responses.
- Never mark a scan clean if report download/export fails.
- Never substitute a report from another build or scan.
- Never let unauthorized roles override policies.
- Never spin up extra concurrent scans on retry.

### 19.2. Why Does the Pseudocode Stop at SUBMITTED?

Async flows and API semantics vary across editions. A "runnable-looking" snippet built on invented vendor endpoints misleads more than an explicit contract boundary. When implementing for real, pull official API specs and write **sandbox integration tests** before wiring into release gates.

## 20. Pre-DAST Authentication Healthchecks

Even full-featured Burp DAST APIs **fail to cover endpoints** when:
- Credentials expire.
- SSO/MFA flows aren't configured properly.
- CSRF tokens are stale.
- The test role lacks handler permissions.
- Sessions bleed across accounts.
- The app changes its login route.
- Scanner receives HTTP 200 login HTML instead of API data.
- Target image or config drifted.

### 20.1. Positive and Negative Controls

For `orders-api`:
1. Buyer A signs in and calls `GET /api/me`, proving principal A / tenant A.
2. Buyer A reads order A1 (positive).
3. Buyer B reads order B2 (positive).
4. Buyer A attempts to read B2 (negative); denied per policy.
5. Inspect body for zero B2 fields and check caches don't leak.
6. Log session health and CSRF state.
7. Halt the scan immediately if A→A1 fails (broken harness).
8. Never use an admin account as a shortcut for "full coverage" without explicit approval.

### 20.2. Scan Coverage Requires Multi-Stage Statuses

| Status | Meaning |
|---|---|
| Listed | Operation exists in API spec / target inventory |
| Discovered | Burp knows about the URL/operation |
| Reached | Request hit the real handler under valid auth |
| Tested | Checks/rules ran per test plan |
| Alerted | Tool raised a finding |
| Verified | Reviewer confirmed true/false against oracle |

**Discovered ≠ tested**; appearing in Site map or HTTP history proves neither thorough scanning nor valid coverage.

### 20.3. Never Attribute Manual BOLA Testing to Auto-Scanners

If an analyst tests A/B object IDs in Repeater and finds a leak, record `finding_origin=manual-authorization-test`. Never log `origin=BurpScanner` unless the scanner itself generated that alert with matching evidence.

## 21. Scan Settings, Active Testing, and Impact Controls

Burp Suite emits numerous probes during active scanning. Before automated scans or manual replays, enforce:
- Explicit permission on target.
- Isolated staging with synthetic data.
- Zero live payments, emails, or webhooks.
- Route, method, and role allowlists.
- Exclusions for dangerous operations.
- Input-vector bounds where supported.
- Request rate, concurrency, and total request budgets.
- Stop-on-error / side-effect policies.
- Least-privilege test accounts.
- Cleanup leases/TTLs and incident contacts.
- Documented limitations for skipped routes.

### 21.1. Example Operation Classification

| Operation | Auto-Scan Risk | Plan |
|---|---|---|
| `GET /api/products` | DB load / caching | Bounded targeted checks once verified read-only |
| `GET /api/orders/{id}` | Data privacy / BOLA | A/B auth oracles, bounded checks |
| `POST /api/orders` | Creates orders | Exclude generic active; fixture-backed integration tests |
| `POST /api/payments/charge` | Financial | Do not scan without mocks/approval |
| `POST /api/exports` | Queue fan-out | Mock worker + dedicated test |
| `DELETE /api/admin/users/{id}` | Destructive | Exclude from automated scans |
| `GET /logout` | Mutates session | Keep crawlers/replay away |
| `GET /api/health` | Low cost | Passive/bounded active within budget |

**HTTP GET does not guarantee zero side effects.** A poorly built GET might generate exports, churn caches, or trigger workflows.

### 21.2. "Scan Timeout" Does Not Replace Network Stops

If a CI runner cancels, a Burp DAST scan running externally can keep probing. Enforce:
- Official API cancellation where available.
- Gateway lease expiration cutting off traffic.
- Short TTLs on test credentials.
- Independent cleanup/reconcilers.
- Live monitoring of request rates and side effects.
- Escalation runbook to the service owner.

Genuine findings discovered before cancellation still require triage; **never use an aborted partial report to PASS a release**.

## 22. Hard Limits and Safety: Policy Lives Outside the Burp UI Too

Scan policies must be enforced across layers:

| Control | Where Enforced | What to Verify |
|---|---|---|
| Host/port allowlist | Trusted orchestrator + network | Zero calls to third parties |
| Route/method allowlist | Gateway / API proxy | Blocks writes / destructive endpoints |
| Request budget | Gateway / load balancer | Actual observed counts, not estimates |
| Rate/concurrency | Gateway + scan settings | Service stays healthy |
| Auth scope | Test identity provider | No admin or production credentials |
| Data isolation | Ephemeral staging | Zero access to real user data |
| External side effects | Mock payment/email/webhooks | Zero real external deliveries |
| Scanner cancel | Product API/console if supported | Scan ID genuinely stops |
| Runner cancellation | CI controls | No runaway background scan daemons |
| Cleanup | TTLs / reconcilers / owner tags | Zero leftover test assets post-scan |
| Report redaction | Secure processing pipeline | Zero leaked tokens/PII/HTTP bodies |
| Evidence provenance | Trusted registry / attestation | Matches image, run, config, and policy |

### 22.1. Stop Thresholds

Examples (calibrate to real baselines):
- Request count exceeds run budget.
- Sustained 5xx spike or p95 latency breaches threshold.
- Account lockouts or SSO login storms.
- DB connection pools or queue backlogs saturate.
- Any request hits an out-of-scope host or forbidden operation.
- Real payments, emails, or webhooks trigger.
- Unexpected writes appear.
- Scanner loses valid auth state.
- Target image changes mid-scan.
- Token/PII leakage detected in reports.

**A single request** can trigger an unacceptable incident even well below the request cap. On any safety breach: halt immediately, contain, preserve evidence, execute incident handling, and clean up—never finish a scan just for statistics.

## 23. Multi-Layered Quality Gates: DAST Outcomes Are Not Just "High Count = 0"

Release gates must evaluate at least three separate questions:
1. **Integrity gate:** did the right scan run against the right artifact, cover required scope, and yield a valid report?
2. **Governance/safety gate:** were scope, policy, identities, permissions, quotas, and exceptions properly approved?
3. **Finding gate:** do verified or pending-review findings breach release risk thresholds?

A build can have **0 High findings** while failing integrity (scanner never logged in) or failing safety (accidentally touched production).

### 23.1. Decision Matrix

| Integrity | Safety / Governance | Findings | Verdict |
|---|---|---|---|
| Complete / right scope | Pass | None blocking per policy | `PASS_WITH_SCOPE` |
| Complete / right scope | Pass | Blocking findings exist | `BLOCK_FINDINGS` |
| Partial / unknown | Pass or unknown | 0 visible | `BLOCK_INCOMPLETE` |
| Complete | Policy violated | Any | `BLOCK_POLICY_INTEGRITY` |
| Complete | Side effects / out-of-scope | Any | `SAFETY_INCIDENT_STOP` |
| Invalid report | Pass | Uncomputable | `BLOCK_INVALID_REPORT` |
| Auth never reached handlers | Pass | 0 visible | `BLOCK_AUTH_COVERAGE` |
| Complete | Pass | Unreviewed potentially blocking issue | `TRIAGE_PENDING` |
| Complete | Cleanup incomplete | Any | `BLOCK_CLEANUP_INCOMPLETE` |

**Having verified findings** and **halting release on incomplete scans** can occur simultaneously—preserve both signals. A scanner outage does not prove a vulnerability, nor does it certify the app is clean.

### 23.2. Gates Must Never Trust a PR-Supplied `pass=true` Flag

Trusted evaluators must pull from authoritative sources:
- API scan status from the official DAST platform.
- Scan/job/run ID mapped directly to the CI build.
- Target image digest from the deployment controller.
- Profile/scope revision from the trusted policy registry.
- Request counts and safety telemetry from the gateway.
- Normalized findings from a schema-validated parser.
- Triage and accepted-risk sign-offs from an independent authority.
- Cleanup verification from the reconciler.

Never trust a PR-editable JSON/YAML file claiming `approved=true` or `scan_complete=true`.

### 23.3. Can Quality Gates Use Manual Reports?

Yes—as a **human-controlled security sign-off gate**, distinct from automated scanner gates:
- Records reviewer and approver identities.
- Binds to exact report and target revision.
- Enforces retest SLAs and expiration.
- Rejects stale reports.
- Never masquerades as "automated per-PR scanning."

## 24. Separating "Observed Issue" from "Verified Issue"

Every Burp issue list needs structured triage:
1. Match the issue to target/source revision and scan mode.
2. Read the rule description and evidence.
3. Verify method/path, parameter, content type, and principal.
4. Inspect business behavior and source code when needed.
5. Reproduce using **safe fixtures/requests** within approved scope.
6. Classify `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `DUPLICATE`, or `INCONCLUSIVE`.
7. Record root cause and affected operations.
8. Assign impact, priority, owner, and SLA deadline.
9. Define remediation and retest oracle.
10. Have an independent reviewer arbitrate disagreements.

### 24.1. False Positive ≠ "Didn't Immediately Reproduce"

Failure to reproduce may stem from:
- Expired auth.
- Changed test data or feature flags.
- Different WAF/proxy blocking behavior.
- Altered browser context.
- Frontend-side parameter encoding.
- Post-login workflow state dependencies.
- Report belonging to an older image.
- Insufficient scanner evidence or a real flaw masked by compensating controls.

When uncertain, keep `INCONCLUSIVE` with a verification plan. Never mark missing evidence as FP simply to shrink issue counts.

### 24.2. Statuses Must Not Collapse into Binary True/False

| Status | Meaning | Gate Handling |
|---|---|---|
| `CONFIRMED` | Verified weakness | Enforced per risk priority and SLA |
| `FALSE_POSITIVE` | Evidence disproves rule on this path | Keep audit trail; test rules/adapters |
| `NOT_APPLICABLE` | Inapplicable to deployed artifact | Record assumptions; re-evaluate on changes |
| `DUPLICATE` | Same root cause as another issue | Link root cause; keep affected routes tracked |
| `INCONCLUSIVE` | Insufficient evidence either way | Triage pending, or block on potential high impact |
| `ACCEPTED_RISK` | Valid approval, expiry, and rationale | Honored per policy; never permanent |
| `REMEDIATED` | Root cause patched | Requires verified retest, not just "dev says fixed" |

### 24.3. "Accepted Risk" Is Not False Positive

A real flaw time-bound accepted by risk owners remains a **real flaw**. Changing it to FP corrupts precision metrics and breaks auditing when the exception expires.

## 25. Duplicate Findings: Normalize by Both Root Cause and Surface

A single "missing ownership check" bug can appear across:
- `GET /orders/{id}`.
- `GET /orders/{id}/export`.
- `GraphQL order(id:)`.
- Multiple principals.
- Both manual Repeater and scanner alerts.
- ZAP or API regression runs.

**Track two dimensions in parallel:**
- **Unique root causes** to drive fixes.
- **Affected entrypoints/roles** to verify blast radius and regressions.

Keeping only one generic line "BOLA vulnerability" risks fixing REST GET while leaving `/export` leaking.

### 25.1. Fingerprinting and Migration

A canonical fingerprint can combine:
- CWE / weakness class.
- Service / component / route template.
- Rule/query/source type.
- Root-cause code location.
- Parameter / input vector.
- Role / tenant context.
- Deployment scope.
- Reviewer mapping.

Never fingerprint purely by `URL + line number`—line numbers shift and URL queries may hold sensitive data. One bug spanning many URLs still needs multiple retest cases.

### 25.2. Never Drop Multi-Tool Evidence as "Duplicate Noise"

If Burp and ZAP both report missing `HttpOnly` on the same session cookie, that is **one issue** backed by **two evidence sources**. Retain both source refs after checking:
- Same cookie name, domain, and path?
- Same target image?
- Same auth route?
- Same proxy behavior?
- Same remediation owner?

If cookies or hosts differ, they remain **two distinct issues** despite identical rule titles.

## 26. Linking Burp with Semgrep, CodeQL, and ZAP Without Losing Context

Module `DEVSECOPS_SAST_DAST` combines source analysis with runtime behavior. A unified findings platform can ingest:
- **Semgrep**: source patterns/taint rules with locations.
- **CodeQL**: source-to-sink dataflow paths.
- **Burp**: HTTP evidence and manual/automated web findings per edition.
- **ZAP**: active/passive runtime alerts.
- **API regressions**: expected/actual role/object/state assertions.
- **SCA**: dependency CVE applicability.

### 26.1. Example Cross-Tool Weakness Mapping

A code path builds SQL from a request parameter:
- Semgrep flags `SearchRepository`.
- CodeQL traces source→sink from `SearchController` to the DB call.
- Burp Professional scanner/analyst flags runtime behavior on `GET /search`.
- ZAP may or may not raise a parallel alert.

Once verified, map all to one root cause `RC-SQL-001` while retaining:
- Each tool's raw finding ID.
- Scope, commit, and image digest.
- Evidence and confidence.
- Detected vs. undetected tools.
- Count of affected entrypoints.
- Retest ownership.

**Never score each alert as a separate vulnerability**, yet never delete secondary evidence after deduplicating.

### 26.2. When Burp Finds Issues SAST Misses

Example: missing runtime cookie flag stripped or omitted by a reverse proxy:
- Burp/ZAP observe the live `Set-Cookie` header.
- Backend source code does not control the final edge header.
- SAST can at best inspect config files.
- The fix lives in proxy/ingress config.

This showcases **DAST's unique value**, not SAST failure.

### 26.3. When SAST Finds Issues Burp Misses

CodeQL traces an unsafe source→sink inside a feature-flagged path disabled in staging. Burp never hits that path, yielding zero alerts. Record:
- Evidenced source finding.
- Runtime applicability unverified.
- DAST coverage gap due to feature flag.
- Remediation/test plan matching release plans.

**Never use a "clean Burp report" to dismiss an evidenced SAST finding.**

### 26.4. Avoiding Meaningless Combined Counts

If Burp reports 12 issues, ZAP 8, and Semgrep 25, never announce "45 vulnerabilities found." Those mix duplicates, FPs, distinct bug classes, and differing ground truths. Track instead:
- Unique confirmed root causes.
- Incremental coverage per technique.
- Unchecked critical risk classes.
- Triage and maintenance cost.
- Scan safety and reproducibility.

## 27. Protecting Reports: Redaction, Access Control, and Retention

DAST reports carry greater leakage risk than SAST findings because they capture **runtime HTTP traffic**.

### 27.1. Sensitive Content to Redact

- Authorization headers, session cookies, and CSRF tokens.
- API keys, login passwords, secrets, and refresh tokens.
- Customer names, emails, phones, addresses, and identifiers.
- Sensitive internal hostnames/paths per policy.
- Full request bodies holding business/private data.
- Raw response excerpts with account or financial data.
- Secret-bearing webhook URLs.
- Out-of-scope evidence (third-party sites, other tenants).

### 27.2. Data-Minimization Strategy

1. Capture only data required for the test oracle.
2. Use synthetic accounts/fixtures instead of real PII.
3. Redact raw logs before uploading to tickets.
4. Keep raw evidence inside restricted storage with short retention.
5. Separate broad-audience summaries from restricted private evidence.
6. Enforce project/need-to-know read ACLs.
7. Hash artifacts for integrity without leaking secrets inside visible checksum inputs.
8. Verify parsers/exporters don't accidentally persist raw HTTP from source artifacts.
9. Maintain deletion/revocation playbooks if a report leaks.
10. Log evidence custody and approvers for audits.

### 27.3. Simple Regex Redaction Is Insufficient

Tokens appear in:
- Mixed-case headers.
- `Set-Cookie` headers.
- Deeply nested JSON bodies.
- URL query strings and fragments.
- Multipart uploads.
- Encoded HTML reports.
- Base64 or escape sequences.

Use **schema-aware redaction** on structured data, backed by secret detectors, negative tests, and sampling audits. If safe redaction cannot be verified, **block uploading raw artifacts to low-trust systems**.

### 27.4. Protecting Report Integrity

- Compute artifact hashes post-export/redaction in trusted pipelines.
- Bind run ID, target artifact digest, and parser version.
- Protect against tampering.
- Keep raw restricted reports distinct from normalized/redacted reports.
- Block PRs from modifying severity or approval states via self-supplied files.
- Audit-log post-triage edits rather than overwriting original artifacts.

## 28. Report Ingestion: Size Caps, Hardened Parsers, and Hostile Content

A Burp report embeds **data returned by the tested application**—meaning HTTP payloads may contain attacker-controlled content. Ingestion pipelines must enforce:
- File and payload size limits.
- Strictly allowlisted formats.
- Clean separation of text, HTML, XML, and JSON.
- Zero `eval` or unsafe object deserialization.
- Never execute report HTML/JS inside privileged viewers.
- XML parsers with external entities disabled.
- Strict text sanitization before rendering in dashboards.
- Checks for malformed Unicode or encodings.
- Never auto-fetch URLs embedded inside evidence.
- Issue count and pagination bounds.
- Quarantine for invalid reports.

### 28.1. Never Let an Issue Title Become an Executed Command

An issue title or URL can carry shell metacharacters. Never:
- Concatenate unescaped into shell commands.
- Use uncanonicalized as filesystem paths.
- Inject via `innerHTML` into HTML dashboards.
- Concatenate into SQL queries.
- Emit raw into CSVs opened in spreadsheets.

**Treat all reports as untrusted input**, even from an official scanner, because embedded content originates from tested targets and requests.

### 28.2. Preserve Unknown Findings

When a parser encounters an unrecognized issue type:
- Retain the raw source record.
- Tag `UNMAPPED_RULE` or `REVIEW_REQUIRED`.
- Never silently drop the finding.
- Never return `count=0` on parser errors.
- Alert adapter/compatibility failure before the gate.
- Add regression fixtures before upgrading Burp versions or export formats.

## 29. Decision Records: Accountability and Approval Authority

A strong DAST report establishes **decisions and owners**, not merely an alert list.

| Role | Responsibility |
|---|---|
| Security analyst | Verify findings, record safe evidence, advise remediation |
| AppSec owner | Govern severity/triage/scan-quality policies |
| Service owner | Assess business impact, own fixes, confirm scope |
| Platform/CI owner | Manage pipelines, runners, secrets, provenance, cleanup |
| DAST platform admin | Manage API permissions, sites, and scan configurations |
| Risk approver | Approve time-bounded accepted risks within authority |
| Auditor | Inspect history, evidence provenance, and exceptions |

### 29.1. Separation of Duties to Prevent "Fixing the Gate Instead of the Code"

A developer opening a PR with a security bug must never be able to:
- Widen exclusions and mark the policy approved.
- Downgrade severity mappings.
- Self-approve accepted risks.
- Swap root scan IDs to reuse an old clean report.
- Edit scanner JSON outputs prior to ingestion.
- Grant scanner admin tokens to untrusted PR workflows.

Conversely, AppSec reviewing a report does not grant AppSec unilateral authority to accept business risk across every service. **Separate duties and maintain audit trails.**

### 29.2. Time-Bounded Exceptions

An accepted-risk record needs:
- Finding and root-cause IDs.
- Scope, environment, and affected artifact.
- Business impact and compensating controls.
- Distinct requester and authorized approver.
- Approval timestamp and expiration date.
- Re-open triggers (exposure changes, code edits, version upgrades).
- Retest/monitoring commitments.
- Link to the authoritative decision record.

Once expired, exceptions must stop turning gates green automatically.

## 30. Executive vs. Technical Reports Serve Different Readers

**Executive summaries** drive decisions:
- **Verified** issue counts by business priority.
- Remaining open risk classes.
- Key scope and coverage limitations.
- Remediation progress.
- Release readiness and residual risk.
- Decisions required and deadlines.

**Technical findings** drive fixes:
- Redacted HTTP requests/responses.
- Root cause and affected endpoints/roles.
- Verification oracles.
- CWE or technical categories.
- Controlled sandbox reproduction steps.
- Remediation guidance and code ownership.
- Retest status and commit refs.

### 30.1. Sample Executive Summary

> "Scoped staging assessment of `orders-api` under scope A confirmed three root causes: one object authorization flaw and two input-handling/configuration issues. One finding blocks release; two are scheduled for remediation under SLA. Payment and export POST operations fell outside generic active scanning and were verified via separate integration tests. Conclusions apply strictly to the tested image and roles listed in the appendix; three suspicions remain under review."

Figures are **training examples**, never real test outputs. Never write "25 issues" without clarifying whether that means 25 raw alerts or 25 verified root causes.

## 31. Post-Remediation Retesting: Proving the Root Cause Is Closed

A common mistake is **closing findings when a ticket moves to Done** without retesting.

### 31.1. Retest Workflow

1. Record the root cause and all affected operations.
2. Developer patches code, config, or proxy.
3. Build a new artifact with explicit commit and image identity.
4. Run unit/integration regression tests in CI.
5. Run DAST retesting in staging using identical oracles/scope (or formally updated scope).
6. Use valid test accounts and proper fixture state.
7. Verify **expected safe behavior** (e.g., A→A1 allowed, A→B2 denied).
8. Check all sibling entrypoints sharing the root cause.
9. Archive the new report linked to issue history.
10. Close the finding only after owner/reviewer sign-off.

### 31.2. Never Equate "Alert Disappeared" with "Fixed"

An alert vanishes whenever:
- Scanner lost authentication.
- The rule was turned off.
- The API route became unreachable.
- The input vector was excluded.
- Report parsing silently failed.
- A different image was scanned.
- The scan timed out early.
- Output filters hid lower severities.

Retesting therefore requires **coverage integrity and positive controls**. An empty report without proof the target endpoint ran **proves nothing about remediation**.

## 32. Offline Python Lab: Normalizing Reports Without Dropping Findings

This lab **reads no real Burp reports, calls no APIs, touches no network, and launches no scanners**. It uses an **internal training schema** to demonstrate:
- Rejecting schema-invalid reports.
- Never silently dropping issues missing IDs.
- Never mapping unknown severities to Low.
- Never counting duplicates as new root causes.
- Never counting false positives or inconclusive items as confirmed.
- Never treating an empty report lacking run metadata as valid.
- Computing totals for raw, confirmed, pending triage, and unique roots **post-validation**.

### 32.1. Internal Test Payload

```json
{
  "schema_version": "training-report-v1",
  "run_id": "dast-lab-29",
  "source": "Burp-reviewed-export",
  "issues": [
    {
      "id": "issue-1",
      "root_cause": "RC-1",
      "severity": "High",
      "verification": "CONFIRMED"
    },
    {
      "id": "issue-2",
      "root_cause": "RC-1",
      "severity": "High",
      "verification": "DUPLICATE"
    },
    {
      "id": "issue-3",
      "root_cause": "RC-2",
      "severity": "Medium",
      "verification": "INCONCLUSIVE"
    }
  ]
}
```

This **is not native Burp JSON**. Production adapters map licensed product exports into an internal schema and pair validation with independent scan-integrity gates.

### 32.2. Parse and Normalize Model

```python
# training_burp_report.py
# Python >= 3.10; standard library only.
from dataclasses import dataclass
import unittest


KNOWN_SEVERITIES = frozenset(
    {"High", "Medium", "Low", "Information"}
)
KNOWN_STATES = frozenset(
    {"CONFIRMED", "FALSE_POSITIVE", "DUPLICATE", "INCONCLUSIVE"}
)


@dataclass(frozen=True)
class Finding:
    issue_id: str
    root_cause: str
    raw_severity: str
    normalized_severity: str
    verification: str


@dataclass(frozen=True)
class ReportSummary:
    run_id: str
    raw_alerts: int
    confirmed_issue_records: int
    unique_confirmed_roots: int
    duplicate_records: int
    false_positive_records: int
    inconclusive_records: int
    unmapped_severities: int
    findings: tuple[Finding, ...]


def validate_report(payload: object) -> ReportSummary:
    if not isinstance(payload, dict):
        raise ValueError("report must be object")

    if payload.get("schema_version") != "training-report-v1":
        raise ValueError("unsupported internal schema")

    run_id = payload.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("missing run ID")

    raw_issues = payload.get("issues")
    if not isinstance(raw_issues, list):
        raise ValueError("missing issues list")

    findings: list[Finding] = []
    ids: set[str] = set()
    confirmed_roots: set[str] = set()

    for raw in raw_issues:
        if not isinstance(raw, dict):
            raise ValueError("issue must be object")

        issue_id = raw.get("id")
        root = raw.get("root_cause")
        severity = raw.get("severity")
        status = raw.get("verification")

        if not isinstance(issue_id, str) or not issue_id.strip():
            raise ValueError("issue without stable ID")

        if issue_id in ids:
            raise ValueError("duplicate issue ID")
        ids.add(issue_id)

        if not isinstance(root, str) or not root.strip():
            raise ValueError("missing root-cause mapping")

        if not isinstance(severity, str) or not severity.strip():
            raise ValueError("missing raw severity")

        if status not in KNOWN_STATES:
            raise ValueError("unknown verification state")

        normalized = (
            severity if severity in KNOWN_SEVERITIES else "UNMAPPED"
        )

        findings.append(Finding(
            issue_id, root, severity, normalized, status
        ))

        if status == "CONFIRMED":
            confirmed_roots.add(root)

    return ReportSummary(
        run_id=run_id,
        raw_alerts=len(findings),
        confirmed_issue_records=sum(
            x.verification == "CONFIRMED" for x in findings
        ),
        unique_confirmed_roots=len(confirmed_roots),
        duplicate_records=sum(
            x.verification == "DUPLICATE" for x in findings
        ),
        false_positive_records=sum(
            x.verification == "FALSE_POSITIVE" for x in findings
        ),
        inconclusive_records=sum(
            x.verification == "INCONCLUSIVE" for x in findings
        ),
        unmapped_severities=sum(
            x.normalized_severity == "UNMAPPED" for x in findings
        ),
        findings=tuple(findings),
    )


def issue(
    issue_id="i1", root="RC-1",
    severity="High", state="CONFIRMED",
):
    return {
        "id": issue_id,
        "root_cause": root,
        "severity": severity,
        "verification": state,
    }


def report(issues=None, run_id="run-1"):
    return {
        "schema_version": "training-report-v1",
        "run_id": run_id,
        "issues": [] if issues is None else issues,
    }


class ReportValidationTests(unittest.TestCase):
    def test_one_confirmed_finding(self):
        summary = validate_report(report([issue()]))
        self.assertEqual(summary.raw_alerts, 1)
        self.assertEqual(summary.unique_confirmed_roots, 1)

    def test_duplicate_does_not_add_root_cause(self):
        summary = validate_report(report([
            issue("i1", "RC-1", state="CONFIRMED"),
            issue("i2", "RC-1", state="DUPLICATE"),
        ]))
        self.assertEqual(summary.raw_alerts, 2)
        self.assertEqual(summary.unique_confirmed_roots, 1)
        self.assertEqual(summary.duplicate_records, 1)

    def test_two_confirmed_same_root_count_once(self):
        summary = validate_report(report([
            issue("i1", "RC-1"),
            issue("i2", "RC-1"),
        ]))
        self.assertEqual(summary.confirmed_issue_records, 2)
        self.assertEqual(summary.unique_confirmed_roots, 1)

    def test_false_positive_not_confirmed(self):
        summary = validate_report(report([
            issue(state="FALSE_POSITIVE"),
        ]))
        self.assertEqual(summary.unique_confirmed_roots, 0)
        self.assertEqual(summary.false_positive_records, 1)

    def test_inconclusive_not_confirmed(self):
        summary = validate_report(report([
            issue(state="INCONCLUSIVE"),
        ]))
        self.assertEqual(summary.unique_confirmed_roots, 0)
        self.assertEqual(summary.inconclusive_records, 1)

    def test_unmapped_severity_kept_for_review(self):
        summary = validate_report(report([
            issue(severity="VendorNewLevel"),
        ]))
        self.assertEqual(summary.unmapped_severities, 1)
        self.assertEqual(
            summary.findings[0].raw_severity, "VendorNewLevel"
        )
        self.assertEqual(
            summary.findings[0].normalized_severity, "UNMAPPED"
        )

    def test_reject_missing_issue_id(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(issue_id="")]))

    def test_reject_missing_root_cause(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(root="")]))

    def test_reject_missing_raw_severity(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(severity="")]))

    def test_reject_unknown_verification_status(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue(state="MAGIC_APPROVED")]))

    def test_reject_duplicate_issue_ids(self):
        with self.assertRaises(ValueError):
            validate_report(report([issue("same"), issue("same")]))

    def test_reject_missing_issues_field(self):
        with self.assertRaises(ValueError):
            validate_report({
                "schema_version": "training-report-v1",
                "run_id": "run-1",
            })

    def test_reject_wrong_schema(self):
        raw = report([issue()])
        raw["schema_version"] = "unknown"
        with self.assertRaises(ValueError):
            validate_report(raw)

    def test_reject_missing_run_id(self):
        with self.assertRaises(ValueError):
            validate_report(report(run_id=""))

    def test_reject_non_object_issue(self):
        with self.assertRaises(ValueError):
            validate_report(report(["invalid"]))

    def test_empty_issue_list_is_valid_structure_only(self):
        summary = validate_report(report([]))
        self.assertEqual(summary.raw_alerts, 0)
        # Completion and target coverage are checked by a separate gate.
        self.assertEqual(summary.unique_confirmed_roots, 0)


if __name__ == "__main__":
    unittest.main()
```

In a **private lab**, learners can run:

```bash
python -m unittest -v training_burp_report
```

**Do not execute code during STEP 4 authoring.** The suite models **16 test cases**, and the parser reads only the training schema—not native Burp XML/JSON. Production adapters require:
- Exact export schema specs for your edition/version.
- Hardened XML/JSON parsers and size caps.
- Mapping source issue IDs and evidence fields.
- Authenticated download and retention handling.
- Security review for unknown severities/statuses.
- Realistic root-cause matching.
- Independent scan/integrity gating.
- Unit/contract tests backed by sanitized genuine export fixtures.
- Pagination, duplicate, and incomplete API response handling.

### 32.3. Why `report([])` Does Not Mean a Clean Scan

`validate_report(report([]))` proves only that **the training input structure has an empty issues array**. It knows nothing about whether:
- The run actually started?
- The scanner edition supported scanning?
- Auth worked?
- Target scope was reached?
- All report pages downloaded?
- The tool timed out?
- Policies were tampered with?
- Suppressions applied?

That belongs to the **gate in the next lab**.

## 33. Offline Python Lab: Distinguishing Manual Sign-Off from Automated DAST Gates

The second lab computes **decisions over synthetic evidence**, calling no Burp APIs, creating no scans, and running no live CI.

Two explicit modes:
- `MANUAL`: omits API start/status checks yet **mandates human approval**, scope/evidence verification, and report integrity.
- `AUTOMATED`: mandates verified API capability, scan started, terminal success, coverage, and full report pagination.

### 33.1. Gate Function

```python
# training_burp_gate.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class Evidence:
    mode: str
    authorized: bool
    trusted_policy: bool
    correct_target: bool
    valid_report: bool
    evidence_redacted: bool
    scope_covered: bool
    cleanup_complete: bool
    safety_breach: bool
    blocking_findings: Optional[int]
    high_risk_review_pending: bool
    human_signoff: bool
    api_capability_verified: bool
    scan_started: bool
    terminal_scan_success: bool
    all_pages_downloaded: bool


def decision(e: Evidence) -> str:
    if e.safety_breach:
        return "SAFETY_INCIDENT_STOP"

    if not e.authorized or not e.trusted_policy:
        return "BLOCK_GOVERNANCE"

    if not e.correct_target:
        return "BLOCK_TARGET_MISMATCH"

    if e.mode not in {"MANUAL", "AUTOMATED"}:
        return "BLOCK_UNKNOWN_MODE"

    if e.mode == "AUTOMATED":
        if not e.api_capability_verified:
            return "BLOCK_UNSUPPORTED_AUTOMATION"
        if not e.scan_started or not e.terminal_scan_success:
            return "BLOCK_SCAN_INCOMPLETE"
        if not e.all_pages_downloaded:
            return "BLOCK_REPORT_INCOMPLETE"

    if e.mode == "MANUAL" and not e.human_signoff:
        return "BLOCK_HUMAN_SIGNOFF_REQUIRED"

    if not e.scope_covered:
        return "BLOCK_SCOPE_COVERAGE"

    if not e.valid_report or not e.evidence_redacted:
        return "BLOCK_REPORT_INTEGRITY"

    if e.blocking_findings is None or e.blocking_findings < 0:
        return "BLOCK_UNKNOWN_FINDINGS"

    if e.high_risk_review_pending:
        return "TRIAGE_PENDING"

    if not e.cleanup_complete:
        return "BLOCK_CLEANUP_INCOMPLETE"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    if e.mode == "MANUAL":
        return "HUMAN_APPROVED_WITH_SCOPE"

    return "AUTOMATED_PASS_WITH_VERIFIED_SCOPE"


def valid_evidence(**changes) -> Evidence:
    fields = dict(
        mode="AUTOMATED",
        authorized=True,
        trusted_policy=True,
        correct_target=True,
        valid_report=True,
        evidence_redacted=True,
        scope_covered=True,
        cleanup_complete=True,
        safety_breach=False,
        blocking_findings=0,
        high_risk_review_pending=False,
        human_signoff=False,
        api_capability_verified=True,
        scan_started=True,
        terminal_scan_success=True,
        all_pages_downloaded=True,
    )
    fields.update(changes)
    return Evidence(**fields)


class BurpGateTests(unittest.TestCase):
    def test_complete_automated_can_pass(self):
        self.assertEqual(
            decision(valid_evidence()),
            "AUTOMATED_PASS_WITH_VERIFIED_SCOPE",
        )

    def test_manual_with_signoff_can_approve(self):
        e = valid_evidence(
            mode="MANUAL", human_signoff=True,
            api_capability_verified=False,
            scan_started=False, terminal_scan_success=False,
            all_pages_downloaded=False,
        )
        self.assertEqual(decision(e), "HUMAN_APPROVED_WITH_SCOPE")

    def test_manual_without_signoff_blocks(self):
        self.assertEqual(
            decision(valid_evidence(mode="MANUAL", human_signoff=False)),
            "BLOCK_HUMAN_SIGNOFF_REQUIRED",
        )

    def test_auto_without_api_capability_blocks(self):
        self.assertEqual(
            decision(valid_evidence(api_capability_verified=False)),
            "BLOCK_UNSUPPORTED_AUTOMATION",
        )

    def test_auto_submitted_but_not_complete_blocks(self):
        self.assertEqual(
            decision(valid_evidence(terminal_scan_success=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_auto_not_started_blocks(self):
        self.assertEqual(
            decision(valid_evidence(scan_started=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_report_pagination_incomplete_blocks(self):
        self.assertEqual(
            decision(valid_evidence(all_pages_downloaded=False)),
            "BLOCK_REPORT_INCOMPLETE",
        )

    def test_wrong_target_blocks(self):
        self.assertEqual(
            decision(valid_evidence(correct_target=False)),
            "BLOCK_TARGET_MISMATCH",
        )

    def test_unauthorized_scope_blocks(self):
        self.assertEqual(
            decision(valid_evidence(authorized=False)),
            "BLOCK_GOVERNANCE",
        )

    def test_untrusted_policy_blocks(self):
        self.assertEqual(
            decision(valid_evidence(trusted_policy=False)),
            "BLOCK_GOVERNANCE",
        )

    def test_safety_incident_always_stops(self):
        self.assertEqual(
            decision(valid_evidence(safety_breach=True)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_invalid_report_blocks(self):
        self.assertEqual(
            decision(valid_evidence(valid_report=False)),
            "BLOCK_REPORT_INTEGRITY",
        )

    def test_unredacted_evidence_blocks(self):
        self.assertEqual(
            decision(valid_evidence(evidence_redacted=False)),
            "BLOCK_REPORT_INTEGRITY",
        )

    def test_scope_missing_blocks(self):
        self.assertEqual(
            decision(valid_evidence(scope_covered=False)),
            "BLOCK_SCOPE_COVERAGE",
        )

    def test_unknown_findings_not_zero(self):
        self.assertEqual(
            decision(valid_evidence(blocking_findings=None)),
            "BLOCK_UNKNOWN_FINDINGS",
        )

    def test_negative_count_invalid(self):
        self.assertEqual(
            decision(valid_evidence(blocking_findings=-1)),
            "BLOCK_UNKNOWN_FINDINGS",
        )

    def test_pending_review_is_not_pass(self):
        self.assertEqual(
            decision(valid_evidence(high_risk_review_pending=True)),
            "TRIAGE_PENDING",
        )

    def test_cleanup_incomplete_blocks(self):
        self.assertEqual(
            decision(valid_evidence(cleanup_complete=False)),
            "BLOCK_CLEANUP_INCOMPLETE",
        )

    def test_confirmed_blocking_findings_block(self):
        self.assertEqual(
            decision(valid_evidence(blocking_findings=2)),
            "BLOCK_FINDINGS",
        )

    def test_unknown_mode_rejected(self):
        self.assertEqual(
            decision(valid_evidence(mode="UNKNOWN")),
            "BLOCK_UNKNOWN_MODE",
        )


if __name__ == "__main__":
    unittest.main()
```

In a private lab:
```bash
python -m unittest -v training_burp_gate
```

**These tests were not executed during STEP 4.** The snippet holds **20 synthetic tests** with dummy inputs. It is **insufficient as a production security gate** because raw booleans could be spoofed by a PR. In real deployments, a trusted evaluator verifies:
- Human approval from an authoritative system.
- API capability and scan status from the exact product edition.
- Target identity from the deployment controller.
- Full report pagination from the API.
- Reached scope via authenticated healthchecks and scan telemetry.
- Data redaction from a trusted sanitizer.
- Safety from gateway/monitoring controls.
- Cleanup from the orchestrator/reconciler.
- Finding reviews from an audited source.

### 33.2. Precedence and Real-World Policies

Here `SAFETY_INCIDENT_STOP` precedes other checks. In real operations, **one run can fail multiple conditions simultaneously**. Maintain a `blocking_reasons[]` array capturing all failures:
- Safety incidents.
- Auth/scope gaps.
- Incomplete scans.
- Findings.
- Cleanup failures.

A single return string illustrates top-level routing rather than replacing full audit logs.

## 34. Unit Tests Are Not Burp API Integration Tests

The two labs prove only that:
- Adapters never silently discard records.
- Unknown statuses never turn into PASS.
- Manual workflows aren't mislabeled automated.
- Report pagination must finish.
- Wrong targets or failed scope never pass.

They **do not** prove:
- Real Burp DAST APIs use any assumed endpoints.
- Real scanners cover the right methods/roles.
- Infrastructure deployed the right target image.
- Native XML/JSON reports parse cleanly.
- CI runners protect secrets safely.
- Gateway stops and cleanups work.
- Positive/negative DAST fixtures catch real bugs.
- Production rate limits won't be breached.
- Licenses or scan quotas suffice.

Before enabling live CI gates, build **contract tests using sanitized native exports and sandbox APIs**, followed by staging integration tests.

## 35. Versioned Adapter Verification Checklist for Burp DAST

| Item | Verify Against Your Exact Product Release | How to Test |
|---|---|---|
| Authentication | API key/session/role scheme | Sandbox token scope |
| Target creation | Official endpoint and payload | Create dummy staging target |
| Start scan | Return status and job ID | Submit canary scan |
| Get status | Terminal states and errors | Complete/fail/cancel fixtures |
| Poll limits | `Retry-After` and rate limits | 429 mock, backoff test |
| Export findings | Format, pagination, field semantics | Sanitized native reports |
| Scan provenance | Target/site/build metadata | Cross-check CI image |
| Cancel | Supported operations and permissions | Controlled early-stop sandbox |
| Report consistency | Issue counts and duplicates | Compare UI vs. API/pages |
| Webhooks (if any) | Signatures, replay, ordering | Negative signature tests |
| Config changes | Settings and rule policy versions | Trusted registry diff |
| Retention | Report lifecycle and deletion | Verify policy and ACLs |
| API version upgrades | Backward compatibility | Golden fixtures and rollout |
| Failed request handling | 4xx/5xx/timeout parsing | Fault injection in test adapter |

### 35.1. An Anti-Pattern

> "If the API errors out, the pipeline reuses yesterday's report so deployments aren't blocked."

Extremely dangerous. Yesterday's report may reflect **different code, different identities, or different scope**. If an API outage cannot recover within budget, emit **ANALYSIS_INCOMPLETE/REVIEW** subject to an independent release exception rather than silently reusing stale reports.

### 35.2. Controlled Result Caching

You can cache **raw artifacts** for review or trending, yet a gate may reuse cached outputs only when:
- Target image, build, scope, policy, and run identity match identically.
- Cache integrity and expiry are verified.
- Policy explicitly authorizes reuse.
- No stateful changes invalidated the results.
- Approvers understand no fresh scan ran.

For dynamic DAST, **"same source commit" does not guarantee "identical runtime configuration"**; proxies, feature flags, and test data may have shifted.

## 36. Scenarios A–H: Common Reporting Mistakes

### A. Professional Exports 40 Issues; Management Says "40 Vulnerabilities"

An HTML report lists 40 issues: 15 duplicate paths, 8 not-applicable after review, and 5 inconclusive.

**Resolution:** Preserve raw count (40) alongside unique root causes; separate `CONFIRMED`, `FP`, `NA`, `DUPLICATE`, and `INCONCLUSIVE`. Report verified counts and limitations. Never delete HTML rows down to "12" and lose raw provenance.

### B. Community Edition Presented as "Scanned the Entire Site"

An analyst ran Proxy and Repeater on four requests and exported notes.

**Resolution:** Report this accurately as a **manual security assessment** of four operations, not automated site-wide scanning. Valuable findings remain valid, yet represent capabilities, methods, and coverage honestly.

### C. XML Export Parses as 0 Issues

A newer Burp version changed XML tags/namespaces, so an old adapter reads zero hits.

**Resolution:** Emit `INVALID_REPORT_SCHEMA` or `PARSER_INCOMPATIBLE`. Never return `[]` as "clean"; preserve raw files, update the adapter, and test with sanitized native fixtures.

### D. Evidence Leaks the Analyst's Session Cookie

A report goes out in a multi-team ticket with unredacted cookies.

**Resolution:** Restrict access immediately, revoke/rotate tokens/sessions if needed, run incident/privacy steps, publish a redacted report, and audit who accessed it. Never fix formatting quietly and pretend nothing happened.

### E. High Scanner Issue Fails to Reproduce Immediately

The issue shows request/response evidence, yet staging deployed a new image and sessions expired.

**Resolution:** Mark `INCONCLUSIVE` until tested against the matching build/state or sufficient evidence—never auto-mark FP. Retain target identity and follow-up ownership.

### F. Confirmed Finding Lacks a CWE Mapping

A report proves sensitive data exposure without an exact CWE mapping.

**Resolution:** Retain the finding and impact; CWE is supplementary metadata, not a prerequisite for a real vulnerability. Never invent an inaccurate CWE just to silence parser warnings.

### G. Burp and ZAP Both Flag a Missing Cookie Flag

Both tools checked the same route, cookie, and image, finding `Set-Cookie` missing `HttpOnly`.

**Resolution:** Likely one root cause with two evidence trails. Keep both source IDs, verify cookie scope and image before deduplicating, and retest the response post-fix.

### H. Manual API Finding Labeled `origin=automated-scan`

An analyst used Repeater with users A and B to prove BOLA; no scanner alert existed.

**Resolution:** Fix attribution to manual API authorization testing. It remains a valid finding given a sound oracle, without artificially inflating automated Burp Scanner true-positive counts.

## 37. Scenarios I–P: Common CI/CD Integration Mistakes

### I. Scan Creation API Returns HTTP 201; Pipeline Immediately PASSes

CI treats the scan submission HTTP response as completion success.

**Assessment:** `SUBMITTED != COMPLETED`. Wait for terminal status, validation, coverage, findings, and cleanup.

### J. Missing Start-Scan API Replaced by GUI Macros

A fragile GUI macro clicks the wrong tab, hits production, and exports an old report.

**Assessment:** Never acceptable as supported API/CI integration. Assess actual edition/license capabilities, use manual sign-offs or a supported DAST orchestration platform, and enforce safety/provenance controls.

### K. Scan Times Out Yet Parser Still Extracts Partial Issues

Three verified findings exist while only 10% of routes finished scanning.

**Assessment:** Retain all three findings for triage, yet mark the overall scan verdict `ANALYSIS_INCOMPLETE`. Having findings never makes coverage complete.

### L. CI Downloads Page 1 of Issues, Missing Page 2

The API paginates at 100 records; the wrapper reads page 1, sees zero Highs, and passes.

**Assessment:** `REPORT_INCOMPLETE`, never PASS. Honor API pagination, cross-check total/page counts, and unit-test the adapter.

### M. New Scan Job Maps to an Old Image

Pipeline deploys image Y yet queries `latestReport`, pulling image X's results.

**Assessment:** `TARGET_MISMATCH`. Bind scan IDs, deployment digests, and run IDs explicitly; never rely on mutable `latest` pointers.

### N. Two CI Reruns Spawn Concurrent Scans

Both use the same test account, exhaust request quotas, and lock out the session.

**Assessment:** Enforce idempotency, durable leases, target locks, concurrency caps, and cleanup; if auth broke, void coverage.

### O. Burp DAST API Returns 429; Script Keeps Retrying `start_scan`

Every timeout makes the client submit another job or partially register one, causing a scan storm.

**Assessment:** Separate `start_scan` vs. `get_status` retries with idempotency/reconciliation. Honor rate limits instead of retrying endlessly.

### P. Gate Reads "High" Severity Yet Ignores Unreviewed FP Backlogs

An unverified High issue is treated by scripts either as automatically confirmed or downgraded to Low for lack of confidence.

**Assessment:** Enforce a triage policy: `review pending`, blocking potential high-risk items until verified. Keep raw tool severity/confidence intact rather than forcing unsupported verdicts.

## 38. Scenarios Q–X: Scope, Risk, and Governance Pitfalls

### Q. Scanning Exclusively as Admin for "Full Coverage"

Admin roles expose delete/refund actions where active probes cause severe side effects.

**Assessment:** Use least-privilege role-specific runs, explicit allowlists, mocked integrations, and request budgets. Never take admin shortcuts.

### R. DAST Reports 0 Alerts Due to Broken Auth

Every API request redirected to login while the scanner still reported terminal completion.

**Assessment:** Terminal completion does not guarantee **required authenticated coverage**. Emit `AUTH_COVERAGE_GAP`—never PASS.

### S. PR Lowers Policy Risk Thresholds to Reduce Blocks

The code author edits threshold mappings and marks the PR "approved."

**Assessment:** `BLOCK_POLICY_INTEGRITY`. Store policies/approvals in trusted registries governed by independent AppSec/risk approvers.

### T. HTML Report Loads an External Image Reference

Opening the report makes the reviewer's browser contact an out-of-scope or external host.

**Assessment:** Serve static/sanitized reports through restricted viewers/CSPs blocking remote resources; treat report payloads as untrusted.

### U. Expired Accepted Risk Keeps Suppressing Issues

A 1-month risk acceptance silently keeps hiding a real flaw 3 months later.

**Assessment:** Enforce expiration and re-approval; keep issue and owner visible without mislabeling accepted risks as false positives.

### V. DAST Report Leaks Headers from Out-of-Scope Tenant B

Exported from a shared working session or overly broad Proxy history.

**Assessment:** Privacy/scope incident. Purge/redact out-of-scope data per audit procedures, trace the source project/session, and enforce account isolation.

### W. Issue Vanishes Because the API Became Unreachable

Post-release, the endpoint returns `404` under a toggled feature flag rather than fixed logic—ready to flip back on later.

**Assessment:** Distinguish not-reachable from remediated; track scope, release intent, source fixes, and feature flags rather than closing root causes unconditionally.

### X. SAST Finds Unsafe Source Path; Burp Misses It

Route wasn't deployed to staging yet or scanner lacked auth.

**Assessment:** Keep the SAST finding and record a DAST applicability/coverage gap. Never cite a "clean" Burp run to dismiss source evidence.

## 39. Practice Exercise: Designing Reporting and CI for `orders-api`

An organization operates:
- Java/Spring Boot backend with PostgreSQL.
- Web/API frontend behind a gateway managing cookies/headers.
- Buyer, support, and admin roles across tenants A and B.
- Authorized staging with synthetic data.
- Mocked payment, email, and export workers.
- CI running Semgrep and CodeQL.
- AppSec holding Burp Suite Professional.
- Platform team evaluating Burp Suite DAST for orchestration.

### 39.1. Test Opportunities

| ID | Test Objective | Appropriate Method | Constraint |
|---|---|---|---|
| O1 | Login cookie flags | Burp/ZAP passive HTTP checks | Never log real cookies |
| O2 | Reflected search input | Source review + controlled DAST | Search rate budget |
| O3 | SQL query dataflow | Semgrep/CodeQL + integration tests | Never test harmful payloads in prod |
| O4 | Buyer A reads B2's order | Burp manual / API authz test | Positive A1 and B2 ownership controls |
| O5 | Admin deletes user | Source / mocked integration | Never generic active scan |
| O6 | Cross-tenant export job | Worker/API regressions | Fake queue/data |
| O7 | Outbound URL SSRF | SAST + fake outbound fixture | Egress blocks |
| O8 | CORS configuration | Burp/ZAP runtime observation | Origin policy review |
| O9 | Weak auth session lifecycle | Controlled manual / integration | Account lockout caps |
| O10 | Vulnerable library CVE | SCA/SBOM | Dependency applicability |
| O11 | Production-only feature flag | Source/config review | Staging not representative |
| O12 | BOLA remediation check | API regressions + reviewed retest | Identical role/object/tenant oracles |

### 39.2. Two Edition Scenarios

**Case A — Professional Only:**
- Analyst writes the test plan.
- Scanner runs supervised where edition/licensing supports, narrowly scoped.
- Analyst verifies findings and exports supported report formats.
- CI requires **human-approved report sign-off** bound to the exact release.
- Reporting automation processes exports and files tickets—**never faking a create-scan API**.

**Case B — Licensed Burp Suite DAST API Available:**
- CI deploys staging and records build identity.
- Trusted runner triggers scans from an approved scan config.
- Polls API, downloads results, checks pagination and schemas.
- Proves coverage, auth health, and scan integrity.
- Normalizes/triages issues against risk gates.
- Cleans up, revokes credentials, and records gate decisions.

### 39.3. Learner Tasks

1. Build a capability table for your available edition.
2. Draft `scope` covering hosts, roles, methods, routes, and exclusions.
3. Classify manual vs. automated checks across O1–O12.
4. Design executive and technical report sections.
5. Define a normalized schema tracking severity, confidence, and verification status.
6. Write rules preventing schema parse failures from turning into "0 issues."
7. Define an API orchestration contract without fabricating vendor endpoints.
8. Design how scan IDs bind to CI builds/image digests.
9. Design retries/idempotency and timeouts/stops.
10. Define quality gates separating integrity, governance, and findings.
11. Design HTTP request/response redaction.
12. Explain overlaps and gaps across Burp, ZAP, and SAST.
13. Design an accepted-risk workflow with approvers and expirations.
14. Write a retest plan for O4 and O12.
15. Specify fallback handling when scanner licenses or APIs are unavailable.
16. Produce a decision record and one-page limitations summary.

### 39.4. Reference Answers

- O1/O8 require runtime Burp/ZAP evidence; source hints exist yet proxies modify final headers.
- O2 suits controlled DAST in read-only staging while inspecting exact sinks/contexts.
- O3 favors SAST/queries and integration tests before active DAST probes.
- O4/O6/O12 require business oracles across users, tenants, and states via manual Burp or API tests.
- O5 must avoid generic active scans; use sandbox integration tests.
- O7 requires egress isolation, never firing unapproved internet callbacks.
- O9 risks account lockouts; bound attempts and use synthetic users.
- O10 belongs to SCA/SBOM rather than DAST scanners.
- O11 cannot be claimed covered by staging DAST when flags run only in production.
- With Professional, CI waits for **human sign-off**, never imaginary vendor automation.
- With DAST APIs, verify **exact capability, status, and schema** for your version/license.
- Untested cases must stay explicitly logged—never marked TN or "issue-free."

## 40. Report Completeness Checklist Before Handoff

| Category | Must Verify | Failure If Missing |
|---|---|---|
| Product | Edition, version, and license confirmed | Wrong automation path selected |
| Scope | Targets, allowlists, methods, roles, tenants | Unknown what was actually tested |
| Version | Source commit, image digest, config | Report unlinked to release |
| Authorization | Scope approval and test identities | Invalid test |
| Scan status | Terminal state / manual sign-off | Incomplete job |
| Coverage | Reached/tested ops, auth health | Misleading zero findings |
| Report | Valid format and all records/pages | Dropped issues |
| Triage | Accurate TP/FP/inconclusive/NA/duplicate labels | Inflated raw counts |
| Risk | Reviewed priority and impact | Misused raw tool labels |
| Evidence | Redacted HTTP snippets and oracles | Leaks or irreproducibility |
| Findings | Root cause, owner, remediation | Unactionable |
| Safety | Zero destructive or external effects | DAST incident |
| Cleanup | Leases, tokens, fixtures reconciled | Residual risk |
| Governance | Policy revision, approvals, expiries | Self-approval |
| Retest | Fixed build + affected routes retested | Premature closure |
| Limitations | Unscanned operations and unknowns stated | Overstated claims |

### 40.1. Handling Incomplete Checklists

Never discard surfaced findings. A **report incomplete** state means **you cannot certify a clean or full release**, yet confirmed bugs still require owners and fixes. Publish **partial findings with explicit caveats** rather than faking a complete report.

## 41. Decision Record Template for Reporting and Automation

A decision record captures **what was proved, what wasn't, and conditions for relying on results**. The template below **is neither a Burp native API schema nor a GitHub Actions workflow**, merely an internal structure for tickets and CI audits.

```yaml
# Internal decision record; all values are illustrative only.
burp_dast_reporting_decision:
  document_revision: "training-v1"
  decision_id: "DAST-REPORT-029"
  state: "DRAFT_NOT_APPROVED"
  service: "synthetic-orders-api"

  tool:
    product: "Burp Suite"
    edition: "RECORD_ACTUAL_EDITION"
    version: "RECORD_ACTUAL_VERSION"
    api_or_ci_capability: "NOT_VERIFIED"
    supported_export_formats: []
    license_permission_verified: false

  target:
    environment: "isolated-staging"
    source_commit: "RECORD_ACTUAL_COMMIT"
    image_digest: "RECORD_ACTUAL_DIGEST"
    host_allowlist: ["staging.example.test"]
    policy_revision: "RECORD_TRUSTED_POLICY"
    authorization_ticket: "RECORD_APPROVED_TICKET"

  methodology:
    workflow: "MANUAL_OR_AUTOMATED_AFTER_VERIFICATION"
    scan_id: "NOT_SUBMITTED"
    manual_reviewer: "NOT_ASSIGNED"
    active_scan_allowed: false
    credentials: "synthetic-only"
    required_operations: []
    reached_operations: []
    excluded_operations:
      - operation: "POST /api/payments/charge"
        reason: "financial-side-effect"
        replacement_test: "fake-gateway-integration-test"

  execution:
    scan_started: false
    scan_terminal_complete: false
    auth_healthcheck_passed: false
    report_exported: false
    pagination_complete: false
    report_schema_valid: false
    raw_report_digest: null
    scanner_errors: ["NOT_EXECUTED"]
    coverage_gaps: ["NOT_ASSESSED"]

  triage:
    raw_issues: null
    confirmed_unique_roots: null
    false_positives: null
    duplicate_records: null
    inconclusive: null
    accepted_risks: []
    blocking_findings: null
    reviewed_by: "NOT_ASSIGNED"

  governance:
    data_redaction_verified: false
    source_permissions_verified: false
    policy_approved_by: "PENDING"
    release_risk_approver: "PENDING"
    exception_expiry_checked: false

  cleanup:
    temporary_credentials_revoked: false
    staging_resources_reconciled: false
    report_retention_policy: "NOT_APPLIED"

  decision:
    integrity: "NOT_VERIFIED"
    safety: "NOT_VERIFIED"
    findings: "NOT_EVALUATED"
    outcome: "BLOCK_INCOMPLETE"
    scope_limitation: "No Burp scan has run in this example"
```

Why leave fields `false`, `null`, or `PENDING`? Because **no live scanner executed inside this lesson**. Never distribute a pre-filled "scan passed" mock report as training evidence.

### 41.1. Two Separate Approvals Must Stay Distinct

- **Approval to scan:** permits tools/analysts to send scoped traffic safely to a target.
- **Approval to accept risk / release:** permits shipping despite residual findings or coverage gaps per policy.

Someone authorized to approve scanning is not automatically authorized to accept business risk for vulnerabilities. An analyst signing off on report accuracy is not automatically authorized to waive security flaws.

### 41.2. Release Reports Need Two Independent Statuses

- **Technical completeness:** how thoroughly did scanners, reports, coverage, and evidence finish within scope?
- **Risk acceptance:** do remaining issues meet release policy and approvals?

If technical completeness fails, you cannot "compensate" by lowering issue counts. If risk acceptance is missing, even a technically complete report may block release.

## 42. End-of-Lesson Self-Check Questions

1. Why doesn't a Burp HTML report showing 0 issues prove an app is secure?
2. How do Burp Suite Community, Professional, and Burp Suite DAST differ in scan automation?
3. Why can't one universal "headless scan" command work across all editions?
4. When an analyst finds BOLA via Repeater, what `finding_origin` should be logged?
5. Why doesn't submitting a DAST scan count as completed?
6. What should CI do if a status API is missing or returns an unfamiliar terminal state?
7. Why isn't a valid report export proof of full coverage?
8. Does a High-confidence issue automatically become CVSS Critical?
9. How does an accepted risk differ from a false positive?
10. Why is a parser returning `[]` on unparseable XML dangerous?
11. Why verify pagination when fetching issues via API?
12. How do you bind a report to an immutable image digest?
13. Why isn't "same commit" enough to reuse old DAST results?
14. When does CI require human sign-off?
15. If manual/DAST Burp and ZAP both report a missing cookie flag, how should issues be counted?
16. Can a CodeQL source issue stay valid even if Burp DAST reports clean?
17. How should findings lacking CWE mappings be handled?
18. Why avoid attaching full HTTP history to tickets?
19. Can a PR-edited JSON file claiming `approved=true` be trusted?
20. Whose approval is needed to extend an accepted-risk expiration?
21. If a timed-out scan still surfaced a real finding, what happens to that finding?
22. Why can't Burp and Semgrep be compared by raw alert counts?
23. How should non-scannable payment operations be tested instead?
24. Is falling back to yesterday's report on CI errors a valid pattern?
25. Why must reports distinguish manual from automated findings?
26. Does retesting and seeing an "issue disappear" suffice to close a vulnerability?
27. How can DAST evidence introduce CSV/HTML/XML security bugs?
28. If data redaction isn't done yet, can a report be uploaded "temporarily" for reviewers?

### 42.1. Reference Answers

1. The tool may not have run properly, auth/scope may have missed, or reports failed; absence of evidence isn't proof of safety.
2. Community is primarily manual, Professional adds desktop scanner/analyst workflows, and DAST supports enterprise orchestration per product/API/license.
3. APIs, CLIs, and entitlements differ; never fabricate unsupported endpoints or features.
4. `manual-authorization-test`, preserving evidence and scanner provenance if any.
5. Submission only creates the job; terminal status and coverage must follow.
6. Return `INCOMPLETE/REVIEW`, never PASS.
7. A valid export might cover only a single route.
8. No; business impact and proper scoring vectors are needed.
9. Accepted risk is an approved real flaw; FP is a disproved alert.
10. It turns broken parsing into a false-green zero-findings gate.
11. Prevents silently dropping issues on subsequent pages and missing incomplete reports.
12. Bind scan/run IDs via deployment controller and CI metadata.
13. Runtime proxies, configs, data, and feature flags may differ.
14. Whenever workflows are manual/assisted without trusted automated completion.
15. One root cause if same cookie/route/image, keeping both evidence sources.
16. Yes; Burp may have missed the path or a disabled feature.
17. Retain the finding, mark CWE unknown for review, and never fabricate labels.
18. Leaks credentials, PII, and out-of-scope data while increasing retention risk.
19. No; verify against a trusted approval registry.
20. Authorized risk approver with explicit expiry and audit trail.
21. Keep it for triage while recording the scan as incomplete—never report clean.
22. Different techniques, scopes, duplicates, and ground truths.
23. Integration tests using mock payment gateways and business oracles, plus isolated manual checks if needed.
24. No, unless strict reuse policy verifies identical artifacts, scope, and freshness.
25. Accurately represents tool capabilities and finding provenance.
26. No; confirm auth, coverage, and positive controls on the fixed build.
27. Embedded HTML/JS, XML external entities, CSV formulas, and malicious URLs.
28. No; enforce redaction and restricted storage upfront.

## 43. Handoff and CI/CD Integration Checklist

### A. Before Using Burp

- [ ] Verified actual product, edition, version, and license.
- [ ] Verified supported Burp Scanner and report/export capabilities.
- [ ] Verified whether **start/status/export APIs** exist rather than assuming from branding.
- [ ] Obtained target authorization and scope.
- [ ] Approved versioned scan policies and rules.
- [ ] Prepared staging test accounts, synthetic data, and fake integrations.
- [ ] Built operation inventories and side-effect exclusions.
- [ ] Defined request, rate, and concurrency budgets plus kill switches.
- [ ] Assigned owners and rollback/cleanup plans.
- [ ] Prohibited running automated active scans without authorization.

### B. When Creating Reports

- [ ] Bound report to exact project/session, commit, image, and target.
- [ ] Separated manual vs. scanner origins and scan completion status.
- [ ] Attached redacted HTTP evidence.
- [ ] Kept raw severity/confidence separate from reviewed priority.
- [ ] Recorded CWE/categories where substantiated.
- [ ] Identified root causes and affected operations.
- [ ] Applied accurate `FP`/`duplicate`/`not-applicable`/`inconclusive` labels.
- [ ] Documented scope coverage, roles/tenants, and untested routes.
- [ ] Assigned remediation owners, fix guidance, and retest oracles.
- [ ] Excluded raw cookies, tokens, and PII from tickets.
- [ ] Verified report formats, source metadata, digests, and retention rules.
- [ ] Stated limitations clearly without claiming "all vulnerabilities eliminated."

### C. When Processing Machine-Readable Reports

- [ ] Used formats/schemas matching the exact running edition/version.
- [ ] Configured parsers to fail/flag review on errors rather than returning empty lists.
- [ ] Prevented unknown severities from downgrading silently.
- [ ] Enforced file size, encoding, schema, and pagination checks.
- [ ] Enabled XML entity, HTML sanitization, and CSV formula defenses per format.
- [ ] Stored raw sources separately from normalized models.
- [ ] Maintained versioned parsers/adapters tested against fixture contracts.
- [ ] Deduplicated by reviewed root cause without erasing affected routes.
- [ ] Preserved source finding IDs for traceability.
- [ ] Blocked PR-edited result files from acting as gate authorities.

### D. When Automating in CI/CD

- [ ] Verified edition, API capability, and license.
- [ ] Enforced trusted target and policy registries.
- [ ] Prevented PRs from altering target hosts, risk thresholds, or approvals.
- [ ] Bound build/image digests directly to scan IDs.
- [ ] Enforced durable run IDs, idempotency, and concurrency limits.
- [ ] Never equated scan submission with scan completion.
- [ ] Implemented polling/webhooks with deadlines, backoff, and error handling.
- [ ] Required terminal success + full coverage + complete reports.
- [ ] Verified auth healthchecks and reached mandatory operations.
- [ ] Enforced independent safety and out-of-scope checks.
- [ ] Blocked invalid, partial, or unknown reports from passing.
- [ ] Automated cleanup, credential revocation, and lease reconciliation.
- [ ] Split quality gates into integrity, governance, and findings layers.
- [ ] Enforced human sign-off properly for manual workflows.
- [ ] Enforced approvers and expirations on accepted risks.
- [ ] Retested fixes on the exact new build rather than reusing stale reports.

### E. When Coordinating Multiple Tools

- [ ] Kept Semgrep/CodeQL source contexts and severity mappings distinct.
- [ ] Paired Burp/ZAP runtime issues with clear HTTP contexts and scan coverage.
- [ ] Never summed raw alerts across tools into a single vulnerability count.
- [ ] Tested BOLA and business logic with dedicated role/object/state oracles.
- [ ] Assigned dependency CVEs to SCA rather than Burp Scanner.
- [ ] Linked source→runtime evidence for shared root causes.
- [ ] Tracked critical unchecked risk classes explicitly.
- [ ] Assigned owners to maintain rules, queries, and scanner adapters.
- [ ] Defined re-evaluation triggers when tech stacks or APIs change.

## 44. Summary: Align Reporting and Automation with Real Tool Capabilities

- **Burp Suite does not expose identical APIs or features across all editions.** Community and Professional excel at manual and analyst-led work; Burp Suite DAST requires verifying capabilities and licenses before orchestrating automated pipelines.
- **Reports hold value only when tied to the exact artifact, scope, identity, methodology, scan status, evidence, and reviewer**—not merely an HTML file or raw issue count.
- **Raw severity/confidence never replace risk decisions**; true/false positives, duplicates, not-applicable items, and inconclusive findings require evidenced triage.
- **Reporting automation differs from scanning automation.** Automatically parsing XML/HTML/JSON exports does not prove a scanner launched automatically.
- **Scan submitted never equals scan completed.** DAST pipelines require terminal status, full pagination, target provenance, auth coverage, and report validation.
- **CI/CD gates must fail closed** on wrong builds, incomplete scans, untrusted policies, unknown severities, data leaks, or failed cleanups.
- **Burp findings integrate smoothly with ZAP, Semgrep, CodeQL, and API regressions** when preserving origins, scope, and root-cause mappings.
- **Zero issues inside tested scope is not a clean bill of health everywhere.** Always record limitations.
- **Effective programs rely on owners, permissions, remediation, and retesting**, not stopping once a report exports.
- **The strongest pipeline is one genuinely supported by your edition—reproducible, evidenced, safe, and cost-aligned**—never an unverified promise of "full automation."
