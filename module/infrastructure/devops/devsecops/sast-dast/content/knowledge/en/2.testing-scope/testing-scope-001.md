# Defining Applications, Services, Repositories, and Environments in Scope

## Learning Objectives

After this lesson, you will be able to:

- List the **applications, services, repositories, shared components, and deployment environments** that must be reviewed before security testing.
- Identify targets testable with **SAST** (Static Application Security Testing) and targets testable with **DAST** (Dynamic Application Security Testing), and explain the gaps of each technique.
- Create a scope record containing owners, allowed boundaries, access conditions, exclusions, and approval evidence.
- Reconcile the code revision analyzed by SAST with the application version actually running to avoid false conclusions about coverage.
- Translate the agreed scope into controllable inputs for a CI/CD pipeline using Semgrep, CodeQL, or OWASP ZAP.

## 1. What Is Security Testing Scope?

In DevSecOps, **testing scope** is the clearly defined set of assets, versions, environments, interfaces, and testing behaviors. A good scope answers five questions:

1. **What is being tested?** Web applications, APIs, internal services, background jobs, internally developed libraries, repositories, or other components.
2. **Where is it tested?** Which repositories/branches/commits for SAST; which hostnames, ports, paths, and environments for DAST.
3. **How is it tested?** Static source code analysis, dynamic testing over HTTP(S), authenticated testing, passive scanning, or approved active checks.
4. **Who is responsible?** Development teams, application owners, operations teams, approvers, and points of contact for handling findings.
5. **What are the limits?** Out-of-scope assets, scan windows, allowed load, test data, and prohibited operations.

Do not equate scope with a single application name or URL. A product often runs across multiple services and uses multiple repositories; conversely, a single repository may contain multiple independent applications. A DAST URL also reflects only the reachable surface in a specific environment and under a specific login role.

**Example:** An ordering flow includes a web frontend, a cart API, a payment API, an order-processing worker, a database, and a third-party payment gateway. Scanning the ordering API repository does not automatically cover the frontend and worker. Scanning the homepage on staging also does not prove that staff-only APIs or authenticated checkout flows have been tested.

## 2. Identifying Assets via a System Map

Before selecting tools, sketch the actual processing flow from users to backend components. You can start from architecture documentation, the application inventory maintained by operations, deployment configurations, repositories, container lists, API definitions, and discussions with system owners. Discovered information must be confirmed with the responsible owners because diagrams can lag behind deployments.

~~~mermaid
flowchart LR
    U[Test User] --> FE[Web Frontend]
    FE --> GW[API Gateway]
    GW --> API[Checkout API]
    API --> DB[(Staging Database)]
    API --> Q[Queue]
    Q --> W[Order Worker]
    API --> PAY[Sandbox Payment Gateway]
~~~

For each node in the diagram, distinguish **organization-controlled assets** from **third-party services**. For instance, the team may own the source code of Checkout API and Order worker, but does not own the payment provider's source code or infrastructure. The fact that an internal API calls a provider does not grant permission to scan the provider's systems.

### 2.1. Classifying Objects to Include in the Inventory

| Asset Type | Example | Information to Identify | Relation to SAST/DAST |
|---|---|---|---|
| Frontend application | Checkout web app, admin portal | Frontend repo, branch, domain, paths, user roles | SAST on frontend code; DAST on running UI |
| API or microservice | Checkout API, Identity API | Repo, deployment path, API specification, host/port, auth mechanism | SAST on handlers/logic; DAST on allowed endpoints |
| Background service | Queue consumer worker, cron job | Repo, image, input streams, connection permissions | Usually in SAST scope; HTTP DAST may not apply if there is no HTTP interface |
| Shared library | Authorization check package, internal package | Repo/package, version, and consuming services | SAST directly or via consuming projects; avoid omissions and duplication |
| Third-party application | Payment gateway, identity SaaS | Integration points, exchanged data, contract scope | Only test your own integration code; do not scan third-party targets without permission |
| Data system | Database, cache, object storage | Owner, environment, data types, network boundaries | May be relevant to application testing; do not treat as direct HTTP DAST targets |
| Infrastructure and configuration | IaC, Kubernetes manifests, gateway configs | Repo, version, deployment pipeline | Clearly designate separate config checking or secret scanning tools if applicable; do not lump everything into SAST/DAST |

