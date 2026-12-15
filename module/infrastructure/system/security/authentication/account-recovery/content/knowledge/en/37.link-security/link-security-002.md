# Link leakage in referrer

## 1. Why is a recovery link sensitive data?

A recovery link often carries a token that allows starting a privileged operation:

```text
https://accounts.example/recovery/start?token=DEMO_TOKEN_NOT_VALID
```

If the system only requires this token to reset the password, someone who obtains the link can perform that operation on behalf of the account owner. When recovering MFA, passkeys, or authenticator devices, the impact also depends on the privileges granted to the token. A token that opens an identity verification step must not implicitly become permission to remove all authentication factors.

**Link leakage in referrer** is a situation where a sensitive URL appears in the source information of a subsequent request, and then enters systems that have no need to know the token. The design goal is to keep recovery privileges within a controlled flow while reducing the number of places where the secret can be seen.

All domains and tokens in this article are illustrative data.

## 2. Understanding the Referer header properly

`Referer` is the HTTP header name standardized with this historical spelling. It describes the source of a request; the policy name that controls it is spelled `Referrer-Policy`. Do not confuse the target URL in a request with the source URL that may appear in the header.

Example assuming the browser is applying a policy that allows sending the full source URL:

```http
GET /recovery/form?token=DEMO_TOKEN_NOT_VALID HTTP/1.1
Host: accounts.example
```

The form page references a same-origin image. The image request might be:

```http
GET /assets/recovery-logo.svg HTTP/1.1
Host: accounts.example
Referer: https://accounts.example/recovery/form?token=DEMO_TOKEN_NOT_VALID
```

The token is not in the image path, yet it can still appear in the logs of the image request.

