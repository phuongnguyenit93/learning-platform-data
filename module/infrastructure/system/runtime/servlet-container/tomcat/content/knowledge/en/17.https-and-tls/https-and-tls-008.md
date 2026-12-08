# mTLS and Client Certificate Verification

When deploying HTTPS on Apache Tomcat, standard configurations only require **the client to verify the server's certificate**. The browser or HTTP client confirms it is talking to the right server, and both sides then exchange data over an encrypted TLS channel. In certain B2B integrations, internal APIs, and service-to-service connections, an extra step is required: **the server also verifies the client's certificate**. This mechanism is called **mutual TLS (mTLS)**, or two-way TLS authentication.

With mTLS, Tomcat can require clients to present an X.509 certificate, verify the trust chain, and require proof of possession of the corresponding private key before accepting the TLS connection. However, a certificate valid under a trusted CA only proves the client satisfies a connection-level trust policy; the application must still identify which partner the client is and which APIs it is allowed to call.

This lesson covers the handshake flow, building truststores/keystores, configuring Tomcat 11's `SSLHostConfig` and `certificateVerification`, using `CLIENT-CERT` authentication and `Realm`, handling mTLS behind a reverse proxy, testing with `curl`/OpenSSL, certificate lifecycles, revocation, common errors, and a production operations checklist.

## 1. One-Way TLS and Mutual TLS

### 1.1. Standard HTTPS

In one-way HTTPS, the server presents a certificate and the client verifies the server:

~~~text
Browser / API client                    Tomcat HTTPS
        |                                     |
        |--------- TLS ClientHello --------->|
        |<---- Server cert + handshake ------|
        |                                     |
        |  Client verifies server identity    |
        |  + CA chain + domain + validity     |
        |                                     |
        |======= TLS encrypted channel ======|
        |------------ HTTP request --------->|
        |<----------- HTTP response ---------|
~~~

The client does not need its own certificate/key pair; the application can authenticate users via passwords, OAuth tokens, sessions, or other HTTP-layer mechanisms.

### 1.2. mTLS Adds Client-Side Authentication

In mTLS, the server can request the client to present a certificate during the handshake:

~~~text
Client with private key                 Tomcat HTTPS
        |                                     |
        |---------- ClientHello ------------>|
        |<----- Server certificate ----------|
        |<----- CertificateRequest ----------|
        |                                     |
        |-- Client certificate + chain ----->|
        |-- Proof of private key ownership ->|
        |                                     |
        |   Tomcat/TLS provider verifies:     |
        |   CA chain, validity, policy, ...   |
        |                                     |
        |==== Handshake succeeds ============|
        |---------- HTTP request ----------->|
        |<--------- HTTP response -----------|
~~~

This diagram is conceptual: actual message ordering differs between TLS 1.2 and TLS 1.3. The client proves ownership of the private key via an appropriate signing step in the TLS handshake; the client **never sends its private key** to the server.

### 1.3. Comparison

| Aspect | One-Way TLS | mTLS |
|---|---|---|
| Client verifies server certificate | Yes | Yes |
| Server requests client certificate | Not required | Yes, per policy |
| Server checks client's CA chain | Not required | Yes, when matching verification is configured |
| Client must hold its own private key | Not required | Yes |
| HTTP-layer identity authentication | May be needed | May still be needed |
| API/role authorization | Application responsibility | Still application/`Realm` responsibility |
| Typical use cases | Public websites, public APIs | B2B, service-to-service, admin endpoints |

**mTLS does not completely replace authorization.** A partner holding a certificate issued by a valid CA might still be forbidden from calling admin endpoints or reading another partner's data.

## 2. Three Layers to Distinguish

To design properly, separate three layers:

1. **TLS-layer verification.** Did the client provide a certificate? Does the chain lead to a trusted CA? Is the certificate unexpired, valid for its purpose, and unrevoked per policy?
2. **Identity mapping.** Which service, organization, or account does this certificate represent? Does it have a stable, pre-registered identifier?
3. **Business authorization.** Which endpoints, scopes/roles, and data is that verified identity allowed to access?

~~~text
mTLS Client
    |
    v
TLS certificate verification
    |
    | Valid CA, valid signature, client holds private key
    v
Identity mapping
    |
    | Partner A / service payment-processor
    v
Authorization
    |
    | Allowed to POST /api/orders?
    v
Business request
~~~

Failures at the TLS layer typically mean **no HTTP request is ever formed** for the Servlet to handle. Failures in identity mapping or authorization can return HTTP 401/403 after the TLS handshake succeeds.

## 3. X.509 Certificates and Chain of Trust

### 3.1. Important Fields

A client certificate typically contains:

| Attribute | Meaning |
|---|---|
| Subject | Identity declared in the certificate |
| Subject Alternative Name (SAN) | Additional identities: DNS, URI, email, or IP depending on type |
| Issuer | The CA that issued the certificate |
| Serial Number | Serial number assigned by the CA |
| Validity | `Not Before` and `Not After` |
| Public Key | Public key paired with the client's private key |
| Key Usage | Restrictions on key usage |
| Extended Key Usage (EKU) | E.g., `clientAuth` for TLS client authentication |
| Signature | CA's signature on the certificate |

Do not simply inspect a string like `CN=partner-a` and assume the connection is secure. Subject/CN is an identity field, while trust derives from **cryptographic and CA-chain verification** under policy.

### 3.2. Chain and Trust Anchor

Example hierarchy:

~~~text
Trusted Client Root CA (trust anchor in Tomcat)
               |
               v
