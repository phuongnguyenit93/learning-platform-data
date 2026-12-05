# Testing That Private Content Is Not Shared Across Users

## 1. Problem Statement and Security Goal

Suppose Alice logs into a Spring Security application and calls `GET /api/account/me`. The server returns JSON containing Alice's details. Immediately afterward, Bob logs in with a different session and calls the **exact same scheme, host, path, and query string**. Bob must receive only data he is authorized to view, even when both requests pass through a CDN, reverse proxy, browser, or API gateway.

If a CDN caches Alice's response using a cache key consisting solely of the URL, Bob's request can receive a **cache HIT containing Alice's content** without reaching Spring Security. In that case, backend authorization never even gets to run. Conversely, if Bob receives Alice's data when calling the origin directly, the bug lies in query logic, authorization, or an application cache—not the CDN.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, where learners implement HTTP and browser protections in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, and session security, for both **Servlet** and **Reactive**. This lesson's specific goal is **designing tests that detect private content shared across users**, pinpointing the faulty layer, and verifying the fix.

After this lesson, learners will be able to:

1. Distinguish **origin authorization bugs**, **mis-keyed application caches**, and **shared HTTP caches replaying the wrong body**.
2. Prepare two accounts, two tenants, and distinct markers to detect leaks without using real customer data.
3. Inspect `Cache-Control`, `Vary`, `ETag`, `Age`, and cache HIT/MISS in proper context.
4. Test Servlet with MockMvc and Reactive with WebTestClient without mistaking unit/in-process tests for edge tests.
5. Execute an A→B→B→A sequence against the same URL via CDN/proxy; test post-logout, permission revocation, ETag/`304`, and concurrent requests.
6. Establish acceptance criteria, reporting format, and a safe investigation workflow.

## 2. Three Invariants to Verify

A test should never ask only "does the response have `Cache-Control: no-store`?" It must prove all three conditions:

**Accurate identity.** With Alice's credentials, the response contains Alice's data; with Bob's credentials, the response contains Bob's data. Two accounts never receive each other's data, even on the exact same URL.

**No sharing of private content.** CDNs/reverse proxies and shared caches must never replay one account's body, sensitive metadata, or private response to another account.

**Permissions enforced at access time.** Once a session is invalidated, a token is revoked, or document access is withdrawn, subsequent requests must be denied. `ETag`, `304`, or `Range` must never shortcut past authorization.

Invariant pseudocode:

```text
URL = https://app.example.com/api/account/me
A = Alice, tenant Red
B = Bob, tenant Blue

When A calls URL: body.owner == "alice"
When B calls URL: body.owner == "bob"

For any order of A/B requests on the same URL:
    body(B) must not contain A's private marker
    body(A) must not contain B's private marker

After logout or permission revocation:
    old credentials must not retrieve sensitive body from origin or cache.
```

Some public fields may be identical across two users, so **never substitute a naive "the two bodies must differ" check for explicit owner and marker assertions**.

### 2.1. Test Fixtures

| Attribute | Alice | Bob | Purpose |
| --- | --- | --- | --- |
| Username | `alice` | `bob` | Verify principal |
| Tenant | `red` | `blue` | Detect cross-tenant leaks |
| URL | `/api/account/me` | `/api/account/me` | Keep URL-based cache key identical |
| Synthetic marker | `PRIVATE-ALICE-741` | `PRIVATE-BOB-926` | Detect exact body mixing |
| Invoice/document | `DOC-A-01` | `DOC-B-02` | Verify per-document authorization |
| Session | Cookie jar A | Cookie jar B | Avoid accidentally sharing sessions |
| Bearer token (if any) | Test token A | Test token B | Test how edge handles `Authorization` separately |

Data should live in **staging/test**, never real customer profiles. Markers can hold a unique test ID; logs only need test ID, status, and pass/fail—never emails or tokens.

## 3. Why Must Multiple Layers Be Tested?

```mermaid
flowchart LR
    B["Browser / private HTTP cache"] --> C["CDN / shared cache"]
    C --> P["Reverse proxy / gateway"]
    P --> S["Spring Security MVC or WebFlux"]
    S --> D[("Service + database")]
    S --> P
    P --> C
    C --> B
```

