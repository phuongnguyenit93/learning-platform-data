# Configuring accept-empty and Behavior When an Application Is Not Found

Config Server receives configuration requests by application name, profile, and label. In some cases, a request reaches the server and is processed normally, but the repository has no properties matching the request. When that happens, Config Server can return an empty Environment instead of returning an HTTP error. This behavior is controlled by the <code>spring.cloud.config.server.accept-empty</code> property.

This choice directly affects how Config Clients start up and how teams detect mistakes such as a misspelled application name, a missing configuration file, or selecting the wrong source. If the server returns HTTP 200 with an empty property source list, a client may continue with local configuration or default values. That may suit some optional applications, but it is dangerous for services that require centralized configuration to connect to the right infrastructure or enforce security policies.

This lesson explains the meaning of <code>accept-empty</code>, distinguishes an empty Environment from shared configuration, describes responses when configuration is not found, and shows how to design fail-fast policies, validation, monitoring, and testing.

After this lesson, you will be able to:

- Explain <code>spring.cloud.config.server.accept-empty</code> and its default behavior.
- Distinguish an application without a dedicated file from a request that genuinely has no property sources.
- Compare an empty Environment response with HTTP 404.
- Identify scenarios where an application name is wrong yet the server still returns shared configuration.
- Coordinate Config Server policy with how Config Clients handle errors.
- Test and monitor for missing mandatory configuration.

## 1. How Config Server Handles Requests When Configuration Is Not Found

Config Clients typically send requests in the form:

~~~http
GET /{application}/{profile}/{label}
~~~

Example:

~~~http
GET /orders-service/prod/release-2026.11
~~~

Where:

- <code>application</code> is the application name, usually taken from <code>spring.application.name</code>.
- <code>profile</code> is the profile requested by the client, such as <code>dev</code>, <code>staging</code>, or <code>prod</code>.
- <code>label</code> is the branch, tag, or commit in the configuration source, typically Git.

Config Server uses these parameters to search for property sources in the repository. If found, the server returns an Environment object containing the request metadata and the configuration sources. If no matching sources are found, the outcome depends on the <code>accept-empty</code> policy.

The key point to understand is that Config Server is answering the question: **does the repository provide any configuration source for this request?** It does not inherently know whether an application requires specific business keys. A response containing property sources does not mean the application has received all required properties.

## 2. Meaning of accept-empty

The configuration property on Config Server is:

~~~yaml
spring:
  cloud:
    config:
      server:
        accept-empty: true
~~~

Under the common default behavior, <code>accept-empty</code> is <code>true</code>. When no matching configuration is found and the Environment has no property sources, the server accepts the request and returns an empty Environment, typically with HTTP 200 OK.

If set to <code>false</code>:

~~~yaml
spring:
  cloud:
    config:
      server:
        accept-empty: false
~~~

Config Server returns HTTP 404 Not Found when no configuration is found and the result would be an empty Environment. The client receives an HTTP status explicitly indicating that the request has no configuration.

Comparison table:

| Setting | When Environment Is Truly Empty | Meaning |
|---|---|---|
| <code>accept-empty: true</code> | Returns empty Environment, usually HTTP 200 | Request is accepted even without property sources |
| <code>accept-empty: false</code> | Returns HTTP 404 Not Found | Empty configuration result is rejected |

An illustrative empty response may look like:

~~~json
{
  "name": "unknown-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "propertySources": []
}
~~~

The actual structure may include additional metadata such as version or state depending on the backend and version. What matters is that the <code>propertySources</code> list is empty: no property sources were returned for the request.

With <code>accept-empty: false</code>, the same request without configuration sources receives HTTP 404. Clients and monitoring systems can distinguish missing configuration more clearly from successful requests.

## 3. No Dedicated File for an Application Does Not Necessarily Mean an Empty Environment

This is the most common source of misunderstanding.

In Spring Cloud Config, <code>application.yml</code> can supply shared configuration for multiple applications. Therefore, an application without a dedicated file can still receive configuration from shared sources.

Example repository:

~~~text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── inventory-service.yml
~~~

If a client sends:

~~~http
GET /payment-service/prod/main
~~~

even though the repository does not contain <code>payment-service.yml</code>, the server can still find <code>application.yml</code> or <code>application-prod.yml</code>. In that case, the Environment is not empty because shared property sources exist. <code>accept-empty: false</code> does not mean the server requires a dedicated file named after the application before returning configuration.

Example shared source:

~~~yaml
# application.yml
logging:
  level:
    root: INFO

platform:
  tracing-enabled: true
~~~

