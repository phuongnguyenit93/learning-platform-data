# Setting Up Prometheus, Spring Boot, Node Exporter, Grafana, and Alertmanager with Compose

## 1. Objective of the Capstone Hands-on Project

You have a Spring Boot service and want to build an observability stack consisting of **five containers**. Operators need to see how many requests/s the application is handling, how many 5xx errors occur, HTTP latency, how many resources remain on the Linux host, and whether, when errors increase, alerts flow from Prometheus to Alertmanager and a test webhook.

This lesson belongs to the **Hands-on Project** chapter, with the topic **"Setting Up Prometheus, Spring Boot, Node Exporter, Grafana, and Alertmanager with Compose"** in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Related parts of the module include the metric/time-series model, scraping, discovery/relabeling, PromQL, rules, TSDB, dashboards, and performance/cardinality control. `SPECIAL_NOTE` is provided empty.

### 1.1. Five Components and Responsibilities

| Component | Role | Endpoint/output to verify |
| --- | --- | --- |
| Spring Boot + Micrometer | Handle HTTP, emit metrics, receive lab webhook | `/api/work`, `/actuator/prometheus`, `/alerts` |
| Prometheus | Scrape metrics, store in TSDB, query PromQL, evaluate alerts | `/targets`, `/api/v1/query`, `/api/v1/rules` |
| Node Exporter | Expose Linux CPU, memory, filesystem metrics | `node-exporter:9100/metrics` |
| Grafana | Provision datasource/dashboard and visualize | `127.0.0.1:3000` |
| Alertmanager | Receive alerts, grouping/routing, send lab webhook | `127.0.0.1:9093` |

### 1.2. Expected Outcomes

After **the learner runs the lab independently**:

1. `docker compose ps` shows 5 running services.
2. `/actuator/prometheus` exposes the business metric `demo_requests_total` and latency histogram.
3. Prometheus has 4 scrape jobs: Spring Boot, Node Exporter, Prometheus self, and Alertmanager.
4. `up` for healthy targets equals 1.
5. Grafana has the `prometheus-lab` datasource and the `demo-compose-overview` dashboard.
6. Generating an error workload causes the `DemoHighErrorRatio` rule to fire; Alertmanager receives it and sends the `/alerts` webhook while Spring Boot is still running.
7. Stopping Spring Boot sets `up{job="spring-app"}=0`; the `SpringAppDown` alert can fire; **the webhook to the dead app cannot be received** — an intentional, verified limitation.
8. The learner has a runbook for troubleshooting port, DNS, scrape, Grafana, alerts, and rollback issues.

**STEP 4 Limitation:** the worker only writes content to the assigned Markdown file. The commands/labs are presented for the learner to execute themselves, not as results already run by the worker. The technical Content QA round (STEP 6) is in another stage.

## 2. Architecture Diagram and Critical Dependencies

```mermaid
flowchart LR
    CLIENT["Learner / curl"] -->|"GET /api/work"| APP["spring-app:8080<br/>Micrometer / Actuator"]
    PROM["prometheus:9090<br/>TSDB + PromQL + rules"] -->|"GET /actuator/prometheus"| APP
    PROM -->|"GET /metrics"| NODE["node-exporter:9100"]
    PROM -->|"self-scrape"| PROM
    PROM -->|"GET /metrics"| AM["alertmanager:9093"]
    GRAF["grafana:3000"] -->|"PromQL HTTP API"| PROM
    PROM -->|"firing alerts"| AM
    AM -->|"POST /alerts"| APP
```

### 2.1. Two Separate Paths: Metrics and Alerts

**Metrics path:** Spring Boot/Node Exporter expose → Prometheus scrape → TSDB → Grafana query. **Alerts path:** Prometheus rule evaluation → pending/firing → Alertmanager route/group → webhook.

`up=1` does not mean an alert has been sent. A firing alert in Prometheus does not prove the Alertmanager receiver received it.

### 2.2. Intentional Circular Dependency of the Lab Webhook

To keep the stack to exactly five services, Spring Boot receives Alertmanager's webhook at `POST /alerts`. This is sufficient to demonstrate notification delivery for an error-ratio alert **while the app is still alive**.

When the app dies, Alertmanager can receive `SpringAppDown` but **cannot deliver the webhook to the dead application**. This design is **for learning only**, not for production. In production, you need an independent receiver such as an on-call paging system, a separate staging webhook sink, or an alerting service in a different failure domain, along with Watchdog/dead-man's-switch monitoring.

### 2.3. Compose Scope

Compose demonstrates Docker networking, filesystem mounts, processes, storage, and PromQL on a single host; it does not represent a Kubernetes Operator, multi-zone HA, service mesh, long-term storage, or production security.

## 3. Prerequisites

| Item | Requirement |
| --- | --- |
| Docker | Working Engine/Desktop with `docker compose` v2 |
| Host | Linux recommended; sufficient CPU/RAM/disk for 5 services and Maven build |
| Ports | Host ports 3000, 8080, 9090, 9093 not in use |
| Internet | Able to pull images and Maven dependencies; offline requires mirror/cache |
| Tools | Bash/WSL shell; `docker`, `curl`; `jq` optional |
| Permissions | Deploy only on an authorized lab machine, not production |

```bash
docker version
docker compose version
docker info
```

### 3.1. Docker Desktop Is Not Native Linux Host Metrics

Node Exporter can read the Linux host kernel/procfs when bind-mounted properly. However, Docker Desktop on Windows/macOS typically runs a Linux VM: `node_cpu_seconds_total` and `node_memory_MemAvailable_bytes` may describe the **Linux VM**, not native Windows/macOS CPU/RAM. For a Windows host, an appropriate Windows exporter is required.

### 3.2. Communication Within the Docker Network

| Service | Container port | Host publish |
| --- | ---: | --- |
| `spring-app` | 8080 | `127.0.0.1:8080` |
| `prometheus` | 9090 | `127.0.0.1:9090` |
| `node-exporter` | 9100 | Not published |
| `grafana` | 3000 | `127.0.0.1:3000` |
| `alertmanager` | 9093 | `127.0.0.1:9093` |

DNS names like `spring-app` or `prometheus` only resolve from containers within the same Compose network. The host browser uses `127.0.0.1`. Inside Grafana, `localhost:9090` is the **Grafana container**, not Prometheus.

### 3.3. Publishing Local Ports Only

All host port mappings in this lab bind to `127.0.0.1` to reduce accidental exposure of APIs to external networks. That does not replace HTTPS, authentication, and production firewalls.

## 4. Project Directory Structure

```text
prometheus-compose-lab/
├── compose.yaml
├── .env
├── .env.example
├── .gitignore
├── spring-app/
│   ├── Dockerfile
│   ├── pom.xml
│   └── src/main/
│       ├── java/com/example/observability/
│       │   ├── DemoMetricsApplication.java
│       │   └── DemoController.java
│       └── resources/application.yml
├── prometheus/
│   ├── prometheus.yml
│   ├── rules/demo.rules.yml
│   └── tests/demo.test.yml
├── alertmanager/
│   └── alertmanager.yml
└── grafana/
    ├── provisioning/
    │   ├── datasources/prometheus.yml
    │   └── dashboards/dashboards.yml
    └── dashboards/demo-overview.json
```

### 4.1. Create a New Directory

```bash
mkdir -p prometheus-compose-lab
cd prometheus-compose-lab
mkdir -p spring-app/src/main/java/com/example/observability
mkdir -p spring-app/src/main/resources
mkdir -p prometheus/rules prometheus/tests alertmanager
mkdir -p grafana/provisioning/datasources grafana/provisioning/dashboards
mkdir -p grafana/dashboards
```

Do not run file creation/writing commands inside an existing production configuration.

### 4.2. `.gitignore`

```gitignore
.env
*.log
spring-app/target/
.idea/
.vscode/
.DS_Store
```

### 4.3. `.env.example`

```dotenv
GRAFANA_ADMIN_PASSWORD=replace-with-a-unique-local-password
```

```bash
cp .env.example .env
# Use an editor to change the value in .env before running Compose.
```

Do not commit `.env`. This password is only sufficient for a local lab; production requires a secret manager, accounts/permissions, TLS, and a private network.

### 4.4. Example Versions

The examples below use Spring Boot `3.5.16`, Java `21`, Maven builder `3.9.11-eclipse-temurin-21`, Prometheus `v3.5.0`, Node Exporter `v1.9.1`, Grafana `12.1.1`, and Alertmanager `v0.28.1`. These are a **fixed baseline for learning**, not claimed to be the latest or runnable on every architecture. Verify tags/digests and apply security patches according to release policy in real deployments; do not use `latest` for reproducibility.

## 5. Complete Compose File: Five Services on a Dedicated Network

Save `compose.yaml` at the project root:

```yaml
name: prometheus-compose-lab

services:
  spring-app:
    build:
      context: ./spring-app
      dockerfile: Dockerfile
    image: local/spring-metrics-demo:0.1.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - monitoring

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=2d
      - --web.listen-address=0.0.0.0:9090
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - ./prometheus/tests:/etc/prometheus/tests:ro
      - prometheus-data:/prometheus
    networks:
      - monitoring

  node-exporter:
    image: quay.io/prometheus/node-exporter:v1.9.1
    restart: unless-stopped
    pid: host
    command:
      - --path.rootfs=/host
      - --path.procfs=/host/proc
      - --path.sysfs=/host/sys
    volumes:
      - /:/host:ro,rslave
    expose:
      - "9100"
    networks:
      - monitoring

  alertmanager:
    image: prom/alertmanager:v0.28.1
    restart: unless-stopped
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
      - --web.listen-address=0.0.0.0:9093
    ports:
      - "127.0.0.1:9093:9093"
    volumes:
      - ./alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    networks:
      - monitoring

  grafana:
    image: grafana/grafana:12.1.1
    restart: unless-stopped
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: "${GRAFANA_ADMIN_PASSWORD:?Set GRAFANA_ADMIN_PASSWORD in .env}"
      GF_USERS_ALLOW_SIGN_UP: "false"
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
    networks:
      - monitoring

networks:
  monitoring:
    driver: bridge

volumes:
  prometheus-data:
  alertmanager-data:
  grafana-data:
```

### 5.1. Section-by-Section Explanation

- `build.context` points to the Spring Boot source; the Dockerfile uses a multi-stage build.
- `ports: "127.0.0.1:HOST:CONTAINER"` exposes only to the host loopback. Node Exporter uses `expose` and does not publish a host port.
- Config bind mounts use `:ro`, reducing the chance of processes accidentally modifying source configs.
- Named volumes preserve Prometheus TSDB, Alertmanager local state, and the Grafana database across normal `docker compose down`.
- `--storage.tsdb.retention.time=2d` is solely to cap lab retention; do not use it to size production disk.
- All services are on the `monitoring` bridge network, providing Docker DNS by service name.
- `depends_on` is omitted because Prometheus can retry scrapes while the app is not yet ready and Grafana retries the datasource. A few initial `up=0` scrapes are acceptable.

### 5.2. `depends_on` Does Not Mean Readiness

If you want to gate startup on readiness, add a real healthcheck in the dependency and use `depends_on.condition: service_healthy`. Compose short-form only waits for the container to be *started*. Do not put `curl` into a healthcheck for an image without curl or into `node-exporter` if the image lacks a shell.

### 5.3. Named Volumes and Cleanup Commands

`docker compose down` stops/removes containers and the network while normally keeping named volumes; `docker compose down -v` deletes project volumes as well, **losing lab TSDB and Grafana state**. Only run `-v` when you intend to delete data and have verified the right project/volumes.

### 5.4. Node Exporter Host Mounts Are Sensitive Privileges

