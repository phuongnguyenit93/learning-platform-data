# TLS, mTLS, Truststores, and Server Certificate Verification

Config Client typically connects to Config Server during startup and may continue fetching configuration during refresh. These requests can contain authentication credentials, and responses can contain internal URLs, credentials, or sensitive configuration. Therefore, the connection between client and server must be protected with TLS to encrypt data in transit and verify the identity of the peer.

One-way TLS verifies the server's certificate. mTLS (mutual TLS) adds the requirement for the server to request and verify the client's certificate. For both sides to verify each other, you must clearly distinguish a keystore—containing a party's own identity and private key—from a truststore—containing the CAs/certificates it trusts. Merely enabling HTTPS without verifying the trust chain and hostname can still allow a client to connect to the wrong server.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how TLS protects the connection from Config Client to Config Server.
- Distinguish one-way TLS from mTLS and identify which side must present a certificate.
- Distinguish keystore from truststore, certificate from private key, and CA from leaf certificate.
- Configure HTTPS for Config Server using `server.ssl.*`.
- Configure Config Client to verify the server certificate using `spring.cloud.config.tls.*`.
- Enable mTLS, issue client certificates, and verify client certificates on Config Server.
- Inspect the certificate chain, validity period, SAN/hostname, and certificate intended usage.
- Diagnose common TLS errors, rotate certificates, and operate TLS safely in production.

## 2. Why Does Config Server Need TLS?

Config Server centralizes configuration for many applications. Clients may send usernames/passwords, tokens, or client certificates to authenticate. The server may return values such as:

- Database URLs, usernames, and passwords.
- Internal service endpoints.
- API tokens or integration keys.
- Feature flags, transaction limits, and operational policies.
- Environment-specific security configuration.

If the connection uses plain HTTP over an untrusted network, anyone able to observe or intercept traffic can read or tamper with data in transit. TLS provides three critical properties:

1. **Encryption:** data within the connection session is encrypted so outsiders cannot easily read it.
2. **Integrity:** data is protected against silent tampering during transit.
3. **Peer authentication:** the client can verify the server's identity via its certificate; with mTLS, the server also verifies the client's identity via its certificate.

TLS protects the transport channel. It does not by itself decide which application's configuration a client is allowed to read. Config Server authentication and authorization must still be designed separately.

## 3. One-Way TLS and mTLS

### One-Way TLS

In the common model, Config Server presents its server certificate to Config Client. The client validates the certificate chain and hostname before sending application data. The server does not require a client certificate at the TLS layer; the client can be authenticated further using HTTP Basic, OAuth2, tokens, or another security mechanism.

```mermaid
sequenceDiagram
    participant Client as Config Client
    participant Server as Config Server
    participant CA as Truststore / CA
    Client->>Server: ClientHello
    Server-->>Client: ServerHello + server certificate chain
    Client->>CA: Verify chain, expiry, and hostname
    CA-->>Client: Certificate trusted
    Client->>Server: Complete TLS handshake
    Client->>Server: HTTPS request to fetch config
    Server-->>Client: HTTPS response containing Environment
```

The client must trust the CA that signed the server certificate and verify that the server name matches the hostname in the URL. Encrypting while skipping certificate verification can allow the client to establish TLS with a spoofed server.

### Mutual TLS (mTLS)

mTLS adds authentication in the reverse direction. The server asks the client to present a certificate and checks whether it was signed by a CA the server trusts.

```mermaid
sequenceDiagram
    participant Client as Config Client
    participant Server as Config Server
    participant ClientCA as CA trusted by server
    participant ServerCA as CA trusted by client
    Client->>Server: ClientHello
    Server-->>Client: Server certificate + request client certificate
    Client->>ServerCA: Verify server certificate and hostname
    Client-->>Server: Client certificate + proof of private key
    Server->>ClientCA: Verify client certificate chain
    ClientCA-->>Server: Client certificate trusted
    Client->>Server: Complete TLS handshake
    Client->>Server: HTTPS request to fetch config
    Server-->>Client: HTTPS response
```

In mTLS:

- The client uses a truststore to verify Config Server's certificate.
- The client uses a keystore to hold its own client certificate and private key.
- The server uses a keystore to hold the server certificate and server private key.
- The server uses a truststore to verify the certificate chain presented by the client.

mTLS authenticates identity at the TLS layer. After the handshake, the application still needs to map the client identity to appropriate access permissions. If every client signed by the same CA is allowed to read every application, mTLS alone is insufficient for per-service authorization.

