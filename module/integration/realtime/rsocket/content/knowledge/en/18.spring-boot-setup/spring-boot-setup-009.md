# Managing Environment Configuration, Service Addresses, and Secrets

RSocket applications commonly run across multiple environments such as local machines, testing, staging, and production. Each environment may use different server addresses, ports, transports, timeouts, resource limits, and authentication credentials. Hardcoding these values in source code or scattering them across services leads to misconfigured deployments and risks exposing secrets.

Spring Boot provides externalized configuration to separate configuration from code. Applications read values from `application.yml`, profiles, environment variables, system properties, command-line arguments, or external configuration sources. `@ConfigurationProperties` groups related settings into a typed Java model that can be checked and validated at startup. For RSocket, this enables consistent management of TCP/WebSocket addresses, server settings, downstream service endpoints, timeouts, and payload limits.

## 1. Why Separate Configuration from Source Code?

A realtime application may hold many connections and streams open for long periods. Changing a server address or credential is normally a deployment/operational task rather than a business logic change. Separating configuration lets you:

- Reuse the exact same build artifact across multiple environments by changing only configuration values.
- Update service addresses without modifying and rebuilding source code.
- Manage TCP or WebSocket transport settings per environment.
- Set timeouts, payload limits, and concurrency according to infrastructure capacity.
- Store credentials in a secret store or protected source.
- Validate configuration early so the application fails fast at startup if an endpoint is invalid or a required field is missing.
- Review and audit configuration changes without reading through business logic diffs.

For example, the same `device-gateway` service can run locally on `localhost:7000`, in staging using internal DNS, and in production using a cluster service address. The `devices.status` handler and `DeviceService` do not need to know which address is being used.

## 2. Spring Boot Configuration Sources

Spring Boot aggregates configuration from multiple sources. These sources have a precedence order; values from higher-precedence sources override values from lower-precedence ones. In operations, commonly used sources include:

| Source | Example | Use Case |
|---|---|---|
| Default file | `application.yml` | Common, non-sensitive defaults |
| Profile-specific file | `application-prod.yml` | Production-specific values |
| External config file | `config/` directory or imported file | Configuration managed by deployment environment |
| Environment variable | `APP_RSOCKET_REMOTE_HOST` | Containers, Kubernetes, CI/CD |
| System property | `-Dapp.rsocket.remote.port=7001` | JVM arguments |
| Command-line argument | `--app.rsocket.remote.port=7001` | Runtime overrides |
| Config tree / secret mount | Files in `/run/secrets/` | Injecting secrets into containers from a secret manager |

A useful operational rule is to place safe, non-sensitive defaults in `application.yml`, environment-specific overrides in profiles or external sources, and credentials in a secret store or secret mount. Never store tokens, passwords, or private keys in configuration files committed to a repository.

Configuration sources can override one another. Therefore, when an endpoint behaves unexpectedly, inspect the active profile and higher-precedence overrides such as environment variables, JVM arguments, or command-line flags. Never assume the value in `application.yml` is always the effective value.

## 3. Using Profiles for Local, Test, Staging, and Production

Profiles allow selecting a group of settings per environment. For example, `application.yml` holds defaults:

```yaml
spring:
  application:
    name: device-gateway

app:
  rsocket:
    remote:
      transport: tcp
      host: localhost
      port: 7001
      connect-timeout: 3s
    limits:
      max-command-bytes: 262144
      max-concurrent-streams: 100
```

`application-local.yml` can keep the local machine endpoint:

```yaml
app:
  rsocket:
    remote:
      host: localhost
      port: 7001
```

`application-prod.yml` can specify the production service DNS:

```yaml
app:
  rsocket:
    remote:
      host: rsocket-gateway.production.svc.cluster.local
      port: 7000
      connect-timeout: 2s
    limits:
      max-command-bytes: 131072
      max-concurrent-streams: 500
```

Activate a profile via environment variable:

```powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
java -jar device-gateway.jar
```

Or pass it at launch:

```bash
java -jar device-gateway.jar --spring.profiles.active=staging
```

A profile only selects configuration. It does not automatically provision the network environment, DNS, or credentials. A production endpoint only works when the deployment supplies the network routing and access permissions.

