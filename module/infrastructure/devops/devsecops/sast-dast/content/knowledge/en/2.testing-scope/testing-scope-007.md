# Distinguishing SAST Source Code Scope from DAST Live Surface

In DevSecOps, a **clean SAST report** does not prove the running application is safe. Likewise, **DAST successfully scanning a URL** does not prove the entire source codebase was tested. The two techniques view the same system across two distinct boundaries:

- **SAST (Static Application Security Testing)** inspects *the code or code representations included in analysis scope*: included files, supported languages, data paths, function call sites, and detection rules.
- **DAST (Dynamic Application Security Testing)** inspects *the interactive surface of a specific deployment*: URLs, endpoints, HTTP methods, user roles, login sessions, infrastructure configuration, feature flags, and data state during the scan.

This difference determines **whether a tool even has a chance to see a vulnerability**. Scan scope does not mean full coverage, and a vulnerability may fall inside both techniques' scope yet be detected by only one due to analysis limits or test-scenario limits.

## 1. Two Types of Testing Boundaries

### 1.1. SAST Scope: What Can Be Analyzed from Code

For a SAST run, answer:

1. **Which code sources are included?** Which repository, commit, directories, and files; are monorepos, submodules, generated code, templates, test code, and IaC considered?
2. **What does the tool understand?** Languages, frameworks, syntax, rules, and inter-procedural/inter-file analysis capabilities; for tools needing a build, does the analysis database contain the exact compiled code units?
3. **Which flaw classes are hunted?** SQL injection, command injection, XSS, unsafe data handling, weak cryptography patterns, etc. Which rules are enabled/disabled, and what thresholds are set?
4. **How are inputs and execution paths modeled?** Does the tool recognize HTTP parameters as untrusted sources, query calls as dangerous sinks, and sanitization routines as valid?

**SAST can detect dangerous patterns in undeployed code**, scheduled-only code, branches toggled off by feature flags, or internal-only helpers—as long as they sit within analysis scope and matching rules exist. This provides an early-detection advantage, though it can also flag unreachable branches under current production settings.

Conversely, SAST does not inherently observe behaviors introduced by **reverse proxies, CDNs, WAFs, headers added/stripped at runtime, cloud IAM permissions, production data, runtime configs, and external service connections**. Some infrastructure configs can be checked by IaC analyzers or specialized rules if those files are scoped in, but that is an explicit input scope to declare; never assume application-code SAST verified the entire infrastructure.

### 1.2. DAST Scope: What Can Be Reached and Triggered at Runtime

For a DAST run, answer:

1. **Which deployment is being scanned?** Staging, production, or an ephemeral environment; what are the code version, image, configuration, and feature flags?
2. **Which entry points are reachable?** Hosts, subdomains, paths, routes, HTTP methods, GraphQL operations, WebSockets/APIs if supported and configured; does traffic traverse a gateway or proxy?
3. **Which identities are used?** Unauthenticated, regular user, admin, cross-tenant user; how are sessions, CSRF tokens, and MFA created and maintained?
4. **Which behaviors can be triggered?** Enabled features, test data, multi-step workflows, error conditions, quotas, and defensive system safeguards.
5. **Which operational limits apply?** Authorized targets, request/load limits, operations capable of mutating data, and hosts that must be excluded.

**DAST observes the assembled system of code, frameworks, backing services, and infrastructure.** Therefore, it can spot deployment-time flaws like session cookies missing required attributes, unsafe CORS settings, or unexpectedly exposed endpoints. Still, if a route is undiscovered, a role cannot log in, or a workflow is never traversed, DAST may miss that area completely.

An application showing no vulnerabilities across tested requests **does not mean** untested requests or other environments are free of vulnerabilities.

### 1.3. Visualizing the Two Scopes

```mermaid
flowchart TB
    subgraph S["SAST Scope: Analyzed Code"]
        A["Repository / commit"]
        B["Backend, frontend, internal libraries"]
        C["Rules, languages, and dataflow models"]
        A --> B --> C
    end
    subgraph R["Deployment and Runtime Surface"]
        D["Artifacts + dependencies + config"]
        E["Gateway / ingress / reverse proxy"]
        F["APIs, web pages, and workflows"]
        G["Roles, sessions, and data"]
        D --> E --> F --> G
    end
    C -. "Identifies suspicious code paths" .-> D
    subgraph T["DAST Scope: Observable Interactions"]
        H["Authorized target / host"]
        I["Crawl, API schema, HTTP requests"]
        J["Responses and execution evidence"]
        H --> I --> J
    end
    E --> H
    F -. "Only reachable paths" .-> I
    G -. "Privileges and state govern paths" .-> I
```