A new application without its own file can still receive these properties. This is useful when a team wants all new services to inherit platform defaults.

Conversely, only when the repository contains neither matching shared configuration nor a file for the requested application/profile can the Environment truly be empty. At that point, <code>accept-empty</code> determines whether the server returns an empty Environment or HTTP 404.

Therefore, distinguish three scenarios:

1. **No dedicated file, but shared configuration exists:** the server returns shared configuration; the Environment is not empty.
2. **Dedicated file or matching sources exist:** the server returns the corresponding property sources.
3. **No matching property sources at all:** the Environment is empty; behavior depends on <code>accept-empty</code>.

## 4. When Can an Application Be Considered Not Found?

There are several reasons a request fails to receive its expected dedicated configuration:

- The client sends the wrong <code>spring.application.name</code>.
- File names in the repository do not match the application name.
- The requested profile does not match conventions, e.g., <code>production</code> when files use the <code>prod</code> suffix.
- The label points to a branch or tag that does not contain the needed files.
- Files sit outside the directories declared in <code>search-paths</code>.
- The repository has neither matching shared files nor dedicated files.
- Configuration was moved to another repository, but Config Server routing was not updated.

Not all of these causes produce the same HTTP status. For example, a nonexistent label can cause the Git backend to fail when resolving the ref. An unreachable repository can trigger a backend error. Authentication, network, TLS, parsing, or Git fetch errors each surface differently.

<code>accept-empty</code> handles the case where resolution produces no property sources. It is not a general mechanism to turn every backend error into HTTP 404, nor does it replace checking labels, credentials, or Git connectivity.

### Wrong Application Name Yet Still Receiving a 200 Response

Suppose an application needs dedicated configuration from <code>orders-service-prod.yml</code>, but the client sends the name <code>order-service</code>. If the repository has <code>application.yml</code>, Config Server can return shared configuration with HTTP 200.

The application may then start with shared defaults while missing the warehouse URL, topic, or business limits for orders. That is a real configuration error even though the request was not empty.

Thus, HTTP 200 only confirms the server returned a successful response. It does not prove the application name is right or that the application received all required properties.

## 5. Configuring accept-empty on Config Server

Example Git backend configuration with a policy that rejects an empty Environment:

~~~yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        accept-empty: false
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
~~~

The <code>spring.cloud.config.server.accept-empty</code> property belongs on the Config Server side. It is not a Config Client setting.

You can set the value via an environment variable using Spring Boot's relaxed binding rules:

~~~text
SPRING_CLOUD_CONFIG_SERVER_ACCEPT_EMPTY=false
~~~

When deploying multiple Config Server instances, ensure every replica uses the same policy. If one instance sets <code>true</code> and another sets <code>false</code>, the same request may receive HTTP 200 or 404 depending on where the load balancer routes it. This makes behavior unpredictable and creates noise in monitoring.

After changing the configuration, verify the effective value loaded by each running instance. Do not check only the deployment manifest or intended environment variable.

## 6. Choosing Between true and false

No single value fits every system. The decision should be based on whether a request with no configuration is considered a valid state.

### When Accepting an Empty Environment

<code>accept-empty: true</code> can be useful when:

- Some new applications do not yet have dedicated configuration and only need shared defaults.
- Valid requests arrive during initial service onboarding or registration before the repository contains a dedicated file.
- Certain optional applications can run safely using controlled local configuration.
- The system has separate validation and alerting to catch applications missing required properties.

However, if an application receives an empty Environment and continues running, it may fall back to default values or local configuration. Choose this option only when those defaults are safe and verified.

### When Rejecting an Empty Environment

<code>accept-empty: false</code> is usually appropriate when:

- Every valid request must match at least one configuration source.
- Missing configuration is a deployment error that should be detected immediately.
- Services depend on centralized configuration for URLs, datasources, or security policies.
- The team wants to prevent applications from starting silently with unexpected default settings.

With this policy, requests with no property sources receive HTTP 404. Operations teams can detect misconfigured requests or missing configuration sooner.

### Decision Matrix

| Context | Recommended Direction | Rationale |
|---|---|---|
| Production service requiring mandatory configuration | <code>false</code> | Missing configuration sources should surface as an error |
| Experimental application that can run on safe defaults | Can use <code>true</code> | Allows requests that do not yet have dedicated configuration |
| Platform where new services are onboarded gradually | Decide based on shared policy and per-service validation | Shared files can cover the initial phase |
| Payment or critical data service | Usually <code>false</code> paired with validation | Avoids continuing with incomplete configuration |
| Personal development environment | Can use <code>true</code> if safe fallbacks exist | Increases flexibility during experimentation |

