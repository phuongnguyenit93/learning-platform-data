# Automatically Triggering Refresh from a Git Repository Webhook

This lab builds a complete end-to-end flow: modify a configuration file in Git, have the Git provider send a webhook to Spring Cloud Config Server, have Config Server authenticate and detect the changed files, and then notify Config Clients to reload configuration via Spring Cloud Bus or the HTTP notifier depending on configuration. You will verify every stage using the Environment API, logs, Bus traces, and the values served by the applications.

The project simulates two Spring Boot services sharing a configuration repository. **catalog-service** has its own configuration for the **prod** profile; **inventory-service** uses a separate set of properties. When a Catalog file changes, only the corresponding client needs to refresh. When **application.yml** changes, every client receiving shared configuration may need to refresh.

## Expected Outcomes

After completing this lab, you will be able to:

- Create a Git repository containing shared configuration and per-application/profile configuration.
- Run a Config Server using a Git backend and Spring Cloud Bus.
- Run Config Clients with **spring-cloud-starter-bus-amqp**.
- Configure a push webhook from the Git provider to the **/monitor** endpoint.
- Secure the webhook with a secret and HMAC signature.
- Trace refresh events from Config Server to the clients.
- Verify that clients loaded the new revision via application APIs.
- Diagnose cases where a webhook is received but configuration remains stale.
- Roll back to a known configuration revision when a release fails.

## 1. Lab Architecture

Lab flow:

```mermaid
flowchart LR
    G[Git repository] -->|push event| W[Git webhook]
    W -->|HTTPS POST /monitor| C[Config Server]
    C -->|fetch Git revision| G
    C -->|Bus notifier when Bus active| B[(RabbitMQ)]
    B --> A[Catalog Config Client]
    B --> I[Inventory Config Client]
    C -->|HTTP notifier when Bus absent/disabled on Config Server| D[DiscoveryClient]
    D -->|POST /actuator/refresh| A
    D -->|POST /actuator/refresh| I
    A -->|GET /api/config| U[Verifier]
    I -->|GET /api/config| U
```

Components:

| Component | Role |
|---|---|
| Git repository | Version-controlled configuration source with commits and tags. |
| Config Server | Reads the Git backend, provides the Environment API, and receives webhooks at **/monitor**. |
| Git provider | Sends webhooks for push events; if handling only one branch, filter the `ref` field in the payload. |
| RabbitMQ | Relays Spring Cloud Bus events between applications. |
| Config Client | Loads configuration from Config Server and refreshes its Environment/beans when an event arrives. |
| Actuator and logs | Provide health, refresh status, and diagnostic evidence. |

**Important prerequisite:** **spring-cloud-config-monitor** must be present on Config Server. For the Bus flow in this lab, Spring Cloud Bus must be enabled on both Config Server and every Config Client. If Bus is active only on Config Server while a client lacks the Bus starter, that client will not receive **RefreshRemoteApplicationEvent**; Config Server does not automatically fall back to the HTTP notifier for that individual client.

### HTTP Notifier in Spring Cloud Config 5.1

Spring Cloud Config 5.1 adds an **HTTP property path notifier** as an alternative to Bus. When Bus is absent or disabled on Config Server, the HTTP notifier can be auto-configured if the application has a **DiscoveryClient** and a `RestClient.Builder`. It uses `DiscoveryClient` to locate instances of affected applications and sends an HTTP `POST` to each instance's refresh endpoint.

When Bus is present and enabled on Config Server, the Bus notifier takes precedence. Do not treat the HTTP notifier as a per-client fallback: if Config Server still uses Bus while one Config Client does not participate in Bus, that instance will miss the event. To use the HTTP path, select it on the Config Server side (omit Bus or set `spring.cloud.bus.enabled=false`), ensure applications register with service discovery, and expose the corresponding refresh endpoints.

The HTTP notifier calls **`/actuator/refresh`** by default. Per-application endpoints can be configured:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          http:
            endpoints:
              catalog-service: /management/refresh
              inventory-service: /actuator/custom-refresh
