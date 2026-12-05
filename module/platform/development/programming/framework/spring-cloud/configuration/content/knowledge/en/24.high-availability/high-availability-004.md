# Failing Over on Timeout vs. Permission or Configuration Errors

A Config Client can be configured with multiple Spring Cloud Config Server addresses so it can continue starting up when one server is unreachable. However, not every error should cause the client to switch to the next server. A timeout while establishing a connection usually indicates the current server is unavailable; HTTP 401/403 usually indicates invalid identity or permissions; HTTP 404 usually indicates the application, profile, label, or configuration resource does not exist. Failing over on every error can mask configuration bugs and cause instances to receive inconsistent data.

Spring Cloud Config Client provides `spring.cloud.config.multiple-uri-strategy` to choose the behavior when multiple Config Server URIs are configured. `ALWAYS` allows trying the next URL when a request to the current URL fails. `CONNECTION_TIMEOUT_ONLY` switches URLs only when the connection times out. This strategy helps distinguish unreachable servers from meaningful HTTP responses.

## Learning Objectives

After this lesson, you will be able to:

- Configure multiple Config Server URIs for a Config Client.
- Distinguish connection timeout, read timeout, connection refused, and HTTP errors.
- Choose `ALWAYS` or `CONNECTION_TIMEOUT_ONLY` based on your failover policy.
- Understand why 401/403/404 usually require fixing configuration rather than switching servers.
- Combine failover with retry, timeout, and fail-fast without unexpectedly prolonging startup.
- Ensure Config Server replicas serve the same revision and access policies.
- Test failover with fault injection and observe the outcome on the client.

## 1. Why Classify Errors Before Failing Over?

Suppose the `catalog-service` application is configured with two Config Servers:

- `config-a.internal`: primary server in the deployment zone.
- `config-b.internal`: backup server in another zone.

If `config-a` does not respond due to a network disruption, failing over to `config-b` lets the application keep fetching configuration. But if `config-a` returns HTTP 403 because the client's token lacks permissions, `config-b` may return the same error because both servers share the same policy. Switching servers only increases wait time and makes the root cause harder to spot.

Another scenario: `config-a` returns HTTP 404 because the request uses the wrong profile or label. If `config-b` has stale data or a different repository structure, the client might start up with different configuration instead of reporting that the request was invalid.

Therefore, failover must answer two questions:

1. Does the error mean the current server cannot serve the request, or that the request/credentials themselves are wrong?
2. Does the next server have the same data, access permissions, and ability to serve that application/profile/label?

## 2. Multiple Config Server URIs

In Config Client configuration using `spring.cloud.config.uri`, you can declare a comma-separated list of URLs:

```yaml
spring:
  application:
    name: catalog-service
  cloud:
    config:
      uri: https://config-a.internal:8888,https://config-b.internal:8888
      multiple-uri-strategy: CONNECTION_TIMEOUT_ONLY
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

The client tries the URIs according to the mechanism of the Spring Cloud Config version in use. `request-connect-timeout` limits the time to establish a connection; `request-read-timeout` limits the time waiting for a response after the connection is established. These two timeouts have different implications for failover decisions.

A URI list is not automatically equivalent to load balancing across every request. In sequential failover, the client uses URLs in order and switches to another URL when an error satisfies the chosen strategy. If you need regular load distribution across multiple Config Servers, use a load balancer or service discovery per your deployed architecture.

Property names and multi-URI selection mechanics can depend on the version/release train. Check your project version's configuration, especially when migrating from the legacy bootstrap context to Config Data import.

### Note when using Config Data import

The `spring.cloud.config.uri` example above describes how to configure a Config Client URL list in mechanisms that support this property. With modern Config Data, the Config Server address is typically declared directly in `spring.config.import`:

```yaml
spring:
  config:
    import: "configserver:https://config-a.internal:8888"
