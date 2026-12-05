# Changing Configuration and Comparing Refresh, RefreshScope, and Restart

## 1. Project Objectives

In this project, you build a Spring Cloud Config Server that reads configuration from Git and a Spring Boot Config Client named `orders-service`. After the application starts with the `v1` value, you edit the configuration file, commit `v2`, and try three ways to apply the change:

1. **Refresh Environment**: reload configuration from Config Server and detect changed properties.
2. **`@RefreshScope`**: destroy the old target bean and create a new target on the next call.
3. **Restart the application**: recreate the ApplicationContext and all beans from scratch.

You will simultaneously observe `Environment`, a `@ConfigurationProperties` bean, a plain `@Value` bean, and a `@RefreshScope` bean. This lets you see how the same configuration change affects each bean type differently.

Expected results after changing `demo.message` from `v1` to `v2`:

| Approach | `Environment` | `@ConfigurationProperties` | Plain `@Value` bean | `@RefreshScope` bean |
|---|---|---|---|---|
| Git commit only | Still `v1` | Still `v1` | Still `v1` | Still `v1` |
| Call `POST /actuator/refresh` | `v2` | Rebound to `v2` | Keeps `v1` | Target recreated as `v2` on next call |
| Process restart | `v2` | `v2` | `v2` | `v2` |

The project uses non-sensitive demo values. In production, the refresh endpoint must be protected with authentication, authorization, and network policies.

## 2. Architecture and Directory Structure

The project has three parts:

```text
config-refresh-lab/
├── config-repo/                  # Git repository containing application.yml
│   └── application.yml
├── config-server/                # Spring Cloud Config Server
│   ├── pom.xml
│   └── src/main/
│       ├── java/.../ConfigServerApplication.java
│       └── resources/application.yml
└── orders-service/               # Spring Boot Config Client
    ├── pom.xml
    └── src/main/
        ├── java/.../
        │   ├── OrdersApplication.java
        │   ├── DemoProperties.java
        │   ├── StartupMessage.java
        │   ├── RefreshableMessage.java
        │   └── ConfigStateController.java
        └── resources/application.yml
```

Data flow:

```mermaid
flowchart LR
    G[(Git config-repo)] -->|application.yml, commit v1/v2| CS[Config Server :8888]
    CS -->|Environment response| CC[orders-service :8080]
    CC --> ENV[Spring Environment]
    ENV --> CP[@ConfigurationProperties]
    ENV --> P[Plain @Value bean]
    ENV --> RS[@RefreshScope proxy]
    CP --> API[/demo/state]
    P --> API
    RS --> API
    ENV --> API
    REF[POST /actuator/refresh] --> CC
    RESTART[Restart process] --> CC
```

## 3. Prepare Versions and Dependencies

Choose a Spring Boot release and a compatible Spring Cloud release train from the official compatibility table. Each Maven project uses `spring-boot-starter-parent` as its parent, sets `java.version` appropriate for the chosen release, and imports the Spring Cloud BOM so Spring Cloud dependencies use a unified version set; do not manually pick mismatched versions for Config Server, Config Client, and Spring Cloud Context.

Example parent and properties section in each `pom.xml`:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>COMPATIBLE_SPRING_BOOT_VERSION</version>
    <relativePath />
</parent>

<properties>
    <java.version>17</java.version>
    <spring-cloud.version>COMPATIBLE_SPRING_CLOUD_RELEASE</spring-cloud.version>
</properties>
```

Replace the two version placeholders with actual compatible versions before running Maven.

Example shared `dependencyManagement` section for both Maven projects:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Set `spring-cloud.version` to the release train compatible with the Spring Boot parent in use.

**Dependencies for Config Server**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

**Dependencies for Config Client**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

Actuator provides management endpoints, and Spring Cloud Context adds refresh capabilities. No separate refresh library is required.

## 4. Create the Git Configuration Repository

Create the `config-repo` directory and `application.yml` file:

```yaml
demo:
  message: "Hello from Git configuration v1"
  timeout: 2s
