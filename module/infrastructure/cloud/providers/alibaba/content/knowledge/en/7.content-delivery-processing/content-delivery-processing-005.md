# HTTPS, URL Signing, and Edge Access Control on Alibaba Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the content delivery flow from browser through DNS and **Points of Presence (POPs)** of Alibaba Cloud CDN to origins on OSS or ECS/ACK applications.
2. Distinguish **client-to-edge HTTPS** from **edge-to-origin HTTPS**; configure certificates, HTTP→HTTPS redirects, TLS policies, and certificate lifecycle monitoring.
3. Explain **URL signing**: generating URLs on a trusted server, validating signatures and expiration at the POP, and denying invalid requests before serving cached content.
4. Distinguish **Alibaba Cloud CDN** URL signing from direct **OSS** presigned URLs, and explain why the CDN requires separate read authorization when the origin is a private OSS bucket.
5. Select edge controls such as **Referer**, IP/User-Agent rules, **remote authentication**, WAF, rate limiting, and bot protection according to business goals.
6. Design safe cache policies that never expose personal data publicly or allow URL signing to be bypassed via an alternate origin path.
7. Execute labs, test success/failure scenarios, inspect logs, and measure cost and performance of a content delivery system.

## 1. What Is the Edge and Why Enforce Access Control There?

In the **CLOUD_PROVIDERS_ALIBABA** module, applications may run on ECS, ACK, or Function Compute, using ApsaraDB RDS for data and OSS for images, videos, and downloadable files. Users in diverse geographic locations access this content over the Internet. If every request traveled directly to the origin, latency and origin infrastructure load would spike—especially for popular files.

A **Content Delivery Network (CDN)** distributes content across a network of POPs close to users. If a resource is already cached, the POP serves it immediately; on a cache miss, the POP fetches it from the configured origin. On Alibaba Cloud, **CDN** fits many static-resource delivery scenarios; **DCDN/Edge Security Acceleration (ESA)** provide dynamic acceleration and edge security capabilities depending on product, edition, plan, and Region. Do not assume identical feature names or console paths across all services.

A downloadable file might be:

- A **public** product image anyone can read.
- A paid course video readable only by purchasers during a permitted window.
- A PDF invoice containing customer data, viewable only by the owning account.
- An internal app update package downloadable only by authorized IPs, teams, or apps.

These data types carry different security requirements. By default, once a CDN retrieves a resource without dedicated access controls, **anyone who knows the CDN domain URL can request it**. Having a private origin bucket does not by itself enforce end-user authorization.

### 1.1. Overall Request Flow

~~~mermaid
flowchart LR
    U["User"] --> DNS["DNS: media.example.com"]
    DNS --> POP["CDN POP at edge"]
    POP --> TLS["HTTPS + access control"]
    TLS --> AUTH{"Signature / policy valid?"}
    AUTH -- "No" --> DENY["403 / Block / Challenge"]
    AUTH -- "Yes" --> CACHE{"Valid cache exists?"}
    CACHE -- "Yes" --> HIT["Serve content from POP"]
    CACHE -- "No" --> ORIGIN["Origin fetch"]
    ORIGIN --> OSS["Private OSS bucket"]
    ORIGIN --> APP["ECS / ACK / ALB"]
    OSS --> CACHE
    APP --> CACHE
~~~

The diagram is a logical model. Exact execution order among mechanisms (WAF, cache, URL authentication, rule engine, remote auth) depends on the product and version. The invariant to preserve is that **requests must be authenticated/checked before serving protected content**, even if the file is already cached on the POP.

### 1.2. Four Security Boundaries to Define

| Boundary | Security Question | Relevant Tools |
| --- | --- | --- |
| **Client → edge** | Is the user connecting over encryption and authorized to request the resource? | DNS, TLS certificate, HTTPS redirect, URL signing, WAF/rules |
| **Edge → cache** | Can the POP serve this cached copy to the current user? | URL signing, remote auth, rules, cache key and cache policy |
| **Edge → origin** | Does the CDN have permission to fetch the file over a secure channel? | Origin HTTPS, private OSS origin fetch, RAM/STS permissions |
| **Client → origin directly** | Can users bypass the edge to download files directly? | Private OSS, origin access control, origin IP/domain protection |

A system with **HTTPS** but no authentication can still expose confidential files publicly. A system with **URL signing** whose origin remains public can still be accessed directly. Evaluate each boundary independently.

## 2. HTTPS at the Edge: Two-Hop TLS

### 2.1. Client-to-POP Hop

When a user opens **https://media.example.com/videos/intro.mp4**, the browser negotiates TLS with an Alibaba Cloud CDN POP. The POP requires a certificate matching the domain name, a valid certificate chain, and TLS policies compatible with clients.

~~~text
Client ── TLS 1.2/1.3 ──> CDN POP ── HTTP or HTTPS ──> Origin
               ^                           ^
         CDN certificate             Origin fetch policy
~~~

On **Alibaba Cloud CDN**, certificates are configured per **accelerated domain name** under **HTTPS / HTTPS Certificate**. You can select certificates from **Certificate Management Service** or upload supported certificates. The origin certificate and CDN certificate are **two independent configurations**: renewing a certificate on ECS/ALB does not automatically update the POP certificate.

Items to verify:

1. Domain names on the certificate (SAN/wildcard per rules) match the CDN domain.
2. Leaf and intermediate certificates are valid and unexpired; private keys are protected.
3. Enable only TLS versions/cipher suites appropriate for your client base and security policy; prefer modern TLS.
4. Schedule renewals and certificate expiration alerts; verify the CDN actively serves the new certificate before the old one expires.
5. Test HTTPS from a real external client rather than relying solely on console status.

According to Alibaba Cloud CDN documentation updated **November 2, 2026**, enabling **HTTPS Secure Acceleration** incurs fees based on **the number of static HTTPS requests**, in addition to CDN data transfer charges. Check current pricing schedules for your Region and service type.

### 2.2. POP-to-Origin Hop

**HTTPS at the edge does not mean end-to-end HTTPS.** The CDN maintains a separate **Origin Protocol Policy**:

| Origin Protocol | Behavior | When to Use |
| --- | --- | --- |
| **HTTP** | POP fetches content from origin over HTTP | Only when unencrypted back-to-origin transit is acceptable |
| **HTTPS** | POP performs TLS handshake with origin; verifies cert per product support | When encryption from edge to origin is required |
| **Follow** | POP uses whichever protocol the client used | Only when the origin supports both protocols and this behavior is desired |

When choosing **HTTPS origin fetch**, the origin must actually listen for HTTPS on the target port, carry a valid certificate, and receive matching **Origin Host/SNI**. If CDN selects HTTPS while the origin only speaks HTTP or has an expired cert, origin fetches fail with TLS/502 or 5xx errors.

Two-layer TLS example:

~~~text
Browser
  │ HTTPS :443, cert for media.example.com
  ▼
Alibaba Cloud CDN POP
  │ HTTPS :443, cert for origin.example.internal or valid origin domain
  ▼
