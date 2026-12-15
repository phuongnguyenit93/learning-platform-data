# Origin validation in account recovery flows

## 1. Why does the recovery API need to know where a request originated?

A recovery page may use a cookie to maintain a restricted session after the user proves access to email or completes a verification step. When the browser sends cookies automatically, another website might try to cause the browser to send a request to the recovery service.

Illustrative example:

```http
POST /recovery/change-password HTTP/1.1
Host: accounts.example.test
Origin: https://untrusted.example.test
Cookie: __Host-Recovery=DEMO_SESSION_NOT_VALID
Content-Type: application/x-www-form-urlencoded

newPassword=DEMO_PASSWORD_NOT_REAL
```

A valid cookie, if present, only indicates the request carries a session. It does not prove the request originated from an interface trusted by the service.

**Origin validation** is server-side verification of the source that triggered the request. In a same-origin design, the source must match the service's public origin. If the frontend and API are cross-origin, the source must belong to the set of origins explicitly permitted for that endpoint.

This is one layer of CSRF defense. It does not replace user authentication, recovery token validation, session scoping, additional evidence requirements, or atomicity when consuming tokens.

## 2. Origin is scheme, host, and port

For standard HTTP(S) URLs, an origin is defined by the tuple:

```text
(scheme, host, effective port)
```

