# TLS, Certificate Verification, and Secure Connection Configuration

Spring Data Neo4j uses the Neo4j Java Driver to exchange data with the DBMS over the Bolt protocol. If an application connects remotely over an unencrypted channel, credentials, Cypher statements, and returned data can be observed or tampered with in transit. TLS protects the transport channel, while certificate verification ensures the application knows it is connecting to the right Neo4j server.

A secure connection requires multiple coordinated layers: the server enables TLS on Bolt, the server certificate is valid, the application trusts the issuing CA, the hostname is verified, and the application still uses Neo4j user authentication. Spring Boot provides properties under the `spring.neo4j.security` prefix to configure most TLS requirements without manually creating a Driver.

After this lesson, you will be able to:

- Distinguish between TLS encryption, certificate verification, user authentication, and mutual TLS.
- Choose `bolt+s`, `neo4j+s`, or a dedicated trust configuration for an internal CA.
- Explain why `+ssc` encrypts data without verifying server identity.
- Configure Spring Boot to use the system CA or a custom CA.
- Enable TLS for Bolt on the Neo4j side and require all clients to use encrypted connections.
- Inspect the certificate chain, SANs, validity period, and private key.
- Test connections using OpenSSL and the Neo4j Java Driver.
- Plan certificate rotation and troubleshoot common TLS errors.

## 1. What Does TLS Protect?

TLS (Transport Layer Security) establishes an encrypted transport channel between the application and Neo4j. During the TLS handshake, the client and server negotiate encryption parameters, and the client inspects the server certificate to verify the server's identity.

Three concepts must be kept distinct:

| Concept | Question Answered | Mechanism |
|---|---|---|
| Transport encryption | Can others read data in transit over the network? | TLS encrypts traffic |
| Server certificate verification | Is the client talking to the right Neo4j server? | Checking certificate chain, CA, and hostname |
| User authentication | Who is allowed to log in and query the database? | Neo4j authentication token, e.g., username/password |

TLS does not replace Neo4j authentication and authorization. An encrypted connection must still use an application account with the minimum required privileges. TLS also only protects data in transit; it does not replace disk encryption, backup protection, or file access controls.

### One-Way TLS and Mutual TLS

In the common configuration, the server sends its certificate for the client to verify. The client then authenticates using a Neo4j token. This is one-way TLS with server authentication.

Mutual TLS (mTLS) adds a client certificate: the server also verifies the calling application's identity. With Neo4j, a client certificate can be used as an additional authentication factor alongside an authentication token. mTLS does not mean disabling username/password.

## 2. Choosing the Right Bolt URI Scheme

The Neo4j Java Driver determines its encryption and trust policy from the URI scheme. The two main scheme families are `neo4j` and `bolt`:

| URI Scheme | TLS Encryption | Server Certificate Verification | Routing |
|---|---|---|---|
| `bolt://` | Not enabled by default | No | Direct connection to a single server |
| `bolt+s://` | Yes | Yes, against system CA | Direct connection to a single server |
| `bolt+ssc://` | Yes | Skips certificate checks | Direct connection to a single server |
| `neo4j://` | Not enabled by default | No | Routing enabled |
| `neo4j+s://` | Yes | Yes, against system CA | Routing enabled |
| `neo4j+ssc://` | Yes | Skips certificate checks | Routing enabled |

Choose the scheme based on topology:

- Use `neo4j+s://` when the application connects to a cluster or a deployment requiring routing. The Driver receives a routing table and can route queries to appropriate members.
- Use `bolt+s://` when you need a direct connection to a specific Neo4j machine, such as a standalone instance or a fixed endpoint.
- Use `+ssc` only in isolated development environments when testing with self-signed certificates. This scheme still encrypts traffic but does not verify server identity against a CA; an intermediary machine could impersonate the server.
- Avoid `bolt://` and `neo4j://` for remote access across untrusted networks.

For Neo4j Aura, the scheme is typically provided as `neo4j+s://`. For self-managed Neo4j, administrators must confirm that the Bolt endpoint has TLS enabled and which scheme clients must use. The Driver cannot auto-discover the security policy before connecting.

### How Does `+s` Differ from `+ssc`?

