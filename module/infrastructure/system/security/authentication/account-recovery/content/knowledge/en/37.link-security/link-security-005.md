# Recovery link leakage in analytics

## 1. When a page view exposes recovery privilege

A recovery link often carries a token that allows continuing a sensitive operation: resetting a password, recovering MFA, or starting a process to re-register a passkey after losing a device. If the token acts as a **bearer credential**, whoever possesses it can exercise the privilege the token grants while it remains valid, unless the system requires additional evidence.

Consider the following illustrative link; all tokens in this article are dummy data:

```text
https://accounts.example.test/recovery/password?token=DEMO_SECRET_NOT_VALID
```

The recovery page shares a layout with public pages. The layout loads a tag manager and automatically sends a page view:

```json
{
  "event": "page_view",
  "page_location": "https://accounts.example.test/recovery/password?token=DEMO_SECRET_NOT_VALID"
}
```

The application never explicitly called an API to "send the token to a third party". However, the SDK copied the URL containing the token into the payload. The data can continue flowing through queues, collection servers, data warehouses, dashboards, exports, and analysts' accounts.

What must be protected is the boundary between **account recovery privilege** and **measurement data**. Someone authorized to view conversion reports is not implicitly authorized to reset passwords or replace users' authentication factors.

HTTPS protects data in transit to the recipient. It still delivers the intact sensitive payload to the analytics server if the application sends that payload.

## 2. Paths by which links enter measurement systems

| Collection source | Data that may be copied | Common scenario |
| --- | --- | --- |
| Automatic page view recording | Current URL, title, referrer | SDK initialized in the layout before recovery handling code |
| SPA navigation tracking | Old URL, new URL, router state | Transitioning to an error page causes the SDK to re-send the tokenized URL |
| Click tracking | `href`, link label, element attributes | Emails or support pages containing recovery links |
| Session replay | DOM, attributes, form state | Token stored in a hidden input or HTML attribute |
| Error reporting and performance monitoring | URL, breadcrumbs, request body | Error handler attaches the full request for diagnostics |
| Server-side collection | Request target, headers, parameters | Analytics proxy receives the original URL and forwards it |
| Email click tracking | Full destination address of the link | Email provider wraps recovery URLs through a tracking domain |