SAST primarily answers: **“Is anything abnormal inside the code we analyzed?”** DAST primarily answers: **“What did this deployment expose when we sent these interactions?”** The two questions relate, yet neither replaces the other.

## 2. SAST Scope: From Repository to Visible Code

Suppose an e-commerce system comprises several components:

```text
commerce/
├── services/
│   ├── catalog-api/       # Python: product search
│   ├── order-api/         # Java: orders, authorization
│   └── notification/      # Node.js: background tasks
├── web/                   # TypeScript: browser UI
├── packages/shared/       # Internal library
├── generated/             # Generated code
├── infra/                 # IaC, deployment config
└── docs/
```

A pipeline running Semgrep solely inside `services/catalog-api` yields useful findings for that service, but **has not inspected** `order-api`, `notification`, or `web`. You must also inspect ignore files, path selectors, language support, and how CI checks out code. Seeing `PASS` printed by a pipeline does not mean every directory was analyzed.

### 2.1. Scope Layers to Specify

| Layer | Example Questions | Risk if Overlooked |
| --- | --- | --- |
| **Repository and revision** | Scanning the exact PR commit or yesterday's default branch? | Report does not reflect code under review |
| **Paths** | Are all services, internal packages, and sources outside `src` included? | Vulnerable code sits outside the scanned file set |
| **Language and framework** | How well do rules support Java, Python, TypeScript, and the frameworks used? | Fails to recognize sources, sinks, or custom sanitizers |
| **Generated / compiled code** | Should generated code, transpiled source, or profile/feature-specific builds be analyzed? | Running code differs from analyzed code |
| **Rule configuration** | Are taint/dataflow analysis, required security rules, and proper excludes enabled? | Files are read, yet the targeted bug class goes unchecked |
| **Inter-procedural context** | Is data tracked across shared libraries, callbacks, reflection, or RPC? | Input-to-dangerous-operation path breaks |
| **Tool analysis unit** | Did CodeQL build a complete database for the target languages/build targets? | Part of the shipped product code is missing |

Note: SAST **does not necessarily read only raw source text**. Depending on the tool, it may analyze ASTs, intermediate representations, or compiled bytecode. The core principle remains **the portion of the program the tool actually loads and understands**, not simply every file sitting somewhere in the repository.

### 2.2. “Files Read” Differs from “Bugs Found”

Consider the following Python snippet:

```python
# Deliberately risky example for illustration.
def search_products(conn, keyword):
    query = "SELECT * FROM products WHERE name LIKE '%" + keyword + "%'"
    return conn.execute(query).fetchall()
```

If the file containing this snippet enters SAST, the tool **may** detect user input participating in SQL construction, depending on rules and analyzer depth. Even when the tool stays silent, ask:

- Was the file actually scanned and not matched by an exclude pattern?
- Are the language and syntax version supported?
- Is the SQL injection rule enabled?
- Does the tool recognize `conn.execute` as a dangerous sink?
- Was the tool running only simple pattern matching without dataflow tracking?

The proper fix direction is parameterized querying, e.g., with a driver supporting `?` placeholders:

```python
def search_products(conn, keyword):
    query = "SELECT * FROM products WHERE name LIKE ?"
    return conn.execute(query, ("%" + keyword + "%",)).fetchall()
```

Conclusion: **Zero findings** can mean bug-free code, unscanned code, unsuitable rules, or tool misses. SAST results must always be interpreted alongside scope metadata.

## 3. DAST Scope: From Host to User Journey

A running web application can span web servers, ingress, identity providers, API gateways, service meshes, caches, databases, CDNs, and multiple microservices. DAST observes the **callable surface**, shaped by live routing and access permissions.

Using the commerce example, suppose staging exposes these paths:

| Runtime Surface | Access Path | Test Prerequisites | When Tools May Miss It |
| --- | --- | --- | --- |
| Product search page | `GET /shop/search?q=...` | Route and sample products exist | Only scanning homepage, no crawl or URL missing from list |
| Order API | `GET /api/orders/{id}` | Logged in; account owns sample orders | No session or failing to test multiple accounts |
| Admin UI | `/admin/*` | Authorized admin test role | Running only as a regular user |
| Webhook receiver API | `POST /integrations/payment/callback` | Valid caller, format, and signature per test flow | Scanner sends only GETs without a valid request body |
| Feature-flagged functionality | `POST /api/returns` | Flag enabled and returnable order data | Scan environment has feature disabled |
| Background task | Queue message worker | Harness or controlled message injection | HTTP scanning never triggers the worker |
| Secondary domain | `https://files.staging.example.test` | Authorized host declared in scope | Scope lists only the primary host |

Addresses, routes, and hostnames above are **illustrative only** and do not represent real systems. Especially for side-effecting endpoints, use authorized test environments and data.

### 3.1. Having an Endpoint Does Not Mean the Endpoint Was Tested

DAST typically passes through a chain of prerequisites:

```mermaid
flowchart LR
    A["Host in scope"] --> B["Reachable"]
    B --> C["Exact URL and HTTP method discovered"]
    C --> D["Authenticated with right role"]
    D --> E["Required data and state present"]
    E --> F["Appropriate scenario / payload executed"]
    F --> G["Responses observed and verified"]
```

Any failed link creates a **coverage gap**:

- A scanner crawling only from the homepage may miss API endpoints not linked in HTML.
- An API returning `401 Unauthorized` or `403 Forbidden` has not had its underlying logic tested, even though a request was sent.
- A return flow active only on `DELIVERED` orders goes unexercised if the test account lacks such an order.
- Calling an endpoint via GET does not evaluate POST/PUT/PATCH/DELETE on that path.
- Receiving HTTP 200 does not verify authorization checks; test with data across multiple identities and compare behavior.

Accordingly, build the inventory around **host + method + route + role + scenario**, rather than counting crawled URLs.

### 3.2. Runtime Surface Does Not Always Match Code Paths

For example, ingress maps:

```text
External: https://staging.example.test/api/v2/orders/42
                       |
                  API Gateway
                       |
Internal: http://order-api:8080/orders/42
                       |
               controller + service + database
```

SAST can analyze controllers in `services/order-api` without knowing the external URL carries an `/api/v2` prefix if that mapping lives in a separate deployment config. Conversely, DAST sees the external endpoint through the gateway but may not know which backend handler processed it. Gateways can add/strip headers, redirect, enforce auth, rate-limit, or rewrite paths. Hence the need for a **mapping reconciling deployed routes with handler code**, especially during finding triage.

### 3.3. Surface Also Depends on Configuration and Data at Test Time

Two environments running the exact same commit can expose different surfaces:

| Aspect | Staging | Production | Consequence |
| --- | --- | --- | --- |
| Feature flags | New feature enabled | Disabled | Staging DAST sees features not yet exposed in production |
| Reverse proxy | Debug route disabled | Debug route misconfigured and open | Clean staging DAST misrepresents production |
| Test roles | Regular user only | User, admin, service account | Cannot extrapolate full authorization from one role |
| Seed data | Few order states | Rich business states | Scenarios run only on a subset of data |
| Headers/cookies | Custom security config | Different CDN/proxy policy | Runtime flaws can differ despite identical source |

When carrying conclusions from staging to production, verify **configuration and surface parity**, not just commit hashes.

## 4. Placing SAST and DAST Side by Side on One Vulnerability

Suppose the order API has this handler:

```python
# Illustrative example: app authenticates users but omits ownership checks.
@app.get("/orders/{order_id}")
def get_order(order_id: int, user=Depends(get_current_user)):
    return order_repository.find_by_id(order_id)
```

Assume user A is prohibited from viewing user B's orders.

**From the SAST perspective:**
- The code sits inside the scanned repository, so the tool can inspect the handler.
- A specialized authorization rule might flag loading an object by ID without a permission check; **generic SAST rule sets are not guaranteed** to catch BOLA/IDOR.
- Reviewers must trace `find_by_id`, dependencies, and middleware: is authorization enforced in another layer?
- If the handler file is excluded or the framework is unmodeled, SAST may emit no finding.

**From the DAST perspective:**
- Requests must traverse the gateway, authentication, and routing to hit the handler.
- The tester needs accounts A and B and at least one order owned by B. Then send an authorized request from A targeting B's order ID.
- If the API returns B's order data to A, that is behavioral proof of broken authorization on **the tested deployment**.
- An automated scan using only account A and lacking B's reference data may miss it completely.

