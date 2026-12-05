# Propagating Changes with Bus to a Service or an Instance

Spring Cloud Bus allows broadcasting a refresh event through a message broker and scoping that event to an exact instance or a group of instances. This lab sets up one Config Server and two running instances of the same `order-service` application. After modifying configuration in Git, we will refresh only instance A to prove instance B has not changed; then we will publish an event targeting all of `order-service` so both instances pick up the new version.

The key mechanism to observe is the **Bus destination**. A refresh command without a destination broadcasts to all applications participating in the Bus. An exact destination can target a single Bus ID; a pattern destination can target every instance of a service. Instances still process the event independently and asynchronously.

## 1. Expected Outcomes

After completing this lab, learners will be able to:

- Connect Config Server and multiple Config Clients to the same Spring Cloud Bus.
- Use RabbitMQ as the broker for the lab.
- Run two instances sharing the same application name but with distinct Bus IDs.
- Modify a property in Git and verify Config Server sees the new commit.
- Call the Bus refresh endpoint with an exact destination to update a single instance.
- Call the Bus refresh endpoint with a wildcard to update all instances of a service.
- Distinguish local refresh, targeted Bus refresh, and Bus-wide broadcast.
- Verify which instances applied the new release and diagnose routing issues.

~~~mermaid
flowchart TD
    G[(Git config repository)] --> S[Config Server]
    S <--> B[(RabbitMQ)]
    B <--> A[order-service A<br/>port 8081]
    B <--> C[order-service B<br/>port 8082]
    S -->|Config Data request| A
    S -->|Config Data request| C
    S -->|busrefresh destination| B
~~~

In this lab, Config Server acts as the event publisher. Both clients share the application name `order-service`, but each process has its own Bus ID.

## 2. Prepare Versions and Dependencies

Choose a compatible pair of Spring Boot and Spring Cloud release trains from the official compatibility matrix. Use the Spring Cloud BOM to manage Config and Bus versions; do not mix starter versions from different release trains.

Config Server requires these dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

Each Config Client requires:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

Import the Spring Cloud BOM in the dependency management section of both projects:

~~~xml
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
~~~

The `spring-cloud.version` value must belong to a release train compatible with the Spring Boot version in use. The lab does not mandate a fixed version; keep the same BOM across Config Server and Config Clients to prevent protocol or dependency mismatches.

## 3. Start RabbitMQ

Create a `docker-compose.yml` file in the lab directory:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:3-management
    container_name: config-bus-rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: configlab
      RABBITMQ_DEFAULT_PASS: configlab-local-only
    ports:
      - "5672:5672"
      - "15672:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 5s
      timeout: 5s
      retries: 12
~~~

Start it:

~~~bash
docker compose up -d
docker compose ps
~~~

The lab's RabbitMQ management UI can be accessed at http://localhost:15672. The credentials in the example are for local machine use only; never use this password in staging or production. If not using Docker, you can point the applications to a RabbitMQ broker provisioned for your test environment.

## 4. Set Up the Git Configuration Repository

Create separate working and bare repositories. Config Server will clone/fetch from the bare repository; we update the working tree and push new commits to the remote.

~~~bash
mkdir -p /tmp/spring-cloud-bus-lab/config-work
cd /tmp/spring-cloud-bus-lab/config-work
git init -b main
git config user.name "Config Bus Lab"
git config user.email "config-bus-lab@example.invalid"
~~~

Create `order-service.yml`:

~~~yaml
demo:
  message: "Hello from configuration release v1"
  release: "v1"
~~~

Make the initial commit and create the bare remote:

~~~bash
git add order-service.yml
git commit -m "Add order service configuration v1"
git init --bare ../config-repo.git
git remote add origin ../config-repo.git
git push -u origin main
~~~

Check the branch and remote:

~~~bash
git log --oneline --decorate
git --git-dir=../config-repo.git show-ref
~~~

