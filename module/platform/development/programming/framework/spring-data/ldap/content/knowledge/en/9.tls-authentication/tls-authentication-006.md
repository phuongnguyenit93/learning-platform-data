# SASL and Certificate-Based Authentication When Infrastructure Supports It

In **SPRING_DATA_LDAP**, a Java application connects to an LDAP directory via `ContextSource`, executes `LdapTemplate` or Spring Data LDAP repositories, and reads/writes entries with DNs (*Distinguished Names*), `objectClass` values, and schema-defined attributes. Every connection must be protected against eavesdropping and server impersonation; every operation must also run under an **authenticated LDAP identity** governed by **ACLs** (*Access Control Lists*).

The most common setup is **SIMPLE Bind over TLS**: the application sends a bind DN and password over an encrypted channel. However, when infrastructure includes a **PKI**, and the LDAP server requests client certificates and supports **SASL EXTERNAL**, the application can authenticate using an X.509 certificate without sending an LDAP bind password. In Kerberos environments, **SASL GSSAPI** is another option that does not rely on client X.509 certificates.

The condition **"when infrastructure supports it"** is central: merely having a certificate in a Java keystore or changing `ldap://` to `ldaps://` **does not automatically switch LDAP Bind to certificate-based authentication**. The directory server must support the corresponding mechanism, be configured to request/verify certificates, and map the authenticated identity to authorized permissions.

After this lesson, you will be able to:

- Distinguish TLS, mutual TLS (*mTLS*), LDAP Bind, SASL, authorization, and LDAP ACLs.
- Choose properly between SIMPLE Bind over TLS, SASL EXTERNAL with a client certificate, and SASL GSSAPI/Kerberos.
- Understand the connection sequence over **LDAPS** or **StartTLS**, and avoid sending credentials on an unprotected channel.
- Configure `LdapContextSource` with `ExternalTlsDirContextAuthenticationStrategy` when using StartTLS, or JNDI SASL EXTERNAL over LDAPS.
- Manage keystores/truststores, verify hostnames, rotate certificates, and test *fail-closed* configurations.
- Diagnose TLS handshake errors, client certificate issues, identity mapping failures, Bind errors, and LDAP read/write permission failures.

## 1. Four Layers That Are Easily Confused

A secure LDAP connection involves multiple **distinct** steps:

```text
Java / Spring Data LDAP Application
             |
             | 1. TCP Connection
             v
LDAP endpoint: ldap://:389 or ldaps://:636
             |
             | 2. TLS secures the channel and verifies server certificate
             |    (optionally verifies client certificate under mTLS)
             v
Protected communication channel
             |
             | 3. LDAP Bind:
             |    SIMPLE / SASL EXTERNAL / SASL GSSAPI / ...
             v
Identity confirmed by the LDAP server
             |
             | 4. Identity mapping + ACL/authorization
             v
Search / lookup / add / modify / delete
```

| Layer | Question Answered | Example Mechanisms |
|---|---|---|
| **TLS server authentication** | "Am I talking to the LDAP server with the right name and valid certificate?" | X.509 server cert, trust chain, hostname verification |
| **TLS client authentication / mTLS** | "Does the client of the TLS connection hold a valid certificate?" | Client X.509 cert + private key; server requests and verifies |
| **LDAP authentication (Bind)** | "Which LDAP/SASL identity is performing the operations?" | SIMPLE, SASL EXTERNAL, SASL GSSAPI |
| **Authorization** | "Which entries may that identity read or modify?" | authc/authz identity mapping, LDAP ACLs, directory policy |

**TLS does not equal LDAP Bind.** An `ldaps://` connection can run SIMPLE Bind, SASL EXTERNAL, or another server-supported mechanism. Conversely, mTLS proves the client holds the private key matching a certificate, but it does not automatically grant that client permission to edit `cn=admins,ou=groups,...`.

Terminology:

- **Authentication identity (authcID):** the identity used to authenticate.
- **Authorization identity (authzID):** the identity the server uses to evaluate permissions; it may be mapped from authcID and is not necessarily the same string.
- **SASL:** *Simple Authentication and Security Layer* (RFC 4422), an authentication framework, **not a TLS encryption algorithm**.

## 2. Choosing the Right Mechanism Instead of Guessing

