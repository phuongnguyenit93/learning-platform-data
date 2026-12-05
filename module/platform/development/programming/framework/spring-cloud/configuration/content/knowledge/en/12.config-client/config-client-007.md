# Limiting Connection Time and Response Read Time

Spring Cloud Config Client fetches configuration from Config Server during startup or configuration loading. If the server does not respond, the network connection is slow, or the server-side backend takes long to process, the application may have to wait before reporting an error. Two important time limits that help control this waiting are **connect timeout** and **read timeout**.

Connect timeout limits the time allowed to establish a connection to Config Server. Read timeout limits the time the client waits for response data after the connection has been established. The two values address two different stages of an HTTP request; configuring them properly makes application startup predictable and helps detect connection errors earlier.

## 1. Lifecycle of a Request from Config Client

When an application requests remote configuration, the client performs several main steps:

1. Resolve the Config Server hostname and prepare the connection.
2. Establish a TCP connection, and perform a TLS handshake if using HTTPS.
3. Send the HTTP request containing application, profile, and label information.
4. Wait for Config Server to process the request, read the configuration backend, and build the response.
5. Read the HTTP response and add property sources into the application's Environment.

```mermaid
sequenceDiagram
    participant App as Spring Boot Client
    participant Server as Config Server
    participant Repo as Git / Native backend
    App->>Server: Open TCP/TLS connection
    Note over App,Server: Connect timeout
    App->>Server: HTTP request (application/profile/label)
    Server->>Repo: Read configuration
    Repo-->>Server: Property sources
    Server-->>App: HTTP response
    Note over App,Server: Read timeout while waiting for data
    App->>App: Load configuration into Environment
```

Connect timeout affects the connection establishment step. Read timeout affects the time spent waiting to read the response. If Config Server has received the request but is waiting on the Git backend, the client can hit the read timeout even while the TCP connection remains open.

## 2. What Is Connect Timeout?

Connect timeout is the maximum duration the client waits to establish a connection to Config Server. If the server is not listening, the network route is broken, a firewall blocks the connection, or the endpoint is unreachable, the client stops waiting once this limit is exceeded and reports a connection error.

For example, setting connect timeout to 3,000 milliseconds:

```yaml
spring:
  cloud:
    config:
      request-connect-timeout: 3000
```

In this example, the client waits up to roughly 3 seconds for the connection phase according to the HTTP client mechanism in use. The value is specified in milliseconds.

Connect timeout is useful when:

- Config Server is temporarily down.
- DNS or internal networking has an outage making the endpoint unreachable.
- A firewall, network policy, or service routing blocks the connection.
- Config Server has just started and is not yet ready to accept requests.
- The application needs to bound wait time before trying another endpoint or applying retry.

Connect timeout is not a limit on total application startup time. DNS lookup, proxies, TLS handshakes, or steps before/after opening the socket may have separate timeout mechanisms depending on the HTTP transport. Inspect logs and the actual HTTP client when pinpointing which stage is slow.

## 3. What Is Read Timeout?

Read timeout is the duration the client waits for response data from Config Server after the connection is established and the request has been sent. If the server does not send data within the allowed window, the read operation can terminate with a timeout.

For example, setting read timeout to 8,000 milliseconds:

```yaml
spring:
  cloud:
    config:
      request-read-timeout: 8000
```

The value is specified in milliseconds. Read timeout is suitable for bounding wait time when:

- Config Server takes long to process requests.
- The Git backend has to clone, fetch, or read the repository slowly.
- Native or other backends are slow due to the filesystem or dependent services.
- The network holds the connection open, but the response does not arrive or stops transferring data.
- The server is overloaded and cannot produce the response in the expected time.

Read timeout is typically a limit on the HTTP client's read wait operation, not necessarily an overall deadline for the entire request. How timeout is calculated between data reads can depend on the HTTP library and the Spring Cloud version in use. Do not assume every HTTP transport applies read timeout in the exact same way.

## 4. Distinguishing Connect Timeout and Read Timeout

| Criterion | Connect timeout | Read timeout |
|---|---|---|
| Phase | Establishing a connection to Config Server. | Waiting to read response data after sending the request. |
| Common errors | Connection refused, unable to connect, network connection did not complete. | Slow server processing, slow backend, response not sending data in time. |
| Diagnostic question | Can the client open a connection to the endpoint? | After sending the request, does the client receive data on time? |
| Configuration | `spring.cloud.config.request-connect-timeout` | `spring.cloud.config.request-read-timeout` |
| Unit | Milliseconds | Milliseconds |

Examples:

- If the hostname fails to resolve or the Config Server port is blocked by a firewall, investigate the connection phase and connect timeout.
- If the connection succeeds but Config Server takes 15 seconds to read Git before returning the response, a 5-second read timeout can cause the client to fail before the server finishes.

Mechanically increasing both values can make the application wait longer when failures occur. Identify the slow phase before changing timeouts.

## 5. Configuring Timeouts with the Config Data API

With modern Spring Boot, the Config Data API is the recommended way to declare Config Server. The client can use `spring.config.import` and set both timeouts in the same configuration:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      request-connect-timeout: 3000
      request-read-timeout: 10000
```

In this example:

- `spring.config.import` specifies the Config Server the client needs to access.
- `request-connect-timeout: 3000` caps connection establishment time at about 3 seconds.
- `request-read-timeout: 10000` caps response read wait time at about 10 seconds.

These properties can be passed via environment variables:

```bash
SPRING_CLOUD_CONFIG_REQUEST_CONNECT_TIMEOUT=3000
SPRING_CLOUD_CONFIG_REQUEST_READ_TIMEOUT=10000
```

Spring Boot relaxed binding maps environment variable names to the corresponding properties. This is useful when the same image is deployed across multiple environments that need different timeouts.

If Config Server uses HTTPS, the import URL will use `https://`. In that case, besides timeouts, configure the truststore/certificates and verify TLS. Timeouts will not fix untrusted certificates or certificate hostname mismatches.

## 6. Configuring with the Legacy Bootstrap Mechanism

Some older Spring Cloud applications use the bootstrap context and `spring.cloud.config.uri` instead of Config Data import. Example:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: http://config-server:8888
      request-connect-timeout: 3000
      request-read-timeout: 10000
      fail-fast: true
```

In the bootstrap model, ensure bootstrap is enabled and properties are loaded at the proper phase. Do not arbitrarily mix legacy configuration with the Config Data API because loading order and processing mechanisms can differ.

Both timeout properties serve the same purpose whether the application uses Config Data API or bootstrap. However, exact behavior can depend on the Spring Cloud Config version, the chosen HTTP client, and how the application initializes Config Client. When upgrading the release train, re-check the reference documentation and startup logs to verify that the properties were bound.

## 7. Choosing Appropriate Timeout Values

There is no single set of timeouts suitable for every application. Values should be based on normal Config Server latency, the time the backend needs to return configuration, network characteristics, and the application's startup budget.

An illustrative set of values:

```yaml
spring:
  cloud:
    config:
      request-connect-timeout: 3000
      request-read-timeout: 10000
```

This is only a starting point for experimentation, not a standard value for every system. When choosing values:

1. Measure connection time under normal conditions and under high network load.
2. Measure the time Config Server takes to read the backend and build the response.
3. Determine the maximum startup time allowed by the platform.
4. Reserve budget for retry attempts and intervals between attempts.
5. Set timeouts large enough for valid requests yet small enough to detect outages within an acceptable window.
6. Re-verify per environment, because internal networks, VPNs, service meshes, and backends have different latencies.

Connect timeout is usually shorter than read timeout because opening an internal connection is typically faster than the server retrieving configuration. Even so, actual measurements and system characteristics should be the deciding basis.

## 8. Timeout, Retry, and Fail-Fast

Timeout determines how long a single attempt can wait. Retry determines whether to try again after a call fails. Fail-fast determines whether the application aborts startup when mandatory configuration cannot be fetched.

Example retry configuration for Config Client:

```yaml
spring:
  cloud:
    config:
      request-connect-timeout: 3000
      request-read-timeout: 10000
      retry:
        max-attempts: 5
        initial-interval: 1000
        max-interval: 4000
        multiplier: 1.5
