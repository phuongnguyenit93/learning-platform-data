# Response-Based, Time-Based, and Out-of-Band Testing

A DAST scanner sends two HTTP requests to the same endpoint and receives two different results. Case A gets status `200`, while Case B gets `500`. Is that proof of SQL injection? **Not necessarily**: the error could stem from validation, malformed input, a proxy, or a rate limiter. Likewise, one request taking two seconds longer does not by itself prove a *blind injection* vulnerability; a DNS callback to a test server also does not automatically prove the system leaked sensitive data.

To evaluate whether a DAST finding is well-founded, one must understand **which signals the tool observes, what alternative causes explain those signals, and which control tests refute false hypotheses**. This lesson belongs to the **DAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. It focuses on three families of techniques: **response-based**, **time-based**, and **out-of-band (OOB/OAST)**. Learners also practice reading results, reducing false positives, combining Semgrep/CodeQL with OWASP ZAP, and integrating verification into CI/CD.

> **Safety scope:** All URLs, applications, and data in examples are simulated. Run tests only on environments you own or have explicit authorization to test. Time-based probes must cap frequency and duration; OOB callbacks must target only team-controlled listeners, never embedding customer data, tokens, or secrets in callbacks.

## 1. What Does DAST Observe Without Direct Source Code Visibility?

**Dynamic Application Security Testing (DAST)** evaluates a *running* application through observable interfaces: HTTP, APIs, login flows, browsers, network services, or permitted integrations. DAST differs from **SAST**, which analyzes source code or program representations for risky constructs and data flows.

A DAST probe typically follows this structure:

```text
Hypothesis about a weakness
       ↓
Design controlled request/input variation
       ↓
Send under exact identity, session, route, method, environment
       ↓
Observe response, data state, timing, or callbacks
       ↓
Compare against baseline and controls
       ↓
Evaluate evidence, alternative causes, scope limits
       ↓
CONFIRMED / FALSE_POSITIVE / INCONCLUSIVE / NOT_RUN
```

DAST typically **cannot directly see** branches in controllers, SQL queries, or library calls. Tools must infer behavior through observation. That makes two concepts critical:

- **Signal:** a change in response, latency, DNS/HTTP callback, or data state logged by the scanner.
- **Security evidence:** a signal reconciled with request, permissions, control conditions, and underlying mechanism—sufficient to conclude a security policy violation.

The two concepts must not be conflated.

### 1.1. Three Mechanism Families

| Mechanism | Observation channel | Commonly used to find | Weak evidence if seen alone |
|---|---|---|---|
| **Response-based** | HTTP status/body/headers/redirects, DOM, error messages, returned data, or state changes | Reflected injection, XSS, input handling flaws, info leaks, authorization | A single `500` status or reflected input string |
| **Time-based** | Elapsed time from sending request to defined response milestone; controlled deltas | *Blind* flaws lacking reflected messages, impacts on synchronous queries/processing | One unusually slow request |
| **Out-of-band (OOB/OAST)** | DNS, HTTP(S), or protocol callbacks to a controlled listener | Blind SSRF, some XXE, out-of-band network interactions and paths invisible in direct responses | An uncorrelated DNS query or merely seeing HTTP `200` on the original request |

The three families can be used **together**, not exclusively. A single request might return a normal body, take longer than baseline, and make the server emit an OOB callback. To understand a vulnerability, separate evidence confirming the *processing path*, evidence confirming *untrusted data controls behavior*, and evidence proving *security impact*.

### 1.2. Signal Aggregation in a Probe

```mermaid
flowchart LR
    A["DAST client\ndefined request"] --> B["App + proxy + framework"]
    B --> C["Response\nstatus/body/headers"]
    B --> D["Processing time\ntiming"]
    B --> E["External network\nDNS/HTTP callback"]
    B --> F["Backend state\nside effect"]
    C --> G["Compare baseline,\npermissions, and config"]
    D --> G
    E --> G
    F --> G
    G --> H["Triage evidence level"]
```

Notably, a DAST scanner may observe only C and D; seeing E requires an **OOB listener service**; F may require test harnesses/fixtures and read access to test data. No single signal guarantees all weaknesses are covered.

## 2. Preparing a Reliable Baseline Before Probing Unusual Inputs

A **baseline** comprises observations from valid flows or neutral inputs under identical test conditions. Without a baseline, distinguishing application reactions from network, session, or data variations is very difficult.

### 2.1. Recording Environment and Permissions

Minimum items required:

1. **Target:** test hostname, build/commit, environment, API version, and relevant reverse proxies/ingresses.
2. **Request:** method, path, query, body, required headers, content type, validly issued token/session.
3. **Identity:** anonymous, viewer, editor, admin, tenant/owner of data when testing authorization.
4. **Initial state:** test object exists, account active, whether caches or background jobs interfere.
5. **Safety policy:** permitted endpoints, max rate, total probe cap, write actions, stop upon unintended impact.
6. **Observation channels:** storage for redacted status/body, latency, and callbacks; synchronized clocks when correlating events.

Use **synthetic data fixtures** and reproducible requests. When a search case uses order ID `order-a-001`, the test must ensure that order exists and the user holds permission; otherwise HTTP `404` is normal behavior rather than an anti-injection defense.

### 2.2. Variables That Can Skew Comparisons

| Confounding variable | Impact | Mitigation |
|---|---|---|
| Expired token or lost cookie | Entire test batch returns `401` or redirects to login | Session smoke test before and during scans |
| CDN/application caching | One request faster or different body due to cache key | Control data, record cache headers, avoid hit/miss dependency |
| Connection reuse, DNS, TLS handshake | First request slower than later requests | Controlled warm-up; distinguish total time vs TTFB |
| Background jobs, DB load | Latency fluctuates independently of input | Use relatively stable environments; interleave control samples |
| WAF/rate limit | Request batch gets blocked or delayed | Watch `429`, `403`, headers/logs; never attempt to bypass protections |
| Multi-backend load balancer | Responses differ across versions/configs | Pin builds and instances when possible; save request IDs |
| Redirects and SSO | Measuring/comparing login page body instead of API | Track redirects intentionally and verify logged-in state |
| Serialization or randomized fields | Responses differ despite zero flaws | Compare stable fields or schemas, not raw bytes |

