# HTTPS, Server Identity, and Data Protection in Transit

## Objectives and Scope

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson explains how HTTPS protects an API interaction, how a client knows which server it is talking to, and why transport encryption does not replace authentication or business authorization.

The module focuses on REST API design based on resources, URIs, HTTP methods, and HTTP status codes, along with clear data contracts. HTTPS is the protection layer for that information when traveling between TLS endpoints. It works alongside caching, idempotency, OpenAPI, error handling, and testing; it does not perform those responsibilities on its own. Implementation examples are framed in Java/Spring or equivalent technologies.

After this lesson, you will be able to:

- Distinguish confidentiality, integrity, and server authentication in HTTPS.
- Explain the roles of certificates, private keys, CAs, trust chains, and hostname verification.
- Recognize which data is protected on a TLS hop and which data remains outside that guarantee.
- Read boundaries accurately when TLS terminates at a gateway, proxy, or application.
- Distinguish TLS errors from HTTP error responses and choose Java integration patterns that preserve server identity verification.

## 1. What Does HTTPS Protect?

### 1.1. HTTP and HTTPS Keep the Same Application Semantics

An HTTPS request still has a method, target, headers, and content. Responses still have a status code, headers, and content according to the API contract.

Semantic example:

```http
POST /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"items":[{"productId":"prd-10","quantity":2}]}
```

This message is condensed to show application data and does not depict full wire framing. Under HTTPS, the corresponding HTTP bytes travel inside TLS protection rather than appearing as plaintext HTTP on that network hop.

HTTP/1.1 and HTTP/2 typically use TLS over TCP for HTTPS. HTTP/3 uses QUIC with TLS integrated into its security establishment mechanism. Therefore, do not define HTTPS solely via a mandatory diagram of "HTTP over TLS over TCP" for every version.

The `https` scheme is not an HTTP version and does not itself tell you whether the payload is JSON.

### 1.2. Three Core Guarantees

| Guarantee | Meaning When Properly Established and Verified |
| --- | --- |
| Confidentiality | Network observers lacking appropriate keys cannot directly read application content on the protected hop |
| Integrity | Modification or tampering of data on the transport hop is detected by TLS cryptographic mechanisms |
| Server authentication | The client verifies that the peer holds an identity matching the expected target and proves possession of the corresponding key |

All three guarantees work together. An "encrypted" connection that accepts any certificate and any hostname no longer guarantees the client is sending data to the intended server. An intermediary could establish its own encrypted connection with the client if the client skips identity verification.

TLS can also authenticate the client via certificates in mutual TLS (mTLS), though that does not happen automatically on every HTTPS request.

### 1.3. TLS Protects a Specific Boundary

```text
HTTP client  ===== protected TLS hop =====  TLS peer
```

Both TLS endpoints still read the data after decryption. If the TLS peer is a gateway, the gateway can see the request, including headers and body. HTTPS does not hide content from the component terminating TLS.

Protection guarantees must be understood along the actual network path, not solely from seeing a URL start with `https://`.

## 2. Server Identity Starts with the Target the Client Intends to Call

### 2.1. The Host in the URL Is the Identity to Verify

Suppose the client calls:

```text
https://api.example.test:8443/orders/ord-123
```

The client must verify a server identity matching the host `api.example.test`. Port `8443` specifies where to connect, yet does not become part of the DNS name matched in the certificate. Path and query are not the server hostname either.

| Component | Role Related to HTTPS |
| --- | --- |
| Scheme `https` | Requires protected access via HTTPS |
| Host `api.example.test` | Target identity the client must match |
| Port `8443` | Designated connection port |
| Path `/orders/ord-123` | HTTP target after the connection is established |

HTTPS can be served on ports other than `443` when infrastructure is configured accordingly. Conversely, putting port `443` into an `http` URL does not turn the request into HTTPS.

### 2.2. DNS Does Not Replace Certificate Verification

DNS helps locate connection addresses for a hostname. IP addresses can change, one host can lead to multiple instances, and many hosts can share a single IP.

Successfully connecting to an IP does not prove it is a valid server for `api.example.test`. The client still must verify the peer's certificate and cryptographic proof against the expected identity.

Similarly, two hostnames pointing to one IP do not mean a certificate for the first hostname is valid for the second. The identity to verify is the one in the URL, not a name inferred from reverse DNS.

### 2.3. SNI, Certificates, and Host Are Not the Same Thing

