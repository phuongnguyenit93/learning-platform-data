# SSRF and controlling outbound destinations during verification

## 1. Context: when an application sends requests on behalf of users

An API offers a "link preview" feature: a user enters a URL, the server fetches the content, and extracts a title and thumbnail. Another application accepts a customer webhook URL, or retrieves a document from a client-supplied address. Functionally, the server **actively initiates outbound HTTP connections**. If the URL or destination can be steered beyond policy, the server risks acting as a proxy sending requests to systems ordinary users cannot access.

This is the **SSRF — Server-Side Request Forgery** risk class: untrusted data influences the destination or manner in which the server issues a server-side request. Potential impact depends on what networks the server can reach, credentials it attaches automatically, redirect policies, name resolution behavior, and permissions of downstream services.

This lesson belongs to the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module. The module's goal is distinguishing **SAST** (source inspection using Semgrep, CodeQL) from **DAST** (testing running apps with OWASP ZAP or API tests), reading/verifying findings, handling false positives and misses, and integrating checks into CI/CD. Here, the central challenge is not merely "finding SSRF," but **verifying SSRF without turning the test itself into an out-of-scope request**.

### Learning outcomes

After this lesson, you can:

1. Identify the **untrusted input → URI/URL construction → HTTP client → network destination** flow and explain the SSRF trust boundary.
2. Distinguish **allowed destinations**, **prohibited destinations**, and **unevaluated destinations** based on application policy rather than URL syntax alone.
3. Construct a test on **authorized staging**, using a testing-team-owned callback endpoint, synthetic accounts, and cleanable data.
4. Explain how **DNS, IPv4/IPv6, redirects, URL parsers, proxies, egress policies, and auto-attached credentials** affect destination control.
5. Read Semgrep/CodeQL or ZAP findings, separating proof that the server made an outbound call from proof that it called an **unauthorized destination**.
6. Design defense-in-depth controls: allowlist-based API design, destination-restricted HTTP clients, default-deny outbound networking, logging, and regression tests.
7. Integrate SSRF checks into CI/CD and accurately report **false positives, false negatives, coverage gaps, and scan safety events**.

## 2. The SSRF model: what does the input control?

An endpoint prone to SSRF may accept `url`, `callback`, `image`, `avatar`, `document`, `feed`, or `redirect`. Those parameter names **do not prove** a vulnerability on their own; you must check whether the value reaches a server-side network call and can violate policy.

```mermaid
flowchart LR
    U["User / partner"] -->|User-chosen URL or parameter| A["Controller / worker"]
    A --> V["URL processing, policy, DNS"]
    V --> H["Server-side HTTP client"]
    H --> E["Permitted destination"]
    H -. "If control missing" .-> N["Out-of-scope, internal, or sensitive destination"]
    E --> R["Result returned to app"]
    N -. "Potential impact" .-> R
```

An untrusted **source** may be:

- HTTP query/body parameters, user-entered URLs.
- Data stored in a database that originally came from a user; this can cause **delayed** SSRF when a worker reads it later.
- Webhook URLs configured by an integration partner.
- Values from message queues, partner-imported config files, or fetched documents.
- URLs extracted from HTML, PDFs, XML, or image metadata during a workflow.

A **sink** to inspect is any operation opening a connection: HTTP clients, download helpers, webhook senders, image fetchers, URL preview services, or equivalents. Looking only for names like `fetch` or `get` is insufficient; verify **whether the call opens a real network connection** and where the target comes from.

### 2.1. Three core questions

1. **Who decides the destination?** Does the user supply the full URL, select from a server-managed catalog, or provide only an ID?
2. **Where can the server reach?** Only approved external domains, internal staging networks, infrastructure/metadata services, or via a proxy with different network access?
3. **What does the server do with the result?** Return content to the caller, log it, store a file, process a webhook, or only confirm success?

Only combining all three answers determines risk severity. A request to a **team-authorized** callback host may represent expected behavior, whereas the same mechanism pointed at sensitive systems outside the allowlist must be prevented.

## 3. How does SSRF differ from open redirect or simple validation errors?

| Situation | Who actually sends the request | Primary risk | Verification evidence |
|---|---|---|---|
| **SSRF** | Application server or worker. | Sending requests from the server's network/privileges to unauthorized targets. | Outbound request from app to test target correlated against policy. |
| **Open redirect** | Typically browser/client following `Location`. | Steering users to an unintended page; may chain with other flaws. | Redirect response and client behavior; does not prove server outbound call. |
| **Client-side fetch** | Browser sends request directly. | CORS, data leaks/tracking, and browser-side concerns. | Browser network trace; not SSRF if server makes no request. |
| **Input validation error** | Possibly no network request made. | Malformed or illogical data. | Status or parser error; does not prove SSRF risk. |
| **Server calls valid domain** | Server, to a policy-approved destination. | Normal feature; still check side effects and data handling. | Callback/HTTP history matching allowlist and contract. |

**Never label an endpoint SSRF simply because it accepts a URL.** If the server merely stores the string and never fetches it, no sink is proven. Conversely, if a worker runs minutes later to fetch the saved URL, a scanner watching only the immediate HTTP response will miss it.

### 3.1. SSRF may or may not return response contents

**Response-based:** the app retrieves content from the destination and returns part of it to the client. This signal is easier to observe, though easily confused with cached or mocked data.

**Blind/out-of-band:** the app sends an outbound request without returning content/details to the client. Here, checking a **tester-owned callback service** and egress logs confirms connectivity rather than guessing from HTTP status alone.