## 4. Distinguishing Keystore and Truststore

The two stores serve different purposes:

| Component | What It Holds | Purpose | Who Needs to Protect It |
| --- | --- | --- | --- |
| Keystore | The process's own private key and certificate chain | Proves server or client identity when requested during handshake | Highly sensitive; private key must be kept secret |
| Truststore | CA certificates or explicitly trusted certificates | Verifies the certificate chain presented by the peer | Contains no private keys; integrity and write access must be protected |
| Leaf/server certificate | Server identity certificate | Binds the public key to Config Server's DNS name | Can be public, though chain and contents must be accurate |
| Client certificate | Client/service identity certificate | Enables server to authenticate client in mTLS | Can be public; its matching private key must be protected |
| CA certificate | Certificate Authority certificate | Acts as trust anchor or intermediate to verify chains | Source and changes must be controlled because trusting a CA trusts certs it issues |

A typical truststore only needs the appropriate root/intermediate CAs. There is no need to place private keys into a truststore. Conversely, a keystore used to present identity must contain the private key matching the certificate.

Java supports multiple formats such as PKCS12 and JKS. PKCS12 is usually the best compatible choice for new deployments. Declare the correct store type and alias if a store contains multiple entries.

## 5. Certificate Chains and CA Trust

A server certificate is typically signed by an intermediate CA; the intermediate CA may be signed by a root CA. When the client receives a certificate, it must build a trust path from the leaf certificate up to a trust anchor present in its truststore.

Example:

```text
Config Server certificate (leaf)
        |
        v
Internal Issuing CA (intermediate)
        |
        v
Company Root CA (trust anchor)
```

Items to verify:

- The server sends all necessary intermediate certificates in the chain.
- The client's truststore contains the appropriate CA to build the chain.
- The certificate is neither expired nor before its validity start time.
- The certificate was issued for the proper extended key usage: server authentication (`serverAuth`) or client authentication (`clientAuth`) depending on its role.
- Signature algorithm, key size, and CA policy meet organizational standards.
- The certificate has not been revoked under the applicable revocation-checking policy.

Avoid importing only the leaf certificate into a truststore as a long-term solution when you have an internal CA and issuance workflow. Directly trusting a leaf certificate creates certificate pinning; when the certificate is reissued, clients may need truststore updates. Trusting the CA gives more flexible lifecycle management, provided you tightly control which CAs are trusted.

## 6. Hostname Verification with SAN

Clients do not only check the CA signature. They must also verify that the hostname in the Config Server URL matches an identity recorded in the certificate.

For example, the client connects to:

```text
https://config.example.internal
```

The server certificate needs a matching Subject Alternative Name (SAN), such as:

```text
DNS:config.example.internal
```

If the client connects using `config-server.internal` while the certificate only lists SAN `config.example.internal`, hostname verification can fail even if the certificate is signed by a trusted CA.

Principles:

- Prefer DNS SANs or IP SANs matching exactly how clients connect.
- Use a stable DNS name for Config Server instead of Pod IPs that change.
- If using a load balancer or reverse proxy, the certificate must match the hostname the client sees at the TLS termination endpoint.
- Do not rely on Common Name (CN) as a substitute for SAN in modern systems.
- Never disable hostname verification or install a trust-all manager to bypass errors.

A valid CA with a mismatched hostname must still be rejected. This check is essential to prevent a client from connecting to a different server holding a certificate signed by the same CA.

## 7. Configuring HTTPS on Config Server

If TLS is terminated directly at Config Server's embedded web server, Spring Boot uses `server.ssl.*` properties.

Example using a PKCS12 keystore:

```yaml
server:
  port: 8888
  ssl:
    enabled: true
    key-store: file:/run/secrets/config-server.p12
    key-store-type: PKCS12
    key-store-password: ${CONFIG_SERVER_KEYSTORE_PASSWORD}
    key-alias: config-server
    enabled-protocols:
      - TLSv1.3
      - TLSv1.2
```

This keystore must hold Config Server's private key and corresponding certificate chain. The certificate must include a SAN matching the hostname clients use in the URI.

If Config Server only needs one-way HTTPS, you do not need to configure `server.ssl.client-auth` or a truststore for client certificates. Clients verify the server certificate using the JVM default truststore or a client-side custom truststore.

