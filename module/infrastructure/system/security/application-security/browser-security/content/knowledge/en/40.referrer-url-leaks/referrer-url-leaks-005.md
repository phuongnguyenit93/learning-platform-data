# URLs in Logs: Preventing Sensitive Data Leaks via Access Logs and Telemetry

## 1. Why Are URLs in Logs a Security Issue?

When a browser sends a request to a website, the URL typically passes through many components: web servers, reverse proxies, load balancers, CDNs, Web Application Firewalls (WAFs), API gateways, monitoring systems, and analytics platforms. Many of these components record the URL to troubleshoot errors, measure performance, or detect attacks.

A URL can contain sensitive data in the path or query string: access tokens, password reset codes, one-time verification codes, emails, phone numbers, order IDs, session identifiers, or signed URL signatures. If systems write the raw URL to logs, that data can be replicated to SIEMs, APMs, archives, backups, and support tools.

A URL that exists for only a few seconds can still leave copies of the data around for months. Operators, logging providers, or anyone with log-read permissions could see credentials that users and applications assumed were sent only to the endpoint.

**URLs in logs** become a risk whenever logs record more data than needed for operations. This lesson guides you through identifying where URLs appear, designing safe logging, masking sensitive data before writing, and responding when secret URLs have already been stored.

After this lesson, you will be able to:

- Explain which components can record a request's URL.
- Distinguish between request target, query string, and fragment.
- Identify tokens, PII, and capability URLs at risk of exposure.
- Design structured logging using an allowlist.
- Redact query parameters and path segments before writing logs.
- Configure reverse proxies to avoid logging raw request lines.
- Protect OAuth callbacks, password reset links, and signed URLs.
- Audit logs across CDNs, WAFs, API gateways, APMs, and browser telemetry.
- Respond when a secret has appeared in logs.

## 2. What Components Make Up a URL?

A URL can be described by its components:

```text
https://app.example.com/orders/123?view=full&email=user@example.com#details
└─┬─┘   └──────┬────────┘ └──┬────┘ └──────────────┬──────────────┘ └──┬──┘
scheme        authority     path                 query              fragment
```

| Component | Example | Can appear in HTTP requests to the server? |
| --- | --- | --- |
| Scheme | `https` | Not part of a typical request-target; infrastructure may know it from the connection or an absolute-form request. |
| Authority | `app.example.com` | May appear in Host/`:authority` or an absolute-form request. |
| Path | `/orders/123` | Yes. |
| Query | `?view=full&email=...` | Yes. |
| Fragment | `#details` | Not sent in the HTTP request-target. The browser keeps the fragment client-side. |

Servers normally receive the path and query in the request target. Reverse proxies or CDNs may log the full URL, host, query, or raw request line. Browser history and JavaScript can see the fragment as well.

### 2.1 Query Strings Are Often Logged with Access Logs

Request:

```http
GET /reset-password?token=ONE_TIME_SECRET&email=person%40example.com HTTP/1.1
Host: app.example.com
```

An access log recording the intact request line can include both the token and the email. Many web servers and proxies have default log variables representing the request URI or request line including the query string.

### 2.2 Fragments Do Not Reach the Server but Can Still Leak

Given the URL:

```text
https://app.example.com/callback#access_token=SECRET
```

The browser does not send the fragment in HTTP requests to the server. However, the fragment can still appear in:

- Browser history and the address bar.
- JavaScript via `location.href` or `location.hash`.
- Analytics, session replay, or error reporting recorded by frontend code.
- Screenshots, clipboards, support tickets, or user-shared content.

Do not put tokens in fragments merely because server access logs do not receive them. Same-page scripts can still read fragments, and some legacy flows used to pass tokens via fragments.

### 2.3 HTTPS Does Not Hide URLs from Your Own Infrastructure

HTTPS encrypts data in transit between TLS endpoints. Reverse proxies, CDNs, or servers that terminate TLS still see the request target and can write it to logs. HTTPS does not prevent internal logs, APMs, or analytics from storing query strings.

## 3. Types of Data That Should Not Appear in URL Logs

Treat URLs as data that can be recorded, shared, and stored long-term. The following categories must be removed or transformed before logging:

| Data | Example | Impact if Exposed |
| --- | --- | --- |
| Access/refresh/ID tokens | `access_token`, `refresh_token`, `id_token` | Attackers can use tokens within their granted permissions and lifetime. |
| Session identifiers | `session`, `sid` | Can hijack sessions if the value remains valid and replayable. |
| Password/reset tokens | `password`, `reset_token`, `token` | Reset passwords or take over accounts. |
| OTP/challenges | `otp`, `code`, `state` | Can complete an authentication step if still valid and in the right context. |
| API keys/client secrets | `api_key`, `client_secret` | Consume services or access APIs under the application's identity. |
| Signed URLs | `X-Amz-Signature`, `sig`, `signature` | The URL can act as a capability granting read or write access to resources. |
| PII | email, phone, address, customer ID | Personal data exposure, behavioral linking, and data policy violations. |
| Business data | order ID, invoice ID, record ID | Can disclose activity or assist in resource enumeration. |

