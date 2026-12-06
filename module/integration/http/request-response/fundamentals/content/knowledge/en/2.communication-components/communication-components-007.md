# Distinguishing Network Connections, HTTP Requests, and User Sessions

In HTTP request–response communication, three concepts—**network connection**, **HTTP request**, and **user session**—often appear at the same time, yet have **different lifecycles, states, and responsibilities**. One connection can carry many requests; one login session can span many connections; and a request can be sent with no login session at all.

Confusing these three layers leads to mistaken claims such as "closing TCP logs the user out," "every request opens a socket," "having a TLS connection means the user is authenticated," or "a timeout means the server never processed it." This lesson in the **Communication Components** group follows URLs, methods, headers, bodies, status codes, protocols, and connections to clearly separate each layer, then applies them to cookies, API tokens, caching, redirects, load balancing, and error handling.

## 1. Three Concepts, Three Different Questions

| Concept | Question it answers | Typical scope / lifecycle | Commonly observed signals |
| --- | --- | --- | --- |
| **Network connection** | Over which channel are two endpoints exchanging bytes? | Exists while establishing and maintaining one connection hop; can be reused | IP/port, TCP connection, TLS handshake, QUIC connection, timeout |
| **HTTP request–response** | On this exchange, what action is the client requesting on which resource, and what result returns? | Each logical HTTP exchange; may share a connection with other requests | URL/path, method, headers, body, status code, response headers/body |
| **User session** | How does the system recognize and maintain a user's interaction context across requests? | Defined by the app: from creation/login until expiration, logout, or revocation | Session cookie, server-side session store, bearer token, verified identity |

Brief distinction:

- **Connection** is the **transport pipe**. It does not itself hold a rule like "user A is logged in."
- **Request** is a **specific request message**. Each request carries its own method, target, headers, and optional body.
- **User session** is **application/auth-layer context** linked across multiple requests; HTTP does not automatically create a login session just because a connection stays open.

These three lifecycles can relate to each other without a one-to-one mapping. In particular, a TCP connection between a reverse proxy and an origin can be **reused for requests belonging to many different users**; never use that connection as proof of user identity.

### Overview Diagram

```mermaid
flowchart TB
    S["User A's app session\nTime-limited cookie or token"] --> R1["Request 1: GET /v1/me"]
    S --> R2["Request 2: GET /v1/orders"]
    S --> R3["Request 3: POST /v1/orders"]
    R1 --> C1["Network connection X"]
    R2 --> C1
    R3 --> C2["Network connection Y"]
    C1 --> O["HTTP server / gateway"]
    C2 --> O
```

The diagram shows **one session** can tie together **multiple requests**; those requests can use **one or multiple connections**, depending on HTTP version, connection reuse, routing, and network conditions.

## 2. Network Connection: Where Bytes Travel

For the URL `https://api.example.test/v1/products/42`, the client typically needs a transport path to the network endpoint serving that domain:

1. Parse the URL to obtain scheme, host, port, path, and query.
2. Resolve the domain name if needed; DNS caches or configuration mechanisms may omit this step on subsequent calls.
3. Establish a connection/transport to the endpoint, which may be a CDN or gateway rather than the origin.
4. For HTTPS, establish TLS security; HTTP/3 uses QUIC with integrated TLS 1.3, whereas HTTP/1.1 and HTTP/2 typically run over TCP/TLS when using HTTPS.
5. Transmit HTTP messages over the established channel; additional requests may follow on the same connection or open another connection.

**A DNS lookup is not an HTTP request**, and routers/NAT typically operate only at the network layer rather than becoming HTTP servers just because packets traverse them.

### 2.1. TCP Connections and TLS Connections Are Not Login Sessions

A TCP connection is typically identified by endpoint IP/port pairs and protocol within a network scope. TLS builds a secure channel over an appropriate transport, protecting transmitted data and authenticating endpoints per certificate configuration. TLS may support **session resumption** to shorten future security handshakes.

Even though the term "TLS session" exists, it is **not an application user session**. A user logging in with a cookie today does not mean the cookie is permanently bound to one specific TLS connection; closing the old connection and opening a new one does not automatically drop login state.

Conversely, completing a TLS handshake with `api.example.test` only means the client established a secure channel to an endpoint verified by TLS mechanisms. It **does not prove the client is logged in as an application user**.

### 2.2. Connections Are Reused

