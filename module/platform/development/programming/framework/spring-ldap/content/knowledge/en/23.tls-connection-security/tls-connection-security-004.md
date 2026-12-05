# Configuring TLS in ContextSource

## 1. Why Must TLS Be Configured at ContextSource?

Java applications using **Spring LDAP** typically do not open individual LDAP sockets themselves. Instead, components such as `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM) rely on a `ContextSource` to obtain a connection context to the directory service. `LdapContextSource` is the standard implementation based on the Java Naming and Directory Interface (JNDI).

LDAP operations that can transmit sensitive data include:

- **Bind** with DN and password, especially simple bind.
- **Search** with base DN, filter, attribute list, and results such as `mail`, `memberOf`.
- **Add/Modify/Delete** with entry data and user or group attributes.
- **User authentication** via bind or post-login retrieval operations.

If the connection source uses `ldap://` without a StartTLS upgrade, LDAP data can be read or tampered with on the wire. Therefore, in the **TLS and Connection Security** chapter, the configuration goal is to **ensure every context used for sensitive data has a valid TLS channel before sending any LDAP bind or query**.

After this lesson, learners will be able to configure `LdapContextSource` for LDAPS or StartTLS, manage truststores, verify hostnames, understand pooling implications, and implement tests for TLS failures.

## 2. Where Does ContextSource Sit in the Spring LDAP Flow?

`ContextSource` is the bridge between application business logic and the LDAP context creation mechanism. It accepts endpoint configuration, base DN, credentials, and connection options, then supplies contexts to components performing LDAP calls.

~~~mermaid
flowchart TD
    App["Java Business Logic"] --> API["LdapTemplate / LdapClient / ODM"]
    API --> CS["LdapContextSource"]
    CS --> JNDI["Java JNDI / TLS (JSSE)"]
    JNDI --> Server["LDAP Server"]
    Config["URL, base DN, bind DN, credentials"] --> CS
    TLS["LDAPS or StartTLS strategy"] --> CS
    Trust["Truststore + certificate/hostname verification"] --> JNDI
~~~

`ContextSource` is not a custom encryption mechanism inside Spring LDAP: the actual TLS connection is negotiated by JNDI/JSSE and the LDAP server. Thus, **successfully instantiating `LdapTemplate` or running a query does not prove TLS is secure**. You must verify the endpoint, TLS configuration, certificates, and bind ordering.

### Related Settings

| Setting or Component | Purpose | Security Notes |
| --- | --- | --- |
| `LdapContextSource#setUrl` / `setUrls` | Specifies the LDAP server or list of servers | Do not mix secure TLS endpoints with cleartext LDAP endpoints in a fallback list. |
| `setBase` | Base DN used for relative operations | Does not affect encryption; DNs can still leak on a cleartext channel. |
| `setUserDn` / `setPassword` | Configures the bind account for the context | Do not store passwords directly in source code; bind only after TLS. |
| `setAuthenticationStrategy` | Selects the authentication strategy, which may include StartTLS | With `ldap://`, must actually trigger StartTLS when policy requires TLS. |
| `setPooled` | Controls JNDI pooling at the context source | With StartTLS, avoid JNDI pooling unless the TLS lifecycle is verified. |
| Java truststore / JSSE | Defines trusted CAs when checking the server certificate | Do not disable certificate or hostname verification. |
| `LdapTemplate`, `LdapClient`, ODM | Executes LDAP operations via the context | Protection depends on the `ContextSource` being used. |

## 3. Two Ways to Establish TLS in ContextSource

At the connection level, **LDAPS** and **StartTLS** have different starting points:

| Connection Mode | Typical URL | When Does the TLS Handshake Occur? | Configuration in Spring LDAP |
| --- | --- | --- | --- |
| LDAPS | `ldaps://directory.example.org:636` | Immediately after opening TCP, before any LDAP messages | `ldaps://` URL along with truststore and server identity checks |
| StartTLS | `ldap://directory.example.org:389` | After the StartTLS upgrade request, before bind and sensitive queries | `ldap://` URL **and** a StartTLS strategy, such as `DefaultTlsDirContextAuthenticationStrategy` |

Ports 636 and 389 are conventions, not proof of encryption. A server can use different ports. In practice, you must verify the TLS handshake, server certificate, hostname, and failure behavior.