SNI (Server Name Indication) lets the client indicate the server name during TLS setup so infrastructure can select the right configuration or certificate. This is useful when multiple domains share one connection endpoint.

Once the TLS channel is up, the HTTP request carries the target authority via `Host` in HTTP/1.1 or the corresponding mechanism in other HTTP versions.

The three parts have distinct roles:

- The target name in the URL anchors the identity the client expects.
- SNI helps select the virtual host or certificate during TLS setup.
- HTTP `Host` or authority participates in routing the request at the HTTP layer.

SNI is not proof of identity. The client still must verify the returned certificate. Changing the `Host` header alone will also not fix a hostname verification failure, because TLS verification happens before normal HTTP request handling.

## 3. Certificates, Keys, and Trust Chains

### 3.1. Certificates Are Not Private Keys

A server certificate contains information such as public key, declared identities, validity period, issuer, and the issuer's signature per certificate structure.

The corresponding **private key** must be protected by the server. During certificate-authenticated TLS setup, the peer must prove it can use the matching key; simply sending a copy of a public certificate is not enough to impersonate the server.

| Component | Secret? | Role |
| --- | --- | --- |
| Certificate | Not secret in the way a private key is secret | Binds a public key to identities and attributes signed by the issuer |
| Public key | No | Participates in verifying cryptographic proof under TLS mechanisms |
| Private key | Yes | Allows the endpoint to prove authority over the corresponding identity |
| Session protection keys | Yes | Protect data transmitted during the session per negotiated algorithms |

Avoid explaining HTTPS simply as "using the certificate's public key to encrypt the entire JSON." TLS establishes key material and traffic protection keys according to protocol version, key exchange mechanism, and negotiated ciphers.

### 3.2. CAs and Trust Anchors

A CA (Certificate Authority) signs certificates according to its policies. The client trusts a configured set of trust anchors, then verifies the signature chain and related constraints.

A common chain:

```text
Server certificate
        ↓ issued by
Intermediate CA
        ↓ issued by
Root CA trusted by client
```

The server normally must supply its server certificate and necessary intermediates. The trusted root must come from the client's trust configuration; a client should not trust a root certificate merely because the server sent it along.

An endpoint missing an intermediate may work for some clients that already cached supporting data while failing for others. Therefore, check the chain actually served over the wire, not just certificate files sitting on the server.

### 3.3. Trusting a CA Does Not Mean Trusting Every Target

Even if a chain leads to a trusted CA, the certificate must still match the host the client is calling and satisfy applicable constraints.

For instance, a valid certificate for `billing.example.test` is not valid for `api.example.test`. CA trust and hostname verification are complementary conditions, not interchangeable alternatives.

A trusted certificate also does not prove everything on a website is accurate, every request is authorized, or the organization behind it underwent comprehensive vetting. Identity semantics and verification level depend on certificate type and issuance policy; clients still must call their intended service address.

## 4. What Must the Client Verify?

### 4.1. Key Conditions

| Condition | Question to Answer |
| --- | --- |
| Trust chain | Do signatures and chain lead to a trust anchor accepted by the client? |
| Identity | Does the certificate match the expected hostname or IP address? |
| Validity period | Is the certificate within its validity window according to the clock in use? |
| Purpose and constraints | Are the certificate, key, and chain permitted for the server role under policy? |
| Key proof | Did the peer complete cryptographic proof matching the key and handshake? |
| Protocol policy | Did both sides agree on a TLS mechanism permitted by configuration? |

Revocation checking and additional policies depend on the capabilities, configuration, and policies of the HTTP/TLS stack. Do not promise that every client queries the CA for every certificate on every request.

A connection may proceed only when all mandatory stack and policy checks pass. When verification fails, proper behavior is to abort rather than sending business data over an unverified channel.

### 4.2. Subject Alternative Name and Hostname Verification

The expected DNS name or IP is matched against appropriate entries in Subject Alternative Name (SAN) under protocol and library verification rules.

Examples:

| Identity in Certificate | Target URL | Expected Name-Match Outcome |
| --- | --- | --- |
| DNS `api.example.test` | `https://api.example.test/orders` | Name can match; remaining checks still required |
| DNS `api.example.test` | `https://admin.example.test/orders` | Name mismatch |
| DNS `api.example.test` | `https://192.0.2.10/orders` | Does not match automatically just because that IP serves this host |
| IP `192.0.2.10` | `https://192.0.2.10/orders` | Requires matching IP-type SAN plus remaining checks |

