# Hostname Verification and Environment-Specific Certificate Handling

## Lesson Objectives

In **Spring Data LDAP**, a Java application accesses a directory using repositories or **LdapTemplate** to read, search, and modify entries carrying a DN, objectClass, and schema-defined attributes. When data includes user identities, groups, or credentials, the connection to the LDAP server must be protected with TLS. However, **encrypting the transport is not enough**: the client must also verify that it is actually talking to the intended server.

This lesson in the **TLS and Authentication** chapter focuses on **hostname verification** of the server certificate, **certificate trust chains**, and deploying certificates appropriately across **development, test/CI, staging, and production**.

After this lesson, you will be able to:

- Distinguish TLS, server certificate authentication, hostname verification, LDAP bind, and client certificate authentication.
- Explain why an LDAP URL must match a **Subject Alternative Name (SAN)** on the certificate; recognize name mismatches, expiration, and wrong-CA errors.
- Choose **LDAPS** or **StartTLS** appropriately for the context, ensuring password authentication only happens over a protected connection.
- Configure Spring Boot/Spring LDAP to use LDAPS and manage the JVM **truststore** without disabling certificate checks.
- Design CA and certificate lifecycles per environment, and test certificate rotation, connection reloading, and TLS failure scenarios.
- Analyze TLS errors before querying a repository or LdapTemplate, without confusing network/certificate errors with DN, schema, or LDAP filter errors.

## 1. What Does TLS Protect When an Application Accesses LDAP?

An LDAP connection typically carries sensitive information such as bind DNs, bind passwords, uids, emails, user names, profile attributes, and group memberships. Over plain LDAP on TCP without TLS, this data is at risk of eavesdropping or tampering in transit.

TLS provides three primary guarantees:

1. **Confidentiality:** data between client and server is encrypted.
2. **Integrity:** client and server detect unauthorized modification of data in transit.
3. **Peer authentication:** the client evaluates the server's certificate and service identity before sending sensitive data.

The third goal involves **two separate checks**:

- **Certificate path validation:** does the certificate have a valid signature chain up to a CA trusted by the client, is it within its validity period, and does it meet usage policies?
- **Hostname verification / endpoint identification:** does the certificate represent the exact server name in the URL the application intends to reach?

A certificate with a valid signature from a trusted CA issued for **mail.example.org** is still invalid for connecting to **ldap.example.org**. Conversely, a certificate listing **ldap.example.org** signed by an untrusted CA is also insufficient to establish a secure connection.

~~~mermaid
flowchart TD
    A["Spring LDAP / JNDI opens connection"] --> B["TLS handshake"]
    B --> C{"Certificate chain valid and trusted?"}
    C -->|No| X["Reject connection"]
    C -->|Yes| D{"URL hostname matches SAN?"}
    D -->|No| X
    D -->|Yes| E["TLS established"]
    E --> F["LDAP bind if authentication required"]
    F --> G["Repository / LdapTemplate search, CRUD"]
~~~

**Distinguishing TLS from LDAP bind:** TLS authenticates the server, whereas the **bind** operation allows the server to authenticate the application's user/service account (e.g., simple bind with DN and password, SASL, etc.). TLS **does not automatically authenticate an LDAP account**, and simple bind **does not replace server certificate verification**.

## 2. What in the Certificate Is the Hostname Compared Against?

Suppose the application configures:

~~~text
ldaps://ldap.example.org:636
~~~

The server certificate should contain a SAN with the corresponding DNS name:

~~~text
Subject: CN=Directory Service
Subject Alternative Name:
    DNS:ldap.example.org
    DNS:ldap01.example.org
~~~

When using the URL **ldaps://ldap.example.org:636**, the client must confirm that **ldap.example.org** matches an identity declared by the certificate. Factors typically verified include:

| Factor | What to Match | Example |
| --- | --- | --- |
| **DNS SAN** | The certificate must contain a SAN matching the DNS name in the URL | **ldap.example.org** |
| **IP SAN** | If the URL uses a literal IP, the certificate needs a matching IP SAN | **ldaps://192.0.2.20:636** requires IP SAN **192.0.2.20** |
| **Signature chain** | Leaf certificate → intermediate CA → trusted root CA | Organization's Root CA or public CA |
| **Validity period** | Certificate is not expired and not before Not Before | JVM and system clocks must be accurate |
| **Key usage / EKU** | Certificate is permitted for TLS server authentication | **serverAuth** when EKU is present, per JVM policy |
| **Client-connected name** | The name checked is the endpoint requested by the client | Aliases/DNS VIPs must also appear in SAN |

**Common Name (CN) should not be used as a substitute for SAN.** Modern configurations should place all official connection names in **subjectAltName** and verify them with a compliant client. A DNS CNAME record pointing to the real server does not automatically make the alias valid for certificate matching either.

### 2.1. Valid and Invalid Examples

| URL in Application | Server Certificate SAN | Conclusion |
| --- | --- | --- |
| **ldaps://ldap.example.org:636** | **DNS:ldap.example.org** | Name matches if other TLS conditions also pass |
| **ldaps://directory.internal.example.org:636** | **DNS:ldap01.internal.example.org** | Does not match alias **directory.internal.example.org** |
| **ldaps://192.0.2.20:636** | **DNS:ldap.example.org** | Insufficient: an IP URL requires a matching IP identity |
| **ldaps://ldap.example.org:636** | **DNS:ldap.example.org**, but CA untrusted | Must still reject due to certificate chain error |
| **ldaps://ldap.example.org:636** | SAN matches, but certificate is expired | Must still reject |

When using a load balancer or DNS round-robin, identify **where TLS terminates**. If the client handshakes directly with each backend, each backend must hold a certificate matching the name the client uses. If the load balancer terminates TLS and opens a new connection to the backend, **both hops**, access controls, and internal traffic protection must be evaluated.

### 2.2. Names in Container Environments

In Kubernetes or Docker, applications may connect to **ldap**, **ldap.default.svc.cluster.local**, or an internal FQDN. The certificate must contain the name **actually configured in the application URL**, not just the underlying physical machine name.

For example:

~~~text
spring.ldap.urls=ldaps://ldap.directory.svc.cluster.local:636
Certificate SAN: DNS:ldap.directory.svc.cluster.local
~~~

There is no need to switch to an IP address or disable hostname verification just because the service name is an internal hostname. Instead, use an internal CA and issue a certificate with the correct SAN.

## 3. LDAPS and StartTLS: Choosing the Right Protected Channel Setup

| Attribute | LDAPS | StartTLS |
| --- | --- | --- |
| Common URL | **ldaps://host:636** | **ldap://host:389** followed by a StartTLS extended operation |
| When TLS starts | From connection establishment | Upgrades an already-open LDAP connection to TLS |
| Certificate & hostname checks | During the TLS handshake | During TLS negotiation after StartTLS |
| Simple bind | Performed **after** the TLS channel is ready | Password sent **only after StartTLS succeeds** |
| Common mistake | Using an IP URL or certificate without a matching SAN | Configuring **ldap://** but forgetting to send StartTLS before bind |

**LDAPS and StartTLS are two alternative transport mechanisms** for standard LDAP connections. Do not send StartTLS as an extra default step on an already-encrypted LDAPS socket.

With StartTLS, letting a client automatically continue with an unencrypted bind when StartTLS is rejected is an **insecure downgrade**. The rule is **fail closed**: if TLS is required, never send credentials or continue queries on an un-upgraded connection.

In Spring Boot, replacing **ldaps://** with **ldap://** in the **spring.ldap.urls** property does not automatically guarantee StartTLS is negotiated. You must configure a **TLS authentication strategy/ContextSource** appropriate for Spring LDAP and your version, or implement explicit JNDI StartTLS with certificate/hostname verification.

