# Mapping changed files to affected applications

When configuration is stored in Git, a single push can modify multiple files at once. Config Server needs to know which applications are affected in order to publish a refresh event to the right group of Config Clients. Spring Cloud Config Monitor supports receiving webhooks from Git management systems, parsing the list of added, modified, or removed file paths, and mapping those paths to the application names that need to refresh.

This mapping typically relies on the Config Repository's file naming conventions. A service-specific file such as one service's configuration can trigger only that application; a shared file such as `application.yml` can affect every application. With custom repository layouts, a file shared across multiple services, or an application name that differs from the remote configuration name, you need to design an explicit mapping and test it before enabling production webhooks.

## 1. Flow from Git webhook to Config Client

Spring Cloud Config Monitor provides a webhook receiver endpoint, typically POST `/monitor`. After receiving the payload, the monitor extractor reads the changed file paths and determines the target applications. Config Server publishes a refresh event over Spring Cloud Bus; targeted clients receive the event and re-read their configuration from Config Server.

    flowchart LR
        G[Git push / merge] --> W[Git provider webhook]
        W --> M[Config Server /monitor]
        M --> X[Extract file paths]
        X --> A[Map to application]
        A --> B[Spring Cloud Bus event]
        B --> C1[Client order-service]
        B --> C2[Client payment-service]
        B --> C3[Client catalog-service]
        C1 --> S[Config Server: re-read Environment]
        C2 --> S
        C3 --> S

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| Git provider | Sends webhook after a push, merge, or ref change |
| Config Monitor | Reads the payload and extracts changed file paths |
| Path-to-application mapping | Determines affected applications from filenames or file paths |
| Config Server | Publishes a scoped refresh event |
| Spring Cloud Bus | Distributes the event to matching instances |
| Config Client | Re-reads configuration according to its own application, profile, and label |

A webhook only carries information about the change and the associated paths. It is not a copy of the new configuration and does not replace Config Server. Clients still need connectivity to Config Server to retrieve the new Environment.

## 2. Enabling webhook monitor on Config Server

Config Server requires the Spring Cloud Config Monitor module to receive webhooks. When you want to distribute events to clients, the server must also join Spring Cloud Bus with the corresponding binder, such as RabbitMQ or Kafka.

Maven dependencies example for Config Server using RabbitMQ:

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

Config Server and clients must use Spring Cloud versions compatible with Spring Boot. If the infrastructure uses Kafka, replace the Bus AMQP starter with the Bus Kafka starter across applications participating in the same Bus.

Config Server needs its Git backend configured as usual and must connect to the same broker as the clients:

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
          destination: config-events
    rabbitmq:
        addresses: rabbitmq.internal:5671
        username: ${CONFIG_BUS_USERNAME}
        password: ${CONFIG_BUS_PASSWORD}
        virtual-host: /config
        ssl:
          enabled: true

The credential values in the example are illustrative variable names. In real deployments, supply usernames, passwords, and certificates from a secret manager or deployment platform; do not store plaintext secrets in Git.

Config Monitor provides the `/monitor` endpoint to receive webhook payloads. This is a monitor endpoint, not a client's Actuator refresh endpoint. `/actuator/busrefresh` is a manual way to publish a Bus event; webhook monitor is an automated way to publish an event after receiving a notification from the Git provider.

## 3. Configuring Bus on Config Clients

Each client must join the same Bus destination and binder type to receive events. Client example using RabbitMQ:

    spring:
      application:
        name: order-service
      config:
        import: "configserver:https://config-server.internal"
      profiles:
        active: prod
      cloud:
        config:
          label: main
        bus:
          destination: config-events
    rabbitmq:
        addresses: rabbitmq.internal:5671
        username: ${CONFIG_BUS_USERNAME}
        password: ${CONFIG_BUS_PASSWORD}
        virtual-host: /config
        ssl:
          enabled: true

Apply equivalent configuration to each participating client. Settings that must remain consistent within the same Bus scope include:

- Binder type: RabbitMQ or Kafka.
- Broker or cluster addresses.
- Destination, for example `config-events`.
- Authentication mechanism, publish/consume permissions, and TLS.
- Environment isolation: dev, staging, and production should be separated according to operational policy.

Clients need the Config Client starter and the Bus starter. When receiving a refresh event, a client uses its own application name, profile, and label to re-read configuration. Consequently, a single event can refresh multiple profiles or labels of the same application if they fall within the targeted application scope.

## 4. Default file naming conventions and target applications

In a Config Repository following common naming conventions, the filename typically indicates the application. For example:

| Changed file | Mapped application | Typical refresh scope |
|---|---|---|
| order-service.yml | order-service | Instances of `order-service` |
| order-service-prod.yml | order-service | `order-service` instances; each client reads its configured profile |
| payment-service.properties | payment-service | Instances of `payment-service` |
| payment-service-dev.yml | payment-service | Instances of `payment-service` |
| application.yml | All applications | Every participating client targeted by the event |
| application-prod.yml | All applications | Typically a system-wide refresh; profiles are re-resolved per client |

Under default conventions, a shared `application` file can affect every application because many clients inherit keys from this source. Application-specific files allow narrowing the refresh scope.

Profile-specific filenames such as `order-service-prod.yml` still map to the `order-service` application. The profile in the filename indicates which data may have changed; the default monitor mechanism primarily maps events by application. Do not assume the webhook will only refresh instances running the `prod` profile. If exact filtering by profile or label is needed, a dedicated event routing mechanism and thorough testing are required.

## 5. Shared files and impact scope

A single file can be used by multiple applications in several ways:

- `application.yml` or `application-prod.yml` is shared configuration under Config Server conventions.
- An application may use `spring.cloud.config.name` to load a configuration set whose name differs from `spring.application.name`.
- Multiple applications may reference a common base configuration or read the same key from the backend.
- A repository may use search paths or subdirectories to organize files.

For shared files following the `application` convention, monitor can publish a refresh event to all applications. This is a wide scope and can cause many clients to hit Config Server simultaneously, so unnecessary changes in shared files should be avoided.

For a custom-named shared file like `shared-messaging.yml`, do not assume the default extractor knows that `order-service`, `payment-service`, and `catalog-service` all depend on that file. The filename does not necessarily correspond to an application. Use one of the following approaches:

1. Place shared values in `application.yml` if appropriate for the convention and system-wide scope.
2. Maintain an explicit mapping from the shared file to the list of affected applications.
3. Write a custom `PropertyPathNotificationExtractor` to translate file paths into a set of target applications.
4. Publish a broad refresh event if dependent applications cannot be determined precisely and the cost of a full refresh is acceptable.

## 6. Webhook payloads and changed-file lists

Each Git provider has its own payload format. A push event usually contains a list of commits; each commit may include `added`, `modified`, and `removed` file lists. Some providers send change lists in a different structure or represent renames as one deletion and one addition.

Simplified payload example to illustrate the data to extract:

    {
      "commits": [
        {
          "added": ["catalog-service.yml"],
          "modified": ["order-service-prod.yml"],
          "removed": ["payment-service-dev.yml"]
        }
      ]
    }

This is a conceptual structure example; actual payloads must match the Git provider and the extractor in use. Config Monitor includes extractors for several popular providers such as GitHub, GitLab, Bitbucket, and Gitea. If your system's payload is not recognized, add an appropriate extractor or transform the payload at a gateway before sending it to monitor.

When a push contains multiple commits, consider all `added`, `modified`, and `removed` paths. Deduplicate target applications into a set so each application receives only one event per webhook handling. File deletions must also trigger refreshes because previous values may disappear from the Environment.

## 7. From file paths to target applications

The mapping algorithm can be described conceptually as follows:

    function mapChangedPathsToApplications(paths):
        targets = empty set
        refreshAll = false

        for path in paths:
            normalized = normalizeSeparators(path)
            filename = basename(normalized)

            if filename matches application configuration:
                refreshAll = true
                continue

            appName = extractApplicationName(filename)
            if appName is known:
                targets.add(appName)
            else:
                targets.addAll(customDependencyMap(normalized))

        if refreshAll:
            return ALL_APPLICATIONS

        return targets

The function above is an illustrative algorithm, not the implementation code of Spring Cloud Config Monitor. The default extractor and how profile suffixes are recognized depend on the version and payload type. Verify monitor's actual output before applying a mapping to a repository with complex conventions.

Example organization-managed mapping table:

| Path in Git | Target applications |
|---|---|
| config/order-service.yml | order-service |
| config/payment-service-prod.yml | payment-service |
| shared/observability.yml | order-service, payment-service, catalog-service |
| shared/security-policy.yml | All applications using this policy |
| application.yml | All Config Client applications |

If subdirectories are used, decide whether mapping is based on basename, path prefix, or both. For example, two directories might each contain an `application.yml` file serving only a specific group of services. In that case, default mapping by filename alone can be too broad; a custom extractor should inspect the path prefix as well.

## 8. Remote configuration name differing from runtime application name

A notable case is when a client configures:

    spring:
      application:
        name: checkout-api
      cloud:
        config:
          name: order-service

