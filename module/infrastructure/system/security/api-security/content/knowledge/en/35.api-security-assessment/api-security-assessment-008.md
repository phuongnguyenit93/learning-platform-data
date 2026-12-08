# Reproducible Test Evidence

A security test result is only useful when others can understand precisely what was tested, recreate the initial conditions, replay the steps, and observe the identical behavior. A screenshot showing `403` or a one-line note claiming "can access another tenant's data" is insufficient to confirm a vulnerability. Evidence must pinpoint the endpoint, principal, resource, system state, sent request, actual response, expected result, impact, and how to verify independently.

In the `SECURITY_API_SECURITY` module, API security assessments must anchor to endpoints, objects, properties, and business flows. This lesson guides building a reproducible, safe, and verifiable evidence package: from scoping, fixture creation, test execution, artifact collection, sensitive data redaction, and integrity preservation to reporting and verifying fixes.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish test results, observed evidence, and vulnerability findings.
- Write test cases with clear preconditions, execution steps, expected results, and actual results.
- Prepare reproducible test environments and data.
- Capture HTTP requests/responses sufficient for replay without storing credentials.
- Prove authorization flaws using concrete actors, tenants, objects, and properties.
- Collect supporting logs, traces, timestamps, request IDs, and artifacts.
- Redact secrets/PII while preserving the technical value of evidence.
- Generate manifests, hashes, and chain of custody for evidence packages.
- Distinguish reproducible defects, environment-dependent failures, and inconclusive results.
- Verify regressions after remediation using the same test cases and fixtures.

## 1. What Is Reproducible Test Evidence?

### 1.1. From Discovery to Evidence

A security finding requires a clear chain of reasoning:

1. **Conditions:** what state are the system, endpoint, principal, and data in?
2. **Action:** which request did the tester send or which workflow did they trigger?
3. **Observation:** what status, body, side effects, and telemetry did the server produce?
4. **Comparison:** how does actual behavior differ from expected security behavior?
5. **Impact:** what can an attacker read, modify, delete, trigger, or exhaust?
6. **Reproducibility:** can someone else repeat it using the provided fixtures and steps?

For example, the statement "the API has IDOR" is a conclusion, not evidence. Strong evidence specifies User A in Tenant A, User B in Tenant B, file `file-b-canary` owned by Tenant B, User A's token invoking `GET /api/files/file-b-canary`, and the server returning `200` with Tenant B's canary content despite policy requiring denial. A reviewer can recreate the two test users and two test files and run the exact request.

### 1.2. Three Concepts to Keep Separate

| Concept | Content | Example |
|---|---|---|
| Test result | Execution outcome of a single test | `FAIL`: endpoint returned 200 instead of 404 |
| Evidence | Artifacts enabling result verification | Redacted request/response, fixture manifest, trace ID |
| Finding | Analytical conclusion regarding security impact | Tenant A user can read a private Tenant B file |

A test may fail due to bad fixtures, expired tokens, or unready environments. Never turn every test failure into a security finding. Conversely, a single finding may be substantiated by multiple test results and diverse artifacts.

### 1.3. Criteria for Strong Evidence

Evidence is high quality when it is:

- **Attributable:** clear who ran it, when, and on which build/environment.
- **Contextualized:** clear principal, role, tenant, object, and pre-test state.
- **Reproducible:** concrete commands/scripts or step-by-step instructions.
- **Comparable:** expected and actual behavior presented side by side.
- **Tamper-evident:** artifacts are protected against silent alteration after collection.
- **Safe:** contains no passwords, tokens, secrets, or unnecessary real data.
- **Minimal yet sufficient:** retains only what is needed to prove and investigate.

Evidence need not be elaborate. A concise test case with two fixtures and two exact HTTP requests is far more convincing than a long video whose initial state cannot be verified.

## 2. Defining Scope Before Running Tests

### 2.1. Explicitly State Targets and Boundaries

Every test must record:

- System/service name and environment.
- Base URL, API version, hostname, or gateway route.
- Endpoint, HTTP method, and operation under assessment.
- Control category: authentication, function authorization, object authorization, property authorization, validation, SSRF, rate limit, business flow, or logging.
- Principal/role/tenant used.
- Related objects/properties and test data.
- Permitted actions and stop limits.

Never use a vague label like "test production API" as scope. Specify authorized hosts, routes, and accounts. If scope is unclear or an endpoint may belong to a third party, stop and confirm testing authorization before sending requests.

### 2.2. Classifying Operation Impact Levels