```mermaid
sequenceDiagram
    participant C as Client
    participant H as HTTP/1.1 server

    Note over C,H: One TCP/TLS connection kept open
    C->>H: GET /v1/products/42
    H-->>C: 200 OK + body
    C->>H: GET /v1/products/43
    H-->>C: 200 OK + body
    C->>H: POST /v1/cart
    H-->>C: 201 Created
    Note over C,H: Connection may close later
```

In HTTP/1.1, a connection can typically be kept open to process multiple requests sequentially. In HTTP/2, one connection can hold **multiple concurrently active streams** (multiplexing). In HTTP/3, requests can use streams inside a **QUIC connection**, reducing certain transport-level head-of-line blocking issues compared to HTTP/2 over TCP.

| Version | Typical transport | Multiple HTTP requests share a connection? | Easy-to-remember trait |
| --- | --- | --- | --- |
| HTTP/1.1 | TCP; HTTPS uses TLS over TCP | Yes, usually sequential reuse; pipelining is rarely used in practice | Cuts cost of re-opening connections |
| HTTP/2 | TCP; HTTPS uses TLS over TCP | Yes, multiple streams can run concurrently | Multiplexing within a single connection |
| HTTP/3 | QUIC over UDP, with TLS 1.3 built into QUIC | Yes, multiple streams over one QUIC connection | Not TCP-based; streams are independent per QUIC mechanics |

The HTTP version affects **how requests are carried** without changing the basic meaning of `GET`, `POST`, status `200`/`404`, or the function of a session cookie.

### 2.3. One Request Can Traverse Multiple Connections

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS / HTTP/3"| E["CDN"]
    E -->|"HTTPS / HTTP/2"| G["Gateway"]
    G -->|"Internal HTTP/1.1"| O["Origin API"]
```

A single logical HTTP request is forwarded across multiple hops, yet each hop can have its own connection, protocol version, and TLS endpoint. Therefore:

- The browser reporting `HTTP/3` does not prove the origin receives HTTP/3.
- The client receiving `502 Bad Gateway` can stem from a **gateway → origin** connection failure even though the **client → gateway** connection works completely fine.
- The origin sees the gateway's IP as its direct peer; if original client info is needed, use configured and trusted forwarded/tracing mechanisms rather than treating peer IP as an account identifier.

## 3. HTTP Request: A Semantically Independent Exchange

Once a transport path is ready, the client constructs a request with a **method**, **target URL/path**, **headers**, and an optional **body**. Text HTTP/1.1 example for readability:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
X-Request-ID: request-001

```

The origin might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Details to read:

| Component | Role in **a specific request** |
| --- | --- |
| `GET` | Requests reading a resource representation; in HTTP semantics, GET is safe and idempotent |
| `/v1/products/42?locale=vi` | Target resource and query parameters |
| `Host` | Identifies target host/authority in HTTP/1.1 |
| `Accept` | Client wants JSON format |
| `X-Request-ID` | Label correlating logs/tracing if used by the system; not a login identity |
| `200 OK` | Response received and request succeeded per HTTP semantics |
| `Content-Type` | Type of the returned representation body |
| `Cache-Control` | Metadata governing HTTP caching for this response |

A request's response can be `200`, `201`, `204`, `3xx`, `4xx`, or `5xx`. A client can have **multiple in-flight requests** and still hold only one login session, or send requests with no session info at all.

### 3.1. Not Every Request Needs a User Session

For example, `GET /v1/public-catalog` can be publicly accessible. A client sending no cookies or tokens can still get `200 OK`. Conversely, `GET /v1/me` requiring authentication can return `401 Unauthorized` when valid credentials are missing.

Requests for images, JavaScript files, or health-check endpoints also commonly **do not represent a logged-in user session**. They are still full HTTP requests.

### 3.2. An HTTP Message Is Not a Socket

In HTTP/2 and HTTP/3, requests are represented via headers and protocol-appropriate streams/frames, not a raw `GET ... HTTP/1.1` start line as in the example. Even so, each request carries its own method, target, and metadata.

**Multiple requests on one connection** do not automatically merge into one "long request." Conversely, a single HTTP response with a large or streaming body can be transmitted **over a long duration** while still belonging to one logical request, unless another communication mechanism is used.

## 4. User Session: Context Lives at the Application Layer

HTTP is designed so each request has its own semantics; the protocol does not automatically provide a "logged-in account" merely by keeping a connection open. Applications wanting to remember a user, shopping cart, language preference, or authentication state must design a way to **correlate requests**.