When using a public CA trusted by the JVM, Config Client typically does not need a custom truststore. With an internal CA, distribute the CA certificate via a dedicated truststore to clients.

## 8. Configuring Config Client to Verify the Server Certificate

Spring Cloud Config Client supports TLS via the `spring.cloud.config.tls` namespace. The client must use an HTTPS URI and enable TLS support.

Example with an internal CA:

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal:8888"
  cloud:
    config:
      tls:
        enabled: true
        trust-store: file:/run/secrets/config-server-ca.p12
        trust-store-type: PKCS12
        trust-store-password: ${CONFIG_SERVER_TRUSTSTORE_PASSWORD}
```

In this example:

- `spring.config.import` points to Config Server over HTTPS.
- `spring.cloud.config.tls.enabled` turns on Config Client TLS support.
- `trust-store` holds the CA used to verify the server certificate.
- The client validates the chain and hostname before sending the configuration request.

If `spring.cloud.config.tls.trust-store` is omitted, Config Client falls back to the JVM default truststore. The default value for `key-store-type` and `trust-store-type` in Config Client TLS settings is `PKCS12`. If no password is specified, the default configuration assumes an empty password; in production, configure passwords explicitly according to your organization's secret management standards.

With legacy bootstrap, the URI and Config Client properties may reside in `bootstrap.yml`; with the Config Data API, use `spring.config.import`. Property placement must match the startup mechanism and Spring Cloud version in use.

## 9. Configuring mTLS on Config Server

To require clients to present a certificate, Config Server needs:

1. A server keystore containing the server private key and certificate chain.
2. A server truststore containing the CA allowed to sign client certificates.
3. `server.ssl.client-auth: need` to require a client certificate during the TLS handshake.

Example:

```yaml
server:
  port: 8888
  ssl:
    enabled: true
    key-store: file:/run/secrets/config-server.p12
    key-store-type: PKCS12
    key-store-password: ${CONFIG_SERVER_KEYSTORE_PASSWORD}
    key-alias: config-server
    trust-store: file:/run/secrets/config-client-ca.p12
    trust-store-type: PKCS12
    trust-store-password: ${CONFIG_CLIENT_TRUSTSTORE_PASSWORD}
    client-auth: need
    enabled-protocols:
      - TLSv1.3
      - TLSv1.2
```

`client-auth` has three common options:

| Value | Behavior |
| --- | --- |
| `none` | Do not request a client certificate at the TLS layer |
| `want` | Request a client certificate, but may proceed if the client sends none, depending on server implementation |
| `need` | Require the client to present a valid certificate |

When using `need`, a client without a certificate or with a certificate untrusted by the server's truststore will fail to complete the handshake. The server truststore must contain the CA that issues client certificates; do not confuse it with the client-side truststore used to trust the server.

## 10. Configuring mTLS on Config Client

The client needs a truststore to verify Config Server and a keystore to present its client identity.

Example:

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal:8888"
  cloud:
    config:
      tls:
        enabled: true
        trust-store: file:/run/secrets/config-server-ca.p12
        trust-store-type: PKCS12
        trust-store-password: ${CONFIG_SERVER_TRUSTSTORE_PASSWORD}
        key-store: file:/run/secrets/orders-client.p12
        key-store-type: PKCS12
        key-store-password: ${ORDERS_CLIENT_KEYSTORE_PASSWORD}
        key-password: ${ORDERS_CLIENT_KEY_PASSWORD}
```

The client keystore must contain the client private key and a certificate chain signed by a CA trusted by the server. The client truststore contains the CA verifying the server certificate. The two stores can hold different CAs because each side verifies its peer in a different direction.

Do not reuse the same client private key across all applications when services need distinct identities. Issuing per-service certificates makes revocation, auditing, and authorization much clearer.

## 11. Summary Table: Which Store Goes Where?

| Scenario | Config Server | Config Client |
| --- | --- | --- |
| One-way HTTPS | Keystore with server key/certificate | Truststore with server CA or JVM default truststore |
| mTLS | Server keystore; truststore with CA signing client certs; `client-auth=need` | Truststore with server CA; keystore with client key/cert; `spring.cloud.config.tls.enabled=true` |
| Server uses public CA | Server keystore with complete chain | Usually JVM default truststore if CA is already trusted |
| Server uses internal CA | Server keystore with cert issued by internal CA | Custom truststore containing the internal CA |
| TLS terminated at reverse proxy | Proxy holds server key/cert; backend protected via network policy or internal TLS | Client verifies proxy's certificate against configured public/internal hostname |