| Option | Client Credential Used for LDAP Auth | Infrastructure Requirements | When Appropriate |
|---|---|---|---|
| **SIMPLE Bind over LDAPS** | Bind DN + password | Server TLS, LDAP account, appropriate security policy | Common service accounts, straightforward operations |
| **SIMPLE Bind over StartTLS** | Bind DN + password **after StartTLS succeeds** | Server supports StartTLS, client handshake succeeds | `ldap://:389` endpoint supporting channel upgrade |
| **SASL EXTERNAL over mTLS** | Authenticated at TLS layer via client cert/private key; SASL EXTERNAL uses that verified identity | PKI, server requests/verifies client cert, supports EXTERNAL and permission mapping | Service-to-directory when PKI exists and bind passwords are to be avoided |
| **SASL GSSAPI** | Kerberos ticket/service principal | KDC, DNS/SPN, time sync, JAAS/GSSAPI, LDAP server support | Kerberos/AD-integrated environments per organizational policy |
| **SASL EXTERNAL over Unix socket** | OS identity/peer credentials | `ldapi:///`, server support and matching policy | Local admin tools; **not** TLS certificates |

SASL EXTERNAL means using an **identity already authenticated by an external layer**. With TLS, that layer can be a **client certificate**; with OpenLDAP over `ldapi:///`, the identity can be the process UID/GID. Therefore, saying "EXTERNAL always uses certificates" is inaccurate.

**No mechanism replaces ACLs.** After Bind succeeds, the server must still restrict permissions per entry/attribute. Never grant admin privileges simply because a client holds a certificate issued by an internal CA.

## 3. Where Do LDAPS and StartTLS Differ?

### 3.1. LDAPS: TLS at Connection Establishment

```text
Client                       LDAP server :636
  | -------- TCP -----------------> |
  | <======= TLS handshake ======> |
  |   verify server cert           |
  |   client cert if server asks   |
  |                                |
  | -- LDAP Bind (SIMPLE/EXTERNAL) ->|
  | <-------- Bind result -------- |
  | -- Search / Modify -----------> |
```

Example URL: `ldaps://ldap.example.org:636`. TLS is established **before** LDAP Bind. You must verify the server certificate, hostname, and trust chain; when using SASL EXTERNAL, you also need a client certificate and appropriate mapping rules.

### 3.2. StartTLS: Upgrading a Plain LDAP Connection

```text
Client                       LDAP server :389
  | -------- TCP -----------------> |
  | -- StartTLS ExtendedRequest --> |
  | <---- StartTLS success ------- |
  | <======= TLS handshake ======> |
  |   verify server/client cert    |
  |                                |
  | -- LDAP Bind ---------------->  |
  | <-------- Bind result -------- |
  | -- Search / Modify -----------> |
```

Example URL: `ldap://ldap.example.org:389` with the **StartTLS** operation per RFC 4511. For credentials requiring protection, StartTLS must succeed **before** performing Bind. If the server does not support upgrading, the client must **reject** the secure flow rather than downgrading to SIMPLE on an unencrypted connection.

| Aspect | LDAPS | StartTLS |
|---|---|---|
| When TLS is established | At connection start | After the LDAP StartTLS Extended Operation |
| Common URL | `ldaps://...:636` | `ldap://...:389` |
| Can use SASL EXTERNAL with cert | Yes, **if server supports it** | Yes, **if server supports it** |
| Can use SIMPLE over TLS | Yes | Yes, **after upgrade succeeds** |
| Typical Spring LDAP config | LDAPS URL or JNDI SSL | `DefaultTlsDirContextAuthenticationStrategy` / `ExternalTlsDirContextAuthenticationStrategy` |

Do not combine **`ldaps://` with a strategy that invokes StartTLS** thinking it provides "double security." They are two different ways of establishing a TLS channel; pick the single mechanism matching your endpoint and server documentation.

## 4. Infrastructure Prerequisites for SASL EXTERNAL with Certificates

A system can genuinely authenticate LDAP with certificates only when **both the Java side and the LDAP server side** are prepared.

### 4.1. Java Client Side

1. Possess an **X.509 certificate for client authentication** and its matching private key.
2. Store the private key in a protected **keystore**, such as PKCS#12, or a compatible secret store/HSM.
3. Have a **truststore** containing trusted CAs to verify the server certificate, if the CA is not already in the default truststore.
4. Ensure the TLS stack selects the right client certificate/key when requested by the LDAP server; check validity dates, trust chain, and *Extended Key Usage* policies as needed.
5. Ensure the LDAP endpoint has a valid hostname matching the server certificate and meets TLS version/cipher suite requirements.
6. Configure the application for **SASL EXTERNAL**, without accidentally sending a SIMPLE Bind username/password.

### 4.2. LDAP Server Side

1. Configure LDAPS or StartTLS and present a valid **server certificate**.
2. Configure the server to **require or accept client certificates** during the TLS handshake, with trust anchors validating the CA that issued client certificates.
3. Support the **SASL EXTERNAL** mechanism and permit its use on the corresponding connection.
4. Define rules **mapping the certificate/Subject DN** to an authorized LDAP authentication/authorization identity.
5. Enforce ACLs granting only required permissions to the mapped identity.
6. Maintain certificate revocation/rotation procedures and monitor TLS/Bind errors.

