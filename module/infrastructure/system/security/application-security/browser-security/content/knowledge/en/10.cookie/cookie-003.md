# Cookie Domain Attribute: Host Scope and Trust Boundaries

## 1. What does the Domain attribute determine?

Cookies are small pieces of data that browsers store and automatically send along with matching HTTP requests. When a server returns a `Set-Cookie` header, the **`Domain`** attribute can specify which hosts are allowed to receive the cookie in subsequent requests.

For example, a server at `https://app.example.com` might return:

```http
Set-Cookie: session=abc123; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie can be sent to `app.example.com`, `api.example.com`, and other matching subdomains of `example.com`. If the `Domain` attribute is omitted, the cookie becomes a **host-only cookie**: it is sent only to the exact host that set it, such as `app.example.com`.

This is an important security distinction. Setting `Domain=example.com` shares the cookie across multiple subdomains while widening the number of systems that can receive that cookie. If a subdomain managed by another team, an external vendor, or user-controlled content is compromised, a broad sharing scope can increase the risk of cookie theft, overwriting, or interference.

Within the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, the Domain attribute must be placed in its proper context: browser, origin, site, cookie, and web application. Cookie Domain does not alter the Same-Origin Policy, does not grant JavaScript read permissions, and does not replace authentication, authorization, or CSRF protection.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish host-only cookies from domain cookies.
2. Explain domain-matching rules and identify which hosts receive a cookie.
3. Recognize the limitations of `Domain`: it does not include scheme, port, or path.
4. Assess the risks of sharing cookies across all subdomains.
5. Use the `__Host-` and `__Secure-` prefixes for their intended purposes.
6. Design tests for public suffixes, duplicate-name cookies, cookie deletion, and subdomains with differing trust levels.

## 2. Host-only cookies vs. domain cookies

### 2.1. Omitting Domain: cookie restricted to the setting host

Suppose a response is returned from `https://app.example.com/login`:

```http
Set-Cookie: session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

Because `Domain` is absent, the browser stores the cookie as **host-only**. The cookie is sent to host `app.example.com` on requests matching Path and the remaining attributes. It is not sent to `api.example.com` or `example.com`.

This is generally the safer choice for session cookies: the application issues the cookie only to the host that actually needs to use it.

### 2.2. Setting Domain: cookie applies to the domain and matching subdomains

If a response from `app.example.com` returns:

```http
Set-Cookie: session=abc123; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser can send the cookie to:

- `app.example.com`
- `api.example.com`
- `admin.example.com`
- `v2.api.example.com`

The cookie is not automatically sent to a different domain such as `example.net`, and `Domain=example.com` does not mean every website containing the string `example.com` matches.

### 2.3. Direct comparison

| Characteristic | Host-only cookie | Domain cookie |
| --- | --- | --- |
| How it is created | `Domain` omitted | `Domain=example.com` specified |
| Hosts receiving cookie | Only the host that set the cookie | Specified domain and matching subdomains |
| Example set from `app.example.com` | Only `app.example.com` | `example.com`, `app.example.com`, `api.example.com`, and matching subdomains |
| Sharing scope | Narrow | Broader |
| Choice for sessions | Preferred when subdomain sharing is unneeded | Use only when architecture truly requires it |

> **Remember:** Omitting the `Domain` attribute does not mean the cookie exists only for one path or one port. Host-only constrains only the host; Path and other cookie rules are still applied independently.

## 3. Domain-matching rules

Browsers determine whether a cookie matches a request host using **domain-matching** rules. For standard DNS hostnames, a request host domain-matches a cookie's Domain when:

1. The host exactly matches the domain; or
2. The host ends with the domain and the character immediately preceding the domain portion is a dot separating labels.

Example with cookie `Domain=example.com`:

| Request host | Domain-match? | Explanation |
| --- | :---: | --- |
| `example.com` | Yes | Exact match |
| `app.example.com` | Yes | Subdomain ending with `.example.com` |
| `api.example.com` | Yes | Subdomain ending with `.example.com` |
| `v2.api.example.com` | Yes | Deeper subdomain |
| `notexample.com` | No | No dot boundary before `example.com` |
| `example.com.attacker.test` | No | Actual host belongs to `attacker.test` |
| `other.example.net` | No | Different domain |

The dot condition is crucial. Matching with `endsWith("example.com")` in code can mistakenly accept `notexample.com`; if you must check domains manually, compare exactly or check suffixes at a DNS label boundary.

