# Domain Names, SAN, and Server Certificate Verification

When a user visits **https://api.example.com**, the browser must do more than establish an encrypted connection to Apache Tomcat or a reverse proxy in front of it. It must also verify that **the presented server certificate is genuinely valid for the name api.example.com**.

The domain name in the URL, DNS records, **Server Name Indication (SNI)** in TLS, the certificate's **Subject Alternative Name (SAN)** field, and Host/Connector configuration in Tomcat are closely linked, yet they **do not perform the same function**. Misunderstanding one link in this chain can cause *hostname mismatch* errors, certificates from another website being served, HTTPS redirect loops, or an encrypted connection that has not authenticated the right server.

This lesson belongs to the **HTTPS and TLS** chapter of the module covering Apache Tomcat architecture, configuration, and operations. After completing it, you should be able to distinguish DNS/SNI/SAN, understand how clients verify server identity, configure certificates for multiple domains, and troubleshoot certificate issues when deploying WARs behind Tomcat, load balancers, or reverse proxies.

## 1. Four Concepts Not to Conflate

| Concept | Question Answered | Example |
|---|---|---|
| Domain name in URL | Which service identity does the client intend to reach? | api.example.com |
| DNS | Which network address does that name resolve to? | 192.0.2.10 |
| TLS SNI | Which name does the client tell the TLS server it wants before receiving a certificate? | api.example.com |
| Certificate SAN | Which identities did the CA certify this certificate for? | DNS:api.example.com |

In nearly all HTTPS connections, the **reference hostname** used to verify the certificate comes from the original URL's hostname (or the target HTTPS name the application explicitly requests), **not** from the IP returned by DNS resolution.

Example:

~~~text
URL:               https://api.example.com/orders
Reference hostname: api.example.com
DNS result:         192.0.2.10
SNI:                api.example.com
Certificate SAN:    DNS:api.example.com
HTTP Host:          api.example.com
~~~

These values often match by name, but retain independent roles:

- DNS locates the address to open a TCP connection.
- SNI helps the server choose the matching TLS configuration and certificate.
- SAN provides the identities for which the certificate was issued.
- `Host` or HTTP/2 **:authority** routes the request at the HTTP layer.
- The client decides whether to **accept the certificate for the accessed hostname**.

**DNS returning the right IP does not prove the certificate is right.** One IP can serve many websites; a single website can span many IPs.

## 2. Flow of an HTTPS Connection from Domain Name to Servlet

Suppose the Orders application runs in Tomcat under Context path **/orders**, and a client calls:

~~~text
https://api.example.com/orders/api/items
~~~

Simplified flow:

~~~mermaid
sequenceDiagram
    participant C as HTTPS client
    participant D as DNS
    participant T as TLS endpoint
    participant A as Tomcat / Webapp

    C->>D: Resolve api.example.com
    D-->>C: IP 192.0.2.10
    C->>T: TCP connection + TLS ClientHello (SNI api.example.com)
    T-->>C: Certificate chain + TLS handshake
    C->>C: Verify chain, validity, purpose, SAN
    C->>T: HTTP request with Host / :authority
    T->>A: Route to /orders
    A-->>C: HTTPS response
~~~

TLS 1.2 and 1.3 handshake details differ; the diagram only illustrates the key functional sequence.

The path changes when a reverse proxy sits in front:

~~~mermaid
flowchart LR
    Client["Browser / API client"]
    DNS["DNS"]
    Proxy["Reverse proxy / Load balancer<br/>TLS termination"]
    Tomcat["Tomcat backend<br/>Connector + Context"]

    Client --> DNS
    Client -->|"TLS, verifies proxy cert SAN"| Proxy
    Proxy -->|"HTTP or HTTPS backend"| Tomcat
~~~

When TLS terminates at the proxy, **the certificate the client must verify is the proxy's certificate**, not Tomcat's backend certificate. If the proxy opens a second HTTPS connection to Tomcat, the proxy acts as a **TLS client** and must validate the backend certificate against the backend name it requests.

## 3. What Is Subject Alternative Name (SAN)?

**Subject Alternative Name** is an X.509 extension inside a certificate. It can hold multiple identities, two of which are especially important for HTTPS:

- **dNSName**: DNS name, e.g., `api.example.com`.
- **iPAddress**: IP address, e.g., `192.0.2.10` or an IPv6 address.

Certificate example:

~~~text
Subject: CN=api.example.com
X509v3 Subject Alternative Name:
    DNS:api.example.com
    DNS:orders.example.com
    DNS:admin.example.net
~~~

A single certificate can be valid for **multiple different domains** when all those names are legitimately listed in the SAN and the certificate passes all other checks.

