# RedisConnectionFactory, Connections, Authentication, and TLS Configuration

When using Spring Session with Redis, the application needs a connection to Redis to store and read sessions. In Spring Data Redis, `RedisConnectionFactory` is the abstraction that provides the connections used by `RedisTemplate`, repositories, and Spring Session. The factory hides the details of a specific Redis client, such as Lettuce or Jedis, while keeping server configuration, authentication, TLS, and connection management in one place.

`@EnableRedisHttpSession` enables the Redis session repository for Servlet applications. That configuration requires a valid `RedisConnectionFactory`. When an application runs multiple instances, each instance can have its own factory, but all of them must connect to the same Redis deployment, use credentials granted the proper permissions, and share compatible TLS settings. As a result, a session created on one instance can be read by another instance.

This topic is part of the Redis foundations chapter of `SPRING_SESSION`, the module for managing Spring application sessions independently of a single server using a shared data store such as Redis or JDBC. The goal is to understand the role of the factory, how to configure endpoints and credentials, how to enable TLS, and how to verify connectivity before putting the session store into production.

## 1. What Is RedisConnectionFactory?

`RedisConnectionFactory` is a Spring Data Redis interface. It provides `RedisConnection` instances for Spring components to send commands to Redis. Applications typically do not need to create sockets or manage the Redis protocol manually; instead, you configure a factory and let `RedisTemplate` or Spring Session use it.

Common implementations include:

- `LettuceConnectionFactory`: integrates the Lettuce client. This is the typical default choice in Spring Boot when the appropriate dependency is present.
- `JedisConnectionFactory`: integrates the Jedis client. It may suit systems standardized on Jedis or requiring specific client characteristics.

The factory is responsible for creating and managing connections according to the underlying client. It can also provide connection types tailored for standalone, cluster, or Sentinel depending on configuration. Applications should depend on the `RedisConnectionFactory` abstraction in dependent beans to reduce coupling to a specific client.

```mermaid
flowchart TD
    A[Spring Session repository] --> F[RedisConnectionFactory]
    B[RedisTemplate] --> F
    C[Spring Data Redis repository] --> F
    F --> L[Lettuce or Jedis client]
    L --> N[DNS, TCP, and TLS if enabled]
    N --> R[(Redis server / cluster)]
```

With Spring Session, `RedisConnectionFactory` is used by the session repository to perform read, write, TTL update, and session deletion operations. Controllers should not manually open a Redis connection per request; controllers work with `HttpSession`, while Spring Session manages persistence through the repository and factory.

## 2. Connecting to Redis in Spring Boot

If the application uses Spring Boot, the simplest approach is to declare the Spring Session Redis dependency and configure the connection via application properties. The following YAML example uses Spring Boot 3's configuration namespace:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      connect-timeout: 2s
      timeout: 2s
      ssl:
        enabled: true

```

`REDIS_HOST`, `REDIS_PORT`, `REDIS_USERNAME`, and `REDIS_PASSWORD` are supplied from the deployment environment or a secret manager. Never commit real passwords to the source code repository, never log credentials, and never share the same high-privilege Redis account across all applications.

In Spring Boot 2, the Redis configuration prefix is typically `spring.redis` instead of `spring.data.redis`. Always use the prefix matching your project's Boot version; do not copy configuration verbatim across major versions without checking configuration metadata.

If Redis does not have authentication enabled, omit the `username` and `password` lines. If Redis uses ACLs (Redis 6 and later), configure both the username and password for the application's account. If the deployment only supports `AUTH` with a password for the default user, provide the password as supported by client configuration and do not set a nonexistent ACL username.

When configuring Spring Session:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class RedisSessionConfiguration {
}
```

In a Boot application, auto-configuration typically creates `RedisConnectionFactory` from `spring.data.redis.*` properties when the appropriate client and configuration are present. `@EnableRedisHttpSession` uses that factory to create the session repository. Do not declare an extra manual factory if auto-configuration already provides the required one; two competing factories can cause the repository to use the wrong endpoint or credentials.

## 3. Manual RedisConnectionFactory Configuration