```

Do not blindly convert a URI list example into multiple standalone `configserver:` entries and assume they definitely form a failover group. Multiple imports can be processed as multiple Config Data sources participating in precedence, unlike a backup endpoint list. How multiple servers are declared for Config Data and the level of `multiple-uri-strategy` support must be confirmed for your exact release train; test by forcing the first endpoint to time out and observing which URI is actually called.

## 3. Two `multiple-uri-strategy` Options

`spring.cloud.config.multiple-uri-strategy` controls when Config Client tries the next URI in the list.

| Strategy | Behavior | When Suitable |
|---|---|---|
| `ALWAYS` | Tries the next URI when the request to the current URI fails, covering many connection or HTTP errors. | Endpoints are equivalent replicas, policy allows failing over on server errors, and the system has separate detection for configuration mistakes. |
| `CONNECTION_TIMEOUT_ONLY` | Switches to the next URI only when connecting to the current URI times out. | Want to avoid masking HTTP errors like 401, 403, or 404, failing over only when a connection cannot be established in time. |

Example selecting failover only on connect timeout:

```yaml
spring:
  cloud:
    config:
      multiple-uri-strategy: CONNECTION_TIMEOUT_ONLY
```

Example allowing fallback to the next URI on a broader set of errors:

```yaml
spring:
  cloud:
    config:
      multiple-uri-strategy: ALWAYS
```

Do not choose `ALWAYS` merely to make the system "keep running anyway." When failures stem from tokens, TLS trust, wrong profiles, or missing data, fallback can turn a clear error into a startup that succeeds with different data.

## 4. Connection Timeout vs. Read Timeout

A request to Config Server has two key network phases:

1. Establishing the TCP/TLS connection to the server.
2. Sending the request and waiting for the server to process and return a response.

`request-connect-timeout` bounds the first phase. `request-read-timeout` bounds the wait time for response data. If the connection succeeded but the server takes too long to process, that is a read timeout, not a connection timeout.

```text
Config Client                    Config Server
     |                                  |
     |------ TCP/TLS connect ---------->|  connect timeout applies here
     |                                  |
     |------ HTTP request ------------->|
     |                                  |  process request
     |<----- HTTP response -------------|  read timeout applies while waiting
