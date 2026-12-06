# HTTP and HTTPS: How to Choose the Protocol and Access Port

When you see **http://example.com** or **https://example.com**, you are looking at two URLs with **different schemes**. Just one letter **s** changes how the client establishes a connection, the data protection mechanism, and the default port. For web applications and APIs, choosing the wrong scheme or port can lead to connection errors, TLS failures, calling the wrong service, or exposing data transmitted over the network.

This lesson belongs to the **Addresses and URLs** chapter of the HTTP request-response fundamentals module. The goal is not merely to memorize that **HTTP typically uses port 80 and HTTPS typically uses port 443**, but to understand the entire path from URL to connection and request: how the client determines the destination, what role TLS plays, how HTTP/1.1–HTTP/3 use connections, and how to diagnose errors with concrete information.

After this lesson, you will be able to:

- Distinguish **HTTP** from **HTTPS** at the URL, connection, security, and protocol semantics levels.
- Determine the **effective port** when a URL does or does not specify a port explicitly.
- Describe the steps of DNS, connection, TLS, HTTP version selection, sending a request, and receiving a response.
- Explain the relationship between **scheme, host, port** and **origin**, redirects, cookies, and mixed content.
- Distinguish network/TLS errors from HTTP status code errors.
- Use **curl** and **Java HttpClient** to inspect URLs, schemes, ports, and connection behavior.

## 1. Starting point: scheme in the URL

The following two URLs share the same domain name and path:

~~~text
http://api.example.com/v1/orders/42
https://api.example.com/v1/orders/42
~~~

However, they are **not the same URL or the same origin**, because their schemes differ.

In HTTP(S) URL structure:

~~~text
scheme://host[:port]/path?query#fragment
  |       |      |    |
  |       |      |    +-- Request target on the HTTP server
  |       |      +------- Explicitly specified port (if any)
  |       +-------------- Host to contact
  +---------------------- Access mechanism: http or https
~~~

The **scheme** precedes the colon and indicates which access mechanism the application should use. For common URLs:

| URL scheme | Typical meaning | Default port | Transport protection |
|---|---|---|---|
| **http** | Send HTTP messages over a suitable connection, typically TCP | **80** | Not encrypted, authenticated, or integrity-protected by HTTP itself |
| **https** | Access HTTP over a secure connection using TLS | **443** | TLS protects data and authenticates the server when properly configured and verified |

With HTTP/3, HTTPS can be transported over **QUIC using UDP**, rather than the HTTP/1.1 or HTTP/2 over TCP model. This does not change the URL from **https:** to another scheme.

**Distinction:** HTTP is the set of rules for requests, responses, methods, statuses, headers, and bodies; HTTPS is using HTTP with a secure transport layer. “HTTPS” does not have a completely different set of methods or status codes from HTTP.

### When does a client choose HTTP vs. HTTPS?

The client relies first on the **scheme in the provided URL**:

- **http://**: the client chooses the HTTP mechanism without requiring TLS.
- **https://**: the client must use the security mechanism appropriate for HTTPS; if establishing security fails, it must not silently treat a plain connection as “HTTPS succeeded.”
- If the URL is changed via a **redirect**, user re-entry, browser security policies such as **HSTS**, or client configuration logic, the client may switch to a URL with a different scheme.

For websites and APIs on the Internet, the sensible default choice is **HTTPS**. HTTP may still appear in local testing environments, legacy systems, or controlled setups, but its security limitations must be clearly understood.

> Do not infer the scheme from the domain suffix, path, or response body. **example.com/api** by itself does not specify HTTP or HTTPS; the application needs a full URL or an environment-defined base URL/scheme.

## 2. What is a port, and why are 80/443 only defaults?

A **port** is a number identifying a service endpoint on a host. A single machine can run multiple services simultaneously if they listen on appropriate combinations of address, transport protocol, and port.

Examples:

~~~text
http://localhost:8080/health
https://api.example.com:8443/v1/books
https://api.example.com/v1/books
~~~

- The first URL selects **HTTP**, host **localhost**, port **8080**.
- The second URL selects **HTTPS**, host **api.example.com**, port **8443**.
- The third URL specifies no port, so it uses **443** per the HTTPS scheme.

Network ports are represented by numbers in the range **0–65535**; some ports have special meanings or are restricted by the operating system. With a real HTTP client, do not confuse “being able to write a port number in a URL” with “a server definitely listening on that port.”

### Effective port: the port actually selected from the URL

If the URL has a port, use the **explicit port**. If not, use the **scheme's default port**.

| URL | Scheme | Explicit port | Effective port |
|---|---|---|---|
| http://example.com/ | http | No | **80** |
| http://example.com:80/ | http | 80 | **80** |
| http://example.com:8080/ | http | 8080 | **8080** |
| https://example.com/ | https | No | **443** |
| https://example.com:443/ | https | 443 | **443** |
| https://example.com:8443/ | https | 8443 | **8443** |
| http://example.com:443/ | http | 443 | **443**, yet the scheme is still HTTP |
| https://example.com:80/ | https | 80 | **80**, yet the scheme is still HTTPS |

The last two rows are crucial: **the port number does not decide on its own whether TLS is used**. A client using **http://example.com:443/** still intends to access via the HTTP scheme; if the service on port 443 only accepts TLS, the connection or message exchange may fail. Likewise, **https://example.com:80/** attempts to use HTTPS on port 80, even though that port usually serves plain HTTP.

Rule of thumb:

~~~text
URL has :port?  Yes -> use that port number
                No  -> http uses 80, https uses 443

Scheme selects the communication mechanism; port selects the access endpoint.
~~~

### External and internal ports can differ

Deployment example:

~~~text
Client -- HTTPS :443 --> Reverse proxy -- HTTP :8080 --> Backend
~~~

The client accesses **https://api.example.com** on public port **443**, while the backend listens only on **8080** on the internal network. The proxy can terminate TLS and forward HTTP, or continue using TLS to the backend depending on configuration.

Therefore, do not infer the port a client should call from the port an application uses inside a container, JVM, or cluster. External clients must use the **public address exposed** by the reverse proxy, load balancer, or API gateway.

## 3. Through which steps does an HTTPS URL become an HTTP request?

Suppose an application calls:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi
~~~

Typical flow:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS
    participant S as API server
    C->>C: Parse https, host, port 8443, path, query
    C->>D: Look up address for api.example.com when needed
    D-->>C: Usable IP address
    C->>S: Open connection to port 8443
    C->>S: Establish TLS, authenticate server
    C->>S: Send HTTP request inside secure connection
    S-->>C: Return HTTP status, headers, body
~~~

The diagram depicts the common direct flow of HTTP/1.1 or HTTP/2 over TLS. With HTTP/3, connection and security are integrated into QUIC; in systems with proxies, resolvers, or reused connections, some steps may differ.

### Step 1 — Parse the URL

From the example URL, the client identifies:

| Component | Value |
|---|---|
| Scheme | https |
| Host | api.example.com |
| Port | 8443 |
| Path | /v1/books/42 |
| Query | lang=vi |
| Fragment | None |

**Path and query** form the target portion of the HTTP request. Host/authority identifies the service name. Scheme and port help choose how to connect.

### Step 2 — Determine the connection endpoint

Typically, the domain name is resolved to find a suitable IP address. The client then opens a connection to the target port, except in cases such as using a proxy or reusing an existing connection.

**DNS does not tell whether a URL is HTTP or HTTPS**, and IP address records do not replace scheme/port in the URL. One domain name may resolve to multiple IP addresses, or an IP may serve multiple domain names.

### Step 3 — Establish security when using HTTPS

In HTTP/1.1 and HTTP/2 over TLS, the client performs a **TLS handshake** before exchanging application HTTP traffic. The handshake helps:

1. Negotiate security parameters and encryption keys.
2. Verify endpoint identity against the certificate trust chain and requested hostname.
3. Establish a channel with confidentiality and tamper-detecting integrity over the wire.

When supported, **SNI** allows the client to send the desired server name during the TLS handshake so the server can select the appropriate configuration/certificate. **ALPN** can be used to negotiate the application protocol such as **http/1.1** or **h2**. These mechanisms do not replace certificate and hostname verification.

If the client does not trust the certificate, the hostname does not match the certificate, the TLS handshake is rejected, or security protocols are incompatible, the call typically **fails before any valid HTTP response exists**. Do not turn a TLS error into “200” or “404”: those are HTTP statuses that only exist after a valid HTTP request is processed.

### Step 4 — Send the HTTP request

An HTTP/1.1 representation might look like:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

The server processes the method, request target, and headers, and may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 24

{"id":42,"title":"HTTP"}
~~~

This is an illustrative example; actual content and headers depend on the application. **A URL alone does not determine status code, content type, or response body**.

## 4. What do HTTP and HTTPS protect?

Plain HTTP does not provide connection-level encryption and server authentication. Any party able to observe or intercept the network path can read or modify HTTP content not protected by another layer.

HTTPS uses TLS to protect HTTP exchanges between the endpoints of the secure connection. When configured properly, TLS provides:

- **Confidentiality:** eavesdroppers on the wire cannot read plaintext HTTP application data.
- **Integrity:** transmitted data cannot be modified without detection by TLS's protection mechanisms.
- **Server authentication:** the client can check the certificate and its association with the requested hostname.

However, HTTPS **does not automatically guarantee** that the server has correct data, that the API is bug-free, that the account is authorized, or that the backend behind a proxy is always encrypted. TLS normally protects **each connection hop**; at the TLS termination point, the server or proxy needs access to the content to process it.

Certain information such as destination IP address and connection characteristics may remain visible at lower layers. Do not say “HTTPS hides all metadata” or “HTTPS makes the client anonymous.”

### Why should credentials not be sent over plain HTTP?

Example:

~~~http
POST /login HTTP/1.1
Host: example.com
Content-Type: application/json

{"username":"alice","password":"secret"}
~~~

If sent directly over plain HTTP on an untrusted network, the body and many header details can be observed or altered. HTTPS must be used together with certificate verification, proper session/cookie management, and sound authentication/authorization mechanisms.

**Do not disable TLS verification to “fix” certificate errors in production.** Doing so defeats the essential purpose of server authentication and opens the door to man-in-the-middle attacks.

## 5. HTTPS does not mean a single HTTP version

URL scheme and HTTP version are **two related but distinct decisions**.

| Version | Common transport | Can use HTTPS? | Notes |
|---|---|---|---|
| **HTTP/1.1** | TCP; TLS if HTTPS | Yes | Text-based request line and headers in common representations |
| **HTTP/2** | TCP; usually over TLS on the web | Yes | Binary frames, multiplexing, pseudo-headers |
| **HTTP/3** | QUIC over UDP, with integrated TLS 1.3 | Yes | Does not use TCP connections for HTTP/3 |

For HTTPS using HTTP/1.1/2, **ALPN** in TLS can help select a version supported by both sides. HTTP/3 has its own discovery, advertisement, and negotiation mechanisms over QUIC; a server may advertise HTTP/3 support, for example via **Alt-Svc** or DNS HTTPS records in appropriate deployments.

The same URL:

~~~text
https://api.example.com/v1/books
~~~

can be accessed using HTTP/1.1, HTTP/2, or HTTP/3 depending on the client, server, network, and negotiation mechanisms. The URL still uses **https://**.

### Port 443 with TCP and UDP

HTTPS normally uses **443** as the effective port, though the transport protocol can differ:

~~~text
HTTPS + HTTP/1.1 or HTTP/2 -> typically TCP 443 + TLS
HTTPS + HTTP/3             -> QUIC over UDP 443 + integrated TLS 1.3
~~~

A firewall might allow TCP 443 while blocking UDP 443. In that case, HTTP/3 may not work even though HTTP/2 or HTTP/1.1 over HTTPS still works, depending on client fallback capabilities. Sharing the same port number **does not mean** using the same transport protocol.

Unencrypted HTTP/2 over TCP (often called **h2c**) exists in specific contexts, but you should not infer that every **http://** URL automatically uses HTTP/2. For browsers and public services, HTTPS is the standard choice.

## 6. Scheme + host + port determine the origin

In the web security model, an **origin** is defined by the tuple:

~~~text
(scheme, host, effective port)
~~~

Examples:

| URL | Origin as a tuple | Compared to https://example.com |
|---|---|---|
| https://example.com/a | (https, example.com, 443) | **Same origin** |
| https://example.com:443/b | (https, example.com, 443) | **Same origin** |
| https://example.com:8443/a | (https, example.com, 8443) | **Different origin** |
| http://example.com/a | (http, example.com, 80) | **Different origin** |
| https://api.example.com/a | (https, api.example.com, 443) | **Different origin** |

Two different paths **do not create different origins**; changing scheme, host, or effective port alone can create a new origin.

Origin matters when evaluating browser mechanisms like **same-origin policy** and **CORS**. However, **cookies do not strictly follow origin-based scoping for all attributes**: domain rules, path rules, and attributes **Secure**, **SameSite**, and **HttpOnly** have their own roles. Therefore, do not assume “different port means cookies are definitely isolated” the way CORS isolates origins.

### Secure cookies and mixed content

- A cookie with the **Secure** attribute is designed to be sent over a secure connection, primarily HTTPS; special cases involving localhost depend on the user agent.
- An HTTPS page loading subresources over HTTP is usually a **mixed content** situation. Browsers may block or automatically upgrade certain content types according to current security policies.
- Switching an API from HTTP to HTTPS can change its origin and affect CORS, redirects, cookies, frontend configuration, or callback URLs.

**Example:** A frontend running at **https://app.example.com** calling **https://api.example.com** is still a **cross-origin** call because the hosts differ, even though both use HTTPS on port 443.

## 7. Moving from HTTP to HTTPS: redirects, HSTS, and limits

Many websites want clients to use HTTPS even when a user types an HTTP address.

### Redirecting via an HTTP response

A server on the HTTP port can respond:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/docs
Content-Length: 0
~~~

A redirect-capable client can read **Location** and make a new request to the HTTPS URL. **307 Temporary Redirect** and **308 Permanent Redirect** preserve the method during redirect; with **301/302**, historical behavior and semantics for certain methods differ, so pay attention to the API contract.

A redirect is an **HTTP response**, meaning the client already had to communicate with the initial HTTP endpoint to receive the redirect instruction. If an attacker can intercept that first HTTP visit, a redirect alone does not guarantee protection against all downgrade attacks.

### HSTS: upgrade policy on the user agent side

For supporting user agents, **HTTP Strict Transport Security (HSTS)** lets a site declare that HTTPS is required for a specified duration.

Example header when returned over valid HTTPS:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

- **max-age** specifies the policy validity duration in seconds.
- **includeSubDomains** extends the rule to matching subdomains.
- For domains with a known HSTS state or preloaded status, browsers can automatically upgrade requests before accessing over HTTP.

**Not every HTTP client automatically exhibits browser-like HSTS behavior.** When using Java libraries, curl, scripts, or service-to-service calls, check the specific policy mechanism. An HSTS header received over plain HTTP is generally not trusted to establish an HSTS policy.

### Avoid redirecting back to HTTP

An API returning a redirect from HTTPS back to HTTP can strip data protection on the subsequent request. For requests carrying tokens, cookies, or sensitive data, the application needs a clear redirect policy; do not automatically treat every Location as safe.

