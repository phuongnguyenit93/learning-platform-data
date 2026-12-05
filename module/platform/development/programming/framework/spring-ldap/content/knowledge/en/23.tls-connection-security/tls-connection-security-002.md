# LDAPS and StartTLS

## 1. Context and Learning Objectives

**Spring LDAP** enables Java applications to access directory services: authenticating accounts, looking up DNs and entries, filtering results, reading attributes, checking groups, or updating data. APIs such as `LdapTemplate`, `LdapClient`, and ODM use connections provided by a `ContextSource`. Because LDAP messages can contain passwords during **simple bind**, DNs, filters, attributes, and search results, transport security must be established before sending sensitive data.

In the **TLS and Connection Security** chapter, two key connection mechanisms are:

- **LDAPS:** uses TLS from the very start of the TCP connection, before exchanging any LDAP messages.
- **StartTLS:** starts on a plain LDAP connection, requests an upgrade to TLS, authenticates the server, and only continues sensitive LDAP exchanges after TLS succeeds.

After this lesson, learners will be able to distinguish the two mechanisms, choose the appropriate connection approach, configure `LdapContextSource`, verify certificates, and implement a policy of **not continuing on a cleartext connection if TLS fails**.

## 2. Comparing LDAPS and StartTLS

LDAP is a protocol for operating on directory services; TLS is a mechanism for protecting the transport channel. TLS helps protect data confidentiality and integrity while authenticating server identity via certificates when configured properly. **TLS does not perform LDAP authorization by itself**: the server still decides which accounts can read, modify, or delete entries.

| Criterion | LDAPS (LDAP over TLS) | LDAP + StartTLS |
| --- | --- | --- |
| Typical URI | `ldaps://directory.example.org:636` | `ldap://directory.example.org:389` |
| Conventional port | 636 | 389 |
| When TLS is established | Immediately after TCP connection | After the StartTLS extended request and acceptance response |
| When simple bind may be sent | After TLS handshake succeeds | After **StartTLS request, TLS handshake, and certificate verification** succeed |
| Server-side requirement | TLS endpoint from the start | Supports the LDAP StartTLS operation |
| Main Spring LDAP configuration | `ldaps://` URL and appropriate truststore | `ldap://` URL with a mandatory StartTLS strategy |
| Common implementation pitfalls | Disabling certificate verification; falling back to cleartext LDAP | Declaring only an `ldap://` URL; still binding when upgrade fails |

When negotiating the same TLS version, cipher suites, and certificate validation policy, LDAPS and StartTLS can protect **LDAP messages inside the TLS channel** at an equivalent level. The major differences lie in the **channel establishment order** and error handling.

You cannot conclude a connection is encrypted based solely on port 636 or 389. Ports are conventions that can vary by configuration; what matters is that the TLS handshake truly succeeds and server verification is performed properly.

## 3. LDAPS: Establishing TLS Before LDAP

With LDAPS, the initial TCP connection is immediately used for the TLS handshake. The client verifies the certificate and hostname, and only then sends `BindRequest` or `SearchRequest`.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Dir as LDAP server
    App->>Dir: TCP to LDAPS port
    App->>Dir: TLS ClientHello
    Dir-->>App: TLS ServerHello and certificate
    App->>App: Verify CA, SAN/hostname, TLS
    App->>Dir: Complete TLS handshake
    Note over App,Dir: TLS channel is ready
    App->>Dir: BindRequest inside TLS
    Dir-->>App: BindResponse inside TLS
    App->>Dir: SearchRequest inside TLS
    Dir-->>App: SearchResultEntry inside TLS
~~~

If the server presents an expired, untrusted, or hostname-mismatched certificate, the application must report an error and terminate the connection. Retrying with unencrypted `ldap://` after a TLS failure defeats the original security policy.

### 3.1. Configuring LDAPS for Spring Boot

If the application uses Spring Boot auto-configuration for Spring LDAP, you can declare:

~~~yaml
# application.yml, domain and DN values are illustrative only
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