For example, with **OpenLDAP**, the server needs an appropriate `TLSVerifyClient` policy such as `try` or `demand` to request certificates; if set to `never`, clients are normally not prompted to present a certificate and TLS-based SASL EXTERNAL will not be available. Exact configuration varies across OpenLDAP, Active Directory, 389 Directory Server, and commercial products; **never copy configuration from one vendor blindly to another**.

Note: TLS certificate validation can succeed while **SASL Bind still fails** if the server cannot map the certificate to an account. Do not conflate these two error categories.

## 5. Server Certificate, Client Certificate, Keystore, and Truststore

These two sets of artifacts serve distinct purposes:

| Material | Who Owns It? | What Is It Used For? | Has Private Key? |
|---|---|---|---|
| LDAP **server certificate** | LDAP server | Client verifies server endpoint | Server holds its own private key |
| **Client certificate** | Java application | Server checks TLS client identity | Java client needs matching private key |
| Java **keystore** (client) | Java application | Holds client private key + certificate chain | **Yes** |
| Java **truststore** (client) | Java application | Holds trusted CAs/certificates to verify server | Usually does **not** hold client private key |
| Server trust anchors | LDAP server | Verifies client certificate chain | Does not need client private key |

Deployment example:

```text
/run/secrets/ldap-client.p12        # PKCS12: PrivateKeyEntry + certificate chain
/etc/ssl/private/ldap-trust.p12     # PKCS12: Trusted CA of the LDAP server
```

These paths are Linux/container examples. On Windows, you can use the Windows Certificate Store or an enterprise-approved secret management mechanism. Never store certificate private keys in a repository; never print keystore passwords to logs, traces, or shell commands stored in history.

JSSE typically reads JVM system properties such as:

```properties
javax.net.ssl.keyStore=/run/secrets/ldap-client.p12
javax.net.ssl.keyStoreType=PKCS12
javax.net.ssl.trustStore=/etc/ssl/private/ldap-trust.p12
javax.net.ssl.trustStoreType=PKCS12
```

**Note:** these are **JVM system properties**, not default keys in Spring Boot's `application.yml`. They must be set via JVM launch configuration/secret manager or through an explicitly configured `SSLContext`/`SSLSocketFactory`. Private key/keystore/truststore passwords must be supplied via an appropriate secure secrets mechanism; never write real values in documentation or source code.

JSSE system properties have **JVM-wide** scope by default. Applications connecting to multiple LDAP directories/tenants with different client certificates may need dedicated `SSLContext` and socket factory instances instead of mutating `System.setProperty(...)` at runtime between requests.

**Never disable hostname verification** and never use a "trust all certificates" `TrustManager` to make tests or production pass. If you see `PKIX path building failed`, fix the trust chain/server certificate; if you see a hostname mismatch, fix the URL/SAN/certificate or DNS rather than turning off hostname checks.

## 6. Spring LDAP: StartTLS + SASL EXTERNAL Using a Client Certificate

Spring LDAP provides `DirContextAuthenticationStrategy` for creating `DirContext` instances that need TLS and a Bind mechanism other than the default SIMPLE Bind.

- `DefaultTlsDirContextAuthenticationStrategy`: StartTLS, then **SIMPLE Bind** with user DN/password.
- `ExternalTlsDirContextAuthenticationStrategy`: StartTLS, then **SASL EXTERNAL**, using the client certificate identity authenticated during TLS.

### 6.1. Dedicated Bean Configuration

The example below assumes endpoint `ldap://ldap.example.org:389` supports StartTLS + SASL EXTERNAL and the JVM has already loaded the appropriate keystore/truststore.

**`CertificateLdapConfiguration.java`**