`pid: host` together with `/:/host:ro,rslave` lets the exporter read Linux host namespaces/filesystem. It is not a safe default configuration for multi-tenant production. Because a bridge network is used, some network collectors may reflect the container namespace rather than necessarily the host; Docker Desktop typically reflects the Linux VM rather than the physical OS. On hosts with bind-mount restrictions, an appropriate Compose variant may be needed instead of forcing privileged mode on Windows/macOS.

### 5.5. No Cloud or External Backend Required

The lesson does not require Kubernetes, Grafana Cloud, remote_write, SMTP, PagerDuty, or an external webhook sink. This lets the lab run offline at runtime once dependencies/images are downloaded; however, it does **not** demonstrate HA, external alert delivery, or long-term storage.

## 6. Spring Boot: Maven `pom.xml`

Save `spring-app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>demo-metrics</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <name>demo-metrics</name>

  <properties>
    <java.version>21</java.version>
  </properties>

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
      <groupId>io.micrometer</groupId>
      <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

### 6.1. Why Are Three Dependencies Needed?

- `spring-boot-starter-web`: HTTP endpoints to generate requests and receive the lab webhook.
- `spring-boot-starter-actuator`: management/health endpoints and Micrometer auto-configuration.
- `micrometer-registry-prometheus`: translates metrics from Micrometer into Prometheus exposition format; no need to write a custom `/metrics` parser.

### 6.2. Why Pin the Spring Boot Version?

A specific version provides reproducibility and consistent Maven dependency management. `3.5.16` is a released version in the 3.5.x line; for a real system, choose a still-supported patch and check recent advisories rather than copying a version number verbatim just because the lesson uses it.

## 7. Application Startup Class

Save `spring-app/src/main/java/com/example/observability/DemoMetricsApplication.java`:

```java
package com.example.observability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoMetricsApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoMetricsApplication.class, args);
    }
}
```

The file must be in the exact package path so Spring Boot component scanning finds `DemoController` in the same package. If the class is in another package, the controller may not be instantiated, resulting in HTTP 404.

## 8. Controller Class: Low-Cardinality Metrics Easy to Compute by Hand

Save `spring-app/src/main/java/com/example/observability/DemoController.java`:

```java
package com.example.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.time.Duration;
import java.util.Map;

@RestController
public class DemoController {

    private final Counter okRequests;
    private final Counter errorRequests;
    private final Counter alertWebhooks;
    private final Timer okLatency;
    private final Timer errorLatency;

    public DemoController(MeterRegistry registry) {
        this.okRequests = Counter.builder("demo.requests")
                .description("Number of synthetic requests, by outcome")
                .tag("outcome", "ok")
                .register(registry);

        this.errorRequests = Counter.builder("demo.requests")
                .description("Number of synthetic requests, by outcome")
                .tag("outcome", "error")
                .register(registry);

        this.alertWebhooks = Counter.builder("demo.alert.webhooks")
                .description("Alertmanager webhooks received by this lab")
                .register(registry);

        this.okLatency = createLatencyTimer(registry, "ok");
        this.errorLatency = createLatencyTimer(registry, "error");
    }

    private Timer createLatencyTimer(MeterRegistry registry, String outcome) {
        return Timer.builder("demo.work.duration")
                .description("Synthetic work duration")
                .tag("outcome", outcome)
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(200),
                        Duration.ofSeconds(1)
                )
                .register(registry);
    }

    @GetMapping("/api/work")
    public ResponseEntity<Map<String, String>> work(
            @RequestParam(defaultValue = "false") boolean fail,
            @RequestParam(defaultValue = "0") long sleepMs) {

        long boundedSleep = Math.min(Math.max(sleepMs, 0), 2_000);
        Timer timer = fail ? errorLatency : okLatency;

        return timer.record(() -> {
            if (boundedSleep > 0) {
                try {
                    Thread.sleep(boundedSleep);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return ResponseEntity.status(503)
                            .body(Map.of("outcome", "interrupted"));
                }
            }

            if (fail) {
                errorRequests.increment();
                return ResponseEntity.status(500)
                        .body(Map.of("outcome", "error"));
            }

            okRequests.increment();
            return ResponseEntity.ok(Map.of("outcome", "ok"));
        });
    }

    @PostMapping("/alerts")
    public ResponseEntity<Void> receiveAlert(@RequestBody String payload) {
        alertWebhooks.increment();
        // LAB ONLY: limit the logged payload. Never log production secrets.
        String shortPayload =
                payload.substring(0, Math.min(payload.length(), 500));
        System.out.println("LAB_ALERT_WEBHOOK " + shortPayload);
        return ResponseEntity.noContent().build();
    }
}
```

### 8.1. Why Doesn't the Java Metric Name Contain `_total`?

The Micrometer counter is declared as `demo.requests`, and the Prometheus registry normalizes it to `demo_requests_total` per counter naming conventions. **Do not** name the Java meter `demo_requests_total` and assume it will be exposed with the exact same name if the registry appends the suffix again.

### 8.2. Low Cardinality of the `outcome` Label

Only two intentional values: `ok` and `error`. Do not use `user_id`, `request_id`, raw URLs, or stack traces as labels because the number of series will explode. Each call to `/api/work` creates one increment in the corresponding outcome counter.

### 8.3. Timer with `serviceLevelObjectives`

The SLO boundaries 50ms, 200ms, and 1s generate histogram bucket boundaries so you can use `rate(demo_work_duration_seconds_bucket[...])` and `histogram_quantile`. The returned value is an estimate from buckets, not the exact p95 of all requests.

### 8.4. HTTP 500 Requests Are Intentional

`GET /api/work?fail=true` always returns 500 to produce measurable errors. It **does not make `up=0`** if `/actuator/prometheus` is still functioning; `up` measures scrape health, not the business HTTP error ratio.

### 8.5. An In-App Webhook Is Not an Independent Receiver

`POST /alerts` returns 204 and increments `demo_alert_webhooks_total`. Alertmanager can deliver the payload while the app is still running. If the app stops, this webhook stops working too; observe Alertmanager UI/retry logs and explain this operational limitation.

### 8.6. Interrupted Thread Case

If `Thread.sleep` is interrupted, the method returns 503 without incrementing `demo_requests_total{outcome="error"}`. This is a branch **outside the simulated `fail=true` error**; in production applications, standardize HTTP metrics via server instrumentation rather than manually counting every outcome. Spring Boot also provides `http_server_requests_seconds_*` depending on the registry/settings.

## 9. Actuator Exposure in `application.yml`

Save `spring-app/src/main/resources/application.yml`:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: compose-demo
```

### 9.1. Accessible Endpoints

- `GET /actuator/health`: application health (managed by Actuator).
- `GET /actuator/prometheus`: Prometheus exposition; requires the Prometheus registry and web exposure.
- `GET /api/work`: test workload.
- `POST /alerts`: lab webhook declared by the controller.

**By default, Spring Boot does not expose all Actuator endpoints over HTTP.** Enable specifically `health,info,prometheus`; do not open `env`, `heapdump`, `threaddump`, `shutdown`, or `*` for debugging convenience.

### 9.2. Common Tag `application`

`management.metrics.tags.application=compose-demo` attaches an application tag. The expressions in this lesson primarily use `job`/`outcome` and do not rely on exact label order, since labels in Prometheus have no meaningful ordering.

### 9.3. Securing Endpoints in Production

The lab publishes unauthenticated loopback HTTP. Production should restrict access with network policies, TLS/auth, a separate management port if needed, and allow only the Prometheus scraper to access metrics. Alert-receiving webhooks must authenticate the sender and avoid logging sensitive information.

## 10. Multi-Stage Spring Boot Dockerfile

Save `spring-app/Dockerfile`:

```dockerfile
FROM maven:3.9.11-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
COPY src ./src
RUN mvn -B -ntp -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --from=build \
    /workspace/target/demo-metrics-0.0.1-SNAPSHOT.jar \
    /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

### 10.1. Why Use Multi-Stage?

The first stage contains Maven/JDK for building; the second stage only has the Java Runtime and JAR. Neither the entire Maven cache nor source code is included in the runtime image. `USER 10001:10001` reduces application privileges, though production still requires image scanning, dependency updates, filesystem policies, and runtime limits.

### 10.2. Explaining `-DskipTests`

This lab focuses on Compose/Prometheus, so the Docker build skips JVM test execution to reduce dependencies. In production CI, run unit/integration tests separately and verify they PASS; never treat a test-skipping build as evidence of quality.

### 10.3. Built JAR Path Must Match Maven

`artifactId=demo-metrics` and `version=0.0.1-SNAPSHOT` produce a JAR named `demo-metrics-0.0.1-SNAPSHOT.jar` via the Spring Boot Maven plugin. If you change artifactId/version or packaging, update `COPY` accordingly.

### 10.4. Node Exporter and Kernel Incompatibilities Are Not Spring Boot Bugs

If Node Exporter fails to start on Docker Desktop due to host bind mounts or pid namespace restrictions, Spring Boot, Prometheus, and Grafana can still run; verify each service independently. Do not disable TLS or OS security to force Node Exporter to read disallowed host metrics.

## 11. Prometheus Scrape Config: Addresses Must Use Compose Service Names

Save `prometheus/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s
  external_labels:
    cluster: compose-lab

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - prometheus:9090

  - job_name: spring-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - spring-app:8080
        labels:
          service: demo-spring

  - job_name: node-exporter
    metrics_path: /metrics
    static_configs:
      - targets:
          - node-exporter:9100

  - job_name: alertmanager
    metrics_path: /metrics
    static_configs:
      - targets:
          - alertmanager:9093
```

### 11.1. Why Aren't Targets `localhost`?

Inside the Prometheus container, `localhost` is the **Prometheus container**. The address `spring-app:8080` is resolved by Docker DNS to the application on the Compose network, just like `node-exporter:9100` and `alertmanager:9093`.

### 11.2. Why Is Spring's Scrape Metrics Path Different?

The Spring Boot Actuator Prometheus endpoint is `/actuator/prometheus`, **not `/metrics`**. If you use Prometheus's default path with Spring Boot, the target may be DOWN with `lastError` reporting HTTP 404.

### 11.3. `global` and Job Labels

`scrape_interval: 15s` produces samples so `rate(...[2m])` can be calculated after a few scrapes. `evaluation_interval: 15s` is the default rule engine cadence; rule files may specify their own `interval`. The `spring-app` job adds `service=demo-spring` as a target/metric label. Never attach `user_id`/`request_id` as target labels.

### 11.4. `external_labels` and Stored Series

`external_labels.cluster=compose-lab` is mainly used when communicating externally with systems such as Alertmanager/remote write/federation; it does not mean every raw series stored in the local TSDB automatically carries the `cluster` label. Therefore, lab dashboard queries do not depend on `cluster` in local `up`.

### 11.5. No Kubernetes SD Needed in the Lab

`static_configs` is sufficient for the four stable Compose targets. When moving to Kubernetes, you need `kubernetes_sd_configs` or Operator ServiceMonitor/PodMonitor along with relabeling, selector/RBAC, and target inventory — this is not something Compose automatically provides.

## 12. Recording Rules and Alerting Rules

Save `prometheus/rules/demo.rules.yml`:

```yaml
groups:
  - name: demo-observability
    interval: 15s
    rules:
      - record: demo:requests:rate2m
        expr: |
          sum(
            rate(demo_requests_total{job="spring-app"}[2m])
          )

      - record: demo:errors:ratio2m
        expr: |
          sum(
            rate(demo_requests_total{
              job="spring-app",
              outcome="error"
            }[2m])
          )
          /
          sum(
            rate(demo_requests_total{job="spring-app"}[2m])
          )

      - alert: DemoHighErrorRatio
        expr: |
          (demo:errors:ratio2m > 0.20)
          and
          (demo:requests:rate2m > 0.05)
        for: 30s
        labels:
          severity: warning
          service: demo-spring
        annotations:
          summary: "Demo Spring Boot has high error ratio"
          description: "Error ratio >20%, traffic >0.05 req/s for 30s"

      - alert: SpringAppDown
        expr: |
          up{job="spring-app"} == 0
        for: 45s
        labels:
          severity: critical
          service: demo-spring
        annotations:
          summary: "Prometheus cannot scrape Spring Boot"
          description: "Check spring-app container, Actuator, and Compose network"

      - alert: SpringTargetMissing
        expr: |
          absent(up{job="spring-app"})
        for: 1m
        labels:
          severity: warning
          service: demo-spring
        annotations:
          summary: "Target spring-app is missing from Prometheus"
          description: "Check scrape config, discovery, and relabeling"
