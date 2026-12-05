# Interactions Between TLS, Pooling, and Connection Lifecycle

In the **TLS and Authentication** chapter of **SPRING_DATA_LDAP**, an LDAP connection passes through multiple layers: TCP setup, TLS negotiation, Bind authentication, executing operations, and releasing or returning the context to a pool. The three parts—**TLS, connection pool, and connection lifecycle**—are directly coupled: TLS protects the transport channel; Bind attaches an identity to the connection; the pool reuses established connections; and the lifecycle determines when contexts are closed, connections are retained, or connections are discarded.

For example, a Spring application uses a service account to read employee profiles. If every Search opens a TCP connection, negotiates TLS, Binds, and immediately closes, handshake and Bind overhead can be substantial. Pooling enables connection reuse. However, if the application uses StartTLS, alters security state after connection creation, or hands a context bound as user Lan to a request for user Nam, uncontrolled pooling can break connections or leak identities.

**Objectives:** distinguish LDAPS and StartTLS; understand the order TCP connect → TLS handshake → LDAP Bind → operation; use Spring LDAP TLS authentication strategies; distinguish native JNDI pooling from Spring LDAP `PoolingContextSource`; manage context/connection lifecycles properly; configure validation, timeouts, pool sizes, and credential rotation; and test TLS failures, stale connections, pool exhaustion, and identity isolation.

## 1. Three Layers to Understand Together

| Layer | Responsibility | Example |
| --- | --- | --- |
| **Transport security** | Protects bytes in transit and verifies server endpoint | TLS via LDAPS or StartTLS |
| **LDAP authentication/state** | Establishes the Bind identity attached to the connection | Simple Bind with service DN |
| **Connection lifecycle** | Creates, borrows, uses, returns, validates, and destroys connections/contexts | `LdapTemplate`, `ContextSource`, `PoolingContextSource` |

```mermaid
flowchart TD
    A["Spring Application"] --> B["Connection manager / pool"]
    B --> C["TCP connection"]
    C --> D["TLS handshake\nLDAPS or StartTLS"]
    D --> E["LDAP Bind\nservice identity"]
    E --> F["LDAP operations\nSearch / Lookup / Modify"]
    F --> G["Close context / return to pool"]
    G --> B
    D -. "Certificate, hostname,\nprotocol, cipher" .-> H["PKI / Trust configuration"]
    E -. "DN + credentials" .-> I["LDAP ACL / password policy"]
```

A single Java context does not necessarily correspond one-to-one with a physical socket. The LDAP provider may manage/reuse underlying connections; a Spring LDAP pool may wrap `DirContext` to return the object to the pool when `close()` is called. Therefore, distinguish **the `DirContext` object lifecycle**, **the LDAP connection lifecycle**, and **the TLS session lifecycle**.

## 2. LDAPS and StartTLS

### 2.1. LDAPS: TLS from the Start

LDAPS uses a URL with the `ldaps://` scheme, typically on port 636:

```text
ldaps://directory.example.org:636
```

Sequence:

1. Client opens a TCP connection to the LDAPS endpoint.
2. TLS handshake runs immediately on the connection.
3. Client verifies certificate chain, hostname, validity period, and trust policy.
4. Once TLS succeeds, client sends LDAP Bind.
5. Client performs Search/Modify inside the TLS channel.

No plaintext LDAP operation occurs before the handshake in LDAPS. If the TLS handshake fails, the application must never switch to plaintext LDAP to "retry."

### 2.2. StartTLS: Upgrading an LDAP Connection to TLS

StartTLS usually starts with an `ldap://` URL, typically on port 389:

```text
ldap://directory.example.org:389
```

The client opens an LDAP connection, sends a StartTLS Extended Request, and upgrades that exact connection to TLS. Sequence:

1. TCP connect to the LDAP endpoint.
2. Create an unbound context or per server-allowed state.
3. Send StartTLS Extended Request.
4. Server accepts the request.
5. Client and server perform TLS handshake, verifying certificate/hostname.
6. **Only after TLS succeeds** send simple Bind or operations carrying credentials.
7. Search/Modify execute over the encrypted channel.

If the server rejects StartTLS or the handshake fails, abort the flow. Never send passwords over a plaintext connection and never fall back to non-TLS Bind.

### 2.3. Comparison

| Criterion | LDAPS | StartTLS |
| --- | --- | --- |
| URL | `ldaps://host:636` | `ldap://host:389` followed by StartTLS |
| When TLS starts | Immediately when TCP connection opens | After the LDAP StartTLS Extended Operation |
| Plaintext LDAP before TLS | No | Possible initial phase; strictly never send credentials/sensitive data before upgrade |
| Client configuration | SSL/TLS socket for LDAP URL | TLS authentication strategy or StartTLS API |
| Server compatibility | Must enable LDAPS listener | Server must support StartTLS |
| Pooling | Poolable if provider/pool supports and is properly configured | Never use native JNDI pooling for StartTLS-upgraded contexts |
| On handshake error | Connection is not used | Abort flow, close context/response |

Ports 636 and 389 are common conventions, not mandatory protocol constraints. Use the exact endpoint/port published by your directory administrator.

## 3. TLS Handshake and Certificate Validation

The TLS handshake establishes an encrypted channel and authenticates the endpoint:

1. Client and server negotiate TLS version/cipher suite.
2. Server sends its certificate chain.
3. Client checks the chain up to a trusted CA, validity dates, intended usage, and hostname.
4. Both peers establish key material.
5. Subsequent LDAP bytes are protected by the TLS record layer.

### 3.1. Certificate Chain

The server certificate must:

- Be signed by a CA in the client's trust configuration.
- Be within its validity period.
- Have usage constraints suited for TLS server authentication.
- Contain a SAN/hostname matching the host the client connects to.
- Present a chain/intermediate certificate verifiable by the client.