If both mechanisms negotiate the same TLS policy and both properly verify the server, LDAP messages sent **inside the TLS channel** can achieve equivalent protection. The primary differences lie in session initialization and the configuration risk of skipping the upgrade step.

## 4. Configuring LDAPS with Spring Boot

For a Spring Boot application using Spring LDAP auto-configuration, the simplest initial setup is specifying an `ldaps://` endpoint.

~~~yaml
# application.yml — domain and DN are illustrative only
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Meaning:

1. `spring.ldap.urls` specifies a **TLS-from-the-start** connection.
2. `spring.ldap.base` defines the root DN for relative queries.
3. `spring.ldap.username` and `spring.ldap.password` are used when the context performs a bind.
4. `${LDAP_BIND_PASSWORD}` pulls the password from the deployment environment, avoiding hardcoded secrets in YAML.

When auto-configuration runs, Spring Boot creates LDAP beans matching these properties. `LdapTemplate` or `LdapClient` using the provided context source connects over LDAPS. The `urls` property alone does not guarantee server trust: **the JVM must still verify the certificate and hostname**.

### 4.1. When Defining LdapContextSource Manually

In a plain Spring Framework application or when explicit control over the connection source bean is needed, you can define it directly:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapsDirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

The properties for the example above:

~~~yaml
# application.yml — separate namespace for manual bean configuration
directory:
  ldap:
    url: ldaps://directory.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=app-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

These two examples **are alternatives**, not required to run together. If you manually declare an `LdapContextSource` bean in a Spring Boot application that has auto-configuration active, verify which bean is actually injected into each LDAP component. If multiple beans exist, use explicit naming and injection to avoid accidentally picking a different connection.

In the Java example, Spring manages the initialization lifecycle of `LdapContextSource`. If you instantiate it directly outside a Spring container for testing, invoke its initialization lifecycle per the API before using it; do not copy bean configuration code and treat it as an already-initialized context.

### 4.2. Configuring Multiple LDAPS Endpoints

When multiple directory servers exist for redundancy, you can configure a list of URLs:

~~~java
LdapContextSource source = new LdapContextSource();
source.setUrls(new String[] {
    "ldaps://directory-a.example.org:636",
    "ldaps://directory-b.example.org:636"
});
source.setBase("dc=example,dc=org");
source.setUserDn("cn=app-reader,ou=services,dc=example,dc=org");
source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
~~~

Each server must present a certificate whose hostname matches **its corresponding endpoint name** and a CA chain trusted by the application. Never add `ldap://...:389` to the list as an unprotected fallback. Safe failover also depends on client reconnection behavior, TLS policy, timeouts, and the LDAP provider’s behavior.

## 5. Configuring StartTLS in LdapContextSource

StartTLS is appropriate when the server provides an `ldap://` connection and supports upgrading to TLS via the LDAP Extended Operation. **Setting `ldap://` alone does not enable StartTLS**.

With Spring LDAP, `DefaultTlsDirContextAuthenticationStrategy` supports executing StartTLS as part of the authentication flow. This is suitable for simple bind with DN/password after the connection is upgraded.

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class StartTlsDirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);    // ldap://directory.example.org:389
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);

        // Every LDAP connection must upgrade to TLS before binding.
        source.setAuthenticationStrategy(
            new DefaultTlsDirContextAuthenticationStrategy()
        );

        // Avoid reusing JNDI connections without verifying the StartTLS lifecycle.
        source.setPooled(false);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

~~~yaml
# application.yml — used with the Java configuration above
directory:
  ldap:
    url: ldap://directory.example.org:389
    base: dc=example,dc=org
    bind-dn: cn=app-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

This is an example of **configuring StartTLS on ContextSource**, not a new TLS mechanism provided by `LdapTemplate`. When properly configured, the context source and authentication strategy must perform the TLS upgrade before binding.

### 5.1. Connection Order Determines Security

~~~mermaid
sequenceDiagram
    participant T as LdapTemplate
    participant C as LdapContextSource
    participant D as LDAP server
    T->>C: Request context for search
    C->>D: Open ldap:// connection
    C->>D: StartTLS ExtendedRequest
    D-->>C: Accept StartTLS
    C->>D: TLS handshake
    D-->>C: Server certificate
    C->>C: Verify chain, hostname, and TLS
    alt Valid TLS
        C->>D: BindRequest inside TLS
        D-->>C: BindResponse
        C-->>T: Authenticated context
        T->>D: SearchRequest inside TLS
        D-->>T: SearchResultEntry inside TLS
    else TLS fails
        C-->>T: Connection error, no context
    end
