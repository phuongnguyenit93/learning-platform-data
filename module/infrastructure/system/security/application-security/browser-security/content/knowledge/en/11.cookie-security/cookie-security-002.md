# Host-only cookies: restricting cookies to the exact hostname

## 1. What is a host-only cookie?

A **host-only cookie** is a cookie bound by the browser to the exact hostname that issued it. When the server sends a `Set-Cookie` header **without a `Domain` attribute**, the browser stores the cookie with the host-only flag. The cookie is sent only to that host; it is not automatically sent to subdomains.

For example, the server at `app.example.com` sends:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Because the header has no `Domain`, this cookie is host-only for `app.example.com`. It is sent to `app.example.com` when other conditions match, but not sent to `api.example.com`, `admin.example.com`, or `evil.example.com`.

This is an important choice when protecting login sessions. Many organizations operate multiple applications on different subdomains; not all applications share the same trust level. If application A's session cookie is broadened with `Domain=example.com`, the browser can send that cookie to many subdomains. Omitting `Domain` narrows where the cookie is received.

This article belongs to the **Cookie security** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It connects host-only cookies with origin boundaries, cookies, SOP, `SameSite`, CORS, and defenses against CSRF, XSS, and cookie tossing using appropriate attributes and security headers.

After this lesson, you will be able to:

- Distinguish a host-only cookie from a domain cookie.
- Explain precisely why omitting `Domain` creates a host-only cookie and why `Domain=app.example.com` is still a domain cookie.
- Predict which hostnames a cookie will be sent to, including subdomains, ports, and paths.
- Understand the limits of host-only cookies against CSRF from sibling subdomains, cookie tossing, and XSS.
- Use the `__Host-` prefix to strengthen session cookie constraints.
- Design cookie creation, deletion, and migration without leaving unintended duplicate cookies.
- Verify behavior using DevTools and live requests.

## 2. Domain cookies and host-only cookies

### 2.1. No `Domain` means host-only

Suppose a response comes from `https://app.example.com`:

```http
HTTP/1.1 200 OK
Set-Cookie: session_id=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser stores the cookie with hostname `app.example.com` and the host-only flag. On requests to `app.example.com`, the cookie may be sent if `Path`, `Secure`, expiration, `SameSite`, and other policies all permit it.

On requests to `api.example.com` or `admin.example.com`, the host-only cookie for `app.example.com` is not sent.

**Rule to remember:** to create a host-only cookie, **omit the `Domain` attribute completely**. Do not set `Domain` to the current hostname.

### 2.2. Having `Domain` means domain cookie

If the server sends:

```http
Set-Cookie: session_id=abc123; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

the browser stores a domain cookie for `example.com`. The cookie may be sent to `example.com` and matching subdomains such as `app.example.com`, `api.example.com`, and `admin.example.com`.

If the response comes from `app.example.com` and sets `Domain=app.example.com`, the cookie is still a **domain cookie**, not a host-only cookie. It can be sent to `app.example.com` and hostnames underneath `app.example.com`, such as `reports.app.example.com`.

| How the cookie is set from `app.example.com` | Cookie type | Hosts receiving the cookie |
|---|---|---|
| No `Domain` | Host-only | Only `app.example.com` |
| `Domain=app.example.com` | Domain cookie | `app.example.com` and matching subdomains |
| `Domain=example.com` | Domain cookie | `example.com` and matching subdomains |
| `Domain=api.example.com` | Invalid from `app.example.com` | Host does not domain-match the origin setting it |

A leading dot like `Domain=.example.com` does not create a special wildcard mode in modern browsers; the leading dot is ignored. `Domain=example.com` and `Domain=.example.com` have the same practical meaning.

### 2.3. Scope diagram

```mermaid
flowchart TB
    R["example.com"]
    R --> A["app.example.com"]
    R --> B["api.example.com"]
    R --> C["admin.example.com"]
    A --> D["reports.app.example.com"]

    H["Host-only cookie of app.example.com"] -. "Sent only to" .-> A
    DMC["Domain cookie Domain=example.com"] -. "Sent to matching hosts" .-> R
    DMC -.-> A
    DMC -.-> B
    DMC -.-> C
    DMC -.-> D
```