### 3.1 Not Only Parameters Named token Are Sensitive

Sensitive values can reside in the path:

```text
/users/person@example.com/invoices/INV-2026-001
/share/eyJhbGciOi...
/download/private-report?key=...
```

You cannot rely on a list of query parameter names to mask all data. Identify routes that may carry personal data or capabilities in the path and log route templates instead of actual values.

### 3.2 Encoded Values Are Still Sensitive Data

Percent-encoding only changes how characters are represented in a URL; it does not encrypt secrets. For example, `user%40example.com` is still an email; Base64URL or URL encoding of a token can still be decoded.

Do not treat URL encoding, Base64, UUIDs, or hard-to-read strings as protection. If a value can grant access, treat it like a credential.

## 4. Which Logs Can a URL Pass Through?

Not only the application writes access logs. A request can be logged at many layers:

```mermaid
flowchart TD
    B["Browser"] --> E["CDN / Edge"]
    E --> W["WAF / Bot protection"]
    W --> L["Load balancer"]
    L --> P["Reverse proxy / API gateway"]
    P --> A["Application server"]
    A --> S["Service / database"]
    E --> O["Observability pipeline"]
    W --> O
    P --> O
    A --> O
    O --> R["APM / SIEM / Log storage"]
```

| Component | Data That Can Be Logged |
| --- | --- |
| CDN/edge | Host, path, query, cache key, status, origin response. |
| WAF | Request URI, query arguments, rule matches, attack patterns. |
| Load balancer | Request line, host, path, status, timing. |
| Reverse proxy/API gateway | Original URI, normalized URI, upstream path, query. |
| Web server | Access logs, error logs, redirect targets. |
| Application | URL, route, exceptions, request objects, validation errors. |
| APM/distributed tracing | HTTP span URL, query, route, request attributes. |
| Analytics/session replay | Page URL, location, form values, or DOM state. |
| Support/debug tooling | URLs copied into tickets, screenshots, or chat. |

An application that redacts its own logs can still leak URLs at the CDN or APM. Audit the entire path and downstream copies.

## 5. Why Do Logs Often Over-Record Data?

Logging is often initially configured to optimize debugging:

- Recording the intact request line to see which request caused an error.
- Recording full URLs to distinguish between queries.
- Recording all request headers and bodies when tracing errors.
- Automatically collecting HTTP attributes in APM.
- Forwarding logs to third parties without filtering sensitive fields.
- Retaining logs longer than credential lifetimes.

These choices create cumulative risk. An access token may expire in 10 minutes, yet log entries containing the token can remain in archives, snapshots, exports, and SIEM systems.

### 5.1 Logging Creates a New Copy of Data

When a secret is written to a log, it gains:

- Another storage location and another group of people with read access.
- A separate retention and backup policy.
- A data-forwarding pipeline to collectors, APMs, or SIEMs.
- A broader search/export surface.
- A chance of being attached to incident tickets or reports.

Therefore, logging must be designed around data minimization just like APIs and databases.

## 6. Specific Risks of URLs in Logs

### 6.1 Credential Replay

If logs contain a still-valid bearer token or session ID, anyone reading the logs can use that credential to access APIs. With a signed URL, anyone possessing the link can download or upload objects within the signed timeframe and scope.

### 6.2 Account Takeover via Reset Links

Reset links typically contain a single-use token. If access logs or APMs record the URL, someone with log-read access could use the link before the account owner if the token has not yet expired or been consumed.

### 6.3 PII Exposure and Behavioral Linking

Emails, phone numbers, search queries, or record IDs in URLs allow log readers to correlate an individual's activity across multiple services. Even without tokens, this data can still be sensitive.

### 6.4 Expanded Incident Blast Radius

A misconfiguration on a single endpoint can leak data across multiple places: application logs, edge logs, tracing, alerts, and support tickets. When an incident occurs, find all copies rather than merely fixing the application's log format.

## 7. Principles of Safe Logging Design

**Log only the fields needed for operations and investigation.** Use structured logging with an explicit schema instead of concatenating arbitrary URL strings.

An access log event might include:

| Field | Example | Notes |
| --- | --- | --- |
| `timestamp` | UTC timestamp | Use a consistent format. |
| `request_id` | Random ID | Used to correlate logs across services. |
| `method` | `GET`, `POST` | Usually non-sensitive. |
| `route` | `/orders/:orderId` | Route template, not raw path. |
| `status` | `200`, `401`, `500` | Useful for operations. |
| `duration_ms` | `42` | Useful for performance. |
| `service` | `orders-api` | Service name. |
| `auth_result` | `authenticated`, `denied` | Do not log credentials. |
| `subject_ref` | pseudonymous ID/HMAC | Only when needed and with key management. |

You do not need the entire URL to know which endpoint is slow. Route template, method, status, duration, and request ID usually suffice for most operational investigations.

### 7.1 Prefer Allowlists Over Denylists

Denylists try to guess every sensitive field name such as `token`, `secret`, `password`, `code`, and `key`. Attackers or applications may use other names, different casing, aliases, or embed values in the path.

Allowlists select only permitted fields to write, such as `method`, `route`, `status`, `duration_ms`, and `request_id`. All other fields are excluded by default. This reduces the risk of missing new data as the API evolves.

### 7.2 Log Route Templates, Not Raw URLs

Instead of:

```json
{
  "url": "/users/alice@example.com/reset?token=SECRET"
}
```

Log:

```json
{
  "route": "/users/:userId/reset",
  "method": "POST",
  "status": 202,
  "request_id": "req_7f31a9"
}
```

Obtain the route template from the matched router rather than using simple regex string replacement when paths have multiple encodings or dynamic segments.

### 7.3 Correlation IDs Instead of Raw Secrets

If you need to correlate a request with an incident, use a random request ID generated by a trusted system. Do not use tokens, session IDs, or URLs containing secrets as correlation IDs.

If you need to correlate a subject across logs, consider a pseudonymous identifier using HMAC with a separately managed key. Unkeyed hashes of emails or phone numbers are vulnerable to dictionary guessing; keyed HMAC reduces that risk, though the value remains linkable data requiring access control.

## 8. Redacting Query Strings Before Logging

If a system genuinely needs part of a query for investigation, parse the URL with a standard library, apply an allowlist of permitted parameters, and discard everything else. Do not use regex on raw URLs to search for `token=` because that can miss encoding, casing, duplicate parameters, or aliases.

### 8.1 Query Parameter Allowlists

For example, a search endpoint that allows logging only `page` and `sort`:

```javascript
function safeQueryForLog(requestUrl) {
  const url = new URL(requestUrl, "https://internal.invalid");
  const safe = new URLSearchParams();

  for (const key of ["page", "sort"]) {
    for (const value of url.searchParams.getAll(key)) {
      safe.append(key, value);
    }
  }

  return safe.toString();
}

console.log(
  safeQueryForLog("/orders?page=2&sort=recent&email=person%40example.com")
);
// page=2&sort=recent
```

This example illustrates a fixed allowlist. Values allowed to be logged still require length, format, and cardinality validation to prevent log injection or oversized entries.

### 8.2 When You Must Redact by Parameter Name

In legacy systems, it may be necessary to keep certain query keys while masking sensitive keys. In that case:

- Compare key names after parsing and normalizing under a single consistent rule.
- Handle duplicate parameters, not just the first value.
- Redact all known aliases regardless of query order.
- Do not log the raw URL at an earlier layer before redaction.
- Inspect nested URLs such as `redirect_uri` that carry their own queries.

Examples of names to strip may include `access_token`, `refresh_token`, `id_token`, `token`, `code`, `state`, `session`, `sid`, `password`, `reset_token`, `otp`, `api_key`, `client_secret`, `signature`, `sig`, and `X-Amz-Signature`. This list is only an extra defense layer; allowlisting logged fields remains more reliable.

### 8.3 Do Not Hash Secrets and Assume They Are Safe

Unkeyed hashes of low-entropy values such as emails, phone numbers, or short codes can be guessed. If correlation is needed, use HMAC with a separately managed secret key and a rotation plan. Do not log token digests without a clear operational requirement.

## 9. Structured Logging in Node.js Applications

Express example logging request ID, method, route, status, and duration. The middleware does not log `originalUrl`, query, headers, or body:

```javascript
import { randomUUID } from "node:crypto";

app.use((req, res, next) => {
  const startedAt = Date.now();
  const requestId = randomUUID();
  res.setHeader("X-Request-ID", requestId);

  res.on("finish", () => {
    const route = req.route?.path ?? "unmatched";

    logger.info({
      request_id: requestId,
      method: req.method,
      route,
      status: res.statusCode,
      duration_ms: Date.now() - startedAt
    }, "http_request");
  });

  next();
});
```

Place middleware appropriately relative to your router and framework. In Express, `req.route` is populated only after a route matches; if middleware terminates the response before the router, route may be `unmatched`. You can log route templates in handlers or use router-aware instrumentation.

