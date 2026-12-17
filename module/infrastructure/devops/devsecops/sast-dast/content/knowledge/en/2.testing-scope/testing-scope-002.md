# Inventorying Assets, Entry Points, Sensitive Data, and Trust Boundaries

## 1. Why Map the Scope Before Running Security Scans?

A scan command finishing successfully does not mean the entire system has been tested. **SAST (Static Application Security Testing)** analyzes source code or intermediate representations of a program, so it only sees the repositories, branches, and languages included in scope. **DAST (Dynamic Application Security Testing)** interacts with a running application, so it only reaches the addresses, business flows, authentication states, and entry points permitted by the test configuration.

For example, a DAST tool scanning a login page may never reach administrator APIs. A SAST tool scanning the main API repository may miss a file-processing service deployed from another repository. Conversely, scanning every discovered address without knowing its owner and underlying data can affect systems outside the authorized scope.

Therefore, before using **Semgrep**, **CodeQL**, or **OWASP ZAP**, a DevSecOps team needs to answer four interconnected questions:

1. **Which assets** belong to the system and need protection or testing?
2. **Which entry points** receive data or actions from outside a component?
3. **Which sensitive data** is collected, processed, stored, and transmitted?
4. **Which trust boundaries** are crossed in data flows and operations?

The expected outputs are an inventory with owners, a data flow diagram, a SAST/DAST scope matrix, and prioritized tests suitable for CI/CD. This is the foundational work of the **Testing Scope** chapter in the `DEVSECOPS_SAST_DAST` module.

### Learning Objectives

After this lesson, you will be able to distinguish the four concepts above; create an inventory detailed enough for others to reproduce the testing scope; identify where data crosses trust boundaries; decide when to use SAST, DAST, or manual testing; and identify gaps that need to be added to the CI/CD pipeline.

## 2. Four Components of a Scope Map

| Component | Core Question | Example in a Learning Platform | What to Record |
| --- | --- | --- | --- |
| **Asset** | What do we own/operate/protect? | Student API, grading service, file store, database, code repository | ID, owner, environment, address/repository, criticality |
| **Entry point** | What inputs can affect the asset? | `POST /api/submissions`, webhook, queue events, file upload | Method/channel, accepted data, authentication, roles, handling component |
| **Sensitive data** | What information needs special protection? | Student profiles, unpublished grades, access tokens, submission files | Classification, storage/transit locations, access permissions, retention requirements |
| **Trust boundary** | Which trust domain does data/privilege move from and to? | Internet → API; student A → student B's data; API → file store | Sender/receiver, trust assumptions, mandatory controls |

**An asset is not the same as an entry point.** A database is an asset; an SQL statement built by the application is an interaction flow with that asset. An endpoint is an entry point; the service owning that endpoint is also an asset. A component can simultaneously be the destination of one flow and the source of another.

**Trust boundaries are not just firewalls.** Two logged-in users still reside in different privilege scopes; an admin account and a student account have different privilege levels; a webhook with a valid signature is not automatically allowed to update every record. Every change in principal, privilege level, network zone, or data store can create a boundary that must be verified.

## 3. Building a Verifiable Asset Inventory

### 3.1. Defining the System and Authorized Scope

First, record the service name, business purpose, responsible owner, environment (`development`, `staging`, `production`), and approved testing limits. For DAST, you need **exact target addresses** and test accounts with appropriate roles. If third-party assets exist, explicitly confirm which parts the team is authorized to test; owning an integration does not grant permission to scan partner systems.

Collect the inventory from multiple sources and cross-check them: code repositories and build configurations; deployment diagrams; ingress/API gateways; OpenAPI specifications; DNS and domain configurations; lists of services, queues, scheduled jobs, and data stores; cloud resources and software bills of materials. Redacted logs or telemetry can help uncover routes actually invoked in practice. Do not treat any single source as complete, because legacy APIs, background services, or temporary resources are easily overlooked.

### 3.2. Standardizing Information Fields

Example condensed inventory for a **hypothetical learning management system**:

| ID | Asset and Function | Verification Source | Owner | Suggested Scan Scope |
| --- | --- | --- | --- | --- |
| `APP-01` | Student web interface | `learning-web` repo, deployment list | Web Team | SAST on web code; DAST on public and authenticated pages |
| `API-01` | Profile and submission API | `learning-api` repo, OpenAPI, ingress | Backend Team | SAST on handlers/services; DAST on routes and roles |
| `JOB-01` | Submission file-processing worker | `submission-worker` repo, queue config | Backend Team | SAST on parsers, file handling, and consumers; integration testing |
| `DATA-01` | Student and learning results DB | Data diagram, connection config | Data Team | Inspect access flows, permissions, and configs; do not scan directly without authorization |
| `STORE-01` | Submission file storage | Object storage config | Infrastructure Team | Access control, signed URLs, and upload/download flows |
| `INT-01` | Partner webhook integration | Gateway config, integration docs | Integration Team | SAST on signature/input verification; DAST on **the application's own** endpoint |
| `CICD-01` | Build pipeline and deployment accounts | CI/CD config, runner permissions | DevOps Team | Review permissions, secrets, artifacts, and scanned code sources |

Repository and service names in the table are **illustrative data only**, not real assets. In implementation, every record must point to an actual verification source and include an update date. Add a status of `in-scope`, `out-of-scope`, or `pending-approval` with a justification to avoid assuming testing permissions.

For assets with source code, record the **repository, inspected branch/commit, and build components**. For running applications, record the **host, environment, deployment version, authentication mechanism, and reachable network routes**. These two descriptions must link together; otherwise, the team may scan code version A while DAST tests deployment version B.

## 4. Identifying Entry Points and Data Flows

### 4.1. Not Just HTTP APIs

An entry point inventory typically needs to consider:

- **Web/API:** paths, HTTP methods, path/query parameters, JSON bodies, headers, cookies, WebSockets, GraphQL operations.
- **Files and user content:** uploads, CSV imports, images/documents, metadata, filenames, links to fetch files from URLs.
- **Asynchronous integrations:** webhooks, message queues, event buses, consumers, scheduled jobs, data from an identity provider (IdP).
- **Administration and operations:** admin consoles, debug/health/metrics endpoints, job triggers, auth callbacks, internal admin UIs.
- **Build and deployment chain:** pull requests, dependencies, pipeline variables, artifacts, container images, secrets or configurations injected into build/deploy.

For each entry point, identify who can call it, what credentials are used, where data resides, what the application validates, and which component receives the data next. A route undocumented in OpenAPI may still be active; conversely, a documented route may have been removed from the deployment being scanned.

### 4.2. Entry Point Recording Template

| ID | Entry Point | Calling Principal | Accepted Data | Required Auth and Permissions | Processing Target |
| --- | --- | --- | --- | --- | --- |
| `EP-01` | `POST /api/login` | Unauthenticated guest | Identifier, password | Credential verification; rate limiting | Authentication service |
| `EP-02` | `GET /api/students/{id}/results` | Student/instructor | `id` in URL, token | Authentication **and** object-level authorization | API → DB |
| `EP-03` | `POST /api/submissions` | Student | Metadata, file, assignment ID | Permission to submit to the right class/assignment; file type, size, content checks | API → file store → worker |
| `EP-04` | `POST /api/webhooks/grading` | Partner system | Score/result JSON, signature | Origin and signature verification; update authorization check | API → DB |
| `EP-05` | Event `submission.created` | Event-emitting service | File ID and submission ID | Producer identity, event format, consumer permissions | Queue → worker |

An entry such as `GET /api/students/{id}/results` can cross the boundary **user A → user B's data**, even when both users have valid logins. Therefore, testing only that the API requires a token is insufficient; authorization must also be verified per **individual record** (BOLA/IDOR).

### 4.3. Drawing Data Flow Diagrams and Trust Zones

The diagram below divides the system into zones; **arrows crossing zone borders are where security controls must be examined**:

```mermaid
flowchart LR
    subgraph External["External Zone: Not Trusted by Default"]
        Browser["Student Browser"]
        Partner["Partner System"]
    end
    subgraph AppZone["Application Zone"]
        Gateway["Ingress / API Gateway"]
        API["Learning API"]
        Worker["File Processing Worker"]
    end
    subgraph DataZone["Data Zone"]
        DB[("Student DB")]
        Storage[("Submission File Store")]
        Queue["Event Queue"]
    end
    Browser -->|"HTTPS, token, JSON, file"| Gateway
    Partner -->|"HTTPS, webhook"| Gateway
    Gateway -->|"Routed request"| API
    API -->|"Permission-checked query"| DB
    API -->|"Write file"| Storage
    API -->|"Emit event"| Queue
    Queue -->|"Consume message"| Worker
    Worker -->|"Read file"| Storage
    Worker -->|"Write status"| DB
```

Questions to ask at each crossing:

| Boundary | Typical Risks | Controls to Verify |
| --- | --- | --- |
| Internet → Gateway/API | Spoofed input, abuse, injection | TLS; appropriate authentication; rate limiting; server-side validation |
| User/tenant A → B's resources | BOLA/IDOR, privilege escalation | Object-level and tenant-level authorization checks on every operation |
| Partner → webhook | Spoofed events, message replay | Signature/HMAC or equivalent; timestamp, anti-replay; schema validation |
| API/worker → DB | Unsafe queries, overly broad DB privileges | Parameterized queries; least-privilege DB accounts; data access controls |
| API/worker → object storage | File exposure, modifying another user's file | Bucket/object permissions; signed URL restrictions; ownership checks |
| Queue → worker | Malformed data, code execution via parser | Schema validation; safe file processing; least-privilege consumer permissions |
| CI runner → deployment system | Leaked secrets or runner privilege abuse | Least-privilege token permissions, run-source controls, environment isolation |

*Important:* A gateway or WAF does not replace authorization inside the application. Validating data at the entry point also does not replace safe handling where the data is used, such as SQL queries, HTML renderers, or file processors.

## 5. Identifying and Classifying Sensitive Data

There is no need to collect real values of passwords, tokens, or student records to build the inventory. Only record the **data type**, **location**, **flow path**, **authorized roles**, and **handling policy**. Test data should be synthetic or appropriately anonymized.

