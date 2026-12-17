# Dynamic Application Security Testing (DAST) on Authorized Environments

In the **DEVSECOPS_PIPELINE_SECURITY** module, Dynamic Application Security Testing (DAST) evaluates a running application by sending requests to web interfaces, APIs, or services placed in scope, then analyzing observed responses and behaviors. DAST can uncover flaws that surface only when components interact, such as insecure HTTP/TLS configurations, missing security headers, broken access controls, authentication bugs, unsafe input handling, or unintentionally exposed endpoints.

DAST interacts directly with a live running system. Therefore, before running it, clearly establish the owner, target, environment, time window, test types, test accounts, load limits, and data handling rules. Only test systems owned by the organization or explicitly authorized in writing/approved accordingly. A publicly reachable URL does not imply permission to scan.

DAST complements SAST, SCA, and configuration checks. SAST analyzes source; SCA evaluates dependencies; DAST observes the behavior of deployed applications. Neither technique fully replaces the others. DAST results must bind to application version, artifact digest, environment configuration, timestamp, and tested scope so stale reports are never misapplied to new releases.

## Learning Objectives

After this lesson, learners will be able to:

- Explain how DAST tests running applications and distinguish it from SAST, SCA, and other runtime checks.
- Define authorization, target scope, and rules of engagement prior to scanning.
- Prepare staging/ephemeral environments, test data, and least-privilege test accounts.
- Choose crawl, passive scan, and active scan modes aligned with risk tolerance.
- Restrict request rates, concurrency, request volume, and state-mutating operations.
- Integrate DAST into CI/CD without granting production secrets or deploy permissions to scanners.
- Analyze findings, verify false positives, and bind results to specific artifacts/deployments.
- Retain evidence, handle scanner failures, and manage exceptions per policy.

## 1. What Does DAST Check?

DAST sends requests to a running application and evaluates responses, navigation flows, cookies, headers, errors, and endpoint behavior. It can test web applications, APIs, HTTP services, and other application protocols where supported by tooling.

Common issue categories checked:

- **HTTP/TLS configuration:** HTTPS, certificates, redirects, HSTS, cookie attributes, and security headers.
- **Authentication:** login, session lifecycle, MFA flows, token handling, and authentication errors.
- **Authorization:** resource access by role, tenant, or owner; endpoint-level permission checks.
- **Input handling:** validation, encoding, parsing, and handling of untrusted input.
- **Session management:** cookie scope, expiration, logout, session rotation, and session fixation prevention.
- **Information exposure:** stack traces, debug endpoints, directory listings, server banners, or sensitive data in responses.
- **API behavior:** schemas, methods, content types, error handling, rate limits, and access controls.
- **Security configuration:** CORS, cache policies, redirects, response headers, and admin endpoints.
- **Application flow:** business workflow steps, state transitions, and behavior under missing or invalid privileges.

DAST observes the surface reachable from the target. It may miss internal logic, uninvoked code paths, features hidden behind feature flags, or flaws triggered only by specific data. Combine results with code reviews, unit/integration tests, SAST, SCA, and threat modeling.

## 2. Distinguishing DAST from Other Checks

| Technique | Target | Appropriate Timing | Main Limitations |
|---|---|---|---|
| SAST | Source code and data flow | PR, merge, and trusted build | Does not fully observe live runtime/configurations. |
| SCA | Dependencies, packages, and licenses | Manifest/lockfile changes, build, and release | Does not prove the app configures or uses dependencies safely. |
| DAST | Running application and in-scope endpoints | Staging, ephemeral environments, and authorized scheduled checks | Sees only reachable behavior in the tested config and flows. |
| IAST | Application running with agent/instrumentation | Integration tests or staging | Requires agent integration; may not fit all runtimes. |
| RASP/runtime protection | Behavior inside the application process | While the application operates | A runtime detection/blocking control, not a DAST replacement. |
| API security testing | API contracts, authorization, and business flows | PRs with test environments, staging, and release | Requires understanding schemas, roles, and business data. |
| Penetration testing | Deep assessment within scope and rules of engagement | Before major releases or scheduled | Requires skilled testers and dedicated scope approval. |

Automated DAST works best for repeatable checks, configuration verification, and common vulnerability classes. It does not prove an application has zero vulnerabilities and does not replace penetration testing or complex business-logic reviews.

## 3. Authorization and Test Scope