Intermediate Partner CA
               |
               v
Client certificate: partner-a
               |
               v
Client proves possession of partner-a private key
~~~

Tomcat or the TLS provider must build a path from the client certificate to a configured trust anchor. If an intermediate certificate is missing or the root CA is untrusted, the connection fails.

**The server's truststore for verifying clients** and **the keystore holding the server's identity** are two separate things. Having a valid server HTTPS certificate does not make the server trust arbitrary client certificates.

### 3.3. Public Root CAs vs. Internal CAs

In B2B mTLS, define clearly which CAs are permitted to issue client certificates and under what issuance policies. Many organizations use a private PKI or a dedicated CA for client authentication.

Importing the entire system bundle of public root CAs into an mTLS truststore indiscriminately can overly broaden the set of accepted certificates. Prefer narrow trust anchors combined with explicit identity registration checks.

Likewise, avoid sharing one broad CA for both server certificates and all client certificates without separating issuance profiles, EKU, and lifecycle management.

### 3.4. EKU and Intended Usage

Client certificates normally carry Extended Key Usage `id-kp-clientAuth` (OID `1.3.6.1.5.5.7.3.2`). Server certificates normally carry `serverAuth`.

Depending on the provider and configuration, EKU/Key Usage checks run at the TLS layer. For strict business requirements, verify actual enforcement and test whether a `serverAuth`-only certificate is rejected when presented as a client certificate. Never assume from one successful test connection.

## 4. Keystores, Truststores, and Private Keys

### 4.1. Functional Distinction

| Component | What It Holds | What It Is Used For |
|---|---|---|
| Server keystore | Server private key and server certificate/chain | Tomcat proving server identity |
| Client truststore on Tomcat | Trusted CAs or certificates for verifying clients | Tomcat verifying client certificates |
| Client keystore/PEM | Client private key and client certificate/chain | Client proving its identity to Tomcat |
| Client's truststore | CAs trusted for the server | Client verifying server certificate |

Java supports PKCS#12 (`.p12`/`.pfx`) or other provider-supported stores. In the examples below, the server uses PKCS#12 for its private key, and a separate PKCS#12 truststore for trusted client CAs.

### 4.2. Never Put CA Private Keys in a Truststore

For Tomcat to verify clients, only the public CA certificate is needed in the truststore—**never the CA's private key**. Never copy a CA private key file onto a Tomcat instance.

Client private keys must likewise never reside on Tomcat. Each partner must guard its own key in a protected location such as a keystore, HSM, or its environment's secret manager.

### 4.3. Creating a Truststore from a CA Certificate

Suppose you have a trusted CA certificate obtained through an independently verified channel:

~~~bash
keytool -importcert \
  -alias partner-client-ca \
  -file partner-client-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
~~~

`keytool` may prompt for a password to create/access the PKCS#12 file. Verify the CA fingerprint over a trusted channel before importing and restrict read/write permissions on the truststore file.

Inspect aliases and contents:

~~~bash
keytool -list -v \
  -keystore client-truststore.p12 \
  -storetype PKCS12
~~~

Never place the CA private key in this file; `-importcert` imports public certificates.

### 4.4. Inspecting a Client Certificate

~~~bash
openssl x509 -in partner-client.crt \
  -noout -subject -issuer -serial -dates \
  -fingerprint -sha256
~~~

Inspect extensions as well:

~~~bash
openssl x509 -in partner-client.crt \
  -noout -text
~~~

Check SAN, Key Usage, Extended Key Usage, `CA:FALSE`, validity dates, and algorithms. Never check only the fingerprint while skipping trust chain/validity/revocation policies.

## 5. Configuring mTLS Directly on Tomcat

### 5.1. Configuration Placement

For an HTTPS Connector, Tomcat 11 uses `SSLHostConfig` to configure TLS per SNI host; the server certificate/key goes inside a nested `Certificate` element.

Structural outline:

~~~text
server.xml
  Service
    Connector port=8443, SSLEnabled=true
      SSLHostConfig
        certificateVerification=required
        truststoreFile=...
        Certificate
          certificateKeystoreFile=...
~~~

`certificateVerification` belongs to **SSLHostConfig**, not `Certificate`. `Certificate` handles server identity; the truststore on `SSLHostConfig` handles client verification.

### 5.2. JSSE + PKCS#12 Example

The snippet below shows only the Connector; merge it into the right location of your existing `server.xml` rather than replacing the entire file.

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">

    <SSLHostConfig
        protocols="TLSv1.3,TLSv1.2"
        certificateVerification="required"
        certificateVerificationDepth="10"
        truststoreFile="conf/client-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="${tls.client.truststore.password}">

        <Certificate
            certificateKeystoreFile="conf/server-identity.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePasswordFile="conf/secrets/server-keystore.pass"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Explanation:

- `SSLEnabled="true"` enables TLS on the Connector.
- `certificateVerification="required"` requires the client to present a valid certificate chain before accepting the connection.
- `certificateVerificationDepth` caps the number of intermediate certificates; default is `10`.
- `truststoreFile` points to trusted CAs used to verify clients.
- `certificateKeystoreFile` holds the server's private key and certificate.
- `certificateKeystorePasswordFile` reads the server keystore password from a file (supported by JSSE in Tomcat 11).
- `truststorePassword` should come from a secret-management mechanism, never hardcoded in repositories.