```

Initialize the repository and commit the first version. `git init -b main` requires Git 2.28 or later. Check with `git --version`. After initializing the repository, if commit identity is not configured on the machine, set a name and email specifically for the lab repository:

```bash
cd config-repo
git --version
git init -b main
git config user.name "Config Lab User"
git config user.email "config-lab@example.test"
git add application.yml
git commit -m "Add initial orders configuration"
```

If Git is older than 2.28, use `git init` followed by `git branch -M main` instead of `git init -b main`. The two `git config` commands above are repository-local settings; replace them with an appropriate name/email if needed.

Config Server will read this repository on the `main` label. For a local lab, you can use a `file:` URI. For example:

```text
Linux/macOS: file:///home/dev/config-refresh-lab/config-repo
Windows:     file:///C:/work/config-refresh-lab/config-repo
```

The path must be a valid URI using `/` separators and pointing to the Git repository directory. Replace `dev` or `C:/work` with the actual path on your lab machine.

When using a `file:` URI, Config Server works directly on the local repository instead of cloning into a separate working copy like remote Git. With a remote Git provider, Config Server uses `spring.cloud.config.server.git.refresh-rate`; the default `0` means fetching updates on every configuration request. If set to a positive number, changes may not appear until that refresh interval elapses.

## 5. Set Up the Config Server

Create the main class:

```java
package com.example.configserver;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@EnableConfigServer
@SpringBootApplication
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

`@EnableConfigServer` enables the HTTP Config Server.

Create `config-server/src/main/resources/application.yml`:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Set the `CONFIG_REPO_URI` environment variable before starting the server. In the previous Git step, the terminal was inside `config-repo`; return to the project root and change into the `config-server` Maven directory before running the command. If you opened a new terminal at `config-refresh-lab`, simply run `cd config-server`.

```text
# If continuing in the terminal currently in config-repo:
cd ..
cd config-server
```

Keep the terminal in `config-server`. PowerShell example:

```powershell
$env:CONFIG_REPO_URI = "file:///C:/work/config-refresh-lab/config-repo"
mvn spring-boot:run
```

Linux/macOS example:

```bash
export CONFIG_REPO_URI="file:///home/dev/config-refresh-lab/config-repo"
mvn spring-boot:run
```

If the project includes Maven Wrapper, you can replace `mvn` with `./mvnw` on Linux/macOS or `mvnw.cmd` on Windows.

### Confirm Config Server Reads Git Correctly

Call the Environment endpoint:

```bash
curl --fail-with-body \
  http://localhost:8888/orders-service/dev/main
```

On PowerShell, you can use `curl.exe` to invoke the actual curl binary:

```powershell
curl.exe --fail-with-body http://localhost:8888/orders-service/dev/main
```

The response should have `name` set to `orders-service`, profile `dev`, label `main`, and a property source containing `demo.message` with value `Hello from Git configuration v1`. If the endpoint does not return the expected payload, check the Git URI, label, filename, and Config Server logs before continuing.

## 6. Set Up the Config Client

Create `orders-service/src/main/resources/application.yml`:

```yaml
server:
  port: 8080

spring:
  application:
    name: orders-service
  profiles:
    active: dev
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

The import omits `optional:` so Config Server is a mandatory source at startup. This helps the lab fail fast if the server is unavailable. `refresh` is exposed only for local practice; never expose this endpoint publicly in production.

The main class enables scanning for `@ConfigurationProperties`:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

## 7. Create Three Bean Types to Observe

### Rebindable `@ConfigurationProperties` Bean

Create `DemoProperties.java`:

```java
package com.example.orders;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "demo")
public class DemoProperties {

    private String message = "local-default";
    private Duration timeout = Duration.ofSeconds(1);

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }
}
```

This is a mutable class with an implicit no-argument constructor and setters so Spring Cloud can rebind it when `EnvironmentChangeEvent` is published. In this lab, avoid Java records or constructor-bound `@ConfigurationProperties`: beans using constructor binding, including Java records, are not supported by Spring Cloud refresh rebinding.

### Plain `@Value` Bean

Create `StartupMessage.java`:

```java
package com.example.orders;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class StartupMessage {

    private final String message;

    public StartupMessage(
            @Value("${demo.message:local-default}") String message) {
        this.message = message;
    }

    public String getMessage() {
        return message;
    }
}
```

`message` is read when the bean is constructed. This is a normal singleton; Spring does not re-invoke the constructor just because the Environment changes. After a refresh, the `message` field on the existing instance still keeps the old value.

### `@RefreshScope` Bean

Create `RefreshableMessage.java`:

```java
package com.example.orders;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class RefreshableMessage {

    private final String message;

    public RefreshableMessage(
            @Value("${demo.message:local-default}") String message) {
        this.message = message;
    }

    public String getMessage() {
        return message;
    }
}
```

This bean is accessed through a refresh-scope proxy. When the refresh scope is invalidated, the old target is destroyed; the next call to `getMessage()` creates a new target and injects the current value from the Environment.

The class must not be declared `final` so class-based proxying can work. For beans using interfaces/JDK proxies, ensure the injection mechanism and proxy type match appropriately.

## 8. Create an Endpoint to Observe State

Create `ConfigStateController.java`:

```java
package com.example.orders;

