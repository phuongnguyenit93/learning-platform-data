# Git push flow to /monitor and publishing refresh events

In Spring Cloud Config, the appearance of a new commit in Git does not automatically cause running applications to load the new configuration. A Config Client typically fetches configuration at startup or when it receives a refresh request. Webhooks automate the notification step: the Git provider sends an HTTP POST to the Config Server's `/monitor` endpoint after a push event; Config Server analyzes the changed files and publishes a refresh event to the appropriate clients through Spring Cloud Bus.

This flow separates three responsibilities: Git stores the new revision, the webhook notifies that a change occurred, and the Config Client re-fetches its Environment and updates refresh-aware beans. Understanding each step clearly helps avoid confusing whether the webhook was received, whether the event was published, and whether the application has actually applied the new configuration.

## 1. Overall architecture

A typical deployment includes a Git provider, Config Server, a message broker, and multiple Config Clients:

~~~mermaid
flowchart LR
    G[Git repository] -->|push commit| P[Git provider]
    P -->|HTTP POST webhook| M[Config Server /monitor]
    M -->|analyze changed files| E[RefreshRemoteApplicationEvent]
    E --> B[Spring Cloud Bus]
    B --> Q[Message broker<br/>RabbitMQ / Kafka]
    Q --> O[orders-service clients]
    Q --> S[payment-service clients]
    O -->|fetch new Environment| C[Config Server]
    S -->|fetch new Environment| C
    C -->|Git backend reads revision| G
~~~

Each component has a distinct role:

- **Git repository** stores configuration files. A commit creates a new revision.
- **Git provider** such as GitHub, GitLab, or Bitbucket emits a webhook when a push or selected event occurs.
- **Config Server** receives the POST at `/monitor`, reads the payload, and determines the affected applications.
- **Spring Cloud Bus** delivers the refresh event through the broker to applications participating in the Bus.
- **Config Client** receives the event, reloads configuration from Config Server, and updates the Environment/refresh-aware beans.

Config Server is the webhook receiver. Clients do not need to expose a webhook endpoint to the Internet. They need internal connectivity to the broker and Config Server.

## 2. Required dependencies

Config Server needs dependencies for the Git backend, the monitor endpoint, and the Bus. Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-monitor</artifactId>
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

Each Config Client participating in the Bus needs the Config Client and corresponding Bus starter. Example using RabbitMQ:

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
</dependencies>
~~~

If the system uses Kafka, replace the Bus AMQP starter with the Bus Kafka starter and configure the Kafka broker for all components. Config Server and clients must use compatible Spring Boot/Spring Cloud versions; manage dependencies using the Spring Cloud BOM for the deployed release train rather than mixing versions from different lines.

## 3. Configuring Config Server to read Git and join the Bus

Example `application.yml` for Config Server:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
    bus:
      enabled: true
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Server application enabling Config Server:

~~~java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

The `spring-cloud-config-monitor` dependency registers the `/monitor` endpoint. This endpoint belongs to Config Server, not the `/actuator/refresh` Actuator endpoint. Therefore, you do not need to expose `monitor` in the Actuator endpoints list; you should protect the `/monitor` HTTP path according to network policy and webhook authentication.

Config Server must also have read access to the Git repository. If the repository is private, provide credentials via a secret manager or the platform's security mechanism. Do not store access tokens in Git or container images.

## 4. Configuring Config Client to join the Bus

Each client needs to import configuration from Config Server and connect to the same broker:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

In Docker Compose or Kubernetes, `config-server` and `rabbitmq` must be hostnames resolvable from the client's network. Do not use `localhost` unless the processes actually share the same network namespace.

Clients do not need to expose `/actuator/refresh` or `/actuator/busrefresh` to receive Bus events. Those endpoints are only needed when you want to proactively trigger a refresh from an operations tool. Clients need a broker connection and an active Bus listener to receive events published by Config Server.

If using Bus Kafka, `spring.kafka.bootstrap-servers` and authentication settings must replace RabbitMQ. All components must join the same Bus so they can exchange messages.

## 5. How does a Git push generate a webhook?

In the Git provider, create a webhook pointing to the reachable URL of Config Server:

~~~text
https://config.example.internal/monitor
~~~

Select the push event on the configuration repository. You should restrict the watched branches, for example only `main` or controlled release branches. If Config Server serves multiple environments or labels, clearly define which branches are authorized to trigger refreshes for which client groups.

When a new commit arrives, the Git provider sends a POST request containing a payload describing the repository, ref, and added, modified, or removed files. Payload structure depends on the provider. Simplified GitHub-style payload example:

~~~json
{
  "ref": "refs/heads/main",
  "commits": [
    {
      "added": ["orders-service-prod.yml"],
      "modified": [
        "application.yml",
        "payment-service-prod.yml"
      ],
      "removed": []
    }
  ],
  "repository": {
    "full_name": "platform/config-repo"
  }
}
~~~