When you need to customize the client or configure SSL, Sentinel, cluster, or advanced connection options, the application can create `LettuceConnectionFactory` directly. The following example illustrates a standalone connection with an ACL username/password and TLS:

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisPassword;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisConnectionConfiguration {

    @Bean
    public RedisConnectionFactory redisConnectionFactory(
            @Value("${app.redis.host}") String host,
            @Value("${app.redis.port:6379}") int port,
            @Value("${app.redis.username}") String username,
            @Value("${app.redis.password}") String password) {

        RedisStandaloneConfiguration server =
                new RedisStandaloneConfiguration(host, port);
        server.setUsername(username);
        server.setPassword(RedisPassword.of(password));

        LettuceClientConfiguration client =
                LettuceClientConfiguration.builder()
                        .useSsl()
                        .and()
                        .commandTimeout(Duration.ofSeconds(2))
                        .build();

        return new LettuceConnectionFactory(server, client);
    }
}
```

The `app.redis.*` properties must be declared in external configuration or environment variables. The example assumes Redis supports TLS and the ACL user has already been created. If Redis does not use an ACL username, omit `setUsername`; if TLS is not enabled, omit `.useSsl().and()` and only use a plaintext configuration inside an appropriately protected network. Package names and builder options may vary across Spring Data Redis/Lettuce versions, so verify against your actual dependencies.

When declaring `RedisConnectionFactory` manually, you should typically disable or exclude duplicate auto-configuration as appropriate for the application. There should be only one primary factory used by the Spring Session repository, unless the application intentionally manages multiple Redis deployments with distinct qualifiers and repositories.

## 4. Configuring Authentication: AUTH and Redis ACL

Redis can run without authentication in isolated development environments, but real deployments should use a dedicated account for the application. Distinguish between two common authentication modes:

- **Password-only AUTH:** The client sends a password for the default user. This is the legacy or simpler model.
- **ACL username/password:** The client sends both username and password. Redis ACL allows creating dedicated users and restricting which commands, key patterns, or channels a user may access.

With Spring Data Redis, `RedisStandaloneConfiguration` supports setting both username and password. In Boot configuration, the `username` and `password` properties are bound into the client configuration. Example configuration for a dedicated ACL account:

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      username: spring-session-app
      password: ${REDIS_SESSION_PASSWORD}
```

The `spring-session-app` account needs permissions for the commands and key patterns that the Spring Session Redis repository actually uses. Do not restrict permissions by guesswork and deploy directly; check the command/key access required by your repository version, run integration tests, and watch for any `NOPERM` errors.

Credential management principles:

1. Create a separate user for each application or group of services sharing the same trust boundary.
2. Grant only the permissions required for session operations; do not grant `allcommands` or `allkeys` unless needed.
3. Store passwords in a secret manager or the deployment platform's secrets management system.
4. Plan password rotations, ensuring all instances receive the new configuration before revoking old credentials.
5. Never place passwords on the command line, in startup logs, in exception messages, or in committed configuration files.

If Redis authentication fails, the client may receive `NOAUTH` or `WRONGPASS` errors. If the ACL username is wrong or lacks permissions, the error may be `WRONGPASS` or `NOPERM`. Distinguish authentication errors from network and TLS errors so you fix the right layer.

## 5. Protecting Redis Connections with TLS

TLS encrypts data in transit between the application and Redis, and can verify server identity via certificates. When TLS is enabled, the client must connect to Redis's TLS port or the TLS endpoint provided by the managed Redis service. You cannot simply enable `ssl.enabled` and keep connecting to a plaintext endpoint.

With Spring Boot, the configuration typically looks like:

```yaml
spring:
  data:
    redis:
      host: redis-tls.internal.example
      port: 6380
      username: spring-session-app
      password: ${REDIS_SESSION_PASSWORD}
      ssl:
        enabled: true
```

Port `6380` is only an example; use the TLS port/hostname provided by your Redis provider or administrator. The default Redis port `6379` is typically used for plaintext, though it can be configured specifically for TLS. Do not guess the port based on the environment.

### 5.1. Trusting Certificates and Hostname Verification