Do not turn off all protections simply to scan "smoother." If adjusting WAF, throttling, or auth inside an **approved test environment**, document the adjustment because it affects production representativeness.

## 3. Response-Based Mechanism: Finding Observable Differences

**Response-based detection** tests whether altering inputs shifts response behavior in a risk-relevant pattern.

Signal classes:

- **Status:** `200`, `302`, `400`, `401`, `403`, `404`, `500`; codes carry meaning only in context.
- **Body:** error messages, data fields, HTML/JSON structure, list layout, reflected values.
- **Headers:** `Location`, `Content-Type`, `Content-Security-Policy`, `Set-Cookie`, `Cache-Control`, debug metadata, CORS.
- **Browser:** final DOM, JavaScript events, navigation, mutations, async post-render responses.
- **Application state:** mutated objects, created jobs, simulated emails sent—verified strictly on authorized data.

### 3.1. The Same Status Can Carry Different Meanings

Example API `GET /api/orders/order-a-001`:

| Scenario | Expectation | Possible observation | Interpretation |
|---|---|---|---|
| Authorized User Alpha | Reads Alpha's order | `200` + Alpha data | Positive case proving endpoint works |
| Anonymous | Denied | `401` or login redirect | Proves auth required; tenant untested |
| User Beta requests Alpha's order | Denied | `403` or `404` | Valid if zero leak and zero side effects |
| User Beta requests Alpha's order | Denied | `200` + Alpha data | Possible BOLA if membership/sharing disallows |
| User with expired token | Auth rejected | `401` on all requests | Insufficient to conclude tenant controls pass |

HTTP `404` is sometimes used intentionally to hide resource existence. **Denials are not required to be `403`**; evaluations must check policy, response, and data state.

### 3.2. "Input Reflected" Does Not Alone Prove XSS

Suppose an application returns a user-submitted display name:

```html
<p id="nickname">&lt;example-marker&gt;</p>
```

The `<example-marker>` token appears as **escaped text**, distinct from the browser creating an active HTML element. A scanner hunting solely for reflected strings creates a *candidate*, yet you must check **output context**:

1. Is the value in a text node, attribute, URL, JavaScript string, or unescaped HTML?
2. Did the framework/template engine encode properly for that context?
3. Does the browser actually interpret data as executable code or dangerous content?
4. Are CSP and other defenses present? They reduce risk without proving output encoding is right.

Safe practice can use **benign markers** to check reflection and DOM first without injecting dangerous scripts into production apps.

### 3.3. Error Messages Are Signals, Not Verdicts

A search request containing special characters yields `500` with "database error" in the body. This warrants investigation, yet could stem from:

- Unhandled validation errors.
- ORM query builder failing on valid inputs.
- Database unavailability or exhausted connection pool.
- WAF/proxy generating a similar error message.
- A genuine injection weakness.

If code review or SAST shows raw SQL concatenated directly from input, suspicion rises. Confirming requires **input source → propagation → sensitive operation** or safe, controlled dynamic testing on authorized staging. **One HTTP 500 alone is insufficient for a high-severity SQL injection finding.**

### 3.4. Comparing Responses Properly

A/B comparisons must ignore naturally changing fields like `requestId`, timestamps, or nonces. Example two JSONs:

```json
{
  "status": "ok",
  "items": [{"id": "ord-a-001", "tenant": "alpha"}],
  "requestId": "req-001",
  "time": "2026-12-07T08:00:00Z"
}
```

```json
{
  "status": "ok",
  "items": [{"id": "ord-a-001", "tenant": "alpha"}],
  "requestId": "req-002",
  "time": "2026-12-07T08:00:01Z"
}
```

Although raw text differs, the business fields to inspect are `items`/`tenant`. A test harness can ignore `requestId` and `time` during comparison **yet must never accidentally strip security-relevant fields** like `tenant`, `ownerId`, `isAdmin`, or `permissions`.

Record the **normalization template and ignored fields** in evidence so others can reproduce why two responses were deemed equivalent.

## 4. Designing Response-Based Tests with Positive and Negative Cases

Suppose a demo app has:

```text
GET /api/search?q=report
GET /api/orders/{id}
POST /api/profile
```

A simple matrix:

| Test case | Input / identity | Expected | Observation |
|---|---|---|---|
| RESP-01 | Valid query | Correct search results | Status, list, and stable fields |
| RESP-02 | Policy-allowed special characters | No system detail leaks or unhandled errors | Status/body, error handling |
| RESP-03 | Alpha reads Alpha's order | Allowed | Response holds exact object |
| RESP-04 | Beta reads unshared Alpha order | Denied, no data leak | Response and side effects |
| RESP-05 | Update profile with synthetic data | Only allowed fields change | Re-read profile, permissions, and sensitive fields |
| RESP-06 | Expired token | Never counted as authorization test pass | Logged-out indicator and `NOT_RUN` status when needed |

Example checking responses in a test environment via `curl` without printing credentials to logs:

```bash
# Run against a staging hostname controlled by the testing team.
curl --silent --show-error \
  --output /dev/null \
  --write-out "status=%{http_code} total=%{time_total}\n" \
  "https://staging.example.test/api/public/info"
```

This command measures only **HTTP code and total time**, without parsing bodies, carrying authentication, or verifying vulnerabilities. Avoid verbose mode when requests carry bearer tokens/cookies; use test tooling with **redaction** to preserve safe evidence.

## 5. Time-Based Mechanism: Inferring Through Timing Deltas

Some apps return identical data/errors even when input alters processing logic. Here, **response time** can become a side channel for inference. In security, *time-based blind injection* refers to scenarios where behavior is invisible in body/status yet affects **processing duration**.

However, timing is a **high-noise** signal: affected by network, OS, database, thread pools, GC, cold starts, and WAFs. Thus, never treat "slow request" as a standalone conclusion.