## 4. Configuring LDAPS for Spring Boot and Spring Data LDAP

Spring Boot can auto-configure the LDAP ContextSource/LdapTemplate from properties:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-app,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Here:

- **urls** specifies the TLS-enabled server address and the hostname that will be verified.
- **base** is the root DN for LDAP operations (for example, searching under **ou=people** resolves to a full DN under **dc=example,dc=org**).
- **username** is the full bind DN of the service account, not a hostname.
- **password** comes from an environment variable/secret manager and is not stored in the repository.

Suppose the application uses a repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
~~~

Or uses LdapTemplate:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Placed inside a service where the ldapTemplate bean is injected.
List<String> names = ldapTemplate.search(
        query().base("ou=people")
            .attributes("cn")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is("an"),
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("cn").get()
);
~~~

Both APIs use **the same underlying configured LDAP connection**. If TLS or hostname verification fails, the application cannot complete the query: that is a connection/trust error, not an LDAP filter syntax error or Java entry mapping error.

### 4.1. Distinguishing Truststore and Keystore

In Java applications, these terms frequently appear:

| Concept | Contents and Purpose | Who Uses It? |
| --- | --- | --- |
| **Server certificate** | Certificate presented by the LDAP server during the TLS handshake | LDAP server |
| **CA certificate** | CA certificate used to verify signatures/certificate chains | Client needing to trust the CA that issued the server certificate |
| **Truststore** | Store of certificates/trust anchors the JVM uses to decide which servers to trust | Spring LDAP application |
| **Client keystore** | Client certificate and private key when mutual TLS is used | Application when the server requires a client certificate |
| **JVM default truststore** | Default trust store of the JDK or managed environment | Usable if the CA is already trusted |

**The truststore does not hold the LDAP server's private key.** Only when the LDAP server requires **mTLS** does the client need its own certificate and private key; that is a different requirement from simply verifying the server certificate. Do not confuse the truststore used to *trust the server* with a keystore holding the *client's identity*.

### 4.2. Creating a Dedicated Truststore for the Application

If the LDAP server uses an internal CA not present in the JDK truststore, an administrator can provide the root/intermediate CA certificate over a trusted channel. Before importing, verify the fingerprint and CA owner from an independent source.

Example commands using the JDK **keytool** utility:

~~~bash
# Inspect CA certificate details before importing.
keytool -printcert -file ldap-root-ca.pem

# Create/update a dedicated truststore; keytool prompts interactively for a password.
keytool -importcert \
  -alias corp-ldap-root \
  -file ldap-root-ca.pem \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12

# Verify the imported certificate.
keytool -list -v \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
~~~

These are sample commands for environments with **keytool**; never automatically import every certificate obtained from a connection reporting a TLS error. Trust **only verified CAs** according to organizational policy. Leaf certificates rotate regularly on issuance cycles; trusting the appropriate CA prepares for rotation, while scoping CAs according to governance policy.

JVM startup can point to a dedicated truststore:

~~~text
-Djavax.net.ssl.trustStore=/opt/app/certs/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

If the truststore requires a password to read/verify integrity, configure **javax.net.ssl.trustStorePassword** via your deployment secret management mechanism. Avoid placing literal passwords in source code, shared config files, or easily readable command lines. When the application also makes HTTPS calls to other services, evaluate the scope of the JVM truststore: replacing the default trust store with one containing only the LDAP CA can break trust for other TLS connections. You can build an application truststore containing all required trust anchors or configure per-client trust managers if the architecture permits.

**Note:** do not arbitrarily modify the machine-wide system truststore to fix a single application's issue. A dedicated configuration keeps permissions and per-environment deployment under control.

## 5. Certificate Strategy Across Development, CI, Staging, and Production

There is no security reason to enable hostname verification in production while disabling it in development or CI. Environments may use **different CAs**, but the **principle of endpoint identity verification** should remain consistent.

