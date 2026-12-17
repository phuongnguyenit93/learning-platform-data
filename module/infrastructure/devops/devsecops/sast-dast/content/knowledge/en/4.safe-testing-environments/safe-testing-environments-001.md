# Confirming Authorization, Objectives, Schedule, and Testing Boundaries

## Lesson Objectives

Security testing is only valuable when it is performed on the **right assets, with the right authorization, for the right objectives, and under controlled impact conditions**. A scan command that completes successfully does not prove the testing activity was authorized; nor is a server labeled “staging” automatically a place where any payload can be sent or scans can be run at arbitrary speeds.

In the **DEVSECOPS_SAST_DAST** module, learners need to distinguish **SAST (Static Application Security Testing)**, which analyzes source code or intermediate representations, from **DAST (Dynamic Application Security Testing)**, which interacts with a running application. Tools such as **Semgrep**, **CodeQL**, and **ZAP** have different points of contact, impact profiles, and authorization requirements. Before reading alerts, verifying findings, triaging false positives, or integrating into CI/CD, the team must agree on the permitted testing boundaries.

After this lesson, you will be able to:

1. Verify evidence of **valid authorization** before accessing source code or sending requests to a system.
2. Translate general intent into **measurable testing objectives** aligned with appropriate SAST/DAST techniques.
3. Explicitly record the **time window, timezone, expiration time**, and renewal conditions.
4. Define **in-scope/out-of-scope** boundaries, traffic limits, permitted actions, test data, and stop conditions.
5. Draft a **Rules of Engagement (RoE)** document, verify it before running tools, and retain evidence so reports and CI/CD runs are traceable.

## 1. Why Does a Safe Testing Environment Start with Permission?

SAST can read entire repositories, internal source code, and sensitive configurations; DAST can generate HTTP/API requests, trigger business logic, modify data, or generate load. Even a task intended solely to “measure security” can go beyond what the system owner expected.

Three foundational principles:

- **Having access does not mean having permission to test.** A login account, public URL, repository clone access, or CI execution permission does not automatically authorize testing every behavior.
- **Having permission on one system does not mean having permission on connected systems.** Redirects, CDNs, payment services, SSO, webhooks, API providers, and customer environments may belong to different entities.
- **Being authorized at a specific time and scope does not mean being authorized forever.** A testing engagement must have an expiration time, conditions for scope changes, points of contact, and an emergency stop procedure.

Example: an application owner authorizes API scanning on `https://staging.example.test/api/v1/` for one evening. If the API returns a redirect to an SSO provider’s login portal, do **not** automatically expand scan scope to the SSO domain. Record the need for testing, contact the owner, and request a scope addition before running related tests.

> In this lesson, all `example.test` domains, account names, timestamps, and illustrative metrics are hypothetical. They do not represent actual authorization and must not be used as scan targets.

## 2. Four Items to Confirm Before Starting

| Component | Verification Question | Minimum Evidence |
| --- | --- | --- |
| **Authorization** | Who has the authority to approve? Who is authorized, using which tools, and performing which actions? | Request/approval ticket specifying the approver, testing party, scope, and time window |
| **Objectives** | Which risks need to be verified and what are the completion criteria? | List of objectives mapped to APIs, repos, features, test types, and expected evidence |
| **Schedule** | When can it run, in which timezone, who is on call, and what are the renewal conditions? | Exact time window, operations notification, and stop/resume procedure |
| **Boundaries** | What are the asset, identity, testing method, traffic, and data boundaries? | Allowlist, exclusion list, permitted methods, rate limits, stop conditions, data handling rules |

Do not replace these answers with a single line saying “approved for pentest.” Authorization must be specific enough for an operator or auditor to verify whether **a concrete action falls within the approved scope**.

### 2.1. Authorization: Who Approves, and What Is Approved?

Information that should be in the record:

1. **Asset owner and approving authority**: who owns the application, repository, environment, and testing authorization? Is the requester authorized to represent the asset owner?
2. **Authorized team**: the individual, team, service account, CI runner, or testing vendor performing the work.
3. **Purpose and format**: source code analysis, ZAP baseline/passive, limited active scan, authorization testing using two test accounts, or manual review.
4. **Assets/scope**: repository and branch/commit, host and API paths, environment, roles, and integrated systems.
5. **Duration and conditions**: start, end, timezone; traffic limits, test data, and exclusions.
6. **Emergency contacts and stop authority**: application owner, operations, security; how to report incidents and confirm resumption.
7. **Evidence/finding storage**: who can view reports, retention, and how sensitive data is redacted.

An email, ticket, or approval document can serve as evidence if the organization recognizes that format and it clearly states the details above. Do not fabricate an approver’s name, infer permission from the history of an old scan, or “borrow” approval granted for another service.

**Tool mapping:**

- **Semgrep/CodeQL (SAST):** requires permission to read the exact source code, run rules, and access dependencies or build context if needed. If using a SaaS service or uploading results/source externally, confirm data policies and sharing permissions first.
- **ZAP (DAST):** requires permission to send requests to the specific application and endpoints, along with explicit confirmation of **passive/baseline**, **spider**, **active scan**, or permitted manual tests. Approval for SAST does not automatically grant permission for active scanning.
- **CI/CD:** a runner may be authorized to run checks in one environment but does not have authority to automatically expand to production, new subdomains, or partner endpoints after configuration changes.

### 2.2. Objectives: Specific, Measurable, and Scoped Conclusions

“Test application security” is a direction, not a sufficiently clear testing objective. Turn it into questions with evaluation criteria:

| Specific Objective | Appropriate Technique | Expected Evidence | Conclusion Limits |
| --- | --- | --- | --- |
| Detect input data flows that could lead to unsafe SQL queries in the backend | SAST: Semgrep/CodeQL | Rule/query, commit, code path, source/sink, verification result | Does not prove all code paths are exploitable |
| Check select misconfigurations and HTTP responses at an approved staging URL | DAST: ZAP baseline/passive | Report, accessed URLs, timestamp, scan configuration | Not equivalent to active scanning or business logic testing |
| Verify that user A cannot view user B’s orders | Manual or automated role-based API testing | Two test accounts, ownership data, request/response, expected/actual | Only proves behavior at the tested endpoints, roles, and build |
| Evaluate handling of invalid input on the document upload API | Controlled DAST/integration testing | Test case list, synthetic files, request ID, application behavior | Does not generalize to all formats, sizes, and production configurations |

A good objective states the **target object**, **property to verify**, **method**, **execution conditions**, and **success criteria**. A “no findings” result applies only to the checks actually performed; it must not be written as “the system is completely secure.”

### 2.3. Schedule: Run Window, Duration, and Stop Time

Time windows must specify absolute timestamps or dates and times with a timezone, for example `2026-12-15 20:00–22:00 Asia/Ho_Chi_Minh (UTC+07:00)`. Determine:

- Whether **SAST** and **DAST** windows need to be separated; whether there are conflicting backup, deployment, batch job, or maintenance schedules.
- Whether peak hours must be avoided, especially when testing resource-intensive APIs or state-changing actions.
- Who is on call during execution, and who monitors logs, latency, 5xx errors, queues, and data.
- When the window ends, **stop generating new requests** according to the agreed schedule; time spent processing reports does not automatically extend permission to send additional traffic.
- If repeated in CI, does the time window apply to **every automated run**, or is re-approval required when changing the target, scan mode, or environment?

Do not write “run in the evening” or “until finished.” If an incident occurs or the window expires, stop and request re-confirmation before continuing.

### 2.4. Boundaries: Exact Scope and Permitted Actions

Boundaries should be recorded across multiple dimensions, not just by hostname:

| Boundary Dimension | Example Specification |
| --- | --- |
| **Assets** | `staging.example.test` is in scope; all other hosts are out of scope unless approved |
| **Paths and methods** | Permit GET `/api/v1/orders` and GET `/api/v1/orders/{id}`; do not infer permission for POST/DELETE |
| **Environment** | Staging with synthetic data; production is not part of this engagement |
| **Identities** | Only use `buyer-test-A` and `buyer-test-B`, each mapped to one test tenant |
| **Test types** | Semgrep/CodeQL code analysis; ZAP baseline/passive; active scan only with separate approval |
| **Rate/load** | Limit requests/second, concurrent connections, payload size, and retry counts per approved parameters |
| **Data** | Do not access real data; use only non-sensitive fixtures and test files |
| **Business impact** | Do not send real emails/SMS, do not transfer real money, do not delete customer data, do not trigger partner callbacks |
| **Stop conditions** | Stop if time window is exceeded, redirects go out of scope, unexpected impact occurs, or owner issues a stop order |

An **allowlist** is the list of permitted targets and operations; an **exclusion list** is the list of excluded targets/actions. When the two lists conflict, clarify before running; never guess in favor of the broader interpretation.

## 3. Confirmation Workflow Before Executing Tests

~~~mermaid
flowchart TD
    A["Receive testing request"] --> B["Identify asset owner and testing party"]
    B --> C["Define objectives, target, techniques, and test data"]
    C --> D["Finalize schedule, load limits, exclusions, stop conditions"]
    D --> E{"Is authorization complete and valid?"}
    E -->|No| F["Hold execution; supplement or update approval"]
    F --> E
    E -->|Yes| G["Verify target, environment, accounts, and tools"]
    G --> H{"Matches current RoE?"}
    H -->|No| F
    H -->|Yes| I["Run within approved scope and monitor impact"]
    I --> J{"Stop condition triggered?"}
    J -->|Yes| K["Stop, record event, contact points of contact"]
    J -->|No| L["Conclude, retain evidence, and state conclusion limits"]
    K --> F
~~~

### Step 1. Confirm Ownership and Decision Authority

Before running Semgrep/CodeQL on a repository, verify who authorizes reading the code and where results are sent. Before running ZAP, confirm the owner has authority over each host, route, and integrated system. For third-party assets, confirm appropriate authorization from that party; being a customer of a service does not automatically transfer testing rights to every supporting platform.

### Step 2. Confirm Environment and Version

Record the repository, commit SHA, build ID, staging address, authentication configuration, and feature flags. Compare the build analyzed by SAST against the running build to avoid merging results from two different versions. Verify that test accounts have the right roles, tokens have not expired, and test data is prepared.

### Step 3. Select the Appropriate Impact Level

Distinguish between:

- **SAST:** does not send attack requests to the application, but can read secrets in code/configuration, place load on runners, require builds, and produce artifacts containing file paths or code snippets.
- **DAST passive scanning:** analyzes observed traffic; the passive scanner component itself does not test active payloads. However, **spiders, importing an API and calling endpoints, browser automation, or proxied traffic still generate requests**; these requests must also stay within permitted scope.
- **DAST active scanning:** actively sends many requests with payloads to observe application responses; can affect state, resources, or availability. Requires separate approval for targets, load, schedule, and enabled test rule groups.
- **Manual testing:** remains bound by the same RoE, even when only changing IDs, roles, or API call order; “testing by hand” does not exempt anyone from boundaries.

### Step 4. Synchronize with Operations and Prepare Stop Mechanisms

Operations contacts must know who is running tests, from which source, and during which window; they must have appropriate dashboards or logs to detect anomalies. Agree on how pre-test and post-test notifications are sent, incident response times, and who has authority to order a stop.

### Step 5. Record Evidence and Conclude

Finish on time, and retain tool configurations, commit/build details, accounts by role (without saving tokens), URLs actually reached, runtime errors, results, exclusions, and untested areas. If additional testing is needed, open a new request or amend the existing approval through the proper process; do not expand scope on your own after finding an issue.

## 4. Rules of Engagement (RoE) Template

The RoE is an operational agreement that complements the authorization approval. The template below is written in YAML **to illustrate a testing record**, not a configuration file automatically read by Semgrep, CodeQL, or ZAP. All names and values are hypothetical.