### 3.1. CN and SAN Are Not the Same

In older systems, the **Common Name (CN)** field in the Subject was once used as the server hostname. However, modern HTTPS hostname verification must rely on an appropriate identity in the **SAN**; do not rely on CN fallback.

Problematic configuration example:

~~~text
Subject: CN=api.example.com
Subject Alternative Name: none
~~~

Some legacy clients might accept CN under limited conditions, yet modern clients, public PKI policies, and verification tools require SAN.

**Deployment rule:** include every DNS name to be served in the issued certificate's SAN, even if CN already holds one of those names.

### 3.2. SAN Can Hold Other Name Types

X.509 also supports other name forms like URI, email, or `otherName`. For standard HTTPS, hostname verification uses **dNSName** for domain names and **iPAddress** for IP literals.

Do not assume a URI or email entry in the SAN substitutes for `dNSName`. Matching rules depend on the reference identity type and application protocol.

### 3.3. SAN Belongs to the Issued Certificate

When generating a Certificate Signing Request (CSR), administrators can request SANs. However, **the CA decides the final certificate contents** based on policy and domain validation.

Therefore:

1. Check SANs in the CSR before submitting.
2. Check SANs in the actual certificate returned by the CA.
3. Check the certificate actually served by the live TLS endpoint.

A correct CSR **does not guarantee** the server is serving the right new certificate.

## 4. Rules for Matching Hostnames Against SAN

Suppose a client accesses **https://api.example.com**. The client searches for a matching DNS identity in the leaf certificate's SAN.

### 4.1. Standard Domain Names

~~~text
URL:        https://api.example.com/
SAN:        DNS:api.example.com
Result:     Match
~~~

DNS names are matched according to standard hostname rules, normally case-insensitive across DNS labels.

Non-matching example:

~~~text
URL:        https://api.example.com/
SAN:        DNS:www.example.com
Result:     Mismatch
~~~

A certificate valid for **www.example.com** is not automatically valid for **api.example.com** just because both belong to `example.com`.

### 4.2. Changing Subdomains Is Not Automatically Accepted

The following names are distinct identities:

~~~text
example.com
www.example.com
api.example.com
internal.api.example.com
example.net
~~~

If an application exposes multiple hostnames simultaneously, list each name in the SAN or use a wildcard matching certificate policy.

If the server redirects **example.com** to **www.example.com**, the client must still verify the HTTPS connection to the first name before receiving the redirect. You cannot use a redirect to "skip" certificate errors on the original name.

### 4.3. Port, Path, and Query Are Excluded from SAN DNS Matching

For the URL:

~~~text
https://api.example.com:8443/orders?status=open
~~~

The reference hostname remains **api.example.com**. Port `8443`, Context path `/orders`, and the query string are not part of DNS SAN matching.

A certificate valid for `api.example.com` can be used on port 443 or 8443 as long as the server is configured properly and trusted by the client.

### 4.4. Internationalized Domain Names (IDN)

Unicode names may need conversion to ASCII-compatible DNS **IDNA (A-label/punycode)** form before identity verification. Clients and CAs must apply canonicalization per applicable rules.

Never compare an arbitrary rendered Unicode string byte-for-byte against certificate bytes. Use standard TLS/hostname verification libraries and inspect the issued A-label in the SAN when debugging IDN errors.

## 5. Wildcard SAN: Scope and Limitations

A certificate may contain:

~~~text
Subject Alternative Name:
    DNS:*.example.com
~~~

Under commonly supported HTTPS wildcard matching rules, the `*` in the leftmost label represents **a single DNS label**.

| Client Target Hostname | SAN is DNS:*.example.com | Typical Result |
|---|---|---|
| api.example.com | Matches | Valid |
| www.example.com | Matches | Valid |
| example.com | Does not match | Missing apex domain |
| v1.api.example.com | Does not match | Has two leftmost labels |
| api.example.net | Does not match | Different base domain |

To support both the apex domain and single-level subdomains, the certificate may need:

~~~text
DNS:example.com
DNS:*.example.com
~~~

### 5.1. Do Not Treat Wildcards as Blanket Domain Access

Wildcards apply only within permitted identity scopes and CA issuance policies. Public CAs forbid issuing unrestricted wildcards at public suffixes, such as an entire TLD.

Moreover, wildcards do not replace DNS, SNI, HTTP routing, or access control. A wildcard certificate does not create virtual hosts or endpoints.

### 5.2. Risk of Sharing a Wildcard Private Key

Using one wildcard certificate/private key across many services simplifies operations but widens the **blast radius** if the private key leaks: many hostnames are exposed.

Consider:

- Using wildcards only when genuinely needed.
- Restricting private key access permissions.
- Avoiding copying the private key to more machines than necessary.
- Maintaining rotation and revocation procedures if compromised.
- Using dedicated certificates for domains or services needing strong isolation.

## 6. Accessing HTTPS by IP Address

When a URL contains an IP literal, the client expects a matching IP identity in a SAN of type **iPAddress**.

Example:

~~~text
URL: https://192.0.2.10:8443/
SAN: IP Address:192.0.2.10
Result: matches IP identity
~~~

Contrast with:

~~~text
URL: https://192.0.2.10:8443/
SAN: DNS:api.example.com
Result: does not match IP literal
~~~

And:

~~~text
URL: https://192.0.2.10:8443/
SAN: DNS:192.0.2.10
Result: not a standard IP SAN for an IP literal
~~~

An IP address in a URL is not converted to a domain name via reverse DNS to match a DNS SAN arbitrarily. If the certificate is for `api.example.com`, access it via **https://api.example.com** and adjust DNS/hosts/test routing instead of disabling hostname verification.

### 6.1. Testing a Specific IP While Preserving Domain Verification

When testing a backend machine before updating public DNS, use `curl` **--resolve**:

~~~bash
curl --verbose \
  --resolve api.example.com:8443:192.0.2.10 \
  https://api.example.com:8443/health
~~~

This forces the connection to the specified IP while **preserving the URL hostname** for TLS SNI, hostname verification, and HTTP `Host`. Thus you can test a staging IP's TLS endpoint without turning off certificate verification.

`192.0.2.10` is a documentation range address; replace it with an actual test IP in your environment.

Never use flags that disable certificate verification just to mark a test as passing.

### 6.2. IPv6

For IPv6 literals in URLs, bracket the IP:

~~~text
https://[2001:db8::10]:8443/
~~~

The certificate needs a matching `iPAddress` entry if clients verify against the IP literal. Test both IPv4 and IPv6 when a hostname has both A and AAAA records; one path or node can occasionally serve the wrong certificate.

## 7. SNI Helps the Server Choose a Certificate, Not Replace SAN Verification

**SNI (Server Name Indication)** is a TLS `ClientHello` extension allowing the client to indicate the desired hostname before the server sends its certificate.

This is essential when multiple domains share a single IP and port 443.

~~~mermaid
flowchart TD
    OneIP["192.0.2.10:443"]
    CH1["ClientHello: SNI api.example.com"]
    CH2["ClientHello: SNI admin.example.net"]
    C1["TLS certificate for api.example.com"]
    C2["TLS certificate for admin.example.net"]

    CH1 --> OneIP
    CH2 --> OneIP
    OneIP -->|"Select config by SNI"| C1
    OneIP -->|"Select config by SNI"| C2
~~~

The branches represent two independent handshakes, not one connection using two certificates.

### 7.1. SNI and SAN Have Distinct Roles

- **SNI** is the hostname hint sent by the client to the TLS endpoint to select a configuration.
- **SAN** is the identity declared inside the certificate.
- **Hostname verification** is the client's step matching the reference hostname against the presented certificate.

The server may choose a certificate based on SNI, yet the client must still reject it if it does not match the URL hostname.

### 7.2. Clients That Omit SNI

Some older clients or libraries may not send SNI. The TLS endpoint then falls back to the **default certificate/default SSL host configuration**.

If the default certificate lacks a SAN for the hostname the client actually requested, hostname verification fails.

In production:

- Configure a default certificate aligned with deployment policy.
- Do not rely on non-SNI legacy clients if a multi-domain setup requires SNI.
- Test both with and without SNI when troubleshooting.
- Never treat the server completing a TLS handshake as proof that certificate validation passed.

## 8. Tomcat HTTP Host vs. SSLHostConfig

Tomcat has two easily confused concepts:

1. **SSLHostConfig** manages TLS settings and SNI-based certificate selection on a Connector.
2. **Host** inside an Engine/VirtualHost routes HTTP requests by hostname.

Conceptual flow:

~~~text
TLS ClientHello SNI
       |
       v
Connector / SSLHostConfig -> selects certificate
       |
       v
Client verifies certificate SAN
       |
       v
HTTP request Host or HTTP/2 :authority
       |
       v
Tomcat Engine / Host -> selects web application Context
~~~

Adding an HTTP `Host` name does not make Tomcat automatically generate a certificate with that SAN. Likewise, configuring an `SSLHostConfig` does not automatically deploy a web application or Context path.

### 8.1. Example Connector with Multiple Certificates

