# Canonical Host: Normalizing Hostnames to Preserve Trust Boundaries

> **Chapter:** Canonicalization  
> **Lesson:** Canonical host  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — understanding injection when untrusted data is interpreted as commands, queries, or executable syntax; covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **host**, **authority**, **origin**, **DNS name**, IP address, and network port in URLs/HTTP.
2. Explain the purpose of a **canonical host** and identify host representations that must be normalized or rejected per contract.
3. Recognize risks when an application directly trusts externally controlled `Host`, `:authority`, `Forwarded`, or `X-Forwarded-Host` headers.
4. Design a consistent parse → canonicalize → validate → authorize → safe-use pipeline aligned between proxy and application.
5. Test host header injection, IDNA/IPv4/IPv6 discrepancies, default ports, redirects, caching, SSRF, and sinks where host data can turn into syntax or instructions.

## 1. What Is a Canonical Host?

The **host** in a URL identifies the target machine name or network address. A **canonical host** is the standard representation a system chooses for **consistent comparison and policy enforcement**—such as normalizing DNS name casing, converting internationalized domain names to IDNA-compatible ASCII form, and defining explicit rules for trailing dots.

For example, a system may specify that the following representations identify the same DNS host after policy processing:

```text
APP.Example.COM
app.example.com
app.example.com.
        |
        v
app.example.com     <- canonical form used for comparison in this application
```

This is an **illustrative application-chosen policy**. A trailing dot has special meaning in DNS (an absolute name); you should not assume adding or stripping a dot is harmless across every layer—for example, origin, cookie, cache, or authorization policies may not treat the two URLs as equivalent. If the system cannot prove consistency, it can choose to **reject** unsupported representations.

Canonicalization is not a standalone anti-injection control. It converts data into a form suitable for inspection; **validation** decides which hosts are allowed; **authorization** decides what privileges the caller or target has; **sink protection** prevents the host string from becoming commands, queries, or markup.

## 2. Distinguishing Host, Authority, URL, and Origin

Consider the URL:

```text
https://api.example.com:8443/v1/items?sort=name#top
|----|  |-------------| |--| |-------| |-------| |--|
scheme       host      port   path      query    fragment
```

- **Scheme:** `https` specifies the protocol and default rules for certain components.
- **Host:** `api.example.com` is a DNS name in this example; another URL may use an IPv4 or IPv6 literal.
- **Port:** `8443` is an explicit port, not part of the DNS name.
- **Authority:** the portion after `//` and before the path, usually `host[:port]`; general URL syntax also allows a `userinfo@` component, though userinfo should not be accepted in an HTTP Host header.
- **Origin:** the **(scheme, host, port)** tuple under the web origin model; same-origin cannot be determined from DNS host alone.
- **Path/query/fragment:** other URL components; must not be merged into the host when checking against an allowlist.

Examples:

| URL | Parsed Host | Logical Port for HTTPS Connection | Notes |
|---|---|---|---|
| `https://api.example.com/a` | `api.example.com` | Default 443 | No explicit port |
| `https://API.EXAMPLE.COM:443/a` | `api.example.com` per DNS name | 443 | Explicit port equals default port |
| `https://api.example.com:8443/a` | `api.example.com` | 8443 | **Different origin** from port 443 |
| `http://api.example.com/a` | `api.example.com` | N/A (HTTP defaults to 80) | Different scheme and different origin |
| `https://[2001:db8::1]:443/a` | `2001:db8::1` | 443 | IPv6 literal requires square brackets in authority |
| `https://api.example.com.evil.test/a` | `api.example.com.evil.test` | 443 | Does not belong to `example.com` merely by containing that substring |

Depending on the API, `url.hostname` may return a lowercased name, an IPv6 address without brackets, or Unicode form per parser rules. Never slice strings manually without understanding the parser's contract.

**An important principle:** if the policy is “only access HTTPS origin `https://api.example.com:443`,” the check must cover **scheme, canonical host, and effective port**. Checking only the hostname while allowing arbitrary protocols or ports expands scope beyond intent.

## 3. Is the Host in an HTTP Request Trustworthy?

An HTTP/1.1 request can send:

```http
GET /account HTTP/1.1
Host: app.example.com
```

The `Host` value is largely client-controlled. HTTP/2 and HTTP/3 use the `:authority` pseudo-header to convey the request authority; a gateway may translate between them. `Forwarded` (`host=` parameter) and `X-Forwarded-Host` may appear behind a reverse proxy. These are data sources with **different trust boundaries** requiring explicit policy.

