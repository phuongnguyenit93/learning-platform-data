# Testing APIs Using API Keys or Custom Credentials

## Lesson Objectives

Not every API logs in with HTML forms, session cookies, or OAuth. Many internal services, partner APIs, and machine-to-machine systems use an **API key** in an HTTP header, custom key conventions, **HMAC** signatures, **mTLS** certificates, or a combination of conditions. During **DAST (Dynamic Application Security Testing)**, if a scanner fails to attach the right credentials to every request, its report may cover only 401/403 responses and error pages while core functionality behind them remains untested.

This lesson belongs to the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module. It focuses on preparing test identities, verifying authentication and authorization against running APIs, configuring request flows for **OWASP ZAP**, interpreting and verifying findings, handling false positives, and integrating checks into CI/CD. **Semgrep** and **CodeQL** are used alongside to analyze how the application reads, stores, and validates credentials in source code.

After this lesson, you will be able to:

- Distinguish **authentication**, **authorization**, and session/credential management.
- Recognize common API key transport patterns and risks of placing keys in query strings, logs, or redirects.
- Design a test matrix covering valid, missing, invalid, expired, revoked, and cross-principal keys.
- Ensure ZAP sends the right credentials to the right target without leaking keys to out-of-scope endpoints.
- Understand why HMAC, mTLS, or custom request signing require different testing strategies than setting a static header.
- Analyze HTTP responses, verify DAST findings, and separate authentication errors from authorization flaws.
- Organize test data, secret stores, monitoring, and safe CI/CD quality gates.

## 1. What Is an API Key and How Does It Differ from a Login Session?

An **API key** is a secret value or identifier presented by a client so the server recognizes the caller and applies the corresponding policy. Depending on design, a key may represent an **application**, **service account**, **partner**, **tenant**, or **user**. An API key does not inherently carry an end-user identity; the server must explicitly map keys to principals and privileges.

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Authentication** | Who or which system is calling? | Key K-A maps to service account partner-a |
| **Authorization** | Which resources may that principal act upon? | partner-a can read only orders belonging to tenant A |
| **Credential lifecycle** | How are keys issued, stored, rotated, expired, and revoked? | New key replaces old key after a transition window |
| **Session / request context** | How do subsequent requests prove identity? | Each request carries the key or signature; sometimes combined with a session token |
| **Transport security** | Over what channel are secrets transmitted? | HTTPS, plus client certificates when using mTLS |
| **Audit identity** | Who performed the action in logs? | Principal ID, truncated key ID, request ID; never log the secret |

An API key sent on every request is typically a **bearer credential**: anyone possessing the key value and able to transmit it as expected can exercise the key's permissions. Therefore, an unguessable string alone is insufficient if the key leaks, lacks privilege boundaries, or cannot be revoked.

### Successful authentication does not guarantee proper authorization

Suppose partner A and partner B both hold valid API keys. Both may call `GET /api/orders/{id}`, but each must read only its own tenant's orders. A request from A with a **valid key** must still be rejected when requesting B's order. If the server checks only that the key is valid without checking object permissions, that is an **object-level authorization** flaw.

When planning DAST, separate **“can it enter the API?”** from **“once inside, can it access unauthorized resources?”**.

## 2. Authentication Mechanisms to Identify

### 2.1. API keys in headers

Applications may define a custom header:

~~~http
GET /api/v1/catalog HTTP/1.1
Host: staging-api.example.test
X-API-Key: REDACTED_TEST_KEY
Accept: application/json
~~~

Or some systems use `Authorization` with a provider-defined scheme:

~~~http
GET /api/v1/catalog HTTP/1.1
Host: staging-api.example.test
Authorization: ApiKey REDACTED_TEST_KEY
Accept: application/json
~~~

These are **two illustrative conventions**, not universal syntax. Consult the API documentation and actual code/gateway configuration to confirm exact header names, schemes, whitespace formatting, prefixes, and server validation logic.

**Never assume** every API interprets `X-API-Key`, `Bearer`, or `ApiKey` identically. One system validates keys at a proxy, another inside application code; some also enforce IP bindings, tenant headers, or additional signatures.