```

With `CONNECTION_TIMEOUT_ONLY`, a read timeout is not a failover condition as the strategy name indicates. If the server accepts the connection but hangs while reading Git or querying the backend, the client may hit the read timeout without trying the next URL. If you want failover on read timeouts or broader errors, evaluate `ALWAYS` and the impact of masking application errors.

Connection refused and DNS resolution failures also differ from timeouts. They can fail immediately without waiting out the connect timeout. Do not assume `CONNECTION_TIMEOUT_ONLY` handles every unreachable-server case; test actual behavior with your HTTP client and Spring Cloud version.

## 5. Classifying HTTP Errors

When Config Server returns an HTTP response, the client has already connected and received a reply. The status code usually provides clues about whether to try another URL.

| Error | Common Meaning | Direction to Handle |
|---|---|---|
| `401 Unauthorized` | Missing or invalid authentication credentials | Check tokens, username/password, issuer, audience, and credential rotation. |
| `403 Forbidden` | Authenticated identity lacks permissions | Check roles, scopes, ACLs, and policies on Config Server/backend. |
| `404 Not Found` | Application, profile, label, or endpoint does not exist | Check `spring.application.name`, active profiles, label, and URL. |
| `400 Bad Request` | Invalid request or malformed parameters | Check encoding, profile/label names, and request format. |
| `429 Too Many Requests` | Server or gateway is rate limiting traffic | Check rate limits and backoff; do not add load with aggressive retries. |
| `5xx` | Internal Config Server error or server-side dependency failure | Check server logs, Git/Vault backend, broker, or related database. |

Under `CONNECTION_TIMEOUT_ONLY`, HTTP statuses are not connection timeouts and therefore are not grounds for switching URIs. With `ALWAYS`, the client can try the next URI when a request fails; that helps if the first server truly failed, yet it can also mask 401/403/404 if a later server returns a successful response.

A 404 response does not always mean the entire Config Server is broken. Perhaps only a single application/profile/label is missing. Do not fail over to a backup server if that server holds different data and makes the request appear to succeed.

## 6. Failover Decision Matrix

The matrix below describes how the two strategies distinguish common failures. The final outcome still depends on the exception types thrown by the HTTP client and Spring Cloud version.

| Scenario | `CONNECTION_TIMEOUT_ONLY` | `ALWAYS` | Operational Recommendation |
|---|---|---|---|
| TCP connect timeout | Tries next URI | Tries next URI | Reasonable failover if the backup server is equivalent. |
| Read timeout | Does not switch solely on read timeout | May try next URI | Investigate slow server/backend; set sensible read timeouts. |
| Connection refused | Not guaranteed since it is not a timeout | May try next URI | Check process, port, firewall, and readiness. |
| DNS resolution failure | Not guaranteed to be a timeout | May try next URI | Fix DNS/service discovery; do not treat as an auth failure. |
| HTTP 401 | Does not switch | May switch | Fix credentials; avoid fallback masking auth errors. |
| HTTP 403 | Does not switch | May switch | Fix policy/role/ACL. |
| HTTP 404 | Does not switch | May switch | Fix application/profile/label or sync repository. |
| HTTP 5xx | Does not switch solely on 5xx status | May switch | Verify the next replica shares the same backend/revision. |

If the chosen strategy does not permit failover, the client handles the failure according to the configured retry/fail-fast/optional import rules. Do not interpret "does not switch servers" as "the application always halts"; startup policy is a separate control layer.

## 7. Why Not Use Failover to Work Around Permission Errors?

Suppose `config-a` returns 403 because a token only has permission to read `catalog-service/dev`, while the application requests the `prod` profile. If `config-b` has a broader policy and returns the configuration successfully, `ALWAYS` can allow the client to start up without surfacing the permission error.

This creates three risks:

- **Permission drift across replicas:** two Config Servers do not enforce the same policy or use the same backend access identity.
- **Configuration drift:** the backup server may serve a different revision or profile.
- **Difficult auditing:** a permission error on the first server is hidden by a successful response from a subsequent server.

Synchronize security configuration, secrets, truststores, policies, and Git/Vault permissions across replicas. If one replica returns 403 while another returns 200, that is a deployment defect to fix, not normal failover behavior.

## 8. Why Not Use Failover to Work Around Wrong Application/Profile/Label?

Config Server derives context from `spring.application.name`, active profiles, and label. If one of these is wrong, every properly configured replica should return a similar error.

Example:

```yaml
spring:
  application:
    name: catalog-service
  cloud:
    config:
      label: release-2026-11
```

If the Git repository only has the `release-2026-10` label, the missing-label error must be fixed in the release process. Switching servers does not help if all servers read the same repository. If a backup server holds an older label and returns a response, the application may receive configuration for the wrong release.

The proper workflow is to verify the Environment endpoint with the exact application/profile/label before rolling out clients. If labels were created per replica or repositories are out of sync, fix backend consistency.

## 9. Retry vs. Failover

Retry means reattempting a request after a waiting period. Failover means switching to another server. The two mechanisms solve different problems:

| Mechanism | Purpose | Example |
|---|---|---|
| Retry | Give a transient error on the same endpoint a chance to recover | Git backend or Config Server briefly overloaded. |
| Failover | Switch endpoints when the current server cannot serve per policy | Zone A Config Server loses connectivity. |
| Fail-fast | Decide whether the application halts startup when configuration cannot be fetched | Production cannot run with missing configuration. |
| Optional import | Allow skipping an unavailable Config Data source | Local development can run with default configuration. |

Do not combine large retry counts with many URIs and long timeouts. Total startup time can multiply by the number of attempts, number of URIs, and wait time per request.

Example retry configuration in Config Client modes supporting Spring Retry:

```yaml
spring:
  cloud:
    config:
      retry:
        max-attempts: 4
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
```

Retry properties and required dependencies depend on whether the application uses legacy bootstrap or Config Data import and on the Spring Cloud version. Verify which requests retry applies to and the ordering between retry and failover rather than assuming a fixed order.

## 10. Fail-Fast and Optional Config Data Import

These two options control startup behavior when configuration cannot be retrieved:

```yaml
spring:
  config:
    import: "configserver:https://config-a.internal:8888"
