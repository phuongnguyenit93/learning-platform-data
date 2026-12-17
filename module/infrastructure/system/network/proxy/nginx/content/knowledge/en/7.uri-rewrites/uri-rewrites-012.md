# Validating Encoded Paths and Preventing Arbitrary Redirects

## 1. Objectives and real-world scenarios

In the **URI and rewrite** chapter of the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy: receiving client requests, selecting `server`/`location`, routing to `upstream`, optionally rewriting URIs, returning redirects, and enforcing TLS/HTTPS, caching, logging, access control, or rate-limiting policies. These operations depend on accurately knowing **which path is being inspected** and **which target the browser will actually visit**.

Consider two common features:

- `GET /files/report-2026`: Nginx forwards a document download request to the backend; the system must ensure clients cannot use encoded variations of `/`, `.`, `..`, or special characters to reach resources outside the allowed scope.
- `GET /go?to=dashboard`: Nginx redirects users to a page after login; the system must prevent the `to` argument from being swapped to `https://attacker.example/` or `//attacker.example/` so browsers are not sent to an attacker-chosen external website.

These two risk classes are related: **paths and URLs are untrusted input**, which can be decoded, normalized, concatenated, or re-interpreted across different tiers. Naive string checks easily miss how later layers interpret them.

After this lesson, you will:

1. Distinguish the original request URI, normalized URI, and URI sent to upstream in Nginx.
2. Recognize percent-encoding, encoded slashes, dot-segments, double-encoding, and normalization discrepancies across multiple hops.
3. Design path allowlists matching the API contract instead of merely "blocking suspicious substrings."
4. Understand **open redirects**, and audit redirects coming from `return`, `rewrite`, upstreams, and `Location` headers.
5. Write illustrative configurations accepting only identifier-style file paths and redirecting via a **fixed target table**.
6. Use `curl --path-as-is`, `curl -i`, Nginx logs, and backend checks to prove valid cases succeed while dangerous cases are rejected.

> **Example scope:** Domain names `*.example.test`, address `127.0.0.1`, and ports 8080/8081 are solely for practice. Configuration snippets illustrate specific policies; real-world security policies must also be tested alongside applications, CDNs/load balancers, and other proxies. Do not deploy intentionally vulnerable snippets in production.

## 2. Three views of a URI along the request path

An HTTP request passes through multiple parsers:

```mermaid
flowchart LR
    A["Client: request target sent"] --> B["Nginx: parse and normalize URI"]
    B --> C["Select server/location, rewrite, and proxy_pass"]
    C --> D["Upstream: HTTP router / framework"]
    D --> E["Application: map resource and check permissions"]
    D --> F["Response 3xx + Location (if redirect)"]
    F --> G["Client: resolve URL and visit target"]
```

In Nginx HTTP, key variables carry distinct meanings:

| Variable/component | Operational meaning | Remember |
| --- | --- | --- |
| `$request_uri` | Original request URI received by Nginx, **may include query string** | Usually keeps original percent-encoding; does not become the new URI during internal rewrites |
| `$uri` / `$document_uri` | Current normalized URI | Can change when Nginx performs rewrites/internal redirects; excludes query string |
| `$args` / `$query_string` | Current query string of the request | Distinct from path; query data still requires validation |
| `$arg_to`, `$arg_next` | Values of corresponding query arguments | Client-controlled input, not verified redirect targets |
| `location` | Configuration block chosen by Nginx's URI matching rules | Nginx uses the **normalized URI** for location matching |
| `proxy_pass` | Specifies the backend and how the URI is passed to it | Presence/absence of a URI part in the directive yields different outcomes |

For normal paths, Nginx normalizes the URI for `location` matching, including decoding applicable `%XX` sequences, resolving `.`/`..` segments, and, by default, merging consecutive `/` characters. However, the **URI sent to the backend is not always identical to `$uri`**.

Illustrative example:

```text
Client sends:
GET /files/a%2Fb?download=1 HTTP/1.1

$request_uri  ≈ /files/a%2Fb?download=1   (original requested form)
$uri          ≈ /files/a/b               (normalized for location selection)
$args         ≈ download=1
```

The `≈` symbol stresses that this shows typical interpretation, not a guarantee every version/module handles all malformed URIs identically. If Nginx or the HTTP parser rejects a malformed request prior to routing, these variables do not populate in normal flow.