Origin: ALB / ECS / ACK / OSS
~~~

Do not use hypothetical **.internal** domain names for public certificates where real PKI does not support them; endpoints and SNI must match actual certificates and reachable addresses. For OSS bucket origins, follow OSS/CDN guidance rather than treating them identically to self-managed servers.

### 2.3. Enabling a Certificate vs. Enforcing HTTPS

Enabling HTTPS makes a domain **reachable** over HTTPS, but does not automatically redirect HTTP traffic to HTTPS. In CDN, **protocol redirect / force HTTPS** is a separate setting, typically returning 301/302 depending on product and requirement:

~~~text
GET http://media.example.com/image/product.jpg
→ HTTP 301/302 Location: https://media.example.com/image/product.jpg
→ Client reconnects over HTTPS
~~~

Ensure configuration avoids redirect loops between CDN and origin, especially if the origin redirects HTTP→HTTPS while the CDN fetches using an incompatible protocol.

**HSTS (HTTP Strict Transport Security)** instructs browsers to prefer HTTPS on future visits. Only enable **`includeSubDomains`** or **`preload`** when all related subdomains are permanently HTTPS-ready, as reverting back to HTTP is difficult.

### 2.4. Testing HTTPS Externally

~~~bash
# Inspect certificate, status, and response headers
curl -Iv https://media.example.com/health.txt

# Test HTTP-to-HTTPS redirect
curl -I http://media.example.com/health.txt

# Illustrative way to inspect the TLS certificate chain for a domain
openssl s_client -connect media.example.com:443 \
  -servername media.example.com -showcerts
~~~

Examples use **illustrative domains**; run only after substituting a domain you own or are authorized to test. **Never use `curl -k`** to mask certificate errors during production verification; encrypted connections without identity verification remain vulnerable.

## 3. URL Signing: Verifying Read Permissions Right at the POP

### 3.1. What Problem Does a Signed URL Solve?

Suppose a course store hosts **/courses/java/lesson-01.mp4** in OSS. Publishing a plain public URL lets buyers share the link freely, and hotlinking drives up CDN and OSS bills.

With Alibaba Cloud CDN **URL signing**:

1. The application backend authenticates the user and checks purchase/rental entitlement.
2. The backend generates a **signed URL** embedding a timestamp and a signature computed with the CDN's secret key.
3. The client requests the signed URL via CDN.
4. The POP validates the timestamp and signature before serving from cache or fetching from the origin.
5. If the signature is missing, invalid, or expired, the POP typically denies with **HTTP 403**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Authorization API
    participant POP as CDN POP
    participant OSS as Private OSS origin
    C->>API: Log in and request video
    API->>API: Verify course ownership
    API-->>C: Time-limited signed URL
    C->>POP: GET /courses/java/lesson-01.mp4?auth_key=...
    POP->>POP: Validate timestamp and signature
    alt Invalid or expired
        POP-->>C: 403
    else Valid and cache hit
        POP-->>C: 200/206 and cached video
    else Valid, cache miss
        POP->>OSS: Authorized CDN origin fetch
        OSS-->>POP: Video
        POP-->>C: 200/206 and video
    end
~~~

**Core principle:** Signatures are **minted by a trusted server** and **verified at the edge**. Never ship CDN secret keys into browser JavaScript, mobile apps, or public repositories.

### 3.2. A Signed URL Is a Bearer Capability

A valid signed URL acts like a **bearer capability**: anyone holding the link within its validity window can typically download the resource. Signed URLs do not prove the requester is the original account, do not limit download counts, do not prevent URL sharing, and cannot easily revoke individual URLs early.

Therefore:

- Choose a **short TTL** aligned with business needs, noting that long downloads/videos issue multiple HTTP Range requests and each new request checks expiration.
- Issue URLs only after backend permission checks; never let clients compute signatures.
- Avoid writing full signed URLs into analytics, app logs, or widely shared contexts.
- Set an appropriate **`Referrer-Policy`** to reduce leaking signed URLs via `Referer` headers when navigating to external sites.
- If immediate per-account revocation, download-count caps, or dynamic business conditions are needed, consider **remote authentication** or application-layer session/token mechanisms.

### 3.3. CDN URL Signing vs. OSS Presigned URLs

| Feature | **CDN URL Signing** | **OSS Presigned URL** |
| --- | --- | --- |
| Validated by | Alibaba Cloud CDN POP | OSS API/endpoint |
| Key/mechanism | Keys and signing type configured on CDN | OSS signature based on authorized IAM identity |
| Access endpoint | Accelerated domain such as `media.example.com` | OSS endpoint/domain |
| CDN cache control | POP validates before serving cache per URL signing config | Does not ensure POP validates OSS signatures |
| Best suited for | Conditional content delivery through CDN | Direct OSS access or custom OSS flows |

When **private bucket origin fetch** is enabled, the CDN signs requests to OSS using the **`Authorization` header**. Passing OSS query-string signature parameters simultaneously on origin fetch causes OSS to reject the request because authentication appears in both the header and query. The clean architecture is: **client → CDN via CDN-signed URL**, then **CDN → private OSS via origin fetch authorization**.

## 4. URL Signing Methods in Alibaba Cloud CDN

Per CDN documentation updated **October 10, 2026**, CDN supports **four** URL authentication types: **A, B, C, and F**. They differ in URL structure, signing string construction, timestamp format, and signature placement. **Signatures of one type are incompatible with others.**

| Signing Type | Illustrative URL Pattern | Characteristics |
| --- | --- | --- |
| **A** | `/path/file.mp4?auth_key=timestamp-rand-uid-md5` | Signature and timestamp inside one query parameter |
| **B** | `/YYYYmmddHHMM/hash/path/file.mp4` | Auth metadata embedded in path |
| **C** | `/hash/hex-timestamp/path/file.mp4` | Hash and hex timestamp in path; configurable variants exist |
| **F** | `/path/file.mp4?sign=hash&time=timestamp` | Two separate query parameters with configurable names |

The strings in this table are **simplified patterns**, not valid signed URLs. Each type has exact rules for canonical URI, secret concatenation, and expiration checks. Before implementing, choose one type and verify against that type's documentation and the **Signed URL Generator** in the CDN console.

### 4.1. Type A: Structural Breakdown

In Alibaba Cloud CDN **Type A**:

~~~text
https://media.example.com/courses/java/lesson-01.mp4
  ?auth_key=<timestamp>-<rand>-0-<md5hash>

timestamp : Unix seconds at signing time
rand      : random string/UUID without hyphens
uid       : 0 (unused field per Type A specification)
md5hash   : MD5 hash computed per CDN rule
~~~

String to hash per Type A specification:

~~~text
signed_string = URI + "-" + timestamp + "-" + rand + "-" + uid + "-" + PrivateKey
md5hash      = MD5(signed_string)
~~~

Here, **URI** is the relative path starting with a slash and excluding any query string. The timestamp plus the **CDN-configured TTL** determine expiration; for example:

\[
\text{ExpiresAt} = \text{Timestamp} + \text{TTL}
\]

With a timestamp representing **10:00 UTC** and a **300-second** TTL, the URL remains valid until roughly **10:05 UTC**, subject to clock skew and product checks. The TTL is **configured on the CDN**—it is not necessarily transmitted as a parameter inside the URL.

### 4.2. Generating Type A URLs on a Trusted Server

The Python snippet below is an **educational example** constructing a Type A URL per CDN docs without calling Alibaba Cloud APIs or writing secrets to disk. Run it server-side with secrets sourced from a secrets manager or protected environment variables:

~~~python
from hashlib import md5
from os import environ
from time import time
from uuid import uuid4


def sign_cdn_type_a(path: str) -> str:
    # Minimal example: ASCII only, properly encoded path.
    # URI must start with "/" and contain neither "?" nor "#".
    if not path.startswith("/") or "?" in path or "#" in path:
        raise ValueError("Invalid canonical URI")

    secret = environ["CDN_TYPE_A_KEY"]
    timestamp = str(int(time()))
    rand = uuid4().hex
    uid = "0"

    message = f"{path}-{timestamp}-{rand}-{uid}-{secret}"
    signature = md5(message.encode("utf-8")).hexdigest()
    auth_key = f"{timestamp}-{rand}-{uid}-{signature}"
    return f"https://media.example.com{path}?auth_key={auth_key}"


print(sign_cdn_type_a("/courses/java/lesson-01.mp4"))
~~~

**Limitations of this sample:** It omits Unicode handling, percent-encoding normalization, business query parameters, key rotation, auditing, user permission checks, and rate limits. In production, ensure path canonicalization matches **identically** between the signer and the CDN. Type A uses **MD5 with a secret per Alibaba Cloud's protocol specification**; do not take this as a recommendation to invent custom authentication protocols using MD5. For application-level security protocols, use standardized cryptographic protocols and libraries.

### 4.3. Why CDN and Backend Settings Must Match Exactly

Backend and CDN must agree on:

1. **Signing type** (A/B/C/F) and URL format.
2. **Private key**; manage primary/secondary keys per product support.
3. **TTL/timestamp format** and synchronized signer clocks (NTP).
4. URI encoding rules, casing, slashes, and Unicode handling.
5. Handling of **business query parameters** such as image transformation params.

For example, if the backend signs `/videos/a%20b.mp4` while a client rewrites it to `/videos/a+b.mp4`, the two strings may canonicalize differently during verification, causing 403. Sign the normalized canonical URL and do not let clients alter signed paths.

### 4.4. Rotating Secret Keys

The CDN supports configuring **Primary Key** and **Secondary Key** for supported signing types. A rotation workflow:

1. Store secrets in a secrets management service accessible only to the signing backend and authorized CDN administrators.
2. Add the new key as secondary or primary per CDN behavior; confirm the CDN accepts both old and new keys.
3. Switch the backend to sign with the new key.
4. Wait until old URLs exceed their TTL; monitor 403s and signature failure rates.
5. Remove the old key from CDN and secret storage per procedure.

Never place real keys in documentation, study scripts, URL queries, or logs. If a key is compromised, assess exposure and rotate immediately per incident response; revoking a key invalidates unexpired signed URLs signed with it.

## 5. URL Signing and Caching: Getting It Right Without Leaking Content

### 5.1. Signatures Are Verified Before Serving Cache

According to Alibaba Cloud CDN docs, once a signed URL passes validation, the POP **strips authentication parameters** to restore the original URL for the **cache key** and **origin fetch**, depending on the signing type. For example:

~~~text
Client A:
  /courses/java/lesson-01.mp4?auth_key=1710000000-a-0-<hashA>

Client B:
  /courses/java/lesson-01.mp4?auth_key=1710000010-b-0-<hashB>

After validation (illustrative):
  Cache key = /courses/java/lesson-01.mp4

Both valid URLs can share a single cached object.
Missing/invalid/expired URLs are rejected before serving the object.
~~~

**Benefit:** Avoids creating a separate cached copy for every timestamp/signature, cutting cache misses and OSS traffic. **Risk to manage:** If the same path ever serves different content per user, sharing a cache key can return another user's data. Never use public CDN caching for profile HTML, personal invoices, or user-specific responses without proven cache segmentation and authorization design.

### 5.2. CDN Cache Expiration Differs from URL Expiration

| Concept | Governs | What Happens on Expiration? |
| --- | --- | --- |
| **Signed URL TTL** | Access validity of a request carrying a signature | New requests are denied (typically 403), even if object remains cached |
| **CDN cache TTL** | How long POP keeps an object valid in cache | POP must revalidate or fetch from origin per cache policy |
| **OSS object lifecycle** | How long data remains at origin | Object may be deleted or transitioned across storage classes per rules |
| **Client/browser cache** | Local copy kept by the browser | Expiring a link at the edge does not erase already-downloaded local content |

For instance, a video may stay cached at the edge for **24 hours** while its signed URL expires in **5 minutes**. After 5 minutes, new requests with the expired URL fail authentication, even though the file remains in the POP cache for the cache TTL. Never treat URL expiration as a file deletion or cache purge command.

### 5.3. Cache-Control and Sensitive Data

| Response Type | Control Suggestion | Reason |
| --- | --- | --- |
| Public product images, versioned URLs | Long cache, e.g., appropriate `public, max-age` | Maximizes cache hit ratio |
| Course videos shared across buyers, protected by URL signing | Cache by object, validate signed URL on every request | Content bytes are identical for all entitled users |
| PDF invoices containing personal data | Typically **`Cache-Control: private, no-store`** or bypass CDN cache | Prevents cross-account shared caching |
| API responses varying by cookie/session | Bypass cache or design dedicated cache keys/authorization | Prevents mixing user data |
| Parameter-transformed images | Include required image params in cache key | Prevents returning wrong dimensions/quality |

Do not expect a single response header to override every **cache rule** configured in the CDN. Verify the **effective cache policy** and real responses, especially if cache overrides are active in the console. For account-specific resources, consider serving directly via authorized APIs, dedicated OSS presigned URLs, or edge mechanisms that validate user identity on each request.

### 5.4. URL Signing with Image Transformation Parameters

With OSS image processing, URLs may contain `x-oss-process` in the query string. Verify:

- Which parameters are **signing parameters** stripped by the POP after authentication.
- Which parameters are **business parameters** retained for origin requests and the cache key.
- Parameter ordering and percent-encoding rules inside signed URLs.
- Whether the CDN's **ignore query parameters** option accidentally collapses image variants into one cache key.
- How URLs must be formatted for **purge/prefetch**: the CDN console may require URLs normalized to the cache key rather than stripping signatures automatically.

CDN docs updated October 10, 2026 include specific rules for stripping signatures and percent-encoding slashes inside retained business parameters. Do not assume all signing types or products share identical encoding rules; test on your exact configured domain and method.

