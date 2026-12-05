# Injecting Timeout, Permission Denied, Missing Label, and Invalid Ciphertext Errors

Testing Spring Cloud Config is not only about confirming Config Server returns valid configuration. A centralized configuration system must also behave safely when the network drops, credentials are wrong, a Git label does not exist, or Config Server fails to decrypt a secret.

This hands-on lab intentionally creates four failure groups in an isolated environment. For each group, record the request, response, logs on the exact component, and the final state of Config Client. The goal is to confirm the application **fails properly**, without falling back to stale configuration or treating ciphertext as if it were a valid secret.

## 1. Objectives and Testing Scope

After this lesson, learners will be able to:

- Reproduce connect timeout and read timeout errors between Config Client and Config Server.
- Distinguish client connectivity failures to Config Server from Config Server failures reaching the Git backend.
- Test 401/403 responses when a client lacks permissions or uses wrong credentials.
- Test repository read permission failures on the Config Server side.
- Request a non-existent label and identify `default-label`/fallback behavior.
- Create undecryptable ciphertext and verify the response contains `invalid.<property>`.
- Establish criteria for fail-fast, retries, fallbacks, and required secret checks.
- Write a repeatable negative test matrix for CI/staging.

```mermaid
flowchart TD
    C[Config Client] -->|1. Timeout / 401 / 403| S[Config Server]
    S -->|2. Git credentials / network| G[(Git backend)]
    S -->|3. application/profile/label| R[Git ref and property files]
    R -->|4. {cipher} value| D[Server-side decrypt]
    D -->|Success| E[Environment response]
    D -->|Failure| I[invalid.property = <n/a>]
    E --> C
    I --> C
```

## 2. Preparing a Safe Test Environment

Use a Config Server and Config Client dedicated to the lab. The configuration repository must contain only dummy values — never real database passwords, tokens, private keys, or credentials.

Required components:

- A test Git repository with a `main` branch and an intentionally created branch/tag.
- A Spring Cloud Config Server pointing to the lab repository.
- A Config Client using `spring-cloud-starter-config`.
- A layer to introduce latency or drop connections, such as WireMock, Toxiproxy, or firewall rules in a test network namespace.
- A lab-only encryption key for Config Server to decrypt `{cipher}` values.

Example Git backend configuration on Config Server:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.test/config-lab.git
          default-label: main
          try-master-branch: false
          clone-on-start: true
          refresh-rate: 0

encrypt:
  key: ${CONFIG_LAB_ENCRYPT_KEY}
```

`try-master-branch: false` prevents the lab from accidentally switching to a `master` branch when the default label `main` does not exist. `clone-on-start: true` surfaces repository errors right when Config Server starts. In some backend authorization tests, you can disable `clone-on-start` to observe the failure on the first request.

Create a shared configuration file:

```yaml
# application.yml
lab:
  marker: config-lab
  required-secret-name: payment.api-key
```

Create an application- and profile-specific file:

```yaml
# order-service-production.yml
payment:
  endpoint: https://payments.example.test
  timeout: 3s
  api-key: '{cipher}VALID_LAB_CIPHERTEXT'
```

The value `VALID_LAB_CIPHERTEXT` is only an illustrative placeholder. When practicing decryption tests, replace it with ciphertext generated using the lab key, or with an intentionally invalid string at the corresponding step.

## 3. Testing Timeouts Between Config Client and Config Server

There are two distinct types of timeouts:

- **Connect timeout:** maximum time the client waits to establish a TCP connection to Config Server.
- **Read timeout:** maximum time the client waits for response data after the connection is established.

Spring Cloud Config Client configures them with `spring.cloud.config.request-connect-timeout` and `spring.cloud.config.request-read-timeout`. Numeric values are in milliseconds.

Example client configuration with short timeouts for testing:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      request-connect-timeout: 1000
      request-read-timeout: 1500
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 3
        initial-interval: 250
        max-interval: 500
        multiplier: 1.5
```