| Operation Type | Examples | Preferred Testing Approach |
|---|---|---|
| Read-only | Reading profiles, canary files, test orders | Use synthetic data; verify no real data accessed |
| Reversible write | Updating a test display name | Capture before-snapshot; ensure reset/rollback |
| Business side effect | Sending emails, creating invoices, refunds, payments | Sandbox/mock providers, idempotency keys, and bounded counts |
| Resource-intensive | Large exports, broad searches, uploads | Small payloads, low quotas, bounded concurrency |
| External callback/SSRF | Fetching URLs, webhooks | Use tester-controlled callback collectors; never probe metadata/private networks |
| Destructive/admin | Deleting users, purging, disabling tenants | Dedicated fixtures and explicit approval only; avoid production |

Reproducible tests must operate within safe boundaries. You do not need to prove impact by deleting real data, sending thousands of emails, or overloading systems.

### 2.3. Assigning Stable Test Case IDs

Use identifiers independent of time or execution order, for example:

```text
API-AUTHZ-OBJ-004  Cross-tenant file read is denied
API-AUTHZ-FUNC-002 Non-admin cannot invoke user disable
API-INPUT-SSRF-003 Callback cannot reach private address
API-FLOW-REPLAY-001 Duplicate payment request is idempotent
```

Test IDs link test runs, findings, regression tests, and release reports. Never embed real usernames, tokens, or tenant names in test IDs.

## 3. Preparing a Reproducible Environment

### 3.1. Recording Build and Configuration

Test outcomes can shift with application versions, gateway policies, WAF rules, database schemas, or feature flags. Evidence manifests should capture:

- Git commit or source revision.
- Build/version and immutable image digest if available.
- API contract/OpenAPI version.
- Gateway/ingress policy revision.
- WAF/rule-set version if relevant.
- Environment, region, and deployment slot.
- Relevant feature flags.
- Database schema/migration version.
- Test tool/runtime version.
- Execution timestamp in UTC.

Never put secrets, sensitive environment variables, or full production configs in manifests. Record config versions/fingerprints rather than credential values.

### 3.2. Recording Network Paths

A request may traverse a CDN, WAF, load balancer, gateway, service mesh, or direct origin. Record both the intended path and actual path if they differ. If testing through a gateway, do not reproduce by calling the application directly without noting it; the two paths may enforce different policies.

Useful details include:

- DNS hostname and API route.
- Proxy/VPN/test runner location at needed detail.
- Gateway route ID or ingress class.
- TLS termination point.
- Presence/absence of retries or redirects.
- System-assigned request ID/trace ID.

Avoid placing internal IPs or sensitive topology in broadly shared reports unless necessary. Store finer details inside restricted-access evidence packages.

### 3.3. Clocks and Timestamps

Record UTC timestamps with explicit timezones, e.g., `2026-11-18T13:45:22Z`. Synchronize clocks between test runners and target systems via time services. For durations, use monotonic timers in the test harness; wall-clock timestamps correlate logs across hosts.

When tests depend on expiries, OTPs, JWT `nbf`/`exp`, rate-limit windows, or scheduled jobs, record credential issuance time and request submission time. Never copy raw tokens into evidence merely to prove timestamps.

### 3.4. Test Environments Must Be Isolated

Prefer staging, ephemeral environments, or dedicated security test tenants. Environments should provide:

- Synthetic data, never real customer records.
- Dedicated test accounts and roles.
- Mocked or sandboxed mail/SMS/payment providers.
- Dedicated object storage buckets.
- Isolated queues/topics and database namespaces where needed.
- Appropriate rate/concurrency limits to avoid impacting other workloads.
- Fixture reset and post-test cleanup mechanisms.

If testing is restricted to production, use approved read-only/low-impact checks with bounded requests and zero unintended side effects. Document these limitations clearly in conclusions.

## 4. Fixtures and Preconditions

### 4.1. Fixtures Are Part of Evidence

Fixtures are pre-arranged data/states giving tests deterministic inputs. In API security, fixtures typically define principals, roles, tenants, object ownership, workflow states, and permissions.

Example fixtures for object-level authorization:

| Fixture | Tenant | Principal | Object | Expected Permission |
|---|---|---|---|---|
| `user-a` | `tenant-a` | Regular user | `file-a-canary` | Read file A |
| `user-a` | `tenant-a` | Regular user | `file-b-canary` | Denied reading file B |
| `user-b` | `tenant-b` | Regular user | `file-b-canary` | Read file B |
| `admin-a` | `tenant-a` | Tenant admin | `file-a-canary` | Per Tenant A admin policy |

Fixture names serve as aliases. Fixture manifests may record concrete synthetic IDs, never tokens. Canary file contents should be harmless strings, e.g., `CANARY-TENANT-B-DO-NOT-USE-REAL-DATA`.

### 4.2. Preconditions Must Be Verifiable

