# Alibaba Cloud Learning Path for Java Developers

> **Chapter:** Alibaba Cloud Overview  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Focus:** Learn how to build and operate Java/Spring Boot applications on Alibaba Cloud, from accounts, permissions, networking, servers, storage, and databases to containers, serverless, events, monitoring, security, and costs.

## 1. Objectives and Scope

A Java developer typically already knows how to write REST APIs, work with databases, and package applications. When deploying to the cloud, the questions shift: **where does the application run, over which network does it communicate, with what identity does it access data, how does it recover from failures, and how are costs calculated?** This learning path turns a Spring Boot service running on a local machine into a system that can be deployed, monitored, and operated on Alibaba Cloud.

Upon completion, learners can:

1. Explain the roles of **Region, Zone, RAM, VPC, vSwitch, Security Group**, and choose how to isolate resources.
2. Deploy a Spring Boot API on **Elastic Compute Service (ECS)**, connect securely to **ApsaraDB RDS**, and store files on **Object Storage Service (OSS)**.
3. Distinguish when to use **ECS**, **Serverless App Engine (SAE)**, **Container Service for Kubernetes (ACK)**, or **Function Compute (FC)**.
4. Integrate asynchronous tasks using queuing/event services, avoiding reliance on long-running HTTP calls.
5. Organize logs, metrics, traces, alerts, backups, secrets management, and least-privilege access control.
6. Self-evaluate an architecture by scalability, resilience, security, and **total operating cost**, rather than only checking that an API returns HTTP 200.

**Prerequisites:** Java 17/21, Spring Boot, Maven/Gradle, SQL, HTTP/REST, basic Linux, Git, basic Docker. Docker can be learned in parallel if unfamiliar; Kubernetes knowledge is only needed when choosing the ACK branch. Examples use a hypothetical application named **`order-service`**, serving APIs to manage orders and attachments.

**Lab scope:** One cloud account for labs, at least one development environment, and a finite budget. Pricing, features, and supported Regions/Zones per service can change; always verify against official documentation and pricing pages at deployment time.

## 2. Technology Map from Java Applications to Alibaba Cloud

| Real Application Need | Service or Concept to Know | What to Learn |
| --- | --- | --- |
| Account, identity, and permissions | Alibaba Cloud Account, **Resource Access Management (RAM)**, STS | Authentication, roles, permission policies, temporary credentials |
| Choosing where to place resources | Region, Zone | Latency, availability, data residency, supported services |
| Internal networking and connectivity | **Virtual Private Cloud (VPC)**, vSwitch, route tables, Security Groups, NAT Gateway, EIP | Inbound/outbound flows, private/public IPs, port rules |
| HTTP/HTTPS entry point | **Application Load Balancer (ALB)**, DNS, TLS certificates | Traffic distribution, health checks, TLS termination |
| Virtual servers | **Elastic Compute Service (ECS)** | OS, instance sizing, disks, deployment and updates |
| Running containers | **Container Registry (ACR)**, **ACK**, **SAE** | Images, deployment configs, scaling, rollouts, rollbacks |
| Event-driven functions | **Function Compute** | Invocations, timeouts, statelessness, idempotency |
| Relational databases | **ApsaraDB RDS** (e.g., MySQL), **PolarDB** | Private connectivity, pooling, backups, migrations, and scaling |
| Cache | **Tair** (Redis-compatible depending on config/edition) | TTL, cache-aside, handling expired data |
| Storing images/files | **Object Storage Service (OSS)** | Buckets, objects, time-limited signed URLs, lifecycle, read permissions |
| Asynchronous tasks | **Message Queue for Apache RocketMQ**, EventBridge | Producers, consumers, retries, DLQs, events |
| Logs and operational monitoring | **Simple Log Service (SLS)**, CloudMonitor, ActionTrail | Structured logs, metrics, alerts, administrative activity logs |
| Declarative infrastructure | Terraform/Alibaba Cloud provider or compatible IaC solution | Reproducible environments, change reviews, state management |

Product names in the table reflect **technical roles**. Do not memorize service names detached from needs: start from a problem in `order-service` and choose the tool that solves it. For example, OSS stores images and documents, while RDS stores order records and file metadata.

## 3. Target Lab Architecture

