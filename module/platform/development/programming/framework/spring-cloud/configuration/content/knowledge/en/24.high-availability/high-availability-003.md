# Multiple URIs in Config Client vs. Multiple Config Data Import Locations

Spring Cloud Config Client has two common ways to connect to multiple Config Servers: declaring a list of URLs in `spring.cloud.config.uri`, or declaring multiple `configserver:` locations in `spring.config.import`. Both can help an application continue fetching configuration when an endpoint fails, but they have different semantics regarding failover, processing order, property source precedence, and error handling.

With `spring.cloud.config.uri`, the client tries the addresses in order until a request succeeds according to the chosen strategy. This approach fits when the URLs are equivalent replicas of the same Config Server. With multiple Config Data imports, locations are processed in declaration order and later imports have higher precedence. This can layer configuration from different sources; if used for identical replicas, you must consider the risk of one source overriding another.

## 1. Two Configuration Approaches and Their Purposes

| Approach | Property | Primary Purpose | Precedence |
|---|---|---|---|
| Config Client URI list | `spring.cloud.config.uri` | Try Config Server endpoints in order to find one that can serve the request | Uses the first successful endpoint per the failover strategy; does not merge property sources from all URIs |
| Multiple Config Data imports | `spring.config.import` | Declare multiple Config Server locations; imports are processed in order and later imports can override earlier ones | Later declared import has higher precedence for the same key |

A helpful rule of thumb:

- **Multiple URIs in `spring.cloud.config.uri`:** multiple fallback addresses for the same configuration source.
- **Multiple `configserver:` locations in `spring.config.import`:** multiple sequential configuration imports, potentially creating layered property sources.

Avoid using multiple imports merely to simulate a replica list without understanding precedence ordering. If the servers are equivalent replicas, a URI list usually better expresses failover intent.

## 2. URI List via `spring.cloud.config.uri`

`spring.cloud.config.uri` accepts a comma-separated list of URLs. Config Client tries URLs in the declared order. By default, `spring.cloud.config.multiple-uri-strategy` is `always`: the client keeps trying the next URL until a configuration fetch succeeds.

Example:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:"
  cloud:
    config:
      uri: "https://config-a.internal:8888,https://config-b.internal:8888"
      multiple-uri-strategy: always
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

Here `configserver:` does not specify a hostname, so the client uses the URIs declared in `spring.cloud.config.uri`. The client prefers `config-a`; if the request fails under the `always` strategy, it tries `config-b`.

This list is not round-robin load balancing. The client tries them sequentially rather than distributing requests evenly across URIs. If `config-a` always succeeds, `config-b` may rarely be used. If you need regular load distribution, use a load balancer or service discovery designed for that purpose.

### Choosing `multiple-uri-strategy`

There are two key options:

| Value | Behavior |
|---|---|
| `always` (default) | Continues trying the next URI when the previous request fails, regardless of error type |
| `connection-timeout-only` | Fails over only when Config Server is down or a connection timeout occurs; response errors such as HTTP 401 or 500 do not cause the client to try the next URI |

Example:

```yaml
spring:
  cloud:
    config:
      uri: "https://config-a.internal:8888,https://config-b.internal:8888"
      multiple-uri-strategy: connection-timeout-only
```

`connection-timeout-only` is useful when you want to distinguish infrastructure failures from configuration or authentication errors. If a server returns 401 due to invalid credentials or 500 due to a processing error, switching to another replica could mask a shared issue. With this strategy, the client stops on that response error instead of trying the next URI.

The Spring Cloud Config documentation notes that 400 errors usually indicate an invalid request, except for 404 which must be evaluated in context. For example, a Config Server using a Git backend that cannot reach the Git server may return 404. Therefore, when diagnosing a 404, check Config Server and backend logs rather than concluding only that the application/profile/label is wrong.

## 3. Multiple `configserver:` Locations in `spring.config.import`

