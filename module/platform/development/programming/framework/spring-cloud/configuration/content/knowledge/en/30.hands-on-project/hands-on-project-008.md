# Injecting Faults into Config Server, Source Repository, and Broker, Then Verifying Recovery

Spring Cloud Config distributes centralized configuration to many Spring Boot applications. The availability of this flow depends on multiple components: Config Server, the Git or secret/config backend, the network and load balancer, Config Clients, and the broker if using Spring Cloud Bus. A single endpoint returning HTTP 200 does not prove that every application received and applied the new configuration.

This lab sets up a staging environment with Config Server, a Git backend, multiple Config Clients, and RabbitMQ for Bus. You will intentionally inject faults into each component, record the impact, restore the dependency, and verify the revision and state on every client. Experiments run in isolation so you know exactly which layer caused each failure.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Build the configuration flow from Git through Config Server to Config Clients.
- Capture a baseline of application, profile, label, and Git revision.
- Distinguish Config Server failures, Git backend failures, and broker failures.
- Test the difference between already-running clients and newly starting clients when Config Server loses connectivity.
- Verify Git backend behavior when the remote is unreachable.
- Test Spring Cloud Bus behavior during a broker outage and upon broker recovery.
- Measure detection, failover, refresh, and recovery times.
- Cross-check commits/revisions to determine whether configuration is stale or lost.
- Write a recovery runbook backed by verification evidence rather than process status alone.

## 2. Scope and Safety Rules

Perform this lab only in an isolated local or staging environment. Never stop production Config Server, Git, broker, DNS, or networks. Never use production credentials, secrets, customer data, or production repositories in these experiments.

Before starting:

1. Choose a dedicated namespace/project for the lab.
2. Use a dedicated test Git repository and branch.
3. Use dummy credentials scoped strictly to the lab.
4. Identify who has authority to halt the experiment and prepare rollback commands for each fault.
5. Record start/end timestamps, request IDs, revisions, and the number of participating clients.
6. Inject only one fault at a time. Test concurrent faults only after every individual experiment has been shown safe with clear results.

If any fault impacts anything outside the chosen scope, stop immediately and restore the pre-experiment state.

## 3. Lab Architecture

```mermaid
flowchart LR
    G[Git config repository] --> S1[Config Server A]
    G --> S2[Config Server B]
    S1 --> LB[Service / Load balancer]
    S2 --> LB
    LB --> C1[Config Client 1]
    LB --> C2[Config Client 2]
    LB --> C3[Config Client 3]
    C1 <--> R[RabbitMQ / Spring Cloud Bus]
    C2 <--> R
    C3 <--> R
    O[Operator / Test runner] --> LB
    O --> C1
```

Components:

| Component | Role in Lab |
| --- | --- |
| Git repository | Configuration source with fixed branch and commit SHAs |
| Config Server A/B | Reads Git and serves `Environment` to clients |
| Load balancer/Service | Routes requests to healthy Config Server instances |
| Config Client 1/2/3 | Loads configuration, exposes markers, and receives refresh events |
| RabbitMQ | Transports Spring Cloud Bus events |
| Test runner | Queries endpoints, logs timestamps, compares revisions, and aggregates results |

If two Config Server instances are not yet available, you can still run the Git and broker experiments with a single instance; the single-instance failover experiment will be marked untested. Never treat a single instance as an HA test.

## 4. Prepare Versions and Dependencies

Choose a compatible pair of Spring Boot and Spring Cloud release trains according to your project's official compatibility matrix. Use the Spring Cloud BOM to manage Config, Bus, and Stream versions; never mix arbitrary individual versions.

Config Server requires the server dependency and corresponding broker binder if the server itself participates in Bus:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
</dependencies>
```

Config Client requires:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
</dependencies>
```

If the lab only needs Bus on the clients, you can omit the Bus starter from Config Server. All applications participating in the same Bus must use compatible broker destinations and binder settings.