```java
package com.example.ldap;

import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.ExternalTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class CertificateLdapConfiguration {

    @Bean("certificateContextSource")
    public LdapContextSource certificateContextSource() {
        LdapContextSource source = new LdapContextSource();

        // StartTLS must begin with ldap://, not ldaps://.
        source.setUrl("ldap://ldap.example.org:389");
        source.setBase("dc=example,dc=org");
        source.setAnonymousReadOnly(false);
        source.setPooled(false); // Disable native JNDI connection pooling.

        source.setAuthenticationStrategy(
                new ExternalTlsDirContextAuthenticationStrategy());

        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "3000",
                "com.sun.jndi.ldap.read.timeout", "5000"));

        // Do not set SIMPLE Bind userDn/password in the EXTERNAL example.
        // The actual credential is supplied by the TLS client certificate.
        return source;
    }

    @Bean("certificateLdapTemplate")
    public LdapTemplate certificateLdapTemplate(
            @Qualifier("certificateContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Spring invokes `afterPropertiesSet()` during the bean lifecycle; if instantiating `LdapContextSource` **outside Spring**, invoke the required initialization method after setting properties.

**Non-negotiable assumptions:**

- `source.setUrl("ldap://...:389")` relies on **StartTLS** executed by the strategy; if the server lacks StartTLS, context creation must fail.
- The client certificate/private key resides in the configured keystore or TLS socket factory; Java will not automatically take the LDAP server's certificate and treat it as a client credential.
- You must verify that the server accepts and maps the certificate identity to an LDAP account with the right ACLs.
- `setPooled(false)` disables **native JNDI pooling**. If context pooling is needed for high throughput, use appropriate Spring LDAP pooling after testing the TLS/context lifecycle and preventing cross-identity reuse.
- `read.timeout` differs from `connect.timeout` and also from an LDAP search's time limit; tune according to SLOs and environment.

### 6.2. Using `LdapTemplate` with the Mapped Identity

**`CertificateDirectoryReader.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.InvalidAttributeValueException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class CertificateDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public CertificateDirectoryReader(
            @Qualifier("certificateLdapTemplate")
            LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readNameByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        AttributesMapper<String> mapper = attrs -> {
            Attribute cn = attrs.get("cn");
            if (cn == null || cn.size() == 0) {
                throw new InvalidAttributeValueException("Missing cn");
            }
            return (String) cn.get();
        };

        return ldapTemplate.lookup(dn, mapper);
    }
}
```

This snippet reads only `cn` by a DN relative to base `dc=example,dc=org`. If server infrastructure maps the certificate to a **service account allowed only to read `ou=people`**, the query succeeds; if ACLs deny it, it must fail or omit attributes per server semantics. **Never validate certificate setup solely by seeing the Java bean initialize**; execute a query that verifies identity/ACLs.

When an application also enables Spring Boot LDAP auto-configuration, ensure **repositories and `LdapTemplate` actually use `certificateContextSource`** rather than accidentally wiring another `ContextSource` configured for SIMPLE Bind. Use explicit bean names/`@Qualifier` annotations as shown above.

## 7. Plain JNDI: LDAPS + SASL EXTERNAL

If the endpoint offers **LDAPS from the start**, you can use JNDI with `Context.SECURITY_AUTHENTICATION="EXTERNAL"`. The following example uses Java 17 with JSSE system properties configured before launch.

**`ExternalBindExample.java`**

```java
package com.example.ldap;

import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.ldap.InitialLdapContext;

public final class ExternalBindExample {

    public static void main(String[] args) throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
                "ldaps://ldap.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "EXTERNAL");
        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");

        // Do not set Context.SECURITY_PRINCIPAL / SECURITY_CREDENTIALS.
        // The identity for EXTERNAL comes from the TLS client certificate.
        DirContext context = new InitialLdapContext(env, null);
        try {
            Attributes attrs = context.getAttributes(
                    "uid=lan,ou=people,dc=example,dc=org",
                    new String[] {"cn"});

            Attribute cn = attrs.get("cn");
            System.out.println(
                    cn == null ? "<unable to read cn>" : cn.get());
        } finally {
            context.close();
        }
    }
}
```

With `ldaps://`, JNDI opens the TLS channel immediately; the example **does not call StartTLS again**. If the LDAP server does not receive a valid certificate identity or does not support EXTERNAL, Bind must fail. On some providers, connecting without a client certificate may behave unexpectedly; **never treat having `EXTERNAL` in the environment map as proof that the intended service account authenticated**.

**Difference from Spring LDAP code:** plain JNDI has no `ContextSource.base`, so the `getAttributes(...)` example passes the **full DN**. With `LdapContextSource.setBase("dc=example,dc=org")`, `LdapTemplate` calls typically pass **relative** DNs.

## 8. SASL GSSAPI: Alternative for Kerberos Environments

SASL GSSAPI uses Kerberos v5 and **does not use a client TLS certificate as the primary credential for this mechanism**. It fits when enterprise infrastructure already operates a Kerberos KDC, LDAP service principals, and keytab/ticket management.

```text
Java service
    |
    | JAAS/Kerberos: obtains Ticket Granting Ticket / service ticket
    v
KDC / Kerberos realm
    |
    | GSSAPI exchanges SASL tokens inside LDAP Bind
    v
LDAP server: authenticates principal, maps identity, enforces ACLs
```

In JNDI:

```java
// Illustrative partial configuration snippet, not a complete program.
env.put(Context.SECURITY_AUTHENTICATION, "GSSAPI");

// Depending on backend and provider policy:
env.put("javax.security.sasl.qop", "auth-int");

// Before creating the context:
// - JAAS/Subject must hold valid Kerberos credentials;
// - DNS, FQDN, and SPN ldap/<host>@REALM must be accurate;
// - KDC/time sync and ticket lifetime must be valid.
```

Common SASL QOP values:

| QOP | Meaning | Note |
|---|---|---|
| `auth` | Authentication only | Does not encrypt application payloads |
| `auth-int` | Authentication + integrity protection | Requires provider/server support |
| `auth-conf` | Authentication + integrity + confidentiality | Requires provider/server support |

When using GSSAPI, many systems still layer TLS underneath to verify the endpoint and satisfy encryption policies. Do not rely on `auth-int` as if it offered the same confidentiality guarantees as `auth-conf` or TLS. **Never fall back to SIMPLE over cleartext TCP** if Kerberos fails.

Applications using Kerberos must properly configure JAAS, `Subject`/execution context, keytab/ticket renewal, and server principal mapping rules. That is a different configuration path from `ExternalTlsDirContextAuthenticationStrategy`.

## 9. Mapping X.509 Certificates to LDAP Identities

A client certificate may have a Subject like:

```text
CN=directory-reader,OU=Applications,O=Example Org,C=VN
```

That is an **X.509 Subject DN**, not necessarily the DN of an entry in the directory:

```text
X.509 Subject DN:
  CN=directory-reader,OU=Applications,O=Example Org,C=VN

LDAP authorization identity may be mapped to:
  cn=directory-reader,ou=service,dc=example,dc=org
```

In OpenLDAP, SASL EXTERNAL obtains the identity from the authenticated connection; **authz-regexp** rules or equivalent mapping config can translate the authentication identity into an LDAP authorization DN. Other LDAP products may map by SAN, Subject, issuer, certificate mapping rules, or account attributes.

**Mappings must be designed tightly:**

1. One service certificate should correspond to **the exact allowed application identity**.
2. Validate CA, certificate purpose, validity dates, and revocation policies per organizational PKI.
3. Never treat "contains `CN=admin`" in a Subject as granting admin rights.
4. Never use overly broad mapping rules that collapse multiple distinct certificates into a privileged account.
5. In multi-tenant/multi-directory setups, ensure mappings scope accurately and prevent cross-tenant privilege escalation.
6. Verify the **actual authorization identity** after Bind rather than inferring it from a client keystore alias.

For instance, if mapping resolves the service to `cn=directory-reader,ou=service,dc=example,dc=org`, ACLs should allow reading only the directory attributes needed by the application. Updating emails, deleting users, or managing `groupOfNames.member` must require a service identity with explicit privileges or be denied by policy.

**Distinguish three names:** the X.509 Subject DN, the LDAP entry DN, and the DN passed to `LdapTemplate.lookup(...)` may all look like DN strings, yet they **do not represent the same entity**.

## 10. Testing Outside the Application Before Integrating Spring

Before editing Spring Boot configuration, test the endpoint/server with infrastructure LDAP tools. Example for **OpenLDAP client tools** on Linux:

```bash
# Configure PEM client cert/key files for ldap-utils, not Java PKCS12.
export LDAPTLS_CACERT=/etc/ldap/tls/ldap-ca.pem
export LDAPTLS_CERT=/run/secrets/ldap-client.pem
export LDAPTLS_KEY=/run/secrets/ldap-client.key

# Mandatory StartTLS (-ZZ), then SASL EXTERNAL:
ldapwhoami -H ldap://ldap.example.org:389 -ZZ -Y EXTERNAL

# Or LDAPS from the start:
ldapwhoami -H ldaps://ldap.example.org:636 -Y EXTERNAL

# Read-only lookup of an entry after successful bind:
ldapsearch -LLL \
  -H ldap://ldap.example.org:389 -ZZ -Y EXTERNAL \
  -b "ou=people,dc=example,dc=org" \
  -s one "(uid=lan)" dn cn
```

These commands assume LDAP client tools are installed and certificate files have appropriate permissions. Java libraries **do not automatically read** OpenLDAP's `LDAPTLS_CERT`/`LDAPTLS_KEY` environment variables; Java uses JSSE keystores/truststores or a custom TLS socket factory.

Upon successful authentication, `ldapwhoami` typically displays the resulting authz identity; compare it against the expected account and ACLs. If Bind fails immediately when the cert is absent, that is an important signal verifying server policy—**never "fix" it by enabling anonymous reads or disabling certificate verification**.