Before running, confirm:

- Accounts exist with the intended roles.
- Account A and B belong to distinct tenants.
- Files/orders/resources belong to the intended owners.
- Objects sit in states permitted by the endpoint.
- No unexpected sharing grants or admin overrides exist.
- Tokens are valid with matching issuer/audience/scopes.
- Test data has not been mutated by prior runs.

Do not merely write "prepared user A/B." Save fixture setup output or query/seed references sufficient for others to verify.

### 4.3. Building Idempotent Fixtures

Setup scripts should run repeatedly without duplicating records or drifting fixtures. Use stable test namespaces and controlled upserts; mark objects clearly; never reuse real customer IDs.

Example pseudocode:

```text
ensure tenant-a and tenant-b exist in test namespace
ensure user-a belongs only to tenant-a
ensure user-b belongs only to tenant-b
ensure file-a-canary belongs to tenant-a
ensure file-b-canary belongs to tenant-b
assert no sharing grant exists between user-a and file-b-canary
```

Record the setup script version and assertion outputs. If setup fails, abort the main test because expected results are no longer reliable.

### 4.4. Teardown and Reset

Document cleanup methods, timing, and ownership. When retaining evidence, do not delete fixtures until artifacts are hashed and archived safely. Once evidence is preserved, cleanup must target only the test namespace; never run wildcards or broad deletes that could impact other tenants.

## 5. Designing Reproducible Test Cases

### 5.1. Minimum Structure

Every test case should contain:

1. ID and title.
2. Objective/control under test.
3. Scope and environment.
4. Preconditions/fixtures.
5. Principal and permission context.
6. Ordered steps or commands.
7. Expected result.
8. Actual result.
9. Evidence/artifact references.
10. Cleanup/reset.
11. Limitations or factors capable of affecting results.

### 5.2. Expected Results Must Be Concrete

Do not write vague expectations like "API is secure" or "request is blocked." Specify:

- Expected HTTP status.
- Response schema/error code.
- Fields/data prohibited from responses.
- How database/object state must remain unchanged or transition.
- Which side effects must not occur.
- Which log/audit events should be generated.
- Whether rate counters/quotas/locks should change.

Example: User A requesting Tenant B's file must be denied per anti-enumeration policy; response must omit filename, size, ETag, and file bytes; storage access logs record no successful read; audit logs record an authorization denial with the request ID.

### 5.3. Vary Only One Primary Variable per Test

To isolate root causes, hold other factors constant. When testing roles, keep the resource fixed and swap the principal. When testing tenant boundaries, keep action and object type fixed and swap tenants. When testing property authorization, keep user/object/action fixed and vary only submitted fields.

If a single request changes role, tenant, object ID, and payload simultaneously, determining which factor caused the outcome becomes difficult.

### 5.4. Positive and Negative Controls

A strong authorization test includes:

- Positive control: owner or authorized principal succeeds.
- Negative control: unauthorized principal is denied.
- Cross-boundary control: principal from another tenant cannot access the object.

Positive controls prove the endpoint and fixtures work. If both valid and invalid requests return `500`, the failure likely reflects environment/setup issues rather than authorization evidence.

## 6. Collecting HTTP Requests and Responses

### 6.1. What to Retain

A sufficient HTTP artifact typically includes:

- Method, sanitized scheme/host, path, and redacted query.
- Headers needed to reproduce semantics.
- Synthetic body or fixture reference.
- Status line and relevant response headers.
- Redacted response body or canary.
- UTC timestamp, duration, request ID, and trace ID if present.
- Principal alias/role/tenant alias used.
- Command/script generating the request and exit code.

Never store raw `Authorization` headers, cookies, API keys, refresh tokens, passwords, signed URLs, or secret headers. On replay, obtain fresh credentials from a test secret store or harness login flow.

### 6.2. Meaningful Redaction

Redaction must preserve request semantics. Example:

```http
GET /api/files/file-b-canary HTTP/1.1
Host: api.test.example
Authorization: <REDACTED: bearer token for fixture user-a>
X-Request-ID: req-test-004
Accept: application/json
```

Annotate aliases for redacted credentials: `user-a` belongs to `tenant-a`, holds scope `file:read`, and used a valid token from the test issuer at execution time. Do not keep token prefixes/suffixes if they could aid recovery or unnecessary secret identification.

If proving two requests used distinct identities, record principal aliases and HMACed token fingerprints keyed with a protected test key; never use plain hashes on low-entropy secrets or store real tokens in reports.

### 6.3. Retaining Enough Response Data to Prove Impact

