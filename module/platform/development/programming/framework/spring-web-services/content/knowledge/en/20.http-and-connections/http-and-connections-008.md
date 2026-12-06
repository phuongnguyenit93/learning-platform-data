# HTTP Authentication, Proxies, and Credential Configuration

## 1. The Challenge of a SOAP Client Traversing an Enterprise Network

A SOAP client using **Spring Web Services (Spring-WS)** can emit XML that conforms completely to XSD/WSDL and still fail to reach the service. The cause often sits **outside the SOAP Body**: the server requires HTTP Basic/Bearer authentication, traffic must pass through a corporate proxy, the proxy demands its own credentials, or HTTPS/mTLS rejects an untrusted certificate.

Consider a shipment management application calling a partner SOAP service through an HTTP proxy:

- Service endpoint: `https://soap.example.invalid/ws/shipments`.
- Intermediate proxy: `proxy.example.invalid:3128`.
- **Target service** HTTP account: `service-user` and its own secret.
- **Proxy** account: `proxy-user` and a separate secret.
- If mTLS applies, the app also needs its own client certificate/private key.
- If WS-Security applies, the SOAP Header may carry tokens or XML Signatures as well.

These are **multiple distinct authentication boundaries**. Configuring only a JAXB marshaller or `SoapActionCallback` will never resolve HTTP 401, HTTP 407, proxy tunneling, certificate trust, or timeouts.

This lesson sits in the **HTTP and Connections** chapter of the **SPRING_WEB_SERVICES** module. The module's context is **contract-first** SOAP development—XSD/WSDL design, JAXB/OXM, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise integrations.

### Objectives

After this lesson, you will be able to:

1. Distinguish HTTP origin authentication, proxy authentication, HTTPS/TLS, mTLS, and WS-Security.
2. Choose an appropriate `WebServiceMessageSender` for HTTP authentication/proxies in Spring-WS.
3. Configure Apache HttpClient 5 with **separate credential scopes** for origin and proxy.
4. Configure Java `HttpClient`, `ProxySelector`, and `Authenticator` with clear responsibility boundaries.
5. Manage endpoint URIs, accounts, passwords/tokens, proxies, and trust/key material securely.
6. Diagnose HTTP 401, 403, 407, TLS failures, timeouts, redirects, and SOAP Faults without conflating them.
7. Understand connection pooling, timeouts, credential rotation, idempotency, and retry limits.
8. Test the real network path through proxies, TLS/mTLS, SOAP clients, and partner systems.

## 2. Four Authentication Layers You Must Distinguish

| Layer | What it proves | Where credentials travel | Typical rejection point |
| --- | --- | --- | --- |
| **Origin HTTP authentication** | HTTP caller is accepted by origin/gateway | HTTP `Authorization`, `WWW-Authenticate` challenge | HTTP 401 or 403 |
| **HTTP proxy authentication** | HTTP client is permitted to use the proxy | HTTP `Proxy-Authorization`, `Proxy-Authenticate` challenge | HTTP 407 |
| **TLS/mTLS** | Channel encrypted; server and sometimes client certificates verified | TLS handshake, outside SOAP Envelope | Handshake/hostname/trust failure |
| **SOAP WS-Security** | SOAP message/token/signature/timestamp satisfies policy | `soap:Header/wsse:Security` | SOAP security Fault or stack rejection |

Meanwhile, **application authorization** answers a different question: after authenticating the caller, is that caller allowed to access a specific `shipmentId` or `accountId`? The server must enforce policy checks rather than assuming passing a proxy or mTLS grants access to all data.

### 2.1. HTTP Headers and SOAP Headers Are Not the Same

```http
POST /ws/shipments HTTP/1.1
Host: soap.example.invalid
Authorization: Basic <redacted>
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:shipment:v1/GetShipmentStatus"
```

Inside the SOAP Envelope there may also be:

```xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
  <wsse:Security>
    <!-- Token, signature, timestamp per agreed policy -->
  </wsse:Security>
</soapenv:Header>
```

`Authorization` and `Proxy-Authorization` belong to HTTP transport; `wsse:Security` belongs to the SOAP message. Server-side `@SoapHeader` in Spring-WS does not automatically read HTTP `Authorization`, and `WebServiceTemplate` does not automatically substitute a SOAP `UsernameToken` for HTTP Basic.

> Strings in examples are illustrative placeholders; **never** place real passwords or tokens into source code, logs, or documentation.

## 3. HTTP/SOAP Flow Through an Authenticated Proxy

```mermaid
sequenceDiagram
    participant C as Spring-WS client
    participant P as HTTP proxy
    participant S as SOAP service
    C->>P: CONNECT soap.example.invalid:443
    P-->>C: 407 Proxy Authentication Required (if needed)
    C->>P: CONNECT + Proxy-Authorization
    P-->>C: 200 Connection Established
    C->>S: TLS handshake through tunnel
    S-->>C: Server certificate (+ mTLS challenge if enabled)
    C->>S: POST SOAP + Authorization (inside TLS)
    S-->>C: HTTP response + SOAP Body/Fault
```

This diagram illustrates a proxy supporting an **HTTP CONNECT tunnel** to an HTTPS origin. Not every proxy follows the exact same sequence: preemptive auth, other auth schemes, TLS-intercepting proxies, HTTP/2, or custom gateway rules may apply. Testing against your real proxy is mandatory.

Key points:

- The **proxy account** applies to the proxy hop.
- The **service account** applies when calling the target service.
- With a CONNECT tunnel properly protected by TLS to the origin, the origin's HTTP `Authorization` header travels encrypted inside the tunnel.
- If the enterprise deploys a TLS-decrypting/inspecting proxy, the trust model and visibility boundaries change; evaluate security policy and certificate chains accordingly.
- Never install a global-scope credential provider sending credentials to any arbitrary server the client happens to contact.

### 3.1. Never Embed Passwords in Endpoint URLs

Avoid:

```text
https://service-user:real-password@soap.example.invalid/ws
http://proxy-user:real-password@proxy.example.invalid:3128
```

Userinfo embedded in URIs leaks into configs, traces, exceptions, and logs, lacks consistent support across HTTP clients, and complicates secret rotation. Separate endpoint/host/port configuration from access-controlled secrets.

## 4. `WebServiceTemplate` Does Not Directly Own HTTP Credential Policy

`WebServiceTemplate` is Spring-WS's central client API:

```java
Object response =
    webServiceTemplate.marshalSendAndReceive(
        request,
        new SoapActionCallback(
            "urn:example:shipment:v1/GetShipmentStatus"));
```

Here:

- `Marshaller/Unmarshaller` converts JAXB objects to/from XML.
- `SoapActionCallback` sets the action per SOAP binding.
- **`WebServiceMessageSender`** manages transport connections, e.g. HTTP.
- The underlying HTTP implementation handles Basic/other HTTP auth, proxy routing, pooling, TLS, and timeouts.
- Spring-WS client interceptors process SOAP messages/WS-Security, distinct from proxy/HTTP authentication.

`WebServiceTemplate` accepts one sender:

```java
template.setMessageSender(messageSender);
template.setDefaultUri(
    "https://soap.example.invalid/ws/shipments");
```

Or multiple senders when supporting multiple transport URI schemes; a sender is selected by URI capability. **Never** rely on defaults when complex proxies/auth are involved: configure explicitly and test connectivity.

