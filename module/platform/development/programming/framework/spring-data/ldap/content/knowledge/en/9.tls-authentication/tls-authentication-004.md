# Negotiating StartTLS via Spring LDAP Authentication Strategies

When a Java application uses **Spring Data LDAP** to look up users, groups, read attributes, or perform CRUD operations through `LdapRepository` and `LdapTemplate`, data travels over a connection to an LDAP server. If the connection is unprotected, query details, directory results, and especially credentials sent via **SIMPLE bind** can be exposed on the wire. **StartTLS** allows opening an `ldap://` connection and upgrading that same connection to a TLS channel **before** sending credentials that require protection.

This lesson in the **TLS and Authentication** chapter delves into how Spring LDAP negotiates StartTLS through `DirContextAuthenticationStrategy`, choosing `DefaultTlsDirContextAuthenticationStrategy` or `ExternalTlsDirContextAuthenticationStrategy`, configuring `LdapContextSource`, verifying certificates, handling errors, and testing the connection. Understanding this accurately comes before optimizing repositories, selecting base DNs, querying with LDAP filters, using ODM to map entries to Java objects, or writing data to the directory.

## 1. First, Distinguish LDAP, LDAPS, and StartTLS

| Mechanism | Common URL | When Is the TLS Channel Formed? | Key Takeaway |
|---|---|---|---|
| Plain LDAP (no TLS) | `ldap://host:389` | Never, unless the client upgrades | Never send SIMPLE bind with a password over an unprotected channel |
| **StartTLS** | `ldap://host:389` | After the StartTLS extended request on the initial LDAP connection | Client must request upgrade and verify TLS **before** password bind |
| **LDAPS** (LDAP over TLS) | `ldaps://host:636` | TLS is established from the start of the connection | No separate StartTLS operation needed |

Ports **389** and **636** are common conventions, not immutable requirements: real environments may configure different ports. What matters is that **the URL scheme and TLS mechanism match**—for example, do not set `ldaps://` while still expecting a StartTLS strategy to upgrade the connection a second time.

StartTLS is an **LDAP extended operation** (OID `1.3.6.1.4.1.1466.20037`). It is not an LDAP search command, a user attribute, or an authentication method. After the server accepts the request, client and server perform the TLS handshake; **only when the handshake and certificate verification succeed** should LDAP authentication and queries proceed.

```text
Java Application                LDAP server
      |                               |
      |---- TCP to ldap://:389 ------>|
      |                               |
      |---- StartTLS request -------->|
      |<--- StartTLS success ---------|
      |<==== TLS handshake ==========>|  verify CA, hostname, cert validity
      |                               |
      |---- SIMPLE bind (in TLS) ---->|  or SASL EXTERNAL over TLS
      |<--- bind result (in TLS) -----|
      |---- search/lookup/modify ---->|  all operations over TLS channel
      |<--- LDAP result -------------|
```

The diagram shows the **happy path**. If the server does not support StartTLS, rejects the upgrade, presents an invalid certificate, or fails the handshake, the client **must halt** protected operations. Never silently continue with a SIMPLE bind over a cleartext connection (*fail open*).

## 2. StartTLS Is Not an LDAP Identity Authentication Method

In system design, two concepts must be kept separate:

- **TLS (transport security):** encrypts traffic and verifies server identity via certificates; can also authenticate a client certificate when configured.
- **LDAP authentication (bind):** determines the identity/privileges that the directory associates with the connection, such as SIMPLE bind with DN + password or SASL EXTERNAL based on a client certificate.

Therefore, **"using TLS" does not mean "bind succeeded"**. A TLS channel can be secure while the server still rejects the password, the account lacks ACL permissions to read `ou=people`, or the schema forbids a `modify` operation.

For example:

```text
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
```

The DN identifies the entry's position in the directory; `objectClass` relates to the schema; `uid`, `cn`, and `sn` are LDAP attributes. They are **not parameters of the TLS handshake**. TLS protects access to these entries in transit, while **DN, schema, LDAP filters, and ACLs** still govern whether lookup/CRUD operations are valid and permitted.

