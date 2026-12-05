# optional:configserver: and Behavior When the Server Is Unreachable

Spring Cloud Config Client typically fetches configuration from Config Server during application startup. However, Config Server may be temporarily unreachable due to network issues, DNS, deployments, Git backend errors, or infrastructure failures. In that case, should the application continue starting up using local configuration or stop and wait for centralized configuration?

With Spring Boot's Config Data mechanism, the **optional:** prefix in the **spring.config.import** property determines how to handle a configuration source that cannot be loaded. Declaring **optional:configserver:** allows the application to continue the configuration loading process if Config Server is unavailable. Omitting the **optional:** prefix makes fetching configuration from Config Server mandatory; if the client cannot connect, startup fails.

This choice directly affects application availability and consistency. An application that starts up with local configuration may still lack endpoints, timeouts, security policies, or feature flags that are only declared in Config Server. Therefore, you must decide clearly which values can use defaults and which values are required before accepting traffic.

After this lesson, you will be able to:

- Explain the meaning of **optional:configserver:** in Spring Boot Config Data.
- Distinguish between optional imports and mandatory imports when Config Server is unreachable.
- Design local configuration that is safe enough when remote configuration is not loaded.
- Understand the difference between Config Data import and the legacy bootstrap mechanism.
- Choose retry, health monitoring, and troubleshooting approaches appropriate to the criticality of the configuration.

## 1. When Does Config Client Fetch Configuration?

Config Client connects to Config Server during startup to load remote property sources. In the modern configuration approach, Spring Boot uses Config Data import via the **spring.config.import** property. This approach was introduced in Spring Boot 2.4 and is currently the default method for connecting to Spring Cloud Config.

Example:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import: "optional:configserver:http://config-server:8888"
~~~

The application declares the name **order-service** and the Config Server address. The client sends a request by application, profile, and label to fetch the appropriate configuration. If no address is specified in the import or via the **spring.cloud.config.uri** property, the default address is **http://localhost:8888**.

When using Config Data import, you do not need to create a **bootstrap.yml** file just to declare Config Server. Spring Boot loads configuration in phases: first it loads configuration with the **default** profile to determine which profiles may be activated, then it loads additional configuration for the active profiles. Therefore, logs may show multiple requests to Config Server during a single startup; this is normal behavior.

The startup flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Spring Boot starts up"] --> B["Read spring.config.import"]
    B --> C["Config Client calls Config Server"]
    C --> D{"Server returns config?"}
    D -->|Yes| E["Load remote PropertySources"]
    D -->|No, optional import| F["Skip failed remote source"]
    D -->|No, mandatory import| G["Abort startup"]
    E --> H["Merge configuration and create beans"]
    F --> H
    H --> I["Application continues startup"]
~~~

## 2. What Does optional:configserver: Mean?

The **optional:** prefix marks the Config Server import as a non-mandatory configuration source for the Config Data loading process. The client still attempts to connect to Config Server. If the server is available, the application receives remote configuration as usual. If the server is unreachable, the client skips the failed import and continues with the remaining configuration sources.

Example:

~~~yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
~~~

If Config Server is running, Config Client might receive properties such as:

~~~yaml
order:
  fulfillment:
    endpoint: https://fulfillment.internal
    connect-timeout: 2s
~~~

If Config Server is unreachable at startup, properties that exist only in the remote source will not appear in the client's Environment. The application continues with the values present in local files, environment variables, command-line arguments, or other successfully loaded property sources.

The key point is that **optional does not automatically create default values**. It only allows skipping a configuration source that fails to load. If the application needs a property that only exists in Config Server, the application can still fail later when Spring creates beans, binds configuration, or runs validation.

For example, if a bean requires a mandatory endpoint, but the local configuration does not declare that property, Spring may report an unresolved placeholder error when creating the bean. Thus, an optional import does not guarantee the entire application will always start successfully; it only eliminates the mandatory failure originating from the unavailable import source itself.

## 3. When Omitting optional:, the Application Fails Fast

If centralized configuration is a mandatory requirement for the application to operate properly, omit the **optional:** prefix:

~~~yaml
spring:
  application:
    name: payment-service
  config:
    import: "configserver:http://config-server:8888"
~~~

With this declaration, Config Client must successfully load configuration from Config Server. If it cannot connect or fetch the requested configuration, startup fails. The application does not transition to a ready state with a potentially incomplete configuration set.

Comparing the two approaches:

| Scenario | Optional import | Mandatory import |
|---|---|---|
| Config Server is available | Loads remote configuration | Loads remote configuration |
| Config Server is unreachable | Skips import and continues loading other sources | Startup fails |
| Remote property has no local fallback | May fail later during binding or bean creation | Fails immediately during configuration loading |
| Suitable when | Safe local fallback exists or remote config is optional | Missing remote config prevents the application from operating properly |
| Main risk | Application may run with missing or default configuration | Application fails to start when Config Server has an outage |

Do not choose optional just to increase startup success rates. For payment, authentication, data processing, or critical infrastructure services, running with incomplete configuration can be more dangerous than failing to start.

## 4. Designing Intentional Local Fallbacks

If you want the application to keep running when Config Server is temporarily unavailable, declare safe fallback values in local configuration. Example:

~~~yaml
spring:
  application:
    name: catalog-service
  config:
    import: "optional:configserver:http://config-server:8888"

catalog:
  display:
    page-size: 20
    show-recommendations: false
  upstream:
    connect-timeout: 2s
~~~

These values give the application basic behavior when remote config fails to load. When Config Server is up, remote configuration can supply values by profile and application as designed.

You should categorize properties before deciding on a fallback:

| Configuration group | Should it have a local fallback? | Examples |
|---|---|---|
| UI or non-essential features | Usually yes | Page size, banners, display features |
| Bounded timeouts and retries | Yes, if defaults are safe | 2-second connect timeout, max 3 retries |
| Dependent service endpoints | Only when fallback endpoint is defined and controlled | Backup internal URL |
| Security policies and access control | Do not use permissive values when remote config is missing | Mandatory authentication, signature requirement |
| Secrets and credentials | Do not use empty strings or dummy secrets as fallback | Database password, API token |
| Financial limits or critical data | Fallback only when explicitly designed and approved | Transaction limits, retention policies |

A safe fallback must preserve the application's critical invariants. For instance, if remote security configuration fails to load, the application should not silently switch to bypassing authentication. If required credentials are missing, aborting startup may be the correct behavior.

Also pay attention to property source precedence. Remote values loaded via Config Data import can override values in the configuration document declaring the import according to Spring Boot rules. When the remote import is skipped, local values remain as the fallback source. Test both cases to ensure fallbacks are only used when intended.

## 5. Optional Is Neither a Cache Nor Automatic Server Recovery Waiting

A common misconception is that **optional:configserver:** will save the old remote configuration, automatically wait for Config Server to come back up, and backfill it later. This prefix does not provide a last-known-good cache, does not guarantee keeping a remote snapshot from a previous run, and does not create a background polling process to reload configuration automatically after the application has started.

When Config Server is unavailable at the time Config Data is loaded, the client skips that source and continues. If Config Server recovers later, the application does not automatically re-run the entire Config Data import process just because the server is back up. If configuration needs to be reloaded, there must be an explicitly designed mechanism, such as a protected and tested refresh, or an application restart/rolling restart.

Therefore, distinguish between:

- **Local fallback:** values pre-declared in configuration sources inside the application.
- **Cached remote configuration:** a remote snapshot intentionally saved via a separate caching mechanism.
- **Runtime refresh:** an operation instructing a running application to reload configuration and update supported beans.
- **Restart:** re-running the startup sequence and loading Config Data from scratch.

Do not call a local file a remote cache if that file is not synchronized and controlled by revision. The two sources can diverge over time and are not guaranteed to reflect the latest remote configuration.

## 6. Retry Is Different from Optional

If Config Server sometimes takes a few seconds to become ready during deployment, retry can help the client try again before concluding configuration cannot be loaded.

Retry and optional address two different policies:

- **Retry:** decides the number of retry attempts and the backoff interval between attempts when a request fails.
- **Optional:** decides whether skipping the configuration source is allowed if it ultimately cannot be loaded.

For mandatory configuration, you can use retry to wait for Config Server to recover within a bounded window, and still fail if all attempts are exhausted. This is the right choice when the application must not run without remote configuration.

Example retry configuration according to current Spring Cloud Config:

~~~yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1000
        max-interval: 2000
        multiplier: 1.1
~~~

The values above illustrate the attempt count, initial interval, maximum interval, and exponential backoff multiplier. In the Spring Cloud Config 5.1 documentation, retry is enabled with **spring.cloud.config.retry.enabled=true** and does not require a separate retry dependency. Prior to version 5.1, the retry mechanism required Spring Retry on the classpath; some older configurations also required spring-boot-starter-aop. Check the documentation for the exact release train version and dependencies you are using.

If the import is inside a profile-specific file, such as application-prod.yml, current documentation recommends placing the retry parameters as query parameters on the import URL itself. This ensures the retry parameters are available early enough during the Config Data phase loading that profile.

Do not expect retry and optional to magically form a complex fallback policy. Decide clearly: should the application be allowed to start when remote config cannot be fetched, or must it stop once retries are exhausted?

## 7. Distinguishing Config Data Import from Legacy Bootstrap

Spring Cloud Config projects can use two different configuration loading mechanisms.

| Mechanism | Declaration | Fail-fast control |
|---|---|---|
| Spring Boot Config Data (modern) | spring.config.import | Omit optional: to require remote config |
| Legacy bootstrap | bootstrap.yml and spring.cloud.config.uri | spring.cloud.config.fail-fast=true |

Legacy bootstrap example:

~~~yaml
spring:
  cloud:
    config:
      uri: http://config-server:8888
      fail-fast: true
~~~

To use legacy bootstrap, the project must enable bootstrap via a system/environment property or the **spring-cloud-starter-bootstrap** dependency, depending on version configuration. Merely creating a bootstrap.yml file without enabling the corresponding bootstrap mechanism does not mean the application will automatically use it.

With Config Data import, the equivalent of fail-fast is omitting the optional prefix. Do not arbitrarily mix the two mechanisms in the same application because they have different loading phases, property sources, and error controls.

## 8. Observing Config Server Status

When using optional, the application can start up successfully even if Config Server is unreachable. Therefore, a running process status is not sufficient to conclude that centralized configuration has been loaded.

Spring Cloud Config Client provides a Config Health Indicator to test loading configuration from Config Server. This health indicator can be disabled with:

~~~yaml
management:
  health:
    config:
      enabled: false
~~~

Do not disable the indicator just to keep the health endpoint always green. Choose readiness and liveness probes that match your operational policy:

- **Liveness:** checks whether the process is still running normally; avoid restarting continuously just because Config Server is temporarily unavailable.
- **Readiness:** determines whether the application is eligible to receive traffic. If the application started with fallback but lacks required configuration, readiness may need to stay unready.
- **Config health:** provides a signal about connectivity and remote config retrieval; understand that results are cached to reduce requests.

According to current documentation, Config Health Indicator caches results for performance, with a default TTL of 5 minutes, configurable via the **health.config.time-to-live** property in milliseconds. Because of caching, health status may not immediately reflect an outage that just started or just recovered.

You should explicitly record whether the application loaded remote config successfully or is running on fallback. You can record non-sensitive status or metrics such as configuration source, revision/label, and load timestamp. Do not log the entire Environment or secrets to prove configuration was loaded.

## 9. Multiple Config Server URLs and High Availability

If there are multiple Config Server instances, Config Client can be configured with multiple URLs or use service discovery depending on the connection mechanism. This allows the client to try another server when the first instance is unavailable.

Example using multiple URLs in the uri property:

~~~yaml
spring:
  cloud:
    config:
      uri: http://config-server-a:8888,http://config-server-b:8888
~~~