When Redis uses certificates signed by an internal CA, the JVM/client must trust that CA. You can configure the JVM truststore at startup, or configure an SSL context/SSL bundle as supported by the Spring Boot and Lettuce versions in use. Never disable certificate verification to bypass trust errors.

The client must validate that the certificate matches the hostname it connects to. If the certificate does not include the endpoint hostname or the CA is not trusted, the TLS handshake may fail. Use the canonical hostname provided by infrastructure, distribute the CA certificate through a trusted channel, and update the truststore securely.

### 5.2. Mutual TLS (mTLS)

Some deployments require a client certificate in addition to verifying the server certificate. This is mutual TLS: Redis verifies the client certificate and the client verifies the server certificate. When using mTLS, the application needs a client private key and certificate in an appropriate keystore/SSL context, and Redis must be configured to trust the CA issuing the client certificate.

Do not store private keys or keystore passwords in source code. Use a secret manager or a protected volume/keystore, restrict read permissions, and plan certificate renewal before expiration. Exact mTLS configuration depends on Lettuce, Netty, and the Spring Data Redis version; test against a real TLS endpoint.

### 5.3. TLS Does Not Replace Redis Authentication

TLS protects the transport layer and verifies the endpoint according to certificate configuration. It does not automatically grant Redis read/write permissions. AUTH or ACL is still required if the deployment enforces it. Conversely, sending AUTH credentials over a plaintext connection can expose passwords on the network; therefore, use TLS whenever credentials traverse untrusted networks.

## 6. Timeouts, DNS, and Connection Management

Redis connections involve several distinct timeout durations to configure separately:

- **Connect timeout:** Limits the time to establish a TCP/TLS connection to Redis.
- **Command timeout:** Limits how long the client waits for a Redis command to complete.
- **Socket/network timeout:** Depends on the client and infrastructure configuration; affects detection of hung connections.
- **Shutdown timeout:** The time the client waits to close resources when the application stops.

Boot example:

```yaml
spring:
  data:
    redis:
      connect-timeout: 2s
      timeout: 2s
```

Appropriate values depend on network latency, Redis load, and request requirements. Timeouts that are too short cause false failures during spikes; timeouts that are too long keep threads/requests holding resources when Redis loses connectivity. Set timeouts based on measured latency and the request time budget.

`RedisConnectionFactory` manages connection lifecycles according to the client. With Lettuce, a native connection may be shared across normal operations depending on configuration; do not assume every command always opens a new TCP connection. Likewise, do not store a manually obtained `RedisConnection` in a singleton field and reuse it indefinitely. Let templates/repositories manage acquiring and closing connections through the proper abstraction.

If you need to acquire a connection directly for a special operation, close the connection in a `finally` block or use try-with-resources if the API/implementation supports `AutoCloseable`:

```java
try (RedisConnection connection = connectionFactory.getConnection()) {
    connection.ping();
}
```

This snippet only illustrates the lifecycle of a synchronous connection; do not perform this manually for each session request since Spring Session already manages persistence. With Lettuce, closing the connection wrapper releases resources according to the factory's policy and does not necessarily close the shared native socket.

### 6.1. Connection Pooling

Connection pooling can be useful when a workload requires many independent connections, but you do not have to enable pooling just because you use Redis. Lettuce has its own connection and multiplexing model; pooling typically requires extra configuration and dependencies, such as Commons Pool. Before enabling pooling, measure connection count, latency, concurrency, and command characteristics (especially blocking commands).

A pool that is too small causes threads to wait for connections; a pool that is too large increases connection count and load on Redis. Monitor active/idle connections, borrow wait time, timeouts, and server-side connection counts. Only configure pooling once you have supporting metrics or a clear requirement.

## 7. Standalone, Sentinel, and Cluster

`RedisConnectionFactory` can be configured for different deployment topologies:

| Deployment Type | Main Configuration | When Appropriate |
|---|---|---|
| Standalone | Host and port of a single Redis node | Development, testing, or simple deployments with external HA mechanisms |
| Sentinel | Master name and list of Sentinel nodes | When automatic discovery of a new master during Redis Sentinel failover is needed |
| Cluster | List of cluster nodes | When sharding and distributing data across multiple Redis nodes is needed |

Sentinel example in Boot:

```yaml
spring:
  data:
    redis:
      username: spring-session-app
      password: ${REDIS_SESSION_PASSWORD}
      sentinel:
        master: session-master
        nodes:
          - redis-sentinel-1.internal:26379
          - redis-sentinel-2.internal:26379
          - redis-sentinel-3.internal:26379
```

Cluster example:

```yaml
spring:
  data:
    redis:
      username: spring-session-app
      password: ${REDIS_SESSION_PASSWORD}
      cluster:
        nodes:
          - redis-node-1.internal:6379
          - redis-node-2.internal:6379
          - redis-node-3.internal:6379
```

These examples focus on endpoint structure; separate authentication settings for Sentinel or nodes, TLS, topology refresh, and other options may need to be added depending on the deployment. Redis Cluster enforces hash slot rules and restrictions on multi-key operations; confirm that the session keys used by Spring Session are compatible with how the repository implements them. Do not assume all commands or transactions behave identically to standalone mode.

When migrating from standalone to Sentinel/Cluster, all Spring Session instances must have their configurations updated consistently. Do not mix factories pointing to different Redis deployments if they are expected to share sessions.

## 8. Connecting the Factory to Spring Session

When `@EnableRedisHttpSession` is enabled, Spring Session creates a Redis repository and uses the `RedisConnectionFactory` in the Spring context. If the Boot application auto-configures the factory, the repository uses that factory. If the application creates the factory manually, ensure the bean can be injected cleanly without multiple ambiguous candidates.