A valid TLS connection or an active proxy **does not automatically prove** that every `Host` or forwarded host reaching the application is trustworthy. Hostnames used in absolute URLs, redirects, cache keys, or tenant selection must go through source verification and validation.

### How Does Host Header Injection Commonly Manifest?

Suppose an application sends a password-reset email using the request's `Host` as the base URL:

```javascript
// Risky: client-controlled host determines the link in the email.
const host = req.headers.host;
const resetLink = "https://" + host + "/reset?token=" +
                  encodeURIComponent(resetToken);
```

If a request reaches the application with an arbitrary host without controls, the generated link can point to an unintended host. Consequences can include **password-reset poisoning**, broken link generation, open redirects, or cache poisoning, depending on where it is used.

A clearer defense is configuring the public base URL from a trusted source:

```javascript
const PUBLIC_BASE_URL = "https://app.example.com"; // Deployment configuration.
const resetLink = PUBLIC_BASE_URL + "/reset?token=" +
                  encodeURIComponent(resetToken);
```

The application must still enforce permissions and token lifecycles, prevent leaks via unnecessary logs/URLs, and guard against reset-flow abuse. Canonical host solves **the link's destination**, not every aspect of the reset workflow.

### Host, `:authority`, and Forwarded Host Are Not One Single Source

In a stack with a reverse proxy:

```text
Client
  | Client-supplied Host / :authority
  v
CDN / Load balancer / Reverse proxy
  | Checks host, TLS, virtual host, routing
  | May send Forwarded / X-Forwarded-Host
  v
Application
  | Trusts forwarded metadata only from authorized proxies
  v
Routing / link generation / authorization / cache
```

A proxy may overwrite metadata reliably, or forward client-supplied metadata. Applications **must not trust all forwarded headers by default**; restrict allowed proxies, specify exactly which headers are trusted, and configure the proxy to strip/overwrite client-provided headers before forwarding to the backend.

When multiple `Host` headers, conflicting `Host` and `:authority`, or invalid authority syntax appear, layers must follow a **consistent reject/normalize rule** per standards and server config. Never arbitrarily pick the “first” or “last” value from conflicting fields for authorization decisions.

## 4. Normalizations Related to Canonical Host

### 4.1. DNS Name Casing

DNS names are compared case-insensitively in standard DNS semantics. For example, `API.Example.COM` and `api.example.com` denote the same DNS name. After parsing and applying an agreed IDNA policy, the system can use lowercase ASCII representation for comparison.

Do not lowercase the entire URL: **paths and queries can be case-sensitive**, and altering them can change the target resource. Normalize only the properly parsed host component.

### 4.2. Trailing Dot in DNS Names

`api.example.com.` represents an absolute DNS name with a terminating dot. An application may choose to strip at most one trailing dot when matching a DNS allowlist, or reject trailing dots to keep the policy simple.

Considerations:

- Redirects, cookies, and origins may treat the two URL representations differently.
- SNI, hostname verification, reverse proxies, and internal policies must be tested for consistency.
- Multiple trailing dots or empty dots between labels should be handled under an explicit hostname policy rather than ad-hoc string repair.

**Do not merge different representations merely because a DNS resolver happens to resolve them to the same IP address.** Authorization or origin comparisons have their own contract, separate from DNS lookup results.

### 4.3. IDN, Unicode, and IDNA

Internationalized domain names can contain non-ASCII characters in the user-visible form (*U-label*). Actual DNS uses an ASCII-compatible encoding (*A-label*), usually prefixed with `xn--` for encoded labels. For example:

```text
bücher.example
        |
       IDNA
        v
xn--bcher-kva.example
```

IDNA defines label validation rules; many libraries support **IDNA2008** and/or compatibility mapping **UTS #46**. These two policies do not behave identically for every character, so choose and apply **one fixed policy** across validation, routing, and comparison.

Do not simply run `lower()`, Unicode normalization, or `encode("punycode")` on an entire string and treat it as DNS name validation. Plain Punycode is not full IDNA; you still need label validation, allowed character checks, and length bounds.

**IDNA does not solve homographs/phishing:** two visually similar Unicode names can be two distinct hosts. If the system must verify partner domains, compare against an **approved list of domains after canonicalization**, never relying on visual resemblance.

### 4.4. IPv4 and IPv6

A host is not always a DNS domain:

- Standard IPv4 typically appears as `192.0.2.10`.
- IPv6 literals in URL authorities require square brackets: `https://[2001:db8::1]/`.
- Some libraries/stacks interpret uncommon IPv4 forms such as integers, shorthand, or alternative notations; avoid regex-based DNS matching or naive string slicing.

If a feature supports only DNS names, **reject IP literals**. If IP literals are supported, parse with a standard IP library and normalize the result; restrict IPv4/IPv6, loopback, link-local, private ranges, and permitted network scopes per feature. For IPv6 zone identifiers (`%zone`), enforce an explicit policy; never accidentally treat a string with a zone ID as a DNS hostname.

### 4.5. Ports and Default Ports

Network ports are not part of the hostname. For service-access URLs, determine the **effective port** from the explicit port or the scheme default: typically 443 for HTTPS, 80 for HTTP.

Do not treat two URLs with the same host and different ports as equivalent for all purposes: `https://api.example.com:8443` is a different origin from `https://api.example.com:443`. Under a policy permitting HTTPS on 443 only, reject port 8443 even if the hostname is valid.

### 4.6. Delimiters, Userinfo, and Backslashes

A URL such as:

```text
https://trusted.example@other.example/path
```

has **actual host** `other.example` when parsed per `userinfo@host` syntax; `trusted.example` before `@` is userinfo. Checking a URL prefix against `https://trusted.example` is wrong.

`/`, `?`, `#`, `:`, and `@` carry specific syntactic meaning; `\` can also be handled differently by URL parsers and browsers on web schemes. Never extract a host using `split("/")` or trimming before `@`. Parse the URL/authority using a proper library and **reject ambiguous inputs** per contract.

### 4.7. Percent Encoding and Repeated Decoding

The host component can be represented or processed differently across parsers; some parsers allow or decode percent-encoded components that others reject. For DNS host policies, specify which parser already processed the input, whether percent-encoding is permitted in the authority, and whether any further decoding occurs.

Do not use a “decode until no `%` remains” rule. Validate after the application holds **one agreed canonical representation**; the gateway and backend must compare the same host/authority meaning.

## 5. Canonicalization vs Validation, Authorization, and DNS Resolution

| Stage | Question | Example |
|---|---|---|
| Parse | What are the actual host, port, and scheme? | `https://user@api.example.com:443/` has host `api.example.com` |
| Canonicalize | What is the canonical form for comparison? | `API.Example.COM` → `api.example.com` |
| Validate | Is the host or origin permitted by policy? | Only `app.example.com` and `api.example.com` |
| Authorize | Does the user/tenant have permission to use this target? | Tenant A cannot use an endpoint belonging to Tenant B |
| Resolve/connect | Which addresses does the host resolve to, and where will the connection go? | A DNS name may return multiple IPv4/IPv6 addresses |
| Sink protection | Could the value be interpreted as code/instructions? | Hosts entering SQL must be bound; when rendered into HTML, encode |

A host that canonicalizes successfully **is not automatically authorized for use**. `attacker.example` can be a completely valid DNS name yet lie outside the allowlist. Likewise, an allowlisted host does not guarantee the destination server or current DNS resolution is safe in an SSRF-exposed feature.

DNS resolution depends on environment and timing. Two distinct hosts can resolve to the same IP via CDNs, CNAMEs, or network topology; therefore **never replace hostname comparison with IP comparison after a single DNS lookup** when the contract specifies “only designated domains.”

## 6. Designing an Ingress Canonical Host Policy

For a service serving only `app.example.com` and `api.example.com`, the contract should specify:

1. Public hosts allowed in each environment.
2. Whether trailing dots, Unicode hosts, IP literals, explicit ports, and subdomains are permitted.
3. Which proxies are trusted and which forwarded headers are overwritten or honored.
4. What the host is used for: routing, generating absolute URLs, tenant selection, origin checks, or outbound connections.
5. Error handling on invalid hosts: return a clear error (usually HTTP 400 or gateway rejection); never silently fall back to an unintended default tenant/target.
6. Whether the application and proxy share normalization rules, and which value logging and caching key off.

**For links in emails, callbacks, and security notifications**, prefer taking the base URL from managed deployment configuration rather than building URLs from the request's host. A host allowlist at ingress serves as an additional layer preventing requests with arbitrary Hosts from reaching deep application logic.

### Framework Pattern Supporting TrustedHost

Starlette/FastAPI example:

```python
from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI()
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["app.example.com", "api.example.com"]
)

PUBLIC_BASE_URL = "https://app.example.com"  # Trusted configuration.
```