An asset may fall within **risk management** scope without being a **direct scan target**. For example, the staging database must be recorded to control the impact of DAST, but ZAP is not a database scanning tool. Clearly state each asset's role to avoid unintended expansion of testing permissions.

### 2.2. Assigning Stable Identifiers

Do not use only a display name as an identifier key. The name “checkout” could refer to a repo, service, API route, or environment. Assign separate IDs to each object, for example:

- APP-CHECKOUT: the checkout product.
- SVC-CHECKOUT-API: the backend service.
- SVC-ORDER-WORKER: the order-processing worker.
- REPO-CHECKOUT: the repository containing the backend and worker.
- ENV-STAGING-CHECKOUT: the staging environment.

Also record the relationship **application → service → repository/path → build → environment → endpoint**. This relationship makes it possible to reconcile “scanned code” with “dynamically tested service” and trace who is responsible when an alert occurs.

## 3. Defining Repositories in SAST Scope

**SAST analyzes code or code representations supported by the tool; it does not need to run the application to discover flaws.** Therefore, SAST scope should be declared based on identifiable and reproducible source code units.

For each repo, record at a minimum:

- Repository URL or identifier, owner, branch or commit to analyze; for release checks, prefer pinning a commit SHA.
- Applications/services owning the directories in the repo; pay special attention to monorepos containing multiple products.
- Languages, frameworks, build tools, and code generation processes; verify whether Semgrep/CodeQL supports the desired analysis mode.
- Included directories / exclusion rules, such as auto-generated directories, downloaded dependency packages, or build outputs; exclusions must have a clear justification.
- CI execution scenario, repo access permissions, and conditions for scanning pull requests and release branches.
- Shared library versions, submodules, or code pulled from other repos if involved in the application.

**Monorepo example:** A repo contains apps/storefront, apps/checkout-api, services/order-worker, and packages/auth-common. If the task is to test the checkout API, you can scope apps/checkout-api along with the parts of packages/auth-common that the API actually uses. Do not use a full-repo scan as a substitute for scoping services: results may include many applications outside the test cycle and make remediation assignment difficult.

Options to document explicitly:

| Question | How to Handle |
|---|---|
| Code spans multiple repos? | List every repo involved in the processing flow, including separately maintained internal libraries. |
| One repo contains multiple services? | Map the repo to the corresponding paths, services, and responsible teams. |
| CI scans `main` while staging runs `release/1.5`? | Record the discrepancy, require scanning the exact deployed commit, or flag the gap. |
| Is there auto-generated code? | Determine whether the source templates and generated code are executed before deciding to exclude. |
| CodeQL requires a build process? | Configure extraction per language; compiled languages may require corresponding build commands and dependencies. |
| No read access to third-party code? | Include only code the organization has permission to access/test in SAST; track dependencies in a separate risk management item. |

**Important limitation:** You cannot conclude an application is “fully SAST-covered” just because one repo's pipeline reports green. The pipeline may skip directories, analyze the wrong commit, miss a released component, or lack support for a language. Results must be tied to the exact code set and configuration analyzed.

## 4. Defining Applications and Environments in DAST Scope

**DAST interacts with a running application through the interfaces accessible to the tool.** With OWASP ZAP, the starting point is usually one or more HTTP(S) URLs, but actual scope also depends on routing, login sessions, test account permissions, API schemas, and path discovery capabilities.

A DAST record must clearly state:

1. **Environment:** local, integration, staging, pre-production, or production; owner and environment active window.
2. **Target addresses:** scheme, FQDN, port, base path, endpoints, or API specification. If the frontend calls an API on another host, the API host must be declared separately.
3. **Allowed boundaries:** allowed hosts, paths, methods, or functions; list of prohibited targets, out-of-scope subdomains, and how redirects are handled.
4. **Authentication:** test account roles, login mechanism, session lifetime, MFA requirements, and how secrets are provisioned via a secret manager.
5. **Impact permissions:** crawl/collection only, passive scan, approved active scan, request rate, time window, and data limits.
6. **Observability:** on-call incident responder, application logs, dashboards, and rollback or data restoration when scanning impacts the system.

Do not assume DAST can scan all APIs starting solely from the homepage URL. Endpoints without UI links, APIs requiring elevated roles, requests requiring special tokens, or WebSocket/gRPC flows may require additional tools, configurations, or plans. Reaching an endpoint also does not mean every business state of that endpoint has been tested.

