# Redacting Credentials, Cookies, and Personal Data in Diagnostic Evidence

> **Chapter:** Observability and Diagnostics  
> **Scope:** HTTP request–response exchanges and diagnostic evidence used to investigate errors across client, proxy, gateway, and server.

A technical support request often starts with "Please send the request/response, Network screenshot, or logs to inspect the error." That evidence is vital for analyzing URLs, methods, status codes, headers, bodies, HTTP versions, redirects, caching, and transport errors. Yet it can also contain **passwords, access tokens, session cookies, personal data, and business payloads**. Pasting it verbatim into an issue, email, bug tracker, or chat channel can inadvertently grant recipients access to accounts or data they should not see.

This lesson explains how to **retain the technical signals needed for HTTP diagnostics** while removing or replacing sensitive values before storing or sharing evidence. The goal is not to erase everything: good evidence still shows which request failed, at which step, whether the fault is HTTP or network, and whether headers, body, redirects, content negotiation, or caching are involved.

## 1. What Is HTTP Diagnostic Evidence and Why Is It Risky?

**Diagnostic evidence** is any data recorded from a request–response interaction to investigate an incident, such as:

- Raw request/response data: request line, status line, headers, and body.
- Logs from a Java application, HTTP client, servlet filter, reverse proxy, API gateway, or load balancer.
- **HAR** (HTTP Archive) exports and the browser Developer Tools **Network** panel.
- `curl` commands copied from the browser, `curl -v` or `curl --trace` output, Postman exports, or API testing tools.
- Distributed traces/spans, APM logs, OpenTelemetry telemetry, error reports, and screenshots.
- Packet captures or TLS-decrypted proxy data collected in an authorized environment.

Each source records data differently. Some tools log only metadata, whereas others record **entire request/response headers, query strings, cookies, or bodies**. Never assume data marked "debug only" is automatically safe.

For example, a `GET /v1/profile` request returns `401 Unauthorized`. Support only needs the endpoint, status, approximate timestamp, authentication scheme used, and request ID. They **do not need the value** of the access token or cookie. If a HAR file contains those values, attaching an unvetted HAR can leak active login sessions.

### Distinguish Three Practices

| Practice | Meaning | Effect when sharing |
|---|---|---|
| **Do not collect** (*data minimization*) | Avoid recording sensitive data in the first place | Highest priority: data absent from logs cannot leak from logs |
| **Hide or strip** (*redaction*) | Replace values with placeholders or drop fields before publishing evidence | Appropriate when the original value is not needed |
| **Pseudonymization** | Use substitute identifiers to correlate events without revealing the original value | Still linkable to individuals; not equivalent to full anonymization |

In practice, **not collecting** is safer than **collecting and redacting later**. Raw log archives, cached copies, temporary files, or screenshots may still retain uncleaned data.

## 2. Identifying Sensitive Data Across All Parts of HTTP

The `Authorization` header is not the only hazard. The same secret can appear multiple times: in URLs, headers, bodies, responses, redirects, and concatenated logs from multiple sources.

| Location in message | Common examples | Why it must be controlled |
|---|---|---|
| **URL — query string** | `?access_token=...`, `?api_key=...`, `?email=...`, recovery or authorization codes | URLs readily appear in logs, history, analytics, `Referer`, or screenshots |
| **URL — path** | `/users/123456789`, `/customers/user@example.test`, order numbers | Personal identifiers or business IDs can be recorded verbatim |
| **Request headers** | `Authorization`, `Proxy-Authorization`, `X-API-Key`, `Cookie`, custom secret headers | May carry credentials used to authenticate or hijack sessions |
| **Response headers** | `Set-Cookie`, `Location` carrying codes/tokens, custom token headers | Server may issue new sessions or place secrets in redirect URLs |
| **Request body** | `password`, `otp`, JSON, forms, GraphQL variables, XML, multipart uploads | Contains credentials, personal data, or attached files |
| **Response body** | Customer profiles, addresses, verification codes, payment details, echoed input in errors | Can contain sensitive data regardless of `200`, `400`, or `500` status |
| **Metadata and traces** | IP, `X-Forwarded-For`, `Forwarded`, user ID, device, timestamps, `baggage` | Can identify, locate, or link an individual's activity |
| **Screenshots and exports** | HAR, Network screenshots, "Copy as cURL", trace files, CSV, compressed logs | Can capture off-screen fields or hidden metadata |