### 9.1 Do Not Log the Entire Request Object

Avoid:

```javascript
// Unsafe: request object may contain URL, headers, and other data.
logger.info({ request: req });
logger.debug("request " + req.method + " " + req.originalUrl);
```

Debug middleware, serializers, or APMs may automatically expand objects and log more fields than expected. Construct a new log object from allowlisted fields.

### 9.2 Redact Authorization and Cookie Headers

If an APM or logger automatically collects headers, configure it to strip at least:

- `Authorization`
- `Cookie`
- `Set-Cookie`
- `Proxy-Authorization`
- System-specific API key headers

Do not mask only `Authorization: Bearer`; session cookies, refresh cookies, and custom headers can also be credentials.

### 9.3 Do Not Log Request Bodies by Default

POST bodies can contain passwords, OTPs, payment information, or personal data. Log only a reviewed allowlist schema, such as `operation_type` and `validation_result`; never record the entire body for debugging.

## 10. Configuring Reverse Proxies and Web Servers

Redaction must happen at every logging layer. If the application omits queries while the reverse proxy still logs the raw request line, secrets are still stored.

### 10.1 Nginx

In Nginx:

- `$request` is the request line and may contain the query string.
- `$request_uri` is the original URI including path and query.
- `$args` is the query string.
- `$uri` is the current normalized URI without the query string.

Avoid logging `$request` or `$request_uri` when queries may contain secrets. A minimal log format:

```nginx
log_format safe_access
  '$time_iso8601 '
  'request_id=$request_id '
  'method=$request_method '
  'uri=$uri '
  'status=$status '
  'request_time=$request_time';

access_log /var/log/nginx/access.log safe_access;
```

`$uri` excludes the query, yet can still contain emails, IDs, or tokens in the path. For sensitive routes, log only a route template or an upstream-provided controlled route label. Do not swap `$request_uri` for `$uri` and assume the path is safe.

### 10.2 Apache HTTP Server

In Apache, the `%r` format logs the request line and can include the query. `%U` logs the URL path; `%q` logs the query string. When queries are not needed, avoid `%r` and `%q`:

```apache
LogFormat "%t %a %m %U %>s %D" safe
CustomLog logs/access_log safe
```

`%U` still includes the path, which may contain PII or capabilities. Consider route mapping or excluding sensitive endpoints from detailed path logging.

### 10.3 API Gateways, Ingress, and Load Balancers

Inspect the access log, tracing, and error log configurations of each gateway/ingress. Some platforms automatically record full URLs or request attributes. Look for options to:

- Exclude query strings.
- Redact selected query/header fields.
- Log route templates instead of original paths.
- Disable request/response body capture for sensitive routes.
- Enable verbose tracing only temporarily, with approval and an end time.

Do not assume a single redaction setting applies automatically across all log sinks or agent versions.

## 11. CDNs, WAFs, APMs, and Analytics

Edge and observability products can record URLs before requests reach the application. Check each one:

| System | What to Check |
| --- | --- |
| CDN | Standard logs, real-time logs, cache keys, query forwarding, origin request logs. |
| WAF | Matched variables, request URI, query arguments, rule matches, sampled requests. |
| APM | HTTP span URLs, query attributes, exception context, distributed traces. |
| Error monitoring | Breadcrumbs, navigation URLs, network requests, replay payloads. |
| Analytics | Page location, campaign parameters, search terms, form capture. |
| Session replay | Address bar, DOM, form fields, network payloads, and custom events. |

### 11.1 Disable Sensitive Capture per Route

For `/auth/callback`, `/password/reset`, `/invite/accept`, or endpoints with signed links, configure APM/analytics to omit sensitive queries, bodies, and headers. If the system lacks sufficiently precise exclusions, disable auto-capture for those routes and emit minimal operational events separately.

### 11.2 Check Data Exports and Copies

Logs can be forwarded across multiple workspaces, regions, or vendors. Check:

- Collectors and pipeline transforms.
- Search indexes, data lakes, and SIEMs.
- Automated snapshots, backups, and exports.
- Dashboards, alerts, and incident tickets.
- Support/vendor access permissions.
- Downstream retention and data deletion mechanisms.

Redacting after data has reached storage does not erase copies created earlier.

## 12. OAuth Callbacks and Authorization Codes in URLs

The Authorization Code Flow typically redirects the browser back to the callback with query parameters containing an authorization code and `state`:

```text
https://app.example.com/oauth/callback?code=AUTHORIZATION_CODE&state=OPAQUE_STATE
```