`+s` requires TLS and validates the certificate chain against CAs trusted by the system. `+ssc` also requires TLS, but accepts the certificate without verifying its identity against a CA. Therefore, seeing encrypted traffic alone is not enough to conclude that a connection is protected against server impersonation.

If your organization uses an internal CA, do not downgrade to `+ssc`. Provide that CA to the application through a trust store or Spring Boot's custom trust configuration.

## 3. What Must a Server Certificate Satisfy?

A server certificate is an X.509 certificate containing the server's public key and identity details. The corresponding private key is kept on the Neo4j server. The client receives the certificate during the TLS handshake and verifies:

1. The certificate is within its validity period.
2. The certificate chain leads to a CA trusted by the client.
3. The certificate was issued for server authentication.
4. The hostname the application uses in the URI matches a Subject Alternative Name (SAN) on the certificate.

SANs are critical for identifying the DNS names or IP addresses covered by the certificate. For example, if the application connects to `graph.internal.example`, the certificate must include the matching DNS SAN. If the client uses an IP address, the certificate needs a matching IP SAN; a DNS SAN does not automatically match an IP address.

For a Neo4j cluster, every hostname advertised by the routing table that the Driver actually connects to must be validated by the corresponding certificate. A certificate containing only the initial load balancer's hostname may not be sufficient if the Driver is redirected to cluster member hostnames.

### Certificate Chain and CA

A certificate chain typically consists of the server (leaf) certificate and intermediate certificates leading up to a root CA. The CA can be a public CA or an organization's internal CA. The client only needs to trust the appropriate CA to verify the chain's signatures.

The chain file on the server is typically concatenated in order: the server certificate first, followed by intermediate certificates and the root CA. Use the proper PEM format and verify the chain from the application host itself.

Never place the server's private key inside the application. The client only needs the CA certificate or trust bundle to verify the server. The private key must remain on the Neo4j server with read permissions restricted to the Neo4j service account.

Neo4j requires certificates in PEM format. The private key should be in PKCS #8 PEM format. If a certificate was issued in DER format, convert it to PEM before configuring it.

## 4. Configuring Spring Boot When the Server Uses a Public CA

If the Neo4j certificate is signed by a CA already present in the OS/JVM trust store, you can use a URI with the `+s` suffix:

~~~yaml
spring:
  neo4j:
    uri: neo4j+s://graph.example.com:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
~~~

Or if the application connects directly to a single instance:

~~~yaml
spring:
  neo4j:
    uri: bolt+s://graph.example.com:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
~~~

In this example:

- `spring.neo4j.uri` selects the endpoint and TLS scheme.
- `spring.neo4j.authentication.username` and `password` supply the Neo4j login credentials.
- `+s` enforces encryption and certificate verification against the system CA store.

Do not commit passwords into the repository. Use an environment variable or the deployment environment's secret manager:

~~~yaml
spring:
  neo4j:
    uri: neo4j+s://graph.example.com:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
~~~

Set the `NEO4J_PASSWORD` environment variable in your secret store, container runtime, or deployment platform. Do not write secret values into logs or diagnostics.

## 5. Configuring Spring Boot with an Internal CA

If the server uses a certificate issued by a company's private CA, you can configure the trust strategy and CA file via Spring Boot's Neo4j properties. In this approach, leave the URI scheme as `bolt://` or `neo4j://`; Spring Boot enables TLS and specifies the trusted CA.

Example `application.yml` using routing:

~~~yaml
spring:
  neo4j:
    uri: neo4j://graph.internal.example:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
    security:
      encrypted: true
      trust-strategy: trust-custom-ca-signed-certificates
      cert-file: /etc/neo4j/trust/company-root-ca.pem
      hostname-verification-enabled: true
~~~

An example connecting directly to a single instance can change the URI to `bolt://graph.internal.example:7687`.

Property meanings:

| Property | Meaning |
|---|---|
| `spring.neo4j.security.encrypted` | Requires the Driver to use encrypted traffic |
| `spring.neo4j.security.trust-strategy` | Selects how the server certificate is verified |
| `spring.neo4j.security.cert-file` | PEM file containing the trusted CA certificate when using a custom CA |
| `spring.neo4j.security.hostname-verification-enabled` | Checks whether the hostname used by the client matches the server certificate |