- `spring.ldap.urls` selects the LDAPS endpoint.
- `base` is the root DN for relative lookups.
- `username` and `password` are the service account credentials.
- Environment variables avoid hardcoding passwords in source code, but do not replace TLS.

When Spring Boot creates an `LdapContextSource` from this configuration, operations via `LdapTemplate`, `LdapClient`, or ODM using that context source will go through the LDAPS endpoint. If the system has multiple `ContextSource` beans or clients connecting directly through JNDI, each connection path must be inspected individually.

### 3.2. Certificates and Java Truststore

TLS achieves server authentication only when the application verifies the certificate chain, validity, and hostname. The server certificate must include a SAN containing the DNS/IP matching the address the client connects to. For an internal CA, the JVM must trust that CA; a PKCS#12 truststore can be configured:

~~~text
-Djavax.net.ssl.trustStore=/etc/app/security/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

The illustrative path should be adjusted for the deployment environment. Any secret required to open the truststore (if applicable) must be managed with an appropriate secret mechanism. Do not include passwords in operational docs or logs. In addition to the truststore, check the hostname verification behavior of the JDK/JNDI version in use; do not disable endpoint identification or use a trust manager that accepts all certificates to bypass configuration errors.

## 4. StartTLS: Upgrading an LDAP Connection

**StartTLS** is an LDAP Extended Operation with OID `1.3.6.1.4.1.1466.20037`. The client initiates a plain LDAP connection, requests an upgrade, receives the server’s response, and then performs the TLS handshake. This is typically done on port 389.

Required sequence when using StartTLS for sensitive data:

1. Open TCP to `ldap://directory.example.org:389`.
2. Send `StartTLS ExtendedRequest` **before** simple bind and sensitive queries.
3. Wait for the server to accept the upgrade request.
4. Perform the TLS handshake and verify CA, hostname, certificate validity, and TLS policy.
5. Only after TLS succeeds, send bind, search, and entry update operations.
6. If StartTLS is rejected or the handshake fails, close the connection and report an error; never continue with simple bind over a cleartext session.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Dir as LDAP server
    App->>Dir: TCP to LDAP port
    App->>Dir: StartTLS ExtendedRequest
    Dir-->>App: ExtendedResponse: success
    App->>Dir: TLS handshake
    Dir-->>App: Server certificate
    App->>App: Verify CA and hostname
    Note over App,Dir: TLS verified successfully
    App->>Dir: BindRequest inside TLS
    Dir-->>App: BindResponse inside TLS
    App->>Dir: SearchRequest inside TLS
    Dir-->>App: SearchResultEntry inside TLS
~~~

**A successful StartTLS response does not prove TLS is active.** It only permits starting the handshake; only when the handshake completes and server verification passes can the client use the protected channel.

### 4.1. “Server Supports StartTLS” Does Not Mean “Client Is Using TLS”

Suppose a server on port 389 advertises StartTLS support. If the application only sets the URL `ldap://directory.example.org:389` without invoking the upgrade mechanism, the session may remain unencrypted LDAP. If the application attempts the upgrade but handles errors by skipping TLS and continuing to bind, passwords can still be exposed.

Therefore, **mandatory StartTLS** must be required on the client, and a server policy rejecting unprotected simple binds should be added. The connection path must **fail closed**: reject rather than downgrade security when encountering errors.

## 5. StartTLS Example with Spring LDAP

Spring LDAP provides `DefaultTlsDirContextAuthenticationStrategy`, used with `LdapContextSource` to perform the StartTLS upgrade before authenticating with configured bind credentials.

Application configuration example:

~~~yaml
# application.yml
directory:
  ldap:
    url: ldap://directory.example.org:389
    base: dc=example,dc=org
    bind-dn: cn=app-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapStartTlsConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url); // ldap://...:389
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);

        // Negotiate StartTLS before authenticating.
        source.setAuthenticationStrategy(
            new DefaultTlsDirContextAuthenticationStrategy()
        );
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

The property names `directory.ldap.*` are defined separately to explicitly configure `LdapContextSource` in the Java example; do not confuse them with Spring Boot auto-configuration’s `spring.ldap.*` namespace. Spring invokes the necessary initialization lifecycle when managing `LdapContextSource` as a bean.