Middleware validates hosts according to the framework's rules, reducing the risk of accepting arbitrary `Host` headers. You must **test actual behavior** for ports, trailing dots, Unicode, proxy headers, and the deployed framework version; an allowlist alone does not resolve gateway discrepancies or misplaced trust in `X-Forwarded-Host`.

In other frameworks, use equivalent trusted-host features such as Django's `ALLOWED_HOSTS` instead of writing an HTTP Host parser manually.

## 7. Example Canonicalization Function for Pure DNS Hosts

The Python snippet below illustrates **a narrow contract**: accepting only a **DNS hostname**, rejecting full URLs, `host:port`, IPv4/IPv6, userinfo, or paths. It allows at most one trailing dot and converts Unicode names to A-labels using the external `idna` library (whose version should be pinned and tested).

```python
import idna

def canonical_dns_host(raw: str) -> str:
    if not isinstance(raw, str) or not raw:
        raise ValueError("Missing DNS host")

    if raw != raw.strip():
        raise ValueError("Whitespace around host is forbidden")

    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in raw):
        raise ValueError("Control character in host")

    # Specific policy: allow at most one trailing dot.
    host = raw[:-1] if raw.endswith(".") else raw
    if not host or host.startswith(".") or host.endswith("."):
        raise ValueError("Invalid dot placement")

    # Accept *hostname* only; do not split authorities or URLs here.
    if any(char in host for char in "/\\:@?#[]%"):
        raise ValueError("Expected a DNS hostname only")

    try:
        # IDNA2008 with UTS #46 mapping per application policy.
        ascii_host = idna.encode(
            host,
            uts46=True,
            std3_rules=True
        ).decode("ascii").lower()
    except idna.IDNAError as error:
        raise ValueError("Invalid internationalized hostname") from error

    if len(ascii_host) > 253 or "." not in ascii_host:
        raise ValueError("Host outside this application's DNS policy")

    return ascii_host

ALLOWED_HOSTS = {"app.example.com", "api.example.com"}

def is_allowed_dns_host(parsed_hostname: str) -> bool:
    return canonical_dns_host(parsed_hostname) in ALLOWED_HOSTS
```

Examples:

| Input to `canonical_dns_host` | Result Under Example Policy |
|---|---|
| `"API.Example.COM"` | `"api.example.com"` |
| `"api.example.com."` | `"api.example.com"` |
| `"api.example.com.."` | Rejected |
| `"bücher.example"` | `"xn--bcher-kva.example"` |
| `"api.example.com:443"` | Rejected: authority with port, not a pure hostname |
| `"https://api.example.com/"` | Rejected: full URL; must parse first |
| `"api.example.com/path"` | Rejected |
| `"127.0.0.1"` | May form a syntactically valid hostname yet **is not in the allowlist** above |

This illustrative function is **not a complete URL or Host header parser**; it does not verify proxy provenance, handle all IP addresses, or make SSRF decisions. Callers must first extract the hostname accurately using a trusted HTTP/URL parser and handle scheme/port separately.

If the application needs to serve single-label internal hostnames (such as `localhost`) or other IDN rules, adjust the contract deliberately. Never relax constraints to “pass” a malformed input without evaluating its security impact.

## 8. Comparing Hosts in User-Supplied URLs

A webhook service, URL previewer, document fetcher, or endpoint checker may receive URLs from external callers. Here, a **URL parser** must separate scheme/authority before canonicalizing the host.

Illustrative example using Python's `urllib.parse`, requiring connections only to a designated HTTPS service:

```python
from urllib.parse import urlsplit

TRUSTED_DOCS_HOST = "docs.partner.example"

def validate_docs_url(raw_url: str):
    if not isinstance(raw_url, str) or not raw_url:
        raise ValueError("Missing URL")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw_url):
        raise ValueError("Control character in URL")

    try:
        parts = urlsplit(raw_url)
        # Accessing .port can raise ValueError on invalid ports.
        port = parts.port
    except ValueError as error:
        raise ValueError("Malformed URL") from error

    if parts.scheme != "https" or not parts.netloc:
        raise ValueError("HTTPS URL required")
    if parts.username is not None or parts.password is not None:
        raise ValueError("URL userinfo is forbidden")
    if parts.fragment:
        raise ValueError("URL fragment is not accepted")
    if port not in (None, 443):
        raise ValueError("Unexpected HTTPS port")

    host = canonical_dns_host(parts.hostname or "")
    if host != TRUSTED_DOCS_HOST:
        raise ValueError("URL host is not allowed")

    return parts  # Structural validation step prior to connecting.
```