| Environment | Appropriate Certificate Source | SAN Must Reflect | How Trust Is Distributed |
| --- | --- | --- | --- |
| **Local development** | Controlled dev CA or internal test CA | Actual name called by the app such as **ldap.local.test**, **ldap** | Isolated local truststore; never commit private keys to Git |
| **CI / Integration test** | Test CA and certificates generated/prepared for tests | Service name in the test/container network | Mount truststore for the job; short-lived, reproducible |
| **Staging** | Internal CA or organization-standard CA | Actual staging endpoint name, including DNS VIP/alias if used | Secret/certificate management like production |
| **Production** | Trusted CA per org policy, managed and rotated | Official name the app connects to, including load-balanced endpoints | Centrally managed truststore, change control, and expiry alerts |

### 5.1. Development: Fix the Certificate for the Right Name

For example, an application in Docker Compose connects to **ldaps://ldap:636**, while the certificate only has **DNS:localhost**. TLS will fail on name mismatch even though the network connection succeeds.

The fix is to **issue a certificate with SAN: DNS:ldap**, or configure the application to connect to a hostname covered by the certificate and resolvable via DNS/network. Avoid replacing the URL with an arbitrary IP or disabling hostname verification.

If issuing a self-managed dev CA, use the CA private key strictly within development; never share a root private key with production. Each developer/CI runner should trust the dev CA only within the required scope.

### 5.2. CI: Test Real Failure Behavior

Create a test LDAP fixture with a CA and certificate whose SAN matches the service name. Run both passing and failing cases (mismatched SAN, untrusted CA, expired certificate if the test fixture supports it) to verify the application **rejects invalid connections**.

If tests run with Testcontainers or another LDAP container, the assigned hostname/port may vary. Do not treat internal names **ldap** and **localhost** as interchangeable for certificates. Pick a stable hostname in the test network, configure the matching SAN, and use the test truststore.

### 5.3. Staging and Production: Certificate Lifecycle

Staging should mirror production closely: CA deployment mechanisms, JVM flags, DNS, load balancers, ACLs, system time, rotation, and alerting.

In production:

1. Identify the **owner** of the CA, certificates, and LDAP endpoints.
2. Issue certificates with SANs matching the exact list of hostnames actually used.
3. Protect the private key on the server side and distribute the CA to clients via controlled channels.
4. Monitor expiration dates of leaf and intermediate certificates; schedule rotation ahead of expiry.
5. When **changing CAs**, distribute the new trust anchor to clients **before** the server switches to the new certificate; maintain an overlap window supporting both old and new CAs when policy permits.
6. After rotation, open a fresh TLS connection from the actual application environment to verify the JVM truststore and endpoint identification. Pooled LDAP connections may still be using an old TLS session and do not reflect new connections.
7. Once complete, remove the old trust anchor when no longer needed; check for any clients still on the old configuration.

Do not assume every JVM or connection pool automatically reloads the truststore whenever certificate files change on disk. Depending on the application, you may need to **restart instances**, reload the SSL context, or recreate the connection pool via a planned rolling deployment.

## 6. How to Verify Certificates and Hostnames Before Running the Application

### 6.1. Checking the TLS Endpoint with OpenSSL

On an environment where OpenSSL supports these options:

~~~bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -verify_hostname ldap.example.org \
  -CAfile ldap-root-ca.pem \
  -verify_return_error \
  -showcerts
~~~

Parameters:

- **-connect**: opens a connection to the LDAPS port.
- **-servername**: sends the SNI name if supported by the server, useful when one endpoint serves multiple certificates.
- **-verify_hostname**: enforces DNS identity verification against the expected name.
- **-CAfile**: the CA set trusted by the verification tool; confirm this CA comes from a trusted source.
- **-verify_return_error**: ensures verification failures are not masked by continuing despite errors.
- **-showcerts**: prints the certificates presented by the server to diagnose the chain.