### 3.1. The Domain attribute cannot expand arbitrarily

A server at `app.example.com` can set a cookie for `example.com` because the current host domain-matches that domain. A server cannot set a cookie for a domain that is neither itself nor a valid parent domain:

```http
# From app.example.com: valid parent domain
Set-Cookie: a=1; Domain=example.com; Path=/

# Invalid: unrelated domain
Set-Cookie: b=1; Domain=attacker.test; Path=/
```

Browsers reject cookies whose Domain does not match the response host. One website cannot set cookies for another website's domain simply by writing that domain into the header.

### 3.2. A leading dot does not grant extra scope

Older syntax:

```http
Set-Cookie: session=abc; Domain=.example.com; Path=/
```

In modern cookie handling, a leading dot is ignored; `Domain=.example.com` has the same scope meaning as `Domain=example.com`. Do not rely on the dot to distinguish host-only cookies from domain cookies. The difference is determined solely by **whether Domain is declared or not**.

## 4. Public Suffix List and Domain limits

A domain may be a **public suffix**: a suffix under which multiple unrelated users or organizations can register domains separately, such as `com`, `co.uk`, or suffixes in the Public Suffix List (PSL). If any website were allowed to set cookies for a public suffix, the cookie could affect many unrelated websites.

Examples not allowed:

```http
Set-Cookie: session=abc; Domain=com; Path=/
Set-Cookie: session=abc; Domain=co.uk; Path=/
```

Modern browsers generally reject cookies whose Domain points to a public suffix. There is a user-agent-dependent handling exception when the declared domain matches the request host exactly; do not rely on that exception when designing cookies. Use your application's actual registrable domain and test on target browsers.

### Example with multi-level domain names

Suppose:

```text
app.example.co.uk
api.example.co.uk
example.co.uk
co.uk
```

The registrable domain is `example.co.uk`; `co.uk` is a public suffix. A `Domain=example.co.uk` cookie can be shared across matching subdomains. A `Domain=co.uk` cookie is rejected by browsers under normal conditions.

Do not infer public suffixes by taking the last two hostname labels. Suffixes like `co.uk` and private suffixes are maintained in the PSL; these rules are also why an appropriate library or browser platform API should be used when determining registrable domains.

## 5. Domain is neither Origin nor Site

Cookie Domain is often confused with origin or site. These three concepts answer three different questions:

| Concept | Components / meaning | Question |
| --- | --- | --- |
| Origin | Scheme + host + port | Does JavaScript share the same origin to access DOM/APIs? |
| Schemeful site | Scheme + registrable domain (with special host rules) | Is the request considered same-site or cross-site? |
| Cookie Domain | Host-only or domain-match | Does the cookie match the request host? |

Example:

```text
Frontend: https://app.example.com:443
API:      https://api.example.com:8443

Origin: cross-origin (host and port differ)
Site:   typically same-site (both https and example.com)
Cookie: Domain=example.com can domain-match both hosts
```

Cookies are not isolated by port. If two services run on `example.com:443` and `example.com:8443`, cookies matching host/path can be sent to both ports. Therefore, **do not use port as a cookie security boundary**.

Similarly, Domain does not include scheme. Cookies with `Secure` are restricted to secure connections under browser rules; the Secure attribute is what relates to HTTPS. Domain does not mean cookies are automatically sent equally over HTTP and HTTPS.

## 6. Domain and Path: two distinct filters

Example:

```http
Set-Cookie: admin_session=xyz; Domain=example.com; Path=/admin; Secure; HttpOnly
```

A cookie must satisfy both domain-matching and path-matching to be eligible for sending:

| Request URL | Domain matches? | Path matches? | Cookie sent considering these two conditions alone? |
| --- | :---: | :---: | :---: |
| `https://app.example.com/admin` | Yes | Yes | Yes |
| `https://api.example.com/admin/users` | Yes | Yes | Yes |
| `https://app.example.com/account` | Yes | No | No |
| `https://other.test/admin` | No | Yes | No |

Path is not a strong security boundary. Documents on the same host can interact through various browser mechanisms; Path mainly serves to limit which requests receive the cookie. Do not base access control solely on `Path=/admin`; the server must still authenticate and authorize every endpoint.

### 6.1. Default Path

If a response omits `Path`, the browser calculates default-path from the request URL that set the cookie. For instance, a response at `/account/login` can create a cookie with default-path `/account`. To avoid relying on this inference, explicitly declare Path.

For session cookies using the `__Host-` prefix, Path must be `/`. This is part of the prefix guarantee, not because every cookie requires the root Path.