The diagram illustrates host-matching rules, assuming `Path`, `Secure`, `SameSite`, expiration, and browser policies allow the request.

### 2.4. The `Domain` attribute must domain-match the origin setting it

A server cannot set a cookie for an arbitrary domain. For example, `app.example.com` can set `Domain=example.com` because `example.com` is a valid parent domain. However, it cannot set `Domain=other.test` or `Domain=api.example.net`.

Browsers also reject `Domain` values pointing to a public suffix like `com` or `co.uk`, because allowing that would let a website set shared cookies for far too many unrelated websites.

Do not rely on application-level string checks to simulate this rule. Browsers apply the domain-match algorithm and public suffix rules; applications should narrow cookie scope by omitting `Domain` unless sharing is required.

## 3. A host-only cookie is not a same-origin cookie

Host-only cookies are often confused with origins. The two concepts are related but distinct.

The **origin** of a typical HTTP(S) URL consists of scheme + host + port. **Cookie host matching** primarily checks the hostname; cookies do not have a `Port` attribute. The `Secure` attribute controls transmission over secure channels, while `SameSite` considers site context.

| URL pair | Same-origin? | Host-only cookie of `app.example.com`? |
|---|---|---|
| `https://app.example.com/account` | Same origin as other paths on that host | May be sent |
| `https://app.example.com:8443` | Different origin due to port | May be sent if other conditions pass |
| `http://app.example.com` | Different origin due to scheme | `Secure` cookies are not sent over plain HTTP |
| `https://api.example.com` | Different origin and different host | Not sent |
| `https://reports.app.example.com` | Different origin and different host | Not sent |
| `https://example.com` | Different origin and different host | Not sent |

### 3.1. Ports do not isolate cookies

Suppose two applications run on the same hostname `localhost` on different ports:

```text
http://localhost:8000
http://localhost:9000
```

The two URLs are different origins because their ports differ. However, cookies are not separated by port. A host-only cookie for `localhost` can be sent to both ports if other conditions match.

This means running an untrusted application on a different port does not create a cookie boundary. If you need to separate sessions between applications, use separate hostnames and configure host-only cookies; even better, separate trust domains architecturally.

### 3.2. Scheme is not an independent cookie key

Cookies do not have a `Scheme` attribute. A cookie set over HTTPS could be sent over HTTP if it lacks `Secure` and other conditions permit. For session cookies, always use HTTPS and `Secure`; HSTS helps reduce the chance of the browser accidentally accessing an HTTP version.

Host-only does not mean the cookie belongs only to HTTPS. Host-only only describes hostname scope. `Secure` is what restricts cookie transmission to secure channels.

### 3.3. `Path` does not create a security boundary either

A host-only cookie can have `Path=/` or `Path=/account`. `Path` restricts which request paths are matched for sending the cookie, but it is not a secure isolation boundary between applications on the same host.

Documents on the same hostname can interact with same-origin resources and state; `Path` does not replace SOP, does not isolate JavaScript, and should not be used to hide secret cookies from another application on the same host.

## 4. Why should host-only cookies be preferred?

### 4.1. Reducing credential exposure scope

Suppose an organization has:

- `app.example.com`: account management application.
- `blog.example.com`: CMS for editors.
- `upload.example.com`: service receiving user files.
- `legacy.example.com`: older application not updated frequently.

If the app's session cookie sets `Domain=example.com`, the browser may send the cookie to all matching hosts in the domain tree. When one subdomain is compromised or weakly configured, the cookie can be included in requests to that host.

If the cookie is host-only for `app.example.com`, the browser does not send that cookie to `blog`, `upload`, or `legacy` merely because they share a parent domain.

This is the principle of **least privilege**: only share credentials with the host that genuinely needs them.

### 4.2. Reducing the impact of a compromised subdomain

