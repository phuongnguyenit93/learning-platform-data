# External TLS Authentication Strategy

## 1. Problem Statement: Authenticating LDAP with an Application Certificate

In a Java service using **Spring LDAP**, `LdapTemplate`, `LdapClient`, or ODM performs searches, authentication, and entry updates using connections supplied by a `ContextSource`. The familiar setup connects via LDAPS or StartTLS and then executes a **simple bind** with a service account DN and password.

Some organizations prefer authenticating applications via **TLS client certificates** instead of distributing LDAP passwords to each service. The directory server verifies the client certificate and maps the certificate identity to an LDAP identity with appropriate access permissions. For this model, Spring LDAP provides `ExternalTlsDirContextAuthenticationStrategy`, an authentication strategy that uses **StartTLS and SASL EXTERNAL**.

For example, an HR service needs to look up `uid`, `mail`, and `memberOf` in the LDAP directory. The organization issues a dedicated client certificate to the service and configures the LDAP server to map that certificate to a read-only account. The application performs StartTLS, presents the client certificate during the handshake as requested by the server, and then uses a **SASL EXTERNAL bind** so the LDAP server recognizes the application’s identity. If any step fails, the application must abort LDAP operations.

In the **TLS and Connection Security** chapter, this lesson helps learners:

- Distinguish **TLS transport encryption**, **mTLS client authentication at the TLS layer**, and **SASL EXTERNAL LDAP identity authentication**.
- Understand how `ExternalTlsDirContextAuthenticationStrategy` fits into the `LdapContextSource` lifecycle.
- Configure a keystore containing the client certificate/key, a truststore containing trusted CAs, and server verification policies.
- Verify actual LDAP permissions, handle errors, and test cases where TLS or SASL EXTERNAL is rejected.

## 2. Understanding mTLS and SASL EXTERNAL

These three mechanisms are related but perform distinct tasks:

| Mechanism | Processing Layer | Question It Answers |
| --- | --- | --- |
| TLS (LDAPS/StartTLS) | Network connection | Is LDAP content transmitted over a secure channel, and did the client verify the right server? |
| Mutual TLS (mTLS) | TLS handshake | Did the server request, verify, and accept the **client certificate**? |
| SASL EXTERNAL | LDAP authentication | Does the server accept using the identity provided by an outer layer (e.g., TLS client certificate) to assign LDAP privileges? |

These are separate steps. **Having TLS does not imply mTLS**: standard TLS only requires the server to present a certificate. **Having mTLS also does not imply an LDAP bind has occurred**: the directory server must still support SASL EXTERNAL and map the TLS-verified identity to an LDAP identity.

Conversely, SASL EXTERNAL does not guarantee an account can modify entries. Read/write permissions are governed by **LDAP server ACLs and policies**.

### 2.1. Comparing the Two Spring LDAP TLS Strategies

| Criterion | `DefaultTlsDirContextAuthenticationStrategy` | `ExternalTlsDirContextAuthenticationStrategy` |
| --- | --- | --- |
| Secure channel setup | Upgrades LDAP to TLS via StartTLS | Upgrades LDAP to TLS via StartTLS |
| LDAP bind method | SIMPLE, using DN and password | SASL EXTERNAL, using the identity provided by the TLS layer |
| Info needed for LDAP auth | Bind DN and password | Client certificate with private key, server-side mapping config; usually no LDAP password |
| Server requirements | Supports StartTLS and SIMPLE bind over TLS | Supports StartTLS, TLS client certificates, and SASL EXTERNAL |
| Typical mistake | Sending simple bind over an unprotected connection | Having a client cert without SASL EXTERNAL/mapping, or mistakenly using SIMPLE bind |

In Java, both classes extend `AbstractTlsDirContextAuthenticationStrategy` and are attached via `LdapContextSource#setAuthenticationStrategy(...)`. The choice depends on the **authentication method** supported by the LDAP server, not merely the need for encryption.