~~~

A server response accepting StartTLS only authorizes **starting** the TLS handshake; it does not prove TLS is active. Both the handshake and server verification must succeed before sending bind credentials.

Do not arbitrarily swap the StartTLS strategy to `ExternalTlsDirContextAuthenticationStrategy`. That strategy relates to **SASL EXTERNAL** authentication in deployments that support it, which differs from DN/password simple bind. Choose the exact strategy required by the server’s authentication method.

### 5.2. Spring Boot Does Not Enable StartTLS Just Because an ldap:// URL Is Present

A configuration containing only:

~~~yaml
spring:
  ldap:
    urls: ldap://directory.example.org:389
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

**is not enough to guarantee StartTLS.** Ensure the application configuration actually binds a StartTLS strategy to the `LdapContextSource` used by LDAP operations. When both auto-configuration and manual beans exist, inspect the injected bean and test the connection from the real application.

## 6. Truststore and Server Identity Verification

TLS only protects against connecting to the wrong server when the client verifies the certificate. Distinguish two checks:

1. **Certificate chain validation:** the server certificate must build a trust path to an allowed CA/trust anchor, have valid signatures and validity dates, and satisfy PKI constraints.
2. **Hostname verification:** the hostname in the URL the client connects to must match the identity declared in the server certificate’s `Subject Alternative Name (SAN)`.

For example, `ldaps://directory.example.org:636` typically requires a certificate with `DNS:directory.example.org` in its SAN. A valid certificate for `other.example.org` must not be accepted simply because it was signed by the same CA. If the client uses an IP address, the certificate needs a matching IP SAN.

### 6.1. Truststore for the JVM

If an internal CA is not in the JDK’s trusted CA bundle, you can create a PKCS#12 truststore from the CA certificate provided and verified by the organization:

~~~bash
# Import the verified CA; keytool prompts for a password when needed.
keytool -importcert \
  -alias organization-directory-ca \
  -file organization-directory-ca.pem \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12

# Verify alias, fingerprint, validity, and CA details.
keytool -list -v \
  -alias organization-directory-ca \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
~~~

Then configure the JVM to use the appropriate truststore:

~~~text
-Djavax.net.ssl.trustStore=/etc/app/security/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

If a truststore password is required, distribute it via the environment’s secret management mechanism and avoid printing it on command lines or in logs. `javax.net.ssl.*` properties are JVM-process-wide when using default JSSE configuration; they **can affect** other TLS connections such as HTTPS. If the application uses a custom `SSLContext` or socket factory, verify where trust settings are actually applied.

At the same time, the LDAP server should send all required intermediate certificates so the client can build the chain to a trust anchor. Importing a CA into the truststore **does not replace** hostname verification.

### 6.2. Hostname Checking in LDAPS and StartTLS

Endpoint identification behavior in Java/JNDI can vary by JDK version, connection path, socket factory, or custom TLS strategy. Therefore, for both LDAPS and StartTLS, verify using **the application’s actual connections**:

- Valid certificate and SAN matches hostname → binding may proceed if all other TLS checks pass.
- Untrusted CA → connection is rejected.
- Trusted CA but SAN mismatches hostname → connection must still be rejected.
- Expired certificate → binding must not proceed.

Never use an accept-all trust manager, skip hostname verification, or downgrade to non-TLS LDAP when verification fails.

## 7. Pooling, Binding, and Context Lifecycle

Spring LDAP can create many contexts throughout an application’s lifetime. Optimizing connections with pooling reduces connection setup cost but also changes how TLS sessions and authentication are managed.

| Case | Points to Watch |
| --- | --- |
| LDAPS, new context | Each new connection must complete TLS and server verification before LDAP bind. |
| LDAPS, reused context | The pool must manage liveness, security properties, and appropriate session expiration. |
| StartTLS, new context | Mandatory TLS upgrade before bind; do not reuse failed cleartext connections. |
| StartTLS with JNDI pooling | Do not assume JNDI pooling is compatible with the StartTLS lifecycle; test thoroughly or disable it. |
| Pooling at the Spring LDAP layer | Verify the factory, authentication, context close/return, and eviction policy for TLS-errored connections. |
| End-user binds | All user login credentials must also travel over TLS; guard against reusing a context under the wrong identity. |