**Tokens must be treated like passwords within the scope of the permissions they grant.** For HTTP Basic, Base64 strings are reversible encoding, **not security encryption**. For Bearer tokens, JWTs, or session IDs, never assume they are safe to publish just because they look random or are signed. A JWT can contain sensitive claims in its decodable payload; even when claims are non-sensitive, **the whole token** can still be replayed to access the API until it expires or is revoked.

**Cookies are also potential credentials.** The `HttpOnly` flag prevents page JavaScript from reading the cookie via normal DOM APIs; it does not make the cookie value safe inside a HAR file, HTTP request dump, or server log. `Secure` and `SameSite` flags likewise do not replace redacting cookies before sharing evidence.

Personal data includes direct identifiers (full name, email, phone, address) and indirectly linkable data (IP address, account, order ID, device ID, location, activity history). A `request_id` or `trace_id` may be necessary to correlate logs, yet viewer access and retention still need limits because it can lead to other records.

## 3. What Can You Keep Without Sharing Raw Values?

When investigating an HTTP failure, define the **technical question first**, then collect only the evidence needed to answer it.

| Diagnostic question | Usually sufficient evidence | Information to avoid logging verbatim |
|---|---|---|
| Did the client call the right API? | Method, publishable hostname, **route template** such as `/v1/orders/{orderId}` | URLs with query tokens, emails, real IDs |
| Why did it return `401` or `403`? | Status, auth scheme type, `auth_present=true`, non-sensitive error code, request ID | Passwords, `Authorization`, session cookies, OTP codes |
| Did cache serve the wrong response? | Inspected `Cache-Control`, `ETag`, or `Vary`, status `304`, cache flow | `ETag` embedding user IDs/tokens or personal content |
| Where did the redirect go wrong? | Redirect count, `301`/`302`/`307`/`308` status, **sanitized** scheme/host/path | `code`, `state`, tokens inside `Location` query |
| Did content negotiation fail? | `Accept`, `Content-Type`, `Accept-Encoding`, `406`/`415` status | Request body, custom headers holding customer info |
| Why couldn't client/server communicate? | DNS/TLS/timeout/reset classification, HTTP protocol, duration, correlation ID | Traces carrying cookies, payloads, or secret URLs |
| Did the service return an invalid schema body? | JSON schema, allowed field names, data types, sizes, summary or synthetic fixture | Real JSON containing emails, addresses, payment details |

A **route template** is the endpoint pattern, such as `/v1/users/{userId}`. It differs from the concrete path `/v1/users/83924`. Only record a template when an actual system-defined pattern exists; arbitrarily rewriting paths post-hoc without checking can obscure routing bugs.

Even seemingly harmless data—internal hostnames, IP addresses, millisecond-precision timestamps, a trace ID, or an `ETag`—must be evaluated against the sharing audience. For audiences outside the operations team, further masking may be warranted.

## 4. Example of Sanitizing an HTTP Request and Response

Hypothetical scenario: the frontend places an order and receives an error after sending a request with a token, cookie, and email. The snippets below are **illustrative data** containing no real credentials.

### 4.1. Raw Evidence That Must Not Be Forwarded

```http
POST /v1/orders?campaign=autumn&customerEmail=demo%40example.test HTTP/1.1
Host: api.example.test
Authorization: Bearer EXAMPLE_ACCESS_TOKEN
Cookie: session=EXAMPLE_SESSION; locale=vi
Content-Type: application/json
X-Request-Id: req-demo-17

{"customerEmail":"demo@example.test","deliveryAddress":"EXAMPLE_ADDRESS","productId":"sku-27","quantity":2}
```

```http
HTTP/1.1 302 Found
Location: https://app.example.test/checkout/callback?code=EXAMPLE_ONE_TIME_CODE
Set-Cookie: session=EXAMPLE_NEW_SESSION; HttpOnly; Secure; SameSite=Lax
Cache-Control: no-store
```

Even in a synthetic example, real logs structured like this would expose **tokens, session cookies, email addresses, delivery addresses, and one-time redirect codes**.

### 4.2. Redacted Evidence Safe for Technical Discussion

```http
POST /v1/orders?campaign=autumn&customerEmail=[REDACTED_EMAIL] HTTP/1.1
Host: api.example.test
Authorization: [REDACTED_SECRET]
Cookie: [REDACTED_COOKIE]
Content-Type: application/json
X-Request-Id: req-demo-17

{"customerEmail":"[REDACTED_EMAIL]","deliveryAddress":"[REDACTED_ADDRESS]","productId":"sku-27","quantity":2}
```