~~~yaml
assessment:
  id: "SEC-2026-014"
  purpose: "Assess injection vulnerabilities and order read authorization"
  service: "order-api"
  environment: "staging"
  release_build: "B-101"
  source_commit: "abc1234"

authorization:
  asset_owner_role: "Application owner"
  authorized_test_team: "AppSec team"
  approval_reference: "APPROVAL-EXAMPLE-014"
  approved_methods:
    - "SAST Semgrep/CodeQL in backend repository"
    - "ZAP baseline/passive on designated staging API"
    - "Manual read authorization testing with two test accounts"
  # No approval yet for ZAP active scan.

schedule:
  timezone: "Asia/Ho_Chi_Minh"
  start: "2026-12-15T20:00:00+07:00"
  end: "2026-12-15T22:00:00+07:00"
  recurrence: "one-time"

in_scope:
  repositories:
    - "backend/order-api (commit abc1234)"
  http_targets:
    - host: "staging.example.test"
      paths:
        - "GET /api/v1/orders"
        - "GET /api/v1/orders/{id}"
  test_roles: ["buyer-test-A", "buyer-test-B"]

out_of_scope:
  environments: ["production"]
  targets: ["third-party SSO", "payment gateway", "other subdomains"]
  http_actions:
    - "POST /api/v1/refunds"
    - "DELETE /api/v1/orders/{id}"
  methods: ["DAST active scan", "stress/load testing", "DoS testing"]

limits:
  max_requests_per_second: 2       # Example value, use only when approved
  max_concurrent_requests: 1       # Example value, use only when approved
  use_synthetic_data_only: true
  follow_redirects_outside_scope: false
  no_real_emails_sms_or_payments: true

stop_conditions:
  - "Approved time window expired"
  - "Request about to exceed approved target/method"
  - "Detected sending of real data or calling out-of-scope services"
  - "5xx errors, latency, or resource usage exceeding agreed thresholds"
  - "Asset owner or operations requests a stop"

communications:
  primary_contact_role: "Application owner"
  operations_contact_role: "On-call operator"
  security_contact_role: "AppSec lead"
  incident_channel_reference: "INCIDENT-CHANNEL-EXAMPLE"

evidence:
  artifacts: ["scan configuration", "run logs", "results", "coverage"]
  redact: ["credentials", "tokens", "cookies", "personal data"]
  retention_policy_reference: "INTERNAL-POLICY-EXAMPLE"

completion:
  deliverables: ["Findings", "Scope and limitations", "Untested risks"]
  approval_to_extend_required: true
~~~

Actual records must replace sample values with **real approval evidence**. The figures `2 requests/second` and `1 concurrent request` are illustrative values, not universal safety thresholds; load capacity and system policies must be verified. For some functions, even **a single** request can trigger an unwanted action.

### 4.1. Granular Testing Permission Matrix

Create a matrix so the team knows whether a technique is permitted on each asset:

| Asset | Semgrep/CodeQL | ZAP passive/baseline | ZAP active scan | Manual Testing |
| --- | --- | --- | --- | --- |
| Authorized backend repository | Permitted per approved commit and rules | Not directly applicable | Not directly applicable | Code review within granted scope |
| Staging order-read API | Not directly applicable | Permitted within window, host/method limits | Not approved | Role A/B testing with synthetic data |
| Staging refund API | Can analyze code if within repo scope | Not automatically inferred from read API | Excluded | Refund operations not approved |
| Production API | Source viewing only per repo access; do not infer runtime test permission | Out of scope | Out of scope | Out of scope |
| Third-party SSO/payment | Only internal integration code within scope | Out of scope | Out of scope | Out of scope |

The illustrative matrix above prevents a common mistake: interpreting “staging scan approved” as permission for every API, every HTTP method, and all supporting services.

## 5. Safety Checks Specific to SAST and DAST

### 5.1. SAST: Controlling Code Read Access and Analysis Data

Semgrep and CodeQL are useful for detecting suspicious code patterns or data flows before running the application. Even with low direct impact on the application server, SAST still requires checking:

1. **Code scope:** repository, branch/commit, modules, generated code, and third-party code.
2. **Rule/query set:** is it appropriate for the target language and vulnerability classes; which ignore rules or exclude configurations are used?
3. **Execution location:** internal machine, CI runner, organization-approved service; CPU/RAM resources and dependency access permissions.
4. **Where code/results are sent:** does the tool or integration upload source, snippets, dependencies, or reports to an external service?
5. **Secrets and sensitive data:** do not expose tokens, config files containing secrets, or proprietary code snippets in logs/artifacts beyond authorized access.
6. **Traceability:** results must be tied to a commit and rule version; finding a vulnerability does not prove the code is executed in production, and having no findings does not prove all logic is safe.

Example: a team is authorized to run CodeQL and Semgrep in internal CI on the backend repository, but does not have approval to send code to a new SaaS service. The right approach is to stay within the approved processing boundary or obtain a data-sharing decision before changing how it runs.

### 5.2. DAST: Confirming Request Types and Impact

ZAP can assist with content discovery, observing HTTP traffic, and performing dynamic checks. Before each type of activity:

| Activity | Items to Confirm |
| --- | --- |
| **Proxy/traffic recording** | Test users, data, and URLs are in scope; avoid storing unnecessary tokens, cookies, or customer data |
| **Spider/traditional spider/AJAX spider** | Permitted pages/routes; whether any GET triggers state changes; request limits and redirect scope |
| **API import** | An endpoint list in OpenAPI does not automatically mean all are authorized to call; filter paths, methods, and environment |
| **Passive scanning** | Traffic generation sources must still be controlled; passive reports do not replace active tests |
| **Active scanning** | Explicit approval for payloads, routes, accounts, rate/concurrency, synthetic data, schedule, and monitoring |
| **Authenticated testing** | Test accounts have accurate role permissions and stable sessions; do not use admin accounts to substitute for regular user checks |

**ZAP baseline** typically combines page discovery/access with passive analysis. Because discovery still sends requests, baseline should not be described as “zero traffic” or “zero impact.” **ZAP active scan** carries a different impact profile and must be explicitly authorized.

A useful operational rule is to configure the approved target/method list in both the **test data preparation process** and the **tool configuration**, then verify request logs afterward. Do not rely solely on the report printing the right hostname: tools may follow redirects or generate requests to auxiliary resources if not restricted.

## 6. Preparing a Safe Environment Before the Testing Window

### 6.1. Isolation and Data Preparation

Prefer a staging or test environment separated from production, with synthetic data, role-accurate accounts, and recovery mechanisms. Verify:

- The test database can be reset or restored, and backups/snapshots actually work.
- Email/SMS/webhook/payment calls are routed to mocks or controlled sinks; no notifications are sent to real customers.
- Whether queues, object storage, caches, search indices, and related services are shared with production.
- Secrets, session cookies, and personal data are managed per internal policy; reports are filtered before storage.
- Feature flags and the deployed build match the test objective; differences from production are documented to bound conclusions.

**An environment cannot be called safe just because its URL contains the word “staging.”** Dependencies and outbound data flows from that environment must be checked.

### 6.2. Setting Up Monitoring and Stop Thresholds

Before sending requests, confirm who monitors metrics: HTTP 5xx, latency, CPU/memory, database connections, queue backlog, and affected business operations. Stop thresholds must be chosen by the system owner and operations based on a baseline; do not apply a single “standard” threshold to all applications.

When a stop condition occurs, the procedure is:

1. **Stop generating new test requests** and halt the controlled job/runner.
2. **Notify the contact listed in the RoE**, stating the time, target, test type, request ID, and symptoms; do not send raw credentials.
3. **Record evidence and data state** so operations can assess, remediate, or restore.
4. **Resume only after valid confirmation** that the incident is resolved and testing authorization remains valid.

If an unapproved domain or endpoint appears, do not “send one test request just to see.” Stop that branch and adjust the scope.

## 7. End-to-End Example: An Order API Testing Session

Suppose a team develops an order API and wants to combine SAST with ZAP in staging. The following **hypothetical** scenario shows the pre-test and post-test confirmation process.