### 5.1. Specify Which Timing Is Measured

| Metric | Meaning | Notes |
|---|---|---|
| **End-to-end latency** | From client sending request to receiving full response | Includes network and body download |
| **Time to first byte (TTFB)** | Time until first response byte arrives | Closer to pre-response processing, still includes network/proxy |
| **Server processing time** | Pure server processing via server-side instrumentation | Often needs telemetry access; not pure black-box DAST |
| **Callback delay** | Time from original request to OOB event | An **asynchronous** metric; never confuse with response latency |
| **Timeout rate** | Fraction failing to respond before limit | Can reflect blocks, network faults, or load storms—not just injection |

When comparing, use the **exact same timing definition** and document where the client/runner runs.

### 5.2. A/B Control Testing

A sound design:

1. **A (control):** valid request or variant not triggering the suspected behavior.
2. **B (candidate):** approved probe changing only **one key variable** relative to A.
3. Verify both share identical session, HTTP method, route, backend/config, and required data.
4. Interleave **A–B–B–A** or randomized order to reduce bias from server warm-up or shifting load over time.
5. Collect adequate samples within approved request and rate limits.
6. Compare distributions/medians and spread, never a single sample.
7. When uncertain, repeat in another test window or check server logs/traces if authorized.

**No fixed latency delta threshold fits every application.** A system with a 40 ms baseline differs fundamentally from one with a 3-second baseline and volatile load.

### 5.3. Example of Timing with a Clear Signal

Suppose a test environment has an endpoint intentionally simulating a slow task and authorized for testing (not a real vulnerable app):

| Sample # | Control A (ms) | Candidate B (ms) |
|---:|---:|---:|
| 1 | 182 | 2180 |
| 2 | 205 | 2240 |
| 3 | 194 | 2210 |
| 4 | 199 | 2195 |
| 5 | 188 | 2260 |
| 6 | 203 | 2230 |

In this **simulated** dataset, A's median is ~196.5 ms and B's is ~2220 ms; delta ~2023.5 ms. A large, consistently repeatable gap tracking the test condition **is a more credible signal** than one isolated 2200 ms request.

Yet that signal **does not by itself prove a vulnerability**. B might legitimately trigger an expensive feature. Concluding blind injection requires proving **untrusted input controls an unintended sensitive operation** without adequate protective controls.

### 5.4. Unreliable Timing Differences

Suppose:

```text
Control A (ms):   100, 130, 980, 180, 120, 110, 1600, 140
Candidate B (ms): 150, 120, 1020, 190, 135, 105, 1550, 165
```

Both groups exhibit occasional very slow requests. Outliers are obvious, yet **there is no evidence B causes a consistent delta**. If a scanner samples one B request coinciding with a slow database, it produces a false positive.

For CI, use **medians**, dispersion bounds, exceedance probabilities, or organization-approved statistical tests; on noisy systems, mark `INCONCLUSIVE` when data is insufficient. Avoid "tuning thresholds" to force PASS without controlling experimental conditions.

### 5.5. Special Noise Sources in Web Applications

- **JIT/GC, cold starts, serverless initialization:** first request or post-idle requests run unusually slowly.
- **Database plans/caches:** different parameters alter query plans, row counts, or buffer caches—potentially normal behavior.
- **Rate limiting/WAF:** app intentionally throttles bursts of requests.
- **Load balancers/replicas:** requests land on different instances.
- **Network congestion/TLS reconnects:** latency unrelated to sinks.
- **Asynchronous operations:** server returns `202 Accepted` quickly while work runs later; response time misses total work.
- **Retries:** SDKs, proxies, or gateways auto-retry, inflating latency unexpectedly.
- **Locking/queueing:** requests stall contending for resources held by other jobs.

To reduce system impact, **never flood batches of delay-inducing requests or saturate workers**. Time-based probes need explicit time, frequency, and stop bounds, especially in active scanners.

### 5.6. How Much Evidence Is Enough?

| Observation | Cautious classification |
|---|---|
| One test request slower than baseline | Weak signal; repeat |
| Multiple A/B pairs show consistent separation | Grounded suspicion of conditional behavior |
| Delta coincides with load/WAF shifts | Confounding variable present; cannot assert |
| Staging traces/logs confirm input drives sensitive operation | Stronger evidence when paired with timing |
| Only timeouts, unclear if processed or proxy-blocked | `INCONCLUSIVE` |

**The true condition of a finding must be verified via program mechanism or controlled behavior**, not latency alone.

## 6. Out-of-Band / OAST: Observing an External Channel Beyond the Original Response

**OAST (Out-of-Band Application Security Testing)** uses an independent observation channel—usually DNS or HTTP(S) callbacks—to detect when an app initiates network interactions after processing input. It shines when the original HTTP response returns normal bodies while the app **executes unseen server-side tasks**.

Potentially relevant weakness classes depending on app behavior and test model:

- **Blind SSRF:** app is asked to load a URL and opens connections from the server side.
- **Blind XXE:** an XML parser/workflow performs out-of-band lookups if external entities are unsafely handled.
- **Certain injection/logic flaws:** input triggers unintended network operations without reflecting in responses.
- **Legitimate webhooks/callbacks:** entirely valid if the API is designed to send requests; distinguish expected functional callbacks from policy-violating ones.

Do not assume **any OOB callback automatically equals a vulnerability**. You must verify whether attacker-controlled input triggered the callback against policy, in which environment, and with what impact.

### 6.1. OOB Model

```mermaid
sequenceDiagram
    participant T as Tester / ZAP
    participant A as Staging app
    participant D as DNS resolver
    participant O as OAST listener
    T->>A: Test request containing uniquely tagged URL
    A-->>T: HTTP 200/202/normal response
    opt App processes URL server-side
        A->>D: Resolve test domain
        D-->>O: DNS observation if supported by infra
        A->>O: HTTP(S) callback if connection made
        O-->>T: Log event by correlation ID
    end
    T->>T: Reconcile token, timestamp, source, callback type
```