## 6. Hotlink Protection and Unwanted Traffic Prevention at the Edge

Beyond URL signing, Alibaba Cloud CDN offers additional access control layers addressing **different problems**; choose based on your threat model and signal reliability.

| Mechanism | Decision Basis | Best For | Limitations |
| --- | --- | --- | --- |
| **Referer allowlist/denylist** | HTTP `Referer` header | Reducing unauthorized image/video embedding on other sites | Header can be omitted or spoofed; does not authenticate users |
| **URL signing** | Secret-based signature + timestamp | Time-limited access to files/videos | URL is a bearer token, shareable within TTL |
| **IP allowlist/denylist** | Client IP seen at edge | Internal sites, partner IP ranges | Mobile/NAT users change IPs; proxies and shared networks |
| **User-Agent rules** | `User-Agent` header | Blocking simple automated clients | Header is trivially spoofed |
| **Remote authentication** | Edge forwards request info to auth server | Dynamic permissions, per-account/session entitlement | Adds latency, load, and auth-server availability dependency |
| **WAF/custom rules** | Path, header, IP, ASN, geo, behavior, attack signatures | Protecting HTTP APIs against application attacks | Product/tier-dependent; does not replace business authorization |
| **Rate limiting / bot management** | Request rate, behavior, bot signals | Mitigating scraping, credential stuffing, abuse | Must balance false positives against effectiveness |
| **Origin access control** | CDN permissions to read OSS/ECS origins | Preventing CDN bypass | Configured separately at origin; does not verify client identity |

### 6.1. Referer Hotlink Protection

`Referer` generally identifies the webpage where a user clicked a link or embedded an asset. You can configure an allowlist for **www.example.com** and **learn.example.com** to curb third-party hotlinking.

However:

- `Referer` can be empty due to browser privacy policies, direct downloads, or mobile apps.
- Custom HTTP clients can spoof any `Referer`.
- Blocking a mismatched `Referer` **does not prove** a client holds an account or course license.
- Allowing **empty Referer** lets users download directly from the URL; blocking empty Referer can break legitimate clients.

Use `Referer` solely as a **supplementary anti-hotlink layer**, never as a substitute for URL signing on paid files or account-restricted resources.

### 6.2. IP and User-Agent Controls

IP allowlists work well when a CDN serves partners with static IPs. For global end users, ISP/mobile NAT and proxies rotate or share IP addresses. **`User-Agent`** is easily forged, so it helps only for basic filtering and never secures valuable assets.

Always verify precedence across allowlists/denylists, CDN rules, WAF rules, and exceptions. Test both legitimate clients and clients that must be denied.

### 6.3. Remote Authentication

**Remote authentication** lets a POP call an authentication server you operate to decide whether a request is permitted. Useful when:

- Access rights change frequently with subscriptions or contracts.
- You need to block a user immediately even if a link was previously issued.
- You need session/token checks that static URL signing cannot express.

However, each edge-to-auth-server call adds latency, load, and availability dependency on the auth service. Designs must account for timeouts, errors, retries, auth-server fallback behavior, auth-result caching, and security of forwarded headers.

**Choose URL signing when** short-lived tokens validated directly at the POP suffice. **Choose remote auth when** access policies depend on live user state requiring online decisions. You can combine either with WAF/rate limiting where supported, checking rule interactions and performance impact.

### 6.4. WAF and Edge API Protection

With **Edge Security Acceleration (ESA)** or edge services offering WAF, you can configure:

- **Managed rules** defending against common web exploit patterns.
- **Custom rules** matching supported paths, IPs, headers, ASNs, countries, or request attributes.
- **Rate limiting** capping request rates on sensitive endpoints (such as signed-URL issuance APIs).
- **Bot management / scan protection** to curb scraping and automated scanning.
- **Whitelists/exceptions** to reduce false positives for legitimate crawlers or internal tools.

Never treat WAF as a system verifying whether a user has paid. WAF evaluates traffic behavior and request patterns, whereas **entitlement** is business logic. Separate the URL-issuing API (with login and rate limits) from the content-delivery domain (with signed URLs).

## 7. Origin Protection: Private OSS and ECS/ACK

### 7.1. CDN Reading Private Files Does Not Mean Clients Should

Consider a **private OSS bucket** containing **/premium/lesson.mp4**:

1. An unauthenticated client hits the OSS endpoint directly → **403 AccessDenied**.
2. You grant the CDN **origin fetch from a private OSS bucket** via the dedicated feature.
3. The CDN uses authorized credentials/STS/roles to fetch the private object.
4. If **edge access control is left off**, anyone knowing the CDN domain can fetch that file even though direct OSS reads fail.

Per Alibaba Cloud CDN docs updated **October 23, 2026**, private OSS origin fetch automatically adds an **`Authorization` header** on requests to OSS. For same-account buckets, **STS temporary tokens** are recommended under the matching option. CDN permissions can cover all objects in that bucket; for finer data isolation, split buckets/origins or enforce tailored edge policies.

### 7.2. Recommended Design for Paid Resources

~~~mermaid
flowchart TD
    C["Authenticated client"] --> API["ECS/ACK API: verify purchase entitlement"]
    API --> SIGN["Server generates short-lived CDN signed URL"]
    SIGN --> C
    C --> EDGE["CDN POP: HTTPS + URL signing"]
    EDGE -- "Valid" --> CACHE["Cache per object"]
    EDGE -- "Invalid/expired" --> NO["403"]
    CACHE -- "Miss" --> OSS["Private OSS"]
    IAM["RAM/STS origin fetch role"] -. "Read objects" .-> OSS
    OSS --> CACHE
~~~

This architecture cleanly separates three authorization layers:

- **Business entitlement:** the API decides whether the user owns the course.
- **Edge request authorization:** short-lived signed URLs authorize POPs to serve matching requests.
- **Origin read authorization:** the CDN uses dedicated credentials to read private OSS.

**Never flip an OSS bucket to `public-read` just to fix an origin-fetch 403.** Inspect roles, bucket policies, signature conflicts, and private OSS origin fetch configuration first. Also avoid sending OSS query signatures alongside origin-fetch Authorization headers.

### 7.3. When the Origin Is ECS or ACK

If the origin is an API or web server on **ALB/ECS/ACK**:

- Configure **Origin Host** to match the virtual host and **HTTPS origin protocol** when encryption is needed.
- Restrict direct Internet access to the origin using product-supported mechanisms and back-to-origin IP ranges, or enforce origin-level authentication where appropriate.
- Harden the origin with RAM, security groups, WAF/firewalls, managed secrets, and rate limiting.
- Never leave a debug origin domain publicly exposed in a way that lets users bypass URL signing.
- Separate shared-cacheable static content from session/cookie-dependent APIs.

**CDN protection does not replace origin hardening.** If an ECS origin remains directly reachable, attackers can hit the origin directly without passing through POPs, bypassing URL signing altogether.

## 8. End-to-End Design for a Course Video Library

Suppose an application comprises:

| Component | Illustrative Value | Responsibility |
| --- | --- | --- |
| **Learning app** | `learn.example.com` | User authentication and UI |
| **Authorization API** | `api.example.com` on ALB/ECS/ACK | Checks subscriptions/purchases |
| **CDN domain** | `media.example.com` | Delivers images/videos via POPs |
| **CDN HTTPS certificate** | Certificate for `media.example.com` | Protects client→edge |
| **URL signing** | Type A, 300-second TTL | Time-bounds file access |
| **Private OSS bucket** | `course-media-private` | Stores source files without public-read |
| **CDN OSS origin fetch** | STS/role reading bucket per support | Supplies private files to edge on cache miss |
| **Additional access controls** | Referer/rate limit/WAF per requirement | Reduces abuse and hotlinking |
| **Monitoring** | CDN logs, OSS access logs, CloudMonitor/SLS | Tracks 403/5xx, traffic, cache hits |
| **Tags/cost center** | `project=learning`, `owner=team-learning` | Cost allocation and operational ownership |

### 8.1. Recommended Interaction Sequence

1. User logs into the application and picks a lesson.
2. The API verifies entitlement (never blindly sign arbitrary file paths supplied by clients).
3. The API maps the resource ID to an **allowed internal path**, then generates a signed URL.
4. Client fetches the URL over **HTTPS** from the CDN domain.
5. POP validates signature/timestamp and rules; if valid, serves cache or fetches from private OSS using its own authorization.
6. Client may send Range requests while scrubbing video; TTL must align with streaming behavior and URL refresh logic.
7. When a URL expires, the app requests a fresh signed URL from the API after re-checking entitlement.
8. Logs, metrics, and alerts monitor failed requests, hit ratio, origin load, and costs.

### 8.2. Choosing Sensible TTLs

| Content Type | Illustrative TTL Range | Trade-off |
| --- | --- | --- |
| Members-only thumbnails | 1–5 minutes | Limits link exposure, requires frequent re-signing |
| Single-download PDFs | 1–10 minutes | Slow downloads or retries may need a fresh URL |
| Segmented video streaming | 5–15 minutes depending on playback | Balances Range/segment requests against refresh frequency |
| Public files with no access restrictions | May not require signing | Reduces complexity when content is genuinely public |

These ranges are **examples**, not mandatory defaults. Overly short TTLs cause 403s during large-file retries or Range seeks; overly long TTLs leave leaked links usable longer. Measure real client patterns and revocation policies when choosing.

### 8.3. General Failure Resilience

If the URL-issuing API fails while content remains cached at POPs, clients cannot obtain new URLs. Therefore:

- Run the authorization API with appropriate HA across ECS/ACK/ALB.
- Enforce UTC/NTP clock synchronization on signing servers and monitor drift.
- Maintain a key-rotation plan and backups of signing type/TTL configurations.
- Ensure cache keys are not user-scoped when objects are shared across authorized buyers.
- Set OSS object retention, versioning, and backup policies per business requirements.
- Prepare rollback steps in case edge signing config changes before all backends switch to the new type.

## 9. Configuration Workflow via the Alibaba Cloud Console

Menu names below refer to **Alibaba Cloud CDN**; DCDN/ESA have different UIs and capabilities. Operate only on authorized lab resources and never put real keys into public examples.

### Step 1 — Prepare Origin and Domain

1. Create a **private** OSS bucket and upload a test file (e.g., `demo/hello.txt`), or prepare an ECS/ALB origin.
2. Add accelerated domain `media.example.com` in the CDN console; configure the OSS bucket as origin with the proper origin type.
3. Verify domain/DNS ownership and create a **CNAME** from `media.example.com` to the CDN-provided DNS target.
4. Verify the domain shows Active and DNS resolves properly.

### Step 2 — Enable HTTPS at the Edge

1. Navigate to **CDN → Domain Names → Manage → HTTPS**.
2. Enable HTTPS Secure Acceleration and attach the certificate for `media.example.com`.
3. Configure TLS versions/cipher policies and appropriate HTTP→HTTPS redirects.
4. If the origin is an HTTPS web server, enable **Origin Protocol Policy = HTTPS** and verify origin TLS/certificates.
5. Test with `curl` against the real domain and set certificate expiry monitoring.

### Step 3 — Allow CDN to Fetch Private OSS

1. Open **Origin Fetch** and locate **Alibaba Cloud OSS Private Bucket Access**.
2. Verify or grant CDN authorization via RAM/STS per docs with least privilege.
3. Enable private bucket origin fetch for the target domain, confirming bucket/account mode.
4. Test fetching through the CDN; while URL signing is still off, content **may be publicly accessible on the CDN domain**, so test only with non-sensitive files.
5. Never switch the bucket to `public-read` to work around an origin permission failure.

### Step 4 — Configure URL Signing at the Edge

1. In **CDN → Domain Names → Manage → Access Control → URL Signing**, enable signing.
2. Select **Type A** if the backend signs with Type A; both sides must match.
3. Set secure **Primary Key/Secondary Key** values and TTL, e.g., **300 seconds** for the lab.
4. Configure the backend signer with the identical key and canonical string logic.
5. Use the **Signed URL Generator** in the console to cross-check backend-generated URLs.
6. Verify **missing signature → 403**, **invalid signature → 403**, **expired → 403**, and **valid URL → 200/206** when the object exists.

**Never enable URL signing on a live domain serving millions of unsigned links without a migration plan.** Immediately upon enabling, unsigned requests are rejected, causing a widespread outage.

### Step 5 — Add Anti-Abuse Rules

Depending on requirements:

- Enable a **Referer allowlist** to curb third-party hotlinking after verifying impact on Referer-less clients.
- Apply IP/UA rules for known partner ranges or specific client types.
- Enable WAF/rate limiting/bot protection on supported edge products.
- Use remote auth when access depends on time-varying session/entitlement state.

Every new rule requires an **allow/deny** test suite, log verification, and a rollback plan for false positives.

### Step 6 — Monitor, Verify, and Operate

Inspect CDN access logs, Origin Fetch logs/OSS access logs, cache hit ratio, data transfer, 403s by cause, 4xx/5xx, and HTTPS request costs. Enforce log retention and masking/redaction for signed URLs so secrets or bearer URLs are not exposed broadly.

## 10. Testing URL Signing and Edge Access Control

Minimum pre-production test matrix:

| Test Case | Sample Request | Expected Outcome |
| --- | --- | --- |
| Valid, unexpired URL | GET file via CDN with valid `auth_key` | 200, or 206 for Range |
| Missing signature | GET same file without `auth_key` | 403 at edge |
| Single-character tampered signature | Alter one character in `md5hash` | 403 |
| Expired timestamp | Request with URL past TTL | 403 |
| Altered path after signing | Reuse file A's signature for file B | 403 |
| Client alters encoding | Change path percent-encoding | Usually 403 if canonical path differs |
| Direct anonymous OSS access | GET object from private OSS endpoint | 403 |
| Edge HTTPS | GET `https://media.example.com` | Valid TLS, accurate content |
| HTTP redirect | GET `http://media.example.com` | 301/302 to HTTPS if enabled |
| Valid auth but blocked origin | Valid signed URL while CDN lacks OSS permission | Origin permission error / 403 or 5xx depending on case |
| Disallowed Referer | Request from outside allowlist | Blocked when rule applies |
| Direct ECS origin bypass | Request origin directly bypassing CDN | Restricted per origin policy |
| Cache hit across two distinct signed URLs | Two valid signed URLs for the same object | Cached resource shared under verified cache key |

Example `curl` checks after generating signed URLs in the backend or console:

~~~bash
# Actual signed URL; do not paste into public logs
curl -I "https://media.example.com/demo/hello.txt?auth_key=REPLACE_WITH_VALID_VALUE"

# Unsigned URL: expect edge denial when signing is enabled
curl -i "https://media.example.com/demo/hello.txt"

# Range request test for media files
curl -i -H "Range: bytes=0-1023" \
  "https://media.example.com/videos/demo.mp4?auth_key=REPLACE_WITH_VALID_VALUE"

# HTTP redirect check
curl -I "http://media.example.com/demo/hello.txt"
~~~

Note that some CDNs return different status codes for **HEAD** vs. **GET** depending on origin, rules, and policies. For access-control testing, verify real GET requests as well. The placeholder **`REPLACE_WITH_VALID_VALUE`** is not a valid signature; replace it with a URL issued by your lab system.

### 10.1. Testing Clocks and Expiration

1. Synchronize UTC/NTP time on the signing server.
2. Generate a short-lived signed URL and record issuance timestamp (never log secrets).
3. Send a request before expiration → expect success.
4. After `timestamp + TTL` elapses, send a **new request** → expect 403.
5. Issue a fresh URL for the same file → succeeds again if user remains entitled.

A URL already used for a download before expiration does not retract bytes already received by the client or local copies. For Range/segmented video, any new request issued after expiration requires a fresh URL.

### 10.2. Testing Key Rotation

In the lab, exercise the rotation workflow:

- Key A signs and POPs accept it.
- Add Key B in CDN while keeping A accepted via primary/secondary mechanism.
- Switch backend to sign with B; new URLs succeed.
- After Key A's URL TTL expires, remove A; confirm old URLs fail while B continues working.

If rotation immediately triggers widespread 403s, roll back to a compatible key set and investigate whether key exposure or desynchronization occurred before re-attempting.

## 11. Diagnosing 403, TLS, and Cache Miss Issues

### 11.1. 403 at Edge vs. 403 at Origin

The same HTTP 403 status can originate from multiple places:

| Symptom | Hypothesis | Evidence to Check |
| --- | --- | --- |
| Missing `auth_key`, CDN returns 403 | URL signing active | CDN Access Control, auth headers/logs |
| `auth_key` present yet 403 | Wrong key, type, URI, timestamp, or TTL | Signed URL Generator, clock logs, canonical path |
| Error info **`denied by req auth`** | CDN URL authentication rejected request | **`X-Tengine-Error`** header if present, CDN logs |
| Only private OSS files return 403 | CDN lacks origin fetch permission | RAM/STS, bucket policy, OSS AccessDenied |
| 403 after enabling private OSS origin fetch | OSS query signature clashes with `Authorization` header | Origin-fetch query string and private bucket access config |
| 403 after enabling Referer policy | Referer missing or outside allowlist | `Referer` header, rules, and precedence |
| 403 from WAF | Custom/managed rule blocked request | WAF event logs and rule ID |
| URL worked initially, then 403 | Timestamp expired or key rotated | Server/CDN clocks, TTL, active key |
| Origin returns 200 yet client fails to download | Edge policy, TLS, or cache/rule issue | POP logs compared against origin |

CDN docs note inspecting the **`X-Tengine-Error: denied by req auth`** header to distinguish missing `auth_key`, wrong `md5hash`, or expired timestamps. Header presence depends on the product and processing path, so never treat absence of that header as proof that the CDN did not block the request.

### 11.2. TLS Errors

If browsers report untrusted certificates or hostname mismatches:

1. Check the certificate on the **CDN domain** (SAN, chain, expiration).
2. Confirm DNS CNAME points to the proper accelerated domain without stale records.
3. Verify enabled TLS versions/ciphers support target clients.
4. For **origin fetch 502/5xx**, separately verify HTTPS origin policy, SNI/Host, origin certificate, port, and firewalls.
5. Check for redirect loops caused by edge and origin enforcing incompatible redirect rules.

### 11.3. Low Cache Hit Ratio or Rising Origin Costs

Common causes:

- Desynchronized signing type/key between edge and backend causing high 403 rates.
- Cache key retaining authentication query parameters or unnormalized image queries, fragmenting cache.
- Backend attaching varying query strings for the same base object without CDN normalization.
- Short cache TTLs or active bypass rules.
- Desynchronized toggling of URL signing: per CDN docs, **disabling signing on the CDN while clients still send signing parameters** can stop the CDN from stripping those parameters, forwarding distinct requests to the origin and spiking cache misses and costs.
- Shifting traffic to HTTPS plus WAF/bot challenges increases request-processing charges.

When purging or prefetching, supply URLs **matching the effective cache key**. Do not paste arbitrary signed URLs into purge requests if the purge tool does not automatically strip signatures. Document domain canonicalization and query filtering clearly for consistent operations.

## 12. Availability, Security, and Cost

### 12.1. Metrics to Monitor

| Metric/Log | Interpretation | Action |
| --- | --- | --- |
| **Edge 403s by cause** | Invalid signature, expired, Referer/IP/WAF block | Separate abuse from backend signing bugs |
| **Origin 4xx/5xx** | Errors from OSS/ALB/ECS | Check origin permissions, TLS, backend, and connectivity |
| **Request/byte hit ratio** | Proportion of requests/bytes served from POPs | Tune cache TTLs and cache keys |
| **Origin fetch traffic and requests** | Load and fees hitting origin | Optimize cache, mitigate stampedes |
| **HTTPS request count** | TLS requests handled by CDN | Forecast HTTPS acceleration fees |
| **Bandwidth/data transfer** | Internet egress and origin-fetch volume | Forecast costs, monitor bursts and abuse |
| **WAF/rate limit events** | Blocked/challenged requests | Tune rules to minimize false positives |
| **Certificate expiration** | Certificates nearing expiry | Alert and renew ahead of deadline |
| **Signed URL issuance/validation failures** | Key, clock, or encoding mismatches | Inspect signing servers and console |
| **Latency and origin error rate** | Real delivery quality | Debug network, app, or caching bottlenecks |

**Costs to model:** CDN data transfer, static HTTPS requests, origin fetches, OSS storage/GETs, certificates, WAF/ESA/rate limiting per plan, log retention, remote authentication servers, and supporting links. **URL signing itself carries no separate feature fee** per 2026 CDN docs, yet rejected requests can still consume billed traffic/HTTPS processing.

