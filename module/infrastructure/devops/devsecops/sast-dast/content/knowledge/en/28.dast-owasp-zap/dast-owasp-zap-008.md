# Automating Preparation, Discovery, Scanning, and Reporting

Using OWASP ZAP manually once might spot a missing security header on a test webpage. Yet bringing ZAP into CI/CD requires teams to answer much more: **is the staging app ready, can test accounts log in, is the spider staying in scope, has the passive scan queue finished, is active scanning authorized, has the report stripped sensitive data, and does the job exit code accurately reflect scan quality?**

If automated with a single command—"open ZAP, scan, export HTML"—the system may generate a polished-looking report covering only the login page; or conversely, send state-mutating requests to a payment API. A sound DAST pipeline coordinates **preparation → discovery → scanning → waiting for completion → evaluation → reporting → cleanup and evidence handoff**, with explicit checkpoints.

The lesson **"Automating Preparation, Discovery, Scanning, and Reporting"** belongs to the **DAST with ZAP** chapter of module **DEVSECOPS_SAST_DAST**. It connects the **ZAP Automation Framework** and packaged scans to SAST/DAST tool selection, reading and verifying findings, handling false alerts, and integrating checks into CI/CD alongside **Semgrep and CodeQL**.

**After this lesson, you can:**

1. Design a conditional ZAP pipeline with **impact controls**.
2. Distinguish **Baseline Scan, Full Scan, API Scan, and Automation Framework**, selecting the right mode for PRs, staging, and scheduled runs.
3. Define application scope via **Contexts, URLs, and include/exclude regexes**, avoiding unauthorized hosts/routes.
4. Prepare staging, synthetic data, test identities, reset capability, and auth-health checks.
5. Automate discovery with **Traditional Spider, AJAX/Client Spider** when appropriate, and controlled OpenAPI/GraphQL imports.
6. Configure **passive scans, queue waiting, and approved active scans**, separating scan termination from sufficient coverage.
7. Author YAML plans with ZAP Automation Framework jobs and validate plans before execution.
8. Export HTML/JSON/other reports using authorized tools while **minimizing raw requests/responses holding cookies/tokens**.
9. Interpret exit codes and enforce quality gates covering **scan integrity, security findings, and publication safety**.
10. Record provenance/canonical findings, verify false positives, manage backlogs, and track full/PR scans.
11. Debug common failures like all-401s, 0 URLs, login loops, API schema mismatches, scan timeouts, and empty reports.
12. Complete a Spring Boot + SPA/REST API lab using a safety checklist and controlled test matrix.

> **Mandatory safety conditions:** Scan only assets and environments with **written/authorized permission**. Examples use `*.example.test` for synthetic hosts. Never run active scans against production, real users, or third-party APIs. **Spiders** still issue real requests and can follow links/actions causing side effects if the app is poorly designed; "passive scan" means analysis rules do not inject attack payloads—**not that companion discovery steps cause zero impact**.

## 1. Automated DAST Tests a Running Application Build

**SAST** tools like Semgrep/CodeQL analyze source and source–sink paths without a live endpoint. **DAST** tools like ZAP observe requests/responses, sessions, runtime headers, and pages/APIs **actually accessed**.

In DAST, result completeness depends on:

- **Artifact:** the image/deployment digest or build actually running on staging.
- **URL/Context:** in-scope origins, paths, methods, and route templates.
- **Identity:** anonymous, buyer, support, admin, or synthetic accounts with proper roles.
- **State:** seeded test entities, workflow steps 1/2/3, feature flags, and session lifecycles.
- **Discovery:** routes observed by ZAP's spider/importer/proxy traffic.
- **Scan policy:** passive/active rules, thresholds, request budgets, add-on versions.
- **Evidence:** controlled request outcomes, tool diagnostics, reports, and execution status.
- **Timing:** whether staging changed/redeployed mid-scan.

A scan with **0 alerts** proves zero absence of bugs if ZAP saw only `/login`. A scan returning 20 alerts likewise does not prove 20 independent bugs; they may be duplicates, false positives, or one misconfiguration echoed across many URLs.

### Standard Processing Chain

```mermaid
flowchart LR
    A["Scope + staging approval"] --> B["Health + fixtures + credentials"]
    B --> C["Context + auth verification"]
    C --> D["API import / spiders / browser journeys"]
    D --> E["Passive queue wait"]
    E --> F{"Active authorization granted?"}
    F -->|No| H["No active scan"]
    F -->|Yes| G["Scoped active scan + limits"]
    G --> H
    H --> I["Validate scan integrity + findings"]
    I --> J["Restricted report + safe summary"]
    J --> K["Quality gate + remediation"]
    K --> L["Reset fixtures + archive metadata"]
```

**Never jump automatically from step E to G just because "full scan gives better coverage."** That requires separate approval, side-effect controls, and exact scope.

## 2. Four Assurance Layers of a ZAP Pipeline

| Layer | Question | When Unmet |
|---|---|---|
| **Authorization & safety** | Are host/route/method and scan mode authorized? | **Do not run**, report `UNAUTHORIZED_SCOPE` |
| **Execution health** | Did app, auth, spider, passive queue, and reporting finish validly? | `SCAN_FAILED` / `SCAN_INCOMPLETE` |
| **Coverage & evidence** | Were required operations/roles/states reached with evidence? | `COVERAGE_GAP`; never announce "clean" |
| **Security policy & publication** | Are there new verified policy-violating findings? Is the report safe to share? | `BLOCK` / `REVIEW_REQUIRED` / `PUBLICATION_BLOCKED` |

**Important distinction:** A scanner failure does not mean zero findings. A report containing only tool errors must be treated as an **operational investigation item**, not a security PASS.

### Three Contrasting Examples

- `0 alerts + 42/42 required operations + healthy auth + drained passive queue`: can achieve **PASS_WITHIN_SCOPE**, depending on policy and bug classes tested.
- `0 alerts + 401 responses only`: **SCAN_INCOMPLETE** because protected routes went unverified.
- `5 high-risk alerts + healthy scanner`: needs triage; only confirmed policy-violating findings drive grounded blocking decisions rather than treating every alert as exploitable.

## 3. Choosing Automation Mode: Packaged Scans or Automation Framework?

OWASP ZAP ships container-packaged scan scripts alongside the **Automation Framework** orchestrating multi-step YAML jobs. Exact support and options vary by release/add-on; check the examples below against your pinned image.

| Mode | Typical Behavior | Best Fit | Key Caution |
|---|---|---|---|
| **ZAP Baseline Scan** (`zap-baseline.py`) | Time-bounded spider, wait for passive scan, export report | Smoke/post-deploy, authorized PR staging | Spider **still sends requests**, route coverage is limited |
| **ZAP Full Scan** (`zap-full-scan.py`) | Spider and **active scan** after discovery | Isolated, approved lab/staging | Generates potentially impactful requests, longer runtime |
| **ZAP API Scan** (`zap-api-scan.py`) | Uses OpenAPI/SOAP/GraphQL definitions and active-scans APIs | Fixture-backed staging APIs with active approval | **Active by default**, not passive; safe-mode option varies by version |
| **Automation Framework (AF)** (`-autorun`) | YAML `env` + ordered `jobs` | Multi-step, repeatable, gated DAST programs | Must design scope/auth/job order/reports/exitStatus |
| **ZAP API/Daemon** | Orchestrator calls ZAP control APIs | Systems needing custom integration | API keys, network exposure, polling, cleanup |
| **Manual-assisted ZAP** | Investigating findings and replaying business flows | Triage, hard-to-automate workflows | Does not replace automated baselines |

Per official guidance, Baseline Scan uses spider and passive rules; Full Scan runs active tests; API Scan typically runs API-oriented active scans. Thus **never run default API Scan on a side-effect-heavy PR environment** merely because it says "API-only." Check safe mode and configs first.

### Tiered Recommendations

- **Pre-merge PR:** Semgrep/CodeQL SAST, unit/API security tests, smoke/passive DAST on preview/staging when ready.
- **Post-staging deploy:** context/auth health, contract import, bounded spider, passive wait, report, no active by default.
- **Scheduled approved window:** multi-role full discovery; active scan limited to approved services, paths, and methods.
- **Release candidate:** aggregate scan health, freshness, confirmed findings, waivers, and coverage gaps; active scanning is not necessarily required during production promotion.

## 4. Preparing Staging: The Anchor for Everything Downstream

Never start with `zap.sh` before knowing the target is ready. A stable workflow needs a **preflight** step.

### Environment Checklist

1. **Exact deployment:** image digest, commit SHA, release candidate, and config version.
2. **Environment isolation:** dedicated testing staging/lab sharing no production DBs/payments/SMTP.
3. **Test identities:** anonymous, buyer-A, buyer-B, test support; exact roles and tenants.
4. **Fixture reset:** pre/post-run creation and cleanup of orders/users/demo objects.
5. **Non-destructive integrations:** emails, webhooks, SMS, billing, ERP safely mocked/redirected.
6. **Rate budget:** approved max requests, rate, concurrency, timeout, and schedule.
7. **Target allowlist:** one or a few explicit hosts/paths, never whole domains or the Internet.
8. **Egress firewall:** containers/runners physically prevented from reaching unauthorized hosts, even on redirects.
9. **Health endpoints:** app returns a clear, stable response.
10. **Authorization proof:** ticket/approval record naming scan mode, scope, owner, and window.
11. **Artifact output:** restricted directory with right permissions; no tokens printed to shared logs.
12. **Ownership:** clear owners for scan failures, triage, and gate decisions.

