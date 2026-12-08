# Deploying JARs or Containers to SAE and Configuring Scaling on Alibaba Cloud

> **Chapter:** Serverless and Application Platforms  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Deploying and operating Java/Spring Boot applications on Alibaba Cloud across VPC, ECS, RDS, OSS, container platforms, and serverless. This lesson presents both paths onto **Serverless App Engine (SAE)**: **executable JAR** and **container image**, then configures instances, networking, health checks, autoscaling, monitoring, security, and costs.

## 1. The Problem: Deploying Is Easy, Operating Safely Is Hard

Suppose a team builds a Spring Boot `order-service`. On a developer's laptop, the following command starts cleanly:

```bash
java -jar target/order-service.jar
```

The application serves REST APIs, saves orders in Alibaba Cloud RDS, and uploads receipts to OSS. Daily traffic is a few thousand visits, yet during promotional sales traffic can multiply severalfold. Running directly on ECS requires managing OSes, installing Java, supervising processes, configuring load balancers, replacing unhealthy instances, and designing Auto Scaling.

**SAE** is a managed application platform that removes part of this infrastructure burden. Yet SAE does not automatically answer critical engineering questions:

- Are the JAR and Java runtime compatible?
- Does the image run as an unprivileged user on the right CPU architecture?
- Do application ports and health probes match the routing path?
- Can new instances obtain config, temporary credentials, and RDS/OSS connectivity?
- How long does scale-out take from a metric spike until a new instance actually serves requests?
- Will scale-in cut active HTTP, WebSocket, upload, or message requests?
- Can RDS connections and OSS quotas survive a 10x jump in instance count?
- Can you roll back releases and track total cost?

**Objective:** Learners can deploy a Spring Boot application via both JAR and image paths, justify technical choices, and design autoscaling backed by load, latency, downstream health, and budget evidence.

**Version note:** SAE features, app types, Java runtimes, autoscaling rules, min/max replicas, lifecycle/drain behavior, ingress, pricing, and Console/API names vary by **SAE edition, Region, version, and configuration**. This lesson illustrates practical modeling rather than providing verbatim manifests applicable to every SAE environment. Always consult official docs for your target version before production.

## 2. Where SAE Fits Among Alibaba Cloud Compute Options

| Platform | Operational unit | Team-managed scope | When suitable |
| --- | --- | --- | --- |
| **ECS** | Virtual machine | OS, Java process, disks, patching, deployments, scaling | Deep server customization, legacy software |
| **SAE** | Application and managed instances | Artifacts, config, app code, connections, autoscaling policies, SLOs | Spring Boot/web apps wanting minimal node ops |
| **ACK** | Kubernetes cluster/Pods | Workloads, cluster policies, node pools, K8s resources per cluster type | Many microservices needing native K8s APIs/operators |
| **Function Compute** | Function/invocation | Handlers, event contracts, retries, external state | Event-driven tasks fitting service execution bounds |

A JAR running on SAE **is not Function Compute**. A JVM on SAE still needs startup time, memory, thread pools, and connection pools, and gets replaced during scaling/releases.

**Do not equate SAE with ACK:** even though the platform uses container orchestration under the hood, SAE apps do not automatically let operators run `kubectl apply -f deployment.yaml`. Use official SAE-supported Console/OpenAPI/IaC/pipeline workflows.

### 2.1. When Should You Not Choose SAE?

Evaluate ECS/ACK/FC when workloads need kernel modules, privileged containers, custom storage/network plugins, Kubernetes operators/CRDs, specialized invocation models, or SLAs/resources unsupported by your current SAE edition.

Never choose SAE purely because *serverless* sounds like "zero idle cost." Verify whether scale-to-zero applies, what minimum replicas exist, and how billing works for your product mode.

## 3. Reference Architecture: Spring Boot + SAE + RDS + OSS

```mermaid
flowchart TB
    User["Mobile / browser"] --> Domain["Domain + HTTPS"]
    Domain --> Gateway["SAE application access\nALB/LB if supported"]
    Gateway --> SAE["SAE order-service\nN managed instances"]
    SAE --> RDS[("RDS MySQL\norder metadata")]
    SAE --> OSS["OSS private bucket\ninvoice documents"]
    SAE --> Queue["Message broker if workers exist"]
    SAE -. "Application logs" .-> SLS["Simple Log Service"]
    SAE -. "Metrics/traces" .-> Obs["CloudMonitor / ARMS"]
    CI["CI/CD"] --> Artifact["Executable JAR\nor image in ACR"]
    Artifact --> SAE
    Secrets["Secret/config identity"] --> SAE
```

Principles:

1. **Durable business state** belongs in RDS, OSS, or an appropriate managed store—never solely in instance memory/local disk.
2. Applications can run **multiple replicas** simultaneously and get terminated/recreated anytime.
3. Frontends route traffic only to instances passing health/readiness checks.
4. Every instance runs with **least-privilege credentials**, never embedded root AccessKeys.
5. Autoscaling must enforce caps protecting RDS, brokers, OSS, and budgets.
6. Releases are identified by artifact checksums/image digests with clear rollback paths.
7. Logs, metrics, traces, alerts, and cost analysis are in place.

The diagram shows composable components; **it does not assert that SAE auto-provisions an ALB or identical identity integration across every edition**.

## 4. Two Packaging Paths: Executable JAR vs. Container Image

```mermaid
flowchart LR
    Source["Spring Boot source"] --> CI["Build + test"]
    CI --> JAR["Executable JAR"]
    CI --> IMG["Docker image"]
    JAR --> DeployJ["SAE Java/JAR deployment"]
    IMG --> ACR["Alibaba Cloud ACR"]
    ACR --> DeployI["SAE image deployment"]
    DeployJ --> App["SAE application"]
    DeployI --> App
```

| Criterion | JAR deployment | Image deployment |
| --- | --- | --- |
| Artifact | JAR with checksum, build ID | Image with tag and digest |
| Java runtime | Pick SAE-supported runtime | Bundle JRE/JDK inside image |
| Native dependencies | Constrained to runtime environment | Can package required OS libraries |
| Build pipeline | Build/test → supply JAR → deploy | Build/test → build/scan image → push ACR → deploy |
| Security patching | Track SAE Java runtime and app | Must rebuild base image/JRE and app |
| Reproducibility | Lock JAR + runtime config | Lock image digest + runtime config |
| Startup latency | JVM/Spring startup | Image pull + JVM/Spring startup |
| Governance | Fewer image-management steps | Manage Dockerfiles, registries, and supply chain |