Trust strategy values supported by Spring Boot:

| Configuration Value | Meaning |
|---|---|
| `trust-system-ca-signed-certificates` | Trusts certificates verified through the system trust store |
| `trust-custom-ca-signed-certificates` | Trusts certificates signed by the CA in the configured file |
| `trust-all-certificates` | Accepts all certificates; use only in very restricted testing scenarios |

The default value of `hostname-verification-enabled` is `true`. Keep hostname verification enabled. When using a custom CA, the `cert-file` must contain the CA certificate or an appropriate CA bundle, and the file must exist on the application process's filesystem (including inside the container if containerized).

These properties belong to modern Spring Boot Neo4j configuration. Check your Spring Boot version and project configuration metadata before copying this configuration to an older version.

### Do Not Mix Both TLS Configuration Approaches

There are two ways to express TLS policy:

- A `+s` or `+ssc` URI scheme implicitly selects the encryption and trust policy.
- A suffix-free scheme combined with `spring.neo4j.security.*` lets Spring Boot configure encryption and trust strategy.

Choose one approach consistently. Do not declare conflicting settings, such as a URI requiring CA verification while another setting trusts all certificates. When a custom CA is needed, use a suffix-free URI and configure `encrypted`, `trust-strategy`, `cert-file`, and hostname verification as shown in the example.

## 6. Enabling TLS on the Neo4j Server

The client cannot enable TLS on its own if the server's Bolt connector is not configured. For self-managed Neo4j, install the certificate and private key for the `bolt` SSL policy, then require the connector to accept only encrypted connections.

A typical directory structure:

~~~text
NEO4J_HOME/
  certificates/
    bolt/
      private.key
      public.crt
      trusted/
      revoked/
~~~

`public.crt` contains the server certificate and required chain. `private.key` is the corresponding private key. The `trusted` directory is used when the server must verify client certificates in mTLS; `revoked` holds certificate revocation lists if used.

In `neo4j.conf`:

~~~properties
dbms.ssl.policy.bolt.enabled=true
dbms.ssl.policy.bolt.base_directory=certificates/bolt
dbms.ssl.policy.bolt.private_key=private.key
dbms.ssl.policy.bolt.public_certificate=public.crt
dbms.ssl.policy.bolt.client_auth=NONE

server.bolt.enabled=true
server.bolt.tls_level=REQUIRED
~~~

Role of each property:

- `dbms.ssl.policy.bolt.enabled=true` enables the SSL policy for Bolt.
- `private_key` and `public_certificate` point to the server's key/certificate pair.
- `client_auth=NONE` selects one-way TLS where the server does not require a client certificate.
- `server.bolt.tls_level=REQUIRED` accepts only TLS connections and rejects unencrypted Bolt.

The `OPTIONAL` value allows both encrypted and unencrypted connections. It can be helpful during a controlled migration phase, but it does not guarantee all clients use TLS. For production environments, set `REQUIRED` once all clients have migrated to secure URIs/configurations. By default, Bolt encryption may be disabled if the SSL policy and TLS level are not configured.

### Protecting the Private Key

The private key only needs to be readable by the account running Neo4j. For example, on Linux, file permissions can be restricted to the owner such as `0400`, while the public certificate can have broader read permissions. Do not grant private key read access to unnecessary users, and never place the private key in Git or application images.

If the private key is encrypted with a passphrase, configure the passphrase via an appropriate secret mechanism. Avoid writing passphrases directly into widely readable configuration files.

Neo4j currently enables TLS 1.2 and TLS 1.3 by default. Only customize TLS versions or cipher suites when there is an explicit compatibility requirement; overly narrow settings can prevent the client and server from negotiating a common handshake suite.

## 7. HTTPS and Bolt Are Two Separate Channels

Spring Data Neo4j uses Bolt via the Neo4j Java Driver. Enabling TLS for Bolt does not automatically enable HTTPS for Neo4j Browser or the HTTP API.

| Channel | Default Port | Purpose |
|---|---:|---|
| Bolt | `7687` | Driver, Cypher Shell, and application access |
| HTTP | `7474` | Unencrypted Neo4j Browser/HTTP API |
| HTTPS | `7473` | Encrypted Neo4j Browser/HTTP API |