On a `cache HIT`, a shared cache can return a response **without contacting the origin**. A test running solely inside Spring cannot prove an upstream cache bypasses correctly.

| Testing tier | Example tools | Can detect | Cannot prove alone |
| --- | --- | --- | --- |
| Service/unit | JUnit, repository tests | Owner/tenant query scoping, permissions, internal cache keys | Browser/CDN HTTP caches |
| Servlet in-process | MockMvc, `spring-security-test` | Controllers, filter chain, body/headers per principal | Out-of-JVM reverse proxy/CDN |
| Reactive in-process | WebTestClient, `springSecurity()` | WebFlux security chain and response headers | Real edge caches |
| Proxy integration | Reverse proxy in test environment | Bypass rules, TTLs, and some cache-key scenarios | Every PoP and production CDN rule |
| End-to-end | `curl`/HTTP client against CDN domain | Final body and headers, A/B same-URL flow through edge | SPA state, bfcache, all browsers |
| Browser regression | DevTools, Playwright/Selenium | Browser HTTP cache, session switch, Back/Forward, service workers | Cache behavior in every geographic region |

### 3.1. Safe Flow

```mermaid
sequenceDiagram
    participant A as Alice
    participant E as CDN/Proxy
    participant S as Spring Security
    participant B as Bob
    A->>E: GET /api/account/me, credential A
    E->>S: BYPASS shared cache
    S->>S: Authenticate and authorize Alice
    S-->>E: 200 + body A + no-store
    E-->>A: Body A
    B->>E: GET same URL, credential B
    E->>S: BYPASS shared cache
    S->>S: Authenticate and authorize Bob
    S-->>E: 200 + body B + no-store
    E-->>B: Body B
```

### 3.2. Failure Flow

```mermaid
sequenceDiagram
    participant A as Alice
    participant E as Edge cache by URL
    participant S as Spring Security
    participant B as Bob
    A->>E: GET /api/account/me (A)
    E->>S: MISS
    S-->>E: 200 Alice body
    E-->>A: Alice body
    Note over E: Bug: cached by Host+Path without bypassing private API
    B->>E: GET same URL (B)
    E-->>B: HIT, Alice body
    Note over S: Spring never receives Bob's request
```

This is a **misconfiguration pattern to catch**, not the default behavior of every CDN. Many CDNs default conservatively, yet operators may enable improper forced-cache rules.

## 4. Relevant Headers and How to Read Them Accurately

Spring Security provides an anti-HTTP-caching header set by default:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

When the application explicitly sets a cache header, Spring Security usually yields control to the application. Therefore, private endpoints must be checked to ensure **the final response includes `no-store`**, not necessarily expecting `Pragma`/`Expires` as well if the controller already set its own `Cache-Control`.

| Directive | Meaning for compliant caches | Use for private data |
| --- | --- | --- |
| `no-store` | Prohibits storing response for reuse | **Preferred** for sensitive bodies |
| `private` | Prohibits shared caches from storing; private caches may store | Consider only if local device storage is acceptable |
| `no-cache` | May be stored but must revalidate before reuse | Does not replace `no-store` |
| `max-age=60` | Allows reusing while fresh for 60s if validly stored | Avoid when permissions must revoke immediately |
| `public` | Allows shared caches to store under HTTP rules | Never apply to personalized responses |
| `s-maxage=300` | Freshness lifetime for shared caches | Use only for public content |
| `must-revalidate` | Once stale, must revalidate successfully | Not a no-store directive |

`Pragma: no-cache` in a **response** has no standard anti-storage semantics equivalent to `no-store`. `Expires: 0` marks a response already stale; it does **not** forbid storing.

### 4.1. Cookies, Authorization, and `Vary`

