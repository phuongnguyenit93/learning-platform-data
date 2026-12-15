# Recovery link composition

## 1. The recovery link is part of the authorization mechanism

A recovery link is a URL sent to a registered email channel so the user can continue an account recovery process. It may participate in forgotten password, lost MFA, lost passkey, or lost authentication device flows. The level of privilege granted after using the link must depend on the purpose and risk level of each flow.

A recovery link typically carries a secret under the bearer model: whoever holds the secret can present it to the server to receive the designated privilege. Therefore, composing the URL is not merely string formatting. Choosing the wrong domain, adding an arbitrary redirect parameter, or letting the token pass through tracking systems can transfer recovery capability to someone else.

The example below illustrates shape only and contains no real token:

```text
https://accounts.example.test/account-recovery/email?token=<opaque-random-token>
```

In this lesson, the link is used to prove access to a recovery email channel. It does not inherently permit deleting MFA, registering a new passkey, or creating a full sign-in session. Accounts with high assurance requirements may need additional proof, waiting periods, or review workflows before those actions.

After this lesson, learners can identify the components of a link, distinguish routing data from secret proof, build links from trusted configuration, and design link intake without invalidating the link merely because an email scanner opens it.

## 2. Each URL component must have a clear role

| Component | Example | Role and constraints |
| --- | --- | --- |
| Scheme | `https` | Protects transport to the server; do not send HTTP links and rely on redirects. |
| Host | `accounts.example.test` | System-controlled domain verified in configuration. |
| Port | HTTPS default | Allow only ports explicitly supported by deployment configuration. |
| Path | `/account-recovery/email` | Dedicated endpoint; do not take arbitrary paths from the initiation request. |
| Query carrying secret | `token=...` | Proof to protect; must not be logged in plaintext or shared with third parties. |
| Optional display parameter | `lang=vi` | Affects UI only after value validation; does not determine account or privileges. |
| Optional fragment | Part after `#` | Excluded from the browser's initial HTTP request, but still present in the URL and email. |

A minimal structure is usually easier to govern than a URL containing lots of data copied from the account profile. The server can look up purpose, tenant, account, and expiration by token instead of putting everything into the URL.

### 2.1. Data that should not appear in the link

Do not put old passwords, other OTPs, access tokens, refresh tokens, sign-in session IDs, or unnecessary profile information into the link. Full email addresses and phone numbers should also be avoided because they increase personal data appearing in browser history, email systems, and logs.

Do not use parameters like the following to grant privileges:

```text
?accountId=123&purpose=REMOVE_MFA&expires=...&verified=true
```

The sender can tamper with those values. If the system needs similar data, the authoritative source must be a server-side record or integrity-protected and fully verified data. A `verified=true` flag in the URL is not verification proof.

### 2.2. Lookup identifier does not equal secret

A single opaque token can be used, or the structure can be split into:

```text
https://accounts.example.test/account-recovery/email?selector=<id>&verifier=<secret>
```

`selector` is a lookup key and must be treated as potentially known. `verifier` is a secret that must be sufficiently unpredictable and matched against the stored check value. Knowing the selector must not allow retrieving the verifier, viewing account details, or advancing recovery state.

There is no need to split out a selector if a design using the token's hash as the lookup key already meets requirements. Extra components are only useful when they solve a specific indexing, storage, or lifecycle need.

## 3. Selecting the origin from trusted configuration

**The origin used to issue links must come from controlled configuration or a tenant registry, not directly from user-submitted request data.**

A dangerous way to compose it is:

```text
link = request.scheme + "://" + request.host
       + "/account-recovery/email?token=" + token
```

In a misconfigured deployment, an attacker can influence `Host`, `X-Forwarded-Host`, or a `baseUrl` parameter. If the email sent to the victim contains a link pointing to the attacker's domain, clicking it sends the token there. The token can be stolen even if the path looks like the real recovery page.

A better design:

```text
trustedOrigin = configuredRecoveryOrigins[trustedTenantId]
link = buildUri(trustedOrigin, FIXED_RECOVERY_PATH, encodedToken)
```