Callback outcomes must be interpreted carefully: **an outbound request does not mean the server read internal resources, and not every outbound request violates policy**.

## 4. Define the allowed-destination policy first

No single list of "safe URLs" fits every service. A public link-preview app differs from an integration calling one partner, and from an internal service pulling files from object storage.

### 4.1. Three destination design patterns

| Design | Example | Recommendation |
|---|---|---|
| **No user-supplied URL needed** | User picks `sourceId` from a list. | Best: server maps ID to a fixed operator-managed endpoint. |
| **Approved host/partner list** | Webhooks to owned or verified partner domains. | Exact allowlist plus redirect, DNS, and egress controls; change management. |
| **Flexible public URL fetching** | Previewing arbitrary user-submitted external pages. | Higher risk; needs dedicated egress proxy/sandbox, protocol, port, DNS, IP, redirect, and load caps. |

In the safest model, users **never decide hostname, scheme, or port**. They simply choose a resource within the permitted business domain.

### 4.2. Defining allowlists along trust boundaries

Suppose the team owns two staging services:

```text
catalog.staging.example.test   -> catalog service controlled by the team
callbacks.staging.example.test -> collector owned by the testing team
```

In a test plan, these two hosts serve distinct roles:

- `catalog.staging.example.test`: where the app is legitimately permitted to fetch catalog items.
- `callbacks.staging.example.test`: an endpoint **permitted solely during testing** to log outbound requests using synthetic markers.

A testing-team domain **does not automatically become a valid production target**. Production allowlists and test allowlists must stay separate and environment-configured.

## 5. Designing a safe SSRF verification test

### 5.1. Objective and proof boundaries

A staging test can ask:

> "When the API receives a client-controlled URL, does the server open an HTTP connection to the **authorized collector**? If that collector lies outside the feature's policy, is the request blocked at the application or network layer?"

Tests **never need** to probe server localhost, internal address ranges, infrastructure metadata services, admin ports, or external third-party resources. Those targets may hold sensitive data or trigger side effects and are unnecessary to prove that the feature mishandles URL policy.

### 5.2. Preparing a team-owned collector

A safe **callback collector** in staging should have:

- Hostname and TLS certificate owned and approved by the testing team.
- Only one or a few explicit test paths, such as `/ssrf-observe/{caseId}`.
- No forwarding to external systems; **never act as an open proxy**.
- No real secrets/tokens required; accept only synthetic markers/scan IDs.
- Logging of timestamp, method, test ID, and connection source where appropriate; **redact credentials and personal data**.
- Request caps, duration limits, retention limits, and log access restrictions.
- Correlation capability against application, gateway, and egress firewall logs.

Keep a separate mapping between `caseId` and test scenarios rather than placing tokens or user emails in URLs. Collector DNS/routing must also stay inside the **permitted network** so the test never generates out-of-scope traffic.

### 5.3. Eight-step workflow

1. **Verify test authorization:** staging app, endpoint, collector, responsible owner, time window, and load limits.
2. **Define the policy:** which targets are allowed for this feature; is the collector an allowed target or intentionally **disallowed** under test config?
3. **Prepare synthetic data:** test accounts, non-secret random markers, `caseId`, fixtures triggering no real payments or emails.
4. **Record baseline:** send a valid request to an approved target to verify both app and collector work before testing forbidden cases.
5. **Run controlled test requests:** use only team-owned callback URLs; never feed arbitrary host lists.
6. **Correlate multiple sources:** API HTTP responses, collector logs, HTTP client/worker logs, and egress policies; determine where allow/deny occurred.
7. **Classify:** compliant with policy, verified SSRF, insufficient evidence, coverage gap, or test-infra failure.
8. **Remediate and regression-test:** fix target selection/validation/egress, then re-run the same case on staging.

```mermaid
flowchart TD
    A["Destination policy + staging approval"] --> B["Team-owned collector + synthetic marker"]
    B --> C["Approved-destination baseline"]
    C --> D["Test request per case"]
    D --> E["Inspect API, collector, app, and egress logs"]
    E --> F{"Out-of-policy outbound?"}
    F -- "Yes" --> G["Verified SSRF policy violation"]
    F -- "No" --> H["Verify expected deny and cause"]
    F -- "Unclear" --> I["Needs review / coverage gap"]
    G --> J["Fix code + egress + regression"]
    H --> J
    I --> J
```

### 5.4. Never equate a successful callback with full exploitation

| Observation | What is proven | What is **not** proven |
|---|---|---|
| Collector receives request with matching `caseId`. | Some actor sent a request to the collector. | That the actor was definitely the app under test; that the request violated policy; or that internal networks are reachable. |
| API returns `200 OK`. | Initial request succeeded. | That the server fetched the URL; it might only queue it or return cached body. |
| Collector receives no request. | No callback observed in measurement window. | That SSRF is absent; worker may be delayed, egress blocked it, or collector logging failed. |
| Firewall logs `DENY`. | A connection was blocked by network policy. | That app URL validation worked; it may solely be defense-in-depth. |
| Collector response reflected by API. | Data flow likely crossed HTTP client back into API. | That the app can read arbitrary other resources; policy bounds still apply. |

In reports, always state **test conditions**, especially whether the collector was on the feature's allowlist or only authorized for testing.

## 6. Java/Spring example: suspect source → sink path