By current default, the client tries the URLs in order until a request succeeds. You can configure **spring.cloud.config.multiple-uri-strategy** to **connection-timeout-only** if you only want to move to the next URL when the server is down or the connection times out. This behavior applies to the URI list declared via the **spring.cloud.config.uri** property.

If multiple locations are declared in **spring.config.import**, imports are processed in declaration order and later imports take higher precedence. Read the documentation for your exact version regarding error handling and fail-fast for multiple imports; do not assume the multiple-uri-strategy mechanism of the uri property also applies to multiple locations in import.

Multiple URLs reduce dependence on a single Config Server instance, but they do not overcome shared failures in the Git backend, Redis backend, DNS, credentials, or network if all servers depend on the same failing component. Verify the actual independence of your redundancy points.

## 10. Choosing a Policy by Service Type

You can use the following questions to choose optional or mandatory:

1. Does the application have enough local configuration to perform minimal, safe behavior?
2. Which remote properties are required to create beans or open connections?
3. If fallback is used, could the application process data incorrectly, become insecure, or send requests to unintended endpoints?
4. Can the application wait for Config Server to recover within a bounded window using retry?
5. Does the readiness probe distinguish between running with remote config and running with local fallback?
6. Can the operations team detect, alert on, and restore configuration after an outage?

Example choices:

| Service | Suggested policy | Reason |
|---|---|---|
| Catalog or display content | Can use optional | Safe default values can be defined |
| Payment processing service | Usually mandatory | Should not run with missing limits or authentication policies |
| Public data read service | Depends on endpoints and limits | Can have fallback if it does not alter access permissions |
| Routing or authorization service | Mandatory or strictly controlled fallback | Misconfiguration can have wide impact |
| Batch processing worker | Depends on job impact | Must weigh the risk of running with stale or missing configuration |

There is no single choice that fits every service. The policy should derive from the impact of missing configuration, recovery capability, and business risk level.

## 11. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Application still starts even though Config Server is down | Import is marked optional | Check if remote config is required; remove optional if fail-fast is needed |
| Application starts and then fails creating a bean | Required remote property has no local fallback | Declare safe fallback or use mandatory import |
| Application starts with unexpected default values | Local fallback differs from remote config | Test both server up/down states and log source status |
| Server recovers but application still uses old/local values | Optional does not poll or reload after startup | Perform a controlled refresh or restart/rollout |
| Application stops immediately when server starts slowly | Mandatory import without retry | Configure retry with appropriate limits |
| Health still reports old status | Config Health Indicator caches results | Check TTL and result update timestamp |
| Service accepts traffic despite missing remote config | Readiness only checks process, not configuration conditions | Add readiness checks based on required configuration state |
| Misusing fail-fast with Config Data | Confusing legacy bootstrap property with optional prefix | Omit optional for Config Data import or use fail-fast for legacy bootstrap |

## 12. Self-Check

1. How does **optional:configserver:** differ from **configserver:** when Config Server is unreachable?
2. Why does optional not guarantee that the application will definitely start successfully?
3. If an application only has endpoints and credentials in Config Server, what can happen when an optional import is skipped?
4. How do retry and optional solve two different problems?
5. What mechanism is equivalent to fail-fast when an application uses Spring Boot Config Data import?
6. Why should optional not be treated as a remote configuration caching mechanism?
7. How should readiness and liveness reflect Config Server status?
8. Why do multiple Config Server URLs not guarantee system availability if all servers depend on a single failing Git backend?

Try running the same Config Client with two configurations: once using **optional:configserver:** and once using **configserver:**. Stop Config Server before starting the client, and observe the logs and startup result. Add a property that exists only remotely and check binding behavior when the optional import is skipped. Then add a local fallback, restart Config Server, and verify that remote configuration is loaded. Finally, try retry with a bounded wait time and check health/readiness to distinguish an application running on fallback from one that has fetched centralized configuration.

## References

- [Spring Cloud Config Client — Config Data Import, Fail Fast and Retry](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Cloud Config — Multiple Config Server URLs and Health Indicator](https://docs.spring.io/spring-cloud-config/reference/client.html)