A subdomain can be compromised via stale DNS records, decommissioned SaaS services, misconfigured storage buckets, staging applications, or a CMS containing untrusted content. When a subdomain is controlled by an attacker, they can:

- Issue broad-domain cookies if the browser accepts `Domain=example.com`.
- Send same-site requests to the main application.
- Trigger navigations or forms targeting the application host.
- Attempt to set a same-named cookie to confuse server-side parsers.

Host-only cookies prevent the app's session cookie from being sent to that subdomain. However, they **do not block all requests from a subdomain to the main application**; CSRF must be handled separately.

### 4.3. Reducing coupling between applications

If `app` and `api` need to share a login, setting a broad `Domain` may look convenient. Yet it also creates coupling:

- Cookies are sent to more servers.
- Applications must agree on how to handle duplicate cookies and sessions.
- Renaming, rotating, or revoking cookies affects multiple systems.
- One weak subdomain can become an entry point into the shared authentication flow.

Consider a central authentication service using redirects/OIDC or token mechanisms with explicit audience/scope. Shared sign-in does not require every application to receive the same broad-domain cookie.

## 5. Host-only cookies and the `__Host-` prefix

A host-only cookie can be reinforced with the **`__Host-`** prefix in browsers that support cookie prefixes.

### 5.1. Requirements for `__Host-`

A cookie whose name begins with exactly `__Host-` must meet these main conditions:

1. Be set from a secure origin.
2. Have the `Secure` attribute.
3. Have `Path=/`.
4. Have no `Domain` attribute.

Example:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

If the server adds `Domain=example.com` or sets `Path=/account`, a prefix-supporting browser will reject the `__Host-session` cookie.

Prefixes let the browser enforce constraints that applications would otherwise have to rely on convention to maintain. In particular, a sibling subdomain cannot set a `__Host-session` cookie using a broad `Domain` to inject that cookie into requests to `app.example.com`.

### 5.2. `__Host-` vs. `__Secure-`

| Prefix | Main requirements | Mandatory host-only? | Mandatory `Path=/`? |
|---|---|---:|---:|
| `__Secure-` | Secure origin and `Secure` attribute | No | No |
| `__Host-` | Secure origin, `Secure`, `Path=/`, no `Domain` | Yes | Yes |

`__Secure-` indicates the cookie was set in a secure context and has `Secure`, yet it can still be a domain cookie. `__Host-` imposes stricter hostname and path constraints.

Prefixes are checked by browsers based on case-sensitive cookie names. Older browsers that do not support prefixes may not enforce the extra conditions; you must still send the proper attributes in `Set-Cookie` and test target browsers.

### 5.3. `__Host-` does not replace other attributes

The `__Host-` prefix does not automatically enable `HttpOnly`, `SameSite`, or expiration. A `__Host-session` cookie still needs to be configured properly:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

- `Secure`: restricts sending over plain HTTP.
- `HttpOnly`: prevents JavaScript from reading the cookie directly.
- `SameSite=Lax`: reduces certain cookie-bearing cross-site requests.
- `Max-Age`: limits lifetime on the browser side.
- `Path=/` and no `Domain`: constraints of the `__Host-` prefix.

The server still needs idle timeout, absolute timeout, session ID rotation, session revocation, and per-request authorization checks.

## 6. Host-only cookies and cookie tossing

**Cookie tossing** is a class of techniques in which a host attempts to set a cookie with a broader domain scope to cause conflicts or ambiguity with cookies used by the main application. It commonly arises when multiple subdomains have different trust levels.

### 6.1. Same-name cookie example

Suppose the application at `app.example.com` sets a host-only cookie:

```http
Set-Cookie: session=APP_SESSION; Path=/; Secure; HttpOnly; SameSite=Lax
```

A controlled subdomain at `evil.example.com` can attempt to set a domain cookie:

```http
Set-Cookie: session=ATTACKER_VALUE; Domain=example.com; Path=/; Secure
```

Subsequent requests to `app.example.com` may contain both same-named cookies because one cookie is scoped to `app.example.com` and the other has scope `example.com`. The `Cookie` header does not transmit `Domain` metadata or the host-only flag, so the server typically sees only name/value pairs.