## 7. Security risks of sharing Domain across subdomains

### 7.1. Subdomain takeover or third-party managed subdomains

Suppose a session cookie is set:

```http
Set-Cookie: session=secret; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie can be sent to `legacy.example.com` or `preview.example.com` if those hosts domain-match and other conditions hold. If a subdomain is taken over, an attacker can receive requests containing cookies sent to that host.

`HttpOnly` prevents JavaScript from directly reading the cookie via `document.cookie`, yet **does not prevent the browser from sending the cookie to a matching subdomain**. If a subdomain is controlled by an attacker, the server there can still receive the Cookie header in requests.

Defenses:

- Use host-only cookies for sessions if the application does not need to share sessions across hosts.
- Do not grant a broad Domain to preview, upload, user-generated content subdomains, or externally managed vendor hosts.
- Inventory DNS, CNAMEs, and subdomain services; decommission unused records.
- Use the `__Host-` cookie prefix for sessions that need to be bound to a single host.
- Enforce server-side authentication and session rotation; do not rely on cookies being hard to read from JavaScript.

### 7.2. Cookie tossing and cookie shadowing

A subdomain can attempt to set a cookie with the same name as the parent domain's cookie:

```http
# From app.example.com
Set-Cookie: session=legitimate; Domain=example.com; Path=/

# From compromised.example.com
Set-Cookie: session=attacker-value; Domain=example.com; Path=/
```

If an application receives multiple cookies with the same name but different Domain or Path, the `Cookie` header sent to the server can contain duplicate-name pairs. The request header does not send back Domain/Path attributes for the server to distinguish the cookie's origin. Frameworks may choose the first value, the last value, or handle them differently.

This creates a **cookie tossing/shadowing** risk: a cookie set by a less-trusted host can be confused with the application's legitimate cookie. Mitigations:

1. Use distinct cookie names; avoid reusing a generic name across multiple functions.
2. Prefer host-only cookies and the `__Host-` prefix for sessions.
3. Do not assume the server always picks the right value when a header contains duplicate cookie names.
4. Check for and reject cases where a session cookie appears multiple times if the framework allows detection.
5. Do not store permissions or sensitive state solely in an unauthenticated cookie.

### 7.3. Same-site does not imply equal trust

`app.example.com` and `marketing.example.com` can be same-site yet operated by two different teams. A broad Domain cookie can be sent to both; `SameSite=Strict` also does not block all requests from a same-site subdomain.

Therefore, **SameSite and Domain address two different aspects**:

- Domain specifies which hosts can receive the cookie.
- SameSite restricts cookies based on the request's site context.

Do not use `SameSite` as a substitute for narrowing Domain, nor use a narrow Domain as a substitute for CSRF tokens.

## 8. Cookie prefixes: __Host- and __Secure-

Cookie prefixes are naming conventions supported by browsers to enforce extra requirements when accepting cookies. Prefixes are case-sensitive and must be written exactly as specified.

### 8.1. The `__Host-` prefix

A cookie whose name begins with `__Host-` must satisfy these core requirements:

- Must be set from a secure origin.
- Must have the `Secure` attribute.
- Must have `Path=/`.
- **Must not have a `Domain` attribute**.

Example:

```http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefix-supporting browsers will reject the `__Host-session` cookie if the server attempts to set `Domain=example.com` or omit `Secure`/root Path. Because there is no Domain, the cookie is host-only, and another subdomain cannot set a valid prefixed cookie with the same name to broaden scope up to the parent domain.

This is a very suitable choice for session cookies when a host does not need to share session cookies with other subdomains.

### 8.2. The `__Secure-` prefix

A cookie with the `__Secure-` prefix must be set in a secure context and have the `Secure` attribute, but may still declare Domain:

```http
Set-Cookie: __Secure-preference=value; Domain=example.com; Path=/; Secure; SameSite=Lax
```

Thus, `__Secure-` enforces the Secure condition but **does not force the cookie to be host-only**. If host binding is needed, use `__Host-`.

### 8.3. Comparison table

| Characteristic | `__Host-` | `__Secure-` |
| --- | --- | --- |
| Secure origin | Required | Required |
| `Secure` | Required | Required |
| `Path=/` | Required | Not required |
| `Domain` | **Must not be declared** | May be declared |
| Host-only | Yes | Not necessarily |
| Purpose | Protect cookies bound to a specific host | Ensure cookies are set via a secure context |