Illustrative **server.xml** structure for Tomcat using JSSE/NIO:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="_default_">

    <SSLHostConfig hostName="_default_">
        <Certificate
            certificateKeystoreFile="conf/default.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="api.example.com">
        <Certificate
            certificateKeystoreFile="conf/api.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="admin.example.net">
        <Certificate
            certificateKeystoreFile="conf/admin.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This is a **structural example**, not a production config to copy verbatim. Replace keystore files, aliases/passwords as needed, TLS protocols/ciphers, and secret policies per your Tomcat version; never store real passwords in public artifacts or source control.

All three certificates must contain valid SANs for the hostnames they serve. The `SSLHostConfig` **hostName** attribute only tells Tomcat which config to pick; it **does not add a SAN to the certificate**.

### 8.2. Checking Default Configuration

If a client sends an SNI matching no `SSLHostConfig`, Tomcat falls back to the Connector's default config. Ensure **defaultSSLHostConfigName** points to a valid existing config.

A misconfigured default often surfaces only with legacy clients, undeclared hosts, IP access, or a new alias.

### 8.3. Do Not Overlook Keystore Permissions

Keystores and private keys must:

- Be readable by the user running Tomcat.
- Not be writable/modifiable by unrelated application accounts.
- Have secure backup and rotation procedures.
- Never sit in a web directory directly downloadable over HTTP.
- Be verified for the right alias, entry type, and certificate chain.

When replacing an active certificate, identify the reload/restart mechanism or admin API supported by your Tomcat version; never assume overwriting a `.p12` file on disk immediately updates new connections.

## 9. Certificate Chain and CA Trust

**Hostname matching is only part of server certificate validation.**

Clients normally verify:

1. The leaf certificate has a SAN matching the hostname.
2. The certificate is valid between `Not Before` and `Not After`.
3. The signature chain reaches a trust anchor trusted by the client.
4. CA/basic constraints and key usages are appropriate.
5. Extended Key Usage permits TLS server authentication.
6. Algorithm policies, revocation, Certificate Transparency, or other checks depending on client/environment.

Chain model:

~~~mermaid
flowchart TD
    Root["Root CA<br/>Trust anchor in trust store"]
    Intermediate["Intermediate CA"]
    Leaf["Leaf server certificate<br/>SAN: api.example.com"]
    Server["Tomcat or proxy TLS endpoint"]

    Root -->|"Signs and authorizes further issuance"| Intermediate
    Intermediate -->|"Signs"| Leaf
    Leaf -->|"Presented by server in TLS"| Server
~~~

In most cases the server presents the leaf and necessary intermediates; the root CA normally already resides in the client's trust store and need not be sent by the server.

### 9.1. Valid SAN but PKIX Error Still Occurs

If a certificate has the right SAN yet its root CA is missing from the JVM's trust store, a Java client may fail with:

~~~text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed
~~~

This is a **trust path error**, not a hostname matching error. Inspect the chain, trusted CAs, and the client's actual truststore.

### 9.2. CA Trust Differs from DNS Ownership

A CA issues a certificate after verifying domain control or per issuance rules. Clients check the certificate and trust chain; current DNS records only locate the endpoint.

Changing DNS or controlling an IP does not make a presented certificate valid for a different hostname.

### 9.3. Certificate Transparency and Revocation

Browsers and PKI systems may enforce extra controls such as Certificate Transparency, OCSP, or CRL per policy.

When diagnosing failures, distinguish SAN identity errors, chain errors, expiration errors, revocation errors, and client policy errors. Never assume every certificate error stems from SAN.

## 10. Generating a CSR with SAN Requests

In public certificate workflows, a common flow is generating a private key, creating a **CSR** listing intended SANs, and submitting it to a CA.

Example **san.cnf** file:

~~~ini
[ req ]
prompt = no
distinguished_name = subject
req_extensions = req_ext

[ subject ]
CN = api.example.com

[ req_ext ]
subjectAltName = @san_list

[ san_list ]
DNS.1 = api.example.com
DNS.2 = orders.example.com
DNS.3 = www.example.com
~~~

Assuming a private key has already been generated and secured:

~~~bash
openssl req -new \
  -key api.example.com.key \
  -out api.example.com.csr \
  -config san.cnf
~~~

Inspect the CSR:

~~~bash
openssl req -in api.example.com.csr -noout -text
~~~

Check **Requested Extensions / Subject Alternative Name**.

**Important note:** a CSR is only a request. The CA may require DNS/HTTP validation, alter, or reject names per issuance policy. Always inspect the issued CA certificate:

~~~bash
openssl x509 -in api.example.com.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Never send the private key to the CA or paste it into tickets/emails. Only share the CSR and required validation artifacts.

### 10.1. Multi-Domain Certificates

If a service uses:

~~~text
api.example.com
orders.example.com
orders.example.net
~~~