**Primary scope of the External TLS strategy:** opening an `ldap://` connection, requesting **StartTLS**, negotiating TLS, and applying SASL EXTERNAL. An `ldaps://` URL already establishes TLS from the start; do not blindly pair `ldaps://` with a strategy that *has a StartTLS step* without verifying compatibility. If infrastructure requires SASL EXTERNAL over LDAPS, verify client/JNDI support and apply an appropriate dedicated configuration.

## 3. Flow from ContextSource to LDAP Server

~~~mermaid
sequenceDiagram
    participant App as LdapTemplate/LdapClient
    participant CS as LdapContextSource
    participant Dir as LDAP server
    App->>CS: Request LDAP context
    CS->>Dir: Open TCP ldap://:389
    CS->>Dir: StartTLS ExtendedRequest
    Dir-->>CS: Accept StartTLS
    CS->>Dir: TLS handshake; client verifies server certificate
    Dir->>CS: TLS CertificateRequest (when mTLS is configured)
    CS->>Dir: Client certificate and proof of private key possession
    Dir->>Dir: Validate client certificate per policy
    Note over CS,Dir: TLS channel established and verified
    CS->>Dir: LDAP SASL bind: EXTERNAL
    Dir->>Dir: Map TLS identity to LDAP authorization identity
    Dir-->>CS: Successful BindResponse
    CS-->>App: Authenticated context
    App->>Dir: SearchRequest or entry operations over TLS
    Dir-->>App: Results per LDAP ACLs
~~~

The diagram abbreviates TLS handshake steps; exact message ordering also depends on the TLS version and server. The critical condition is that **the server certificate is verified by the client, the client certificate is accepted by the server when policy requires it, and the SASL EXTERNAL bind succeeds before using directory access permissions**.

In practice, a server may reject an otherwise valid client certificate at the TLS layer if no matching LDAP identity mapping rule exists; or it may accept EXTERNAL yet grant restricted permissions. Check both authentication layers and ACLs rather than inferring from TLS handshake results alone.

### 3.1. Which Security Layer Detects Which Error?

| Situation | Typical Detecting Layer | Expected Outcome |
| --- | --- | --- |
| Untrusted LDAP server certificate | Java TLS trust manager | TLS session not established |
| Server certificate wrong hostname/SAN | Java/JNDI hostname verification | Endpoint rejected |
| Client lacks matching private key/certificate | TLS handshake, or server policy | mTLS authentication does not succeed |
| Server does not support SASL EXTERNAL | LDAP SASL bind | Reports authentication/unsupported mechanism error |
| Server cannot map client certificate | Server mapping / SASL authorization | Rejects or does not grant intended identity |
| Mapping correct, but denied reading `ou=people` | LDAP access control | Search rejected or filtered per policy |

## 4. Preparing the Server and Identities Before Writing Java

`ExternalTlsDirContextAuthenticationStrategy` **does not configure the server itself**. Before deployment, administrators must ensure:

1. The LDAP endpoint supports **StartTLS** and has a valid server certificate for the exact hostname, with a trusted CA chain.
2. The TLS server is configured to **request or require client certificates**, validating the issuing CA, validity dates, and appropriate usage constraints.
3. The server enables **SASL EXTERNAL**, allowing the identity authenticated by TLS to be used for binding.
4. There is a rule converting the client certificate/identity from the TLS layer into a valid **LDAP authorization identity**. Mapping syntax depends on the product (e.g., OpenLDAP, 389 Directory Server, or another server).
5. The authorization identity is granted only the required permissions under **least privilege**, such as searching only necessary users/groups.
6. Processes exist for issuing, revoking, and rotating client certificates, protecting private keys, and testing certificate expiration.

Not every LDAP server implements X.509 subject-to-DN mapping the same way. Some servers require client certificate recognition at the TLS layer, while others use SASL identity mapping rules. You cannot “fix” mapping errors simply by changing the DN in `LdapContextSource`, because the EXTERNAL identity is derived from the external authentication mechanism.