If a single Config Server serves both mandatory and optional applications, remember this is a server-level policy decision. Since <code>accept-empty</code> is shared globally, consider separating server groups or repositories along operational boundaries if two groups need markedly different behavior. Regardless of which policy you choose, applications still need to validate their own required keys.

## 7. Combining accept-empty with Config Client Startup Behavior

Two independent layers must be considered:

- Config Server decides how to respond when no property sources are found.
- Config Client decides whether to continue starting up when remote configuration cannot be retrieved.

With the Config Data API, a mandatory import looks like:

~~~yaml
spring:
  config:
    import: "configserver:http://config.internal:8888"
~~~

If Config Server returns HTTP 404 because <code>accept-empty: false</code>, the configuration fetch failure typically causes Config Data loading to fail and prevents the application from starting.

If the import has the <code>optional:</code> prefix:

~~~yaml
spring:
  config:
    import: "optional:configserver:http://config.internal:8888"
~~~

the client is allowed to continue when the remote source cannot be fetched under optional location semantics. That may allow the application to start even if the server returns an error, depending on the handler and integration version.

Therefore, setting <code>accept-empty: false</code> alone does not guarantee every client will fail fast. If a client declares the source optional, the team must verify the actual behavior of the version in use and ensure fallbacks are safe.

For projects using the legacy bootstrap context, you may encounter the <code>spring.cloud.config.fail-fast</code> property and different declarations. Distinguish the bootstrap model from the Config Data API, and do not copy settings between the two models without checking your Spring Boot and Spring Cloud versions.

### Behavior Combination Table

| Config Server | Config Client | Expected Outcome |
|---|---|---|
| <code>accept-empty: true</code>, returns empty Environment | Mandatory import | Request succeeds; client may continue without remote property sources |
| <code>accept-empty: false</code>, returns 404 | Mandatory import | Remote configuration loading fails; application typically fails to start |
| <code>accept-empty: false</code>, returns 404 | Optional import | Client may skip the remote source and continue; verify per version |
| Server network or Git error | Optional import | Client may continue without remote configuration; fallback must be safe |
| Server returns shared config but lacks required keys | Any | Client may still start; application-level property validation is needed |

This table shows that server and client policies must be designed together. Do not use optional imports simply to mask connection failures in production if the application cannot operate safely without centralized configuration.

## 8. Validating Required Keys on the Application Side

<code>accept-empty</code> only knows whether any property source exists. An Environment might contain a shared logging property while still missing a service URL, queue name, or credentials required by the application.

Therefore, applications should validate essential properties on startup. With <code>@ConfigurationProperties</code>, you can combine validation to make requirements explicit:

~~~java
@ConfigurationProperties(prefix = "orders.inventory")
@Validated
public class InventoryClientProperties {

    @NotBlank
    private String baseUrl;

    @NotNull
    private Duration timeout;

    // getters and setters
}
~~~

Validation annotations require appropriate dependencies, such as Jakarta Bean Validation and a corresponding implementation. Registering properties can use <code>@ConfigurationPropertiesScan</code> or <code>@EnableConfigurationProperties</code> depending on application structure.

If <code>orders.inventory.base-url</code> or <code>timeout</code> is missing, the application should fail startup with a clear property name in the error. Never include secret values in error messages. This catches even cases where Config Server returns HTTP 200 with shared configuration but lacks service-specific data.

You can categorize properties by criticality:

- **Required to start:** datasource URLs, primary dependency endpoints, identifier keys, or security settings.
- **Safe defaults available:** log levels, certain diagnostic limits, or observability values.
- **Feature-optional:** properties needed only when a given feature is enabled.

If an optional feature is enabled without its dependent configuration, validation should fail rather than letting errors surface later during request handling.

## 9. Testing accept-empty via Endpoints

Test using requests with known expected outcomes. For example, suppose a repository contains:

~~~text
config-repo/
├── application.yml
├── orders-service.yml
└── inventory-service.yml
~~~

Run a request matrix:

| Request | Expectation |
|---|---|
| <code>/orders-service/prod/main</code> | Should receive shared config and orders-specific config |
| <code>/inventory-service/prod/main</code> | Should receive shared config and inventory-specific config |
| <code>/unknown-service/prod/main</code> | May receive shared config if <code>application.yml</code> matches |
| <code>/unknown-service/prod/missing-label</code> | Depends on label resolution; do not treat as a pure accept-empty test |
| Request with no matching property sources at all | Empty Environment or HTTP 404 depending on <code>accept-empty</code> |