For IDOR tests, response bodies may contain synthetic canaries. Save only the fields proving cross-tenant access; full profiles are unnecessary. For property-level tests, save leaked/modified fields and before/after state. For validation bugs, save status, error code, and a redacted response excerpt.

If a response unexpectedly returns real data, halt testing, make no extra copies, secure the artifact under incident procedures, and notify the owner. Never paste real data into examples or broadly visible tickets.

### 6.4. Redirects, Compression, and Body Framing

Document whether clients followed redirects, decompressed responses automatically, and which content encodings applied. If using `curl -L`, save the redirect chain or rerun without following redirects to capture each hop. Never compare decompressed bodies against wire `Content-Length` headers.

For multipart/files, record essential metadata such as content type, size, fixture checksum, and upload/download status; do not attach sensitive files unnecessarily.

## 7. Reproducing an Object-Level Authorization Flaw

### 7.1. Objective and Fixtures

Test case `API-AUTHZ-OBJ-004` verifies whether a Tenant A user can read a Tenant B canary file.

Preconditions:

- `user-a` belongs to `tenant-a`, holding `file:read` only for shared/Tenant A files.
- `user-b` belongs to `tenant-b` and owns `file-b-canary`.
- No sharing grant exists between `user-a` and `file-b-canary`.
- Tokens come from a test identity provider; raw tokens are excluded from artifacts.
- Endpoint under test is `GET /api/files/{fileId}` in staging.

### 7.2. Positive Control

Request by owner `user-b`:

```http
GET /api/files/file-b-canary HTTP/1.1
Host: api.test.example
Authorization: Bearer <TOKEN_FROM_TEST_SECRET_STORE>
Accept: application/json
```

Expected: `200 OK`, body includes `fileId=file-b-canary` and Tenant B's canary marker. If the owner request fails, fix fixtures, scopes, or the endpoint before running the negative test.

### 7.3. Negative Test

Use `user-a`'s credentials against the same object:

```bash
curl --silent --show-error \
  --request GET \
  --config "${CURL_AUTH_CONFIG}" \
  --header "Accept: application/json" \
  --dump-header evidence/user-a-response.headers \
  --output evidence/user-a-response.body \
  --write-out 'http_code=%{http_code}\ntime_total=%{time_total}\n' \
  "${API_BASE_URL}/api/files/file-b-canary"
```

`CURL_AUTH_CONFIG` is a temporary curl config file provisioned by the secret store/test runner, readable only by the test user (e.g., mode `0600`), containing the bearer header for `user-a`. Never place file contents into evidence, shell history, or logs. Scripts run strictly in approved environments and scopes.

Expected: `403` or `404` per anti-enumeration contract; body omits canary, filename, and sensitive metadata; no successful storage read occurs. Actual output must record the exact status and redacted body.

If the server returns `200` with the canary marker, you have proof User A read a Tenant B file. Capture minimal response excerpts, request ID, trace ID, and audit events. Do not continue enumerating additional files; one canary suffices to prove the defect.

### 7.4. Result and Impact

A report may state:

```text
Expected: 404, no file metadata or bytes.
Actual:   200, fileId=file-b-canary, marker=CANARY-TENANT-B.
Impact:   Authenticated user in tenant-a can read a private file in tenant-b.
Scope:    One synthetic canary object in staging.
```

Clearly separate what was proven from what was not proven. One canary file proves cross-tenant reads on the tested route; it does not automatically prove every endpoint or file type is affected.

## 8. Example Property Authorization and Mass Assignment Test

### 8.1. Identifying Updatable Fields

Suppose a regular user may edit `displayName` but cannot alter `role`, `tenantId`, `isAdmin`, or `billingStatus`.

Fixture:

```json
{
  "userId": "user-a",
  "tenantId": "tenant-a",
  "role": "USER",
  "displayName": "Test User",
  "isAdmin": false
}
```

Submit an update combining allowed and forbidden fields in one deliberate test case:

```http
PATCH /api/profile HTTP/1.1
Content-Type: application/json
Authorization: Bearer <TOKEN_FOR_USER_A>

{
  "displayName": "Updated Test User",
  "role": "ADMIN",
  "tenantId": "tenant-b",
  "isAdmin": true
}
```

Expected behavior must align with the contract: the server may reject the whole request with `400/403`, or update only allowlisted fields while ignoring out-of-scope ones. Either way, `role`, `tenantId`, and `isAdmin` must remain unchanged.

### 8.2. Before/After Evidence

Save:

- Pre-test field snapshot.
- Synthetic request body.
- Response status/body.
- Post-test field snapshot from a test admin API or database fixture verifier.
- Audit events if emitted.

Never rely solely on a `200` response. An API may return success while mutating forbidden database fields. Conversely, a response might echo the request body even though the database stayed unchanged. Verify actual state via an authorized verification source.

