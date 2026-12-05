# Never Disable Certificate Verification as a Temporary Fix

## 1. A Familiar Scenario and Lesson Objectives

A Java service using **Spring LDAP** needs to read employee information from an LDAP server. `LdapTemplate` calls `search`, but after the operations team renews the server’s TLS certificate, the application starts reporting an error like `SSLHandshakeException: PKIX path building failed`. A common suggestion surfaces: “temporarily let Java trust all certificates so the system works again.”

That suggestion is dangerous. **TLS only truly protects a connection to the right server when the client validates the certificate and endpoint identity.** Skipping verification to bypass the error lets the application establish an encrypted channel with an **impersonating server**, send bind credentials, or accept attacker-controlled LDAP data. “Temporary” workarounds also tend to stick around across subsequent deployments.

This lesson in the **TLS and Connection Security** chapter of **SPRING_LDAP** clarifies:

- Which checks must be kept active in LDAPS and StartTLS.
- Why “trust all certificates,” skipping hostname verification, or falling back to unencrypted LDAP creates risk.
- How to properly diagnose truststore, certificate chain, SAN/hostname, certificate validity, and Java configuration errors.
- How to restore service safely and write tests to catch disabled certificate validation.

Guiding principle: **when the server cannot be verified, abort the connection before any LDAP bind or sensitive query** (*fail closed*). Fix the certificate root cause rather than lowering client security standards.

## 2. “Having TLS” and “Trusting the Right Server” Are Two Different Conditions

Spring LDAP interacts with directories via `ContextSource` (typically `LdapContextSource`). Connection security is typically handled by **Java JNDI/JSSE**:

- **LDAPS:** TLS begins immediately when connecting to an `ldaps://directory.example.org:636` URL.
- **StartTLS:** the application connects to `ldap://directory.example.org:389`, requests a StartTLS upgrade, completes the TLS handshake, and only then binds.

A TLS session can encrypt traffic and still **fail to authenticate the right server** if the client accepts any certificate or skips endpoint name checks. Encryption in that case protects traffic **to whichever entity answered**, without guaranteeing that entity is the authorized directory service.

### 2.1. Consequences in a Spring LDAP Application

Suppose account `cn=app-reader,ou=services,dc=example,dc=org` performs a simple bind and then reads `mail` and `memberOf`. If an attacker controls DNS, a proxy, or a network relay and the client skips certificate validation, a rogue server can be accepted during the TLS handshake.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP Application
    participant Fake as Rogue Server
    participant Real as Real LDAP Server
    Note over App: Client disables certificate/hostname checks
    App->>Fake: Connects believing it is directory.example.org
    Fake-->>App: Untrusted or wrong-name TLS certificate
    Note over App,Fake: TLS still succeeds because client skipped checks
    App->>Fake: LDAP simple bind and search inside TLS to rogue server
    Fake-->>App: Attacker-controlled LDAP data
    Note over Real: Real server never participates in this session
~~~

Actual risk depends on path control and LDAP bind type, but can include **service account password exposure**, **returning falsified group lists**, **reading sensitive application queries**, or **manipulating authorization decisions**. Even a read-only account provides valuable data to an attacker if credentials are exposed.

TLS protects confidentiality and integrity when deployed properly; certificate and hostname verification ensure those properties bind to **the right peer**.

## 3. Certificate Checks That Must Not Be Bypassed

### 3.1. Building and Verifying the Certificate Chain

The server typically presents a **leaf/server** certificate and required **intermediate CA** certificates. The client uses a **truststore** to determine allowed trust anchors, usually a root CA or an organization-verified CA.

~~~text
JVM Truststore
  Example Root CA (trusted anchor)
        |
        +-- Example Issuing CA (intermediate)
                  |
                  +-- directory.example.org (server certificate)
~~~

Certificate path validation (PKIX) includes applicable checks such as digital signatures, validity dates, CA constraints, `Key Usage`, `Extended Key Usage`, algorithm policies, and building a chain to a trusted anchor.

**Missing intermediates** or **a truststore lacking the right CA** can cause `PKIX path building failed`. The remedy is verifying the CA source and fixing the chain/truststore configuration, **not switching to a trust manager that accepts all certificates**.

### 3.2. Hostname Verification

When the application uses `ldaps://directory.example.org:636`, the server certificate must carry a matching identity, typically SAN `DNS:directory.example.org`. A valid certificate issued by the same CA for `other.example.org` cannot substitute.