## 3. Role of `DirContextAuthenticationStrategy`

In Spring LDAP, `LdapContextSource` creates and manages the lifecycle of `DirContext` instances used by `LdapTemplate` and repositories. By default, Spring LDAP typically uses **SIMPLE authentication**. When StartTLS is needed, you customize how contexts are created and authenticated using a TLS-capable `DirContextAuthenticationStrategy`.

Conceptually, the strategy is invoked in two phases:

1. **Prepare the JNDI environment** before creating the context, preventing SIMPLE credentials from being applied prematurely on an un-upgraded connection.
2. **Process the context after creation:** execute the StartTLS operation, perform the TLS handshake, and then apply the chosen authentication mechanism over the protected channel. When closing the context, the strategy also manages closing TLS accordingly.

This is why **merely setting `spring.ldap.urls=ldap://...` does not enable StartTLS**. An `ldap://` URL does not request an upgrade; you must configure the strategy and verify that the server accepts StartTLS before bind.

Spring LDAP provides two key TLS strategies:

| Strategy | LDAP Authentication After TLS Negotiation | Conditions for Use |
|---|---|---|
| `DefaultTlsDirContextAuthenticationStrategy` | **SIMPLE bind** with principal and password over the TLS channel | Directory has a bind account, supports StartTLS, and policy allows SIMPLE bind over a secure channel |
| `ExternalTlsDirContextAuthenticationStrategy` | **SASL EXTERNAL** based on client certificate / TLS peer identity | Directory supports SASL EXTERNAL, verifies client certificates, and maps the certificate to an identity/ACL |

Do not confuse **EXTERNAL SASL** with "enabling SSL verification": both strategies require verifying the **server** certificate. The EXTERNAL strategy additionally requires client certificate authentication, **not just a truststore** containing the server's CA.

## 4. Configuring StartTLS with SIMPLE Bind via `DefaultTlsDirContextAuthenticationStrategy`

Here is a Spring Boot example using **application-specific properties** to avoid confusion with auto-configuration. Assume the directory is `ldap.example.org`, suffix `dc=example,dc=org`, and a service account granted narrow read permissions.

```yaml
app:
  ldap:
    url: ldap://ldap.example.org:389
    base: dc=example,dc=org
    bind-dn: cn=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Never place real passwords in YAML or source code; the environment variable here simply represents injecting secrets from the runtime environment. File permissions, config logs, and secret management platforms still need protection.

Complete Java configuration example using standard Spring LDAP APIs:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapStartTlsConfiguration {

    @Bean
    public LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.password}") String password) {

        DefaultTlsDirContextAuthenticationStrategy tls =
                new DefaultTlsDirContextAuthenticationStrategy();
        tls.setShutdownTlsGracefully(false); // Default value; see lifecycle section.

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);            // ldap://, NOT ldaps://
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setAuthenticationStrategy(tls);
        source.setPooled(false);       // Disable native JNDI LDAP pooling.
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

When running inside a Spring container, `LdapContextSource` receives lifecycle initialization after the bean is created. If instantiating the source **outside a Spring container**, finish configuration and call `afterPropertiesSet()` per the `AbstractContextSource` contract.

**Design point to verify against your Spring Boot version:** when you declare `LdapContextSource` and `LdapTemplate` manually, Boot auto-configuration may back off in favor of your custom beans. Do not simultaneously declare duplicate default context sources without knowing which one repositories use. Spring Data LDAP repositories and `LdapTemplate` must use the context source configured with the StartTLS strategy.

### Variant: Letting Spring Boot Auto-Configure the Context Source

With Spring Boot versions that automatically wire a `DirContextAuthenticationStrategy` bean into the Boot-created `LdapContextSource`, you can use:

```yaml
spring:
  ldap:
    urls: ldap://ldap.example.org:389
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.DirContextAuthenticationStrategy;