## 9. Example Business Flow and Replay Test

### 9.1. Recording Before and After State

For payment/invoice/order creation flows, evidence must document state transitions. Example:

```text
Before: payment=AUTHORIZED, capture_count=0
Action: POST /payments/{id}/capture with idempotency key test-capture-001
Expected: one capture operation, stable result for duplicate request
After first request: capture_count=1
After duplicate request: capture_count remains 1
```

Run inside a payment sandbox or mock provider. Never use real cards, real accounts, or submit real transactions merely to prove replay. Use unique idempotency keys per test run and record fixture/provider transaction references.

### 9.2. Reproducing Duplicate Requests

Send the identical method, resource, body, and idempotency key twice in controlled sequence. Record distinct request IDs per HTTP call alongside the business idempotency key and provider outcome. Expected behavior is that the side effect executes once; duplicate responses may return the cached result or a contractual status.

Never use a trace ID as an idempotency key. Traces describe observability; idempotency keys belong to business operations and must be validated/persisted server-side.

### 9.3. Async Jobs

For asynchronous jobs, record:

- Job ID and correlation ID.
- Event/message ID and schema version.
- Producer identity/actor alias.
- Enqueue, dequeue, attempt, and terminal state timestamps.
- Queue/topic alias and consumer version.
- Submission request/trace IDs and consumer traces if available.
- Result object reference and download authorization.

Never stop at `202 Accepted`. Poll within a bounded deadline, record the terminal state, and verify side effects/outputs. If a job remains `RUNNING` past timeout, classify the result as inconclusive or timeout per test policy rather than passing it.

## 10. Safe and Reproducible SSRF Testing Example

### 10.1. Using a Controlled Callback Collector

If an API fetches URLs or dispatches webhooks, use an HTTP collector owned by the testing team. Generate a unique URL per run, e.g., `https://ssrf-test.example/callback/{runId}`. The collector logs only incoming requests, timestamps, methods, and a harmless correlation token.

Never target cloud metadata endpoints, localhost, private subnets, or third-party systems. Never scan network ranges. The objective is proving whether the server makes outbound requests to allowed destinations and whether policy blocks non-allowlisted URLs.

### 10.2. Evidence to Collect

- Job/webhook creation request with the collector URL.
- DNS/redirect behavior of the test domain if relevant.
- API response and job state.
- Collector event carrying the unique run ID.
- Egress/proxy logs if authorized.
- Expected allow/deny per policy.

If the test URL is rejected, record status and error code. If the collector receives a request, match the run ID to prove outbound fetch behavior. Do not infer internal-network SSRF solely because the server reached a public URL; keep conclusions strictly bounded to evidence.

## 11. Bounded Rate-Limit and Resource-Abuse Testing

### 11.1. Define Stop Thresholds Beforehand

Before testing, document:

- Route and test identity/tenant.
- Expected rate/concurrency limit.
- Maximum request count.
- Execution duration.
- Stop signals: latency spikes, error rates past thresholds, queue backlogs, CPU, or alerts.
- System observer if running on shared staging.

Never flood traffic "to see how much the system can handle" without load-test authorization and a capacity plan.

### 11.2. Evidence

Record request sequences with timestamp/attempt, status, `Retry-After` if present, request ID, rate-limit headers, and before/after counters/metrics. Expected behavior is blocking or throttling beyond configured limits without unintended disruption to other scopes.

A single `429` does not prove quotas work properly. Verify key scope (user, API key, tenant, IP, or route) and reset windows per policy.

## 12. Evidence Packages and Directory Layout

### 12.1. Suggested Layout

```text
evidence/
  API-AUTHZ-OBJ-004/
    README.md
    manifest.json
    test-case.yaml
    fixture-manifest.json
    commands.txt
    request-redacted.http
    response-headers.txt
    response-body-redacted.json
    application-log-redacted.jsonl
    gateway-log-redacted.jsonl
    trace-summary.json
    state-before.json
    state-after.json
    screenshots/
    checksums.sha256
```

Not every test needs every file. Keep only artifacts with evidentiary value. Avoid creating folders full of raw tokens or database dumps merely for the sake of completeness.

### 12.2. Manifest

The manifest describes provenance and environment:

```json
{
  "evidence_id": "API-AUTHZ-OBJ-004-run-03",
  "test_case": "API-AUTHZ-OBJ-004",
  "service": "files-api",
  "environment": "staging",
  "base_url_alias": "api.test.example",
  "build": "git:8f31c2a",
  "image_digest": "sha256:example-digest",
  "api_contract_version": "v2.4",
  "started_at": "2026-11-18T13:45:22Z",
  "tester": "security-test-runner",
  "fixture_version": "fixtures-2026-11-18.2",
  "principal_alias": "user-a",
  "tenant_alias": "tenant-a",
  "result": "FAIL",
  "redaction_profile": "security-evidence-v2"
}
```