The snippet below **intentionally lacks destination checks** to illustrate an SAST review point. Never deploy it as an endpoint:

```java
@RestController
class PreviewController {
    private final RestTemplate restTemplate = new RestTemplate();

    @GetMapping("/api/preview")
    String preview(@RequestParam String url) {
        // DANGEROUS: user parameter dictates server-side HTTP destination.
        return restTemplate.getForObject(url, String.class);
    }
}
```

Data flow:

```text
GET /api/preview?url=...
      |
      v
@RequestParam String url            (client-chosen source)
      |
      v
RestTemplate.getForObject(url, ...) (sink creating server-side request)
      |
      v
DNS / proxy / network / remote host (trust boundary)
```

The risk does not lie in `RestTemplate` itself, but in **leaving the URL unbound to valid targets**. In other apps, sinks might be `WebClient`, `RestClient`, `HttpClient`, file-fetch SDKs, or internal wrappers.

### 6.1. Better design: server chooses a fixed endpoint

If business logic only fetches catalog info, do not let users supply URLs:

```java
@RestController
class CatalogPreviewController {
    // Base URL managed by server per approved staging/prod config.
    private final RestClient catalogClient = RestClient.builder()
        .baseUrl("https://catalog.staging.example.test")
        .build();

    @GetMapping("/api/catalog-preview")
    String preview(@RequestParam String itemId) {
        if (!itemId.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid item ID");
        }
        return catalogClient.get()
            .uri("/items/{id}", itemId)
            .retrieve()
            .body(String.class);
    }
}
```

This snippet illustrates **not letting users choose scheme/host/port**, and substituting path variables via a URI builder rather than concatenating arbitrary URLs. It is **not a complete production system**: you still need client configuration, timeouts, response size limits, redirect policies, DNS/egress controls, and proper error handling; verify Spring version support for `RestClient` (e.g., Spring Framework 6.1+).

Even with a fixed base URL, an HTTP client **automatically following redirects** to another host can break intended boundaries without redirect and egress controls. Coordinate checks across client, resolver, and infrastructure layers.

### 6.2. When business logic genuinely requires flexible URLs

You cannot simply write:

```java
// Illustrates INSUFFICIENT validation; never use as real defense:
if (url.startsWith("https://")) {
    fetch(url);
}
```

An `https://` prefix reveals nothing about whether the target hostname is permitted, what IP it resolves to, where redirects lead, or which proxy carries outbound traffic. Flexible-URL features must govern the entire **URI parsing → DNS resolution → connection → redirect → response handling** chain.

## 7. Easily misunderstood validation details

### 7.1. URL parsing must have one consistent interpretation

When accepting user-chosen URLs, use a **reliable URI parser and dedicated policy**, never arbitrary string splitting. Check:

| Component | Risk if ignored | Control direction |
|---|---|---|
| Scheme | URL may target unexpected protocols. | Permit only strictly needed schemes, typically `https`. |
| Host | Lookalike domains or differences via encoding/case. | Normalize host reliably and match **exact full name**. |
| Port | Non-standard services or disallowed internal ports. | Permit only approved ports. |
| Userinfo | Parsing confusion between host and credentials before `@`. | Reject URLs containing userinfo if unneeded. |
| IPv4/IPv6 | Loopback, link-local, private, multicast, or special-use ranges. | Inspect actual addresses across all supported IP families. |
| Path/query | Can hit side-effecting endpoints or leak secrets in URLs. | Restrict endpoints, normalize, and strip sensitive data. |
| Redirect | Initial target valid yet redirects elsewhere. | Disable auto-redirects by default or revalidate every hop. |
| DNS resolution | Valid hostname resolves to banned IP or changes over time. | Bind IP checks directly to connection; enforce independent egress controls. |

**Never check only whether a string contains an allowed domain.** Substring matching or `endsWith("example.test")` without strict DNS label boundaries can accept domains outside your organization. If subdomains are permitted, enforce label delimiters, manage subdomain takeover, and verify DNS ownership. When only two hosts are needed, prefer **exact hostname matching** after safe normalization.

### 7.2. DNS turns URL validation into a time-sensitive check

When an app accepts a hostname:

1. Parser extracts hostname from URL.
2. Resolver returns one or more `A`/`AAAA` records, possibly via `CNAME`.
3. HTTP client picks an address to open the socket.
4. A later request or redirect may re-resolve the hostname.

If code checks an IP once and the client **re-resolves at connect time**, the verified address may no longer match the actual target. This issue is commonly known as **DNS rebinding / TOCTOU (time-of-check–time-of-use)**.

Therefore, "resolve then check IP" in app code **is insufficient** unless bound directly to the actual socket connection. Architectural options to consider:

- HTTP client/resolver checks the **exact address actually used** at connection time.
- Never allow hostname/IP changes post-check without re-applying policy.
- Route through an **egress proxy/gateway** enforcing managed hostname/IP allowlists per request/hop.
- Use firewall/network policies blocking disallowed subnets even if the application layer fails.
- Inspect both IPv4 and IPv6, including mapped/translated addresses.

Test using **team-owned DNS fixtures** or unit/integration resolver mocks; never use external systems to probe network bypasses.

### 7.3. IP address validation must reflect the environment

Categories commonly blocked for public-URL fetchers:

- Loopback and host-local addresses.
- Link-local and infrastructure/metadata addresses.
- Private/internal ranges and management subnets.
- Multicast, unspecified, reserved, and other special-use ranges.
- IPv6 variants and mapped/translated representations, depending on network stack.