Path, query, and fragment do not belong to the origin. Comparison and normalization rules must be executed consistently using an appropriate URL/origin handling component, including default ports. [Source: RFC 6454, sections 4–6](https://www.rfc-editor.org/rfc/rfc6454.html#section-4).

Suppose the allowed origin is `https://accounts.example.test`:

| Source value | Outcome under illustrative policy | Reason |
| --- | --- | --- |
| `https://accounts.example.test` | Source accepted | Matches configured tuple |
| `https://accounts.example.test:443` | Same origin after valid normalization | Default HTTPS port |
| `http://accounts.example.test` | Rejected | Different scheme |
| `https://accounts.example.test:8443` | Rejected | Different port |
| `https://help.example.test` | Rejected if not explicitly permitted | Different host |
| `https://accounts.example.test.untrusted.test` | Rejected | Completely different host |
| `https://untrusted.test@accounts.example.test` | Reject header in this form | Contains userinfo, not an Origin representation the policy accepts |
| `https://accounts.example.test/recovery` | Reject when present in Origin | Origin is not a page URL with a path |
| `null` | Does not establish a trusted source | Not an allowed HTTPS origin |

This table does not ask you to write a custom parser. It highlights the properties that parsing components and policies must preserve. Do not feed arbitrary strings through a URL parser and accept them by default simply because the parser found the desired host; the input must also match the header format supported by the application.

## 3. What the Origin header helps with and what it does not prove

The `Origin` header describes the origin that initiated the request and does not carry a path like `Referer`. Browsers control this header; normal JavaScript cannot set it as an arbitrary custom header. However, its presence and value depend on the request context. [Source: MDN — Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin).

This property is useful in the CSRF threat model: an attacking website cannot simply instruct the browser to replace the initiating origin with the recovery service's origin.

However, a non-browser HTTP client can send on its own:

```http
Origin: https://accounts.example.test
```

Therefore, a matching header does not prove:

- The caller is the account owner.
- The recovery token is unexpired or unused.
- MFA evidence has been verified.
- The request matches the intended transaction purpose.
- The browser is free of XSS on a trusted origin.

An "allowed source" result only lets the request proceed to the remaining checks. It must never directly grant permission to set a password, remove an authentication factor, or create a login session.

## 4. Determining source and target from two separate trust domains

A distinction must be made between:

- **Request source:** taken from `Origin` or, under a defined fallback policy, the origin extracted from `Referer`.
- **Public target and allowed source list:** taken from server configuration or verified mappings.

Example:

```text
publicRecoveryOrigin:
    https://accounts.example.test

allowedBrowserMutationOrigins:
    https://accounts.example.test
```

Do not build the allowlist by copying the very `Origin` header being validated. Do not take a `trustedOrigin` parameter from the body or query string as configuration.

For multi-tenant systems, an incoming host must only be used to look up in a registered and verified tenant/domain mapping. Knowing an arbitrary host or sending a matching `Host` header does not automatically establish a trusted tenant.

OWASP notes that an application behind a reverse proxy may see an internal host instead of the public target. A server-configured public origin helps keep the trust boundary clear. [Source: OWASP CSRF Prevention — Identifying the Target Origin](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html#identifying-the-target-origin).

## 5. Reverse proxies and forwarded headers

A real-world path may look like:

```text
Browser
  -> https://accounts.example.test
  -> CDN or reverse proxy
  -> http://recovery-service:8080
```

If the browser's `Origin` is compared against `http://recovery-service:8080`, legitimate requests are rejected. The fix is to configure the public origin properly, not to disable the check.

When `Forwarded`, `X-Forwarded-Host`, or `X-Forwarded-Proto` must be used, trust them only across a configured proxy boundary:

1. The application accepts connections through identified proxies.
2. The proxy strips or overwrites client-sent forwarded values.
3. Rules for selecting values across multi-hop chains are clearly defined.
4. Direct paths to the backend cannot be used to bypass this boundary.
5. The reconstructed target still belongs to the set of hosts/schemes accepted by the service.

These rules are deployment prerequisites for the example, not authentication proof of the caller. Forwarded headers describe the route to the service; they do not replace `Origin` or `Referer` for identifying the initiating page.

Do not reflect an unvalidated host into reset URLs, redirects, or error messages during origin mismatch handling.

## 6. Missing Origin and Origin: null must be two explicit states

Not every request carries a specific `Origin`. A GET navigation may omit the header; certain contexts produce the value `null`.

`Origin: null` can occur due to opaque origins, sandboxed iframes, or redirect chains and privacy-preserving rules. It neither means "same origin" nor proves a request is malicious. [Source: MDN — Origin, Description](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin#description).

An illustrative policy for browser-initiated state-changing endpoints:

| Input state | Handling |
| --- | --- |
| Specific, valid, and permitted Origin | Proceed; must still validate CSRF token and permissions |
| Specific but unpermitted Origin | Reject; do not use Referer to overturn the outcome |
| Malformed Origin or multiple values outside supported format | Reject |
| Missing Origin but valid Referer present | If policy permits, extract origin and match strictly |
| Both trusted sources absent | Reject or apply an explicitly configured alternative CSRF mechanism |
| Origin is `null` | Do not allowlist `null`; apply the defined unavailable-source policy |

An application may choose to support only a single serialized origin for recovery endpoints and reject duplicate headers or multi-value lists. This is an application input policy; proxy layers and frameworks should not silently pick different values from the same request.

### Referer fallback

When `Origin` is genuinely absent and policy allows `Referer` fallback:

- Parse `Referer` properly as an absolute URL.
- Extract scheme, host, and port for comparison.
- Never check using `contains`, `startsWith`, or domain name alone.
- Do not log the full `Referer` because paths or queries may contain sensitive data.

An unpermitted `Origin` must be rejected immediately. Never write logic along the lines of "Origin failed, but Referer matched, so allow."

## 7. Critical interaction with Referrer-Policy

Recovery pages often seek to reduce URL leakage with `Referrer-Policy: no-referrer`. This policy must be examined together with how forms are submitted, rather than configuring them independently and assuming every valid request still carries a concrete `Origin`.

For certain non-GET/HEAD requests not using CORS mode, including HTML form submissions, `no-referrer` can cause `Origin` to become `null` while `Referer` is omitted. A fetch defaults to CORS mode and handles this differently, even when the target URL is same-origin. [Source: MDN — Referrer-Policy, Effect on the Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy#effect_on_the_origin_header), [WHATWG Fetch — Append a request Origin header](https://fetch.spec.whatwg.org/#append-a-request-origin-header).

Two explicit policy patterns can be designed:

### Pattern A: require an established source

The endpoint only accepts requests with a trusted source from `Origin`, or `Referer` fallback if configured, while also requiring an appropriate CSRF token. If submitting a form in a way that renders both sources unavailable, the client must use a supported submission path or the page design must be adjusted.

Do not relax the entire endpoint when encountering compatibility cases. Nor should recovery tokens be moved into query parameters to dodge checks.

### Pattern B: fallback path via CSRF token

For a specific HTML form endpoint, the service may allow unavailable-source cases if **a sufficiently strong independent CSRF mechanism** succeeds, such as a synchronizer token bound to a server-side pre-session.

In this fallback path:

- Authorization relies on the verified CSRF token, not on the string `null`.
- The anti-CSRF token must be unpredictable, bound to the exact session/context, and never leaked via URLs or logs.
- Specific unpermitted Origins, malformed headers, or conflicting inputs are still rejected.
- Session, recovery purpose, and additional evidence are still checked.
- The exception scope is defined per endpoint; never open a global toggle that "skips all checks when Origin is missing."

`null` can be produced by both legitimate contexts and attacker contexts. The server cannot distinguish them from the header value alone. That is precisely why the fallback path must have its own defense mechanism rather than merely an explanation about browser behavior.

## 8. Pseudocode for a policy requiring a trusted source

The following pseudocode chooses Pattern A above. It does not cover every implementation variant and does not supply a parser on its own:

```text
validateBrowserRecoveryMutation(request, routePolicy):
    require endpoint does not change business state via GET or HEAD
    allowed = routePolicy.allowedCanonicalOrigins

    originValues = read all Origin header values

    if there are multiple values outside supported format:
        reject SOURCE_NOT_ACCEPTED

    if Origin is present:
        if Origin is null:
            reject SOURCE_UNAVAILABLE

        source = parseSupportedSerializedOrigin(Origin)
        if parsing fails or source not in allowed:
            reject SOURCE_NOT_ACCEPTED

    else:
        if Referer fallback is not allowed:
            reject SOURCE_UNAVAILABLE

        source = extractOriginFromValidReferer(request)
        if source cannot be established or source not in allowed:
            reject SOURCE_NOT_ACCEPTED

    verify CSRF token bound to the exact form session
    verify recovery session, purpose, expiration, and evidence
    verify current state conditions
    only then execute business state transition
```

The `parseSupportedSerializedOrigin` component needs an explicit contract: size limits, support for the right schemes, consistent host and port handling, and rejection of userinfo, path, query, fragment, and invalid trailing data. Do not apply an arbitrary decoding chain to "rescue" malformed input.

Do not mark a token as used, increment failed-evidence counters, or remove authentication factors before the request passes the required protective gates. Rejections can be recorded under a dedicated security counter without turning them into an account lockout against the victim.

## 9. Same-origin, same-site, and CORS are distinct concepts

### Same-site is not enough to accept an origin

`https://accounts.example.test` and `https://community.example.test` are two different origins, even if the browser classifies them as same-site. A compromised subdomain or one hosting user-submitted content should not automatically gain permission to trigger recovery actions.

Therefore, do not replace an exact allowlist with a wildcard for all subdomains. `SameSite` cookies and same-site classification do not establish that every application sharing the registrable domain is trustworthy.

`Sec-Fetch-Site` distinguishes values such as `same-origin`, `same-site`, `cross-site`, and `none`. It can assist an early decision layer, but clear policies are needed for clients that omit the header and for permitted cross-origin frontends. [Source: MDN — Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site).

### CORS does not mean the request never reached the server

CORS controls how the browser shares responses with client-side code; some requests require preflight, whereas HTML forms and simple requests can be sent without that step. Therefore, never rely on an attacking page "not being able to read the response" to conclude no action occurred. [Source: MDN — CORS Guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

If the permitted frontend is `https://app.example.test` and the API is `https://accounts.example.test`, configure CORS permissions, credentials, and the source allowlist explicitly for the exact endpoint. Never reflect every `Origin` while enabling credentials at the same time.

An OPTIONS preflight must never execute recovery actions. The actual POST request must still pass its own validations.

## 10. Do not break opening links from email

Users may navigate from webmail, embedded browsers, or other apps to a recovery link. An incoming GET request does not need to prove it originated from a previously loaded recovery page, because the user was never on that page yet.

The design must separate:

1. **Intake and presentation:** GET receives the link, creates restricted temporary state if needed, renders the page, or transitions to a clean URL.
2. **Privilege execution:** POST confirms or applies changes, protected by source policy, CSRF, and transaction authorization.

Do not add every email provider's origin to action allowlists simply to let users open emails. The incoming GET must be safe even if triggered by link scanners or external pages.

Similarly, protocol callbacks through an external verification provider must be designed separately with that protocol's constraints. Do not turn a callback exception into an exemption from source checks for every password-reset or MFA endpoint.

## 11. Native apps and non-browser clients

A mobile application or server-side job may not send an `Origin` header. Do not solve this with a rule like:

```text
if Origin is missing or User-Agent looks like mobile:
    skip check and perform recovery
```

Callers choose their own `User-Agent`. Nor does a missing `Origin` prove a request did not come from a browser.

If an API is provided for non-browser clients, establish a dedicated contract covering authentication, whether credentials are attached automatically, per-transaction authorization, and replay protection. Different endpoints or explicit policies from browser flows may be used, but a cookie-based request must never claim to be native to escape CSRF protection.

Origin validation primarily supports the browser security model. It is not an anti-spoofing mechanism for every HTTP client on the Internet.

## 12. Rejection responses, observability, and remaining limits

When a source is not accepted, return 403 with a generic message and a random support code. Do not return internal origin lists, recovery tokens, email addresses, or deeper account-verification details.

A minimal operational log record might contain:

```json
{
  "event": "recovery_request_rejected",
  "route": "CHANGE_PASSWORD",
  "reason": "SOURCE_NOT_ACCEPTED",
  "sourceClass": "UNTRUSTED",
  "requestId": "DEMO_REQUEST_ID"
}
```

Classification values are server-generated from enums. Never log raw `Referer`, full URLs, or arbitrary headers merely to debug origin mismatches. If specific source observability is needed, apply bounds and proper data minimization policies.

Three final limitations to keep clear:

- XSS on a permitted origin can produce requests carrying a valid `Origin`; XSS defenses and minimizing third-party code on recovery pages remain necessary.
- A request from the right source can still contain a wrong token, expired session, or unauthorized operation; the backend must verify all of them.
- Compatibility policies for missing/null headers must be designed upfront; never fix incidents with a default-allow branch.

A trusted request source is one prerequisite to proceed with processing, not a conclusion that the user is authorized to recover the account.