Common approaches:

1. **Server-managed sessions:** the server stores context in memory/database/Redis; the client holds a **session identifier** typically sent via cookie. When a new request arrives, the server looks up the session ID to restore state.
2. **Bearer tokens:** the client sends a token in the `Authorization: Bearer ...` header on every request requiring authentication. The server validates the token and permissions; tokens can be opaque strings requiring introspection or JWTs carrying certain claims.
3. **Hybrid approaches:** e.g., a cookie holding a session identifier while the app stores user info on the server; or short-lived access tokens paired with a controlled refresh-token mechanism.

**User session** does not strictly have to mean a specific server-side record. Even with self-contained claim tokens, a system can speak of a login session experience, even though state storage/revocation differs from a traditional session store.

### 4.1. How Does a Cookie Session Work?

Illustrative example: after the app successfully authenticated on an earlier request, the origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: sid=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax

{"message":"Authenticated"}
```

On subsequent requests matching the cookie's scope, the browser can automatically send:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Accept: application/json
Cookie: sid=<opaque-session-id>

```

The application checks the session ID, determines user/permissions per policy, and can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"u123","displayName":"User A"}
```

`<opaque-session-id>` is a **placeholder**, not a real session token. In practice, a session ID value must be unguessable, protected, and kept out of URLs, logs, and response bodies. A session ID is a **secret used to access the session**, not a public request ID.

Cookie attributes to understand:

| Attribute | Meaning |
| --- | --- |
| `Secure` | Browser only sends the cookie over suitable secure connections (special-case environments/addresses handled separately by browsers) |
| `HttpOnly` | Page JavaScript cannot read the cookie via `document.cookie`; the cookie can still be sent with valid HTTP requests |
| `SameSite=Lax` | Restricts sending the cookie in certain cross-site contexts per SameSite policy, helping mitigate some CSRF risks |
| `Path=/` | Path scope where the browser can send the cookie; not a secure authorization boundary between applications |
| `Domain` (if set) | Defines domain scope for sending the cookie per rules; if omitted, usually a host-only cookie |
| `Max-Age` / `Expires` | Controls how long the browser retains the cookie; does not force the server session to stay valid until that time |

Cookies **do not automatically carry access permissions**: the application must validate the session, authorize per resource, manage expiration/revocation, and defend against CSRF when using cookie auth for state-changing operations. `SameSite` helps, yet is not a complete CSRF defense across every architecture.

### 4.2. Session ID and Session State Are Two Different Things

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API server
    participant S as Session store
    Note over B,S: Session created after authentication
    A-->>B: Set-Cookie: sid=opaque-value
    B->>A: GET /v1/me + Cookie: sid=...
    A->>S: Look up session ID
    S-->>A: userId, permissions, expiry
    A-->>B: 200 OK + profile
    Note over B,S: Later, a new network connection may open
    B->>A: GET /v1/orders + same Cookie
    A->>S: Verify session and permissions
    S-->>A: Session valid
    A-->>B: 200 OK + order list
```

The transport path can change between two requests. As long as the session store entry remains valid and the browser sends back the valid cookie, the user is still recognized.

**Servers do not necessarily have to query Redis on every single request:** some architectures use session caching or other token-based validation. The diagram simply illustrates the common server-side session mechanism.

### 4.3. How Do Bearer Tokens Differ from Session Cookies?

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>

```

Here, the client explicitly supplies the access token; the API validates the token per contract (issuer, audience, signature/introspection, expiration, permissions...). Never assume **having a token** means **having permission to act on every resource**.

Comparison:

| Criterion | Cookie holding server-side session ID | Bearer access token |
| --- | --- | --- |
| What the client holds | Opaque ID to look up server session | Token serving as access credential |
| How it is sent | Browser usually sends cookie automatically when scope and policy match | Client usually sends it in `Authorization` on each request |
| Server state | Usually has a session store or equivalent state storage | Can self-verify certain tokens or call introspection, depending on token type |
| Expiration/revocation | Can delete/invalidate session on server and clear client cookie | Must handle expiration and proper revocation/rotation mechanisms |
| Specific risks | Session fixation, CSRF with cookie auth, session ID leak | Bearer token leak, replay, insecure token storage |
| Tied to a TCP connection | Not fixed to a single connection | Not fixed to a single connection in standard Bearer authentication |

These are two **mechanisms for carrying authentication/context proof**, not two types of network connections. Whether using cookies or bearer tokens, endpoints must still enforce permissions on **each request per policy**.

## 5. One Session Can Span Many Requests and Many Connections

Consider a scenario where a user opens a website, logs in, and then visits the orders page:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant E as CDN / Gateway
    participant O as Origin API
    Note over B,E: Connection 1
    B->>E: POST /sessions (login)
    E->>O: Forward request
    O-->>E: 200 + Set-Cookie: sid=...
    E-->>B: 200 + Set-Cookie
    B->>E: GET /v1/me + Cookie (same connection if possible)
    E->>O: Forward request
    O-->>E: 200 + JSON
    E-->>B: 200 + JSON
    Note over B,E: Connection 1 closes / network switches
    Note over B,E: Connection 2
    B->>E: GET /v1/orders + same Cookie
    E->>O: Forward request
    O-->>E: 200 + JSON
    E-->>B: 200 + JSON
```