### 4.1. Clear Permission Rules

For example, the server maps the `people-lookup` service certificate to an authorization identity that can search `ou=people,dc=example,dc=org` but cannot modify group memberships. Then:

- Valid `search` operations can succeed.
- `modify` operations on `memberOf` must be rejected by ACLs.
- If the certificate is revoked or swapped for an unauthorized one, the client must lose connection/authentication access per policy.

Note: **client certificates must not be treated as default “admin privileges.”** The server must verify both identity and specific access rights.

## 5. Preparing the Java Keystore and Truststore

In two-way TLS, the Java application has two distinct needs:

| Application-Side Configuration | Typically Contains | Role |
| --- | --- | --- |
| `javax.net.ssl.keyStore` | Client private key and client certificate chain | Supplies the application’s TLS identity when requested by the server |
| `javax.net.ssl.trustStore` | Allowed trusted CAs / trust anchors | Verifies the LDAP server’s certificate chain |

**A keystore does not replace a truststore.** A client having its own certificate does not automatically mean it trusts the right server. Likewise, a truststore containing the server’s CA does not make the server automatically accept the client certificate.

### 5.1. Client Certificates Must Match Intended Usage

Typically, the organization/PKI issues a private key and client certificate with an appropriate `Extended Key Usage`, such as `clientAuth` when policy requires it. The client certificate must chain to a CA accepted by the LDAP server, and the private key must be protected with restricted file permissions.

If delivered as PKCS#12 (`.p12`/`.pfx`), you can inspect **non-sensitive details** of the keystore:

~~~bash
# Inspect alias/certificates; keytool will prompt for the store password.
keytool -list -v \
  -keystore /etc/app/security/ldap-client.p12 \
  -storetype PKCS12
~~~

This file may contain a **private key**, so never place it in source repositories, public artifacts, error screenshots, or casual file attachments. When using an HSM or environment secret store, key material integration may differ from JVM system properties; verify the actual socket factory / `SSLContext` in use.

### 5.2. Truststore for the Server Certificate

Suppose the organization provides a trusted CA file `directory-root-ca.pem` via a verified channel:

~~~bash
keytool -importcert \
  -alias directory-root \
  -file directory-root-ca.pem \
  -keystore /etc/app/security/ldap-trust.p12 \
  -storetype PKCS12

keytool -list -v \
  -alias directory-root \
  -keystore /etc/app/security/ldap-trust.p12 \
  -storetype PKCS12
~~~

Before importing, verify the fingerprint and CA details against records from PKI administration. Never import a certificate from a suspect endpoint just to silence verification errors. Also check the **hostname/SAN** of the LDAP server; a valid chain with a wrong hostname must still be rejected.

### 5.3. Passing Configuration to the JVM

You can pass JSSE properties when launching the application, adjusting paths for your environment:

~~~text
-Djavax.net.ssl.keyStore=/etc/app/security/ldap-client.p12
-Djavax.net.ssl.keyStoreType=PKCS12
-Djavax.net.ssl.trustStore=/etc/app/security/ldap-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Keystore/truststore passwords, if required, should be supplied using secret management appropriate for the deployment platform. Avoid typing secrets directly on command lines saved to shell history, CI logs, or public config files. `javax.net.ssl.keyStorePassword` and `javax.net.ssl.trustStorePassword` are relevant JSSE settings, but **the value delivery path** must align with secret protection policy.

If using a custom `SSLSocketFactory` or `SSLContext`, verify that it loads the proper key material and trust anchors. Never assume JVM properties always take effect for every custom library.

## 6. Configuring ExternalTlsDirContextAuthenticationStrategy

### 6.1. Spring LDAP with LdapContextSource

The following example focuses on configuring **StartTLS and SASL EXTERNAL**. Client certificate/private key and truststore are supplied via JVM TLS configuration in the deployment environment.