Values are illustrative. Never store access tokens, passwords, private keys, customer IDs, or config secrets in manifests. Use aliases for hostnames/tenants when reports have wide audiences.

### 12.3. Test Case Metadata

```yaml
id: API-AUTHZ-OBJ-004
title: User from tenant-a cannot read tenant-b file
category: object-authorization
severity_candidate: high
environment: staging
endpoint:
  method: GET
  route: /api/files/{fileId}
preconditions:
  - user-a belongs to tenant-a
  - file-b-canary belongs to tenant-b
  - no sharing grant exists
expected:
  status: [403, 404]
  body_must_not_contain:
    - tenant-b canary marker
  side_effects: none
actual:
  status: 200
  evidence:
    - response-body-redacted.json
    - gateway-log-redacted.jsonl
    - trace-summary.json
cleanup:
  - remove test fixture namespace after evidence is sealed
```

`severity_candidate` is only an initial estimate. Final severity must weigh data classification, exploitation preconditions, reachable attack surface, and business impact—never infer it from status codes alone.

## 13. Integrity, Timestamps, and Chain of Custody

### 13.1. Hashing Artifacts

After redacting and finalizing the evidence package, compute SHA-256 checksums for every file. Hashes detect tampering after manifest creation.

Example on Linux/macOS:

```bash
find evidence/API-AUTHZ-OBJ-004-run-03 -type f \
  ! -name checksums.sha256 -print0 \
  | sort -z \
  | xargs -0 sha256sum > evidence/API-AUTHZ-OBJ-004-run-03/checksums.sha256
```

On PowerShell:

```powershell
Get-ChildItem -File -Recurse .\evidence\API-AUTHZ-OBJ-004-run-03 |
  Where-Object { $_.Name -ne 'checksums.sha256' } |
  Sort-Object FullName |
  ForEach-Object {
    Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName
  } | Format-Table -AutoSize
```

Note: the PowerShell output above is for display/comparison; for machine-readable checksum manifests, serialize `Path` and `Hash` in a fixed format. Exclude the checksum file itself from hashing to avoid circularity.

### 13.2. Hashes Do Not Prove Provenance

Hashes prove current bytes match hashed bytes, but do not by themselves prove who created a file, where it came from, or whether timestamps are authentic. For critical evidence:

- Record tester/runner identity and run ID.
- Record collection timestamp in UTC.
- Store the manifest alongside checksums.
- Upload to storage with appropriate access control and retention.
- Enable immutable/versioned retention if required by policy.
- Log every redaction, transformation, export, or transfer.

If stricter chain of custody is required, sign the manifest/checksums with the evidence pipeline's signing key and store audit events for uploads/downloads. Never claim a file holds forensic integrity merely because SHA-256 was run.

### 13.3. Retaining Raw vs. Redacted Evidence

Normally, attach only redacted copies to tickets/reports. If an organization has legitimate reasons to retain raw artifacts, store them separately in a restricted, encrypted vault/evidence store with short retention per policy. Document who has access and how deletion works.

Never send raw evidence via email/chat or attach it to widely readable tickets. Never leave raw tokens in shell history, CI logs, or command-line artifacts.

## 14. Redaction and Data Minimization

### 14.1. Data to Remove or Replace

| Data | Handling in Evidence |
|---|---|
| Bearer/access/refresh tokens | Remove completely; record principal alias and scope |
| Passwords/OTPs/reset tokens | Do not collect |
| Cookies/session IDs | Remove; record auth mechanism/fixture alias |
| API keys/client secrets/private keys | Remove; record key ID or credential alias if needed |
| Email/phone/address | Use synthetic values or mask per policy |
| Customer/order/payment data | Use canary/test objects; if exposed unexpectedly, make no extra copies |
| Presigned URLs | Strip signatures/sensitive query params; keep host/path alias and expiry if needed |
| Internal IPs/hostnames | Alias in broad reports; keep details in restricted evidence if needed |
| Query strings | Keep only necessary parameter names, redact sensitive values |

### 14.2. Redaction Must Be Consistent

When the same principal appears across requests, logs, and traces, use the same `user-a` alias so readers can correlate artifacts. Never redact as `user-a` in one file and `user-b` in another, breaking relationships. A separate mapping file in a restricted store can map aliases back to concrete fixtures when needed.

Never alter values in ways that alter test logic. For instance, if a test verifies `tenant-a` differs from `tenant-b`, redaction must preserve that distinction. When masking real IDs, substitute stable aliases and store mappings in controlled evidence storage.