import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigStateController {

    private final Environment environment;
    private final DemoProperties properties;
    private final StartupMessage startupMessage;
    private final RefreshableMessage refreshableMessage;

    public ConfigStateController(
            Environment environment,
            DemoProperties properties,
            StartupMessage startupMessage,
            RefreshableMessage refreshableMessage) {
        this.environment = environment;
        this.properties = properties;
        this.startupMessage = startupMessage;
        this.refreshableMessage = refreshableMessage;
    }

    @GetMapping("/demo/state")
    public Map<String, String> state() {
        return Map.of(
                "environment", environment.getProperty("demo.message", "missing"),
                "configurationProperties", properties.getMessage(),
                "plainSingleton", startupMessage.getMessage(),
                "refreshScope", refreshableMessage.getMessage(),
                "timeout", properties.getTimeout().toString());
    }
}
```

This endpoint returns only demo values for observation. Do not create a similar endpoint that dumps the entire Environment or secrets in production.

Run the client in another terminal:

```bash
cd orders-service
mvn spring-boot:run
```

On Windows:

```powershell
cd orders-service
mvn spring-boot:run
```

Call the endpoint:

```bash
curl http://localhost:8080/demo/state
```

Initial output looks like:

```json
{
  "environment": "Hello from Git configuration v1",
  "configurationProperties": "Hello from Git configuration v1",
  "plainSingleton": "Hello from Git configuration v1",
  "refreshScope": "Hello from Git configuration v1",
  "timeout": "PT2S"
}
```

If the values do not match, check the Config Server response, `spring.application.name`, active profile, and label before attempting a refresh.

## 9. Modify Configuration in Git

Open `config-repo/application.yml` and update `demo.message` to `v2`:

```yaml
demo:
  message: "Hello from Git configuration v2"
  timeout: 2s
