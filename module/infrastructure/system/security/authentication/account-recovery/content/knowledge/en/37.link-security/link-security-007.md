# Link preview protection — Protecting recovery links against link preview features

## 1. A link can be opened before the recipient

A user requests a password reset and receives an email containing a link:

```text
https://accounts.example.test/recovery/entry?token=DEMO_TOKEN_NOT_VALID
```

Before the user clicks the link, an email security system may analyze the URL. If the user pastes the link into a messaging app to ask support, the app may access the page to build a preview card. A browser or mail client may also perform prefetching according to its own implementation.

This is normal behavior in link-distribution environments. Slack describes its default unfurling mechanism as visiting links detected in messages to generate previews. Microsoft describes Safe Links as capable of scanning, rewriting URLs in email flow, and checking URLs at click time. One should not assume every system performs the exact same request sequence. [Source: Slack — Unfurling links](https://docs.slack.dev/messaging/unfurling-links-in-messages/), [Microsoft — Safe Links](https://learn.microsoft.com/en-us/defender-office-365/safe-links-about).

If the backend treats the first visit as "the user confirmed", a legitimate scanner can:

- Consume a single-use token, causing the recipient to see the link as already used.
- Claim the first recovery session if the system binds the token to the earliest-opening browser.
- Trigger sensitive changes when a GET endpoint directly performs actions.
- Expose email addresses, MFA status, or account details in the preview.

**Link preview protection** must protect link availability, data confidentiality, and the recovery privilege-granting boundary. The goal is not to accurately guess every bot; the system needs to withstand automated opens without treating them as the account owner's consent.

## 2. Distinguish viewing a document from exercising recovery privilege

A recovery token can be a bearer credential: whoever holds that value can exercise the privilege the token grants, unless other evidence is also required. When a URL carrying a token is passed to a preview service, that service has already seen the URL. Returning a "no preview" page does not make the service forget the token.

Two threat levels must be distinguished:

| Threat level | Example | Core measure |
| --- | --- | --- |
| Passive automated open | GET, HEAD, following redirects, reading metadata | Do not consume tokens or alter accounts on page-viewing requests |
| Deep automated execution or active actor | Running JavaScript, holding cookies, submitting forms; a token holder intentionally executing recovery | Do not auto-submit actions on load; limit privileges; require evidence commensurate with risk |

A "Continue" button separates page loading from form submission. It does not prove the clicker is human or the account owner. A CSRF token proves the link between the request and the form session by design, not identity.

If defense against an actor who already knows the token and can actively use it is needed, binding or evidence outside link possession must be added. Examples are confirmation from a still-trusted factor, a previously issued recovery code, or an identity verification workflow per policy. Another code sent to the same compromised mailbox does not create an independent factor.

## 3. Critical invariant: loading the page must not consume privilege

According to HTTP Semantics, safe methods have essentially read-only semantics; a client does not request business state changes when using them. This allows automated components to retrieve resources without expecting harmful actions. [Source: RFC 9110, section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

For recovery, the concrete design should uphold these invariants:

| Request or activity | Appropriate behavior | Behavior to avoid |
| --- | --- | --- |
| GET incoming link | Return a generic page or prepare bounded temporary state | Marking token used, signing in, changing password |
| HEAD link | Return corresponding headers, no body | Running a GET branch that changes privilege and just dropping the body |
| Following redirects | Continue to a safe same-origin page | Passing through an endpoint with implicit actions |
| Loading preview image, favicon, stylesheet | Load only static public assets | Passing the token to image endpoints or confirmation endpoints |
| Intentional POST submission | Check session, CSRF, token, purpose, evidence; perform valid state transition | Treating the POST method alone as sufficient authorization |
| Reopening an unused link | Still able to start the process within the validity period | Rejecting merely because a scanner read the URL |

"No business changes" does not mean the server cannot record any counters. A data-minimized visit can be recorded or a short-lived pre-session created. However, these operations must not revoke token usability, lock the account, exhaust evidence entry attempts, or send false success notifications.

Subresource requests and error handlers also fall within this scope. A GET page that is safe in the controller can still be unsafe if middleware, redirect handlers, or shared services consume the token.

## 4. Token state does not depend on whether someone viewed the page

A simple model:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ISSUED: GET, HEAD, or preview fetch
    ISSUED --> CONSUMED: Valid privilege transfer via POST with full conditions
    ISSUED --> EXPIRED: Validity period elapsed
    ISSUED --> REVOKED: Revoked per policy
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

There is no need to add an exclusive `CLAIMED_BY_FIRST_VISITOR` state merely to represent an open event. If using "viewed" info for operations, keep it separate from authorization-deciding state and do not treat it as proof the user read the email.

A token can be **consumed when exchanged for a restricted recovery session**, after a qualifying POST; password changing or authentication factor re-registration occurs in a subsequent step. In that case:

- The old token can no longer be used after a successful privilege exchange.
- The new session only has privileges for the corresponding recovery transaction.
- The new session has its own expiration and checks remaining evidence.
- Do not automatically create a full login session merely from viewing the link.

OWASP describes that recovery tokens must be securely generated, bound to the user, stored securely, and invalidated after use; it also notes the option of using a restricted session for reset flows. Exactly what moment counts as use must be clearly designed in the application's transaction. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

## 5. An intake flow resilient to passive previews

### 5.1. Receive without granting privilege yet

One approach is separating the URL-receiving endpoint from the confirmation endpoint:

```mermaid
sequenceDiagram
    participant A as Preview generator
    participant U as User browser
    participant R as Recovery service
    participant D as Token store
    A->>R: GET /recovery/entry?token=...
    R-->>A: Generic page or redirect to generic page
    Note over D: Token remains ISSUED
    U->>R: GET /recovery/entry?token=...
    R-->>U: Temporary pre-session + redirect to clean URL
    U->>R: GET /recovery/continue
    R-->>U: Form with CSRF token
    U->>R: POST explicit action and required evidence
    R->>D: Verify and consume token atomically
    D-->>R: Succeeds exactly once
    R-->>U: Restricted recovery session, clean URL
```

The path of the previewer and the browser can be completely identical at the GET layer. The system does not need to open a special privilege-granting branch for a User-Agent assumed to be a "real human".

The pre-session can hold a random handle pointing to temporary server-side data, such as a lookup digest for the token and a CSRF secret. It only supports the form, does not yet prove the token is valid, and does not yet grant permission to alter account details.

If a scanner also receives a pre-session, that must not exclusively bind the token to the scanner. The user's browser can still create its own temporary state when opening the link afterward.

### 5.2. Cleaning the URL without losing usability

The entry endpoint can 303-redirect to a same-origin path, such as `/recovery/continue`, after saving the needed temporary reference on the server. Do not put the token into `Location`, cookie names, or metadata values.

The handle cookie needs appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite`, with a short lifetime. Choosing `SameSite` must account for users starting navigation from email and the system's CSRF policy; do not equate "cookie exists" with "account owner verified".

A clean URL reduces continued appearance of the token in navigation and subresources. It does not remove tokens already present in the email's URL, scanning systems, or initial request logs. CDN, proxy, tracing, and access log layers still need to strip secrets before saving.

### 5.3. Do not auto-submit actions on page load

Implementations like the following defeat the purpose of a confirmation step:

```javascript
// Do not use on recovery link intake pages.
window.addEventListener("load", () => {
  document.querySelector("#continue-form").submit();
});
```

Similarly, avoid `fetch` exchanging the token immediately on component mount, API prefetches with privilege-changing effects, or redirecting through a "confirm" URL that performs the action via GET.

The form should clearly describe the next action, use a submit button actively chosen by the user, and not execute automatically. If policy demands additional evidence, the backend must check that evidence before permitting privilege transfer. Frontend JavaScript is not the final decision maker.

## 6. Pseudocode for the privilege transfer point

The example below expresses core responsibilities, not a complete implementation for a framework:

```text
GET /recovery/entry:
    enforce size limits and validate incoming token format
    create temporary form state with TTL and resource limits
    store lookup digest, do not log token
    do not modify token or account state
    return handle cookie and same-origin redirect to /recovery/continue

HEAD /recovery/entry:
    return generic headers with no account information
    do not create privilege or consume token
    no need to create form state

POST /recovery/continue:
    load temporary state from handle cookie
    validate CSRF and request origin per policy
    validate submitted action and additional evidence if required

    begin transaction:
        find token by digest
        verify token exists, correct purpose, and correct transaction
        verify token not expired, not used, not revoked
        re-check all conditions depending on current state

        conditional update ISSUED -> CONSUMED
        require exactly one record updated

        create restricted recovery session bound to same transaction
        record exchange result to support same-session retry

    commit
    return recovery session cookie and redirect to clean URL
```

Token consumption and next-session creation must belong to the same consistency boundary. If marking used first and session creation then fails, the user may get stuck. If creating the session first and consuming the token outside the transaction, two requests could receive two continuation grants.

If the success response is lost, a retry from the exact pre-session can be designed to recover the granted result. Do not turn retry mechanisms into a privilege for any party that merely resubmits an already-used token. Identifying the same session and protecting retry data are backend responsibilities.

For password reset flows, one can design token consumption directly inside the new-password POST instead of a separate session-exchange POST. The principles remain the same: GET does not consume, conditions are verified at action time, and state transitions execute atomically.

## 7. Previews may contain only generic information

Do not let templates or metadata turn a GET visit into a data-disclosure channel. Example generic page:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Account Recovery</title>
  <meta name="description"
        content="Continue the recovery process on the official page.">
  <meta property="og:title" content="Account Recovery">
  <meta property="og:description"
        content="Open the page to continue the recovery process.">
</head>
<body>
  <p>Continue the account recovery process on the official page.</p>
</body>
</html>
```

This is an example of publicly safe content, not the entire form. Data to avoid in title, description, Open Graph, Twitter Card, JSON-LD, and preview content includes:

- Tokens or full URLs containing tokens.
- Email addresses, usernames, and account identifiers.
- Information like "this account does not have MFA enabled" or which factor was lost.
- Messages confirming token validity alongside identifying information.
- Image URLs with queries containing secrets or recovery identifiers.

If using a preview image, choose a static public image carrying no transaction parameters. Do not let `og:url`, canonical URLs, or support links copy the URL currently carrying a token.

Returning generic content does not prevent the fact that the user has shared the secret URL with a messaging platform. If a link is placed somewhere accessible to many people, treat secret confidentiality scope as changed and revoke based on risk assessment, rather than merely hiding preview tags.

## 8. Headers and crawler directives: roles and limits

Illustrative headers for a minimal recovery page:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Robots-Tag: noindex, nofollow
Content-Security-Policy: default-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'
```

The policy must match actual resources and be applied to the entry page, landing page, redirects, and related error branches.

- `no-store` instructs caches not to store the response; it does not retract copies at a system that already received the URL.
- `no-referrer` reduces leakage via the referrer header; it does not filter payloads that scripts send themselves.
- `noindex, nofollow` expresses directives to compliant crawlers; they do not authenticate recipients and do not prevent the initial request.
- CSP restricts resources and execution capabilities per configuration; it does not stop a non-browser client from calling endpoints directly.

`robots.txt` is also not an access control mechanism. Google states clearly that different crawlers may handle it differently and `robots.txt` should not be used to keep information secret. Blocking crawling can even prevent crawlers from seeing `noindex` directives on the page. [Source: Google Search Central — Limits of robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro).

Do not ask email-receiving organizations to disable security scanners just to make links work. The recovery flow should be compatible with normal passive scanning activity.

## 9. Why bot detection cannot be an authorization boundary

Some systems try to avoid consuming tokens by checking:

```text
if User-Agent contains "bot":
    only display page
else:
    use token immediately
```

This design still fails on the other branch. Scanners can use browser-like User-Agents; users can also access through proxies or embedded browsers. An attacker holding a token chooses request headers freely.

Signals like User-Agent, IP, overly fast open timing, Fetch Metadata, or prefetch-hint headers can support observation and risk evaluation. They do not replace evidence required for recovery, and cannot guarantee detecting all automated tools.

Also do not hard-bind the token to the IP of the first request. A scanner may open first; a user may switch networks or devices. If binding a transaction to a verified device, use evidence already established from initiation design, not taking "whoever GETs first" as the trusted device.

## 10. Availability, abuse prevention, and recipient experience

A link may receive multiple GET or HEAD requests before a genuine form submission. Therefore, separate resource limits from verification policy:

- Limit request size, access rate, and number of temporary pre-sessions to prevent filling state stores.
- Do not count each GET visit toward incorrect recovery code or identity-evidence attempt limits.
- Do not revoke a token merely because multiple scanners opened it.
- Do not send "recovery successful" emails or alter login sessions from a page-view event.
- Use token lifetimes based on risk and realistic mail delivery times; do not extend infinitely after each preview hit.
- Provide a way to request a new link when a token genuinely expires or is revoked, with responses that do not disclose accounts.

If issuing a new link invalidates the old link by policy, inform the user to use the latest email. Do not misinterpret an invalidated old link as proof a preview consumed the token when the cause was a replacement policy.

Messages after verification failure should be clear enough for recipients to continue safely without disclosing account data. Do not reprint the token on error pages, support messages, or redirect URLs.

## 11. Three scenarios to understand design boundaries

### A scanner follows all redirects

The scanner opens the URL, receives a temporary cookie, and follows the 303 to the generic page. It can read HTML, images, and metadata. The token remains in `ISSUED` state; no login session or permission to change authentication factors is granted. A user opening it later can still proceed.

### Two parties submit the form almost simultaneously

A user and another party who both know the token submit POSTs. The conditional update mechanism permits only one successful privilege exchange; the other party receives an appropriate error. This prevents reuse, though it does not guarantee the winner is the account owner. For sensitive recovery, policy must require additional evidence before permitting the final action.

### Loss of an MFA device or passkey

A preview of a recovery-starting link must not delete old factors, register a new passkey, or revoke current sessions. Even after the email token is accepted, the system preserves verification steps, waiting periods, or approvals required by the risk level. Receiving one email does not automatically expand into full account administration privileges.

Good design keeps link reading on the document-reading side, keeps state-changing privilege inside transactions with clear conditions, and keeps account details out of preview content. These properties must continue to be preserved when changing email providers, adding messaging apps, or changing how the frontend is built.