**Important limitation:** confirming the URL has the right host and port is insufficient to build an SSRF-safe HTTP fetcher across all environments. You must also handle redirects, DNS resolution, internal IP ranges, metadata service IPs, IPv4/IPv6, outbound proxies, and DNS changes between check and connection. When a feature only talks to a fixed partner, **configuring a fixed server-side endpoint** and enforcing egress controls is clearer and easier to audit than accepting arbitrary URLs.

Common comparison mistakes:

```python
# Dangerous: prefix check on the entire URL.
if url.startswith("https://trusted.example"):
    pass  # Can falsely accept another host starting with the same string.

# Dangerous: suffix check does not enforce subdomain label boundaries.
if hostname.endswith("example.com"):
    pass  # Can falsely accept evil-example.com.
```

If a policy allows an entire subdomain tree, at minimum check **label boundaries**:

```python
host = canonical_dns_host(parsed_hostname)
ok = host == "example.com" or host.endswith(".example.com")
```

Even this expression is only suitable when **every subdomain in scope is genuinely trusted**. If customers or third parties can create subdomains, use a specific host allowlist and ownership authorization instead of trusting the entire domain tree.

## 9. Canonical Host and SSRF

**Server-Side Request Forgery (SSRF)** occurs when external data causes the server to send requests to destinations outside authorized scope. Canonical host checks help, yet are only one layer.

Risks can arise through:

- URLs with userinfo misleading readers about the host.
- Unicode/IDNA hosts or IPv4/IPv6 representations parsed differently across layers.
- Redirects from an allowed host to a disallowed target.
- DNS rebinding or DNS records changing between validation and connection.
- Outbound proxies or internal DNS enabling connections to private networks despite public-looking hostnames.
- Unrestricted ports reaching other services on the same host.

An SSRF-resistant pipeline must verify **scheme, canonical host, port, actual connected IP, and every redirect**, while enforcing network-layer egress policies. Disable redirects if unnecessary. When redirects must be allowed, re-validate the new target URL at each hop and limit redirect count. IP and connection policies must cover both IPv4 and IPv6 at actual DNS resolution time; avoid validating once and letting an HTTP client choose a different target.

This connects to the injection prevention module because untrusted data is used to control **server-side network actions**. However, SSRF is a distinct vulnerability class: a canonical host does not by itself turn it into SQL/OS injection.

## 10. Host Header Injection, Cache Poisoning, and Tenant Misrouting

### 10.1. Cache and Origin Inconsistency

Suppose a CDN computes its cache key from one `Host` representation, while the backend builds response content from a client-supplied `X-Forwarded-Host`. If the two layers trust different hosts, a response can be cached under a key that does not match its content.

Safer options include:

- Validate `Host` right at the edge/gateway before forwarding requests to the app.
- Strip/overwrite client-sent forwarded headers; trust only explicitly configured proxies.
- Ensure cache keys, routing, and generated URLs use the same trusted host source and canonicalization policy.
- Avoid caching responses containing private data, tokens, or identity-dependent content without strict policies.

Canonical host helps **reduce representation discrepancies**, but does not replace cache policies and header controls.

### 10.2. Tenant Routing via Subdomain

A multi-tenant system may use `{tenant}.app.example.com`. Host-based routing is safe only when:

1. Hosts are parsed/canonicalized using one consistent rule.
2. Only the exact suffix `.app.example.com` is accepted along label boundaries.
3. The tenant portion is validated per contract and mapped to an actually existing tenant.
4. Users are authorized for that tenant after authentication.
5. Forwarded hosts or arbitrary hosts cannot override tenant identity.

For example, `tenant.app.example.com.evil.test` does not belong to `app.example.com`. Nor does a valid `tenant` string by itself prove permission to access that tenant.

### 10.3. Redirecting to the Canonical Host

An application may redirect `www.example.com` to `app.example.com`. Redirect only from **configured, trusted aliases**; never reflect an arbitrary `Host` into the redirect target.

```text
Allowed alias:  www.example.com  -> https://app.example.com/
Unknown host:   invalid.example  -> rejected per policy
```

When preserving paths/queries in redirects, use a safe URL builder rather than arbitrary string concatenation that could let path data alter URL structure. Check interactions with HSTS, cookie domains, and page canonical links.

## 11. Relating Canonical Host to Other Injection Types

