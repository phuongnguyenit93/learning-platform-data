# Headless or Containerized Integration in CI

A DevSecOps team wants to add **OWASP ZAP** to a CI pipeline for a Java/Spring Boot application with a TypeScript SPA. On an engineer's machine, ZAP runs with a graphical interface and finds several alerts. When moved into GitHub Actions, the team starts a ZAP container and scans `http://localhost:8080`, observes **0 alerts**, and marks the Quality Gate as successful. In reality, `localhost` inside the ZAP container may point to the container itself rather than the staging application. In another pipeline, the scanner reaches the login page but fails to access authenticated APIs; a "0 vulnerabilities" result remains meaningless for private routes.

Integrating **headless or containerized DAST** is not just running a single `docker run` command. The real task is to build a security test that has **an authorized scope, the right build, the right network, a valid authenticated session, sufficient test data, sufficient evidence, and returns an honest CI status**. In particular, you must distinguish **passive scan** from **active scan**, because an active scan sends test requests that can mutate application state.

This lesson belongs to the **DAST with ZAP** chapter of the **DEVSECOPS_SAST_DAST** module, connecting the objectives of distinguishing **SAST** from **DAST**, checking source code with **Semgrep/CodeQL**, testing running applications with **ZAP**, reading and verifying alerts, handling false positives, and integrating checks into **CI/CD**.

> **Safety and Versioning:** Only scan authorized environments and accounts, preferring ephemeral staging with synthetic data. Do not run active scans by default against production or customer systems. The commands and configurations below are **lab-only examples** and were not executed while authoring this lesson; you must cross-check `-h`/`--help` and the official ZAP documentation for your pinned image/tag before using them in production. Script/option names, AF job parameters, report templates, login mechanisms, and exit-code behavior may vary across versions. Never disable ZAP API authentication or expose an unrestricted daemon to the Internet.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how **headless**, **daemon**, **ZAP packaged scans**, and the **Automation Framework** differ.
2. Distinguish **Baseline Scan**, **Full Scan**, **API Scan**, and **Automation Framework jobs**, especially the differences between spider/passive/active.
3. Build a CI workflow: deploy application → check readiness → seed data → verify auth → run ZAP → collect evidence → enforce security gate → cleanup.
4. Understand container networking: `localhost`, service DNS, Docker bridge network, service containers, host ports, and reverse proxies.
5. Define scope using **origin/host/port/path/method**, Context, include/exclude rules, and test identities.
6. Run a **Docker ZAP Baseline** example with mounted reports, explicit exit codes, and clear time limits.
7. Write an **Automation Framework YAML** configuration to crawl, wait for passive scanning, and export reports against the right target flow.
8. Know when you need **API schema import**, AJAX/browser spidering, and an authenticated Context instead of only crawling the homepage.
9. Establish principles for protecting **secrets, cookies, HAR, HTTP history, SARIF/JSON/HTML reports** in CI.
10. Distinguish **scanner execution success**, **scan coverage success**, and **security verdict**.
11. Handle exit codes and alerts according to policy so a **scan error** or **auth failure** never becomes a security PASS.
12. Evaluate false positives/negatives, deduplicate with Semgrep/CodeQL, and tune the pipeline according to risk.
13. Read GitHub Actions/Compose/GitLab–Jenkins examples architecturally rather than copying them mechanically.
14. Design safe CI jobs with timeouts, rate limits, evidence retention, cleanup, and remediation verification.

## 2. SAST and DAST Test Different Things

**SAST** tools such as Semgrep/CodeQL analyze source code, ASTs, or modeled dataflow. **DAST** tools such as ZAP observe a running system via HTTP/browser/API without needing all source code, but require the **right target and reachable behavior**.

| Security Question | How SAST Can Help | How ZAP DAST Can Help | Limitations |
|---|---|---|---|
| Is input concatenated into raw SQL? | Semgrep patterns, CodeQL taint | Triggers the route to observe responses | DAST may not reach hidden routes; SAST depends on models |
| Does the cookie have `Secure/HttpOnly/SameSite` on the final response? | Spring/source configuration | Observes `Set-Cookie` after ingress | SAST may not see proxy overrides |
| Does DOM XSS only happen on SPA interaction? | Finds raw DOM sinks | Browser/AJAX exploration can trigger it | Pure HTTP crawlers may miss it |
| Does the API block user A from reading user B's object? | Inspects guards/code policy | A/B tests with expected outcomes | Generic ZAP does not know ownership/sharing policies on its own |
| Is there a vulnerable dependency in code? | SCA/SAST/source inventory | Can only observe certain behaviors | Do not use ZAP as a substitute for SCA |
| Does SSRF depend on runtime DNS/redirects? | Finds URL→HTTP sinks | Targeted tests with an approved sandbox/OAST | Active tests may cause outbound calls or side effects |
| Do error responses through the gateway leak stack traces? | Source/config patterns | Checks responses on a real deployment | Must actually reach the right route |

**Never use "ZAP 0 alerts" to dismiss SAST findings** if ZAP has not reached the right route, has not logged in, or has not sent the type of request that exposes the issue.

## 3. Four Ways to Operate ZAP Without a GUI

### 3.1. Headless / daemon

ZAP runs **without a graphical interface**, typically as a daemon or command-line process controlled by CI, an API client, or scripts. You can create sessions, configure Context/auth, crawl, scan, retrieve alerts, and generate reports.

- **Pros:** Highly customizable workflows, APIs, scan policies, and multiple passes.
- **Cons:** You are responsible for readiness, auth sessions, lifecycle/timeouts, API auth, and cleanup.
- **Note:** A long-lived ZAP daemon process can retain sessions, history, and cookies; ephemeral runners/containers help isolate each run.

### 3.2. ZAP packaged scans

ZAP provides packaged scripts/entrypoints for common CI scenarios:

- `zap-baseline.py`: crawls with the traditional spider for a defined duration and performs **passive scanning** on observed responses; does not actively attack the target under baseline semantics.
- `zap-full-scan.py`: crawls and performs **active scanning**, requiring an authorized environment/scope and impact limits.
- `zap-api-scan.py`: imports API definitions (e.g., OpenAPI/SOAP/GraphQL depending on version support) and scans endpoints; supports a passive-only safe mode via the corresponding option.

These scripts are convenient for simple workflows; however, **authentication, AJAX, API request coverage, and multiple contexts** often require additional configuration or the Automation Framework.

### 3.3. Automation Framework (AF)

AF is a **declarative YAML job pipeline**: environment/Context → import/crawl → passive scan wait → active scan (if permitted) → tests/alerts → report. It makes version-controlled security workflow reviews easier than invoking a scattered sequence of API calls.

### 3.4. ZAP container

**A container is only packaging and isolation**, not what decides passive vs. active scanning. Inside a container you can run a packaged scan, `zap.sh -daemon`, or `zap.sh -cmd -autorun ...`.

**Misconception:** "Running Docker means the scan is headless, safe, and complete." No. A container can still hit production, lose authentication, retain sensitive artifacts, or run out-of-scope active checks if misconfigured.

## 4. DAST Architecture in CI/CD

```mermaid
flowchart TD
    A["PR / release candidate"] --> B["Build + deploy ephemeral staging"]
    B --> C["Ready gate\nhealth + app identity + dependencies"]
    C --> D["Seed synthetic fixtures\nroles/tenants/objects"]
    D --> E["Verify login/session/authorization"]
    E --> F["Choose approved scan plan"]
    F --> G["ZAP container/headless"]
    G <--> H["Allowlisted staging routes"]
    G --> I["Findings + coverage + diagnostics"]
    I --> J["Redact and classify evidence"]
    J --> K{"Execution + coverage + policy?"}
    K -->|"PASS"| L["Merge/release within declared scope"]
    K -->|"FAIL/INCONCLUSIVE"| M["Fix/triage + rerun"]
    L --> N["Revoke QA tokens + cleanup"]
    M --> N
```

**Running ZAP itself is only one stage.** If the application is not ready or login is not verified, the scanner can "succeed" at the process level without testing business routes.

### 4.1. A CI run must answer five questions

1. **What build?** Is staging running the exact image/commit of the PR?
2. **What scope?** Which hosts/methods/paths is ZAP allowed to touch?
3. **Which identity?** Have anonymous, test viewer, test editor, test admin... logged in successfully?
4. **What coverage?** Do mandatory endpoints/operations/risk cases have evidence of being tested?
5. **What verdict?** Only when both execution and coverage are valid can alerts be used to decide PASS/FAIL.

## 5. Preflight: Mandatory Preconditions Before Scanning

| Condition | How to Verify | When Missing |
|---|---|---|
| Authorized target | Approved host/environment + owner | `SCOPE_NOT_APPROVED` |
| Exact build | Version/commit endpoint or deployment metadata | `WRONG_TARGET_BUILD` |
| Application ready | Health readiness + functional endpoint | `APP_NOT_READY` |
| Database/migrations/queue ready | Application-level dependency check, not just open TCP | `DEPENDENCY_NOT_READY` |
| Test data | Fixtures with objects/roles/tenants and run namespace | `SEED_INVALID` |
| Authentication | Positive control user→own object and session indicator | `AUTH_NOT_VERIFIED` |
| Negative auth control | User A→B denial and B→B success when BOLA testing is required | `AUTHZ_NOT_VERIFIED` |
| Network | ZAP container connects to the right app DNS/port/TLS | `TARGET_UNREACHABLE` |
| Scope exclusions | Does not touch destructive/admin/prod operations | `SCOPE_UNSAFE` |
| Secrets/retention | Tokens masked, report storage ACL/TTL | `DATA_POLICY_BLOCKED` |
| Scan budget | Bounded time, rate, concurrency | `BUDGET_NOT_SET` |
| Required analyzer checks | Clear spider/API auth/import/active policy | `COVERAGE_PLAN_MISSING` |

### 5.1. Liveness does not equal readiness

- **Liveness:** the process is alive.
- **Startup:** the process has started.
- **Readiness:** the service is ready to serve requests.
- **Functional readiness for DAST:** login, database fixtures, gateway routes, session/CSRF, and role policies are ready.

An HTTP `200` from `/health` does not prove `/api/private/documents` is working for a test user. DAST-ready requires **positive controls** and sometimes waiting for eventual consistency.

### 5.2. Never use real human accounts

For CI workflows, create least-privilege test identities with TTLs and sufficient roles/tenants for testing. Admin/provisioner credentials are used only during controlled seed stages and **must not be placed into the ZAP scan context** unless necessary.

### 5.3. Fixtures must be safe and isolated

