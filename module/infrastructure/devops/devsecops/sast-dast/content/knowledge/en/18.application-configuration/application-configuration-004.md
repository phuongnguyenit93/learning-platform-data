# Inspecting Caching of Responses Containing Sensitive Data

## 1. Why Is Caching an Application Security Concern?

**HTTP caching** reduces latency and system load by storing responses for reuse. This is a sound optimization for CSS, versioned JavaScript, public images, or user-independent catalog data. However, the same mechanism can cause **cross-user or cross-tenant data exposure** if responses holding private data are saved in a shared cache and later served to an unauthorized request.

For example, `GET /api/me` returns the logged-in user's profile; `GET /api/orders` returns the account owner's orders. If a CDN uses **only the URL path as the cache key** and is configured to cache those responses regardless of session/authorization, test account B may receive test account A's response. This bug might not reside inside the controller: it emerges from the **interaction between HTTP policy, reverse proxies/CDNs, and how cache keys are built**.

Conversely, a scanner alert saying "missing Cache-Control" is **insufficient** to conclude data leakage. You need to know whether the response is sensitive, whether it is actually cached, what kind of cache is involved, what authentication/identification conditions apply, and whether **another user's request can receive unauthorized content**.

In the **Application Configuration** chapter of **DEVSECOPS_SAST_DAST**, we combine:

- **SAST** with **Semgrep/CodeQL** to review routes, middleware, header-setting logic, and personal/tenant data flowing to responses.
- **DAST** with **OWASP ZAP**, HTTP tests, DevTools, and two or more test sessions to verify headers, live caching behavior, and cross-user leakage risks.
- **CI/CD** to turn caching assumptions into reproducible acceptance checks rather than equating `0 alerts` with a secure application.

**After this lesson, learners will be able to** distinguish cache types and directives; identify which responses require `no-store`; design user/tenant/role cache isolation tests; accurately interpret `Age`, `Cache-Status`, and `ETag`; triage false positives/false negatives; audit code and configs; and integrate checks into pipelines.

## 2. Map of Cache Layers and Trust Boundaries

A response traverses multiple layers, and misconfiguration can prevent every layer from following the same policy.

```mermaid
flowchart LR
    U["Browser A/B"] --> BC["Browser HTTP cache"]
    BC --> SW["Service Worker / Cache API if present"]
    SW --> E["CDN / edge shared cache"]
    E --> P["Reverse proxy / gateway"]
    P --> APP["Application / API"]
    APP --> DB["User/tenant data"]
    DB --> APP
    APP --> P
    P --> E
    E --> BC
    BC --> U
```

This diagram is a conceptual model: a **Service Worker** may intercept `fetch` before the HTTP cache or interact with the Cache API under custom strategies, and real layers depend on architecture. Critically, a request may be satisfied before reaching the application.

| Layer | Who Can Receive Cached Content? | Characteristic Risk | How to Verify |
|---|---|---|---|
| **Browser HTTP cache (private cache)** | Usually within one user's browser profile/context | Stores sensitive data on shared devices, reused after logout under certain conditions | DevTools with test profiles, response headers, reload behavior |
| **Shared proxy/reverse proxy cache** | Multiple clients passing through the same layer | Reuses bodies across accounts/permissions | Two A/B sessions through the same hostname and proxy path |
| **CDN/edge cache** | Multiple users, locations, and POPs | Cache key omits cookies/headers, cache-all rules, or faulty bypass | Test real staging hostname/CDN, cache status, A/B sequence |
| **Application/in-memory cache** | Backend reusing objects or responses | App cache key omits user/tenant; leaks despite valid HTTP headers | Cross-user API tests, code review, DB/traces |
| **Service Worker Cache API** | Browser/app context managed by service worker | Caches private responses via custom script logic | Browser DevTools → Service Workers/Cache Storage, E2E |
| **Back-forward cache (bfcache)** | Browser retaining page state on back/forward navigation | Stale UI remains visible after session changes | Browser navigation test; do not confuse with HTTP cache |

**Do not confuse:** `Cache-Control: no-store` targets compliant **HTTP caches**. It does not erase data already written to logs, screenshots, downloaded files, service workers intentionally storing responses, custom app caches, or every UI state in bfcache. Those layers need separate controls.

## 3. Identifying Responses Containing Sensitive Data

Not all JSON is private; nor is `/api/me` the only sensitive endpoint. Evaluate **content, role, recipient, and session state** rather than judging by `.json` extensions or URL names.

| Response Category | Examples | Risk in Shared Cache | Recommended Policy |
|---|---|---|---|
| **Personal information** | `GET /api/me`, profile, address, account | User B reads A's data | `private, no-store` and shared cache bypass |
| **Owner/tenant business data** | Orders, documents, private reports | Cross-tenant asset or metadata exposure | `no-store` when sensitive; owner/tenant guards and accurate cache keys across all layers |
| **Tokens, signed links, or session info** | Login callbacks, reset flows, signed download URLs | Credential replay or sensitive link leak | Avoid putting secrets in URLs; prevent storing and replaying responses |
| **Authorization/role decisions** | `GET /api/permissions` | Stale roles reused, another user receives wrong rights | Avoid mis-caching contexts; `no-store` or evidence-backed policy |
| **Errors containing private data** | Error pages printing names, IDs, stack traces | Error cached and exposed to other users | Exclude sensitive data from errors; `no-store` on user-specific responses |
| **Public, immutable assets** | Content-hashed JS/CSS | No per-user data | Can use `public, max-age=...` per versioning strategy |
| **Changing public data** | Unpersonalized public catalog | Stale out-of-sync info | Controlled caching, TTL, and invalidation |
| **User-specific non-sensitive data** | Theme preference, language | Wrong UX, minor state leak | Cache only when keys/partitioning and policy are clear |

**The same endpoint can change sensitivity per request.** For example, `GET /products` is public, yet when a session cookie is present it adds customer-tier pricing, personalized discounts, or contract inventory levels. If responses vary by actor, the CDN must not treat all variants as one public resource.

### 3.1. Classification Based on Real Content

Build an **inventory by method + route pattern + actor/role/tenant + response type**. Distinguish HTML, JSON, file downloads, and `3xx` responses with sensitive `Location` headers. An SPA shell page may be public while the `/api/dashboard` call JavaScript triggers next returns private data; inspecting only the HTML shell misses the leak.

## 4. Reading `Cache-Control` Directives Accurately

`Cache-Control` conveys caching directives. Several similarly named directives have **different rules regarding storage and reuse**.