The session continues to work after the old connection closes because a session is not determined by socket state. Conversely, if the app **revokes the session** on user logout, old cookies/tokens are no longer accepted even while an HTTP/2 connection remains open.

### Scenario: Two Browser Tabs

A user opens two tabs on the same site. Each tab can issue many requests, and the browser may share one connection or use several depending on origins and policies, yet **the cookie store of the same browser profile** is normally shared per cookie scope. Both tabs can share the same user session.

Opening an independent **private/incognito profile** or a different browser profile usually separates the cookie store; even when visiting the same hostname, it can hold a different user session or no session.

### Scenario: Reverse Proxy Using a Connection Pool

Nginx/gateway receives requests from user A and then user B and may reuse one upstream connection to the origin for both requests (depending on capabilities and configuration). Therefore:

> **Do not map "one TCP connection from the gateway" to "one user."** Identity must come from each request's auth credentials/context and be verified across the system's trust boundary.

This also impacts logging: remote IP/port at the origin is insufficient to identify a real user.

## 6. Lifecycle and Event Comparison Table

| Event | Network connection | HTTP request | User session |
| --- | --- | --- | --- |
| Client sends new request over keep-alive | Can stay open | **Creates a new request** | Can stay unchanged |
| Browser opens another tab | May reuse or open extra connection | New requests | Usually shares session within same profile and cookie scope |
| User switches from Wi-Fi to 4G | Old TCP connection usually drops; QUIC supports connection migration when conditions allow | Interrupted requests may need retry | Can remain valid |
| HTTP/2 multiplexes streams | One connection holds many streams | Multiple logically independent requests | One or many sessions depending on requests/app |
| Server returns `401` due to expired session | Connection can stay open | Request received HTTP `401` response | Session is no longer accepted |
| User logs out | Does not require closing connection | May involve a logout request | Session is revoked per app mechanism |
| Client times out waiting for response | Connection/request may cancel or depend on implementation | Client unsure whether result arrived | Usually does not automatically log out |
| Gateway routes request to another replica | Upstream connection differs | Same logical request forwarded, or new request on retry | Must be verified against appropriate session store/tokens |

Cells describe **typical behavior**, not guarantees across every browser/framework. Sessions, connection pools, and retries are controlled by separate layers.

## 7. What Does a User Session Need Across Multiple Backend Replicas?

Suppose an API runs three origin instances behind a load balancer:

```mermaid
flowchart LR
    B["Browser\nCookie: sid=..."] --> G["Gateway / Load balancer"]
    G --> O1["API instance 1"]
    G --> O2["API instance 2"]
    G --> O3["API instance 3"]
    O1 --> S[("Shared session store")]
    O2 --> S
    O3 --> S
```

If sessions are stored **only in instance 1's RAM**, the next request load-balanced to instance 2 will not find the session. Solutions depend on requirements:

- **Shared session store:** instances look up a shared session store (e.g., Redis/database), suitable when centralized session revocation and failover handling are needed.
- **Sticky sessions / session affinity:** the LB tries to steer requests from the same client to one instance; consider durability when instances are removed, disconnected, or scaled.
- **Multi-instance token validation:** every instance validates tokens with shared configuration/keys/issuer, paired with consistent expiry, revocation, and permission checks if required.

**Sticky sessions do not mean "holding one single TCP connection."** Affinity can use cookies or other keys to select instances across different requests/connections. Nor should sticky sessions be treated as a complete substitute for session data design when high availability is required.