you can request one SAN certificate covering all three names if the CA permits it and your team controls those domains.

Different domains can coexist on one certificate without sharing a base suffix. Trade-off: rotating or revoking that certificate affects every service sharing its private key.

### 10.2. Wildcards and DNS Ownership Validation

Many CA/ACME workflows require DNS-based validation for wildcards. Determine automated renewal methods and DNS update permissions carefully.

Never grant full DNS zone admin rights to every Tomcat server just to simplify renewals. Prefer least privilege and controlled issuance pipelines.

## 11. Inspecting SANs in PKCS#12 or JKS Keystores

Tomcat often uses a keystore like **PKCS#12** holding the private key and certificate chain.

Listing example:

~~~bash
keytool -list -v \
  -keystore conf/tomcat.p12 \
  -storetype PKCS12
~~~

The command may prompt for the keystore password. In the output, check:

- Is the entry type `PrivateKeyEntry`?
- Which alias does the Connector actually reference?
- Owner/Subject and Issuer.
- Valid from/to dates.
- `SubjectAlternativeName` extension.
- Certificate chain length.
- `ExtendedKeyUsage` / `KeyUsage` as needed.

Having a valid certificate under one alias is not enough if the Connector points to a different alias or keystore file.

### 11.1. Self-Signed Test Certificate Example

You can use `keytool` to create a temporary self-signed certificate with SANs to understand the flow:

~~~bash
keytool -genkeypair \
  -alias tomcat-test \
  -keyalg RSA \
  -keysize 3072 \
  -validity 30 \
  -storetype PKCS12 \
  -keystore tomcat-test.p12 \
  -dname "CN=api.example.test" \
  -ext "SAN=dns:api.example.test,dns:orders.example.test"
~~~

The command prompts for details/passwords per your environment. This is a **test certificate**, not trusted by public CAs. For clients to verify it in tests, configure a controlled trust anchor or test CA rather than disabling verification.

Use valid public CA certificates and proper private key management in production.

## 12. Verifying the Certificate Actually Served by the Server

Certificate files on disk are not always what clients actually see. Test the live TLS endpoint directly.

### 12.1. OpenSSL s_client with SNI and Hostname Verification

Example:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -showcerts
~~~

Options:

| Flag | Purpose |
|---|---|
| `-connect` | Target IP or name and port to open connection to |
| `-servername` | Sends SNI so the server picks the right certificate |
| `-verify_hostname` | Enforces hostname matching |
| `-verify_return_error` | Stops/fails if certificate verification errors occur |
| `-showcerts` | Prints all certificates sent by the server |

Interpret results based on your OpenSSL version and active trust store. Example passing snippet:

~~~text
Verification: OK
Verify return code: 0 (ok)
~~~

This indicates OpenSSL checks passed in that test context. Still inspect the actual certificate, hostname, chain, trust policy, and behavior of real target clients.

**Never rely solely on `s_client` without `-verify_hostname` to conclude SAN matches.** Some `s_client` invocations test handshakes without enforcing full hostname verification unless explicitly requested.

### 12.2. Viewing Leaf Certificate SANs with OpenSSL

If you have the leaf certificate file:

~~~bash
openssl x509 -in leaf.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Read the **X509v3 Subject Alternative Name** section carefully, not just Subject CN.

### 12.3. Testing Without SNI

To verify the default certificate:

~~~bash
openssl s_client \
  -connect 192.0.2.10:443 \
  -noservername \
  -showcerts
~~~

Depending on your OpenSSL version, flags to suppress SNI may vary; use `-noservername` where supported.

Receiving a different certificate without SNI is not necessarily an error—it is the configured default certificate. The issue arises when a client needs a specific name and receives a cert invalid for that name.

### 12.4. Using curl to Verify Both TLS and HTTP

~~~bash
curl --verbose https://api.example.com/health
~~~

`curl` may use a different CA bundle or trust store than browsers or the JVM. Record curl version, TLS backend, chain, and hostname when comparing across environments.

To test a specific IP while preserving domain checks:

~~~bash
curl --verbose \
  --resolve api.example.com:443:192.0.2.10 \
  https://api.example.com/health
~~~

Never use **--insecure/-k** as a passing criterion. It masks the exact errors the check is meant to catch.

## 13. How Java Clients Verify Hostnames

Java offers standard HTTPS APIs like **HttpsURLConnection** and **java.net.http.HttpClient**. Used properly with defaults, they perform TLS server authentication and HTTPS hostname verification.

Java 11+ example:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CheckHttps {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/health"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
    }
}
~~~

If the certificate is invalid for the hostname, the client should fail rather than accept a response.