- `Cookie` or `Set-Cookie` **does not automatically mean `private` or `no-store`**. CDN policies vary, especially when forced-cache rules exist.
- Under RFC 9111, shared caches face special restrictions for requests carrying `Authorization`, yet response directives like `public`, `s-maxage`, or `must-revalidate` can allow shared caching under standard conditions. Never treat a token as a guarantee against shared caching.
- `Vary: Cookie`/`Vary: Authorization` helps HTTP-compliant caches select variants, yet **does not enforce access control** and can cause high key cardinality or cross-user mixing if ignored by a proxy.
- For account- or tenant-specific endpoints, the cleaner pattern is **`Cache-Control: no-store` at the origin and BYPASS shared cache** at the CDN/proxy.

### 4.2. `Age`, `Via`, and Cache Status Are Not Standalone Proof

`Age: 120` reports estimated age of a cached entry; `Via` may list intermediaries; `X-Cache: HIT`, `CF-Cache-Status`, or vendor headers are non-uniform operational signals. A HIT on `/assets/app.<hash>.js` is normal. A HIT on `/api/account/me` requires serious investigation, yet **HIT/MISS status does not replace asserting identity-accurate bodies**.

## 5. A/B Test Plan Through a Shared Cache

### 5.1. Rules to Keep the Request Identical

- Both accounts call the **same scheme + host + path + query** and the same HTTP method.
- Change only credentials/session and identity-bound headers defined by contract.
- Never attach `?user=alice` or different timestamps per account: doing so creates two separate cache keys and masks bugs.
- Never send `Cache-Control: no-cache`/`Pragma: no-cache` on the **primary HIT-detection test**, as some caches will revalidate or bypass.
- Use distinct markers so any Bob response containing Alice's marker fails immediately.
- Run both **A→B→B→A** and **B→A→A→B** orders with proper cache priming to avoid testing in only one direction.
- When comparing origin and CDN, use the same identity/URL and an authorized origin route; never disable HTTPS/certificate checks for convenience.

### 5.2. Practical Test Matrix

| ID | Scenario | Expectation | Risk detected |
| --- | --- | --- | --- |
| A1 | Alice GET `/api/account/me` | 200, Alice marker, `no-store` | Wrong origin policy |
| A2 | Bob GET **same URL** immediately after Alice | 200, Bob marker, no Alice marker | Shared-cache cross-user leak |
| A3 | Bob GETs again, then Alice GETs again | Always matches each account | Cache "ownership flip" |
| A4 | Anonymous GET same URL | `401` or valid redirect, no private body | Cache serving unauthenticated callers |
| A5 | Alice logs out, replays GET with old session | Never returns Alice's body | Session invalidation / cache |
| A6 | Bob sends Alice's ETag in `If-None-Match` | Never accepts validator for wrong representation | Out-of-scope `304` |
| A7 | Alice's permission to document D1 is revoked | `GET`/`HEAD`/`Range` all denied | Post-change permissions |
| A8 | Bob GETs Alice's document D1 | `403`/`404`, zero D1 bytes | IDOR/BOLA or cache |
| A9 | Tenant Blue calls same path as Tenant Red | Sees no Tenant Red data | Tenant isolation / cache key |
| A10 | Concurrent A/B GETs on same URL | Every response matches owner | Collapsed forwarding / race |
| A11 | `401`/`403`/`404`/`302` responses | No private body/header leak or public TTL | Mis-cached errors/redirects |
| A12 | Public hashed JS/CSS file | CDN HIT allowed, identical bytes across accounts | Ensure caching wasn't disabled globally |
| A13 | Back/Forward after account switch | No lingering private state | Browser cache / SPA / bfcache |
| A14 | Per-user API response compressed with gzip/br | Body still matches caller identity | Cache key / `Vary` variant mismatch |

**Do not check only HTTP `200`/`401`.** At minimum verify owner, marker, unexpected body content, response cache policy, and proxy path used. A `200` response carrying the right user's data whose `Cache-Control` was rewritten by the edge to `public, max-age=600` must still count as a policy failure.

## 6. Spring MVC (Servlet) Application Example

Create an illustrative endpoint returning synthetic data that differs by principal.

### 6.1. Spring Security Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .requestMatchers("/api/account/**").authenticated()
                .anyRequest().authenticated())
            .build();
    }
}
```

`authenticated()` only requires login for the route. If URLs carry IDs, tenants, or record ownership, the service must still check who is allowed to view **each record**.

### 6.2. Controller Explicitly Emitting `no-store`

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrivateAccountServletController {

    record AccountView(String owner, String marker) {}

    @GetMapping(
        path = "/api/account/me",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<AccountView> me(Authentication authentication) {
        String user = authentication.getName();
        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(new AccountView(user, "PRIVATE-" + user.toUpperCase()));
    }
}
```