```

Commit the change:

```bash
cd config-repo
git add application.yml
git commit -m "Change demo message to v2"
```

There is no need to restart Config Server for ordinary Git configuration file changes. With a local `file:` repository, Config Server reads the local repository directly. If using remote Git, Config Server must fetch the new revision according to `refresh-rate`; the default `0` fetches on every request. If a positive `refresh-rate` was configured, wait for that interval or adjust the lab configuration before checking.

Before refreshing the client, call Config Server directly:

```bash
curl --fail-with-body http://localhost:8888/orders-service/dev/main
```

Confirm the response now contains `Hello from Git configuration v2`. This step separates Git/Config Server issues from client-side refresh issues.

## 10. Observe State Before Refresh

Call the client again:

```bash
curl http://localhost:8080/demo/state
```

The output is still `v1` in all four fields. This is expected behavior: Config Client does not poll Config Server automatically to detect changes by default. Committing to Git only updates the source of truth; the Environment living inside the client process does not change on its own.

At this point you have verified:

- Git has the `v2` commit.
- Config Server returns `v2` for the matching application/profile/label.
- The running client still holds the Environment and bean state from the previous load.

## 11. Trigger Refresh on the Config Client

Send a POST request to the refresh endpoint:

```bash
curl --fail-with-body -X POST http://localhost:8080/actuator/refresh
```

On PowerShell:

```powershell
curl.exe --fail-with-body -X POST http://localhost:8080/actuator/refresh
```

The response is typically a list of changed keys, for example:

```json
["demo.message"]
```

Spring Cloud Context's refresh endpoint reloads configuration from external sources, diffs the Environment, and publishes change events. `@ConfigurationProperties` beans are rebound; `@RefreshScope` beans have their target cache cleared so they are recreated on the next call.

Call `/demo/state` again:

```bash
curl http://localhost:8080/demo/state
```

Expected output:

```json
{
  "environment": "Hello from Git configuration v2",
  "configurationProperties": "Hello from Git configuration v2",
  "plainSingleton": "Hello from Git configuration v1",
  "refreshScope": "Hello from Git configuration v2",
  "timeout": "PT2S"
}
```

This is the most important observation in the project:

- `Environment` received the new value.
- `DemoProperties` was rebound via `EnvironmentChangeEvent`.
- `StartupMessage` is a plain singleton whose field was injected at startup, so it remains `v1`.
- `RefreshableMessage` is invoked through a proxy; the old target was destroyed and a new target read `v2` on this call.

## 12. Understand `@RefreshScope` Accurately

`@RefreshScope` does not mutate fields on an existing object. It places the bean behind a proxy and manages the target like a cache:

1. On the first invocation through the proxy, the scope creates and caches the target.
2. On refresh, the target's cache entry is evicted and destruction lifecycle callbacks run on the old target.
3. The next invocation through the proxy creates a new target from the current Environment.

Therefore, a successful `POST /actuator/refresh` does not immediately instantiate new targets for every refresh-scoped bean. The target is initialized the next time the bean is used.

`@RefreshScope` fits beans that hold state initialized from configuration, such as a client connecting to a changing endpoint or a service wrapper capturing a timeout at initialization. However, not every resource can be safely refreshed. Certain bean types, such as `HikariDataSource`, are on Spring Cloud's default non-refreshable list; use supported reconfiguration mechanisms or controlled restarts instead.

Putting `@RefreshScope` on a `@Configuration` class also does not mean every bean declared inside that class automatically belongs to the refresh scope. If a dependent bean relies on configuration that gets recreated, examine the scope of the dependent bean itself and its dependency lifecycle.

## 13. Understand `@ConfigurationProperties` Rebinding

Spring Cloud publishes `EnvironmentChangeEvent` when the Environment changes. `@ConfigurationProperties` beans are rebound to pick up the new values.

In this project, `DemoProperties` has setters and a no-argument constructor, so the rebinder can update the `message` and `timeout` fields on the existing bean instance.

Keep several limitations in mind:

- Java records and constructor-bound beans do not support refresh rebinding.
- Rebinding mutates the existing object in place rather than replacing it with a brand-new instance.
- When a bean has multiple fields updated, concurrent readers may observe an intermediate state mixing old and new values.
- Collections may briefly become empty while the Binder updates them; if you need a consistent snapshot, consider `@RefreshScope`.
- Keys removed from the Environment are not always handled the same way as new values; if you need to disable a feature, use an explicit flag value rather than relying on key deletion.

For multi-field configurations that must change atomically, group them into a refresh-scoped bean or design an immutable configuration snapshot and swap the snapshot after validation succeeds.

## 14. Test Restarting the Application

Keep Git at `v2`. Stop the `orders-service` process with Ctrl+C. The terminal used to run the client in step 8 is still in the `orders-service` directory, so run Maven directly in that terminal:

```bash
mvn spring-boot:run
```

If you closed that terminal and opened a new one at the project root `config-refresh-lab`, navigate into the client directory once and then run Maven:

```bash
cd orders-service
mvn spring-boot:run
```

Once startup completes, call:

```bash
curl http://localhost:8080/demo/state
```

Expected output:

```json
{
  "environment": "Hello from Git configuration v2",
  "configurationProperties": "Hello from Git configuration v2",
  "plainSingleton": "Hello from Git configuration v2",
  "refreshScope": "Hello from Git configuration v2",
  "timeout": "PT2S"
}
```

Restarting recreates the ApplicationContext, so all singletons and refresh-scoped targets are instantiated fresh from the current configuration. It also re-runs the entire startup sequence, including dependency connections, cache warm-ups, listeners, and resource pools.

In production, restarts are typically performed via rolling deployments/orchestrators to replace instances in batches and maintain capacity. Never restart all replicas simultaneously unless the application has spare capacity or availability guarantees.

## 15. Compare the Three Mechanisms After the Project

| Criterion | Refresh Environment | `@RefreshScope` | Process Restart |
|---|---|---|---|
| Purpose | Reload property sources and publish change events. | Recreate targets of annotated beans. | Reinitialize the entire application. |
| Scope | The process's Environment. | Refresh-scoped beans in that process. | All beans/resources in the process. |
| `@ConfigurationProperties` | Rebinds on `EnvironmentChangeEvent` if supported by the bean. | Refresh scope can be used for beans needing consistent instance/snapshot replacement. | Bound fresh at startup. |
| Plain `@Value` bean | Does not update fields already injected into singletons. | Updated if the bean itself is in refresh scope. | Recreated and injected with new values. |
| When applied | Immediately after refresh fetches the new Environment. | New target created on the next call after cache eviction. | Once the new process starts successfully. |
| Impact | No process downtime, but transient intermediate state is possible. | Affects only scoped beans; review dependencies/lifecycle. | Startup time and potential disruption if not rolling. |
| Best suited for | Property changes where rebinding can be done safely. | Beans capturing state/config at initialization time. | Non-refreshable changes, rewiring, or global resources. |

Refresh Environment and `@RefreshScope` are usually used together. `@RefreshScope` does not fetch new configuration from Git on its own; it requires the Environment to be updated first. Restarting is the broader option because it rebuilds the entire process state.

## 16. Try Another Data-Type Change

Update both `message` and `timeout`:

```yaml
demo:
  message: "Hello from Git configuration v3"
  timeout: 5s