In this lab, the repository contains only non-sensitive data. Never commit real API keys, passwords, or secrets.

## 5. Configure Config Server

Config Server startup class:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

Example `application.yml`:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    bus:
      id: "config-server:${server.port}:lab-origin"
    config:
      server:
        git:
          uri: "file:///tmp/spring-cloud-bus-lab/config-repo.git"
          default-label: main
          clone-on-start: true
          refresh-rate: 0
  rabbitmq:
    host: localhost
    port: 5672
    username: configlab
    password: configlab-local-only

management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
~~~

On Windows, change the Git URI to the form `file:///C:/spring-cloud-bus-lab/config-repo.git`. URIs use forward slashes. Adjust the path to match where your lab repository is located.

Important settings:

- **git.uri**: the bare repository Config Server reads.
- **default-label**: the default branch for the lab is `main`.
- **clone-on-start**: clones the repository when the server starts to catch errors early.
- **refresh-rate: 0**: lets the Git backend fetch on every request; suitable for labs to observe new commits immediately.
- **spring.cloud.bus.id**: unique identifier for Config Server; it does not collide with either client's ID.
- **busrefresh exposure**: exposes the write endpoint so Config Server can publish targeted refresh events.

Refresh events from Config Server are only propagated over the Bus when Spring Cloud Bus is enabled on both Config Server and the clients. All processes in the lab must connect to the same RabbitMQ broker and virtual host. The `busrefresh` endpoint is a write operation capable of altering the runtime state of many applications; expose it only on the management network and protect it with authorization in shared environments.

Start Config Server and verify:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/default/main
~~~

The Environment response must include a property source containing `demo.message` and `demo.release` with value `v1`. If the request fails, fix the Git URI or branch before starting the clients.

## 6. Configure Two Instances of the Same Config Client

Both processes will use the application name `order-service`. They differ in port and `INSTANCE_ID`. Setting an explicit Bus ID lets us know the exact destination to call.

Example `application.yml` for `order-service`:

~~~yaml
server:
  port: ${SERVER_PORT:8081}

spring:
  application:
    name: order-service
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main
    bus:
      id: "${spring.application.name}:${server.port}:${INSTANCE_ID:local}"
  rabbitmq:
    host: localhost
    port: 5672
    username: configlab
    password: configlab-local-only

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

The Config Data import above is mandatory. If Config Server is unavailable when a client starts, the client will fail to boot. This is appropriate for the lab since Config Server is a required configuration source.

Do not put `demo.message` or `demo.release` in the client's local `application.yml`. These keys must come from Git Config Server so refresh behavior can be observed.

### 6.1. Register Configuration Properties

Create the application class:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderServiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderServiceApplication.class, args);
    }
}
~~~

Create a mutable bean so Spring Cloud Context can rebind it after refresh:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "demo")
public class DemoProperties {

    private String message;
    private String release;

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public String getRelease() {
        return release;
    }

    public void setRelease(String release) {
        this.release = release;
    }
}
~~~

Create an endpoint returning some non-sensitive values:

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoConfigController {

    private final DemoProperties properties;

    @Value("${INSTANCE_ID:unknown}")
    private String instanceId;

    @Value("${spring.cloud.bus.id}")
    private String busId;

    public DemoConfigController(DemoProperties properties) {
        this.properties = properties;
    }

    @GetMapping("/demo/config")
    public Map<String, String> config() {
        return Map.of(
            "instanceId", instanceId,
            "busId", busId,
            "message", properties.getMessage(),
            "release", properties.getRelease()
        );
    }
}
~~~

This endpoint returns only the release marker and dummy lab message. Never create an endpoint returning the full Environment or secrets to debug refresh.

## 7. Run Two Instances with Different Bus IDs

Open two terminals in the `order-service` project. Run each instance with its own port and instance ID.

Terminal A:

~~~bash
INSTANCE_ID=node-a SERVER_PORT=8081 ./mvnw spring-boot:run
~~~