### 2.1. `proxy_pass` changes how the backend sees the path

These two configurations **are not equivalent**:

```nginx
# Case A: proxy_pass WITHOUT URI after upstream address
location /files/ {
    proxy_pass http://127.0.0.1:9000;
}
```

When handling an un-rewritten original request, Nginx generally forwards the original request URI as sent by the client. Path `/files/a%2Fb` can be forwarded upstream with `%2F` intact. The backend might decode it into `/files/a/b`.

```nginx
# Case B: proxy_pass WITH a URI component of /
location /files/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

In form B, Nginx replaces the normalized URI prefix matching `location /files/` with `/`. Request `/files/a%2Fb` can become `/a/b` at the backend. URI replacement rules also depend on `location` type and any `rewrite` or variables in `proxy_pass`; do not apply a single formula to all cases.

**Security consequence:** an authorization policy in Nginx may inspect the normalized URI, while the application checks or decodes the URI received from upstream differently. Design must align on a single "canonical resource identity" and enforce authorization where the resource is accessed—especially on download endpoints, object storage, file servers, and admin routes.

## 3. Percent-encoding and multiple representations of one path

In URIs, characters can be represented via percent-encoding: `%` followed by two hex digits. For instance, `%2F` represents `/` (ASCII), and `%2E` is dot `.`. Hex digits can be uppercase or lowercase.

| Representation | After one percent-decoding pass | Risk under inconsistent handling |
| --- | --- | --- |
| `%2F` or `%2f` | `/` | Turns data inside one segment into a path separator |
| `%2E` | `.` | Can combine to form `.` or `..` |
| `%2E%2E` | `..` | Can become a parent-directory traversal segment |
| `%5C` | `\` | Some platforms/apps treat backslash as a path separator |
| `%25` | `%` | Can form new percent-encoded sequences if another tier decodes again |
| `%3F` | `?` | Can confuse another parser about the path/query boundary |
| `%23` | `#` | If re-parsed as a new URL, can act as a fragment delimiter |
| `%00` | NUL | Can break string handling in some libraries/systems |
| `%0D%0A` | CRLF | Must be handled safely to avoid header/log/URL discrepancies |

Example of **double-encoding**:

```text
Client sends:             /files/%252e%252e%252fsecret
After 1st decode pass:    /files/%2e%2e%2fsecret
After 2nd decode pass:    /files/../secret
```

If Nginx, the app, and storage layers each auto-decode, the final value can differ from what an earlier layer checked. Do not infer every such request is always exploitable; many parsers normalize or reject early. What must be verified is **whether all hops agree on the same path identity**.

### 3.1. Dot-segments, double slashes, and backslashes

The following paths differ as raw strings yet can yield related normalized paths or resource lookups:

```text
/files/../private
/files/%2e%2e/private
/files/%2E%2E%2Fprivate
/files/a%2Fb
/files//a
/files/a%5Cb
/files/%252e%252e%252fprivate
```

With paths containing `..`, Nginx may normalize out of `/files/` or reject anomalous requests. In another application, OS path joining (like `path.join(base, userInput)`) has its own behavior. Never treat matching `location /files/` as final proof that the backend can only access resources inside `/files/`.

**Proper layered defense** usually includes:

- Define the exact URI format an endpoint accepts: opaque identifier, filename, or hierarchical path?
- Normalize/decode once consistently, avoiding uncontrolled multi-pass decoding across layers.
- Validate input after normalization, rejecting ambiguous encodings if the endpoint contract does not need them.
- When accessing real files, the backend must perform safe resource mapping, verify the resolved path remains inside the allowed root, and enforce per-user/per-resource authorization.
- If a CDN, API Gateway, Ingress Controller, Service Mesh, Nginx, and app are present, test the exact request across **the entire chain**, since each layer may parse paths differently.

### 3.2. URL fragments do not arrive at Nginx as path/query

The `#` character in client URLs denotes a fragment; browsers **do not send fragments** in HTTP request targets. For example, `https://app.example.test/files/a#secret` normally sends only `/files/a` to the server. Thus, never rely on fragments for server-validated data, and do not confuse `%23` inside a path with an actual client-parsed URL fragment.

## 4. Vulnerability patterns from inconsistent path checks

### 4.1. Prefix-based policy bypass