@Configuration
public class LdapTlsStrategyBean {
    @Bean
    public DirContextAuthenticationStrategy ldapTlsStrategy() {
        return new DefaultTlsDirContextAuthenticationStrategy();
    }
}
```

**Do not apply both variants simultaneously** if they produce competing beans. Always verify against the documentation for the **exact Boot version** you are using. Specifically, properties like `spring.ldap.ssl.bundle` or `spring.ldap.ssl.enabled` meant for **LDAPS** in supporting Boot versions **do not replace StartTLS configuration on `ldap://`**. If a custom socket factory is needed for StartTLS, configure it on the TLS strategy.

## 5. Reading an Entry Over a Configured StartTLS Channel

Once `LdapContextSource` is properly configured, `LdapTemplate` or `LdapRepository` query code **does not have to send StartTLS commands manually on every call**. The authentication strategy handles that during context/connection creation.

Example reading a user by `uid` under `ou=people`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class SecureDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public SecureDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        LdapQuery q = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<String> mapper =
                attrs -> (String) attrs.get("cn").get();

        return ldapTemplate.search(q, mapper);
    }
}
```

This code assumes a context base of `dc=example,dc=org`, so `ou=people` is a **relative search base**. The filter builder properly escapes `uid` according to LDAP filter syntax; never write `"(uid=" + uid + ")"` with external input. Directory `objectClass` and schema determine which entries are valid; the bind account must have ACL permission to read `cn`.

If the application has ODM `@Entry` entities, `javax.naming.Name` `@Id` fields, `@Attribute` mappings, and `LdapRepository` interfaces, they **all use the LDAP connection through the configured context source** rather than negotiating TLS separately per annotation. `save`, `delete`, `rename`, or `LdapTemplate.modifyAttributes` remain subject to ACLs and schema, even though the transport channel is protected.

## 6. Why Must SIMPLE Bind Occur After TLS?

In SIMPLE bind, the client sends the principal and credentials using the LDAP mechanism. **SIMPLE does not encrypt passwords on its own**: transport confidentiality depends entirely on the underlying TLS layer.

A proper flow requires:

1. Open an `ldap://` connection to a trusted server.
2. Send the **StartTLS extended request** before transmitting protected credentials.
3. Receive upgrade acceptance; perform the TLS handshake.
4. Verify the **certificate chain, hostname, validity period, and trust policy**.
5. Execute SIMPLE bind **inside TLS** using the configured account.
6. Perform LDAP search/lookup/modify operations over the same secure channel.

If the server rejects StartTLS, "retrying with SIMPLE without TLS" is a **dangerous downgrade**. Automatic failover mechanisms must also **negotiate and verify TLS on every new connection**. Having multiple fallback URLs does not mean the secondary server's certificate can be skipped.

> **Important:** StartTLS protects the connection after negotiation. The initial LDAP exchange requesting StartTLS occurs before TLS exists, so the application **must never send passwords or sensitive data prior to that point**.

## 7. Verifying the LDAP Server's TLS Certificate

Two checks are commonly performed:

- **Chain trust:** the server certificate is signed by a CA or CA chain trusted by the application (or trusted under equivalent policy).
- **Hostname verification:** the hostname in the `ldap://ldap.example.org:389` URL must match an identity in the certificate (typically Subject Alternative Name).

The **truststore** holds CA certificates/trust anchors used to verify the server; a **keystore** may hold the **client's** certificate + private key if implementing mutual TLS/SASL EXTERNAL. Placing a server certificate in the truststore does not make the application a client with an EXTERNAL identity.

In Java, trust material can be supplied to JSSE via protected runtime settings such as `javax.net.ssl.trustStore` and `javax.net.ssl.trustStorePassword`, or by constructing an `SSLSocketFactory` from an application-managed `SSLContext` and passing it to the TLS strategy via `setSslSocketFactory(...)`. Never embed truststore/keystore passwords directly in source code or logs; avoid JVM-wide configuration when multiple services inside the same application require distinct trust material.