```

The retry properties control the attempt count and increasing backoff intervals. To use retry, the application needs the dependencies and configuration matching the Spring Cloud Config version in use; check the corresponding release documentation before applying.

Total wait time can be much larger than a single connect timeout or read timeout. For example, if one attempt can take up to roughly 3 seconds to connect plus 10 seconds to read the response, five attempts with backoff can noticeably extend startup time. This is only a budget estimate; actual total time also depends on the number of Config Data requests, DNS, TLS, HTTP transport, and how retry is implemented.

Avoid configuring excessive retries combined with overly long timeouts. This combination can make many starting instances wait for a long time, create repeated load on an unhealthy Config Server, and prolong recovery time.

With Config Data API, `optional:configserver:` allows the application to continue starting up when Config Server is unreachable. Use it only when the application can operate safely with the remaining configuration sources. If centralized configuration is mandatory, use an import without the `optional:` prefix so configuration retrieval errors are caught during startup. With the legacy bootstrap mechanism, `spring.cloud.config.fail-fast` controls early failure behavior when configuration cannot be retrieved.

## 9. Distinguishing Client-Side Timeouts from Server-Side Timeouts

Config Client and Config Server have timeouts at different stages. Do not confuse these two groups:

| Property | Where configured | Scope |
|---|---|---|
| `spring.cloud.config.request-connect-timeout` | Config Client | Time to establish the HTTP connection from client to Config Server. |
| `spring.cloud.config.request-read-timeout` | Config Client | Time the client waits to read the HTTP response from Config Server. |
| `spring.cloud.config.server.git.timeout` | Config Server | Timeout for Git backend operations per server configuration. |

For example: the client sets a 5-second read timeout, while Config Server needs 8 seconds to read the Git repository. The client may terminate the request before the server returns a response. Increasing the server-side Git timeout does not make the client wait longer; timeout budgets on both sides must be tuned compatibly.

Conversely, if the Git backend has a 3-second timeout while the client read timeout is 30 seconds, the request may fail due to the backend before the client's wait time expires. When investigating, cross-reference logs and timeouts across each component.

## 10. Diagnosing Timeout Errors

When Config Client fails to fetch configuration, classify the error by stage:

| Symptom | Problem category | What to check |
|---|---|---|
| `Connection refused` | Connection | Is Config Server running, is the port right, and do service routing/firewalls allow it? |
| `Connect timed out` | Connection | DNS, routing, network policy, proxy, and connect timeout. |
| `UnknownHostException` | DNS | Hostname, DNS inside container/pod, and service discovery. |
| `SocketTimeoutException: Read timed out` | Reading response | Server processing time, Git/backend, system load, and read timeout. |
| `SSLHandshakeException` | TLS | Certificates, truststore, hostname, and TLS config; increasing timeouts does not fix certificate validation errors. |
| HTTP `401` or `403` | Authentication/authorization | Credentials and Config Server access permissions. |
| HTTP `5xx` | Server/backend | Config Server logs, Git/native repository, server-side timeouts, and root exception. |

Inspection workflow:

1. Verify Config Server URL, application, profile, and label.
2. Call the health endpoint or configuration endpoint from the client's exact network environment.
3. Measure connection time and response wait time separately.
4. Check client logs to see whether the error happened before sending the request or while reading the response.
5. Correlate timestamps with Config Server and backend logs to find the slow step.
6. Verify whether timeout, retry, and fail-fast fit within the startup budget.
7. Adjust one value at a time with evidence, then re-measure instead of raising all limits simultaneously.

You can use `curl` for a quick endpoint check from an environment similar to the client:

```bash
curl -v --connect-timeout 3 --max-time 13 \
  http://config-server:8888/orders-service/prod/main
```

In this command, `--connect-timeout` caps the connection phase and `--max-time` caps the total curl operation time. `--max-time` is not directly equivalent to Spring Cloud Config Client's read timeout, but it is useful for measuring the total duration of a request from a test environment.

## 11. Monitoring and Testing Timeouts

Timeouts should be tested under both normal conditions and controlled failure scenarios. Some scenarios that can be simulated in a test environment:

- Config Server stopped or port blocked to test connect timeout.
- Server accepts the request but delays the response to test read timeout.
- Slow Git backend response to measure impact on response read time.
- Unresolvable DNS or pointing to an invalid endpoint.
- Untrusted TLS certificate to confirm TLS errors are classified properly and not mistaken for timeouts.
- Config Server recovering after a disruption to test retry and startup duration.

Metrics to record:

- Time to connect to Config Server.
- Time from sending the request to the first response byte.
- Time to complete the request.
- Retry count and total backoff duration.
- Startup success/failure rate when Config Server is unavailable.
- Number of concurrent requests hitting Config Server after the system recovers.

If many instances start up at the same time, simultaneous retries can create a large load spike on Config Server. Consider jittered intervals or retry policies supported in your version, and cap retry attempts to avoid adding pressure while the server is recovering.

## 12. Summary

- Connect timeout limits the time to establish a connection from Config Client to Config Server.
- Read timeout limits the time the client waits to read response data after sending a request.
- Use `spring.cloud.config.request-connect-timeout` and `spring.cloud.config.request-read-timeout`; values are declared in milliseconds.
- Config Data API uses `spring.config.import`; legacy applications may use `spring.cloud.config.uri` in the bootstrap context.
- Timeout, retry, and fail-fast are three distinct mechanisms; coordinate them so the startup budget is not exceeded.
- Client-side timeouts differ from Git/backend timeouts on Config Server; check both when requests are slow.
- Classify DNS, connection, response read, TLS, authentication, and backend errors before changing timeouts.
- Measure actual latency and test when the server/backend is slow to pick suitable limits for each environment.