Suppose a proxy enforces policies for `/public/` and `/admin/`, while the backend decodes paths itself after the proxy routes the request. If the proxy checks one URI version while the backend interprets another, attackers may try equivalent encodings to reach protected endpoints.

This is a **path normalization mismatch**; actual behavior depends on Nginx, `proxy_pass` setup, upstream proxies, app, and framework. The fix is not merely a regex blocking `..`, but **ensuring the backend always authenticates and authorizes the real target resource**, regardless of how the proxy inspects URLs.

### 4.2. Directory traversal when mapping to files

If an application concatenates a user-controlled path string onto a base directory and opens the file without confining the resolved result inside the permitted folder, `../` sequences after normalization can escape the data directory.

Flawed logic example (pseudocode):

```text
filePath = publicDirectory + "/" + requestPath
return readFile(filePath)
```

A safer architecture is: the client sends a **document ID** under a strict contract; the backend looks up metadata for that ID, checks download permissions, and maps to a registered file. If dynamic paths are unavoidable, the backend must normalize per OS rules, enforce safe root containment, handle symlinks, and guard against TOCTOU path changes.

**Adding `try_files`, `root`, or `alias` in Nginx does not replace backend permission checks.** With `alias`, watch matching trailing slashes on `location` and target path; mismatched prefixes can cause unintended filesystem mapping.

### 4.3. Double decoding bypassing string blocklists

A rule like "if request contains `../`, block it" misses equivalent forms:

```text
Original string:          /files/%2e%2e%2fsecret
Contains "../"? No        -> naive check may let it pass
After decoding:           /files/../secret
```

Similarly, blocking `%2e` misses `%252e` where two decode passes occur. Trying to enumerate every forbidden encoding never fixes the root issue. Far better is **defining the exact accepted syntax** and handling it uniformly end-to-end.

## 5. Designing a URI contract with an allowlist

Instead of parsing every possible path syntax on the Internet, for simple endpoints define the **permitted form**, e.g.:

```text
GET /files/{document_id}

document_id consists only of:
  A-Z, a-z, 0-9, underscore "_", and hyphen "-"
No queries allowed on this illustrative endpoint.
No "/" or "." allowed inside document_id.
No percent-encoding accepted in the input path of this endpoint.
```

Valid requests:

```text
/files/report-2026
/files/invoice_123
/files/ABC123
```

Rejected requests under this contract:

```text
/files/../private
/files/%2e%2e/private
/files/report%2F2026
/files/%252e%252e%252fsecret
/files/report.pdf
/files/report-2026?download=1
/%66iles/report-2026
```

Rejecting `report.pdf` or queries here is a **deliberate choice of the illustrative contract**, not because every dotted filename or query is unsafe. If your app needs filenames, Unicode, or queries, redesign the contract and validation accordingly, and test equivalent encodings.

### 5.1. Validating the original request target at the edge

Nginx lets you inspect `$request_uri` before proxying to the backend. An illustrative test configuration:

```nginx
# Placed inside http { ... }.
map $request_uri $download_uri_allowed {
    default 0;

    # Accept only "/files/" + ID of letters, digits, "_", or "-".
    # Reject %, extra /, dots, or queries.
    ~^/files/[A-Za-z0-9_-]+$ 1;
}

upstream file_backend {
    server 127.0.0.1:9000;
}

server {
    listen 8080;
    server_name download.example.test;

    # Use "if" solely for return in server context.
    # Inspect the entire request target before route selection.
    if ($download_uri_allowed = 0) {
        return 400;
    }

    location /files/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://file_backend;
    }
}
```

Role of each component:

1. `map` must reside in the `http` context; it yields `1` when the entire `$request_uri` matches the regex, otherwise `0`.
2. The regex uses `^` and `$` to force a **full-string match**: requests with `?query`, `%XX`, extra slashes, dots, or encoded prefixes are rejected in this example.
3. `if` in `server` is used solely with `return 400;`, avoiding complex `if` blocks with side effects; here it serves only for early rejection.
4. `location /files/` receives valid requests and forwards the original request target to the backend via `proxy_pass` without a URI component.
5. The backend must **still** authenticate the user, resolve the document ID, verify permissions, and safely access the file.

This illustrative config serves a dedicated hostname/port for the file-download API. If the same `server` also hosts `/health`, `/metrics`, or other routes, the server-level condition must be adapted so it does not block them; do not copy this rule verbatim into a multi-purpose virtual host without checking all routes.