Hosts are commonly abused in links, redirects, caches, or SSRF. They can also become **injection input** if the application feeds the host value into another interpreter.

| Sink | Unsafe Pattern | Proper Defense |
|---|---|---|
| **SQL** | Concatenating `Host` or tenant host into `WHERE domain = '...'` | Bind parameters; retrieve tenant ID after validation/authorization |
| **NoSQL** | Passing request host directly into arbitrary filter objects or operators | Server builds filter structure; pass canonical hostname strictly as a value |
| **OS command** | Running `ping`, `nslookup`, or `curl` via shell string concatenated with hostname | Dedicated network APIs or structured executable/argv; control flags and targets |
| **LDAP** | Concatenating domain name into LDAP filter/DN | Escape for exact filter or DN grammar; use dedicated APIs |
| **XPath** | Concatenating hostname into an XPath expression selecting XML config | Bind XPath variables; application controls expressions |
| **Template** | Turning host into a user-controlled template name/source | Allowlist templates and pass host strictly as data |
| **XSS** | Inserting unencoded hostname into HTML, JS, attributes, or error pages | Contextual output encoding; DOM `textContent`; validate URL scheme/target |
| **Prompt injection** | Host or content fetched from arbitrary host causes agent to alter policy/tools | Treat external data as low-trust source; enforce tool, permission, and action controls server-side |

SQL example:

```python
# Wrong: hostname mixed directly into SQL syntax.
sql = "SELECT tenant_id FROM domains WHERE hostname = '" + host + "'"

# Right: after canonicalization/validation, hostname remains data.
row = db.execute(
    "SELECT tenant_id FROM domains WHERE hostname = ?",
    (canonical_host,)
).fetchone()
```

Binding does not replace checking the tenant and the caller's permissions. For dynamic SQL identifiers (table names, column names), placeholders cannot represent column names; map from an allowlisted choice to a server-managed identifier.

DOM example:

```javascript
// Do not interpret hostnames from logs/metadata as HTML.
document.getElementById("requested-host").textContent = hostValue;
```

If a host must be placed inside a URL in HTML, build the URL from a **trusted base/scheme/host** and context-encode properly rather than assigning an arbitrary string to `href`.

**Prompt injection:** a valid URL/host does not prove the page content fetched from it is trustworthy. Web/RAG data read by an agent must remain data; tool privileges and execution policies must be verified independently on the server. No canonical host function protects all LLM behavior.

## 12. Mistakes in Confusing Hosts with Connection Targets

The same canonical host can map to multiple IP addresses via DNS load balancing, CDNs, or failover; conversely, multiple hosts can share one IP. Distinguish these purposes:

**Virtual hosting:** HTTP `Host` and TLS SNI identify the service/website; they can differ depending on configuration, so verify against deployment expectations. Never treat an SNI or IP as authorization for arbitrary `Host` headers.

**Certificate verification:** TLS certificate verification uses the connection hostname per TLS library rules; never replace it with ad-hoc string matching or disable hostname verification to accept an unfamiliar URL.

**Origin and CORS:** an origin consists of scheme, host, and port. CORS `Origin` checks must follow origin contracts and framework mechanisms; checking only host or string suffixes is insufficient. CORS also never replaces server-side API authorization.

**Cookie domain:** host-only cookies and cookies with a `Domain` attribute have different scopes. Do not arbitrarily derive `Set-Cookie Domain` from the `Host` header; use configured domains and appropriate flags (`Secure`, `HttpOnly`, `SameSite`).

**Absolute URLs in emails/APIs:** generate from a fixed configured public origin rather than letting the current request dictate the hostname. For customer-registered callbacks, establish separate verification workflows and allowlists.

## 13. Safe Host-Handling Workflow by Function

Recommended workflow:

1. **Identify the purpose.** Is the app validating an inbound HTTP `Host`, comparing origins, routing tenants, generating absolute URLs, or fetching an outbound URL? Each purpose has a distinct policy.
2. **Select the trusted source.** For public links, use a configured base URL; for inbound `Host`, define trusted proxies; for outbound URLs, check who supplied the value.
3. **Parse with standard APIs.** Separate scheme, authority, hostname, and port. Reject userinfo, malformed syntax, or disallowed components per contract.
4. **Canonicalize by policy.** Standardize casing/IDNA, trailing dots, IP literals, ports, and percent encoding; never decode or repair ambiguous strings silently.
5. **Validate on the normalized representation.** Match exact host/origin against an allowlist; if subdomains are permitted, check label boundaries and domain ownership.
6. **Authorize and control resources.** Bind the host to the right tenant or resource identity; for outbound SSRF, enforce DNS, IP/redirect, and egress controls.
7. **Defend at sinks.** Hosts remain data: bind queries, avoid shell concatenation, encode HTML, and constrain templates and tool actions.
8. **Observe and test.** Log validated hosts safely with limits and without leaking secrets; monitor unfamiliar hosts, proxy/backend conflicts, and redirect/cache anomalies.

