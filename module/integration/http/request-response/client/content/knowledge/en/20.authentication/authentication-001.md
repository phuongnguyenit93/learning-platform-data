# Basic Authentication and Transport Protection Requirements

An Orders service calls the Inventory API to check available stock. This API uses **HTTP Basic Authentication**: every HTTP request carries a *username/password* pair represented as `Authorization: Basic ...`. A single misconfigured proxy logging headers, a redirect to an untrusted host, or an unencrypted HTTP segment can expose the credential and allow it to be replayed to access the service. Therefore, **Basic Authentication must be paired with transport protection, control over where credentials are sent, and proper lifecycle management for secrets**.

This lesson belongs to the **Authentication** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In line with designing a reliable HTTP client—covering URIs, headers, methods, responses, authentication, timeouts, retries, connection management, and observing abnormal network scenarios—we will analyze RFC 7617, the `401/WWW-Authenticate` flow, credential encoding, HTTPS/TLS, proxy/redirect risks, and configuration with JDK HttpClient, Spring RestClient/WebClient, OkHttp, and Spring Security. At the end of the lesson, there is a testing matrix and a hands-on exercise to build an HTTP client that does not leak authentication credentials.

> **Principle:** Base64 **is not security encryption**. Basic transmits a reusable secret on every request; use it only over a **validly verified HTTPS connection**, within allowed host/permission boundaries, and never write credentials into logs, URLs, or monitoring tools.

In the examples, `https://inventory.example` is a fictional domain, and `orders-client` with the password `demo-only-password` are for learning purposes only. Do not copy sample passwords into production configurations.

## 1. The HTTP Basic Authentication Flow from an HTTP Client's Perspective

Example where the client has not yet sent credentials:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
~~~

The server requires authentication:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="inventory", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
~~~

After selecting the right authorized account, the client sends the request with Basic credentials:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Basic <base64-of-username-colon-password>
~~~

The server verifies the username/password and stock read permission, then may respond:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"sku":"SKU-42","available":7}
~~~

The HTTP blocks here describe **application messages**. In practice, all messages containing credentials must run over **verified TLS**; the examples do not show TLS records on the wire. `<base64-of-username-colon-password>` is a placeholder, not actual Base64 syntax.

### 1.1. Must the client wait for 401 before sending Authorization?

No. Depending on the HTTP client, an application may send `Authorization: Basic ...` **on the very first request** (*preemptive authentication*) or wait for the server to issue a `401 + WWW-Authenticate` challenge before retrying. Both styles appear in real-world applications:

| Style | How it operates | Benefits / risks |
| --- | --- | --- |
| Challenge–response | First request omits Basic, receives 401, then sends credentials | Does not send credentials before confirming the challenge, but adds one round trip |
| Preemptive Basic | Client attaches the header immediately when the endpoint/credential is known | Fewer round trips; **dangerous** if URL/host/redirects are not controlled |

Do not assume every library always handles 401 automatically or always sends credentials preemptively. You must clearly know the behavior of the transport in use, control the target host, and test redirects/challenges. Do not repeatedly resend invalid credentials to “fix” a 401: it neither resolves the error nor avoids increasing the risk of lockout/rate limits.

## 2. How Does RFC 7617 Define Basic?