With Spring Cloud Config 5.1, retries require `fail-fast: true` and `spring.cloud.config.retry.enabled: true`. `max-attempts` includes the initial attempt; `3` means at most three calls, consisting of one initial attempt and two retries. Backoff intervals in the example are in milliseconds.

If using a Spring Cloud Config version older than 5.1, retries may require Spring Retry on the classpath. Check your project's release train before applying retry dependencies or configuration.

### 3.1. Reproducing Connect Timeout

A port with no listening process typically returns `Connection refused` very quickly; that is not always a timeout. To test a true connect timeout, simulate dropped packets or a network path that never completes the TCP handshake. You can use Toxiproxy or network policies in a lab environment.

Procedure:

1. Point the client to Config Server through the test proxy.
2. Configure the proxy to drop connections or ignore SYN/ACK.
3. Start the client with `request-connect-timeout: 1000`.
4. Measure the time from startup until the client reports an error.
5. Verify the client does not wait indefinitely and does not receive a partial configuration set.

The expected result is a connection/timeout failure near the configured threshold, possibly slightly longer due to scheduling and retries. If retries are enabled, total startup time also depends on attempt count and backoff.

### 3.2. Reproducing Read Timeout

A read timeout occurs when TCP connects but Config Server fails to send a response within the allowed window. Use WireMock or an HTTP stub to return a response after a delay longer than `request-read-timeout`.

Example WireMock mapping for a config endpoint:

```json
{
  "request": {
    "method": "GET",
    "urlPathMatching": "/order-service/.*"
  },
  "response": {
    "status": 200,
    "fixedDelayMilliseconds": 4000,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "name": "order-service",
      "profiles": ["production"],
      "label": "main",
      "version": "lab-version",
      "propertySources": []
    }
  }
}
```

Have the client call WireMock on the test port with a 1,500 ms read timeout and a 4,000 ms fixed delay. The client must time out before the stub returns the response.

### 3.3. Testing Fail-Fast and Optional Imports

With Config Data import:

```yaml
spring:
  config:
    import: "configserver:http://localhost:8888"
```

An import without the `optional:` prefix is mandatory. If Config Server is unreachable and retries fail, the application must abort startup.

If written as:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

the application can continue with the remaining configuration sources when Config Server is unavailable. Only use this approach if local fallbacks are safely designed and mandatory secrets are still validated before accepting traffic.

If `spring.config.import` is placed in a profile-specific file, retry parameters can be specified directly on the import URL:

```yaml
spring:
  config:
    import: "configserver:http://localhost:8888?fail-fast=true&max-attempts=3&initial-interval=250&max-interval=500&multiplier=1.5"
```

For profile-specific imports, use query parameters per Config Data documentation syntax instead of assuming retry properties in another file were already loaded prior to that location.

### 3.4. Distinguishing Client–Server Errors from Server–Git Errors

Config Client may connect to Config Server successfully, yet Config Server cannot read the Git backend. This is a different network hop with its own timeout.

Example Git backend:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.test/config-lab.git
          timeout: 2
          clone-on-start: true
```

`spring.cloud.config.server.git.timeout` is in seconds and controls the HTTP/SSH connection timeout to the Git server. It does not replace `request-connect-timeout` or `request-read-timeout` on Config Client.

An important testing detail: once Config Server successfully clones a repository, it keeps a local working copy. If the Git server loses connectivity afterward, Config Server can keep serving configuration from the existing local copy. To test clone/permission errors deterministically, use a fresh lab Config Server or an uncloned repository/cache; do not just block the Git server after a successful clone and expect every request to fail.

## 4. Testing Denied Access to Config Server

Permission loss can happen at two independent points:

1. Config Client is not authorized to call Config Server.
2. Config Server is not authorized to read the Git repository.

Do not merge both scenarios into a single test because the failing component and remediation differ.

### 4.1. Client Missing or Using Wrong Credentials

If Config Server uses HTTP Basic, the client can configure username/password via environment variables:

```yaml
spring:
  cloud:
    config:
      username: ${CONFIG_SERVER_USERNAME}
      password: ${CONFIG_SERVER_PASSWORD}