**Initial request:** “Scan the application to prepare for the weekend release.”

This request does not specify where to scan, who approves it, or which operations are safe. After working with the application owner and operations, the team turns it into a verifiable record:

| Field | Agreed Illustrative Value |
| --- | --- |
| Objectives | Find SQL injection patterns in backend; observe HTTP misconfigurations and verify order read authorization |
| Asset owner/approval | Application owner approves via referenced ticket; AppSec is the executing team |
| Source code | Backend repository, commit `abc1234`; run Semgrep and CodeQL in approved runners |
| Runtime | `https://staging.example.test/api/v1/`, GET only for order resources on the approved list |
| Accounts | Two test accounts A/B with orders belonging to two synthetic tenants |
| Schedule | 20:00–22:00 on 2026-12-15, timezone Asia/Ho_Chi_Minh |
| Boundaries | DAST passive/baseline and authorized GET tests; no active scan, no refund/delete requests, no scanning other hosts |
| Monitoring | Operations monitors requests and errors; stop on anomalies or window expiration |
| Deliverables | Report with build/commit, actually accessed URLs, findings, limitations, and untested areas |

### 7.1. Start of Session

The team verifies that the approval ticket is still valid, the staging build matches the commit, accounts A/B are genuinely tenant-isolated, and no real data exists. The CI job running SAST reads only the approved module and stores results against the commit. The DAST job is configured to send traffic only to the allowlist and not automatically run active scans.

### 7.2. During the Session

ZAP collects permitted traffic and logs accessed URLs. The tester uses the two test accounts to verify whether A’s orders can be accessed by B under the approved conditions and expectations.

If an endpoint returns a redirect to `login.identity-provider.example` (for example, an out-of-scope SSO provider), the team records the redirect and does not scan that domain. If 5xx errors spike or latency exceeds the approved threshold, the team stops rather than extending the time window or changing test methods on their own.

### 7.3. End of Session

The team shuts down traffic-generating jobs, reviews logs, redacts sensitive data, and publishes the report. The report clearly states:

- Which code Semgrep/CodeQL analyzed, which rules/queries were used, and at which commit.
- Which paths ZAP observed, which scan mode, and which test accounts were used.
- Which endpoints were not tested, such as refunds, order deletion, or SSO integration.
- Assumptions, alerts needing verification, and untested risk areas.
- Responsible owners and a follow-up testing plan if scope needs to be expanded later.

**Appropriate conclusion:** “Testing completed for the specified code and GET endpoints on staging; active scan, write/refund operations, and third-party SSO systems were not evaluated.” Do not write “no vulnerabilities remain across the entire system” merely because all jobs exited with success status.

## 8. Integrating Scope Validation into CI/CD

An automated pipeline can generate continuous traffic whenever code changes. Therefore, **scope and authorization must be checked as an entry precondition** for scan tasks.

~~~mermaid
flowchart LR
    PR["PR / Release request"] --> META["Read build metadata, objectives, RoE"]
    META --> G{"Approval valid and target matches?"}
    G -->|No| HOLD["Do not start scan; notify owner"]
    G -->|Yes| SAST["Semgrep / CodeQL within code scope"]
    G -->|Yes| DAST{"DAST allowed in this window?"}
    DAST -->|Yes| ZAP["ZAP with approved context and limits"]
    DAST -->|No| SKIP["Mark DAST not run, log reason"]
    SAST --> REPORT["Artifact: results + coverage + limitations"]
    ZAP --> REPORT
    SKIP --> REPORT
~~~

Recommended safeguards:

1. **Target and mode binding:** the ZAP job runs only when environment, URL, method, scan mode, credentials, and time window match an active RoE.
2. **Configuration change controls:** changing context, URL lists, enabling active scanning, increasing load, or switching staging to production must undergo re-evaluation/re-approval.
3. **Runner privilege separation:** scanners receive only required permissions; test account secrets are never printed in logs; artifacts are stored in access-controlled storage.
4. **Preventing overrun beyond the window:** timeouts and stop mechanisms must align with the approved schedule; automatic retries must not continue after authorization expires.
5. **Accurate status reporting:** “blocked due to missing authorization,” “not executed,” “completed with coverage gaps,” and “completed, no finding” are distinct outcomes.
6. **Traceability links:** run ID, approval ID, commit/build ID, timestamp, tool and rule/query version, run configuration, report, and any incidents.