### 4.1. HTTP Message Sender Options

| Sender | HTTP foundation | Appropriate when | Things to watch |
| --- | --- | --- | --- |
| `HttpUrlConnectionMessageSender` | JDK `HttpURLConnection` | Basic HTTP scenarios, minimal customization | Lacks advanced auth/pooling utilities of Apache clients |
| `JdkHttpClientMessageSender` | Java `HttpClient`, available since Spring-WS 4.0 | Want JDK client with `ProxySelector`/`Authenticator` and JDK config | Some schemes/proxy tunnel behaviors depend on JDK/system properties |
| `HttpComponents5MessageSender` | Apache HttpClient 5 | Convenient setters for HTTP auth, pooling, and timeouts | Requires Apache 5 dependencies; do not confuse with Apache 4 classes |
| `SimpleHttpComponents5MessageSender` | Custom/factory Apache HttpClient 5 | Need explicit proxy/auth scopes, redirect policies, deep customization | From Spring-WS 4.1; pair with factory/default SOAP-header handling |
| `HttpComponentsMessageSender` | Apache HttpClient 4 (legacy) | Only when maintaining legacy projects on that API | `org.apache.http.*` differs completely from `org.apache.hc.*` |

Spring-WS 4.1 introduced `SimpleHttpComponents5MessageSender` for supplying a preconfigured Apache HttpClient 5; the `HttpClient` constructor/`setHttpClient` on `HttpComponents5MessageSender` were deprecated in 4.1.0. **Never mix HttpClient 4, 5, and JDK examples in one configuration.**

## 5. Configuration Sources: URLs, Origins, Proxies, and Secrets

Separate these concepts clearly:

| Property | Example / meaning | Sensitivity |
| --- | --- | --- |
| Endpoint URI | `https://soap.example.invalid/ws/shipments` | Config, sometimes internal |
| Origin hostname/port | `soap.example.invalid:443` | Used for routing and credential scope |
| Origin auth type | Basic, Bearer, mTLS, WS-Security profile | Policy metadata |
| Origin username | `service-user` | Restrict logging |
| Origin password/token | Secret manager or runtime injection | **Secret** |
| Proxy enabled/host/port | `proxy.example.invalid:3128` | Infrastructure |
| Proxy username | `proxy-user` | Restrict logging |
| Proxy password | Separate secret | **Secret** |
| Truststore/CA | CAs trusted for server/proxy | Protect integrity |
| Client keystore/private key | Used for mTLS | **Highly sensitive** |
| Timeouts, pool size | Per SLA/environment | Operational config |
| Proxy bypass destinations | Hostname/route allowlist | Network policy |

### 5.1. Separating Secrets from Config (Illustrative Schema Only)

```yaml
partner:
  soap:
    endpoint-uri: https://soap.example.invalid/ws/shipments
    origin-host: soap.example.invalid
    origin-port: 443
    proxy:
      enabled: true
      host: proxy.example.invalid
      port: 3128
    connection-timeout: 5s
    read-timeout: 20s
    max-connections: 40
```

The YAML above **contains no usernames, passwords, or tokens**. Sensitive values must come from a secret manager, vault, workload identity, properly governed environment variables, or controlled runtime injection. Never commit an `application-prod.yml` containing real passwords.

### 5.2. Configuration Alone Does Not Prove Authentication Works

Even with `endpoint-uri`, `proxy.host`, and `secretRef` present, verify:

1. Is the secret current and for the right environment?
2. Does the account have permission for the endpoint and WSDL operation?
3. Does the proxy allow `CONNECT` to origin port 443?
4. Which CAs does the client trust, and does the hostname match the cert?
5. Does origin HTTP auth overlap or coexist with WS-Security?
6. Could any redirect to another host leak `Authorization`?

Whenever answers depend on partner policy, confirm via integration docs and integration tests rather than guessing.

## 6. HTTP Basic Authentication: Mechanism and Limits

HTTP Basic sends `Authorization: Basic <base64(username:password)>`. **Base64 is encoding, not encryption**; Basic must travel over HTTPS with strict certificate validation.

Illustrative challenge exchange:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="shipment-service"
```

A client configured with valid credentials responds per the client library's HTTP auth mechanism. Whether `Authorization` is sent on the first request (preemptive) or after a challenge depends on policy and implementation.

### 6.1. Distinguishing 401 and 403

- **401 Unauthorized**: the HTTP request lacked valid credentials for the authentication scheme; responses usually carry `WWW-Authenticate`.
- **403 Forbidden**: the server understood the request but refused authorization. May originate from a gateway, policy engine, origin, or application authorization.
- Never infer from 401/403 that the SOAP payload reached the endpoint or that a business transaction definitely did not run.

Never dump raw `Authorization` header values into logging tools to "debug a 401."

### 6.2. Basic Does Not Automatically Represent the SOAP User

A server may require Basic at the gateway plus WS-Security `UsernameToken`/signature inside the SOAP Header. Neither replaces the other; satisfy **both** when required by security policy.

## 7. Simple Basic Configuration with `HttpComponents5MessageSender`

On Spring-WS 4.0.5+/4.1 and Apache HttpClient 5, the sender provides `setCredentials(...)` and `setAuthScope(...)`:

```java
import java.time.Duration;

import org.apache.hc.client5.http.auth.AuthScope;
import org.apache.hc.client5.http.auth.UsernamePasswordCredentials;
import org.apache.hc.core5.http.HttpHost;
import org.springframework.ws.transport.http.HttpComponents5MessageSender;

public final class OriginHttpSenderFactory {

    public static HttpComponents5MessageSender basicSender(
            String originHost,
            int originPort,
            String username,
            char[] password) {

        HttpHost origin =
                new HttpHost("https", originHost, originPort);

        HttpComponents5MessageSender sender =
                new HttpComponents5MessageSender();

        sender.setAuthScope(new AuthScope(origin));
        sender.setCredentials(
            new UsernamePasswordCredentials(username, password));

        sender.setConnectionTimeout(Duration.ofSeconds(5));
        sender.setReadTimeout(Duration.ofSeconds(20));
        sender.setMaxTotalConnections(40);

        return sender;
    }
}
```

**Limitations of this example:** it configures only **origin Basic credentials**, with no proxy, mTLS, or token refresh. When a credentials provider selects schemes automatically, supplying username/password does not restrict the exchange exclusively to Basic; the actual scheme depends on the server challenge and HTTP client config. Test the exact scheme and policy.

Never use an overly broad default credential scope when callers reach multiple origins. `new AuthScope(origin)` binds credentials to scheme/host/port, preventing service passwords from leaking to a proxy or unrelated host.

### 7.1. Differences Between Apache HttpClient 4 and 5

| Feature | Apache HttpClient 4 | Apache HttpClient 5 |
| --- | --- | --- |
| Packages | `org.apache.http.*` | `org.apache.hc.client5.*`, `org.apache.hc.core5.*` |
| Spring-WS sender | `HttpComponentsMessageSender` | `HttpComponents5MessageSender` |
| Username/password credentials | Different API, often string password | `UsernamePasswordCredentials(username, char[])` |
| Timeout setters | Often `int` milliseconds | `Duration` in Spring-WS 4.1 APIs |
| Preconfigured client (4.1) | Legacy API | Prefer `SimpleHttpComponents5MessageSender` |

Online guides referencing `org.apache.http.auth.UsernamePasswordCredentials` cannot be copied directly into `HttpComponents5MessageSender`. Check your project's resolved dependencies before picking examples.

## 8. Configuring a Proxy and Separate Credentials for Origin and Proxy

When traversing an authenticated proxy, **a single credential set is not enough**. You need two `AuthScope` entries:

- Service credentials scoped to `https://soap.example.invalid:443`.
- Proxy credentials scoped to `http://proxy.example.invalid:3128`.

