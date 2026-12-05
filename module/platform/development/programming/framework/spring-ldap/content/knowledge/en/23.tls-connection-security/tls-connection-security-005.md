# Server Certificate Verification on Connection

## 1. Why Must TLS Certificates Be Verified?

In an application using **Spring LDAP**, calls via `LdapTemplate`, `LdapClient`, or ODM access the directory server through a `ContextSource`, typically `LdapContextSource`. The exchanged data can contain DNs, bind account passwords, search filters, HR attributes, and group membership info used for authorization.

When using **LDAPS** or **StartTLS**, TLS encrypts data in transit. However, simply seeing that a connection is encrypted is not enough to know the application is talking to **the right LDAP server**. An impersonating server can also present a TLS certificate and complete parts of a handshake if the client does not verify the server’s identity.

Therefore, server certificate validation must answer two questions simultaneously:

1. **Is the trust chain valid?** Can the server certificate be verified along a certification path to a CA/trust anchor accepted by the application?
2. **Does the identity match?** Is the hostname or IP address the application intends to connect to legitimately represented by the valid certificate?

This **TLS and Connection Security** chapter focuses on verifying these conditions **before performing an LDAP bind or sending sensitive queries**, how to recognize errors, and how to test from the Java program itself. This lesson also clarifies the differences between certificate chain checking, hostname verification, and certificate revocation checking.

## 2. What Information Does an X.509 Certificate Contain?

An LDAP server running TLS typically presents an **X.509** certificate. The following fields and extensions play a direct role in verification:

| Component | Meaning | Example |
| --- | --- | --- |
| `Subject` | Subject of the certificate | `CN=directory.example.org` |
| `Issuer` | Issuing authority | `CN=Example Issuing CA` |
| `Validity` | Validity time range | `Not Before` / `Not After` |
| `Subject Alternative Name` (SAN) | DNS/IP identities the server is permitted to represent | `DNS:directory.example.org` |
| `Subject Public Key Info` | Subject’s public key | RSA or EC key |
| `Basic Constraints` | Whether it is a CA certificate; path length limits | `CA:TRUE` for an appropriate CA |
| `Key Usage` / `Extended Key Usage` | Key/certificate usage restrictions | `serverAuth` if applicable EKU constraint exists |
| Digital signature | Proof the certificate was signed by the issuer’s key | Verified using the issuer’s public key |

Not all certificates carry the exact same set of extensions. The validator must enforce **applicable constraints** per PKI standards and JVM security policy, rather than merely substring-matching a CA name.

### Example of a Certification Path

~~~text
Java Application Truststore
  Example Root CA               <-- accepted trust anchor
       |
       +-- Example Issuing CA   <-- intermediate CA certificate
               |
               +-- directory.example.org
                   SAN: DNS:directory.example.org
                   EKU: TLS Web Server Authentication
~~~

The server normally sends the **leaf** (server) certificate and the required intermediate certificates. The Root CA does not necessarily have to be sent by the server because the client must already **explicitly trust** the trust anchor from a reliable source.

**Trusting a CA and matching the right hostname are two independent checks.** A certificate signed by a trusted CA for `other.example.org` must not be automatically accepted when the application intends to connect to `directory.example.org`.

## 3. Verification Sequence During the TLS Handshake

In an LDAPS connection, the client begins TLS immediately after opening TCP (conventional port 636). With StartTLS, the client connects over LDAP (usually port 389), sends a StartTLS request, receives an affirmative response, and **only then starts the TLS handshake**. Simple bind requests must happen **after** the TLS channel is established and accepted.

~~~mermaid
flowchart TD
    A["Application selects LDAP endpoint"] --> B["LDAPS or StartTLS request"]
    B --> C["TLS handshake: receive server certificate"]
    C --> D{"Can build path to a trusted anchor?"}
    D -- "No" --> R["Reject connection; no LDAP bind"]
    D -- "Yes" --> E{"Signature, validity, PKI constraints, and policy valid?"}
    E -- "No" --> R
    E -- "Yes" --> F{"Target SAN/hostname or IP matches?"}
    F -- "No" --> R
    F -- "Yes" --> G["Accept TLS per policy"]
    G --> H["Only then perform bind and LDAP operations"]