Specifically, **terminating TLS at the gateway** does not automatically inform the gateway of internal user sessions. The gateway must receive or verify auth context per contract, and the origin must ensure access paths cannot bypass security.

## 8. Java Spring Boot Example: Application Session Across Multiple Requests

The following example illustrates how **an application stores a language preference in an HTTP session** rather than tying it to a TCP connection. It does not implement real login and is not a security mechanism. Assume the project uses **Java 17+, Spring Boot 3 / Spring MVC, and a servlet container** with the Spring Web dependency.

```java
package example.session;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/demo/preferences")
public class PreferenceController {

    public record PreferenceInput(String language) {}

    @PostMapping
    public ResponseEntity<Void> save(
            @RequestBody PreferenceInput input,
            HttpServletRequest request) {

        if (input == null
                || (!"vi".equals(input.language())
                    && !"en".equals(input.language()))) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "language must be vi or en"
            );
        }

        // Create/fetch application session; does not open a new TCP connection here.
        HttpSession session = request.getSession(true);
        session.setAttribute("preferredLanguage", input.language());

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping
    public ResponseEntity<Map<String, String>> read(
            HttpServletRequest request) {

        // Do not create a session just to read the default preference.
        HttpSession session = request.getSession(false);
        String language = "vi";

        if (session != null
                && session.getAttribute("preferredLanguage") instanceof String value) {
            language = value;
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("language", language));
    }
}
```

Things to observe:

1. **The servlet container** manages HTTP requests and `HttpSession` objects; the controller never touches raw TCP sockets.
2. `POST /demo/preferences` saves the language in the session and returns **`204 No Content`** with no response body.
3. When the container creates a session for the first time, it usually sets a **session cookie** (such as `JSESSIONID` in classic servlet configs). Exact cookie name and attributes depend on container/security config.
4. `GET /demo/preferences` uses an existing session if present; this is a GET that only **reads context**, making no business write changes.
5. `Cache-Control: no-store` restricts HTTP caches from storing the response, since preference data can vary per session.
6. `HttpSession` holds state per request/application session. It **does not guarantee data survives restarts or multiple replicas** unless session persistence/distribution is configured.

This example only shows where state lives; it does not implement authentication, CSRF protection, session rotation, or production cookie configuration. When using session cookies for auth in real APIs, add all such safeguards per design.

### 8.1. Practicing with a Cookie Jar Using curl

If running the example app at `http://localhost:8080`, run using `curl` on Linux/macOS or `curl.exe` on Windows PowerShell:

```bash
# Step 1: POST saves preference; store returned cookie in cookie jar.
curl -i -c session-demo.cookies \
  -H 'Content-Type: application/json' \
  -d '{"language":"en"}' \
  http://localhost:8080/demo/preferences

# Step 2: New GET request, sending back the cookie from the file.
curl -i -b session-demo.cookies \
  http://localhost:8080/demo/preferences

# Step 3: Without cookie jar => default preference.
curl -i http://localhost:8080/demo/preferences
```

Step 2 is expected to return `{"language":"en"}`; step 3 typically returns `{"language":"vi"}` if the client holds no other session cookie. The requests are **three separate HTTP messages**. Running three separate `curl` commands typically opens independent connections, yet step 2 still reads state thanks to the **session cookie**, not because the first connection stayed open.

The `session-demo.cookies` file holds test session data, so never share it, commit it to git, or use sensitive real sessions in examples. In PowerShell, replace `curl` with `curl.exe` and adjust line continuation characters accordingly, or write each command on a single line.

### 8.2. Secure Cookies and HTTPS in Production