### 13.1. Java Truststores Differ from Browsers

The JVM can use its own truststore, typically **cacerts** in the Java runtime or a custom truststore configured by the application.

Consequently:

- Browsers trust the CA while Java fails with `PKIX path building failed`.
- Java imported an internal CA while `curl` rejects it.
- One JVM uses an older truststore while another is updated.
- The server omitted an intermediate, yet a client still builds the chain via cache or extra downloads.

**Do not conclude a certificate has a SAN error just because Java reports PKIX.** Read the actual cause.

### 13.2. Avoid Trust-All Custom TrustManagers or HostnameVerifiers

Commonly suggested workarounds include:

- A `TrustManager` that always trusts everything.
- A `HostnameVerifier` that always returns `true`.
- Disabling certificate checks via a library flag.

These **strip identity and trust verification**, exposing HTTPS to man-in-the-middle attacks. Never use them in production or smoke tests.

The proper fix is issuing a valid SAN, serving the complete certificate chain, and configuring the client truststore per policy.

### 13.3. Raw TLS Libraries vs. HTTPS APIs

If an application uses **SSLSocket** directly, hostname verification may need to be explicitly enabled via the API, such as setting endpoint identification algorithm to **HTTPS**.

Never assume a successful TLS handshake implies hostname verification occurred. With standard HTTP libraries, let the library perform validation rather than hand-rolling string matching.

## 14. Reverse Proxies, CDNs, and Load Balancers

Many production Tomcat systems use Nginx, Apache httpd, HAProxy, a CDN, or a load balancer to terminate TLS.

Identify **each hop**:

~~~text
Client
  HTTPS: api.example.com
     |
     v
TLS terminator / reverse proxy
  certificate SAN: api.example.com
     |
     | HTTP or HTTPS
     v
Tomcat backend
  HTTP Host: api.example.com or proxy-configured value
  Context: /orders
~~~

### 14.1. Frontend and Backend Certificates Differ

On client → proxy, the client checks the proxy's certificate for `api.example.com`.

If proxy → Tomcat uses HTTPS, the proxy is a new TLS client. It might connect to:

~~~text
https://tomcat-01.internal.example:8443
~~~

Here the backend certificate must be valid for the backend name per proxy verification policy. It does not need the `api.example.com` SAN **unless the proxy intentionally uses `api.example.com` as the backend reference hostname**.

### 14.2. Backend SNI Can Differ from Frontend SNI

A proxy might use `api.example.com` as frontend SNI and `tomcat-01.internal.example` as backend SNI. That is valid provided certificates, trust, and hostname checks align on each hop.

Common mistakes:

- Proxy connects by IP without sending backend SNI.
- Tomcat serves a default certificate different from the backend name expected by the proxy.
- Proxy disables backend certificate verification just to get connected.
- Backend certificate contains the public domain DNS SAN while the proxy verifies against an internal DNS name.
- Certificate rotation updates only the proxy, forgetting backend TLS.

The fix is defining clear reference names and SNIs for **every** TLS connection without disabling verification.

### 14.3. HTTP Host and Forwarded Headers

HTTP `Host` or HTTP/2 `:authority` drives routing and is used by frameworks to build absolute URLs, redirects, or cookie domains. Reverse proxies forward `Host` and `X-Forwarded-*` headers to Tomcat.

Never trust arbitrary forwarded headers from Internet clients. Configure Tomcat with trusted proxies, `RemoteIpValve`, or Connector attributes so scheme/host reflect reality without opening host-header injection.

### 14.4. CNAME Does Not Change the Name Verified

If:

~~~text
api.example.com CNAME frontend.vendor.example
~~~

the HTTPS client is still accessing **api.example.com**. Normally it verifies the certificate for `api.example.com`, without switching the reference hostname to `frontend.vendor.example` just because DNS traversed a CNAME.

This is a common reason a new alias routes to the right service yet HTTPS still fails with hostname mismatch.