**Pragmatic choice:** JAR fits pure Java apps wanting simple pipelines. Images fit custom runtimes, native libraries, or consistent multi-environment builds. Never declare one "always faster or cheaper"; measure on your target SAE edition and Region.

## 5. Preflight: What to Confirm Before Deploying

| Area | What to verify |
| --- | --- |
| Account/Region | Account, project, Region, environment, owner |
| SAE edition | JAR/image support, autoscaling types, quotas, traffic access |
| Java | Build JDK, bytecode target, runtime JDK, CPU architecture |
| Application | Port, startup command, Actuator, graceful shutdown |
| Capacity | CPU/memory per instance, min/max replicas, limits |
| Network | VPC/vSwitch/Zone, routes, security rules, DNS |
| RDS | Private endpoint, port, allowlist, TLS, pool size |
| OSS | Bucket/Region, endpoint, RAM/STS, encryption, permissions |
| Access | Internal-only vs. public HTTPS, load balancer/domain |
| CI/CD | Immutable artifacts, tests, deploy role, rollback artifact |
| Observability | Log destination, metric names, SLOs, alerts |
| Cost | Compute, ALB/NAT, RDS/OSS, registry, logs |

Use only authorized accounts/namespaces/environments; never test scaling or heavy load on production without an approved plan.

### 5.1. Separating Dev, Staging, and Production

```text
online-shop/
  dev:
    application: order-service-dev
    database:   RDS test
    bucket:     OSS test private
  staging:
    application: order-service-stg
    database:   RDS staging
    bucket:     OSS staging private
  prod:
    application: order-service-prod
    database:   RDS production
    bucket:     OSS production private
```

These are illustrative names, not a mandatory account layout. Each environment needs distinct principals/configs/secrets. Never inject production database passwords or OSS AccessKeys into development CI.

## 6. Preparing Spring Boot: Ports, Health, Shutdown

Apps deployed to SAE must run **independently of an IDE** and pull configuration from the environment.

### 6.1. `application.properties` Configuration

```properties
spring.application.name=order-service
server.port=${PORT:8080}

# Gracefully close HTTP connections on supported web servers.
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=45s

# Requires spring-boot-starter-actuator and compatible config/version.
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info,metrics

# Use config injection instead of baking passwords into the JAR.
spring.datasource.url=${DB_JDBC_URL:jdbc:mysql://localhost:3306/shop}
spring.datasource.username=${DB_USER:local}
spring.datasource.password=${DB_PASSWORD:}
spring.datasource.hikari.maximum-pool-size=${DB_POOL_SIZE:8}
spring.datasource.hikari.connection-timeout=3000
```

`PORT` is an **application** naming convention here, not a guarantee SAE always injects that exact variable name. Align **SAE application port** and `server.port`. Never rely on local defaults in production; configure fail-fast checks for missing mandatory variables.

### 6.2. Liveness and Readiness

```text
GET /actuator/health/liveness
GET /actuator/health/readiness
```

- **Liveness:** can the JVM/process still operate? Do not tie it to transient RDS outages that would reboot all instances simultaneously.
- **Readiness:** is the instance ready to take new traffic? Check mandatory initialization conditions.
- **Startup/warm-up:** JVM, Spring context, migrations, cache warm-up, and dependency checks all take time.

Configure probes per actual SAE capabilities, matching **port/path/protocol** and timeouts. Pointing a health probe at `/health` instead of `/actuator/health/readiness` keeps instances out of the traffic pool even when Java is running fine.

### 6.3. Graceful Shutdown

When the platform stops an instance during scale-in or deploys:

1. Stop routing new requests via readiness/routing controls.
2. Let in-flight requests finish within the deadline.
3. Stop accepting new background jobs, schedulers, or queue consumers.
4. Complete, checkpoint, or requeue unfinished jobs.
5. Close JDBC pools, HTTP clients, executors, and telemetry exporters.
6. Exit the JVM before the platform forces termination.

`server.shutdown=graceful` only covers Spring Boot-supported web containers; it does not requeue custom workers, and SIGKILL/OOM skips graceful shutdown. Align platform timeouts, ingress draining, and Spring lifecycles **together**.

## 7. An Observable Test API

```java
import java.time.Instant;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class DemoController {

    @GetMapping("/status")
    public Map<String, Object> status() {
        return Map.of(
                "service", "order-service",
                "status", "ok",
                "time", Instant.now().toString());
    }
}
```

`GET /api/status` only proves the HTTP path works. It **does not prove** RDS, OSS, authorization, or readiness are verified. In the lab, test RDS/OSS endpoints separately with dummy data and least-privilege permissions.

### 7.1. Never Store State in One Replica's RAM

If a service keeps `Map<userId, cart>` in instance A's memory, a subsequent request hitting instance B loses the data. Likewise, files written to `/tmp` are invisible to other instances.

Keep durable/shared state in external stores, enforce idempotency on write APIs, and store persistent objects in OSS.

## 8. Building a Spring Boot Executable JAR

### 8.1. Maven Plugin

Reference `pom.xml` snippet:

```xml
<build>
  <finalName>order-service</finalName>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

This is only a **configuration block** inside a full POM with Spring Boot dependencies and plugin management. Never use this block alone as an entire POM. For Gradle, use `bootJar` and the Spring Boot plugin.

### 8.2. Testing the Artifact Before Upload

```bash
# Example if project uses Maven Wrapper:
./mvnw -B clean verify

# Test the project's executable artifact:
java -jar target/order-service.jar