Minimal configuration example following Boot auto-configuration:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
    // RedisConnectionFactory is provided by Spring Boot from application.yml.
}
```

The application does not need to create a `RedisTemplate` solely for Spring Session to work. The session repository uses the factory via its own built-in integration. `RedisTemplate` can be useful for other application data in Redis, but it should not be used to manually overwrite the session key structure managed by Spring Session.

Across multiple instances:

- Every instance has compatible host, port, username, password, and TLS settings.
- Every instance connects to the same Redis deployment or the same Sentinel/Cluster topology.
- The ACL account has appropriate permissions across all relevant nodes.
- All instances use compatible Spring Session versions and serializers.
- Credential/certificate rotations are rolled out in sync so no subset of instances loses connectivity.

## 9. Verifying Connectivity and Authentication

Do not wait for the first user request to discover that Redis is unreachable. You can verify the configuration using Spring Boot Actuator's health indicator when the appropriate dependency and health contributor are enabled. Health checks should distinguish between Redis being unreachable, authentication failures, and TLS handshake failures.

An integration test can follow these steps:

1. Start the application with the Redis endpoint, credentials, and TLS matching the target environment.
2. Confirm the Spring context creates `RedisConnectionFactory` and the Spring Session repository.
3. Run a simple Redis operation in the test or use the health indicator to verify ping.
4. Create a session via one request, write an attribute, and send a subsequent request with the same cookie.
5. Confirm the session is read back when the request hits another instance.
6. Verify that logs and metrics do not contain passwords or session IDs.
7. Test wrong credentials, an untrusted CA, or a mismatched hostname in a test environment to confirm errors are surfaced clearly.

Example of a manual ping check for tests or protected diagnostic endpoints only:

```java
public String pingRedis(RedisConnectionFactory factory) {
    try (RedisConnection connection = factory.getConnection()) {
        return connection.ping();
    }
}
```

Do not expose diagnostic endpoints to unauthenticated users because they can leak infrastructure details. Public health endpoints should return minimal status information, without exposing hosts, usernames, certificate paths, or internal error details.

## 10. Classifying Connection Errors

| Symptom | Likely Failure Layer | What to Check |
|---|---|---|
| `Connection refused` | TCP or Redis listener | Host, port, running service, firewall, and network policy |
| `UnknownHostException` | DNS | Hostname, internal DNS, service discovery, and search domain |
| Timeout on connect | TCP/TLS or network | Connect timeout, routing, firewall, Redis load, and pool |
| `NOAUTH` / `WRONGPASS` | Authentication | Password, ACL username, secret version, and default user |
| `NOPERM` | Redis ACL | Commands/key patterns required by the Spring Session repository |
| TLS handshake failure | TLS | TLS port, CA trust, certificate expiry, hostname, and protocol |
| Hostname verification failure | Server identity check | Whether the connected host matches the SAN in the certificate |
| Sessions not shared across instances | Application/repository config | Whether instances share the same Redis, prefix, database index, serializer, and credentials |
| High connection count or pool wait | Connection management/load | Pool size, connection leaks, blocking commands, and workload |

Do not handle every Redis error with unbounded retries. Aggressive retries can amplify an incident and overload Redis. Use bounded retries, backoff, and circuit breakers where appropriate, and return clear service errors. For session operations, consider the impact on logins and in-flight requests when the repository is temporarily unavailable.

## 11. Operational Security and Credential Rotation

A Redis session store holds data that can be tied to authenticated identities. Securing Redis is just as important as securing session cookies:

- Place Redis on a private network; do not open public ports without strict requirements and corresponding controls.
- Enable AUTH/ACL, create dedicated users, and restrict permissions to repository needs.
- Use TLS for connections over untrusted networks; verify certificates rather than skipping validation.
- Protect secrets and private keys with a secret manager, file permissions, or appropriate workload identity.
- Never write connection URIs containing passwords to logs, metric labels, or client-facing exceptions.
- Restrict Redis administrative privileges and separate application users from operational users.
- Monitor certificate expiry, password rotations, connection failures, and ACL errors.

When rotating passwords or certificates, use a staged transition process: create the new credential/certificate, update the secret for instances, deploy or reload via supported mechanisms, verify all instances connect successfully, and only then revoke the old credential. Revoking before all instances have updated can leave some instances unable to read/write sessions, causing authentication failures for users.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Declaring two `RedisConnectionFactory` beans without marking a primary | Repository may inject the wrong bean or Spring fails with ambiguous bean | Create only one primary factory or use explicit qualifiers |
| Using the wrong Boot property prefix | Host/password/SSL does not bind as expected | Check Boot version: `spring.data.redis` vs `spring.redis` |
| Enabling TLS while using a plaintext port | Handshake fails or connection closes | Use the assigned TLS endpoint/port |
| Disabling certificate verification | Opens the door to endpoint spoofing | Configure truststore/CA and hostname properly |
| Using an ACL user with insufficient permissions | `NOPERM` errors during Spring Session operations | Check required commands/key patterns and grant least-privilege access |
| Committing passwords directly into YAML | Credential leaked in source control history | Use environment variables or a secret manager |
| Manually acquiring connections without closing them | Resources leaked, pool exhausted, or rising connection counts | Use templates/repositories or close connections properly |
| Configuring an oversized pool | Redis faces excessive connections and higher resource usage | Measure workload and size the pool based on data |
| Instances pointing to different Redis deployments | Sessions are not shared or state becomes inconsistent | Synchronize endpoint, topology, database, and prefix |

## 13. Checklist for Configuring Redis for Spring Session

When introducing Redis as a session store, follow this sequence:

1. Identify the deployment type: standalone, Sentinel, or Cluster; obtain the exact hostname and port from infrastructure.
2. Choose an appropriate client, typically Lettuce via Boot defaults unless there is a reason to pick another client.
3. Configure `RedisConnectionFactory` via Boot properties or create a single factory manually on purpose.
4. Configure AUTH or a dedicated ACL user, grant least-privilege permissions, and retrieve the password from a secret manager.
5. Enable TLS when needed, configure CA trust and hostname verification; use mTLS if infrastructure requires it.
6. Set connect timeout, command timeout, and enable pooling only when data proves it is needed.
7. Wire the factory with `@EnableRedisHttpSession` and verify the repository uses the expected bean.
8. Test ping, session creation/reading, invalid credentials, TLS, and access across multiple instances.
9. Monitor connections, latency, pool metrics, ACL errors, certificate expiry, and secret rotations.

`RedisConnectionFactory` is the bridge between Spring Session and Redis. Properly configuring endpoints, clients, authentication, and TLS enables the repository to store sessions reliably; managing timeouts, ACL permissions, certificates, and connection lifecycles keeps the system operating safely across multiple instances and Redis infrastructure changes.
