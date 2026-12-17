# Configuring Redirects, Authentication, Proxies, and TLS

A production HTTP client commonly traverses several infrastructure layers: servers may redirect to another URI, endpoints require authentication, corporate networks mandate proxies, and HTTPS connections require certificate validation. **Apache HttpClient 5** offers dedicated configuration points for each concern. Lumping every setting into client initialization code without understanding their scopes makes it easy to leak credentials to the wrong host, weaken TLS checks, or follow unintended redirects.

This lesson belongs to the **Apache HttpClient 5** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Content focuses on HttpClient 5's classic API: «CloseableHttpClient», «HttpClients.custom()», «RequestConfig», connection managers, «CredentialsProvider», route planners, and TLS strategies. Examples using «ClientTlsStrategyBuilder.buildClassic()» target HttpClient **5.5 and later**; if your project uses 5.0–5.4, pick the TLS API matching that version and verify against your dependency's Javadoc.

After this lesson, you will be able to:

- Select and bound redirect policies, and understand the role of «RedirectStrategy».
- Configure challenge-based Basic/Digest authentication and Bearer tokens; separate server credentials from proxy credentials.
- Route requests through a static proxy or system-configured proxies.
- Configure trust stores, client certificates, and TLS strategies while keeping hostname verification intact.
- Distinguish pool wait, connect, TLS handshake, and response inactivity timeouts.
- Combine these settings into a pooled client with an explicit, testable lifecycle.

## 1. Configuration layers in Apache HttpClient 5

HttpClient 5 partitions configuration by where and when each policy applies. Understanding scope before writing code prevents misplacing timeouts or sharing credentials across distinct users.

~~~text
HttpClients.custom()
      |
      +-- HttpClientBuilder
      |      +-- Default CredentialsProvider / CookieStore
      |      +-- Proxy / RoutePlanner
      |      +-- RedirectStrategy / RetryStrategy
      |      +-- ConnectionManager
      |
      +-- PoolingHttpClientConnectionManager
      |      +-- ConnectionConfig: TCP connect, socket, TTL
      |      +-- TlsConfig / TlsSocketStrategy: TLS handshake
      |      +-- Pool limits: total and per-route connections
      |
      +-- RequestConfig
             +-- wait to lease connection from pool
             +-- response timeout
             +-- redirects, cookie spec, auth schemes
~~~

| Component | Scope | Examples |
| --- | --- | --- |
| **HttpClientBuilder** | Client-wide config and shared components | Proxy, redirect strategy, credentials provider, cookie store |
| **RequestConfig** | Single HTTP exchange | Redirects enabled, max redirects, response timeout, pool wait time |
| **ConnectionConfig** | Per-route connection config | Connect timeout, socket timeout, idle validation, TTL |
| **TlsConfig** | Per-host TLS handshake | Handshake timeout, allowed TLS versions |
| **TlsSocketStrategy** | How sockets upgrade to TLS | «DefaultClientTlsStrategy» |
| **CredentialsProvider** | Credential lookup by scope | Credentials for API host or proxy |
| **CookieStore** | Stores cookies across client/context requests | «BasicCookieStore» |

«RequestConfig» is an immutable config bean once built. You can set defaults on the client and override individual requests needing custom behavior. Connection and TLS settings typically live on the connection manager because they govern connection creation and management rather than a single message exchange.

## 2. Redirects: deciding whether the client follows Location automatically

Servers use redirects to instruct clients to continue at another URI. Redirect responses usually include a «Location» header; the client must decide whether to issue a new request automatically or return the 3xx response to the caller.

Common statuses:

| Status | Meaning | What to check |
| --- | --- | --- |
| **301 Moved Permanently** | URI moved permanently | Caching the new URI and whether method stays or changes per strategy |
| **302 Found** | URI moved temporarily | POST behavior depends on strategy and HTTP semantics |
| **303 See Other** | Fetch result at another URI | Typically switches to GET |
| **307 Temporary Redirect** | Temporary redirect | Preserves method and body per HTTP semantics |
| **308 Permanent Redirect** | Permanent redirect | Preserves method and body per HTTP semantics |

### Configuring redirects via RequestConfig