In case the server uses **SASL EXTERNAL** authentication based on the identity from the TLS connection, Spring LDAP also offers `ExternalTlsDirContextAuthenticationStrategy`. This is a different authentication mechanism from DN/password simple bind; choose according to server policy rather than substituting the two strategies arbitrarily.

Operational notes:

- `ldap://` in the example is intentional **only when** the StartTLS strategy is applied. Removing `setAuthenticationStrategy(...)` while keeping the URL can leave the channel unencrypted.
- If the application has additional `ContextSource` beans, uses JNDI directly, or performs binds with end-user credentials, verify that TLS is also enabled on those paths.
- With StartTLS, the context lifecycle includes opening the connection, upgrading to TLS, binding, querying, and closing the connection. Do not enable pooling or context reuse without verifying how the pool manages stateful TLS connections, especially with JNDI pooling.
- Do not allow the library to silently downgrade to cleartext LDAP when StartTLS fails; report the error and retry securely once infrastructure is fixed.
- TLS provides a secure channel; read/write permissions of the service account still need to be restricted under the principle of least privilege.

### 5.1. Spring LDAP Queries Flow Through the Configured Context

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class DirectoryLookup {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNames(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("displayName").get()
        );
    }
}
~~~

`LdapTemplate` simply sends searches through the context; the query code **does not enable TLS by itself**. Protection comes from the `ContextSource` configured above. Likewise, operations using `LdapClient` or ODM must use a secure context source.

## 6. Should You Choose LDAPS or StartTLS?

| Scenario | Reasonable Choice | Points to Verify |
| --- | --- | --- |
| Server has a stable LDAPS endpoint, client wants TLS from the start | LDAPS | CA, SAN/hostname, TLS protocol, truststore |
| Infrastructure standardizes on the LDAP port and supports StartTLS | Mandatory StartTLS | Upgrade strategy before bind; fail closed |
| Client uses multiple connection pools or context providers | Evaluate LDAPS first and test per system | TLS lifecycle on reused connections |
| Traffic must pass through a proxy/load balancer | Either, depending on architecture | Where TLS terminates; whether all sensitive hops are protected |
| Client certificate authentication instead of password | TLS with client certificate and appropriate auth mechanism | mTLS configuration, SASL EXTERNAL policy, directory permissions |

For example: a Spring Boot service only needs to look up the `memberOf` attribute and the environment already provides `ldaps://directory.example.org:636` with a valid certificate. LDAPS is typically the option with fewer setup steps. If the server only exposes LDAP/389 and supports StartTLS, StartTLS can be used provided the upgrade is mandatory, certificates are verified, and the connection aborts immediately if TLS fails.

### Operational Risks to Account For

**Multiple endpoints:** A backup endpoint that does not support TLS creates a vulnerability if the client automatically falls back to a cleartext connection.

**Proxy or load balancer:** If TLS terminates at the proxy layer, the segment from the proxy to the directory must be evaluated separately. An encrypted connection from the application to the proxy does not guarantee all subsequent hops are protected.

**Referrals:** LDAP may return the address of another directory server. Connections following a referral must adhere to their own TLS policy; do not assume it is inherited from the initial connection.

**Certificate rotation:** Changing hostnames, renewing certificates, or rotating CAs can cause Java clients to reject the handshake. Appropriate certificate and truststore deployment procedures are required.

**TLS versions and algorithms:** Policy must align with organizational security requirements, typically preferring modern TLS versions supported by both client and server. Never disable hostname or CA verification to avoid fixing root causes.

## 7. Testing LDAPS and StartTLS in a Lab

With `openssl s_client`, you can inspect the handshake and certificate. Replace the hostname with the actual endpoint of an authorized test environment:

~~~bash
# LDAPS: TLS from the beginning.
openssl s_client \
  -connect directory.example.org:636 \
  -servername directory.example.org \
  -verify_hostname directory.example.org \
  -verify_return_error

# StartTLS: request upgrade from LDAP/389.
openssl s_client \
  -starttls ldap \
  -connect directory.example.org:389 \
  -verify_hostname directory.example.org \
  -verify_return_error