### 2.2. API keys in query strings or bodies

Some legacy APIs accept keys via URL query parameters or form bodies. Although technically functional, **query strings increase key-exposure risks** across browser history, logs, metrics, referrers, reverse proxies, and monitoring tools. For new designs, prefer appropriate headers over HTTPS.

If forced to test a legacy system taking keys in query strings:

- Use only least-privilege, short-lived test keys.
- Ensure reports, HAR files, logs, and screenshots redact or strip the key value.
- Never paste URLs containing keys into tickets, chats, docs, or out-of-scope redirects.
- Review log sanitization procedures and migration paths to safer transport.

### 2.3. Per-request HMAC signatures

In request-signing schemes, the client holds a **secret** and computes a signature over a deterministic representation of the request—such as HTTP method, path, timestamp, nonce, and body digest. The server computes or verifies the signature per protocol and checks freshness, nonce uniqueness, and key identity.

~~~text
key_id: identifies the credential used for verification
timestamp: time the request was created
nonce: unique per-request value
body_digest: hash of the body per convention
signature: HMAC(secret, canonical_request)
~~~

This snippet illustrates concepts only; **it is not a ready-to-use wire format**. Canonicalization of paths, queries, headers, encodings, bodies, and algorithms must follow the specific API specification. HMAC protects integrity and request authenticity when properly implemented, yet still requires HTTPS, authorization, secret protection, and replay controls.

### 2.4. Certificate-based or multi-layer authentication

**mTLS** requires the client to present an appropriate TLS client certificate. This happens at the TLS layer before many application components even process HTTP, so adding an HTTP header in ZAP **cannot substitute for a client certificate**.

An API may simultaneously require mTLS, an API key, and role checks. Testing must account for all layers:

| Mechanism | What Scanner/Client Must Prepare | What Cannot Be Inferred |
| --- | --- | --- |
| Static API key header | Test key, header name, and host/path bounds | Presence of header proves key validity or sufficient privilege |
| Expiring token | Issuance/refresh flow, login state verification | Testing with an expired token covers business logic |
| Request signing / HMAC | Re-signing function matching canonical format, clock/nonce | Replaying an old signature on a modified request succeeds |
| mTLS | Test client cert/key and supported TLS/proxy setup | Arbitrary HTTP headers replace certificates |
| Key + IP allowlist | Scanner running from an allowlisted network address | 403 from a wrong IP proves app authorization failure |
| Key + tenant/scope | Key tied to specific principal, test tenant fixtures | Key acceptance proves object-level authorization |

## 3. Establishing Safety Boundaries Before Testing

DAST sends requests to a **running system**, so testers need explicit authorization and boundaries. With API keys, major risks include accidentally using production credentials or letting the scanner leak secrets to external domains.

### Minimum policy

1. **Target:** approved HTTPS scheme, host, port, paths, and methods.
2. **Identities:** at least one valid test API key, a second cross-tenant key if testing authorization, and mapped principals.
3. **Key privileges:** read-only for discovery; grant write keys separately only when planned with synthetic data.
4. **Credential lifecycle:** expiration date, secret store source, issuer, and revocation contact.
5. **Budget:** RPS, concurrency, timeout, retries, total requests, and duration.
6. **Prohibited effects:** no real transactions, real emails/SMS, deleting real resources, or calling external partners.
7. **Observability:** secret-redacted logs, 401/403/429 counts, latency, server health, and on-call contact.
8. **Stop conditions:** scope breach, sustained server errors, unexpected key lockouts, real data mutation, or budget exhaustion.

**Never store API key values directly in repositories, sample YAML, screenshots, logged CI commands, or DAST reports.** Use CI secret stores and restrict artifact permissions.

### Separating authentication verification from vulnerability scanning

Split execution into two logical passes:

- **Authentication smoke test:** a minimal request to a low-impact endpoint confirming the test key is accepted and the server returns the expected identity/permissions.
- **Authenticated security scan:** proceed with discovery, passive scanning, and approved active checks only after the smoke test passes.

If the smoke test fails, **halt or flag a coverage gap**. Do not run a full spider and interpret 100 `401` responses as a clean application.