This diagram is conceptual. Depending on OAST infrastructure, DNS logs may show a **recursive resolver** rather than the app server's IP; HTTP callbacks may pass through proxies or egress gateways. Systems may perform DNS lookups without HTTP fetches, or send HTTP later due to async jobs.

### 6.2. Correlation IDs Are Mandatory

Running 20 OOB probes with the same hostname makes attributing callbacks to requests nearly impossible. Assign a **unique test identifier** per case:

```text
runId: ci-427
testCase: OOB-SSR-03
nonce: 7f9c2
callbackHost: 7f9c2.ci-427.oast.example.test
createdAt: time of request
observationWindow: 60 seconds (illustrative)
```

`oast.example.test` is an **illustrative** domain; callbacks cannot be received unless you own/operate the matching DNS and listener. In real systems:

1. The OAST service must use endpoints/domains controlled by your organization or an approved provider.
2. Tokens/nonces must be unique enough not to collide across runs and test cases.
3. Never embed access tokens, PII, or secret document contents into OOB hostnames/paths/queries.
4. Logs must capture timestamp, interaction type (DNS/HTTP), token, and minimal sanitized metadata.
5. Bound listening windows; late callbacks arriving post-window must be handled separately without misattributing to subsequent runs.

### 6.3. A DNS Callback Does Not Equal an HTTP Fetch

A DNS event for `7f9c2.ci-427.oast.example.test` proves some component along the path triggered **name resolution** for the hostname, with confidence tied to correlation precision. It **does not prove**:

- The application downloaded the full URL over HTTP.
- External content was read or parsed.
- The server reached internal networks.
- Arbitrary file read, command execution, or secret exfiltration is possible.
- The DNS source IP belongs to the app server (it may be an intermediate resolver).

An HTTP callback carrying the matching nonce is stronger evidence a client connected to the listener; still, distinguish whether the **app server**, gateway, link previewer, crawler, antivirus, telemetry, scanner, or another service originated that request.

### 6.4. Out-of-Band Callbacks Can Be Legitimate Behavior

For instance, `POST /integrations/webhooks/test` is explicitly designed to send requests to admin-configured URLs. A callback hitting the test listener **may simply prove the webhook feature works**. Concluding SSRF or a policy breach requires comparing against **allowed address lists, caller privileges, and network/resource boundaries the feature must not reach**.

For an image-fetching-from-URL API, examine URL source policy, allowed schemes/hosts, private/link-local/loopback blocks, redirects, and post-resolution DNS checks. OAST is one piece of evidence, not a substitute for evaluating the full SSRF policy.

## 7. Illustrative OOB Practice via an Authorized Test Feature

Suppose a staging app features URL preview retrieval:

```text
POST /api/previews
Content-Type: application/json
{ "url": "https://oast.example.test/preview/unique-test-id" }
```

This is an organization-controlled demo API with dedicated fixtures pointing to no third parties. The test goal is **confirming server connection behavior to the listener** and judging whether it complies with policy.

### 7.1. Workflow

1. Provision a test identity permitted to call the preview API.
2. Start an approved DNS/HTTP(S) listener with minimal logging and a unique nonce.
3. Send the test request carrying the test URL; log `testCase` and `nonce`.
4. Record original response status/body; never treat `200` or `202` as proof a callback happened.
5. Watch OAST during the defined window and reconcile token, timestamp, and event type.
6. Check policy validity: is the preview API allowed to fetch external URLs? Are destinations and network egress restricted?
7. If a violation is suspected, check server logs/test fixtures or SAST traces for source→sink.
8. Clean up test data, revoke temporary tokens, and review late callbacks.

### 7.2. Safe Staging Request Example

```bash
# TEST_API_TOKEN provided by CI secret manager; never echo tokens or enable shell trace.
curl --silent --show-error \
  --request POST \
  --header "Content-Type: application/json" \
  --header "Authorization: Bearer $TEST_API_TOKEN" \
  --data '{"url":"https://7f9c2.ci-427.oast.example.test/preview"}' \
  "https://staging.example.test/api/previews"
```

This is an **illustrative request template**; it will not work unless the domain and test API are deployed. It accesses no internal addresses and performs no exploitation step. If the listener logs a callback, inspect where it came from, its type, and whether it violates system policy.

**Never pass URLs carrying sensitive tokens, file contents, or customer data into OOB probes.** Encode signals solely via non-sensitive nonces, never protected data.

### 7.3. OOB Evidence Template

```yaml
testCase: OOB-SSR-03
environment: staging
buildId: preview-api-build-427
identityAlias: qa-preview-user
request:
  method: POST
  path: /api/previews
  inputRef: "https://7f9c2.ci-427.oast.example.test/preview"
  responseStatus: 202
observation:
  correlationId: "ci-427:OOB-SSR-03:7f9c2"
  windowSeconds: 60
  dnsObserved: true
  httpObserved: true
  callbackOrigin: "egress proxy; not proven to be app process"
analysis:
  policyAllowsExternalPreview: true
  securityConclusion: "OAST functionality observed; SSRF not established"
  nextStep: "review URL allowlist and egress policy"
```

This is **synthetic data, not an executed scan**. Real reports must retain redacted requests/responses, source evidence, and policy check results. Here, a callback occurred yet **does not establish an SSRF vulnerability** because the preview feature is built to reach external URLs.

## 8. Blind Vulnerabilities: Why Test Without Obvious Responses?

Some bugs reveal nothing in HTTP responses:

- **Blind SQL injection:** app lets input affect queries without reflecting DB data or errors.
- **Blind SSRF:** backend makes outbound requests while the API returns only "scheduled" or "done".
- **Blind XXE:** parser loads external resources without placing their contents into the original response body.
- **Async processing:** effects occur inside queues/workers after the HTTP request finishes.

DAST detects these via **side channels**. However, "blind" does not mean unverifiable: when the organization owns code, logs, and test databases, **SAST, unit/integration tests, and telemetry** combine to confirm root causes without relying purely on external signals.

### 8.1. SAST Helps Locate Hidden Weaknesses

Conceptual Java example illustrating SSRF risk flow:

```java
@RestController
class PreviewController {
    private final PreviewService service;

    PreviewController(PreviewService service) {
        this.service = service;
    }

    @PostMapping("/api/previews")
    ResponseEntity<Void> create(@RequestBody PreviewRequest request) {
        service.queuePreview(request.url());
        return ResponseEntity.accepted().build();
    }
}
```

If `queuePreview` hands the URL to a background worker, scanning only the controller misses the outbound HTTP sink. SAST must trace:

```text
@RequestBody.url
    → PreviewService.queuePreview
    → message queue / job record
    → worker receives URL
    → HTTP client attempts outbound request
```

Semgrep can flag patterns like HTTP clients receiving request URLs or risky API wrappers, depending on rules. CodeQL can support inter-procedural flow analysis depending on language, database, queries, and framework models. **No tool automatically connects every async queue/callback hop across services by default**; add appropriate models/tests.

### 8.2. Comparing the Three Mechanisms on the Same API

| Scenario | Response-based | Time-based | OOB |
|---|---|---|---|
| Preview API returns external page content | Can inspect response or fetch errors | Latency tracks fetch yet noisy | Can observe outbound callback |
| Preview API returns `202` and queues job | Barely sees immediate effect | Response time misses job work | Observe delayed callback if any |
| SQL query concatenates input yet API masks errors | May see no errors | May show timing signal under controlled tests | Only if flow triggers outbound interaction; not by default |
| BOLA returns another tenant's data | Direct response is primary evidence | Timing is not core evidence | Usually unnecessary |
| XSS reflects input in HTML | Inspect DOM/context | Rarely suitable | Some browser tests use callback channels, though origin and risk need checking |

Choose the mechanism **by the testing question**, rather than running every probe type across all endpoints.

## 9. Asynchronous Callbacks and Observation Windows

In queue/worker architectures, an HTTP request may return `202 Accepted` immediately while the task executes seconds or minutes later. If the scanner listens for only 1 second, it may report a **false negative/coverage gap** even though the server emits a callback afterward.

### 9.1. Aspects Requiring Management

- **Correlation:** unique nonce tied to the exact request and test case.
- **Observation window:** aligned with expected processing SLAs, with bounded timeout policies.
- **Retries/deduplication:** one job may invoke the listener multiple times; multiple callbacks sharing one nonce **do not necessarily** mean multiple bugs.
- **Dead-letter queues:** requests failing or piling up produce no callbacks; distinguish from security controls blocking egress.
- **Late events:** callbacks arriving after CI finishes must not be misattributed to the next test run.
- **Time synchronization:** runners, apps, and listeners experience clock skew; log timestamps in UTC and key on nonces.
- **Cleanup:** purge callback records/fixtures per lifecycle without leaving sensitive data in OAST services.

### 9.2. Valid and Invalid Conclusions

| Observation | Reasonable conclusion |
|---|---|
| `202` response, no callback in 10s | No callback seen in 10s window; **does not prove** zero outbound traffic |
| DNS callback matching nonce in window | Correlated name resolution signal; verify source and meaning |
| HTTP callback matching nonce from egress proxy | Request reached listener via egress; inspect call path and policy |
| Three HTTP callbacks sharing nonce | Likely retries; check event timestamps/headers rather than counting three flaws |
| Callback arrives after test closed | Preserve late evidence; update status via process without misattributing runs |

## 10. Handling False Positives per Mechanism

### 10.1. Response-Based False Positives

**Scenario:** scanner sends unusual input, server returns `500`; alert labeled "SQL injection."

**Verification steps:**

1. Did the request reach the right controller and login session?
2. Did the baseline fail similarly without changing input?
3. Does the body hold real query-error details or just a generic error?
4. Is there evidence in code/test logs proving input entered unparameterized SQL?
5. Does behavior change across input types, or did invalid format merely crash validation?
6. Can a regression test verify safe input handling without running dangerous payloads?

**Classification:** if only a validation bug is confirmed, it may be an **error-handling bug** rather than the alleged SQL injection. Do not mark false positive and ignore the 500 if stability or info-disclosure issues remain.

### 10.2. Time-Based False Positives

**Scenario:** one request took 4 seconds while others ran normally.

**Checks:** client/proxy timeouts, cold starts, connection reuse, DB load, retries, rate limits; run interleaved control/candidate pairs; compare medians/distributions rather than outliers. If signals are unstable or test conditions non-reproducible, mark `INCONCLUSIVE` instead of forcing `CONFIRMED`.

### 10.3. OOB False Positives

**Scenario:** OAST logs a DNS lookup after a URL appeared in a request.

**Distinguish:**

- Did the app server process the URL, or did a proxy/WAF/link previewer inspect it?
- Does the nonce belong exclusively to the current probe?
- Did DNS come from a shared resolver?
- Was the HTTP callback generated by legitimate app functionality?
- Did the listener log a stale test from a prior run or different environment?
- Does outbound blocking stop traffic post-DNS or restrict HTTP to an allowlist?

**Never conclude data exfiltration or server-side code execution from a DNS lookup alone.** To verify risk, evaluate privilege/destination bounds, how the URL is consumed, execution mechanisms, and impact in an authorized environment.

### 10.4. Quick Triage Matrix

| Signal | Alternative cause worth checking | Additional verification |
|---|---|---|
| `200` with marker in body | Valid reflection/encoding | Check context, DOM, output policy |
| `500` on abnormal input | Parse/validation/backend outage | Compare baseline, error traces/logs, SAST code path |
| Response holds other tenant's data | Test identity holds valid membership/sharing | Verify policy, token, fixture owner/tenant |
| Request >2s slower | GC, DB contention, WAF, retries | Interleaved A/B, telemetry, and adequate samples |
| DNS callback with matching nonce | DNS prefetch, link scanner, shared resolver | Correlate request, source, processing path |
| HTTP callback with matching nonce | Legitimate webhook/preview feature | Verify threat model, egress, and authorization |
| No OOB observed | Egress blocked, job didn't run, window too short | Test listener/egress and queues; never assume secure |
| ZAP missed endpoint | Missing crawler/auth/route coverage | Add context, OpenAPI, or dedicated API tests |