### 4.1. Choosing Environments and Impact Policies

| Environment | Value | Conditions to Watch |
|---|---|---|
| Local/integration | Early detection, isolated changes | Mocked data, stable endpoints, few external dependencies |
| Staging/pre-production | Close to release architecture and config; usually the preferred choice for active DAST | Test accounts, synthetic data, confirmed deployment version, impact monitoring |
| Production | Reflects the real public surface | Must have explicit approval for targets, scan types, rate, and timing; avoid active operations that mutate data without authorization |

A ZAP Baseline run may perform a spider/crawl and then passively analyze responses; **the spider still sends requests to the application**. Therefore, even a passive-only configuration requires access authorization and impact limits. Active scanning can send anomalous payloads or trigger system behaviors; do not enable it by default on production.

Examples of operations to consider excluding or replacing with a sandbox: creating real orders, charging payments, sending external emails/SMS, deleting data, calling partner webhooks, or incurring resource costs. Operations with side effects require dedicated data, clear limits, and cleanup mechanisms.

## 5. Building a SAST/DAST Scope Matrix

Suppose the team owns the checkout system in the opening example. The following matrix is used to lock down each asset and avoid concluding “one tool covers the entire system.”

| Asset | SAST Scope | DAST Scope | Limitations / Explanation |
|---|---|---|---|
| Checkout frontend | Frontend repo, deployed commit | Staging UI and approved authenticated flows | Requires test accounts and test data for checkout steps |
| Checkout API | Backend repo and internal auth library | Base path `/api/checkout/**` on staging host | Only scan endpoints recorded in the allowlist |
| Order worker | Worker code and internal library | No direct HTTP endpoint | Integration/message-flow testing handled via a separate plan |
| Staging database | Not application code | Not a direct ZAP scan target | Monitor request impact and prepare data restoration |
| Sandbox payment gateway | Connector code written by the team | Only the integration flow through our own API if approved | Do not directly spider/scan the provider's domain |
| Shared gateway | Config repo if assigned for review | Only hosts/paths belonging to checkout | Do not automatically expand scanning to other services on the same gateway |

**SAST and DAST complement each other:**

- SAST can detect dangerous code patterns in rarely used branches or code not yet running on staging; the tool does not by itself prove the vulnerability is exploitable in the deployed configuration.
- DAST observes actual application responses and certain runtime configuration issues; the tool may miss code not reached by discovered requests or features lacking login permissions.
- If you only have access to source code, you can conduct SAST, but you cannot yet claim DAST coverage.
- If you only have authorized endpoints and no source code, you can perform DAST, but you must document the SAST gap.

## 6. Process for Finalizing Scope Before Running Tools

### Step 1 — Confirm Objectives and Approvers

Identify whether the test run is for a pull request, release, periodic assessment, or incident response; gather the list of product owners, infrastructure owners, and AppSec contacts. For DAST, confirm authorization to test **the exact system and the exact impact level**; permission to read a URL is not equivalent to permission to send scan payloads.

### Step 2 — Collect and Reconcile the Asset Inventory

Draw a data flow diagram; list web apps, APIs, workers, libraries, hosts, routes, and dependencies. Reconcile the inventory against repos, deployment metadata, and service owners. Mark unverified assets as **unknown**; do not automatically assume they are out of scope.

### Step 3 — Link Repositories to Deployments

For each running service, record the following relationship:

~~~text
service ID
  -> repo + directory
  -> commit SHA / release tag
  -> build artifact / container image digest
  -> environment + deployment
  -> hostname / route / API version
~~~

For example: if SAST scans commit A while staging runs an image built from commit B, the two results are describing **two different versions**. Re-scan the exact code for B or clearly record the discrepancy and the limits of the conclusion.

### Step 4 — Lock Down the DAST Surface and Accounts

List every FQDN, port, path, login role, API entry point, and redirect rule. For OpenAPI, reconcile the specification against the running service version; specs may omit endpoints or contain endpoints that no longer exist. Verify that test accounts have only the necessary permissions, use non-sensitive data, and do not accidentally connect to real partner systems.

### Step 5 — Classify In-Scope, Out-of-Scope, and Not-Ready Items

Statuses should include a justification rather than just a checkmark:

- **IN_SCOPE:** sufficient authorization, target details, tools, and prerequisites.
- **OUT_OF_SCOPE:** intentionally excluded, with a justification and approver.
- **BLOCKED:** part of the target objective, but missing permissions, accounts, environment, or confirmed version.
- **NOT_APPLICABLE:** technique does not fit, such as direct HTTP DAST against a worker that only consumes messages.

Do not use OUT_OF_SCOPE to hide missing test prerequisites. BLOCKED gaps are part of the risk report and require an owner to resolve.

### Step 6 — Agree on Safety Limits

Document maximum requests per second, execution windows, monitoring mechanisms, prohibited endpoints, test data handling, and stop conditions when unusual 5xx error spikes or unexpected impacts occur. For any third-party target, verify licensing/authorization scope before scanning directly.

### Step 7 — Store Versioned Scope and Hand Off to CI/CD

Place the scope record under version control or in a change management system with approver traceability. When a new repo, new service, host change, new role, or release upgrade occurs, review the matrix before the next test run.

## 7. Example Machine-Checkable Scope Profile

This is an **illustrative example**, not a default configuration applicable to every system. The `example.test` domains are placeholder addresses. An organization can use YAML as a manifest and write validation steps to generate arguments for Semgrep, CodeQL, and ZAP.

~~~yaml
scope_id: checkout-staging-2026-12
application_id: APP-CHECKOUT
owner: team-checkout
security_reviewer: appsec-team
approval_reference: SEC-CHANGE-123
scope_version: 1

sast:
  - service: SVC-CHECKOUT-API
    repository: https://git.example.test/shop/commerce
    commit: "<SHA-of-deployed-build>"
    include:
      - "apps/checkout-api/**"
      - "packages/auth-common/**"
    exclude:
      - "**/dist/**"
      - "**/generated/**"
    tool_candidates:
      - semgrep
      - codeql

dast:
  - service: SVC-CHECKOUT-API
    environment: staging
    deployed_commit: "<SHA-of-deployed-build>"
    base_url: https://checkout-staging.example.test
    allowed_hosts:
      - checkout-staging.example.test
    allowed_paths:
      - "/api/checkout/**"
    excluded_paths:
      - "/api/checkout/real-charge"
      - "/admin/**"
    auth_role: qa-checkout
    auth_secret_ref: vault/qa/checkout
    test_data: synthetic
    scan_mode: baseline-with-approved-crawl
    max_requests_per_second: 2
    test_window: "Per approved schedule"

excluded_targets:
  - target: payments.partner.example.test
    reason: "Provider infrastructure; no permission to scan directly"
~~~

In real-world implementations, add a pre-run configuration check: verify hosts are in the allowlist; prevent redirects from expanding to external hosts; ensure secrets are injected into the runner via a secure mechanism without writing tokens to repos or artifacts; compare the SAST commit against the deployment commit. If a required field is missing or mismatched, the pipeline must report **insufficient coverage conditions** rather than silently skipping.

### Mapping Scope to Tools

| Tool | Inputs Taken from Scope | Runtime Checks |
|---|---|---|
| Semgrep | Repo/commit, include/exclude paths, languages, rule set | Results belong to approved directories; list of analyzed files and rule config are recorded |
| CodeQL | Repo/commit, languages, database/build method, query suite | Database contains the exact source revision; build/extraction step succeeded |
| OWASP ZAP | Base URL, allowed hosts/paths, test accounts, context config, scan limits | Crawler stays within allowlist; auth remains valid; report identifies URL/role/environment |

Example for a SAST run on the checkout API checked out at the exact commit:

~~~bash
semgrep scan --config auto \
  --include "apps/checkout-api/**" \
  --include "packages/auth-common/**" \
  --exclude "**/dist/**" \
  .
~~~

This only illustrates path scoping for Semgrep. You must inspect the list of files actually analyzed, applied rules, and job exit status; multi-language scopes may require additional configuration. With CodeQL, you must create a database for the exact source revision and use the build/extraction method appropriate for each language.

For ZAP, the context/allowlist and authentication configuration must be verified before starting a spider or active scan. A target URL passed on the command line **does not automatically restrict** every URL the crawler might follow or requests generated by the browser application. Confirm the policy in the pipeline and inspect the report's URL list after execution.

## 8. Measuring Coverage and Detecting Gaps

Store two separate types of evidence:

- **SAST evidence:** repo, commit, analyzed paths, languages/rules, timestamp, number of files actually fed into analysis, report, and job status.
- **DAST evidence:** application/environment, hostname, deployed version, endpoints actually accessed, login roles, scan type, timestamp, report, and applied limits.

Coverage can be tracked per asset unit:

~~~text
SAST coverage = number of eligible code components successfully scanned
                / total number of eligible code components in scope

DAST coverage = number of priority endpoints/flows tested as planned
                / total number of approved priority endpoints/flows
~~~

Clearly document how components and endpoints are counted. Coverage percentage is only an indicator of **work performed**, not proof that no vulnerabilities remain. A low finding count also does not mean scope is complete: a DAST run as a guest role may never touch admin APIs.

**Gap example:** The inventory lists 12 critical endpoints, but ZAP only sent requests to 7 endpoints, while three require admin privileges without an available account. An accurate report must state “7/12 endpoints tested; three endpoints blocked by authentication/authorization; two endpoints not yet discovered/tested,” along with remediation steps. Do not report “DAST complete” merely because the tool exited with a success code.

When reading results, attach each alert to its corresponding asset ID, repo/commit, or URL/environment/role. Some alerts may be **false positives** caused by mock responses, login redirects, mock services, or authentication logic misunderstood by the tool. Verification using requests/responses, relevant source code, and runtime logs must be conducted before concluding; false alerts must have evidence and must not be dismissed simply because they occur on hard-to-test endpoints.

## 9. Common Mistakes When Locking Down Scope

| Mistake | Consequence | How to Prevent |
|---|---|---|
| Listing only the homepage URL | Misses standalone APIs, hidden endpoints, and authenticated areas | Reconcile against service diagrams, OpenAPI, and actual routes |
| Scanning only the main repo | Skips shared libraries, workers, or microservices in other repos | Maintain application–service–repo relationships |
| Not pinning versions | SAST and DAST results cannot be compared | Record commit SHA, artifact/image digest, and deployment version |
| Letting the crawler follow every link | May access out-of-scope systems or domains | Use allowlists, contexts, and redirect controls |
| Missing accounts with appropriate privileges | Report looks successful while missing functionality | Design test roles and verify login sessions |
| Scanning environments with real data without impact limits | Can modify data, trigger transactions, or disrupt services | Prefer staging, synthetic data, rate limits, and explicit approval for active checks |
| Labeling unreachable items “out of scope” | Hides untested risks | Use BLOCKED and clearly state the missing prerequisite |
| Excluding directories or endpoints without justification | Creates recurring blind spots across runs | Require an owner, reason, approver, and review cycle |

## 10. Hands-On Exercise: Scoping an Ordering Service

**Scenario:** A team is preparing to release a new version of checkout. The team has access to the commerce repo, a dedicated staging environment, and QA accounts; the payment gateway is a third-party service. The goal is to prepare SAST for release code and DAST for test order creation flows.

Build a scope table containing at least the frontend, checkout API, order worker, shared auth package, API gateway, sandbox payment gateway, and staging database. For each component, identify:

1. Who owns it, which repo/path provides the code, and which commit is deployed on staging?
2. Which components can SAST analyze? Are there any unscanned repos/dependencies or languages?
3. Which endpoints can DAST reach, via which host/path and test role? Which components have no HTTP endpoint?
4. Which endpoints must not be scanned directly, which data must remain synthetic, and who approves?
5. What evidence will be stored in CI/CD to prove the run complied with scope?

**Completion criteria:** Your table must clearly distinguish IN_SCOPE, OUT_OF_SCOPE, BLOCKED, and NOT_APPLICABLE; map code to the running deployment; and exclude partner services from direct DAST targets without permission. Then simulate two changes: (a) adding a new worker repo, (b) changing the staging API host. Identify which fields in the scope record and pipeline config must be updated before the next test run.

## Summary

Scoping is the step that turns the goal “test application security” into a verifiable set of assets, versions, and actions. For **SAST**, you must specify repositories, directories, commits, languages, and analysis configurations. For **DAST**, you must specify the running environment, hosts/paths, access privileges, allowed behaviors, and impact limits. Mapping both sides via service IDs and deployments enables teams to interpret Semgrep, CodeQL, and ZAP results in the right context, uncover gaps, and integrate checks into CI/CD responsibly.