If your directory is not OpenLDAP, use its corresponding CLI and documentation. Do not assume every server displays identities or supports SASL EXTERNAL in the exact same way as OpenLDAP.

## 11. Pooling, TLS Lifecycle, and End-User Authentication

### 11.1. Do Not Arbitrarily Enable Native JNDI Pooling with StartTLS

Spring LDAP recommends **disabling native LDAP pooling** when using `TlsDirContextAuthenticationStrategy` implementations. StartTLS alters channel state and has specific TLS teardown requirements; improper pooling can reuse connections in an inconsistent state or complicate lifecycle control.

```java
source.setPooled(false);
source.setAuthenticationStrategy(
        new ExternalTlsDirContextAuthenticationStrategy());
```

Under heavy load, evaluate **Spring LDAP pooling support** (Commons Pool 2) per library version and compatibility. Monitor active/idle/waiting contexts, borrow duration, connection/TLS errors, certificate expiry, and context return behavior. Never mix native pooling with Spring pooling haphazardly.

### 11.2. Do Not Reuse a Service Certificate as End-User Authentication

These are two separate problems:

- **Service-to-directory:** the Spring application uses a service account certificate to read/write entries per granted ACLs.
- **User authentication:** proving that an end user possesses credentials matching their account.

A successful `LdapTemplate.lookup(...)` using a service certificate **does not verify an end user's password**. When an application lets users sign in with passwords, use a dedicated authentication flow (such as user bind under an approved pattern) or an identity provider/SSO solution. Never treat `ldapTemplate.authenticate(...)` or a service-certificate pool as a way to automatically "impersonate" individual users.

If multiple service identities/certificates exist, select the right identity per business flow; avoid sharing a single admin-privileged authenticated context across all end-user-driven requests.

## 12. Security Across the Certificate and Connection Lifecycle

| Risk | Mitigation |
|---|---|
| Keystore holding private key is exposed | Secret manager/HSM, read-only mount, least-privilege file permissions, never commit to Git |
| Keystore password appears in shell history/logs | Supply secrets via secure runtime injection, never hardcode or print |
| Invalid server certificate | Maintain trust chain and hostname verification; never use `trustAll` |
| Client certificate expires | Monitor expiry and schedule rotation before expiration |
| Revoked certificate remains accepted | Enforce revocation/CRL/OCSP policies per PKI and LDAP server capabilities |
| Overly broad certificate mapping | Explicit identity mapping rules, least-privilege ACLs, and negative tests |
| StartTLS fails and falls back to SIMPLE Bind | **Fail closed**; never downgrade to cleartext |
| Misrouted endpoint or referral to another host | Allowlists, TLS hostname/CA validation, and credential forwarding policies |
| Rotated certificate deployed, but pool keeps old connections | Design safe restart/SSLContext rebuild and connection draining |
| LDAP logs contain passwords, private keys, or user info | Sanitize logs; never log TLS key material or filters containing personal data |

**Rotation:** replacing the keystore file at the same path does not necessarily cause existing connections or an already-initialized `SSLContext` to **reload the new certificate**. Depending on the TLS mechanism, you may need to recreate beans/`SSLContext`, drain pools, or perform a rolling restart. Plan this procedure before certificates approach expiration.

**TLS policy:** use actively maintained protocol versions and cipher suites (typically TLS 1.2/1.3 per org policy), and enforce SAN/hostname and trust chain checks. Never re-enable legacy protocols/ciphers for compatibility without a formal risk review.

## 13. Integration Testing: Verify Both Success and Failure

You cannot prove EXTERNAL authentication using unit tests that merely mock `LdapTemplate`. You need a test LDAP directory or staging environment with a TLS endpoint, certificate authority, client certificates, identity mappings, and ACLs matching production.

### 13.1. Sample Fixtures and Identities

Test example:

```text
LDAP endpoint:
  ldap://ldap-test.example.org:389 + StartTLS

Service certificate:
  Subject CN=directory-reader,OU=Applications,O=Example Org

Expected mapped LDAP identity:
  cn=directory-reader,ou=service,dc=example,dc=org

Test entry:
  uid=lan,ou=people,dc=example,dc=org
  objectClass=inetOrgPerson
  uid=lan
  cn=Lan Nguyen
  sn=Nguyen
```

```java
// Integration PSEUDOCODE (requires a real TLS/LDAP environment):
// 1. Create ContextSource with ExternalTlsDirContextAuthenticationStrategy.
// 2. Acquire context -> StartTLS succeeds -> EXTERNAL Bind succeeds.
// 3. Read CN of uid=lan using LdapTemplate.
// 4. Verify bound identity (ldapwhoami / server audit).
// 5. Attempt a write operation disallowed for reader:
//    LDAP server must reject per ACL without modifying data.
```