**Never store real cookies/tokens in committed YAML**; fetch credentials from CI secret stores with least privilege and short TTLs. Never rely on one admin account and assume buyer-protected endpoints are covered.

### Observing Health Without Probing Exploits

In an authorized environment, preflight may call only a service-provided health/test-safe endpoint:

```bash
# LAB ONLY: staging.example.test is an illustrative host.
# This is a health check only, not a vulnerability scan.
curl --fail --silent --show-error \
  --max-time 10 \
  https://staging.example.test/health
```

`curl` returning 200 does not guarantee API auth/sessions work. Follow with an **ALLOW control** using a test identity after seeding fixtures, without printing tokens to CI logs.

## 5. Defining Scope via Context Before Discovery

In ZAP, a **Context** groups URLs belonging to one web application to attach scope, authentication, sessions, and users. In Automation Framework, `env.contexts` defines context names, URLs, and include/exclude regexes.

### Intentional Scope Example

```yaml
env:
  contexts:
    - name: orders-staging
      urls:
        - https://staging.example.test
      includePaths:
        - '^https://staging\.example\.test/(?:api/orders|api/catalog|health)(?:[/?].*)?$'
      excludePaths:
        - '^https://staging\.example\.test/(?:logout|admin/delete|payments/charge)(?:[/?].*)?$'
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true
```

**This is an illustrative plan snippet, not an absolute barrier.** Whether target URLs, context regexes, and spider/imported URLs actually match must be tested on your real ZAP version. Regexes evaluate **full URLs**, usually needing escaped domain dots; consider origins, schemes, paths, and queries. Root `/` or login URIs may not match the example include above and must be added when auth/browser journeys require them.

### Common Scope Gaps

- Regex matches `orders` in path without locking host, accidentally matching other origins.
- Using `.*` across all subdomains when one subdomain is third-party.
- Importing OpenAPI whose `servers` points to production.
- Spider following external `Location` redirects to live OAuth/payments.
- GraphQL introspection/schemas exposing unauthorized endpoints.
- AJAX Spider clicking logout/delete or spawning bulk objects.
- Defining `includePaths` while another command runs without attaching the context.
- Container having unrestricted Internet egress, trusting app-level filters alone.

**Defense in depth:** Context filters **plus** allowlisted network egress **plus** policy reviews/monitoring. Exclude regexes do not replace approvals or impact controls.

## 6. Data Preparation: Fixtures, Owners, and Resets

ZAP cannot tell synthetic data from real data or which API deletes assets. A dedicated **seed/reset contract** makes tests repeatable:

| Step | Data | Control |
|---|---|---|
| Create tenant fixture | `TEST_T1` | Non-production tenant |
| Create buyer-A/B | Two test accounts with distinct permissions | Secret store and TTL |
| Create order `order-A-001` | Owner buyer-A | Known existing ID |
| Create order `order-B-001` | Owner buyer-B | Negative control |
| Configure mocks | Payments/email/webhooks | No external delivery |
| Record deployment | Digest + config version | Do not scan mid-rollout |
| Run allow/deny smoke | A reads own order, B denied | Separate auth from authZ |
| Teardown | Delete test objects or rollback DB snapshot | Leave unrelated data untouched |

**Avoid issuing arbitrary POST/DELETE requests just to boost coverage.** API importers may generate or execute contract requests; a schema describing a mutating operation does not make it safe. Include only reviewed operations in approved profiles.

### Invariant of a Scan Run

> Upon completion (whether PASS or FAIL), non-fixture data remains unchanged; external systems receive zero side effects; test accounts remain unlocked; and zero new credentials are written to artifacts.

Without a way to verify this invariant, active DAST does not belong in an automated pipeline.

## 7. Structure of the ZAP Automation Framework

Automation Framework (AF) organizes a YAML file into **environment** and a list of **jobs executing top-to-bottom**. Add-ons can contribute extra job types depending on ZAP version.

### Conceptual Skeleton

```yaml
env:
  contexts:
    - name: orders-staging
      urls: [https://staging.example.test]
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: spider
    parameters:
      context: orders-staging
      maxDuration: 2

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: risk-confidence-html
      reportDir: /zap/wrk/restricted-output
      reportFile: passive-report.html

  - type: exitStatus
    parameters:
      warnLevel: Medium
      errorLevel: High
```

**This plan targets a hypothetical app** and requires verifying add-ons/report templates, filesystem mounts, URL health, and network scope before running. There is no `activeScan` in this plan, yet `spider` sends real requests. `warnLevel` and `errorLevel` in the final job express **alert exit-status thresholds**, not organizational triage rules for confirmed findings.

### Jobs and Purposes

| Job | Purpose | Typical Placement |
|---|---|---|
| `passiveScan-config` | Sets passive rule policy | Before traffic generation |
| `requestor` | Sends curated/fixture requests | Preflight/ensuring routes are touched |
| `spider` | Traditional link/form crawling | Bounded rapid discovery |
| `spiderAjax` or `spiderClient` | Crawls JS apps via browser/client | When SPAs exceed traditional spider coverage |
| `openapi`, `graphql` | Imports API definitions/operations | Before scans and coverage checks |
| `passiveScan-wait` | Waits on passive rule queue | After traffic-generating jobs |
| `activeScan` | Generates active test requests | **Only after approval**, policy/scope-bounded |
| `report` | Renders reports via installed templates | After discovery and passive/active completion |
| `exitStatus` | Sets process exit code from alerts/conditions | End of plan |
| `alertFilter`, `replacer` | Adjusts alerts or requests appropriately | Before affected jobs |
| `script`/other jobs | Extensions per approved add-on | Only with matching version and permissions |

**Ordering matters:** placing `passiveScan-wait` before spider/API import is wrong; if additional traffic fires after waiting, wait again. Placing alert filters after alerts are generated may not alter prior alerts depending on behavior—verify on your pinned version.

## 8. Separating App Config, Scan Policy, and CI Gate

A single YAML file should not simultaneously act as **scope approval**, **test suite**, **result report**, and **release policy**.

### Three Configuration Layers

1. **ZAP plan:** Contexts, URLs, scanner settings, jobs, report files, thresholds.
2. **Test inventory:** Expected endpoints/operations, roles, fixture IDs, required response assertions.
3. **Policy gate:** Health requirements, confirmed new high/critical blockers, time-bound accepted risks, publication safety.

For instance, the gate should read a **CI-issued scan manifest** instead of trusting a file edited by a PR author:

```yaml
# Organizational CONCEPTUAL schema; not ZAP AF config.
scan_manifest:
  scan_id: DAST-ZAP-008-LAB
  artifact: approved-staging-digest
  zap_image_digest: pinned-image-digest
  zap_addons: approved-addon-list
  plan_ref: reviewed-plan-commit
  context: orders-staging
  identities: [anonymous, buyer-A, buyer-B]
  expected_operations: 18
  observed_operations: PENDING
  auth_health: PENDING
  passive_queue_drained: PENDING
  active_authorization: NOT_GRANTED
  scan_status: PENDING
  raw_report_location: restricted
  public_summary_status: BLOCKED_UNTIL_SANITIZED
```

**Never fill `PASS` merely because a command exited 0.** `expected_operations` comes from an owner-managed inventory; `observed_operations` comes from evidence-backed requests/responses. Scan manifests used for gating should be signed or write-protected.

## 9. Authenticated Scanning: More Than Entering Username/Password

Requests reaching protected APIs need a genuinely valid identity/session. Required setup:

- Authentication method: form, JSON, HTTP, browser-based, script/custom, or OAuth/OIDC as supported by ZAP version.
- Session management: cookies, headers/bearers, re-authentication, rotation/refresh.
- Verification: reliable **logged-in / logged-out** indicators or a status-check endpoint.
- User contexts: buyer-A, buyer-B, support; no session mixing.
- Authorization oracle: which user is **allowed** which action on which object.
- Fixture state: buyer-A's object exists before negative testing.
- Token secrecy: never leave raw bearers/cookies in committed plans or reports.
- Failure behavior: login redirects/`401` must trigger **AUTH_FAILURE/SCAN_INCOMPLETE** if protected routes are required.

### Browser-Based Authentication Snippet

```yaml
# AF snippet for staging/lab, only after verifying add-on and flow.
env:
  contexts:
    - name: orders-staging
      urls:
        - https://staging.example.test
      authentication:
        method: browser
        parameters:
          loginPageUrl: https://staging.example.test/login
        verification:
          method: autodetect
      sessionManagement:
        method: autodetect
      users:
        - name: buyer-A
          credentials:
            username: '${ZAP_TEST_USER}'
            password: '${ZAP_TEST_PASSWORD}'
```

The `${ZAP_TEST_USER}` variable uses **Automation Framework variable syntax** injected from the environment. Never hardcode real secrets. Browser-based auth may require specific add-ons/browser drivers, and `autodetect` is not guaranteed to succeed on every SSO/CAPTCHA/MFA flow. Always verify login signals, sessions, and real protected requests.

### Why Test ALLOW Before DENY?

A cross-owner test returning `401` might happen because buyer-B's token expired. It **does not prove** the API denied buyer-A's object by policy. You need:

1. Buyer-A reads own object (`ALLOW control`).
2. Buyer-B reads own object or another protected API (`session alive`).
3. Buyer-B requests A's object and receives DENY per contract.
4. Responses/side effects leak no A data.
5. All requests hit seeded fixtures on the same deployment.

Generic ZAP cannot infer every business authorization policy. You need an API/test harness driven by a permission matrix; ZAP contributes traffic and supplementary alerts.

## 10. Surface Discovery: Traditional Spider, AJAX/Client Spider, Contract Import

**Discovery coverage** is DAST's gateway: untouched endpoints generally skip passive inspection and lack inputs for active scanning.

| Mechanism | Best Fit | Limitations |
|---|---|---|
| **Traditional Spider** | HTML links/forms and URL patterns | Misses JS-dependent navigation |
| **AJAX Spider** | SPA/JS UI paths triggered via browser | Requires browser/driver, can click side-effect actions |
| **Client Spider** (if add-on present) | Modern client-side app navigation | Needs setup, version/add-on checks, and reachability tests |
| **OpenAPI import** | REST API definitions and request schemas | Specs may omit workflows, per-op auth, and input examples |
| **GraphQL import** | Query/mutation/field space | Does not cover per-resolver business policies |
| **Proxy via manual/API tests** | Specific oracle-backed business flows | Covers only executed journeys |

### Choose by Architecture, Not "Deep Scan"

- Spring MVC SSR: start with traditional spider.
- React SPA: add browser/Client Spider or Playwright journeys to exercise routes.
- JSON-only REST API: prefer OpenAPI import and auth-context requestor/API tests.
- Single-endpoint GraphQL: measure **operations and fields**, not URL count.
- WebSocket/gRPC: use separate add-on/protocol harnesses; never assume standard ZAP profiles cover every message.

### Discovery Bounds

- Set `maxDuration`, `maxDepth`/crawler caps, request caps, and egress budgets.
- Avoid infinite pagination/calendars/search-term loops.
- Never crawl logout, delete, transfer, or payment endpoints.
- Separate "read-only" HTTP GETs from poorly designed GET endpoints with side effects.
- Never let browser spiders click "submit order" on live-like data.
- Log mandatory routes/operations unseen by the browser.

## 11. Safe OpenAPI Import: Server URLs, Methods, Schemas

ZAP supports importing OpenAPI from URLs or files via add-ons. Automation Framework includes an `openapi` job with options like `apiFile`, `apiUrl`, `targetUrl`, and `context` depending on installed version.

### Sample Fragment Importing a Synthetic Spec

```yaml
jobs:
  - type: openapi
    parameters:
      context: orders-staging
      apiFile: /zap/wrk/openapi-safe.yaml
      targetUrl: https://staging.example.test
      maxMessages: 20
```

**This is not an instruction to "run every operation safely."** Review specs with mutating/sensitive operations trimmed, verify server URL overrides, and inspect real messages. In some import modes, `maxMessages` is a soft limit because redirects expand counts; it **never replaces** network egress restrictions.

### Sources of False Coverage

- Repo OpenAPI `servers` pointing to production.
- Contract listing `POST /payments/charge` while the test account holds real permission.
- Missing valid JSON examples causing widespread `400` responses.
- Endpoints needing prior object creation returning `404`/`409` on direct import.
- APIs using OAuth2 client credentials while ZAP lacks a valid token.
- Counting one `/graphql` URL as one API operation despite dozens of resolvers.
- APIs having `/v1` and `/v2` while only one spec imports.
- Source-generated OpenAPI drifting out of sync with the scanned deployment.

### Measuring API Coverage

Use **HTTP method + normalized path template + identity + workflow state**:

```text
GET /api/orders/{id} @buyer-A, existing owned order
GET /api/orders/{id} @buyer-B, existing cross-owner order
POST /api/orders   @buyer-A, synthetic fixture only
GET /api/catalog    @anonymous, public content
```

A `200` on an arbitrary URL does not substitute for testing the right actor and object. Conversely, widespread `401/404`s signal setup failure rather than valid `DENY` outcomes.

## 12. Passive Scanning: No Attack Payloads, Yet Needs Valid Traffic

**Passive rules** analyze requests/responses ZAP observed; typically they do not emit active attack payloads. They detect signals around cookies, headers, information disclosure, reflection, or configuration.

### Example Rule Groups Needing Triage

| Group | Example Detection | Must Verify |
|---|---|---|
| Security headers | Missing `X-Content-Type-Options`, CSP/anti-framing | Response type, protection policy, browser context |
| Cookie flags | Cookie lacking `Secure`/`HttpOnly`/`SameSite` | Whether cookie carries a session, scheme/domain/path |
| Cache control | Sensitive response lacking clear cache policy | PII/credentials vs. public asset? |
| Information disclosure | Stack traces/debug errors/version headers | What actually leaked and to whom |
| Reflected input | Input string echoed in response | Whether HTML/attribute/JS context autoescapes |
| Mixed content | HTTP resource on HTTPS page | Actual endpoint, CSP/mixed-content policies |
| CORS responses | Header allowing unexpected origin | Browser accessibility, credentials, server auth |

**A passive alert does not automatically prove an exploitable vulnerability.** For instance, a public static page missing `Cache-Control: no-store` differs completely from a personal profile cached in a shared cache.

### Actually Waiting for the Passive Queue to Drain

```yaml
jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 30

  # Must be followed by valid traffic-generating steps:
  - type: spider
    parameters:
      context: orders-staging
      maxDuration: 2

  - type: passiveScan-wait
    parameters:
      maxDuration: 5
```

`passiveScan-wait`'s `maxDuration` is measured in **minutes** per job documentation, unlike `env.parameters.maxDuration` (whole-plan duration) which may use **seconds**. Never mix up units across jobs. If the queue fails to drain before timeout, mark incomplete rather than assuming zero alerts.

## 13. Active Scanning: Only After Separate Approval

**Active Scan** sends probing test requests that can alter application state, generate load, or trigger side effects. For systems handling payments, orders, user management, or email/webhooks, the risk goes well beyond performance.

### Non-Negotiable Prerequisites

- Scope/permission explicitly authorizes **active** and specifies allowed hosts/paths.
- Isolated staging or dedicated lab.
- Rollback/cleanup-capable test fixtures.
- Zero calls to production DBs, payments, SMS, or real email.
- Zero requests to out-of-scope hosts even via redirects/SSRF behavior.
- Intentional allowlists/blocklists in place.
- Limits on duration, concurrency, throughput, and request budget.
- Kill switch/mitigation ready if health degrades.
- On-call owner authorized to halt the job.
- Scan rules/attack strength/thresholds reviewed.
- Raw request/response reports stored in a restricted store.
- Abnormal termination criteria and FAIL-path cleanup defined.

### Active Scan Config Snippet — Excluded from Default Plans

```yaml
# ADD ONLY AFTER RECEIVING ACTIVE-SCAN APPROVAL.
# Sample snippet does NOT guarantee safe scanning by itself.
jobs:
  - type: activeScan
    parameters:
      context: orders-staging
      url: https://staging.example.test/api/catalog
      maxScanDurationInMins: 10
```

Actual parameter choices (including scan policy/attack strength/threading/max duration) **must match your approved ZAP version and add-ons**. Never treat scanning `/api/catalog` in an example as blanket permission for arbitrary endpoints. Validate with `-autocheck` first and enforce network controls. If `activeScan` is unauthorized, **omit the job completely** rather than keeping it toggled manually and risking accidents.

### Why Does "Passive Only" Still Need Scope?

Because spiders/importers/browsers generate real traffic that can hit mutating routes or unauthorized origins. Even a misconfigured discovery stage in a pipeline can corrupt data. **Safe-by-default** must govern the whole chain, not only active rules.

## 14. Building a Passive-Only Automation Framework Plan for Staging

Below is a **plan template close to Automation Framework syntax** adaptable for a lab. It intentionally omits `activeScan`, hardcodes no credentials, and targets only hypothetical URLs.

```yaml
# zap-passive-plan.yaml - LAB ONLY, adapt to your authorized app.
env:
  contexts:
    - name: orders-staging
      urls:
        - https://staging.example.test
      includePaths:
        - '^https://staging\.example\.test/(?:health|api/catalog)(?:[/?].*)?$'
      excludePaths:
        - '^https://staging\.example\.test/(?:logout|payments|admin)(?:[/?].*)?$'

  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true
    maxDuration: 600

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 25

  - type: spider
    parameters:
      context: orders-staging
      url: https://staging.example.test/api/catalog
      maxDuration: 2
      maxDepth: 3

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: risk-confidence-html
      reportDir: /zap/wrk/restricted-output
      reportFile: zap-passive-report.html
      reportTitle: "Authorized Staging Passive Review"
      displayReport: false

  - type: exitStatus
    parameters:
      warnLevel: Medium
      errorLevel: High
```

### Notable Points

- `urls` sets the context origin; `includePaths` and `excludePaths` constrain via regex.
- `failOnError` and `continueOnFailure` define job error behavior.
- Plan-wide `maxDuration` is not a cap on request counts.
- `passiveScan-config` runs before `spider` so policies apply prior to traffic.
- `spider` has time and depth limits.
- `passiveScan-wait` runs after `spider` and before `report`.
- `reportDir` must exist/be writable inside the container and readable only by authorized staff.
- `exitStatus` sets exit thresholds on ZAP alerts; **it does not replace organizational triage and quality gates**.