```

Test three cases:

| Case | How to Execute | Expected HTTP Result |
|---|---|---|
| No credentials sent | Call endpoint without an Authorization header | `401 Unauthorized` if server requires Basic auth |
| Wrong credentials | Send invalid username/password | `401 Unauthorized` |
| Authenticated but missing role | Use a valid account lacking permission to read configuration | `403 Forbidden` per security policy |

Example calling endpoint without credentials:

```bash
curl --include \
  http://localhost:8888/order-service/production/main
```

Example calling with credentials provided from the environment:

```bash
curl --include \
  --user "${CONFIG_SERVER_USERNAME}:${CONFIG_SERVER_PASSWORD}" \
  http://localhost:8888/order-service/production/main
```

Never place real passwords directly on the command line or commit them into YAML. Some shells record commands in history; process inspection or proxy logs can also expose credentials. Use test-session environment variables or secret injection and clear them after the lab.

When using `spring.cloud.config.multiple-uri-strategy: connection-timeout-only`, 401/403 errors are not treated as connection failures to fail over to a backup URI. With the `always` strategy, the client may try the next URL when a request fails; verify the policy of the version in use and avoid letting failover mask shared authorization bugs.

### 4.2. Config Server Loses Permission to Read Git

Provide Git credentials in Config Server configuration using secret injection:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.test/config-lab.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_PASSWORD}
          clone-on-start: true
```

Reproduce the failure using a Git account without repository read access or a revoked token. Run a fresh lab Config Server to avoid hitting a previously cloned working copy.

Expected observations:

- If `clone-on-start: true`, Config Server may fail right during startup because it cannot clone the repository.
- If `clone-on-start` is disabled, the error may surface only on the first request needing to read the repository.
- Server logs must indicate a Git backend authentication/authorization failure without logging passwords/tokens.
- The HTTP status received by the client depends on the exception and error handling of the version/backend; inspect both the response and server logs rather than assuming every Git error produces 401/403 from Config Server.

### 4.3. Distinguishing the Two Access Paths

| Path | Identity Requiring Permission | Where It Is Checked |
|---|---|---|
| Client → Config Server | Service account/client identity | Config Server's Spring Security, gateway, OAuth2, or mTLS |
| Config Server → Git | Config Server's credentials/SSH key | Git provider, repository permissions, deploy key/token |

A client permitted to call Config Server does not imply Config Server has permission to read Git. Conversely, Config Server being able to read Git does not imply every client is permitted to fetch every application/profile.

## 5. Testing Non-Existent Labels

The Config Server Git backend maps `{label}` to a branch, tag, or commit ID. Call the endpoint directly with an intentionally non-existent label:

```bash
curl --include \
  http://localhost:8888/order-service/production/no-such-label
```

If `no-such-label` is not a branch, tag, or commit in the repository, Config Server reports that the label cannot be found. Depending on the version and how the backend maps exceptions, the HTTP status/response body may vary; inspect logs to confirm `NoSuchLabelException` or an unresolvable ref as the cause.

### 5.1. Testing Default Label and `main`/`master` Fallback

The Config Server Git backend currently uses `main` as the default label. If `default-label` is not declared, branch `main` does not exist, and `try-master-branch` is enabled, the server may try branch `master`.

To test missing labels deterministically, declare:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          default-label: main
          try-master-branch: false
```

Then:

1. Create a lab repository containing only the `main` branch.
2. Call `/order-service/production/main` and confirm the request succeeds.
3. Call `/order-service/production/no-such-label` and confirm the request fails.
4. Change `default-label` to a non-existent label in a fresh lab Config Server.
5. Confirm the server does not silently fall back to `master` when `try-master-branch: false`.

Do not use `master` fallback to mask misnamed release branches. If a workflow requires a specific label, configure it explicitly and validate the label before rollout.

### 5.2. Testing Labels Containing `/`

If a branch or tag contains `/`, such as `release/2026.11`, Config Server URLs must replace `/` in the label with the special sequence `(_)` to avoid confusion with URL path segments:

```bash
curl --include \
  'http://localhost:8888/order-service/production/release(_)2026.11'