### 13.2. Verification Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid client cert, right mapping, sufficient read ACL | EXTERNAL Bind succeeds; permitted attributes read accurately |
| No client certificate supplied | Cert-requiring flow fails to authenticate as the service identity |
| Expired/untrusted client certificate | TLS or Bind fails per server policy |
| Valid client certificate, but unmapped | Does not inherit another account's rights; clear authc/authz failure |
| Mapped as reader, attempts write to admin group | Server rejects per ACL |
| Server certificate signed by unknown CA | Java rejects trust chain; no trust-all |
| Server certificate SAN mismatches hostname | Java rejects or test detects misconfiguration; endpoint identification stays enabled |
| Server does not support StartTLS | TLS-mandatory connection fails; no credentials sent in cleartext |
| Server supports TLS, but not EXTERNAL | EXTERNAL Bind fails; no automatic fallback to SIMPLE |
| TLS established, but client certificate not sent | Detects misconfigured key material/server request |
| Native pooling accidentally enabled with StartTLS | Config test fails or enforces `setPooled(false)` |
| Cert rotation while contexts remain alive | New connections use new credentials; old cert does not persist indefinitely |
| GSSAPI missing ticket, SPN, or clock skew | Bind fails with Kerberos-specific cause, not misread as cert error |
| Referral to another host | Credentials/certificates not sent to unauthorized endpoints |

Negative tests should include **assertions on actual identity and ACLs**, not just `assertThrows(Exception.class)`. For write tests, use a dedicated naming context and limited-privilege account; never run write/delete tests against a production directory.

### 13.3. Testing Spring Configuration

Automated tests should also verify:

```java
// JUnit/Spring PSEUDOCODE:
// assertSame(certificateContextSource,
//            beanFactory.getBean("certificateContextSource"));
// assertFalse(certificateContextSource.isPooled());
// assertEquals("dc=example,dc=org",
//              certificateContextSource.getBaseLdapPathAsString());
// Integration tests must open real TLS and bind;
// inspecting beans via reflection/config does NOT prove authentication works.
```

When multiple `ContextSource` beans exist in one application, verify that Spring Data LDAP repositories actually wire to the right bean. Otherwise, a passing `LdapTemplate` certificate test does not prove repository code uses EXTERNAL rather than another credential.

## 14. Layer-by-Layer Troubleshooting

| Symptom | Causes to Inspect | Resolution |
|---|---|---|
| `SSLHandshakeException`, `PKIX path building failed` | Client does not trust CA/server certificate chain | Install the right CA in truststore; inspect chain and expiry |
| Hostname mismatch | Endpoint URL differs from server cert SAN | Fix DNS/SAN/URL; do not disable verification |
| TLS handshake requests client cert, none sent | Keystore lacks `PrivateKeyEntry`, wrong alias, server requires different cert | Check private key, certificate chain, and TLS client auth policy |
| `AuthenticationNotSupportedException` / unsupported mechanism | Server does not advertise/allow EXTERNAL or GSSAPI | Check `supportedSASLMechanisms` and post-TLS server policy |
| TLS succeeds, yet `invalidCredentials (49)` or Bind fails | Certificate mapping, account, or SASL policy error | Inspect authc/authz mapping and server-side audit logs |
| Bind succeeds, yet search is empty/denied | ACL, base DN, scope, filter, or missing attribute permission | Check permissions and DN; do not assume a cert failure |
| StartTLS strategy used with `ldaps://` | Mixed up two TLS mechanisms | Use `ldap://` for StartTLS strategy or plain JNDI LDAPS |
| SASL GSSAPI reports missing credentials | Wrong JAAS/`Subject`/keytab/ticket | Check Kerberos login, SPN, KDC, and clock skew |
| Keystore path fails on every restart | Cert/secret not mounted or wrong runtime config | Standardize secret provisioning and startup validation |
| Old client cert still used after rotation | SSLContext/connection pool not refreshed | Drain/recreate TLS contexts; rolling restart |
| User logs in successfully merely because service cert read the entry | Confused service-to-directory with end-user auth | Implement a separate end-user authentication flow |

During investigation, prioritize logging **phase** and **error category**:

```text
event=ldap_connect_failed phase=tls_handshake reason=untrusted_server_cert
event=ldap_bind_failed phase=sasl_external reason=identity_mapping
event=ldap_operation_denied phase=search reason=insufficient_access
```

This is an event-naming illustration, **not actual log output from a specific LDAP product**. Never log private keys, passwords, Kerberos tokens, or sensitive attribute payloads; user DNs and certificate Subjects may constitute personal data and require log-level controls.

## 15. Production Readiness Checklist

