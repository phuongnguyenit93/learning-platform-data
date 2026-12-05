# Server Returns Configuration but Client Value Does Not Match Expectations

Config Server may return HTTP 200 and a valid Environment, yet the application still reads a different value than what the operator expects. The cause usually lies in one of the following steps: the client requested the wrong application/profile/label; property sources have a different precedence order than expected; another configuration source overrides the remote value; the client has not refreshed yet; or the received value does not bind to the bean as intended.

An effective diagnostic approach is to trace the same property end-to-end: check Config Server's response, see which property source supplies the value, determine the precedence order on the client side, and then inspect the value in the Spring Environment and the actual bean. Do not start by editing YAML right away; first determine which layer introduces the wrong value.

This lesson walks through that process with Spring Cloud Config Client and Server, covering application/profile/label, property source precedence, local overrides, Config Data import, refresh, binding, conversion, YAML collections, composite repositories, and Actuator diagnostic endpoints.

After this lesson, you will be able to:

- Call the Environment endpoint properly to confirm what Config Server is returning.
- Read the `propertySources` list and locate the source providing a property.
- Distinguish Config Server precedence order from client-side precedence order.
- Detect wrong application name, profile, label, or import configuration.
- Find environment variables, system properties, command-line arguments, or local files overriding remote config.
- Determine whether the client has not refreshed or the bean has not received the new value.
- Diagnose prefix, relaxed binding, data type, default, and collection issues.
- Inspect composite repositories and configuration revisions.
- Use Actuator, logs, and tests to verify the final value without exposing secrets.

## 1. Trace a Property From Server to Bean

A property passes through multiple layers before the application uses it:

~~~mermaid
flowchart TD
    A["Git / config backend"] --> B["Config Server EnvironmentRepository"]
    B --> C["Environment response"]
    C --> D["Config Client fetch"]
    D --> E["PropertySources in Environment"]
    E --> F["Precedence and overrides"]
    F --> G["Binder / @Value / ConfigurationProperties"]
    G --> H["Bean and runtime behavior"]
~~~

Break the problem into four questions:

1. **Does the server return the right data?** Check application, profile, label, and values in the response.
2. **Does the client receive that exact response?** Check URL, fetch logs, revision, and startup/refresh timing.
3. **Which property source wins?** Check sources with duplicate keys and their precedence order.
4. **Does the bean receive the right type and value?** Check prefix, binding, conversion, defaults, and bean lifecycle.

For example, Config Server returns <code>orders.reservation.timeout=2s</code>, yet the application reads <code>5s</code>. The remote response may be right while a local source wins; or the bean may have been created before a refresh and never updated. Comparing YAML files in Git alone will not reveal the root cause.

## 2. Call the Config Server Environment Endpoint Directly

Config Server exposes an endpoint of the form:

~~~http
GET /{application}/{profile}/{label}
~~~

Example checking `orders-service` with the `prod` profile and a specific release label:

~~~bash
curl --fail --silent --show-error \
  "https://config.internal/orders-service/prod/release-2026.11"
~~~

If no label is specified, Config Server uses the configured default label. For investigation, pass the label explicitly to avoid accidentally reading a changing default branch.

The JSON response has key fields:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": "orders-service-prod.yml",
      "source": {
        "orders.reservation.timeout": "2s"
      }
    },
    {
      "name": "orders-service.yml",
      "source": {
        "orders.reservation.timeout": "3s"
      }
    },
    {
      "name": "application.yml",
      "source": {
        "orders.reservation.timeout": "5s"
      }
    }
  ]
}
~~~

This is an example illustrating response structure. When inspecting a real response, verify:

- <code>name</code> matches the application requested by the client.
- <code>profiles</code> contains the expected profiles.
- <code>label</code> matches the branch, tag, or commit.
- <code>version</code> or revision metadata matches the release if provided by the backend.
- <code>propertySources</code> contains the property you are looking for.
- What value the <code>source</code> of each property source contains.
- Property source names help identify which file, context, or backend supplied the value.

If the response does not contain the property, investigate the server/repository and how application/profile/label are selected. If the response has the right value, shift investigation to the client side; editing Git again may not solve the problem.

Do not print the entire response into tickets or shared logs if the Environment contains decrypted secrets. When comparing, extract only the non-sensitive property or mask secret values.

## 3. Read the `propertySources` Order

In a Spring Environment, a property source with higher precedence is looked up first. In a Config Server response, the order of the <code>propertySources</code> list reflects the order in which the server assembled configuration sources for the Environment.

