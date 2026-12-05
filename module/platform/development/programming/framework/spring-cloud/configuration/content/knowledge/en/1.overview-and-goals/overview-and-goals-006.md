# Distinguishing Startup Changes, Runtime Refresh, and Redeployment

In a system with multiple Spring Boot applications, configuration is commonly managed centrally using Spring Cloud Config. Applications fetch configuration from Config Server; Config Server reads data from a source such as Git and returns properties matching the application name, profile, and label requested by the client.

When a value in Git changes, running applications do not automatically change along with it. An application uses the new value only when it reloads configuration and the component consuming that value is capable of accepting the change. Therefore, before applying a change, determine which of three timing categories it belongs to: loaded at startup, refreshed within the running process, or requiring redeployment.

## 1. How Does Configuration Flow from Git to the Application?

Spring Cloud Config separates where configuration is stored from each application's source code:

- **Git** stores configuration files by application and environment, such as `order-service.yml`, `order-service-prod.yml`, or `application-prod.yml`.
- **Config Server** reads contents from Git, merges shared configuration with application-, profile-, and label-specific configuration, and serves them over HTTP.
- **Config Client** sends requests to Config Server and adds the received properties into Spring's `Environment`.
- **Beans** read properties from `Environment` when they are created, bound, or refreshed.

For example, a client can declare Config Server connection details using Spring Boot's Config Data API:

```properties
spring.application.name=order-service
spring.config.import=optional:configserver:http://config-server:8888
spring.cloud.config.profile=prod
spring.cloud.config.label=main
```

`spring.application.name`, profile, and label determine the configuration set the client requests. `optional:` lets the application continue starting if Config Server is unreachable; use this option only when the application has appropriate fallback values and starting without remote configuration is acceptable. If configuration from Config Server is mandatory, omit `optional:` so connection errors are detected immediately at startup.

With Spring Boot 2.4 and later, the common declaration is `spring.config.import`. Applications using the legacy bootstrap mechanism may require `bootstrap.yml` and the bootstrap starter. Choose the configuration loading approach compatible with the Spring Boot and Spring Cloud versions your project uses.

Overall flow:

```mermaid
flowchart TD
    A[Modify and commit configuration to Git] --> B[Spring Cloud Config Server reads Git source]
    B --> C{When does the application receive configuration?}
    C -->|Start a new process| D[Load Environment before creating beans]
    C -->|Receive refresh command| E[Update Environment inside the process]
    D --> F[Beans use configuration values]
    E --> G[Rebind or recreate supported beans]
    G --> F
    F --> H[Application handles requests]
```

A commit only updates the configuration source. It does not automatically restart processes, call refresh on every client, or guarantee that every running bean will change.

## 2. Startup Changes

At startup, Config Client reads configuration from Config Server and Spring builds the `Environment` before finishing creation of application beans. Beans then receive values from `Environment` via `@Value`, `@ConfigurationProperties`, or other configuration mechanisms.

If configuration in Git changes after the application has started, the current process keeps the loaded state until an appropriate update mechanism runs. Restarting the process causes the client to re-execute the configuration fetch step and beans are created with the new values.

Changes typically suited to startup loading include:

- HTTP port, bind address, or network settings read by the server when creating the server.
- SSL configuration, certificates, or infrastructure connections initialized once.
- Options affecting bean creation, auto-configuration, or bean registration conditions, such as `@ConditionalOnProperty`.
- Thread pool, connection pool, or external client settings when the underlying library does not support live updates.
- Properties read once inside a constructor or during initialization without a rebind or reconfiguration mechanism.

These are typical examples, not a fixed list. A component may support hot changes if the application or library exposes a safe reconfiguration API. Conversely, merely changing a property in `Environment` does not mean an already-initialized socket, pool, or bean will change on its own.

**How to apply:** update the configuration in Git, verify the right application/profile/label, and then restart the application or perform a rolling restart of instances. If only configuration data changed and the artifact remains compatible, you can restart the exact same application version without building a new image or releasing new source code.

## 3. Refreshing Configuration While the Application Is Running

Runtime refresh allows an active application to reload configuration and update supported beans. This reduces the need for restarts, though it does not apply to every property.

The process typically involves these steps:

1. Modify configuration and commit to the right Git branch or tag.
2. Config Server can read the new configuration version.
3. Send a refresh event to the client or broadcast an event via Spring Cloud Bus.
4. The client updates `Environment` and performs rebinding or refreshes beans in supported scopes.
5. Verify actual application behavior after the refresh.

### 3.1. Refreshing a Single Application with Actuator