If your organization allows remote access to Browser or the HTTP API, configure a separate SSL policy for `https`, set `server.https.enabled=true`, and consider disabling the HTTP connector with `server.http.enabled=false`. The HTTPS policy is independent of the Bolt SSL policy.

In a cluster, encrypting Bolt client traffic also does not automatically configure encryption for intra-cluster or backup traffic. Those channels have their own SSL policies and settings; enable them according to your deployment architecture and the Neo4j security checklist.

## 8. Inspecting Certificates Before Starting the Application

Before troubleshooting Spring Boot, verify the certificate and private key files.

Inspect subject, issuer, validity dates, and SANs:

~~~bash
openssl x509 -in public.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Verify the private key:

~~~bash
openssl pkey -in private.key -check -noout
~~~

Check that the required hostname appears in the SAN. For example, if the application uses `graph.internal.example`, the certificate must validate that hostname. If there is a load balancer, routing, or multiple server advertised addresses, verify every hostname the client will connect to.

If you need to check whether the certificate and private key match, compare the public key extracted from the certificate and from the private key using OpenSSL. Do not upload private keys to online checker tools or attach them to tickets.

## 9. Testing the TLS Handshake from the Application Host

You can use OpenSSL to inspect the server certificate and verify the CA chain from the host running the application:

~~~bash
openssl s_client \
  -connect graph.internal.example:7687 \
  -servername graph.internal.example \
  -CAfile company-root-ca.pem \
  -verify_return_error \
  -verify_hostname graph.internal.example \
  -showcerts
~~~

Important flags:

- `-connect` specifies the hostname and Bolt port.
- `-servername` sends SNI so the server selects the appropriate certificate.
- `-CAfile` specifies the CA bundle trusted by the client.
- `-verify_return_error` tells OpenSSL to return an error if verification fails.
- `-verify_hostname` checks the server hostname against the certificate.
- `-showcerts` displays the certificates sent by the server during the handshake.

This command tests the TLS handshake and certificate chain; it does not log in to Neo4j or execute Cypher. After TLS succeeds, you still need to test authentication and database access permissions using the Driver.

## 10. Testing Connectivity with the Neo4j Java Driver

A standalone smoke test can verify that the Driver completes the handshake and is using encryption:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public class Neo4jTlsSmokeTest {

    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String username = System.getenv("NEO4J_USERNAME");
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri,
                AuthTokens.basic(username, password))) {

            driver.verifyConnectivity();

            if (!driver.isEncrypted()) {
                throw new IllegalStateException(
                    "Neo4j connection is not encrypted"
                );
            }
        }
    }
}
~~~

If using a `+s` URI, the scheme instructs the Driver to validate the CA against the system trust store. If using Spring Boot custom CA properties, test within the actual application context that creates the Driver configured with `encrypted=true`, the custom CA, and hostname verification.

In a Spring Boot application, you can verify this via a health check or an integration test that calls `Driver.verifyConnectivity()` on the injected Driver bean. The test should run from the same network namespace and with the same filesystem containing the CA bundle as the production application.

## 11. Mutual TLS (mTLS) When Client Verification Is Also Required

mTLS is appropriate when the server must verify the calling application's identity using a client certificate in addition to username/password. General sequence:

1. The server enables TLS and sets `dbms.ssl.policy.bolt.client_auth=REQUIRE`.
2. The client's public certificate is placed in the `certificates/bolt/trusted` directory on the server.
3. The application holds the client certificate and corresponding private key.
4. The Driver connects over a TLS URI (`+s` or `+ssc`) and presents the client certificate during the handshake.
5. The application still supplies a Neo4j authentication token, unless the server is configured not to require authentication.

The Neo4j Java Driver provides `ClientCertificateManagers` to manage client certificates, including rotation support. Example of creating a manager:

~~~java
import java.io.File;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.ClientCertificateManagers;
import org.neo4j.driver.ClientCertificates;
import org.neo4j.driver.GraphDatabase;

var certificate = ClientCertificates.of(
    new File("/run/secrets/neo4j-client.crt"),
    new File("/run/secrets/neo4j-client.key")
);

var certificateManager =
    ClientCertificateManagers.rotating(certificate);