Before enabling certificate-based authentication:

1. **Verify real capability:** confirm the LDAP server supports StartTLS/LDAPS, requests client certs, and enables SASL EXTERNAL; or select GSSAPI if the organization uses Kerberos.
2. **Standardize trust:** verify CAs, SAN/hostnames, certificate chains, expiry, revocation, and TLS policies.
3. **Protect private keys:** use a secret store, least-privilege file permissions, and never commit keystores or passwords.
4. **Verify mapped identity:** know the exact authzID granted by the server after Bind and what its ACLs permit.
5. **Fail closed:** if TLS or SASL EXTERNAL fails, never downgrade to unencrypted SIMPLE or anonymous access.
6. **Separate roles:** service certificates authenticate service-to-directory connections, not end users.
7. **Control pooling:** disable native pooling with StartTLS strategies and test context lifecycles if Spring pooling is required.
8. **Bound connections:** set appropriate connect/read timeouts, search scopes, and projections; do not grant directory-wide read/write rights beyond need.
9. **Test certificates and ACLs:** cover happy paths as well as invalid certs, missing mappings, insufficient rights, rotation, and failover.
10. **Operational observability:** track handshake/bind/search latency, failure rates by error layer, and cert expiration—never put credentials in metrics or logs.

## 16. Self-Assessment Questions

1. How do TLS server authentication, TLS client authentication, LDAP Bind, and ACLs differ?
2. Why doesn't simply changing `ldap://` to `ldaps://` automatically switch LDAP from SIMPLE to SASL EXTERNAL?
3. Where does SASL EXTERNAL obtain its identity? When is it not based on TLS certificates?
4. At which authentication step do `DefaultTlsDirContextAuthenticationStrategy` and `ExternalTlsDirContextAuthenticationStrategy` differ?
5. Why must StartTLS succeed **before** sending SIMPLE Bind credentials?
6. Whose private key does a keystore hold, and whom does a truststore's CA verify?
7. What goes wrong when a client certificate is valid yet has no identity mapping on the LDAP server?
8. Why can an X.509 Subject DN differ from both the LDAP authorization DN and the DN passed to `lookup`?
9. What infrastructure does SASL GSSAPI require? Does it require client X.509 certificates?
10. When an LDAP connection uses StartTLS, why should native JNDI pooling be avoided unless specifically designed for?
11. Why doesn't a successful `LdapTemplate.lookup` using a service certificate prove an end user has logged in?
12. How should the application respond if the server certificate is untrusted or the server does not support SASL EXTERNAL?

**Remember:** Certificate-based authentication is only viable when **the LDAP server requests/verifies client X.509 certificates, supports SASL EXTERNAL, and maps that identity to appropriate ACLs**. Spring LDAP supports `ExternalTlsDirContextAuthenticationStrategy` for StartTLS + EXTERNAL; JNDI can also use `EXTERNAL` over LDAPS. For Kerberos, `GSSAPI` is an alternative SASL mechanism. TLS secures the channel, SASL/Bind establishes identity, and LDAP ACLs determine permissions. Never trade away security by disabling TLS checks, falling back to cleartext, or sharing credentials across roles.

### References

- IETF [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): LDAP Bind mechanisms, SASL usage, and channel security.
- IETF [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422): SASL framework, authentication/authorization identities, and EXTERNAL.
- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP Bind, StartTLS Extended Operation, and protocol result codes.
- Spring LDAP Reference — [Configuration: TLS / Authentication Strategies](https://docs.spring.io/spring-ldap/reference/configuration.html): `DefaultTlsDirContextAuthenticationStrategy`, `ExternalTlsDirContextAuthenticationStrategy`, and native pooling warnings.
- Spring LDAP API — [`ExternalTlsDirContextAuthenticationStrategy`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/ExternalTlsDirContextAuthenticationStrategy.html), [`AbstractContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html).
- Oracle Java JNDI — [SSL and Custom Sockets](https://docs.oracle.com/javase/tutorial/jndi/ldap/ssl.html): LDAPS, TLS client certificates, and SASL EXTERNAL.
- Oracle — [Java SASL API Programming and Deployment Guide](https://docs.oracle.com/en/java/javase/12/security/java-sasl-api-programming-and-deployment-guide1.html): GSSAPI, Kerberos, JAAS, and SASL QOP.
- OpenLDAP — [Administrator's Guide: Using SASL](https://openldap.com/doc/admin25/sasl.html): SASL EXTERNAL, certificate identities, and `ldapi`.
- OpenLDAP — [Administrator's Guide: Using TLS](https://directory.openldap.org/doc/admin26/guide.html): TLS client certificates, `TLSVerifyClient`, and server requirements.