In HttpClient 5, redirect handling is enabled by default, capped at 50 hops with circular redirects disallowed. «RequestConfig.Builder» lets you tighten the hop limit and keep loop prevention explicit:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setRedirectsEnabled(true)
        .setMaxRedirects(5)
        .setCircularRedirectsAllowed(false)
        .setResponseTimeout(Timeout.ofSeconds(8))
        .build();
~~~

«setMaxRedirects(5)» bounds the redirect chain; «setCircularRedirectsAllowed(false)» forbids revisiting previously seen URIs per loop detection. If you want to inspect «Location» yourself, disable automatic redirects:

~~~java
RequestConfig noAutoRedirect = RequestConfig.custom()
        .setRedirectsEnabled(false)
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultRequestConfig(noAutoRedirect)
        .build();
~~~

With automatic redirects off, the caller receives the 3xx status and can inspect «Location», validate scheme/host/port for the next URI, and construct a new request. This is valuable when redirect targets are influenced by untrusted input or require a strict allowlist.

### DefaultRedirectStrategy and LaxRedirectStrategy

«HttpClientBuilder» uses «DefaultRedirectStrategy» unless another strategy is provided. «LaxRedirectStrategy» relaxes redirect rules to also redirect POST and DELETE on applicable statuses. Choose Lax only when the API contract explicitly confirms that behavior is safe.

~~~java
import org.apache.hc.client5.http.impl.LaxRedirectStrategy;

CloseableHttpClient client = HttpClients.custom()
        .setRedirectStrategy(new LaxRedirectStrategy())
        .build();
~~~

Redirecting a POST is not simply “visiting a new URL.” The request body may have to be re-sent; a non-repeatable stream body cannot be replayed. If the request creates an order, payment, or notification, verify whether the server already processed the first request and whether idempotency is enforced.

### Redirects and credentials

Redirecting to a different host or scheme can expose credentials to an unintended destination. Never assume every version or strategy forwards headers identically. For redirects leaving the original authority, verify how your HttpClient version handles forwarding «Authorization», «Cookie», and sensitive headers.

Rules to apply:

1. Cap the maximum number of redirects.
2. Permit only required schemes, typically HTTPS.
3. Validate target host/port against an allowlist whenever URLs or `Location` headers are not strictly trusted.
4. Never embed bearer tokens or cookies in URLs.
5. Test same-host and cross-host redirects, including requests carrying bodies.

## 3. Authentication with CredentialsProvider

HttpClient 5 supports challenge-based HTTP authentication. A server can respond with «401 Unauthorized» and «WWW-Authenticate»; a proxy can respond with «407 Proxy Authentication Required» and «Proxy-Authenticate». These are separate flows: API server credentials must never substitute for proxy credentials.

«CredentialsProvider» stores credentials keyed by **authentication scope** (host, port, realm, and scheme when applicable). The client looks up matching credentials when handling a challenge. Never store unscoped wildcard credentials if the application talks to multiple services.

### Challenge-based Basic authentication

Example configuring credentials for an API host:

~~~java
import org.apache.hc.client5.http.auth.CredentialsProvider;
import org.apache.hc.client5.http.impl.auth.CredentialsProviderBuilder;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpHost;

HttpHost apiHost = new HttpHost("https", "api.example.com", 443);

CredentialsProvider credentialsProvider = CredentialsProviderBuilder.create()
        .add(apiHost, "service-user", password.toCharArray())
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultCredentialsProvider(credentialsProvider)
        .build();
~~~

When the server issues a Basic challenge matching the scope, HttpClient generates the Authorization header per the authentication mechanism. Basic only Base64-encodes credentials without encrypting secrets; use it strictly over TLS with verified certificates.

In real applications, load passwords from a secret manager or secure config mechanism—never hard-code or log them. For multi-tenant clients, use scoped providers/contexts per tenant so one tenant's credentials are never reused by another.

### Bearer tokens

For OAuth2 access tokens or system-issued bearer tokens, the standard pattern is setting the header on the request:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;

HttpGet request = new HttpGet("https://api.example.com/v1/profile");
request.setHeader("Authorization", "Bearer " + accessToken);
request.setHeader("Accept", "application/json");
~~~