Never “sanitize” an arbitrary `Host` into a valid-looking name and blindly accept the result. Canonicalization must precede **the allow/reject decision**, never fabricate authorization for an unapproved domain.

## 14. Canonical Host Test Matrix

When testing, separate at least two groups: **canonicalization functions** and **real HTTP flows** through the actual proxy/gateway/router. Expected results should match the contract; “accept” rows below illustrate a system **choosing a permissive policy**, not mandatory rules for every environment.

| Input / Condition | Test Expectation |
|---|---|
| `APP.Example.COM` | Canonical DNS host becomes `app.example.com` |
| `app.example.com.` | Strip one trailing dot **if** policy specifies it; or reject explicitly |
| `app.example.com..` | Reject invalid form per policy |
| `bücher.example` and `xn--bcher-kva.example` | IDNA comparison result matches the chosen policy |
| Visually confusable Unicode domain | Must not pass allowlist merely for “looking like” a valid host |
| `evil-example.com` | Rejected when policy permits only `example.com` and true subdomains |
| `api.example.com.evil.test` | Rejected if allowlist contains only `api.example.com` |
| `api.example.com:8443` | Disallowed for port 443 when contract requires HTTPS 443 only |
| `https://trusted.example@other.example/` | Parser identifies real host `other.example` and policy rejects it |
| IPv4 and IPv6 literals | Accepted/rejected per policy; distinguish IPv6 brackets in authority |
| URL with percent encoding or unusual separators | Proxy and app make the same decision or reject |
| Host missing from allowlist | Rejected before generating links, selecting tenants, or caching |
| Conflicting `Host` and `:authority` | Handled per protocol/configuration, never trusting one arbitrarily |
| Client-sent `X-Forwarded-Host` | Cannot override trusted proxy configuration |
| Multiple `Host` headers in HTTP/1.1 | Request is not interpreted ambiguously |
| Valid host but wrong tenant for user | Cross-tenant data access denied |
| Valid URL redirecting to another host | Does not automatically follow redirects to disallowed targets |
| Valid DNS host resolving to blocked network | Outbound egress policy blocks unauthorized connection |
| Error page reflecting `Host` | Host renders strictly as data, never creating client-controlled HTML/JS |
| Reset link generated in email | Domain always comes from configured public base URL |
| CDN and backend normalize `Host` differently | Does not produce inconsistent cache keys or content |

### Recommended Test Groups

**Unit tests:** canonical host across casing, trailing dots, IDNA, IP literals, ports, and malformed syntax; always assert exact inputs and outputs.

**Integration tests:** router/framework with trusted-host middleware, origin/tenant validation, parameterized DB queries, and link generation independent of arbitrary `Host` headers.

**End-to-end tests:** through actual HTTP/1.1, HTTP/2, CDN/proxy configs; test conflicting headers, spoofed forwarded hosts, aliases, redirects, and caches.

**Security regression tests:** a syntactically valid host outside the allowlist must never generate reset links, select tenants, create sensitive cache entries, invoke shells, or make the server fetch unauthorized URLs.

Even when a proxy rejects requests before the app sees them, still test internal APIs and data paths from jobs/queues; other sources can feed hostnames into sinks without passing through HTTP ingress.

## 15. Case Study: Host Injection on a Password Reset Page

**Context.** A service serves `app.example.com`. The controller builds reset links from `req.headers.host` and emails them to user accounts.

**Problem.** A request carrying an unvalidated `Host` can change the domain inside the link. If the email contains a valid token, the recipient risks visiting the wrong host. Data flow:

```text
HTTP Host header (client-controlled)
          |
          v
Controller builds absolute URL
          |
          v
Email template -> reset link
          |
          v
Recipient clicks the host in the link
```

**Layered remediation:**