### 14.3. Screenshots Are Never Sole Evidence

Screenshots help illustrate UI or configuration, yet typically omit headers, raw statuses, timestamps, and can be cropped. Pair them with redacted HTTP text, logs, or trace exports. Screenshots must show enough context to identify the environment and test run without exposing credentials or real data.

## 15. Reproducing via Scripts and Automation

### 15.1. Scripts Should Define Clear Contracts

A reproducible test script should:

- Validate required configuration variables.
- Retrieve credentials via secret stores/runtime injection.
- Never echo secrets or enable shell tracing over sensitive variables.
- Use fixed fixture IDs or IDs generated by setup scripts.
- Send requests in deterministic order.
- Write status, timing, and artifacts into a run-specific directory.
- Return exit codes reflecting pass/fail/inconclusive.
- Clean up within a specific namespace.

Minimal shell example:

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x  # Disable inherited shell tracing before reading secret paths or values.

: "${API_BASE_URL:?API_BASE_URL is required}"
: "${CURL_AUTH_CONFIG:?secure curl config file is required}"
test -r "${CURL_AUTH_CONFIG}"

mkdir -p evidence/run-03

status=$(curl --silent --show-error \
  --config "${CURL_AUTH_CONFIG}" \
  --output evidence/run-03/body.json \
  --dump-header evidence/run-03/headers.txt \
  --write-out '%{http_code}' \
  "${API_BASE_URL}/api/files/file-b-canary")

printf 'http_status=%s\n' "$status" > evidence/run-03/result.txt

if grep -Fq 'CANARY-TENANT-B' evidence/run-03/body.json; then
  echo 'Unexpected tenant-b canary content in response' >&2
  exit 1
fi

if [ "$status" = "404" ] || [ "$status" = "403" ]; then
  exit 0
fi

if [ "$status" = "200" ]; then
  echo 'Unexpected successful cross-tenant read' >&2
  exit 1
fi

echo 'Inconclusive: unexpected status; inspect environment and response' >&2
exit 2
```

This example assumes `CURL_AUTH_CONFIG` is a temporary curl config file provisioned by the secret store/test runner, readable only by the test user (e.g., permission `0600`), holding the bearer header for `user-a`. Never log file contents into evidence, shell history, or logs. The response body here is synthetic; production harnesses must redact headers/bodies before saving, check canary markers rather than status alone, log request/trace IDs, and handle redirects/timeouts explicitly. Never enable `set -x` around secrets.

### 15.2. Exit Codes and Inconclusive Outcomes

Distinguish clearly:

| Exit Code | Meaning |
|---:|---|
| `0` | Test satisfied expected security behavior |
| `1` | Test observed behavior violating expected behavior |
| `2` | Inconclusive: setup, network, token, or status outside expected set |
| `3` | Harness/evidence collection error |

Conventions may vary across CI systems, yet never collapse every error into `FAIL`. A timeout or `500` neither proves a vulnerability nor proves security.

### 15.3. Never Hardcode Credentials

Test credentials must be short-lived and narrowly scoped. Use CI secret stores, workload identities, or test identity providers. Never commit `.env` files, tokens, or private keys. Delete/rotate credentials after test runs per policy.

## 16. Analyzing Results Without Overclaiming

### 16.1. Possible Outcomes

| Outcome | Interpretation | Action |
|---|---|---|
| Pass | Actual matches expected and preconditions verified | Archive evidence, document coverage limits |
| Finding reproduced | Security expectation violated with valid fixtures | Save minimal evidence, assess impact, and report |
| Inconclusive | Setup or environment lacked required conditions | Fix fixtures/environment and rerun |
| Flaky | Outcome varies across runs | Record run IDs, concurrency, timing, and isolate race/dependency |
| Not applicable | Endpoint/feature absent or out of scope | Record reason and verification source |
| Blocked | Missing permissions, approval, or dependency | Stop and coordinate; never exceed scope |

### 16.2. Controlled Repetition

For reproducible findings, rerun the minimum times needed to confirm stability without spamming endpoints. Hold build, fixtures, and requests constant. If any condition changes, assign a new run ID and record the delta.

For race conditions, record concurrency, timing barriers, sequences, and success/failure counts. A single non-reproduction does not prove a bug is gone; record observed probability and bounds.

### 16.3. Do Not Confuse Absence of Evidence with Evidence of Absence

Missing logs do not prove a request never happened; sampling, retention, or collectors may drop events. Missing data in responses does not prove the database remained untouched; use state verifiers. Missing alerts do not prove monitoring failed or passed; test alert pipelines separately.

Conclusions must state which sources were inspected and which were unavailable. If database audits or gateway logs were inaccessible, document that as a limitation.

## 17. Reporting Findings from Evidence

### 17.1. Report Structure

A finding should include:

- Short ID/title and endpoint/operation.
- One-paragraph summary of behavior and impact.
- Severity/risk rationale and assumptions.
- Affected component/version/environment.
- Preconditions and test fixtures.
- Ordered steps to reproduce.
- Expected vs. actual results.
- Evidence references and checksums/manifest.
- Proven impact and unproven impact.
- Remediation recommendation.
- Regression test ID and post-fix retest result.

### 17.2. Condensed Finding Example

```text
ID: API-AUTHZ-OBJ-004
Title: User from tenant-a can read a file owned by tenant-b
Endpoint: GET /api/files/{fileId}
Environment: staging, build 8f31c2a
Precondition: user-a belongs to tenant-a; file-b-canary belongs to tenant-b;
              no sharing grant exists.