### 12.2. Illustrative Resource Estimation Formula

Suppose in one day:

- **1,000,000 requests** hit the CDN domain.
- **90% request cache hit ratio**.
- Average file size is 200 KB with similar size distributions across hits and misses.

Then:

\[
\text{Origin fetch requests} \approx 1,000,000 \times (1 - 0.9) = 100,000
\]

Under these simplified assumptions, roughly **20 GB** is fetched from the origin if each miss pulls 200 KB, compared to roughly **200 GB** client data transfer before overhead. This is an **estimate**, because byte hit ratios can diverge from request hit ratios, and compression, HTTP Range, invalidation, and errors alter real figures.

Never calculate USD estimates without **current unit prices** and serving regions; prioritize tracking actual billing and configuring budgets/alerts by project/cost center.

### 12.3. Minimum Security Checklist

1. Private OSS origin; CDN granted read-only access via appropriate mechanism.
2. CDN domain enforces **HTTPS** with valid certs; HTTP→HTTPS redirect enabled if policy requires.
3. Origin fetch uses **HTTPS** where end-to-end encryption is required, with verified origin certificates.
4. Private content on CDN protected by **URL signing** or equivalent authorization.
5. Secret keys stored on trusted backends with rotation and strict access control.
6. URL-issuing APIs authenticate users, check entitlements, and enforce anti-abuse limits.
7. Per-user resources never accidentally enter shared caches.
8. ECS/ALB origins have no unprotected public bypass path.
9. Logging and alerts track 403/5xx, TLS, traffic, and costs.
10. Automated/manual tests cover unsigned, wrong-signature, expired, direct-origin, cache-hit, and key-rotation cases.

## 13. Comprehensive Lab: Delivering Authorized Video on Alibaba Cloud

**Scenario:** An online learning platform uses a Spring Boot app on ECS or ACK to manage course entitlements. Videos reside in a **private OSS bucket**, accelerated by Alibaba Cloud CDN. Enrolled learners receive **5-minute** signed URLs; unenrolled users cannot watch.

### Task A — Architecture Design

Draw a diagram covering:

- Client, DNS CNAME to accelerated domain **`media.example.com`**.
- CDN POP, HTTPS certificate, URL signing, and cache.
- Spring Boot API verifying login/entitlement before issuing signed URLs.
- Private OSS origin and CDN origin-fetch permissions.
- Monitoring/alerting and direct-origin protection policy.

Create an ownership matrix assigning responsibility for: application authorization, signing keys, RAM/OSS permissions, edge certificates, origin certificates, cache TTL, URL TTL, and budget.

### Task B — Parameter Selection and Justification

| Parameter | Reference Lab Value | Question to Answer |
| --- | --- | --- |
| Edge HTTPS | Enabled, matching domain cert | Is HTTP redirected? |
| Origin | Private OSS | Does CDN have STS/role bucket read permission? |
| Signing type | **A** | Do backend and CDN share the exact type/key? |
| URL TTL | 300 seconds | Is this enough for downloads or video segments? |
| Cache TTL | E.g., 1 hour for shared videos | Does the cache key strip the signature? |
| Referer rule | Optional supplementary layer | Will Referer-less clients be falsely blocked? |
| Rate limit | On URL-issuing API and available edge controls | How should thresholds be set against abuse? |
| Logging | Enabled as needed | Should signatures be masked and retention capped? |

Every choice must include justification—for instance, why cache TTL **differs** from URL TTL, and why URL signing alone does not stop users from sharing links within the 300-second window.

### Task C — Functional Verification

In an authorized lab environment:

1. Confirm OSS bucket is private and direct anonymous GETs are denied.
2. Enable CDN private origin fetch and verify CDN retrieves the test file.
3. Enable HTTPS and verify certificate, redirects, and TLS policy.
4. Enable Type A signing with a test key protected on the backend.
5. Cross-check backend URLs using the Signed URL Generator.
6. Test valid, unsigned, invalid-signature, path-altered, and expired requests.
7. Request two distinct valid signed URLs for the same object to verify cache key/hit behavior.
8. Exercise key rotation and document rollback steps.
9. Review access logs, 403s, 5xx, origin fetches, cache hits, and costs.

Create/delete resources only in your assigned lab environment and tear down afterward. Without an account or budget, complete the test matrix via configuration diagrams and documented predictions without incurring charges.

### Task D — Failure Scenario Analysis

| Scenario | Possible Cause | Investigation / Remediation |
| --- | --- | --- |
| Valid link from API yet CDN returns 403 | Wrong key, type, timestamp, canonical URI | Compare with Signing Generator, logs, and clocks |
| All clients get 403 right after enabling signing | Frontend still requests unsigned URLs | Cut over frontend/backend systematically; roll back if needed |
| CDN URL works while direct OSS returns 403 | Private OSS authorized for CDN only | Intended state provided edge controls are active |
| Files downloadable via CDN without signature | URL signing disabled on target domain/rule | Audit all accelerated domains and path rules |
| Only certain files get 403 from OSS | Permissions, object key, signature conflict | Check OSS `AccessDenied`, origin host/path, and roles |
| Video fails with 403 when scrubbing after 5 minutes | New Range request uses expired URL | Re-issue signed URL after auth check; tune TTL if appropriate |
| 403 spikes abnormally after key rotation | Primary/secondary desync | Check both sides and execute phased rotation |
| CDN serves another user's profile content | Cache key lacks user isolation, private response cached | Disable caching for personal content, fix policy, run leak response |
| Origin costs spike after disabling signing | Clients still send signing params, causing misses | Synchronize disabling signing on backend/client and CDN |

### Completion Criteria

Learners succeed when they accurately explain **two-hop HTTPS**, **three permission layers (application/edge/origin)**, implement and verify URL signing, distinguish URL TTL from cache TTL, protect private OSS, explain why Referer is insufficient for paid assets, and deliver a logging/monitoring/cost matrix.