```

### 12.1. Why Put `rate` Before `sum`?

A Counter increases monotonically per series and can reset when a process restarts. Use `sum(rate(counter[2m]))` so Prometheus detects resets **per individual series**, rather than summing raw counters first and taking the rate of the sum.

### 12.2. Traffic-Weighted Error Ratio

For example, 30 requests in 2 minutes with 12 errors: `12/30=0.4` (40%). The right query is:

\[
\text{error ratio}=\frac{\sum \operatorname{rate}(\mathrm{error\ counters})}
{\sum \operatorname{rate}(\mathrm{all\ counters})}.
\]

Do not take `avg(error_ratio_per_instance)` if instances receive different traffic volumes. The lab has only one app instance, but writing the standard query makes scaling easier.

### 12.3. Why Add the Traffic Condition `>0.05`?

When counters are not incrementing, the ratio can be NaN/undefined, or a couple of errors on low traffic can make the ratio fluctuate wildly. The traffic gate is a **lab decision** to reduce noise. In production, choose thresholds based on your SLO and have a separate detector for zero traffic if that indicates an outage.

### 12.4. `for` and Alert States

`DemoHighErrorRatio` requires the condition to remain continuously true for at least 30s, and `SpringAppDown` for 45s. Before firing, the alert can be Pending; only after sufficient duration and rule evaluations does it transition to firing.

### 12.5. `up=0` vs `absent(up)`

- `up{job="spring-app"} == 0`: the target is still active, but scraping failed.
- `absent(up{job="spring-app"})`: no matching series exists at evaluation time, possibly because the job/target disappeared or the PromQL labels are wrong.

If **Prometheus itself dies**, neither expression **can be evaluated by that Prometheus**. The lab does not demonstrate independent meta-monitoring.

### 12.6. Recording Rule Outputs

Once sufficient samples exist:

```promql
demo:requests:rate2m
```

and:

```promql
demo:errors:ratio2m
```

represent RPS and the app-wide error ratio under new metric names. Because the recording expressions use `sum` without `by(service)`, the output does not carry `service`; the alerts add `service=demo-spring` in the rule's `labels`.

### 12.7. Rule Series Count and Alert Cardinality

The two recording rules create at most one series per rule in this setup and do not increase cardinality by `path`/`user`. If scaling to multiple services, use `sum by(service)` with matching labels; one alert `for` each service can produce multiple alert instances, affecting Alertmanager grouping.

## 13. Alertmanager: Routing to the Lab Webhook

Save `alertmanager/alertmanager.yml`:

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: demo-webhook
  group_by:
    - alertname
    - service
  group_wait: 5s
  group_interval: 30s
  repeat_interval: 2m

receivers:
  - name: demo-webhook
    webhook_configs:
      - url: http://spring-app:8080/alerts
        send_resolved: true
```

### 13.1. Alert Stages

1. Prometheus rule `DemoHighErrorRatio` transitions to firing.
2. Prometheus sends the alert to `alertmanager:9093`.
3. Alertmanager groups by `alertname` and `service`.
4. After `group_wait: 5s`, Alertmanager attempts a JSON POST payload to `http://spring-app:8080/alerts`.
5. The Spring Boot receiver returns 204, logs `LAB_ALERT_WEBHOOK`, and increments `demo_alert_webhooks_total`.
6. Prometheus scrapes the app's metric, so you can query the counter to see how many lab webhooks were received.

### 13.2. `group_interval` and `repeat_interval`

`group_interval: 30s` is the wait period before notifying about new/changed alerts in a group per Alertmanager semantics; `repeat_interval: 2m` is the interval to resend unresolved notifications, subject to group interval/retention. The lab picks short intervals for observation; **do not copy them to production** as they can cause notification spam.

### 13.3. Unauthenticated Receiver for Internal Lab Use Only

The `/alerts` endpoint in the app has no authentication, so **never expose it to the Internet**. The `spring-app` address exists only on the Compose network; host port 8080 is bound to loopback. Production requires webhook authentication and an independent receiver, TLS, secret management, and alert payload size/data limits.

### 13.4. When Spring Boot Dies

Prometheus can still send `SpringAppDown` to Alertmanager and the alert still appears in the Alertmanager UI, but the receiver URL `spring-app:8080` is no longer responding. Alertmanager may retry and log notification errors. This is the **expected outcome of the lab layout**, not "Alertmanager failed to detect the outage"; to actually receive down alerts for the application, replace the receiver with a system outside the app's failure domain.

### 13.5. Firing Does Not Mean Delivered

To verify a notification reached its destination requires at least two pieces of evidence: Alertmanager sees the alert/attempt and **the Spring Boot receiver actually logs the webhook/increments the counter**. When the app is down, only the first piece of evidence exists; report this limitation honestly.

## 14. Auto-Provisioned Grafana Datasource

Save `grafana/provisioning/datasources/prometheus.yml`:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      httpMethod: POST
```

### 14.1. Why Doesn't the Datasource Use `localhost:9090`?

Grafana runs in a different container. `http://prometheus:9090` is the service DNS name on the Compose network, whereas `localhost:9090` points to the Grafana container and typically causes connection refused.

### 14.2. Stable `uid`

Datasource UID `prometheus-lab` is referenced in every panel JSON. If you change the UID without updating the dashboard, panels may show No Data or datasource not found.

### 14.3. `editable: false`

Learners cannot edit the provisioned datasource in the UI, preventing divergence between files and the database. In production, datasource auth/TLS should use secret references rather than committing passwords directly.

## 15. Grafana Dashboard Provisioning from a JSON Directory

Save `grafana/provisioning/dashboards/dashboards.yml`:

```yaml
apiVersion: 1

providers:
  - name: compose-lab-dashboards
    orgId: 1
    type: file
    folder: Compose Lab
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

### 15.1. File as Source of Truth

Compose bind-mounts `./grafana/dashboards` to `/var/lib/grafana/dashboards:ro`. Grafana reads JSON files from this directory. UI edits are not saved when `allowUiUpdates: false`; to make changes, edit the JSON and sync via Git/file provisioning.

### 15.2. 30-Second Polling

Grafana provisioning uses polling when `updateIntervalSeconds` is greater than 10s. Choosing `30` avoids relying solely on filesystem watch events, which may not propagate into containers across some bind mounts. You do not need to restart Grafana for every JSON edit if provisioning is active and can read the file.

### 15.3. File Deletion Warning

`disableDeletion: false` means deleting a JSON file from the source can cause Grafana to delete the provisioned dashboard. This supports Git-managed workflows, though PRs deleting files need review and a rollback plan. With `disableDeletion: true`, deleting the file can leave the old dashboard behind in the DB.

### 15.4. Flat Folder Structure

The provider specifies `folder: Compose Lab`, so **do not** set `foldersFromFilesStructure: true` alongside this configuration. If you want folders mapped from directories, omit `folder` and design a separate folder hierarchy.

## 16. Grafana Dashboard JSON: Six Panels Sharing One Datasource UID

Save `grafana/dashboards/demo-overview.json`. This is the **Classic dashboard JSON model** for a provisioning file, not the API import payload envelope:

```json
{
  "id": null,
  "uid": "demo-compose-overview",
  "title": "Prometheus Compose Lab",
  "tags": ["compose", "spring-boot", "prometheus"],
  "timezone": "browser",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "15s",
  "time": {
    "from": "now-15m",
    "to": "now"
  },
  "panels": [
    {
      "id": 1,
      "title": "HTTP requests/s by outcome",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
      "targets": [
        {
          "refId": "A",
          "expr": "sum by(outcome) (rate(demo_requests_total{job=\"spring-app\"}[2m]))",
          "legendFormat": "{{outcome}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "reqps"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 2,
      "title": "HTTP error ratio (%)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0},
      "targets": [
        {
          "refId": "A",
          "expr": "100 * demo:errors:ratio2m",
          "legendFormat": "Errors %"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "percent"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 3,
      "title": "Work duration p95 (seconds)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8},
      "targets": [
        {
          "refId": "A",
          "expr": "histogram_quantile(0.95, sum by(le) (rate(demo_work_duration_seconds_bucket{job=\"spring-app\"}[5m])))",
          "legendFormat": "p95"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "s"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 4,
      "title": "Scrape health (up)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8},
      "targets": [
        {
          "refId": "A",
          "expr": "up{job=~\"spring-app|node-exporter|prometheus|alertmanager\"}",
          "legendFormat": "{{job}} / {{instance}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "none"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 5,
      "title": "Linux CPU busy (%)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 16},
      "targets": [
        {
          "refId": "A",
          "expr": "100 * (1 - avg by(instance) (rate(node_cpu_seconds_total{job=\"node-exporter\",mode=\"idle\"}[5m])))",
          "legendFormat": "{{instance}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "percent"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 6,
      "title": "Linux memory available",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 16},
      "targets": [
        {
          "refId": "A",
          "expr": "node_memory_MemAvailable_bytes{job=\"node-exporter\"}",
          "legendFormat": "{{instance}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "bytes"},
        "overrides": []
      },
      "options": {}
    }
  ]
}
```

### 16.1. Meaning of Dashboard Queries

| Panel | Data | Interpretation caveat |
| --- | --- | --- |
| Requests/s | Counter rates by outcome | Do not use a raw Counter to represent throughput |
| Error ratio | Recording rule multiplied by 100 | `0.20` is 20%, `20` after multiplying by 100 |
| p95 | Classic histogram buckets, keeping `le` | Is an estimate, may be empty if no requests yet |
| Scrape health | Generated `up` from four jobs | `up=1` does not prove the business API has no 500s |
| CPU busy | `rate` of idle per CPU then `avg` | Reflects Linux host/VM per exporter mode, not app container CPU |
| Memory available | Node Exporter Gauge in bytes | Does not automatically equal native Windows/macOS host free RAM |

### 16.2. Dashboard No Data During the First Minutes

Counter `rate[2m]` requires at least two samples; `histogram_quantile` requires observed bucket samples. Right after containers start, these panels may show No Data even when Prometheus/Grafana are healthy. Generate traffic, wait a few scrape cycles, then re-query. `up` usually has data sooner.

### 16.3. Stable UID and Provider File

`uid=demo-compose-overview` determines the dashboard's identity. Do not change the UID on each export or import the same dashboard as multiple different dashboards. Setting `id: null` in JSON is appropriate when moving across Grafana instances because numeric DB IDs are not globally meaningful.

### 16.4. Validate JSON and Datasource Before Opening the UI

```bash
# Only requires jq on the learner's machine:
jq -e . grafana/dashboards/demo-overview.json >/dev/null
```

This command validates JSON parsing; it does **not** prove queries are valid, the datasource exists, or the Grafana version accepts the full dashboard model. The remainder must be verified via the staging Grafana UI/API.

## 17. Adding Unit Tests for Recording and Alerting Rules

Save `prometheus/tests/demo.test.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/demo.rules.yml

evaluation_interval: 15s
fuzzy_compare: true

tests:
  - name: demo-high-error-ratio
    interval: 15s
    input_series:
      - series: 'demo_requests_total{job="spring-app",outcome="ok"}'
        values: '0+9x20'
      - series: 'demo_requests_total{job="spring-app",outcome="error"}'
        values: '0+6x20'
      - series: 'up{job="spring-app",instance="spring-app:8080"}'
        values: '1x20'

    promql_expr_test:
      - expr: 'demo:requests:rate2m'
        eval_time: 3m
        exp_samples:
          - labels: 'demo:requests:rate2m'
            value: 1

      - expr: 'demo:errors:ratio2m'
        eval_time: 3m
        exp_samples:
          - labels: 'demo:errors:ratio2m'
            value: 0.4

    alert_rule_test:
      - eval_time: 30s
        alertname: DemoHighErrorRatio
        exp_alerts: []

      - eval_time: 1m
        alertname: DemoHighErrorRatio
        exp_alerts:
          - exp_labels:
              severity: warning
              service: demo-spring
            exp_annotations:
              summary: "Demo Spring Boot has high error ratio"
              description: "Error ratio >20%, traffic >0.05 req/s for 30s"

      - eval_time: 2m
        alertname: SpringAppDown
        exp_alerts: []
```

### 17.1. Hand Calculation for the Input

Every 15 seconds:

- Counter `ok` increments by 9 → `9/15 = 0.6 req/s`.
- Counter `error` increments by 6 → `6/15 = 0.4 req/s`.
- Total `1 req/s`.
- Error ratio `0.4/1 = 0.4 = 40%`, exceeding 20%.
- `up=1`, so `SpringAppDown` is not firing.

At t=3m, the dataset has 13 samples starting from t0 so `rate[2m]` reflects the linear increase; expected is 1 req/s and 0.4.

### 17.2. `for:30s` Timeline

At t=0 there are not two counter samples yet to compute `rate`, so there is no condition result. From t=15s onward, the error ratio is ~40% and RPS is ~1, so the condition holds. At t=30s the condition has only persisted for 15s → not yet firing. At t=45s 30s has elapsed → firing; at t=1m it is still firing.

### 17.3. Things to Ensure When Running `promtool`

- `rule_files` uses the path **inside the Prometheus container**; Compose must mount both `./prometheus/rules` and `./prometheus/tests`.
- `fuzzy_compare` only accommodates tiny floating-point rounding differences; it will not make an expected 0.4 pass if the engine returns 0.25.
- The test file only simulates Counters and has no dependency on HTTP/Actuator or Alertmanager.
- If using a host-installed `promtool` without `/etc/prometheus/rules`, adjust `rule_files` to match your local layout in a **copy of the lab test file**; do not confuse host and container paths.
- Changing `job` or thresholds in rules must be accompanied by updates to expected labels and canary tests.

## 18. Validating Configuration Files Before Running Compose

From the `prometheus-compose-lab` directory:

### 18.1. Validate Compose Structure

```bash
docker compose config --quiet
```

If `GRAFANA_ADMIN_PASSWORD` is missing, Compose must error immediately because the Compose file requires a non-empty variable. If you edited `.env` and Compose still reports it missing, check the current working directory, filename, and interpolation syntax.

### 18.2. Build Spring Boot First

```bash
docker compose build spring-app
```

Maven downloads dependencies, compiles Java, and builds the JAR in the builder stage. If the build fails, check Java/package names, Maven parent version, network/proxy, and resources; **do not** move on to troubleshooting Prometheus while the app container cannot even build.

### 18.3. Validate Prometheus Config and Rules Inside the Image

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

### 18.4. Run Rule Unit Tests

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  test rules /etc/prometheus/tests/demo.test.yml
```

This command evaluates synthetic data without needing a running Prometheus server. If tests report a mismatch, inspect the PromQL/expected values/labels and test timing; do not edit expected to actual just to turn it green.

### 18.5. Validate Alertmanager Config

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
```

`amtool` checks the Alertmanager config; `promtool` does not replace this tool. Validating the route config does **not** prove the webhook receiver is reachable.

### 18.6. JSON Parsing

```bash
jq -e . grafana/dashboards/demo-overview.json >/dev/null
```

If `jq` is not installed on the machine, use another JSON validator or the staging Grafana API, but do not skip JSON validation altogether.

### 18.7. Pre-Flight Checklist Before Proceeding

| Check | Criterion |
| --- | --- |
| Compose | Renders config without errors and defines all 5 services |
| Java build | Spring Boot image builds successfully |
| Prometheus config | `promtool check config` PASSes with the actual mounted rule file |
| Rules | `promtool check rules` PASSes |
| Synthetic tests | `promtool test rules` PASSes |
| Alertmanager | `amtool check-config` PASSes |
| Dashboard | Valid JSON syntax, consistent datasource UID |

This is an **acceptance table for the learner to execute**, not statuses already verified by the worker on Docker.

## 19. Starting All Five Services

Once configuration files exist and basic validation passes:

```bash
docker compose up -d --build
docker compose ps
```

Inspect logs:

```bash
docker compose logs --tail=100 spring-app
docker compose logs --tail=100 prometheus
docker compose logs --tail=100 node-exporter
docker compose logs --tail=100 alertmanager
docker compose logs --tail=100 grafana
```

### 19.1. Do Not Expect All Targets UP in the First Second

Compose may start Prometheus before Spring Boot opens port 8080. A few initial scrape failures do not necessarily indicate a deployment error. Check status after at least a few scrape cycles and verify Spring Boot readiness.

### 19.2. Four Host Interfaces and Endpoints

The following URLs are for the learner's lab machine only:

- Spring Boot: `http://127.0.0.1:8080/actuator/health`.
- Prometheus: `http://127.0.0.1:9090/targets`.
- Alertmanager: `http://127.0.0.1:9093`.
- Grafana: `http://127.0.0.1:3000`.

In this lesson these are example local endpoints; do not copy them into production URLs.

### 19.3. HTTP Health Check Commands

```bash
curl -fsS http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9093/-/ready
curl -fsS http://127.0.0.1:3000/api/health
```

These health checks reflect different readiness/liveness layers. Prometheus `/-/ready=200` does not by itself prove all scrape targets or alert receivers are healthy.

### 19.4. Logging Into Grafana

Open `http://127.0.0.1:3000`, use account `admin` and the password from `.env`. Go to Connections/Data sources to verify `Prometheus Lab`, then Dashboards/`Compose Lab` to find `Prometheus Compose Lab`. If panels have no data yet, generate workload before concluding the datasource is broken.

## 20. Checking the Application Before Troubleshooting Prometheus

From the host terminal:

```bash
curl -fsS 'http://127.0.0.1:8080/actuator/health'
curl -fsS 'http://127.0.0.1:8080/actuator/prometheus' \
  | grep -E 'demo_requests_total|demo_work_duration_seconds'
```

### 20.1. Expected Output

After the application starts and the controller is instantiated:

- `demo_requests_total` has series with `outcome="ok"` and `outcome="error"`.
- `demo_work_duration_seconds_count`/`sum` may appear.
- `demo_work_duration_seconds_bucket{le=...}` may show SLO buckets once exported by the registry and recorded by the timer.
- `demo_alert_webhooks_total` may be 0 before any webhooks arrive.
- JVM/process/HTTP metrics may appear via Actuator/Micrometer.

If metric names do not match, **inspect the actual exposition** instead of guessing. Micrometer registry/naming conventions can vary across versions and meter types.

### 20.2. Separating Actuator Errors from Prometheus Errors

If `curl /actuator/prometheus` from the host returns 404 or 500, fix Spring Boot dependencies/Actuator exposure first. A Prometheus scrape job cannot invent metrics the app fails to expose. If host curl succeeds but the Prometheus target is DOWN, check DNS/port from the **Compose network namespace** and `lastError`.

### 20.3. Do Not Expose Sensitive Endpoints

`/actuator/env`, `/actuator/heapdump`, and `/actuator/shutdown` are not enabled in this config. Even having `/actuator/prometheus` on localhost still requires network restrictions when moving to production.

## 21. Using the Prometheus API to Read the Four Targets' Status

Visit `http://127.0.0.1:9090/targets` or run:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

If `jq` is available:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  | jq -r '.data.activeTargets[]
      | [.scrapePool, .health, .scrapeUrl, .lastError]
      | @tsv'
```

### 21.1. Expected Target Table

| Scrape pool | Scrape URL inside container | Health |
| --- | --- | --- |
| `prometheus` | `http://prometheus:9090/metrics` | UP |
| `spring-app` | `http://spring-app:8080/actuator/prometheus` | UP |
| `node-exporter` | `http://node-exporter:9100/metrics` | UP |
| `alertmanager` | `http://alertmanager:9093/metrics` | UP |

In this lab each job has one static target. **Four UP targets is an acceptance condition after the stack stabilizes**, not a guarantee they will be UP on the very first scrape.

### 21.2. Counting Targets via PromQL

```promql
count(up)
```

Expected = `4` when all four time series are active, **even if some are DOWN**. Because `count` does not inspect whether values are 0 or 1, it is insufficient to prove health.

```promql
sum(up)
```

Expected = `4` if all four are UP. With three UP and one DOWN, `sum(up)=3` while `count(up)=4`.

### 21.3. Querying via the HTTP API

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

You can inspect a single job:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="spring-app"}'
```

The returned value is an **instant vector** with labels and timestamp; do not confuse an HTTP API 200 with `up=1` (the API server can return 200 with a result showing a target at `up=0`).

### 21.4. Scrape Health and Sample Counts

```promql
scrape_duration_seconds{job="spring-app"}
```

```promql
scrape_samples_scraped{job="spring-app"}
```

```promql
scrape_samples_post_metric_relabeling{job="spring-app"}
```

A target that is UP but has lower-than-expected `scrape_samples_scraped` may indicate the exporter is not exposing a meter family, a config change, or no traffic yet. Inspect the app exposition to compare.

## 22. Generating Successful Traffic: Counters, Timers, and Graphs

From the host terminal:

```bash
for i in $(seq 1 40); do
  curl -fsS \
    'http://127.0.0.1:8080/api/work?sleepMs=80' \
    >/dev/null
done
```

Each request defaults to `fail=false`, returns HTTP 200, increments `demo_requests_total{outcome="ok"}` by 1, and records duration in the `demo.work.duration` Timer.

### 22.1. Querying the Raw Counter

```promql
demo_requests_total{job="spring-app",outcome="ok"}
```

The raw value is the **cumulative number of requests since process start**, not RPS. If run 40 times with no prior requests, the counter should rise by roughly 40. If tested earlier, it will be higher.

### 22.2. Querying Throughput

```promql
sum by(outcome) (
  rate(demo_requests_total{job="spring-app"}[2m])
)
```

From a burst of 40 calls, `rate` returns the average rate over the range, **not always 40/second**. As the window slides past with no new requests, the rate drops back toward 0.

### 22.3. Querying Recorded RPS

```promql
demo:requests:rate2m
```

This is the result of `sum(rate(...))`, without the `outcome` label (because it was aggregated away). If the app just started, the recording rule needs sufficient samples/iterations before producing results.

### 22.4. Querying the Latency Histogram

```promql
sum by(le) (
  rate(demo_work_duration_seconds_bucket{job="spring-app"}[5m])
)
```

```promql
histogram_quantile(
  0.95,
  sum by(le) (
    rate(demo_work_duration_seconds_bucket{job="spring-app"}[5m])
  )
)
```

The Timer is configured with SLO buckets 0.05s, 0.2s, and 1s. With `sleepMs=80`, part of the durations typically falls into the `le=0.2` bucket (plus overhead). **p95 is an interpolated estimate within the bucket**; you cannot assert "p95 is exactly 80ms" from three boundaries.

### 22.5. If the Histogram Panel Shows No Data

Check in order:

1. Does raw `/actuator/prometheus` include `demo_work_duration_seconds_bucket`?
2. Does a Prometheus query for raw bucket series return recent samples?
3. Are there at least two samples within `[5m]`?
4. Has the Timer recorded any events yet?
5. Does `sum by(le)` preserve the `le` label?
6. Is the duration unit **seconds**, not milliseconds?

## 23. Checking Node Exporter: Do CPU, RAM, and Disk Actually Reach Prometheus?

Query:

```promql
up{job="node-exporter"}
```

If `1`, Prometheus has scraped the Node Exporter endpoint. Next:

```promql
node_cpu_seconds_total{job="node-exporter",mode="idle"}
```

```promql
node_memory_MemAvailable_bytes{job="node-exporter"}
```

```promql
node_filesystem_avail_bytes{job="node-exporter"}
```

### 23.1. Computing CPU Busy per Instance

```promql
100 * (
  1 -
  avg by(instance) (
    rate(node_cpu_seconds_total{
      job="node-exporter",mode="idle"
    }[5m])
  )
)
```

This approximates the percentage of non-idle CPU across logical CPUs, not the CPU quota allocated specifically to the Spring Boot container. For container-level CPU, add appropriate cAdvisor/cgroup metrics in a more advanced project.

### 23.2. Available RAM

`node_memory_MemAvailable_bytes` is in bytes; select the bytes unit in Grafana to display GiB/MiB. Do not apply an absolute threshold across all Linux hosts without knowing total RAM and workload.

### 23.3. Host Disk and Container Filesystem

Node Exporter can emit `node_filesystem_*` for multiple mountpoints/container filesystems. When using `/:/host:ro,rslave`, verify actual `mountpoint`/`fstype` values and filter appropriately in production. On Docker Desktop, metrics may describe the Docker Linux VM — do not call that the Windows/macOS physical disk.

### 23.4. Node Exporter `up=1` Does Not Prove the Right Host

`up=1` only proves the HTTP scrape succeeded. To verify the right host, inspect `node_uname_info`, filesystem mountpoints, procfs settings, host identity, and Docker environment. This is an important lesson when metrics **have data but belong to the wrong target**.

## 24. Grafana: Verifying the Datasource and Six Panels

Open `http://127.0.0.1:3000` and log in using the password in `.env`.

### 24.1. Data Source

Under **Connections → Data sources**, verify `Prometheus Lab` has UID `prometheus-lab` and internal URL `http://prometheus:9090`. Use the Test connection / Save & test button depending on UI version.

### 24.2. Dashboard

Open **Dashboards → Compose Lab → Prometheus Compose Lab**. Panels:

1. HTTP requests/s by outcome.
2. HTTP error ratio (%).
3. Work duration p95 (seconds).
4. Scrape health (`up`).
5. Linux CPU busy (%).
6. Linux memory available.

If RPS/error/latency are empty because the app has not received requests yet, generate traffic and wait for at least two scrapes. If **all panels** are empty while Prometheus UI has data, check the Grafana datasource UID and access mode. If only one panel is empty, check that specific metric family/query.

### 24.3. After Editing the JSON File

The Grafana provider uses `updateIntervalSeconds: 30`. After modifying the JSON in the bind-mounted folder on the host, Grafana reloads via polling. Do not rely on UI edits as the source of truth because `allowUiUpdates: false`. If a new panel fails to appear, check the file mount inside the container, provider logs, JSON parsing, and UID.

### 24.4. Do Not Equate No Data with Zero

- `up=0`: target is being scraped, but the scrape failed.
- Empty `up`: target is gone or query labels are wrong.
- Error ratio `0/0`: NaN, not 0%.
- No histogram bucket samples: `histogram_quantile` may be empty or NaN.
- A dashboard over the last 15m still displays historical samples even when the app is currently down.

## 25. Simulating HTTP Errors: Triggering the `DemoHighErrorRatio` Alert

From the host terminal:

```bash
for i in $(seq 1 60); do
  curl -sS -o /dev/null \
    'http://127.0.0.1:8080/api/work?fail=true'
  sleep 0.1
done
```

Each request intentionally returns 500, but `curl` does **not** set `-f`, so the loop continues. With 60 errors over a few seconds, once scraped by Prometheus, the error ratio can exceed `20%` and the average rate can exceed `0.05 requests/s` while the counters are in the range.

### 25.1. Checking Raw Metrics

```promql
demo_requests_total{job="spring-app",outcome="error"}
```

Expect the error counter to increase. Exact numbers depend on run count and process restarts. Do not call this "60 errors/s"; that is the total count of the burst.

### 25.2. Checking the Error Ratio

```promql
demo:errors:ratio2m
```

When most requests in the window are `fail=true`, the ratio can approach 1. If other successful traffic exists, the ratio is lower. There is no single fixed value because of runtime workload, scrape timing, and the sliding window.

### 25.3. Pending → Firing State

```promql
ALERTS{alertname="DemoHighErrorRatio"}
```

Or via API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Expect the rule to transition to Pending, and after `for:30s` continuously true, to Firing. If there are no alerts, inspect rule evaluation, recording rule data, thresholds, and timestamps before blindly sending more requests.

### 25.4. Did Alertmanager Receive the Alert?

Open `http://127.0.0.1:9093` and look for `DemoHighErrorRatio`. The UI may vary across versions; API v2 provides `/api/v2/alerts`:

```bash
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts'
```

Seeing the alert in Alertmanager proves Prometheus sent it to Alertmanager; **it does not yet prove the webhook receiver received it**.

### 25.5. Verifying Webhook Delivery

```bash
docker compose logs --tail=200 spring-app \
  | grep 'LAB_ALERT_WEBHOOK'
```

And in PromQL:

```promql
demo_alert_webhooks_total{job="spring-app"}
```

Once Alertmanager sends and the app processes it, this counter increases. If not seen yet, check routes, `group_wait`, receiver readiness, Alertmanager logs, and scrape interval; do not claim delivery simply because the alert is Firing.

### 25.6. Missing Notifications When the App Dies Is a Receiver Design Flaw

Before stopping the app, verify that webhooks are delivered **while the app is alive**. Afterward, this same endpoint will no longer receive them; that is why production alerting must never depend entirely on the monitored service itself.

## 26. Simulating Spring Boot Unreachable and Recovery

Run only on the right lab project:

```bash
docker compose stop spring-app
```

### 26.1. Expected State in Prometheus

After the next scrape:

```promql
up{job="spring-app"}
```

Expected = `0` while the target remains in `static_configs` but the container/app is unreachable. This is an **active target DOWN**, not a target dropped by relabeling.

### 26.2. `SpringAppDown` Alert

After `for:45s` with a 15s evaluation interval, the alert can start Firing:

```promql
ALERTS{alertname="SpringAppDown",alertstate="firing"}
```

Prometheus is still running so the rule engine can detect the failure. Alertmanager is still running and can display the alert.

### 26.3. Why Doesn't the Webhook Arrive?

The Alertmanager receiver URL is `http://spring-app:8080/alerts`. Because the application is stopped, POST requests get `connection refused` or time out. **Do not** interpret the absence of `LAB_ALERT_WEBHOOK` when the app is down as Prometheus failing to detect the outage. Inspect Alertmanager UI/logs, and treat this as proof that an independent receiver is required in production.

### 26.4. Controlled Recovery

```bash
docker compose start spring-app
docker compose ps
curl -fsS 'http://127.0.0.1:8080/actuator/health'
```

After subsequent scrapes/evaluations, `up` returns to `1` and `SpringAppDown` can resolve. Data gaps during the downtime **will not be automatically backfilled**, and Java counters reset on process restart (PromQL `rate` handles counter resets).

### 26.5. Do Not Use `down -v` to "Restart the App"

`docker compose down -v` deletes the Prometheus TSDB and Grafana state volumes — unrelated to stopping the app. `docker compose start spring-app` alone suffices for recovery if the image/config is intact.

## 27. Distinguishing Relabel Drops from Scrape DOWN in Compose

In the default lab, the `spring-app` job uses `static_configs` with no target relabeling. Learners can **create a staging config copy** to test:

```yaml
  - job_name: spring-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - spring-app:8080
    relabel_configs:
      - source_labels: [__address__]
        action: keep
        regex: "never-matches"
```

This is a **replacement snippet for the `spring-app` job itself**, not an additional job with a duplicate name. When enabled:

- SD yields candidate `spring-app:8080`.
- Relabel `keep` does not match, so the target is dropped **before scraping**.
- The target is not active and **there is no new `up=0` for the dropped target**.
- `SpringAppDown` will not fire if it relies solely on `up == 0`.
- `SpringTargetMissing` can fire once no `up` series remains (after staleness).

### 27.1. Comparing This Test with App Down in Section 26

| Symptom | App stop | Target relabel drop |
| --- | --- | --- |
| Target active? | Yes | No |
| HTTP scrape attempted? | Yes, failed | No |
| New `up`? | 0 | No |
| `SpringAppDown` | Can fire | Not from `up==0` |
| `SpringTargetMissing` | No | Can fire |
| Fix | Restore app/network/path | Fix relabel config |

### 27.2. Validation and Rollback

Before changing config, run `promtool check config` on the rendered version. Reload via an authorized mechanism without enabling a public lifecycle API. After recording observations, **restore the job as in Section 11** and verify `up=1` and active target status.

### 27.3. Why Not Use Regex `.*` to Fix Everything?

Opening all targets can increase ingestion/cardinality and exceed security scope. Fix selectors using proper discovery/metadata contracts instead of uncontrolled wildcards.

## 28. Restarting Prometheus to Understand TSDB and Samples

Try in the lab:

```bash
docker compose restart prometheus
```

After restart:

- Named volume `prometheus-data` remains mounted, so historical TSDB samples persist within retention if durably written and without storage errors.
- Process self-metrics like `process_start_time_seconds` update for the new start time.
- Alerting rule `for` state has specific restore semantics and may take evaluation time; do not assume every Pending/Firing state persists instantaneously.
- Target scrapes may experience a brief gap during server restart.
- The Grafana datasource may briefly fail queries and then recover.

### 28.1. Do Not Confuse Retention with Absolute Continuity

A named volume does not guarantee zero sample gaps around a restart. You still need to evaluate RPO/RTO, backup/restore, WAL corruption, and HA in real deployments.

### 28.2. Checking TSDB Head Series

```promql
prometheus_tsdb_head_series
```

and append rate:

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

These are Prometheus self-observability metrics, useful for observing the impact of adding labels or increasing scrape frequency.

### 28.3. Do Not Use Container Restarts to Reset Production Counters

Restarting the Spring app resets its counters back to 0; `rate` handles counter resets per series. Restarting Prometheus does not reset the application's counters.

## 29. Controlling Cardinality: Scaling the Workload Safely

### 29.1. Series Count of the Demo Counter

A `demo.requests` meter with two `outcome=ok/error` values, plus shared labels such as `job,instance,application,service`, produces around **two** Counter series per instance. With a Timer having two outcomes and multiple bucket boundaries, the series count is significantly higher.

### 29.2. Do Not Put Request IDs in Labels

Wrong:

```java
Counter.builder("demo.requests")
       .tag("request_id", requestId)
       .register(registry)
       .increment();
```

Every new request ID can create a new series, increasing TSDB head series, WAL/remote write volume, RAM, and query CPU. Instead, put request IDs in structured logs/traces; metric labels should remain low-cardinality and stable.

### 29.3. Increasing Scrape Frequency Increases Samples/s

With 1,000 series and a 15s interval:

\[
1000/15 \approx 66.7\ \text{samples/s}.
\]

Changing the interval from 15s to 5s can increase this from ~67 to ~200 samples/s, nearly 3x if series remain unchanged. This is an estimate excluding recording rules or churn; do not lower scrape intervals for all jobs just to get "smoother graphs."

### 29.4. Checking Actual Scraped Samples

```promql
scrape_samples_scraped{job="spring-app"}
```

If it rises disproportionately after a change, investigate metric families, histogram bucket counts, labels, and instance count.

## 30. Security Limitations of a Lab-Only Setup

### 30.1. Unauthenticated Local Endpoints

Prometheus, the Spring Boot API, Alertmanager, and Grafana lab run HTTP on loopback. Grafana has a local admin password; Prometheus/Alertmanager/Spring metrics have no application authentication. Do not publish these ports on `0.0.0.0` or expose the lab machine to the Internet.

### 30.2. Secrets

Do not commit `.env`. In production, use a secret store, TLS, reverse proxy/auth, and least privilege. Compose `environment` values can be visible in `docker inspect`; local lab passwords are not sufficient to protect production.

### 30.3. Node Exporter Host Mounts

Host PID namespace and rootfs bind mounts allow reading sensitive host metadata. Only apply on authorized Linux hosts. Do not mount the Docker socket `/var/run/docker.sock` into the lab containers — it is unnecessary and grants severe privileges.

### 30.4. Alert Payload Webhook

`/alerts` does not authenticate callers and logs part of the payload, so use it only internally in the lab. In production, the receiver must be independent of the app, authenticate webhooks, enforce rate limits, avoid logging PII/secrets, and have delivery monitoring.

### 30.5. Prometheus Lifecycle API

Do not enable `--web.enable-lifecycle` or `--web.enable-admin-api` in this Compose file. When config reloading is needed, prefer controlled service recreate/restart or an authorized SIGHUP mechanism; do not expose management endpoints on a public network.

## 31. Comprehensive Runbook: Top Five Errors When Building the Stack

### 31.1. Compose Fails to Start Due to Wrong Bind Mount Path

**Symptom:** `docker compose up` reports `not a directory`, `file not found`, `permission denied`, or mounts a directory where a file is expected.

**Check:** verify all source files exist under the Compose root, especially `prometheus/prometheus.yml`, `prometheus/rules/demo.rules.yml`, `alertmanager/alertmanager.yml`, and `grafana/provisioning/...`. Relative bind mounts are resolved by Compose relative to the project/compose file context; running from the wrong folder or misplacing files can cause Docker to create an empty directory instead of mounting the expected file.

**Resolution:** verify the project folder and paths in `docker compose config`. Create the proper files from the lesson; do not edit inside containers. Avoid deleting volumes to "fix mount errors."

### 31.2. Spring Boot Build Fails

**Symptom:** `docker compose build spring-app` returns nonzero; Maven logs report `Could not resolve dependencies`, `Compilation failure`, or `package ... does not exist`.

**Check:** Spring Boot parent POM, Java 21, package path `com.example.observability`, Micrometer imports, Docker Maven network/proxy access, and version tags. If building after changing artifactId, `COPY target/...jar` must match.

**Resolution:** fix the source/POM and rebuild. Do not disable TLS validation or Maven signature checks to force downloads.

### 31.3. Actuator `/actuator/prometheus` Returns 404

**Symptom:** `/api/work` works, but the metrics endpoint does not exist.

**Common causes:** missing `micrometer-registry-prometheus` dependency, missing Actuator, `management.endpoints.web.exposure.include` missing `prometheus`, stale runtime classpath, or app image not rebuilt.

**Resolution:** inspect dependencies and `application.yml`, run `curl` from host, read Spring Boot logs, then rebuild/recreate the app. Do not alter the Prometheus scrape path when the app has not exposed the right endpoint.

### 31.4. Prometheus `spring-app` Target Is DOWN While Host Curl Works

**Symptom:** host `curl http://127.0.0.1:8080/actuator/prometheus` succeeds, but Prometheus shows `up{job="spring-app"}=0`.

**Causes:** using `localhost:8080` in Prometheus config instead of `spring-app:8080`; wrong service name/network, port, scheme, metrics path, HTTP auth, or process not yet ready.

**Resolution:** inspect `/api/v1/targets`, `scrapeUrl`, `lastError`, check Docker Compose network DNS, and verify endpoint configuration. Do not blindly increase scrape timeout when the HTTP status is 404.

### 31.5. Alertmanager Does Not Receive Alerts Even Though Prometheus Rule Is Firing

**Check:** does `alerting.alertmanagers.static_configs.targets` list `alertmanager:9093`? Check Prometheus logs/sending metrics, Alertmanager `/api/v2/alerts` API, and container networking. Querying `ALERTS` in Prometheus alone is not proof of delivery.

**Resolution:** troubleshoot the Prometheus→Alertmanager path; do not change the webhook URL before confirming whether Alertmanager received the alert.

## 32. Layered Troubleshooting Matrix

| Symptom | Check first | What NOT to do |
| --- | --- | --- |
| `docker compose config` errors on password var | `.env` and interpolation | Hardcode admin password in Git |
| Spring app port 8080 conflict | `docker compose ps`, host ports in use | Expose `0.0.0.0` unnecessarily |
| Maven build fails to download dependencies | Proxy/DNS/registry/network, pinned versions | Unconditionally switch to `latest` images |
| `node-exporter` stops | Host mounts, PID namespace, Linux/VM support | Grant Docker socket or `privileged` arbitrarily |
| Node Exporter UP but shows VM RAM | Docker Desktop VM semantics | Mistake it for native Windows host |
| Prometheus DOWN for all jobs | Config path, server logs, network | Delete TSDB/WAL |
| Spring app DOWN | `scrapeUrl`/`lastError`/app logs | Tweak Grafana panels to hide errors |
| `up=1`, demo metric missing | Raw Actuator, registry, timer/counter creation | Modify discovery before inspecting raw metrics |
| RPS panel No Data | Fewer than 2 samples, selector labels | Use raw Counter as RPS |
| Error ratio NaN | Zero traffic, zero denominator | Blindly turn all No Data into 0% |
| Histogram p95 No Data | `_bucket` metric, `le` label, events | `sum` dropping `le` before quantile |
| Grafana cannot reach Prometheus | Datasource URL `prometheus:9090`, UID | Switch to localhost inside the container |
| Dashboard not appearing | Provisioning path/JSON/provider/polling | Keep creating new dashboard UIDs |
| Grafana login fails | `.env`/volume holding old credentials | Delete Grafana volume when data must be kept |
| Alerts not firing | Rule loaded, pending `for`, numerator/denominator | Lower `for` immediately to force alerts |
| Alertmanager receives alert but webhook does not | App receiver up? route/group wait/retries | Treat firing as delivered |
| App-down alert not received by webhook | Receiver runs inside Spring Boot process | Disable retries or claim pipeline is healthy |
| Config reload misses new rules | Mount path, reload, `/api/v1/rules` | Edit generated files inside container |
| CPU/memory rises after histogram change | TSDB head series/append rate | Add dynamic labels for debugging |

### 32.1. Useful Status Inspection Commands

```bash
docker compose ps
docker compose logs --tail=100 prometheus spring-app alertmanager
```

Use `logs` to identify the failing component. Do not paste logs containing credentials or internal alert payloads into public spaces.

### 32.2. When Prometheus Reports a Config Parse Error

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

If the parse error is in rule YAML, also check:

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

When modifying mounted files while the server is running, restart/reload safely. In the lab you can run:

```bash
docker compose restart prometheus
```

Restarting introduces a brief scrape gap; in production use an appropriate reload/rolling strategy.

### 32.3. When Alertmanager Reports an Invalid Config

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
```

Do not switch the route from the lab webhook to real PagerDuty/Slack without authorization and secret management. Never send synthetic production alerts to on-call channels without consent.

### 32.4. When Old Data Masks New Data

Prometheus/Grafana display historical samples; after stopping the app, a 15m range panel still plots the curve from before the outage. Check current `up`, `timestamp`/last sample freshness, recent ranges, and query the scrape owner directly.

### 32.5. When App Restart Causes Counters to Drop

`demo_requests_total` is a process Counter; restarts reset the raw value to 0. `rate`/`increase` handle counter resets when enough samples exist. Do not use `delta` on Counters to compute request rates.

## 33. Change Management in the Project: Updating Configs Without Confusion

### 33.1. Distinguishing Actions by What Changed

| What you edited | How to apply in the lab | How to verify |
| --- | --- | --- |
| Spring Boot source | `docker compose up -d --build spring-app` | API/metrics/app startup |
| `prometheus.yml` or `demo.rules.yml` | `docker compose restart prometheus` or authorized SIGHUP | Runtime config/rules and targets |
| `alertmanager.yml` | `docker compose restart alertmanager` or separate reload | Route loaded and webhook delivery |
| Grafana `demo-overview.json` | File provisioning 30s polling | UID/panels/query |
| Grafana datasource provisioning | Restart/reprovision per lifecycle | Datasource UID/URL and query |
| `compose.yaml` image/ports/volumes | `docker compose up -d` recreating as needed | Container/network/volume state |

### 33.2. Do Not Treat Volume Reset as a Fix-All

`docker compose restart` does not delete named volumes, whereas `docker compose down -v` can wipe data. Only delete volumes if you are **intentionally cleaning up the lab** and accept losing TSDB/dashboard state. Never run `-v` on a project containing data you want to keep.

### 33.3. Config as Code in Git

Track `compose.yaml`, Prometheus YAML/rules/tests, Alertmanager YAML, Spring Boot code, and Grafana JSON/provisioning in version control. Keep `.env` out of Git. Any PR changing thresholds must include tests and an explanation of risk (noise/firing time). Any PR changing relabeling/label contracts must update dashboards/alerts that depend on those labels.

### 33.4. Lab Rollback

If you break `demo.rules.yml`, restore the previous Git revision, run `promtool check rules`, and restart/reload Prometheus. If you break dashboard JSON, restore the file, wait for provisioning, and verify UIDs. If rolling back image versions, revert tags while checking data/volume/migration compatibility, especially for the Grafana DB/TSDB.

## 34. What the Lab Proves vs. What It Does Not Prove

| Lab evidence | What can be concluded | What cannot be concluded |
| --- | --- | --- |
| `up{job="spring-app"}=1` | Prometheus scrapes Actuator OK | All business requests succeed |
| `demo_requests_total` increases | App Counter instrumentation works | Accurate counting of errors outside the demo endpoint |
| `rate`/histogram returns values | TSDB/PromQL has data under expected names | Production SLOs are met |
| Grafana dashboard has data | Datasource/provisioning/queries work | Grafana HA/backup/security are production-ready |
| `ALERTS` firing | Prometheus rule evaluated true | On-call engineer received a notification |
| Alertmanager UI shows alert | Prometheus delivered alert to Alertmanager | Webhook receiver succeeded |
| App logs `LAB_ALERT_WEBHOOK` | Lab webhook reached Spring Boot | App-down alerts will reach on-call |
| Node Exporter `up=1` | Exporter endpoint is scraped | Metrics reflect the physical host on all OSes |
| `docker compose up` starts 5 containers | Processes can run locally | Production HA, cluster discovery, long-term retention |
| Named volumes persist across restarts | Local data survives in project volumes | Backup/DR/RPO/RTO requirements are satisfied |

### 34.1. Extensions Required Before Production

- HA Prometheus replicas and remote-write HA deduplication.
- Long-term storage (Thanos/Mimir/Cortex/VictoriaMetrics) and data retention budgets.
- Kubernetes Operator + ServiceMonitor/PodMonitor, RBAC, and EndpointSlice SD.
- Independent Alertmanager receiver and external Watchdog.
- TLS/authentication for metrics/Alertmanager/Grafana and secret management.
- Real SLO/error-budget metrics and business alerts.
- Multi-host deployment, network isolation, backup/restore, and DR drills.

## 35. Self-Verification Acceptance Criteria

### 35.1. Before Starting

- [ ] Project defines exactly five services in `compose.yaml`.
- [ ] All bind-mount source files exist.
- [ ] `.env` contains a dedicated password and is not committed.
- [ ] `docker compose config --quiet` PASSes.
- [ ] Spring Boot Java 21 build PASSes.
- [ ] `promtool check config` and `check rules` PASS.
- [ ] `promtool test rules` PASSes on synthetic inputs.
- [ ] `amtool check-config` PASSes.
- [ ] Grafana JSON parses cleanly and UIDs do not collide.

### 35.2. Scraping and Metrics

- [ ] Spring `/actuator/health` reports ready.
- [ ] Spring `/actuator/prometheus` exposes demo Counter/Timer.
- [ ] Prometheus `/-/ready` returns HTTP 200.
- [ ] Four jobs have active targets and `up=1` after stabilization.
- [ ] `count(up)=4` and `sum(up)=4`.
- [ ] `demo_requests_total{outcome="ok"}` increases on successful API calls.
- [ ] `demo_requests_total{outcome="error"}` increases on intentional 500s.
- [ ] `demo:requests:rate2m` returns values after enough scrapes.
- [ ] `demo:errors:ratio2m` computes the ratio relative to total traffic.
- [ ] `demo_work_duration_seconds_bucket` has samples after requests.
- [ ] `node_cpu_seconds_total` and available memory appear within the expected host/VM scope.

### 35.3. Dashboards and Alerts

- [ ] Grafana has datasource UID `prometheus-lab`.
- [ ] Dashboard UID `demo-compose-overview` appears.
- [ ] All six panels have valid queries and no datasource errors.
- [ ] An error burst moves `DemoHighErrorRatio` to Pending and then Firing when sustained.
- [ ] Alert appears in Alertmanager UI/API.
- [ ] While the app is alive, the webhook is logged/increments the Counter.
- [ ] Stopping the app causes `up=0` and `SpringAppDown` can fire.
- [ ] Clearly documented that app-down webhook is not delivered because the receiver runs inside the app.
- [ ] Restarting the app restores `up=1` and the alert can resolve.
- [ ] Zero notifications are sent to production on-call.

### 35.4. Security and Lifecycle

- [ ] Host ports bind only to loopback.
- [ ] Node Exporter host mounts run only in authorized environments.
- [ ] No Docker socket or host secrets are mounted into the app.
- [ ] Admin/lifecycle APIs are not enabled unnecessarily.
- [ ] Cleanup commands that preserve vs. delete volumes are clearly understood.
- [ ] Locations of logs, source configs, and named volumes are known.
- [ ] Lab is not equated with production HA/security/DR.

## 36. Stopping the Lab, Backups, and Safe Cleanup

### 36.1. Stop Containers While Keeping Data

```bash
docker compose down
```

Compose stops/removes containers and the project network, while named volumes `prometheus-data`, `grafana-data`, and `alertmanager-data` remain by default. Running `docker compose up -d --build` later reuses the data in those volumes.

### 36.2. Delete Volumes Only When Data Loss Is Intended

```bash
# WARNING: DELETES LAB DATA in this Compose project's named volumes.
# Run only after verifying you are in the right prometheus-compose-lab project.
docker compose down -v
```

If you want to keep metric history or Grafana state, **do not pass `-v`**. On shared Docker hosts, verify project names and volumes before running destructive commands.

### 36.3. Inspecting Projects and Volumes

```bash
docker compose ls
docker compose ps -a
docker volume ls
```

These are read-only inventory commands. Never run `docker system prune --volumes` blindly, as it can delete volumes belonging to other projects.

### 36.4. Backups Only Matter If They Can Be Restored

Named volumes provide local persistence, not backups. For a restore drill, take a process-consistent snapshot/copy of the volume (especially TSDB/WAL) and test restoring it into an isolated environment. Never copy a live TSDB arbitrarily and treat it as a valid production backup.

### 36.5. Adjusting Disk Retention

The lab uses `--storage.tsdb.retention.time=2d`. If changing retention, check disk capacity and block deletion policies; shortening retention can permanently delete historical data that cannot be recovered merely by rolling back config. Document the retention period in the project report.

## 37. Reasoning Exercises with Answers

These exercises can be solved after reading and running the lab. Actual values should be checked against runtime because traffic, scrape timestamps, and Linux hosts vary.

### Exercise 1. Why is the Grafana datasource URL `http://prometheus:9090`?

*Answer:* Grafana and Prometheus share the Compose bridge network; Docker DNS resolves the service name `prometheus`. `localhost` inside the Grafana container refers to Grafana itself.

### Exercise 2. What URL opens Prometheus from the host?

*Answer:* `http://127.0.0.1:9090` because Compose binds `127.0.0.1:9090:9090`. Do not use the `prometheus` hostname from the host without matching DNS.

### Exercise 3. How many services are in Compose, and how many Prometheus scrape jobs?

*Answer:* 5 services (Spring Boot, Prometheus, Node Exporter, Grafana, Alertmanager); 4 scrape jobs (Spring, Prometheus self, Node Exporter, Alertmanager). Grafana **queries** Prometheus and is not a Prometheus scrape target in this setup.

### Exercise 4. Which metrics endpoint does Spring Boot use?

*Answer:* `/actuator/prometheus`, requiring Actuator + Micrometer Prometheus registry + web exposure. It is not `/metrics` by default.

### Exercise 5. Under what name does `demo.requests` from the Micrometer Counter appear in Prometheus?

*Answer:* Typically `demo_requests_total` per Prometheus naming conventions; verify the raw exposition of the version in use.

### Exercise 6. Why not use `user_id` as a Counter label?

*Answer:* Each new user creates a new series, causing cardinality growth and higher RAM/TSDB/WAL/remote-write/query costs. Use low-cardinality labels like `outcome`.

### Exercise 7. Do 40 requests sent in 4 seconds guarantee `rate[2m]=10` req/s?

*Answer:* No. `rate[2m]` estimates the rate over the window from scraped samples, involving extrapolation and averaging. Raw burst rate and sliding-window average differ.

### Exercise 8. When does `up{job="spring-app"}=0`?

*Answer:* When the target remains active in the scrape config but Prometheus fails to scrape it; for example, the app stopped or the HTTP path errors.

### Exercise 9. Does a target dropped by `relabel_configs keep` have `up=0`?

*Answer:* No new `up` series exists for a target dropped prior to scraping. Check Service Discovery/dropped targets and `absent`/expected inventory.

### Exercise 10. Why doesn't `up=1` prove the workload has no 500s?

*Answer:* `up` measures scraping `/actuator/prometheus`, not the success rate of `/api/work`. The app can expose healthy metrics while business endpoints return 500.

### Exercise 11. If the success Counter increases by 90 and the error Counter by 30 over a steady window, what is the error ratio?

*Answer:* `30/(90+30)=0.25=25%`; the unit is a ratio, not requests/s.

### Exercise 12. Two instances have 1 RPS / 50% errors and 9 RPS / 0% errors: what is the service-wide error ratio?

*Answer:* `0.5/(1+9)=0.05=5%`. Averaging 50% and 0% into 25% is wrong because it is not traffic-weighted.

### Exercise 13. Why do the lab's recording rules use `sum(rate(counter))`?

*Answer:* `rate` per individual Counter series detects resets; summing afterward yields total traffic. `rate(sum(raw_counter))` can mask resets across instances.

### Exercise 14. What does `demo:errors:ratio2m > 0.20` mean?

*Answer:* Ratio greater than 20%; the value 0.20 is a fraction, not 0.2%.

### Exercise 15. What is the role of the traffic gate `demo:requests:rate2m > 0.05`?

*Answer:* Evaluates the high-error alert only when traffic meets the example threshold, reducing low-traffic noise. A separate detector is required if zero traffic itself indicates an outage.

### Exercise 16. Does an alert with `for:30s` fire immediately when the expression first becomes true?

*Answer:* No. The condition must stay continuously true for at least 30s across evaluations. It enters Pending before Firing.

### Exercise 17. If Prometheus dies completely, can the local alert `absent(up{job="prometheus"})` page by itself?

*Answer:* No. No local rule evaluator remains; external/meta-monitoring and an independent Watchdog receiver are required.

### Exercise 18. Why does Alertmanager receive `SpringAppDown` yet fail to POST to the lab webhook?

*Answer:* The `/alerts` receiver runs inside the stopped Spring Boot app. This is the lab's intentional circular dependency, unsuitable for production.

### Exercise 19. What can `demo_alert_webhooks_total` verify?

*Answer:* That the Spring Boot receiver handled webhook HTTP POSTs and incremented the Counter. When the app is down, no new samples for this Counter can be collected from the app.

### Exercise 20. Does `count(up)=4` prove all four targets are UP?

*Answer:* No. `count` counts present series, including values of 0. With four active targets, three UP and one DOWN, `count(up)=4` while `sum(up)=3`.

### Exercise 21. Does Node Exporter CPU on Docker Desktop equal physical Windows/macOS CPU?

*Answer:* Not necessarily. In most cases it reflects Docker Desktop's Linux VM rather than the native host OS.

### Exercise 22. Why does Node Exporter need `--path.rootfs=/host` when mounting rootfs?

*Answer:* So collectors read host filesystem data from the `/host` bind mount instead of treating the container rootfs as the host. `path.procfs`/`sysfs` must match the mount as well.

### Exercise 23. Which label must be preserved when summing classic histogram buckets for p95?

*Answer:* `le`. `sum by(le)(rate(..._bucket[5m]))` followed by `histogram_quantile(0.95,...)` preserves bucket boundaries.

### Exercise 24. Is a histogram p95 from buckets equal to the exact p95 of raw request latencies?

*Answer:* No. It is an interpolated estimate based on bucket distribution; accuracy depends on bucket layout.

### Exercise 25. If the app just started and lacks two samples, what does `rate[2m]` typically return?

*Answer:* Insufficient samples to compute rate; the query may return empty/no data even if the raw Counter is exposed.

### Exercise 26. Why does Grafana set `allowUiUpdates: false`?

*Answer:* To keep JSON files/Git as the source of truth and prevent unversioned UI edits; updates go through files and provisioning polling.

### Exercise 27. How does a Grafana dashboard UID differ from a datasource UID?

*Answer:* Dashboard `uid=demo-compose-overview` identifies the dashboard; datasource `uid=prometheus-lab` identifies the query source. Panel JSON references the datasource UID.

### Exercise 28. Why does the Grafana provider use `updateIntervalSeconds:30`?

*Answer:* Grafana polls the file source every 30s, avoiding reliance on bind-mount watch events that might not propagate into the container.

### Exercise 29. What is the danger of `docker compose down -v`?

*Answer:* It deletes the project's named volumes, including Prometheus TSDB, Alertmanager local state, and Grafana DB; it is not a normal restart command.

### Exercise 30. Why is `promtool test rules` needed in addition to `check rules`?

*Answer:* `check rules` validates syntax/parsing; unit tests verify expression values/labels and alert firing timelines against hand-calculated synthetic data.

### Exercise 31. Does `amtool check-config` prove webhooks are delivered?

*Answer:* No. It validates Alertmanager config; verifying delivery requires alert firing/routing + webhook receiver logs/counters or an independent notification sink.

### Exercise 32. Does 2d retention guarantee recovering data older than 2 days?

*Answer:* No. Lab retention deletes blocks per policy, and storage failures can also cause data loss. Rolling back config does not restore deleted blocks.

### Exercise 33. Why bound `sleepMs` in the demo API?

*Answer:* Reduces the risk of very long sleeping requests / local DoS and keeps timer samples within a predictable range. The lesson clamps it to 0–2000ms.

### Exercise 34. Should you mount the Docker socket into Node Exporter for host metrics?

*Answer:* No; unnecessary and grants severe control over the Docker daemon. Use minimal bind mounts/namespaces in authorized labs.

### Exercise 35. When upgrading Prometheus or Micrometer, why verify actual metric names?

*Answer:* Names/labels/exposition modes can change across versions/registries. Rules/dashboard selectors using old names may show No Data despite HTTP 200 endpoints.

### Exercise 36. Does this lab demonstrate HA, Grafana backup, or remote-write dedup?

*Answer:* Not yet. Compose builds a single-node five-service topology; multi-node/backup/remote storage/HA tests must be added separately.

## 38. Interview Questions for Operations Engineers

**1.** Walk through the path of a Counter from Spring Boot to Grafana.

*Hint:* Micrometer registry → Actuator exposition → Prometheus scrape → TSDB/recording rule → Grafana datasource/API → panel.

**2.** Distinguish between `up`, HTTP business error rate, and webhook delivery status.

*Hint:* Scrape health, service behavior, and notification path are three separate layers.

**3.** Why do Compose service names work inside Grafana/Prometheus containers but not in the host browser?

*Hint:* Docker bridge DNS vs. host network namespace.

**4.** Why shouldn't a raw Counter be used directly as RPS?

*Hint:* Counters are cumulative; `rate` over a range window with reset handling is required.

**5.** Design recording/alerting rules to detect errors >5% over 10 minutes when traffic >1 RPS.

*Hint:* `sum(rate(errors))/sum(rate(all))`, traffic gate, `for:10m`, owner/severity/runbook labels.

**6.** If the app goes down and Alertmanager routes to a webhook inside that same app, what happens?

*Hint:* Alerts can still be evaluated and received, but the receiver is gone; an independent receiver is required.

**7.** How do you troubleshoot Grafana No Data when a Prometheus query works?

*Hint:* Datasource UID/URL, dashboard labels, time window, provisioning JSON, and folder.

**8.** Which host does Node Exporter running on Docker Desktop reflect?

*Hint:* The Linux VM/namespaces, not native Windows/macOS.

**9.** Compare `docker compose restart prometheus` with `POST /-/reload`.

*Hint:* Restart temporarily stops the process; config reload requires lifecycle enabled/protected or SIGHUP, and some flags still require a restart.

**10.** How do you tell if a target was dropped by relabeling rather than failing a scrape?

*Hint:* Service Discovery/dropped targets, active target list, absent `up` vs. `0`, relabel stage.

**11.** Which Spring Boot meter tags commonly cause cardinality issues?

*Hint:* `request_id`, `user_id`, raw URLs, dynamic exception messages; replace with low-cardinality route/outcome labels.

**12.** What is needed to turn this lab into a production stack with reliable alerting?

*Hint:* HA, secret management, TLS/auth, independent receivers, external Watchdog meta-monitoring, backups, capacity planning, SLO runbooks, and deployment tests.

## 39. Extensions After Completing the Base Project

### 39.1. Add Selective Service Discovery

Replace static targets with `file_sd_configs` or Kubernetes `ServiceMonitor` when moving to a cluster. Practice `relabel_configs`, target labels, namespace selectors, RBAC, and targets dropped before scraping.

### 39.2. Recording Rules for Latency/Availability

Create `service:request_duration_seconds:p95_5m` from classic histograms by `service`/`le`. Write synthetic tests/PromQL checks before using the rule as a business SLO.

### 39.3. Independent Alert Receiver

Add a sixth service such as a staging webhook sink or authorized Alertmanager contact point. Stop Spring Boot; confirm the **independent receiver still receives `SpringAppDown`**. This is essential for moving from lab to operations.

### 39.4. Blackbox Exporter

Add HTTP probes to observe API reachability from another vantage point; compare `probe_success` with `up`. A target scraping UP does not prove business endpoints return 200.

### 39.5. Grafana Variables and Templated Dashboards

Add a `service` variable and reusable query templates. When handling multiple services, attach stable service/job labels and avoid `instance` as a business SLI dimension if Pods churn.

### 39.6. Remote Write / Long-Term Storage

Test remote write to an authorized local backend; check queue lag, HA external labels/dedup, and query consistency before dropping local TSDB. Never send lab secrets or metrics to a production tenant.

### 39.7. Cost Optimization

Measure `prometheus_tsdb_head_series`, samples/s, query duration, and node/exporter metrics; adjust `scrape_interval`/SLO buckets in a controlled manner and measure before/after.

### 39.8. Chaos Drills

Stop Spring app, Node Exporter, Prometheus, or Alertmanager individually. For each run, document: which observers remain alive, where alerts can fire, and which notification delivery paths were lost. Never run chaos drills on production without a change window, rollback plan, and owner.

## 40. Project Summary and References

### 40.1. End-to-End Observability Project Workflow

```mermaid
flowchart LR
    FILES["Compose + configs + Java"] --> VALID["compose config<br/>promtool / amtool / JSON"]
    VALID --> BUILD["Build + up 5 services"]
    BUILD --> SCRAPE["4 Prometheus targets"]
    SCRAPE --> PROMQL["TSDB + PromQL rules"]
    PROMQL --> GRAF["6 Grafana panels"]
    PROMQL --> ALERT["Pending -> Firing"]
    ALERT --> AM["Alertmanager receives"]
    AM --> WEBHOOK["Webhook to app<br/>lab only"]
    WEBHOOK --> REVIEW["Inspect evidence + limits"]
```

### 40.2. Core Principles to Remember

1. **Internal Compose DNS differs from host localhost.** Prometheus scrapes `spring-app:8080`, Grafana queries `prometheus:9090`; the host browser uses `127.0.0.1`.
2. **Spring Boot needs Actuator + Micrometer Prometheus registry** and must expose `/actuator/prometheus`; a 200 API response does not guarantee the metrics endpoint exists.
3. **Counters** are cumulative; use `rate`/`increase` for throughput. **Timer histograms** provide buckets to estimate p95 via `histogram_quantile`.
4. **Low-cardinality labels** such as `outcome=ok/error` aggregate cleanly. Request/user ID labels explode series counts and costs.
5. **Prometheus has four scrape jobs** in the lab, stores TSDB data, and evaluates recording/alerting rules. `up=1` only confirms the endpoint can be scraped.
6. **Grafana provisioning** uses datasource UID `prometheus-lab` and dashboard UID `demo-compose-overview`. UIDs are contracts — do not regenerate them on every export.
7. **Alert firing does not mean webhook delivered.** Inspect Alertmanager receipts and Spring Boot `LAB_ALERT_WEBHOOK`/`demo_alert_webhooks_total`.
8. **Putting the webhook receiver inside Spring Boot is an intentional circular dependency.** When the app dies, alerts still reach Alertmanager but the receiver stops working; production needs an independent receiver.
9. **Node Exporter on Docker Desktop usually observes the Linux VM**, not directly the Windows/macOS host.
10. **Named volumes are not backups.** `down` and `down -v` have different effects; config rollback cannot recover deleted TSDB blocks.
11. **STEP 4 is content authoring**, not proof that Compose was run, real webhooks were sent, or academic QA STEP 6 has passed.

### 40.3. Results Table for Learners to Complete After Running the Lab

| Verification | Expected | Actual evidence |
| --- | --- | --- |
| `docker compose config` | No errors, 5 services | Learner fills in |
| Spring Boot build/start | Container running, health OK | Learner fills in |
| Actuator | Has `demo_requests_total`, Timer metrics | Learner fills in |
| Prometheus Targets | 4 active, 4 UP after stabilization | Learner fills in |
| Node Exporter | Linux host/VM CPU/RAM metrics | Learner fills in |
| Recording rules | RPS/error ratio have samples | Learner fills in |
| Grafana datasource | `prometheus-lab` working | Learner fills in |
| Grafana dashboard | `demo-compose-overview`, six panels | Learner fills in |
| Simulated errors | `DemoHighErrorRatio` Pending then Firing | Learner fills in |
| Alertmanager | Receives Firing alert | Learner fills in |
| Webhook while app alive | Log entry / counter increment | Learner fills in |
| Stop Spring Boot | `up=0`, `SpringAppDown` Firing | Learner fills in |
| Webhook while app down | Cannot deliver since receiver is in app | Learner fills in |
| Recovery | Spring Boot restarts, `up=1` | Learner fills in |
| Cleanup | Understand preserving vs. deleting volumes | Learner fills in |

If a check has not been executed, mark it **"Not run"** rather than self-reporting PASS. This is an acceptance template for learners, not an execution report from the authoring worker.

### 40.4. What Evidence Should the Lab Report Include?

- Actual image versions/digests, Linux/Docker Desktop host type, and Compose project name.
- Architecture diagram showing 5 containers, 4 scrape jobs, and ports.
- Outputs of `docker compose config`, `promtool check config/rules/test rules`, and `amtool check-config`.
- Raw `/actuator/prometheus` and Prometheus `/api/v1/targets` (with sensitive info redacted).
- At least three PromQL queries explaining units, labelsets, and meaning.
- Dashboard UID/panels and datasource UID, with screenshots or verification transcripts where permitted.
- Timeline of the HTTP error burst, alert Pending/Firing, Alertmanager receipt, and webhook logging.
- Timeline of stopping the app, `up=0`, alert Firing, failed webhook delivery, and recovery.
- One intentional misconfiguration, root-cause analysis, and rollback steps.
- Explicit statement of limitations regarding production HA, security, backups, and alert receiver independence.

### 40.5. Official and In-Depth References

- [Docker Compose specification](https://docs.docker.com/reference/compose-file/): `services`, `ports`, `volumes`, `networks`, `environment`, interpolation.
- [Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): `config`, `up`, `run`, `ps`, `logs`, `down`.
- [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `service_healthy`.
- [Spring Boot — Metrics / Prometheus](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Micrometer, Prometheus registry, and exposition.
- [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): `/actuator/prometheus`, health, and exposure/security.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Counter/Timer naming and scrape format.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `serviceLevelObjectives` and cumulative buckets.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): `prometheus.yml` and targets.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `rule_files`, alertmanagers.
- [Prometheus — Docker installation](https://prometheus.io/docs/prometheus/latest/installation/): images, mounts, TSDB data.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, ranges, and staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and `absent`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): eval intervals, recording outputs.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `input_series`, `promql_expr_test`, `alert_rule_test`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): targets, rules, alerts, queries.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, and retention.
- [Node Exporter — Official README](https://github.com/prometheus/node_exporter): Docker host mount flags, `path.rootfs`, and container limitations.
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): datasource/dashboard files, UID, polling, and UI edit behavior.
- [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): Grafana querying Prometheus.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): Classic JSON.
- [Alertmanager — Overview](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, silences/inhibition.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): webhook receiver and route intervals.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `test rules`.