However, if an application **intentionally** calls a team-managed private service, blocking all private IPs breaks the feature. In that case, enforce **exact service/address allowlists paired with dedicated egress rules**, rather than opening the entire private address space.

### 7.4. Redirects change the meaning of "destination"

An allowlisted URL can return a redirect to another address. If an HTTP client auto-follows redirects, **checking the initial URL does not cover subsequent hops**. Defensive pattern:

1. Disable auto-follow redirects when unnecessary.
2. If redirects are required, cap hop counts and re-apply **the exact same policy** to every hop URL.
3. Forbid redirects switching to disallowed schemes, hosts, ports, IP ranges, or routes.
4. Never automatically forward tokens, cookies, API keys, or sensitive headers to a new host.
5. Log approved destinations without leaking secrets.

An **open redirect** at an allowlisted partner can affect SSRF in a consuming app that blindly follows redirects. The two issues are distinct, yet can interact in practice.

## 8. Egress policy as an independent control layer

In-code URL validation is one layer; **outbound network policy** is another. A system can validate cleanly in one service yet introduce a new library or worker opening sockets outside the validator. Network egress limits blast radius even when application code errs.

```mermaid
flowchart LR
    I["URL or resource ID"] --> V["Application policy"]
    V --> C["HTTP client with redirect/DNS policy"]
    C --> E["Egress proxy / firewall / network policy"]
    E -- "Allow" --> A["Approved destination"]
    E -- "Deny" --> L["Deny log + metric, zero outbound"]
```

### 8.1. Control layers

| Layer | Risk reduction | What it does not solve alone |
|---|---|---|
| API contract | Do not accept arbitrary URLs; pick fixed IDs/targets. | Other endpoints/workers may still issue HTTP requests. |
| Application | Strict URI parsing, allowlists, redirect/DNS policy. | Mismatch between checked IP and connected IP; library bypasses. |
| HTTP client | Timeouts, hop caps, body size limits, transport, headers. | Host/container network routes may remain overly broad. |
| Egress proxy | Centralized domain/destination enforcement and policy logging. | Needs accurate parser, DNS, TLS, and trust configuration. |
| Firewall/K8s network policy/VPC controls | Restrict destination IPs/ports and network segments. | Cannot always inspect domain names/paths or business rights. |
| Credentials/IAM | Omit unnecessary tokens or infrastructure roles from workers. | Does not prevent misdirected requests if network path exists. |
| Observability | Record allow/deny decisions and request correlation. | Logging does not block; logs themselves require data protection. |

A dedicated service handling flexible URL previews should run with **restricted network access and isolated resources**, never sharing the same network namespace or IAM role as APIs accessing core databases or admin planes.

### 8.2. Do not rely solely on an inbound WAF

An inbound WAF filters incoming requests to the app, whereas SSRF concerns **outbound connections initiated by the app**. An inbound WAF does not govern outbound targets, and queue workers often run completely outside inbound WAF paths. Enforce egress policy where sockets actually open or through a managed egress proxy.

### 8.3. Governing outbound proxies

If an HTTP client uses an upstream corporate proxy, the target **the proxy connects to** may differ from what the app resolves locally. Design must clarify:

- Whether policy is enforced at the **client**, **proxy**, or both.
- Which networks the proxy itself can reach.
- Where DNS resolution and IP checks occur, especially for `CONNECT`.
- Whether `NO_PROXY` env vars or library settings can bypass the proxy.
- Access controls and secret redaction for proxy logs.

Specifying a proxy in app config is not enough to prevent SSRF: the proxy must enforce strict allow/deny rules and direct app egress must be blocked.

## 9. Practicing verification on staging with an authorized collector

Suppose the team owns:

```text
Target application:
  https://app.staging.example.test/api/link-preview

Collector:
  https://callbacks.staging.example.test/ssrf-observe/CASE-007

Permitted case (per feature policy):
  https://catalog.staging.example.test/items/demo-17
```

These are **illustrative hostnames**, not real systems. The callback URL must sit on a **team-owned** collector inside staging, never an external third-party endpoint. All test requests stay within signed-off scope.

### 9.1. Case A — allowed baseline

If the preview feature is permitted to fetch catalog items, test a known resource:

```bash
# Use approved staging account/fixture.
# Omit verbose flags if output might expose cookies/tokens.
curl --show-error --silent \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'url=https://catalog.staging.example.test/items/demo-17' \
  https://app.staging.example.test/api/link-preview
```

Inspect expected responses and logs for the **valid path**, confirming no unintended side effects occur.

### 9.2. Case B — test destination outside feature allowlist

If `callbacks.staging.example.test` is **not permitted by the feature's functional policy**, sending it tests policy enforcement:

```bash
# Strictly on team-owned staging app and collector.
# This case MUST BE REJECTED if outside the feature allowlist.
curl --show-error --silent \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'url=https://callbacks.staging.example.test/ssrf-observe/CASE-007' \
  https://app.staging.example.test/api/link-preview
```

**Safe deny-by-default outcome:** the app rejects the URL or egress blocks the connection; the collector receives zero requests from the app. However, a silent collector alone is **insufficient** to prove validation works: confirm the request hit the real code path, workers were running, and the collector succeeded on the baseline test.

If the collector receives an outbound request from the app **despite feature policy forbidding it**, you have concrete evidence of a **destination policy violation**. It still **does not prove** the server can reach sensitive internal systems. Reports must state exact tested scope and correlated evidence.