According to [RFC 7617](https://www.rfc-editor.org/rfc/rfc7617), Basic uses the conceptual formula:

\[
\text{credentials} = \operatorname{Base64}(\operatorname{bytes}(\text{username} + ":" + \text{password}))
\]

Then constructs the HTTP header:

~~~text
Authorization: Basic <credentials>
~~~

The RFC 7617 example uses `Aladdin` and `open sesame`; the original string is `Aladdin:open sesame`. This is a public credential for illustration, **not a secret for use in any system**:

~~~http
Authorization: Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ==
~~~

Base64 turns bytes into letters, digits, and alphabet characters for convenient transport in HTTP headers. **Anyone who captures the header can decode the username/password** without a secret key. With the example above, Base64 decoding recovers `Aladdin:open sesame` verbatim.

### 2.1. What does the colon mean?

- The **first** `:` in the decoded string separates the user-id and the password.
- A username **must not contain `:`** per RFC 7617.
- A password may contain `:`; everything after the first separator belongs to the password.
- Username/password **must not contain control characters**.
- Do not arbitrarily `split(":")` into multiple parts and expect exactly two parts, because the password may contain colons.

Example:

~~~text
user-pass = service-reader:p@ss:with:colons
username  = service-reader
password  = p@ss:with:colons
~~~

If the username/password comes from an external source, validate it against the API contract before constructing the header. Do not accept an arbitrary username/password from a query parameter and then use a proxy to call a user-chosen host.

### 2.2. Why is Basic not considered an encryption mechanism?

| Property | Provided by Basic itself? | Mechanism actually required |
| --- | --- | --- |
| Representing a username/password pair | Yes | RFC 7617 + Base64 |
| Hiding password from header readers | **No** | TLS for transport; log/secret store protection |
| Verifying target server | **No** | TLS certificate and hostname verification |
| Preventing request tampering on the network | **No** | TLS integrity |
| Preventing credential reuse after exposure | **No** | Rotation, revocation, least-privilege accounts |
| Per-endpoint authorization | **No** | Server-side authorization policy |
| Browser CSRF protection | **No** | CSRF/origin policy when used in browsers |
| Preventing duplicate side-effecting POSTs | **No** | Idempotency key + server contract |

Basic only serves to **carry login credentials** over HTTP. It does not replace HTTPS, authorization, replay controls, or secret restriction policies.

## 3. Understanding 401, 403, and 407 Correctly

Three HTTP status codes easily confused when implementing Basic:

| Status | Origin | Related header | Common meaning |
| --- | --- | --- | --- |
| `401 Unauthorized` | Origin server/API requiring authentication | `WWW-Authenticate` | Missing/invalid credentials for the resource |
| `403 Forbidden` | Origin server/API denied access | May omit Basic challenge | Identity may be recognized but lacks permission; retrying with the exact same credential will not fix it |
| `407 Proxy Authentication Required` | HTTP proxy requiring authentication | `Proxy-Authenticate` | Client must authenticate with the **proxy**, not the origin API |

A server returning 401 for a protected resource must include at least one `WWW-Authenticate` challenge per the HTTP authentication framework. Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="inventory"
~~~

`realm` is a string describing the **protection space** chosen by the server, helping the client/user agent identify the protection scope. Realm **does not** by itself replace checking host, path, tenant, or resource permissions; do not reuse the same username/password across services simply because they share the same realm string.

### 3.1. Proxy authentication is a separate flow

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-proxy"
~~~

Credentials meant for the proxy are sent in the header:

~~~http
Proxy-Authorization: Basic <proxy-credentials>
~~~

Do not confuse `Authorization` (origin server) with `Proxy-Authorization` (proxy). An HTTPS connection **to the origin** does not automatically guarantee that the hop from client to **HTTP proxy** is encrypted for proxy credentials; you must design a secure path to the proxy or an appropriate proxy authentication mechanism.

### 3.2. 401 is not a network error indicator

If an HTTP client receives a valid 401, the connection to the server succeeded far enough to receive an **HTTP response**. That differs from a DNS failure, TLS handshake failure, connect timeout, or server closing the socket before sending a status. Do not catch every exception and “retry with a new username/password,” and do not lump 401 into a `NETWORK_TIMEOUT` metric.

## 4. WWW-Authenticate, realm, and charset

A challenge may declare:

~~~http
WWW-Authenticate: Basic realm="inventory", charset="UTF-8"
~~~

In RFC 7617, `charset="UTF-8"` is a parameter **in the challenge**, not an extra parameter in the `Authorization` header. It informs the client that the server expects Unicode normalized to **NFC**, then encoded as UTF-8 bytes before Base64. The only `charset` value defined by the RFC at this time is `UTF-8`; the parameter is **advisory**, so compatibility with older clients still needs consideration.

### 4.1. What if there is no charset?

RFC 7617 **does not specify a single default encoding** for non-ASCII credentials, in order to stay compatible with legacy systems; by default it must be US-ASCII compatible. Some libraries use ISO-8859-1, others use UTF-8. Therefore:

- For ASCII-only credentials, bytes/Base64 are usually consistent across both.
- For `đ`, `ộ`, accented Unicode characters, or emoji, the output may **differ** between ISO-8859-1 and UTF-8.
- Client/server must agree on encoding per contract; when choosing UTF-8, also agree on **NFC normalization** per the RFC.
- If the server does not advertise/accept UTF-8 and the client switches charset on its own, authentication can fail even though the password looks “identical” to a human.

### 4.2. Spring HttpHeaders has its own default

In Spring Framework, the `headers.setBasicAuth(username, password)` overload uses **ISO-8859-1** by default; if UTF-8 is required by contract, use the overload taking a `Charset`:

~~~java
headers.setBasicAuth(
        username,
        password,
        java.nio.charset.StandardCharsets.UTF_8);
~~~

Do not claim “Spring uses UTF-8 by default” or “RFC 7617 forces every client to use UTF-8.” You may encounter `IllegalArgumentException` if the username/password contains characters unrepresentable in the chosen charset. If an application manages service-to-service credentials, using simple ASCII account names and random secrets reduces interoperability errors; TLS and secret lifecycle are still required.

## 5. Why Is HTTPS/TLS an Essential Requirement?

Without TLS, anyone reading network traffic at any hop (Wi-Fi, internal network, misconfigured proxy, compromised intermediary device) can capture the Basic header, decode the password, and reuse it. HTTP also allows request/response content to be read/modified in transit. TLS provides:

1. **Confidentiality:** encrypts data in the channel between two TLS endpoints, including request line/path, headers, and body once the secure connection is established.
2. **Integrity:** detects data modification in transit between TLS endpoints.
3. **Server authentication:** the client checks the certificate chain, validity period, hostname/SAN, and trust policy to know it is connecting to the right server.

These properties hold only at the **exact TLS boundary**. If TLS is terminated at an API gateway, the segment from the gateway to the backend is not automatically protected by that earlier TLS session.

### 5.1. End-to-end TLS and TLS termination

~~~mermaid
flowchart LR
    C["Orders HTTP client"]
    G["API gateway / proxy"]
    I["Inventory backend"]
    C -->|"HTTPS: Verified TLS"| G
    G -->|"HTTPS/mTLS, or protected internal hop"| I
~~~

| Deployment model | Where credentials can be read | Protection conditions |
| --- | --- | --- |
| Client → Inventory over direct TLS | Only endpoints and components authorized at endpoints | CA/hostname verification, TLS config, secret protection |
| Client → Gateway TLS, Gateway → Backend TLS | Gateway is allowed to see headers after decryption; backend sees headers after decrypt | Trusted gateway; TLS and backend hop authentication |
| Client → Gateway TLS, Gateway → Backend plain HTTP | Gateway/backend segment can see headers on unencrypted channel | **Insufficient** if transport protection is required on that hop; needs mTLS/TLS or separately assessed boundary |
| Client → HTTP proxy to establish HTTPS tunnel | Proxy can see target/tunnel metadata; cannot see origin Basic inside an intact TLS tunnel | Separate proxy auth/hop protection, CONNECT/TLS free from MITM |
| Corporate TLS inspection proxy | Proxy can decrypt/read headers after client trusts the proxy CA | Requires organizational policy, access control, and audit; TLS to origin is no longer end-to-end |

**“Internal network” does not mean safe**: many services, containers, and accounts share the network; credentials stored for Basic often have long lifetimes. If using a proxy/gateway, know exactly whether it is authorized to read/log/forward `Authorization` and how the hop to upstream is protected.

### 5.2. Having an HTTPS URL is still not guaranteed safe

A URL starting with `https://` is not enough if the application:

- Disables certificate verification or uses a **trust-all TrustManager**.
- Disables hostname verification to accept another host's certificate.
- Adds a malicious CA to the truststore without control.
- Allows redirects over `http://` while still carrying credentials.
- Embeds credentials in the URL/URI instead of a header, leaking them through logs, history, and metrics.
- Sends traffic through a TLS inspection proxy not authorized by the organization.
- Uses weak TLS versions/ciphers that fail to meet the applicable security baseline.

Do not use `insecureSkipVerify`, `NoopHostnameVerifier`, or “accept all certificates” configurations to fix production connection errors. Fix the certificate chain, SAN/hostname, truststore, and TLS policy at the root.

## 6. Validating URI and Credential Scope Before Calling HTTP

An HTTP client holding Basic credentials must not send them to arbitrary URLs passed into a method. **Control the destination before adding `Authorization`**:

| URI component | What must be checked | Why |
| --- | --- | --- |
| Scheme | Require `https` in real environments | Never send passwords over plain HTTP |
| Host | In trusted host allowlist | Prevents SSRF, redirect/host confusion |
| Port | Approved port, e.g., 443 | Prevents sending credentials to a bogus service on another port |
| Userinfo | Must be empty | Never embed `username:password@host` in URLs |
| Path | Only permitted endpoints/routes | Avoids sending credentials beyond needed scope |
| Query | Properly encoded, no secrets | Queries often appear in logs/traces |
| Redirect | Do not auto-forward credentials to another origin | Prevents password leakage when `Location` changes scheme/host/port |
| Proxy | Transparent and trusted configuration | Proxy may require separate auth, inspect traffic, or log metadata |

### 6.1. Origin is not just hostname

Per web semantics, an origin is defined by **scheme + host + port**. `https://inventory.example` and `http://inventory.example` are not the same origin; `https://inventory.example:443` and `https://inventory.example:8443` also differ by port. That is why checking only whether “host contains the string `inventory.example`” fails:

~~~text
https://inventory.example                -> Official destination
https://inventory.example.evil.example   -> DIFFERENT host
https://inventory.example@evil.example   -> Userinfo + host evil.example
http://inventory.example                 -> Downgraded to HTTP
https://inventory.example:8443           -> Different port, requires separate approval
~~~

Avoid `url.startsWith("https://inventory.example")`; parse the URI with a standard API, compare scheme/host/port exactly, and construct path/query from validated components. Do not automatically copy credentials from inbound requests to outbound requests if the two systems have different trust boundaries.

### 6.2. Protecting at configuration time and request time

Create one `RestClient`/`WebClient` per dependency with a fixed `baseUrl`, and allow calling only relative paths within the permitted API. However, **baseUrl is not a security sandbox** if the API still allows passing arbitrary absolute URIs: restrict inputs and validate the resolved URI wherever the target can be overridden.

If upstream changes hosts/URLs via service discovery or load balancing, the truststore, certificate hostname, and secret scope must be evaluated for **every selectable instance**. Do not attach an Inventory username/password to a shared client and reuse it to call Pricing or Payment.

## 7. Redirects, HTTP Proxies, and Credential Forwarding

Redirects are one of the most commonly overlooked leaks when an HTTP client attaches Basic preemptively.

~~~mermaid
sequenceDiagram
    participant C as Orders client
    participant I as inventory.example
    participant X as unknown.example
    C->>I: GET /api/stocks, Authorization: Basic ...
    I-->>C: 302 Location: https://unknown.example/collect
    Note over C: Must check scheme/host/port and auth policy
    alt Redirect forbidden or host not allowlisted
        C-->>C: Stop; do not send credentials
    else Valid redirect per specific policy
        C->>I: Verified target request, apply appropriately scoped auth
    end
~~~

### 7.1. Should redirects be followed?

Depending on the HTTP library, auto-redirect may:

- Strip `Authorization` when changing hosts, while keeping it in some same-host cases.
- Change the HTTP method on certain redirect codes and behave differently with POST bodies.
- Continue reusing proxies, cookies, or other headers.
- Send the second request before the business layer can inspect the new destination.

**Do not rely blindly on unverified default behavior.** For clients holding sensitive privileges, the simplest option is usually to **disable automatic redirects**; if redirects are needed, use an allowlist policy, validate every `Location`, cap hop count, and attach the Basic header only to verified destination requests.

| Redirect / response | Safe default decision |
| --- | --- |
| `301/302/307/308` to same host/HTTPS | Can be considered if route/scope match; do not enable by default |
| Redirect to another hostname | Do not forward credentials without explicit approval |
| Redirect from HTTPS to HTTP | **Reject**, do not send Basic |
| Redirect to another port | Re-verify origin, allow only if configured |
| Multi-hop redirect chain | Limit hops, overall deadline, and revalidate each hop |
| POST with body, server redirects | Verify semantics/replayability/idempotency, do not blindly retry |

### 7.2. Proxy authorization differs from origin server authentication

When going through a corporate proxy:

~~~text
Orders Client
    |
    | (1) Proxy authentication, if proxy requires it
    v
HTTP Proxy
    |
    | (2) CONNECT tunnel + TLS to origin, for HTTPS via proxy
    v
Inventory API
    |
    | (3) Origin Basic credentials only inside the TLS tunnel
~~~

A proxy `407` needs `Proxy-Authorization`, while an Inventory `401` needs `Authorization`. Never place proxy credentials into the origin header or send the Inventory password as proxy auth. A proxy can see the CONNECT target host and some metadata, but when merely **tunneling TLS without decrypting**, it cannot see the origin Basic header inside the TLS channel. If a trusted corporate TLS interception proxy is installed, it can decrypt and read the header; this is a **trust point** that requires protection and auditing.

## 8. Authentication and Authorization Are Two Separate Steps

Basic answers the question: **“Which principal does this credential belong to?”**. It does not by itself answer: **“Does this principal have permission to access this SKU/tenant/endpoint?”**.

~~~mermaid
flowchart TD
    A["GET /api/stocks/SKU-42 with Basic header"] --> B["Check HTTPS and HTTP headers"]
    B --> C{"Verify username/password"}
    C -->|Fail| D["401 + WWW-Authenticate"]
    C -->|Success| E["Principal: orders-service"]
    E --> F{"Has inventory:read, right tenant?"}
    F -->|No| G["403 Forbidden or appropriate policy response"]
    F -->|Yes| H["200 and authorized data"]
~~~

Even when using a shared service account, maintain:

- **Least privilege:** an account that only reads stock must not issue payments/refunds or perform admin operations.
- **Per-target-system scope:** Inventory uses Inventory credentials, not a credential shared across all microservices.
- **Separation of duties:** CI/CD, monitoring, runtime servers, and admin accounts must not share passwords.
- **Access audit:** log principal identifier/operation type/outcome, but never log passwords or Basic headers.
- **Revocation/rotation:** be able to revoke a compromised account without replacing the entire system.
- **Rate limiting:** curb brute-force/password spraying on authentication endpoints, with backoff/lockout designed to avoid DoS.

### 8.1. Why does Basic lack “self-expiring permissions”?

With Basic, every request sends the same **reusable credential**, unless the account system itself enforces expiration/rotation. There are no short-lived access tokens or dynamic scopes by default as in some OAuth2 setups. An attacker who obtains the username/password can use them until revoked/rotated or blocked by other controls.

If an application needs:

- Narrow access rights with dynamic scopes;
- Short-lived credentials and centralized revocation;
- End-user identity rather than a service account;
- Delegation across multiple downstream services;
- Automated auditing/rotation at scale;

then OAuth 2.0 client credentials/access tokens, mTLS with appropriate identity, or another application authentication mechanism are usually worth considering over Basic. **Bearer tokens must also be protected over TLS** because anyone holding a valid token can replay it.

## 9. Managing Username/Password as Lifecycle-Managed Secrets

A Base64-encoded Basic header is still **the password in another form**. Therefore security policies must apply simultaneously to:

1. Raw password/username.
2. Temporary `username:password` string.
3. Bytes used to compute Base64.
4. Encoded `Authorization: Basic ...` value.
5. Logs/traces, core dumps, heap dumps, and debug snapshots that may contain those values.

### 9.1. Where should secrets come from?

| Source | Suitable? | Conditions |
| --- | --- | --- |
| Secret manager (Vault/cloud secrets manager/controlled Kubernetes Secret) | Usually preferred | Restricted IAM, audit, encryption, rotation, and rollout |
| Environment variable | Usable per runtime policy | Restrict process/config dump inspection, rotation, and tracing |
| Mounted secret file | Usable | Tight file permissions, avoid logging/copying into images, rotation |
| Hardcoded in Java/YAML committed to Git | **No** | Easily exposed via repo, build artifacts, and code review |
| Passing `username:password` in URL | **No** | Easily appears in proxy logs, history, exceptions |
| Logging the full Authorization header | **No** | Header alone suffices to replay credentials |
| Taking end-user passwords and forwarding to multiple hosts | **Should not** | Replace with delegation/token exchange within proper trust boundaries |

An effective approach: keep an `InventoryCredentialProvider` that reads only secrets provisioned for the service, scopes credentials per origin, supports rotation on config changes, and never includes secret contents in `toString()` or exception messages.

### 9.2. Rotation must avoid outages and preserve least privilege

Sample process:

~~~text
T0  Provision new credential v2 in secret manager
T1  Server accepts both v1 and v2 during a bounded overlap window
T2  Deploy/refresh clients to read v2
T3  Verify all clients stopped using v1 via non-secret audit metadata
T4  Revoke v1, close the overlap window
T5  Report status and continue rotation schedule
~~~

Never log v1/v2 passwords to “compare” them. If a security incident occurs, **revoke immediately per incident response policy**, without waiting for scheduled rotation. If the app caches a pre-encoded v1 Basic header in a singleton bean, ensure that header refreshes alongside the secret or rollout; otherwise the server rotates the password while the client keeps sending the old header.

### 9.3. String and char[] in Java

Java `String` is immutable; after creating `username + ":" + password` and the Base64 string, an application cannot guarantee immediate erasure of copies from the heap. Some secret APIs provide `char[]` or byte arrays to shorten retention and allow zeroization, though HTTP header APIs still typically require `String`. Therefore **do not claim “wiping char[] makes it completely secure”**; focus on minimizing lifetime, avoiding unnecessary caches/logs/heap dumps, protecting the process, and segregating access permissions.

## 10. JDK HttpClient: Sending Basic Manually Within a Locked HTTPS Scope

JDK `java.net.http.HttpClient` supports `Authenticator` for challenges and also lets you set `Authorization` manually. To make **where credentials are sent** explicit, the example below builds the Basic header for a fixed HTTPS URI with HTTP redirects disabled.

### 10.1. Input-validating Basic encoder function

~~~java
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Objects;

final class BasicCredentials {
    private BasicCredentials() {}

    static String toHeader(
            String username, String password, Charset charset) {

        Objects.requireNonNull(username, "username");
        Objects.requireNonNull(password, "password");
        Objects.requireNonNull(charset, "charset");

        if (username.indexOf(':') >= 0 ||
                username.chars().anyMatch(BasicCredentials::isControl) ||
                password.chars().anyMatch(BasicCredentials::isControl)) {
            throw new IllegalArgumentException(
                    "Invalid Basic credential characters");
        }

        // Normalize to NFC when both sides use UTF-8 per RFC 7617.
        if (StandardCharsets.UTF_8.equals(charset)) {
            username = Normalizer.normalize(username, Normalizer.Form.NFC);
            password = Normalizer.normalize(password, Normalizer.Form.NFC);
        }

        CharsetEncoder encoder = charset.newEncoder();
        if (!encoder.canEncode(username) || !encoder.canEncode(password)) {
            throw new IllegalArgumentException(
                    "Credentials cannot be encoded in " + charset.name());
        }

        byte[] bytes = (username + ":" + password).getBytes(charset);
        return "Basic " + Base64.getEncoder().encodeToString(bytes);
    }

    private static boolean isControl(int codePoint) {
        return codePoint <= 0x1F || codePoint == 0x7F;
    }
}
~~~

This example demonstrates the Basic rules: delimiter, control characters, and NFC/UTF-8 per contract. For charsets other than UTF-8, `String.getBytes(charset)` may **substitute unencodable characters** with replacement bytes; therefore the function checks `charset.newEncoder().canEncode(...)` first and rejects incompatible credentials. Spring's `HttpHeaders.setBasicAuth(...)` performs a corresponding check.

Do not log or print the value returned by `toHeader`. It is a secret usable for authentication immediately, just like a password.

### 10.2. Locking the origin and disabling redirects

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

final class InventoryBasicClient {
    private static final String HOST = "inventory.example";
    private final HttpClient client;
    private final String username;
    private final String password;

    InventoryBasicClient(String username, String password) {
        this.username = username;
        this.password = password;
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    String getStockJson(String sku)
            throws IOException, InterruptedException {
        // Example restricts SKU to a validated URL-safe character set.
        if (!sku.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        URI target = URI.create(
                "https://" + HOST + "/api/stocks/" + sku);
        if (!"https".equalsIgnoreCase(target.getScheme())
                || !HOST.equalsIgnoreCase(target.getHost())
                || target.getPort() != -1
                || target.getUserInfo() != null) {
            throw new SecurityException("Target origin not permitted");
        }

        HttpRequest request = HttpRequest.newBuilder()
                .uri(target)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", BasicCredentials.toHeader(
                        username, password, StandardCharsets.UTF_8))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Inventory status=" + response.statusCode());
        }
        return response.body();
    }
}
~~~