~~~

In practice, verification also includes selecting the TLS version, cipher suites, handshake parameters, and other PKI conditions. Some organizational policies require checking whether a certificate has been revoked; this must be configured and verified separately.

### 3.1. Certificate Path Validation Steps

A proper trust manager in Java typically:

1. Builds or verifies a path from the leaf certificate through intermediate certificates to a **trust anchor** accepted by the truststore.
2. Verifies digital signatures along the path, validity periods, structure, `BasicConstraints`, and applicable `Key Usage`/`Extended Key Usage`.
3. Enforces algorithm policies, key length requirements, path length limits, and other Java provider constraints.
4. Performs revocation checking **if policy and validation configuration enable that feature**.
5. Combines endpoint identity verification to decide whether to accept or reject the server.

Missing intermediates, using the wrong truststore, using an untrusted CA, or expired certificates can all cause path building/validation to fail. **Certificates do not need to be issued by a public CA**: an internal CA is completely valid when approved by the organization and properly configured as a trust anchor.

### 3.2. What Does Hostname Verification Check?

Hostname verification matches **the target requested by the client** against the **SAN** in the server certificate:

| Target Used by Application | Server Certificate SAN | Expectation |
| --- | --- | --- |
| `ldaps://directory.example.org:636` | `DNS:directory.example.org` | Accept if all remaining checks pass |
| `ldaps://directory.example.org:636` | `DNS:other.example.org` | Reject |
| `ldaps://10.40.2.15:636` | `IP Address:10.40.2.15` | May accept if chain/policy are valid |
| `ldaps://10.40.2.15:636` | `DNS:directory.example.org` | Does not match IP identity |
| `ldaps://ldap.internal.example.org:636` | `DNS:directory.example.org` | Mismatch, even if DNS points to the same IP |

When issuing new certificates, declare the full SAN list of all endpoint names clients will actually call. Do not rely on `Common Name` (CN) as a default substitute for SAN. Wildcard DNS names, if permitted by policy, also have limits on subdomain depth and matching scope; do not use wildcards as a way to skip identity verification.

**Java/JNDI Note:** JDK versions and LDAPS/StartTLS setup paths may differ in their default hostname verification behavior. Custom socket factories or custom TLS strategies require extra review. A reliable way to verify is actively connecting to a server with a **valid chain but wrong SAN**, and confirming the application itself rejects the connection.

### 3.3. Does Certificate Revocation Checking Happen Automatically?

Revocation checking can use **CRL** or **OCSP** to determine whether a certificate was revoked by the CA before expiration. This mechanism **does not happen automatically on every Java connection** just because a truststore is present. Support level, configuration, network reachability to CRL/OCSP responders, and fail-behavior when the checking service is unavailable must be tested per organizational requirements.

Do not assume a Spring LDAP configuration checks revocation without knowing the exact JSSE/JDK provider and active validation settings.

## 4. Where Is the Truststore Used?

**Truststore** is the client’s source of trust for validating certificate chains. In Java, the default JSSE configuration may use the JDK’s `cacerts` or an application-specified truststore. That is a **client-side** truststore; it differs from the LDAP server-side keystore storing the server’s private key.

| Component | Role |
| --- | --- |
| JVM/client truststore | Contains CAs/trust anchors trusted by the client |
| Server certificate | Proves LDAP endpoint identity, contains SAN and public key |
| Intermediate certificates | Link the server certificate to the root CA/trust anchor |
| Keystore containing server private key | Used by the server to prove key ownership during the TLS handshake |
| Client-side keystore (for mTLS) | Stores client private key and certificate for two-way TLS, if required by the system |