`trustedTenantId` must be determined through a valid tenant mapping mechanism, not simply by taking a `tenant` string from a form and looking up any configuration. The token must then still be bound to the tenant in server-side verification data.

### 3.1. Validating configuration at startup or domain registration

A link-issuing origin must satisfy a clear policy:

- Scheme is HTTPS and host exactly matches an allowed domain.
- No userinfo such as `trusted.example@other.example`.
- No pre-attached query or fragment; any base path must be explicitly configured.
- Port is within allowed configuration and independent of the current request.
- Custom tenant domains have verified ownership, valid TLS, and managed lifecycles.

Do not validate domains using `contains`, `startsWith`, or an unanchored suffix check. For example, checking whether a string contains `accounts.example.test` can accept another host crafted to deceive.

Use a URI parser and consistent normalization rules for hostnames, casing, internationalized domain names, trailing dots on hosts, and ports. Ideally store canonical approved origins rather than accepting multiple representations at email-send time.

### 3.2. Reverse proxies do not automatically turn headers into trusted data

An application behind a proxy may need to know the external scheme or host, but must only trust forwarded headers from an authenticated proxy configured to strip or overwrite client-supplied data. For issuing recovery links, a dedicated configured origin usually reduces reliance on the proxy chain.

Do not return the link containing the token in the initiation response just so the client can send the email itself. The token must travel through a recovery channel determined from the profile and policy, not via an arbitrary recipient address in the request.

## 4. Designing the secret portion of the link

### 4.1. Random, opaque, and sufficiently long token

An illustrative choice is generating 32 bytes from a secure random generator and encoding with URL-safe Base64 without padding. The resulting value is 43 characters long and carries 256 bits of random data before encoding.

```text
raw bytes: 32 secure random bytes
encoding: Base64url without padding
example shape: [A-Za-z0-9_-]{43}
```

This length is an example choice, not a reason to skip rate limits, expiration, or state checks. Do not replace the secure random generator with timestamps, counters, account IDs, or a standard random function.

Do not use a hash of the email as the token: email sets can be guessed and the same email yields the same output. Hashing does not create entropy that the input did not already have.

Opaque tokens carry no directly readable claims. This avoids putting profile data into the URL and forces the verifier to use a controlled record. Signed tokens like JWT are a different design, requiring checks on signature, algorithm, issuer, audience, purpose, expiration, and single-use or revocation mechanisms. Merely signing data does not make it confidential and does not by itself prevent replay.

### 4.2. Store check values, not plaintext tokens unless necessary

A server-side record may contain:

```text
recovery_attempt_id
account_id
trusted_tenant_id
purpose
registered_channel_id
channel_version_at_issue
verifier_hash
issued_at
expires_at
consumed_at
revoked_at
policy_version
```

With a sufficiently strong random token, a cryptographic hash such as SHA-256 can be stored for verification instead of the plaintext token. An HMAC with a separately managed key is also an option depending on the threat model. Do not treat how high-entropy tokens are hashed as guidance for hashing user-chosen passwords; the two input types have different properties.

If the plaintext token is needed for email delivery retries, the send payload can be encrypted in the outbox store with minimal access permissions and retention period. The verification record still does not need to keep the plaintext token. Do not generate a new token each time a worker resends the same event, as that can create multiple unintended credentials.

### 4.3. Purpose and expiration must be bound server-side

Upon receiving a token, the server checks that the token belongs to the right account, tenant, recovery channel, purpose, and workflow state. A token proving email reception must not convert into a token for disabling MFA.

If the recovery email has changed or the account experienced a security event after issuance, policy may require revoking old tokens or matching channel versions. An `email` parameter sent by the person opening the link must not override the channel bound to the token.

`expires_at` must come from a server-side time source and be checked at use time. An `expires` value in the URL, if displayed to assist the UI, has no authority to extend the proof. Do not extend token lifetime just because the user opens or reloads the page multiple times.

A successful use must be recorded atomically alongside granting the corresponding restricted privilege, so two concurrent requests cannot both receive two independent privileges from one single-use token.

## 5. Composing links and context-appropriate encoding

### 5.1. Separating URI encoding from HTML escaping

These two operations serve two different boundaries:

| Operation | Goal |
| --- | --- |
| Encode query values | Prevent data from becoming delimiters or altering URI structure. |
| Escape HTML attributes | Prevent data from breaking out of the `href` attribute or creating unintended markup. |

For example, a link with two parameters in an HTML email needs `&` represented as `&amp;` in HTML markup:

```html
<a href="https://accounts.example.test/account-recovery/email?token=TOKEN_PLACEHOLDER&amp;lang=vi">
  Continue account recovery
</a>
```

The browser or email client will interpret the query delimiter back. The plain-text version uses a regular `&`. Do not put `&amp;` into the URL string stored as the real URL and then escape it a second time.

Use a component-by-component URI builder and a template engine with context-aware escaping. Do not concatenate unvalidated values such as `returnUrl`, `email`, or display names into HTML strings.

### 5.2. Minimal Java example with fixed origin and path

```java
import java.net.URI;
import java.security.SecureRandom;
import java.util.Base64;

final class RecoveryLinkFactory {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String TRUSTED_ORIGIN =
            "https://accounts.example.test";
    private static final String RECOVERY_PATH =
            "/account-recovery/email";

    static String newToken() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
    }

    static URI buildLink(String token) {
        if (token == null || !token.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid token format");
        }
        return URI.create(TRUSTED_ORIGIN + RECOVERY_PATH + "?token=" + token);
    }
}
```

In this example, string concatenation only uses a fixed origin and path along with a restricted token alphabet containing no query delimiters. If adding arbitrary data, a per-component encoding mechanism must be used; do not generalize this example into concatenating URLs with arbitrary input.

The snippet only illustrates token generation and URL formation. It does not yet store hashes, bind purpose and account, perform single-use transactions, send emails, rate limit, or manage sessions. In a multi-tenant system, replace the origin constant with a result fetched from a validated trusted registry.

Do not log `token`, the full URI, or exceptions containing the full URI. Constructing a `URI` object does not by itself make the secret inside it safe from logs or debuggers.

### 5.3. Receiver-side parser must be consistent

The endpoint should accept strictly one token parameter, limit the total URL size, and reject queries with duplicate tokens or ambiguous structure. Do not let one layer validate the first token while the business layer uses the last token.

Decode according to a single-pass contract, validate format, and then verify the secret. Do not loop decoding until no `%` characters remain, change token casing, trim, or alter the token to guess the sender's intent. The token is byte-exact sensitive data.

## 6. Do not let redirect parameters leak the token

A dangerous pattern is:

```text
https://accounts.example.test/account-recovery/email
    ?token=<secret>&next=https://external.example.test/collect
```

If the page forwards the token to `next`, or the destination page receives the source URL via another leakage mechanism, the secret has left the recovery boundary. Even when the token is not forwarded directly, an open redirect in a security email can still help trick users onto a fake site.

The simple approach is using a fixed continuation destination. If the product requires multiple destinations, store a server-controlled destination code such as `RECOVERY_PASSWORD_FORM` or `RECOVERY_REVIEW` in the workflow record and map it to a defined internal route.

Do not trust a relative URL simply because it does not start with `https:`. Forms like `//host`, backslashes, encoded characters, and differing parser normalizations can produce different interpretations. A list of destination codes is usually easier to govern than letting clients supply arbitrary URLs and trying to sanitize them.

The post-recovery destination must also not automatically create a full session or bypass MFA because of an `autoLogin=true` parameter. Privileges and behavior must be decided in server-side state transitions.

## 7. Opening the link, email scanners, and restricted recovery privileges

Email systems may open links to scan for malware, generate previews, or evaluate safety before the user clicks. A GET that immediately consumes the token or alters account state can cause the user to lose their link solely from this automated activity.

An illustrative flow separating display from receiving privilege:

```mermaid
sequenceDiagram
    participant M as User or scanner
    participant B as Browser
    participant R as Recovery service
    participant D as State store
    M->>R: GET link containing token
    R-->>B: Minimal confirmation page, token not consumed
    B->>R: POST confirmation with token and CSRF protection
    R->>D: Atomically verify and consume token
    D-->>R: Issue restricted recovery grant
    R-->>B: Restricted cookie and 303 to clean URL
```