## 4. Managing RSocket Server Addresses

Which address to configure depends on the application's role.

**Server listener** is the address/port the process binds to accept incoming connections. For TCP, for example:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
```

For WebSocket, the server is typically exposed through the web server and a mapping path:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket

server:
  port: 8080
```

These two snippets represent two transport options, not two servers automatically running on the same port. Choose the right transport and verify your Spring Boot version and web stack.

**Remote endpoint** is the address a client uses to connect to a server. This is separate configuration for outbound callers, such as `app.rsocket.remote.host` and `app.rsocket.remote.port`. Do not confuse the bind address with the target address clients call. In containers, a server may bind `0.0.0.0` to listen across interfaces; clients typically connect via DNS/service name rather than targeting `0.0.0.0`.

In Kubernetes or platforms with service discovery, use stable service DNS names instead of individual pod IPs. Pods may be replaced or change IPs during rollouts; service names let clients continue using the same logical endpoint.

## 5. Configuring Remote Addresses with `@ConfigurationProperties`

Avoid scattering `System.getenv()` calls across services. Group related settings into a strongly typed properties class.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.rsocket.remote")
public record RSocketRemoteProperties(
    @NotNull Transport transport,
    @NotBlank String host,
    @Min(1) @Max(65535) int port,
    Duration connectTimeout,
    URI websocketUri
) {
    public enum Transport {
        TCP,
        WEBSOCKET
    }
}
```

Register properties with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(RSocketRemoteProperties.class)` on a configuration class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class DeviceGatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(DeviceGatewayApplication.class, args);
    }
}
```

Validation rejects missing hosts, invalid transports, or out-of-range ports immediately at startup. If the transport is WebSocket, you can add a conditional check requiring `websocketUri` using a custom validator or split properties by transport. Never let configuration errors surface only when the first request arrives.

`Duration` fields are bound by Spring Boot from readable strings like `3s`, `500ms`, or `1m`. Use explicit units and clear bounds rather than unitless integers for timeouts.

## 6. Building an RSocket Client from Configuration

Services or factories creating clients should inject properties through constructors. The example below returns `Mono<RSocketRequester>` so connection setup remains asynchronous:

```java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class RemoteRSocketConnector {
    private final RSocketRemoteProperties properties;

    public RemoteRSocketConnector(RSocketRemoteProperties properties) {
        this.properties = properties;
    }

    public Mono<RSocketRequester> connect() {
        RSocketRequester.Builder builder = RSocketRequester.builder();

        return switch (properties.transport()) {
            case TCP -> builder.connectTcp(
                properties.host(), properties.port());
            case WEBSOCKET -> builder.connectWebSocket(
                properties.websocketUri());
        };
    }
}
```

The example demonstrates selecting a transport based on configuration. With WebSocket, `websocketUri` must be a complete URI such as `ws://host:port/rsocket` or `wss://host/rsocket`, matching how the deployment exposes the endpoint. With TCP, separate host and port are used. If the application uses TLS, credentials, or setup metadata, add the appropriate security configuration and mechanisms; never embed tokens into URIs.

In real applications, do not call `connect()` for every request. A connection management component should create the connection, monitor `onClose()`, reconnect per policy, and dispose on application shutdown. When multiple callers need the connection, share it under a lifecycle owner instead of having each caller open its own socket.

## 7. Environment Variables and Relaxed Binding

Spring Boot supports relaxed binding between property names and environment variables. The standard rule is uppercase letters, replacing dots with underscores and removing hyphens.

| Property | Environment variable |
|---|---|
| `app.rsocket.remote.host` | `APP_RSOCKET_REMOTE_HOST` |
| `app.rsocket.remote.port` | `APP_RSOCKET_REMOTE_PORT` |
| `app.rsocket.remote.connect-timeout` | `APP_RSOCKET_REMOTE_CONNECTTIMEOUT` |
| `app.rsocket.limits.max-command-bytes` | `APP_RSOCKET_LIMITS_MAXCOMMANDBYTES` |
| `spring.rsocket.server.port` | `SPRING_RSOCKET_SERVER_PORT` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |

PowerShell example:

```powershell
$env:APP_RSOCKET_REMOTE_HOST = "rsocket-gateway.internal"
$env:APP_RSOCKET_REMOTE_PORT = "7000"
$env:APP_RSOCKET_REMOTE_CONNECTTIMEOUT = "2s"
$env:SPRING_PROFILES_ACTIVE = "staging"
```

Bash example:

```bash
export APP_RSOCKET_REMOTE_HOST=rsocket-gateway.internal
export APP_RSOCKET_REMOTE_PORT=7000
export APP_RSOCKET_REMOTE_CONNECTTIMEOUT=2s
export SPRING_PROFILES_ACTIVE=staging
```

Environment variable names must follow Spring Boot's binding rules; do not add extra underscores where hyphens were removed. When unsure, verify binding in configuration tests or the documentation of your project's Spring Boot version.

## 8. Supplying Secrets to the Application

Secrets are sensitive values requiring protection, such as:

- Passwords or tokens used to authenticate RSocket peers.
- Private keys, certificates, or external system credentials.
- API keys for payment providers, message brokers, or devices.
- Encryption keys or token-signing secrets.

Never place real secrets in `application.yml`, `application-prod.yml`, Dockerfiles, committed `.env` files, or source code. Never put secrets in URLs, routes, business DTOs, or logs. Use your platform's secret manager, controlled Kubernetes Secret mounts, Docker Secrets, or an equivalent secret management system.

For simple environments, environment variables can inject secrets:

```yaml
app:
  rsocket:
    auth:
      token: ${RSOCKET_AUTH_TOKEN}
```

Do not provide a default token in the placeholder. If a credential is required and missing, the application should fail fast instead of silently falling back to an empty string or development value.

PowerShell example for a local run:

```powershell
$env:RSOCKET_AUTH_TOKEN = "<secret-provided-outside-source-control>"
java -jar device-gateway.jar
```

In production, prefer a secret manager or platform secret injection mechanism. Environment variables can be exposed through process listings, dumps, or admin tools if access permissions are not strictly restricted.

## 9. Using Config Trees for File-Mounted Secrets

Spring Boot supports config trees to read each file in a directory as a property. This fits well when platforms mount secrets as files inside containers.

Example layout:

```text
/run/secrets/
└── app.rsocket.auth.token
```

The `app.rsocket.auth.token` file holds the token provisioned by the secret manager or platform. Declare the import:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
```

The filename becomes the property name, so the file's contents bind to `app.rsocket.auth.token`. If the secret is mandatory, omit `optional:` so the application refuses to start if the directory or secret file is absent. File and directory read permissions must be restricted to the application's runtime user.

A config tree only loads values; it does not generate, encrypt, or rotate secrets. Provisioning, updating, and revoking secrets remain the responsibility of the secret manager or deployment platform.

## 10. Binding Secrets Safely into Configuration

You can bind tokens into a dedicated properties class:

```java
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.rsocket.auth")
public record RSocketAuthProperties(
    @NotBlank String token
) {}
```

Register the class via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Only the authentication service should receive the secret dependency; avoid passing tokens through layers that do not need them.

When constructing setup metadata or authentication headers, follow the format agreed upon between peers and protect the transport with TLS as needed. Never write tokens to logs, exception messages, metric labels, or trace baggage. Never return secrets in response DTOs or expose them via management endpoints.

Actuator endpoints can expose environment or configuration details depending on the endpoint and settings. Restrict access, never expose sensitive endpoints on public networks, and configure proper masking. Masking does not substitute for avoiding storing secrets in insecure places.

## 11. Rotating Credentials and Updating Endpoints

Secrets have a lifecycle: issued, used, rotated, revoked, and expired. With long-lived RSocket connections, updating a token in the secret store does not automatically update an already-established connection. Define how clients adopt new credentials.

A rotation workflow may include:

1. Issue a new credential in the secret manager.
2. Update the instance's secret mount or configuration source.
3. Open a new connection with the new credential while the old credential remains valid if overlap is permitted.
4. Verify the new connection works and shift requests to the new connection.
5. Drain and dispose the old connection.
6. Revoke the old credential once instances have cut over.

In an emergency revocation, existing connections may need to be closed immediately, forcing re-authentication. Never log old or new credentials during investigation.

Changing a remote address requires a similar policy: connect to the new endpoint, verify health/handshake, shift traffic, and close the old connection. Do not update DNS or config and assume open TCP connections will automatically migrate to the new address.

## 12. Timeouts, Limits, and Safe Configuration

Not only addresses and secrets need externalization. Operational limits should also be configured per environment:

```yaml
app:
  rsocket:
    limits:
      max-command-bytes: 262144
      max-metadata-bytes: 16384
      max-concurrent-streams: 200
      connect-timeout: 3s
      request-timeout: 5s