```mermaid
flowchart LR
    U[Users / Clients] --> HTTPS[DNS + HTTPS]
    HTTPS --> ALB[Application Load Balancer]
    subgraph VPC["VPC - private network"]
      ALB --> APP["Spring Boot API\nECS / SAE / ACK"]
      APP --> DB[("RDS MySQL")]
      APP --> CACHE[("Tair - optional")]
      APP --> MQ["Message Queue\nRocketMQ - optional"]
      MQ --> WORKER["Java Worker / Function Compute"]
    end
    APP --> OSS[("OSS - private bucket")]
    APP -. "logs / metrics" .-> OBS["SLS + CloudMonitor"]
    WORKER -. "logs / metrics" .-> OBS
```

A practical design needs these additional layers:

- **Identity layer:** RAM roles/policies for people, pipelines, and workloads; long-lived access keys used only when strictly needed, managed as secrets with rotation procedures.
- **Network layer:** application and RDS use private VPC connectivity when supported by the service; ALB receives external traffic without exposing RDS ports directly to the Internet.
- **Deployment layer:** Java code packaged as JAR/image; configuration differences across development/staging/production injected via environment variables or a configuration manager.
- **Data layer:** separate transactions in RDS, binary files in OSS, regenerable data in cache, and events for background processing.
- **Operations layer:** health checks, logs with correlation IDs, metrics, alerts, backups, recovery, cost dashboards, and rollback procedures.

The diagram is a **reference architecture** and does not require turning on every product in a single lab. Early on, `ALB → one Spring Boot ECS → RDS` and one OSS bucket suffice. Only after mastering network flows, permissions, and costs should you add containers, caching, and events.

## 4. Suggested Phased Roadmap

Spending around **6–8 hours per week**, learners can progress through these milestones in 8–10 weeks. Durations are indicative; ACK and automated infrastructure sections typically require more time.

| Phase | Main Topics | Mandatory Lab | Deliverable |
| --- | --- | --- | --- |
| **0. Preparation** | Spring Boot, CLI, Git, lab budget | Run `order-service` locally, add health endpoint | Repo with run and test instructions |
| **1. Identity** | Account, RAM, MFA, permission policies, billing | Create a least-privilege lab identity, enable cost alerts | Role diagram and permission boundaries |
| **2. Networking** | Region/Zone, VPC, vSwitch, Security Group, ALB | Design Internet → API → RDS flow | Network diagram and port matrix |
| **3. Compute** | ECS, disks, Linux, JDK, system services | Deploy JAR, controlled restarts, health check | HTTPS URL accessing the API |
| **4. Data** | RDS, OSS, backups, migrations | Order creation and secure file upload APIs | Data in RDS; objects in OSS |
| **5. Packaging/Ops** | Docker, ACR, SAE **or** ACK | Build image, deploy, rollout/rollback | Versioned deployment pipeline |
| **6. Async tasks** | RocketMQ/EventBridge/Function Compute | Process order-generated tasks with retries | Observable and testable event flow |
| **7. Reliability & Cost** | SLS, CloudMonitor, security, autoscaling, cost | Error alerts, incident drills, cost measurement | Dashboards, runbooks, and budget sheet |
| **8. Reproducible Infra** | IaC, backup/restore, integrated architecture | Recreate environment from config, test recovery | Capstone demo and ops docs |

Early phases should be completed in order; after Phase 4, you can specialize in either track: **application-focused backend** (SAE/FC, service integration) or **platform-focused backend** (ACK/Kubernetes, IaC, networking, and operations). You do not need ACK to prove a small Java application is cloud-ready.

## 5. Phases 0–2: Preparation, Identity, and Networking

### 5.1. Preparing a Deployable Java Application

Create a small Spring Boot app with at least `GET /api/ping`, `POST /api/orders`, `GET /api/orders/{id}`, and `GET /actuator/health`. Choose a supported Java/Spring Boot version, add Spring Web, Spring Data JPA, MySQL driver, and Actuator; use Flyway or Liquibase for schema changes.

Example HTTP-layer liveness endpoint:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class PingController {
    @GetMapping("/ping")
    Map<String, String> ping() {
        return Map.of("message", "pong");
    }
}
```

Spring Boot configuration must be externalized. Example `application.properties`:

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
spring.datasource.hikari.maximum-pool-size=${DB_POOL_SIZE:10}

spring.jpa.hibernate.ddl-auto=validate
management.endpoints.web.exposure.include=health,info
management.endpoint.health.probes.enabled=true
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
```