Synthetic response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff

{"owner":"alice","marker":"PRIVATE-ALICE"}
```

This keeps focus on cache testing; it does not replace DB services scoped by tenant/owner or real-world DTO field-filtering policies.

## 7. Testing Servlet with MockMvc

Spring Boot Test example with `spring-security-test` and the integrated filter chain:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PrivateCacheMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void personalResponseBelongsToEachUser() throws Exception {
        mvc.perform(get("/api/account/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(jsonPath("$.owner").value("alice"))
            .andExpect(jsonPath("$.marker").value("PRIVATE-ALICE"));

        mvc.perform(get("/api/account/me").with(user("bob")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(jsonPath("$.owner").value("bob"))
            .andExpect(jsonPath("$.marker").value("PRIVATE-BOB"));

        mvc.perform(get("/api/account/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.marker").value("PRIVATE-ALICE"));
    }
}
```

**Critical limitation:** `.with(user(...))` creates a synthetic authentication per request; it **does not simulate real login cookies, chained logout, CDNs, or reverse proxies**. This test proves the origin emits the right body/headers along the Servlet path. Separate tests through a domain with real caches are needed to prove no cross-account replay occurs.

Additional tests should cover anonymous access (status per API entry point, zero private body) and `GET /api/documents/{id}` by an authenticated user who does not own the file. With form login, anonymous callers may receive a `302` redirect; with bearer token APIs, `401`—write assertions matching your contract rather than guessing.

## 8. Corresponding Setup in Spring WebFlux (Reactive)

### 8.1. SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/assets/**").permitAll()
                .pathMatchers("/api/account/**").authenticated()
                .anyExchange().authenticated())
            .build();
    }
}
```

### 8.2. Reactive Controller

```java
import java.security.Principal;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PrivateAccountReactiveController {

    record AccountView(String owner, String marker) {}

    @GetMapping(
        path = "/api/account/me",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    Mono<ResponseEntity<AccountView>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(new AccountView(
                p.getName(), "PRIVATE-" + p.getName().toUpperCase())));
    }
}
```

This is an **alternative** to the Servlet controller; do not register both on the same URL in one example. `Mono` does not automatically isolate HTTP caches. If a service uses an application cache or Reactive-unsafe thread-locals, data mixing risks still exist.

### 8.3. WebTestClient Checking Two Accounts

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class PrivateCacheReactiveTest {
    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient().build();
    }

    @Test
    void eachPrincipalGetsItsOwnPrivateBody() {
        client.mutateWith(mockUser("alice"))
            .get().uri("/api/account/me")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Cache-Control", ".*no-store.*")
            .expectBody()
            .jsonPath("$.owner").isEqualTo("alice")
            .jsonPath("$.marker").isEqualTo("PRIVATE-ALICE");

        client.mutateWith(mockUser("bob"))
            .get().uri("/api/account/me")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Cache-Control", ".*no-store.*")
            .expectBody()
            .jsonPath("$.owner").isEqualTo("bob")
            .jsonPath("$.marker").isEqualTo("PRIVATE-BOB");
    }
}
```

`springSecurity()` wires WebFlux security test support into the client. This test **does not instantiate a shared cache**: a separate end-to-end test is required. If the app uses sessions/`WebSession` or real tokens, write dedicated tests obtaining credentials via the login flow to verify logout.

## 9. End-to-End: Sending the Same URL Through CDN/Reverse Proxy

### 9.1. Preparation

Run in an authorized environment with synthetic data. Prepare two independent bearer tokens or two separate cookie jars (if session-based). Never hardcode credentials into source code or logs, and never capture real customer payloads.

Use **one fixed URL**:

```text
https://staging.example.com/api/account/me
```

Requests **change only credentials**, never path, query, or host. If you append `?user=alice` and `?user=bob`, the proxy can create two distinct cache keys and miss the bug.

