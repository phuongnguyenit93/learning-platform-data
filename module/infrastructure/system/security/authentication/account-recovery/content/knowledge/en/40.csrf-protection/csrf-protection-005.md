# Referer validation — Checking Referer in account recovery flows

## 1. Referer indicates originating context, not identity

**Referer validation** is the server-side inspection of a request's source information via the `Referer` header, typically to supplement CSRF protection. In recovery flows, the goal is to prevent another website from exploiting a browser that already holds the user's recovery cookie or context to submit unintended actions.

Example of a password-reset completion request:

```http
POST /recovery/password HTTP/1.1
Host: accounts.example.com
Origin: https://accounts.example.com
Referer: https://accounts.example.com/recovery/new-password
Cookie: recovery_session=<opaque-value>
Content-Type: application/x-www-form-urlencoded

csrf_token=<secret>&new_password=<secret>
```

The cookie lets the server look up the recovery session. Source headers help assess which context generated the request. The CSRF token is separate proof bound to an interaction accepted by the server. These three types of data must not be treated as one.

The HTTP header name is spelled **`Referer`**, whereas the policy governing whether it is sent is **`Referrer-Policy`**. The spelling difference is historical; applications must use the exact header names. The semantics of `Referer` are described in [RFC 9110, section 10.1.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.3).

A matching `Referer` does not prove the sender is the account owner, does not verify OTP, and does not grant permission to remove MFA or register a new passkey. It only provides additional input to a request protection decision.

## 2. Applying to state-changing operations

In this lesson's reference design, source protection is applied to browser-initiated state-changing requests, such as:

- Confirming evidence to transition to a higher-privilege recovery step.
- Resetting a password.
- Confirming replacement of an MFA method or passkey.
- Updating recovery contact details after verification.
- Completing or canceling an action that affects access rights.

A recovery session can exist before the user logs in normally. Therefore, one cannot assume "no login session means no CSRF." A restricted recovery session's cookie is also context that the browser can attach automatically.

Conversely, one should not require every recovery link opening to carry a `Referer` from the account domain itself. Users may open links from email, messaging apps, or the address bar.

Example:

```text
GET link-intake page -> may originate outside the website
POST credential change -> must pass the action's protections
```

In this example, the GET request does not itself change the password, consume the completion grant, or remove authentication factors. Allowing a page to open does not mean allowing sensitive actions.

## 3. Prefer Origin, use Referer as fallback when appropriate

`Origin` represents the source by scheme, host, and port, without carrying a path like a full URL. `Referer` may supply the source URL or only the origin portion, depending on browser policy. See [MDN: Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin) and [MDN: Referer](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer).