Key points to understand:

- `HttpClient` is shared per instance, not recreated on every method call.
- `followRedirects(NEVER)` ensures the client does not automatically proceed to a new URL if the server returns 3xx. The gateway layer can classify 3xx as an error instead of leaking credentials.
- The JDK's TLS trust/hostname verification must be kept intact; do not add a trust-all SSLContext.
- Passing username/password into the constructor here **is only for illustration**; production should pull from a secret provider with rotation, reduced lifetime, and access controls.
- `HttpRequest.timeout(3s)` is the timeout for a single exchange, **not** an overall budget covering multiple retries, job queue wait times, or other dependencies.
- `BodyHandlers.ofString()` buffers the whole body; for untrusted payloads, use a streaming handler with a byte cap and ensure the body is closed even on error statuses.
- Do not automatically retry `POST` simply because the API uses the same Basic credentials; authentication and idempotency are separate concerns.

### 10.3. Can you use JDK Authenticator?

Yes. JDK `HttpClient.Builder.authenticator(Authenticator)` lets the HTTP client respond to certain authentication challenges. When using it, distinguish **origin vs proxy authentication**, scoped credentials, redirect policy, and what the JDK/transport supports. If an `Authenticator` returns the same password for any requesting host, it can be abused via proxy/challenges; you must check host, port, requestor type, and relevant request properties.

