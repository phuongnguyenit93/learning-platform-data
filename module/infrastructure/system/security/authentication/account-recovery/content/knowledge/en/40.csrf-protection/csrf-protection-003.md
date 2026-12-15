# Same site cookie policy: SameSite policy for account recovery flows

## 1. What part of CSRF does SameSite address?

In an account recovery flow, the browser may hold a cookie representing a restricted recovery session. This cookie allows continuing verification, setting a new password, or registering a replacement authentication factor according to server-granted permissions.

When the browser automatically attaches cookies to requests, the server cannot rely solely on cookie presence to conclude the user intentionally requested an action. An attacker can attempt to cause the victim's browser to send a request to a sensitive endpoint. That is the context of cross-site request forgery, abbreviated CSRF.

**SameSite** is a cookie attribute that helps the browser decide whether to send a cookie in a cross-site request context. It reduces certain cases where cookies automatically accompany requests from other sites, but it does not verify user identity, operation contents, or recovery evidence.

In this article, SameSite policy is designed for an account recovery module when users lose their password, MFA, passkey, or device. Cookie names, endpoints, and lifetimes are architectural examples; choosing a policy must be based on actual navigation flows.

## 2. Distinguishing site, origin, and cookie scope

These three concepts are related but not identical:

| Concept | Primary components | Question it answers |
| --- | --- | --- |
| Origin | Scheme, hostname, port | Do two resources share the same origin for origin-based policies? |
| Site in schemeful same-site context | Scheme and registrable domain | Do two addresses belong to the same site? |
| Cookie scope | Host or Domain, Path, and related attributes | Does the cookie match the request address and sending conditions? |

A registrable domain is determined by public suffix boundaries, not always by taking the last two labels of a hostname. For example, domains with multi-label public suffixes or platforms offering domains to multiple tenants must be handled properly.