The diagram shows a browser executing the confirmation step. A GET-only scanner stops at the display page and does not invalidate the token.

### 7.1. GET performs no sensitive changes

GET may inspect URL structure and display a minimal confirmation page. It must not change passwords, remove MFA, complete verification, mark the token used, revoke other tokens, or resend emails merely because the page was opened.

If the page creates a pre-verification context for CSRF protection, that context does not yet have recovery privileges. A cookie created on GET must not be treated as proof that the token has been exchanged for valid privileges.

The page may contain a form that POSTs to a fixed endpoint. If the token sits in a hidden field, it is still a secret present in the DOM: escape it properly for the context, remove unnecessary scripts, and do not send form contents to telemetry. A hidden field is not protection against JavaScript running on the same page.

### 7.2. POST exchanges the token for restricted privileges

When the user actively confirms, the POST must check CSRF per the application's design, including an anti-CSRF token bound to the pre-verification context and appropriate origin checks. A recovery token does not replace full CSRF protection and does not prove a request came from a trusted interface.

The server verifies the hash and constraints of the token, checking that it is unexpired, unrevoked, and unused. Marking it used and creating the recovery grant must occur in the same transaction or an equivalent atomic mechanism. If two POSTs race, only one state transition is granted privilege.

Upon success, a cookie like the following can be issued on the recovery origin:

```http
Set-Cookie: __Host-recovery=<opaque-grant>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Referrer-Policy: no-referrer
Location: /account-recovery/continue
```

The example corresponds to a `303 See Other` response; the lines above illustrate headers only. A cookie using the `__Host-` prefix has no `Domain` attribute, and requires `Path=/` and `Secure`. The design must set a short lifetime and verify expiration server-side. `SameSite` must fit the actual navigation flow and does not replace anti-CSRF measures.

The recovery grant permits only designated steps and is bound to the workflow, tenant, and account from the token record. It is not a regular sign-in session. When transitioning from an unverified context to a grant, create or rotate the identifier appropriately to avoid carrying over a previously fixated session.

A button click is not definitive proof of a human. Some scanners can execute scripts or forms. Do not use JavaScript to auto-POST immediately on page load; for high-risk actions, additional verification layers remain necessary per policy.

## 8. Reducing leakage along the link's path

### 8.1. HTTPS does not prevent all places from seeing the URL

HTTPS protects transport between respective endpoints, but the email containing the link still passes through email providers, mail filters, and user devices. Browsers, TLS-terminating proxies, CDNs, servers, and monitoring systems may process the plaintext URL within their scope.

Therefore, token lifetime and privileges must be restricted while controlling where the URL is recorded. Do not send real links to URL shorteners, preview services, or click-tracking platforms just to measure click rates.

### 8.2. Logs, traces, and analytics tools

Configure masking or stripping of sensitive query parameters at every layer capable of logging requests: ingress, reverse proxy, CDN, access logs, APM, error trackers, and customer support tools. Masking only in the controller does not help if a proxy already logged the URL earlier. A token placed in the path can also be logged; changing its position does not by itself solve leakage.

The link landing page should not load analytics, ads, tracking pixels, or third-party scripts. Do not send `window.location`, form data, or page contents containing the token into analytics events. Logs should use internal correlation IDs that carry no recovery privilege.

### 8.3. Referrer, cache, and page resources

