# Verifying Out-of-Band Interactions Within Authorized Scope When Supported

## 1. Scenario: The Application Does Not Change Its Response Yet Generates External Traffic

A DevSecOps team is testing the **"Document URL Preview"** feature of an Orders Service in an isolated staging environment. When submitting a test URL, the API returns `202 Accepted`, with no fetched content and no error message. Tools that compare only status codes or bodies struggle to tell how the server handled that address. After a short delay, the team observes a DNS lookup for the unique test hostname on an authorized monitoring server.

What does that result mean? It **suggests some component resolved the hostname**, yet it does not confirm an HTTP request was sent, which component triggered the interaction, or whether this represents **security-impacting SSRF** vs. an intentionally permitted preview feature. If a link scanner or monitoring proxy inspected the payload beforehand, the DNS query might even come from an **intermediary component**.

**Out-of-Band Application Security Testing (OAST)** complements DAST by observing interactions hitting a test endpoint **outside the primary response channel**. In Burp Suite, **Burp Collaborator** is the primary mechanism for this when supported by edition and configuration.

This lesson belongs to the **DAST with Burp Suite** chapter of the **DEVSECOPS_SAST_DAST** module: distinguishing SAST from DAST, reading and verifying vulnerabilities, and integrating Semgrep, CodeQL, and OWASP ZAP with CI/CD. The focus here is **verifying out-of-band interactions within authorized scope when supported**, not teaching unauthorized system exploitation.

> **Mandatory boundary:** Use solely on applications, tenants, endpoints, and environments approved by the owner. Send only hostnames/URLs or markers **controlled by the testing team**; never embed cookies, tokens, user data, internal info, file contents, or sensitive infrastructure addresses inside callbacks. Never target internal/cloud-metadata/loopback addresses, actively scan production, or attempt exfiltration.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain **in-band** vs. **out-of-band** testing and why HTTP responses can hide background interactions.
2. Distinguish **DNS queries**, **HTTP/HTTPS requests**, **SMTP messages**, retries, and related events captured by Collaborator.
3. Verify Burp Collaborator availability by **edition/version/license**, choosing public, private, or disabled per data policy.
4. Prepare scope, test fixtures, outbound allowlists, synthetic data, and stop conditions.
5. Follow the manual workflow **generate unique payload → send one authorized request → poll → correlate evidence**.
6. Interpret DNS-only vs. HTTP callbacks without jumping to exploitable SSRF or "no callback = secure."
7. Distinguish interactions triggered by the backend, gateway, DNS resolver, email scanner, proxy, or the tester themselves.
8. Design negative/positive controls, callback matrices, wait windows, and criteria for detecting false positives and false negatives.
9. Classify blind SSRF, async URL processing, and email/XXE/blind behaviors at a **safe identification and verification** level.
10. Structure reports, data protection, and CI/CD gates so collector failures, coverage gaps, or out-of-scope traffic are never hidden.

**Version note:** Product descriptions match official PortSwigger documentation updated through **2026-12-02**. UI, feature availability, licensing, and APIs can change; verify against your running Burp build before applying. All requests, logs, and hostnames below are lab examples **and have not been run against live systems**.

## 2. Where Does OAST Differ from Conventional DAST?

Conventional DAST usually observes directly:

```text
Tester/Scanner → HTTP request → Target API
Tester/Scanner ← HTTP status/body/headers ← Target API
```

OAST adds a second channel:

```mermaid
sequenceDiagram
    participant T as Tester / Burp
    participant A as Authorized staging app
    participant W as App worker / proxy / resolver
    participant C as Approved Collaborator server
    T->>A: Request with unique test marker
    A-->>T: 202 Accepted (response looks unchanged)
    A->>W: Process job, URL, template or message
    W->>C: DNS query and/or HTTP(S)/SMTP interaction
    T->>C: Poll for interactions by payload identifier
    C-->>T: Protocol, timestamp and message evidence
    T->>T: Correlate app logs + scope + risk
```

**Key insight:** Callbacks arrive outside the direct response; timing can lag due to queues, DNS, scheduled workers, or retries. OAST does not replace evaluating **input validation, egress policy, authorization, and business logic**.

### 2.1. What OAST Clarifies and What It Does Not

| Observation | Can Prove | Does Not Automatically Prove |
|---|---|---|
| Unique DNS query to Collaborator | A resolver resolved the token hostname. | The backend connected via HTTP or can reach internal networks. |
| Unique HTTP/HTTPS request | Some component connected to the test endpoint. | Every URL is reachable or exploitation has high impact. |
| SMTP message | A mail flow delivered content to the endpoint. | Header injection or unauthorized sending if the feature intends to email. |
| No interaction | No callback observed on that channel within that window. | No vulnerability exists, no background call ran, or DNS/egress works. |
| Duplicate interaction minutes later | Likely retries or another worker. | Multiple independent vulnerabilities. |
| Burp automated scan flags an issue | Rule holds probe-related evidence. | Impact has been accurately triaged. |

## 3. Burp Collaborator Architecture and Components

Per PortSwigger, the **Collaborator server** runs network services to receive interactions from the tested application:

- Authoritative DNS for the configured domain/subdomains.
- HTTP/HTTPS on the callback host.
- SMTP/SMTPS for email-related behaviors.
- A **polling** interface for the Burp client to retrieve interactions matching its payloads.

Burp Suite Professional provides a **Collaborator tab** for manual testing. **Burp Scanner** and certain extensions/custom checks can use automated OAST in **Burp Suite Professional** or **Burp Suite DAST**; exact option names, scope, and availability depend on edition, version, and scan config. Do not assume Burp Suite Community Edition offers the same UI or tool automation.