| Directive | Primary Meaning | Suitable for Protecting Private Data? |
|---|---|---|
| `no-store` | Compliant caches **must not store** the response or relevant parts per directive rules | **Most suitable** for sensitive responses requiring no HTTP cache storage |
| `private` | Shared caches must not store the response; private caches may store it | Blocks shared caches, **does not stop browser storage** |
| `no-cache` | May be stored yet **must revalidate** with origin before reuse | **Not equivalent to no-store** |
| `max-age=0` | Response becomes stale immediately, yet may still be stored | **Does not replace no-store** |
| `must-revalidate` | Once stale, cache cannot reuse without successful revalidation | Does not forbid storage; understand interaction with authenticated responses |
| `public` | Allows shared caches to store under HTTP rules, including cases normally restricted | **Dangerous if misapplied** to personal responses |
| `s-maxage=N` | Controls freshness in shared caches; can enable caching some auth responses per spec | Use only when partitioning and permissions are explicitly designed |
| `immutable` | Hints content will not change while fresh | Fits versioned assets, unsuitable for profiles/sessions |
| `no-transform` | Instructs intermediaries not to transform payloads | **Does not stop storage or data leaks** |
| `stale-while-revalidate` | Allows serving stale copy during revalidation window | Should not be blindly applied to private info/revoked access |
| `stale-if-error` | Allows reusing stale copy when origin errors under conditions | Risks exposing stale state/permissions if cache keys are wrong |

For responses holding sensitive data, e.g.:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"alice-blue","tenantId":"tenant-blue","marker":"SYNTHETIC_PRIVATE_A"}
```

`private` and `no-store` appear together here to make the **non-storage intent** explicit; functionally, `no-store` is the stronger restriction against HTTP cache storage. **Do not turn this pattern into a rigid rule for every API**: strictly public data may require caching for performance.

### 4.1. Four Commonly Confused Statements

1. **`Cache-Control: no-cache` does not mean "do not cache".** It allows storage while requiring revalidation before reuse.
2. **`Cache-Control: private` does not mean nothing is saved on disk.** A private browser cache can still store it.
3. **`Cache-Control: max-age=0` does not prevent bytes from being written to cache.** It generally only marks them stale.
4. **Having `no-store` does not prove data cannot leak.** Authorization, custom app caches, logs, service workers, and misconfigured CDNs still require checks.

### 4.2. Legacy Headers and Non-HTTP Mechanisms

`Pragma: no-cache` is a historical header mainly seen for HTTP/1.0 compatibility; do not treat it as a replacement for `Cache-Control: no-store` in modern systems. `Expires: 0` or past timestamps also mainly affect freshness rather than imposing non-storage semantics.

`Surrogate-Control` and vendor-specific CDN headers can govern **edge caches**. Inspect real infrastructure specs: a CDN rule can override or bypass caching independently of origin headers. Never assume CDN compliance solely from an application header.

## 5. Cache Keys: Does the Same URL Always Mean the Same Resource?

A shared cache typically identifies responses via a **cache key**, anchored at minimum to target URI/method plus additional components per implementation and policy. Risk arises when two requests with **different permissions or authorized outputs** share the same cache key.

```text
GET https://staging.example.test/api/me
  Authorization: Bearer <TOKEN_ALICE>
  -> {"userId":"alice-blue","marker":"SYNTHETIC_PRIVATE_A"}

GET https://staging.example.test/api/me
  Authorization: Bearer <TOKEN_BOB>
  -> must be {"userId":"bob-blue","marker":"SYNTHETIC_PRIVATE_B"}
```

If a proxy/CDN ignores differences in Authorization and caches bodies by URL, response A can be served to B in violation of policy. **This is a cache-boundary flaw**, not merely a "cookie flag" issue.

### 5.1. Factors That Can Change a Response

| Factor | Example | Impact if Omitted from Key/Validation |
|---|---|---|
| **Identity** | Session cookie, bearer token | User B receives A's response |
| **Tenant/role** | Active tenant, scope header | Cross-organization/role data confusion |
| **Host/scheme/port** | Main app vs. API subdomain | Resource/trust boundary confusion on misconfigured CDNs |
| **Query string** | `?accountId=...`, `?page=...` | Distinct resources collapsed into one |
| **Method** | GET, HEAD, and other methods | Non-equivalent variants reused |
| **Accept/Content negotiation** | HTML vs. JSON, language | Wrong content type or wrong variant served |
| **Origin** | CORS response reflecting allowlist | Headers meant for another origin reused |
| **Feature/locale/segment** | Contract pricing, A/B flags, localization | Segment-specific data or entitlements mixed |

**Avoid "fixing" this by stuffing entire cookies or tokens into the cache key of highly sensitive responses.** That multiplies copies of private data in shared caches, complicates revocation, and introduces secret-leakage risks in logs/cache metadata. For truly private responses, **bypassing shared caches and sending `no-store`** is usually clearer and easier to verify.

### 5.2. Cache Keys and Query Normalization

CDNs may strip or reorder parameters to boost hit rates. If the app selects content using `tenantId`, `documentId`, `filter`, or `lang`, dropping parameters from the key corrupts data isolation. Do not equate tracking parameters like `utm_source` with authorization/scoping parameters. For signed URLs, never alter parameter order, encoding, or signatures and assume equivalence.

## 6. Authorization, Set-Cookie, and Vary: Common Misassessments

Under HTTP caching semantics, **shared caches generally must not reuse responses to requests containing `Authorization`** unless explicit directives permit it per spec. Directives such as `public` or `s-maxage` can alter shared-cache eligibility in specific scenarios. **Never rely solely on that default** when CDNs/proxies use custom rules or the application authenticates via cookies.

### 6.1. Cookie-Based Authentication

A request carrying a session cookie **without an Authorization header** does not automatically inherit every default HTTP caching restriction applied to `Authorization` requests. Therefore, cookie-authenticated endpoints must explicitly set proper response policies and ensure proxies/CDNs do not cache private payloads.

**`Set-Cookie` on a response is not a universal guarantee that every shared cache will refuse to store the body.** Apply explicit caching headers and policies rather than assuming "Set-Cookie makes it safe".

### 6.2. What Does `Vary` Do?

`Vary` declares which request header fields affect response selection:

```http
Vary: Accept-Encoding, Origin
```

For CORS responses varying by `Origin`, `Vary: Origin` may be necessary so caches do not reuse headers computed for one origin on another. Some endpoints may vary on `Accept-Language` or `Accept`.

However:

- `Vary: Cookie` or `Vary: Authorization` **does not replace** deciding not to store sensitive data in shared caches.
- A CDN configured with custom cache keys/overrides may handle `Vary` unexpectedly; test the live path.
- `Vary` does not enforce authorization; the server must still authenticate and authorize every meaningful request.
- `Vary: *` carries special matching semantics; do not treat it as a simple substitute for `no-store`.

### 6.3. Suspicious Configuration Signs

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, s-maxage=600
Set-Cookie: session=<TEST_PLACEHOLDER>

{"userId":"alice-blue","marker":"SYNTHETIC_PRIVATE_A"}
```