Remediation enforces server-side permission checks, such as querying by **ID plus allowed owner/tenant**, or applying centralized authorization policy before returning data. After fixing, add regression tests for A→A, A→B, B→A, and any permitted privileged roles.

This scenario shows why asking “did we run SAST and DAST?” is insufficient. Ask **“did SAST inspect the handler, and did DAST call the exact endpoint under the right roles and states?”**

## 5. Mapping Scope Before Running Tools

An effective practice is building two independent inventories and reconciling them:

**Source Code Map for SAST**

| Item | Example Record |
| --- | --- |
| Revision | Commit SHA under review |
| Modules | `services/order-api`, `services/catalog-api`, `web` |
| Languages | Java, Python, TypeScript |
| Tools | Semgrep with selected rules; CodeQL for supported languages/builds |
| Exclude set | External downloaded dependencies, build outputs, sample examples; exclusion reasons |
| Coverage output | Count/list of analyzed files, skipped modules, inapplicable rules, analysis errors |

**Runtime Surface Map for DAST**

| Item | Example Record |
| --- | --- |
| Environment | Staging with deployment ID and image digest |
| Authorized hosts | `https://staging.example.test` |
| Endpoints | API contract/OpenAPI, crawled routes, gateway routes |
| Privileges | Anonymous, buyer A, buyer B, admin |
| Data states | Pending orders, delivered orders, cross-tenant orders |
| Methods/workflows | GET/POST per OpenAPI, checkout, refund, upload workflows |
| Coverage output | Route-method-role combinations executed, 401/403 blocks, session failures, untested routes |

Then join **code ↔ deployment ↔ route ↔ role**:

| Responsible Code | Expected Runtime Path | SAST | DAST | Remaining Gaps |
| --- | --- | --- | --- | --- |
| `catalog-api/search.py` | `GET /shop/search` | Scanned with suitable rules | Tested queries with sample data | Need advanced search edge-case tests |
| `order-api/OrderController.java` | `GET /api/v2/orders/{id}` | Scanned | Run only with buyer A | Missing buyer B and authorization cross-check |
| `notification/worker.js` | Queue consumer | Scanned | No direct HTTP surface | Need queue/message testing via harness |
| Gateway config | `/admin/*` routes/headers | No config analysis yet | Accessed as anonymous | Admin role untested; review gateway config |

This is a hypothetical inventory example. In real systems, marking `scanned` must be backed by **report artifacts and run metadata**, not just a green CI job status.

### 5.1. Linking Between the Two Maps

Use these paths to trace issues:

1. **SAST to DAST:** finding → file/function → triggering route or event → deployment running that code version → test account/data → reproducing request.
2. **DAST to SAST:** host/method/path → gateway rewrite → backend service → handler/route → commit and source file → dataflow analysis and fix.
3. **Build to both:** commit SHA, image digest, deploy config, and dependency list confirm tests refer to the exact same version.
4. **Non-HTTP functionality:** SAST can still analyze worker code, yet web DAST scanners are inappropriate coverage tools; test dynamically via messages, job runners, or corresponding interfaces.

SAST, DAST, and integration tests can jointly supply evidence for a single vulnerability; keep each source's **origin and limitations** clear.

## 6. Configuring Tools Around Predefined Scope

### 6.1. Semgrep: Specify Scan Targets and Rules

Example scanning a service directory inside a repository:

```bash
semgrep scan --config auto --json --output semgrep-order.json services/order-api
```

When reviewing outputs and logs, check scanned paths, ignored files, applied rule counts, and parse errors. `--config auto` helps start quickly, but does not guarantee rules match your project's languages, frameworks, or security policies. In a monorepo, pointing at `services/order-api` leaves other modules uncovered.

You can add team-curated rules, for example:

```bash
semgrep scan --config ./security/semgrep-rules.yml \
  --json --output semgrep-report.json .
```

The rule file path above is illustrative; it must exist before running. Avoid overly broad `--exclude` patterns that accidentally drop production code. If ignore configs exist, document ignored paths.

### 6.2. CodeQL: Databases Must Reflect Exact Code/Builds

CodeQL analyzes a database built for the chosen language and code revision. Example for a Python project:

```bash
codeql database create ./codeql-db \
  --language=python \
  --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

For compiled projects, database creation may need to trace the exact build command or use an appropriate build mode; verify file and module counts entering the database. A database built from another branch, build profile, or source root cannot represent the entire product. Producing a SARIF file alone does not prove extraction was complete.

### 6.3. OWASP ZAP: The Target Host Is Only a Starting Point

Example **passive** baseline scan on an authorized staging target:

```bash
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

Default baseline scans focus on crawling and passive scanning; they do not verify vulnerabilities requiring active interaction. Login-protected routes or endpoints documented only in OpenAPI may need API definition imports, context configuration, session management, and explicit authentication.

For authenticated apps, define a **scenario table** before scanning:

| Scenario | Account | Path | Expected Behavior |
| --- | --- | --- | --- |
| Public access | Anonymous | `GET /shop/search` | Returns valid public data |
| Read own order | Buyer A | `GET /api/v2/orders/A1` | 200, returns order A1 |
| Read another's order | Buyer A | `GET /api/v2/orders/B1` | 403 or 404 per design; zero content leaked |
| Order management | Test admin | `GET /admin/orders` | Behaves per admin privileges |
| Unauthorized admin access | Buyer A | `GET /admin/orders` | Denied |

**Do not run arbitrary active scans on production.** Probe requests can alter state, emit notifications, create orders, corrupt data, or add load. Use only approved hosts, accounts, data, and scan intensities; side-effecting cases need isolated data and cleanup mechanisms.

### 6.4. Scope-Driven Pipeline Template

```yaml
# Conceptual pseudocode, not a complete config for a specific CI system.
on_pull_request:
  sast:
    inputs: [commit_sha, service_source_paths, rule_set]
    outputs: [sast_report, analyzed_file_manifest]
  dependency_scan:
    inputs: [lockfiles, build_metadata]
    outputs: [sca_report]

on_staging_deploy:
  record_deployment:
    outputs: [image_digest, commit_sha, config_revision]
  dast:
    inputs: [approved_hosts, api_schema, test_roles, test_data]
    outputs: [dast_report, attempted_route_method_role_matrix]

on_security_review:
  reconcile_scope:
    inputs: [sast_report, analyzed_file_manifest, dast_report,
             deployment_identity, route_inventory]
    outputs: [confirmed_findings, coverage_gaps, owners]
```

This template emphasizes **scope inputs and evidence outputs**. In real pipelines, variable placement, credential handling, and artifact storage depend on your CI platform. DAST should run only after deployment finishes and passes readiness checks; reports must retain deployment metadata for traceability.

## 7. Common Misconceptions

| Claim | Why Wrong or Incomplete | Proper Interpretation |
| --- | --- | --- |
| “SAST scanned the whole repo, so we don't need DAST.” | Risks emerge when runtime, proxies, configs, and real data interact. | SAST evaluates code; DAST verifies deployed runtime behavior. |
| “DAST scanned 100 URLs, so the whole app is covered.” | One URL has multiple methods, roles, and states; APIs may lack homepage links. | Measure by endpoint, method, role, workflow, and runtime conditions. |
| “DAST didn't report SQL injection, so the SAST finding is false.” | DAST may never have reached the route, lacked valid inputs, or lacked permissions. | Trace the code path and reproduce under control before concluding. |
| “SAST flagged code behind a disabled feature flag, so delete the alert.” | Configs can change; code may be invoked in another flow or environment. | Check reachability and policy; record rationale if deferred. |
| “Same commit means identical scope.” | Configs, images, build flags, secrets, backing services, and routing may differ. | Reconcile both build/deploy versions and runtime configuration. |
| “Crawling got HTTP 200, so the route is security-tested.” | HTTP 200 only shows a response; the scanner may not have tested business rules. | Count coverage only after running scenarios and verifying outcomes. |
| “CodeQL exported SARIF, so all code was analyzed.” | The database may miss modules, languages, or build targets. | Check database creation logs and extracted code inventory. |

## 8. Measuring Coverage Without Creating False Security

No single “coverage” percentage measures total security. Instead, record indicators with explicit denominators:

**For SAST**

- Share of **expected product modules** successfully scanned on the target commit.
- Share of **eligible files** loaded by the tool, broken down by language.
- Out-of-scope files/modules with exclusion reasons.
- List of rules or bug classes targeted, plus unsupported language/framework areas.
- Rate of scan runs with parser/build/extraction errors; a report missing data does not count as complete.