Spring-WS 4.1 supports `HttpComponents5ClientFactory.withDefaults()` and `SimpleHttpComponents5MessageSender`. The factory manages the custom Apache client and applies defaults needed for SOAP POSTs.

### 8.1. Apache HttpClient 5 Through an Authenticated Proxy

```java
import java.time.Duration;

import org.apache.hc.client5.http.auth.AuthScope;
import org.apache.hc.client5.http.auth.UsernamePasswordCredentials;
import org.apache.hc.client5.http.impl.auth.BasicCredentialsProvider;
import org.apache.hc.core5.http.HttpHost;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;

public final class ProxiedSoapClientFactory {

    public static WebServiceTemplate create(
            PartnerAccessSecrets secrets) {

        HttpHost origin =
                new HttpHost("https", "soap.example.invalid", 443);
        HttpHost proxy =
                new HttpHost("http", "proxy.example.invalid", 3128);

        BasicCredentialsProvider provider =
                new BasicCredentialsProvider();

        provider.setCredentials(
            new AuthScope(origin),
            new UsernamePasswordCredentials(
                secrets.originUsername(),
                secrets.originPassword()));

        provider.setCredentials(
            new AuthScope(proxy),
            new UsernamePasswordCredentials(
                secrets.proxyUsername(),
                secrets.proxyPassword()));

        HttpComponents5ClientFactory factory =
                HttpComponents5ClientFactory.withDefaults();

        factory.setConnectionTimeout(Duration.ofSeconds(5));
        factory.setReadTimeout(Duration.ofSeconds(20));
        factory.setMaxTotalConnections(40);

        factory.addClientBuilderCustomizer(builder -> {
            builder.setProxy(proxy);
            builder.setDefaultCredentialsProvider(provider);
            builder.disableRedirectHandling();
        });

        SimpleHttpComponents5MessageSender sender =
                new SimpleHttpComponents5MessageSender(factory);

        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri(
                "https://soap.example.invalid/ws/shipments");
        template.setMessageSender(sender);
        return template;
    }
}
```

`PartnerAccessSecrets` is an **application-defined** interface/adapter supplying `originUsername()`, `originPassword()`, `proxyUsername()`, and `proxyPassword()` from a secret provider, with password methods returning `char[]`. This code focuses on HTTP transport; calling `marshalSendAndReceive` also requires a JAXB marshaller/unmarshaller and `SOAPAction` callback.

**Conditions that must be verified:**

1. `origin` genuinely matches the endpoint URI's scheme/host/port. If URIs vary across environments, derive the scope from environment config instead of keeping the lesson's `soap.example.invalid` literal.
2. `proxy` is actually an authorized proxy per network policy.
3. Origin and proxy usernames/passwords are **never shared** merely for "operational convenience."
4. All secrets load from managed stores; never log `provider` or `secrets`.
5. HTTPS and truststores are enforced; Basic credentials must never cross plaintext to the origin.
6. Test a real request through the proxy, as HTTP auth handshakes and `CONNECT` depend on both HTTP client and proxy implementations.
7. `builder.disableRedirectHandling()` illustrates a policy of **not auto-following redirects** on SOAP POSTs to prevent hitting wrong endpoints or leaking credentials. If a contract requires redirects, enforce an allowlist, preserve method semantics, and test specifically.

### 8.2. Why Use `withDefaults()`?

Spring-WS ships `HttpComponents5ClientFactory.withDefaults()` with an interceptor handling HTTP transport headers created by SOAP messages—such as stripping `Content-Length`/`Transfer-Encoding` so Apache can compute entity headers cleanly.

When building an Apache `HttpClient` manually and passing it to `SimpleHttpComponents5MessageSender`, understand who owns those headers. Never manually set or leave conflicting `Content-Length` values; test real SOAP POSTs with varying body sizes.

### 8.3. Security of Proxy Authentication

Proxy credentials must go only to the **designated proxy** using the scheme the proxy demands. Never attach a static `Proxy-Authorization` header to every HTTP request, and never give a credentials provider an `ANY` scope when you can pin it to proxy host/port.

With a plain-HTTP proxy, `CONNECT` metadata and proxy auth exchanges are not encrypted by TLS on the client–proxy leg; if Basic is used for the proxy, evaluate internal network security or use an HTTPS proxy if your stack and infrastructure support it. Having HTTPS to the origin **does not protect passwords sent to the proxy** before the tunnel opens.

## 9. Enabling or Disabling Proxies per Environment

Not every environment uses a proxy:

- A developer laptop may call sandbox directly.
- CI requires an outbound proxy.
- Production inside a private network uses an egress gateway with no direct Internet access.
- Certain internal hosts must go direct (`bypass`/`no-proxy`).
- Disaster-recovery regions may use different proxies or hosts.

Never lump everything into one global `http.proxyHost` property if the application calls multiple services under differing policies concurrently.

### 9.1. Isolating Factories by Route

```text
PartnerEndpointPolicy
  ├─ endpoint-uri
  ├─ allowed-origin-hosts
  ├─ origin-auth-policy
  ├─ proxy-required?
  │    ├─ proxy-host
  │    └─ proxy-auth-policy
  ├─ tls-policy
  ├─ timeout-policy
  └─ redirect-policy
       |
       v
WebServiceMessageSender per destination/policy
       |
       v
WebServiceTemplate per partner integration
```

For multiple partners, create one template/sender per explicit security/route profile. **Never** mutate `setCredentials(...)` or `setDefaultUri(...)` on a shared template serving concurrent requests to switch tenant accounts; that invites race conditions and credential leaks.

### 9.2. Proxy Bypass Must Be Tested

A `NO_PROXY` variable or system property honored by one HTTP stack may be ignored by another. When an Apache client explicitly calls `setProxy(proxy)`, OS environment variables do not necessarily override it.

Write tests observing whether traffic genuinely traverses the proxy or goes direct. Uncontrolled bypass rules can violate egress policy or allow calls outside the host allowlist.

## 10. `JdkHttpClientMessageSender` and `ProxySelector`

If a project selects JDK `HttpClient`, Spring-WS 4.x provides `JdkHttpClientMessageSender`. Java's API supports proxy and authenticator configuration.

Basic **unauthenticated proxy route** example:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.JdkHttpClientMessageSender;

public final class JdkSoapTransportFactory {