Use CI run namespaces such as `qa-run-427`; object IDs that do not collide with production; synthetic data; idempotent seed/update; audited cleanup. If staging accidentally points to a production database or processes jobs outside the sandbox, **stop the scan**.

## 6. Scope: Limiting Where ZAP Is Allowed to Touch

Scope is not just a domain. In an application with multiple microservices, redirects, CDNs, WebSockets, or callback integrations, DAST can stray beyond expectations.

### 6.1. Identifying the target

```yaml
authorizedTarget:
  environment: isolated-staging
  origin: "http://app:8080"
  allowedHosts:
    - app
  allowedPorts:
    - 8080
  allowedPaths:
    - "^http://app:8080/api/.*$"
    - "^http://app:8080/ui/.*$"
  excludedPaths:
    - "^http://app:8080/admin/delete-all$"
    - "^http://app:8080/api/payments/settle$"
  requiredPrincipals:
    - viewer-a
    - viewer-b
  maxDurationMinutes: 15
  activeScanAllowed: false
```

**This is a synthetic scope specification schema invented for this article, not an executable ZAP Context YAML**. When using ZAP, you must map it to actual Context include/exclude patterns, scan plans, app ingress/method restrictions, and network policies.

### 6.2. Avoiding accidental scans via redirects

A login flow might redirect to an external IdP, or an endpoint might redirect to `https://api.example.test`. You must determine:

- Whether the IdP page/domain is within the authorized scope (usually no).
- Whether auth via browser/manual import or pre-issued token is needed instead.
- Whether ZAP maintains the user/session without leaking the Authorization header to out-of-scope hosts.
- Whether redirects to production are blocked at the proxy/network layer.
- Whether an OAST collaborator or webhook causes the target to send outbound requests.

**Do not allow ZAP to freely follow arbitrary hosts** starting from a single entry URL.

### 6.3. Exclusions must be enforced at multiple layers

- ZAP Context include/exclude.
- Spider, AJAX spider, active scan policies, and API spec imports.
- Reverse proxy/routing firewall/allowlist.
- Least-privilege auth identities.
- Application test feature flags to disable external side effects.
- Test assertions confirming no dangerous mutations occurred.

Excluding a URL from the spider does not guarantee every other script/job/plugin will avoid calling it if their individual configs are wrong. Audit outbound logs against scope.

## 7. Container Networking: The Common `localhost` Mistake

`localhost` always refers to the **network namespace of the currently executing process**.

| Where Does the Scanner Run? | What `localhost` Points To | Common Way to Specify Target |
|---|---|---|
| ZAP process on the same host as the app | Host running ZAP | `http://127.0.0.1:8080` if the app binds to that host |
| Separate ZAP container; app in another container | **The ZAP container** | Docker network DNS: `http://app:8080` |
| ZAP container; app on the host | The ZAP container | `host.docker.internal` depending on OS/setup, or explicit gateway routing |
| GitHub Actions job on VM; app as service container with published port | The job VM | `localhost:<published-port>` from the job VM; container-to-container differs |
| GitHub Actions job running inside a container with a service container | The job container | Service hostname + container port on shared network |
| Kubernetes pod scanning a service | The ZAP pod | Kubernetes Service DNS + port |

**Do not use `localhost` in a ZAP Docker command if the app is in another container**, unless you intentionally share network namespaces and have verified the exact topology.

### 7.1. Docker user-defined bridge

When both `app` and `zap` sit on the **same user-defined network**, Docker DNS resolves the app via container name/service alias:

```text
network: zap-ci-427
  app (service DNS: app, port 8080)
  zap (client sees http://app:8080)

No need to publish app port to the public Internet.
```

### 7.2. `host.docker.internal` is not universally portable

This hostname is commonly supported on Docker Desktop; many Linux setups require `host-gateway` or custom network configuration. The reliable CI pattern is **placing ZAP and the app on the same Docker network** or using explicitly configured service DNS/ingress.

### 7.3. An open port does not prove you reached the right app

ZAP could hit another service on port 8080 or a proxy error page. Preflight checks should verify:

- Host/service alias and TLS certificate.
- Version/commit marker in the health/metadata endpoint.
- An actual route beyond the homepage.
- Login/session activity of a fixture user.
- Expected synthetic response/body markers.

## 8. Packaged Scans: Choosing the Right Mode

### 8.1. Summary table

| Workflow | Primary Actions | Impact Risk | Suitable Use Case |
|---|---|---|---|
| **Baseline scan** | Traditional spider + passive scanning | Crawling may trigger GET side effects; does not actively send attack payloads | PR smoke/low-impact DAST in authorized staging |
| **Full scan** | Spider + active scan | Can fuzz, mutate state, consume resources | Release candidate on isolated disposable staging |
| **API scan** | Import API definition then scan operations | Active by mode; has a `safe` passive-only option | OpenAPI/GraphQL/API schema services |
| **AF custom pipeline** | Custom import/spider/auth/scan/report/tests | Depends on the jobs you enable | Complex SPA/API/auth/CI policies |
| **ZAP daemon + API client** | Step-by-step API orchestration | Depends on caller/scripts | Workflows requiring tight orchestration |

### 8.2. Baseline does not mean zero side effects

Even though the **passive** scanner only inspects observed requests/responses, the **spider still sends HTTP requests**; a poorly designed application might attach deletion to a GET request or trigger emails/webhooks when the crawler follows links. Use only on authorized staging with exclusions and synthetic data.

### 8.3. Never enable Full Scan just because "more security is better"

Active scanning generates high request volume, modifies data, hits rate limits, triggers sensitive functionality, or affects downstream systems. You must have:

1. Explicit approval.
2. Restricted targets, methods, profiles, and identities.
3. Staging/DB/queues isolated from production.
4. Rate/time/scan policies and excluded operations.
5. Recorded rollback/cleanup procedures.
6. Impact monitoring and immediate abort on unexpected mutations.

A public/fork PR pipeline must never automatically run active scans with privileged credentials and arbitrary targets.

## 9. Packaged Baseline in Docker: First Example

This example assumes the test app is ready on **container/service alias `app` port 8080** and ZAP has access to the same Docker network `zap-ci-427`. Returned data is entirely synthetic. The command below targets a POSIX shell in CI; adjust quoting and mount paths on Windows.

```bash
# Lab-only. Network and app must already exist and be authorized.
# Create a writable report directory on the CI host.
mkdir -p ./zap-artifacts

# Pin an approved ZAP image version/digest in real CI.
docker run --rm \
  --name zap-baseline-427 \
  --network zap-ci-427 \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
    -t "http://app:8080" \
    -m 2 \
    -J baseline.json \
    -r baseline.html
```

**Warnings:**

- The `stable` image tag illustrates syntax only. Real CI must **pin a tested digest or version** and record provenance; do not use floating tags for release baselines if policy requires reproducibility.
- `zap-artifacts` is simply a **mounted directory**; the ZAP container needs appropriate write permissions. Some runners/images differ in UID, so permissions must be configured safely.
- `-m 2` typically limits the **spider duration (minutes)** of packaged baseline, not the total job timeout. CI still needs a **job-level timeout**.
- `-J`/`-r` specify JSON/HTML report filenames; verify the script's option semantics in your pinned image.
- ZAP reports can record sensitive URLs, headers, or evidence; **never publicly upload the entire file automatically**.
- From inside the container, ZAP must call `http://app:8080`, not `http://localhost:8080` in this example.

### 9.1. Interpreting results responsibly

If the script returns `0` and `baseline.json` has 0 alerts, you must still verify:

- Did ZAP generate HTTP traffic to the right app?
- Did the spider discover expected API routes or only the homepage?
- Were URL include/exclude rules accurate?
- Was the scanner logged in as the required test user?
- Did `passiveScan-wait` or the packaged script wait for the passive queue to drain?
- Were there request failures, redirects, `401`/`403`s, or exceptions?
- Were all mandatory controls/rule IDs enabled in the rule configuration?

**0 alerts can mean 0 alerts within what the crawler saw, not that the application is completely secure.**

## 10. Packaged Scan Options and Alert Policy

ZAP packaged scripts are designed to produce **reports + process status** and support **rule configuration**. Common parameters include:

| Parameter | Common Role | What to Check |
|---|---|---|
| `-t` | Target URL/API definition | Within scope and on the right network? |
| `-m` | Spider duration limit in some packaged scans | Do you also have a job-level timeout? |
| `-r` | Output HTML report | Any leaked HTTP evidence/tokens? |
| `-J` | Output JSON report | Is output stable enough to parse in your CI version? |
| `-w` | Output Markdown report (if supported by script) | Do not auto-upload raw reports |
| `-c` | Load rule configuration from local file | Are version/rule IDs/actions reviewed? |
| `-g` | Generate packaged script rule config template | Review template before using |
| `-j` | May enable AJAX spider in some packaged scans | Are browser runtime/quota/network supported? |
| `-z` | Pass additional options to ZAP startup | Do not disable API key or expose secrets in logs |
| `-I` | Some packaged scans allow ignoring WARN exit codes | Do not use to hide mandatory security rules |
| `-n` / `-U` | Context and user in supported workflows | Are Context and auth identity verified? |

**Not every option applies to every script or version.** Check `zap-baseline.py -h`, `zap-full-scan.py -h`, and `zap-api-scan.py -h` in your pinned image. Do not treat this table as a substitute for CLI help.

### 10.1. Rule config must not become a list of disabled alerts

A packaged script can accept a config file mapping rule IDs to actions such as `IGNORE`, `WARN`, or `FAIL`. Generate a template with `-g` and review it with AppSec instead of guessing IDs. Below is a **policy-oriented example**, not a complete config file:

```text
Required verified rule IDs:
  agreed high-confidence issues -> FAIL
  low-confidence/informational   -> WARN
  false positives with review    -> narrow approved exclusion

Critical missing rule or parse error:
  INCONCLUSIVE_COVERAGE, never PASS

No blanket IGNORE or -I on all warnings
```

**Rule IDs are product/version identifiers** that may change or be absent depending on installed add-ons. Do not assume `10020` maps to a specific issue without inspecting the exact rule/alert in your version.

### 10.2. Never rely solely on exit code as the entire security verdict

Packaged scans commonly follow the convention **0 = no FAIL/WARN per policy, 1 = FAIL present, 2 = WARN present without FAIL, 3 = other error**, though you should confirm this in the exact script release you run. Even when that convention holds:

- `0` does not by itself prove crawling, authorization, or route coverage.
- `2` may be a warning requiring review rather than a release-blocking vulnerability.
- `3` is a scanner/infrastructure failure, not "no vulnerabilities".
- Some CI systems swallow exit codes via `|| true`, `continue-on-error`, or pipes without `pipefail`.
- `-I` can change how WARN affects the exit code while **not** removing findings from the report.
- If a custom wrapper converts every exit code to `0`, the gate loses its signal.