### 4.1. Importing an Internal CA Properly

Suppose the PKI administrator provides the internal CA certificate verified over a trusted channel as `example-directory-root-ca.pem`. You can import that CA into a PKCS#12 truststore:

~~~bash
# keytool may prompt for the truststore password and import confirmation.
keytool -importcert \
  -alias directory-root-ca \
  -file example-directory-root-ca.pem \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12

# Read back certificate info and fingerprint.
keytool -list -v \
  -alias directory-root-ca \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
~~~

Cross-check `Subject`, `Issuer`, SHA-256 fingerprint, and CA source against information provided by the PKI team via a verified channel. **Never download a certificate from a suspect connection and automatically add it to the truststore**: doing so can establish false trust toward an impersonating server.

If the server is missing a required intermediate certificate, the proper fix is usually configuring **the server to present the complete chain**. Do not “fix” it by arbitrarily importing the leaf certificate into the truststore and skipping identity verification.

### 4.2. Specifying the Truststore for the JVM

Example when running a Java application:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/etc/app/security/ldap-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar spring-ldap-service.jar
~~~

The path and JAR filename are illustrative. If the truststore has a password, manage it via an appropriate secret provisioning mechanism; avoid printing secrets to logs or shell history. `javax.net.ssl.*` properties apply process-wide when components use default JSSE. Check the impact on other TLS connections such as HTTPS, databases, or internal services. A custom `SSLContext` or custom socket factory may use its own CA set and not inherit these default properties.

Changing the truststore alone **cannot fix a SAN/hostname mismatch**. When the error is in the hostname, use the right endpoint or request reissuing a certificate matching the actual endpoint name.

## 5. Enforcing Verification in Spring LDAP

In Spring LDAP, `LdapContextSource` manages how contexts are created; APIs like `LdapTemplate`, `LdapClient`, or ODM use those contexts to perform operations. Choosing **LDAPS** or **StartTLS** determines when the TLS handshake occurs:

### 5.1. Configuring LDAPS

A Spring Boot application can use Spring LDAP auto-configuration:

~~~yaml
# application.yml — endpoint and DN are hypothetical
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: cn=ldap-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

If creating the bean manually in Spring Framework, the equivalent code at the connection source level looks like:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryLdapConfiguration {
    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url); // e.g. ldaps://directory.example.org:636
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

If using the manual bean above, the corresponding configuration keys may be:

~~~yaml
directory:
  ldap:
    url: ldaps://directory.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=ldap-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

These two examples are **two alternative configuration approaches**, not a requirement to define two context sources for the same connection. Spring manages the `LdapContextSource` bean lifecycle when created via `@Bean`. The SSL/TLS truststore and server validation policy at the JVM/JNDI layer must still be checked.

### 5.2. StartTLS Requires Upgrade and Verification Before Bind

With StartTLS, the `ldap://` URI only specifies the initial LDAP connection; there is no TLS when the socket first opens. In Spring LDAP, you can configure `DefaultTlsDirContextAuthenticationStrategy` to upgrade to TLS and then authenticate:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryStartTlsConfiguration {
    @Bean
    public LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldap://directory.example.org:389");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=ldap-reader,ou=services,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        source.setAuthenticationStrategy(
            new DefaultTlsDirContextAuthenticationStrategy()
        );
        source.setPooled(false);
        return source;
    }
}
~~~

This is an example for **simple bind after StartTLS**. In some deployments, `ExternalTlsDirContextAuthenticationStrategy` serves **SASL EXTERNAL** authentication; choose based on the actual authentication method. Do not assume any class with “Tls” in its name fits every bind type.

Mandatory conditions for StartTLS:

1. Send the LDAP StartTLS ExtendedRequest before any sensitive bind.
2. Only after the server accepts the request, perform the TLS handshake.
3. Verify the server certificate and hostname according to TLS policy.
4. If successful, then send simple bind and searches/updates; if failed, **close the connection**.