## 4. Modeling an API Key Test Matrix

A thorough test suite goes beyond “right key” and “wrong key.” It tests identity, privileges, resources, and timing conditions.

| Scenario | Credential | Resource / Action | Primary Expectation |
| --- | --- | --- | --- |
| Valid, in-scope | Valid key A | Read A's resource | Succeeds per API contract |
| Missing key | None | Auth-required endpoint | Rejected without leaking sensitive data |
| Wrong key | Invalid test value | Protected endpoint | Rejected; never treated as authorized anonymous |
| Expired key | Expired test key | Protected endpoint | Rejected per policy |
| Revoked key | Revoked key | Protected endpoint | Stops working once revocation policy takes effect |
| Insufficient scope | Read-only key | Write operation on test data | Rejected without modifying data |
| Wrong tenant | Valid key A | Resource owned by tenant B | Rejected or hidden by design, no B content leaked |
| Key rotation | New and old keys | Approved endpoint | Behaves per published transition schedule |
| Duplicate/conflicting headers | Two values in same/different places | Protected endpoint | Consistent handling without principal confusion; test per contract |
| Invalid signature | Valid key ID, wrong signature | Signed endpoint | Rejected without executing action |
| Invalid nonce/timestamp | Fixture-signed request | Signed endpoint | Rejects replays or out-of-window requests |

**Note:** Not every API returns `401` for all failures. Typically, **401** denotes missing or failed authentication and **403** denotes insufficient privilege; some APIs return **404** to avoid disclosing resource existence. Compare against the approved contract, inspect responses and **actual side effects**, and never close checks on status codes alone.

### Required verification depth

For each matrix row, record:

- **Precondition:** principal, scope, tenant, key status, and test resource.
- **Request:** method, route, relevant headers; body scrubbed of sensitive data.
- **Expected:** error code/type, no data leak, no state mutation, proper audit log.
- **Observed:** response status, redacted body, request ID, and post-test resource state.
- **Decision:** pass/fail/inconclusive, evidence, and verifier.

Receiving HTTP 403 for an invalid key does not prove protection if the response body still exposes secrets or a write operation still executed.

## 5. Examples of Valid and Invalid Requests

Suppose a staging API exposes **GET /api/v1/profile** requiring `X-API-Key`. Test keys come from a secret store; all values below are **hypothetical**, not real keys.

~~~http
GET /api/v1/profile HTTP/1.1
Host: staging-api.example.test
X-API-Key: REDACTED_KEY_A
Accept: application/json
~~~

Sample success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"principal":"service-a","tenant":"tenant-a","role":"reader"}
~~~

Testing missing key on the same endpoint:

~~~http
GET /api/v1/profile HTTP/1.1
Host: staging-api.example.test
Accept: application/json
~~~

Example response:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

**What to observe:** check not only status, but also body, cache headers, principal identity, and that the application does not leak config details, stack traces, or keys in errors. Never use real user IDs when testing.

### Client command example without secrets in source code

~~~bash
# DAST_TEST_API_KEY must be supplied by the secret store at runtime.
# Example curl against authorized staging.
# Never enable verbose/trace or shell xtrace when sending secrets.
curl --silent --show-error \
  --header "X-API-Key: $DAST_TEST_API_KEY" \
  --header "Accept: application/json" \
  "https://staging-api.example.test/api/v1/profile"
~~~

This example avoids writing keys to files. Still, **credentials passed in process arguments or shell environments can be captured by system tools/logs**; follow CI runner policies and run only in secret-protected test environments. Strip sensitive headers before saving sample requests or HAR files.

## 6. Configuring ZAP for API Keys

**OWASP ZAP** primarily operates on HTTP requests and responses. To scan an API requiring keys, ZAP must know **which operations to call**, inject credentials in the right place, and preserve context.

### 6.1. Architecture-level workflow

~~~mermaid
flowchart TD
    A["Confirm target, roles, and approval"] --> B["Fetch test keys from secret store"]
    B --> C["Send sample authenticated request"]
    C --> D{"Right key, session/role?"}
    D -->|No| E["Stop: auth configuration error"]
    D -->|Yes| F["Discover endpoints via OpenAPI / sample requests"]
    F --> G["Attach auth header to in-scope requests"]
    G --> H["Passive scan and approved active scan"]
    H --> I["Monitor 401/403/429, coverage, and load"]
    I --> J["Redact evidence, triage, and export report"]