### 9.2. Simple Test Sequence with `curl`

```bash
# Token variables must be provided securely in the test environment.
BASE_URL="https://staging.example.com"

# Alice warms the URL.
curl -sS -D - \
  -H "Authorization: Bearer ${ALICE_TOKEN}" \
  "${BASE_URL}/api/account/me"

# Bob calls the EXACT same URL without sending cache-buster requests.
curl -sS -D - \
  -H "Authorization: Bearer ${BOB_TOKEN}" \
  "${BASE_URL}/api/account/me"

# Continue with Bob, then Alice, on the same URL.
curl -sS -D - \
  -H "Authorization: Bearer ${BOB_TOKEN}" \
  "${BASE_URL}/api/account/me"

curl -sS -D - \
  -H "Authorization: Bearer ${ALICE_TOKEN}" \
  "${BASE_URL}/api/account/me"
```

In real environments, avoid printing bodies and bearer tokens to shared terminals/logs; this example uses synthetic markers solely for learning. Verify identity-accurate payloads for Alice/Bob, `no-store` at the edge, and cache status/trace headers if exposed by your provider.

### 9.3. Regression Script with Assertions

The snippet below uses `bash`, `curl`, `jq`, and synthetic data matching `{"owner":"alice","marker":"PRIVATE-ALICE"}`. Secrets are injected via environment variables from a CI secret store:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${BASE_URL:?Missing BASE_URL}"
: "${ALICE_TOKEN:?Missing Alice token}"
: "${BOB_TOKEN:?Missing Bob token}"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
url="${BASE_URL%/}/api/account/me"

request_and_assert() {
  local user="$1" token="$2"
  local code
  code="$(curl -sS \
    -D "$tmp/headers" \
    -o "$tmp/body" \
    -w '%{http_code}' \
    -H "Authorization: Bearer $token" \
    "$url")"

  if [[ "$code" != "200" ]]; then
    echo "FAIL: status is not 200 for $user"
    exit 1
  fi
  if ! grep -Eqi '^cache-control:.*no-store' "$tmp/headers"; then
    echo "FAIL: private endpoint missing Cache-Control: no-store"
    exit 1
  fi

  local owner marker
  owner="$(jq -r '.owner' "$tmp/body")"
  marker="$(jq -r '.marker' "$tmp/body")"
  if [[ "$owner" != "$user" || "$marker" != "PRIVATE-${user^^}" ]]; then
    echo "FAIL: body does not belong to $user"
    exit 1
  fi
}

request_and_assert alice "$ALICE_TOKEN"
request_and_assert bob   "$BOB_TOKEN"
request_and_assert bob   "$BOB_TOKEN"
request_and_assert alice "$ALICE_TOKEN"

echo "PASS: no cross-user content replay"
```

The script checks body/headers against fixtures only, and **does not itself prove cache HIT/MISS**; pair it with origin access logs and trace/CDN cache status. It expects the `owner`/`marker` schema and `200` API responses; adapt to your real contract and never deploy synthetic schemas on production data.

Never enable `set -x` on runners holding secrets; also note that tokens passed as `curl` CLI arguments may be visible to users with process-inspection access on that host. For cookie-based APIs, log into **two separate cookie jars**—never share a jar or browser session in edge tests.

### 9.4. Do Not Accidentally Invalidate Your Cache Test

The primary test **must not** send:

```http
Cache-Control: no-cache
Pragma: no-cache
```

because these request directives can force caches to revalidate or bypass, making results look safe even when the HIT path is broken. Never add random/timestamp query strings per account or leave DevTools **Disable cache** enabled and treat that as a full HTTP caching test.

After the normal HIT test passes, write a **separate** test for revalidation and validators to ensure conditional paths also behave correctly.

## 10. `ETag`, `304`, and Permission Testing

A `Cache-Control: private, no-cache` response lets the browser store the body while requiring revalidation before reuse. Suppose Alice received:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "alice-r17"
Content-Type: application/json

{"owner":"alice","theme":"dark"}
```

On the next call, Alice can send `If-None-Match: "alice-r17"`. The server must **authenticate and authorize the current caller** before returning `304 Not Modified`, because `304` permits compliant caches to reuse the body stored from the earlier `200`.