RabbitMQ is used in these examples for ease of observation. If production uses Kafka, repeat the experiments with the Kafka binder and a real Kafka broker; never infer Kafka semantics from RabbitMQ results.

## 5. Create the Test Configuration Repository

Create a separate Git repository, such as `config-ha-lab`, with these files:

```text
config-ha-lab/
├── application.yml
├── billing-api.yml
└── billing-api-prod.yml
```

`application.yml` contains shared configuration:

```yaml
lab:
  environment: staging
  shared-message: config-from-git
```

`billing-api.yml` contains application-specific configuration:

```yaml
lab:
  revision: rev-a
  service-message: billing-default
```

`billing-api-prod.yml` overrides the marker per profile:

```yaml
lab:
  revision: rev-a
  service-message: billing-production
```

Commit and push the repository:

```bash
git init
git add application.yml billing-api.yml billing-api-prod.yml
git commit -m "Create Config HA lab baseline"
git branch -M main
git remote add origin https://git.example.test/lab/config-ha-lab.git
git push -u origin main
git rev-parse HEAD
```

Record the commit SHA. Do not use a continuously changing branch while comparing an experiment; if you must test a new branch, record both before and after SHAs.

## 6. Configure Config Server

The Config Server application enables server mode:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Example `application.yml`:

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
          uri: https://git.example.test/lab/config-ha-lab.git
          default-label: main
          clone-on-start: true
          basedir: ${CONFIG_REPO_BASEDIR:./config-repo-cache}
          refresh-rate: 5

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Settings to adjust:

- `uri`: the lab Git URL.
- `default-label`: the default branch/tag to read.
- `clone-on-start`: clones the repository at server startup so clone errors surface early.
- `basedir`: the instance's working copy directory. Each instance needs its own storage area; never share a single working directory across multiple processes without a supported synchronization mechanism.
- `refresh-rate`: minimum interval between fetches in seconds; check documentation for your exact version since `0` can mean fetching on every request.

If the Git repository is private, supply credentials from a secret manager or environment. Never put usernames/passwords in the URI, logs, or committed config files. With SSH, verify host keys and never disable strict host key verification just to make tests pass.

When running multiple Config Server instances, point them to the same repository/label with separate working copies. Verify both servers serve the same revision before starting fault injection.

## 7. Configure Config Clients and Observation Markers

Clients load mandatory configuration from Config Server:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    bus:
      enabled: true
      refresh:
        enabled: true
      destination: config-ha-lab-events

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh,busrefresh
```

In this lab, `config-server` is the load balancer's DNS/service name in the container network or Kubernetes Service. Do not use an assumed hostname if your environment uses a different name.

Create a refresh-scoped bean reading the markers to observe changes:

```java
@Component
@RefreshScope
public class LabRevisionView {

    @Value("${lab.revision:missing}")
    private String revision;

    @Value("${lab.service-message:missing}")
    private String message;

    public Map<String, String> current() {
        return Map.of("revision", revision, "message", message);
    }
}
```

Expose the lab endpoint only under a test/staging profile:

```java
@RestController
@Profile("lab")
public class LabStatusController {

    private final LabRevisionView view;

    public LabStatusController(LabRevisionView view) {
        this.view = view;
    }

    @GetMapping("/lab/status")
    public Map<String, String> status() {
        return view.current();
    }
}
```

Also activate the `lab` profile in the test environment. The endpoint returns only non-sensitive markers and must not be exposed publicly. You can add `INSTANCE_ID` to distinguish each client replica.

`@RefreshScope` causes the bean to be recreated when the refresh scope is refreshed. For `@ConfigurationProperties`, Spring Cloud Context provides a rebinding mechanism; test the actual bean type you use. Never conclude from a single bean's marker that every bean in the application has been updated.

## 8. Start RabbitMQ and Verify the Baseline

Start the RabbitMQ broker in the lab via Docker Compose or an equivalent environment. Minimal Compose example:

```yaml
services:
  rabbitmq:
    image: rabbitmq:3.13-management
    hostname: rabbitmq
    ports:
      - "5672:5672"
      - "15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: lab-user
      RABBITMQ_DEFAULT_PASS: lab-password