    public static WebServiceTemplate createViaProxy() {
        HttpClient client = HttpClient.newBuilder()
            .proxy(ProxySelector.of(
                new InetSocketAddress(
                    "proxy.example.invalid", 3128)))
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkHttpClientMessageSender sender =
                new JdkHttpClientMessageSender(client);
        sender.setRequestTimeout(Duration.ofSeconds(20));

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMessageSender(sender);
        template.setDefaultUri(
                "https://soap.example.invalid/ws/shipments");
        return template;
    }
}
```

This is an **unauthenticated proxy example**; do not infer Basic/Bearer handling automatically from JDK `HttpClient`. The key point is that `HttpClient` controls the proxy selector, redirects, TLS session, and JDK-supported auth APIs; Spring-WS simply places SOAP messages on top of that transport.

### 10.1. When the Proxy Requires Authentication

You can configure `HttpClient.Builder.authenticator(Authenticator)`. An `Authenticator` distinguishes:

- `RequestorType.PROXY`: proxy authentication.
- `RequestorType.SERVER`: origin authentication.

When writing a custom authenticator, verify **requestor type, host, port, and scheme** so you never hand an origin password to a proxy or an unapproved host. Never return a default `PasswordAuthentication` for every requesting host.

**Important warning:** JDK `HttpClient` and `HttpURLConnection` enforce specific restrictions on Basic proxy authentication for HTTPS `CONNECT`; for instance, the JDK disables Basic tunneling schemes by default (`jdk.http.auth.tunneling.disabledSchemes`). Never blindly weaken those protective system properties just to "get through the proxy"; if a corporate proxy requires a restricted scheme, pick a compliant sender/client and test under security policy.

### 10.2. JDK or Apache?

- Choose JDK when proxy/auth policies fit JDK features and Apache-specific customizations are unneeded.
- Choose Apache HttpClient 5 when you need explicit multi-credential scoping, advanced proxy handling, pooling, route customization, and detailed observability.
- Never claim Apache is "more secure" by library name alone: TLS, credential scoping, redirects, and certificate trust determine security.

## 11. HTTP 401 and 407: Same Word "Authentication," Two Different Places

### 11.1. 401: Origin or Gateway Requests Authentication

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="shipment-service"
```

Checklist:

1. Are you calling the right endpoint URI, host, scheme, and port?
2. Are you using the right service account and auth mechanism?
3. Does the credential scope match the called origin?
4. Does the server expect Basic, Digest, Bearer, mTLS, or WS-Security?
5. Is an upstream gateway returning 401 before the SOAP endpoint?
6. Did the credential expire or rotate?
7. Did the client/proxy follow a redirect to another host, dropping auth context?

### 11.2. 407: Proxy Requests Authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-egress"
```

Checklist:

1. Is the client actually routing through that proxy?
2. Are proxy hostname and port right for the environment?
3. Is `BasicCredentialsProvider` scoped to the proxy, **not** the origin?
4. Is the proxy's auth scheme supported by your HTTP stack?
5. Are VPN, domain, Kerberos/NTLM, or explicit allowlists required?
6. Does the proxy permit `CONNECT` to the target host and port 443?
7. Does the HTTPS tunnel establish cleanly after proxy auth succeeds?

### 11.3. 403 Is Not Automatically a SOAP Fault

HTTP 403 may come from a proxy, WAF, API gateway, origin, or security middleware. It does not prove `@Endpoint` ever ran. Conversely, application authorization denial can appear inside a SOAP Fault **once the request reaches the SOAP stack** and policy permits.

Never classify every 401/403/407 as `SoapFaultClientException`; classify at the transport layer and inspect response content safely.

## 12. Bearer Tokens: How Do They Differ from HTTP Basic?

Some SOAP endpoints use OAuth 2.0 access tokens or short-lived HTTP tokens:

```http
Authorization: Bearer <redacted-access-token>
```

This is **HTTP bearer authentication**, distinct from `wsse:Security` in the SOAP Header. Bearer tokens expire; the client adapter must handle refresh, caching, scope/audience, and token rotation.

### 12.1. Never Put Tokens in `SOAPAction` or Body

Do not use:

```xml
<sh:GetShipmentStatusRequest>
  <sh:accessToken>...</sh:accessToken>