Terminal B:

~~~bash
INSTANCE_ID=node-b SERVER_PORT=8082 ./mvnw spring-boot:run
~~~

On Windows PowerShell, set environment variables in each separate window:

~~~powershell
$env:INSTANCE_ID = "node-a"
$env:SERVER_PORT = "8081"
.\mvnw.cmd spring-boot:run
~~~

In the second PowerShell window, use `node-b` and `8082`. If using an IDE, configure two Run Configurations with different environment variables.

The two instances must have:

| Property | Instance A | Instance B |
|---|---|---|
| spring.application.name | order-service | order-service |
| server.port | 8081 | 8082 |
| INSTANCE_ID | node-a | node-b |
| spring.cloud.bus.id | order-service:8081:node-a | order-service:8082:node-b |
| Git label | main | main |

The Bus ID is an instance's routing identifier. Every instance must have a unique ID. If two processes share the same Bus ID, self-event filtering may cause events to be ignored or misrouted.

## 8. Verify Initial State

Query the config-viewing endpoint on both instances:

~~~bash
curl --fail --silent --show-error http://localhost:8081/demo/config
curl --fail --silent --show-error http://localhost:8082/demo/config
~~~

Expected output:

| Instance | Bus ID | demo.release | demo.message |
|---|---|---|---|
| A | order-service:8081:node-a | v1 | Hello from configuration release v1 |
| B | order-service:8082:node-b | v1 | Hello from configuration release v1 |

If either instance fails to start or lacks the demo keys, check Config Data import and Config Server first. Do not send Bus events while the initial state is inconsistent.

## 9. Modify Configuration in Git

In the `config-work` working tree, update `order-service.yml` to release `v2`:

~~~yaml
demo:
  message: "Hello from configuration release v2"
  release: "v2"
~~~

Commit and push:

~~~bash
git add order-service.yml
git commit -m "Publish order service configuration v2"
git push origin main
~~~

Verify Config Server sees the new release:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8888/order-service/default/main
~~~

In the Environment response, confirm the property source has `demo.release` set to `v2` and the matching `demo.message`. Proceed only once Config Server serves the updated snapshot.

At this point, both clients will still display `v1` because no refresh event has been sent yet. Call again:

~~~bash
curl --fail --silent --show-error http://localhost:8081/demo/config
curl --fail --silent --show-error http://localhost:8082/demo/config
~~~

The pre-refresh output must still be `v1` on both A and B. This cleanly separates changes in Git/Config Server from runtime updates on the clients.

## 10. Refresh Exactly One Instance

Config Server has the Bus starter and exposes the `busrefresh` endpoint. Send a POST request with the destination set to instance A's full Bus ID:

~~~bash
curl --include --request POST \
  http://localhost:8888/actuator/busrefresh/order-service:8081:node-a
~~~

The destination is a **path segment**, not a query parameter. The endpoint form is:

~~~text
POST /actuator/busrefresh/{destination}
~~~

With the configured ID, only the instance whose Bus ID matches `order-service:8081:node-a` processes the refresh event. Other instances receive the Bus message but ignore an event addressed to node A.

Wait for the broker to deliver the event, then call both endpoints again:

~~~bash
curl --fail --silent --show-error http://localhost:8081/demo/config
curl --fail --silent --show-error http://localhost:8082/demo/config
~~~

Expected output:

| Instance | Release Before | Release After | Result |
|---|---|---|---|
| A: node-a | v1 | v2 | Refreshed |
| B: node-b | v1 | v1 | Did not process refresh meant for A |

To refresh only instance B, change the destination to B's Bus ID:

~~~bash
curl --include --request POST --url 'http://localhost:8888/actuator/busrefresh/order-service:8082:node-b'
~~~

After the event is processed, B moves from `v1` to `v2`; A stays on `v2` since it was refreshed in the previous step.