## 8. Host header and request target are not the same as the full URL

For the URL:

~~~text
https://api.example.com:8443/orders/42?view=full#history
~~~

In the common case where an HTTP/1.1 client connects directly to the origin server, the request content may be:

~~~http
GET /orders/42?view=full HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

There are three points to distinguish:

1. **Scheme** selects the connection mechanism; in an origin-form request target, **https://** is not written at the start of the request line.
2. The **Host** header contains the appropriate authority, in this example with port **8443**.
3. The **#history** **fragment** is not placed in the HTTP request target.

Some cases such as requests through a forward proxy use **absolute-form** in HTTP/1.1, where an absolute URL can appear in the request target. Therefore, claiming “an HTTP/1.1 request line never contains a scheme” is false.

With HTTP/2, the equivalent representation typically uses pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /orders/42?view=full
accept: application/json
~~~

HTTP/3 uses pseudo-headers with similar semantics. **:scheme** is a field describing the target URI; it does not mean HTTP/2/3 necessarily builds requests via a raw text URL.

## 9. How to inspect HTTP/HTTPS and ports with curl

The following commands illustrate usage; actual output depends on DNS, server, proxy, and environment:

~~~bash
curl -v http://example.com/
curl -v https://example.com/
curl -v https://example.com:8443/health
~~~

The **-v** flag displays diagnostic information about the connection, request, response, and where applicable, TLS details. Do not copy output containing cookies, tokens, or sensitive data into public places.

To view response headers without downloading a body for a HEAD request:

~~~bash
curl -I https://example.com/
~~~

Note that **-I** sends HEAD, which is not completely identical to GET in every application. If you need to see headers for GET, use a header-display option together with the corresponding GET request.

To observe redirects:

~~~bash
curl -I http://example.com/
curl -L -v http://example.com/
~~~

**-L** allows curl to follow redirects according to the tool's own policy. A server may return **301**, **302**, **307**, **308**, or not redirect; you cannot guess from the URL alone. When testing APIs with secrets, be careful with destination URLs and credential-forwarding policies.

### Read symptoms instead of guessing ports

Suppose:

~~~text
http://localhost:8080/health   -> 200 OK
https://localhost:8080/health  -> TLS handshake failure
~~~

Most likely the server on port **8080** only listens for plain HTTP, not HTTPS. Changing the scheme causes the client to send a TLS handshake to a service that does not support TLS. The right fix is to use the HTTP URL in an allowed environment or configure TLS on an appropriate port—not disabling certificate verification to force a connection.

## 10. Parsing and calling URLs in Java

Java provides **java.net.URI** to extract URL components and **java.net.http.HttpClient** to send requests. Neither API assumes every URL is reachable by default; you still need to validate scheme, host, port, and handle errors.

### 10.1. Reading scheme, host, and effective port without a network connection

~~~java
import java.net.URI;
import java.util.Locale;

public class EffectivePortDemo {
    static int effectivePort(URI uri) {
        String scheme = uri.getScheme();
        if (scheme == null || uri.getHost() == null) {
            throw new IllegalArgumentException("Can phai la URL HTTP(S) co host");
        }

        String normalized = scheme.toLowerCase(Locale.ROOT);
        if (!normalized.equals("http") && !normalized.equals("https")) {
            throw new IllegalArgumentException("Chi ho tro HTTP va HTTPS");
        }

        int explicitPort = uri.getPort();
        if (explicitPort != -1) {
            return explicitPort;
        }
        return normalized.equals("https") ? 443 : 80;
    }

    public static void main(String[] args) {
        URI a = URI.create("https://api.example.com/v1/books");
        URI b = URI.create("http://localhost:8080/health");
        URI c = URI.create("https://api.example.com:8443/v1/books");

        System.out.println(effectivePort(a)); // 443
        System.out.println(effectivePort(b)); // 8080
        System.out.println(effectivePort(c)); // 8443
    }
}
~~~