Spring Boot Config Data allows declaring multiple locations in a single `spring.config.import`. Locations are processed in declaration order; later imports have higher precedence when keys collide.

Example:

```yaml
spring:
  application:
    name: order-service
  config:
    import:
      - "configserver:https://config-platform.internal:8888"
      - "configserver:https://config-commerce.internal:8888"
```

In this example, the application imports configuration from two locations. If both provide `checkout.timeout`, the value from the later-processed location can override the earlier location's value. This is configuration layering, not simply picking one replica from a list.

Ordering example:

| Location | `checkout.timeout` | `logging.level.root` |
|---|---:|---|
| `config-platform` (imported first) | `2s` | `INFO` |
| `config-commerce` (imported later) | `5s` | `DEBUG` |
| Effective value after import | `5s` | `DEBUG` |

This pattern fits when Config Servers provide different configuration layers, such as a platform source and a domain/team source. However, ensure layering is intentional, documented, and tested for overlapping keys.

### Error behavior with multiple Config Data imports

When using multiple Config Server locations in `spring.config.import`, `spring.cloud.config.fail-fast` affects error handling:

- When `fail-fast=true`, Config Client fails if the first Config Server call does not succeed.
- When `fail-fast=false`, the client tries the URLs until a call succeeds, regardless of the previous failure reason.
- `spring.cloud.config.multiple-uri-strategy` does not apply to URLs declared directly in `spring.config.import`.

Example explicitly declaring the policy:

```yaml
spring:
  cloud:
    config:
      fail-fast: false
  config:
    import:
      - "configserver:https://config-a.internal:8888"
      - "configserver:https://config-b.internal:8888"
```

Carefully review the configuration intent before choosing this approach: multiple imports are processed in order and later imports have higher precedence; the fail-fast policy controls the response when a call fails. Do not set `multiple-uri-strategy` expecting it to govern individual imports.

If the Config Server source is mandatory, avoid adding the `optional:` prefix just to hide errors. If the source is genuinely optional and the application has a verified fallback, you can use `optional:configserver:` per Config Data rules. Test the case where all locations are unavailable on the exact Spring Boot/Spring Cloud version you are deploying.

## 4. URIs Declared in Import Take Precedence Over `spring.cloud.config.uri`

When `spring.config.import` contains a specific URL, the URL in the import has higher precedence than the `spring.cloud.config.uri` value.

Example:

```yaml
spring:
  cloud:
    config:
      uri: "https://config-a.internal:8888,https://config-b.internal:8888"
  config:
    import: "configserver:https://config-special.internal:8888"
```

In this configuration, the location `configserver:https://config-special.internal:8888` is used for that import. Do not assume the `spring.cloud.config.uri` list remains a fallback for a specific URL embedded in the import.

If you want to use the URI list in `spring.cloud.config.uri` with Config Data, use an import without a hostname:

```yaml
spring:
  config:
    import: "configserver:"
  cloud:
    config:
      uri: "https://config-a.internal:8888,https://config-b.internal:8888"
```

This clearly separates the source location selected by import from the endpoint list managed by Config Client.

## 5. Do Not Confuse Multiple Config Data Requests with Failover

Spring Boot Config Data can call Config Server multiple times during a single startup. First, the client loads configuration with the `default` profile to look for properties that may activate additional profiles. Once active profiles are determined, the client loads configuration for those profiles.

Therefore, logs showing two or more requests to the same Config Server do not necessarily indicate failover to another URI. Inspect the target URL, application, profile, and label of each request.

For example, an application with the `production` profile may perform:

1. A request with the `default` profile.
2. Determination of the `production` profile from the loaded configuration.
3. A subsequent request with the `production` profile.

This is normal Config Data behavior, not a sign that the client has exhausted all replicas.

## 6. Legacy Bootstrap and Config Data

`spring.cloud.config.uri` is used in both the legacy bootstrap model and Config Data, though configuration placement and initialization mechanics differ.

**Legacy bootstrap:**