### 9.3. Case C — checking redirects using team-owned systems

If business logic permits following redirects, configure **a team-managed test endpoint** returning a redirect to another team-owned collector outside feature policy. Verify the client **refuses to follow to the forbidden target**; for permitted redirects, verify hop caps and headers.

There is no need to place redirect payloads in lesson docs or target external websites: the focus is verifying **policy re-evaluation at every hop**, backed by test-destination and egress logs. Prefer an in-process HTTP test server in integration tests whenever live staging traffic is unnecessary.

### 9.4. Case D — simulating DNS changes in a test harness

To verify DNS/TOCTOU handling, use a **mock resolver or team-owned test DNS zone**—never alter external DNS or query sensitive zones. Confirm the client/egress refuses the connection when the resolved IP violates policy, even if initial URL checks accepted the hostname.

### 9.5. Recording correlated connection evidence

| Evidence | Data to retain | Avoid storing |
|---|---|---|
| API request | Case ID, method, endpoint, **test** target URL, timestamp. | Authorization/cookies, real accounts, user data. |
| API response | Status, error type, request ID, public message. | Stack traces with secrets or sensitive bodies. |
| App logs | Allow/deny decision, code source, correlation ID. | HTTP client credentials, tokens in URLs/headers. |
| Collector logs | Case ID, timestamp, method, whether request arrived. | Headers with secrets, unneeded request bodies. |
| Egress logs | Normalized destination, allow/deny, policy ID. | Personal data irrelevant to conclusion. |
| Scanner reports | Rule/plugin ID, scope, version, outcome, owner. | Session tokens, unredacted raw HARs. |

A callback could reach a collector from a browser or crawler rather than the app under test. Pairing **correlation IDs** with app/egress logs, timestamps, and collector configuration prevents misattributing the request source.

## 10. How far does OWASP ZAP support SSRF testing?

ZAP is a **DAST** tool that observes and dispatches HTTP requests per configuration. For SSRF, its primary value is:

- Discovering URL-accepting parameters/operations via crawling, OpenAPI import, or traffic.
- Observing responses when inputs vary in a **test environment**.
- Checking error indicators or signals supported by active rules/add-ons.
- Capturing controlled requests/responses to correlate with collector and egress logs.

However, **never assume ZAP alone can prove or catch all SSRF**, especially blind SSRF, async workers, network-blocked environments, or policy-permitted targets. Detection requires combining architectural understanding, SAST, targeted API tests, and telemetry.

### 10.1. Why a scan with zero findings happens for multiple reasons

| Symptom | Possible meaning |
|---|---|
| Scanner never saw `/api/link-preview`. | Discovery/OpenAPI/routing missed the endpoint. |
| Endpoint requires auth yet scanner got 401. | Never entered the real code path. |
| Scanner tried query params, API expects JSON body. | Wrong input vector. |
| API queues URL, worker fetches later. | Callback observation window mismatched. |
| Egress proxy blocks everything outside allowlist. | Defense-in-depth worked; app-level validation still unknown. |
| Collector unreachable from staging network. | Broken test setup; must not mark PASS. |
| Rule lacks model for custom internal HTTP client. | Potential rule FN; needs custom tests/models. |

DAST should report **what was tested** and **what went unobserved**, never claiming system-wide safety from alert counts.

### 10.2. When to use active scanning

A broad active scan generates numerous mutated requests. On URL-fetching endpoints, that could push the server into contacting third-party hosts outside team control. Therefore:

1. **Never enable unconstrained active scans** against URL parameters without controlling target lists.
2. Permit only test cases generating URLs pointing to **approved collectors/hosts**, with request and side-effect limits.
3. Prefer **targeted API tests** proving allow/deny policy over spraying payloads in live environments.
4. Monitor outbound traffic, worker queues, HTTP clients, and collectors throughout testing.
5. Abort on 5xx spikes, abnormal load, out-of-scope calls, or network policy violations.

### 10.3. ZAP and OAST/collector testing

**Out-of-band application security testing (OAST)** relies on a callback listener to detect server-side interactions. When using OAST add-ons/tools, **configure a team-owned collector**—never route requests or system data to unapproved third-party services. Know whether the callback uses HTTP, DNS, or another channel and understand each tool's reporting scope.

In this lesson, the callback collector is **part of the test harness**, not a public service for probing unauthorized targets.

## 11. How does SAST locate SSRF in source code?

**Semgrep** and **CodeQL** can trace data paths from untrusted input to HTTP clients or socket-opening APIs. What they find depends on:

- Modeled **sources** (`@RequestParam`, `@RequestBody`, queues, databases, webhook configs).
- Modeled **sinks** (`RestTemplate`, `RestClient`, `WebClient`, JDK HTTP client, or wrappers).
- Interprocedural/cross-file propagation, data types, and framework modeling.
- Whether **validators/allowlists** are modeled accurately as destination barriers.
- Whether the exact deployed source root/modules are scanned.

### 11.1. Illustrative Semgrep rule

The rule below illustrates one pattern of **taint from an HTTP request parameter to an HTTP client**; it is not a fully validated production rule:

```yaml
rules:
  - id: demo.java-url-param-to-resttemplate
    languages: [java]
    severity: WARNING
    mode: taint
    message: "Verify request-controlled URL before making server-side HTTP call."
    pattern-sources:
      - pattern: $REQ.getParameter("url")
    pattern-sinks:
      - patterns:
          - pattern: $REST.getForObject($DEST, ...)
          - focus-metavariable: $DEST
```

