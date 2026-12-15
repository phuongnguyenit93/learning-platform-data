# Security Headers

## Objectives

Security headers are HTTP response headers instructing browsers to enforce security restrictions when rendering or processing content from an application. Proper configuration reduces risks of clickjacking, unintended content execution, excessive referrer leakage, unnecessary browser feature usage, and unauthorized cross-origin resource access.

Headers serve as a hardening layer in web architectures. Effectiveness depends on where headers are added, response types, HTTPS setup, actual content, and how the application integrates external resources. An overly broad or incompatible header can break functionality; a header present on main pages yet missing on error pages, redirects, or API responses leaves gaps.

After this lesson, learners can:

- Select security headers matching application goals and types.
- Configure CSP, HSTS, anti-framing, MIME sniffing, and other browser policies.
- Deploy headers consistently across CDNs, reverse proxies, and applications.
- Test effectiveness, detect duplicate or conflicting headers, and roll out in phases.
- Monitor content changes and re-review policies when web architecture evolves.

## 1. Role and Limits of Security Headers

Security headers add a browser-side protection layer. They mitigate the impact of certain web vulnerabilities yet do not replace server-side controls. For instance, Content Security Policy restricts script sources executed by browsers but does not fix broken API authorization; HSTS instructs browsers to use HTTPS yet does not configure TLS properly on its own; `X-Content-Type-Options` restricts MIME sniffing yet does not validate uploaded content.

Evaluate headers using three questions:

1. **Protection goal:** what behavior is prevented, and on the browser or server?
2. **Scope of application:** which hosts, paths, response types, and environments receive the header?
3. **Functional impact:** does the header affect scripts, frames, fonts, media, APIs, or external integrations?

Do not copy one generic header set into every application without checking architecture. Server-rendered apps, SPAs, pure JSON APIs, internal portals, and apps embedded inside iframes have different needs.

## 2. Key Headers

| Header | Purpose | Common Configuration & Notes |
|---|---|---|
| `Strict-Transport-Security` | Instructs browsers to connect only over HTTPS for a specified duration | Sufficiently long `max-age`; add `includeSubDomains` only when all subdomains support HTTPS |
| `Content-Security-Policy` | Restricts allowed sources for scripts, styles, images, fonts, frames, connections, and content types | Start with a policy grounded in actual needs; prefer nonces/hashes for inline scripts |
| `X-Content-Type-Options` | Prevents browsers from sniffing MIME types | Value `nosniff`; server must send accurate `Content-Type` |
| `X-Frame-Options` | Restricts embedding the page in frames | `DENY` or `SAMEORIGIN`; use CSP `frame-ancestors` for more flexible policies |
| `Referrer-Policy` | Controls referrer information sent to other destinations | `strict-origin-when-cross-origin` is a common choice; still exclude sensitive data from URLs |
| `Permissions-Policy` | Restricts browser feature permissions | Permit camera, microphone, geolocation, and features only where needed |
| `Cross-Origin-Opener-Policy` | Isolates browsing context from cross-origin windows | `same-origin` strengthens isolation yet affects window integrations and sign-in popups |
| `Cross-Origin-Resource-Policy` | Restricts other origins from loading the application's resources | Choose `same-origin`, `same-site`, or `cross-origin` per sharing needs |
| `Cross-Origin-Embedder-Policy` | Controls embedding of cross-origin resources | `require-corp` or appropriate mode may require adjustments for third-party resources |
| `Cache-Control` | Restricts caching of sensitive responses | Use `no-store` for protected content; weigh performance and caching flows |

Not every header fits every endpoint. JSON APIs may need cache policies and accurate MIME types without needing full HTML page script policies. Cross-origin headers must be chosen according to how the app uses popups, iframes, workers, media, and third-party resources.

## 3. Content Security Policy

CSP is one of the most important headers for reducing script execution or resource loading from unexpected sources. Policies commonly use these directives:

- `default-src`: fallback source when a specific directive is omitted.
- `script-src`: allowed script sources, nonces, or hashes.
- `style-src`: stylesheet and inline style sources.
- `img-src`, `font-src`, `media-src`: image, font, and media sources.
- `connect-src`: destinations for `fetch`, XHR, WebSockets, and similar connections.
- `frame-src`: frame sources the page may embed.
- `frame-ancestors`: origins permitted to embed the current page.
- `object-src`: controls plugin objects; typically set to `none` when unneeded.
- `base-uri`: restricts document base URLs.
- `form-action`: restricts form submission targets.
- `upgrade-insecure-requests`: instructs browsers to upgrade HTTP URLs to HTTPS in appropriate contexts.