This list describes points to examine based on real-world integrations; not every SDK collects all of the fields above. Nevertheless, default SDK configurations can be enough to cause an incident. For example, Google Analytics documentation defines `page_location` as the full URL of the page, taken by default from `document.location`; `page_referrer` is taken by default from `document.referrer`. [Source: Google Analytics Configuration](https://developers.google.com/analytics/devguides/collection/ga4/reference/config#page_location).

A collection endpoint hosted on the application's own domain can still forward data to another vendor. Switching from a third-party endpoint to a first-party proxy only changes the first hop; it does not prove the token was stripped from the payload.

## 3. Distinguishing Referer, JavaScript payloads, and fragments

### 3.1. The Referer header

Browsers may send the HTTP `Referer` header when loading resources or navigating. The amount of information depends on the referrer policy and origin relationship.

With `strict-origin-when-cross-origin`, a same-origin request can carry the source page's path and query; a cross-origin request over HTTPS carries only the origin. Therefore, one should not assume every cross-origin analytics request automatically receives the entire token via this header. Conversely, one should also not treat a same-origin collector as safe.

`Referrer-Policy: no-referrer` prevents the browser from sending the referrer header for requests within its scope. This policy does not filter JSON properties constructed directly by JavaScript. [Source: W3C Referrer Policy, sections 3 and 4](https://www.w3.org/TR/referrer-policy/).

### 3.2. Payloads constructed by JavaScript

The following snippet directly puts the token into outgoing data:

```javascript
// Unsafe example on a recovery page.
navigator.sendBeacon(
  "/telemetry",
  JSON.stringify({
    event: "page_view",
    url: window.location.href
  })
);
```

Even if the `Referer` header is completely stripped, the `url` property in the body remains. CORS is also not a mechanism to hide secrets from a script running in the page; that script can already read the URL and make requests according to browser capabilities.

### 3.3. Tokens in fragments

Changing the link to:

```text
https://accounts.example.test/recovery#token=DEMO_SECRET_NOT_VALID
```

can reduce some places where the token appears: the fragment is not included in the HTTP request target sent to the server and is stripped when constructing the `Referer` header value. However, JavaScript on the page can still read `location.hash` or `location.href`. An SDK collecting the full URL can still send the token. [Source: W3C Referrer Policy, section 8.4](https://www.w3.org/TR/referrer-policy/#strip-url).

If choosing a design that uses fragments, the application needs a controlled step to send the token to the backend, keep the token-receiving page free of collection scripts, and properly handle CSRF, XSS, and token lifecycle. Fragments only alter the data transmission path; they do not automatically create a trust zone for analytics.

## 4. Why short-lived tokens still need to be kept secret

Suppose a token is valid for a short period and is single-use. Analytics receives the token before the user completes recovery. A person or process with read access to collected data can still race to use it first.

Even when a token has already expired by the time reports are viewed, collected data can:

- Reveal which user is recovering their account and when they did so.
- Contain an email address or identifier alongside the token in the URL.
- Be copied across multiple stores with differing retention periods and access controls.
- Help link sensitive activities to behavioral profiles or email campaigns.

Single-use tokens, expiration windows, and secure storage are necessary layers of defense. They do not replace preventing tokens from entering analytics. OWASP recommends that recovery tokens be generated using a secure random source, be sufficiently strong, bound to the user, and invalidated after use. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

In MFA or passkey recovery, the granted privilege's intended purpose must be preserved. For instance, a token for an email address confirmation step is not automatically sufficient to delete all authentication factors. If a token leaks, the blast radius must be bounded by recovery policy and the additional evidence required by the transaction.

## 5. Designing recovery pages with a separate collection boundary

### 5.1. Remove collection tools from the entire sensitive flow

The page receiving the recovery link should use a dedicated minimal shell, without unconditionally inheriting the marketing layout. Remove tag managers, browser-side analytics, session replay, ads, and unnecessary widgets from steps handling secrets or verification data.

The scope should include:

- The link intake page.
- Pages for entering or confirming recovery details.
- Error, expired, and already-used link pages.
- Related internal navigations, even when an SPA keeps the same running document.
- Support components and error reporters loaded at the application level.

Merely removing manual `page_view` calls does not stop every already-initialized listener or SDK. In an SPA that already loaded collection tools from a prior page, navigating to a route labeled "private" does not automatically unload them. A separate HTML document for recovery provides a clearer code-loading boundary.

### 5.2. Cleaning the URL via server-side state transition

One architectural approach is to receive the token at a dedicated endpoint, hold it in temporary server-side state, and redirect the user to a clean URL:

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Recovery service
    participant M as Internal counter
    B->>R: GET /recovery/entry?token=...
    Note over R: Do not log raw URL/token; do not change account info
    R-->>B: Temp handle cookie + 303 to /recovery/continue
    B->>R: GET /recovery/continue
    R-->>B: Minimal form + CSRF token
    B->>R: POST confirmation to continue
    Note over R: Verify evidence and transition state atomically
    R->>M: Event with minimal schema
```

The cookie here contains only a random handle pointing to temporary state, with a short lifetime and appropriate `Secure`, `HttpOnly`, and `SameSite` attributes. It is not yet a full login session. The server must not place the raw token in `Location`, HTML, bootstrap data, or error messages.

GET can create resource-bounded temporary state, but should not directly reset passwords, change MFA, or consume the token merely because the link was opened. Email scanners and preview tools can also open the URL. Only upon receiving an explicit POST action does the backend apply CSRF checks, token purpose, expiration, transaction state, and additional evidence; token consumption or exchanging for the next recovery privilege must be performed atomically.

This approach still has a point requiring protection: the initial request containing the token in the query. CDNs, WAFs, reverse proxies, tracing, and application access logs must have policies to strip sensitive data before saving or exporting. A redirect does not erase data already recorded by preceding layers.

### 5.3. Applying defensive headers according to their role

Example response for a recovery page that does not use JavaScript:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; connect-src 'none'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'
```

This is an example policy for a minimal page and must be adjusted to actually needed resources. Apply headers to redirect responses, landing pages, and related error pages alike. The backend still needs CSRF protection for forms.

`no-store` instructs caches not to store the response; it does not erase URLs from existing logs or history. CSP restricts what resources the page can load and where it can send data; if a same-origin script is permitted to read the token and send it to an allowed endpoint, CSP does not automatically classify that payload as a secret.

### 5.4. Limits of history.replaceState

```javascript
// Only a supplementary measure after the application already holds valid state.
history.replaceState(null, "", "/recovery/continue");
```

This call replaces the displayed address in the current history entry. It does not retract already-sent beacons, fix URL copies an SDK already kept in memory, or erase logs of the initial request.

If a collection script runs before this call, leakage may already have occurred. Therefore, do not use "quickly stripping the query on page load" as the sole control.

## 6. Still measuring recovery effectiveness without sending links

Useful operational information is typically request counts, completion times by bucket, expiration rates, and step outcomes. These events can be emitted on the backend after a confirmed state transition.

Example payload:

```json
{
  "event": "account_recovery_step",
  "schema_version": 1,
  "step": "proof_verified",
  "method": "email",
  "outcome": "success",
  "duration_bucket": "under_5m"
}
```

This payload needs no full URL, token, email, user ID, form contents, or recovery transaction identifier. Categorical values must come from fixed sets defined by the system.

An allowlist schema must restrict both **field names** and **values**. Allowing an `outcome` field while accepting arbitrary strings can still leak secrets if code passes raw error messages containing URLs into that field.

Pseudocode for a dedicated collector:

```text
receiveRecoveryMetric(input):
    require exact field set:
        event, schema_version, step, method, outcome, duration_bucket

    require event == "account_recovery_step"
    require schema_version == 1
    require step in allowedSteps
    require method in allowedMethods
    require outcome in allowedOutcomes
    require duration_bucket in allowedDurationBuckets

    emit only the validated fields
```

The collector must not automatically append the raw request URL, cookies, source headers, user identifiers, or raw body to the event record. If rejecting a payload, it logs a schema error code rather than logging the entire rejected payload. The collection layer can still see network metadata such as IP, so separate minimization and retention policies are needed for this layer.

For product analytics, counts can be aggregated over time before export. For abuse prevention and security investigations, use a separate audit channel with access controls and appropriate retention. Audits may require internal identifiers, yet still do not need tokens or executable links.

## 7. SDK configuration: understand each switch's scope

If a less sensitive area of the product still uses Google Analytics, `send_page_view: false` controls the snippet's default page view; one should not infer that every other event type, tag, and measurement mechanism stops running. [Source: Google Analytics Configuration, send_page_view](https://developers.google.com/analytics/devguides/collection/ga4/reference/config#send_page_view).

For recovery, prefer not loading SDKs where secrets exist. If events are needed from a clean page after completion, input data must be built from approved values rather than copying the current URL and trying to strip a few parameters.

A rule to "strip the query from every URL" can still miss:

- Tokens located in the path or fragment.
- Sensitive URLs nested inside `redirect`, `return_to`, or JSON strings.
- `href` attributes of links and data in the DOM.
- Breadcrumbs or queues held earlier by another SDK.
- Campaign parameters assigned an email address or account identifier.

Do not rely on regex stripping just `token=` as the final line of defense. Reducing collection sources and generating measurement data from a fixed schema keeps the boundary much clearer.

## 8. Approaches that easily create a false sense of security

| Approach | Remaining limitation |
| --- | --- |
| Only enabling HTTPS | The analytics receiver can still read the payload |
| Only setting `no-referrer` | JavaScript can still send the URL in the body |
| Only moving the token to the fragment | Scripts on the page can still read the fragment |
| Only disabling session replay | Page views, click tracking, and error reporting may still run |
| Only masking tokens in the dashboard | Raw data may already be in the collector and export stores |
| Only deleting the token after SDK init | The SDK may have already sent or queued the data |
| Sending a token hash instead of the token | Creates a join key across systems; unnecessary for counts and dangerous if that value is accepted elsewhere |
| Wrapping the token in URL encoding or Base64 | These are reversible representations, not secret removal |
| Using an internal collection domain | The collector can still store or forward the full payload |

A hash used to verify tokens in the recovery store serves a different purpose from an analytics attribute. Do not export token verification values or variants of them to reporting systems merely to join funnel steps.

## 9. Email and attribution also belong to the protection boundary

A transactional email can have its links automatically replaced with click-tracking URLs by the sending platform. When the destination URL contains a recovery token, the tracking platform may receive that access right before the browser reaches the application.

For links carrying secrets:

- Disable click tracking or link rewriting for the specific link category according to provider capabilities.
- Avoid link shorteners and campaign-oriented redirects.
- Do not embed email addresses, tokens, or user IDs into `utm_*`.
- Measure emails sent and recovery outcomes from appropriate business events rather than feeding secret URLs into attribution.

Disabling click tracking does not eliminate the email provider's role in delivering messages, nor does it control all recipient-side mail scanners. Token design and GET behavior must withstand links being opened automatically.

## 10. When a token is found to have entered analytics

Respond in both directions: stop the active leak path and reduce the usability of exposed privileges.

1. Identify the sending source and halt collection in the affected recovery flow, including dynamic tags and queues still holding data.
2. Determine the timeframe, token purposes, and receiving destinations; avoid copying real tokens into tickets, chats, or investigation documents.
3. Invalidate still-valid tokens or recovery transactions within the scope with evidence of exposure. Do not wait for analytics data deletion before revoking privileges.
4. Check for abnormal recovery actions and authentication factor changes. When account takeover is confirmed, apply incident response and session revocation appropriate to affected accounts.
5. Restrict access to related data, and coordinate deletion or handling of copies at collectors, data warehouses, and export targets as practically feasible.
6. Document the root cause, scope, and remediation using internal investigation identifiers, not usable links.

Do not conclude that every account needs a password reset solely from a misconfigured analytics setup. Response decisions must be based on where the data went, what privileges tokens still hold, and whether there are signs of unauthorized use.

## 11. End-to-end application example

A service has three flows: password reset, MFA recovery request, and passkey re-registration after device loss. All three previously used a layout with a tag manager.

The improved design uses a dedicated recovery document that loads no browser-side collection tools. The link-receiving endpoint transitions to a clean URL via temporary server-side state; ingress layers do not store secrets. The backend emits only fixed-schema events on business state transitions. Each flow maintains its own evidence requirements and privilege scope.

As a result, the product team can still view completion rates by method and duration buckets, while analytics read access does not grant permission to continue account recovery. This separation must be maintained whenever adding error reporting tools, support widgets, or new attribution mechanisms.