`AbstractTlsDirContextAuthenticationStrategy` also provides `setHostnameVerifier(...)`; leaving the default uses the implementation's default hostname verification mechanism. **Never configure a verifier that always returns `true`**, never use a trust manager that accepts all certificates, and never enable trust-all modes to "bypass certificate errors" in production.

Common errors:

| Symptom | What to Check | Resolution |
|---|---|---|
| `PKIX path building failed` | JVM does not trust the server's CA/chain | Install the proper trust anchor into the truststore and check the full chain |
| Hostname verification failure | URL uses an alias/IP differing from the certificate SAN | Use the matching hostname or reissue an appropriate certificate |
| Expired certificate | Outside the certificate's validity window | Renew/replace with a valid certificate |
| Protocol/cipher handshake error | Incompatible client/server TLS policies | Verify allowed TLS versions/ciphers and update to a valid configuration |
| TLS handshake succeeds, bind rejected | Wrong credentials, locked account, or directory policy | Check bind DN, authentication method, and ACLs separately |
| TLS succeeds, but search returns empty | Wrong DN, search base, filter, schema, or ACL | Inspect query scope; do not blame TLS |

## 8. SASL EXTERNAL via `ExternalTlsDirContextAuthenticationStrategy`

Not every environment wants applications using a DN + password. Some organizations configure the LDAP server to **authenticate clients via certificates**, map the certificate identity to an LDAP identity, and then use SASL EXTERNAL.

```text
StartTLS succeeds
      ↓
Server verifies client certificate during TLS handshake
      ↓
Client requests SASL EXTERNAL bind
      ↓
Server maps cert identity → LDAP authorization identity
      ↓
Directory enforces ACLs for LDAP operations
```

Spring LDAP provides `ExternalTlsDirContextAuthenticationStrategy` for this mechanism:

```java
import org.springframework.ldap.core.support.ExternalTlsDirContextAuthenticationStrategy;

ExternalTlsDirContextAuthenticationStrategy strategy =
        new ExternalTlsDirContextAuthenticationStrategy();

// Context source uses this strategy instead of DefaultTls...
// TLS client key material and server-side SASL EXTERNAL mapping must be configured.
```

Key differences:

| Question | SIMPLE over StartTLS | SASL EXTERNAL over StartTLS |
|---|---|---|
| Need an LDAP password to bind? | Yes, per account policy | Not under EXTERNAL; server authenticates from TLS identity |
| Need a client certificate? | Not necessarily | Typically required, and server must verify/map it |
| Must verify the server certificate? | **Yes** | **Yes** |
| Must the LDAP server support the mechanism? | SIMPLE bind over TLS | SASL EXTERNAL and certificate mapping rules |
| Automatically grants admin rights? | No | No; both remain subject to ACLs |

With EXTERNAL, changing the strategy class alone **is not enough**: you need TLS key material, client certificate presentation, server-side certificate auth acceptance, and proper identity mapping. If setup is incomplete, never fall back to unencrypted SIMPLE bind as a "backup".

## 9. Native Pooling, Context Lifecycle, and `shutdownTlsGracefully`

TLS negotiation incurs handshake overhead. Constantly creating new connections can add latency and CPU load, but pooling must be compatible with the TLS strategy.

**Spring LDAP recommends disabling native JNDI LDAP pooling when using StartTLS** (`source.setPooled(false)`). JNDI's built-in pooling may reuse connections in ways incompatible with the TLS/credential lifecycle, especially when the TLS session is not closed explicitly.

If pooling is needed, evaluate **Spring LDAP pooling** (such as `PoolingContextSource` and the corresponding pool library for your version). A pool should validate connections, handle dead connections, bound idle/active counts, and guarantee contexts have completed StartTLS/bind under the right identity before handing them to business logic.

**Be cautious with per-user `AuthenticationSource`:** a pool that by default reuses contexts sharing configuration is unsuitable when credentials vary per request, because it risks handing out a context authenticated as another user. Separate service-account flows from per-user authentication and consult the pooling documentation for your version.