If the application connects to `ldaps://ldap01.example.org:636`, the certificate must validate hostname `ldap01.example.org`. A certificate valid for a different host is not automatically valid for this endpoint.

### 3.2. Truststore and Keystore

| Component | What Does It Hold? | When Is It Used? |
| --- | --- | --- |
| **Truststore** | CA/server certificates trusted by the client | Verifying the LDAP server certificate |
| **Keystore** | Client's private key and certificate | Mutual TLS / client certificate authentication |

Simple Bind over TLS normally needs a truststore to verify the server. If the server requires mutual TLS, the client also needs a keystore/certificate per policy.

Never use a trust-all `TrustManager`, disable hostname verification, or accept all certificates just to "make the connection work." Those practices defeat TLS server authentication.

### 3.3. TLS Session Resumption Differs from Connection Pooling

- **TLS session resumption:** optimizes the handshake when establishing a new TLS connection by reusing session state per TLS mechanisms.
- **LDAP connection pooling:** reuses already-open LDAP/TLS connections instead of creating a new socket and handshake for every borrow.

A pool can keep a TLS connection alive across many LDAP operations. Session resumption applies only when creating a new TLS connection and when supported by server/client. Both mechanisms can coexist without replacing one another.

## 4. Ordering of TLS and Bind

With simple Bind, the password travels inside the LDAP Bind request. If sent before StartTLS succeeds, the password can cross the network without TLS protection.

Correct order:

```text
TCP connect
    -> StartTLS request
    -> TLS handshake
    -> verify certificate + hostname
    -> simple Bind
    -> LDAP operations
```

Wrong order:

```text
TCP connect
    -> simple Bind (password plaintext on transport)
    -> StartTLS
```

StartTLS cannot retroactively protect a password already transmitted before the upgrade.

### 4.1. JNDI StartTLS

JNDI provides `StartTlsRequest` and `StartTlsResponse`. Example creating an unauthenticated context, negotiating TLS, and only then adding simple Bind credentials:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.ldap.InitialLdapContext;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.StartTlsRequest;
import javax.naming.ldap.StartTlsResponse;
import javax.net.ssl.HttpsURLConnection;

public final class StartTlsUserBind {
    public void bind(String userDn, String password) throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
            "ldap://directory.example.org:389");
        env.put(Context.SECURITY_AUTHENTICATION, "none");
        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");

        LdapContext context = null;
        StartTlsResponse tls = null;
        try {
            context = new InitialLdapContext(env, null);
            tls = (StartTlsResponse) context.extendedOperation(
                new StartTlsRequest()
            );
            tls.setHostnameVerifier(
                HttpsURLConnection.getDefaultHostnameVerifier()
            );
            tls.negotiate(
                HttpsURLConnection.getDefaultSSLSocketFactory()
            );

            // Configure simple Bind only after TLS succeeds.
            context.addToEnvironment(
                Context.SECURITY_AUTHENTICATION, "simple");
            context.addToEnvironment(
                Context.SECURITY_PRINCIPAL, userDn);
            context.addToEnvironment(
                Context.SECURITY_CREDENTIALS, password);
            context.reconnect(null);

            // Bind succeeded. Execute required operations here.
        } finally {
            try {
                if (tls != null) {
                    tls.close();
                }
            } finally {
                if (context != null) {
                    context.close();
                }
            }
        }
    }
}
```

This JNDI example illustrates protocol ordering. In real applications:

- Configure `SSLSocketFactory`/truststore per your organization's PKI.
- Verify the hostname matching the endpoint.
- Handle `NamingException`, `IOException`, Bind rejections, and transport errors distinctly.
- Never log passwords or environment maps containing credentials.
- If TLS negotiation fails, never call `reconnect` with simple Bind and never continue in plaintext.
- Close both `StartTlsResponse` and the context cleanly per lifecycle.

`StartTlsResponse.close()` may terminate the TLS session while leaving the underlying LDAP connection alive in a non-TLS state. Therefore, right after closing the TLS response, close the context immediately; never continue sensitive operations on a downgraded connection.

### 4.2. LDAPS with JNDI

With LDAPS, the URL uses the `ldaps://` scheme and TLS is established when the provider opens the connection:

```java
Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
    "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL,
    "ldaps://directory.example.org:636");
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(Context.SECURITY_PRINCIPAL, userDn);
env.put(Context.SECURITY_CREDENTIALS, password);
env.put("com.sun.jndi.ldap.connect.timeout", "3000");
env.put("com.sun.jndi.ldap.read.timeout", "5000");

LdapContext context = new InitialLdapContext(env, null);
try {
    // TLS was established by the provider before Bind.
    // Execute LDAP operations.
} finally {
    context.close();
}
```

Truststore/hostname validation must be configured properly in the JVM/provider. Never assume changing `ldap://` to `ldaps://` alone suffices if the certificate is untrusted or the hostname does not match.

## 5. Spring LDAP TLS Authentication Strategies

Spring LDAP provides strategies to establish TLS during `DirContext` creation:

| Strategy | Mechanism | Use Case |
| --- | --- | --- |
| `DefaultTlsDirContextAuthenticationStrategy` | Negotiates StartTLS, then applies SIMPLE authentication on the TLS channel | Server requires StartTLS + simple Bind |
| `ExternalTlsDirContextAuthenticationStrategy` | Negotiates StartTLS, then uses SASL EXTERNAL with client certificate | Server configured for mutual TLS/EXTERNAL |

These strategies handle the TLS and Bind sequence during context creation. They differ from merely setting the URL to `ldaps://`.

### 5.1. Configuring StartTLS with Spring LDAP

Example Java configuration:

```java
import javax.net.ssl.HttpsURLConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryTlsConfiguration {
    @Bean
    DefaultTlsDirContextAuthenticationStrategy tlsStrategy() {
        DefaultTlsDirContextAuthenticationStrategy strategy =
            new DefaultTlsDirContextAuthenticationStrategy();
        strategy.setHostnameVerifier(
            HttpsURLConnection.getDefaultHostnameVerifier()
        );
        return strategy;
    }

    @Bean
    LdapContextSource ldapContextSource(
            DefaultTlsDirContextAuthenticationStrategy tlsStrategy) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldap://directory.example.org:389");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=app-reader,ou=services,dc=example,dc=org"
        );
        source.setPassword(System.getenv("LDAP_SERVICE_BIND_PASSWORD"));
        source.setAuthenticationStrategy(tlsStrategy);
        source.setPooled(false); // Disable native JNDI pooling.
        return source;
    }
}
```

This illustrates configuring Spring LDAP with `DefaultTlsDirContextAuthenticationStrategy`. `setPooled(false)` disables native JNDI pooling; to pool TLS connections, use Spring LDAP `PoolingContextSource`. In production, inject secrets via an appropriate secret manager/configuration binding rather than calling `System.getenv` directly across application layers.

### 5.2. Hostname Verifier, SSL Socket Factory, and TLS Shutdown

`AbstractTlsDirContextAuthenticationStrategy` provides options:

- `setHostnameVerifier(...)`: configures hostname verification when needed.
- `setSslSocketFactory(...)`: supplies a custom SSL socket factory/trust material.
- `setShutdownTlsGracefully(...)`: chooses whether to close the TLS session gracefully before closing the context.

Servers react differently when clients send a TLS shutdown. By default, Spring LDAP does not perform graceful shutdown in this strategy; enable it only after testing against the target directory and confirming server support.

Never use a hostname verifier that always returns `true`. If a custom verifier is required, it must verify the hostname against the certificate/SAN and actual policy.

### 5.3. Mutual TLS with SASL EXTERNAL

Some directories require a client certificate:

1. Client verifies server certificate.
2. Client proves identity using certificate/private key.
3. LDAP authentication uses SASL EXTERNAL per server configuration.
4. Directory maps the certificate identity to an authorization identity per policy.

`ExternalTlsDirContextAuthenticationStrategy` supports this authentication style in Spring LDAP. You must configure key material, certificate mapping, and server ACLs. Holding a client certificate does not automatically grant all LDAP permissions.

## 6. Lifecycle of `DirContext` and LDAP Connections

A typical lifecycle:

```text
1. Application needs to read directory
2. ContextSource acquires or creates DirContext
3. Provider opens TCP connection if needed
4. TLS handshake if configured for LDAPS/StartTLS
5. LDAP Bind
6. LdapTemplate executes Search/Lookup
7. LdapTemplate closes DirContext
8. Context is truly closed or returned to pool
```

### 6.1. A Context Is Not Synonymous with a Socket

JNDI `Context`/`DirContext` is an abstraction. The provider may share/reuse underlying connections; Spring LDAP may wrap contexts in proxies to intercept `close()` and return them to a pool.

- `DirContext.close()` on a non-pooled context typically releases context/connection resources per provider.
- `DirContext.close()` on a pooled context typically returns the object to the pool; the socket may stay open.
- Only when the pool destroys/evicts the object is the physical connection closed.
- `ContextSource`/pools are application-scoped beans; never create and tear down a pool per request.

### 6.2. `LdapTemplate` Manages Contexts per Operation

With `LdapTemplate`, applications normally do not retain a global `DirContext` manually:

```java
List<PersonSummary> people = ldapTemplate.search(
    query,
    (AttributesMapper<PersonSummary>) attrs ->
        new PersonSummary(
            String.valueOf(attrs.get("uid").get()),
            String.valueOf(attrs.get("cn").get())
        )
);
```

The template borrows a context from `ContextSource`, runs the operation, and closes the context per lifecycle. If `ContextSource` is a pooled source, closing the context returns the connection to the pool.

Never store a `DirContext` in a singleton service and reuse it concurrently from multiple threads. JNDI contexts are not guaranteed thread-safe; let the template/context source manage borrowing and returning contexts per operation.

### 6.3. Closing Resources in Manual JNDI Code

```java
DirContext context = null;
try {
    context = new InitialDirContext(environment);
    // LDAP operation
} finally {
    if (context != null) {
        context.close();
    }
}
```

With `NamingEnumeration`, also close the enumeration:

```java
NamingEnumeration<SearchResult> results = null;
try {
    results = context.search(base, filter, controls);
    while (results.hasMore()) {
        SearchResult result = results.next();
        // Map result.
    }
} finally {
    if (results != null) {
        results.close();
    }
    if (context != null) {
        context.close();
    }
}
```

Failing to close enumerations/contexts can hold resources or connections longer than expected, gradually exhausting the pool.

## 7. What Does Connection Pooling Solve?

Opening a fresh connection incurs DNS resolution, TCP handshake, TLS handshake/certificate validation, LDAP Bind, and context/provider resource allocation. For many small Searches, opening a new connection per operation increases latency and server load. A pool keeps ready-to-use contexts/connections for reuse.

```mermaid
flowchart TD
    subgraph N["Without pooling"]
        A1["Request 1"] --> B1["TCP + TLS + Bind"] --> C1["Search"] --> D1["Close"]
        A2["Request 2"] --> B2["TCP + TLS + Bind"] --> C2["Search"] --> D2["Close"]
    end
    subgraph P["With pooling"]
        E1["Request 1"] --> F1["Borrow context"] --> G1["Search"] --> H1["Return context"]
        E2["Request 2"] --> F2["Borrow context"] --> G2["Search"] --> H2["Return context"]
        H1 --> I1["Pool retains TLS connection"]
        H2 --> I1
    end
```