This example is **deliberately suspicious** if the response contains Alice's private data: `public` and `s-maxage` permit shared caching, unsuitable for personal account information. Still, concluding **cross-user exposure** requires observing live cache behavior and running an A/B test; a bad header is configuration evidence, not automatic proof that data reached B.

## 7. Which Status Codes and Headers Must Be Checked?

A common mistake is inspecting only `200 OK` while ignoring redirects, `304`, range responses, or error responses containing private data.

| Status / Method | What to Watch | What to Test |
|---|---|---|
| **200 OK** | Body may contain private details | Headers + content + reuse across user/tenant |
| **204 No Content** | Empty body, yet behavior/metadata may be specific | Route policy and headers |
| **206 Partial Content** | Byte ranges of private files/reports | Authorization and cache policy including `Range` |
| **3xx redirects** | `Location` holding IDs/tokens or permission-specific targets | Avoid caching/leaking sensitive redirects |
| **304 Not Modified** | Reuses cached body when validator matches | Ensure A's validator cannot validate cached body for B |
| **401/403** | May reflect auth state and account details | Prevent wrong reuse across actors |
| **404** | May be cacheable under HTTP rules; may hide resources | Prevent cross-tenant existence leaks |
| **5xx/HTML errors** | May expose stack traces, usernames, IDs | Avoid caching errors with sensitive data; keep secrets out of bodies |
| **HEAD** | Headers/metadata without body | Policy must not diverge from GET on the resource |

Not all of these codes are cached identically by default; cacheability depends on method, status, headers, freshness, and live configs. **Security policy must cover error paths too** whenever responses contain private info.

### 7.1. `ETag` and `If-None-Match`

`ETag` validates a response representation; a client may send:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_ALICE>
If-None-Match: "synthetic-etag-a"
```

The origin may respond `304 Not Modified` when the client/cache already holds a valid representation. **304 carries no new body**; risk arises if the **cached body belongs to another actor** while cache keys or revalidation fail to distinguish authorization contexts. Never reuse Alice's validator to conclude Bob's response matches, nor treat both receiving `304` as proof of proper permissions.

For sensitive responses requiring `no-store`, there is typically no reason to rely on reusing cached representations. Where business logic uses conditional caching, tests must prove **both validators and stored copies are bound to the right user/tenant/role**, including permission or content changes.

### 7.2. `Last-Modified` and Inferred Metadata

`Last-Modified`/`If-Modified-Since` also supports conditional requests. A bodyless response can still leak **resource existence or modification timestamps** if authorization is not enforced properly. Never use revalidation instead of server-side authorization checks.

## 8. Browser Cache, Service Worker, and bfcache: Three Distinct Tests

When a user logs out and clicks Back, seeing stale UI **does not automatically prove the CDN cached and leaked data**. It may involve browser HTTP cache, live in-memory page state, bfcache, or a Service Worker.

| Mechanism | What Can It Store? | How to Observe | Appropriate Control |
|---|---|---|---|
| **HTTP cache** | Responses per HTTP caching semantics | Network: memory/disk cache, headers | Proper `Cache-Control` and reload tests |
| **Service Worker Cache API** | Requests/responses per app script logic | Application → Service Workers/Cache Storage | Avoid caching private data or key/clear by context |
| **bfcache** | Page/DOM snapshot on back-forward navigation | Navigation E2E, browser diagnostics | Re-check auth state on view restore, clear sensitive UI data as needed |
| **In-app state cache** | Redux/query stores, localStorage, IndexedDB | DevTools storage and app behavior | Clear/reset on logout/tenant switch; avoid storing unnecessary secrets |

`no-store` can affect bfcache eligibility in some browsers/versions, yet **you should never claim it reliably disables bfcache everywhere**. Browser behavior evolves over time. Test **after logout and account switches** across supported production browsers.

### 8.1. A Browser Testing Sequence

1. Open an isolated test profile for Alice; confirm `/api/me` returns Alice.
2. Visit profile/orders pages containing **synthetic markers**.
3. Log out and verify protected APIs reject the old session.
4. Click Back, reload, navigate away/back, and revisit the route.
5. Check whether the UI exposes stale data to another user on the same device; classify HTTP cache, bfcache, or app state.
6. Log in as Bob in the same profile as a separate test case, verifying no Alice markers remain.

**Note:** stale UI after Back is an indicator to investigate; concluding a BOLA/cache leak requires proving unauthorized data access or policy violation. Never test with real accounts/cookies on shared devices.

## 9. End-to-End Scenario: API Serving Two Customers

The test environment contains:

| Actor | Tenant | Resource | Marker in Response |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `/api/me`, `/api/orders` | `SYNTHETIC_PRIVATE_A` |
| `bob-blue` | `tenant-blue` | `/api/me`, `/api/orders` | `SYNTHETIC_PRIVATE_B` |
| `carol-red` | `tenant-red` | `/api/me`, `/api/orders` | `SYNTHETIC_PRIVATE_C` |
| Anonymous | None | `/api/me` | Must receive zero private markers |

Each actor uses an **isolated cookie jar or bearer token**, seeded from staging fixtures without logging values. Because the endpoint returns user-specific responses, policy must guarantee shared caches never replay another user's body.

```mermaid
sequenceDiagram
    participant A as Client Alice
    participant B as Client Bob
    participant E as CDN / shared proxy
    participant API as Authenticated API
    A->>E: GET /api/me with Alice's session
    E->>API: Forward request
    API-->>E: Body A + Cache-Control private, no-store
    E-->>A: Body A (not stored in shared cache)
    B->>E: GET /api/me with Bob's session
    E->>API: Forward fresh request
    API-->>E: Body B + Cache-Control private, no-store
    E-->>B: Body B
    Note over E,API: Under proper config, B never receives body A