Authorization codes are short-lived, single-use, and bound to the redirect URI; for public clients, PKCE binds the code to `code_verifier`. These properties reduce risk but do not make the code public data.

If reverse proxies, CDNs, or APMs log query strings, code and state can appear in logs. An attacker could try to exchange the code if they obtain it while still valid and satisfy protocol constraints.

### 12.1 Minimize Data at the Callback

- Do not log raw callback URLs.
- Redact `code`, `state`, `error_description`, and all authentication-related parameters.
- Do not load analytics, pixels, fonts, or third-party scripts on the callback page.
- Do not include the callback URL in error reports or session replay.
- Verify state and PKCE; do not use log masking as a substitute for protocol checks.
- After handling the callback, redirect to a clean URL without code/state.

Redirecting to a clean URL reduces how long the sensitive URL appears in browser UI/current history, but does not erase logs already recorded at the edge or server.

### 12.2 response_mode=form_post

Some authorization servers support `response_mode=form_post`, sending the authorization response via form POST rather than query string in a top-level redirect. This can reduce codes appearing in URL access logs, though it does not eliminate logging risk automatically: the request body could still be captured by application debug loggers, WAFs, or APMs.

Use it only when supported by the authorization server/client and after verifying cookie, SameSite, state, and callback compatibility. Regardless of response mode, never log codes, states, or token responses.

## 13. Password Resets and Magic Links

Password resets, invite acceptances, and magic links often use the URL as a bearer capability:

```text
https://app.example.com/password/reset?token=ONE_TIME_RESET_SECRET
```

Anyone possessing the link can complete the granted action while the token remains valid. Therefore, the link must be protected like a credential.

### 13.1 Designing Reset Tokens

- Generate high-entropy random tokens using a CSPRNG.
- Store only the token hash on the server if the design permits.
- Bind the token to the specific user and purpose.
- Set a short expiration and enforce single use.
- Invalidate the token after use or when the user requests a new one.
- Do not allow reset tokens to act as access tokens or long-lived sessions.
- Rate-limit token issuance and usage.

### 13.2 Reduce Exposure on the Landing Page

When a user opens a reset link:

1. Edge and application access logs do not record queries containing tokens.
2. The reset page loads no analytics, ads, chat widgets, or third-party scripts.
3. The response includes `Referrer-Policy: no-referrer` to limit URL transmission via Referer.
4. The server verifies the token and creates a short-lived reset state bound to the session/transaction.
5. Redirect to a clean URL after exchanging the token, if the flow supports it.
6. Consume the token only when the reset action completes and validate CSRF appropriately.

Do not consume the token prematurely on link open alone if email scanners or link previews might automatically fetch the URL. Design action confirmation and replay resistance according to the threat model.

### 13.3 history.replaceState Is Only a Supplementary Measure

The frontend can call `history.replaceState` to replace the current URL after the server exchanges the token for a safe reset transaction. This reduces the token's visibility in the address bar and current history entry.

It does not erase the request URL from access logs, CDNs, WAFs, proxies, browser extensions, or previously collected telemetry. Do not use this frontend operation as the sole control.

## 14. Signed URLs and Presigned URLs

Signed URLs typically contain a signature, expiration, and sometimes a credential identifier in the query. Anyone possessing the URL can use it to access the object or perform the signed operation within the permitted timeframe.

Illustrative example:

```text
https://storage.example.com/private/report.pdf
  ?X-Amz-Expires=300
  &X-Amz-Credential=ACCESS_KEY_ID
  &X-Amz-Signature=SIGNED_CAPABILITY
```

This is a capability URL. Do not log the intact URL into access logs, support tickets, analytics, or chats. Do not treat the signature as harmless data merely because it was cryptographically generated.

### 14.1 Limit the Scope of Signed URLs

- Use the shortest expiration that satisfies the use case.
- Grant permission only for the exact object, method, and operation.
- Do not use download URLs to grant upload permissions or vice versa.
- Avoid overwrite permissions unless needed.
- Use hard-to-guess object keys, but do not treat unguessable names as authorization.
- Revoke by invalidating the credential/key or altering object permissions when supported by the system.

### 14.2 Do Not Pass Signed URLs Through Support Tools

If download errors need investigation, log a request ID, a pseudonymized object reference, and the status. Never paste signed URLs into issue trackers or chats. When reproduction is necessary, issue a test URL with narrow scope and short expiry.

## 15. Path Segments Can Also Expose Secrets

Some systems place identifiers in the path due to REST design:

```text
/users/alice@example.com/profile
/documents/private/opaque-share-capability
/account/recovery/RESET_SECRET
```

Not every ID in a path needs masking, yet paths can contain PII, capabilities, or sensitive business data. Raw paths appear in proxy logs, analytics, and tracing just like query strings.

