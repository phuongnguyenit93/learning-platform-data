# Open Redirects and Safe Link Generation

Open redirect occurs when an application redirects the browser to a user-controlled URL without verifying the destination. Attackers can use a trusted domain to craft a link that looks legitimate, then send victims to a phishing or malicious page. This vulnerability commonly appears in `next`, `returnUrl`, `redirect`, `continue` parameters, login callbacks, or link-shortening endpoints.

Safe link generation also requires controlling untrusted data. Applications must build URLs structurally, validate schemes and origins according to purpose, encode each path/query component, and output the URL into the proper HTML context. A syntactically valid URL does not mean the destination is permitted; HTML escaping also does not replace URL validation.

## 1. How Do Open Redirects Form?

A redirect endpoint typically receives a destination from a request and returns a `3xx` response with a `Location` header. If the application places the raw client-supplied value into `Location`, users can request redirects outside the application's domain.

Risky design example:

~~~js
app.get('/login/complete', (req, res) => {
  res.redirect(req.query.next);
});
~~~

A user may receive a link starting with the application's legitimate domain that contains a parameter navigating to another website. The victim sees the familiar domain in the status bar or message, clicks it, and gets sent to an unintended destination.

Open redirects can enable:

- Phishing: disguising a malicious destination behind a domain users trust.
- Abusing login flows: sending users or callback data to an unauthorized page.
- Leaking codes or tokens: when authentication flows pass sensitive information via URLs and allow redirects to the wrong destination.
- Bypassing weak allowlists: leveraging a trusted domain as an intermediary step to another domain.
- Brand abuse and reducing the detectability of malicious links in email, chat, or documents.

An open redirect does not automatically equate to account takeover. The impact depends on what data is passed in the flow, how authentication works, and whether the application puts tokens or sensitive information into URLs. Even so, it is a dangerous trust point and must be controlled.

## 2. Best Design: Select Routes Using an Identifier

If a feature only needs to send users to a known set of pages, do not accept arbitrary URLs. Accept a route key or destination code and map it to a fixed path managed by the application.

~~~js
const destinations = new Map([
  ['dashboard', '/dashboard'],
  ['orders', '/account/orders'],
  ['help', '/help'],
]);

app.get('/continue', (req, res) => {
  const key = req.query.to;
  const path = typeof key === 'string' ? destinations.get(key) : undefined;

  if (!path) {
    return res.status(400).send('Invalid destination');
  }

  return res.redirect(303, path);
});
~~~

The client only picks one option from a list; the server retains authority over the actual destination. Use a `Map` or a controlled-structure object to avoid accidentally matching inherited properties during key lookup. Do not allow the key to become part of an arbitrary path without dedicated rules.

For login, checkout, or form-completion flows, a route key is usually simpler and safer than a `returnUrl` parameter. If navigation state must be preserved, store the route key in a server-side session and send only a random, short-lived reference code to the client.

## 3. Allow Only Internal Paths When External URLs Are Unneeded

Some applications need to return to a previous page or open an internal path supplied via query. In this case, the policy should allow only same-origin relative paths.

Useful rules:

- Accept only paths starting with a single `/`.
- Reject absolute URLs, protocol-relative URLs starting with `//`, backslashes, and control characters.
- Parse using the URL API with a fixed base origin configured by the application.
- After parsing, verify that `origin` still equals the application's origin.
- Do not use unverified `Host`, `X-Forwarded-Host`, or `Referer` as the base URL.
- If the application has a router and a finite list of routes, prefer a route allowlist rather than permitting every path.

Node.js example:

~~~js
const APP_ORIGIN = 'https://app.example.com';

function safeLocalRedirect(raw) {
  if (typeof raw !== 'string' || raw.length === 0) {
    throw new Error('Missing redirect path');
  }

  if (!raw.startsWith('/') || raw.startsWith('//') || raw.includes('\\')) {
    throw new Error('Only root-relative paths are allowed');
  }

  if (/[\u0000-\u001F\u007F]/.test(raw)) {
    throw new Error('Control characters are not allowed');
  }

  const base = new URL(APP_ORIGIN);
  const target = new URL(raw, base);

  if (target.origin !== base.origin || target.username || target.password) {
    throw new Error('Redirect must stay on this origin');
  }

  return target.pathname + target.search + target.hash;
}