Use <code>curl -i</code> to inspect both status code and body:

~~~bash
curl -i http://localhost:8888/unknown-service/prod/main
~~~

With <code>accept-empty: true</code>, if the repository genuinely has no matching property sources, the result is typically HTTP 200 with an empty Environment. With <code>false</code>, the same situation returns HTTP 404.

To test the policy cleanly, use a dedicated test repository or label containing neither shared nor service-specific configuration. If <code>application.yml</code> is always present, a request for a dummy application can still receive the shared property source and will not exercise the empty Environment case.

Do not use a nonexistent label as a substitute for this test. An invalid label can trigger a Git ref resolution error before the server can produce an empty Environment result.

## 10. Observability and Alerting

Useful signals include:

- Count of requests receiving an Environment with empty <code>propertySources</code>.
- Rate of HTTP 404 responses from Config Server.
- Rate of Config Client startup failures caused by configuration fetching.
- Application/profile/label combinations requested in each environment.
- Required keys failing binding or validation.
- Differences in Git versions served across Config Server replicas.

Do not record sensitive property source contents in logs or metric labels. You can record application name, profile, label, property source count, status code, processing duration, and Git version if available without exposing sensitive values.

A generic Config Server health check does not replace configuration retrieval tests. The server may be alive and report healthy while a specific application lacks a file, label, or access permission. Maintain synthetic checks for a known set of application/profile/label combinations alongside per-client validation of required keys.

If running multiple Config Server replicas, verify policy and responses on each instance or through the load balancer. Discrepancies between replicas can cause the same request to alternate between 200 and 404.

## 11. Real-World Scenarios

### Scenario A: New Application Only Needs Shared Defaults

The team just created <code>catalog-service</code>. The repository has <code>application.yml</code> with logging, tracing, and some shared timeouts, but does not yet have <code>catalog-service.yml</code>.

The client requests <code>catalog-service/dev/main</code>. Config Server finds <code>application.yml</code> and returns the shared property source. This is not an empty Environment. The application can start if any other required properties are supplied by valid sources and validation passes.

Once the team adds dedicated configuration, the application begins receiving additional service-specific properties.

### Scenario B: Wrong Application Name Yet Still Receiving Shared Configuration

The pipeline for <code>orders-service</code> mistakenly passes <code>spring.application.name=order-service</code>. The repository has <code>application.yml</code>, while the dedicated file is named <code>orders-service.yml</code>.

The request may still return HTTP 200 with shared configuration. Because validation requires <code>orders.inventory.base-url</code> and <code>orders.events.topic</code>, the application catches the missing dedicated configuration right at startup. Request logs help the team spot that the application name was passed incorrectly.

### Scenario C: No Configuration at All

A test application queries an application that has not been created yet, and the test repository also has no <code>application.yml</code>. With <code>accept-empty: true</code>, the server returns an empty Environment. With <code>false</code>, the server returns 404.

If the client uses a mandatory import, the 404 response typically causes configuration loading to fail. If the client uses an optional import, the application may continue with local sources; the team should verify whether that behavior is acceptable in that environment.

### Scenario D: Git Backend Unreachable

Config Server cannot fetch the repository because a token expired. This is a backend error, not merely a missing application. <code>accept-empty</code> should not be used to hide Git errors; the server should report the repository access failure and the system should alert so credentials or connectivity can be restored.

## 12. Deployment Checklist

- [ ] Decided whether to accept an empty Environment and explicitly set <code>spring.cloud.config.server.accept-empty</code>.
- [ ] Understood that <code>application.yml</code> can cause requests for applications without dedicated files to still receive configuration.
- [ ] Distinguished requests with no property sources from nonexistent labels or Git backend errors.
- [ ] Synchronized the <code>accept-empty</code> value across all Config Server replicas.
- [ ] Aligned whether clients use mandatory or optional imports based on configuration criticality.
- [ ] Validated required keys on the application side using bean validation.
- [ ] Tested both empty Environment responses and HTTP 404 using an appropriate test repository/label.
- [ ] Monitored status codes, empty property sources, and startup failures.
- [ ] Protected logs and diagnostic endpoints from leaking secrets.
- [ ] Re-verified behavior after configuration changes or Spring Boot/Spring Cloud upgrades.

<code>accept-empty</code> is a Config Server response policy for when no matching property sources exist. It lets you choose how missing configuration manifests, but it cannot verify that an application name is right, cannot validate required business keys, and does not handle Git or network failures. Combining an explicit server policy, intentional client startup behavior, and application-side validation helps teams catch missing configuration at the right time instead of letting services run with an incomplete set of values.