A bearer token is a possession-based credential: whoever holds it can exercise its granted permissions. Therefore:

- Never put tokens in query strings.
- Never log raw `Authorization` or complete request headers.
- Use HTTPS with certificate verification enabled.
- Obtain tokens from a credential-lifecycle component; refreshing tokens is not an automatic responsibility of «CredentialsProvider».
- When a token expires, handle 401 per the auth contract; prevent infinite loops by refreshing once and retrying safely.

### Distinguishing server authentication from proxy authentication

A client may need two sets of credentials:

~~~java
HttpHost apiHost = new HttpHost("https", "api.example.com", 443);
HttpHost proxyHost = new HttpHost("http", "proxy.corp.example", 8080);

CredentialsProvider credentialsProvider = CredentialsProviderBuilder.create()
        .add(apiHost, apiUser, apiPassword.toCharArray())
        .add(proxyHost, proxyUser, proxyPassword.toCharArray())
        .build();
~~~

«CredentialsProviderBuilder.add(HttpHost, username, char[])» binds credentials to their respective hosts. On a challenge, HttpClient picks credentials by scope. With HTTPS via HTTP CONNECT, proxy authentication occurs during tunnel setup; API server authentication remains a separate exchange inside the TLS tunnel.

### Preemptive authentication

Preemptive authentication sends credentials on the very first request before any challenge arrives. That saves one round trip but increases exposure if routes/hosts are not tightly controlled. Use it only when required and when the target host is strictly verified. Default to challenge-based authentication.

## 4. Proxies: routing requests through an intermediate gateway

Enterprise networks frequently use proxies to control outbound traffic, filter access, or audit activity. Apache HttpClient 5 supports static proxies and route planners.

### Static proxy via setProxy

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpHost;

HttpHost proxy = new HttpHost("http", "proxy.corp.example", 8080);

CloseableHttpClient client = HttpClients.custom()
        .setProxy(proxy)
        .build();
~~~

«setProxy()» configures a default proxy. If you also supply a custom route planner, the route planner determines the path and can override the default proxy setting. Use one consistent routing approach so behavior stays predictable.

You can configure it explicitly with «DefaultProxyRoutePlanner»:

~~~java
import org.apache.hc.client5.http.impl.routing.DefaultProxyRoutePlanner;

CloseableHttpClient client = HttpClients.custom()
        .setRoutePlanner(new DefaultProxyRoutePlanner(proxy))
        .build();
~~~

### Using system proxies

If the operating environment supplies proxy config via system properties or «ProxySelector», use:

~~~java
CloseableHttpClient client = HttpClients.custom()
        .useSystemProperties()
        .build();
~~~

«useSystemProperties()» instructs the builder to read relevant system properties when creating default components. Verify exact container/host properties such as «http.nonProxyHosts», «https.proxyHost», and «https.proxyPort» before deploying. Do not assume browser proxy settings apply automatically to Java apps.

### Proxy authentication and status 407

Proxies may require dedicated credentials. Register them in «CredentialsProvider» scoped to the proxy:

~~~java
HttpHost proxy = new HttpHost("http", "proxy.corp.example", 8080);

CredentialsProvider proxyCredentials = CredentialsProviderBuilder.create()
        .add(proxy, proxyUser, proxyPassword.toCharArray())
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setProxy(proxy)
        .setDefaultCredentialsProvider(proxyCredentials)
        .build();
~~~

When a client uses both API credentials and proxy credentials, register both scopes in the same provider or appropriate context. On receiving 407, check proxy host/port, accepted auth schemes, and proxy credentials. Never alter the API's `Authorization` header to fix a 407.

For HTTPS over an HTTP proxy, the client establishes a CONNECT tunnel and then negotiates TLS with the target inside that tunnel. The target's certificate must still match its hostname and trust chain. If a corporate proxy performs TLS inspection, obtain the approved proxy CA from security and add it to the trust store; never bypass validation with trust-all.

## 5. TLS: trust stores, client certificates, and hostname verification

TLS encrypts data in transit and authenticates server identity. In HttpClient 5 classic, TLS is configured via «SSLContext», «TlsSocketStrategy», and the connection manager.

### Using default trust configuration