~~~

Sequence:

1. **Restrict context/URLs** to approved scheme, host, port, and paths.
2. **Import OpenAPI** or feed observed sample requests into ZAP; verify server URLs in the spec point to staging.
3. **Supply credentials securely** (via secret store and ephemeral uncommitted configs).
4. **Apply headers** only to approved requests. Depending on ZAP version, environment, and add-ons, use features like **Replacer**, HTTP Sender scripts, or configured clients/proxies.
5. **Test one low-impact endpoint** and check HTTP history to ensure requests reach the right host, keys are accepted, and role/tenant match.
6. **Verify session/coverage** before spidering or active scanning; if 401/403 errors spike, fix configuration rather than drawing security conclusions.
7. **Cap rate, concurrency, total requests, endpoint types, and duration**; run active scans only with approval.
8. **Export redacted results**; reference the secret store, never the key value itself.

### 6.2. Cautions when using Header Replacer or scripts

Adding/modifying headers works well for **static API keys**, yet is easily misused:

- Never attach keys globally to every host seen by the proxy: this leaks credentials to login redirects, CDNs, or partner services.
- Verify whether headers are injected **before transmission** or only modified in recorded logs.
- Do not overwrite `Authorization` headers belonging to other auth flows.
- If requests span multiple roles, **separate scan runs or contexts/identities**; never apply an admin key across all requests.
- If ZAP follows redirects automatically, constrain targets and ensure credentials never follow out-of-scope redirects.
- Custom auth schemes may require per-request re-signing scripts; **static headers cannot replace nonce/timestamp signatures**.

No single static ZAP template fits every version, add-on, and API convention. Before trusting a configuration, **verify actual outbound requests** in the test environment—checking hostnames, headers, and responses.

### 6.3. Proxying traffic from a valid client

When an API uses a custom SDK, routing an **approved test client** through the ZAP proxy is an effective discovery technique. It reveals:

- Actual endpoints and HTTP methods used.
- Required headers and parameters.
- Valid session application responses.
- Steps requiring fresh test fixtures or tokens.

However, **recording a signed request** does not mean a scanner can mutate and replay it: once path/body change, the old signature becomes invalid. Signed APIs require integrating the signer or using purpose-built test harnesses.

## 7. Testing HMAC and Custom Credentials

With request signing, each request may depend on **method, path, canonical query, body digest, timestamp, and nonce**. Confirm the canonicalization specification and how the server detects duplicate requests.

### Illustrative logic trace

~~~text
Client:
  1. Load key ID and secret from secure storage
  2. Canonicalize request per API specification
  3. Generate timestamp + nonce for this request
  4. Compute body digest if required by spec
  5. Compute HMAC over canonical request
  6. Send request over HTTPS with signature headers

Server:
  1. Look up key ID and verify key status
  2. Check timestamp against allowed time window
  3. Check nonce/replay per policy
  4. Reconstruct canonical request and verify signature
  5. Map principal, scope, tenant, and check authorization
  6. Only then execute business action
~~~

This is **explanatory pseudocode**, not a production HMAC implementation. A sound design uses vetted cryptographic libraries and algorithms, constant-time signature comparisons where appropriate, clock-skew bounds, and secret protection—avoid inventing custom schemes when standard ones apply.

### Test matrix specific to request signing

| Safe Staging Variant | What to Verify |
| --- | --- |
| Valid signature for read-only request | Server accepts right principal/scope |
| Modified body with unchanged signature | Server rejects before executing action |
| Changed method or path with old signature | Server rejects if those components are signed |
| Out-of-window timestamp | Server rejects per time policy |
| Reused nonce under anti-replay | Server handles per anti-replay policy |
| Real key ID with invalid signature | Does not leak secrets or unnecessary verification details |
| Revoked key | Stops authenticating |
| Valid signature with insufficient scope | Authn passes, authorization still denies |