Under the schemeful same-site model, the scheme participates in determining the site, whereas port distinguishes origins without distinguishing sites. [Source: web.dev, Same-site and same-origin](https://web.dev/articles/same-site-same-origin).

Suppose the recovery page is at `https://accounts.example.com`:

| Other address | Origin relationship | Site relationship of the URL pair |
| --- | --- | --- |
| `https://accounts.example.com/recover` | Same origin | Same site |
| `https://app.example.com` | Cross-origin | Same site |
| `https://untrusted.example.com` | Cross-origin | Same site |
| `https://accounts.example.com:8443` | Cross-origin | Same site |
| `http://accounts.example.com` | Cross-origin | Cross-site due to scheme |
| `https://mail.example.net` | Cross-origin | Cross-site |

This table illustrates URL relationships; iframe contexts, ancestor chains, and redirects can also affect how browsers evaluate a request. Do not predict every behavior solely by comparing two URL hostnames.

An important consequence: a compromised subdomain can still belong to the same site as the recovery page. `SameSite=Strict` does not mean "only requests from the exact origin of the recovery page receive the cookie."

A host-only cookie does not change this either. It prevents the cookie from being sent to sibling hosts, but a request initiated by a sibling host **to the recovery host** can still be classified as same-site.

## 3. Properly understanding the three SameSite values

### 3.1. `SameSite=Strict`

`Strict` restricts sending the cookie in cross-site requests, including initial navigations from an external site. It is suitable when all steps requiring the cookie can occur within an already established same-site context.

In return, a user clicking a link from webmail to the recovery page might not carry an existing Strict cookie on the first request. This is behavior that must be designed around upfront, not a reason to skip verification when the cookie is absent.

### 3.2. `SameSite=Lax`

`Lax` allows cookies in same-site contexts and in certain top-level cross-site navigations using safe HTTP methods, typically clicking a GET link.

It does not allow cookies in all cross-site requests. A cross-site fetch, embedded image, iframe, or form POST does not receive the GET navigation exception merely because the target URL is the same.

Because top-level GET can carry Lax cookies, GET must never perform sensitive state changes such as setting a password, removing MFA, or registering a new passkey. You cannot fix an account-modifying GET endpoint merely by adding `SameSite=Lax`.

### 3.3. `SameSite=None`

`None` allows the cookie to be considered for sending in both same-site and cross-site contexts. Cookies using this value must include `Secure` in browsers enforcing the corresponding rule.

`None` does not disable access control, nor does it guarantee the cookie will always be sent. Third-party cookie blocking policies or embedded environments can still prevent it from working. Do not choose `None` for all cookies simply because one special callback requires a cross-site cookie.

Basic behaviors of the three values, along with the `Secure` requirement for `None`, are documented in browser cookie references. [Source: MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

### 3.4. Basic cookie-sending matrix

The table below assumes the cookie is unexpired, matches host/path, satisfies `Secure`, credentials mode allows it, and it is not blocked by browser-specific policies:

| Request context | Strict | Explicit Lax | None |
| --- | --- | --- | --- |
| Request classified as same-site | May be sent | May be sent | May be sent |
| Cross-site top-level GET navigation | Not sent | May be sent | May be sent |
| Cross-site top-level POST | Not sent | Not sent | May be sent |
| Cross-site fetch or subresource | Not sent | Not sent | May be sent |
| Cross-site navigation inside an iframe | Not sent | Not sent | May be sent |

"May be sent" means SameSite does not block in that row, not that the cookie is guaranteed to appear. In particular, Fetch credentials mode and browser cookie policies still apply independently.

### 3.5. Do not omit the attribute and rely on defaults

Some browsers use a default close to Lax when SameSite is omitted. Some environments apply a temporary relaxation for newly set cookies, allowing certain top-level POSTs during roughly the first two minutes. This default exception must not be equated with explicitly declaring `SameSite=Lax`. [Source: MDN Set-Cookie, Lax section](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#lax).

Therefore, explicitly declare the value for every cookie. Do not substitute "on my browser the cookie wasn't sent" for a policy defined on the server and across supported environments.

## 4. Selecting policies by cookie role

A single SameSite choice should not be applied to every cookie in the system. Full login cookies, restricted recovery cookies, and callback correlation cookies can have different requirements.

| Cookie or context | Reference policy | Conditions to maintain |
| --- | --- | --- |
| Recovery session after the intake step | Strict if the flow allows | Sensitive steps execute from trusted pages with CSRF validation |
| Recovery session needing continuation via top-level email link | Intentional Lax | GET never changes credentials; POST remains protected |
| Correlation cookie for mandatory cross-site POST callback | None only within necessary scope | Secure, short-lived, transaction-bound, and replay-protected |
| Full login cookie | Application-specific policy | Do not relax merely to work around a recovery flow bug |
| UI preferences | Based on actual need | Must not contain recovery permissions or trusted verification state |

Strict is a stronger choice against many cross-site requests, but it does not make a design without account binding valid. Lax can be a reasonable choice when the flow requires it, provided the top-level GET exception is understood and sensitive actions retain independent protection.

Callback cookies must be separated in purpose from cookies granting authority to change credentials. "Received a protocol-valid callback" and "authorized to reset MFA" are two distinct decisions.

## 5. Flow for opening recovery links from email

Suppose a user holds a Strict `__Host-recovery` cookie and clicks a link from webmail on another site. The initial navigation request might not carry that cookie.

The application must not handle this situation by:

- Automatically treating the user as the account owner because the URL contains an `accountId`.
- Taking an account from another login session and binding it to the email token without verification.
- Disabling browser binding or CSRF checks to avoid showing an error message.
- Switching full login cookies to None application-wide.

A reference organization:

```mermaid
sequenceDiagram
    participant M as Cross-site webmail
    participant B as Browser
    participant R as Recovery origin
    M->>B: User opens link
    B->>R: GET landing page, cookie depends on SameSite
    R-->>B: Minimal intermediate page, no credential change
    B->>R: Same-origin POST confirmation and required evidence
    R->>R: Verify token, context, account, and policy
    R-->>B: Restricted recovery session or valid next step
    B->>R: POST credential change with CSRF defense
    R->>R: Re-verify and commit single-use change
```

The intermediate page can establish a temporary context for anti-forgery protection, but it must never turn a passive page load into a credential change or irreversible consumption of the sole evidence. Email link scanners may open URLs before the user does.

Tokens in email must be protected from unnecessary logs and scripts; clean URLs on later steps, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` help reduce related leak paths. They complement SameSite without altering how that attribute governs cookie transmission.

There is no magic redirect chain that always makes Strict work for every flow. Redirects can preserve or change HTTP methods, and browsers also inspect navigation context. If a design needs a dedicated intake endpoint, specify that endpoint's permissions and re-verify on the sensitive POST instead of relying on assumptions about redirect chains.

## 6. Example cookie configurations and the meaning of each attribute

Restricted recovery session, used only within an established same-site flow:

```http
Set-Cookie: __Host-recovery=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=600
Cache-Control: no-store
```

Variant when the flow needs the cookie during a GET navigation from email:

```http
Set-Cookie: __Host-recovery=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
```

The two lines above are alternative options, not two cookies to be set simultaneously. The 600-second value is only an example. The server must maintain its own expiration and revocation state.

| Attribute | Role | What must not be inferred |
| --- | --- | --- |
| `Secure` | Restricts sending over HTTPS connections in compliant deployments | Does not encrypt every copy of the cookie on the device |
| `HttpOnly` | Prevents JavaScript from reading the cookie via standard APIs | Does not stop malicious scripts from using the browser to send cookie-bearing requests |
| `SameSite` | Restricts sending based on site context | Not an account check or exact origin check |
| `Path=/` | Defines the URL path scope for sending the cookie | Not an authorization boundary between apps on the same host |
| Omitting `Domain` | Keeps the cookie host-only | Does not block every same-site request initiated by a sibling host |
| `Max-Age` | Limits cookie lifetime on the client | Does not replace server-side revocation or TTL |

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute in browsers supporting this rule. It helps prevent a subdomain from setting a Domain cookie with the same name to influence the target host. The server must check the exact prefixed cookie name rather than stripping the prefix during handling. [Source: MDN secure cookie configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies).

Example incompatible with the prefix requirements:

```http
Set-Cookie: __Host-recovery=<id>; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Strict
```

When changing policies or clearing old cookies, you must know the exact issued name and scope. A host-only cookie and a Domain cookie can cause duplicate names in a request; do not use an arbitrary "take the first one" rule to resolve a sensitive recovery session.

## 7. Which server-side checks must SameSite be paired with?

### 7.1. CSRF token bound to the recovery session

For cookie-based credential-changing endpoints, a server-issued CSRF token bound to the exact recovery session can be used. The frontend sends the token via a form field or header per contract; the server must not accept "the CSRF cookie is also present" as sufficient proof.

If using double-submit, design against cookie injection and session binding issues, such as an appropriate signed double-submit pattern. Do not assume a random cookie and a field with the same string are secure in environments with untrusted subdomains.

OWASP treats SameSite as an additional defense-in-depth layer across many deployment models and highlights risks from sibling hosts sharing a registrable domain. The application constraints in this article build upon that limitation. [Source: OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Example final request of a restricted flow:

```http
POST /recovery/complete HTTP/1.1
Host: accounts.example.com
Origin: https://accounts.example.com
Cookie: __Host-recovery=<opaque-random-id>
Content-Type: application/json
X-CSRF-Token: <session-bound-csrf-token>

{
  "newPassword": "<user-entered-secret>"
}
```

This is a structural request illustration, not data to log. The CSRF token does not replace recovery tokens, does not prove the user passed MFA, and does not allow skipping policy checks before commit.

### 7.2. Checking Origin or allowed sources

Sources must be compared by exact origin: scheme, hostname, and effective port. Do not use `contains("example.com")`, boundaryless suffix checks, or accept every subdomain merely because SameSite also considers them same-site.

The server must know its canonical target origin from trusted configuration. Behind a reverse proxy, never read an arbitrary client-controlled `Host` or `X-Forwarded-Host` header and turn source validation into a loop comparing against attacker-supplied data.

When Origin is absent, Referer may be used according to a designed policy and proper URL parsing. An absent header or `Origin: null` does not prove a request is valid. A fallback must rely on an explicitly configured CSRF mechanism; never simply "allow when the header is missing."

Protocol callbacks from an external provider are a special case. They have an expected source and dedicated verification rules, and should not be added to the allowlist of every password-change endpoint.

### 7.3. Fetch Metadata helps classify but grants no authority

`Sec-Fetch-Site` indicates contexts such as `same-origin`, `same-site`, `cross-site`, or `none`. It helps the server filter out requests incompatible with an endpoint's function. [Source: MDN Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site).

Do not equate `same-site` with trusted if there are sibling hosts outside full control. Nor is the value `none` proof that the user consented to change credentials; it can appear in certain direct navigations.

These headers do not replace access control. Non-browser clients can forge them, while some environments may omit them. APIs need a plan for handling missing metadata while preserving the chosen CSRF and authentication boundaries.

### 7.4. Decision flow for sensitive endpoints

A conceptual model:

```text
completeRecovery(request):
    requireAllowedMethodAndContentType(request)
    session = requireActiveLimitedRecoverySession(request.cookie)
    requireExpectedRecoveryFlow(session, request)
    enforceConfiguredSourcePolicy(request)
    requireValidCsrfDefense(request, session)
    requireCurrentRecoveryProofsAndRiskPolicy(session)

    transaction:
        requireFlowStillUsable(session)
        consumeAuthorizationOnce(session)
        changeOnlyAuthorizedCredential(session, request)
        persistRequiredSessionInvalidation(session.account)

    finishRecoverySessionAndReturnMinimalResult()
```

SameSite is enforced by the browser before the request arrives here; the server must still verify all applicable conditions. When the cookie is missing, the endpoint must not reconstruct a verified session from an `accountId` in the body.

## 8. Same-site subdomains, CORS, and XSS

### 8.1. A sibling host can still send requests with cookies

Suppose `untrusted.example.com` is compromised, while the host-only recovery cookie belongs to `accounts.example.com`. The compromised host does not directly receive the recovery cookie when the user visits it.

However, it can attempt to submit a form or request to `accounts.example.com`. If the browser classifies the request as same-site and other conditions hold, Strict does not strip the cookie solely because the source is cross-origin.

Session-bound CSRF tokens, exact origin allowlists, sibling-host controls, and same-origin content hygiene therefore remain vital. `__Host-` helps counter certain cookie-overwrite behaviors from subdomains; it does not turn sibling hosts into cross-site origins.

### 8.2. SameSite and Fetch credentials are separate filters

Fetch defaults to `credentials: "same-origin"`. A request from `app.example.com` to `accounts.example.com` is cross-origin despite being same-site; to send credentials in a cross-origin design, the client must select the appropriate mode. [Source: MDN Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials).

Conversely, `credentials: "include"` does not force the browser to send Strict or Lax cookies in a cross-site context blocked by SameSite. Nor does it override third-party cookie policies.

Thus, when a cookie does not appear, distinguish Fetch credentials mode, cookie scope, SameSite, and browser policies. Do not fix every issue by switching to None or opening CORS to all origins.

### 8.3. CORS is not a general barrier against sending requests

CORS governs certain cross-origin script interactions, including permission to read responses. An HTML form can trigger a request without scripts reading the result; certain simple requests can also reach the server without a preflight.

When designing a JSON-only API requiring a dedicated CSRF header, preflight behavior can be leveraged as part of the policy, but it must be enforced properly on the server without overly permissive CORS. Never leave an endpoint accepting unprotected form bodies while relying on the main frontend using JSON.

Origins granted credentialed CORS must be explicitly selected. Never reflect arbitrary Origins in responses simply to stop console errors.

### 8.4. SameSite does not solve XSS or client-side CSRF

Malicious script running inside the recovery origin can send requests in a context treated as trusted. An HttpOnly cookie may not be readable, yet the browser can still attach the cookie to requests issued by that script.

Even without directly injected attacker scripts, the frontend could read an untrusted URL or message and invoke a sensitive endpoint itself. If attacker-controlled data becomes the request URL, method, or body, SameSite does not verify intent on the application's behalf.

Scripts, frontend inputs, and request construction must be controlled while keeping operation bindings on the server. Confirmation buttons or standalone CAPTCHAs do not replace request and authorization validation either.

## 9. Identity verification callbacks from external sites

An MFA recovery workflow may redirect the user to an identity verification provider and receive a callback. If the callback uses a top-level POST, Strict and Lax cookies may not be sent because it is a cross-site context.

Do not solve this by dropping transaction correlation checks when the cookie is missing. A signed `state` value only proves data was signed per design; without binding to the exact transaction and allowed browser or channel for continuation, it is insufficient against cross-user flow swapping.

A design must clearly define:

1. Who created the transaction and which account it is bound to.
2. Which browser or channel is authorized to continue that transaction.
3. How the provider response is verified under the protocol in use.
4. How replay, expiration, and transaction reuse are blocked.
5. What limited permissions are granted after the callback and what evidence is still missing.

If a cross-site cookie is needed for correlation, a dedicated, short-lived, unpredictable cookie scoped only to that transaction may be used:

```http
Set-Cookie: __Host-recovery-correlation=<transaction-binding>; Path=/; Secure; HttpOnly; SameSite=None; Max-Age=180
```

This example grants no account access and does not replace a full login cookie. The server must bind the cookie to the stored transaction, process the response according to the protocol, and only unlock the next step after all conditions succeed.

Some browsers or embedded environments may still block the required cookie. In those cases, provide a designed continuation path on the top-level origin or safely restart the transaction; never disable browser binding, move permissions into localStorage, or trust a callback merely because it arrives over HTTPS.

Whether `SameSite=None` works also depends on the environment's third-party cookie policy. Never build the sole recovery flow on the assumption that every iframe or webview preserves this cookie. [Source: MDN Third-party cookies](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies).

## 10. Cookie lifecycle and behavior when cookies are missing

### 10.1. Step transitions must not expand privileges unexpectedly

Pre-verification sessions, limited verified sessions, and full login sessions require clear boundaries. When privilege levels change, a new session identifier may need to be generated or related state rotated by design, rather than keeping an identifier an attacker could have known from the initial stage.

CSRF tokens must also be bound to the current session. Never accept old tokens indefinitely after session rotation or skip checking on the first POST after returning from email.

### 10.2. Absent cookie does not mean logged out or invalid token

A request may lack a cookie due to SameSite, expiration, user deletion, blocking, wrong Path, or different host. Endpoints should respond based on the actual determinable state, never guessing that a missing cookie means the user passed verification in another way.

A public landing page can show instructions to start or continue. A sensitive completion endpoint must require appropriate authorization and reject when absent. The two endpoint types should not share a fallback that automatically grants permissions.

Error messages do not need to disclose account names, evidence details, or which cookie protects which layer. They can instruct the user to open the official recovery page or restart the workflow per policy.

### 10.3. Terminating server-side authority and deleting cookies with the right scope

Upon completion or cancellation, the server terminates the used recovery authorization and sends a cookie deletion directive:

```http
Set-Cookie: __Host-recovery=; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=0
Cache-Control: no-store
```

Name, host/Domain, and Path must accurately identify the cookie to delete. SameSite does not form part of a cookie's distinct identity key, but keeping configuration consistent helps avoid confusion across deployment versions.

Deleting the cookie in the browser is not enough to revoke a leaked copy of the identifier. Server-side session state, expiration, single-use enforcement, and policy-driven invalidation of old sessions must still operate independently.

### 10.4. The server cannot read the SameSite attribute from the Cookie header

Normal requests only transmit cookie name-value pairs, not the original `SameSite`, `Secure`, or `HttpOnly` attributes. The server must know its policy from its own issuance configuration, rather than expecting to read a SameSite metadata field from incoming requests to make authorization decisions.

Both the application layer and any reverse proxy capable of rewriting `Set-Cookie` must be managed. A proxy rule adding `SameSite=None` to every cookie can accidentally relax a recovery session designed to be Strict. When changing policies, cookies already stored on clients must be updated via deployment lifecycle handling—they do not transform automatically merely because a configuration variable changed on the server.

## 11. Two application scenarios

### Scenario A: password recovery started from email

The product requires users to open a top-level link from email and continue on the recovery origin. The team chooses a restricted Lax cookie because continuing this navigation flow requires it.

GET only displays the landing page or appropriate state. The password-setting POST requires a valid session, CSRF token, allowed source, and still-valid evidence. The single-use token is consumed alongside the protected change; the recovery cookie is terminated after completion.

If an attacker navigates the victim to a GET URL, Lax may send the cookie, but GET is not permitted to change passwords. If an attacker submits a cross-site form POST, the SameSite layer helps block the cookie in that context; CSRF and authorization checks at the API remain in place for remaining paths.

### Scenario B: compromised subdomain on the same site

The application uses Strict, but a sibling host on the same site is compromised. The attacker attempts to send requests to the recovery origin.

Strict does not exclude requests solely because they come from a different subdomain. Host-only and the `__Host-` prefix protect certain scoping and cookie-injection aspects, but they are not an exact source filter for every request.

The endpoint still requires a session-bound CSRF token, enforces an origin-based source policy, and verifies the permitted recovery step. A request missing any condition cannot alter MFA or add a passkey. This example shows that Strict's value must be evaluated alongside the trust model across hosts.

## 12. Decisions that must be explicitly documented

| Question | Required policy content |
| --- | --- |
| Which cookie grants what authority? | Distinguish full session, restricted recovery, and callback correlation |
| Does the flow start from cross-site email? | First-request behavior under Strict/Lax and the intake point |
| Is there a cross-site POST callback? | Protocol, dedicated correlation cookie, and transaction binding method |
| Are there untrusted subdomains or tenants? | Origin boundaries, host-only scope, and independent CSRF defenses |
| What do GET endpoints do? | Never change credentials, never auto-grant permissions bypassing evidence |
| What happens when cookies are missing? | Guidance or rejection per endpoint role; never skip verification |
| How are CORS and Fetch credentials configured? | Specific origins, credentials mode, and actually supported request types |
| What happens on completion or revocation? | Server-side session termination, properly scoped cookie deletion, and session controls |

SameSite is a browser mechanism governing cookie transmission, not an entire recovery policy. A sound design selects values based on real flows and maintains authorization boundaries even when cookies are sent from unexpected contexts or omitted during legitimate actions.

Detailed cookie definitions and algorithms can be cross-referenced in the RFC6265bis working document; it is an Internet-Draft and should be read alongside the behavior of the browser environments the product supports. [Source: HTTP Working Group, Cookies: HTTP State Management Mechanism](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html).