The runtime application is named `checkout-api`, yet it requests Config Server to load the `order-service` configuration set. The Bus typically ties identity and event routing to the running application's identity, whereas repository filenames tie to the config name.

If the webhook extractor infers the target `order-service` from `order-service.yml`, while the Bus client has identity `checkout-api`, the event may fail to reach the client as intended. Clearly define:

- The runtime application name used for Bus identity.
- The remote configuration name requested by the client.
- The changed file path in Git.
- The mapping from config name to one or more Bus application targets.

For systems where the config name differs from the runtime name, configure a custom mapping or standardize naming conventions so webhooks target the right Bus identity. Verify in staging using event logs and a non-sensitive configuration change.

## 9. Custom extractor configuration when naming conventions are not enough

When a repository uses subdirectories, shared files, or a config name shared by multiple services, the default extractor may not accurately express dependency relationships. You can extend notification extraction with a `PropertyPathNotificationExtractor` implementation compatible with your Spring Cloud Config version.

Extractor design should:

- Properly recognize the provider payload or accept a normalized list of paths.
- Normalize path separators and reject path traversal or invalid data.
- Distinguish shared `application` files, service-specific files, and custom shared files.
- Map a path to one or more Bus application targets.
- Deduplicate targets when a push touches multiple files for the same application.
- Handle `added`, `modified`, `removed`, and renames consistently.
- Never take arbitrary application names from the payload and emit events without allowlist validation.

Example mapping managed as configuration data:

    webhook:
      path-mapping:
        shared/observability.yml:
          - order-service
          - payment-service
          - catalog-service
        shared/security-policy.yml:
          - order-service
          - payment-service
          - catalog-service

This is an application-defined convention structure, not a built-in Config Server property. You need to write an extractor that reads this mapping and publishes events to the right destinations. If the mapping changes, test to ensure no dependent application is missed.

## 10. Testing the webhook endpoint

After configuring monitor and the Bus, you can test sending a payload from the Git provider to Config Server. The endpoint is typically:

    POST https://config-server.internal/monitor

Do not assume an arbitrary JSON will be understood by the extractor. Use the provider's webhook test feature or an official sample payload matching the extractor. If testing with `curl`, capture a payload from a test push and send it verbatim with the appropriate `Content-Type`.

A testing procedure:

1. Create a commit changing a non-sensitive key in `order-service-prod.yml`.
2. Push the commit to the exact branch or label served by Config Server.
3. Confirm the Git provider sends the webhook to `/monitor` and receives a success response.
4. Inspect Config Server logs to confirm the payload was received and the target application extracted.
5. Check the broker for the corresponding event.
6. Check `order-service` Config Client logs to confirm the event was received.
7. Query Config Server's Environment endpoint to verify the client can fetch the new value.
8. Inspect a bean or business endpoint to verify the value is applied.

With a change in `application.yml`, verify that multiple applications receive the event. With an application-specific file, verify that unrelated applications are not refreshed if the mapping is selective.

## 11. How branch, profile, and label affect behavior

Webhooks are usually emitted after a push or merge on a specific branch. Config Server can serve different branches, tags, or labels depending on client settings. A file changing on a branch not used by a client does not necessarily mean that client needs to reload configuration.

To prevent unnecessary refreshes:

- Configure the Git provider to send webhooks only from branches used as configuration sources for that environment.
- If multiple environments use separate branches/labels, separate webhooks or mappings by repository/ref when supported by the provider.
- Remember that default monitor mapping typically targets by application, not always precisely by profile or label.
- If routing by branch/profile/label is required, add logic to inspect the `ref` in the payload and map events accordingly; verify exact provider semantics.

When a client receives an event, it requests configuration for its currently running profile and label. Therefore, an application-level event can cause multiple instances of the same application to re-read different refs. That is why refresh scope must be clearly defined before sharing one repository across multiple environments.

## 12. Securing webhooks and refresh events

The `/monitor` endpoint can cause many applications to load new configuration. If outsiders can send forged payloads, they can trigger unscheduled refreshes or place heavy load on Config Server, the broker, and clients.

Required safeguards:

- Allow only authorized Git providers or gateways to call the monitor endpoint.
- Use HTTPS/TLS and verify webhook signatures or shared secrets according to the provider's mechanism.
- Verify signatures over the raw request body before trusting paths in the payload.
- Restrict source IPs if the provider has stable IP ranges and a clear IP-range update process.
- Apply rate limiting, body size limits, and reject malformed payloads.
- Allowlist repositories, branches/refs, and applications permitted to trigger refreshes.
- Never allow payloads to specify arbitrary URLs, shell commands, or arbitrary target names.
- Audit repository, ref, commit, path list, targets, and timestamps; do not log secrets.
- Secure the broker with TLS, dedicated credentials, and least-privilege publish/consume permissions.

