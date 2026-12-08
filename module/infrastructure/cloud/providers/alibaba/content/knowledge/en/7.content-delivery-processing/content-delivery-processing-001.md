# CDN and Content Delivery Model from Origin on Alibaba Cloud

## 1. Why Do We Need a CDN?

Suppose an online learning platform stores images, CSS, JavaScript, PDFs, and lecture videos on an **origin** located in an Alibaba Cloud region. When many learners from different regions access the platform concurrently, having every request travel back to the origin can cause three problems: **high latency** due to network distance, **heavy load** on the server or storage service, and **data transfer costs** that grow with traffic volume.

A **Content Delivery Network (CDN)** is a geographically distributed network of content delivery nodes. A CDN can store copies (**cache**) of content on nodes close to users and return those copies without repeatedly querying the origin. Alibaba Cloud provides **Alibaba Cloud CDN** for content delivery acceleration; related products such as **Dynamic Content Delivery Network (DCDN)** or **Edge Security Acceleration (ESA)** have different scopes and features and should be chosen based on specific requirements.

This lesson belongs to the **Content Delivery and Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. This knowledge supports building and operating Alibaba Cloud systems with ECS, VPC, OSS, databases, containers, serverless, security, monitoring, and cost control.

After completing this lesson, learners will be able to:

1. Distinguish between **client, DNS, CDN edge, origin, back-to-origin, and cache**.
2. Draw the flows for **cache hit**, **cache miss**, **cache expiry**, and **origin fetch**.
3. Choose an appropriate origin: **OSS, ECS/ACK behind a load balancer, or an existing HTTP service**.
4. Design domains, HTTPS, cache keys, TTLs, headers, private access, and content refresh mechanisms.
5. Test and monitor **hit ratio**, latency, origin load, errors, bandwidth, costs, and incidents.
6. Build a secure and scalable content delivery plan for a Java/Spring Boot application.

## 2. Components of the CDN Model

### 2.1. What Is an Origin?

An **origin server** is the authoritative content source that a CDN needs to retrieve from when it does not have a valid copy to serve at the edge. An origin can be:

- **OSS bucket:** stores images, documents, JavaScript/CSS, download packages, or static content. Bucket permissions and secure origin access must be designed carefully.
- **ECS instance or group of ECS instances behind a load balancer:** serves files and HTTP responses through servers operated by the organization.
- **Application on ACK/SAE or similar service:** the origin can be the HTTP/HTTPS address of the application, usually fronted by a load balancer.
- **Another origin server domain:** used during system migrations, legacy platform integrations, or when connecting another provider.

An origin **is not necessarily a single server**. It can be a backend group, a storage system, or an architecture with failover. The ability to configure multiple origins, health checks, load balancing, and failover depends on the CDN service, related products, and the feature plan in use.

### 2.2. Edge, POP, and Cache

An **edge node** is a server or cluster of servers serving content closer to users than the origin. A **Point of Presence (POP)** is a network location where the provider deploys access-serving components. Providers typically route users to an appropriate node/cluster via DNS or the CDN's routing system.

A **cache** is memory or storage space holding response copies at the edge. Cache states can be:

- **Fresh:** a copy that has not expired according to the TTL policy.
- **Stale/expired:** a copy that has expired under the cache policy and must be revalidated or re-fetched before serving, unless a stale-serving mechanism is configured and supported.
- **Miss:** no copy matching the cache key exists at the handling node.
- **Bypass:** the request is processed without using the cache based on configuration rules or request characteristics.
- **Hit:** a valid copy is available, and the edge can serve it without re-fetching from the origin for that request.

These terms are used to build a mental model. Log headers showing **HIT/MISS/BYPASS** and their exact semantics may vary by provider, product, or cache tier.

### 2.3. Overall Architecture Diagram

~~~mermaid
flowchart LR
    USER["Learner<br/>Browser / App"] -->|"1. Domain lookup"| DNS["DNS"]
    DNS -->|"2. Select appropriate node address"| EDGE["Alibaba Cloud CDN<br/>Edge / Cache"]
    USER -->|"3. HTTPS request"| EDGE
    EDGE --> DECISION{"Cached copy<br/>still valid?"}
    DECISION -->|"Yes: HIT"| USER
    DECISION -->|"No: MISS / Expired"| ORIGIN["Origin<br/>OSS / ALB / ECS / ACK"]
    ORIGIN -->|"4. Content + Cache-Control / ETag"| EDGE
    EDGE -->|"5. Return response and cache if valid"| USER
    OBS["Metrics / Logs / Billing"] -.-> EDGE
    OBS -.-> ORIGIN
~~~

*This is a logical diagram. DNS decides where the client connects; it does not download content. A CDN may use multiple cache tiers, but learners only need to understand two roles: the edge serving users and the origin holding the source data.*

### 2.4. Distinguishing CDN from Adjacent Components

| Component | Primary Problem Solved | Relationship with CDN |
| --- | --- | --- |
| **DNS** | Resolves a domain name to service addresses | Directs users to the CDN network; does not store files itself |
| **CDN** | Distributes, caches, and reduces content latency | Can return responses at the edge or fetch from the origin |
| **Load balancer** | Distributes requests to origin backends | Placed behind the CDN to receive cache-miss requests or uncacheable content |
| **OSS** | Stores source objects | A common origin for static content |
| **ECS/ACK** | Runs HTTP servers and applications | Can provide an origin or dedicated APIs |
| **WAF/anti-DDoS** | Protects against malicious traffic and attacks per supported features | Can be integrated/supplemented; requires configuring the corresponding product |
| **Global Accelerator** | Optimizes network paths to origin services in supported scenarios | Fits different needs; does not automatically replace CDN caching |
| **PrivateLink/VPC endpoint** | Private connectivity to services over VPC | Solves private connectivity; not an Internet-facing user cache network |

Do not equate a **CDN with TLS** to a system that already has full WAF, bot protection, business-level authorization, or protection against all attack types.

## 3. Request Journey: Cache Hit, Miss, and Origin Fetch

### 3.1. First-Time Cache Miss

For example, a browser requests:

~~~http
GET /assets/course-cover-v3.webp HTTP/1.1
Host: static.example.com
Accept: image/avif,image/webp,image/*
~~~

If the edge does not yet have a matching version:

1. The client resolves **static.example.com**. The domain's DNS points to the CDN hostname provided by the service (usually via a subdomain CNAME).
2. The client establishes an HTTPS connection to the CDN network. The edge terminates TLS and identifies the rules for the domain/path.
3. The CDN builds a **cache key** from configured fields, such as the domain and path.
4. The edge finds no valid copy (**MISS**), so it sends a request to the origin based on the configured **origin address, origin protocol, port, and Host header**.
5. The origin returns the content and metadata such as **Content-Type, Cache-Control, Last-Modified, and ETag** if present.
6. The CDN decides whether to store a copy and for how long based on service rules and configuration, then returns the content to the client.
7. Subsequent requests matching the same cache key can be served from the cache while the copy remains valid.

**Back-to-origin** or **origin pull** is the step where the CDN queries the origin to retrieve content, performed on a cache miss, when an expired cache needs refreshing, or under specific workflows. Not all responses are cached: policies, HTTP methods, response status codes, content size, headers, and product limits can all affect cacheability.

### 3.2. Cache Hit

On subsequent accesses, if the cache key matches and the copy is still valid, the edge serves the content directly **without querying the origin for that request**. This can:

- Reduce RTT from the edge to the origin.
- Reduce back-to-origin request counts and bandwidth.
- Help the origin withstand traffic spikes for cacheable content.
- Reduce pressure on ECS/ACK and internal file-serving components.

A **cache hit does not guarantee unconditionally low latency**: DNS, TLS, the user's ISP, file size, edge health, and last-mile connectivity still matter.

### 3.3. Cache Expiration and Updates

When the TTL expires, the CDN must check or re-fetch the copy according to rules. Depending on the product and configuration, it may:

- Query the origin and receive a new content version.
- Use an HTTP conditional request with **If-None-Match/ETag** or **If-Modified-Since/Last-Modified** when supported, resulting in **304 Not Modified** if the old copy is still valid.
- Use **stale-while-revalidate**, **stale-if-error**, or equivalent mechanisms if supported by the product and policy; do not assume every CDN domain has these capabilities by default.

Updating a file in OSS or on ECS **does not necessarily cause all edge caches to change immediately**. Therefore, cache policies and URL versioning are part of the application deployment process.

### 3.4. Illustrative Sequence Diagram

~~~mermaid
sequenceDiagram
    participant B as Learner Browser
    participant E as CDN Edge
    participant O as OSS / Origin
    B->>E: GET /assets/logo.ab12.webp
    Note over E: Cache key not present
    E->>O: Origin fetch
    O-->>E: 200 OK + Content-Type + Cache-Control
    E-->>B: 200 OK, image content
    B->>E: GET /assets/logo.ab12.webp
    Note over E: Cache HIT, TTL still valid
    E-->>B: 200 OK, served from cache
    Note over E: TTL expired, refresh needed per policy
    B->>E: GET /assets/logo.ab12.webp
    E->>O: Revalidate / re-fetch from origin
    O-->>E: 304 Not Modified or 200 new version
    E-->>B: Appropriate response
~~~

*Conditional requests and 304 responses are an illustrative branch when supported by the origin and CDN product. Actual sequences may vary across multiple cache tiers and refresh mechanisms.*

## 4. Cache Key, TTL, and Content Correctness

### 4.1. What Is a Cache Key?

A **cache key** determines which requests can share the same cached copy. An intuitive model is:

~~~text
cache_key ≈ scheme + hostname + path + query-related-settings + selected-headers
~~~

However, **the actual cache key depends on the product configuration**; not all fields above are included by default. Some systems have rules to drop/keep/sort URL parameters, header-based variants, or dedicated policies.

For example:

~~~text
/assets/banner.jpg
/assets/banner.jpg?v=1
/assets/banner.jpg?v=2
/assets/banner.jpg?campaign=abc
~~~

- If all query strings are ignored, these URLs may point to the same cache object; this is **inappropriate** when the **v** parameter selects the content version.
- If every parameter creates a new cache key, a tracking parameter like **campaign** can cause cache fragmentation, increase misses, and drive up origin traffic.
- If the system serves different images based on **Accept** or format variants, you must verify how the CDN differentiates responses so clients do not receive the wrong format.

**Principle:** the cache key must distinguish every request that produces a **different response in content or access permissions**, while avoiding distinguishing requests that differ only by tracking parameters that do not alter the content.

### 4.2. TTL and Cache-Control

**Time To Live (TTL)** is the duration a cached copy is considered fresh under cache rules. Several important HTTP response headers include:

| Header | General Meaning | Notes |
| --- | --- | --- |
| `Cache-Control: max-age=3600` | Maximum cache age of 3,600 seconds for caches honoring this header | Check whether CDN rules override this |
| `Cache-Control: public` | Response may be stored in shared caches per HTTP semantics | Do not use for personal data |
| `Cache-Control: private` | Response is intended for a client's private cache, not shared caches | Suitable for many pages containing user-specific data |
| `Cache-Control: no-store` | Do not store the response in any cache | Use for sensitive content, tokens, and dynamic APIs when needed |
| `Cache-Control: no-cache` | May be stored, but must be revalidated before reuse | **Does not mean** completely forbidden to store |
| `s-maxage=...` | TTL for shared caches such as a CDN if supported/honored | Can differ from browser TTL |
| `ETag`, `Last-Modified` | Metadata supporting copy revalidation | Does not guarantee the CDN will always send conditional requests |
| `Vary` | Lists request headers that may alter the response | Must verify that the CDN supports the required variants |

Example response from an origin for a **hash-named** asset:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=31536000, immutable
ETag: "build-6d4c2"
~~~

Here, a very long TTL is appropriate because **the content never changes under the same URL**. If the same filename is overwritten with different content, users may continue receiving the old version until the cache expires or is refreshed.

### 4.3. Suggested TTL Matrix for a Learning Application

| Content Type | Example URL | Sample Strategy | Risks to Handle |
| --- | --- | --- | --- |
| Build-hashed JS/CSS | `/assets/app.6d4c2.js` | Long TTL; change URL when content changes | Keep old assets long enough for cached HTML pages |
| Unchanging static images | `/images/course-cover-v5.webp` | Relatively long TTL, versioned URL | Image updates require a new URL or invalidation |
| HTML shell / index | `/index.html` | Short TTL or revalidate per policy | Do not keep HTML pointing to deleted assets |
| Public course catalog | `/public/catalog.json` | Short TTL if business logic tolerates slight staleness | Tuition/status updates must reflect on time |
| Learner profile API | `/api/me` | Bypass CDN cache; return `no-store` appropriately | Cross-account data leakage |
| Login/token API | `/auth/*` | Do not cache in shared cache | Credential exposure |
| Private study files | `/private/lesson-101.pdf` | Authentication and time-limited delivery; separate cache design | Unauthorized users guessing or sharing URLs |
| Segmented video | `/video/course-x/segment-01.m4s` | Cache content/segments appropriately, check permissions | Private access, Range requests, segment versioning |

These are **design suggestions**, not Alibaba Cloud CDN default TTLs. Real TTLs must follow change frequency, data freshness obligations, cache policies, popularity, and client behavior.

### 4.4. Cases That Should Not Be Cached

**Do not cache responses containing personal information** such as profiles, exam scores, invoices, or tokens when the response depends on a session, cookie, or Authorization header without a clearly proven isolation design. Be especially cautious with:

- `Set-Cookie` headers and authentication cookies.
- Query parameters like `userId`, `tenantId`, `token`, or secret parameters.
- GET APIs that look "read-only" but return different results depending on user permissions.
- 401/403 error responses or login pages if stored in a public cache.
- Redirects containing sensitive parameters or destinations that vary by user.

**HTTPS only protects data in transit; it does not guarantee that a CDN cache isolates data per user.** You must clearly define which cache layer is allowed to store responses and verify that there is no cross-user cache leakage.

## 5. Choosing an Origin on Alibaba Cloud

### 5.1. OSS as an Origin for Static Content

This model is suitable for distributing images, public documents, front-end code, and infrequently changing content:

~~~mermaid
flowchart LR
    B["Browser / Mobile"] --> CDN["Alibaba Cloud CDN"]
    CDN -->|"Origin fetch on MISS"| OSS["OSS Bucket<br/>assets & documents"]
    WEB["CI/CD / Content pipeline"] -->|"Upload new version"| OSS
    WEB -. "Change URL / purge as needed" .-> CDN
    OBS["Metric & Log"] -.-> CDN
~~~

Advantages:

- The origin is object storage and does not depend on the lifecycle of a single ECS instance.
- Separate cache rules can be applied to images, JS/CSS, HTML, and downloadable files.
- Easy integration with asset upload pipelines from build systems.
- OSS access permissions can be controlled via RAM roles, bucket policies, and appropriate mechanisms.

You must decide between a **public or private bucket**. If the bucket is private, the CDN must have a supported **origin authentication/origin access** mechanism or a configuration designed for controlled access; do not assume the CDN can read a private bucket simply because it was declared as the origin. Origin access controls must be tested against direct requests bypassing the CDN.

### 5.2. ECS, ACK, and Load Balancers as Origins

When content is generated by an application, you can use:

~~~mermaid
flowchart LR
    USER["User"] --> CDN["Alibaba Cloud CDN"]
    CDN -->|"MISS / Bypass"| ALB["Load Balancer"]
    subgraph VPC["Alibaba Cloud VPC"]
      ALB --> APP1["Spring Boot A"]
      ALB --> APP2["Spring Boot B"]
      APP1 --> DB[("RDS / business data")]
      APP2 --> DB
    end
~~~

This fits pre-rendered public pages, backend-generated resources, service-processed images, or content requiring origin logic. However, you should not let the CDN cache all Spring Boot output by default, because APIs may depend on cookies, permissions, or mutable data.

You should separate hostnames:

- **`static.example.com`** → CDN → OSS: cacheable static assets.
- **`api.example.com`** → API Gateway/ALB/application (or an appropriate dynamic acceleration service) → Spring Boot: authenticated business requests with very strict cache rules.
- **`www.example.com`** → CDN or an appropriate web platform for public resources and HTML per policy.

Separating hostnames simplifies caching configuration, security, and observability. Some organizations use path-based routing on a single hostname if the product supports it, but every request type still requires testing.

### 5.3. Origin Address, Host Header, HTTPS, and Back-to-Origin Connectivity

When configuring an origin on Alibaba Cloud CDN, determine:

| Setting | Question to Answer |
| --- | --- |
| Origin address | Which FQDN, IP, or OSS endpoint does the CDN query? |
| Origin type | OSS, domain, or IP? Are there product/region restrictions? |
| Origin protocol | HTTP or HTTPS; is encryption to the origin required? |
| Origin port | Which port is used? Are there matching listener and security rules? |
| Origin Host | Should the HTTP `Host` header be the CDN domain or the origin hostname? |
| TLS SNI/certificate | Which name must the origin certificate match? |
| Timeout/retry | When the origin is slow/down, how long does the edge wait and how does it retry? |
| Multiple origins/failover | Can it be configured, and has failover actually been tested? |

Specifically, if the CDN is configured with **`static.example.com`** while the origin server serves the virtual host **`origin.internal.example.com`**, the backend may return **404**, redirect incorrectly, or fail TLS when Host/SNI do not match. You must explicitly configure and test **origin Host** behavior and certificate hostname verification per service mechanisms—never disable TLS verification to hide errors.

### 5.4. Preventing Requests from Bypassing the CDN

If an origin has a public endpoint, clients that know its address can access it directly and bypass edge controls at the CDN. Measures depend on the origin type:

- For private OSS, use the supported **CDN origin access** mechanism, keep a restrictive bucket policy, and verify that direct URLs are denied.
- For ECS/ALB origins, evaluate network access controls, official back-to-origin IP lists if maintained and updated, managed origin-request authentication secrets/headers, or mTLS if supported by the platform.
- Do not hardcode a "secret" header on the client to protect the origin: clients can be inspected or spoofed.
- Implement WAF/rate limiting and application-level authentication aligned with risk scope; CDN caching does not replace these layers.
- Restrict RAM permissions for anyone editing DNS, CDN domains, origins, bucket policies, and certificates.

**Note:** CDN/back-to-origin node IPs can change; do not hardcode an outdated IP list and treat it as a permanent solution. Follow updated documentation and product capabilities.

## 6. Domains, DNS, and HTTPS

### 6.1. Configuring a Delivery Domain

A common workflow:

1. Prepare the origin and verify that content is accessible via permitted mechanisms.
2. Add an **accelerated domain name** to Alibaba Cloud CDN, for example **`static.example.com`**.
3. Declare the origin (OSS, domain, or IP), origin protocol, and initial policies.
4. Configure a valid HTTPS certificate for the hostname used by clients.
5. Obtain the **CNAME target** assigned by the CDN for the accelerated domain.
6. In the DNS system managing the domain, create a CNAME record from **`static.example.com`** to the provided target.
7. Wait for DNS propagation according to TTL/resolver behavior, then test from multiple networks.
8. Enable logging, monitoring, cache policies, and origin protection, and test before shifting major traffic.

The CNAME target name, domain verification method, certificates, and activation times **depend on the current console and region/product**. Never fabricate a CDN-like target name to put into real DNS.

### 6.2. DNS Is Not the Content Data Path

~~~mermaid
sequenceDiagram
    participant Browser as Client
    participant DNS as Recursive DNS
    participant CDN as CDN Edge
    participant Origin as OSS / ECS Origin
    Browser->>DNS: Lookup static.example.com
    DNS-->>Browser: DNS/CNAME resolution to suitable edge
    Browser->>CDN: HTTPS GET /assets/app.js
    alt Cache hit
        CDN-->>Browser: Return valid copy
    else Cache miss
        CDN->>Origin: Fetch from origin
        Origin-->>CDN: Content
        CDN-->>Browser: Response
    end
~~~

In the normal flow, DNS returns the routing result, while HTTP/HTTPS traffic flows between client ↔ CDN ↔ origin. When changing a CNAME, account for resolver and client DNS caching; there is no guarantee all users switch endpoints immediately.

### 6.3. Subdomains and Apex Domains

CNAMEs typically work well for a **subdomain**, such as `static.example.com`. A DNS zone apex (`example.com`) usually requires mandatory records and cannot use a CNAME in the same way as a subdomain in standard DNS. Some DNS providers support **ALIAS/ANAME/CNAME flattening** or equivalent solutions; check your DNS provider's capabilities and CDN requirements before deploying on an apex domain.

### 6.4. HTTPS and Certificates

Use HTTPS from the client to the CDN to protect the connection. If the CDN queries the origin over HTTP, **the CDN → origin segment remains unencrypted by TLS**, even though the client sees a padlock icon. For sensitive data, evaluate **HTTPS back-to-origin** when supported and verify certificates, SNI, and appropriate ciphers/protocols.

Verify:

- The domain in the address bar matches the certificate.
- HTTP → HTTPS redirects follow policy.
- The certificate chain and validity period are valid.
- Origin TLS works after the CDN sets Host/SNI as configured.
- Embedded resources do not cause **mixed content**.
- Certificate renewal/replacement does not disrupt requests.

Do not put passwords, access tokens, or AccessKeys into a public URL and assume HTTPS makes them safe: URLs can still appear in logs, Referer headers, cache keys, and browsing history.

## 7. Managing Cache When Deploying New Content Versions

### 7.1. Two Update Strategies

**Strategy A: Immutable hashed filenames.**

~~~text
/app.js                 (long caching not recommended if overwritten frequently)
/assets/app.6d4c2.js    (each build changes the hash when content changes)
/assets/app.b72a1.js    (subsequent build version)
/index.html             (returns references to the current build)
~~~

Benefits: old assets can still serve clients running cached old HTML; new assets have new URLs and are treated by the CDN as new cache objects. Index HTML needs a fast-update policy. Keep old assets long enough for clients with open tabs, offline caches, or older app versions still using them.

**Strategy B: Same URL with changing content.**

~~~text
/images/home-banner.jpg  (overwriting a file with the same name)
~~~

When replacing content, you must either accept the remaining TTL window or use **cache refresh/purge** to remove/invalidate the old copy. This can cause origin load spikes if many nodes fetch the new version simultaneously.

In most front-end pipelines, **hashed URLs with long TTLs** minimize the need for broad purges. For resources that must keep a stable URL, maintain a tested cache refresh process.

### 7.2. Purge vs. Prefetch

| Operation | Goal | Considerations |
| --- | --- | --- |
| **Purge/refresh cache** | Remove or invalidate stale cached copies so new requests fetch a valid source | Takes propagation time, has API quotas, can cause origin-fetch spikes |
| **Prefetch / preheat** | Proactively pull content from origin into cache before users access it | Consumes origin bandwidth and may incur charges; apply selectively to hot assets |
| **Change URL via version/hash** | Create a new cache object under an immutable name | Requires updating HTML/manifest and retaining old assets appropriately |
| **Reduce TTL** | Shorten how long cached copies are used | Increases origin revalidations or re-fetches |

Exact naming, **URL purge/directory purge** scope, propagation speed, and quotas depend on the service. Do not assume purging one URL immediately erases every copy across all cache layers, browsers, and intermediate networks.

### 7.3. Safe Release Workflow

Suppose a pipeline releases a new Spring Boot/SPA front-end:

1. Build the front-end to produce hashed assets; verify content and metadata.
2. Upload the new assets to OSS; verify fetches through the permitted origin path.
3. If needed, prefetch large/popular resources within operational thresholds.
4. Deploy the HTML/manifest referencing the new assets with a short TTL or revalidation.
5. Test on the CDN domain from multiple regions/networks: assets exist, HTTPS is valid, no 404s, correct MIME types.
6. Monitor CDN hit ratio, back-to-origin errors, and origin load.
7. On rollback, revert the HTML/manifest to the previous version; ensure old assets have not been deleted.
8. Clean up unused assets only after an appropriate retention period.

### 7.4. Common Purge Mistakes

- Purging the entire domain for a single updated image can spike origin load.
- Uploading new assets while old HTML remains cached prevents users from seeing the update.
- Deleting old assets immediately after release causes 404 errors for users with previously opened tabs.
- Ignoring browser cache: even after a CDN purge, browsers may keep old copies according to the response TTL.
- Overwriting `index.html` and `app.js` simultaneously without a clear release order, causing HTML to reference assets that do not yet exist.

## 8. Securing Content Delivered via CDN

### 8.1. Public Content vs. Authorized Content

A CDN excels at delivering **public, shared** resources, but a learning repository may also contain paid courses or materials restricted to enrolled students. Classify content clearly:

| Content | Safe for Shared Cache? | Appropriate Controls |
| --- | --- | --- |
| Public logo, CSS, JS | Yes | Sensible cache key/TTL and HTTPS |
| Public course cover images | Usually yes | Versioned URLs, anti-hotlink if needed |
| Public brochure PDFs | Yes, when policy allows | Source and access control |
| Paid course videos | Possibly, **if** edge/URL authorization is designed correctly | Expiring URLs/tokens, key management, test expiry/sharing |
| Exam scores, student profiles | Do not share-cache | Backend Authn/Authz, `no-store` or bypass |
| Login/token endpoints | No | Block caching, prevent logging sensitive data |
| Tenant-specific private reports | Only if isolation is proven | Usually bypass unless trusted cache partitioning is designed |

### 8.2. Signed URLs and Signed Cookies

Some services support **URL authentication/token signing** to restrict who can request content during a time window. Conceptual flow:

~~~mermaid
sequenceDiagram
    participant Student as Learner
    participant API as Spring Boot API
    participant CDN as CDN Edge
    participant Origin as OSS / Origin
    Student->>API: Request document link (authenticated)
    API->>API: Verify student/course entitlement
    API-->>Student: Signed URL with expiration
    Student->>CDN: GET document with signature
    CDN->>CDN: Validate token / expiration per config
    alt Valid token
        CDN->>Origin: Fetch if no valid cache exists
        Origin-->>CDN: File
        CDN-->>Student: File
    else Invalid token
        CDN-->>Student: Deny
    end
~~~

**Mandatory requirement:** this approach is only valid if **the CDN validates the token before returning a cache hit**, preventing an invalid token from accessing an existing cached copy. Verify how tokens interact with the cache key, URL scope, expiration time, signing secret, clock skew, and revocation capabilities.

Do not assume that an **OSS signed URL** and **CDN URL authentication** are the same mechanism. An OSS-signed URL may become invalid when switching the host to a CDN if the canonical string/request changes. Use mechanisms supported by the product and SDK instead of manually concatenating query tokens.

### 8.3. Hotlink Protection, Rate Limiting, and Origin Protection

- **Referer allowlist/denylist** can reduce third-party websites embedding images, but the Referer header can be missing or spoofed; never rely on it to protect sensitive data.
- **URL authentication** is more appropriate when resources need time- or visitor-limited access, if the product supports the exact requirement.
- **Rate limiting/bot protection/WAF** depend on service and architecture support; do not assume these are enabled by default in every CDN tier.
- **Origin shielding / reducing back-to-origin** via proper caching and architecture lowers load; the origin must still be provisioned for high-miss periods.
- **DDoS** spans multiple layers. Verify the capabilities of the CDN product and dedicated protection services—never claim a CDN eliminates every type of attack.

### 8.4. Governing DNS, Certificates, and Logs

Roles that edit DNS, CDN configurations, TLS certificates, OSS bucket policies, and deploy pipelines can all alter what content users receive. Apply:

- Least-privilege RAM roles/users with MFA for sensitive administrative operations.
- Review workflows for changes to origins, cache rules, token-signing secrets, and TLS.
- Store secrets in a proper secrets management service; never commit AccessKeys into Java code or build configs.
- Audit trails for configuration changes, content releases, and purge actions.
- Redact tokens/cookies and personal data from CDN/origin logs; enforce retention and log read permissions.
- Identify data residency, delivery region, and business compliance obligations when serving multi-region users or users in Mainland China.

## 9. Performance: What to Measure and Where

### 9.1. Key Metrics

| Metric | Meaning | Why It Matters |
| --- | --- | --- |
| **Request hit ratio** | Share of requests served from cache out of measured requests per policy | Evaluates cache effectiveness by request count |
| **Byte hit ratio** | Share of bytes delivered from cache out of total served bytes per measurement definition | Reflects actual offload for large files |
| **Back-to-origin requests** | Number of requests the CDN sends to the origin | Relates to CPU, IOPS, request fees, and origin limits |
| **Back-to-origin bandwidth/traffic** | Traffic between the CDN and the origin | Reveals cache efficiency and data transfer costs |
| **Edge traffic / bandwidth** | Data served to clients and peak throughput | Forecasts billing, capacity, and bursts |
| **TTFB (Time To First Byte)** | Time until the first response byte arrives | Helps separate network latency from initial processing |
| **p50/p95/p99 latency** | Request duration percentiles | Catches tail latency issues, not just averages |
| **4xx/5xx error rate** | Error response ratio | Distinguishes configuration, permission, and origin errors |
| **Cache freshness** | Is content matching the expected version? | Prevents serving stale files despite low latency |
| **Origin availability** | Can the origin still serve on cache misses? | Systems still depend on the source when cache lacks a copy |
| **Cost per GB / request** | Cost per delivered volume | Evaluates caching and traffic changes |

### 9.2. Hit Ratio Formulas

~~~text
Request hit ratio (%) =
  requests served from cache / total classified requests in sample × 100

Hypothetical example:
  1,000,000 GET requests
  900,000 HIT
  100,000 MISS / non-HIT
  -> Request hit ratio = 90%
~~~

With an average content size of **0.2 decimal MB/response** and identical sizes for hits and misses, total delivery is roughly **200 GB**. If every miss fetches the full response, the origin may need to supply around **20 GB**. This is a **simplified** calculation: differing response sizes, 304s, Range requests, compression, multi-tier caching, uncacheable requests, and CDN measurement definitions can all alter the numbers.

A site can have a **high request hit ratio** but a **low byte hit ratio** if most misses are large videos/files. Monitor both metrics.

### 9.3. TTFB and Load Time

Actual experienced speed comprises:

~~~text
T_total ≈ T_DNS + T_TCP/TLS + T_request + T_first_byte
          + T_download + T_render_or_processing
~~~

Components may overlap depending on the measurement tool; do not add cumulative timestamps from `curl` or a browser as if they were independent intervals.

A CDN reduces latency most effectively when **the origin is distant, content is reused, and requests hit the cache**. For small files or chatty synchronous API calls, optimizing the application and data layer may matter more than simply enabling a CDN.

### 9.4. Optimization by Content Type

**Images:** use suitable formats like WebP/AVIF when supported by clients, size appropriately for screens, tune quality, and avoid creating uncontrolled variant explosions that fragment cache.

**JavaScript/CSS:** minify/bundle sensibly, serve immutable hashed assets, enable Brotli/Gzip compression where supported, and verify Content-Encoding and Content-Type.

**PDF documents:** consider file size, Range requests, watermarking/rights protection, and resumable downloads. Do not cache private documents without a proper access policy design.

**Video:** evaluate segmented streaming (HLS/DASH), CDN support, auth/DRM if needed, Range requests, bitrates, and high traffic volume. Do not assume a basic CDN automatically transcodes video; that requires a separate media-processing pipeline or product-specific feature.

**HTML/APIs:** consider short TTLs, conditional caching, or bypass; thoroughly test Authorization/Cookie semantics and per-user data handling.

## 10. Measuring and Testing in a Lab Environment

### 10.1. Testing DNS and HTTPS

After configuring the CDN domain and waiting for DNS propagation:

~~~bash
# Example; replace with an accelerated domain you manage.
nslookup static.example.com

# Inspect response headers.
curl --head --silent --show-error --location \
  https://static.example.com/assets/logo-v3.webp

# Check status, TCP/TLS, TTFB, and total time.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://static.example.com/assets/logo-v3.webp
~~~

The domain **static.example.com** and URL are examples only. Curl's `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are cumulative timestamps from request start; do not sum them as independent latencies.

### 10.2. Comparing Cache Miss and Hit

In a controlled test environment:

1. Upload a new asset with an unused name, e.g., `/assets/bench-2026-11.webp`.
2. Ensure the cache rule for this URL allows storing a copy.
3. Send a first request from a test client; record response status, bytes, TTFB, and cache headers if present.
4. Send multiple follow-up requests from **the same network within a short interval**; record metrics.
5. Compare against CDN logs/metrics to identify which requests were HIT/MISS.
6. Cross-check origin access logs / OSS request metrics if enabled to observe back-to-origin requests.
7. Repeat from another region if an equivalent test environment exists; do not assume two clients are routed to the same cache node.

**Note:** Headers such as `Age`, `Via`, `X-Cache`, or provider-specific variants may appear, but they are not mandatory standards across all products and configurations. Do not conclude "no X-Cache = CDN is not working" without checking official logs/metrics.

### 10.3. Verifying Correctness After Updates

A versioning test:

~~~text
A. Upload /assets/app.v1.js, allowing appropriate caching.
B. Fetch v1 URL via CDN; record checksum/version.
C. Upload /assets/app.v2.js.
D. Update index.html to reference v2 URL.
E. Re-fetch index.html and verify v2 reference.
F. Fetch v2, verify new checksum.
G. Fetch v1: if retained, it still works for older clients.
H. After rollback, index.html points back to v1 with no 404s.
~~~

If overwriting the same URL, add a purge test and observe how long the cache update takes to take effect. Testing once from a single client does not prove all edge nodes have updated.

### 10.4. Test Matrix

| Test | Action | Expected Result |
| --- | --- | --- |
| DNS | Look up accelerated domain | Resolves through configured CDN target |
| HTTPS | Access via browser and curl | Valid certificate, no mixed content |
| Cache hit | Repeat GET for public asset | Hit ratio rises after warm-up per rules |
| Origin miss | GET new URL | CDN retrieves file from valid origin |
| File not found | GET non-existent key | Proper error response; errors not cached longer than policy |
| Private OSS | Direct origin access without permission | Denied; CDN still serves via origin auth mechanism |
| Content auth | Valid / expired / tampered token URL | Only valid authorization is permitted |
| User-specific API | Two users access private API | Never receive each other's data via cache |
| Cache release | Update asset URL and HTML | Correct new version; rollback produces no 404 |
| Origin unavailable | Block origin in test environment | Observe cache hit/miss, timeouts, and controlled error handling |
| Regional testing | Measure from multiple networks/locations | Understand routing and content load differences |
| Billing | Aggregate edge and back-to-origin traffic | Data available for budgeting/alerts |

Do not intentionally delete, throttle, or block a production origin without a proper environment and procedure. When testing per-user caching, use **test accounts** and dummy data.

## 11. Observing and Troubleshooting CDN

### 11.1. Monitor Both CDN and Origin

The CDN is only part of the request path. Monitoring should cover three perspectives:

1. **Client-side:** Real User Monitoring or browser measurements; DNS, TLS, TTFB, network errors, image/JS/video load times.
2. **CDN-side:** requests, hit/miss, byte hit ratio, 4xx/5xx, bandwidth/traffic, origin fetch, domain status, and certificates.
3. **Origin-side:** OSS requests/traffic or ECS/ACK/ALB health, CPU, memory, RPS, error rate, latency, logs, and databases if applicable.

On Alibaba Cloud, combine CDN statistics, **CloudMonitor**, service logs, and appropriate analytics tools. Metric names, log export scope, Simple Log Service integration, and charts vary by product/plan. Verify in the actual account.

### 11.2. Symptoms and Investigation Paths

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Domain bypasses CDN | Missing/wrong CNAME, DNS not propagated | Check console-provided target, authoritative DNS, and resolvers |
| SSL errors | Missing/expired certificate, hostname mismatch | Fix cert on CDN; check TLS to origin |
| First request slow, next fast | Cache miss followed by hit | Evaluate TTL, prefetch, and origin latency |
| Always MISS for static assets | Wrong cache rule, fragmented query keys, `no-store` response, file too large or ineligible | Check configuration, headers, metrics, and logs |
| Stale version after release | Long TTL, browser cache, URL unchanged/unpurged | Check cache key, hash/manifest, invalidation |
| Subset of clients get wrong image version | Cache key ignores meaningful parameter or header variant | Fix key and purge affected entries |
| CDN returns 403 | Private origin lacks origin access config; blocked by token/whitelist/WAF | Determine edge vs. origin error; check auth & audit |
| CDN returns 404 though OSS has file | Wrong object key, origin Host, URI rewrite, case-sensitive path | Compare origin path and object permissions |
| Spike in 502/503/504 | Overloaded origin, timeouts, back-to-origin TLS, LB/backend failure | Check back-to-origin latency, health, and logs |
| Sudden origin load spike | Full-domain purge, overly short TTL, cache fragmentation, DDoS, new hot object | Compare hit ratio, cache rules, traffic, and purge history |
| CDN costs rising | Higher edge traffic, large responses, peak bandwidth, add-on services | Review billing, regions, CDN traffic, and origin egress |
| Private API gets cached | Overly broad cache rule or misconfigured partitioning | Stop caching immediately, revoke/purge if needed, follow data leak incident process |

### 11.3. Troubleshooting from Configuration to Application

A sound debugging workflow:

1. **Identify URL, method, hostname, client region, timestamp, and response status**; never paste tokens into tickets.
2. **Check DNS and TLS** for the accelerated domain.
3. **Check cache policy:** key, TTL, content type, cacheable HTTP statuses, query/headers/cookies.
4. **Separate edge errors from origin errors** using request details, CDN logs, origin logs, and permitted direct origin tests.
5. **Verify origin access**, Host/SNI, path rewrite, certificates, and RAM/bucket policies.
6. **Check origin traffic and capacity** under bursts of misses.
7. **Apply the smallest-scoped fix**, monitoring hit ratio, errors, latency, and cost before/after.
8. **Document findings** and update infrastructure configs through controlled workflows to prevent recurrence.

Never make a bucket public or disable authentication as a "quick test" on real resources. To isolate a 403 error, use a test bucket/object or an explicitly scoped identity.

## 12. Availability, Limits, and Cost Estimation

### 12.1. CDN Does Not Replace Origin HA Architecture

A system with many edge nodes can still fail if:

- The required file does not exist at the origin.
- The origin fails when content misses cache or expires.
- The load balancer routes incorrectly, Spring Boot backends are unhealthy, or the database is disrupted.
- Misconfigured DNS/certificates prevent clients from connecting even while the cache holds content.
- Broken policies or token signing block all access.
- A broad purge overwhelms the origin with sudden load.

If a service requires high availability, combine **origin HA**, monitoring, OSS/data backup and recovery, release rollbacks, and product-supported origin failover. Never infer from "CDN has many POPs" that the entire application meets target RTO/RPO.

### 12.2. Cost Components to Review

Depending on product, serving region, billing method, and configuration, costs may include:

| Cost Source | Examples |
| --- | --- |
| CDN data delivered to clients | GB traffic billed by region or active pricing plan |
| CDN bandwidth | When using peak/commit bandwidth billing |
| HTTPS, requests, or add-on features | Check pricing schedules per product/plan |
| CDN back-to-origin traffic | Back-to-origin requests/GB, OSS/ECS egress, or source service fees if applicable |
| OSS | Storage, requests, data transfer, and configuration options |
| Origin compute/load balancer | ECS/ACK, ALB/NLB, DB, observability |
| Security | WAF, anti-DDoS, token/auth, or related products if billed separately |
| Logs, storage, and analytics | Log export, retention, Simple Log Service/CloudMonitor per service |
| Operations and changes | Releases, purge/preheat, incident response, certificate management |

**A CDN can reduce origin load and fees**, but it does not automatically make total cost lower than direct serving. Client-facing CDN delivery fees scale with traffic; pricing also depends on geography, product, and billing mode. Estimate the entire end-to-end flow.

### 12.3. Simple Budget Example

Suppose an application delivers **300 GB/month** of static content to clients with a relatively high request hit ratio. Back-to-origin transfer is **25 GB/month** according to observed metrics.

~~~text
Cost_month (analytical framework)
  = CDN delivery charges (300 GB / peak bandwidth / selected plan)
  + origin request and origin transfer charges (25 GB, request count)
  + OSS storage/request or ECS/ALB expenses
  + HTTPS/security/logging/add-on charges (if applicable)
~~~

Do not plug in fabricated unit prices without knowing the exact product, region, plan, and usage period. If video delivery grows to several TB/month, measure **byte hit ratio**, viewer regions, streaming behavior, and peak concurrency separately.

### 12.4. Cost and Budget Guardrails

- Tag resources and separate test/prod hostnames.
- Monitor edge and origin traffic, especially after cache policy changes or purges.
- Configure budget alerts aligned with your actual billing model.
- Prevent abusive requests with supported security controls; avoid uncontrolled public links to very large files.
- Use versioning and sensible caching to avoid re-fetching unchanged objects.
- Review log retention; keep enough for investigation and compliance without indefinite retention.
- Maintain a decommissioning procedure to disable unused CDN domains, DNS records, and credentials when projects end.

## 13. Comprehensive Lab: Spring Boot + OSS + Alibaba Cloud CDN

### 13.1. Problem Statement

A team is building an online learning platform with:

- **Spring Boot APIs** on ECS/ACK managing courses and student entitlements.
- **OSS** storing cover images, CSS/JavaScript, and document files.
- Learners accessing from multiple regions, requiring fast resource loading.
- Public content that can be cached; files for enrolled learners requiring authorization checks.
- An operations team wanting to reduce origin requests, support rollbacks, and track costs.

The design should separate **public content** from **business APIs and private documents**.

### 13.2. Proposed Architecture Diagram

~~~mermaid
flowchart TB
    USER["Learner Web / Mobile"] --> DNS["DNS"]
    DNS --> STATIC["static.example.com"]
    DNS --> API["api.example.com"]
    STATIC --> CDN["Alibaba Cloud CDN"]
    CDN --> OSS["OSS: public assets<br/>protected origin bucket"]
    API --> LB["ALB / API entry"]
    subgraph VPC["Alibaba Cloud VPC"]
      LB --> SB1["Spring Boot service A"]
      LB --> SB2["Spring Boot service B"]
      SB1 --> DB[("RDS / course data")]
      SB2 --> DB
    end
    SB1 -->|"Manage uploads/metadata with proper permissions"| OSS
    SB2 -->|"Verify student entitlement"| DB
    AUDIT["Monitoring / Logs / Billing"] -.-> CDN
    AUDIT -.-> LB
~~~

*Delivering **private documents** requires a separate path: the backend authenticates the learner and issues time-limited access compatible with URL authentication/CDN and OSS permissions. The static diagram above mainly illustrates public content.*

### 13.3. Implementation Plan

**Step 1 — Design the content namespace.** Choose:

~~~text
/assets/app.<build-hash>.js
/assets/app.<build-hash>.css
/images/course-cover-v5.webp
/public/syllabus/course-101.pdf
/private/lessons/course-101/unit-01.pdf
/api/v1/lessons
/api/v1/me
~~~

These are classification examples; do not automatically expose files under `private/`. Keep private and public content in separate buckets/domains when needed to minimize misconfiguration risk.

**Step 2 — Create appropriate OSS buckets.** Manage RAM permissions for upload pipelines and backend workloads. If using a private bucket as a CDN origin, configure the product-supported origin access mechanism and verify that only the CDN/authorized path can retrieve content.

**Step 3 — Upload hashed assets.** Use a CI/CD pipeline or managed upload workflow; set appropriate Cache-Control, Content-Type, and metadata on objects. Verify these fields over an authorized origin path.

**Step 4 — Create the accelerated domain.** Configure `static.example.com` on Alibaba Cloud CDN, point the origin to OSS using the supported method, and configure HTTPS, origin access, and cache policies.

**Step 5 — Update DNS.** Create a CNAME from `static.example.com` to the actual target provided by the CDN. Verify domain/certificates and wait for DNS propagation.

**Step 6 — Configure cache rules.** Long TTL for hashed assets, appropriate TTL for versioned images, short TTL for HTML/manifests, and cache bypass for authenticated content and personal responses. Check how query strings and `Vary` affect the cache key.

**Step 7 — Protect private resources.** Spring Boot authenticates the learner, verifies course entitlement, and issues short-lived URLs/tokens via a compatible mechanism; enforce expiry and prevent cross-user sharing. Test authorization even on **cache HIT**.

**Step 8 — Test performance and correctness.** Compare first vs. subsequent requests, check hit ratio headers/metrics, load times, 403/404/5xx, origin requests, user regions, and costs.

**Step 9 — Test releases.** Upload new build assets first, then update index/manifest; test rollback while retaining old assets. Do not purge the whole domain when updating a single asset.

**Step 10 — Operations.** Set up dashboards, alerts, owners for DNS/certificates/origins, incident runbooks, and permissions for modifying CDN configuration.

### 13.4. Example Origin HTTP Cache Configuration

If a Spring Boot/NGINX origin serves static files, it can return cache headers per route. Illustrative **NGINX example**:

~~~nginx
# Example location configuration within an appropriate server block.
location /assets/ {
    add_header Cache-Control "public, max-age=31536000, immutable";
}

location = /index.html {
    add_header Cache-Control "public, max-age=60";
}

location /api/ {
    add_header Cache-Control "no-store";
}
~~~

The configuration above **does not replace** CDN rules, API authorization, or full header testing. NGINX `add_header` has inheritance and status-code rules; review your actual server configuration. For OSS origins, metadata/cache-control is set on objects via the appropriate upload mechanism.

### 13.5. Design Questions to Answer with Evidence

1. Can anyone access the origin directly to bypass CDN tokens or logic?
2. Can the same URL return different content for two learners? If so, how does the CDN handle caching?
3. After a release, can old HTML continue using old assets?
4. Does the cache key distinguish content versions without fragmenting on tracking parameters?
5. Does the system track both request hit ratio **and** byte hit ratio, back-to-origin traffic, and costs?
6. When the origin fails, how do HIT, MISS, new requests, and private URLs behave differently?
7. Who has permission to change CNAMEs, origins, signing secrets, purges, and CDN domains?
8. How are costs and capacity provisioned if traffic spikes 10x in a single hour?

## 14. Common Misconceptions

**"The CDN is the primary storage for original content."** False in an origin-pull model: the origin stores and controls the authoritative version; the edge holds copies per policy.

**"Enabling a CDN automatically makes Spring Boot APIs fast."** Dynamic APIs may be uncacheable or bottlenecked by the DB, authentication, and processing chains; you must measure traces and design accordingly.

**"Caching GET requests for all users is safe."** False. GET requests can return permission- or cookie-dependent data. Shared caching can leak data.

**"`Cache-Control: no-cache` means store nothing."** False under HTTP semantics: `no-cache` requires revalidation before reuse; **`no-store`** forbids storing.

**"Purging the CDN immediately clears browser caches too."** False. Browsers maintain their own caches and rules; versioned URLs are generally more reliable when shipping immutable assets.

**"Once CNAME is set, the origin is protected."** False. Direct origin access and bucket/server permissions are separate concerns.

**"A high cache hit ratio means proportional bandwidth savings."** False if large files mostly miss or responses vary widely in size; track byte hit ratio.

**"HTTPS to the CDN automatically means HTTPS to the origin."** False. You must configure and verify the back-to-origin segment.

**"A CDN replaces WAF and authorization."** False. A CDN is a delivery/caching platform; layered security remains mandatory.

**"Overwriting a file at the same URL won't affect cached copies."** False. Users may receive stale versions until TTL/refresh; versioning or invalidation is required.

## 15. Design and Review Checklist

### 15.1. Pre-Production Checklist

- [ ] Classified content into public, authorized, and personal data.
- [ ] Selected Alibaba Cloud CDN or related products appropriately for static/dynamic content, security, and streaming.
- [ ] Tested the origin (OSS/ECS/ACK) and back-to-origin path at network, TLS, Host, and application levels.
- [ ] Verified private origins cannot be accessed directly outside permitted paths.
- [ ] Validated accelerated domain, CNAME, and HTTPS certificates.
- [ ] Configured cache keys to handle paths, queries, headers, and content variants accurately.
- [ ] Reviewed TTL, Cache-Control, status code caching, and browser caching independently.
- [ ] Hashed static assets; established update and rollback procedures for HTML/manifests.
- [ ] Ensured personal APIs, login sessions, and tokens are never shared-cached.
- [ ] Tested URL authentication and backend permissions on both HIT and MISS for private content.
- [ ] Set up tracking for request hit ratio, byte hit ratio, and back-to-origin traffic.
- [ ] Monitored 4xx/5xx, TTFB/p95, origin health, and HTTPS/DNS errors.
- [ ] Established scoped purge/prefetch procedures that guard against origin overload.
- [ ] Configured CDN/OSS/origin cost reporting and alerts by environment and region.
- [ ] Managed RAM permissions, auditing, certificate/token lifecycles, and log redaction.
- [ ] Prepared runbooks for misconfigured DNS, stale cache, origin 403, origin 5xx, and fallback/rollback.

### 15.2. Self-Assessment Questions

1. Distinguish between **origin**, **edge**, and **POP** in a CDN architecture.
2. What happens when a client GETs a URL with a cache MISS? How does that differ on a HIT?
3. Why must a cache key balance distinguishing content variants against avoiding query-parameter fragmentation?
4. Why can hashed asset filenames use long TTLs while `index.html` needs a short TTL?
5. How do `Cache-Control: private`, `no-cache`, and `no-store` differ?
6. Can a private OSS bucket act as an origin without addressing origin access permissions?
7. Why must both the CDN and the Spring Boot backend check permissions when delivering paid materials?
8. Which step in the content delivery flow does a CNAME resolve?
9. If a client receives a fast HTTP 200 but the user sees an old image, which cache layers should you inspect?
10. Does a 90% request hit ratio guarantee a 90% reduction in back-to-origin bandwidth? Why or why not?
11. Why can HTTP 403 originate from multiple different layers?
12. When the origin goes down, why can some URLs still be accessed while others fail?
13. Propose a way to release new JS/CSS versions while preserving safe rollback.
14. During a sudden traffic spike, which metrics and cost items should you monitor?

**Suggested answers:** (1) Origin is the source, edge serves copies, and POP is the network presence location. (2) MISS pulls data from the origin; HIT serves a valid cached copy. (3) Parameters altering content must be differentiated, while tracking parameters should generally not explode cache entries. (4) Hashed URLs are immutable; HTML updates references per release. (5) `private` is for user-private caches; `no-cache` requires revalidation; `no-store` forbids storage. (6) No, supported origin access controls and direct-access testing are required. (7) The CDN enforces access to cached copies; the backend verifies learner entitlement and issues scoped tokens. (8) DNS routing directing users to the edge network. (9) CDN TTL/key/purge and browser cache. (10) No; MISS bytes may be disproportionately large and responses vary in size. (11) CDN token/ACL, OSS bucket policy, or the application can each deny access. (12) URLs with cache HITs still have valid copies while MISSes must query the origin. (13) Upload new hashed assets first, update manifest/HTML afterward, and retain old assets for rollback. (14) CDN delivery GB/bandwidth, back-to-origin, byte hit ratio, latency, errors, OSS/ECS, and logging.

## 16. Reference Documentation for Implementation

Alibaba Cloud specifications, products, and configuration capabilities can change over time. When building production systems, consult official documentation:

- [Alibaba Cloud CDN documentation](https://www.alibabacloud.com/help/en/cdn/) — accelerated domains, origins, caching, HTTPS, monitoring, and billing.
- [Object Storage Service (OSS) documentation](https://www.alibabacloud.com/help/en/oss/) — buckets, objects, ACL/RAM, metadata, Cache-Control, and CDN integration.
- [Dynamic Content Delivery Network documentation](https://www.alibabacloud.com/help/en/dcdn/) — dynamic acceleration needs and product capabilities.
- [Edge Security Acceleration documentation](https://www.alibabacloud.com/help/en/esa/) — edge/security features per supported plan.
- [CloudMonitor documentation](https://www.alibabacloud.com/help/en/cloudmonitor/) — metrics, alerting, and service monitoring.
- [Resource Access Management documentation](https://www.alibabacloud.com/help/en/ram/) — identities, resource permissions, and administrative responsibilities.

**CDN and origin-based content delivery** deliver the clearest benefits when data is classified properly, cache keys and TTLs are aligned, origins have strict access controls, and applications are monitored from client to backend. For a learning platform on Alibaba Cloud, combining OSS for assets, CDN for shared content, and Spring Boot for business logic optimizes learner experience, scalability, security, and operational costs.