Never commit URLs with passwords, access keys, tokens, or real secrets to Git. `ddl-auto=validate` detects schema drift on startup; create tables via controlled migrations. Distinguish **liveness** (process is alive) from **readiness** (app can receive traffic); health checks must not inadvertently expose sensitive config details.

Before using the cloud, verify:

1. The application builds and runs on your local machine.
2. Key unit/integration tests pass, at least for order creation and lookup flows.
3. The application survives restarts; important state lives in the database/object storage rather than temporary files on the host machine.
4. There is a way to identify deployed versions (commit SHA, build version) and roll back.

### 5.2. Account and RAM Setup

In the lab, start with a simple model:

- **Account owner:** configure security, billing, MFA; avoid using this identity for daily work.
- **Learner/lab admin:** RAM identity scoped to lab duties; use MFA when supported and avoid granting full permissions beyond what is needed.
- **Spring Boot app:** use a RAM role or **temporary credentials** mechanism appropriate to ECS/SAE/ACK; allow access only to required buckets/paths and services.
- **CI/CD:** dedicated identity with permissions to build artifacts and deploy to assigned environments, without default permission to delete all infrastructure.

Verify permissions with two test cases: valid actions succeed, out-of-scope actions are denied. Understand that **permission denied** is a policy or scope issue, not a reason to assign long-lived administrator rights.

**Completion criteria:** able to explain who can log into the Alibaba Cloud Console, who can call cloud APIs, and why Java workloads should not contain hardcoded AccessKey pairs in `application.yml`.

### 5.3. VPC and Connectivity Flows

Select a Region satisfying latency, data residency, service support, and cost requirements. One VPC can span vSwitches across one or more Zones. Security Groups control inbound/outbound traffic on eligible resources; route tables define routing; NAT Gateway/EIP serve outbound/Internet needs per design.

Example connectivity matrix to draw **before** creating resources:

| Source | Destination | Example Port/Protocol | Principle |
| --- | --- | --- | --- |
| Browser/users | ALB public listener | TCP 443 | Allow HTTPS from the Internet |
| ALB | Spring Boot instance/pod | TCP 8080 or backend port | Allow only from ALB source via appropriate controls |
| Spring Boot | RDS MySQL | TCP 3306 | Private connectivity, restricted to app sources |
| Spring Boot | OSS API | HTTPS 443 | Grant RAM permissions for exact bucket/objects |
| Spring Boot | Log/metric services | HTTPS/TLS or agent | Push only required observability data |

Port numbers are **examples** and can change per configuration. The goal is explaining the full path of a request and separating **DNS**, **routing**, **Security Group**, **TLS**, and **RAM permission** errors from **Java application** errors.

**Lab exercise:** sketch `ECS with public IP` vs. `private ECS behind ALB`, explain why the latter makes it easier to control the attack surface for production workloads; send a client request to the API and prove RDS has no publicly exposed endpoint for visitors.

## 6. Phases 3–4: Deploying Spring Boot and Managing Data

### 6.1. Running a JAR on ECS

ECS is a great learning step because server responsibilities are clear: CPU/RAM sizing, OS, JDK, volumes, firewall, deployment, restarts, patching, and resource monitoring.

Lab procedure:

1. Create ECS in the designed Region/VPC/vSwitch and Security Group.
2. Install an appropriate Java runtime and create a limited-privilege service account; do not run the service routinely as root.
3. Build the JAR and transfer the artifact securely; run it via `systemd` or an equivalent service manager.
4. Configure environment variables/secrets properly and restrict read permissions on config files.
5. Use ALB/HTTPS to access the app and wire health checks to the appropriate endpoint.
6. Perform a restart or new-version deployment; record how errors are detected and how to revert to the previous version.

Example manual command to test the artifact before configuring a service:

```bash
java -version
java -jar order-service.jar
curl -fsS http://127.0.0.1:8080/actuator/health
```

The commands above assume the JAR has been copied and the app listens on port 8080. For long-running setups, use a service manager, privilege restrictions, restart policies, and log collection.

**Check question:** If the API hits 100% CPU or throws `OutOfMemoryError`, how do you diagnose it from metrics, JVM logs, and app logs? Which issues does upsizing ECS temporarily relieve, and which still require code, JVM, or pool tuning?

### 6.2. Connecting ApsaraDB RDS

