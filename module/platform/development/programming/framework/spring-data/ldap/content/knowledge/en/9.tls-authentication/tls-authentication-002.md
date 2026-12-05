# Configuring Truststores and Validating Certificate Chains in Spring Data LDAP

When a Spring Data LDAP application connects to a directory over `ldaps://` or LDAP + StartTLS, the server sends an X.509 certificate for the application to verify the endpoint's identity and establish an encrypted channel. A common error is that the application cannot find a trust path to the CA that signed the certificate:

```text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  unable to find valid certification path to requested target
```

At this point, simply modifying `spring.ldap.urls` or bind credentials will not solve the problem. The application needs a **truststore** containing the appropriate trusted certificates, the server must provide the proper **certificate chain**, the hostname must match the certificate, and the TLS session must be established before sending the bind password.

This lesson belongs to the **TLS and Authentication** chapter of `SPRING_DATA_LDAP`. The focus is on **configuring truststores and validating certificate chains** for Java applications using Spring Data LDAP repositories or `LdapTemplate` to read and update entries in a directory.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish a **truststore** from a **keystore**, a CA certificate from a server certificate, and TLS from LDAP bind.
- Read an X.509 chain from the server certificate through intermediate CAs to the trust anchor.
- Use `openssl` and `keytool` to inspect, verify, and import a CA certificate whose origin has been verified.
- Configure a PKCS#12 JVM truststore and `ldaps://` connection for a Spring Boot/Spring Data LDAP application.
- Understand the difference between LDAPS and StartTLS, and avoid sending bind credentials before upgrading the connection.
- Diagnose `PKIX path building failed`, hostname mismatches, expired certificates, missing intermediates, and truststore configuration errors.
- Write an integration test plan that validates both successful connections and cases where TLS must be rejected.

## 2. Why Does an LDAP Connection Need TLS?

LDAP provides operations to search entries, read attributes, and create/update/delete data in a directory. Applications using Spring Data LDAP typically query data such as:

```text
uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

When using LDAP simple bind, the application sends a **bind DN** and password to authenticate with the directory. If the connection is sent directly over `ldap://` without TLS protection, credentials and query data can be exposed in transit. A TLS connection fulfills two goals:

1. **Confidentiality and integrity of data in transit:** outsiders cannot easily read or tamper with LDAP payloads between the application and server.
2. **Endpoint authentication:** the application must verify that it is connecting to the LDAP server matching the configured name and certified by a trusted CA.

If you encrypt without verifying certificates (accepting any certificate), an attacker can impersonate the server. Therefore, **validating the certificate chain and hostname is an essential part of TLS**.

### 2.1. LDAPS and StartTLS

| Criterion | LDAPS | LDAP + StartTLS |
|---|---|---|
| Common address | `ldaps://ldap.example.org:636` | `ldap://ldap.example.org:389` |
| When does TLS start? | Immediately when opening the connection. | After the LDAP StartTLS operation on the initial connection. |
| Are bind DN/password sent before TLS? | No, when using a proper TLS connection. | **Must not happen**; StartTLS upgrade must succeed before simple bind. |
| Certificate trust | Validates chain and hostname. | Must also validate chain and hostname. |
| Configuration dependencies | Java TLS, LDAPS URL, server certificate. | Java TLS **and** StartTLS support in the LDAP client. |

Both LDAPS and StartTLS can be secure when configured properly; the difference is how TLS is initiated. Changing the URL to `ldap://…:389` **does not automatically enable StartTLS**. With Spring LDAP/JNDI, StartTLS must be configured via an appropriate authentication/connection strategy and tested to verify that TLS is negotiated **before bind**.

## 3. What Is a Truststore? How Is It Different from a Keystore?

A **truststore** is a repository of certificates that the **client** (the Java application) accepts as trust anchors, typically Root CA or organization-approved internal CA certificates. When the LDAP server presents its certificate, Java builds and validates a certification path to a **trust anchor** in that store.

A **keystore** typically holds a private key and its associated certificate, such as the server's identity or a **client** certificate if the organization uses mutual TLS. Both can be PKCS#12 files, but their **roles** differ:

| Component | Typically Contains | Purpose in LDAP |
|---|---|---|
| Server keystore / certificate configuration | Server private key and server certificate chain. | Server proves its identity over TLS. |
| Client truststore | Accepted Root CA / CA certificates. | Java verifies the server certificate. |
| Client keystore (if using mTLS) | Client private key and client certificate. | Client presents its certificate when requested by the server. |
| LDAP bind credentials | Bind DN or account and password. | Directory authenticates the application's identity at the LDAP layer. |