```

Or set **`refresh-endpoint`** metadata on each `ServiceInstance`. Per-application endpoint configuration takes precedence over metadata; if neither is set, the notifier uses `/actuator/refresh`. Target clients must expose the chosen endpoint and protect it with authentication and network policies. This lab uses the AMQP Bus on the server and clients, so the HTTP notifier is an alternative deployment option rather than a step executed in this lab. See [HTTP Property Path Notifications](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html).

## 2. Environment Preparation

Prerequisites:

- JDK and Maven compatible with the chosen Spring Boot version.
- Git.
- A Git repository readable by Config Server.
- RabbitMQ.
- A public HTTPS address pointing to Config Server so the Git provider can deliver webhooks. When running locally, use a controlled HTTPS tunnel or deploy Config Server in a staging environment.
- A Git provider account with permission to configure webhooks.

### Choose Spring Boot and Spring Cloud Versions

Use a Spring Cloud BOM compatible with the selected Spring Boot release. Do not pick arbitrary individual **spring-cloud-*** versions. Spring Cloud documentation provides a compatibility table between release trains and Spring Boot; lock in a supported pair and use it consistently across Config Server and Config Clients.

Because this project exposes the **`/monitor`** webhook endpoint, pin Spring Cloud Config **5.1.0** with a compatible Spring Boot version. If you must use an older branch, use at least the patched releases: **5.0.5**, **4.3.5**, **4.2.9**, or **3.1.15** (some 4.x/3.x releases are available only through Enterprise Support). Versions affected by **CVE-2026-47837** do not validate webhooks on `/monitor`; setting `webhook-secret` alone does not protect them because their code does not verify signatures. Check the actual version in the dependency tree before exposing the endpoint:

```bash
mvn dependency:tree -Dincludes=org.springframework.cloud:spring-cloud-config-monitor
```

See [Spring Security Advisory CVE-2026-47837](https://spring.io/security/cve-2026-47837).

Shortened Maven structure example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>SPRING_CLOUD_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

**SPRING_CLOUD_VERSION** is the release train version chosen from the compatibility matrix. The Spring Boot parent or Spring Boot BOM is managed separately per project version.

## 3. Create the Git Configuration Repository

Create a repository named **platform-config**. Use the **main** branch for the lab; in production, release via approved tags or commit SHAs so configurations remain reproducible.

Initial structure:

```text
platform-config/
├── application.yml
├── catalog-service.yml
├── catalog-service-prod.yml
└── inventory-service.yml
```

### Shared Configuration File

**application.yml**:

```yaml
platform:
  support:
    contact: platform-team@example.internal

catalog:
  feature:
    checkout-enabled: false
```

This file provides shared defaults. A change in **application.yml** can affect multiple applications, so webhooks for this file often trigger a broad refresh.

### Default Catalog Configuration

**catalog-service.yml**:

```yaml
catalog:
  message: "Catalog default configuration"
  release-id: "catalog-default"
  feature:
    checkout-enabled: false
```

### Production Catalog Configuration

**catalog-service-prod.yml**:

```yaml
catalog:
  message: "Catalog production configuration v1"
  release-id: "catalog-prod-v1"
  feature:
    checkout-enabled: true
```

### Inventory Configuration

**inventory-service.yml**:

```yaml
inventory:
  message: "Inventory default configuration"
  release-id: "inventory-v1"
```

Commit and push the files:

```bash
git add application.yml catalog-service.yml catalog-service-prod.yml inventory-service.yml
git commit -m "config: add initial service configuration"
git push origin main
```

Record the commit SHA. Config Server will use the **main** branch in this lab. When verifying production releases, record both the label and the actual revision.

## 4. Create the Config Server Application

Create a Spring Boot project named **config-server**.

### Dependencies

Add the following dependencies to **pom.xml**:

```xml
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
```

**spring-cloud-config-server** provides Config Server; **spring-cloud-config-monitor** adds the webhook monitor; **spring-cloud-starter-bus-amqp** enables Bus over RabbitMQ.

### Main Class

```java
package com.example.configserver;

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
```

### Configure `application.yml`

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
          clone-on-start: true
          refresh-rate: 10
          username: ${CONFIG_REPO_USERNAME:}
          password: ${CONFIG_REPO_TOKEN:}

        monitor:
          github:
            webhook-secret: ${GITHUB_WEBHOOK_SECRET}
          ignored-paths:
            - "docs/.*"
            - "README\\.md"
          max-paths: 20

    bus:
      trace:
        enabled: true

  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:configbus}
    password: ${RABBITMQ_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info,bustrace
  endpoint:
    health:
      probes:
        enabled: true
```

Substitute appropriate values for the environment variables:

| Variable | Meaning |
|---|---|
| **CONFIG_REPO_URI** | Git clone URL Config Server uses to fetch the repository. |
| **CONFIG_REPO_USERNAME** | Username if a private repository uses HTTPS authentication. |
| **CONFIG_REPO_TOKEN** | Repository read token; never commit to Git. |
| **GITHUB_WEBHOOK_SECRET** | Secret used to verify GitHub webhooks. |
| **RABBITMQ_HOST** | Broker host; defaults to **localhost** for applications running on the host machine. |
| **RABBITMQ_USERNAME / RABBITMQ_PASSWORD** | Broker credentials dedicated to the lab. |

For public repositories, you can omit username/token if the backend permits unauthenticated cloning. For private repositories, use a token with only the required read scope. Never embed credentials inside **CONFIG_REPO_URI**, as the URI may appear in logs.

Set the lab variables before starting Config Server. Replace the URL with the actual clone URL of your repository and generate a dedicated webhook secret:

```bash
export CONFIG_REPO_URI="https://github.com/<owner>/platform-config.git"
export GITHUB_WEBHOOK_SECRET="<random-secret>"
export RABBITMQ_USERNAME="configbus"
export RABBITMQ_PASSWORD="local-only-password"
```

In PowerShell, use the equivalent syntax:

```powershell
$env:CONFIG_REPO_URI = "https://github.com/<owner>/platform-config.git"
$env:GITHUB_WEBHOOK_SECRET = "<random-secret>"
$env:RABBITMQ_USERNAME = "configbus"
$env:RABBITMQ_PASSWORD = "local-only-password"
```

If the repository is private, also set **CONFIG_REPO_USERNAME** and **CONFIG_REPO_TOKEN**. Sample values are for local lab use only; in shared environments, supply secrets from a secret manager instead of storing them in shell profiles or config files.

**refresh-rate: 10** gives the lab a short fetch interval. When a webhook contains a repository URL matching the Git backend URL, Config Server expires the repository's refresh interval before notifying applications. If the payload does not match the repository, applications may still be notified, but the repository may continue serving the stale clone until the next refresh interval. See [repository matching in webhooks](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html).

Repository matching compares **host and repository path**. The comparison ignores protocol, credentials, SSH username, and port; host and path are compared case-insensitively with leading/trailing slashes and the **`.git`** suffix normalized. Thus a GitHub webhook can send an HTTPS `clone_url` while Config Server clones the same repository over SSH:

| Source | Repository URL |
|---|---|
| GitHub webhook `clone_url` | `https://github.com/acme/platform-config.git` |
| Config Server `spring.cloud.config.server.git.uri` | `ssh://git@github.com:2222/acme/platform-config.git` |

Both URLs still match the same repository because the host is `github.com` and the path is `acme/platform-config`. If the host or repository path differs, Config Server may fail to expire the refresh interval: the webhook may still identify which applications to notify, yet the next client configuration read could serve a stale clone. In that case, inspect the payload's `clone_url`/`ssh_url`, the Git URI, and the `version` field from the Environment API.

## 5. Start RabbitMQ

Create a **compose.yaml** file for the lab broker:

```yaml
services:
  rabbitmq:
    image: rabbitmq:3-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: configbus
      RABBITMQ_DEFAULT_PASS: local-only-password
    ports:
      - "5672:5672"
      - "15672:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 10
```

Start it:

```bash
docker compose up -d
docker compose ps
```

The lab's RabbitMQ management UI is accessible at **http://localhost:15672**. Use the sample username and password only in an isolated local environment; replace them with dedicated secrets in staging/production. Never expose the management port to the public Internet.

## 6. Create the Config Client

Create a project named **catalog-service**.

### Dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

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

The Bus starter on the client is required so the client joins the broker and receives **RefreshRemoteApplicationEvent**.

### Configure Config Data

Catalog's **application.yml**:

```yaml
server:
  port: ${SERVER_PORT:8081}

spring:
  application:
    name: catalog-service

  profiles:
    active: prod

  config:
    import: "configserver:${CONFIG_SERVER_URL:http://localhost:8888}"

  cloud:
    config:
      label: ${CONFIG_LABEL:main}

    bus:
      trace:
        enabled: true

  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:configbus}
    password: ${RABBITMQ_PASSWORD:local-only-password}

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh,bustrace
```

The import omits the **optional:** prefix so Config Server is a mandatory configuration source in the lab. If Config Server is unreachable, the application fails startup rather than silently running with incomplete local values. **spring.cloud.config.label** pins the label the client requests; the lab uses **main**, while production releases should use controlled tags/commits.