A sound model for orders: MySQL stores `orders`, `order_items`, and `attachments` (metadata only). RDS operates the database engine, while the development team owns schemas, indexes, queries, transactions, connection settings, backup policies, and restore testing.

Steps:

1. Create RDS in a network location privately reachable from the Java runtime; check allowlists/Security Groups per the RDS type used.
2. Create the database and an app account with necessary privileges; the migration account can be separated from the runtime account.
3. Supply connection details via environment variables or a secrets manager; enable TLS between app and DB when supported and required by environment/driver.
4. Run versioned migrations. Create orders and read them back after restarting the API.
5. Verify connection pool limits and timeouts. Never open a new connection per request when pooling can be used.
6. Configure or verify backup policies; practice restoring into a test environment.

**Data exercise:** send two requests creating the same order with the same `idempotency key`. If business rules require uniqueness, the API must prevent duplicate records; database transactions and unique constraints often matter more than network-layer retries.

### 6.3. Storing Files on OSS with Least Privilege

OSS stores object data and does not replace a relational database. For an attachment, RDS can store `order_id`, `object_key`, `content_type`, and processing status; the file content resides in OSS.

Suitable upload flow for web/mobile apps:

```mermaid
sequenceDiagram
    participant Client
    participant API as Spring Boot API
    participant OSS as Private OSS bucket
    participant DB as RDS
    Client->>API: Request upload (metadata)
    API->>API: Validate user, size, file type
    API-->>Client: Short-lived signed URL + object key
    Client->>OSS: Direct upload via signed URL
    OSS-->>Client: Upload result
    Client->>API: Confirm completion
    API->>OSS: Verify object/metadata if needed
    API->>DB: Save metadata and status
    API-->>Client: Done
```

This is a **design pattern**, implemented using URL-signing SDK/APIs compatible with your OSS version. Signed URLs must have short lifetimes, scoped actions, and server-controlled object keys. Never make a bucket public just to simplify client uploads; always enforce size limits, file-type checks, access permissions, and handle failed or abandoned uploads.

When writing Java code for OSS:

- Encapsulate `put/get/delete/presign` behind an application interface so business logic stays decoupled from the specific SDK.
- Use a credential provider backed by a RAM role or runtime temporary credentials; avoid hardcoded AccessKeys.
- Configure timeouts, bounded retries, request ID logging, and handling for errors such as `403 AccessDenied`, `404 NoSuchKey`, timeouts, and wrong Region/endpoint.
- Consider encryption, lifecycle rules, versioning, and retention policies based on file value.

**Completion criteria:** an order can attach an object, the API verifies caller read permissions, unauthorized users cannot fetch the object, and restarting the API does not lose files.

## 7. Phase 5: From JAR on ECS to Containers and App Platforms

Containers package runtimes consistently, yet do not automatically solve database migrations, secrets, authorization, or monitoring. Containerize the application once the ECS + RDS + OSS flow is stable.