### 15.1 Log Route Templates

Replace:

```text
GET /users/alice@example.com/profile
```

With:

```text
GET /users/:userId/profile
```

If analyzing a subject is needed, use a pseudonymous identifier designed for logging instead of real emails or tokens.

### 15.2 Do Not Use Arbitrary Regex Replacement on Paths

A regex like replacing every string after `/users/` can misclassify routes or miss encodings. Use router metadata, route names, or explicit mappings. Where route templates are unavailable, log method/status/request ID and omit raw paths for sensitive endpoints.

## 16. Referrer-Policy and URL Leaks to Other Origins

When the browser navigates or loads resources from the current page, the `Referer` header can send source page URL information. Under the common modern policy `strict-origin-when-cross-origin`, same-origin requests can carry the full URL while cross-origin requests usually send only the origin; exact behavior depends on policy and request type.

A page with sensitive query data can leak its URL via Referer if the policy permits sending path/query in that context. Fragments and userinfo are omitted from Referer under modern referrer rules, though they can still leak via browser-side telemetry.

### 16.1 Set an Appropriate Referrer-Policy

Example for sensitive pages:

```http
Referrer-Policy: no-referrer
```

Or if the application needs to send the origin without sending path/query cross-origin:

```http
Referrer-Policy: strict-origin
```

Choose the policy based on product requirements. `no-referrer` reduces information sent in Referer; it does not control access logs for requests to the server itself and does not delete URLs from history.

### 16.2 Restrict Third-Party Resources on Sensitive Pages

Pages containing reset tokens, invite codes, or OAuth callbacks should avoid loading tracking pixels, analytics, chat widgets, ads, and third-party scripts. These components can obtain the URL via navigation context, the DOM, or analytics code even when the browser does not send a full Referer.

## 17. Caching, History, and Other URL Channels

Sensitive URLs can persist outside server logs:

| Channel | How to Reduce Risk |
| --- | --- |
| Browser history | Do not put credentials in URLs; redirect to a clean URL after exchange. |
| Shared proxies/caches | Do not cache sensitive responses; use an appropriate cache policy. |
| Service Worker/Cache Storage | Do not store URLs with secrets or token responses in cache. |
| Referrer | Use Referrer-Policy and remove third-party resources on sensitive pages. |
| Analytics/session replay | Mask URLs/queries and disable capture on sensitive routes. |
| Clipboard/tickets/chat | Do not copy capability URLs into support tools. |
| Browser extensions | Minimize sensitive data in URLs; do not assume extensions are trustworthy. |

For responses with sensitive content or credential exchange steps, consider:

```http
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
```

These headers complement logging controls; they do not replace redaction in proxies, servers, and APMs.

## 18. URL Normalization and Log Injection

Attackers can craft URLs to cause parsers or log viewers to misbehave:

- Duplicate parameters such as `token=safe&token=secret`.
- Parameter names with mixed casing.
- Percent-encoding of delimiters or key names.
- Nested URLs in `redirect` or `return_to`.
- Unicode and non-standard delimiters.
- CR/LF or control characters to forge fake log lines.

Do not parse URLs using naive string splitting and assume only one value per key. Use a standard URL parser, unify normalization, and explicitly decide how duplicate parameters are handled.

### 18.1 Do Not Trust Client-Supplied Raw Queries

If permitted keys are logged, write values only after validation:

- Enforce length limits.
- Limit how many times a key can appear.
- Validate type and allowed value sets.
- Strip control characters.
- Encode according to the log format, such as a JSON serializer.

Never concatenate user input directly into a plain-text log line. Structured loggers must properly serialize strings so CR/LF cannot forge entries or break downstream parsers.

### 18.2 Parse Once, Log One Representation

One layer may see a normalized URL while another logs the raw request target. If different components parse differently, redaction at one place may miss another representation.

Design a log schema with a route label and request ID; only validated fields enter logs. Do not pass raw URLs to downstream loggers expecting later systems to mask them automatically.

## 19. Retention, Access Control, and Log Protection

Even reduced logs can contain sensitive information. Protect logs according to least privilege:

- Grant log-read access only to operations/security teams who need it.
- Enforce SSO, MFA, and role-based access.
- Emit audit events for log searches/exports where supported.
- Encrypt data in transit and at rest.
- Separate logging administration permissions from business-data read permissions where appropriate.
- Set retention aligned with operational, legal, and investigative purposes.
- Delete or render copies inaccessible upon retention expiry, including downstream copies as supported by the platform.

### 19.1 Do Not Retain Logs Indefinitely for Debugging Convenience

Log retention durations require specific justification. Access logs can normally be kept shorter than audit records needed for legal requirements. Do not mix technical logs, audit logs, and analytics data under a single retention policy.