### What This Example Does Not Prove

- Authenticated API operations: the plan uses no credentials and fits only in-scope **public/safe endpoints**.
- JSON-only API discovery: Traditional Spider finds very little without HTML links.
- Full coverage: two hypothetical paths do not represent every business operation.
- Version compatibility: add-ons, AF schemas, templates, and options must be verified.
- Network safety: Context regexes never replace egress firewalls.
- Report sanitization: raw HTML reports can hold details and must **never be published directly**.

## 15. Validating Plans, Running Headless, and Exporting Reports

Automation Framework provides CLI options such as `-autocheck` to validate plans, `-autorun` to execute, and `-autogenmin`/`-autogenmax` to generate templates. Always validate before sending traffic.

### Example with Installed ZAP

```bash
# Run on a CI/lab machine with compatible ZAP CLI installed.
# -autocheck checks tool-level config syntax; it does not prove
# target/credentials/scan policy are safe in reality.
./zap.sh -cmd -autocheck zap-passive-plan.yaml

# EXECUTE ONLY after scope approval and network allowlisting.
./zap.sh -cmd -autorun zap-passive-plan.yaml
```

`-cmd` runs headless without opening a GUI and exits once jobs finish, fitting CI. When debugging, you can open the UI with proper authorization to inspect Context/Sites/History without touching production.

### Container Images and Mounts

```bash
# POSIX shell, inside lab dir holding plan and restricted-output.
# Never use these paths to scan unauthorized URLs.
docker run --rm \
  -v "$(pwd):/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autocheck /zap/wrk/zap-passive-plan.yaml
```

`stable` is convenient for labs yet **insufficient for reproducible production CI** because mutable tags shift to new images. Production pipelines must pin image digests/versions per supply-chain policy, record add-on versions, and verify network and file permissions. Docker bind mounts on `/zap/wrk` can write sensitive details to the host; use dedicated directories with tight permissions.

### Do Not Mistake `autocheck` for "Scan Completed"

Syntax validation does not confirm:

- Staging app is running.
- Host is reachable through network policies.
- Context URLs match live routes.
- Credentials logged in.
- Spider discovered operations.
- Passive queue drained.
- Output reports were created.
- Security gate PASSED.

You need **an evidence-backed execution run** on an authorized/synthetic environment plus health evaluation.

## 16. Packaged Baseline Scan: Fast Track to Start Automating

To introduce DAST into CI before building complex AF plans, teams may use **`zap-baseline.py`** in the official container. Per ZAP documentation, the script runs a time-bounded spider (default ~1 minute), waits for passive scanning, and writes reports. It **does not run active attack rules**, though the spider still sends discovery requests.

### Docker Lab Example

```bash
# Run against an authorized host with a dedicated report folder.
docker run --rm \
  -v "$(pwd):/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 1 \
  -r baseline.html \
  -J baseline.json
```

**Conditions:** `staging.example.test` is a fictional example host. Substitute an authorized staging target with clear network limits and approvals. `-r` and `-J` write HTML and JSON into the mount per packaged scan behavior. **Keep raw reports restricted**, as alerts can hold URLs, parameters, snippets, or tokens.

### Custom Rule Policy Config

Packaged scans accept `-c` for a config file listing rule IDs and actions `WARN/FAIL/IGNORE/INFO`. A report with many WARNs does not prove confirmed vulnerabilities, and an `IGNORE` config does not mean false positive. Never write an "IGNORE all" config just to turn jobs green.

### Packaged Scan Exit Codes

Across packaged scan versions documented by ZAP, exits commonly mean:

| Exit | Script Meaning | How CI Interprets |
|---|---|---|
| **0** | Zero FAIL/WARN conditions under script policy | Insufficient to prove full coverage |
| **1** | At least one FAIL | Review finding severity/policy |
| **2** | WARN present, zero FAIL | Triage; do not automatically fail release |
| **3** | Other error / scan failed to complete validly | **SCAN_FAILED**, fix environment/tool |

**Never swallow exit 3 as "no vulnerabilities."** `-I` in baseline alters how warnings affect exit status; never use it to disable gates irresponsibly. Automation Framework uses its own default exit codes and `exitStatus` job—**never assume wrappers behave identically across versions**.

## 17. Full Scan and API Scan: Picking the Right Risk Mode

Beyond Baseline, ZAP ships packaged scripts for deeper scanning. Names like "Full" or "API" **are not safety certifications**; know what requests they generate.

### Full Scan

`zap-full-scan.py` runs spidering (optionally browser spidering) followed by **active scan**. Active requests can mutate data, add load, or cause anomalies. Use only in **staging/labs authorized for active testing**.

```bash
# ILLUSTRATIVE, DO NOT EXECUTE without active-scan approval.
# NOT a command for production or shared environments.
docker run --rm \
  -v "$(pwd):/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-full-scan.py \
  -t https://isolated-lab.example.test \
  -r restricted-full-report.html
```

Never rely solely on `-t` to control impact. Require contexts, explicit allowlists, out-of-scope blocking, network isolation, bounded scan policies, preflight, and cleanup. Without these, **do not run** Full Scan.

### API Scan

`zap-api-scan.py` uses OpenAPI/SOAP documents or GraphQL endpoints/schemas to generate meaningful requests; it **can run active scanning by default**. In supported versions, `-S` selects safe mode to skip active scanning and perform baseline-like checks.

```bash
# Illustrative command to inspect options, not targeting a live host.
zap-api-scan.py -h

# API Scan syntax per docs; use only on authorized targets:
# zap-api-scan.py -t /zap/wrk/openapi-safe.yaml -f openapi -S
```

**Do not assume** `-S` makes OpenAPI import zero-impact. Specs can include mutating operations, redirects, or state-dependent workflows. Inspect importer/version behavior and test on safe fixtures.

### Decision Matrix

| Goal | Preferred Mode | Auto-Enables Active? |
|---|---|---|
| Check headers/cookies on a few public-safe pages | Baseline/passive | No |
| Discover authenticated SPA routes | AF + browser/Client Spider + passive wait | Not by default |
| REST inventory and passive signals | AF + bounded OpenAPI import + passive | Not by default |
| Active API vulnerability checks | Approved API Scan/AF active profile | Only with active authorization |
| Deep periodic staging checks | Full Scan or selective AF active | Needs separate approval |
| Cross-tenant BOLA/permission logic | API harness + fixtures/oracles; ZAP aids traffic | Never rely on generic active alerts |
| Batch worker with zero HTTP surface | SAST/integration tests | ZAP web scanner unsuitable |

## 18. CI/CD Integration: Split Steps for Easy Verification

A single monolithic "start → scan → upload report" job makes it hard to tell **scanner failure**, **coverage failure**, and **finding policy failure** apart. Split into stages with dedicated artifacts/provenance.

```mermaid
flowchart TD
    A["PR / deploy / nightly trigger"] --> B["Authorization + scope validation"]
    B --> C["Provision isolated staging"]
    C --> D["Seed fake data / test users"]
    D --> E["Health + auth smoke checks"]
    E --> F["Run AF/Baseline with pinned ZAP"]
    F --> G["Collect restricted diagnostics"]
    G --> H{"Scan/coverage PASS?"}
    H -->|No| X["SCAN_FAILED / INCOMPLETE"]
    H -->|Yes| I["Normalize / dedupe / triage"]
    I --> J["Sanitize summary"]
    J --> K{"Policy gate"}
    K -->|PASS| L["Required status check"]
    K -->|BLOCK| M["Fix + rerun"]
    K -->|REVIEW| N["Authorized review"]
    X --> O["Cleanup fixtures"]
    L --> O
    M --> O
    N --> O
```

### Jobs and Conditions

| Job | Trusted Input | Output | Fail Condition |
|---|---|---|---|
| `validate-scope` | Approved hosts, methods, scan profile | Authorization manifest | Unknown host/unapproved active |
| `deploy-staging` | Artifact digest, approved IaC | Ready target + URL | Deploy mismatches commit |
| `seed-fixtures` | Synthetic fixture spec | Actor/object IDs | Real data or non-rollbackable |
| `auth-smoke` | Restricted test credentials | Auth/ALLOW baseline | All 401, login loop, expired token |
| `zap-run` | Reviewed plan + pinned ZAP/add-ons | Restricted raw report + diagnostics | Timeout, job error, unexpected URL |
| `coverage-check` | Approved inventory + observed requests | Operation/role/state coverage | Missing critical routes/identities |
| `normalize/triage` | Restricted report + issue baseline | Canonical finding candidates | Unknown schema/logic |
| `publish` | Sanitized allowlist fields | Summary/status check | Secret/PII leak risk |
| `policy-gate` | Scan integrity + confirmed findings + waivers | PASS/BLOCK/REVIEW | Missing evidence or violations |
| `teardown` | Run ID + fixture ID | Cleanup outcome | Lingering fixtures/side effects |

**Design teardown to run even when scans fail**, yet teardown succeeding **must not** erase a scanner failure status. Secrets in each job must hold minimum scope.

## 19. Sample GitHub Actions: Non-Active Baseline

The example below illustrates a **workflow for an authorized test environment**. It is more practical than a mere `echo`, yet still needs external scope approval/health/coverage checks before acting as a required gate.