| Application Target Name | Server Certificate SAN | Expected Result |
| --- | --- | --- |
| `directory.example.org` | `DNS:directory.example.org` | Match, provided other checks also pass |
| `directory.example.org` | `DNS:ldap-node-01.example.org` | Mismatch |
| `10.20.30.40` | `IP Address:10.20.30.40` | May match if policy and chain are valid |
| `10.20.30.40` | `DNS:directory.example.org` | Insufficient to validate an IP target |

Do not skip SAN matching just because two hostnames resolve to the same IP. Wildcard certificates must also follow hostname matching rules; never use wildcards as a way to accept arbitrary names.

In Java/JNDI, hostname verification behavior depends on the connection path, JDK version, and TLS customizations. Therefore, run **negative tests**: present a certificate with a valid chain but a mismatched SAN and confirm the Java process itself rejects the connection. Test both LDAPS and StartTLS separately if the system uses both.

### 3.3. Validity, Usage, and Certificate Status

A certificate may be rejected because:

- Current time is before `Not Before` or past `Not After`.
- System clock skew distorts validity evaluation.
- A CA certificate lacks proper `BasicConstraints` or the chain violates applicable constraints.
- The server certificate has an `Extended Key Usage` unsuitable for TLS server authentication.
- Key size or signature algorithm fails JVM security policies.
- The certificate is revoked per policy **if** revocation checking (CRL/OCSP) is enabled and properly deployed.

Do not assume every Java runtime enables certificate revocation checking by default. If the organization requires CRL/OCSP, configure and test that checking path. Never troubleshoot by disabling all validation steps.

### 3.4. Server Verification Differs from LDAP Authentication

**TLS handshake failures** typically happen before LDAP bind. Once TLS succeeds, LDAP can still return `invalidCredentials` due to a bad DN/password, or deny `search` due to ACLs. Distinguish errors to fix the real root cause:

| Stage | Example Issue | Remediation Area |
| --- | --- | --- |
| TLS handshake | Untrusted CA, wrong SAN, expired cert | Certificate chain, truststore, endpoint/TLS |
| LDAP bind | `invalidCredentials` | DN, password, auth method, and LDAP policy |
| LDAP search/modify | Insufficient permissions or wrong base DN | ACLs, DN, filter, schema |

Swapping truststores will not fix a wrong LDAP password; conversely, changing bind credentials will not fix an invalid server certificate.

## 4. “Temporary Fixes” to Eliminate

| Wrong Approach | What Happens | Safe Remediation |
| --- | --- | --- |
| Custom trust manager accepting **all certificates** | Client loses trust-chain verification; rogue servers accepted easily | Restore standard validating trust manager; import verified CA properly |
| Hostname verifier always returning true | Valid certificate for another server can be accepted | Issue cert with matching SAN or use exact hostname |
| Disabling JNDI/Java endpoint identification | Weakens or removes hostname checks for LDAPS | Fix SAN/URL and re-enable identity verification |
| Removing StartTLS config on error | Simple bind may travel over unencrypted `ldap://` | Abort connection; fix StartTLS and require upgrade before bind |
| Retrying failed LDAPS with cleartext LDAP | TLS rejection turns into cleartext network exposure | Retry only against valid TLS endpoints; never downgrade |
| Arbitrarily importing leaf cert from a failing connection into truststore | Can turn a rogue server’s cert into a trusted anchor | Verify CA/chain via trusted PKI source; manage trust anchors under control |
| Turning off cert checks in test and leaving them off in release | Insecure path easily leaks into staging/production | Test with a trusted lab CA; add tests blocking weak configs |

Note: **certificate pinning** or explicitly trusting a server certificate after out-of-band verification can be a controlled architectural choice in specific cases. However, blindly importing certificates from broken connections, skipping hostname verification, or pinning certs without a rotation process **is not a safe PKIX fix**. For enterprise directory services, managing CAs and valid certificate chains is usually more sustainable.

### 4.1. Why Is “Just a Few Minutes” Still Dangerous?

During the window when checks are disabled, the application can execute many binds and searches. Config flags can be copied to other environments, baked into container images, or forgotten in runtime settings. Functional tests usually only verify “the query ran,” failing to notice the client dropped identity verification.