## 11. OWASP ZAP: Choosing Passive, Active, and OAST Properly

**OWASP ZAP** is a popular DAST tool offering proxy, spider, passive scanner, active scanner, and extensions depending on version/add-ons. Distinguish modes because they yield different types of evidence:

| Mode / capability | How it works | Suited for |
|---|---|---|
| **Proxy/manual exploration** | Observes and logs tester- or browser-generated traffic | Understanding login flows, state, endpoints |
| **Spider / AJAX spider** | Finds paths in the app per crawler capabilities | Expanding coverage; needs proper auth/context |
| **Passive scan** | Checks observed traffic without actively injecting attack probes from passive rules | Headers, cookies, info leaks, response configs |
| **Active scan** | Sends input variations per policy to discovered endpoints | Some injections/misconfigs; can cause side effects |
| **API import** | Loads OpenAPI/GraphQL or supported API definitions | API paths invisible to UI crawlers |
| **OAST add-on/integration** | Monitors callbacks per configured provider and supporting scan rules | Blind OOB detections when infra is enabled |
| **Scripts / authenticated tests** | Maintains sessions and executes use-case actions | Login flows, roles, tenants, and business logic |

Feature names, add-ons, and OAST support **depend on ZAP version and configuration**. Never assume installing ZAP enables catching all blind SSRF/XXE out of the box or includes a working OAST listener automatically.

### 11.1. Why Baseline Scan 0 Alerts Is Not Enough

Common ZAP baseline modes emphasize **passive** checks along crawler-observed paths. That does not mean full execution of:

- Time-based inference on authenticated endpoints.
- OAST with callback listeners/scan rules.
- Owner/tenant authorization (BOLA/IDOR) across multiple users.
- Multi-step business workflows or asynchronous jobs.
- API paths unreached by crawling/importing.

Thus, **"ZAP baseline: 0 alerts" is a tightly scoped outcome**, not a certificate that the app is vulnerability-free.

### 11.2. Confirming Login State Before Active Scanning

A context with valid endpoints yet an expired session turns every request into `401` or a login redirect. The scanner reports few alerts, yet that reflects **missing coverage**, not strong security.

Before scanning:

1. Verify authenticated URLs return expected identity rather than tokens/cookies.
2. Configure accurate logged-in/logged-out indicators.
3. Separate viewer/admin users and tenants A/B if testing authorization.
4. Exclude destructive paths or out-of-scope production integrations.
5. Tune rates, retries/timeouts, and policies to fit the test system.
6. Log the list of URLs/methods actually tested, skipped routes, and errors.
7. Run a positive test proving the scanner entered the real API; avoid running an entire scan anonymously and reporting PASS.

### 11.3. Choosing Wait Times for Asynchronous Probes

If OAST or post-response background work is involved, the pipeline must wait within a **bounded window** and poll listener status. Avoid unbounded sleeps in CI; equally avoid 0-second waits leading to false missed detections. Separate:

- Test execution completed.
- Callback observation window completed.
- Correlation evidence reviewed.
- Security finding confirmed or inconclusive.

## 12. Combining SAST with the Three DAST Mechanisms to Verify Root Cause

SAST such as **Semgrep** or **CodeQL** helps trace code generating DAST signals; DAST verifies whether that codepath is observable in the deployed build.

| Dynamic observation | Question SAST should help answer | Risk of misinference |
|---|---|---|
| Response contains DB error | Is raw SQL built from request? Are bind parameters right? | `500` might be another bug |
| Response leaks tenant data | Where do controller/service/repository check owner/tenant? | `authenticated()` is not object authorization |
| Timing varies with input | Which operation depends on input? Locks, query cost, or branching? | Latency may be load/network |
| DNS/HTTP callback from preview | Which HTTP client/queue/worker receives input URL? Allowlist, redirect, egress? | Callback may be legitimate feature |
| No OOB seen in scanner | Does code have an outbound sink blocked by egress or unqueued worker? | Zero callbacks do not prove code is safe |
| ZAP failed to scan admin API | Is the route properly protected, and is auth context viable? | Missing coverage mistaken for pass |

### 12.1. Example: Verifying SSRF Without Relying on Exploits

Suppose Java code reads:

```java
record PreviewRequest(String url) {}

@PostMapping("/api/previews")
ResponseEntity<Void> create(@RequestBody PreviewRequest request) {
    previewService.schedule(request.url());
    return ResponseEntity.accepted().build();
}
```

This is only the **entry point**, not yet showing SSRF. Trace further:

- Does `PreviewService.schedule` only store the URL or initiate a connection?
- Which background worker executes? Are there retries/redirects?
- Which domains/schemes does policy permit, and how are DNS/IP checks performed?
- Are loopback, link-local, internal networks, and metadata endpoints blocked by design?
- Does the caller's role allow scheduling previews for arbitrary URLs?
- Is an OAST callback from the app **behavior inside policy** or crossing boundaries?

Only when source→sink exists alongside insufficient policy is there basis for a meaningful finding. Fix at the **architecturally right control point**: URL allowlists where applicable, scheme/host/IP checks post-DNS resolution and across redirects, authorization checks, and egress firewalls/proxies. Never trust a single URL regex or initial DNS lookup alone due to redirects and DNS rebinding.

### 12.2. Adding Code-Level Regression Tests

One way to reduce reliance on timing/OAST is **unit/integration tests with mock HTTP clients**:

- Supply policy-valid and invalid inputs.
- Assert the client **is not invoked** for off-allowlist URLs or missing privileges.
- Test redirects or resolved destinations per configured enforcement.
- Test that HTTP clients handle synthetic OAST URLs via spies/mocks without network calls.
- Follow with limited staging tests against an OOB listener to verify wiring and outbound policy end-to-end.

Unit tests alone do not prove production networks are right; live callbacks alone do not prove all inputs are checked. **The two layers reinforce each other.**

## 13. Integrating Response, Timing, and OAST Checks into CI/CD