~~~

Inspect the certificate, CA chain, hostname, and negotiated TLS version. OpenSSL may use a different CA store than the JVM; a successful OpenSSL result **does not prove** the Java application has the right truststore, endpoint verification, or StartTLS strategy.

To test LDAP operations as well, use OpenLDAP’s `ldapsearch` with interactive password input:

~~~bash
# Simple bind over LDAPS channel.
ldapsearch -H ldaps://directory.example.org:636 \
  -x -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" "(uid=test.user)" cn

# -ZZ: require mandatory StartTLS before simple bind.
ldapsearch -H ldap://directory.example.org:389 \
  -ZZ -x -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" "(uid=test.user)" cn
~~~

`-W` avoids passing the password in command-line arguments; `-ZZ` in `ldapsearch` requires StartTLS to succeed. You still need to configure a trusted CA for the OpenLDAP client, verify the server, and test the real connection using the Spring LDAP application.

### Security Testing Matrix

| Test | Expected Result |
| --- | --- |
| Server certificate signed by an untrusted CA | Client rejects TLS; does not fall back to cleartext LDAP |
| Certificate does not match hostname | Client rejects connection |
| Server rejects StartTLS request | No simple bind or sensitive query is performed |
| StartTLS accepted but TLS handshake fails | Session terminates before bind |
| Valid LDAPS | Bind and queries succeed inside TLS |
| Valid StartTLS | Upgrade request first, then TLS, then bind/queries |
| Backup endpoint lacks TLS | Does not automatically switch to unencrypted connection |
| Pool, referral, or second ContextSource | TLS policy still applies to every new connection |

If observing traffic with a packet capture tool, use **dummy accounts** only in an authorized lab. In a cleartext LDAP session, messages are readable; with LDAPS and a StartTLS-upgraded session, LDAP data is protected inside TLS, although metadata such as IP and port may still be visible.

## 8. Case Study Exercise

**Scenario:** An HR management service uses `LdapTemplate` to look up `mail` and `memberOf`. Dev has `ldap://dev-directory.example.org:389` supporting StartTLS; Staging has `ldaps://stage-directory.example.org:636` using an internal CA. Production has two LDAPS endpoints; the certificate on the backup endpoint has expired. An old retry mechanism automatically switches from `ldaps://` to `ldap://` when a connection fails.

**Questions:**

1. How should Dev and Staging be configured so simple bind only occurs over TLS?
2. When Production has a certificate error, should fallback to `ldap://` be used?
3. Why is simply changing the URL or confirming the port is open insufficient?
4. If `DefaultTlsDirContextAuthenticationStrategy` has been added to one `LdapContextSource`, can we claim all application queries are protected?

**Suggested Solution:**

1. Dev configures `ldap://` with a mandatory StartTLS strategy, verifying certificate and hostname. Staging configures `ldaps://` and a truststore trusting the internal CA.
2. No. Fail the erroneous connection, fix or replace the endpoint certificate, and restore service only when TLS works validly.
3. You must verify the TLS handshake, CA/hostname validation, client truststore, proxy paths, retries, referrals, and pools. A URI/port does not prove the channel is protected.
4. Not yet. You must confirm every `ContextSource`, other JNDI connections, and user bind flows use TLS; especially test StartTLS failure branches and reused connections.

## 9. Summary

- **LDAPS** establishes TLS before any LDAP messages; **StartTLS** requests upgrading an LDAP connection before exchanging sensitive data.
- With equivalent certificate and cipher configuration, both approaches can provide equivalent protection for messages sent **after TLS succeeds**.
- In Spring LDAP, use an `ldaps://` URL for LDAPS or `DefaultTlsDirContextAuthenticationStrategy` on an `LdapContextSource` using `ldap://` to implement StartTLS with simple bind.
- **Never send bind before TLS completes, never fall back to cleartext LDAP, and never disable certificate verification.**
- Test on an actual JVM, including truststore, hostname, backup servers, proxies, pools, referrals, and TLS failure cases.