# From another terminal:
curl -fsS http://localhost:8080/api/status
curl -fsS http://localhost:8080/actuator/health/readiness
```

**Never upload a regular classes-only JAR missing dependencies or `original-...jar` not packaged as executable**, unless the specific deployment method expects and is configured for it.

### 8.3. Java Version Compatibility

Compiling bytecode for a newer JDK than the SAE Java runtime throws:

```text
java.lang.UnsupportedClassVersionError:
compiled by a more recent version of the Java Runtime
```

Prevent this by documenting build JDK, target release, and supported SAE runtime, and testing in a matching environment. When SAE's JAR runtime lacks a required JDK version, container images bundling a compatible JRE can be an alternative **when supported by SAE image mode**.

### 8.4. Protecting Artifacts

Record SHA-256 checksums, commit SHAs, build IDs, dependency scans, and release notes. Never bundle `application-prod.properties` containing DB passwords, AccessKeys, signing tokens, or private keys inside the JAR.

## 9. Step-by-Step JAR Deployment to SAE

This is a **logical sequence** without hardcoding menu names (which vary by edition/Region).

1. Select authorized Alibaba Cloud account, Region, and environment.
2. Create a new SAE application or select a staging application.
3. Choose **Java/JAR** deployment mode if supported by your SAE version.
4. Select a Java runtime matching your build target and CPU architecture.
5. Select approved VPC/vSwitch/Zone and security settings.
6. Set per-instance CPU/memory and initial instance count within budget.
7. Provide the JAR via upload or official artifact source.
8. Confirm startup command/JVM arguments per SAE's model.
9. Set application port matching `server.port=8080`.
10. Supply environment configs/secrets and workload identity.
11. Configure readiness/liveness probes, log collection, and monitoring.
12. Configure internal/public entrypoints as needed; enforce HTTPS for public routes.
13. Start deployment and watch startup logs and health checks.
14. Test endpoints over the **actual access path**, not just locally inside the instance.
15. Record release version, test results, and rollback target.

### 9.1. Startup Spec

```text
Application: order-service-jar-lab
Artifact: order-service.jar
Java runtime: compatible supported version
Startup: java -jar order-service.jar
Listen port: 8080
Readiness: /actuator/health/readiness
Liveness: /actuator/health/liveness
Initial instances: 2 (lab assumption)
Resources: selected from measured workload
```

Field names above are **descriptive**, not exact UI/SAE API keys. Specific Java deployment modes follow their own entrypoint conventions and JVM option fields.

### 9.2. Do Not Treat Control-Plane "Success" as Done

Verify:

- Enough instances are healthy.
- Endpoints via domain/internal routing return expected responses.
- Zero database/OSS connection errors appear.
- Runtime prints no secrets in logs.
- The app is running the **exact intended build** and config.
- Metrics report expected request, latency, and error rates.

If the JVM starts yet health checks fail, never disable health checks in production to silence the error—find the root cause across ports, paths, startup, dependencies, and timeouts.

## 10. Packaging as a Container Image

Package the same JAR while controlling the Java runtime inside the image.

```dockerfile
# Example image. Production should pin digest and scan CVEs.
FROM eclipse-temurin:21-jre

WORKDIR /app

# Drop privileges when running the application.
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --uid 10001 appuser

COPY --chown=appuser:appgroup target/order-service.jar /app/app.jar

ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65.0"
EXPOSE 8080

USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Notes:

- `EXPOSE 8080` is merely **image metadata**; it does not open public ports or configure SAE ports automatically.
- Image must match CPU architecture and container runtime policies.
- `groupadd/useradd` vary by base image; distroless images require different user-setup patterns.
- Never bake secret configs or AccessKeys into `ENV` or Docker layers.
- Non-root users must be able to read the JAR/CA certificates and write required temp directories.
- Smaller images and effective layer caching typically speed up pulls during scale-out.
- Plan regular base JRE updates and rebuilds even when app source code hasn't changed.

### 10.1. Local Image Smoke Test

```bash
docker build -t order-service:lab-001 .

docker run --rm -p 8080:8080 \
  -e SPRING_PROFILES_ACTIVE=local \
  order-service:lab-001

# Test from another terminal:
curl -fsS http://localhost:8080/api/status
```

These are lab commands for authorized local/CI machines, never run directly on production hosts. With real data, use managed secret injection rather than passing passwords via shell history.

## 11. Pushing Images to Alibaba Cloud Container Registry

Typical image release flow:

```mermaid
flowchart LR
    Commit["Commit + build ID"] --> Tests["Build/test/scan"]
    Tests --> Image["Container image"]
    Image --> ACR["ACR repository"]
    ACR --> SAE["SAE deploy by tag/digest"]
    SAE --> Health["Readiness + smoke tests"]
    Health --> Decision["Promote / rollback"]
```

Steps:

1. Select **Alibaba Cloud Container Registry (ACR)** in the right account/Region.
2. Grant CI least-privilege push access; keep registry passwords out of Git.
3. Build image, scan base/JAR dependencies, and verify architecture.
4. Tag with release ID/commit hash; avoid relying on mutable `latest` for production releases.
5. Push and record the exact **image digest**.
6. Configure SAE to pull private images from the selected registry.
7. Verify pull permissions, endpoints, and network routing.
8. Deploy to staging and watch image pull/startup.
9. Promote after smoke/load tests pass.

### 11.1. Reference Image Push Commands

```bash
REGISTRY_HOST="<approved-acr-host>"
REPOSITORY="team/order-service"
TAG="release-20261129-a1b2c3"

docker tag order-service:lab-001 \
  "${REGISTRY_HOST}/${REPOSITORY}:${TAG}"

# Log in to registry using supported secure CI/ACR credentials.
docker push "${REGISTRY_HOST}/${REPOSITORY}:${TAG}"
```

`REGISTRY_HOST` is a **placeholder**, not a runnable endpoint. Never print login passwords in CI logs. Tags can be overwritten if permissions permit; record digests and enforce immutable tags so rollbacks restore the exact image bytes.

## 12. Deploying a Container Image to SAE

1. Select the SAE container-image application mode.
2. Select the authorized ACR repository and image version.
3. Verify registry pull identity, Region, and connectivity.
4. Configure CPU/memory/instance count and app port.
5. Decide whether to keep image `ENTRYPOINT/CMD` or override in SAE.
6. Supply least-privilege environment variables and secrets.
7. Configure VPC/vSwitches, paths to RDS/OSS, and ingress.
8. Configure health checks and log collection.
9. Deploy and monitor image pull, JVM startup, and readiness.
10. Test endpoints, version/release info, and business flows.
11. Record rollback reference, digest, config, and owner.

| Property | Where it lives | Constraint |
| --- | --- | --- |
| `ENTRYPOINT` | Dockerfile/image | Can be overridden if SAE config supports it |
| `EXPOSE` | Dockerfile metadata | Does not publish ports to the Internet |
| Runtime env | SAE config/secrets | Never bake sensitive values into image |
| CPU/memory/instances | SAE config | Not automatically K8s `resources` YAML |
| Public domain | SAE access/load balancing | Not local `docker -p` |
| Image version | ACR + release log | Pin digests |
| Health probes | SAE platform config | Must match app port/path |

**Never guess ACR URLs or login methods**; each registry edition and Region has its own hostname and auth policy.

## 13. Managing Config, Secrets, and RAM/STS

### 13.1. Classifying Configuration