app.get('/return', (req, res) => {
  try {
    return res.redirect(303, safeLocalRedirect(req.query.next));
  } catch {
    return res.redirect(303, '/');
  }
});
~~~

This is an illustrative example; adapt it to your actual router and proxy. For applications with multiple valid hostnames, use origins retrieved from trusted configuration per deployment. Do not construct the base URL from request headers unless reverse proxies have an exact trusted-proxy configuration and the application controls hosts.

Checking `origin` after parsing is important because URL parsers handle multiple representation forms. Checking only that the string starts with `/` without rejecting `//` can allow protocol-relative URLs leading to external hosts. Backslashes must also be considered because some parsers treat them as delimiters for HTTP(S) URLs.

## 4. Redirecting to External Websites: Exact Origin Allowlist

If a feature must send users to partner websites, define a list of permitted origins. An origin encompasses scheme, hostname, and effective port. Compare origins after parsing, not by substring or prefix matching.

Example:

~~~js
const allowedOrigins = new Set([
  'https://docs.example.com',
  'https://support.example.com',
]);

function parseAllowedExternalUrl(raw) {
  let target;
  try {
    target = new URL(raw);
  } catch {
    throw new Error('Invalid absolute URL');
  }

  if (target.protocol !== 'https:') {
    throw new Error('Only HTTPS destinations are allowed');
  }

  if (target.username !== '' || target.password !== '') {
    throw new Error('URL userinfo is not allowed');
  }

  if (!allowedOrigins.has(target.origin)) {
    throw new Error('Destination origin is not allowed');
  }

  return target;
}
~~~

An exact origin allowlist avoids mistakes such as:

- `https://docs.example.com.attacker.invalid` being accepted because only a prefix was checked.
- `https://docs.example.com@attacker.invalid` being misinterpreted due to userinfo.
- `https://docs.example.com:8443` being accepted despite a different port from the approved origin.
- `http://docs.example.com` being accepted even though the scheme is not HTTPS.

If multiple ports must be supported, configure specific origins or map ports per hostname. Only allow wildcard subdomains after evaluating ownership control over every subdomain; a subdomain managed by users or another tenant can weaken the allowlist.

## 5. Canonicalization Before Comparison

URLs can have multiple representations. Use a standard URL parser to parse and normalize scheme, hostname, default port, IDNA/Punycode, and URL components before applying policy.

Key points to note:

- Schemes and hostnames are case-insensitive in URL syntax; compare the properties returned by the parser.
- Unicode hostnames can be converted to ASCII per IDNA; the allowlist must follow the same rules.
- Default ports may be stripped by the parser from `url.port`; `url.origin` helps compare scheme, host, and effective port.
- Reject userinfo if embedded authentication is not required.
- Do not decode URLs multiple times or manually replace `+`, `%2F`, or backslashes with regex.
- For path/query, preserve application semantics; encode each component individually when creating a new URL.

Canonicalization only unifies interpretation. A validly parsed URL can still point to a disallowed origin. Validation and authorization must still run after this step.

## 6. Building Safe URLs with Structural APIs

When generating links, avoid arbitrary string concatenation. Use `URL` and `URLSearchParams` to separate base, path, and query parameters:

~~~js
const target = new URL('/search', 'https://app.example.com');
target.searchParams.set('q', userSearchText);
target.searchParams.set('page', String(pageNumber));

const href = target.href;
~~~

`URLSearchParams` encodes query values under form URL-encoded rules. Data containing `&`, `=`, `#`, or spaces cannot accidentally inject extra query parameters or fragments.

If a value is placed into a path segment, encode that segment individually:

~~~js
function itemUrl(itemId) {
  if (typeof itemId !== 'string' || itemId.length === 0) {
    throw new Error('Invalid item id');
  }

  const url = new URL('/items/', 'https://app.example.com');
  url.pathname = `/items/${encodeURIComponent(itemId)}`;
  return url;
}
~~~