**Do not import the server's private key into the client truststore.** To verify the server, the application only needs the appropriate trusted CA certificates. In many systems, **mTLS** and **LDAP bind** can coexist, though mTLS is not enabled by default. A valid TLS certificate also **does not mean** the bind account is authenticated or authorized to read entries.

### 3.1. Where Does Java Get Its Truststore?

A Spring Data LDAP application runs on the JVM, so TLS verification for standard LDAPS connections relies on Java's JSSE/JNDI mechanisms. The JVM ships with a default CA store (usually `cacerts` in the JDK), but **an enterprise's internal CA** may not be included in it.

You can supply a dedicated truststore via JVM system properties:

```text
-Djavax.net.ssl.trustStore=/etc/my-app/certs/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<supplied-from-secret-manager>
```

These are **JVM startup parameters**, not `spring.ldap.*` properties in `application.yml`. Specifying a custom truststore through this default mechanism can **override the set of CAs used by the JVM**, affecting other HTTPS/TLS connections in the same application; therefore, consider which CAs must be retained and whether per-connection trust policies are needed.

The truststore password is not the LDAP bind password. Depending on the store type and Java environment, the JVM needs the password to load/verify store integrity. Supply the password via the runtime environment's secret management mechanism; avoid committing it to source code, writing it to logs, or exposing it on command lines/process arguments.

## 4. Understanding the X.509 Certificate Chain

An LDAP server typically presents its own certificate (**leaf/server certificate**) along with one or more **intermediate CA** certificates. The client holds the trusted **Root CA** in its truststore.

```mermaid
flowchart BT
    L["LDAP server certificate<br/>SAN: ldap.example.org<br/>Extended Key Usage: serverAuth"] --> I["Intermediate / Issuing CA<br/>Basic Constraints: CA = TRUE"]
    I --> R["Root CA / Trust Anchor<br/>approved in the client truststore"]
```

You can read the diagram as: the server certificate **is signed by** the intermediate CA; the intermediate CA is signed by the Root CA; the Root CA is the trust anchor that the application explicitly accepts.

Illustrative example:

```text
Subject: CN=ldap.example.org
Issuer:  CN=Example Issuing CA 02
           |
           v
Subject: CN=Example Issuing CA 02
Issuer:  CN=Example Root CA
           |
           v
Subject: CN=Example Root CA
Issuer:  CN=Example Root CA  (trust anchor)
```

**Note:** Do not trust a certificate just because it claims to be `CN=Example Root CA`. A subject name does not prove identity. You must obtain the CA certificate and verify its *fingerprint* through an independent, organization-approved channel.

### 4.1. How Is a Valid Chain Verified?

Depending on Java configuration and PKI policy, server validation considers:

1. **Trust path:** a certification path exists from the leaf through intermediate CAs to a valid trust anchor in the truststore.
2. **Digital signatures:** signatures on every certificate in the path verify against the corresponding issuer's public key.
3. **Validity period:** the current date falls between `Not Before` and `Not After` for all certificates being checked.
4. **CA constraints:** certificates acting as intermediate CAs have `Basic Constraints: CA=TRUE` and `Key Usage` permitting certificate signing, if required by the profile.
5. **Intended usage:** the server certificate is suitable for TLS server authentication, typically via `Extended Key Usage: serverAuth` and related constraints.
6. **Hostname:** the name `ldap.example.org` in the URL must match a permitted DNS name/IP in the certificate's `subjectAltName`, per the active hostname verification mechanism.
7. **Certificate revocation:** CRL/OCSP must be checked if required by policy and client configuration; **do not assume** every JVM performs full revocation checking automatically.

**PKIX path validation** and **hostname verification** are related but distinct steps. A chain signed by a trusted CA can still be rejected if the certificate is issued only for `directory.example.org` while the application connects to `ldap.example.org`.

In modern deployments, do not rely on `Common Name (CN)` in place of `subjectAltName`. If connecting by IP address, the certificate must contain a matching IP SAN per endpoint verification rules; a DNS SAN cannot be used arbitrarily.

### 4.2. Why Does a Missing Intermediate CA Often Cause Errors?