- Enabled via `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`.
- Typically places the URI list in `bootstrap.yml`/`bootstrap.properties` or passes it via environment/system properties.
- Config Client connects to Config Server during the bootstrap phase to create remote property sources.

Example:

```yaml
# bootstrap.yml
spring:
  cloud:
    config:
      uri: "https://config-a.internal:8888,https://config-b.internal:8888"
      multiple-uri-strategy: always
```

**Config Data:**

- The default mechanism from Spring Boot 2.4 onward.
- Uses `spring.config.import=configserver:`.
- Does not require `bootstrap.yml`.
- Can use `spring.cloud.config.uri` as the URI list when the import omits a hostname, or specify the URL directly inside the import.

Do not enable both mechanisms just to support multiple URIs. Choose one initialization mechanism based on your version and application structure, then test property source loading order.

## 7. Choosing Between URI Failover and Multiple Imports

| Need | Suitable Approach | Why |
|---|---|---|
| Two Config Server replicas serving the same repository and same data | `spring.cloud.config.uri` with a URL list | Client tries the next endpoint when the previous one cannot serve |
| Ordered primary/secondary endpoints | URI list | First endpoint is preferred; subsequent endpoints act as fallbacks |
| Merging platform configuration and domain configuration | Multiple `configserver:` imports | Property sources are loaded in order; later imports can override earlier ones |
| Using a single load-balanced endpoint | One URI pointing to a load balancer | Load balancer picks the replica; client does not manage individual nodes |
| Config Server registered in Eureka/Consul using discovery-first | Discovery-first bootstrap | Client locates service instances via registry; requires proper discovery configuration |

A URI list is a good choice when the endpoints are equivalent. If endpoint B holds different data from endpoint A, failing over from A to B can cause the same application to receive different configuration sets depending on timing. That is a behavioral change, not merely an availability improvement.

## 8. Consistency Across Config Server Replicas

Failover is meaningful only if the servers are interchangeable. Replicas should be uniform in:

- Git repository or configuration backend source.
- Branch, tag, or commit being served.
- Application name, profile, and label resolution.
- Composite repository merging and property source ordering.
- Secret decryption policy and required keys.
- Authentication, authorization, and TLS trust.
- Application version and compatible API behavior.

If `config-a` has fetched a new commit while `config-b` is still serving an old commit, clients may receive different configuration depending on which endpoint succeeds first. Config Client does not compare checksums or pick the newest response across servers; it stops its configuration fetch flow once a request succeeds.

Therefore, you need a way to identify the version being served, such as a commit SHA, label, or release metadata. Before adding a replica to the failover list, verify it is synchronized with the authoritative configuration source.

## 9. Failover Does Not Replace Timeouts and Retries

Multiple URIs do not automatically set appropriate timeouts and do not necessarily resolve every network error. If a request to the first URI hangs for too long, the client must wait for the timeout before trying the next URI.

You can configure:

```yaml
spring:
  cloud:
    config:
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

- `request-connect-timeout`: limits the time to establish a connection.
- `request-read-timeout`: limits the time waiting for a response after connecting.

Retry and failover are also two distinct concepts:

- **URI failover:** trying another endpoint when the current endpoint fails per the strategy.
- **Retry:** reattempting a request, usually against the same endpoint or according to the configured retry mechanism.

If retries are enabled with a high attempt count across multiple URIs, total startup time can grow significantly. Calculate your startup budget from connect timeout, read timeout, number of URIs, retry count, and backoff. Avoid configuring excessive retries to mask a chronically failing Config Server or Git backend.

## 10. Handling Authentication and TLS with Multiple URIs

Every endpoint in the list needs an appropriate authentication method and trust configuration. If one URI uses a different certificate or credential, verify what your Spring Cloud Config version supports.

For HTTP Basic, the Spring Cloud Config documentation states that per-Config Server credentials can currently only be supported by embedding username/password in each URL of `spring.cloud.config.uri`. If using other authentication mechanisms, per-Config Server authorization configuration is not similarly supported.

Illustrative syntax example (do not use real credentials):

```yaml
spring:
  cloud:
    config:
      uri: "https://user-a:REDACTED@config-a.internal:8888,https://user-b:REDACTED@config-b.internal:8888"