Pooling reduces handshakes and Binds for reused connections. In return, the application must manage connection counts, validation, stale connections, identity, and invalidation.

### 7.1. A Pool Is Not an LDAP Data Cache

| Connection Pool | Data Cache |
| --- | --- |
| Retains/reuses connections/contexts | Retains Search results/DTOs |
| Reduces connect/TLS/Bind cost | Reduces Search frequency |
| Does not make entry data stale | May serve stale data |
| Requires lifecycle/validation/identity isolation | Requires TTL/invalidation/keys |

An application can use both a pool and a cache, but must monitor the two layers separately. Cache hits need no LDAP connection; cache misses borrow a connection from the pool.

## 8. Native JNDI Pooling vs. Spring LDAP Pooling

### 8.1. Native JNDI Connection Pooling

The JNDI LDAP provider has built-in pooling controlled via environment/system properties:

```text
com.sun.jndi.ldap.connect.pool
com.sun.jndi.ldap.connect.pool.protocol
com.sun.jndi.ldap.connect.pool.authentication
com.sun.jndi.ldap.connect.pool.timeout
com.sun.jndi.ldap.connect.timeout
com.sun.jndi.ldap.read.timeout
```

Native pooling has limitations:

- Configured at the JVM/provider level and less flexible than a dedicated pool.
- Lacks full pool validation/maintenance like Spring LDAP pooling.
- Connection identity is keyed by connection creation parameters; details depend on JDK/provider.
- Mutating connection state after creation can cause the pool to lose track.
- Never pool contexts where the application performs StartTLS or alters security properties after creation.

Oracle JNDI LDAP documentation warns against pooling contexts that perform StartTLS or modify security properties after context creation, because the provider does not track those state changes.

### 8.2. Never Enable Native Pooling with a Spring LDAP TLS Authentication Strategy

Spring LDAP explicitly notes that native LDAP pooling (`native-pooling`/`setPooled(true)`) does not work with TLS `DirContextAuthenticationStrategy` implementations. With a TLS strategy:

1. Disable native JNDI pooling.
2. Use Spring LDAP `PoolingContextSource`/Spring LDAP pooling support if TLS contexts must be reused.
3. Enable validation and size the pool for your load.

Do not set `setPooled(true)` merely to reduce handshakes. With StartTLS, that can reuse connections without the provider properly tracking TLS state.

### 8.3. Spring LDAP `PoolingContextSource`

Spring LDAP provides `PoolingContextSource`, backed by Apache Commons Pool. It manages contexts separated by read-only/read-write type and supports:

- Active/idle context limits.
- Validation on borrow/return/idle.
- Evicting broken contexts.
- Configurable wait behavior when the pool is exhausted.
- Working alongside TLS authentication strategies when native pooling is disabled.

With TLS, this is the pooling approach recommended by Spring LDAP instead of native JNDI pooling.

## 9. Configuring Spring LDAP Pooling with StartTLS

Illustrative XML example:

```xml
<ldap:context-source
    id="directoryContextSource"
    url="ldap://directory.example.org:389"
    base="dc=example,dc=org"
    username="uid=app-reader,ou=services,dc=example,dc=org"
    password="injected-from-secret-manager"
    authentication-strategy-ref="tlsStrategy"
    native-pooling="false">
    <ldap:pooling
        max-active="16"
        max-idle="8"
        min-idle="1"
        test-on-borrow="true"
        test-while-idle="true" />
</ldap:context-source>

<bean id="tlsStrategy"
      class="org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy">
    <property name="hostnameVerifier" ref="hostnameVerifier"/>
</bean>
```

This illustrates the Spring LDAP XML namespace; actual schemas/versions may use `pooling` or `pooling2` with corresponding attributes. Check the exact Spring LDAP version you are using. Key points:

- The URL is `ldap://` because the client upgrades via StartTLS.
- `authentication-strategy-ref` selects the TLS strategy.
- `native-pooling="false"` disables JNDI native pooling.
- Spring LDAP's pool manages contexts initialized by the TLS strategy.
- Hostname verifier and trust material must be configured properly.

### 9.1. Configuring LDAPS

With LDAPS, the URL uses `ldaps://`:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_SERVICE_BIND_PASSWORD}
```

SSL trust configuration depends on Spring Boot/JDK and the exact version used. You can use the platform truststore or a dedicated SSL bundle/truststore if supported by your version. If instantiating `LdapContextSource` manually, configure SSL on that context source directly; do not assume all auto-configuration properties apply automatically to custom beans.

If pooling LDAPS connections, apply Spring LDAP pooling and validation using the same principles. Never enable default native pooling without evaluating provider, SSL, and validation capabilities.

## 10. Pool Keys and Bind Identity

An LDAP connection after Bind carries an identity. A service-bound connection:

```text
Bind identity:
    uid=app-reader,ou=services,dc=example,dc=org
Purpose:
    Search/read profiles and groups per service account ACLs
```

cannot be arbitrarily reused as a user-bound connection:

```text
Bind identity:
    uid=lan,ou=people,dc=example,dc=org
Purpose:
    Verify Lan's password