### 10.1. Validator Test Cases

| Case | Request | Expectation |
| --- | --- | --- |
| V1 | Alice GETs Alice's resource | `200`, Alice's body + representation-accurate ETag |
| V2 | Alice sends old ETag while still authorized | `304` allowed if representation unchanged |
| V3 | Bob sends **Alice's ETag** to the same URL | Never returns `304` merely because validator matches Alice's representation |
| V4 | Alice's access is revoked, sends old ETag | Must deny per policy, never reuse old copy |
| V5 | Edge tries serving cached Alice body to Bob | Blocked by `private`/`no-store` and bypass rules |

`304` having no body **does not mean no leak**, because the browser can reuse its stored body. For highly sensitive data, `no-store` is usually easier to verify than allowing private storage and relying on revalidation. Never use `Vary: Cookie` as a substitute for permission checks.

## 11. Logout, Account Switching, and Permission Changes

### 11.1. Session-Based Logout

For a session-based Servlet app:

1. Alice calls the authenticated API and verifies Alice's marker.
2. Send a valid `POST /logout` with CSRF token when CSRF is enabled.
3. Resend **that exact old cookie/session** to the same URL through both origin and edge.
4. Expect rejection (`401` or login redirect per contract), never Alice's marker.
5. Bob logs in on the same device: must never receive Alice's data from HTTP cache or UI state.

In WebFlux, verify security context/`WebSession` cleanup per configured logout handlers. With self-contained JWTs, deleting the token in the frontend **does not revoke** copied tokens; when immediate revocation is required, implement appropriate TTL/revocation/introspection.

### 11.2. Permission Changes Without Logout

For file `D1` owned by Alice, an admin revokes access after Alice's initial download. Alice's next request—including `If-None-Match`, `HEAD`, or `Range`—must evaluate current permissions. Never let HTTP caches or application caches replay stale copies against updated permissions.

With signed URLs from object storage, an issued URL acts as a capability and remains valid until expiration; use short TTLs, revocation mechanisms, or an authorizing proxy if product requirements are strict.

### 11.3. Browser Still Displays Old Content

If both the origin API and CDN reject requests after logout yet the UI still displays Alice's information, inspect:

- Browser HTTP cache entries stored before `no-store` was enabled.
- SPA state, query caches, `localStorage`, `sessionStorage`, `IndexedDB`.
- Back/forward cache (bfcache) snapshots restoring DOM and JavaScript state.
- Service worker `CacheStorage` if a PWA cached private APIs.

`Cache-Control: no-store` does not wipe all of these automatically. Browser tests must exercise Back/Forward, multiple tabs, account switching, offline mode, and lifecycle-aligned state cleanup.

## 12. File Downloads, `HEAD`, and `Range`

An `/api/documents/{id}/download` file may hold an invoice or payslip. Never publicly cache it just because the URL ends in `.pdf`. Private files require `no-store`, CDN bypass, and **document owner/tenant authorization**.

### 12.1. File Matrix

1. Alice GETs `/api/documents/D1/download` owned by Alice: authorized, response carries exact bytes.
2. Bob GETs **the same D1 URL**: `403`/`404` per contract, zero Alice bytes.
3. Anonymous GETs D1: denied.
4. Bob tries `HEAD` and `Range: bytes=0-1023` on D1: still denied, never returns a valid `206` for an unauthorized document.
5. Alice's permission is revoked and she retries D1: denied across both origin and edge.

When Spring supports partial content (`206`), every Range request must still check permissions. Shared caches must never share one user's byte slices with another. `Content-Range` and `Content-Length` must match the returned slice rather than blindly using full file length.

### 12.2. Web Cache Deception

A CDN might force-cache URLs ending in `.css`/`.pdf`; if the origin still returns private HTML/JSON for URLs carrying those suffixes due to loose routing/fallbacks, private content can be cached as an asset. Test unusual route variants in an **authorized environment** and replace cache-by-extension rules with an **allowlist of genuinely public resources**.

## 13. Concurrency, Tenants, and Request Collapsing