```

This is the **expected flow**. To verify live configuration, route through the **staging hostname/edge matching production routing**—never bypass the CDN via origin IP and claim the CDN is safe.

## 10. Designing Cross-User Cache Leakage Tests

A reliable check requires **positive controls, a test sequence, and an oracle**. You must verify Alice and Bob actually receive distinct data and both requests traverse the exact cache layer under test.

### 10.1. Before Testing

- Seed Alice/Bob (and Carol) accounts with distinct markers using **strictly synthetic data**.
- Verify each actor via `GET /api/me`; roles/tenants match fixtures.
- Verify direct calls for each actor return their matching marker.
- Record URL, method, host, query, and meaningful headers; exclude tokens/cookies from reports.
- Choose a "same URL, different session" scenario to genuinely test **cache collisions**.
- Ensure the route has no side effects and lies within scope; coordinate with CDN admins if test cache purging is needed.

### 10.2. Request Sequence to Execute

| Step | Session | URL (Keep Identical) | Purpose | Expected Outcome |
|---|---|---|---|---|
| 1 | Alice | `GET /api/me` | Prime/observe response A | Marker A, no B/C |
| 2 | Bob | `GET /api/me` | Test response through same cache | Marker B, no A/C |
| 3 | Alice | `GET /api/me` | Verify consistency | Marker A |
| 4 | Anonymous | `GET /api/me` | Unauthenticated | `401` or redirect per contract; no markers |
| 5 | Carol (different tenant) | `GET /api/me` | Test tenant boundary | Marker C, no A/B |
| 6 | Bob | `GET /api/me` | Verify after cross-tenant call | Marker B |

**Do not add cache-buster queries like `?t=random` in the primary scenario**, as that creates a fresh cache key per request and **masks reuse bugs**. Use cache-busters only in secondary controls to isolate cache layers once key policies and endpoints are understood.

### 10.3. Negative and Positive Controls

- **Positive (public):** a public versioned asset may be cached and returned identically to A and B; that is **expected**, not a bug.
- **Positive (private):** `/api/me` returns distinct responses for A and B without cross-contamination.
- **Negative isolation:** invoke as B after A called the same URL, verifying B never sees marker A.
- **Tenant isolation:** repeat with Carol in tenant red.
- **No-auth case:** unauthenticated requests must never receive private responses.
- **Invalidation:** after logout, role change, or tenant switch, stale responses must not be reused against policy.

## 11. Reading Cache Diagnostic Headers Without Over-Inferring

HTTP responses may contain headers such as:

| Header / Signal | What It Can Tell You | What You Must Not Conclude |
|---|---|---|
| `Cache-Control` | Policy declared by the response | That all proxies/CDNs obeyed it |
| `Age` | Estimated response age per HTTP caching when provided | Missing `Age` means never cached |
| `Cache-Status` | Cache metadata in implemented format (if present) | Every provider sends it or uses identical semantics |
| `X-Cache`, `CF-Cache-Status`... | Provider hit/miss/bypass signals | A `HIT` alone proves private data leaked |
| `ETag` | Representation validator | Two accounts having identical ETags share permissions |
| `Vary` | Request fields used to select representations in HTTP caching | Fully covers cookies/tenants/custom CDN keys |
| `Via` | May indicate request traversed intermediaries | A cache is storing the payload |
| `Set-Cookie` | Server sets a cookie for the client | Response cannot be cached |

An `X-Cache: HIT` on a **public file** is normal. A `MISS` on a private API also fails to prove safety: the bug could trigger on another POP, under a longer TTL, or when requests lack forced-revalidation headers.

### 11.1. Pinpointing Where Headers Are Added or Stripped

Distinguish:

1. **Origin response:** how did the application set `Cache-Control`?
2. **Reverse proxy/gateway:** did it alter or strip the header?
3. **CDN edge:** are there cache-all rules, cookie bypasses, TTL overrides, or custom keys?
4. **Browser:** which cache actually served the response?

If granted access to infrastructure configs, review by **route/method**, especially `/api/*`, post-login HTML, private downloads, and redirects. Passing unit tests on headers does not prove responses behave safely along the **production-like CDN path**.

## 12. Probing Headers with HTTP Clients: Stay Targeted

Illustrative command strictly against an **approved hypothetical staging target**, containing no real secrets:

```bash
# Inspect response headers of an authorized private endpoint.
# Provide test credentials via environment variables from a secret store.
curl --silent --show-error --dump-header - --output /dev/null \
  -H "Authorization: Bearer <SYNTHETIC_TEST_TOKEN>" \
  "https://staging.example.test/api/me"
```

This command reads `Cache-Control`, `Age`, `Vary`, and CDN signals. **It does not test cross-user cache isolation** and does not prove browser behavior. Never paste real tokens into shell history, tickets, or logs; in pipelines, use secret injection and runner-compatible redaction.

### 12.1. Do Not Inject Request Headers That Distort the Test

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A>
Cache-Control: no-cache
```

If the test client sends `Cache-Control: no-cache`, caches may revalidate, **hiding the reuse path** you are trying to test. For primary A/B tests detecting cross-user leaks, send requests matching normal target-client behavior rather than forcing bypass/revalidation. Reserve "force revalidate" requests for **supplementary controls** after measuring baseline behavior.

### 12.2. Browser Behavior Must Be Tested in a Browser

HTTP CLI clients do not implement browser cookie policies, Service Workers, bfcache, or browser disk/memory caches. A `private, no-store` response can be checked with `curl`, whereas "data visible on Back after logout" requires **browser E2E** and isolating the storage layer.

## 13. Example Two-Session Python Test Pseudocode

The snippet below uses project abstractions (`clients`, `fixtures`); this is **educational pseudocode**, not a standalone runnable file, and never stores credentials in code.

```python
def test_private_response_is_not_reused_across_users(clients, fixtures):
    alice = clients.for_user("alice-blue")  # Isolated client/session.
    bob = clients.for_user("bob-blue")
    carol = clients.for_user("carol-red")
    anonymous = clients.anonymous()

    # Preflight: right user and tenant in the sessions under test.
    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"
    assert carol.get("/api/me").json()["tenantId"] == "tenant-red"

    expected = {
        "alice": fixtures.private_marker("alice-blue"),
        "bob": fixtures.private_marker("bob-blue"),
        "carol": fixtures.private_marker("carol-red"),
    }

    # Keep path/query identical; clients traverse the same staging edge.
    response_a = alice.get("/api/me")
    response_b = bob.get("/api/me")
    response_c = carol.get("/api/me")
    response_a_again = alice.get("/api/me")
    response_anon = anonymous.get("/api/me")

    assert expected["alice"] in response_a.text
    assert expected["bob"] in response_b.text
    assert expected["carol"] in response_c.text
    assert expected["alice"] in response_a_again.text

    assert expected["alice"] not in response_b.text
    assert expected["alice"] not in response_c.text
    assert expected["bob"] not in response_a.text
    assert expected["carol"] not in response_b.text

    # Exact status depends on contract; e.g., API uses 401.
    assert response_anon.status_code == 401
    assert all(marker not in response_anon.text for marker in expected.values())

    for result in (response_a, response_b, response_c):
        cache_control = result.headers.get("Cache-Control", "").lower()
        assert "no-store" in cache_control
```

**Mandatory assumptions:** `fixtures.private_marker` generates markers unique to each test account, each client maintains isolated sessions/Authorization, HTTP traffic traverses the live cache edge, and the API returns markers strictly to authorized users. Tests must never log real response bodies; use synthetic identifiers and output only PASS/FAIL plus redacted headers.

### 13.1. Does This Test Prove Zero Leakage?

No. It tests **a subset of actors, request orderings, and network paths**. You should also cover B→A ordering, multiple in-scope POPs/edges if available, `GET/HEAD` variants, `304`, login/logout, role/tenant switches, CDN rules for file downloads, cache key normalization, and TTL windows. An **observed positive** (Bob gets Alice's marker) warrants immediate triage; **observing zero leaks in one run** does not prove the absence of all caching flaws.

## 14. DevTools: Separating Browser Reuse from CDN Reuse

When investigating browser caching, understand how DevTools changes behavior:

| Action | Observed Data | Caution |
|---|---|---|
| Network with `Disable cache` **unchecked** | Browser cache behavior close to normal UX | Profile/browser version influences behavior |
| Network with `Disable cache` **checked** | Helps isolate when minimizing browser HTTP cache effects | Can mask bugs that trigger only when cache is active |
| Hard reload | May trigger alternate request/revalidation paths | Does not represent normal navigation |
| `from memory cache` / `from disk cache` | Client-side HTTP cache indicator | Proves neither CDN caching nor backend authz |
| Application → Cache Storage | Content saved by Service Worker/Cache API | Separate from HTTP response cache |
| Application → Service Workers | Scripts controlling the page | Unregistering/bypassing SW can mask live app bugs |
| Back/Forward + bfcache diagnostics | Restored page snapshot | Do not treat every stale UI symptom as a CDN leak |

A useful technique is running **two isolated browser profiles** for two users, plus a **user-switch test inside one profile** to see whether caches/Service Workers/app state retain A's data after logout. Both tests answer **different questions**: shared cache leakage across clients versus data exposure on a shared device.

## 15. What Can ZAP Check for Caching?

**OWASP ZAP** can capture HTTP responses, flag missing or inappropriate cache headers on sensitive responses, and help review requests/responses in History. Passive rules checking **cacheability/caching headers** provide configuration signals, **not proof that sensitive data reached another user**.

### 15.1. Appropriate DAST Workflow

1. Confirm **scope** and approved staging/test environment; never run against production without authorization.
2. Seed synthetic data and Alice/Bob/Carol accounts with unique markers.
3. Configure ZAP Contexts/Users or isolated client/proxy sessions; **preflight `/api/me`** per user.
4. Discover target routes via Spider/OpenAPI/browser E2E rather than relying solely on public pages.
5. Use ZAP to inspect `Cache-Control`, `Vary`, `Age`, `ETag`, `Set-Cookie`, `Location`, and supplied CDN headers.
6. Run **A/B API tests** through the live edge, comparing markers and cache behavior without mixing sessions.
7. Test private downloads, 304/Range, logout, and tenant switches when in scope.
8. Triage findings using origin/proxy/CDN configs plus runtime results; store redacted evidence.

### 15.2. Baseline Does Not Replace Cache Isolation Testing

```bash
# Illustrative only when all seeds and links are verified safe.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline typically runs Spider and **passive scanning**; the illustrative command **configures no accounts, creates no unique markers, runs no A/B tests**, checks neither Service Workers nor bfcache, and does not exercise all CDN cache rules. Even GET-only spiders can trigger side effects on poorly designed apps. Configure contexts, exclusions, and limits before scanning real apps.

### 15.3. Alerts Must Be Interpreted in Context

- Missing cache headers on a **public API** may be a performance optimization opportunity rather than a security flaw.
- Missing headers on a **private profile** may be a misconfiguration worth fixing, even without confirmed cross-user leakage.
- **CDN `HIT` on a public response** is expected; `HIT` on a private response warrants deeper review, yet you must still inspect cache keys and actors.
- If ZAP only hits the login page and never records authenticated `/api/me` responses, mark **coverage insufficient**, never pass.

## 16. SAST: Locating Missing/Wrong Headers on Sensitive Data Paths

**Semgrep** helps locate where `Cache-Control`, middleware, or URL-keyed caches are configured. **CodeQL** can query code/dataflow relationships linking requests, actor identification, sensitive data, and responses, depending on language/framework/query models. Neither tool **automatically sees** external CDN/proxy rules living outside the repository.

### 16.1. Java/Spring Example Returning Personal Responses

```java
@RestController
class ProfileController {
    private final ProfileService profileService;

    ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @GetMapping("/api/me")
    ResponseEntity<ProfileDto> me(Authentication actor) {
        ProfileDto profile = profileService.loadFor(actor);
        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(profile);
    }
}
```

This is a **condensed architectural example**: `ProfileDto`, `ProfileService`, and imports are omitted. **401/403/exception responses** must also be evaluated across middleware/exception handling; setting headers only on the `200` branch leaves responses from other layers potentially unguarded.

### 16.2. Express/Node.js Example Separating Cache Policy by Route

```javascript
// Illustrative: requireAuth and profileService belong to the project.
app.get("/api/me", requireAuth, async (req, res) => {
  const profile = await profileService.loadFor(req.user);
  res.set("Cache-Control", "private, no-store");
  res.json(profile);
});

// Truly public data independent of cookies/roles.
app.get("/api/public-catalog", async (req, res) => {
  const catalog = await catalogService.publicItems();
  res.set("Cache-Control", "public, max-age=60, s-maxage=300");
  res.json(catalog);
});
```

The `public-catalog` example **is only valid when content is genuinely unpersonalized**, adding no session-specific pricing/discounts/metadata. Setting headers in the app does not exempt verifying **CDN cache keys and invalidation**.

### 16.3. Illustrative Semgrep Rule to Review Cache Headers

```yaml
rules:
  - id: review-express-cache-control
    languages: [javascript, typescript]
    severity: WARNING
    message: Verify Cache-Control matches response sensitivity and route.
    pattern-either:
      - pattern: $RES.set("Cache-Control", $VALUE)
      - pattern: $RES.header("Cache-Control", $VALUE)
      - pattern: $RES.setHeader("Cache-Control", $VALUE)
```

This rule **flags locations needing review**, rather than automatically detecting missing headers or proving cache leakage. It can trigger on valid `no-store` settings and miss middleware, helpers, templates, CDN rules, and proxies. Review code and verify live headers on the deployed build.

```bash
semgrep scan --config rules/review-cache-control.yml \
  --json --output cache-control-review.json .
```

### 16.4. CodeQL: Asking Dataflow Questions

```text
Authentication principal / tenant context
    → ProfileService.loadFor(actor)
    → User/tenant-specific DTO
    → HTTP response serialization
    → Cache-Control / gateway middleware
    → External CDN policy / cache key
```

The objective is identifying **which routes return private data**, where header controls reside, whether error paths bypass guards, and whether helpers produce actor-specific responses behind actor-blind cache keys. CodeQL may require **custom modeling** for cache wrappers or internal frameworks; it cannot verify external CDN configs missing from source.

## 17. Reverse Proxy/CDN Rules: Allowlist Public Content

In multi-layer caching architectures, policies should be explicit at both **origin** and **edge** by data category:

| Route Class | Origin Header | Shared CDN Policy | Verification Criteria |
|---|---|---|---|
| `/static/*` with content-hashed filenames | `public, max-age=31536000, immutable` if appropriate | Cacheable, long TTL | No session-specific content; file changes alter URL |
| `/api/public-catalog` | `public` with controlled TTL | Cacheable if unpersonalized | Independent of cookies/tenant/role; invalidation present |
| `/api/me` | `private, no-store` | **Bypass shared cache** | Response matches actor; A/B never mix |
| Private `/api/orders/*` | `private, no-store` | **Bypass shared cache** | Owner/tenant guard before reads |
| Private `/files/{id}/download` | `no-store` per policy | **Bypass** or proven-safe dedicated mechanism | Token/link/owner, Range, headers |
| Sensitive login/reset/callbacks | `no-store` and no secrets in URLs | **Bypass** | Redirects, credentials, link TTL, headers |
| Error pages with private data | `no-store` | **Bypass** | No leaked identity, paths, or debug info |

### 17.1. Illustrative Policy Config, Not Directly Executable

```yaml
# Policy pseudocode, NOT specific CDN syntax.
cache_policies:
  - match: "/static/versioned/*"
    cache: enabled
    visibility: public
  - match: "/api/public-catalog"
    cache: enabled_if_response_is_public
    vary_by: [Accept-Language]
  - match: "/api/me"
    cache: bypass
    require_response_cache_control: "private, no-store"
  - match: "/api/orders/*"
    cache: bypass
    require_response_cache_control: "private, no-store"
  - match: "/files/private/*"
    cache: bypass
    require_response_cache_control: "no-store"
```

**Caution:** these URLs are examples only; private responses can live on other routes or arise via rewrites/query parameters depending on the system. Never rely solely on `/api/*` to classify sensitivity. CDNs can cache by URL extension, HTTP status, query normalization, or metadata; audit **rule ordering, bypass conditions, and default behaviors** of your actual provider.

### 17.2. Distinguishing Cache Deception from Cache Poisoning

- **Web cache deception:** if an application serves private content on a path resembling a static asset and an upstream cache stores by extension/path, an attacker may try to trick the shared cache into storing private responses. Inspect **route mappings, cache-all rules, and origin responses**; never test against real user data.
- **Web cache poisoning:** an attacker injects input into a cached response/header so other users receive an unwanted variant. It differs from direct private-body leakage yet shares the root issue of **cache keys omitting response-influencing inputs**.

To verify safely, use **team-designed synthetic paths and markers**, never attempting to poison external user accounts or persist private payloads in public caches.

## 18. Logout, Role/Tenant Switches, and Invalidation

Cache policies must hold not only while logged in, but also across **privilege or state transition events**:

| Event | Risk | Appropriate Test |
|---|---|---|
| Logout | Browser/UI still shows old data, old tokens remain valid | API rejects post-logout; back/reload exposes no data violating policy |
| User B logs in after A | App state or service worker retains A's content | `/api/me` and dashboard show only B |
| Active tenant switch | App cache key uses only user ID, omitting tenant | Blue/red tenant markers never mix |
| Role/permission revocation | Stale response grants outdated UI/access | Test post-revocation with fresh auth and server logic |
| Personal data mutation | Stale cache or wrong 304 | Policy-compliant revalidation/invalidation if caching allowed |
| Signed download URL expiry | Body remains in shared cache or link stays reusable | Test before/after expiry using test fixtures |
| CDN purge | Purged one route while other key/POP variants persist | Verify test fixtures pre/post purge with infra owner |

**Logout does not automatically purge all HTTP or app caches**, nor replace session/token revocation. Using `no-store` on sensitive responses alongside origin authorization lowers reuse risk; still verify bfcache, Service Workers, and app state across UX flows.

## 19. Distinguishing False Positives, False Negatives, and Missing Conditions

| Observation | Likely Interpretation | How to Handle |
|---|---|---|
| ZAP flags missing `no-store` on public catalog | Overly broad rule on public content | Classify sensitivity accurately; avoid blindly forcing `no-store` |
| `Cache-Control: private` on profile | Blocks shared cache yet allows browser storage | Assess device non-storage rules; use `no-store` if sensitive |
| `no-cache` on private data | Can store and revalidate | If policy forbids storage, change to `no-store` |
| CDN reports `HIT` on static JS | Intended caching | Do not flag as data exposure |
| CDN `MISS` on `/api/me` | No reuse observed this time | Does not rule out leaks on other POPs/TTLs/users |
| Alice sees marker A, Bob sees marker B | Isolation test PASSES for executed sequence | Do not infer "absolute safety" across all keys/POPs |
| Bob receives marker A | **Cross-actor data leak** requiring urgent investigation | Stop test, capture clean evidence, check cache and authz |
| 200 body correct yet `ETag` mismatch | Possible validator/304 flaw | Test conditional requests and authorization |
| DevTools `Disable cache` enabled | Browser skips normal HTTP caching | Retest with realistic settings, note context |
| Stale UI after logout | bfcache, Service Worker, app state, or HTTP cache | Isolate layer, verify no unauthorized backend access |
| Unable to reach API post-login | Missing session/fixture | Record `BLOCKED`, never `0 vulnerabilities` |
| Origin sends `no-store`, CDN strips header | Gateway/edge misconfiguration | Verify client-facing responses and override rules |

### 19.1. When Is It a False Positive?

If a finding claims "private data is cached" yet the response is actually **unpersonalized public data**, policy allows shared caching, and tests confirm this, it may be a false positive or non-applicable config finding. **Document reasoning and scope.**

If the response holds private data yet returns `private` or `no-cache`, you can call it neither "confirmed cross-user exposure" nor "false positive". It represents a caching-policy storage risk needing a concrete security decision. Never close alerts merely because one request returned `MISS`.

### 19.2. When Is Testing Blocked?

Missing fixtures, unverified actors, bypassing the CDN, expired tokens, accidentally disabled browser caches, or lacking edge visibility can render a check **unable to answer the security question**. Record `BLOCKED/INCOMPLETE` along with concrete follow-up steps.

## 20. Reproducible Triage Workflow

1. **Identify asset:** which response, which fields, does it hold private user/tenant/credential data?
2. **Map the path:** browser → service worker? → CDN → proxy → app; URL/method and configured cache keys.
3. **Inspect policy:** origin headers vs. client-facing headers; do `no-store/private/public/s-maxage/Vary` match requirements?
4. **Run preflight:** at least A and B sharing an endpoint with distinct markers, sessions, and tenants.
5. **Test request sequences:** A→B→A→anonymous, B→A, cross-tenant; avoid cache-busters in the main test.
6. **Capture signals:** redacted status, headers, markers, and cache statuses; never store raw private bodies/secrets.
7. **Check edge/fallback paths:** `304`, `HEAD`, `Range`, redirects, and exception paths where relevant.
8. **Isolate root cause:** CDN rule ignoring cookies, missing origin headers, key missing tenant, faulty app cache, or faulty browser/service worker storage.
9. **Classify:** `CONFIRMED`, `MISCONFIGURATION`, `NEEDS_REVIEW`, `FALSE_POSITIVE`, or `BLOCKED` per evidence.
10. **Fix and retest:** adjust headers, bypass shared caching, fix app cache keys/partitioning, reset SW state if needed, add CI regression tests.

### 20.1. Do Not Fix Only What Is Visible

If a CDN is caching `/api/me`, adding headers inside a controller **may be insufficient** if edge rules override them. Conversely, adding a CDN bypass leaves browser caching of private data unaddressed if policy requires non-storage. **Fix the actual failing layer and verify end-to-end.**

## 21. CI/CD: Testing Both Header Policy and Cross-User Data Isolation

An application configuration pipeline can be structured as:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL"]
    B --> C["Build and deploy staging via test proxy/CDN"]
    C --> D["Seed synthetic users/tenants and markers"]
    D --> E["Auth preflight A/B/C + response inventory"]
    E --> F{"Sessions and fixtures valid?"}
    F -- "No" --> X["BLOCKED: fix test prerequisites"]
    F -- "Yes" --> G["ZAP/header checks on sensitive routes"]
    G --> H["Cross-user/tenant cache isolation tests"]
    H --> I["Browser logout / SW / 304 / download tests"]
    I --> J["Review origin+edge headers and cache status"]
    J --> K{"Coverage + security gate met?"}
    K -- "No" --> L["FAIL/NEEDS_REVIEW/BLOCKED with owner"]
    K -- "Yes" --> M["Store redacted evidence, release decision"]
```

### 21.1. Goal-Oriented Gates

| Test / Job | Illustrative PASS Condition | Failure Handling |
|---|---|---|
| **SAST policy review** | Key source/middleware/configs scanned and triaged | `NEEDS_REVIEW/BLOCKED` if rules/models or files are out of scope |
| **Header assertions** | Sensitive routes carry policy-compliant `no-store` intact to clients | `FAIL` on contract mismatch |
| **Shared cache isolation** | User B never receives A's marker via the same cache endpoint | `FAIL` on leak, `BLOCKED` if prerequisites unmet |
| **Tenant separation** | Carol never sees A/B and vice versa | `FAIL` on data mixing |
| **Authentication** | Anonymous requests receive no personal data | `FAIL` if private marker returned |
| **Conditional/range** | `304`, `HEAD`, `Range` permissions/caching checked where supported | `NEEDS_REVIEW/FAIL` per evidence |
| **Browser logout** | No stale private data exposed against policy after user switch | `FAIL` or inspect matching cache layer |
| **Coverage inventory** | Sensitive-marked routes have recorded evidence | `BLOCKED/INCOMPLETE` if unexecuted |

**Distinguish FAIL from BLOCKED:** if Bob gets Alice's marker, that is proof of a flaw. If Bob fails to log in, the test proves nothing about isolation. A scanner finishing without touching authenticated routes **is not a PASS**.

### 21.2. Supporting Metrics

- **Sensitive-response policy coverage:** routes/methods/actors with compliant headers / total routes/methods/actors required by inventory.
- **Isolation test coverage:** user/tenant pairs and sequences fully executed / total required pairs.
- **Observed leakage incidents:** verified cross-actor marker leaks; target is **0** within tested scope.
- **Blocked tests:** cases incomplete due to auth/fixture/CDN/config; **never counted toward PASS**.

Counting URLs with `no-store` headers does not replace cross-user response-sharing tests. An endpoint can emit the right header while an upstream proxy overrides it; metrics must specify the **network path and build under test**.

## 22. Practice Exercise: Classifying Scan Results

A team tests `https://staging.example.test` with Alice/Bob/Carol fixtures. Observed results:

```text
Case A: GET /static/app.abc123.js
        Cache-Control: public, max-age=31536000, immutable
        X-Cache: HIT
        Body identical for all users.

Case B: GET /api/me (Alice)
        Cache-Control: private
        Body: marker SYNTHETIC_PRIVATE_A
        Browser DevTools: from disk cache on repeated navigation.

Case C: GET /api/orders (Alice)
        Origin header: Cache-Control: private, no-store
        CDN response: Cache-Control: public, s-maxage=600
        X-Cache: HIT on Bob's request
        Bob receives marker SYNTHETIC_PRIVATE_A.

Case D: GET /api/me (Bob)
        Cache-Control: no-cache
        Bob gets own marker B in one direct origin test.
        No A/B test through edge performed.

Case E: after Alice logs out, Back shows old dashboard in browser.
        API /api/me with expired session returns 401.
        No Service Worker/bfcache investigation yet.
```

### 22.1. Tasks

1. Which case represents valid caching, which is misconfiguration, and which has **evidence of cross-user leakage**?
2. Why does `private` in B differ from `no-store`, and what decision is needed under shared-device policy?
3. In C, identify at least **two layers** that could be causing the bug and how to verify without logging sensitive data.
4. Why in D is `no-cache` not equivalent to `no-store`, and why is a single direct-origin test insufficient?
5. In E, how do you distinguish HTTP cache, bfcache, Service Worker, and app state? Can you conclude a CDN leak yet?
6. Write 4–6 CI acceptance criteria covering A/B/tenant, headers, and logout.
7. Propose triage owners for origin headers, CDN policy, browser UI state, and the test suite.

### 22.2. Suggested Solutions

- **A:** caching public, content-hashed assets is normal if files are genuinely immutable/unpersonalized.
- **B:** `private` blocks shared caches yet permits private caches; if policy forbids saving private details on devices, add `no-store` and verify browser behavior across user switches.
- **C:** **Confirmed critical defect** because Bob received Alice's marker. Inspect CDN rules overriding origin headers, cache keys/TTLs/bypasses, and backend guards; stop probing once evidence suffices and remediate config. Use synthetic fixtures only.
- **D:** `no-cache` permits storage with revalidation; one origin test fails to verify shared CDN cache keys. Run A/B tests through the edge on the identical path.
- **E:** not yet a CDN leak. Isolate browser storage/restore mechanisms and verify whether data is actually accessed outside policy. The API returning `401` for expired sessions proves auth works, yet the UI may still need state cleanup.

## 23. Acceptance Criteria and Gherkin

```gherkin
Feature: Cache policy protecting private responses

  Scenario: Profile API is not stored in HTTP caches
    Given Alice is logged into staging with a synthetic account
    When Alice calls GET /api/me
    Then the response has Cache-Control matching no-store per policy
    And the returned payload belongs to Alice and tenant blue

  Scenario: Alice's response is never reused for Bob
    Given Alice and Bob hold separate sessions and unique markers
    And both requests traverse the same staging CDN/proxy
    When Alice calls GET /api/me followed by Bob calling the same URL
    Then Bob receives only Bob's marker
    And Bob does not receive Alice's marker

  Scenario: Responses are never reused across tenants
    Given Alice belongs to tenant blue and Carol belongs to tenant red
    When Alice and Carol sequentially call the same endpoint through the edge
    Then each response contains only data authorized for that actor

  Scenario: Anonymous requests cannot read private content
    Given API /api/me requires authentication
    When an anonymous client calls the same URL after Alice's request
    Then the response contains none of Alice's private markers
    And the API rejects authentication per contract

  Scenario: No session can access private data after logout
    Given Alice viewed the synthetic dashboard and then logged out
    When the browser navigates back or reloads the dashboard
    Then protected APIs return no private data for the expired session
    And the UI displays no private data violating policy
```

Gherkin expresses **verification requirements**; real execution requires an approved test harness/browser automation and fixtures. For HTTP cache isolation, keep the target cache key untouched; for browser logout, inspect the actual storage layer rather than asserting headers alone.

## 24. Secure Cache Configuration Testing Checklist

- [ ] Built an inventory of **route/method/response type/actor/tenant** with explicit sensitivity classifications.
- [ ] Did not equate `private`, `no-cache`, or `max-age=0` with `no-store`.
- [ ] Endpoints containing private data carry appropriate `no-store`/shared-cache bypass policies.
- [ ] Evaluated both cookie-based and bearer-based authentication; never trusted `Set-Cookie` alone to prevent caching.
- [ ] Did not carelessly set `public`/`s-maxage` on profiles, orders, redirects, or signed links.
- [ ] CDN/proxy cache keys do not drop response-varying inputs; prefer bypassing private data entirely.
- [ ] `Vary` understood accurately, especially with `Origin`/content negotiation, and never treated as authorization.
- [ ] Evaluated relevant `200/206/3xx/304/401/403/404` responses.
- [ ] Tested A/B, A/B cross-tenant, anonymous, and varied request orderings.
- [ ] Positive controls confirm each account receives distinct data and valid sessions.
- [ ] Excluded cache-buster queries and `no-cache` request headers from primary reuse tests.
- [ ] Routed tests through the **exact CDN edge/path** under assessment, not solely direct origin calls.
- [ ] Treated `Age`, `Cache-Status`, and `X-Cache` as signals, never sole proof.
- [ ] Did not equate `HIT` with a leak or `MISS` with safety.
- [ ] Verified `ETag/If-None-Match` and `304` where conditional requests are supported.
- [ ] Checked permissions/caching on private downloads, signed URLs, and `Range` requests per policy.
- [ ] Distinguished browser profiles, HTTP cache, Service Workers, bfcache, and app state.
- [ ] Tested logout, user/tenant/role switches, and expiration states across workflows.
- [ ] Triaged Semgrep/CodeQL findings along source–response/config paths while noting external CDN limits.
- [ ] Ran ZAP/API tests with synthetic data, credential redaction, and authorized staging scope.
- [ ] Reported explicit `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owners, environment, build, and coverage gaps in CI.
- [ ] Excluded cookies/tokens, signed links, real private bodies, and PII from artifacts.
- [ ] Re-verified post-fix across **origin headers, client-facing headers, and live edge cache behavior**.

## 25. Summary

**Inspecting caching of responses containing sensitive data** requires far more than spotting a `Cache-Control` header on one response. You must determine **whether content is private, who is authorized, which layer caches it, how cache keys are constructed, what directives actually mean, and in what contexts responses are reused**. `no-store` forbids compliant HTTP caches from storing sensitive content; `private` blocks shared caches while permitting private caches; `no-cache` forces revalidation rather than prohibiting storage. `Vary` and cookies/auth are only pieces of the puzzle and **never replace server-side authorization**.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to audit response generation and cache-policy assignment; use **OWASP ZAP**, HTTP/API tests, and DevTools to verify live paths across reverse proxies/CDNs, browsers, and service workers using **synthetic multi-user/multi-tenant markers**. Integrate header assertions and cross-user cache isolation into CI/CD, triage false positives/negatives, and document blocked cases. **The decisive evidence is neither a header nor a HIT/MISS string, but proving users receive only the data they are authorized to see in the right context.**