DAST can affect system state, so pipelines must constrain environments, privileges, resources, and runtimes.

```mermaid
flowchart TD
    A["Build + SAST\nSemgrep / CodeQL"] --> B["Deploy isolated preview/staging"]
    B --> C["Seed synthetic data,\ntest accounts/tenants"]
    C --> D["Smoke test\nright auth, endpoints, build"]
    D --> E["Response-based tests\npositive + negative"]
    D --> F["Timing tests\nA/B within budget"]
    D --> G["OAST tests\nnonce + authorized listener"]
    E --> H["Triage findings\nand coverage"]
    F --> H
    G --> H
    H --> I["Quality gate\nverified / inconclusive / not run"]
    I --> J["Cleanup tokens, fixtures,\nlistener records"]
```

### 13.1. Risk-Tiered Execution Policy

| Task | When to run | Required controls |
|---|---|---|
| Passive ZAP / response checks | Every PR or preview environment where feasible | Scan scope, auth, redacted artifacts |
| Light active scan on sandbox APIs | PR/release depending on budget and authorization | Rate limits, non-destructive paths, dedicated accounts |
| Time-based tests | Scheduled jobs or pipelines with stable budgets | Sample budget, noise thresholds, stop conditions |
| OAST tests | Environments with valid listener/egress and matching rules | Unique nonces, observation window, callback policy |
| Multi-role/tenant workflows | Key pull requests or regression suites | Fixtures with owners/tenants, positive/negative cases |
| Combined SAST + DAST | Everywhere findings can map back to code | Commit/build mapping, triage, and traces |

Never run active DAST infinitely in loops trying to "force finding bugs," especially where servers have resource caps or side effects. Design jobs with **stop points and cleanup ownership**.

### 13.2. Separate Four Decision Statuses

| Status | Meaning | Eligible for PASS? |
|---|---|---|
| `PASS` | Case ran under proper conditions without violating defined expectations | Yes, for that exact case/scope |
| `FAIL_CONFIRMED` | Violation verified per policy and control samples | No; requires fix or approved exception |
| `INCONCLUSIVE` | Noisy signal, insufficient samples, listener failure, or unclear root cause | No; needs clarification |
| `NOT_RUN` | Scanner missed route, lacked auth, job skipped, or out of scope | No; must log coverage gap |

**Quality gates must never treat `INCONCLUSIVE` or `NOT_RUN` as PASS.** A run with zero findings yet missing an OAST listener or holding an expired token cannot report "fully tested."

### 13.3. Verify the Listener Itself Before Using OOB Results

If the listener breaks, every OOB test shows "no callback." A mandatory check is a **canary callback** from an authorized test client independent of the application request. This proves the listener captures events during the test window, **though not that** the app's egress path works.

Before gating on OOB:

1. Confirm authorization and DNS/HTTP listener configuration.
2. Generate a nonce and send a dedicated canary callback from the test runner.
3. Verify the canary appears in logs promptly.
4. Run app tests using a distinct nonce.
5. Wait out the observation window; separate app non-callbacks from infra failures.
6. Deduplicate retries and flag "late callbacks" if needed.
7. Purge associated records per retention policy.

Never let a canary masquerade as an application callback; separate `origin=runner` from `origin=application/egress` in metadata.

### 13.4. Structured DAST Report

```yaml
scan:
  service: preview-api
  environment: staging
  buildId: preview-build-427
  scanner: "ZAP + organization API tests"
  scanMode: "authorized test environment"
  scope: ["/api/previews", "/api/orders/**"]
  authentication: "qa users supplied; no production secrets"

tests:
  - id: RESP-TEN-01
    mode: response-based
    baseline: "Alpha user can read Alpha object"
    candidate: "Alpha user requests Beta object"
    expected: "Denied; no Beta data disclosed"
    status: PASS
    evidence: "redacted/RESP-TEN-01.json"

  - id: TIME-01
    mode: time-based
    controlSamples: 8
    candidateSamples: 8
    conclusion: "Insufficient separation after controlling for load"
    status: INCONCLUSIVE

  - id: OOB-SSR-03
    mode: out-of-band
    correlationId: "ci-427:OOB-SSR-03:7f9c2"
    listenerHealth: PASS
    observed: "DNS and HTTP callback"
    securityConclusion: "External preview permitted; SSRF not established"
    status: PASS
    evidence: "redacted/OOB-SSR-03.json"

coverage:
  skippedEndpoints: []
  limitations: ["Only approved test identities and fixtures"]
```

This is an **illustrative record**; statuses do not represent actual tool output. In real reports, populate only evidenced values, and log parser errors, timeouts, unfinished callbacks, and test login failures.

## 14. Three Case Studies on Inference and Verification

### Case A — Status 500 After Changing Input

**Context:** Search API returns 200 for normal names yet 500 on special characters. Scanner flags "possible SQL injection."

**Reading:** this is a **response-based anomaly**, not proof of injection. Run controls with synthetic data, verify route/session, inspect staging logs and the source repository. If purely a parse error, reclassify as an input-handling bug; if raw SQL concatenates user data into queries, fix with parameterization and verify via regression. An initial warning can be a **true positive for a different root cause**, or a **false positive for the SQL injection claim specifically**.

### Case B — Erratic Response Times

**Context:** candidate B shows one 2500 ms sample; others range 100–400 ms. Control A also spikes to 2300 ms occasionally.

**Reading:** signals do not separate the two groups. Inspect queues/GC/DB load, synchronize timers, run interleaved batches within budget; if unstable, hold at `INCONCLUSIVE`. Never send unbounded requests or try to "force" delays past thresholds to manufacture findings.

### Case C — DNS Callback While Testing Preview URL

**Context:** preview API returns 202; listener records DNS with matching nonce yet zero HTTP. Tool reports "possible blind SSRF."

**Reading:** DNS proves resolution tied to the nonce, insufficient to prove fetching or accessing forbidden resources. Inspect DNS resolvers, WAF/link previewers, egress rules, queues/workers, input handling, and legitimate preview functionality. If fetching only policy-permitted domains, there may be no breach; if untrusted URLs drive the backend toward prohibited targets, log evidence, fix URL/egress policies, and retest. Never escalate conclusions automatically to exfiltration or remote code execution.