The local example uses `http://localhost` for easy testing and does not represent production security config. Production apps need HTTPS, session cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`; auth flows need CSRF/session fixation defenses, lifetimes, and revocation. These attributes can be configured at the framework/container or gateway.

## 9. When Is It a Connection Error, Request Error, or Expired Session?

The three layers fail differently. A client must distinguish an **arrived HTTP response** from a **transport error prior to receiving a response**.

| Symptom | Is there an HTTP response? | Primarily involves | Usually appropriate action |
| --- | --- | --- | --- |
| DNS cannot resolve host | Usually no | Name lookup / network path | Check hostname, DNS, connectivity |
| TCP connection refused or reset | Possibly no | Transport/connection endpoint | Check server/port, upstream, controlled retry |
| TLS handshake/certificate failure | Usually no | Secure channel establishment | Check certificate, hostname, trust; do not disable verification carelessly |
| `400 Bad Request` | Yes | Malformed request syntax/input | Fix request |
| `401 Unauthorized` | Yes | Missing or invalid credentials | Handle login/refresh credentials per contract |
| `403 Forbidden` | Yes | Operation not permitted | Check permissions, do not retry endlessly |
| `404 Not Found` | Yes | Resource/route not found | Check ID/URL or resource state |
| `408 Request Timeout` | Yes, if server generates this response | Server did not receive full request in time | Check send timing, retry policy |
| `429 Too Many Requests` | Yes | Quota/rate limit | Slow down, inspect `Retry-After` if present |
| `502 Bad Gateway` | Yes | Gateway encountered bad upstream response | Check proxy → origin hop |
| `503 Service Unavailable` | Yes | Serving component temporarily unavailable | Check `Retry-After` if present, backoff |
| `504 Gateway Timeout` | Yes | Gateway did not get timely upstream response | Inspect timeouts and per-hop logs |
| Client self-timeout / aborted `fetch` | Possibly no | Client/request/connection | Determine whether request already caused side effects |
| Session expired while connection stays open | May receive `401` or another API-defined response | Application-layer state/identity | Re-authenticate or end logged-in state |
| User logged out then called auth endpoint | May receive `401` | Session revoked | Stop sending invalidated tokens |

**`401` does not mean "TCP dropped"**; the server can keep the connection open for subsequent requests. **`504` is an HTTP response**, whereas a client timeout before receiving a response may have no status code to read. Never treat "status = 0" as a standard HTTP status code; some APIs use 0 only to indicate an application/tool-level failure.

### 9.1. Losing the Response After Business Logic Succeeded

Suppose a client sends `POST /v1/orders` and the origin commits the order. The `201 Created` response is lost due to a dropped connection. The client cannot be sure whether it succeeded:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward
    O->>D: Create order
    D-->>O: COMMIT succeeded
    Note over C,G: Client-side connection drops
    O-->>G: 201 Created
    Note over G,C: Client may not receive 201
```

This is an issue of **single-request execution and outcome observability**, not necessarily a session error. The client still being logged in does not reveal whether the previous request committed.

To retry operations with side effects safely, APIs usually require an **idempotency key**, status-check endpoint, or suitable reconciliation mechanism. Never automatically resend every `POST` simply due to a dropped connection; the request might re-run on another replica.

### 9.2. Session Expiration Does Not Force Connection Expiration

A server can mark a session expired after an idle interval or maximum lifetime. When the client keeps sending the old cookie over an open connection, protected endpoints can return `401`; the transport remains working. When the user logs in again, the system can create a new session and replace the cookie without **closing every TCP connection**.

### 9.3. Logout Is Not Just Deleting a Browser Cookie

With server-side sessions, proper logout generally must **invalidate the session on the server** and instruct the browser to delete the cookie. With bearer tokens, revocation depends on design: short-lived tokens, revocation lists, refresh token rotation, centralized session management, etc. Deleting a cookie on the client does not prove all server tokens or sessions were revoked.

## 10. How Do Cookies, Caching, and Redirects Relate to Sessions?

### 10.1. Caches Can Serve Responses Without Querying the Session Store

An HTTP cache in the browser/CDN can return a stored `GET` entry when valid. For public data (product images, CSS files), this is normal. For `GET /v1/me` or `GET /v1/orders`, care is required because the representation depends on the **logged-in user**.

Example private response not meant for storage:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"u123","orders":[123,124]}
```

`no-store` is a no-storage directive for compliant HTTP caches; it does not guarantee existing application caches/logs or old data elsewhere vanish automatically. Another option can be `private` with appropriate freshness/revalidation policies if **private browser caches** are allowed to store while forbidding shared caches.

**Never serve a `public` copy of user A's data to user B** just because the URL matches. `Vary` helps caches distinguish request headers affecting representations, yet does not replace access-control design and non-shared-cache policies for sensitive data.

### 10.2. Cookies and Content Negotiation

A user might send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Cookie: sid=<opaque-session-id>

```

The cookie lets the app identify the **session**, while `Accept`/`Accept-Language` help the server choose the desired **representation**. Do not merge roles: `Content-Type` of a request body does not mean the client wants JSON back, and `Accept` does not authenticate the user.

If a public response varies by `Accept-Language`, the origin can send `Vary: Accept-Language` so caches pick the right variant. If language is stored privately in the session and alters the response, define an appropriate cache policy to avoid sharing personalized copies.