Minimal Dockerfile example for a Java 21 JAR (adjust versions for your app):

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/order-service.jar /app/order-service.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/order-service.jar"]
```

Images must be built, vulnerability-scanned, and stored in **Container Registry (ACR)**; tag with versions or commit SHAs instead of relying only on `latest`. Never copy secret files into images. For containers, evaluate memory limits and JVM sizing, shutdown hooks, readiness probes, and logging to stdout/stderr.

### 7.1. Choosing ECS, SAE, ACK, or FC

| Criterion | ECS | SAE | ACK | Function Compute |
| --- | --- | --- | --- | --- |
| Form | Self-managed VM | Application deployment platform | Managed Kubernetes | Event- or request-driven functions |
| Learner manages | OS, runtime, services | App and deployment config | Deployments, pods, services, cluster, and K8s ops | Handlers, runtime config, triggers, and execution limits |
| Best suited for | Learning fundamentals, specialized workloads | Teams wanting less app ops overhead | Multiple services, orchestration control needs | Short, stateless tasks, event flows |
| Must verify | OS patching, HA, scaling | Platform limits and integrations | Cluster cost/complexity | Timeouts, cold starts, concurrency, and downstream connectivity |

**Track selection rule:** if the goal is delivering a Java backend quickly, try **SAE** first; if you need to learn Kubernetes deployments, ingress, autoscaling, and multi-microservice operations, choose **ACK**. Function Compute generally fits background processing or discrete tasks better than replacing every component with functions.

Practice a basic pipeline: `Git push → test → build JAR → build image → scan → push ACR → deploy staging → smoke test → promote production`. Configure artifact-versioned rollbacks; for schema changes, use backward-compatible migrations during transitions.

### 7.2. Conditions to Check During Rollouts

- **Readiness:** new instances/pods receive traffic only when configuration, DB, and critical dependencies are ready.
- **Graceful shutdown:** in-flight requests complete within a reasonable window before the process exits.
- **Horizontal scaling:** multiple replicas hold no memory-only state; share sessions/caches when needed.
- **Backward compatibility:** old and new API versions can run side by side during rollout if required by the system.
- **Rollback:** a path exists to revert to the prior artifact and config, including handling executed migrations.

## 8. Phase 6: Event-Driven and Serverless Integration

Java applications often send emails, generate invoices, process images, or sync third-party systems after order placement. Keeping everything inside the HTTP request increases latency and coupling. Offloading suitable tasks to a queue decouples producers and consumers.

Example:

```mermaid
sequenceDiagram
    participant User
    participant API as Order API
    participant DB as RDS
    participant MQ as RocketMQ
    participant Worker as Java Worker / FC
    User->>API: POST /orders
    API->>DB: Save order transaction
    API-->>User: 201 Created
    API->>MQ: Publish OrderCreated (reliably)
    MQ->>Worker: Receive event
    Worker->>Worker: Process idempotently
    Worker-->>MQ: ACK / processing result
```

The diagram deliberately emphasizes **“reliably”**: if the DB commit succeeds yet publishing the message fails, data and events can diverge. For critical workflows, study the **transactional outbox** pattern or equivalent consistency mechanisms. Consumers must handle redelivery, retries, and duplicate events; distinguish transient errors from unrecoverable ones, with a dead-letter queue strategy when supported.

Suggested lab:

1. Create an order and record an `OrderCreated` event.
2. Have a Java worker consume the event, insert a task record, or run a simulated job.
3. Send duplicate events and prove business outcomes are not duplicated.
4. Simulate a downstream timeout; observe retries, backoff, and alerts.
5. Measure latency from order creation to background completion.

**EventBridge** can help route events from sources to targets under supported models; **Function Compute** fits trigger-based execution. Choose integrations based on regional service availability and retry/durability/cost requirements—never assume all event sources share identical semantics.

## 9. Phase 7: Observability, Security, Performance, and Cost

### 9.1. Observability from User Perspective to JVM

Minimum signal set to collect:

| Signal Type | What to Monitor | Response When Abnormal |
| --- | --- | --- |
| HTTP | Request rate, p95/p99 latency, 4xx/5xx rates | Check version changes, downstreams, overload |
| JVM | Heap, GC pauses, threads, CPU, container memory | Look for memory leaks, pool contention, JVM settings |
| Database | Connection usage, slow queries, deadlocks, CPU/storage | Inspect indexes, transactions, and pools |
| Event processing | Queue backlog, age of oldest message, retries/DLQ | Find failing consumers or insufficient throughput |
| Infrastructure | ECS/pod health, network, disk, ALB target health | Identify failed instances, network paths, or deployments |
| Cost | Compute, RDS, OSS, traffic, log retention | Check forgotten resources or unexpected traffic spikes |

Application logs can flow into **SLS**, metrics/alerts through **CloudMonitor**, and tracing according to your observability stack. Logs should include timestamp, level, service, environment, version, request/correlation ID, duration, and error code. Never log passwords, tokens, sensitive personal data, or raw request bodies arbitrarily.

Example of structured application logging:

```json
{
  "level": "INFO",
  "service": "order-service",
  "environment": "staging",
  "event": "order_created",
  "orderId": "demo-123",
  "traceId": "example-trace-id",
  "durationMs": 42
}
```

The data above is only a sample. In practice, mask or omit `orderId` if it can link to personal information under the product's data handling policy.

**Incident lab:** intentionally misconfigure a DB setting in staging; observe readiness failures, rising error rates, alert notifications, root-cause logs, and rollback steps. Write down the evidence chain in order: `symptom → signal → root cause → remediation → prevention`.

### 9.2. Security by Boundary

Cloud security is a joint responsibility between managed services and the development team's configurations/applications:

- **Identity:** least-privilege RAM, MFA, workload roles, credential lifecycle, separating CI/CD permissions from user permissions.
- **Network:** Security Groups matching real communication paths, private RDS/instances whenever possible, HTTPS/TLS, egress and endpoint control.
- **Data:** encryption in transit/at rest per requirements, OSS authorization, backups, and restore verification.
- **Application:** API authentication/authorization, input validation, parameterized queries against SQL injection, upload limits, preventing SSRF when handling URLs.
- **Operations:** monitor config/permission changes via administrative logs like ActionTrail, track patches, scan images/dependencies, run incident drills.

Do not assume putting services inside a VPC provides complete security. An application holding `*` OSS permissions can still leak data if compromised, even when the database is private.

### 9.3. Calculating Costs Before Scaling

To avoid finishing labs and forgetting to delete resources, budget from day one. Illustrative budgeting formula:

```text
Total period cost =
  compute (ECS / SAE / ACK / FC)