If the server's certificate is trusted by the JVM's default trust store, HttpClient can use default TLS settings:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient client = HttpClients.custom()
        .build();
~~~

Avoid creating a custom `SSLContext` unless specifically required. Relying on defaults lets the client use trust stores managed centrally at the JVM/container level.

### Custom trust store for an internal CA

If an API uses an organization-approved internal CA, load that CA into a trust store and build an `SSLContext`:

~~~java
import java.io.InputStream;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;

import org.apache.hc.core5.ssl.SSLContexts;

KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream input = trustStoreInputStream) {
    trustStore.load(input, trustStorePassword);
}

SSLContext sslContext = SSLContexts.custom()
        .loadTrustMaterial(trustStore, null)
        .build();
~~~

«trustStoreInputStream» and «trustStorePassword» represent securely managed application inputs. «loadTrustMaterial(trustStore, null)» uses the default `TrustManager` to verify certificate chains against CAs in that store. Add only approved CAs/chains; never import arbitrary certificates scraped from an unverified endpoint.

### Configuring TLS strategy for the classic client

With HttpClient 5.5+, use «ClientTlsStrategyBuilder.buildClassic()» to build the TLS strategy for classic transport and attach it to «PoolingHttpClientConnectionManagerBuilder». «buildClassic()» was introduced in the 5.5 line; do not use deprecated «build()» in new code:

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.client5.http.ssl.TlsSocketStrategy;
import org.apache.hc.core5.http.ssl.TLS;

TlsSocketStrategy tlsStrategy = ClientTlsStrategyBuilder.create()
        .setSslContext(sslContext)
        .setTlsVersions(TLS.V_1_3, TLS.V_1_2)
        .buildClassic();

PoolingHttpClientConnectionManager connectionManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setTlsSocketStrategy(tlsStrategy)
                .build();
~~~

This restricts permitted versions to TLS 1.3 and TLS 1.2, with the exact version negotiated with the server. Never enable obsolete protocols or weak ciphers just to accommodate a legacy endpoint; address weak TLS at the service and security policy level.

### Mutual TLS (mTLS)

In mTLS, the client also proves its identity with a certificate. Load the client's private key and certificate chain from a key store:

~~~java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream input = clientKeyStoreInputStream) {
    clientKeyStore.load(input, keyStorePassword);
}

SSLContext sslContext = SSLContexts.custom()
        .loadTrustMaterial(trustStore, null)
        .loadKeyMaterial(clientKeyStore, keyPassword)
        .build();
~~~

Pass that `SSLContext` to the TLS strategy as shown earlier. The server must still be verified against the trust store; the client certificate proves client identity to the server. Manage private keys, passwords, and certificate rotation through proper secret/key management.

### Never disable hostname verification

Avoid «TrustAllStrategy», «NoopHostnameVerifier», or `SSLContext` setups that accept every certificate in production. They strip away server identity verification, leaving TLS encrypted against eavesdroppers yet vulnerable to impersonation. On certificate errors:

1. Check expiration, SAN/hostname entries, and certificate chain.
2. Verify which trust store the JVM/container actually loads.
3. Check host system clocks and intermediate CAs.
4. If TLS inspection is present, obtain the proxy's CA through official security channels.
5. Never turn verification failures into disabled checks.

## 6. Combining timeouts with redirects, proxies, and TLS

A request can wait across multiple stages:

~~~text
Wait for connection pool
       |
       v
DNS / TCP connect
       |
       v
Proxy CONNECT (if proxied)
       |
       v
TLS handshake
       |
       v
Send request / wait for response data
       |
       v
Read body and decode
~~~

In HttpClient 5, timeouts govern distinct scopes:

| Setting | Controls |
| --- | --- |
| «connectionRequestTimeout» | Wait time to lease a connection from the pool |
| «ConnectionConfig.connectTimeout» | Time to establish a TCP connection |
| «ConnectionConfig.socketTimeout» | Data wait time on the socket per socket-timeout semantics |
| «TlsConfig.handshakeTimeout» | TLS handshake duration |
| «RequestConfig.responseTimeout» | Response data/inactivity wait per transport |

Example request config:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(8))
        .setRedirectsEnabled(true)
        .setMaxRedirects(5)
        .build();
