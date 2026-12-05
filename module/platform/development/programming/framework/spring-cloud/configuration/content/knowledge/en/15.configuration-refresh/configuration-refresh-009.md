# Handling Invalid New Configuration Without Breaking Running Flows

Spring Cloud Config enables centralized configuration changes without repackaging the application. Yet a change with valid YAML syntax can still contain invalid values: a negative timeout, an unreachable URL, an excessively high retry limit, a nonexistent queue name, or a group of properties that contradict each other. If the client loads and immediately applies such configuration, active processing flows may fail or some beans may fail to reinitialize.

To update safely, treat new configuration as a candidate that must be validated before activation. The workflow should have three phases: preparing the candidate, thoroughly validating it, and only then switching the application to the new version. When a candidate is invalid, the system continues using the last-known-good configuration and halts change propagation. For components that do not support atomic switching, maintain a controlled rollback or restart plan.

This lesson focuses on protecting running flows when new configuration is invalid in a Spring Cloud Config system. You will distinguish syntax errors from semantic errors, validate properties with Spring Boot, understand the limits of refresh and <code>@RefreshScope</code>, design a canary workflow, maintain a last-known-good configuration version, and handle rollbacks when updates fail.

After this lesson, you will be able to:

- Identify configuration defects across syntax, data types, constraints, and operational readiness.
- Validate configuration before merging or releasing it to the Config Server.
- Use <code>@ConfigurationProperties</code> and Bean Validation to check properties.
- Understand why refresh is not an atomic transaction across the entire application.
- Design a candidate verification step before switching processing flows to new configuration.
- Run a canary rollout, monitor outcomes, and roll back to a verified version.
- Protect secrets and avoid leaking configuration values into logs during error handling.

## 1. Syntactically Valid New Configuration Can Still Break the Application

The Config Server may parse YAML successfully and return HTTP 200, yet that only proves the server built an Environment for the request. It does not prove the values fit business rules or the client's real resources.

Example configuration:

~~~yaml
orders:
  reservation:
    timeout: -5s
    max-attempts: 500
    endpoint: https://inventory.invalid.internal
~~~

The YAML above is syntactically valid. However:

- A negative timeout makes no sense for a network call.
- 500 retries can amplify load and back up queues.
- The hostname may not exist or may be unreachable from the deployment environment.

Distinguish the following error classes:

| Error class | Example | Where it should be caught |
|---|---|---|
| Syntax | Misindented YAML, invalid tabs, unclosed quotes | CI/parser before merge |
| Data type | <code>timeout: fast</code> when the app expects <code>Duration</code> | Binder and startup tests |
| Single-property constraint | Zero timeout, negative retry count | Bean Validation |
| Cross-property constraint | <code>min-pool-size</code> greater than <code>max-pool-size</code> | Business validator |
| Compatibility | Property name removed or type changed in new app version | App-version-specific tests |
| Operational viability | Well-formed URL, yet DNS or target service is down | Canary and health/functional checks |
| Impact on apply | Pool cannot be recreated, new bean fails to initialize | Refresh and rollout testing |

Therefore, do not use the Config Server's HTTP status alone as the acceptance criterion for configuration.

## 2. Three-Stage Workflow: Prepare, Validate, Activate

A safe workflow can be described as follows:

~~~mermaid
flowchart TD
    A["Create configuration change"] --> B["Parse and check schema"]
    B --> C{"Valid syntax?"}
    C -->|No| X["Reject change"]
    C -->|Yes| D["Bind into configuration model"]
    D --> E["Validate types, limits, and relationships"]
    E --> F{"Valid candidate?"}
    F -->|No| X
    F -->|Yes| G["Integration checks / dependent resources"]
    G --> H{"Canary passed?"}
    H -->|No| X
    H -->|Yes| I["Promote configuration version"]
    I --> J["Refresh per scope"]
    J --> K["Monitor and verify"]
    K --> L{"Flow stable?"}
    L -->|Yes| M["Keep new version"]
    L -->|No| N["Roll back to last-known-good"]