### Bean Reading Configuration and Supporting Refresh

```java
package com.example.catalog;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class CatalogSettings {

    @Value("${catalog.message:Local fallback}")
    private String message;

    @Value("${catalog.release-id:local}")
    private String releaseId;

    @Value("${catalog.feature.checkout-enabled:false}")
    private boolean checkoutEnabled;

    public String getMessage() {
        return message;
    }

    public String getReleaseId() {
        return releaseId;
    }

    public boolean isCheckoutEnabled() {
        return checkoutEnabled;
    }
}
```

**@RefreshScope** allows the bean to be recreated when the refresh scope is invalidated. The controller holds a proxy to the bean and reads the updated values after the scope is refreshed.

### Endpoint to Observe Configuration

```java
package com.example.catalog;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigViewController {

    private final CatalogSettings settings;

    public ConfigViewController(CatalogSettings settings) {
        this.settings = settings;
    }

    @GetMapping("/api/config")
    public Map<String, Object> config() {
        return Map.of(
            "message", settings.getMessage(),
            "releaseId", settings.getReleaseId(),
            "checkoutEnabled", settings.isCheckoutEnabled()
        );
    }
}
```

Main class:

```java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

The **/api/config** endpoint is solely for lab verification. Never create public endpoints returning the full Environment or properties that could contain secrets.

## 7. Create a Second Config Client to Verify Routing

Create an **inventory-service** project using the same client structure. Update the settings:

```yaml
server:
  port: 8082

spring:
  application:
    name: inventory-service
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main
    bus:
      trace:
        enabled: true
  rabbitmq:
    host: localhost
    port: 5672
    username: configbus
    password: local-only-password

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh,bustrace
```

Inventory's endpoint can return **inventory.message** and **inventory.release-id**. Both applications must share the same broker while having different **spring.application.name** values. If running multiple instances of the same application, ensure each instance's Bus ID is unique; by default it usually combines the application name with the port or instance index.

To give Inventory an equivalent observation endpoint, create the following bean and controller:

```java
package com.example.inventory;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Component
@RefreshScope
class InventorySettings {

    @Value("${inventory.message:Inventory fallback}")
    private String message;

    @Value("${inventory.release-id:local}")
    private String releaseId;

    String getMessage() {
        return message;
    }

    String getReleaseId() {
        return releaseId;
    }
}

@RestController
class InventoryConfigViewController {

    private final InventorySettings settings;

    InventoryConfigViewController(InventorySettings settings) {
        this.settings = settings;
    }

    @GetMapping("/api/config")
    Map<String, String> config() {
        return Map.of(
            "message", settings.getMessage(),
            "releaseId", settings.getReleaseId()
        );
    }
}
```

## 8. Start in the Right Order

Start the broker first, then Config Server, then the clients:

1. RabbitMQ must be healthy.
2. Config Server clones the Git repository and connects to RabbitMQ.
3. Config Clients fetch their Environment from Config Server and connect to the broker.
4. Check health before configuring the webhook.

Example Maven startup commands:

```bash
# Terminal 1 - Config Server
mvn spring-boot:run
```

```bash
# Terminal 2 - Catalog
mvn spring-boot:run
```

```bash
# Terminal 3 - Inventory
mvn spring-boot:run
```

Run each command in its corresponding project directory. If using PowerShell, set environment variables with **`$env:CONFIG_REPO_URI = "..."`** before running Maven; the **`export`** syntax in examples is for Bash only.

Verify:

```bash
curl -i http://localhost:8888/actuator/health
curl -i http://localhost:8081/actuator/health
curl -i http://localhost:8082/actuator/health
```

If Config Server fails to clone the repository, check the URL, credentials, DNS, and Git read permissions before continuing.

## 9. Verify Config Server Serves the Expected Configuration

Call the Environment API directly:

```bash
curl -H "Accept: application/json" \
  http://localhost:8888/catalog-service/prod/main
```

Check these fields:

- **name** is **catalog-service**.
- **profiles** contains **prod**.
- **label** is **main**.
- **version** is the Git commit checked out by the server.
- **propertySources** contains **catalog-service.yml**, **catalog-service-prod.yml**, and appropriate shared sources.

Query Inventory:

```bash
curl -H "Accept: application/json" \
  http://localhost:8888/inventory-service/default/main