### 10.3. Redirects Are Not a New Login

After authentication, a server may return:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: sid=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax

```

The browser can send a **new request** to `/dashboard` and attach the cookie if scope/policy permits. These are **two consecutive requests**, yet they can belong to **one session**. With `303`, the client normally uses `GET` for the new URL (except `HEAD`); `307` and `308` require keeping method/body when automatically following redirects.

When redirecting to a **different host or origin**, cookies may no longer be sent due to Domain/Path scope, SameSite policy, or credentials mode. Never place bearer tokens or session secrets in redirect query strings to "stay logged in": URLs can leak through logs, browser history, or intermediaries.

### 10.4. CORS Neither Creates Nor Verifies Sessions

JavaScript on `https://app.example.test` calling an API at `https://api.example.test` is **cross-origin**. If cross-origin cookies need to be sent via `fetch`, the app must set the right `credentials` mode, and the server must return CORS headers permitting the specific origin and credentials. A CORS response shared with credentials cannot use `Access-Control-Allow-Origin: *`.

CORS is a policy enforced by **browsers** controlling whether JavaScript can read cross-origin responses; it is **not** a login or authorization mechanism. Likewise, `SameSite` concerns **site context**, which differs from CORS **origin** checks. A request that is cross-origin yet same-site still has distinct cookie/CORS rules to evaluate.

## 11. Identifying Signals per Layer When Debugging

### 11.1. Three Identifiers That Cannot Replace Each Other

| Identifier | Usage scope | Should it be treated as a secret? |
| --- | --- | --- |
| **Connection ID / 4-tuple, socket info** | Connection/flow of one network hop; helps inspect timeouts, reuse, peer | Operational info; not a user credential |
| **Request ID / trace ID** | Correlates logs and spans for each call or call chain | Must not be used for auth; avoid embedding sensitive data in ID values |
| **Session ID / access token** | Proof of access or key to look up user session | **Yes**, must be protected like a credential; never log or put in URLs |

A system can have **separate connection IDs per hop**, a **cross-chain request ID**, and a **session ID outliving many requests**. Do not log full session cookies just to correlate requests; use trace IDs and safely sanitized user IDs per observability policy.

### 11.2. Practical Observation with curl

Given an available test API (replace the illustrative domain with a real endpoint), you can inspect:

```bash
# Status, headers, and body of an HTTP request
curl --include https://api.example.test/v1/products/42

# Connection/protocol details on the hop visible to curl
curl --verbose https://api.example.test/v1/products/42

# Send two HTTP requests within one curl process:
# connection reuse depends on host, protocol, and connection policy
curl --verbose \
  https://api.example.test/v1/products/42 \
  https://api.example.test/v1/products/43

# Send a conditional request: still a new request, even if response is 304
curl --include \
  -H 'If-None-Match: "p42-v7"' \
  https://api.example.test/v1/products/42
```

`curl --verbose` only shows what curl and its configured proxy see; it does not automatically reveal every hop of the system. Never share output containing cookies, bearer tokens, passwords, or personal information.

Testing sessions requires a server/test API with cookie support; do not conclude "curl got logged out" merely because a new command did not pass a cookie jar. Curl does not automatically persist cookies across **separate processes** unless you explicitly use a cookie jar.

### 11.3. Diagnosing Question by Question

1. **Is the endpoint reachable?** Check DNS, IP/port, TLS, transport, and HTTP version on the **client hop**.
2. **Is there an HTTP response yet?** If yes, read status/headers/body; if not, handle network/timeout errors separately.
3. **Did the request reach the right route?** Check URL/method, gateway, server logs, and request ID.
4. **Did the request carry auth proof?** Check presence/format/policy of cookie or `Authorization` header **without logging secret values**.
5. **Is the session/token valid and authorized?** Check expiry, revocation, session store, tenant/resource permissions.
6. **Which caches are involved?** Browser HTTP cache, Service Worker cache, CDN shared cache, or app cache may affect observed data without replacing the session.
7. **Did the request modify data?** On client timeout, verify idempotency/transactions and request traces before retrying.

## 12. Common Misconceptions