~~~

Meaning of the three stages:

1. **Prepare:** create a candidate from a commit, tag, or dedicated configuration source without altering the configuration serving production traffic.
2. **Validate:** verify syntax, binding, validation, cross-field constraints, dependency connectivity, and behavior on a canary instance.
3. **Activate:** only after criteria pass, promote the version and refresh clients according to plan.

If the candidate fails at any step, stop the workflow. Do not issue a system-wide refresh and do not switch the production label to the faulty candidate.

## 3. Catching Errors Before Configuration Reaches Clients

Catching issues early is far cheaper than discovering them after instances have already loaded the configuration.

### Repository-Level Checks

The CI pipeline for the config repository should perform:

- Parse all YAML/Properties files to detect formatting errors.
- Validate file names, application names, profiles, and labels against conventions.
- Check required keys and value types.
- Detect keys no longer supported by the application.
- Scan for plaintext secrets and accidentally committed credentials.
- Diff changes against the previous version to identify high-blast-radius properties.

A parser only checks document structure. It does not know that <code>orders.reservation.timeout</code> must be greater than 0 or which service a URL must point to.

### Checking Against the Exact Application Version

Use the artifact or container of the exact application version that will run to load the candidate in a test environment. This catches cross-version mismatches: a key may be valid for the new app version yet unrecognized by the old app version, or vice versa.

An integration check should:

1. Fetch the candidate for the exact application/profile/label.
2. Load the property source into an isolated test Spring context.
3. Bind the <code>@ConfigurationProperties</code> groups.
4. Run Bean Validation and business validators.
5. Verify critical dependencies using appropriate tests.
6. Return PASS only when all mandatory checks succeed.

Do not run test contexts by writing the candidate into a live production Environment. Validation must occur in a separate context or dedicated verification process so traffic-serving state is never altered.

## 4. Using @ConfigurationProperties and Bean Validation

Structured property groups should be modeled with <code>@ConfigurationProperties</code>. Combine with Jakarta Bean Validation to check basic values as soon as binding occurs.

Example:

~~~yaml
orders:
  reservation:
    endpoint: https://inventory.internal
    timeout: 2s
    max-attempts: 3
~~~

~~~java
@ConfigurationProperties(prefix = "orders.reservation")
@Validated
public class ReservationProperties {

    @NotNull
    private URI endpoint;

    @NotNull
    private Duration timeout;

    @Min(1)
    @Max(5)
    private int maxAttempts;

    // getters and setters
}
~~~

Meaning of these annotations:

- <code>@NotNull</code>: the value must be present.
- <code>@Min</code> and <code>@Max</code>: bound the valid range for retry attempts.
- <code>@Validated</code>: enables validation for the bound configuration group.

<code>@Positive</code> in Jakarta Bean Validation primarily supports numeric types; do not place it directly on <code>Duration</code>. For durations, use a custom constraint or check <code>isZero()</code> and <code>isNegative()</code> in the configuration group's validator.

The project needs the appropriate Bean Validation dependency, typically <code>spring-boot-starter-validation</code>, and must register the properties class via <code>@ConfigurationPropertiesScan</code> or <code>@EnableConfigurationProperties</code>.

### Validating Relationships Across Multiple Properties

Some rules cannot be expressed with single-field annotations:

- <code>min-pool-size</code> must be less than or equal to <code>max-pool-size</code>.
- <code>connect-timeout</code> must be less than <code>read-timeout</code>.
- If <code>enabled=true</code>, endpoint and credentials must be provided.
- If retries are enabled, total retry duration must stay within SLA limits.

You can write class-level constraints or dedicated validators. Illustrative pool check example:

~~~java
public void validatePool(int minSize, int maxSize) {
    if (minSize < 1 || maxSize < minSize || maxSize > 100) {
        throw new IllegalArgumentException(
            "Pool size configuration is outside the allowed range"
        );
    }
}
~~~