1. Set `PUBLIC_BASE_URL = https://app.example.com` in controlled configuration and use it consistently for link generation.
2. Reject `Host` values outside the public hostname set at both the proxy and application middleware.
3. Configure trusted proxy headers and never trust client-supplied `X-Forwarded-Host`.
4. Enforce token expiration, single use, account binding, and anti-abuse controls.
5. Test unfamiliar Hosts, aliases, casing, trailing dots, HTTP/2 `:authority`, and real email delivery in a test environment.
6. Audit all other features generating absolute URLs: account verification, callbacks, sitemaps, canonical URLs, and invitations.

Fixing the reset link alone may be insufficient if the same `Host`-building pattern appears in redirects, caching, or multi-tenant routing. Centralize the **public base URL source** in shared configuration so every feature follows one policy.

## 16. Common Misconceptions

### “Lowercasing the host makes it safe”

Lowercasing only normalizes DNS name casing. A lowercased unfamiliar host is still an unfamiliar host. Parse properly, enforce IDNA/IP/port policies, and check against an allowlist.

### “Checking string suffix alone is enough”

`endsWith("example.com")` also matches `evil-example.com`. If subdomains are allowed, verify label boundaries and understand subdomain ownership. Exact-host policies are generally easier to control.

### “An HTTPS connection already validates the Host header”

TLS authenticates the target against the name used for connection setup and TLS policy, not whether every `Host` or forwarded host read by the app is authorized to control base URLs, tenants, or callbacks.

### “Just split on a colon to strip the port before comparing”

IPv6 literals contain colons, and ports appear separately after the closing bracket. Use an authority parser following specifications; never split an ambiguous string manually.

### “All hosts resolving to the same IP are equivalent”

Same IP does not mean same website, origin, tenant, or privileges; virtual hosting and CDNs serve many hosts per IP. Compare under hostname/origin policy, combined with separate DNS/IP policies for outbound requests.

### “Using the request Host for absolute URLs is convenient”

Client-controlled hosts can corrupt reset links, callbacks, canonical URLs, redirects, or caches. Use configured base URLs or validate hosts explicitly within clear scope.

### “A hostname allowlist alone stops SSRF”

Redirects, DNS resolution, ports, private/internal IPs, proxies, and DNS changes between steps still matter. Enforce network and actual connection controls, not hostname strings alone.

### “Once canonicalized, SQL/HTML/shell defenses are unnecessary”

Canonicalization is not prepared statements, output encoding, or safe process APIs. When hostnames reach those sinks, keep data separated from syntax.

## 17. Implementation and Review Checklist

- [ ] Identified whether hosts are used for routing, URL generation, tenant selection, origin checks, or outbound fetches.
- [ ] Accurately parsed scheme, authority, hostname, and port; avoided slicing URLs or `Host` via delimiter tricks.
- [ ] Defined explicit policies for DNS casing, trailing dots, IDNA/UTS #46, IPv4/IPv6, and ports.
- [ ] Validated post-canonicalization hosts against an allowlist, preferring exact hosts.
- [ ] Trusted forwarded hosts only from configured proxies; proxies strip/overwrite client-sent headers.
- [ ] Gateway, web server, framework, cache, and authorization agree on hostname/origin identification.
- [ ] Reset links, emails, callbacks, and critical absolute URLs use configured public base URLs.
- [ ] When routing tenants by host, verified tenant existence and caller permissions.
- [ ] When fetching URLs by host, enforced scheme, port, DNS/IP, redirect, egress, and timeout controls.
- [ ] Avoided concatenating hosts into SQL/NoSQL, commands, LDAP/XPath, templates, or HTML as executable syntax.
- [ ] Applied contextual output encoding; AI/LLM tools receive no privileges from hostnames or external pages.
- [ ] Tested casing, IDN, trailing dots, encoded/ambiguous inputs, `Host`/`:authority`, forwarded headers, proxies, and caches.
- [ ] Tested in a production-equivalent environment with secret-safe logging and monitoring for unfamiliar hosts.

## 18. Conclusion

**Canonical host** is the standard representation chosen by a system to bring **hostname comparison under one consistent rule**. Domain names can vary in casing, IDNA form, or trailing dots; authorities also include ports, IPv6 literals, and additional syntax fields. Canonicalization must fit the intended usage and stay consistent across parsers, proxies, routing, and backend services.

In injection prevention, host normalization is a **pre-trust-check step**, not an authorization grant. After parsing/canonicalizing, systems must validate hosts/origins against allowlists, verify resource permissions, use trusted base URLs for links, constrain connection targets for SSRF, and defend every sink where hosts enter SQL, shells, HTML, templates, or AI tools. Behavior at **the actual sink and destination** determines security.