According to [RFC 9110, Referer section](https://www.rfc-editor.org/rfc/rfc9110.html#name-referer), source information may be omitted; fragments and userinfo are not included in the header value. Therefore:

- Moving the token from the query to the path still leaves the secret in the source URL.
- A fragment after `#` does not leak directly through this header, but JavaScript code on the page can still read it.
- The absence of `Referer` does not prove a request is trustworthy or malicious.

## 3. Where does the token go from the recovery page?

An incident can start from a completely ordinary resource:

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery service
    participant C as Log collector
    participant X as Unauthorized accessor
    U->>R: Open URL with token
    R-->>U: HTML referencing same-origin resource
    U->>R: GET resource with Referer containing token
    R->>C: Forward access logs with source header
    X->>C: Obtain sensitive logs
    X->>R: Attempt to use still-valid token
```

The diagram assumes the request actually sends the full source URL. It does not claim every browser sends the token in every request.

There are three boundaries to care about:

| Boundary | Example | Design implication |
| --- | --- | --- |
| Browser → same-origin service | Images, CSS, internal APIs | Token can spread into logs of other endpoints |
| Browser → cross-origin | CDNs, support pages, external resources | Amount of source information depends on the effective policy |
| Serving systems → operational systems | Proxies, WAF, APM, log stores | Log read scope may be broader than recovery operations scope |

Same-origin generally means same scheme, host, and port. `https://accounts.example` and `https://help.example` are cross-origin even if under the same organization. Conversely, two paths on `https://accounts.example` may be operated by two different teams yet still be same-origin to the browser.

Therefore, "internal resource" is an organizational description; it does not prove recovery data will not be distributed further.

## 4. Choosing a policy for the recovery area

Consider the source URL `https://accounts.example/recovery?token=DEMO`, with destinations all using HTTPS:

| Policy | Same-origin destination | Cross-origin destination |
| --- | --- | --- |
| `no-referrer` | Not sent | Not sent |
| `same-origin` | Full URL | Not sent |
| `origin` | Origin only | Origin only |
| `strict-origin-when-cross-origin` | Full URL | Origin only |
| `unsafe-url` | Full URL | Full URL |

"Full" here still strips fragments and userinfo. The behavior is described in the [Referrer Policy specification, current draft](https://w3c.github.io/webappsec-referrer-policy/#referrer-policy-states).

For pages carrying tokens, this article's design chooses `no-referrer`: even same-origin requests do not need to receive the recovery URL.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`Cache-Control` controls cache storage; this is a separate layer from sending source information. Do not use one header to infer that the other layer is protected.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens) also instructs setting `no-referrer` for password reset pages. The configuration needs to be sent from the very first response in the sensitive area, including error pages and expired-token pages; an error page with a shared layout can still load subresources.

## 5. Page headers and outbound links

When response headers cannot yet be controlled, the policy can be declared at the top of the HTML `<head>`, before other resources:

```html
<head>
  <meta charset="utf-8">
  <meta name="referrer" content="no-referrer">
  <title>Account Recovery</title>
</head>
```

A server header is the primary choice in this design because it does not depend on the parser having reached the meta tag. Do not place the meta tag at the bottom of the page after resources have already started loading.

If an outbound support link from the recovery area is unavoidable, mark it explicitly on the link:

```html
<a href="https://help.example/account-recovery"
   target="_blank"
   rel="noopener noreferrer"
   referrerpolicy="no-referrer">
  Account recovery guide
</a>
```

According to the [HTML Standard on noreferrer](https://html.spec.whatwg.org/multipage/links.html#link-type-noreferrer), `noreferrer` prevents sending referrer information for that navigation. `noopener` handles the relationship with the opening window; adding only `noopener` does not replace a referrer policy.

Measures must coordinate per request. A weaker `referrerpolicy` attribute on an element, a separate fetch configuration, or a redirect response can alter the effective policy. Do not treat the page header as an immutable setting that no code running on the page can weaken.

## 6. Restricting resources and executed code

The source header is only one transmission path. If an analytics SDK is included on the token page, the SDK can proactively read the URL and send it in the body:

```javascript
// Example of what to avoid on a recovery page.
sendAnalytics({
  pageUrl: window.location.href
});
```

In this example, omitting `Referer` does not remove the `pageUrl` field from the payload. This is direct data submission by page code, distinct from the browser's referrer mechanism.

The design should keep the token-receiving page minimal:

- Only load code and resources strictly necessary for recovery.
- Use directly controlled resources, limiting dependency chains.
- Do not attach chat widgets, ads, session replay, or tag managers to pages carrying tokens.
- Do not create outbound links with parameters containing the token.
- If metrics are needed, use aggregate business events without raw URLs.

Same-origin resources still need protection policies. An `/assets/logo.svg` endpoint can be proxied to different infrastructure; the path name does not fully reflect where logs are stored.

CSP can restrict resources and connection destinations, but it needs to be designed specifically for the application. Allowing a script to run still gives that script access to the data visible on the page; a `script-src` configuration does not automatically make an allowed script safe.

## 7. Shortening the time a token appears in the URL

The design pattern below reduces the lifetime of a URL containing a token. This is an illustrative architectural choice, not a built-in automatic browser mechanism.

1. The user opens the token-receiving endpoint over HTTPS.
2. The server returns a minimal page with `no-referrer` and `no-store`; no account changes are made yet.
3. The user actively confirms continuation via POST with appropriate CSRF protection.
4. The backend validates the token, transfers privilege to a restricted recovery session, and invalidates token reuse in an atomic operation.
5. The backend redirects to a clean URL on a configured trusted origin.
6. Subsequent steps use only the recovery session; the token is not placed back into HTML or URLs.

Example response after a successful POST:

```http
HTTP/1.1 303 See Other
Location: /recovery/continue
Referrer-Policy: no-referrer
Cache-Control: no-store
Set-Cookie: __Host-recovery=DEMO_SESSION_NOT_VALID; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie prefix in the example requires corresponding attributes, including `Secure`, `Path=/`, and no `Domain`; see the [draft specification on the __Host- cookie prefix](https://www.ietf.org/archive/id/draft-ietf-httpbis-rfc6265bis-22.html#section-4.1.3.2). The cookie name and value are illustrative only. The application still requires CSRF defense; `SameSite` is a supporting layer.

The cookie does not create full login privilege. Server-side state must specify the account, purpose, expiration, verification step achieved, and permitted actions. Do not accept a client-chosen session ID to avoid session fixation.

Do not consume password-reset privilege immediately on GET: email scanners or preview mechanisms may open links automatically. For token-to-session exchange flows, handle interrupted flows explicitly; do not restore a consumed token merely because the client lost the response.

Verification and privilege transfer must be atomic so two concurrent requests cannot both exchange one token for two valid sessions. Pseudocode:

```text
begin transaction
    tokenRecord = lock token record selected by digest
    require token exists, correct purpose, not expired, not consumed
    require continuation request passes required CSRF protections

    recoverySession = create fresh random session
    bind session to account, purpose and permitted next step
    mark token as consumed
commit transaction

return clean redirect and recovery-session cookie
```

The backend determines the account from the token record, not from an editable account ID parameter. For MFA or passkey recovery, this session only opens steps permitted by policy, including additional verification if needed.

## 8. A clean URL does not erase existing traces

A redirect response is not proof that the source URL has never leaked. The initial request already passed through servers, proxies, or WAFs before the client received the response.

Similarly, `history.replaceState` can change the displayed URL without reloading the page, but it does not retract already-sent requests or collected records. If analytics code runs before this operation, the protection happens too late.

Leak paths must be handled individually:

| Leak path | Example | Remediation |
| --- | --- | --- |
| Destination URL | `/recovery?token=...` in access logs | Strip sensitive queries or replace with masked values |
| Source header | Token in `Referer` of image requests | Referrer policy and header filtering at collection layers |
| Application payload | SDK sending `location.href` | Remove SDK or strip data fields at the source |
| History and shared content | Copying URLs, screenshots | Clean URLs, narrow privileges, and limited validity windows |
| Error systems | APM recording URLs or bodies | Data masking rules before sending to central stores |

Putting the token in the fragment only changes part of the model. The client still has to read and pass the token to the backend somehow; extensions, XSS, or SDKs can see client-side data. Do not pick fragments as a wholesale replacement for recovery design.

## 9. Observing the flow without logging secrets

There may be a need to track why a user could not continue. Useful data should be business events and random correlation IDs, separated from secrets that enable recovery:

```json
{
  "event": "recovery_continuation_created",
  "requestId": "demo-request-482",
  "recoveryAttemptId": "demo-attempt-91",
  "purpose": "password_reset",
  "result": "allowed"
}
```

Do not use the token or recovery session as `requestId`. Avoid logging full URLs, cookies, `Authorization`, bodies containing secrets, or unfiltered source headers. Correlation IDs must also not allow changing passwords or issuing sessions.

Data filtering should begin before sending to log stores, APM, and analytics systems. If masked only in the admin UI, raw copies may still exist in pipelines or exports.

Do not use `Referer` to decide who gets to recover an account. This signal can be absent for legitimate users and can be forged by non-browser clients. Authorization to continue must come from valid recovery evidence and server state.

## 10. When a token is discovered in logs

For example, operations discovers that the asset log store has saved recovery URLs in the source header field. It can be inferred that secret exposure has broadened beyond expectations; it cannot yet be concluded that every token in the store has been exploited.

Response should be based on the exposure window and the token's privileges:

1. Block further secret recording, fix policies at the page-serving layer and related collection layers.
2. Identify which tokens may still be valid; revoke them according to the incident scope.
3. If tokens can be exchanged for sessions, locate and handle recovery sessions created from the affected tokens as well.
4. Review password, MFA, passkey, or device changes occurring during the exposure window.
5. Restrict access to stores containing sensitive data and handle copies per incident response procedures.
6. Issue new recovery paths and notify via trusted channels when required by policy.

Token expiration reduces future usage risk but does not automatically undo consequences if the token was already exchanged for other privileges. Deleting a log line also does not revoke an issued session.

The scope of revoking normal login sessions should be tied to evidence of compromise and account policy. Avoid turning a narrow incident into an unwarranted lockout of all users.

## 11. Misconceptions that weaken the design

| Misconception | What to understand |
| --- | --- |
| Having HTTPS means tokens cannot leak | HTTPS protects transit; request receivers and log stores can still see the data |
| Only outbound requests need to be avoided | Same-origin requests can still propagate URLs to operational systems |
| CORS will block referrer leakage | CORS is not a policy for hiding source URLs |
| `noopener` is enough | It does not replace `noreferrer` or `Referrer-Policy` |
| Redirects erase all tokens | Pre-redirect requests and already-collected data still exist |
| `no-referrer` blocks all URL transmission | Page code can still place the URL in its own payloads |
| One-time tokens do not need leak prevention | Someone holding a leaked token can be the first to use it |
| Checking `Referer` verifies identity | A source header is not proof of account ownership |

Secure design combines reducing referrer information, restricting scripts and resources on the page, moving early to clean URLs, keeping recovery privileges narrow, and avoiding storing secrets in operational pipelines. Each layer addresses a specific segment of the token's path.