This is an example illustrating changed-file fields; actual provider payloads contain many additional fields. Config Monitor includes payload handlers for several common providers, though supported formats and mapping behavior may vary by release. Verify that your provider and payload are compatible with your `spring-cloud-config-monitor` version; otherwise, you need a webhook adapter that transforms the payload into a format the endpoint supports.

Do not send a fabricated payload from another provider and conclude the endpoint works. When configuring the webhook, use the provider's test delivery option and inspect the response status alongside Config Server logs.

## 6. How /monitor determines which applications to refresh

Config Monitor inspects file paths in the payload to determine affected applications. With common Config Server file naming conventions:

| Changed file in repository | Typical target refresh scope |
| --- | --- |
| orders-service.yml | orders-service |
| orders-service-prod.yml | orders-service |
| payment-service-prod.yml | payment-service |
| application.yml | Shared configuration, may affect all applications |
| application-prod.yml | Shared configuration for the prod profile, may affect multiple applications |

The mapping mechanism relies on configuration filenames and the provider payload; do not treat this table as an exact filter for every repository layout. With `search-paths`, nested directories, or custom naming conventions, verify the mapping output of the running version. If a repository contains multiple files with the same name in different directories, a single webhook may lack enough context to distinguish them if the adapter only examines filenames.

When a shared file like `application.yml` changes, many applications may need a refresh. That is why changes should be scoped within pull requests and their impact reviewed before merging. If only a single application's file changes, Config Monitor can send an event targeting that application instead of all clients.

## 7. From /monitor to RefreshRemoteApplicationEvent

After receiving a valid payload, Config Monitor creates a remote refresh event for the identified applications. Spring Cloud Bus uses the broker to deliver the event to matching instances.

High-level processing flow:

1. Git provider sends the webhook to Config Server.
2. The `/monitor` endpoint receives the POST and parses the changed files.
3. Config Monitor identifies the application or application scope to notify.
4. Config Server publishes `RefreshRemoteApplicationEvent` over Spring Cloud Bus.
5. The broker delivers the message to clients participating in the Bus.
6. The client receives the event and refreshes its Environment from Config Server.
7. Spring Cloud Context updates refresh-aware beans; `@RefreshScope` beans are recreated on next access.

The webhook does not carry the entire new configuration to clients. It is a notification signal. Each client still must connect to Config Server to fetch the Environment for its own application, profile, and label.

Likewise, Config Server returning a successful HTTP response to the webhook does not mean every client has finished refreshing. Observe logs, revisions, or metrics on the clients to confirm the applied state.

## 8. Testing /monitor with curl

Before wiring up the Git provider, you can verify the endpoint path and internal connectivity using a payload compatible with your version's provider adapter. Illustrative example:

~~~bash
curl -X POST \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: push" \
  https://config.example.internal/monitor \
  --data-binary @github-push-payload.json
~~~

The `github-push-payload.json` file must contain a real payload or a valid provider fixture. The event header must match the event type recognized by the adapter. An arbitrary JSON containing a `commits` field is not guaranteed to be accepted if it lacks the structure required by the parser.

After sending the request, check:

- The HTTP status returned by Config Server.
- Config Server logs indicating the payload was received and which applications were affected.
- Bus logs showing that the refresh event was published.
- Each client's logs indicating the event was received and the refresh started/completed.
- Config Server's Environment endpoint returning the new values at the expected label.

You can inspect the new configuration directly:

~~~bash
curl https://config.example.internal/orders-service/prod/main
~~~

Do not use responses containing secrets as test artifacts. Only compare non-sensitive keys or verify the presence of the property source.

## 9. Distinguishing /monitor, refresh, and busrefresh

These three endpoints/mechanisms serve different roles:

| Mechanism | Request target | Effect |
| --- | --- | --- |
| POST /monitor | Config Server | Receives webhook from Git provider, identifies changed applications, and publishes a refresh event |
| POST /actuator/refresh | A Config Client | Requests that specific instance to reload its configuration |
| POST /actuator/busrefresh | An application on the Bus | Proactively publishes a refresh event across the Bus |

If you already use the `/monitor` webhook, you usually do not need to call `/actuator/busrefresh` afterward for the same commit; Monitor is already the event source. Calling both can trigger two unnecessary refreshes.

`/actuator/refresh` is suited for testing a single instance or manual handling. `/actuator/busrefresh` is suited when an operator wants to proactively broadcast a refresh without a Git webhook. Both Actuator endpoints must be exposed and secured separately if used.

## 10. Securing webhooks and Config Server

The `/monitor` endpoint can trigger many applications to reload configuration, so arbitrary callers must never be allowed to POST to it. An attacker could cause continuous refreshes, increasing load on Git/the broker or causing instances to repeatedly change configuration.

Protective measures:

- Use HTTPS for webhook delivery.
- Verify webhook signatures according to the Git provider's mechanism, such as an HMAC signature header; do not assume Config Monitor verifies signatures automatically unless confirmed for your version.
- Signature verification can be performed at a reverse proxy, API gateway, or custom security filter before requests reach `/monitor`.
- Restrict which repositories, branches, and event types are allowed to trigger refreshes.
- Use network/IP allowlists as an additional layer, not as a replacement for signature verification.
- Limit payload size, request rate, and timeouts.
- Audit repository, ref, commit, and processing outcomes; do not log tokens or secrets.
- Place Config Server and the broker on a private network, restricting external access.
- Protect the Actuator `refresh` and `busrefresh` endpoints with separate authentication and authorization.