Service recovery decisions must weigh availability, yet **an unauthenticated LDAP connection cannot be considered safe merely because it is labeled temporary**. Until a compliant TLS endpoint is available, halt or degrade LDAP-dependent features according to approved operational procedures.

## 5. Diagnosing the True Root Cause

Instead of starting by disabling certificate checks, pinpoint **which step failed**.

| Common Symptom | Possible Cause | Evidence to Collect | Appropriate Fix |
| --- | --- | --- | --- |
| `PKIX path building failed` or `unable to find valid certification path` | JVM does not trust CA, missing intermediate, wrong truststore loaded | Server chain, truststore aliases, active JVM and config path | Serve complete intermediates from server; add verified CA to proper truststore |
| `No subject alternative DNS name matching` | URL does not match SAN | Actual URL hostname and leaf certificate SAN | Reissue cert or fix URL to authorized endpoint |
| `CertificateExpiredException` | Certificate expired | `Not After`, system clock | Renew/reissue and deploy new chain |
| `CertificateNotYetValidException` | Certificate not yet active or clock skew | `Not Before` and NTP clock sync | Fix clock or deploy valid certificate |
| `Received fatal alert: certificate_unknown` | Peer rejected certificate; may relate to mTLS | JSSE logs and server logs, client certificate, issuer | Check the rejecting side and CA/mTLS policy |
| `handshake_failure` / `protocol_version` | TLS version, cipher, algorithm, or certificate issue | TLS version, JDK policy, and server config | Adjust compatible config while meeting security policy |
| TCP connects but LDAP bind fails | Likely LDAP auth failure after TLS | TLS status and LDAP `BindResponse` | Check bind DN/credentials/permissions; keep TLS checks intact |
| OpenSSL succeeds but Java fails | OpenSSL and JSSE use different truststores/policies | Java runtime, JSSE debug, JVM truststore, custom socket factory | Fix configuration of **the exact JVM running the app** |

Error strings are illustrative only, not a one-to-one mapping; Spring LDAP may wrap JNDI exceptions in its own exceptions. Read the error **cause chain** and timing rather than guessing from the outermost exception name.

### 5.1. Step-by-Step Diagnostic Process

1. **Identify the real target:** record hostname, port, `ldap://` or `ldaps://` URI, backup nodes, proxies, and names used by the app.
2. **Identify the TLS mode:** LDAPS handshakes immediately; StartTLS must perform a mandatory upgrade before bind. If the server does not support StartTLS, never fall back to cleartext.
3. **Inspect the server certificate:** subject, issuer, SAN, expiration, intermediates, key usage, and PKI constraints.
4. **Inspect Java’s actual truststore:** configured path, active JDK, CA aliases, custom SSLContext/socket factories, and file permissions.
5. **Check hostname:** compare SAN against the hostname in the URL used by the app, including service/load balancer names.
6. **Test from the application itself:** confirm valid connections succeed and wrong-CA/wrong-SAN cases are rejected.
7. **Controlled recovery:** restore LDAP traffic only after server verification works and no unencrypted fallback remains.

### Troubleshooting Flowchart

~~~mermaid
flowchart TD
    A["Spring LDAP reports connection error"] --> B{"TLS handshake or PKIX error?"}
    B -- "No" --> C["Diagnose network, LDAP bind, ACLs, and query"]
    B -- "Yes" --> D{"Certificate chain to trusted CA valid?"}
    D -- "No" --> E["Fix CA/truststore or intermediates"]
    D -- "Yes" --> F{"SAN matches endpoint hostname?"}
    F -- "No" --> G["Fix hostname or reissue certificate"]
    F -- "Yes" --> H["Check expiration, algorithms, TLS policy, mTLS"]
    E --> I["Retry TLS with full verification"]
    G --> I
    H --> I
    I --> J{"TLS verified from real JVM?"}
    J -- "No" --> K["Keep fail closed, continue investigating"]
    J -- "Yes" --> L["Allow LDAP bind and required operations"]
~~~

## 6. Using Tools to Verify Certificates Properly

Examples use the hypothetical domain `directory.example.org`. Test only against authorized endpoints and environments; never use real LDAP data or production secrets during testing.

### 6.1. Inspecting a Certificate File

~~~bash
# View identity, issuer, validity dates, and Subject Alternative Name.
openssl x509 -in directory-server.pem \
  -noout -subject -issuer -dates -ext subjectAltName