The most common confusion is thinking a truststore holds a process's own private key. It only specifies which CAs or certificates the process accepts when verifying a peer.

## 12. TLS Termination at a Reverse Proxy or Load Balancer

Many systems terminate TLS at an ingress, API gateway, or load balancer rather than Config Server's embedded web server.

```mermaid
flowchart LR
    Client[Config Client] -->|HTTPS + server verification| Proxy[Ingress / reverse proxy]
    Proxy -->|HTTP or internal TLS| Config[Config Server]
    Config --> Repo[(Git / backend)]
```

When a proxy terminates TLS:

- The server certificate verified by clients lives on the proxy.
- `server.ssl.*` on Config Server might not be used for client traffic if the proxy-to-server hop uses HTTP.
- Protect the internal hop with network policies, a private network, or separate internal TLS/mTLS if it traverses an untrusted zone.
- If mTLS is verified at the proxy, the proxy must validate the client certificate and forward the identity to the backend over a trusted channel.
- Config Server must never trust client-identity headers submitted directly by arbitrary external sources; accept headers only from the authenticated proxy and block direct bypass paths.

Do not layer TLS on both proxy and server arbitrarily without clearly defining where TLS terminates. Diagram every hop and identify which party is responsible for verifying certificates on each connection.

## 13. Inspecting and Validating Keystores/Truststores

In production, certificates are typically issued by an internal or public CA following organizational workflows. The commands below show how to inspect store contents and certificates; they do not replace a PKI provisioning process.

### Listing Entries in PKCS12

```bash
keytool -list -v \
  -keystore config-server.p12 \
  -storetype PKCS12
```

Check aliases, entry types, certificate chains, and expiration dates. For a keystore, confirm the identity entry includes a private key. For a truststore, confirm the required trusted CAs have been imported.

### Inspecting Certificate SAN and Validity Dates

```bash
openssl x509 -in config-server.crt -noout -subject -issuer -dates -ext subjectAltName
```

The output should show the hostname clients connect with listed in the SAN. Also verify the issuer and `notBefore`/`notAfter` timestamps.

### Testing the Certificate Chain with OpenSSL

```bash
openssl s_client \
  -connect config.example.internal:8888 \
  -servername config.example.internal \
  -CAfile company-root-ca.pem \
  -showcerts \
  -verify_return_error
```

`-servername` sends the SNI matching the hostname. `-CAfile` supplies the CA to verify the chain. `-verify_return_error` makes verification failures fail explicitly in the output. Check the final verification line and the certificate details returned by the server.

### Testing mTLS

```bash
openssl s_client \
  -connect config.example.internal:8888 \
  -servername config.example.internal \
  -CAfile company-root-ca.pem \
  -cert orders-client.crt \
  -key orders-client.key \
  -verify_return_error
```

This command presents the client certificate and private key during the handshake. Only use key files provisioned for the test environment and protect them with appropriate file permissions.

### Testing with curl

One-way HTTPS with an internal CA:

```bash
curl --cacert company-root-ca.pem \
  https://config.example.internal:8888/orders/prod/main
```

mTLS with a PEM client certificate:

```bash
curl --cacert company-root-ca.pem \
  --cert orders-client.crt \
  --key orders-client.key \
  https://config.example.internal:8888/orders/prod/main
```

Never use `curl -k` or `--insecure` to conclude TLS is configured properly. Those flags disable certificate verification and can mask trust chain or hostname errors.

## 14. Diagnosing Common TLS Errors

| Error / Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| `PKIX path building failed` | Client cannot build a chain to a trusted CA | Check truststore, root/intermediate CAs, and chain sent by server |
| `unable to find valid certification path` | JVM does not trust the CA issuing the server cert | Import the proper CA into the truststore or use the right JVM truststore |
| `No subject alternative DNS name matching ...` | URL hostname missing from SAN | Reissue certificate with the right SAN or use the matching DNS name |
| `certificate has expired` | Certificate expired | Issue and deploy a new certificate; verify clock synchronization |
| `NotBefore` in the future | Certificate not yet valid or clock skew | Check system time and certificate issuance timestamps |
| `bad_certificate` or handshake rejected in mTLS | Invalid client cert or server does not trust issuing CA | Check client keystore, chain, EKU, and server truststore |
| `certificate_required` | Server requires client cert but client did not send one | Configure client keystore and enable `spring.cloud.config.tls.enabled` |
| `handshake_failure` | Protocol/cipher mismatch, certificate issue, or TLS policy mismatch | Check TLS logs on both sides, supported protocols, and ciphers |
| Client connects via proxy but fails directly | Different TLS termination or trust chain along the two paths | Identify hostname, certificate, and trust boundary of each hop |
| Only some replicas fail TLS | Replicas mount different truststore/keystore versions or stale certs | Compare secret versions, non-sensitive file hashes, and rollout timing |