Key detail: **URI.getPort()** returns **-1** when no port is explicitly present. This value **does not mean** the client connects to port -1; the program must inspect the scheme to determine the effective port, or leave that to the HTTP client.

For user-supplied URLs, also validate allowlist rules for host, port, destination IP, and redirects according to application requirements. The example above only illustrates how to derive the **effective port** from a basic HTTP(S) URI, not a complete URL validator for all security scenarios.

### 10.2. Creating an HTTP client and sending an HTTPS request

Java 11+ example:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsRequestDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.com/v1/books/42"))
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        System.out.println(response.version());
        System.out.println(response.body());
    }
}
~~~

Points to understand:

- **https://** requires HTTPS; the default port will be **443** because the URL has no **:port**.
- **followRedirects(NEVER)** lets you inspect the initial redirect response and decide explicitly whether to call the URL in **Location**.
- **response.version()** reflects the HTTP version used in the exchange per the client API; do not infer the version solely from the HTTPS scheme.
- **connectTimeout** and **timeout** govern different wait phases; DNS/TLS and network issues can still throw errors before any status code exists.
- The domain **api.example.com** is an illustrative name; the example only succeeds when an actual matching endpoint exists.

Do not add a “skip TLS certificate check” mechanism to make a misconfigured endpoint appear to work.

## 11. Common errors by layer

| Symptom | Layer to check first | What to verify |
|---|---|---|
| Cannot resolve domain name | DNS / hostname | Wrong host, DNS configuration, network environment |
| Connection refused or timeout | Connection / port | Is the server listening on that port, firewall, routing |
| TLS handshake failed | TLS / scheme / port | Are you using HTTPS against a port that only supports HTTP; TLS configuration |
| Certificate mismatch | TLS / host | Does the certificate cover the requested hostname |
| HTTPS works but HTTP/3 cannot be used | QUIC / UDP | Client-server support, HTTP/3 advertisement, blocked UDP |
| **301/308** | HTTP response / redirect | **Location** value, HTTP-to-HTTPS redirect policy |
| **404** | HTTP application | Path, query, router, resource, permissions/application logic |
| **401/403** | HTTP application / auth | Authorization header, session, access permissions |
| CORS error in browser | Web security / origin | Scheme, host, effective port, CORS response headers |
| Mixed content warning | Web security / scheme | HTTPS page referencing an HTTP resource |

Distinguish two situations:

~~~text
1) Cannot establish TLS connection
   -> Typically no HTTP status code from the origin.

2) HTTPS connection succeeds, then receives HTTP/1.1 404
   -> TLS already worked; the error belongs to request processing or the application.
~~~

### Recommended diagnostic workflow

1. Record the **full URL** used: scheme, host, explicit port, path, query. Strip secrets before sharing.
2. Determine the **effective port** from the scheme and port in the URL.
3. Verify host/DNS and reachability to the endpoint on the right port.
4. If using HTTPS, check for **TLS handshake** and certificate errors before jumping to conclusions about the HTTP application.
5. Once an HTTP status is received, analyze the status, redirects, request method, headers, body, and server logs.
6. If the client is a browser, also inspect origin, CORS, HSTS, mixed content, and cookies; if it is Java/curl, check how that specific tool handles redirects and TLS.

Do not blame every URL issue on **404** or “wrong API endpoint.” A wrong scheme or port alone can prevent the request from ever reaching an HTTP handler.

## 12. Practice exercises with answers

### Exercise 1 — Determine the access port

Fill in the effective port for each URL:

~~~text
A. http://example.com/products
B. https://example.com/products
C. https://example.com:9443/products
D. http://localhost:3000/health
E. http://example.com:443/products
~~~

**Answer:** A = **80**; B = **443**; C = **9443**; D = **3000**; E = **443**, though E still uses the HTTP scheme. Port 443 does not create HTTPS on its own.