Example:

```http
Cookie: session=APP_SESSION; session=ATTACKER_VALUE
```

Cookie ordering in the header follows browser sending rules (where longer `Path` values take precedence in relevant cases), yet you should never rely on that order to choose the authentication cookie. Frameworks or middleware may pick the first value, the last value, or handle them differently.

**Host-only cookies prevent the app's session cookie from being sent to `evil.example.com`, but by themselves do not stop a sibling subdomain from tossing a broad-domain cookie with the same name to the app.** That is a major reason to consider the `__Host-` prefix and handle duplicate cookies properly.

### 6.2. Why does `__Host-` help defend against cookie tossing?

If the authentication cookie is named `__Host-session`, a sibling subdomain cannot set a same-named cookie with `Domain=example.com` in prefix-supporting browsers: including `Domain` violates the `__Host-` condition.

The sibling also cannot set a host-only cookie for `app.example.com`, because a host-only cookie belongs only to the hostname issuing the response (`evil.example.com`).

Thus, `__Host-` significantly reduces the ability of a sibling subdomain to create a conflicting same-named cookie. This is a browser-side protection layer; the server still must handle duplicate cookies safely and never trust invalid cookie data.

### 6.3. The server cannot infer host-only from the `Cookie` header

When receiving a request, the server usually receives only:

```http
Cookie: __Host-session=RANDOM_SESSION_ID
```

This header does not indicate whether the cookie is host-only or a domain cookie, which `Path` applied, or what `SameSite` value the cookie has. The server must not try to determine those attributes by parsing the `Cookie` request header.

Configure attributes where `Set-Cookie` is issued, use the appropriate prefix, and manage sessions on the server. If multiple cookies with the same name arrive, define a clear handling policy; for authentication cookies, reject ambiguous requests rather than silently picking one value.

## 7. Host-only cookies do not by themselves prevent CSRF

Host-only restricts the **destination host receiving the cookie**, not the **source host initiating the request**.

For example, `app.example.com` sets a host-only session cookie. A malicious page at `evil.example.net` does not receive that cookie for requests sent to `evil.example.net` itself. However, the malicious page can still create a form or navigation targeting `app.example.com`. If the browser treats that request as allowed by `SameSite` and cookie policies, the host-only cookie can be sent to `app.example.com`.

Additionally, `evil.example.com` is a same-site sibling of `app.example.com` under schemeful same-site when both use HTTPS under the same registrable domain. A request from a sibling can be same-site even though it is cross-origin. The host-only cookie of `app.example.com` can still be sent **to `app.example.com`** when the sibling makes a request to that destination and other conditions allow it.

### 7.1. Defense-in-depth layers for CSRF

- **CSRF token:** an unpredictable token bound to the session/context and verified server-side.
- **SameSite:** choose `Strict`/`Lax`/`None` based on business flows, but never treat it as the sole defense.
- **Origin/Referer:** validate the source on state-changing requests against an exact allowlist; handle missing headers explicitly.
- **Fetch Metadata:** consider `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` to block unwanted requests.
- **Method semantics:** do not mutate state over GET; validate method, content type, and business authorization.
- **Re-authentication/confirmation:** for high-risk actions, require appropriate confirmation.

### 7.2. CORS does not replace CSRF protection

CORS primarily governs whether JavaScript from another origin can read the response. Certain forms and simple requests can still be sent cross-origin even when the source script cannot read the response.

If an application relies solely on the absence of `Access-Control-Allow-Origin` to assume CSRF is impossible, it may still be vulnerable. The server must validate tokens and authorization on state-changing operations.

## 8. Host-only cookies and XSS

Host-only cookies do not protect an application from malicious scripts running within the very hostname protected by the cookie.

If XSS occurs on `app.example.com`:

- The malicious script runs under the `app.example.com` origin.
- If the cookie has `HttpOnly`, the script cannot read the cookie value directly.
- The browser can still automatically send the host-only cookie in requests to `app.example.com`.
- The script can manipulate the DOM, call APIs, and perform actions the current user is authorized to perform.