```

Check client endpoints:

```bash
curl http://localhost:8081/api/config
curl http://localhost:8082/api/config
```

Initial output for Catalog is expected to have **releaseId** equal to **catalog-prod-v1**; Inventory has **inventory-v1**.

If the Environment API returns the right data while **/api/config** is wrong, investigate the Config Client, active profile, **@RefreshScope**, and configuration source order. If the Environment API itself is wrong, fix the Git backend, application/profile/label, or repository first.

## 10. Expose the Webhook Endpoint Safely

The Git provider needs to reach Config Server from the Internet. Do not configure the webhook to point to **localhost**; that address refers to the Git provider's host, not the machine running Config Server.

For a local lab:

- Use an authenticated/access-restricted HTTPS tunnel mapping to port **8888**.
- Forward only the required endpoint.
- Never expose RabbitMQ or Actuator management ports through the tunnel.
- Use a dedicated webhook secret for the lab.
- Tear down the tunnel when finished.

For staging/production, place Config Server behind a controlled HTTPS ingress or API gateway. Expose only **/monitor** to the webhook provider and required endpoints; protect the Environment API, Actuator, and broker with separate network policies.

## 11. Configure the GitHub Webhook

In the **platform-config** repository:

1. Open **Settings → Webhooks → Add webhook**.
2. Set Payload URL to **https://<public-host>/monitor**.
3. Select Content type **application/json**.
4. Enter the secret matching **GITHUB_WEBHOOK_SECRET** on Config Server.
5. Select **Just the push event**.
6. Enable SSL verification.
7. Save the webhook.

Selecting **Just the push event** filters only the event type, not the branch. GitHub sends push payloads for every pushed ref; the **`ref`** field in the payload identifies the specific ref, such as **`refs/heads/main`** or **`refs/heads/feature-x`**. If you want only the `main` branch to trigger a refresh, filter `ref` at the ingress/CI layer or in a custom `PropertyPathNotificationExtractor`. Example logic inside an extractor handling GitHub pushes after webhook validation:

```java
if (!"push".equals(headers.getFirst("X-GitHub-Event"))) {
    return null; // not a GitHub push; let other extractors handle it
}
if (!"refs/heads/main".equals(payload.get("ref"))) {
    return new PropertyPathNotification(); // recognized push, but do not refresh
}
// For ref main, continue extracting changed file paths.
```

Register this extractor with appropriate ordering so it handles GitHub pushes ahead of the default extractor; returning an empty notification prevents non-`main` requests from falling through to other extractors. Keep Config Server's webhook signature validation intact when adding branch filtering.

For GitHub push payloads, Config Monitor's default extractor reads the file lists in each commit: **`commits[].added`**, **`commits[].modified`**, and **`commits[].removed`**. These are the paths the monitor uses to determine which applications to notify; if branch filtering is needed, check **`ref`** before converting these lists into notifications.

GitHub caps push webhook payloads at **2,048 commits**. A push exceeding this limit does not include the full commit list in the webhook; therefore, paths extracted from the payload cannot be assumed to represent all changes in that push. For large batches, let CI compute the full diff via Git/provider APIs or emit an explicit path manifest, then call `/monitor` in controlled batches. After receiving a webhook, cross-check the commit/revision and actual destination set to catch truncated payloads.

GitHub signs the raw request body with HMAC-SHA256 and sends the signature in the **X-Hub-Signature-256** header. Config Server verifies the signature against **spring.cloud.config.server.monitor.github.webhook-secret**; requests with missing or invalid signatures are rejected with HTTP 403. When no secret is configured for a provider, the monitor endpoint rejects webhooks by default. Never disable the validation filter just to make a webhook pass. See [Webhook Secret Validation](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html).

Ensure:

- The secret on GitHub and Config Server matches.
- The secret is not committed to Git or baked into container images.
- Config Server is running with the expected environment variables.
- The repository URL in the webhook payload matches the repository configured in the Git backend.
- Config Server can fetch new revisions after a push.

## 12. Make a Change and Observe Automatic Refresh

Open **catalog-service-prod.yml** in the Git repository and update its contents:

```yaml
catalog:
  message: "Catalog production configuration v2"
  release-id: "catalog-prod-v2"
  feature:
    checkout-enabled: false