This is an optional test branch to confirm B can be targeted individually. To follow the main flow of the next section cleanly, skip this command so B remains on `v1`.

This is the core experiment of the lab. If both move to `v2`, check whether the destination was omitted or used a wildcard. If neither instance changes, inspect the Bus broker, Bus IDs, and event-reception logs.

## 11. Refresh All Instances of a Service

Next, update Git to release `v3`:

~~~yaml
demo:
  message: "Hello from configuration release v3"
  release: "v3"
~~~

Commit and push:

git add order-service.yml
git commit -m "Publish order service configuration v3"
git push origin main
~~~

Verify Config Server returns `v3` before publishing the event. Then send a Bus refresh to a pattern matching every instance whose ID starts with `order-service`:

~~~bash
curl --include --request POST \
  'http://localhost:8888/actuator/busrefresh/order-service:**'
~~~

Spring Cloud Bus uses a `PathMatcher` with colon delimiters. The pattern `order-service:**` targets every instance of `order-service`, regardless of the trailing ID segments.

Expected output after the event is processed:

| Instance | Release Before | Release After |
|---|---|---|
| A: node-a | v2 | v3 |
| B: node-b | v1 (or v2 if you ran the individual test for B) | v3 |

Compare this with broadcasting without a destination:

~~~bash
curl --include --request POST \
  http://localhost:8888/actuator/busrefresh
~~~

A command without a destination broadcasts refresh to all applications participating in the Bus, including other services and Config Server itself if they participate in the Bus. In production, prefer the narrowest destination that satisfies the goal to minimize unnecessary refreshes.

## 12. Distinguish Three Types of Refresh

| Invocation | Scope | When to Use |
|---|---|---|
| POST /actuator/refresh | Only the process receiving the HTTP request | Local refresh testing or operating a single instance directly |
| POST /actuator/busrefresh/{destination} | Instance or group of instances matching the destination | Selective updates |
| POST /actuator/busrefresh | All applications participating in the Bus | Shared configuration changes or intentional fleet-wide refreshes |

The `busrefresh` endpoint triggers the refresh mechanism on nodes receiving the event: invalidating the `RefreshScope` cache and rebinding `@ConfigurationProperties` beans. Bus does not send a fixed Environment snapshot for all nodes to apply simultaneously; each client calls Config Server to fetch its own configuration.

## 13. How Bus ID Is Determined When Not Explicitly Set

If `spring.cloud.bus.id` is not configured, Bus derives an ID from the environment. The default ID has the form `app:index:id`:

- `app` is `vcap.application.name` if present, otherwise `spring.application.name`.
- `index` is resolved in order from `vcap.application.instance_index`, `spring.application.index`, `local.server.port`, `server.port`, or `0`.
- `id` is taken from `vcap.application.instance_id` if present; otherwise Bus generates a random value.

Because the trailing segment can change across runs, do not guess an ID from application name and port and send an incomplete destination when targeting a specific process. Read the startup logs or configure an explicit `spring.cloud.bus.id` for every instance.

In container/orchestrator environments, you can use the pod name or instance UID as the trailing segment of the ID. Ensure uniqueness across the Bus scope.

## 14. Track Events and Confirm Completion

Bus delivers events asynchronously. The HTTP response from the `busrefresh` endpoint only confirms that the publish request was accepted on the sender side; it is not an acknowledgement that every target client refreshed successfully.

In this lab, use the release marker to verify:

1. Config Server's Environment response reflects the new release.
2. Target instances return the new release at `/demo/config`.
3. Non-target instances retain the old release in the targeted test.
4. For a service-wide target, all `order-service` instances return the new release.
5. Client logs show reception and processing of the refresh event.

In real systems, you can export metrics or health details containing only the config release ID, label/commit metadata, and timestamp of the latest refresh. Do not expose the full Environment or secrets for observability.

