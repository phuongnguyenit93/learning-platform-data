# Dynamic Application Testing

## Context

Running applications can expose weaknesses that are hard to spot by reading source code or inspecting static configurations alone. A route may omit permission checks, inputs may traverse multiple processing layers, sessions may be mishandled, or an API gateway may enforce policies different from the backend application. Such behaviors can only be observed fully by sending requests to a live running application and analyzing responses.

Dynamic Application Security Testing (DAST) evaluates an application from the outside while it is running. Tools or testers send requests, monitor responses, and inspect how the system handles inputs, identities, sessions, permissions, data, and errors. DAST usually does not require source code access, allowing it to uncover issues in runtime behavior, deployment configurations, reverse proxies, API gateways, and integrated components.

In attack surface management, DAST verifies how entry points behave in practice: which endpoints are exposed, which functions require authentication, what data is accessible, which limits apply, and whether components create unintended attack paths. Findings must be linked to assets, environments, owners, and evidence for remediation, followed by retesting.

## Learning Outcomes

After this lesson, learners will be able to:

- Explain the purpose, scope, and limitations of DAST.
- Distinguish DAST from SAST, SCA, IAST, and penetration testing.
- Prepare safe testing environments, accounts, data, and scope.
- Configure tests for running websites, SPAs, and APIs.
- Evaluate authentication, authorization, sessions, inputs, outputs, and runtime configurations.
- Triage results, verify false positives, and plan remediation.
- Integrate DAST into release workflows and retest after changes.

## 1. What does DAST test?

DAST observes an application through interfaces accessible to clients. Depending on scope, the client may be a browser, API client, mobile app, or automated testing tool. DAST focuses on the live behavior of the running application, such as:

- Exposed routes, endpoints, methods, and functions.
- How the server authenticates identities and checks per-resource permissions.
- How the application handles inputs, encodes outputs, and returns errors.
- Session, cookie, token, logout, and timeout management.
- Uploads, downloads, exports, search, and business operations.
- CORS, security headers, TLS, caching, redirects, and proxy configurations.
- API schemas, versions, rate limits, and handling of invalid requests.
- Interactions with databases, storage, queues, webhooks, and external services.

A DAST scan can detect certain injection flaws, XSS, misconfigurations, information leakage, and unprotected entry points. However, tools do not inherently understand every business rule. Issues such as one user approving another user's workflow or an operation that is technically valid yet violates business policy generally require contextual manual scenarios.

## 2. DAST and other testing methods

Testing methods complement one another:

| Method | Timing and Inputs | Strengths | Common Limitations |
|---|---|---|---|
| SAST | Analyzes source code or bytecode without running the app | Finds risky data flows, API misuse, and code bugs | May lack deployment context or generate false positives |
| SCA | Analyzes dependencies and third-party components | Flags risky libraries, versions, and licenses | Does not prove a component is exploitable at runtime |
| DAST | Sends requests to the running application | Observes real behavior across app boundaries | Covers only explored routes and tested states |
| IAST | Collects telemetry from the running app via agents or instrumentation | Correlates requests with internal code locations | Requires agent integration and may not cover all environments |
| Penetration testing | Expert-led targeted testing | Evaluates attack paths, business logic, and flaw chains | Bounded by scope, time, and tester skill |

DAST does not replace SAST or SCA. A clean DAST result only indicates the tested scenarios and entry points revealed no issues under the scan configuration. It does not prove unexecuted code paths are bug-free.

## 3. Defining scope and authorization

Before running DAST, explicitly document:

1. Authorized applications, hostnames, IPs, APIs, versions, and environments.
2. In-scope routes, user roles, and business flows.
3. Timeframe, network sources, request rate limits, and concurrency.
4. Permitted scan type: passive, low-impact active, or controlled manual testing.
5. Disallowed actions, such as real payments, sending emails/SMS, deleting data, or changing production permissions.
6. Test accounts, synthetic data, reset procedures, and support contacts.
7. Stop conditions if service errors, high load, real data exposure, or critical findings occur.
8. Report storage, data redaction, and authorized access list.

Prefer staging or test environments matching production closely. If testing production is unavoidable, secure separate approval, strictly throttle requests, and use only non-mutating checks. Never run default active scans on unauthorized systems. Never let crawlers follow redirects or external links onto third-party hostnames or out-of-scope services.

## 4. Preparing test environments and data

DAST can generate high request volumes, alter sessions, or trigger business workflows. Prepare beforehand:

- Deployment and configuration matching the target version under review.
- Test accounts across roles, tenants, and privilege levels.
- Synthetic data that can be recreated or purged per procedure.
- Dedicated test inboxes, webhook receivers, and mock services if needed.
- Application, gateway, and monitoring logs to correlate requests.
- State recovery mechanisms and designated personnel authorized to halt scans.

Avoid using real customer accounts or personal data as fixtures unless necessary. Never use production admin accounts for automated scans when scoped roles suffice. Test credentials must be stored securely, time-bound, and revoked upon completion.

## 5. Mapping the application before scanning

A DAST scan tests only the routes and states it discovers or is fed. Before scanning, collect:

- Sitemaps, route lists, and primary website navigation.
- Approved OpenAPI/Swagger specs or API catalogs.
- Login, logout, password reset, and MFA flows.
- Roles, tenants, and role-specific features.
- Upload, download, search, export, and webhook features.
- SPA routes, background API calls, GraphQL, WebSocket, or gRPC gateways if present.
- In-scope auxiliary hostnames, CDNs, static storage, and service dependencies.

Build an expected route list tagged public, authenticated, role-specific, or admin-only. Reconcile scanner-discovered routes against the design list to find new endpoints, legacy routes, and ownerless entry points.

## 6. Crawling and route discovery

Crawling uncovers links and reachable requests from starting points. Combine automated crawling with manual walkthroughs of business flows. For SPAs, scanners may require real browsers or JavaScript execution support to observe routes and APIs invoked post-load.

Control crawling with:

- Allowed hostnames and contexts.
- Depth, URL count, duration, and concurrency caps.
- Exclusions for logout, delete, purchase, send, invite, and state-mutating routes.
- Rules blocking out-of-scope redirects.
- Query parameter and dynamic path filters to avoid infinite loops.
- Dedicated accounts and session states per role.

Never let a crawler blindly submit forms or execute every action without assessing impact. State-changing routes must be flagged and tested via dedicated test cases using synthetic data.

## 7. Testing authentication and sessions

For each authentication flow, verify:

- Bad logins, missing fields, and invalid formats are handled safely.
- Session IDs regenerate after login or privilege changes.
- Cookies carry appropriate flags such as Secure, HttpOnly, and SameSite.
- Sessions expire per defined idle and absolute timeouts.
- Logout invalidates sessions or tokens per design.
- Password resets and MFA recovery do not introduce weaker bypasses.
- Post-login redirects go only to permitted targets.
- Error messages do not excessively leak account status or internal details.

DAST may maintain multiple sessions to test different states. Never share a single admin session across concurrent scans, as state may collide or tokens invalidate. Record how the scanner acquires and refreshes sessions; if authentication fails, results on protected routes cannot be trusted.

## 8. Testing authorization and tenant boundaries

Authentication identifies who a principal is; authorization decides what they may do. DAST must exercise routes across different test roles and data:

- Regular users cannot access administrative functions.
- Users in tenant A cannot view or modify tenant B data.
- Non-owners cannot read, update, or delete objects they do not own.
- Read-only roles cannot perform state-changing operations.
- Disabled accounts or expired sessions lose access.
- Backend APIs enforce permission checks regardless of whether UI buttons are hidden.

Use two or more test accounts provisioned by the system owner with known synthetic objects. Never probe real IDs or attempt to access other customers' data. Record redacted requests and responses, role, tenant, test object, and expected outcome.

## 9. Testing input and output handling

DAST submits test inputs into entry fields such as query parameters, paths, JSON bodies, forms, headers, cookies, and uploads to verify the application validates, normalizes, and handles data safely.

Categories to examine:

- Injection into data queries, templates, commands, or expressions.
- Reflected, stored, or DOM-based XSS.
- Path traversal and out-of-bounds file access.
- SSRF in URL-fetching or server-to-server integrations.
- Deserialization or parsers handling untrusted data.
- Type validation, length limits, and JSON/XML structure checks.
- Context-aware output encoding and special character handling.
- Error messages leaking stack traces, paths, or configurations.

In automated scans, use safe tool payloads restricted to approved environments. Never use destructive payloads, read system files, execute OS commands, call real metadata services, or target out-of-scope endpoints. When proving an issue, prefer harmless reflection markers and synthetic data.

## 10. Testing APIs

APIs often expose far more routes and schemas than the UI. If an approved OpenAPI spec or schema exists, import it into the DAST tool to increase coverage. Verify:

- Routes, methods, and content types match the contract.
- Per-operation authentication and authorization.
- Data types, required fields, enums, quantity limits, and length limits.
- Object-level and function-level authorization.
- Responses contain only necessary fields without leaking secrets or internal data.
- Rate limits, quotas, pagination, and resource caps.
- Legacy versions, deprecated endpoints, and uncataloged routes.
- CORS, caching, error handling, and security headers.