- **"HTTP is stateless so you cannot log in."** HTTP does not natively retain login sessions across requests; applications build correlation via cookies, session stores, tokens, or other schemes.
- **"One TCP connection equals one user."** No. One connection can carry many requests, including requests from different users via a proxy pool.
- **"Every request opens a new connection."** No. HTTP/1.1 typically uses keep-alive, and HTTP/2 and HTTP/3 support multiple requests over one connection.
- **"A session only lives for one connection."** No. Cookies/tokens can be sent across many requests over multiple connections.
- **"TLS session means user session."** No. TLS secures transport; user sessions are managed by the application.
- **"Closing a tab or losing Wi-Fi definitely logs you out."** No. The session may remain valid; applications may have separate timeout/logout policies.
- **"Having a cookie means you are authenticated."** No. A cookie may hold preference data or an expired session ID; the server must still verify permissions.
- **"Getting `401` means the connection was closed."** No. `401` is an HTTP response; the connection can continue to be used.
- **"Timeout means the request never ran."** No. The server might have committed changes while the response was lost.
- **"Request ID is session ID."** No. Request IDs serve tracing; session IDs are credentials/session context and must be kept secret.
- **"Cache HIT confirms the session is still valid."** No. A cache can serve a response without consulting the origin; private APIs require proper cache policies.
- **"JWTs always allow instant logout/revocation."** Not by default. Revocation depends on token design and state checks.
- **"Cookie SameSite and CORS are the same policy."** No. They enforce different browser rules; server authentication/authorization is still required.

## 13. Practical Scenarios

**Scenario A.** A browser uses HTTP/2 over a single TCP connection and loads product listings, cart, and notifications simultaneously. How many HTTP requests are there? Are three TCP connections required?

**Scenario B.** A logged-in user switches from Wi-Fi to cellular data and the browser opens a new connection. Why can they remain logged in?

**Scenario C.** A gateway uses upstream keep-alive for two users A and B. The origin sees the same remote IP/port across multiple requests. Can it conclude they belong to the same account?

**Scenario D.** A client sends `GET /v1/me` without cookies/tokens and receives `401`. Is this a DNS/TLS error or a missing-credentials issue at the application layer?

**Scenario E.** A user logs out yet the browser keeps an HTTP/2 connection open to the API. How must the next request carrying the old cookie be handled if the server already revoked the session?

**Scenario F.** The server commits `POST /v1/orders` successfully, yet the client loses connection before receiving `201`. Why can an immediate retry create duplicate orders?

**Scenario G.** A CDN returns JSON containing user A's info to user B. Is this merely a connection-pooling issue, or also an HTTP caching and authentication configuration issue?

**Scenario H.** A client accesses `https://api.example.test` via a gateway; the browser reports HTTP/3 while the origin logs HTTP/1.1. Is there a contradiction?

**Scenario I.** In the `PreferenceController` example, why can `POST` and `GET` requests from two separate curl processes still read the same language value when using a cookie jar?

**Scenario J.** A client sends `Authorization: Bearer ...` yet the server returns `403`. Why is "having a valid token" not necessarily sufficient to perform the operation?

### Reference Answers

1. A: There are **three logical requests**. HTTP/2 can multiplex all three over **one connection**; actual connection count depends on client and infrastructure.
2. B: The session is linked via cookies/tokens and application state, not bound permanently to the old connection; if the session remains valid, requests on the new connection can be authenticated.
3. C: No. The gateway can share an upstream connection across multiple users; identity must come from each request's authentication context.
4. D: It is an HTTP `401` response, typically related to authentication, not evidence of DNS/TLS failure.
5. E: The server must reject the revoked session (usually `401` on auth-required endpoints), even while the transport remains open.
6. F: Business changes may already be committed; an idempotency key or result lookup per contract is needed before retrying.
7. G: This can be a **shared cache policy/cache key** mistake exposing private data, and authentication/authorization design must also be checked; connection pooling does not justify sharing private data.
8. H: No. HTTP version and TLS connections can differ between client → gateway and gateway → origin.
9. I: The second process sends back the `JSESSIONID` cookie (or configured session cookie name); the servlet container uses the session ID to retrieve the active state regardless of whether the initial TCP connection still exists.
10. J: `403` can mean the request was understood yet refused; a present/valid token does not prove the user has permission for that specific resource.

---

**Remember:** **Connection** is the data-transport hop, **HTTP request–response** is an individual exchange with its own URL/method/headers/body/status, and **user session** is application context linked across multiple exchanges via cookies, tokens, or equivalent mechanisms. Keeping a connection open does not create a login; closing a connection does not automatically end a session; having a session does not guarantee a request completed. When handling errors, retries, caching, redirects, or authorization, identify **which layer is changing state** and **which layer holds observable evidence**.