In production systems, validate IDs against the business schema, such as UUIDs or an allowed character set. Encoding protects URL component delimiters; it does not verify that the ID exists or that the caller has access permissions.

Do not use `encodeURI` for a single query value or path segment. Do not use `encodeURIComponent` for an entire URL because it encodes structural delimiters. After constructing the URL, still check the origin if the URL may be used as a navigation destination.

## 7. Link Generation in HTML

URL validation and HTML output encoding are two separate steps. A permitted URL must still be placed into HTML in the right context; conversely, HTML attribute escaping does not stop a URL from using a disallowed scheme.

On the client, create anchors using DOM APIs:

~~~js
const link = document.createElement('a');
link.textContent = 'Open documentation';
link.href = parseAllowedExternalUrl(configuredDocsUrl).href;
link.target = '_blank';
link.rel = 'noopener noreferrer';
container.append(link);
~~~

When opening a new tab with `target="_blank"`, set `rel="noopener noreferrer"` per policy so the destination page cannot control the opening window via `window.opener`; `noreferrer` also restricts sending the referrer. If referrer is needed for analytics, evaluate `noopener` and `Referrer-Policy` separately.

In server-side templates, enable auto-escaping for HTML attributes and place `href` inside quotes. Do not mark URLs as raw HTML. URLs must still be parsed and checked before rendering; template escaping only keeps the value inside attribute boundaries.

Do not construct tags by concatenating HTML strings:

~~~js
// Avoid this with dynamic data.
const html = `<a href="${userUrl}">${userLabel}</a>`;
container.innerHTML = html;
~~~

Use DOM APIs or template auto-escaping. For labels, render via text nodes; for `href`, apply URL policy before assigning.

## 8. Do Not Trust Referer, Host, or Proxy URLs by Default

Some applications obtain return URLs from `Referer`, `Host`, or `X-Forwarded-Host`. These headers can be missing, spoofed, or forwarded by misconfigured proxies.

Principles:

- Use a fixed base origin from deployment configuration when building absolute URLs.
- If forwarded headers must be accepted, trust headers only from proxies explicitly declared in the trusted proxy configuration.
- Do not use `Referer` as the default redirect target; the header can be stripped, altered, or contain external URLs.
- Do not concatenate `Host` into password reset, email verification, or callback URLs unless the host is validated against a valid domain list.
- For links in emails, use the canonical public origin from configuration, not the host of the current request.

Especially for password reset, invitation, or email verification links, constructing links from an untrusted `Host` header can cause legitimate emails to contain an attacker-controlled hostname. Tokens could be sent to an external domain if the user clicks the link.

## 9. OAuth and Callback URLs

OAuth/OIDC flows typically use `redirect_uri` to return the browser to the application after authentication. Do not let clients or users register an arbitrary URI on every login attempt.

Required controls:

- Pre-register exact redirect URIs for each client and environment.
- Compare URIs according to protocol and provider rules; do not use broad wildcards or prefix matching.
- Enforce the HTTPS scheme in production; allow loopback exceptions only under rules specific to native app development when permitted by the standard.
- Attach `state` to bind callbacks to the initiating session and mitigate CSRF; use PKCE for authorization code flows as required by the protocol.
- Do not put access tokens or secrets in the query string of redirect URLs.
- Validate redirect URIs on both the authorization server and client; do not rely on the client self-checking after receiving the callback.

`state` and PKCE protect other aspects of the OAuth flow; they do not replace the redirect URI allowlist and do not by themselves fix open redirects in application endpoints.

## 10. If a Link Forwarding Service Is Needed

Some products include an interstitial warning page before leaving the site or a link-shortening service. This is an intentional feature but requires dedicated design:

- Store destinations only after parsing, checking the scheme, and applying domain policy.
- Clearly display the parsed destination hostname to the user; do not display only the shortened URL.
- Do not automatically redirect to every URL merely because the user clicked a generic button.
- Do not allow URLs containing credentials; strip or redact queries that may contain tokens in logs and warning pages.
- For user-created links, consider restricting schemes to HTTPS and applying anti-malware/phishing checks per product requirements.
- Use random, hard-to-guess, revocable link codes; avoid sequential IDs that leak administrative data.