XSS defenses require context-aware output encoding, sanitization when HTML is allowed, avoiding dangerous DOM injection sinks, an appropriate CSP, and Trusted Types when supported. Host-only and `HttpOnly` are impact-reduction layers, not replacements for XSS prevention.

## 9. Creating, deleting, and migrating host-only cookies

### 9.1. Creating a host-only cookie from the server

Node/Express example:

```js
app.post("/login", async (req, res) => {
  const user = await authenticate(req.body);
  if (!user) return res.status(401).end();

  const sessionId = await createServerSession(user.id);

  res.cookie("__Host-session", sessionId, {
    path: "/",
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    // Do not declare domain.
    maxAge: 30 * 60 * 1000,
  });

  res.set("Cache-Control", "no-store");
  return res.status(204).end();
});
```

The cookie name starts with `__Host-`, has no `domain`, `path` is `/`, and `secure` is `true`. Verify that the framework actually emits the right `Set-Cookie` header; do not rely solely on reading the configuration object.

Note that `maxAge` units differ across frameworks. The example above assumes Express's `res.cookie` API expects `maxAge` in milliseconds. Other framework APIs may use seconds or a different format.

### 9.2. Creating cookies from JavaScript

JavaScript can set non-`HttpOnly` cookies using `document.cookie`:

```js
document.cookie = "theme=dark; Path=/; SameSite=Lax; Max-Age=2592000";
```

If `Domain` is not declared, the cookie is created for the current host. JavaScript cannot set the `HttpOnly` attribute; session cookies should be issued by the server so `HttpOnly` can be enabled and all attributes controlled completely.

Do not store a session bearer token in a JavaScript-readable cookie just because it is host-only. Host-only restricts the hostname; it does not stop XSS on the same host from reading non-`HttpOnly` cookies.

### 9.3. Deleting a host-only cookie

To delete a host-only cookie, the server must issue a cookie with the matching name and `Path`, without adding `Domain`:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Deletion must match the name, host, and `Path` of the cookie being deleted. If the original cookie was a `Domain` cookie, it must be deleted using the corresponding `Domain` scope. If there are same-named cookies across multiple `Path` or `Domain` values, multiple separate deletion headers may be required.

### 9.4. Migrating from a `Domain` cookie to a host-only cookie

Suppose the legacy system previously issued:

```http
Set-Cookie: session=OLD_VALUE; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

The new system wants to use host-only:

```http
Set-Cookie: session=NEW_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Do not assume the second header automatically replaces every old domain cookie. Both cookies can coexist because their storage scopes differ. When requests are sent to the server, two same-named cookies can cause ambiguity.

A migration process should:

1. Choose a new cookie name if possible, such as `__Host-session`.
2. Issue the new host-only cookie with a fresh session ID and revoke the old server-side session.
3. Send a deletion header for the old domain cookie using the exact old `Domain` and `Path`.
4. Handle the transition period, requests carrying both old and new cookies, and rollback.
5. After the migration window, reject or completely drop the old cookie per server policy.

If you change the cookie name, you do not have to rely on a parser to guess which value is the new cookie. A new name cleanly separates the migration flow.

## 10. Verifying host-only cookies in DevTools

### Exercise A — Observing a cookie without `Domain`

1. Use a test server running on a hostname you control, such as `app.example.test`.
2. From a response on `app.example.test`, set a cookie with `Path=/` and omit `Domain`.
3. Open DevTools → Application/Storage → Cookies.
4. Observe the Domain/Host shown for the cookie; some DevTools include a column or indicator distinguishing host-only cookies.
5. Send a request to `app.example.test` and inspect Request Headers → Cookie.
6. Send a request to another sibling, such as `api.example.test`, and confirm the host-only cookie does not appear on that request.

DevTools may display the Domain column in ways that do not clearly highlight the host-only flag in every version. Inspect the cookie details or `hostOnly` metadata in supported tools, and cross-check with actual requests.

### Exercise B — Comparing with a `Domain` cookie