```

In tests, try a simple label like `main` first to separate missing-ref errors from URL encoding errors. Only then test branches containing `/`.

### 5.3. Caution with Comma-Separated Multiple Labels

Config Client can be configured with a comma-separated list of labels. Multi-label behavior depends on the Config Client/Server version and `spring.cloud.config.send-all-labels`. With the Config Server Git backend, if a request includes multiple labels and one fails to resolve, the server may return an error by default rather than skipping it. You can configure `spring.cloud.config.server.git.continue-on-multiple-label-failure: true` if you want the server to keep trying remaining labels.

To test a missing label, send only a single label. Do not use a fallback list in basic tests because it becomes harder to tell which label made the request succeed.

## 6. Testing Invalid Ciphertext

When Config Server encounters a property prefixed with `{cipher}`, it attempts to decrypt it using the configured key/encryptor. If decryption fails, the server removes the original property from the property source and adds a key prefixed with `invalid`, typically with value `<n/a>`.

Create a file in the lab repository:

```yaml
# order-service-production.yml
payment:
  endpoint: https://payments.example.test
  api-key: '{cipher}not-a-valid-ciphertext'
```

Ensure Config Server has the lab key configured so the test genuinely exercises the decryption step. If the server lacks an encryptor/key or is misconfigured, that is also a decryption failure scenario to document separately. The dummy string in the example is not valid ciphertext and contains no real secret.

Query the Environment endpoint:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main
```

In `propertySources`, look for a key like:

```json
{
  "source": {
    "payment.endpoint": "https://payments.example.test",
    "invalid.payment.api-key": "<n/a>"
  }
}
```

The expected result is that `invalid.payment.api-key` appears and `payment.api-key` from the failing source is no longer returned under its original name.

### 6.1. Checking Fallback Risk

Suppose a lower-priority property source contains a value for `payment.api-key`. When the profile-specific source fails decryption and the key is renamed to `invalid.payment.api-key`, the client can resolve `payment.api-key` from the lower-priority source.

To observe this scenario in the lab, you can temporarily add a non-sensitive sentinel to `application.yml`:

```yaml
payment:
  api-key: DO_NOT_USE_FALLBACK
```

When querying the `production` profile with broken ciphertext, verify the response contains both `invalid.payment.api-key` in the profile-specific source and `payment.api-key` in the shared source. The test application must reject the `DO_NOT_USE_FALLBACK` sentinel. This is strictly illustrative data in a lab repository — never use plaintext fallbacks for real secrets.

This is why required secrets must never have weak plaintext fallbacks. Tests must verify:

- The response contains `invalid.payment.api-key`.
- The application does not silently adopt an environment-inappropriate default secret.
- Startup validation or readiness checks refuse traffic when a required secret is missing.
- Logs record only the property name and failure status, never ciphertext, plaintext, or encryption keys.

Do not verify secrets by printing the full Environment or `/actuator/env` to logs. Use a boolean assertion or health indicator that only reports a "present/valid" status.

### 6.2. Do Not Disable the `invalid` Prefix to Fake Green Tests

`spring.cloud.config.server.encrypt.prefix-invalid-properties` is enabled by default. Setting it to `false` causes Config Server to retain the ciphertext under the original key name in the response. Clients may then receive the ciphertext string as the password/API key value.

In tests, keep the default enabled and assert the `invalid.*` key. You can run an auxiliary test with the prefix disabled to demonstrate the risk, but never use that setting in production.

### 6.3. YAML and Properties Syntax

With YAML, wrap `{cipher}` values in quotes:

```yaml
payment:
  api-key: '{cipher}INVALID_TEST_VALUE'
```

With `.properties`, do not wrap encrypted values in quotes:

```properties
payment.api-key={cipher}INVALID_TEST_VALUE
```

If `.properties` wraps ciphertext in quotes, Config Server may fail to recognize and decrypt it as expected. When testing, verify the format before concluding the decryption key is wrong.

## 7. Error Testing Matrix