```http
HTTP/1.1 302 Found
Location: https://app.example.test/checkout/callback?code=[REDACTED_SECRET]
Set-Cookie: [REDACTED_COOKIE]
Cache-Control: no-store
```

The `[REDACTED_*]` markers show that **the field was present, while its value was removed**. In practice, use consistent markers such as `[REDACTED]` or `<TOKEN_REMOVED>`, as long as readers cannot mistake them for replayable HTTP values. A redacted snippet is **diagnostic documentation**, not a verbatim replayable request.

Signals still preserved:

1. The request used `POST`, HTTP/1.1, and `Content-Type: application/json`.
2. Both an authorization header and cookie were present; you can also note `authorization_present=true`, `cookie_present=true` without exposing values.
3. The server returned `302`, redirected to the callback, and set a new cookie.
4. The response included `Cache-Control: no-store`—a detail that can be vital when analyzing login or checkout flows.
5. `X-Request-Id` illustrates how to tie a request to server logs; in real environments, share this ID only within authorized scopes.

When modifying a body, check metadata consistency: the old `Content-Length` no longer matches the modified body; `Content-Encoding`, checksums, signatures, `Digest`, or integrity headers may no longer apply. For **edited explanatory evidence**, drop stale headers or note explicitly "body modified." Never use a redacted sample for byte-for-byte comparison when debugging signatures or compression bugs.

## 5. Redaction Rules by Location

### 5.1. Request and Response Headers

**Strip the full value by default** for authentication headers, regardless of header name casing:

```text
Authorization: [REDACTED]
Proxy-Authorization: [REDACTED]
Cookie: [REDACTED]
Set-Cookie: [REDACTED]
X-API-Key: [REDACTED]
```

This list is non-exhaustive: applications may use `X-Auth-Token`, `Api-Key`, `X-Session-Id`, or custom headers. Build rules from the **actual API schema and contract**, not just a regex matching the word "password." If you need to prove a header existed, record the **header name** and a boolean presence flag, not its value.

You may retain HTTP semantic headers such as `Accept`, `Content-Type`, `Cache-Control`, `Vary`, and `Content-Encoding` after confirming they do not contain identifiers or internal secrets. Inspect `Location`, `Referer`, `Forwarded`, `X-Forwarded-For`, `Content-Disposition`, and custom response headers closely, as they can embed URLs, IPs, or filenames containing personal data.

### 5.2. URLs, Queries, and Paths

Parse URLs into **scheme, host, port, path, and individual query key/value pairs** before sanitizing. Do not merely search for `token=` in raw strings.

- For secret query keys such as `access_token`, `api_key`, `code`, `password`, `refresh_token`, `signature`: remove the value; depending on policy, drop the entire key/value pair.
- For emails, phone numbers, or identifiers in query parameters: replace values with placeholders. Check for repeated keys and naming variants like `customer_email` or `emailAddress`.
- For identifiers in paths: use an existing route template or replace only the sensitive segment.
- For URLs embedded in `Location` and `Referer` headers: apply the **same rules** as the request-line URL.
- Do not overlook fragments, URLs containing `user:password@host`, or URLs URL-encoded/Base64-encoded inside another parameter.

Example:

```text
Before: GET /v1/accounts/83924?email=demo%40example.test&debug=true
After:  GET /v1/accounts/{accountId}?email=[REDACTED]&debug=true
```

In new logging setups, recording `http.route=/v1/accounts/{accountId}` (or equivalent) directly is usually better than logging `url.full` and trying to scrub it afterward.

### 5.3. JSON, Form, XML, and Multipart Bodies

If you need to preserve structure to debug serialization or content negotiation, **parse according to the format** and strip sensitive fields at all nesting levels:

```json
{
  "orderId": "[REDACTED_ID]",
  "customer": {
    "email": "[REDACTED_EMAIL]",
    "phone": "[REDACTED_PHONE]"
  },
  "items": [
    {"sku": "sku-27", "quantity": 2}
  ],
  "payment": "[REDACTED_OBJECT]"
}
```