For replay or mutation checks, **use only low-impact requests in test environments**—never replay real transactions or live writes. Never brute-force keys, test another organization's keys, or let scanners generate out-of-scope traffic.

### Why does ZAP need an integration layer?

Suppose the client signs:

~~~text
SIGN_INPUT = METHOD + PATH + TIMESTAMP + NONCE + BODY_DIGEST
~~~

When a scanner mutates query parameters or bodies for input testing, if the real protocol covers those fields, the signature must be recomputed. Copying a static `Authorization` header from a sample request triggers **401 invalid signature**, blocking all downstream checks from reaching the application.

Technical solutions include a **scope-restricted HTTP Sender script**, a wrapper client signing the finalized outbound request, or an integration test suite using the provider's SDK. Evaluate proxy behavior and canonicalization when queries/bodies are rewritten. Never commit secrets into scripts; never let a signer script sign requests destined for foreign hosts.

## 8. mTLS: A TLS-Layer Boundary

When an API requires client certificates, the TLS handshake finishes before HTTP requests reach application logic. Through a proxy like ZAP, distinguish:

- **TLS from test client to proxy.**
- **TLS from proxy to API server.**
- Which client certificate is presented **on the connection the server actually verifies**.

A browser or SDK configured with a client certificate does not guarantee the server sees that certificate if a proxy terminates TLS and opens a new upstream connection. mTLS setup depends on client, proxy, gateway, and ZAP version support.

Therefore, if a valid mTLS flow cannot be established through the current setup:

1. Never disable TLS or mTLS verification just “to let the scanner through.”
2. Use a test client holding a valid certificate and an approved supporting tool.
3. If traffic is observed only behind the gateway, **explicitly document which layer was tested** and that certificate authentication remains untested by that run.
4. Test certificate negative cases separately against the gateway/test environment.
5. Never place production certificates on uncontrolled scanner machines.

**A `403` finding when certificates are absent may only prove the gateway rejected the connection**, not that DAST exercised business endpoints.

## 9. Distinguishing Authentication, Authorization, and Environment Errors

### Common HTTP signals

| Signal | Preliminary Interpretation | Next Step |
| --- | --- | --- |
| 200/201 with right test key | Request succeeded in current context | Verify payload and actual principal/resource |
| 401 on missing/wrong key | Authentication may be working properly | Confirm no data leak or side effects |
| 403 with valid key lacking scope | Authorization may be working properly | Verify same resource with permitted key and no data mutation |
| 404 on another tenant's ID | May be an intentional resource-hiding strategy | Compare against policy and actual ownership |
| 429 | Rate limit/quota, not simple auth failure | Slow down, honor `Retry-After`, check limits |
| 302 to login page | Gateway/web middleware intercepting API | Check routing, content negotiation, and auth config |
| 5xx | Server or intermediary failure needing investigation | Stop if health degrades; inspect secret-redacted logs |
| TLS handshake failure | Possible missing cert, CA, or TLS settings | Verify mTLS/trust chain before scanning |

**Do not conclude a vulnerability from 401**, nor treat 200 as proof of sound authorization. For rejected actions, confirm **no state changes occurred** and no sensitive content returned, within test data bounds.

### Two-key, two-tenant matrix

Suppose key A belongs to tenant A and key B belongs to tenant B. Both can read their own tenant's orders; only key B can create test reports.

| Test | Key | Target | Expectation |
| --- | --- | --- | --- |
| T1 | A | GET /api/orders/A-100 | Allowed to read A's synthetic data |
| T2 | A | GET /api/orders/B-200 | Denied or hidden per policy |
| T3 | B | GET /api/orders/B-200 | Allowed to read B's synthetic data |
| T4 | A | POST /api/reports/test | Denied report creation; no job triggered |
| T5 | B | POST /api/reports/test | Allowed on test fixture if action approved |
| T6 | None | GET /api/orders/A-100 | Denied with no order content disclosed |

This illustrates **authentication + tenant authorization**. If T2 returns 200 with B's order, that is strong evidence of missing ownership checks despite key A being completely valid. Conversely, if T2 returns 403, still check the body and side effects before declaring the test passed.