A server may be configured to send only the leaf certificate and omit the intermediate. When the truststore only contains the Root CA, Java must locate the intermediate from an accessible configured source; it does not guarantee downloading intermediates from the network by default. A missing intermediate certificate can cause path building to fail.

The proper fix is to **fix the server configuration to present the complete chain** (the leaf and required intermediates), rather than repeatedly importing every new leaf certificate into the client truststore. The Root CA generally does not need to be sent by the server on every TLS handshake, because the client already holds the trust anchor.

## 5. Inspecting the Server Certificate with OpenSSL

The following commands are examples run **from a machine with network access to the LDAP server** and OpenSSL installed. They inspect and test connection verification; they do not replace testing on the JVM itself.

### 5.1. Inspecting the LDAPS Chain

```bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -showcerts
```

The output displays the certificates sent by the server. Pay attention to:

- `subject` and `issuer` of each certificate.
- Number of certificates sent (leaf and intermediate).
- `Verify return code`.
- TLS version and related handshake details.

**Do not conclude the connection is secure solely from `CONNECTED` or by glancing at `Verify return code` without explicitly specifying the CA and requiring hostname verification.** An observation-only command may use OpenSSL's default CA bundle, which differs from the Java truststore.

### 5.2. Verifying Against an Approved CA and Hostname

Suppose the PKI operations team provided `corp-root-ca.pem` over a trusted channel:

```bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -CAfile corp-root-ca.pem \
  -verify_hostname ldap.example.org \
  -verify_return_error \
  -showcerts
```

In this example:

- `-CAfile` specifies the trusted CA to verify against.
- `-verify_hostname` requires checking the expected DNS name.
- `-verify_return_error` forces the command to fail when certificate verification fails.
- `-showcerts` helps inspect the chain the server actually presents.

If the server uses an intermediate CA, ensure it sends the proper chain. If the internal root CA is not a system-trusted certificate, pass `-CAfile` from a verified source. A passing OpenSSL result is **useful evidence**, but it does not replace a Java test because truststores, TLS providers, and policies can differ between the two.

### 5.3. With LDAP StartTLS

To check whether the endpoint supports StartTLS and negotiates TLS on the LDAP port:

```bash
openssl s_client \
  -starttls ldap \
  -connect ldap.example.org:389 \
  -CAfile corp-root-ca.pem \
  -verify_hostname ldap.example.org \
  -verify_return_error \
  -showcerts
```

If StartTLS fails, you must stop before any protected simple bind step. Temporarily switching to unencrypted `ldap://` just to "make it work" defeats the security objective.

### 5.4. Inspecting PEM Certificate Contents

Assuming you have PEM files for the leaf and intermediate from valid sources, inspect their details with:

```bash
openssl x509 -in ldap-server.pem \
  -noout -subject -issuer -dates -fingerprint -sha256

openssl x509 -in ldap-server.pem \
  -noout -ext subjectAltName,basicConstraints,keyUsage,extendedKeyUsage
```

The extensions printed depend on the certificate data and OpenSSL version. Check the SAN, validity dates, issuer, key usage, and fingerprint. Certificates missing required fields or violating policy must be remediated through the PKI/server system.

To verify the path from the leaf certificate to the approved Root CA when intermediates are in a separate file:

```bash
openssl verify \
  -CAfile corp-root-ca.pem \
  -untrusted intermediates.pem \
  -verify_hostname ldap.example.org \
  ldap-server.pem
```

This command validates the prepared set of files; `s_client` shows what the endpoint actually sends during the handshake. Both checks complement each other.

## 6. Verifying CA Provenance Before Importing into the Truststore

This is an easily overlooked step: **never copy a certificate that appeared in a failed TLS handshake and blindly mark it as trusted**. If the endpoint was spoofed, doing so makes the application trust an impostor.

Recommended procedure:

1. Obtain the Root CA or organization-approved CA from the PKI team/directory administrators via an authenticated channel.
2. Compare the SHA-256 fingerprint against the value confirmed by the administrator through an **independent channel**.
3. Check the CA's `Subject`, `Issuer`, validity period, and `Basic Constraints`.
4. Define the trust scope clearly: whether only one LDAP system or multiple services share that CA.
5. Only after confirming identity, import the certificate into the truststore managed by the application.

Use `openssl x509` as above or `keytool` to view details:

```bash
keytool -printcert -file corp-root-ca.pem -v
```