Account for JSON arrays, GraphQL `variables`, dynamic keys, `application/x-www-form-urlencoded` forms, multipart uploads with files, and XML attributes/text nodes. For unstructured payloads or binary files, **omit the body by default**; record `body_present=true`, MIME type, size, or a synthetic schema/fixture if truly useful for debugging.

Never treat error responses as automatically safe. Servers sometimes echo back emails, original bodies, filenames, tokens, or stack traces containing private data on `400` or `500`. Control response logging with the same rigor as request logging.

### 5.4. Screenshots, HARs, and Tool Exports

In DevTools, a single request spans multiple tabs: **Headers**, **Payload**, **Preview**, **Response**, **Cookies**. Hiding one area on screen does not make a HAR export clean, because HAR saves fields that are not currently visible.

Before sharing:

1. Prefer screenshots showing only the relevant section, or export only approved metadata.
2. When screenshots are needed, **crop out unnecessary regions**; cover remaining sensitive data with solid opaque rectangles and flatten the image. Inspect the final file to ensure no text layers or embedded metadata remain.
3. For HAR/JSON/log files, check the entire file and related entries, not just the visible line—including `request.cookies`, `response.cookies`, `postData`, `text`, `headers`, and URLs.
4. Re-open **the exact file you are about to send** to verify no tokens, cookies, emails, phone numbers, uploads, or secret URLs remain.

**"Copy as cURL" is unsafe by default:** the copied command often includes `Authorization`, `Cookie`, and the body. Pasting it into an issue, document, or shell history can expose credentials. Redact before sharing and be mindful of where the command is stored. Likewise, `curl -v` or `curl --trace` can emit headers and payload bytes depending on version and options; never assume they produce clean logs.

## 6. Intentional Collection Instead of Logging Full Requests

A diagnostic record for an HTTP failure can often be condensed to fields like:

```json
{
  "event": "http_client_response",
  "method": "POST",
  "route": "/v1/orders",
  "http_version": "HTTP/2",
  "status": 403,
  "duration_ms": 184,
  "response_content_type": "application/problem+json",
  "auth_present": true,
  "request_body_logged": false,
  "correlation_id": "diag-example-17"
}
```

This is an **illustrative log structure**, not real contact or identity data. It captures protocol, method, route, error code, duration, content type, and whether auth was present, without storing tokens, cookies, query strings, or bodies.

In a Java application, an observability helper can be designed to accept only controlled metadata:

```java
public final class HttpDiagnosticLog {
    private HttpDiagnosticLog() {}

    // routeTemplate must come from an allowed route list, never raw URL/path.
    public static void record(
            String method,
            String routeTemplate,
            int status,
            long durationMs,
            String correlationId) {
        System.out.printf(
            "method=%s route=%s status=%d duration_ms=%d correlation_id=%s%n",
            method, routeTemplate, status, durationMs, correlationId);
    }
}
```

This illustrative method intentionally **does not accept** `HttpRequest`, request headers, body, or full URL, making accidental full-payload logging harder. However, `routeTemplate` and `correlationId` must still be system-supplied and validated; passing raw user input into either parameter can still leak data or allow log injection. In production, use structured logging, safe encoding, and access controls instead of formatting untrusted strings.

In real applications, logging interceptors/filters should focus on:

- **Method and route template** rather than full URLs with queries.
- **Status code, categorized network error, HTTP version, and processing duration.**
- **Allowlisted headers** or presence flags for sensitive headers, rather than the entire header map.
- **Size** or schema instead of body content, unless there is a clear, authorized reason to collect more.
- **Policy-governed trace/correlation IDs** for cross-referencing client, gateway, and service.

Avoid attaching secrets to trace `span attributes` or `baggage`; trace attributes can propagate across multiple services and land in separate observability backends.

### Minimal-Output `curl` Example

When you only need to confirm status and timing for a public or authorized test endpoint without printing body or headers:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'http_status=%{http_code} total_seconds=%{time_total}\n' \
  'https://api.example.test/health'
```

This measures basic signals. It **does not create a complete evidence bundle** for every failure: investigating redirects, TLS, or content negotiation may require selected metadata. Avoid printing real URLs containing tokens or sharing full verbose/trace output. Never embed secrets directly into shared commands, as shell history, process listings, and terminal logs can persist them.

## 7. Designing a Reliable Redaction Pipeline

A reliable redaction workflow should be **layered**:

```mermaid
flowchart TD
  A[HTTP request/response occurs] --> B{Need raw content?}
  B -->|No| C[Collect approved metadata only]
  B -->|Yes, approved| D[Collect minimally in protected zone]
  D --> E[Parse URL, headers, body structurally]
  E --> F[Strip credentials, cookies, PII, private fields]
  F --> G[Inspect final export]
  C --> G
  G --> H{Sensitive data remains?}
  H -->|Yes| E
  H -->|No| I[Share with appropriate scope and retention]