```

### 10.1. Never Mix Contexts Across Users

If a context bound as Lan is returned to a shared pool and handed to Nam's request, Nam's request can execute operations under Lan's identity. That is a severe authorization flaw.

Rules:

- Pool a service account with a stable identity and least privilege.
- Per-principal user Binds must be managed separately.
- Never share user-bound `DirContext` instances across threads/requests.
- Never rebind a context currently belonging to a shared pool.
- Never assume pool keys isolate principals/credentials without verifying provider and wrapper behavior.
- If a pool supports multiple authentication identities, test identity isolation and credential rotation thoroughly.

### 10.2. Spring LDAP `PoolingContextSource` and Dynamic `AuthenticationSource`

Spring LDAP documentation warns that `PoolingContextSource` assumes contexts obtained from `getReadOnlyContext()` share the same environment, and similarly for `getReadWriteContext()`. Wrapping an `LdapContextSource` whose `AuthenticationSource` returns different credentials per thread/user may therefore misbehave: the pool may be populated using the first user's credentials and reused for subsequent requests.

Never use one shared service pool to pool dynamic user credentials. Use a stable service identity for read/write context pools; user Binds need a separate framework/provider-supported path verified by tests.

### 10.3. `getContext(principal, credentials)`

`ContextSource.getContext(principal, credentials)` is used when creating a context with a specific principal/credential, typically during authentication. Current Spring LDAP API docs state this method bypasses native Java LDAP pooling so directory password changes take effect sooner.

Even so, consult the exact version's docs and verify the wrapper/context source in use. Never assume a user Bind was isolated or pooled in a particular way solely because you called the principal/password overload.

## 11. Pool Validation and Stale Connections

A connection can be closed by the server while sitting idle in the pool:

- Server idle timeout.
- Firewall/NAT/load balancer drops the TCP session.
- Directory failover/restart.
- TLS peer closes the connection.
- Network path changes.

The pool may still hold a context that appears valid. The next borrow can hit `CommunicationException`, `SocketException`, timeouts, or similar provider errors.

### 11.1. Validation on Borrow

`test-on-borrow` checks a context retrieved from the pool before handing it to the caller. It reduces the chance of returning stale connections, at the cost of an extra operation/latency per borrow.

### 11.2. Validation While Idle

`test-while-idle` lets the pool periodically validate waiting connections. It helps evict broken connections before a request needs them, requiring appropriate eviction/maintenance run settings.

### 11.3. Validation on Return

`test-on-return` checks the context before returning it to the pool. Useful for specialized workloads, though it adds cost and does not replace validation on borrow.

### 11.4. `DefaultDirContextValidator`

Spring LDAP's `DefaultDirContextValidator` executes a lightweight Search (empty base, filter `objectclass=*`, single-result limit, and short timeout) to check whether the context is still alive. Its defaults fit many servers, but if ACLs/Root DSE forbid the validation query, configure an appropriate custom validator.

Passing validation only proves the connection answered a probe operation. It does not prove every Search base/attribute is permitted, the account remains active, every replica is in sync, certificates haven't been revoked post-handshake, or a particular write will succeed.

## 12. Pool Sizing and Timeouts

Too small a pool makes requests wait; too large a pool inflates connections, Binds, and server resource usage.

| Parameter | Meaning | Sizing Consideration |
| --- | --- | --- |
| `max-active`/`max-total-per-key` | Maximum borrowed/held contexts per pool key | Based on concurrency and LDAP server limits |
| `max-idle` | Maximum idle contexts | Avoid holding too many idle sockets |
| `min-idle` | Minimum idle contexts | Balance warm pool vs. resource usage |
| `max-wait` | Wait duration when pool is exhausted | Bounded; never wait indefinitely |
| `test-on-borrow` | Validate before handing out context | Increases reliability, adds latency |
| `test-while-idle` | Validate idle contexts | Reduces stale connections |
| Eviction interval | Periodic check/eviction of idle objects | Aligned with server idle timeout |

Exact property names differ between `pooling` and `pooling2` as well as Commons Pool versions. Never copy config across versions without verifying schema/API.

### 12.1. Never Use an Unbounded Pool

Set limits based on:

- Concurrent requests needing LDAP.
- Average operations per request.
- How long contexts are held during operations.
- Number of application replicas.
- LDAP server connection limits and capacity.
- Number of pool keys (read-only/read-write, directory/tenant/identity).

Total connection load approximates the sum of pool limits across all application instances, not just one pod's setting.

### 12.2. Distinguishing Timeout Types

| Timeout | What Does It Bound? | Example |
| --- | --- | --- |
| Connect timeout | Time to establish TCP connection | `com.sun.jndi.ldap.connect.timeout` |
| Read timeout | Time waiting for an LDAP response from server | `com.sun.jndi.ldap.read.timeout` |
| Pool borrow wait | Time waiting for a context when pool is exhausted | Pool config `max-wait` or equivalent |
| TLS handshake timeout | Time to complete handshake | Socket/provider dependent |
| LDAP Search time limit | Server-side Search execution time | `SearchControls.setTimeLimit(...)` |
| Application deadline | Total allowed request duration | HTTP/service timeout |

A single request might wait 2 seconds on the pool, 3 seconds on connect, plus TLS handshake, Bind, and Search. Never set each individual timeout large enough that their sum exceeds the HTTP deadline. A pool borrow timeout differs from a server failing to return a Search response.

## 13. Idle Timeouts, Keepalives, and Connection Lifetime

LDAP servers, proxies, or firewalls may close idle connections. Configure the pool to match real-world idle timeouts.

Example:

```text
LDAP server idle timeout: 10 minutes
Pool eviction interval:    2 minutes
Validation on borrow:      enabled
```

This is only an example. Know the timeout of every hop: client, load balancer, firewall, proxy, and LDAP server.

### 13.1. TCP Keepalive Does Not Replace LDAP Validation

TCP keepalive can detect some dead connections at the OS level, but it does not prove LDAP operations will succeed, depends on OS/network timers, and does not replace `DirContextValidator`. Validation via an LDAP operation checks protocol liveness at the application layer. Both can help for different goals.

### 13.2. Maximum Connection Lifetime

Pools may retain connections long-term to save handshakes, yet overly long-lived connections can miss TLS/credential changes or hit server maintenance. When supported by the pool/provider, set a maximum lifetime so connections refresh periodically.

Do not set lifetime so short that constant TLS handshakes/Binds occur; nor keep connections indefinitely if servers/proxies enforce limits. Measure handshake latency and connection failure rates before tuning.

## 14. Credential Rotation and TLS Certificate Rotation

### 14.1. Service Account Password Changes

1. Application updates secret/configuration.
2. Existing connections in the pool may still be bound with the old credential.
3. If the server has not closed those connections, operations on old connections may continue working.
4. Newly opened connections will require the new credential.
5. If the pool still hands out old connections, the app may see inconsistent errors or keep using the old authenticated session.

After rotation, run a procedure to **drain/evict the pool and open new connections** per framework capabilities. Never assume updating an environment property automatically rebinds all open connections.

### 14.2. TLS Certificate or Truststore Changes

- Already-open TLS connections do not re-handshake on every Search.
- Old connections may keep using existing TLS sessions/keys.
- A new truststore typically affects only new handshakes.
- The pool may retain old sockets until evicted/closed.

When certificate/trust changes must take effect immediately, drain/recreate the pool or restart/reload the context source per operational runbook. Test certificate rollovers, intermediate CAs, and overlap windows between old/new certificates.

### 14.3. TLS Session Resumption Does Not Automatically Refresh Trust

Session resumption is a handshake optimization, not a mechanism forcing clients to re-check every certificate policy on every LDAP operation. When rotating trust anchors or certificates, verify the provider's session/cache behavior and close old connections when policy requires.

## 15. Retries and Errors on Disconnected Connections

Connections can drop before sending an operation, after the server receives it but before responding, mid-Search stream, or after the server commits a Modify before the client sees the success response.

| Operation / Scenario | Retry? | Note |
| --- | --- | --- |
| Idempotent Search, clear transport error | Bounded retry possible | Open a valid connection; respect deadline |
| User Bind wrong credentials | Never auto-retry | May increment lockout counter |
| Service Bind wrong credentials | Never retry continuously | Fix secret/configuration |
| Partial / size-limited Search | Do not retry identically forever | Adjust paging/scope/limit |
| LDAP Modify timeout after send | Outcome may be unknown | Read-back/reconcile before repeating write |
| Add timeout | Entry may already be created | Lookup by DN/operation ID before retrying |
| Delete timeout | Entry may already be deleted | Verify state before retrying |
| TLS handshake failure | Never downgrade | Fix certificate/trust/protocol |

When a connection breaks, the pool must discard the object per validator/non-transient exception policy. Never return a known-broken connection to the idle pool.

## 16. Common Failures When Combining TLS and Pooling

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `SSLHandshakeException` | Untrusted CA, expired cert, wrong hostname, incompatible protocol/cipher | Check chain, SAN, truststore, TLS policy |
| `CommunicationException` after idle | Server/firewall closed connection | Enable validation, eviction, idle/lifetime limits |
| StartTLS request succeeds, Bind fails | Wrong credentials, policy, SASL/simple config, or wrong Bind timing | Inspect response; Bind only after TLS |
| Password appears in plaintext on network | Bind before StartTLS or fallback | Fail closed; fix ordering and verify packets in test env |
| TLS works unpooled, fails with native pool | Native pooling does not track StartTLS state | Disable native pooling; use Spring LDAP `PoolingContextSource` |
| Node A reads cleanly, Node B fails | Divergent pool config/credentials/truststores | Compare endpoints, secrets, trust, and pool metrics |
| User Nam acts under Lan's identity | User-bound context shared/reused wrongly | Separate pools/service identity; never share user contexts |
| Pool exhausted | Context leak, slow operations, low max-active, or slow LDAP | Close enumerations/contexts; check borrow wait and active count |
| Validation fails continuously | Validator blocked by ACL or timeout too low | Check validator operation, base, and permissions |
| Old credentials/certs still used after rotation | Pool retains old connections | Drain/recreate pool |
| Search times out, yet connection returns to pool | Exception not treated as non-transient or missing validation | Configure exception classification and validation |
| TLS shutdown causes server error | Servers react differently to `close_notify` | Check `shutdownTlsGracefully` and server behavior |

## 17. Observability for TLS and Connection Pools

Monitor both pooling and TLS, not just LDAP Search duration.

| Metric / Log | Meaning |
| --- | --- |
| `ldap_pool_active` | Number of currently borrowed contexts |
| `ldap_pool_idle` | Number of waiting idle contexts |
| `ldap_pool_wait_seconds` | Borrow wait latency |
| `ldap_pool_exhausted_total` | Count of pool exhaustion events |
| `ldap_pool_validation_failed_total` | Count of contexts evicted due to validation failure |
| `ldap_connection_created_total` | New connections created |
| `ldap_connection_destroyed_total` | Connections closed/evicted |
| `ldap_tls_handshake_duration` | TLS handshake latency |
| `ldap_tls_handshake_failure_total` | TLS failures grouped by cause |
| `ldap_bind_failure_total` | Bind failures by identity type, never logging secrets |
| `ldap_operation_duration` | Search/Modify latency |
| `ldap_connection_age_seconds` | Age of pooled connections if exposed by provider |
| `ldap_context_leak_suspected` | Active context count rising without dropping over time |

Never attach passwords, full DNs, usernames/emails, or raw LDAP filters as metric labels. Use low-cardinality directory aliases, operation names, pool types, and error families.

### 17.1. Separating TLS Failures from Bind Failures

Internal logs should categorize cleanly:

```text
TLS_HANDSHAKE_FAILED
CERTIFICATE_UNTRUSTED
HOSTNAME_MISMATCH
LDAP_BIND_REJECTED
LDAP_SEARCH_DENIED
LDAP_SERVER_UNAVAILABLE
POOL_EXHAUSTED
CONNECTION_VALIDATION_FAILED
```

These are application-defined classification codes. TLS failures can happen before LDAP Bind and thus carry no LDAP result code. `invalidCredentials (49)` is an LDAP Bind response, not a catch-all code for every connection failure.

## 18. Testing TLS, Pooling, and Lifecycle

Tests must verify both protocol ordering and behavior under connection reuse.

### 18.1. Test Matrix

| ID | Condition | Outcome to Verify |
| --- | --- | --- |
| TLS01 | LDAPS with valid certificate | TLS handshake succeeds before Bind |
| TLS02 | Server accepts StartTLS | TLS upgrade occurs before Bind |
| TLS03 | StartTLS rejected | Abort; never send plaintext simple Bind |
| TLS04 | TLS handshake fails | Context closed; no plaintext fallback |
| TLS05 | CA missing from truststore | Client rejects certificate |
| TLS06 | Expired certificate | Client rejects handshake |
| TLS07 | Hostname mismatches SAN | Client rejects handshake |
| TLS08 | Missing intermediate CA | Chain verification fails or handled per trust policy |
| TLS09 | Incompatible TLS version/cipher | Handshake error classified |
| TLS10 | Mutual TLS missing client cert | Server rejects per policy |
| TLS11 | Mutual TLS valid client cert | SASL EXTERNAL / identity mapping accurate |
| TLS12 | StartTLS succeeds then valid Bind | Bind succeeds inside TLS channel |
| TLS13 | Wrong Bind after TLS | LDAP auth failure, not TLS failure |
| POOL01 | First context borrow | Connection/TLS/Bind created cleanly |
| POOL02 | Return and re-borrow | Context/connection reused while valid |
| POOL03 | Test on borrow | Stale connection evicted before handout |
| POOL04 | Test while idle | Broken idle connection detected |
| POOL05 | Server closes idle connection | Next borrow opens fresh connection or handles error |
| POOL06 | Pool reaches max-active | Wait bounded or fails per policy |
| POOL07 | Context always closed | Active count returns to expected baseline |
| POOL08 | `NamingEnumeration` left unclosed | Test detects leaked pool/resource |
| POOL09 | Native pooling + StartTLS | Disabled/unused; never reuses broken TLS state |
| POOL10 | Spring LDAP `PoolingContextSource` + TLS | TLS contexts pooled and validation works |
| POOL11 | Service Bind pool | Every context uses exact service identity |
| POOL12 | User Bind Lan then Nam | Lan's context never reused for Nam |
| POOL13 | Dynamic `AuthenticationSource` | Credentials never mixed across threads/users |
| POOL14 | Credential rotation | Old pool drained; new connections use new secret |
| POOL15 | Certificate/truststore rotation | New connections use updated trust/certificate |
| POOL16 | Pool shutdown | Contexts/connections closed per app lifecycle |
| LIFE01 | Concurrent requests | Non-thread-safe `DirContext` never shared |
| LIFE02 | Search timeout | Broken connection handled/evicted properly |
| LIFE03 | Modify timeout after commit | No blind write retry; read-back verifies |
| LIFE04 | LDAP server restart | Pool recovers without endlessly returning dead connections |
| LIFE05 | Failover to another endpoint | TLS hostname/trust valid for new endpoint |
| LIFE06 | Application shutdown | Pool destroyed with zero socket/resource leaks |

### 18.2. Testing That StartTLS Does Not Send Credentials Before Handshake

In a test environment:

1. Use an LDAP server with StartTLS enabled.
2. Capture packets or enable server-side protocol traces solely in the test environment.
3. Submit a user Bind request.
4. Verify the StartTLS Extended Request/response and TLS handshake occur before the Bind request.
5. Disable StartTLS on the server or present an invalid certificate.
6. Verify the application never sends a plaintext Bind when the upgrade fails.

Never capture packets containing real passwords; use test accounts/passwords and protect capture artifacts.

### 18.3. Testing Pool Identity Isolation

1. Create a service account with read access only to the `people` branch.
2. Create two test users, Lan and Nam, with distinct permissions.
3. Borrow a context for user Lan and run an authorized operation.
4. Close the context.
5. Borrow a context for user Nam.
6. Verify the operation runs under Nam's identity, not Lan's.
7. Repeat across many iterations and concurrent threads to catch improper reuse.

If the application has no need to pool user-bound contexts, never place user Binds in a service account pool.

### 18.4. Testing Credential Rotation

1. Create a service account with secret A.
2. Start the app and warm several pooled connections.
3. Rotate the directory secret and reconfigure the app to secret B per test runbook.
4. Drain/evict the pool.
5. Verify new connections Bind using secret B.
6. Verify no old connections remain borrowable.
7. Inspect errors/metrics during the transition window.

This test must define rotation ordering clearly to avoid locking out the service account or disrupting all instances.

## 19. Incident Troubleshooting Procedure

When LDAP operations fail in production:

1. **Identify the failing layer:** DNS/TCP, TLS handshake, Bind, pool borrow, validation, or LDAP operation.
2. **Identify the endpoint:** host/port and `ldap://`/`ldaps://` protocol; never log secrets.
3. **Inspect certificates:** chain, expiry, SAN/hostname, truststore, intermediate CAs.
4. **Check StartTLS ordering:** no Bind before TLS succeeds.
5. **Check identity:** service Bind vs. user Bind; verify the principal.
6. **Check pool health:** active/idle/wait counts, validation failures, stale connections, and exhaustion.
7. **Check server/network idle timeouts:** firewall, proxy, load balancer, LDAP server.
8. **Check lifecycle hygiene:** are contexts and enumerations properly closed?
9. **Check rotations:** did secrets/certificates change while the pool held old connections?
10. **Controlled drain/evict:** only after understanding blast radius and verifying new connections can succeed.
11. **Verify recovery:** handshake, Bind, and sample operations succeed on fresh connections.