If the Git provider has a webhook secret, store the secret in a secret manager and verify the signature using the provider's exact algorithm, encoding, and header. Signature comparison must use the raw request body bytes before parsing; do not recompute the HMAC over re-serialized JSON because field ordering or whitespace may change.

## 11. Retries, duplicate deliveries, and out-of-order events

Webhook providers typically retry when they do not receive a successful response. A single commit can also produce multiple deliveries due to event settings or manual retries. Therefore, the refresh pipeline should tolerate duplicate events.

Key principles:

- Do not assume each push arrives only once.
- Record the delivery ID or commit SHA for idempotency and auditing.
- Debounce or throttle duplicate refreshes within a short window where possible without dropping newer changes.
- When events arrive out of order, clients should fetch configuration from the current label/revision according to release policy, rather than applying payload contents as a patch.
- If a webhook is delayed, the next fetch must retrieve the exact revision targeted by the deployment.

A webhook is only a notification that the repository changed. Clients should not apply the file list in the payload directly as runtime configuration; Config Server remains the source returning the Environment by application/profile/label.

## 12. Common errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Git provider receives HTTP 404 | Missing monitor dependency or wrong base path | Check `spring-cloud-config-monitor` and the `/monitor` URL |
| HTTP 401/403 | Security filter rejected the webhook or invalid signature | Check gateway, credentials, and signature verification |
| `/monitor` receives request but no client refreshes | Missing Bus dependency or Config Server not connected to broker | Check Bus starter, broker, and server logs |
| Only some clients refresh | Application mapping, destination, or client not connected to Bus | Check filenames, application names, and per-instance logs |
| All clients refresh when only one service changed | Payload could not pinpoint file or a shared file changed | Check the `added`/`modified`/`removed` lists |
| Client refreshes but still receives old values | Config Server has not read new revision, wrong label, or cache/fetch policy | Check Environment endpoint and Git revision |
| Webhook succeeds but bean does not change | Bean is not refresh-aware or retains old state | Check `@RefreshScope`, rebinding, and bean lifecycle |
| Refresh repeats multiple times | Provider retry or duplicate delivery | Use delivery ID, commit SHA, and log correlation |
| Provider payload fails to parse | Event format unsupported by current adapter version | Check payload fixture and monitor version |

When diagnosing, trace from outside to inside:

1. Confirm the Git provider sent to the right URL, branch, and event.
2. Confirm `/monitor` received the request and parsed the changed files.
3. Confirm Config Server published the event to the Bus.
4. Confirm the broker delivered the message and clients received the event.
5. Confirm clients called back to Config Server with the right application/profile/label.
6. Confirm runtime beans or components are actually using the new values.

Checking stage by stage prevents mistakenly concluding that a successful webhook means the application has changed.

## 13. Webhook-based configuration rollout workflow

A safe workflow for a configuration repository can proceed as follows:

1. Developer opens a pull request and modifies configuration files.
2. CI validates YAML/properties syntax, schema, and required values.
3. Reviewers assess impact scope by application/profile.
4. Changes are merged into an authorized release branch.
5. Git provider sends a webhook to `/monitor`.
6. Config Server parses the payload and publishes a refresh event.
7. Bus delivers the event to the appropriate clients.
8. Clients reload their Environment and validate configuration.
9. Monitor revisions, logs, metrics, and errors after refresh.
10. If errors occur, revert the commit or re-select an approved label and trigger refresh/rollout according to procedure.

For changes affecting many services such as `application.yml`, roll out in groups or use controlled destinations if your architecture and version support them. Do not alter timeouts, retries, or connection pools en masse without evaluating load impact.

## 14. Operational principles

- Treat webhooks as notification signals; Config Server remains the provider of the Environment.
- Watch only approved branches and events.
- Install `spring-cloud-config-monitor` on Config Server and the Bus starter on server and clients.
- Ensure every client joins the same broker and can reach Config Server.
- Verify the mapping from changed files to applications, especially for shared files and nested search paths.
- Verify webhook signatures before allowing calls to `/monitor`.
- Design for retries and auditable duplicate delivery handling.
- Monitor each instance until confirming the new revision has been applied.
- Maintain a rollback procedure via Git revert or approved labels.
- Secure `/monitor`, Actuator, broker credentials, and configuration APIs.

The Git push to `/monitor` flow automates configuration change notifications without requiring operators to invoke refresh on every client individually. The Git provider describes the change, Config Server turns that information into an event, Spring Cloud Bus distributes it to applications, and each Config Client fetches its Environment by its own application/profile/label. When webhooks are secured, refresh scope is controlled, and per-instance outcomes are observed, centralized configuration can be updated rapidly while preserving traceability and rollback capability.