Do not assume the presence of the endpoint means webhook signatures are verified. Explicitly verify where signature validation occurs: gateway, reverse proxy, or an integration component of the system. Without this verification step, payloads can be spoofed.

## 13. Deduplicating events and controlling load

Git providers may retry webhooks upon timeouts or missing responses. A single push can also contain multiple commits and multiple files. Therefore:

- Use the delivery ID or commit/ref metadata to detect duplicate webhooks when provided.
- Aggregate paths into a set of target applications before publishing events.
- Handle events idempotently: repeated refreshes must not cause business side effects.
- Rate-limit events over a time window and avoid emitting a separate event per file.
- Track webhook processing latency, target count, published event count, and broker errors.
- For bulk changes, consider rolling or batched refreshes to prevent many clients from hitting Config Server simultaneously.

A webhook returning a success response does not mean every client has completed refreshing. Record event publication status and monitor clients receiving events instead of treating the Git provider's HTTP response as final proof.

## 14. Common issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Git provider receives 404 at `/monitor` | Missing Config Monitor or wrong URL/path | Check dependencies, context path, and reverse proxy |
| Webhook receives 401/403 | Invalid signature, authentication, or permissions | Check auth mechanism and policy at gateway/server |
| Webhook succeeds but no client refreshes | Server not emitting Bus event or missing Bus binder | Check dependencies, broker connection, and publish logs |
| Wrong application refreshes | Path extractor inferred incorrect app name | Check filename, profile suffix, and custom mapping |
| Shared file does not refresh enough clients | Default extractor lacks dependency graph | Add path-to-application mapping |
| `application.yml` causes overly broad refresh | It is a shared configuration source | Review change scope or split config by application |
| Client receives event but cannot fetch config | Config Server URL, Git ref, or client-to-server network error | Test Environment request from the client's environment |
| Client fetches stale values | Config Server has not updated clone/cache or wrong branch | Check commit, label, fetch policy, and property sources |
| Client refreshes but bean does not change | Bean does not support rebind/refresh scope | Check Environment, bean lifecycle, and runtime behavior |
| Webhook repeats | Provider retry or multiple commits/files producing duplicate events | Check delivery ID, deduplication, and target batching |

## 15. Configuration change operations workflow

A controlled workflow can follow these steps:

1. Review configuration changes and identify added, modified, or removed files.
2. Identify applications depending on each file; check shared files and custom mappings.
3. Merge or push to an approved branch/ref.
4. Git provider sends webhook to the authenticated `/monitor` endpoint.
5. Config Monitor extracts paths and determines the target application set.
6. Config Server publishes a refresh event over the Bus.
7. Clients receive the event and re-read configuration for their own profile/label.
8. Verify Environment, beans, and application behavior on target clients.
9. Monitor out-of-scope clients to ensure no unexpected refreshes occurred.
10. If errors occur, roll back the commit or label and issue a new webhook/refresh event per procedure.

For system-wide changes, deploy during an observable window with rollback prepared. For service-specific files, use narrow mappings to avoid refreshing all clients. For custom shared files, maintain the dependency map as an artifact reviewed alongside the repository.

## 16. Mapping design checklist

- [ ] Filenames follow clear application/profile conventions.
- [ ] Shared `application` files are recognized as having global impact scope.
- [ ] Service-specific files map to the exact Bus application identity.
- [ ] Custom shared files have a dedicated dependency map or custom extractor.
- [ ] `added`, `modified`, `removed`, and renames are all handled.
- [ ] Multiple commits are processed and application targets are deduplicated.
- [ ] Cases where `spring.cloud.config.name` differs from `spring.application.name` are verified.
- [ ] Allowed branches/refs for triggering webhooks are defined.
- [ ] Payloads are verified via signature/shared secret with size and rate limits.
- [ ] Config Server and clients connect to the exact same Bus destination.
- [ ] Webhooks are tested in staging and events verified on the right clients.
- [ ] Logging/auditing and a rollback plan are in place.

Mapping file paths to applications determines the scope of an automated refresh. Standard naming conventions handle per-service files and shared `application` files; repositories with shared files, custom directories, or config names differing from runtime names require additional mapping. Combining an accurate extractor, authenticated webhooks, consistent Bus configuration, and per-client verification allows a Git change to refresh the right group of applications with clear traceability and control.