Do not rely on prefixes if target browsers do not support them; still configure full cookie attributes and test on real browsers. Prefixes do not replace validating cookie contents or protecting sessions on the server.

## 9. Deleting and replacing Domain cookies properly

To delete a cookie, the server normally sends a `Set-Cookie` with the same name, matching Domain/host-only scope and Path, and an expired lifetime:

```http
Set-Cookie: session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

If the original cookie was a domain cookie:

```http
Set-Cookie: preference=; Domain=example.com; Path=/; Max-Age=0; Secure
```

then deletion must use the exact Domain and Path. Host-only cookies and domain cookies can share the same name while having different storage keys when their storage domain or Path differs; for example, a host-only cookie of `app.example.com` and a domain cookie `Domain=example.com`. Deleting one cookie does not necessarily delete the other. Same-name cookies with different Paths can also coexist. If name, storage domain, and Path match, a new cookie can replace the stored cookie.

| Created cookie | Matching deletion header required |
| --- | --- |
| Host-only at `app.example.com`, Path `/` | No Domain, Path `/` |
| Domain `example.com`, Path `/` | Domain `example.com`, Path `/` |
| Domain `example.com`, Path `/admin` | Domain `example.com`, Path `/admin` |

Do not change Domain expecting to delete all same-named cookies across every subdomain. Each cookie has its own scope and may require corresponding revocation actions at the host/domain that created it. Upon logout, the server should invalidate the session on the server side and delete matching cookies.

## 10. Inspecting the Domain attribute in DevTools

### 10.1. Inspecting cookies

1. Open the application over HTTPS on a test host you control.
2. Open DevTools → **Application** (Chrome/Edge) or **Storage** (Firefox).
3. Select **Cookies** and the corresponding host.
4. Inspect the Name, Domain, Path, Expires/Max-Age, Secure, HttpOnly, SameSite, and Partition Key columns if shown by the browser.
5. Compare cookies set with Domain against host-only cookies.

In some DevTools, host-only cookies are displayed as the host without a leading dot; domain cookies may be displayed differently. Display formatting is not a standard for code to rely on. Inspect the `Set-Cookie` header and actual request behavior.

### 10.2. Inspecting requests

Open DevTools → **Network**, and select requests to each host:

```text
https://app.example.com/
https://api.example.com/
https://legacy.example.com/
https://other.test/
```

Check Request Headers → `Cookie`. A host-only cookie for `app.example.com` should not appear when calling `api.example.com`; a `Domain=example.com` cookie can appear on matching hosts if Path, Secure, SameSite, and other conditions all permit.

You cannot verify Domain merely by looking at whether the cookie was stored. You must inspect the **destination requests** to confirm whether the browser actually sends the cookie.

## 11. Practice: simulating host-only and domain cookies

Practice should run on test hostnames you manage, such as:

```text
app.example.test
api.example.test
legacy.example.test
other.test
```

You can map hostnames to your local environment via DNS/hosts with machine admin privileges. If you do not have permission to configure hostnames, practice on a dedicated staging domain provided to you; do not use third-party domains.

### 11.1. Setting two cookies for comparison

From a response of `https://app.example.test`, return two headers:

```http
Set-Cookie: host_session=host-only; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: shared_session=domain-wide; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

Expected results when other conditions permit:

| Request to | `host_session` | `shared_session` |
| --- | :---: | :---: |
| `app.example.test` | Sent | Sent |
| `api.example.test` | Not sent | Sent |
| `legacy.example.test` | Not sent | Sent |
| `other.test` | Not sent | Not sent |

### 11.2. Testing the __Host- prefix

Set:

```http
Set-Cookie: __Host-session=secure-session; Path=/; Secure; HttpOnly; SameSite=Lax
```

Then try another response:

```http
Set-Cookie: __Host-session=invalid; Domain=example.test; Path=/; Secure; HttpOnly
```

Prefix-supporting browsers will reject the second cookie because `__Host-` disallows Domain. Check Console/Issues and the Cookies table to confirm. The valid cookie is sent only to the exact host that set it.

### 11.3. Testing duplicate-name cookies

In a test environment, create two cookies named `session`:

```http
Set-Cookie: session=host-value; Path=/; Secure; HttpOnly
Set-Cookie: session=domain-value; Domain=example.test; Path=/; Secure; HttpOnly
```

Observe Application/Storage and the `Cookie` request header. The browser may send both name/value pairs if both match. Do not rely on order in the header to decide which cookie is trustworthy; applications must avoid ambiguity and use appropriate prefixes.

### 11.4. Testing cookie deletion

Delete each cookie using headers with the same name, Domain/host-only scope, and Path, with `Max-Age=0`. Confirm the right cookie disappears from Storage and subsequent requests no longer send it.

## 12. Design scenario: multiple subdomains, one session

A system has:

```text
https://app.example.com       Main application
https://api.example.com       API
https://admin.example.com     Administration
https://uploads.example.com   User files
https://preview.example.com   User-generated previews
```

The development team wants to use a single `session` cookie with `Domain=example.com` so all services share the session. Evaluate:

1. Do `uploads` and `preview` have the same trust level as the main application?
2. If `preview` displays user-generated content and could suffer from XSS, is the broad Domain cookie sent to that host?
3. Does `HttpOnly` prevent the `preview` server from receiving the cookie in requests?
4. If a subdomain is compromised, could it set a cookie with the same name for the parent domain?
5. Do the services genuinely need to share the exact same cookie, or can separate tokens/sessions and authenticated API communication be used?

### Design direction

- Session for `app.example.com`: prefer host-only and the `__Host-session` prefix.
- API: if requests need authentication, design a separate token/session mechanism or controlled authorization flow; do not widen cookie Domain just to avoid designing authentication.
- Admin: can have a dedicated cookie with separate access policies and lifecycle.
- Upload/preview: isolate untrusted content with separate origins/sites when appropriate; do not send application cookies to these hosts.
- All endpoints: server-side authentication, authorization, CSRF checks, and input validation.

Not every system needs a single shared cookie across subdomains. Sharing sessions increases coupling and the blast radius when one host is compromised. Choose a domain cookie only when product requirements truly demand it and all covered subdomains have been evaluated.

## 13. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Omitting Domain means the cookie applies only to one path." | Omitting Domain creates a host-only cookie; Path is an independent attribute. |
| "Domain=.example.com applies only to subdomains, not example.com." | The leading dot is ignored; a domain cookie matches both the domain and subdomains. |
| "Domain includes port." | Cookies are not isolated by port. |
| "Domain determines HTTP vs. HTTPS." | `Secure` restricts cookies to secure connections; Domain only specifies host scope. |
| "SameSite=Strict prevents all subdomains from sending cookies." | Same-site subdomains can generate same-site requests; Domain cookies can still match. |
| "HttpOnly prevents subdomains from receiving cookies." | HttpOnly prevents JavaScript from reading cookies, not browsers from sending cookies to matching hosts. |
| "Same origin and same cookie Domain are the same concept." | Origin, site, and cookie Domain are distinct boundaries. |
| "Deleting a cookie with the same name is enough." | Matching host-only/domain and Path are needed; same-name cookies can coexist. |
| "Cookie prefixes are just naming conventions." | Prefix-supporting browsers enforce constraints when accepting cookies. |
| "All subdomains are trusted because they share the same registrable domain." | Subdomains may be managed by different teams or third parties and have different trust levels. |

## 14. Checklist when designing the Domain attribute

- [ ] If subdomain cookie sharing is unnecessary, omit the `Domain` attribute.
- [ ] For session cookies, consider the `__Host-` prefix, `Secure`, `HttpOnly`, `Path=/`, and appropriate `SameSite`.
- [ ] If a domain cookie is needed, pick the narrowest domain that meets business needs.
- [ ] Verify Domain domain-matches the current host and is not a public suffix.
- [ ] Inventory all subdomains that will receive the cookie, including preview, upload, marketing, legacy, and third-party CNAMEs.
- [ ] Do not treat port as a cookie isolation boundary.
- [ ] Do not rely on Path to protect sensitive endpoints.
- [ ] Avoid duplicate-name cookies between host-only and domain cookies; use prefixes where appropriate.
- [ ] Delete cookies using the exact name, Domain/host-only scope, and Path used at creation.
- [ ] Test actual requests in DevTools on target browsers.
- [ ] The server still enforces authentication, authorization, and CSRF checks independently.

### Key takeaway

**Omitting `Domain` creates a host-only cookie; declaring `Domain=example.com` extends the cookie to that domain and matching subdomains.** This scope does not include scheme, port, or replace Path. Broad Domains increase the number of hosts that can receive a cookie and can create risks when a subdomain is compromised or has a lower trust level. Prefer host-only for sessions, use `__Host-` when appropriate, and share domain cookies only when architecture genuinely requires it. Authentication, authorization, and CSRF must still be protected on the server side.