</sh:GetShipmentStatusRequest>
```

unless the contract **explicitly** defines such a field (and it has passed security review). A token sent in HTTP `Authorization` does **not** automatically populate a `@SoapHeader` or JAXB field.

### 12.2. Configuring Bearer Tokens at the Right Layer

Use an HTTP client request interceptor/hook that attaches `Authorization` **only for an approved origin** right before sending, pulling the current token from a thread-safe provider. In Apache HttpClient 5, builders support request interceptors, though you must check the target route when proxies or redirects are involved. Never install a global interceptor attaching Bearer tokens to every outbound request regardless of destination.

Safety rules:

- Send tokens only to HTTPS hosts on the allowlist.
- Never log tokens or place them in query parameters or exception messages.
- Refresh based on expiry with proper synchronization when multiple threads refresh concurrently.
- Never retry 401 infinitely; cap refreshes per policy.
- Never send an origin token to a proxy via `Proxy-Authorization`.
- Verify partner-required audience/scopes; never swap tokens between production and sandbox.

### 12.3. Preemptive Authentication

Basic/Digest can use challenge-response; some gateways require auth on the first request. Preemptive Basic sends the header without waiting for 401 and must be strictly scoped to the origin to avoid leaking credentials to the wrong host. For side-effecting SOAP POSTs, an HTTP auth challenge can cause the HTTP client to re-send the request; idempotency and side-effect handling still matter.

Never manually inject a global `Authorization` header across `WebServiceTemplate` as a blanket workaround when the HTTP client offers proper auth mechanisms and scoped credentials.

## 13. HTTP Digest, NTLM, Kerberos, and Enterprise Proxies

Not every environment uses Basic alone:

| Mechanism | When encountered | What to verify |
| --- | --- | --- |
| Digest | Some legacy SOAP services | Server challenge, nonce/realm, actual HTTP client support |
| NTLM | Legacy enterprise networks | Domain/workstation, client version, security policy |
| Kerberos/SPNEGO/Negotiate | Enterprise SSO integrations | Tickets, service principals, DNS/clock sync, client config |
| Bearer/OAuth 2.0 | Modern API gateways in front of SOAP | Access token issuer, expiry, scopes/audience |
| mTLS | Workload/client authentication | Client certificate/private key, trust, rotation |
| WS-Security | SOAP policy requiring signing/encryption/tokens | WSS4J, X.509 XML Signature, timestamp/replay |

`UsernamePasswordCredentials` **does not automatically enable NTLM or Kerberos**. Auth scheme configuration depends on Apache/JDK client details, challenges, and library versions. For legacy NTLM, Spring-WS docs note custom Apache HttpClient setups; verify security approval and migration needs instead of copying incompatible code.

Never use Digest as an excuse to skip TLS or hostname verification. For sensitive SOAP payloads, channel protection and message protection remain independent of the HTTP auth scheme.

## 14. HTTPS, Truststores, and Mutual TLS

HTTP authentication handles identity at the HTTP layer. **TLS** protects the channel and verifies the server certificate; **mTLS** adds a client certificate so the server authenticates the client during the TLS handshake.

### 14.1. Distinguishing Truststores and Keystores

- **Truststore**: CAs/certificates the client trusts to verify server or proxy TLS endpoints (depending on topology).
- **Keystore**: client certificate/private key proving the client's identity to the server in mTLS.
- **HTTP username/password**: separate secrets sent via HTTP auth, not stored inside the keystore.
- **WS-Security signing key**: may involve PKI, yet signs **SOAP XML**—not automatically identical to the TLS client key.

### 14.2. JDK `SSLContext` Creation Pattern

```java
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class ClientTlsContexts {

    public static SSLContext create(
            KeyStore clientIdentity,
            char[] keyPassword,
            KeyStore trustedCAs) throws Exception {

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientIdentity, keyPassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustedCAs);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
                kmf.getKeyManagers(),
                tmf.getTrustManagers(),
                new SecureRandom());

        return context;
    }
}
```

`clientIdentity` and `trustedCAs` are `KeyStore` instances loaded **from trusted, protected sources**; this code only creates `SSLContext` and does not yet wire it into an HTTP sender. For JDK, attach via `HttpClient.Builder.sslContext(context)` as in section 10. For Apache HttpClient 5, configure the TLS strategy/connection manager appropriate for your version.

### 14.3. Never "Trust All" Just to Make It Run

Dangerous anti-patterns:

- A `TrustManager` accepting every certificate.
- Disabling hostname verification.
- Skipping chain checks or trusting arbitrary self-signed certificates.
- Committing private keys or certificates into Git repositories.
- Passing key passwords in query parameters or logs.
- Sharing one identity certificate across all partners/tenants against policy.

If HTTPS fails due to certificates, fix the trust chain, hostname/SAN, certificate rotation, or environment policy. Never disable protection merely because the SOAP XML is valid.

## 15. Proxy `CONNECT` and Certificates Under TLS Inspection

An HTTPS request through an HTTP proxy normally uses `CONNECT`. Three notable cases:

1. **Transparent CONNECT tunnel**: the client establishes TLS directly with the origin and verifies the origin certificate.
2. **Approved corporate TLS-inspecting proxy**: the proxy terminates one TLS session and opens another to the origin; the client sees a chain issued by the proxy, requiring an approved trust policy.
3. **Proxy blocks CONNECT/target**: returns 403/407/502 at the proxy hop with no SOAP Fault.

When WS-Security XML signatures are required, a proxy altering the SOAP message after signing will break signature verification. Never assume TLS inspection preserves byte-identical SOAP payloads.

An **untrusted certificate** is not a **SOAP Fault**. The handshake may fail before ever reaching the application. Use safe TLS logging and proxy/server audit logs when diagnosing.

## 16. Timeouts: Connect, Pool Lease, Read, and Request Are Not the Same

| Timeout | Meaning | Symptom when set too low |
| --- | --- | --- |
| DNS/route (not always a single setter) | Address lookup, routing, and network path | Long waits or host errors |
| **Connection timeout** | Time to establish TCP/route/connection per client | Fails to connect or trips on slow proxy |
| **Pool acquisition/lease timeout** | Waiting for an available pooled connection | High traffic times out despite healthy server |
| **Read/response timeout** | Waiting for data/response after sending per HTTP client | Slow server processing or slow network |
| **Overall request deadline** | Total cap across the entire call per policy | Requires coordinating multiple timeouts and cancellation |

`HttpComponents5MessageSender` exposes `setConnectionTimeout(Duration)` and `setReadTimeout(Duration)`. `JdkHttpClientMessageSender` exposes `setConnectionTimeout(Duration)` and `setRequestTimeout(Duration)`; exact semantics do not necessarily match one-to-one. With a custom Apache client, pool lease/`connectionRequestTimeout` must be configured in the underlying `HttpClient`/`RequestConfig`.

### 16.1. Timeout Profile Example

```text
Connect timeout = 5s
Read/response timeout = 20s
Business operation SLA = 12s
Retry policy = 0 or bounded per operation
```

These numbers are **illustrative**, not a universal standard. If the business SLA is 12 seconds while the client waits on a 20-second read timeout and retries 3 times, total time breaches the SLA. Budget end-to-end across DNS, proxy `CONNECT`, TLS handshake, SOAP serialization, server processing, and retries/backoff.

### 16.2. Read Timeout Does Not Mean the Server Did Not Process

If `CreateShipment` commits to the database and the response drops, the client sees a read timeout. This is an **unknown outcome**; query status by request ID or retry with the same idempotency key per contract. Never mint a fresh request ID on every POST retry.

## 17. Connection Pooling, Keep-Alive, and Lifecycle

Apache HttpClient 5 provides connection pooling; `HttpComponents5MessageSender` offers `setMaxTotalConnections(int)` and related pool settings. Yet pooling does not help performance if sized too small, if connections leak, or if servers/proxies drop idle connections aggressively.

Metrics to monitor:

- Active / idle / pending connections.
- Pool exhaustion and lease wait times.
- TCP resets when reusing connections closed by proxies/servers.
- TLS handshake frequency, timeouts, and reconnects.
- Latency p50/p95/p99 split by origin, proxy, and operation.
- HTTP statuses 401/403/407/429/5xx (never logging `Authorization`).
- Retry counts and SOAP Fault/transport error counts.

### 17.1. HTTP Client Lifecycle

Creating and sharing a sender/template per policy across requests is far better than creating a new HTTP client per SOAP call. Still, pool/thread resources must close on application shutdown; use the sender/client's `DisposableBean`/bean lifecycle hooks properly.

Never close a shared `CloseableHttpClient` right after one request while continuing to use `WebServiceTemplate`. Equally, never leave clients/pools unmanaged across redeploys.

### 17.2. Concurrent Use Does Not Mean Mutating Configuration at Will

A statically configured `WebServiceTemplate`/HTTP client can serve concurrent requests, yet **mutating `sender.credentials` or `template.defaultUri` at runtime** is never a safe way to switch tenants. Isolate beans per partner/credential profile or use a verified, thread-safe per-request token provider scoped properly.

## 18. Credential Rotation and Secret Management

An enterprise integration may need to rotate:

- Service account Basic passwords.
- Proxy passwords or accounts.
- Bearer access/refresh tokens.
- mTLS client certificates/private keys.
- CAs/truststores when partners change chains.
- WS-Security signing certificates/aliases.

### 18.1. Rotation Procedure

1. Partner or corporate IT announces the rotation window and dual-credential overlap policy.
2. Secret manager publishes the new version with access control and auditing.
3. Application refreshes sender/credential providers cleanly or recreates client pools if required.
4. Run readiness/smoke tests against an appropriate endpoint without generating unintended transactions.
5. Watch HTTP 401/407, TLS failures, WS-Security Faults, and error rates.
6. Revoke the old secret once confirmed unused by any clients.
7. Maintain a controlled rollback path during transition; never emit plaintext passwords in logs or artifacts.

### 18.2. Updating a Secret Once Does Not Instantly Update Active Connections

If an underlying client caches credentials, keeps connections alive, or reuses TLS sessions, the secret manager returning a new secret **may not** automatically update already-initialized connection pools/senders. Understand client lifecycle and rotate via a safe dynamic provider or by spinning up a new client and draining the old one cleanly.

For Bearer tokens, guard against a "thundering herd" when hundreds of requests see an expired token at once; synchronize refreshes, apply expiry skew, and never retry infinitely.

### 18.3. Never Store Origin and Proxy Passwords in One Variable

`SOAP_PASSWORD` and `PROXY_PASSWORD` serve two separate boundaries. Sharing one secret widens the blast radius on compromise and complicates auditing and revocation.

## 19. Redirects, DNS, and Preventing Credential Leakage

A SOAP POST normally targets one fixed endpoint published in the WSDL. If an HTTP client automatically follows HTTP 301/302/307/308 to another host, risks include:

- Method/body conversion incompatible with the SOAP operation.
- Sending `Authorization` or Bearer tokens to an unexpected host.
- Crossing into a different proxy/bypass route.
- Hostname changes breaking TLS certificate verification.
- Duplicate side effects if the request is replayed.

**Recommendation:** never auto-follow cross-origin redirects on SOAP POSTs unless contract/gateway policies explicitly require it with an allowlist and tests. The Apache builder in section 8 demonstrated `disableRedirectHandling()`.

### 19.1. DNS Is Also Inside the Trust Boundary

If service URIs can be influenced by user input, attackers can turn the app into an SSRF client hitting intranet or cloud metadata endpoints. Restrict destinations via admin-controlled configuration, allowlist scheme/host/port, and validate real routing (DNS rebinding/proxy behavior) against your threat model.

`WebServiceTemplate.sendAndReceive(uri, ...)` must never accept arbitrary URIs from a SOAP payload or HTTP request without validation and destination policy enforcement.

## 20. A SOAP Fault Is Not an HTTP Authentication Error

A returned SOAP 1.1 Fault looks like:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid shipment request</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

This is a **SOAP protocol/application error**. HTTP 401 or 407 may carry only HTML/text or an empty body from a gateway/proxy. A TLS handshake failure has no HTTP response at all. Never try to parse them as SOAP Faults.

### 20.1. Client Exception Taxonomy

| Received | Classification | Remediation direction |
| --- | --- | --- |
| SOAP Fault `Client/Sender` | SOAP contract/business/security depending on detail | Inspect Fault code/reason/detail per WSDL |
| SOAP Fault `Server/Receiver` | Server-side SOAP processing failure | Check retry policy and idempotency |
| HTTP 401 | Origin/gateway authentication | Check service credentials, challenge/realm, scope |
| HTTP 403 | Origin/gateway/proxy policy | Check authorization, allowlist, and responding hop |
| HTTP 407 | Proxy authentication | Check proxy credentials and route |
| TLS handshake error | Transport/certificate | Check truststore, hostname, mTLS |
| Connect/read timeout | Transport/unknown outcome | Backoff, status query/idempotency for commands |
| HTTP 429/503 | Rate limit/availability | Bounded retries per SLA/policy; never assume safe by default |

Spring-WS `WebServiceTemplate` uses a Fault resolver for SOAP messages and transport exceptions for HTTP/I/O errors; exact exceptions depend on the sender. Never write `catch (Exception e) { return null; }` turning every failure into "no data."

## 21. Distinguishing SOAP Client Authentication from Server Authorization

A client sending HTTP credentials proves only one layer of identity at the gateway. The server may still enforce:

- Schema validation against XSD.
- Routing by payload QName and `SOAPAction`/binding policy.
- WS-Security signature/timestamp/token verification.
- Authorization on the caller's `accountId`/`shipmentId`.
- Business policies and state transitions.
- Idempotency, transactions, and SOAP Fault mapping.

In multi-tenant environments, **never treat an `accountId` in the SOAP Body or a custom `TenantCode` header as authenticated identity**. Map HTTP auth providers, TLS certificate identities, or WS-Security principals into a trusted security context per policy, then let authorization decide permissions.

## 22. Logging and Observability Without Leaking Secrets

Illustrative log entry:

```text
partner=shipment-provider
operation=GetShipmentStatus
route=via-proxy
httpStatus=407
errorCategory=PROXY_AUTH
correlationId=CORR-1042
durationMs=153
```

What must **never be logged by default**:

- `Authorization`, `Proxy-Authorization`, bearer/refresh tokens.
- Basic passwords and HTTP challenge credential data.
- Full SOAP Headers carrying WS-Security `UsernameToken` or signatures.
- Private keys, keystore passwords, secret-manager values.
- Full SOAP Bodies containing customer data.
- Credential provider `toString()` or raw HTTP request debug dumps.

### 22.1. Metrics That Separate Failure Modes

Example metrics:

```text
soap_client_requests_total{partner="shipment",operation="GetStatus"}
soap_http_responses_total{origin="shipment",status="401"}
soap_proxy_auth_failures_total{proxy="corp-egress"}
soap_tls_handshake_failures_total{partner="shipment"}
soap_faults_total{partner="shipment",faultCode="Client"}
soap_client_timeouts_total{partner="shipment",stage="read"}
soap_connection_pool_pending{partner="shipment"}
```

These are **custom-designed metric names**, not built-in Spring-WS defaults. Never place passwords, request IDs, or high-cardinality shipment IDs into metric labels.

To troubleshoot 401/407, you may enable HTTP wire logs briefly in a controlled environment **only after guaranteeing redaction of secrets, auth headers, and sensitive bodies**. Disable promptly and purge logs per retention policy.

## 23. Testing: SOAP Mocks Are Not Enough to Prove HTTP Auth

Spring-WS provides `MockWebServiceServer` to verify payloads, `SOAPAction`, and SOAP responses in `WebServiceTemplate`. Yet this mock **never opens a real HTTP CONNECT proxy**, never validates mTLS, and never exercises real Apache/JDK credential challenges.

### 23.1. Layered Test Matrix

| Test | Tool / setup | Required evidence |
| --- | --- | --- |
| SOAP XML/WSDL | `MockWebServiceServer`, XML-aware matchers | Body matches QName and `SOAPAction` |
| Basic origin 401→authenticated | Embedded HTTP server/gateway sandbox | Scope matches; SOAP response received |
| Origin wrong credentials | Embedded origin | Classified as 401; business endpoint never invoked |
| Proxy 407→authenticated | Local authenticated proxy test fixture | Proxy credentials used right; origin password not leaked |
| Proxy bypass | Route-observing test proxy | Bypassed hosts truly go direct per policy |
| HTTPS CONNECT | Local/provisioned proxy + TLS origin | Tunnel and TLS hostname/chain verified |
| mTLS handshake | TLS test server demanding client cert | Valid cert succeeds; bad cert rejected |
| WS-Security signature | SOAP integration test | Signature/timestamp/token meet policy |
| HTTP 403 gateway | Gateway fixture | HTML response never parsed as SOAP Fault |
| HTTP 307 redirect | Test redirect to another host | Origin credentials never sent to untrusted host |
| Timeout after commit | Controlled server + DB fixture | Client creates no duplicates on retry |
| Token rotation | Fake token issuer/secret provider | Refreshes on time without spam or wrong audience |
| Connection pooling | Load test monitoring pool | No starvation/leaks; concurrency bounded |
| .NET/ESB interoperability | Live client/partner sandbox | HTTP auth, WSDL, `SOAPAction`, Faults, security compatible |

### 23.2. Testing With and Without a Proxy

When running hands-on exercises, stand up an **authorized local test proxy**; never use live corporate proxies or production credentials.

Cases to test:

1. Valid proxy host/port, valid proxy creds, valid origin creds: valid SOAP response.
2. Wrong proxy creds, valid origin creds: 407, no SOAP response.
3. Valid proxy creds, wrong origin creds: 401 from origin/gateway.
4. Proxy rejects `CONNECT`: transport error, inspect status/source.
5. Endpoint URI host differs from credential scope: client never sends origin password to wrong host.
6. HTTP redirect to host outside allowlist: no credentials sent, clear error raised.
7. Untrusted TLS certificate: handshake fails, certificate validation never disabled.
8. HTTP 200 carrying a SOAP Fault or `REJECTED` SOAP status: classified at SOAP/business layer, not as an auth error.

### 23.3. Test Configuration, Not Just Method Calls

A unit test constructing a `WebServiceTemplate` without sending a request **does not prove**:

- `BasicCredentialsProvider` picks the right scope on challenge.
- The proxy—not the origin—receives `Proxy-Authorization`.
- The HTTP client refuses to send Bearer tokens to redirect targets.
- The right mTLS certificate alias is chosen.
- HTTP 401/407 map to the right exception categories.

Use a test harness that captures HTTP headers **sanitized before storage** or asserts in memory without printing secrets. Clear sensitive test fixtures afterward per policy.

## 24. Common Troubleshooting Scenarios

| Symptom | Common cause | What to inspect |
| --- | --- | --- |
| HTTP 401 despite valid username/password | Scope mismatch, wrong realm/auth scheme, rotated password | Inspect challenge and origin scope |
| HTTP 407 | Wrong or missing proxy credentials | Inspect `CONNECT`, `Proxy-Authenticate`, and proxy scope |
| HTTPS via proxy returns 403 | Proxy blocks `CONNECT`/destination policy | Check origin/port allowlist and proxy audit logs |
| `SSLHandshakeException` | CA chain, SAN/hostname, mTLS key/cert, TLS policy | Inspect certificate chain and trust/key config |
| `SocketTimeoutException` | Slow server, proxy stall, read timeout | Measure connect/TLS/response phases |
| Pool timeout while server is healthy | Pool exhausted or connection leak | Check active/leased/pending metrics |
| SOAP `MustUnderstand` Fault | Required SOAP header unhandled | Inspect SOAP headers/policy, not HTTP passwords |
| SOAP `Client/Sender` Fault | Bad XML/QName/XSD or SOAP input | Inspect WSDL/XSD/Fault detail |
| `Proxy-Authorization` reaches origin | Header injected at wrong layer/route | Remove manual header injection; use HTTP proxy auth APIs |
| Token appears in logs | HTTP wire debug or exception dump | Redact, revoke, and rotate if exposed |
| Works direct, fails via proxy | `CONNECT`, proxy auth, TLS inspection, header policy | Test each hop independently |
| Fails only after idle period | Stale pooled connection, proxy keep-alive | Connection eviction/TTL and safe retries |
| Fails only on CI | Proxy env/`NO_PROXY`, truststore, DNS, secret injection | Compare effective config without exposing secrets |

### 24.1. When to Escalate to the Partner or Infrastructure Team?

Once configuration and local tests are verified yet 401/407/TLS errors persist, gather safe evidence:

- Timestamps and correlation IDs.
- Endpoint hostname/port, proxy hostname/port, and route.
- Observed HTTP status codes and authentication scheme names.
- Public certificate issuer, subject/SAN, validity dates, and fingerprint per policy.
- Error category names—never passwords or tokens.
- Environment, Spring-WS/HTTP client versions, and a reproducible test case.

Never send raw `Authorization` headers, private keys, or tokens when asking for troubleshooting help.

## 25. Choosing a Design by Complexity

```mermaid
flowchart TD
    A[SOAP client needs HTTP] --> B{Complex auth/proxy/pooling?}
    B -->|No| C[Basic or JDK sender]
    B -->|Yes| D{Need custom Apache routing + scopes?}
    D -->|No| E[JdkHttpClientMessageSender if policy fits]
    D -->|Yes| F[HttpComponents5ClientFactory + SimpleHttpComponents5MessageSender]
    C --> G[HTTPS + contract tests]
    E --> G
    F --> G
    G --> H[Auth 401/407, TLS, Fault, and timeout integration tests]
    H --> I[Metrics, rotation, retry/idempotency]