Example pre-check logic in **pseudocode**, not an executable CI workflow:

~~~text
request = read_test_request()
roe = read_approved_rules_of_engagement()

if not roe.is_approved_by_authorized_owner:
    stop("MISSING_AUTHORIZATION")
if not roe.is_valid_at(current_time_with_timezone):
    stop("OUTSIDE_APPROVED_WINDOW")
if not request.targets_subset_of(roe.allowed_targets_and_methods):
    stop("SCOPE_MISMATCH")
if not request.scan_modes_subset_of(roe.allowed_scan_modes):
    stop("SCAN_MODE_NOT_APPROVED")
if not request.identities_subset_of(roe.approved_test_roles):
    stop("IDENTITY_NOT_APPROVED")

run_with_approved_rate_limits_and_stop_conditions()
publish_results_and_observed_coverage()
~~~

**Note:** RoE/approval records must be governed and verified independently; a person editing a workflow file should not be able to grant themselves extra testing permissions simply by modifying YAML in the same pull request. This design helps prevent a config change from accidentally turning a baseline/passive scan into an active scan.

### 8.1. When Must Re-Confirmation Be Requested?

An approval remains valid only as long as key factors remain unchanged. Re-evaluate when:

- Adding new hosts, subdomains, environments, repositories, or modules.
- Switching from SAST to DAST, from passive/baseline to active scan, or adding tests that can write/delete data.
- Changing schedule, frequency, request volume, or concurrency.
- Adding admin roles, real customer data, or third-party integrations.
- Changing the owner, execution account permissions, rollback conditions, or tools sending data to external services.
- An incident alters the risk level, safe boundaries, or monitoring capability.

**Needing to retest after a fix** does not automatically extend an expired approval. A recurring approval workflow may be used for repeated scans, provided the scope, schedule, and conditions of recurring runs are explicitly stated.

## 9. Handling Edge Cases and Unexpected Outcomes

| Situation | Appropriate Decision | Record |
| --- | --- | --- |
| Staging URL exists but no approval | Do not run DAST yet; identify approving authority | Testing request pending authorization |
| SAST approval exists but want to run ZAP active | Request additional approval for DAST active and impact limits | Proposed RoE amendment |
| ZAP spider follows redirect to third-party domain | Do not scan out of scope; block/exclude redirect in config | Redirect URL, timestamp, coverage gap |
| End time reached while scan is incomplete | Stop generating requests; request extension if needed | Completed portion, remaining portion, extension request |
| Single admin account does not represent regular users | Do not treat results as regular user authorization testing | Missing-role testing risk, request appropriate accounts |
| Staging sends real SMS or webhook | Stop, notify operations, assess impact | Incident/near miss and isolation plan |
| SAST detects a string resembling a secret | Do not copy into public tickets; handle per secret policy | Redacted finding and remediation guidance |
| Critical finding outside target objective | Record available evidence within approved scope, notify owner; do not expand exploitation | Finding, hypothetical impact, recommendation for further verification |

The key distinction is that **discovering an anomaly** does not automatically grant permission to investigate deeper with arbitrary techniques. Document it, protect minimal evidence, and request additional scope if needed.

## 10. Case Study Exercises

### Scenario A — “I already have an account, so can I scan?”

A developer is given a staging account and successfully calls GET APIs. They want to run a ZAP active scan across all endpoints before opening a pull request. The application owner has not approved active scanning; POST APIs may send real emails.

**Task:** identify at least three missing items and the appropriate action.

**Hint:** a staging account is not equivalent to active scan permission. Need to confirm the asset owner, objective, approved endpoints/methods, time window, load limits, synthetic data, email blocking mechanism, and stop conditions. Until proper authorization is obtained, perform only already-authorized tasks such as SAST on the permitted repository.