Always separate **execution status, coverage status, and risk verdict** into distinct fields.

### 10.3. Pinned versions enable comparability

```yaml
scannerProvenance:
  product: OWASP ZAP
  image: "ghcr.io/zaproxy/zaproxy"
  imageTag: "approved-pinned-version"
  imageDigest: "record-actual-sha256"
  packagedScript: "zap-baseline.py"
  scriptOptions: "recorded-and-redacted"
  addOnVersions: "record-from-run"
  scopePolicyVersion: "zap-ci-policy-v3"
```

Never place a fake `imageDigest` into a pipeline as integrity proof. Real CI must pin a vetted digest/release and record the actual digest executed by the engine.

## 11. Full Scan: Adding Active Scan Only When Authorized

Full Scan can be used when the target is an **isolated staging environment**, fixtures are disposable, credentials are restricted, and the scan program permits active probes. Never run it by default on every PR against production systems.

### 11.1. Full scan example *not for production*

```bash
# Only an isolated throwaway app with explicit active-scan approval.
docker run --rm \
  --network zap-ci-427 \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-full-scan.py \
    -t "http://app:8080" \
    -J full-scan.json \
    -r full-scan.html
```

This example shows how the script is invoked, **not a recommendation to run it before safety gates are in place**. In operation, pin the digest, use a narrow Context/scan policy, cap request rate/concurrency/duration, block out-of-scope outbound traffic, and use dedicated test identities.

### 11.2. What does active scan do differently from passive?

- **Passive:** Analyzes observed HTTP messages without sending extra attack requests just to execute passive rules. However, the crawler preceding it still **sends requests**.
- **Active:** Actively mutates requests/inputs to probe for risks; may invoke operations repeatedly or create unintended data.
- **Authenticated active:** A session with write privileges increases probe impact.
- **AJAX/browser:** Can click/submit forms; even without active rules enabled, browser automation can cause mutations.

**Never judge impact solely by labels like "baseline", "passive", or "spider".** Inspect the behavior of the full workflow and design test applications to avoid destructive operations.

### 11.3. Active scan can corrupt business data

Sensitive endpoints must be excluded or mocked:

- `POST /payments/settle`, money transfers, transaction creation.
- `DELETE /users/{id}` or bulk deletion.
- File uploads with external processing.
- Triggering emails/SMS to real customers.
- Webhooks/outbound integrations.
- Triggering long-running jobs or large datasets.
- Logout/token revocation or secret rotation.
- Admin settings/config changes.

When an endpoint is only safe for specific parameters/methods, use policies more precise than coarse path regexes along with least-privilege accounts; consider splitting active scans to cover only an approved subset.

## 12. API Scan: OpenAPI/GraphQL Does Not Replace Identity Checks

Many APIs lack HTML links; spidering only the homepage may never hit `POST /api/documents`, routes requiring custom headers/bodies, or GraphQL mutations. An **API definition** tells ZAP about operations and inputs.

### 12.1. OpenAPI must match the exact app/version

Before running an API scan, verify:

- `openapi.json` matches the running build exactly.
- `servers` and URLs do not point to production.
- `paths`/HTTP methods/schemas are complete.
- Required headers/content types and auth schemes are properly configured.
- Unsupported constructs, external refs, or schema import warnings are recorded.
- Disabled endpoints and destructive operations are excluded from active probes.
- API schemas can miss runtime routes due to feature flags or deployment drift.

### 12.2. API scan safe mode example

```bash
# Lab-only: OpenAPI document served by the isolated app.
# -S is typically the packaged API scan safe mode (skip active scan).
docker run --rm \
  --network zap-ci-427 \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
    -t "http://app:8080/v3/api-docs" \
    -f openapi \
    -S \
    -J api-passive.json \
    -r api-passive.html
```

**Verify** `-f openapi` and `-S` in your pinned version. The goal here is API import + passive-only mode, **not** an active fuzz pass. This lesson only illustrates the command; results/coverage were not executed.

### 12.3. Active API Scan requires a separate decision

Without the safe option, packaged API scanning can actively scan operations according to script/add-on logic. Thus a difference of a single flag can dramatically increase impact. Enable active scanning only after risk approval, with isolated fixtures, route exclusions, and network safety gates.

### 12.4. GraphQL requires operation-level coverage

A single `POST /graphql` endpoint may represent dozens of operations. Importing a schema does not guarantee ZAP sent valid queries/mutations, auth headers, nested object IDs, or BOLA checks. You need:

- Operation inventory: queries, mutations, field-level permissions.
- Viewer/editor/admin/tenant test identities.
- Input variables populated with matching fixtures.
- Positive/negative controls for private objects.
- Exclusion of side-effecting mutations from generic active scans.
- Separation of GraphQL errors inside HTTP `200` responses from security PASS.

If schema introspection is disabled in staging, supply an approved schema document or targeted test scripts rather than recklessly enabling production introspection.

## 13. ZAP Automation Framework: YAML Describing a Job Pipeline

For multi-step workflows that require version control, the **Automation Framework (AF)** is typically clearer than issuing disconnected API calls:

```text
Environment:
  - one or more Contexts (URL patterns, auth, session)
  - variables and script settings
  - policies, failOnError / failOnWarning where supported

Jobs:
  - import OpenAPI/GraphQL if needed
  - spider / spiderAjax if appropriate
  - passiveScan-wait
  - activeScan only with explicit permission
  - report
  - tests / assertions of alert counts or rules
```

Features/job lists/parameter names **depend on ZAP version and add-ons**. Running `zap.sh -cmd -autorun <plan.yaml>` is the common way to execute the Automation Framework and exit; versions may differ in invocation details. Do not confuse AF YAML with Docker Compose YAML.

### 13.1. How do AF and packaged scans differ?

| Aspect | Packaged Scripts | Automation Framework |
|---|---|---|
| Ease of running baseline | Very convenient | Requires writing a YAML plan |
| Custom steps | Limited to script/options | Explicit by job types |
| Auth/multi-user contexts | Options available, may need context file | Context/users configurable in plan per support |
| JSON/HTML reports | Built-in options | Report job with configurable templates |
| Scope control | Target/options/config | Env Context include/exclude, job-specific |
| Regression review | Shell args + generated config | Code review of YAML plan |
| Active scan safety | Choice of script and options | Explicitly include/exclude active job |
| Failure policy | Exit code convention | AF error/warning/tests semantics |

Choose the simplest approach that satisfies requirements; do not assume the Automation Framework automatically detects more issues.

## 14. Minimal Automation Framework Plan: Crawl + Passive + Report

Example **only for an authorized test app**:

```yaml
env:
  contexts:
    - name: ci-staging
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/admin/.*"
        - "http://app:8080/api/payments/settle"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: spider
    parameters:
      context: ci-staging
      maxDuration: 2

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: traditional-html
      reportDir: /zap/wrk
      reportFile: zap-passive.html
```

### 14.1. Invoking AF via Docker

Save the sample YAML as `zap.yaml` in a **mounted directory**; creating that file is managed by CI/repo, **this lesson does not create files outside the lesson Markdown**:

```bash
docker run --rm \
  --network zap-ci-427 \
  -v "$PWD/zap-plan:/zap/plan:ro" \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autorun /zap/plan/zap.yaml
```

**Checks required before applying:**

- `zap.sh`, the `spider`/`passiveScan-wait`/`report` jobs, and YAML fields must be confirmed against AF docs for the pinned image.
- The plan has no **activeScan job**; the spider can still send requests with side effects.
- ZAP Context `includePaths/excludePaths` use regex; verify anchored patterns and redirects.
- `failOnWarning: false` does not mean ignoring all security risks; CI policy must still inspect alerts/coverage independently.
- The `traditional-html` AF report template must exist in installed add-ons/image; choose a JSON report if CI needs to parse it.
- The AF plan itself contains no secrets; auth config requires controlled secret injection.
- Test against sandbox fixtures and review the report/HTTP history before using in production-like pipelines.

### 14.2. Adding a JSON report cleanly

You can add a second `report` job using a JSON template supported by your image/add-ons, such as `traditional-json` if supported by your release:

```yaml
  - type: report
    parameters:
      template: traditional-json
      reportDir: /zap/wrk
      reportFile: zap-passive.json
```

This is a **snippet inserted into `jobs`**, not a complete standalone YAML file. JSON reports require schema validation and redaction; **do not** mark security PASS merely because a file named `zap-passive.json` exists.

## 15. Context, Authentication, and Session: Three Different Layers

A scanner runs "authenticated" only when **each required request is sent with the right identity** and the session remains valid. Configuring a Context does not by itself prove the user logged in.

### 15.1. Context

A **Context** defines the set of URLs belonging to an application and can bind auth, session, users, technology, and exclusions. You need:

- The right base origin for the app.
- Explicit include/exclude paths.
- An auth method matching form, HTTP auth, OAuth/OIDC, or scripts.
- Session management/cookies/token refresh matching your stack.
- Reliable logged-in/logged-out indicators.
- Multiple users when role/tenant scenarios are required.
- Defined TTL and scope for user credentials.

### 15.2. Authentication

For SPA/OIDC or API bearer tokens:

- Login may require browser redirects or an approved direct API flow.
- CSRF tokens may be hidden form fields or headers; do not hardcode expired tokens.
- API JWTs have expiration/refresh and may require rotation/refresh within the scan window.
- OAuth/OIDC redirects through an external IdP out of scope: do not active scan the IdP.
- Do not bypass MFA/CAPTCHA autonomously; use approved QA auth arrangements or seeded sessions.
- Test sessions should be created by a trusted setup job; never print credentials in CI logs.

### 15.3. Logged-in indicator

Do not check only HTTP status `200`, because a login page or GraphQL error can return 200. Verify:

- Authenticated `/api/me` returns the expected `userId`/role/tenant.
- Protected routes return the expected user's fixture marker.
- Anonymous/expired tokens are denied per policy.
- ZAP sessions/HTTP messages are not redirected to login.
- The scanner does not carry the wrong identity onto another request.
- If the session expires mid-scan, **abort/INCONCLUSIVE** instead of reading the login page and reporting 0 vulnerabilities.

### 15.4. Role/tenant matrices sit outside generic alert counts

```text
A=viewer tenant 1 owner docA
B=viewer tenant 1 owner docB
C=viewer tenant 2 owner docC

A→docA : ALLOW (positive control)
B→docB : ALLOW (positive control)
A→docB : DENY (horizontal ownership)
A→docC : DENY (cross tenant)
A→shared docB : ALLOW only if explicit grant
Anonymous→docA : DENY
```