A warning page is not a substitute for an allowlist in sensitive flows such as OAuth callbacks, password resets, or internal navigation.

## 11. Common Design Mistakes

| Mistake | Risk | Proper handling |
|---|---|---|
| `res.redirect(req.query.next)` | Users control external destinations | Map route keys or validate local paths/origins |
| Checking `startsWith('https://trusted')` | Spoofed hosts or userinfo can bypass | Parse URL and compare exact origin |
| Accepting URLs starting with `/` without checking `//` | Protocol-relative URLs can point to external hosts | Reject `//`, backslashes, and verify origin after parsing |
| Using `Referer` as return URL | Header missing or untrusted | Use route keys or server-side session state |
| Using Host header to build email links | Host header injection creates spoofed links | Use public origin from trusted configuration |
| HTML-escaping URLs and assuming URLs are safe | Disallowed schemes or origins may still exist | URL validation first, HTML attribute escaping on output |
| Concatenating strings to build queries | `&`, `=`, `#` can alter structure | `URL` and `URLSearchParams` |
| Using uncontrolled wildcard subdomains | Tenant or hijacked subdomains may be accepted | Allowlist specific origins or manage ownership strictly |
| Relying only on `state` or PKCE for OAuth | Does not verify callback destination | Register and match exact redirect URIs |

## 12. Testing Open Redirects and Link Generation

Testing should cover both accepted values and values that must be rejected. Do not check only the status code; verify the `Location` header, the final parsed URL, and browser behavior.

Cases to include:

- Valid internal paths such as `/dashboard` and `/account/orders`.
- Off-origin absolute URLs, protocol-relative `//attacker.invalid/path`, and URLs with disallowed schemes.
- URLs with userinfo such as `https://trusted.example@attacker.invalid/`.
- Spoofed hosts such as `trusted.example.invalid`, `trusted.invalid.attacker.invalid`, and hostnames with trailing dots.
- Ports outside the allowlist, HTTP scheme instead of HTTPS, and explicitly specified default ports.
- Backslashes, percent encoding, `.`/`..` dots, repeated query keys, and control characters.
- Relative URLs when base origins change across local, staging, and production.
- Tampered Host headers or forwarded headers when generating email/password-reset links.
- OAuth callbacks with unregistered redirect URIs, wildcards, and wrong schemes.
- Links opening in new tabs must include `rel` per policy and labels must render properly as text.

For each case, confirm the server does not return an off-allowlist `Location`, does not reflect input into raw HTML, does not leak tokens in queries/logs, and does not redirect across multiple hops to escape policy.

## 13. Implementation Checklist

- [ ] Prefer route keys or destination codes mapped to fixed server-controlled routes.
- [ ] If accepting local paths, accept only same-origin relative forms; reject absolute URLs, `//`, backslashes, and control characters.
- [ ] Parse URLs with standard APIs; do not use regex, prefixes, or substrings to determine hosts.
- [ ] For external redirects, allowlist exact origins including scheme, hostname, and port.
- [ ] Canonicalize hostname/port under the same rules as the parser and consumer.
- [ ] Reject userinfo and unnecessary schemes.
- [ ] Do not derive base origin from unverified Host, Referer, or forwarded headers.
- [ ] Use `URL`/`URLSearchParams` and encode path segments individually when building links.
- [ ] Validate URLs before assigning `href`; use text nodes for link labels and auto-escaping for HTML attributes.
- [ ] Set `rel="noopener noreferrer"` when opening new tabs per policy.
- [ ] Use exact registered redirect URIs in OAuth/OIDC; combine `state` and PKCE per protocol.
- [ ] Test bypasses via userinfo, lookalike subdomains, protocol-relative URLs, ports, encoding, backslashes, and spoofed headers.
- [ ] Log allow/deny decisions and route keys; do not log credentials or tokens in URLs.

Safe link generation begins with keeping the application in control of URL structure and destinations. For internal navigation, prefer route keys or verified same-origin local paths; for external websites, use an exact origin allowlist. Then build URLs with structural APIs and output them using safe DOM/templates. This keeps URL data separate from syntax and prevents a convenience parameter from becoming an unintended redirect path.