In the example, `setPooled(false)` avoids JNDI connection reuse for this source. If the application uses Spring LDAP’s own pooling or another wrapper, inspect how the pool creates, upgrades to TLS, reuses, and closes contexts. Never reuse a connection left in an un-upgraded state.

### 5.3. Other Connection Paths Must Also Be Verified

An application may create multiple `ContextSource` beans, allow binds with end-user accounts, follow LDAP referrals, or use backup endpoints. Verifying TLS for **one** source does not guarantee security across all paths:

- Every `ContextSource` used for sensitive data must enable LDAPS or mandatory StartTLS.
- Every backup endpoint must have a valid certificate chain and a SAN matching its URL hostname.
- Connections via proxies/load balancers must be analyzed for TLS termination points and per-hop protection.
- If referrals are enabled, verify TLS requirements on connections to target servers as well.
- Never fix certificate errors by switching to `ldap://` without StartTLS.

## 6. Checking Server Certificates Before Deployment

The commands below are only for authorized development or test environments. They help diagnose the **endpoint** but do not replace testing inside the application’s own JVM.

### 6.1. Inspecting a Certificate on Disk

~~~bash
# Read Subject, Issuer, validity dates, SAN, and extensions from a PEM file.
openssl x509 -in directory-server.pem -noout -text

# View SHA-256 fingerprint to cross-check with PKI info.
openssl x509 -in directory-server.pem -noout -fingerprint -sha256

# Print CA certificate details before importing into a truststore.
keytool -printcert -v -file example-directory-root-ca.pem
~~~

Seeing a matching SAN or valid dates is **not enough** to claim the entire certificate chain will be accepted. You must test actual validation with the appropriate CA/trust anchor.

### 6.2. Inspecting the Certificate Chain on an LDAPS Connection

~~~bash
openssl s_client \
  -connect directory.example.org:636 \
  -servername directory.example.org \
  -showcerts \
  -CAfile example-directory-root-ca.pem \
  -verify_hostname directory.example.org \
  -verify_return_error
~~~

In this command:

- `-showcerts` prints the certificates presented by the server, helping spot missing intermediates.
- `-CAfile` uses a verified CA as the trust source for the OpenSSL check.
- `-verify_hostname` checks target domain identity.
- `-verify_return_error` causes verification errors to affect the handshake exit status rather than only printing warnings.

When OpenSSL validates the chain and hostname successfully, verification output typically ends with a success code such as `Verify return code: 0 (ok)`. Do not rely only on the “CONNECTED” line since that only indicates TCP connectivity; read **the certificate verification result**.

### 6.3. Inspecting a Certificate Over StartTLS

~~~bash
openssl s_client \
  -starttls ldap \
  -connect directory.example.org:389 \
  -showcerts \
  -CAfile example-directory-root-ca.pem \
  -verify_hostname directory.example.org \
  -verify_return_error
~~~

`-starttls ldap` instructs OpenSSL to request an LDAP protocol upgrade before the TLS handshake. A server accepting StartTLS **does not mean** the certificate is valid: the client must still verify the chain and hostname during the TLS handshake.

OpenSSL may use different CA/algorithm policies than Java. Therefore, a passing OpenSSL check does not guarantee `LdapContextSource` uses the right truststore and hostname verifier.

### 6.4. Testing from a Real Java Process

The application should execute a test query with `LdapTemplate` and observe:

1. TLS connection succeeds when the certificate is valid and the hostname matches.
2. Bind is sent **only after** the TLS handshake is accepted.
3. A certificate signed by a trusted CA whose **SAN has the wrong hostname** is rejected.
4. A certificate from an untrusted CA is rejected.
5. When StartTLS is unsupported or the TLS handshake fails, no bind occurs on a cleartext connection.

For lab environments, JSSE diagnostics can be enabled:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