```

An import without `optional:` represents a mandatory configuration source in Config Data. If configuration cannot be fetched, the application may fail to start. In local environments, skipping the source can be allowed:

```yaml
spring:
  config:
    import: "optional:configserver:https://config-a.internal:8888"
```

With legacy bootstrap, `spring.cloud.config.fail-fast` controls startup failure when Config Server cannot be reached. With Config Data import, the `optional:` prefix is the key factor determining whether a source is mandatory. Do not copy a fail-fast property from an old bootstrap configuration into Config Data and assume it replaces `optional:` semantics.

In production, if an application needs secrets, endpoints, or policies from Config Server to function correctly, do not use optional just to ignore connection errors. An application starting with incomplete defaults can cause hard-to-detect bugs or run against the wrong environment.

## 11. Replicas Must Serve the Same Configuration

Failover is safe only when Config Servers are interchangeable in data and policy. Check these factors:

- Same repository URI, backend type, and Git/Vault/Consul access permissions.
- Same application/profile/label resolution.
- Same configuration version or the same immutable revision.
- Same key material if `{cipher}` decryption is needed.
- Same authentication, authorization, TLS trust, and policies.
- Same composite repository handling, property source ordering, and default label.
- Same refresh/fetch rules so no replica serves stale data for extended periods.

With a Git backend, each Config Server may maintain its own local clone. If `refresh-rate` or fetch timings differ, server A and B may return different revisions for some time. Use immutable labels/tags for releases and verify the `version` field in the Environment response.

With Vault or Consul, ensure replicas share the same namespace, mount, path, ACLs, and secret versions. If using encryption, all replicas must be able to decrypt the same ciphertext during deployment phases.

## 12. Securing the URI List and TLS Connections

Every URI in the list must be verified independently:

- Hostname must resolve properly and the certificate must be valid for that hostname.
- The client's truststore must trust the CAs of all endpoints.
- Credentials and scopes must be accepted uniformly across replicas.
- Firewall/network policies must allow the client to reach every backup endpoint.
- Avoid putting usernames/passwords or tokens in URLs whenever possible; URLs can appear in logs and process metadata.
- Do not disable hostname verification or certificate validation to make failover work.

If endpoints use different CA certificates, the client needs a truststore containing all approved CAs. If endpoints require mTLS, client certificates and private keys must be securely provisioned and usable for each endpoint per PKI policy.

A backup endpoint is not useful if it is only tested during an incident. Include health/readiness and a sample Environment fetch check in controlled periodic verification.

## 13. Load Balancing and Service Discovery as Alternatives

A static multi-URI list fits static failover. If Config Server is registered in a service registry or sits behind a load balancer, you can use discovery/load balancing to select an instance.

| Pattern | How Server Is Selected | When Suitable |
|---|---|---|
| Static multi-URI | Client tries URI list according to failover strategy | Infrequently changing environment, fixed backup endpoints. |
| Load balancer | Proxy/load balancer distributes requests to healthy replicas | Want load distribution and health-based routing at the infrastructure layer. |
| Service discovery | Client looks up service ID then load balances across instances | Infrastructure already has a registry and client-side load balancing. |

Do not configure multiple routing mechanisms simultaneously without clearly determining precedence. For example, if `configserver` import already routes through a load balancer, a static URI list inside the client may be unnecessary. Pick one layer responsible for health checks and failover for easier observability.

## 14. How to Test Each Failure Type

A failover test must prove both when the client switches servers and when it does not.

| Test Case | How to Simulate | Expected Result with `CONNECTION_TIMEOUT_ONLY` |
|---|---|---|
| Connect timeout | Drop packets or make endpoint unresponsive during connection handshake | Client tries the next URI. |
| Read timeout | Allow connection but have server delay response past read timeout | Does not switch solely due to read timeout; request fails per timeout/retry policy. |
| Connection refused | Stop listener or close port | Do not assume failover; verify HTTP client behavior. |
| 401 | Supply invalid or expired token | Does not switch; authentication error is clearly reported. |
| 403 | Use token lacking scope/ACL | Does not switch; fix policy. |
| 404 | Request a non-existent label or profile | Does not switch; fix request or publish configuration. |
| 5xx | Make Config Server return an internal error | Does not switch solely under connection-timeout condition. |

Repeat the test cases with `ALWAYS` to confirm the next URI is attempted on failure, while checking whether fallback masks 401/403/404 errors. Use only test or staging environments; never deliberately disrupt production Config Servers to test.

## 15. Observability and Diagnostics

To tell whether a client failed over, capture just enough metadata:

- URIs attempted (redacting userinfo/query containing credentials if present).
- Error type: connect timeout, read timeout, connection refused, TLS, HTTP status.
- Connection time and response time.
- Which URI returned a successful result.
- Application, profile, label, and Environment `version` revision.
- Retry count and total startup duration.

Do not log access tokens, passwords, secrets in the Environment, or entire property sources. Logs for 401/403 errors should include a request ID and a suitably masked/encoded identity so operations can look up audit logs.

When only some instances fail, compare their URI lists, DNS resolution, truststores, credentials, active profiles, and revisions. Differences across instances usually indicate a rollout or runtime configuration error rather than a global Config Server outage.

## 16. Production Policy Example

Suppose `catalog-service` has two Config Server replicas with the same Git repository, release label, and policy:

```yaml
spring:
  application:
    name: catalog-service
  cloud:
    config:
      uri: https://config-a.internal:8888,https://config-b.internal:8888
      multiple-uri-strategy: CONNECTION_TIMEOUT_ONLY
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