Do not read only the Common Name shown in a UI and assume the certificate works for every client. SAN and identity verification rules are what must be configured properly for the target.

With standard DNS wildcards, `*.example.test` can match a single label like `api.example.test`; do not assume it matches `example.test` or `v1.api.example.test`. Do not use wildcards as a shortcut to avoid proper service identity design.

### 4.3. Validity Period and Clocks

Certificates have start and expiration timestamps. Clock skew can make a certificate appear not yet valid or already expired. Renewing a certificate requires serving the new certificate and matching chain—not merely placing a new file on disk while processes keep using the old one.

Reused connections do not mean every request performs a fresh handshake. When verifying certificate rotation, test new connections or sessions actually used rather than repeating requests over one stale pooled connection and assuming every client picked up the new config.

## 5. Flow of Establishing an HTTPS Interaction

The diagram below depicts the conceptual flow of a certificate-authenticated connection, not every message of every TLS version or session-resumption flow:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS
    participant S as TLS peer
    C->>D: Look up address for api.example.test
    D-->>C: Connection address
    C->>S: Connect and negotiate TLS
    S-->>C: Parameters, certificate, and authentication proof
    Note over C: Verify trust, name, validity, and policy
    C->>S: Complete protected channel setup
    C->>S: Protected HTTP request
    S-->>C: Protected HTTP response
```

Steps to understand:

1. The client has a valid target URI and expected server identity.
2. Both sides connect and negotiate supported parameters.
3. The client verifies identity and mandatory TLS conditions.
4. Both sides possess key material to protect exchanges for the session.
5. HTTP requests and responses flow through that channel.

In this core flow, if verification fails, the client stops instead of continuing to send credentials or business payloads by disabling verification. Retries must never silently downgrade from HTTPS to HTTP.

When connections are reused, multiple requests can share the same channel. HTTPS does not mean every request fetches a new certificate, opens a new connection, or uses a new server private key.

## 6. What Data Is Protected vs. Still Observable?

### 6.1. HTTP Content Inside the Encrypted Hop

| Information | Can a Network Observer on the TLS Hop Read It Directly Like Plaintext HTTP? |
| --- | --- |
| Methods like `POST` | No, while inside the TLS-protected HTTP exchange |
| Path `/orders/ord-123` | No, on that TLS hop |
| Query string | No, on that TLS hop |
| `Authorization`, `Cookie`, `Host` headers or corresponding HTTP metadata | No, on that TLS hop |
| Request body and response body | No, on that TLS hop |
| Status code and response headers | No, on that TLS hop |

This does not mean the endpoints cannot see the data. The client, TLS terminator, and processing application see plaintext at their respective boundaries.

Fragments in URLs are not sent in normal HTTP request targets. Using HTTPS does not put fragments onto the wire; client code may still explicitly transmit values taken from fragments by other means.

### 6.2. Network Metadata Does Not Disappear

Observers can still see IP addresses, transport ports, timestamps, connection counts, and traffic sizes. Hostnames or name-resolution details may also be observable depending on how DNS and connection setup are protected.

Therefore, never promise "HTTPS hides everything about which service a client connects to." Protecting HTTP contents and hiding all network metadata are two separate goals.

### 6.3. Queries Are Encrypted in Transit but Can Appear in Logs

Example:

```text
https://api.example.test/export?access_token=example-token
```

The query is protected over the HTTPS hop, yet the full URL may be logged by clients, gateways, access logs, or monitoring tools. Putting tokens in queries does not become acceptable simply because HTTPS is used.

Credentials should travel via contract-appropriate mechanisms and be handled properly at endpoints and in logs. Auth headers can also be logged by applications if logging is unguarded; changing where data sits does not solve all risks on its own.

### 6.4. Separating Transport Protection from Other Responsibilities

| What HTTPS Provides or Supports | Responsibilities Still Requiring Other Mechanisms |
| --- | --- |
| Protecting bytes on a TLS hop | Protecting databases, files, and logs at rest |
| Authenticating the server against expected identity | Authenticating end users |
| Detecting data tampering on the transport hop | Business input validation and handling |
| Optional client certificate auth when mTLS is configured | Deciding which resources a client may read or modify |
| Protecting requests across the network | Governing how caches store and reuse responses |

An invalid request payload can pass intact over HTTPS. An authenticated user can still attempt to read someone else's order; the server must enforce authorization on that order. HTTPS does not fix those business-layer flaws.

## 7. User Authentication, mTLS, and Authorization

### 7.1. Server TLS Does Not Identify Users for the Application

In ordinary HTTPS, the client verifies the server. The server may still need an access token, session, or other authentication mechanism to know who the user is.

```http
GET /orders/ord-123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