These diagnostics help analyze trust anchor selection and handshake handling, though they can generate very large logs and expose connection/certificate metadata. Enable temporarily only in authorized environments, protect logs, and disable after investigation. Never put real LDAP credentials or secrets into test logs.

## 7. Negative Testing: Proving the System Knows How to Reject

A working valid connection only proves the happy path. To verify the TLS policy is genuinely enforced, test **invalid certificate** cases in a lab controlled by the team.

| Test | Lab Setup | Behavior That Must Be Observed |
| --- | --- | --- |
| Untrusted CA | Server certificate from a CA not in the accepted truststore | TLS rejected; no bind |
| Wrong hostname | SAN is `other.example.org`, client calls `directory.example.org` | TLS rejected despite valid chain |
| Expired certificate | Server certificate past `Not After` | TLS rejected |
| Not-yet-valid certificate | Client clock is before `Not Before` | TLS rejected per validity check |
| Missing intermediate | Server does not send full chain to build path, and client lacks the intermediate | Chain validation fails |
| Inappropriate cert/key usage | Certificate restricted to purposes unsuitable for TLS server | TLS rejected per policy |
| StartTLS rejected | Server returns StartTLS error | No simple bind sent on cleartext session |
| StartTLS accepted but handshake fails | Client does not trust CA or hits TLS error | Connection closed before bind |
| Backup endpoint with wrong cert | Failover to second node with mismatched SAN | No downgrade to cleartext connection |

You do not need production certificates to create negative cases: use a test CA and test endpoints controlled by QA/engineering. What matters is measuring the application’s **fail closed** behavior, including retries, pools, and referrals if used.

### Distinguishing TLS Errors from LDAP Bind Errors

| Symptom | Typical Timing | How to Handle |
| --- | --- | --- |
| `SSLHandshakeException` | During TLS handshake | Check certificate chain, ciphers, truststore, hostname |
| `PKIX path building failed` | During certificate path validation | Check CA, intermediate, and active truststore |
| `No subject alternative DNS name matching` or equivalent endpoint name error | During hostname verification | Check URL, DNS, and SAN; issue proper certificate |
| Certificate expired | During validity check | Renew/reissue certificate, check system clock |
| `invalidCredentials` after TLS already succeeded | During LDAP bind | Check DN/password and auth policy; do not touch TLS if TLS is valid |

Exact error text depends on the JDK and LDAP library. In Java, JNDI TLS errors may be wrapped by Spring LDAP into another exception; when diagnosing, inspect the cause chain rather than only the outermost exception name.

## 8. Common Issues and Proper Fixes

### Case A: Root CA Is Present, Yet `PKIX path building failed` Still Appears

**Context:** The truststore contains `Example Root CA`, but the LDAP server only sends the leaf certificate signed by `Example Issuing CA` and omits the intermediate `Example Issuing CA`.

**Analysis:** The client may lack enough information to build a path from leaf to trust anchor. Inspect the server chain with `openssl s_client -showcerts` and compare against the issued PKI path.

**Fix:** Configure the server to present all required intermediates, then retry with the proper JVM truststore. Never remove certificate validation to bypass the error.

### Case B: Valid Cert, but SAN Mismatch

**Context:** The application calls `ldaps://directory.example.org:636`, but the cert has `DNS:ldap-node-01.example.org`. Both names may resolve to the same IP, yet endpoint identity still mismatches.

**Fix:** Use the endpoint name actually authorized in the SAN if that is a valid target, or reissue the cert with `DNS:directory.example.org` after validating name ownership. Never disable hostname verification.

### Case C: OpenSSL Succeeds, Spring LDAP Fails

**Possible Causes:** The JVM is running a different JDK than expected, the truststore path is wrong, the CA is missing from Java’s truststore, a custom socket factory is active, or algorithm/hostname validation policies differ.

**Investigation Steps:** Confirm the actual JVM, JSSE properties, loaded truststore, server chain, and hostname; enable JSSE debug in a lab environment, then re-test with `LdapTemplate`.