In a project containing a rule file such as `rules/ssrf.yml`, you might run:

```bash
# Rule path is illustrative; this lesson does not create rules/ssrf.yml.
semgrep scan --config rules/ssrf.yml \
  --json --output ssrf-sast-results.json \
  src/main/java
```

**Explicit limitations:** this sample rule only matches `getParameter("url")` and `getForObject` syntactically. It can **miss `@RequestParam`, `WebClient`, `RestClient`, internal wrappers, or DB-stored URLs**. Conversely, it can alert on code guarded by a proper allowlist the rule does not recognize. Expand models, add TP/FP/FN corpora, and test syntax on your actual Semgrep version.

### 11.2. CodeQL and trace inspection

With CodeQL, reviewers inspect **source → propagation → sink** when queries provide path tracking, verifying query pack/model support for the project's frameworks.

```bash
# Illustrative workflow for a Java Maven project with a proper build environment.
codeql database create codeql-db-java \
  --language=java --source-root=. \
  --command="./mvnw -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest --output=codeql-ssrf-results.sarif
```

This workflow is **illustrative**, not a guarantee that the query pack emits SSRF findings for the example above. Check CodeQL version, build/extractor logs, query selection, and framework modeling.

### 11.3. Distinguishing FPs from genuine controls

An SAST finding can be a **false positive** if the user only passes an `itemId` and the server picks endpoints from fixed URIs, or if inputs are fully governed by policy-aligned validators and egress rules. Still, reviewers must verify:

- The validator runs **before every connection attempt** and cannot be bypassed via alternate branches.
- Redirects are disabled or revalidated per hop.
- Resolved DNS/connected IPs comply with policy.
- Background workers/jobs share the same validator.
- Credentials/headers are never forwarded to unexpected hosts.

Never close a finding merely because a function is named `isSafeUrl()` or because a WAF blocked one probe. Read the implementation and run targeted runtime checks.

## 12. Technical subtleties during verification

### 12.1. URL encoding and parser discrepancies

Different layers parse URLs differently: request frameworks, URI libraries, HTTP clients, proxies, and gateways. Even after an initial check passes, the client may normalize or re-decode characters before connecting.

Defense: **one canonical policy source**, accepting only well-defined URL structures and checking the actual target at connection time. In tests, use a **canonicalization unit corpus** rather than spraying unbounded payloads at live systems.

### 12.2. DNS and multiple returned addresses

One hostname can return multiple IPv4/IPv6 addresses, use CNAMEs, or change over time. Never validate only the first IP while letting the HTTP client pick another. For flexible domains, enforce controls at the **egress boundary** and verify every usable address.

### 12.3. Redirect chains and credentials

A client may follow multiple redirects. If the initial URL is approved yet a later hop changes host, port, or scheme, policy must continue applying. Specifically, **never forward `Authorization` headers or cookies** across hostnames by default.

### 12.4. Asynchronous workers

If an API queues a URL and returns `202 Accepted`, seeing no immediate callback does not prove a deny. Observe workers, retries, dead-letter queues, job states, and egress logs within a **reasonable workflow window**. Tag each run with `caseId` so earlier jobs do not pollute results.

### 12.5. Caches or mocks producing false signals

Responses may originate from caches or stubs instead of fresh outbound calls. Conversely, a collector might log health checks or unrelated crawlers. Use **per-case markers**, app logs, and egress logs to attribute request origins reliably.

### 12.6. Network scope and scanner placement

ZAP may run inside a container/runner on a different network than the app. Confirming the scanner can reach the collector **does not prove the app can**; verify traffic originating from the tested service's network identity. If an egress firewall blocks it, record the exact layer and policy ID.

## 13. Reading findings and determining risk

### 13.1. Three evidence tiers

| Evidence level | Meaning | Cautious conclusion |
|---|---|---|
| **Static path** | SAST shows user input can reach an HTTP client. | Risk pattern needing verification; does not confirm out-of-policy runtime calls. |
| **Outbound callback** | Collector received a request made by the app in the test case. | Outbound behavior confirmed; compare against allowlists and destination policy. |
| **Unauthorized destination observed** | Evidence shows app connected to a **collector explicitly defined as disallowed by the feature's policy**. | Destination-control violation verified within case scope; assess impact and fix. |

Never extrapolate from a collector callback to claiming "the app can reach every internal system." Real impact depends on network policy, worker privileges, and readable/sendable data.

### 13.2. False positives, false negatives, and missing coverage

| Observation | Initial classification | Next action |
|---|---|---|
| SAST flags `getForObject(url)`, yet `url` comes from a server-owned enum. | Potential policy FP. | Confirm no arbitrary-URL branch exists and redirects cannot widen targets. |
| Collector received request, yet collector is on the feature's allowlist. | **Do not automatically call SSRF**. | Review data handling and policy for other issues. |
| Forbidden collector received request from app even though policy forbids it. | Finding with policy-violation evidence. | Triage source, egress, blast radius, and remediate. |
| No callback due to broken collector DNS. | `TEST_SETUP_ERROR`. | Fix network/collector, re-verify baseline first. |
| No callback because app returned `401`. | `NOT_COVERED`. | Configure valid test session; never mark safe. |
| Rule missed a DB/queue-loaded URL where flaw was verified. | Rule/model FN. | Add source/model and regression test. |
| Test blocked by egress firewall as expected. | Network control shows activity. | Verify app-level validator and do not assume all paths safe. |