ZAP can use Context/users to crawl authenticated flows, but **BOLA requires business-specific assertions**; combine it with targeted API/Playwright tests. Never treat 403 on all requests as security success: positive controls are required to prove endpoints are actually reachable.

## 16. SPA/AJAX Spider and Browser Coverage

Traditional spiders rely on HTTP/HTML links and forms. An SPA with JavaScript-generated routes, lazy loading, or authenticated navigation may require **AJAX Spider/browser automation**. However, browser crawling does not automatically yield:

- The right logged-in session and role.
- The right interaction sequence (modals, forms, buttons, wizards).
- The right frontend build/feature flags.
- Data fixtures needed to reveal protected pages.
- Coverage for hidden/private API operations.
- Context-specific DOM sink checks.
- Limits against clicking destructive forms.

### 16.1. Signs the traditional spider lacks coverage

- ZAP only sees `/`, `/login`, and static assets.
- Manual browser traffic shows many `/api/**` calls missing from ZAP history.
- SPA routes navigate via a JS router without `<a href>` links.
- APIs use POST or GraphQL operations that were not imported.
- Protected data only appears after seeding/test role-specific claims.
- ZAP receives `401` or login redirects for APIs.

### 16.2. Layered remediation approach

1. Import a valid OpenAPI/GraphQL schema when applicable.
2. Enable the ZAP AJAX spider with a verified browser runtime.
3. Supply an authenticated session and verification steps.
4. Use Playwright in the lab to drive authorized navigation/requests before passive observation or targeted tests.
5. Compare harvested routes from network logs against the **expected routes list**.
6. Exclude destructive operations and set time budgets.
7. Report unseen parts as `COVERAGE_GAP` rather than treating 0 alerts as safe.

### 16.3. AJAX spidering also has impact

Browser automation can click "Delete", "Send", "Submit", or logout if the app renders them as crawlable links/buttons. Do not enable auto-click against production. Use protected test flags, fixture identities, exclusions, and resettable seed data.

## 17. Headless Daemon and ZAP API: Protecting the Control Plane

Using the ZAP API lets an orchestrator add a Context, import specs, spider, wait for passive/active scans, and export reports. However, the **ZAP API is a sensitive control plane**: it can access HTTP history, session data, and trigger scans.

### 17.1. Running ZAP daemon on a local trusted CI VM

Illustrative example if `zap.sh` is available on an authorized CI VM:

```bash
# ZAP_API_KEY comes from trusted CI secret store.
# Do not echo/log the key; protect process arguments and host.
./zap.sh -daemon \
  -host 127.0.0.1 \
  -port 8090 \
  -config api.key="$ZAP_API_KEY"
```

Bind `127.0.0.1` only if the API client is on the **same VM/network namespace**. If the scanner is in a container and the CI client is outside, do not blindly switch to `0.0.0.0` and publish it publicly; use a private network, firewall, API authentication, and allowlisted API origins per ZAP docs.

### 17.2. When the API runs in Docker

- If the ZAP API client is on the same Docker user-defined network, use private service DNS and do not publish the port.
- If the CI host must call the daemon, bind only the necessary interface (e.g., loopback) and protect auth and network access.
- Never disable the API key: avoid `api.disablekey=true` even if seen in old demo snippets.
- Restrict API address access so arbitrary websites/hosts cannot invoke the API.
- Do not retain tokens/cookies in the daemon session after a run.
- Implement daemon liveness/ready checks before sending API calls, plus job timeouts and cleanup.

### 17.3. Never put secrets into query strings or logs

A ZAP API call may require an API key. Whether passed via header or parameter depending on API/version, logs or proxies can capture it. Use secure clients, secret masking, least-privilege/short-lived keys, and restricted routes. In Docker commands, args/env can also be read by users with host access; secure the runner host and avoid shared public runners for sensitive secrets.

### 17.4. Why you should not control ZAP using fixed sleeps

```text
start zap
sleep 10
run scan
sleep 30
read results
```

Fixed sleeps may be too short when CI is slow or wasteful when fast. Use **bounded polling** on readiness, job progress, and completion statuses; on timeout, return `INCONCLUSIVE_TIMEOUT` rather than assuming the scan finished. Never block indefinitely and never report "no vulnerabilities" if the scan has not completed.

## 18. Readiness and Session Preflight: Conditional Waits, Not Blind `sleep`

Starting the application container and immediately sending ZAP requests can produce `Connection refused`, `502`, or a maintenance page. Plain `docker compose depends_on` only orders startup and **does not guarantee functional readiness** without proper health checks and conditions.

### 18.1. Readiness from ZAP's exact network

In CI on the same Docker network `zap-ci-427`, test with a containerized HTTP client:

```bash
# Lab-only, using the same Docker network as ZAP.
NETWORK="zap-ci-427"
TARGET="http://app:8080"

ready=0
for attempt in $(seq 1 30); do
  if docker run --rm --network "$NETWORK" \
      curlimages/curl:8.11.1 \
      --fail --silent --show-error \
      --connect-timeout 3 --max-time 5 \
      "$TARGET/actuator/health/readiness" \
      >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "DAST_PRECONDITION_FAILED: app not ready" >&2
  exit 20
fi
```

This is an **illustrative POSIX shell pattern**; the Spring Boot Actuator endpoint must be enabled and accessible per policy. The `curl` image should also be digest-pinned in real CI. Where Actuator readiness probes are unavailable, use another approved endpoint **demonstrating functionality** without exposing sensitive actuators publicly.

### 18.2. Functional readiness beyond health

A `200` on health does not prove fixtures are seeded or login works. Also verify:

- App/ingress returns the right `buildSha`/release marker.
- DB migrations are complete, and search index/cache eventual consistency meets requirements.
- Test identity A logs in and reads object A successfully.
- Test identity B logs in and reads object B successfully.
- A→B private object access is denied per policy.
- CSRF/header/token refresh flows are valid.
- Network/DNS from inside the ZAP container reaches the right target.
- External side effects are stubbed/disabled for the lab.

### 18.3. Failed preflight must block the scanner

```text
APP_NOT_READY / WRONG_BUILD / SEED_INVALID / AUTH_NOT_VERIFIED
  → DO NOT START ACTIVE SCAN
  → mark DAST NOT_RUN or INCONCLUSIVE
  → attach redacted readiness evidence
  → cleanup isolated environment
```

Never substitute logic like "if login fails, just run an anonymous scan and count private routes as checked."

## 19. GitHub Actions Example: Isolated Network + ZAP Baseline

The following example is an **architectural learning pipeline skeleton**, not an executed production workflow. It assumes the repository contains a `Dockerfile` building an app listening on port `8080` with a `/ready` endpoint. In real CI, image names, health/paths, artifacts, scan configs, runner identity, and pinned digests must be adapted to your project.

```yaml
name: zap-dast-lab

on:
  workflow_dispatch:
  pull_request:

permissions:
  contents: read

jobs:
  baseline-dast:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    env:
      ZAP_IMAGE: ghcr.io/zaproxy/zaproxy:stable
    steps:
      - name: Checkout target revision
        uses: actions/checkout@v4

      - name: Build and start isolated lab app
        shell: bash
        run: |
          set -euo pipefail
          NETWORK="zap-ci-$GITHUB_RUN_ID"
          APP="app-$GITHUB_RUN_ID"
          docker network create "$NETWORK"
          docker build --tag app-zap-ci:local .
          docker run -d --name "$APP" --network "$NETWORK" \
            app-zap-ci:local
          mkdir -p zap-artifacts

      - name: Verify functional readiness
        shell: bash
        run: |
          set -euo pipefail
          NETWORK="zap-ci-$GITHUB_RUN_ID"
          APP="app-$GITHUB_RUN_ID"
          ready=0
          for i in $(seq 1 30); do
            if docker run --rm --network "$NETWORK" \
              curlimages/curl:8.11.1 \
              -fsS --max-time 5 "http://$APP:8080/ready" \
              >/dev/null; then
              ready=1
              break
            fi
            sleep 2
          done
          test "$ready" -eq 1

      - name: Run ZAP Baseline (passive)
        shell: bash
        run: |
          set -u
          NETWORK="zap-ci-$GITHUB_RUN_ID"
          APP="app-$GITHUB_RUN_ID"
          docker run --rm --network "$NETWORK" \
            -v "$GITHUB_WORKSPACE/zap-artifacts:/zap/wrk:rw" \
            "$ZAP_IMAGE" zap-baseline.py \
              -t "http://$APP:8080" \
              -m 2 \
              -J baseline.json -r baseline.html
          status=$?
          echo "ZAP_SCAN_EXIT=$status" >> "$GITHUB_ENV"
          exit 0

      - name: Validate result and security gate
        shell: bash
        run: |
          set -euo pipefail
          test -s zap-artifacts/baseline.json
          # Mandatory: replace this skeleton check with a trusted
          # validator for scope, authentication, rule config and
          # the ZAP report schema/version before production use.
          if [ "$ZAP_SCAN_EXIT" -ne 0 ]; then
            echo "ZAP returned nonzero; review alerts/errors." >&2
            exit 1
          fi
          echo "Lab baseline completed; production coverage gate TBD."

      - name: Remove isolated containers and network
        if: always()
        shell: bash
        run: |
          docker rm -f "app-$GITHUB_RUN_ID" || true
          docker network rm "zap-ci-$GITHUB_RUN_ID" || true
```

### 19.1. Improvements required before production use

1. **Pin actions:** `actions/checkout@v4` is an illustrative tag; production should pin an approved commit SHA.
2. **Pin scanner/curl images:** tags `stable` or `8.11.1` are not immutable supply-chain identities; use vetted digests.
3. **Branch trust:** Fork PRs must not run privileged builds/scans receiving cloud secrets; restrict runner/network and token permissions.
4. **Trusted deployment:** Building/testing PR code in a sandbox may run untrusted Dockerfiles/scripts; do not grant host Docker socket or production tokens indiscriminately.
5. **Complete readiness:** `/ready` is just one probe; test login, test data, and target build beyond the skeleton.
6. **Network isolation:** Host/container aliases must match; block lab access to production DBs and the Internet per policy.
7. **Explicit scan config:** Define Context, exclusions, alert rule policy/mandatory routes, and an approved scan time budget.
8. **Exit handling:** The example intentionally records the exit code and checks it in a later step; never treat `exit 0` in the scan step as PASS.
9. **Coverage check:** Measure endpoint/method/identity counts, failure counts, and passive completion; `test -s` only proves the file is non-empty.
10. **Report handling:** The example **does not upload artifacts**, because raw HTML/JSON may contain credentials/PII; require redaction, access restrictions, and TTL if uploaded.
11. **Cleanup:** `if: always()` runs on job failure/cancellation per CI semantics; still plan orphan resource cleanup if the runner crashes hard.
12. **Resource limits:** Cap CPU/memory/runtime and active rule budgets when expanding to full scans.