## 15. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `busrefresh` endpoint returns 404 | Missing Bus starter, Actuator, or endpoint exposure | Check dependencies and management exposure on Config Server |
| Endpoint returns 401/403 | Security policy blocks write operations | Grant appropriately scoped operational permissions; never expose publicly |
| Both A and B refresh when targeting A | Destination omitted, overly broad pattern, or duplicate IDs | Check the destination path and actual Bus ID of each node |
| Neither node refreshes | Config Server or clients are not connected to the same broker | Check Bus starter, RabbitMQ connection, and queue bindings |
| A does not refresh while B does | Wrong destination ID or misconfigured IDs on the two instances | Compare IDs in logs and the `/demo/config` endpoint |
| Both receive the event but values stay at v1 | Config Server has not fetched the new commit or clients use another label | Check Environment endpoint, Git refs, and `spring.cloud.config.label` |
| Only part of service-wide instances reach v3 | Instance offline, broker error, or event not yet processed | Check individual nodes, broker, and perform controlled retries/restarts |
| Refresh succeeds but bean stays unchanged | Bean is not rebound or holds initialized state | Use mutable `@ConfigurationProperties`, `@RefreshScope` where appropriate, or restart the bean/resource |
| Event ignored despite right destination | Bus ID matches the sender's ID or ID is not unique | Assign distinct IDs to every instance and sender |
| Local refresh works but Bus refresh does not | Actuator refresh works, but Bus is not connected to the broker | Check Bus starter and broker settings on both server and clients |

## 16. Completion Checklist

- [ ] Compatible Spring Boot and Spring Cloud BOM versions.
- [ ] RabbitMQ is ready and Config Server can connect.
- [ ] Git bare repository has branch `main` and `order-service.yml`.
- [ ] Config Server reads the expected Git repository and `main` label.
- [ ] Config Server includes the Bus starter and exposes `busrefresh`.
- [ ] Both Config Clients share the application name `order-service`.
- [ ] Both instances have distinct, identifiable Bus IDs.
- [ ] Both instances initially return release `v1`.
- [ ] Git commit `v2` is visible on Config Server.
- [ ] Targeted refresh updates A to `v2` while B remains at `v1`.
- [ ] Git commit `v3` is visible on Config Server.
- [ ] Destination `order-service:**` updates both A and B to `v3`.
- [ ] Distinguished targeted refresh from destination-less broadcast.
- [ ] Verified logs and release markers rather than relying solely on the HTTP response.
- [ ] Stopped all processes and RabbitMQ after the lab.

## 17. Clean Up the Environment

Stop both Config Clients and Config Server. Then stop RabbitMQ:

~~~bash
docker compose down
~~~

Delete the `spring-cloud-bus-lab` directory only if you are sure it was created specifically for this lab. Do not run delete commands on shared configuration repositories or other working directories.

## 18. Post-Lesson Objectives

After this lesson, learners should be able to:

- Set up a Config Server and multiple Config Clients participating in Spring Cloud Bus.
- Configure a RabbitMQ broker and assign unique Bus IDs per instance.
- Use `POST /actuator/busrefresh/{destination}` to target a single instance.
- Use a wildcard destination to target every instance of a service.
- Explain the differences among local refresh, targeted Bus refresh, and broadcast refresh.
- Verify Config Server has the new configuration before sending events.
- Check per-node results using release markers and logs.
- Diagnose issues with destinations, duplicate Bus IDs, brokers, security, and stale configuration.

**Self-check:** Two `order-service` instances have Bus IDs `order-service:8081:node-a` and `order-service:8082:node-b`. After Git moves from `v1` to `v2`, write the POST command to refresh only `node-b` and describe the expected values on A and B. Next, write the destination to refresh both instances without affecting `inventory-service`. Explain why an HTTP success response from Config Server does not prove both nodes have applied the new release.

## References

- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Bus — Addressing Instances](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/addressing.html)
- [Spring Cloud Config — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Commons — Application Context Services and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