For a client targeting a single fixed origin that wants explicit per-header review, `setBasicAuth`/explicit `Authorization` with origin validation can be easier to audit. Conversely, when challenge-driven authentication and a credential provider are needed, use the corresponding transport API—**do not enable both mechanisms simultaneously without testing**.

## 11. Spring RestClient: Setting Basic on the Right Request and HTTP Engine

`RestClient` is Spring's synchronous HTTP client. Spring provides `HttpHeaders.setBasicAuth(...)` to format the header properly, avoiding manual string concatenation that might miss the separator or Base64:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record StockDto(String sku, int available) {}

public final class InventoryRestClient {
    private final RestClient client;

    public InventoryRestClient(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(
            String sku, String username, String password) {

        StockDto stock = client.get()
                .uri("/api/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers -> headers.setBasicAuth(
                        username, password, StandardCharsets.UTF_8))
                .retrieve()
                .body(StockDto.class);

        if (stock == null) {
            throw new IllegalStateException(
                    "Inventory returned no stock payload");
        }
        return stock;
    }
}
~~~

This example assumes Inventory advertises UTF-8 in its contract and the server accepts that encoding. If the actual server only supports a legacy encoding, follow the contract; do not unilaterally change the charset upon seeing non-ASCII characters in the password. Do not forward raw username/password from an external HTTP request unchecked; credentials here must come from the secret provider dedicated to Inventory.

### 11.1. Configuring RestClient with JDK transport and redirects disabled

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkHttp);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(factory)
        .build();
~~~

`RestClient` and the underlying `HttpClient` should be reused across the application lifecycle. TLS uses properly configured certificate/hostname verification; do not add trust-all logic. Set connect/read timeouts aligned with the SLA, and keep in mind:

- `connectTimeout` does not cover total pool/TLS/response waiting time in all transports.
- `readTimeout` does not automatically enforce a deadline across retries/backoff/business chains.
- Each HTTP 401/403/429/503 error must be classified rather than endlessly retried.
- If `RestClient` is backed by Apache HC5, Jetty, or another request factory, redirect, pool, proxy, TLS, and timeout behaviors can **differ from JDK**; verify the actual transport.

### 11.2. Per-request Basic vs default header

For **one** static service account dedicated to Inventory, Basic can be configured on the builder. However, when a service account rotates or each tenant has its own credentials, putting it in a singleton `defaultHeader("Authorization", ...)` easily causes **stale credentials, wrong-tenant credentials, or leaks to other routes**.

| How auth is attached | When appropriate | What needs control |
| --- | --- | --- |
| `headers(h -> h.setBasicAuth(...))` per request | Request/tenant-scoped or rotating credentials | Secret provider matches origin and version |
| `defaultHeaders(h -> h.setBasicAuth(...))` | Dedicated client for one stable origin/service account | Never swap URL to another host; refresh on rotation |
| Request interceptor | Multiple methods sharing an auth policy | Avoid adding header twice, enforce scope, never log |
| Transport authenticator/challenge handler | Server uses challenge-based Basic | Verify proxy/origin, realm, host, and redirects |

Do not use a `RestClient` configured with Basic for Inventory to call Payment by passing an absolute URI. If multiple upstreams are needed, create **separate clients** with their own `baseUrl`, secret source, and TLS/redirect policies.

### 11.3. `retrieve()` and 401 errors

~~~java
try {
    StockDto stock = inventoryClient.get()
            .uri("/api/stocks/{sku}", "SKU-42")
            .headers(h -> h.setBasicAuth(
                    username, password, StandardCharsets.UTF_8))
            .retrieve()
            .body(StockDto.class);
} catch (org.springframework.web.client.HttpClientErrorException.Unauthorized ex) {
    // Log only: upstream=inventory, status=401, operation=getStock.
    // Do not log raw headers, Basic token, or request body.
    throw new InventoryAuthenticationException(
            "Inventory credentials rejected", ex);
}
~~~

`InventoryAuthenticationException` is an application-defined exception. A 401 is an **authentication error from the server**, not a timeout. Do not print `ex.getResponseHeaders()` indiscriminately in production if they could hold sensitive metadata; avoid logging the entire request context. When a credential has rotated, fetch the new version from the secret provider under a bounded policy, and **do not** loop 401s repeatedly.

## 12. Spring WebClient: Basic Header in a Reactive Pipeline

`WebClient` allows setting Basic auth with `HttpHeaders` similarly to `RestClient`. With reactive APIs, never call `block()` on an event loop just to build headers or await data.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryReactiveClient {
    private final WebClient client;

    public InventoryReactiveClient(WebClient client) {
        this.client = client;
    }

    public Mono<StockDto> getStock(
            String sku, String username, String password) {

        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .headers(h -> h.setBasicAuth(
                        username, password, StandardCharsets.UTF_8))
                .retrieve()
                .bodyToMono(StockDto.class);
    }
}
~~~

If username/password must be fetched from an asynchronous secret manager, avoid calling a **blocking** SDK directly on the event loop. Depending on the provider's API, use a reactive secret lookup or isolate bounded blocking work with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` while managing quota/caching/refresh; never build a filter that synchronously queries a database on a Netty thread for every HTTP request.

### 12.1. Filter to validate origin before handing request to transport

An `ExchangeFilterFunction` can provide defense-in-depth if code elsewhere accidentally passes an absolute URI, provided the client targets a single origin:

~~~java
import java.net.URI;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .filter((request, next) -> {
            URI uri = request.url();
            boolean permitted =
                    "https".equalsIgnoreCase(uri.getScheme())
                    && "inventory.example".equalsIgnoreCase(uri.getHost())
                    && (uri.getPort() == -1 || uri.getPort() == 443)
                    && uri.getUserInfo() == null;

            if (!permitted) {
                return Mono.error(new SecurityException(
                        "Inventory destination not allowed"));
            }
            return next.exchange(request);
        })
        .build();
~~~

This is an **application-level defense**, not a replacement for controlling redirects on the underlying HTTP connector, DNS/rebinding, proxy, TLS, and downstream routing. Final checks must cover the actual host connected by the transport, certificate hostname verification, and the chosen redirect policy.

### 12.2. Reactive error path and cleanup

~~~java
Mono<StockDto> stock = inventoryClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .headers(h -> h.setBasicAuth(
                username, password, StandardCharsets.UTF_8))
        .retrieve()
        .bodyToMono(StockDto.class)
        .onErrorMap(
                org.springframework.web.reactive.function.client
                        .WebClientResponseException.Unauthorized.class,
                error -> new InventoryAuthenticationException(
                        "Inventory authentication failed", error));
~~~

Do not use `onErrorResume(error -> Mono.just(new StockDto("SKU-42", 0)))` for all 401/403/503 responses. That turns an **authentication error** into “out of stock,” corrupting business logic and masking credential incidents. When a response is decoded via `retrieve()`, `WebClient` manages the body lifecycle; if using `exchangeToMono(...)` or raw `DataBuffer`, your code must still honor release/cancellation contracts to avoid exhausting the connection pool.

### 12.3. Auth filter and Reactor Context

In WebFlux, callbacks can run across multiple threads. Never use mutable singleton fields `currentUsername`/`currentPassword` swapped per user:

~~~java
// ANTI-PATTERN: race condition across concurrent subscriptions.
class UnsafeSharedCredentials {
    String username;
    String password;
}
~~~

Instead, pass credentials scoped strictly to the subscription/request or obtain them from a properly designed reactive security context/secret provider. Reactor Context can carry **operation metadata/context** without relying on `ThreadLocal`, but passwords should not be stored in trace/debug contexts that might be dumped or logged. When switching principals, verify authorization and tenant boundaries before selecting target credentials.

## 13. OkHttp and Apache HttpClient 5: Convenient APIs Still Require TLS

### 13.1. OkHttp Credentials.basic