### 13.3. Sample triage record

```yaml
# Educational reporting schema, not a ZAP/Semgrep configuration.
ssrf_case:
  case_id: CASE-007
  environment: staging
  feature: link-preview
  input_source: request.body.url
  expected_policy: "only catalog.staging.example.test"
  controlled_test_target: callbacks.staging.example.test
  api_result: "202 Accepted"
  collector_result: "request observed"
  app_egress_result: "connection to collector confirmed"
  classification: "unauthorized destination observed"
  owner: team-api
  evidence: "redacted request and correlated logs"
  next_action: "restrict target selection, validate redirect, enforce egress"
```

These values **illustrate a hypothetical outcome**. They do not represent a real system event and do not prove vulnerabilities outside this lesson.

## 14. Integrating SSRF testing into CI/CD

A solid pipeline splits into **early source checks**, **controlled HTTP-client/network tests**, and **scoped staging DAST**.

```mermaid
flowchart TD
    A["PR modifying endpoints/HTTP clients"] --> B["Semgrep/CodeQL + URI sink review"]
    B --> C["Unit tests: parser/allowlist/redirect/DNS"]
    C --> D["Integration tests with mock HTTP server/collector"]
    D --> E["Deploy staging with egress policy"]
    E --> F["Auth + scope preflight"]
    F --> G["DAST cases using team-owned collector"]
    G --> H["App/collector/egress correlation + triage"]
    H --> I{"Policy passes & coverage sufficient?"}
    I -- "Yes in tested cases" --> J["Save redacted evidence"]
    I -- "No" --> K["Fix validator, client, egress, or test setup"]
    K --> A
```

### 14.1. Verification stages and responsibilities

| Stage | Checks | Why needed |
|---|---|---|
| PR SAST | URL sources, HTTP client sinks, missing target bounds, wrappers. | Catches risky patterns pre-deploy. |
| Unit tests | Parsing, canonical hosts, scheme/port, redirect rules, IPv4/IPv6, DNS errors. | Exercises many edge cases **without real network traffic**. |
| Integration tests | HTTP client hitting mock collector, timeouts, redirects, headers, mock egress. | Verifies implementation against controlled server. |
| Staging DAST | Selected cases from input to team-owned outbound callback host. | Confirms runtime environment and live network policy. |
| Observability | Request ID traces, app/worker logs, collector, proxy/firewall. | Separates app-initiated calls from background noise. |
| Release | Verified findings, FP/FN, `NOT_COVERED`, guardrail failures. | Prevents equating zero alerts with safety. |

### 14.2. Gates must never turn failed scans into PASS

```text
SAST_RULE_ERROR          Rule/query failed to run or lost coverage
SSRF_POLICY_TEST_PASS    Allowed/denied destination cases matched policy
SSRF_POLICY_VIOLATION    Out-of-policy outbound request verified
COLLECTOR_UNREACHABLE    Test collector or network unavailable
DAST_AUTH_NOT_READY      Could not enter auth-protected endpoints
EGRESS_LOG_MISSING       Lacking logs to attribute outbound calls
SCAN_ABORTED_SAFETY      Halted due to load, side effects, or scope violation
NOT_COVERED              Required targets/roles/paths not yet tested
FINDING_NEEDS_REVIEW     Alert lacks sufficient evidence
```

These labels are **illustrative pipeline governance tags**, not fixed status names in Semgrep, CodeQL, or ZAP. For parallel jobs, track **build ID, case ID, and network identity** so scan outputs never cross-contaminate.

### 14.3. Execution cadence

- **Every PR touching HTTP client/URL handling:** run validation corpus and targeted SAST.
- **Post-staging deploy:** run smoke cases using the collector and egress logs on affected paths.
- **Pre-release or scheduled:** audit full inventory of outbound-request endpoints, network policies, redirects, and workers.
- **After fixing a finding:** re-run the exact case that proved the bug plus negative/positive controls so new rules do not break valid features.

There is no need to active-scan every URL parameter in production; focus on authorized staging checks and known code paths.

## 15. Practical exercise: reviewing a link preview feature

### 15.1. Scenario code

Suppose a controller has:

```java
@PostMapping("/api/link-preview")
ResponseEntity<String> preview(@RequestBody PreviewRequest body) {
    String target = body.url();
    String text = httpClient.get(target);
    return ResponseEntity.ok(text);
}
```

Assume `httpClient.get` issues a server-side HTTP request. `PreviewRequest` and `httpClient` are hypothetical types; the snippet **lacks validators, timeouts, redirect policies, and egress limits**, so it is not production code.

Team policy:

```text
Allowed host: catalog.staging.example.test
Allowed scheme: HTTPS
Allowed port: 443
Allowed feature: fetch catalog items by approved item identifier
Redirect: disabled by default
All other destinations: deny
```

Test collector: `callbacks.staging.example.test` controlled by the testing team, yet **excluded from the preview feature's allowlist**.

### 15.2. Learner tasks

1. Pinpoint **source, sink, and trust boundary** in the snippet.
2. Why is `target.startsWith("https://")` insufficient?
3. Why replace `PreviewRequest.url` with `PreviewRequest.itemId` if business logic permits?
4. Design one **allowed** test case against staging catalog and one **denied** test case against the team-owned collector.
5. Explain why seeing zero collector requests still requires checking app/egress logs.
6. Propose redirect handling that never widens the allowlist.
7. If DNS for an allowed host changes after validation, which layer must guard the real connection target?
8. If the scanner gets `401` before calling the HTTP client, what is the coverage conclusion?
9. If a callback to the collector is verified, is that enough to conclude the server can read all internal networks?
10. Pick two regression tests for CI and one post-deploy metric to track.