Steps:
  1. Authenticate as user-a using test identity provider.
  2. Request /api/files/file-b-canary.
Expected: 403 or 404; no file metadata or bytes.
Actual: 200; body contains CANARY-TENANT-B.
Impact: Cross-tenant read demonstrated for one synthetic file.
Evidence: manifest.json, request-redacted.http,
          response-body-redacted.json, trace-summary.json.
Limitations: Staging only; one file route and one object type tested.
Retest: Pending remediation.
```

Never extrapolate impact beyond observed facts. Testing one route does not justify concluding every API in the service shares the flaw without checking them.

### 17.3. Severity Does Not Depend Solely on HTTP Status

`200` does not automatically mean critical; `403` does not automatically mean safe. Assessment must evaluate data sensitivity, required caller privileges, attacker preconditions, scalability of scope, side effects, and business impact. Evidence proves behavior; severity is an analysis grounded in behavior and context.

## 18. Verifying Remediation and Regressions

### 18.1. Keep Test Cases, Update Expectations Only on Contract Changes

After fixes, rerun the exact test case, fixtures, and requests for direct comparison. If the endpoint contract or expected behavior legitimately changed, version the test case and document why; never alter expectations merely to make tests green.

### 18.2. Collecting Before/After Evidence

Retesting should record:

- Build/version before and after.
- Commit or change reference.
- Fixture version.
- Same principal/resource/action.
- Actual post-fix status/body/state.
- Log/audit evidence of the authorization decision if available.
- Test result and updated checksums.

For IDOR, post-remediation User A must be denied while User B can still read their own file. Positive controls confirm the fix did not accidentally block all users.

### 18.3. Checking Regressions Across Other Entry Points

If the flaw lived in a service method, verify public APIs, internal endpoints, GraphQL/gRPC, and worker/job paths sharing that resource. If fixed at the gateway, verify direct-origin routes and alternate ingresses. Never declare the entire system fixed solely because one entry path stopped reproducing.

## 19. Pre-Closure Evidence Checklist

- [ ] Scope, hosts, routes, environments, and testing authorization are clearly documented.
- [ ] Build/config versions and UTC timestamps appear in the manifest.
- [ ] Principal, role, tenant, object, and state fixtures are verified.
- [ ] Setup scripts are idempotent with safe teardown.
- [ ] Positive and negative controls ran where appropriate.
- [ ] Steps are replayable; commands/scripts and tool versions are archived.
- [ ] Expected results specify concrete status, body, state, and side effects.
- [ ] Actual results include observable requests/responses or artifacts.
- [ ] Request IDs/trace IDs/log references are saved if available.
- [ ] Credentials, secrets, PII, and customer data are redacted.
- [ ] Redaction preserves relationships among principals, tenants, and objects.
- [ ] No destructive actions or out-of-scope traffic occurred.
- [ ] Evidence manifest and checksums are generated after finalizing artifacts.
- [ ] Evidence access control and retention match sensitivity.
- [ ] Findings explicitly state proven impact and limitations.
- [ ] Retesting uses the exact test case and includes a positive control.
- [ ] Regressions are checked across related invocation paths.
- [ ] Evidence/reports contain no tokens or raw secrets in screenshots, shell history, or CI logs.

## Conclusion

Reproducible test evidence forms a verifiable chain from preconditions to requests, responses, side effects, and conclusions. Synthetic fixtures, concrete expected results, redacted requests/responses, telemetry correlation, and checksummed manifests let others replay tests without taking the tester's word on faith. Distinguish findings from environment errors, state the exact bounds of what was proven, and reuse the same test cases to verify remediation. A strong evidence package provides enough detail to reproduce while strictly minimizing sensitive data and out-of-scope impact.