### Exercise 2 — Which two URLs share the same origin?

~~~text
A. https://api.example.com/orders
B. https://api.example.com:443/users
C. http://api.example.com/orders
D. https://api.example.com:8443/orders
~~~

**Answer:** **A and B** share the same origin because they share the HTTPS scheme, host, and effective port 443. C has a different scheme; D has a different port.

### Exercise 3 — Fixing an error when upgrading to HTTPS

A backend listens for plain HTTP at **localhost:8080**. A developer tries changing the URL from **http://localhost:8080/health** to **https://localhost:8080/health** and gets a TLS error.

**Explanation:** Changing the scheme makes the client expect TLS, whereas the service on 8080 is not configured to speak HTTPS. Either keep HTTP for local testing per environment policy, or configure TLS/a reverse proxy properly and call the right HTTPS endpoint. Changing the scheme does not enable TLS by itself.

### Exercise 4 — URL and HTTP/1.1 request

For the URL **https://api.example.com:8443/orders/42?lang=vi#history**, write the request line and Host header for a GET directly to the origin server.

**Answer:**

~~~http
GET /orders/42?lang=vi HTTP/1.1
Host: api.example.com:8443
~~~

The **#history** fragment is not sent in the request target.

### Exercise 5 — Which port and protocol does HTTP/3 use?

A server supports HTTP/2 and HTTP/3 over HTTPS with effective port 443. If a firewall blocks UDP 443 while allowing TCP 443, is it true that HTTPS definitely stops working completely?

**Answer:** **No.** HTTP/3 uses QUIC over UDP and may be affected, while HTTP/1.1 or HTTP/2 over TCP 443 can still work if client and server support it and are properly configured. Fallback behavior depends on client and server capabilities.

### Exercise 6 — Does a redirect guarantee a secure connection?

A website returns **301 Moved Permanently** on an HTTP URL, with Location pointing to HTTPS. Can we conclude that the initial HTTP visit was already encrypted?

**Answer:** **No.** The client may have had to send the initial plain HTTP request to receive the 301 response. A redirect is an HTTP-layer step; mechanisms like HSTS or browser HTTPS upgrades can reduce risk, but the initial HTTP request should not be called a TLS connection.

### Exercise 7 — HTTP error or TLS error?

A client receives **HTTP 403 Forbidden** when calling **https://example.com/private**. Someone concludes that “port 443 is blocked so the TLS handshake failed.”

**Answer:** If **403** was genuinely returned over a successfully established HTTPS connection, then TCP/QUIC, TLS, and HTTP progressed far enough to receive a response from an HTTP component. Check access permissions, authentication, or server policy. If the TLS handshake had failed completely, there would normally be no HTTP 403 from the origin.

## 13. Takeaways and application

Use the following rule to read any HTTP(S) URL:

~~~text
scheme   -> choose HTTP or HTTPS
host     -> choose target machine name / authority
port     -> if omitted, HTTP = 80; HTTPS = 443
path     -> resource / route
query    -> additional target parameters in request target
fragment -> client-side reference, not sent in request target
~~~

In real systems, **HTTPS** is the standard choice to protect data and authenticate the server; **HTTP and HTTPS have different origins**, even when host and path match. **Port does not dictate scheme**: ports 80/443 are only defaults, while an explicit port is information that must be respected. HTTP/1.1, HTTP/2, and HTTP/3 are selected via communication capabilities and negotiation mechanisms, not by changing the URL to an “http2” or “http3” scheme.

When debugging, first determine whether the failure happened **before an HTTP response** (DNS, connection, TLS) or **after an HTTP handler processed it** (status, headers, body, cache, redirect, content negotiation). This distinction prevents you from modifying the wrong router or business logic when the root cause actually lies in the scheme or port.

### References

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI syntax, scheme, authority, and port.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP/HTTPS target URI, method, status, representation, redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 and pseudo-headers.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 over QUIC.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): connection security.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client in Java.