### Scenario B — Difference Between Passive and Active

A team says: “We’re only running ZAP baseline, so we don’t need to ask about schedule or request limits.” In the logs, the spider sent hundreds of GET requests; one GET accidentally triggered a resource-heavy data export.

**Task:** explain why this reasoning is incorrect.

**Hint:** the passive scanner only analyzes traffic, but spider/baseline can still generate requests. Targets, time window, traffic rate, and side-effect routes must still be restricted; results must state the scan mode, URLs actually accessed, and any incidents.

### Scenario C — Permissions on Third-Party Systems

The staging application uses another vendor’s SSO. ZAP gets redirected to an SSO host not listed in the RoE. A team member suggests scanning that host too to check for login bugs.

**Task:** decide how to handle it.

**Hint:** stop the scan branch toward the out-of-scope system; do not infer authorization from the application integrating with SSO. Report to the owner and obtain appropriate authorization from the responsible party if assessing that host is genuinely required. Other in-scope parts of the test may continue.

### Scenario D — CI Runs on Time but Wrong Build

The pipeline is configured to scan staging at 21:00. The approval ticket covers build `B-101`, but staging was deployed with build `B-102` earlier that day, adding new endpoints.

**Task:** should the DAST job run under the old ticket?

**Hint:** re-confirm because the actual target and scope have changed. Check whether the RoE covers any build in that environment or only build B-101, and update targets/exclusions and approvals before running. Do not combine SAST results from B-101 with DAST results from B-102 as if they were the same version.

### Scenario E — Window Almost Over and 5xx Rising

The scan is running at 21:58 and is approved until 22:00. The dashboard shows an abnormal rise in 5xx errors, though the scanner estimates it has not finished.

**Task:** determine the priority action.

**Hint:** stop generating requests immediately due to the abnormal condition, notify on-call, and record evidence. Do not wait until 22:00 and do not extend the window yourself. Investigate the incident, document untested portions, and seek confirmation before any further runs.

## 11. Pre-, During-, and Post-Test Checklists

### Before Running

- [ ] Asset owner, approver, and authorized team are correctly identified.
- [ ] Approval has a traceable reference, is valid, and covers the **actual testing techniques**.
- [ ] Objectives, expected evidence, and conclusion limits are documented.
- [ ] Repository/commit, host/path/method, environment, and roles are explicitly declared.
- [ ] Time window, timezone, deployment/maintenance schedules, and on-call contacts are confirmed.
- [ ] Synthetic data, test accounts, integration mocks, and appropriate backups/rollbacks are ready.
- [ ] Load limits, exclusions, host lists, and stop conditions are defined; tools are configured accordingly.
- [ ] Team knows how to contact the owner/on-call and stop the job immediately when needed.

### During Execution

- [ ] Run only permitted tests, payloads, URLs, methods, and accounts.
- [ ] Monitor responses, traffic, errors, resources, and business impact per the RoE.
- [ ] Stop if a stop condition is triggered or an unapproved new scope is encountered.
- [ ] Record run ID, timestamps, build, rule/query version, tools, and configuration changes.

### After Execution

- [ ] Stop traffic-generating tools and confirm tasks have terminated.
- [ ] Collect results, necessary logs, and actual coverage; remove secrets/sensitive data.
- [ ] Distinguish verified findings, alerts requiring verification, proven false positives, and untested areas.
- [ ] Clearly state conclusion scope, incidents encountered, and remaining open risks.
- [ ] Hand over to the system owner, track fixes/retests, and request re-approval if scope changes are needed.

## Key Takeaways

Before any SAST/DAST activity, confirm **authorization – objectives – schedule – boundaries** with clear, traceable information. SAST requires controlling access to source code and analysis data flows; DAST requires controlling targets, request types, timing, load, and impact on the running application. RoEs, safe testing environments, monitoring, and stop conditions enable teams testing with Semgrep, CodeQL, ZAP, or manual tools to **gather useful evidence within authorized boundaries**, then feed results responsibly into CI/CD and risk remediation workflows.