Suppose the response contains the same key across sources:

| Order in response | Property source | Value |
|---:|---|---|
| 1 | <code>orders-service-prod.yml</code> | <code>2s</code> |
| 2 | <code>orders-service.yml</code> | <code>3s</code> |
| 3 | <code>application.yml</code> | <code>5s</code> |

In this example, the value from the first source has the highest precedence among the returned property sources, so the server Environment value for <code>orders.reservation.timeout</code> is <code>2s</code>.

Do not look at only one specific file. Config Server can combine multiple files and contexts:

- Shared <code>application.yml</code>.
- Profile-specific shared <code>application-prod.yml</code>.
- Application-specific <code>orders-service.yml</code>.
- Application- and profile-specific <code>orders-service-prod.yml</code>.
- Additional sources from composite repositories or server-side overrides.

Actual ordering depends on repository configuration, profiles, and version. Use the Environment response as evidence rather than guessing from file names.

### Check Every Source Containing Duplicate Keys

Tabulate the values of the same property across the response:

| Source | Has property? | Value |
|---|---:|---|
| orders-service-prod.yml | Yes | 2s |
| orders-service.yml | Yes | 3s |
| application-prod.yml | Yes | 4s |
| application.yml | Yes | 5s |

From this table you can see the property is declared in multiple places. Decide which source should own that value and remove redundant declarations if they cause confusion. Keeping a value in one intentional place makes reviews and rollbacks easier.

## 4. Confirm the Application Name, Profile, and Label the Client Actually Uses

One of the most common causes is that the client requests a different Environment than the document the operator is inspecting.

Example configuration:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  cloud:
    config:
      label: release-2026.11
  config:
    import: "configserver:https://config.internal"
~~~

Check each value:

| Component | Source to verify | Common mismatch |
|---|---|---|
| Application | <code>spring.application.name</code> or configured Config Client name | Artifact name, service discovery name, and config name differ |
| Profile | <code>spring.profiles.active</code>, profile groups, or deployment environment | Pod is running `dev`/`staging` profile instead of `prod` |
| Label | <code>spring.cloud.config.label</code> | Client reads `main`/`master` while operator edited a release tag |
| Config Server URI | <code>spring.config.import</code> or client URI | Client points to a different server/cluster |
| Context path | URL, gateway, and server base path | Request hits a different route or gateway rewrites it incorrectly |

A dedicated Config Client name can be declared with the corresponding client property if the application does not use <code>spring.application.name</code> directly. Check the effective configuration and request URL rather than looking only at packaged config files.

### Profile Is Determined Before Fetching Remote Config

Config Client needs to know the application and profile to request an Environment. Do not expect a <code>spring.profiles.active</code> value located only inside the remote response to retroactively decide the profile used to make the very request that fetches that response.

Place the required profile in a bootstrap source available before Config Data import runs, such as environment variables or deployment configuration. Then check the <code>profiles</code> field in the response to confirm the client requested the right profile.

### Profile Groups and Additional Profiles

Spring Boot can activate multiple profiles via profile groups, <code>spring.profiles.include</code>, or deployment settings. In that case Config Server may receive multiple profiles and merge additional property sources. Inspect the actual active profile list instead of assuming only one profile is active.

## 5. Confirm Config Data Import Loaded the Right Source

With the Config Data API, clients typically declare:

~~~yaml
spring:
  config:
    import: "configserver:https://config.internal"
~~~

If the import has the <code>optional:</code> prefix:

~~~yaml
spring:
  config:
    import: "optional:configserver:https://config.internal"
~~~

the client can continue startup when Config Server is unreachable. The application may then run using local files, environment variables, or defaults that the operator assumed came from remote config.

Verification steps:

1. Confirm the import URI has the right host, port, scheme, and context path.
2. Confirm <code>optional:</code> was not left in unintentionally when remote config is required.
3. Check startup logs to see whether Config Server fetch succeeded or the source was skipped.
4. Check the application/profile/label sent by the client.
5. Confirm the response revision matches the expected release.
6. Check whether multiple Config Server imports or fallback URIs are configured.

If the project uses legacy bootstrap, verify clearly that the mechanism is still enabled and bootstrap properties are read at the right time. Do not mix Config Data API troubleshooting with legacy bootstrap without checking versions and dependencies.

## 6. Check Local Sources Overriding Remote Config