### Case D: StartTLS Fails, but Code Attempts to Reconnect Over Cleartext LDAP

**Problem:** Simple bind passwords risk exposure if retries use `ldap://` without performing a TLS upgrade. Read data can also leak even if the bind account has no write privileges.

**Fix:** Abort the connection when StartTLS is rejected or certificate verification fails, fix the server/certificate/policy, and retry only over a valid TLS path. Never switch the authentication strategy to simple bind over a cleartext connection.

## 9. Hands-on Exercise

A Spring LDAP application reads `cn`, `mail`, and `memberOf` via `LdapTemplate`. Current configuration:

~~~yaml
spring:
  ldap:
    urls: ldaps://directory.hr.example.org:636
    base: dc=hr,dc=example,dc=org
    username: cn=app-reader,ou=services,dc=hr,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The server presents the chain:

~~~text
Leaf:
  Subject: CN=ldap-node-01.hr.example.org
  SAN: DNS:ldap-node-01.hr.example.org
  Issuer: HR Issuing CA
  Validity: valid
Intermediate:
  Subject: HR Issuing CA
  Issuer: HR Root CA
JVM truststore:
  HR Root CA (verified and trusted by the organization)
~~~

**Questions:**

1. Assuming signatures and chain are valid, what condition still forces the connection to be rejected?
2. Can you fix the error by importing the leaf certificate into the truststore and disabling hostname verification? Why or why not?
3. If the URL is changed to `ldaps://ldap-node-01.hr.example.org:636`, what must be verified before accepting the solution?
4. How can the same policy be enforced when the application switches to StartTLS?
5. Name three negative tests that should be in place before release.

**Suggested Solution:**

1. The URL calls `directory.hr.example.org`, whereas the SAN only contains `ldap-node-01.hr.example.org`, so hostname verification must reject even though the truststore trusts the CA.
2. No. Arbitrarily importing the leaf and disabling hostname verification breaks endpoint identity verification; the application could accept connections from an unintended server.
3. Confirm the new name genuinely represents an authorized LDAP endpoint, has proper DNS/routing, matches the SAN, has a valid full certificate chain, and leaves access policy unchanged. If the old hostname is the official service name, reissuing the cert with a SAN covering that name may be better.
4. Use `ldap://` with a mandatory StartTLS strategy in `LdapContextSource`, enforce chain/hostname checks just like LDAPS, and verify TLS completes before bind; abort the session on failure.
5. Examples: untrusted CA, SAN hostname mismatch, expired server certificate, missing intermediate, or StartTLS rejected. Expect zero binds over a cleartext channel in every failure branch.

## 10. Pre-Production Checklist

- **Endpoint identity:** list hostnames/IPs used by the application across all LDAP servers, backups, proxies, and referrals.
- **Certificate chain:** server sends enough chain to build a trust path; signatures, validity, CA constraints, algorithms, and key usage are valid.
- **Trust source:** JVM truststore contains only verified CAs; never import certificates from unverified sources.
- **Hostname verification:** actual application rejects valid chains with wrong SANs; no verification-bypass options exist.
- **Connection order:** LDAPS performs TLS handshake before LDAP; StartTLS completes upgrade and TLS handshake before simple bind.
- **Actual application:** verify the exact `ContextSource` used by `LdapTemplate`, `LdapClient`, ODM, or auth flows.
- **Failure cases:** no fallback to cleartext LDAP, no reuse of failed TLS contexts in pools, appropriate diagnostic logging without exposing secrets.
- **Certificate lifecycle:** monitor expiration dates, prepare for renewals and CA rotations, test backup endpoints; clarify CRL/OCSP revocation policy if required by the organization.

**Core Point:** Secure TLS in Spring LDAP requires **both verifying the trust of the certificate chain and verifying the exact server identity** before any sensitive LDAP operation. Network-level connectivity or receiving a StartTLS response is not enough; the policy must be proven by testing from the real JVM, including cases where connections must be rejected.