On `app.example.test`, issue two differently named cookies:

```http
Set-Cookie: host_only_demo=host; Path=/; Secure; SameSite=Lax
Set-Cookie: domain_demo=domain; Domain=example.test; Path=/; Secure; SameSite=Lax
```

Visit `app.example.test` and `api.example.test`. Expected behavior:

- `host_only_demo` is sent only to `app.example.test`.
- `domain_demo` can be sent to both `app.example.test` and `api.example.test`.

Condition: both hostnames must be configured to point to the test environment, and the domain suffix must be valid under the browser's public suffix policy. Do not use `Domain=example.test` if you do not control that domain in a real environment.

### Exercise C — Verifying that ports do not isolate cookies

1. Run two HTTP servers on `localhost` on ports `8000` and `9000`.
2. Have the server on port `8000` set a cookie without `Domain`.
3. Visit an endpoint on port `9000` on the same `localhost` hostname.
4. Open Network and observe that the request can carry the newly created cookie.

Two different ports are two different origins, yet cookies have no port attribute. This experiment illustrates why ports are not a cookie isolation boundary.

### Exercise D — Testing the `__Host-` prefix

Test the following response from a test HTTPS hostname:

```http
Set-Cookie: __Host-demo=ok; Path=/; Secure; HttpOnly; SameSite=Lax
```

Then test the invalid variants one by one:

```http
Set-Cookie: __Host-bad1=one; Domain=example.test; Path=/; Secure
Set-Cookie: __Host-bad2=two; Path=/account; Secure
Set-Cookie: __Host-bad3=three; Path=/; HttpOnly
```

A prefix-supporting browser will reject the variants missing required conditions: `bad1` has `Domain`, `bad2` does not have `Path=/`, and `bad3` lacks `Secure`. Check Console/Issues and Storage to confirm. Results may differ on older browsers that do not enforce prefixes.

### Exercise E — Observing same-name cookies

In a test domain environment you control:

1. `app.example.test` sets a host-only `session` cookie with `Path=/`.
2. `evil.example.test` attempts to set a `session` cookie with `Domain=example.test` and `Path=/`.
3. Trigger a request from the browser to `app.example.test`.
4. Observe that the `Cookie` header may contain two pairs with the same name.
5. Repeat with the name `__Host-session`; try setting `Domain` from `evil.example.test` and observe the browser rejecting the invalid prefixed cookie.

Only perform this in a test environment. Never attempt to set or overwrite session cookies of websites you do not own.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `Domain=example.com` for every cookie | Cookies are sent to more subdomains than necessary | Omit `Domain` to create host-only cookies |
| Thinking `Domain=app.example.com` is host-only | Cookie is still a domain cookie and can apply down to subdomains | Do not declare `Domain` |
| Running an untrusted app on another port of the same host | Cookies can still be sent to that port | Separate hostnames/trust boundaries |
| Using `Path` to protect cookies from another app on the same host | `Path` is not a security boundary | Use separate hosts and origin policies |
| Relying only on host-only to prevent CSRF | Siblings can still initiate requests to the target host | CSRF tokens, `SameSite`, `Origin`, and Fetch Metadata |
| Ignoring duplicate cookie names | Frameworks may pick an unintended value | Use `__Host-` names and reject ambiguous requests |
| Deleting a cookie without matching `Domain`/`Path` | The old cookie persists | Delete with the exact scope or migrate using a new name |
| Switching to host-only with the same name without cleaning up old cookies | Both the domain cookie and host-only cookie may be sent | Revoke old cookies and consider a new name |
| Thinking `HttpOnly` makes XSS harmless | XSS can still call APIs using automatically sent cookies | Defend against XSS and restrict session privileges |
| Using a broad `Domain` for shared sign-in | Increases coupling and credential exposure scope | Use SSO/OIDC or tokens with explicit scope/audience |

## 12. Host-only cookie configuration checklist

Before issuing a session cookie, verify:

1. **Host that needs the cookie:** identify the exact hostname of the application receiving the credential.
2. **Domain:** if subdomain sharing is unnecessary, omit the `Domain` attribute completely.
3. **Prefix:** for session cookies, consider `__Host-session` to enforce `Secure`, `Path=/`, and no `Domain` in supporting browsers.
4. **Transport:** use HTTPS and `Secure`; deploy HSTS appropriately.
5. **Script access:** enable `HttpOnly` for session credentials.
6. **Cross-site context:** choose `SameSite` per business requirements; do not treat `SameSite` or host-only as complete CSRF protection.
7. **Path:** use `Path=/` for session cookies with `__Host-`; do not rely on `Path` to isolate applications.
8. **Port:** do not treat different ports as separate cookie stores.
9. **Sibling subdomains:** assess CMS, upload, preview, tenant, DNS, and SaaS services on subdomains.
10. **Cookie collision:** use unambiguous names; handle duplicate cookies; consider `__Host-`.
11. **Lifecycle:** enforce expiration, rotation, logout, and server-side revocation.
12. **Migration:** delete legacy `Domain` cookies using their exact scope and manage the window of duplicate cookies.
13. **Verification:** inspect `Set-Cookie`, Storage, Request Cookies, and browser blocked reasons in DevTools.
14. **Server-side:** never trust a cookie just because the browser sent it; verify sessions, authorization, and CSRF checks on every action.

## 13. Review questions

1. How is a host-only cookie created?
2. Why does `Domain=app.example.com` not create a host-only cookie?
3. Is a host-only cookie of `app.example.com` sent to `api.example.com`? Why or why not?
4. Can two applications at `localhost:8000` and `localhost:9000` share cookie reception?
5. Which attribute prevents a cookie from being sent over unencrypted HTTP?
6. What conditions does the `__Host-` prefix require?
7. Why do host-only cookies not automatically prevent CSRF from a sibling subdomain?
8. What situation can cookie tossing cause when two same-named cookies are sent in one request?
9. Why can the server not tell whether a cookie is host-only solely from the `Cookie` header?
10. When migrating from a `Domain` cookie to a host-only cookie, why must you delete the old cookie with its exact scope?
11. Does `HttpOnly` prevent XSS from sending requests under the user's session?
12. Which security question separates `SameSite` from host-only?

**Guided answers:** (1) Issue `Set-Cookie` without `Domain`. (2) Having `Domain` creates a domain cookie, even if its value matches the current hostname. (3) No, host-only matches only `app.example.com`. (4) Yes; cookies are not separated by port. (5) `Secure`. (6) Secure origin, `Secure`, `Path=/`, no `Domain`. (7) The target host is still `app.example.com`, so the host-only cookie can be sent; `SameSite` may treat a sibling as same-site. (8) The server may receive two same-named pairs and parsers may pick different values; use `__Host-` and handle duplicates. (9) The `Cookie` header contains only name/value pairs, not metadata. (10) The old cookie resides in a different storage scope and can continue to be sent. (11) No; the script cannot read the cookie directly, but the browser still attaches it automatically in requests. (12) Host-only restricts which hostname receives the cookie; `SameSite` restricts the site context in which the cookie is sent.

## 14. References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): Cookie model, `Domain`, `Path`, and HTTP cookie handling.
- [RFC 6265bis — HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): Modern cookie updates; check document status and version when referencing.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and cookie prefixes.
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies): Cookie overview and storage scope.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): Session ID management and session protection.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF prevention with tokens, `SameSite`, and origin checks.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS defense and limits of `HttpOnly`.
- [WHATWG HTML — Cookies](https://html.spec.whatwg.org/multipage/dom.html#cookies): Cookie interface on the web platform.

**Connection to the web security model:** Host-only cookies narrow credential delivery to the exact hostname, helping reduce session sharing across subdomains with differing trust levels. They do not replace SOP's origin boundary, do not separate by port, do not by themselves block CSRF from same-site siblings, and do not prevent XSS on the host itself. A solid configuration combines host-only, the `__Host-` prefix, `Secure`, `HttpOnly`, `SameSite`, CSRF tokens, and server-side session management.