Even when Config Server returns the right value, the client may still use another value because a different property source has higher precedence.

Sources to check:

- Command-line arguments.
- Java system properties such as <code>-Dorders.reservation.timeout=5s</code>.
- Environment variables such as <code>ORDERS_RESERVATION_TIMEOUT=5s</code>.
- <code>application.yml</code> or profile files inside the artifact.
- External config files mounted into the container.
- Profile-specific local files.
- Test properties, <code>@DynamicPropertySource</code>, or <code>@TestPropertySource</code>.
- Default values in <code>@Value</code> placeholders or hardcoded assignments.

Example container deployment has:

~~~text
ORDERS_RESERVATION_TIMEOUT=5s
~~~

while Config Server returns:

~~~yaml
orders:
  reservation:
    timeout: 2s
~~~

The application may receive <code>5s</code> if the environment variable source has higher precedence in the current precedence setup.

### Inspect Value and Source in Actuator

If the endpoint is exposed and secured, you can query:

~~~http
GET /actuator/env/orders.reservation.timeout
~~~

The Environment endpoint can display the effective value and the property source supplying it, depending on version and masking configuration. Use this output to determine which property source wins.

Do not expose <code>/actuator/env</code> publicly. Sensitive values must be masked; grant detail-viewing permissions only to authorized operators.

### Spring Cloud Config Remote Override Policy

By default, remote property sources are typically protected from being overridden by local property sources. If you want local configuration to be allowed to override remote config, the server can grant permission via properties in remote configuration:

~~~yaml
spring:
  cloud:
    config:
      allow-override: true
      override-none: true
~~~

<code>allow-override</code> must be set in the remote property source according to Spring Cloud Config policy; placing it arbitrarily in local client config does not grant override permission on its own. <code>override-none</code> adjusts the extent to which local property sources are allowed to win. There are additional options related to system properties and command-line/environment overrides; check exact behavior against the Spring Cloud version in use.

Do not enable broad overrides just to fix one wrong property. First identify which source is overriding it and why that source exists. An unintended override can mask production configuration for a long time.

## 7. Check Server-Side Overrides and Composite Repositories

Config Server can add override values applied broadly across multiple applications via server configuration, such as <code>spring.cloud.config.server.overrides</code>. This can be a high-precedence source in the returned Environment.

If the response contains a different value from the Git file you are viewing:

1. Check <code>propertySources</code> to see whether there is a dedicated override source.
2. Check server-wide overrides and Config Server's own active profile configuration.
3. If using a composite repository, check each backend and the repository order.
4. Confirm which backends define the same property key.
5. Check whether all Config Server replicas have the same server-side configuration.

In a composite repository, a property may exist simultaneously in Git, Vault, or Consul. The configured repository order determines which source wins when keys collide. Do not assume Git always takes precedence over Vault or vice versa.

Record the property source name, backend, revision, and ordering to identify the winning source. If multiple backends own the same property, define clear ownership so edits in a lower-precedence backend do not silently fail to affect runtime.

## 8. Distinguish New Server Configuration From Stale Client Environment

Config Server returning a new value does not mean every running client has already received that value. Config Client typically loads configuration at startup; changes in Git do not automatically update beans across all instances without a refresh mechanism.

Example:

1. Client starts at 09:00 and receives timeout `3s`.
2. Operator updates Git at 09:10 to timeout `2s`.
3. Direct call to Config Server at 09:11 shows timeout `2s`.
4. Client still reads timeout `3s` because it has not re-fetched or applied a refresh.

Checks:

- Has the client received the refresh request or Bus event?
- Did the client re-fetch from Config Server successfully?
- Did the refresh use the right application/profile/label?
- Does the Environment after refresh contain the new property source?
- Was the bean reading the property rebound or recreated?
- Which instances in the cluster have not refreshed yet?

### Local Refresh

You can call the endpoint if the application exposes and secures it:

~~~http
POST /actuator/refresh
~~~

After the operation, check the response, logs, Environment, and beans. HTTP 200 from the endpoint does not by itself prove that all business components are using the new value.

### Refresh via Spring Cloud Bus

Bus refresh can broadcast an event to multiple clients:

~~~http
POST /actuator/busrefresh
~~~

A successfully published event does not mean every instance has finished fetching and rebinding. Track results per instance; if verification is needed, use metrics/logs or internal diagnostic endpoints.

## 9. Environment Changed but Bean Still Holds Old Value

An application may have updated the Spring Environment while a bean still holds the old value due to how the bean is created and managed.