Error messages should state only the property names and violated rules. Never include passwords, tokens, or secret contents in exceptions.

### Validation Does Not Replace Checking Real Resources

A URL can parse into a <code>URI</code> and still be unreachable. A queue name can be a valid string yet not exist. Therefore, after structural validation, run integration or canary checks against critical dependencies safely with timeouts and load limits.

## 5. Do Not Treat Refresh as an Atomic Transaction

In Spring Cloud Config, clients can reload configuration via the refresh endpoint or receive refresh events via Spring Cloud Bus. However, refresh is not a transaction spanning the entire Environment, all beans, and all instances.

Typical behaviors include:

- The Config Client reloads property sources and updates the Environment.
- Spring publishes an Environment change event to interested components.
- <code>@ConfigurationProperties</code> beans can be rebound via Spring Cloud Context's mechanism.
- Beans in <code>@RefreshScope</code> are evicted from the scope cache; new targets are recreated on the next call.
- Beans outside refresh scope or objects that copied values into another object may still hold the old snapshot.

This introduces several limitations:

1. Some beans may receive new values while other beans have not yet been recreated.
2. A refresh-scoped bean's target may only be instantiated when the next request hits the proxy.
3. If creating the new target fails due to an invalid candidate, requests going through the proxy may fail at runtime.
4. Multiple instances receive refreshes at different times; there is no distributed transaction guaranteeing they all switch simultaneously.
5. Some resources, such as connection pools or HTTP clients, may require separate close, create, and cutover procedures.

Consequently, a successful call to <code>/actuator/refresh</code> does not prove the entire business flow has safely switched to the new configuration.

## 6. @RefreshScope Helps, but Is Not a Last-Known-Good Mechanism

Example:

~~~java
@Component
@RefreshScope
public class InventoryGateway {

    private final RestClient restClient;

    public InventoryGateway(ReservationProperties properties) {
        this.restClient = RestClient.builder()
            .baseUrl(properties.getEndpoint().toString())
            .build();
    }

    public String reserve() {
        return restClient.get()
            .uri("/reservations")
            .retrieve()
            .body(String.class);
    }
}
~~~

<code>@RefreshScope</code> places the bean behind a scoped proxy. When the refresh scope is refreshed, the cached target is evicted. The next call attempts to create a new target from the current configuration.

If the new configuration causes the constructor or target creation to fail, the proxy does not automatically restore the old target like a transactional rollback. Subsequent calls may keep failing until the configuration is fixed and the bean is successfully recreated.

Distinguish these roles:

- Refresh scope recreates beans when configuration changes.
- Validation detects invalid values.
- Rollback restores the application to a verified configuration version.
- Atomic swap transitions a processing flow from an old snapshot to a new snapshot at a controlled point.

These four solve different problems. Simply adding <code>@RefreshScope</code> does not guarantee invalid configuration will be rejected while the old state keeps running.

## 7. Preparing Candidates in an Isolated Context

A safe approach is validating the candidate in an independent process or Spring context before introducing it to production.

Example verification flow:

~~~text
Config repository / candidate label
        |
        v
Config Server endpoint for candidate
        |
        v
Validation process / isolated Spring context
        |
        +--> Parse YAML / Properties
        +--> Bind @ConfigurationProperties
        +--> Bean Validation
        +--> Cross-field validation
        +--> Integration checks
        |
        v
PASS / REJECT
~~~

The validation process uses the exact application version and the same binding rules as production. It does not call the refresh endpoint of instances serving live traffic.

You can use a CI job, a test container, or an isolated canary instance. Store verification results together with the candidate ID, commit/label, application version, and validation timestamp for traceability.

If the system runs multiple client types or application versions, validate the candidate against every supported client group. A configuration might be valid for a new service while breaking an older running service.

## 8. Holding Runtime Configuration as an Immutable Snapshot

For critical flows, avoid having individual requests read multiple scattered properties directly. Instead, bundle related values into an immutable snapshot and swap the snapshot only after the candidate is validated.