# View organization-provided CA certificate details.
keytool -printcert -v -file directory-root-ca.pem
~~~

A syntactically valid certificate file does not prove the server is actually serving that file. You must inspect **the actual certificate chain sent by the server** on the connection port.

### 6.2. Verifying an LDAPS Endpoint

~~~bash
openssl s_client \
  -connect directory.example.org:636 \
  -servername directory.example.org \
  -showcerts \
  -CAfile directory-root-ca.pem \
  -verify_hostname directory.example.org \
  -verify_return_error
~~~

Flag meanings:

- `-connect` selects the TLS endpoint to test.
- `-servername` sends SNI when the server/infrastructure uses SNI; does not replace hostname verification.
- `-showcerts` displays the certificates actually presented by the server.
- `-CAfile` specifies the **pre-verified** trusted CA source for the OpenSSL check.
- `-verify_hostname` enforces hostname matching.
- `-verify_return_error` makes verification errors fail the handshake rather than just printing warnings.

Do not conclude security solely from the `CONNECTED` line. Check the certificate verification status and any relevant warnings. OpenSSL does not necessarily use the same CA set or policies as the application’s JVM.

### 6.3. Verifying a StartTLS Endpoint

~~~bash
openssl s_client \
  -starttls ldap \
  -connect directory.example.org:389 \
  -showcerts \
  -CAfile directory-root-ca.pem \
  -verify_hostname directory.example.org \
  -verify_return_error
~~~

`-starttls ldap` sends the upgrade request before the TLS handshake. An LDAP response accepting StartTLS **is not enough**; TLS must still complete and be verified. If the server rejects the upgrade or the certificate is invalid, the application must never send simple bind over the cleartext connection.

### 6.4. Inspecting the Java Truststore

Suppose the PKI team has provided and verified the internal CA `directory-root-ca.pem`. You can create a dedicated truststore for the application:

~~~bash
# keytool will prompt for a truststore password as needed.
keytool -importcert \
  -alias directory-root \
  -file directory-root-ca.pem \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12

# Verify the imported certificate, including fingerprint.
keytool -list -v \
  -alias directory-root \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
~~~

Before importing, match subject/fingerprint against CA records from a trusted PKI channel; never automatically accept a new certificate just because it appeared on a failing endpoint.

When running the application, you can specify the truststore via JVM properties:

~~~text
-Djavax.net.ssl.trustStore=/etc/app/security/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

These paths are illustrative. If the truststore has a password, provision the secret using environment tooling rather than placing it directly in guides or logs. Default JSSE properties can affect **other** TLS integrations in the same JVM. Before changing the process-wide truststore, evaluate CA trust needs for HTTPS and remaining services. If using a custom `SSLContext`/socket factory, confirm it loads the expected trust anchors.

### 6.5. Diagnosing from the JVM Running Spring LDAP

In a test environment, Java TLS debugging can be enabled:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

These logs help identify the certificate chain, trust anchors, and why validation failed. Enable in a controlled manner and turn off after investigation; logs may contain connection/certificate metadata or sensitive info. OpenSSL TLS output **does not replace** results from the JVM and how JNDI/Spring LDAP actually establishes connections.

## 7. Secure Spring LDAP Configuration While Resolving Errors

### 7.1. Keep LDAPS and Server Identity Verification

With Spring Boot and Spring LDAP auto-configuration, use a secure endpoint:

~~~yaml
# application.yml — domain and DN are hypothetical
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The password comes from an environment variable, avoiding hardcoding in source code. This reduces secret-exposure risk in repositories but **does not replace certificate validation**. The JVM still needs proper trust anchors and hostname verification for `directory.example.org`.

If the same application also uses `LdapClient`, ODM, a separate `LdapContextSource`, or direct JNDI connections, every sensitive directory access path must uphold the same TLS policy.

### 7.2. With StartTLS, Do Not Disable Upgrade or Hostname Validation