## 15. Common Certificate Errors

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `No subject alternative DNS name matching ...` | Leaf SAN lacks target hostname | Inspect SAN of the certificate presented by the server |
| `Certificate is not valid for requested host` | Wrong SAN, wrong cert picked by SNI | Compare URL host, SNI, and leaf SAN |
| `PKIX path building failed` | CA/trust chain rejected | Check server chain and client truststore |
| `Certificate expired / not yet valid` | Expired or skewed clock | Check `NotBefore`/`NotAfter` and system time |
| Wrong cert on only one node | Node/LB target has stale keystore | Test each IP with `--resolve` |
| Wrong cert only without SNI | Default `SSLHostConfig` differs from expected cert | Test with and without SNI |
| Works in browser, fails in Java | Different truststore/CA policies | Check JVM version and truststore |
| Works on IPv4, fails on IPv6 | AAAA record points to another node | Test IPv4 and IPv6 endpoints individually |
| HTTPS redirect loop | Proxy/Tomcat disagree on scheme | Check proxy forwarding and Connector config |
| Valid cert yet HTTP 404 | HTTP virtual Host/Context mapping wrong | Check `Host` header, Engine/Host, and Context |
| TLS handshake fails before cert validation | Incompatible protocol/cipher/mTLS/ALPN | Inspect handshake trace and Connector settings |
| Renewed cert yet still serving old cert | Proxy or Tomcat not reloaded or wrong keystore | Verify live leaf serial/fingerprint from endpoint |
| IP literal rejected | Missing `iPAddress` SAN | Use DNS hostname or issue cert with IP SAN |
| Wildcard fails multi-level name | `*.example.com` does not cover `a.b.example.com` | Issue specific SAN or adjust naming |

### 15.1. Separating Hostname Errors from Handshake Errors

Hostname mismatch happens after the client receives a certificate to evaluate and its identity fails to match. Handshake errors occur earlier due to no common TLS version/cipher, client certificate issues, or similar faults.

Do not try to fix a TLS protocol error by adding a DNS SAN; similarly, adding ciphers will not fix a wrong certificate SAN.

### 15.2. Checking the Live Certificate on Every Node

When a load balancer sits in front of multiple nodes, clients may fail intermittently if just one node was missed during updates.

Procedure:

1. List all expected backend nodes/TLS endpoints.
2. Query each IP with `curl --resolve` using the target hostname.
3. Inspect leaf subject, SAN, validity, and serial/fingerprint.
4. Compare against the expected certificate release.
5. Check both IPv4 and IPv6 if present.
6. Return a node to the load balancer only once it complies with policy.

## 16. Standard Process for Adding a New Hostname

Suppose the system already serves **orders.example.com** and wants to add **api.example.com**.

Creating a DNS record alone is not enough. Steps:

1. **Identify the TLS endpoint:** direct Tomcat or reverse proxy/CDN?
2. **Identify the identity:** `api.example.com` is the real hostname in client URLs.
3. **Inspect existing certificate:** does the SAN already include `DNS:api.example.com`?
4. **If missing, request/reissue certificate:** verify SAN in CSR and new certificate.
5. **Configure SNI/cert selection:** endpoint must select the matching certificate for `api.example.com`.
6. **Configure HTTP Host/virtual host/route:** requests must reach the intended Context.
7. **Check DNS:** A/AAAA/CNAME points to the intended TLS endpoint.
8. **Test each node before public cutover:** use `curl --resolve`.
9. **Verify both chain and hostname:** with `curl`/OpenSSL/Java client.
10. **Roll out DNS changes with rollback plan:** account for TTL/caching and client state.
11. **Monitor post-deploy:** TLS errors, HTTP 404/502, redirect loops, and certificate expiry.
12. **Update renewal monitoring:** add the new hostname to certificate monitoring.

### 16.1. Why Test Before DNS Cutover?

DNS TTL and caching mean clients can hit both old and new nodes during transition. Some clients or resolvers also cache aggressively.

If you update the certificate only on new nodes, clients still hitting old nodes will get SAN errors. Ensure all relevant endpoints accept the new name before shifting traffic, unless a controlled phased rollout mechanism is in place.

### 16.2. Variants to Verify

For the same domain:

- `api.example.com` on public port 443.
- `api.example.com` on staging ports if separate certificates are used.
- `www.example.com` if the app redirects.
- Both IPv4 and IPv6.
- Browsers, `curl`, and Java clients if all three are supported.
- Valid SNI and default non-SNI behavior.
- Certificates at CDN, proxy, and Tomcat backend in multi-hop TLS setups.

## 17. Production Certificate Operations and Renewal

Certificates expire. A valid SAN today does not guarantee correctness after a renewal or hostname change.

Principles:

- Maintain an inventory of hostnames and TLS termination points for every service.
- Monitor the expiration of the **certificate actually served by the endpoint**, not just files on disk.
- Monitor chain and hostname validity, not solely expiration dates.
- Automate renewals where approved ACME/PKI mechanisms exist.
- Verify new certificates before shifting traffic.
- Deploy/reload keystores safely and verify after reload.
- Protect private keys with strict read/write permissions and rotation schedules.
- When revoking/rotating a private key, review all hostnames sharing that key.
- Log certificate serial/fingerprint changes per release.
- Never disable validation to mask errors during transitions.

### 17.1. Post-Renewal Verification

~~~bash
openssl x509 -in renewed-leaf.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