For GraphQL, test schemas and resolver permissions in authorized environments; avoid crafting deeply nested or resource-heavy queries. For WebSockets, test authentication at handshake and authorization per message. For gRPC, use provided schemas and gateways while restricting state-mutating methods.

## 11. Testing uploads, downloads, and business flows

File handling and workflows can create major exposure points. In test environments, use benign, small files and synthetic data. Verify:

- File types, extensions, MIME types, and size limits.
- Filenames, storage paths, and post-upload access permissions.
- Read or delete permissions by owner and tenant.
- Download content and file-handling headers.
- Temporary files, previews, exports, and time-bound signed URLs.
- Approval, refund, email-change, and account recovery flows.
- Replay prevention and valid state-transition enforcement.

Never trigger real payments, real notifications, data deletion, or production business state changes. Provision stubs or sandboxes for external services and use test accounts. If a safe test environment cannot be provided, mark the feature for separately approved manual validation.

## 12. Testing runtime and transport configurations

DAST observes settings visible to browsers or API clients:

- TLS, certificates, HTTP-to-HTTPS redirects, and hostnames.
- Security headers such as Content-Security-Policy, HSTS, X-Content-Type-Options, and Referrer-Policy.
- Cookie flags, CORS, and caching policies.
- Server banners, debug headers, and verbose errors.
- Directory listings, default files, source maps, and API documentation.
- Open redirects to external hostnames and callbacks.
- Sensitive information in response headers or bodies.

Do not classify a missing header as severe without assessing functionality and the threat model. Document the observed setting, route, and impact. Certain headers apply only to specific application or content types.

## 13. Example DAST baseline execution

OWASP ZAP offers a baseline mode suited for crawling and passive scanning with lower impact than active scanning. The example below illustrates checking an approved staging application:

```bash
docker run --rm -t \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.invalid \
  -r zap-baseline-report.html \
  -J zap-baseline-report.json
```

Verify the image version and syntax against documentation for the organization-approved version. Confirm the hostname is in scope, reports are stored securely, and the scanner does not follow external redirects. Baseline scans primarily support crawling and passive checks; they do not replace active scans or business-logic testing.

Active scanning sends payloads that alter how applications process data and adds load. Enable it only in test or staging environments with synthetic data, under approved scan policies, rate limits, exclusion lists, and stop conditions. Never use this example as justification to active-scan arbitrary websites.

## 14. Managing coverage

A DAST report must show what was tested and what was missed. Track:

- Discovered routes versus inventory or API catalog routes.
- Public, authenticated, role-specific, and admin-only routes tested.
- Roles, tenants, and session states covered.
- Succeeded, blocked, errored, or untestable requests.
- Excluded routes and rationales.
- Features requiring manual steps or specialized data.
- Environment, build version, timestamps, and scanner config.

Never use raw request count as the sole proxy for coverage. A scan sending thousands of requests that only hit the homepage can miss critical APIs and workflows. Cross-check routes, roles, data, and states against the test plan.

## 15. Triaging and verifying findings

Every alert requires review before becoming a finding. Verify:

1. Was the request in scope and generated by the scanner in the right session?
2. Is the condition reproducible on the same version and environment?
3. Does the response genuinely prove impact or rely merely on a heuristic?
4. Did a gateway or intermediary control alter the result?
5. Was synthetic test data used and were state changes prevented?
6. Does a valid ticket or exception already exist?

Classify results as confirmed, likely, needs manual review, false positive, or not applicable. Preserve redacted requests/responses, route, timestamp, tool, rule ID, and reproduction steps. Never attach real cookies, tokens, passwords, or personal data to reports.

Technical severity must be evaluated alongside exposure, assets, data, exploitability, and attack paths. A stack trace leak differs in impact from accessing another tenant's records. Never assign priority solely from scanner labels.

## 16. Remediation and retesting

Once a finding is confirmed:

- Link the finding to the application, API, infrastructure, or vendor owner.
- Describe the root cause and plausible attack path.
- Choose code, policy, gateway, config, or permission fixes.
- Identify interim mitigations if immediate patching is infeasible.
- Define acceptance criteria, regression scope, and deadlines.
- Deploy via controlled change management.
- Re-run matching test cases and scans on the new build.
- Verify legitimate functionality remains intact and no new flaws arise.

Do not close a finding simply because the scanner stops alerting. Verify the exact original route, role, request, and preconditions; check similar routes or other instances sharing the root cause. If environmental changes prevent re-reproducing via scan, document limitations and rely on config or supplemental test evidence.