### 15.3. Reference solution hints

| Question | Answer direction |
|---|---|
| Source → sink | `body.url()` from HTTP request → `httpClient.get(target)` sending server request. |
| Validation | HTTPS is just one URL scheme property; it does not constrain hostname/port/IP/redirects. |
| API design | Accept `itemId` and let the server select the fixed catalog endpoint. |
| Allowed case | Approved catalog ID/URL returns expected fixture content. |
| Denied case | Test collector is rejected per policy; zero outbound hits to collector. |
| DNS/redirects | Bind policy to actual socket connect, revalidate or disable redirects, enforce independent egress network rules. |
| 401/no callback | Sink not reached; cannot conclude code path is safe. |
| Callback | Proves outbound call to test destination in correlated case, not full network access. |
| CI | Unit policy tests + mock collector integration tests + staging egress smoke tests. |

### 15.4. Technical evaluation sheet

| Item | Required record |
|---|---|
| Endpoint and environment | Staging, path, method, role, and build ID. |
| Controlled input | Full URL, host, path, or resource ID? |
| Permitted targets | Hostname/scheme/port/route policy. |
| Network egress | Where allow/deny applies, blocked internal subnets. |
| Redirects | Disabled or validated per hop; credential forwarding blocked? |
| DNS | Where resolved, IPv6/CNAME handling, checked at connect time? |
| HTTP client | Timeouts, response size caps, retries, redirects, auth headers. |
| Collector | Team-owned, synthetic marker, correlatable logs. |
| Result | Verified policy violation / expected deny / not covered / needs review. |
| Post-fix | Regressions, owner, monitoring window, and ticket closure criteria. |

## 16. Common misconceptions

**"Any URL parameter means SSRF."** Incorrect. You must verify users control the server's destination and can bypass policy.

**"SSRF only happens when target response content returns to the client."** False. Workers can make blind/outbound requests with no visible response.

**"Simply blocklisting `localhost` is enough."** False. Destinations can be represented and resolved in many ways across IPs, IPv6, DNS names, and redirects. Design must validate the real target at connect time and enforce egress policies.

**"A URL starting with HTTPS is safe."** False. Scheme alone does not prove host or final IP sits inside the allowlist.

**"Resolving DNS to a public IP once is enough."** Unreliable. Connected addresses can shift across time, resolvers/clients, and redirects; enforce checks at the real connection boundary.

**"Collector receiving a callback means internal resources are readable."** False. It only proves a request reached the test collector in the correlated case; access to sensitive systems remains unverified.

**"No callback means no SSRF."** False. Auth may be missing, workers unexecuted, DNS/collectors broken, or network policy blocking traffic.

**"An inbound WAF blocked the request so code needs no fix."** False. Outbound risk must be controlled in code and egress; workers/queues often bypass inbound HTTP WAFs.

**"DAST found nothing so SAST must be wrong."** False. SAST sees a plausible source–sink path that DAST simply never reached; triage via evidence and coverage.

**"Active-scanning every URL gives full coverage."** False and unsafe. Endpoints can send requests to hosts outside team control; prefer approved cases with a dedicated collector.

## 17. Pre–during–post SSRF verification checklist

| Before testing | During testing | After testing |
|---|---|---|
| Confirmed target/app/collector are in scope. | Use only team-owned test URLs. | Record exactly what was proven and limitations. |
| Feature allowlist/deny policy published. | Observe responses, workers, collector, and egress. | Classify FP/FN/`NOT_COVERED` without guessing. |
| Use synthetic accounts/markers/data. | Never put real tokens in URLs or logs. | Redact CI artifacts and personal data. |
| Baseline for valid destination verified. | Cap requests, retries, duration, load, and side effects. | Confirm no lingering workers/retries send outbound calls. |
| Collector logs minimally with correlation IDs. | Abort on out-of-scope calls or incidents. | Fix code, redirect/DNS policy, and egress if needed. |
| App proxy, DNS, and egress paths mapped. | Never confuse ZAP's network with app's network. | Store layered evidence and regression tests. |

## 18. Summary

**SSRF is a problem of controlling server-initiated connection destinations**, not merely validating input URL strings. Whenever untrusted data influences an HTTP client, verify **who picks host/port, what DNS returns, whether redirects are followed, which proxy handles traffic, and whether outbound networking permits that destination**. The strongest defense is typically **never accepting arbitrary URLs when an ID suffices**, paired with strict allowlists, connection-enforcing HTTP clients, and default-deny egress policies.

To **verify** dynamically, use **staging and a testing-team-owned callback collector** with synthetic markers, explicit scope, load caps, and correlatable logs. An outbound request to the collector proves an SSRF violation only when it **violates the feature's destination policy**—never extrapolate it to unverified internal targets. When no callback arrives, distinguish application deny, egress deny, and test setup errors.

Within **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** trace source → sink paths and inspect validators in code; **OWASP ZAP paired with API tests** observes controlled runtime behavior. Putting allowed/denied cases, DNS/redirect checks, and egress policies into CI/CD reduces false positives, exposes coverage gaps, and yields security evidence that is **accurately scoped, explainable, and free of unauthorized access**.