Before sending any requests, confirm explicit authorization to test. Scope must specify targets and permitted actions. Never extrapolate permission from a single hostname to an entire domain, subnet, tenant, or related system.

Authorization records should include:

- Application/service name and responsible owner.
- Permitted environments: ephemeral, development, staging, or specifically approved production.
- Permitted domains, hostnames, base URLs, API base paths, and endpoints.
- IPs or network segments if scope is network-address-based.
- Time window, timezone, and incident contact.
- Permitted test types: passive, authenticated crawl, active scan, or API test.
- Permitted test accounts, roles, and tenants.
- Limits on request rate, concurrency, duration, and mutable data.
- Out-of-scope endpoints, actions, and systems to exclude.
- Stop conditions, rollback procedures, and notification paths for unexpected impact.
- Approver and reference to ticket/change record.

### Scope Must Be Explicit and Machine-Checkable

A well-defined scope uses hostname/path allowlists and explicitly excludes unauthorized systems. If the application redirects to an identity provider, payment gateway, analytics service, or third-party SaaS, do not automatically scan those hosts. Scan them only with separate authorization from their owners.

Do not use broad domain wildcards like `*.example.com` without verifying every subdomain and its authorization. Never scan random IP addresses or external systems discovered during crawling if they lie outside scope.

### Permitted Environments

Prefer ephemeral or staging environments configured closely to production while using synthetic data and test accounts. If only production exists, obtain explicit authorization for production DAST, approved schedules, action restrictions, and on-call contacts. Never treat user-level access to an application as authorization to run security scans.

## 4. Rules of Engagement

Rules of engagement define how testing is conducted to prevent harm to services and data. They serve as an operational agreement among security teams, application owners, and infrastructure teams.

Items to align on:

- Scan profile and aggressiveness of each check.
- Whether state-changing requests are permitted or passive inspection only.
- Whether creating, modifying, or deleting test data is allowed.
- Sensitive endpoints to exclude, such as logout, delete, payments, live email/SMS triggers, or admin actions.
- Rate limits, concurrency, timeouts, and maximum duration.
- Test accounts/roles and corresponding test data.
- How to handle CAPTCHAs, MFA, rate limits, and account lockouts.
- Protection of captured data, cookies, tokens, and responses containing sensitive information.
- Communication channels if the scanner causes errors or finds critical issues.
- Stop conditions and who is authorized to halt the scan.
- Report storage and evidence retention periods.

Never attempt to bypass CAPTCHAs, MFA, WAFs, or rate limits by ramping speed, rotating identities, or using evasion techniques outside approved scope. If defenses block scanning, document the limitation and coordinate with the owner for a test window or appropriate staging configuration.

## 5. Preparing Staging or Ephemeral Environments

Test environments should resemble production closely enough for meaningful results while containing blast radius if scanners send unexpected requests.

Preparation checklist:

- Use verified builds/artifacts and record the deployed digest.
- Use production-like configs for authentication, TLS, routing, and security headers.
- Use an isolated database or anonymized snapshot.
- Provision dedicated test accounts per role, tenant, and permission set under test.
- Disable real email, SMS, webhook, or payment dispatch; use sandbox/mock endpoints.
- Block outbound connectivity to production services and out-of-scope systems.
- Set up test data backup/reset and recovery procedures.
- Record feature flags, config versions, and test data versions.
- Enable application, gateway, and scanner logs to correlate requests with findings.
- Assign someone to monitor the environment during the scan window.

Never use real production data merely to increase environment realism. Where representative data is needed, use synthetic data or snapshots sanitized per data policies. Ensure test accounts cannot access real user tenants or data.

## 6. Creating Test Accounts and Testing Permissions

Authenticated DAST inspects pages and APIs accessible only after login. Scanner accounts must carry least privilege and isolated data.

Create test roles matching the application model, for example:

- Anonymous: unauthenticated.
- Basic user: read and write within their own test tenant.
- Elevated user: specific defined business privileges.
- Read-only operator: views operational data without modifying it.
- Test administrator: used only if authorization permits testing administrative functions.

Each account requires an owner, expiry, credential provisioning/revocation flow, and data scope. Provision credentials at runtime via CI secret stores; never commit passwords/tokens to repositories, scan configs, or logs. Tokens must be short-lived and valid only in the test environment.

### Testing Authorization Across Multiple Identities