**Do not rely on writing lists of individual "malicious" strings.** The rule above allows only paths conforming to the contract; thus `%2f`, `%2F`, `%252f`, and `/%2e` are all rejected without maintaining separate regex patterns for each variant.

### 5.2. If an endpoint needs hierarchical paths

For example, `/images/2026/12/banner.png` is a valid URI in many apps and does not fit the ID regex above. When hierarchical paths are required:

1. Specify valid character sets, lengths, and segment counts.
2. Define handling for percent-encoding, Unicode, and path separators.
3. Normalize consistently; reject inputs that cause ambiguity across tiers unless business logic requires them.
4. Ensure authorization logic operates on the **exact same resource identity** as file-serving logic.
5. Verify the final resolved file resides inside the allowed root, accounting for symlinks and concurrent file modifications.
6. Test overlapping variants (double slashes, dot-segments, multi-layer encoding) across proxy and backend.

Prefer URLs with **opaque IDs** instead of client-supplied filesystem paths whenever the application does not truly require directory trees.

## 6. Open redirect: redirecting to client-chosen destinations

An **open redirect** occurs when an application/proxy returns an HTTP redirect causing the browser to visit an unpermitted URL controlled by the caller. For example, an attacker sends a link on a trusted domain that sends victims to a spoofed external website.

A typical redirect response:

```http
HTTP/1.1 302 Found
Location: https://attacker.example/phishing
```

The browser resolves `Location` and may send a new request to that destination. In login/OAuth, SSO, payment flows, or email links, open redirects can assist phishing, leak URL data, or undermine redirect URI constraints. Impact depends on context; the redirect alone does not grant access to protected resources.

### 6.1. Unsafe configuration: using query parameters directly

```nginx
# DO NOT USE: client-supplied redirect destination.
location = /go {
    return 302 $arg_next;
}
```

A client can call:

```text
/go?next=https://attacker.example/phishing
```

If the configuration builds `Location` from that variable, clients can be redirected to an external domain. There is no basis to treat `$arg_next` as trustworthy merely because it sits in the query of an internal path.

Beyond absolute URLs `https://...`, be aware of these variants:

| Client-supplied value | Why be cautious |
| --- | --- |
| `https://attacker.example/a` | Absolute URL outside permitted domains |
| `http://attacker.example/a` | Downgrades to unencrypted HTTP and changes origin |
| `//attacker.example/a` | Scheme-relative URL; browsers can switch to an external host |
| `\\attacker.example\a` | Backslashes may be treated as slashes by some URL parsers in certain contexts |
| `%2F%2Fattacker.example` | Can become `//attacker.example` after a decode pass in another tier |
| `https://trusted.example.test.attacker.example/` | Starts with a trusted-looking string while the real host differs |
| `https://trusted.example.test@attacker.example/` | Before `@` is userinfo; the target host is still `attacker.example` |
| `https://attacker.example#trusted.example.test` | Text after `#` is a fragment, not changing the target host |
| `javascript:...` or unexpected schemes | Must not be accepted as a redirect target; client handling depends on context |

Not every string is accepted identically by Nginx or browsers. Testing must verify the **final target after client URL resolution**, not merely raw string comparison on the parameter.

### 6.2. Uncontrolled use of `$host` or `X-Forwarded-Host`

The config below also warrants scrutiny:

```nginx
# RISK: hostname in redirect may depend on untrusted input.
return 301 https://$host$request_uri;
```

In situations where a virtual host acts as the default or accepts multiple domains, `$host` can reflect a client-sent hostname. An attacker can send an arbitrary `Host` to make the system emit an unintended redirect URL. `$http_host` and `X-Forwarded-Host` headers demand even stricter trusted-source and validation rules.

**Recommendation:** when redirecting to a canonical domain, use a **fixed, system-managed hostname**:

```nginx
# Target with fixed origin, never taking hostname from the request.
location = /old-login {
    return 301 https://app.example.test/login;
}
```

If redirecting across multiple genuinely valid hosts is needed, enforce a strict domain/origin allowlist owned by the system, parse URLs with standard parsers, and revalidate right before emitting the redirect. Avoid substring checks like "contains `example.test`" or "starts with `https://example.test`," which easily miss lookalike hostnames.

## 7. Preferred solution: fixed redirect targets mapped by token