Never resolve certificate errors by disabling hostname verification or enabling plaintext fallback. Never fix pool exhaustion by raising max size unboundedly before ruling out context leaks or hung operations.

## 20. Implementation Checklist

1. **Choose protocol explicitly:** LDAPS or StartTLS per server capability.
2. **Verify certificates:** CA chain, SAN/hostname, expiry, and TLS policy.
3. **Bind after TLS:** never send simple Bind before StartTLS completes.
4. **Fail closed:** TLS failures must never fall back to plaintext.
5. **Use the right strategy:** `DefaultTlsDirContextAuthenticationStrategy` for StartTLS + SIMPLE; `ExternalTlsDirContextAuthenticationStrategy` for EXTERNAL when required by the server.
6. **Disable native pooling with Spring TLS strategies:** use Spring LDAP `PoolingContextSource` if pooling is needed.
7. **Keep pool identities stable:** dedicated service account pool; never mix user Binds.
8. **Close contexts and enumerations:** never hold contexts in singletons or shared threads.
9. **Enable appropriate validation:** test-on-borrow/idle tuned for ACLs and latency.
10. **Bound pool sizes:** active/idle/max-wait sized for total app instances and server limits.
11. **Configure distinct timeouts:** connect, read, borrow, TLS, and LDAP operation.
12. **Manage stale connections:** idle timeout, eviction, lifetime, and validation.
13. **Define rotation runbooks:** drain pool when credentials/trust/certificates change.
14. **Conditional retries:** never retry wrong Binds; write timeouts require read-back.
15. **Track metrics:** pool active/idle/wait, TLS handshake, validation failures, and Bind errors.
16. **Test against real topology:** StartTLS/LDAPS, ACLs, pooling, failover, credential rotation, and certificate rotation.