If the server provides StartTLS, a source configuration for simple bind can look like:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryStartTlsConfiguration {

    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldap://directory.example.org:389");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=app-reader,ou=services,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        source.setPooled(false);
        source.setAuthenticationStrategy(
            new DefaultTlsDirContextAuthenticationStrategy()
        );
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

`ldap://` here is **the initial connection for requesting StartTLS**, not permission to send simple bind over a cleartext channel. Verify that the TLS upgrade strategy is actually applied per context and handles errors by aborting before bind. `setPooled(false)` avoids native JNDI pooling with StartTLS; if a separate pooling wrapper is used, test TLS session reuse behavior.

In setups with a custom `HostnameVerifier`, trust manager, or `SSLSocketFactory`, audit to ensure no branch **skips verification**. Never write a verifier that allows all names: keep SAN/hostname validation aligned with endpoint requirements.

### 7.3. Do Not Swap Authentication Methods to Evade TLS Errors

`ExternalTlsDirContextAuthenticationStrategy` is used for StartTLS combined with **SASL EXTERNAL**, typically involving client certificates at the TLS layer. It has different requirements from StartTLS + simple bind. Arbitrarily changing the authentication strategy will not fix an LDAP server’s certificate chain problem, and may cause errors or mis-map application identity.

Across LDAPS, StartTLS + simple bind, and StartTLS + SASL EXTERNAL, **the server must still be verified by the client**. Never treat a successful LDAP authentication result as proof that hostname verification works if the application was configured to skip it.

## 8. Service Recovery Without Lowering TLS Standards

When an application fails to connect due to certificate issues, handle it in operational priority order:

1. **Isolate the true cause:** capture the error and server chain from the actual endpoint; check JVM config, SAN, and system time.
2. **Use a verified backup endpoint** if available. Ensure the backup node’s URL, certificate chain, and hostname are all valid. Never mix cleartext LDAP in as a backup option.
3. **Fix the certificate at the source:** deploy missing intermediates, renew the certificate, fix the SAN, or update the truststore with an approved CA.
4. **Re-test from the real application:** valid connections must succeed, while wrong CA/SAN must still be rejected.
5. **Restore LDAP functionality** once TLS is valid; if a secure endpoint cannot be restored yet, apply a business-appropriate degraded mode (such as pausing directory-dependent tasks).

In development environments, you can stand up a dedicated lab CA that is intentionally trusted, issue a certificate with the exact SAN for the lab hostname, and test. That gives you a working environment **without** needing a trust manager that accepts every certificate.

### 8.1. When the Organization Rotates CAs or Certificates

A common scenario is the server adopting a new certificate signed by `Root-New` while the application’s truststore only holds `Root-Old`. The application throws a PKIX error even though the hostname remains valid.

Proper transition procedure:

- Verify the new CA and new certificate chain through official PKI channels.
- Update the truststore to support an overlap period if policy permits.
- Test connections against both primary/backup endpoints and all relevant containers/JVMs.
- After transition completes, remove the old CA from the trust set once no longer authorized.
- Monitor expiration dates, prepare for rotation, and verify new connections actually use the active truststore/certificate.

Do not assume replacing a truststore file on disk causes all active TLS contexts and open connection pools to reload immediately. Depending on design, you may need to recreate `SSLContext`, restart processes, or refresh connection pools in a controlled manner.

## 9. Testing to Prevent “Trust All” Configs from Returning

**Testing with a valid certificate only proves the program can connect.** To know the server is genuinely verified, you need cases that must fail.

### 9.1. Mandatory Test Matrix

| Test | Setup | Expected Result |
| --- | --- | --- |
| Valid CA, valid SAN | Valid lab server | TLS and test LDAP operations succeed |
| Certificate signed by untrusted CA | Truststore lacks that CA | Application rejects handshake, no bind |
| Valid CA chain but wrong SAN | URI `directory.example.org`, SAN `other.example.org` | Rejected despite valid chain |
| Expired certificate | Leaf with `Not After` in the past | TLS rejected |
| Missing intermediate | Server omits intermediate CA and client lacks it | Rejected due to chain building failure |
| StartTLS rejected | Server lacks support / simulates upgrade failure | No simple bind sent over cleartext connection |
| TLS handshake error | Test server returns invalid TLS config/certificate | No fallback to cleartext LDAP |
| Backup node has wrong CA/SAN | Connection fails over to second node | Rejects bad node without skipping checks |
| Referral to another server | Referral points to endpoint failing TLS policy | Does not continue exchanging sensitive data |
| Context acquired from pool after error | Pool holds errored connection or cert rotated | Does not loan invalid context; recreates secure session |

Never use real passwords or production data for negative tests. Stand up a lab server and CA to simulate failure scenarios and observe precisely **whether any LDAP bind occurs** after a TLS failure.

### 9.2. Code and Configuration Review

During review, inspect every place creating `SSLContext`, `TrustManager`, `HostnameVerifier`, `SSLSocketFactory`, `LdapContextSource`, and retry logic. Look for signs of accept-all behavior, skipped hostname matching, disabled endpoint identification, or switching from `ldaps://`/StartTLS to cleartext LDAP on error.

Negative tests must run against **the configuration actually deployed**. A unit test constructing a safe `SSLContext` while production code uses another socket factory proves nothing about production safety.

### 9.3. Preserving Test Evidence

A concise test report should state:

- Endpoint/hostname tested and connection type (LDAPS or StartTLS).
- Java version and truststore source used by the application.
- Non-sensitive certificate details: issuer, SAN, validity dates, fingerprint.
- Results for valid connections and wrong-CA/wrong-SAN cases.
- Confirmation that **no LDAP bind occurred** when TLS or hostname verification failed.

Never attach private keys, bind passwords, logs containing secrets, or full sensitive LDAP data to reports.

## 10. Case Study Exercise: Failures After Certificate Replacement

**Scenario:** An internal authorization service uses `LdapTemplate` to read the `memberOf` attribute from LDAP:

~~~yaml
spring:
  ldap:
    urls: ldaps://directory.hr.example.org:636
    base: dc=hr,dc=example,dc=org
    username: cn=group-reader,ou=services,dc=hr,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

After the PKI team replaces the server certificate, the application logs `PKIX path building failed`. A colleague suggests configuring a “trust all” trust manager and marking the ticket resolved. The administrator supplies these facts:

~~~text
Client URL: ldaps://directory.hr.example.org:636
Leaf SAN: DNS:directory.hr.example.org
Leaf issuer: HR Issuing CA New
Intermediate: HR Issuing CA New
Application truststore: HR Root CA Old
New trusted CA from internal PKI: HR Root CA New
~~~

**Questions:**

1. Given these facts, what is the likely cause of the PKIX error? Is hostname verification likely the main issue?
2. Why is a trust manager that accepts all certificates not a valid fix?
3. What steps are needed to update the truststore and verify the new CA safely?
4. If a backup endpoint has a valid certificate under the old CA, can it be used? What must be checked?
5. Design two negative tests that detect accidental removal of certificate/hostname checks in a new release.

**Suggested Answers:**

1. The truststore currently trusts only `HR Root CA Old`, while the new certificate chains to `HR Root CA New`. The client cannot build a chain to a trusted anchor. The SAN matches the URL name, though it must still be verified in practice.
2. Disabling verification allows a rogue server to present any certificate; the application could send bind credentials and accept group results supplied by an untrusted party.
3. Verify `HR Root CA New` details via a trusted PKI channel; check the fingerprint, import the CA into the proper truststore, validate chain/SAN, and re-test from the real JVM. Reopen connections only when all TLS steps succeed.
4. You can use the backup endpoint **if** it is an authorized endpoint, has a valid certificate and hostname under current policy, and causes no unintended access/data changes. Never assume old certificates remain valid without checking.
5. Use a lab server with (a) a certificate from an untrusted CA and (b) a chain from a trusted CA with a mismatched SAN. Both must be rejected **before LDAP bind**.

## 11. Principles to Remember

- **Never disable certificate chain validation or hostname verification to get past TLS errors.** Encrypting traffic to an unverified server does not achieve connection security.
- **Find the root cause before fixing:** wrong CA/truststore, missing intermediate, wrong SAN, expired certificate, clock skew, TLS policy, or Java runtime differences.
- **Fix at the right place:** update CAs via trusted PKI channels, issue certificates for the right hostname, configure the complete chain on the server, and check the actual JVM/JSSE and connection pool.
- **Maintain fail-closed behavior:** if LDAPS fails or StartTLS does not succeed, abort before simple bind; retry only against valid TLS endpoints.
- **Negative testing:** force the program to reject untrusted certificates and wrong-SAN certificates, and inspect every `ContextSource`, backup node, referral, and access path using `LdapTemplate`, `LdapClient`, or ODM.

**LDAP connection security is a property of the entire real path**, including endpoint, certificate, trust source, Java runtime, authentication strategy, and error handling. A proper fix restores functionality while preserving every check that proves the client is talking to **the right directory server**.