Example:

~~~java
public record RuntimeReservationPolicy(
        URI endpoint,
        Duration timeout,
        int maxAttempts) {
}
~~~

A provider holding the active snapshot:

~~~java
@Component
public class ReservationPolicyProvider {

    private final AtomicReference<RuntimeReservationPolicy> active;

    public ReservationPolicyProvider(RuntimeReservationPolicy initial) {
        this.active = new AtomicReference<>(initial);
    }

    public RuntimeReservationPolicy current() {
        return active.get();
    }

    public void activate(RuntimeReservationPolicy candidate) {
        validate(candidate);
        active.set(candidate);
    }

    private void validate(RuntimeReservationPolicy candidate) {
        if (candidate.endpoint() == null
                || candidate.timeout() == null
                || candidate.timeout().isZero()
                || candidate.timeout().isNegative()
                || candidate.maxAttempts() < 1
                || candidate.maxAttempts() > 5) {
            throw new IllegalArgumentException(
                "Invalid reservation policy"
            );
        }
    }
}
~~~

In this example, <code>AtomicReference.set</code> replaces the snapshot in a single atomic operation. Each request reads one snapshot and uses the values from that snapshot consistently. Requests already holding a reference to the old snapshot can finish using the old configuration; subsequent requests read the new snapshot.

This is an application-side design pattern, not automatic behavior provided by Spring Cloud Config. Fetching the candidate and converting it into <code>RuntimeReservationPolicy</code> must be implemented explicitly, after the candidate has been bound and validated in a safe context.

If configuration spans multiple related groups, combine values that must transition together into one overall snapshot. Updating individual fields separately allows requests to observe a mix of old and new values.

### Preparing Resources Before Swapping the Snapshot

Some changes require creating new resources, such as connection pools or HTTP clients. A procedure might be:

1. Bind the candidate into a new object.
2. Validate all properties.
3. Create the new resources and verify connectivity.
4. If any step fails, close candidate resources and keep the current snapshot.
5. If all steps succeed, atomically swap the snapshot and resource holder.
6. Allow in-flight requests using old resources to finish.
7. Close old resources once no requests reference them.

This is a prepared transition. Design resource lifecycle management and concurrency appropriate to the application; do not close the old pool immediately after swapping the reference if running requests are still using it.

## 9. Canary Before Broad Refresh

Even after a candidate passes CI, apply it first to a single instance or a small group. Canarying checks factors that parsers and unit tests cannot fully verify, such as DNS, access permissions, TLS, live load, and dependency compatibility.

A workflow:

1. Pin the candidate to a dedicated commit or label.
2. Start a canary instance or a group not receiving full traffic.
3. Fetch the candidate configuration and validate it.
4. Route test traffic or run smoke tests.
5. Monitor errors, latency, timeouts, pool usage, and dependency health.
6. Promote only when predefined thresholds pass.
7. Only then refresh remaining instances in batches.

Do not use a canary instance serving full traffic to test changes that could break connection settings or business logic. Ensure a way to cap traffic and revert to the last-known-good version.

### Example Promotion Thresholds

| Metric | Example condition |
|---|---|
| Validation | All mandatory constraints PASS |
| Startup/readiness | Canary instance READY |
| Business errors | No increase beyond defined threshold |
| HTTP 5xx | No significant increase compared to baseline |
| Timeouts | Within SLO |
| Dependency health | Database, queue, and downstream services healthy |
| Observation window | Long enough to cover critical flows |

Specific thresholds must be based on your system's SLOs and traffic volume. Do not apply a single arbitrary number to all services.

## 10. Managing Last-Known-Good Versions

Every configuration release should be traceable back to a commit or tag. Recording the currently running version enables fast rollbacks and avoids relying on a continuously changing branch.

Example:

| Status | Config label | Meaning |
|---|---|---|
| Active | <code>config-2026.11.20</code> | Verified version |
| Candidate | <code>config-2026.11.27-rc1</code> | Under testing |
| Last-known-good | <code>config-2026.11.20</code> | Version used for recovery |
| Rejected candidate | <code>config-2026.11.27-rc1</code> | Not promoted |

A release workflow should record:

- Configuration commit or tag.
- Tested application version.
- Target application and profile.
- Validation and canary results.
- Refresh timestamp.
- List of instances that received the version.
- Approving person or pipeline.
- Last-known-good version for rollback.

Avoid pointing production only at a moving branch like <code>main</code> if you need to reproduce the exact configuration at the time of an incident. Immutable tags or commits show precisely which instance is running which content.

## 11. Rolling Back When a Candidate Has Been Refreshed

If an invalid candidate has not been promoted yet, simply reject the change and keep the current production version.

If the candidate has already reached some clients, recover in a controlled manner:

1. Stop refreshing or broadcasting the candidate to remaining instances.
2. Identify which instances received the candidate and which still run the old version.
3. Point the Config Server or deployment back to the last-known-good commit/tag.
4. Confirm the Config Server endpoint returns the right old property sources.
5. Send refresh again to instances that received the candidate, or redeploy if necessary.
6. Inspect Environment and beans after rollback.
7. Run smoke tests and verify readiness before restoring traffic.
8. Document the root cause, impact scope, and any missing verification steps.

Reverting Git does not automatically update the running Environment in clients. Clients must re-fetch configuration or be restarted via the deployment mechanism. If the prior refresh updated some beans and left others unchanged, do not assume a rollback will synchronously restore all state. Restarting a batch of instances with the last-known-good label may be necessary to bring them back to a uniform known state.

### When to Restart Instead of Refreshing?

Prefer a controlled restart if:

- Beans or libraries do not support safe runtime updates.
- It is unclear which components received the candidate.
- Connection pools or native resources are in an inconsistent state.
- Refresh caused bean creation errors and the old target cannot be verified as still functional.
- All processes must be guaranteed to load the exact same config label.

A rolling restart with readiness gates is generally easier to prove consistent than trying to patch a partially updated Environment.

## 12. Coordinating the Refresh Endpoint and Spring Cloud Bus

Config Clients can receive updates via a secured refresh endpoint, for example:

~~~http
POST /actuator/refresh
~~~

Spring Cloud Bus can broadcast refresh events to multiple instances through a broker. Common endpoint example:

~~~http
POST /actuator/busrefresh
~~~

Endpoint names, dependencies, and exposure settings depend on the Spring Cloud version. Both mechanisms require authentication, authorization, and network access restrictions.

Do not broadcast <code>busrefresh</code> immediately after every commit without a validation step. Bus can cause many instances to load a faulty candidate simultaneously, rapidly amplifying blast radius.

An appropriate sequence:

1. CI validates the candidate.
2. Canary receives and tests the candidate.
3. Promote the configuration version.
4. Refresh in batches or use Bus once ready to broadcast.
5. Monitor instances receiving the new version.
6. Halt the rollout if metrics exceed thresholds.

Bus solves event distribution; it does not validate content correctness and does not provide transactional rollback for the entire application.

## 13. Handling Secrets and Sensitive Configuration When Validation Fails

Candidates may contain passwords, tokens, certificates, or URLs with credentials. When validation fails:

- Do not log the entire Environment or <code>PropertySource</code>.
- Do not include secret values in exception messages.
- Do not store raw Config Server responses in public CI artifacts.
- Log only key names, sources, error types, and candidate IDs.
- Mask or strip sensitive fields from reports.
- Keep audit and Actuator access at least-privilege scope.

If a new secret is invalid—for instance, database credentials fail to connect—retain the active working secret if policy permits. For rotations, use an overlap strategy: create the new credential, verify connectivity with the new credential, migrate workloads, and only then revoke the old credential. Do not revoke old credentials before instances have successfully switched over, unless handling a leak requiring emergency revocation.