When the product only needs to send users to a handful of predefined pages, **do not accept arbitrary URLs**. Clients send a business token, such as `dashboard` or `help`; the server maps that token to a full URL owned by the configuration.

```nginx
# Place inside http { ... }, never place map inside location.
map $arg_to $safe_redirect_target {
    default   https://app.example.test/;
    dashboard https://app.example.test/dashboard;
    help      https://app.example.test/help;
}

server {
    listen 8081;
    server_name app.example.test;

    location = /go {
        return 302 $safe_redirect_target;
    }

    location / {
        return 404;
    }
}
```

How it works:

- `/go?to=dashboard` → `Location: https://app.example.test/dashboard`.
- `/go?to=help` → `Location: https://app.example.test/help`.
- `/go?to=https://attacker.example/` → **default value** `https://app.example.test/`.
- `/go?to=//attacker.example` → **default value**.
- `/go` without `to` → **default value**.

This policy is not a regex "guessing safe URLs"; it maps controlled tokens to a small set of **constant URLs**. Query input is never interpolated into the `Location` header, so encodings, delimiters, and spoofed hosts cannot produce an out-of-allowlist target.

**Operational note:** `map` matches string keys per Nginx rules; define tokens clearly and test empty values, letter casing, repeated query keys, and query encoding. If the app requires exact byte-level distinction or per-user token authorization, validate in the backend instead of relying on `$arg_to`.

### 7.1. If free-form client URLs are strictly unavoidable

This is a harder problem; delegate it to a dedicated component that parses URLs per standards and matches client resolution semantics. Minimum requirements:

1. **Restrict target types:** prefer internal routes or a precise set of origins; avoid accepting arbitrary URLs.
2. **Parse URL components:** scheme, hostname (including IDN/punycode), port, username/password, path, query; allow only required schemes, typically HTTPS for external targets.
3. **Exact hostname/origin match** or proper subdomain boundary checks. `example.test.attacker.example` is not a subdomain of `example.test`.
4. **Handle relative references consistently:** `//host`, backslashes, dots, percent-encoding, and Unicode must be checked using the same parsed form that gets emitted.
5. **Account for intermediate redirects:** an allowlisted URL could itself redirect elsewhere; if final-target security is required, evaluate redirect chains.
6. **Keep sensitive tokens out of URLs:** especially in SSO/OAuth flows, enforce pre-registered `redirect_uri` exact matching per protocol/identity provider specifications.

If free-form URLs are unnecessary, the token table in Section 7 dramatically cuts down edge cases to audit.

### 7.2. `return`, `rewrite`, and backend redirects

Redirects can originate in multiple places:

```nginx
# Fixed redirect with return.
location = /old {
    return 301 https://app.example.test/new;
}

# Example rewrite redirect with a fixed target.
rewrite ^/legacy/orders$ /orders permanent;
```

`return 301/302/307/308` emits redirect responses per context. `rewrite ... permanent` typically emits 301; `rewrite ... redirect` typically emits 302 when the replacement creates a matching redirect. `rewrite ... last` and `rewrite ... break` serve internal URI processing inside Nginx and should not be equated with browser redirects.

Other redirect sources to audit:

- **Upstream application:** backend returns `Location` driven by `next`, `returnTo`, or `redirect_uri`; Nginx merely proxying the response can still expose an open redirect.
- **`proxy_redirect`:** Nginx can modify `Location`/`Refresh` headers from upstream responses per configured rules. Audit header-rewriting rules, not just request URIs.
- **HTTP → HTTPS upgrades:** using untrusted hostname variables can reflect forged hosts in redirects.
- **Automatic trailing-`/` redirects:** some prefix `location` blocks configured with `proxy_pass` and specific URI forms can make Nginx return 301 adding a slash when clients omit it; inspect `Location` and the hostname used.
- **Apps behind OAuth/login/logout:** after Nginx finishes proxying, the backend can issue its own redirects.

**You cannot declare "no open redirect" just by checking one `return` directive.** Inspect `Location` responses across the entire pipeline and every layer's responsibility.

## 8. Lab configuration example: controlling paths and redirects together

This is a complete config illustrating both independent policies. The backend file server on `127.0.0.1:9000` must be started separately to test successful downloads; rejected requests and redirects can be verified without a backend.