```

These values are examples, not universal defaults. Validate positive limits, choose timeouts based on target latency, and scope payload limits per route. Do not raise max payload limits solely to work around sending oversized data; consider application-level streaming or chunking.

A safe configuration should include:

- Connect, request, and stream timeouts tailored to each interaction type.
- Size limits for frames, payloads, metadata, and decompressed data.
- Limits on connections, streams, concurrency, and queues.
- TLS and authentication when communicating across untrusted networks.
- Stable DNS/service discovery rather than ephemeral IP addresses.
- Secrets with no defaults and never logged.
- Startup configuration validation.

## 13. Common Configuration Mistakes

- Hardcoding `localhost` in production; inside containers, `localhost` refers to the container itself.
- Using a pod IP instead of a stable DNS/service name.
- Mistaking `0.0.0.0` for an address clients can connect to.
- Putting tokens in `application-prod.yml` or committing `.env` files.
- Reusing the same credentials across local, staging, and production.
- Setting default secrets in placeholders, letting the app boot with insecure credentials.
- Not knowing which environment variable is overriding a profile config.
- Rotating a secret without recreating or re-authenticating long-lived connections.
- Changing an endpoint while continuing to send requests over an old connection.
- Using `server.shutdown: graceful` and assuming it automatically drains custom-built RSocket TCP listeners.
- Skipping startup validation for ports, timeouts, or payload limits.
- Exposing Actuator environment/config endpoints without access control.

## 14. Testing and Observing Configuration

Configuration tests should cover:

1. Local/staging/production profiles load their respective endpoints.
2. Environment variables override file values according to binding rules.
3. Out-of-range ports or blank hosts cause startup failure.
4. Missing required secrets fail startup clearly.
5. Config trees read secret files properly without requiring secrets in the source tree.
6. The client chooses TCP or WebSocket according to the transport property.
7. WebSocket addresses have valid schemes and paths.
8. Rotation opens a new connection, shifts traffic, and closes the old connection.
9. Invalid endpoints or unresolvable DNS emit observable errors without logging secrets.

You can use `ApplicationContextRunner` or `@SpringBootTest` to verify `@ConfigurationProperties` binding and validation. Tests must not rely on production secrets; use dummy values in test environments. Real connection tests can target a local RSocket server or test container with isolated endpoints.

In operations, monitor the active profile, sanitized endpoint (without credentials), transport, connection duration, reconnect counts, DNS/TLS/authentication errors, and credential rotation timestamps. Never log raw tokens or dump the full environment. If configuration must be displayed, display only non-sensitive fields behind strict access controls.

## 15. Design Rules

1. Keep common, non-sensitive values in `application.yml`; use profiles and external sources per environment.
2. Use `@ConfigurationProperties` to group typed configuration and validate it at startup.
3. Separate the server bind address from the remote endpoint clients connect to.
4. Use stable DNS/service names; avoid hardcoding instance or pod IPs.
5. Select TCP/WebSocket via transport properties and configure the matching endpoint settings.
6. Store tokens, passwords, and private keys in secret managers, secret mounts, or protected injection sources.
7. Omit defaults on required secrets; fail fast when credentials are missing.
8. Never log secrets or expose them via unprotected Actuator endpoints.
9. Maintain a credential rotation and endpoint cutover procedure for long-lived connections.
10. Test profiles, overrides, validation, connections, and rotation in production-like environments.

Externalized configuration lets a Spring Boot RSocket application run the same codebase across environments, while `@ConfigurationProperties` establishes a clear boundary between configuration and business logic. When service addresses are managed via DNS/profiles, secrets come from secure sources, and credentials follow a rotation workflow, realtime systems can move across deployment environments without altering business code or leaking sensitive information.