You can use a simple internal classification scale (which should be mapped to your organization's actual policy):

| Class | Meaning | Example | Control Direction |
| --- | --- | --- | --- |
| `C0 – Public` | Approved for public release | Public course catalog | Protect integrity; prevent unauthorized modification |
| `C1 – Internal` | Used within the organization/authorized teams | Non-secret operational configs, internal docs | Access control, restrict external access |
| `C2 – Sensitive` | Linked to individuals or protected business operations | Student emails/profiles, grades, submissions, payment data | Object-level authorization, appropriate encryption, restricted logging, retention limits |
| `C3 – Privileged Secret` | Can unlock access or execute actions | Passwords, private keys, API keys, access/refresh tokens | Secret management, least privilege, short lifetimes where feasible, rotation on exposure |

A data record should include at least: `data_id`, `classification`, `origin`, `processing_assets`, `storage_location`, `receivers`, `authorized_roles`, `retention_rule`, `logging_rule`, and `owner`. If unknown, record `UNKNOWN` and the person responsible for verifying it; do not fill in guesses.

Example trace for `submission_file` data:

1. Student uploads the file via `EP-03`, carrying a token and assignment ID.
2. API verifies the student belongs to the class, the deadline has not passed, and the student is allowed to submit for that assignment.
3. API stores the file in a permission-restricted store; only the necessary **file identifier** is placed into the event.
4. Worker reads the file using dedicated credentials, treats the content as **untrusted data**, and then writes the result and status to the DB.
5. Download endpoint checks the requester's permission on the submission before returning content or a short-lived signed URL.

Leakage-prone locations include request/response logs, URL queries, scan reports, CI artifacts, message queues, monitoring systems, and backups. When using DAST, **test result records** themselves must be treated as potentially containing sensitive data: restrict viewing permissions, mask tokens, and set appropriate retention periods.

## 6. From Scope Map to SAST and DAST Decisions

First, map each entry point to its **handling code (source → transformation → sink)** and **running address/flow**. From there, determine practical verification methods:

| Risk / Test Question | How SAST (Semgrep/CodeQL) Helps | How DAST (ZAP) Helps | What Must Be Added |
| --- | --- | --- | --- |
| SQL injection in search parameter | Finds untrusted data flows reaching SQL queries or dangerous string concatenation patterns | Sends safe payloads within authorized scope; observes application responses | Inspect code paths, DB permissions, verify evidence before concluding |
| XSS in rendered content | Finds unsafe flows of user input into HTML/DOM sinks | Checks response/rendering behavior at reachable entry points | Review encoding context and CSP policy; evaluate true impact |
| IDOR/BOLA on student results endpoint | Reviews missing/inconsistent permission checks; static rules may miss business logic | Tests **two different test accounts** against the same resource type | Manual scenarios or API tests asserting expectations per role/tenant |
| Unsafe handling of uploaded files | Inspects parsers, file types, path writes, command execution, and data flows | Checks upload limits and staging responses with benign sample files | Analyze the file-processing pipeline and worker sandbox |
| Spoofed webhook | Inspects signature verification and replay handling logic in code | Tests requests with missing/invalid signatures and returned responses | Confirm authentication and anti-replay policy with integration tests |
| Hard-coded secrets or secrets leaked in logs | Reviews code and logging calls; add dedicated **secret scanning** | May observe data accidentally exposed over HTTP if endpoint is reachable | Inspect CI artifacts, configs, and log access permissions |
| Unexpectedly public API/admin route | Analyzes routes, middleware, and authorization configs in code | Discovers endpoints and checks responses/reachability in scope | Reconcile against ingress, API catalog, and deployment configs |
| Vulnerable third-party dependencies | SAST may detect some dangerous usage patterns; insufficient for CVE inventory | May observe runtime symptoms but cannot reliably identify all dependencies | **SCA/dependency scanning**, SBOM, and patch management |

**SAST and DAST complement each other; they do not prove each other.** SAST can inspect rarely executed code branches, yet struggles to prove an input is actually reachable or what roles a user has. DAST observes the real system, yet may miss a route, role, state, or background handler. Testing authorization logic typically requires business-aware tests.

### 6.1. Scope Control Matrix

Design a traceability table so every finding or gap has a concrete target:

| Asset | Entry Point / Flow | Boundary | Priority Risk | SAST | DAST or Behavioral Test |
| --- | --- | --- | --- | --- | --- |
| `API-01` | `EP-02` – read grades | User A → record B | Unauthorized grade access | CodeQL/Semgrep checks middleware and services | Test two students and one instructor; verify `403/404` per API contract |
| `API-01` | `EP-03` – submit work | Browser → API → storage | Invalid file upload, file exposure | Scan upload handler and path handling | Test file limits, roles, download permissions |
| `JOB-01` | `EP-05` – queue event | Producer → worker | Untrusted event data and parser | Scan consumer and parsing libraries | Integration test with malformed events, not just HTTP crawling |
| `INT-01` | `EP-04` – webhook | Partner → API | Spoofed/replayed events | Review signature verification, timestamp | Test invalid requests in an authorized environment |

This matrix exposes **scope gaps**: `JOB-01` has code needing SAST but no HTTP endpoint for ZAP to crawl; `EP-02` may appear in OpenAPI, yet ZAP will not reach it without logging in; an admin route may require a dedicated account.

### 6.2. Risk-Based Prioritization

For simple triage, give each test row three ratings from 1 to 3: **E – exposure** (low → Internet), **D – data sensitivity** (low → highly sensitive), **I – impact if abused** (minor → severe). Use `E × D × I` as an **internal queue-ordering indicator**, not a CVSS metric or vulnerability likelihood measure. Document the rating assumptions, then adjust for context and compliance requirements.

For example: the student grade-reading route has `E=3`, `D=3`, `I=3`, giving a screening score of `27`; a health endpoint returning only minimal status might be `E=3`, `D=1`, `I=1` and placed later. A high score prioritizes **inspection**, not a conclusion that the system is vulnerable.

## 7. Hands-On Scoping Walkthrough on a Concrete Case

**Scenario:** A learning platform is preparing to deploy a submission feature to staging. It includes `learning-web`, `learning-api`, `submission-worker`, object storage, and a webhook receiving grading results. The team is authorized to test the staging application and its three repositories, but **not** allowed to scan partner systems.

**Step 1 — Define boundaries.** Confirm the commit matching the staging deployment, allowed hostnames, sample student/instructor accounts, DAST run window, and approved test types. Document out-of-scope components along with reasons.

**Step 2 — Build the inventory.** Fill in at least five assets: web, API, worker, file store, DB. Add owner, environment, verification source link, and sensitivity level. For assets without a public URL like the worker, record the interaction channel via queue or job trigger.

**Step 3 — Trace one data flow.** Starting from file upload, record request fields, stored file location, event emitted to the worker, result written to the DB, and where learners/instructors download files. Mark at least three boundaries: browser → API, API → storage, queue → worker. Add the boundary *this student → another student's data*.

**Step 4 — Assign tests.** For upload/parser code, use Semgrep or CodeQL to find data flows and dangerous operations; for staging endpoints, use ZAP to observe and test HTTP responses within scope. Test download permissions using test accounts A/B. For the webhook, send simulated requests with and without signatures to **the staging endpoint owned by the team**, without touching the partner's servers.

**Step 5 — Record reproducible results.** Each row includes `asset_id`, `entry_point_id`, version/commit, environment, tool, config/role, result, sanitized evidence, assignee, and status (`covered`, `partial`, `not-tested`). Do not record `covered` just because the tool ran successfully: there must be evidence that the target entry point or code block was actually included in the scan.

A YAML representation can be stored alongside the project's scope documentation (this is an **illustrative template** only; do not place secrets into the file):

```yaml
service: learning-platform-example
environment: staging
release: "commit-sha-or-release-id"
approved_targets:
  - "https://staging.learning.example.test"
assets:
  - id: API-01
    owner: backend-team
    repository: learning-api
    data_classes: [C2, C3]
    entry_points:
      - id: EP-02
        method: GET
        path: /api/students/{id}/results
        roles: [student, instructor]
        trust_boundary: "authenticated-user -> student-record"
        security_checks:
          - "object-level authorization"
          - "role/tenant isolation"
        sast: [semgrep, codeql]
        dast: [zap-authenticated, role-based-api-test]
        coverage: partial
        gap: "missing two-student-account test"
```

In real usage, add tool versions, restricted-access report paths, update date, and scope approval. Do not embed access tokens or passwords in YAML; inject test credentials through the CI secret manager.

## 8. Integrating the Inventory into CI/CD and Maintaining Coverage

An inventory is valuable when it drives scan target selection and updates alongside architectural changes:

| Timing | Recommended Activity | Condition to Consider Covered |
| --- | --- | --- |
| Pull request | Run Semgrep and/or CodeQL on identified repos, languages, and directories; review route and data changes | Target repo/module appears in config; results are tied to the commit |
| After staging deploy | Run ZAP baseline or permitted HTTP checks on staging host; configure auth for login-protected areas | Results identify host, role account, and routes actually discovered/tested |
| Scheduled or pre-major release | Deeper DAST when authorized; role-based API tests; add integration/security tests for queues/workers | Evidence exists for critical flows, not just the login page |
| When adding endpoint, service, tenant, data source | Update assets/entry points/boundaries during the same change review | Map, test matrix, and owners are updated prior to release |
| When handling findings | Verify with code path/HTTP evidence, triage false positives, and re-test | Status, assignee, evidence, and re-test date are recorded |

Example SAST command executed inside an authorized repository:

```bash
# Run inside the repository directory under review.
semgrep scan --config auto --json --output semgrep-results.json
```

With CodeQL, the code scanning configuration must cover **the exact languages, repositories, and build steps to analyze**; a successful analysis on one repo does not imply coverage for other repos. With ZAP, target configuration, contexts, login mechanism, spider/scan type, and excluded paths must be reviewed against the agreed scope. A baseline scan focused on passive observation does not replace active scan scenarios or business logic testing.

Separate low-impact checks run on PRs from active DAST checks that can alter application state. Tests capable of creating/modifying/deleting data must use staging with sample data, least-privilege accounts, rate limits, and a rollback plan. Do not add production targets to active scan lists without explicit authorization.

When configuring a *quality gate*, do not block builds based solely on raw alert counts. Verify severity, exploitability, evidence, duplicates, and internal policy; a false alert requires a justification, narrow exception scope, approver, and review expiration date. Likewise, a report of “0 findings” **cannot** be treated as safe if multiple assets/routes remain in `not-tested` status.

### Measuring Coverage Without Misleading Stakeholders

Report separate metrics:

- **Asset coverage:** in-scope assets paired with appropriate checks / total in-scope assets.
- **Entry point coverage:** entry points tested with the right roles and scenarios / total expected entry points.
- **High-risk flow coverage:** priority flows with test evidence / total priority flows.
- **Open gaps:** assets lacking owners, routes unreached by crawlers, roles lacking test accounts, languages unsupported by scanners, or asynchronous flows.

Every percentage must state the **denominator, version, and criteria for counting as covered**. Excluded items must be recorded separately; never silently drop them from the table to make percentages look better.

## 9. Common Scoping Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Listing only the domain/homepage | Misses APIs, workers, webhooks, admin routes | Reconcile repos, gateway, OpenAPI, queues, and deployments |
| Equating “logged in” with “authorized for all resources” | Misses IDOR/BOLA, tenant isolation flaws | Mark permission boundaries between users and test per object |
| Running DAST only with a guest account | Misses post-login functionality | Declare valid contexts/sessions and role-based scenarios |
| Scanning repo without reconciling running build | Wrong conclusions about finding exposure | Record commits, releases, and repo → deployment mappings |
| Putting real secrets or PII in scope/report files | Creates leakage points through CI and artifacts | Use data class names, sample data, mask values, and restrict read access |
| Forgetting partner resources and testing permissions | Testing exceeds authorized scope | Record allowlists, owners, out-of-scope systems, and approval requirements |
| Assuming “ZAP found nothing” means “no bugs” | Misses uncrawlable flows, business logic, and workers | Track coverage/gaps; supplement with SAST and manual/integration tests |
| Keeping a stale inventory | New assets appear outside control | Tie inventory updates to route, infrastructure, and release changes |

## 10. Security Testing Scope Handoff Checklist

Before moving to scan configuration, the scope owner must confirm:

- [ ] Service name, environment, owner, list of **authorized** test targets, and exclusion list are present.
- [ ] Every critical asset has an ID, function, repo or deployment address, version, and verification source.
- [ ] HTTP endpoints and non-HTTP entry points (queues, webhooks, uploads, jobs, admin) are inventoried.
- [ ] Every sensitive data item has a type/classification, origin, storage, authorized receivers, and logging/retention rules.
- [ ] Core data flows are drawn, and network, identity, role, tenant, and service boundaries are identified.
- [ ] A matrix links assets/entry points/risks to **SAST**, **DAST**, or supplemental security tests.
- [ ] Synthetic test accounts/data and a safe DAST execution plan exist in an approved environment.
- [ ] SAST scope matches the target source code; DAST scope matches the deployment under evaluation.
- [ ] Coverage gaps, `UNKNOWN` fields, exceptions, and owners are documented transparently within the team.
- [ ] Scan results, re-test evidence, and scope documents are stored with appropriate access controls.

**Self-check:** If the pipeline reports “SAST: 0 alerts, DAST: 0 alerts,” yet the file-processing worker service is missing from the scanned repo list and ZAP only accessed the login page, can you conclude the system is secure? **No.** You must add `JOB-01` to SAST, test the parser/queue flow with appropriate tests, and provide authenticated scripts/accounts so DAST reaches the target entry points. Only when the inventory and coverage evidence match is there a basis for interpreting scan results.

Inventorying assets, entry points, sensitive data, and trust boundaries turns “running tools” into an **intentional, traceable, and repeatable test plan**. It helps uncover the right vulnerabilities in source code and runtime behavior, resolve false alerts on an evidence-based footing, and pinpoint exactly which checks belong in CI/CD.