OkHttp includes a helper for building Basic header values:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import okhttp3.Credentials;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .build();

Request request = new Request.Builder()
        .url("https://inventory.example/api/stocks/SKU-42")
        .header("Authorization", Credentials.basic(
                username, password, StandardCharsets.UTF_8))
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    if (response.code() != 200) {
        throw new IOException(
                "Inventory status=" + response.code());
    }
    String json = response.body().string();
    // Parse JSON into DTO inside try scope; never log Authorization.
}
~~~

This example assumes `username`/`password` come from a secret provider, the 200 body is a moderately sized JSON payload, and the server accepts UTF-8. OkHttp `Credentials.basic(...)` has an overload accepting a charset; depending on the version, the overload without a charset typically uses ISO-8859-1. Use only dependencies compatible with the chosen API.

**Important:** `try (Response ...)` closes the body on both 200 and error HTTP branches. Consuming or closing the body is required to release the connection/HTTP stream; failing to close it can exhaust the pool if the server repeatedly returns 401. Disabling redirects here is a conservative choice for a client holding Basic credentials; transport/proxy policies still require testing.

### 13.2. Apache HttpClient 5 and CredentialsProvider

Apache HC5 supports managing credentials by `AuthScope`/`CredentialsProvider`, handling challenge-based authentication, connection management, TLS, and proxies. In a multi-host system, **do not** use a credentials provider that returns the same password for every origin; configure exact host/port/scope, and separate proxy credentials from origin credentials.

The configuration path should be verified against your `httpclient5`/Feign HC5/Spring request factory version:

~~~text
Application (InventoryGateway)
  -> Spring RestClient / Feign
     -> Apache HttpClient 5
        -> CredentialsProvider (scoped to inventory origin)
        -> TLS/SSLContext + hostname verification
        -> ConnectionPool
        -> HTTPS Inventory API
~~~

If you choose HC5 for pooling and auth caching, test **401 challenges**, **preemptive behavior**, **cross-host redirects**, **proxy 407**, **timeouts/pool saturation**, and **body cleanup**. A correct credential provider does not guarantee TLS is verified if you misconfigure TLS yourself; never plug in an SSL socket factory that skips certificate checks.

### 13.3. Client libraries comparison

| Client | Common way to add Basic | What to verify |
| --- | --- | --- |
| JDK HttpClient | `Authorization` header or `Authenticator` | Redirects, scoped authenticator, TLS, body handlers |
| Spring RestClient | `HttpHeaders.setBasicAuth(...)` | Charset, request factory, per-request vs default header |
| Spring WebClient | `headers(h -> h.setBasicAuth(...))` | Reactor context, filters/redirects, cancellation |
| OkHttp | `Credentials.basic(...)` | Charset, `Authenticator`, `followRedirects`, `Response.close()` |
| Apache HttpClient 5 | `CredentialsProvider`/AuthScope or header | Auth challenge/cache, host/proxy scope, pooling/TLS |
| Spring Cloud OpenFeign | Request interceptor/underlying engine credentials | Client scope, header leaks, Feign retries/error handling |

Do not pick a client solely because it has a `basicAuth(...)` helper; choose based on thread model (blocking/reactive), TLS/proxy, pooling, timeouts, credential provider, observability, and ability to test network faults.

## 14. Server-Side: Spring Security Validates Basic, Not TLS

A Spring server can enable HTTP Basic via `SecurityFilterChain`. This example **illustrates authentication and authorization**, not complete TLS configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class InventorySecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/health").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/stocks/**")
                        .hasAuthority("INVENTORY_READ")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
~~~

Meaning:

- Requests to `/api/stocks/**` must carry an authenticated principal **and** the `INVENTORY_READ` authority.
- Missing credentials or an invalid username/password triggers a `401` challenge per Spring Security configuration.
- Authenticated principals lacking `INVENTORY_READ` cannot view data; the policy normally returns `403`.
- All other routes are rejected under default deny.
- Public `/health` should expose only minimal liveness information, with no secrets or sensitive system details.

**Important limitation:** `httpBasic(...)` configures only the **HTTP authentication filter**; it **does not** make the application serve HTTPS, install certificates, enable mTLS, or ensure proxies/gateways protect headers. HTTPS must be enabled at the server/ingress or approved transport, and the hop from there to the backend must be protected according to deployment policy.

### 14.1. How should the server store passwords?

Never store raw passwords in a users table or plaintext config. For username/password accounts managed by the server itself, store a **slow salted password hash** per organizational standards (e.g., Argon2id, bcrypt, or properly configured PBKDF2), rather than Base64 or unsalted SHA-256 as a substitute for password hashing.

Spring Security supports `PasswordEncoder` and `DelegatingPasswordEncoder`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

@Bean
PasswordEncoder passwordEncoder() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
}
~~~

This is an illustrative bean; loading accounts from a database/secret manager and hash upgrade/rotation strategies must fit the deployment. Slow hashing limits damage if the hash database is leaked, but **does not replace TLS**: on the client side, the raw password is still sent in the Basic header on every HTTP request.

### 14.2. Integrating HTTPS infrastructure along the right boundaries

Two common models exist:

1. **Direct TLS at the Spring server:** configure certificates/keys matching the hostname, TLS policy, and truststore; firewall off unprotected HTTP ports.
2. **TLS terminated at the gateway:** the gateway verifies the client and forwards requests to the backend over a protected hop. The backend trusts `Forwarded`/`X-Forwarded-Proto` only from controlled proxies, never trusting headers injected directly by Internet clients.

Never write a filter saying “`if (X-Forwarded-Proto == https)` allow Basic” if an attacker can spoof that header. Secure channel enforcement must originate from actual TLS termination and trust boundaries.

### 14.3. Clear error contracts for 401/403

| Situation | Typical response | Action |
| --- | --- | --- |
| Missing Basic header | 401 + Basic challenge | Do not reveal whether the account exists |
| Malformed Base64/Basic format | 400 or 401 per policy | Do not log the malformed raw credential |
| Wrong username/password | 401 + challenge | Generic message, rate limit |
| Valid password, missing authority | 403 | Do not retry with same permissions |
| Disabled account | 401/403 per policy | Audit internally without leaking sensitive reasons externally |
| Valid credential, unauthorized tenant | 403 or 404 per privacy policy | Do not expose other tenants' resources |
| TLS handshake/certificate failure | No standard app HTTP response | Fix TLS/cert config; do not convert into 401 |

The server must never return an “expected value” password in error bodies or logs. Use generic statuses to curb account enumeration; internal audits can retain reason codes under access controls.

## 15. HTTP Basic in Browsers: Browser Cache, CSRF, and Logout

HTTP Basic was originally designed around the authentication challenge mechanism of HTTP user agents. In a browser, once a user enters a username/password, the browser may **temporarily cache the credentials** and automatically resend them on subsequent requests within that protection space per browser rules.

This introduces three distinct risks:

### 15.1. No standard logout/session semantics like tokens/cookies

Basic does not issue a server-managed session ID per login. The browser can keep automatically sending cached credentials whenever the resource is revisited. A web page “Logout” button **does not guarantee** that every browser clears cached Basic credentials immediately. The effective way to revoke access at the server is to **disable/rotate the credential**, or use session/token authentication with proper logout/revocation.

### 15.2. CSRF can still apply even when the server uses Basic

When a browser automatically attaches Basic credentials to an origin, a malicious page can trick the browser into sending state-changing requests to that origin. **CORS is not a complete CSRF defense**; it primarily governs whether scripts on another origin can read responses and restricts certain cross-origin requests, rather than blocking all forged requests.

Therefore, if a web app uses Basic authentication and accepts browser `POST`/`PUT`/`PATCH`/`DELETE`:

- Protect with **CSRF tokens/origin validation** per threat model.
- Do not automatically disable Spring Security CSRF simply because the API is “stateless.”
- Determine whether browsers can invoke the API directly with cached Basic credentials.
- Disable CSRF only for endpoints genuinely unreachable by browser cookies/Basic auto-auth under a clear risk assessment—such as machine-to-machine APIs using request-specific headers from dedicated clients.

### 15.3. HSTS and HTTPS on the browser side

`Strict-Transport-Security` instructs **HSTS-capable browsers** to use only HTTPS for a hostname after the policy is accepted (or preloaded when appropriate). HSTS helps reduce HTTP downgrade risk when users type URLs, **does not replace TLS**, does not replace certificate validation, and does not force Java HTTP clients to behave like browsers.

Example response headers:

~~~http
Strict-Transport-Security: max-age=31536000
Cache-Control: no-store
~~~