~~~

And connection config:

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(3))
        .setSocketTimeout(Timeout.ofSeconds(10))
        .setValidateAfterInactivity(TimeValue.ofSeconds(5))
        .setTimeToLive(TimeValue.ofMinutes(10))
        .build();
~~~

In modern HttpClient 5 versions, «RequestConfig.Builder.setConnectTimeout(...)» is deprecated; place connect timeout on «ConnectionConfig». Do not mistake «responseTimeout» for a total business deadline: a streaming response can run far longer if data keeps arriving within inactivity windows. Enforce an overall deadline at the calling layer whenever total duration—including redirects, body reads, and retries—must be bounded.

## 7. Configuring cookies and authentication state

Cookies reside in a «CookieStore». Each client can use a default store, or individual request contexts can carry isolated stores.

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.cookie.StandardCookieSpec;
import org.apache.hc.client5.http.config.RequestConfig;

CookieStore cookieStore = new BasicCookieStore();

RequestConfig requestConfig = RequestConfig.custom()
        .setCookieSpec(StandardCookieSpec.STRICT)
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultCookieStore(cookieStore)
        .setDefaultRequestConfig(requestConfig)
        .build();
~~~

«STRICT» applies stricter HTTP cookie handling rules. Never share a single `CookieStore` across independent users if cookies represent user login sessions. Multi-tenant applications in particular must partition stores/contexts by identity and service scope.

For stateless APIs using bearer tokens, a cookie store is usually unnecessary. Disable cookie management via «disableCookieManagement()» to avoid retaining unintended state.

## 8. Complete example: client with redirects, auth, proxy, and TLS

The following example brings together common settings for a **classic client**. Hosts, secrets, and key/trust store paths are placeholders to be replaced with environment-appropriate configuration.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import javax.net.ssl.SSLContext;

import org.apache.hc.client5.http.auth.CredentialsProvider;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.auth.CredentialsProviderBuilder;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.client5.http.ssl.TlsSocketStrategy;
import org.apache.hc.core5.http.Header;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.ssl.SSLContexts;
import org.apache.hc.core5.http.ssl.TLS;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.apache.hc.client5.http.classic.methods.HttpGet;

public final class PartnerHttpClientExample {
    public static void main(String[] args) throws Exception {
        HttpHost apiHost =
                new HttpHost("https", "api.example.com", 443);
        HttpHost proxyHost =
                new HttpHost("http", "proxy.corp.example", 8080);

        // Use default trust store in this example.
        SSLContext sslContext = SSLContexts.createDefault();
        TlsSocketStrategy tlsStrategy = ClientTlsStrategyBuilder.create()
                .setSslContext(sslContext)
                .setTlsVersions(TLS.V_1_3, TLS.V_1_2)
                .buildClassic();

        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(10))
                .setValidateAfterInactivity(TimeValue.ofSeconds(5))
                .setTimeToLive(TimeValue.ofMinutes(10))
                .build();

        PoolingHttpClientConnectionManager connectionManager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setTlsSocketStrategy(tlsStrategy)
                        .setDefaultConnectionConfig(connectionConfig)
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(8))
                .setRedirectsEnabled(true)
                .setMaxRedirects(5)
                .setCircularRedirectsAllowed(false)
                .build();

        CredentialsProvider credentialsProvider =
                CredentialsProviderBuilder.create()
                        .add(apiHost, apiUser(), apiPassword().toCharArray())
                        .add(proxyHost, proxyUser(),
                                proxyPassword().toCharArray())
                        .build();

        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(connectionManager)
                .setDefaultRequestConfig(requestConfig)
                .setDefaultCredentialsProvider(credentialsProvider)
                .setDefaultCookieStore(new BasicCookieStore())
                .setProxy(proxyHost)
                .disableAutomaticRetries()
                .build()) {

            HttpGet request = new HttpGet(
                    "https://api.example.com/v1/partner/profile");
            request.setHeader("Accept", "application/json");

            String body = client.execute(request, response -> {
                int status = response.getCode();
                Header contentTypeHeader =
                        response.getFirstHeader("Content-Type");
                String contentType = contentTypeHeader == null
                        ? "" : contentTypeHeader.getValue();

                HttpEntity entity = response.getEntity();
                String responseBody = entity == null
                        ? ""
                        : EntityUtils.toString(entity,
                                StandardCharsets.UTF_8);

                if (status < 200 || status >= 300) {
                    throw new IOException(
                            "Partner API returned HTTP " + status);
                }
                if (!contentType.startsWith("application/json")) {
                    throw new IOException(
                            "Content-Type is not JSON");
                }
                return responseBody;
            });

            System.out.println("Received " + body.length() + " characters");
        }
    }

    // Placeholders only: production loads secrets from a secret manager.
    private static String apiUser() { return "service-user"; }
    private static String apiPassword() { return "API_SECRET"; }
    private static String proxyUser() { return "proxy-user"; }
    private static String proxyPassword() { return "PROXY_SECRET"; }
}
~~~