| Category | Examples | Governance |
| --- | --- | --- |
| Non-sensitive | `PORT`, `SPRING_PROFILES_ACTIVE`, pool size | Versioned environment config |
| Internal endpoints | RDS host, OSS bucket/Region | Restrict visibility in logs |
| Secrets | DB passwords, signing keys, tokens | Secret manager/KMS with least-privilege reads |
| Identity | SAE workload/runtime principal | RAM roles/temporary credentials as supported |
| Release metadata | Build ID, Git SHA, image digest | CI/CD, audit trails |
| Operational flags | Timeouts, retries, feature flags | Reviewed and reversible |

When your SAE edition supports workload/STS identity or secret integrations, use those supported mechanisms. **Do not assume every SAE app shares the exact same ECS instance role or ACK workload identity model.** If an expected integration is unavailable, choose another official path rather than embedding long-lived AccessKeys in JARs/images.

### 13.2. Rotation and Config Updates

- Isolate staging vs. production credentials.
- Grant RDS users privileges only on needed databases.
- Grant OSS principals only `GetObject/PutObject` on exact buckets/prefixes, never `oss:*`.
- Design secret rotation with reconnect and refresh verification.
- Never log all environment variables from the app.
- Config updates can trigger redeploys/restarts depending on product behavior; check live behavior.
- Under autoscaling, new instances must receive the **same correct config version**, never relying on manual edits on a single instance.

## 14. VPC Networking and Connecting to RDS/OSS

### 14.1. Path to RDS

```mermaid
flowchart LR
    Client["HTTPS client"] --> LB["Entry / LB"]
    LB --> App["SAE Spring Boot app"]
    App -->|TCP 3306 if MySQL| RDS[("RDS private endpoint")]
    App -->|HTTPS per config| OSS["OSS"]
    App --> DNS["DNS"]
    SG["VPC / security rules"] -. "Network controls" .-> App
    SG -. "Network controls" .-> RDS
```

To reach private RDS from SAE:

1. Select a VPC/vSwitch with valid routes/peering in the Region.
2. Verify security rules and RDS allowlists covering **actual SAE source ranges**.
3. Configure JDBC URL with the right host/port and TLS if required.
4. Use a least-privilege database user.
5. Tune timeouts, concurrency, and pool size.
6. Verify connectivity from the SAE runtime itself, not just a laptop.

With autoscaling, source IPs shift with network allocations; never build allowlists around one instance's IP assuming it covers the fleet. Never open RDS to the entire Internet to fix timeouts.

### 14.2. Path to OSS

- Pick the bucket/endpoint matching the Region and access model.
- Use internal endpoints when supported from the workload.
- Distinguish OSS `403 AccessDenied` from DNS/network timeouts.
- Set SDK retries/timeouts and validate backend-controlled object keys.
- Keep private documents private, authorizing requests before issuing access rather than opening public buckets.
- Store persistent uploads in OSS; local SAE files are temporary/rebuildable only.

### 14.3. NAT, Egress, and Costs

Traffic from SAE to external APIs may traverse NAT Gateways or configured egress links. NAT/egress adds configuration, fees, and potential bottlenecks. Within the same Region, check for private/internal service endpoints before routing over the public Internet.

## 15. Public HTTPS, Internal Endpoints, and Health Routing

Distinguish:

```text
HTTPS Client: api.example.com:443
      ↓ TLS / load balancing
SAE application: HTTP port 8080
      ↓
Spring Boot server.port=8080
```

Client port 443 does not force the Java app to listen on 443 directly. Identify where TLS terminates, which forwarded headers are trusted, and how SAE/LB routing integrates.

### 15.1. Protecting Public APIs

- Enforce HTTPS and certificate lifecycle management.
- Spring Security: authenticate and authorize per user/tenant.
- Enforce rate limits, payload size caps, and timeouts.
- Never expose sensitive Actuator endpoints (`/env`, `/heapdump`) publicly.
- CORS does not replace user authentication.
- If using WAF/API Gateway, edge rules do not replace IAM/RDS/OSS permissions.
- Monitor ALB/backend health when integrated.

### 15.2. Misconfigured Health Checks Are a Common Deploy Failure

An app can return `200` on `/api/status` yet fail readiness due to wrong paths, mismatched management ports, or disabled Actuator. Conversely, returning 200 on readiness when a mandatory RDS connection is broken causes instances to accept traffic and throw 5xx. Test real behavior in staging and distinguish critical vs. non-critical dependencies.

## 16. CPU, Memory, JVM, and Resource Sizing

In a JVM, total instance memory is not all heap:

```text
Instance memory:          1024 MiB (example)
MaxRAMPercentage:            60%
Approx. max Java heap:      614 MiB
Theoretical headroom:       410 MiB
```

The remainder covers native memory, metaspace, code cache, direct buffers, thread stacks, agents, libraries, and OS/cgroup accounting. **410 MiB is not guaranteed sufficient for every Spring Boot service.**

Runtime tuning example:

```text
JAVA_TOOL_OPTIONS=
  -XX:MaxRAMPercentage=60.0
  -XX:InitialRAMPercentage=20.0
  -Dfile.encoding=UTF-8
```

Line breaks above are for readability. When entering environment variables, pass a valid single-line option string per runtime rules; never assume SAE injects these flags automatically.

### 16.1. Telemetry to Guide CPU/Memory Sizing

- CPU usage and CPU quota/throttling if visible.
- Memory RSS/working set and OOM/restart counts.
- JVM heap/non-heap, GC pauses, thread pools, and direct buffers.
- HTTP p95/p99 latency, request rates, and error rates.
- DB connection pool utilization and pending threads.
- Buffer/temp-file memory demands for large uploads.
- Startup duration during scale-out and warm-up behavior.

Do not raise memory solely to mask a memory leak; do not starve CPU so badly that GC/JIT spikes API tail latency. Measure on your real JDK and SAE configuration.

## 17. Scaling Modes to Distinguish

Depending on SAE edition/Region, applications can adjust instance counts using supported rule types. Architecturally:

1. **Manual:** operators specify the desired instance count.
2. **Metric-driven:** scales by CPU/memory/RPS or custom metrics where supported.
3. **Scheduled:** scales up/down for predictable peak hours when supported.
4. **Queue/event-driven:** scales by backlog/message age when integrated—do not assume every SAE setup supports KEDA/custom queue triggers natively.
5. **Scale-to-zero:** usable only where app type and plan support it; do not assume all web apps drop to 0.

### 17.1. Scale-Out and Scale-In