try (var driver = GraphDatabase.driver(
        "neo4j+s://graph.example.com:7687",
        AuthTokens.basic(username, password),
        certificateManager)) {

    driver.verifyConnectivity();
}
~~~

This is an example of using the Driver directly. If Spring Boot auto-configures the Driver for SDN, integrate `ClientCertificateManager` into the Driver managed by the application context rather than creating a separate Driver not used by SDN. According to current Driver documentation, mTLS is not supported on Neo4j Aura.

Do not confuse `cert-file` in Spring Boot configuration with a client certificate. `spring.neo4j.security.cert-file` is the CA file used to trust the server certificate; the client certificate and private key for mTLS have a different lifecycle and purpose.

## 12. Certificate Rotation

Certificates have an expiration date, so a renewal process must exist before they expire. A rotation rollout coordinates the server, client trust stores, and cluster members:

1. Issue a new certificate with the correct SANs for the hostnames used by the application.
2. Verify the certificate chain, expiration date, and private key/public certificate pair.
3. Update the client-side CA trust bundle if the issuing CA changed.
4. Deploy the new certificate to the Neo4j servers/cluster members.
5. Verify the TLS handshake using the hostname and new CA bundle.
6. Monitor new connections, handshake errors, and cluster health before removing the old certificate.

With Neo4j versions from 2025.03 onward supporting dynamic TLS reload, you can enable:

~~~properties
dbms.security.tls_reload_enabled=true
~~~

This setting must be enabled beforehand and applies according to version requirements. After updating the certificate and SSL policy on the servers, run the reload procedure on each member:

~~~cypher
CALL dbms.security.reloadTLS()
~~~

Connections established before the reload are not immediately severed; new connections will use the new certificate. Therefore, test new connections and continue monitoring the old connection pool during the transition window. For Neo4j versions that do not support dynamic reload, follow a restart procedure appropriate for your topology.

When rotating a CA, include a transition period where the application trusts both the old and new CAs, and remove the old CA only after all servers are presenting the new certificate chain. For mTLS, the client certificate manager supports `.rotate()` so new connections use the new client certificate.

## 13. Common TLS Errors and How to Diagnose Them

| Symptom | Common Cause | What to Check |
|---|---|---|
| `PKIX path building failed` | Client cannot find a trusted CA to build the certificate chain | Check CA bundle, intermediate certificates, and trust strategy |
| `No subject alternative DNS name matching ...` | Hostname in URI does not match the server certificate's SAN | Use a hostname present in the SAN or reissue the certificate |
| `CertificateExpiredException` | Server or CA certificate has expired | Check `notAfter`, renew, and deploy the new chain |
| `SSLHandshakeException` | Incompatible TLS level, protocol, certificate, or trust policy | Check server SSL policy, client URI, and handshake logs |
| Connection refused before handshake | Bolt not enabled, wrong port, or blocked by firewall | Check `server.bolt.enabled`, listen address, and port `7687` |
| Server rejects client certificate | mTLS requires a certificate but client sends none or it is untrusted | Check `client_auth`, client cert, and `trusted` directory |
| Connection succeeds but login fails | TLS is fine, but Neo4j credentials or privileges are wrong | Check authentication token and user privileges |

When deep logging is needed, you can temporarily enable TLS debugging on the JVM:

~~~properties
server.jvm.additional=-Djavax.net.debug=ssl:handshake
~~~

TLS logs are very verbose and can grow rapidly with connection count. Enable them only during the diagnostic window, restrict log access, and turn them off immediately after collecting the needed information. Do not leave verbose logging that could expose credentials or sensitive data enabled long-term in production.

## 14. Secure Connection Configuration Checklist

Before releasing an SDN application that connects remotely to Neo4j, verify:

- [ ] The Bolt connector has an SSL policy enabled and `server.bolt.tls_level=REQUIRED`.
- [ ] The application uses `neo4j+s` or `bolt+s`, or uses Spring Boot security properties with encryption enabled.
- [ ] The CA that issued the server certificate is in the system trust store or the application's custom CA bundle.
- [ ] The hostname used in the URI matches the certificate's SAN.
- [ ] The certificate is valid (not expired) and the full chain is present.
- [ ] The private key is readable only by the Neo4j service account.
- [ ] The Neo4j password and passphrase are stored in a secret manager/environment, not committed.
- [ ] The application user has the minimum required privileges.
- [ ] `+ssc`, `trust-all-certificates`, or disabled hostname verification are not used in production.
- [ ] If using a cluster, all advertised hostnames have valid certificates.
- [ ] A renewal/rotation process and expiration monitoring are in place.
- [ ] If using mTLS, the client certificate is managed separately and the server trusts only the required client certificates/CAs.