## 21. Self-Check Questions

1. **Where do LDAPS and StartTLS differ in timing?** LDAPS starts TLS immediately on connect; StartTLS upgrades an LDAP connection after an Extended Operation.
2. **Can you send a simple Bind before StartTLS?** No; the password would cross plaintext transport.
3. **What should happen if the StartTLS handshake fails?** Close the context and fail; never fall back to plaintext.
4. **Is TLS session resumption the same as connection pooling?** No. Resumption optimizes handshakes for new connections; pooling reuses open connections.
5. **How do truststore and keystore differ?** Truststore verifies the server; keystore holds client keys/certificates for mutual TLS.
6. **What does `DefaultTlsDirContextAuthenticationStrategy` do?** Negotiates StartTLS and then applies SIMPLE authentication over the TLS channel.
7. **When is `ExternalTlsDirContextAuthenticationStrategy` used?** When SASL EXTERNAL with a client certificate is needed.
8. **Why shouldn't native JNDI pooling be enabled with StartTLS?** The provider does not track connection state changes after StartTLS; reuse can be broken or unsafe.
9. **Which pool does Spring LDAP recommend with TLS?** Spring LDAP `PoolingContextSource`, with native pooling disabled.
10. **Does `DirContext.close()` always close the physical socket?** No; with pooled contexts it normally returns the context to the pool.
11. **Why must a single `DirContext` not be shared across threads?** Contexts are not guaranteed thread-safe and carry Bind identity state.
12. **What does pool validation prove?** That the connection answered a probe operation; it does not prove all ACLs or business data are valid.
13. **Why must pool identity be verified?** To prevent user-bound contexts from being reused under another user's identity.
14. **What problem can a dynamic `AuthenticationSource` hit with `PoolingContextSource`?** The pool assumes a uniform environment per read-only/read-write context; the first user's credentials could be reused.
15. **After rotating a service password, do existing connections automatically re-Bind?** Not by default; you need to drain/evict and create new connections.
16. **Does changing a truststore force already-open TLS connections to re-handshake?** No; existing connections continue using their current TLS session until closed.
17. **How do connect timeout and pool borrow timeout differ?** One bounds opening the network connection; the other bounds waiting for an available context in the pool.
18. **If a Modify times out after sending the request, should you retry immediately?** No; the server may have applied the write, so read-back/reconcile first.
19. **Does TCP keepalive replace LDAP validation?** No; keepalive checks at the TCP layer, whereas the validator checks an LDAP operation.
20. **How should pool exhaustion be handled?** Apply backpressure/fail within limits, investigate leaks/latency and sizing—never raise pool limits infinitely.

## References

- [Spring LDAP — Configuration and TLS authentication strategies](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — AbstractTlsDirContextAuthenticationStrategy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractTlsDirContextAuthenticationStrategy.html)
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Oracle JNDI LDAP — Connection pooling configuration](https://docs.oracle.com/javase/tutorial/jndi/ldap/config.html)
- [Oracle JNDI LDAP — Pooling and when not to use pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html)

**Remember:** TLS protects the connection; Bind establishes the identity on the connection; the pool holds and reuses contexts/connections; and the lifecycle determines when contexts are returned or connections closed. With Spring LDAP, use LDAPS or StartTLS in the right order, verify certificates/hostnames, never send credentials before TLS, and never downgrade on handshake failures. When using a TLS authentication strategy, disable native JNDI pooling and choose Spring LDAP `PoolingContextSource` if pooling is needed; keep the service identity stable, never mix user-bound contexts, validate connections, and drain the pool when credentials/certificates rotate. Close contexts cleanly, configure timeouts/pool bounds, monitor stale connections, and test identity isolation against a real directory server so TLS, pooling, and lifecycle operate safely together.