**Important:** This skeleton does not implement a full scope/auth/budget validator; do not copy it verbatim and claim it is a production-grade security gate.

### 19.2. Do not let `exit 0` mask every error

In `Run ZAP Baseline`, `exit 0` only lets the job proceed to the evaluation step. **The subsequent step must evaluate `ZAP_SCAN_EXIT`** and the report; if deleted or skipped, the pipeline produces false PASS results. An alternative design saves `$?` to outputs and uses `if: always()` to collect artifacts, while still failing the final job if execution/coverage/risk checks fail.

### 19.3. Moving from skeleton to real policy

A production gate should run an organization-owned, protected/pinned `validate-zap-result` script with these inputs:

```text
Input:
  exact commit/build id
  ZAP image/plan/rules version
  scanner exit + stderr diagnostics
  parsed JSON report
  expected routes/methods/users
  actual requests and auth indicators
  active/passive mode and approved scopes
  exceptions + owner/expiry
Output:
  execution: PASS/FAILED
  coverage: COMPLETE/INCOMPLETE/NOT_RUN
  security: PASS/FAIL/REVIEW_REQUIRED
  overall: PASS_WITH_SCOPE / FAIL / INCONCLUSIVE
```

Never trust a PR-author-supplied result file claiming `coverage: COMPLETE`; derive observed evidence from the scanner/proxy, test scripts, and protected policy.

## 20. Docker Compose: Handling Multi-Service Setups

A project with app + database + mock IdP + ZAP can use **Docker Compose** to manage services on the same network, though service startup must still be distinguished from readiness.

### 20.1. Compose skeleton

```yaml
services:
  app:
    build: .
    expose:
      - "8080"
    environment:
      SPRING_PROFILES_ACTIVE: ci-staging
    networks:
      - zap-private

  zap:
    image: ghcr.io/zaproxy/zaproxy:stable
    profiles:
      - scan
    depends_on:
      - app
    volumes:
      - ./zap-plan:/zap/plan:ro
      - ./zap-artifacts:/zap/wrk:rw
    command:
      - zap.sh
      - -cmd
      - -autorun
      - /zap/plan/zap.yaml
    networks:
      - zap-private

networks:
  zap-private:
    internal: true
```

**This is an illustrative Compose file** and must not be created in the workspace. With `networks.internal: true`, containers cannot reach the Internet, registries, IdPs, OAST, or update feeds; account for dependencies, image pre-pulling, and permitted connections. If the target uses external OIDC, configure an approved staging IdP stub or private connectivity.

### 20.2. What Compose does not do automatically

- Does not prove the app **is ready**, even with ordered `depends_on`; health conditions and functional probes are still required.
- Does not seed the database or QA roles.
- Does not guarantee ZAP only reaches the app (other containers on the network may be reachable).
- Does not block active scanning if the plan YAML enables that job.
- Does not redact reports.
- Does not remove orphan volumes, containers, and synthetic data after the job.
- Does not protect the Docker daemon from untrusted build code.

### 20.3. When the ZAP image lacks mount write permission

Failure to create report files may stem from UID/GID or host filesystem permissions. Fix this using a **dedicated artifacts directory with minimal permissions and proper ownership**, rather than running `chmod 777` everywhere or mounting the entire workspace writable unnecessarily.

## 21. GitLab CI, Jenkins, and Kubernetes: Applying the Same Contract

Job syntax differs, while technical invariants remain similar:

| Platform | How ZAP Runs | Primary Pitfall |
|---|---|---|
| GitHub Actions | Docker CLI, service containers, or Compose | Hosted runner networking, PR secrets/permissions |
| GitLab CI | Docker executor/service aliases, DinD, or cluster runner | Service DNS `app` vs `localhost`, privileged DinD |
| Jenkins | Docker agent/pod template/VM daemon | Persistent workspace/session logs, shared credentials |
| Kubernetes | Short-lived Job in preview namespace | Service DNS/network policies/RBAC, image pulling |
| Cloud CI with tunnel | Scanner on runner outside staging network | Tunnel credentials, target/data exposure, redirects |

### 21.1. GitLab CI skeleton

```yaml
zap_passive:
  stage: security
  image: ghcr.io/zaproxy/zaproxy:stable
  script:
    - zap-baseline.py -t "http://app:8080" -m 2
        -J baseline.json -r baseline.html
  variables:
    # This assumes app is a real GitLab service alias "app"
    # and health/auth preflight ran in a trusted preceding stage.
    DAST_MODE: passive
```

This is **only a structural sketch**. If `app` is not declared as a reachable service alias on the network, the job scans nothing useful. Never use `allow_failure: true` to silently pass a mandatory security gate; to collect reports on failure, use a dedicated artifact/evidence stage with ACLs and retention.

### 21.2. Jenkins

In Jenkins, prevent a ZAP daemon from carrying sessions from build A into build B. Use containers/namespaces scoped to `BUILD_ID` and ephemeral workspaces, along with Jenkins credentials stores and least-privilege users. Explicitly configure timeouts, `finally` cleanup, and branch trust.

### 21.3. Kubernetes

A ZAP Job runs inside the preview namespace and calls `http://app.<namespace>.svc.cluster.local:8080` if network policies permit. Do not default to `localhost` or grant `cluster-admin` to the scanner. When the scan completes, delete the namespace/fixtures/tokens; never mount a service account able to modify production objects.

## 22. Reports and Sensitive Data in CI

A ZAP scan can retain **HTTP request/response histories, cookies, Authorization headers, URLs containing object IDs, response bodies, screenshots, or out-of-band callback metadata**. This data can be as sensitive as or more sensitive than source code.

### 22.1. Four artifact categories

| Category | Contents | Required Protection |
|---|---|---|
| Raw ZAP session/HTTP history | Full requests/responses, tokens, PII if misconfigured | Restricted storage, short TTL, no public uploads |
| JSON/HTML report | Alerts, affected URLs, evidence snippets | Redaction, access controls, limited retention |
| Coverage manifest | Hosts, methods, principals, routes, scan counts | No session secrets; may still be restricted |
| Aggregated security summary | Rule ID, severity, issue alias, scan verdict | Only fields approved for PRs/reports |

### 22.2. Redaction must be tested with synthetic markers

Do not merely replace the `Authorization:` string in HTML. Tokens can appear in:

- `Cookie`/`Set-Cookie`.
- Query parameters, URL fragments, or response bodies.
- JSON `access_token`, `refresh_token`, `id_token`.
- Screenshots/HAR/console logs.
- Debug exception stacks, test identity paths.
- GraphQL query variables.
- Files uploaded/retained during the session.
- DAST evidence containing private tenant objects.

Inject deliberate synthetic markers (never real secrets) and verify they do not appear in outputs, reports, or logs. When raw evidence is needed for triage, store it internally under restricted reviewer access with a TTL, and publish only the approved summary on the PR dashboard.

### 22.3. Retention and cleanup

- Raw post-scan reports may only need retention until triage completes.
- Security finding metadata may require longer audit retention.
- Staging identities/session tokens must be revoked per job.
- DB fixtures, queues, caches, and cloud resources must be deleted per run namespace.
- Canceled/timed-out CI jobs must have cleanup paths and orphan reapers.
- ZAP daemons/sessions must never carry prior build data into the next run.
- Artifact upload failures do not prove zero findings; retrieve the raw local report if still valid.

## 23. Exit Status and Test States Must Be Independent

A safe pipeline separates at least **three outcomes**:

```yaml
execution:
  zapStarted: true
  scanCompleted: true
  jsonReportParsed: true
  fatalScannerErrors: 0

coverage:
  targetBuildVerified: true
  scopeVerified: true
  requiredEndpointsVisited: false
  authenticatedSessionVerified: false

security:
  confirmedBlockingAlerts: 0
  unreviewedHighAlerts: 1
  acceptedRiskExceptionsValid: true

overall:
  verdict: INCONCLUSIVE_COVERAGE
  reason: "Auth and endpoint coverage not demonstrated"
```

This is a **synthetic record**, not native ZAP output. `confirmedBlockingAlerts=0` is insufficient to PASS because the scanner has not proven access to protected routes.

### 23.1. Recommended status set

| Status | When Used | Allow Merge? |
|---|---|---|
| `PASS_WITH_DECLARED_SCOPE` | Execution, coverage, and blocking-risk gates all PASS | Per policy |
| `FAIL_CONFIRMED` | Confirmed blocking finding exists | Block merge until fixed/approved exception |
| `REVIEW_REQUIRED` | Alert requires triage and is not yet classified | Per policy; typically blocks high impact |
| `PASS_WITH_APPROVED_EXCEPTIONS` | Real risk has approval/expiry and compensating controls | Only if policy permits |
| `INCONCLUSIVE_COVERAGE` | Failed to reach sufficient hosts/routes/auth/scan modes | Must not count as security PASS |
| `AUTH_NOT_VERIFIED` | Login/session indicator failed | Must not pass protected APIs |
| `SEED_INVALID` | Fixtures invalid/missing | Rescan after fixing seed |
| `SCAN_FAILED` | ZAP script/AF/daemon/report parser error | Fail closed |
| `SCOPE_NOT_APPROVED` | Target/methods not authorized | Do not run |
| `NOT_RUN` | Job skipped, canceled, or dependency failed | Never auto-convert to PASS |

### 23.2. Never confuse "clean security" with "no traffic"

```text
Case A:
  0 alerts
  required routes visited: 95%
  auth positive controls PASS
  passive queue completed
  missing coverage explicit

Case B:
  0 alerts
  requested route count: 0
  auth failed
  ZAP exited after hitting login

A may be meaningful within declared scope;
B must be INCONCLUSIVE_COVERAGE / AUTH_NOT_VERIFIED.
```

Do not hardcode a global "95% is enough" threshold outside policy; critical routes may require **100%** within the mandatory operation set, while an overall percentage does not reflect risk.

## 24. Quality Gate: Alert Thresholds Must Accompany Coverage

A Quality Gate can be structured around **mandatory conditions**:

1. The job ran an approved scanner version/image.
2. The target matched the exact build/commit and stayed in scope.
3. Readiness/seed/auth tests passed.
4. Expected routes/operations/methods were touched; critical ones are not missing.
5. Passive jobs finished; active jobs ran only with explicit approval.
6. Rule IDs/configs and severity mappings align with policy; no critical rules omitted.
7. The JSON report parsed cleanly without missing required fields.
8. No confirmed blocking findings exist without a valid exception.
9. High-confidence unreviewed alerts have clear owners and triage policy.
10. Artifacts and credentials comply with data handling and retention policies.

### 24.1. Decision pseudocode

```javascript
function evaluateZAP(run) {
  if (!run.scopeApproved) return "SCOPE_NOT_APPROVED";
  if (!run.targetBuildVerified) return "WRONG_TARGET_BUILD";
  if (!run.readinessVerified) return "APP_NOT_READY";
  if (!run.syntheticFixturesVerified) return "SEED_INVALID";
  if (!run.scannerCompleted || !run.reportParsed)
    return "SCAN_FAILED";
  if (!run.authVerified || !run.requiredRoutesCovered)
    return "INCONCLUSIVE_COVERAGE";
  if (!run.scanPlanAndRuleCoverageVerified)
    return "INCONCLUSIVE_COVERAGE";
  if (run.confirmedBlockingFindings > 0)
    return "FAIL_CONFIRMED";
  if (run.unreviewedBlockingAlerts > 0)
    return "REVIEW_REQUIRED";
  if (run.acceptedRisks > 0)
    return run.allExceptionsValid
      ? "PASS_WITH_APPROVED_EXCEPTIONS"
      : "FAIL_POLICY";
  return "PASS_WITH_DECLARED_SCOPE";
}
```

This is **custom pseudocode**, not an official ZAP function. The booleans must derive from trusted evidence and protected scripts, never letting a PR author edit `authVerified: true` inside a report.

### 24.2. FAIL/WARN/INFO do not automatically equal business risk

- A `HIGH` alert can be a false positive caused by different proxy behavior.
- A `LOW` alert can have severe business impact in a specific context.
- Scanner confidence reflects detection certainty, not exploitability probability.
- A new issue after a ZAP update may stem from a new rule rather than a code regression.
- Severity/alert IDs vary across plugin/add-on versions; record provenance.
- Never allow developers to switch ZAP config rules to always WARN/IGNORE to bypass security review.

## 25. Time Budget, Rate Budget, and Cleanup

A pipeline trying to "scan as much as possible" can break CI throughput or staging stability. Set **explicit budgets**:

| Budget | Illustrative Example Only | What Must Be Measured |
|---|---|---|
| Deploy/readiness | 5 minutes | App build/DB/health, exact revision |
| Seed/auth preflight | 3 minutes | Identities, fixtures, session indicators |
| Passive baseline | 5 minutes | Spider + passive queue completion |
| Authenticated API scan | 8 minutes | Critical operations, no auth expiry |
| Dedicated active scan | Per approval | Rate, concurrency, RPS, destructive exclusions |
| Report/triage | 2 minutes | Valid JSON, redaction, storage |
| Cleanup | Bounded limit | Containers, tokens, test data, network |
| Overall CI timeout | Per platform | Never leave unbounded |

These numbers are **not prescriptive standards**. Budgets must fit real workloads, and mandatory operations must never be dropped just to make SLOs look good.

### 25.1. Fail-fast conditions

Stop before active scanning if:

- Target build/version mismatches.
- QA token/session expires.
- DB fixtures do not match roles/tenants.
- Redirects lead to production or out-of-scope hosts.
- Unexpected side effects appear after a trial crawl.
- The ZAP API/execution server lacks auth/restrictions.
- Mutation budgets/monitoring cannot be established.
- External integrations are not stubbed.
- Resource/cost/quota limits are exceeded.

### 25.2. Cleanup after both success and failure

```text
try:
  deploy isolated staging
  seed synthetic data
  preflight target and auth
  run bounded scan
  validate + redact reports
finally:
  stop/revoke test identities
  remove temporary Docker containers/network
  reset database/queue/synthetic fixtures
  revoke short-lived tokens
  remove/expire raw session/history
  record completion/partial cleanup in audit log
```

A cleanup failure must never be ignored: create an incident/ticket to resolve orphan staging resources. Never delete data outside the verified `runNamespace` and avoid wildcard recursive deletes that risk wiping other environments.

## 26. Troubleshooting: Why Did ZAP Miss the Issue?

The diagnostic table below separates **scanner false negatives, missing routes, missing login, wrong targets, and report ingestion errors**.

| Symptom | Common Root Cause | Evidence Needed | Action |
|---|---|---|---|
| `Connection refused` | App not ready, wrong hostname/port | Docker network, readiness logs | Check same-network DNS, port, health |
| Scanning `localhost` returns weird page | `localhost` is the ZAP container | Response marker/version | Switch to service alias `app` |
| ZAP only sees `/login` | Session/auth failure | `/api/me`, login indicator, history | Fix Context/token/CSRF, rerun |
| API returns 200 with JSON `errors` | GraphQL/logical auth error | Response body, expected marker | Validate operation outcome, not status code |
| Full scan mutates DB | Destructive endpoint not excluded | Audit log, fixture counts | Stop scan, rollback/reset, narrow scope |
| `0 alerts` after rule config change | Rules disabled/ignored | Rule config diff, plugin list | Restore policy, run regression |
| AJAX spider misses SPA routes | Browser not ready, auth expired, feature flag | Browser console/logs, route inventory | Fix driver/session/fixtures |
| API scan skips operations | Wrong OpenAPI version/`servers` or import error | Import diagnostics, spec diff | Verify import + paths/methods |
| ZAP gets `401/403` on every route | Auth token missing/expired | Positive controls, auth indicators | `AUTH_NOT_VERIFIED` |
| ZAP calls out-of-scope host | Redirects, imported servers, OAST/add-on | DNS/proxy egress logs | Stop, tighten allowlist, investigate |
| HTML report exists but JSON missing | Wrong option/template/permissions | ZAP stdout/stderr, mount ACL | Fix report step, `SCAN_FAILED` |
| Exit 0 but stale report | Reused artifact/session/run ID | Timestamps, run namespace | Ephemeral workspace, verify provenance |
| Exit 2 ignored by CI | `-I`/`|| true`/pipeline flow | Exit audit, CI script | Enforce alert policy in final gate |
| ZAP API returns 403 | API key/address restrictions | Control-plane logs | Keep protection, fix legitimate client access |
| ZAP raises false alerts | Intermediary/headers/test data cause false positives | Raw evidence, app/config review | Triage with rationale/reviewer |
| Tool too slow | Too many URLs, huge JS bundle, active RPS | Request counts, timings | Narrow scope/budget, use targeted API plan |
| Container cannot write report | Mounted volume not writable | UID/GID, permissions | Restricted writable artifact dir |
| DNS fails to resolve `app` | Containers not on same network | `docker inspect`/Compose config | Use shared private network |
| Results differ from local | Different target build, add-ons, auth, rules | Provenance manifest | Pin and compare identical conditions |
| DAST misses BOLA | Single user, missing owner fixtures | A/B test matrix | Add custom API policy regression |

**Never fix these by widening ZAP scope to the Internet or putting production credentials into CI**. Fix the missing precondition and rerun with evidence.

### 26.1. Efficient debugging sequence

1. **Target identity:** right URL, build SHA, hostname, TLS?
2. **Network:** do requests from the same Docker namespace reach the app?
3. **Readiness:** are login/database/fixtures ready?
4. **Auth:** do user indicators and protected positive controls PASS?
5. **Route discovery:** are target URLs/operations present in history?
6. **Scan mode:** passive or active, which rule IDs/scan policy are enabled?
7. **Completion:** did spider, passive queue, and active jobs finish?
8. **Report:** did JSON/HTML parse, match run ID, and complete without errors?
9. **Risk:** does alert evidence match code/runtime context?
10. **Verdict:** if any mandatory precondition is missing, conclude inconclusive.

### 26.2. Debugging scan plans requires data protection

ZAP logs/HTTP history can contain tokens or bodies. On auth errors, log **status code, route alias, user role, redacted response marker**, never printing full `Authorization`/`Cookie` values. When raw traces are needed, keep them restricted locally and expire per TTL.

## 27. Case Study: Java/Spring API + React SPA + Two Test Users

### 27.1. Simulated scenario

The **`lab-documents`** application has:

```text
React SPA:
  /login
  /documents
  /documents/:id

Spring Boot API:
  GET    /api/me
  GET    /api/documents/{id}
  POST   /api/documents/search
  PUT    /api/documents/{id}
  POST   /api/admin/reset-demo

Test data:
  tenant Alpha: user An owns docA, user Binh owns docB
  tenant Beta: user Chi owns docC
  docSharedB: B grants READ to A

Runtime network:
  app:8080 within private zap-ci network
```

**Risks to verify:** Missing security headers, cookie flags, error disclosure, input validation, and **object-level access controls**. Generic ZAP alerts do not verify BOLA on their own; custom API assertions handle that.

### 27.2. Goal-oriented job plan

| Stage | Tool/Approach | Evidence |
|---|---|---|
| Build | App CI/Docker | Image/commit digest |
| Ready | HTTP client on same network | `/ready` 200 + build marker |
| Seed | Test fixture provisioner | A/B/C objects exist; run namespace |
| Auth preflight | Test client/Playwright | `/api/me` matching role/tenant |
| Anonymous passive | ZAP baseline | Public URLs/headers/cookies |
| Authenticated API crawl | ZAP Context/AF or API import | Protected route/operation inventory |
| Browser SPA coverage | AJAX spider/Playwright | Client-side routes, API calls |
| AuthZ regression | API tests A/B/Chi | Allow/deny with positive controls |
| Active subset if approved | ZAP restricted policy | Non-destructive fixture operations |
| Results | ZAP reports + test manifest | Redacted alerts/coverage |
| Gate | Trusted CI policy | PASS/FAIL/INCONCLUSIVE |
| Cleanup | Ephemeral runner+DB | Revoke tokens, remove fixtures |

### 27.3. Expected result set

```yaml
labCoverage:
  target: "lab-documents@commit-abc1234"
  requiredChecks:
    - name: authenticated-user-A
      expected: ALLOW_OWN_DOC
      observed: NOT_RUN
    - name: authenticated-user-B
      expected: ALLOW_OWN_DOC
      observed: NOT_RUN
    - name: A-reads-B-private-doc
      expected: DENY
      observed: NOT_RUN
    - name: A-reads-B-shared-doc
      expected: ALLOW_READ
      observed: NOT_RUN
    - name: A-reads-tenant-Beta-doc
      expected: DENY
      observed: NOT_RUN
    - name: security-headers
      expected: POLICY_HEADERS_PRESENT
      observed: NOT_RUN
    - name: spa-navigation
      expected: REQUIRED_ROUTES_VISITED
      observed: NOT_RUN
  overall: NOT_RUN
```