After deployment:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error
~~~

Verify against the actual public endpoint and associated nodes. A new certificate sitting on the filesystem means nothing if the Connector or proxy is still serving the old version.

## 18. Lab: Detecting SAN Errors and Wrong SNI Selection

Suppose a test environment has:

~~~text
api.example.test
admin.example.test
Both pointing to the same IP / TLS endpoint
~~~

The endpoint holds two certificates:

~~~text
Certificate A SAN: DNS:api.example.test
Certificate B SAN: DNS:admin.example.test
~~~

### 18.1. Test the Valid Case

1. Configure SNI `api.example.test` to select Certificate A.
2. Configure SNI `admin.example.test` to select Certificate B.
3. Configure test CA trust on the client.
4. Use OpenSSL or `curl` to test both hostnames.
5. Confirm certificate SANs and hostname verification pass.

### 18.2. Intentionally Induce an Error

In an isolated test environment, misconfigure SNI `api.example.test` to point to Certificate B.

Expected outcome:

- The TLS endpoint may still complete the handshake setup and present Certificate B.
- The client checks `api.example.test` against `DNS:admin.example.test`.
- Hostname verification **fails**.
- Restore the proper config, restart/reload appropriately, re-test, and confirm it passes.

**Do not** "fix" this by disabling hostname verification on the client.

### 18.3. Testing DNS and IP

Use `curl --resolve` to force the client to the test IP while keeping hostname `api.example.test`. Then test the IP literal URL; if the certificate has only DNS SANs, IP verification will fail as expected.

### 18.4. Post-Lab Questions

1. Why can two domains sharing one IP still use two separate certificates?
2. Does SNI occur before or after the server sends its certificate?
3. Does a DNS CNAME replace the URL's reference hostname?
4. Why can a matching CN without a SAN still fail?
5. Does wildcard `*.example.com` cover `api.v1.example.com`?
6. Why might a browser trust a certificate while the JVM throws PKIX?
7. When TLS terminates at a proxy, does the browser directly see Tomcat's certificate?
8. After updating a keystore on disk, how do you verify the endpoint actually serves the new cert?

## 19. Pre-Release HTTPS Checklist

- [ ] Every public hostname appears in the SAN of the certificate presented to clients.
- [ ] Wildcards are scoped accurately and apex domains are not forgotten.
- [ ] IP-literal access has valid IP SANs, or clients use FQDNs.
- [ ] DNS A/AAAA/CNAME records route to the intended TLS endpoint.
- [ ] SNI selects the intended `SSLHostConfig` and certificate.
- [ ] Default certificate is designed and tested for non-SNI clients.
- [ ] HTTP `Host`/`:authority` and Context mappings route to the right webapp.
- [ ] Leaf certificate is unexpired, authorized for TLS server auth, and uses allowed algorithms.
- [ ] Chain/intermediates are configured so clients can build a trust path.
- [ ] Private keys/keystores are protected by filesystem permissions and secret management.
- [ ] Verified not just certificate files on disk, but the live served certificate.
- [ ] OpenSSL hostname verification or standard HTTPS clients pass.
- [ ] `curl` tests per node/IP preserve hostname and SNI.
- [ ] Java clients use the right truststore and never disable `HostnameVerifier`.
- [ ] Frontend and backend TLS verified separately when behind a reverse proxy.
- [ ] Forwarded headers are controlled and redirect loops prevented.
- [ ] Both IPv4 and IPv6 tested if both serve the domain.
- [ ] Renewal plan, expiry monitoring, and rollback plan exist.
- [ ] `--insecure` or trust-all managers are never used as test pass criteria.

## 20. Summary

**Domain names, SAN, and server certificate verification** form three pillars of HTTPS identity authentication. The domain name in the URL defines which server the client wants to reach; DNS locates the address; SNI helps the endpoint choose a certificate; SAN declares the identities covered by the certificate; and the client performs hostname verification alongside trust-chain, validity, and TLS policy checks.

Four key takeaways:

1. **Right DNS does not mean right certificate.** Neither CNAMEs nor IPs replace the hostname the client must verify.
2. **SAN declares the hostnames clients accept;** do not rely on CN or assume wildcards cover arbitrary subdomain levels.
3. **SNI selects the certificate; it does not verify it.** If the server serves the wrong cert, the client must reject it.
4. **Verify certificates per TLS hop and per real client.** Browsers, `curl`, JVMs, proxies, and Tomcat backends may use different trust stores and reference hostnames.

For production Tomcat, proper `SSLHostConfig`/keystore configuration, SNI-based certificate selection, and external testing with hostname verification ensure HTTPS **not only encrypts traffic, but connects to the exact intended server**.