In the StartTLS example, `source.setPooled(false)` keeps JNDI pooling disabled for the created source. However, that **does not automatically disable** a separate pooling wrapper the application might declare. If using Spring LDAP’s own pooling mechanism, verify that it creates, authenticates, reuses, and closes TLS contexts safely.

Beyond pooling, inspect special paths: multiple `ContextSource` beans, backup servers, LDAP referrals leading to other endpoints, proxies, load balancers, and direct JNDI calls. **One TLS-enabled connection source bean does not prove every LDAP connection in the application is secure.**

## 8. Reliability and TLS Error Handling

Systems can encounter failures during the TLS handshake, certificate chain construction, hostname matching, or when a StartTLS server rejects the upgrade. The application rule is **fail closed**: never continue sensitive operations on a connection not protected by TLS.

| Error or Situation | Possible Cause | Safe Handling |
| --- | --- | --- |
| `PKIX path building failed` | Untrusted CA, missing intermediate, or misconfigured truststore | Verify the chain and active truststore; stop binding until fixed. |
| Hostname/SAN mismatch | URL does not match certificate SAN | Fix the endpoint or issue the proper certificate; never disable hostname verification. |
| Certificate expired | Server certificate expired or clock skew | Renew/update the certificate and retry. |
| StartTLS operation unavailable | Server does not support or rejects StartTLS | Report error; never attempt simple bind over cleartext. |
| TLS handshake timeout | Network issue or unresponsive endpoint | Configure timeouts and bounded retries, retrying only valid TLS endpoints. |
| Bind returns invalid credentials **after TLS succeeds** | Wrong account, password, or LDAP auth policy | Investigate bind separately; never treat a password error as a reason to disable TLS. |
| Backup server allows only cleartext LDAP | Backup config fails policy | Remove the insecure endpoint from the list; fix infrastructure. |

### 8.1. Separating Connection Errors from Authentication Errors

TLS errors typically occur **before** LDAP bind. An `invalidCredentials` error after TLS is active is an LDAP authentication error. Without distinguishing them, operators might try to “fix” the issue by disabling certificate verification, making matters worse.

Spring LDAP can translate JNDI errors into Spring LDAP exceptions. When logging, record error type, logical endpoint, and appropriate diagnostic details; **never log passwords, private keys, sensitive entry contents, or full credentials**.

### 8.2. Timeouts and Retries

JNDI LDAP supports environment properties, for example:

~~~java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://directory.example.org:636");
source.setBase("dc=example,dc=org");
source.setBaseEnvironmentProperties(Map.of(
    "com.sun.jndi.ldap.connect.timeout", "5000",
    "com.sun.jndi.ldap.read.timeout", "10000"
));
~~~

The values are expressed in **milliseconds** and are illustrative only; exact behavior depends on the JNDI provider and environment. The snippet is abbreviated to highlight timeout properties and omits bind credentials and bean lifecycle. Timeouts do not replace TLS verification, but they prevent the application from hanging indefinitely during connection issues.

If retrying on errors, use only endpoints that satisfy security requirements. **Never swap `ldaps://` for `ldap://`**, and never drop the StartTLS strategy after an initial failure.

## 9. Testing ContextSource Configuration

### 9.1. Independent Endpoint Testing

In an authorized lab environment, you can test LDAPS or StartTLS with OpenSSL:

~~~bash
# LDAPS: TLS from the start of the connection.
openssl s_client \
  -connect directory.example.org:636 \
  -servername directory.example.org \
  -verify_hostname directory.example.org \
  -verify_return_error

# StartTLS: request LDAP connection upgrade before TLS.
openssl s_client \
  -starttls ldap \
  -connect directory.example.org:389 \
  -verify_hostname directory.example.org \
  -verify_return_error
~~~

Check the chain verification, hostname, certificate validity, and TLS version. OpenSSL has its own truststore/policies; a successful result is **not sufficient** to conclude the application’s JVM will succeed too.

### 9.2. Testing LDAP with Dummy Credentials

With `ldapsearch` in a test environment:

~~~bash
# LDAPS connection, interactive password prompt.
ldapsearch -H ldaps://directory.example.org:636 \
  -x -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" "(uid=test.user)" cn