An application can use Spring Boot Actuator together with Spring Cloud Context to expose a refresh endpoint. Example configuration to expose the endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

After configuring the endpoint and securing access, you can send a request:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

This endpoint instructs the client to refresh configuration in the current process. The response can list keys detected as changed. That result does not prove every component depending on those keys has been reconfigured successfully; also check logs, status, and application behavior.

### 3.2. Which Beans Receive Changes?

For beans using `@Value`, values are usually assigned when the bean is created. If the bean is a regular singleton, updating `Environment` does not automatically re-inject fields. `@RefreshScope` can be used so Spring recreates the bean target on refresh:

```java
@RestController
@RefreshScope
public class WelcomeController {

    @Value("${welcome.message:Welcome}")
    private String message;

    @GetMapping("/welcome")
    public String welcome() {
        return message;
    }
}
```

When a refresh succeeds, the target of a refresh-scoped bean is evicted from its cache. The next call through the proxy creates a new target and injects the current values. Therefore, target recreation may occur when the bean is next used, rather than necessarily at the exact moment the refresh request is sent.

With `@ConfigurationProperties`, Spring Cloud provides a mechanism to rebind properly managed configuration beans. For example, a bean with setters can receive updated values for mutable properties. For immutable, constructor-bound configurations or beans with complex initialization state, verify rebind capability and side effects before relying on refresh. If a bean or library does not support safe updates, restart the application.

Do not attach `@RefreshScope` indiscriminately to every bean. Recreating beans can reopen connections, reinitialize resources, or lose internal state. Apply it only to components with a suitable lifecycle that have been tested for recreation.

### 3.3. Refreshing Multiple Applications with Spring Cloud Bus

When multiple instances share Config Server, calling `/actuator/refresh` on each instance individually becomes hard to manage. Spring Cloud Bus broadcasts an event over a message broker so applications connected to the bus all receive the refresh event.

Implementation steps typically include:

- Adding the Bus integration matching the broker in use, such as RabbitMQ or Kafka.
- Configuring clients to connect to the same message broker system.
- Exposing the `busrefresh` endpoint via Actuator and securing the endpoint.
- Sending a refresh request to broadcast the event to instances participating in the bus.

Example request sent to an instance with the endpoint configured:

```bash
curl -X POST http://localhost:8080/actuator/busrefresh
```

The bus distributes the refresh event; each client must still be able to read the new configuration and have beans supporting updates for the change to take effect. The bus does not turn a startup-only property into a hot-reloadable property. Also monitor broker connection errors, instances failing to receive events, and refresh outcomes on each application.

### 3.4. Securing Endpoints and Configuration Data

The `refresh` and `busrefresh` endpoints can alter application behavior, so they must not be left open publicly. Expose only necessary endpoints, restrict access with authentication and authorization, and limit which networks can call them. Do not write sensitive information into logs or configuration inspection responses.

Do not store plain-text passwords, tokens, or private keys in the Git repository. Prefer a secret manager such as Vault or the deployment platform's secret management service; if using Spring Cloud Config's encryption mechanism, manage encryption keys separately and protect related endpoints. Repository and Config Server read permissions must also be scoped by environment and application.

## 4. When Is Redeployment Needed?

Redeployment means introducing a new application version or deployment configuration into the runtime environment. Depending on the platform, this may create new containers, replace images, update manifests, change environment variables, or execute a rolling deployment.

Redeployment is typically necessary when:

- Source code changes, adding new endpoints or business logic, or fixing application bugs.
- Dependencies, libraries, JDK, base image, or artifacts are upgraded.
- Platform-managed deployment configuration changes, such as environment variables, secret mounts, CPU/memory resources, or container arguments.
- Configuration that the application reads only at startup changes and operational procedures require creating new instances.
- Bean structure, auto-configuration conditions, or resources that cannot be safely reconfigured in the current process must change.

Redeployment usually entails starting new instances. During startup, Config Client fetches configuration according to the declared application, profile, and label. For changes residing solely in Git, releasing a new artifact is not strictly required: you can perform a rolling restart with the same artifact so instances reload configuration. If the image, source code, or manifest changed, deploy the corresponding version.

Prefer rolling deployments when the system must maintain availability. Check readiness/liveness probes, compatibility between old and new versions, and traffic-shifting order to avoid disrupting all instances at once.

## 5. Decision Matrix for Choosing the Application Method