```nginx
# nginx.conf for lab. Log paths, permissions, and modules depend on host.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Only /files/{opaque_id}, no query, no % character.
    map $request_uri $download_uri_allowed {
        default 0;
        ~^/files/[A-Za-z0-9_-]+$ 1;
    }

    # Use tokens to choose server-owned destination URLs.
    map $arg_to $safe_redirect_target {
        default   https://app.example.test/;
        dashboard https://app.example.test/dashboard;
        help      https://app.example.test/help;
    }

    upstream file_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name download.example.test;

        # Return error prior to routing if request target
        # violates the single endpoint contract on this host.
        if ($download_uri_allowed = 0) {
            return 400;
        }

        location /files/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://file_backend;
        }
    }

    server {
        listen 8081;
        server_name app.example.test;

        location = /go {
            return 302 $safe_redirect_target;
        }

        location / {
            return 404;
        }
    }
}
```

**Explicit assumptions:**

- This is a standalone main config file for a lab. If the host already has `nginx.conf`, do not paste `events`/`http` blocks inside the existing `http` block. Place `map` and `upstream` in the right context, and `server` inside `http`.
- Ports 8080 and 8081 are unencrypted HTTP for local testing. When deploying HTTPS, add `listen 443 ssl`, certificates, SNI tests, ports, and proper DNS.
- The file download API **lacks authentication/authorization** in this example. Even with a valid path, the backend must verify read permissions on the document and perform safe file mapping.
- The file rule only permits IDs matching the contract. If filenames like `report.pdf`, query strings, or routes like `/health` are needed, extend the contract deliberately.
- Server-level `if` is used only for `return` (simple usage); avoid cramming complex rewrites, proxies, or side effects into arbitrary `if` blocks.
- `server_name` handles virtual host selection, though in a lab a `server` may become the default for a port if no other server exists. In production, define behavior for unexpected Hosts and HTTPS constraints per design.

### 8.1. Check syntax before running

```bash
# Use the actual Nginx binary and config file on the lab machine.
sudo nginx -t

# Apply only when validation passes:
sudo nginx -s reload
```

`nginx -t` only checks syntax and resources Nginx can verify at load time; it **does not prove** paths are rejected properly or backend endpoints work. Therefore, send the real test requests below.

## 9. Encoded-path test suite with `curl`

`curl` may normalize certain dot-segments before sending requests. When testing inputs containing `..`, use `--path-as-is` to preserve the request path verbatim so you can observe how Nginx and the backend handle it.

### 9.1. Test the file endpoint

```bash
# Syntactically valid: request will be forwarded to backend.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/report-2026'

# Encoded slash: rejected by allowlist.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/report%2F2026'

# Percent-encoded dot-segment: rejected.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/%2e%2e%2fprivate'

# Double-encoding: rejected.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/%252e%252e%252fsecret'

# Encoded /files prefix, violating required syntax.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/%66iles/report-2026'

# Queries are also rejected by the lab contract.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/report-2026?download=1'
```

Expected results: requests violating the contract must be blocked, typically returning HTTP 400 from `return 400` or rejected early by the HTTP parser if malformed. `/files/report-2026` reaches upstream; actual status depends on the backend. **Do not treat 200 as sole proof:** verify the backend receives the exact ID and never returns out-of-scope resources.

### 9.2. Test additional variants

Expand the test matrix with:

```text
/files//report
/files/./report
/files/../private
/files/%2Freport
/files/%5Creport
/files/%00report
/files/report%252F2026
/files/Report-2026
/files/report-2026/
/files/report-2026?x=1
/files/report-2026%3Fadmin=true
```

In the lab, all except exact `/files/{ID}` paths must be rejected per contract. `/files/Report-2026` matches the regex due to uppercase letters, while whether that document actually exists is the backend's responsibility.

Record HTTP status, `Location` if present, Nginx logs, selected route, and the path received by the app. If a request never reaches Nginx because an upstream client/proxy handled it differently, specify **which layer** stopped it.

## 10. Redirect and `Location` header test suite

Omit `-L` on the initial test run: we want to inspect the `Location` of the **first response**, not automatically follow redirects to an arbitrary host.

```bash
# Valid target.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=dashboard'

# Out-of-list target: must fall back to default target.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=https://attacker.example/phishing'

# Protocol-relative URL: must fall back to default target.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=//attacker.example'

# Encoded // form: also fails to match valid tokens.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=%2F%2Fattacker.example'

# Missing parameter: falls back to default target.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go'
```