## 15. Common Mistakes

**Changing only the URI to `bolt+s` while the server has not enabled TLS.** The client requires TLS, but the server only accepts unencrypted Bolt. Configure the SSL policy and TLS level on the server first.

**Using `+ssc` in production because of self-signed certificates.** Traffic is encrypted, but the client does not verify server identity. Use an internal CA and configure custom CA trust.

**Disabling hostname verification to silence SAN errors.** This removes an important verification layer. Issue a certificate with a SAN matching the real hostname and keep verification enabled.

**Confusing `cert-file` with the server certificate.** This file belongs to client-side trust configuration. The server certificate and private key are installed on the Neo4j server.

**Using a CA certificate without the intermediate chain.** The client may fail to build a chain up to the root CA. Install the full intermediate chain and verify with OpenSSL.

**Using `bolt+s` with a routing cluster.** This scheme connects directly to a single host; for a routing cluster, use `neo4j+s` and ensure certificate SANs match the advertised addresses.

**Enabling TLS on Bolt but forgetting HTTPS or cluster channels.** Each channel has its own SSL policy. Verify all channels that the system actually uses.

**Treating mTLS as a complete replacement for authentication tokens.** The client certificate is an additional factor in standard configurations. Continue using Neo4j tokens and user authorization.

**Replacing certificates without updating trust stores or connection pools.** Existing connections may continue working while new connections fail. Plan a rotation with a transition period and test the new handshake.

## 16. Self-Check

1. What two distinct problems do TLS traffic encryption and certificate verification solve?
2. How do `bolt+s` and `neo4j+s` differ in routing capability?
3. Why is `+ssc` unsuitable for production even though traffic is encrypted?
4. How do the certificate chain, CA, and SAN participate in server verification?
5. Which properties does Spring Boot use to enable TLS, select a custom CA, and enable hostname verification?
6. Why is `server.bolt.tls_level=REQUIRED` important on the Neo4j side?
7. How does TLS for Bolt differ from HTTPS and intra-cluster encryption?
8. How does mTLS differ from server certificate verification?
9. What should you check when encountering `PKIX path building failed`?
10. Why must client trust store updates and server certificate updates be coordinated during rotation?

**Hands-on exercise:** Set up a self-managed Neo4j instance with Bolt TLS using a certificate signed by an internal CA. Configure the server with the `bolt` SSL policy and `server.bolt.tls_level=REQUIRED`. In a Spring Boot application, configure `spring.neo4j.security.encrypted=true`, `trust-strategy=trust-custom-ca-signed-certificates`, the `cert-file` path to the CA bundle, and keep hostname verification enabled. Inspect the certificate SAN, chain, and validity dates using OpenSSL; then call `Driver.verifyConnectivity()` and confirm `Driver.isEncrypted()`. Try an incorrect hostname, an untrusted CA, and an unencrypted URI one by one to observe the errors. Finally, simulate a CA/certificate replacement workflow and document the steps for rotation, reload, and verifying new connections.

## References

- [Neo4j Java Driver Manual — Advanced connection information](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Java Driver API — Config.TrustStrategy](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.TrustStrategy.html)
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Spring Boot API — Neo4jProperties.Security](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/neo4j/autoconfigure/Neo4jProperties.Security.html)
- [Spring Boot API — Neo4jProperties.Security.TrustStrategy](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/neo4j/autoconfigure/Neo4jProperties.Security.TrustStrategy.html)
- [Neo4j Operations Manual — SSL framework](https://neo4j.com/docs/operations-manual/current/security/ssl-framework/)
- [Neo4j Operations Manual — Configure network connectors](https://neo4j.com/docs/operations-manual/current/configuration/connectors/)
- [Neo4j Operations Manual — Security checklist](https://neo4j.com/docs/operations-manual/current/security/checklist/)