TLS protects the header on the wire. The server must still validate the token per its chosen scheme, establish the principal, and verify whether that principal has permission to read `ord-123`.

Having a valid HTTPS connection does not mean the request carries a valid application identity. That explains why a client can complete TLS and still receive `401` or `403` at the HTTP layer.

### 7.2. Mutual TLS Authenticates Both Sides via Certificates

In mutual TLS, commonly called **mTLS**, the server also requests and verifies a client certificate per configuration. Both sides may have to prove possession of their respective keys.

One use case is identifying services or workloads calling an internal API. Still:

- A client certificate may represent an application or machine rather than an end user.
- A valid client identity still needs mapping to business permissions.
- Issuance, rotation, and revocation of client certificates must be managed.
- mTLS does not encrypt data once decrypted and stored into databases or logs.

If a gateway terminates client mTLS and opens a fresh connection to the backend, the backend directly sees the peer of that new connection. Forwarding the original client identity requires a protected, trusted mechanism; a header filled in by any client cannot serve as proof of mTLS.

### 7.3. TLS Does Not Make Operations Idempotent

After a client sends an order-creation request, the connection may drop before the response arrives. Data was protected in transit, yet the business outcome remains uncertain from the client's viewpoint.

Resending `POST /orders` can create another order if the contract lacks proper deduplication. TLS does not replace idempotency keys, duplicate checks, or post-timeout status lookup.

That is the difference between protecting communication and guaranteeing execution semantics of an operation.

## 8. TLS Termination and Hops Behind a Gateway

### 8.1. An HTTPS URL Can Traverse Multiple Hops

Example:

```text
Client ===== TLS A =====> Gateway ----- HTTP -----> Spring application
```

Here:

- The client-to-gateway hop is protected by TLS.
- The gateway decrypts and can read the request.
- The gateway-to-application hop uses plaintext HTTP, not protected by TLS connection A.

The downstream hop running inside an internal network does not make it part of the earlier TLS hop. Security models must state each boundary and deployment network requirement clearly.

Another arrangement:

```text
Client ===== TLS A =====> Gateway ===== TLS B =====> Spring application
```

TLS A and TLS B are two independent connections. The gateway must verify the backend's identity for TLS B per configuration. The backend certificate may target an internal backend name; it need not be the public certificate the client sees on TLS A.

If TLS B uses mTLS, the application can authenticate the gateway at the TLS layer. That still differs from authenticating the end user calling through the gateway.

### 8.2. Re-Encryption Does Not Hide Data from the Terminator

The gateway decrypts TLS A before processing and forwarding over TLS B. Hence, "both hops are encrypted" does not mean the gateway cannot read the payload.

If the contract requires an intermediary not to see part of a payload, look into content-layer protection and corresponding key management. That is a different requirement from hop-by-hop TLS, and should not be assumed from HTTPS alone.

### 8.3. Public Scheme vs. Scheme Seen by the Application

The application may receive HTTP from a proxy while users connect via HTTPS. This affects generating `Location`, redirects, pagination links, or server URLs in API docs.

Infrastructure can pass original info via `Forwarded` or conventional headers like `X-Forwarded-Proto`. Applications must process them under trusted-proxy configuration rather than trusting arbitrary incoming headers.

In particular:

```http
X-Forwarded-Proto: https
```

does not encrypt the incoming connection. The header merely reports forwarded metadata under an infrastructure contract; actual transport protection depends on the connection hop and TLS setup.

In Java/Spring, terminating TLS at the application's connector or at a gateway is a deployment decision. REST logic and authorization must never assume wrong boundaries simply because the controller does not hold the certificate directly.

## 9. Calling HTTPS from Java and Managing Trust

### 9.1. Using an HTTP Client That Preserves Default TLS Verification