Under the lab config, the expected status is **302**. `Location` must stay within the two permitted URLs and default page: `https://app.example.test/dashboard`, `https://app.example.test/help`, or `https://app.example.test/`. `attacker.example` must never appear in the target host.

When testing HTTPS redirects and SNI against a specific IP, use `curl --resolve` with the exact hostname and port; avoid using `-k` as a way to accept invalid certificates.

### 10.1. Short test matrix

| Input | Desired decision | Evidence to retain |
| --- | --- | --- |
| `/files/ABC_123` | Forward to file backend | Request reaches backend, ID `ABC_123` |
| `/files/a%2Fb` | Reject | HTTP 400 or early parser rejection |
| `/files/%252e%252e%252fsecret` | Reject | No backend request accessing `secret` |
| `/files/report.pdf` | Reject per lab contract | HTTP 400 |
| `/go?to=help` | Redirect to fixed help page | 302 + `Location: https://app.example.test/help` |
| `/go?to=https://attacker.example` | Redirect to default page | 302 + `Location: https://app.example.test/` |
| `/go?to=//attacker.example` | Redirect to default page | No `Location` outside allowlist |

Paths must also be tested through the actual clients, load balancers, and API Gateways used in production. `curl --path-as-is` gives control in lab tests, yet does not replicate every browser or CDN quirk.

## 11. Inspecting logs to pinpoint interpretation differences

A tough debugging question is "which path did Nginx see?" vs. "which path did the backend receive?" Configure a dedicated log format in `http`:

```nginx
log_format uri_audit escape=json
    '{"request":"$request",'
    '"raw_uri":"$request_uri",'
    '"normalized_uri":"$uri",'
    '"status":"$status",'
    '"location":"$sent_http_location",'
    '"upstream":"$upstream_addr"}';

# Enable only in test environments or per approved logging policies.
access_log /var/log/nginx/uri-audit.log uri_audit;
```

Meaning:

- `$request_uri` shows the original request-target, including query.
- `$uri` shows the normalized URI **at log time**, possibly altered by rewrites/internal redirects.
- `$sent_http_location` lets you verify the exact `Location` header Nginx sent to the client.
- `$upstream_addr` shows the upstream address Nginx contacted, if any.

**Data warning:** query strings and redirect headers can carry tokens, personal info, or sensitive data. Do not leave verbose logging enabled indefinitely in production or export raw logs to unauthorized parties. `escape=json` safely escapes characters inside JSON strings, **not hiding secrets**. With live data, log minimal fields, sanitize, and restrict access permissions.

To diagnose, correlate with application access logs: the URI received by the backend router, parsed ID values in the framework, the final resource accessed, and authorization checks. When two tiers see different URIs, pinpoint **where decoding or rewriting occurred** rather than stacking ad-hoc regexes.

## 12. Failure scenarios and how to fix them

| Symptom | Cause to investigate | Remediation |
| --- | --- | --- |
| Request `/files/a%2Fb` hits a different route than expected | Nginx normalized path or backend decoded further | Compare `$request_uri`, `$uri`, upstream URI, framework path |
| 404 after changing `proxy_pass` | Trailing `/` on upstream URL changed forwarded URI | Check prefix replacement and concrete path samples |
| Calling `/files/../admin` still serves admin page | Different canonicalization across tiers or policy checked only raw prefix | Enforce boundary policy and authorize at target resource |
| Request with `%252f` bypasses `%2f` blocklist | Double-encoding across two processing tiers | Use contract allowlist, test multi-decoding |
| `/go?next=https://attacker.example` redirects externally | Directly used input in `return`, `rewrite`, or backend | Switch to token/allowlist and verify final `Location` |
| Redirect works on one host but fails with custom `Host` | Built `Location` from unverified `$host`, `$http_host`, or forwarded host | Use fixed origin, constrain virtual hosts and trusted proxies |
| Redirects to valid page which then redirects outside | Intermediate target also has an open redirect | Inspect full redirect chain and intermediate targets |
| File download URI matches regex yet user retrieves another user's file | Authorization on document ID not enforced at backend | Enforce resource-level access checks, not just URI checks |

**Nginx does not replace object-level authorization at the backend.** At the reverse proxy layer, URL filtering reduces ambiguity and drops out-of-contract requests. The application remains responsible for knowing which document belongs to which user, what is shared, and who may download it.

## 13. Hands-on exercises and self-check questions