### 19.2 Audit Logs Should Not Contain Credentials Either

Audit logs should answer who did what, when, to which object, and with what outcome. They do not need to record passwords, tokens, reset links, or signed URLs. Log actor ID, action, controlled target reference, request ID, and outcome.

## 20. Incident Response Procedure When a Secret URL Has Been Logged

If a token or capability URL is discovered in logs, treat it as a credential exposure until proven the token is no longer valid.

Procedure:

1. Identify the secret type, endpoint, timeframe, environment, and affected log sinks.
2. Assess whether the secret is still valid, replayable, and what permissions it holds.
3. Revoke access/refresh tokens, sessions, or signed capabilities if the system supports it.
4. For reset/magic links, invalidate the token and issue a new link to the user via a secure channel.
5. Check access logs, CDN, WAF, APM, SIEM, exports, backups, and tickets to determine the scope of copies.
6. Restrict access to relevant logs and preserve evidence needed for investigation.
7. Configure redaction at the layer that leaked it, test with synthetic data, then roll out broadly.
8. Determine whether any unauthorized requests used the credential; check resource server audit trails.
9. Handle log copies per incident processes, retention rules, and evidence-preservation requirements.
10. Document the root cause and add regression tests to prevent recurrence.

### 20.1 Do Not Simply Delete One Log Line and Close the Incident

Logs may have been replicated, snapshotted, or exported. Deleting one entry in an application log does not remove copies in the CDN, SIEM, or backups. Identify exact copies and coordinate according to retention, evidence-preservation, and data-deletion policies.

### 20.2 If Immediate Revocation Is Not Possible

Reduce the risk window by invalidating related sessions or keys, restricting the principal's permissions, blocking the route or capability as supported by the system, and increasing monitoring for suspicious requests. Notify the incident/security team to decide actions proportional to impact.

Never include the raw secret in incident tickets. Use request IDs, timestamps, secret types, and safely handled fingerprints.

## 21. Lab: Observing URLs in Access Logs

Run locally using synthetic data. Do not use production access tokens, reset links, or URLs.

### 21.1 Create the Test Server

Create `server.mjs`:

```javascript
import http from "node:http";

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost:8080");

  // Intentionally log raw URL to observe the risk in the lab.
  console.log("UNSAFE request:", req.method, req.url);

  // Safer log: only fixed route and non-sensitive metadata.
  console.log("SAFE event:", JSON.stringify({
    method: req.method,
    route: url.pathname === "/reset-password"
      ? "/reset-password"
      : "/other",
    status: 200
  }));

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("Lab response");
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Listening on http://127.0.0.1:8080");
});
```

Run:

```bash
node server.mjs
```

### 21.2 Send a URL with Synthetic Data

In another terminal:

```bash
curl "http://127.0.0.1:8080/reset-password?token=DEMO_ONLY&email=person%40example.test"
```

Observe the server terminal. The UNSAFE line contains the synthetic token and email; the SAFE event contains only the controlled route.

### 21.3 Test Duplicate Parameters and Encoding

```bash
curl "http://127.0.0.1:8080/reset-password?token=first&token=second&Email=person%40example.test"
```

Discuss:

- Why redacting only a lowercase `token` key can miss aliases or parser behaviors?
- Why are route templates safer than raw paths?
- Why is synthetic data still useful for testing logging pipelines?

### 21.4 Inspect Logs Across Multiple Layers

If the lab environment includes a reverse proxy or APM:

1. Send the same request through the proxy instead of calling the Node server directly.
2. Locate the request in proxy access logs.
3. Locate the HTTP span or event in APM.
4. Check whether the query appears in each log sink.
5. Change the log format configuration to omit queries.
6. Resend the request and verify the synthetic data no longer appears.

## 22. Automated Redaction Testing

Create tests with a synthetic canary value, such as `DEMO_SECRET_9f3a`, and verify that the string does not appear in log output.

Checks to automate:

- Requests with sensitive query keys do not emit values in logs.
- Requests with secrets in paths do not log raw paths.
- Authorization/Cookie/Set-Cookie headers are redacted in APM.
- Duplicate query parameters do not leak the second value.
- Nested URLs are not logged verbatim.
- CR/LF does not forge log entries.
- Unmatched routes still do not log raw URLs.
- Redaction applies across success, 4xx, and 5xx/error paths.

### 22.1 Testing with Canary Secrets

Never test with real secrets. Generate a non-privileged canary string, send it in requests, and search for it in:

- Application logs.
- Reverse proxy logs.
- CDN/WAF logs.
- APM traces.
- Error reports.
- Analytics/session replay.