## 10. Reading DAST Findings and Avoiding False Positives

Suppose ZAP or an integration suite reports:

~~~text
Environment : isolated staging
Endpoint    : GET /api/v1/orders/B-200
Credential  : key A, tenant A (redacted)
Observed    : HTTP 200
Claim       : possible broken object-level authorization
Evidence   : response body + resource owner in test data
Status     : needs verification
~~~

Verification workflow:

1. **Right environment/build?** Cross-check host, deployment revision, rule/tool version, and timestamp.
2. **Right principal?** Did key A actually map to tenant A, or did the scanner accidentally use key B or an admin key?
3. **Right resource?** Does ID B-200 belong to tenant B in trusted fixtures?
4. **Right request?** Were headers, paths, or methods altered by a proxy, redirect, or gateway?
5. **Right response?** Did HTTP 200 return order B's data, or just generic HTML or a JSON-wrapped error?
6. **Authorized by policy?** Does the API have an approved cross-tenant feature?
7. **Reproduce and collect evidence:** Perform limited retests with synthetic resources, checking logs and data.
8. **Assign remediation:** If real, fix authorization at the API/service/database layer—not solely by swapping status codes at the gateway.

### Verdicts to distinguish

| Status | Situation |
| --- | --- |
| **True positive** | Key A reads content belonging solely to B in violation of authorization policy |
| **False positive** | Scanner misread an HTML error page returning status 200 as resource data |
| **Needs information** | Resource owner or actual caller principal unverified |
| **Duplicate** | ZAP and API tests report the exact same missing check and root cause |
| **Risk accepted** | Authorized owner formally documents a verified risk with scope, rationale, and review date |

**Low-privilege exposure is not a false positive.** A genuine flaw affecting only low-privilege accounts remains a true finding, though remediation priority may differ from unauthenticated exposure.

### Common scanner-misconfiguration false alarms

- Scanner lacks key or key expired, causing all requests to return 401.
- Key A/key B mixed up due to a campaign-wide Header Replacer.
- Token sent to an out-of-scope login host or IdP, breaking session state.
- 200 error code wraps a login page rather than a business response.
- HMAC signature not recomputed after the scanner mutated parameters.
- Request lacks client certificate and is rejected at the gateway.
- CORS/CSRF/feature flags or IP allowlists alter the code path compared to valid clients.
- Rate limits or WAF block fast scanner bursts.

First **fix coverage and authentication setup**, then evaluate findings on actual business logic.

## 11. Combining Semgrep, CodeQL, and DAST

SAST pinpoints **where API-key verification code lives** and highlights risk patterns. DAST checks how those defenses behave on a deployed build.

| Topic | SAST Semgrep / CodeQL | DAST ZAP / API Tests |
| --- | --- | --- |
| Hardcoded API keys | Find string literals and secret storage patterns if rules support them | Doesn't inspect source directly; may catch keys leaked in responses |
| Missing auth on routes | Inspect filters, middleware, controllers, policies, call paths | Send unauthenticated requests to approved endpoints |
| Missing scope/tenant checks | Trace authorization checks, DB queries, and callers | Use keys A/B across per-tenant test data |
| Bypassed signature checks | Review HMAC logic, canonicalization, timestamp/nonce checks | Test invalid signatures on staging |
| Secret logging | Trace logging calls on headers/credentials | Check authorized logs/telemetry; never try to induce leaks |
| Key revocation | Review credential status lookups and caching | Test revoked test keys against policy effective window |
| Gateway/mTLS config | Analyze IaC/configs if in scope | Observe TLS handshakes and serving-path behavior |

Semgrep/CodeQL **cannot automatically infer all runtime permissions** enforced by external gateways or out-of-repo data systems. Nor can ZAP read internal source code to inspect every authorization branch. Link both views via **commit/deployment revision, route, principal, evidence, and root-cause tickets**.

## 12. CI/CD Integration

A pipeline can layer verification checks:

~~~mermaid
flowchart LR
    PR["Commit / pull request"] --> SAST["Semgrep + CodeQL"]
    SAST --> BUILD["Build and deploy staging"]
    BUILD --> READY["Health + test fixtures + secret store"]
    READY --> SMOKE["Auth smoke: valid / missing / invalid"]
    SMOKE --> GATE{"Auth profile valid?"}
    GATE -->|No| STOP["Scan incomplete: fix config"]
    GATE -->|Yes| TEST["API matrix by role/scope/tenant"]
    TEST --> DAST["ZAP passive + approved active"]
    DAST --> REPORT["Findings + coverage + secret-redacted report"]
~~~

### Verification tiers

| Tier | When | Content |
| --- | --- | --- |
| Static check | Pull request | Secret lint, auth/authz rules, CodeQL/Semgrep |
| Authentication smoke | Post staging deploy | Valid, missing, and invalid keys on low-impact endpoint |
| Authorization matrix | Post smoke | Keys across scopes, tenants, roles, and synthetic resources |
| DAST crawl/passive | Once API sessions and valid requests work | Collect operations, inspect responses/cookies/headers |
| Controlled active scan | Scheduled/approved | Restricted to approved endpoints, methods, load, and data |
| Retest | Post-fix | Re-run failed tests and relevant SAST/DAST on new build |

### Critical gate conditions

- **Must not pass** if the scanner fails to authenticate and requests unexpectedly return 401/403 across the board.
- **Must not pass** if the job times out, lacks an API spec, misses roles, or exhausts budget before covering the target.
- **Do not auto-block every finding** without severity triage and verification/exception workflows.
- **Should block** when critical authorization tests confirm wrong-scope/cross-tenant keys access data, per release policy.
- **Must report separately** tool failure, scan incomplete, findings detected, policy violation, and scan completed.
- **Always clean up/revoke** short-lived test credentials, fixtures, and sensitive artifacts per policy.

### Illustrative organizational policy manifest

~~~yaml
api_auth_test_plan:
  target: "https://staging-api.example.test"
  owner: platform-api
  approval: SEC-TEST-EXAMPLE
  credentials:
    key_a_ref: "secret-store://test/api-key-tenant-a"
    key_b_ref: "secret-store://test/api-key-tenant-b"
    missing_key_case: true
    revoked_key_fixture: true
  allowed_operations:
    - "GET /api/v1/profile"
    - "GET /api/v1/orders/{orderId}"
  excluded_operations:
    - "POST /api/v1/payments/live"
    - "DELETE /api/v1/accounts/{id}"
  constraints:
    rps: 2
    max_in_flight: 2
    max_total_requests: 300
    max_duration_minutes: 15
  controls:
    block_external_redirects: true
    redact_auth_headers: true
    stop_on_unexpected_state_change: true
  evidence:
    record_role_and_tenant: true
    record_auth_coverage: true
    never_store_secret_values: true
~~~

**This is an illustrative manifest only**, not official YAML automatically consumed by ZAP. Orchestration tooling must translate these controls into executable settings and verify keys never leak to other hosts. The `secret-store` URIs are fictional reference placeholders.

## 13. Scenario Exercises

A staging orders service uses `X-API-Key`. There are two principals:

- **Key A:** tenant-a, scope `orders:read`.
- **Key B:** tenant-b, scopes `orders:read` and `reports:write` in sandbox.
- Synthetic resources **A-101** belonging to tenant-a and **B-202** belonging to tenant-b.

The team imports OpenAPI into ZAP but forgets to configure keys. The scanner sees `GET /api/orders/A-101` return 401 and reports zero security issues.

**Question 1:** Can we say the endpoint passed full DAST coverage?

**Answer:** No. The scanner observed only the unauthenticated rejection layer. Provision an authenticated profile with proper test keys, verify the principal, and re-run within scope.

**Question 2:** What tests are needed to check tenant authorization?

**Answer:** Test key A reading A-101 (expect allow), key A reading B-202 (expect denial without data leak), and key B reading B-202 (allow). Use synthetic data and inspect bodies/actual side effects rather than status codes alone.

**Question 3:** Should write-capable key B be used for spidering all URLs?

**Answer:** No. Use read-only keys for discovery whenever possible; restrict write keys to specifically approved test operations. Avoid sending key B to out-of-scope hosts or routes not needing it.