To verify access controls, prepare at least two independent test users/tenants with synthetic data. Confirm user A cannot read or modify user B's resources unless policy allows sharing. DAST can help inspect endpoints and responses, but business authorization requires test cases derived from the application's permission model.

Never use an admin account as a stand-in for every role. If a scanner logs in solely as an admin, it misses authorization flaws affecting standard users.

## 7. Crawling and Mapping the Application Surface

Before active scanning, establish which endpoints will be visited. Crawling gathers links, forms, routes, and API references within scope. A clean map focuses scanning and reduces unnecessary requests.

Sources for endpoint inventory:

- Links and forms crawled from the application.
- OpenAPI/Swagger schemas or API catalogs approved by the owner.
- Route lists from build/test metadata.
- Endpoints exercised in test suites or contract tests.
- Endpoint lists confirmed by the owner.
- Browser flows for apps using JavaScript client-side routing.

Never allow crawlers to follow every link outside the target. Configure contexts/allowlists and validate redirects. If URLs contain tokens, session IDs, or personal data, never log raw values into reports; apply redaction.

### Crawling JavaScript Applications

SPAs may render routes only after executing JavaScript. Use browser-based crawlers or API schemas to discover endpoints. Browser automation must run in clean profiles free of real user accounts or cookies from other environments. Restrict domains and block loading out-of-scope external resources.

## 8. Passive Scans and Active Scans

DAST typically involves two operational modes:

- **Passive scan:** analyzes requests/responses without intentionally sending crafted payloads likely to alter behavior. Suitable for checking headers, cookies, data exposure, and configuration issues.
- **Active scan:** sends crafted or mutated requests to probe input handling and authorization. Detects broader vulnerability classes but risks creating data, triggering business flows, or loading systems.

Start with crawling and passive scanning, review discovered scope/endpoints, and run active scanning only when authorization and rules of engagement permit. Active scans need bounded profiles, rate controls, test accounts, and stop triggers. Never run aggressive default profiles on unverified systems.

### Selecting Scan Depth

| Mode | Purpose | Prerequisites |
|---|---|---|
| Baseline/passive | Check responses and basic configurations | Target verified; low request rate; no state-mutating operations. |
| Authenticated passive | Observe post-login endpoints | Test accounts, scope, and session handling confirmed. |
| Bounded active | Probe selected inputs/endpoints | Active scan authorization, endpoint allowlist, rate limits, and test data. |
| API-focused | Test APIs by schema and role | Verified OpenAPI/schema, in-scope targets and methods. |
| Scheduled deep scan | Deeper scheduled checks | Agreed test window, monitoring, on-call owner, and stop conditions. |

Never escalate from passive to active merely because a report showed zero findings. Obtain explicit decisions on authorization and impact before changing profiles.

## 9. API Testing

APIs often expose functionality absent from web UIs. API DAST requires verified schemas and credentials to understand endpoints, methods, parameters, and expected responses.

Check points:

- Whether endpoints and methods match the approved API contract.
- Whether authentication is enforced on sensitive endpoints.
- Whether authorization is checked at object, function, and tenant levels.
- Whether schema validation rejects malformed data or disallowed fields.
- Whether error responses omit stack traces, secrets, and internal details.
- Whether CORS, content types, caching, and security headers are appropriate.
- Whether rate limiting and abuse protections operate per policy.
- Whether deprecated API versions or retired endpoints are properly managed.
- Whether unnecessary HTTP methods are disabled.

Do not blindly invoke every method in a schema if they create or delete data. Tag operations with side effects and test them only in sandboxes with synthetic data. Payment, notification dispatch, account deletion, or privilege-change endpoints must be excluded or tested via dedicated approved harnesses.

## 10. Testing Authentication and Sessions

Authenticated DAST must maintain valid sessions without leaking credentials. Login scripts or token injection configurations must be protected like any sensitive pipeline component.

Checks:

- Login endpoints and authentication flows using test accounts.
- Session cookies carry appropriate `Secure`, `HttpOnly`, and `SameSite` flags.
- Session expiration and logout invalidate sessions effectively.
- Tokens do not appear in URLs, logs, or error messages.
- Post-login redirects do not send sessions to out-of-scope domains.
- Refresh and access tokens have appropriate lifetimes and scopes.
- MFA flows are tested as permitted by the owner; never attempt to bypass MFA.
- Test accounts do not get locked out by repeated invalid-password probes.
- User A's session cannot be reused to access user B's data.