Example:

~~~java
@Component
public class ReservationService {

    @Value("${orders.reservation.timeout:1s}")
    private Duration timeout;

    public Duration timeout() {
        return timeout;
    }
}
~~~

A regular singleton receives <code>@Value</code> when the bean is created. It does not automatically re-run injection whenever the Environment changes. For beans that need dynamic updates, use an appropriate refresh mechanism such as <code>@RefreshScope</code>, or use <code>@ConfigurationProperties</code> and verify rebinding behavior in the version in use.

Example:

~~~java
@Component
@RefreshScope
public class ReservationService {

    @Value("${orders.reservation.timeout:1s}")
    private Duration timeout;

    public Duration timeout() {
        return timeout;
    }
}
~~~

When a refresh scope is refreshed, the target bean may be recreated on the next access. That can trigger re-initialization of resources or connections; check side effects before applying it to heavy beans.

### Check Whether the Bean Actually Reads From the Environment

Common pitfalls:

- The bean copied the property once into a field or constructor.
- Static fields are not re-injected by Spring.
- Code calls <code>System.getenv()</code> directly instead of reading the Spring Environment.
- An object was instantiated manually with <code>new</code> so it is not managed by the Spring container.
- An application cache retains the old value after the bean was updated.
- An HTTP client/pool was created with the old timeout and does not reconfigure itself.

If the Environment is right but behavior is still wrong, inspect the actual beans and resources. Stop modifying Git files when the problem is object lifecycle.

## 10. Check Prefix, Property Name, and Relaxed Binding

Spring Boot supports relaxed binding across different property notations, but the prefix and data structure must still match the bean.

Configuration example:

~~~yaml
orders:
  reservation:
    max-attempts: 3
    connect-timeout: 500ms
~~~

Bean:

~~~java
@ConfigurationProperties(prefix = "orders.reservation")
public class ReservationProperties {
    private int maxAttempts;
    private Duration connectTimeout;

    // getters and setters
}
~~~

Things to check:

- Is the prefix exactly <code>orders.reservation</code>?
- Do fields have proper setters/getters or constructor binding?
- Is a property name misspelled, such as <code>max-attempt</code> instead of <code>max-attempts</code>?
- Is the bean registered via <code>@ConfigurationPropertiesScan</code> or <code>@EnableConfigurationProperties</code>?
- Is another bean using a different prefix or being injected by mistake?
- Is a custom converter or property editor altering type conversion?

If using <code>@Value</code>, the placeholder must also have the exact key. Example:

~~~java
@Value("${orders.reservation.max-attempts:1}")
private int maxAttempts;
~~~

If the property does not exist, the default <code>1</code> will be used. A reader may think the server returned <code>1</code>, when in reality the client did not find the property and the placeholder fell back to its default.

Distinguish clearly between “property exists with value 1” and “property is missing so it defaults to 1.”

## 11. Check Value Conversion and Units

A property can be fetched properly yet converted using rules different from what was expected.

Examples:

| Property | Value | Meaning to verify |
|---|---|---|
| <code>timeout</code> of type String | <code>2000</code> | Plain string with no unit |
| <code>timeout</code> of type Duration | <code>2000</code> | Unitless number is typically interpreted as milliseconds by default |
| <code>timeout</code> of type Duration | <code>2s</code> | Two seconds |
| <code>payload-size</code> of type DataSize | <code>10MB</code> | Ten megabytes |
| <code>enabled</code> of type boolean | <code>false</code> | Boolean false, not a missing property |

Use explicit units such as <code>2s</code>, <code>500ms</code>, <code>10MB</code> for <code>Duration</code> and <code>DataSize</code> types. If unitless numbers are used, confirm the default unit or annotations such as <code>@DurationUnit</code> in the code.

For enums, check constant names and converters. For numbers, check range and overflow. For booleans, check placeholders/defaults and override sources. Values in the JSON response may be strings, while the bean receives the converted type.

## 12. Check How Maps, Lists, and YAML Documents Merge

Not every YAML structure merges the way the author expects.

Shared configuration example:

~~~yaml
orders:
  retry:
    max-attempts: 3
    delay: 200ms
  endpoints:
    - https://node-a.internal
    - https://node-b.internal
~~~

Profile configuration:

~~~yaml
orders:
  retry:
    delay: 500ms
  endpoints:
    - https://node-prod.internal
~~~