| Error Group | How to Inject Error | Server/Client Evidence | Expected Safe Outcome |
|---|---|---|---|
| Connect timeout | Drop TCP handshake via lab proxy/firewall | Client logs show connect timeout; request never reaches Config Server | Client fails per fail-fast/retry policy; does not hang indefinitely |
| Read timeout | Server/stub accepts connection but delays response | Client logs show read timeout; server may record request | Client stops per timeout/retry budget; does not use partial responses |
| Config Server 401 | Missing or invalid credentials | HTTP 401; security logs show identity/path without password | Client receives no config; does not fall back to weak local secrets |
| Config Server 403 | Authenticated but lacks permission | HTTP 403 and authorization log | Request rejected; do not grant broad permissions to bypass test |
| Git backend access denied | Config Server uses token/deploy key lacking permissions | Git clone/fetch log reports authorization failure; may appear at startup or first request | Server does not serve stale data as if fetch succeeded; alerts clearly identify source |
| Non-existent label | Request branch/tag/commit absent from repo | Config Server reports unresolvable ref/label | Request fails; does not silently switch to another branch outside defined fallback |
| Invalid ciphertext | Intentionally malformed `{cipher}` value | Response contains `invalid.<key>`; server logs decryption error | Required secret treated as invalid; application fails closed |
| Missing/wrong decryption key | Lab key unmounted or mismatched key used | Multiple encrypted properties show `invalid.*` together | Distinguish key/config server issue from a single bad ciphertext |

## 8. Testing with curl and Automated Assertions

For each scenario, save HTTP status and response metadata, without saving secrets. Example checking a missing label:

```bash
status=$(curl --silent --output label-error.json \
  --write-out '%{http_code}' \
  http://localhost:8888/order-service/production/no-such-label)

printf 'HTTP status: %s\n' "$status"
```

Check status codes against the running Config Server version and backend. Do not hardcode the same HTTP code for every Git backend exception without verifying first.

For invalid ciphertext, inspect only the key name and sentinel:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/production/main \
  | jq -e 'any(.propertySources[]; .source["invalid.payment.api-key"] == "<n/a>")'
```

The command above verifies the sentinel without printing any secret value. If property source names vary or multiple sources exist, adjust the JSON path to match the actual response of the version in use.

For 401/403 testing:

```bash
curl --silent --output auth-error.json \
  --write-out '%{http_code}\n' \
  http://localhost:8888/order-service/production/main