**Testing with openssl does not replace testing with the actual JVM**: Java may use a different truststore, different algorithm/certificate policies, or different endpoint naming rules. This tool helps isolate errors before retrying Spring Boot.

### 6.2. Testing LDAP Operations Over TLS

The OpenLDAP client tool can test authentication over LDAPS:

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-app,ou=service-accounts,dc=example,dc=org" \
  -W
~~~

Similarly, when the server offers StartTLS on the LDAP port:

~~~bash
ldapwhoami -x \
  -H ldap://ldap.example.org:389 \
  -ZZ \
  -D "uid=svc-app,ou=service-accounts,dc=example,dc=org" \
  -W
~~~

**-ZZ** enforces mandatory StartTLS; if the TLS upgrade fails, the command must fail. The OpenLDAP client has its own CA configuration (e.g., **TLS_CACERT**); verify the client's own certificate verification policy and never use a mode that skips verification. The **-W** flag prompts for the password interactively.

A logical verification order: check DNS/port → TLS handshake/trust/hostname → LDAP bind → entry query. While TLS is failing, there is no reason to modify repository methods or LDAP filters yet.

### 6.3. Verifying with Java

If OpenSSL/ldapwhoami succeeds while Spring Boot fails, inspect the running JVM configuration:

- Which JVM actually runs the application, and which version/patch level is it?
- Does **javax.net.ssl.trustStore** point to the right file, and does the process account have read permissions?
- Is the truststore file **PKCS12/JKS** and does the password match?
- Are the CA/intermediate certificates present in the right scoped truststore?
- Is the app using the expected URL/hostname, or is it overridden by a profile or environment variable?
- Is a custom **SSLSocketFactory**, LDAP connection pool, or another ContextSource in use?

In a controlled test environment, you can enable JSSE diagnostics:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
~~~

TLS logs can be verbose and reveal operational details about servers/certificates. Enable only temporarily during investigation, restrict log read permissions, and turn it off once you have a conclusion.

## 7. Distinguishing Hostname, Truststore, and Bind Errors

| Common Symptom | Failing Layer | How to Diagnose / Fix |
| --- | --- | --- |
| **No subject alternative DNS name matching ...** or **No name matching ... found** | Hostname verification | Compare URL hostname with SAN; issue a certificate with the right SAN, check DNS aliases |
| **PKIX path building failed / unable to find valid certification path** | Certificate trust chain | Check root/intermediate CAs and the actual JVM truststore |
| **CertificateExpiredException / NotAfter** | Certificate validity | Renew/rotate a valid certificate, check system clock |
| **NotYetValidException / NotBefore** | Certificate validity / time | Check NTP and certificate start validity time |
| **SSLHandshakeException / handshake_failure** | TLS negotiation | Check protocol version, cipher suites, certificate, client authentication, and JSSE logs |
| **Connection refused / timeout** | Network or service | Check DNS, port, firewall, listener; this is not necessarily a certificate error |
| **LDAP error 49 / invalidCredentials** | LDAP bind | TLS may have succeeded, but DN/password or account policy failed |
| **No such object (32)** | LDAP data / base DN | Connection progressed to server processing; check DN, base, and entry tree |
| **Insufficient access rights (50)** | LDAP ACL | Check bind account permissions on the branch and attributes |
| **Object class violation (65)** | LDAP schema | Check objectClass, MUST/MAY rules, and attributes on write |

Errors may be wrapped by **CommunicationException**, **AuthenticationException**, **NamingException**, or Spring LDAP exceptions. Inspect the **root cause**; do not equate every **CommunicationException** with a network outage.

### 7.1. Never Use These "Fixes"

When certificate errors occur, some online snippets suggest:

- Disabling endpoint identification or JNDI hostname verification properties.
- Installing a custom **TrustManager** that accepts all certificates.
- Using a **HostnameVerifier** that always returns **true**.
- Switching from LDAPS/StartTLS to simple bind over plain LDAP just to make the connection succeed.
- Copying an arbitrary server certificate from a failing connection into the truststore without verifying its origin.