`shutdownTlsGracefully`:

- `false` is the default for Spring LDAP TLS strategies: does not require explicitly closing TLS before the context closes.
- `true`: attempts to gracefully shut down TLS before closing the context.
- Compatibility varies by LDAP server/provider, so **only change this value after testing against the real directory** and monitoring errors on close/return to pool.

Do not infer that `shutdownTlsGracefully=false` weakens active TLS: it is a **TLS session teardown rule**, not a switch that disables certificate checks or allows cleartext passwords.

## 10. Verifying StartTLS Connectivity Outside Java

Before concluding an issue lies in Spring Data LDAP, verify the server, certificate, and bind permissions using an independent LDAP client in an **authorized test environment**.

OpenLDAP CLI example:

```bash
ldapwhoami -x \
  -H ldap://ldap.example.org:389 \
  -ZZ \
  -D 'cn=svc-reader,ou=service-accounts,dc=example,dc=org' \
  -W
```

With OpenLDAP tools:

- `-ZZ` **requires** StartTLS to succeed; unlike modes that merely attempt an upgrade and continue on failure.
- `-D` specifies the principal; `-W` prompts interactively for the password.
- The client must be configured to **trust the CA** via OpenLDAP settings rather than bypassing certificate verification to work around errors.
- If successful, the output confirms the bind identity; it **does not confirm** that the account has permission to read every directory entry.

Test a narrow query after binding over StartTLS:

```bash
ldapsearch -LLL -x -ZZ \
  -H ldap://ldap.example.org:389 \
  -D 'cn=svc-reader,ou=service-accounts,dc=example,dc=org' -W \
  -b 'uid=u1001,ou=people,dc=example,dc=org' \
  -s base '(objectClass=*)' cn sn
```

The expected result is the matching entry, if it exists and ACLs permit access. If `ldapwhoami` succeeds but `ldapsearch` returns empty, check base DN, `uid`, `objectClass`, ACLs, search scope, and the bind account before modifying the TLS strategy.

You can use `openssl s_client -starttls ldap -connect ldap.example.org:389` to inspect certificates/TLS if your OpenSSL version supports the protocol; this is only a transport diagnostic tool and **does not replace LDAP bind/search tests**.

## 11. Mapping Errors to the Right Stage Without Masking Security Failures

| Stage | Error Symptom | Common Cause | Resolution |
|---|---|---|---|
| TCP connect | Connection refused, timeout | Wrong host/port, firewall, server down | Check DNS, network, port, and timeouts |
| StartTLS extended operation | Server unsupported/rejected | StartTLS not enabled, server policy, or proxy interfering with operation | Verify server capability; never fall back to cleartext |
| TLS handshake | PKIX, SAN mismatch, version/cipher | Wrong CA/certificate/hostname | Fix trust material, hostname, or TLS policy |
| SIMPLE/SASL bind | Invalid credentials, unsupported mechanism | Wrong DN/password, cert mapping, account policy | Verify authentication strategy and configuration |
| LDAP search/lookup | No such object, empty result, ACL | Base DN, DN, filter, scope, ACL | Check directory model; do not lump under TLS errors |
| CRUD | Insufficient access, schema violation | Write ACL, objectClass/MUST attribute | Verify permissions and schema; do not bypass controls with admin |
| Close/pool reuse | Connection reset/closed context | Incompatible TLS/context/pool lifecycle | Check shutdown strategy, native pooling, and pool validation |

A dangerous anti-pattern is:

```text
try StartTLS
if error:
    continue with plain LDAP and SIMPLE bind
```

Proper design must **fail closed**: if a connection or authentication does not meet security conditions, stop; log with sensitive values masked; and return an appropriate infrastructure error. Never log passwords, private keys, secret store tokens, or full DNs/personal attributes unnecessarily.

### Metrics to Observe

Track these metrics separately:

- Count of new connections/contexts opened and **StartTLS negotiation successes/failures**.
- TLS handshake latency, SIMPLE/SASL bind latency, and LDAP search/modify latency.
- Count of contexts reused from the pool, pool validation failures, and wait timeouts.
- Rates of certificate/hostname errors, authentication errors, and ACL/schema errors—each category needs distinct error tags.

A call to `repository.findByUid(...)` **does not necessarily equal one StartTLS handshake** if the system reuses contexts; conversely, a single HTTP request may trigger multiple LDAP operations. Never rely solely on overall API latency to blame TLS handshakes without cross-checking layer-specific logs/metrics.

## 12. Testing Against a Directory: Not Just the Happy Path

For StartTLS, mocking `LdapTemplate` only tests Java logic; it **does not prove a TLS channel is actually negotiated**. You need integration tests against an LDAP server with TLS, compatible schema, and expected bind accounts/ACLs.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| StartTLS + SIMPLE success | Server has valid certificate, valid account | TLS succeeds before bind; lookup returns valid entry |
| Server lacks StartTLS support | Test endpoint rejects extended operation | No cleartext SIMPLE bind; request fails |
| Untrusted CA certificate | Matching CA absent from truststore | Handshake fails, no fallback |
| Wrong certificate hostname | URL host does not match SAN | Connection rejected |
| SIMPLE bind wrong password | Valid TLS, wrong password | Authentication error, not misdiagnosed as TLS failure |
| Wrong DN/base | TLS + bind succeed, wrong OU in search | Returns not found or appropriate search error |
| Insufficient account rights | TLS + bind succeed, restricted ACL | Denied or results filtered per server policy |
| EXTERNAL client certificate | Valid client cert, server maps properly | SASL EXTERNAL bind and ACLs work properly |
| EXTERNAL missing mapping | TLS may establish, server fails to map client | Bind rejected; does not fall back to unprotected SIMPLE |
| Native pool disabled | `setPooled(false)` with multiple lookups | Does not reuse unsafe JNDI connections |
| Context lifecycle | Close/reopen repeatedly, test graceful shutdown if needed | No connection leaks, no errors on reuse |
| Mid-session disconnect | Server closes connection after TLS | Error categorized, bounded retry renegotiates TLS on a new connection |

**Verifiable check:** use server access/audit logs or packet capture **in an authorized environment** to observe the StartTLS request before bind; after the TLS handshake, LDAP traffic is encrypted on the wire. Packet capture cannot decrypt LDAP payloads inside TLS just by reading packets; never disable TLS to capture sensitive payloads.

With Active Directory or specific LDAP products, confirm **signing/channel binding** policies, TLS trust, and directory-specific authentication requirements. Never assume every server supports the same TLS versions, SASL EXTERNAL mechanism, or session close behavior.

## 13. Common Mistakes

| Mistake | Why It Is Wrong | Correct Approach |
|---|---|---|
| Setting only `ldap://` and assuming StartTLS is active | URL alone does not send the StartTLS extended operation | Configure a TLS authentication strategy and verify |
| Using `ldaps://` with a StartTLS strategy | Two different protection mechanisms | Pick one mechanism matching both scheme and endpoint |
| SIMPLE bind before upgrading | Password is not protected by TLS | Bind only after a verified handshake |
| Using trust-all SSL for tests | Masks MITM/certificate errors, creates dangerous config | Provision valid test CA/certs into a test truststore |
| Assuming importing a CA enables SASL EXTERNAL | Trusting server cert differs from having a client cert and mapping | Configure key material and server-side mapping |
| Enabling native JNDI pooling | Incompatible with StartTLS/credential lifecycle | Disable native pooling; if needed, use tested Spring LDAP pooling |
| Setting `shutdownTlsGracefully=true` everywhere | Servers handle TLS teardown differently | Test against target server; default is false |
| Ignoring TLS errors and retrying plain LDAP | Permits security downgrade | Fail closed; never send passwords in cleartext |
| Concluding a search error is a TLS error | Search also depends on DN/filter/schema/ACL | Separate TCP, TLS, bind, and search layers |
| Assuming `spring.ldap.ssl.bundle` configures StartTLS | That applies to LDAPS in supporting Boot versions | Use `DirContextAuthenticationStrategy` for StartTLS |