```yaml
# .github/workflows/zap-passive-lab.yml (SAMPLE, do not use directly in prod)
name: zap-passive-authorized-lab

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  passive-scan:
    # Runner needs network reachability only to lab and prior approval.
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout reviewed config
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Make restricted output directory
        run: |
          mkdir -p restricted-zap
          chmod 700 restricted-zap

      - name: Run ZAP Baseline on approved lab target
        run: |
          docker run --rm \
            -v "${PWD}/restricted-zap:/zap/wrk:rw" \
            ghcr.io/zaproxy/zaproxy:stable \
            zap-baseline.py \
            -t https://staging.example.test \
            -m 1 \
            -r baseline.html \
            -J baseline.json

      - name: Assert restricted report exists
        run: |
          test -s restricted-zap/baseline.json
          test -s restricted-zap/baseline.html

      # Do not upload raw JSON/HTML reports as public artifacts.
      # Real CI requires separate scan-health, coverage, sanitizer, and policy jobs
      # downstream of result collection.
```

**Do not run this workflow verbatim as a full security gate.** Limitations:

- `staging.example.test` is a fake host; replace with an approved host and **never let PR authors choose scan targets**.
- GitHub-hosted runners may lack access to private staging networks; use appropriately authorized runners with network egress allowlists.
- `ghcr.io/zaproxy/zaproxy:stable` is a moving tag; pin image digests and add-on versions in production.
- `actions/checkout@v4` is illustrative; pin SHAs if supply-chain policy requires.
- `test -s` only checks non-empty files; it does not prove the scanner touched required endpoints.
- Packaged Baseline exits 2 on WARN-only. GitHub Actions treats nonzero as failure by default; pipelines must **classify exits 1/2/3** per policy without using `|| true` to mask all failures.
- Lacks authenticated discovery; protected route coverage cannot pass.
- Lacks sanitization and branch protection; never publish reports containing tokens/snippets.

### Crucial Principle

**Never put `continue-on-error: true` on the scan step and let the workflow turn green** when ZAP hits timeouts, widespread 401s, or container errors. If downstream diagnostics must still collect after failure, run collection conditionally while ensuring the **required security status fails** whenever integrity fails.

## 20. GitLab/Jenkins or Other Orchestrators: Keep the Same Contract

Regardless of CI platform, preserve these invariants:

- ZAP images/plans/rulesets are version-controlled and approved.
- Only scan deployments verified against commit/digest.
- Target URLs never come from arbitrary PR input.
- Secrets flow via secure variables/credential stores, never CLI args/logs.
- Network boundaries block unauthorized outbound traffic.
- Passive and active profiles stay clearly separated.
- Nonzero scan errors are never interpreted as 0 alerts.
- Raw reports live in restricted stores.
- Coverage and sanitization jobs run prior to publishing.
- Teardown is guaranteed on FAIL/timeout.
- Only trusted status checks gate merges/releases.

### Never Let Reports Introduce a Supply-Chain Flaw

If a scan job downloads ZAP add-ons dynamically on every run, **version drift or altered add-on sources** can change results. Install add-ons only from approved sources/configs, pin versions wherever possible, and log version inventories in the scan manifest.

## 21. Job Ordering and Wait Conditions: Easily Overlooked Mistakes

Automation Framework executes jobs in plan order. This is a strength—and a common cause of fake "scan completed" results.

### Logical Order

1. Load Context, variables, and configs.
2. Configure passive rules and suitable filters/replacers.
3. Establish authenticated sessions/test identities if needed.
4. Check ALLOW baseline and authenticated endpoints.
5. Import API contracts and/or run spider/browser journeys.
6. Wait for the passive queue to process all collected messages.
7. **Only if authorized:** active scan policy/scan and monitor completion.
8. If active scan produced new requests, wait for the passive queue again.
9. Export reports and diagnostics.
10. Apply `exitStatus` alongside CI integrity/coverage checks.
11. Clean up/reset fixtures and close the result record.

### Wrong Orders and Consequences

| Wrong Order | Why Risky | Fix |
|---|---|---|
| `passiveScan-wait` before spider | Waits before any messages exist | Move after discovery |
| `report` before passive wait | Drops queued alerts | Wait for scanner drain before reporting |
| `alertFilter` after report | Fails to filter generated results | Configure before alert-generating jobs |
| `activeScan` before auth smoke | Fires probes at login/error pages | Verify identity and scope first |
| `openapi` after report | API endpoints missing from report | Import before scan/report |
| `exitStatus` too early | Exit ignores later results | Place after alert-generating jobs |
| Teardown before final requests | Fixtures deleted, everything returns 404 | Clean up after completion and fail-safe |
| Redeploying while spider runs | Results mix multiple artifacts | Lock release digest/run window |

### Separating "Queue Empty" from "Coverage Sufficient"

`passiveScan-wait` proves the passive queue had a chance to finish within limits; it **does not prove** all routes were discovered or login worked. A strong automation health check adds **operation/role/state assertions**.

## 22. Bounded Timeouts and Handling Slow Staging

CI jobs need deadlines so they never hang forever, yet overly short timeouts cause false negatives or incomplete scans.

### Durations to Separate

| Duration | Target | How to Evaluate |
|---|---|---|
| Application startup | Deploy/health | Is the app ready for requests? |
| Authentication | Login/refresh | Is identity valid and stable? |
| Spider duration | Discovery | Reached enough critical routes before stop? |
| Passive wait | Alert processing | Did queue drain or time out? |
| Active duration | Approved active stage | Did rules/policies finish within budget? |
| Total plan duration | AF env | Killed mid-pipeline? |
| CI job timeout | Runner/orchestrator | Enough headroom for diagnostics and cleanup? |

**Time limits do not guarantee coverage.** If the app is slow and discovers only 2/40 operations before `maxDuration`, report `COVERAGE_GAP` or `SCAN_INCOMPLETE`—never "0 high alerts, PASS."

### When Hitting Rate Limiting

A server returning `429 Too Many Requests` may be a **valid operational control**. ZAP should slow down/adjust request budgets and mark missed parts untested; never raise concurrency to "push past 429." If authorized load thresholds are exceeded, stop and notify the service owner.

### When Hitting `503` or Latency Spikes

- Stop/throttle down the scan per runbook.
- Check staging health and side effects.
- Do not continue active scanning without evaluation.
- Mark `RUN_INTERRUPTED` and preserve restricted diagnostics.
- Rerun only once the environment stabilizes and permission holds.

## 23. Exporting Reports: HTML, JSON, Metadata, and Evidence Quality

DAST reports serve **two audiences**: triagers need access-restricted evidence; managers/PR reviewers need **data-minimized summaries**.

### Common Report Types

| Format | Use | Limitations / Risks |
|---|---|---|
| HTML | Reviewers inspect risk/confidence/URLs and advice | Can leak URLs, parameter values, snippets |
| JSON | Pipeline parsing/normalization | Schema shifts across report/template/versions |
| XML/Markdown | Other system integrations/formats | Not automatically sanitized |
| AF `report` template | Pick template, file, sites, sections | Template/add-on must be installed and verified |
| Scan manifest | Provenance, scope, health, auth/coverage | Does not replace finding evidence |
| Sanitized summary | PR/management dashboards | Insufficient alone to verify root cause |

### Sample AF Report Job

```yaml
jobs:
  - type: report
    parameters:
      template: risk-confidence-html
      reportDir: /zap/wrk/restricted-output
      reportFile: zap-staging-report.html
      reportTitle: "Authorized Staging Scan"
      reportDescription: "Synthetic data only; internal restricted evidence"
      displayReport: false
    risks:
      - high
      - medium
      - low
      - info
```

**Parameters/template IDs match ZAP docs, yet the specific add-on must be installed.** Test on your pinned image and inspect the generated file rather than trusting valid plan YAML alone.

### Tiered Storage

- `restricted raw report`: authorized AppSec/owners only, short retention per policy.
- `sanitized summary`: categories, counts, canonical finding IDs, run metadata, restricted links—zero tokens/raw messages.
- `CI status`: PASS/BLOCK/REVIEW/SCAN_INCOMPLETE with safe rationale.
- `audit record`: approver, version, asset, deadline, and remediation plan.

An HTML report is not "proof testing succeeded." It is **data that must be verified and governed**.

## 24. Redacting Sensitive Data Before Publishing

ZAP can observe or store:

- `Authorization: Bearer ...`, session cookies, and anti-CSRF tokens.
- Query strings holding tokens, emails, account IDs, or PII.
- JSON request/response bodies holding addresses, profiles, or transaction IDs.
- Error details, stack traces, internal service hostnames.
- Screenshots/browser traces of logged-in pages.
- Test credential variables/auth configs if reporters accidentally print them.
- Parameter source contexts or HTTP History exported by reviewers.

### "No Raw Publishing" Rule

**Never upload raw report files to public PR artifacts, open issues from unredacted `request/response` dumps, or paste into public chat.** Before publishing, apply field allowlists, scan for sensitive data, and check destination permissions.

### Internal Sanitized Summary Sample