Sources: [Burp Collaborator](https://portswigger.net/burp/documentation/collaborator), [Collaborator server](https://portswigger.net/burp/documentation/collaborator/server).

### 3.1. Four Distinct Concepts

1. **Payload identifier:** unique hostname/token tied to one test attempt.
2. **Interaction receiver:** server capturing DNS/HTTP/SMTP traffic.
3. **Polling client:** Burp instance fetching interactions and matching them to payloads.
4. **Target egress:** DNS/network path from the app, worker, resolver, or proxy.

Enabling Collaborator in Burp **does not grant the target outbound egress**. A callback happens only when a valid network path exists and the test code actually fires.

## 4. When Should You Not Use OAST?

OAST is not mandatory for every endpoint:

- Responses already show results in-band safely without needing callbacks.
- Policy forbids the app from initiating outbound connections or contacting public receivers.
- Third-party domain transfer or sending request metadata lacks approval.
- The target is production and requests cause irreversible side effects.
- Probes could trigger emails, sign-ups, commercial webhooks, or callbacks to real users.
- Network gear allows only org-controlled domains and no private Collaborator exists.
- Distinguishing outcomes would require sending personal data or secrets.
- The collector or polling channel is down, making false negatives indistinguishable.

In these scenarios, choose an **internal test harness**, authorized logging/tracing, or complementary SAST, recording **OAST_NOT_AVAILABLE/NOT_AUTHORIZED** rather than treating missing OAST results as negative proof.

## 5. A Valid Test Requires Two Separate Scopes

| Scope | Questions Requiring Approval |
|---|---|
| **Target** | Which endpoints and identities may receive test requests? |
| **Callback destination** | Which external domains/IPs may the target resolve or connect to? |
| **Protocol** | DNS only, or HTTP(S) and SMTP too? |
| **Environment** | Approved staging/lab only; never production? |
| **Data** | Synthetic markers only—no PII, session tokens, or source code? |
| **Time/rate** | Approved window, RPS, retries, queue delay, and timeout? |
| **Ownership** | Who owns the app, callback receiver, DNS, and CI runner? |
| **Safety** | Are kill switches, cleanup, log correlation, and egress caps ready? |

**Burp Proxy scope** does not automatically authorize **outbound callbacks from the target**. A Collaborator address is a callback destination outside target scope; both boundaries need separate sign-off.

### 5.1. Example Authorized Profile

```yaml
# Illustrative profile — NOT a Burp configuration format.
oast_authorization:
  test_id: "OAST-008"
  app_build: "orders-staging:sha-example"
  approved_targets:
    - "https://staging.example.test/api/v1/previews"
  approved_callback:
    type: "private-collaborator"
    domain: "collab.test.example"
    protocols: ["dns", "https"]
  test_account: "user-oast-lab"
  payload_policy:
    unique_per_case: true
    contains_real_data: false
    max_requests: 10
  disallowed:
    - "production hosts"
    - "internal/cloud metadata addresses"
    - "real email recipients"
    - "file/secrets exfiltration"
  logging:
    correlation: "X-Test-Run-Id"
    retention_days: 7
  owner: "appsec-and-service-owner"
```

`collab.test.example` is a dummy hostname; real experiments require an operational domain/NS and server authorized by ops—**never treat the example as runnable out of the box**.

## 6. Public, Private, and Disabled: Choose by Data Governance

| Mode | Characteristics | When to Use |
|---|---|---|
| **Public Collaborator** | Shared infrastructure operated by PortSwigger; enabled by default in supported configs. | Org approves outbound egress/data-sharing and markers contain no sensitive data. |
| **Private Collaborator** | Org manages domain, DNS, server, network, and interaction storage. | Data residency, closed networks, tenant isolation, or strict policies apply. |
| **Disabled / None** | Zero Burp Collaborator callbacks. | Out of authorized scope or data-protection prerequisites unmet. |

Burp Suite Professional exposes **Settings → Project → Collaborator**. Burp Suite DAST sets Collaborator inside **custom scan configuration**. Check version-specific docs for current UI locations.

Sources: [Collaborator settings](https://portswigger.net/burp/documentation/desktop/settings/project/collaborator), [DAST custom scan settings](https://portswigger.net/burp/documentation/dast/user-guide/reference/custom-scan-config-settings).

### 6.1. "Public" Does Not Mean Safe for Every Use Case

PortSwigger states the public server retains limited interaction data and isolates retrieval via per-client secrets. **However, a callback can carry application-specific content**, such as an email generated by an automated sign-up workflow. Testers **must never assume payloads carry only the domain name**. Without approval to send app metadata/content to shared infrastructure, use private or disable it.

Source: [Burp Collaborator data security](https://portswigger.net/burp/documentation/collaborator/server/security).

## 7. Software and Licensing Prerequisites to Verify Upfront

The table below lists **verification questions**, not guaranteed entitlements:

| Environment | Check Before Running |
|---|---|
| Burp Suite Professional Desktop | Are the Collaborator tab, public/private settings, and Poll now available? |
| Burp Suite Community Edition | Are equivalent manual capabilities available/permitted? **Not included by default.** |
| Burp Suite DAST | Does the scan config support Collaborator Public/Private/None and OAST checks? |
| Burp Scanner / extensions / BChecks | Do active rules use Collaborator and are they enabled in the scan policy? |
| Private server | Are domain, authoritative DNS, TLS, event capture, polling, license, and ops ready? |
| CI/CD | Are CI-driven scans / DAST server / API integration supported on your version and tier? |

**Never invent a CLI flag** to force OAST on. Exact APIs, YAML keys, images, and check profiles come from the **deployed edition/version docs**; examples here illustrate testing methodology.

## 8. Preflight Before Creating Payloads: Collaborator Health Check

Burp's health check verifies whether the client can reach the server over supported protocols and **retrieve interactions via polling**.

Safe startup steps:

1. Confirm public or private mode is approved.
2. Open **Settings → Project → Collaborator** and select the right server.
3. Run the **health check** in Burp Suite Professional if supported by your version.
4. Observe DNS/HTTP(S)/SMTP/polling test results.
5. Record timestamp, server, Burp version, and outcome without storing raw secrets.
6. If it fails, fix client/collaborator networking, DNS, or TLS **before sending any tests to the target**.

**A passing health check verifies only client ↔ Collaborator**; it never proves the target has outbound egress to the server.

### 8.1. Two-Way Network Verification

```mermaid
flowchart LR
    B["Burp client"] -->|"health check / polling"| C["Collaborator"]
    A["Authorized staging app"] -->|"allowed DNS / HTTPS egress"| C
    D["DNS resolver / proxy"] -->|"may be on path"| C
    C -->|"interaction data"| B
```

If the client polls cleanly yet the target lacks DNS egress, **OAST misses flaws**. If the target sends DNS yet a proxy blocks HTTP, **only DNS evidence arrives**.

## 9. DNS-Only Does Not Prove an HTTP Request

A Collaborator payload is typically a **unique random subdomain**. When the system processes that hostname, steps may unfold as:

```text
1. Resolver asks authoritative DNS: unique-token.collab.test.example
2. DNS returns configured address
3. (Optional) Application/proxy opens TCP/TLS connection
4. (Optional) HTTP request is sent
5. Collaborator records observed interactions
```

Many paths stop at step 1: a URL validator resolves DNS, an egress firewall drops TCP, an HTTP client rejects the scheme, DNS prefetching fires, a security gateway inspects the domain, or an anti-SSRF guard blocks the target IP.

### 9.1. Protocol-by-Protocol Interpretation

| Events | Evidentiary Conclusion | Needed Follow-Up |
|---|---|---|
| DNS query with matching token, no HTTP | Domain resolution occurred. | Source resolver, app/gateway traces, HTTP egress controls. |
| DNS + HTTP request with same token | Out-of-band network request occurred. | Origin, user-agent/proxy, trigger, and policy check. |
| HTTP request without observed DNS | Likely DNS caching, alternate resolver, or direct connection. | Never require DNS+HTTP together unconditionally. |
| SMTP mail to token | Outbound email interaction occurred. | Is email flow authorized? Synthetic content? Right recipient? |
| Zero events | No callback observed. | Health check, target egress, wait window, queues. |

## 10. Common OAST Use Cases

| Category | Why OAST Helps | Interpretation Limit |
|---|---|---|
| **External service interaction / blind SSRF** | Server processes a URL and triggers background fetches while API returns 202. | Callback may be an intentionally authorized feature. |
| **Blind XXE** | XML parser resolves an external entity without returning content in-band. | Test only in authorized XML parsing labs; never read local files. |
| **Blind command/injection behavior** | Backend operation triggers out-of-band activity invisible in responses. | Never use OS-command or real-data-reading payloads in this lesson. |
| **Email/header workflows** | Mail sends to a test address or triggers asynchronously. | Normal outbound email does not automatically equal header injection. |
| **Async jobs/webhooks** | Callbacks fire after queuing or retries. | Job may be secure if URLs are allowlisted and authorized. |
| **Out-of-band XSS** | A separate renderer/previewer loads external resources. | Verify exact rendering context; don't equate every pixel fetch with XSS. |

PortSwigger explicitly notes **an external service interaction is not necessarily a vulnerability**. The tester's job is verifying policy boundaries and impact, not merely counting DNS hits.

Source: [Typical uses for Burp Collaborator](https://portswigger.net/burp/documentation/collaborator/uses).

## 11. Selecting Safe Test Cases Before Opening Burp

A suitable lab provides an endpoint **explicitly intended to accept a URL and call back to a test domain**, for example:

```http
POST /api/v1/lab/url-preview HTTP/1.1
Host: staging.example.test
Content-Type: application/json
X-Test-Run-Id: OAST-008-case01

{"previewUrl":"https://<unique-approved-collaborator-host>/test-ping"}
```

Hypothetical response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"preview-lab-101","state":"queued"}
```

**Note:** `<unique-approved-collaborator-host>` is a placeholder, not an active hostname. Use only if the lab contract authorizes callbacks; never inject URLs into webhooks, image URLs, import endpoints, or unrelated parameters without approval.

### 11.1. Never Test with Sensitive Data

Wrong: embedding `Authorization: Bearer <token>`, DB records, local file paths, or real emails inside hostnames, queries, or paths.

Right: use a **data-free random marker**, such as `case01-run008` tracked in a local test ledger alongside a **Burp-generated** Collaborator payload. Keep paths and queries fixed so application payloads aren't leaked.

## 12. Manual Burp Collaborator Workflow in Professional

Per current guidance, in Burp Suite Professional you can:

1. Open a project with verified scope and an approved Collaborator server configured.
2. Open the **Collaborator tab**.
3. **Generate payloads** (minimum needed) and **Copy to clipboard**.
4. Log test case, payload ID, and timestamp in an access-controlled ledger.
5. Send **one authorized request** via Repeater or the active test workflow.
6. Record the HTTP response; if asynchronous, record `jobId` / correlation ID.
7. Wait an appropriate interval, watch the Collaborator tab, and click **Poll now** when needed.
8. Inspect DNS/HTTP/SMTP interactions, message details, and timestamps.
9. Correlate against authorized app, gateway, and worker logs.
10. Classify evidence and store a report stripped of sensitive data.

Burp Collaborator auto-polls roughly every **60 seconds** per current docs; **Poll now** forces an immediate poll. **Seeing no event within the first few seconds does not mean no callback occurred.**

Sources: [Manual Burp Collaborator usage](https://portswigger.net/burp/documentation/desktop/tools/collaborator), [Getting started](https://portswigger.net/burp/documentation/desktop/tools/collaborator/getting-started).

### 12.1. Note When Using Intruder

PortSwigger notes that payloads sent via **Intruder** may show interactions inside the **Intruder attack results window** rather than appearing in the main Collaborator tab alongside manually generated payloads. If you don't see them in the main tab, do not prematurely declare negative—check **the exact view where your Burp version logs them**, and retain attacks/projects per policy.

## 13. Why Does Each Case Need Its Own Unique Payload?

If five requests reuse the same hostname and two callbacks arrive, you cannot tell which request triggered them. For example:

| Case | Input Type | Unique Payload | Expected |
|---|---|---|---|
| C01 | Lab preview URL | `p01.<collab-host>` | HTTPS callback if job permits |
| C02 | Lab report URL | `p02.<collab-host>` | No callback if allowlist blocks |
| C03 | Lab async webhook | `p03.<collab-host>` | Callback after queue within window |
| C04 | Lab email target | `p04.<collab-host>` | Do not use unless SMTP approved |

**Labels like `p01` here are purely explanatory**; Burp issues randomized payload IDs with secure retrieval tokens. Never prepend custom prefixes in ways that break correlation or domain syntax. Map your test labels to actual Burp-issued tokens inside a **test ledger**.

### 13.1. Correlation Ledger Integrity

```yaml
# Illustrative ledger, NOT a native Burp artifact.
oast_test:
  run_id: "OAST-008"
  case_id: "C01"
  burp_payload_ref: "<generated-secret-independent-payload-id>"
  method: "POST"
  target_route: "/api/v1/lab/url-preview"
  target_build: "<staging-build-sha>"
  test_user: "oast-lab-user"
  request_time_utc: "<UTC-timestamp>"
  request_id: "X-Test-Run-Id: OAST-008-C01"
  background_job_id: "preview-lab-101"
  receiver: "private-approved-collaborator"
  expected_protocol: "HTTPS"
  poll_time_utc: "<UTC-timestamp>"
  callback_count: "UNKNOWN_UNTIL_POLL"
  analysis: "PENDING_CORRELATION"
```

Never commit payload retrieval secrets or Burp project files to public repos. Metadata can reveal internal systems; enforce ACLs and retention limits.

## 14. Reading Collaborator Interactions Through a Fixed Procedure

Inside the Collaborator tab, results filter by **HTTP, DNS, SMTP**. When inspecting an interaction:

1. Confirm the payload ID matches the active test case.
2. Record protocol and timestamp with explicit timezone.
3. Inspect DNS query type/name and source resolver if shown.
4. For HTTP, inspect method, `Host`, path, `User-Agent`, and headers **after redaction**.
5. Check for retries or TTL-driven repeat interactions.
6. Trace back which exact request in Burp Repeater/Scanner/Intruder triggered it.
7. Cross-check server logs, `X-Test-Run-Id`, and background jobs if accessible.
8. Verify the callback hit only the approved destination domain.
9. Separate **observed interaction** from **verified vulnerability**.
10. Document verdict and evidence so others can re-verify.

**Never draw conclusions purely from the source IP address.** DNS queries usually originate from recursive resolvers; HTTP traffic often comes through NAT, proxies, or egress gateways. IPs aid investigation without conclusively identifying the app container.

## 15. Minimum Evidence to Escalate a Callback into a Finding

Three tiers:

| Tier | Evidence | Proper Verdict |
|---|---|---|
| **Observed interaction** | DNS/HTTP/SMTP carrying a token at some timestamp. | `INTERACTION_OBSERVED`; not yet an issue |
| **Correlated application-triggered interaction** | Unique token + matching request/job/logs + passing controls. | `APPLICATION_EGRESS_CONFIRMED` |
| **Verified security boundary violation** | Callback proves user input bypassed policy/allowlist/trust boundary with substantiated impact. | `VERIFIED_FINDING` with triaged severity |

### 15.1. Mandatory Triage Questions

- Is the app **designed** to fetch external URLs here?
- Does the acting user/role hold permission to trigger that outbound connection?
- Should the destination domain have been blocked by policy/allowlists?
- Did unexpected redirects or DNS re-resolution occur?
- What data went outbound, and did it carry sensitive headers or info?
- Did the app, a proxy, an antivirus scanner, or a user previewer emit the call?
- Can impact be proved using a **test-only external host** without touching internal assets?
- Is there a regression test preventing recurrence?

## 16. DNS-Only: Four Benign Causes That Are Not Successful SSRF

1. **DNS pre-resolution** to validate a domain before an egress firewall blocks HTTP.
2. **Security scanners** or link-preview middleware inspecting URLs in requests.
3. **Recursive DNS** checking blocklists or anti-abuse feeds before the app proceeds.
4. **App validates hostname** via DNS lookup, then rejects the scheme/port/IP per policy.

A lone DNS query can be logged as **suspicious external name resolution** or **needs verification**; never claim the app accessed external resources, read files, or bypassed egress controls.

### 16.1. Harmless Tests to Raise Confidence

- Run a **positive control** on a lab route known to fetch approved callbacks.
- Run a **negative control** on a route expected to reject callbacks.
- Compare tokens, request IDs, and timestamps across controls.
- If permitted, inspect app worker logs to pinpoint the module issuing DNS lookups.
- Verify whether HTTP callbacks appear once the egress allowlist permits them.
- Never "escalate" by probing internal IP addresses just to force an HTTP hit.

## 17. HTTP/HTTPS Callbacks: Stronger Evidence, Still Not Automatically a Bug

Hypothetical interaction:

```http
GET /test-ping HTTP/1.1
Host: <unique-approved-collaborator-host>
User-Agent: OrdersPreviewWorker/lab
X-Test-Run-Id: OAST-008-C01
```

Headers here are lab examples; real apps may strip `X-Test-Run-Id` on outbound calls, so never rely on it without verifying setup.

What correlation establishes: an internal worker reached **the right receiver**. What still needs verification: **whether the feature permits external fetches**, caller authorization, host allowlists, redirect handling, rate limits, and outbound data leakage. A valid URL preview service produces out-of-band callbacks **by design**.

## 18. SMTP Callbacks: Take Extra Care with Email Content

Burp Collaborator can accept SMTP/SMTPS, aiding email flows and lab email/header tests. However, real email pipelines include **recipients, subjects, templates, user profiles, and reset links**; callbacks can carry data unsuitable for shared servers.

**Rules:**

- Use only synthetic emails or internal team-owned test mailboxes.
- Never sign up on external websites using a public Collaborator address.
- Never route real user password resets, invitations, or magic links through Collaborator.
- For SMTP testing, prefer a **private Collaborator** or internal mail sink.
- Never include email bodies holding tokens or PII in public reports.
- Receiving an email at an address you explicitly provided is **intended behavior**, not proof of header injection.

PortSwigger warns that **emails containing identifiers from multiple Collaborator clients** can leak payloads across clients on the public server. Data governance is thus integral to test validity, not optional "best practice."

Source: [Burp Collaborator data security](https://portswigger.net/burp/documentation/collaborator/server/security).

## 19. Async Processing, Queues, Retries, and Delayed Callbacks

Interactions can trail requests by seconds or minutes:

```text
10:00:00 Tester sends C01 request -> app returns 202
10:00:02 Job queued
10:01:00 Burp polls, no interaction
10:03:30 Worker picks job
10:03:31 DNS request reaches Collaborator
10:03:32 HTTP interaction reaches Collaborator
10:04:00 Burp polls and retrieves callbacks
```

You cannot conclude negative at 10:01 if the queue SLA is 5 minutes. Yet you cannot poll forever either: agree on a timeout with the system owner, e.g., queue SLA + safety margin + polling interval.

### 19.1. Proper Wait Workflow

1. Log the exact request timestamp and `jobId`.
2. Determine the app's max processing delay from its spec.
3. Poll at sensible intervals inside the budgeted window.
4. Watch queue/retry telemetry without exposing sensitive data.
5. At timeout, record `NO_INTERACTION_OBSERVED_WITHIN_WINDOW`.
6. If a late callback arrives post-deadline, append it to the exact run ID and reopen triage.
7. Never turn timeouts or collector outages into `SECURITY_SAFE`.

## 20. DNS Caching and Polling Failures Cause False Negatives

Reasons callbacks go missing:

- DNS resolvers cache hostnames when **reusing tokens**.
- Egress ACLs block public Collaborator domains.
- TLS trust/policy blocks HTTPS.
- Outbound proxies drop POSTs or require authentication.
- Firewalls block DNS reaching authoritative servers.
- Public Collaborator experiences outages or slow polling.
- Background job had not executed before the wait window closed.
- Payload was normalized/stripped, breaking hostname syntax.
- Scanner lacked OAST checks enabled or edition lacked support.
- Polling client lacked valid retrieval secret/permissions.
- Results landed inside the **Intruder attack window** instead of the Collaborator tab.
- Security appliances or anti-malware blocked the callback mid-flight.

To avoid DNS caching, **never reuse payloads** across cases. Know which DNS resolver appears in logs, and never mistake a delayed DNS lookup for a second application call.

## 21. False Positives: Callbacks Triggered by Scanners or Middleware

Example:

1. Tester puts a marker URL inside an HTTP request header in the lab.
2. A gateway security appliance proactively inspects URLs inside headers.
3. Collaborator captures a DNS/HTTP hit from the security appliance.
4. The backend application never even read that header.

If the tester files SSRF against the backend app, that is **false-positive attribution**.

### 21.1. Verifying Interaction Origin

| Evidence | Helps Distinguish |
|---|---|
| Backend app logs by run ID | Whether the endpoint/worker actually processed the URL. |
| Gateway/WAF/link-scanner logs | Which intermediary inspected the URL upstream. |
| `User-Agent` and HTTP headers | Hints at client/proxy, **never conclusive proof**. |
| Unique tokens and negative controls | Does the callback still fire when the app skips processing? |
| Response/job status | Did business logic accept the request or reject it earlier? |
| Egress/NAT logs | Which host/service connected out to the receiver. |
| Timing/retries | Matches app async job schedule vs. instant external prefetcher. |

When origin remains unproven, mark `SOURCE_UNATTRIBUTED`. Never file a high-severity finding based solely on easily spoofed IPs or `User-Agent` strings.

## 22. False Negatives: No OAST Hit Does Not Mean No SSRF

An app may remain vulnerable to unsafe URL handling without reaching Collaborator because:

- URL policy permits certain internal destinations while blocking public egress.
- Workers have zero outbound DNS.
- DNS-only resolution fails because the endpoint blocks HTTP.
- A network proxy restricts connections solely to approved hosts.
- Jobs execute after the polling window expires.
- Target processes the URL only in an unreached workflow state.
- Endpoint was never discovered or user lacked permissions.
- OAST checks were disabled or unsupported for that vector.
- Collaborator server was unreachable or polling failed.

**Never treat missing callbacks as strong negative proof** unless a positive control verified the full path app → egress → receiver → polling under identical conditions.

## 23. Required Positive and Negative Controls

| Control | Lab Setup | Expectation |
|---|---|---|
| **C-POS1** | Endpoint designed to send HTTPS callback to approved receiver. | Callback arrives + matching worker log. |
| **C-POS2** | Endpoint permitted to resolve DNS only. | DNS event, no HTTP expected. |
| **C-NEG1** | Endpoint rejects external URLs outside allowlist. | Zero callbacks + backend policy denial. |
| **C-NEG2** | Request never hits app handler (disabled route). | Zero callbacks; confirms gateway isn't prefetching. |
| **C-NEG3** | Token already used in another case. | Unusable for scoring due to ambiguous correlation; generate fresh token. |
| **C-CONTROL** | Burp client/receiver health check. | DNS/HTTP/polling permitted and healthy. |

**Note on C-POS2:** DNS-only is expected only for a DNS-resolution test endpoint; on endpoints meant to verify HTTP fetches, DNS-only is insufficient. Document expected protocols per control.

## 24. OAST Verification Table Across Scenarios

| Scenario | DNS | HTTP(S) | SMTP | Initial Conclusion |
|---|---|---|---|---|
| Standard lab callback, right worker | Yes | Yes | No | HTTP OAST channel working. |
| DNS resolver checks domain only | Yes | No | No | DNS interaction only. |
| API returns 202, worker hasn't run yet | No | No | No | Pending job/window; not negative yet. |
| Gateway link scanner inspects URL | Yes | Yes | No | Unattributed; not confirmed app SSRF. |
| Email sandbox mails receiver | Maybe | No | Yes | Mail flow; inspect data and permissions. |
| Endpoint URL validator blocks cleanly | Maybe | No | No | Check policy and logs. |
| Public Collaborator blocked | No | No | No | OAST unavailable; never security PASS. |
| Burp fails to poll | Maybe | Maybe | Maybe | Evidence unretrievable; inconclusive test. |

### 24.1. Expressing Confidence Levels

Suggested scale:

```text
LOW      Observed an interaction but source unattributed.
MEDIUM   Unique token + authorized request + timing consistent.
HIGH     Unique token + trace/worker evidence + controls passed.
VERIFIED Security property violated and risk/impact reviewed.
```

These are **illustrative internal levels**, not default Confidence values in every Burp edition. Never swap confidence scores for policy severity.

## 25. Blind SSRF: Separating Interactions from Trust-Boundary Violations

**Server-Side Request Forgery (SSRF)** occurs when a server lets client-controlled input dictate outbound request destinations **in violation of security policy**. In **blind SSRF**, the original HTTP response omits the outbound response.

A callback alone **never proves SSRF** if a URL preview or webhook feature is intentionally authorized to call external domains. To verify risk:

- Should the endpoint enforce a host/protocol allowlist?
- Are privileges separated between authorized user A and unauthorized users?
- Are user-supplied URLs validated before DNS lookups and redirects?
- Does egress policy block internal, link-local, and cloud-metadata destinations?
- Can the app leak default headers/credentials outbound?
- Are rate limits, timeouts, and auditing enforced?
- Did the callback originate from the target service or a gateway?
- Can the flaw be proved using a **test-only external host** without touching internal assets?

**Never include payloads targeting internal IPs, cloud metadata, or real data extraction** in docs; they are unnecessary for learning OAST correlation.

## 26. XML, Email, and Template Processing: Identify Without Expanding Exploits

OAST also surfaces in XML, template, and async mail processors:

- **XML external references:** parsers attempt to fetch external resources. In labs, use only external **dummy references** if the test harness permits; never read local files.
- **Notification/email templates:** links in emails may be opened by mail security crawlers; never instantly blame the app.
- **Document conversion:** converters/thumbnailers may fetch remote images or CSS; verify policy and egress.
- **Webhook background delivery:** multiple callbacks often reflect **legitimate retries**, not injection bugs.
- **Audit or observability exporters:** monitoring tools may probe links; separate them from business workers.

Pair with **source review/SAST** to locate URL parsing, validation, redirect-following, and network clients—yet never claim SSRF just because source imports `HttpClient`.

## 27. Custom Servers: When Is a Private Collaborator Needed?

A private Collaborator fits when:

- Apps run inside closed networks lacking public internet access.
- Organizational data-residency policies apply.
- Full control over DNS, certificates, event capture, and polling is required.
- Release gates must avoid dependencies on shared public servers.
- Multiple testers require environment separation and access governance.

**"Private" is not automatically secure.** Broad firewall openings, internet-exposed DNS/SMTP, or unauthenticated polling still expose private infrastructure to risk.

Source: [Deploying a private Collaborator server](https://portswigger.net/burp/documentation/collaborator/server/private).

## 28. Private Collaborator: DNS and Networking Are Part of Technical Correctness

Full DNS-based detections require a real domain and authoritative DNS delegation:

```text
Test-controlled domain: collab.test.example
Authoritative nameserver: ns1.collab.test.example
DNS NS delegation -> Collaborator nameserver
A/AAAA for event-capture / nameserver
Firewall: approved paths for DNS / HTTPS / required SMTP
Polling: client endpoint reachable via trusted TLS
```

Per public docs, servers can run domain-backed or IP-only. An **IP-only/basic server** lacks DNS-resolution tests using unique hostnames and may lack trusted TLS certificates.

### 28.1. Do Not Fake DNS with Hosts Files

Editing `/etc/hosts` on a target does not replicate wildcard authoritative DNS for randomized subdomains. PortSwigger notes full Collaborator functionality requires proper DNS delegation. Internally, coordinate with DNS/network teams rather than hacking target routing.

### 28.2. Default Ports per Docs

| Service | Default Port |
|---|---|
| DNS | UDP 53 |
| HTTP | TCP 80 |
| HTTPS | TCP 443 |
| SMTP | TCP 25, 587 |
| SMTPS | TCP 465 |

Ports are configurable per server and NAT rules. **Never open every port above blindly**; enable only protocols needed for the lab under firewall/security policy.

## 29. Securing a Private Collaborator Server

When deploying privately:

1. Separate **event capture** and **polling interfaces** if required by network zoning.
2. Protect polling with TLS and access controls; never disable TLS validation lazily.
3. Restrict logs containing HTTP/SMTP message bodies.
4. Enforce retention limits per data classification.
5. Manage certificates, DNS zones, and server images as security infrastructure.
6. Monitor health across authoritative DNS, HTTP, SMTP, and polling.
7. Guard against DoS/overload when concurrent scans run.
8. Enforce cross-tenant isolation if multiple teams share the server.
9. Never give untrusted CI jobs admin credentials for the Collaborator server.
10. Maintain restore, rotation, and audit plans for upgrades.

Burp polls over HTTPS by default; unencrypted options exist in some setups yet require **formal risk review**, never casual workarounds.

## 30. OAST Through Proxies, Service Meshes, WAFs, and Egress DNS

Actual network paths may resemble:

```mermaid
flowchart TD
    A["Staging API / worker"] --> B["Outbound client library"]
    B --> C["Service mesh / HTTP proxy"]
    C --> D["Egress gateway / WAF"]
    D --> E["Approved Collaborator"]
    A --> F["Recursive DNS resolver"]
    F --> G["DNS firewall / forwarding"]
    G --> E
    H["Burp client"] -->|"TLS polling"| E
```

Without mapping this path, diagnosing false negatives and source attribution is guesswork. For instance:

- A DNS query from a recursive resolver **does not prove** the pod made an HTTP call.
- HTTP egress from a NAT IP **does not identify** the exact source container.
- Proxies can rewrite `User-Agent` or strip correlation headers.
- A service mesh may deny calls whose SNI/hostname isn't allowlisted.
- The app may return `202` while the queue job never reaches a worker.
- A WAF/link scanner may fire callbacks before input ever reaches the backend.

**Never disable production egress rules or WAFs just to "get callbacks working."** Request narrow lab allowances instead.

## 31. Timestamps, Deduplication, and Retries

Multiple interactions can arise from one payload:

```text
C01 10:00:02 DNS A query (resolver 1)
C01 10:00:03 DNS AAAA query (resolver 1)
C01 10:00:03 HTTP GET (egress gateway)
C01 10:02:09 HTTP GET (retry after worker timeout)
C01 10:03:00 DNS A query (resolver 2)
```

This is **one test case producing five events**, not five separate vulnerabilities. Ask:

- Are A and AAAA lookups part of one resolution phase?
- Which background job emitted the HTTP retry?
- Do events share the same payload and test window?
- Did a link scanner or email gateway generate one of them?
- Should metrics count unique payloads, unique request IDs, or unique business operations?

Best practice counts **valid test cases producing expected-protocol callbacks**, keeping raw event counts purely for troubleshooting.

## 32. OAST Coverage: Requires an Expected Denominator

Never treat `interactions_count` as coverage. Build a matrix over endpoints and states where OAST is applicable and **authorized**.

| Case | Endpoint | Principal | Expectation | Observed |
|---|---|---|---|---|
| O01 | Lab URL preview | User A | HTTPS callback to test host | DNS+HTTP seen |
| O02 | URL allowlist denial | User A | Zero connections on denial | No callback + backend denied |
| O03 | Lab async webhook | User A | HTTPS after queue | Delayed callback |
| O04 | Email sandbox | Test recipient | SMTP if approved | Not run |
| O05 | Unsupported endpoint | N/A | Outside OAST scope | N/A |
| O06 | Unexplored business route | User B | Preconditions unmet | `NOT_COVERED` |

Over approved mandatory cases, calculate:

\[
Coverage_{OAST} = \frac{\text{cases verified against all criteria}}{\text{mandatory OAST cases in inventory}}
\]

**Never count "no callback" in the numerator** if the positive control failed or the app never ran the target code path.

## 33. CI/CD: Coordinating Automated DAST and Conditional OAST

Burp Suite DAST supports **CI-driven scans**: running Burp Scanner inside Docker in pipelines, reporting to the DAST server, and emitting JUnit/Burp XML per config. CI does not need to launch **Burp Suite Professional desktop** or manually click the Collaborator tab.

When using this integration, confirm:

- A Burp Suite DAST server exists with valid entitlements.
- Pipeline API users hold least-privilege roles.
- Scanner images/drivers are pinned per policy.
- Site/scan configs specify exact URLs, scope, logins, and Collaborator mode.
- Public/Private/None matches data governance policy.
- Scan completion, crawl/auth coverage, and callback windows are respected.
- Reports map cleanly to the exact run and app build.
- Gate decisions consider capability, coverage, and findings—not raw alert counts alone.

Sources: [CI/CD integration](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd), [CI-driven scans](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd/ci-driven-scans).

### 33.1. Never Use Unverified CI Snippets

Never assume hypothetical flags like `--oast-host`, `--collaborator-api-token`, or ad-hoc YAML files are **official** across Burp releases. When building real pipelines, copy templates directly from the CI-driven scan docs **for your exact release**, verify from the runner, and inject secrets from a vault.

## 34. CI Gates: Three Independent Conditions

```mermaid
flowchart TD
    A["Approved staging build + OAST authorization"] --> B["Burp/Collaborator health check"]
    B --> C{"OAST capability ready?"}
    C -- "No" --> X["NOT_AVAILABLE / BLOCK_OR_REVIEW"]
    C -- "Yes" --> D["Run scoped DAST with unique markers"]
    D --> E{"Scanner and required callbacks processed?"}
    E -- "No" --> Y["SCAN_INCOMPLETE / REVIEW"]
    E -- "Yes" --> F["Correlate interactions and safe controls"]
    F --> G{"Required OAST coverage met?"}
    G -- "No" --> Z["COVERAGE_GAP"]
    G -- "Yes" --> H["Triage verified security findings"]
    H --> I{"Unwaived risk blockers?"}
    I -- "Yes" --> J["BLOCK_RELEASE"]
    I -- "No" --> K["PASS_WITHIN_SCOPE"]
```

Keep three axes distinct:

1. **Capability/health:** collector, polling, auth, networking.
2. **Coverage:** tested cases, hosts, roles, protocols.
3. **Findings:** verified violations requiring fixes.

If OAST is **disabled by policy** and non-mandatory, report `NOT_APPLICABLE`. If policy mandates OAST and the collector goes down, report `NOT_EVALUATED`—never "0 findings."

## 35. Release Gate Decision Table

| OAST Required? | Collector | Tests | Findings | Decision |
|---|---|---|---|---|
| No | Disabled by policy | N/A | N/A | Proceed with other gates; state OAST out of scope. |
| Yes | Healthy | Full coverage | Zero blockers | May PASS OAST gate. |
| Yes | Healthy | Positive control callback missing | Unknown | **BLOCK/REVIEW**: path unproven. |
| Yes | Unreachable | Not evaluated | Unknown | **BLOCK/REVIEW**; never count negative. |
| Yes | Healthy | Full coverage | Verified critical boundary violation | **BLOCK** per policy. |
| Yes | Healthy | Case missed due to expired auth | Unclear | **COVERAGE_GAP**; rerun with valid auth. |
| Yes | Healthy | Callback from middleware, not app | FP attribution | Investigate/reclassify with audit trail. |
| Yes | Healthy | Lab endpoint intentionally fetches URLs | Authorized interaction | Do not file SSRF vulnerability automatically. |

### 35.1. Handling Exceptions

Security exceptions may be allowed under policy with **explicit scope, independent approver, owner, mitigations, and TTL**. Never set `allow_failure: true` on an entire DAST stage to mask collector or polling outages.

## 36. Machine-Readable Run Report Template

```yaml
# INTERNAL illustrative schema; NOT Burp XML or REST/GraphQL API format.
oast_run:
  id: "OAST-008"
  app_build: "<staging-build-sha>"
  environment: "authorized-staging"
  burp:
    product: "Burp Suite Professional or DAST"
    version: "<captured-version>"
    oast_mode: "private"
    collaborator_health: "PASS"
  permissions:
    scope_id: "APPSEC-APPROVAL-008"
    allowed_protocols: ["DNS", "HTTPS"]
    allowlisted_callback: "<approved-domain>"
  tests:
    required: 4
    verified: 3
    missing: 1
  interactions:
    dns_events: 4
    http_events: 2
    smtp_events: 0
  classification:
    verified_security_findings: 0
    intended_egress: 2
    unattributed_interactions: 1
  result:
    state: "COVERAGE_GAP"
    decision: "BLOCK_OR_REVIEW"
  evidence:
    redacted_bundle: "<restricted-report-link>"
    owner: "team-appsec"
```

Figures are illustrative. Map a callback to a case only when payload/token, protocol, timeframe, and source match; never substitute aggregate event counts for verification.

## 37. Protecting Artifacts and Polling Data

Collaborator interactions can expose:

- Payload IDs and internal domain names.
- HTTP methods, paths, headers, `User-Agent`, and proxy metadata.
- SMTP envelopes and email bodies.
- DNS names holding test structures or leaked data.
- Timestamps and infrastructure egress IPs.
- Project/session metadata.

PortSwigger supports **exporting interactions as CSV** and individual SMTP items as `.eml`. Per docs, DNS and HTTP interactions in CSV are **Base64-encoded**—this is **presentation encoding, not security or redaction**.

### 37.1. Data Checklist

- Never export raw emails holding reset links or tokens.
- Never commit Burp project files, Collaborator secrets, or raw CSVs to repositories.
- Redact HTTP headers, cookies, and PII per policy.
- Store inside ACL-protected, encrypted locations with short retention.
- Tag run ID + provenance; never silently alter original evidence.
- If sharing externally with a vendor, follow legal/data-processing rules.
- When using the public server, verify data-sharing policies upfront.
- Never cache callback payloads for reuse across runs.

## 38. Burp Scanner Findings vs. Manual Evidence: Avoid Double Counting

A Burp Scanner issue may cite a Collaborator hit while a manual tester sees a matching callback. Correlate by:

- App build/commit.
- Target URL, method, and parameter.
- Payload identifier and test window.
- HTTP interaction metadata.
- Root cause / egress trust boundary.
- Scanner rule/check ID if present.
- Original request/response and backend trace.

Never count **one root cause** as two vulnerability tickets merely because automated scanning and manual evidence both spotted it. Conversely, never merge **two distinct endpoints** if their authorization or data exposure differs.

## 39. When SAST Helps Validate OAST Impact

A DAST callback is a runtime signal. **Semgrep** locates URL-handling paths, allowlist guards, and dataflows into HTTP clients where rulesets apply, while **CodeQL** traces interprocedural source-to-sink flows where extractors and queries support them. Together they answer:

1. Can user input control the destination?
2. Does validation run **before** the network call?
3. Are there alternate code paths bypassing validation?
4. How are redirect destinations re-validated?
5. Which tokens or auth headers do outbound HTTP clients attach?
6. Can error handling or retries trigger unexpected callbacks?
7. What egress, proxy, and timeout settings govern the network client?
8. Which layer validates host, scheme, port, and IP resolution?

**A SAST finding is not guaranteed exploitable**, and **a Burp OAST callback is not automatically a policy violation**. Correlate source evidence with staging runtime traces rather than filing bugs just for importing `HttpClient`.

## 40. Writing a High-Value OAST Finding

A finding should document:

| Field | Purpose |
|---|---|
| Title | Specific issue class and trust boundary. |
| Target & build | Endpoint, role, staging environment, and commit tested. |
| Scope authorization | Approvals covering callback host and protocols. |
| Input location | Request parameter, header, or body field involved. |
| Unique payload/ref | Correlation ID containing no sensitive data. |
| Interaction evidence | Redacted DNS/HTTP/SMTP messages. |
| Attribution | Which worker, service, or gateway sent the outbound call. |
| Impact | Policy violation and real risk without overstating. |
| Negative/positive controls | Rules out app/collector outages and false attribution. |
| Remediation | Root-cause fix, egress controls, and logging. |
| Verification | Retest on new build confirming no unauthorized callbacks. |
| Limitations | Untested protocols, scopes, or states. |

### 40.1. Example Tight Conclusions

**Weak:** "Sent Collaborator hostname, saw DNS. Critical SSRF."

**Better:** "Test user A submitted a test URL to the staging preview endpoint. DNS lookups arrived for token C01; no HTTP arrived and the triggering resolver isn't yet identified. Domain resolution may occur inside valid URL validation. Correlate worker logs and egress policy; **SSRF severity not yet scored**."

**Once verified:** "Worker logs and unique HTTPS callback confirm the endpoint connected to the receiver despite policy restricting fetches to registered hosts. No credentials or PII leaked. Root cause is a missing allowlist check in the worker's URL handler; fix and add a regression test."

## 41. Scenario A — DNS Callback Without HTTP

### 41.1. Context

A staging endpoint accepts a test URL. Burp captures DNS A/AAAA queries for the exact payload yet receives no HTTP. Backend logs show the URL checker resolved the hostname and rejected the off-allowlist destination before fetching.

### 41.2. Analysis

- The DNS callback **is real**; never dismiss it as "a Burp glitch."
- Yet it shows the **validation/egress boundary likely worked**.
- Do not claim HTTP SSRF or data reads.
- Verify whether DNS lookups themselves are permitted by policy and leak no info via queries.
- Interim status: `DNS_INTERACTION_OBSERVED / NO_HTTP_FETCH_VERIFIED`.
- Regression: allowlisted hostnames fetch as expected; unallowlisted hosts fail cleanly.

## 42. Scenario B — Callback Originating from a Link Scanner

### 42.1. Context

A tester puts a marker into a header forwarded through a gateway. An email/link-protection appliance probes the hostname before the request reaches the app. Collaborator logs an HTTP event while app logs show zero matching jobs.

### 42.2. Handling

1. Compare timestamps against gateway logs.
2. Check proxy/network source IPs without treating IP alone as conclusive.
3. Run a negative control along a path that never invokes app code (in the lab).
4. Check whether the link scanner is authorized to inspect markers.
5. Attribute app-controlled SSRF only with backend handler/worker correlation.
6. Update status to `SOURCE_UNATTRIBUTED` or `MIDDLEWARE_PREFETCH` with proof.
7. Never disable production security appliances just to "let app callbacks through."

## 43. Scenario C — Delayed Callback from Queue Retries

The API returns 202 and the background job runs slowly. The tester polls after 20 seconds, sees nothing, and reports "secure." Three minutes later, Collaborator receives DNS+HTTPS from the worker.

**Lesson:** An early negative poll is meaningless before the processing window expires. Record `jobId`, queue SLA, and deadline, polling through the full window; when late callbacks arrive, attach them to the original run/case instead of opening duplicate tickets.

Repeated callbacks from retries **do not prove multiple vulnerabilities**; check logs for execution counts and idempotency.

## 44. Scenario D — Public Collaborator Blocked by Egress Policy

Burp's client health check passes, payloads are valid, and the app processes inputs—yet zero interactions arrive. Networking confirms staging allows DNS only to internal resolvers and HTTPS only to an allowlist, blocking public Collaborator domains.

**Proper classification:** `OAST_CHANNEL_UNAVAILABLE_FROM_TARGET`. If policy allows, deploy a **private Collaborator** on an approved domain; otherwise use internal telemetry or a test harness. **Never punch holes in firewalls for callbacks or report zero events as secure.**

## 45. Exercise A — Reading Interaction Data

Given hypothetical observations:

| Case | Traffic | Actor | Question |
|---|---|---|---|
| A01 | DNS A/AAAA for token C01 | Unverified resolver | Can you conclude HTTP SSRF? |
| A02 | DNS+HTTPS for C02 | Worker confirmed in trace | Is policy violated? |
| A03 | HTTP C03 from email link scanner | Gateway logs | Classify as FP attribution? |
| A04 | No callback C04; client health check failed | Unknown | Can you conclude negative? |
| A05 | SMTP C05 with synthetic test email | Mail sandbox | Is this header injection? |
| A06 | HTTP C06 after 4-minute queue | Background job | Record outside a 20s window? |
| A07 | Three HTTP callbacks, same token C07 | Retry worker | Count how many findings? |
| A08 | DNS-only C08 on allowlist denial | URL validator | Which violation is proved? |

### 45.1. Reference Answers

- A01: No; DNS-only proves resolution only.
- A02: Check allowances, roles, data, and impact; outbound requests are not automatically bugs.
- A03: Middleware prefetch; do not misattribute to the app.
- A04: Channel failure; `INCONCLUSIVE`.
- A05: Authorized email delivery is not header injection.
- A06: Update the case per SLA/window; never close early.
- A07: One case with retries; deduplicate by root cause.
- A08: Likely valid validation; log exact DNS evidence.

## 46. Exercise B — Designing a Controlled Experiment

A lab exposes `POST /api/v1/lab/url-preview` returning 202 where workers may fetch URLs. The team permits DNS+HTTPS callbacks to a private Collaborator.

**Tasks:**

1. Define both scope boundaries (target and callback destination).
2. Pick an edition/version supporting manual or automated Collaborator.
3. Design a positive control proving the worker fetches valid URLs.
4. Design a negative control where unallowlisted URLs are rejected.
5. Create a test ledger assigning unique Burp tokens per case.
6. Record request ID, user alias, build SHA, and expected responses.
7. Set polling timing based on queue SLA.
8. Identify evidence proving egress origin.
9. Define handling if callbacks vanish when the health check fails.
10. Write a regression assertion after fixing the allowlist.

### 46.1. Sample Solution

```yaml
# Illustrative test design record; NOT a Burp config.
lab:
  run: OAST-008-LAB
  target: "https://staging.example.test/api/v1/lab/url-preview"
  caller: "user-A-test"
  collaborator: "approved-private-receiver"
  case_positive:
    input_url: "<burp-generated-token-on-allowed-test-host>"
    expect: "worker HTTPS callback after queue"
  case_negative:
    input_url: "<burp-generated-token-on-denied-test-host>"
    expect: "policy deny, no app-originated callback"
  evidence:
    - "Burp interaction IDs"
    - "worker correlation logs"
    - "staging build SHA"
  safety:
    - "synthetic-only"
    - "no internal or metadata URL"
    - "no production run"
```

This exercise does not seek allowlist bypasses; negative controls verify via **response policy + logs**, not purely missing callbacks.

## 47. Exercise C — Privacy Rules and Broken Collectors

An organization relies on the default public Collaborator. A new internal rule requires all callback metadata to stay inside managed networks. Some developers propose turning Collaborator off while keeping scans marked "passed"; another group proposes opening unrestricted production egress.

Answer:

1. Why do neither option satisfy requirements if OAST coverage is mandatory?
2. What does a private Collaborator design need for DNS authority, event capture, and polling?
3. What controls apply to HTTP/SMTP payloads?
4. Why does an IP-only setup fail full DNS-based detections?
5. If public is blocked, what is the current run status?
6. Which health checks are required on both client and target?
7. How do you migrate to private without leaking payload secrets?
8. Who owns operations, patching, and incident response?
9. What is the regression plan after switching receivers?
10. When may OAST legitimately be marked `NOT_APPLICABLE`?

**Hint:** When OAST is mandatory, you need an authorized/verified collector or a formal risk-accepted limitation. Never open production egress recklessly, and never report PASS when the collector is disabled.

## 48. Exercise D — Designing a CI Quality Gate

Suppose DAST has 12 mandatory OAST cases: 9 pass, 1 lacks auth, 1 hit blocked target egress, and 1 hit receiver polling timeouts. Burp Scanner flagged zero High issues.

**Questions:**

1. Was 12/12 OAST coverage achieved?
2. Why doesn't 0 High issues pass the gate?
3. Does each gap belong to health, coverage, or finding triage?
4. When should you rerun, and with what markers?
5. How do you prevent callbacks leaking from an earlier run?
6. Do you need a positive-control regression before retrying?
7. Do Burp DAST API scans and Semgrep/CodeQL SAST replace OAST?
8. Write the consolidated status and release decision.

### 48.1. Answer

\[
Coverage_{verified}=9/12=75\%.
\]

Status is `REQUIRED_COVERAGE_MISSING`, encompassing `AUTH_NOT_READY`, `TARGET_EGRESS_NOT_AVAILABLE`, and `POLLING_UNAVAILABLE`. You cannot claim full safety or coverage; fix root causes and retest with **fresh payloads**, fresh correlation, and positive controls. If policy requires all 12 cases, the decision is **BLOCK/REVIEW**—never `0 High = PASS`.

## 49. Checklist Before Trusting Any OAST Result

| Group | Acceptance Question |
|---|---|
| **Authorization** | Are target, receiver, protocols, and window explicitly approved? |
| **Product** | Does the running edition/version support Collaborator and intended checks? |
| **Receiver mode** | Does Public/Private/Disabled comply with data governance? |
| **DNS/private setup** | Are authoritative DNS, NS/A/AAAA, and wildcard resolution working? |
| **TLS/polling** | Does the client poll over TLS and retrieve interactions? |
| **Egress** | Is the target/worker permitted to reach the receiver per policy? |
| **Health check** | Did both client channel and target positive control pass? |
| **Scope** | Avoided internal, loopback, metadata, and unauthorized production targets? |
| **Synthetic data** | Zero PII, tokens, or file contents embedded in callbacks? |
| **Unique tokens** | Fresh Burp-generated payload used per case and run? |
| **Time window** | Queue SLA, poll interval, retries, and deadline explicitly bounded? |
| **Auth state** | Did the user/role stay valid when background jobs ran? |
| **Origin** | App worker vs. DNS resolver/proxy/link scanner verified? |
| **Protocols** | DNS-only, HTTP(S), and SMTP classified accurately? |
| **Evidence** | Burp interaction ID, request ID, app logs, and build SHA aligned? |
| **Controls** | Positive and negative controls specify expected protocols? |
| **Deduplication** | Retry events merged rather than spawning duplicate findings? |
| **False negatives** | Accounted for DNS cache, firewalls, proxies, outages, missed windows? |
| **False positives** | Ruled out middleware/prefetcher misattribution? |
| **Finding severity** | Policy violation and impact established beyond bare callback? |
| **CI health** | Collector/polling failures never masked as 0 alerts PASS? |
| **Artifacts** | CSV/Base64/emails/logs redacted with proper ACLs and retention? |
| **Remediation** | URL allowlists, redirects, egress, and permissions fixed at root cause? |
| **SAST complement** | CodeQL/Semgrep checked source flows without replacing runtime proof? |
| **Retest** | Fresh payloads, new app build, matching controls, and regressions? |
| **Documentation** | Limitations plus owners/deadlines for gaps clearly recorded? |

## 50. Official Sources and Version Verification

| Source | What to Verify Upon Deployment |
|---|---|
| [Burp Collaborator overview](https://portswigger.net/burp/documentation/collaborator) | OAST principles across Burp Suite Professional and DAST. |
| [Desktop Collaborator tool](https://portswigger.net/burp/documentation/desktop/tools/collaborator) | Generating payloads, Poll now, filtering/exporting, and Intruder. |
| [Getting started with Collaborator](https://portswigger.net/burp/documentation/desktop/tools/collaborator/getting-started) | Manual workflow in an authorized lab. |
| [Collaborator server](https://portswigger.net/burp/documentation/collaborator/server) | DNS, HTTP(S), SMTP, public/private/disabled modes. |
| [Typical uses](https://portswigger.net/burp/documentation/collaborator/uses) | External interaction classes and inference limits. |
| [Collaborator data security](https://portswigger.net/burp/documentation/collaborator/server/security) | Retrieval security, token isolation, public SMTP/email risks. |
| [Collaborator project settings](https://portswigger.net/burp/documentation/desktop/settings/project/collaborator) | Public/private/disabled, health checks, TLS polling. |
| [Deploy private Collaborator](https://portswigger.net/burp/documentation/collaborator/server/private) | Domains, DNS, ports/firewalls, closed networks. |
| [Private server configuration](https://portswigger.net/burp/documentation/collaborator/server/private/configuring) | TLS, polling interfaces, retention/message limits. |
| [Burp Suite DAST custom scan config](https://portswigger.net/burp/documentation/dast/user-guide/reference/custom-scan-config-settings) | Collaborator types in DAST. |
| [Burp Suite DAST CI/CD integration](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd) | CI-driven scans and integration options. |
| [CI-driven scans](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd/ci-driven-scans) | Docker scanner, config YAML, JUnit/Burp XML. |
| [DAST API overview](https://portswigger.net/burp/documentation/dast/user-guide/api-documentation) | GraphQL/REST, roles, API users, and automation. |

Verify all button labels, settings, and product names against your **deployed version/edition**; examples here exist solely for learning and lab test design, never implying live callbacks occurred.

## 51. Summary

**Out-of-band interactions are a complementary source of DAST evidence, not a shortcut to declaring vulnerabilities.** Burp Collaborator surfaces DNS, HTTP(S), and SMTP activity invisible in the original HTTP response. However, **DNS-only does not prove an HTTP fetch**, **an HTTP callback does not automatically prove a trust-boundary violation**, and **missing callbacks do not prove safety** unless client polling, target DNS/egress, auth, and background jobs are verified.

A trustworthy OAST check requires: **(1)** two authorized scopes (target and callback destination), **(2)** unique secret-free markers paired with health checks and positive controls, **(3)** log correlation and negative controls ruling out proxies, link scanners, and retries, **(4)** policy-based impact/risk triage, and **(5)** CI outcomes separating capability, coverage, and findings.

In **DEVSECOPS_SAST_DAST**, use **Burp Suite** or **ZAP** to observe live runtime behavior, paired with **Semgrep and CodeQL** to trace user input into outbound network clients in source where rules/queries apply. For OAST, treat **PASS within verified scope** as valid only when all checks hold; collector outages, missing permissions, out-of-scope callbacks, missing roles/endpoints, and timeouts must be reported honestly rather than flattened into "0 High = safe."