These practices weaken or completely bypass server authentication guarantees, allowing a man-in-the-middle to impersonate the directory and harvest bind credentials. The right fix is to **determine which endpoint name/CA must be trusted**, fix the SAN, and issue/trust certificates through governed processes.

Specifically, configuration properties or tricks involving **com.sun.jndi.ldap.object.disableEndpointIdentification** mentioned in older Java contexts are ways to **disable** a security safeguard, not standard settings to turn on. Actual behavior must be verified against your JDK/provider; the goal remains **enabling and verifying hostname verification**.

**Note:** a **javax.net.ssl.HostnameVerifier** meant for HTTPS does not necessarily alter how JNDI LDAP verifies server identity. Do not rely on global HTTPS settings to secure LDAPS.

## 8. Complete Per-Environment Example

Suppose an employee management application runs across three environments:

| Environment | LDAP URL | Expected SAN on Certificate | Trust Anchor |
| --- | --- | --- | --- |
| Local | **ldaps://ldap.local.test:636** | **DNS:ldap.local.test** | Team's Dev CA |
| Staging | **ldaps://ldap.staging.example.org:636** | **DNS:ldap.staging.example.org** | Organization-managed staging CA |
| Production | **ldaps://ldap.example.org:636** | **DNS:ldap.example.org** | Production CA per org policy |

A Spring Boot configuration can use environment variables:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

The **LDAP_URL** value is supplied by a trusted configuration system, **never taken directly from user requests**. Each environment sets the URL alongside its corresponding truststore through a controlled launcher or deployment manifest.

For example, in local:

~~~text
LDAP_URL=ldaps://ldap.local.test:636
JVM truststore: /opt/app/certs/ldap-dev-truststore.p12
Certificate SAN: DNS:ldap.local.test
~~~

In production:

~~~text
LDAP_URL=ldaps://ldap.example.org:636
JVM truststore: /opt/app/certs/ldap-prod-truststore.p12
Certificate SAN: DNS:ldap.example.org
~~~

Only the **endpoint, CA, and account identity** change by environment; the principles of **valid TLS + hostname verification + least-privilege bind** stay the same. You still need proper LDAP account permission limits, safe filters, and valid schemas in repository/LdapTemplate logic.

## 9. Essential Integration Tests

In integration tests, use a dedicated test LDAP directory with valid CAs/certificates and a profile **uid=an,ou=people,dc=example,dc=org**. Connect via **LdapTemplate** so JNDI/JSSE runs on the real JVM, and record results/exceptions. The following checks matter far more than only mocking LdapTemplate:

| Test Case | Setup | Expected Result |
| --- | --- | --- |
| **Valid** | Certificate issued by trusted CA, SAN matches URL, not expired | TLS, LDAP bind, and query for **uid=an** succeed |
| **Wrong SAN** | URL differs from every DNS/IP SAN on the certificate | TLS is rejected before sending password |
| **Untrusted CA** | Remove the matching CA from the truststore | TLS is rejected because trust chain cannot be built |
| **Expired certificate** | Test certificate has NotAfter in the past | TLS is rejected |
| **IP vs DNS name** | Connect by IP while certificate has only a DNS SAN | Endpoint identity is rejected |
| **Wrong bind password** | Valid TLS, but wrong LDAP credentials | Server returns LDAP authentication error; not confused with truststore failure |
| **Wrong base DN** | Valid TLS and bind, wrong base in query | Returns empty result or LDAP error depending on operation; TLS still succeeded |
| **Rotation** | Swap server certificate with valid same CA/SAN; open new connection | New connection succeeds; if CA changes, update truststore beforehand |
| **Pool and restart** | Change CA, recreate SSL context or connection pool | New clients use updated trust anchors |
| **Mandatory StartTLS** | Server rejects StartTLS | Client does not proceed with unencrypted simple bind |