Notable points in the example:

- TLS uses the default trust store; replace «SSLContext» per the earlier sections if an internal CA or mTLS is needed.
- API and proxy credentials are registered against two separate hosts.
- Redirects are capped at 5 hops with circular redirects disabled.
- The pool caps total connections and per-route connections.
- «disableAutomaticRetries()» keeps the example from silently resending requests outside business policy. If retries are enabled, configure a strategy aligned with HTTP methods, entity repeatability, and deadlines.
- The response handler reads/consumes the entity inside the callback and returns a `String`; no live stream escapes the callback.
- «CloseableHttpClient» closes at the end of its scope. In server applications, manage the client as a shared bean closed on shutdown rather than creating/closing per request.

This is a composite learning example, not a copy-paste production config. Load secrets from a proper secret store, validate host allowlists, bound body sizes, size pools from real traffic, and measure timeouts.

## 9. Common configuration mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Leaving default redirects without lowering hop cap | Excessively long or unintended redirect chains | Set max redirects, disable redirects, or use a custom strategy |
| Applying `LaxRedirectStrategy` to all requests | POST/DELETE may be re-sent on redirects | Enable only when API allows and body is safely replayable |
| Sharing one credentials provider across tenants | Credentials can be sent under wrong scope | Partition providers/contexts by identity and host |
| Placing Bearer tokens in query strings | Tokens leak into logs and intermediaries | Send in `Authorization` header over HTTPS |
| Using API credentials for proxy auth | Fails with 407 or leaks credentials to wrong host | Register proxy credentials under proxy host/port scope |
| Enabling trust-all or disabling hostname verification | Breaks server authentication; vulnerable to MITM | Install proper CA in trust store and retain hostname verification |
| Calling deprecated «RequestConfig.setConnectTimeout()» | Configuration misaligned with current API | Set connect timeout on «ConnectionConfig» |
| Omitting `connectionRequestTimeout` | Requests hang waiting on pool under load | Set pool lease wait limit and monitor pool stats |
| Failing to close client/manager | Leaks sockets, threads, and resources | Close client on application shutdown |
| Auto-retrying POST without idempotency checks | Can create duplicate transactions | Use contract-aligned retry strategy and idempotency keys |

## 10. Testing redirects, authentication, proxies, and TLS

Do not test solely against one happy-path endpoint. Simulate these scenarios with a mock server, test proxy, or dedicated integration environment:

| Scenario | What to verify |
| --- | --- |
| GET returning 301/302/307/308 | Client follows redirects per policy and hop limits |
| Redirect exceeding max or looping | Client stops with an appropriate error |
| POST hitting redirect | Method/body preserved or changed per strategy and contract |
| Cross-host redirect with `Authorization` | Credentials are not forwarded outside allowlist authorities |
| Server returning 401 Basic challenge | Credentials provider selects the matching scope |
| Expired Bearer token | 401 classified, refreshed per policy, no infinite retry loop |
| Proxy requiring 407 | Proxy credentials used without mixing up API credentials |
| Proxy CONNECT HTTPS | Tunnel and target TLS succeed with certificate verified |
| CA absent from trust store | TLS handshake fails securely |
| Hostname mismatch in certificate | Hostname verification rejects connection |
| mTLS missing client certificate | Server rejects handshake per policy |
| Exhausted pool | Connection request timeout triggers |
| Server stops sending response data | Response/socket timeout fires per configuration |
| Server closes idle connection | Pool recovers and subsequent requests succeed |
| Cookies for two users | Cookie store/context never leaks state between users |