In this example, `type="RSA"` assumes the server certificate uses an RSA key; pick the type matching your real certificate. If an `SSLHostConfig` has only one `Certificate`, `type` can be omitted to default to `UNDEFINED`. If the keystore holds multiple key entries, declare `certificateKeyAlias` to pick the right server identity.

The placeholder `${tls.client.truststore.password}` is substituted by Tomcat from a matching system property or configured property source; **it does not fetch secrets automatically** unless a source is configured. In production, use an organizationally approved secret injection mechanism, lock down file permissions, and avoid exposing passwords via command lines or process listings. Sample placeholder values are not usable passwords.

Tomcat resolves relative paths like `conf/client-truststore.p12` against `CATALINA_BASE`. Ensure the file exists, cannot be modified by WAR-level users, and is readable by the Tomcat service account.

**Carefully verify truststore passwords and integrity.** Tomcat documentation notes that if `truststorePassword` is invalid, Tomcat may log a warning and retry opening the truststore without a password, bypassing truststore integrity verification. Therefore, a Connector starting up does not prove the secret loaded properly; inspect startup logs and test live CA verification.

### 5.3. Truststore Type Must Be Explicit

In Tomcat 11, `truststoreType` is a **JSSE-style** setting; without system overrides, it can default to `JKS`. So when the actual file is PKCS#12, declare it explicitly:

~~~xml
truststoreType="PKCS12"
~~~

Similarly, do not expect Tomcat to auto-detect the server keystore type. Setting `certificateKeystoreType="PKCS12"` prevents environment/JDK discrepancies.

### 5.4. Default `certificateVerification`

When omitted, `certificateVerification` defaults to `none`, meaning the connector does not require client certificates during standard handshakes—except when a resource is protected by Tomcat's `CLIENT-CERT` authentication.

To protect a standalone endpoint without relying on late certificate negotiation, setting `required` on a dedicated mTLS listener/hostname `SSLHostConfig` is usually easier to reason about and verify.

### 5.5. TLS Versions and Providers

The example uses TLS 1.2 and TLS 1.3. Actual supported versions depend on the JDK, TLS provider, and environment policy. Never enable TLS 1.0/1.1 just for one outdated client.

Tomcat NIO/NIO2 can use JSSE or OpenSSL implementations. Keep **JSSE vs. OpenSSL trust attributes consistent within the same attribute group**, avoiding mixing both trust styles. Check startup logs to confirm the active provider.

## 6. Choosing the Right `certificateVerification` Mode

Tomcat 11 defines these modes:

| Value | Requirement | When to Use |
|---|---|---|
| `none` | No client certificate required in normal handshakes | One-way HTTPS; exception when `CLIENT-CERT` security constraint applies |
| `optional` | Requests client cert if available; does not fail merely if omitted | When the same endpoint serves both mTLS and non-mTLS clients |
| `required` | Client must present a valid chain; otherwise TLS fails | B2B/private APIs requiring strict mTLS |
| `optionalNoCA` | Optional client cert, **skipping** standard CA validation like `optional` | Only in specially designed and verified scenarios |

### 6.1. `optional` Does Not Accept Invalid Certificates

With `certificateVerification="optional"`, having **no** certificate does not fail the TLS handshake. However, if the client sends an invalid certificate under trust policy, the TLS provider can still reject the connection.

When certain routes require mTLS, explicitly verify the certificate attribute and authorization policy on those routes.

### 6.2. Warning About `optionalNoCA`

`optionalNoCA` behaves differently across implementations:

- Tomcat docs state OpenSSL supports this mode.
- JSSE **does not support it** and treats it like `optional`.
- When `optionalNoCA` is used, OCSP checks are disabled per Tomcat's behavior.

Never treat `optionalNoCA` as CA-verified mTLS. Without CA checks, the mere presence of a certificate **does not prove the certificate is trustworthy**. It is unsuitable for production APIs authenticating B2B clients by CA.

### 6.3. TLS Policy Applies Per Connection, Not Per Servlet

`certificateVerification` applies to the connection/`SSLHostConfig` TLS setup. It is not a flag that toggles per URL path.

If only `/partner/*` needs client certificates while `/public/*` does not, clear options are:

- Dedicate a separate hostname or port for mTLS; or
- Use `optional` on a shared listener and enforce identity + authorization on protected routes; or
- Use a container-managed `CLIENT-CERT` security constraint thoroughly tested on your current TLS provider.

Do not expect `required` to affect only `/partner/*` when the same HTTPS Connector also serves `/public/*`. Clients without certificates will fail the initial TLS handshake even when trying to reach public routes.

## 7. Certificate Identity Is Separate from Access Permissions

### 7.1. Trusting a CA Is One Step, Not a Partner Allowlist

Suppose Tomcat trusts a CA that issued certificates to 50 services. `certificateVerification="required"` lets all 50 complete the handshake with valid certs. Yet `POST /api/transfers` may be meant for only 3 services.

Therefore, after TLS verification, map the **certificate identity** to an approved client record, and only then check scopes/roles.

### 7.2. Identity Sources

Options include:

- Subject DN (requires canonicalization rules).
- SAN URI or DNS per a specific PKI profile.
- Issuer and Serial Number per CA identification scheme.
- SHA-256 fingerprint of the leaf certificate.
- A dedicated identifier inside a certificate extension per issuance profile.

Each option has trade-offs. Fingerprints change on certificate reissue/rotation; Subject CNs may be reused or non-unique. Issuer DN alone may not distinguish two CAs sharing a name. SAN URIs must be bound to an authorized CA and managed namespace.