Chosen policy:

1. If a connection to `config-a` cannot be established within 2 seconds, the client tries `config-b`.
2. If `config-a` connects but returns 401/403/404, the client surfaces the error so operations can fix credentials, policy, or the request.
3. If `config-a` connects but does not return data within 5 seconds, the client handles the read timeout per retry/fail-fast policy; it does not treat this as a connect timeout.
4. Both servers must return the same `version` for the requested application/profile/label.
5. If neither server provides mandatory configuration, the production instance must not start with incomplete default configuration.

This is a policy example, not an optimal timeout set for every system. Measure connection times and Config Server backend read times under real load conditions to select appropriate values.

## 17. Key Takeaways

- `spring.cloud.config.multiple-uri-strategy` controls when to try the next URI when multiple Config Server URLs are configured.
- `ALWAYS` allows switching URLs across broader request failures; it can mask HTTP errors if replicas are inconsistent.
- `CONNECTION_TIMEOUT_ONLY` fails over only on connection timeout; read timeouts, connection refused, DNS, and HTTP statuses are not treated by default as the same failure class.
- 401/403 are typically authentication/authorization errors; 404 is typically a wrong application/profile/label or endpoint.
- `request-connect-timeout` differs from `request-read-timeout`; set sensible timeouts to bound wait times.
- Retry, failover, fail-fast, and optional import are separate mechanisms; calculate total startup duration.
- Config Server replicas must synchronize repository revisions, labels, key material, TLS, authentication, and policies.
- Test both cases that must fail over and cases that must never fall back.
- Log error types, attempted URIs, and revisions, but never log tokens or secrets.

Well-designed failover lets Config Client continue fetching configuration when a Config Server is genuinely unreachable. Properly distinguishing timeouts from HTTP errors helps systems catch permission or context mistakes early while preventing a backup replica from returning configuration that differs from the approved release.

## References

- [Spring Cloud Config – Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