Public CA certificates are not secrets, but **trusting** a CA is a critical security decision. Do not fetch a fingerprint from the same untrusted source as the certificate and treat that as independent verification.

## 7. Creating and Managing a PKCS#12 Truststore

### 7.1. Creating a Truststore from a Verified CA

Java supports the `PKCS12` format (typically `.p12`). To create a new store and add an internal CA:

```bash
keytool -importcert \
  -alias company-ldap-root-ca \
  -file corp-root-ca.pem \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
```

If it does not yet exist, the truststore file is created upon importing the certificate. `keytool` prompts for the store password and may ask you to confirm trust; beforehand, you must have verified the fingerprint per Section 6.

In environments requiring multiple Root CAs, import **each approved certificate individually** under its own alias. Do not dump an entire certificate chain downloaded from a server into the truststore without inspection, especially the leaf certificate.

### 7.2. Reviewing the Truststore

```bash
keytool -list -v \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
```

Verify that:

- The alias matches the intended CA.
- The SHA-256 fingerprint matches the approved value.
- Certificates in the truststore match the expected type/trust policy.
- The store opens with the password managed in the deployment environment.

Only use `keytool -delete` when you understand the existing trust relationships; deleting an active CA can break both LDAP and other TLS connections sharing the truststore.

### 7.3. Should You Import Leaf Certificates?

Importing a server certificate directly into the truststore may make some tests pass, but it creates tight coupling to the server certificate lifecycle. When the server renews or rotates keys, the application can break again.

In normal operations, prefer managing **trusted CAs** and having the server present a valid chain. Cases requiring *pinning* or trusting a leaf under a specific policy must be explicitly designed, account for certificate rotation impacts, and never be treated as a default fix for PKIX errors.

## 8. Configuring Spring Boot for LDAPS Connections

Assume the server is `ldap.example.org`, the certificate has a matching SAN, the truststore has been verified, and the LDAP server allows the service account to bind over TLS.

### 8.1. Dependency

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

The starter provides Spring Data LDAP and Spring LDAP integration matching the chosen Spring Boot version. Configure the connection in `application.yml`:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Meaning:

- `spring.ldap.urls`: requires TLS immediately when connecting to the LDAPS endpoint.
- `spring.ldap.base`: base DN for the application's LDAP operations.
- `spring.ldap.username` and `password`: **simple bind** credentials for the service account; they are **not** TLS certificates.
- `${LDAP_BIND_PASSWORD}`: reads the password from an environment variable or appropriate secure configuration source instead of placing real passwords in YAML.

In a typical application, JNDI/Spring LDAP performs the bind and queries only after the TLS connection and server authentication succeed. This is why TLS errors must be resolved before testing repository queries.

### 8.2. Passing the Truststore at JVM Startup

One deployment approach is configuring JVM startup with these arguments:

```text
-Djavax.net.ssl.trustStore=/etc/my-app/certs/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<secret-from-runtime>
```

The path must **exist on the machine/container where the JVM runs** and be readable by the Java process user. Supply the password in a way that avoids exposure in shell history, logged environment variables, or process arguments when environment policy requires it; deployment platforms typically provide dedicated secret-injection mechanisms.

These flags apply to the **default JSSE**. If the application uses a custom SSL context/socket factory or runs on a different runtime, verify the configuration actually used by the LDAP client. Do not assume a `spring.ldap.truststore` property exists in every Spring Boot version; the JVM-level configuration above is the standard, well-scoped approach for JNDI LDAPS.

### 8.3. Repositories and `LdapTemplate` Use the Same Protected Connection

Example entity and repository:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    // No-arg constructor and getters/setters omitted.
}
```

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
```

For example, `personRepository.findByUid("lan")` uses the configured LDAP connection. Likewise, `LdapTemplate` querying against the corresponding `ContextSource` uses that same configured session. Neither API **silently "bypasses" certificates** to execute queries; if the TLS handshake or bind fails, the LDAP operation fails even when method names and DNs are correct.

There is no need to place private keys or truststore objects inside each entity. TLS is the responsibility of **connection configuration**, independent of entry mapping.

## 9. Configuring StartTLS: An Extra Upgrade Step Is Required

For StartTLS, the client initially connects to `ldap://ldap.example.org:389`, sends an LDAP StartTLS request, and **must successfully verify TLS** before performing a simple bind.