```json
{
  "schema": "zap-safe-summary-v1",
  "scan_id": "ZAP-SCAN-008",
  "target_service": "orders-api",
  "artifact_ref": "approved-digest",
  "scope": "authorized-staging",
  "profile": "passive",
  "scan_integrity": "PASS",
  "auth_health": "PASS",
  "required_routes": 18,
  "verified_routes": 16,
  "coverage_state": "INCOMPLETE",
  "alerts_by_risk": {
    "high": 0,
    "medium": 2,
    "low": 4
  },
  "canonical_findings": ["SEC-ORD-017", "SEC-ORD-031"],
  "raw_evidence_ref": "restricted-evidence-store",
  "publication_status": "SANITIZED"
}
```

**Completely synthetic data.** With `16/18` operations reached, the output must accurately report **INCOMPLETE** rather than flipping the scan result to full-coverage PASS. `scan_integrity: PASS` here means the tool ran validly, separate from coverage. Raw URIs, tokens, or response snippets do not belong in the summary.

### Do Not Rely Only on Regex to "Strip Secrets"

A sanitizer stripping only `Bearer [A-Za-z0-9]+` can miss cookies, differently formatted API keys, or sensitive JSON/URL fields. **Prefer building summaries from an allowlist of normalized fields** rather than copying raw alerts and hoping regex redaction catches everything.

## 25. Normalizing Alerts for Triage: Risk, Confidence, Route, Actor

ZAP alerts are **tool signals**; post-triage, systems manage **canonical findings**.

### Minimum Fields for a Finding

```yaml
finding_id: SEC-ORD-017
source_tool: OWASP_ZAP
scan_id: ZAP-SCAN-008
service: orders-api
artifact_ref: approved-staging-digest
rule_id: "record-real-plugin-id"
cwe: "record-if-known"
category: "COOKIE_SECURITY_POLICY"
risk_level: MEDIUM
confidence: NEEDS_VERIFICATION
route_template: "GET /api/orders/{id}"
actor: buyer-A
tenant_context: TEST_T1
verification_state: NEEDS_VERIFICATION
owner: orders-team
observed_at: "YYYY-MM-DD"
evidence_ref: restricted-only
exception_ref: null
```

This is a synthetic learning schema, not a ZAP-emitted alert. Tool `risk_level` is not confirmed exploit severity; reviewer `confidence` requires evidence.

### What Unconfirmed Alerts Usually Need

- Expected vs actual HTTP behavior under the exact actor/session.
- Relevant parameter/header **described without raw values**.
- How the app configures SSL/TLS, cookies, caching, templates, or auth policies.
- Whether it is a false positive on a public/static response or framework-handled.
- Mitigating controls, reachable paths, and preconditions.
- Whether root cause sits in code, reverse proxy, API gateway, or browser config.
- A safe test on the exact artifact/scope to reproduce.

### Deduplication Avoids Inflated Alert Counts

ZAP may report the same missing header across 100 routes. That can be **one misconfigured reverse proxy** affecting many responses—fixed by one policy change, not 100 separate tickets. However, if routes differ in security context, keep the affected list and exceptions rather than merging blindly.

## 26. Triage Examples: Cookie Flags and Security Headers

### Scenario

ZAP reports **Cookie No HttpOnly Flag** or **Cookie Without Secure Flag** on staging.

**Do not conclude** every unflagged cookie is a session vulnerability. A non-sensitive UI-preference cookie may legitimately require JavaScript access; a **session cookie** carrying a token has stricter protection requirements.

### Checklist Questions

| Question | What to Verify |
|---|---|
| Does the cookie hold a session ID/credential? | If yes, `HttpOnly` and `Secure`/`SameSite` per policy |
| Was it set from an HTTPS origin? | Scheme, proxy TLS termination, browser behavior |
| What is the cookie scope? | `Domain`, `Path`, expiry |
| Does JS need to read it? | If a UI preference, may have valid reason |
| Can it be sent cross-site? | `SameSite`/CSRF design |
| Does the response belong to a protected route? | Authenticated request and user permissions |
| Does it match prod config? | Build/env/proxy config |
| Did ZAP scan the right version? | Artifact provenance and health |

### Conditional Outcomes

- **Confirmed issue:** session cookie lacks critical protection flags, confirmed by code/config.
- **False positive/expected behavior:** non-sensitive preference cookie needed by JS, explicitly reviewed.
- **Needs verification:** unclear which cookies are sessions or whether prod proxies differ.
- **Scan incomplete:** all responses were login errors or staging lacked contract HTTPS.

Likewise, missing `Content-Security-Policy` depends on **page type, resource origins, and threat model**, never auto-labeling "app has XSS." CSP is defense-in-depth and never replaces fixing unsafe HTML sinks.

## 27. Triage Examples: Reflection, XSS, and SQLi Reported by ZAP

### Reflection Alone Is Not XSS

ZAP sees a string from `q` echoed in HTML. If the template renders it as **escaped text**, that may be proper behavior. Inspect context (HTML text, attribute, URL, JS string, DOM), sanitization, and browser behavior using a **harmless** lab marker.

```text
<em data-zap-probe="safe-marker">TEST_ONLY</em>
```

If the contract specifies plain text, tests expect the literal marker string without creating an `em` element. Creating an element signals HTML injection; **it is still not proof of JavaScript execution** from this marker alone.

### SQLi: Requires Source and Parameter-Binding Evidence

If ZAP hints an input altered query behavior, triage with:

- Controlled safe request/response fixtures.
- Semgrep/CodeQL source-to-sink traces in the matching artifact.
- Inspecting raw SQL concatenation vs prepared statements.
- Synthetic data in staging DB, never production.
- Restricted logs/query plans leaking no sensitive values.

A `500` response or latency spike does not prove SQLi; it can stem from validation or DB outages. Conversely, CodeQL finding SQL concatenation can still be a real issue even if ZAP missed the route.

### BOLA/IDOR: Generic ZAP Does Not Replace Business Oracles

Buyer A creates order O. Buyer B uses B's own token and attempts to read O under approved test policy. A `403` is meaningful only when B is authenticated and O exists; verify body/side effects leak no data. This is a supplementary **API authorization test**; never assume generic active scans catch all BOLA.

## 28. Quality Gates: Three Decisions Instead of Simple Green/Red

A pipeline can return one of these states per **organizational policy**:

| Status | Condition | Action |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Tool healthy, coverage met, report clean, no policy violation | Proceed to next stage |
| `BLOCK_SECURITY` | New confirmed high/critical or policy-violating regression | Fix/retest |
| `REVIEW_REQUIRED` | Unverified high alert, pending waiver approval | Owner triage before auto-merge |
| `SCAN_FAILED` | Container error, invalid AF plan, failed scan process | Fix tool/environment |
| `SCAN_INCOMPLETE` | All 401s, queue timeout, missing critical routes | Fix auth/discovery/coverage |
| `SCOPE_VIOLATION` | Unexpected target host/route/active stage | Stop immediately, investigate |
| `PUBLICATION_BLOCKED` | Report leaks sensitive data or unknown schema | Do not upload; sanitize/restrict |
| `EXCEPTION_EXPIRED` | Waiver expired | Re-review/risk decision |
| `NOT_APPLICABLE` | No matching HTTP surface after scope review | Use SAST/other protocol tests |

A **ZAP exit code 0** is just one input among many. Status names above are **illustrative internal names**, not mandatory ZAP enums.

### Gating by Stage

**PR:** focus on zero new regressions, fast SAST, and bounded smoke/passive DAST. Avoid forcing active scans on every PR without isolated staging.

**Scheduled:** full discovery and approved active tests on safely scannable surfaces; refresh backlogs and detector coverage.

**Release:** verify scan freshness, required full scans completed, and confirmed findings/waivers stay within limits; never let a clean PR smoke scan replace full release risk review.

### Weighing False Positives

Do not automatically block every `Medium` merely because ZAP tagged it Medium—inspect confidence, asset exposure, and verification state. Equally, never downgrade `High` to Info just to pass CI; every suppression/exception needs rationale, scope, owner, and expiry.

## 29. Measuring Coverage and Health with Meaningful Denominators

High URL counts do not guarantee coverage. For SPA + REST apps, measure against an inventory:

| Metric | Denominator | On Drift |
|---|---|---|
| Operation coverage | Mandatory `method + normalized route template` | Missing path: GAP |
| Authenticated operation coverage | Expected operation × actor | Missing role: GAP |
| Workflow-state coverage | Expected state transitions | Transition unreached: GAP |
| Browser route coverage | Required SPA routes/features | Lazy routes unvisited: GAP |
| Passive completion | Messages needing analysis | Queue timeout: INCOMPLETE |
| Response validity | Contract-matching calls, not all-401/404 | Broken env/test setup |
| Active policy coverage | Approved URLs/rules only | Must never self-expand |
| Scan freshness | Time since health-PASS scan on artifact | Stale: review/block |
| Request budget adherence | Approved requests/timeout/concurrency | Exceeded: stop |
| Clean publication | Reports passing allowlists/checks | Fail: block publish |

### Coverage Calculation Example

\[
C_{\text{ops}} =
\frac{\text{required operations tested with valid identity/state}}
{\text{total approved required operations}}
\]

Suppose 25 operations are required and 20 pass valid authenticated requests:

\[
C_{\text{ops}} = 20/25 = 80\%
\]

Yet if the 5 missed operations include **password reset** and **cross-tenant order lookup**, 80% is insufficient to pass because **critical operations** are missing. Enforce risk-based **hard requirements**, not aggregate percentages alone.

### Never Measure a "Good Scan" by Alert Count