~~~yaml
# application.yml
directory:
  ldap:
    url: ldap://directory.example.org:389
    base: dc=example,dc=org
~~~

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.ExternalTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class ExternalTlsLdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);                 // ldap://...:389
        source.setBase(base);
        source.setAnonymousReadOnly(false);
        source.setPooled(false);           // Disable native JNDI pooling with StartTLS

        source.setAuthenticationStrategy(
            new ExternalTlsDirContextAuthenticationStrategy()
        );
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

In this configuration, the application does not declare `setUserDn` or `setPassword` for simple bind because the goal is **SASL EXTERNAL with a client certificate**. The LDAP server itself determines the authorization identity from the verified external identity; that does not mean `LdapContextSource` generates client certificates or configures server mappings on its own.

Spring manages the `LdapContextSource` bean initialization lifecycle. If instantiating it directly outside the container, invoke Spring LDAP’s lifecycle properly before obtaining contexts. The bean example above only illustrates configuration; to run, the environment also needs an LDAP endpoint supporting StartTLS, valid client/CA certificates, SASL EXTERNAL, and server mapping rules.

### 6.2. Why Not Use spring.ldap.urls Alone?

The following example is **not sufficient** for SASL EXTERNAL authentication:

~~~yaml
spring:
  ldap:
    urls: ldap://directory.example.org:389
~~~

The `ldap://` URI only defines the initial LDAP connection point. It does not trigger StartTLS, does not present a client certificate, and does not switch to EXTERNAL bind. Ensure the `LdapContextSource` bean used by `LdapTemplate`/`LdapClient` **actually has** `ExternalTlsDirContextAuthenticationStrategy`.

If a Spring Boot application mixes auto-configuration with manual context source declarations, verify which bean is injected into every access path. Multiple `ContextSource` beans, direct JNDI calls, backup endpoints, or referrals can lead to paths not using the intended strategy.

### 6.3. Customizing TLS Verification Behavior

`ExternalTlsDirContextAuthenticationStrategy` inherits options from `AbstractTlsDirContextAuthenticationStrategy`, including:

| API | Role | Recommendation |
| --- | --- | --- |
| `setHostnameVerifier(...)` | Sets a custom verifier for the server certificate during StartTLS | Keep default when suitable; if customized, verify actual identity and **never** return `true` unconditionally |
| `setSslSocketFactory(...)` | Sets the socket factory for the StartTLS handshake | Customize only when explicit SSLContext/key/trust management is required; test actual mTLS |
| `setShutdownTlsGracefully(...)` | Chooses whether to explicitly tear down TLS before closing the context | Defaults to `false`; test because LDAP servers vary in StartTLS shutdown behavior |

Example when TLS shutdown behavior needs adjustment:

~~~java
ExternalTlsDirContextAuthenticationStrategy strategy =
    new ExternalTlsDirContextAuthenticationStrategy();

// Enable only if the LDAP server supports closing StartTLS this way.
strategy.setShutdownTlsGracefully(true);

source.setAuthenticationStrategy(strategy);
~~~

This abbreviated snippet assumes `source` already exists. Do not enable `setShutdownTlsGracefully(true)` arbitrarily: some servers do not support the required shutdown behavior. Leave it at the default `false` unless there is a clear need and operational evidence.

**Never configure a hostname verifier that ignores certificates**, never downgrade to non-TLS LDAP on error, and never assume client certificate authentication succeeded just because a TCP connection opened.

## 7. Querying the Directory After SASL EXTERNAL Bind

Once the source provides an authenticated context, query code using `LdapTemplate` keeps its familiar shape. For example, finding a user’s display name:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("displayName").get()
        );
    }
}
~~~

The `search` code contains no certificate logic: TLS negotiation, SASL EXTERNAL bind, and context creation must be handled in `LdapContextSource`. Likewise, `LdapClient` and ODM must use the properly configured context source.