```mermaid
sequenceDiagram
    participant A as Java Application
    participant L as LDAP server
    A->>L: Open TCP to port 389
    A->>L: LDAP StartTLS extended request
    L-->>A: Upgrade accepted
    A->>L: TLS handshake, verify chain + hostname
    L-->>A: TLS channel established
    A->>L: LDAP bind over TLS channel
    L-->>A: Bind response
    A->>L: Search / Modify over TLS
```

In Spring LDAP, you must configure a `ContextSource` and an authentication strategy supporting StartTLS (such as `DefaultTlsDirContextAuthenticationStrategy` in Spring LDAP versions that include this class), combined with the JVM's hostname and certificate verification mechanisms. Verify exact class names and bean wiring against the library version you are using.

**Simply changing the URL to `ldap://…:389` is not enough.** Without StartTLS, the application may perform bind over an unencrypted connection. If the StartTLS request fails or the server does not support it, the flow must fail-closed rather than automatically falling back to an unprotected simple bind.

Truststore and certificate chain verification principles apply to StartTLS **the same way as LDAPS**; only the protocol negotiation step differs.

## 10. Testing the TLS Connection from the JVM Itself

OpenSSL helps isolate server/PKI issues; however, you must verify again using the actual runtime running the Spring Data LDAP application.

### 10.1. Integration Testing Against a Dedicated Test Directory

Suppose a test directory provides:

```text
dc=example,dc=org
└── ou=people
    └── uid=tls-test
        cn: TLS Test User
        sn: User
```

With a Spring Boot profile `ldap-tls-test` configured with the LDAPS URL, base, bind account, and JVM truststore, you can write:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("ldap-tls-test")
class LdapTlsConnectionIT {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void searchesThroughTrustedLdapsConnection() {
        List<String> names = ldapTemplate.search(
            query().base("ou=people")
                   .where("uid").is("tls-test"),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );

        assertThat(names).containsExactly("TLS Test User");
    }
}
```

This is an **integration test**, not a unit test: it requires a real LDAP endpoint, certificate chain, truststore, bind account, base DN, and fixtures. A passing test proves that **under the configuration used in that run**, the application established a connection and read the entry. It does not prove that every other LDAP endpoint, certificate, or revocation policy is valid.

A unit test mocking `LdapTemplate` cannot verify the TLS handshake. If the project already uses a real repository, you can also test with `PersonRepository.findByUid("tls-test")`; transport protection resides in the underlying `ContextSource`/JNDI layer.

### 10.2. Negative Cases to Test

| Intentional Change in the Test Environment | Expected Behavior |
|---|---|
| Truststore does not contain the required CA | Java rejects the TLS handshake; neither bind nor query succeeds. |
| Valid certificate, but SAN does not match endpoint name | Java rejects the connection when hostname verification works properly. |
| Expired / not-yet-valid certificate | TLS handshake fails due to validity period check. |
| Server omits required intermediate for chain building | Connection fails if the client has no alternate validation path. |
| Wrong bind password, but trusted TLS | TLS may succeed; **LDAP bind** fails. |
| Valid bind, but ACL disallows reading `ou=people` | TLS and bind may succeed; **search** fails or returns no authorized data. |
| TCP / firewall / port error | Transport cannot be established, before reaching certificate validation. |

Tests that alter the truststore or JSSE-affecting system properties may require **separate JVM processes** because SSL contexts/trust managers may already be initialized or cached within a process. Do not run a suite of tests mutating global `System.setProperty("javax.net.ssl.trustStore", …)` in the same JVM and treat the outcomes as independent.

### 10.3. How Close Should the Test Server Be to Production?

- **Embedded server**: good for checking basic queries and mapping, but may lack matching TLS/PKI/ACL configurations.
- **LDAP container with a test CA**: suitable for testing chains, hostnames, binds, queries, and negative cases; easy to reproduce environments and data.
- **Managed staging directory**: suitable for verifying enterprise root CAs, intermediates, SANs, and real authentication policies. Do not use production to intentionally test broken certificates or privileged accounts.

Do not record production passwords, private keys, sensitive entry dumps, or production truststores in test artifacts. Test certificate and CA generation must be completely isolated from the trusted PKI of real environments.

## 11. Debugging Certificate and TLS Errors in Order

### 11.1. Enabling JSSE Logging Safely

In a test environment, you can add:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
```