**Never map identity solely from an unvalidated CN string without chain verification and an explicit registry/allowlist.**

### 7.3. Separate Authorization

Once `partner-a` is identified, the application decides:

~~~text
partner-a:
  GET /api/reports      => ALLOW
  POST /api/orders      => ALLOW
  DELETE /api/accounts  => DENY

partner-b:
  GET /api/reports      => ALLOW
  POST /api/orders      => DENY
~~~

For auditability, log the mapped client ID, request ID, and authorization outcome. Never log private keys, entire certificate chains, or unnecessary sensitive fields.

## 8. Reading the Client Certificate from the Servlet API

### 8.1. Standard Request Attribute

When Tomcat has a client certificate on the connection, the Servlet API exposes request attribute:

~~~java
"jakarta.servlet.request.X509Certificate"
~~~

Its value is `java.security.cert.X509Certificate[]`, representing the client-presented certificate chain if available. The first element is normally the client's leaf certificate.

Example Servlet checking presence:

~~~java
package com.example.security;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.security.cert.X509Certificate;

@WebServlet("/internal/certificate-check")
public class ClientCertServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        Object attribute = request.getAttribute(
                "jakarta.servlet.request.X509Certificate");

        if (!(attribute instanceof X509Certificate[] chain)
                || chain.length == 0) {
            response.sendError(
                    HttpServletResponse.SC_UNAUTHORIZED,
                    "Client certificate required");
            return;
        }

        X509Certificate clientCertificate = chain[0];

        // The certificate is only input for identity mapping;
        // access permissions still depend on the app's registry/roles.
        String subject =
                clientCertificate.getSubjectX500Principal().getName();

        // Do not echo raw Subject DNs to arbitrary clients in production.
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(
                "Client certificate presented; subject length="
                        + subject.length());
    }
}
~~~

This snippet shows attribute extraction, **not** a complete authorization implementation. On a direct HTTPS Connector with `certificateVerification="required"`, requests lacking certificates fail at the handshake before reaching the Servlet. The 401 path is useful under `optional` or in a purpose-built proxy architecture.

### 8.2. Presence of the Attribute Does Not Mean Blind Trust

Seeing an `X509Certificate[]` is **not self-proving** that the app can trust every field inside it. Consider whether the certificate came from:

- A direct TLS Connector that verified it against a valid truststore/policy, or
- A reverse proxy that verified it and forwarded details over a trusted channel, or
- A header/request attribute a client could forge.

With a direct TLS Connector using `required`/`optional`, the TLS stack validates the certificate. With `optionalNoCA` or a proxy passing headers, strict trust boundaries and explicit verification policies are mandatory.

### 8.3. Using Fingerprints for a Managed Allowlist

If an organization maps certificate fingerprints to service identities, compute SHA-256:

~~~java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.HexFormat;

public final class CertificateFingerprint {

    public static String sha256(X509Certificate certificate)
            throws Exception {

        byte[] der = certificate.getEncoded();
        byte[] digest =
                MessageDigest.getInstance("SHA-256").digest(der);

        return HexFormat.of().formatHex(digest);
    }
}
~~~

Usage:

~~~java
String fingerprint =
        CertificateFingerprint.sha256(clientCertificate);

String partnerId = approvedClientRegistry
        .findPartnerByCertificateFingerprint(fingerprint);

if (partnerId == null) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

`approvedClientRegistry` is an application abstraction: it needs an authoritative backing store, auditing, and update flows for rotations/revocations. Fingerprints add an extra identity binding **after** connection-level trust chain verification; they do not replace TLS policy.

Because exact leaf fingerprints change on every certificate reissue, register the new certificate prior to cutover and retire the old one on schedule.

## 9. `CLIENT-CERT` Authentication and Tomcat Realms

### 9.1. TLS Verification vs. Container Authentication

Setting `certificateVerification="required"` makes the TLS stack reject invalid certificates, but does not automatically populate web application users/roles.

To populate `request.getUserPrincipal()` or `request.isUserInRole(...)` via container-managed authentication, configure `CLIENT-CERT` authentication in `web.xml` paired with a `Realm`.

### 9.2. Role-Based Endpoint Protection Config