```

Use dummy credentials only for the lab; never expose the management UI to public networks. In real CI/staging environments, use secret injection and network policies.

Before testing Bus, confirm:

1. RabbitMQ passes health/readiness checks.
2. Every client connects to the broker.
3. Instances have unique Bus IDs.
4. The broker destination `config-ha-lab-events` is identical across all Bus-participating nodes.
5. The `busrefresh` endpoint is exposed and the caller is authorized.

Check each client:

```bash
curl -sS http://client-1:8080/lab/status
curl -sS http://client-2:8080/lab/status
curl -sS http://client-3:8080/lab/status
```

Expected baseline output:

```json
{
  "revision": "rev-a",
  "message": "billing-production"
}
```

Record each instance ID, marker, and timestamp. If any client is not at `rev-a`, stop here and fix the baseline before injecting faults.

## 9. Record the Baseline Config Server Response

Query the endpoint by application/profile/label:

```bash
curl -sS \
  http://config-server:8888/billing-api/prod/main
```

Save the non-sensitive metadata:

- `name` and `profiles`.
- Returned `label`.
- `version`/commit SHA if provided by the backend.
- `propertySources` and their order.
- Value of the `lab.revision` marker.

Do not save the entire response if it contains passwords, tokens, or secrets. Extract only the required fields or use non-sensitive lab data.

Measure baseline request latency and success rate. With two Config Server instances, you can query each instance directly on the internal network to verify both read the same Git revision, then test the endpoint through the load balancer.

## 10. Experiment A — Losing One Config Server Instance

**Hypothesis:** when one Config Server replica stops, the load balancer shifts requests to the remaining replica and clients continue fetching the right configuration.

### Preparation

- At least two Config Server instances.
- Both have cloned the repository and serve the same revision `rev-a`.
- The load balancer/Service routes requests to both.
- A synthetic probe continuously calls `/billing-api/prod/main`.

### Fault Injection

In Kubernetes staging, identify Config Server pods and delete one pod:

```bash
kubectl get pods -n config-lab -l app=config-server
kubectl delete pod <config-server-pod> -n config-lab
```

In Docker Compose, you can stop a single Config Server container if the lab separates service/container names. Do not stop Git or RabbitMQ in this experiment.

### Verification

1. Record the exact time the pod was deleted.
2. Watch readiness/load balancer remove the failed instance.
3. Keep querying Config Server through the Service/LB.
4. Confirm responses return `rev-a` and the `prod` profile.
5. Check whether running clients continue operating and new clients can fetch configuration.
6. Wait for the replica to be recreated; verify its readiness and revision.

**Pass criteria:** requests recover within the target RTO, never return the wrong label/revision, and the remaining replica has sufficient capacity to serve traffic. If there is no load balancer or only one server exists, explicitly mark the HA test as unmet.

## 11. Experiment B — Losing All Config Servers

This experiment distinguishes already-running clients from newly starting clients.

### Fault Injection

In staging, scale Config Server to 0 or block all network paths from clients to Config Server:

```bash
kubectl scale deployment/config-server --replicas=0 -n config-lab
```

Do not stop Git or the broker in this experiment; isolate only Config Server.

### Check Running Clients

- Query `/lab/status` on existing clients.
- Observe whether beans still hold the previously loaded `rev-a`.
- Try calling `/actuator/refresh` on a test client if the endpoint is exposed and secured; record the error when Config Server cannot be fetched.

A running client usually keeps already-loaded values in memory until the application or bean changes. This does not mean the client can fetch new revisions while the server is down.

### Check Newly Starting Clients

Launch a new client with a mandatory import:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

While Config Server is unavailable, startup is expected to fail under the fail-fast/mandatory import policy.

Test the optional variant separately:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

The client may start with remaining local configuration if conditions allow. Clearly verify whether the marker is `missing`/local fallback. Never treat a successful startup as healthy if missing mandatory configuration causes the application to behave incorrectly.

### Recovery

```bash
kubectl scale deployment/config-server --replicas=2 -n config-lab
```

Wait for both replicas to become ready, query the Config Server endpoint, verify `rev-a`, and restart the test client. Record the elapsed time from fault start until all recovery criteria are met.

## 12. Experiment C — Git Remote Loses Connectivity

Git is the configuration source of truth. Losing the Git remote has different effects depending on whether Config Server already has a working copy, fetch timing, and backend settings.

### Variant C1: Config Server Already Cloned the Repository

1. Confirm Config Server has cloned `config-ha-lab` and reads `rev-a`.
2. Block egress from staging Config Server to the Git host using a narrowly scoped network policy/firewall rule.
3. Query `/billing-api/prod/main` immediately after blocking.
4. Query again after the `refresh-rate` interval has elapsed.
5. Record response status, `version`, marker, and fetch logs.

Do not assume the server always serves an old local working copy when the remote fails. Behavior depends on version, error type, clone/fetch state, and refresh settings. Measurements on the running version are the evidence you must record.

### Variant C2: Config Server Has No Working Copy Yet

1. Start a fresh test Config Server with an empty `basedir`.
2. Block connectivity to Git before the server clones.
3. Start the server with `clone-on-start: true`.
4. Observe startup/readiness and endpoint requests.
5. Restore Git connectivity, confirm the clone succeeds, and confirm responses return the expected revision.

This variant distinguishes an existing cache from initial clone capability. A new server without local data cannot fall back to an old working copy.

### Restore Git

Remove the network policy/firewall rule you created and verify Config Server can fetch. Add a new commit with marker `rev-b`:

```yaml
lab:
  revision: rev-b
  service-message: billing-production-updated