```

**Step 1 — Define the goal.** Example: finding why `POST` receives `415 Unsupported Media Type`. Here `Content-Type` and a synthetic payload format are more useful than real customer records.

**Step 2 — Default to allowlisting.** Specify allowed fields upfront. A blocklist covering only `password` and `token` misses new fields such as `sessionKey`, `clientSecret`, `loginCode`, or custom headers.

**Step 3 — Parse structurally.** Parse HTTP headers case-insensitively by name; parse URLs by component; parse JSON, forms, and XML according to their data models. Watch out for encoded values, repeated keys, nested fields, escape sequences, and proxy-injected headers. Plain regex across an entire file is only a secondary safeguard, **insufficient to guarantee complete redaction**.

**Step 4 — Check both directions.** Both request and response can carry secrets—especially `Authorization` in requests and `Set-Cookie` and `Location` in responses. Error bodies and redirect responses are also in scope.

**Step 5 — Test with synthetic fixtures.** Test tokens in headers, queries, nested JSON, mixed-case keys, multi-pair cookies, values carried across redirects, and URL-encoded strings. Use fake tokens, never real login sessions, when testing redaction logic.

**Step 6 — Share only verified exports.** Re-open the final file or image and verify no real values remain. Limit audience, retention, and export destinations per organizational policy. If raw records must be kept for investigation, store them separately under restricted access; never attach them alongside the sanitized copy.

### Caution When Replacing Tokens with Hashes

If you need to know whether two requests used **the same** identifier, consider a controlled, keyed pseudonym—such as HMAC with a system-managed secret key:

```text
real userId     -> controlled pseudonym
first request   -> actor_7f3c...
second request  -> actor_7f3c...
```

Only use this when correlation is necessary and storage scope is clearly defined. Plain unsalted hashes like `SHA-256(email)` **do not automatically anonymize safely**: emails, phone numbers, and low-entropy spaces are vulnerable to dictionary/rainbow lookup. Pseudonyms remain linkable data; anyone with access to the key or mapping can recover identity links. When correlation is unnecessary, `[REDACTED]` is usually preferable.

## 8. Common Redaction Mistakes

| Seemingly safe practice | Actual problem | How to handle it |
|---|---|---|
| Redacting only the `Authorization` header | Cookies, query tokens, request bodies, or responses still hold secrets | Cover the full request **and** response surface |
| Masking only what is visible in the Network tab | HAR exports or "Copy as cURL" include hidden fields | Inspect the actual final exported file |
| Masking only the last few characters of an access token | Partial tokens, JWT claims, or prefixes can still leak info and are hard to verify safe | Strip the entire value unless a specialized policy specifies otherwise |
| Logging full URLs for every request | URLs may contain emails, passwords, auth codes, or secret queries | Log route templates and allowlisted query keys |
| Logging full bodies on `5xx` errors | Error paths carry personal data too—sometimes more than success paths | Capture schema, size, and error type; expand only under tight control |
| Regex matching only `password` | Misses other field names, nested objects, URL encoding, and custom headers | Allowlists + structural parsers + verification |
| Storing email hashes as "anonymous" | Susceptible to dictionary attacks or cross-record linkage | Use controlled keyed pseudonyms with strict access and purpose limits |
| Covering cells with an overlay in an editable document | Underlying text or metadata remains intact beneath the overlay | Remove/sanitize at the source and flatten/verify the export |
| Leaving temporary debug logging enabled | Logs may record raw headers/bodies indefinitely | Restrict permissions, scope, and TTL; disable and audit after debugging |

**Special note:** `401`/`403` authentication and authorization failures often tempt developers into printing tokens to compare them; in most cases, all you need is token type, rounded/non-identifying issued/expiry timestamps, claim/schema names, and the verifier's safe failure reason. Never paste real bearer tokens into tickets for others to replay.

## 9. What to Do If Unredacted Evidence Is Accidentally Shared

Once a value appears in a chat channel, issue tracker, document, or logging system, it may have been backed up, indexed, or copied. **Deleting a visible message does not guarantee copies and access are gone.**

Practical response steps proportional to the incident:

1. **Stop further sharing** and determine what data was exposed, where it was sent, who could view it, and the exposure window.
2. If an access token, API key, session cookie, or password leaked, **revoke or rotate** the credentials using the system's mechanism; terminate affected sessions if needed. Do not rely on a token "looking like it will expire soon."
3. Notify security/data stewards per internal incident procedures; review access logs and anomalous usage within authorized bounds.
4. Restrict or purge the evidence wherever possible, including attachments, log copies, public links, and systems with separate retention stores.
5. Replace with a **sanitized version**, and record the root cause to strengthen collection, redaction, and pre-share review rules.

For personal data, handling must follow your organization's privacy and incident response requirements. Never assign arbitrary retention timelines or dismiss an exposure as non-critical solely because it occurred in a test environment: test environments sometimes contain real accounts or data.

## 10. Practice: Finding Sufficient Diagnostic Signals

### Scenario A: HTTP 401 After Frontend Deployment

Available data: endpoint, method, request ID, status `401`, `Authorization: Bearer ...`, session cookie, and error response body.

**Safe to share:** method, route template, status, timestamp, controlled request ID, `authorization_present=true`, reviewed server error code. **Do not share:** Bearer token, cookies, or bodies that may echo user data. If a missing scope is suspected, report the missing scope/check name without private data; never send the real token.

### Scenario B: 302 Redirect Causes Callback Failure

The `Location` header looks like `/callback?code=...&state=...`. Is keeping `Location` verbatim safe?

**Answer:** No. Authorization `code` and `state` can be sensitive or protect login flow integrity. Keep status `302`, sanitized callback destination, the **names** of relevant parameters, and present/absent flags, while stripping real values. If matching checks are needed, perform server-side comparisons in a controlled environment rather than exposing raw strings.

### Scenario C: API Returns 415 Unsupported Media Type

The client sent `Content-Type: text/plain`, while the server expected `application/json`. Do you need to share the body containing customer details?

**Answer:** Usually no. `Content-Type`, status `415`, method, and a synthetic schema/fixture are enough to identify the content negotiation bug. Only collect real payloads if synthetic reproduction genuinely fails and secure handling is authorized.

### Scenario D: Comparing Whether Two Requests Belong to the Same User

Should you put email or `SHA-256(email)` on a shared dashboard?

**Answer:** Not by default. First check whether a controlled session correlation ID, request ID, or short-lived pseudonym suffices. If user linkage is strictly required, design a keyed pseudonym with restricted access and retention. Unsalted email hashes can be reversed via dictionary lookup and linked.

### Scenario E: After Taking a Network Screenshot and Masking Cookies, Is the HAR Safe?

**Answer:** You cannot assume so. A HAR is an independent data file that may hold cookies, request/response headers, query strings, and bodies—including values not visible in the screenshot. Sanitize the **actual HAR file**, then re-open the exported file to inspect it; better yet, extract only the metadata you need.

## 11. Pre-Share Checklist Before Moving Evidence Outside Your Working Scope

- [ ] I know the exact HTTP question to answer and selected the minimal data needed to answer it.
- [ ] URLs, paths, queries, and all `Location`/`Referer` headers were checked and secrets/identifiers redacted.
- [ ] `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API keys, and custom secret headers had their values stripped.
- [ ] Request **and** response bodies, including `4xx`/`5xx` errors, were reviewed; attachments were handled separately.
- [ ] IPs, usernames, emails, phone numbers, addresses, IDs, and linkable data were handled appropriately for the sharing scope.
- [ ] Evidence still retains method, status, semantic headers, redirect/cache details, protocol version, and needed error classifications.
- [ ] If the body was altered, size, encoding, and integrity headers were updated, removed, or annotated.
- [ ] I **re-opened the final exported artifact** (HAR, image, log, cURL, document), not just the draft.
- [ ] Access permissions, retention, and sharing channels are appropriate; raw records, if any, remain isolated in a protected environment.

**Key takeaway:** The best HTTP diagnostic evidence is not the longest dump. It is the record **sufficient to pinpoint the failing step in the request–response journey**—URL/route, method, status, semantic headers, body/schema when needed, redirects, caching, protocol, and connection—while **never exposing tokens, cookies, or personal data**.