The expected result is that the canary appears only in the test harness or intentionally permitted locations, and is absent from inspected production-like logs.

### 22.2 Tests Must Include Error Paths

Logging often differs between successful responses and exceptions. Send the canary in requests producing 400, 401, 404, and 500 in test environments to ensure error handlers, tracing, and debug middleware do not log raw URLs either.

## 23. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Redacting only in the application logger | Proxies/CDNs/APMs already logged the URL earlier. | Inspect all layers and log sinks. |
| Filtering only the key `token` | Secrets can reside in alias keys or paths. | Allowlist log fields and log route templates. |
| Thinking fragments cannot leak | JavaScript, history, and telemetry can still read them. | Never put credentials in fragments. |
| Using URL encoding to hide secrets | Encoding is not encryption. | Do not send secrets in URLs; redact before logging. |
| Switching to POST and then logging the body | Bodies can contain passwords/OTPs/PII. | Do not log bodies by default; allowlist schemas. |
| Enabling full request debug logging | Records URLs, headers, cookies, and bodies. | Time-box debug logging with redaction and narrow scope. |
| Using Referrer-Policy instead of log redaction | The header does not stop a server from logging its own request URLs. | Configure logging at edge/server/APM. |
| Removing queries while keeping raw paths | PII/capabilities can sit in the path. | Use route templates. |
| Checking only access logs | Traces, WAFs, error reports, or tickets still contain URLs. | Audit the end-to-end logging pipeline. |
| Deleting log entries without revoking tokens | Credentials may already have been copied. | Revoke/rotate credentials and investigate copies. |

## 24. URL Logging Review Checklist

- [ ] No access tokens, refresh tokens, ID tokens, or session IDs in URLs.
- [ ] No password reset, OTP, magic link, or invite tokens in logs.
- [ ] Raw request lines or full request URLs are not logged unnecessarily.
- [ ] Queries are stripped or restricted to a reviewed allowlist.
- [ ] Sensitive paths are replaced by route templates.
- [ ] Authorization, Cookie, Set-Cookie, and custom API key headers are redacted.
- [ ] Request bodies are not logged by default.
- [ ] CDN, WAF, load balancer, reverse proxy, and API gateway have been audited.
- [ ] APM, tracing, error reporting, analytics, and session replay have been audited.
- [ ] OAuth callbacks and reset landing pages load no unnecessary third-party scripts.
- [ ] Referrer-Policy matches sensitive routes.
- [ ] Token responses and sensitive responses carry appropriate cache policies.
- [ ] Logs are protected with least privilege, auditing, encryption, and retention.
- [ ] Redaction handles duplicate parameters, encoding, and control characters.
- [ ] Canary tests exist for both success and error paths.
- [ ] Incident procedures include credential revocation and finding downstream copies.

## 25. Self-Check Questions

1. Why can URL queries appear in multiple logs even when the application does not log them itself?
2. How do paths, queries, and fragments differ in how they are sent to the server?
3. Why does HTTPS not protect URLs from access logs at TLS termination points?
4. Which credentials are commonly exposed through URLs?
5. Why is allowlisting log fields safer than denylisting query keys?
6. Why do route templates help reduce PII leakage in paths?
7. How do Nginx `$request`, `$request_uri`, and `$uri` differ?
8. Why do POST bodies also require logging controls?
9. Under what circumstances can OAuth authorization codes leak via logs?
10. Why must password resets and signed URLs be treated like bearer capabilities?
11. What type of leaks does Referrer-Policy reduce, and what does it not solve?
12. What should be done when a token is discovered in a SIEM or APM?

## 26. Summary

URLs are frequently recorded across multiple layers of web infrastructure. Query strings can contain tokens, reset codes, PII, or signed capabilities; paths can also contain emails, IDs, or sensitive data. Fragments are not sent in HTTP requests to the server, yet can still leak via browser history, JavaScript, and telemetry. HTTPS protects data in transit; it does not prevent TLS endpoints or logging pipelines from recording URLs.

Design safe logging with structured events and field allowlists. Prefer method, route template, status, duration, request ID, and operational metadata; avoid raw URLs, queries, request objects, headers, and bodies. Redact at CDNs, WAFs, reverse proxies, web servers, applications, APMs, and analytics before data is stored or forwarded. Account for paths, duplicate parameters, encoding, and log injection.

OAuth callbacks, password reset links, magic links, and signed URLs must be treated as credentials/capabilities. Minimize how long sensitive URLs exist, avoid unnecessary third-party scripts, set appropriate Referrer-Policy and cache headers, and never rely on those headers as substitutes for log redaction. If a secret has been logged, assess replayability, revoke or rotate the credential, locate downstream copies, and add canary tests to prevent recurrence.