Scanner credentials should be injected at runtime from a secret manager and never appear on command lines or in debug logs. If the tool persists session state, place files in restricted temporary workspaces and delete them afterward; keep redacted reports rather than raw cookies/tokens.

## 11. Testing Authorization and Tenant Isolation

Authorization bugs may go unseen when testing with a single account. Design test cases across roles and resources.

A sample test matrix:

| User | Resource | Action | Expected Result |
|---|---|---|---|
| Anonymous | Public endpoint | Read | Only public data returned. |
| Anonymous | Private endpoint | Read/write | Denied or authentication required. |
| User A | User A's resource | Read/write per role | Allowed within role scope. |
| User A | User B's resource | Read/write | Denied unless sharing is explicitly permitted. |
| Read-only user | Assigned resource | Modify/delete | Denied. |
| Elevated user | Restricted admin function | Execute | Only actions belonging to the role are allowed. |

DAST can automate parts of this matrix using authenticated contexts or API tests. However, test designers must supply user-resource relationships and expected outcomes. Do not assume every HTTP 200 is a bug or every HTTP 403 is correct; inspect response bodies, side effects, and business rules.

## 12. Rate Limiting and Impact Controls

Scanners generate far more traffic than typical users. Unbounded scanning can exhaust connection pools, queues, CPU, or databases, or trigger rate limits that lock out test accounts.

Configure limits:

- Maximum requests per second and concurrency.
- Number of endpoints, parameters, and payloads tested.
- Total scan duration and per-request timeouts.
- Retry counts and backoff on 429/503 responses.
- Maximum response sizes and downloaded payloads.
- Crawl depth and maximum URL count.
- Number of concurrent test accounts and sessions.
- Scan windows outside peak hours.
- Error rate/latency thresholds triggering automatic halt.

Start low, watch metrics, and increase only after the owner confirms system headroom. Never ramp speed to defeat rate limits. When receiving 429 or throttling signals, respect backoff and target rules.

### Stop Conditions

Halt the scan upon any of these signs:

- Error rate or latency exceeds agreed thresholds.
- Health checks fail or the service stops responding.
- Scanner sends requests to out-of-scope hosts/paths.
- Unplanned creation, modification, or deletion of real data occurs.
- Test accounts lock out or credentials show signs of exposure.
- The owner or incident responder requests a halt.
- The scanner fails to honor rate limits or rules of engagement.

Jobs must log the stop reason and preserve partial reports with an `incomplete` status. Never mark an aborted scan as PASS.

## 13. Integrating DAST into CI/CD

DAST can run against ephemeral environments per PR, against staging after trusted builds, or on a schedule against deployed apps. Placement depends on environment spin-up time, test data, and scan intrusiveness.

Reference flow:

1. Build artifact from an accepted commit.
2. Deploy artifact by digest into an ephemeral/staging environment.
3. Seed test data and least-privilege test accounts.
4. Verify target health, TLS, scope, and authorization reference.
5. Run crawl and passive scan.
6. Where permitted, run bounded active scan by profile and endpoint.
7. Normalize findings, redact sensitive data, and bind to commit/digest/environment.
8. Evaluate gate and create tickets for findings needing remediation.
9. Tear down test environments or reset data per lifecycle.
10. Promote/deploy only when mandatory gates and approvals pass.

### PR-Based vs. Release-Based DAST

| Execution Model | Benefits | Limitations/Controls |
|---|---|---|
| Per PR on ephemeral app | Fast feedback tied to specific changes | Environment spin-up cost; must use test data/identities; no production secrets. |
| Post-merge on staging | Tests release-near artifact with integrated config | Findings arrive later than PR; must link digest and commit. |
| Scheduled on staging | Detects regressions and configuration-driven issues | Reports must specify version/config at scan time. |
| Approved production | Observes live configuration | Execute only within explicit scope/time window, safe profile, and live monitoring. |

Never schedule active DAST against production by default without explicit authorization and rules of engagement. Passive checks carry lower impact yet still require scope, data protection, and request limits.

## 14. Separating DAST Permissions from Deploy Permissions

Scanners need access to targets and possibly test credentials. They do not need source write access, artifact signing keys, or production deploy privileges.

A separation model:

- **Environment provisioner:** provisions ephemeral/staging environments from verified artifact digests.
- **DAST job:** accesses only in-scope targets, uses test identities, and writes reports to a separate store.
- **Result evaluator:** reads reports, applies policies, and produces gate decisions.
- **Deployment job:** runs only after gates/approvals, using environment-specific identities.
- **Cleanup job:** tears down test environments and data with restricted rights.

If a DAST job is compromised via a malicious response or parser bug, its permissions must not allow modifying source, swapping artifacts, reading production secrets, or altering environments. DAST runners should be ephemeral and never share workspaces, caches, or daemons with signing and deploy jobs.

### Secrets for Authenticated Scans

Test credentials should be injected directly into DAST jobs from a secret manager, scoped solely to test environments, and expire quickly. Never pass tokens via command-line arguments or print environment variables to logs. If the scanner persists cookies/sessions, use protected temporary files and delete them post-scan.

Never use production credentials to scan staging. If production-like roles must be tested, provision test accounts with equivalent permissions restricted to synthetic data and isolated resources.

## 15. Example Running a Baseline Scan with OWASP ZAP

OWASP ZAP can run baseline scans to crawl and perform passive checks. The example below targets an owner-approved staging site:

```bash
export DAST_TARGET="https://staging.example.internal"

./zap-baseline.py \
  -t "$DAST_TARGET" \
  -m 3 \
  -T 10 \
  -J zap-report.json \
  -r zap-report.html
```

`DAST_TARGET` must come from an approved environment configuration, never arbitrary URLs supplied in PR content. Baseline runs focus on crawl/passive checks; depending on versions and configs, they may access discovered URLs within context. Configure allowlists/exclusions and validate reports before gating. Pin ZAP image/tool versions and retain database/rule versions for reproducibility.

### Active Scans Only with Explicit Authorization

ZAP also supports active scanning, which sends mutated inputs and exercises app behavior. Enable it only in authorized environments with scope/endpoint allowlists, test accounts, rate limits, test data, and stop conditions. Never switch baseline to active scanning simply by flipping a flag without updating rules of engagement.

When active scanning is needed, use profiles reviewed in a security repository or managed scanner configs. Re-verify the target before execution; never let PR parameters or variables select destination hosts. Record profile ID, scanner version, scope, and authorization reference in reports.

## 16. Example OpenAPI-Driven API DAST

API scans require a verified schema. OpenAPI documents may specify server URLs differing from staging targets, so override/validate server endpoints against allowlists.

Reference workflow:

1. Fetch the OpenAPI schema from a reviewed commit or internal API catalog.
2. Check schema version and server URLs; strip out-of-scope endpoints.
3. Select permitted operations; flag state-mutating operations.
4. Provision test tokens per role and tenant.
5. Run API security tests with rate limits.
6. Collect redacted responses/findings.
7. Bind the report to schema digest, target version, and application artifact digest.

Never use a schema returned by an untrusted target to dynamically expand scan scope. Schemas are scanner inputs and must be treated as untrusted data; never execute embedded extensions or scripts within schema documents.

## 17. Protecting DAST Data and Evidence

DAST reports may contain internal URLs, requests/responses, cookies, tokens, emails, personal data, or sensitive payloads. Sanitize evidence before storage and restrict read access.

A report record should include:

- Application/service ID and owner.
- Target environment, normalized base URL, and scope reference.
- Authorization/ticket/change reference.
- Artifact digest, source commit, and deployment revision.
- Scanner name/version, scan profile, and rule/database version.
- Scan start/end times, timezone, runner identity, and job ID.
- Authentication context/test roles, excluding credential values.
- Endpoint coverage, request count, rate/concurrency, and completion status.
- Finding ID, severity, confidence, redacted evidence, and remediation.
- Gate decision, policy version, exceptions, and approver.
- Stop reason or unscanned scope portions.

Never store raw Authorization headers, session cookies, passwords, private keys, or tokens. If full request/response captures are needed for investigation, store them in encrypted evidence vaults with access logs and separate retention; standard reports should contain redacted versions only.

## 18. Analyzing Findings and Verifying False Positives

Scanners may emit findings from real weak configurations, truncated responses, intermediate proxies, or legitimate application behavior. Verify findings before accepting or dismissing them.

Workflow:

1. Identify finding ID, URL/endpoint, parameter, request/response evidence, and rule ID.
2. Verify target, environment, artifact digest, and configuration at scan time.
3. Review redacted requests/responses and correlated application logs.
4. Reproduce safely with test cases in an authorized environment.
5. Evaluate impact, exploitability, exposure, and affected data/resources.
6. Classify as confirmed, likely, false positive, accepted risk, or inconclusive.
7. Assign owner, remediation action, SLA, and retest requirement.
8. If suppressing, scope tightly to rule/endpoint/parameter and set a review date.

Do not mark a finding false positive merely because the app still works or the scanner failed to reproduce it on a second run. Document evidence and rationale. If evidence is insufficient, mark inconclusive and require manual verification.

### Severity and Context

Severity must account for flaw type, exploitability, exposure, data sensitivity, endpoint privileges, and compensating controls. A missing header carries different impact across applications; cross-tenant authorization flaws can be critical even if a scanner rates them medium.

Gate policies must define thresholds per application class rather than applying one uniform severity bar oblivious to business context or exploitability.

## 19. Security Gates for DAST

DAST gates must evaluate both findings and scan completeness. A scan covering only public pages cannot certify authenticated APIs were tested.

Gate conditions may include:

- Target and authorization reference match approved scope.
- Scanner version/profile/rule set is approved.
- Scan completed mandatory scope without premature halts or missing critical endpoints.
- Zero findings exceed severity/exploitability thresholds.
- Findings have assigned owners or valid exceptions.
- Reports contain no unredacted secrets/tokens.
- Results bind to the exact artifact digest/deployment revision.
- Target health remained unimpacted by scanning.
- Additional approvals exist when active profiles or sensitive environments were scanned.

### Statuses That Must Be Distinguished

| Status | Meaning | Reference Decision |
|---|---|---|
| Passed | Mandatory scan completed with no threshold-exceeding findings | May proceed if other gates also pass. |
| Failed | Blocking policy findings or target failed requirements | Block promotion/deploy; create remediation. |
| Incomplete | Scan halted, endpoints missed, or coverage below threshold | Never treat as PASS; re-run or obtain explicit exception approval. |
| Unavailable | Scanner, target, or required service failed operationally | Retry/approved fallback; mandatory gate never auto-skipped. |
| Exception | Authorized role accepted bounded risk | Requires owner, rationale, scope, compensating controls, and expiry. |
| Not applicable | Check type does not apply to this app | Document rationale and verifier; never use to mask missing jobs. |

Do not rely solely on exit codes if a scanner has nuanced outcomes. Report parsers must determine scan completeness, coverage, finding severity, and tool errors. Missing or unparseable reports must yield `unavailable`/`incomplete`.

## 20. False Positives, Suppressions, and Exceptions

Suppressions reduce noise yet create blind spots if overly broad.

Each suppression/exception must include:

- Specific finding/rule ID and target/endpoint.
- Technical rationale and verification evidence.
- Exact scope, avoiding domain-wide exclusions unless necessary.
- Owner and approver.
- Expiration or re-review date.
- Compensating controls and removal criteria.
- Link to tracking ticket/remediation.

Never disable an entire scanner over a single false-positive finding. Never apply broad wildcard exclusions like `/api/*` or entire authenticated zones when only one endpoint was verified. Re-evaluate suppressions whenever applications or rule sets change.

## 21. Protecting DAST Scanners and Runners

DAST scanners ingest responses, HTML, JavaScript, archives, OpenAPI schemas, and may run browser engines. All such data may be untrusted. Harden scanners like any job handling untrusted inputs.

Controls:

- Pin scanner images/binaries and browser engine versions.
- Run inside ephemeral containers/VMs as unprivileged users.
- Limit CPU, memory, disk, request counts, and duration.
- Never mount Docker sockets, host filesystems, or shared credential directories.
- Allow network access only to target and required services; block out-of-scope egress.
- Use short-lived, narrowly scoped test credentials.
- Separate write-privileged report uploaders from scanners when needed.
- Update scanner/rule databases via reviewed workflows.
- Limit response sizes, crawl depth, file downloads, and JavaScript execution.
- Clean up sessions, cookies, temp files, and test data per lifecycle.

Never run scanners privileged or as root on runners holding other credentials. If tools need specialized browser/container capabilities, isolate them in dedicated runner pools with documented privileges.