```mermaid
flowchart TD
    Metric["CPU/RPS/custom signal"] --> Rules["Scaling rule\nwindow + min/max"]
    Calendar["Business schedule"] --> Rules
    Rules --> Decision{"Desired instances"}
    Decision -->|Increase| Start["Provision/pull/start new instance"]
    Start --> Ready["Startup + readiness"]
    Ready --> Route["Route new traffic"]
    Decision -->|Decrease| Drain["Stop new intake / drain"]
    Drain --> Finish["Complete or retry in-flight work"]
    Finish --> Stop["Release instance"]
```

This illustrates the **intended flow**, not guaranteed SAE hook ordering. Verify termination grace periods, connection draining, and scale-in semantics in your actual SAE version.

### 17.2. Min, Max, Desired, and Healthy Instances

- **Min** preserves a ready baseline capacity per policy.
- **Max** bounds cost and downstream connection counts; too low starves traffic.
- **Desired** is what the controller aims for, not what is currently serving.
- **Healthy/ready** reflects instances actually capable of taking traffic.

Never declare scale-out successful based on desired replicas alone; prove new instances turned healthy and improved throughput/SLOs.

## 18. Matching Metrics to Bottlenecks

| Workload | Signal to consider | Pitfall |
| --- | --- | --- |
| CPU-bound API | CPU per instance | RDS bottlenecked while CPU stays low |
| I/O-bound HTTP API | RPS/concurrency/custom signals if supported | Changing request mixes and latencies |
| Memory-heavy app | Memory and OOM trend | JVM heap rarely shrinks fast |
| Message consumer | Queue backlog/oldest age | Needs real integration and safe drain/ack |
| Scheduled campaign | Scheduled pre-warm | Timezones and rule conflicts |
| Mixed API + worker | Split services and scaling goals | Averaging CPU across mixed work misleads |

### 18.1. Conceptual Metric Policy Example

```yaml
# NOT SAE API/CLI CONFIG — requirement specification only.
app: order-service
min_instances: 2
max_instances: 12
scaling_signal: CPU utilization if supported
scale_out: sustained above 65 percent
scale_in: sustained below 30 percent
observation_window: measured-and-configured
cooldown: verified-in-platform
```

Thresholds 65/30 illustrate hysteresis to dampen oscillation. Never guess SAE metric names, CPU calculation methods, or rule precedence—verify exact fields in your Console/API version.

### 18.2. Why Low CPU Does Not Mean Spare Capacity

Thread pools can block waiting on RDS connections; HTTP latency hits 3 seconds while CPU sits at 20%. Pure CPU scaling will not scale out; forcing 20 instances sends even more connections to RDS and slows it further. Inspect latency, pending pool threads, SQL queries, OSS/network latency, and dependency SLOs before tweaking rules.

## 19. Capacity Planning from Measured Throughput

Suppose lab testing shows one Spring Boot instance serves **30 RPS** while keeping p95 under 500 ms. Forecasted peak is **120 RPS**. Targeting **30% headroom**:

```text
safe_rps_per_instance = 30 × 0.70 = 21 RPS
required_instances = ceil(120 / 21) = 6
```

This is a starting estimate before error spikes, bursts, GC, startup lag, downstreams, multi-Zone availability, and rolling deployments. Benchmark across 1/2/4/8 instances to see if scaling stays roughly linear.

### 19.1. Concurrency via Little's Law

```text
average_concurrent_requests ≈ arrival_rate × average_latency

100 RPS × 0.20 seconds ≈ 20 concurrent requests
```

This captures steady-state averages; **it does not substitute** for p99 concurrency, queue saturation, or burst peaks. Slow RDS increases concurrent in-flight requests even when CPU stays low.

### 19.2. Connection Pools Multiply by Replica Count

If each instance sets HikariCP `maximumPoolSize=20` and SAE scales to 30 instances:

```text
30 instances × 20 connections/instance = 600 possible connections
```

That excludes other services, admins, and migrations. If RDS's cap is lower, adding instances triggers `Too many connections`. Size max replicas, pool sizes, and downstream capacity **together**, never independently.

## 20. Scheduled Scaling Ahead of Campaigns

Example planned peak at 20:00 (in approved timezone):

| Time | Action | Rationale |
| --- | --- | --- |
| 19:45 | Raise min/desired on schedule if supported | Allow time for image pull and JVM warm-up |
| 19:55 | Smoke test and verify healthy instances | Avoid taking flash-sale traffic on unready nodes |
| 20:00–21:00 | Metric scaling absorbs unexpected bursts | Protect SLOs |
| 21:30 | Step down capacity safely | Cut idle costs after demand subsides |
| Next day | Review metrics and rules | Refine forecasts |

Never guess whether the scheduler runs in UTC or local time. Verify **timezones, holidays, DST if applicable, precedence between scheduled and metric rules**, and instance launch lag.

### 20.1. Cooldown and Hysteresis

To stop rapid scale-out/scale-in oscillation around a threshold:

- Use observation windows and minimum dwell times as supported.
- Scale in more slowly than scaling out when in-flight requests/jobs exist.
- Separate scale-out and scale-in thresholds sufficiently when supported.
- Log timestamps from scaling decision → startup → readiness → serving.
- Never scale in below actual HA minimums solely to trim bills.

## 21. Why Scaling Cannot Fix Every Performance Problem

### 21.1. Startup Latency

```text
Traffic spike
  → metric collection
  → observation window
  → scaling decision
  → capacity allocation
  → JAR/image startup
  → JVM + Spring context warm-up
  → readiness pass
  → instance receives traffic
```

The sum above is autoscaling's **response-to-load latency**. A CPU rule can trigger properly yet deliver capacity too late if JVM startup takes 90 seconds during a sudden spike. Consider min replicas, scheduled pre-warming, or startup optimization instead of simply lowering CPU thresholds.

### 21.2. Database/API Downstream Saturation

When 8 instances already saturate RDS, jumping to 20 can worsen p95. Tune queries/indexes/connection pools, caching, async offloading, rate limits, or DB capacity before raising max replicas.

### 21.3. Long-Lived Connections

SSE/WebSockets or huge uploads can outlast drain timeouts. Implement reconnect/resume, chunked uploads, cursors, and timeouts rather than expecting an instance pending scale-in to wait forever. Verify SAE's exact connection-draining capabilities and limits.

## 22. Safe Scale-In, Retries, and Idempotency

A tricky scenario:

1. Client sends `POST /orders`.
2. SAE instance commits transaction to RDS.
3. Instance terminates or drops the connection before the client receives the response.
4. Client retries the same action, hitting a different instance.
5. Without idempotency, a duplicate order is created.

Solution:

- Clients supply a stable `Idempotency-Key` per logical operation.
- Backend stores tenant ID, request hash, operation status, and saved result in RDS.
- Unique constraint on `(tenant_id, idempotency_key)` stops two instances running the same operation.
- Retries with matching key and payload return the saved result; mismatched payloads raise a conflict error.
- External OSS/MQ side effects outside the RDS transaction require transactional outboxes or duplicate handling.

### 22.1. Business Pseudocode

```java
// Pseudocode: repository/service/exception are project abstractions,
// not standalone compilable classes.
public OrderResponse createOrder(
        String tenantId,
        String idempotencyKey,
        CreateOrderCommand command) {

    OperationRecord op = repository.claimOrFind(
            tenantId, idempotencyKey, command.canonicalHash());

    if (op.isCompleted()) {
        return op.savedResponse();
    }
    if (op.payloadConflicts()) {
        throw new IdempotencyConflictException();
    }

    // Transaction saves order + operation result;
    // outside RDS, use outbox or idempotent side effects.
    return transactionService.commitOrderAndResult(op, command);
}
```

**Never store idempotency tables solely in one SAE instance's memory**: scaling/restarts wipe it and sibling instances cannot share it.

### 22.2. Background Workers

If every SAE instance runs `@Scheduled`, scaling out executes the same job redundantly. For queue consumers, use consumer groups, post-commit ack/offsets, idempotent retries/redeliveries, and leases/checkpoints on long jobs. When workers need lifecycle controls beyond SAE's scope, extract a dedicated worker architecture instead of overloading the web app.

## 23. Rollouts, Canaries, and Release Rollbacks

A reliable pipeline requires:

1. Immutable artifact builds, tests/scans, and release notes.
2. Staging deploy with valid networking and secrets.
3. Smoke tests covering health, APIs, and RDS/OSS.
4. Canary/rolling/blue-green **matching your active SAE edition's capabilities**.
5. Monitoring error rates, latency, instance readiness, and DB connections.
6. Promoting or rolling back to a known-good artifact.
7. Recording post-release checks and cleaning up temporary assets.

```mermaid
flowchart LR
    Build["CI build/test"] --> Stage["Staging"]
    Stage --> Smoke["Smoke + load test"]
    Smoke --> Canary["Production canary\nif supported"]
    Canary --> Check{"SLOs pass?"}
    Check -->|Yes| Promote["Promote"]
    Check -->|No| Rollback["Rollback"]
    Promote --> Monitor["Monitor release"]
```

Do not assume SAE provides identical weighted canary splitting APIs across every edition. Where unsupported, use platform-allowed environment or staged cutover strategies.

### 23.1. Code Rollback Does Not Roll Back the Database

Suppose a new version drops an RDS column still required by the old version. Rolling back the JAR/image leaves the old app crashing. Use **expand-contract migrations**: add compatible schema first, deploy, backfill, and drop old schema only after old code is retired. Keep backups/restore plans and independent data recovery decisions.

## 24. Observing SAE: Application, Platform, and Downstreams

| Source | Telemetry | Question |
| --- | --- | --- |
| SAE app/deployment | Releases, instance status, desired/current counts | When did deploys/scaling happen? |
| Spring Boot logs | Startup, request IDs, business errors | Where did the app fail? |
| HTTP gateway/ALB | Request counts, 4xx/5xx, latency, healthy targets | Is traffic meeting SLOs? |
| JVM/Micrometer | Heap, non-heap, GC, threads, CPU | Are JDK/resource specs right? |
| RDS | Connections, query latency, slow queries | Is scale-out overloading the DB? |
| OSS | GET/PUT errors, request IDs, bandwidth | Are upload/download errors network or IAM? |
| Queue | Backlog, oldest message age, redeliveries | Are workers keeping pace? |
| Billing | Resource-time, ALB/NAT, logs, RDS/OSS | What is the total cost? |

Use **Simple Log Service (SLS), CloudMonitor, ARMS**, and SAE-supported tracing/Prometheus integrations. Never assume metrics or exporters are active out of the box: enable/configure them, verify permissions, and budget retention.

### 24.1. Safe Structured Logs

```json
{
  "time": "2026-11-29T08:00:00Z",
  "service": "order-service",
  "environment": "staging",
  "release": "a1b2c3",
  "trace_id": "trace-demo-001",
  "route": "POST /api/orders",
  "status": 201,
  "duration_ms": 145,
  "tenant_alias": "tenant-demo"
}
```

Example schema only, not raw SAE log format. Never log Bearer tokens, private keys, AccessKeys, signed OSS URLs, or full order bodies.

### 24.2. Interpreting Metrics Properly

- Desired count rises while ready count stalls → inspect startup, image pulls, health checks.
- 5xx rises during scale-in → inspect connection draining, in-flight requests, retries, and remaining instance startup.
- Low CPU alongside rising RDS connections/latency → downstream bottleneck.
- Memory climbs after deploy → check JVM flags, native memory, leaks, or traffic mix shifts.
- Cost climbs despite falling traffic → check min replicas, log ingestion, ALB/NAT, or scaling rule conflicts.

## 25. Troubleshooting by Symptom

| Symptom | Common cause | First action |
| --- | --- | --- |
| JAR fails to start | Non-executable artifact or missing dependencies | Test `java -jar` locally; inspect build artifact |
| `UnsupportedClassVersionError` | Java runtime older than bytecode | Compare build vs. runtime JDK |
| Image pull fails | Wrong ACR URL/tag/permissions/network | Verify image digest and registry access |
| `exec format error` | Incompatible image CPU architecture | Check image manifest/CPU architecture |
| Port unreachable | Wrong `server.port` or bound to localhost | Check config/app logs |
| Health probe fails | Wrong path/port, Actuator disabled | Query readiness via permitted internal path |
| Very slow startup | JVM/app init, RDS DNS/connect timeout | Inspect startup timeline |
| RDS connection timeout | VPC/vSwitch/SG/allowlist/DNS | Verify network path and source ranges |
| RDS `Access denied` | Wrong DB user/password/SQL grants | Verify credentials; do not widen SG |
| OSS `403` | RAM/STS/bucket policy/KMS | Check SDK error + OSS request ID |
| OSS timeout | Endpoint/DNS/NAT/routing | Check private/public route |
| Autoscaling won't trigger | Rule disabled/unsupported, threshold unmet | Check edition, rules, metrics |
| Slow scale-out | Image pull/startup/health/quotas | Time trigger → ready |
| Scale-in causes 5xx | Insufficient drain, long-lived requests | Check termination/retries |
| RDS connections exceed cap | Replicas × Hikari pool too high | Compute max connections |
| Files disappear on scaling | Saved to local disk/instance RAM | Move to OSS/shared store |
| Rollback fails | Incompatible code/schema/config | Check release record + migrations |
| Unexpected bill spike | Overprovisioning, high min, logs/NAT | Inspect cost breakdown |

