# Impact of server.overrides on Values Received by Clients

Spring Cloud Config Server can inject a shared group of properties for every Config Client via **spring.cloud.config.server.overrides**. This mechanism lets operators set platform-managed values, such as an environment code, operational contact information, or defaults that must remain consistent across applications.

These properties are delivered alongside each client's configuration and have high precedence by default. Therefore, if an application's repository or local configuration file declares the same key, the client typically receives the value from **server.overrides**. You can adjust the precedence behavior so applications are allowed to provide their own values in certain cases.

This lesson focuses on the practical impact of **server.overrides**: which values are sent to clients, when they beat other configurations, how to allow clients to replace values, and the limitations of this mechanism.

After this lesson, you can:

- Declare the **spring.cloud.config.server.overrides** property map on Config Server.
- Explain why the same override value appears across multiple Config Clients.
- Predict the value a client receives when a key is declared across multiple sources.
- Use placeholders to create default values customizable per application.
- Distinguish server overrides from the flags controlling precedence of remote property sources.
- Verify results on both Config Server and Config Client while avoiding treating overrides as an enforced security mechanism.

## 1. Where Is server.overrides Declared?

**server.overrides** is a Config Server feature. Operators declare a map of property name-value pairs in Config Server's own configuration:

~~~yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.company-code: "ACME"
          platform.support-channel: "#platform-support"
          feature.audit.enabled: true
          logging.level.root: INFO
~~~

When Config Server returns configuration for any application, those properties are included in the `Environment` the client receives. For example, **order-service**, **inventory-service**, and **payment-service** all receive:

~~~properties
platform.company-code=ACME
platform.support-channel=#platform-support
feature.audit.enabled=true
logging.level.root=INFO
~~~

The application name, profile, or label requested by the client does not alter the global scope of this map. If all three applications connect to a Config Server configured with the overrides above, they all receive those properties.

Distinguish two places of configuration:

- **spring.cloud.config.server.overrides:** declared on Config Server, applied across all Config Clients served by that server.
- **application.yml**, **order-service-prod.yml**, or similar files in the configuration repository: provide shared, application-specific, or profile-specific values from the configuration source that Config Server reads.

Overrides are a centralized server-layer mechanism. You do not need to copy the same property into every application file in Git for all clients to receive it.

## 2. How Do server.overrides Values Affect Clients?

By default, properties in **server.overrides** are placed at a high-precedence position for Config Clients. Standard Spring Boot mechanisms such as local configuration files cannot accidentally override them.

Suppose Config Server has:

~~~yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.region: "ap-southeast"
          platform.banner: "Managed by platform"
~~~

The configuration repository for **order-service** has:

~~~yaml
platform:
  region: "order-region"
  banner: "Order team"
  timeout: 2s
~~~

And the client's **application.yml** file has:

~~~yaml
platform:
  region: "local-region"
  banner: "Local development"
  timeout: 5s
~~~

With the default precedence policy, the client receives:

| Property | Value Received by Client | Winning Source |
|---|---|---|
| **platform.region** | **ap-southeast** | Config Server overrides |
| **platform.banner** | **Managed by platform** | Config Server overrides |
| **platform.timeout** | **2s** | order-service's own repository |

The two keys present in the overrides map receive the values supplied by Config Server. Keys not present in the map continue to be resolved according to the normal precedence order between remote property sources and local sources.

This is helpful when an organization needs certain values to remain consistent across many services. However, only include properties in the map that genuinely have global scope. Placing service-specific endpoints, timeouts, or feature flags into overrides can mask configuration specifically designed for an individual application.

## 3. Delivery Flow of Override Values

You can visualize the processing flow as follows:

~~~mermaid
flowchart TD
    A["Config Server configuration"] --> B["spring.cloud.config.server.overrides"]
    R["Git / configuration backend"] --> C["Remote property sources"]
    B --> D["Config Server builds Environment"]
    C --> D
    D --> E["Config Client receives Environment"]
    E --> F["Spring Environment merges property sources"]
    F --> G["@Value / @ConfigurationProperties / Environment"]
    G --> H["Application code uses the value"]
~~~

Config Server sends override properties along with the returned `Environment`. The client receives the property sources and Spring resolves values according to precedence order. When application code reads a key via **Environment**, **@Value**, or **@ConfigurationProperties**, it receives the winning value after resolution.

There are two separate steps to verify:

1. Whether Config Server included the override key and value in its response.
2. Whether the Config Client resolved the key to the expected value.

If the response from Config Server already contains the right value but the application behaves with a different value, inspect the client-side `Environment` and how application code reads or consumes the property.

## 4. Allowing Environment Values to Override server.overrides

In some cases, an organization wants **server.overrides** to act as a shared default while allowing each deployment environment to replace values via environment variables or system properties.

Spring Cloud Config documentation allows changing override precedence by setting **spring.cloud.config.overrideNone=true** in the remote repository. By default, this property is **false**. When applied, overrides behave more like default values, allowing applications to supply values through environment variables or system properties.

For example, in the remote configuration repository, such as **application.yml**:

~~~yaml
spring:
  cloud:
    config:
      override-none: true
~~~

Config Server still declares the shared value:

~~~yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.region: "default-region"
~~~

The production environment can supply the variable:

~~~text
PLATFORM_REGION=ap-southeast
~~~

Or use a JVM system property:

~~~bash
java -Dplatform.region=ap-southeast -jar order-service.jar
~~~

When the corresponding precedence mechanism is in effect, the client can receive **ap-southeast** instead of the default **default-region**.

Remember that **spring.cloud.config.override-none** is a setting retrieved from the remote repository, not a flag you can set locally at will to grant override permission. Verify behavior against the Spring Cloud version and configuration loading mode in use, especially when the application uses Config Data import instead of legacy config-first bootstrap.

## 5. Placeholders Create Shared Yet Customizable Values

An organization does not always want a hardcoded value applied to every application. You can use placeholders so the server supplies a default value while giving each client the ability to supply its own value.

For example, Config Server declares:

~~~yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.welcome-message: '\${app.welcome-message:Welcome from platform}'
~~~

The backslash before the Spring placeholder preserves the expression so it is resolved on the client side rather than evaluated prematurely on Config Server.

The **order-service** application can declare in its own configuration:

~~~yaml
app:
  welcome-message: "Welcome to order service"
~~~

When the client resolves **platform.welcome-message**, the placeholder reads **app.welcome-message** from the client's `Environment`. If an application does not declare that key, the default **Welcome from platform** is used.

| Client | app.welcome-message | Resolved platform.welcome-message |
|---|---|---|
| order-service | Welcome to order service | Welcome to order service |
| inventory-service | Welcome to inventory service | Welcome to inventory service |
| payment-service | Not declared | Welcome from platform |

This is a useful way to define a shared configuration contract while still letting each application supply its own data.

In YAML, you can use a single-quoted scalar as in the example to preserve the backslash. If declaring overrides in a properties file, escape the backslash according to properties syntax so the placeholder is not resolved prematurely.

## 6. Distinguishing server.overrides from allowOverride and Precedence Flags

These properties have similar names but solve different problems. Avoid treating them as a single switch.

| Property | Where Declared | Role |
|---|---|---|
| **spring.cloud.config.server.overrides** | Config Server configuration | Creates shared values sent to all Config Clients |
| **spring.cloud.config.override-none** | Remote repository | Adjusts overrides to act like defaults, allowing sources such as environment variables or system properties to supply their own values per Config Server docs |
| **spring.cloud.config.allow-override** | Remote property source | Grants permission for clients to override remote properties in config-first bootstrap |
| **spring.cloud.config.override-system-properties** | Remote property source | Controls whether system properties, environment variables, and command-line arguments can take precedence over remote properties |

In config-first bootstrap, remote property sources have higher precedence than local property sources by default. If you want the application to override remote properties, the remote property source must grant permission with:

~~~yaml
spring:
  cloud:
    config:
      allow-override: true
~~~

When **allow-override=true**, the following two flags determine the relative position of remote properties:

| Configuration | Outcome in config-first bootstrap |
|---|---|
| **override-none=true** | Remote properties have the lowest precedence; local sources, including config files, environment variables, system properties, and command line, can override them |
| **override-none=false**, **override-system-properties=true** | System properties, environment variables, and command line can override; local config files do not override remote properties |
| **override-none=false**, **override-system-properties=false** | System properties, environment variables, and command line can still override; local config files do not override remote properties |

The flags **allow-override**, **override-none**, and **override-system-properties** must be placed in the remote property source to control bootstrap precedence. Placing **allow-override** in a local file does not grant permission to override the remote property source.

These are the rules for config-first bootstrap as documented by Spring Cloud. For applications using modern Config Data import, check the documentation for your exact version and test actual property sources rather than applying all legacy bootstrap assumptions verbatim.

## 7. server.overrides Is Not a Security Enforcement Mechanism

The name **overrides** may lead operators to assume applications are forced to obey values set by the server. In reality, Spring Cloud Config distributes configuration data; it cannot force application code to consume that data.

A Config Client can:

- Read the key via Spring `Environment` and use the resolved value.
- Ignore that key and use a hardcoded value.
- Override or transform the value in application logic.
- Use a separate configuration source outside Spring `Environment`.

Accordingly, the official documentation notes that overrides cannot be strictly enforced. They provide helpful default behavior for Spring Cloud Config Clients that follow standard configuration mechanisms.

Do not use **server.overrides** as the sole security boundary for policies such as mandatory authentication, data access permissions, encryption, or transaction limits. Those policies must be verified and enforced at the application layer, Spring Security, gateway, or corresponding infrastructure layer.

Likewise, do not use the overrides map to distribute passwords, private keys, or tokens. Because the map applies to every client, a secret could be distributed more broadly than intended. Use a secret manager and identity-scoped secret injection mechanisms.

## 8. Which Properties Belong in overrides?

A property well suited for **server.overrides** typically has these characteristics:

- Meaningful to most or all Config Clients served by the Config Server.
- Has a platform-level or operations owner.
- Not deeply tied to the business logic of a single application.
- Contains no secrets or data requiring identity-based restriction.
- Has a review and notification process when values change.

Examples to consider:

| Property | Suitability | Reason |
|---|---|---|
| **platform.support-channel** | Suitable | Shared operational contact info |
| **platform.organization-code** | Suitable if all clients belong to the same organization | Shared identifier value |
| **logging.pattern.correlation** | Potentially suitable | Standardized correlation logging if all apps support it |
| **order.payment.timeout** | Not suitable for all clients | Belongs only to the order/payment domain |
| **spring.datasource.password** | Not suitable | Secrets must be provisioned per application |
| **security.authentication.required** | Should not rely solely on override | Mandatory policies must be enforced at the security layer |

If only a subset of applications need a value, consider configuring it per application/profile in the repository instead of placing it in the global map. That clarifies scope and reduces the risk of a single key change causing unintended side effects.

## 9. Verifying What Clients Actually Receive

When adding a key to **server.overrides**, verify both the Config Server response and the client-side `Environment`.

Example Config Server call:

~~~bash
curl --fail --show-error \
  "http://localhost:8888/order-service/prod/main"
~~~

In the response, find the property source containing the values sent by the server and inspect **platform.region**. The response structure contains the application, profile, label, version/state, and the list of property sources. The names and order of property sources identify which source provides the key.

If Actuator is enabled and secured, you can inspect the individual property on the client side:

~~~text
GET /actuator/env/platform.region
~~~

The **env** endpoint can expose configuration details, so only expose it on administrative networks, require authentication, and restrict access. Never enable the endpoint publicly just for debugging.

A useful test should include at least three competing values for the same key:

1. Value in **server.overrides**.
2. Value in the application's remote repository.
3. Value in the client's local file or environment variable.

Run the test under the default policy, then enable the override mechanism and compare the outcomes. Record the Spring Cloud version, configuration loading mode, and final property source so results are reproducible.

## 10. Changing overrides in a Multi-Instance Config Server Setup

If Config Server runs with multiple replicas, every replica must use the exact same **server.overrides** map. If instances have different maps, the same Config Client can receive different values depending on which instance serves the request.

Manage the overrides map as part of platform configuration:

1. Store changes in deployment configuration with review.
2. Identify affected applications and environments.
3. Deploy uniformly across all Config Server replicas.
4. Query the Config Server endpoint through each replica or access path under test.
5. Confirm clients receive identical values.
6. Monitor for errors after the change and keep the previous configuration ready for rollback.

Updating the map on Config Server does not guarantee that running clients immediately update values inside beans. Clients need an appropriate reload or refresh mechanism; beans that captured values at startup may require a refresh or restart depending on application design.

## 11. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Every client receives the same value | Key is in the global **server.overrides** map | Confirm whether global scope is intended |
| Local config cannot override | Overrides have high precedence by default | Check **overrideNone** in the remote repository and the configuration loading mode |
| Set **allow-override** locally but still cannot override | Permission must be granted in the remote property source for config-first bootstrap | Move the flag to the remote repository and verify the bootstrap mode |
| Placeholder is substituted on Config Server | Missing escape before the placeholder | Preserve the placeholder with a backslash before the dollar sign for client resolution |
| Client receives a different value than server response | Another property source or application logic interferes | Check secured **/actuator/env** and how app code reads the value |
| Config Server replicas return different values | Overrides are inconsistent across instances | Synchronize deployment configuration and check each replica |
| Changed override but bean keeps old value | Bean captured value at startup or has not refreshed | Check bean lifecycle, refresh scope, and restart requirements |
| Assumed override forces apps to follow policy | Treating config data as an enforcement mechanism | Implement mandatory checks in the application or security layer |

## 12. Self-Check

1. Is **spring.cloud.config.server.overrides** declared on Config Server or in each application's repository?
2. Why can a key in server overrides beat a same-named value in the remote repository and local `application.yml`?
3. What is the default value of **spring.cloud.config.overrideNone**, and what is its effect?
4. Why is it necessary to escape a Spring placeholder when declaring it in server overrides?
5. How does **allow-override** differ from **server.overrides**?
6. Why shouldn't server overrides be used to enforce authentication or authorization?
7. If you have three Config Server replicas, what must you verify to ensure clients receive consistent values?
8. Why should you check both the Config Server response and the client-side `Environment`?

Create a test Config Server with two keys in **server.overrides**. Place the same keys in the remote and local configuration files of a Config Client, then observe the final values. Next, try configuring **override-none** in the remote repository and use an environment variable to change the value. Finally, test an escaped placeholder so each client supplies its own message. Record the property sources and results in each run; use mock data and never real secrets.

## References

- [Spring Cloud Config — Property Overrides](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/property-overrides.html)
- [Spring Cloud Config — Using Bootstrap To Override Properties](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/using-bootstrap-to-override-properties.html)
- [Spring Cloud Commons — Overriding the Values of Remote Properties](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