When property sources are merged, maps/nested properties can receive values key by key from multiple sources, whereas lists in Spring Boot are typically replaced as a whole unit by the higher-precedence source rather than automatically appending elements from lower-precedence lists.

In the example, the endpoint list may end up containing only <code>https://node-prod.internal</code>, while <code>max-attempts</code> still receives `3` from the lower source and <code>delay</code> receives `500ms` from the profile source.

If you want to append to a list, explicitly design a merging mechanism or declare the complete list in the higher-precedence source. Do not assume YAML merge keys or anchor syntax can merge property sources across separate Config Server files.

Also check:

- YAML indentation.
- Quotes and scalar types.
- Duplicate keys within the same document.
- Using <code>spring.config.activate.on-profile</code> in the wrong context.
- YAML document separators <code>---</code> and parser behavior in the Config Server pipeline.
- Whether profile-specific file names follow conventions.

## 13. Identify Which Revision the Client Is Reading

A cluster may contain multiple instances started at different times or refreshed unevenly. As a result, the same service may temporarily run with different revisions.

Record the following details for each instance:

- Application name.
- Active profiles.
- Config label.
- Revision/commit if the backend returns metadata.
- Timestamp of the most recent fetch.
- Outcome of the most recent fetch/refresh.
- Which Config Server instance served the request.
- Effective values of a few non-sensitive properties.

If the server returns the right label while the client uses a different label, check client config and the deployment environment. If instances use the same label yet have different revisions, check mutable branches, Config Server's cache/working copy, load balancer routing, and repository replica state.

Prefer immutable labels such as commit hashes or release tags when exact reproducibility is needed. With a changing branch, two requests using the same branch name can receive different content at two points in time.

## 14. Use Actuator to Find the Final Value Source

Useful endpoints:

| Endpoint | Purpose |
|---|---|
| <code>/actuator/env/{property}</code> | Inspect the property value and related property sources |
| <code>/actuator/env</code> | Inspect the Environment and property sources |
| <code>/actuator/configprops</code> | Inspect beans bound from <code>@ConfigurationProperties</code> |
| <code>/actuator/refresh</code> | Trigger a refresh when the endpoint is exposed |
| <code>/actuator/health</code> | Verify application and dependency status via enabled health indicators |

Example configuration to show values only when authorized:

~~~yaml
management:
  endpoint:
    env:
      show-values: when-authorized
    configprops:
      show-values: when-authorized
~~~

Depending on the Spring Boot version, values may be masked or hidden by default. Keep endpoints on management networks, require authorization, and do not widen permissions just for quick debugging.

Compare results across three points:

1. Config Server Environment response.
2. Config Client Environment.
3. Bound beans in <code>/actuator/configprops</code> or via internal inspection code.

If server and client Environments match while the bean differs, focus on binding/lifecycle. If the client Environment differs from the server, focus on import, property precedence, refresh, or Config Client URI.

## 15. Selectively Increase Logging When Needed

You can temporarily raise logging for packages related to Config Client and Config Data:

~~~yaml
logging:
  level:
    org.springframework.cloud.config.client: DEBUG
    org.springframework.boot.context.config: DEBUG
~~~

Useful logger names and levels depend on the version. Once enough evidence is collected, return log levels to normal to avoid high log volume and unnecessary metadata exposure.

Look for:

- Which Config Server URI the client is calling.
- Requested application/profile/label.
- Whether the import was processed or skipped.
- Fetch success, retry, or failure.
- Loaded property sources.
- Whether refresh events were received and completed.
- Binding/conversion or validation errors.

Do not leave TRACE enabled long-term in production without reviewing what may be logged. Avoid logging response bodies, passwords, tokens, or Environment values.

## 16. Step-by-Step Diagnostic Procedure

When users report “server returns the right config but client reads the wrong value,” follow this sequence:

| Step | Check | Possible conclusion |
|---:|---|---|
| 1 | Call the Environment endpoint with explicit application/profile/label | Confirm server data |
| 2 | Search for the property across every property source | Identify the winning server source |
| 3 | Check revision, label, and Config Server instance | Detect branch/revision drift |
| 4 | Confirm client URI, application name, and active profiles | Detect wrong context in request |
| 5 | Check Config Data import and startup logs | Detect remote source not loaded |
| 6 | Check <code>/actuator/env/{property}</code> on the client | Identify winning client-side property source |
| 7 | Check env vars, system properties, command line, and local files | Find local overrides |
| 8 | Confirm client refreshed after the change | Detect stale Environment |
| 9 | Check <code>/actuator/configprops</code> and runtime beans | Detect binding/lifecycle issues |
| 10 | Check data types, defaults, maps/lists, and custom converters | Detect conversion/merge issues |
| 11 | Check composite repositories and server-side overrides | Detect backend precedence |
| 12 | Fix the right source, refresh a canary, and verify | Confirm result before rollout |