```

Commit and push:

```bash
git add catalog-service-prod.yml
git commit -m "config(catalog): publish production v2"
git push origin main
```

Observe step by step:

1. The Git provider records a successful webhook delivery.
2. Config Server receives `POST` **/monitor** and verifies the signature.
3. Monitor extracts the path **catalog-service-prod.yml**.
4. Config Server infers the Catalog application destination.
5. Config Server publishes **RefreshRemoteApplicationEvent**.
6. RabbitMQ routes the event to matching Config Clients.
7. The Catalog client reloads its Environment and refreshes its beans.
8. Inventory does not need to change because Catalog's dedicated file does not target Inventory.

Wait for the webhook and refresh to finish, then check:

Before concluding whether Bus/client refresh succeeded or failed, verify that **Config Server has fetched the new revision**. Call the Environment API with the same application, profile, and label used by Catalog:

```bash
curl -sS -H "Accept: application/json" \
  http://localhost:8888/catalog-service/prod/main \
  | jq '{name, profiles, label, version, releaseIds: [.propertySources[].source["catalog.release-id"]]}'
```

Compare `version` with the SHA of the commit just pushed and verify `releaseIds` includes **`catalog-prod-v2`** instead of **`catalog-prod-v1`**. If Config Server still returns the old version/marker, investigate repository URL matching, `refresh-rate`, Git fetch, and caching first; no need to investigate Bus yet. If Config Server returns the new revision and marker while the client still serves old values, switch to inspecting the notifier, broker, Bus ID/destination, and client refresh logs.

```bash
curl http://localhost:8081/api/config
curl http://localhost:8082/api/config
```

Catalog must return **catalog-prod-v2**; Inventory still returns **inventory-v1**. If values do not update, use the troubleshooting matrix below to pinpoint the failing stage.

## 13. Test Refresh Scope

Make two more separate changes to verify routing.

| Change in Git | Expected Client Receiving Refresh | Verification Result |
|---|---|---|
| **catalog-service-prod.yml** | **catalog-service** | Catalog updates its release marker; Inventory stays unchanged. |
| **inventory-service.yml** | **inventory-service** | Inventory updates its marker; Catalog stays unchanged. |
| **application.yml** | All matching applications | Both Catalog and Inventory can receive a refresh. |
| **docs/runbook.md** | No clients | No refresh triggered if the path is ignored. |

Config Monitor infers applications from filenames by default: **foo.properties** targets **foo**, while **application.properties** targets all applications. With YAML, use the repository's corresponding naming convention. You can use **ignored-paths** to exclude documentation or unrelated files. Each notification processes at most 20 paths by default; **max-paths** adjusts this limit. See [Ignoring Paths and Path Matching](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html).

### Hyphenated Filenames Are a Heuristic

`PropertyPathEndpoint` infers service names by taking the file's basename and progressively stripping trailing hyphen-separated segments. Thus **`catalog-service-prod.yml`** can generate the candidates **`catalog-service-prod`**, **`catalog-service`**, and **`catalog`**. If your system has applications matching multiple candidates, one change could trigger unintended refreshes across multiple services.

Spring Cloud Config 5.1 caps the number of hyphens considered via **`spring.cloud.config.server.monitor.max-dashes`**; the default is **20**. You can tune this limit to match your application naming convention:

```yaml
spring:
  cloud:
    config:
      server:
        monitor:
          max-dashes: 20
```

This limit prevents generating too many candidates, though it does not turn the heuristic into a strict one-to-one mapping. If webhook payloads carry explicit target application info and require strict mapping, use a custom `PropertyPathNotificationExtractor` to normalize/allowlist paths to defined targets; if mapping needs go beyond default basename rules, customize the corresponding routing step as well. Once configured, inspect the `/monitor` response and actual destinations in the Bus/HTTP notifier before treating the mapping as accurate.

## 14. Track Bus Events and ACKs

Enable tracing on Config Server and the clients:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true
```

When a **TraceRepository** is present in the application, Spring Cloud Bus can record sent events and ACKs from each instance. Useful fields:

| Field | Meaning |
|---|---|
| **type** | Event type, such as **RefreshRemoteApplicationEvent**. |
| **id** | ID used to correlate events and ACKs. |
| **origin** | Instance that emitted the event. |
| **destination** | Target application/instance. |
| **signal** | **spring.cloud.bus.sent** or **spring.cloud.bus.ack**. |

The `application.yml` files for Config Server, Catalog, and Inventory in this lab already expose the **`bustrace`** endpoint alongside `health`, `info`, and other needed endpoints. Read traces on each process:

```bash
curl http://localhost:8888/actuator/bustrace
curl http://localhost:8081/actuator/bustrace
curl http://localhost:8082/actuator/bustrace
```