This is a **synthetic test specification**; no checks were run while authoring this lesson. In real CI, `observed` values must come from actual responses, login evidence, and ZAP history—never copy `expected` into `observed`.

### 27.4. Positive controls are mandatory

A→A and B→B must be allowed; A→B must be denied. If A→A also returns 401, a negative test does not prove authorization. If B→B returns 404, doc B may not exist. **Never treat 401/403/404 on every request as PASS**.

### 27.5. Keep generic active scans off `reset-demo`

`POST /api/admin/reset-demo` wipes fixtures and can disrupt subsequent scenarios. Exclude it and use a QA identity without that privilege in the scanner. In a multi-tenant system, a route may be **authorized yet unsafe to fuzz**; permission to access does not mean permission to active-scan.

### 27.6. Distinguishing missing alerts from remediation

A SonarQube/CodeQL finding points to `GET /api/documents/{id}` missing an owner predicate. ZAP passive reports 0 alerts on the route. If the A/B API test proves A reads B's private content, that is a **confirmed authorization failure** even though generic ZAP reported nothing. After fixing, A/B tests, code review, comparable SAST scans, and ZAP sessions must all be run on the exact fixed build.

## 28. Reading and Verifying a ZAP Alert

A ZAP alert typically contains fields such as **plugin/rule ID, URL, HTTP method, parameter, risk level, confidence, description, evidence, solution/reference, and instances**. Exact field names vary by JSON/HTML template, add-ons, version, and API; do not hardcode a single assumed schema across versions.

### 28.1. An alert is an observation, not automatically a verified vulnerability

Suppose ZAP reports a missing security header on `GET /api/documents`. Verify:

- Is the header truly missing on the **final response** through ingress?
- Does the app return different variants (200/401/403/500, GET/POST, authenticated/anonymous)?
- Should the header be present for that response type under policy?
- Does a reverse proxy/CDN add the header in production but not staging?
- Are there duplicate instances sharing the same root cause?
- Which rule produced the severity/confidence?
- If fixed at the proxy, was the post-proxy response retested?

### 28.2. Reproduce with a minimal, authorized request

A cookie flag finding can be verified with a **harmless request** to staging inspecting `Set-Cookie` attributes, without attacking anything. For input-validation alerts, choose synthetic markers without damaging data. Never paste raw Authorization headers or session IDs into issue trackers.

### 28.3. False positives, accepted risks, and not covered

| Label | When Used | Evidence |
|---|---|---|
| `FALSE_POSITIVE` | Observation does not match the claim | Actual HTTP response/config/guard proof |
| `CONFIRMED` | Rule claim is accurate and risk applies | Reproduction and context |
| `ACCEPTED_RISK` | Finding is real but deferred with approval | Owner, expiry, controls, approval |
| `NOT_APPLICABLE` | Check falls outside the real system's scope | Architecture/asset inventory |
| `COVERAGE_GAP` | Scanner never reached route/login/method | Route inventory + request logs |
| `INCONCLUSIVE` | True/false cannot be determined yet | Missing evidence/blocked preconditions |
| `FIX_VERIFIED` | Source/runtime properly fixed and retested | Before/after evidence + tests |

**Do not set a ZAP warning to `IGNORE` just to turn CI "green" without a triage decision.** Choose `WARN` or `FAIL` based on threat model and confidence, with an assigned owner for verification.

### 28.4. False positives caused by bypassing a proxy do not excuse the whole system

If ZAP scans an internal app directly without going through ingress, certain headers/cookies may differ from external responses. A finding on a **direct scan endpoint** might not mirror production, yet it reveals that DAST scope/topology is wrong. Scan/test through the actual authorized deployment path or document the limitation; never dismiss an entire rule family as `FALSE_POSITIVE`.

## 29. Connecting ZAP with Semgrep and CodeQL

DAST and SAST differ in their **vantage point**:

```mermaid
flowchart LR
    R["Application source"] --> S["Semgrep\npatterns/taint"]
    R --> Q["CodeQL\nqueries/dataflow"]
    R --> B["Deployed staging build"]
    B --> Z["ZAP\nHTTP/browser"]
    S --> T["Triage logical issue"]
    Q --> T
    Z --> T
    T --> F["Fix root cause"]
    F --> U["Comparable SAST + DAST regression"]
```

### 29.1. Evidence matrix

| Risk Type | Semgrep | CodeQL | ZAP + Custom Tests |
|---|---|---|---|
| SQL injection | Unsafe concat/taint patterns | Source→sink queries | Targeted runtime behavior when route is reachable |
| DOM XSS | DOM sink/source patterns | JS dataflow if properly modeled | Browser/SPA execution and context |
| SSRF | URL→client flows | Custom library/dataflow | Authorized sandbox DNS/redirect/egress tests |
| Weak cookie | Config/set-cookie code | Relevant source patterns | Final `Set-Cookie` evidence |
| BOLA | Missing guard candidates | Code-level query/trace | A/B ownership and tenant assertions |
| Security headers | Source/ingress config | Config sources if modeled | Actual response at ingress |
| Build/source vulnerability | Static evidence | Static evidence | DAST may not hit or detect it |
| Runtime-only misconfig | May be missed | May be missed | Direct deployed observation |

### 29.2. One root cause can generate multiple alerts

For example, raw SQL concatenation in `OrderService.search` generates:

- A Semgrep finding at string concatenation.
- A CodeQL path from controller to JDBC sink.
- A SonarQube issue at SQL execution.
- A ZAP alert when the lab API responds abnormally to harmless input.

These may represent **one logical SQL injection finding** with multiple observations. Deduplicate by root cause/source/sink/route while preserving confidence and build metadata per tool. Never count 4 alerts as 4 separate vulnerabilities when they stem from a single risk path.

### 29.3. Never dismiss one scanner using another scanner's silence

- 0 ZAP alerts due to an expired session do not refute a CodeQL taint finding.
- 0 Semgrep alerts because a rule missed a Spring custom wrapper do not refute a ZAP observation.
- 0 CodeQL alerts when a DB module is unbuilt do not prove the API is safe.
- A ZAP finding differing from source code may stem from ingress/CDN/IdP config.
- AuthZ BOLA usually requires custom tests even when all scanners return 0.

A **unified security gate** needs to know which tool tested each risk path and with what evidence, rather than relying on a single combined alert count.

### 29.4. Remediation verification when tools disagree

```text
Original:
  SAST shows HTTP→SQL concatenation.
  ZAP may or may not trigger a runtime signal.

Patch:
  Parameterized SQL with bound values.

Evidence:
  Same source commit/build verified.
  Semgrep/CodeQL/SonarQube comparable scans.
  Unsafe positive fixture still detected.
  Safe integration test (synthetic input) passes.
  ZAP/API route coverage and auth valid.
  No stale scan rule/config regression.

Decision:
  FIX_VERIFIED only for the declared risk path.
```

## 30. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Explaining container `localhost`

The application runs in container `app` port 8080, and ZAP runs in container `zap`. The team sets target `http://localhost:8080` and gets 0 alerts.

**Task:** Explain namespaces, propose Docker network/service DNS, and list evidence confirming ZAP reached the right app.

**Guidance:** `localhost` inside ZAP is not the app; use `http://app:8080` on a shared user-defined network and verify a build marker in the response.

### Exercise 2 — Baseline vs. Full Scan

On PRs targeting a staging API holding sensitive data, a team wants to run `zap-full-scan.py` automatically.

**Task:** State the requirements for approval, fixture isolation, exclusions, and why baseline/passive may make more sense for PRs. Should full scan ever run on production?

### Exercise 3 — Confusing passive with "sends no requests"

A site uses `GET /logout` and `GET /delete?id=...` that cause mutations; the pipeline runs Baseline.

**Question:** Why do side effects still occur even though ZAP runs passive rules?

**Guidance:** The spider sends HTTP requests; apply scope/exclusions and fix the app not to use GET for destructive operations.

### Exercise 4 — OpenAPI pointing at the wrong environment

Staging `openapi.json` declares `servers` pointing to production. ZAP API Scan imports the spec and writes a report with no errors.

**Task:** Design preflight checks for spec/allowlist/network egress; conclude `SCOPE_NOT_APPROVED` when invalid.

### Exercise 5 — GraphQL returning HTTP 200 with `errors`

The scanner treats every HTTP 200 as success. User A queries user B's private object; the response contains `errors: unauthorized`.

**Task:** Write assertions checking response body and positive controls rather than relying on HTTP status alone.

### Exercise 6 — ZAP fails to log in

The app uses OAuth/OIDC and CSRF. ZAP history only contains `/login`, and the report shows 0 alerts.

**Task:** Record the appropriate status, steps to verify `/api/me`/session indicators, and how to keep the IdP out of active scope.

### Exercise 7 — Rule config disabled

After adding `-I` or configuring `IGNORE`, the packaged scan exit code changes from 2 to 0 with no code changes.

**Question:** Can you conclude the vulnerability is fixed? Which report/config/versions must be checked?

### Exercise 8 — Premature readiness

App `/health` returns 200 before migrations finish, causing protected requests to return 503.

**Task:** Design bounded readiness polling + functional tests + seed checks instead of a fixed `sleep 60`.

### Exercise 9 — AJAX spider missing a session

A React SPA only reveals `/documents` after login, and ZAP lacks cookies.

**Task:** Propose an auth preflight workflow, AJAX spider/Playwright navigation, and proof that protected routes were visited.

### Exercise 10 — ZAP report containing secrets

The raw HTML report contains `Authorization: Bearer`, cookies, and private object IDs.

**Task:** Design a redaction test using synthetic markers, a restricted artifact store, and retention; should raw reports be uploaded to public PRs?

### Exercise 11 — Baseline 0 alerts with incomplete coverage

ZAP hit 5/100 API operations; 2/5 were authenticated. The pipeline reports PASS.

**Task:** Rewrite the verdict as `INCONCLUSIVE_COVERAGE`, and propose risk-based mandatory operations plus coverage evidence.

### Exercise 12 — CI swallowing exit codes

A shell step runs `zap-baseline.py ... || true` and downstream steps do not inspect the JSON.

**Task:** Show how to capture the exit code, classify WARN/FAIL/ERROR, validate the report, and fail the final gate.

### Exercise 13 — Public ZAP API daemon