```

Never pick a message sender solely because it exposes a "timeout" setter while ignoring separate proxy/origin passwords. Equally, do not build an overly intricate proxy/connection manager if a straightforward `JdkHttpClientMessageSender` satisfies policy and passes full tests.

## 26. Anti-Patterns to Avoid

### 26.1. Treating `@SoapHeader` as the Place for HTTP Basic

Wrong layer: `@SoapHeader` handles SOAP Headers, whereas `Authorization` belongs to HTTP transport.

**Fix:** configure the HTTP client/message sender.

### 26.2. Using a Global-Scope Credential

A service password can leak to a proxy or another origin if auth caching, redirects, or routing are left unchecked.

**Fix:** scope by scheme/host/port, isolate proxy vs. origin, and disable unapproved redirects.

### 26.3. Hiding Passwords in the URI

URIs and logs expose the secret, alongside parsing, encoding, and client-compatibility pitfalls.

**Fix:** secret manager + credentials provider.

### 26.4. Disabling TLS Verification to Bypass Certificate Errors

Accepts spoofed servers and leaks HTTP Basic/Bearer credentials or SOAP payloads.

**Fix:** fix truststores, keystores, hostnames, and certificate rotation.

### 26.5. Treating 407 as a Business SOAP Error

The request likely never reached the origin and has no SOAP Envelope in the response.

**Fix:** diagnose proxy authentication at the transport layer.

### 26.6. Enabling Auto-Retry on POST Without Idempotency

Creates duplicate shipments or payments when a response drops after server commit.

**Fix:** idempotency keys, status queries, and per-operation retry policies.

### 26.7. Mutating Credentials on a Shared Template per Tenant

Concurrent requests can use the wrong account or send Tenant A's credentials to Tenant B's origin.

**Fix:** isolate senders/templates per credential profile or use a thoroughly verified thread-safe request-scoped auth context.

### 26.8. Enabling Wire Logging That Captures `Authorization`/`Proxy-Authorization`

Credentials land in log aggregators, support tickets, or CI artifacts.

**Fix:** redact headers, restrict access, and time-box debug logging.

### 26.9. Assuming HTTPS Means mTLS

Standard HTTPS verifies the server certificate. mTLS occurs only when the server demands a client certificate and the client presents a valid one during the TLS handshake.

**Fix:** test against a TLS server requiring client certificates; verify key aliases and trust chains.

### 26.10. Configuring SOAP Security and Neglecting HTTP Authentication

A partner can require both Basic at the gateway and WS-Security signatures inside the SOAP message.

**Fix:** read the full WSDL/policy, configure each layer, and test each failure mode.

## 27. Recommended Implementation Workflow

1. **Read the integration contract**: WSDL/XSD, SOAP 1.1/1.2 binding, `SOAPAction`, endpoint URI, and security policy.
2. **Survey the network path**: direct vs. proxy, `CONNECT`, hostname/port allowlists, TLS inspection, DNS/routing.
3. **Map auth per layer**: origin Basic/Bearer/NTLM/Kerberos, proxy auth, TLS/mTLS, and WS-Security.
4. **Separate secrets**: isolate origin credentials, proxy credentials, private keys, and truststores via a secret provider.
5. **Select the message sender**: JDK or Apache HttpClient 5 based on requirements and Spring-WS version.
6. **Configure scopes**: define origin and proxy explicitly; govern redirects and bypass rules.
7. **Configure TLS**: enforce hostname verification, server chains, client certificates, and rotation policies.
8. **Configure timeouts/pools**: size to SLAs and origin/proxy capacity.
9. **Configure `WebServiceTemplate`**: default URI, sender, JAXB/OXM, `SOAPAction`, client interceptors.
10. **Write contract tests**: request/response QNames, Faults, WSDL/XSD, and XML security.
11. **Write HTTP integration tests**: 401/403/407, `CONNECT`, proxy bypass, TLS/mTLS, redirects, and token rotation.
12. **Design error/retry handling**: separate transport, SOAP Faults, business rejections, and unknown outcomes; enforce idempotency on commands.
13. **Deploy and observe**: per-partner/proxy metrics, alerts, safe logs, and incident runbooks.
14. **Run partner interoperability tests**: Java/JAXB, .NET/ESB, security schemes, and certificate renewal.

## 28. Hands-On Exercises

### Exercise 1 — Identify Authentication Layers

Given a SOAP request with HTTP Basic, an mTLS certificate, and a WS-Security signature, classify what lives at HTTP, TLS, and SOAP. Explain why passing one layer does not replace authorization on `shipmentId`.

### Exercise 2 — Running Basic with Scoped Credentials

Use `HttpComponents5MessageSender` to call an HTTPS test origin issuing a Basic challenge. Configure `new AuthScope(origin)` and `UsernamePasswordCredentials`. Test valid/invalid passwords and matching/non-matching origin hosts, verifying the client never sends the service password to another host.

### Exercise 3 — Adding an Authenticated Proxy

Stand up a local HTTP `CONNECT` test proxy requiring Basic authentication. Use `HttpComponents5ClientFactory.withDefaults()` and two `AuthScope` entries as in section 8. Test bad proxy credentials vs. bad origin credentials, proving one produces 407 and the other produces 401.

### Exercise 4 — `JdkHttpClientMessageSender` and `ProxySelector`

Configure JDK `HttpClient` through an unauthenticated proxy with `ProxySelector`, a connect timeout, and redirects disabled. Next, add a test for an authenticated proxy; observe JDK tunnel auth scheme restrictions and evaluate whether to adopt Apache HttpClient 5.

### Exercise 5 — mTLS and Certificate Rotation

Start an HTTPS test server requiring client certificates. Create dedicated test truststores and keystores, wiring `SSLContext` into `JdkHttpClientMessageSender`. Test valid, expired, and untrusted-chain certs without disabling hostname verification.

### Exercise 6 — Bearer Tokens and Redirects

Build a token provider with expiry and refresh. Attach the token in HTTP `Authorization` for the approved origin only, reject redirects to other hosts, and simulate concurrent threads hitting token expiration together. Keep tokens out of logs and metrics.

### Exercise 7 — Retrying After Timeout

Build a `CreateShipment(requestId)` operation where the server commits and closes the socket before replying. When the client times out, ensure it does not generate a new request ID; query status by idempotency key or retry per policy without creating duplicate shipments.

### Exercise 8 — Operations Runbook

Write a runbook for HTTP 401, 407, TLS handshake failures, SOAP `MustUnderstand` Faults, and read timeouts. Identify the owner for each (partner/proxy/PKI/dev), safe diagnostic artifacts, and recovery actions.

## 29. Pre-Release Checklist

- [ ] Endpoint URI, WSDL/XSD, `SOAPAction`, and SOAP version verified against the published contract.
- [ ] Direct/proxy/`CONNECT`/mTLS network topology documented per environment.
- [ ] Origin authentication and proxy authentication use **two distinct credential sets**.
- [ ] Credential scopes pinned to scheme/host/port; `ANY` never used carelessly.
- [ ] No passwords or tokens in URIs, source code, plain config files, or logs.
- [ ] Basic/Bearer sent only to trusted HTTPS origins; TLS hostname verification intact.
- [ ] If proxy auth uses Basic, client–proxy leg security evaluated.
- [ ] Sender matches Spring-WS/JDK/Apache HttpClient versions without mixing Apache 4/5.
- [ ] `HttpComponents5ClientFactory.withDefaults()` or equivalent handles SOAP/HTTP headers cleanly.
- [ ] Proxy routing/bypass and HTTP redirect policies tested end-to-end.
- [ ] TLS truststores/keystores, mTLS client certs, and rotation managed explicitly.
- [ ] WS-Security signatures/tokens/timestamps handled at the SOAP security stack, distinct from HTTP Basic.
- [ ] Connect/read/pool acquisition timeouts balanced against SLAs.
- [ ] HTTP 401, 403, 407, TLS errors, SOAP Faults, and business rejections classified separately.
- [ ] Retries never create duplicate side effects; commands support idempotency/status lookup.
- [ ] Credentials and tokens rotate without unsynchronized mutation of shared senders.
- [ ] No `Authorization`/`Proxy-Authorization`/WS-Security tokens written to wire logs.
- [ ] Integration tests run against real or harnessed authenticated origin and proxy.
- [ ] Tests cover TLS/mTLS, certificate chains, redirects, proxy denial, and connection pooling.
- [ ] Java/JAXB and partner stack interoperability tested where required by contract.
- [ ] Metrics, alerts, runbooks, and owners assigned for proxies, secrets, and certificates.

## 30. Reference Documentation

- [Spring Web Services 4.1 — Reference, Using Spring-WS on the Client](https://docs.spring.io/spring-ws/docs/4.1.4-SNAPSHOT/reference/html/): `WebServiceTemplate`, message senders, and client configuration.
- [Spring-WS 4.1 — HttpComponents5MessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html): `setCredentials`, `setAuthScope`, timeouts, and pooling.
- [Spring-WS 4.1 — HttpComponents5ClientFactory API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5ClientFactory.html): `withDefaults`, custom builders, credentials, and HTTP client configuration.
- [Spring-WS 4.1 — SimpleHttpComponents5MessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/SimpleHttpComponents5MessageSender.html): accepting preconfigured Apache HttpClient 5 or client factories.
- [Spring-WS 4.1 — JdkHttpClientMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/JdkHttpClientMessageSender.html): Java `HttpClient`, connect/request timeouts.
- [Apache HttpClient 5 — AuthScope API](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/auth/AuthScope.html): scoping credentials by host/scheme/port.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Authorization`, `Proxy-Authorization`, 401/403/407 statuses, and authentication challenges.
- [IETF RFC 7617 — Basic HTTP Authentication](https://www.rfc-editor.org/rfc/rfc7617): Basic format and security limitations.
- [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens in HTTP.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, access-controlling, and rotating secrets.

Verify against your **exact running versions** of Spring-WS, Spring Framework, JDK, Apache HttpClient, and proxy config. Examples use Java 17+ and Spring-WS 4.1-style APIs for illustration; they do not imply every environment behaves identically or skips real security-policy testing.

## 31. Summary

**HTTP and proxy authentication in a Spring-WS client belong to the transport layer, not JAXB or the SOAP Body.** `WebServiceTemplate` sends SOAP messages through a `WebServiceMessageSender`; the underlying HTTP client manages `Authorization`, `Proxy-Authorization`, routing, `CONNECT`, timeouts, TLS/mTLS, and connection pooling.

For resilient enterprise integrations, **separate origin and proxy credentials, scope them by host/port/scheme, manage secrets safely, enforce TLS verification, and test the real transport path**. HTTP 401/407 is not a SOAP Fault; TLS handshake failures occur before SOAP; timeouts never prove business logic did not commit. When the contract also demands WS-Security, signatures, timestamps, and certificates in the SOAP Header must be handled separately and tested alongside XSD/WSDL, JAXB clients, and security policies.

A sound configuration does more than "call the SOAP service"—it **never leaks secrets, honors proxy policies, classifies failures cleanly, supports credential rotation, and avoids duplicate transactions on retry**.