Upgrading rulesets can raise alert counts without code changing. Broken auth can drop alerts to 0. Report **tool version, rule/add-on versions, scope, role coverage, and scan health** alongside findings.

## 30. Tracking Missed Schedules, Environment Drift, and Regressions

Scheduled scans have value only when results **arrive on schedule and match running code**.

### Events Requiring Alerts

- Cron failed to trigger due to runner outage or disabled schedule.
- Staging deployed a different build than the manifest commit.
- ZAP add-ons/rulepacks auto-updated, breaking comparability.
- API schemas fell out of sync with the backend.
- Auth/SSO config changed, trapping ZAP on login.
- Fixture seed jobs failed or left messy state.
- Passive queue ran out of time before draining.
- Full active window canceled yet pipeline recorded final results.
- Report broken or sanitizer failed.
- A `FIXED_VERIFIED` finding reappeared (regression).

### Minimal Tracking Record

```yaml
# Team tracking schema; NOT ZAP config.
service: orders-api
required_full_scan_cadence: weekly
last_successful_run: "2026-12-01T03:00:00Z"
last_successful_artifact: "approved-deploy-digest"
latest_attempt:
  started_at: "2026-12-07T03:00:00Z"
  outcome: SCAN_INCOMPLETE
  reason: "AUTH_FAILURE"
next_action:
  owner: appsec-and-service-owner
  runbook: "restore test identity, verify scope, rerun"
freshness: STALE_FOR_NEW_RELEASE
```

Dates and values are **hypothetical**. Never update `last_successful_run` when a new run errors; keep the last health-PASS timestamp and visibly flag **result freshness**.

## 31. Troubleshooting: Twelve Common Symptoms

| Symptom | Likely Cause | Verify and Fix |
|---|---|---|
| ZAP plan fails to run | Bad YAML schema/missing add-on | `-autocheck`, restricted logs, verify image |
| Spider sees 0 URLs | Wrong Context `includePaths`/root URL mismatch | Validate full-URL regexes and health |
| Only `/login` seen | Expired cookies/tokens, unhandled SSO | Auth verification, test user |
| All APIs return `401` | Missing auth config or bearer not sent | ALLOW control with test account |
| All APIs return `404` | Wrong import `targetUrl`/deployment mismatch | Compare API contract vs live routes |
| Many `400`s | Invalid request bodies/examples | Contract fixtures and workflow prep |
| SPA shows shell page only | Traditional spider skips JS | Browser/Client Spider, guided journeys |
| Spider generates endless URLs | Pagination/calendars/cursors | Cap/normalize params, exclude |
| Scan causes bursts of `429` | Request rate too high | Stop/throttle down, coordinate owner |
| Passive report lacks alerts | Queue undrained/rules disabled | Wait/scan config/query diagnostics |
| HTML report missing | Wrong template/add-on/mount/permissions | Check report job output path |
| Exit 2 with no FAIL | WARN per packaged/AF policy | Check exit semantics and triage |
| Exit 3 in packaged scan | Tool/run exception | Never mark PASS; investigate |
| Active scan hits wrong requests | Wrong approval/policy/URL scope | Stop scan, audit, network deny |
| Empty report after image upgrade | Schema/add-ons/rules changed | Pin image, validate schema/profile |
| Alerts vanish after role swap | Auth/coverage changed | Never auto-close findings |
| Report contains tokens | Unsanitized raw evidence | Block publish, assess revoke/rotate |
| Teardown incomplete | Fixture reset failed | Owner cleans env before next run |

### Layered Investigation Order

1. **Authorization:** are host and scan mode permitted?
2. **Environment:** exact target build, seeded fixtures, healthy?
3. **Authentication:** is the test identity genuinely logged in/authorized?
4. **Discovery:** were required sites/operations/roles touched?
5. **Scan execution:** did jobs, queues, rules, and timeouts succeed?
6. **Reporting:** valid files/schemas and safe secret handling?
7. **Finding triage:** right rule/response context and FP checks?
8. **Policy:** block/review/allow grounded in evidence?

Avoid jumping straight to "ZAP false negative" when the scanner **never reached the endpoint**.

## 32. Case Study: Two Workflows for Spring Boot + React

**Hypothetical app:** `orders-platform` with Spring Boot backend, React SPA, REST API, cookie-based sessions, `buyer` and `support` roles; business states `draft → submitted → approved`. Isolated staging with buyer-A, buyer-B, and 18 required operations.

### Workflow A — PR Smoke/Passive

**Goal:** fast feedback, zero active payloads.

1. Deploy image matching the exact PR commit digest.
2. Seed synthetic tenant/order fixtures.
3. Run health + buyer-A session ALLOW control.
4. Context allowlists `/api/catalog`, safe `/api/orders` GET operations, and allowed SPA routes.
5. Run guided browser/API journeys or an OpenAPI subset containing only safe operations.
6. Run Passive Scan analysis and `passiveScan-wait`.
7. Check coverage on PR-relevant critical operations.
8. Export restricted report and sanitized summary.
9. Triage new findings, evaluate policy; never pass on incomplete auth/crawl.
10. Clean up and save provenance.

### Workflow B — Scheduled Approved Active Scan

**Goal:** deeper checks in dedicated staging.

1. Obtain **active authorization ticket**, window, owner, and allowed operation IDs.
2. Reset dedicated snapshot and disable external integrations.
3. Seed multi-role/state fixtures.
4. Run discovery on safe operations first.
5. Verify egress allowlist/rate budget.
6. Run approved active rules only on allowed paths/methods/fixtures.
7. Monitor health, `429/503`, side effects, and kill switch.
8. Wait for active completion + passive queue.
9. Export restricted reports, normalize, and triage.
10. Reconcile baseline/waivers and update backlog.
11. Confirm zero out-of-fixture side effects occurred.
12. Clean/reset staging and emit audit summary.

### Acceptance Criteria Comparison

| Requirement | PR Passive | Scheduled Active |
|---|---|---|
| Scope/permission | Mandatory | Mandatory + active approval |
| Exact staging digest | Mandatory | Mandatory |
| Test users/fixtures | Mandatory for auth routes | Mandatory |
| External mocks/rollback | Mandatory if mutation possible | **Strictly mandatory** |
| Passive queue drained | Mandatory | Mandatory |
| Critical operation coverage | Per PR inventory | Per full inventory |
| Report sanitizer | Mandatory | Mandatory |
| Network egress allowlist | Mandatory | Mandatory |
| Owner review | Per findings | Per findings/risk |
| Cleanup/rollback | Mandatory | Mandatory + side-effect check |
| Active payload generation | **No** | Yes, strictly within approval |

## 33. Practice Exercise: Designing an Auditable Automated ZAP Plan

### Task 1 — Lock Scope

Describe the service, synthetic staging URL, actors, route inventory, and non-destructive policy:

```yaml
exercise: DAST-ZAP-AUTOMATION-008
service: orders-platform
environment: isolated-staging
approved_origin: https://staging.example.test
permission:
  passive_discovery: REVIEW_REQUIRED
  active_scan: NOT_AUTHORIZED
required_roles: [anonymous, buyer-A, buyer-B]
required_operations:
  - "GET /api/catalog"
  - "GET /api/orders/{id}"
test_data: synthetic_only
external_integrations: mocked
artifact_ref: "approved-lab-build"
```

### Task 2 — Design the YAML Plan

Adapting Section 14, configure Context include/exclude for the approved host/paths. **Do not add `activeScan`.** Explain why `passiveScan-wait` must follow Spider/OpenAPI import.

### Task 3 — Validate the Plan Before Running

- Pin ZAP image/add-ons and create a restricted report folder.
- Run `-autocheck` to validate the plan.
- Enforce an egress allowlist and confirm the right host.
- Confirm credentials come from a secret store and never enter git/logs.
- Run `-autorun` only after preflight checks pass.

### Task 4 — Verify Auth and Discovery

Create two test identities with object fixtures. For `GET /api/orders/{id}`:

- Buyer-A own object: expected ALLOW.
- Buyer-B own object: expected ALLOW.
- Buyer-B requesting A's order: expected DENY.
- Both sessions alive; if all `401`, stop and mark incomplete.

Record **redacted routes, roles, expected/actual**; never print session tokens.

### Task 5 — Wait, Export, and Inspect Reports

- Verify passive queue drained vs timed out.
- Record ZAP version, plan ref, and route coverage.
- Write HTML/JSON reports into the restricted directory.
- Export only the allowed sanitized summary to CI.
- If reports fail to generate or JSON parsing rejects the schema, report `REPORT_UNVERIFIED`.

### Task 6 — Triage Two Hypothetical Alerts

**Alert A:** Cookie lacking `HttpOnly` on `/api/orders`. Verify whether it is a session cookie or UI preference; do not auto-confirm.

**Alert B:** Input from `q` reflected in search results. Inspect HTML text context; if properly escaped, record an evidence-backed false positive/expected reflection.

### Task 7 — Define the Policy Gate