For observability, record status, duration, normalized route/host, request ID, error type, and redirect/retry counts. Never log passwords, `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, or TLS key material.

## 11. Pre-production checklist

1. **Redirects:** hop limits, appropriate strategy, scheme/host allowlist, and clear credential-forwarding rules?
2. **Authentication:** credentials provider scoped by host/port; proxy credentials separated; bearer tokens strictly in headers?
3. **Proxy:** route planner matches environment; proxy auth and CONNECT tested?
4. **TLS:** trust store contains approved CAs; hostname verification enabled; client key material protected?
5. **Timeouts:** connection request, connect, socket, TLS handshake, and response timeouts aligned with SLAs?
6. **Pool:** total and per-route limits sized to load, connection manager lifecycle managed?
7. **Cookies:** stores partitioned by user/tenant; cookie policy appropriate?
8. **Retries:** automatic retries controlled, idempotency and body repeatability verified?
9. **Observability:** request ID, status, latency, error type, and redirect count captured without leaking secrets?
10. **Testing:** cross-host redirects, 401/407, TLS trust failures, hostname mismatches, and pool exhaustion tested?

### Self-check questions

1. Does «RequestConfig.setRedirectsEnabled(true)» limit the number of redirect hops? Which setting bounds the hop count?
2. When should «LaxRedirectStrategy» be chosen, and what is the primary risk when using it with POST?
3. Why must API server credentials and proxy credentials be scoped separately?
4. What problem does «CredentialsProvider» solve compared to manually attaching a Basic Authorization header?
5. Upon receiving HTTP 407, which authentication flow should you inspect?
6. How do «setProxy(HttpHost)» and «setRoutePlanner(...)» interact?
7. Why is hostname verification still required even with a properly configured trust store?
8. In mTLS, what distinct roles do the client's trust store and key store play?
9. How does «connectionRequestTimeout» differ from «connectTimeout»?
10. Why should unconditional automatic retries not be enabled for order-creating POSTs?

**Suggested answers:** (1) No; use «setMaxRedirects()». (2) When the API explicitly requires automatically redirecting POST/DELETE; it can replay operations or bodies. (3) Different authorities and different challenges; avoids sending secrets to the wrong destination. (4) Looks up credentials by authentication scope and supports challenges. (5) Proxy authentication, «Proxy-Authenticate», and proxy credentials. (6) A route planner decides the route and can override the default proxy. (7) Trust chains only validate the CA; hostname verification confirms the certificate belongs to the intended host. (8) Trust store verifies the server; key store supplies the client certificate/private key. (9) One waits for a connection from the pool, while the other establishes a new TCP connection. (10) A timeout does not prove the server did not process the request; retrying can create duplicate transactions.

## Official references

- [Apache HttpClient 5 — Configuration Guide](https://hc.apache.org/httpcomponents-client-5.6.x/configuration.html): network I/O, connection, TLS, and request configuration layers.
- [Apache HttpClient 5 — Migration to classic APIs](https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html): connection manager, TLS strategy, timeouts, pool, and client lifecycle.
- [HttpClientBuilder Javadoc 5.4.4](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): proxy, credentials provider, cookie store, redirect and retry strategies.
- [RequestConfig.Builder Javadoc 5.4.4](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): redirects, authentication, proxy schemes, and response timeout.
- [PoolingHttpClientConnectionManagerBuilder Javadoc 5.4.4](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html): pool, TLS strategy, and connection limits.
- [ClientTlsStrategyBuilder Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/ssl/ClientTlsStrategyBuilder.html): building TLS strategies for classic and async transports.
- [DefaultRedirectStrategy Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/DefaultRedirectStrategy.html) and [LaxRedirectStrategy Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/LaxRedirectStrategy.html): default and relaxed redirect strategies.

Redirect, authentication, proxy, and TLS configurations must be treated as part of the HTTP client's security and operational contract. When every policy has a clear scope, credentials stay bound to intended hosts, certificates are verified, and requests have finite timeouts, integration applications become far easier to test and much safer under network or service failures.