Use explicit policies on pages carrying secrets, for example:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'none'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'
```

The CSP above fits a minimal HTML page needing no scripts, styles, or images. If adding resources, only genuinely required sources must be added. CSP mitigates certain browser-side attack paths; it does not replace token verification, CSRF protection, or log masking.

`Referrer-Policy: no-referrer` restricts the browser from sending the source URL on subsequent requests. `no-store` instructs compliant parties not to store the response, but does not erase URLs already present in emails, history, or logs. After a successful POST, redirect to a clean URL so normal navigation no longer carries the token.

### 8.4. Query and fragment have different trade-offs

| Secret location | Benefits | Remaining risks |
| --- | --- | --- |
| Query | Server receives directly; works with HTML pages requiring no JavaScript. | Token can reach request logs, history, and URL collectors. |
| Fragment | Browser omits fragment from the initial HTTP request. | Scripts on the page can read it; JavaScript is required to send the secret to the server; email and history still contain it. |

Fragments do not make a link immune to email providers, browser extensions, XSS, or full-URL trackers. If using fragments, a minimal landing page, safe POST mechanism, and removing the secret from the address bar after appropriate handling are required. Do not store tokens in local storage merely for navigation convenience.

Mutating history with JavaScript also does not erase copies already recorded earlier. Choose one architecture and govern the entire path, rather than combining independent tricks and assuming they form a complete guarantee.

## 9. Email content and behavior when a link is unusable

The email should clearly display the service, recovery purpose, familiar target domain, and validity period in the recipient's language. A button alongside a plain-text version for copying the full link can be provided. Visible text and `href` must point to the same trusted destination, avoiding legitimate-looking display text paired with a different actual URL.

Avoid URL shorteners and disable click tracking for recovery emails when the sending tool allows it. A tracking system that generates an intermediate URL and receives a target URL containing the token becomes part of the secret boundary. If a corporate recipient's email infrastructure rewrites links for scanning, evaluate the actual flow; do not infer link safety solely from pre-send HTML.

The email can instruct recipients who did not request recovery to ignore it and visit the official site if assistance is needed. Do not ask them to reply with the token or send screenshots of the full link to support. A compromised email address or auto-forwarding rule can break link confidentiality; for high-risk accounts, more independent verification factors are needed.

When a link is invalid, expired, used, or revoked, the public response should limit revealing account information and guide starting a new request through a controlled flow. Do not return the full email address or username merely because the sender knows a selector.

If the user opens the link on another device, a clear policy is required: allow continuation after risk evaluation, require additional proof, or provide an appropriate support path. Do not hard-bind to IP or User-Agent as if they were identity; users who lost a device often have to change access environments.

Success at the email step does not automatically extend old sessions or sign in across all devices. After recovery completes, the system applies session policy, revokes remaining proofs, and sends a security notification via an appropriate channel.

## 10. Invariants and scenarios to verify during implementation

A recovery link design must maintain the following invariants:

1. Every issued link uses a controlled origin and path; request input cannot change where the secret is sent.
2. Tokens reveal no account data, are sufficiently unpredictable, are time-limited, and serve only their server-bound purpose.
3. Modifying account, tenant, purpose, redirect destination, or expiration in the URL cannot mint new privileges.
4. GET and preview activity do not consume the token or alter authentication credentials.
5. Only one atomic state transition is permitted to exchange a single-use token for a restricted grant.
6. Logs, traces, email tracking, and page resources do not receive secrets beyond accepted scope.
7. Recovery grants, sign-in sessions, and privileges to change authentication factors are governed separately by risk level.

During implementation, scenarios worth verifying include:

| Scenario | Expected outcome |
| --- | --- |
| Sending fake Host or forwarded host at initiation | Email still uses configured origin or request is rejected per policy. |
| Supplying external `next` domain or ambiguous URL | Secret is not forwarded and navigation stays within defined destination list. |
| Scanner sends GET to link before user | Token is not consumed; user can still perform valid confirmation step. |
| Sending two concurrent POSTs using the same token | Only one grant issuance commits. |
| Altering tenant, account, or purpose in request | Privilege remains bound to token record; mismatched context is rejected. |
| Sending query with two tokens or abnormally encoded token | Parser rejects ambiguity; no discrepancy between validation and usage layers. |
| Token is expired, revoked, or belongs to an old channel version | No grant issued; appropriate public guidance returned. |
| Loading page through CDN, proxy, and monitoring tools | No plaintext token found in stored logs or analytics events. |
| Clicking HTML email and copying plain-text version | Both go to the same valid origin, path, and token; no double-escaping errors. |
| Using email link to request removing MFA or adding a passkey | Does not bypass proofs and policies specific to sensitive operations. |

These scenarios describe what to verify in an operational system. A neat-looking URL or syntactically valid link-building snippet does not prove the recovery flow is secure. Security comes from trusted origin sources, clearly scoped secrets, atomic state transitions, and control over everywhere the link passes.