## 15. Practice Exercises

### Exercise 1 — Which Signal Is Stronger?

Three results from one endpoint:

```text
R1: HTTP 500 on special-character input; baseline HTTP 200.
R2: HTTP 500 only occasionally; baseline also hits HTTP 500 sometimes.
R3: Consistent HTTP 500; staging logs show query concatenating user input.
```

**Question:** rank evidence strength for suspected injection.

**Hint:** R3 is strongest thanks to code/log corroboration of root cause. R1 is a signal to investigate; R2 likely stems from noise. All three still require checking sinks, rules, and policies—never equating 500 with successful exploitation.

### Exercise 2 — Distinguishing Abnormal Timing

Given two synthetic sample sets:

```text
A: 180, 210, 200, 190, 205, 195
B: 2200, 2150, 2300, 2180, 2230, 2210
```

**Task:** compute approximate medians, state what can and cannot be concluded, and propose at least three noise checks.

**Hint:** A's median is ~197.5 ms, B's is ~2205 ms; consistent separation worth verifying. Insufficient to prove injection; check whether requests differ by only one variable, response status and content, backend state, warm-up, and processing logs.

### Exercise 3 — OOB DNS Without HTTP

An SSRF probe with a unique nonce logs a DNS event at OAST from a shared resolver without HTTP. ZAP assigns high severity.

**Question:** can we conclude the server fetched a forbidden URL? What extra evidence is needed?

**Hint:** not yet. Verify token/correlation, DNS origin, whether URL functionality is legitimate, HTTP egress policy, redirects, worker/job execution, and code review/SAST findings. Mark `INCONCLUSIVE` or appropriate status post-check; never use DNS alone to claim data exfiltration.

### Exercise 4 — Callback Arriving Too Late

The pipeline listens for 10 seconds then marks PASS, yet the listener sees a callback 30 seconds later from a queue worker.

**Task:** redesign correlation and CI status handling.

**Hint:** widen observation window to match SLAs within budget, preserve per-run/case nonces, handle late callbacks, check listener health, and avoid marking PASS when windows are inadequate. If PRs cannot wait long enough, move tests to scheduled jobs and document coverage gaps.

### Exercise 5 — Why Is ZAP Baseline 0 Alerts Insufficient?

An app has token-protected admin APIs, SQL search, and background webhooks. Baseline scan crawled only the login page.

**Task:** plan additions for login context, OpenAPI/route import, multi-role/tenant API tests, SAST source-to-sink, and OOB listeners where authorized. Describe preconditions before enabling active scans and how to limit side effects.

### Exercise 6 — Triaging a False Positive

An endpoint emits an HTTP callback to a test URL, yet the feature is `sendWebhookTest` restricted to admins.

**Question:** does the callback prove SSRF? If not, which policies need checking?

**Hint:** the callback is **expected feature behavior**; evaluate authorization, URL allowlists, redirect/DNS resolution, network egress, tenant scope, and data controls. If policy is bypassed, that may be a finding; if all checks hold, a callback alone is not SSRF evidence.

## 16. Checklist Before Concluding a DAST Finding

- [ ] Confirmed app, build, environment, endpoint, HTTP method, and testing authorization are in scope.
- [ ] Established baseline with identical identity/data; separated abnormal responses from auth failures.
- [ ] Prepared positive and negative controls without relying solely on one status code.
- [ ] For response-based, compared stable fields and inspected real data/side effects.
- [ ] Never equated HTTP 500 automatically with SQL injection or input reflection with XSS.
- [ ] For time-based, defined timing metric, warmed up, and took interleaved control samples.
- [ ] Controlled noise from network, GC, database, cache, WAF, rate limits, and retries.
- [ ] Configured frequency budgets, timeouts, and stop conditions to protect test systems.
- [ ] For OOB, verified listener is under authorized control and tested via canary.
- [ ] Assigned unique nonces/correlation IDs, observation windows, and redacted logs per OOB probe.
- [ ] Distinguished DNS lookups, HTTP callbacks, and valid app behavior; avoided inferring exfiltration/RCE.
- [ ] Separated callbacks from the app, proxies, link previews, or scanners.
- [ ] For async flows, accounted for queues, retries, late callbacks, and CI termination rules.
- [ ] Understood whether ZAP ran passive, active, or OAST add-ons and actual crawler/auth scope.
- [ ] Checked SAST via Semgrep/CodeQL to trace source, sink, sanitizer, and access control when needed.
- [ ] Distinguished `CONFIRMED`, `FALSE_POSITIVE`, `INCONCLUSIVE`, `NOT_RUN`, or coverage gaps.
- [ ] Saved security results, scope, and test quality separately without treating `0 findings` as comprehensive proof.
- [ ] Evidence contains no passwords, bearer tokens, cookies, PII, or real customer info.
- [ ] Cleaned up test accounts, synthetic data, and callback logs per approved lifecycle.

**Conclusion:** **Response-based** checks leverage differences in responses and states; **time-based** checks measure controlled timing deltas; **OAST** observes events outside the original HTTP channel. All three generate **indirect evidence** of application behavior, not automated proofs of every vulnerability. In DevSecOps, value comes from sound hypotheses, trustworthy baselines and controls, ruling out confounders, governing test permissions and data, and combining SAST and DAST to pinpoint root causes and maintain CI/CD regressions.

## Further Reading

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web application test design, evidence verification, and boundaries.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, passive/active scan, authentication, automation, and add-ons.
- [OWASP ZAP — OAST Support](https://www.zaproxy.org/docs/desktop/addons/oast-support/) — out-of-band capabilities varying by version/add-on.
- [OWASP Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — URL constraints, DNS/IP checks, redirects, and egress controls.
- [OWASP Testing Guide — Testing for SQL Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/05-Testing_for_SQL_Injection) — injection testing model and observation interpretation.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — source code analysis, taint/dataflow, and verifying DAST-suggested sources/sinks.