This workflow avoids editing the same property in multiple files without knowing which source actually takes effect.

## 17. Complete Investigation Example

Scenario: Config Server returns <code>orders.reservation.timeout=2s</code>, but `orders-service` still uses 5 seconds.

**Step 1: Confirm server.**

Call:

~~~bash
curl --fail --silent --show-error \
  "https://config.internal/orders-service/prod/release-2026.11"
~~~

The response includes property source <code>orders-service-prod.yml</code> with value <code>2s</code>.

**Step 2: Check client Environment.**

Call the secured internal endpoint:

~~~http
GET /actuator/env/orders.reservation.timeout
~~~

Suppose the response shows that the system environment property source supplies <code>5s</code>. From that, you identify the root cause as a local override, not Config Server.

**Step 3: Check deployment.**

Found variable:

~~~text
ORDERS_RESERVATION_TIMEOUT=5s
~~~

declared in the deployment manifest.

**Step 4: Decide ownership.**

If production should use the value from Config Server, update or remove the environment variable following the release process. If the environment variable is intentionally designed to override remote config, document that rule clearly in operations documentation.

**Step 5: Verify runtime.**

After the appropriate rollout or refresh, recheck the Environment and the bean. Confirm completion only when the effective value is 2 seconds and the business flow actually uses that value.

If <code>/actuator/env</code> already returns `2s` while the bean still uses `5s`, go back and inspect binding, <code>@RefreshScope</code>, rebinding, and resources created from the bean.

## 18. Commonly Misdiagnosed Issues

| Symptom | Common mistake | Proper check |
|---|---|---|
| Git has new value, server response is old | Assuming server always reads latest remote Git | Label, clone/refresh rate, revision, and server replicas |
| Server response is right, client Environment is old | Assuming an earlier startup HTTP 200 is enough | Client import, refresh, and property sources |
| Client Environment is right, bean is wrong | Continuing to edit YAML | Binding, bean lifecycle, and caches |
| Property is overridden | Searching only in Git | Env vars, system properties, CLI, local files, and server overrides |
| Profile-specific setting has no effect | Editing the wrong shared `application` file | Active profiles and request profile |
| Wrong label | Looking only at the branch in Git UI | Actual label in request/response |
| Duration has wrong unit | Changing numbers in YAML without checking Java type | Duration conversion and units |
| List drops elements | Expecting lists to append across sources | List replacement rules |
| Placeholder uses default | Thinking the server returned that default | Check whether the property exists |
| Bus refresh succeeds yet bean stays old | Assuming publisher HTTP 200 means all instances are done | Per-instance fetch/rebind results |

## 19. Checklist Before Concluding Config Server Returned the Wrong Config

- [ ] Called the Environment endpoint with explicit application, profile, and label.
- [ ] Checked <code>name</code>, <code>profiles</code>, <code>label</code>, and revision.
- [ ] Searched for the property across all property sources and identified the winning source.
- [ ] Verified Config Client is calling the right Config Server URI.
- [ ] Confirmed Config Data import is actually loaded.
- [ ] Checked environment variables, system properties, command line, and local files.
- [ ] Checked server-side overrides and composite repository order.
- [ ] Confirmed client fetched/refreshed after the latest change.
- [ ] Compared client Environment against Config Server response.
- [ ] Compared Environment against bound beans.
- [ ] Checked prefix, field names, converters, defaults, and validation.
- [ ] Checked map/list merge rules and YAML syntax.
- [ ] Checked revision and state across instances.
- [ ] Actuator endpoints are protected and secrets are masked.
- [ ] Logs do not record full Environments, tokens, or secrets.
- [ ] Refreshed or rolled out a canary and verified actual behavior before expanding.

When Config Server returns configuration but the application uses a different value, pinpoint the first place where the data diverges: server response, client Environment, or runtime bean. Check application/profile/label and property sources first, then look for local overrides, incomplete refreshes, or binding issues. Systematically comparing these three layers ensures you fix the true owning source of the property, avoid editing configuration in multiple places, and confirm the value the application is actually using.