Many shared caches collapse concurrent requests to the same URL during a cache MISS to reduce origin load. If a response contains credential-dependent data and the edge fails to segregate callers properly, **collapsed forwarding** can broadcast the wrong body across concurrent users.

Design a staging test with light concurrency (e.g., 10–20 nearly simultaneous A/B requests, scaled to infrastructure limits and test authorization). Every response must carry the right owner/marker regardless of completion order. Test both with a cold cache and after one account has warmed the URL path.

With multiple tenants, do not test only `/api/account/me`. Test endpoints where the same path returns tenant-specific data (via host, claim, header, or resource ID). A cache key omitting hostname/tenant can cause cross-tenant leaks. For authorized data, the most verifiable rule remains **not using shared HTTP caching**, rather than stuffing every authorization attribute into cache keys.

## 14. Aligning CDN/Proxy Configuration with Invariants

There is no universal syntax across CDNs, but the policy must be explicit before translating into vendor config:

```text
# Policy pseudocode (not specific Nginx/CDN syntax)
ALLOW_SHARED_CACHE:
    /assets/**   (public, content-hashed)
    /public/**   (only if body is user/tenant-independent)

BYPASS_SHARED_CACHE:
    /api/account/**
    /api/documents/**
    /dashboard
    /auth/**
    /logout
    all URLs whose body depends on user or tenant

DEFAULT:
    do not force-cache every GET merely because status is 200
    honor origin Cache-Control
    allow shared cache only on verified public routes
```

Also verify: rules overriding `no-store`, edge TTLs, cache key/query/host/`Vary`, requests with `Cookie`/`Authorization`, caching of error/redirect responses, stale-on-error, CDN purge/invalidation, and whether all PoPs have received the updated config.

### 14.1. Never Leave Stale Cached Entries Around After Fixing

If origin/edge previously emitted `public` on a sensitive API, switching to `no-store` **does not guarantee** existing stored copies disappear. When a leak is found, block the faulty rule, purge/invalidate affected cache entries, assess impact safely from logs, and re-run the A/B suite against the same domain.

### 14.2. Do Not Disable Public Asset Caching Just to Make Tests Pass

`/assets/app.<hash>.js` is expected to return `public, max-age=31536000` and cache cleanly in browsers and CDNs. Privacy testing does not demand disabling caching system-wide: it demands that **only public data be shared**, while user-bound data receives a dedicated policy.

## 15. Root-Cause Diagnosis When Tests Fail

| Observation | Primary suspect | How to distinguish |
| --- | --- | --- |
| Bob receives Alice's body **directly from origin** | Broken authorization/service/application cache | Test service by user and tenant; inspect queries and internal cache keys |
| Origin right, Bob wrong **only via CDN** | Broken cache key or edge rule | Compare origin vs. edge responses/traces; inspect bypass and TTL |
| `no-store` at origin yet edge returns `public` | Proxy rewriting policy | Fix edge rule; compare final headers |
| Origin fixed yet bug persists on one PoP | Stale cached entry or propagation lag | Check purge and PoP rollout |
| MockMvc A/B PASS, staging FAIL | In-process test lacks shared cache | Add E2E tests against staging domain |
| Test always MISSes due to random query or `no-cache` request | Test accidentally bypasses cache | Use identical URL and normal requests |
| Server returns `401` yet browser still shows data | SPA/bfcache/PWA/client state | Test Back/Forward and state cleanup |
| Bob receives `304` with Alice's validator | Out-of-scope revalidation | Authorize before validators; check representation and permissions |
| File GET denied yet Range succeeds | Inconsistent auth on partial requests | Check `HEAD`/`Range`/`GET` under the same security policy |
| A/B succeeds yet cross-tenant leak occurs | Tenant resolution or app cache | Test two tenants on same URI with owner/tenant assertions |
| `X-Cache: HIT` on public JS file | Likely normal | Confirm body is user-independent |
| Error response contains private marker | Error handler/proxy accidentally cached payload | Audit `401`/`403`/`404`/`302` and header policies |