| Change type | Common method | Reason and verification points |
|---|---|---|
| Message text, business thresholds, or feature flags designed for hot updates | Runtime refresh | Beans must support rebinding or be in refresh scope; verify values after refresh. |
| `@Value` fields in an ordinary singleton | Restart, or redesign the bean to support refresh | Injected fields do not automatically change just because `Environment` changes. |
| Server port, SSL, or resources created at startup | Restart | Infrastructure components are usually already initialized from the old values. |
| Properties controlling bean creation or auto-configuration | Restart | Bean creation conditions are usually evaluated during context initialization. |
| Source code, dependencies, or image | Redeploy | Processes need to run the new artifact. |
| Environment variables, manifests, or deployment-platform configuration | Update deployment and redeploy | Values are typically supplied to the process/container when instances are created. |
| Runtime configuration needing synchronization across many instances | Spring Cloud Bus if beans support refresh | Requires a broker, secured endpoints, and monitoring across all clients. |

These are guiding rules. The final decision depends on how the application reads properties and the update capabilities of the libraries in use.

## 6. Example of Choosing the Right Application Method

Suppose `order-service` is running with profile `prod`, label `main`. Config Server serves the file `order-service-prod.yml`:

```yaml
welcome:
  message: "Welcome to the order service"

checkout:
  timeout-seconds: 5

server:
  port: 8080
```

Consider the following three changes:

**Changing the welcome message.** If the controller uses `@RefreshScope` as in the example above, you can commit the new message and call refresh. If there are multiple instances and all participate in the Bus, you can broadcast an event via `busrefresh`. Then send a request to individual instances or check centralized monitoring to confirm the message changed.

**Changing the checkout timeout.** If `checkout.timeout-seconds` is bound to a rebindable `@ConfigurationProperties` bean and the executing component reads the updated value from that bean, a runtime refresh may suffice. If the timeout was copied into an HTTP client or pool initialized once, you need to reconfigure the client via an appropriate API or restart the application. Seeing the property appear in the refresh response does not prove the client's timeout actually changed.

**Changing `server.port`.** The server usually binds its socket to the port at startup. Refreshing `Environment` does not move the socket to a new port. You must restart instances while also updating health checks, service discovery, load balancers, or related deployment configs if they use that port as well.

If the change is adding a new endpoint to `order-service`, updating Git configuration cannot generate the code that handles the endpoint. You must build a new artifact and deploy a new application version.

## 7. Operational Workflow for a Configuration Change

A controlled workflow helps avoid cases where a commit succeeds yet the application still uses the old value:

1. **Identify the target configuration.** Verify `spring.application.name`, active profiles, and Git label of each client. Ensure you edit the right file and the right branch/tag that the client reads.
2. **Verify value sources.** Check shared configuration, application-specific configuration, and higher-precedence sources such as environment variables, JVM system properties, or command-line arguments. Properties from Config Server can be overridden depending on property source order and override policies; do not conclude effective values from Git contents alone.
3. **Classify the change.** Identify which beans or components consume the property. Choose runtime refresh if a safe rebind/recreation mechanism exists; choose restart if values are used at initialization; choose redeploy if a new artifact or deployment spec is needed.
4. **Apply within scope.** For runtime refresh, send the event to the target clients or via Bus. For restart/redeploy, roll out using an appropriate strategy, such as a rolling update.
5. **Verify results.** Check refresh logs, instance status, effective values safely, and business behavior. Monitor connection errors, readiness, error rates, and latency after the change.
6. **Prepare for rollback.** Record the previous configuration commit. If the change causes errors, restore configuration to a known-good version and then refresh or restart according to the property type. If source code or deployment specs also changed, roll back the corresponding deployment version as well.

## 8. Common Pitfalls

- **Committed to Git, but the application does not change:** the client has not received a refresh, has not restarted, Config Server has not read the new commit yet, or the client uses a different profile/label.
- **Refresh returns success, but behavior does not change:** the bean does not support rebinding, a singleton retains injected values, or a library copied the property into a resource created at startup.
- **Some instances update while others do not:** only a subset of clients was refreshed, the message broker had an issue, instances have not joined the Bus, or instances are reading different labels/profiles.
- **Value in Git is correct, but effective value differs:** an environment variable, JVM property, command-line argument, or higher-precedence property source is overriding it.
- **Application starts when Config Server fails, but runs with missing config:** the client uses `optional:configserver:` without a safe fallback value set.
- **Refresh disrupts a feature:** a recreated bean holds state or resources that require an explicit close/open sequence; evaluate its lifecycle before using refresh scope.

When governing centralized configuration, treat Git as the place for configuration versioning, Config Server as the distribution point, and refresh/restart/redeploy as change-application mechanisms with distinct lifecycles. Classifying properties properly and verifying after applying changes helps multiple Spring Boot applications receive consistent, traceable configuration with a clear rollback path.