Never log private keys, passwords, or full secrets while troubleshooting. If enabling JVM SSL debugging briefly, restrict the environment, protect the logs, and turn it off once sufficient evidence is collected.

## 15. Managing and Rotating Certificates

Certificates expire. Without monitoring and replacement procedures, Config Clients can suddenly fail to start or lose the ability to refresh configuration when a certificate expires.

A CA or server certificate rotation procedure should follow these steps:

1. Issue the new CA/certificate through the PKI workflow.
2. If changing CAs, update client truststores to trust the new CA before the server switches certificates.
3. During the transition window, the truststore can hold both the old and new CAs if policy permits.
4. Deploy the new server certificate with accurate SAN, EKU, chain, and validity dates.
5. Verify TLS connectivity from every client group and deployment network.
6. Once all clients have migrated, remove the old CA from truststores on schedule.
7. For mTLS, rotate client certificates similarly and ensure the server truststore trusts the new CA before clients present new certificates.
8. Revoke old certificates if compromised or no longer authorized.

Monitor expiration dates for server certificates, client certificates, intermediate CAs, and trust anchors alike. Define clear renewal ownership and alert thresholds early enough to act.

Whether updating a certificate in a keystore takes effect immediately or requires a restart depends on the web server, how secrets are mounted, and the reload mechanism in use. If hot reload is not verified, roll out changes via a controlled rolling restart and check each instance's health.

## 16. Security Mistakes to Avoid

- Using plain HTTP for Config Client connections over an untrusted network.
- Enabling HTTPS while disabling hostname verification or trusting all certificates.
- Checking only CA signature without verifying SAN.
- Checking private keys, keystore passwords, or truststore passwords into Git.
- Sharing one client private key across all services when distinct identities are needed.
- Confusing the server truststore with the client truststore in mTLS.
- Importing only the leaf certificate when operations require CA trust and rotation support.
- Setting `server.ssl.client-auth=need` without provisioning client certificates and the proper truststore.
- Assuming mTLS automatically authorizes configuration reads per application.
- Letting a reverse proxy verify mTLS while still allowing clients to reach the backend directly, bypassing the proxy.
- Failing to monitor certificate expiration and failing to rehearse rotate/rollback procedures.

## 17. TLS/mTLS Deployment Checklist for Config Server

- [ ] Config Server is accessed over HTTPS using a stable hostname.
- [ ] Server keystore contains the proper private key and certificate chain.
- [ ] Server certificate includes a SAN matching the hostname in Config Client URIs.
- [ ] Client truststore contains the appropriate CA or the JVM default truststore already trusts it.
- [ ] Clients do not disable certificate or hostname verification.
- [ ] If using mTLS, the server has a truststore trusting the CA that signs client certificates.
- [ ] If using mTLS, `server.ssl.client-auth` matches policy (`want` or `need`).
- [ ] Config Client has a keystore with client cert/private key and `spring.cloud.config.tls.enabled=true` when mTLS is required.
- [ ] Certificates have appropriate validity periods, EKU, and key usage.
- [ ] TLS protocols/ciphers conform to current security policy.
- [ ] Private keys and passwords are provided via a secret manager or secret volume, never committed to Git.
- [ ] If TLS terminates at a proxy, every hop and trust boundary is protected.
- [ ] Tested with `openssl s_client` or `curl` with certificate verification enabled.
- [ ] Verified from each environment/replica that Config Client successfully retrieves configuration.
- [ ] Expiry alerting, rotation procedures, and certificate rollback plans are in place.
- [ ] Config Server HTTP authentication and authorization remain configured separately.

## 18. References

- [Spring Cloud Config — Client-Side TLS](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — Security and TLS/HTTPS](https://docs.spring.io/spring-cloud-config/reference/server/security.html)
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [Spring Boot — Common Application Properties (`server.ssl.*`)](https://docs.spring.io/spring-boot/appendix/application-properties/)