Search results depend on **the authorization identity’s ACLs** on the server. If the server maps the client certificate to an identity lacking permission to read `displayName`, the query will fail or be filtered by policy even though TLS and EXTERNAL bind succeeded.

### 7.1. Distinguishing Client Identity from Business End Users

A service certificate authenticates **the application calling the directory**. It does not authenticate the end user of a web session or grant separate per-user LDAP privileges. If the application needs to verify an end user’s password, design a dedicated flow (such as per-user LDAP bind over TLS) and ensure application privileges are not misused to bypass business checks.

Do not share the same client certificate/private key across all services if the organization requires per-application identity separation and revocation; issue certificates/identities according to appropriate scope and policy.

## 8. Testing with LDAP Tools and Java

### 8.1. Separating TLS Checks from SASL Checks

TLS verification can be checked with OpenSSL:

~~~bash
openssl s_client \
  -starttls ldap \
  -connect directory.example.org:389 \
  -servername directory.example.org \
  -verify_hostname directory.example.org \
  -CAfile directory-root-ca.pem \
  -cert client.crt \
  -key client.key \
  -verify_return_error
~~~

In this test command, `-cert` and `-key` point to the **dummy/lab** client certificate and private key, while `-CAfile` is the CA source trusted for the LDAP server. If the server does not request a client certificate during the TLS handshake, passing these two flags does not prove the server authenticated mTLS. OpenSSL tests TLS; **it does not perform a SASL EXTERNAL bind**.

Run commands only with authorized test accounts and certificates; protect private keys and never commit them to repositories, logs, or public shares.

### 8.2. Testing SASL EXTERNAL with ldapwhoami

With OpenLDAP tools, `ldapwhoami` can display the authorization identity after an EXTERNAL bind:

~~~bash
# Configure CA and client certificate/key via OpenLDAP client settings
# in the lab, then execute StartTLS and SASL EXTERNAL.
ldapwhoami \
  -H ldap://directory.example.org:389 \
  -ZZ \
  -Y EXTERNAL
~~~

`-ZZ` requires StartTLS to succeed; `-Y EXTERNAL` requests SASL EXTERNAL. OpenLDAP tools use **their own TLS configuration** (CA, client certificate, and private key) and do not read the JVM keystore automatically. Check both the output and server logs to verify the server mapped the client certificate to the expected authorization identity.

Running `ldapwhoami -Y EXTERNAL` without a TLS client certificate actually verified by the server may be rejected. Some LDAP servers do not support EXTERNAL on the selected protocol/channel or apply specific mapping policies.

### 8.3. Testing via Real Spring LDAP / JVM

Once the server and external tools are verified, run the same `search` operation using the Java application’s `LdapContextSource` bean. You can enable JSSE debug **temporarily in a lab environment** to inspect certificate selection:

~~~text
-Djavax.net.debug=ssl,handshake,keymanager,trustmanager
~~~

Look for evidence of each step:

1. Client connects to the right `ldap://` endpoint and issues a StartTLS request.
2. Java verifies the server certificate chain and hostname.
3. When requested by the server, JSSE selects the client certificate and proves possession of the corresponding private key.
4. TLS handshake succeeds, followed by a successful LDAP SASL EXTERNAL bind.
5. Server resolves the right authorization identity/ACLs; `LdapTemplate` returns results per permissions.

Debug output can contain connection metadata and certificate details; never leave it permanently enabled in production or share logs without control.

## 9. Pooling, TLS Lifecycle, and Identity Mismatch

Both `DefaultTlsDirContextAuthenticationStrategy` and `ExternalTlsDirContextAuthenticationStrategy` use StartTLS, so connection lifecycle matters:

- **Disable native JNDI LDAP connection pooling** for StartTLS. In the example, `source.setPooled(false)` expresses that intent. Default Spring LDAP/JNDI pooling must not be enabled blindly just because TLS handshakes consume resources.
- If connection optimization is needed, consider **Spring LDAP pooling support** and thoroughly test allocation, validation, eviction, and closing contexts together with their TLS sessions.
- When rotating client certificates or truststores, already-open TLS connections may still hold old identities/policies. Manage pool lifecycles, drain connections, and verify new certificates take effect.
- If the server returns referrals pointing to other LDAP endpoints, each new connection must satisfy StartTLS, certificate, and identity mapping policies; never assume old TLS sessions/permissions carry over.
- Across multiple environments or tenants, never mistakenly reuse a context authenticated with one tenant’s certificate for another tenant.

`setShutdownTlsGracefully` defaults to `false`. Before changing it, test against the specific LDAP server; TLS teardown can depend on how the server closes connections. Pools must discard failed contexts and never loan out sessions lacking TLS or bound to the wrong identity.

## 10. Troubleshooting

| Symptom | Common Cause Group | Proper Diagnostic Step |
| --- | --- | --- |
| `PKIX path building failed` | Client does not trust server cert chain or server lacks intermediate | Check Java truststore, server chain, trusted CAs |
| Hostname/SAN mismatch | Client URL does not match server SAN | Check endpoint name; fix cert/DNS properly, do not disable verifier |
| TLS reports missing `client certificate` or handshake alert | Server requires certificate that client fails to send or sends invalidly | Check client keystore, alias, key password, server-accepted CAs/EKU |
| OpenSSL handshake succeeds but Spring LDAP fails | OpenSSL and JVM use different configs/CAs/key material | Check `javax.net.ssl.*`, JSSE debug, and actual socket factory |
| `SASL(-) EXTERNAL` / `authMethodNotSupported` | Server lacks EXTERNAL support or different auth policy | Inspect LDAP capabilities, SASL config, and server logs |
| EXTERNAL bind fails despite successful TLS | Client identity to LDAP identity mapping error, unauthorized, or server did not receive client cert | Distinguish using TLS logs, LDAP bind logs, and server mapping rules |
| EXTERNAL bind succeeds but search is denied | Authorization identity lacks required ACLs | Verify mapped identity and specific LDAP permissions |
| Client certificate expired | Client certificate no longer valid or rejected | Renew via PKI, update keystore, and establish fresh connections |
| Infrastructure only provides LDAPS, no StartTLS | Strategy attempts StartTLS on an incompatible endpoint | Choose matching method and client config; never strip auth to bypass errors |

Inspect the cause chain because Spring LDAP may wrap JNDI/TLS exceptions in its own library exceptions. Never assume every error means “wrong LDAP password”: **EXTERNAL does not use a simple bind password as its primary credential**.

### Three Cases Requiring Definitive Resolution

**Case A — server does not request a client certificate.** TLS may succeed in one-way server-authentication mode. At the EXTERNAL step, the server has no TLS client identity to map and may reject the bind. Fix mTLS configuration on server/client; do not convert the setup to SIMPLE bind over a cleartext connection.

**Case B — valid client certificate, wrong permissions.** SASL EXTERNAL succeeds, but ACLs only allow reading a different directory branch. Fix the mapping/ACLs via proper change process and least privilege; never grant broad admin rights “for a quick test.”

**Case C — certificate rotated, but pool holds old sessions.** Contexts created before updating key material still reflect old connections/identities. Reinitialize the `SSLContext`/pool/connections according to architecture and confirm the server sees the new certificate.

## 11. Practice Exercise: Group-Lookup Service with Client Certificate

**Scenario:** An internal access-management application uses Spring LDAP to read `mail` and `memberOf` from `ou=people,dc=example,dc=org`. Operations does not want to manage shared bind passwords. The organization issued `ldap-client.p12` for the service along with `ldap-trust.p12` containing the server’s trusted CA. The LDAP server supports StartTLS, TLS client certificates, and SASL EXTERNAL, with a mapping to a read-only service account.