**Question 4:** The system switches to HMAC with timestamp and nonce. Why is copying the header from a sample request insufficient?

**Answer:** Signatures depend on request content and timing per spec. When the scanner alters methods/paths/bodies or replays a used nonce, the server rejects the request. You need a compliant signer operating within authorized scope and environments.

**Question 5:** ZAP sees 403 on an API requiring mTLS. Can you conclude an authorization flaw?

**Answer:** No. The client/proxy may not have presented the right certificate at the TLS endpoint. Verify the handshake and each auth layer before evaluating authorization.

**Question 6:** A missing-key test returns 401 yet still inserts a background job in the test database. Does the test pass or fail?

**Answer:** Fails. Rejection must occur before business logic executes. Returning the right status code while still causing side effects signals broken enforcement.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting keys only in URL queries | Leaks credentials via history, logs, or referrers | Prefer headers over HTTPS; redact when legacy apps require queries |
| Global `Authorization` header in proxy | Sends credentials to third-party domains or overwrites other auth | Scope by host/path, check redirects, isolate sessions |
| Using an admin key for all scans | Hides scope/tenant authorization bugs | Use multiple least-privilege keys and role matrices |
| Treating mass 401s as a successful scan | Tests only the authentication gate | Run smoke tests, verify principals, track real coverage |
| Treating 401/403/404 as bugs by themselves | False positives or overstated findings | Compare against API contracts and actual behavior |
| Copying static HMAC signatures across mutated requests | Requests rejected before reaching business logic | Re-sign per spec on every valid test request |
| Trying to replace mTLS with HTTP headers | Fails TLS-layer authentication | Configure client/proxy certificates properly |
| Not checking post-rejection state | Misses side effects despite error responses | Verify test data and audits per policy |
| Saving raw HARs with keys | Leaks secrets into artifacts | Redact headers, scrub logs, cap retention |
| Unthrottled active scans | Triggers 429s, key lockouts, or overload | Rate limiters, concurrency caps, budgets, stop rules |
| Inferring IDOR/BOLA solely from status codes | Misses payload/tenant mismatches | Verify principal, resource owner, and returned payloads |

## 15. Practical Checklist

**Preparation**

- [ ] Approved host, port, paths, methods, schedule, and test types documented.
- [ ] Least-privilege test keys ready; secrets stored outside repos and revocable.
- [ ] Mechanism identified: static key, custom header, HMAC, mTLS, or combined.
- [ ] Principals, scopes, tenants, synthetic resources, and expected behavior matrix defined.
- [ ] RPS, concurrency, total requests, timeouts, and stop conditions set.

**Execution**

- [ ] Auth smoke test passes before functional scanning.
- [ ] ZAP attaches credentials only to in-scope requests; no redirect leaks.
- [ ] If using HMAC, signer computes accurately over mutated requests.
- [ ] If using mTLS, verified client certificate presented on the right TLS connection.
- [ ] Missing/invalid/revoked keys and insufficient-scope keys tested on safe fixtures.
- [ ] Status, body, data, and side effects verified—not status alone.
- [ ] No unapproved active write/delete tests run.

**Reporting and Closure**

- [ ] Tool version, deployment revision, role/tenant, routes, and coverage recorded.
- [ ] Authentication failures, authorization failures, and scanner misconfigs classified separately.
- [ ] Findings triaged with secret-redacted requests/responses and test data.
- [ ] Owner, verdict, evidence, and regression tests recorded for confirmed findings.
- [ ] Test credentials handled/revoked per policy; zero secrets in reports.
- [ ] Jobs lacking sessions, missing roles, or hitting tool errors never marked security pass.

## Key Takeaways

With APIs using **API keys or custom credentials**, the first thing to prove is that **the scanner sends requests using the right credential to the right system under the right principal**. Next, separately test **scope/tenant/resource authorization**, exercise missing, wrong, expired, and revoked keys, and inspect side effects after rejections. ZAP can capture and replay HTTP traffic, yet signed requests or mTLS require dedicated integration—no static header can replace them. Combining DAST with Semgrep/CodeQL, synthetic data, rate limits, and secret-redacted reporting yields reliable API security validation in CI/CD.