+ database and backups
+ object storage and requests
+ Internet egress / ALB / EIP / NAT
+ messaging / logs / monitoring
+ add-on services and applicable taxes/fees
```

Build a daily or monthly sheet with **quantities**, **actual Regional unit prices**, **usage duration**, and **estimated cost**. Verify each service's billing model: resources may charge by hour, capacity, requests, traffic, or commitments. Optimize by using right-sized minimal lab resources, reducing idle ECS uptime, setting reasonable log retention, configuring OSS lifecycle rules, and deleting test resources after confirming no dependencies remain.

**FinOps exercise:** compare two options under identical load (ECS + RDS single replica vs. managed app platform + RDS). Document traffic assumptions, request volume, stored data, outbound traffic, uptime, cost, and human operational effort. Never assume a “serverless” service is always cheaper at every traffic profile.

## 10. Phase 8: Declarative Infrastructure and Resilience Testing

Once manual resource operation is understood, transition to Infrastructure as Code (IaC) so environments can be reviewed and reproduced. Whether using Terraform with the Alibaba Cloud provider or another suitable IaC tool, organize separate variables for Region, CIDR, environment, instance sizes, and resource tags.

Recommended workflow:

1. Declare required networks, runtimes, databases, buckets, and policies as code.
2. Submit IaC changes via pull requests, preview plans, and review impact before applying.
3. Store **state** in an access-controlled location with concurrency locking; never commit state containing sensitive data.
4. Separate development/staging/production through controlled configurations; avoid manual copying that causes environment drift.
5. Run backup/restore drills: restore test data, run smoke tests, and record restoration duration.
6. Write runbooks for deployment failures, DB connection issues, 5xx spikes, queue backlogs, and leaked secrets.

Distinguish two recovery objectives:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically measured in time.
- **RTO (Recovery Time Objective):** maximum desired time to restore service after disruption.

Choosing single-zone vs. multi-zone, backup frequency, and replica count must be grounded in RPO/RTO, business requirements, and cost. You cannot claim high availability merely by creating multiple VMs if all VMs share a single point of failure.

## 11. Capstone Project: Order API on Alibaba Cloud

**Context:** A development team has `order-service` written in Spring Boot. Users need to create orders, look up status, and upload attachments. After order creation, the system emits an event so a worker generates a simulated notification. The team needs a deployment with rollback procedures and explainable costs.

**Functional requirements**

- `POST /api/orders` creates an order; `GET /api/orders/{id}` fetches an order; requests validate inputs.
- RDS stores relational data; OSS stores files; the API returns file access URLs only when the user is authorized.
- When an order is created, an event is processed asynchronously; duplicate event delivery does not create duplicate outcomes.
- Spring Boot exposes health endpoints and logs with correlation IDs.

**Non-functional requirements**

- Only ALB/designated entry points receive Internet traffic; paths to RDS are restricted.
- Application runtime uses a RAM role or appropriate temporary credentials; no AccessKeys in source code or container images.
- Pipeline includes tests, builds, versioning, and rollback; test restarts/rollouts without losing data.
- Minimal dashboard exists for HTTP latency/errors, JVM, DB, queues, and error alerts.
- Cost estimates and a lab cleanup plan exist, along with notes on backups and restore testing.

**Acceptance tests**

| Test | Expected Outcome |
| --- | --- |
| Create order, restart app, read back | Data remains in RDS |
| Upload, authorized download, unauthorized download | Authorized user succeeds; others are denied |
| Stop one instance/pod in a multi-replica setup | Verify request routing and recovery time |
| Wrong DB password or connection limit in staging | Logs/metrics/alerts appear; issue detected and fixed |
| Receive same event multiple times | Business task is not executed twice unintentionally |
| Deploy a faulty version | Signals detect it and rollback follows the runbook |
| Reconcile resources at end of lab | Unneeded resources have been released |

**Suggested grading rubric (100 points):** networking and IAM 20; Java app + RDS/OSS 25; deployment and rollback 20; observability/security 20; cost, backups, and docs 15. Points count only if the team presents *verification evidence* (responses, dashboards, logs, diagrams, restore records), not merely screenshots of created services.

## 12. Typical Errors When Moving Local Java Apps to the Cloud

| Symptom | First Causes to Check | Investigation Path |
| --- | --- | --- |
| API times out while process runs | SG/route/ALB target health, slow downstream | Trace request through ALB → app → DB |
| `Communications link failure` on MySQL connect | Endpoint, VPC, allowlist/SG, DNS, TLS, port | Test connectivity from runtime to RDS |
| OSS returns `403` | RAM policy, bucket policy, endpoint, signature, expiration | Inspect principal, scope, and request ID |
| Sessions lost or uploads fail after scaling | Local machine state or instance-sticky requests | Move shared state to an appropriate service |
| Orders created twice | Non-idempotent retries, missing unique constraint | Apply idempotency keys, transactions, and data constraints |
| Messages exist yet worker stays idle | Subscriptions, permissions, consumer crash, retries/DLQ | Check backlog, inspect consumer logs, simulate redelivery |
| Costs rise despite low traffic | Always-on ECS/RDS, NAT/egress, long log retention | Review breakdown by product and resource |
| Errors appear only after deployment | Bad env vars/secrets, migrations, health probes | Compare revisions, logs, check rollback |

In every scenario, isolate investigation along **application → runtime → network → cloud service → access permissions**. An `AccessDenied` message from a cloud API usually requires reading policies and the active identity; increasing HTTP timeouts will not fix it.

## 13. Knowledge Self-Check and Path Completion Criteria

Answer the following questions using diagrams or working demos:

1. How do Region and Zone impact latency, availability, and cost? When should resources span multiple Zones?
2. Which network components does a request from the Internet to Spring Boot pass through? If ALB reports an unhealthy backend, what do you check first?
3. How does a RAM user differ from a RAM role for an app running on ECS or containers? Which risks do temporary credentials mitigate?
4. Why store metadata in RDS and file contents in OSS? What are the benefits and risks of signed URLs?
5. When do you choose ECS, SAE, ACK, or FC? How does human operational cost change?
6. How do you avoid processing an event twice upon message redelivery? How do you handle DB commit succeeding while publish fails?
7. Which metrics, logs, and alerts tell you users cannot place orders even though the server is running?
8. How are RPO and RTO verified via a concrete restore test?
9. When traffic grows 10x, how might bottlenecks emerge in the JVM, pools, DB, queues, or bandwidth?
10. If the entire lab environment had to close today, do you know which resources to delete, which to keep, and which data to back up?

**The learning path is complete** when learners independently deploy a Java API with persistent data, proper access permissions, health/logs/metrics, release–rollback workflows, cost estimates, and recovery documentation. More importantly, learners must explain *why* each service was chosen and prove the approach fits current requirements.

## 14. How to Continue Learning After the Capstone

After this overview, deepen skills according to career goals:

- **Senior Java backend:** connection pooling, transactional outbox, cache consistency, circuit breakers, idempotency, distributed tracing, ORM/SQL tuning, and integration testing.
- **Cloud-native Java:** ACR, ACK, Kubernetes deployments/services/ingress, autoscaling, rolling updates, resource requests/limits, OpenTelemetry, and GitOps.
- **Platform/DevOps:** Terraform/IaC, advanced networking, IAM governance, secure CI/CD, disaster recovery, SLOs, and multi-environment cost management.
- **Serverless/event-driven:** Function Compute, EventBridge, RocketMQ, triggers, retry semantics, stateless processing, and concurrency control.

When consulting official documentation, prioritize in this order: **product guide for your active Region → corresponding SDK/runtime requirements → limits/quotas → security mechanisms → billing rules**. An old blog example may teach the right concept yet use outdated API names, configurations, or security policies.