```

Commit and push, recording the new SHA. Query the Config Server endpoint after the appropriate fetch/refresh interval and verify `version`/marker moved to `rev-b`. If the branch moved yet the server still returns `rev-a`, check fetch logs, `refresh-rate`, label, and each instance's working copy.

## 13. Experiment D — RabbitMQ Broker Outage

A broker outage disrupts refresh event distribution, though it does not necessarily stop Config Server's HTTP endpoint from serving requests.

### Fault Injection

In the lab, stop RabbitMQ:

```bash
docker compose stop rabbitmq
```

Or stop the broker pod in the staging namespace. Do not stop Config Server or Git in this experiment.

### Test the Direct Config API Path

Call Config Server:

```bash
curl -sS http://config-server:8888/billing-api/prod/main
```

If Git is still healthy, Config Server can still serve configuration directly. Record the response and revision. This proves the HTTP Config API path is independent of the Bus broker in this lab configuration, not that refresh events can propagate.

### Attempt to Publish a Bus Event

Update the marker in Git to `rev-c`, push, and confirm Config Server returns `rev-c`. Then call:

```bash
curl -i -X POST \
  http://client-1:8080/actuator/busrefresh
```

While the broker is offline, publishing may fail, time out, or follow retry/binder policies. Record the HTTP status, producer logs, and each client's status. Do not assume messages are buffered for automatic replay after broker recovery; that depends on broker topology, durability, binder, and failure timing.

Test direct refresh on a single client separately:

```bash
curl -i -X POST \
  http://client-1:8080/actuator/refresh