## 14. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling HTTPS only and assuming files are private | Anyone with the URL can read them | Add edge URL signing/authorization |
| Enabling HTTPS on CDN while origin uses HTTP | POP→origin hop is unencrypted | Configure origin HTTPS as needed |
| Origin certificate expires while edge cert stays valid | Origin fetches fail with TLS/5xx | Manage both certificate lifecycles separately |
| Enabling cert but forgetting HTTP redirect | Clients can still access over HTTP | Configure force HTTPS/HSTS appropriately |
| Embedding URL signing secrets in frontend | Anyone can forge signed URLs | Sign only on trusted backends |
| Issuing signed URLs with overly long TTLs | Shared links remain usable across TTL | Use short TTLs, rotation, or remote auth |
| Using OSS presigned URLs as CDN `auth_key` | POP cannot validate per CDN rules | Use CDN URL signing and separate origin fetch auth |
| Setting OSS bucket to public to fix 403 | Origin accessible directly bypassing edge | Enable private bucket origin fetch with proper permissions |
| Letting CDN fetch private OSS without edge auth | Private content becomes public on CDN domain | Enable URL signing or proper authorization |
| Treating Referer as unforgeable identity | Hotlinking/unauthorized reads persist | Use signed URLs or remote auth |
| Combining URL signing and shared caching for per-user invoices | Cross-user personal data leakage | Bypass cache, `no-store`, verify entitlement |
| Signing uncanonicalized paths | URLs with spaces/Unicode return 403 | Standardize percent-encoding on both sides |
| Ignoring image query params in cache | CDN serves wrong size/variant | Retain required business query params in cache key |
| Deleting old key before URL TTL expires | Legitimate users get 403 | Execute phased primary/secondary rotation |
| Turning on signing directly on live prod domain | All existing unsigned links fail with 403 | Roll out signed URLs to clients/backends first; canary test |
| Turning off signing only on CDN | Leftover signing params cause misses and origin spikes | Synchronize changes across app and CDN |
| Ignoring blocked traffic | 403/HTTPS requests still generate costs | Enable logs, alerts, and budgets |
| Assuming CDN blocks direct origin access | Users bypass edge via origin domain/IP | Enforce dedicated origin access controls |

## 15. Self-Check Questions

**1. Which segments does HTTPS on a CDN protect?**

An accelerated domain's HTTPS certificate protects **client→POP**. To encrypt **POP→origin** as well, configure origin protocol HTTPS and verify origin TLS/certificates.

**2. If an OSS bucket is private and the CDN has origin-fetch permissions, can anyone who knows the CDN URL read the file?**

Yes, if **edge access control is not enabled**, because the CDN is authorized to pull the file. You need URL signing or matching authorization for private resources.

**3. Why is a Referer allowlist alone insufficient to protect paid videos?**

`Referer` can be missing or spoofed and proves neither identity nor entitlement. Signed URLs or business authorization must control access.

**4. How does CDN URL signing differ from OSS presigned URLs?**

CDN POPs validate URLs against CDN-configured secrets/types; OSS presigned URLs are validated by OSS endpoints. Their signatures are distinct and non-interchangeable.

**5. What components make up Type A?**

Type A puts **`timestamp-rand-uid-md5hash`** in **`auth_key`**. The hash is computed from URI, timestamp, rand, uid, and PrivateKey in the order defined by Type A docs.

**6. Signed URL TTL = 5 minutes, cache TTL = 1 hour. After 10 minutes the object is still cached—can the old link still download it?**

New requests using the expired signed URL must be rejected, even while the object remains in POP cache.

**7. Why can two different signed URLs for the same file still hit the cache?**

Once validated, the CDN strips auth parameters to build the cache key from the base URL; authorized requests can share the cached object.

**8. Why is URL signing insufficient for instant user revocation within the TTL window?**

A valid signed URL is a bearer capability. When immediate revocation is required, shorten TTLs or use an online auth mechanism.

**9. Why can watching a video trigger 403 after a few minutes when seeking?**

Clients issue new HTTP Range/segment requests using the now-expired URL. Implement URL refresh logic or align TTL with streaming behavior.

**10. When seeing a 403, how do you tell whether the CDN or OSS rejected it?**

Inspect edge access logs, URL auth error headers, and signing/Referer/WAF states; if requests pass the POP and fail at origin, inspect OSS access logs, bucket policies, and private origin-fetch permissions.

## 16. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Edge / POP** | CDN presence location serving content near users |
| **Origin** | Content source, such as an OSS bucket or ECS/ALB/ACK |
| **Accelerated domain** | Domain configured for delivery through Alibaba Cloud CDN |
| **TLS termination** | POP terminating and decrypting client-side TLS |
| **HTTPS origin fetch** | CDN using TLS to retrieve content from the origin |
| **Signed URL** | URL embedding a signature and timestamp validated by the POP |
| **TTL (signed URL)** | Time window accepting new requests with a signed URL |
| **Cache TTL** | Duration a POP retains an object in cache |
| **Cache key** | Key mapping requests to stored cache objects |
| **Auth key** | Type A authentication query parameter on Alibaba Cloud CDN |
| **Private OSS origin fetch** | Dedicated CDN permission to read private OSS buckets |
| **Referer hotlink protection** | Request filtering based on referring webpage header |
| **Remote authentication** | POP querying an auth server to authorize requests |
| **WAF** | Web Application Firewall protecting HTTP apps at the edge |
| **Rate limiting** | Capping request frequency under defined conditions |
| **Cache hit ratio** | Proportion of requests served from POP cache |
| **Origin fetch** | POP pulling content from origin when needed |
| **HSTS** | HTTP Strict Transport Security instructing browsers to prefer HTTPS |
| **STS** | Security Token Service issuing temporary security credentials |

## Official Reference Documentation

The links below were checked against Alibaba Cloud documentation updated in **2026**. When implementing, verify the exact CDN/DCDN/ESA edition, Region, plan, and billing terms.

1. [Alibaba Cloud CDN – Configure an HTTPS certificate](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-an-ssl-certificate).
2. [Alibaba Cloud CDN – Configure the origin protocol policy](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-origin-protocol-policy).
3. [Alibaba Cloud CDN – HTTPS troubleshooting guide](https://www.alibabacloud.com/help/en/cdn/user-guide/https-troubleshooting-guide).
4. [Alibaba Cloud CDN – Configure URL signing](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-url-signing).
5. [Alibaba Cloud CDN – Type A signing](https://www.alibabacloud.com/help/en/cdn/user-guide/type-a-signing).
6. [Alibaba Cloud CDN – URL signing examples](https://www.alibabacloud.com/help/en/cdn/user-guide/url-signing-examples).
7. [Alibaba Cloud CDN – Access control overview](https://www.alibabacloud.com/help/en/cdn/user-guide/access-control-overview).
8. [Alibaba Cloud CDN – Referer hotlink protection](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-a-referer-whitelist-or-blacklist-to-enable-hotlink-protection).
9. [Alibaba Cloud CDN – Configure remote authentication](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-remote-authentication).
10. [Alibaba Cloud CDN – Origin fetch from a private OSS bucket](https://www.alibabacloud.com/help/en/cdn/user-guide/grant-alibaba-cloud-cdn-access-permissions-on-private-oss-buckets).
11. [Alibaba Cloud CDN – Access control troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/access-control-troubleshooting-guide).
12. [Alibaba Cloud CDN – Back-to-origin troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/back-to-origin-troubleshooting).
13. [Alibaba Cloud OSS – CDN acceleration](https://www.alibabacloud.com/help/en/oss/user-guide/cdn-acceleration).
14. [Alibaba Cloud ESA – WAF overview](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/waf-overview/).

**Takeaway:** HTTPS encrypts transit, URL signing checks time-bounded access at the edge, and **origin fetch** authorization lets the CDN read source data. A secure design verifies **all three layers**, closes direct origin bypass paths, aligns cache policies with data sensitivity, and monitors both security and costs.