Illustrative starter policy for discussion and tuning:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{per-response-value}'; upgrade-insecure-requests
```

This is an illustrative template, not a copy-paste configuration for every site. Replace the nonce with a cryptographically strong random value generated per response and attached strictly to authorized scripts. Never use a static nonce or reuse across users. For inline scripts, prefer nonces or hashes over adding `'unsafe-inline'`. Avoid `'unsafe-eval'` unless justified by an assessed need with a removal plan.

Before enabling enforcement, deploy `Content-Security-Policy-Report-Only` to observe violations. Collect reports safely, classify legitimate versus invalid sources, adjust resources or policies, then transition to enforcement. Reporting endpoints must be rate-limited and avoid storing sensitive information in URLs or report payloads.

## 4. HSTS and HTTPS Configuration

HSTS instructs browsers that have received the policy to automatically use HTTPS for `max-age` seconds. Send HSTS only over valid HTTPS connections. Adding `includeSubDomains` requires every subdomain in scope to support HTTPS; a legacy HTTP-only subdomain can become unreachable to users. `preload` is a broader operational commitment requiring review of eligibility, sustained HTTPS readiness, and removal procedures from the preload list before enabling.

Example:

```http
Strict-Transport-Security: max-age=31536000
```

Choose duration according to infrastructure readiness. `max-age` can be stepped up gradually during rollout. Verify HTTP-to-HTTPS redirects, certificates, subdomains, callback endpoints, and third-party services before enabling long-term policies.

## 5. Anti-Framing and MIME Sniffing

`X-Frame-Options` and CSP `frame-ancestors` mitigate clickjacking by controlling which sites can embed a page. If the application must be embedded in a portal or partner site, specify exact trusted origins in `frame-ancestors` and test all flows. `X-Frame-Options` remains helpful for older browser compatibility yet lacks CSP's flexible origin lists.

Example:

```http
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
```

Choose `DENY` when the page must never be embedded anywhere; `SAMEORIGIN` when same-origin embedding is required. `nosniff` requires the server to emit accurate MIME types, especially for JavaScript and stylesheets. Check upload and download pages so browsers do not interpret user-supplied content in executable contexts.

## 6. Referrer, Permissions, and Cross-Origin Isolation

`Referrer-Policy` reduces URL information sent in the `Referer` header when navigating or loading resources. `strict-origin-when-cross-origin` typically sends only the origin cross-origin while keeping fuller URLs same-origin over HTTPS. Still, never place tokens or sensitive data in query strings because referrer policies do not replace safe URL design.

`Permissions-Policy` restricts browser features a page may access. For example, an app not needing a camera or microphone can disable those features; if geolocation is required, grant it only to appropriate origins. Verify syntax and support across target browsers.

`Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, and `Cross-Origin-Embedder-Policy` isolate cross-origin contexts and resources. They can impact sign-in popups, payments, iframes, CDNs, fonts, workers, and third-party resources. Enable strict modes only after inventorying dependencies and testing flows that require sharing.

## 7. Deploying Headers in the Right Place

Headers can be added at the application, reverse proxy, load balancer, CDN, or API gateway. Choose one primary management point per header to avoid conflicting multi-value responses. When multiple layers set headers, define override precedence and inspect the final client response.

Check all response types:

- Successful HTML pages and authentication pages.
- Redirect responses, 4xx/5xx errors, and maintenance pages.
- JSON APIs and file download endpoints.
- Pages generated by CDNs or reverse proxies.
- Subdomains, host aliases, and staging/production environments.
- Responses from embedded apps or legacy paths.

Do not inspect source configs alone. Middleware may attach headers on success responses yet miss exceptions; a CDN may overwrite policies; or caches may serve stale responses. Verify externally over HTTPS from relevant network zones.

## 8. Rollout Plan and Testing

Follow these steps:

1. Inventory domains, subdomains, apps, endpoints, and external resource origins.
2. Collect current response headers across success pages, redirects, errors, and APIs.
3. Select policies matching application type and business requirements.
4. Deploy CSP in Report-Only mode and analyze violations.
5. Add or fix nonces, hashes, allowlists, and required resources.
6. Enable enforcement by application group or environment.
7. Test HTTPS, framing, MIME, referrer, permissions, and cross-origin flows.
8. Verify responses across CDN, gateway, app, error pages, and subdomains.
9. Monitor browser errors, CSP reports, and user feedback after rollout.

Suggested test matrix:

| ID | Check | Expected Result |
|---|---|---|
| H01 | Access site via HTTP | Redirects to HTTPS per policy |
| H02 | Inspect HTTPS response | HSTS has expected value and scope |
| H03 | Disallowed page framing | Browser blocks framing per policy |
| H04 | Page needing embedding in approved portal | Only permitted origins can embed |
| H05 | Resource with mismatched MIME | `nosniff` applied and server emits accurate MIME |
| H06 | Script without valid nonce/hash | Blocked by enforced CSP |
| H07 | Valid script with per-response nonce | Executes; nonce is not reused |
| H08 | Cross-origin navigation | Referrer does not leak sensitive path/query |
| H09 | Page requesting camera/microphone | Only permitted features and origins work |
| H10 | Error or redirect page | Required headers remain present |
| H11 | CDN/font/worker resources | Cross-origin policies do not break approved flows |
| H12 | Response with sensitive data | Appropriate `Cache-Control`, no unintended caching |

Verify headers using HTTP clients, browsers, and automated tests. Example inspecting headers on an authorized endpoint:

```bash
curl -sS -D - -o /dev/null https://app.example.test/
```

Inspect the entire redirect chain and check error pages too. Never draw conclusions from a single endpoint.

## 9. Example: Deploying CSP for a Portal

A portal loads scripts from the primary origin, an approved CDN, and an embedded payment service in an iframe. Initially, the team enables CSP Report-Only and discovers several unlisted inline scripts, CDN fonts, and WebSocket connections. They confirm each source with its owner, replace inline scripts with per-response nonces, restrict `connect-src`, and explicitly declare the payment origin in `frame-src` and `frame-ancestors` matching actual flows.

Once reports drop to understood violations, the team enables enforcement in staging and tests sign-in, payments, uploads, previews, and support flows. Next comes a production canary rollout, monitoring CSP errors and rolling back if critical functionality is blocked. Policies live in reviewed configuration and are re-verified whenever adding new CDNs or integrations.

## 10. Common Mistakes

- **Overly broad CSP:** `*` or `'unsafe-inline'` weakens protection. Use specific sources, nonces/hashes, and Report-Only before enforcement.
- **Static nonces:** allows value reuse across responses. Generate a fresh nonce per response and attach it strictly to intended scripts.
- **Enabling HSTS on unready subdomains:** can lock users out of services. Inventory HTTPS readiness before `includeSubDomains` or `preload`.
- **Setting headers only on main pages:** misses error pages, redirects, APIs, or CDN responses. Check all response types.
- **Duplicate or conflicting headers:** browsers may enforce unexpected policies. Maintain one authoritative config source and verify final responses.
- **Treating CORS as an authorization substitute:** CORS governs whether browsers let JavaScript read responses; servers must still authenticate and authorize every request.
- **Enabling COEP/COOP without checking integrations:** can break popups, iframes, or third-party resources. Test cross-origin flows before rollout.
- **Believing headers replace server security:** headers do not fix authorization, injection, or data validation bugs. Maintain server-side controls.
- **Keeping obsolete headers:** `X-XSS-Protection` is no longer a reliable modern control; prioritize CSP and fixing input/output handling.

## 11. Security Headers Checklist

- [ ] Domains, subdomains, apps, and response types are inventoried.
- [ ] HTTPS and certificates are verified before enabling long-term HSTS.
- [ ] CSP matches actual resources; uses nonces/hashes and Report-Only for rollout.
- [ ] `X-Content-Type-Options: nosniff` and accurate MIME types are configured.
- [ ] `frame-ancestors` and `X-Frame-Options` align with embedding needs.
- [ ] `Referrer-Policy` and `Permissions-Policy` fit functional requirements.
- [ ] COOP, CORP, and COEP are evaluated with popups, iframes, CDNs, and workers.
- [ ] Appropriate `Cache-Control` is set for responses containing sensitive data.
- [ ] Headers are verified on success pages, error pages, redirects, APIs, and CDNs.
- [ ] Duplicate, missing, or overridden headers across layers are resolved.
- [ ] Functional tests pass, CSP reports are monitored, and owner/policy version are recorded.
- [ ] Re-reviews happen whenever adding domains, scripts, CDNs, or new integrations.

## Conclusion

Security headers provide an effective hardening layer when policies reflect how an application actually works and are applied consistently across real responses. Prioritize controlled CSP, HSTS after HTTPS verification, anti-framing and MIME sniffing controls, and appropriate referrer, permissions, and cross-origin policies. Test across every deployment tier, monitor errors post-rollout, and update policies as architecture evolves to sustain protection.