```

Do not store real passwords directly in YAML files, Git, or logs. URLs may appear in process arguments, exceptions, or telemetry. Supply credentials through a secret manager and verify the actual authentication mechanism used by the application.

If you declare shared `spring.cloud.config.username` and `spring.cloud.config.password`, these values override the corresponding information in the URI. This can negate having distinct credentials per URL.

With TLS/mTLS, the truststore and client certificate must trust all endpoints that need to be accessed. If a backup endpoint uses a different CA or client identity, check per-server configuration capabilities before deploying; do not disable certificate verification just to make failover work.

## 11. Risks of Using Multiple Imports as Redundant Replicas

Suppose two imports point to two replicas with the same content:

```yaml
spring:
  config:
    import:
      - "configserver:https://config-a.internal:8888"
      - "configserver:https://config-b.internal:8888"
```

If both imports succeed, the later import has higher precedence. While this may produce no difference when the data is completely identical, it still generates extra requests, adds network dependencies, and increases complexity.

If the data differs, overlapping keys can be overridden by the later import. If only one server has synchronized a new commit, the application might receive some keys from the first server and other keys from the second server, depending on property sources and errors on each import. This can produce a business-inconsistent configuration set.

Therefore:

- Use the `spring.cloud.config.uri` list for equivalent replicas.
- Use multiple imports when you genuinely want to compose independent configuration sources.
- If multiple imports act as redundant backups, verify ordering, fail-fast, optionality, and each endpoint's response in a staging test.
- Do not treat a successful startup as proof that two sources are synchronized.

## 12. Observing and Testing Failover

Capture enough metadata to know which endpoint, profile, and label the client used, without logging secrets or the entire Environment.

Track:

- URIs attempted and the final endpoint serving configuration.
- Connect/read timeouts, HTTP status codes, and failover counts.
- Application, profile, label, and commit/version being served.
- Configuration fetch duration at startup.
- Differences between Config Server replicas.
- Authentication, TLS, Git backend, and property source parsing errors.

Basic test matrix:

| Scenario | `uri` + `always` | `uri` + `connection-timeout-only` | Multiple Config Data imports |
|---|---|---|---|
| First URI connection timeout | Tries next URI | Tries next URI | Handled per `fail-fast`; `false` allows trying next URL |
| First URI returns 401 | May try next URI | Does not try next URI | `fail-fast=false` allows trying next URL |
| First URI returns 500 | May try next URI | Does not try next URI | `fail-fast=false` allows trying next URL |
| All sources succeed | Uses response from first successful URI | Uses response from first successful URI | Imports in order; later import has higher precedence |
| Two servers return different content | Client does not reconcile content; successful endpoint is used | Same | Property sources may be combined and later import overrides colliding keys |

For 404 errors, check both Config Server and the Git backend because Config Server may return 404 when the backend cannot access the repository. Confirm actual behavior on your exact release train.

## 13. Staging Test Procedure

A procedure to verify both failover and consistency:

1. Prepare two Config Server replicas with the same repository, branch/label, and security configuration.
2. Call each endpoint directly with the same application/profile/label and verify identical version metadata.
3. Configure the client using `spring.cloud.config.uri` with URI A before URI B.
4. Start the client while both A and B are healthy; confirm A is preferred.
5. Stop A or block connectivity to A in the test environment; confirm the client fails over to B according to `multiple-uri-strategy`.
6. Test 401 and 500 responses to verify the difference between `always` and `connection-timeout-only`.
7. Restore A and check that the client prefers the first URI again.
8. If using multiple Config Data imports, verify property source ordering and colliding keys; intentionally set different values in staging to observe precedence.
9. Check total startup time with realistic timeouts and retries.
10. Confirm logs do not contain credentials, tokens, or secrets.

Do not shut down production Config Servers to test failover. Use a staging environment with dummy data and network/broker/TLS configuration matching production.

## 14. Common Errors

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Client only calls the first URI | First URI succeeds so failover is not needed | Expected behavior; test by making the first URI unavailable in staging |
| Client does not try next URI after receiving 401 | Using `connection-timeout-only` | Check credentials and choose `always` if policy genuinely requires trying next URI on response errors |
| URI in `spring.config.import` is used instead of `spring.cloud.config.uri` list | Specific URL in import has higher precedence | Use `configserver:` without a hostname if you want to use the `uri` list |
| Later import overrides values from earlier import | Config Data processes in order; later import has higher precedence | Order imports deliberately and document keys allowed to override |
| Application sends multiple requests at startup | Config Data loads `default` profile then active profiles; may also have multiple imports/URIs | Inspect profile and URL of each request; do not immediately assume retries |
| Client receives stale configuration on failover | Backup replica has not synchronized repository/label | Synchronize the source and check commit/version before putting the replica in the list |
| Startup hangs when both URIs fail | Accumulated timeouts and retries | Tune connect/read timeouts, retry budget, and startup budget |
| Different authentication per server does not work | Per-server credential configuration is limited | Check HTTP Basic URL credentials and auth support limits for your version |

## 15. High Availability Design Checklist

- [ ] Determined whether URLs are equivalent replicas or independent configuration sources.
- [ ] For replicas, preferred the `spring.cloud.config.uri` list.
- [ ] URIs ordered by priority with clear understanding that this is not round-robin.
- [ ] Selected `multiple-uri-strategy` matching the failure types requiring failover.
- [ ] If using multiple Config Data imports, verified precedence of later imports.
- [ ] Confirmed a specific URL in `spring.config.import` overrides `spring.cloud.config.uri`.
- [ ] Defined `fail-fast`, optionality, and retry policy.
- [ ] Replicas share identical application/profile/label behavior, repository, and commit version.
- [ ] Connect/read timeouts fit the startup budget.
- [ ] Authentication, credentials, TLS, and truststore work across all endpoints.
- [ ] Tested timeout, 401, 500, 404, and Git backend failures.
- [ ] Logs/metrics identify which endpoint and configuration version were used.
- [ ] No credentials or secrets are logged or committed in configuration files.

## 16. Learning Outcomes

After this lesson, learners should be able to:

- Explain the difference between a URI list in `spring.cloud.config.uri` and multiple `configserver:` locations in `spring.config.import`.
- Configure ordered URI failover and choose `multiple-uri-strategy`.
- Analyze the difference between `always` and `connection-timeout-only` when encountering connection errors, 401, or 500.
- Explain why a specific URL in Config Data import has higher precedence than `spring.cloud.config.uri`.
- Understand import ordering and its effect on property source precedence.
- Distinguish failover from layering, retry, load balancing, and discovery-first.
- Design consistency across Config Server replicas.
- Test timeouts, authentication, backend failures, and configuration ordering in staging.

**Self-check:** An application declares `spring.cloud.config.uri` containing `config-a` and `config-b`, while also setting `spring.config.import=configserver:https://config-special`. Identify which URL is used for the import, explain when the client tries a fallback URI, the difference between `always` and `connection-timeout-only`, and why adding a second `configserver:` import can change the final value of an overlapping key.

## References

- [Spring Cloud Config Client — Specifying Multiple URLs for the Config Server](https://docs.spring.io/spring-cloud-config/reference/client.html#specifying-multiple-urls-for-the-config-server)
- [Spring Cloud Config Client — Config Data Import](https://docs.spring.io/spring-cloud-config/reference/client.html#spring-boot-config-data-import)
- [Spring Boot — Externalized Configuration and Import Ordering](https://docs.spring.io/spring-boot/reference/features/external-config.html)