Example `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Partner API</web-resource-name>
            <url-pattern>/partner/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>partner-api</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>CLIENT-CERT</auth-method>
    </login-config>

    <security-role>
        <role-name>partner-api</role-name>
    </security-role>
</web-app>
~~~

This config is only **part** of the solution. You need a `Realm` mapping the certificate identity to a `Principal` carrying role `partner-api`. If the `Realm` does not recognize the partner or lacks that role, requests fail authentication/authorization even after a successful TLS handshake.

### 9.3. How the Realm Extracts Usernames

In several Tomcat Realms, `X509UsernameRetrieverClassName` controls how usernames are extracted from X.509 certificates. The default normally uses the **Subject DN**.

This creates an operational requirement: usernames in your identity store/`Realm` must match the exact Subject DN formatting produced by the implementation. Avoid ad-hoc CN substring matching, since encoding, RDN ordering, and escaping vary.

If using a custom retriever, implement `org.apache.catalina.realm.X509UsernameRetriever` and test with real certificates. Keep role mappings consistent between the `Realm` and the application.

### 9.4. Checking Principal and Roles

~~~java
Principal principal = request.getUserPrincipal();

if (principal == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

if (!request.isUserInRole("partner-api")) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

`getUserPrincipal()` is non-null only when an authentication mechanism has mapped an identity onto the request. Merely requiring an mTLS certificate at the Connector does not populate it unless `CLIENT-CERT`/`Realm` or an equivalent mechanism is configured.

### 9.5. Additional Business-Layer Authorization

Role `partner-api` is rarely enough to determine resource ownership: partner A must not read partner B's orders. Tenant, scope, account ID, and action checks must still run in business services.

## 10. TLS 1.2, TLS 1.3, and Per-Endpoint Client Certificates

### 10.1. Handshake-Time Verification Is Safer Than Deferred Requests

TLS 1.2 supports renegotiation under certain conditions; TLS 1.3 changes the model and uses post-handshake authentication depending on implementation. Do not assume all clients, libraries, proxies, and TLS providers support requesting certificates after HTTP traffic starts.

Tomcat can request client certificates when a protected resource uses `CLIENT-CERT` auth in certain setups. However, for strict requirements, the most predictable approach is **requiring certificates during the initial handshake** via `certificateVerification="required"` on a dedicated listener/hostname.

### 10.2. Separating Public and Private APIs

Example:

~~~text
https://www.example.com/                 -> One-way HTTPS
https://partner-api.example.com/         -> mTLS required

                         +-----------------------+
Browser ---------------->| public HTTPS endpoint |
                         +-----------------------+

Partner with cert ------->+-----------------------+
                          | mTLS HTTPS endpoint   |
                          +-----------------------+
                                     |
                                     v
                              Tomcat/Services
~~~

You can separate Connectors by port, use multiple `SSLHostConfig` elements with SNI, or use distinct proxy/backend pools. Crucially, verify the **SNI host → `SSLHostConfig` → HTTP `Host`/`Context`** chain; those two host-selection layers are not identical.

### 10.3. Connection Reuse Considerations

mTLS verification fundamentally belongs to the **TLS connection**, rather than re-requesting and re-verifying certificates on every HTTP request. A keep-alive or HTTP/2 connection carries multiple requests.

Applications must still enforce authorization per request and bind verified identity cleanly to the right connection/request. Never cache one request's client identity and reuse it blindly across another connection.

## 11. Reverse Proxies and Trust Boundaries

### 11.1. Where Does mTLS Terminate?

There are two main patterns:

~~~text
A. End-to-end:
Partner --mTLS--> Tomcat
  Tomcat verifies client certificate

B. Termination at edge:
Partner --mTLS--> Reverse Proxy --TLS/mTLS--> Tomcat
          Proxy verifies client certificate
          Proxy forwards verified identity to backend
~~~

In Pattern B, Tomcat does not directly observe the external client certificate. The TLS connection from proxy to Tomcat carries the **proxy's** identity, not the end client's, unless verified metadata is forwarded safely.

### 11.2. Never Trust Client-Supplied Headers from the Internet

A dangerous misconfiguration:

~~~http
X-Client-Cert-Subject: CN=trusted-partner
~~~

If Tomcat reads an external header without ensuring the proxy stripped and verified it, attackers can spoof identities.

When a proxy forwards certificate metadata:

1. The proxy must genuinely require and verify client certificates at the edge.
2. The proxy must **strip all client-supplied identity headers** before setting fresh values.
3. Tomcat must accept requests only over network paths from trusted proxies.
4. The proxy → backend link should be protected with TLS/mTLS or suitable controls.
5. Never grant access from unverified username/Subject DN headers.

### 11.3. Tomcat's `SSLValve`

Tomcat provides `org.apache.catalina.valves.SSLValve` to read SSL details forwarded by a reverse proxy in HTTP headers and populate request attributes. Use it only when trust boundaries and header-stripping rules are rigorously enforced.

Example Valve declaration:

~~~xml
<Valve className="org.apache.catalina.valves.SSLValve" />
~~~

This configuration **does not make the proxy secure on its own**, does not enable mTLS on the proxy, and does not verify signatures on arbitrary headers. Consult your web server's documentation (Apache httpd/Nginx/Envoy) to map the exact headers `SSLValve` expects.

### 11.4. `RemoteIpValve` Does Not Replace SSL Verification

`RemoteIpValve` normalizes remote address, scheme, or forwarded headers from trusted proxies. It **does not turn `X-Forwarded-Proto: https` into proof of a valid client certificate**.

Similarly, `request.isSecure()` reflects transport security, not whether a client certificate had a valid chain or passed authorization.

### 11.5. Two-Layer mTLS Model

In zero-trust or service-identity architectures, deployments may require:

- Partner → edge: mTLS with partner certificate.
- Edge → Tomcat: separate mTLS with edge proxy certificate.
- Partner identity passed inside an assertion/header authenticated at the trust boundary.

Separate the edge proxy's identity from the end partner's identity. Tomcat seeing the proxy's certificate does not mean Tomcat directly authenticated the partner's certificate.

## 12. CRL, OCSP, and Certificate Revocation

### 12.1. Expiration Is Not the Only Criterion

A certificate before `Not After` may still be revoked because:

- Its private key was compromised.
- A partner contract ended.
- A service was decommissioned.
- The certificate was misissued.
- A device holding the key was lost.

Therefore, checking chain + validity alone is insufficient where strict revocation controls apply.

### 12.2. CRL in Tomcat

Tomcat supports `certificateRevocationListFile` on `SSLHostConfig`:

~~~xml
<SSLHostConfig
    certificateVerification="required"
    certificateRevocationListFile="conf/client-revocations.pem">
    ...
</SSLHostConfig>
~~~

The file is a PEM-encoded CRL from the relevant CA. Relative paths resolve from `CATALINA_BASE`. Without a configured CRL or an alternative revocation check, **never assume Tomcat checks CRLs automatically**.

Some options like `certificateRevocationListPath` apply only to the OpenSSL implementation. Check your active TLS implementation.

### 12.3. OCSP

On `SSLHostConfig`, Tomcat 11 includes:

- `ocspEnabled`: defaults to `false`; when enabled, Tomcat checks client certificates having an OCSP responder URI via Authority Information Access.
- `ocspSoftFail`: defaults to `true`; when the responder is unreachable or fails, the TLS handshake may still proceed as defined.
- `ocspVerify`: OpenSSL-related option for configuring verification flags.

For strict revocation policies, understand **soft-fail vs. hard-fail**. Soft-fail preserves availability during responder outages at the cost of potentially admitting certificates whose revocation status could not be confirmed.

### 12.4. Do Not Use `optionalNoCA` When CA Revocation Is Needed

Tomcat explicitly documents that `optionalNoCA` disables OCSP checks. Do not choose this mode for APIs requiring CA-verified and revocation-checked certificates.

### 12.5. Complementary Defenses

Alongside CRL/OCSP, maintain an application-level allowlist of certificate identities, partner status in a registry, and immediate kill-switch controls. For a deauthorized partner, disabling them in the authorization registry takes effect immediately regardless of when the CA publishes its next CRL.

Application authorization does not fully replace TLS revocation, yet provides defense in depth.

## 13. Lifecycle, Provisioning, and Rotation

### 13.1. Onboarding a New Client

A typical B2B mTLS onboarding workflow:

1. Define the partner's service/client ID and permission tier.
2. Agree on the PKI profile: CA, SAN URI/DNS, `clientAuth` EKU, and lifetime.
3. Partner generates its private key inside its own protected environment.
4. Partner submits a CSR per CA process.
5. CA issues the certificate per policy.
6. Tomcat's truststore includes the matching CA/issuer.
7. Registry maps certificate identity to partner ID and scopes.
8. Run positive and negative tests before production.
9. Set up expiry reminders, rotation schedules, and revocation contacts.

Never email private keys or attach private keys to tickets to "have the server sign it."

### 13.2. Zero-Downtime Certificate Rotation

Maintain a controlled overlap window:

~~~text
T0: certificate A active
T1: issue certificate B
T2: register B in registry / trust policy
T3: switch client to B
T4: verify logs and metrics show B active
T5: deactivate A after overlap window
~~~

If identity maps by certificate fingerprint, register B before the client switches. Even when mapping by SAN and issuer, ensure B is valid and belongs to the intended partner.

Some keystore/truststore updates require a restart or TLS config reload per Tomcat/management capabilities. Never assume swapping a file on disk immediately refreshes all active SSL contexts.

### 13.3. Expiration Monitoring

Monitor:

- Client certificate `NotAfter`.
- Intermediate and root CA `NotAfter`.
- Server certificate expiry.
- Revocation status.
- Active fingerprints and serials.
- Handshake failure rates by client/partner.
- Unexpected changes in issuer, SAN, or algorithms.

Alert well ahead of expiry and keep a runbook ready in case a CA or client key is compromised.

## 14. Testing mTLS with curl

### 14.1. Test File Assumptions

In an isolated test environment:

~~~text
server-ca.pem       CA for client to verify server
partner-client.crt  client certificate (may include chain)
partner-client.key  client's private key
~~~

In production, never copy client private keys onto operator machines lacking strict authorization. Run commands below only on authorized workstations/runners.

### 14.2. Positive Case

~~~bash
curl --verbose \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.com:8443/partner/health
~~~

Flags:

- `--cacert` specifies the CA for the **client to verify the server**.
- `--cert` and `--key` provide the **client's** certificate/key for mTLS.
- The URL hostname must match the server certificate's Subject Alternative Name.
- Even after the handshake passes, the HTTP endpoint can still return 403 if the role/identity is unauthorized.

Never use `-k` or `--insecure` to "fix" trust issues in production, as it turns off server verification and leaves mTLS only one-way verified.

### 14.3. Testing Localhost While Preserving Hostname Checks

If the server certificate uses `api.example.test` while testing Tomcat on localhost:

~~~bash
curl --verbose \
  --resolve api.example.test:8443:127.0.0.1 \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.test:8443/partner/health
~~~

`--resolve` keeps the hostname for SNI and hostname verification while routing TCP to the test IP. This is handy when verifying an `SSLHostConfig` bound to an SNI host.

### 14.4. Negative Cases

| Test | Expected Result |
|---|---|
| Omit client certificate when `required` | TLS handshake rejected |
| Present certificate signed by untrusted CA | TLS verification failure |
| Present expired certificate | TLS verification failure |
| Present certificate mismatched with private key | TLS handshake/signature error |
| Valid certificate yet unregistered partner | TLS may succeed; application rejects |
| Valid certificate yet missing role | HTTP 403 from authorization |
| Server cert hostname mismatches URL | Client hostname validation failure |
| Server CA untrusted by client | Client rejects server certificate |

Some clients/tools print a synthetic HTTP status like `000` on TLS errors because no HTTP response occurred. Clearly distinguish handshake failures from HTTP 401/403.

### 14.5. Checking Exit Status

With `curl`:

~~~bash
curl --fail-with-body --show-error --verbose \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.com:8443/partner/health
~~~

`--fail-with-body` returns a non-zero exit code on 4xx/5xx HTTP responses while keeping the body; TLS/certificate failures have their own exit codes. In automation, never judge success merely because the command printed log lines.

## 15. Testing TLS with OpenSSL

### 15.1. `s_client` with SNI and Client Certificate

~~~bash
openssl s_client \
  -connect api.example.com:8443 \
  -servername api.example.com \
  -CAfile server-ca.pem \
  -cert partner-client.crt \
  -key partner-client.key \
  -verify_return_error
~~~

This prints TLS handshake details and certificate chains. `-CAfile` here verifies the **server**. `-cert`/`-key` present the client certificate.

`s_client` is not a full HTTP client; a passing handshake does not prove Servlets returned the right status or authorized the identity. Use `curl` to verify HTTP paths and roles.

### 15.2. Offline Chain Verification

To verify a client certificate against its issued CA and intermediates (when files are properly prepared):

~~~bash
openssl verify \
  -purpose sslclient \
  -CAfile trusted-client-root.pem \
  -untrusted partner-intermediates.pem \
  partner-client.crt
~~~

If the chain includes intermediates, omitting `partner-intermediates.pem` can fail verification even on a valid leaf certificate. This checks only the configured OpenSSL conditions; it does not prove Tomcat's truststore, OCSP, or application allowlists are right.

### 15.3. Avoid Exposing Private Keys

Avoid running `openssl pkey -text` in logs or tickets where private material could be printed. To verify a key matches a certificate, compare public key fingerprints instead of printing the private key:

~~~bash
openssl x509 -in partner-client.crt \
  -pubkey -noout > cert-public.pem

openssl pkey -in partner-client.key \
  -pubout > key-public.pem

openssl pkey -pubin -in cert-public.pem \
  -outform DER | openssl dgst -sha256

openssl pkey -pubin -in key-public.pem \
  -outform DER | openssl dgst -sha256
~~~

Both digests must match if the certificate and private key belong together. Restrict access to test files and clean up temporary artifacts per policy.

## 16. Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| TLS alert `certificate_required` | `required` set but client sent no cert | Check client keystore and mTLS config |
| `unknown_ca` | Server distrusts client CA or client distrusts server CA | Identify verification direction, check truststore and chain |
| `bad_certificate` | Invalid cert/key, purpose, or validation | Check EKU, validity, chain, and TLS logs |
| `PKIX path building failed` | Unable to build chain to trust anchor | Check CA, intermediates, and truststore |
| `handshake_failure` | Protocol/cipher/cert policy mismatch | Check provider logs, TLS versions, and client config |
| PKCS#12 not found | Wrong path or unexpected `CATALINA_BASE` | Check path and Tomcat service permissions |
| Keystore password incorrect | Bad secret injection or unreadable alias/key entry | Check `keytool` and secret config |
| mTLS handshake succeeds yet 401 | Unmapped identity/Realm, or endpoint requires app auth | Check `Principal`, `CLIENT-CERT` config, and registry |
| mTLS handshake succeeds yet 403 | Client lacks role/scope or resource ownership | Check authorization and tenant binding |
| Servlet does not see `X509Certificate` | mTLS terminated at proxy or cert not requested | Check TLS termination and request attributes |
| Spoofed client-cert header | Proxy failed to strip/replace incoming headers | Lock down backend, configure `SSLValve` and trust boundary |
| New cert works for client A, fails for client B | Different CA chains, truststores, key aliases, or SNI | Compare configs, hostnames, and CAs |
| Client cert expires unexpectedly | Missing expiry alert or rotation | Set up monitoring and overlap windows |
| Revoked certificate still accepted | CRL/OCSP disabled, soft-fail, or stale allowlist | Review revocation policy and verification system |
| Only one SNI host uses the right truststore | `SSLHostConfig` elements configured differently | Check `hostName`, `defaultSSLHostConfigName`, and SNI |

### 16.1. Failed TLS Handshakes May Leave No HTTP Access Log

When a client is rejected during the TLS handshake, the Connector has not yet created an `HttpServletRequest`. Consequently, the application writes no servlet access log and cannot return a JSON error body.

Investigate TLS/connector logs, JDK provider logs, and client-side logs. Enable verbose debug flags like `javax.net.debug=ssl,handshake` only in controlled diagnostics because logs grow large and reveal certificate/connection metadata.

### 16.2. Do Not Log Full Certificates on Every Request

Subject DN, SAN, issuer, serial, and full chains can contain sensitive details. Instead of logging everything, record the mapped client ID, a truncated fingerprint if needed, request ID, timestamp, and authorization result. Protect logs per policy.

## 17. Suggested Practice Lab

### 17.1. Objective

In an isolated lab, configure a Tomcat 11 HTTPS Connector requiring mTLS and a Servlet reporting whether a client certificate was received. Then test three cases:

1. Valid client certificate from a trusted CA.
2. No client certificate.
3. Client certificate issued by another CA.

Extension: add an allowlist registry so a CA-valid yet unauthorized certificate receives 403.

### 17.2. Prepare Test PKI

Create two separate CAs for testing:

- Server CA signing a server certificate with DNS SAN `api.example.test`.
- Client CA signing a client certificate with EKU `clientAuth`.

Guard CA and client private keys in the lab. Never reuse test private keys in production.

From the server certificate/key, build `server-identity.p12` using an approved PKI/keystore procedure. Import the **public client CA certificate** into `client-truststore.p12` and place both stores where the Connector can read them.

### 17.3. Enable mTLS on the Connector

Update `server.xml` in the active `CATALINA_BASE` following Section 5 with `certificateVerification="required"`. Confirm JSSE and OpenSSL trust settings are not unintentionally mixed, the password source resolves cleanly, and the server certificate matches the hostname.

Restart Tomcat through standard management procedures and inspect Connector logs. Never deploy untested configs onto public production ports.

### 17.4. Positive and Negative Testing

~~~bash
# TLS succeeds if server/client chains and keys are valid.
curl --resolve api.example.test:8443:127.0.0.1 \
  --cacert server-ca.pem \
  --cert partner-client.crt \
  --key partner-client.key \
  https://api.example.test:8443/internal/certificate-check

# Without client certificate: must be rejected at TLS.
curl --resolve api.example.test:8443:127.0.0.1 \
  --cacert server-ca.pem \
  https://api.example.test:8443/internal/certificate-check
~~~

Test another client certificate signed by a different CA absent from Tomcat's truststore.

If a request without a client certificate unexpectedly succeeds while `required` is set, check whether the call hit a different proxy/Connector or a different `SSLHostConfig`.

### 17.5. Testing Permissions

Once TLS works, add an identity registry:

- Certificate A → `partner-a` → role `partner-api`.
- Certificate B → `partner-b` → only role `partner-readonly`.
- Certificate C valid under CA yet absent from the registry.

Test scenarios expecting HTTP 200/403 based on roles and resource ownership, rather than stopping at handshake checks.

### 17.6. Testing Rotation and Revocation

Issue a new certificate for `partner-a`, pre-register it, and switch the client over. Confirm requests succeed, audit logs capture the new fingerprint, and then deactivate the old cert.

If using CRL/OCSP, simulate revocation in the test PKI and verify fail-open/fail-closed behavior per design. Never test by revoking production certificates.

## 18. Production Checklist

Before exposing an mTLS endpoint:

1. Identify the exact listener/SNI host/Connector handling requests.
2. Enable `SSLEnabled=true` and configure suitable TLS versions.
3. Choose `certificateVerification=required` if every client on that endpoint must present a cert.
4. Trust only approved client CAs; avoid importing broad root bundles.
5. Keep server keystore and client truststore clearly separated.
6. Client/CA private keys are absent from Tomcat and source repositories.
7. Secrets/passwords provisioned securely with least-privilege permissions.
8. Server certificate has SAN matching the public hostname.
9. Client certificates carry `clientAuth` purpose and valid chains.
10. CRL/OCSP revocation policy and soft-fail behavior decided explicitly.
11. Registry maps certificate identities to client/service IDs.
12. Authorization enforces roles, scopes, tenants, and per-resource access.
13. If using `CLIENT-CERT`/Realm, username retriever and role mappings are tested.
14. If behind a reverse proxy, exact mTLS termination layer is identified.
15. Proxy strips/replaces certificate headers; Tomcat never trusts Internet-supplied headers.
16. Backend accepts traffic only via protected network paths and TLS policies.
17. Tested valid certs, missing certs, wrong CAs, expired certs, mismatched keys, and valid-but-unauthorized certs.
18. Monitoring covers expiry, handshake failures, revocation, and client identity mapping.
19. Zero-downtime rotation and emergency revocation plans exist.
20. Audit logs capture sufficient detail without leaking chains, private keys, or secrets.
21. TLS handshakes are never relied on in place of per-request authorization.
22. Config verified against exact Tomcat/JDK/TLS provider versions.
23. Rollback plan prepared in case a truststore change locks out partners.
24. Never skip server verification with `curl -k` in production.

## 19. Summary

**Mutual TLS** enables Tomcat to request and verify client certificates right at the TLS layer. To configure mTLS directly on Tomcat 11, set `SSLHostConfig` `certificateVerification="required"` alongside a truststore holding trusted client CAs, while `Certificate` supplies the server identity. CA chains, validity, purpose, and revocation checks must match actual security requirements.

Separate three distinct decisions: **is the certificate valid**, **which identity does it represent**, and **what is that identity allowed to do**. `CLIENT-CERT` authentication/Realms or an identity registry help map certificates to Principals/services, while endpoint, scope, and data authorization must still be enforced.

When placing a reverse proxy in front of Tomcat, identify where TLS terminates, prevent client-certificate header spoofing, and secure backend connections. CA lifecycles, certificates, private keys, negative testing, rotation, and revocation are every bit as critical as enabling an attribute in `server.xml`.

## References

- [Apache Tomcat 11 – HTTP Connector, SSLHostConfig and Certificate](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `certificateVerification`, truststores, revocation, OCSP, and SNI.
- [Apache Tomcat 11 – SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html): HTTPS, server certificates, TLS Connectors, and client certificate authentication.
- [Apache Tomcat 11 – Realm Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html): Realms and `X509UsernameRetrieverClassName`.
- [Apache Tomcat 11 – SSL Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): forwarding SSL info across reverse proxies and preventing header spoofing.
- [Apache Tomcat 11 – Runtime Attributes](https://tomcat.apache.org/tomcat-11.0-doc/config/runtime-attributes.html): `jakarta.servlet.request.X509Certificate`.
- [Jakarta Servlet 6.1 – HttpServletRequest](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/http/HttpServletRequest.html): `getUserPrincipal`, `isUserInRole`, `getAuthType`, and `CLIENT_CERT`.
- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): `CertificateRequest`, `CertificateVerify`, and post-handshake authentication.
- [RFC 5280 – Internet X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280): path validation, certificate profiles, and revocation.