The logs help inspect the certificates sent by the server, candidate trust anchors, path building steps, and why a handshake failed. However, TLS and LDAP logs can contain hostnames, metadata, or even sensitive details depending on configuration; restrict log access and disable these flags after diagnosing. Do not leave verbose debug logging enabled long-term in production.

### 11.2. Quick Reference Lookup Table

| Symptom | Common Cause | How to Check and Resolve |
|---|---|---|
| `PKIX path building failed` / `unable to find valid certification path` | Missing trusted CA or intermediate; truststore not loaded. | Run `openssl s_client` to inspect chain, `keytool -list` to check CA, verify JVM truststore properties and actual file path. |
| `CertificateExpiredException` | Leaf/intermediate expired (or system clock skew). | Check `Not Before/Not After` and system time; request certificate renewal through proper procedures. |
| `No subject alternative DNS name matching …` | Hostname in URL does not match SAN. | Use the exact DNS name from the certificate or issue a certificate with an appropriate SAN. |
| `InvalidAlgorithmParameterException: the trustAnchors parameter must be non-empty` | Store has no valid trust anchors or wrong store read. | Check file path, `PKCS12` format, password, entry type, and truststore contents. |
| `UnrecoverableKeyException` / keystore load error | Mismatched password, format, or entry type. | Check `-storetype`, password, and store management setup; do not guess blindly in production. |
| `Connection refused` / `ConnectException` | Wrong host/port, server down, firewall. | Check DNS, TCP, port 636/389; this error occurs before PKIX validation. |
| TLS succeeds, but `invalidCredentials` | Wrong bind DN or password. | Check credentials at the LDAP layer after TLS; do not add CAs unnecessarily. |
| TLS/bind succeed, but no entries found | Wrong base DN, objectClass, schema, or ACL. | Check repository/`LdapTemplate` config and actual entries; do not blame the truststore. |
| Fails after certificate rotation | Server changed leaf/issuer, missing new intermediate, or SAN changed. | Inspect the new chain; update CA truststore via proper process and test before release. |

Exceptions may be wrapped by JNDI and Spring LDAP inside other exceptions. Inspect the **root cause** of the stack trace rather than only reading the message at the controller or repository layer.

### 11.3. Troubleshooting Order

```mermaid
flowchart TD
    A["Cannot query LDAP"] --> B{"TCP reaches right host/port?"}
    B -->|No| C["Fix DNS, network, firewall, endpoint"]
    B -->|Yes| D{"TLS handshake valid?"}
    D -->|No| E["Check chain, truststore, SAN, expiry, TLS policy"]
    D -->|Yes| F{"LDAP bind valid?"}
    F -->|No| G["Check bind DN and credentials"]
    F -->|Yes| H{"Search / CRUD correct?"}
    H -->|No| I["Check base DN, filter, schema, ACL"]
    H -->|Yes| J["Entry read/write succeeded"]
```

This workflow isolates failures with evidence. Changing derived query methods will not fix an `SSLHandshakeException`; importing more certificates will not fix a wrong bind password.

## 12. Dangerous Workarounds to Avoid

**Disabling certificate or hostname verification.** Installing a custom `TrustManager` that accepts all certificates, enabling a "trust all" mode, or disabling endpoint identification leaves the application vulnerable to server impersonation. Never use these workarounds to silence TLS errors in real environments. On JDK versions supporting LDAPS hostname verification, avoid using `com.sun.jndi.ldap.object.disableEndpointIdentification` to bypass hostname checks.

**Trusting a certificate grabbed directly from a failing endpoint.** Importing a certificate simply because `openssl s_client` displayed it can turn a spoofed endpoint into a "trusted" one. Always verify against PKI information from an independent source.

**Leaving passwords in public configurations.** Bind passwords and truststore passwords must be managed securely—never committed to Git, and never printed in debug logs or error reports.

**Confusing the truststore with bind credentials.** The truststore handles **TLS server** authentication; bind DN/password handles **LDAP account** authentication; ACLs govern **operation permissions**. Each of these three layers can fail independently.

**Testing handshakes only with OpenSSL.** OpenSSL and the JVM can use different CA bundles/truststores, TLS versions, and hostname rules. Always run at least one integration test using the actual Java runtime and Spring LDAP connection.

**Adding a new CA to a shared truststore without impact analysis.** Especially when using JVM system properties, the truststore can affect other HTTPS communications in the application. Inventory all services requiring trust and run regression tests.

## 13. Real-World Scenario: Rotating LDAP Certificates