## 22. Monitoring the Target During Scans

DAST requires observing both application and scanner to catch unintended impact early.

Monitor:

- HTTP 5xx rates, timeouts, latency, and connection errors.
- CPU, memory, threads, connection pools, and queue depth.
- Database load, locks, slow queries, and connection counts.
- Authentication failures, account lockouts, and rate-limit events.
- Error logs, crashes, restarts, and health checks.
- Request volume by scanner identity/IP and endpoint.
- Unexpected outbound egress from the target to external services.
- Data growth or unintended side effects in test databases.

Establish pre-scan baselines and halt thresholds. When thresholds trip, pause or throttle the scanner per policy and notify owners. Never push onward merely to finish coverage.

## 23. Handling Scanner or Target Failures

Scans may fail due to unavailable targets, invalid certificates, broken login flows, timeouts, corrupted rule databases, or network blocks.

Workflow:

1. Record status, target, scan profile, scanner version, and specific error.
2. Verify authorization/scope and target health before retrying.
3. Classify cause: scanner, network, identity, application, or test data.
4. Retry within approved limits while honoring approved rate/concurrency.
5. If scope/profile adjustments are needed, obtain owner approval before re-running.
6. If a mandatory scan cannot complete, halt the gate or obtain a time-bound exception.
7. After fixing, re-run and bind the new report to the same artifact digest or deployment revision.

Never redirect scans to another target or disable TLS verification just to make a scan succeed. Never interpret timeouts as zero findings. If the application changed between runs, record the respective revisions/configs and do not merge reports as a single state.

## 24. Integrating Results with Releases and Deployments

DAST reports must bind to the exact application version tested. A staging report on artifact digest A does not apply to digest B, even if they share a version label.

Required linkages:

- Source commit and build run.
- Artifact/package digest deployed to the target.
- Deployment ID, config revision, and environment.
- Scanner profile/version/ruleset and authorization reference.
- Target scope, test roles, and endpoint coverage.
- Findings, gate decision, and exceptions.
- Approval/release record and scan timestamp.
- Runtime state during scan (image digest, service revision, or package hash).

If the artifact changes, re-evaluate which scans must re-run. If only environment configuration changes, target DAST may still need to re-run because the attack surface changed. If vulnerability rules/databases update while the artifact stays unchanged, re-evaluate reports or re-scan per policy.

Never let deployment jobs grab the latest report by application name without checking digest/revision. They must fetch the report bound to the exact release candidate.

## 25. Example Privilege-Separated DAST Pipeline

The example below illustrates deploying a built artifact to staging and running an independent DAST job. Action/tool names are placeholders; pin versions, runners, and images per organizational policy.

```yaml
permissions: {}

jobs:
  deploy_staging:
    runs-on: [self-hosted, staging-deploy]
    permissions:
      id-token: write
    steps:
      - name: Deploy approved digest
        run: ./trusted-tools/deploy-by-digest --environment staging

  dast_staging:
    needs: [deploy_staging]
    runs-on: [self-hosted, ephemeral-dast]
    permissions: {}
    steps:
      - name: Validate authorized target
        env:
          DAST_TARGET: ${{ vars.STAGING_DAST_TARGET }}
          SCOPE_ID: ${{ vars.STAGING_DAST_SCOPE_ID }}
        run: ./trusted-tools/validate-dast-scope --target "$DAST_TARGET" --scope "$SCOPE_ID"

      - name: Run baseline scan
        env:
          DAST_TARGET: ${{ vars.STAGING_DAST_TARGET }}
        run: ./trusted-tools/run-zap-baseline --target "$DAST_TARGET" --report dast-report.json

      - name: Evaluate DAST policy
        run: ./trusted-tools/evaluate-dast-report --report dast-report.json --policy security/dast-policy.yml

  promote_release:
    needs: [dast_staging]
    environment: production
    runs-on: [self-hosted, dedicated-release]
    permissions:
      id-token: write
    steps:
      - name: Verify digest and DAST approval
        run: ./trusted-tools/verify-release-evidence-and-promote
```

This is an architectural example, not a complete workflow. Ensure `DAST_TARGET` is admin-configured rather than read from PRs; `validate-dast-scope` validates hostname/path against allowlists and authorization records; reports bind to artifact digest and deployment ID; and promotion jobs verify exact reports and approvals. `dast-report.json` may contain sensitive data and requires redaction before upload to report stores. DAST jobs receive neither production secrets nor deploy permissions.