### Exercise A: distinguish raw and normalized URI

Suppose the client sends:

```text
GET /files/a%2Fb?mode=preview HTTP/1.1
```

Answer:

1. How do `$request_uri` and `$uri` differ?
2. Which version is `location /files/` selected on?
3. Why can `proxy_pass http://backend;` and `proxy_pass http://backend/;` send different paths?
4. If the app identifies documents by ID, why should `a/b` and `a%2Fb` not automatically be treated as the same ID?

**Guided answer:** `$request_uri` preserves the original request URI and query, while `$uri` is the current normalized URI without query. Location matching uses the normalized URI. `proxy_pass` with a URI component applies prefix replacement using the normalized URI; without a URI component, it typically passes the original request-target when un-rewritten. IDs need a single canonical representation contract so two layers never interpret resources differently.

### Exercise B: fix an open redirect

The following snippet is unsafe:

```nginx
location = /continue {
    return 302 $arg_next;
}
```

Requirement: clients may choose **only one of two destinations**, `/dashboard` or `/help` on `https://app.example.test`; all other inputs go to the homepage.

One solution:

```nginx
# Inside http:
map $arg_page $safe_target {
    default   https://app.example.test/;
    dashboard https://app.example.test/dashboard;
    help      https://app.example.test/help;
}

# Inside HTTP server:
location = /continue {
    return 302 $safe_target;
}
```

Do not put `map` inside `server` or `location`; it belongs in the `http` context. Test `?page=dashboard`, `?page=//attacker.example`, `?page=https://attacker.example`, and missing `page`; verify `Location` on the first response.

### Exercise C: spot configs blocking only one variant

The snippet below attempts to block traversal strings:

```nginx
# DO NOT USE as a sole protection mechanism.
if ($request_uri ~ "\.\./") {
    return 403;
}
```

State at least three reasons why this is insufficient.

**Suggested answer:** (1) encoded dots or slashes can disguise `../` in the raw URI; (2) double-encoding produces dangerous paths after multiple decode passes; (3) the regex does not validate resolved paths, symlinks, or backend permissions; (4) where the check runs may differ from how Nginx/frameworks parse URIs; (5) separators can be interpreted differently across systems.

### Exercise D: build a test matrix

Design at least eight test cases for `GET /files/{id}` covering valid paths, uppercase/lowercase encoded slashes, encoded dots, double-encoding, double slashes, query strings, and encoded prefixes. Record:

- Exact request target sent.
- Status returned by Nginx.
- URI at backend (if request reaches it).
- Resource the backend attempts to access.
- Access control outcome.
- Verdict: compliant or violates contract.

**Completion criterion:** no out-of-contract input reaches an unauthorized document; redirects (if any) stay within the defined target set.

## 14. Checklist before applying to production systems

- [ ] Defined the path contract for every endpoint and which percent-encodings genuinely require support.
- [ ] Confirmed what Nginx checks in `$request_uri`, `$uri`, and which request target the backend receives.
- [ ] Proxy and backend policies align on the same resource identity; backend always enforces authorization.
- [ ] `%2F`, `%2E`, `%5C`, `%25`, dot-segments, double slashes, and double-encoding are included in tests.
- [ ] Redirects from `return`, `rewrite`, backend, `proxy_redirect`, and HTTP → HTTPS upgrades are all audited.
- [ ] Every client-influenced redirect uses fixed tokens or a normalized allowlist; no arbitrary hostnames/URLs accepted.
- [ ] Ran `nginx -t`, performed controlled reload, tested requests with `curl --path-as-is`, and inspected `Location` headers.
- [ ] Tested the request chain end-to-end if CDN, API Gateway, Ingress Controller, or Service Mesh exist.
- [ ] Test logs suffice to isolate URI changes without storing tokens or sensitive data improperly.

---

### Remember

**The URI the client sends, the URI Nginx uses to pick a `location`, and the URI the backend uses to look up resources can all differ.** Percent-encoding, dot-segments, double slashes, and repeated decoding render naive string checks unreliable. Enforce clear URI contracts, permit only needed representations, and verify authorization where resources are served.

For redirects, **never feed client-controlled URL parameters directly into `Location`**. When only a limited set of pages is needed, mapping tokens to fixed URLs is straightforward to verify. Finally, always test paths and redirects at the real HTTP layer, because `nginx -t` validates config syntax—not the safety of paths and redirect targets.