## 17. Integrating DAST into SDLC and CI/CD

Testing layers can be staged across phases:

- On pull requests: run unit/integration security tests and verify new routes.
- After deploying to ephemeral environments: run DAST baseline with synthetic data.
- Before release: run role-authenticated and API-schema-driven scans.
- Periodically on staging: review routes, configurations, and runtime dependencies.
- After major changes: re-verify affected entry points, trust boundaries, and workflows.
- Post-incident: test to confirm fixes and search for parallel access paths.

Pipelines must store scanner versions, configurations, scopes, and reports under access control. Define failure thresholds for critical findings, triage mechanisms, and time-bound exceptions. Never let automated scans disrupt production or cause unapproved data mutations.

## 18. Metrics and governance

Track metrics:

- Percentage of critical apps and APIs scanned with DAST per release cycle.
- Percentage of planned routes and roles covered.
- Confirmed findings by severity and weakness category.
- False positive rate and alerts requiring manual verification.
- Time from discovery to owner assignment and remediation.
- Percentage of findings re-verified after changes.
- Number of new or ownerless routes discovered.
- Scans aborted due to errors, load, or scope issues.
- Rate of overdue exceptions and recurring findings.

Evaluate trends by application, environment, and owner team. An application with few findings but low coverage is not necessarily safer than one with many findings uncovered by thorough scanning. Reports must convey both risk and coverage.

## 19. Common mistakes

**Running scans without defining scope.** Crawlers can follow redirects or links onto external systems. Lock hostnames, contexts, and limits before starting.

**Scanning only unauthenticated.** Many features and data appear only after authentication. Test across roles and tenants using test accounts.

**Believing a clean scan proves security.** Unexplored routes, unexecuted workflows, and business logic can still contain bugs.

**Enabling active scanning in production by default.** Repeated payloads and requests can cause load or mutate state. Use test environments and synthetic data.

**Ignoring scanner authentication failures.** If sessions expire, protected routes go untested. Monitor coverage and login status.

**Closing findings solely by tool labels.** Verify impact, preconditions, and evidence before classifying.

**Not retesting after fixes.** A gateway change might miss certain routes or instances. Repeat initial test cases and inspect adjacent areas.

## 20. DAST checklist

- [ ] Scope, environment, hostnames, and authorization are documented.
- [ ] Test accounts, roles, tenants, and synthetic data are ready.
- [ ] Critical routes, API schemas, and workflows are listed.
- [ ] Crawler has depth, concurrency, redirect, and route-exclusion limits.
- [ ] Passive and active scans are distinguished, with scan level approved.
- [ ] Authentication, sessions, authorization, and tenant boundaries are tested.
- [ ] Input/output handling, APIs, uploads/downloads, and runtime configs are checked appropriately.
- [ ] State-mutating operations use isolated sandboxes and dedicated test data.
- [ ] Reports include coverage, scanner version, config, and redacted evidence.
- [ ] Findings are triaged with owners, priorities, and remediation criteria.
- [ ] Retesting confirms fixes without breaking valid features.
- [ ] Results feed back into release gates and the attack surface inventory.

## 21. Applied exercise

An order management application includes an SPA website, REST API, admin page, invoice upload, and shipping-provider webhooks. The system owner provides staging with synthetic data and three test accounts: customer, support agent, and administrator. The API catalog lists 42 routes; the inventory lists only 35 routes. Baseline scanning discovers 48 routes, including duplicate versioned routes and one ownerless debug route.

Design a DAST plan:

1. Define scope, scan types, request limits, and stop conditions.
2. Build a route matrix segmented by public, authenticated, role-specific, and admin-only.
3. Choose test flows across the three roles, tenants, and sessions.
4. Specify how to test uploads, API authorization, webhooks, caching, and runtime errors using synthetic data.
5. Reconcile the 42 catalog routes, 35 inventory routes, and 48 scanner-discovered routes; categorize discrepancies needing verification.
6. Specify evidence and triage approach for the ownerless debug route.
7. Write acceptance and post-remediation retest criteria.
8. Propose coverage metrics and a workflow to integrate DAST into every release.

Deliverables must include a scope statement, route matrix, test cases, scan configuration, simulated finding list, owners, stop criteria, and a retest plan. Do not test against real systems outside the provided environment.

## Conclusion

DAST validates an application's security behavior while running, through requests and states reachable by actual clients. Define safe scope and environments, map routes, test across roles, evaluate inputs/outputs and runtime configurations, then triage evidence and verify post-remediation. When integrated into releases and tracked alongside coverage, DAST uncovers weaknesses at live application boundaries and keeps the attack surface aligned with design.