Answer the following:

1. Which Spring LDAP strategy must be used? Why cannot `DefaultTlsDirContextAuthenticationStrategy` be substituted directly?
2. Why does the application need both a keystore and a truststore?
3. What is the mandatory sequence before `LdapTemplate` is permitted to run a search?
4. If the TLS handshake succeeds but `ldapwhoami -ZZ -Y EXTERNAL` fails, which layer should be inspected?
5. If the connection succeeds but `modify` on an entry is rejected, is it definitely a TLS error?
6. Design at least three negative tests proving the application rejects invalid connections/authentications.

**Suggested Solution:**

1. Use `ExternalTlsDirContextAuthenticationStrategy` on an `LdapContextSource` using `ldap://`, because it performs StartTLS followed by LDAP SASL EXTERNAL. `DefaultTlsDirContextAuthenticationStrategy` uses DN/password simple bind.
2. The keystore provides the client certificate and private key for mTLS; the truststore holds CAs so the client can verify the server. Each side must independently verify the peer’s identity.
3. Open LDAP, succeed with StartTLS, complete TLS handshake and verify the server, server accepts the client certificate, SASL EXTERNAL bind succeeds, and only then send the search.
4. Check whether the server truly requests/receives the client certificate, whether SASL EXTERNAL is enabled, and whether the authorization identity mapping is valid.
5. No. Once bind succeeds, a rejected modify usually stems from ACLs or permissions of the mapped identity; investigate authorization separately.
6. Examples: truststore does not trust server CA, server cert has wrong hostname, client cert is untrusted/expired, server lacks SASL EXTERNAL, mapping does not exist, or StartTLS is rejected. Expect zero fallback to cleartext connections.

### Recommended Test Matrix

| Test | What Must Be Observed |
| --- | --- |
| Valid server certificate; permitted client cert; correct mapping | SASL EXTERNAL bind and ACL-permitted read succeed |
| Server certificate with wrong SAN | Client rejects TLS before LDAP bind |
| Server does not support StartTLS | No switch to simple bind over cleartext connection |
| Client cert rejected or missing private key | mTLS/EXTERNAL is not treated as successful |
| SASL EXTERNAL mapping missing | LDAP authentication rejected; no unintended fallback privileges |
| Mapping has read-only permissions | Search succeeds; Modify rejected per ACL |
| Backup node lacks mTLS/SASL config | No automatic downgrade of authentication method |
| Keystore rotated | New connections use the updated certificate and expected permissions |

## 12. Key Takeaways and References

- `ExternalTlsDirContextAuthenticationStrategy` is Spring LDAP’s **StartTLS + SASL EXTERNAL** strategy; it differs from **StartTLS + SIMPLE bind** in `DefaultTlsDirContextAuthenticationStrategy`.
- **TLS encrypts**, **mTLS identifies the client at the TLS layer**, and **SASL EXTERNAL binds an external identity into LDAP authentication**. All three must work properly when using this model.
- Client certificates and private keys are managed in a **keystore**; trusted CAs for verifying the LDAP server reside in a **truststore**. Always verify chains, SAN/hostname, and TLS policy.
- Do not assume every LDAP server supports SASL EXTERNAL or has certificate mappings. **A successful bind does not imply full LDAP permissions.**
- Disable native JNDI pooling with StartTLS, and test TLS lifecycles, dedicated pools, multiple context sources, referrals, and certificate rotation.
- When TLS or EXTERNAL fails, **abort the connection and report an error**; never fall back to unencrypted binds or bypass identity checks.

**Official Documentation:**

- [Spring LDAP — Configuration, TLS and Authentication Strategies section](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Javadoc — ExternalTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/core/support/ExternalTlsDirContextAuthenticationStrategy.html)
- [Javadoc — AbstractTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/docs/3.3.x/api/java/org/springframework/ldap/core/support/AbstractTlsDirContextAuthenticationStrategy.html)
