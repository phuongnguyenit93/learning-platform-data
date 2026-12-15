# Recovery page origin

## 1. Origin is part of the trust boundary

A recovery page accepts inputs that can lead to password resets, MFA changes, or re-enrollment of authentication methods. Therefore, deciding where the page is hosted directly affects which JavaScript code, applications, and services can influence the recovery process.

A page with the right logo and UI does not prove it belongs to the system. HTTPS protects the connection to the hostname being accessed, yet a spoofed hostname can also have a valid certificate. Users need to reach the official address; the system must ensure that both the issued link and the endpoint receiving the data belong to the chosen boundary.

There are three addresses to distinguish in design:

| Component | Question to answer |
| --- | --- |
| Page origin | Where are the HTML and code running in the browser served from? |
| API origin | Where are tokens, new passwords, and confirmation actions sent? |
| Post-recovery navigation target | Which address will the user be redirected to upon completion? |

The three components may share the same origin or differ depending on architecture. Allowing one target does not automatically allow the other two. A valid URL for returning to the sign-in page is not inherently a valid destination to receive recovery tokens.

## 2. What makes up an origin?

For standard HTTP(S) URLs, an origin is defined by scheme, host, and port. Path, query, and fragment do not create a new origin. This separation is described in [RFC 6454 on Web Origin](https://www.rfc-editor.org/rfc/rfc6454.html).

Taking `https://accounts.example.invalid/recovery/start` as the official address in the example:

| Comparison URL | Same origin? | Explanation |
| --- | --- | --- |
| `https://accounts.example.invalid/login` | Yes | Differs only by path |
| `https://accounts.example.invalid/recovery/start?step=2` | Yes | Query does not change origin |
| `https://accounts.example.invalid:443/recovery/start` | Yes | 443 is the default HTTPS port |
| `http://accounts.example.invalid/recovery/start` | No | Different scheme |
| `https://accounts.example.invalid:8443/recovery/start` | No | Different effective port |
| `https://help.example.invalid/recovery/start` | No | Different host |
| `https://accounts.example.invalid.attacker.invalid/recovery/start` | No | Host belongs to a different address |

The `.invalid` domains in this article are used for illustration only, not active endpoints.

An important consequence: placing recovery at `/secure/recovery` does not isolate it from `/blog` on the same origin. A safe-sounding directory name does not add an extra browser isolation layer.

### Same-origin and same-site serve different boundaries

Two subdomains can have different origins while still being same-site. For HTTP(S), the site concept considers scheme and registrable domain; port does not separate sites the way it separates origins. This distinction is stated in the [HTML Standard on origins and sites](https://html.spec.whatwg.org/multipage/browsers.html#sites).

Therefore, a page on a marketing subdomain must not be treated as identical to the recovery page merely because the same company manages both. Actual permissions must be evaluated by origin and related mechanisms, not inferred from domain name similarity.

## 3. Choosing where to host the recovery page

The goal is to narrow down which components can execute code or modify content on the recovery page. Choosing a separate hostname only has value when deployment permissions, content, and configuration of that hostname are also managed appropriately.

| Option | Advantages | What must be controlled |
| --- | --- | --- |
| Same origin as the main application | Relative API calls and simpler session integration | Code on the application origin can affect recovery if exploited |
| Dedicated subdomain, such as `accounts.example.invalid` | Can separate applications, cookies, and deployment permissions | Must still consider same-site relationships and risks from adjacent subdomains |
| Separate registrable domain for identity | Can further separate the site boundary | Increases requirements for domain management, address recognition, and cross-system integration |

There is no single option suitable for every product. For a small, tightly managed application, sharing an origin can be reasonable. For platforms with user-generated content, multiple deployment teams, or multiple tenants, separating the identity page often makes boundaries clearer, though it does not automatically fix authorization flaws.

Content that requires special consideration when sharing an origin with recovery includes customer-uploaded HTML pages, document viewers capable of executing scripts, poorly maintained legacy applications, and externally managed plugins. If such a component has a vulnerability allowing script execution on the same origin, the recovery path creates no separate barrier.

Even if a script file is loaded from a different domain, a script included and executed by the page can still interact with the page with the privileges of that context. Therefore, choosing an origin must go hand in hand with deciding which code is permitted to run on the recovery page.

## 4. Issuing links from trusted configuration

The official origin must come from a server-controlled configuration source. Do not take the hostname directly from the forgot-password request to construct the email link. OWASP warns that relying on the `Host` header can lead to Host Header Injection; reset URLs should use a fixed address or a trusted domain allowlist. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Design configuration example, not a mandatory schema:

```yaml
recovery:
  publicOrigin: https://accounts.example.invalid
  entryPath: /recovery/start
  completionPath: /login
```

The following JavaScript snippet illustrates building the URL in the server-side link-issuing component:

```javascript
const RECOVERY_ORIGIN = "https://accounts.example.invalid";

function buildRecoveryLink(opaqueToken) {
  const link = new URL("/recovery/start", RECOVERY_ORIGIN);
  link.searchParams.set("token", opaqueToken);
  return link.href;
}
```

The snippet uses the URL API to parse the address and encode parameters, rather than concatenating the token directly into a URL string. This API is defined in the [WHATWG URL Standard](https://url.spec.whatwg.org/#api). The example only illustrates the origin source and link construction; it does not cover generating, storing, verifying, or revoking tokens. The resulting URL still contains a secret and must not be written verbatim to logs.

In a reverse proxy setup, the backend may see an internal host or scheme. Configuring the public origin prevents accidentally sending links pointing to an internal hostname or using HTTP. If the system genuinely needs forwarded information, only trust data provided by an identified trusted proxy and match it against configured allowed domains; do not trust arbitrary `X-Forwarded-Host` headers sent by clients.

In multi-tenant systems, the mapping from tenant to recovery origin must reside in verified configuration. A `tenantDomain` field in a request body is not proof that the sender controls that domain. When no valid mapping is found, the system must not fall back to a client-suggested domain.

## 5. Comparing addresses by URL components

Origin checks should not rely on whether a string contains a brand name or starts with a familiar prefix. For example:

```text
https://accounts.example.invalid.attacker.invalid/recovery
https://accounts.example.invalid@attacker.invalid/recovery
```

In the first URL, the host has a different suffix. In the second URL, the part before `@` is user information; the actual host is `attacker.invalid`. A substring search for `accounts.example.invalid` could accept both.

A recovery policy should explicitly define the HTTPS scheme, exact origin, and served paths. Parsing and normalization should use a URL library appropriate for the environment, followed by comparison against a small list of trusted values. Do not use `endsWith("example.invalid")` as the entire domain validation rule.

If a URL is used as a return destination, a same-origin check is still insufficient: a path on the official origin might be an open redirect endpoint. Choosing a fixed destination or mapping an internal code such as `LOGIN` to a known path is usually easier to control than accepting an arbitrary URL.

A JavaScript snippet checking `window.location.origin` on the official page only supports UI logic. It does not stop an impersonator from hosting another website and removing that check. The server must still control where credentials are issued and received; users still need to verify the correct hostname.

## 6. Keeping the page and API within the chosen boundary

An easy-to-reason-about approach is serving both the recovery page and API under a dedicated origin, for example:

```text
GET  https://accounts.example.invalid/recovery/start
POST https://accounts.example.invalid/recovery/confirm
```

The frontend can call the relative endpoint `/recovery/confirm`. The backend infrastructure may consist of multiple services, yet the browser still interacts with the defined public origin. Internal routing must not turn a client parameter into an arbitrary upstream target.

If the frontend and API have different origins, explicit integration configuration is required: which frontend origins are allowed, which requests carry credentials, and which mechanisms authorize the action. CORS is a protocol for servers to permit sharing responses across origins in the browser; it does not verify authorization to recover an account. [Fetch Standard on CORS](https://fetch.spec.whatwg.org/#http-cors-protocol).

Do not reflect every `Origin` header into `Access-Control-Allow-Origin` just to stop frontend errors. Do not pass tokens in the URL of an external API determined by a page parameter. The fact that the browser prevents scripts from reading a response does not prove the request never reached the server.

### Recovery session and cookies

If using cookies for the recovery session, a host-only cookie with appropriate attributes can be chosen. The following example uses dummy values only:

```http
Set-Cookie: __Host-recovery=DEMO_SESSION_NOT_VALID; Secure; HttpOnly; Path=/; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute, helping restrict the cookie to the host that set it. Cookies are still not isolated by port. `HttpOnly` restricts reading the cookie via JavaScript, but does not prevent scripts from sending requests using that session. [HTTP Cookies Specification](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html).

The `SameSite` value must fit flows arriving from email and legitimate navigation. Do not assume that setting `Strict` always preserves the experience; users opening links from outside the site might not have existing cookies sent. The recovery session must also have narrow privileges and must not automatically become a full login session just because the browser already holds a cookie.

### Request origin and CSRF protection

For state-changing actions, the server needs appropriate CSRF protection, such as a session-bound CSRF token combined with request origin checks. The `Origin` header and Fetch Metadata are useful signals in a browser context; they do not replace proof that the user passed recovery verification. Do not rely solely on `SameSite` when adjacent subdomains may be untrusted. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Opening a page via GET should not directly change a password, remove MFA, or register a new authentication method. Those steps require explicit confirmation actions and valid server-side verification state. Requests missing origin signals need a clear handling policy on the relevant endpoint, rather than being assumed trustworthy by default.

## 7. Protecting the display context of the official page

A recovery page may be placed inside another website's iframe to trick user interactions. Forms can also be pointed to an unintended target if the page is altered. CSP provides directives to control page embedding and form submission targets. [Content Security Policy Level 3](https://www.w3.org/TR/CSP3/).

Example response header for a self-contained page using only same-origin resources:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
```

In the example, `frame-ancestors 'none'` forbids embedding the page; `form-action 'self'` restricts where forms can submit; `connect-src 'self'` restricts connections governed by this directive. `frame-ancestors` must be sent via an HTTP header and has no effect when placed only in a meta tag.

This is an illustrative policy for the architecture described above. If the application needs cross-origin APIs or inline scripts, the corresponding sources and authorization mechanisms must be designed intentionally. Widening with wildcards just to avoid errors weakens the chosen boundary. CSP also does not fix API authorization bugs or make a compromised origin trustworthy.

## 8. Design example for an account recovery platform

Suppose a platform has three zones:

```text
app.example.invalid          Main application
accounts.example.invalid     Sign-in and recovery
uploads.example.invalid      User-supplied content
```

This is an illustrative allocation, not a guarantee that the three subdomains are fully isolated.

A recovery flow may proceed as follows:

1. The user requests recovery from the application; the server identifies the account and creates a request according to anti-abuse policies.
2. The email-sending component constructs the link from the public origin `https://accounts.example.invalid`, not using a host supplied by the requester.
3. The browser opens the page on that origin. The page does not need to run scripts from the uploads zone or external support tools to verify the token.
4. Confirmation steps are submitted to the chosen recovery API. The server checks the token, request state, session privileges, and corresponding CSRF policy.
5. Upon completion, the system invalidates the appropriate recovery privileges and sends the user to the predetermined sign-in target. Do not forward the recovery token to the application via a return URL.

If `uploads.example.invalid` is compromised, a different origin prevents it from being treated as the same page context as accounts. However, requests from uploads must still be evaluated under server policy; a same-site relationship is not enough to grant permission to change passwords. If accounts uses a cookie with `Domain=example.invalid`, cookie scope must also be reviewed rather than assuming subdomain names solve all session isolation.

In cases of lost MFA or passkey, the correct origin protects only part of the interaction path. Identity-proofing policies, authorization to register new methods, and handling of existing sessions must still be enforced by the server. Being on the right hostname in the UI is not proof that the operator is the account owner.

## 9. Common misconceptions

| Misconception | Consequence for recovery |
| --- | --- |
| Changing the path separates the origin | Untrusted code on the same origin can still affect the page |
| Same company domain means same trust level | Subdomains operated by tenants or external parties may carry different risks |
| HTTPS proves the official website | Users may still be on a spoofed hostname |
| CORS allowing access means password reset is authorized | The API must still verify recovery privileges and valid state |
| Host-only cookies isolate all origin components | Cookies are not restricted by port |
| A valid `Origin` header proves identity | Request origin and account ownership are two separate conditions |
| The official page can redirect arbitrarily | Credentials or users may be sent outside the chosen boundary |

The recovery page origin must be determined from trusted configuration and maintained throughout the entire flow: the initial link, scripts running on the page, where data is received, and the final navigation target. That boundary reduces which components can access the recovery process, while decisions to allow account changes always require server-side evidence and enforcement.