Testing steps should include:

1. **Seed the directory** with valid DNs, objectClasses, and attributes.
2. **Generate or load test CAs/certificates** with SANs matching the test network endpoint names.
3. **Configure the JVM** to use the test truststore and connect via Spring LDAP in the integration test.
4. **Inject intentional failure cases** (different hostname, different CA, expired certificate) on the test server; verify connections are rejected.
5. **Read back** an entry using LdapTemplate after the happy path, verifying **cn**, **uid**, and filter query results.
6. **Clean up** test fixtures/CAs and ensure no impact on production configuration.

You do not need to write attack payloads to verify TLS. Confirming that the application **properly rejects** untrusted endpoints is just as important as testing the happy path.

## 10. Practice Scenario

A Spring Boot deployment team receives the error:

~~~text
javax.net.ssl.SSLHandshakeException:
    No subject alternative DNS name matching
    directory.internal.example.org found
~~~

The application configures:

~~~yaml
spring:
  ldap:
    urls: ldaps://directory.internal.example.org:636
~~~

However, the issued certificate only has:

~~~text
SAN: DNS:ldap01.internal.example.org
~~~

**Analysis:** even though **directory.internal.example.org** may be a CNAME for **ldap01.internal.example.org**, the client is requesting a connection to **directory.internal.example.org**, so the certificate must advertise that name. This is a **hostname** error and cannot be fixed by adding CAs to the truststore or changing **username/password**.

**Resolution:** request a certificate containing **DNS:directory.internal.example.org** in its SAN (optionally including backend names per policy), or adjust the endpoint so the application uses the exact hostname already present in the certificate and permitted for access. After deploying, re-verify the handshake with Java/LdapTemplate. Do not disable hostname verification.

**Follow-up question:** if the company rotates the staging CA, in what order should client truststores and server certificates be updated to minimize disruption? What happens to the LDAP connection pool during the transition?

## 11. Summary and Self-Practice Questions

A secure Spring Data LDAP connection requires the **right endpoint**, a **valid certificate chain**, and a **hostname matching the SAN**, followed by **LDAP bind and entry access control**. **LDAPS** establishes TLS immediately on connect; **StartTLS** must complete the TLS upgrade before sending simple bind credentials. The truststore determines which CAs are trusted, while SAN determines which hostnames the certificate represents; both checks must pass.

Across environments, manage **CAs, SANs, DNS, truststores, and rotation** consistently. Development and CI can use dedicated CAs, staging should mirror production, and production requires tracking certificate expiration and changes across every instance. Never use tricks that skip hostname/certificate verification to fix TLS errors.

**Self-practice questions:**

1. Why is a certificate issued by a trusted CA for **mail.example.org** insufficient when the application connects to **ldaps://ldap.example.org:636**?
2. How are **Root CA** and **SAN** checked in two separate steps?
3. In Spring Boot, does changing **spring.ldap.urls** from **ldaps://** to **ldap://** automatically enable StartTLS? What must be guaranteed before simple bind?
4. If the LDAP server is accessed via a Kubernetes Service name, what hostname must appear in the SAN?
5. What should you inspect if **openssl s_client** succeeds while the Java application reports **PKIX path building failed**?
6. When rotating a production CA, why must clients trust the new CA before the server switches to the new certificate? Why should you test opening a fresh connection after rotation?
7. Build a separate test matrix for untrusted CA, wrong SAN, expired certificate, and wrong bind password. Does each case occur before or after the LDAP authentication step?

### References

- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513) — securing connections and LDAP authentication.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — LDAP and the StartTLS extended operation.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — current guidance on verifying service identity via certificates, replacing RFC 6125 (verify behavior against your JDK/provider).
- [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html) — TLS/SSLContext, trust managers, and Java diagnostic tools.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) and [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — ContextSource, LdapTemplate, and repositories.