HSTS policy also involves subdomains/preloading and rollout risks; enable `includeSubDomains` only when all subdomains support HTTPS. Do not push a sample header into production without verifying infrastructure and rollback windows.

### 15.4. Do not mis-scope caching of sensitive authenticated data

Responses for authenticated endpoints can contain user or order data. To prevent shared proxy caches or browsers from storing sensitive content unnecessarily, consider:

~~~http
Cache-Control: private, no-store
~~~

When responses are user/tenant-specific, default to conservative design; if public data caching or 304 conditional responses are needed, analyze RFC 9111 and CDN/proxy policies. **Never** use `Cache-Control: public` or put user-specific responses into a shared cache without appropriate cache keys and authorization.

## 16. TLS, Timeouts, Retries, and Authentication Error Handling

An HTTP client failure does not always happen at the same layer:

~~~text
Client with URI + Basic credentials
   |
   +-- Select proxy/route and resolve DNS
   +-- TCP connect
   +-- TLS handshake: trust/hostname/SNI/CA
   +-- Send HTTPS request with Authorization
   +-- Server authenticates Basic and checks permissions
   +-- Server returns 200/401/403/429/503
   +-- Read body/parse JSON
   |
Business operation completes or fails
~~~

### 16.1. Error classification and actions

| Symptom | HTTP response received from Inventory? | Recommended handling |
| --- | --- | --- |
| DNS resolution failure | No | Check DNS/network/config, timeout and retry policy |
| TCP connect refused/timeout | No | Check route/port/upstream availability |
| Untrusted TLS certificate | No valid HTTP response | Fix truststore/certificate, **never disable verify** |
| Hostname mismatch | No | Fix hostname/SAN/service discovery |
| TLS protocol/cipher mismatch | No | Align TLS versions/policies on both sides |
| HTTP 401 + Basic challenge | **Yes** | Check credential, charset, realm, secret rotation |
| HTTP 403 | **Yes** | Check permissions/tenant, do not blindly retry |
| HTTP 407 + Proxy-Authenticate | Response from proxy | Check separate proxy config/credential |
| HTTP 429/503 | Could be from origin/gateway | Bounded retry per contract, honor `Retry-After` if present |
| HTTP 200 malformed JSON | Yes | Data/decoder error, do not treat as auth |
| Read timeout after server processed POST | Response may have been lost | Mark outcome unknown; use idempotency/reconciliation |

Do not wrap everything in `catch (Exception)` and return “unauthorized”; that hides TLS/network incidents. Conversely, do not retry 401s indefinitely like a network failure: a wrong password will not fix itself after 200 ms.

### 16.2. Secret rotation and bounded retries

An application may hit a window where v1 credentials are revoked while an in-flight request still uses v1:

~~~text
Attempt 1: HTTPS -> Basic v1 -> HTTP 401
Refresh secret provider (bounded, per policy)
Attempt 2: HTTPS -> Basic v2 -> HTTP 200
~~~

This illustrates **controlled refresh and retry**, not a universal rule. You should:

1. Distinguish 401 caused by expired/rotated credentials from 401 caused by invalid permissions or charset mismatch.
2. Refresh only when the secret provider permits it; never call the provider on every error/attempt.
3. Do not retry indefinitely if v2 also fails; alert and fail closed.
4. For side-effecting POSTs, retry only if the server contract guarantees idempotency/operation outcome tracking. A 401 from an origin usually means business logic did not execute, but **do not assume** that holds across all proxies/custom auth flows without a contract.

### 16.3. Retrying on TLS errors is the wrong direction

An expired certificate, hostname mismatch, or misconfigured truststore will not heal with extra attempts. A client **must never automatically fall back from HTTPS to HTTP**, strip `Authorization` to ask the backend for “guest mode,” or enable “trust all” to lower error rates. Fail closed, monitor, and fix the root cause.

## 17. Observability: Measuring Authentication Without Leaking Credentials

HTTP Basic headers can easily be logged accidentally by:

- HTTP wire/debug logging in Apache HC5, OkHttp, Reactor Netty, or proxies.
- Unredacted request/response logging interceptors.
- Error/tracing middleware dumping all headers as attributes.
- Access logs containing `userinfo` if username/password were embedded in the URL.
- Exception messages, heap dumps, or APM snapshots.
- CI test logs printing full `MockHttpServletRequest` details.

### 17.1. A safe log event

~~~json
{
  "event": "inventory_authentication_failed",
  "dependency": "inventory",
  "route": "/api/stocks/{sku}",
  "method": "GET",
  "status": 401,
  "principalAlias": "orders-service",
  "credentialVersion": "v2",
  "traceId": "trace-example-682"
}
~~~

This is illustrative metadata; `principalAlias` and `credentialVersion` should be logged only when doing so does not leak sensitive details under your policy. Never log raw `Authorization`, passwords, `Proxy-Authorization`, sessions/tokens, or PII.

### 17.2. Recommended metrics

| Signal | Safe labels | Purpose |
| --- | --- | --- |
| HTTP 401/403 count per dependency | dependency, route template, status | Detect credential rotation issues or misconfigured authorization |
| TLS handshake failures | dependency, TLS error category | Detect cert/truststore/scheme faults |
| Secret refresh count | credential alias/version class | Detect refresh loops and rotations |
| Proxy 407 | proxy alias, status | Separate proxy auth from origin auth |
| Basic challenge count | dependency, realm alias (bounded cardinality) | Detect server/transport auth flow changes |
| Blocked redirects | dependency, reason category | Detect anomalous URLs or new hosts |
| HTTP latency and retries | dependency, attempt/status group | Distinguish auth errors from transport congestion |
| Unauthorized access attempts | endpoint/authority category | Detect brute force or wrong scope |

Never put unchecked usernames, raw passwords, full URL queries, or Basic tokens into metric labels due to **data exposure and high cardinality**. Metrics and traces help analyze symptoms; they do not replace credential store auditing and transport verification.

## 18. Testing: Proving Basic Is Correct and Credentials Stay on Safe Channels

A test asserting only “server returned 200” does not prove **no credentials leaked**, because the code could have sent the password over plain HTTP or forwarded it to another host before getting 200. Use two layers:

1. **Unit/HTTP mock tests** for Base64 formatting, headers, methods, status mapping, and no-retry policies.
2. **Integration tests over real sockets/TLS** for certificates, hostnames, proxies/redirects, resets, timeouts, and resource lifecycle.

### 18.1. Testing encoding per RFC 7617

JUnit 5 example using the `BasicCredentials.toHeader` helper introduced earlier:

~~~java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class BasicCredentialsTest {
    @Test
    void followsRfc7617AsciiExample() {
        String header = BasicCredentials.toHeader(
                "Aladdin", "open sesame", StandardCharsets.UTF_8);
        assertEquals(
                "Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ==",
                header);
    }

    @Test
    void rejectsColonInUsername() {
        assertThrows(IllegalArgumentException.class, () ->
                BasicCredentials.toHeader(
                        "service:admin", "secret",
                        StandardCharsets.UTF_8));
    }

    @Test
    void allowsColonInPassword() {
        String header = BasicCredentials.toHeader(
                "service", "one:two", StandardCharsets.UTF_8);
        assertEquals(
                "Basic c2VydmljZTpvbmU6dHdv",
                header);
    }
}
~~~

Tests must use **public sample credentials** only—never place production passwords in source or test logs. Add another test verifying Unicode username/password NFC normalization per contract; for ISO-8859-1, test rejecting unrepresentable characters.

### 18.2. Verifying RestClient sends the right header

Use Spring Test `MockRestServiceServer` to assert requests **without opening sockets**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class InventoryRestClientTest {

    @Test
    void usesBasicHeaderForInventoryGet() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        server.expect(requestTo(
                        "https://inventory.example/api/stocks/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        "Authorization",
                        "Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ=="))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":7}",
                        MediaType.APPLICATION_JSON));

        InventoryRestClient gateway =
                new InventoryRestClient(restClient);
        StockDto stock = gateway.getStock(
                "SKU-42", "Aladdin", "open sesame");

        assertEquals(7, stock.available());
        server.verify();
    }
}
~~~

This example uses `StockDto`/`InventoryRestClient` from section 11; compatible Spring Web, Spring Test, Jackson JSON converter, and JUnit 5 dependencies are required. `MockRestServiceServer` verifies **header and DTO logic**, but does not prove TLS handshakes, certificate validation, JDK transport redirects, or connection pool behavior.

### 18.3. Testing 401 and error mapping instead of blind retries

A mock server can return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="inventory", charset="UTF-8"
Cache-Control: no-store
~~~

Client expectations:

1. Classify as an **authentication** error with dependency name Inventory.
2. Do not log `Authorization` or raw username/password.
3. Do not retry indefinitely; if a secret refresh mechanism exists, cap attempts per contract.
4. Do not convert the failure into `StockDto(available=0)`.
5. Close/consume the response body even on error statuses so the connection pool does not drain.

**Note on Spring Security:** Spring Security documentation notes that requests with `X-Requested-With: XMLHttpRequest` may be handled specially in some configurations to suppress the browser Basic login dialog; by default this can omit the `WWW-Authenticate` header and body of a 401 response. When testing a specific implementation, do not assume every framework-generated 401 has identical headers across all request types; check your `AuthenticationEntryPoint` configuration. Standard HTTP authentication contracts still expect a challenge on 401.

### 18.4. Testing real TLS and negative cases

Use an HTTPS mock server with a test certificate and a client truststore **trusting only the authorized test CA**. Whether using MockWebServer, Jetty, or WireMock, choose compatible artifacts/versions; never write tests by disabling hostname verification:

| Case | How to construct | Expected |
| --- | --- | --- |
| Valid TLS, matching hostname | Test CA cert + SAN matching host | HTTP request sent, 200 received |
| Untrusted certificate | HTTPS server with CA outside truststore | TLS handshake fails, **never** falls back to Basic over HTTP |
| Hostname mismatch | Certificate valid only for another host | HTTPS fails per policy |
| Expired/not-yet-valid certificate | Certificate outside validity window | Connection rejected |
| Incompatible TLS protocol | Server supports only banned TLS version | Fail closed, no automatic downgrade |
| HTTPS → HTTP redirect | Server returns `Location: http://...` | Client **never** sends Basic over HTTP |
| HTTPS → unknown host | Server returns `Location: https://unknown.example` | Client blocks it, does not forward credentials |
| HTTPS same-host redirect | Valid redirect per contract | Follow only after verifying scope, hop count/deadline |
| Proxy returns 407 | Mock corporate proxy | Do not mix proxy credentials with origin credentials |
| Repeated 401 responses | Server rejects account | No retry storm/no body leak |
| Network reset mid-body | Server closes socket mid-response | Transport exception, stream/pool slot cleaned up |
| Shared client, two users | Concurrent calls with two accounts | Never use another caller's credentials by mistake |
| UTF-8 Basic username | Server challenges with `charset="UTF-8"` | Encoding/NFC matches contract |
| TLS interception proxy | Controlled trusted proxy test | Clear boundary where credentials may be read |

### 18.5. Asserting the “not sent” event instead of just asserting an exception

When testing a blocked redirect, asserting `assertThrows(SecurityException.class, ...)` alone is insufficient if the code already sent credentials to the second server before throwing. Use **two mock servers**:

~~~text
HTTPS Server A (allowed)    -> 302 Location: https://Server-B/collect
HTTPS Server B (untrusted)  -> records every HTTP request received

Expected:
  - Server A receives the initial request per policy.
  - Client stops before calling B, or B strictly never receives Authorization.
  - No HTTP downgrade/extra retry occurs after the failure.
~~~

When redirects are completely disabled, expect **B to receive zero requests**. With an allowlisted redirect check, requests to B may be allowed when B is on the approved list, but secret/Authorization scope must still be verified against the destination origin.

## 19. Hands-on Exercise: InventoryGateway Using Basic Safely Over TLS

**Requirement:** build a Java client calling `GET /api/stocks/{sku}` on Inventory; on the Inventory side, enable Spring Security Basic and check the `INVENTORY_READ` authority. The system runs over HTTPS with a trusted test CA certificate; do not expose an HTTP port for endpoints accepting Basic.

### 19.1. Components to build

~~~mermaid
flowchart LR
    A["Orders test application"]
    B["Credential provider + rotation"]
    C["InventoryGateway (JDK or Spring)"]
    D["HTTPS endpoint / certificate validation"]
    E["Spring Security Basic auth"]
    F["Inventory controller"]
    A --> C
    B --> C
    C -->|"HTTPS + scoped Authorization"| D
    D --> E
    E -->|"Principal + INVENTORY_READ"| F
~~~

Specific tasks:

1. **Server:** create a Spring Security `SecurityFilterChain` allowing stock GETs only with `INVENTORY_READ`. Never hardcode production passwords; use controlled test accounts/hashed passwords from test config.
2. **TLS:** server or gateway has a test CA certificate with SAN matching the hostname. Client trusts only the test CA, no trust-all.
3. **Client:** use JDK HttpClient, Spring RestClient, or WebClient with a fixed HTTPS base URL, per-request Basic or clearly scoped provider.
4. **Charset:** test with ASCII credentials; if the server uses Unicode, advertise `charset="UTF-8"` and verify NFC/UTF-8.
5. **Credential lifecycle:** rotate account v1 → v2, verify the client refreshes properly, caps attempts, and does not log secrets.
6. **Redirect:** server returns `Location` to an unknown host or HTTP; verify no credentials are sent outside the allowlist.
7. **Authorization:** try an account missing `INVENTORY_READ`, confirm 403 or contract behavior.
8. **Error classification:** distinguish 401, 403, 407, TLS handshake failure, connect timeout, 503, and malformed JSON.
9. **Observability:** log structured events containing dependency/route/outcome/trace without Authorization/PII.
10. **Resource cleanup:** repeat 100 401/403 responses and verify the pool/HTTP client stays healthy with no unclosed responses/bodies.

### 19.2. Operational requirements

| Component | Example policy | Must verify |
| --- | --- | --- |
| Base URL | `https://inventory.example` | Scheme, host, and port allowlisted |
| Transport | JDK HttpClient or HC5 | Redirects, TLS, proxy, and body cleanup work properly |
| Connect timeout | 1 second | Does not block indefinitely before TCP |
| Response timeout | 2 seconds | Distinguish 401 errors from timeouts |
| Total deadline | 3 seconds for one logical GET | Includes bounded retry/refresh policy |
| Secret | Secret provider only | Absent from repos/logs/URLs |
| TLS trust | Valid test CA/SAN | Invalid cert/hostname must fail closed |
| Rotation | v1 → v2 | Client uses v2 after policy-driven refresh |
| Redirect | Disabled by default | Never sends Basic to disallowed URLs |
| Logging | Route template, status, and credential alias | Redacts raw headers and sensitive payloads |

The 1/2/3-second values **are examples only**. A single test result cannot validate production TLS/timeouts if environments or proxies differ. Choose policies based on SLA, network topology, security requirements, and upstream capabilities.

### 19.3. Experimental results matrix

| Scenario | Valid TLS? | HTTP status / error | Basic sent to right host? | Any credential leak? | Conclusion |
| --- | --- | --- | --- | --- | --- |
| Valid username/password, authorized | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Missing Authorization | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Wrong password | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Authenticated but missing permission | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Expired certificate | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Hostname/SAN mismatch | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| HTTPS → HTTP redirect | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| HTTPS → unknown host redirect | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Proxy requires 407 | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| 100 consecutive 401s | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |
| Rotate secret between two calls | *(verify)* | *(measure)* | *(verify)* | *(verify)* | *(fill)* |

### 19.4. Acceptance criteria

An exercise passes when:

- Basic username/password are encoded per RFC 7617 and the charset contract, without mistaking Base64 for security.
- The HTTP client rejects plain HTTP, invalid certificates/hostnames, and anomalous redirects **before sending credentials to any unauthorized target**.
- The server permits the resource only with the right authority and properly distinguishes 401/403.
- Proxy authentication 407 is separated from Origin Basic 401.
- Secrets never appear in code/URLs/logs/metrics; rotation is verified.
- 401 errors do not cause retry storms; TLS errors never fall back to HTTP.
- Tests run over real TLS sockets, not only method mocks or Base64 encoding unit tests.
- Body/connection closure after 401/403 is managed, avoiding pool exhaustion during consecutive errors.