This example uses `java.net.http.HttpClient`, available since JDK 11. The `.test` domain is illustrative; in practice, use a real HTTPS target and matching certificate.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class HttpsApiClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/products/prd-10"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println(response.statusCode());
    }
}
```

The example does not install a trust-all manager and does not disable hostname verification. The client uses the default TLS mechanisms, identity checks, and trust configuration of the running Java environment.

Redirects are disabled in this example so the application can inspect the status and decide about the new target per contract. Timeouts bound waiting per the client API; hitting a timeout does not prove the business operation failed.

Applications must handle HTTP responses and transport exceptions separately. Never catch a TLS error and retry the same API over HTTP or with a certificate-skipping client.

### 9.2. Truststores and Keystores Serve Different Roles

| Role | Typical Contents | What Is It Used For? |
| --- | --- | --- |
| Truststore | Certificates or trust anchors accepted by policy | Determines which issuers or identities are trusted when verifying a peer |
| Identity store (often called keystore in Java configs) | Private key and matching certificate chain | Provides the identity of a server or an mTLS client |

A storage format like PKCS12 or JKS does not by itself determine whether it acts as a truststore or a private-key store. In Java, `KeyStore` can hold different entry types; inspect contents and usage configuration.

A Java HTTP client may use a different trust configuration from a browser or CLI tool on the same machine. A browser opening a URL does not prove a Java process inside a container has the required CA and intermediates.

### 9.3. Using an Internal CA

An internal service may use certificates issued by an organization's private CA. Proper integration involves:

1. Identifying the service identity and organization-approved CA.
2. Configuring appropriate trust material for the right client or environment.
3. Ensuring the server serves the necessary certificate chain.
4. Keeping hostname, validity period, and related constraints enabled.
5. Managing trust rotation and updates through system procedures.

Never download an arbitrary certificate from a failing endpoint and blindly treat it as trusted. Trust material must be verified via channels and procedures appropriate to the deployment environment.

In development, a managed dev CA can issue certificates for `localhost` or test service names and be trusted within the required scope. Certificates still must match the identity in the URL the client calls. Self-signed does not mean clients should automatically trust it.

Disabling verification globally may let an example bypass a configuration error, yet destroys the very guarantee this lesson teaches: ensuring the client talks to the intended server.

## 10. Do HTTP Redirects and HSTS Replace HTTPS from the Start?

### 10.1. Redirects Do Not Protect Data Already Sent Over HTTP

Suppose a client starts with:

```text
http://api.example.test/orders
```

and receives a redirect to HTTPS. Data already sent over the initial HTTP connection cannot be retroactively protected by TLS. API clients must use the HTTPS target from the very first request for protected interactions.

Even a redirect that preserves method and body does not erase the fact that the previous request traveled over an unprotected hop. Contracts must publish the right URI rather than expecting clients to probe HTTP and upgrade.

### 10.2. HSTS Is a Policy for Supporting User Agents

HSTS (HTTP Strict Transport Security) lets a server advertise a policy enforcing HTTPS for a host per that mechanism's rules.

Illustrative header:

```http
Strict-Transport-Security: max-age=31536000
```

`max-age` is in seconds. When received over a valid HTTPS connection, supporting user agents can remember and apply it to subsequent visits within that window.

Key distinctions:

- An HSTS header received over plaintext HTTP creates no trusted policy the way receiving it over valid HTTPS does.
- HSTS does not replace certificate or hostname verification.
- A client unaware of the policy is unprotected on an initial plaintext HTTP request merely because the server plans to return the header afterward.
- Do not assume every Java client or HTTP library enforces HSTS like a browser.
- When using `includeSubDomains`, scope covers subdomains under policy; advertise it only when deployment satisfies that scope.

HSTS is a coordinating mechanism at the HTTP usage layer. It does not turn a plaintext backend hop into TLS and does not replace proper certificate setup at the terminator.

## 11. Distinguishing Connection Errors, TLS Errors, and HTTP Errors

| Observation | Layer to Inspect First | Example Causes |
| --- | --- | --- |
| Cannot connect or connection refused | Network, address, port, and listening service | Wrong port, no listener, or unreachable network path |
| Handshake fails to complete | TLS | No mutually permitted cipher/version, certificate issue, or unmet client-certificate requirement |
| Trust-path building failure | Certificate verification | Missing intermediate, unconfigured trust anchor, or invalid chain |
| Hostname error | Identity verification | URL hostname does not match certificate SANs |
| Validity period error | Certificate and clock | Expired or not-yet-valid certificate, or skewed system clock |
| `401` after TLS succeeds | HTTP or application authentication | Missing or rejected credentials per contract |
| `403` received | Access policy of responding component | Principal lacks permissions or blocked by policy |
| `502` from gateway | Gateway and upstream hop | Possible connection or TLS error toward backend, not necessarily TLS failure between client and gateway |

Exact exception messages depend on libraries and configuration. For example, a Java error mentioning PKIX path building should be investigated from the served chain and the exact process's truststore—not "solved" by adding every certificate to trust.

A handshake error on a direct connection normally occurs before any application HTTP response exists. Do not expect a standard JSON error body from the server in all such cases. With a gateway in front, the gateway can finish TLS with the client and return an HTTP response reporting a downstream error.

When troubleshooting, never log private keys, keystore passwords, or tokens just to "see if the request ran." Useful diagnostics are connection target, timestamp, public certificate chain, failure type, and relevant trust configuration.

## 12. Verifying HTTPS Guarantees in API Contracts

The following scenarios help design tests and deployment checks. They never require disabling client protections to turn failures into passes.

| Scenario | Expectation to Verify |
| --- | --- |
| Trusted, valid, name-matching certificate | Client establishes TLS and proceeds to HTTP per policy |
| Chain does not reach an accepted trust anchor | Client rejects rather than silently continuing |
| Certificate does not match target hostname | Client rejects even if server holds valid business data |
| Expired or not-yet-valid certificate | Behavior aligns with time checks and policy |
| Server omits intermediate certificate | Caught with clients lacking pre-cached chain info |
| Client lacks certificate when server mandates mTLS | Must not be treated as an authenticated client connection |
| Valid TLS with invalid token | Handled at HTTP/application layer per contract, not mislabeled as certificate error |
| TLS terminates at gateway | Protection level and peer identity on backend hop evaluated separately |
| Certificate renewal | Live endpoint serves new material and clients in deployment verify it |
| Order creation request times out | Never assume order was not created; apply retry and deduplication contract |
| Client receives redirect | Verify target and redirect policy without downgrading protection |

Testing should run from realistic environments—the actual JDK, container, gateway, and truststore. Checking a certificate in a laptop browser does not cover the API's full runtime path.

In Spring, separate two responsibility groups: connector or gateway configuration sets up TLS, while controllers and business layers handle HTTP, authentication, and resource permissions. These groups must coordinate without replacing one another.

## 13. Misconceptions to Avoid

| Misconception | More Accurate Understanding |
| --- | --- |
| "Encrypted means connected to the right server." | Must verify trust, identity, and key proof; encryption with an arbitrary peer is insufficient. |
| "A certificate valid for one domain works for all subdomains." | Check SAN entries and specific name-matching rules. |
| "Switching a URL to an IP to bypass DNS keeps verification the same." | When targeting an IP, identity must match IP verification rules. |
| "HTTPS hides data from the gateway." | A gateway terminating TLS can read plaintext at that endpoint. |
| "HTTPS protects databases and logs too." | It protects the transport hop; it does not configure protection at rest. |
| "mTLS replaces all authorization checks." | Certificate identity still must be mapped to business permissions. |
| "A header saying HTTPS means the connection hop is encrypted." | Forwarded metadata does not create TLS. |
| "Redirecting to HTTPS protects the initial request." | Data already sent over plaintext HTTP is not protected retroactively. |
| "If a browser opens it, Java can definitely call it." | Different clients use different truststores, proxies, and policies. |
| "TLS succeeded, so the order was created only once." | Retry correctness and idempotency belong to the execution contract. |

## 14. Reviewing an HTTPS Design

For a new API, verify these points in order:

1. **What is the intended target?** Which scheme, hostname, and port are published to clients?
2. **Who terminates TLS?** The application, a gateway, or another component?
3. **What does the client trust?** Where do trust anchors come from, and do they match the deployment environment?
4. **Which name must match?** Does the certificate match the exact hostname or IP used in the URL?
5. **How are downstream hops protected?** Is there a separate TLS connection, peer identity, and trust policy?
6. **Who is the caller at the application layer?** How are tokens, sessions, or client certificates interpreted and authorized?
7. **What happens on failure?** Does the client stop cleanly on TLS errors, distinguish HTTP errors, and handle timeouts per contract?
8. **Where else does data live?** Which endpoints, caches, logs, and stores see or retain decrypted content?

For `https://api.example.test/orders/ord-123`, properly verified HTTPS ensures the client communicates with a peer holding the matching identity and protects data across that TLS hop. Who is permitted to read which order, how long data may be cached, and whether retries cause duplicates must still be defined and enforced in the REST API contract.