Suppose an employee lookup application queries `ldaps://ldap.example.org:636`. The directory rotates from a certificate signed by `Example Issuing CA 01` to one signed by `Example Issuing CA 02`, both under `Example Root CA`.

If the application's truststore already trusts the right Root CA and the server sends the complete new intermediate, the client typically **does not need** to import individual leaf certificates. If it previously pinned only the old leaf directly, the connection will likely break upon rotation.

A safe rollout procedure:

1. Operators publish the new CA chain, expected SANs, and rotation schedule.
2. The application team verifies the Root CA and fingerprint via a trusted source and checks the truststore.
3. Run `openssl s_client` against the staging endpoint with the new certificate.
4. Run integration tests from a JVM runtime matching production using a test account.
5. Verify that bind and repository queries succeed after TLS.
6. Roll out the new certificate on schedule; monitor handshake errors, re-verify, and maintain a rollback plan if issues occur.

If the Root CA itself also changes, manage a transition window and distribute the newly approved Root CA **before** the server certificate requires the new CA. Never disable validation to mask errors during rotation.

## 14. Practice Exercises

### Exercise 1 – Distinguish Truststore and Bind

An application encounters two messages in two environments:

- A: `PKIX path building failed`.
- B: `LDAP: error code 49 - Invalid Credentials`.

Explain which error belongs to TLS server verification and which belongs to LDAP bind. Identify the right component to inspect for each error and why importing another CA cannot fix error B.

### Exercise 2 – Read the Chain

The server presents the leaf for `ldap.example.org` and `Example Issuing CA`; the client truststore contains `Example Root CA`. Describe the verification path and the condition that causes validation to fail if the server forgets to send the intermediate.

### Exercise 3 – Verify Hostname

The truststore has a valid CA, but the application configures `ldaps://ldap-alias.example.org:636`, while the certificate only has DNS SAN `ldap.example.org`. Should you fix the URL/DNS naming, or disable hostname verification? Explain based on the endpoint identity that must be verified.

### Exercise 4 – Draft a Trusted CA Procedure

Write down the steps to obtain `corp-root-ca.pem` from the PKI team, verify its SHA-256 fingerprint, import it into `ldap-truststore.p12`, and confirm with `keytool -list`. Explain why you must not grab a certificate directly from a failed handshake and automatically trust it.

### Exercise 5 – Design Integration Tests

Design three tests using Spring Data LDAP or `LdapTemplate`:

1. Valid directory TLS, truststore contains the right Root CA → query returns entry `uid=tls-test`.
2. Root CA is untrusted → TLS must fail, and bind must not occur.
3. Certificate has a SAN different from the connected hostname → TLS must fail.

Explain why mocking the repository in unit tests cannot prove these three behaviors.

## 15. Self-Check Before Putting LDAP TLS into Production

| Check Question | Expectation |
|---|---|
| Does the URL match the right endpoint and TLS mode? | `ldaps://…:636` or StartTLS explicitly configured and verified. |
| Does the server send the right chain? | Leaf + required intermediates present; chain verifies cleanly. |
| Is the CA in the truststore approved? | Fingerprint verified via an independent channel. |
| Do Hostname/SAN match? | Hostname in URL matches the certified server identity. |
| Is the certificate valid and for the right purpose? | Validity dates, key usage/EKU, and PKI policy satisfied. |
| Does the client disable validation? | No. |
| Does bind happen after TLS? | Yes; if StartTLS fails, no fallback to cleartext bind. |
| Are credentials protected? | Not committed/logged; secret access is controlled. |
| Tested on the actual JVM/runtime? | Both positive and rejection cases tested. |
| Prepared for CA/certificate rotation chains? | Process exists to update truststore, test, and roll back. |

## 16. Conclusion and References

For Spring Data LDAP to access a directory securely, `ldaps://` or StartTLS configuration must be paired with **truststore-based server certificate verification**. The X.509 path must chain to a trusted CA, the hostname must match a SAN, and the certificate must satisfy constraints and security policies; only then should the application perform LDAP bind and repository/`LdapTemplate` queries. Distinguishing the **network → TLS → bind → search/CRUD** layers helps troubleshoot root causes accurately and avoid dangerous workarounds.

You can cross-check concepts and parameters with the official documentation:

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/)
- [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Java `keytool` Documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html)
- [RFC 5280 – Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
- [RFC 9525 – Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525)