A container publishes ZAP API port `0.0.0.0:8090` and disables the API key for convenience.

**Question:** What are the control-plane risks and fixes?

**Guidance:** Never disable the key; bind private/loopback as appropriate, apply firewall/allowlists, network isolation, short-lived auth, and cleanup.

### Exercise 14 — Full Scan mutating data

An active scan sends requests to `POST /payments/settle` and generates unintended test transactions.

**Task:** Write incident containment, rollback/test data cleanup, path/method exclusions, and rescan policy.

### Exercise 15 — BOLA with A and B

A/B share the same role/tenant, each owning a separate document; the scanner only uses admin.

**Task:** Construct positive A→A, B→B; negative A→B; cross-tenant tests; shared access controls. Explain why an admin DAST scan does not prove horizontal authorization.

### Exercise 16 — Discrepancy between ZAP and CodeQL

CodeQL reports user input concatenated into SQL; ZAP has no alert at the endpoint because the route requires different test data.

**Task:** Do not auto-dismiss CodeQL; identify the DAST coverage gap, review source→sink, and design a targeted test with fixtures.

### Exercise 17 — DAST reporting a missing CSP header

Staging was scanned directly on the app bypassing ingress; the production proxy sets CSP.

**Task:** Distinguish test-topology false positives from real config, specify the exact response/path to test through final ingress, and state how to store evidence.

### Exercise 18 — Docker Compose `depends_on`

The app container has started, but the login API is not yet ready.

**Task:** Add health conditions and functional auth preflight; explain why startup order alone is insufficient.

### Exercise 19 — Warnings and policy gates

ZAP packaged scan returns WARN with no FAIL, yet one warning relates to a session cookie carrying customer risk.

**Task:** Review risk context, reviewer/exception process, and decide which rules should WARN/FAIL; never ignore all warnings by default.

### Exercise 20 — Complete assessment report

Write a `dastAssessment` containing `commit`, `targetBuild`, `scannerDigest`, `scope`, `authPositiveControls`, `expectedRoutes`, `actualRoutes`, `scanMode`, `ruleset`, `alerts`, `triage`, `artifactRetention`, and `verdict`. When auth fails, the report must be **INCONCLUSIVE** even if the alert count is 0.

### Exercise 21 — Tearing down staging after CI failure

The runner is canceled after creating a fixture namespace before cleanup runs.

**Task:** Design resource labels/TTLs/reapers, token revocation, and owner alerts while avoiding deleting another run's data.

### Exercise 22 — Distinguishing three status types

Consider three cases: ZAP script crashes, ZAP finishes cleanly but only crawls the homepage, ZAP achieves full coverage and finds a confirmed blocking bug.

**Suggested Answer:** `SCAN_FAILED`, `INCONCLUSIVE_COVERAGE`, and `FAIL_CONFIRMED` respectively; none of these cases is PASS.

### Exercise 23 — Verifying a fix across multiple scanners

After patching with bound parameters, SonarQube/CodeQL alerts clear and ZAP sees no issue.

**Task:** Specify conditions for comparable scans, verifying an unsafe positive fixture still triggers detection, valid auth/route coverage, and DB integration tests with synthetic data before marking `FIX_VERIFIED`.

### Exercise 24 — Pinning Docker image and scan rules

A pipeline uses `ghcr.io/zaproxy/zaproxy:stable`, and a week later the finding count changes.

**Task:** Record image digest, add-on/plugin versions, rule config, target build, and fixture inputs; explain why floating tags make runs hard to compare.

## 31. Checklist for Deploying Headless/Container ZAP in CI

- [ ] Target has written approval and an owner, restricted to authorized environments.
- [ ] Passive, active, and requests actually sent by spiders/browsers are clearly distinguished.
- [ ] Baseline, Full, API Scan, AF, or daemon API chosen according to risk and scope.
- [ ] ZAP image/tag/digest and add-ons are pinned with recorded provenance.
- [ ] Script options are verified via `-h` on the exact deployed version.
- [ ] PR CI runners/build steps are never given production credentials.
- [ ] Staging app is isolated from production DBs, queues, and third-party side effects.
- [ ] A build/commit marker exists to verify the exact deployed artifact.
- [ ] ZAP and the app share a network topology with explicit DNS/ports.
- [ ] `localhost` is never misused across container namespaces inside the ZAP container.
- [ ] `host.docker.internal` is used only where platform support has been verified.
- [ ] Network egress blocks production hosts and out-of-scope redirects.
- [ ] Target origin/path/method scope and exclusions have been reviewed.
- [ ] Scanner credentials follow least privilege; real user accounts are never used.
- [ ] Test data uses synthetic fixtures scoped by run namespace.
- [ ] Readiness checks cover health, dependencies, migrations, and business functions.
- [ ] Bounded polling and job-level timeouts are enforced instead of fixed `sleep`s.
- [ ] Anonymous scan scopes are explicitly declared rather than posing as authenticated scans.
- [ ] For authenticated routes, login/session/identity indicators have passed.
- [ ] `/api/me` or a protected positive control proves the active user identity.
- [ ] A/B accounts and authorization assertions exist when BOLA checks are mandatory.
- [ ] Uniform 401/403 responses across all routes are never treated as authorization PASS.
- [ ] CSRF/session refresh/expiry are handled properly or recorded as INCONCLUSIVE.
- [ ] OAuth/OIDC IdPs are excluded from out-of-scope active scans.
- [ ] OpenAPI/GraphQL specs match the build version and never point to production.
- [ ] Required HTTP methods/operations are inventoried and observed.
- [ ] AJAX spider/browser steps produce navigation/interaction coverage evidence.
- [ ] AJAX spider is prevented from clicking destructive forms outside the test plan.
- [ ] Active scans are enabled only after approval and sandbox/recovery controls.
- [ ] Destructive endpoints and external webhooks are excluded.
- [ ] Scans enforce budgets on RPS/concurrency/duration and resource limits.
- [ ] ZAP API is protected with an API key and network address policy.
- [ ] API key is never disabled, and daemon ports are never exposed publicly for convenience.
- [ ] API keys, Authorization headers, and cookies are never written to CI logs.
- [ ] AF YAML is version-controlled and reviewed; PRs cannot silently weaken security policy.
- [ ] `passiveScan-wait` or equivalent guarantees passive scan completion.
- [ ] JSON/HTML reports parse cleanly and carry the matching run ID.
- [ ] Raw ZAP sessions/histories are never uploaded in violation of data policy.
- [ ] Reports are redacted using synthetic token/PII markers and enforce TTLs.
- [ ] Rule IDs and WARN/FAIL/IGNORE actions are reviewed and pinned per release.
- [ ] `-I`/`|| true` are never used to hide warnings or fatal errors outside triage workflows.
- [ ] Exit codes are captured and evaluated by the final gate, not merely step-level PASS.
- [ ] Execution, coverage, and security verdict occupy separate fields.
- [ ] `0 alerts` is never treated as PASS if route/auth/scan coverage is missing.
- [ ] `SCAN_FAILED` and `AUTH_NOT_VERIFIED` are never turned into a security PASS.
- [ ] High-confidence/critical alerts have triage, owners, and response SLAs.
- [ ] False positives are backed by evidence matching the exact rule claim.
- [ ] Accepted risks have approval, expiry dates, and compensating controls.
- [ ] Correlation with Semgrep/CodeQL/SonarQube preserves both logical root cause and individual observations.
- [ ] Fixes require code diffs, regression tests, and comparable SAST+DAST evidence.
- [ ] Cleanup of apps, containers, networks, fixtures, tokens, and ZAP sessions runs after every job.
- [ ] Canceled/orphan CI resources have TTLs/reapers and an audit owner.
- [ ] Limitations, untested routes, and residual risks are documented.
- [ ] Never claim "the application is secure" solely because a ZAP dashboard is green.

## 32. Summary and Practical Decision Rules

**ZAP CI integration succeeds when it proves all three conditions:**

1. **The right check executed:** Correct scanner version, exact target/build, valid execution, and generated/parsed reports.
2. **The committed scope was observed:** Crawlers/API importers/browsers hit mandatory routes/operations, auth/session/fixtures held, and scan mode/rule coverage were recorded.
3. **Risks were handled honestly:** Alerts were triaged, blocking findings were fixed or received approved exceptions, false positives have proof, and runtime remediation was retested.

**Baseline Scan** is useful for lightweight passive feedback, yet still generates spider requests. **Full/API active scans** require approval, isolation, and rate/method restrictions. **Automation Framework** expresses versioned Context, spider, passive wait, report, and optional active jobs clearly. **Docker** provides packaging and isolation, but does not automatically fix `localhost` namespace errors, auth failures, missing coverage, or secret leaks. **Headless daemon** suits fine-grained orchestration, though the ZAP API is a control plane that must be secured.

Within the **DEVSECOPS_SAST_DAST** module, treat ZAP as **complementary runtime evidence** alongside Semgrep/CodeQL: SAST inspects source and taint patterns; DAST tests HTTP/browser/application behavior; role/tenant API tests verify business invariants like BOLA. Combining these techniques with readiness, fixtures, scope, evidence, and **fail-closed CI quality gates** enables DevSecOps teams to catch vulnerabilities early **without mistaking a silent scanner for a secure application**.

## References

- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — official overview of the scanner, CLI, Contexts, API, and add-ons.
- [ZAP Docker Documentation](https://www.zaproxy.org/docs/docker/) — images, packaged scans, and network/container workflows.
- [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — spider/passive packaged scan, options, and exit behavior.
- [ZAP Full Scan](https://www.zaproxy.org/docs/docker/full-scan/) — active scan packaged script and scope.
- [ZAP API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — OpenAPI/GraphQL/SOAP workflows, safe mode, and CLI parameters.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — concepts, YAML plans, environments/jobs.
- [ZAP Automation Framework Jobs](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — job types, configs, and reporting.
- [ZAP Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) — include/exclude rules, authentication, users.
- [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) — authenticated testing/session setup.
- [ZAP API Documentation](https://www.zaproxy.org/docs/api/) — API operations and security configuration.
- [ZAP AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — crawling SPAs and dynamic browser applications.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — designing scope, verifying vulnerabilities, and runtime evidence.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, BOPLA, and function-level API authorization.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — cookies/sessions, expiration, and protected identities.
- [Docker Engine Networking](https://docs.docker.com/engine/network/) — bridge networks, container DNS, and network isolation.
- [GitHub Actions Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — permissions, untrusted code, secrets, and pinned actions.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural/taint SAST and CI workflows.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow/code scanning and source-level vulnerability evidence.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — security testing, remediation, and verification in the SDLC.