# Mandatory StartTLS (-ZZ) before simple bind.
ldapsearch -H ldap://directory.example.org:389 \
  -ZZ -x -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" "(uid=test.user)" cn
~~~

In `ldapsearch`, `-ZZ` requires StartTLS to succeed, and `-W` prompts interactively for the password. Configure the appropriate CA for the tool; never pass real passwords on the command line or disable certificate checks just to get a result.

### 9.3. Testing with LdapTemplate Itself

A simple read query helps confirm `LdapTemplate` uses the right context:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class DirectoryProbe {
    private final LdapTemplate ldapTemplate;

    public DirectoryProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
~~~

A successful query verifies **functionality**, not security. Add intentional failure cases in the lab:

| Test | Required Result |
| --- | --- |
| LDAPS using a valid certificate with matching hostname | Connection and bind succeed; queries work. |
| CA missing from truststore | Connection fails before bind. |
| Certificate SAN does not match URL | Connection is rejected; no simple bind sent. |
| Server certificate expired | Connection is rejected. |
| StartTLS unsupported by server | No bind or sensitive queries over cleartext connection. |
| StartTLS accepted but TLS handshake fails | Session terminates before bind. |
| Two `ContextSource` beans with different configurations | Inspect every injected bean; disallow any unprotected source for sensitive data. |
| Primary server fails, trying backup endpoint | Only endpoints with valid TLS are used. |
| Pool reuses context after error or expiration | Context must be safely destroyed/recreated; never send data over an invalid TLS session. |

In the lab, you can observe traffic to verify TLS begins **before** bind, using only dummy accounts and non-sensitive data. For StartTLS, expect to see the StartTLS extended operation before TLS records; bind and search messages after the upgrade must be protected inside TLS.

## 10. Hands-on Scenario: Configuring ContextSource for Two Environments

**Scenario:** A Spring LDAP HR service needs to read `mail` and `memberOf`:

- **Staging:** server provides `ldaps://staging-directory.example.org:636` with a certificate signed by an internal CA.
- **Production:** the LDAP system only provides `ldap://prod-directory.example.org:389` but supports StartTLS.
- The application currently has `LdapTemplate`, a read-only service account, and a retry mechanism on connection failures.

The development team proposes using the same `ldap://` across both environments to reduce configuration and enabling an unencrypted fallback if StartTLS fails.

**Tasks:**

1. Choose how to configure `ContextSource` for each environment and explain why.
2. Describe the connection setup sequence required before `LdapTemplate` sends a search.
3. List at least three tests proving the TLS policy actually works.
4. When StartTLS fails in production, how should the application handle it?
5. If `LdapClient` or ODM is added, what must be done so the new operations are safe?

**Suggested Solution:**

1. Staging uses an `ldaps://` URL with a truststore trusting the internal CA and SAN/hostname verification. Production uses `ldap://` **together with** `DefaultTlsDirContextAuthenticationStrategy`; verify the server’s StartTLS capability.
2. LDAPS must complete the TLS handshake and verification before LDAP bind. StartTLS must send the upgrade request, complete the handshake, verify TLS, and only then bind. Once an appropriate context is established, `LdapTemplate` runs the search over the secure channel.
3. Test valid connections; test an untrusted CA; test a mismatched SAN; test the server rejecting StartTLS and confirm no bind occurs over cleartext; test backup endpoints and pooling.
4. Log the error, perform no sensitive LDAP operations, and never fall back to a cleartext connection. Retry only once a secure endpoint and proper operational conditions are available.
5. Ensure `LdapClient` or ODM uses the same verified `ContextSource`, or a separate context source configured and TLS-tested to the same standard. Also review end-user binds, referrals, and secondary connections.

## 11. Key Takeaways

- **`ContextSource` governs how LDAP connections are created** for `LdapTemplate`, `LdapClient`, and ODM; query APIs do not enable TLS on their own.
- With **LDAPS**, configure `ldaps://` and verify the endpoint’s CA, certificate chain, and SAN/hostname.
- With **StartTLS**, `ldap://` alone is insufficient; an upgrade mechanism such as `DefaultTlsDirContextAuthenticationStrategy` is required, and TLS must finish **before simple bind**.
- **Truststores, hostname verification, pooling lifecycles, and backup endpoint lists** are all part of connection security.
- When TLS fails, **fail closed**: stop the operation, fix the root cause, and retry over a protected connection. Test both working cases and failure branches inside the Java application itself.