If authenticated DAST needs test credentials, provision them from a secret manager solely inside that job and scoped strictly to staging. Never place credentials into public variables or artifact reports.

## 26. Testing DAST Workflow Quality

Periodically test both scanners and policy pipelines against test targets containing simulated vulnerabilities and known behaviors. Never create vulnerabilities or fire test payloads against out-of-scope systems.

Test scenarios:

| Scenario | Expected Outcome |
|---|---|
| Target not in allowlist | Scanner sends no requests; gate reports invalid scope. |
| Target redirects to out-of-scope domain | Redirect blocked or requires separate approval. |
| Missing authorization reference | Scan refuses to start. |
| Expired test credential | Scan reports authentication failure/incomplete, never PASS. |
| Scanner hits rate limit | Backs off or halts per rules of engagement. |
| Target latency/errors exceed threshold | Scan halts and alerts owner. |
| Findings exceed threshold | Gate fails and creates remediation record. |
| Scanner unavailable | Gate reports unavailable/incomplete per policy, never auto-PASS. |
| Report contains cookies/tokens | Redaction blocks saving raw reports to general stores. |
| Artifact digest changes after scan | Old report rejected for new release candidate. |
| Unplanned side effects | Scan halts, test data restored, incident investigated. |
| Expired exception | Gate requires re-triaging finding or new approval. |

Verify audit events as well: who requested the scan, who approved scope, which runner executed it, which targets were accessed, which report was generated, and how the gate decided.

## 27. Checklist for DAST on Authorized Environments

- [ ] Authorization and owner confirmation cover target, environment, time window, and scan type.
- [ ] Scope allowlists specify exact hostnames/paths/APIs; redirects and external hosts are controlled.
- [ ] Rules of engagement define passive/active modes, side effects, rates, concurrency, and stop conditions.
- [ ] Ephemeral/staging preferred; production tested only under explicit approval.
- [ ] Target artifact digest, source commit, config revision, and deployment ID are recorded.
- [ ] Synthetic test data and role/tenant-scoped accounts used; no unnecessary real data.
- [ ] Credentials come from secret managers, are narrowly scoped, short-lived, and omitted from logs/reports.
- [ ] Crawlers/contexts do not auto-expand to out-of-scope hosts or endpoints.
- [ ] Passive and active scans are separated; active scans have explicit authorization and dedicated profiles.
- [ ] API schemas are verified; side-effect operations are flagged and controlled.
- [ ] Rate limits, timeouts, request volumes, health thresholds, and stop conditions are configured.
- [ ] Scanners run on ephemeral/sandboxed runners without production secrets or deploy permissions.
- [ ] Reports record scanner/rule versions, scope, coverage, target revision, digest, and timestamps.
- [ ] Response evidence is redacted; reports have access controls and appropriate retention.
- [ ] Findings are verified, contextualized by severity/impact, assigned owners, and given SLAs.
- [ ] False positives/suppressions/exceptions have narrow scope, approvers, and expiries.
- [ ] Scanner failures, incomplete coverage, or unavailable targets are never treated as PASS.
- [ ] DAST gates apply to the exact release candidate; artifact/config changes trigger re-evaluation.
- [ ] Target monitoring during scans, halt workflows, and incident contacts are active.
- [ ] Negative tests verify scope, redirects, rate limits, secret redaction, and digest mismatches.
- [ ] Audits retain authorization, scan runs, runner identity, target, findings, gate decisions, and approvals.

If an item is unmet, record the missing target, environment, scan profile, permissions, or evidence, along with owner and prerequisites before using results as a release gate. Prioritize blocking out-of-scope scans, protecting test credentials, and preventing active scans from causing side effects on non-test data.

## Conclusion

DAST provides evidence of a running application's security behavior, yet holds value only when targets are authorized, scopes are explicit, and scan aggressiveness aligns with rules of engagement. Prefer ephemeral/staging environments, use synthetic test data and accounts, bound requests/rates, isolate scanners from deploy permissions, and protect credentials and reports. Results must bind to artifact digest, deployment revision, scanner profile, and coverage; findings must be verified and processed through gates with explicit owners and exceptions. When targets, permissions, and impact are controlled, DAST effectively complements SAST, SCA, and other checks in CI/CD pipelines.