OWASP describes checking `Origin` first and falling back to `Referer` when `Origin` is absent. If source information cannot establish trust, the request must be rejected or satisfy another configured CSRF defense. See [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html#using-standard-headers-to-verify-origin).

This lesson recommends classifying the outcome instead of returning a premature boolean:

| Outcome | Meaning in the reference design |
| --- | --- |
| `TRUSTED_SOURCE` | The selected header establishes an origin within the allowed set |
| `UNTRUSTED_SOURCE` | The selected header establishes an origin outside the allowed set |
| `SOURCE_UNAVAILABLE` | Origin cannot be established, e.g., both headers missing or `Origin: null` |
| `REJECTED_HEADER` | Data does not satisfy syntax or the endpoint's acceptance rules |

Selection rules of the example:

1. If a valid `Origin` is present, compare it against the allowed source set.
2. If `Origin` is absent, attempt to extract the origin from `Referer`.
3. If `Origin` is present but does not match, never use a different `Referer` to flip the result into a match.
4. If `Origin` is `null`, do not treat it as same-origin and do not switch to a trusted branch.
5. Duplicate, abnormally empty, or unparseable headers must never silently turn into a configured origin.

This is the example's concrete handling policy. It is important to distinguish **untrusted source** from **insufficient source information**; the two situations do not automatically share the same handling.

## 4. Comparing origins structurally, not via substring search

Suppose the allowed source is:

```text
https://accounts.example.com
```

The origin to match consists of:

```text
scheme + host + effective port
```

For instance, HTTPS without an explicit port and HTTPS with default port 443 can normalize to the same origin. Origin rules and URL processing are defined in the [URL Standard](https://url.spec.whatwg.org/#concept-url-origin).

Do not use checks such as:

```text
referer contains "accounts.example.com"
referer startsWith "https://accounts.example.com"
host endsWith "example.com"
```

Familiar-looking strings can appear inside another host, userinfo, path, or query string.

| Illustrative Referer value | Comparison outcome in the example |
| --- | --- |
| `https://accounts.example.com/recovery/form` | Origin matches |
| `https://accounts.example.com/` | Origin matches despite lacking the form path |
| `https://accounts.example.com:443/recovery/form` | Matches after default port normalization |
| `http://accounts.example.com/recovery/form` | Scheme mismatch |
| `https://accounts.example.com:8443/recovery/form` | Port mismatch |
| `https://accounts.example.com.attacker.example/` | Host mismatch |
| `https://accounts.example.com@attacker.example/` | Not an allowed account source |
| `https://attacker.example/?next=https://accounts.example.com` | Mismatch; query does not determine origin |

The parser must understand URLs and authority. In the example, the endpoint only accepts `Referer` as a properly structured absolute HTTP(S) URL; never resolve a relative value against the target origin to manufacture a "same source" result.

This is an endpoint acceptance restriction, not a claim that every other URI scheme is forbidden by HTTP.

Nor should a custom regex replace full URL, IDN, port, and delimiter rules. The parsing library must have well-understood behavior, and the allowed origin set must use the same normalized representation.

## 5. Do not use the Referer path to grant authorization

A request might only send:

```http
Referer: https://accounts.example.com/
```

The application should not require the exact `/recovery/new-password` path and treat it as proof the user went through the prior step. Referrer policies can strip paths and queries.

Even when the path is present, it does not replace server-stored workflow state. For example, the string `/recovery/verified` appearing in the header does not prove OTP has been verified.

In this lesson's design:

- Source headers determine one part of the CSRF protection conditions.
- The recovery record determines the account and state.
- The grant determines the purpose and scope of permissions.
- The evidence policy determines what still needs verification.
- Consumption state determines whether a single-use permission remains valid.

A request with a matching source whose record is not yet authorized to change MFA must still be blocked at the business logic layer.

## 6. Handling missing Referer and Origin: choose policy upfront

`Referer` may be absent due to privacy policies or how the request was created. One cannot assume a headerless request is safe, nor conclude every missing-header case is an attack.

Two reference policies:

| Policy | Handling when source cannot be established |
| --- | --- |
| Require established source | Reject sensitive requests, even if users may encounter compatibility limits |
| Allow configured alternative mechanism | Proceed only when an independent, valid CSRF mechanism satisfies the endpoint's condition |

In the second policy, the "alternative mechanism" is not merely a cookie, an `isMobile=true` flag, or a `User-Agent` value. The lesson's example uses a secret synchronizer token bound by the server to the recovery session.

Allowing an absent source must be decided by trusted configuration. Clients must never enable exceptions via query parameters, arbitrary headers, or a field in the request body.

`Origin: null` can appear in browser contexts that do not expose a normal origin tuple. It is not the name of an origin to add to an allowlist. This characteristic is explained in [MDN: Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin#description).

In the reference policy:

- Sources clearly outside the allowed set are rejected.
- Headers rejected under syntax rules do not enter the exception branch.
- Unavailable source can only pass via the defined alternative mechanism.
- A CSRF token is still required for the example's sensitive browser requests, even when the source matches.

Never turn a compatibility handling branch into a rule that "missing header means allow."

## 7. Coordinating with Referrer-Policy to prevent token leakage

Recovery pages often begin from a URL containing a secret. If the full URL appears in the `Referer` of another request, the secret can pass to places that should never see it.

`Referrer-Policy: no-referrer` instructs not to send referrer information. `strict-origin` sends only origin information under appropriate conditions while stripping path and query. These behaviors are described in [W3C Referrer Policy](https://www.w3.org/TR/referrer-policy/).

Example:

```http
Referrer-Policy: no-referrer
```

This policy can be appropriate to reduce sensitive URL leakage, but a filter requiring `Referer` on every POST may be incompatible with it.

Nor should one claim that enabling `no-referrer` always leaves `Origin` intact. In some non-CORS-mode requests, the Fetch algorithm may set `Origin` to `null` based on referrer policy. See [Fetch Standard: append a request Origin header](https://fetch.spec.whatwg.org/#append-a-request-origin-header).

Accordingly, the design must be consistent:

1. Determine what information is allowed to leave the recovery page.
2. Select a referrer policy suited to sensitive data.
3. Select a CSRF defense path that still functions under that policy.
4. Do not relax full URL transmission merely so a filter receives an extra header.

If using a policy that strips source info, the example can continue relying on a valid CSRF token under the configured branch. If requiring an established source is mandatory, page behavior and policies must satisfy that requirement explicitly.

Scrubbing the URL after the intake step can reduce subsequent exposures, but it does not replace grant verification and cannot revoke a URL already copied.

## 8. Target origin and source set must come from trusted configuration

In a simple deployment, pages and endpoints both reside at:

```text
https://accounts.example.com
```

Behind a reverse proxy, however, the application might see:

```text
http://recovery-service.internal:8080
```

Do not use that internal address to conclude an external browser source is invalid. Conversely, never trust arbitrary `Host` or `X-Forwarded-Host` values from the request to reconstruct the target origin.

OWASP presents the option of configuring the target origin on the server and requires trusting forwarding headers only from trusted proxies. See [Identifying the Target Origin](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html#identifying-the-target-origin).

Configuration example for the lesson:

```text
PUBLIC_RECOVERY_ORIGIN = https://accounts.example.com
ALLOWED_RECOVERY_FORM_ORIGINS = {
    https://accounts.example.com
}
```

Configuration must match each environment and endpoint. Do not share an overly broad list containing all development, staging, partner, and production hosts.

If frontend and API are intentionally cross-origin, the product must specify the permitted source–target pairs. CORS configuration is part of the integration, but it does not replace recovery authorization or CSRF validation.

In addition, `https://support.example.com` and `https://accounts.example.com` are two distinct origins. Belonging to the same organization or same site does not automatically authorize a support portal to initiate sensitive account actions.

## 9. Pseudocode for a guard with explicit classification

This is pseudocode for **the policy proposed by the lesson**, not copy-pasteable library code:

```text
classifySource(request, allowedOrigins):
    reject duplicate or structurally invalid selected source headers

    if Origin header is present:
        if Origin is exactly "null":
            return SOURCE_UNAVAILABLE

        source = parseSingleSerializedHttpOriginStrictly(Origin)
        if parsing fails:
            return REJECTED_HEADER

        return TRUSTED_SOURCE if source in allowedOrigins
                              else UNTRUSTED_SOURCE

    if Referer header is present:
        sourceUrl = parseAbsoluteHttpUrlStrictly(Referer)
        if parsing fails or URL violates accepted-header rules:
            return REJECTED_HEADER

        source = normalizedOrigin(sourceUrl)
        return TRUSTED_SOURCE if source in allowedOrigins
                              else UNTRUSTED_SOURCE

    return SOURCE_UNAVAILABLE


protectRecoveryWrite(request, recoverySession, endpointPolicy):
    sourceDecision = classifySource(request, endpointPolicy.allowedOrigins)

    if sourceDecision in {UNTRUSTED_SOURCE, REJECTED_HEADER}:
        deny without changing recovery state

    requireValidSynchronizerToken(request, recoverySession)

    if sourceDecision == SOURCE_UNAVAILABLE:
        require endpointPolicy.allowUnavailableSourceWithValidCsrfToken

    require recoverySession is active
    require requested action is permitted
    require required recovery evidence is satisfied

    perform protected action with single-use and session controls
```

Parsing functions in the example require a strict contract: do not accept arbitrary origin lists, do not decode multiple times to "repair" inputs, and do not infer missing hosts.

The synchronizer token in the example is a secret bound to the recovery session. The token must only be sent over channels designated by the application and must never appear in URLs to assist source validation.

A recovery token received via email does not automatically become a CSRF token for every action either. For a piece of evidence to assume a request-protection role, the design must demonstrate binding to the corresponding session, purpose, and action.

## 10. Distinguishing browsers, API clients, and legitimate redirects

Source header checks rely on browser behavior. A standalone HTTP program can set `Referer` and `Origin` itself; these headers are not cryptographic signatures of the sender.

Therefore:

- Do not use `Referer` to authenticate mobile apps or backend services.
- Do not treat a request with matching headers as proof of account ownership.
- Do not exempt cookie-using requests from protection simply because `User-Agent` resembles an SDK.
- If providing an API for non-browser clients, define authentication and authorization mechanisms appropriate for that API.

For redirects from an identity provider, callbacks need the protocol's protections and corresponding transaction state. Never add the provider's entire domain to the allowed callers for every password-reset endpoint just to handle a single callback.

Similarly, a `Referer` from webmail must never be treated as proof that the link was opened by the true mailbox owner. The intake page must still verify the secret and recovery policy per design.

## 11. Rejection responses and logging without data leaks

When a request is rejected, the example returns a consistent public response such as `403 Forbidden`, with guidance to reopen the flow from the official page if appropriate.

There is no need to return the entire allowed origin set or the received header contents for users to understand the error. Those details could even contain sensitive URLs.

Operational telemetry should be classified cleanly:

```text
csrf_source_rejected
  request_id
  endpoint
  source_decision
  selected_header_type
  csrf_token_result
```

Do not log raw `Referer` when it may contain a recovery token in the query string. If source analysis is needed, retain only the normalized origin portion or a classification label compliant with data policies.

A request rejected by the guard should not consume the recovery grant, change credentials, or revoke the legitimate owner's session. However, the system may still record the event and apply anti-abuse limits under a separate policy.

## 12. Three application scenarios

### Origin mismatches while Referer contains the expected domain string

Never use substring matching to allow it through. Under this lesson's policy, an `Origin` that is present and resolves outside the allowed set results in rejection; `Referer` must never be used to overturn that result.

### Legitimate user with no-referrer and unavailable source

Do not automatically label this an attack. If the endpoint has configured an alternative mechanism, the request must satisfy that mechanism. If the endpoint mandates an established source, the request is rejected per policy and needs an appropriate continuation path.

### Referer matches, yet the record is not authorized to change MFA

Source protection may pass, yet business requirements still fail. The server keeps evidence requirements intact and never converts password-reset permission into authenticator-replacement permission.

Referer validation is helpful when implemented with structured origins, an explicit missing-header policy, and trusted source configuration. It complements CSRF protection; recovery authority still depends on evidence, action scope, and server-verified state.