## 14. Diagnosing When Refresh Breaks Processing Flows

| Symptom | Possible cause | Resolution |
|---|---|---|
| Config Server returns HTTP 200, yet refresh fails | Syntax is valid, but types or constraints are wrong | Check binding and validation with the exact app version |
| <code>/actuator/refresh</code> reports an error | Source cannot be parsed, binding error, or refresh listener error | Pause rollout, inspect masked exceptions, and identify failed phase |
| Refresh returns, yet subsequent requests fail | Refresh-scoped target was recreated and candidate is invalid | Remove canary traffic, roll back to last-known-good |
| Some instances succeed, others fail | Non-simultaneous refresh or instances using different labels | Compare config versions and per-instance status |
| Bean has new value, yet connection pool remains old | Resource not recreated or bean holds a snapshot | Inspect lifecycle and resource update strategy |
| Git rolled back, yet client still fails | Client has not refreshed or bean/resource not recreated | Re-fetch configuration and restart in batches if needed |
| Validation passed, yet endpoint unreachable | DNS, TLS, firewall, or downstream not ready | Run canary connectivity tests and readiness checks |
| New secret rejected | Wrong policy, secret out of sync, or credential not active | Verify using runtime identity without logging secrets |

When investigating, record the candidate ID, config label/commit, application/profile, instance ID, refresh timestamp, and failed phase. Avoid collecting secret values to reproduce errors.

## 15. Practical Scenario: Invalid New Timeout

Suppose <code>orders-service</code> is running with:

~~~yaml
orders:
  reservation:
    timeout: 2s
    max-attempts: 2
~~~

The team proposes a candidate:

~~~yaml
orders:
  reservation:
    timeout: -1s
    max-attempts: 20
~~~

Safe workflow:

1. The config change pull request is parsed successfully by CI.
2. The candidate is bound into <code>ReservationProperties</code>.
3. The custom validator for <code>Duration</code> catches the negative timeout; <code>@Max(5)</code> catches retry attempts exceeding the limit.
4. CI marks it REJECTED and does not promote the production label.
5. Neither <code>/actuator/refresh</code> nor <code>busrefresh</code> is sent.
6. Production instances continue running on the last-known-good configuration version.
7. The team fixes the candidate, re-runs validation, and runs canary checks before releasing.

If the candidate had already been refreshed into a canary and the new target failed to build, drain traffic from the canary, restore the good label, and refresh/restart the canary to confirm state. Only after the canary stabilizes should traffic resume and rollout continue.

## 16. Checklist for Protecting Running Flows

- [ ] Candidate has a traceable ID and Git version/label.
- [ ] YAML/Properties are parsed in CI before merge.
- [ ] Configuration is bound using the exact application version that will run.
- [ ] Bean Validation covers required properties and basic limits.
- [ ] Validators cover cross-property constraints.
- [ ] Integration checks cover DNS, TLS, databases, queues, or critical downstream services.
- [ ] Candidate is tested in an isolated context without altering the production Environment.
- [ ] Canary process and clear promotion thresholds are defined.
- [ ] Refreshes are never broadcast before the candidate is approved.
- [ ] Non-atomic limitations of refresh and <code>@RefreshScope</code> are understood.
- [ ] For critical flows, runtime configuration switches via validated snapshots.
- [ ] A last-known-good label/commit and rehearsed rollback procedure exist.
- [ ] Know when to restart instead of continuing to refresh.
- [ ] Monitor config version, refresh success/failure, and business errors per instance.
- [ ] Never log or store secrets in validation and diagnostic outputs.

Invalid new configuration must be blocked before it becomes the active serving state. Spring Cloud Config provides the mechanism to fetch and refresh property sources; it does not automatically guarantee business validation, atomic switching, or transactional rollback across all beans. Combining CI validation, binding and constraint checks, isolated candidate contexts, canarying, runtime snapshots, and last-known-good versions enables the system to reject faulty changes while keeping running flows operating on verified configuration.