**For DAST**

- Share of **expected hosts/API operations** reached, broken down by method and role.
- Share of **priority business scenarios** executed to their intended states.
- Endpoints blocked by auth, lacking data, not found, or using unsupported protocols.
- Ratio of routes imported from **API specs** vs. discovered only by crawling.
- Deployment version, configuration, scan session, and check types executed: passive, authorized active, or authenticated scenarios.

Example of an accurate summary report:

> SAST analyzed 3/4 services at commit X; the Node.js service was omitted due to an exclusion rule. DAST on staging deployment Y exercised 42/50 priority route–method combinations, 28 of which used a regular user role; admin and multi-tenant scenarios are not yet executed. No severe vulnerabilities were confirmed within tested areas, but two coverage gaps remain to be addressed.

This report is far more transparent than “SAST PASS, DAST PASS, app is secure.”

## 9. Applied Exercises

### Scenario 1: Right Repo, Wrong Version

The SAST pipeline scanned commit `abc123`, while staging runs an image built from commit `def456`. DAST flags an unfamiliar endpoint where SAST had no alerts.

**How to handle:** Verify the image's source revision, compare code and routing configs, re-run SAST on the revision that produced the artifact, or explicitly bound conclusions. Never use `abc123`'s SAST report as proof of safety for `def456`.

### Scenario 2: Route Exists, Lacks Privileges

ZAP crawls `/admin` and receives 403. Operations marks “admin tested.”

**How to handle:** Record 403 as evidence that the anonymous/current role cannot enter admin. To evaluate internal admin features, supply an authorized test admin session, suitable data, and concrete scenarios. Keep the regular-user unauthorized access scenario for authorization regression checks.

### Scenario 3: Bug in a Queue Worker

Semgrep flags an OS command execution branch fed by message content. ZAP scans all HTTP hosts and finds nothing.

**How to handle:** There is no contradiction. The worker exposes no HTTP endpoint. Trace the dataflow in code, dynamically test the queue/message consumer with authorized test data, and remediate the unsafe input handling.

### Scenario 4: Runtime-Only Vulnerability

DAST detects that session cookies lack required protection flags on the production domain; SAST finds nothing in backend source.

**How to handle:** Inspect every place cookies are issued or rewritten: application, middleware, reverse proxy, load balancer/CDN. Fix configuration at the responsible layer, redeploy, and verify via HTTP responses. Do not force a source-code SAST rule to detect every runtime proxy config.

### Scenario 5: Report Generated, One Service Missing

A monorepo holds four services. SAST runs pointed at `services/api` and outputs valid JSON. The team marks “entire monorepo scanned.”

**How to handle:** Reconcile the service catalog against scan inputs, adjust scope or split jobs by language/service, confirm successful analysis logs, and save the list of processed paths as evidence.

## 10. Checklist When Reviewing a Scan Run

| Check | SAST | DAST |
| --- | --- | --- |
| Version identification | Commit SHA, source root, rule set | Image digest/deployment, configuration, timestamp |
| Target identification | Modules, files, languages, build targets | Hosts, routes, methods, roles, data |
| Exclusion audit | Ignores/excludes, parser/build failures | Out-of-scope hosts, 401/403, uncrawlable routes |
| Suitability check | Do rules/dataflow understand the framework? | Does scanner have auth/session/API schema and workflows? |
| Finding evidence | File, line, source–sink, conditions | Request/response, session, behavior, and outcome |
| Completion evidence | Logs, counts of analyzed files/modules | Executed scenarios, connection/login failures |
| Conclusion boundaries | Only analyzed flaw types and code | Only reached runtime surface and states |

### Key Takeaways

- **SAST boundaries are the analyzed code set, code comprehension capability, and rule sets.** Having code in a repository does not guarantee it was effectively scanned.
- **DAST boundaries are the surface of a specific deployment that the scanner can trigger.** Having a URL in a report does not guarantee underlying behaviors were tested.
- **A system can contain dangerous code unexposed at runtime, or unsafe runtime behavior invisible to application-code SAST.**
- **Coverage must be reconciled via inventories of code, routes, methods, roles, workflows, commits, and deployments.** When the two maps diverge, document the gap and add matching checks.
- **Semgrep, CodeQL, and ZAP provide distinct viewpoints in CI/CD.** Results hold meaning only when scan scope, tool limits, and verification evidence are documented.