```

Never upload response bodies containing stack traces, internal repository URLs, or authentication details as public CI artifacts. If evidence must be preserved, sanitize responses and logs before attaching them to test reports.

## 9. Bringing Tests into CI

Split tests by scope to avoid slow, hard-to-diagnose suites:

| Test Group | How to Run | Appropriate Frequency |
|---|---|---|
| Missing label, invalid ciphertext | Integration test with Config Server and lab repository | Every pull request or nightly |
| 401/403 | Integration test with Spring Security test account | Every pull request |
| Read timeout | WireMock fixed delay or proxy fault | Nightly or resilience pipeline |
| Connect timeout | Toxiproxy/network fault injection | Nightly or pre-release |
| Git backend permission | Dedicated test repository credentials/deploy key | Nightly or pre-release |
| Git backend outage after clone | Cut Git connectivity after Config Server has cloned | Resilience pipeline |

Never run fault injection against a production Config Server or real configuration repository. Each job needs its own namespace, credentials, and data; when the job finishes, revoke lab tokens and delete temporary repositories.

## 10. Pass/Fail Criteria per Scenario

A test passes only when it proves both the expected failure and safe behavior:

- **Timeout:** request finishes within the defined time budget; retries do not exceed limits; application does not start with incomplete configuration.
- **401/403:** request is rejected; no property sources are applied from an unauthorized request; credentials never appear in logs.
- **Git permission:** Config Server does not report syncing new configuration when clone/fetch is denied; failures are observable in server logs/health.
- **Missing label:** requests for non-existent labels fail explicitly; never silently switch to another ref outside intentionally configured fallbacks.
- **Invalid ciphertext:** response contains `invalid.<key>`; required secrets are not replaced with weak fallbacks; the application does not accept traffic when validation fails.

Do not use "the application still starts" as the sole criterion. In systems with required secrets, starting up with stale credentials or raw ciphertext can be more dangerous than a controlled startup failure.

## 11. Symptom-Based Troubleshooting

| Symptom | Check First | Avoid Jumping to Conclusions |
|---|---|---|
| Client times out but Config Server has no access logs | DNS, TCP, proxy, connect timeout, and routing | Do not blame the Git backend if requests never reached the server |
| Config Server receives request but client gets read timeout | Server logs, Git fetch, decrypt, and response latency | Do not assume client credentials are wrong |
| HTTP 401 | Authorization header, credential source, and security chain | Do not increase timeouts or retries to fix credential errors |
| HTTP 403 | Roles/authorities and rules per application/profile | Do not grant broad admin permissions just to make tests pass |
| Config Server startup fails with `clone-on-start` enabled | Git URI, token, deploy key, host key, and repo permissions | Do not confuse this with Config Client failing to reach Config Server |
| Label fails even though branch exists on Git provider | Config Server local clone/cache, fetched refs, URL encoding, and `refresh-rate` | Do not assume the branch is missing solely by looking at the Git UI |
| `invalid.*` appears for multiple keys | Encrypt key/keystore/alias and replica configuration | Do not re-encrypt all secrets before diagnosing key configuration |
| Client uses fallback after decryption failure | Property source ordering and required secret validation | Do not treat successful application startup as proof decryption succeeded |

## 12. Lab Completion Checklist

- [ ] Used a dedicated Config Server, Config Client, and Git repository for the lab.
- [ ] Configured short connect and read timeouts to reproduce failures.
- [ ] Distinguished connection refused, connect timeout, and read timeout.
- [ ] Tested fail-fast, optional imports, and retry budgets.
- [ ] Tested timeouts separately on the Config Server-to-Git backend hop.
- [ ] Tested missing credentials, wrong credentials, and authenticated users lacking roles.
- [ ] Tested unauthorized Git credentials on a clean lab Config Server.
- [ ] Queried a non-existent label and verified server logs/ref resolution.
- [ ] Disabled `try-master-branch` to test default labels deterministically.
- [ ] Placed invalid ciphertext into the lab repository.
- [ ] Verified the response includes `invalid.<key>` and the `<n/a>` sentinel.
- [ ] Checked fallback risk from lower-priority property sources.
- [ ] Confirmed the application fails closed when required secrets are invalid.
- [ ] Logs/test reports contain no plaintext, sensitive ciphertext, or credentials.
- [ ] Revoked lab credentials and cleaned up test data after testing.

## 13. Learning Outcomes

After this lesson, learners should be able to:

- Design tests that reproduce connect timeouts and read timeouts on the exact network hop.
- Configure and test fail-fast, optional imports, retries, and timeout budgets.
- Distinguish Config Server access permissions from Git backend access permissions.
- Test 401/403 responses and explain why retries do not fix authorization errors.
- Reproduce missing labels and understand `default-label` and `main`/`master` fallback.
- Identify `invalid.<property>` when ciphertext fails decryption.
- Prevent unsafe fallbacks when required secrets are missing or fail decryption.
- Organize fault-injection tests safely in CI/staging and record evidence without leaking secrets.

**Self-check:** In staging, Config Client connects to Config Server but receives an error when reading configuration; Config Server logs show the Git token was rejected. Another test returns `invalid.payment.api-key`, while `application.yml` contains a default value. Analyze which two hops these errors belong to, how to reproduce each error, what evidence to collect, and why the application must not use defaults when a production secret fails decryption.

## References

- [Spring Cloud Config Client — Fail Fast, Retry, Timeouts and Security](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config Server — Git Backend and Clone Behavior](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Encryption, Decryption and Decryption Errors](https://docs.spring.io/spring-cloud-config/reference/server/encryption-and-decryption.html)
- [Spring Cloud Config — Serving Encrypted Properties](https://docs.spring.io/spring-cloud-config/reference/server/serving-encrypted-properties.html)