```

Commit, confirm Config Server returns `v3`, then call `/actuator/refresh`.

`DemoProperties.timeout` is converted by the Binder from the string `5s` into a `Duration`. In the JSON endpoint, `Duration.toString()` may return `PT5S`. That is the ISO-8601 representation of five seconds, not a data error.

If `timeout` is used to build an HTTP client or connection pool inside a plain bean's constructor, an Environment change will not automatically reconfigure that object. Place the client-initializing bean in refresh scope if the implementation supports safe recreation, or plan a restart.

## 17. Multi-Instance Experiment

Run two `orders-service` instances on different ports, such as `8080` and `8081`, with the same application/profile/label. Open two terminals in the `orders-service` directory. The first terminal uses the default port `8080`:

```bash
mvn spring-boot:run
```

The second terminal must override `server.port` to avoid a port conflict:

```bash
mvn spring-boot:run "-Dspring-boot.run.arguments=--server.port=8081"
```

The override command above uses the Spring Boot Maven Plugin; on PowerShell you can also run the exact quoted command as shown.

1. Start both instances while Git has `v1`.
2. Commit `v2`.
3. Call `/actuator/refresh` on instance `8080`.
4. Call `/demo/state` on both instances.

Instance `8080` will have the new Environment; instance `8081` will retain the old Environment until it is refreshed or restarted. The `/actuator/refresh` endpoint affects only the process that receives the request.

In multi-replica systems, you can send refresh requests to each instance individually. Spring Cloud Bus is an optional extension outside the tested steps of this project: this project has not added a Bus starter, configured RabbitMQ/Kafka, or verified broadcast events. To practice Bus, you must add `spring-cloud-starter-bus-amqp` or `spring-cloud-starter-bus-kafka`, configure the broker on all clients, expose/protect the Bus endpoint, and verify event delivery/acks along with the revision on every instance. Even when using Bus, you still need to monitor which instances processed the event and control refresh bursts.

## 18. Error Handling and Edge Cases

| Test Case | What to Observe | How to Handle |
|---|---|---|
| Config Server stopped before client startup | Mandatory import causes client startup to fail. | Start Config Server first; in production explicitly decide between required vs. optional fallback. |
| New Git commit but Config Server response is stale | Server is reading a different label or remote fetch has not updated. | Query the server endpoint directly, check label and `refresh-rate`. |
| POST refresh returns an error | Config Server unreachable, refresh context failure, or invalid property source. | Read client/server logs and verify Git response before retrying. |
| `Environment` changes but `@Value` bean does not | Plain bean retains the field injected at initialization. | Use `@ConfigurationProperties`, `@RefreshScope`, or restart as needed. |
| `@RefreshScope` bean fails on first call after refresh | Target constructor/initialization fails with the new values. | Check validation, dependencies, and refresh-scope logs. |
| `@ConfigurationProperties` does not change | Bean uses constructor binding/record or is not properly registered. | Use a suitable mutable bean or refresh scope; verify bean registration. |
| Some replicas still use `v1` | Only one instance received the refresh. | Refresh each instance or broadcast events via Bus. |
| Removed property still shows old value after refresh | Property removal handling has limitations and defaults may persist. | Use an explicit flag/value; inspect Environment and class-level defaults. |

## 19. Securing the Refresh Endpoint

`/actuator/refresh` can alter live configuration and trigger re-initialization of stateful beans. If unauthorized callers can reach this endpoint, they could alter application behavior or cause service disruption.

In production:

- Expose only truly necessary endpoints.
- Protect them with Spring Security, administrative roles, and strong authentication.
- Restrict management endpoints via internal networks, mTLS, or network policies.
- Audit requests: who triggered the refresh, when, which application/instance, and which revision was applied.
- Validate configuration revisions before issuing wide-scale refresh commands.
- Use Spring Cloud Bus only after adding and thoroughly testing the broker and dependencies; otherwise, refresh instances individually or use a controlled deployment controller when updating multiple instances.
- Never expose `/actuator/env`, `/actuator/configprops`, or secret values merely to support refresh workflows.

Spring Cloud Context's `/actuator/restart` endpoint is disabled by default in modern configurations. In production, perform restarts via your platform's rollout mechanism to ensure readiness checks, traffic draining, and clean rollbacks.

## 20. Process for Applying Configuration Changes in Production

A practical workflow for configuration releases:

1. Create a traceable configuration commit or tag.
2. Verify Config Server returns the expected application/profile/label/revision.
3. Validate required properties and data types.
4. Choose the mechanism: refresh, refresh-scoped bean, or rolling restart.
5. Apply to a canary instance first.
6. Check `/actuator/health`, logs, metrics, and business behavior.
7. Confirm the new revision on the canary before expanding rollout.
8. Update instances in batches; watch for bean re-initialization and connection pool errors.
9. If errors occur, roll back the Git label/commit or deploy a fixed configuration and refresh/restart per plan.
10. Record the final revision running on every instance.

Do not treat refresh as a guarantee that every change can be applied without disruption. Changes to listener ports, bean wiring graphs, non-refreshable datasources, or library-initialized resources may require a restart.

## 21. Project Completion Checklist

- [ ] Git repository `config-repo` has branch `main` and commit `v1`.
- [ ] Config Server serves `orders-service/dev/main`.
- [ ] Config Client loads `demo.message` and `demo.timeout`.
- [ ] Endpoint `/demo/state` displays values from Environment and all three bean types.
- [ ] Commit `v2` has been created in Git.
- [ ] Config Server directly returns `v2` before refreshing the client.
- [ ] Before refresh, the client still displays `v1`.
- [ ] After `/actuator/refresh`, Environment and `@ConfigurationProperties` show `v2`.
- [ ] The plain `@Value` bean still shows `v1` after refresh.
- [ ] The `@RefreshScope` bean shows `v2` on the subsequent call.
- [ ] After restart, all beans show `v2`.
- [ ] Tested at least one `Duration` change.
- [ ] Understood that the refresh endpoint affects only a single instance.
- [ ] Restricted management endpoints and kept secrets out of responses.

## 22. Self-Check Questions

1. Why does a Git commit not automatically change the Config Client's Environment?
2. What tasks does `/actuator/refresh` perform?
3. Why does a singleton bean using constructor `@Value` keep its old value after refresh?
4. Which event triggers Spring Cloud to rebind `@ConfigurationProperties`?
5. Why is a mutable class with a no-argument constructor suitable for this lab?
6. Do Java records using constructor binding support refresh rebinding?
7. How do a `@RefreshScope` proxy and its target bean differ?
8. When is a new target for a refresh-scoped bean instantiated?
9. Why might a bean initializing an HTTP client still use the old timeout even after the Environment changes?
10. When should you restart instead of refreshing?
11. Does `/actuator/refresh` automatically update every replica?
12. What measures are needed to keep the refresh endpoint safe in production?

After this project, you can update a property in Git, verify the revision through Config Server, refresh a Config Client, and observe the distinct effects on Environment, `@ConfigurationProperties`, plain singletons, and `@RefreshScope` — allowing you to choose between refresh and restart based on actual bean lifecycles.

## References

- [Spring Cloud Config – Quick Start and Client](https://docs.spring.io/spring-cloud-config/reference/): setting up Config Server, Config Client, and `spring.config.import`.
- [Spring Cloud Context – Application Context Services](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html): `EnvironmentChangeEvent`, `@ConfigurationProperties` rebinding, `@RefreshScope`, the refresh endpoint, and refresh limitations.
- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html): Git URI, local `file:` repositories, default labels, and `refresh-rate`.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing, securing, and managing Actuator endpoints.