Trace storage and formatting depend on the Spring Cloud Bus/Spring Boot version. If the endpoint is missing in your release train, check the endpoint ID and Actuator configuration for that version; use Bus logs, broker metrics, and client refresh logs as alternative evidence. Expose trace endpoints only on the management network and require authentication. See [Spring Cloud Bus tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html).

An ACK confirms that an instance received the Bus event; it does not prove business beans applied the new values. Therefore, always verify **/api/config** or a safe release marker as well.

## 15. Test a Webhook with an Invalid Signature

Send a dummy request carrying the GitHub event header but an invalid signature. Config Server must reject the request with HTTP 403.

There is no need to include real configuration or secrets in the body. The goal is simply to confirm webhook validation is active.

If the dummy request is still accepted:

- Check **spring.cloud.config.server.monitor.github.webhook-secret**.
- Verify Config Server picked up the new environment variable and was restarted.
- Check whether **validation-filter-enabled** or **github.validation-enabled** was disabled.
- Confirm the request is hitting the expected ingress and Config Server instance.

Never disable webhook validation in shared environments to bypass signature errors.

## 16. Troubleshooting Matrix

| Symptom | Checkpoint | Resolution |
|---|---|---|
| GitHub delivery timeout | Public URL, TLS, ingress, and port | Check tunnel/ingress and routing to **/monitor**. |
| **/monitor** returns 403 | Webhook secret and **X-Hub-Signature-256** | Align secrets, verify raw-body signature; do not disable the filter. |
| **/monitor** returns 404 | Webhook URL or endpoint not enabled | Verify **spring-cloud-config-monitor** and the **/monitor** URL. |
| Webhook 2xx but Config Server returns old version | Repository URL in payload and Git **refresh-rate** | Ensure repo host/path match, check Git fetch and **version**. |
| Config Server receives webhook but emits no Bus event | Bus starter, broker connection, and publisher logs | Enable Bus on server, check RabbitMQ credentials/ACLs. |
| A client misses the event | Bus starter, Bus ID, destination, and broker consumer | Enable Bus on client, ensure unique IDs and broker connectivity. |
| Client ACKs but API values do not change | Config Data fetch, profile/label, and bean lifecycle | Check refreshed Environment, **@RefreshScope**, and bind/rebind. |
| Every application refreshes | **application.yml** file or path mapping | Check changed files and destination; split per-application files where appropriate. |
| Only part of a batch is processed | **max-paths** and warning logs | Split batches or raise the limit in a controlled way. |
| Client starts with stale values | Optional import or Config Server unavailable at startup | Check startup logs and enforce a mandatory configuration source. |

### Stage-by-Stage Diagnosis

Follow this sequence so you never mistake a successful webhook delivery for a successful refresh:

1. Does the Git provider show a delivery record and what HTTP response did it get?
2. Does Config Server log receiving **/monitor** and passing authentication?
3. Was the repository URL matched to expire the refresh interval?
4. Does Config Server's Environment API return the new commit?
5. Was **RefreshRemoteApplicationEvent** published?
6. Did the broker deliver the event and did clients ACK?
7. Did the client reload its Environment successfully?
8. Do bean/endpoint values reflect the new release marker?

## 17. Manual Refresh for Recovery

Webhooks and Bus form the automated path. During investigation, you can trigger a manual refresh on an individual instance to isolate whether the fault lies in Bus or the Config Client.

If the **refresh** endpoint is exposed and secured, the following request refreshes only the targeted instance:

```bash
curl -X POST http://localhost:8081/actuator/refresh
```

To request a Bus refresh across multiple instances, Spring Cloud Bus provides **POST /actuator/busrefresh** when exposed and secured. This endpoint does not replace fixing the webhook or Git backend; it is solely an intentional manual refresh operation. Never expose refresh endpoints to the public Internet.

If you want to use that endpoint in the lab, add **busrefresh** to the client's **management.endpoints.web.exposure.include** list, such as **health,info,refresh,busrefresh**. Keep the endpoint on the management network and enable authentication before using it.

## 18. Configuration Rollback

Suppose release **catalog-prod-v2** has a defect. Take a previously verified commit, such as the commit containing **catalog-prod-v1**, then create/select a rollback tag or revert the faulty commit on the active branch.

Procedure:

1. Identify the stable commit in Git history.
2. Push the rollback revision to the remote under a traceable tag/commit; if clients track the lab **main** branch, create a revert commit undoing the faulty change and push it.
3. Call the Environment API with the application/profile and rollback label, verifying **version** and the release marker before touching clients.
4. If clients pin a tag/commit via **`spring.cloud.config.label`**, update the label in deployment/environment settings and perform a rolling redeploy or restart so Config Data import restarts with the new label.
5. If clients track the **main** branch, wait for the webhook to process the revert commit; once Config Server returns the rolled-back revision, trigger refresh via the active Bus/HTTP notifier.
6. Verify each instance/cohort restarted or refreshed and returns the expected release marker.
7. Document the incident, offending commit, rollback revision, and approver.

**Note:** `spring.cloud.config.label` is evaluated when the Config Client bootstraps Config Data. A webhook or Bus refresh inside a running process does not change the already-bootstrapped label. For label-pinned clients, changing an environment variable or deployment manifest alone is not enough; you must roll new processes via rolling restart/redeploy and verify `version` across every cohort.

Do not force-update already released tags. Preserve commit history for auditing. If the configuration change involved secret rotation or external schemas, verify target systems remain compatible with the older revision before rolling back.

## 19. Hardening Before Production Use

This lab uses RabbitMQ and illustrative credentials. Before moving to production:

- Use HTTPS for Git webhooks and the Config Server API.
- Enforce webhook secret validation; rotate secrets on a schedule.
- Never commit Git tokens, RabbitMQ passwords, or application secrets.
- Use a secret manager or Vault to supply credentials.
- Restrict Git token permissions to read-only.
- Scope RabbitMQ users, vhosts, and permissions per application.
- Place Config Server and the broker inside a private network.
- Secure Actuator, the Environment API, **/refresh**, and **/busrefresh**.
- Use protected branches, code review, CI, and immutable release tags.
- Monitor Bus ACKs, Git revisions, refresh failures, and convergence time.
- Test webhook retries/duplicates and maintain a compensating refresh process for offline clients.
- Set sensible timeouts/retries for Git fetch and the broker; verify Config Server replicas serve the same revision.

Do not use **application.yml** for minor changes if it causes unnecessary system-wide refreshes. Splitting files per application narrows the blast radius.

## 20. Lab Completion Checklist

- [ ] Git repository contains **application.yml** and dedicated files per application/profile.
- [ ] Config Server clones the Git repository.
- [ ] Config Server includes **spring-cloud-config-monitor**.
- [ ] Config Server and Config Clients all include the Spring Cloud Bus AMQP starter.
- [ ] RabbitMQ is healthy and all applications connect to the broker.
- [ ] The Environment API returns the expected application, profile, label, and version.
- [ ] The GitHub webhook points to HTTPS **/monitor** and subscribes only to push events.
- [ ] The webhook secret is configured on both GitHub and Config Server.
- [ ] Requests with an invalid signature receive HTTP 403.
- [ ] Pushing a change to Catalog's file refreshes Catalog.
- [ ] Pushing a change to the shared file refreshes matching clients.
- [ ] Bus sent/ACK events or equivalent logs can be correlated.
- [ ] Application APIs return the new release marker.
- [ ] Tested a failure scenario and executed a rollback.

## 21. Key Points to Remember

- **/monitor** receives webhooks; **spring-cloud-config-monitor** must be present on Config Server.
- **RefreshRemoteApplicationEvent** is propagated over Bus when Bus is active on both Config Server and Config Clients.
- The Git provider sends notifications; the Git repository remains the canonical configuration source.
- Webhook secret validation blocks unauthenticated callers from triggering refreshes.
- Changed filenames determine target application destinations; **application.yml** can affect all applications.
- Matching the repository URL in the payload lets Config Server expire **refresh-rate** so the next read fetches the new commit.
- A Bus ACK proves the event was received; application APIs/new release markers prove the configuration took effect.
- Git branches are convenient for labs; production should use traceable revisions/tags.
- Alerting, reconciliation, and rollback mechanisms are needed for clients that miss events.

Once you complete this lab, a Git commit can trigger a controlled end-to-end refresh: the webhook is authenticated, Config Server identifies changed files and the repository, Bus distributes the event, Config Clients reload the new configuration, and release markers prove applications applied the change.

## References

- [Spring Cloud Config – Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Bus – Quickstart](https://docs.spring.io/spring-cloud-bus/reference/quickstart.html)
- [Spring Cloud Bus – Configuration and Tracing](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