```

If the client can reach Config Server directly, local refresh may succeed even while Bus is down. This distinguishes a broker outage from a Config Server/backend failure.

## 14. Recover the Broker and Issue a Compensating Refresh

Restart RabbitMQ:

```bash
docker compose start rabbitmq
```

Wait for broker health, binder reconnection, and topology/consumer readiness. Do not emit events the moment the broker process appears; wait for actual client connections.

Next:

1. Confirm Config Server still returns `rev-c`.
2. Send a new `busrefresh` from an authorized client/operator.
3. Monitor logs/traces/ACKs of every client.
4. Query `/lab/status` on every instance.
5. Confirm all instances reached marker `rev-c`.
6. For any client that was offline when the event fired, restart or run a compensating refresh per the runbook.

An HTTP 200 from the event-publishing endpoint does not prove every client received and applied the update. You must check each instance or an aggregated metric listing clients and revisions explicitly.

## 15. Experiment E — A Client Is Offline When a Bus Event Fires

This experiment characterizes behavior for clients that miss an event:

1. Record the markers and instance IDs of all three clients.
2. Stop the third client.
3. Update Git to a new marker and push.
4. Confirm Config Server returns the new revision.
5. Publish `busrefresh` while the third client is offline.
6. Restart the third client.
7. Check whether the client picks up the new revision at startup.
8. If the client retains stale data due to caching/local fallback, perform a compensating refresh or restart per the runbook.

Bus is an event distribution mechanism, not a state store holding the latest configuration for offline clients. A client disconnected from the broker when an event is broadcast can miss that event. Startup fetches, revision reconciliation, or compensating refreshes are needed to bring the client to the desired state.

## 16. Layer-by-Layer Fault Differentiation Table

| Symptom | Config Server | Git Backend | Broker/Bus |
| --- | --- | --- | --- |
| GET Config API fails | Possible server/LB/network issue | Possible clone/fetch/backend issue | Usually not the direct cause |
| GET Config API succeeds but client does not update | Response may use wrong profile/label | Server may be serving stale revision | Event may not have arrived or client has not refreshed |
| Running client keeps old configuration | May be unable to fetch | Source may not be updated | May not be receiving refresh events |
| New client fails to start | Mandatory import cannot reach server | Server cannot clone/read source | Bus is usually not needed for direct startup fetch |
| Only some replicas update | Inconsistent routing across servers/responses | Servers have different working copies/revisions | Duplicate IDs, wrong destination, or offline consumer |
| Client stays stale after broker recovery | Check client endpoint | Check Config Server revision | Missed events may not be replayed; compensating refresh needed |

## 17. Measuring RTO, RPO, and Configuration Staleness

Record these timestamps:

- `T0`: time the fault was injected.
- `Tdetect`: time monitoring/alerting detected the issue.
- `Tfailover`: time traffic shifted to a healthy instance/backend.
- `Tsource`: time the configuration source recovered and held the target revision.
- `Tclient`: time all clients reached the target revision.

Metrics:

```text
Detection time = Tdetect - T0
Failover time  = Tfailover - T0
Recovery time  = Tclient - T0
Configuration staleness = Tclient - Tsource
```

RPO should tie to a recoverable commit SHA or secret version. If a pushed and acknowledged commit cannot be retrieved after recovery, record revision loss. If Git lost no commits yet clients remain on `rev-a` after `rev-b` was published, that is configuration staleness, not Git data loss.

Example result tracking table:

| Experiment | Target RTO | Measured RTO | Final Revision | Result |
| --- | ---: | ---: | --- | --- |
| Loss of one Config Server | 120 seconds | Record measurement | `rev-a` | Pass/Fail |
| Loss of all Config Servers | 300 seconds | Record measurement | `rev-a` | Pass/Fail |
| Git remote offline | 300 seconds | Record measurement | Record SHA/marker | Pass/Fail |
| Broker offline | 300 seconds | Record measurement | `rev-c` on all clients | Pass/Fail |
| Client missed event | 300 seconds | Record measurement | `rev-c` after compensating refresh | Pass/Fail |

The targets above are lab examples only. Replace them with SLOs agreed upon by the business and operations teams.

## 18. Comprehensive Recovery Runbook

When detecting that configuration is not updating:

1. Identify the scope of affected clients and their current markers/revisions.
2. Call Config Server directly with the exact application/profile/label.
3. If the Config API errors, inspect Config Server instances, readiness, load balancer, and network.
4. If the server errors accessing Git, inspect DNS, TLS, credentials, branch, fetch logs, and working copies.
5. If the Config API is accurate yet clients do not change, inspect Bus IDs, destinations, broker connections, traces/ACKs, and client refresh logs.
6. Restore the broken dependency and verify actual health/readiness.
7. Trigger compensating refreshes or restart clients according to policy.
8. Verify markers/revisions on every replica; never check only a single pod.
9. Record the timeline, commit SHA, root cause, RTO, staleness, and preventive actions.

Do not remediate by wiping caches or mass-forcing refreshes before identifying the root cause. Those actions can spike backend load or cause many clients to restart while dependencies are still unhealthy.

## 19. Stop Conditions and Rollback

Halt the experiment if:

- Network policies/firewalls affect workloads outside the lab.
- Request failures exceed the agreed abort threshold.
- Out-of-scope clients or data are impacted.
- Git, broker, or Config Server cannot be restored within the test window.
- Real secrets appear in logs or responses.
- The environment owner requests a halt.

Roll back in dependency order:

1. Remove blocking network rules and restore DNS/TLS/credentials if altered.
2. Start the Git service, broker, and Config Server in appropriate order.
3. Wait for readiness and verify actual connectivity.
4. Verify the target repository branch/commit.
5. Restore original replica counts.
6. Trigger compensating refreshes and verify all clients.
7. Clean up test namespaces/keys/queues/topics if needed.

Prepare rollback commands before injecting faults. Never begin an experiment without the authority or capability to recover.

## 20. Lab Report Template

After each fault, record a brief report:

```text
Experiment ID:
Environment/namespace:
Application/profile/label:
Config Server version:
Config Client version:
Git commit before/after:
Fault injected:
T0 / Tdetect / Tfailover / Tsource / Tclient:
HTTP status and latency:
Client IDs and revisions:
Bus event/ack observations:
RTO target / measured:
RPO target / observed:
Configuration staleness:
Recovery actions:
Pass/Fail and evidence:
Follow-up owner:
```

Never include tokens, passwords, private keys, or secret-bearing payloads in the report.

## 21. Lab Completion Checklist

- [ ] Lab Git repository has a baseline commit SHA and marker `rev-a`.
- [ ] Config Server returns the expected application/profile/label.
- [ ] Two Config Server instances serve the same revision if testing HA.
- [ ] Three Config Clients have distinct instance IDs and identical baseline markers.
- [ ] RabbitMQ and Spring Cloud Bus connect properly before fault injection.
- [ ] Injected failure of one Config Server instance and verified failover.
- [ ] Injected failure of all Config Servers and compared running vs. newly starting clients.
- [ ] Tested Git outage with both an existing working copy and an empty working copy.
- [ ] Restored Git and verified the new commit/marker.
- [ ] Injected broker failure and distinguished Config API from Bus refresh.
- [ ] Restored broker, issued compensating refresh, and verified every client.
- [ ] Tested a client being offline when an event was broadcast.
- [ ] Measured RTO, RPO/revision loss, and configuration staleness.
- [ ] Documented stop conditions, rollback steps, and runbook.
- [ ] Verified all dependencies returned to healthy state with no remaining fault rules.

## 22. References

- [Spring Cloud Config Reference](https://docs.spring.io/spring-cloud-config/reference/): Config Server, Git backend, Config Client, and health indicators.
- [Spring Cloud Bus Reference](https://docs.spring.io/spring-cloud-bus/reference/): event distribution, broker destinations, addressing, and Bus endpoints.
- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html): Config Data import, optional/fail-fast behavior, and retries.
- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): health, readiness, and management endpoints.
- [Kubernetes probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): liveness, readiness, and startup probes.

A recovery test is complete only when the configuration source, Config Server, broker, and every Config Client are all verified after restoration. Use revisions/commits as reference anchors, separate the Config API from Bus events, measure the elapsed time from fault injection until the last client reaches the target configuration, and capture evidence at each step. That way, the team knows which failures the system actually withstands, where gaps remain, and what must improve before running similar patterns in production.