**Investigation sequence:** confirm account/Region/SAE app/release; inspect deploys and instances; read startup logs; verify ports/health; check VPC/credentials/downstreams; review scaling timeline; replay test requests with trace IDs; roll back per runbook if SLOs breach.

## 26. Security and Release Governance

- App runtime and CI deployer use **distinct principals** with least privilege.
- Never bake root AccessKeys or long-lived user credentials into JARs/images.
- Enforce secret rotation, audits, and revocation plans.
- Pin image digests, scan vulnerabilities, and rebuild base JREs regularly.
- Run non-root processes, limiting filesystem writes and runtime privileges.
- Public APIs enforce TLS/auth/authorization; CORS never replaces authentication.
- Scope RDS users and OSS bucket policies strictly by resource/tenant.
- Restrict access to production logs that may hold customer details.
- Require approvals for production releases, min/max replica edits, secrets, and network changes.
- Maintain rollbacks, recovery drills, and change monitoring.

### 26.1. Never Rely on Scaling or Networking for Business Authorization

Every replica serving a client must enforce identical authorization checks. To prevent BOLA/IDOR, Spring Security/service layers must verify tenant ownership in RDS rather than trusting raw client-supplied `tenantId`s. Networking and RAM do not authenticate business users.

## 27. SAE Costs and Scaling Impact

Total cost typically spans multiple items:

```text
Total cost (conceptual) =
  SAE resource usage / compute charge
+ application entry/load balancer
+ networking/NAT/egress
+ ACR storage/image pulls
+ logs/metrics/ARMS/SLS
+ RDS + OSS + MQ
+ KMS/secrets/backup/DR if used
```

These are budgeting line items, **not an official pricing formula**. Consult price sheets for your exact SAE edition, Region, and billing model.

### 27.1. Instance-Hours Example

An app keeps 2 instances for 20 hours/day and 6 instances for 4 hours/day:

```text
2 × 20 + 6 × 4 = 64 instance-hours/day
64 × 30 = 1,920 instance-hours/30 days

If keeping 6 instances constantly:
6 × 24 × 30 = 4,320 instance-hours

Difference: 2,400 instance-hours
```

This counts **instance-hours only**, not exact dollar savings: resource specs, fixed fees, scale-in lag, minimum billing units, and downstream costs also differ.

### 27.2. Three Causes of Unexpected Cost Spikes

1. Min instances set too high without measuring off-peak demand.
2. Autoscaler flapping from bad metrics/thresholds/cooldowns, triggering constant restarts.
3. Scale-out driving up RDS connections, OSS requests, SLS log volume, and NAT traffic.

Never drop min instances to 0 purely to trim bills if the app does not support scale-to-zero or breaches cold-start SLOs.

## 28. Lab A: Deploying a JAR to SAE

**Prerequisites:** Authorized SAE lab environment, supported Region/edition, zero real customer data, approved budget and cleanup plan.

### 28.1. Preparation

1. Create a Spring Boot project with `spring-boot-starter-web` and `spring-boot-starter-actuator`.
2. Add `GET /api/status` per Section 7.
3. Configure port 8080, probes, and graceful shutdown.
4. Build/test the executable JAR and record SHA-256/Git SHA.
5. Run locally via `java -jar` and verify readiness.

### 28.2. Deployment

1. Create `order-service-jar-lab` in the right SAE Region.
2. Pick supported JAR deployment/runtime.
3. Configure network, port, CPU/memory, and initial instance count.
4. Upload artifact and inject non-sensitive environment config.
5. Configure health/log access and enable only required endpoints.
6. Deploy and wait for instances to turn Ready.
7. Record startup duration, logs, version, and health.

### 28.3. Smoke Test

```bash
# Placeholder URL; replace with actual lab endpoint.
BASE_URL="https://lab-api.example.test"

curl -i "${BASE_URL}/api/status"
curl -i "${BASE_URL}/actuator/health/readiness"
```

If health endpoints shouldn't be public, test from an approved internal path rather than exposing them publicly.

### 28.4. Manual Scale

1. Record initial instance count and healthy status.
2. Raise desired instances in Console from 1→2 or 2→3 if permitted.
3. Time provisioning, startup, and readiness.
4. Send light test requests and confirm zero 5xx spike.
5. Scale replicas down smoothly and observe graceful shutdown.
6. Record results, estimated cost, and rollback path.

## 29. Lab B: Deploying an Image and Configuring Autoscaling

### 29.1. Image Workflow

1. Build the JAR from Lab A.
2. Build a Docker image using the Dockerfile in Section 10.
3. Confirm non-root execution and port 8080 responses.
4. Scan and record the image digest.
5. Push to a lab ACR repo with least-privilege credentials.
6. On SAE, choose image mode, repository, tag/digest, and pull permissions.
7. Configure VPC/health/logs/instance specs and deploy.
8. Verify image pull, startup, and HTTP smoke tests.
9. Record a known-good version for rollback.

### 29.2. Sample Autoscaling Policy to Translate into Supported Config

```yaml
# PSEUDOCODE - not actual SAE API/CLI schema.
application: order-service-image-lab
deployment: container
min_instances: 2
max_instances: 6
initial_instances: 2
resources:
  cpu: "1 vCPU"
  memory: "2 GiB"
scaling:
  metric: CPU utilization if supported
  scale_out_example: "sustained above 65%"
  scale_in_example: "sustained below 30%"
  cooldown: "as offered by active SAE edition"
monitoring:
  - ready_instance_count
  - request_rate
  - p95_latency
  - 5xx_rate
  - db_connections
```

This is a **design contract**, not directly submittable to SAE. In practice, map fields to **real** rules supported by your edition; if a feature is unavailable, document it as unsupported and choose an alternative.

### 29.3. Bounded Load Test with k6

Example targeting the lab URL at 10 RPS for 2 minutes:

```javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    lab: {
      executor: "constant-arrival-rate",
      rate: 10,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 10,
      maxVUs: 20
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<800"]
  }
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  if (!baseUrl) throw new Error("BASE_URL is required");
  const result = http.get(baseUrl + "/api/status");
  check(result, { "status 200": (r) => r.status === 200 });
}
```

If 10 RPS does not generate enough CPU to trigger scaling, **that is a valid observation**. Never push unbounded load just to force the autoscaler; adjust load/thresholds only within approved lab budgets and downstream limits.

### 29.4. Timeline to Measure

```text
T0 baseline instances and SLOs
T1 controlled load begins
T2 metric crosses trigger
T3 scaling decision visible
T4 new instance starts/pulls artifact
T5 readiness OK, serves traffic
T6 load ends
T7 cooldown/stabilization
T8 scale-in completes safely
```

Record gaps between desired and ready counts, p95/5xx, RDS connections, JVM startup, and total resource consumption.

### 29.5. Testing Rollback

Build a new release with a harmless change in `/api/status`, deploy to staging, test via an SAE-supported release strategy, and roll back to the previous version. Never make breaking DB schema changes during this exercise. Verify code version, health, and traffic after rollback.

## 30. Acceptance Matrix

| Test | Expectation |
| --- | --- |
| Local executable JAR | `java -jar` succeeds |
| JAR on SAE | Matching Java version, right app port |
| Container image | Right arch, non-root, image scanned |
| ACR pull | SAE authorized to pull private image |
| Readiness/liveness | Probes match path/port, instance Ready |
| Config and secrets | Zero secrets in JAR/image/logs |
| VPC/RDS connectivity | Valid endpoint/security/SQL user |
| OSS access | Private bucket, least-privilege principal |
| Manual scale | Ready instance count increases/decreases |
| Metric/scheduled scale | Rules match SAE edition capabilities |
| In-flight requests | Scale-in preserves data; retries safe |
| Idempotency | Retries create no duplicate orders |
| Database capacity | Max replicas × pool size stays within budget |
| Rollback | Restores known-good release |
| Observability | Logs, metrics, traces/release context captured |
| Cost | Budget covers resource-time/network/downstreams |
| Cleanup | No billable lab resources left behind |

Never mark done merely because the Console shows green; archive evidence that the app serves traffic and handles data safely.

## 31. Production Checklist and Review Exercises

**Before deploying:**

- [ ] Verified SAE edition, Region, and JAR/image support.
- [ ] Built/tested artifact with immutable Git SHA and checksum/digest.
- [ ] Java runtime, CPU architecture, and startup command match.
- [ ] VPC/vSwitch/security rules, RDS allowlist, and OSS endpoints verified.
- [ ] IAM/RAM/STS and secrets follow least privilege and rotation.
- [ ] App port and health endpoints verified.
- [ ] Graceful shutdown, idempotency, and job recovery designed.
- [ ] RDS max connections aligned with max replicas.
- [ ] Scaling metrics/windows/min/max matched to demand and SLOs.
- [ ] Dashboards track p95/5xx/Ready/CPU/memory/RDS/OSS/cost.
- [ ] Rollback plan and compatible DB migration strategy prepared.
- [ ] Lab/load tests/cleanup/budget approved.

**Self-check questions:**

1. How does SAE differ from ECS, ACK, and Function Compute?
2. When should you deploy a JAR vs. an image?
3. Why is an executable JAR different from a library JAR?
4. Why must build JDK and runtime JDK be compatible?
5. How does `EXPOSE 8080` differ from SAE's application port setting?
6. How does liveness differ from readiness, especially during transient RDS errors?
7. Why must the Java heap never occupy 100% of instance memory?
8. Why does the `latest` image tag prevent reliable, reproducible rollbacks?
9. Why should the runtime principal differ from the CI deployer?
10. Should `DB_PASSWORD` or an OSS AccessKey ever sit in a Dockerfile?
11. When scaling to 20 instances, how must HikariCP and RDS limits be sized?
12. Low CPU alongside high p99 points to what kind of bottleneck?
13. How do manual, metric, and scheduled scaling differ?
14. Why can autoscaling react too late to sudden traffic spikes?
15. How can scale-in cause a POST request to create a duplicate order?
16. How do you stop `@Scheduled` from running redundantly on scale-out?
17. Why is SAE's local disk unsuitable as durable data storage?
18. Under what RDS schema conditions can rolling back an older image fail?
19. Why shouldn't you assume SAE always scales to 0 when idle?
20. What costs lie outside SAE instance compute fees?

**Capstone:** Design `order-service` for a sales campaign peaking at 150 RPS, p95 target under 500ms, private RDS and OSS, plus a PDF export worker. Specify artifact type, CI/CD, CPU/memory/JVM sizing, min/max instances, scaling metrics and pre-warm schedule, RDS connection budget, idempotency/queue recovery, release rollback, health checks, tracing, and cost projections. Explain fallback options if a scaling feature is unsupported by your SAE edition.

## 32. Official Documentation to Cross-Check

When deploying on live Alibaba Cloud, verify your exact **SAE edition/Region/runtime** against current docs:

- **Alibaba Cloud Serverless App Engine:** overview, application types, editions, Regions, quotas, and billing.
- **SAE Java/JAR deployment:** supported JDKs, packaging, startup commands, deployment fields, application ports.
- **SAE container deployment:** ACR integration, image pulls, deployment versions, and rollbacks.
- **SAE autoscaling:** manual/metric/scheduled rule support, thresholds, min/max, cooldown/observation windows, lifecycle behavior.
- **SAE networking/application access:** VPC/vSwitches, SGs, public/internal routing, load balancing, HTTPS/domains.
- **SAE health/release/observability:** probes, traffic draining, logs, deploy/rollback strategies, CloudMonitor/SLS/ARMS.
- **Alibaba Cloud ACR:** registry naming, immutable image digests, security scanning, pull permissions.
- **Alibaba Cloud RDS/OSS/RAM/STS/KMS:** private endpoints, database limits, bucket policies, credentials, encryption.
- **Spring Boot/JDK:** executable JARs, Actuator, graceful shutdown, container-aware JVMs, metrics, idempotency.

**Key takeaway:** **The JAR/image is the release unit; SAE manages applications/instances; autoscaling adjusts capacity; while correctness, security, data durability, health, rollback, and SLOs remain architectural responsibilities.** A deployment succeeds when artifacts are reproducible, connectivity is tested, scaling is measured, data is never lost or duplicated, and recovery paths exist for operational mistakes.