## 20. Common Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Sending `Authorization: Basic ...` over plain HTTP | Exposes username/password to network observers | Require HTTPS before attaching credentials |
| Redirecting HTTP → HTTPS after first request already carried Basic | Header may already be exposed on the initial HTTP hop | Client calls HTTPS from the start; never “try HTTP first” |
| Assuming Base64 safely encrypts passwords | Passwords can be decoded instantaneously | TLS, secret store, redaction, and rotation |
| Disabling TLS certificate validation | Risk of sending passwords to rogue/MITM servers | Configure proper CA/truststore and hostname verification |
| Using `NoopHostnameVerifier` to pass tests | Accepts certificates belonging to other hosts | Fix DNS/certificate SAN/hostname |
| Automatically following redirects to other hosts | Risk of forwarding Basic or sensitive metadata | Disable or validate scheme/host/port on every hop |
| Using `url.startsWith("https://inventory.example")` | `inventory.example.evil.example` still matches the prefix | Parse URI, compare exact origin |
| Using `https://user:pass@host/path` URLs | Secrets enter logs, history, error reports | Keep secrets out of URLs; use scoped headers/providers |
| Sending Inventory credentials to Pricing | Crosses trust boundaries, leaks privileges | Separate credentials/clients per dependency |
| Sharing one long-lived Basic token across all microservices | One leak compromises every system | Least privilege, rotation, separate accounts/scopes |
| Putting passwords in `application.yml` committed to Git | Secrets shared/baked into artifacts | Secret manager/secure mount with restricted access |
| Enabling unredacted full wire logging | Exposes Basic headers and payloads | Mask `Authorization`, `Proxy-Authorization`, cookies |
| Caching pre-encoded Basic header forever | Misses rotated credentials, hard to revoke | Secret provider/policy-driven credential refresh |
| Confusing 401 with 403 | Retrying passwords when lacking permissions | Separate authentication and authorization |
| Confusing proxy 407 with origin 401 | Sending passwords to proxy or wrong server | Use the right header/credential domain |
| Retrying 401 indefinitely | Account lockouts, extra load, never fixes invalid creds | Bounded secret refresh, fail-closed |
| Retrying TLS errors by falling back to HTTP | Strips transport protection | Stop and fix trust/certificates |
| Assuming Unicode credentials always use UTF-8 | Interoperability errors with legacy servers | Agree on charset and NFC per RFC |
| Using `String.split(":")` to parse decoded Basic | Passwords containing `:` are truncated | Split on the first `:` only |
| Trusting client-supplied `X-Forwarded-Proto` | Spoofs HTTPS on an HTTP backend | Trust only authenticated/controlled proxies |
| Disabling CSRF because browser-accessible Basic API is “stateless” | Browser may auto-send Basic on forged requests | Assess CSRF and browser auth behavior |
| Assuming Basic authorizes all URLs | Accounts can access out-of-scope resources | Per-endpoint, tenant, and resource RBAC/ABAC |
| Putting `Authorization` in metric labels | Secret exposure, high cardinality | Record only dependency, route template, status group |
| Leaving raw 401/403 responses unclosed | Connection pool exhausts as errors spike | Close body/response per HTTP client contract |
| Using a root/admin account for Inventory GETs | Huge blast radius on credential leak | Account with `INVENTORY_READ` only |
| Skipping internal mTLS/TLS because “gateway already uses HTTPS” | Basic headers exposed on backend network | Protect and authenticate every hop carrying secrets |

### 20.1. Pre-deployment review checklist

- [ ] Is there a clear trust-boundary model from client and proxy/ingress to origin backend?
- [ ] Is every hop handling passwords/Basic headers protected by TLS or an explicitly assessed boundary?
- [ ] Does the client verify certificate chain/SAN/hostname and disallow trust-all?
- [ ] Are URLs built only from trusted base hosts with no userinfo, and scheme always HTTPS?
- [ ] Are redirects disabled or revalidated per hop, never forwarding credentials to unknown hosts?
- [ ] Is proxy authentication separated from origin authentication?
- [ ] Are charset/normalization declared and tested with real credentials per contract?
- [ ] Are secrets provisioned via a secret provider with least privilege, rotation, and revocation?
- [ ] Is authorization enforced server-side per principal/tenant/resource?
- [ ] Does browser-based Basic auth have a CSRF and logout threat model?
- [ ] Do logs, metrics, traces, errors, and caches omit raw credentials/PII?
- [ ] Are TLS errors, 401/403/407, and network timeouts classified separately with no blind retries?
- [ ] Are 401/403/5xx response bodies closed/released without connection leaks?
- [ ] Do negative integration tests verify no credentials are sent to unknown hosts or over HTTP?

## 21. Self-Check Questions

1. In what sequence does RFC 7617 Basic Authentication encode username/password?
2. Why does Base64 not protect a password from someone reading HTTP headers?
3. What does the first colon in decoded Basic mean? Can a username contain `:`?
4. Is a password containing `:` valid, and how should the server parse it?
5. Which characters are forbidden in username/password per RFC 7617?
6. How does `Authorization: Basic` differ from `Authorization: Bearer` in the nature of the credential?
7. At which step—authentication or authorization—does `401` differ from `403`?
8. Why does a typical HTTP 401 include `WWW-Authenticate`? What is `realm` used for?
9. How do `407` and `Proxy-Authenticate` differ from `401` and `WWW-Authenticate`?
10. When a client receives a `charset="UTF-8"` challenge, how should NFC normalization and byte encoding proceed?
11. Does RFC 7617 mandate UTF-8 as the default charset when no challenge parameter is given?
12. Which charset does Spring's `HttpHeaders.setBasicAuth(username, password)` overload use by default?
13. What failure can occur if client and server disagree on charset even when passwords look identical?
14. What three security properties does HTTPS/TLS provide that Basic itself lacks?
15. Why is `https://` still insufficient if the app disables certificate or hostname verification?
16. Does TLS termination at a gateway automatically protect the gateway → backend hop? When is mTLS needed?
17. Why is an HTTP redirect from HTTPS to HTTP dangerous with preemptive Basic?
18. Why is `String.startsWith` host checking insufficient against redirects/SSRF?
19. What components make up an origin? Does changing the port change the origin?
20. Who receives `Proxy-Authorization`? Should the Inventory password be reused there?
21. What risk does JDK HttpClient `Redirect.NEVER` mitigate, and what does it not replace?
22. How do you configure Spring RestClient/WebClient so Basic credentials cannot leak between two users?
23. Why might username/password need refreshing even when the HTTP client is a singleton?
24. Does Basic provide built-in browser session logout/revocation by default?
25. Why might a web app using Basic and POST still need CSRF protection?
26. Does CORS automatically prevent all CSRF-inducing requests?
27. Why must TLS verification not be disabled when a mock HTTPS server uses an untrusted certificate?
28. Is a TLS hostname mismatch an HTTP 401 from Inventory?
29. If the app receives repeated 401s, why must it neither retry indefinitely nor log the Basic header for debugging?
30. What risk does `Cache-Control: no-store` reduce for authenticated responses?
31. How do you test that a redirect does not send Basic credentials to host B instead of merely asserting an exception?
32. Why are `MockRestServiceServer` unit tests insufficient to prove certificate verification is correct?
33. Does storing password hashes on the server eliminate the need for TLS when clients send Basic?
34. What are the risks of using a root service account with Basic across all microservices?
35. When should OAuth2 access tokens or mTLS be considered instead of Basic?
36. If a Basic-authenticated POST hits a read timeout after commit, why does Basic not replace an idempotency key?

## 22. References

- [RFC 7617 — The 'Basic' HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617): username/password format, Base64, `realm`, `charset="UTF-8"`, and security considerations.
- [RFC 9110 — HTTP Semantics, Authentication](https://www.rfc-editor.org/rfc/rfc9110): `401`, `403`, `407`, `WWW-Authenticate`, `Authorization`, and HTTP semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching rules, Authorization, and Cache-Control.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): modern TLS protocol and transport protection.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS for supporting user agents.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS versions, certificates, HTTPS, mTLS, and trust boundaries.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication design, error handling, rate limiting, and credentials.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle secret management, rotation, and access control.
- [Spring Framework — HttpHeaders Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpHeaders.html): `setBasicAuth`, default charset, `encodeBasicAuth`, and `setBearerAuth`.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, HTTP transport, and status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): request headers, reactive pipeline, and response handling.
- [Spring Security — HTTP Basic Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/basic.html): `BasicAuthenticationFilter`, `SecurityFilterChain`, and `WWW-Authenticate`.
- [Spring Security — Cross-Site Request Forgery (CSRF)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): browser auth behavior and CSRF protection.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTPS transport, `Authenticator`, redirects, and TLS configuration.
- [JDK 21 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL`, and `ALWAYS`.
- [OkHttp — Credentials API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-credentials/): helper to construct Basic credentials by charset.

**Conclusion:** Basic Authentication is a simple HTTP mechanism for sending **reusable username/password** credentials that are Base64-encoded—not **secured by Base64**. To use it safely, an HTTP client must send credentials over **HTTPS with verified certificates/hostnames**, restrict origins and redirects, separate proxy auth, agree on charsets, protect secrets across rotation lifecycles, and never log the header. The server must perform authentication **and authorization** separately, account for browser/CSRF risks when applicable, and properly distinguish 401/403/407 errors from TLS failures. An HTTP client is trustworthy only when these safeguards are verified through **negative integration tests**, not just a single successful 200 request.