## 14. Design Exercise

A Spring Boot application needs to read an LDAP directory at `ldap://ldap.internal.example:389` with suffix `dc=example,dc=org`. The server requires **StartTLS before accepting SIMPLE bind**; the service account `cn=svc-reader,ou=service-accounts,dc=example,dc=org` only has read access to `ou=people`. The application uses `LdapRepository` and `LdapTemplate` to look up `inetOrgPerson`.

Answer the following:

1. Which `DirContextAuthenticationStrategy` is suitable if you have a service account + password, but **no** client certificate?
2. Should you choose `ldap://` or `ldaps://`, and why?
3. At which step must certificate and hostname verification occur to avoid exposing the SIMPLE bind password?
4. How should native pooling be configured? If connection reuse is needed, what solution should be evaluated?
5. When RootDSE/search succeeds at the connection level, but `ldapTemplate.search(...)` finds no user, what non-TLS issues should you check?
6. If a standby server rejects StartTLS, is the application allowed to automatically retry with unencrypted SIMPLE bind?
7. What additional client/server configurations are needed to switch to SASL EXTERNAL?

**Answer guidance:** use `DefaultTlsDirContextAuthenticationStrategy`, `ldap://`, and handshake + server cert verification **before** SIMPLE bind; disable native JNDI pooling. If pooling is required, Spring LDAP's pooling options must be tested with appropriate connection identity handling. Searches also depend on base DN, schema, `objectClass`, filters, and ACLs; never fall back to cleartext. SASL EXTERNAL requires a client certificate/private key, server trust/mapping, and matching policy.

## 15. Summary

- **StartTLS** upgrades an `ldap://` connection to a TLS channel; **LDAPS** establishes TLS from connect time. They are not the same mechanism differing only by port.
- `DefaultTlsDirContextAuthenticationStrategy` negotiates TLS and then performs **SIMPLE bind** over the protected connection; `ExternalTlsDirContextAuthenticationStrategy` uses **SASL EXTERNAL** with a client certificate identity when supported by the directory.
- Configure `LdapContextSource.setAuthenticationStrategy(...)` or a `DirContextAuthenticationStrategy` bean supported by Boot auto-configuration. `LdapRepository` and `LdapTemplate` use this context for DN, `objectClass`, LDAP filter, and CRUD operations.
- Always **verify the certificate chain and hostname**, protect secrets, apply least-privilege ACLs, and **never downgrade** to unencrypted SIMPLE bind when the handshake fails.
- **Disable native LDAP pooling** with StartTLS; configure `shutdownTlsGracefully` and Spring LDAP pooling according to server behavior, and test the lifecycle.
- Test directly against a directory covering both happy and failure paths: TCP, StartTLS, TLS certificates, LDAP bind, schema/ACLs, and context pooling.

### Official References

- [Spring LDAP — Configuration: Custom DirContext Authentication Processing / TLS](https://docs.spring.io/spring-ldap/reference/configuration.html).
- [Spring LDAP API — DefaultTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/DefaultTlsDirContextAuthenticationStrategy.html).
- [Spring LDAP API — AbstractTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractTlsDirContextAuthenticationStrategy.html).
- [Spring Boot — Working with NoSQL Technologies: LDAP/SSL](https://docs.spring.io/spring-boot/reference/data/nosql.html).

**Remember:** A successful StartTLS negotiation only **secures the transport channel**; it does not replace checking DNs, `objectClass`, schema, LDAP permissions, or filter safety. In Spring Data LDAP, configure the right authentication strategy at the `ContextSource` layer, verify the server before bind, fail closed on TLS errors, and test against a real directory before handling identity data.