| Test | Input | Expected |
|---|---|---|
| `ZAP-GATE-01` | Queue complete, healthy auth, coverage met, no violations | `PASS_WITHIN_SCOPE` |
| `ZAP-GATE-02` | Container exits 3 | `SCAN_FAILED` |
| `ZAP-GATE-03` | 0 alerts yet all 401 | `SCAN_INCOMPLETE` |
| `ZAP-GATE-04` | Spider hits host outside allowlist | `SCOPE_VIOLATION` |
| `ZAP-GATE-05` | 2 required routes untested | `COVERAGE_GAP` |
| `ZAP-GATE-06` | Report sanitizer detects token | `PUBLICATION_BLOCKED` |
| `ZAP-GATE-07` | Confirmed new high violation | `BLOCK_SECURITY` |
| `ZAP-GATE-08` | Unverified high alert | `REVIEW_REQUIRED` |
| `ZAP-GATE-09` | Legacy medium with valid owner/SLA | `TRACK_BACKLOG` |
| `ZAP-GATE-10` | Expired waiver | `EXCEPTION_EXPIRED` |
| `ZAP-GATE-11` | Active job lacks approval | `UNAUTHORIZED_SCOPE`, do not run |
| `ZAP-GATE-12` | Report covers public login only | `SCAN_INCOMPLETE` |

### Task 8 — Submit Record

```yaml
exercise_id: ZAP-AUTOMATION-LAB-008
status: DESIGN_ONLY
source_commit: approved-lab-commit
deploy_digest: approved-lab-digest
zap_image_digest: NOT_PINNED
plan_review: NOT_DONE
scope_approval: NOT_GRANTED
run:
  executed: false
  job_health: NOT_VERIFIED
  auth_health: NOT_VERIFIED
  passive_queue: NOT_VERIFIED
  active: DISABLED
  critical_operation_coverage: NOT_VERIFIED
  report_generated: false
  report_sanitized: false
gate_decision: NOT_EVALUATED
owner: appsec-and-service-team
```

**`DESIGN_ONLY` is not a scan PASS.** Update fields only from logs/outputs of an authorized environment; never fabricate finding counts or test claims.

## 34. Self-Check Questions

1. **Does ZAP Baseline Scan run active attack rules automatically?** No under documented mode; however, the spider still sends HTTP requests.
2. **Does passive mean zero side effects whatsoever?** No, because discovery/import steps still generate traffic.
3. **Should ZAP Full Scan run on production to prove complete security?** No; it runs active scans and requires isolated environments/permissions.
4. **Is API Scan always safe because it uses OpenAPI?** No; it can run active and invoke mutating operations.
5. **Why use a Context?** To bound the app/URLs and attach auth/session/user configs.
6. **Do Context regexes replace a network firewall?** No; defense in depth is required.
7. **When importing an OpenAPI spec with a production server URL, how do you handle it?** Review spec/`targetUrl` and block unauthorized egress.
8. **Does one HTTP 200 prove valid session/authorization?** No; inspect actor/object/state and contract.
9. **Why test ALLOW before DENY?** To prove endpoints and accounts genuinely work.
10. **Are all-401 and 0 alerts a PASS?** No; that signals auth coverage failure.
11. **Does Traditional Spider find all lazy-loaded React routes?** Not by default.
12. **Does one GraphQL URL mean one operation?** No; track queries/mutations/fields.
13. **When should `passiveScan-wait` run?** After traffic-generating jobs so the queue drains.
14. **What goes wrong if `report` runs before passive wait?** Queued alerts may be missed.
15. **Does `-autocheck` prove an app is secure?** No; it checks plan syntax/config.
16. **Does `-autorun` mean active scan runs automatically?** No; active runs only if configured by plan/job/profile.
17. **Does `exitStatus` replace confirmed-vulnerability triage?** No; it maps alerts/conditions to exit codes.
18. **Does packaged scan exit 2 mean the tool crashed?** Usually means WARN without FAIL, unlike exit 3.
19. **Should `|| true` be added to ZAP commands to keep PRs green?** No, because it hides scan errors.
20. **Can a raw HTML report go into a public PR artifact?** Not by default; it may leak tokens/PII.
21. **Does a ZAP report with 0 alerts prove 100% coverage?** No; requires an operation/role/state inventory.
22. **Is one missing header on 100 URLs 100 independent vulnerabilities?** Not necessarily; it may be one reverse-proxy root cause.
23. **Is reflected input automatically XSS?** No; inspect HTML/JS/DOM context.
24. **Does ZAP detect BOLA under every business policy?** No; requires oracle-backed API tests.
25. **Can scanning staging with the right URL yet wrong deployment digest be trusted for release?** No.
26. **Can an active scan profile run without approval?** No; block at preflight.
27. **Can secrets be hardcoded in plan YAML?** No; use secure stores with tight permissions.
28. **If the queue times out, can you export a report?** Keep restricted diagnostics/partial reports, never declare full PASS.
29. **What if the report sanitizer fails?** Block publication and investigate in restricted storage.
30. **Can a missed scheduled full scan still be marked fresh?** No; freshness depends on the last health-PASS run.
31. **When can you mark Fixed Verified?** After root-cause fix and regressions on the exact artifact/scope.
32. **Does ZAP replace Semgrep/CodeQL?** No; runtime DAST and source SAST complement each other.
33. **Why clean up fixtures even on failure?** Prevents leftover side effects and keeps subsequent runs reliable.
34. **What measures an effective DAST pipeline?** Scan integrity, coverage, exact scope, verified findings, remediation, and report safety.

## 35. Checklist Before Deploying ZAP in CI/CD

- [ ] Assets/hosts/routes/methods/scan modes explicitly approved.
- [ ] Baseline, Full, API Scan, and AF distinguished; active scan never auto-enabled.
- [ ] Staging/lab isolated and matches exact artifact/deployment digest.
- [ ] Synthetic fixture data with reset/rollback procedures.
- [ ] Real payments/SMTP/SMS/webhooks mocked or blocked.
- [ ] Target allowlist, Context URLs, and include/exclude regexes tested.
- [ ] Network egress denies out-of-scope hosts, including redirects.
- [ ] Test identities cover required roles/tenants with minimal secret scope.
- [ ] Authentication/session verification passes; no all-401s.
- [ ] Valid ALLOW baseline runs before DENY/authZ checks.
- [ ] API/browser route inventory exists with operation×role×state coverage.
- [ ] Spider/AJAX/Client Spider/OpenAPI import matched to architecture.
- [ ] Crawler depth/duration/request caps set, avoiding dangerous actions.
- [ ] Passive Scan policy configured prior to traffic.
- [ ] Passive queue waited/drained before reporting.
- [ ] Active Scan runs only with approval, scan policy, budget, and kill switch.
- [ ] ZAP image/add-on/report template versions recorded/pinned.
- [ ] AF plans checked via `-autocheck` and run only when preflight passes.
- [ ] HTML/JSON reports stored in restricted storage.
- [ ] Sanitized summaries use field allowlists, no raw requests/responses.
- [ ] No cookies, bearers, session tokens, PII, or sensitive screenshots uploaded.
- [ ] Scan manifest logs commit, digest, context, auth health, and report status.
- [ ] CI distinguishes `PASS`, `REVIEW`, `BLOCK`, `SCAN_FAILED`, `SCAN_INCOMPLETE`.
- [ ] Nonzero exits never swallowed; scan FAIL never treated as zero findings.
- [ ] Findings triaged TP/FP and deduplicated by root cause.
- [ ] Backlogs carry owners, target dates, and waiver expiries.
- [ ] Scheduled full scans monitor freshness and alert on missed runs.
- [ ] Scan schedules/runners enforce resource caps and handle 429/503.
- [ ] Cleanup runs even on scan fail/timeout, with verification.
- [ ] Post-fix regression verifies the exact artifact.
- [ ] Semgrep/CodeQL SAST and ZAP DAST complement across source/runtime.
- [ ] Never announce "application has zero vulnerabilities" just because a job turned green.
- [ ] Academic Content QA STEP 6 not yet performed; this document is not permission to test live systems.

## 36. Official References for Version Verification

The pages below are ZAP documentation references to verify **installed-version syntax and behavior**, not instructions to pull auto-updating images/add-ons blindly:

- **ZAP Automation Framework:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/
- **Automation Framework Environment:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/
- **Automation Framework Spider job:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/
- **Passive Scan configuration/wait:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanconf/ and https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/
- **OpenAPI AF import:** https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/
- **Active Scan job:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/
- **Report job:** https://www.zaproxy.org/docs/desktop/addons/report-generation/automation/
- **Exit Status job:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/
- **Baseline/Full/API packaged scripts:** https://www.zaproxy.org/docs/docker/baseline-scan/ , https://www.zaproxy.org/docs/docker/full-scan/ and https://www.zaproxy.org/docs/docker/api-scan/

Verify **ZAP version, CLI options, add-on availability, URL handling, and report schemas** before copying any snippet into a live pipeline. When encountering discrepancies in your installed build, use `-autocheck`, help/version flags, and authorized lab tests—never weaken rules just to turn a job green.

**Conclusion:** Effective ZAP automation is not "writing one scan command"; it is an **evidence-backed, impact-bounded chain**: approving scope, preparing staging/fixtures, verifying auth, discovering the right app, running passive scans and waiting on queues, adding active scans only when authorized, generating restricted reports, normalizing/triaging findings, enforcing security/coverage/publication gates, and cleaning up. **Semgrep/CodeQL** trace root causes in source; **ZAP and API/browser tests** verify runtime behavior. Only when CI/CD maintains **scan health, route/role/state coverage, provenance, false-alert discernment, and data safety** do DAST results truly support release decisions and security debt reduction.