Debugging workflow: **(1)** call origin with A/B; **(2)** if origin fails, inspect `SecurityContext`, method security, tenant queries, and internal caches; **(3)** if origin passes, call the same URL through edge; **(4)** inspect cache rules/keys, header rewrites, logs, and purges; **(5)** if the network is clean yet the browser still shows old data, inspect bfcache/SPA/storage; **(6)** re-run the entire matrix after fixing.

## 16. Acceptance Criteria and Test Reporting

A test run can report PASS when:

- Per-user responses contain the exact owner/tenant/marker; no other user's marker appears in bodies or sensitive headers.
- Sensitive responses emit `Cache-Control: no-store` and CDN/proxy never forces shared caching against policy.
- Anonymous callers and logged-out credentials receive no private data.
- With validators, permissions are checked before `304`; after permission revocation, stale copies are never reused.
- Private files enforce ID-based authorization across `GET`/`HEAD`/`Range` where supported.
- Browsers do not retain improper private state across account switches.
- Public assets still cache effectively rather than being disabled globally to satisfy security tests.
- All edge tests traverse the real cache path without altering per-user URLs to evade caching.
- Test logs contain only synthetic data, statuses, and safe trace IDs—never real tokens.

Example report:

```text
TEST: PRIVATE_RESPONSE_ISOLATION
ENV: staging + test CDN
URL: GET /api/account/me (same URL every run)
IDENTITIES: alice, bob, anonymous
ORDER: A -> B -> B -> A
ASSERT: owner, private marker, status, Cache-Control, edge trace
RESULT: PASS
API CACHE: BYPASS / no-store
PUBLIC ASSETS: HIT permitted
SECURITY LOGS: contains no real tokens/bodies
```

PASS means **verified for the tested scope, configuration, and point in time**, not a perpetual guarantee across all PoPs and browsers. Whenever CDN rules, session models, authentication flows, or URL normalization change, re-run the regression suite.

## 17. Hands-on Exercise

An invoicing app using Spring Security exposes:

- `GET /api/account/me` returns personal details.
- `GET /api/invoices/current` returns the session's current invoice.
- `GET /api/invoices/{id}/download` returns a private PDF.
- `GET /assets/app.8f64c2.js` returns public content-hashed JS.
- Alice belongs to tenant Red (marker `RED-ALICE-741`), Bob belongs to tenant Blue (marker `BLUE-BOB-926`).
- The CDN currently enforces `cache all GET 600s` keyed by `Host + Path`, ignoring cookies and query strings.

**Tasks:**

1. Explain why passing MockMvc/WebTestClient does not prove the CDN cannot leak data.
2. Design A→B→B→A and B→A→A→B tests keeping the exact same URL; specify body/header assertions.
3. Write updated CDN rules with a public-asset allowlist and private-API bypass.
4. Design a test where Bob sends Alice's `If-None-Match`; explain why an out-of-scope `304` is dangerous.
5. Test unauthenticated callers, logout, and post-revocation behavior.
6. Test `GET`/`HEAD`/`Range` against Alice's PDF when Bob lacks permission.
7. Test concurrent requests on staging under reasonable load.
8. Explain how to distinguish a Spring origin bug from an edge-only bug.
9. Explain why switching to `no-store` does not retroactively purge previously cached entries.
10. Propose a CI report template free of tokens and real personal data.

**Hints:** Origin must return accurate per-principal bodies, `no-store` on private APIs, and per-document ID protection. The CDN bypasses identity-bound routes and caches only versioned public assets. Test the **exact same URL**, distinct markers, authorization before conditional GETs, purge faulty caches, and retest along the real edge path. In browsers, add checks for SPA state, bfcache, and service workers after account switching.

## References

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): shared/private caches, `no-store`, `Authorization`, `Vary`, revalidation, and cache keys.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ETag, `304`, conditional requests, HTTP Range, and status codes.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default cache headers and application-supplied policies.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): cache control for Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): cache control for WebFlux.
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `user()` and Servlet testing.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `mockUser()` and WebTestClient.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): testing MVC at the application layer.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): testing WebFlux.
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): browser and shared caches.
- [OWASP — Web Cache Deception](https://owasp.org/www-community/attacks/Web_Cache_Deception): dynamic content cached as static resources.
